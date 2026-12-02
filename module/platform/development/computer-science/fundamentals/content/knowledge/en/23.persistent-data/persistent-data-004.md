# Mô hình quan hệ: bảng, hàng, cột, khóa và ràng buộc

## 1. Tại sao dữ liệu bền vững cần có cấu trúc?

Một nền tảng học tập có thể lưu thông tin về **học viên**, **khóa học** và **lượt đăng ký**. Ban đầu ta có thể viết tất cả vào một tệp văn bản:

~~~text
ST001 | Nguyễn An   | CS101 | Cơ sở khoa học máy tính | 8.5
ST002 | Trần Bình   | CS101 | Cơ sở khoa học máy tính | 9.0
ST001 | Nguyễn An   | OS201 | Hệ điều hành           | 7.5
~~~

Cách này dễ xem, nhưng đặt ra nhiều câu hỏi:

- Nếu học viên đổi tên, phải sửa bao nhiêu dòng?
- Nếu hai học viên cùng tên, làm sao biết dòng nào thuộc người nào?
- Có thể đăng ký một khóa học **chưa tồn tại** không?
- Điều gì xảy ra nếu nhập điểm **12.5** trong thang 0–10?
- Có thể thêm khóa học **chưa có người đăng ký** không?
- Khi hai yêu cầu ghi cùng lúc, làm sao giữ dữ liệu nhất quán?
- Sau khi tắt chương trình, các thông tin có còn tồn tại và truy vấn được không?

**Mô hình quan hệ (relational model)** cung cấp một cách tổ chức dữ liệu thành những **quan hệ** có cấu trúc, định nghĩa **thuộc tính**, **khóa** và **ràng buộc**. Cơ sở dữ liệu quan hệ cùng hệ quản trị cơ sở dữ liệu (DBMS) giúp duy trì cấu trúc đó khi chương trình lưu, cập nhật và truy vấn dữ liệu.

Bài thuộc chương **Dữ liệu bền vững** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung kết nối khái niệm toán học về tập hợp, logic vị từ và quan hệ với cách tổ chức dữ liệu của chương trình, cấu trúc dữ liệu, hệ điều hành, lưu trữ, API và cơ sở dữ liệu trong các bài toán thực tế.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích **quan hệ, bộ, thuộc tính, miền giá trị, lược đồ và thể hiện**.
2. Phân biệt mô hình quan hệ toán học với cách SQL dùng **bảng và hàng**.
3. Xác định **khóa ứng viên, siêu khóa, khóa chính, khóa thay thế, khóa tự nhiên và khóa ghép**.
4. Hiểu **khóa ngoại** và tính toàn vẹn tham chiếu.
5. Sử dụng **NOT NULL, UNIQUE, PRIMARY KEY, FOREIGN KEY, CHECK, DEFAULT** đúng vai trò.
6. Thiết kế các mối quan hệ **một–một, một–nhiều, nhiều–nhiều**.
7. Nhận biết **NULL**, logic ba giá trị và những bẫy trong SQL.
8. Mô hình hóa dữ liệu học viên–khóa học–đăng ký bằng các câu lệnh SQL.
9. Giải thích vì sao chuẩn hóa giúp giảm **lặp dữ liệu và bất thường cập nhật**.
10. Phân biệt ràng buộc logic, chỉ mục vật lý, giao dịch và xác thực ở tầng ứng dụng.
11. Đề xuất một quy trình thiết kế, kiểm thử và tiến hóa lược đồ cơ sở dữ liệu.

### 1.2. Phạm vi các ví dụ

Các ví dụ SQL hoàn chỉnh trong bài hướng tới **PostgreSQL**, dùng một số cú pháp như `BIGSERIAL`, `TIMESTAMPTZ` và `RETURNING`. Nhiều ý tưởng cũng có trong chuẩn SQL và DBMS khác, nhưng cú pháp, quy tắc `NULL`, tính năng `CHECK`, hành động tham chiếu, chỉ mục và giao dịch có thể khác theo hệ thống hoặc phiên bản.

**Không mặc định rằng mọi đoạn SQL PostgreSQL chạy nguyên văn trên SQLite, MySQL, SQL Server hay Oracle.** Khi triển khai thật, phải kiểm tra tài liệu của DBMS đang sử dụng.

## 2. Mô hình quan hệ: từ tập hợp đến bảng

Trong mô hình quan hệ cổ điển, một **quan hệ (relation)** có thể xem là một tập các **bộ (tuples)** trên các **thuộc tính (attributes)** xác định.

Ví dụ quan hệ `Students`:

| student_id | student_code | full_name |
| --- | --- | --- |
| 1 | ST001 | Nguyễn An |
| 2 | ST002 | Trần Bình |
| 3 | ST003 | Lê Chi |

Ở góc nhìn đơn giản:

- **Quan hệ:** tập thông tin `Students`.
- **Thuộc tính:** `student_id`, `student_code`, `full_name`.
- **Bộ:** một dòng đầy đủ, chẳng hạn `(1, "ST001", "Nguyễn An")`.
- **Miền giá trị:** loại giá trị hợp lệ cho từng thuộc tính; ví dụ mã học viên là chuỗi theo quy tắc của tổ chức.
- **Lược đồ:** định nghĩa tên quan hệ, thuộc tính, miền/kiểu và các ràng buộc.

### 2.1. Mô tả bằng ký hiệu

Một lược đồ quan hệ có thể được viết:

\[
Students(student\_id,\ student\_code,\ full\_name).
\]

Quan hệ ở một thời điểm nhất định là một tập các bộ phù hợp với lược đồ. Nếu dùng ký hiệu toán học:

\[
Students\subseteq D_{id}\times D_{code}\times D_{name}.
\]

Ở đây `D` là các miền giá trị tương ứng. Điều này nêu lên ý tưởng rằng mọi bộ phải có thuộc tính đúng miền và tuân các ràng buộc được định nghĩa.

### 2.2. Khác biệt quan trọng với bảng SQL

**Quan hệ toán học là một tập**, nên không chứa hai bộ giống hệt nhau và không có thứ tự dòng cố hữu. **Kết quả bảng/truy vấn SQL** thường dùng **bag/multiset semantics**, nên có thể chứa các hàng trùng nếu không ràng buộc hoặc không dùng `DISTINCT`.

Ví dụ:

~~~sql
SELECT course_id
FROM enrollments;
~~~

Có thể trả nhiều dòng `course_id` giống nhau vì nhiều học viên đăng ký cùng khóa. Đây là hành vi bình thường của SQL, không phải lỗi mô hình.

Muốn danh sách giá trị `course_id` khác nhau:

~~~sql
SELECT DISTINCT course_id
FROM enrollments;
~~~

### 2.3. Thứ tự dòng không được bảo đảm

Khi xem một bảng bằng công cụ, dữ liệu có thể trông như được lưu theo thứ tự tăng dần ID. Nhưng truy vấn SQL **không bảo đảm thứ tự dòng** nếu thiếu `ORDER BY`.

~~~sql
SELECT student_code, full_name
FROM students
ORDER BY student_code;
~~~

Việc một bảng có chỉ mục hoặc khóa chính **không thay thế** cho `ORDER BY` khi ứng dụng yêu cầu thứ tự kết quả.

### 2.4. Tên cột và vị trí cột

Mô hình logic dựa trên ý nghĩa của **thuộc tính được đặt tên**; ứng dụng không nên phụ thuộc mù quáng vào “cột thứ ba là email”. Trong SQL, kết quả truy vấn có **thứ tự cột** theo danh sách `SELECT`; điều này khác chuyện dòng có thứ tự.

Hạn chế dựa vào `SELECT *` trong các hợp đồng API và thay đổi lược đồ lâu dài: thêm cột mới có thể làm ứng dụng nhận nhiều dữ liệu hơn hoặc thay đổi hình dạng kết quả.

## 3. Lược đồ (schema) và dữ liệu hiện có (instance)

**Schema** mô tả điều gì **có thể** tồn tại và những quy tắc nó phải thỏa. **Instance** là tập dữ liệu **hiện đang tồn tại** tại một thời điểm.

Ví dụ lược đồ đơn giản:

~~~text
Student:
  student_id: số nguyên, không NULL, duy nhất
  student_code: chuỗi, không NULL, duy nhất
  full_name: chuỗi, không NULL
~~~

Tại thời điểm A:

~~~text
(1, ST001, Nguyễn An)
(2, ST002, Trần Bình)
~~~

Tại thời điểm B, sau khi thêm học viên:

~~~text
(1, ST001, Nguyễn An)
(2, ST002, Trần Bình)
(3, ST003, Lê Chi)
~~~

**Lược đồ không đổi** trong ví dụ; **instance đổi** vì có thêm bộ dữ liệu.

### 3.1. Schema quan hệ khác schema namespace của DBMS

Trong PostgreSQL, từ `schema` cũng có nghĩa là **không gian tên** chứa bảng, view, hàm... Ví dụ `public.students`. Cần phân biệt:

- **Relational schema:** định nghĩa cấu trúc logic của quan hệ.
- **PostgreSQL schema namespace:** nhóm tên đối tượng ở mức DBMS.

Hai cách dùng liên quan nhưng không hoàn toàn đồng nghĩa.

### 3.2. DDL và DML

- **DDL (Data Definition Language):** định nghĩa/thay đổi cấu trúc, ví dụ `CREATE TABLE`, `ALTER TABLE`.
- **DML (Data Manipulation Language):** thao tác dữ liệu, ví dụ `INSERT`, `UPDATE`, `DELETE` và thường thảo luận `SELECT` trong nhóm thao tác truy vấn.

Một ứng dụng có thể chạy hàng triệu lệnh DML mà không cần đổi schema. Ngược lại, một thay đổi DDL có thể cần kế hoạch migration nếu dữ liệu cũ phải đáp ứng ràng buộc mới.

## 4. Bảng, hàng, cột và ý nghĩa nghiệp vụ

Một bảng quan hệ trong DBMS thường biểu diễn **một loại thực thể** hoặc **mối quan hệ giữa các thực thể**.

Ví dụ:

- `students`: học viên.
- `courses`: khóa học.
- `enrollments`: mối quan hệ một học viên đăng ký một khóa học.

### 4.1. Đặt tên theo ý nghĩa

~~~text
students
  student_id
  student_code
  full_name
  email

courses
  course_id
  course_code
  title

enrollments
  student_id
  course_id
  enrolled_at
  status
  score
~~~

Một **hàng** trong `students` đại diện một học viên; một **hàng** trong `enrollments` đại diện một sự kiện hoặc trạng thái đăng ký của **một cặp học viên–khóa học** theo quy tắc thiết kế.

Không nên tạo một bảng `data` chứa đủ thứ trường không liên quan chỉ vì mọi dữ liệu đều có thể lưu dưới dạng văn bản.

### 4.2. Thuộc tính phải có ngữ nghĩa xác định

Tên `date` không nói rõ là ngày sinh, ngày ghi danh hay ngày hoàn thành. Tên `registered_at` và `completed_at` giúp người đọc hiểu các sự kiện khác nhau.

Cần nêu **đơn vị** và **quy tắc** cho giá trị: `score` từ 0 đến 10 hay 0 đến 100, `duration` tính giây hay mili-giây, `amount` tính VND hay USD.

### 4.3. Cột không nên gom nhiều nghĩa

Một cột `contact` chứa lúc là email, lúc là số điện thoại, lúc là địa chỉ thường gây khó khăn cho validation và truy vấn. Tốt hơn nên phân tách thuộc tính hoặc mô hình hóa loại liên hệ rõ ràng.

Nếu dùng JSON cho dữ liệu biến đổi, vẫn phải xác định những quy tắc toàn vẹn mà ứng dụng hoặc DB phải thực thi. **Dùng cột JSON không làm các yêu cầu về khóa, tính đúng hoặc phạm vi dữ liệu biến mất.**

## 5. Miền giá trị, kiểu dữ liệu và tính nguyên tử

Trong mô hình quan hệ, một thuộc tính nhận giá trị từ **miền** phù hợp. DBMS dùng **data types** và constraints để biểu diễn một phần miền đó.

| Thuộc tính | Kiểu SQL minh họa | Quy tắc bổ sung |
| --- | --- | --- |
| `student_id` | `BIGINT` | Khóa chính, không âm theo quy ước nếu cần |
| `student_code` | `VARCHAR(30)` | Không NULL, duy nhất |
| `full_name` | `VARCHAR(200)` | Không NULL, tránh chuỗi trắng |
| `email` | `TEXT` | Không NULL, kiểm tra định dạng theo yêu cầu |
| `enrolled_at` | `TIMESTAMPTZ` | Thời điểm đăng ký |
| `score` | `NUMERIC(4,2)` | Có thể NULL, nếu có nằm trong [0, 10] |
| `status` | `TEXT` | Một giá trị trong tập trạng thái cho phép |

### 5.1. Kiểu dữ liệu chưa thể diễn đạt tất cả quy tắc

`NUMERIC(4,2)` giới hạn cách lưu một số có phần thập phân, **không tự khẳng định điểm nằm từ 0 đến 10**. Cần thêm `CHECK (score BETWEEN 0 AND 10)` theo hợp đồng.

`VARCHAR(30)` giới hạn độ dài theo quy tắc kiểu, nhưng **không tự kiểm tra** mã học viên có tiền tố `ST` hoặc có thực sự được cấp cho người đó không.

### 5.2. Tính nguyên tử phụ thuộc góc nhìn

Trong chuẩn hóa, **1NF** thường được dạy là mỗi ô chứa một giá trị nguyên tử theo miền đã chọn, thay vì danh sách nhiều giá trị trộn trong một ô.

Ví dụ một cột `course_codes` chứa:

~~~text
"CS101,OS201,DB301"
~~~

là biểu diễn không thuận lợi khi cần ràng buộc mỗi mã khóa học với bảng `courses` và tìm mọi người đăng ký một khóa. Một bảng `enrollments` riêng thể hiện quan hệ nhiều–nhiều rõ hơn.

Tuy nhiên, “nguyên tử” là khái niệm **tương đối với miền và thao tác cần hỗ trợ**. Một địa chỉ có thể được coi là chuỗi đơn lẻ đối với một ứng dụng chỉ cần hiển thị, nhưng phải phân tách nếu cần truy vấn theo tỉnh/thành hoặc mã bưu chính.

### 5.3. Chọn kiểu dữ liệu theo phép toán

- Số nguyên cho ID/đếm khi thích hợp.
- `NUMERIC` cho điểm/số tiền cần quy tắc thập phân chính xác.
- `TIMESTAMPTZ` cho thời điểm theo cách lưu/hiển thị múi giờ của PostgreSQL.
- `DATE` cho ngày không có thời gian.
- `BOOLEAN` cho điều kiện đúng/sai nếu không cần trạng thái bổ sung.

Tránh lưu mọi thứ ở `TEXT` rồi phụ thuộc vào ứng dụng tự parse: DB mất một phần khả năng kiểm tra miền, sắp xếp số học và tối ưu truy vấn.

## 6. Khóa: cách nhận diện một hàng mà không nhập nhằng

Một **khóa** dùng để nhận diện các bộ/hàng một cách duy nhất theo các quy tắc đã đặt.

Giả sử:

| student_id | student_code | full_name |
| --- | --- | --- |
| 1 | ST001 | Nguyễn An |
| 2 | ST002 | Nguyễn An |
| 3 | ST003 | Trần Bình |

`full_name` **không** phải thuộc tính nhận diện đáng tin vì hai học viên có thể cùng tên. `student_id` và `student_code` có thể được đặt ràng buộc duy nhất.

### 6.1. Siêu khóa (superkey)

**Superkey** là một tập thuộc tính có thể xác định duy nhất mỗi bộ trong mọi trạng thái hợp lệ của quan hệ.

Nếu `student_id` là khóa duy nhất, các tập:

~~~text
{student_id}
{student_id, full_name}
{student_id, student_code}
~~~

đều có thể là superkey. Nhưng những tập thêm thuộc tính không cần thiết thường **không tối thiểu**.

### 6.2. Khóa ứng viên (candidate key)

