# Kiểm chứng sơ đồ bằng dữ liệu mẫu và các trường hợp biên

Một sơ đồ thực thể–liên kết (Entity–Relationship Diagram, **ERD**) có thể trông rất hợp lý: các thực thể có tên rõ ràng, đường nối không bị chồng chéo, mỗi bảng đều có khóa. Nhưng sơ đồ đẹp **chưa chứng minh được mô hình phản ánh đúng nghiệp vụ**.

Giả sử một hệ thống đào tạo có thực thể **Sinh viên**, **Lớp học phần** và liên kết **Đăng ký học**. Sơ đồ cho phép một sinh viên đăng ký nhiều lớp. Điều gì xảy ra nếu sinh viên chưa đăng ký lớp nào? Hai sinh viên có thể đăng ký cùng một lớp không? Có được đăng ký lại sau khi hủy không? Một lớp có sức chứa 2 người nhưng cả 3 yêu cầu đăng ký đến cùng lúc thì sao?

Để trả lời, ta phải **kiểm chứng mô hình bằng dữ liệu mẫu có chủ đích và các trường hợp biên**, không chỉ đọc tên thực thể hoặc nhìn số lượng đường nối. Bài này hướng dẫn cách chuyển quy tắc nghiệp vụ thành dữ liệu kiểm thử, kết quả kỳ vọng và ràng buộc SQL; đồng thời chỉ ra những điều sơ đồ/khóa ngoại **không tự bảo đảm**.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

- Phân biệt **kiểm tra sơ đồ** ở mức khái niệm, lược đồ quan hệ và kiểm thử dữ liệu thực tế.
- Xác nhận **bản số (cardinality)**, **tính bắt buộc/tùy chọn (optionality)** và quan hệ **một–nhiều, nhiều–nhiều** bằng những bản ghi mẫu.
- Thiết kế **bộ dữ liệu nhỏ nhưng bao phủ trường hợp thường, biên, sai và lịch sử**.
- Lập **ma trận quy tắc → dữ liệu thử → kết quả mong đợi → cách thực thi**.
- Kiểm tra khóa chính, khóa ngoại, `UNIQUE`, `NOT NULL`, `CHECK` và phân biệt lỗi ràng buộc với lỗi nghiệp vụ xuyên nhiều hàng.
- Đọc kết quả SQL để phát hiện thực thể mồ côi, thiếu quan hệ, dữ liệu trùng, vượt số lượng hoặc thiết kế không lưu được lịch sử.
- Biết khi nào cần sửa ERD, khi nào cần thêm ràng buộc, giao dịch, quy trình kiểm thử đồng thời hoặc chính sách vận hành.

## 2. Thế nào là “kiểm chứng” một mô hình thực thể?

Một mô hình thực thể tốt phải trả lời nhất quán ít nhất bốn nhóm câu hỏi:

1. **Những đối tượng nào tồn tại?** Một “Lớp học phần” khác “Học phần” như thế nào? Một dòng “Đăng ký học” là quan hệ hay thực thể có vòng đời riêng?
2. **Đối tượng liên hệ ra sao?** Một học phần có thể có không lớp nào, một lớp hay nhiều lớp? Một lượt đăng ký phải trỏ đúng một sinh viên và một lớp?
3. **Giá trị và số lượng nào hợp lệ?** Mã có trùng không? Lớp có thể chưa có giảng viên? Sức chứa tối thiểu là bao nhiêu?
4. **Điều gì xảy ra theo thời gian và khi có lỗi?** Hủy đăng ký có xóa bản ghi không? Đăng ký lại có được tính là lượt mới? Hai thao tác đồng thời có thể vượt sức chứa không?

**Kiểm chứng (validation)** ở đây là đối chiếu mô hình với các tình huống nghiệp vụ và bằng chứng từ dữ liệu mẫu. Nó bổ sung cho **kiểm tra cú pháp/kết cấu (verification)** như “sơ đồ Mermaid vẽ được” hay “câu `CREATE TABLE` chạy thành công”.

| Mức kiểm tra | Điều cần trả lời | Bằng chứng |
|---|---|---|
| **Khái niệm (conceptual)** | Tên thực thể, quan hệ, điều kiện bắt buộc có phản ánh thế giới nghiệp vụ không? | Tình huống do người dùng nghiệp vụ xác nhận; ERD và mô tả quy tắc. |
| **Logic (logical)** | Khóa, bội số, bảng liên kết và phụ thuộc dữ liệu có mô tả đúng quan hệ không? | Bảng mẫu, ma trận kiểm tra, các trường hợp phản ví dụ. |
| **Vật lý/DBMS (physical)** | DBMS có thật sự chặn dữ liệu sai và cho phép dữ liệu đúng không? | SQL DDL, `INSERT`/`UPDATE` thử nghiệm, ràng buộc và truy vấn đối soát. |
| **Vận hành/đồng thời** | Khi nhiều yêu cầu, nhập lô hoặc sửa dữ liệu lịch sử thì còn đúng không? | Test tích hợp, test giao dịch, kiểm thử xung đột, nhật ký và báo cáo chất lượng. |

Không phải mọi quy tắc nghiệp vụ đều diễn đạt được bằng một đường nối ERD hay ràng buộc `CHECK`. Việc kiểm chứng phải chỉ ra **ranh giới của từng cơ chế**.

## 3. Bài toán xuyên suốt: quản lý đăng ký lớp học phần

Hệ thống có các yêu cầu ban đầu:

- **Học phần (Course)** mô tả môn học, ví dụ “Cơ sở dữ liệu”. Một học phần có thể chưa được mở lớp trong kỳ hiện tại hoặc có nhiều lớp.
- **Lớp học phần (Section)** là một đợt mở học phần cụ thể. Mỗi lớp thuộc **đúng một học phần**, có ngày bắt đầu, ngày kết thúc và sức chứa dương.
- **Giảng viên (Instructor)** có thể chưa được phân công. Một lớp có **không hoặc một** giảng viên chính; một giảng viên có thể dạy **không hoặc nhiều** lớp.
- **Sinh viên (Student)** có thể chưa đăng ký học, hoặc đăng ký nhiều lớp.
- **Lượt đăng ký (Enrollment)** liên kết **đúng một sinh viên với đúng một lớp**, có thời điểm đăng ký và trạng thái `CONFIRMED`, `WAITLISTED` hoặc `CANCELLED`.
- Theo quy tắc ban đầu, **mỗi cặp sinh viên–lớp có tối đa một bản ghi đăng ký**. Nếu hủy rồi đăng ký lại, ứng dụng cập nhật trạng thái của bản ghi đó. Sau này, nếu cần lưu mọi lần đăng ký/hủy riêng biệt, thiết kế phải được xem lại.

Quy tắc về sức chứa ở phiên bản bài toán này là **số lượt đăng ký có trạng thái `CONFIRMED` không vượt `capacity` của lớp**. Lượt `WAITLISTED` và `CANCELLED` không chiếm chỗ; quy định này phải được xác nhận với chủ nghiệp vụ trước khi triển khai.

### 3.1. Sơ đồ ERD đề xuất

