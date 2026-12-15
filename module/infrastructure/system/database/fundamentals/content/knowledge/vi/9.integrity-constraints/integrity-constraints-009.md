# Kiểm tra ở ứng dụng và bảo đảm ở cơ sở dữ liệu: phân chia trách nhiệm

> **Chương:** Ràng buộc toàn vẹn  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn, chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành dữ liệu.

## 1. Một kiểm tra đúng trên giao diện vẫn có thể lưu dữ liệu sai

Một nền tảng đào tạo cho phép học viên đăng ký lớp. Lớp **SQL căn bản** còn một chỗ. Hai học viên, An và Bình, cùng mở trang đăng ký và cùng nhìn thấy thông báo **Còn 1 chỗ**.

Nếu ứng dụng chỉ làm như sau:

1. Truy vấn số chỗ còn lại.
2. Nếu số chỗ lớn hơn 0, cho phép đăng ký.
3. Thêm một bản ghi đăng ký.

thì cả hai yêu cầu có thể đọc **1** trước khi bên nào kịp ghi. Nếu mỗi yêu cầu đều thêm đăng ký, lớp có nguy cơ **vượt sức chứa**, mặc dù mỗi yêu cầu riêng lẻ đã đi qua bước kiểm tra trên ứng dụng.

Vấn đề không nằm ở việc người lập trình quên viết câu `if`, mà ở chỗ **một phép kiểm tra riêng lẻ không bảo đảm trạng thái vẫn đúng khi nhiều tác vụ chạy đồng thời**.

Một thiết kế đáng tin cậy cần phân biệt:

- **Ứng dụng kiểm tra** (*application validation*): cung cấp phản hồi sớm, rõ ràng, bám ngữ cảnh nghiệp vụ và kiểm soát luồng tương tác.
- **Cơ sở dữ liệu bảo đảm** (*database enforcement*): dùng kiểu dữ liệu, khóa, ràng buộc và giao dịch để từ chối trạng thái bất hợp lệ ngay tại nơi lưu dữ liệu chung.

Hai lớp có mục tiêu bổ sung cho nhau. **Kiểm tra ở ứng dụng không thay thế ràng buộc DB; ràng buộc DB cũng không thay thế toàn bộ kiểm tra và logic nghiệp vụ của ứng dụng.**

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại điều kiện nào nên kiểm tra ở giao diện, backend, DBMS hoặc nhiều lớp cùng lúc.
2. Sử dụng đúng `NOT NULL`, `CHECK`, `UNIQUE`, `PRIMARY KEY` và `FOREIGN KEY` để bảo vệ dữ liệu.
3. Giải thích lỗi **check-then-act** và tại sao cần thao tác nguyên tử, khóa hoặc giao dịch khi có truy cập đồng thời.
4. Phân biệt tính đúng đắn của một hàng với các quy tắc liên quan nhiều hàng, nhiều bảng và nhiều dịch vụ.
5. Thiết kế luồng ghi, xử lý lỗi ràng buộc và quy trình thay đổi schema mà không làm lệch dữ liệu.
6. Thử các trường hợp lỗi, đua tranh và dữ liệu thiếu để kiểm chứng rằng lớp DBMS thật sự bảo vệ các bất biến quan trọng.

## 2. Từ yêu cầu nghiệp vụ đến bất biến dữ liệu

**Bất biến** (*invariant*) là một điều kiện phải luôn đúng ở những trạng thái đã được hệ thống chấp nhận, không phụ thuộc người dùng gửi yêu cầu từ trang web, API, công việc nền hay công cụ nhập dữ liệu.

Ví dụ với nền tảng đào tạo:

| Yêu cầu nghiệp vụ | Bất biến cần bảo vệ | Cơ chế thường dùng |
|---|---|---|
| Mỗi học viên có một ID riêng | Hai hàng học viên không có cùng ID | `PRIMARY KEY` |
| Tên học viên không được thiếu | `display_name` phải có giá trị, không chỉ khoảng trắng | `NOT NULL` và `CHECK` phù hợp |
| Mỗi tên đăng nhập chỉ dùng một lần | Không có hai học viên cùng tên đăng nhập theo quy tắc đã chọn | `UNIQUE`/chỉ mục duy nhất, có thể kết hợp chuẩn hóa |
| Đăng ký phải thuộc lớp tồn tại | Mọi `course_id` trong đăng ký tham chiếu một lớp hợp lệ | `FOREIGN KEY` |
| Một học viên không đăng ký cùng lớp hai lần | Mỗi cặp `(learner_id, course_id)` xuất hiện tối đa một lần | Khóa chính/unique kết hợp |
| Sức chứa lớp không âm | `remaining_seats >= 0` và không lớn hơn tổng sức chứa | `CHECK` |
| Không ghi quá sức chứa | Hai yêu cầu không thể cùng chiếm một chỗ còn lại | Thao tác ghi có điều kiện, giao dịch và khóa thích hợp |
| Chỉ học viên đủ điều kiện được đăng ký | Chính sách chương trình, học phí, quyền truy cập được đáp ứng | Logic nghiệp vụ; DB hỗ trợ bất biến có thể biểu đạt |
| Gửi email xác nhận sau đăng ký thành công | Không thông báo thành công cho giao dịch đã rollback | Điều phối kết quả giao dịch và cơ chế sự kiện đáng tin cậy |

Một số bất biến chỉ nói về **một cột hoặc một hàng**, rất phù hợp với ràng buộc khai báo. Một số nói về **nhiều hàng**, cần điều phối đồng thời. Một số trải ra **nhiều dịch vụ**, cần giao thức và cơ chế nghiệp vụ bổ sung.

### 2.1. Ranh giới tin cậy nằm ở đâu?

Hãy xem đường đi thông thường:

```mermaid
flowchart LR
    UI["Giao diện web / mobile"] -->|"Dữ liệu đầu vào"| API["Backend / API"]
    API -->|"SQL có tham số + giao dịch"| DB[("DBMS")]
    BATCH["Tác vụ nền / import / tích hợp"] --> API
    ADMIN["Công cụ quản trị được cấp quyền"] -.->|"Có thể ghi trực tiếp"| DB
    DB --> STATE["Trạng thái dữ liệu được lưu"]
```

Giao diện không phải nơi duy nhất có thể tạo dữ liệu. Một công việc nền hoặc tích hợp khác có thể gửi yêu cầu trực tiếp đến API; người được cấp quyền quản trị có thể dùng SQL để chỉnh sửa dữ liệu. Kiểm tra chỉ có ở giao diện rất dễ bị bỏ qua.

Ngay cả backend cũng có thể có nhiều phiên bản đang chạy, hoặc nhiều dịch vụ cùng ghi một database. Khi bất biến có thể biểu đạt bằng ràng buộc DB, đặt nó tại DBMS giúp **mọi đường ghi chịu cùng một quy tắc**.

## 3. Phân chia trách nhiệm theo từng lớp

### 3.1. Giao diện: phản hồi sớm và dễ hiểu

Giao diện thường kiểm tra những điều giúp người dùng sửa lỗi ngay:

- Trường bắt buộc có bị bỏ trống không?
- Độ dài và định dạng mã, số điện thoại hoặc email có phù hợp không?
- Ngày bắt đầu có trước ngày kết thúc không?
- Những lựa chọn nào đang khả dụng theo thông tin vừa tải?
- Thông báo lỗi cần giải thích như thế nào bằng ngôn ngữ người dùng?

Ví dụ giao diện có thể báo **“Tên đăng nhập phải từ 3 đến 40 ký tự thường, chữ số hoặc dấu gạch dưới”** trước khi gửi yêu cầu.

Nhưng JavaScript phía trình duyệt có thể bị thay đổi, bỏ qua hoặc không chạy. **Không bao giờ coi kiểm tra phía client là ranh giới bảo mật hoặc là bảo đảm toàn vẹn cuối cùng.**

### 3.2. Backend: xác thực, chuẩn hóa và quy tắc nghiệp vụ

Backend nhận dữ liệu từ mọi kênh vào và cần:

- Xác thực dữ liệu đầu vào theo hợp đồng API, không tin vào kiểm tra của giao diện.
- Xác thực danh tính và **phân quyền**: ai có quyền đăng ký lớp này?
- Chuẩn hóa dữ liệu theo chính sách: ví dụ tên đăng nhập chữ thường, định dạng thời gian, đơn vị tiền.
- Kiểm tra các quy tắc đòi hỏi truy vấn nhiều nguồn, dịch vụ hoặc trạng thái nghiệp vụ.
- Tổ chức giao dịch/ghi nguyên tử và xử lý cạnh tranh.
- Chuyển lỗi kỹ thuật thành thông báo phù hợp; không để lộ SQL, thông tin kết nối hoặc dữ liệu nhạy cảm.

