# Mô hình quan hệ: bảng, liên kết và ràng buộc

Một hệ thống quản lý khóa học cần biết **ai là học viên**, **khóa học nào đang mở**, và **học viên nào đăng ký khóa học nào**. Nếu chỉ đặt tất cả thông tin vào một bảng lớn, dữ liệu sẽ dễ bị lặp, khó cập nhật và khó kiểm soát tính hợp lệ. **Mô hình dữ liệu quan hệ** cung cấp cách tổ chức thông tin thành các quan hệ có cấu trúc, liên kết chúng bằng khóa và bảo vệ tính toàn vẹn bằng ràng buộc.

Bài học thuộc chương **Các mô hình dữ liệu** trong **DATABASE_FUNDAMENTALS**. Đây là nền tảng để học thiết kế bảng và khóa, chuẩn hóa, viết SQL, hiểu giao dịch, truy cập đồng thời, chỉ mục, cũng như lựa chọn và vận hành hệ quản trị cơ sở dữ liệu (DBMS).

Sau bài học, bạn có thể:

- Giải thích **quan hệ (relation)**, **bảng (table)**, **hàng (row)**, **cột (column)** và **lược đồ (schema)**.
- Nhận diện khóa chính, khóa ứng viên, khóa ngoại và ba kiểu liên kết phổ biến: **1–1, 1–N, N–N**.
- Thiết kế ràng buộc để bảo vệ dữ liệu trước giá trị sai, bản ghi trùng và liên kết không tồn tại.
- Đọc lược đồ SQL, truy vấn dữ liệu từ nhiều bảng và chỉ ra giới hạn của ràng buộc khai báo.

## 1. Mô hình quan hệ là gì?

Mô hình quan hệ (relational model), do E. F. Codd đề xuất, biểu diễn dữ liệu bằng các **quan hệ**. Về mặt toán học, một quan hệ là một **tập hợp các bộ (tuple)**, mỗi bộ gán giá trị cho những **thuộc tính (attribute)** xác định. Trong cơ sở dữ liệu SQL, khái niệm này thường được hiện thực gần nhất bằng **bảng, hàng và cột**.

| Thuật ngữ mô hình quan hệ | Thuật ngữ thường dùng trong SQL | Ý nghĩa |
| --- | --- | --- |
| Quan hệ (*relation*) | Bảng (*table*) | Tập hợp dữ liệu cùng một cấu trúc thuộc tính. |
| Thuộc tính (*attribute*) | Cột (*column*) | Một đặc trưng được lưu, ví dụ `email` hoặc `course_id`. |
| Bộ (*tuple*) | Hàng/bản ghi (*row/record*) | Một đối tượng hoặc sự kiện cụ thể, ví dụ một học viên. |
| Miền giá trị (*domain*) | Kiểu dữ liệu và ràng buộc | Nhóm giá trị hợp lệ của thuộc tính, ví dụ số nguyên dương. |
| Lược đồ (*schema*) | Định nghĩa bảng, cột, khóa, ràng buộc | Cho biết dữ liệu **phải có cấu trúc như thế nào**. |
| Thể hiện dữ liệu (*instance*) | Các hàng hiện có trong bảng | Cho biết dữ liệu **đang chứa những gì** tại một thời điểm. |

Chẳng hạn bảng `students` có ba thuộc tính `student_id`, `full_name`, `email`:

| student_id | full_name | email |
| ---: | --- | --- |
| 1 | An | an@example.edu |
| 2 | Bình | binh@example.edu |
| 3 | Chi | chi@example.edu |

Bảng trên mô tả **trạng thái dữ liệu minh họa**. Còn quy tắc “`student_id` là số nguyên và duy nhất; `email` bắt buộc có và không trùng” thuộc **lược đồ**.

Có ba điểm cần phân biệt giữa mô hình quan hệ lý thuyết và hệ SQL thực tế:

1. **Quan hệ toán học là tập hợp**, nên không có bộ trùng hệt nhau. Trong SQL, kết quả một câu `SELECT` có thể có hàng trùng; muốn loại trùng có thể dùng `DISTINCT`. Bảng nên có khóa để định danh bản ghi theo ý định thiết kế.
2. **Hàng trong quan hệ không có thứ tự vốn có**. Không được dựa vào thứ tự chèn hoặc thứ tự trên đĩa; muốn kết quả có thứ tự phải dùng `ORDER BY`.
3. **`NULL` của SQL không phải một giá trị bình thường trong mô hình quan hệ thuần túy**. SQL dùng `NULL` để biểu diễn sự thiếu hoặc không xác định giá trị, kèm logic ba trị. Cần thiết kế cẩn thận các cột cho phép `NULL`.

