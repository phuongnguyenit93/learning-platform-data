# Khóa đơn và khóa ghép: cách nhận diện duy nhất một hàng

Trong một bảng cơ sở dữ liệu, làm sao phân biệt chính xác hai hàng? Vì sao cột `student_id` định danh được sinh viên nhưng không đủ để định danh **một lần đăng ký môn học**? Và khi hai cột kết hợp mới tạo ra giá trị duy nhất, hệ quản trị cơ sở dữ liệu phải kiểm tra điều gì?

Bài học thuộc chương **Khóa và định danh** của module **DATABASE_FUNDAMENTALS**, giúp người học nắm được cách dùng **khóa đơn** (*single-column key*) và **khóa ghép** (*composite key*) để nhận diện một hàng trong mô hình quan hệ; hiểu ràng buộc SQL tương ứng, mối liên hệ với khóa ngoại, chuẩn hóa, chỉ mục và thiết kế dữ liệu an toàn.

> **Trọng tâm:** Tính duy nhất luôn được xác định **trong phạm vi một bảng và theo quy tắc nghiệp vụ**. Khóa đơn định danh bằng **một cột**; khóa ghép định danh bằng **tổ hợp từ hai cột trở lên**. Với khóa ghép, các cột thành phần không bắt buộc phải duy nhất khi xét riêng lẻ.

## 1. Vì sao mỗi hàng cần một định danh đáng tin cậy?

Xét bảng lưu thông tin sinh viên:

| student_id | full_name | email |
|---:|---|---|
| 101 | An | an@example.edu |
| 102 | Bình | binh@example.edu |
| 103 | An | an2@example.edu |

Nếu dùng `full_name` để tìm một hàng, tên “An” không đủ xác định sinh viên nào. Nếu dùng `student_id` và mỗi mã được bảo đảm khác nhau, ta có thể xác định chính xác hàng cần đọc, sửa hoặc liên kết tới bảng khác.

**Khóa (key)** là tập thuộc tính/cột dùng để nhận diện hàng theo các quy tắc xác định. Trong SQL, khóa và các ràng buộc liên quan cho phép hệ quản trị dữ liệu (**RDBMS**) thực thi tính duy nhất và toàn vẹn ngay tại cơ sở dữ liệu, kể cả khi nhiều ứng dụng cùng ghi.

Cần phân biệt ba ý:

1. **Có vẻ duy nhất trong dữ liệu mẫu** chưa đủ kết luận là khóa: dữ liệu hôm nay không trùng không có nghĩa ngày mai không trùng.
2. **Quy tắc nghiệp vụ** xác định thuộc tính nào cần phân biệt; ví dụ mã sinh viên là duy nhất trong một trường, nhưng có thể trùng giữa hai trường khác nhau.
3. **Ràng buộc của RDBMS** như `PRIMARY KEY` và `UNIQUE` giúp bảo vệ quy tắc đó khi dữ liệu thay đổi.

**“Khóa đơn”** trong bài này nghĩa là *khóa gồm một cột*, không phải “khóa của đơn hàng” trong nghiệp vụ bán hàng.

## 2. Khóa đơn: một cột là đủ