**Candidate key** là một **superkey tối thiểu**: bỏ bất cứ thuộc tính nào khỏi tập đó thì tập còn lại không còn bảo đảm tính duy nhất theo các ràng buộc đã cho.

Nếu cả `student_id` và `student_code` đều duy nhất, không NULL:

~~~text
{student_id}   : candidate key
{student_code} : candidate key
~~~

Bộ `{student_id, full_name}` không tối thiểu nên không phải candidate key trong tình huống đó.

### 6.3. Khóa chính (primary key)

Trong số các candidate key, thiết kế chọn một để làm **PRIMARY KEY**. Ví dụ:

~~~sql
CREATE TABLE students_minimal (
    student_id BIGINT PRIMARY KEY,
    student_code VARCHAR(30) NOT NULL UNIQUE,
    full_name VARCHAR(200) NOT NULL
);
~~~

Ở đây `student_id` là primary key; `student_code` là một candidate key khác do quy tắc `NOT NULL UNIQUE` áp dụng. Trong PostgreSQL, primary key bảo đảm các thành phần khóa **không NULL** và **duy nhất**.

### 6.4. Khóa thay thế (alternate key)

Candidate key **không được chọn làm primary key** thường gọi là alternate key. Với ví dụ trên, `student_code` là alternate key.

Đừng nhầm **alternate key** với **surrogate key**: surrogate là khóa nhân tạo/không xuất phát trực tiếp từ ý nghĩa nghiệp vụ.

### 6.5. Khóa không phải “cột thường có tên id”

Một cột `id` không tự trở thành khóa nếu không có ràng buộc phù hợp. Ngược lại, một khóa có thể gồm **nhiều cột**, và cột tên `student_code` vẫn là khóa ứng viên nếu mang quy tắc duy nhất theo miền.

Tên gọi chỉ gợi ý; **ràng buộc của schema mới là điều bảo đảm**.

## 7. Khóa tự nhiên, khóa thay thế nhân tạo và khóa ghép

### 7.1. Khóa tự nhiên (natural key)

Một **natural key** đến từ thuộc tính có ý nghĩa nghiệp vụ, ví dụ `student_code` khi trường bảo đảm mã học viên luôn duy nhất và ổn định.

Lợi ích: có ý nghĩa khi đọc dữ liệu và khi đồng bộ từ hệ thống nghiệp vụ. Rủi ro: quy tắc có thể thay đổi, mã có thể được cấp lại, có thể chứa dữ liệu nhạy cảm hoặc không ổn định đủ làm khóa chính.

### 7.2. Khóa nhân tạo (surrogate key)

Một **surrogate key** là định danh được hệ thống tạo ra, ví dụ số `student_id` tăng tự động hoặc UUID.

~~~sql
student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY
~~~

Đây là cú pháp PostgreSQL minh họa cách tạo ID; khóa vẫn cần ràng buộc primary key. ID được sinh ra **không tự mang ý nghĩa nghiệp vụ**.

### 7.3. Vì sao vẫn cần UNIQUE trên mã tự nhiên?

Nếu bảng dùng `student_id` làm surrogate PK, ứng dụng **vẫn phải** đặt `UNIQUE(student_code)` khi quy tắc nghiệp vụ cấm hai học viên có cùng mã.

Surrogate PK bảo vệ tính duy nhất của ID nhân tạo; nó **không ngăn** trùng những thuộc tính nghiệp vụ nếu không có ràng buộc riêng.

### 7.4. Khóa ghép (composite key)

Một hàng đăng ký có thể được nhận diện bằng **cặp** (`student_id`, `course_id`):

~~~sql
PRIMARY KEY (student_id, course_id)
~~~

Ý nghĩa: một học viên có **tối đa một lượt đăng ký cho một khóa học** theo mô hình này.

Ví dụ:

| student_id | course_id | Hợp lệ cùng tồn tại? |
| --- | --- | --- |
| 1 | 100 | Có |
| 1 | 101 | Có |
| 2 | 100 | Có |
| 1 | 100 | **Không**, trùng cặp khóa |

Chỉ đặt `UNIQUE(student_id)` sẽ sai nếu một học viên được đăng ký nhiều khóa. Chỉ đặt `UNIQUE(course_id)` cũng sai nếu một khóa có nhiều học viên.

### 7.5. Khi nghiệp vụ cho phép học lại nhiều lần

Nếu học viên có thể đăng ký **cùng khóa nhiều lượt**, khóa ghép hai cột trên không còn phù hợp cho việc lưu mọi lượt.

Có thể dùng:

~~~text
enrollment_id (surrogate primary key)
student_id
course_id
attempt_no
UNIQUE(student_id, course_id, attempt_no)
~~~

Hoặc thiết kế một khóa ghép ba cột khi phù hợp. **Chọn khóa dựa trên quy tắc nghiệp vụ**, không chỉ vì ví dụ mã ngắn.

## 8. Khóa ngoại (foreign key) và tính toàn vẹn tham chiếu

Một **foreign key (FK)** định nghĩa rằng giá trị cột hoặc nhóm cột ở bảng con phải **tham chiếu một giá trị khóa phù hợp** trong bảng cha, theo quy tắc `NULL` và hành động tham chiếu của DBMS.

Ví dụ:

~~~text
students
+------------+----------+
| student_id | name     |
+------------+----------+
| 1          | Nguyễn An|
| 2          | Trần Bình|
+------------+----------+

courses
+-----------+-------+
| course_id | title |
+-----------+-------+
| 100       | CS101 |
| 101       | OS201 |
+-----------+-------+

enrollments
+------------+-----------+
| student_id | course_id |
+------------+-----------+
| 1          | 100       |
| 1          | 101       |
| 2          | 100       |
+------------+-----------+
~~~

Trong `enrollments`:

- `student_id` tham chiếu `students.student_id`.
- `course_id` tham chiếu `courses.course_id`.

Nếu cố chèn `(student_id=999, course_id=100)` nhưng không có học viên 999, FK phải từ chối thao tác theo ràng buộc đang có hiệu lực.

### 8.1. Foreign key khác primary key

- **Primary key:** xác định duy nhất một hàng **trong chính bảng ấy**.
- **Foreign key:** tham chiếu hàng phù hợp **ở bảng khác hoặc cùng bảng**.

Một giá trị FK có thể lặp lại ở nhiều hàng: nhiều học viên cùng thuộc một khóa, hoặc một học viên đăng ký nhiều khóa. FK không mặc định là duy nhất.

### 8.2. Khóa ngoại có thể gồm nhiều cột

Giả sử bảng cha có khóa `(country_code, region_code)`, bảng con có thể tham chiếu **cả hai**:

~~~sql
FOREIGN KEY (country_code, region_code)
REFERENCES regions(country_code, region_code)
~~~

Những cột tham chiếu phải phù hợp với một khóa duy nhất/được DBMS cho phép ở phía cha. Với FK ghép cho phép `NULL`, quy tắc `MATCH SIMPLE` mặc định phổ biến có thể khiến ràng buộc không kiểm tra khi một thành phần ở phía con là `NULL`; cần cân nhắc `NOT NULL` hoặc `MATCH FULL` theo DBMS và ngữ nghĩa mong muốn.

### 8.3. FK có thể tham chiếu cùng bảng

Một cấu trúc cây như `employees(manager_id)` có thể có FK `manager_id` trỏ lại `employees(employee_id)`. Nhân viên cấp cao nhất có thể có `manager_id=NULL` nếu mô hình cho phép.

Điều này biểu diễn **quan hệ đệ quy**, nhưng FK chỉ bảo đảm manager tồn tại; nó **không tự ngăn chu trình quản lý** nếu nghiệp vụ cấm vòng lặp A quản lý B rồi B quản lý A.

### 8.4. Foreign key không phải JOIN

FK là **ràng buộc toàn vẹn**. `JOIN` là **phép kết hợp dữ liệu khi truy vấn**. SQL có thể JOIN hai bảng không khai báo FK, nhưng nếu quan hệ thật cần tính toàn vẹn tham chiếu thì khai báo FK giúp DB ngăn dữ liệu mồ côi.

## 9. Ràng buộc (constraints): các quy tắc dữ liệu không được vi phạm

**Constraint** là quy tắc DBMS kiểm tra khi dữ liệu được tạo hoặc thay đổi, theo thời điểm và hợp đồng của từng loại ràng buộc.

| Ràng buộc | Tác dụng | Lưu ý |
| --- | --- | --- |
| **NOT NULL** | Cột không được chứa `NULL` | Không cấm chuỗi rỗng `''` nếu không có quy tắc riêng |
| **UNIQUE** | Ngăn những giá trị hoặc bộ giá trị trùng theo ngữ nghĩa DB | Cách xử lý `NULL` có quy tắc riêng |
| **PRIMARY KEY** | Nhận diện duy nhất hàng, không NULL | Mỗi bảng SQL có tối đa một khai báo PK, có thể ghép nhiều cột |
| **FOREIGN KEY** | Giữ tham chiếu tới hàng cha hợp lệ | Có thể có hành động khi cha bị xóa/sửa khóa |
| **CHECK** | Điều kiện kiểm tra ở mức hàng hoặc biểu thức hỗ trợ | Trong SQL, biểu thức `UNKNOWN` có thể được chấp nhận |
| **DEFAULT** | Giá trị áp dụng khi cột bị bỏ qua hoặc dùng `DEFAULT` | **Không phải** phép kiểm tra toàn vẹn |
| **EXCLUDE** (PostgreSQL) | Ngăn các cặp hàng vi phạm quan hệ loại trừ được khai báo | Khả năng chuyên biệt; dùng khi cần quy tắc hơn UNIQUE |

### 9.1. NOT NULL không kiểm tra tính hữu ích của chuỗi

~~~sql
full_name VARCHAR(200) NOT NULL
~~~

Đoạn này cấm `NULL` nhưng vẫn có thể chấp nhận `''` hoặc `'   '`. Nếu nghiệp vụ cấm tên chỉ gồm khoảng trắng:

~~~sql
full_name VARCHAR(200) NOT NULL
    CHECK (length(btrim(full_name)) > 0)
~~~

Hàm `btrim` thuộc PostgreSQL. Cần xác định cách xử lý Unicode whitespace theo yêu cầu thật; ví dụ này chỉ xử lý loại ký tự trắng mà hàm mặc định loại bỏ.

### 9.2. UNIQUE và giá trị rỗng

~~~sql
email TEXT NOT NULL UNIQUE
~~~

Nếu email luôn bắt buộc, kết hợp `NOT NULL` với `UNIQUE` thể hiện rõ hai quy tắc:

- Mọi học viên phải có email.
- Không có hai hàng có cùng email **theo phép so sánh duy nhất của DB**.

Nếu chỉ đặt `UNIQUE(email)` mà cho phép `NULL`, PostgreSQL theo mặc định **có thể cho nhiều hàng mang `NULL`**. Muốn xử lý khác phải dùng tính năng phù hợp hoặc thiết kế ràng buộc riêng.

### 9.3. CHECK có thể nhận UNKNOWN

~~~sql
score NUMERIC(4,2)
    CHECK (score BETWEEN 0 AND 10)
~~~

Với `score=NULL`, phép `BETWEEN` cho kết quả `UNKNOWN` theo logic SQL; ràng buộc `CHECK` thông thường **không bác bỏ giá trị UNKNOWN**. Muốn bắt buộc có điểm, cần thêm `NOT NULL` hoặc điều kiện tường minh phù hợp.

### 9.4. DEFAULT không có nghĩa cột luôn hợp lệ

~~~sql
status TEXT NOT NULL DEFAULT 'enrolled'
~~~

Giá trị mặc định được dùng khi `INSERT` bỏ qua cột hoặc nêu `DEFAULT`. Nhưng nếu gửi `status='unknown'`, khai báo trên **không tự cấm** trạng thái đó. Cần `CHECK (status IN (...))` hoặc cấu trúc bảng tham chiếu/mô hình trạng thái thích hợp.

### 9.5. Constraint được đặt tên giúp sửa lỗi và migration

~~~sql
CONSTRAINT enrollments_score_range
    CHECK (score IS NULL OR score BETWEEN 0 AND 10)
~~~

Khi DB báo vi phạm, tên constraint giúp đọc log và biết quy tắc nào thất bại. Đặt tên có chủ đích cũng hữu ích khi viết migration thay đổi/rút một constraint.

### 9.6. Không phải mọi quy tắc nghiệp vụ diễn đạt được bằng CHECK

Ví dụ “tổng tín chỉ đăng ký của học viên trong kỳ không vượt 24” phụ thuộc **nhiều hàng và nhiều bảng**. Một `CHECK` thông thường trên từng hàng không tự diễn đạt an toàn quy tắc đó.

Có thể cần **transaction, khóa, trigger, bảng tổng hợp và mức cô lập phù hợp**, hoặc tái thiết kế dữ liệu để ràng buộc trở thành một phép kiểm tra nguyên tử.

## 10. Lược đồ PostgreSQL hoàn chỉnh cho nền tảng học tập

Ta thiết kế ba bảng:

- `students`: học viên.
- `courses`: khóa học.
- `enrollments`: bản ghi đăng ký, **một cặp học viên–khóa học duy nhất**.

**Quy ước nghiệp vụ của ví dụ:**

1. `student_code`, `course_code` và `email` là duy nhất.
2. Điểm nằm từ **0 đến 10**, có tối đa hai chữ số thập phân.
3. Trạng thái đăng ký thuộc `enrolled`, `completed`, `cancelled`.
4. Khi `completed`, phải có `score` và `completed_at`.
5. Khi chưa `completed`, điểm và thời điểm hoàn thành phải để `NULL`.
6. Không cho xóa học viên hoặc khóa học nếu vẫn có hàng `enrollments` tham chiếu trong ví dụ cơ bản.

### 10.1. Tạo bảng học viên

~~~sql
CREATE TABLE students (
    student_id BIGSERIAL PRIMARY KEY,

    student_code VARCHAR(30) NOT NULL,
    full_name VARCHAR(200) NOT NULL,
    email TEXT NOT NULL,
    registered_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT students_student_code_unique UNIQUE (student_code),
    CONSTRAINT students_email_unique UNIQUE (email),
    CONSTRAINT students_full_name_not_blank
        CHECK (length(btrim(full_name)) > 0)
);
~~~

**Giải thích:**

- `BIGSERIAL` là kiểu khai báo thuận tiện của PostgreSQL dùng sequence để cấp giá trị mặc định; không phải một kiểu số mang tính tương đương trên mọi DBMS.
- `PRIMARY KEY` đảm bảo `student_id` duy nhất, không NULL.
- `UNIQUE` trên `student_code` và `email` duy trì những quy tắc nghiệp vụ riêng.
- `DEFAULT now()` điền thời điểm khi không cung cấp `registered_at`.
- `CHECK` loại bỏ chuỗi tên rỗng/toàn dấu cách theo hàm được dùng.

**Lưu ý:** độ duy nhất của email dạng `TEXT` có thể chịu quy tắc collation/cách so sánh của DB; bài này **không giả định** đã xử lý toàn bộ trường hợp email viết hoa/thường hoặc quy chuẩn hóa Unicode. Một hệ thống thật cần chính sách canonicalization và uniqueness rõ ràng.

### 10.2. Tạo bảng khóa học

~~~sql
CREATE TABLE courses (
    course_id BIGSERIAL PRIMARY KEY,

    course_code VARCHAR(30) NOT NULL,
    title VARCHAR(200) NOT NULL,
    credits SMALLINT NOT NULL,

    CONSTRAINT courses_code_unique UNIQUE (course_code),
    CONSTRAINT courses_title_not_blank
        CHECK (length(btrim(title)) > 0),
    CONSTRAINT courses_credits_range
        CHECK (credits BETWEEN 1 AND 15)
);
~~~

Ở đây `credits` là số tín chỉ theo miền **1..15**; ràng buộc này chỉ phục vụ ví dụ. Nếu sản phẩm không dùng tín chỉ mà dùng số giờ, cần mô hình miền khác.

### 10.3. Tạo bảng đăng ký