Vì vậy, “quan hệ” ở đây có nghĩa rộng hơn “liên kết giữa các bảng”. **Bản thân mỗi bảng được mô hình hóa như một quan hệ**, còn sự liên hệ giữa các đối tượng thường được thể hiện qua các khóa và các phép kết hợp dữ liệu.

## 2. Tách các thực thể thành bảng như thế nào?

Trong ví dụ nền tảng học trực tuyến, chúng ta cần quản lý ba loại thông tin:

- **Học viên (`students`):** mỗi người có mã, tên và email.
- **Khóa học (`courses`):** mỗi khóa có mã khóa, tên và số chỗ tối đa.
- **Lượt đăng ký (`enrollments`):** cho biết học viên nào đăng ký khóa nào, lúc nào và trạng thái gì.

Không nên nhét danh sách khóa học vào một ô duy nhất của bảng học viên như `"SQL101,DB201"`. Cách đó khiến việc tìm kiếm, kiểm tra khóa học tồn tại và cập nhật trạng thái từng lần đăng ký trở nên khó khăn.

Một biểu diễn tối giản có thể là:

**Bảng `students`**

| student_id | full_name | email |
| ---: | --- | --- |
| 1 | An | an@example.edu |
| 2 | Bình | binh@example.edu |

**Bảng `courses`**

| course_id | code | title |
| ---: | --- | --- |
| 10 | SQL101 | SQL nhập môn |
| 20 | DB201 | Thiết kế cơ sở dữ liệu |

**Bảng `enrollments`**

| student_id | course_id | status |
| ---: | ---: | --- |
| 1 | 10 | active |
| 1 | 20 | active |
| 2 | 10 | cancelled |

Các mã số chỉ dùng để minh họa, không hàm ý DBMS phải sinh dãy ID liên tục.

Từ ba bảng trên, có thể trả lời: An đăng ký hai khóa; khóa `SQL101` có hai lượt đăng ký, trong đó một lượt đã bị hủy. Tên học viên và tên khóa học **không cần bị chép lặp** vào mọi hàng của `enrollments`: khi cần hiển thị, truy vấn sẽ kết hợp các bảng.

## 3. Ba kiểu liên kết phổ biến

**Bội số liên kết (cardinality)** nói về số bản ghi ở hai phía có thể liên hệ với nhau. Ngoài bội số, ta còn cần mô tả **tính bắt buộc (optionality)**: một bản ghi có được phép không có bản ghi liên quan hay không.

### 3.1. Một–nhiều (1–N)

Một học viên có thể đăng ký **nhiều** lượt đăng ký, nhưng mỗi lượt đăng ký thuộc **đúng một** học viên. Một khóa học cũng có thể có nhiều lượt đăng ký, nhưng mỗi lượt đăng ký tham chiếu một khóa học.

Thường đặt **khóa ngoại ở phía nhiều**:

```text
students (1) ────── (0..N) enrollments
courses  (1) ────── (0..N) enrollments
```

Cột `enrollments.student_id` tham chiếu `students.student_id`; cột `enrollments.course_id` tham chiếu `courses.course_id`. Đặt `NOT NULL` vào các khóa ngoại giúp yêu cầu mỗi lượt đăng ký phải thuộc một học viên và một khóa học.

### 3.2. Nhiều–nhiều (N–N)

Một học viên có thể học nhiều khóa; một khóa có thể có nhiều học viên. Đây là quan hệ **N–N giữa học viên và khóa học**.

Trong thiết kế quan hệ thường dùng một **bảng liên kết** (*junction/association table*) `enrollments`:

```text
students  (1) ──── (N) enrollments (N) ──── (1) courses
              mỗi dòng là một cặp học viên–khóa học
```

Bảng liên kết còn lưu được các thuộc tính của **mối quan hệ**, chẳng hạn `enrolled_at` và `status`. Những thuộc tính này không thuộc riêng học viên hay riêng khóa học.

### 3.3. Một–một (1–1)

Giả sử mỗi học viên có **tối đa một** hồ sơ mở rộng `student_profiles`, và mỗi hồ sơ thuộc đúng một học viên. Có thể dùng `student_profiles.student_id` vừa là **khóa chính**, vừa là **khóa ngoại** đến `students`.

Nếu hồ sơ mở rộng là tùy chọn, một học viên có thể chưa có hồ sơ. Vì thế bội số chính xác là: **một học viên có 0 hoặc 1 hồ sơ; một hồ sơ thuộc đúng 1 học viên**.

