# Truy vấn, lọc, kết hợp, nhóm và tổng hợp dữ liệu

Một nền tảng học tập lưu học viên, khóa học, bài học, lượt ghi danh, trạng thái hoàn thành và kết quả nộp bài trong cơ sở dữ liệu. Người quản trị muốn biết: **mỗi khóa có bao nhiêu học viên?**, **những người nào chưa hoàn thành bài học?**, **điểm trung bình chỉ tính bài đã chấm là bao nhiêu?**, **khóa học nào không có lượt ghi danh?**, và **tại sao một báo cáo đếm gấp đôi số học viên?**. Những câu hỏi ấy không chỉ cần lưu dữ liệu bền vững, mà còn cần **truy vấn có ngữ nghĩa chính xác**.

Trong cơ sở dữ liệu quan hệ, ngôn ngữ SQL cung cấp các thao tác quan trọng:

- **Truy vấn và chọn cột**: `SELECT`, biểu thức và bí danh.
- **Lọc hàng**: `WHERE`, phép so sánh, điều kiện logic, tìm khoảng và xử lý `NULL`.
- **Kết hợp bảng**: `JOIN` theo khóa, quan hệ và điều kiện kết hợp.
- **Nhóm**: `GROUP BY` tạo tập các nhóm theo giá trị khóa.
- **Tổng hợp**: `COUNT`, `SUM`, `AVG`, `MIN`, `MAX` và các phép tính có điều kiện.
- **Lọc nhóm**: `HAVING`, khác với lọc hàng bằng `WHERE`.

Những thao tác này tương ứng với các ý tưởng khoa học máy tính: **tập hợp và đa tập (*bag*)**, ánh xạ, quan hệ, lọc, giảm (*reduce*), tính đúng của thuật toán, độ phức tạp và cấu trúc dữ liệu. Chúng cũng gắn với cách DBMS quản lý **trang lưu trữ, chỉ mục, kế hoạch thực thi, giao dịch và quyền truy cập**.

Bài thuộc chương **Dữ liệu bền vững** trong học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Ví dụ chính sử dụng SQL gần với **PostgreSQL**, đồng thời chỉ rõ những điểm có thể khác giữa PostgreSQL, SQLite, MySQL và các hệ quản trị khác. Tất cả tên và dữ liệu học viên là **dữ liệu minh họa**, không phải dữ liệu thực.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc lược đồ dữ liệu, khóa chính, khóa ngoại và xác định **độ hạt (*grain*)** của từng bảng.
2. Viết `SELECT`, `WHERE`, `ORDER BY`, `DISTINCT` và phân biệt kết quả theo **bag semantics** với tập hợp toán học.
3. Giải thích **thứ tự xử lý logic** của một truy vấn và vị trí của `WHERE`, `GROUP BY`, `HAVING`, `SELECT`.
4. Sử dụng `INNER JOIN`, `LEFT JOIN`, `RIGHT JOIN`, `FULL OUTER JOIN`, `CROSS JOIN` và self-join theo yêu cầu.
5. Nhận diện sai lệch do **một-nhiều**, **nhiều-nhiều**, thiếu điều kiện `ON` hoặc kết hợp nhiều bảng chi tiết.
6. Tổng hợp với `COUNT(*)`, `COUNT(column)`, `COUNT(DISTINCT ...)`, `SUM`, `AVG`, `MIN` và `MAX` đúng với `NULL`.
7. Dùng `GROUP BY`, `HAVING`, `CASE`, `FILTER`, CTE và truy vấn con để xây báo cáo rõ nghĩa.
8. Tính tỷ lệ hoàn thành, điểm trung bình và số lượng chưa hoàn thành mà không **đếm trùng** hay **chia cho 0**.
9. Phân biệt `WHERE` và `ON` đối với outer join, `NOT EXISTS` với `NOT IN` khi có `NULL`.
10. Đọc ý nghĩa cơ bản của **execution plan**, index, selectivity và chi phí join/group.
11. Hiểu vì sao isolation, snapshot, parameterized query và phân quyền ảnh hưởng tính đúng của dữ liệu báo cáo.
12. Kiểm thử truy vấn với dữ liệu biên và kiểm chứng kết quả bằng lập luận về khóa, số hàng và bất biến.

## 1. Từ dữ liệu bền vững đến truy vấn có ý nghĩa

**Dữ liệu bền vững** là dữ liệu được hệ thống lưu theo cơ chế nhằm tồn tại vượt ra ngoài vòng đời một biến hoặc một lần chạy tiến trình, trong phạm vi những bảo đảm lưu trữ/giao dịch được chọn. SQL không tự làm mọi kết quả đọc **mới nhất tuyệt đối**; thời điểm nhìn thấy dữ liệu còn phụ thuộc giao dịch, isolation, replication, cache và chính sách hệ thống.

### 1.1. Bảng, hàng, cột và kiểu dữ liệu

Một bảng có các **cột** được khai báo với kiểu/ràng buộc và những **hàng** chứa giá trị. Ví dụ:

| student_id | full_name | region |
| ---: | --- | --- |
| 1 | An | Hà Nội |
| 2 | Bình | TP.HCM |
| 3 | Chi | Đà Nẵng |
| 4 | Dũng | TP.HCM |

`student_id` là định danh logic. `full_name` có thể trùng giữa hai học viên và **không phải khóa chính đáng tin cậy** chỉ vì ví dụ có bốn tên khác nhau.

### 1.2. Khóa chính và khóa ngoại

- **Primary key (PK):** định danh duy nhất một hàng theo ràng buộc của bảng, không cho phép giá trị khóa null.
- **Foreign key (FK):** ràng buộc tham chiếu đến một khóa phù hợp ở bảng khác, theo các quy tắc DBMS.
- **Unique constraint:** cấm trùng các tổ hợp giá trị được định nghĩa, với hành vi chi tiết cho `NULL` tùy hệ quản trị/cú pháp.
- **Check constraint:** kiểm tra một biểu thức hợp lệ đối với giá trị hàng được thay đổi; cần chú ý ngữ nghĩa ba giá trị với `NULL`.

Các ràng buộc hỗ trợ **tính toàn vẹn**, nhưng không thay thế mọi quy tắc nghiệp vụ xuyên nhiều bảng.

### 1.3. Độ hạt (*grain*) của bảng

Độ hạt trả lời câu hỏi: **một hàng đại diện cho điều gì?**

| Bảng | Một hàng đại diện cho |
| --- | --- |
| `students` | Một học viên |
| `courses` | Một khóa học |
| `lessons` | Một bài học thuộc một khóa |
| `enrollments` | Một quan hệ học viên–khóa học |
| `lesson_progress` | Một cặp học viên–bài học đã hoàn thành |
| `submissions` | Một lần nộp bài, có thể có nhiều lần cho cùng bài |

Đếm hàng ở các bảng có **grain khác nhau** sẽ trả lời các câu hỏi khác nhau. Đây là cơ sở để tránh các báo cáo «đếm đúng cú pháp nhưng sai ý nghĩa».

## 2. Lược đồ xuyên suốt của nền tảng học tập