~~~sql
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,

    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL DEFAULT 'enrolled',
    score NUMERIC(4,2),
    completed_at TIMESTAMPTZ,

    CONSTRAINT enrollments_pk
        PRIMARY KEY (student_id, course_id),

    CONSTRAINT enrollments_student_fk
        FOREIGN KEY (student_id)
        REFERENCES students(student_id)
        ON DELETE RESTRICT,

    CONSTRAINT enrollments_course_fk
        FOREIGN KEY (course_id)
        REFERENCES courses(course_id)
        ON DELETE RESTRICT,

    CONSTRAINT enrollments_status_allowed
        CHECK (status IN ('enrolled', 'completed', 'cancelled')),

    CONSTRAINT enrollments_score_range
        CHECK (score IS NULL OR score BETWEEN 0 AND 10),

    CONSTRAINT enrollments_completion_consistency
        CHECK (
            (
                status = 'completed'
                AND score IS NOT NULL
                AND completed_at IS NOT NULL
            )
            OR
            (
                status <> 'completed'
                AND score IS NULL
                AND completed_at IS NULL
            )
        )
);
~~~

**Điểm chính:**

- `PRIMARY KEY(student_id, course_id)` bảo đảm không có hai lượt đăng ký cho cùng cặp trong thiết kế này.
- Hai FK ngăn tham chiếu tới học viên/khóa học không tồn tại.
- `status` có `NOT NULL` và `CHECK` để không lọt trạng thái khác.
- Khi `completed`, hai cột liên quan phải được cấp giá trị hợp lệ.
- Khi `enrolled` hoặc `cancelled`, `score` và `completed_at` đều `NULL`.
- `ON DELETE RESTRICT` ngăn xóa bản ghi cha còn được tham chiếu trong ví dụ.
- `NUMERIC(4,2)` và `CHECK` tạo phép lưu/kiểm tra điểm theo hợp đồng DB. Nếu nghiệp vụ cần lưu giá trị chính xác từ đầu vào, cũng phải thống nhất quy tắc làm tròn tại tầng ứng dụng.

### 10.4. Các bảng gắn với nhau thế nào?

~~~text
students                              courses
+---------------------+              +---------------------+
| student_id (PK)     |              | course_id (PK)      |
| student_code (UQ)   |              | course_code (UQ)    |
| full_name           |              | title               |
| email (UQ)          |              | credits             |
+----------+----------+              +----------+----------+
           |                                    |
           | 1                                1 |
           |                                    |
           v N                                N v
       +------------------------------------------+
       |                enrollments               |
       | PK (student_id, course_id)               |
       | FK student_id -> students.student_id     |
       | FK course_id  -> courses.course_id       |
       | status, score, timestamps                |
       +------------------------------------------+
~~~

Đây là quan hệ **nhiều–nhiều giữa học viên và khóa học**, được triển khai bằng **bảng trung gian** có hai quan hệ một–nhiều.

### 10.5. Điều gì vẫn chưa được schema bảo đảm?

Dù có nhiều constraint, schema trên chưa xác nhận:

- Người gọi API có quyền ghi điểm cho học viên nào.
- `completed_at` có hợp lý so với `enrolled_at` hay không.
- Email có đúng định dạng/đã được xác minh sở hữu.
- Không có khóa học bị trùng nghĩa nhưng khác `course_code`.
- Các thay đổi đồng thời có đáp ứng quy tắc nghiệp vụ phức tạp không.
- Cần lịch sử nhiều lượt học lại hay nhiều lần sửa điểm hay không.

**Constraint bảo vệ những quy tắc đã được định nghĩa, không tự thay thế phân tích yêu cầu nghiệp vụ.**

## 11. Chèn dữ liệu: INSERT phải tôn trọng toàn bộ ràng buộc

### 11.1. Tạo hai học viên

~~~sql
INSERT INTO students (student_code, full_name, email)
VALUES
    ('ST001', 'Nguyễn An', 'an@example.edu'),
    ('ST002', 'Trần Bình', 'binh@example.edu')
RETURNING student_id, student_code;
~~~

`student_id` và `registered_at` được cấp giá trị mặc định theo khai báo PostgreSQL.

**Đừng dự đoán chắc hai ID là 1 và 2** nếu DB từng có thao tác trước đó hoặc sequence đã thay đổi. Sequence có thể có khoảng trống và không mang ý nghĩa “số bản ghi liên tục”.

### 11.2. Tạo hai khóa học

~~~sql
INSERT INTO courses (course_code, title, credits)
VALUES
    ('CS101', 'Cơ sở khoa học máy tính', 4),
    ('OS201', 'Hệ điều hành', 3)
RETURNING course_id, course_code;
~~~

### 11.3. Tạo một đăng ký theo mã nghiệp vụ

Để không đoán `student_id`, `course_id` cụ thể, có thể chọn bằng những mã được bảo đảm duy nhất:

~~~sql
INSERT INTO enrollments (student_id, course_id)
SELECT s.student_id, c.course_id
FROM students AS s
CROSS JOIN courses AS c
WHERE s.student_code = 'ST001'
  AND c.course_code = 'CS101';
~~~

Nếu đúng cả hai bản ghi đã tồn tại, `SELECT` tạo một cặp và `INSERT` thêm một lượt đăng ký với `status='enrolled'`, `score=NULL` theo giá trị mặc định/quy tắc ví dụ.

**Điểm cần kiểm soát:** nếu không tìm thấy một trong hai mã, câu `INSERT ... SELECT` này có thể thêm **0 dòng mà không báo lỗi FK**. Hệ thống nghiệp vụ cần kiểm tra số dòng bị ảnh hưởng hoặc sử dụng một giao thức có xác thực sự tồn tại rõ ràng.

### 11.4. Thử chèn trùng

Chạy lại cùng truy vấn có thể vi phạm:

~~~text
enrollments_pk
PRIMARY KEY (student_id, course_id)
~~~

Đây là **lỗi bảo vệ quy tắc “một đăng ký cho một cặp”**, không phải DBMS làm việc sai.

### 11.5. Thử chèn FK không tồn tại

~~~sql
-- Giả sử không có student_id = -100
INSERT INTO enrollments (student_id, course_id)
VALUES (-100, -200);
~~~

Trên schema đang có, câu lệnh phải thất bại vì ít nhất một FK không hợp lệ. Không dùng các giá trị giả định như `-100` làm khóa thật. Nếu không biết chắc trạng thái DB, đây chỉ là **thí nghiệm kỳ vọng** chứ không phải kết quả đã chạy.

### 11.6. Thử chèn điểm vượt miền

~~~sql
-- Nếu các ID tương ứng có tồn tại,
-- đây vẫn là dữ liệu không hợp lệ vì score > 10:
INSERT INTO enrollments
    (student_id, course_id, status, score, completed_at)
VALUES
    (1, 1, 'completed', 12.50, now());
~~~

Bất kể có vi phạm FK hay trùng PK trong một DB cụ thể hay không, giá trị `12.50` **không thỏa** `enrollments_score_range`. Muốn thực nghiệm riêng constraint điểm, cần chọn cặp FK có thật và chưa đăng ký. Một lệnh có nhiều vi phạm **không bảo đảm** DB sẽ báo đúng loại lỗi nào đầu tiên.

## 12. Cập nhật và xóa: UPDATE/DELETE cũng phải giữ tính toàn vẹn

### 12.1. Đánh dấu hoàn thành bài học

~~~sql
UPDATE enrollments AS e
SET
    status = 'completed',
    score = 8.50,
    completed_at = now()
FROM students AS s, courses AS c
WHERE e.student_id = s.student_id
  AND e.course_id = c.course_id
  AND s.student_code = 'ST001'
  AND c.course_code = 'CS101';
~~~

Câu lệnh thay đổi **đồng thời các thuộc tính của một hàng** trong một `UPDATE`. Nếu chỉ cập nhật `status='completed'` mà không điền điểm/thời điểm, constraint `enrollments_completion_consistency` sẽ từ chối.

### 12.2. Thử chuyển sang trạng thái không hợp lệ

~~~sql
UPDATE enrollments
SET status = 'passed'
WHERE student_id = 1 AND course_id = 1;
~~~

Nếu hàng tồn tại và bị cập nhật, `'passed'` không thuộc tập trạng thái cho phép. Nếu không có hàng khớp, số hàng cập nhật bằng 0; **không có vi phạm constraint chỉ từ một lệnh không đụng hàng nào**.

### 12.3. Xóa học viên còn được tham chiếu

~~~sql
DELETE FROM students
WHERE student_code = 'ST001';
~~~

Khi còn `enrollments` tham chiếu học viên, `ON DELETE RESTRICT` bảo vệ tính toàn vẹn tham chiếu và ngăn việc xóa đó. Trong một thiết kế muốn xóa học viên, phải quyết định rõ xử lý đăng ký liên quan như thế nào trước.

### 12.4. Xóa và cập nhật phải có điều kiện phù hợp

~~~sql
DELETE FROM enrollments
WHERE student_id = 1
  AND course_id = 1;
~~~

Không nên viết `DELETE FROM enrollments;` trong code ứng dụng nếu không thực sự muốn xóa **toàn bộ** bảng. Trong vận hành, các thao tác phá hủy cần xác nhận điều kiện, backup, transaction và quyền truy cập phù hợp.

## 13. Truy vấn các quan hệ bằng SELECT và JOIN

### 13.1. Chọn những thuộc tính cần thiết

~~~sql
SELECT student_code, full_name
FROM students
ORDER BY student_code;
~~~

Đây là một **projection ở mức trực giác**: yêu cầu hai cột từ bảng. Tuy nhiên, cần nhớ `SELECT` trong SQL mặc định có thể giữ các hàng trùng, còn projection toán học của quan hệ dùng ngữ nghĩa tập hợp.

### 13.2. Lọc học viên bằng predicate

~~~sql
SELECT student_code, full_name
FROM students
WHERE student_code = 'ST001';
~~~

`WHERE` diễn đạt **điều kiện chọn**. Cách DB thực thi có thể dùng index hoặc quét bảng; mô hình logic của truy vấn không tự quyết định thuật toán vật lý.

### 13.3. JOIN ba bảng

~~~sql
SELECT
    s.student_code,
    s.full_name,
    c.course_code,
    c.title,
    e.status,
    e.score
FROM enrollments AS e
JOIN students AS s
  ON s.student_id = e.student_id
JOIN courses AS c
  ON c.course_id = e.course_id
ORDER BY s.student_code, c.course_code;
~~~

`JOIN` dùng khóa để kết nối thông tin phân bố ở ba bảng. Vì ràng buộc FK có hiệu lực, mỗi hàng `enrollments` hợp lệ đều có hàng cha tương ứng; ứng dụng không cần chép lặp toàn bộ tên học viên và tên khóa học vào mọi lượt đăng ký.

### 13.4. Đếm số học viên đăng ký mỗi khóa, kể cả khóa trống

~~~sql
SELECT
    c.course_code,
    c.title,
    COUNT(e.student_id) AS enrollment_count
FROM courses AS c
LEFT JOIN enrollments AS e
  ON e.course_id = c.course_id
GROUP BY c.course_id, c.course_code, c.title
ORDER BY c.course_code;
~~~

`LEFT JOIN` giữ cả các hàng `courses` không có đăng ký; `COUNT(e.student_id)` đếm những hàng con thực có, nên cho **0** với khóa trống. Nếu dùng `COUNT(*)` với cùng `LEFT JOIN`, một hàng không có match vẫn có một hàng kết quả ghép với `NULL` và có thể bị đếm thành 1.

### 13.5. Điểm trung bình khóa học đã hoàn thành

~~~sql
SELECT
    c.course_code,
    COUNT(e.student_id) AS completed_count,
    AVG(e.score) AS average_score
FROM courses AS c
LEFT JOIN enrollments AS e
  ON e.course_id = c.course_id
 AND e.status = 'completed'
GROUP BY c.course_id, c.course_code
ORDER BY c.course_code;
~~~

Điều kiện `e.status='completed'` được đặt ở **`ON`**, giúp giữ khóa học chưa có lượt hoàn thành trong kết quả. `AVG` bỏ qua `NULL`; nếu không có điểm đủ điều kiện, kết quả trung bình thường là `NULL` thay vì 0.

### 13.6. JOIN không thay cho ràng buộc

Một truy vấn `JOIN` đúng vẫn có thể chạy khi schema không khai báo FK, nhưng dữ liệu mồ côi sẽ bị loại khỏi **INNER JOIN**, khiến báo cáo bỏ sót sự kiện mà không báo lỗi. Khai báo FK giúp hạn chế nguồn sai lệch ngay từ thao tác ghi.

## 14. Quan hệ một–một, một–nhiều, nhiều–nhiều

**Cardinality** mô tả số hàng liên quan hợp lệ giữa các loại thực thể.

### 14.1. Một–nhiều (1:N)

Ví dụ một `department` có nhiều `employees`, mỗi employee thuộc một department:

~~~text
departments (1) ------ (N) employees
                                |
                         department_id (FK)
~~~

Đặt FK `department_id` ở bảng `employees`, thường `NOT NULL` nếu mọi employee bắt buộc thuộc một phòng ban.

### 14.2. Một–một (1:1)

Ví dụ mỗi học viên có tối đa một bản ghi thiết lập hồ sơ mở rộng:

~~~sql
CREATE TABLE student_profiles (
    student_id BIGINT PRIMARY KEY
        REFERENCES students(student_id)
        ON DELETE CASCADE,

    bio TEXT,
    avatar_url TEXT
);
~~~

Ở đây `student_id` vừa là PK của `student_profiles`, vừa là FK tới `students`. Một học viên có **tối đa một profile**, và mỗi profile phải thuộc một học viên tồn tại.

Schema này **không bắt buộc mọi học viên đều có profile**. Nó biểu diễn **0 hoặc 1 profile trên mỗi student**. Muốn “chính xác một profile cho mỗi student” cần thiết kế thêm quy trình/ràng buộc phù hợp.

### 14.3. Nhiều–nhiều (N:M)

Một học viên đăng ký nhiều khóa và một khóa có nhiều học viên. Cấu trúc dùng **bảng trung gian**:

~~~text
students (1) -- (N) enrollments (N) -- (1) courses
~~~

Bảng trung gian có thể chứa thuộc tính của chính **mối quan hệ**, như `enrolled_at`, `status`, `score`.

### 14.4. Một FK đơn lẻ không biểu diễn đủ nhiều–nhiều

Nếu thêm `course_id` trực tiếp vào `students`, mỗi học viên chỉ lưu **một** khóa theo cấu trúc đơn trị đó. Nếu thêm cột `course_1,course_2,course_3`, schema bị giới hạn số khóa và khó ràng buộc/truy vấn. Bảng trung gian phù hợp hơn.

### 14.5. Cardinality khác optionality

- `0..1`: có thể không có hoặc tối đa một.
- `1..1`: bắt buộc đúng một.
- `0..N`: có thể không có hoặc nhiều.
- `1..N`: bắt buộc ít nhất một.

Một FK `NOT NULL` bảo đảm hàng con **có tham chiếu cha**, không tự bảo đảm mỗi hàng cha có ít nhất một hàng con. Cần đọc hướng của quan hệ khi dịch yêu cầu nghiệp vụ sang ràng buộc.

## 15. NULL và logic ba giá trị trong SQL

**NULL** thường biểu diễn thông tin vắng mặt/chưa biết/không áp dụng theo ngữ cảnh, không tự đồng nghĩa số 0 hoặc chuỗi rỗng. Trong SQL, so sánh với `NULL` dùng **logic ba giá trị**:

- `TRUE`.
- `FALSE`.
- `UNKNOWN`.

### 15.1. Không so sánh NULL bằng dấu bằng

~~~sql
-- Không đúng nếu mục tiêu là tìm hàng score đang NULL:
SELECT *
FROM enrollments
WHERE score = NULL;
~~~

Biểu thức `score = NULL` tạo `UNKNOWN` theo quy tắc SQL, và `WHERE` chỉ giữ những hàng điều kiện là `TRUE`.