Backend là nơi phù hợp để thực thi những quy tắc cần ngữ cảnh như **“học viên đã hoàn tất khóa tiên quyết”**, **“đăng ký được mở trong khung giờ quy định”** hoặc **“người dùng có thể đăng ký thay cho học viên khác không?”**. Nếu các quy tắc đó bảo vệ bất biến quan trọng và nhiều hệ thống cùng ghi DB, cần thêm biện pháp không cho đường ghi khác bỏ qua (ví dụ giới hạn quyền, thủ tục giao dịch hoặc thiết kế một chủ sở hữu dữ liệu rõ ràng).

### 3.3. DBMS: bảo vệ cấu trúc và trạng thái chung

DBMS thích hợp để bảo vệ:

- Tính duy nhất và định danh qua `PRIMARY KEY`, `UNIQUE`.
- Sự hiện diện của giá trị qua `NOT NULL`.
- Miền giá trị và quan hệ giữa các cột của cùng hàng qua `CHECK`.
- Tính tham chiếu giữa bảng qua `FOREIGN KEY`.
- Thực thi toàn vẹn cho các thao tác nhiều bước qua giao dịch; một số bất biến đồng thời có thể cần khóa, điều kiện trong lệnh ghi, mức cô lập hoặc stored procedure/trigger.

Ràng buộc DB bảo vệ **trạng thái**, không có nghĩa DB hiểu toàn bộ mục tiêu sản phẩm. Ví dụ `CHECK (price >= 0)` từ chối giá âm, nhưng không kiểm tra bảng giá có hợp lý về thương mại hay chương trình khuyến mãi đã được phê duyệt.

### 3.4. Ma trận trách nhiệm thực dụng

| Quy tắc | Giao diện | Backend/API | DBMS |
|---|---|---|---|
| Trường tên không để trống | Cảnh báo tức thì | Kiểm tra lại, chuẩn hóa có quy tắc | `NOT NULL` + kiểm tra không chỉ khoảng trắng |
| Mã học viên không trùng | Có thể cảnh báo nếu đã thấy mã | Báo lỗi dễ hiểu | `PRIMARY KEY` hoặc `UNIQUE` là quyết định cuối |
| Điểm nằm trong khoảng 0–100 | Báo lỗi khi nhập | Kiểm tra kiểu/số và thông điệp | `CHECK` và `NOT NULL` nếu bắt buộc |
| Đăng ký phải thuộc khóa học thật | Chỉ hiển thị khóa hợp lệ | Kiểm tra quyền và trạng thái khóa | `FOREIGN KEY` |
| Không đăng ký cùng khóa hai lần | Vô hiệu hóa nút sau khi bấm | Kiểm tra lặp và thiết kế idempotency | `UNIQUE` trên cặp định danh |
| Không vượt sức chứa | Hiển thị chỗ còn lại (tham khảo) | Ghi nguyên tử, xử lý 0 chỗ | Transaction + điều kiện ghi/khóa và ràng buộc số chỗ |
| Không truy cập dữ liệu người khác | Chỉ ẩn nút không đủ | Xác thực và ủy quyền | Quyền DB/row-level security nếu được dùng, như lớp bảo vệ bổ sung |
| Không gửi email nếu ghi thất bại | Hiển thị trạng thái xử lý | Điều phối sau commit / outbox | Giao dịch bảo vệ dữ liệu của DB |

Một ô trong bảng có thể xuất hiện ở nhiều lớp. Đó là **phòng thủ nhiều lớp**, không phải lãng phí khi mỗi lớp đảm nhận một nhiệm vụ riêng.

## 4. Các ràng buộc DBMS cần nắm chắc

### 4.1. `NOT NULL`: bắt buộc hiện diện

```sql
CREATE TABLE departments (
    department_id BIGINT PRIMARY KEY,
    department_name VARCHAR(100) NOT NULL
);
```

`department_name` không thể là `NULL`. Tuy nhiên, trong PostgreSQL, `NOT NULL` **không tự cấm** chuỗi rỗng `''` hoặc chuỗi chỉ chứa khoảng trắng `'   '`. Nếu nghiệp vụ không cho phép chúng, cần kiểm tra bổ sung.

Không nên thay `NULL` bằng một giá trị giả như `'N/A'` chỉ để lách `NOT NULL`. Hãy quyết định liệu thiếu dữ liệu có được chấp nhận hay không trước khi chọn ràng buộc.

### 4.2. `CHECK`: miền giá trị và quy tắc cùng hàng

```sql
CREATE TABLE vouchers (
    voucher_id BIGINT PRIMARY KEY,
    discount_percent NUMERIC(5, 2) NOT NULL,
    CONSTRAINT ck_discount_range
        CHECK (discount_percent BETWEEN 0 AND 100)
);
```

Giá trị 15.50 hợp lệ; -5 hoặc 120 bị từ chối. Với bảng khác có cả `start_at` và `end_at`, có thể viết ràng buộc kiểm tra ngày kết thúc sau ngày bắt đầu nếu cả hai cột có giá trị đầy đủ.

**Điểm quan trọng về NULL:** theo logic ba giá trị của SQL, `CHECK` từ chối biểu thức là `FALSE` nhưng **chấp nhận `TRUE` hoặc `UNKNOWN`**. Nếu `discount_percent` không có `NOT NULL`, giá trị `NULL` có thể đi qua `CHECK (discount_percent BETWEEN 0 AND 100)`. Do đó hai ràng buộc ở ví dụ thực hiện **hai yêu cầu khác nhau**.

`CHECK` thông thường nên dựa trên cột của hàng đang xét và biểu thức thích hợp theo DBMS. Đừng giả định có thể viết `CHECK` chứa truy vấn con `SELECT COUNT(*) FROM enrollments ...` để bảo vệ sức chứa theo nhiều hàng trong mọi DBMS.

### 4.3. `PRIMARY KEY` và `UNIQUE`: không cho bản ghi xung đột định danh

```sql
CREATE TABLE learners (
    learner_id BIGINT PRIMARY KEY,
    username VARCHAR(40) NOT NULL UNIQUE
);
```

- `PRIMARY KEY` xác định khóa chính của bảng, bảo vệ không `NULL` và không trùng.
- `UNIQUE` ngăn những giá trị (hoặc tổ hợp giá trị) lặp lại theo quy tắc so sánh của DBMS.
- `PRIMARY KEY` thường được hỗ trợ bởi một chỉ mục thích hợp; cách triển khai phụ thuộc sản phẩm.

**Đặc biệt với `NULL`:** nhiều DBMS mặc định cho phép nhiều giá trị `NULL` trong cột có ràng buộc `UNIQUE`, nhưng SQL Server và một số cấu hình/tùy chọn sản phẩm có hành vi khác. Muốn giá trị luôn tồn tại, hãy thêm `NOT NULL`; muốn các `NULL` cũng được coi là không phân biệt khi xét unique, phải xem tính năng cụ thể của DBMS.

**Đặc biệt với văn bản:** `'An'` và `'an'` có thể được so sánh bằng hoặc khác nhau theo collation và cơ chế chuẩn hóa. Quy tắc “username không phân biệt hoa/thường” phải được thiết kế rõ ràng, không chỉ thêm chữ `UNIQUE` mà không biết collation.

