# Database, catalog và schema: cách tổ chức tên và khác biệt hệ quản trị

> **Chương:** Đối tượng lược đồ  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một nhóm phát triển quản lý nền tảng học trực tuyến có các bảng `students`, `courses` và `enrollments`. Khi thêm hệ thống báo cáo, họ muốn có một đối tượng cũng tên `students` nhưng chỉ hiển thị vài cột. Liệu hai đối tượng có thể cùng tồn tại? Tên `learning.academy.students` nghĩa là gì? Có phải `database`, `catalog` và `schema` là ba tên gọi khác nhau của cùng một thứ?

Câu trả lời phụ thuộc vào **hệ quản trị cơ sở dữ liệu (DBMS)**. Trong một số hệ, `schema` là không gian tên nằm **bên trong database**. Trong hệ khác, `CREATE SCHEMA` gần như đồng nghĩa `CREATE DATABASE`. Thuật ngữ **catalog** lại có thể chỉ **cấp tổ chức tên theo SQL** hoặc **các bảng siêu dữ liệu hệ thống**, tùy ngữ cảnh.

Bài học này giúp bạn hiểu **phạm vi đặt tên của đối tượng SQL**, tránh nhầm lược đồ logic với một namespace, và đọc đúng tên bảng khi làm việc với PostgreSQL, MySQL, SQL Server, Oracle Database hoặc SQLite. Kiến thức liên hệ trực tiếp với tổ chức bảng, khóa và ràng buộc, SQL cơ bản, truy cập đồng thời, chỉ mục, phân quyền và tích hợp dữ liệu trong mô-đun **DATABASE_FUNDAMENTALS**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **database**, **catalog**, **schema** ở mức khái niệm và trong các DBMS phổ biến.
2. Giải thích tên đối tượng được phân giải theo **namespace** và tại sao các đối tượng cùng tên có thể tồn tại ở phạm vi khác nhau.
3. Tạo nhiều schema trong một database PostgreSQL; tạo bảng, khóa ngoại và view bằng **tên được định danh đầy đủ**.
4. Sử dụng `current_database()`, `current_schema()`, `search_path` và `information_schema` để nhận biết đối tượng được truy cập.
5. Nhận ra khác biệt giữa cách đặt tên của **PostgreSQL**, **MySQL**, **SQL Server**, **Oracle Database** và **SQLite**.
6. Giải thích vì sao schema là **công cụ tổ chức và phân quyền**, nhưng không tự thay thế cô lập dữ liệu, bảo mật hoặc thiết kế vật lý.
7. Chọn chiến lược đặt tên và phân chia namespace phù hợp với ứng dụng, báo cáo và quá trình thay đổi lược đồ.

## 1. Ba khái niệm cần tách bạch

### 1.1. Database: phạm vi dữ liệu được DBMS quản lý

**Database (cơ sở dữ liệu)** thường là một tập hợp các đối tượng lưu trữ và dữ liệu được DBMS quản lý trong một phạm vi nhất định. Database có thể chứa bảng, view, chỉ mục và nhiều đối tượng khác; chi tiết về phạm vi giao dịch, quyền và cách truy cập phụ thuộc sản phẩm.

Ví dụ trên PostgreSQL:

```text
PostgreSQL server / cluster
├── learning_db
│   ├── academy schema
│   └── reporting schema
└── maintenance_db
```

`learning_db` và `maintenance_db` là hai database trong cùng một **PostgreSQL cluster** (một cụm cài đặt có những tài nguyên dùng chung như vai trò toàn cluster). Mỗi database lại có các schema riêng.

**Lưu ý:** trong PostgreSQL, một kết nối làm việc với **một database tại một thời điểm**. Các truy vấn SQL thông thường không thể trực tiếp nối bảng giữa hai database PostgreSQL bằng cách viết `other_db.schema.table`; muốn truy cập liên database cần cơ chế riêng hoặc kết nối khác.

### 1.2. Schema: không gian tên và nhóm đối tượng

Trong nhiều hệ quan hệ, **schema** là một **không gian tên (namespace)**: nơi chứa tên bảng, view, hàm và các đối tượng khác.

Ví dụ cùng trong `learning_db`:

```text
academy.students
academy.courses
academy.enrollments

reporting.students
reporting.student_courses
```

Hai đối tượng `academy.students` và `reporting.students` có thể cùng tồn tại vì **tên đầy đủ khác nhau**. Nhưng đó không có nghĩa chúng là cùng một bảng, có dữ liệu giống nhau hoặc sẽ tự đồng bộ.

Schema cũng thường là **ranh giới tổ chức và phân quyền**: nhóm phát triển có thể cho dịch vụ phân tích đọc các view trong `reporting` mà không cấp toàn bộ quyền trên bảng nghiệp vụ thuộc `academy`.

### 1.3. Catalog: thuật ngữ có nhiều nghĩa

Trong **mô hình định danh của tiêu chuẩn SQL**, một đối tượng có thể được mô tả bằng cấu trúc:

```text
catalog.schema.object
```

**Catalog** ở đây là một cấp tổ chức nằm phía trên schema. Tuy nhiên, không phải DBMS nào cũng cho phép gõ chính xác cấu trúc ba thành phần đó khi truy cập bảng.

Ngoài ra, từ **system catalog** thường chỉ tập siêu dữ liệu do DBMS quản lý, ví dụ những bảng mô tả bảng, cột, khóa, kiểu dữ liệu hoặc chủ sở hữu. Trong PostgreSQL, schema `pg_catalog` là nơi chứa rất nhiều đối tượng siêu dữ liệu hệ thống.

**Phân biệt hai cách dùng:**

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Catalog trong tên SQL** | Phạm vi tên ở phía trên schema trong mô hình phân cấp | Trường `table_catalog` của `information_schema.tables` |
| **System catalog / metadata catalog** | Các bảng/view mô tả cấu trúc và đối tượng được DBMS quản lý | `pg_catalog.pg_class`, `pg_catalog.pg_namespace` ở PostgreSQL |
| **Schema tên `pg_catalog`** | Một schema **có tên là pg_catalog**, chứa nhiều đối tượng hệ thống | `pg_catalog.pg_namespace` |

Do đó, nhìn thấy chữ `catalog` không đủ để suy ra đang nói về **một database khác** hay **một hệ thống quản lý metadata**.

