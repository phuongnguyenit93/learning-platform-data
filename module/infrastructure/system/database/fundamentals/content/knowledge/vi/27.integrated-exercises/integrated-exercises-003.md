# Chuyển mô hình ER thành lược đồ bảng, khóa và ràng buộc

Thiết kế cơ sở dữ liệu quan hệ bắt đầu từ yêu cầu nghiệp vụ, không bắt đầu bằng việc tạo bảng theo cảm tính. Người thiết kế cần xác định những đối tượng cần lưu, thuộc tính của chúng, cách các đối tượng liên hệ với nhau và những quy tắc dữ liệu luôn phải đúng. Sau đó mới chuyển mô hình thực thể – liên kết (Entity–Relationship, ER) thành các bảng, khóa và ràng buộc mà DBMS có thể thực thi.

Bài thực hành này dùng hệ thống đăng ký học phần của một trường học làm ví dụ xuyên suốt. Từ mô tả nghiệp vụ, người học sẽ xác định thực thể, khóa, lực lượng và tính bắt buộc của quan hệ; chuyển quan hệ 1–1, 1–N và N–N thành lược đồ quan hệ; chọn khóa chính, khóa ngoại, khóa duy nhất; viết DDL; rồi kiểm tra dữ liệu hợp lệ và không hợp lệ. Ví dụ dùng PostgreSQL, nhưng quy tắc thiết kế ER và ánh xạ quan hệ áp dụng rộng rãi cho các hệ quản trị quan hệ.

Bài thuộc chương **Thực hành tổng hợp** của **DATABASE_FUNDAMENTALS**. Nội dung kết hợp mô hình dữ liệu, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa và SQL để giúp người học hoàn thành một thiết kế có thể triển khai và kiểm thử.

## 1. Bài toán: hệ thống đăng ký học phần

Một trường cần quản lý sinh viên, giảng viên, môn học, học kỳ, lớp học phần và việc sinh viên đăng ký lớp học phần.

Các yêu cầu nghiệp vụ:

1. Mỗi sinh viên có mã sinh viên duy nhất, họ tên, email và thời điểm tạo hồ sơ.
2. Mỗi giảng viên có mã giảng viên duy nhất, họ tên và email.
3. Mỗi môn học có mã môn duy nhất, tên môn và số tín chỉ.
4. Mỗi học kỳ có mã học kỳ duy nhất, ngày bắt đầu và ngày kết thúc.
5. Một môn học có thể được mở thành nhiều lớp học phần ở các học kỳ khác nhau.
6. Mỗi lớp học phần thuộc đúng một môn học, đúng một học kỳ và được phân công cho một giảng viên.
7. Trong cùng một môn học và học kỳ, có thể có nhiều lớp học phần; số thứ tự lớp phân biệt các lớp.
8. Một sinh viên có thể đăng ký nhiều lớp học phần. Một lớp học phần có thể có nhiều sinh viên.
9. Một sinh viên chỉ được có một hồ sơ đăng ký cho một lớp học phần. Hồ sơ lưu thời điểm đăng ký, trạng thái và điểm số nếu đã có.
10. Số tín chỉ phải nằm trong một khoảng hợp lệ; sức chứa lớp phải lớn hơn 0; điểm số nếu có phải nằm trong thang điểm quy định.
11. Không được xóa sinh viên, môn học, học kỳ, giảng viên hoặc lớp học phần khi việc xóa làm mất lịch sử đăng ký cần lưu.

Đây là mô tả nghiệp vụ. Nó chưa nói trực tiếp phải tạo bao nhiêu bảng. Nhiệm vụ thiết kế là tìm mô hình dữ liệu thể hiện đúng các quy tắc trên, tránh lưu lặp và bảo vệ dữ liệu khi nhiều người dùng cùng thao tác.

## 2. Bước 1 — Xác định thực thể và thuộc tính

**Thực thể (entity)** là đối tượng hoặc khái niệm mà hệ thống cần lưu thông tin riêng. Từ yêu cầu trên, ta nhận diện sáu thực thể chính:

| Thực thể | Ý nghĩa | Một số thuộc tính |
| --- | --- | --- |
| Student | Sinh viên | student_no, full_name, email, created_at |
| Instructor | Giảng viên | instructor_no, full_name, email |
| Course | Môn học | course_code, course_name, credits |
| AcademicTerm | Học kỳ | term_code, starts_on, ends_on |
| CourseOffering | Lớp học phần được mở trong một học kỳ | course, term, instructor, section_no, capacity |
| Enrollment | Hồ sơ đăng ký của một sinh viên vào một lớp học phần | student, offering, enrolled_at, status, score |

### 2.1. Phân biệt Course và CourseOffering

Một môn học là khái niệm chương trình, ví dụ “Cơ sở dữ liệu”. Lớp học phần là một lần mở môn học trong một học kỳ cụ thể, có giảng viên, số lớp và sức chứa riêng.

Nếu gộp Course và CourseOffering vào một bảng, tên môn, số tín chỉ có thể bị lặp ở mỗi học kỳ hoặc mỗi lớp. Khi tên môn thay đổi, phải sửa nhiều hàng và dễ tạo dữ liệu không nhất quán.

Tách hai thực thể giúp:

- Course lưu thông tin ổn định của môn học.
- CourseOffering lưu từng lần mở lớp.
- Nhiều lớp học phần cùng tham chiếu một Course.
- Một CourseOffering có thể thay đổi giảng viên hoặc sức chứa mà không sửa thông tin gốc của Course.

### 2.2. Thuộc tính và miền giá trị

Mỗi thuộc tính cần xác định kiểu dữ liệu, miền giá trị, tính bắt buộc và khả năng lặp.

| Thuộc tính | Kiểu khái niệm | Quy tắc |
| --- | --- | --- |
| student_no | Mã định danh nghiệp vụ | Bắt buộc, duy nhất |
| full_name | Chuỗi | Bắt buộc |
| email | Chuỗi | Bắt buộc, duy nhất theo quy tắc hệ thống |
| credits | Số nguyên | Bắt buộc, từ 1 đến 10 trong ví dụ |
| starts_on, ends_on | Ngày | Bắt buộc, starts_on không sau ends_on |
| capacity | Số nguyên | Bắt buộc, lớn hơn 0 |
| score | Số thập phân | Có thể chưa có; nếu có nằm trong khoảng 0 đến 10 |
| status | Giá trị thuộc tập trạng thái | Bắt buộc, chỉ nhận giá trị đã định nghĩa |

Không phải mọi thuộc tính đều phải là cột ngay từ đầu. Nếu một thuộc tính có nhiều giá trị độc lập, cần cân nhắc tách thành bảng liên kết. Nếu một thuộc tính là kết quả tính toán từ dữ liệu khác, cần cân nhắc có nên lưu hay tính khi truy vấn.

## 3. Bước 2 — Xác định quan hệ, lực lượng và tính bắt buộc

Sau khi nhận diện thực thể, xác định mỗi quan hệ trả lời câu hỏi gì và số lượng tham gia tối thiểu/tối đa.

### 3.1. Course và CourseOffering: quan hệ 1–N

Một Course có thể được mở thành nhiều CourseOffering. Mỗi CourseOffering thuộc đúng một Course.

- Phía Course: có thể có 0 đến nhiều lớp học phần.
- Phía CourseOffering: phải có đúng 1 môn học.

Đây là quan hệ một-nhiều (1–N).

### 3.2. AcademicTerm và CourseOffering: quan hệ 1–N

Một học kỳ có thể có nhiều lớp học phần. Mỗi lớp học phần thuộc đúng một học kỳ.

- Phía AcademicTerm: có thể có 0 đến nhiều CourseOffering.
- Phía CourseOffering: phải thuộc đúng 1 AcademicTerm.

