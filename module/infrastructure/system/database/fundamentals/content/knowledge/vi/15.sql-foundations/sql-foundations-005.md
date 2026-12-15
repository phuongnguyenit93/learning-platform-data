# SELECT, FROM và WHERE: lựa chọn dữ liệu cần đọc

Một ứng dụng quản lý khóa học lưu thông tin học viên trong cơ sở dữ liệu. Nhân viên cần trả lời các câu hỏi như:

- “Cho tôi xem **tên và thành phố** của tất cả học viên.”
- “Những học viên nào **đang hoạt động và từ 21 tuổi trở lên**?”
- “Có những học viên nào **ở Hà Nội hoặc Huế**?”
- “Ai **chưa cung cấp thành phố**?”
- “Hãy lấy học viên đã đăng ký **khóa SQL101**, không hiển thị mọi thông tin cá nhân.”

Ba thành phần cơ bản của câu lệnh SQL giúp trả lời phần lớn các yêu cầu này là:

- **`SELECT`:** chọn thông tin nào sẽ xuất hiện trong kết quả.
- **`FROM`:** đọc dữ liệu từ bảng hoặc nguồn dữ liệu nào.
- **`WHERE`:** giữ lại những hàng thỏa điều kiện nào.

Đây là nền móng để học truy vấn SQL, liên kết bảng, tổng hợp, chỉ mục, phân trang và kiểm soát quyền truy cập. Bài học thuộc chương **Nền tảng SQL** của module **DATABASE_FUNDAMENTALS**, tập trung vào **lựa chọn dữ liệu cần đọc** — không nhầm truy vấn đọc với lệnh thay đổi dữ liệu như `INSERT`, `UPDATE` hay `DELETE`.

Sau bài học, bạn có thể:

1. Viết câu `SELECT ... FROM ... WHERE ...` chính xác từ một câu hỏi nghiệp vụ.
2. Chọn cột cần đọc thay vì dùng `SELECT *` một cách máy móc.
3. Dùng toán tử so sánh, `AND`, `OR`, `NOT`, `IN`, `BETWEEN`, `LIKE` và `IS NULL` đúng ngữ nghĩa.
4. Phân biệt **lọc hàng**, **chọn cột**, **loại trùng** và **sắp xếp kết quả**.
5. Hiểu thứ tự xử lý **lô-gic** của truy vấn và vì sao bí danh cột thường không dùng trực tiếp trong `WHERE`.
6. Viết truy vấn có tham số, hạn chế đọc dữ liệu không cần thiết và biết các lỗi phổ biến khi chuyển từ yêu cầu sang SQL.

## 1. Hình dạng cơ bản của một câu truy vấn

Cấu trúc phổ biến:

```sql
SELECT column_1, column_2
FROM table_name
WHERE condition;
```

Hãy đọc:

> **Từ** bảng `table_name`, **giữ các hàng** thỏa `condition`, rồi **hiển thị các cột** `column_1` và `column_2`.

Ví dụ:

```sql
SELECT full_name, city
FROM students
WHERE is_active = TRUE;
```

Ý nghĩa: tìm những học viên đang hoạt động và trả về **họ tên** cùng **thành phố**.

| Thành phần | Vai trò | Có bắt buộc trong ví dụ một bảng? |
| --- | --- | --- |
| `SELECT full_name, city` | Chọn cột/biểu thức trong kết quả. | `SELECT` là thành phần cốt lõi; danh sách cột có thể là biểu thức. |
| `FROM students` | Nêu nguồn dữ liệu. | Thường có khi đọc bảng; một số DBMS cho phép `SELECT` hằng số không cần `FROM`. |
| `WHERE is_active = TRUE` | Lọc các hàng theo điều kiện. | **Không**: bỏ `WHERE` nghĩa là không áp dụng điều kiện lọc hàng của mệnh đề này. |
| `;` | Ký hiệu kết thúc câu lệnh SQL trong công cụ/script. | Thường nên dùng để phân tách câu lệnh; một số API không yêu cầu dấu này. |

**Lưu ý:** Thứ tự viết là `SELECT → FROM → WHERE`, nhưng khi **diễn giải kết quả theo lô-gic**, ta hiểu nguồn từ `FROM`, điều kiện từ `WHERE`, rồi danh sách cột từ `SELECT`. Bộ tối ưu cơ sở dữ liệu có thể chọn kế hoạch thực thi vật lý khác.

## 2. Dữ liệu mẫu để thực hành xuyên suốt

Bài học sử dụng **PostgreSQL** để minh họa cú pháp. Các khái niệm chính áp dụng rộng rãi cho SQL, nhưng một số kiểu dữ liệu, hàm và cú pháp khác nhau giữa DBMS.

Giả sử bảng `students` chứa:

| student_id | full_name | city | age | is_active |
| ---: | --- | --- | ---: | --- |
| 1 | An | Hà Nội | 20 | true |
| 2 | Bình | Đà Nẵng | 22 | true |
| 3 | Chi | Hà Nội | 20 | false |
| 4 | Dung | Huế | 25 | true |
| 5 | Hà | Hà Nội | 22 | true |
| 6 | Lan | Huế | 20 | false |
| 7 | Mai | `NULL` | 21 | true |

Trong ví dụ:

- `student_id` là mã duy nhất, không thay thế bằng tên khi nhận diện học viên.
- `city` có thể `NULL`, nghĩa là **chưa có giá trị thành phố**.
- `age` là số nguyên để thuận tiện minh họa điều kiện so sánh; hệ thống thật thường lưu **ngày sinh** thay vì tuổi tính sẵn vì tuổi thay đổi theo thời gian.
- `is_active` là giá trị Boolean và không cho phép `NULL` trong lược đồ ví dụ.
- `registered_at` (cột không hiển thị ở bảng tóm tắt) biểu diễn **thời điểm đăng ký tài khoản**.

### 2.1. Tạo bảng PostgreSQL

```sql
CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    city VARCHAR(100),
    age SMALLINT NOT NULL CHECK (age >= 0),
    is_active BOOLEAN NOT NULL,
    registered_at TIMESTAMPTZ NOT NULL
);
```

### 2.2. Nạp dữ liệu mẫu

```sql
INSERT INTO students
    (student_id, full_name, city, age, is_active, registered_at)
VALUES
    (1, 'An',   'Hà Nội',   20, TRUE,  '2026-01-08 09:15:00+07:00'),
    (2, 'Bình', 'Đà Nẵng',  22, TRUE,  '2026-01-09 10:05:00+07:00'),
    (3, 'Chi',  'Hà Nội',   20, FALSE, '2026-01-10 08:00:00+07:00'),
    (4, 'Dung', 'Huế',      25, TRUE,  '2026-01-11 16:30:00+07:00'),
    (5, 'Hà',   'Hà Nội',   22, TRUE,  '2026-01-12 12:20:00+07:00'),
    (6, 'Lan',  'Huế',      20, FALSE, '2026-01-13 13:45:00+07:00'),
    (7, 'Mai',  NULL,       21, TRUE,  '2026-01-15 00:00:00+07:00');
```

**Quan trọng:** `NULL` ở dòng cuối không nằm trong dấu nháy. `'NULL'` là một **chuỗi văn bản**, không phải dấu hiệu SQL cho giá trị thiếu.

Các ví dụ phía dưới được tính từ đúng **bảy hàng** này. Nếu bạn chạy thêm lệnh `INSERT` hoặc `UPDATE` tùy ý, số hàng thực tế có thể khác.

## 3. `FROM`: xác định dữ liệu được đọc từ đâu

Mệnh đề `FROM` nêu nguồn dữ liệu đầu vào của truy vấn. Nguồn đó có thể là:

- Một bảng cơ sở, như `students`.
- Một **view** đã được định nghĩa trong DBMS.
- Một truy vấn con trả về tập kết quả dạng bảng.
- Nhiều bảng được liên kết qua `JOIN` hoặc một dạng kết hợp khác.
- Những nguồn bảng được DBMS hỗ trợ như CTE hoặc hàm trả bảng.

Bắt đầu với ví dụ đơn giản:

```sql
SELECT student_id, full_name
FROM students;
```

Truy vấn yêu cầu đọc từ bảng `students` và lấy hai cột. Không có `WHERE` nên **không có điều kiện lọc hàng** tại mức truy vấn này: bảy học viên đều thuộc kết quả.

### 3.1. Đặt bí danh cho nguồn dữ liệu

```sql
SELECT s.student_id, s.full_name
FROM students AS s;
```