Cách đúng:

~~~sql
SELECT *
FROM enrollments
WHERE score IS NULL;
~~~

### 15.2. TRUE, FALSE và UNKNOWN khác nhau ra sao?

Một vài ví dụ khái niệm:

| Biểu thức | Giá trị |
| --- | --- |
| `5 = 5` | TRUE |
| `5 = 7` | FALSE |
| `5 = NULL` | UNKNOWN |
| `NULL = NULL` | UNKNOWN |
| `NULL IS NULL` | TRUE |
| `NOT UNKNOWN` | UNKNOWN |
| `TRUE OR UNKNOWN` | TRUE |
| `FALSE AND UNKNOWN` | FALSE |

### 15.3. CHECK và WHERE xử lý UNKNOWN khác nhau

- `WHERE` lọc, chỉ giữ hàng khi biểu thức đánh giá `TRUE`.
- `CHECK` theo ngữ nghĩa SQL chấp nhận điều kiện đánh giá **TRUE hoặc UNKNOWN**, từ chối **FALSE**.

Vì vậy chỉ viết `CHECK(score BETWEEN 0 AND 10)` không cấm `NULL`. Nếu cần điểm bắt buộc với mọi hàng, dùng thêm `NOT NULL` hoặc một ràng buộc không cho NULL phù hợp với nghiệp vụ.

### 15.4. NOT IN với NULL là bẫy

~~~sql
SELECT student_id
FROM students
WHERE student_id NOT IN (
    SELECT some_nullable_student_id
    FROM other_table
);
~~~

Nếu tập con có `NULL`, kết quả `NOT IN` có thể trở thành `UNKNOWN` cho những giá trị tưởng rằng nên được chọn, dẫn đến kết quả bất ngờ.

Khi kiểm tra “không tồn tại hàng liên quan”, `NOT EXISTS` với predicate liên kết phù hợp thường dễ lập luận hơn:

~~~sql
SELECT s.student_id
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
);
~~~

Truy vấn này tìm học viên **không có đăng ký**, không phụ thuộc một cột con nullable trong tập `NOT IN`.

## 16. Hành vi khi xóa hoặc sửa khóa cha: RESTRICT, CASCADE, SET NULL

Khi một hàng cha bị xóa hoặc khóa tham chiếu của nó đổi, DB cần biết phải xử lý các hàng con ra sao.

### 16.1. RESTRICT hoặc NO ACTION

~~~sql
FOREIGN KEY (course_id)
REFERENCES courses(course_id)
ON DELETE RESTRICT
~~~

Trong ví dụ, nếu khóa học vẫn có học viên đăng ký, thao tác xóa khóa bị ngăn.

**RESTRICT và NO ACTION có khác biệt về thời điểm kiểm tra trong một số DBMS và chế độ constraint**; không nên tuyên bố chúng hoàn toàn đồng nghĩa trên mọi hệ thống.

### 16.2. CASCADE

~~~sql
FOREIGN KEY (student_id)
REFERENCES students(student_id)
ON DELETE CASCADE
~~~

Theo chính sách này, xóa một hàng cha có thể **xóa những hàng con phụ thuộc**. Nó hữu ích với dữ liệu phụ được phép mất theo cha, như một profile tạm, nhưng rất nguy hiểm nếu dùng cho **lịch sử thanh toán, điểm số hoặc dữ liệu kiểm toán** cần lưu giữ.

### 16.3. SET NULL

~~~sql
manager_id BIGINT NULL
    REFERENCES employees(employee_id)
    ON DELETE SET NULL
~~~

Ví dụ một quản lý bị xóa thì `manager_id` của người dưới quyền có thể chuyển thành `NULL` nếu nghiệp vụ cho phép. Nếu cột là `NOT NULL`, chính sách này có thể xung đột; phải thiết kế nhất quán.

### 16.4. ON UPDATE

FK cũng có thể khai báo hành động khi **giá trị khóa cha thay đổi**, ví dụ `ON UPDATE CASCADE`. Với surrogate key ổn định, thông thường ứng dụng không có lý do đổi khóa chính; nếu chọn natural key có thể thay đổi, cần đặc biệt suy nghĩ về tác động tới các bảng con.

### 16.5. Lựa chọn là quyết định về vòng đời dữ liệu

| Loại dữ liệu | Chính sách thường đáng cân nhắc | Cần kiểm tra |
| --- | --- | --- |
| Bản ghi nghiệp vụ lâu dài | RESTRICT/NO ACTION, lưu history | Retention, kiểm toán, GDPR/quy định phù hợp |
| Bản ghi phụ hoàn toàn lệ thuộc | CASCADE có thể hợp lý | Đã xác nhận xóa dây chuyền là mong muốn |
| Quan hệ tùy chọn | SET NULL có thể hợp lý | Ý nghĩa trạng thái không còn liên kết |
| Khóa có thể đổi | ON UPDATE rõ ràng | Tác động tới mọi FK và hệ thống ngoài |

Không có một hành động tham chiếu luôn đúng. Cần mô tả **kết quả nghiệp vụ** trước khi chọn câu lệnh.

## 17. Phụ thuộc hàm: nền tảng để suy luận về khóa và chuẩn hóa

Trong thiết kế quan hệ, **phụ thuộc hàm (functional dependency, FD)** `X → Y` nói rằng: trong mọi trạng thái dữ liệu hợp lệ, **hai hàng có cùng giá trị thuộc tính X thì phải có cùng giá trị thuộc tính Y**.

Viết ngắn:

\[
X\rightarrow Y.
\]

Trong bảng học viên nếu mã học viên luôn duy nhất:

\[
student\_code\rightarrow full\_name,\ email.
\]

Nghĩa là một giá trị mã học viên xác định một bộ giá trị tên/email tại một thời điểm theo quy tắc nghiệp vụ, **không có nghĩa tên/email là hằng số không bao giờ đổi qua thời gian**.

### 17.1. FD là quy tắc ngữ nghĩa, không chỉ dữ liệu hiện tại

Nếu hai dòng tình cờ có tên khác nhau, ta có thể quan sát sự khác biệt, nhưng để quyết định `student_code` là khóa phải dựa trên **quy tắc nghiệp vụ** chứ không chỉ vì dữ liệu mẫu hôm nay chưa có dòng trùng.

Ngược lại, nếu mọi học viên đang có tên khác nhau trong dữ liệu thử, điều đó **không chứng minh** `full_name` xác định duy nhất một người trong mọi trạng thái hợp lệ.

### 17.2. Khóa ứng viên dưới góc nhìn FD

Một tập thuộc tính `K` là superkey khi `K` xác định tất cả thuộc tính khác trong lược đồ theo các FD/ràng buộc hợp lệ. Nó là candidate key nếu **không có tập con thực sự** nào của `K` cũng là superkey.

Ví dụ cặp `(student_id, course_id)` xác định `status, enrolled_at, score` khi nghiệp vụ chỉ cho một đăng ký cho mỗi cặp.

### 17.3. Phụ thuộc bộ phận

Giả sử bảng:

~~~text
enrollments_bad(
    student_id,
    course_id,
    student_name,
    course_title,
    score
)
~~~

Có các phụ thuộc theo nghiệp vụ:

\[
student\_id\rightarrow student\_name,
\]

\[
course\_id\rightarrow course\_title,
\]

\[
(student\_id,course\_id)\rightarrow score.
\]

Nếu khóa của bảng là cặp `(student_id, course_id)`, tên học viên chỉ phụ thuộc **một phần** khóa, còn tiêu đề khóa học phụ thuộc phần còn lại. Đây là dấu hiệu thiết kế lưu trùng dữ liệu và là động cơ để tách bảng.

### 17.4. Phụ thuộc bắc cầu

Nếu trong một bảng nhân viên:

~~~text
employee_id -> department_id
department_id -> department_name
~~~

thì `employee_id` xác định `department_name` **thông qua** `department_id`. Lưu `department_name` trên mọi hàng nhân viên có thể khiến thay tên phòng ban phải cập nhật rất nhiều dòng.

Chuẩn hóa giúp tách những quy tắc phụ thuộc thành các bảng rõ ràng, dù các trường hợp cần denormalization có chủ đích vẫn có thể tồn tại khi có biện pháp duy trì tính nhất quán.

## 18. Ba loại bất thường: cập nhật, chèn và xóa

Cùng xem một bảng dữ liệu “gộp tất cả”:

| student_id | student_name | course_id | course_title | score |
| --- | --- | --- | --- | --- |
| 1 | Nguyễn An | 10 | CS căn bản | 8.5 |
| 2 | Trần Bình | 10 | CS căn bản | 9.0 |
| 1 | Nguyễn An | 20 | Hệ điều hành | 7.5 |

### 18.1. Update anomaly

Nếu `course_title` của khóa 10 đổi thành “Nền tảng CS”, phải cập nhật **mọi dòng đăng ký khóa 10**. Nếu quên một dòng, cùng `course_id=10` có thể gắn với hai tiêu đề khác nhau.

### 18.2. Insert anomaly

Muốn tạo một khóa học mới **chưa có học viên**, không có dòng đăng ký tự nhiên để lưu trong bảng ghép. Có thể buộc chèn những giá trị giả/NULL ở cột học viên, làm lược đồ phức tạp và khó bảo toàn khóa.

### 18.3. Delete anomaly

Nếu xóa **lượt đăng ký cuối cùng** của khóa 20, và thông tin khóa học chỉ nằm ở bảng ghép, tiêu đề “Hệ điều hành” cũng bị mất dù khóa học vẫn phải tồn tại.

### 18.4. Thiết kế tách bảng giải quyết thế nào?

~~~text
students(student_id, student_name, ...)
courses(course_id, course_title, ...)
enrollments(student_id, course_id, score, ...)
~~~

Tên học viên lưu một nơi, thông tin khóa học lưu một nơi, đăng ký lưu ở bảng nối. Một thay đổi tên/tiêu đề không đòi ghi đè mọi đăng ký.

Đây là một lý do quan trọng của **chuẩn hóa (normalization)**: giảm lặp thông tin và bất thường, giúp mỗi sự kiện/thực thể có một nơi giữ sự thật theo quy tắc đã chọn.

## 19. 1NF, 2NF, 3NF và BCNF: hiểu mục tiêu trước khi học thuộc định nghĩa

Những **dạng chuẩn (normal forms)** là các điều kiện logic về cấu trúc quan hệ, phụ thuộc và khóa. Trong bài nhập môn, ta tập trung trực giác và những điều kiện cần phân biệt.

### 19.1. Dạng chuẩn thứ nhất (1NF)

Ở cách dạy nền tảng, mỗi hàng có cùng tập thuộc tính theo schema, và mỗi giá trị thuộc miền đơn trị phù hợp, không chứa những nhóm lặp như `course1/course2/course3` hay danh sách mã khóa trong một ô khi cần thao tác từng phần tử như quan hệ.

Thiết kế không thuận lợi:

~~~text
students(student_id, course_code_1, course_code_2, course_code_3)
~~~

Vì số khóa học có thể tăng ngoài ba, rất khó thêm FK riêng cho danh sách mở rộng và khó truy vấn tất cả lượt đăng ký.

### 19.2. Dạng chuẩn thứ hai (2NF)

Theo cách diễn giải quen thuộc, một quan hệ ở 1NF đạt 2NF khi mọi thuộc tính không thuộc khóa ứng viên **phụ thuộc đầy đủ vào toàn bộ mỗi khóa ứng viên**, không chỉ một tập con thích hợp của khóa ấy.

Ví dụ bảng `enrollments_bad` có khóa ghép `(student_id, course_id)` nhưng chứa `student_name` chỉ phụ thuộc `student_id` ⇒ dễ xuất hiện **phụ thuộc bộ phận**.

Tách `students` và `courses` giúp các thuộc tính này ở nơi thích hợp.

### 19.3. Dạng chuẩn thứ ba (3NF)

Một cách phát biểu dựa trên FD: với mỗi phụ thuộc hàm không tầm thường `X→A`, ít nhất một trong các điều kiện đúng:

- `X` là **superkey**; hoặc
- `A` là một **prime attribute**, tức thuộc ít nhất một candidate key.

Trực giác thường dạy là tránh đặt thuộc tính không khóa phụ thuộc bắc cầu vào khóa thông qua một thuộc tính không khóa khác.

Ví dụ:

~~~text
employees(employee_id, department_id, department_name)
~~~

Nếu `department_id → department_name` và một nhân viên thuộc một phòng ban, thường nên tách:

~~~text
departments(department_id, department_name)
employees(employee_id, department_id)
~~~

### 19.4. BCNF

**Boyce–Codd Normal Form (BCNF)** yêu cầu, với mọi phụ thuộc hàm không tầm thường `X→Y`, `X` phải là superkey.

BCNF **mạnh hơn 3NF**. Có các quan hệ đạt 3NF nhưng chưa BCNF, nhất là khi có nhiều candidate key chồng lấp. Không nên đồng nhất hai định nghĩa.

### 19.5. Chuẩn hóa có đánh đổi

Chuẩn hóa tốt cho **tính toàn vẹn, khả năng cập nhật và giảm lặp**, nhưng truy vấn có thể cần thêm `JOIN`. Hệ thống phân tích dữ liệu có thể cố ý denormalize một số trường để tăng tốc đọc, đổi lại cần cơ chế duy trì nhất quán.

Lựa chọn đúng không phải “càng nhiều bảng càng tốt” hoặc “một bảng lớn luôn nhanh hơn”, mà là dựa vào **ngữ nghĩa, phụ thuộc dữ liệu, ràng buộc và workload**.

## 20. Chọn các bảng từ yêu cầu nghiệp vụ

Quy trình thiết kế cơ bản:

1. Ghi lại **các thực thể**: học viên, khóa học, giảng viên, chương trình...
2. Xác định **thuộc tính** của từng thực thể và miền giá trị.
3. Xác định **định danh ổn định** và các candidate key.
4. Xác định **mối quan hệ** giữa thực thể và số lượng cho phép.
5. Đặt **foreign keys** và quy tắc xóa/cập nhật.
6. Xác định những thuộc tính thuộc **mối quan hệ** (điểm/đăng ký) thay vì thuộc riêng thực thể.
7. Kiểm tra **bất thường chèn/xóa/sửa** và chuẩn hóa nơi cần.
8. Xác định những ràng buộc DB làm được và những bất biến cần transaction/quy trình bổ sung.
9. Dùng dữ liệu ví dụ và các tình huống biên để thử lại thiết kế.
10. Chỉ sau đó mới cân nhắc chỉ mục, phân vùng và tối ưu vật lý.

### 20.1. Hãy hỏi “một học viên có thể làm gì?”

Một số câu hỏi thay đổi schema:

- Học viên có thể đổi `student_code` không?
- Có thể có nhiều email hay không?
- Một khóa học có nhiều phiên bản/nhiều lớp học ở các kỳ khác nhau không?
- Học viên được đăng ký khóa học bao nhiêu lần?
- Điểm cuối cùng có thay thế điểm cũ hay cần giữ lịch sử?
- Đăng ký bị hủy có được phục hồi không?
- Xóa tài khoản có được phép xóa điểm/kiểm toán không?

Ví dụ nếu khóa học có nhiều **lớp mở theo kỳ**, quan hệ có thể phải là:

~~~text
courses(course_id, ...)
course_offerings(offering_id, course_id, semester, ...)
enrollments(student_id, offering_id, ...)
~~~

Khi đó đăng ký gắn với **lần mở lớp**, không chỉ với danh mục khóa học. Đây là thay đổi ngữ nghĩa, không đơn thuần thêm một cột vào bảng cũ.

### 20.2. Bảng chứa trạng thái hay lịch sử sự kiện?

Hai mô hình khác nhau:

- **State table:** mỗi cặp học viên–khóa học có một hàng chứa trạng thái mới nhất.
- **Event/history table:** mỗi thay đổi có một hàng sự kiện riêng, như `enrolled`, `submitted`, `graded`, `cancelled`.