### 3.3. Instructor và CourseOffering: quan hệ 1–N

Một giảng viên có thể dạy nhiều lớp học phần. Theo yêu cầu của bài toán, mỗi lớp học phần phải được phân công đúng một giảng viên.

- Phía Instructor: có thể phụ trách 0 đến nhiều CourseOffering.
- Phía CourseOffering: phải có đúng 1 Instructor.

Nếu nghiệp vụ cho phép lớp chưa phân công giảng viên, instructor_id có thể nullable trong giai đoạn chờ phân công. Khi đó phải thể hiện rõ trạng thái và quy tắc thay đổi; không tự ý để NULL chỉ vì muốn INSERT dễ hơn.

### 3.4. Student và CourseOffering: quan hệ N–N

Một sinh viên có thể đăng ký nhiều lớp học phần. Một lớp học phần có thể có nhiều sinh viên.

Đây là quan hệ nhiều-nhiều (N–N). Trong mô hình quan hệ, không lưu một danh sách student_id bên trong một hàng CourseOffering, cũng không tạo các cột student_1, student_2, student_3.

Thay vào đó, tạo thực thể kết hợp Enrollment:

- Mỗi Enrollment tham chiếu đúng một Student.
- Mỗi Enrollment tham chiếu đúng một CourseOffering.
- Một Student có thể có nhiều Enrollment.
- Một CourseOffering có thể có nhiều Enrollment.

Enrollment còn có các thuộc tính riêng như thời điểm đăng ký, trạng thái và điểm. Vì vậy, nó là một thực thể kết hợp (associative entity), không chỉ là một bảng nối không có thuộc tính.

### 3.5. ERD của bài toán

Sơ đồ dưới đây thể hiện các thực thể và quan hệ chính:

```mermaid
erDiagram
    STUDENT {
        bigint student_id PK
        varchar student_no UK
        varchar full_name
        varchar email UK
    }
    INSTRUCTOR {
        bigint instructor_id PK
        varchar instructor_no UK
        varchar full_name
        varchar email UK
    }
    COURSE {
        bigint course_id PK
        varchar course_code UK
        varchar course_name
        smallint credits
    }
    ACADEMIC_TERM {
        bigint term_id PK
        varchar term_code UK
        date starts_on
        date ends_on
    }
    COURSE_OFFERING {
        bigint offering_id PK
        bigint course_id FK
        bigint term_id FK
        bigint instructor_id FK
        varchar section_no
        integer capacity
    }
    ENROLLMENT {
        bigint offering_id PK,FK
        bigint student_id PK,FK
        timestamptz enrolled_at
        varchar status
        numeric score
    }

    COURSE ||--o{ COURSE_OFFERING : "được mở thành"
    ACADEMIC_TERM ||--o{ COURSE_OFFERING : "có trong"
    INSTRUCTOR ||--o{ COURSE_OFFERING : "được phân công"
    STUDENT ||--o{ ENROLLMENT : "đăng ký"
    COURSE_OFFERING ||--o{ ENROLLMENT : "nhận đăng ký"
```

Ký hiệu hai vạch biểu thị đúng một; ký hiệu vòng tròn kèm nhánh biểu thị không hoặc nhiều. Đọc từ hai phía để không nhầm:

- Mỗi Enrollment gắn với đúng một Student; một Student có thể có 0..N Enrollment.
- Mỗi Enrollment gắn với đúng một CourseOffering; một CourseOffering có thể có 0..N Enrollment.

ERD là mô hình khái niệm. Trước khi viết DDL, cần kiểm tra lại tính bắt buộc, khóa và những quy tắc chưa thể hiện bằng đường nối.

## 4. Bước 3 — Chọn khóa cho từng thực thể

**Khóa (key)** là thuộc tính hoặc tập thuộc tính dùng để nhận diện hàng và hỗ trợ xác lập quan hệ.

Các khái niệm cần phân biệt:

- **Superkey:** tập thuộc tính xác định duy nhất một hàng, có thể chứa thuộc tính dư.
- **Candidate key:** superkey tối thiểu, không thể bỏ bớt thuộc tính mà vẫn duy nhất.
- **Primary key (PK):** candidate key được chọn làm khóa chính.
- **Alternate key:** candidate key khác không được chọn làm PK.
- **Foreign key (FK):** thuộc tính hoặc tập thuộc tính tham chiếu khóa ở bảng khác.
- **Composite key:** khóa gồm nhiều thuộc tính.

### 4.1. Khóa tự nhiên và khóa thay thế

Một số thuộc tính nghiệp vụ có thể nhận diện duy nhất một thực thể:

- student_no nhận diện Student.
- instructor_no nhận diện Instructor.
- course_code nhận diện Course.
- term_code nhận diện AcademicTerm.

Đây là các khóa tự nhiên (natural key) hoặc khóa nghiệp vụ. Chúng có ý nghĩa với người dùng nhưng đôi khi có thể thay đổi do quy định, chuyển đổi hệ thống hoặc sai sót dữ liệu.

Bài thực hành chọn khóa thay thế (surrogate key) dạng số tự tăng làm PK, đồng thời giữ mã nghiệp vụ bằng UNIQUE:

| Bảng | Primary key | Candidate key nghiệp vụ |
| --- | --- | --- |
| students | student_id | student_no |
| instructors | instructor_id | instructor_no |
| courses | course_id | course_code |
| academic_terms | term_id | term_code |
| course_offerings | offering_id | (course_id, term_id, section_no) |
| enrollments | (offering_id, student_id) | Cặp sinh viên – lớp học phần |

Cách này giúp khóa tham chiếu ngắn và ổn định, trong khi mã nghiệp vụ vẫn được database bảo vệ bằng UNIQUE.

Không có quy tắc rằng mọi bảng đều phải dùng ID tự tăng. Nếu một bảng nối chỉ có ý nghĩa từ cặp khóa cha và cặp đó là định danh tự nhiên, composite primary key có thể phù hợp hơn.

### 4.2. Khóa chính phải ổn định

Một PK tốt nên:

- Có giá trị cho mọi hàng.
- Duy nhất.
- Không thay đổi trong vòng đời bản ghi nếu có thể.
- Có số lượng cột hợp lý.
- Dễ dùng trong FK và join.

Không chọn tên người, số điện thoại hoặc địa chỉ làm PK nếu các giá trị đó có thể thay đổi hoặc không bảo đảm duy nhất.

### 4.3. Vì sao Enrollment dùng khóa ghép?

Một sinh viên chỉ được có một hồ sơ đăng ký cho một lớp học phần. Vì vậy, cặp `(offering_id, student_id)` xác định duy nhất một Enrollment.

Khóa ghép vừa thể hiện quy tắc nghiệp vụ vừa ngăn đăng ký trùng. Nếu dùng enrollment_id tự tăng, vẫn phải thêm `UNIQUE(offering_id, student_id)`; nếu không, khóa thay thế không bảo vệ quy tắc “một sinh viên chỉ đăng ký một lần vào một lớp”.

Nếu nghiệp vụ sau này cho phép lưu nhiều lần đăng ký/lịch sử đăng ký cho cùng cặp sinh viên–lớp, có thể chuyển sang enrollment_id và một quy tắc UNIQUE có điều kiện cho hồ sơ đang hiệu lực. Đây là thay đổi mô hình, không chỉ là đổi kiểu PK.

## 5. Bước 4 — Quy tắc ánh xạ ER sang bảng quan hệ

Các quy tắc ánh xạ cơ bản:

### 5.1. Thực thể mạnh thành bảng

Mỗi thực thể mạnh thường trở thành một bảng. Thuộc tính đơn giản thành cột; khóa được chọn thành PK.