```mermaid
erDiagram
    COURSE ||--o{ SECTION : "mở"
    INSTRUCTOR o|--o{ SECTION : "giảng dạy"
    STUDENT ||--o{ ENROLLMENT : "đăng ký"
    SECTION ||--o{ ENROLLMENT : "nhận"

    COURSE {
        bigint course_id PK
        string course_code UK
        string title
    }
    INSTRUCTOR {
        bigint instructor_id PK
        string full_name
    }
    STUDENT {
        bigint student_id PK
        string student_code UK
        string full_name
    }
    SECTION {
        bigint section_id PK
        bigint course_id FK
        bigint instructor_id FK
        int capacity
        date start_date
        date end_date
    }
    ENROLLMENT {
        bigint student_id PK,FK
        bigint section_id PK,FK
        datetime registered_at
        string status
    }
```

Trong sơ đồ này, `UK` biểu thị khóa duy nhất về nghiệp vụ; cách ghi nhãn trong sơ đồ chỉ nhằm minh họa, không thay thế khai báo `UNIQUE` trong DBMS. `instructor_id` được cho phép `NULL`. Với quan hệ **INSTRUCTOR–SECTION**, ký hiệu `o|` phía giảng viên nghĩa là mỗi lớp có thể có **0 hoặc 1** giảng viên; `o{` phía lớp nghĩa là mỗi giảng viên có thể phụ trách **0 hoặc nhiều** lớp.

### 3.2. Đọc bội số đúng chiều

Một lỗi phổ biến là nhìn thấy ký hiệu “1:N” nhưng không xác định **đang đếm đối tượng nào từ phía nào**.

| Quan hệ | Từ một bản ghi phía trái | Từ một bản ghi phía phải |
|---|---|---|
| Course – Section | Một học phần có **0..N lớp**. | Một lớp thuộc **đúng 1 học phần**. |
| Instructor – Section | Một giảng viên dạy **0..N lớp**. | Một lớp có **0..1 giảng viên chính**. |
| Student – Enrollment | Một sinh viên có **0..N lượt đăng ký**. | Một lượt đăng ký thuộc **đúng 1 sinh viên**. |
| Section – Enrollment | Một lớp có **0..N lượt đăng ký**. | Một lượt đăng ký thuộc **đúng 1 lớp**. |

Quan hệ **Student–Section** về nghiệp vụ là **N:M**; ta triển khai bằng thực thể liên kết `Enrollment`. Bản ghi liên kết không chỉ chứa hai khóa ngoại mà còn có thông tin riêng như thời điểm đăng ký, trạng thái.

Lưu ý: sơ đồ này biểu diễn **khả năng có nhiều đăng ký** nhưng không tự thể hiện được quy tắc “chỉ được 2 người ở trạng thái `CONFIRMED` khi `capacity = 2`”. Đó là quy tắc **phụ thuộc số hàng và trạng thái**, cần kiểm tra riêng.

## 4. Chuẩn bị một lược đồ SQL để kiểm chứng

Dưới đây là lược đồ minh họa dùng cú pháp SQL quan hệ phổ biến. Các ví dụ `DATE 'YYYY-MM-DD'` và `TIMESTAMP 'YYYY-MM-DD HH:MM:SS'` phù hợp với PostgreSQL và một số DBMS; cú pháp literal ngày/giờ, hành vi `CHECK`, ràng buộc và giao dịch cần được điều chỉnh theo DBMS thực tế.

### 4.1. Các bảng thực thể chính

```sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    course_code VARCHAR(20) NOT NULL UNIQUE,
    title VARCHAR(150) NOT NULL
);

CREATE TABLE instructors (
    instructor_id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    student_code VARCHAR(20) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL
);
```

Khóa chính `course_id`, `instructor_id` và `student_id` là định danh kỹ thuật; các mã `course_code` và `student_code` vẫn phải duy nhất vì nghiệp vụ yêu cầu. Điều này tránh dùng tên người hoặc tên môn — vốn có thể trùng — làm khóa.

### 4.2. Lớp học phần và lượt đăng ký

```sql
CREATE TABLE sections (
    section_id BIGINT PRIMARY KEY,
    course_id BIGINT NOT NULL,
    instructor_id BIGINT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    CHECK (start_date <= end_date),
    FOREIGN KEY (course_id) REFERENCES courses(course_id),
    FOREIGN KEY (instructor_id) REFERENCES instructors(instructor_id)
);

CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    section_id BIGINT NOT NULL,
    registered_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('CONFIRMED', 'WAITLISTED', 'CANCELLED')),
    PRIMARY KEY (student_id, section_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (section_id) REFERENCES sections(section_id)
);
```

Hệ quả cần hiểu:

- `sections.course_id NOT NULL` + khóa ngoại bảo đảm mỗi lớp tham chiếu đến một học phần tồn tại.
- `sections.instructor_id` cho phép `NULL`; nếu có ID giảng viên, khóa ngoại yêu cầu người đó tồn tại.
- Khóa chính kết hợp `(student_id, section_id)` ngăn lặp cùng một cặp sinh viên–lớp.
- `CHECK (capacity > 0)` ngăn lớp có sức chứa âm hoặc 0.
- `CHECK (start_date <= end_date)` ngăn ngày kết thúc trước ngày bắt đầu.
- `CHECK` của `status` ngăn các trạng thái không có trong danh sách.
- **Chưa có ràng buộc nào** trong SQL này ngăn số đăng ký `CONFIRMED` vượt `capacity`; cũng chưa ngăn hai lớp trùng lịch đối với cùng sinh viên.

Một sơ đồ ERD và tập lệnh `CREATE TABLE` chỉ là **giả thuyết thiết kế**. Bước tiếp theo là đưa dữ liệu cụ thể vào để thử giả thuyết đó.

## 5. Xây bộ dữ liệu mẫu nhỏ nhưng có chủ đích

Không nên chỉ tạo vài bản ghi “đẹp” bằng dữ liệu ngẫu nhiên. Bộ dữ liệu tốt cần có **trường hợp không có liên kết, đúng một liên kết, nhiều liên kết, giá trị tùy chọn, trạng thái khác nhau và điểm sát giới hạn**.

### 5.1. Dữ liệu thực thể

**Học phần**

| course_id | course_code | title |
|---:|---|---|
| 10 | CSDL | Cơ sở dữ liệu |
| 20 | MANG | Mạng máy tính |
| 30 | AI | Nhập môn AI |

**Sinh viên**

| student_id | student_code | full_name |
|---:|---|---|
| 101 | SV101 | Nguyễn An |
| 102 | SV102 | Trần Bình |
| 103 | SV103 | Lê Chi |

**Giảng viên**

| instructor_id | full_name |
|---:|---|
| 501 | Cô Hương |
| 502 | Thầy Nam |

**Lớp học phần**

| section_id | course_id | instructor_id | capacity | start_date | end_date |
|---:|---:|---:|---:|---|---|
| 1001 | 10 | 501 | 2 | 2027-01-10 | 2027-03-10 |
| 1002 | 10 | `NULL` | 1 | 2027-03-11 | 2027-05-11 |
| 2001 | 20 | 501 | 3 | 2027-01-12 | 2027-03-12 |

**Lượt đăng ký**