**Khóa đơn (single-column key)** dùng đúng **một thuộc tính** để định danh mỗi hàng. Ví dụ `student_id`:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name  VARCHAR(100) NOT NULL,
    email      VARCHAR(255)
);
```

Ở đây, `student_id` là **khóa chính đơn**:

- Hai hàng không thể có cùng một `student_id`.
- Không hàng nào được có `student_id IS NULL`.
- Hàng có thể được tìm hoặc tham chiếu bằng một giá trị duy nhất, chẳng hạn `101`.

`PRIMARY KEY` biểu đạt ràng buộc **duy nhất và không NULL**. Một bảng SQL chỉ có **một ràng buộc PRIMARY KEY**, nhưng có thể có nhiều ràng buộc `UNIQUE` khác để bảo vệ các mã định danh khác.

Khóa đơn không bắt buộc là số nguyên tăng dần. Một mã ISO, mã tài khoản, số định danh, UUID hoặc mã nghiệp vụ có thể là khóa đơn nếu đáp ứng yêu cầu duy nhất, ổn định và kiểm soát được. Một cột tự sinh cũng **chưa trở thành khóa** nếu thiếu ràng buộc cần thiết.

### Khi khóa đơn có ý nghĩa nghiệp vụ

Ví dụ hệ quản lý sách có cột `isbn13`. Nếu quy tắc là **mỗi hàng đại diện một ấn bản sách được định danh bởi ISBN-13**, `isbn13` có thể là khóa đơn. Nhưng nếu mỗi hàng đại diện **một bản sao vật lý** của sách trong thư viện, nhiều bản sao có cùng ISBN; cần mã bản sao riêng hoặc tổ hợp cột phù hợp. Việc “cột nào là khóa” phụ thuộc **thực thể mà một hàng đại diện**, không chỉ tên cột.

## 3. Khóa ghép: tổ hợp cột mới là duy nhất

Giả sử bảng `enrollments` ghi sinh viên đăng ký môn học:

| student_id | course_id | enrolled_at |
|---:|---|---|
| 101 | DB101 | 2026-09-01 |
| 101 | SQL201 | 2026-09-02 |
| 102 | DB101 | 2026-09-01 |

Quan sát:

- `student_id` **không duy nhất**: sinh viên 101 có thể học nhiều môn.
- `course_id` **không duy nhất**: môn DB101 có thể có nhiều sinh viên.
- Tổ hợp **(student_id, course_id)** có thể duy nhất **nếu quy tắc là mỗi sinh viên chỉ có một bản ghi đăng ký cho mỗi môn**.

**Khóa ghép (composite key)** là khóa gồm **hai hoặc nhiều cột** được xét **cùng nhau**. Trong ví dụ, khóa chính ghép là `PRIMARY KEY (student_id, course_id)`.

```sql
CREATE TABLE enrollments (
    student_id  BIGINT NOT NULL,
    course_id   VARCHAR(20) NOT NULL,
    enrolled_at DATE NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
```

RDBMS bảo đảm mỗi **cặp** `(student_id, course_id)` không trùng nhau. Nó **không** yêu cầu tất cả `student_id` phải khác nhau, cũng không yêu cầu tất cả `course_id` phải khác nhau.

Hai cặp `(101, 'DB101')` và `(101, 'SQL201')` **khác nhau** dù thành phần đầu giống nhau. Ngược lại, thêm lại `(101, 'DB101')` sẽ vi phạm khóa chính dù `enrolled_at` có giá trị khác.

### Minh họa cấu trúc một quan hệ nhiều–nhiều

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : "đăng ký"
    COURSES ||--o{ ENROLLMENTS : "được đăng ký"
    STUDENTS {
        bigint student_id PK
        varchar full_name
    }
    COURSES {
        varchar course_id PK
        varchar title
    }
    ENROLLMENTS {
        bigint student_id PK,FK
        varchar course_id PK,FK
        date enrolled_at
    }
```

`ENROLLMENTS` là bảng liên kết giữa hai bảng. Mỗi cột trong khóa ghép đồng thời có thể là khóa ngoại tới bảng khác, nhưng **vai trò định danh** (khóa chính) và **vai trò tham chiếu** (khóa ngoại) là hai tính chất khác nhau.

### Bảng so sánh nhanh

| Tiêu chí | Khóa đơn | Khóa ghép |
|---|---|---|
| Số cột tham gia | 1 | 2 trở lên |
| Điều kiện duy nhất | Giá trị một cột không trùng | **Tổ hợp** giá trị các cột không trùng |
| Ví dụ | `students(student_id)` | `enrollments(student_id, course_id)` |
| Khả năng thành phần riêng lẻ trùng | Không áp dụng | **Được phép**, nếu toàn bộ tổ hợp khác nhau |
| Cú pháp khóa chính | `PRIMARY KEY (student_id)` | `PRIMARY KEY (student_id, course_id)` |
| Tham chiếu từ bảng con | FK thường gồm một cột | FK phải khớp tổ hợp cột của khóa được tham chiếu |
| Khi nào hợp lý | Một mã ổn định đã đủ phân biệt hàng | Định danh phụ thuộc đồng thời nhiều thuộc tính |

## 4. Thực hành SQL: tạo khóa đơn, khóa ghép và kiểm tra trùng

Các lệnh dưới đây dùng cú pháp SQL phổ biến, phù hợp để chạy trong **PostgreSQL** trên một cơ sở dữ liệu thực hành trống. Các hệ quản trị có thể khác nhau về thông báo lỗi và một số cú pháp.

### Bước 1: Tạo ba bảng có ràng buộc đầy đủ

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name  VARCHAR(100) NOT NULL
);

CREATE TABLE courses (
    course_id VARCHAR(20) PRIMARY KEY,
    title     VARCHAR(150) NOT NULL
);