Ví dụ:

- Student → students
- Course → courses
- Instructor → instructors
- AcademicTerm → academic_terms

### 5.2. Quan hệ 1–N: đặt FK ở phía N

Với quan hệ Course 1–N CourseOffering, đặt `course_id` làm FK trong bảng course_offerings.

Tương tự:

- `term_id` trong course_offerings tham chiếu academic_terms.
- `instructor_id` trong course_offerings tham chiếu instructors.

Không đặt một mảng offering_id trong bảng courses. Quan hệ được biểu diễn bằng FK ở phía nhiều.

### 5.3. Quan hệ 1–1: FK kèm UNIQUE

Với quan hệ một-một, có thể đặt FK ở một trong hai bảng và thêm UNIQUE để mỗi hàng phía cha được tham chiếu tối đa một lần.

Ví dụ giả sử mỗi Student có tối đa một StudentProfile:

```sql
CREATE TABLE student_profiles (
    student_id BIGINT PRIMARY KEY
        REFERENCES students(student_id),
    date_of_birth DATE,
    address TEXT
);
```

Ở đây, student_id vừa là PK vừa là FK. Mỗi profile thuộc đúng một student và mỗi student có tối đa một profile. Tuy nhiên, schema này không tự bắt buộc mọi student phải có profile. Nếu nghiệp vụ đòi hỏi mỗi student luôn có profile, cần kiểm soát quy trình tạo hai hàng trong cùng transaction hoặc cân nhắc gộp các thuộc tính vào bảng students.

Nếu dùng profile_id làm PK riêng, vẫn cần `UNIQUE(student_id)` để giữ quan hệ tối đa một profile cho mỗi student.

### 5.4. Quan hệ N–N: tạo bảng kết hợp

Quan hệ Student N–N CourseOffering trở thành bảng enrollments có hai FK:

- offering_id → course_offerings.offering_id
- student_id → students.student_id

Nếu không có thuộc tính riêng, bảng nối có thể chỉ gồm hai FK và PK ghép. Trong bài này, Enrollment còn có enrolled_at, status và score nên cần được xem như một thực thể nghiệp vụ.

### 5.5. Quan hệ đệ quy

Một thực thể có thể liên kết với chính nó. Ví dụ môn học có thể yêu cầu một môn tiên quyết khác. Đây là quan hệ Course N–N Course và cần bảng kết hợp có hai FK cùng tham chiếu courses.

Phần mở rộng ở mục 14 sẽ minh họa cách triển khai.

### 5.6. Thuộc tính đa trị

Nếu một sinh viên có nhiều số điện thoại, không nên tạo các cột phone_1, phone_2, phone_3. Có thể tạo bảng student_phones với một hàng cho mỗi số điện thoại và FK về students.

Nếu thuộc tính có ý nghĩa riêng, ví dụ loại số điện thoại, ngày xác minh hoặc số nào là chính, các thuộc tính đó nằm trong bảng student_phones.

## 6. Bước 5 — Xác định PK, FK, UNIQUE, NOT NULL và CHECK

Sau khi ánh xạ, mỗi cột cần có ràng buộc phù hợp.

### 6.1. Primary key

Mỗi bảng cần PK để nhận diện hàng. PK tự bảo đảm duy nhất và không NULL.

### 6.2. Foreign key

FK bảo đảm giá trị tham chiếu tồn tại trong bảng được tham chiếu, hoặc NULL nếu cột FK cho phép NULL.

Trong bài toán:

- course_offerings.course_id phải tham chiếu courses.
- course_offerings.term_id phải tham chiếu academic_terms.
- course_offerings.instructor_id phải tham chiếu instructors.
- enrollments.offering_id phải tham chiếu course_offerings.
- enrollments.student_id phải tham chiếu students.

### 6.3. NOT NULL

Dùng NOT NULL cho dữ liệu bắt buộc theo nghiệp vụ. Ví dụ tên sinh viên, mã sinh viên và email không được thiếu trong mô hình này.

FK NOT NULL có nghĩa mỗi hàng con phải có hàng cha. FK nullable có nghĩa hàng con có thể chưa gắn với hàng cha. Hãy chọn theo tính bắt buộc trong ERD.

### 6.4. UNIQUE

UNIQUE bảo vệ candidate key hoặc quy tắc không trùng:

- student_no duy nhất.
- instructor_no duy nhất.
- course_code duy nhất.
- term_code duy nhất.
- course + term + section_no duy nhất.
- cặp student + offering duy nhất trong enrollments.

Trong PostgreSQL, UNIQUE mặc định cho phép nhiều hàng có NULL ở cột được ràng buộc. Nếu thuộc tính phải có giá trị và duy nhất, cần kết hợp UNIQUE với NOT NULL; không coi UNIQUE là cách thay thế NOT NULL.

Đừng chỉ kiểm tra trùng bằng SELECT trong ứng dụng. Hai request đồng thời có thể cùng vượt qua SELECT rồi cùng INSERT. UNIQUE tại DBMS mới là hàng rào chung.

### 6.5. CHECK

CHECK bảo vệ miền giá trị hoặc quan hệ giữa các cột trong cùng một hàng:

- credits BETWEEN 1 AND 10.
- starts_on <= ends_on.
- capacity > 0.
- status thuộc tập trạng thái hợp lệ.
- score nằm trong thang điểm.

Trong PostgreSQL, CHECK chỉ từ chối khi biểu thức là FALSE; nếu kết quả là NULL/UNKNOWN thì hàng vẫn được chấp nhận. Nếu cột bắt buộc, hãy kết hợp CHECK với NOT NULL.

### 6.6. Ràng buộc không thể chỉ dùng CHECK

Một số quy tắc liên quan nhiều hàng, ví dụ số sinh viên đăng ký không vượt sức chứa lớp. CHECK không thể tổng hợp các hàng Enrollment khác một cách an toàn. Quy tắc đó cần transaction, khóa phù hợp hoặc một mô hình dữ liệu khác.

## 7. Bước 6 — Tạo lược đồ SQL hoàn chỉnh

DDL dưới đây triển khai mô hình cốt lõi. Các lệnh dùng cú pháp PostgreSQL.

### 7.1. Bảng students

```sql
CREATE TABLE students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY,
    student_no VARCHAR(20) NOT NULL,
    full_name  VARCHAR(150) NOT NULL,
    email      VARCHAR(254) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_students PRIMARY KEY (student_id),
    CONSTRAINT uq_students_student_no UNIQUE (student_no),
    CONSTRAINT uq_students_email UNIQUE (email)
);
```

student_id là khóa thay thế. student_no và email là các giá trị nghiệp vụ cần duy nhất. created_at được database tự điền nếu INSERT không cung cấp giá trị.

Lưu ý: UNIQUE(email) trong PostgreSQL phân biệt chuỗi theo collation và phép so sánh của kiểu dữ liệu. Nếu quy tắc yêu cầu email không phân biệt chữ hoa/chữ thường, cần chuẩn hóa giá trị hoặc dùng kiểu/cơ chế phù hợp, chẳng hạn citext hay unique index trên lower(email). Không nên giả định mọi hệ thống xem “A@example.edu” và “a@example.edu” là cùng một giá trị.

### 7.2. Bảng instructors

```sql
CREATE TABLE instructors (
    instructor_id BIGINT GENERATED ALWAYS AS IDENTITY,
    instructor_no VARCHAR(20) NOT NULL,
    full_name     VARCHAR(150) NOT NULL,
    email         VARCHAR(254) NOT NULL,

    CONSTRAINT pk_instructors PRIMARY KEY (instructor_id),
    CONSTRAINT uq_instructors_no UNIQUE (instructor_no),
    CONSTRAINT uq_instructors_email UNIQUE (email)
);
```

