# Lược đồ cơ sở dữ liệu và trạng thái dữ liệu tại một thời điểm

> **Chương:** Mô hình quan hệ  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một nền tảng học trực tuyến lưu học viên, khóa học và lượt đăng ký. Lúc 9 giờ, học viên An đã hoàn thành 40% khóa SQL; đến 10 giờ, An hoàn thành 60% và đăng ký thêm một khóa khác. **Cấu trúc các bảng** có thể giữ nguyên, nhưng **nội dung các bảng** đã thay đổi.

Hai khái niệm giúp mô tả chính xác hiện tượng đó là:

- **Lược đồ cơ sở dữ liệu (database schema):** mô tả cấu trúc và các quy tắc dữ liệu phải tuân theo.
- **Trạng thái cơ sở dữ liệu (database state/instance):** tập các giá trị dữ liệu đang tồn tại tại một thời điểm, theo một cách quan sát xác định.

Đây là kiến thức nền của mô hình quan hệ. Nó cũng liên kết trực tiếp đến khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục và vận hành dữ liệu trong mô-đun DATABASE_FUNDAMENTALS.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **lược đồ quan hệ**, **thể hiện của quan hệ**, **lược đồ cơ sở dữ liệu** và **trạng thái cơ sở dữ liệu**.
2. Đọc ký pháp lược đồ như `enrollments(student_id, course_id, status, progress_pct)`.
3. Minh họa bằng SQL sự khác nhau giữa thay đổi **các dòng dữ liệu** và thay đổi **cấu trúc bảng**.
4. Giải thích cách khóa, kiểu dữ liệu, khóa ngoại và ràng buộc xác định **trạng thái hợp lệ**.
5. Hiểu vì sao khi có giao dịch đồng thời, “trạng thái tại một thời điểm” còn phụ thuộc mức cô lập và cách đọc.
6. Nhận biết vai trò của lược đồ trong phát triển ứng dụng, chuyển đổi cấu trúc và quản trị dữ liệu.

## 1. Một cách nhìn: bản thiết kế và dữ liệu được điền vào

Hãy nghĩ đến một biểu mẫu đăng ký khóa học. Trên biểu mẫu có sẵn các ô “Mã học viên”, “Mã khóa học”, “Ngày đăng ký” và “Trạng thái”. **Mẫu biểu và quy tắc điền** giống lược đồ; **những biểu mẫu cụ thể đã được điền** giống dữ liệu hiện có.

Tương tự, trong một hệ quản trị cơ sở dữ liệu quan hệ (RDBMS):

| Câu hỏi | Lược đồ | Trạng thái dữ liệu |
|---|---|---|
| **Mô tả gì?** | Tên bảng, cột, kiểu, quan hệ, khóa và ràng buộc | Những hàng/giá trị thực sự đang có trong các bảng |
| **Ví dụ** | `students(student_id, full_name)` | `('HV01', 'An')`, `('HV02', 'Bình')` |
| **Khi nào đổi?** | Khi thay thiết kế: thêm bảng/cột, đổi kiểu, ràng buộc… | Khi thêm, sửa, xóa dữ liệu; có thể thay đổi rất thường xuyên |
| **Tác động chính** | Thay hợp đồng dữ liệu mà chương trình dựa vào | Thay kết quả truy vấn và trạng thái nghiệp vụ |
| **Có giới hạn hợp lệ không?** | Định nghĩa điều gì được chấp nhận | Phải thỏa các ràng buộc áp dụng nếu là trạng thái hợp lệ |

Lược đồ thường ổn định hơn dữ liệu thực tế, nhưng **không bất biến**. Trạng thái dữ liệu có thể đổi liên tục, nhưng **không được thay đổi tùy ý**: các giá trị vẫn phải tuân theo quy tắc của lược đồ và nghiệp vụ.

### Phân biệt thêm ba thuật ngữ

- **Mô hình dữ liệu (data model):** hệ khái niệm dùng để biểu diễn dữ liệu. Ví dụ mô hình quan hệ dựa trên các quan hệ gồm bộ giá trị (tuple) và thuộc tính.
- **Lược đồ (schema):** một thiết kế cụ thể theo mô hình đã chọn. Ví dụ `students(student_id, full_name)` và khóa chính `student_id`.
- **Hệ quản trị cơ sở dữ liệu (DBMS):** phần mềm lưu trữ và xử lý dữ liệu theo lược đồ, ví dụ PostgreSQL, MySQL, SQLite.

Từ “schema” trong PostgreSQL còn có nghĩa **không gian tên (namespace)**, như `public`, chứa các đối tượng SQL. Trong bài này, “lược đồ cơ sở dữ liệu” mang nghĩa **bản mô tả logic của cấu trúc và ràng buộc**, rộng hơn tên một namespace.

## 2. Lược đồ quan hệ (relation schema)

Trong lý thuyết quan hệ, một **lược đồ quan hệ** định nghĩa tên một quan hệ cùng các **thuộc tính (attributes)** và **miền giá trị (domains)** mà mỗi thuộc tính có thể nhận. Khi triển khai bằng SQL, nó thường được biểu diễn dưới dạng cấu trúc bảng, kiểu cột và ràng buộc.

Ví dụ:

```text
STUDENTS(student_id, full_name)
COURSES(course_id, title)
ENROLLMENTS(student_id, course_id, enrolled_at, status, progress_pct)
```