`s` là **bí danh bảng (table alias)**. Nó giúp viết truy vấn ngắn và rõ, nhất là khi có nhiều bảng cùng chứa những cột như `id` hoặc `name`.

Ở PostgreSQL, khi một bảng được đặt bí danh trong một mức truy vấn, thường phải dùng **bí danh đó** để tham chiếu có tiền tố trong phạm vi tương ứng, ví dụ `s.full_name` thay vì tiếp tục dùng `students.full_name`.

### 3.2. Bí danh không tạo bảng mới

Câu:

```sql
FROM students AS s
```

không đổi tên bảng, không sao chép dữ liệu và không sửa lược đồ. Nó chỉ gán một tên tạm cho **nguồn dữ liệu trong câu truy vấn hiện tại**.

### 3.3. Tránh nhầm tên bảng với dữ liệu đầu vào thực sự

Một truy vấn có thể chạy thành công nhưng đọc **nhầm bảng**, ví dụ bảng `student_accounts` thay vì bảng `students`, nếu hai bảng có các cột tên giống nhau. Vì thế bước đầu tiên khi viết SQL là xác định:

1. Mỗi hàng trong bảng nguồn đại diện cho đối tượng nào?
2. Dữ liệu có bao gồm bản nháp, bản đã xóa mềm hoặc dữ liệu lịch sử không?
3. Người truy vấn có được phép đọc toàn bộ tập hàng đó không?
4. Có cần liên kết bảng khác để trả lời câu hỏi không?

`FROM` không chỉ là cú pháp mà là quyết định về **nguồn sự thật** của câu trả lời.

## 4. `SELECT`: lựa chọn cột cần hiển thị

Mệnh đề `SELECT` quyết định những **cột hoặc biểu thức** sẽ có trong kết quả.

```sql
SELECT student_id, full_name, city
FROM students;
```

Kết quả gồm bảy hàng và ba cột. Dữ liệu `age`, `is_active`, `registered_at` vẫn tồn tại trong bảng, chỉ là không được đưa vào kết quả truy vấn này.

### 4.1. Danh sách cột tường minh

Trong ứng dụng, thường nên liệt kê đúng những cột cần đọc:

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE;
```

Ưu điểm:

- Người đọc biết kết quả gồm dữ liệu nào.
- Giảm dữ liệu không cần thiết truyền qua kết nối.
- Hạn chế vô tình trả thông tin nhạy cảm nếu bảng được bổ sung cột.
- Giúp hợp đồng giữa backend và ứng dụng ổn định hơn khi lược đồ thay đổi.

### 4.2. `SELECT *` là gì?

```sql
SELECT *
FROM students;
```

Dấu `*` yêu cầu lấy **mọi cột** của nguồn theo cơ chế triển khai SQL. Nó thuận tiện khi **khám phá bảng trong môi trường an toàn**, nhưng không phải mặc định tốt cho API sản xuất.

Nếu bảng có thêm `private_note` hoặc `internal_flag`, truy vấn `SELECT *` có thể bắt đầu trả những cột mới mà lập trình viên không chủ ý. Thêm nữa, đọc các cột văn bản lớn có thể làm tăng I/O và lưu lượng truyền dữ liệu.

**`SELECT *` không có nghĩa “chỉ lấy mọi học viên”.** Nó nói về **các cột**, còn việc có giữ tất cả các hàng hay không phụ thuộc các mệnh đề như `WHERE`.

### 4.3. `SELECT` không làm thay đổi giá trị lưu trong bảng

```sql
SELECT full_name, age + 1 AS age_next_year
FROM students;
```

Biểu thức `age + 1` được tính trong **kết quả truy vấn**, không cập nhật cột `age` của bảng. Đây cũng không phải cách chuẩn để tính “tuổi tại ngày này năm sau” cho mọi trường hợp; ví dụ chỉ minh họa một **biểu thức số học** trong danh sách `SELECT`.

## 5. Bí danh cột bằng `AS` và biểu thức tính toán

`AS` trong danh sách `SELECT` thường dùng để đặt **tên hiển thị của cột kết quả**.

```sql
SELECT
    student_id AS id,
    full_name AS student_name,
    age AS student_age
FROM students;
```

Bảng `students` không bị đổi tên cột. Chỉ **đầu ra truy vấn** mang các nhãn `id`, `student_name` và `student_age`.

### 5.1. Biểu thức trong `SELECT`

Có thể tính toán:

```sql
SELECT
    student_id,
    full_name,
    age,
    age + 1 AS age_plus_one,
    age >= 21 AS is_at_least_21
FROM students;
```

Với học viên An, `age_plus_one = 21` và `is_at_least_21 = FALSE`. Với Bình, hai giá trị tương ứng là `23` và `TRUE`.

### 5.2. Hiển thị dữ liệu theo nhánh với `CASE`

```sql
SELECT
    student_id,
    full_name,
    CASE
        WHEN age >= 21 THEN '21+'
        ELSE 'Dưới 21'
    END AS age_group
FROM students;
```

`CASE` tạo ra **một biểu thức kết quả** dựa vào điều kiện. Nó không tự thay đổi dữ liệu và không tương đương với `WHERE`: `CASE` vẫn có thể trả **một hàng cho mỗi học viên**, còn `WHERE` có thể loại bỏ hàng.

### 5.3. Các biểu thức phải có kiểu dữ liệu hợp lệ

`age + 1` hợp lý vì `age` là số. Không nên viết `city + 1` rồi kỳ vọng DBMS tự hiểu chuỗi thành một thành phố mới.

Quy tắc chuyển kiểu tự động khác nhau giữa các DBMS. Với cột ngày giờ, tiền tệ hoặc mã nhận diện, cần dùng đúng kiểu dữ liệu để tránh so sánh và tính toán sai.

## 6. `WHERE`: chỉ giữ những hàng thỏa vị từ

Mệnh đề `WHERE` nhận một điều kiện (*predicate*) và chỉ giữ những hàng mà điều kiện được đánh giá là **`TRUE`** trong SQL.

Ví dụ:

```sql
SELECT student_id, full_name, city
FROM students
WHERE city = 'Hà Nội';
```

Kết quả:

| student_id | full_name | city |
| ---: | --- | --- |
| 1 | An | Hà Nội |
| 3 | Chi | Hà Nội |
| 5 | Hà | Hà Nội |

Các học viên Bình, Dung, Lan không ở Hà Nội. Mai có `city = NULL` nên cũng **không** được điều kiện `= 'Hà Nội'` giữ lại.

### 6.1. Lọc theo số

```sql
SELECT student_id, full_name, age
FROM students
WHERE age >= 21;
```

Kết quả gồm **Bình (22)**, **Dung (25)**, **Hà (22)** và **Mai (21)** — tổng cộng **4 hàng**.

### 6.2. Lọc theo Boolean

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE;
```

Kết quả là **An, Bình, Dung, Hà, Mai** — **5 hàng**.

Trong PostgreSQL, cột Boolean có thể được dùng trực tiếp:

```sql
SELECT student_id, full_name
FROM students
WHERE is_active;
```

Tuy nhiên, cú pháp và cách biểu diễn Boolean có thể khác nhau giữa các DBMS. Để học dễ đối chiếu, các ví dụ tiếp tục dùng `= TRUE`.

### 6.3. Không có `WHERE` thì sao?

```sql
SELECT student_id, full_name
FROM students;
```

Truy vấn không lọc theo thành phố, tuổi hay trạng thái, nên trả cả bảy học viên — giả sử quyền truy cập và các cơ chế bảo mật ở tầng DBMS không tự giới hạn tập hàng mà người dùng được đọc.

**Cảnh báo:** Khi thao tác với dữ liệu thật, bỏ `WHERE` có thể làm ứng dụng đọc một lượng dữ liệu rất lớn. Đối với `UPDATE` hoặc `DELETE`, bỏ `WHERE` còn có thể ảnh hưởng đến nhiều hàng; nhưng đó là **các lệnh thay đổi dữ liệu khác**, không phải hành vi của `SELECT`.

## 7. Những toán tử so sánh thường dùng trong `WHERE`

| Toán tử | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `=` | Bằng. | `age = 20` |
| `<>` | Khác. | `city <> 'Huế'` |
| `!=` | Khác trong một số DBMS, gồm PostgreSQL. | `age != 20` |
| `<` | Nhỏ hơn. | `age < 21` |
| `<=` | Nhỏ hơn hoặc bằng. | `age <= 21` |
| `>` | Lớn hơn. | `age > 21` |
| `>=` | Lớn hơn hoặc bằng. | `age >= 21` |