### 7.3. Bảng courses

```sql
CREATE TABLE courses (
    course_id   BIGINT GENERATED ALWAYS AS IDENTITY,
    course_code VARCHAR(20) NOT NULL,
    course_name VARCHAR(200) NOT NULL,
    credits     SMALLINT NOT NULL,

    CONSTRAINT pk_courses PRIMARY KEY (course_id),
    CONSTRAINT uq_courses_code UNIQUE (course_code),
    CONSTRAINT ck_courses_credits CHECK (credits BETWEEN 1 AND 10)
);
```

Số tín chỉ là SMALLINT vì miền giá trị nhỏ. CHECK bảo vệ miền nghiệp vụ. NOT NULL ngăn giá trị chưa biết lọt qua do ngữ nghĩa ba giá trị của SQL.

### 7.4. Bảng academic_terms

```sql
CREATE TABLE academic_terms (
    term_id   BIGINT GENERATED ALWAYS AS IDENTITY,
    term_code VARCHAR(30) NOT NULL,
    starts_on DATE NOT NULL,
    ends_on   DATE NOT NULL,

    CONSTRAINT pk_academic_terms PRIMARY KEY (term_id),
    CONSTRAINT uq_academic_terms_code UNIQUE (term_code),
    CONSTRAINT ck_academic_terms_dates CHECK (starts_on <= ends_on)
);
```

CHECK so sánh hai cột cùng một hàng. Do cả hai cột đều NOT NULL, biểu thức không thể trở thành UNKNOWN do thiếu ngày.

### 7.5. Bảng course_offerings

```sql
CREATE TABLE course_offerings (
    offering_id   BIGINT GENERATED ALWAYS AS IDENTITY,
    course_id     BIGINT NOT NULL,
    term_id       BIGINT NOT NULL,
    instructor_id BIGINT NOT NULL,
    section_no    VARCHAR(10) NOT NULL,
    capacity      INTEGER NOT NULL,
    room          VARCHAR(50),

    CONSTRAINT pk_course_offerings PRIMARY KEY (offering_id),

    CONSTRAINT fk_offerings_course
        FOREIGN KEY (course_id)
        REFERENCES courses(course_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_offerings_term
        FOREIGN KEY (term_id)
        REFERENCES academic_terms(term_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_offerings_instructor
        FOREIGN KEY (instructor_id)
        REFERENCES instructors(instructor_id)
        ON DELETE RESTRICT,

    CONSTRAINT uq_offering_course_term_section
        UNIQUE (course_id, term_id, section_no),

    CONSTRAINT ck_offerings_capacity CHECK (capacity > 0)
);
```

Các FK đều NOT NULL vì yêu cầu nói mỗi lớp học phần phải có đúng một môn, một học kỳ và một giảng viên. room được phép NULL nếu thông tin phòng chưa được phân công hoặc không áp dụng cho lớp trực tuyến.

UNIQUE ghép ngăn mở hai lớp có cùng môn, học kỳ và số lớp. Không cần tạo ba cột riêng để kiểm tra từng thành phần; quy tắc duy nhất áp dụng cho cả tổ hợp.

### 7.6. Bảng enrollments

```sql
CREATE TABLE enrollments (
    offering_id BIGINT NOT NULL,
    student_id  BIGINT NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status      VARCHAR(20) NOT NULL DEFAULT 'enrolled',
    score       NUMERIC(4, 2),

    CONSTRAINT pk_enrollments
        PRIMARY KEY (offering_id, student_id),

    CONSTRAINT fk_enrollments_offering
        FOREIGN KEY (offering_id)
        REFERENCES course_offerings(offering_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_enrollments_student
        FOREIGN KEY (student_id)
        REFERENCES students(student_id)
        ON DELETE RESTRICT,

    CONSTRAINT ck_enrollments_status
        CHECK (status IN ('enrolled', 'completed', 'cancelled')),

    CONSTRAINT ck_enrollments_score
        CHECK (score IS NULL OR score BETWEEN 0 AND 10)
);
```

PK ghép bảo đảm một sinh viên chỉ có một hàng đăng ký cho mỗi lớp học phần. Hai FK bảo đảm sinh viên và lớp học phần tồn tại. Score được phép NULL khi chưa có điểm; nếu có thì phải từ 0 đến 10.

Trong mô hình này, một hồ sơ đã hủy vẫn được giữ lại và không tạo thêm hàng mới cho cùng cặp sinh viên–lớp. Nếu sinh viên đăng ký lại, quy trình có thể cập nhật trạng thái hàng hiện có sau khi kiểm tra điều kiện nghiệp vụ. Nếu cần lưu nhiều lần đăng ký độc lập, hãy thiết kế khóa và lịch sử theo yêu cầu đó.


## 8. Bước 7 — Bổ sung index cho đường truy cập

PK và UNIQUE thường được DBMS hỗ trợ bằng index. Tuy nhiên, PostgreSQL không tự động tạo index ở phía cột tham chiếu của mọi foreign key.

PK enrollments theo thứ tự `(offering_id, student_id)` hỗ trợ tốt truy vấn danh sách sinh viên của một lớp theo offering_id. Nếu thường xuyên tìm tất cả lớp đã đăng ký của một sinh viên, cần cân nhắc index bắt đầu bằng student_id:

```sql
CREATE INDEX ix_enrollments_student
ON enrollments (student_id);

CREATE INDEX ix_offerings_instructor
ON course_offerings (instructor_id);

CREATE INDEX ix_offerings_term
ON course_offerings (term_id);
```

Index không phải constraint toàn vẹn. Nó phục vụ truy vấn và có chi phí storage cũng như INSERT/UPDATE/DELETE. Chỉ tạo index theo workload và kế hoạch truy vấn, không tạo một index cho mọi cột theo thói quen.

## 9. Bước 8 — Kiểm tra mô hình bằng dữ liệu mẫu

Giả sử hệ thống cần tạo hai sinh viên, một giảng viên, một môn học, một học kỳ và một lớp học phần.

### 9.1. Thêm dữ liệu gốc

```sql
INSERT INTO students (student_no, full_name, email)
VALUES
    ('SV001', 'Nguyen An', 'an@example.edu'),
    ('SV002', 'Tran Binh', 'binh@example.edu');

INSERT INTO instructors (instructor_no, full_name, email)
VALUES ('GV001', 'Le Minh', 'minh@example.edu');

INSERT INTO courses (course_code, course_name, credits)
VALUES ('DB101', 'Database Fundamentals', 3);

INSERT INTO academic_terms (term_code, starts_on, ends_on)
VALUES ('2026-FALL', DATE '2026-09-01', DATE '2026-12-31');
```

### 9.2. Mở lớp học phần bằng cách tra khóa

```sql
INSERT INTO course_offerings (
    course_id, term_id, instructor_id, section_no, capacity, room
)
SELECT
    c.course_id,
    t.term_id,
    i.instructor_id,
    'A',
    30,
    'B201'
FROM courses c
CROSS JOIN academic_terms t
CROSS JOIN instructors i
WHERE c.course_code = 'DB101'
  AND t.term_code = '2026-FALL'
  AND i.instructor_no = 'GV001';
```

Các cột mã nghiệp vụ đều có UNIQUE nên mỗi điều kiện tra cứu trả tối đa một hàng. Trong ứng dụng thực tế, có thể dùng `INSERT ... RETURNING` hoặc repository để lấy ID được sinh thay vì tra cứu theo mã.

### 9.3. Đăng ký sinh viên vào lớp