| student_id | section_id | status | registered_at |
|---:|---:|---|---|
| 101 | 1001 | CONFIRMED | 2026-12-20 09:00:00 |
| 102 | 1001 | CONFIRMED | 2026-12-20 10:00:00 |
| 101 | 2001 | CONFIRMED | 2026-12-21 08:00:00 |
| 102 | 2001 | CANCELLED | 2026-12-21 08:30:00 |

Bộ dữ liệu có nhiều **điểm kiểm thử chủ ý**:

- Học phần `30` **chưa mở lớp**.
- Sinh viên `103` **chưa đăng ký lớp nào**.
- Giảng viên `502` **chưa được phân công**.
- Lớp `1002` **chưa có giảng viên** và **chưa có sinh viên**.
- Giảng viên `501` phụ trách **hai lớp**.
- Sinh viên `101` có **hai đăng ký**.
- Lớp `1001` có **hai sinh viên đăng ký đã xác nhận** và **đúng bằng sức chứa 2**.
- Lượt đăng ký bị hủy vẫn tồn tại để thể hiện trạng thái `CANCELLED` nhưng **không chiếm chỗ**.

### 5.2. Câu lệnh nạp dữ liệu

```sql
INSERT INTO courses (course_id, course_code, title)
VALUES
    (10, 'CSDL', 'Cơ sở dữ liệu'),
    (20, 'MANG', 'Mạng máy tính'),
    (30, 'AI', 'Nhập môn AI');

INSERT INTO students (student_id, student_code, full_name)
VALUES
    (101, 'SV101', 'Nguyễn An'),
    (102, 'SV102', 'Trần Bình'),
    (103, 'SV103', 'Lê Chi');

INSERT INTO instructors (instructor_id, full_name)
VALUES
    (501, 'Cô Hương'),
    (502, 'Thầy Nam');

INSERT INTO sections (
    section_id, course_id, instructor_id,
    capacity, start_date, end_date
)
VALUES
    (1001, 10, 501, 2, DATE '2027-01-10', DATE '2027-03-10'),
    (1002, 10, NULL, 1, DATE '2027-03-11', DATE '2027-05-11'),
    (2001, 20, 501, 3, DATE '2027-01-12', DATE '2027-03-12');

INSERT INTO enrollments (
    student_id, section_id, registered_at, status
)
VALUES
    (101, 1001, TIMESTAMP '2026-12-20 09:00:00', 'CONFIRMED'),
    (102, 1001, TIMESTAMP '2026-12-20 10:00:00', 'CONFIRMED'),
    (101, 2001, TIMESTAMP '2026-12-21 08:00:00', 'CONFIRMED'),
    (102, 2001, TIMESTAMP '2026-12-21 08:30:00', 'CANCELLED');
```

**Chỉ nạp dữ liệu này vào cơ sở dữ liệu thử nghiệm.** Các `ID` và mã là cố định để có thể đối chiếu kết quả; nếu chạy nhiều lần trên cùng bảng, khóa chính sẽ khiến lần chèn tiếp theo bị trùng. Trong thực hành, hãy tái tạo môi trường thử hoặc dọn dữ liệu đúng phạm vi trước khi chạy lại.

## 6. Kiểm chứng bản số và tính bắt buộc bằng truy vấn

### 6.1. Kiểm tra một học phần có thể có 0, 1 hoặc nhiều lớp

```sql
SELECT c.course_id,
       c.course_code,
       COUNT(s.section_id) AS section_count
FROM courses AS c
LEFT JOIN sections AS s
    ON s.course_id = c.course_id
GROUP BY c.course_id, c.course_code
ORDER BY c.course_id;
```

**Kết quả kỳ vọng:**

| course_id | course_code | section_count |
|---:|---|---:|
| 10 | CSDL | 2 |
| 20 | MANG | 1 |
| 30 | AI | 0 |

`LEFT JOIN` giữ học phần không có lớp. `COUNT(s.section_id)` đếm **các lớp khớp thực sự**; nếu viết `COUNT(*)`, học phần không có lớp vẫn tạo ra một hàng kết quả từ `LEFT JOIN` và có thể bị đếm sai thành 1.

Bộ dữ liệu này cho thấy **thiết kế cho phép** học phần không mở lớp. Nó không chứng minh mọi học phần thực tế đều nên được phép như vậy; chủ nghiệp vụ phải xác nhận quy tắc tối thiểu là `0` hay `1`.

### 6.2. Kiểm tra giảng viên chưa dạy lớp và lớp chưa có giảng viên

```sql
SELECT i.instructor_id,
       i.full_name,
       COUNT(s.section_id) AS section_count
FROM instructors AS i
LEFT JOIN sections AS s
    ON s.instructor_id = i.instructor_id
GROUP BY i.instructor_id, i.full_name
ORDER BY i.instructor_id;
```

Kết quả: giảng viên `501` dạy 2 lớp, giảng viên `502` dạy 0 lớp.

Để tìm lớp **chưa có giảng viên được phân công**:

```sql
SELECT section_id, course_id
FROM sections
WHERE instructor_id IS NULL;
```

Kết quả kỳ vọng: lớp `1002`.

Chú ý: `instructor_id IS NULL` nghĩa là **chưa gắn ID giảng viên**. Nếu dữ liệu bị sai do thiếu hàng cha và kiểm tra FK đã bị vô hiệu hóa, `instructor_id` có thể khác `NULL` nhưng vẫn không khớp giảng viên. Cần một truy vấn đối soát khác để tìm trường hợp đó.

### 6.3. Kiểm tra sinh viên không đăng ký và nhiều đăng ký

```sql
SELECT st.student_id,
       st.student_code,
       COUNT(e.section_id) AS enrollment_count
FROM students AS st
LEFT JOIN enrollments AS e
    ON e.student_id = st.student_id
GROUP BY st.student_id, st.student_code
ORDER BY st.student_id;
```

Kết quả: sinh viên `101` có 2 lượt, `102` có 2 lượt và `103` có 0 lượt. Ở đây **cả đăng ký đã hủy** vẫn được tính là bản ghi đăng ký. Nếu muốn chỉ đếm lượt đã xác nhận, cần đưa điều kiện `status = 'CONFIRMED'` vào điều kiện nối hoặc sử dụng một cách lọc nhóm phù hợp.

```sql
SELECT st.student_id
FROM students AS st
LEFT JOIN enrollments AS e
    ON e.student_id = st.student_id
WHERE e.student_id IS NULL;
```

Kết quả kỳ vọng: `103`. Điều này xác nhận mô hình **cho phép** sinh viên không có đăng ký, thay vì vô tình bỏ sót hàng không có quan hệ.

## 7. Ma trận dữ liệu đúng, dữ liệu sai và điểm biên

Một phương pháp dễ tái sử dụng là viết bảng kiểm chứng **trước** khi chạy thử:

| Mã thử | Dữ liệu/tình huống | Kỳ vọng | Cơ chế cần kiểm chứng |
|---|---|---|---|
| V01 | Học phần 30 có 0 lớp. | **Chấp nhận.** | Bội số Course→Section tối thiểu 0. |
| V02 | Sinh viên 103 chưa đăng ký lớp nào. | **Chấp nhận.** | Bội số Student→Enrollment tối thiểu 0. |
| V03 | Lớp 1002 có `instructor_id = NULL`. | **Chấp nhận.** | Quan hệ giảng viên là tùy chọn. |
| V04 | Sinh viên 101 đăng ký cả lớp 1001 và 2001. | **Chấp nhận.** | Student có thể có nhiều Enrollment. |
| V05 | Hai sinh viên khác nhau cùng đăng ký lớp 1001. | **Chấp nhận.** | Section có thể có nhiều Enrollment. |
| V06 | Lớp có `capacity = 1`. | **Chấp nhận.** | Cận dưới hợp lệ của sức chứa. |
| E01 | Thêm đăng ký trùng `(101,1001)`. | **Từ chối.** | Khóa chính kết hợp. |
| E02 | Thêm đăng ký cho sinh viên `999` không tồn tại. | **Từ chối.** | FK tới Student. |
| E03 | Thêm đăng ký vào lớp `9999` không tồn tại. | **Từ chối.** | FK tới Section. |
| E04 | Tạo lớp gắn `course_id = 999`. | **Từ chối.** | FK tới Course. |
| E05 | Tạo lớp có `instructor_id = 999` (không `NULL`). | **Từ chối.** | FK tới Instructor. |
| E06 | Tạo lớp có `capacity = 0` hoặc số âm. | **Từ chối.** | `CHECK (capacity > 0)`. |
| E07 | Ngày kết thúc trước ngày bắt đầu. | **Từ chối.** | `CHECK (start_date <= end_date)`. |
| E08 | Trạng thái đăng ký là `UNKNOWN_STATE`. | **Từ chối.** | `CHECK (status IN (...))`. |
| E09 | Hai sinh viên có cùng `student_code`. | **Từ chối.** | `UNIQUE` trên mã sinh viên. |
| E10 | Chèn lượt đăng ký mà thiếu `registered_at`. | **Từ chối.** | `NOT NULL`. |
| B01 | Đúng `capacity` lượt `CONFIRMED`. | **Chấp nhận.** | Quy tắc sức chứa có ranh giới bằng. |
| B02 | Thêm lượt `CONFIRMED` thứ 3 cho lớp capacity 2. | **Phải từ chối theo nghiệp vụ.** | Giao dịch/logic đồng thời **chưa có trong DDL**. |
| B03 | Sinh viên hủy rồi đăng ký lại cùng lớp. | **Cần thống nhất ý nghĩa.** | Lịch sử và khóa Enrollment. |
| B04 | Một sinh viên đăng ký hai lớp có lịch chồng nhau. | **Phụ thuộc quy tắc nghiệp vụ.** | Quy tắc thời gian **chưa có trong DDL**. |

Bảng chỉ rõ **khác biệt giữa điều mà ràng buộc hiện tại thật sự ngăn được** và điều mà nghiệp vụ mong muốn. Một mô hình chưa hoàn thiện có thể “vượt qua” tất cả kiểm thử khóa ngoại nhưng vẫn sai ở sức chứa hoặc lịch học.

### 7.1. Thử trường hợp vi phạm khóa chính

```sql
-- Thử trên môi trường độc lập; kỳ vọng lỗi khóa chính.
INSERT INTO enrollments (student_id, section_id, registered_at, status)
VALUES (101, 1001, TIMESTAMP '2026-12-22 10:00:00', 'CONFIRMED');
```

Cặp `(101,1001)` đã tồn tại, nên câu lệnh phải thất bại do `PRIMARY KEY`. Nếu mô hình **cho phép nhiều lần đăng ký của cùng người vào cùng lớp**, kết quả này là dấu hiệu cần **đổi thiết kế**, không phải bỏ khóa chính một cách tùy tiện.

### 7.2. Thử vi phạm khóa ngoại

```sql
-- Sinh viên 999 chưa tồn tại: kỳ vọng lỗi FK.
INSERT INTO enrollments (student_id, section_id, registered_at, status)
VALUES (999, 1001, TIMESTAMP '2026-12-22 11:00:00', 'CONFIRMED');

-- Lớp 9999 chưa tồn tại: kỳ vọng lỗi FK.
INSERT INTO enrollments (student_id, section_id, registered_at, status)
VALUES (101, 9999, TIMESTAMP '2026-12-22 11:30:00', 'CONFIRMED');
```

Chạy mỗi trường hợp sai trong **một test độc lập**, bắt lỗi và bảo đảm dữ liệu không thay đổi ngoài ý muốn. Nếu DBMS hỗ trợ trì hoãn kiểm tra khóa ngoại, lỗi có thể xuất hiện ở `COMMIT` thay vì ngay tại `INSERT`, tùy cách khai báo và cấu hình.

### 7.3. Thử cận dưới và điều kiện thời gian

```sql
-- Kỳ vọng vi phạm CHECK về sức chứa.
INSERT INTO sections (
    section_id, course_id, instructor_id,
    capacity, start_date, end_date
)
VALUES (3001, 10, NULL, 0, DATE '2027-02-01', DATE '2027-03-01');

-- Kỳ vọng vi phạm CHECK về thời gian.
INSERT INTO sections (
    section_id, course_id, instructor_id,
    capacity, start_date, end_date
)
VALUES (3002, 10, NULL, 10, DATE '2027-03-01', DATE '2027-02-01');
```

**`capacity = 0`** phải bị từ chối vì mô hình chọn sức chứa tối thiểu là **1**. **`capacity = 1`** phải được phép. Đó là cách kiểm chứng **giá trị sát biên**, hiệu quả hơn chỉ thử 10 hay 30.

Kiểm tra `start_date <= end_date` có nghĩa ngày bắt đầu **bằng** ngày kết thúc được chấp nhận, tức lớp diễn ra trong một ngày là hợp lệ trong mô hình hiện tại. Nếu nghiệp vụ quy định lớp phải kéo dài ít nhất hai ngày, ràng buộc phải thay đổi; không thể kết luận điều đó chỉ từ tên `start_date` và `end_date`.

### 7.4. Xử lý giao dịch khi thử câu SQL cố ý gây lỗi

Đừng chạy nguyên một chuỗi lệnh có lỗi rồi mặc định những lệnh sau vẫn thực thi như dự kiến. Ví dụ trong PostgreSQL, sau một lỗi SQL bên trong giao dịch, trạng thái giao dịch có thể bị hủy và cần `ROLLBACK` hoặc quay về savepoint trước khi tiếp tục.

Một mẫu thử độc lập là:

```sql
-- PostgreSQL: minh họa test âm tính trong transaction.
BEGIN;
SAVEPOINT before_invalid_insert;

-- Kỳ vọng gây lỗi trùng khóa:
INSERT INTO enrollments (student_id, section_id, registered_at, status)
VALUES (101, 1001, TIMESTAMP '2026-12-22 10:00:00', 'CONFIRMED');

-- Test runner bắt lỗi, sau đó thực hiện:
ROLLBACK TO SAVEPOINT before_invalid_insert;
ROLLBACK;
```