Ký pháp `STUDENTS(student_id, full_name)` nêu cấu trúc của **một quan hệ**. Nó chưa cho biết có bao nhiêu học viên và họ là ai. Ta còn cần xác định kiểu/miền giá trị và các điều kiện hợp lệ:

| Quan hệ | Thuộc tính | Miền giá trị/ràng buộc ví dụ |
|---|---|---|
| `STUDENTS` | `student_id` | Mã học viên, bắt buộc và duy nhất |
| `STUDENTS` | `full_name` | Văn bản, bắt buộc |
| `COURSES` | `course_id` | Mã khóa học, bắt buộc và duy nhất |
| `COURSES` | `title` | Văn bản, bắt buộc |
| `ENROLLMENTS` | `student_id`, `course_id` | Cặp mã duy nhất; tham chiếu đến học viên và khóa học tồn tại |
| `ENROLLMENTS` | `progress_pct` | Số nguyên từ 0 đến 100 |
| `ENROLLMENTS` | `status` | Một trong `ACTIVE`, `COMPLETED` hoặc `CANCELLED` |

Các thuộc tính trên có **ngữ nghĩa nghiệp vụ**. Ví dụ, `progress_pct = 60` có nghĩa tiến độ là 60%, không phải 60 giờ học. Nếu hệ thống đổi định nghĩa “tiến độ” từ tỷ lệ bài đã hoàn thành thành tỷ lệ thời gian đã xem, ý nghĩa dữ liệu đã thay đổi, dù kiểu SQL vẫn là số nguyên.

### Bậc và lực lượng của quan hệ

Hai thuộc tính thường được mô tả trong lý thuyết quan hệ:

- **Bậc (degree/arity):** số thuộc tính của một quan hệ. `STUDENTS(student_id, full_name)` có bậc **2**.
- **Lực lượng (cardinality):** số bộ giá trị đang có trong một thể hiện của quan hệ. Nếu bảng `students` đang có hai học viên thì lực lượng tại thời điểm đó là **2**.

Trong bài học cơ bản, có thể hình dung **thuộc tính** tương ứng với **cột**, và **bộ giá trị** tương ứng với **hàng**. Tuy nhiên, quan hệ theo lý thuyết là một **tập các bộ giá trị**, không có thứ tự hàng tự nhiên và không có hai bộ hoàn toàn giống hệt nhau. SQL trong thực tế có **ngữ nghĩa đa tập (bag)** ở nhiều phép truy vấn, có thể sinh các hàng trùng nếu không dùng `DISTINCT`. Giá trị `NULL` và các chi tiết của SQL cũng khiến mô hình triển khai khác đôi chút với mô hình toán học thuần túy.

**Lưu ý:** đừng lấy số hàng được trả về bởi một câu `SELECT` làm “bậc” của quan hệ. Số hàng là lực lượng của **kết quả**; số cột mới là bậc của kết quả đó.

## 3. Thể hiện của quan hệ và trạng thái cơ sở dữ liệu

**Thể hiện của quan hệ (relation instance)** là tập những bộ giá trị thuộc về **một quan hệ** tại thời điểm đang xét. Ta có thể ký hiệu `r_t(R)` là thể hiện của quan hệ có lược đồ `R` ở thời điểm `t`.

**Trạng thái cơ sở dữ liệu (database instance/state)** rộng hơn: đó là tập thể hiện của **tất cả các quan hệ** trong cơ sở dữ liệu ở thời điểm `t`. Nếu hệ thống có ba quan hệ `STUDENTS`, `COURSES` và `ENROLLMENTS`, trạng thái gồm dữ liệu trong cả ba, cùng các điều kiện liên kết giữa chúng.

Ví dụ:

- `R_students` là lược đồ quan hệ `STUDENTS(student_id, full_name)`.
- `r_t(R_students)` chứa các học viên được lưu tại thời điểm `t`.
- `DB_t = {r_t(STUDENTS), r_t(COURSES), r_t(ENROLLMENTS)}` là cách ký hiệu giản lược một **trạng thái cơ sở dữ liệu**.

Đó là **trạng thái logic**. DBMS còn quản lý chỉ mục, trang lưu trữ, nhật ký giao dịch và nhiều metadata vận hành; chúng không trở thành hàng nghiệp vụ của ba bảng chỉ vì tồn tại ở thời điểm đó.

### Trạng thái có thể thay đổi mà lược đồ không đổi

```mermaid
flowchart TB
    S["Lược đồ ổn định: STUDENTS, COURSES, ENROLLMENTS + ràng buộc"]
    S --> T0["Trạng thái t0: HV01 học KH10 (40%)"]
    S --> T1["Trạng thái t1: HV01 học KH10 (60%), thêm KH20"]
    T0 -->|"UPDATE và INSERT hợp lệ"| T1
```

Mỗi trạng thái là một **ảnh chụp khái niệm** của dữ liệu tại một thời điểm quan sát. Hai trạng thái có thể khác số dòng, giá trị cột hoặc cả hai. Chúng vẫn tuân theo **cùng một lược đồ** nếu không có thay đổi thiết kế giữa hai thời điểm.

## 4. Ví dụ SQL đầy đủ: lược đồ giữ nguyên, dữ liệu biến đổi