```sql
INSERT INTO enrollments (offering_id, student_id, status)
SELECT o.offering_id, s.student_id, 'enrolled'
FROM course_offerings o
JOIN courses c ON c.course_id = o.course_id
JOIN academic_terms t ON t.term_id = o.term_id
CROSS JOIN students s
WHERE c.course_code = 'DB101'
  AND t.term_code = '2026-FALL'
  AND o.section_no = 'A'
  AND s.student_no IN ('SV001', 'SV002');
```

Nếu chạy lại nguyên lệnh INSERT, PK ghép sẽ ngăn tạo đăng ký trùng. Ứng dụng cần quyết định có dùng `ON CONFLICT` để xử lý idempotency hay trả thông báo “đã đăng ký”; không nên âm thầm bỏ qua mọi lỗi.

### 9.4. Truy vấn xem danh sách lớp và sinh viên

```sql
SELECT
    c.course_code,
    c.course_name,
    t.term_code,
    o.section_no,
    s.student_no,
    s.full_name,
    e.status,
    e.score
FROM enrollments e
JOIN students s ON s.student_id = e.student_id
JOIN course_offerings o ON o.offering_id = e.offering_id
JOIN courses c ON c.course_id = o.course_id
JOIN academic_terms t ON t.term_id = o.term_id
WHERE c.course_code = 'DB101'
  AND t.term_code = '2026-FALL'
ORDER BY s.student_no;
```

Truy vấn cho thấy các FK hỗ trợ join giữa những bảng mà không cần lặp tên môn, tên sinh viên hoặc thông tin học kỳ trong bảng enrollments.

## 10. Bước 9 — Thử các trường hợp vi phạm constraint

Một thiết kế chỉ có ý nghĩa khi DBMS từ chối dữ liệu vi phạm.

Các thử nghiệm sau nên chạy riêng lẻ hoặc trong transaction thử nghiệm có rollback. Trong PostgreSQL, sau một lỗi SQL trong transaction, transaction thường ở trạng thái aborted cho đến khi rollback hoặc rollback về savepoint.

### 10.1. Trùng mã sinh viên

```sql
INSERT INTO students (student_no, full_name, email)
VALUES ('SV001', 'Another Student', 'another@example.edu');
```

Kết quả mong đợi: bị từ chối do `uq_students_student_no`.

### 10.2. Trùng email

```sql
INSERT INTO students (student_no, full_name, email)
VALUES ('SV003', 'New Student', 'an@example.edu');
```

Kết quả mong đợi: bị từ chối do `uq_students_email`.

### 10.3. Số tín chỉ ngoài miền

```sql
INSERT INTO courses (course_code, course_name, credits)
VALUES ('DB999', 'Invalid Course', 0);
```

Kết quả mong đợi: bị từ chối do `ck_courses_credits`.

### 10.4. Ngày học kỳ không hợp lệ

```sql
INSERT INTO academic_terms (term_code, starts_on, ends_on)
VALUES ('BAD-TERM', DATE '2026-12-31', DATE '2026-09-01');
```

Kết quả mong đợi: bị từ chối do `ck_academic_terms_dates`.

### 10.5. Lớp học phần tham chiếu môn không tồn tại

```sql
INSERT INTO course_offerings (
    course_id, term_id, instructor_id, section_no, capacity
)
SELECT 999999, t.term_id, i.instructor_id, 'X', 20
FROM academic_terms t
CROSS JOIN instructors i
WHERE t.term_code = '2026-FALL'
  AND i.instructor_no = 'GV001';
```

Kết quả mong đợi: bị từ chối do FK môn học, giả sử ID 999999 không tồn tại.

### 10.6. Đăng ký trùng sinh viên và lớp

```sql
INSERT INTO enrollments (offering_id, student_id)
SELECT o.offering_id, s.student_id
FROM course_offerings o
JOIN courses c ON c.course_id = o.course_id
JOIN academic_terms t ON t.term_id = o.term_id
CROSS JOIN students s
WHERE c.course_code = 'DB101'
  AND t.term_code = '2026-FALL'
  AND o.section_no = 'A'
  AND s.student_no = 'SV001';
```

Nếu cặp này đã tồn tại, kết quả mong đợi là PK ghép từ chối hàng trùng.

### 10.7. Điểm ngoài thang

```sql
UPDATE enrollments
SET score = 11
WHERE student_id = (
    SELECT student_id FROM students WHERE student_no = 'SV001'
);
```

Kết quả mong đợi: bị từ chối do CHECK điểm. Nếu câu UPDATE khớp nhiều Enrollment của sinh viên, tất cả hàng bị ảnh hưởng phải thỏa constraint; một hàng vi phạm có thể khiến câu lệnh thất bại.

### 10.8. Xóa hàng cha đang được tham chiếu

```sql
DELETE FROM students
WHERE student_no = 'SV001';
```

Kết quả mong đợi: bị từ chối do FK vì vẫn có Enrollment tham chiếu sinh viên này. Muốn đóng hồ sơ, có thể cập nhật trạng thái hoặc dùng quy trình lưu trữ theo chính sách dữ liệu.

## 11. Bước 10 — Kiểm tra quy tắc sức chứa khi có nhiều request

Constraint `CHECK (capacity > 0)` chỉ bảo đảm sức chứa là số dương. Nó không bảo đảm số sinh viên đăng ký không vượt capacity, vì quy tắc đó cần đếm nhiều hàng trong enrollments.

Một cách triển khai đơn giản là khóa hàng lớp học phần trong transaction trước khi đếm và thêm đăng ký:

```sql
BEGIN;

-- Khóa hàng lớp học phần để các giao dịch đăng ký cùng lớp xếp hàng.
SELECT capacity
FROM course_offerings
WHERE offering_id = 100
FOR UPDATE;

-- Sau khi đã lấy được khóa, kiểm tra số đăng ký đang chiếm chỗ.
SELECT COUNT(*)
FROM enrollments
WHERE offering_id = 100
  AND status = 'enrolled';

-- Nếu số đăng ký nhỏ hơn capacity, INSERT Enrollment.
-- Nếu đã đủ, ROLLBACK và trả thông báo lớp đã đầy.

COMMIT;
```

Đây là khung minh họa; ứng dụng phải đọc capacity và count, so sánh, rồi quyết định INSERT hoặc ROLLBACK trong cùng transaction. Mọi đường ghi đăng ký cho cùng offering phải tuân thủ cùng giao thức khóa hàng cha. Nếu một batch hoặc service khác bỏ qua khóa, bất biến sức chứa có thể bị phá.

Nếu câu SELECT ... FOR UPDATE không trả về hàng, offering_id không tồn tại và transaction phải dừng. Trong hệ thống thật, ứng dụng cũng cần xử lý lỗi INSERT, ví dụ sinh viên đã đăng ký trước đó, bằng cách rollback transaction để không giữ thay đổi dở dang.

Một cách khác là lưu thêm enrolled_count và cập nhật nguyên tử có điều kiện. Cách này có thể nhanh hơn nhưng tạo dữ liệu dẫn xuất cần đồng bộ; nếu cập nhật bộ đếm và Enrollment không nằm cùng transaction, số đếm có thể lệch. Chỉ thêm bộ đếm khi đã đo được nhu cầu và có cách đối soát.

Điểm cần nhớ: không phải mọi quy tắc nghiệp vụ đều là một constraint đơn giản. Hãy phân biệt constraint trên một hàng, constraint duy nhất/quan hệ và bất biến cần transaction hoặc khóa.

## 12. Bước 11 — Kiểm tra chuẩn hóa và tránh dữ liệu dư thừa

Một lược đồ đúng quan hệ cần giảm các bất thường khi INSERT, UPDATE và DELETE.

### 12.1. Không lưu danh sách nhiều giá trị trong một cột

Thiết kế không tốt:

```text
course_offerings(
    offering_id,
    course_code,
    student_ids = "SV001,SV002,SV003"
)
```

Cách lưu này làm khó kiểm tra FK, khó tìm một sinh viên, khó đếm số lượng và khó ngăn đăng ký trùng. Dùng bảng enrollments với một hàng cho mỗi cặp sinh viên–lớp.

### 12.2. Không lặp thông tin môn học trong lớp học phần

Không nên lưu course_name và credits trong từng course_offering nếu chúng là thuộc tính của Course. Khi tên môn thay đổi, các hàng lớp học phần có thể không được cập nhật đồng đều.

CourseOffering chỉ giữ course_id. Khi cần hiển thị tên môn, JOIN tới courses.

### 12.3. Không lặp thông tin sinh viên trong Enrollment

Không nên lưu full_name, email hoặc student_no lặp lại trong từng Enrollment nếu đó là thông tin của Student. Điều này tránh bất thường cập nhật khi sinh viên đổi email hoặc tên.

### 12.4. Đối chiếu với 1NF, 2NF và 3NF

Ba dạng chuẩn đầu giúp kiểm tra xem việc phân chia bảng có loại bỏ các cấu trúc lặp và phụ thuộc không phù hợp hay chưa:

- **1NF:** mỗi ô chứa một giá trị theo miền dữ liệu đã chọn; không lưu danh sách sinh viên trong một ô và không tạo nhóm cột lặp như phone_1, phone_2.
- **2NF:** bảng đã ở 1NF và mỗi thuộc tính không khóa phụ thuộc đầy đủ vào toàn bộ candidate key. Với Enrollment có khóa ghép (offering_id, student_id), status và score mô tả chính lần đăng ký của cặp đó; tên sinh viên chỉ phụ thuộc student_id nên thuộc bảng students.
- **3NF:** bảng đã ở 2NF và không để thuộc tính không khóa phụ thuộc bắc cầu vào khóa qua một thuộc tính không khóa khác. course_name phụ thuộc course_id, không phụ thuộc trực tiếp offering_id như một thuộc tính riêng của lớp mở; vì vậy tên môn được giữ ở courses.

Chuẩn hóa là cách phân tích phụ thuộc dữ liệu, không phải quy tắc máy móc rằng mọi dữ liệu lặp đều bị cấm. Snapshot lịch sử hoặc dữ liệu dẫn xuất có thể được lưu có chủ đích nếu có yêu cầu và cơ chế đồng bộ rõ ràng.

### 12.5. Phụ thuộc hàm trong mô hình

Một số phụ thuộc hàm chính:

- `student_id → student_no, full_name, email, created_at`
- `course_id → course_code, course_name, credits`
- `offering_id → course_id, term_id, instructor_id, section_no, capacity`
- `(offering_id, student_id) → enrolled_at, status, score`

Các thuộc tính được đặt ở bảng có khóa xác định chúng. Trong Enrollment, trạng thái và điểm phụ thuộc vào cả sinh viên và lớp học phần, nên nằm ở bảng kết hợp.

### 12.6. Khi nào được phép lưu dữ liệu lặp?

Một số hệ thống lưu snapshot tên môn hoặc đơn giá tại thời điểm giao dịch để bảo toàn lịch sử. Việc lặp dữ liệu có chủ đích cần có định nghĩa rõ: đó là giá trị lịch sử tại thời điểm nào, ai chịu trách nhiệm ghi và có được cập nhật sau này không.

Không nên nhầm snapshot lịch sử có chủ đích với việc sao chép dữ liệu thiếu kiểm soát.

## 13. Bước 12 — Đọc lại lược đồ bằng ma trận kiểm tra

Sau khi viết DDL, đối chiếu từng yêu cầu nghiệp vụ với bảng và constraint.

| Yêu cầu | Bảng/cột | Cơ chế bảo vệ |
| --- | --- | --- |
| Mã sinh viên duy nhất | students.student_no | NOT NULL + UNIQUE |
| Email sinh viên bắt buộc, không trùng | students.email | NOT NULL + UNIQUE |
| Môn học có mã duy nhất | courses.course_code | NOT NULL + UNIQUE |
| Tín chỉ trong miền hợp lệ | courses.credits | NOT NULL + CHECK |
| Ngày bắt đầu không sau ngày kết thúc | academic_terms | NOT NULL + CHECK |
| Lớp thuộc một môn | course_offerings.course_id | NOT NULL + FK |
| Lớp thuộc một học kỳ | course_offerings.term_id | NOT NULL + FK |
| Lớp có một giảng viên | course_offerings.instructor_id | NOT NULL + FK |
| Số lớp không trùng trong môn/học kỳ | course_offerings | UNIQUE ghép |
| Một sinh viên đăng ký một lớp tối đa một lần | enrollments | PK ghép |
| Enrollment tham chiếu sinh viên và lớp có thật | enrollments | Hai FK |
| Trạng thái nằm trong tập cho phép | enrollments.status | NOT NULL + CHECK |
| Điểm nếu có thuộc thang 0–10 | enrollments.score | CHECK |
| Không xóa hàng cha đang có lịch sử đăng ký | FK | ON DELETE RESTRICT |
| Sức chứa dương | course_offerings.capacity | NOT NULL + CHECK |
| Số đăng ký không vượt sức chứa | Nhiều hàng Enrollment | Transaction/locking hoặc cơ chế đồng bộ |

Nếu một yêu cầu chưa có cột hoặc cơ chế bảo vệ, cần quay lại ERD hoặc DDL. Nếu một constraint không tương ứng với yêu cầu nào, hãy kiểm tra xem đó có phải quy tắc thật hay giả định do người thiết kế tự thêm.

## 14. Phần mở rộng — Môn học tiên quyết (quan hệ đệ quy N–N)

Một môn học có thể yêu cầu một hoặc nhiều môn tiên quyết. Một môn cũng có thể là tiên quyết cho nhiều môn khác.

Đây là quan hệ N–N giữa Course với chính Course. Tạo bảng course_prerequisites:

```sql
CREATE TABLE course_prerequisites (
    course_id BIGINT NOT NULL,
    prerequisite_course_id BIGINT NOT NULL,

    CONSTRAINT pk_course_prerequisites
        PRIMARY KEY (course_id, prerequisite_course_id),

    CONSTRAINT fk_prereq_course
        FOREIGN KEY (course_id)
        REFERENCES courses(course_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_prereq_required_course
        FOREIGN KEY (prerequisite_course_id)
        REFERENCES courses(course_id)
        ON DELETE RESTRICT,

    CONSTRAINT ck_course_not_own_prerequisite
        CHECK (course_id <> prerequisite_course_id)
);
```

Hai FK cùng tham chiếu courses nhưng có ý nghĩa khác nhau:

- course_id là môn cần học.
- prerequisite_course_id là môn phải hoàn thành trước.

PK ghép ngăn khai báo cùng một môn tiên quyết nhiều lần cho một môn. CHECK ngăn môn tự là tiên quyết của chính nó.

Tuy nhiên, CHECK này không ngăn chu trình dài, ví dụ A cần B, B cần C và C lại cần A. Phát hiện chu trình cần kiểm tra đồ thị, chẳng hạn truy vấn đệ quy, cùng cơ chế đồng thời phù hợp để hai transaction không đồng thời tạo ra hai cạnh khiến đồ thị xuất hiện chu trình.

## 15. Các lựa chọn thiết kế cần thảo luận

Không phải mọi quyết định đều có một đáp án duy nhất. Người thiết kế cần ghi rõ giả định nghiệp vụ.

### 15.1. Dùng PK tự tăng hay khóa nghiệp vụ?