Nên ưu tiên `<>` khi cần cú pháp “khác” thông dụng theo SQL chuẩn; `!=` có thể được hỗ trợ nhưng không phải cách viết tương thích tuyệt đối ở mọi hệ.

### 7.1. Số phải được so sánh như số

```sql
SELECT student_id, full_name
FROM students
WHERE age = 20;
```

Trong dữ liệu mẫu, câu này trả **An, Chi, Lan**. Đừng dựa vào chuyện DBMS tự ép chuỗi `'20'` thành số: việc chuyển kiểu ngầm có thể khác nhau và tạo lỗi khó kiểm soát.

### 7.2. Chuỗi thường dùng dấu nháy đơn

```sql
WHERE city = 'Huế'
```

`'Huế'` là **giá trị chuỗi**. Trong SQL, dấu nháy kép thường liên quan đến **định danh** (tên bảng/cột có phân biệt chữ hoa/thường hoặc ký tự đặc biệt), không nên thay tùy tiện dấu nháy đơn bằng dấu nháy kép.

### 7.3. So sánh chuỗi phụ thuộc quy tắc đối chiếu

Hai giá trị như `'Hà Nội'` và `'hà nội'` có được xem là bằng nhau hay không có thể phụ thuộc **collation**, kiểu dữ liệu và DBMS. Tìm kiếm không phân biệt hoa–thường phải là **yêu cầu được định nghĩa rõ**, không ngầm đoán mọi hệ đều xử lý như nhau.

## 8. Kết hợp điều kiện bằng `AND`, `OR` và `NOT`

Nhiều truy vấn nghiệp vụ cần xét hơn một điều kiện.

### 8.1. `AND`: tất cả điều kiện phải đúng

“Đang hoạt động **và** từ 21 tuổi”:

```sql
SELECT student_id, full_name, age
FROM students
WHERE is_active = TRUE
  AND age >= 21;
```

Kết quả gồm **Bình (2)**, **Dung (4)**, **Hà (5)** và **Mai (7)**.

### 8.2. `OR`: ít nhất một điều kiện đúng

“Ở Hà Nội **hoặc** Huế”:

```sql
SELECT student_id, full_name, city
FROM students
WHERE city = 'Hà Nội'
   OR city = 'Huế';
```

Kết quả gồm **An, Chi, Dung, Hà, Lan** — tổng **5 hàng**.

### 8.3. `NOT`: phủ định điều kiện

“Không ở Huế”:

```sql
SELECT student_id, full_name, city
FROM students
WHERE NOT (city = 'Huế');
```

Kết quả là **An, Bình, Chi, Hà** — **4 hàng**, **không** gồm Mai vì `city` của Mai là `NULL` và điều kiện bị phủ định vẫn là `UNKNOWN`, không thành `TRUE`.

### 8.4. Dùng ngoặc vì `AND` và `OR` có độ ưu tiên khác nhau

Hai câu truy vấn sau **không tương đương**:

```sql
-- A: đang hoạt động VÀ (ở Hà Nội HOẶC Huế).
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
  AND (city = 'Hà Nội' OR city = 'Huế');
```

Kết quả A: **An, Dung, Hà**.

```sql
-- B: (đang hoạt động VÀ ở Hà Nội) HOẶC ở Huế.
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
  AND city = 'Hà Nội'
   OR city = 'Huế';
```

Kết quả B: **An, Dung, Hà, Lan**. Lan không hoạt động nhưng vẫn được giữ vì nhánh `OR city = 'Huế'` đúng.

Trong SQL, `AND` thường được xét với ưu tiên cao hơn `OR`. **Hãy dùng dấu ngoặc** để biểu thức phản ánh câu hỏi nghiệp vụ và tránh tranh cãi khi bảo trì.

## 9. `IN`: so sánh với một danh sách giá trị

Khi cần chọn những hàng có giá trị nằm trong một tập:

```sql
SELECT student_id, full_name, city
FROM students
WHERE city IN ('Hà Nội', 'Huế');
```

Với ví dụ này, kết quả giống điều kiện:

```sql
WHERE city = 'Hà Nội' OR city = 'Huế'
```

— gồm **An, Chi, Dung, Hà, Lan**.

### 9.1. `IN` không tạo hàng trùng vì giá trị lặp trong danh sách

```sql
WHERE city IN ('Huế', 'Huế')
```

không làm một học viên ở Huế xuất hiện hai lần. `IN` đánh giá điều kiện **hàng có khớp hay không**, không nhân hàng theo số phần tử của danh sách.

### 9.2. `NOT IN` và `NULL`

Cần đặc biệt cẩn thận:

```sql
WHERE city NOT IN ('Hà Nội', 'Huế')
```

Kết quả chỉ gồm **Bình ở Đà Nẵng**; Mai có `city = NULL` không thỏa điều kiện.

Nguy hiểm hơn, biểu thức như:

```sql
WHERE student_id NOT IN (1, NULL)
```

**không chọn được những student_id khác 1** theo cách người mới thường kỳ vọng. Với `student_id` khác 1, so sánh với `NULL` làm kết quả `NOT IN` trở thành `UNKNOWN`. Vì `WHERE` loại `UNKNOWN`, truy vấn không trả hàng nào trên bộ dữ liệu mẫu.

Trong truy vấn con, nếu tập bên phải của `NOT IN` có thể chứa `NULL`, thường nên xem xét `NOT EXISTS` hoặc lọc `NULL` rõ ràng theo ngữ nghĩa nghiệp vụ.

### 9.3. Danh sách lớn nên được truyền bằng tham số

Không nối thủ công chuỗi SQL như `IN ('...')` từ các giá trị nhập tự do. Driver có cơ chế binding tham số; PostgreSQL còn có kiểu mảng và phép `= ANY(...)`. Cách truyền danh sách phải chọn theo DBMS và thư viện truy cập dữ liệu.

## 10. `BETWEEN` và các điều kiện khoảng

Cú pháp:

```sql
WHERE age BETWEEN 20 AND 22
```

có nghĩa gần tương đương:

```sql
WHERE age >= 20 AND age <= 22
```

**`BETWEEN` bao gồm cả hai đầu mút.**

Với dữ liệu mẫu, học viên có tuổi 20, 21 hoặc 22 là **An, Bình, Chi, Hà, Lan, Mai** — **6 người**. Dung 25 tuổi không thỏa.

### 10.1. Khoảng đóng và nửa mở

| Điều kiện | Ý nghĩa |
| --- | --- |
| `age BETWEEN 20 AND 22` | Tuổi từ 20 tới 22, **gồm cả 20 và 22**. |
| `age >= 20 AND age < 22` | Tuổi từ 20 tới **trước 22**. |
| `age > 20 AND age <= 22` | Lớn hơn 20 và không lớn hơn 22. |
| `age > 22` | Chỉ nhận số lớn hơn 22. |

Không nên dùng `BETWEEN` theo thói quen nếu nghiệp vụ muốn **loại trừ đầu mút trên**.

### 10.2. Thận trọng khi lọc ngày giờ

Với timestamp, điều kiện:

```sql
WHERE registered_at BETWEEN
      TIMESTAMPTZ '2026-01-15 00:00:00+07:00'
  AND TIMESTAMPTZ '2026-01-15 23:59:59+07:00'
```

có thể **bỏ sót** sự kiện sau `23:59:59` nhưng trước nửa đêm, vì timestamp có thể chứa phần giây.

Khi muốn toàn bộ **một ngày địa phương**, ưu tiên khoảng **nửa mở**:

```sql
WHERE registered_at >=
      TIMESTAMPTZ '2026-01-15 00:00:00+07:00'
  AND registered_at <
      TIMESTAMPTZ '2026-01-16 00:00:00+07:00'
```

Dữ liệu mẫu có **Mai (7)** ở đúng đầu ngày 15/01 nên được tính. Hai mốc có offset `+07:00` phù hợp với ví dụ tại Việt Nam. Với một vùng có thay đổi giờ mùa hè, phải xác định **hai ranh giới ngày theo múi giờ của vùng**, không đơn giản cộng 24 giờ vào một instant.

## 11. `LIKE`: tìm mẫu ký tự

`LIKE` cho phép so sánh chuỗi với một **mẫu (pattern)**. Hai ký tự đại diện quan trọng là:

- `%`: khớp với **không hoặc nhiều ký tự**.
- `_`: khớp với **đúng một ký tự**.

Ví dụ:

```sql
-- Tên bắt đầu bằng chữ A.
SELECT student_id, full_name
FROM students
WHERE full_name LIKE 'A%';
```

Với dữ liệu mẫu trên PostgreSQL theo cách so khớp thường gặp, kết quả là **An**.