CREATE TABLE enrollments (
    student_id  BIGINT NOT NULL,
    course_id   VARCHAR(20) NOT NULL,
    enrolled_at DATE NOT NULL,
    grade       VARCHAR(2),
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (course_id) REFERENCES courses(course_id)
);
```

Giải thích:

- `students.student_id` và `courses.course_id` là **khóa chính đơn**.
- `enrollments(student_id, course_id)` là **khóa chính ghép**.
- Hai khóa ngoại riêng biệt ở `enrollments` bảo đảm sinh viên và môn học tham chiếu đã tồn tại.
- Vì đây là `PRIMARY KEY`, cả `student_id` và `course_id` đều không được `NULL`; viết `NOT NULL` một lần nữa làm ý định rõ hơn nhưng không thay đổi tính chất đó.

### Bước 2: Chèn dữ liệu hợp lệ

```sql
INSERT INTO students (student_id, full_name)
VALUES (101, 'An'), (102, 'Bình');

INSERT INTO courses (course_id, title)
VALUES ('DB101', 'Cơ sở dữ liệu'), ('SQL201', 'SQL cơ bản');

INSERT INTO enrollments (student_id, course_id, enrolled_at)
VALUES
    (101, 'DB101', DATE '2026-09-01'),
    (101, 'SQL201', DATE '2026-09-02'),
    (102, 'DB101', DATE '2026-09-01');
```

Tất cả hàng trên hợp lệ: `student_id = 101` được lặp, `course_id = 'DB101'` cũng được lặp, nhưng **không có cặp khóa chính nào bị trùng**.

### Bước 3: Truy vấn theo hai thành phần khóa

```sql
SELECT student_id, course_id, enrolled_at
FROM enrollments
WHERE student_id = 101
  AND course_id = 'DB101';
```

Kết quả là **đúng một hàng**, tương ứng cặp `(101, 'DB101')`. Truy vấn theo riêng `student_id = 101` có thể trả **nhiều hàng** vì cột này không duy nhất trong bảng đăng ký.

### Bước 4: Quan sát lỗi trùng khóa

Chạy riêng lệnh sau **sau ba bước trên**:

```sql
-- Cặp (101, 'DB101') đã tồn tại nên lệnh bị từ chối.
INSERT INTO enrollments (student_id, course_id, enrolled_at)
VALUES (101, 'DB101', DATE '2026-09-20');
```

RDBMS từ chối do vi phạm `PRIMARY KEY`. Dù ngày đăng ký khác, **khóa chỉ gồm hai cột `student_id` và `course_id`**. Các cột ngoài khóa không làm cặp khóa này trở nên mới.

### Bước 5: Truy vấn kết hợp với hai bảng gốc

```sql
SELECT
    s.student_id,
    s.full_name,
    c.course_id,
    c.title,
    e.enrolled_at
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN courses AS c
    ON c.course_id = e.course_id