## 2. Cấp tổ chức tên và mô hình logic

Một cách hiểu khái quát, **theo ký pháp SQL nhiều cấp**, là:

```mermaid
flowchart TD
    C["Catalog / phạm vi catalog"]
    C --> S1["Schema academy"]
    C --> S2["Schema reporting"]
    S1 --> T1["students: table"]
    S1 --> T2["courses: table"]
    S1 --> T3["enrollments: table"]
    S2 --> V1["students: view"]
    S2 --> V2["student_courses: view"]
```

Sơ đồ trên là **mô hình tổ chức tên**, không khẳng định mọi DBMS đều thực hiện đúng ba cấp trong câu lệnh `SELECT`.

### Các tầng khác nhau cần tránh nhầm

| Tầng | Câu hỏi đặt ra | Ví dụ |
|---|---|---|
| **Server / instance / cluster** | Một tiến trình/cụm quản trị DBMS phục vụ những database nào? | Một PostgreSQL cluster |
| **Database** | Kết nối đang làm việc với cơ sở dữ liệu nào? | `learning_db` |
| **Catalog theo ngữ cảnh SQL** | Tên thuộc phạm vi catalog nào? | `table_catalog = 'learning_db'` trên PostgreSQL |
| **Schema** | Đối tượng thuộc namespace nào trong database? | `academy` |
| **Object** | Đang nói tới bảng, view hoặc đối tượng nào? | `students` |
| **Column** | Đang truy cập thuộc tính nào của bảng/view? | `student_code` |

Một **schema được đặt tên** không đồng nghĩa với **lược đồ logic** theo nghĩa toàn bộ thiết kế cấu trúc dữ liệu. Khi nói “thiết kế schema cơ sở dữ liệu”, người ta có thể đang nói đến tất cả bảng, quan hệ, khóa và ràng buộc. Khi viết `CREATE SCHEMA academy`, ta đang **tạo namespace có tên `academy`** trong DBMS hỗ trợ cách tổ chức đó.

### Ví dụ cùng tên nhưng khác đối tượng

```text
academy.students         -- bảng ghi dữ liệu học viên nguồn
reporting.students       -- view hiển thị học viên phục vụ báo cáo
```

Một câu `SELECT * FROM students` **không đủ rõ** nếu cả hai cùng tồn tại và tên được tìm theo nhiều schema. DBMS sẽ dùng **ngữ cảnh phân giải tên** như schema mặc định, đường dẫn tìm kiếm hoặc người dùng hiện hành.

Một câu `SELECT * FROM academy.students` thể hiện ý định rõ hơn đối với PostgreSQL.

## 3. Ví dụ thực hành PostgreSQL: một database, hai schema

Giả sử đã **kết nối vào database `learning_db`** và tài khoản có quyền tạo schema, bảng và view. Các ví dụ trong phần này được thiết kế cho một cơ sở dữ liệu thử nghiệm mới; không chạy nguyên văn trên hệ thống đang có đối tượng trùng tên.

### 3.1. Tạo hai schema

```sql
CREATE SCHEMA academy;
CREATE SCHEMA reporting;
```

Hai lệnh tạo **namespace**, chưa tạo bảng `students` hoặc bất cứ dữ liệu học viên nào.

### 3.2. Định nghĩa bảng nghiệp vụ trong academy

```sql
CREATE TABLE academy.students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_code VARCHAR(24) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL
              CHECK (BTRIM(full_name) <> ''),
    joined_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE academy.courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_code VARCHAR(24) NOT NULL UNIQUE,
    title VARCHAR(150) NOT NULL
);

CREATE TABLE academy.enrollments (
    student_id BIGINT NOT NULL
        REFERENCES academy.students(student_id),
    course_id BIGINT NOT NULL
        REFERENCES academy.courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, course_id)
);
```

Điểm đáng chú ý:

- `academy.students` là bảng ở schema `academy`.
- `academy.courses` và `academy.enrollments` cũng thuộc schema đó.
- Khóa ngoại tham chiếu **tên đầy đủ** của bảng đích.
- `PRIMARY KEY`, `UNIQUE`, `CHECK` và `NOT NULL` được DBMS kiểm tra theo quy tắc của từng loại ràng buộc.
- `course_code` là mã khóa học, không phải tên schema; `student_code` là mã học viên, không phải tên database.

Ở đây, **schema phân nhóm đối tượng**, còn khóa và ràng buộc bảo vệ dữ liệu trong/giữa bảng. Hai khái niệm không thay thế nhau.

### 3.3. Thêm dữ liệu mẫu

```sql
INSERT INTO academy.students (student_code, full_name)
VALUES
    ('HV001', 'An'),
    ('HV002', 'Bình');

INSERT INTO academy.courses (course_code, title)
VALUES
    ('SQL101', 'SQL căn bản'),
    ('DB201', 'Thiết kế dữ liệu');

INSERT INTO academy.enrollments (student_id, course_id)
SELECT s.student_id, c.course_id
FROM academy.students AS s
CROSS JOIN academy.courses AS c
WHERE s.student_code = 'HV001'
  AND c.course_code = 'SQL101';
```

Câu `INSERT ... SELECT` lấy định danh kỹ thuật từ bảng, không dựa vào giả định rằng `student_id` luôn bắt đầu từ 1 hoặc tăng không có khoảng trống.

### 3.4. Tạo view ở schema reporting

```sql
CREATE VIEW reporting.student_courses AS
SELECT
    s.student_code,
    s.full_name,
    c.course_code,
    c.title,
    e.enrolled_at
FROM academy.enrollments AS e
JOIN academy.students AS s
    ON s.student_id = e.student_id
JOIN academy.courses AS c
    ON c.course_id = e.course_id;
```

Truy vấn:

```sql
SELECT student_code, full_name, course_code, title
FROM reporting.student_courses
ORDER BY student_code, course_code;
```

Với dữ liệu mẫu, kết quả có một hàng: **HV001 — An — SQL101 — SQL căn bản**.

`reporting.student_courses` là **view**, không phải một bản sao bảng `academy.enrollments` trong ví dụ này. View thông thường lưu **định nghĩa truy vấn**, còn kết quả được tạo khi đọc theo cơ chế DBMS.

### 3.5. Tạo hai đối tượng cùng tên trong hai schema