Để các ví dụ nhất quán, ta dùng bộ bảng đơn giản:

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : registers
    COURSES ||--o{ ENROLLMENTS : has
    COURSES ||--o{ LESSONS : contains
    STUDENTS ||--o{ LESSON_PROGRESS : completes
    LESSONS ||--o{ LESSON_PROGRESS : completed_by
    STUDENTS ||--o{ SUBMISSIONS : submits
    LESSONS ||--o{ SUBMISSIONS : receives
```

### 2.1. SQL định nghĩa bảng (ví dụ PostgreSQL)

```sql
CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    full_name  TEXT NOT NULL,
    region     TEXT NOT NULL
);

CREATE TABLE courses (
    course_id INTEGER PRIMARY KEY,
    title     TEXT NOT NULL
);

CREATE TABLE lessons (
    lesson_id INTEGER PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(course_id),
    title     TEXT NOT NULL
);

CREATE TABLE enrollments (
    student_id INTEGER NOT NULL REFERENCES students(student_id),
    course_id  INTEGER NOT NULL REFERENCES courses(course_id),
    enrolled_at DATE NOT NULL,
    PRIMARY KEY (student_id, course_id)
);

CREATE TABLE lesson_progress (
    student_id INTEGER NOT NULL REFERENCES students(student_id),
    lesson_id  INTEGER NOT NULL REFERENCES lessons(lesson_id),
    completed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (student_id, lesson_id)
);

CREATE TABLE submissions (
    submission_id INTEGER PRIMARY KEY,
    student_id    INTEGER NOT NULL REFERENCES students(student_id),
    lesson_id     INTEGER NOT NULL REFERENCES lessons(lesson_id),
    submitted_at  TIMESTAMPTZ NOT NULL,
    status        TEXT NOT NULL CHECK (status IN ('PENDING', 'GRADED')),
    points        INTEGER CHECK (points BETWEEN 0 AND 10),
    CHECK (
        (status = 'PENDING' AND points IS NULL)
        OR (status = 'GRADED' AND points IS NOT NULL)
    )
);
```

Trong sơ đồ này, `lesson_progress` có khóa ghép **`(student_id, lesson_id)`**, nên một học viên được biểu diễn tối đa **một lần hoàn thành hiện hành** cho mỗi bài. Ngược lại, `submissions` có `submission_id` riêng, nên **một học viên có thể nộp lại một bài nhiều lần**.

**Giới hạn của lược đồ minh họa:** các FK xác nhận học viên và bài học tồn tại, nhưng **chưa tự chứng minh học viên đã ghi danh khóa chứa bài ấy**. Nếu nghiệp vụ yêu cầu điều đó, cần thiết kế ràng buộc/transaction/validation thích hợp, không giả định các FK trên đã đủ.

### 2.2. Dữ liệu mẫu

```sql
INSERT INTO students (student_id, full_name, region) VALUES
    (1, 'An',   'Hà Nội'),
    (2, 'Bình', 'TP.HCM'),
    (3, 'Chi',  'Đà Nẵng'),
    (4, 'Dũng', 'TP.HCM');

INSERT INTO courses (course_id, title) VALUES
    (10, 'Python cơ bản'),
    (20, 'SQL nhập môn'),
    (30, 'Thuật toán');

INSERT INTO lessons (lesson_id, course_id, title) VALUES
    (101, 10, 'Biến và kiểu dữ liệu'),
    (102, 10, 'Hàm và tham số'),
    (201, 20, 'SELECT và WHERE'),
    (202, 20, 'JOIN và GROUP BY'),
    (301, 30, 'Độ phức tạp');

INSERT INTO enrollments (student_id, course_id, enrolled_at) VALUES
    (1, 10, DATE '2026-11-01'),
    (1, 20, DATE '2026-11-02'),
    (2, 10, DATE '2026-11-01'),
    (2, 20, DATE '2026-11-03'),
    (3, 20, DATE '2026-11-04'),
    (4, 30, DATE '2026-11-05');

INSERT INTO lesson_progress (student_id, lesson_id, completed_at) VALUES
    (1, 101, TIMESTAMPTZ '2026-11-07 09:00:00+00'),
    (1, 102, TIMESTAMPTZ '2026-11-07 10:00:00+00'),
    (1, 201, TIMESTAMPTZ '2026-11-08 09:00:00+00'),
    (2, 101, TIMESTAMPTZ '2026-11-08 10:00:00+00'),
    (2, 201, TIMESTAMPTZ '2026-11-09 09:00:00+00'),
    (2, 202, TIMESTAMPTZ '2026-11-09 10:00:00+00'),
    (3, 201, TIMESTAMPTZ '2026-11-10 09:00:00+00');

INSERT INTO submissions
    (submission_id, student_id, lesson_id, submitted_at, status, points)
VALUES
    (1001, 1, 101, TIMESTAMPTZ '2026-11-11 09:00:00+00', 'GRADED', 8),
    (1002, 1, 101, TIMESTAMPTZ '2026-11-12 09:00:00+00', 'GRADED', 10),
    (1003, 2, 101, TIMESTAMPTZ '2026-11-11 10:00:00+00', 'GRADED', 7),
    (1004, 2, 201, TIMESTAMPTZ '2026-11-12 10:00:00+00', 'PENDING', NULL),
    (1005, 3, 201, TIMESTAMPTZ '2026-11-13 09:00:00+00', 'GRADED', 9);
```

Những truy vấn sau **giả định sáu bảng chứa đúng dữ liệu này** và không có thao tác ghi đồng thời trong lúc tính kết quả bằng tay. Không cần chạy SQL để theo dõi lập luận.

### 2.3. Tóm tắt dữ liệu theo grain

| Bảng | Số hàng | Điểm nổi bật |
| --- | ---: | --- |
| `students` | 4 | Hai học viên ở TP.HCM |
| `courses` | 3 | Python, SQL, Thuật toán |
| `lessons` | 5 | Python 2 bài, SQL 2 bài, Thuật toán 1 bài |
| `enrollments` | 6 | An và Bình mỗi người ghi danh 2 khóa |
| `lesson_progress` | 7 | Dũng chưa hoàn thành bài nào |
| `submissions` | 5 | An nộp bài 101 hai lần; một bài đang chờ chấm |

## 3. `SELECT`: lấy cột và tính biểu thức

`SELECT` xác định biểu thức tạo thành các cột của kết quả:

```sql
SELECT student_id, full_name
FROM students;
```

Kết quả về mặt **tập hàng**:

| student_id | full_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 3 | Chi |
| 4 | Dũng |

**Không có `ORDER BY`, thứ tự trả hàng không được bảo đảm** bởi SQL theo cách người dùng nên dựa vào, ngay cả khi lần thử trông giống thứ tự khóa chính.

### 3.1. Bí danh cột `AS`

```sql
SELECT
    student_id AS id,
    full_name AS name
FROM students;
```

`AS` đặt tên cho cột **trong kết quả truy vấn**, không đổi tên cột lưu trữ trong bảng.

### 3.2. Biểu thức ở `SELECT`

```sql
SELECT
    submission_id,
    points,
    points * 10 AS score_percent
FROM submissions
WHERE status = 'GRADED';
```

Vì `points` nằm trong 0–10, `points * 10` tạo điểm phần trăm theo **quy ước minh họa**. Đó là một phép chuyển đổi biểu thức, không chứng minh hệ thống điểm thật luôn phải dùng thang 10.

### 3.3. `SELECT *` có mặt trái

`SELECT *` thuận tiện khi thăm dò bảng nhỏ nhưng trong API/production có thể:

- Trả nhiều byte hơn yêu cầu.
- Vô tình lộ dữ liệu nhạy cảm khi schema thêm cột.
- Tạo phụ thuộc vào thứ tự hoặc số cột.
- Làm giảm một số cơ hội truy vấn chỉ từ index (*index-only*) tùy DBMS.

Với truy vấn dùng lâu dài, nên **nêu rõ cột cần lấy**, kèm quy tắc phân quyền.

## 4. SQL làm việc với đa tập (*bag*), không phải luôn với tập

Trong toán học, một tập hợp không chứa phần tử trùng. Nhưng kết quả `SELECT` thông thường có thể giữ **những hàng giống nhau** nếu nhiều hàng nguồn tạo ra cùng các giá trị được chọn.

```sql
SELECT region
FROM students;
```

Kết quả có bốn hàng, trong đó `TP.HCM` xuất hiện **hai lần** vì Bình và Dũng có cùng giá trị vùng.

### 4.1. `DISTINCT` bỏ trùng theo cột được chọn

```sql
SELECT DISTINCT region
FROM students
ORDER BY region;
```

Kết quả là ba vùng khác nhau. `DISTINCT` áp dụng cho **tổ hợp các biểu thức trong SELECT**, không có nghĩa một cột riêng lẻ luôn duy nhất nếu các cột khác cũng được chọn.

### 4.2. `DISTINCT` không sửa một mô hình JOIN sai

Nếu kết hợp hai bảng sai làm nhân bản hàng, thêm `DISTINCT` có thể **che triệu chứng** mà không sửa đúng quan hệ, đặc biệt khi tổng hợp `SUM` hoặc `AVG` đã bị ảnh hưởng.

Khi thấy trùng, cần xác định:

1. Một hàng kết quả có grain dự kiến là gì?
2. Khóa nào định danh một hàng?
3. Quan hệ join là một-một, một-nhiều hay nhiều-nhiều?
4. Trùng là hợp lệ do nghiệp vụ (nhiều lượt nộp) hay do kết hợp sai?

### 4.3. `UNION` so với `UNION ALL`

```sql
SELECT student_id FROM enrollments WHERE course_id = 10
UNION
SELECT student_id FROM enrollments WHERE course_id = 20;
```

`UNION` loại các hàng trùng theo tổ hợp cột. `UNION ALL` giữ lại mọi hàng từ hai nhánh. Với dữ liệu mẫu, `UNION` trả {1, 2, 3}, còn `UNION ALL` có thể gồm {1, 2, 1, 2, 3} theo đa tập (thứ tự không bảo đảm).

Nếu không cần loại trùng, `UNION ALL` thường tránh được công việc deduplication, nhưng **phải đúng với yêu cầu nghiệp vụ**.

## 5. `WHERE`: lọc hàng trước khi tổng hợp

`WHERE` chọn những hàng thỏa điều kiện logic:

```sql
SELECT student_id, full_name
FROM students
WHERE region = 'TP.HCM'
ORDER BY student_id;
```

| student_id | full_name |
| ---: | --- |
| 2 | Bình |
| 4 | Dũng |

### 5.1. Phép so sánh và logic

```sql
SELECT submission_id, student_id, points
FROM submissions
WHERE status = 'GRADED'
  AND points >= 8
ORDER BY submission_id;
```

Các submission có điểm **8, 10, 9** tương ứng ID 1001, 1002, 1005.

`AND` cần cả hai điều kiện thỏa; `OR` cần ít nhất một; `NOT` phủ định theo logic ba giá trị của SQL.

### 5.2. Dùng ngoặc khi kết hợp `AND` và `OR`

```sql
SELECT submission_id, status, points
FROM submissions
WHERE (status = 'GRADED' AND points >= 9)
   OR (status = 'PENDING');
```

Không có ngoặc có thể làm câu điều kiện khó đọc và dễ thay đổi phạm vi logic khi chỉnh sửa. Theo độ ưu tiên thông thường, `AND` được xử lý chặt hơn `OR`; **viết ngoặc làm rõ ý định**.

### 5.3. `IN` và `BETWEEN`

```sql
SELECT student_id, full_name
FROM students
WHERE region IN ('Hà Nội', 'Đà Nẵng');
```

`IN` kiểm tra thuộc một danh sách giá trị/quan hệ theo ngữ nghĩa SQL. `BETWEEN a AND b` **bao gồm hai đầu mút** khi so sánh phù hợp:

```sql
SELECT submission_id, points
FROM submissions
WHERE points BETWEEN 8 AND 10;
```

Khi lọc thời gian, cách hiểu «bao gồm cả ngày cuối» dễ tạo lỗi với dữ liệu chứa **giờ/phút/giây**; bài sẽ trình bày cách dùng khoảng **nửa mở**.

### 5.4. `LIKE` và ký tự đại diện

```sql
SELECT full_name
FROM students
WHERE full_name LIKE 'B%';
```

`%` khớp chuỗi có độ dài bất kỳ, `_` khớp một ký tự theo cú pháp `LIKE`. Phân biệt hoa–thường và khả năng sử dụng index phụ thuộc DBMS/collation/cấu hình. Trong PostgreSQL, `ILIKE` là mở rộng tìm kiếm không phân biệt hoa–thường theo quy tắc tương ứng, **không phải cú pháp SQL phổ quát**.

## 6. `NULL` và logic ba giá trị

Trong SQL, `NULL` biểu diễn **thiếu/không xác định theo ngữ cảnh**, không đồng nghĩa số 0, chuỗi rỗng hoặc `FALSE`.

### 6.1. Không so sánh `NULL` bằng `=`

**Sai về ý định tìm bài chưa chấm:**

```sql
SELECT submission_id
FROM submissions
WHERE points = NULL;
```

Vì so sánh với `NULL` thường tạo **UNKNOWN**, không có hàng nào qua được `WHERE` chỉ vì cột có `NULL`.

**Đúng:**

```sql
SELECT submission_id
FROM submissions
WHERE points IS NULL;
```

Với dữ liệu mẫu, kết quả là **1004**.

### 6.2. Ba giá trị: TRUE, FALSE, UNKNOWN

| Biểu thức | Kết quả |
| --- | --- |
| `5 = 5` | TRUE |
| `5 = 6` | FALSE |
| `5 = NULL` | UNKNOWN |
| `NULL = NULL` | UNKNOWN |
| `NULL IS NULL` | TRUE |
| `NOT UNKNOWN` | UNKNOWN |
| `TRUE AND UNKNOWN` | UNKNOWN |
| `FALSE AND UNKNOWN` | FALSE |
| `TRUE OR UNKNOWN` | TRUE |

`WHERE` chỉ giữ hàng có predicate đánh giá thành **TRUE**. Những hàng nhận **FALSE** hoặc **UNKNOWN** đều bị loại.

### 6.3. `COALESCE` cần dùng đúng chỗ

```sql
SELECT
    submission_id,
    COALESCE(points, 0) AS points_for_display
FROM submissions;
```

`COALESCE` trả giá trị đầu tiên không null; ở đây nó **hiển thị** bài chờ chấm như 0. Nếu người xem hiểu 0 là điểm thật đã chấm, báo cáo sẽ sai ý nghĩa.

Đối với điểm bài chưa chấm, tốt hơn thường là **giữ NULL và hiển thị «chưa có điểm»**; chỉ dùng `COALESCE` nếu hợp đồng nghiệp vụ thực sự muốn thay thế.

### 6.4. `NULL` và unique/grouping

Khi nhóm hoặc `DISTINCT`, những giá trị null có những quy tắc gom nhóm riêng, khác với `NULL = NULL` trong predicate. Không thể lấy quy tắc so sánh `=` để suy ra tất cả hành vi của `GROUP BY` hoặc `DISTINCT`.

## 7. Lọc ngày giờ đúng với dữ liệu có thời gian

Một truy vấn thường muốn lấy bài nộp trong **ngày 12/11/2026** theo một múi giờ đã chọn. Dùng `submitted_at = DATE '2026-11-12'` không phù hợp nếu cột là timestamp chứa cả giờ.

### 7.1. Khoảng nửa mở

```sql
SELECT submission_id, submitted_at
FROM submissions
WHERE submitted_at >= TIMESTAMPTZ '2026-11-12 00:00:00+00'
  AND submitted_at <  TIMESTAMPTZ '2026-11-13 00:00:00+00'
ORDER BY submitted_at, submission_id;
```

Kết quả theo dữ liệu mẫu: **1002 và 1004**.

`[start, end)` bao gồm thời điểm bắt đầu và **loại thời điểm kết thúc**, tránh lỗi bỏ sót bản ghi ở một số phần nhỏ hơn giây vào cuối ngày.

### 7.2. Ngày phụ thuộc múi giờ nghiệp vụ

Khoảng trên mô tả **ngày UTC**, không tự đồng nghĩa ngày theo giờ Việt Nam. Nếu báo cáo «ngày 12/11 ở TP.HCM», cần xác định ranh giới ngày theo `Asia/Ho_Chi_Minh` rồi chuyển thành các thời điểm so sánh phù hợp.

Không nên lấy múi giờ của máy chạy ứng dụng làm quy tắc âm thầm nếu sản phẩm có người dùng nhiều vùng.

### 7.3. Vì sao tránh bọc cột trong hàm khi không cần?

```sql
-- Cần cân nhắc hiệu năng khi dùng trên cột đã có index:
WHERE DATE(submitted_at) = DATE '2026-11-12'
```

Biểu thức trên còn có thể phụ thuộc **múi giờ phiên** khi ép `TIMESTAMPTZ` thành date. Dùng điều kiện khoảng trực tiếp trên `submitted_at` thường rõ nghĩa hơn và có thể **hữu ích cho index range scan**. Tuy nhiên optimizer và expression indexes là chi tiết DBMS, không có cam kết mọi truy vấn range luôn dùng index.

## 8. `ORDER BY` và phân trang có thứ tự ổn định

`ORDER BY` chỉ định thứ tự kết quả:

```sql
SELECT submission_id, student_id, submitted_at
FROM submissions
ORDER BY submitted_at DESC, submission_id DESC;
```

Hai khóa sắp xếp giúp phân biệt các hàng cùng thời điểm. Không có tie-breaker duy nhất, những hàng cùng `submitted_at` có thể đổi vị trí giữa các lần chạy.

### 8.1. `ASC` và `DESC`

- `ASC`: tăng dần.
- `DESC`: giảm dần.
- Vị trí `NULL` khi sắp xếp phụ thuộc DBMS và các tùy chọn như `NULLS FIRST/LAST` nơi hỗ trợ.

### 8.2. `LIMIT`/`OFFSET`

```sql
SELECT submission_id, submitted_at
FROM submissions
ORDER BY submitted_at DESC, submission_id DESC
LIMIT 2 OFFSET 0;
```

Trong PostgreSQL và nhiều DBMS, `LIMIT` giới hạn số hàng, `OFFSET` bỏ qua số hàng đầu trong thứ tự đó. Cú pháp chuẩn/những cách dùng `FETCH FIRST` khác nhau theo hệ quản trị.

### 8.3. OFFSET lớn có thể tốn kém

DBMS thường vẫn cần xác định/bỏ qua nhiều hàng trước khi trả trang có offset lớn. Với trang cuộn nhiều dữ liệu, cân nhắc **keyset pagination** theo bộ khóa sắp xếp đã chọn.

```sql
-- Trang sau từ cursor (submitted_at, submission_id) đã nhận.
SELECT submission_id, student_id, submitted_at
FROM submissions
WHERE (submitted_at, submission_id)
    < (TIMESTAMPTZ '2026-11-12 09:00:00+00', 1002)
ORDER BY submitted_at DESC, submission_id DESC
LIMIT 2;
```

So sánh tuple ở ví dụ dùng cú pháp PostgreSQL và điều kiện giảm dần phù hợp cho hai cột **không null**. Trong nhiều hệ DBMS phải viết điều kiện so sánh tương đương theo cú pháp được hỗ trợ.

**Cả OFFSET và keyset đều chịu ảnh hưởng của dữ liệu thay đổi đồng thời**; keyset thường giảm trùng/nhảy trang trong một số tình huống nhưng không phải snapshot isolation toàn bộ chuỗi request.

## 9. Thứ tự xử lý logic của một truy vấn SQL

Thứ tự câu lệnh **được viết** không giống thứ tự **logic** dùng để suy luận kết quả:

```sql
SELECT
    c.course_id,
    COUNT(e.student_id) AS students_count
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
WHERE c.course_id >= 10
GROUP BY c.course_id
HAVING COUNT(e.student_id) >= 1
ORDER BY students_count DESC, c.course_id
LIMIT 10;
```

Một sơ đồ logic hữu ích:

```mermaid
flowchart TD
    A["FROM / JOIN / ON"] --> B["WHERE: lọc hàng"]
    B --> C["GROUP BY: tạo nhóm"]
    C --> D["HAVING: lọc nhóm"]
    D --> E["SELECT: biểu thức, tổng hợp, bí danh"]
    E --> F["DISTINCT nếu có"]
    F --> G["ORDER BY"]
    G --> H["OFFSET / LIMIT, FETCH"]
```

**Đây là mô hình lý giải ngữ nghĩa**, không phải cam kết DBMS phải chạy vật lý đúng theo từng bước này. Optimizer có thể đẩy predicate, đổi thứ tự join hoặc sử dụng index, miễn bảo toàn kết quả theo ngữ nghĩa và ràng buộc được áp dụng.

### 9.1. `WHERE` không lọc giá trị tổng hợp

```sql
-- Không hợp lệ theo ý định:
SELECT course_id, COUNT(*) AS n
FROM enrollments
WHERE COUNT(*) >= 2
GROUP BY course_id;
```

`WHERE` lọc **hàng đầu vào** trước khi nhóm; điều kiện `COUNT(*) >= 2` thuộc **`HAVING`** sau khi nhóm.

### 9.2. Bí danh và ngữ cảnh dùng

Trong nhiều hệ SQL, bí danh `n` ở `SELECT` có thể dùng ở `ORDER BY` nhưng không dùng trực tiếp ở `WHERE` và đôi khi không ở `HAVING` theo cùng cú pháp. Điều này liên quan mô hình xử lý và quy tắc name resolution của hệ quản trị.

Vì vậy, trong truy vấn có nhiều lớp, dùng **CTE/subquery** có thể giúp diễn đạt điều kiện trên kết quả đã tính.

### 9.3. Thứ tự vật lý do optimizer quyết định

Một `JOIN` trong kế hoạch thực tế có thể dùng **nested-loop**, **hash join** hoặc **merge join**. Lệnh `GROUP BY` có thể dùng **hash aggregate** hoặc **sort aggregate**. Chúng không tạo ra thứ tự đầu ra được bảo đảm nếu không có `ORDER BY` phù hợp.

## 10. `INNER JOIN`: kết hợp hàng thỏa điều kiện

Một `INNER JOIN` ghép các cặp hàng thỏa predicate ở `ON`:

```sql
SELECT
    e.student_id,
    s.full_name,
    e.course_id,
    c.title AS course_title
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN courses AS c
    ON c.course_id = e.course_id
ORDER BY e.student_id, e.course_id;
```

Kết quả:

| student_id | full_name | course_id | course_title |
| ---: | --- | ---: | --- |
| 1 | An | 10 | Python cơ bản |
| 1 | An | 20 | SQL nhập môn |
| 2 | Bình | 10 | Python cơ bản |
| 2 | Bình | 20 | SQL nhập môn |
| 3 | Chi | 20 | SQL nhập môn |
| 4 | Dũng | 30 | Thuật toán |

### 10.1. `ON` biểu diễn quan hệ

`ON s.student_id = e.student_id` có nghĩa chỉ kết hợp những hàng thuộc **cùng học viên**. Nếu bỏ hoặc viết sai điều kiện, kết quả có thể nở thành nhiều cặp không liên quan.

### 10.2. Khóa ngoại và JOIN không phải một khái niệm

FK là **ràng buộc dữ liệu lưu**; `JOIN` là thao tác **xây kết quả**. SQL có thể join theo các cột không phải FK, nhưng nếu là quan hệ nghiệp vụ, join theo khóa đúng giúp tránh ghép nhầm học viên có cùng tên.

### 10.3. INNER JOIN loại những hàng không có đối tác

Nếu một khóa không có lượt ghi danh, truy vấn bắt đầu từ `courses INNER JOIN enrollments` sẽ **không trả khóa đó**. Muốn báo cả khóa có 0 học viên, cần xem `LEFT JOIN`.

## 11. Độ lớn kết quả JOIN: một-một, một-nhiều, nhiều-nhiều

Giả sử bảng A có `m` hàng và bảng B có `n` hàng. Trong phép `CROSS JOIN` không có lọc, số cặp là `m×n`. Với inner join theo khóa đúng, số hàng thực tế phụ thuộc **bao nhiêu hàng khớp trên mỗi khóa**.

### 11.1. Một-một

Nếu mỗi học viên có đúng một profile và cùng khóa `student_id`, một phép join có thể giữ **tối đa một hàng profile** cho mỗi học viên.

### 11.2. Một-nhiều

Một học viên có thể có nhiều lượt ghi danh, nhiều bài hoàn thành hoặc nhiều bài nộp. Vì vậy:

```sql
SELECT s.student_id, s.full_name, e.course_id
FROM students AS s
JOIN enrollments AS e
    ON e.student_id = s.student_id;
```

**An và Bình xuất hiện hai lần**. Đây không phải lỗi DB; đó là ngữ nghĩa một học viên với hai quan hệ ghi danh.

### 11.3. Nhiều-nhiều qua bảng nối

Học viên có thể tham gia nhiều khóa và khóa có thể có nhiều học viên. Bảng `enrollments` mang **một hàng trên mỗi cặp**, cùng khóa chính ghép.

Không nên lưu danh sách ID khóa dạng chuỗi `"10,20,30"` trong một cột `students` rồi mới tách chuỗi mỗi lần truy vấn: cách này làm khó ràng buộc khóa ngoại và truy vấn quan hệ đúng đắn.

### 11.4. Ước lượng nở hàng

Nếu một học viên có 3 lượt ghi danh và 4 bài nộp, join trực tiếp cả hai quan hệ **chỉ theo `student_id`** có thể sinh tới `3×4=12` hàng cho học viên ấy, dù nguồn chỉ có 7 hàng chi tiết.

Đây là một dạng **fan-out multiplication** rất hay gặp trong báo cáo tổng hợp.

## 12. `LEFT JOIN`: giữ cả hàng không có đối tác

`LEFT [OUTER] JOIN` giữ mọi hàng ở phía trái. Nếu không có hàng phù hợp ở phía phải, các cột phía phải được điền `NULL` trong kết quả:

```sql
SELECT
    c.course_id,
    c.title,
    e.student_id
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
ORDER BY c.course_id, e.student_id;
```

| course_id | title | student_id |
| ---: | --- | ---: |
| 10 | Python cơ bản | 1 |
| 10 | Python cơ bản | 2 |
| 20 | SQL nhập môn | 1 |
| 20 | SQL nhập môn | 2 |
| 20 | SQL nhập môn | 3 |
| 30 | Thuật toán | 4 |

Trong **dữ liệu hiện tại**, cả ba khóa đều có ít nhất một lượt ghi danh. Để thấy lợi ích rõ của outer join, có thể tạo thêm một khóa **chưa có học viên**:

```sql
-- Tình huống giả định mở rộng mẫu, không cần chạy:
-- INSERT INTO courses (course_id, title)
-- VALUES (40, 'Mạng máy tính');
```

Khi đó, `LEFT JOIN` có thể trả một hàng cho khóa 40 với `e.student_id = NULL`, trong khi inner join không trả khóa 40.

### 12.1. Đếm học viên của từng khóa, kể cả khóa không có người

```sql
SELECT
    c.course_id,
    c.title,
    COUNT(e.student_id) AS enrolled_students
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
GROUP BY c.course_id, c.title
ORDER BY c.course_id;
```

| course_id | title | enrolled_students |
| ---: | --- | ---: |
| 10 | Python cơ bản | 2 |
| 20 | SQL nhập môn | 3 |
| 30 | Thuật toán | 1 |

Nếu thêm khóa 40 như ví dụ, nó xuất hiện với **0 học viên**. `COUNT(e.student_id)` bỏ qua null ở hàng không khớp, vì vậy chính xác hơn `COUNT(*)` cho yêu cầu này.

### 12.2. Vì sao `COUNT(*)` trên LEFT JOIN có thể sai?

```sql
SELECT c.course_id, COUNT(*) AS count_rows
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
GROUP BY c.course_id;
```

Với một khóa không có ai ghi danh, outer join vẫn tạo **một hàng** phía trái kèm các cột phải null. `COUNT(*)` đếm **hàng kết quả** đó thành 1, không phải 0.

**Quy tắc:** xác định bạn muốn đếm **hàng sau join** hay **định danh thực sự tồn tại phía bên phải**.

## 13. `ON` và `WHERE` có tác động khác nhau với outer join

Đây là một lỗi SQL thường gặp và khó phát hiện khi dữ liệu thử quá đơn giản.

### 13.1. Lọc bên phải ở `WHERE` có thể phá tính giữ hàng

```sql
SELECT c.course_id, c.title, e.student_id
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
WHERE e.student_id = 1;
```

Chỉ những hàng có `e.student_id = 1` qua được `WHERE`. Hàng không có đối tác bên phải có `e.student_id=NULL` và bị loại. Kết quả về mặt tồn tại **gần giống inner join** cho điều kiện cụ thể này.

### 13.2. Đưa predicate vào `ON` khi muốn giữ tất cả hàng trái

```sql
SELECT c.course_id, c.title, e.student_id
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
   AND e.student_id = 1
ORDER BY c.course_id;
```

| course_id | title | student_id |
| ---: | --- | ---: |
| 10 | Python cơ bản | 1 |
| 20 | SQL nhập môn | 1 |
| 30 | Thuật toán | NULL |

Yêu cầu ở đây là **«liệt kê mọi khóa và cho biết An có ghi danh không»**, khác với **«chỉ liệt kê những khóa An đã ghi danh»**.

### 13.3. Điều kiện ở bảng trái vẫn có thể đặt trong `WHERE`

```sql
SELECT c.course_id, c.title, e.student_id
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
WHERE c.course_id >= 20;
```

Điều kiện này lọc **khóa học phía trái**. Nếu cần bỏ hẳn các khóa `course_id < 20`, nó phù hợp yêu cầu, không phải sai chỉ vì có `LEFT JOIN`.

### 13.4. Không có quy tắc «mọi điều kiện phải vào ON»

Vị trí predicate phải theo ý nghĩa:

- `ON` xác định **cặp hàng nào phù hợp** trong bước join.
- `WHERE` xác định **hàng kết quả nào được giữ**.

Đối với `INNER JOIN`, nhiều predicate có thể di chuyển giữa `ON` và `WHERE` mà không đổi kết quả trong những trường hợp thích hợp. Với **outer join**, di chuyển predicate có thể đổi tập hàng được giữ.

## 14. `RIGHT JOIN`, `FULL OUTER JOIN` và `CROSS JOIN`

### 14.1. RIGHT JOIN

`RIGHT JOIN` giữ mọi hàng của **bảng phía phải**. Thường có thể đổi thứ tự hai bảng để diễn đạt bằng `LEFT JOIN`:

```sql
SELECT c.course_id, c.title, e.student_id
FROM enrollments AS e
RIGHT JOIN courses AS c
    ON c.course_id = e.course_id;
```

Câu này có ý nghĩa giữ tất cả **courses**, tương tự `FROM courses LEFT JOIN enrollments` với điều kiện tương đương. Trong dự án, chọn cách diễn đạt **dễ đọc và nhất quán** thường có ích hơn đổi dạng chỉ vì sở thích cú pháp.

### 14.2. FULL OUTER JOIN

`FULL OUTER JOIN` giữ những hàng khớp, cộng các hàng không có đối tác ở **cả hai phía** (điền null phần thiếu).

```sql
SELECT a.student_id AS left_id, b.student_id AS right_id
FROM (
    SELECT student_id FROM enrollments WHERE course_id = 10
) AS a
FULL OUTER JOIN (
    SELECT student_id FROM enrollments WHERE course_id = 20
) AS b
    ON a.student_id = b.student_id
ORDER BY COALESCE(a.student_id, b.student_id);
```

Kết quả:

| left_id (Python) | right_id (SQL) |
| ---: | ---: |
| 1 | 1 |
| 2 | 2 |
| NULL | 3 |

Học viên 1, 2 học cả hai; học viên 3 chỉ học SQL. Dũng không có trong hai tập nguồn nên không xuất hiện.

**Khả chuyển:** PostgreSQL có `FULL OUTER JOIN`; một số hệ SQL như SQLite không phải mọi phiên bản đều hỗ trợ đầy đủ các biến thể outer join. Nếu dùng DB cụ thể, cần xem tài liệu phiên bản.

### 14.3. CROSS JOIN

`CROSS JOIN` tạo tất cả cặp từ hai quan hệ:

```sql
SELECT s.student_id, c.course_id
FROM students AS s
CROSS JOIN courses AS c
ORDER BY s.student_id, c.course_id;
```

Với 4 học viên và 3 khóa, ta nhận **12 tổ hợp**. Điều này hữu ích khi lập **ma trận các cặp cần kiểm tra**, nhưng nếu join nhầm thiếu điều kiện, số hàng có thể tăng rất lớn.

### 14.4. Self-join

Một bảng có thể được join với **chính nó** qua hai bí danh:

```sql
SELECT
    a.full_name AS student_a,
    b.full_name AS student_b,
    a.region
FROM students AS a
JOIN students AS b
    ON a.region = b.region
   AND a.student_id < b.student_id;
```

Kết quả là cặp **Bình–Dũng** cùng `TP.HCM`. Điều kiện `a.student_id < b.student_id` tránh cặp tự thân và hai thứ tự đối xứng khi ta chỉ cần **mỗi cặp một lần**.

## 15. `EXISTS` và `NOT EXISTS`: hỏi về sự tồn tại, không đếm số cặp

Khi câu hỏi là **«có ít nhất một?»**, dùng `EXISTS` thường biểu đạt đúng hơn join rồi `DISTINCT`:

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
      AND e.course_id = 20
)
ORDER BY s.student_id;
```

Kết quả: **An, Bình, Chi**. Truy vấn con được liên hệ (*correlated*) qua `s.student_id`.

### 15.1. Semi-join theo ý nghĩa

`EXISTS` chỉ cần biết **có hay không** một hàng phù hợp, không nhân bản học viên theo số lượt ghi danh. Optimizer có thể hiện thực tương đương một **semi-join** hoặc một chiến lược khác theo kế hoạch.

### 15.2. Anti-join: tìm người chưa có quan hệ

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson_progress AS p
    WHERE p.student_id = s.student_id
)
ORDER BY s.student_id;
```

Kết quả là **Dũng**, học viên chưa có bản ghi hoàn thành bài nào.

### 15.3. Mẫu LEFT JOIN / IS NULL

```sql
SELECT s.student_id, s.full_name
FROM students AS s
LEFT JOIN lesson_progress AS p
    ON p.student_id = s.student_id
WHERE p.student_id IS NULL;
```

Với lược đồ này, `p.student_id` là cột **NOT NULL**, nên null ở kết quả join biểu thị không tìm được đối tác. Truy vấn tương đương ý nghĩa với `NOT EXISTS` ở trên. Tuy nhiên, khi nhiều điều kiện hoặc cột nullable xuất hiện, `NOT EXISTS` thường **rõ nghĩa hơn**.

### 15.4. Bẫy `NOT IN` và `NULL`

Giả sử một truy vấn con tạo dãy `(1, NULL)`. Với một giá trị `s.student_id = 4`:

```sql
-- Kết quả bất ngờ vì NULL trong tập so sánh:
SELECT 4
WHERE 4 NOT IN (1, NULL);
```

`4 <> 1` là TRUE nhưng `4 <> NULL` là UNKNOWN, khiến toàn biểu thức trở thành UNKNOWN; `WHERE` loại hàng. Vì vậy **`NOT IN` có thể trả không hàng như mong đợi khi vế phải chứa `NULL`**. `NOT EXISTS` thường tránh bẫy này vì kiểm tra sự tồn tại của hàng thỏa predicate.

**Không phải mọi `NOT IN` đều sai**: nếu cột vế phải được ràng buộc `NOT NULL` và semantics phù hợp, nó có thể hợp lệ. Chọn theo dữ liệu và hợp đồng thực.

## 16. Hàm tổng hợp: `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`

Hàm tổng hợp chuyển **nhiều hàng đầu vào** thành một giá trị theo phạm vi một nhóm hoặc toàn bộ truy vấn.

```sql
SELECT
    COUNT(*) AS submission_rows,
    COUNT(points) AS graded_points,
    SUM(points) AS points_sum,
    AVG(points) AS points_avg,
    MIN(points) AS min_points,
    MAX(points) AS max_points
FROM submissions;
```

Với dữ liệu mẫu:

| submission_rows | graded_points | points_sum | points_avg | min_points | max_points |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 5 | 4 | 34 | 8.5 | 7 | 10 |

### 16.1. Khác biệt `COUNT(*)` và `COUNT(column)`

- `COUNT(*)`: đếm **mọi hàng đầu vào**, kể cả hàng có null ở một cột.
- `COUNT(points)`: đếm các hàng mà **`points IS NOT NULL`**.
- `COUNT(DISTINCT points)`: đếm **số giá trị points khác nhau và không null**.

```sql
SELECT COUNT(DISTINCT points) AS distinct_scores
FROM submissions;
```

Trong mẫu, các giá trị không null là 8, 10, 7, 9: kết quả **4**.

### 16.2. `SUM` và `AVG` thường bỏ qua null

Điểm `NULL` của submission 1004 **không góp vào SUM và mẫu số của AVG**. Vì vậy `AVG(points) = 34/4 = 8.5`, không phải 34/5.

Trong báo cáo «điểm trung bình của bài đã chấm», hành vi này phù hợp; còn nếu dữ liệu null biểu thị **điểm chưa biết**, thay nó bằng 0 sẽ đổi định nghĩa chỉ số.

### 16.3. Tổng hợp trên tập rỗng

Khi không có hàng đầu vào:

- `COUNT(*)` và `COUNT(column)` trả **0**.
- `SUM`, `AVG`, `MIN`, `MAX` thông thường trả **NULL**, không phải 0.

```sql
SELECT
    COUNT(*) AS n,
    SUM(points) AS s,
    AVG(points) AS a
FROM submissions
WHERE submission_id < 0;
```

Kết quả logic: `n=0`, `s=NULL`, `a=NULL`.

### 16.4. Tổng hợp toàn cục và tổng hợp theo nhóm

Không có `GROUP BY`, một truy vấn chỉ chứa các hàm tổng hợp như trên thường trả **một hàng tổng hợp toàn cục**, ngay cả khi tập đầu vào rỗng. Khi có `GROUP BY` nhưng không có hàng đầu vào, không có nhóm tương ứng để trả.

### 16.5. Kiểu số và tràn số

Với cột số nguyên, `SUM` và `AVG` có kiểu kết quả theo DBMS/kiểu đầu vào. Các phép chia, làm tròn và khả năng overflow cần kiểm tra cho workload thực. Không nên cho rằng `AVG` luôn trả một `float` không mất chính xác ở mọi hệ quản trị.

## 17. `GROUP BY`: tạo nhóm theo giá trị khóa

`GROUP BY` gom những hàng có cùng giá trị của các biểu thức nhóm để tính chỉ số cho mỗi nhóm.

```sql
SELECT
    course_id,
    COUNT(*) AS enrolled_students
FROM enrollments
GROUP BY course_id
ORDER BY course_id;
```

| course_id | enrolled_students |
| ---: | ---: |
| 10 | 2 |
| 20 | 3 |
| 30 | 1 |

### 17.1. Mỗi nhóm là một đơn vị kết quả

Trước nhóm có **6 hàng enrollments**. Sau nhóm theo `course_id` có **3 hàng kết quả**, mỗi hàng chứa khóa và tổng hợp của nhóm.

### 17.2. Không chọn tùy ý cột chưa nhóm

```sql
-- Ví dụ không hợp lệ theo ngữ nghĩa chung:
SELECT course_id, student_id, COUNT(*)
FROM enrollments
GROUP BY course_id;
```

Một khóa có nhiều student, vậy giá trị `student_id` nào phải được trả? Với SQL có kiểm tra nhóm chặt chẽ, các biểu thức chọn phải là khóa nhóm, tổng hợp, hoặc được suy ra theo **functional dependency** được hệ quản trị công nhận.

Trong PostgreSQL, một số trường hợp functional dependency dựa trên khóa chính được hỗ trợ; trong những DBMS khác, quy tắc khác nhau. **Không dựa vào việc một DB cho phép cột không nhóm rồi chọn một giá trị bất kỳ** để viết báo cáo có tính đúng.

### 17.3. Nhóm theo nhiều cột

```sql
SELECT
    student_id,
    course_id,
    COUNT(*) AS enrollment_count
FROM enrollments
GROUP BY student_id, course_id
ORDER BY student_id, course_id;
```

Do `(student_id, course_id)` là PK, mọi nhóm trong mẫu có `COUNT(*)=1`. Điều này cũng cho thấy **GROUP BY không phải lúc nào có ích**: nếu biết grain/khóa, một truy vấn đơn giản hơn có thể đủ.

### 17.4. Nhóm theo vùng

```sql
SELECT region, COUNT(*) AS students_count
FROM students
GROUP BY region
ORDER BY region;
```

Kết quả: Hà Nội 1, Đà Nẵng 1, TP.HCM 2.

### 17.5. Chọn đơn vị tổng hợp trước khi viết

Muốn biết **số người** thì nhóm/đếm trên học viên hoặc enrollment theo khóa. Muốn biết **số lượt nộp**, đếm `submissions`. Muốn biết **số bài học đã hoàn thành**, đếm `lesson_progress`. Nếu không chọn rõ grain, `GROUP BY` rất dễ đưa ra một con số có vẻ hợp lý nhưng sai KPI.

## 18. `HAVING` lọc nhóm; `WHERE` lọc hàng

Yêu cầu: «Những khóa có ít nhất hai học viên».

```sql
SELECT course_id, COUNT(*) AS enrolled_students
FROM enrollments
GROUP BY course_id
HAVING COUNT(*) >= 2
ORDER BY course_id;
```

Kết quả là khóa **10 (2)** và **20 (3)**.

### 18.1. Vì sao `HAVING`?

`COUNT(*)` chỉ có ý nghĩa **sau khi tạo nhóm**. Nếu đặt điều kiện `COUNT(*) >= 2` ở `WHERE` thì sai giai đoạn logic.

### 18.2. Kết hợp `WHERE` và `HAVING`

```sql
SELECT
    course_id,
    COUNT(*) AS enrolled_in_november
FROM enrollments
WHERE enrolled_at >= DATE '2026-11-01'
  AND enrolled_at <  DATE '2026-12-01'
GROUP BY course_id
HAVING COUNT(*) >= 2
ORDER BY course_id;
```

`WHERE` chọn **enrollments trong tháng 11** trước khi nhóm; `HAVING` sau đó chỉ giữ **khóa có ít nhất hai lượt** trong tập đã lọc. Với dữ liệu mẫu, kết quả vẫn là 10 và 20.

### 18.3. Tối ưu biểu thức không tổng hợp ở `WHERE` khi phù hợp

Nếu muốn xem riêng khóa `course_id >= 20`, có thể lọc tại `WHERE` trước nhóm. Predicate đặt sau nhóm trong `HAVING` có thể được optimizer di chuyển trong những trường hợp tương đương, nhưng **diễn đạt ý nghĩa đúng tại giai đoạn lọc** giúp người đọc kiểm tra tính đúng.

### 18.4. `HAVING` có thể dùng với tổng hợp toàn cục

Một số truy vấn không có `GROUP BY` vẫn có thể dùng `HAVING` như điều kiện lên nhóm tổng thể. Nhưng với người mới học, nên bắt đầu từ **`GROUP BY` → `HAVING`** để tránh nhầm với lọc từng hàng.

## 19. Tổng hợp có điều kiện với `CASE` và `FILTER`

Một báo cáo có thể muốn vừa đếm toàn bộ lượt nộp, vừa đếm lượt đã chấm và đang chờ.

### 19.1. Cách dùng `CASE` khả chuyển rộng

```sql
SELECT
    student_id,
    COUNT(*) AS total_submissions,
    SUM(CASE WHEN status = 'GRADED' THEN 1 ELSE 0 END)
        AS graded_submissions,
    SUM(CASE WHEN status = 'PENDING' THEN 1 ELSE 0 END)
        AS pending_submissions
FROM submissions
GROUP BY student_id
ORDER BY student_id;
```

| student_id | total_submissions | graded_submissions | pending_submissions |
| ---: | ---: | ---: | ---: |
| 1 | 2 | 2 | 0 |
| 2 | 2 | 1 | 1 |
| 3 | 1 | 1 | 0 |

Dũng không có submission nên **không xuất hiện**. Muốn có cả Dũng với 0, cần bắt đầu từ `students` và left join/pre-aggregation phù hợp.

### 19.2. Cách dùng `FILTER` trong PostgreSQL

```sql
SELECT
    student_id,
    COUNT(*) AS total_submissions,
    COUNT(*) FILTER (WHERE status = 'GRADED') AS graded_submissions,
    COUNT(*) FILTER (WHERE status = 'PENDING') AS pending_submissions
FROM submissions
GROUP BY student_id
ORDER BY student_id;
```

`FILTER` cho phép đặt điều kiện riêng **cho từng hàm tổng hợp**. Mức hỗ trợ của cú pháp này phụ thuộc DBMS/phiên bản; `SUM(CASE ...)` thường khả chuyển hơn.

### 19.3. `COUNT(CASE WHEN...)`

```sql
SELECT
    COUNT(CASE WHEN status = 'GRADED' THEN 1 END) AS graded_count,
    COUNT(CASE WHEN status = 'PENDING' THEN 1 END) AS pending_count
FROM submissions;
```

Những hàng không thỏa điều kiện trả null từ `CASE` không có `ELSE`, nên `COUNT(expression)` bỏ qua chúng. Kết quả: **4 graded, 1 pending**.

### 19.4. Không coi `COUNT(condition)` là cách đếm TRUE phổ quát

```sql
-- Dễ sai về ý định:
SELECT COUNT(status = 'GRADED')
FROM submissions;
```

Biểu thức boolean có thể là TRUE hoặc FALSE nhưng **cả hai đều không null**, nên `COUNT` đếm cả TRUE và FALSE trong những DBMS hỗ trợ kiểu boolean như vậy. Dùng `CASE` hoặc `FILTER` để đếm đúng điều kiện.

### 19.5. Nhiều KPI trong một lần nhóm

Tổng hợp có điều kiện giúp tránh chạy một truy vấn riêng cho mỗi trạng thái nếu cùng grain. Tuy vậy, truy vấn nhiều chỉ số vẫn phải giữ **nguồn hàng không bị nở do join sai**, nếu không các chỉ số đều có thể sai cùng lúc.

## 20. `COUNT(DISTINCT ...)` và khác biệt giữa số lượt với số người

An nộp bài 101 hai lần, nhưng vẫn là **một học viên**.

```sql
SELECT
    COUNT(*) AS submission_count,
    COUNT(DISTINCT student_id) AS students_submitted,
    COUNT(DISTINCT lesson_id) AS distinct_lessons
FROM submissions;
```

Kết quả:

| submission_count | students_submitted | distinct_lessons |
| ---: | ---: | ---: |
| 5 | 3 | 2 |

### 20.1. Đừng dùng DISTINCT để thay cho định nghĩa chỉ số

Nếu muốn biết **số lượt chấm**, `COUNT(*)` trên các hàng `GRADED` là 4. Nếu muốn biết **số học viên có ít nhất một bài đã chấm**, `COUNT(DISTINCT student_id)` theo `GRADED` là 3. Hai chỉ số đúng theo **hai câu hỏi khác nhau**.

### 20.2. Distinct có thể tốn tài nguyên

Để loại trùng, DBMS có thể dùng hash hoặc sort; chi phí phụ thuộc kích thước đầu vào, phân phối khóa và kế hoạch. Không nên thêm `DISTINCT` để «cho chắc» trong mọi câu SQL.

### 20.3. Distinct trên nhiều cột

```sql
SELECT DISTINCT student_id, lesson_id
FROM submissions
ORDER BY student_id, lesson_id;
```

Kết quả có **4 cặp** duy nhất:

```text
(1,101), (2,101), (2,201), (3,201)
```

Điều này khác việc đếm từng cột riêng biệt. Một số DBMS hỗ trợ `COUNT(DISTINCT col1, col2)` với cú pháp/semantics khác nhau; cách dễ hiểu và dễ kiểm tra là **đếm các cặp từ một subquery DISTINCT** nếu cần khả chuyển.

## 21. Báo cáo tỷ lệ hoàn thành khóa học

Đây là bài toán dễ kết hợp sai nhất: **mỗi khóa có nhiều bài**, **mỗi học viên tham gia nhiều khóa**, và **mỗi học viên có nhiều hàng tiến độ**.

### 21.1. Xác định công thức trước

Với học viên `s` và khóa `c` có `L_c` bài, định nghĩa:

\[
\operatorname{rate}(s,c) =
\begin{cases}
 \dfrac{\operatorname{completed}(s,c)}{L_c}, & L_c>0,\\
 \text{NULL/không áp dụng}, & L_c=0.
\end{cases}
\]

Trong đó `completed(s,c)` là số **bài thuộc khóa c** mà học viên s đã hoàn thành. Vì bảng `lesson_progress` có khóa chính `(student_id, lesson_id)`, một bài chỉ được đếm một lần trong mô hình này.

### 21.2. Đếm số bài trong từng khóa

```sql
SELECT
    c.course_id,
    c.title,
    COUNT(l.lesson_id) AS total_lessons
FROM courses AS c
LEFT JOIN lessons AS l
    ON l.course_id = c.course_id
GROUP BY c.course_id, c.title
ORDER BY c.course_id;
```

Kết quả: Python 2, SQL 2, Thuật toán 1. Nếu có khóa không có bài, `COUNT(l.lesson_id)=0`.

### 21.3. Đếm số bài hoàn thành theo học viên/khóa

```sql
SELECT
    p.student_id,
    l.course_id,
    COUNT(*) AS completed_lessons
FROM lesson_progress AS p
JOIN lessons AS l
    ON l.lesson_id = p.lesson_id
GROUP BY p.student_id, l.course_id
ORDER BY p.student_id, l.course_id;
```

Kết quả:

| student_id | course_id | completed_lessons |
| ---: | ---: | ---: |
| 1 | 10 | 2 |
| 1 | 20 | 1 |
| 2 | 10 | 1 |
| 2 | 20 | 2 |
| 3 | 20 | 1 |

Dũng/khóa 30 **không có hàng tiến độ**, nên kết quả nhóm này **chưa có cặp (4,30)**; điều đó phải được xử lý ở bước ghép với bảng ghi danh.

### 21.4. Ghép các kết quả tổng hợp trước

```sql
WITH totals AS (
    SELECT course_id, COUNT(*) AS total_lessons
    FROM lessons
    GROUP BY course_id
),
completed AS (
    SELECT
        p.student_id,
        l.course_id,
        COUNT(*) AS completed_lessons
    FROM lesson_progress AS p
    JOIN lessons AS l
        ON l.lesson_id = p.lesson_id
    GROUP BY p.student_id, l.course_id
)
SELECT
    e.student_id,
    e.course_id,
    COALESCE(t.total_lessons, 0) AS total_lessons,
    COALESCE(d.completed_lessons, 0) AS completed_lessons,
    ROUND(
        100.0 * COALESCE(d.completed_lessons, 0)
        / NULLIF(COALESCE(t.total_lessons, 0), 0),
        1
    ) AS completion_percent
FROM enrollments AS e
LEFT JOIN totals AS t
    ON t.course_id = e.course_id
LEFT JOIN completed AS d
    ON d.course_id = e.course_id
   AND d.student_id = e.student_id
ORDER BY e.student_id, e.course_id;
```

### 21.5. Kết quả dự kiến

| student_id | course_id | total_lessons | completed_lessons | completion_percent |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 2 | 2 | 100.0 |
| 1 | 20 | 2 | 1 | 50.0 |
| 2 | 10 | 2 | 1 | 50.0 |
| 2 | 20 | 2 | 2 | 100.0 |
| 3 | 20 | 2 | 1 | 50.0 |
| 4 | 30 | 1 | 0 | 0.0 |

### 21.6. Vì sao dùng `NULLIF`?

`NULLIF(x, 0)` trả `NULL` nếu `x=0`. Nhờ đó một khóa **chưa có bài** không bị chia cho 0; tỷ lệ sẽ là `NULL` (không áp dụng) thay vì một con số giả. Nếu nghiệp vụ cần hiển thị 0%, phải **quyết định rõ ý nghĩa** rồi xử lý ở tầng trình bày hoặc biểu thức thích hợp.

### 21.7. Phân biệt «hoàn thành» và «đã ghi danh»

Truy vấn bắt đầu từ `enrollments`, tức chỉ tính **cặp học viên–khóa học đã ghi danh**. Nếu muốn tính người học tự truy cập bài mà chưa ghi danh, cần thay định nghĩa nguồn và ràng buộc nghiệp vụ. Điều quan trọng là **nêu điều kiện thuộc tập mẫu** trước khi viết SQL.

## 22. JOIN nhiều bảng chi tiết: bẫy đếm nhân bản

Giả sử muốn mỗi học viên có:

- Số lượt ghi danh.
- Số lượt nộp bài.

Một truy vấn dễ viết nhưng **sai**:

```sql
-- SAI: hai quan hệ một-nhiều bị nhân chéo trên cùng student.
SELECT
    s.student_id,
    COUNT(e.course_id) AS enrollment_count,
    COUNT(sub.submission_id) AS submission_count
FROM students AS s
LEFT JOIN enrollments AS e
    ON e.student_id = s.student_id
LEFT JOIN submissions AS sub
    ON sub.student_id = s.student_id
GROUP BY s.student_id
ORDER BY s.student_id;
```

Với An:

- `enrollments` có 2 hàng.
- `submissions` có 2 hàng.
- Kết quả sau join theo student có **2 × 2 = 4 hàng**.

Truy vấn trên sẽ cho An `enrollment_count=4` và `submission_count=4` thay vì **2 và 2**.

### 22.1. Vì sao `COUNT(DISTINCT ...)` không phải giải pháp tổng quát?

Trong trường hợp này, `COUNT(DISTINCT e.course_id)` và `COUNT(DISTINCT sub.submission_id)` có thể sửa **hai phép đếm định danh riêng**. Nhưng:

- Một phép `SUM(sub.points)` vẫn bị lặp theo số enrollment.
- Việc dùng DISTINCT trên điểm số có thể xóa các điểm bằng nhau hợp lệ.
- Càng thêm nhiều bảng chi tiết, grain càng khó suy luận.

**Cách mạnh hơn** là tính mỗi KPI ở **grain riêng** trước rồi ghép kết quả.

### 22.2. Tiền tổng hợp từng nguồn

```sql
WITH enrollment_counts AS (
    SELECT student_id, COUNT(*) AS enrollment_count
    FROM enrollments
    GROUP BY student_id
),
submission_counts AS (
    SELECT student_id, COUNT(*) AS submission_count
    FROM submissions
    GROUP BY student_id
)
SELECT
    s.student_id,
    s.full_name,
    COALESCE(ec.enrollment_count, 0) AS enrollment_count,
    COALESCE(sc.submission_count, 0) AS submission_count
FROM students AS s
LEFT JOIN enrollment_counts AS ec
    ON ec.student_id = s.student_id
LEFT JOIN submission_counts AS sc
    ON sc.student_id = s.student_id
ORDER BY s.student_id;
```

| student_id | full_name | enrollment_count | submission_count |
| ---: | --- | ---: | ---: |
| 1 | An | 2 | 2 |
| 2 | Bình | 2 | 2 |
| 3 | Chi | 1 | 1 |
| 4 | Dũng | 1 | 0 |

Mỗi CTE có **tối đa một hàng trên mỗi `student_id`**, vì vậy ghép về `students` không còn nhân bản số lượng từ các nguồn chi tiết.

### 22.3. Quy tắc grain trước JOIN

Với mỗi bảng/CTE sắp join, hãy ghi:

```text
students:             1 hàng / student_id
enrollment_counts:    0..1 hàng / student_id
submission_counts:    0..1 hàng / student_id

JOIN theo student_id → vẫn 1 hàng / student_id
```

Đây là một kiểu **chứng minh bằng ràng buộc duy nhất**, thường đáng tin hơn thêm `DISTINCT` thử đến khi số hàng «trông đúng».

## 23. Truy vấn con và CTE: tách bài toán thành các bước

Khi cần một báo cáo nhiều lớp, có thể tách truy vấn thành **truy vấn con** hoặc **common table expression (CTE)** bằng `WITH`. Chúng giúp diễn tả kết quả trung gian theo **grain và hợp đồng** rõ ràng.

### 23.1. Truy vấn con trong `FROM`

```sql
SELECT
    c.course_id,
    c.title,
    x.enrolled_students
FROM courses AS c
JOIN (
    SELECT course_id, COUNT(*) AS enrolled_students
    FROM enrollments
    GROUP BY course_id
) AS x
    ON x.course_id = c.course_id
ORDER BY c.course_id;
```

Truy vấn con `x` có **một hàng cho mỗi course_id** có lượt ghi danh. Vì dùng `JOIN`, khóa không có enrollment sẽ bị loại; nếu muốn giữ khóa đó, thay thành `LEFT JOIN` và dùng `COALESCE` phù hợp.

### 23.2. CTE tương đương về cách tổ chức logic

```sql
WITH counts AS (
    SELECT course_id, COUNT(*) AS enrolled_students
    FROM enrollments
    GROUP BY course_id
)
SELECT
    c.course_id,
    c.title,
    COALESCE(x.enrolled_students, 0) AS enrolled_students
FROM courses AS c
LEFT JOIN counts AS x
    ON x.course_id = c.course_id
ORDER BY c.course_id;
```

CTE giúp đặt tên cho **đơn vị tính toán**, giảm lồng ngoặc và hỗ trợ kiểm tra từng đoạn. Tuy nhiên, CTE **không tự được materialize** ở mọi DBMS/phiên bản và không bảo đảm nhanh hơn subquery; optimizer có thể inline hoặc xử lý khác tùy hệ.

### 23.3. Truy vấn con trong `WHERE`

```sql
SELECT student_id, full_name
FROM students
WHERE student_id IN (
    SELECT student_id
    FROM enrollments
    WHERE course_id = 20
)
ORDER BY student_id;
```

Kết quả là An, Bình, Chi. Với predicate tồn tại, `EXISTS` cũng phù hợp và thường rõ quan hệ hơn nếu có điều kiện tương quan nhiều cột.

### 23.4. Truy vấn con vô hướng (*scalar subquery*)

```sql
SELECT
    s.student_id,
    s.full_name,
    (
        SELECT COUNT(*)
        FROM enrollments AS e
        WHERE e.student_id = s.student_id
    ) AS courses_enrolled
FROM students AS s
ORDER BY s.student_id;
```

Mỗi học viên được đếm số khóa đã ghi danh. Đây là một diễn đạt dễ đọc; optimizer có thể decorrelate hoặc thực hiện theo chiến lược khác. Với dữ liệu lớn, cần xem execution plan thay vì đoán «subquery chạy lại từng hàng nên chắc chắn chậm».

### 23.5. Truy vấn con trả nhiều hàng ở nơi chỉ cho phép một giá trị

Một scalar subquery phải trả **không quá một hàng** theo hợp đồng SQL/DBMS. Nếu trả nhiều hàng, DBMS có thể báo lỗi. Đừng tự sửa bằng `LIMIT 1` khi chưa xác định **bản ghi nào có ý nghĩa** và thứ tự quyết định là gì.

## 24. Window functions: tính theo nhóm nhưng giữ các hàng chi tiết

`GROUP BY` thường gom nhiều hàng thành **một hàng mỗi nhóm**. **Window function** tính chỉ số trên tập hàng liên quan (*window/partition*) nhưng vẫn có thể **giữ từng hàng chi tiết**.

### 24.1. So sánh hai câu hỏi

**GROUP BY:** «mỗi học viên có bao nhiêu lượt nộp?»

```sql
SELECT student_id, COUNT(*) AS submissions_count
FROM submissions
GROUP BY student_id
ORDER BY student_id;
```

**Window:** «liệt kê từng lượt nộp và kèm số lượt của chính học viên đó».

```sql
SELECT
    submission_id,
    student_id,
    lesson_id,
    COUNT(*) OVER (PARTITION BY student_id) AS submissions_of_student
FROM submissions
ORDER BY student_id, submission_id;
```

| submission_id | student_id | lesson_id | submissions_of_student |
| ---: | ---: | ---: | ---: |
| 1001 | 1 | 101 | 2 |
| 1002 | 1 | 101 | 2 |
| 1003 | 2 | 101 | 2 |
| 1004 | 2 | 201 | 2 |
| 1005 | 3 | 201 | 1 |

### 24.2. `PARTITION BY` khác `GROUP BY`

`PARTITION BY student_id` xác định **nhóm để tính window**, nhưng **không gom hàng đầu ra**. Nếu muốn một hàng mỗi student, dùng `GROUP BY` hoặc chọn hàng đại diện bằng quy tắc rõ.

### 24.3. Xếp hạng trong từng nhóm

```sql
SELECT
    submission_id,
    student_id,
    submitted_at,
    ROW_NUMBER() OVER (
        PARTITION BY student_id
        ORDER BY submitted_at DESC, submission_id DESC
    ) AS rn
FROM submissions
ORDER BY student_id, rn;
```

`ROW_NUMBER` đánh số các lượt nộp trong mỗi student, mới nhất trước. Điều kiện `submission_id DESC` dùng làm tie-breaker nếu timestamp trùng.

### 24.4. `RANK` với `DENSE_RANK`

Khi xếp hạng các giá trị có bằng điểm:

- `ROW_NUMBER` phân biệt từng hàng theo thứ tự đã chọn.
- `RANK` cho các hàng bằng nhau cùng hạng và **có thể bỏ số hạng tiếp theo**.
- `DENSE_RANK` cho các hàng bằng nhau cùng hạng nhưng **không bỏ số hạng**.

Để một kết quả ổn định, phải xác định **thứ tự đối với giá trị bằng nhau** và cách xử lý null theo bài toán.

### 24.5. Window frame với tổng lũy kế

```sql
SELECT
    student_id,
    submission_id,
    submitted_at,
    COUNT(*) OVER (
        PARTITION BY student_id
        ORDER BY submitted_at, submission_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_submissions
FROM submissions
ORDER BY student_id, submitted_at, submission_id;
```

Với An, số lũy kế theo hai lượt lần lượt là 1, 2. Ghi tường minh **`ROWS BETWEEN...`** để giảm nhầm với frame mặc định kiểu `RANGE` và các hàng đồng hạng thời gian.

### 24.6. Không đặt window function trực tiếp trong `WHERE`

Theo ngữ nghĩa SQL, window functions được tính sau những bước lọc/nhóm phù hợp; muốn lọc `rn = 1`, thường cần **CTE/subquery**:

```sql
WITH ranked AS (
    SELECT
        submission_id,
        student_id,
        lesson_id,
        submitted_at,
        ROW_NUMBER() OVER (
            PARTITION BY student_id, lesson_id
            ORDER BY submitted_at DESC, submission_id DESC
        ) AS rn
    FROM submissions
)
SELECT student_id, lesson_id, submission_id, submitted_at
FROM ranked
WHERE rn = 1
ORDER BY student_id, lesson_id;
```

## 25. «Lần nộp mới nhất» và cách tránh sai grain

Yêu cầu: «mỗi cặp học viên–bài học, lấy **lần nộp mới nhất**».

### 25.1. Vì sao `MAX(submitted_at)` chưa đủ?

```sql
SELECT student_id, lesson_id, MAX(submitted_at) AS latest_at
FROM submissions
GROUP BY student_id, lesson_id;
```

Câu trên trả đúng **thời điểm mới nhất**, nhưng **không trả toàn bộ hàng nộp tương ứng** một cách đơn giản. Nếu có hai submission cùng timestamp, join ngược về bảng nguồn theo timestamp có thể trả **hai hàng**.

### 25.2. `ROW_NUMBER` với tie-breaker

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY student_id, lesson_id
            ORDER BY submitted_at DESC, submission_id DESC
        ) AS rn
    FROM submissions AS s
)
SELECT
    submission_id,
    student_id,
    lesson_id,
    status,
    points,
    submitted_at
FROM ranked
WHERE rn = 1
ORDER BY student_id, lesson_id;
```

Với dữ liệu mẫu, lần mới nhất của **An, bài 101** là submission **1002** có điểm **10**.

### 25.3. «Mới nhất» khác «điểm cao nhất»

Một hệ thống có thể chọn:

- Lần nộp mới nhất, kể cả đang chờ chấm.
- Điểm cao nhất trong các lần `GRADED`.
- Điểm của một lần nộp được giáo viên chọn làm chính thức.

Không thể dùng một câu SQL duy nhất cho ba yêu cầu mà không quyết định **quy tắc nghiệp vụ**. Đặc biệt, «mới nhất» theo `submitted_at` cần tie-breaker nếu timestamp có thể trùng.

### 25.4. Cách khác tùy PostgreSQL

PostgreSQL có cú pháp mở rộng `DISTINCT ON` hữu ích cho việc lấy một hàng đầu theo mỗi nhóm khi có `ORDER BY` phù hợp. Nhưng vì **không phải SQL phổ quát**, window `ROW_NUMBER` là ví dụ dễ chuyển đổi sang nhiều hệ quản trị hơn.

## 26. Tổng hợp theo ngày/tháng và tránh nhầm với timestamp

Yêu cầu: «đếm số lượt nộp mỗi ngày theo UTC».

```sql
SELECT
    (submitted_at AT TIME ZONE 'UTC')::DATE AS submission_day_utc,
    COUNT(*) AS submissions_count
FROM submissions
GROUP BY (submitted_at AT TIME ZONE 'UTC')::DATE
ORDER BY submission_day_utc;
```

Với dữ liệu mẫu:

| submission_day_utc | submissions_count |
| --- | ---: |
| 2026-11-11 | 2 |
| 2026-11-12 | 2 |
| 2026-11-13 | 1 |

### 26.1. Múi giờ phải là một phần của hợp đồng

Từ «hôm nay» không mang một mốc thời gian tuyệt đối cho mọi học viên trên thế giới. Với khóa học quốc tế, báo cáo có thể dùng:

- Ngày UTC cho hệ thống và audit.
- Ngày theo múi giờ của người học.
- Ngày theo múi giờ đơn vị đào tạo.

Mỗi lựa chọn có thể tạo **nhóm khác nhau** cho một sự kiện sát nửa đêm. Khi nói «theo ngày», cần ghi rõ **múi giờ và quy tắc lịch**.

### 26.2. Nhóm theo biểu thức có thể ảnh hưởng index

`GROUP BY (submitted_at AT TIME ZONE 'UTC')::DATE` có thể yêu cầu DB tính biểu thức cho nhiều hàng. Với dữ liệu lớn, cân nhắc **lọc khoảng thời gian trước**, index phù hợp, cột tổng hợp/materialized view hoặc expression index nếu hệ quản trị hỗ trợ.

Không nên tự khẳng định «GROUP BY theo ngày luôn dùng index `submitted_at` nhanh nhất»; cần đọc plan và đo.

### 26.3. Ngày không có dữ liệu không tự có hàng 0

Nếu không có submission vào ngày 14/11, `GROUP BY` trên `submissions` sẽ **không sinh một hàng 14/11 với 0**. Muốn biểu đồ đầy đủ mọi ngày, cần một **bảng/calendar series** rồi `LEFT JOIN` kết quả tổng hợp vào lịch.

Trong PostgreSQL, `generate_series` có thể tạo dãy ngày theo cách phù hợp; đó là **tính năng hệ quản trị**, không phải một bảng tự có trong mọi SQL.

## 27. Nhiều cấp tổng hợp: `ROLLUP` và `GROUPING SETS`

Một dashboard có thể cần:

- Số lượt nộp theo học viên.
- Tổng số lượt nộp toàn hệ thống.

Ta có thể chạy hai truy vấn, hoặc dùng **grouping sets** nếu DBMS hỗ trợ:

```sql
SELECT
    student_id,
    COUNT(*) AS submissions_count
FROM submissions
GROUP BY GROUPING SETS ((student_id), ());
```

Kết quả về mặt logic gồm nhóm học viên 1:2, 2:2, 3:1 và một hàng **tổng 5**. Khi tổng hợp toàn cục, `student_id` ở hàng tổng có thể là `NULL`.

### 27.1. Cần phân biệt NULL thật với hàng tổng

Nếu cột nhóm thật cũng có thể null, không thể chỉ nhìn `student_id IS NULL` mà kết luận đó là hàng tổng. Những DBMS hỗ trợ `GROUPING(...)` cung cấp cơ chế phân biệt hàng được tạo bởi tổng hợp cấp cao với giá trị null thực của nhóm.

### 27.2. `ROLLUP`

`ROLLUP(region, status)` theo mô hình SQL hỗ trợ có thể tạo:

- Nhóm theo `region, status`.
- Tổng theo `region`.
- Tổng toàn cục.

Không nên lấy ví dụ này làm bằng chứng mọi DBMS hỗ trợ cùng cú pháp hoặc cùng kiểu kết quả. Với người mới, hãy hiểu thật chắc **GROUP BY thông thường** trước khi mở rộng báo cáo nhiều tầng.

### 27.3. Tổng của trung bình có thể sai

Nếu một vùng có 2 bài điểm 8, 10 (trung bình 9) và vùng khác có 1 bài điểm 7 (trung bình 7), **trung bình đơn giản của hai số trung bình là 8**, trong khi trung bình tất cả ba bài là `(8+10+7)/3 ≈ 8.33`.

Khi tổng hợp nhiều tầng, cần mang theo **tổng và số lượng** nếu muốn tính trung bình có trọng số, không lấy `AVG` của các `AVG` một cách máy móc.

## 28. Tối ưu truy vấn: kế hoạch thực thi, chỉ mục và chi phí

SQL mô tả **kết quả muốn lấy**, còn DBMS chọn **cách tạo ra kết quả**. Một truy vấn có thể có nhiều chiến lược vật lý với chi phí khác nhau.

### 28.1. Một số thao tác trong execution plan

| Thuật ngữ | Ý nghĩa khái niệm | Khi nào có thể hữu ích |
| --- | --- | --- |
| **Sequential/Full scan** | Duyệt nhiều/trọn bảng | Bảng nhỏ hoặc cần phần lớn hàng |
| **Index scan/seek** | Dựa trên cấu trúc index để tìm vị trí/hàng | Predicate chọn lọc, join key, range |
| **Nested-loop join** | Với mỗi bên ngoài, tìm các hàng bên trong | Input ngoài nhỏ và lookup trong hiệu quả |
| **Hash join** | Xây hash table cho một phía rồi dò phía còn lại | Equality join trên tập dữ liệu thích hợp |
| **Merge join** | Ghép hai input đã được sắp theo khóa | Dữ liệu đã sắp/index phù hợp |
| **Hash aggregate** | Gom nhóm bằng cấu trúc hash | Nhiều nhóm, đủ bộ nhớ theo plan |
| **Sort/Group aggregate** | Sắp rồi nhóm theo khóa | Có thể tận dụng thứ tự/index phù hợp |
| **Sort / Top-N** | Tạo thứ tự kết quả | `ORDER BY`, giới hạn trang, ranking |

Không có quy tắc «index scan luôn tốt hơn full scan». Nếu truy vấn lấy gần hết bảng, duyệt tuần tự có thể tiết kiệm công việc hơn nhiều lần truy cập ngẫu nhiên.

### 28.2. `EXPLAIN` trong PostgreSQL

```sql
EXPLAIN
SELECT s.student_id, s.full_name, COUNT(e.course_id)
FROM students AS s
LEFT JOIN enrollments AS e
    ON e.student_id = s.student_id
GROUP BY s.student_id, s.full_name;
```

`EXPLAIN` cho biết **kế hoạch dự kiến**. Trong PostgreSQL, `EXPLAIN ANALYZE` thực sự chạy truy vấn để đo các bước, nên cần thận trọng với **truy vấn thay đổi dữ liệu** hoặc workload production.

Các con số estimated cost **không đơn giản là mili giây**. Phải đọc row estimates, actual rows/timing khi có, số loops, memory/spill và môi trường cache.

### 28.3. Chỉ mục theo khóa join/lọc

Ví dụ:

```sql
CREATE INDEX idx_enrollments_course
    ON enrollments (course_id);

CREATE INDEX idx_submissions_student_time
    ON submissions (student_id, submitted_at DESC, submission_id DESC);

CREATE INDEX idx_submissions_time
    ON submissions (submitted_at);
```

Những index này là **ý tưởng lựa chọn**, không phải khuyến nghị tạo cả ba trên mọi DB sản xuất. PK đã tạo các index tương ứng theo DBMS thường gặp; những index mới còn tăng **chi phí ghi, bộ nhớ và dung lượng đĩa**.

### 28.4. Composite index và thứ tự cột

Chỉ mục `(student_id, submitted_at DESC, submission_id DESC)` có thể hữu ích khi truy vấn **lọc theo student_id và đọc các submission theo thứ tự thời gian**. Một câu chỉ lọc riêng `submitted_at` có thể không hưởng cùng mức lợi ích từ vị trí cột thứ hai tùy DBMS và kế hoạch.

Chọn index cần dựa vào **workload thực, selectivity, thứ tự tìm kiếm và dạng join**, không chỉ liệt kê tất cả cột vào index.

### 28.5. Sargability: predicate có thể dùng đường tìm kiếm

Điều kiện trên cột:

```sql
WHERE submitted_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND submitted_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
```

thường dễ cho optimizer xem xét range scan hơn điều kiện tính hàm trên **mỗi giá trị cột** rồi so với một ngày, nếu chỉ mục phù hợp và không có expression index. Nhưng việc index có được chọn hay không vẫn phụ thuộc cardinality/cost.

### 28.6. Số hàng ước lượng sai và join plan

Optimizer dự đoán số hàng sau lọc/join bằng **thống kê dữ liệu**. Nếu phân phối khóa thay đổi mạnh, các row estimates có thể sai và kế hoạch có thể kém.

Khi tối ưu nên kiểm tra:

1. Truy vấn có đúng ngữ nghĩa không?
2. Số hàng sau mỗi join có nở ngoài dự kiến không?
3. Statistics/index có phù hợp và được cập nhật không?
4. Có sort/hash spill do thiếu bộ nhớ không?
5. DB đang chờ I/O, lock hay CPU?

Không tối ưu một câu SQL **đếm sai** thành «nhanh hơn» trước khi sửa đúng kết quả.

### 28.7. Độ phức tạp lý thuyết và thực tế

Một nested-loop join ngây thơ giữa hai tập `m` và `n` có thể phải kiểm tra tới `O(mn)` cặp. Hash join theo mô hình hợp lệ có thể có chi phí xây/dò gần `O(m+n)` kỳ vọng cho một số equality joins, đổi lại cần bộ nhớ và xử lý collision/spill.

Chi phí thực tế còn phụ thuộc **disk/page I/O, cache, phân bố khóa, parallelism và index**, nên Big-O giúp hiểu tăng trưởng nhưng chưa đủ dự đoán độ trễ production.

## 29. Giao dịch và tính nhất quán của báo cáo

Khi dữ liệu đang được cập nhật đồng thời, hai phép `SELECT` liên tiếp có thể không nhìn thấy cùng một trạng thái.

### 29.1. Ví dụ báo cáo hai bước

```text
Thời điểm 1: đọc tổng số enrollment = 6.
Thời điểm 2: người dùng ghi danh thêm một khóa và transaction commit.
Thời điểm 3: đọc phân bổ theo khóa, tổng bằng 7.
```

Nếu hai kết quả được ghép thành cùng dashboard mà không xác định snapshot, số tổng và số chi tiết có thể **không khớp**. Điều này không nhất thiết là lỗi SQL syntax; đó có thể là sự khác nhau về **thời điểm quan sát**.

### 29.2. Isolation level

Những mức cô lập như **READ COMMITTED, REPEATABLE READ, SERIALIZABLE** được các DBMS triển khai theo những cơ chế/quy tắc cụ thể. Có hệ dùng MVCC để cung cấp snapshot; một số thao tác vẫn có đặc điểm locking riêng.

**Không nên coi mọi DBMS có cùng hành vi của các mức isolation chỉ vì cùng tên**. Khi yêu cầu «báo cáo nhất quán ở một thời điểm», cần đọc hợp đồng của hệ quản trị đang dùng và thiết kế giao dịch phù hợp.

### 29.3. Một transaction read-only trong PostgreSQL

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT COUNT(*) FROM enrollments;

SELECT course_id, COUNT(*)
FROM enrollments
GROUP BY course_id
ORDER BY course_id;

COMMIT;
```

Trong PostgreSQL, giao dịch `REPEATABLE READ` sử dụng snapshot nhất quán theo mô hình MVCC để những câu đọc thích hợp trong cùng transaction nhìn thấy một tập dữ liệu ổn định. Đoạn mã **minh họa cách nêu yêu cầu snapshot**, không phải lời khuyên luôn giữ transaction đọc dài trong production.

### 29.4. Dữ liệu replicate hoặc cache có thể trễ

Nếu một dashboard đọc từ **read replica** bất đồng bộ, dữ liệu có thể chậm hơn primary. Một giao dịch trên replica không tự đảm bảo nó đã nhận mọi commit mới nhất.

Khi nghiệp vụ cần **read-after-write**, hệ thống phải chọn đường đọc/phương án đồng bộ phù hợp, không chỉ chỉnh SQL query.

### 29.5. Báo cáo lớn và thời gian giữ snapshot

Một truy vấn/transaction lâu có thể giữ tài nguyên, tăng áp lực lưu phiên bản và ảnh hưởng vận hành tùy DBMS. Cần đo và chọn phạm vi snapshot phù hợp; đôi khi một bảng số liệu tổng hợp được duy trì theo giao dịch sẽ hiệu quả hơn chạy lại nhiều join lớn cho mỗi request.

## 30. An toàn truy vấn: SQL injection và phân quyền

Một truy vấn đúng phép toán vẫn nguy hiểm nếu xây bằng cách **nối trực tiếp dữ liệu người dùng vào chuỗi SQL**.

### 30.1. Mẫu sai

```python
# KHÔNG DÙNG: dữ liệu untrusted được ghép vào câu SQL.
student_id = user_input
query = "SELECT * FROM students WHERE student_id = " + student_id
```

Nếu `user_input` không được ràng buộc đúng, câu SQL có thể bị thay đổi cấu trúc. Không giải quyết SQL injection chỉ bằng cách thêm dấu nháy thủ công.

### 30.2. Parameterized query

```python
# Ví dụ với driver Python theo phong cách paramstyle %s
# như psycopg; kết nối cursor đã được tạo theo quyền phù hợp.
cursor.execute(
    """
    SELECT student_id, full_name
    FROM students
    WHERE student_id = %s
    """,
    (student_id,),
)
rows = cursor.fetchall()
```

Driver truyền tham số như **giá trị**, tách khỏi cấu trúc câu SQL theo API của nó. Dấu placeholder thay đổi theo driver (`%s`, `?`, `:name`...), vì vậy không sao chép nguyên sang mọi thư viện.

### 30.3. Không phải placeholder thay được tên cột/bảng

Tham số giá trị thường **không dùng để thay identifier** như tên bảng hoặc hướng sắp xếp `ASC/DESC`. Nếu API cho phép người dùng chọn cột, phải đối chiếu **allowlist của các tên cột hợp lệ** rồi xây câu SQL bằng cơ chế quote identifier an toàn do driver cung cấp khi cần.

### 30.4. Phân quyền dữ liệu không đến từ bộ lọc giao diện

Nếu API nhận `student_id` từ trình duyệt rồi truy vấn bảng `submissions`, không được coi việc có `WHERE student_id = :requested_id` là đủ khi người dùng có thể yêu cầu ID người khác. Cần kiểm tra **user identity/authorization** và ranh giới tenant ở tầng phù hợp.

Một số DBMS có cơ chế như row-level security; dù dùng hay không, **tính đúng truy vấn** và **quyền ai được xem kết quả** là hai hợp đồng phải được bảo vệ.

### 30.5. Giới hạn tài nguyên

API tìm kiếm nên có:

- Giới hạn trang/kích thước kết quả.
- Deadline hoặc statement timeout phù hợp.
- Chính sách filter/sort được phép.
- Giám sát query chậm và tránh trả mọi cột nhạy cảm.
- Cơ chế chống lạm dụng/tải quá mức.

Không để một người dùng yêu cầu báo cáo `CROSS JOIN` khổng lồ hoặc truy vấn không giới hạn làm nghẽn DB dùng chung.

## 31. Xây API báo cáo hoàn thành đúng ngữ nghĩa

Ví dụ yêu cầu: «API trả danh sách các khóa học học viên đã ghi danh cùng tổng bài, số bài hoàn thành và tỷ lệ».

### 31.1. Hợp đồng dữ liệu đầu ra

```json
{
  "student_id": 2,
  "courses": [
    {
      "course_id": 10,
      "total_lessons": 2,
      "completed_lessons": 1,
      "completion_percent": 50.0
    },
    {
      "course_id": 20,
      "total_lessons": 2,
      "completed_lessons": 2,
      "completion_percent": 100.0
    }
  ]
}
```

Đây là **đầu ra minh họa** của logic SQL ở mục 21, không phải response đã gọi từ dịch vụ thật.

### 31.2. Các quyết định nghiệp vụ cần ghi

1. Tỷ lệ tính trên toàn bộ bài hay chỉ bài đã mở?
2. Thế nào là «hoàn thành» nếu bài học có trạng thái pass/fail nhiều lần?
3. Nếu khóa chưa có bài, tỷ lệ là `NULL`/«chưa áp dụng» hay 0?
4. Có loại bài đã bị xóa/ẩn khỏi mẫu số không?
5. Học viên chưa ghi danh có xuất hiện không?
6. Dữ liệu phải đọc **ngay sau commit** hay được phép trễ?
7. Có giới hạn quyền cho học viên xem khóa của người khác không?

SQL **không tự quyết định** các quy tắc đó. Khi đề bài không rõ, hai câu SQL khác nhau có thể cùng chạy chính xác nhưng trả **hai chỉ số khác nghĩa**.

### 31.3. Không dùng kết quả GROUP BY làm thứ tự hiển thị

Truy vấn báo cáo cần có `ORDER BY c.title, c.course_id` hoặc một thứ tự nghiệp vụ được chỉ định. Thứ tự nhóm do hash/sort aggregate trong execution plan **không phải API contract**.

### 31.4. Dữ liệu lớn: tránh N+1 query

Một cách kém hiệu quả là:

```text
1 truy vấn lấy 100 khóa
→ 100 truy vấn đếm bài mỗi khóa
→ 100 truy vấn đếm bài hoàn thành mỗi khóa
```

Đây là một dạng **N+1** hoặc hơn, có thể tăng đáng kể round trips tới DB. Tùy workload, truy vấn tổng hợp/CTE theo tập khóa có thể giảm số lượt gọi. Tuy nhiên, một truy vấn khổng lồ với JOIN sai cũng có thể tệ; cần thiết kế đúng grain và **đo trên workload thực**.

### 31.5. Cache kết quả tổng hợp

Một dashboard truy cập thường xuyên có thể cache số liệu, nhưng phải chọn:

- Cache key gồm những ranh giới nào (student, course, quyền, version)?
- TTL và invalidation khi có lượt hoàn thành mới?
- Có thể trả dữ liệu hơi cũ không?
- Cache có giữ dữ liệu không được phép của tenant khác không?

Tính bền của DB và độ tươi của cache là **hai đặc tính riêng**; không được xem một response nhanh như chứng minh nó mới nhất.

## 32. Quy trình chẩn đoán một báo cáo SQL sai

Khi dashboard hiển thị «4 lượt ghi danh» cho An dù dữ liệu chỉ có 2, hãy điều tra theo thứ tự:

### 32.1. Xác định chỉ số thực sự

Viết thành lời: «Mỗi học viên, đếm **những cặp học viên–khóa học** khác nhau trong `enrollments`». Không dùng từ chung chung «số khóa» nếu bảng có thể lưu lịch sử ghi danh/hủy ghi danh theo nhiều bản ghi.

### 32.2. Kiểm tra dữ liệu nguồn riêng lẻ

```sql
SELECT *
FROM enrollments
WHERE student_id = 1
ORDER BY course_id;

SELECT *
FROM submissions
WHERE student_id = 1
ORDER BY submission_id;
```

Trong mẫu, mỗi bảng có **2 hàng** cho An.

### 32.3. Đếm hàng sau từng bước JOIN

```sql
SELECT
    e.course_id,
    sub.submission_id
FROM enrollments AS e
JOIN submissions AS sub
    ON sub.student_id = e.student_id
WHERE e.student_id = 1
ORDER BY e.course_id, sub.submission_id;
```

Kết quả có bốn cặp:

```text
(10,1001), (10,1002),
(20,1001), (20,1002)
```

Trên dữ liệu, phép join **không gắn submission với một course cụ thể**, nên cùng một submission được ghép với mọi enrollment của An. Nếu mục tiêu chỉ là hai KPI độc lập, hãy **tổng hợp trước theo student**.

### 32.4. Kiểm tra kiểu JOIN và vị trí predicate

Một `LEFT JOIN` bị thêm điều kiện phía phải trong `WHERE` có thể làm khóa không có bài **biến mất**. Kiểm tra điều kiện đó cần lọc cặp phù hợp hay cần lọc hàng đầu ra.

### 32.5. Kiểm tra `NULL` và phép đếm

- `COUNT(*)` đếm cả hàng null-padded của outer join.
- `COUNT(points)` bỏ bài đang chờ chấm.
- `AVG(points)` bỏ null, không chia cho số submission tổng.
- `NOT IN` có thể có UNKNOWN khi tập vế phải chứa null.

### 32.6. Kiểm tra thời gian và snapshot

Nếu kết quả lúc đúng lúc sai:

- Có transaction khác đang ghi không?
- Các truy vấn báo cáo có cùng snapshot không?
- Có read replica trễ hay cache cũ không?
- Múi giờ và khoảng ngày đang tính có đúng không?

### 32.7. Chỉ tối ưu sau khi kết quả đúng

Sau khi tìm đúng nguyên nhân, mới dùng plan, index và benchmark. **Index không sửa một phép JOIN sai quan hệ**, cũng không sửa một phép chia nhầm mẫu số.

## 33. Bài tập tự luyện kèm đáp án gợi ý

Các bài tập dùng **sáu bảng và dữ liệu mẫu ở mục 2**, trừ khi đề nêu tình huống giả định khác. Hãy tự dự đoán kết quả trước khi đọc đáp án; đặc biệt chú ý **grain, NULL, số hàng và thứ tự**.

### Bài 1 — Khóa và grain

Một hàng `lesson_progress` đại diện cho điều gì? Vì sao khóa chính `(student_id, lesson_id)` hữu ích khi đếm số bài đã hoàn thành?

**Đáp án:** một cặp học viên–bài học đã hoàn thành theo dữ liệu hiện hành. Khóa ghép ngăn một cặp được ghi lặp trong bảng, giúp `COUNT(*)` theo student/course có ý nghĩa đếm bài duy nhất, miễn các quy tắc nghiệp vụ còn lại được duy trì đúng.

### Bài 2 — `SELECT` và thứ tự

`SELECT full_name FROM students;` có bảo đảm trả lần lượt An, Bình, Chi, Dũng không? Muốn thứ tự theo ID cần viết gì?

**Đáp án:** không có `ORDER BY` thì không được dựa vào thứ tự; dùng:

```sql
SELECT full_name
FROM students
ORDER BY student_id;
```

### Bài 3 — Đa tập và `DISTINCT`

`SELECT region FROM students` trả mấy hàng? `SELECT DISTINCT region FROM students` trả mấy giá trị?

**Đáp án:** câu đầu 4 hàng, `TP.HCM` xuất hiện hai lần; câu sau 3 vùng khác nhau.

### Bài 4 — Lọc điều kiện điểm

Liệt kê ID những submission đã chấm và có điểm ít nhất 8. Viết predicate.

**Đáp án:**

```sql
SELECT submission_id
FROM submissions
WHERE status = 'GRADED' AND points >= 8
ORDER BY submission_id;
```

Kết quả: **1001, 1002, 1005**.

### Bài 5 — `AND` và `OR`

Bạn muốn lấy (bài đã chấm điểm ít nhất 9) **hoặc** (mọi bài đang chờ chấm). Vì sao cần ngoặc?

**Đáp án:** ngoặc chỉ rõ hai nhóm điều kiện:

```sql
WHERE (status = 'GRADED' AND points >= 9)
   OR status = 'PENDING'
```

Trong mẫu có 1002, 1004, 1005. Khi chỉnh predicate, không nên phụ thuộc vào trí nhớ về độ ưu tiên toán tử.

### Bài 6 — `NULL`

Vì sao `WHERE points = NULL` không tìm được bài 1004? Cách đúng?

**Đáp án:** so sánh `= NULL` cho UNKNOWN; dùng `WHERE points IS NULL`.

### Bài 7 — `COUNT`

Đoán `COUNT(*)` và `COUNT(points)` của `submissions`.

**Đáp án:** 5 và 4; hàng 1004 có `points=NULL` nên chỉ bị loại khỏi `COUNT(points)`.

### Bài 8 — `AVG` và dữ liệu thiếu

Điểm của các submission đã chấm là 8, 10, 7, 9. `AVG(points)` trên toàn bảng trả gì?

**Đáp án:** `(8+10+7+9)/4=8.5`. Hàng null không nằm trong mẫu số; nếu thay null bằng 0 sẽ đổi định nghĩa thống kê.

### Bài 9 — Nhóm theo khóa học

Viết SQL đếm số lượt ghi danh của mỗi khóa, kết quả bao nhiêu?

**Đáp án:**

```sql
SELECT course_id, COUNT(*) AS n
FROM enrollments
GROUP BY course_id
ORDER BY course_id;
```

Khóa 10:2, khóa 20:3, khóa 30:1.

### Bài 10 — `HAVING`

Chỉ giữ những khóa có ít nhất 2 học viên. Vì sao không đặt `COUNT(*) >= 2` trong `WHERE`?

**Đáp án:** `WHERE` lọc hàng trước nhóm; `HAVING` lọc kết quả sau tổng hợp. Các khóa thỏa là **10 và 20**.

### Bài 11 — Đếm khóa không có học viên

Giả sử thêm khóa 40 chưa có enrollment. Với `courses LEFT JOIN enrollments`, `COUNT(*)` và `COUNT(e.student_id)` trả bao nhiêu cho khóa 40?

**Đáp án:** `COUNT(*)=1` vì có hàng trái null-padded; `COUNT(e.student_id)=0` vì không có đối tác phía phải.

### Bài 12 — `ON` so với `WHERE`

Muốn hiện **mọi khóa** và cột ID học viên **1** nếu An ghi danh, nếu không thì null. Đặt `e.student_id=1` ở đâu?

**Đáp án:** đặt điều kiện ở `ON` của `LEFT JOIN`:

```sql
SELECT c.course_id, e.student_id
FROM courses AS c
LEFT JOIN enrollments AS e
    ON c.course_id = e.course_id
   AND e.student_id = 1
ORDER BY c.course_id;
```

Kết quả: `(10,1), (20,1), (30,NULL)`. Đặt `e.student_id=1` trong `WHERE` sẽ loại khóa 30.

### Bài 13 — Inner join và hàng không khớp

Nếu khóa 40 không có enrollment, nó có xuất hiện trong `courses INNER JOIN enrollments` không?

**Đáp án:** không. Inner join chỉ giữ các cặp thỏa điều kiện nối.

### Bài 14 — `FULL OUTER JOIN`

Tập học viên học Python là {1,2}, tập học viên học SQL là {1,2,3}. Full join theo ID trả mấy cặp kết quả?

**Đáp án:** 3 cặp: `(1,1), (2,2), (NULL,3)`. Dũng không ở tập nào nên không xuất hiện.

### Bài 15 — `CROSS JOIN`

Có 4 học viên và 3 khóa. Cross join toàn bộ tạo bao nhiêu cặp?

**Đáp án:** `4×3=12` cặp, vì lấy tích Descartes của hai tập hàng.

### Bài 16 — Semi-join

Liệt kê học viên **có ít nhất một enrollment ở khóa SQL** bằng `EXISTS`. Kết quả?

**Đáp án:** An, Bình, Chi. `EXISTS` hỏi về sự tồn tại nên không nhân bản học viên theo số hàng khớp.

### Bài 17 — Anti-join

Tìm học viên chưa hoàn thành bất kỳ bài nào. Dùng `NOT EXISTS`:

```sql
SELECT student_id
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson_progress AS p
    WHERE p.student_id = s.student_id
);
```

**Đáp án:** `student_id=4`, tức Dũng.

### Bài 18 — `NOT IN` và null

Vì sao `SELECT 4 WHERE 4 NOT IN (1, NULL)` không trả 4?

**Đáp án:** phần so sánh với `NULL` dẫn tới UNKNOWN; toàn predicate không thành TRUE nên `WHERE` loại hàng. Khi có khả năng null, dùng `NOT EXISTS` theo quan hệ thích hợp hoặc xử lý null có chủ đích.

### Bài 19 — Fan-out multiplication

An có 2 enrollment và 2 submission. Join cả hai bảng chi tiết chỉ qua `student_id` tạo bao nhiêu hàng cho An? `COUNT(e.course_id)` và `COUNT(submission_id)` sai thế nào?

**Đáp án:** tạo `2×2=4` hàng. Mỗi phép đếm đều có thể trả 4 thay vì 2. Tiền tổng hợp từng nguồn theo student rồi ghép.

### Bài 20 — Tỷ lệ hoàn thành

Theo dữ liệu mẫu, tính `completed/total` cho cặp (Bình, SQL), (Chi, SQL) và (Dũng, Thuật toán).

**Đáp án:** Bình `2/2=100%`, Chi `1/2=50%`, Dũng `0/1=0%`.

### Bài 21 — Khóa không có bài

Nếu một khóa mới chưa có `lessons`, nên trả tỷ lệ học viên hoàn thành là 100%, 0% hay NULL?

**Đáp án:** phải **định nghĩa nghiệp vụ**. Trong công thức của bài, kết quả là **NULL/không áp dụng** để tránh chia cho 0; không tự giả định 0% hoặc 100%.

### Bài 22 — Tổng số bài hoàn thành theo khóa

Nhóm `lesson_progress JOIN lessons` theo `course_id`, dự đoán số lượt hoàn thành trong từng khóa.

**Đáp án:** Python 3 (An hai, Bình một); SQL 4 (An một, Bình hai, Chi một); Thuật toán 0. Muốn hiện Thuật toán với 0, bắt đầu từ `courses`/`lessons` và left join/tổng hợp phù hợp.

### Bài 23 — `DISTINCT`

`COUNT(DISTINCT student_id)` và `COUNT(*)` trên `submissions` khác nhau thế nào?

**Đáp án:** 3 học viên khác nhau đã nộp so với 5 lượt nộp. Không được dùng hai con số như thể cùng một KPI.

### Bài 24 — Lần nộp mới nhất

An có submission 1001 điểm 8 ngày 11/11 và 1002 điểm 10 ngày 12/11 cho bài 101. Nếu yêu cầu «lần mới nhất», chọn ID nào và vì sao cần tie-breaker?

**Đáp án:** 1002. Khi timestamp bằng nhau, `ORDER BY submitted_at DESC, submission_id DESC` cho quy tắc chọn một hàng ổn định.

### Bài 25 — `GROUP BY` so với window function

`COUNT(*) OVER (PARTITION BY student_id)` có gom hai submission của An thành một hàng không?

**Đáp án:** không. Mỗi submission vẫn có một hàng và mang số lượng 2. `GROUP BY student_id` mới gom chúng thành một hàng tổng hợp.

### Bài 26 — Tổng hợp theo ngày

Theo dữ liệu mẫu, có mấy lượt nộp ngày UTC 12/11/2026? Một event ở 00:30 UTC có chắc nằm trong ngày 12/11 theo giờ Việt Nam không?

**Đáp án:** ngày UTC 12/11 có **2 lượt** (1002 và 1004). Sự kiện 00:30 UTC cũng là 07:30 cùng ngày theo UTC+7 của Việt Nam trong ví dụ, nhưng không thể suy rộng cho mọi timestamp/múi giờ; luôn xác định zone khi gom ngày.

### Bài 27 — Khoảng thời gian nửa mở

Viết điều kiện lấy các submission trong tháng 11/2026 theo UTC mà không bỏ sót bản ghi có phần nhỏ hơn giây ở cuối tháng.

**Đáp án:**

```sql
WHERE submitted_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND submitted_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
```

Không dùng mốc `2026-11-30 23:59:59` như một thời điểm cuối bao gồm mọi giá trị timestamp.

### Bài 28 — Execution plan

Vì sao có index trên `submitted_at` nhưng DB vẫn chọn sequential scan cho một câu query?

**Đáp án:** có thể vì query lấy phần lớn hàng, bảng nhỏ, thống kê phân phối, chi phí đọc index/heap hoặc các ràng buộc khác. Chỉ mục không bảo đảm optimizer luôn sử dụng; cần xem `EXPLAIN` và đo.

### Bài 29 — Snapshot

Một dashboard chạy hai `SELECT` trong hai thời điểm và có giao dịch ghi commit ở giữa. Vì sao tổng toàn cục có thể khác tổng các nhóm?

**Đáp án:** hai truy vấn có thể nhìn thấy **hai trạng thái dữ liệu khác nhau**. Nếu cần nhất quán, phải chọn isolation/snapshot hoặc thiết kế materialized/report snapshot phù hợp.

### Bài 30 — SQL injection và phân quyền

Một API đưa `student_id` từ URL vào chuỗi SQL bằng cách nối trực tiếp. Kể hai vấn đề cần giải quyết.

**Đáp án:** (1) dùng **parameterized query** tách giá trị khỏi SQL để tránh injection; (2) xác minh người gọi **có quyền truy cập học viên đó**, không mặc nhiên tin ID từ client.

### Bài 31 — Case study báo cáo tổng hợp

Yêu cầu: «mỗi học viên có số khóa ghi danh, số bài hoàn thành và số lượt nộp». Hãy nêu cách tổ chức SQL sao cho An không bị nhân số hàng.

**Gợi ý:** tạo ba CTE tổng hợp riêng theo `student_id` từ `enrollments`, `lesson_progress` và `submissions`, mỗi CTE có tối đa một hàng/student; `LEFT JOIN` từng CTE vào `students` và dùng `COALESCE` cho các số đếm khi thiếu.

### Bài 32 — Trung bình của trung bình

Nhóm A có hai điểm 8,10; nhóm B có một điểm 7. Trung bình tất cả ba điểm là bao nhiêu? Có thể lấy `(AVG(A)+AVG(B))/2` không?

**Đáp án:** `25/3≈8.33`; trung bình đơn giản của 9 và 7 là 8 nên **sai**. Khi tổng hợp từ nhóm nhỏ, cần trọng số bằng số bài/giá trị không null.

## 34. Bảng kiểm khi viết truy vấn và báo cáo dữ liệu

1. **Câu hỏi nghiệp vụ:** chỉ số đang đếm người, lượt ghi danh, bài học hay lượt nộp?
2. **Độ hạt:** một hàng ở mỗi bảng và trong kết quả đại diện cho điều gì?
3. **Khóa:** các PK, FK, unique constraint và functional dependency có rõ không?
4. **Phạm vi mẫu:** ai/bài/khóa nào được tính, có điều kiện thời gian và quyền không?
5. **`SELECT`:** chỉ lấy những cột và biểu thức thật cần cho kết quả?
6. **`WHERE`:** điều kiện lọc hàng đúng, ngoặc `AND/OR` rõ ràng?
7. **`NULL`:** dùng `IS NULL`, phân biệt thiếu dữ liệu với giá trị 0?
8. **Thời gian:** khoảng nửa mở, múi giờ và mốc báo cáo đã được nêu?
9. **JOIN:** khóa kết hợp đúng, quan hệ một-một/một-nhiều được hiểu rõ?
10. **Outer join:** muốn giữ hàng nào, predicate nằm ở `ON` hay `WHERE`?
11. **Fan-out:** có nối hai bảng chi tiết nhiều hàng trên cùng khóa khiến số liệu nhân chéo?
12. **`COUNT`:** cần đếm mọi hàng, giá trị không null hay định danh distinct?
13. **`GROUP BY`:** khóa nhóm có đúng grain chỉ số mong muốn?
14. **`HAVING`:** điều kiện tổng hợp không bị nhầm vào `WHERE`?
15. **`SUM/AVG`:** mẫu số và cách xử lý null/điểm chưa chấm có đúng?
16. **Chia cho 0:** tỷ lệ trên nhóm không có bài được định nghĩa ra sao?
17. **CTE/subquery:** mỗi kết quả trung gian có tối đa bao nhiêu hàng trên mỗi khóa join?
18. **Window functions:** có giữ hàng chi tiết khi yêu cầu chỉ một hàng không?
19. **«Mới nhất»:** có tie-breaker ổn định và biết khác «tốt nhất» không?
20. **`DISTINCT`:** có đang che một lỗi join/grain thay vì sửa?
21. **`ORDER BY`:** kết quả và phân trang có thứ tự ổn định?
22. **Page size:** API có giới hạn số hàng và kiểm soát offset/keyset?
23. **Hiệu năng:** index, selectivity, cardinality, join method và aggregate plan đã được đánh giá?
24. **Tính nhất quán:** các chỉ số đang dùng cùng snapshot/nguồn dữ liệu có độ trễ phù hợp?
25. **Bảo mật:** tham số hóa truy vấn, giới hạn quyền và phân tách tenant đúng?
26. **Kiểm thử:** có trường hợp zero, null, duplicate, one-to-many, empty group và timestamp ranh giới?
27. **Quan sát:** có đo query time, actual rows, CPU/I/O/lock waits và kết quả theo workload?
28. **Diễn giải:** số liệu, đơn vị, mốc thời gian, mức độ đầy đủ và chính sách cache có được công bố?

## 35. Tổng kết: từ một câu hỏi dữ liệu đến truy vấn đúng và đáng tin cậy

Trong cơ sở dữ liệu quan hệ, `SELECT` tạo các biểu thức kết quả, `WHERE` lọc hàng, `JOIN` kết hợp quan hệ, `GROUP BY` tạo nhóm và các hàm `COUNT/SUM/AVG/MIN/MAX` tính chỉ số, còn `HAVING` lọc nhóm theo điều kiện tổng hợp. `DISTINCT` quản lý giá trị trùng theo tổ hợp cột; `ORDER BY` là công cụ cần thiết khi muốn có thứ tự kết quả ổn định.

**Nguy cơ lớn nhất trong báo cáo không phải luôn là lỗi cú pháp.** Một phép JOIN đúng cú pháp nhưng sai grain có thể nhân bản số lượt ghi danh; `COUNT(*)` trên outer join có thể biến nhóm trống thành 1; `AVG(points)` bỏ null và vì vậy trả kết quả khác khi thay null bằng 0; `NOT IN` có thể gặp bẫy UNKNOWN; nhóm theo ngày có thể lệch do múi giờ và truy vấn ở hai snapshot có thể không nhất quán.

Để tính toán đáng tin, hãy đi theo thứ tự: **định nghĩa chỉ số → xác định grain và khóa → lọc hàng → kết hợp quan hệ đúng → nhóm/tổng hợp đúng → kiểm tra giá trị biên → sắp xếp/giới hạn kết quả → đo và tối ưu**. Khi có nhiều bảng một-nhiều, tiền tổng hợp mỗi nguồn về cùng **grain kết quả** trước JOIN thường là một thiết kế rõ ràng và dễ kiểm chứng.

Kế hoạch thực thi, chỉ mục và optimizer giúp tăng hiệu năng, nhưng không thay thế yêu cầu tính đúng. Giao dịch, snapshot và replication quyết định **thời điểm dữ liệu được quan sát**; parameterized queries và phân quyền quyết định **ai được phép truy vấn điều gì**. Một báo cáo tốt không chỉ chạy nhanh và trả số, mà còn có **ý nghĩa chỉ số, ranh giới dữ liệu, tính nhất quán và quyền truy cập** được xác định rõ.

**Ghi nhớ:** **lọc hàng với `WHERE`; kết hợp bằng `JOIN ... ON`; nhóm bằng `GROUP BY`; tính chỉ số với `COUNT/SUM/AVG`; lọc nhóm bằng `HAVING`**. Luôn phân biệt **số hàng với số thực thể**, **`COUNT(*)` với `COUNT(column)`**, **`NULL` với 0**, **`LEFT JOIN` với `INNER JOIN`**, và **thứ tự logic với kế hoạch vật lý**. Trước khi hỏi «câu SQL này có nhanh không?», hãy chứng minh **nó đang tính đúng thứ mình muốn đo**.