Ta sẽ tạo một cơ sở dữ liệu minh họa cho hệ thống học tập. Ví dụ dùng cú pháp tương thích PostgreSQL, gồm ba bảng `students`, `courses` và `enrollments`.

### 4.1. Khai báo lược đồ bằng DDL

**DDL (Data Definition Language)** là nhóm lệnh định nghĩa hoặc thay đổi cấu trúc dữ liệu, thường gặp gồm `CREATE TABLE`, `ALTER TABLE` và `DROP TABLE`.

```sql
CREATE TABLE students (
    student_id VARCHAR(10) PRIMARY KEY,
    full_name  VARCHAR(100) NOT NULL
);

CREATE TABLE courses (
    course_id VARCHAR(10) PRIMARY KEY,
    title     VARCHAR(150) NOT NULL
);

CREATE TABLE enrollments (
    student_id   VARCHAR(10) NOT NULL
                 REFERENCES students(student_id),
    course_id    VARCHAR(10) NOT NULL
                 REFERENCES courses(course_id),
    enrolled_at  DATE NOT NULL,
    status       VARCHAR(20) NOT NULL
                 CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')),
    progress_pct SMALLINT NOT NULL DEFAULT 0
                 CHECK (progress_pct BETWEEN 0 AND 100),
    PRIMARY KEY (student_id, course_id)
);
```

Ý nghĩa các thành phần:

- `PRIMARY KEY` yêu cầu khóa phân biệt các hàng và không có giá trị `NULL`.
- `REFERENCES` tạo **khóa ngoại**, yêu cầu cặp mã trong đăng ký tham chiếu đến học viên và khóa học đang tồn tại.
- `NOT NULL` buộc trường có giá trị.
- `CHECK` giới hạn trạng thái và tiến độ.
- Khóa chính ghép `(student_id, course_id)` thể hiện **một bản ghi đăng ký cho mỗi cặp học viên–khóa** ở mô hình hiện tại.

Lệnh `CREATE TABLE` tạo **cấu trúc**. Nếu chưa chạy lệnh chèn dữ liệu, ba bảng mới tạo có thể đều rỗng: lược đồ đã tồn tại trong khi lực lượng của từng quan hệ bằng 0.

### 4.2. Thêm dữ liệu tạo trạng thái ban đầu t0

**DML (Data Manipulation Language)** là nhóm lệnh tác động đến nội dung dữ liệu, tiêu biểu gồm `INSERT`, `UPDATE` và `DELETE`. Trong cách phân loại thường dùng, `SELECT` thuộc thao tác truy vấn dữ liệu (đôi khi được gọi riêng là DQL).

Chạy các lệnh sau sau khi đã tạo bảng:

```sql
INSERT INTO students (student_id, full_name)
VALUES ('HV01', 'An'), ('HV02', 'Bình');

INSERT INTO courses (course_id, title)
VALUES ('KH10', 'SQL cơ bản'),
       ('KH20', 'Nhập môn cơ sở dữ liệu');

INSERT INTO enrollments
    (student_id, course_id, enrolled_at, status, progress_pct)
VALUES
    ('HV01', 'KH10', DATE '2026-12-10', 'ACTIVE', 40),
    ('HV02', 'KH10', DATE '2026-12-10', 'COMPLETED', 100);
```

Tại **t0**, nội dung các bảng là:

**Quan hệ `students`**

| student_id | full_name |
|---|---|
| HV01 | An |
| HV02 | Bình |

**Quan hệ `courses`**

| course_id | title |
|---|---|
| KH10 | SQL cơ bản |
| KH20 | Nhập môn cơ sở dữ liệu |

**Quan hệ `enrollments`**

| student_id | course_id | enrolled_at | status | progress_pct |
|---|---|---|---|---:|
| HV01 | KH10 | 2026-12-10 | ACTIVE | 40 |
| HV02 | KH10 | 2026-12-10 | COMPLETED | 100 |

Ba bảng có tổng cộng sáu dòng dữ liệu, nhưng **không nên coi sáu dòng là lực lượng của một quan hệ**: lực lượng riêng của `students`, `courses` và `enrollments` lần lượt là **2, 2, 2**.

Với dữ liệu mẫu này, ta có thể nói:

- **Lược đồ quan hệ `ENROLLMENTS`:** vẫn gồm năm thuộc tính và các ràng buộc đã khai báo.
- **Thể hiện `ENROLLMENTS` tại t0:** có đúng **hai** dòng đăng ký như bảng trên.
- **Trạng thái toàn bộ cơ sở dữ liệu tại t0:** gồm ba thể hiện tương ứng, không chỉ riêng `enrollments`.

### 4.3. Thay đổi dữ liệu tạo trạng thái t1

Giả sử An nâng tiến độ khóa `KH10` từ 40% lên 60%, đồng thời đăng ký thêm khóa `KH20`. Ta có thể gộp hai thay đổi vào cùng một giao dịch:

```sql
BEGIN;

UPDATE enrollments
SET progress_pct = 60
WHERE student_id = 'HV01' AND course_id = 'KH10';

INSERT INTO enrollments
    (student_id, course_id, enrolled_at, status, progress_pct)
VALUES
    ('HV01', 'KH20', DATE '2026-12-12', 'ACTIVE', 0);

COMMIT;
```