Chúng ta có thể tạo một view trong `reporting` cũng tên `students`:

```sql
CREATE VIEW reporting.students AS
SELECT student_id, student_code, full_name
FROM academy.students;
```

Bây giờ hai tên sau cùng hợp lệ:

```sql
SELECT student_code, full_name
FROM academy.students;

SELECT student_code, full_name
FROM reporting.students;
```

Kết quả những cột chọn ở ví dụ này có thể giống nhau, nhưng đối tượng thực thi khác nhau: một bên là **bảng nguồn**, bên kia là **view**. Điều đó cho phép cùng tên đơn giản `students` tồn tại trong hai schema.

**Không suy rằng hai đối tượng cùng tên phải cùng kiểu hoặc cùng dữ liệu.** Nếu view có bộ lọc, các hàng trả về cũng có thể khác bảng nguồn.

## 4. Tên đầy đủ, tên ngắn và search_path trong PostgreSQL

### 4.1. Tên được chỉ rõ schema

Trong PostgreSQL, hai thành phần thường dùng để tham chiếu bảng là:

```text
schema_name.table_name
```

Ví dụ:

```sql
SELECT *
FROM academy.students;
```

Cách viết này xác định rõ đối tượng ngay cả khi kết nối có nhiều schema trong đường dẫn tìm kiếm.

### 4.2. search_path: DBMS tìm tên ngắn ở đâu?

Với PostgreSQL, lệnh `SHOW search_path` cho biết cấu hình đường dẫn tìm schema của phiên hiện tại:

```sql
SHOW search_path;

SELECT
    current_database() AS database_name,
    current_schema() AS current_schema_name;
```

`current_database()` cho biết **database hiện tại**. `current_schema()` cho biết schema đầu tiên thích hợp trong đường dẫn tìm kiếm cho việc tạo/tra cứu tên không chỉ rõ schema theo ngữ cảnh PostgreSQL; **nó không phải tên tất cả schema có thể truy cập**.

Giả sử một phiên được phép tìm trong `reporting` và `academy`:

```sql
SET search_path TO reporting, academy;

SELECT student_code, full_name
FROM students;
-- 'students' được phân giải tới reporting.students trong ví dụ.
```

Nếu đổi thứ tự:

```sql
SET search_path TO academy, reporting;

SELECT student_code, full_name
FROM students;
-- 'students' được phân giải tới academy.students trong ví dụ.

RESET search_path;
```

Kết quả lựa chọn đối tượng phụ thuộc **thứ tự schema** và việc đối tượng thích hợp tồn tại/được tìm thấy trong phạm vi phân giải tên.

**Lưu ý an toàn:** thay đổi `search_path` không phải cơ chế cấp quyền. Hơn nữa, đưa schema mà người dùng không tin cậy có thể tạo đối tượng vào đường tìm kiếm có thể gây rủi ro đối với việc phân giải tên bảng, hàm hoặc toán tử. Trong mã ứng dụng và di chuyển lược đồ, ưu tiên **tên đã chỉ rõ schema** cho đối tượng quan trọng; không trông chờ cấu hình `search_path` ngầm định.

### 4.3. Tên gồm ba thành phần có phải luôn dùng được?

Trong SQL chuẩn, một tên ba thành phần có thể mang nghĩa `catalog.schema.object`. **Trên PostgreSQL**, truy vấn bảng ở database khác bằng `other_database.academy.students` **không được hỗ trợ như truy cập liên database thông thường**.

Ví dụ sau chỉ để chỉ ra cú pháp **không nên dùng như đường truy cập liên database PostgreSQL**:

```sql
-- KHÔNG DÙNG để truy vấn sang database khác trên PostgreSQL:
-- SELECT * FROM other_database.academy.students;
```

Nếu cần dữ liệu từ database khác, chọn giải pháp rõ ràng như **kết nối khác**, **foreign data wrapper (FDW)** hoặc tiện ích **dblink** khi phù hợp với phiên bản, quyền và kiến trúc. Không nên giả định mọi sản phẩm hiểu `database.schema.table` giống nhau.

## 5. Đặt tên, dấu nháy và phân biệt chữ hoa–thường

Trong SQL, tên đối tượng như `students`, `academy` hoặc `student_code` được gọi là **identifier (định danh)**. Chúng khác với dữ liệu chuỗi như `'HV001'`.

### 5.1. PostgreSQL gập tên không trích dẫn thành chữ thường

Các câu lệnh sau tạo/truy vấn cùng tên `academy.students` nếu không có đối tượng trùng:

```sql
SELECT student_code FROM academy.students;
SELECT student_code FROM ACADEMY.STUDENTS;
```

PostgreSQL chuyển định danh **không đặt trong dấu nháy kép** về chữ thường khi phân giải. Tuy nhiên, dấu nháy kép giữ đúng chữ hoa/chữ thường:

```sql
-- Giả sử ai đó tạo đối tượng có tên chính xác "Students":
CREATE TABLE academy."Students" (
    demo_id INTEGER PRIMARY KEY
);

-- Đây là hai đối tượng KHÁC NHAU:
SELECT student_code FROM academy.students;
SELECT demo_id FROM academy."Students";
```

`academy.students` và `academy."Students"` là hai tên khác nhau trên PostgreSQL. Nếu tạo đối tượng với chữ hoa hoặc khoảng trắng có trích dẫn, truy vấn về sau thường phải dùng đúng dấu nháy và cách viết đó.

### 5.2. Nháy đơn khác nháy kép

| Cách viết | Ý nghĩa thông thường |
|---|---|
| `'HV001'` | Giá trị chuỗi văn bản |
| `"Students"` | Định danh có trích dẫn, giữ nguyên cách viết |
| `academy.students` | Tên schema và tên đối tượng không trích dẫn |
| `academy."Students"` | Schema không trích dẫn, bảng có tên chính xác `Students` |

Không dùng nháy đơn để chỉ tên bảng trong cú pháp SQL thông thường. MySQL thường dùng **backtick** cho identifier, còn SQL Server có thể dùng **ngoặc vuông** hoặc dấu nháy kép tùy cấu hình. Cú pháp trích dẫn là một trong những khác biệt gây lỗi khi chuyển SQL giữa các DBMS.

### 5.3. Quy ước đặt tên nên dễ đoán