- ID tự tăng ngắn, ổn định và thuận tiện cho FK.
- Mã nghiệp vụ dễ hiểu với người dùng nhưng có thể thay đổi.
- Giữ cả hai thường hợp lý: ID làm PK, mã nghiệp vụ có UNIQUE.

Nếu mã nghiệp vụ chắc chắn bất biến và ổn định, có thể cân nhắc dùng nó làm PK. Hãy đánh giá tác động khi mã thay đổi và kích thước index/FK.

### 15.2. Dùng khóa ghép hay khóa thay thế cho Enrollment?

- PK ghép trực tiếp thể hiện “một sinh viên một lớp một lần”.
- enrollment_id giúp tham chiếu một hồ sơ đăng ký từ hệ thống khác dễ hơn.
- Nếu chọn enrollment_id, phải thêm `UNIQUE(offering_id, student_id)` để giữ quy tắc hiện tại.
- Nếu cần nhiều lần đăng ký theo lịch sử, cần bổ sung attempt_no hoặc mô hình lịch sử phù hợp thay vì xóa constraint tùy tiện.

### 15.3. Có nên dùng ON DELETE CASCADE?

Trong bài toán học vụ, lịch sử đăng ký có thể cần lưu lâu dài. Vì vậy, ví dụ dùng RESTRICT để ngăn xóa hàng cha đang được tham chiếu.

CASCADE phù hợp khi dữ liệu con thực sự phụ thuộc vòng đời cha và được phép xóa cùng nhau. Ví dụ một bảng chi tiết tạm không có giá trị lịch sử có thể dùng cascade. Không dùng cascade chỉ để tránh phải xử lý FK.

### 15.4. Có nên lưu score trong Enrollment?

Điểm phụ thuộc vào sinh viên và lớp học phần, nên có thể nằm trong Enrollment. Nếu một lớp có nhiều thành phần điểm như giữa kỳ, cuối kỳ và bài tập, có thể tách bảng Assessment và AssessmentResult để biểu diễn rõ từng loại điểm.

Không nên tạo các cột score_1, score_2, score_3 nếu số thành phần có thể thay đổi. Hãy mô hình hóa thành thực thể riêng khi dữ liệu có cấu trúc lặp.

## 16. Bài thực hành tự làm

Thử hoàn thành các yêu cầu sau trước khi xem đáp án:

1. Vẽ ERD cho hệ thống đăng ký học phần từ phần mô tả nghiệp vụ.
2. Ghi cardinality và optionality ở hai đầu từng quan hệ.
3. Chọn PK và candidate key cho sáu thực thể chính.
4. Giải thích vì sao Student–CourseOffering cần bảng Enrollment.
5. Viết DDL cho students, courses, course_offerings và enrollments.
6. Thêm UNIQUE để ngăn mở hai lớp cùng môn, học kỳ và section.
7. Thêm CHECK cho credits, capacity và score.
8. Thử INSERT một Enrollment tham chiếu student_id không tồn tại.
9. Thử INSERT trùng cặp offering_id/student_id.
10. Giải thích cách ngăn số đăng ký vượt capacity khi có hai request đồng thời.
11. Thiết kế quan hệ môn tiên quyết và ngăn một môn tự là tiên quyết của chính nó.
12. Đề xuất cách lưu lịch sử khi sinh viên hủy rồi đăng ký lại.

## 17. Đáp án và giải thích

### Bài 1 — ERD

Sáu thực thể chính: Student, Instructor, Course, AcademicTerm, CourseOffering và Enrollment. Các quan hệ 1–N: Course–CourseOffering, AcademicTerm–CourseOffering, Instructor–CourseOffering. Quan hệ Student–CourseOffering là N–N và được tách qua Enrollment.

### Bài 2 — Cardinality và optionality

- Một Course có thể có 0..N CourseOffering; mỗi CourseOffering có đúng 1 Course.
- Một AcademicTerm có thể có 0..N CourseOffering; mỗi CourseOffering thuộc đúng 1 AcademicTerm.
- Một Instructor có thể dạy 0..N CourseOffering; mỗi CourseOffering có đúng 1 Instructor theo giả định bài toán.
- Một Student có thể có 0..N Enrollment; mỗi Enrollment có đúng 1 Student.
- Một CourseOffering có thể có 0..N Enrollment; mỗi Enrollment có đúng 1 CourseOffering.

### Bài 3 — Khóa

- students: PK student_id; candidate key student_no và email.
- instructors: PK instructor_id; candidate key instructor_no và email.
- courses: PK course_id; candidate key course_code.
- academic_terms: PK term_id; candidate key term_code.
- course_offerings: PK offering_id; candidate key (course_id, term_id, section_no).
- enrollments: PK ghép (offering_id, student_id).

Candidate key phải duy nhất và tối thiểu. Không đưa thêm cột không cần thiết vào khóa ghép.

### Bài 4 — Vì sao cần Enrollment?

Student và CourseOffering có quan hệ N–N. Bảng Enrollment chuyển quan hệ này thành hai quan hệ 1–N, đồng thời lưu được enrolled_at, status và score. PK ghép ngăn cùng một sinh viên có hai hồ sơ cho một lớp theo mô hình hiện tại.

### Bài 5 — DDL

Có thể dùng DDL ở mục 7. Điểm cần kiểm tra là các FK ở phía CourseOffering và Enrollment phải NOT NULL theo tính bắt buộc của yêu cầu; các mã nghiệp vụ cần UNIQUE; các miền giá trị cần CHECK.

### Bài 6 — UNIQUE ghép

```sql
ALTER TABLE course_offerings
ADD CONSTRAINT uq_offering_course_term_section
UNIQUE (course_id, term_id, section_no);
```

Nếu constraint đã được khai báo khi CREATE TABLE, không chạy lại lệnh ALTER này. Ví dụ minh họa cách bổ sung constraint vào schema hiện có.

### Bài 7 — CHECK

```sql
ALTER TABLE courses
ADD CONSTRAINT ck_courses_credits
CHECK (credits BETWEEN 1 AND 10);

ALTER TABLE course_offerings
ADD CONSTRAINT ck_offerings_capacity
CHECK (capacity > 0);

ALTER TABLE enrollments
ADD CONSTRAINT ck_enrollments_score
CHECK (score IS NULL OR score BETWEEN 0 AND 10);
```

Nếu các constraint đã tồn tại trong DDL mục 7 thì không cần thêm lại.

### Bài 8 — FK bị vi phạm

```sql
INSERT INTO enrollments (offering_id, student_id)
VALUES (100, 999999);
```

Nếu student_id 999999 không tồn tại, DBMS từ chối do FK. Trong PostgreSQL, lỗi thường có SQLSTATE `23503` (foreign key violation).

### Bài 9 — Đăng ký trùng

Thực hiện hai lần cùng cặp offering_id và student_id. Lần thứ hai bị từ chối do PK ghép. PostgreSQL thường trả SQLSTATE `23505` (unique violation).

### Bài 10 — Giới hạn sức chứa

Dùng transaction khóa hàng course_offerings bằng SELECT ... FOR UPDATE, đếm Enrollment đang chiếm chỗ, rồi INSERT nếu còn chỗ. Mọi đường ghi phải tuân thủ cùng giao thức. Có thể dùng SERIALIZABLE hoặc bộ đếm nguyên tử nếu thiết kế và xử lý retry phù hợp.

### Bài 11 — Môn tiên quyết

Dùng course_prerequisites với hai FK cùng tham chiếu courses, PK ghép và CHECK course_id <> prerequisite_course_id. Muốn ngăn chu trình nhiều cạnh cần kiểm tra đồ thị và xử lý concurrency; CHECK đơn giản không đủ.

### Bài 12 — Lịch sử đăng ký