Sau khi giao dịch **commit thành công**, trạng thái `t1` của `enrollments` là:

| student_id | course_id | enrolled_at | status | progress_pct |
|---|---|---|---|---:|
| HV01 | KH10 | 2026-12-10 | ACTIVE | 60 |
| HV01 | KH20 | 2026-12-12 | ACTIVE | 0 |
| HV02 | KH10 | 2026-12-10 | COMPLETED | 100 |

Kết quả:

- Lược đồ **không đổi**: vẫn ba bảng, cùng tên cột, kiểu và ràng buộc.
- Dữ liệu **đổi**: một giá trị tiến độ từ 40 thành 60 và một dòng đăng ký mới.
- Lực lượng của `enrollments` tăng từ **2 lên 3**; `students` và `courses` vẫn có **2 dòng** mỗi bảng.
- Mỗi bản đăng ký vẫn tham chiếu đúng học viên và khóa; tiến độ vẫn trong khoảng hợp lệ.

### 4.4. Truy vấn để quan sát trạng thái

```sql
SELECT
    student_id,
    course_id,
    status,
    progress_pct
FROM enrollments
WHERE student_id = 'HV01'
ORDER BY course_id;
```

Với trạng thái `t1` vừa mô tả, kết quả là:

| student_id | course_id | status | progress_pct |
|---|---|---|---:|
| HV01 | KH10 | ACTIVE | 60 |
| HV01 | KH20 | ACTIVE | 0 |

Nếu chạy truy vấn ở `t0`, kết quả chỉ có khóa `KH10` với tiến độ 40. **Cùng một câu SQL và cùng một lược đồ có thể trả về kết quả khác nhau theo thời điểm**.

Kết quả truy vấn là **một tập/đa tập kết quả được suy ra** từ trạng thái hiện tại. Nó không nhất thiết đồng nghĩa với toàn bộ trạng thái của bảng hoặc cơ sở dữ liệu: ở đây `WHERE` chỉ lấy các đăng ký của `HV01` và `SELECT` chỉ lấy bốn trong năm cột.

## 5. Khi nào lược đồ thay đổi?

Đến đây, mọi thay đổi đều là **thay đổi dữ liệu**. Bây giờ giả sử nhóm sản phẩm muốn lưu **ngày hoàn thành** của mỗi lượt đăng ký. Cấu trúc `enrollments` cần thêm một trường mới.

```sql
ALTER TABLE enrollments
ADD COLUMN completed_at DATE;
```

Đây là **thay đổi lược đồ**: bảng `enrollments` giờ có **sáu thuộc tính**, thay vì năm. Các dòng cũ vẫn tồn tại, nhưng có thêm cột `completed_at`, ban đầu là `NULL` nếu chưa có dữ liệu hoàn thành được gán; các ứng dụng đọc trường mới phải hiểu ý nghĩa `NULL`.

Sau đó có thể ghi nhận ngày hoàn thành cho một đăng ký:

```sql
UPDATE enrollments
SET completed_at = DATE '2026-12-12'
WHERE student_id = 'HV02'
  AND course_id = 'KH10';
```

Thứ tự thao tác:

1. `ALTER TABLE` **đổi lược đồ** để cho phép lưu thông tin mới.
2. `UPDATE` **đổi dữ liệu** của một bản ghi theo lược đồ đã mở rộng.

Việc thêm cột chỉ là ví dụ đơn giản. Đổi kiểu dữ liệu, tách một bảng thành hai bảng, thêm khóa ngoại hay sửa ràng buộc có thể cần **di chuyển và kiểm tra dữ liệu hiện có**. Trong thực tế, một thao tác DDL cũng có thể làm dữ liệu cũ được gán giá trị mặc định, chuyển đổi định dạng hoặc bị từ chối nếu dữ liệu đang có không đáp ứng ràng buộc mới. Vì thế, “DDL đổi cấu trúc, DML đổi dữ liệu” là **cách phân biệt mục đích chủ yếu**, không phải bảo đảm rằng DDL không bao giờ tác động đến dữ liệu.

### Bảng so sánh DDL, DML và truy vấn

| Hoạt động | Ví dụ SQL | Điều thay đổi |
|---|---|---|
| Tạo bảng | `CREATE TABLE` | Lược đồ |
| Thêm cột | `ALTER TABLE ... ADD COLUMN` | Lược đồ; có thể ảnh hưởng cách đọc/dữ liệu cũ |
| Chèn đăng ký | `INSERT` | Trạng thái dữ liệu |
| Cập nhật tiến độ | `UPDATE` | Trạng thái dữ liệu |
| Xóa một dòng | `DELETE` | Trạng thái dữ liệu |
| Đọc dữ liệu | `SELECT` | Quan sát kết quả từ trạng thái mà giao dịch nhìn thấy |
| Thêm chỉ mục | `CREATE INDEX` | Cấu trúc truy cập vật lý/metadata, thường giữ nguyên mô hình hàng và cột logic |

Việc **thêm chỉ mục** không phải là thêm cột nghiệp vụ. Một truy vấn có thể nhận cùng kết quả trước và sau khi tạo chỉ mục, dù kế hoạch thực thi, dung lượng lưu trữ và chi phí cập nhật khác nhau.

## 6. Lược đồ quy định trạng thái hợp lệ như thế nào?