Với PostgreSQL, quy ước thực dụng là:

- Tên bảng/schema/cột dùng **chữ thường và gạch dưới**, ví dụ `academy`, `student_profiles`, `created_at`.
- Tránh từ khóa SQL không cần thiết trong tên đối tượng.
- Dùng tên thể hiện **phạm vi nghiệp vụ** rõ ràng.
- Dùng một quy ước nhất quán cho danh từ số ít hoặc số nhiều.
- Khi cần truy vấn đối tượng quan trọng, ghi tên có schema, chẳng hạn `academy.students`.

Quy ước đặt tên tốt giúp giảm lỗi và hỗ trợ review/di chuyển lược đồ; nó không thay thế khóa, ràng buộc hay phân quyền.

## 6. Khám phá database và schema bằng metadata

Hệ quản trị cung cấp những nguồn thông tin về đối tượng đã tồn tại. Điều này hữu ích khi bạn chưa biết bảng nằm trong schema nào, view có tên gì hoặc quyền hiện tại cho phép nhìn thấy đối tượng nào.

### 6.1. INFORMATION_SCHEMA: lớp siêu dữ liệu theo SQL

Nhiều DBMS có **`information_schema`** với các view mô tả bảng, cột hoặc constraint theo mô hình SQL.

Ví dụ PostgreSQL:

```sql
SELECT
    table_catalog,
    table_schema,
    table_name,
    table_type
FROM information_schema.tables
WHERE table_schema IN ('academy', 'reporting')
ORDER BY table_schema, table_name;
```

Những trường thường gặp:

- `table_catalog`: tên catalog theo cách DBMS biểu diễn; ở PostgreSQL thường là **database hiện tại**.
- `table_schema`: tên schema chứa bảng/view.
- `table_name`: tên đối tượng.
- `table_type`: loại đối tượng trong khuôn khổ view đó, ví dụ bảng cơ sở hoặc view.

`information_schema` thường giới hạn những đối tượng người dùng **được phép nhìn thấy**; danh sách trả về có thể khác theo tài khoản và DBMS. Nó cũng không bao phủ mọi chi tiết đặc thù của từng sản phẩm.

### 6.2. Xem danh sách schema

```sql
SELECT
    schema_name,
    schema_owner
FROM information_schema.schemata
WHERE schema_name IN ('academy', 'reporting')
ORDER BY schema_name;
```

Ở PostgreSQL, `information_schema.schemata` cho biết các schema phù hợp với phạm vi/khả năng quan sát của phiên. Đây là nguồn giúp khám phá **namespace**, không phải lệnh tạo hay xóa đối tượng.

### 6.3. System catalog riêng của PostgreSQL

PostgreSQL còn có các bảng và view trong schema `pg_catalog`:

```sql
SELECT nspname AS schema_name
FROM pg_catalog.pg_namespace
WHERE nspname IN ('academy', 'reporting')
ORDER BY nspname;
```

Ở đây:

- `pg_catalog` là **tên một schema hệ thống**.
- `pg_namespace` là **bảng catalog** mô tả các namespace.
- `nspname` là thuộc tính tên schema trong bảng siêu dữ liệu đó.

Các catalog đặc thù sản phẩm có thể cung cấp chi tiết sâu hơn `information_schema`, nhưng phụ thuộc nhiều hơn vào cấu trúc và phiên bản DBMS. Không nên sửa trực tiếp bảng catalog hệ thống như một cách quản lý lược đồ; hãy sử dụng **DDL và giao diện quản trị được hỗ trợ**.

### 6.4. Không nhầm metadata với dữ liệu nghiệp vụ

`information_schema.tables` mô tả **bảng và view**; nó không chứa danh sách học viên trong `academy.students`.

- Muốn xem cấu trúc? Truy vấn `information_schema` hoặc catalog hệ thống.
- Muốn xem học viên? Truy vấn `academy.students`.
- Muốn đổi cấu trúc? Dùng DDL phù hợp, chẳng hạn `ALTER TABLE`.
- Muốn đổi thông tin học viên? Dùng DML, chẳng hạn `UPDATE`, với quyền và ràng buộc thích hợp.

## 7. So sánh những hệ quản trị phổ biến

Từ đây trở đi, cần coi mỗi sản phẩm là **một mô hình đặt tên cụ thể**, không áp một cấu trúc cho tất cả.

| Hệ quản trị | Quan hệ database–schema tiêu biểu | Tên bảng hay dùng | Điểm dễ nhầm |
|---|---|---|---|
| **PostgreSQL** | Cluster chứa database; mỗi database chứa nhiều schema | `academy.students` | Tên database không mở truy cập liên database trực tiếp qua tên ba thành phần |
| **MySQL** | `DATABASE` và `SCHEMA` gần như là hai tên gọi tương đương | `learning_db.students` | `CREATE SCHEMA` không tạo namespace con độc lập như PostgreSQL |
| **SQL Server** | Instance chứa database; mỗi database có nhiều schema | `learning_db.academy.students` hoặc `academy.students` trong database hiện tại | “Catalog” trong metadata thường tương ứng với tên database |
| **Oracle Database** | Schema gắn chặt với một database user; có thể có cấu trúc đa tenant CDB/PDB | `ACADEMY.STUDENTS` theo định danh thường | Schema không phải một không gian tên hoàn toàn độc lập với tài khoản sở hữu |
| **SQLite** | Một kết nối có `main`, `temp` và tên các database được `ATTACH` | `main.students` hoặc `alias.students` | Không có `CREATE SCHEMA` kiểu PostgreSQL; “schema name” thường là tên database được gắn vào kết nối |

Bảng so sánh là **mô hình nhập môn**, không thay thế tài liệu chi tiết về các phiên bản, quyền và tính năng chuyên biệt.

### 7.1. PostgreSQL: database chứa nhiều schema

Trong PostgreSQL:

```text
learning_db
  ├── academy.students
  └── reporting.students
```

Hai đối tượng `students` ở các schema khác nhau có thể tồn tại song song. Người dùng kết nối vào `learning_db` và truy vấn bằng `schema.table`.

Nếu truy vấn qua nhiều database PostgreSQL, cần lựa chọn cơ chế tích hợp riêng như FDW/dblink hoặc dịch vụ kết nối. Dữ liệu ở các schema khác nhau **trong cùng database** có thể JOIN trực tiếp nếu quyền cho phép.