Nếu chỉ cần một hồ sơ hiện tại cho mỗi cặp sinh viên–lớp, giữ PK ghép và chuyển status sang cancelled/enrolled theo quy trình. Nếu cần nhiều lần thử độc lập, thêm enrollment_id và attempt_no hoặc mô hình lịch sử; khóa duy nhất phải phản ánh quy tắc mới.

## 18. Kiểm tra schema sau khi triển khai

Sau khi chạy migration, đừng chỉ tin vào file DDL hoặc annotation ORM. Hãy xác minh constraint thực sự tồn tại trong database.

Trong PostgreSQL, có thể xem constraint của một bảng bằng catalog:

```sql
SELECT
    conname,
    contype,
    convalidated
FROM pg_constraint
WHERE conrelid = 'public.enrollments'::regclass
ORDER BY conname;
```

Một số giá trị contype thường gặp: `p` là primary key, `u` là unique, `f` là foreign key và `c` là check constraint. Tên schema trong ví dụ là public; thay bằng schema thực tế.

Sau đó chạy integration test:

- Dữ liệu hợp lệ được INSERT.
- Dữ liệu vi phạm PK/UNIQUE/FK/NOT NULL/CHECK bị từ chối.
- DELETE hàng cha đang được tham chiếu tuân theo ON DELETE.
- Hai request đồng thời không tạo đăng ký trùng.
- Transaction thất bại được rollback đúng.
- Query nghiệp vụ JOIN ra kết quả đúng.
- Migration chạy được trên schema trống và schema có dữ liệu cũ.

## 19. Lỗi thiết kế thường gặp khi chuyển ER sang bảng

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Bỏ qua cardinality | FK đặt sai phía hoặc thiếu bảng kết hợp | Ghi rõ 1–1, 1–N, N–N trước khi viết DDL |
| Không xác định optionality | Cột nullable sai hoặc thiếu NOT NULL | Xác định số lượng tối thiểu ở từng đầu quan hệ |
| Lưu danh sách ID trong một cột | Khó join, kiểm tra FK và ngăn trùng | Tạo bảng kết hợp hoặc bảng con |
| Đưa dữ liệu Course vào CourseOffering | Lặp tên môn, tín chỉ và phát sinh update anomaly | Tách thực thể và tham chiếu bằng FK |
| Chọn email/tên làm PK | Khóa có thể đổi, kéo theo cập nhật FK | Dùng khóa ổn định; giữ mã nghiệp vụ bằng UNIQUE |
| Dùng ID tự tăng nhưng quên UNIQUE nghiệp vụ | Có thể có mã trùng dù PK khác nhau | Thêm candidate key constraint |
| Có FK nhưng cho NULL ngoài ý muốn | Hàng con không có hàng cha | NOT NULL nếu quan hệ bắt buộc |
| Dùng CHECK thay FK | Không bảo đảm hàng cha tồn tại | Khai báo FOREIGN KEY |
| Nghĩ CHECK loại mọi NULL | Dữ liệu UNKNOWN vẫn được chấp nhận | Kết hợp NOT NULL |
| Kiểm tra trùng ở ứng dụng | Race condition tạo hàng trùng | UNIQUE tại DBMS |
| Dùng CASCADE tùy tiện | Mất dữ liệu lịch sử | Chọn hành vi xóa theo nghiệp vụ |
| Nghĩ CHECK đếm được hàng khác | Không bảo vệ bất biến đa hàng | Transaction, locking hoặc thiết kế chuyên biệt |
| Tạo quá nhiều index | Tốn storage và làm chậm ghi | Chọn index theo workload |
| Chỉ kiểm tra ERD, không kiểm thử DDL | Constraint có thể không được triển khai đúng | Integration test trên DBMS |

## 20. Checklist hoàn thành bài thiết kế

**Mô hình nghiệp vụ**

- [ ] Đã đọc và chuyển yêu cầu nghiệp vụ thành danh sách thực thể.
- [ ] Mỗi thực thể có thuộc tính và miền giá trị rõ ràng.
- [ ] Đã xác định quan hệ 1–1, 1–N và N–N.
- [ ] Đã ghi cardinality và optionality ở cả hai phía.
- [ ] Quan hệ N–N đã có associative entity/bảng kết hợp.
- [ ] Thuộc tính đa trị không bị nhét vào một cột dạng danh sách.
- [ ] ERD phản ánh đúng các giả định nghiệp vụ.

**Khóa và lược đồ**

- [ ] Mỗi bảng có primary key ổn định.
- [ ] Candidate key nghiệp vụ được bảo vệ bằng UNIQUE.
- [ ] Khóa ghép phản ánh đúng quy tắc nhận diện khi phù hợp.
- [ ] FK được đặt ở phía nhiều của quan hệ 1–N.
- [ ] Quan hệ 1–1 có UNIQUE trên FK hoặc dùng FK làm PK.
- [ ] Cột FK bắt buộc đã có NOT NULL.
- [ ] Các bảng không lặp thuộc tính thuộc về thực thể khác nếu không có lý do lưu snapshot.
- [ ] Phụ thuộc hàm và chuẩn hóa đã được xem xét.

**Constraint và kiểm thử**

- [ ] Có PK, FK, UNIQUE, NOT NULL và CHECK theo yêu cầu.
- [ ] Hành vi ON DELETE/ON UPDATE đã được quyết định.
- [ ] Ngữ nghĩa NULL được hiểu đúng theo DBMS.
- [ ] Bất biến nhiều hàng có transaction/locking hoặc cơ chế phù hợp.
- [ ] Index được chọn theo truy vấn và workload.
- [ ] Đã thử dữ liệu hợp lệ và dữ liệu vi phạm.
- [ ] Đã thử concurrency cho quy tắc có nguy cơ race condition.
- [ ] Đã xác minh constraint trong catalog sau migration.
- [ ] Integration test chạy trên DBMS thực tế hoặc môi trường tương thích.

## 21. Tổng kết

Chuyển ER thành lược đồ bảng là quá trình biến quy tắc nghiệp vụ thành cấu trúc dữ liệu có thể lưu trữ, truy vấn và bảo vệ.

1. **Bắt đầu từ thực thể, thuộc tính và quan hệ.** Không tạo bảng trước khi hiểu cardinality và optionality.
2. **Ánh xạ đúng loại quan hệ.** Quan hệ 1–N đặt FK ở phía N; quan hệ N–N cần bảng kết hợp; quan hệ 1–1 thường cần FK kèm UNIQUE.
3. **Chọn khóa theo định danh ổn định.** PK nhận diện hàng; UNIQUE bảo vệ candidate key và quy tắc không trùng; FK bảo vệ quan hệ.
4. **Dùng NOT NULL và CHECK cho miền giá trị.** Nhớ rằng CHECK trong PostgreSQL có thể chấp nhận UNKNOWN/NULL.
5. **Không phải mọi bất biến đều là một constraint đơn giản.** Quy tắc sức chứa và những điều kiện nhiều hàng cần transaction, locking hoặc thiết kế phù hợp.
6. **Chuẩn hóa để tránh lặp và bất thường dữ liệu.** Chỉ lưu dữ liệu lặp khi có mục đích lịch sử hoặc hiệu năng được kiểm soát.
7. **Kiểm thử schema trên DBMS.** DDL, migration, dữ liệu hợp lệ, dữ liệu sai và thao tác đồng thời đều cần được xác minh.

Khi thiết kế hoàn chỉnh, ERD giải thích mô hình nghiệp vụ, lược đồ quan hệ biểu diễn mô hình đó thành bảng và khóa, còn constraint giúp DBMS bảo vệ các quy tắc dữ liệu trước mọi đường ghi.