State table thuận lợi cho truy vấn trạng thái hiện tại. History table thuận lợi cho kiểm toán/dòng thời gian, nhưng cần cách tổng hợp trạng thái và kiểm soát thứ tự/duplicate. Có thể dùng **cả hai** nếu duy trì quan hệ nhất quán giữa chúng.

### 20.3. Không dùng timestamp làm khóa nếu không có lý do mạnh

Hai sự kiện có thể xảy ra trong cùng một độ phân giải thời gian; hệ thống phân tán có clock skew, retry và đồng hồ bị chỉnh. Một timestamp đơn lẻ thường không phải định danh toàn cục đáng tin. Nên dùng ID/khóa có quy tắc rõ và đặt ràng buộc trên dữ liệu nghiệp vụ.

## 21. Ràng buộc khai báo và ràng buộc xuyên hàng

Một số bất biến nằm trong một hàng:

- `score` trong 0..10.
- `credits` trong 1..15.
- `status` thuộc tập cho phép.

Chúng phù hợp với `CHECK` theo dữ liệu tại hàng trong PostgreSQL.

Một số bất biến phụ thuộc **nhiều hàng**:

- Một học viên chỉ có tối đa 5 khóa đang đăng ký.
- Tổng tín chỉ hoạt động không quá 24.
- Hai buổi học của cùng học viên không được trùng lịch.
- Số ghế đăng ký không vượt sức chứa một lớp.

### 21.1. Kiểm tra COUNT rồi INSERT không tự an toàn khi đồng thời

Pseudo-code:

~~~text
if count_enrollments(student) < 5:
    insert_enrollment(student, course)
~~~

Nếu hai request chạy cùng lúc:

~~~text
Request A: COUNT = 4
Request B: COUNT = 4
Request A: INSERT => 5
Request B: INSERT => 6
~~~

Cả hai cùng thấy điều kiện “dưới 5” trước khi cùng ghi. Đây là một dạng **race condition / write skew** tùy mô hình transaction và dữ liệu.

### 21.2. Giữ bất biến bằng transaction/locking đúng cách

Một cách thiết kế có thể **khóa một hàng đại diện học viên hoặc một bản ghi quota** theo cách nhất quán trước khi kiểm tra–cập nhật, hoặc dùng mức cô lập giao dịch/điều kiện cập nhật nguyên tử phù hợp.

Ví dụ ý tưởng PostgreSQL:

~~~sql
BEGIN;

SELECT student_id
FROM students
WHERE student_id = 42
FOR UPDATE;

-- Sau khi khóa hàng đại diện student, kiểm tra số đăng ký,
-- rồi INSERT nếu hợp lệ; mọi đường ghi cùng nghiệp vụ
-- phải dùng cùng giao thức khóa để bảo toàn quy tắc.

COMMIT;
~~~

Đây **không phải một thủ tục hoàn chỉnh**: kiểm tra và chèn còn phải được cài đặt trong transaction, có xử lý lỗi/deadlock và các đường ghi khác cũng phải tuân protocol. Nếu một đường ghi bỏ qua khóa, bất biến có thể bị phá.

### 21.3. Khi có thể, ưu tiên invariant khai báo

Ràng buộc `UNIQUE(student_id, course_id)` ngăn duplicate ở mức DB ngay cả khi hai request cùng cố đăng ký cặp ấy. Cách này thường chắc chắn hơn việc:

~~~text
SELECT ... để xem đã có chưa
nếu chưa thì INSERT
~~~

với hai transaction cạnh tranh. Kiểm tra trước vẫn có thể hữu ích cho UX, nhưng **không thay UNIQUE** làm nguồn bảo vệ cuối.

### 21.4. Trigger có lợi và rủi ro riêng

Trigger có thể cập nhật dữ liệu phụ hoặc kiểm tra những điều kiện khó diễn đạt bằng `CHECK`. Nhưng trigger có thể:

- Tạo tác dụng phụ không thấy ngay trong câu SQL gọi.
- Có chi phí chạy trên nhiều hàng.
- Cần thiết kế chống recursion/cycle.
- Vẫn phải giải quyết concurrency/isolation phù hợp.

Không nên chọn trigger chỉ vì muốn né việc phân tích mô hình dữ liệu và transaction.

## 22. Giao dịch (transaction) và ACID: bao bọc các thay đổi có liên quan

Một **transaction** nhóm các thao tác để DB quản lý cùng một đơn vị nhất quán theo hợp đồng.

Ví dụ thao tác đăng ký:

~~~sql
BEGIN;

INSERT INTO enrollments (student_id, course_id)
VALUES (1, 100);

-- Có thể còn các bước cập nhật nghiệp vụ khác,
-- theo schema và quy tắc đã kiểm chứng.

COMMIT;
~~~

Nếu một bước thất bại và transaction được rollback, các thay đổi thuộc giao dịch thường không được commit theo cơ chế atomic của DB.

### 22.1. ACID ở mức khái niệm

- **Atomicity:** các thay đổi trong transaction được nhìn như một đơn vị nguyên tử về commit/rollback.
- **Consistency:** transaction đưa DB từ trạng thái hợp lệ sang trạng thái hợp lệ **nếu các ràng buộc và logic nghiệp vụ được thiết kế đúng**. DB không tự biết mọi quy tắc chưa được khai báo.
- **Isolation:** các transaction đồng thời quan sát/tương tác theo mức cô lập và quy tắc DBMS.
- **Durability:** dữ liệu đã commit được giữ qua những lỗi thuộc phạm vi cam kết của hệ thống.

Các tính chất này có chi tiết triển khai và phạm vi lỗi khác nhau theo DBMS/cấu hình, không nên coi mọi transaction mặc định serializable hoặc mọi replica lập tức đồng bộ.

### 22.2. Atomicity khác idempotency

Atomicity: một transaction commit hoặc rollback theo đơn vị thay đổi.

Idempotency: thực hiện lại **cùng một yêu cầu nghiệp vụ** không lặp tác dụng phụ theo hợp đồng.

Một transaction có thể commit **hai lần** nếu client retry hai request khác nhau mà không có deduplication, dù từng transaction riêng đều atomic.

### 22.3. Foreign key trong transaction

DB có thể kiểm tra FK ngay sau câu lệnh hoặc tại thời điểm khác khi constraint có thể trì hoãn theo hệ DBMS. Ví dụ trong PostgreSQL, một số FK có thể khai báo `DEFERRABLE` để kiểm tra ở thời điểm phù hợp trong transaction.

Không được dựa vào “rồi sẽ thêm hàng cha sau” nếu constraint hiện tại **không cho phép** thứ tự thao tác ấy.

### 22.4. Commit không có nghĩa mọi nơi đã thấy dữ liệu

Trong hệ thống có cache ứng dụng, read replica, event stream hoặc search index, một transaction được commit ở primary DB không tự chứng minh những hệ thống phụ đã cập nhật. Cần định nghĩa **consistency model** và cơ chế đồng bộ/phát sự kiện riêng khi mở rộng kiến trúc.

## 23. Chỉ mục (index) là cấu trúc truy cập, không phải khóa logic

**Index** giúp DBMS tìm hàng hiệu quả hơn cho một số kiểu truy vấn, nhưng khác khái niệm **ràng buộc khóa**.

| Khái niệm | Bảo đảm chính | Chi phí/ảnh hưởng |
| --- | --- | --- |
| PRIMARY KEY | Duy nhất, không NULL | PostgreSQL thường tạo chỉ mục duy nhất để thực thi |
| UNIQUE | Duy nhất theo quy tắc SQL/DB | PostgreSQL thường tạo unique index |
| FOREIGN KEY | Giá trị con có hàng cha hợp lệ | Không mặc nhiên là index trên phía con ở PostgreSQL |
| Index thông thường | Tăng tốc một số phép tìm/lọc/sắp xếp/join | Thêm dung lượng và chi phí ghi/cập nhật |
| CHECK | Giá trị thỏa biểu thức hợp lệ | Không tự tạo index để tăng tốc `SELECT` |

### 23.1. Có PK chưa chắc query mọi cột đều nhanh

Một PK trên `student_id` hỗ trợ nhiều truy vấn theo ID, nhưng tìm theo `full_name` có thể cần index khác nếu dữ liệu lớn và workload phù hợp.

### 23.2. Foreign key không tự tạo index phía con trong PostgreSQL

Trong schema mẫu, `enrollments` có PK ghép `(student_id, course_id)`. Chỉ mục PK có thể hỗ trợ điều kiện bắt đầu bằng `student_id` tốt trong nhiều tình huống. Nhưng truy vấn chỉ lọc theo `course_id` có thể cần **một index riêng**:

~~~sql
CREATE INDEX enrollments_course_id_idx
ON enrollments (course_id);
~~~

Tạo index có thể giúp kiểm tra FK khi xóa/sửa cha và một số truy vấn theo `course_id`, nhưng cũng chiếm dung lượng và làm thao tác ghi thêm chi phí. **Không phải mọi index đều đáng tạo**.

### 23.3. Unique index và business uniqueness

Trong PostgreSQL, có thể dùng **unique index** với biểu thức để thực thi những quy tắc như email không phân biệt chữ hoa/thường trong một phạm vi ứng dụng nhất định, ví dụ biểu thức `lower(email)`. Tuy nhiên, canonicalization của email và Unicode/collation không đơn giản; cần xác định quy tắc nghiệp vụ và khả năng DB hỗ trợ trước khi áp dụng.

### 23.4. Kiểm tra kế hoạch thực thi

~~~sql
EXPLAIN
SELECT *
FROM enrollments
WHERE course_id = 100;
~~~

`EXPLAIN` cho thấy kế hoạch ước lượng của PostgreSQL. Dùng `EXPLAIN ANALYZE` sẽ **thực thi truy vấn**, nên cần chú ý tác dụng phụ nếu áp lên lệnh thay đổi dữ liệu, quyền và môi trường thử nghiệm. Trên bảng nhỏ, DB có thể chọn sequential scan dù có index, và đó không nhất thiết là sai.

### 23.5. Tối ưu vật lý sau mô hình logic

Thứ tự hợp lý thường là:

1. Xác định đúng dữ liệu và ràng buộc.
2. Viết truy vấn đúng.
3. Đo workload và thống kê.
4. Thêm/điều chỉnh index khi có bằng chứng.
5. Kiểm tra chi phí ghi, dung lượng và thời gian migration.

Một chỉ mục nhanh không sửa được **thiết kế sai quan hệ hoặc thiếu ràng buộc toàn vẹn**.

## 24. Ràng buộc ở DB và kiểm tra ở ứng dụng bổ sung cho nhau

Ứng dụng có thể kiểm tra:

~~~python
if not student_code:
    raise ValueError("Mã học viên không được rỗng")
~~~

Điều này giúp đưa thông báo gần người dùng. Nhưng **chỉ kiểm tra ở API không đủ** nếu dữ liệu còn được ghi bởi batch script, dịch vụ khác, job queue, admin console hoặc hai request đồng thời.

### 24.1. DB là lớp bảo vệ cuối cho những invariant có thể khai báo

- `NOT NULL` bảo vệ việc thiếu giá trị bắt buộc.
- `UNIQUE` ngăn trùng khóa nghiệp vụ.
- `FOREIGN KEY` ngăn tham chiếu mồ côi.
- `CHECK` ngăn giá trị ngoài miền theo biểu thức.
- Transaction giúp kết hợp nhiều thao tác nhất quán theo quy tắc cô lập.

### 24.2. Ứng dụng vẫn cần nhiều việc khác

- Authorization: người nào có quyền thay đổi điểm của học viên nào?
- Input normalization và thông báo lỗi thân thiện.
- Các quy tắc nghiệp vụ liên bảng/ngoài DB.
- Rate limit, chống abuse, logging và observability.
- Các giao dịch liên quan nhiều dịch vụ với eventual consistency.

### 24.3. Không coi client-side validation là rào chắn bảo mật

JavaScript form có thể cảnh báo điểm ngoài 0..10, nhưng request HTTP có thể được gửi từ công cụ khác. Server và DB vẫn cần kiểm tra theo hợp đồng.

### 24.4. Thông báo lỗi phải tránh rò rỉ dữ liệu

Khi DB báo unique violation, API có thể trả thông báo phù hợp, nhưng không nên tự động lộ mọi chi tiết schema hoặc dữ liệu của người dùng khác. Ví dụ “email đã được dùng” có thể tiết lộ sự tồn tại tài khoản trong một số luồng xác thực; cần thiết kế thông điệp theo mô hình an toàn sản phẩm.

## 25. Thay đổi lược đồ (schema migration) khi dữ liệu đã tồn tại

Sau một thời gian, sản phẩm có thể yêu cầu thêm `birth_date` hoặc tách bảng `course_offerings`. Không thể chỉ sửa một câu `CREATE TABLE` trong tài liệu rồi mong dữ liệu đang chạy tự đổi.

### 25.1. Migration là thay đổi có kiểm soát

Một kế hoạch có thể gồm:

1. Kiểm tra schema/data hiện tại và yêu cầu mới.
2. Xác định những hàng cũ có thể vi phạm constraint mới.
3. Thêm cột/bảng hoặc ràng buộc theo lộ trình thích hợp.
4. **Backfill** dữ liệu cũ nếu cần.
5. Cập nhật ứng dụng theo giai đoạn tương thích.
6. Bật ràng buộc mạnh hơn sau khi dữ liệu sạch.
7. Có phương án theo dõi lỗi và rollback/forward-fix rõ ràng.

### 25.2. Thêm cột bắt buộc khi bảng đã có hàng

Giả sử muốn thêm `country_code` bắt buộc nhưng dữ liệu cũ chưa có giá trị:

~~~sql
ALTER TABLE students
ADD COLUMN country_code CHAR(2);
~~~

Ở bước đầu, cột có thể cho `NULL` để triển khai tương thích. Sau khi backfill hợp lệ và cập nhật luồng ghi mới, có thể tiến tới ràng buộc:

~~~sql
ALTER TABLE students
ALTER COLUMN country_code SET NOT NULL;
~~~

Đây là **mẫu ý tưởng**, không phải script triển khai hoàn chỉnh. Với bảng lớn, thời gian khóa, cách kiểm tra constraint, replication và phiên bản PostgreSQL có thể ảnh hưởng vận hành; cần thử ở môi trường phù hợp trước khi chạy production.

### 25.3. Đổi kiểu khóa có thể ảnh hưởng tất cả FK

Nếu một bảng rất lớn dùng `student_code` làm PK rồi muốn đổi sang `student_id`, phải xem toàn bộ bảng con, index, API, event và hệ thống tích hợp đã tham chiếu khóa cũ. Thay đổi định danh là một bài toán **migration dữ liệu và hợp đồng**, không chỉ đổi tên cột.

### 25.4. Bản ghi cũ và ngữ nghĩa mới

Nếu trước đây cho điểm 0..100, giờ muốn 0..10, không được chỉ thêm `CHECK(score BETWEEN 0 AND 10)` và bỏ qua việc chuyển đổi dữ liệu hiện có. Cần xác nhận cách ánh xạ, làm tròn, lịch sử điểm và báo cáo trước khi chuyển miền giá trị.

## 26. Mô hình quan hệ và dữ liệu bền vững trong hệ thống thực

Mô hình quan hệ mô tả **tổ chức logic** và những ràng buộc; còn tính bền vững khi mất điện, crash hay lỗi thiết bị cần **hệ thống lưu trữ và transaction log** phù hợp.

### 26.1. Một hàng hợp lệ có thể còn chưa được commit

Trong một transaction đang mở, một thao tác `INSERT` có thể thỏa PK/FK/CHECK nhưng chưa được commit. Một transaction khác sẽ nhìn thấy hay không phụ thuộc isolation và trạng thái giao dịch.

### 26.2. Commit là một mốc hợp đồng, không phải một vị trí vật lý đơn giản

DBMS thường dùng các cơ chế như **write-ahead logging (WAL)**, page cache, checkpoint và phục hồi để duy trì tính nhất quán/bền vững theo cấu hình.

Không nên hình dung mỗi `INSERT` luôn tức thì ghi một hàng đúng vị trí ổ đĩa rồi `COMMIT` chỉ là “đóng file”. DB có thể sửa nhiều page, tạo log và ghi vào lưu trữ theo lịch riêng.