### 7.2. MySQL: DATABASE và SCHEMA thường đồng nghĩa

Trong MySQL, các lệnh:

```sql
CREATE DATABASE learning_db;

-- MySQL xem CREATE SCHEMA gần như một cách viết khác cho CREATE DATABASE.
CREATE SCHEMA reporting_db;
```

tạo **hai database**, không tạo hai schema con trong `learning_db` theo mô hình PostgreSQL.

Tên bảng có dạng thông dụng:

```sql
SELECT *
FROM learning_db.students;
```

`learning_db` ở đây là **database name**. Việc đặt tên có hai thành phần trông giống `academy.students` trên PostgreSQL, nhưng **tầng ý nghĩa khác**.

MySQL có thể truy cập các bảng ở nhiều database trên cùng máy chủ bằng tên `database.table` nếu quyền cho phép. Khi đó, database được chọn mặc định có thể thay đổi bằng `USE learning_db;`. Khả năng dùng giao dịch qua những đối tượng cụ thể còn phụ thuộc storage engine và cách tổ chức, không nên suy ra chỉ từ tên database.

### 7.3. SQL Server: database và schema đều là cấp đặt tên riêng

Trong SQL Server, một tên ba thành phần điển hình là:

```sql
SELECT *
FROM LearningDB.academy.Students;
```

Nó được hiểu theo thứ tự **database.schema.object**. Khi đang ở đúng database, có thể dùng:

```sql
SELECT *
FROM academy.Students;
```

SQL Server thường dùng schema `dbo` cho nhiều đối tượng, nhưng schema mặc định phụ thuộc cấu hình người dùng và cách ứng dụng tạo đối tượng.

Một số ngữ cảnh hỗ trợ cả tên **bốn thành phần** `server.database.schema.object` khi truy cập đối tượng trên linked server. Đây không phải cách mọi DBMS hỗ trợ hoặc khuyến nghị cho mọi giao dịch.

### 7.4. Oracle Database: schema gắn với user

Trong Oracle, schema gắn với một **database user**, và đối tượng thường được định danh theo cách:

```sql
SELECT *
FROM HR.EMPLOYEES;
```

`HR` là chủ sở hữu/schema của `EMPLOYEES` trong ví dụ quen thuộc. Khái niệm `CREATE SCHEMA` của Oracle **không tương đương** việc tạo một namespace độc lập như `CREATE SCHEMA academy` ở PostgreSQL; việc tạo user và cấp quyền là một phần của cách tổ chức schema.

Trong triển khai Oracle đa tenant, còn có khái niệm **container database (CDB)** và **pluggable database (PDB)**. Đây là lớp kiến trúc bổ sung, không nên đơn giản đồng nhất một PDB với một schema.

Oracle có thể dùng **synonym** để cung cấp tên thay thế cho đối tượng, nên một tên ngắn được truy cập không nhất thiết tiết lộ ngay schema chủ sở hữu. Cần kiểm tra metadata và quyền để biết đối tượng thực.

### 7.5. SQLite: main, temp và ATTACH

Trong SQLite, dữ liệu thường nằm trong một tệp database, nhưng một kết nối có thể dùng:

- `main`: database chính của kết nối.
- `temp`: phạm vi cho đối tượng tạm thời.
- Tên do người dùng đặt cho database được gắn với `ATTACH DATABASE`.

Ví dụ:

```sql
ATTACH DATABASE 'reports.sqlite' AS reports;

SELECT *
FROM reports.students;
```

Đây là ví dụ **giả định tệp đã có bảng `students`**. `reports` là tên database được gắn vào kết nối, **không phải một schema con** theo nghĩa PostgreSQL. SQLite không cung cấp `CREATE SCHEMA reporting` theo cú pháp/schema namespace giống PostgreSQL.

Tệp database được ATTACH có thể được giao dịch cùng một kết nối trong những điều kiện nhất định, nhưng đảm bảo nguyên tử khi có nhiều tệp và sự cố phụ thuộc cấu hình journaling và cách kết nối. Không tự suy ra mức độ đảm bảo chỉ từ việc cùng `ATTACH`.

## 8. Bảng đối chiếu tên đối tượng giữa các hệ

Cùng một ý tưởng “bảng học viên ở nhóm nghiệp vụ academy” có thể được viết khác nhau:

| Sản phẩm | Tên minh họa | Giải thích |
|---|---|---|
| PostgreSQL | `academy.students` | Schema `academy`, bảng `students` trong database hiện tại |
| MySQL | `learning_db.students` | Database `learning_db`, bảng `students` |
| SQL Server | `LearningDB.academy.Students` | Database, schema rồi bảng |
| Oracle Database | `ACADEMY.STUDENTS` | User/schema rồi bảng |
| SQLite | `main.students` | Database chính được gắn vào kết nối, bảng `students` |

Không thể copy nguyên mọi câu SQL đặt tên từ PostgreSQL sang MySQL hoặc SQL Server mà chắc chắn giữ nguyên ý nghĩa.

### Phân biệt cú pháp và hành vi

Ngay cả khi hai DBMS cùng hỗ trợ `CREATE TABLE` hoặc `SELECT`, vẫn có thể khác về:

- Quy tắc trích dẫn identifier và chữ hoa–thường.
- Cách chọn schema/database mặc định.
- Quyền tạo schema và quyền truy cập bảng.
- Khả năng tham chiếu liên database.
- Kiểu dữ liệu, sinh định danh, khóa ngoại và giao dịch DDL.
- View, bảng tạm, chỉ mục và metadata.
- Bộ ký tự, collation và so sánh tên.

Vì vậy, thiết kế mô hình logic có thể dùng cùng các thực thể `Student`, `Course`, `Enrollment` nhưng script triển khai cần được điều chỉnh theo DBMS thực tế.

## 9. CREATE SCHEMA khác CREATE DATABASE như thế nào?

Điều này đặc biệt quan trọng khi đọc hướng dẫn trên Internet: cùng từ khóa có thể tạo **phạm vi rất khác nhau**.

### 9.1. PostgreSQL

Trên PostgreSQL, việc tạo database và tạo schema thuộc **hai cấp khác nhau**.