### 3.4. Sơ đồ liên kết

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : "đăng ký"
    COURSES ||--o{ ENROLLMENTS : "được đăng ký"
    STUDENTS ||--o| STUDENT_PROFILES : "có thể có"

    STUDENTS {
        bigint student_id PK
        varchar email UK
        varchar full_name
    }

    COURSES {
        bigint course_id PK
        varchar code UK
        varchar title
        integer max_seats
    }

    ENROLLMENTS {
        bigint student_id PK,FK
        bigint course_id PK,FK
        timestamptz enrolled_at
        varchar status
    }

    STUDENT_PROFILES {
        bigint student_id PK,FK
        text bio
    }
```

Ký hiệu `||` thể hiện **đúng một** ở phía tương ứng; `o{` nghĩa là **không hoặc nhiều**, `o|` nghĩa là **không hoặc một**. Đây là mô hình nghiệp vụ được chọn cho ví dụ, không phải quy tắc bắt buộc của mọi hệ thống đào tạo.

> **Lưu ý:** Một **phép `JOIN` trong SQL** dùng để lấy dữ liệu kết hợp từ nhiều bảng; còn một **liên kết trong lược đồ** được mô tả bằng khóa và ràng buộc. Ta có thể `JOIN` hai bảng ngay cả khi không khai báo khóa ngoại, nhưng khi đó DBMS sẽ không tự bảo đảm quan hệ tham chiếu hợp lệ chỉ nhờ phép `JOIN`.

## 4. Khóa định danh bản ghi và khóa liên kết

### 4.1. Siêu khóa, khóa ứng viên, khóa chính

- **Siêu khóa (*superkey*):** một tập thuộc tính đủ để phân biệt tất cả bộ trong quan hệ; có thể chứa thuộc tính dư thừa.
- **Khóa ứng viên (*candidate key*):** siêu khóa **tối thiểu**, bỏ bất kỳ thuộc tính nào đi thì không còn bảo đảm duy nhất.
- **Khóa chính (*primary key*, PK):** khóa ứng viên được chọn làm định danh chính cho bảng; trong SQL, các cột PK phải **duy nhất** và **không `NULL`**.
- **Khóa thay thế (*alternate key*):** khóa ứng viên không được chọn làm PK; trong SQL thường được thể hiện bằng `UNIQUE` kèm `NOT NULL` nếu muốn bảo đảm các giá trị đều hiện diện.
- **Khóa tự tạo (*surrogate key*):** định danh được sinh vì mục đích kỹ thuật, ví dụ `student_id`; khác với **khóa tự nhiên (*natural key*)** như mã quốc gia hay mã khóa học theo nghiệp vụ.

Ví dụ ở `students`, ta chọn `student_id` làm PK, còn `email` được khai báo `UNIQUE NOT NULL` để không có hai hồ sơ cùng email theo quy tắc so sánh mà DBMS áp dụng. **Không phải mọi email ngoài đời đều là định danh vĩnh viễn**: một người có thể đổi email, và hai địa chỉ khác nhau có thể về cùng một hộp thư. Lựa chọn khóa phải theo yêu cầu nghiệp vụ.

### 4.2. Khóa ghép (composite key)

Bảng `enrollments` trong ví dụ chọn **PK ghép** `(student_id, course_id)`. Nó có nghĩa:

- Cặp `(1, 10)` và `(1, 20)` cùng tồn tại được.
- Cặp `(1, 10)` không thể xuất hiện hai lần.
- Riêng `student_id` hoặc `course_id` đều không duy nhất.

Lựa chọn này biểu thị quy tắc: **mỗi học viên có tối đa một bản ghi đăng ký cho mỗi khóa học**. Nếu hệ thống cần lưu nhiều lần đăng ký lại cùng khóa sau khi hủy, có thể phải đổi thiết kế, chẳng hạn dùng `enrollment_id` làm PK và quản lý lịch sử/trạng thái bằng quy tắc riêng. Khóa là cách biểu diễn yêu cầu nghiệp vụ, không chỉ là một cột để `JOIN`.

### 4.3. Khóa ngoại (foreign key)

Khóa ngoại (FK) là tập một hoặc nhiều cột ở bảng con tham chiếu đến khóa phù hợp của bảng cha. Trong ví dụ:

```text
enrollments.student_id  → students.student_id
enrollments.course_id   → courses.course_id
student_profiles.student_id → students.student_id
```

FK bảo vệ **toàn vẹn tham chiếu**: không thể tạo lượt đăng ký thuộc về học viên hay khóa học không tồn tại, trong phạm vi ràng buộc được DBMS thực thi và chính sách cho phép. Một FK **không bắt buộc là duy nhất** ở bảng con; vì thế nhiều lượt đăng ký có thể có cùng `student_id`. Để diễn đạt 1–1, dùng thêm `UNIQUE` hoặc sử dụng chính FK làm PK.

## 5. Ràng buộc toàn vẹn gồm những loại nào?

Ràng buộc (*constraint*) là điều kiện được kiểm tra để dữ liệu tuân thủ thiết kế. Những loại thường gặp:

| Nhóm quy tắc | Cơ chế SQL thường dùng | Ví dụ |
| --- | --- | --- |
| **Toàn vẹn miền giá trị** | Kiểu dữ liệu, `NOT NULL`, `CHECK` | `max_seats > 0`; `status` thuộc tập giá trị cho phép. |
| **Toàn vẹn thực thể** | `PRIMARY KEY` | Không có hai khóa học dùng cùng `course_id`. |
| **Duy nhất nghiệp vụ** | `UNIQUE` | Mã khóa học `code` không trùng; email không trùng theo quy tắc đã chọn. |
| **Toàn vẹn tham chiếu** | `FOREIGN KEY ... REFERENCES` | Mỗi lượt đăng ký trỏ tới học viên và khóa học tồn tại. |
| **Quy tắc liên bản ghi/phức tạp** | Thiết kế giao dịch, cập nhật có điều kiện, có thể có trigger hoặc cơ chế khác | Số lượt đăng ký `active` không vượt quá `max_seats`. |

Ba nhóm đầu có thể nhìn vào từng hàng hoặc các khóa, trong khi nhiều quy tắc nghiệp vụ cần xem **tập hợp nhiều hàng**. Ví dụ, `CHECK (max_seats > 0)` chỉ bảo đảm giới hạn số chỗ là số dương; nó **không tự đếm** số lượt đăng ký để chặn vượt số chỗ. Hệ thống cần xây dựng nghiệp vụ ghi dữ liệu an toàn trước truy cập đồng thời.

Một điểm quan trọng về `NULL`: `CHECK (amount >= 0)` **không loại trừ `NULL`** vì biểu thức so sánh có thể cho kết quả *unknown*. Nếu số tiền bắt buộc tồn tại, cần cả `NOT NULL` và `CHECK`.

## 6. Dựng lược đồ bằng SQL: ví dụ thực hành

Đoạn DDL sau dùng **cú pháp PostgreSQL** để minh họa rõ các ý tưởng. Những DBMS như MySQL, SQL Server hoặc SQLite có cú pháp tự sinh khóa và kiểu dữ liệu khác nhau, nên cần điều chỉnh khi áp dụng.

```sql
-- 1. Thực thể học viên
CREATE TABLE students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name  VARCHAR(120) NOT NULL,
    email      VARCHAR(255) NOT NULL UNIQUE
);

-- 2. Thực thể khóa học
CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code      VARCHAR(30) NOT NULL UNIQUE,
    title     VARCHAR(200) NOT NULL,
    max_seats INTEGER NOT NULL CHECK (max_seats > 0)
);