ORDER BY s.student_id, c.course_id;
```

Khóa chính dùng để nhận diện một hàng; khóa ngoại dùng để bảo vệ liên kết; `JOIN` dùng để **đọc thông tin kết hợp** từ các bảng. Chúng có chức năng liên quan nhưng không đồng nghĩa.

## 5. Khóa ghép phải khớp đúng quy tắc nghiệp vụ

Không phải cứ thấy hai cột có vẻ tạo ra cặp duy nhất là nên chọn chúng làm khóa. Trước hết phải hỏi **mỗi hàng đại diện điều gì**.

### Trường hợp A: Mỗi sinh viên chỉ đăng ký một lần cho mỗi môn

Quy tắc **một sinh viên – một môn – tối đa một hàng** phù hợp với khóa:

```sql
PRIMARY KEY (student_id, course_id)
```

### Trường hợp B: Sinh viên có thể học lại môn trong các học kỳ

Ví dụ sinh viên 101 học DB101 ở kỳ `2026-FALL`, rồi học lại ở `2027-SPRING`. Hai hàng này **khác nhau theo nghiệp vụ**. Khi đó khóa `(student_id, course_id)` ở ví dụ A sẽ chặn một lần đăng ký hợp lệ.

Nếu một sinh viên chỉ có tối đa một lượt học của một môn trong mỗi kỳ, khóa phù hợp có thể là:

```sql
-- Ví dụ bảng khác, độc lập với enrollments ở phần 4.
CREATE TABLE term_enrollments (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id  VARCHAR(20) NOT NULL REFERENCES courses(course_id),
    term_code  VARCHAR(20) NOT NULL,
    enrolled_at DATE NOT NULL,
    PRIMARY KEY (student_id, course_id, term_code)
);
```

Đây là **khóa ghép ba cột**. Nếu trường cho phép đăng ký lại nhiều lần trong **cùng một kỳ**, cả ba cột vẫn chưa đủ; cần thêm mã lượt đăng ký hoặc thay đổi cách định danh.

### Trường hợp C: Một đơn hàng có nhiều dòng sản phẩm

Bảng `order_items` có thể dùng khóa ghép `(order_id, line_no)`: số dòng chỉ cần duy nhất **trong cùng một đơn hàng**. Nếu chọn `(order_id, product_id)` thay thế, hệ thống sẽ không thể thêm **hai dòng khác nhau của cùng một sản phẩm** vào một đơn. Việc đó đúng hay sai tùy luật nghiệp vụ.

**Nguyên tắc:** Xác định các tình huống phải được xem là **hai hàng khác nhau** trước, sau đó chọn khóa đủ phân biệt các tình huống ấy. Không suy tính duy nhất dựa trên vài bản ghi mẫu.

## 6. Khóa ứng viên, khóa chính, siêu khóa và UNIQUE

Để chọn khóa đơn hay khóa ghép, cần hiểu các khái niệm nền:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Siêu khóa (superkey)** | Tập thuộc tính đủ nhận diện một hàng, có thể chứa thuộc tính dư | `(student_id, course_id, enrolled_at)` trong bảng đăng ký ở phần 4 |
| **Khóa ứng viên (candidate key)** | Siêu khóa **tối thiểu**: bỏ bất kỳ thuộc tính nào sẽ mất bảo đảm duy nhất | `(student_id, course_id)` theo quy tắc một lần đăng ký/môn |
| **Khóa chính (primary key)** | Một khóa ứng viên được chọn làm định danh chính và áp ràng buộc `PRIMARY KEY` | `(student_id, course_id)` |
| **Khóa thay thế (alternate key)** | Khóa ứng viên không được chọn làm khóa chính | `email` trong bảng người dùng, **nếu** email được bảo đảm duy nhất theo nghiệp vụ |
| **Khóa ngoại (foreign key)** | Cột hoặc nhóm cột tham chiếu đến khóa được phép tham chiếu ở bảng khác hoặc cùng bảng | `enrollments.student_id` → `students.student_id` |
| **Ràng buộc UNIQUE** | Yêu cầu một cột hoặc tổ hợp cột không trùng theo quy tắc `NULL` của RDBMS | `UNIQUE (tenant_id, username)` |

### Thế nào là “tối thiểu”?

Trong bảng đăng ký, nếu `(student_id, course_id)` đã là duy nhất, thêm `enrolled_at` sẽ tạo tập cột `(student_id, course_id, enrolled_at)` cũng duy nhất. Nhưng tập lớn hơn **không phải khóa ứng viên tối thiểu**, vì bỏ `enrolled_at` vẫn phân biệt được hàng.

Tối thiểu không có nghĩa là “ít byte nhất” hay “có số cột nhỏ nhất trong toàn hệ”. Nó nghĩa là **không có tập con thực sự nào của chính tập cột ấy vẫn đủ định danh hàng**.

### PRIMARY KEY và UNIQUE khác gì?

`PRIMARY KEY` vừa kiểm tra duy nhất, vừa yêu cầu tất cả thành phần **không NULL**. `UNIQUE` kiểm tra không trùng theo quy tắc của hệ quản trị; khi có cột cho phép `NULL`, các hệ có thể xử lý tổ hợp chứa `NULL` khác nhau. Chẳng hạn, PostgreSQL mặc định cho phép nhiều giá trị `NULL` dưới ràng buộc `UNIQUE`, kể cả khi chỉ một cột khác nhau là `NULL` trong tổ hợp. Vì vậy, **đừng dùng một tổ hợp `UNIQUE` có thành phần nullable như thể nó luôn là định danh bắt buộc**.

```sql
CREATE TABLE users (
    user_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    username VARCHAR(100) NOT NULL,
    UNIQUE (tenant_id, username)
);
```

Ở đây có hai lớp quy tắc:

- `user_id` là **khóa chính đơn** nhận diện toàn cục từng hàng.
- `(tenant_id, username)` là **tổ hợp duy nhất theo tenant**: hai tenant có thể dùng cùng `username`, nhưng trong một tenant không có hai hàng dùng cùng tên.

Một bảng có thể đồng thời có **khóa chính đơn và ràng buộc UNIQUE ghép**. Sự lựa chọn giữa chúng không phải “chỉ dùng một trong hai”.

## 7. Khóa chính ghép và khóa ngoại ghép

Một khóa ghép có thể được bảng khác tham chiếu bằng **khóa ngoại gồm cùng số cột và các cột tương ứng**.

Ví dụ một hệ có nhiều tổ chức (*tenant*): mã tài khoản `account_no` chỉ duy nhất **trong một tenant**, còn hai tenant có thể cùng sở hữu tài khoản số `A001`.

```sql
CREATE TABLE tenant_accounts (
    tenant_id      BIGINT NOT NULL,
    account_no     VARCHAR(20) NOT NULL,
    account_holder VARCHAR(100) NOT NULL,
    PRIMARY KEY (tenant_id, account_no)
);