```sql
-- Lệnh quản trị: chạy khi đang kết nối tới một database khác
-- và tài khoản có quyền CREATEDB tương ứng.
CREATE DATABASE learning_db;
```

Sau đó, phải **kết nối tới `learning_db` bằng client hoặc chuỗi kết nối** rồi mới tạo schema:

```sql
CREATE SCHEMA academy;
CREATE SCHEMA reporting;
```

`CREATE DATABASE` không chạy trong một transaction block rõ ràng trên PostgreSQL và không biến một phiên đang kết nối database cũ thành phiên kết nối database mới.

Câu lệnh kiểu `\connect learning_db` trong **psql** là **lệnh của ứng dụng client psql**, không phải SQL chuẩn. Trong ứng dụng, việc chọn database thông thường nằm ở cấu hình kết nối.

### 9.2. MySQL

Trong MySQL:

```sql
CREATE DATABASE learning_db;
CREATE SCHEMA learning_archive;
```

Cả hai đều tạo một **database**. Không thể dựa vào hai từ khóa đó để tạo một tầng schema con dưới `learning_db` như trong PostgreSQL.

### 9.3. SQL Server và Oracle

SQL Server hỗ trợ tạo database và tạo schema trong phạm vi database đã chọn, với cú pháp và quyền riêng. Oracle gắn schema với user và có cơ chế quản trị riêng; không nên dùng cách hiểu PostgreSQL khi cấp tài khoản hoặc triển khai đối tượng Oracle.

**Quy tắc thực hành:** trước khi chạy `CREATE SCHEMA` từ ví dụ trên mạng, phải biết **DBMS, database hiện hành và quyền của phiên**. Chỉ khác tên sản phẩm thôi đã có thể làm lệnh tạo ra một loại đối tượng khác.

## 10. Phân quyền: schema không tự thay thế bảo mật

Schema hỗ trợ nhóm đối tượng và quản lý quyền. Nhưng **đặt hai bảng ở hai schema không tự làm chúng cách ly tuyệt đối**.

### 10.1. USAGE trên schema và SELECT trên bảng

Ví dụ PostgreSQL, giả sử người quản trị có quyền tạo vai trò và cấp quyền:

```sql
CREATE ROLE report_reader NOLOGIN;

GRANT USAGE ON SCHEMA reporting TO report_reader;

GRANT SELECT ON
    reporting.students,
    reporting.student_courses
TO report_reader;
```

Hai lớp quyền khác nhau:

- **`USAGE ON SCHEMA`** cho phép phân giải tên/truy cập đối tượng trong phạm vi schema theo quyền được cấp.
- **`SELECT ON ...`** cho phép đọc những bảng/view được chỉ định.

Chỉ có `USAGE` không tự cấp `SELECT` cho mọi bảng, và chỉ có `SELECT` mà thiếu `USAGE` thích hợp có thể chưa đủ để truy cập đối tượng theo tên.

Một vai trò `NOLOGIN` không trực tiếp đăng nhập; người dùng hoặc vai trò đăng nhập phải được cấp membership phù hợp nếu muốn sử dụng quyền của vai trò này.

### 10.2. Quyền của view và bảng nguồn

Một view trong `reporting` có thể được định nghĩa từ bảng `academy.students`. Trong PostgreSQL, với **view thông thường mặc định**, việc kiểm tra quyền của các quan hệ nguồn thường dựa trên chủ sở hữu view, không nhất thiết yêu cầu người đọc có quyền `SELECT` trực tiếp trên mọi bảng nguồn.

Tuy nhiên, hành vi có thể thay đổi theo cấu hình như **security_invoker**, row-level security, hàm được gọi, quyền của chủ sở hữu và phiên bản DBMS. Vì vậy, view **không phải lớp bảo mật hoàn chỉnh chỉ bằng cách đặt vào schema reporting**. Muốn công bố dữ liệu hạn chế, phải kiểm tra quyền, cột/điều kiện view và chính sách thực tế.

### 10.3. Tránh search_path chứa schema không tin cậy

Nếu một vai trò có thể tạo đối tượng trong schema nằm sớm trên `search_path` của ứng dụng khác, nó có thể tác động đến việc phân giải tên đối tượng và thậm chí tên hàm/toán tử theo tình huống.

Các biện pháp thường dùng:

1. Không cấp `CREATE` trên schema mà ứng dụng tin cậy cho người dùng không cần thiết.
2. Dùng tên đối tượng có schema trong truy vấn, DDL và các hàm nhạy cảm.
3. Kiểm soát `search_path` của phiên và mã chạy với quyền cao.
4. Kiểm tra quyền khi triển khai view, thủ tục và extension.

**Schema không phải hàng rào bảo mật thay thế phân quyền, RLS hoặc cô lập giữa các tenant.** Nếu ứng dụng nhiều tổ chức (multi-tenant), cần chính sách truy cập rõ ràng dù các đối tượng nằm ở schema khác nhau hay chung một schema.

## 11. Schema có giúp truy vấn nhanh hơn không?

**Không có quy tắc chung “thêm schema thì SQL chạy nhanh hơn”.** Schema trước hết là công cụ **đặt tên và tổ chức đối tượng**.

Đối với hiệu năng truy vấn, những yếu tố quan trọng thường là:

- Chỉ mục và tính chọn lọc của điều kiện lọc.
- Cấu trúc bảng, khóa và phân bố dữ liệu.
- Kích thước bảng, số hàng, thống kê của bộ tối ưu.
- JOIN, GROUP BY, sắp xếp và phân trang.
- Bộ nhớ đệm, I/O, cấu hình máy chủ và mức đồng thời.

Ví dụ `academy.students` và `reporting.students` có thể là bảng và view; nếu view chỉ đọc `academy.students`, việc truy vấn qua view không tự tạo một bản sao nhanh hơn. Một **materialized view** mới lưu kết quả đã làm mới trong PostgreSQL; nhưng nó có độ trễ và chi phí refresh riêng.

### Schema và sao lưu

Khả năng sao lưu/khôi phục theo từng schema phụ thuộc DBMS và công cụ. PostgreSQL có thể thực hiện các cách sao lưu logic chọn schema, nhưng điều này **không làm schema trở thành một database độc lập về WAL, tài nguyên hay phạm vi transaction**.