Một trạng thái dữ liệu được gọi là **hợp lệ (valid/consistent state)** khi các giá trị trong đó đáp ứng những ràng buộc đang được áp dụng. Các ràng buộc phổ biến trong mô hình quan hệ gồm:

| Ràng buộc | Ý nghĩa | Ví dụ trong bài |
|---|---|---|
| **Miền/kiểu dữ liệu** | Giá trị phải thuộc kiểu được khai báo | `progress_pct` là `SMALLINT` |
| **NOT NULL** | Cột bắt buộc có giá trị | `full_name` không được `NULL` |
| **Khóa chính** | Mỗi hàng có định danh duy nhất và không `NULL` | `students.student_id` |
| **Khóa ngoại** | Giá trị liên kết phải tham chiếu hợp lệ | `enrollments.course_id` tham chiếu `courses` |
| **UNIQUE** | Các tổ hợp giá trị được yêu cầu là duy nhất | Cặp học viên–khóa trong `enrollments` được bảo vệ bởi khóa chính ghép |
| **CHECK** | Giá trị phải thỏa điều kiện | Tiến độ từ 0 đến 100 |
| **Quy tắc nghiệp vụ bổ sung** | Đảm bảo những điều kiện ngoài ràng buộc đơn giản | `COMPLETED` có thực sự đồng nghĩa 100% tiến độ hay không? |

### Ví dụ trạng thái không hợp lệ

Các lệnh dưới đây là **ví dụ riêng lẻ**; không chạy nối tiếp với kỳ vọng thành công. Trong lược đồ đã khai báo, mỗi lệnh sẽ bị từ chối nếu không thay đổi quy tắc hoặc dữ liệu liên quan.

```sql
-- Không có khóa học KH99:
INSERT INTO enrollments
    (student_id, course_id, enrolled_at, status, progress_pct)
VALUES
    ('HV01', 'KH99', DATE '2026-12-12', 'ACTIVE', 0);

-- Tiến độ nằm ngoài khoảng 0..100:
UPDATE enrollments
SET progress_pct = 150
WHERE student_id = 'HV01' AND course_id = 'KH10';

-- Cặp HV01-KH10 đã tồn tại:
INSERT INTO enrollments
    (student_id, course_id, enrolled_at, status, progress_pct)
VALUES
    ('HV01', 'KH10', DATE '2026-12-13', 'ACTIVE', 0);
```

Các trường hợp này lần lượt vi phạm **khóa ngoại**, **CHECK** và **khóa chính ghép**. Nếu một lệnh lỗi trong giao dịch, cách xử lý và khôi phục giao dịch phụ thuộc DBMS; ví dụ PostgreSQL yêu cầu xử lý giao dịch đã rơi vào trạng thái lỗi (thường bằng `ROLLBACK`) trước khi tiếp tục bình thường.

Lưu ý hai giới hạn:

1. **Ràng buộc trong DBMS chỉ kiểm tra điều được khai báo.** Lược đồ hiện tại cho phép `status = 'COMPLETED'` và `progress_pct = 20`, vì chưa có quy tắc ràng buộc hai trường đó với nhau. Nếu nghiệp vụ cấm, cần bổ sung điều kiện phù hợp hoặc thực thi trong ứng dụng/giao dịch.
2. **Một số ràng buộc có thể được trì hoãn đến cuối giao dịch** ở những DBMS có hỗ trợ. Do đó, khi nói một trạng thái hợp lệ, thường đang xét trạng thái quan sát được theo quy tắc nhất quán và thời điểm kiểm tra ràng buộc tương ứng.

### Ràng buộc giữa các bảng quan trọng hơn kiểm tra từng dòng

Giả sử muốn xóa `courses.KH10` nhưng các đăng ký `enrollments` vẫn tham chiếu đến khóa đó. Với khóa ngoại mặc định trong PostgreSQL, thao tác xóa sẽ bị từ chối nếu quan hệ phụ thuộc còn tồn tại. Điều này bảo vệ trạng thái **của cả cơ sở dữ liệu**, không chỉ của bảng `courses`.

Nếu nghiệp vụ muốn xóa dây chuyền, giữ lịch sử hay đánh dấu ngừng hoạt động, phải quyết định rõ trong thiết kế. Không nên tự động dùng `ON DELETE CASCADE` chỉ vì thao tác xóa thuận tiện.

## 7. “Tại một thời điểm” khi có giao dịch đồng thời nghĩa là gì?

Trong ví dụ tuần tự phía trên, `t0` và `t1` dễ hình dung. Nhưng hệ thống thực tế có thể có nhiều kết nối cùng đọc và cập nhật. Một người truy vấn khi giao dịch của người khác đang thực hiện sẽ thấy gì?

**Câu trả lời phụ thuộc cơ chế kiểm soát đồng thời và mức cô lập (isolation level)** của DBMS. Trong các DBMS có kiểm soát phiên bản dữ liệu (MVCC), một câu `SELECT` có thể đọc **ảnh chụp nhất quán** của những phiên bản bản ghi phù hợp với giao dịch; nó không nhất thiết đọc mọi thay đổi vừa diễn ra trên máy chủ.

### Ví dụ: người đọc và người cập nhật