Cần công cụ kiểm thử hoặc client biết **bắt lỗi đúng lúc**; một số công cụ dừng toàn bộ script khi gặp lỗi. Cú pháp xử lý lỗi và `SAVEPOINT` có khác biệt giữa DBMS, nên mẫu trên không phải script tự chạy liên tục trên mọi hệ.

Một test âm tính đạt khi **có lỗi đúng loại được mong đợi và dữ liệu không bị thay đổi sai**. Thấy “SQL báo lỗi” chưa đủ: lỗi do thiếu bảng hoặc mất kết nối không chứng minh rằng khóa ngoại đang hoạt động.

## 8. Kiểm chứng quan hệ nhiều–nhiều và dữ liệu gắn với liên kết

### 8.1. Tại sao phải có thực thể Enrollment?

Nếu mô hình chỉ nối trực tiếp Student với Section bằng đường quan hệ N:M mà không tạo bảng liên kết, rất khó lưu riêng **ngày đăng ký** hoặc **trạng thái** cho từng cặp. Tạo `Enrollment` giúp mỗi quan hệ có thông tin riêng:

```text
Student 101 ── Enrollment(101,1001, CONFIRMED) ── Section 1001
            └─ Enrollment(101,2001, CONFIRMED) ── Section 2001

Student 102 ── Enrollment(102,1001, CONFIRMED) ── Section 1001
            └─ Enrollment(102,2001, CANCELLED) ── Section 2001
```

Giá trị `status` là thuộc tính của **lượt đăng ký**, không phải thuộc tính cố định của sinh viên hoặc lớp. Nếu một sinh viên hủy một lớp nhưng vẫn học lớp khác, dữ liệu phải biểu diễn được hai trạng thái độc lập.

### 8.2. Khóa kết hợp làm lộ giả định nghiệp vụ

Khóa `PRIMARY KEY (student_id, section_id)` phát biểu: **một cặp sinh viên–lớp có nhiều nhất một hàng đăng ký**.

Nếu nghiệp vụ sau này cần:

- Sinh viên đăng ký lần đầu ngày 1, hủy ngày 2, đăng ký lại ngày 3.
- Giữ lịch sử từng lần chuyển trạng thái để đối soát.
- Phân biệt số lần đăng ký, người thực hiện, lý do hủy.

thì chỉ một hàng `Enrollment` có thể **không đáp ứng** yêu cầu lịch sử. Một thiết kế khác có thể dùng `enrollment_id` làm khóa và thêm bảng `enrollment_events`, hoặc tạo định danh cho từng lần đăng ký với ràng buộc chỉ cho một đăng ký đang hoạt động theo cặp. Quy tắc “đang hoạt động” và cách thực thi `UNIQUE` có điều kiện phụ thuộc DBMS.

**Bài kiểm thử phản ví dụ:** yêu cầu người dùng nghiệp vụ vẽ dữ liệu của trường hợp hủy rồi đăng ký lại. Nếu không có chỗ hợp lý để lưu cả hai thời điểm, cần sửa mô hình **trước khi phát triển API**.

## 9. Trường hợp biên: `NULL`, hàng không có liên kết và bản ghi mồ côi

### 9.1. NULL ở quan hệ tùy chọn

Với `sections.instructor_id`, `NULL` có nghĩa chưa phân công người dạy, nên trường hợp lớp `1002` là hợp lệ.

Nếu chính sách của trường đổi thành **mọi lớp đang mở phải có giảng viên**, không nhất thiết phải thêm `NOT NULL` ngay. Có thể cần một quy tắc theo trạng thái:

- Lớp ở trạng thái `DRAFT` được phép chưa có giảng viên.
- Lớp ở trạng thái `OPEN` bắt buộc có giảng viên.

Khi đó mô hình phải bổ sung thuộc tính trạng thái và ràng buộc phù hợp. Một `FOREIGN KEY` đơn thuần **không quy định khi nào bắt buộc phân công**.

### 9.2. Kiểm tra dữ liệu mồ côi khi nhập từ hệ thống cũ

Nếu khóa ngoại đang bật và dữ liệu đã được xác thực, những bản ghi Enrollment trỏ tới sinh viên không tồn tại lẽ ra phải bị DBMS từ chối. Tuy nhiên, với **dữ liệu legacy, bảng staging hoặc thời gian từng vô hiệu hóa kiểm tra**, vẫn cần truy vấn đối soát:

```sql
SELECT e.student_id, e.section_id
FROM enrollments AS e
LEFT JOIN students AS st
    ON st.student_id = e.student_id
WHERE st.student_id IS NULL;
```

Truy vấn này phải trả **0 hàng** trên bộ dữ liệu mẫu. Một kiểm tra tương tự có thể dùng `LEFT JOIN sections` để tìm mã lớp không tồn tại.

Đừng nhầm truy vấn kiểm tra **FK mồ côi** với truy vấn tìm **thực thể không có con**:

- “Sinh viên có đăng ký nhưng không tồn tại trong bảng sinh viên” → lỗi toàn vẹn tham chiếu.
- “Sinh viên tồn tại nhưng chưa có đăng ký” → hoàn toàn hợp lệ theo ERD đang chọn.

Hai truy vấn đều có thể dùng `LEFT JOIN` nhưng **đối tượng bắt đầu và ý nghĩa kết quả khác nhau**.

## 10. Trường hợp biên: sức chứa và quy tắc xuyên nhiều hàng

### 10.1. Truy vấn đối soát số người đã xác nhận

Sức chứa lớp `1001` là 2, và hiện có 2 đăng ký `CONFIRMED`. Lớp `1002` có 0 người; lớp `2001` có 1 người đã xác nhận và 1 lượt đã hủy.

```sql
SELECT s.section_id,
       s.capacity,
       COUNT(e.student_id) AS confirmed_count
FROM sections AS s
LEFT JOIN enrollments AS e
    ON e.section_id = s.section_id
   AND e.status = 'CONFIRMED'
GROUP BY s.section_id, s.capacity
ORDER BY s.section_id;
```

**Kết quả kỳ vọng:**

| section_id | capacity | confirmed_count |
|---:|---:|---:|
| 1001 | 2 | 2 |
| 1002 | 1 | 0 |
| 2001 | 3 | 1 |

Nếu muốn chỉ tìm lớp vi phạm:

```sql
SELECT s.section_id,
       s.capacity,
       COUNT(e.student_id) AS confirmed_count
FROM sections AS s
LEFT JOIN enrollments AS e
    ON e.section_id = s.section_id
   AND e.status = 'CONFIRMED'
GROUP BY s.section_id, s.capacity
HAVING COUNT(e.student_id) > s.capacity;
```

Trên dữ liệu mẫu, kết quả phải **rỗng**.

Điểm cần chú ý: dùng điều kiện `e.status = 'CONFIRMED'` trong **`ON`** của `LEFT JOIN` giúp giữ lại lớp không có lượt xác nhận. Nếu đặt điều kiện đó trong `WHERE` theo cách trực tiếp, ta có thể **đánh mất các lớp có 0 người**, khiến kết quả không còn kiểm tra được biên dưới.

### 10.2. Một bài thử cho thấy schema chưa đủ

Giả sử thêm sinh viên `103` vào lớp `1001` với trạng thái `CONFIRMED`. Về cấu trúc:

- Sinh viên `103` có tồn tại.
- Lớp `1001` có tồn tại.
- Cặp `(103,1001)` chưa trùng.
- Trạng thái `CONFIRMED` hợp lệ.

Do vậy, **DDL hiện tại có thể chấp nhận bản ghi**, dù tổng người xác nhận của lớp sẽ thành 3, vượt `capacity = 2`. Nếu ứng dụng thực hiện thao tác này trên môi trường kiểm chứng, phải **rollback/dọn dữ liệu thử** trước khi chạy các kiểm tra tiếp theo.

Kết luận: **ràng buộc sức chứa chưa được thực thi**. Đây không phải bằng chứng FK hay CHECK đang lỗi; đây là quy tắc **liên quan nhiều hàng** mà schema chưa mã hóa.

### 10.3. Vì sao kiểm tra trước khi chèn chưa đủ khi có đồng thời?

Giả sử một lớp còn đúng một chỗ. Hai yêu cầu đăng ký cùng lúc:

```text
Yêu cầu A: SELECT COUNT(*) -> còn 1 chỗ
Yêu cầu B: SELECT COUNT(*) -> còn 1 chỗ
Yêu cầu A: INSERT đăng ký CONFIRMED -> thành công
Yêu cầu B: INSERT đăng ký CONFIRMED -> thành công
Kết quả: vượt sức chứa
```

Để bảo vệ quy tắc, hệ thống cần một **ranh giới giao dịch và cơ chế đồng thời** phù hợp. Có thể thiết kế một thao tác đặt chỗ **tuần tự hóa theo lớp**, ví dụ trên DBMS hỗ trợ khóa hàng (row lock):

```text
BEGIN
  Khóa hàng Section của lớp cần đăng ký.
  Đếm các lượt CONFIRMED của lớp sau khi đã giữ khóa.
  Nếu đã đủ capacity -> từ chối.
  Nếu còn chỗ -> thêm/cập nhật lượt đăng ký.
  COMMIT.
```

Mẫu này chỉ an toàn khi **mọi luồng làm thay đổi số chỗ** (đăng ký, hủy, chuyển lớp, thay sức chứa) dùng một quy tắc phối hợp nhất quán, và cơ chế khóa/cô lập của DBMS đáp ứng giả định. Một lựa chọn khác là **bộ đếm có cập nhật nguyên tử kèm điều kiện**, hoặc dùng giao dịch ở mức cô lập phù hợp và cơ chế retry; mỗi phương án có chi phí và rủi ro riêng.

Không nên đưa ra kết luận “ERD đã đúng vì có `capacity INTEGER CHECK (capacity > 0)`”. Ràng buộc đó **chỉ xác nhận sức chứa được khai báo là dương**, không xác nhận số đăng ký không vượt sức chứa.

## 11. Trường hợp biên: thời gian, lịch sử và thay đổi quy tắc

### 11.1. Ngày bắt đầu và ngày kết thúc

Với `CHECK (start_date <= end_date)`:

| start_date | end_date | Kỳ vọng |
|---|---|---|
| 2027-01-10 | 2027-03-10 | Hợp lệ. |
| 2027-01-10 | 2027-01-10 | Hợp lệ theo quy tắc hiện tại. |
| 2027-03-10 | 2027-01-10 | Bị từ chối. |
| `NULL` | 2027-03-10 | Bị từ chối do `NOT NULL`. |

Nếu nghiệp vụ yêu cầu lớp kéo dài ít nhất một ngày **trọn vẹn** hoặc ít nhất 10 buổi học, cặp `start_date`/`end_date` chưa đủ chứng minh điều kiện đó. Có thể phải tạo thêm **buổi học (SessionMeeting)** và quy tắc kiểm tra riêng.

### 11.2. Trùng lịch không phải lúc nào cũng thể hiện bằng khóa ngoại

Sinh viên `101` đang đăng ký cả lớp `1001` và `2001`; hai lớp có khoảng ngày học **giao nhau**. Điều này có thể hợp lệ vì ngày học cùng khoảng thời gian không đồng nghĩa **giờ học từng buổi** bị trùng.

Nếu trường cấm đăng ký hai lớp có **buổi học cùng thời điểm**, cần mô hình hóa ngày/giờ và buổi học, không thể suy từ `start_date`/`end_date` đơn giản. Khi đó phải kiểm tra các cặp khoảng thời gian thực tế, kể cả trường hợp:

- Hai buổi **vừa chạm biên** (kết thúc 10:00, buổi kế tiếp bắt đầu 10:00): hợp lệ hay không?
- Hai buổi trùng một phần.
- Buổi học kéo dài qua ngày hoặc thay đổi theo múi giờ.
- Lịch học được thay đổi sau khi sinh viên đã đăng ký.

Đây là ví dụ kiểm chứng giúp nhận ra **thiếu thực thể/thuộc tính**, không chỉ thiếu câu SQL.

### 11.3. Xóa dữ liệu và lưu lịch sử

Hãy hỏi: “Có được xóa sinh viên đã có lịch sử đăng ký không?”. Với FK mặc định theo hành vi DBMS, việc xóa sinh viên có bản ghi Enrollment tham chiếu thường bị ngăn nếu không cấu hình hành động khác.

Các lựa chọn nghiệp vụ:

- **Từ chối xóa** sinh viên nếu còn lịch sử cần bảo toàn.
- **Đánh dấu ngừng hoạt động (soft delete)** ở thực thể Student.
- **Ẩn danh hoặc lưu giữ có kiểm soát** những phần dữ liệu cần tuân thủ quy định áp dụng.
- **Cascade delete** chỉ khi chủ nghiệp vụ xác nhận rằng việc mất các bản ghi con là hợp lệ.

Không có lựa chọn nào đúng cho mọi hệ thống. Test “xóa sinh viên có nhiều đăng ký” là một **trường hợp biên bắt buộc thảo luận** trước khi chọn `ON DELETE CASCADE` hoặc các hành động FK khác.

## 12. Kiểm chứng mô hình bằng tư duy phản ví dụ

Để tìm lỗ hổng, đừng chỉ hỏi “mô hình có lưu được dữ liệu chuẩn không?”. Hãy thử đặt những yêu cầu khiến thiết kế hiện tại **không biểu diễn được** hoặc **biểu diễn sai**.

### 12.1. Bốn loại phản ví dụ hữu ích

| Loại | Câu hỏi thử | Lỗi mô hình thường phát hiện |
|---|---|---|
| **Về số lượng** | Không có con nào? Một con? Hai con? Một triệu con? | Chọn sai 0..N với 1..N; đặt giới hạn cố định bằng các cột lặp. |
| **Về tính bắt buộc** | Có thể chưa có giảng viên? Có thể có giảng viên chưa mở lớp? | Gắn `NOT NULL` sai; quan hệ bắt buộc nhưng schema cho phép bỏ trống. |
| **Về định danh** | Hai thực thể trùng tên? Đổi mã? Tạo lại một quan hệ đã hủy? | Dùng tên làm khóa, thiếu khóa ứng viên, không lưu được nhiều lần phát sinh. |
| **Về thời gian và đồng thời** | Hai thao tác cùng lúc? Đổi lịch? Dữ liệu cũ còn hợp lệ không? | Thiếu quy tắc giao dịch, lịch sử, thời điểm hiệu lực hoặc cơ chế chống tranh chấp. |