Nếu cần cô lập khôi phục, quản trị, vòng đời hoặc tài nguyên ở cấp mạnh hơn, có thể cần **database riêng** hoặc kiến trúc khác thay vì chỉ thêm schema.

## 12. Khi nào dùng một database nhiều schema, khi nào dùng nhiều database?

Không có đáp án duy nhất. Cần xem yêu cầu tổ chức, vận hành và bảo mật.

| Nhu cầu | Một database, nhiều schema có thể phù hợp khi | Nhiều database có thể phù hợp khi |
|---|---|---|
| **Phân nhóm nghiệp vụ** | Các nhóm dùng cùng DBMS, cần JOIN trực tiếp và chia sẻ giao dịch | Có yêu cầu quản trị hoặc triển khai tách biệt đáng kể |
| **Báo cáo** | View báo cáo đọc trực tiếp bảng nguồn trong cùng database | Kho phân tích cần tải/chu kỳ vận hành độc lập |
| **Phân quyền** | Cần quản lý quyền theo namespace và đối tượng | Cần thêm ranh giới quản trị, sao lưu, kết nối hoặc chính sách |
| **Di chuyển lược đồ** | Có kế hoạch phát hành cùng database, muốn giữ tham chiếu FK và JOIN | Các hệ có vòng đời triển khai độc lập |
| **Tài nguyên** | Tải có thể chia sẻ hạ tầng hợp lý | Cần đánh giá cô lập tài nguyên/sự cố mạnh hơn, tùy kiến trúc |
| **Tích hợp** | Dùng truy vấn giữa schema trực tiếp | Chấp nhận API, FDW, ETL/ELT hoặc kết nối khác |

**Không kết luận nhiều database luôn có cô lập tài nguyên tuyệt đối**: nếu vẫn ở cùng máy chủ hoặc cluster, chúng có thể chia sẻ CPU, bộ nhớ, I/O và một số dịch vụ quản trị. Mức cô lập thực phụ thuộc cấu hình và sản phẩm.

### Gợi ý thực dụng

Với ứng dụng học tập có `students`, `courses`, `enrollments` và một nhóm báo cáo nhỏ, một database PostgreSQL gồm `academy` và `reporting` có thể là lựa chọn đơn giản để bắt đầu.

Nếu sau đó có kho dữ liệu lớn phục vụ phân tích riêng, nhóm có thể chuyển dữ liệu sang một database hoặc hệ thống khác. Khi ấy cần thiết kế đồng bộ, định danh, quyền và chất lượng dữ liệu; đổi namespace không tự giải quyết các vấn đề đó.

## 13. Những lỗi thực tế thường gặp

### 13.1. Không rõ schema nên truy vấn sai bảng

Hai bảng/view tên `students` cùng tồn tại, một người viết:

```sql
SELECT COUNT(*) FROM students;
```

Với `search_path` khác nhau, câu lệnh có thể tìm đối tượng khác nhau. Kết quả bị hiểu nhầm là dữ liệu sai. Cách khắc phục là dùng tên có schema hoặc xác định rõ ngữ cảnh kết nối.

### 13.2. Mang cú pháp MySQL sang PostgreSQL

Một tài liệu MySQL viết:

```sql
CREATE SCHEMA analytics;
```

Nó thường tạo **database** trong MySQL. Nếu chạy trên PostgreSQL, nó tạo **schema trong database hiện tại**. Cú pháp giống nhau nhưng phạm vi khác.

### 13.3. Nhầm database/schema với khóa nghiệp vụ

`academy.students` là tên đối tượng. `student_code = 'HV001'` là một **giá trị trong hàng**. Schema không kiểm tra tính duy nhất của mã học viên; ràng buộc `UNIQUE(student_code)` mới xử lý quy tắc đó trong phạm vi bảng.

### 13.4. Cho rằng tên khác là dữ liệu đã được tách vật lý

Hai schema `academy` và `reporting` trong cùng database PostgreSQL vẫn dùng hạ tầng database chung. Đặt bảng ở `reporting` không làm bảng tự chuyển sang máy chủ báo cáo riêng.

### 13.5. Cấp USAGE rồi tưởng đã cho phép xem dữ liệu

Có quyền `USAGE` trên schema không có nghĩa đã có quyền `SELECT` ở mọi bảng. Tương tự, quyền trên bảng không tự thay thế kiểm tra quyền theo tenant hoặc từng hàng.

### 13.6. Dùng chuỗi tên bảng từ dữ liệu người dùng

Ví dụ ứng dụng lấy tên schema/table do người dùng nhập và nối trực tiếp vào câu SQL. Truy vấn tham số hóa thông thường chỉ thay thế **giá trị dữ liệu**, không thay thế tự do các **định danh SQL** như tên schema, bảng hoặc cột.

Khi thực sự cần chọn schema động, hãy dùng **allowlist**, trích dẫn định danh đúng theo driver/DBMS và kiểm tra quyền; không ghép chuỗi tùy ý từ đầu vào không tin cậy.

## 14. Quy trình thiết kế tên và namespace cho một dự án

Trước khi tạo bảng, nhóm phát triển có thể đi theo trình tự:

1. **Xác định DBMS và phiên bản:** thuật ngữ database/schema/catalog ở sản phẩm này có nghĩa gì?
2. **Xác định database kết nối:** dịch vụ nào dùng database nào, có truy cập liên database không?
3. **Phân nhóm đối tượng:** schema nào cho nghiệp vụ chính, báo cáo, tích hợp hoặc staging?
4. **Chọn quy tắc đặt tên:** chữ thường/gạch dưới hay quy ước khác; khi nào dùng tên có schema?
5. **Thiết kế khóa và ràng buộc:** khóa chính, khóa ngoại, `UNIQUE` và kiểm tra toàn vẹn phải đúng theo thực thể, không dựa vào tên schema.
6. **Thiết kế quyền:** tài khoản ứng dụng nào được `USAGE`, `SELECT`, `INSERT`, `UPDATE` hoặc quyền tạo đối tượng?
7. **Kiểm soát search path/schema mặc định:** code có phụ thuộc vào namespace ngầm định không?
8. **Chuẩn bị migration:** tạo đối tượng, đổi tên, thêm ràng buộc, ảnh hưởng đến view, quyền và công cụ báo cáo.
9. **Kiểm thử metadata:** truy vấn `information_schema` hoặc catalog để xác nhận đối tượng nằm đúng nơi.
10. **Đánh giá vận hành:** sao lưu, giám sát, phụ thuộc giữa schema, năng lực JOIN và đường tích hợp dữ liệu.