- **Giao dịch A** bắt đầu thay `HV01/KH10` từ 40 lên 60 nhưng **chưa commit**.
- **Giao dịch B** chạy câu `SELECT` kiểm tra tiến độ.
- Sau đó giao dịch A **commit** và B chạy `SELECT` lần nữa.

Ở PostgreSQL với mức mặc định **READ COMMITTED**:

- Mỗi câu truy vấn đọc có ảnh chụp riêng tại thời điểm bắt đầu câu lệnh.
- Một câu `SELECT` thông thường không thấy cập nhật **chưa commit** của giao dịch khác.
- Hai câu `SELECT` liên tiếp trong cùng giao dịch có thể thấy **hai kết quả khác nhau** nếu giữa chúng giao dịch khác đã commit.

Vì thế, “trạng thái tại một thời điểm” trong thao tác quan sát không thể hiểu đơn giản là **toàn bộ hàng đang nằm trên đĩa tại đúng giờ đồng hồ X**. Phải biết **giao dịch nào, câu lệnh nào và quy tắc hiển thị nào** đang áp dụng.

### Khi cần ảnh chụp ổn định qua nhiều câu đọc

Với PostgreSQL, một ví dụ đọc báo cáo trong giao dịch `REPEATABLE READ` là:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS so_luot_dang_ky
FROM enrollments;

SELECT status, COUNT(*) AS so_luot
FROM enrollments
GROUP BY status;