-- 3. Bảng liên kết giữa học viên và khóa học
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id  BIGINT NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status     VARCHAR(12) NOT NULL DEFAULT 'active',

    CONSTRAINT pk_enrollments
        PRIMARY KEY (student_id, course_id),

    CONSTRAINT fk_enrollments_student
        FOREIGN KEY (student_id)
        REFERENCES students (student_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_enrollments_course
        FOREIGN KEY (course_id)
        REFERENCES courses (course_id)
        ON DELETE RESTRICT,

    CONSTRAINT ck_enrollments_status
        CHECK (status IN ('active', 'cancelled'))
);

-- 4. Hồ sơ mở rộng: quan hệ tùy chọn 1-1
CREATE TABLE student_profiles (
    student_id BIGINT PRIMARY KEY
        REFERENCES students (student_id)
        ON DELETE CASCADE,
    bio TEXT
);
```

Giải thích các quyết định trong lược đồ:

1. `PRIMARY KEY` trên `students` và `courses` xác định mỗi học viên và khóa học.
2. `UNIQUE` trên `email`, `code` bổ sung quy tắc không trùng theo nghiệp vụ.
3. PK ghép `(student_id, course_id)` của `enrollments` ngăn một học viên có hai hàng đăng ký cùng khóa.
4. Hai FK ngăn bản ghi đăng ký “mồ côi” trỏ tới học viên hoặc khóa không tồn tại.
5. `CHECK` giới hạn trạng thái và số chỗ; `NOT NULL` bảo đảm trường bắt buộc có giá trị.
6. `student_profiles.student_id` vừa là PK vừa là FK, vì thế mỗi học viên có **tối đa một** hồ sơ mở rộng.
7. `ON DELETE RESTRICT` ở `enrollments` chặn xóa học viên hoặc khóa học khi vẫn có lượt đăng ký tham chiếu. `ON DELETE CASCADE` ở `student_profiles` cho phép hồ sơ phụ bị xóa theo học viên, nếu việc xóa học viên được phép.

Lệnh `GENERATED ALWAYS AS IDENTITY` tạo ID tự động trong PostgreSQL; không nên mặc định các hệ khác có cùng cú pháp. Một định danh tự sinh cũng **không bảo đảm số tăng liên tiếp không có khoảng trống**.

### Tại sao chính sách khi xóa phải chọn có chủ đích?

Các hành vi phổ biến khi xóa một hàng được tham chiếu:

| Chính sách | Ý nghĩa | Ví dụ phù hợp |
| --- | --- | --- |
| `RESTRICT` hoặc `NO ACTION` | Chặn hoặc kiểm tra việc xóa gây vi phạm tham chiếu; thời điểm kiểm tra có thể khác theo DBMS và loại ràng buộc. | Không cho xóa khóa học nếu đã có dữ liệu đăng ký lịch sử. |
| `CASCADE` | Xóa các hàng phụ liên quan. | Xóa hồ sơ mở rộng khi xóa học viên, nếu chính sách dữ liệu cho phép. |
| `SET NULL` | Đặt FK ở hàng con thành `NULL`. | Chỉ phù hợp khi liên kết **được phép vắng mặt** và cột FK nhận `NULL`. |
| `SET DEFAULT` | Đặt FK thành giá trị mặc định. | Chỉ phù hợp nếu DBMS hỗ trợ và giá trị mặc định vẫn thỏa tham chiếu. |

Không nên mặc định `CASCADE` là tiện lợi nhất. Với đơn hàng, phiếu mượn hay giao dịch tài chính, việc xóa dây chuyền có thể làm mất lịch sử cần giữ lại. Một số hệ ưu tiên **vô hiệu hóa, ẩn hoặc lưu trữ** thay cho xóa vật lý.

## 7. Các thao tác dữ liệu cho thấy ràng buộc hoạt động ra sao

### 7.1. Thêm dữ liệu hợp lệ

Đầu tiên tạo học viên và khóa học:

```sql
INSERT INTO students (full_name, email)
VALUES ('An', 'an@example.edu'),
       ('Bình', 'binh@example.edu');