```sql
-- Tên có đúng ba ký tự theo quy tắc so khớp của DBMS/collation.
SELECT student_id, full_name
FROM students
WHERE full_name LIKE '___';
```

Kết quả ở ví dụ là **Bình? Không**: “Bình” có bốn ký tự chữ cái theo cách đếm thông thường, còn “Dung” cũng có bốn. Mẫu `'___'` khớp tên ba ký tự như “Lan” nếu cách so khớp của hệ thống phù hợp. Cần lưu ý ký tự Unicode có thể có cách biểu diễn kết hợp; `_` không phải một cam kết tổng quát về “một ký tự người dùng nhìn thấy” trên mọi DBMS.

### 11.1. `LIKE` không phải so sánh bằng thông thường

```sql
WHERE full_name = 'An'
```

chỉ yêu cầu giá trị bằng `'An'` theo quy tắc so sánh chuỗi.

```sql
WHERE full_name LIKE 'A%'
```

yêu cầu tên **bắt đầu bằng A**, có thể phù hợp nhiều giá trị khác khi bảng phát triển.

### 11.2. Tìm không phân biệt hoa–thường

PostgreSQL hỗ trợ toán tử **`ILIKE`**:

```sql
SELECT student_id, full_name
FROM students
WHERE full_name ILIKE 'a%';
```

`ILIKE` là tính năng của PostgreSQL, **không phải cú pháp chung mọi DBMS**. Ở nơi khác có thể cần collation hoặc chuẩn hóa biểu thức/giá trị. Hành vi với tiếng Việt, dấu và Unicode cũng phụ thuộc cấu hình.

### 11.3. Dấu `%` và `_` do người dùng nhập

Nếu người dùng muốn tìm **ký tự phần trăm `%` thật**, không được đưa nó vào `LIKE` mà không có quy tắc escape, vì `%` sẽ được hiểu là wildcard. SQL có cú pháp `ESCAPE` và các DBMS có hành vi/tiện ích khác nhau.

**Nguyên tắc:** phân biệt **mẫu tìm kiếm được ứng dụng chủ động tạo** và **chuỗi nhập thô của người dùng**; kiểm soát escape và truyền tham số an toàn.

## 12. `NULL`: dữ liệu thiếu không phải chuỗi rỗng hoặc số 0

Ở bảng mẫu, Mai có `city = NULL`. Điều này không có nghĩa Mai ở thành phố tên “NULL”, và cũng không có nghĩa Mai ở một thành phố rỗng đã được xác định.

Dùng:

```sql
SELECT student_id, full_name
FROM students
WHERE city IS NULL;
```

Kết quả là **Mai (7)**.

Để tìm những học viên **đã có giá trị thành phố**:

```sql
SELECT student_id, full_name
FROM students
WHERE city IS NOT NULL;
```

Kết quả gồm **6 người còn lại**.

### 12.1. Vì sao `city = NULL` sai?

Trong SQL, so sánh thông thường với `NULL` thường cho kết quả **`UNKNOWN`**, không phải `TRUE` hoặc `FALSE`.

```sql
SELECT student_id, full_name
FROM students
WHERE city = NULL;
```

Câu này **không tìm ra Mai**. Hãy dùng `IS NULL`.

### 12.2. `WHERE` có logic ba trị

| `city` của hàng | `city = 'Hà Nội'` | Giữ hàng không? |
| --- | --- | --- |
| `'Hà Nội'` | `TRUE` | Có |
| `'Huế'` | `FALSE` | Không |
| `NULL` | `UNKNOWN` | Không |

`WHERE` chỉ giữ hàng có điều kiện **`TRUE`**.

Đặc biệt:

```sql
WHERE city <> 'Hà Nội'
```

**không** giữ Mai, vì `NULL <> 'Hà Nội'` cũng là `UNKNOWN`.

Nếu yêu cầu là “không ở Hà Nội **hoặc chưa rõ thành phố**”, phải viết rõ:

```sql
WHERE city <> 'Hà Nội' OR city IS NULL
```

### 12.3. `NULL` trong biểu thức được chọn

```sql
SELECT student_id, full_name, COALESCE(city, 'Chưa cung cấp') AS display_city
FROM students;
```

`COALESCE` trả giá trị đầu tiên không `NULL`, nên Mai có `display_city = 'Chưa cung cấp'`.

Đây là **giá trị hiển thị được tính trong truy vấn**, không tự cập nhật `city` trong bảng. Tránh dùng chuỗi hiển thị thay cho `NULL` ở dữ liệu gốc khi chúng mang ý nghĩa khác nhau.

## 13. `DISTINCT`: chọn các giá trị kết quả khác nhau

SQL thông thường sử dụng ngữ nghĩa **đa tập (bag/multiset)** trong nhiều kết quả truy vấn: các hàng có thể trùng nhau khi ta chỉ lấy một số cột.

```sql
SELECT city
FROM students;
```

Kết quả có **7 hàng**:

```text
Hà Nội
Đà Nẵng
Hà Nội
Huế
Hà Nội
Huế
NULL
```

Nếu muốn “danh sách những thành phố khác nhau đã được lưu”, dùng:

```sql
SELECT DISTINCT city
FROM students;
```

Kết quả có **4 giá trị khác nhau**, gồm **Hà Nội**, **Đà Nẵng**, **Huế** và một giá trị **`NULL`**. Khi loại trùng, SQL thường coi nhiều giá trị `NULL` thuộc cùng một nhóm kết quả, dù `NULL = NULL` không cho `TRUE` trong `WHERE`.

Nếu yêu cầu chỉ các thành phố **đã biết**, viết:

```sql
SELECT DISTINCT city
FROM students
WHERE city IS NOT NULL;
```

Kết quả có **3 hàng**.

### 13.1. `DISTINCT` trên nhiều cột

```sql
SELECT DISTINCT city, is_active
FROM students;
```

`DISTINCT` xét **cả cặp** `(city, is_active)`:

| city | is_active |
| --- | --- |
| Hà Nội | true |
| Hà Nội | false |
| Đà Nẵng | true |
| Huế | true |
| Huế | false |
| `NULL` | true |

Có **6 cặp khác nhau**. Hai học viên An và Hà đều có cặp `(Hà Nội, true)`, nên chỉ còn một hàng cho cặp ấy.

### 13.2. Khi nào không nên dùng `DISTINCT`?

Nếu nhiệm vụ là **liệt kê từng học viên**, không nên chỉ chiếu `full_name` rồi dùng `DISTINCT`, vì hai học viên khác nhau có thể trùng tên. Nên giữ **`student_id`** để phân biệt từng thực thể.

`DISTINCT` cũng không thay thế việc tìm hiểu **vì sao có hàng lặp sau `JOIN`**, không sửa dữ liệu trùng trong bảng và không thay ràng buộc `UNIQUE`.

## 14. Thứ tự xử lý lô-gic: vì sao bí danh `SELECT` thường không dùng trong `WHERE`?

Một mô hình đơn giản để hiểu truy vấn đọc cơ bản:

```mermaid
flowchart TD
    A["FROM: tìm nguồn dữ liệu"]
    B["WHERE: giữ các hàng phù hợp"]
    C["SELECT: tạo các cột/biểu thức kết quả"]
    D["DISTINCT: bỏ bộ kết quả trùng nếu yêu cầu"]
    E["ORDER BY: sắp xếp khi có"]
    F["LIMIT/OFFSET hoặc FETCH: giới hạn kết quả khi có"]
    A --> B --> C --> D --> E --> F
```

Đây là **thứ tự lô-gic để hiểu ý nghĩa**, không khẳng định DBMS thực thi vật lý từng bước như các hộp trong sơ đồ. Truy vấn có `GROUP BY` và `HAVING` sẽ có thêm các giai đoạn lô-gic.

### 14.1. Bí danh cột được tạo trong `SELECT`

Ví dụ hợp lệ:

```sql
SELECT full_name, age + 1 AS next_age
FROM students
WHERE age >= 21;
```

Ví dụ thường **không hợp lệ** trong PostgreSQL:

```sql
SELECT full_name, age + 1 AS next_age
FROM students
WHERE next_age >= 22;
```

Tại giai đoạn lô-gic `WHERE`, bí danh kết quả `next_age` từ `SELECT` chưa tồn tại như một cột của nguồn.

Cách viết đúng là lọc theo biểu thức gốc:

```sql
SELECT full_name, age + 1 AS next_age
FROM students
WHERE age + 1 >= 22;
```

Hoặc tạo một bảng trung gian qua truy vấn con:

```sql
SELECT q.full_name, q.next_age
FROM (
    SELECT full_name, age + 1 AS next_age
    FROM students
) AS q
WHERE q.next_age >= 22;
```

Ở truy vấn ngoài, `q.next_age` là **cột của nguồn `q`**, nên được dùng trong `WHERE`.

### 14.2. Bí danh bảng có thể dùng trong `WHERE`

Khác với bí danh cột kết quả, bí danh nguồn `s` xuất hiện ở `FROM`:

```sql
SELECT s.full_name
FROM students AS s
WHERE s.age >= 21;
```

Câu này hợp lệ vì `s.age` là cột có sẵn của nguồn `students AS s`.

## 15. `ORDER BY` và `LIMIT`: liên quan nhưng không thay thế ba mệnh đề chính

Truy vấn:

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE;
```

không bảo đảm thứ tự các hàng. Dù bảng được chèn theo `student_id` tăng dần, DBMS vẫn có thể trả kết quả theo thứ tự khác do kế hoạch thực thi.

Nếu muốn sắp xếp:

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
ORDER BY student_id ASC;
```

Kết quả có thứ tự **1, 2, 4, 5, 7**.

### 15.1. Chỉ lấy một số hàng

Trong PostgreSQL:

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
ORDER BY student_id
LIMIT 3;
```

Trả **An, Bình, Dung** — ba học viên đang hoạt động có `student_id` nhỏ nhất.

**Không** dựa vào `LIMIT 3` mà không có `ORDER BY` để lấy “ba hàng đầu” ổn định. Khái niệm “đầu” cần một quy tắc sắp xếp.

### 15.2. Phân trang ổn định

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
ORDER BY student_id
LIMIT 3 OFFSET 3;
```

Với bộ dữ liệu mẫu, kết quả là **Hà (5)** và **Mai (7)**. Cú pháp `LIMIT/OFFSET` không đồng nhất ở mọi DBMS; có hệ dùng `FETCH FIRST`/`OFFSET ... FETCH`.

Ở hệ thống có dữ liệu liên tục được thêm/sửa/xóa, `OFFSET` có thể khiến trang bị lặp hoặc thiếu do tập dữ liệu biến đổi. Phân trang theo khóa (*keyset pagination*) thường là một lựa chọn phù hợp cho dữ liệu lớn khi yêu cầu tính ổn định và hiệu năng; nhưng việc lựa chọn còn phụ thuộc nghiệp vụ.

## 16. `FROM` với nhiều bảng: giới thiệu `JOIN` và `WHERE`

Một truy vấn có thể cần thông tin từ nhiều bảng. Đây là lý do `FROM` có thể chứa **mối nối** thay vì chỉ một bảng.

Để minh họa, tạo bảng khóa học và đăng ký:

```sql
CREATE TABLE courses (
    course_code VARCHAR(12) PRIMARY KEY,
    course_title VARCHAR(200) NOT NULL
);

CREATE TABLE enrollments (
    student_id INTEGER NOT NULL REFERENCES students(student_id),
    course_code VARCHAR(12) NOT NULL REFERENCES courses(course_code),
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('active', 'cancelled')),
    PRIMARY KEY (student_id, course_code)
);

INSERT INTO courses (course_code, course_title)
VALUES
    ('SQL101', 'Nhập môn SQL'),
    ('DB201', 'Mô hình dữ liệu'),
    ('AI301', 'Nhập môn AI');

INSERT INTO enrollments (student_id, course_code, status)
VALUES
    (1, 'SQL101', 'active'),
    (1, 'DB201',  'cancelled'),
    (2, 'SQL101', 'active'),
    (4, 'SQL101', 'active'),
    (5, 'DB201',  'active'),
    (6, 'DB201',  'cancelled');
```

Mỗi hàng của `enrollments` là một liên kết học viên–khóa học. Học viên An có hai bản ghi đăng ký cho hai khóa khác nhau.

### 16.1. Chọn thông tin sau khi nối

Yêu cầu: **“Lấy tên học viên và tên khóa học đang đăng ký hiệu lực.”**

```sql
SELECT s.student_id,
       s.full_name,
       c.course_title
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
JOIN courses AS c
  ON c.course_code = e.course_code
WHERE e.status = 'active'
ORDER BY s.student_id, c.course_code;
```

Kết quả:

| student_id | full_name | course_title |
| ---: | --- | --- |
| 1 | An | Nhập môn SQL |
| 2 | Bình | Nhập môn SQL |
| 4 | Dung | Nhập môn SQL |
| 5 | Hà | Mô hình dữ liệu |

**Vai trò của các phần:**

- `FROM` cùng `JOIN ... ON` xác định cách liên hệ các bảng.
- `WHERE e.status = 'active'` chỉ giữ hàng đăng ký còn hiệu lực.
- `SELECT` quyết định các cột đưa vào kết quả.
- `ORDER BY` trình bày kết quả có thứ tự.

### 16.2. Tránh tích Descartes ngoài ý muốn

Nếu viết nhiều bảng trong `FROM` mà không có điều kiện nối thích hợp, truy vấn có thể tạo rất nhiều tổ hợp hàng:

```sql
-- Minh họa nguy cơ; KHÔNG phải cách tìm học viên đăng ký khóa học.
SELECT s.full_name, c.course_title
FROM students AS s
CROSS JOIN courses AS c;
```

Với 7 học viên và 3 khóa học, có **21 tổ hợp** dù chỉ có sáu bản ghi đăng ký. `CROSS JOIN` là phép toán hợp lệ khi muốn mọi tổ hợp, nhưng không dùng nó thay cho quan hệ đăng ký.

## 17. `WHERE` và `ON` khác nhau trong `LEFT JOIN`

Một lỗi phổ biến là muốn giữ **mọi học viên**, kể cả người chưa có đăng ký đang hiệu lực, nhưng lại đặt điều kiện đăng ký ở sai vị trí.

### 17.1. Điều kiện ở `WHERE` có thể loại hàng không khớp

```sql
SELECT s.student_id, s.full_name, e.course_code
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id
WHERE e.status = 'active';
```

`LEFT JOIN` tạo hàng có các cột `e.* = NULL` cho học viên **không có hàng đăng ký khớp**. Nhưng `WHERE e.status = 'active'` loại các hàng ấy, vì `NULL = 'active'` không phải `TRUE`.

Kết quả thực tế chỉ giữ những đăng ký `active`, không còn đủ mọi học viên.

### 17.2. Đặt điều kiện ghép ở `ON` để giữ phía trái

```sql
SELECT s.student_id, s.full_name, e.course_code
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id
 AND e.status = 'active'
ORDER BY s.student_id;
```

Bây giờ **mọi học viên** vẫn có mặt:

- An, Bình, Dung, Hà có khóa học `active` tương ứng.
- Chi, Lan và Mai có `e.course_code = NULL` trong kết quả vì **không có đăng ký active khớp**, dù Lan có một đăng ký `cancelled`.

### 17.3. Tìm học viên không có đăng ký `active`

```sql
SELECT s.student_id, s.full_name
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id
 AND e.status = 'active'
WHERE e.student_id IS NULL
ORDER BY s.student_id;
```

Kết quả: **Chi (3), Lan (6), Mai (7)**.

Đây là ví dụ quan trọng: một điều kiện trong `ON` xác định hàng nào phía phải **được xem là khớp**, còn điều kiện `WHERE` sau đó xác định hàng nào của **kết quả nối** được giữ. Với `INNER JOIN`, nhiều điều kiện có thể được chuyển giữa `ON` và `WHERE` mà không đổi kết quả; với **`OUTER JOIN`**, không thể chuyển tùy tiện.

## 18. `EXISTS`: lọc theo sự tồn tại thay vì nhân hàng

Yêu cầu: “Liệt kê mỗi học viên **một lần** nếu có ít nhất một đăng ký đang hiệu lực.”

Nếu `JOIN` với `enrollments`, một học viên có nhiều đăng ký `active` có thể xuất hiện nhiều lần. Khi chỉ cần điều kiện **“có tồn tại ít nhất một hàng liên quan”**, dùng `EXISTS` rất rõ ý nghĩa:

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
      AND e.status = 'active'
)
ORDER BY s.student_id;
```

Với dữ liệu mẫu: **An, Bình, Dung, Hà**.

Giải thích:

- Với mỗi học viên, truy vấn con mô tả điều kiện về **sự tồn tại của một đăng ký `active`**.
- `EXISTS` là đúng nếu truy vấn con có **ít nhất một hàng**.
- `SELECT 1` trong truy vấn con là quy ước dễ đọc: `EXISTS` quan tâm **có hàng không**, không phải giá trị cụ thể của biểu thức được chọn.
- Học viên chỉ xuất hiện một lần vì truy vấn ngoài đọc một hàng `students` cho mỗi học viên và không nhân hàng bằng `JOIN`.

Nếu yêu cầu là “học viên **chưa có** đăng ký `active`”, có thể dùng `NOT EXISTS`:

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
      AND e.status = 'active'
)
ORDER BY s.student_id;
```