COMMIT;
```

Các câu đọc trong giao dịch này thường quan sát cùng một ảnh chụp dữ liệu đã commit của các giao dịch khác (và vẫn nhìn thấy thay đổi do chính giao dịch của mình thực hiện). Điều đó thuận lợi khi cần **hai phép tổng hợp tương ứng cùng một trạng thái quan sát**. Quy tắc chính xác khác nhau giữa các DBMS và mức cô lập; không nên mặc định mọi cơ sở dữ liệu dùng cùng cách đọc.

**Giao dịch** hỗ trợ tính nguyên tử và tính nhất quán theo các điều kiện áp dụng. Trong ví dụ cập nhật tiến độ và thêm đăng ký ở phần 4, nếu cả hai thao tác cần thành công như một đơn vị nghiệp vụ, `BEGIN ... COMMIT` giúp tránh công bố trạng thái đã cập nhật một nửa trong trường hợp có lỗi. Nhưng logic ứng dụng vẫn phải xử lý ngoại lệ, xung đột và khả năng thử lại.

### Trạng thái hiện hành, ảnh chụp và bản sao lưu

| Khái niệm | Nội dung |
|---|---|
| **Trạng thái cơ sở dữ liệu** | Dữ liệu của các quan hệ ở một thời điểm xét, theo mô hình logic |
| **Ảnh chụp truy vấn (query/transaction snapshot)** | Tập phiên bản dữ liệu mà truy vấn/giao dịch được phép nhìn thấy theo quy tắc cô lập |
| **Bản sao lưu (backup)** | Dữ liệu và thông tin cần thiết được lưu để khôi phục về một mốc có thể xác định; thường phải kết hợp dữ liệu, metadata và nhật ký phù hợp |
| **Lịch sử thay đổi (audit/event log)** | Chuỗi thay đổi hoặc sự kiện được ghi lại để truy vết, nếu hệ thống có thiết kế lưu lịch sử |

Không phải cơ sở dữ liệu nào cũng tự động lưu **mọi trạng thái đã qua** để truy vấn lại bất cứ lúc nào. Nếu cần kiểm toán hoặc tái dựng dữ liệu theo thời điểm, phải thiết kế lịch sử, sao lưu hoặc cơ chế phiên bản phù hợp; đừng nhầm truy vấn một bảng hiện tại với việc sở hữu toàn bộ lịch sử của nó.

## 8. Lược đồ và trạng thái trong view, chỉ mục và kho dữ liệu

### View có lược đồ, kết quả quan sát có thể thay đổi

Ví dụ tạo một **view** đọc các đăng ký đang hoạt động:

```sql
CREATE VIEW active_enrollments AS
SELECT student_id, course_id, progress_pct
FROM enrollments
WHERE status = 'ACTIVE';
```

Định nghĩa view mô tả **cách tạo tập kết quả**. Một view thông thường trong PostgreSQL **không tự lưu các hàng kết quả cố định**; truy vấn view về sau thường phản ánh trạng thái của bảng nền mà giao dịch được phép nhìn thấy.

Ở `t0`, view có một dòng cho `HV01/KH10` với tiến độ 40. Ở `t1`, view có hai dòng cho `HV01`, tiến độ 60 và 0. **Định nghĩa view không thay đổi nhưng kết quả truy vấn view thay đổi.**

**Materialized view** là trường hợp khác: nó lưu dữ liệu kết quả theo thời điểm làm mới, nên có thể chưa phản ánh thay đổi mới nhất ở các bảng nguồn. Phải hiểu lịch làm mới trước khi xem kết quả như trạng thái hiện hành.

### Chỉ mục không làm đổi ý nghĩa dữ liệu nghiệp vụ

Tạo chỉ mục, ví dụ:

```sql
CREATE INDEX idx_enrollments_status
ON enrollments (status);
```

có thể giúp truy vấn lọc theo trạng thái tùy kích thước và phân bố dữ liệu. Chỉ mục là cấu trúc truy cập do DBMS quản lý. Nó **không làm tăng số đăng ký, không thay trạng thái `ACTIVE` thành `COMPLETED` và không sửa ý nghĩa của lược đồ quan hệ**.

### Kho dữ liệu có thể chứa trạng thái được chốt theo kỳ

Hệ thống giao dịch thường lưu **trạng thái hiện tại cần cho thao tác nghiệp vụ**. Kho dữ liệu phục vụ phân tích có thể lưu những bảng sự kiện, bảng chiều và **ảnh chụp theo ngày/tháng**. Khi đó cần định nghĩa rõ:

- Mốc dữ liệu được trích xuất và thời gian tải.
- “Số học viên đang học” là số **người duy nhất** hay số **lượt đăng ký**.
- Báo cáo phản ánh **trạng thái hiện tại**, **trạng thái chốt cuối ngày** hay **lịch sử thay đổi**.
- Việc dữ liệu đến muộn hoặc điều chỉnh sau kỳ báo cáo được xử lý ra sao.

**Một truy vấn đúng cú pháp chưa đủ tạo thông tin đúng** nếu người phân tích không biết trạng thái nào đã được lấy làm nguồn.

## 9. Vì sao phân biệt lược đồ và trạng thái quan trọng trong thực tế?

### Khi phát triển ứng dụng

API có thể cam kết trả về các trường `student_id`, `course_id`, `status`, `progress_pct`. Khi số đăng ký tăng, **dữ liệu thay đổi** nhưng ứng dụng vẫn đọc theo cùng hợp đồng. Khi đổi tên cột hoặc đổi cách biểu diễn tiến độ, **hợp đồng lược đồ thay đổi** và có thể cần sửa mã ứng dụng hoặc cung cấp giao diện tương thích.

### Khi thiết kế và chuẩn hóa

Một lược đồ lặp tên khóa học trong hàng nghìn dòng đăng ký dễ gặp bất thường cập nhật. Chuẩn hóa có thể tách bảng `courses` riêng; đây là **quyết định thay đổi cấu trúc**, thường kèm di chuyển dữ liệu trạng thái hiện có sang cấu trúc mới.

### Khi kiểm thử phần mềm

Có ít nhất hai nhóm kiểm tra khác nhau:

| Kiểm tra lược đồ | Kiểm tra trạng thái và thao tác |
|---|---|
| Có đủ bảng, cột và kiểu không? | Tập dữ liệu mẫu có phản ánh đúng nghiệp vụ không? |
| Khóa và ràng buộc có đúng không? | Chèn, cập nhật, xóa có tạo trạng thái hợp lệ không? |
| Thay đổi lược đồ có tương thích ứng dụng không? | Hai giao dịch đồng thời có gây mất cập nhật hoặc trùng đăng ký không? |
| Chỉ mục có phù hợp mẫu truy vấn không? | Truy vấn trả kết quả đúng với trạng thái nhìn thấy không? |

### Khi triển khai thay đổi lược đồ

Một cách tiếp cận an toàn thường là **mở rộng → chuyển dữ liệu/ứng dụng → thu gọn**:

1. Bổ sung cấu trúc mới ở dạng tương thích khi có thể.
2. Chuyển đổi dữ liệu cũ và kiểm tra số lượng bản ghi, khóa, giá trị, quan hệ.
3. Đổi đường đọc/ghi của ứng dụng, bảo vệ các giao dịch phát sinh trong thời gian chuyển tiếp.
4. Chỉ bỏ cấu trúc cũ khi không còn phụ thuộc, đã xác minh khả năng sao lưu/khôi phục và kết quả nghiệp vụ.

Khi chỉ cập nhật trạng thái dữ liệu thông thường, không cần thực hiện toàn bộ quy trình đổi lược đồ này. Dù vậy, vẫn cần kiểm soát giao dịch, quyền truy cập, tính hợp lệ và lịch sử thay đổi theo yêu cầu.

## 10. Các nhầm lẫn thường gặp

| Nhận định sai hoặc chưa đủ | Cách hiểu chính xác hơn |
|---|---|
| “Lược đồ là toàn bộ các hàng trong bảng.” | Lược đồ mô tả **cấu trúc và quy tắc**; các hàng là **thể hiện dữ liệu**. |
| “Thêm một học viên là thay lược đồ.” | Nếu bảng và các quy tắc không đổi, `INSERT` chỉ tạo **trạng thái dữ liệu mới**. |
| “Mỗi bảng luôn có số cột và số hàng cố định.” | Số cột phụ thuộc lược đồ đang áp dụng; số hàng thay đổi khi thêm/xóa dữ liệu. |
| “Lược đồ có khóa ngoại thì mọi cập nhật đều hợp lệ.” | Khóa ngoại chỉ bảo vệ một số điều kiện tham chiếu; còn kiểu, khóa, CHECK và quy tắc nghiệp vụ khác. |
| “Hai lần chạy cùng một SELECT phải cho kết quả như nhau.” | Kết quả có thể khác nếu trạng thái mà mỗi lần truy vấn quan sát được đã đổi. |
| “Đếm số dòng SELECT là đo toàn bộ kích thước cơ sở dữ liệu.” | Kết quả có thể lọc, nối hoặc tổng hợp; nó không biểu thị mọi hàng trong toàn cơ sở dữ liệu. |
| “READ COMMITTED giữ cùng một snapshot suốt giao dịch.” | Ở PostgreSQL, mỗi câu lệnh trong READ COMMITTED có thể có ảnh chụp khác nhau. |
| “CREATE INDEX tạo thêm dữ liệu nghiệp vụ.” | Chỉ mục là cấu trúc hỗ trợ truy cập, thường không đổi hàng, cột hay nội dung nghiệp vụ. |
| “Tạo view xong thì dữ liệu hiển thị không bao giờ thay.” | View thông thường phản ánh trạng thái bảng nền khi được truy vấn; materialized view có cách làm mới riêng. |
| “Cứ có dữ liệu hiện tại là có thể xem lại trạng thái của bất kỳ ngày nào.” | Muốn truy vết trạng thái quá khứ cần cơ chế lịch sử, snapshot, sao lưu hoặc thiết kế lưu thời gian tương ứng. |

## 11. Tự kiểm tra

**Câu 1.** Xét `STUDENTS(student_id, full_name)`. Nếu có 1.200 hàng, bậc và lực lượng của thể hiện hiện tại lần lượt là bao nhiêu?

**Câu 2.** Khi `HV01` từ tiến độ 40 lên 60, lược đồ hay trạng thái dữ liệu thay đổi? Vì sao?

**Câu 3.** Nêu ít nhất ba ví dụ về thao tác làm thay đổi lược đồ quan hệ.

**Câu 4.** Ở `t0` bảng `enrollments` có 2 hàng; ở `t1` có 3 hàng. Có kết luận được bảng đã thêm cột mới không?

**Câu 5.** Vì sao cập nhật tiến độ thành 150 sẽ bị từ chối trong ví dụ DDL? Trạng thái `status='COMPLETED'` và `progress_pct=20` có bị lược đồ hiện tại từ chối không?

**Câu 6.** Một báo cáo thực hiện hai truy vấn `SELECT` trong giao dịch PostgreSQL `READ COMMITTED`. Giữa hai câu, người dùng khác commit một đăng ký mới. Hai câu có nhất thiết thấy cùng một trạng thái không?

**Câu 7.** Khi thêm cột `completed_at`, những hàng cũ và chương trình đọc dữ liệu cần chú ý điều gì?

**Câu 8.** Một view đọc dữ liệu `ACTIVE` trả về nhiều hàng hơn hôm qua dù câu `CREATE VIEW` không đổi. Giải thích hiện tượng này.

### Đáp án gợi ý

1. **Bậc = 2** (hai thuộc tính), **lực lượng = 1.200** (số bộ giá trị ở thời điểm được quan sát).
2. **Trạng thái dữ liệu** thay đổi, vì các cột, kiểu, khóa và ràng buộc được giữ nguyên; chỉ giá trị tiến độ của một dòng đổi.
3. Ví dụ: `CREATE TABLE`, `ALTER TABLE ... ADD COLUMN`, thêm/bỏ ràng buộc khóa, đổi kiểu cột, `DROP TABLE`. Một số thay đổi đòi hỏi di chuyển dữ liệu.
4. **Không.** Số hàng thay đổi là thay đổi lực lượng của thể hiện, không suy ra số thuộc tính thay đổi.
5. `150` vi phạm `CHECK (progress_pct BETWEEN 0 AND 100)`. Cặp `COMPLETED` và `20` **chưa bị cấm** trong DDL, vì không có ràng buộc liên kết hai trường.
6. **Không nhất thiết.** Ở PostgreSQL, READ COMMITTED dùng ảnh chụp theo câu lệnh; câu sau có thể nhìn thấy commit mới.
7. Hàng cũ có thể nhận `NULL` nếu chưa được điền giá trị ngày hoàn thành; truy vấn và ứng dụng cần xử lý trường này, kiểm thử và chuyển dữ liệu nếu cần ràng buộc mới.
8. **Kết quả view** phụ thuộc trạng thái quan hệ nền tại thời điểm truy vấn. Thêm đăng ký `ACTIVE` sẽ làm kết quả tăng dù định nghĩa view không đổi.

## Ghi nhớ

- **Lược đồ quan hệ** định nghĩa tên quan hệ, thuộc tính, miền giá trị và ràng buộc; **thể hiện quan hệ** là các bộ giá trị thực tế tại một thời điểm.
- **Lược đồ cơ sở dữ liệu** mô tả cấu trúc và quan hệ của toàn bộ cơ sở dữ liệu; **trạng thái cơ sở dữ liệu** là dữ liệu thực có trong các quan hệ tại thời điểm xét.
- **DDL** chủ yếu thay đổi cấu trúc; **DML** thay đổi nội dung. Tác động thực tế của thay đổi lược đồ có thể cần chuyển đổi dữ liệu.
- **Ràng buộc** giúp phân biệt trạng thái hợp lệ với trạng thái không hợp lệ, nhưng chỉ thực thi được những điều kiện đã được thiết kế hoặc khai báo phù hợp.
- Khi có nhiều giao dịch, hãy xác định **thời điểm và cách quan sát** (snapshot, isolation) trước khi khẳng định một truy vấn phản ánh “trạng thái hiện tại”.
- Phân biệt rõ **lược đồ**, **trạng thái** và **lịch sử** giúp thiết kế bảng, viết SQL, kiểm thử đồng thời và xây dựng báo cáo đáng tin cậy.