INSERT INTO courses (code, title, max_seats)
VALUES ('SQL101', 'SQL nhập môn', 30),
       ('DB201', 'Thiết kế cơ sở dữ liệu', 20);
```

Sau đó, có thể lấy ID của các bản ghi qua khóa nghiệp vụ đã biết để tạo lượt đăng ký:

```sql
INSERT INTO enrollments (student_id, course_id)
SELECT s.student_id, c.course_id
FROM students AS s
CROSS JOIN courses AS c
WHERE s.email = 'an@example.edu'
  AND c.code = 'SQL101';
```

Ở đây `email` và `code` được khai báo `UNIQUE NOT NULL` nên câu truy vấn trên chọn tối đa một cặp. Nếu không tìm thấy học viên hoặc khóa học, lệnh `INSERT ... SELECT` sẽ không chèn hàng nào; ứng dụng phải kiểm tra số hàng được thêm để phân biệt “không tìm thấy” với “thành công”.

### 7.2. Ba lỗi mà DBMS cần chặn

**Trùng khóa chính:** nếu đã có lượt `(student_id = 1, course_id = 10)`, việc chèn tiếp đúng cặp ấy sẽ bị từ chối. Các ID bên dưới chỉ là dữ liệu minh họa, giả sử chúng đang tồn tại:

```sql
-- Giả sử đã tồn tại cặp (1, 10)
INSERT INTO enrollments (student_id, course_id)
VALUES (1, 10);
-- Lỗi vi phạm PRIMARY KEY khi cặp đã tồn tại.
```

**Sai khóa ngoại:** nếu không có học viên ID `999999` thì thao tác sau vi phạm FK:

```sql
INSERT INTO enrollments (student_id, course_id)
VALUES (999999, 10);
-- Lỗi vi phạm FOREIGN KEY nếu học viên 999999 không tồn tại.
```

**Sai miền giá trị:**

```sql
INSERT INTO courses (code, title, max_seats)
VALUES ('BAD001', 'Khóa thử nghiệm', -5);
-- Lỗi CHECK (max_seats > 0).
```

Các đoạn này nhằm **giải thích hành vi dự kiến**, không phải chạy liên tục trên môi trường sản xuất. Tên và mã lỗi cụ thể do DBMS quyết định. Ứng dụng nên bắt lỗi ràng buộc theo mã lỗi của driver/DBMS để trả thông báo có nghĩa, chẳng hạn “Bạn đã đăng ký khóa này”.

## 8. Truy vấn liên kết: đọc dữ liệu từ nhiều bảng

Một khóa ngoại không tự động đưa tên học viên vào `enrollments`. Khi cần kết quả tổng hợp, sử dụng **`JOIN`**.

### 8.1. `INNER JOIN`: chỉ lấy bản ghi có dữ liệu khớp

```sql
SELECT s.full_name,
       c.code,
       c.title,
       e.enrolled_at
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN courses AS c
    ON c.course_id = e.course_id