CREATE TABLE account_events (
    event_id   BIGINT PRIMARY KEY,
    tenant_id  BIGINT NOT NULL,
    account_no VARCHAR(20) NOT NULL,
    event_type VARCHAR(30) NOT NULL,
    FOREIGN KEY (tenant_id, account_no)
        REFERENCES tenant_accounts (tenant_id, account_no)
);
```

Trong bảng `account_events`, **hai cột cùng tạo nên một tham chiếu**. RDBMS kiểm tra tổ hợp `(tenant_id, account_no)` có tồn tại trong `tenant_accounts`.

Truy vấn kết hợp chính xác cũng phải dùng **cả hai điều kiện**:

```sql
SELECT e.event_id, e.event_type, a.account_holder
FROM account_events AS e
JOIN tenant_accounts AS a
  ON a.tenant_id = e.tenant_id
 AND a.account_no = e.account_no;
```

Nếu chỉ nối bằng `a.account_no = e.account_no`, một sự kiện có thể bị ghép với tài khoản **ở tenant khác** có cùng mã. Trong hệ đa tenant, đây có thể là lỗi logic nghiêm trọng và gây lộ dữ liệu nếu không có thêm biện pháp kiểm soát.

### Điểm cần lưu ý với khóa ngoại ghép và NULL

Trong SQL và nhiều hệ quản trị, **khóa ngoại ghép** có thể xử lý `NULL` theo quy tắc mặc định cho phép một số hàng không cần tìm bản ghi được tham chiếu nếu thành phần khóa ngoại bị `NULL`. Ví dụ SQL `MATCH SIMPLE` thường không yêu cầu kiểm tra tham chiếu khi **ít nhất một thành phần** `NULL`. Nếu mỗi sự kiện **bắt buộc** thuộc về một tài khoản hợp lệ, đặt `NOT NULL` cho tất cả các cột tham chiếu như ví dụ.

Cú pháp hỗ trợ `MATCH FULL` và hành vi chi tiết có thể khác nhau giữa các sản phẩm. Đừng chỉ dựa vào tên ràng buộc “foreign key” để giả định cách xử lý các giá trị thiếu.

### Thay đổi giá trị khóa ảnh hưởng các bảng phụ thuộc

Nếu sửa `tenant_id` hoặc `account_no` ở bảng cha, các hàng con có thể cần cập nhật hoặc bị từ chối theo hành vi `ON UPDATE` của khóa ngoại. Khóa chứa những giá trị **thường xuyên thay đổi** vì thế làm tăng chi phí và độ phức tạp khi sửa dữ liệu.

Trong thiết kế thực tế, nên xem xét tính ổn định của khóa và chính sách `ON UPDATE`/`ON DELETE` trước khi phát hành lược đồ.

## 8. Khóa tự nhiên, khóa thay thế và lựa chọn khóa ghép

**Khóa tự nhiên (natural key)** dùng thuộc tính có ý nghĩa trong nghiệp vụ, ví dụ `(tenant_id, username)` hoặc `(student_id, course_id)`.

**Khóa thay thế sinh bởi hệ thống (surrogate key)** là mã định danh được tạo nhằm nhận diện hàng, không phải thông tin nghiệp vụ, ví dụ `enrollment_id` hoặc UUID.

> Trong tiếng Việt, cần tránh nhầm *surrogate key* (khóa định danh do hệ thống tạo) với *alternate key* (khóa ứng viên không chọn làm khóa chính). Đây là hai khái niệm khác nhau.

Ta có thể thay `PRIMARY KEY (student_id, course_id)` bằng một cột `enrollment_id`, nhưng vẫn cần giữ quy tắc “mỗi sinh viên chỉ một lượt đăng ký mỗi môn” bằng ràng buộc `UNIQUE`.

Ví dụ thiết kế **thay thế** cho bảng `enrollments` (không chạy đồng thời với định nghĩa cùng tên ở phần 4, trừ khi đổi tên hoặc tạo trong cơ sở dữ liệu khác):

```sql
CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id VARCHAR(20) NOT NULL REFERENCES courses(course_id),
    enrolled_at DATE NOT NULL,
    UNIQUE (student_id, course_id)
);
```

Hai cách thiết kế đều ngăn hai bản ghi trùng cặp sinh viên–môn học, nhưng khóa chính được chọn khác nhau:

| Cách thiết kế | Ưu điểm thường gặp | Chi phí / điểm cần cân nhắc |
|---|---|---|
| **PRIMARY KEY (student_id, course_id)** | Thể hiện trực tiếp quy tắc định danh; không cần mã phụ | Các bảng tham chiếu có thể phải lưu nhiều cột; đổi một thành phần khóa phức tạp |
| **PRIMARY KEY (enrollment_id)** + **UNIQUE (student_id, course_id)** | FK từ bảng khác có thể dùng một ID; định danh ổn định nếu thông tin nghiệp vụ thay đổi | Cần thêm ID; vẫn phải khai báo `UNIQUE` để chặn bản ghi trùng nghiệp vụ |

**Khóa đơn không mặc nhiên tốt hơn khóa ghép**, và khóa ghép không nhất thiết “chậm”. Lựa chọn phụ thuộc vào tính chất định danh, số bảng tham chiếu, truy vấn, kích thước cột, tần suất cập nhật và đặc tính của RDBMS.

## 9. Khóa ghép liên quan thế nào đến chỉ mục?

Ở nhiều RDBMS, khai báo `PRIMARY KEY` sẽ tạo cấu trúc truy cập duy nhất hoặc chỉ mục hỗ trợ kiểm tra trùng. Với khóa ghép, thứ tự cột thường quan trọng cho **cách sử dụng chỉ mục**, nhưng không làm thay đổi ý nghĩa tính duy nhất của tổ hợp.

Ví dụ:

```sql
PRIMARY KEY (student_id, course_id)
```

Trong các hệ dùng chỉ mục B-tree nhiều cột như PostgreSQL, chỉ mục này thường hỗ trợ hiệu quả truy vấn có điều kiện trên **cột dẫn đầu `student_id`**, và có thể hỗ trợ truy vấn có điều kiện trên cả hai cột:

```sql
-- Phù hợp với tiền tố khóa (student_id, course_id).
SELECT *
FROM enrollments
WHERE student_id = 101;