### 12.2. Các câu hỏi phỏng vấn người dùng nghiệp vụ

Đối với bài toán đào tạo, nên hỏi cụ thể:

- Một học phần có thể chưa mở lớp trong một học kỳ không?
- Có thể công bố lớp khi chưa phân công giảng viên không? Nếu có, đến thời điểm nào là hạn chót?
- Một sinh viên có thể đăng ký cùng một lớp hai lần trong cùng kỳ không? Nếu hủy và đăng ký lại, hệ thống phải giữ mấy bản ghi lịch sử?
- Lượt `WAITLISTED` có chiếm chỗ không? Khi được chuyển sang `CONFIRMED`, chỗ được giữ bằng thao tác nào?
- Sau khi đủ sức chứa, có trường hợp ngoại lệ cho quản trị viên không? Nếu có, mô hình ghi lại người cho phép, lý do và thời điểm ở đâu?
- Một lớp có thể đổi học phần, đổi giảng viên, giảm sức chứa hoặc thay lịch sau khi đã có đăng ký không?
- Khi một sinh viên nghỉ học, có xóa tài khoản không, và lịch sử kết quả học tập cần giữ gì?

Câu trả lời phải được ghi thành **quy tắc kiểm thử có kết quả kỳ vọng**, thay vì chỉ lưu trong ghi chú thiết kế hoặc giả định cá nhân của lập trình viên.

## 13. Cách thực hiện một vòng kiểm chứng có thể lặp lại

Một vòng kiểm chứng tốt là **quy trình lặp** giữa thiết kế, dữ liệu và phản hồi nghiệp vụ:

```mermaid
flowchart TD
    A["Chốt quy tắc nghiệp vụ"] --> B["Vẽ ERD và xác định bội số"]
    B --> C["Chuyển thành lược đồ và ràng buộc"]
    C --> D["Tạo bộ dữ liệu mẫu có chủ đích"]
    D --> E["Chạy ca hợp lệ, ca sai và ca biên"]
    E --> F{"Kết quả có khớp yêu cầu?"}
    F -->|"Không"| G["Phân loại: sai ERD, thiếu constraint, hay thiếu xử lý giao dịch"]
    G --> B
    F -->|"Có"| H["Kiểm thử lịch sử, đồng thời, migration và tích hợp"]
    H --> I["Lưu bộ test làm hồi quy"]
```

Các bước thực hành:

1. **Ghi quy tắc thành câu kiểm tra được.** Ví dụ: “Mỗi Section thuộc đúng một Course”, “Một Student có thể có 0 Enrollment”.
2. **Lập ERD và ánh xạ bảng/khóa.** Ghi rõ chiều quan hệ, ràng buộc `NULL`, cặp duy nhất và phạm vi định danh.
3. **Tạo fixture tối thiểu.** Sử dụng ID cố định, cố ý có hàng không liên kết, liên kết nhiều, `NULL`, trạng thái thay thế và giá trị biên.
4. **Viết test hợp lệ.** Trường hợp phải được DBMS chấp nhận và truy vấn phải trả kết quả dự kiến.
5. **Viết test âm tính.** Trường hợp phải bị từ chối bởi đúng FK/PK/`CHECK`/`UNIQUE`, không chỉ bất kỳ lỗi SQL nào.
6. **Đối soát quy tắc không có constraint trực tiếp.** Dùng truy vấn phát hiện vi phạm và test logic ứng dụng/giao dịch, nhất là sức chứa, thời gian, lịch sử.
7. **Kiểm thử đồng thời và luồng lỗi.** Hai yêu cầu đăng ký cùng lúc; timeout ở `COMMIT`; thử lại yêu cầu; sửa sức chứa khi đang có người học.
8. **Kiểm tra khi dữ liệu thay đổi.** Xóa/đổi khóa, nhập dữ liệu từ hệ cũ, đổi quy tắc tùy chọn thành bắt buộc và giữ tính toàn vẹn.
9. **Đóng gói test hồi quy.** Mỗi lần sửa ERD hoặc migration phải chạy lại những ca đã có và thêm ca phản ví dụ mới.

### 13.1. Đừng chỉ kiểm chứng bằng kiểm tra thủ công

Bộ dữ liệu và các câu SQL có thể được tổ chức thành **integration tests** trong pipeline phát triển. Mỗi test nên có:

- **Điều kiện ban đầu (Given):** những hàng nào tồn tại, ràng buộc gì đang bật.
- **Hành động (When):** chèn, cập nhật, xóa hoặc truy vấn nào được thực hiện.
- **Kỳ vọng (Then):** thành công, loại lỗi, số hàng, nội dung hàng, hoặc trạng thái sau `ROLLBACK`.
- **Bằng chứng:** SQLSTATE/mã lỗi, kết quả truy vấn, số hàng cập nhật và dữ liệu đối soát sau test.

Cần bảo đảm test **độc lập và có thể chạy lại**: dùng database test, transaction rollback, schema test riêng hoặc môi trường được tạo lại. Tránh để một ca cố ý chèn dữ liệu sai làm hỏng các ca sau.

### 13.2. Phân loại lỗi để sửa đúng tầng

| Kết quả thử | Nguyên nhân có thể có | Hướng xử lý |
|---|---|---|
| Dữ liệu hợp lệ bị FK/`NOT NULL` từ chối. | Đã chọn sai chiều bắt buộc hoặc thứ tự ghi. | Rà quy tắc; sửa ERD/cột hoặc điều chỉnh thứ tự giao dịch. |
| Dữ liệu trùng được chấp nhận. | Thiếu `UNIQUE` hoặc sai phạm vi khóa. | Xác định khóa ứng viên và thêm ràng buộc đúng. |
| Dữ liệu không vượt giới hạn cột nhưng sai nghiệp vụ. | Quy tắc liên nhiều hàng chưa được thực thi. | Thêm giao dịch, cơ chế phối hợp, trigger hoặc thiết kế lại. |
| Không lưu được đăng ký lần thứ hai sau hủy. | Mô hình chỉ lưu một quan hệ hiện thời. | Làm rõ yêu cầu lịch sử, bổ sung thực thể sự kiện/lần phát sinh. |
| Test thiếu dữ liệu không xuất hiện trong báo cáo. | Dùng `INNER JOIN` hoặc lọc làm mất hàng 0 quan hệ. | Dùng `LEFT JOIN`/`NOT EXISTS` và đếm đúng cột liên kết. |
| Có kết quả sai khi nhiều người cùng thao tác. | Race condition hoặc mức cô lập/khóa chưa phù hợp. | Kiểm thử và sửa ranh giới giao dịch, xử lý xung đột và retry. |

## 14. Bài tập tự kiểm tra

**Tình huống 1 — Quan hệ tùy chọn.** Sơ đồ ghi một lớp có thể có **0 hoặc 1 giảng viên**, nhưng cột `sections.instructor_id` lại được khai báo `NOT NULL`. Dữ liệu nào giúp phát hiện sai lệch?