Kết quả: **Chi, Lan, Mai**.

`EXISTS` là kiến thức mở rộng, nhưng nó minh họa rằng `WHERE` có thể nhận **một điều kiện phức tạp**, không chỉ so sánh một cột với hằng số.

## 19. `COUNT`, `GROUP BY` và sự khác nhau giữa đếm hàng với đọc hàng

`SELECT` cũng có thể chọn **biểu thức tổng hợp** thay vì các cột của từng hàng.

```sql
SELECT COUNT(*) AS student_count
FROM students;
```

Kết quả là **7**, vì `COUNT(*)` đếm mọi hàng.

```sql
SELECT COUNT(city) AS known_city_count
FROM students;
```

Kết quả là **6**, vì `COUNT(city)` bỏ qua hàng có `city = NULL`.

```sql
SELECT COUNT(DISTINCT city) AS distinct_known_cities
FROM students;
```

Kết quả là **3**, vì có ba thành phố **khác nhau và không `NULL`**.

**Chú ý:** `SELECT DISTINCT city` có **4 hàng**, trong đó có một hàng `NULL`, nhưng `COUNT(DISTINCT city)` trả **3** do hàm đếm bỏ qua `NULL`. Không mâu thuẫn: đây là hai phép toán với quy tắc khác nhau.

### 19.1. Đếm theo nhóm thành phố

```sql
SELECT city, COUNT(*) AS student_count
FROM students
GROUP BY city
ORDER BY city;
```

Kết quả có năm? **Không**: có **4 nhóm** gồm Hà Nội (3), Đà Nẵng (1), Huế (2) và nhóm `NULL` (1). Thứ tự giữa các nhóm khi `ORDER BY city` phụ thuộc quy tắc so sánh/NULL ordering của DBMS, nhưng **số lượng từng nhóm** không đổi.

### 19.2. Phân biệt `WHERE` và `HAVING`

- `WHERE` lọc **các hàng đầu vào** trước phép nhóm/tổng hợp.
- `HAVING` (khi dùng) lọc **nhóm** sau khi nhóm/tổng hợp.

Ví dụ đếm số học viên **đang hoạt động** tại từng thành phố:

```sql
SELECT city, COUNT(*) AS active_student_count
FROM students
WHERE is_active = TRUE
GROUP BY city;
```

Kết quả là Hà Nội 2, Đà Nẵng 1, Huế 1, `NULL` 1. Muốn lọc nhóm có từ hai học viên `active` trở lên, có thể thêm:

```sql
HAVING COUNT(*) >= 2
```

ở sau `GROUP BY`; lúc đó chỉ còn **Hà Nội (2)**.

Không dùng `WHERE COUNT(*) >= 2` để lọc tổng hợp nhóm: `WHERE` không phải giai đoạn kiểm tra giá trị tổng hợp của mỗi nhóm.

## 20. Bảo mật: truyền tham số, không nối chuỗi SQL từ đầu vào

Một truy vấn có điều kiện do người dùng cung cấp rất dễ bị viết sai:

```text
-- KHÔNG an toàn: ghép chuỗi đầu vào trực tiếp vào SQL.
sql = "SELECT student_id, full_name FROM students WHERE city = '"
    + user_input + "'"
```

Nếu `user_input` chứa dấu nháy hoặc cú pháp SQL, câu truy vấn có thể thay đổi ý nghĩa hoặc dẫn đến **SQL injection**.

### 20.1. Dùng tham số của driver

Ví dụ PostgreSQL với placeholder dạng `$1`:

```sql
SELECT student_id, full_name, city
FROM students
WHERE city = $1;
```

Ứng dụng gửi `$1` như **giá trị tham số** `'Hà Nội'` thông qua API driver, thay vì ghép nguyên văn vào câu SQL. DBMS và driver xử lý giá trị theo kiểu dữ liệu phù hợp.

Khi có hai điều kiện:

```sql
SELECT student_id, full_name
FROM students
WHERE city = $1
  AND age >= $2;
```

Ví dụ các giá trị binding: `$1 = 'Hà Nội'` và `$2 = 21`. Truy vấn trả **Hà (5)**.

Tên placeholder thay đổi theo driver: có driver dùng `?` hoặc `:name`. Đây là **cách truyền dữ liệu**, không phải phép thay thế thủ công chuỗi `$1` bằng văn bản trước khi gửi SQL.

### 20.2. Tham số thường không dùng để thay tên cột/bảng

Nếu người dùng được chọn trường sắp xếp hoặc cột tìm kiếm, **không nên** nối trực tiếp chuỗi tên cột từ client vào SQL. Hãy ánh xạ một tập giá trị được phép (*allowlist*) sang các định danh SQL được lập trình viên kiểm soát.

Ví dụ giá trị lựa chọn `sort_by = 'name'` có thể ánh xạ tới `ORDER BY full_name`, còn `sort_by = 'id'` ánh xạ tới `ORDER BY student_id`. Tránh biến đầu vào tự do thành cú pháp SQL.

### 20.3. `WHERE` không thay thế phân quyền

Câu:

```sql
WHERE student_id = $1
```

chỉ lọc theo ID được truyền vào. Nếu `$1` đến thẳng từ client, một người có thể thử ID học viên khác. Ứng dụng phải dựa vào **danh tính và quyền được xác thực**, áp dụng chính sách truy cập và, nếu phù hợp, row-level security của DBMS.

**SQL injection**, **kiểm tra quyền truy cập** và **ràng buộc toàn vẹn** là các vấn đề khác nhau; truy vấn có tham số bảo vệ cú pháp/giá trị, không tự quyết định người dùng có được xem bản ghi hay không.

## 21. Hiệu năng: đọc đúng hàng và đúng cột

Mục tiêu của `SELECT` và `WHERE` không chỉ là trả câu trả lời đúng, mà còn **không đọc quá mức cần thiết** khi bảng lớn.

Một số nguyên tắc:

- **Chọn cột đủ dùng:** tránh trả dữ liệu lớn hoặc nhạy cảm không phục vụ tính năng.
- **Lọc theo điều kiện cụ thể:** áp dụng tiêu chí người dùng thực sự yêu cầu.
- **Dùng khóa và chỉ mục phù hợp:** cột `student_id` là PK; những truy vấn theo thành phố hoặc thời điểm có thể cần chỉ mục khác.
- **Không quét mọi hàng rồi lọc ở ứng dụng** nếu DBMS có thể lọc an toàn ngay trong SQL.
- **Không lạm dụng `DISTINCT`:** thao tác loại trùng có chi phí và đôi khi che việc `JOIN` sai.
- **Kiểm tra kế hoạch thực thi** trên dữ liệu đủ đại diện thay vì đoán mọi truy vấn đều dùng chỉ mục.

### 21.1. Ví dụ tạo chỉ mục

```sql
CREATE INDEX idx_students_city
ON students(city);
```

Truy vấn:

```sql
SELECT student_id, full_name
FROM students
WHERE city = 'Hà Nội';
```

có thể sử dụng chỉ mục `idx_students_city` nếu bộ tối ưu thấy có lợi. Với bảy hàng mẫu, **quét bảng** có thể rẻ hơn nên không thể kết luận chỉ mục sẽ được dùng.

### 21.2. Điều kiện thân thiện với chỉ mục

Một điều kiện trực tiếp:

```sql
WHERE registered_at >= $1
  AND registered_at <  $2
```

thường phù hợp để tìm trong chỉ mục B-tree trên `registered_at`, khi `$1`, `$2` đã là timestamp đúng kiểu và timezone.

Ngược lại:

```sql
WHERE registered_at::date = DATE '2026-01-15'
```

có thể khó tận dụng chỉ mục thông thường trên `registered_at` vì phải tính biểu thức trên cột; thêm nữa, khi cột là `TIMESTAMPTZ`, phép chuyển `::date` trong PostgreSQL phụ thuộc **múi giờ của phiên**.

Khi yêu cầu là “ngày 15/01 theo giờ Việt Nam”, tốt hơn là xác định **hai ranh giới instant** đầu ngày địa phương và đầu ngày kế tiếp như mục 10.

### 21.3. `EXPLAIN`