-- Khớp cả hai thành phần khóa.
SELECT *
FROM enrollments
WHERE student_id = 101 AND course_id = 'DB101';
```

Truy vấn chỉ lọc theo `course_id` **có thể không tận dụng chỉ mục theo cách hiệu quả tương tự**, tùy RDBMS, bộ tối ưu, phân bố dữ liệu và chiến lược quét chỉ mục:

```sql
SELECT *
FROM enrollments
WHERE course_id = 'DB101';
```

Nếu truy vấn theo `course_id` là quan trọng và diễn ra thường xuyên, cân nhắc:

```sql
CREATE INDEX idx_enrollments_course
ON enrollments (course_id);
```

**Không thêm chỉ mục theo thói quen.** Chỉ mục tiêu tốn lưu trữ và công sức bảo trì khi `INSERT`, `UPDATE` hoặc `DELETE`. Hãy đo các truy vấn chính, xem kế hoạch thực thi (chẳng hạn `EXPLAIN` trong PostgreSQL) và dựa trên dữ liệu thực tế.

Thứ tự cột `(student_id, course_id)` và `(course_id, student_id)` đều biểu đạt **cùng một quy tắc duy nhất cho cặp giá trị**; hiệu quả phục vụ các truy vấn cụ thể có thể khác nhau. Khóa ngoại cũng **không phải lúc nào** tự có chỉ mục ở phía bảng con, vì vậy cần kiểm tra từng hệ quản trị.

## 10. Khóa ghép và chuẩn hóa dữ liệu

Khóa ghép liên quan trực tiếp tới việc xác định **phụ thuộc hàm (functional dependency)** và chuẩn hóa.

Với bảng đăng ký có quy tắc mỗi sinh viên học tối đa một lần mỗi môn:

```text
(student_id, course_id) -> enrolled_at, grade
```

Ký hiệu trên diễn đạt: một cặp khóa xác định các thuộc tính của **lần đăng ký tương ứng**, trong điều kiện dữ liệu được mô hình hóa theo quy tắc ấy.

Nếu đưa thêm `student_name` và `course_title` vào bảng `enrollments`, ta có thể gặp:

```text
student_id -> student_name
course_id  -> course_title
```

Các thuộc tính đó phụ thuộc chỉ vào **một phần** của khóa ghép. Khi những thuộc tính không khóa phụ thuộc một phần khóa ứng viên dạng ghép, thiết kế có thể vi phạm **dạng chuẩn thứ hai (2NF)** theo điều kiện chuẩn hóa. Tách thông tin sinh viên và môn học vào `students`, `courses`, rồi nối bằng khóa ngoại giúp tránh lưu lặp tên trên nhiều lượt đăng ký.

Ví dụ bất thường cần tránh: sinh viên đổi tên, nhưng tên cũ vẫn còn trong một số hàng đăng ký. Nguyên tắc tách bảng tạo một nơi chuẩn để lưu thông tin sinh viên.

**Không phải mọi bảng có khóa ghép đều vi phạm chuẩn hóa.** Ngược lại, khóa ghép thường thể hiện tự nhiên các quan hệ nhiều–nhiều. Việc đạt 2NF hoặc 3NF phải xét **phụ thuộc hàm và ý nghĩa thuộc tính**, không chỉ đếm số cột trong khóa.

## 11. Các lỗi thiết kế và truy vấn thường gặp

| Lỗi / ngộ nhận | Hệ quả | Cách xử lý |
|---|---|---|
| “Mỗi cột của khóa ghép phải duy nhất.” | Hiểu sai bảng nhiều–nhiều, đặt ràng buộc chặn dữ liệu hợp lệ | Xét **tổ hợp**, cho phép từng thành phần lặp |
| “Hai cột không trùng trong dữ liệu mẫu nên chắc chắn là khóa.” | Khi nghiệp vụ mở rộng có thể xuất hiện trùng | Định nghĩa quy tắc nghiệp vụ và tình huống biên |
| Dùng tên người hoặc ngày làm định danh khi không duy nhất | Có thể sửa nhầm nhiều hàng | Chọn khóa đủ phân biệt mọi hàng |
| Bỏ bớt điều kiện khi `JOIN` qua khóa ngoại ghép | Ghép sai hàng, có thể trộn dữ liệu tenant | Nối bằng **đầy đủ các cột** tham chiếu |
| Dùng một `id` tự tăng nhưng bỏ `UNIQUE` của cặp nghiệp vụ | Cho phép nhiều hàng trùng ý nghĩa | Giữ ràng buộc `UNIQUE` theo quy tắc |
| Dùng `UNIQUE` nullable làm khóa bắt buộc | Có thể cho phép bản ghi “trùng” qua `NULL` tùy hệ | Áp `NOT NULL` hoặc quy tắc thích hợp |
| Chọn khóa gồm cột thay đổi thường xuyên | Tham chiếu phụ thuộc phải xử lý cập nhật | Cân nhắc khóa ổn định hoặc surrogate key |
| Ghép hai cột thành một chuỗi để “tạo khóa” | Dễ va chạm, khó kiểm tra và truy vấn | Dùng khóa ghép thật sự trong SQL |
| Giả định khóa ghép luôn nhanh/chậm hơn khóa đơn | Tối ưu không phù hợp | Đo độ dài khóa, tải ghi/đọc, chỉ mục và kế hoạch thực thi |

### Vì sao không nên nối chuỗi để thay khóa ghép?

Ví dụ, nếu ghép `student_id` và `course_no` mà không mã hóa ranh giới, hai tổ hợp `(1, 23)` và `(12, 3)` đều có thể trở thành chuỗi `"123"`. Ngay cả khi thêm dấu phân cách, vẫn có thể có vấn đề khi dữ liệu chứa dấu đó hoặc xử lý khác nhau về kiểu và chuẩn hóa.

Ràng buộc `PRIMARY KEY (student_id, course_id)` biểu diễn **đúng hai giá trị có kiểu dữ liệu riêng**, không cần tự phát minh cách mã hóa.

## 12. Cách lựa chọn khóa trong một thiết kế mới

Có thể áp dụng quy trình sau cho một bảng:

1. **Xác định ý nghĩa một hàng.** Một hàng là một sinh viên, một lần đăng ký, một dòng hàng hay một sự kiện?
2. **Xác định điều kiện phân biệt thực sự.** Liệt kê các trường hợp hai hàng trông giống nhau nhưng vẫn phải được phép cùng tồn tại.
3. **Tìm các khóa ứng viên tối thiểu.** Một cột đã đủ chưa? Có cần cặp hoặc bộ ba cột không? Các cột có ổn định không?
4. **Chọn khóa chính.** Chọn khóa đơn hoặc khóa ghép phù hợp; nếu dùng surrogate key, bảo vệ khóa nghiệp vụ bằng `UNIQUE` khi cần.
5. **Khai báo ràng buộc.** Dùng `PRIMARY KEY`, `NOT NULL`, `UNIQUE`, `FOREIGN KEY` chính xác, kể cả tham chiếu ghép.
6. **Xem xét truy vấn và vận hành.** Đánh giá ảnh hưởng đến kích thước chỉ mục, khóa ngoại ở bảng phụ thuộc, truy vấn thường dùng và thay đổi schema.
7. **Thử tình huống biên.** Thêm bản ghi trùng, học lại cùng môn khác kỳ, hai tenant có cùng mã cục bộ, thay đổi khóa và ghi đồng thời.

Câu hỏi quan trọng nhất không phải “bảng này có ID không?”, mà là **“điều gì khiến hai hàng được xem là hai bản ghi khác nhau theo nghiệp vụ, và cơ sở dữ liệu đang cưỡng chế quy tắc đó ra sao?”**

## 13. Bài tập tự kiểm tra

### Bài 1. Xác định khóa đơn và khóa ghép

Cho ba bảng giả định:

- `PRODUCTS(product_id, name, price)`: `product_id` duy nhất trên toàn hệ thống.
- `ORDER_ITEMS(order_id, line_no, product_id, quantity)`: `line_no` chỉ duy nhất trong một đơn hàng.
- `USER_ROLES(user_id, role_id, assigned_at)`: mỗi người dùng chỉ được gán một vai trò cụ thể một lần.

**Yêu cầu:** đề xuất khóa chính cho từng bảng.

**Gợi ý đáp án:** `PRODUCTS(product_id)` là khóa đơn; `ORDER_ITEMS(order_id, line_no)` và `USER_ROLES(user_id, role_id)` là khóa ghép, theo các quy tắc đã cho.

### Bài 2. Phát hiện lỗi trong thiết kế

Một hệ học tập cho phép sinh viên học lại môn ở nhiều học kỳ, nhưng bảng đăng ký dùng:

```sql
PRIMARY KEY (student_id, course_id)
```

**Hỏi:** Điều gì xảy ra khi sinh viên đăng ký lại cùng môn ở kỳ sau? Cần thay đổi gì?

**Gợi ý đáp án:** Lượt đăng ký tiếp theo bị chặn dù hợp lệ. Nếu mỗi sinh viên chỉ có một lượt học một môn trong mỗi kỳ, có thể dùng `(student_id, course_id, term_code)`. Nếu được đăng ký nhiều lần trong cùng kỳ, cần phân biệt thêm từng lượt đăng ký.

### Bài 3. Kiểm tra tổ hợp duy nhất

Giả sử có khóa chính `PRIMARY KEY (warehouse_id, shelf_no)` và bảng đang có hai cặp `(1, 10)`, `(1, 11)`. Đâu là cặp có thể thêm vào mà không vi phạm khóa chính: `(1, 10)`, `(2, 10)`, `(1, 11)`?

**Đáp án:** `(2, 10)`, vì tổ hợp mới chưa xuất hiện. Hai cặp còn lại trùng hoàn toàn với các khóa hiện có.

### Bài 4. Hoàn thành câu lệnh JOIN

Bảng `tenants_users` có khóa chính ghép `(tenant_id, user_id)`. Bảng `audit_logs` có các cột `tenant_id`, `user_id`, `event_time`. Hãy nối log tới đúng người dùng:

```sql
SELECT l.event_time, u.display_name
FROM audit_logs AS l
JOIN tenants_users AS u
  ON u.tenant_id = l.tenant_id
 AND u.user_id = l.user_id;