### 26.3. Backup và restore vẫn cần dù DB có khóa và transaction

PK, FK và ACID không bảo vệ khỏi mọi rủi ro như thao tác xóa hợp lệ nhưng sai nghiệp vụ, mất toàn bộ hệ thống lưu trữ, lỗi quản trị hoặc ransomware. Cần backup, phục hồi thử nghiệm và các biện pháp bảo vệ thích hợp.

### 26.4. Mô hình quan hệ có thể liên hệ nhiều tầng hệ thống

~~~text
Đầu vào ứng dụng
      |
      v
Validation / Authorization
      |
      v
Transaction SQL
      |
      v
Relational constraints (PK/FK/CHECK/UNIQUE)
      |
      v
DBMS execution (indexes, locks, MVCC...)
      |
      v
WAL / buffer pool / OS / storage
      |
      v
Data durability theo hợp đồng
~~~

Thiết kế bảng/khóa thuộc tầng **logic**, còn index, lock, buffer và WAL thuộc các cơ chế **thực thi**. Cả hai đều quan trọng nhưng giải quyết những câu hỏi khác nhau.

## 27. Ca thiết kế mở rộng: phiên mở lớp, học lại và lịch sử điểm

Một nền tảng học tập lớn hơn có thể cần phân biệt:

- **Course (khóa học trong danh mục):** “Hệ điều hành căn bản”.
- **Offering (lần mở lớp):** “Hệ điều hành căn bản, kỳ 1 năm 2027”.
- **Enrollment (đăng ký lớp):** học viên A đăng ký lần mở lớp này.
- **Assessment (bài đánh giá):** bài kiểm tra cuối kỳ của một offering.
- **Submission (lượt nộp):** học viên gửi một bài làm cụ thể.
- **Grade (điểm):** kết quả chấm lượt nộp hoặc kết quả tổng hợp.

Nếu chỉ có `courses` và `enrollments(student_id,course_id)`, việc một học viên học lại khóa vào năm khác có thể vi phạm khóa ghép. Cần làm rõ **thực thể mà đăng ký thuộc về**.

### 27.1. Một mô hình logic đề xuất

~~~text
courses
  course_id PK
  course_code UQ
  title

course_offerings
  offering_id PK
  course_id FK -> courses
  term_code
  section_code
  UNIQUE(course_id, term_code, section_code)

students
  student_id PK
  student_code UQ

enrollments
  student_id FK -> students
  offering_id FK -> course_offerings
  enrolled_at
  PRIMARY KEY(student_id, offering_id)

assessments
  assessment_id PK
  offering_id FK -> course_offerings
  title

submissions
  submission_id PK
  assessment_id FK -> assessments
  student_id FK -> students
  attempt_no
  submitted_at
  UNIQUE(assessment_id, student_id, attempt_no)
~~~

Đây là **một lựa chọn mô hình**, chưa phải schema đầy đủ về học viên chỉ được nộp bài khi đang đăng ký offering. Quy tắc đó liên quan **chuỗi tham chiếu** giữa submission → assessment → offering và enrollment, cần một ràng buộc/giao dịch thích hợp.

### 27.2. DDL cho lần mở lớp

~~~sql
CREATE TABLE course_offerings (
    offering_id BIGSERIAL PRIMARY KEY,
    course_id BIGINT NOT NULL
        REFERENCES courses(course_id)
        ON DELETE RESTRICT,
    term_code VARCHAR(20) NOT NULL,
    section_code VARCHAR(20) NOT NULL,

    CONSTRAINT offerings_code_unique
        UNIQUE (course_id, term_code, section_code)
);
~~~

Ý nghĩa: cùng một khóa học có thể có nhiều lớp nếu khác kỳ hoặc mã lớp; không có hai hàng trùng bộ `(course_id,term_code,section_code)`.

### 27.3. DDL đăng ký theo offering

~~~sql
CREATE TABLE offering_enrollments (
    student_id BIGINT NOT NULL
        REFERENCES students(student_id)
        ON DELETE RESTRICT,

    offering_id BIGINT NOT NULL
        REFERENCES course_offerings(offering_id)
        ON DELETE RESTRICT,

    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT offering_enrollments_pk
        PRIMARY KEY (student_id, offering_id)
);
~~~

Một học viên có thể đăng ký **hai offering khác nhau của cùng một course** mà không bị PK này cấm. Nếu nghiệp vụ lại cấm đăng ký hai lớp của cùng course **trong cùng kỳ**, cần một quy tắc bổ sung; PK trên hai cột không tự thực thi điều đó.

### 27.4. Tại sao không gộp student_name, course_title vào offering_enrollments?

Nếu gộp tên vào mọi lượt đăng ký, có nguy cơ update anomaly khi đổi tên hoặc tiêu đề. Giữ FK đến `students` và `course_offerings` giúp xác định thông tin tại nguồn.

Nếu cần **lưu lịch sử tên/tiêu đề đúng tại thời điểm giao dịch**, phải xác định đó là dữ liệu *snapshot/audit* có ý nghĩa riêng, không chỉ “lặp thừa”. Có thể giữ bản ghi bất biến chuyên biệt và quy tắc lịch sử; chuẩn hóa không có nghĩa cấm mọi bản sao phục vụ pháp lý/kiểm toán.

### 27.5. Một migration phải xét dữ liệu cũ

Khi chuyển từ `enrollments(student_id,course_id)` sang `offering_enrollments(student_id,offering_id)`:

1. Xác định mọi đăng ký cũ thuộc offering nào.
2. Tạo bản ghi `course_offerings` tương ứng.
3. Backfill `offering_id` cho lượt đăng ký.
4. Kiểm tra FK/UNIQUE và những dòng không ánh xạ được.
5. Đổi code đọc/ghi sang schema mới theo giai đoạn tương thích.
6. Xác nhận không mất lịch sử hoặc làm thay đổi ý nghĩa điểm trước khi bỏ cấu trúc cũ.

**Sửa mô hình dữ liệu là thay đổi hợp đồng nghiệp vụ**, không chỉ thêm bảng.

## 28. Kiểm thử ràng buộc bằng bảng ca hợp lệ và không hợp lệ

Một thiết kế tốt cần nói rõ DB **phải chấp nhận** và **phải từ chối** loại dữ liệu nào.

### 28.1. Các ca tối thiểu

| Ca | Dữ liệu/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Thêm học viên có mã mới, email mới | Chấp nhận |
| 2 | Thêm học viên có `student_code` đã tồn tại | Từ chối bởi UNIQUE |
| 3 | Thêm học viên có `full_name=NULL` | Từ chối bởi NOT NULL |
| 4 | Thêm học viên có `full_name='   '` | Từ chối theo CHECK của ví dụ |
| 5 | Thêm khóa học có `credits=0` | Từ chối theo CHECK |
| 6 | Thêm đăng ký với student/course có thật | Chấp nhận nếu cặp mới |
| 7 | Thêm lại cùng cặp student/course | Từ chối bởi PRIMARY KEY |
| 8 | Đăng ký tham chiếu student không có thật | Từ chối bởi FK |
| 9 | Đăng ký `status='invalid'` | Từ chối bởi CHECK |
| 10 | Đăng ký `status='completed'` nhưng `score=NULL` | Từ chối bởi CHECK nhất quán |
| 11 | Đăng ký `status='completed'` có `score=8.5`, timestamp | Chấp nhận nếu cặp mới |
| 12 | Điểm `score=12.5` | Từ chối bởi CHECK thang điểm |
| 13 | Xóa course còn được enrollments tham chiếu | Từ chối theo RESTRICT |
| 14 | Truy vấn `WHERE score = NULL` | Không lấy hàng score NULL theo ý định |
| 15 | Truy vấn `WHERE score IS NULL` | Lấy các hàng score NULL |
| 16 | Dùng LEFT JOIN + COUNT(e.student_id) với course trống | Đếm 0 lượt đăng ký |

**Tiền điều kiện quan trọng:** mỗi ca phải được cô lập đủ để một lỗi khác không chặn trước. Ví dụ muốn thử lỗi điểm, cần tạo trước student, course hợp lệ và chọn cặp chưa đăng ký; không được kết luận “CHECK score đã được thử” nếu lệnh thực tế thất bại từ lỗi FK.

### 28.2. Transaction cho thí nghiệm

Trong môi trường thử nghiệm hỗ trợ và phù hợp, có thể bao các thao tác bằng transaction:

~~~sql
BEGIN;

-- Thiết lập fixture / thực hiện test.
-- Quan sát kết quả và mã lỗi của DBMS.

ROLLBACK;
~~~

Trong PostgreSQL, khi một câu lệnh SQL thất bại bên trong transaction thông thường, transaction có thể rơi vào trạng thái aborted cho tới khi rollback hoặc rollback về savepoint phù hợp. Không thể nối vô hạn những lệnh cố ý gây lỗi vào cùng transaction rồi mong các lệnh sau vẫn chạy như không có gì xảy ra.

Nếu cần thử nhiều ca lỗi độc lập, dùng mỗi ca một transaction hoặc `SAVEPOINT`/`ROLLBACK TO SAVEPOINT` theo cách tổ chức test.

### 28.3. Ràng buộc ở DB không chứng minh mọi hành vi

Một DB có FK/PK/UNIQUE đúng vẫn có thể bị lỗi nghiệp vụ nếu:

- Application không kiểm tra quyền.
- Ghi nhầm đúng một học viên nhưng sai người.
- Lấy điểm từ request không đáng tin.
- Cập nhật trạng thái ở sai thời điểm.
- Hai transaction cùng đạt các điều kiện riêng lẻ nhưng phá invariant tổng hợp.
- Transaction hoàn tất ở primary, read replica chưa kịp phản ánh.

Kiểm thử **ràng buộc lược đồ**, **dịch vụ**, **giao dịch đồng thời** và **tính bền vững/khôi phục** trả lời những câu hỏi khác nhau.

### 28.4. Thiết kế test theo đặc tả trước khi tối ưu

Trước khi thêm index, denormalize hoặc cache, hãy viết ra:

- Những giá trị bị cấm.
- Những định danh phải duy nhất.
- Những mối quan hệ phải tồn tại.
- Những thay đổi phải nguyên tử.
- Những hàng được phép xóa và tác động dây chuyền.
- Những truy vấn/đếm phải cho kết quả đúng khi bảng trống.
- Những trường hợp hai request cùng ghi.

Đây là nền tảng để **đo đúng hiệu năng mà không đánh đổi tính toàn vẹn**.

## 29. Bài tập thực hành có đáp án và giải thích

Các bài tập sử dụng **PostgreSQL** hoặc mô hình quan hệ đã giới thiệu. Một số đề giả định các bảng `students`, `courses`, `enrollments` đã được tạo theo mục 10. Hãy tự suy luận về **tính hợp lệ của dữ liệu** trước khi đọc lời giải.

### Bài 1. Quan hệ và bảng có hoàn toàn đồng nghĩa không?

**Đề:** Một quan hệ toán học có thể chứa hai bộ giống hệt nhau không? Một kết quả `SELECT` trong SQL có thể chứa hai hàng giống nhau không?

**Lời giải:** Quan hệ cổ điển là **tập hợp**, nên không chứa hai bộ hoàn toàn giống nhau. SQL thường dùng **bag semantics**, nên `SELECT` không có `DISTINCT` có thể trả hàng trùng.

### Bài 2. Instance hay schema?

**Đề:** Thêm một học viên mới vào `students` có thay đổi schema không?

**Lời giải:** Không, nếu chỉ `INSERT` vào bảng hiện có. **Instance** thay đổi, **schema** vẫn giữ tên cột, kiểu và ràng buộc cũ.

### Bài 3. Cột có thứ tự không?

**Đề:** Bảng có cột `student_code,full_name`. Dùng `SELECT full_name,student_code` có hợp lệ không?

**Lời giải:** Có. SQL cho phép chỉ định **thứ tự cột kết quả** trong `SELECT`. Mô hình logic dựa trên ý nghĩa thuộc tính, không buộc ứng dụng truy cập “cột thứ mấy” ở bảng.

### Bài 4. Thứ tự hàng

**Đề:** Có thể kết luận `SELECT * FROM students` luôn trả theo `student_id` tăng dần vì `student_id` là primary key không?

**Lời giải:** **Không.** Không có `ORDER BY` thì thứ tự hàng không được bảo đảm. Dùng `ORDER BY student_id` khi cần.

### Bài 5. Siêu khóa và khóa ứng viên

**Đề:** Cho `students(student_id,student_code,full_name)` với cả `student_id` và `student_code` duy nhất, không NULL. `{student_id,full_name}` có phải candidate key không?

**Lời giải:** Không, vì `{student_id}` một mình đã đủ duy nhất, nên tập hai thuộc tính **không tối thiểu**. Nó vẫn có thể là **superkey**.

### Bài 6. Hai candidate key

**Đề:** Nếu `student_id` và `student_code` đều duy nhất, không NULL, một bảng có thể có hai candidate key không? Nó có thể có hai khai báo PRIMARY KEY không?

**Lời giải:** Có thể có **nhiều candidate key**; trong SQL mỗi bảng có **tối đa một PRIMARY KEY constraint**, dù constraint ấy có thể gồm nhiều cột. Candidate key không chọn làm PK là alternate key.

### Bài 7. Tên người có là khóa không?

**Đề:** Hiện tại mọi học viên trong DB đều có tên khác nhau. Có nên dùng `full_name` làm primary key?

**Lời giải:** Không nên nếu nghiệp vụ không bảo đảm tên luôn duy nhất và ổn định. Hai người có thể trùng tên và một người có thể đổi tên. Khóa cần dựa trên **quy tắc đúng trong mọi trạng thái hợp lệ**, không chỉ dữ liệu mẫu.

### Bài 8. Surrogate PK có đủ ngăn trùng mã học viên không?

**Đề:** Bảng có `student_id BIGSERIAL PRIMARY KEY`. Hai hàng mang cùng `student_code='ST001'` có tự bị chặn không?

**Lời giải:** Không, nếu không có ràng buộc thêm. PK nhân tạo chỉ bảo đảm uniqueness của `student_id`. Muốn cấm trùng mã, thêm `NOT NULL UNIQUE(student_code)` hoặc ràng buộc tương đương đúng miền.

### Bài 9. Khóa ghép đăng ký

**Đề:** Một học viên có thể đăng ký nhiều khóa; mỗi khóa có nhiều học viên; một cặp học viên–khóa chỉ xuất hiện tối đa một lần. Nên chọn khóa nào cho bảng trung gian?

**Lời giải:** `PRIMARY KEY(student_id,course_id)` là một lựa chọn trực tiếp. Mỗi cột riêng không duy nhất, nhưng **cặp** là duy nhất.

### Bài 10. Học lại khóa nhiều lần

**Đề:** Nếu học viên có thể học lại cùng course qua nhiều kỳ, `PRIMARY KEY(student_id,course_id)` có còn biểu diễn đúng mọi lượt đăng ký không?

**Lời giải:** Không. Có thể dùng `offering_id` hoặc `attempt_no` theo nghiệp vụ, ví dụ `UNIQUE(student_id,course_id,attempt_no)` kèm surrogate PK; hoặc khóa `(student_id,offering_id)` nếu đăng ký gắn với lần mở lớp.

### Bài 11. FK có tự duy nhất không?

**Đề:** Cột `enrollments.course_id` có FK tới `courses.course_id`. Nhiều học viên có được dùng cùng một `course_id` không?

**Lời giải:** Có. FK yêu cầu khóa học **tồn tại**, không tự yêu cầu cột ở phía con phải duy nhất.

### Bài 12. Chèn khóa ngoại mồ côi

**Đề:** `students` không chứa `student_id=-1`. Cố chèn đăng ký trỏ tới -1 có hợp lệ nếu FK đang hoạt động không?

**Lời giải:** Không. Ràng buộc **REFERENCES students(student_id)** phải ngăn tham chiếu mồ côi theo điều kiện áp dụng.