PostgreSQL hỗ trợ:

```sql
EXPLAIN
SELECT student_id, full_name
FROM students
WHERE city = 'Hà Nội';
```

`EXPLAIN` thông thường hiển thị **kế hoạch ước lượng**. `EXPLAIN ANALYZE` còn chạy câu truy vấn để đo thực tế, nên cần cân nhắc khi dùng với lệnh làm thay đổi dữ liệu; trong bài này, chỉ cần hiểu ý nghĩa đối với truy vấn đọc.

## 22. Những khác biệt giữa các hệ quản trị

Những điều cơ bản của `SELECT`, `FROM` và `WHERE` rất phổ biến, nhưng không nên giả định mọi DBMS có cú pháp hoàn toàn giống nhau.

| Chủ đề | Điều cần chú ý |
| --- | --- |
| **Boolean** | PostgreSQL có kiểu `BOOLEAN` và các literal `TRUE`, `FALSE`; các DBMS khác có thể dùng biểu diễn/kiểu khác. |
| **Giới hạn hàng** | PostgreSQL/MySQL thường dùng `LIMIT`; SQL Server hay dùng `TOP` hoặc `OFFSET ... FETCH`; cú pháp khác nhau theo phiên bản. |
| **Tìm kiếm không phân biệt hoa–thường** | PostgreSQL có `ILIKE`; hệ khác thường dùng collation, hàm hoặc cơ chế khác. |
| **Bí danh cột** | Tên kết quả từ `SELECT` nhìn chung không dùng trực tiếp trong `WHERE` cùng mức; khả năng dùng ở `ORDER BY`/`GROUP BY` có chi tiết theo hệ. |
| **Ngày giờ và múi giờ** | Kiểu timestamp và cách chuyển đổi có khác biệt lớn; không suy luận từ chuỗi hiển thị. |
| **`NULL` và so sánh** | Logic ba trị là nền tảng SQL, nhưng các tính năng như `IS DISTINCT FROM` hoặc hàm đặc thù khác nhau. |
| **Chuỗi và collation** | Phân biệt hoa–thường, ký tự có dấu, khoảng trắng có thể khác do cấu hình và kiểu dữ liệu. |
| **`SELECT` không có `FROM`** | PostgreSQL hỗ trợ `SELECT 42 AS answer`; các hệ khác có quy ước như bảng `DUAL` hoặc hỗ trợ khác theo phiên bản. |

**Đừng chuyển SQL giữa PostgreSQL, MySQL, SQL Server, Oracle Database và SQLite chỉ bằng cách đổi tên kiểu dữ liệu.** Với truy vấn dùng các tính năng riêng, cần đọc tài liệu của phiên bản DBMS mục tiêu và kiểm thử kết quả.

## 23. Các lỗi phổ biến và cách phát hiện

| Lỗi dễ gặp | Ví dụ | Vì sao sai / cách sửa |
| --- | --- | --- |
| Dùng `=` để tìm `NULL` | `WHERE city = NULL` | So sánh trả `UNKNOWN`; dùng `IS NULL`. |
| Quên dấu nháy chuỗi | `WHERE city = Hà Nội` | Giá trị chuỗi phải được biểu diễn đúng, ví dụ `'Hà Nội'` hoặc tham số. |
| Nhầm cột với chuỗi | `WHERE 'city' = 'Huế'` | `'city'` là hằng chuỗi, không phải cột `city`. |
| Nhầm `SELECT *` với “tất cả hàng” | `SELECT * FROM students WHERE age > 20` | `*` chọn cột; `WHERE` vẫn lọc hàng. |
| Quên `WHERE` khi cần lọc | `SELECT * FROM students` | Trả mọi hàng nhìn thấy ở nguồn, không chỉ học viên phù hợp. |
| Sai ngoặc `AND`/`OR` | `active AND city='Hà Nội' OR city='Huế'` | Có thể giữ cả người Huế không hoạt động; dùng ngoặc đúng ý định. |
| Dùng bí danh `SELECT` trong `WHERE` | `SELECT age+1 AS x ... WHERE x>21` | `x` chưa là cột nguồn ở mức đó; dùng biểu thức gốc hoặc truy vấn con. |
| Quên `DISTINCT` khi muốn các giá trị khác nhau | `SELECT city FROM students` | SQL có thể giữ giá trị lặp. |
| Dùng `DISTINCT` để “sửa” hai người trùng tên | `SELECT DISTINCT full_name` | Có thể gộp hai học viên khác ID; giữ ID nếu cần từng người. |
| Dùng `BETWEEN` cho timestamp đến `23:59:59` | Lọc một ngày | Có thể bỏ sót phần giây cuối; dùng khoảng nửa mở. |
| Dùng `NOT IN` với tập chứa `NULL` | `NOT IN (1, NULL)` | Kết quả có thể thành `UNKNOWN` ngoài ý muốn; cân nhắc `NOT EXISTS`. |
| Đọc nhiều bảng nhưng thiếu điều kiện nối | `CROSS JOIN` vô ý | Tạo nhiều tổ hợp không phản ánh quan hệ thật. |
| Đặt điều kiện phía phải `LEFT JOIN` trong `WHERE` | `WHERE e.status='active'` | Có thể loại những hàng không khớp; xét đặt điều kiện ở `ON`. |
| Tin thứ tự mặc định | `LIMIT 3` không có `ORDER BY` | “Ba hàng đầu” không ổn định; đặt thứ tự rõ ràng. |
| Nối giá trị người dùng vào SQL | Chuỗi SQL dựng từ input | Nguy cơ SQL injection; dùng tham số của driver. |
| Tin `WHERE student_id=$1` tự đủ bảo mật | ID do client tự gửi | Phải kiểm tra quyền truy cập; lọc ID không thay phân quyền. |

## 24. Quy trình viết truy vấn từ yêu cầu nghiệp vụ

Giả sử yêu cầu:

> “Cho tôi mã và tên của những học viên **đang hoạt động**, **ở Hà Nội** và **từ 21 tuổi trở lên**, theo mã tăng dần.”

Làm theo các bước:

1. **Xác định đơn vị cần liệt kê:** một **học viên**, không phải một lượt đăng ký hay một thành phố.
2. **Chọn nguồn:** bảng `students`.
3. **Chọn cột:** `student_id`, `full_name`.
4. **Dịch điều kiện:** `is_active = TRUE`, `city = 'Hà Nội'`, `age >= 21`.
5. **Kết hợp điều kiện:** vì cả ba phải đúng, dùng `AND`.
6. **Xác định thứ tự:** `ORDER BY student_id ASC`.
7. **Kiểm tra `NULL`, dữ liệu trùng và quyền truy cập:** `city = NULL` không thỏa; `student_id` phân biệt từng người.
8. **Dùng tham số khi giá trị do người dùng cung cấp:** tránh ghép chuỗi SQL trong ứng dụng.

Câu SQL:

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
  AND city = 'Hà Nội'
  AND age >= 21
ORDER BY student_id ASC;
```

Kết quả:

| student_id | full_name |
| ---: | --- |
| 5 | Hà |

**Kiểm thử theo từng điều kiện:**

- Hoạt động: An, Bình, Dung, Hà, Mai.
- Ở Hà Nội: An, Chi, Hà.
- Tuổi từ 21: Bình, Dung, Hà, Mai.
- Giao của cả ba tập: chỉ **Hà (5)**.

Cách đối chiếu tập kết quả giúp phát hiện lỗi điều kiện khi câu truy vấn dài hoặc nhiều nhánh `AND`/`OR`.

### Bảng kiểm ngắn trước khi dùng SQL

- [ ] `FROM` đọc đúng nguồn dữ liệu và đúng phạm vi được phép.
- [ ] `SELECT` lấy đúng cột/biểu thức; không dùng `*` nếu không cần.
- [ ] `WHERE` phản ánh đúng ý nghĩa **và/hay/không** của yêu cầu.
- [ ] Đã dùng **ngoặc** cho các tổ hợp `AND`/`OR` phức tạp.
- [ ] Đã phân biệt `NULL`, chuỗi rỗng và số 0.
- [ ] Đã chọn `DISTINCT` có chủ đích, dựa trên grain kết quả.
- [ ] Đã xác định điều kiện khoảng với đầu mút đúng, nhất là timestamp.
- [ ] Nếu có `JOIN`, đã kiểm tra khóa nối, bội số và vị trí `ON`/`WHERE`.
- [ ] Nếu cần thứ tự hoặc phân trang, đã dùng `ORDER BY` với khóa ổn định.
- [ ] Giá trị người dùng nhập được **binding bằng tham số**, không nối chuỗi.
- [ ] Đã cân nhắc chỉ mục/kế hoạch thực thi khi làm việc với bảng lớn.

## 25. Bài tập và lời giải

Dùng bảng `students` bảy hàng ở mục 2. Những bài cuối dùng thêm `courses` và `enrollments` ở mục 16. Các kết quả liệt kê theo ID tăng dần để tiện kiểm tra, không hàm ý truy vấn thiếu `ORDER BY` sẽ tự sắp theo thứ tự đó.

### Bài 1 — Chọn cột

Hãy viết truy vấn lấy **mã, họ tên và tuổi** của mọi học viên.

**Lời giải:**

```sql
SELECT student_id, full_name, age
FROM students;
```

Có **7 hàng**, mỗi hàng có ba cột.

### Bài 2 — Lọc một điều kiện số

Lấy những học viên **trên 22 tuổi**.

**Lời giải:**

```sql
SELECT student_id, full_name, age
FROM students
WHERE age > 22;
```

Kết quả: **Dung (4), 25 tuổi**.

### Bài 3 — Kết hợp `AND`

Lấy học viên **đang hoạt động và ít nhất 21 tuổi**.

**Lời giải:**

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
  AND age >= 21;
```