WHERE e.status = 'active'
ORDER BY s.full_name, c.code;
```

Bảng liên kết chứa **khóa**, và SQL dùng khóa đó để lấy **tên** từ các bảng tương ứng. `INNER JOIN` chỉ giữ tổ hợp có điều kiện khớp. Với các FK đang được thực thi và không `NULL`, lượt đăng ký hợp lệ sẽ tham chiếu học viên và khóa học hiện hữu.

### 8.2. `LEFT JOIN`: vẫn liệt kê học viên chưa đăng ký

Nếu cần số khóa đang theo học của **tất cả** học viên, kể cả người có 0 khóa:

```sql
SELECT s.student_id,
       s.full_name,
       COUNT(e.course_id) AS active_courses
FROM students AS s
LEFT JOIN enrollments AS e
    ON e.student_id = s.student_id
   AND e.status = 'active'
GROUP BY s.student_id, s.full_name
ORDER BY s.student_id;
```

Điều kiện `e.status = 'active'` được đặt **trong `ON`**, không phải `WHERE`, để giữ cả học viên không có lượt đăng ký `active`. `COUNT(e.course_id)` trả 0 khi không có hàng khớp vì nó không đếm `NULL` được tạo bởi `LEFT JOIN`.

> **Ghi nhớ:** PK/FK mô tả quy tắc dữ liệu; `JOIN` là phép truy vấn tạo kết quả. Khóa ngoại giúp DBMS bảo vệ tham chiếu, nhưng bản thân việc khai báo FK không khiến mọi truy vấn tự ghép các bảng.

## 9. `NULL`, tính duy nhất và những giới hạn dễ bỏ sót

### `NULL` có nghĩa gì?

`NULL` biểu thị dữ liệu không có hoặc chưa xác định theo cách xử lý của SQL; nó **không đồng nghĩa** với chuỗi rỗng, số 0 hay `false`. Khi so sánh thông thường:

```sql
-- Đúng: tìm hồ sơ chưa có bio
SELECT student_id
FROM student_profiles
WHERE bio IS NULL;