### Bài 13. Quan hệ một–nhiều

**Đề:** Mỗi nhân viên thuộc một phòng ban, một phòng ban có nhiều nhân viên. FK nên nằm trong bảng nào?

**Lời giải:** Thường đặt `department_id` ở `employees`, tham chiếu `departments(department_id)`. Dùng `NOT NULL` nếu mọi nhân viên bắt buộc thuộc một phòng ban.

### Bài 14. Một–một tùy chọn

**Đề:** `student_profiles.student_id` vừa PK vừa FK tới `students.student_id`. Nó có bảo đảm mọi học viên bắt buộc có profile không?

**Lời giải:** Không. Nó bảo đảm **một profile thuộc một học viên tồn tại**, và **tối đa một profile cho mỗi học viên**. Có thể vẫn có học viên không có profile.

### Bài 15. Nhiều–nhiều và thuộc tính quan hệ

**Đề:** Điểm số một học viên đạt trong một khóa nên nằm ở `students`, `courses` hay `enrollments`?

**Lời giải:** Thường nằm ở **`enrollments`**, vì nó phụ thuộc vào **cặp học viên–khóa học**, không chỉ học viên hoặc chỉ khóa học. Nếu cần nhiều bài/attempt, phải mở rộng mô hình.

### Bài 16. NOT NULL và chuỗi rỗng

**Đề:** `full_name TEXT NOT NULL` có ngăn `full_name=''` hoặc `full_name='   '` không?

**Lời giải:** Không. `NOT NULL` chỉ cấm `NULL`. Muốn không để tên trống/chuỗi trắng, thêm validation hoặc `CHECK` phù hợp.

### Bài 17. CHECK và NULL

**Đề:** `CHECK(score BETWEEN 0 AND 10)` có cấm `score=NULL` trong PostgreSQL không?

**Lời giải:** Không. Với `NULL`, biểu thức có thể là `UNKNOWN`, và `CHECK` chấp nhận `TRUE` hoặc `UNKNOWN`. Nếu bắt buộc có điểm, cần `NOT NULL` hoặc quy tắc khác.

### Bài 18. UNIQUE và NULL

**Đề:** Trong PostgreSQL với `email TEXT UNIQUE` và **không có NOT NULL**, nhiều hàng `email=NULL` có thể cùng tồn tại theo mặc định không?

**Lời giải:** Có. PostgreSQL mặc định thường coi những giá trị `NULL` là phân biệt cho `UNIQUE`. Muốn bắt buộc email, dùng `NOT NULL`; nếu cần uniqueness theo cách xử lý NULL khác, phải chọn tính năng/constraint phù hợp với phiên bản.

### Bài 19. DEFAULT

**Đề:** `status TEXT NOT NULL DEFAULT 'enrolled'` có cấm người dùng chèn `status='invalid'` không?

**Lời giải:** Không. `DEFAULT` chỉ cấp giá trị khi không nhập cột hoặc dùng `DEFAULT`. Phải thêm `CHECK(status IN (...))` hoặc quy tắc khóa ngoại tới bảng trạng thái thích hợp.

### Bài 20. Tính nhất quán trạng thái

**Đề:** Theo schema mục 10, `status='completed', score=NULL, completed_at=now()` có hợp lệ không?

**Lời giải:** Không. `enrollments_completion_consistency` yêu cầu khi hoàn thành phải có **cả điểm và thời điểm hoàn thành**.

### Bài 21. Điểm ngoài miền

**Đề:** `score=12.50` có phù hợp với `NUMERIC(4,2)` nhưng vi phạm ràng buộc điểm trong mẫu không?

**Lời giải:** `NUMERIC(4,2)` có thể biểu diễn 12.50, nhưng `CHECK(score IS NULL OR score BETWEEN 0 AND 10)` cấm giá trị trên 10. **Kiểu lưu** và **miền nghiệp vụ** là hai lớp quy tắc.

### Bài 22. Cập nhật nhiều cột một lần

**Đề:** Muốn chuyển trạng thái đăng ký sang `completed`, vì sao câu `UPDATE` chỉ thay `status` có thể thất bại?

**Lời giải:** Vì ràng buộc nhất quán còn yêu cầu `score` và `completed_at` khác NULL. Cần cập nhật các cột liên quan trong **một câu UPDATE hoặc quy trình transaction hợp lệ** để không phá constraint.

### Bài 23. RESTRICT và CASCADE

**Đề:** Đã có lượt đăng ký tham chiếu khóa học. `ON DELETE RESTRICT` khác `ON DELETE CASCADE` thế nào?

**Lời giải:** RESTRICT ngăn xóa hàng cha khi còn tham chiếu; CASCADE có thể xóa các hàng con tương ứng. Chọn dựa trên **vòng đời dữ liệu/retention**, không chỉ vì câu lệnh xóa chạy nhanh hơn.

### Bài 24. LEFT JOIN đếm 0

**Đề:** Có một khóa chưa ai đăng ký. Vì sao dùng `COUNT(e.student_id)` thay vì `COUNT(*)` trong một `LEFT JOIN` để đếm đăng ký?

**Lời giải:** Hàng cha vẫn được giữ với các cột con `NULL`. `COUNT(e.student_id)` chỉ đếm giá trị **khác NULL**, nên cho 0 với khóa trống; `COUNT(*)` đếm cả hàng kết quả ghép ấy và có thể cho 1.

### Bài 25. Điều kiện sau LEFT JOIN

**Đề:** Muốn giữ cả khóa không có lượt `completed`, nên đặt `e.status='completed'` trong `ON` hay trong `WHERE` của truy vấn LEFT JOIN thông thường?

**Lời giải:** Thường đặt **trong `ON`** để lọc hàng con mà vẫn giữ khóa học không có match. Nếu đặt `WHERE e.status='completed'`, các hàng có `e.status=NULL` sẽ bị loại, làm mất hiệu ứng giữ đầy đủ hàng cha.

### Bài 26. Tìm hàng NULL

**Đề:** Viết truy vấn tìm lượt đăng ký chưa có điểm.

**Lời giải:**

~~~sql
SELECT student_id, course_id, status
FROM enrollments
WHERE score IS NULL;
~~~

Không dùng `score = NULL`; SQL dùng `IS NULL`.

### Bài 27. NOT EXISTS

**Đề:** Viết truy vấn tìm học viên chưa có bất kỳ lượt đăng ký nào.

**Lời giải:**

~~~sql
SELECT s.student_id, s.student_code
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
);
~~~

`NOT EXISTS` kiểm tra không tồn tại hàng liên quan; cách này không phụ thuộc bẫy `NOT IN` khi tập con chứa `NULL`.

### Bài 28. Đếm đăng ký theo khóa

**Đề:** Viết truy vấn trả mã khóa học và số lượt đăng ký, kể cả khóa trống.

**Lời giải:**

~~~sql
SELECT
    c.course_code,
    COUNT(e.student_id) AS enrollment_count
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
GROUP BY c.course_id, c.course_code
ORDER BY c.course_code;
~~~

`LEFT JOIN` giữ khóa trống, `COUNT(e.student_id)` cho 0 khi không có hàng đăng ký.

### Bài 29. Quan hệ và thứ tự

**Đề:** Muốn xem danh sách khóa học theo mã giảm dần, thêm điều kiện gì?

**Lời giải:**

~~~sql
SELECT course_code, title
FROM courses
ORDER BY course_code DESC;
~~~

Nếu có yêu cầu phân trang ổn định, còn cần xét **thứ tự phá hòa** bằng các thuộc tính duy nhất trong `ORDER BY`.

### Bài 30. Phụ thuộc bộ phận

**Đề:** Bảng `registration(student_id, course_id, student_name, course_title, score)` có khóa ghép `(student_id,course_id)`. Thuộc tính nào có thể chỉ phụ thuộc một phần khóa?

**Lời giải:** `student_name` phụ thuộc `student_id`, `course_title` phụ thuộc `course_id` theo giả định nghiệp vụ; đây là dấu hiệu **partial dependency** và lặp dữ liệu, nên tách thông tin thực thể.

### Bài 31. Phụ thuộc bắc cầu

**Đề:** `employee_id→department_id` và `department_id→department_name`. Vì sao lưu `department_name` ở mọi hàng nhân viên có thể gây bất thường?

**Lời giải:** Đổi tên phòng ban phải sửa nhiều dòng; nếu một dòng không được sửa, cùng `department_id` có nhiều tên. Nên tách bảng `departments` và tham chiếu bằng FK.

### Bài 32. 3NF và BCNF

**Đề:** BCNF có yêu cầu mạnh hơn 3NF không? Có thể một quan hệ ở 3NF nhưng chưa BCNF không?

**Lời giải:** **Có.** BCNF yêu cầu mọi determinant `X` của FD không tầm thường `X→Y` phải là superkey; 3NF cho phép thêm trường hợp thuộc tính phụ thuộc là **prime attribute**. Vì vậy có quan hệ đạt 3NF nhưng chưa BCNF.

### Bài 33. Đếm rồi chèn đồng thời

**Đề:** Hai transaction cùng đọc “học viên có 4 đăng ký” rồi cùng chèn một đăng ký khác. Quy tắc “tối đa 5” có tự được bảo đảm bằng hai câu query ấy không?

**Lời giải:** Không. Cả hai có thể nhìn cùng trạng thái cũ và cùng chèn thành 6 đăng ký. Cần cơ chế transaction/locking/isolation hoặc điều kiện cập nhật nguyên tử phù hợp, được áp dụng nhất quán trên mọi đường ghi.

### Bài 34. Transaction và idempotency

**Đề:** Một request đã commit transaction rồi response bị mất, client retry. Tính atomic của từng transaction có tự ngăn ghi trùng không?

**Lời giải:** Không. Atomicity không đồng nghĩa idempotency. Cần khóa nghiệp vụ/`request_id`, ràng buộc UNIQUE, upsert hoặc quy trình giao dịch tránh lặp side effects theo hợp đồng.

### Bài 35. Foreign key và index

**Đề:** PostgreSQL có FK từ `enrollments.course_id` tới `courses.course_id`. Có chắc một index đơn cột `enrollments(course_id)` tự xuất hiện không?

**Lời giải:** Không. FK bảo vệ tham chiếu; PostgreSQL không tự tạo index phía con chỉ vì khai FK. Có thể cân nhắc index theo truy vấn và thao tác xóa/sửa ở bảng cha.

### Bài 36. Khi nào cần migration?

**Đề:** Bảng `students` đã có hàng, muốn thêm `country_code NOT NULL` nhưng không biết giá trị cũ. Có thể chỉ thêm cột NOT NULL ngay mà không có kế hoạch không?

**Lời giải:** Cần đánh giá. Có thể thêm cột nullable trước, backfill hợp lệ, cập nhật code ghi, rồi đặt `NOT NULL` khi dữ liệu đáp ứng. Thời gian khóa và cú pháp tùy DBMS/phiên bản.

### Bài 37. Khóa học và lần mở lớp

**Đề:** Cùng `course_code=CS101` mở hai lớp trong hai kỳ khác nhau, học viên đăng ký cả hai. Khóa `(student_id,course_id)` có đủ lưu cả hai đăng ký không?

**Lời giải:** Không. Nên biểu diễn **course_offerings** và gắn enrollment với `offering_id`, hoặc dùng khóa đủ phân biệt các lần mở lớp theo nghiệp vụ.

### Bài 38. Xóa một khóa học có lịch sử điểm

**Đề:** Có nên dùng `ON DELETE CASCADE` trên mọi bảng liên quan để xóa khóa học nhanh hơn không?

**Lời giải:** Không nên tự động. Có thể làm mất lịch sử điểm, chứng nhận hoặc kiểm toán. Cần mô tả retention, quyền xóa, archiving và hành động tham chiếu cho từng loại dữ liệu.

### Bài 39. Cấu trúc JSON và quan hệ

**Đề:** Nếu lưu mọi đăng ký của học viên vào một mảng JSON trong `students`, có còn cần quan tâm khóa và ràng buộc không?

**Lời giải:** **Vẫn cần.** JSON có thể là lựa chọn hợp lệ cho dữ liệu biến đổi nhưng không tự bảo đảm mỗi mã khóa tồn tại, không trùng, hoặc đồng bộ khi hai request cùng sửa. Nếu nghiệp vụ cần query/constraint quan hệ mạnh, bảng trung gian thường tự nhiên hơn.

### Bài 40. Tính đúng trước tối ưu

**Đề:** Một bảng gộp lớn giúp truy vấn ít JOIN hơn nhưng có rủi ro cập nhật sai tên khóa học. Có nên giữ thiết kế ấy chỉ vì SELECT hiện nhanh hơn một lần benchmark không?

**Lời giải:** Chưa thể kết luận. Cần bảo đảm **mô hình và tính đúng dữ liệu**, đo workload thật, và nếu denormalize có chủ đích phải có cơ chế duy trì nhất quán. Một benchmark đọc nhanh không bù cho dữ liệu sai.