**Gợi ý:** tạo một lớp chưa có giảng viên. Theo nghiệp vụ nó phải được chấp nhận, nhưng schema sẽ từ chối; cần làm rõ và sửa tính bắt buộc của thuộc tính hoặc của nghiệp vụ.

**Tình huống 2 — Đếm quan hệ bằng LEFT JOIN.** Một học phần chưa mở lớp. Vì sao `COUNT(*)` trong truy vấn `LEFT JOIN` có thể trả 1 nhưng `COUNT(s.section_id)` trả 0?

**Gợi ý:** `LEFT JOIN` vẫn tạo một hàng kết quả cho học phần không có lớp, với cột phía `sections` là `NULL`; `COUNT(*)` đếm hàng, còn `COUNT(s.section_id)` bỏ qua `NULL`.

**Tình huống 3 — Mối quan hệ N:M.** Một sinh viên đăng ký ba lớp, mỗi lớp có nhiều sinh viên. Có nên thêm ba cột `section_1`, `section_2`, `section_3` vào `students`?

**Gợi ý:** không nên. Bảng `enrollments` liên kết hai thực thể và cho phép số lượng biến đổi; mỗi lượt đăng ký có thể lưu trạng thái và ngày đăng ký riêng.

**Tình huống 4 — Trùng cùng cặp.** Hai hàng `enrollments` có cùng `student_id = 101` và `section_id = 1001`. Theo mô hình hiện tại, đó là lỗi gì?

**Gợi ý:** vi phạm khóa chính kết hợp. Nếu nghiệp vụ thực sự cần lưu nhiều lần đăng ký của cùng cặp, nên thay đổi mô hình lịch sử có kiểm soát, không xóa ràng buộc tùy tiện.

**Tình huống 5 — Sức chứa.** Lớp 1001 có `capacity = 2`, đang có 2 lượt `CONFIRMED`. Chèn lượt `CONFIRMED` thứ ba với student_id hợp lệ và cặp khóa chưa trùng thì `CHECK (capacity > 0)` có tự ngăn không?

**Gợi ý:** không. `CHECK` đó chỉ xác nhận **capacity dương**, không đếm hàng `Enrollment`. Cần kiểm tra sức chứa bằng quy trình giao dịch an toàn khi đồng thời.

**Tình huống 6 — Hủy rồi đăng ký lại.** Chủ nghiệp vụ yêu cầu báo cáo **mỗi lần đăng ký, lần hủy và lần đăng ký lại**. Một hàng `Enrollment` lưu trạng thái cuối có đáp ứng không?

**Gợi ý:** không đầy đủ. Cần mô hình hóa sự kiện hoặc mỗi lần phát sinh, rồi định nghĩa quan hệ với bản ghi đăng ký hiện tại và ràng buộc không trùng đang hoạt động.

**Tình huống 7 — Bản ghi mồ côi.** Truy vấn `enrollments LEFT JOIN students` tìm thấy mã sinh viên không khớp. Có nên gọi đây là sinh viên “chưa có đăng ký” không?

**Gợi ý:** không. Đó là bản ghi đăng ký tham chiếu sinh viên không tồn tại — lỗi toàn vẹn; “sinh viên chưa đăng ký” là hàng trong `students` không có hàng tương ứng ở `enrollments`.

**Tình huống 8 — Cận thời gian.** Lớp có `start_date = end_date`. `CHECK (start_date <= end_date)` chấp nhận. Kết quả này có sai không?

**Gợi ý:** chưa đủ thông tin để nói sai. Đó là quy tắc hiện tại cho phép lớp diễn ra trong một ngày. Nếu cần tối thiểu hai ngày, phải sửa yêu cầu và ràng buộc tương ứng.

**Tình huống 9 — Giảng viên dạy hai lớp.** Bảng `sections` dùng `instructor_id` làm FK; một giảng viên dạy hai lớp. Cần ràng buộc `UNIQUE(instructor_id)` không?

**Gợi ý:** không. `UNIQUE` sẽ cấm một giảng viên được tham chiếu bởi nhiều lớp, biến quan hệ 1:N thành giới hạn 1:1 trên những giá trị không `NULL`.

**Tình huống 10 — Race condition.** Hai người cùng đăng ký chỗ cuối; cả hai đều chạy `SELECT COUNT(*)` và đều thấy còn một chỗ. Vì sao kiểm thử từng yêu cầu riêng lẻ chưa đủ?

**Gợi ý:** vì khi chạy song song, cả hai có thể vượt qua kiểm tra trước khi ghi. Cần test đồng thời và cơ chế đồng bộ/giao dịch phù hợp, không chỉ kiểm tra dữ liệu mẫu ở trạng thái tĩnh.

**Tình huống 11 — Xóa dữ liệu.** Một sinh viên đã hoàn tất nhiều môn. Người dùng yêu cầu xóa sinh viên khỏi danh sách hoạt động. Có nên đặt `ON DELETE CASCADE` để xóa toàn bộ Enrollment không?

**Gợi ý:** chưa thể quyết định. Cần hỏi về lịch sử học tập, yêu cầu lưu giữ và quyền xóa dữ liệu. Có thể dùng trạng thái không hoạt động hoặc thiết kế bảo vệ dữ liệu lịch sử.

**Tình huống 12 — Test âm tính báo lỗi sai.** Một test cần xác nhận PK chặn đăng ký trùng, nhưng câu SQL thất bại vì bảng `enrollments` chưa được tạo. Test có được xem là đạt không?

**Gợi ý:** không. Phải kiểm tra **đúng loại lỗi ràng buộc**, xác nhận môi trường có schema và fixture đầy đủ, rồi kiểm tra dữ liệu sau test.

## Tổng kết

**Kiểm chứng sơ đồ bằng dữ liệu mẫu và các trường hợp biên** là cách chuyển ERD từ một bản vẽ có vẻ hợp lý thành một mô hình **có thể bị thử thách bằng tình huống cụ thể**. Hãy kiểm tra không chỉ những hàng bình thường mà cả **0, 1, nhiều quan hệ; `NULL`; trùng khóa; tham chiếu không tồn tại; giá trị sát biên; hủy/đăng ký lại; xóa lịch sử; và nhiều thao tác đồng thời**.

Dữ liệu mẫu tốt cần đi cùng **kết quả kỳ vọng được chủ nghiệp vụ xác nhận**, ràng buộc SQL có thể kiểm thử, truy vấn đối soát và test hồi quy. Một số quy tắc như khóa ngoại và tính duy nhất có thể được DBMS bảo vệ trực tiếp; các quy tắc xuyên nhiều hàng, theo thời gian hoặc liên quan đến nhiều giao dịch có thể cần thiết kế và phối hợp bổ sung.

Nguyên tắc cuối cùng là: **đừng chỉ hỏi “ERD có vẽ được tình huống này không?”, hãy hỏi “dữ liệu nào chứng minh nó đúng, dữ liệu nào khiến nó sai, và cơ chế nào thật sự ngăn trạng thái sai được lưu?”** Đó là nền tảng để chuyển từ mô hình thực thể sang bảng, khóa, ràng buộc toàn vẹn, SQL, giao dịch và vận hành cơ sở dữ liệu đáng tin cậy.