```

**Vì sao cần hai điều kiện?** Vì `user_id` có thể trùng giữa các tenant; thiếu `tenant_id` sẽ tạo ghép sai.

### Bài 5. Thiết kế với surrogate key

Bảng `bookings` có `booking_id` tự sinh làm khóa chính, `room_id` và `start_time`. Quy tắc là một phòng không có hai lượt đặt **bắt đầu cùng thời điểm**.

**Yêu cầu:** đề xuất ràng buộc bổ sung.

**Gợi ý đáp án:** `UNIQUE (room_id, start_time)` với hai cột `NOT NULL`, bên cạnh `PRIMARY KEY (booking_id)`. Lưu ý ràng buộc này **chỉ cấm trùng thời điểm bắt đầu**, chưa ngăn các khoảng đặt phòng **chồng lấn thời gian**; nghiệp vụ chống chồng lấn cần cơ chế khác.

## 14. Tổng kết

**Khóa đơn** nhận diện hàng bằng một cột; **khóa ghép** dùng tổ hợp nhiều cột. Cả hai có thể trở thành khóa chính nếu đáp ứng yêu cầu duy nhất, không rỗng và đúng quy tắc nghiệp vụ. Sự khác biệt quan trọng nhất là **phạm vi tính duy nhất của từng thành phần**: thành phần trong khóa ghép có thể trùng, miễn toàn bộ tổ hợp khác nhau.

Khi thiết kế cơ sở dữ liệu quan hệ, hãy xác định **một hàng đại diện cho thực thể hay sự kiện nào**, tìm **khóa ứng viên tối thiểu**, chọn khóa chính ổn định và bổ sung các ràng buộc `UNIQUE`/`FOREIGN KEY` cần thiết. Hiểu đúng khóa đơn và khóa ghép cũng là nền tảng để thiết kế bảng liên kết, chuẩn hóa dữ liệu, viết `JOIN` chính xác và lựa chọn chỉ mục phù hợp.