## 30. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Quan hệ toán học và bảng SQL là một khái niệm hoàn toàn giống nhau.” | Quan hệ cổ điển là **tập** các bộ; SQL thường có **bag semantics** và `NULL`. |
| “Một bảng SQL không thể có hai hàng giống nhau.” | Không có PK/UNIQUE phù hợp, các hàng có thể trùng. |
| “Dữ liệu được lưu theo đúng thứ tự nhìn thấy trên màn hình.” | Thứ tự hàng truy vấn chỉ được bảo đảm bằng `ORDER BY` phù hợp. |
| “Schema là toàn bộ dữ liệu hiện có.” | Schema mô tả cấu trúc/ràng buộc; instance là dữ liệu tại thời điểm xét. |
| “Cột kiểu TEXT có thể lưu mọi thứ nên không cần type/constraint.” | DB mất khả năng kiểm tra nhiều quy tắc miền và phép toán nếu lạm dụng chuỗi. |
| “Mọi cột tên id đều tự là primary key.” | Cần khai báo và thực thi ràng buộc PK/UNIQUE thích hợp. |
| “Một bảng chỉ có tối đa một candidate key.” | Có thể có nhiều candidate key; chỉ có một khai báo PRIMARY KEY. |
| “Siêu khóa và khóa ứng viên là một.” | Candidate key là **siêu khóa tối thiểu**. |
| “Full name không trùng trong dữ liệu mẫu nên là khóa tốt.” | Khóa dựa trên quy tắc duy nhất và ổn định trong mọi trạng thái hợp lệ. |
| “Surrogate key tự bảo đảm các mã nghiệp vụ không trùng.” | Phải đặt UNIQUE trên thuộc tính nghiệp vụ khi cần. |
| “Primary key chỉ có đúng một cột.” | Có thể là **khóa ghép nhiều cột**. |
| “UNIQUE(student_id) thích hợp cho bảng đăng ký nhiều khóa.” | Nó sẽ cấm một học viên đăng ký nhiều khóa; thường cần UNIQUE/PK trên **cặp student–course**. |
| “Foreign key luôn duy nhất ở bảng con.” | FK kiểm tra tham chiếu; nhiều hàng con có thể tham chiếu một hàng cha. |
| “Foreign key có thể tham chiếu bất cứ cột nào ở bảng cha.” | Phía cha cần một khóa duy nhất/được DBMS chấp nhận để bảo toàn tham chiếu. |
| “Foreign key giống JOIN.” | FK là constraint khi ghi; JOIN là phép truy vấn kết hợp dữ liệu. |
| “Có FK nên mọi hàng cha phải có ít nhất một hàng con.” | FK ngăn con tham chiếu cha không tồn tại; không bắt buộc cha có con. |
| “NOT NULL cấm chuỗi rỗng và khoảng trắng.” | Nó chỉ cấm `NULL`; cần CHECK/validation bổ sung. |
| “UNIQUE luôn chỉ cho phép tối đa một NULL.” | PostgreSQL mặc định có thể cho nhiều NULL; quy tắc tùy DB/constraint. |
| “CHECK(score BETWEEN 0 AND 10) cấm NULL.” | `CHECK` thường chấp nhận `UNKNOWN`; dùng NOT NULL khi cần. |
| “DEFAULT status chỉ cho phép đúng một trạng thái.” | DEFAULT cấp giá trị khi không đưa vào; CHECK/FK mới giới hạn miền. |
| “`score = NULL` tìm các hàng chưa có điểm.” | Dùng `IS NULL`; phép bằng với NULL cho UNKNOWN. |
| “NULL nghĩa 0 hoặc chuỗi rỗng.” | NULL là dấu hiệu vắng thông tin theo ngữ nghĩa được định nghĩa, không đồng nhất với giá trị số/chuỗi. |
| “ON DELETE CASCADE luôn tiện hơn RESTRICT.” | CASCADE có thể xóa lịch sử quan trọng; phải xét vòng đời dữ liệu. |
| “LEFT JOIN + COUNT(*) luôn trả 0 với cha không có con.” | Hàng cha vẫn xuất hiện một dòng ghép NULL; dùng `COUNT(non_null_child_key)` để đếm con. |
| “WHERE và ON luôn tương đương khi lọc bảng con sau LEFT JOIN.” | WHERE có thể loại hàng cha không có match; ON giữ ý nghĩa LEFT JOIN. |
| “Tách bảng bao giờ cũng làm truy vấn nhanh hơn.” | Chuẩn hóa bảo vệ tính toàn vẹn/giảm lặp; hiệu năng phụ thuộc query và index. |
| “Chuẩn hóa nghĩa là thêm càng nhiều bảng càng tốt.” | Phải dựa vào FD, khóa và bất thường thực tế, không chia tùy tiện. |
| “1NF chỉ có thể lưu số hoặc chuỗi đơn giản.” | Tính nguyên tử phụ thuộc miền và thao tác ứng dụng; phải tránh nhóm lặp sai ngữ nghĩa. |
| “3NF và BCNF là một.” | BCNF đặt điều kiện chặt hơn về determinant là superkey. |
| “SELECT rồi INSERT đủ ngăn hai request cùng tạo duplicate.” | Race vẫn có thể xảy ra; cần UNIQUE/transaction để bảo vệ tại DB. |
| “CHECK từng hàng tự ngăn tổng tín chỉ nhiều hàng vượt 24.” | Quy tắc liên hàng cần transaction/thiết kế phù hợp. |
| “Giao dịch tự biết mọi quy tắc nghiệp vụ.” | DB chỉ bảo đảm những constraint và logic đã được thiết kế/thực thi đúng. |
| “ACID là exactly-once khi client retry.” | Atomic transaction không tự tạo idempotency giữa các request. |
| “Có FK thì PostgreSQL tự tạo index ở cột con.” | PostgreSQL không tự lập index phía con chỉ vì FK, dù có thể đáng tạo. |
| “Một index là một khóa nghiệp vụ.” | Index thường là cấu trúc vật lý phục vụ truy vấn; uniqueness cần constraint/unique index đúng. |
| “Thêm index luôn cải thiện mọi thao tác.” | Index có overhead dung lượng và ghi, cần đo workload. |
| “Client-side validation bảo vệ DB tuyệt đối.” | Các đường ghi khác hoặc concurrency có thể vượt qua; DB constraint vẫn quan trọng. |
| “Gắn NOT NULL vào bảng cũ luôn không cần migration.” | Dữ liệu cũ có thể không thỏa; cần kiểm tra/backfill và lộ trình. |
| “COMMIT nghĩa mọi read replica/cache lập tức cập nhật.” | Replica và hệ thống phụ có consistency/độ trễ riêng theo hợp đồng. |
| “PK/FK thay thế backup.” | Constraint không chữa xóa nhầm hợp lệ, hỏng storage hay thảm họa. |
| “Cứ dùng JSON thì không cần khóa, quan hệ và toàn vẹn.” | Định dạng lưu trữ không làm các bất biến nghiệp vụ biến mất. |

## 31. Checklist thiết kế quan hệ từ một yêu cầu thực tế

Dùng checklist này khi review một lược đồ mới:

1. **Thực thể là gì?** Học viên, khóa học, lớp mở, bài nộp hay sự kiện?
2. **Mối quan hệ nào cần một bảng riêng?** N:M hoặc quan hệ có thuộc tính riêng?
3. **Mỗi bảng biểu diễn đúng một loại sự thật theo mô hình đã chọn chưa?**
4. **Mỗi cột có tên, ý nghĩa và đơn vị rõ không?**
5. **Miền giá trị đã rõ chưa?** Mã, số nguyên, số thập phân, thời điểm, trạng thái?
6. **Kiểu SQL có tương ứng với miền không?**
7. **Cột nào bắt buộc NOT NULL?**
8. **Chuỗi rỗng/toàn khoảng trắng có hợp lệ không?**
9. **Những tập thuộc tính nào là superkey và candidate key?**
10. **PRIMARY KEY chọn từ candidate key theo lý do nào?**
11. **Có khóa nghiệp vụ khác cần UNIQUE không?**
12. **Khóa ghép có phản ánh đúng độ duy nhất của mối quan hệ không?**
13. **Natural key có ổn định và phù hợp quyền riêng tư không?**
14. **Dùng surrogate PK có làm quên ràng buộc khóa nghiệp vụ không?**
15. **Foreign keys đã khai đủ cho các tham chiếu bắt buộc chưa?**
16. **FK ghép/NULL handling có đúng với optionality không?**
17. **Đã xác định 0..1, 1..1, 0..N, 1..N theo từng hướng chưa?**
18. **ON DELETE/ON UPDATE có phản ánh vòng đời dữ liệu không?**
19. **CHECK có ngăn mọi giá trị ngoài miền trong phạm vi hàng không?**
20. **Có CHECK nào vô tình chấp nhận NULL do UNKNOWN không?**
21. **DEFAULT có bị nhầm với validation không?**
22. **Có điều kiện liên bảng/liên hàng cần transaction không?**
23. **Bảng có cột nhiều giá trị/nhóm lặp cần tách không?**
24. **Có phụ thuộc bộ phận hoặc bắc cầu gây update anomaly không?**
25. **Các yêu cầu lịch sử/snapshot có được mô hình hóa riêng không?**
26. **Đã kiểm tra insert/update/delete anomaly chưa?**
27. **Có quy tắc tính điểm/đăng ký cần version hoặc idempotency không?**
28. **Các thao tác đồng thời có thể phá bất biến không?**
29. **Transaction isolation/locking đã được chọn phù hợp chưa?**
30. **Những truy vấn cần ORDER BY để có kết quả ổn định chưa?**
31. **LEFT JOIN/COUNT/NULL đã được kiểm tra với bảng trống chưa?**
32. **Các truy vấn có cần index thêm ngoài PK/UNIQUE không?**
33. **Index mới có chi phí ghi/dung lượng bao nhiêu?**
34. **Migrations có xử lý dữ liệu cũ, backfill và rollback/forward-fix không?**
35. **Ứng dụng có kiểm tra quyền người dùng trước khi thay đổi dữ liệu không?**
36. **Có ca test cho mỗi constraint và mỗi lỗi nghiệp vụ không?**
37. **Có test đồng thời cho những thao tác có nguy cơ race không?**
38. **Có nguồn backup, kiểm tra phục hồi và theo dõi lỗi lưu trữ không?**
39. **Có tài liệu hóa phiên bản DBMS, collation, cách xử lý NULL và những cú pháp riêng không?**
40. **Đã phân biệt tối ưu vật lý với tính đúng mô hình logic chưa?**

## 32. Bảng thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa ngắn |
| --- | --- |
| **Relational model** | Mô hình dữ liệu dựa trên quan hệ, thuộc tính, bộ và các ràng buộc |
| **Relation** | Tập các tuple phù hợp với lược đồ theo mô hình cổ điển |
| **Tuple** | Một bộ giá trị trên các thuộc tính của quan hệ |
| **Attribute** | Thuộc tính của một quan hệ, tương ứng ý nghĩa cột |
| **Domain** | Tập giá trị hợp lệ cho một thuộc tính theo đặc tả |
| **Relation schema** | Định nghĩa tên quan hệ, thuộc tính, miền và ràng buộc |
| **Instance** | Tập dữ liệu đang tồn tại ở một thời điểm |
| **Table** | Cấu trúc SQL biểu diễn dữ liệu dạng hàng/cột trong DBMS |
| **Row** | Hàng dữ liệu trong bảng SQL |
| **Column** | Cột có tên/kiểu/constraints trong bảng |
| **Bag semantics** | Kết quả có thể chứa hàng trùng, khác ngữ nghĩa tập hợp cổ điển |
| **SQL** | Ngôn ngữ khai báo truy vấn và thao tác dữ liệu quan hệ theo hệ DBMS |
| **DBMS** | Hệ thống quản lý lưu trữ, truy vấn, transaction và ràng buộc dữ liệu |
| **DDL** | Các câu lệnh định nghĩa/thay đổi cấu trúc dữ liệu |
| **DML** | Các câu lệnh thao tác dữ liệu theo thuật ngữ thông dụng |
| **Constraint** | Quy tắc DB kiểm tra tính hợp lệ của dữ liệu |
| **Superkey** | Tập thuộc tính xác định duy nhất mỗi tuple |
| **Candidate key** | Superkey tối thiểu theo tập thuộc tính |
| **Primary key (PK)** | Candidate key được chọn để định danh hàng, không NULL |
| **Alternate key** | Candidate key không được chọn làm PK |
| **Natural key** | Khóa gắn với thuộc tính có ý nghĩa nghiệp vụ |
| **Surrogate key** | Định danh được tạo ra không trực tiếp mang ý nghĩa nghiệp vụ |
| **Composite key** | Khóa gồm từ hai thuộc tính trở lên |
| **Foreign key (FK)** | Ràng buộc tham chiếu từ hàng con tới khóa hợp lệ ở bảng cha |
| **Referential integrity** | Tính toàn vẹn của quan hệ tham chiếu giữa các bảng |
| **UNIQUE** | Ràng buộc về tính duy nhất theo quy tắc DB |
| **NOT NULL** | Không cho cột mang giá trị NULL |
| **CHECK** | Kiểm tra điều kiện logic của giá trị/hàng theo khả năng DB |
| **DEFAULT** | Giá trị mặc định khi không cung cấp cột hoặc dùng DEFAULT |
| **NULL** | Dấu hiệu thiếu/không xác định giá trị theo ngữ nghĩa SQL |
| **Three-valued logic** | Logic SQL với TRUE, FALSE, UNKNOWN |
| **Cardinality** | Số lượng quan hệ hợp lệ như 1:1, 1:N, N:M |
| **Optionality** | Có bắt buộc có liên kết không: 0..1, 1..1, 0..N, 1..N |
| **Junction table** | Bảng trung gian mô hình hóa liên hệ nhiều–nhiều |
| **JOIN** | Phép kết hợp các hàng từ nhiều bảng theo điều kiện |
| **LEFT JOIN** | Kết hợp giữ toàn bộ hàng phía trái ngay cả khi không khớp |
| **DISTINCT** | Loại bớt những hàng trùng trong kết quả SQL |
| **WHERE** | Điều kiện lọc hàng trong truy vấn |
| **GROUP BY** | Nhóm các hàng để tính toán/aggregate |
| **Functional dependency** | Quy tắc `X→Y`, X xác định Y trong mọi trạng thái hợp lệ |
| **Normalization** | Thiết kế lại cấu trúc theo phụ thuộc/khóa để giảm lặp và bất thường |
| **1NF** | Dạng chuẩn thứ nhất theo điều kiện thuộc tính/giá trị phù hợp |
| **2NF** | Dạng chuẩn loại bỏ phụ thuộc bộ phận sai lệch theo khóa ứng viên |
| **3NF** | Dạng chuẩn với điều kiện FD dựa trên superkey/prime attribute |
| **BCNF** | Dạng chuẩn mạnh hơn, mọi determinant của FD không tầm thường là superkey |
| **Update anomaly** | Một thay đổi phải sửa nhiều dòng, có nguy cơ không nhất quán |
| **Insert anomaly** | Không thể thêm một sự thật độc lập nếu thiếu sự thật khác |
| **Delete anomaly** | Xóa một sự kiện vô tình làm mất một sự thật khác |
| **Transaction** | Nhóm thao tác DB được quản lý như một đơn vị commit/rollback |
| **ACID** | Atomicity, Consistency, Isolation, Durability |
| **Isolation level** | Quy tắc DB cho phép các transaction đồng thời quan sát/ảnh hưởng nhau |
| **MVCC** | Multi-Version Concurrency Control, cách DB quản lý phiên bản để điều phối truy cập |
| **Index** | Cấu trúc vật lý hỗ trợ truy vấn và một số constraint |
| **Query plan** | Kế hoạch thực thi được DBMS chọn cho một truy vấn |
| **Migration** | Quy trình thay đổi schema/dữ liệu có kiểm soát khi hệ thống tiến hóa |
| **Backfill** | Điền/chuyển dữ liệu cũ để đáp ứng lược đồ mới |
| **WAL** | Write-ahead logging, cơ chế ghi log trước nhằm hỗ trợ phục hồi theo DBMS |
| **Durability** | Bảo đảm dữ liệu commit tồn tại qua lỗi thuộc phạm vi đã cam kết |
| **Idempotency** | Thực hiện lại cùng yêu cầu không lặp side effect theo hợp đồng |
| **Denormalization** | Sao chép/gộp dữ liệu có chủ đích để phục vụ mục tiêu nhất định, phải giữ nhất quán |
| **Primary / replica** | Các vai trò nguồn ghi và bản sao dữ liệu trong kiến trúc DB tùy cấu hình |

## 33. Tổng kết: dữ liệu đúng bắt đầu từ mô hình và ràng buộc

**Mô hình quan hệ** tổ chức dữ liệu theo các quan hệ có lược đồ rõ ràng. Ở mức thực hành SQL, chúng được biểu diễn thành **bảng, hàng và cột**, nhưng cần nhớ sự khác biệt giữa **quan hệ toán học dạng tập** và **bảng/kết quả SQL có thể chứa hàng trùng và giá trị NULL**.

**Khóa** trả lời câu hỏi “hàng này là ai?”: candidate key diễn đạt tính duy nhất tối thiểu; primary key là khóa được chọn; khóa ghép định danh theo nhiều thuộc tính; surrogate key hỗ trợ định danh nhân tạo nhưng không thay ràng buộc duy nhất của mã nghiệp vụ. **Khóa ngoại** trả lời câu hỏi “hàng này đang tham chiếu tới ai?”, giúp ngăn tham chiếu không hợp lệ.

**Constraints** như NOT NULL, UNIQUE, PRIMARY KEY, FOREIGN KEY và CHECK đưa nhiều quy tắc trực tiếp xuống DBMS, giúp dữ liệu không phụ thuộc hoàn toàn vào một đường ghi từ ứng dụng. Nhưng những quy tắc liên hàng, phân quyền, tính đúng khi nhiều transaction chạy và độ bền sau lỗi vẫn cần **thiết kế giao dịch, API, lưu trữ và vận hành** phù hợp.

Ba bài học thực hành quan trọng nhất:

1. **Mô hình hóa đúng sự thật nghiệp vụ:** học viên, khóa học, lần mở lớp và đăng ký là những khái niệm khác nhau; khóa và cardinality phải thể hiện đúng chúng.
2. **Đặt ràng buộc tại nơi có thể bảo vệ tất cả đường ghi:** không chỉ kiểm tra bằng biểu mẫu rồi hy vọng không có race hoặc thao tác dữ liệu khác.
3. **Tối ưu sau khi bảo đảm tính đúng:** chuẩn hóa giảm bất thường; index và cấu trúc vật lý giúp truy vấn nhưng không sửa được một schema sai ngữ nghĩa.

Nguyên tắc kết thúc bài học: **“Mỗi bảng biểu diễn một loại sự thật rõ ràng; mỗi khóa nhận diện điều cần nhận diện; mỗi khóa ngoại nối những sự thật có quan hệ; mỗi ràng buộc bảo vệ một điều kiện mà dữ liệu hợp lệ luôn phải thỏa.”**