Một quy tắc rất hữu ích là: **ghi rõ “tên này duy nhất trong phạm vi nào?”** — trong bảng, schema, database, server hay hệ thống tích hợp. Nó giúp phân biệt tên đối tượng với mã nghiệp vụ và các định danh kỹ thuật.

## 15. Bài tập tự kiểm tra

**Câu 1.** Phân biệt database và schema trong PostgreSQL. Một database có thể chứa mấy schema?

**Câu 2.** `academy.students` và `reporting.students` có thể cùng tồn tại trong cùng database PostgreSQL không? Vì sao?

**Câu 3.** `catalog` trong `table_catalog` và schema `pg_catalog` ở PostgreSQL có cùng nghĩa không?

**Câu 4.** Muốn đọc bảng học viên nguồn trong ví dụ, câu nào xác định đối tượng rõ hơn: `FROM students` hay `FROM academy.students`?

**Câu 5.** `SET search_path TO reporting, academy` ảnh hưởng gì đến `SELECT * FROM students` nếu cả hai schema có đối tượng tên đó?

**Câu 6.** Vì sao `academy.students` và `academy."Students"` là hai tên khác nhau ở PostgreSQL?

**Câu 7.** Lệnh `CREATE SCHEMA learning_archive` có cùng ý nghĩa trong PostgreSQL và MySQL không?

**Câu 8.** Trong SQL Server, tên `LearningDB.academy.Students` thường gồm những cấp nào?

**Câu 9.** Trong Oracle Database, schema có quan hệ gì với database user? Có thể áp dụng nguyên vẹn `CREATE SCHEMA` theo nghĩa PostgreSQL không?

**Câu 10.** Trong SQLite, `reports.students` sau `ATTACH DATABASE 'reports.sqlite' AS reports` có nghĩa là gì?

**Câu 11.** Vì sao không nên dùng `other_database.academy.students` để truy vấn trực tiếp database PostgreSQL khác?

**Câu 12.** Muốn xem danh sách bảng/view trong schema `academy`, nên truy vấn nguồn metadata nào?

**Câu 13.** Cấp `USAGE ON SCHEMA reporting` đã đủ để một vai trò có thể `SELECT` mọi view của schema đó chưa?

**Câu 14.** Tạo thêm schema `reporting` có tự động làm các truy vấn báo cáo chạy nhanh hơn hoặc tách sang máy chủ riêng không?

**Câu 15.** Một ứng dụng cho người dùng nhập tên schema và ghép vào SQL. Rủi ro là gì và nên kiểm soát bằng cách nào?

### Đáp án gợi ý

1. Trong PostgreSQL, **database** là phạm vi mà kết nối làm việc; database chứa **nhiều schema** dùng để tổ chức đối tượng và tên.
2. **Có.** `academy` và `reporting` là hai namespace khác nhau; tên đầy đủ của hai đối tượng khác nhau.
3. **Không hoàn toàn.** `table_catalog` là thuộc tính siêu dữ liệu theo mô hình catalog/schema; `pg_catalog` là **tên schema** chứa nhiều bảng/view siêu dữ liệu hệ thống.
4. `FROM academy.students` rõ hơn vì nêu trực tiếp namespace.
5. Tên ngắn `students` được tìm theo đường dẫn; với đối tượng phù hợp ở cả hai, `reporting.students` được ưu tiên trong ví dụ.
6. PostgreSQL gập tên không nháy về chữ thường; tên trích dẫn bằng nháy kép giữ đúng chữ hoa/chữ thường.
7. **Không.** PostgreSQL tạo schema trong database hiện tại; MySQL dùng `SCHEMA` gần như đồng nghĩa `DATABASE`.
8. **Database → schema → object**.
9. Schema gắn với **database user**; cách tạo/quản trị schema không tương đương một–một với PostgreSQL.
10. `reports` là tên database được gắn vào kết nối SQLite, còn `students` là bảng trong database đó; không phải một schema con của PostgreSQL.
11. PostgreSQL không hỗ trợ tham chiếu liên database trực tiếp theo cách đó; cần kết nối riêng, FDW/dblink hoặc cơ chế tích hợp khác.
12. `information_schema.tables`, lọc theo `table_schema`; có thể dùng catalog riêng của PostgreSQL khi cần chi tiết đặc thù.
13. **Chưa.** Còn cần quyền `SELECT` thích hợp trên view/bảng (hoặc qua cơ chế quyền khác), bên cạnh các điều kiện bảo mật liên quan.
14. **Không.** Schema là namespace/ranh giới tổ chức; hiệu năng và cô lập vật lý phụ thuộc cấu trúc, chỉ mục và kiến trúc triển khai.
15. Có nguy cơ **SQL injection vào phần định danh**, truy cập sai đối tượng hoặc vượt phạm vi cho phép. Dùng allowlist, trích dẫn identifier đúng cách và kiểm tra quyền.

## Ghi nhớ

- **Database**, **schema** và **catalog** có thể là các cấp tổ chức tên khác nhau; ý nghĩa cụ thể phụ thuộc DBMS.
- Trong **PostgreSQL**, một database chứa nhiều schema, thường truy cập bảng bằng `schema.table`; `pg_catalog` là schema chứa siêu dữ liệu hệ thống.
- Trong **MySQL**, `SCHEMA` gần như đồng nghĩa `DATABASE`; trong **SQL Server**, `database.schema.table` là dạng tên thường dùng; **Oracle** gắn schema với user; **SQLite** dùng tên database `main`/`temp`/`ATTACH`.
- **search_path/schema mặc định** quyết định cách phân giải tên ngắn; dùng tên có schema để tránh truy cập nhầm đối tượng.
- Schema hỗ trợ **tổ chức và quản lý quyền**, nhưng không tự thay thế ràng buộc, bảo mật theo hàng, phân tách tài nguyên, giao dịch hay chỉ mục.
- Chọn cách đặt tên dựa trên DBMS, phạm vi thực thể, quyền, khả năng di chuyển và vận hành; dùng metadata để kiểm tra đối tượng thực sự nằm ở đâu.