Kết quả: **Bình (2), Dung (4), Hà (5), Mai (7)**.

### Bài 4 — Kết hợp `OR`

Lấy học viên ở **Hà Nội hoặc Huế**.

**Lời giải:**

```sql
SELECT student_id, full_name, city
FROM students
WHERE city IN ('Hà Nội', 'Huế');
```

Kết quả: **An, Chi, Dung, Hà, Lan**.

### Bài 5 — Phân tích ưu tiên điều kiện

Hai yêu cầu này có giống nhau không?

```text
A: đang hoạt động VÀ (ở Hà Nội HOẶC Huế)
B: (đang hoạt động VÀ ở Hà Nội) HOẶC Huế
```

**Lời giải:** Không.

- A trả **An, Dung, Hà**.
- B trả **An, Dung, Hà, Lan** vì Lan ở Huế dù không hoạt động.

Viết ngoặc đúng ý nghĩa trong `WHERE`.

### Bài 6 — `NULL`

Tìm học viên **chưa cung cấp thành phố**.

**Lời giải:**

```sql
SELECT student_id, full_name
FROM students
WHERE city IS NULL;
```

Kết quả: **Mai (7)**.

### Bài 7 — Khác một thành phố

`WHERE city <> 'Hà Nội'` có trả Mai không?

**Lời giải:** **Không.** Mai có `city = NULL`, phép so sánh cho `UNKNOWN`. Truy vấn chỉ trả **Bình, Dung, Lan**. Nếu muốn tính cả dữ liệu thiếu:

```sql
WHERE city <> 'Hà Nội' OR city IS NULL
```

sẽ thêm **Mai** vào kết quả.

### Bài 8 — Khoảng tuổi

`WHERE age BETWEEN 20 AND 22` có bao nhiêu hàng?

**Lời giải:** **6 hàng**, gồm An, Bình, Chi, Hà, Lan, Mai. `BETWEEN` bao gồm hai đầu mút.

### Bài 9 — Tên bắt đầu bằng chữ

Viết SQL tìm tên bắt đầu bằng `A`.

**Lời giải:**

```sql
SELECT student_id, full_name
FROM students
WHERE full_name LIKE 'A%';
```

Trong dữ liệu mẫu và PostgreSQL theo cách so khớp thường gặp: **An (1)**.

### Bài 10 — `DISTINCT`

`SELECT DISTINCT city FROM students` trả bao nhiêu hàng? `SELECT DISTINCT city FROM students WHERE city IS NOT NULL` thì sao?

**Lời giải:** Lần lượt **4** (Hà Nội, Đà Nẵng, Huế, `NULL`) và **3** (ba thành phố đã biết).

### Bài 11 — Bí danh cột

Vì sao truy vấn sau không hợp lệ trong PostgreSQL?

```sql
SELECT full_name, age + 1 AS age_next
FROM students
WHERE age_next > 22;
```

**Lời giải:** `age_next` là bí danh trong `SELECT`, không phải thuộc tính sẵn có cho `WHERE` của cùng mức truy vấn. Viết lại:

```sql
SELECT full_name, age + 1 AS age_next
FROM students
WHERE age + 1 > 22;
```

Kết quả: **Bình, Dung, Hà** vì tuổi hiện tại của họ lần lượt là 22, 25 và 22.

### Bài 12 — Thứ tự và giới hạn

Lấy **hai học viên đang hoạt động có ID nhỏ nhất**.

**Lời giải:**

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
ORDER BY student_id
LIMIT 2;
```

Kết quả: **An (1)** và **Bình (2)**. Cần `ORDER BY` để “nhỏ nhất” có nghĩa rõ ràng.

### Bài 13 — Ngày giờ

Tìm các học viên tạo tài khoản trong **ngày 15/01/2026 theo giờ Việt Nam**, với dữ liệu mẫu là timestamp có offset.

**Lời giải:**

```sql
SELECT student_id, full_name
FROM students
WHERE registered_at >=
      TIMESTAMPTZ '2026-01-15 00:00:00+07:00'
  AND registered_at <
      TIMESTAMPTZ '2026-01-16 00:00:00+07:00';
```

Kết quả: **Mai (7)**. Khoảng nửa mở bao gồm đầu ngày và không bao gồm đầu ngày kế tiếp.

### Bài 14 — `JOIN` và `WHERE`

Tìm học viên có **đăng ký SQL101 đang hiệu lực**.

**Lời giải:**

```sql
SELECT s.student_id, s.full_name
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
WHERE e.course_code = 'SQL101'
  AND e.status = 'active'
ORDER BY s.student_id;
```

Kết quả: **An (1), Bình (2), Dung (4)**.

### Bài 15 — `NOT EXISTS`

Tìm học viên **không có bất kỳ đăng ký đang hiệu lực nào**.

**Lời giải:**

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
      AND e.status = 'active'
)
ORDER BY s.student_id;
```

Kết quả: **Chi (3), Lan (6), Mai (7)**. Lan có một đăng ký `cancelled` nhưng không có đăng ký `active`.

### Bài 16 — `COUNT(*)` và `COUNT(city)`

Ba truy vấn sau trả gì?

```sql
SELECT COUNT(*) FROM students;
SELECT COUNT(city) FROM students;
SELECT COUNT(DISTINCT city) FROM students;
```

**Lời giải:** **7**, **6**, **3**. `COUNT(*)` đếm mọi hàng; `COUNT(city)` bỏ qua `NULL`; `COUNT(DISTINCT city)` đếm thành phố khác nhau và không `NULL`.

### Bài 17 — SQL injection

Ứng dụng nhận một thành phố từ ô nhập liệu. Có nên tạo SQL bằng cách nối trực tiếp giá trị đó vào `WHERE city = '...'`?

**Lời giải:** **Không.** Dùng tham số của driver:

```sql
SELECT student_id, full_name
FROM students
WHERE city = $1;
```

Bổ sung kiểm tra quyền truy cập theo tài khoản người dùng khi cần; tham số không thay thế phân quyền.

### Bài 18 — Sửa một truy vấn sai ý nghĩa

Yêu cầu “liệt kê mỗi học viên một lần nếu có ít nhất một đăng ký đang hiệu lực”. Một truy vấn `JOIN` có thể trả cùng học viên nhiều lần nếu học viên có nhiều đăng ký. Hãy viết cách không nhân hàng.

**Lời giải:**

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
      AND e.status = 'active'
);
```

Truy vấn trả **An, Bình, Dung, Hà**. `EXISTS` diễn đạt điều kiện tồn tại, còn truy vấn ngoài giữ mỗi hàng nguồn `students` một lần.

---

**Ghi nhớ:** **`FROM` chọn nguồn**, **`WHERE` lọc hàng**, **`SELECT` chọn cột và biểu thức kết quả**. Hãy phân biệt `SELECT *` với chọn tất cả hàng, `DISTINCT` với định danh thực thể, và `NULL` với một giá trị đã biết. Dùng `AND`/`OR` có ngoặc, lọc khoảng thời gian bằng hai ranh giới rõ ràng, giữ đúng ý nghĩa `ON`/`WHERE` khi nối bảng, truyền tham số thay vì ghép đầu vào vào SQL và chỉ đọc dữ liệu mà người dùng có quyền cùng nhu cầu sử dụng. Ba mệnh đề cơ bản này là nền tảng cho những truy vấn SQL phức tạp hơn.