-- Không đúng mục tiêu: biểu thức = NULL không trả TRUE
SELECT student_id
FROM student_profiles
WHERE bio = NULL;
```

Trong ví dụ học viên–khóa học, FK `student_id` và `course_id` là `NOT NULL` vì mỗi lượt đăng ký bắt buộc thuộc về một đối tượng ở mỗi phía. Nhưng `student_profiles.bio` có thể `NULL` vì nội dung giới thiệu là tùy chọn.

### `UNIQUE` và chữ hoa/chữ thường

`UNIQUE(email)` không đồng nghĩa “mọi biến thể email về cùng hộp thư đều trùng”. Kết quả phụ thuộc **quy tắc so sánh/collation, kiểu dữ liệu và DBMS**. Với yêu cầu không phân biệt hoa thường, cần thiết kế quy tắc chuẩn hóa email và ràng buộc tương ứng; không nên chỉ kiểm tra trong code ứng dụng.

Khả năng cho phép nhiều giá trị `NULL` trong một ràng buộc `UNIQUE` cũng **khác nhau giữa các DBMS và cấu hình**. Nếu trường là bắt buộc, dùng `NOT NULL` để tránh phụ thuộc vào cách xử lý trường vắng mặt.

### Khóa ngoại có thể không đồng nghĩa “mọi liên kết hợp lệ về nghiệp vụ”

Giả sử học viên có trạng thái `suspended`. FK chỉ chứng minh học viên **tồn tại**, không chứng minh học viên **được phép đăng ký mới**. Quy tắc như “học viên bị đình chỉ không được đăng ký” cần được mô hình hóa và thực thi bằng logic phù hợp, có thể kết hợp giao dịch để tránh dữ liệu thay đổi trong lúc kiểm tra.

## 10. Quan hệ và chuẩn hóa dữ liệu

Tổ chức dữ liệu thành các quan hệ riêng biệt giúp giảm các **bất thường khi cập nhật** (*update anomalies*). Xét bảng thiết kế chưa tốt:

| student_id | student_name | course_id | course_title | status |
| ---: | --- | ---: | --- | --- |
| 1 | An | 10 | SQL nhập môn | active |
| 1 | An | 20 | Thiết kế cơ sở dữ liệu | active |
| 2 | Bình | 10 | SQL nhập môn | cancelled |

Ở bảng này, `student_name` phụ thuộc vào `student_id`, `course_title` phụ thuộc vào `course_id`, còn `status` phụ thuộc vào **cặp** `(student_id, course_id)`. Sự trộn lẫn gây ra ba vấn đề:

- **Bất thường cập nhật:** đổi tên khóa `SQL101` phải sửa ở mọi dòng đăng ký khóa đó.
- **Bất thường chèn:** muốn tạo khóa học chưa có học viên có thể bị buộc phải tạo một dòng đăng ký giả hoặc để trống các cột không phù hợp.
- **Bất thường xóa:** xóa lượt đăng ký cuối của một khóa có thể vô tình xóa cả thông tin về khóa học.

Tách thành `students`, `courses` và `enrollments` giúp mỗi sự thật có vị trí lưu trữ rõ ràng. Đây là trực giác nền tảng của **chuẩn hóa (normalization)**: tổ chức các thuộc tính theo quan hệ phụ thuộc để hạn chế lặp và bất nhất.

Ở mức khái quát, bạn sẽ gặp:

- **1NF:** biểu diễn giá trị thuộc tính theo cấu trúc quan hệ nhất quán; tránh lưu danh sách tùy ý trong một ô chỉ để “tiết kiệm bảng”.
- **2NF:** với khóa ghép, thuộc tính không khóa không nên phụ thuộc chỉ vào **một phần** khóa ứng viên.
- **3NF:** hạn chế thuộc tính không khóa phụ thuộc bắc cầu vào khóa qua một thuộc tính khác, theo định nghĩa hình thức của dạng chuẩn.

Chuẩn hóa không có nghĩa **mọi bản sao dữ liệu đều sai**. Ví dụ, đơn hàng thường cần lưu địa chỉ giao hàng tại thời điểm mua để bảo tồn lịch sử, kể cả khi khách đổi địa chỉ sau đó. Đó là quyết định nghiệp vụ có chủ đích; cần phân biệt với sao chép vô tình gây bất nhất.

## 11. Ràng buộc và giao dịch bổ sung cho nhau

Các ràng buộc `PRIMARY KEY`, `FOREIGN KEY` và `CHECK` giúp DBMS từ chối nhiều thao tác sai **ngay cả khi ứng dụng quên kiểm tra**. Nhưng một số yêu cầu cần nhiều bước hoặc nhiều hàng, ví dụ:

> “Khóa `SQL101` chỉ có 30 chỗ. Nếu có hai học viên đăng ký đồng thời khi chỉ còn một chỗ, tối đa một người được nhận.”

Lược đồ có `max_seats = 30` và `CHECK (max_seats > 0)` **chưa tự bảo đảm** số lượt đăng ký không vượt 30. Nếu mỗi yêu cầu đều đọc “đang có 29 người” rồi cùng chèn, cả hai có thể cùng nghĩ rằng còn chỗ.

Để thực thi an toàn, cần chọn một chiến lược giao dịch phù hợp với DBMS, chẳng hạn:

1. Bắt đầu giao dịch.
2. Đồng bộ quyền quyết định cho cùng khóa học (khóa hàng/cập nhật có điều kiện hoặc cơ chế tương đương).
3. Kiểm tra số chỗ còn lại theo trạng thái mới nhất được bảo đảm bởi chiến lược đó.
4. Chèn hoặc cập nhật bản ghi đăng ký.
5. `COMMIT` khi thành công; `ROLLBACK` nếu không thỏa điều kiện; xử lý tranh chấp/retry khi cần.

Một cách thiết kế khác là lưu **bộ đếm chỗ còn lại** và cập nhật có điều kiện, đồng thời giữ bộ đếm nhất quán với các lượt đăng ký trong cùng giao dịch. Giải pháp chính xác phụ thuộc yêu cầu, mức cô lập và hệ quản trị.

Với các thao tác đơn giản, ứng dụng có thể kiểm tra sớm để thông báo thân thiện, nhưng **ràng buộc DBMS vẫn là lớp bảo vệ dữ liệu** khi có nhiều luồng ghi. Với quy tắc vượt qua nhiều hàng hoặc nhiều bảng, cần phối hợp ràng buộc, giao dịch và logic nghiệp vụ.

## 12. Quy trình thiết kế bảng và liên kết cho một tính năng mới

Khi nhận yêu cầu “người dùng có thể đăng ký lớp học”, bạn có thể triển khai tư duy mô hình hóa theo thứ tự:

1. **Xác định thực thể và sự kiện:** học viên, khóa học, lượt đăng ký. Hỏi lượt đăng ký là sự kiện lịch sử hay chỉ là trạng thái hiện tại.
2. **Xác định thuộc tính:** tên học viên, email, mã khóa, số chỗ, thời điểm và trạng thái đăng ký.
3. **Chọn khóa ứng viên và PK:** `student_id`, `course_id`; có thể chọn cặp `(student_id, course_id)` cho lượt đăng ký nếu mỗi cặp chỉ có một bản ghi.
4. **Xác định bội số và tính bắt buộc:** một học viên có thể chưa đăng ký khóa nào; mỗi lượt đăng ký phải thuộc học viên và khóa hiện hữu.
5. **Đặt FK và quy tắc xóa:** không để bản ghi mồ côi; quyết định giữ lịch sử hay xóa dây chuyền.
6. **Đặt ràng buộc miền và duy nhất:** `NOT NULL`, `UNIQUE`, `CHECK` với các bất biến có thể khai báo.
7. **Kiểm tra phụ thuộc dữ liệu:** không lưu tên khóa ở mọi lượt đăng ký nếu tên đó thuộc bản thân khóa học.
8. **Xác định quy tắc nhiều hàng và đồng thời:** giới hạn chỗ, điều kiện đăng ký lại, cách tính số người đang học.
9. **Thiết kế truy vấn dự kiến:** cần tìm học viên theo email, đăng ký theo khóa, thống kê số người học; xem xét chỉ mục dựa trên truy vấn và dữ liệu thực tế.
10. **Thử dữ liệu biên:** trùng email, trùng lượt đăng ký, FK không tồn tại, hủy khóa, thiếu giá trị, hai yêu cầu đồng thời.

Ví dụ: PK ghép `(student_id, course_id)` thường tạo chỉ mục hỗ trợ tốt cho truy vấn lọc theo `student_id`, nhưng chưa chắc tối ưu cho truy vấn chỉ lọc theo `course_id`; tùy DBMS và khối lượng truy vấn, có thể cần thêm chỉ mục trên `enrollments(course_id)`. **Ràng buộc** nhằm bảo vệ tính đúng; **chỉ mục** chủ yếu giúp truy cập hiệu quả. Một số ràng buộc được DBMS triển khai bằng chỉ mục, nhưng hai khái niệm không đồng nhất.

## 13. Tự luyện tập

**Bài 1.** Một cửa hàng có nhiều đơn hàng; mỗi đơn hàng thuộc một khách hàng. Đây là liên kết nào? Khóa ngoại nên đặt ở đâu?

**Gợi ý:** Liên kết **1–N** từ `customers` sang `orders`. Đặt `orders.customer_id` tham chiếu `customers.customer_id`, kèm `NOT NULL` nếu mọi đơn đều phải có khách hàng.

**Bài 2.** Một cuốn sách có thể do nhiều tác giả viết, một tác giả viết nhiều cuốn sách. Có thể đặt `author_ids = '1,2,3'` trong một cột không?

**Gợi ý:** Nên thiết kế bảng liên kết `book_authors(book_id, author_id)`. Khai báo cả hai cột là FK, có thể dùng PK ghép để tránh ghi trùng một cặp sách–tác giả. Chuỗi ID ghép lại làm khó việc kiểm tra tham chiếu và tìm kiếm.

**Bài 3.** Bảng `enrollments` có PK ghép `(student_id, course_id)` và FK từ `student_id` tới `students`. Có thể có hai hàng cùng `student_id = 1` không?

**Gợi ý:** **Có**, miễn là `course_id` khác nhau. FK không làm `student_id` duy nhất ở bảng con; PK ghép chỉ cấm **trùng cả cặp**.

**Bài 4.** Một khóa học có `max_seats = 30` và đã có 30 học viên đăng ký. `CHECK (max_seats > 0)` có tự chặn học viên thứ 31 không?

**Gợi ý:** **Không**. `CHECK` chỉ xác nhận giá trị số chỗ dương. Để bảo vệ giới hạn đăng ký, phải tính đến dữ liệu nhiều hàng và các yêu cầu ghi đồng thời.

**Bài 5.** Vì sao `LEFT JOIN` có thể cần đặt điều kiện trạng thái vào `ON`?

**Gợi ý:** Nếu mục tiêu là liệt kê cả học viên có 0 khóa `active`, đặt `e.status = 'active'` trong `WHERE` có thể loại họ khỏi kết quả. Điều kiện ở `ON` giúp giữ các hàng phía `students` ngay cả khi không có bản ghi đăng ký phù hợp.

---

Điểm cốt lõi của mô hình quan hệ là: **bảng tổ chức những sự thật cùng loại; khóa định danh bản ghi; khóa ngoại biểu diễn và bảo vệ tham chiếu; ràng buộc xác định trạng thái dữ liệu hợp lệ**. Khi kết hợp đúng các yếu tố này với thiết kế nghiệp vụ và giao dịch, cơ sở dữ liệu trở nên dễ hiểu, dễ truy vấn và đáng tin cậy hơn.