### 4.4. `FOREIGN KEY`: không tham chiếu hàng không tồn tại

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    learner_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_learner
        FOREIGN KEY (learner_id)
        REFERENCES learners(learner_id)
);
```

Nếu thêm đơn hàng với `learner_id` không có trong `learners`, DBMS từ chối theo quy tắc kiểm tra khóa ngoại. Thao tác xóa/cập nhật hàng cha có thể bị từ chối hoặc kéo theo hành động trên hàng con tùy cấu hình `ON DELETE`/`ON UPDATE`.

Một khóa ngoại có cột nullable không mặc nhiên bắt buộc tham chiếu khi giá trị đó là `NULL`. Nếu nghiệp vụ yêu cầu đơn nào cũng có học viên, cần `NOT NULL` như ví dụ.

**Khóa ngoại không thay kiểm tra quyền:** một `learner_id` có tồn tại chưa chứng minh người dùng hiện tại có quyền tạo đơn cho học viên đó.

### 4.5. `DEFAULT` không phải kiểm tra dữ liệu

```sql
CREATE TABLE jobs (
    job_id BIGINT PRIMARY KEY,
    status VARCHAR(12) NOT NULL DEFAULT 'PENDING',
    CONSTRAINT ck_job_status
        CHECK (status IN ('PENDING', 'RUNNING', 'DONE'))
);
```

`DEFAULT` cung cấp giá trị khi cột không được truyền theo quy tắc DBMS; nó **không bảo đảm** mọi giá trị được truyền là hợp lệ. Cần `CHECK`. Đồng thời, một câu lệnh truyền `NULL` tường minh vào cột `NOT NULL` không được tự động “sửa” thành giá trị mặc định.

## 5. Ví dụ hoàn chỉnh: đăng ký lớp học

Ta xây dựng một mô hình nhỏ theo **cú pháp PostgreSQL** để minh họa cách các loại ràng buộc phối hợp. Có ba bảng: học viên, lớp học và đăng ký.

```mermaid
erDiagram
    LEARNERS ||--o{ ENROLLMENTS : registers
    COURSES ||--o{ ENROLLMENTS : receives
    LEARNERS {
        bigint learner_id PK
        string username UK
        string display_name
    }
    COURSES {
        bigint course_id PK
        string course_code UK
        int capacity
        int remaining_seats
        string status
    }
    ENROLLMENTS {
        bigint learner_id PK,FK
        bigint course_id PK,FK
        timestamp enrolled_at
    }
```

### 5.1. DDL và những bất biến có thể khai báo

```sql
-- Ví dụ PostgreSQL trên database thử nghiệm.
CREATE TABLE learners (
    learner_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL,
    CONSTRAINT ck_username_format
        CHECK (username ~ '^[a-z0-9_]{3,40}$'),
    CONSTRAINT ck_display_name_nonblank
        CHECK (char_length(btrim(display_name)) > 0)
);

CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_code VARCHAR(20) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    capacity INTEGER NOT NULL,
    remaining_seats INTEGER NOT NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'OPEN',
    CONSTRAINT ck_course_capacity CHECK (capacity > 0),
    CONSTRAINT ck_course_seats
        CHECK (remaining_seats BETWEEN 0 AND capacity),
    CONSTRAINT ck_course_status
        CHECK (status IN ('OPEN', 'CLOSED'))
);

CREATE TABLE enrollments (
    learner_id BIGINT NOT NULL REFERENCES learners(learner_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_enrollments
        PRIMARY KEY (learner_id, course_id)
);
```

Các bất biến đang được bảo vệ:

- Không có hai học viên trùng `learner_id` hoặc trùng `username` theo ngữ nghĩa ràng buộc.
- `display_name` không thiếu và không chỉ toàn dấu cách theo cách kiểm tra đã chọn.
- Không có khóa học nào với `capacity <= 0` hoặc `remaining_seats` âm/vượt `capacity`.
- Trạng thái khóa học chỉ thuộc `OPEN` hoặc `CLOSED`.
- Không có đăng ký cho học viên hoặc lớp học không tồn tại.
- Không có hai đăng ký cho cùng cặp học viên–khóa học.

**Giới hạn cần nói rõ:** cấu trúc trên **chưa đủ** để bảo đảm `remaining_seats = capacity - COUNT(enrollments)` trong mọi trạng thái. Đây là một bất biến **xuyên nhiều hàng và nhiều bảng**; chỉ dựa vào những `CHECK`/`FOREIGN KEY` trên là chưa bảo vệ nó. Ta sẽ dùng giao dịch và con đường ghi có kiểm soát ở phần đồng thời.

### 5.2. Chuẩn bị dữ liệu

```sql
INSERT INTO learners (username, display_name)
VALUES
    ('an_nguyen', 'An Nguyễn'),
    ('binh_le', 'Bình Lê')
RETURNING learner_id, username;

INSERT INTO courses
    (course_code, title, capacity, remaining_seats, status)
VALUES
    ('SQL-INTRO', 'SQL căn bản', 1, 1, 'OPEN')
RETURNING course_id, course_code, remaining_seats;
```

Các câu `RETURNING` giúp xem ID thực tế được cấp. Trong ví dụ ở database mới với các sequence chưa được dùng, ID của hai học viên và lớp thường lần lượt là 1, 2 và 1. **Trong môi trường thật không được giả định ID phải bằng những con số này**; ứng dụng phải lấy giá trị từ kết quả ghi.

### 5.3. Giao diện và backend cùng kiểm tra để cải thiện trải nghiệm

Giao diện có thể:
- Yêu cầu người dùng đăng nhập.
- Hiển thị số chỗ còn lại do API trả về.
- Không cho gửi hai lần khi nút đang xử lý.
- Thông báo “Lớp đã đủ chỗ” nếu backend trả kết quả tương ứng.

Backend có thể:
- Xác minh người dùng được đăng ký cho `learner_id` yêu cầu.
- Kiểm tra trạng thái chương trình, thời hạn hoặc điều kiện tiên quyết.
- Xác thực ID, định dạng và cấu trúc yêu cầu.
- Ghi đăng ký với cơ chế xử lý đồng thời an toàn.
- Chuyển lỗi trùng đăng ký hoặc lớp đầy thành thông báo dễ hiểu.

Nhưng **không được coi số chỗ đang hiển thị là lời hứa**: có thể người khác đã đăng ký trong lúc người dùng đọc trang. Kết quả cuối chỉ được quyết định khi thao tác ghi được DBMS chấp nhận.

## 6. Tại sao kiểm tra trước rồi ghi sau là chưa đủ?

Giả sử còn đúng một chỗ. Một cách triển khai có vẻ hợp lý nhưng không an toàn:

```sql
-- Bước 1, chạy riêng trước khi đăng ký:
SELECT remaining_seats
FROM courses
WHERE course_id = 1;

-- Nếu trả 1, ứng dụng quyết định:
INSERT INTO enrollments (learner_id, course_id)
VALUES (1, 1);

-- Rồi ứng dụng cập nhật số chỗ, không bảo vệ điều kiện:
UPDATE courses
SET remaining_seats = remaining_seats - 1
WHERE course_id = 1;
```

Vấn đề là giữa `SELECT` và các lệnh ghi, **trạng thái có thể đã thay đổi**. Hai request đăng ký cho **hai học viên khác nhau** không bị khóa chính cặp `(learner_id, course_id)` ngăn chặn. Cả hai có thể thêm đăng ký trong khi chỉ có một ghế.

Với ràng buộc `CHECK (remaining_seats BETWEEN 0 AND capacity)`, một `UPDATE` cố làm số chỗ thành -1 sẽ bị từ chối. Điều này bảo vệ **cột số chỗ**, nhưng nếu `INSERT` đã commit trong giao dịch khác hoặc hệ thống bỏ qua lỗi cập nhật, bảng đăng ký và bộ đếm có thể **lệch nhau**. Vì thế không chỉ cần constraint mà còn cần **toàn bộ thao tác nghiệp vụ gắn vào một giao dịch nguyên tử**.

### 6.1. Hai request cạnh tranh nhau

```mermaid
sequenceDiagram
    participant A as Yêu cầu của An
    participant DB as DBMS
    participant B as Yêu cầu của Bình
    A->>DB: SELECT remaining_seats (thấy 1)
    B->>DB: SELECT remaining_seats (cũng thấy 1)
    A->>DB: INSERT enrollment (An)
    B->>DB: INSERT enrollment (Bình)
    Note over A,B: Nếu không có thao tác nguyên tử bảo vệ sức chứa, hai đăng ký có thể cùng được nhận
```

Đó là **race condition**: kết quả phụ thuộc vào cách các yêu cầu được xen kẽ khi thực thi. Kể cả khi hai yêu cầu đều qua kiểm tra backend, kết quả chung vẫn có thể sai.

### 6.2. Kiểm tra ở ứng dụng không xóa được độ trễ giữa đọc và ghi

Có thể dùng cache hoặc cơ chế khóa ở ứng dụng, nhưng nếu nhiều phiên backend, nhiều quy trình ghi hoặc lỗi mạng làm phá vỡ giả định khóa, dữ liệu vẫn có thể xung đột. Một hệ có nguồn dữ liệu chung nên đặt bước **giữ chỗ và ghi đăng ký vào cùng phạm vi bảo đảm giao dịch** của DBMS hoặc dùng một cơ chế điều phối tương đương được thiết kế rõ ràng.

## 7. Giải quyết tranh chấp bằng thao tác ghi nguyên tử và giao dịch

Một cách thiết kế đơn giản trong PostgreSQL là cập nhật có điều kiện trên **hàng khóa học** và chỉ thêm đăng ký nếu cập nhật giành được chỗ.

### 7.1. Dùng `UPDATE ... WHERE ... RETURNING`

```sql
-- Hình thức mẫu: chạy trong transaction và bind course_id từ ứng dụng.
UPDATE courses
SET remaining_seats = remaining_seats - 1
WHERE course_id = 1
  AND status = 'OPEN'
  AND remaining_seats > 0
RETURNING course_id, remaining_seats;
```

Nếu còn chỗ, lệnh cập nhật một hàng và trả số ghế mới. Nếu không còn chỗ hoặc khóa học không mở, nó cập nhật **0 hàng**. Lệnh cập nhật hàng trong DBMS điều phối ghi đồng thời, khác với việc đọc số chỗ vào biến phía ứng dụng rồi tự trừ.

**Lưu ý:** nhận được một hàng từ `UPDATE` mới chỉ là **đã giữ chỗ trong phạm vi giao dịch**; chưa chứng minh đã có đăng ký thành công. Cần thêm hàng đăng ký và `COMMIT` chung một giao dịch, đồng thời rollback khi bất kỳ bước nào thất bại.

### 7.2. Một câu lệnh nguyên tử cho ví dụ đăng ký

Đoạn sau dùng **PostgreSQL prepared statement**: tham số `$1` là `course_id`, `$2` là `learner_id`. Phần mềm thực tế truyền giá trị qua driver có tham số, không ghép chuỗi SQL trực tiếp từ đầu vào.

```sql
PREPARE register_learner(BIGINT, BIGINT) AS
WITH reserved_seat AS (
    UPDATE courses
    SET remaining_seats = remaining_seats - 1
    WHERE course_id = $1
      AND status = 'OPEN'
      AND remaining_seats > 0
    RETURNING course_id
)
INSERT INTO enrollments (course_id, learner_id)
SELECT course_id, $2
FROM reserved_seat
RETURNING course_id, learner_id, enrolled_at;
```

Ý nghĩa:

1. `UPDATE` chỉ giành chỗ nếu lớp đang mở và còn ghế.
2. Phần `INSERT ... SELECT` chỉ tạo đăng ký khi `reserved_seat` có hàng trả về.
3. Cả hai thay đổi nằm trong **cùng một câu lệnh SQL**, nên trong PostgreSQL chúng được xử lý nguyên tử: nếu `INSERT` vi phạm khóa chính hoặc khóa ngoại, hiệu ứng của `UPDATE` trong câu lệnh đó cũng bị rollback.
4. Nếu không có ghế, `INSERT` không thêm hàng và `RETURNING` không trả dòng nào. Backend phải coi **0 dòng** là thất bại nghiệp vụ, không báo đăng ký thành công.
5. Nếu hai yêu cầu cùng nhắm khóa học còn một chỗ, thao tác ghi trên cùng hàng sẽ được điều phối; sau khi yêu cầu đầu giành chỗ, yêu cầu tiếp theo không thể cứ trừ xuống -1 qua điều kiện này.
6. Nếu cùng học viên đã đăng ký, ràng buộc khóa chính cặp ID ngăn trùng; backend cần chuyển lỗi unique thành phản hồi phù hợp.

Có thể chạy lệnh đã chuẩn bị bằng:

```sql
-- Chỉ là ví dụ khi các ID thực tế đúng bằng 1.
EXECUTE register_learner(1, 1);
```

**Giới hạn quan trọng:** cách trên giữ đúng sức chứa **chỉ khi mọi thao tác thêm, hủy, chuyển lớp hoặc điều chỉnh chỗ đều sử dụng cùng quy trình nhất quán**. Một tài khoản khác vẫn có thể chạy `INSERT INTO enrollments` trực tiếp mà không cập nhật `remaining_seats` nếu được cấp quyền; những ràng buộc khai báo ban đầu không tự ngăn được trường hợp đó.

Trong sản phẩm có nhiều đường ghi, nên áp dụng một hoặc nhiều biện pháp:

- Không cấp quyền ghi trực tiếp bảng cho các tài khoản ứng dụng không cần thiết.
- Đặt logic giữ chỗ/hủy chỗ trong một thủ tục hoặc API sở hữu dữ liệu duy nhất.
- Dùng trigger phù hợp để bảo vệ bất biến ở DB nếu việc ghi trực tiếp từ nhiều nơi là yêu cầu bắt buộc, đồng thời kiểm tra khóa và tải.
- Thiết kế cách đo/đối soát số chỗ từ dữ liệu đăng ký khi có thể.
- Với quy tắc nhiều hàng không quy về một hàng khóa chung, cân nhắc mức cô lập giao dịch phù hợp như `SERIALIZABLE` và cơ chế retry khi DBMS báo xung đột.

### 7.3. Một số trạng thái lỗi phải được phân biệt

| Kết quả thao tác | Giải thích kỹ thuật | Phản hồi ứng dụng phù hợp |
|---|---|---|
| `RETURNING` có một hàng, transaction commit | Đăng ký đã được ghi | Thành công |
| Không có hàng được cập nhật/trả về | Lớp không còn chỗ, đóng hoặc không tồn tại theo điều kiện | Kiểm tra thêm nếu cần để báo “đầy”, “đóng” hoặc “không tìm thấy” |
| Vi phạm khóa chính cặp đăng ký | Đã có đăng ký cùng học viên và lớp | “Bạn đã đăng ký lớp này” hoặc kết quả idempotent phù hợp |
| Vi phạm khóa ngoại | ID học viên/lớp không tồn tại tại thời điểm ghi | Trả lỗi đầu vào hoặc trạng thái nghiệp vụ; không lộ chi tiết SQL |
| Tranh chấp hoặc deadlock/serialization failure | DBMS yêu cầu hủy hoặc thử lại giao dịch | Retry có giới hạn, có backoff, bảo đảm idempotency |
| Lỗi kết nối sau khi gửi COMMIT | Ứng dụng có thể chưa biết giao dịch đã commit hay chưa | Không vội chèn lại vô điều kiện; tra cứu qua mã yêu cầu/idempotency |

Đặc biệt, nếu ứng dụng mất kết nối ở thời điểm không biết commit đã thành công hay chưa, việc thử lại cần dựa trên **khóa yêu cầu ổn định** hoặc truy vấn trạng thái đáng tin cậy. Giao dịch DB không tự mang lại “exactly once” ở ranh giới HTTP hoặc giữa các dịch vụ.

## 8. Phân biệt tính nguyên tử, cô lập và ràng buộc

Các khái niệm này liên quan nhưng không thay thế nhau:

| Khái niệm | Bảo vệ điều gì? | Ví dụ |
|---|---|---|
| Ràng buộc `UNIQUE` | Không tạo hai hàng trùng theo khóa đã chọn | Một học viên không đăng ký cùng lớp hai lần |
| Ràng buộc `CHECK` | Giá trị cùng hàng nằm trong miền hợp lệ | Số chỗ không âm |
| Khóa ngoại | Tham chiếu có mục tiêu hợp lệ | Lớp và học viên phải tồn tại |
| **Atomicity** trong giao dịch | Nhóm thay đổi commit cùng nhau hoặc rollback cùng nhau | Trừ ghế và thêm đăng ký phải cùng thành công |
| **Isolation** trong giao dịch | Các giao dịch đồng thời được nhìn/điều phối theo mức cô lập đã chọn | Hai request cùng tranh một ghế |
| **Durability** khi đã commit | Dữ liệu commit có khả năng tồn tại theo bảo đảm DBMS | Sau crash, kết quả được phục hồi theo cơ chế hệ |
| Phân quyền và quy trình sở hữu dữ liệu | Đường ghi nào được phép thay đổi trạng thái | Không cho ứng dụng bỏ qua quy trình giữ chỗ |

Ngay cả với giao dịch, **một phép đọc rồi ghi tách biệt** ở mức cô lập không thích hợp vẫn có thể mắc lỗi tranh chấp. Tính nguyên tử của hai lệnh không tự ngăn những bất biến liên quan đến nhiều hàng bị vi phạm khi nhiều giao dịch cùng đọc trạng thái cũ. Khi cần, phải dùng thao tác ghi có điều kiện, khóa thích hợp, ràng buộc hoặc mức cô lập mạnh hơn.

### 8.1. Tại sao `SELECT ... FOR UPDATE` đôi khi hữu ích?

Trong PostgreSQL, backend có thể bắt đầu giao dịch, khóa hàng khóa học bằng `SELECT ... FOR UPDATE`, kiểm tra số chỗ, cập nhật và thêm đăng ký trước khi commit. Cách này giúp **điều phối các giao dịch cùng khóa một hàng**.

Nhưng nếu một đường ghi khác không theo quy tắc đó, bất biến xuyên bảng vẫn có thể bị phá. Hơn nữa, khóa giữ quá lâu làm tăng độ trễ và nguy cơ deadlock. Nên ưu tiên thiết kế giao dịch ngắn, chỉ khóa phạm vi cần thiết và kiểm thử đồng thời.

### 8.2. Tính nhất quán của toàn hệ thống và nhất quán của một DBMS

Một transaction trên một DBMS có thể bảo vệ các hàng thuộc phạm vi nó quản lý. Nếu nghiệp vụ còn yêu cầu gọi API thanh toán ngoài DB, gửi email hoặc cập nhật kho ở dịch vụ khác thì **không thể giả định `ROLLBACK` của DB tự hoàn tác tác động bên ngoài**.

Ví dụ, gửi email xác nhận **trước khi commit** có thể khiến người dùng nhận thư thành công trong khi giao dịch cuối cùng rollback. Cần thiết kế điều phối sự kiện sau commit, transactional outbox, hàng đợi đáng tin cậy hoặc cơ chế bù trừ theo nhu cầu; các công cụ này cũng cần xử lý gửi lặp và lỗi.

## 9. Dữ liệu thiếu: vì sao `CHECK` chưa đủ?

Lỗi thường gặp là viết ràng buộc:

```sql
CREATE TABLE scores (
    learner_id BIGINT PRIMARY KEY,
    grade INTEGER CHECK (grade BETWEEN 0 AND 100)
);
```

Cột `grade` không có `NOT NULL`. Với `grade = NULL`, biểu thức `grade BETWEEN 0 AND 100` có giá trị **UNKNOWN** theo logic ba giá trị. Trong SQL, `CHECK` chỉ từ chối khi biểu thức là FALSE; nó **cho phép** TRUE và UNKNOWN.

Do đó:

| `grade` | Kết quả kiểm tra | Chấp nhận với DDL trên? |
|---:|---|---|
| 80 | TRUE | Có |
| -5 | FALSE | Không |
| 120 | FALSE | Không |
| `NULL` | UNKNOWN | Có |

Nếu kết quả bắt buộc phải tồn tại, cần:

```sql
CREATE TABLE final_scores (
    learner_id BIGINT PRIMARY KEY,
    grade INTEGER NOT NULL CHECK (grade BETWEEN 0 AND 100)
);
```

Quy tắc này cho thấy **tách riêng sự hiện diện và miền giá trị**. Ở backend, kiểm tra tương tự giúp tạo thông báo “Chưa nhập điểm” thay vì “Điểm nằm ngoài khoảng”; ở DB, cả hai ràng buộc bảo vệ trạng thái ngay cả khi yêu cầu đến từ đường ghi khác.

### 9.1. Kiểm tra có điều kiện giữa nhiều cột

Giả sử `status = 'GRADED'` thì bắt buộc có điểm. Cách viết sai:

```sql
CHECK (status <> 'GRADED' OR grade BETWEEN 0 AND 100)
```

Nếu `status = 'GRADED'` và `grade = NULL`, điều kiện trở thành `FALSE OR UNKNOWN = UNKNOWN` và `CHECK` vẫn chấp nhận.

Cách đúng hơn:

```sql
CREATE TABLE assessments (
    assessment_id BIGINT PRIMARY KEY,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('PENDING', 'GRADED')),
    grade INTEGER CHECK (grade BETWEEN 0 AND 100),
    CONSTRAINT ck_graded_must_have_grade
        CHECK (status <> 'GRADED' OR grade IS NOT NULL)
);
```

Cần thêm các quy tắc khác nếu `PENDING` không được có điểm, nếu trạng thái phải chuyển theo một trình tự, hoặc nếu đã chấm thì điểm không thể thay đổi. `CHECK` cùng hàng không tự bảo vệ mọi quy tắc **chuyển trạng thái theo lịch sử**.

## 10. Vì sao dữ liệu hợp lệ lúc gửi vẫn có thể sai lúc ghi?

Kiểm tra “trước khi ghi” đôi khi chỉ nói về **ảnh chụp trạng thái quá khứ**:

- Tên đăng nhập `an_nguyen` chưa trùng lúc ứng dụng kiểm tra, nhưng một request khác có thể ghi tên đó trước.
- Lớp học vẫn mở khi trang tải, nhưng quản trị viên đóng lớp trước thời điểm đăng ký.
- Mã học viên tồn tại khi backend kiểm tra, nhưng một giao dịch khác có thể thay đổi/xóa dữ liệu trước lúc ghi, tùy ràng buộc và đồng thời.
- Mức chiết khấu hợp lệ khi tính toán, nhưng chiến dịch đã kết thúc trước khi đơn hàng được xác nhận.

**Kiểm tra để thông báo sớm** vẫn có ích nhưng không phải quyết định cuối. DBMS phải giải quyết tính hợp lệ tại điểm ghi; ứng dụng phải xử lý kết quả từ DB, kể cả khi đã kiểm tra trước đó.

### 10.1. Ví dụ tên đăng nhập bị tranh chấp

Hai yêu cầu đều chạy:

```sql
SELECT 1 FROM learners WHERE username = 'mai_anh';
```

Cả hai cùng không thấy hàng nào. Nếu dựa vào kết quả đó rồi thêm:

```sql
INSERT INTO learners (username, display_name)
VALUES ('mai_anh', 'Mai Anh');
```

ràng buộc `UNIQUE(username)` mới bảo vệ cuối cùng: tối đa một giao dịch được commit với tên đó theo quy tắc DBMS. Request thua phải nhận và xử lý lỗi vi phạm duy nhất.

Không nên làm “kiểm tra trước rồi bỏ `UNIQUE` để cho nhanh”. Hai cách phục vụ mục đích khác nhau: kiểm tra trước giúp trải nghiệm người dùng; ràng buộc bảo vệ dữ liệu dưới cạnh tranh.

### 10.2. Lỗi từ DBMS là một phần của hợp đồng hệ thống

Backend nên phân biệt:

- **Lỗi đầu vào** do API kiểm tra trước: trả hướng dẫn sửa trường.
- **Xung đột dữ liệu** do `UNIQUE`/trạng thái: trả mã lỗi có thể hiểu và không lộ thông tin không cần thiết.
- **Thiếu bản ghi tham chiếu** do FK: giải thích đối tượng không tồn tại hoặc không còn khả dụng nếu có quyền xem.
- **Lỗi tranh chấp tạm thời**: thử lại giao dịch phù hợp, không thử vô hạn.
- **Lỗi hạ tầng**: giữ an toàn dữ liệu, theo dõi và trả thông báo không giả định thành công.

Trên PostgreSQL, có thể dùng **SQLSTATE** để phân loại lỗi ở backend: ví dụ `23505` là vi phạm unique, `23503` là vi phạm khóa ngoại, `23514` là vi phạm check và `23502` là vi phạm not-null. Các mã này **đặc thù PostgreSQL**; driver và DBMS khác có cơ chế/mã lỗi khác. Nên sử dụng mã máy đọc được, không parse nguyên văn thông điệp lỗi vì văn bản có thể đổi theo phiên bản/ngôn ngữ.

## 11. Bảo mật và phân quyền không phải việc của `CHECK`

Một bản ghi có thể thỏa mọi ràng buộc nhưng vẫn được ghi bởi **người không được phép**.

Ví dụ, `enrollments(learner_id=42, course_id=9)` có thể hợp lệ về khóa ngoại, sức chứa và tính duy nhất, nhưng người dùng đăng nhập `learner_id=5` không được tự ý đăng ký thay người khác nếu nghiệp vụ cấm.

Backend cần:

1. Xác thực người gọi.
2. Xác định danh tính và phạm vi (học viên, quản trị viên, giáo viên).
3. Kiểm tra quyền trên lớp học và hành động.
4. Chạy thao tác DB bằng tài khoản ứng dụng được cấp quyền tối thiểu.
5. Trả dữ liệu và lỗi theo đúng chính sách quyền truy cập.

Ở một số hệ, cơ chế **row-level security (RLS)** hoặc phân quyền theo role tại DB giúp bảo vệ thêm phạm vi hàng và đối tượng. Tuy nhiên, việc cấu hình RLS đúng đắn phức tạp và phụ thuộc DBMS; không nên giả định có RLS là có thể bỏ kiểm tra quyền nghiệp vụ ở API.

### 11.1. Dùng truy vấn có tham số

Đúng về nguyên tắc:

```python
# Pseudocode theo giao diện driver Python DB-API;
# placeholder cụ thể phụ thuộc driver.
cursor.execute(
    "SELECT learner_id FROM learners WHERE username = %s",
    (username_from_request,)
)
```

Không nên tự nối dữ liệu người dùng vào SQL:

```python
# KHÔNG nên: dễ tạo lỗ hổng SQL injection.
sql = "SELECT learner_id FROM learners WHERE username = '" + user_input + "'"
```

Kiểm tra độ dài hay định dạng ở ứng dụng **không thay thế** truy vấn có tham số. Ngược lại, tham số hóa bảo vệ cách truyền giá trị, nhưng không có nghĩa nghiệp vụ tự được xác thực.

### 11.2. Đừng trả nguyên thông báo ràng buộc cho người dùng

Thông điệp DB có thể chứa tên bảng, tên cột, giá trị xung đột hoặc chi tiết vận hành. Backend nên ánh xạ lỗi được nhận biết sang mã lỗi API và thông báo được thiết kế cho người dùng. Đồng thời, log nội bộ nên đủ để điều tra nhưng tránh đưa mật khẩu, token hoặc dữ liệu nhạy cảm vào nhật ký.

## 12. Khi bất biến vượt quá phạm vi một hàng

Ràng buộc khai báo rất mạnh, nhưng **không phải mọi quy tắc nghiệp vụ đều biểu diễn gọn bằng `CHECK`**.

### 12.1. Giới hạn số đăng ký theo lớp

Bất biến:

```text
Số đăng ký đang hoạt động của lớp <= sức chứa lớp
```

phụ thuộc nhiều hàng trong `enrollments` và một hàng `courses`. Ràng buộc `CHECK` thông thường trên `courses` không thể tự so sánh an toàn với mọi hàng bên bảng đăng ký.

Các hướng thiết kế có thể chọn:

- **Hàng đếm/giữ chỗ**: dùng `remaining_seats` và cập nhật có điều kiện dưới giao dịch, như ví dụ trên. Mọi đường thay đổi phải đi qua cùng logic.
- **Khóa hàng lớp rồi đếm**: giữ khóa trên hàng đại diện lớp, kiểm tra và thêm đăng ký trong transaction; tất cả thao tác cạnh tranh phải tuân cùng quy tắc khóa.
- **Stored procedure/trigger**: đưa logic đồng bộ số chỗ vào DB nếu nhiều bên ghi trực tiếp; cần kiểm tra vòng đời thêm, xóa, hủy, chuyển trạng thái.
- **Mức cô lập `SERIALIZABLE` và retry**: có thể giúp bảo vệ các quy tắc dựa trên điều kiện đọc/ghi khi transaction được thiết kế và thử lại đúng cách; không phải chỉ bật một tùy chọn rồi bỏ mọi kiểm tra.
- **Thiết kế đơn vị “ghế” riêng**: nếu phù hợp nghiệp vụ, mô hình mỗi suất bằng một hàng/slot riêng và dùng ràng buộc duy nhất để bảo vệ quyền chiếm chỗ.

Không có một đáp án duy nhất cho mọi hệ. Quan trọng là có **nguồn sự thật** rõ ràng, những con đường ghi được kiểm soát và cách chứng minh quy tắc vẫn đúng dưới đồng thời.

### 12.2. Quy tắc chuyển trạng thái

Với một đơn hàng, có thể đặt `CHECK (status IN ('NEW','PAID','CANCELED'))` để từ chối trạng thái ngoài danh sách. Nhưng quy tắc **“không được chuyển từ `CANCELED` sang `PAID`”** phụ thuộc trạng thái **trước và sau**. Ràng buộc cùng hàng đơn giản thường không diễn đạt lịch sử chuyển trạng thái đó.

Backend có thể dùng một thao tác cập nhật có điều kiện:

```sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = 42
  AND status = 'NEW'
RETURNING order_id;
```

Câu này cập nhật **0 hàng** nếu trạng thái không còn là `NEW`. Đây là dạng **compare-and-set** ở DB, an toàn hơn việc đọc trạng thái vào ứng dụng rồi cập nhật không điều kiện. Nếu còn nhiều đường ghi cập nhật trực tiếp, có thể cần giới hạn quyền hoặc cơ chế DB để mọi nơi tuân cùng luật.

### 12.3. Bất biến xuyên dịch vụ

Ví dụ “chỉ xác nhận đơn khi thanh toán đã thành công và kho đã giữ hàng” có thể trải trên DB bán hàng, dịch vụ thanh toán và dịch vụ kho. Một `FOREIGN KEY` trong DB bán hàng không kiểm chứng được trạng thái trong DB độc lập của dịch vụ khác.

Cần chọn kiến trúc điều phối phù hợp: state machine của nghiệp vụ, cơ chế saga/bù trừ, outbox, idempotency, sự kiện, kiểm tra lại và đối soát. Dữ liệu có thể **tạm thời chưa đồng nhất** giữa các dịch vụ nhưng phải có quy tắc trạng thái và hướng phục hồi rõ ràng.

## 13. Thay đổi ràng buộc trên hệ đang có dữ liệu

Thêm `NOT NULL`, `UNIQUE` hoặc FK sau khi ứng dụng đã chạy là một **schema migration**, không chỉ là sửa một dòng DDL.

### 13.1. Quy trình an toàn ở mức khái quát

1. **Xác định bất biến** từ yêu cầu nghiệp vụ. Ví dụ mọi `username` phải khác rỗng và duy nhất theo chuẩn chữ thường.
2. **Thống kê dữ liệu cũ**: đã có `NULL`, trùng hoặc bản ghi tham chiếu sai chưa?
3. **Xác định chính sách xử lý dữ liệu sai**: sửa có xác nhận, hợp nhất theo nghiệp vụ, lưu nhật ký đối soát; không tự xóa bản ghi chỉ để migration chạy.
4. **Cập nhật những đường ghi** để dữ liệu mới không tiếp tục tạo thêm lỗi.
5. **Làm sạch/backfill** dữ liệu hiện tại theo chính sách.
6. **Bổ sung ràng buộc tại DBMS**, cân nhắc lock, thời gian build index, migration online và khả năng tương thích phiên bản.
7. **Kiểm thử dưới tải và đồng thời**, gồm cả lỗi constraint, rollback và các luồng nhập dữ liệu.
8. **Giám sát sau triển khai**, có kế hoạch rollback/khôi phục và kiểm tra đối soát nếu cần.

### 13.2. Ví dụ phát hiện username bị trùng

```sql
-- PostgreSQL: tìm username trùng theo cách so sánh lower() được chọn.
SELECT lower(username) AS normalized_username,
       COUNT(*) AS duplicate_count
FROM learners
GROUP BY lower(username)
HAVING COUNT(*) > 1;
```

**Lưu ý:** ở DDL mẫu, `username` đã được giới hạn chữ thường và `UNIQUE` nên không thể tạo loại trùng này qua đường ghi hợp lệ. Truy vấn trên hữu ích khi xử lý **dữ liệu cũ trước lúc bổ sung ràng buộc** hoặc với những bảng chưa có quy tắc tương ứng. Hàm `lower` không giải quyết toàn bộ vấn đề chuẩn hóa Unicode/định danh quốc tế; chính sách tên đăng nhập phải được thống nhất trước.

### 13.3. Ví dụ phát hiện dữ liệu cần xử lý trước `NOT NULL`

```sql
SELECT COUNT(*) AS missing_names
FROM learners
WHERE display_name IS NULL
   OR char_length(btrim(display_name)) = 0;
```

Cách đọc kết quả phụ thuộc kiểu cột và cấu hình hiện tại. Nếu đã có `NOT NULL` và `CHECK`, số dòng vi phạm phải bằng 0 trong trạng thái hợp lệ. Nếu đây là hệ thống cũ chưa có ràng buộc, câu truy vấn giúp ước lượng khối lượng dữ liệu cần làm sạch.

### 13.4. Không nên tự ý “sửa” dữ liệu sai bằng giá trị giả

Thêm `DEFAULT 0` cho mọi điểm chưa nhập để qua `NOT NULL` có thể làm sai báo cáo. Xóa mọi bản ghi trùng để qua `UNIQUE` có thể làm mất lịch sử. Cần có quyết định nghiệp vụ về cách hợp nhất, phục hồi và ghi nhận dữ liệu bị thay đổi.

## 14. Sự khác nhau giữa các DBMS ảnh hưởng chiến lược

Tính năng SQL có tên giống nhau nhưng chi tiết khác nhau theo hệ quản trị:

| Chủ đề | Điều cần kiểm chứng trước khi triển khai |
|---|---|
| `CHECK` | Phiên bản DBMS có thực thi hay bỏ qua `CHECK`? Hàm/biểu thức nào được chấp nhận? |
| `UNIQUE` và `NULL` | Có cho phép nhiều `NULL` không? Có tính năng `NULLS NOT DISTINCT` hoặc cách thay thế không? |
| Chuỗi và collation | So sánh hoa/thường, dấu và khoảng trắng có làm thay đổi tính duy nhất không? |
| Khóa ngoại | Storage engine/cấu hình có hỗ trợ FK? Mặc định và hành vi `ON DELETE` thế nào? |
| Kiểu thời gian | Múi giờ, độ chính xác và chuyển đổi có phù hợp dữ liệu không? |
| Giao dịch và cô lập | Mặc định isolation level, xử lý deadlock và cách retry là gì? |
| Migration | Có hỗ trợ thêm ràng buộc/chỉ mục trực tuyến? Có chế độ xác minh ràng buộc trên dữ liệu cũ? |
| Trigger/procedure | Quy tắc chạy, quyền hạn, tác động tới hiệu năng và cách kiểm thử có gì khác? |

Ví dụ, SQLite yêu cầu bật kiểm tra khóa ngoại theo kết nối ở những cấu hình thông dụng (`PRAGMA foreign_keys = ON`); MySQL cần sử dụng engine hỗ trợ FK như InnoDB và chú ý phiên bản khi dùng `CHECK`; PostgreSQL có `NOT VALID` cho một số loại ràng buộc và khả năng xác minh sau; SQL Server có các cơ chế kiểm tra/trạng thái trusted constraint riêng.

Đó là những **điểm phải kiểm tra trên phiên bản đang chạy**, không phải lý do bỏ ràng buộc ở DB. Nếu kiến trúc thay DBMS, cần có bộ kiểm thử tính toàn vẹn độc lập với mã nguồn ứng dụng.

## 15. Thiết kế kiểm thử để chứng minh bất biến

Một bộ kiểm thử tốt phải tạo **đầu vào sai** và **tình huống đồng thời**, không chỉ kiểm thử một yêu cầu thành công.

| Tình huống | Kết quả cần có |
|---|---|
| Tạo học viên không có tên | DB từ chối bởi `NOT NULL` hoặc `CHECK`, backend giải thích phù hợp |
| Tạo hai học viên cùng username | Ít nhất một yêu cầu bị từ chối do duy nhất, kể cả khi gửi đồng thời |
| Đăng ký cho lớp không tồn tại | FK ngăn trạng thái tham chiếu sai |
| Đăng ký cùng học viên–lớp hai lần | Khóa chính cặp ID ngăn hàng trùng |
| Hai học viên tranh một ghế | Tối đa một đăng ký được nhận nếu còn một chỗ |
| Thêm đăng ký rồi bước giữ chỗ thất bại | Không còn đăng ký “mồ côi nghiệp vụ”; toàn giao dịch rollback |
| Số chỗ định đặt thành -1 | `CHECK` từ chối |
| Ghi `NULL` vào cột bắt buộc | `NOT NULL` từ chối |
| Sử dụng quyền API của người khác | Backend từ chối, dù ID tham chiếu hợp lệ |
| Gửi lại cùng yêu cầu sau timeout | Không tạo hai đăng ký/ghi trùng nghiệp vụ |
| Import dữ liệu sai qua đường công cụ được cấp quyền | DB vẫn từ chối các vi phạm có constraint |
| Gọi dịch vụ email lỗi sau commit | Đăng ký vẫn có trạng thái chính xác; quy trình retry/thông báo được thiết kế |

### 15.1. Kiểm thử từ phía DB, không chỉ qua API

Nếu chỉ kiểm thử API, có thể nhầm rằng “hệ thống an toàn” khi thực tế ứng dụng đang tự kiểm tra mà DB không có constraint. Hãy kiểm thử ở database thử nghiệm bằng câu SQL cố ý vi phạm.

Ví dụ với bảng `courses` ở mục 5:

```sql
-- Phải thất bại do capacity <= 0:
INSERT INTO courses
    (course_code, title, capacity, remaining_seats)
VALUES ('BAD-ZERO', 'Lớp không hợp lệ', 0, 0);

-- Phải thất bại vì remaining_seats > capacity:
INSERT INTO courses
    (course_code, title, capacity, remaining_seats)
VALUES ('BAD-OVER', 'Lớp không hợp lệ', 10, 11);
```

Nên chạy các lệnh kiểm thử lỗi tách riêng trong môi trường thử nghiệm. Trong PostgreSQL, một lỗi bên trong transaction có thể khiến transaction chuyển sang trạng thái phải `ROLLBACK` trước khi tiếp tục.

### 15.2. Kiểm thử đồng thời cần phát sinh yêu cầu thật sự song song

Bài kiểm thử “gửi yêu cầu An, đợi xong, rồi gửi yêu cầu Bình” chưa cho thấy lỗi race condition. Cần phát sinh nhiều request gần như đồng thời nhằm vào khóa học còn một chỗ, rồi đối chiếu:

- Số yêu cầu được xác nhận thành công.
- Số hàng trong `enrollments` của lớp.
- Giá trị `remaining_seats`.
- Ràng buộc `remaining_seats >= 0`.
- Trạng thái sau khi retry, timeout hoặc rollback.

Chỉ kiểm tra UI hiện “0 chỗ” là chưa đủ: phải kiểm tra cả dữ liệu cuối cùng.

### 15.3. Kiểm thử khi migration và vận hành

Trong quá trình thay đổi ứng dụng, một phiên bản cũ của backend có thể còn hoạt động trong lúc phiên bản mới triển khai. Cần kiểm tra tính tương thích schema, đường ghi cũ và mới, cũng như cách ràng buộc DB từ chối dữ liệu không còn hợp lệ.

Nếu ứng dụng liên tục gặp lỗi constraint sau khi triển khai, đó có thể là chỉ báo rằng hợp đồng dữ liệu giữa các phiên bản không thống nhất; không nên “giải quyết” bằng cách vô hiệu ràng buộc mà không hiểu nguyên nhân.

## 16. Các sai lầm thường gặp

**“Giao diện đã cấm nhập sai nên DB không cần constraint.”** Người dùng và các chương trình khác vẫn có thể gọi API; backend nền hoặc import có thể ghi dữ liệu không đi qua giao diện.

**“Backend SELECT trước nên chắc chắn không trùng.”** Kết quả SELECT có thể cũ khi hai giao dịch đồng thời ghi. Cần `UNIQUE` hoặc biện pháp DB bảo vệ điểm ghi.

**“NOT NULL nghĩa là không thể nhập chuỗi rỗng.”** Trong PostgreSQL, `''` và `'   '` không phải `NULL`. Cần quy tắc độ dài/nội dung riêng.

**“CHECK sẽ chặn NULL vì biểu thức có so sánh.”** Theo 3VL, so sánh với NULL thường ra UNKNOWN và `CHECK` cho phép UNKNOWN. Cần thêm `NOT NULL` hoặc `IS NOT NULL` khi phù hợp.

**“FOREIGN KEY có nghĩa người dùng được phép dùng bản ghi tham chiếu.”** FK chỉ bảo vệ tính tham chiếu; quyền truy cập là vấn đề khác.

**“Đặt transaction là tự tránh mọi race condition.”** Giao dịch cung cấp tính nguyên tử và mức cô lập cụ thể. Phải kiểm tra điều kiện cạnh tranh, dùng ghi nguyên tử/khóa/serializable phù hợp và xử lý xung đột.

**“Tất cả bất biến nên viết bằng trigger.”** Trigger có thể hữu ích cho quy tắc khó diễn đạt bằng constraint, nhưng làm logic khó quan sát, có chi phí và cần kiểm thử kỹ; ưu tiên constraint khai báo khi đủ và dùng trigger có chủ đích.

**“Cơ sở dữ liệu bảo đảm mọi thứ nên backend không cần kiểm tra.”** DB không tự hiểu trải nghiệm người dùng, phân quyền nghiệp vụ, chính sách từ dịch vụ ngoài hay cách hiển thị lỗi.

**“Khi DB từ chối thao tác, cứ trả nguyên lỗi SQL cho trình duyệt.”** Có thể làm lộ thông tin nội bộ và gây trải nghiệm khó hiểu. Backend cần ánh xạ lỗi theo mã và chính sách.

**“Có giao dịch DB thì việc gửi email/thanh toán cũng rollback theo.”** Tác động bên ngoài DB thường nằm ngoài transaction; cần điều phối, idempotency và cơ chế bù trừ/phục hồi riêng.

## 17. Tự luyện tập

### Bài 1. Chọn lớp trách nhiệm

Một biểu mẫu yêu cầu tên học viên dài tối đa 120 ký tự, không rỗng. **Lớp nào nên kiểm tra và vì sao?**

*Gợi ý đáp án:* Giao diện kiểm tra để báo sớm; backend kiểm tra lại đầu vào từ mọi client; DB có `VARCHAR(120) NOT NULL` và kiểm tra không chỉ khoảng trắng theo DBMS. Mỗi lớp có mục đích khác nhau.

### Bài 2. Lỗi đăng ký trùng

Hai request đều `SELECT` và thấy chưa có đăng ký của học viên 10 trong lớp 20. Cả hai sau đó `INSERT`. **Điều gì phải bảo vệ dữ liệu cuối cùng?**

*Gợi ý đáp án:* Khóa chính kết hợp hoặc `UNIQUE (learner_id, course_id)` trong DB. Một trong hai thao tác ghi phải bị từ chối hoặc được xử lý idempotent phù hợp, không dựa vào câu `SELECT` chạy trước.

### Bài 3. Sức chứa lớp học

Lớp chỉ còn một chỗ, hai học viên khác nhau đăng ký đồng thời. **Vì sao `PRIMARY KEY (learner_id, course_id)` chưa đủ?**

*Gợi ý đáp án:* Hai cặp khóa khác nhau đều hợp lệ về unique, nhưng cùng có thể vượt tổng số chỗ. Cần giữ chỗ nguyên tử trên nguồn tài nguyên chung, transaction và bảo vệ tất cả đường ghi.

### Bài 4. CHECK và NULL

Với `grade INTEGER CHECK (grade BETWEEN 0 AND 100)`, giá trị `NULL` có bị từ chối không?

*Đáp án:* Không, nếu không có `NOT NULL`, vì biểu thức CHECK cho UNKNOWN và SQL CHECK chấp nhận UNKNOWN. Muốn bắt buộc có điểm, thêm `NOT NULL`.

### Bài 5. Một trạng thái đã hủy

Một đơn có `status = 'CANCELED'`. Ứng dụng không muốn đơn có thể chuyển thẳng sang `PAID`. **Vì sao `CHECK (status IN (...))` chưa đủ?**

*Gợi ý đáp án:* CHECK chỉ kiểm tra giá trị trạng thái hiện tại nằm trong tập hợp, không biết lịch sử chuyển trạng thái. Có thể dùng `UPDATE ... WHERE status = 'NEW'` và kiểm tra số dòng; nếu nhiều đường ghi cần khóa chặt quy tắc trong API/thủ tục hoặc cơ chế DB phù hợp.

### Bài 6. Dữ liệu cũ có username trùng

Bạn muốn thêm `UNIQUE(username)` nhưng phát hiện nhiều hàng trùng. **Có nên xóa mọi hàng trùng rồi chạy migration không?**

*Đáp án:* Không tự ý. Cần xác định chính sách hợp nhất/đổi tên theo nghiệp vụ, kiểm kê tham chiếu FK, kiểm soát đường ghi và thực hiện migration có đối soát cùng backup/restore phù hợp.

### Bài 7. Thư xác nhận trước COMMIT

Backend gửi email “Đăng ký thành công”, sau đó câu `INSERT` chi tiết thất bại khiến transaction rollback. **Bất biến nào bị vi phạm?**

*Gợi ý đáp án:* Người dùng được thông báo thành công khi thực tế đăng ký chưa được commit. Email là tác động ngoài transaction DB; nên điều phối sau commit hoặc dùng outbox/cơ chế gửi đáng tin cậy, đồng thời xử lý gửi lặp.

### Bài 8. Xử lý lỗi từ database

PostgreSQL trả SQLSTATE `23505` khi tạo username trùng. **Backend nên làm gì?**

*Gợi ý đáp án:* Nhận diện lỗi ràng buộc, rollback nếu transaction đang ở trạng thái lỗi, trả phản hồi xung đột phù hợp với chính sách (ví dụ mã HTTP 409 nếu là API REST), tránh trả nguyên thông báo SQL chứa tên bảng/giá trị không được phép tiết lộ.

### Bài 9. Có thể bỏ `FOREIGN KEY` để tăng tốc không?

Một đội muốn bỏ FK giữa `enrollments` và `learners` vì backend đã kiểm tra trước. **Rủi ro là gì?**

*Gợi ý đáp án:* Đường ghi khác và tình huống đồng thời có thể tạo tham chiếu không tồn tại. Muốn thay đổi FK vì lý do kỹ thuật cần đo hiệu năng, kiểm tra toàn bộ hợp đồng dữ liệu và có cơ chế thay thế đủ mạnh; không nên bỏ chỉ vì đã có một câu kiểm tra ở backend.

### Bài 10. Thiết kế điểm thi

Điểm có thể chưa nhập khi bài thi chưa chấm. Khi `status = 'GRADED'` thì bắt buộc có điểm trong khoảng 0–100. **Hãy viết ràng buộc.**

*Đáp án tham khảo (PostgreSQL):*

```sql
status VARCHAR(12) NOT NULL
    CHECK (status IN ('PENDING', 'GRADED')),
grade INTEGER
    CHECK (grade BETWEEN 0 AND 100),
CHECK (status <> 'GRADED' OR grade IS NOT NULL)
```

Ba mệnh đề kiểm tra ba điều: trạng thái được công nhận, điểm nằm trong miền nếu có, và đã chấm thì không được thiếu điểm.

## 18. Ghi nhớ

- **Kiểm tra ở ứng dụng** giúp người dùng hiểu lỗi, xác thực/ủy quyền và thực hiện quy tắc nghiệp vụ theo ngữ cảnh; **bảo đảm ở DB** giữ cho trạng thái lưu trữ không vi phạm những bất biến có thể cưỡng chế.
- Khi có thể, đặt **`NOT NULL`, `PRIMARY KEY`, `UNIQUE`, `CHECK`, `FOREIGN KEY`** tại DBMS để mọi đường ghi chịu chung quy tắc.
- Kiểm tra trước rồi ghi sau **không an toàn dưới cạnh tranh** nếu thiếu ghi nguyên tử, khóa hoặc mức cô lập phù hợp.
- **Giao dịch** bảo vệ tính nguyên tử; muốn bảo vệ bất biến xuyên hàng/bảng, cần thiết kế mọi bước ghi và tất cả con đường cập nhật nhất quán.
- **`CHECK` cho phép UNKNOWN**; muốn cấm `NULL` phải dùng `NOT NULL` hoặc biểu thức kiểm tra sự hiện diện phù hợp.
- **Khóa ngoại và ràng buộc duy nhất** bảo vệ cấu trúc dữ liệu, nhưng không thay thế kiểm tra quyền, điều kiện nghiệp vụ hoặc bảo đảm xuyên dịch vụ.
- Phân loại lỗi constraint, xử lý retry/idempotency, kiểm thử đồng thời và migration có đối soát là một phần của thiết kế toàn vẹn, không phải công việc phụ sau khi viết DDL.

Phân chia trách nhiệm đúng không phải chọn **ứng dụng hoặc cơ sở dữ liệu**. Đó là thiết kế một hệ thống trong đó ứng dụng đem lại trải nghiệm và quy tắc nghiệp vụ rõ ràng, còn cơ sở dữ liệu đóng vai trò lớp bảo vệ đáng tin cậy cho những bất biến mà nó có thể kiểm soát.
