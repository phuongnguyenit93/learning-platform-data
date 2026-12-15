# Dư thừa dữ liệu và bất thường khi thêm, sửa hoặc xóa

Một trung tâm đào tạo lưu đăng ký của học viên trong **một bảng duy nhất**. Mỗi hàng gồm mã học viên, tên học viên, mã khóa học, tên khóa học và học phí. Khi một khóa học có nhiều học viên, tên khóa học và học phí được chép đi chép lại trên nhiều hàng.

Ban đầu thiết kế này có vẻ thuận tiện: chỉ cần mở một bảng là thấy đầy đủ thông tin. Nhưng khi trung tâm **đổi tên khóa học**, **mở một khóa học chưa có học viên** hoặc **xóa đăng ký cuối cùng**, những điều bất thường bắt đầu xuất hiện.

Đây là ba loại lỗi thiết kế cổ điển: **bất thường khi sửa (update anomaly)**, **bất thường khi thêm (insertion anomaly)** và **bất thường khi xóa (deletion anomaly)**. Chúng thường xuất phát từ việc lưu **nhiều sự thật độc lập** trong cùng một quan hệ, khiến một sự thật phải phụ thuộc vào việc có hay không có dữ liệu của sự thật khác.

Bài học thuộc chương **Chuẩn hóa dữ liệu** của **DATABASE_FUNDAMENTALS**. Chủ đề này liên kết trực tiếp với mô hình quan hệ, khóa chính/khóa ngoại, phụ thuộc hàm, SQL, ràng buộc toàn vẹn và giao dịch. Mục tiêu không phải “cấm mọi dữ liệu lặp”, mà là **đặt mỗi sự thật vào đúng nơi quản lý để giảm rủi ro sai lệch**.

Sau bài học, bạn có thể:

- Nhận diện **dư thừa dữ liệu có hại** khác với việc một giá trị khóa ngoại lặp lại hợp lệ.
- Giải thích ba loại bất thường với dữ liệu và thao tác SQL cụ thể.
- Suy luận các **phụ thuộc hàm** dẫn đến dư thừa, phân biệt phụ thuộc vào khóa toàn phần, một phần hoặc qua trung gian.
- Tách bảng theo các bước chuẩn hóa cơ bản để lưu riêng học viên, khóa học và lượt đăng ký.
- Chỉ ra những trường hợp lưu bản sao hoặc dữ liệu tính sẵn vẫn có chủ đích và các điều kiện để quản lý an toàn.
- Lập bảng kiểm khi xem lại thiết kế và đề xuất kiểm thử cho các thao tác thêm, sửa, xóa.

## 1. Dư thừa dữ liệu là gì?

**Dư thừa dữ liệu (data redundancy)** là tình trạng cùng một sự thật hoặc thông tin có thể suy ra từ sự thật khác được lưu lặp ở nhiều vị trí. Điều quan trọng là nhận diện **sự thật nào** đang bị lưu nhiều lần.

Trong hệ thống đào tạo:

- “Học viên `S01` tên là An” có thể là một sự thật thuộc **học viên**.
- “Khóa `SQL101` tên là SQL cơ bản” có thể là một sự thật thuộc **khóa học**.
- “Học viên `S01` đăng ký khóa `SQL101` ngày 10/01” là sự thật thuộc **mối liên hệ đăng ký**.

Nếu mỗi hàng đăng ký lưu cả `student_name` và `course_title`, hai sự thật đầu tiên bị sao chép vào từng lần đăng ký.

### Dữ liệu lặp hợp lệ không nhất thiết là dư thừa có hại

Xét bảng đơn hàng:

| order_id | customer_id |
| ---: | ---: |
| 101 | 7 |
| 102 | 7 |
| 103 | 9 |

`customer_id = 7` xuất hiện hai lần vì **một khách hàng có nhiều đơn hàng**. Đây là cách một bảng biểu diễn quan hệ một–nhiều bằng khóa ngoại, không phải lỗi chuẩn hóa.

Ngược lại, nếu hai hàng trên đều ghi `customer_name = 'An'` và `customer_email = 'an@example.org'` chỉ để hiển thị thông tin hiện hành, ứng dụng cần cập nhật nhiều bản ghi mỗi khi khách đổi email. Sự sao chép này có thể gây bất nhất.

| Dạng lặp | Ví dụ | Đánh giá |
| --- | --- | --- |
| Lặp khóa ngoại | Nhiều đơn có cùng `customer_id`. | Thường hợp lệ, biểu diễn quan hệ. |
| Lặp thuộc tính mô tả thuộc bảng cha | Mỗi đơn chép `customer_name` hiện tại. | Cần xem xét dư thừa và bất thường cập nhật. |
| Lặp giá trị do `JOIN` | Tên khách xuất hiện trên từng dòng đơn. | Có thể đúng vì đây là **kết quả truy vấn**, không phải bản sao lưu trữ. |
| Lưu giá trị **tại thời điểm giao dịch** | `unit_price_at_purchase` trên dòng hóa đơn. | Có thể cần thiết để bảo toàn lịch sử, không đồng nhất với giá hiện tại. |
| Lưu bản tổng hợp có kiểm soát | `daily_sales_total` được tính từ các giao dịch. | Có thể là tối ưu có chủ đích, nhưng cần quy trình đồng bộ/đối soát. |

**Không đánh giá thiết kế chỉ bằng số lần một chuỗi xuất hiện.** Hãy hỏi: “Những giá trị lặp có đại diện cho cùng **một sự thật** cần được giữ thống nhất không?”

## 2. Bảng minh họa chưa chuẩn hóa: học viên và khóa học trộn chung

Giả sử quy tắc nghiệp vụ là:

1. Mỗi học viên có một `student_id` riêng và một tên hiển thị hiện tại.
2. Mỗi khóa học có một `course_id` riêng, tên hiện tại và **mức học phí niêm yết hiện tại**.
3. Một học viên được đăng ký nhiều khóa học; một khóa học có nhiều học viên.
4. Trong ví dụ đơn giản, mỗi cặp `(student_id, course_id)` có tối đa **một lượt đăng ký**.
5. Trường `tuition` ở bảng minh họa mang nghĩa **học phí niêm yết hiện tại của khóa học**, không phải học phí giao dịch đã chốt cho từng học viên.

Thiết kế ban đầu gộp cả ba loại sự thật vào bảng `enrollment_flat`:

| student_id | student_name | course_id | course_title | tuition | enrolled_on |
| --- | --- | --- | --- | ---: | --- |
| S01 | An | SQL101 | SQL cơ bản | 1.200.000 | 2026-01-10 |
| S01 | An | DB201 | Quản trị dữ liệu | 1.500.000 | 2026-01-12 |
| S02 | Bình | SQL101 | SQL cơ bản | 1.200.000 | 2026-01-11 |

**Khóa chính dự kiến:** `(student_id, course_id)`. Mỗi hàng biểu diễn **một lượt đăng ký**.

Trong ba hàng:

- Tên **An** lặp vì học viên S01 đăng ký hai khóa.
- Tên khóa **SQL cơ bản** và học phí **1.200.000** lặp vì khóa SQL101 có hai học viên.
- `enrolled_on` thuộc **lượt đăng ký** và có thể khác nhau với từng cặp; đây là thông tin phù hợp với grain của bảng.

Ví dụ SQL PostgreSQL để tạo tình huống:

```sql
CREATE TABLE enrollment_flat (
    student_id VARCHAR(12) NOT NULL,
    student_name VARCHAR(120) NOT NULL,
    course_id VARCHAR(12) NOT NULL,
    course_title VARCHAR(200) NOT NULL,
    tuition NUMERIC(12, 2) NOT NULL CHECK (tuition >= 0),
    enrolled_on DATE NOT NULL,
    PRIMARY KEY (student_id, course_id)
);

INSERT INTO enrollment_flat
    (student_id, student_name, course_id, course_title, tuition, enrolled_on)
VALUES
    ('S01', 'An',   'SQL101', 'SQL cơ bản',        1200000, DATE '2026-01-10'),
    ('S01', 'An',   'DB201',  'Quản trị dữ liệu',  1500000, DATE '2026-01-12'),
    ('S02', 'Bình', 'SQL101', 'SQL cơ bản',        1200000, DATE '2026-01-11');
```

Lưu ý: `PRIMARY KEY(student_id, course_id)` **chỉ bảo đảm cặp mã đăng ký không trùng**, chứ không bảo đảm mọi hàng có `course_id = 'SQL101'` cùng ghi một `course_title` hoặc `tuition`.

## 3. Bất thường khi sửa (update anomaly)

**Bất thường khi sửa** xảy ra khi muốn thay đổi **một sự thật** nhưng phải sửa **nhiều bản ghi lặp**, làm phát sinh nguy cơ các bản ghi mô tả cùng sự thật lại có giá trị khác nhau.

Ví dụ người quản lý đổi tên khóa SQL101 từ **SQL cơ bản** thành **Nhập môn SQL**.

Nếu thao tác thủ công chỉ sửa một hàng:

```sql
UPDATE enrollment_flat
SET course_title = 'Nhập môn SQL'
WHERE student_id = 'S01'
  AND course_id = 'SQL101';
```

Kết quả:

| student_id | course_id | course_title |
| --- | --- | --- |
| S01 | SQL101 | Nhập môn SQL |
| S02 | SQL101 | SQL cơ bản |

**Cùng một khóa SQL101 đang có hai tên hiện hành khác nhau.** Việc cập nhật hoàn tất về mặt SQL nhưng vi phạm quy tắc nghiệp vụ rằng mỗi khóa có một tên hiện hành.

Cách sửa thủ công tốt hơn trong **bảng gộp** là:

```sql
UPDATE enrollment_flat
SET course_title = 'Nhập môn SQL'
WHERE course_id = 'SQL101';
```

Tuy nhiên, thiết kế vẫn có vấn đề: mỗi lần đổi một thuộc tính của khóa học, ứng dụng phải sửa **tất cả dòng đăng ký liên quan**. Khi có nhiều người đăng ký, số dòng cần ghi tăng. Nếu một dịch vụ khác viết dữ liệu không theo cùng quy trình, bất nhất có thể quay lại.

### Vì sao giao dịch chưa giải quyết tận gốc?

Một giao dịch SQL có thể đảm bảo **tất cả các dòng được cập nhật cùng nhau hoặc hoàn tác**, giúp tránh cập nhật dở dang. Nhưng giao dịch **không tự buộc mọi chương trình đều nhớ chạy câu `UPDATE` đúng phạm vi**.

Cấu trúc lưu trữ vẫn cho phép nhiều bản sao `course_title` khác nhau. Chuẩn hóa nhằm giảm việc phải cập nhật một sự thật ở nhiều nơi ngay từ đầu.

### Phát hiện dữ liệu bất nhất đã xuất hiện

Một truy vấn rà soát mang tính minh họa:

```sql
SELECT course_id,
       COUNT(DISTINCT course_title) AS different_titles
FROM enrollment_flat
GROUP BY course_id
HAVING COUNT(DISTINCT course_title) > 1;
```

Nó tìm khóa học có **nhiều tên khác nhau và không `NULL`** trong các bản ghi. Đây là cách **phát hiện**, không phải ràng buộc tự ngăn lỗi. Nếu các trường nullable, cần xét riêng `NULL` vì `COUNT(DISTINCT ...)` bỏ qua giá trị thiếu.

## 4. Bất thường khi thêm (insertion anomaly)

**Bất thường khi thêm** xảy ra khi muốn lưu **một sự thật hợp lệ** nhưng bị buộc phải có thêm một sự thật khác chưa tồn tại, hoặc phải chèn dữ liệu giả chỉ để thỏa cấu trúc.

Ví dụ trung tâm quyết định mở khóa mới:

```text
course_id    = 'AI301'
course_title = 'Nhập môn AI'
tuition      = 1800000
```

Khóa AI301 **chưa có học viên đăng ký**. Nhưng bảng `enrollment_flat` yêu cầu `student_id` và `course_id` trong khóa chính ghép. Không thể chèn một hàng chỉ gồm thông tin khóa học:

```sql
-- Minh họa lệnh KHÔNG hợp lệ với bảng hiện tại.
INSERT INTO enrollment_flat
    (student_id, student_name, course_id, course_title, tuition, enrolled_on)
VALUES
    (NULL, NULL, 'AI301', 'Nhập môn AI', 1800000, NULL);
```

Lệnh bị từ chối vì các cột khóa chính và các cột `NOT NULL` không cho phép giá trị thiếu.

Không nên “giải quyết” bằng cách tạo học viên giả `'TEMP'` hoặc đăng ký giả. Dữ liệu không có thật sẽ khiến báo cáo và các quy trình khác hiểu sai. Vấn đề thực chất là **thông tin khóa học đang bị buộc sống chung với thông tin đăng ký**.

Một dạng khác: muốn thêm học viên S03 trước khi họ chọn khóa, ta cũng không có hàng đăng ký để lưu độc lập họ tên và ID.

**Kết luận:** Thiết kế sai làm cho **vòng đời của khóa học và học viên** bị phụ thuộc vào **vòng đời của lượt đăng ký**, dù đó là các thực thể độc lập.

## 5. Bất thường khi xóa (deletion anomaly)

**Bất thường khi xóa** xảy ra khi xóa dữ liệu về **một sự thật** lại vô tình làm mất dữ liệu về **một sự thật độc lập** vẫn cần tồn tại.

Trong bảng mẫu, chỉ học viên S01 đăng ký khóa `DB201`. Khi học viên hủy và trung tâm quyết định xóa dòng đăng ký:

```sql
DELETE FROM enrollment_flat
WHERE student_id = 'S01'
  AND course_id = 'DB201';
```

Lúc này **không còn hàng nào** chứa:

```text
course_id    = 'DB201'
course_title = 'Quản trị dữ liệu'
tuition      = 1500000
```

Từ một thao tác “xóa lượt đăng ký”, ứng dụng đã làm mất cả thông tin “trung tâm có khóa học DB201”. Nếu chương trình vẫn tồn tại và có thể mở lớp mới, đây là **mất mát dữ liệu không mong muốn**.

Tương tự, nếu học viên S02 chỉ có một đăng ký và dòng này bị xóa, tên và mã của S02 cũng biến mất khỏi bảng `enrollment_flat`, dù học viên vẫn là người dùng hợp lệ.

### Xóa mềm có chữa được không?

Thêm cột `is_deleted` hoặc `cancelled_at` cho dòng đăng ký có thể giúp **giữ lịch sử**, nhưng **không tự tách thông tin khóa học/học viên** ra khỏi bản ghi đăng ký. Nếu các thao tác đọc chỉ chọn đăng ký đang hoạt động, thông tin khóa không có đăng ký hợp lệ vẫn khó quản lý. Lỗi phụ thuộc vòng đời vẫn tồn tại.

**Giải pháp cấu trúc** là lưu thực thể khóa học và học viên **độc lập**, rồi cho đăng ký tham chiếu tới chúng.

## 6. Tóm tắt ba bất thường trên cùng một thiết kế

| Thao tác nghiệp vụ | Điều muốn làm | Vì sao bảng gộp gây bất thường | Hậu quả |
| --- | --- | --- | --- |
| **Sửa** | Đổi tên SQL101. | Tên khóa bị chép vào mọi lượt đăng ký. | Sửa thiếu hàng → một khóa có nhiều tên. |
| **Thêm** | Tạo khóa AI301 chưa có học viên. | Hàng yêu cầu cả `student_id` và `course_id`. | Không thêm được hoặc phải tạo bản ghi giả. |
| **Xóa** | Xóa lượt đăng ký cuối của DB201. | Thông tin DB201 chỉ tồn tại trong hàng đăng ký. | Mất thông tin khóa học dù khóa vẫn còn. |

Điểm chung không phải do SQL thiếu một toán tử đặc biệt. **Nhiều loại sự thật có vòng đời riêng bị đặt chung vào một hàng mà khóa của hàng đại diện cho lượt đăng ký.**

Một mẹo nhận diện: hãy thử hỏi “nếu **không còn bản ghi quan hệ** thì thực thể cha có cần tiếp tục tồn tại không?”. Nếu câu trả lời là “có” nhưng thiết kế không thể biểu diễn, bạn có khả năng đã gộp thực thể quá mức.

## 7. Tìm nguyên nhân bằng phụ thuộc hàm

**Phụ thuộc hàm (functional dependency, FD)** là quan hệ giữa các tập thuộc tính: `X → Y` nghĩa là trong **mọi trạng thái dữ liệu hợp lệ**, hai hàng có cùng giá trị `X` thì phải có cùng giá trị `Y`. Đây là **quy tắc của nghiệp vụ**, không phải kết luận chỉ dựa vào vài hàng mẫu.

Trong thiết kế gộp, giả sử quy tắc đã được xác nhận:

```text
student_id → student_name
course_id  → course_title, tuition
(student_id, course_id) → enrolled_on
```

Diễn giải:

- Mã học viên xác định tên **hiện hành** của học viên.
- Mã khóa học xác định tên và học phí **niêm yết hiện hành** của khóa.
- Cặp mã học viên–khóa xác định ngày đăng ký, vì ví dụ chỉ cho một đăng ký mỗi cặp.

Với khóa chính `(student_id, course_id)`, các cột `student_name`, `course_title` và `tuition` **không phụ thuộc đầy đủ vào toàn bộ khóa**:

- `student_name` chỉ phụ thuộc vào `student_id`.
- `course_title` và `tuition` chỉ phụ thuộc vào `course_id`.

Đây là **phụ thuộc bộ phận (partial dependency)** liên quan đến vi phạm dạng chuẩn 2NF trong thiết kế minh họa. Việc đặt tên học viên và khóa học vào bảng đăng ký khiến các thuộc tính bị sao chép theo số bản ghi đăng ký.

### FD không phải suy luận từ trùng dữ liệu ngẫu nhiên

Nếu hai hàng tình cờ có cùng tên `'An'`, không thể kết luận `student_name → student_id`. Nhiều học viên có thể trùng tên.

Nếu hôm nay mỗi khóa học có một mức học phí, nhưng năm sau cùng khóa có thể có giá khác nhau theo **đợt mở lớp**, thì quy tắc `course_id → tuition` không còn phản ánh đúng nghiệp vụ. Khi ấy có thể cần:

```text
offering_id → course_id, tuition_for_offering
```

hoặc một mô hình giá theo thời gian. **Phụ thuộc hàm phải được xác nhận trước khi quyết định tách bảng**.

## 8. Chuẩn hóa: tách các sự thật theo nơi định danh chúng

**Chuẩn hóa (normalization)** là quá trình tổ chức dữ liệu dựa trên các phụ thuộc và khóa nhằm giảm những dư thừa gây bất thường. Trong ví dụ:

- Thông tin **học viên** thuộc bảng `students`, được xác định bởi `student_id`.
- Thông tin **khóa học** thuộc bảng `courses`, được xác định bởi `course_id`.
- Thông tin **đăng ký** thuộc bảng `enrollments`, được xác định bởi cặp `(student_id, course_id)`.

Sơ đồ:

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : "đăng ký"
    COURSES ||--o{ ENROLLMENTS : "có đăng ký"

    STUDENTS {
        varchar student_id PK
        varchar student_name
    }
    COURSES {
        varchar course_id PK
        varchar course_title
        decimal tuition
    }
    ENROLLMENTS {
        varchar student_id PK,FK
        varchar course_id PK,FK
        date enrolled_on
    }
```

Một cách diễn đạt ngắn:

```text
Trước:
  enrollment_flat(
    student_id, student_name, course_id,
    course_title, tuition, enrolled_on
  )

Sau:
  students(student_id, student_name)
  courses(course_id, course_title, tuition)
  enrollments(student_id, course_id, enrolled_on)
```

Khóa ngoại ở `enrollments` **được phép lặp**: một học viên có thể có nhiều lượt đăng ký và một khóa học có nhiều học viên. Điều chúng ta loại bỏ là **sao chép tên và học phí hiện hành theo từng bản ghi đăng ký**.

## 9. Triển khai lược đồ chuẩn hóa bằng PostgreSQL

Dưới đây là một phiên bản có thể chạy trong **database thử nghiệm trống**. Các bảng mới được tạo độc lập với `enrollment_flat` để so sánh cách tổ chức dữ liệu:

```sql
CREATE TABLE students (
    student_id VARCHAR(12) PRIMARY KEY,
    student_name VARCHAR(120) NOT NULL
);

CREATE TABLE courses (
    course_id VARCHAR(12) PRIMARY KEY,
    course_title VARCHAR(200) NOT NULL,
    tuition NUMERIC(12, 2) NOT NULL CHECK (tuition >= 0)
);

CREATE TABLE enrollments (
    student_id VARCHAR(12) NOT NULL
        REFERENCES students(student_id),
    course_id VARCHAR(12) NOT NULL
        REFERENCES courses(course_id),
    enrolled_on DATE NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
```

Bây giờ ta có thể chèn ba loại dữ liệu độc lập:

```sql
INSERT INTO students (student_id, student_name)
VALUES ('S01', 'An'), ('S02', 'Bình');

INSERT INTO courses (course_id, course_title, tuition)
VALUES
    ('SQL101', 'SQL cơ bản',       1200000),
    ('DB201',  'Quản trị dữ liệu', 1500000),
    ('AI301',  'Nhập môn AI',      1800000);

INSERT INTO enrollments (student_id, course_id, enrolled_on)
VALUES
    ('S01', 'SQL101', DATE '2026-01-10'),
    ('S01', 'DB201',  DATE '2026-01-12'),
    ('S02', 'SQL101', DATE '2026-01-11');
```

Điểm quan trọng: **khóa AI301 được lưu thành công dù chưa có học viên**. Ta cũng có thể thêm học viên mới vào `students` mà chưa cần có hàng nào trong `enrollments`.

### Cập nhật một sự thật ở một nơi

```sql
UPDATE courses
SET course_title = 'Nhập môn SQL'
WHERE course_id = 'SQL101';
```

Chỉ hàng mô tả khóa SQL101 được sửa; tất cả lượt đăng ký liên quan khi truy vấn sẽ thấy **tên mới nhất** thông qua liên kết `course_id`.

### Xóa lượt đăng ký mà không xóa khóa học

```sql
DELETE FROM enrollments
WHERE student_id = 'S01'
  AND course_id = 'DB201';
```

Khóa `DB201` **vẫn còn trong `courses`**. Học viên `S01` cũng **vẫn còn trong `students`**. Điều này phản ánh đúng việc “hủy hoặc xóa lượt đăng ký” không mặc nhiên đồng nghĩa “xóa chương trình học” hay “xóa hồ sơ học viên”.

### Truy vấn xem lại thông tin đầy đủ

```sql
SELECT e.student_id,
       s.student_name,
       e.course_id,
       c.course_title,
       c.tuition,
       e.enrolled_on
FROM enrollments AS e
JOIN students AS s
  ON s.student_id = e.student_id
JOIN courses AS c
  ON c.course_id = e.course_id
ORDER BY e.student_id, e.course_id;
```

Kết quả truy vấn có thể **lặp lại** `student_name` hoặc `course_title` trên nhiều hàng, nhưng đây là **kết quả ghép để đọc**, không phải bản sao dữ liệu được lưu độc lập trong từng bản ghi đăng ký.

## 10. Vì sao khóa và ràng buộc giúp nhưng không thay thế chuẩn hóa?

Trong bảng `enrollment_flat` ban đầu, có thể đặt:

```sql
PRIMARY KEY (student_id, course_id)
```

Ràng buộc này bảo vệ **một lượt đăng ký cho mỗi cặp**. Nó không tự buộc:

```text
course_id = 'SQL101'  ⇒  course_title phải đồng nhất
```

nếu `course_title` được lưu lặp ở nhiều hàng. Một `UNIQUE(course_id)` đơn cột cũng không phải giải pháp: nó sẽ **cấm một khóa có nhiều học viên**, vi phạm ngay quan hệ nghiệp vụ N–N.

Sau khi tách bảng:

- `courses.course_id PRIMARY KEY` bảo vệ mỗi khóa có **một hàng thông tin khóa học**.
- `students.student_id PRIMARY KEY` bảo vệ mỗi học viên có **một hàng thông tin học viên**.
- `enrollments` có **hai FK** để đăng ký không trỏ tới khóa/học viên không tồn tại.
- `PRIMARY KEY(student_id, course_id)` giữ quy tắc không trùng cặp trong phiên bản đơn giản.

Các ràng buộc này cùng cấu trúc bảng mới **diễn đạt trực tiếp những phụ thuộc** mà nghiệp vụ đã xác nhận.

### Quy tắc khi xóa

Mặc định của FK và lựa chọn `ON DELETE` cần được thiết kế theo nghiệp vụ. Nếu một khóa học có đăng ký, việc xóa hàng trong `courses` có thể bị từ chối bởi FK; đây là cách bảo vệ tham chiếu.

Không nên đặt `ON DELETE CASCADE` ở mọi quan hệ chỉ để câu `DELETE` chạy được. Nếu một thao tác xóa khóa học làm mất toàn bộ lịch sử đăng ký mà không được yêu cầu, ta lại gây ra một kiểu **mất mát dữ liệu** khác.

## 11. Từ trực giác đến 1NF, 2NF và 3NF

Các **dạng chuẩn (normal forms)** là tiêu chí hình thức để đánh giá cấu trúc quan hệ dựa trên thuộc tính và các phụ thuộc. Bài học này tập trung vào **bất thường**, vì vậy phần dưới trình bày mức nhập môn để nhìn thấy đường đi từ nguyên nhân đến giải pháp.

### 11.1. Dạng chuẩn thứ nhất (1NF)

Theo cách học nhập môn, 1NF yêu cầu mỗi thuộc tính trong một hàng có **một giá trị thuộc miền xác định**, thay vì một danh sách lặp có cấu trúc nội bộ cần tách ra để xử lý như nhiều giá trị độc lập.

Ví dụ không nên nhồi:

```text
student_id | phone_numbers
S01        | "090...,091...,092..."
```

nếu mỗi số cần được tìm kiếm, xác thực và quản lý riêng. Có thể thiết kế:

```text
students(student_id, student_name, ...)
student_phones(student_id, phone_number, label, ...)
```

Một bảng có cột JSON hoặc mảng **không mặc nhiên luôn sai**; cần xét mô hình dữ liệu, miền giá trị và nhu cầu truy vấn. Về mục tiêu **lược đồ quan hệ chuẩn**, dữ liệu nhiều giá trị độc lập thường nên được mô hình hóa thành các hàng có khóa rõ ràng.

**Chú ý:** Bảng `enrollment_flat` ở mục 2 có thể đã thỏa 1NF theo cách diễn giải đơn giản này, vì mỗi ô đang mang một giá trị đơn lẻ. Điều đó **không ngăn** bất thường thêm, sửa, xóa.

### 11.2. Dạng chuẩn thứ hai (2NF)

Trong cách trình bày cơ bản, 2NF loại các trường hợp **thuộc tính không khóa phụ thuộc vào một phần thực sự của khóa ứng viên**, thay vì phụ thuộc đầy đủ vào khóa.

Trong ví dụ, khóa `(student_id, course_id)` gồm hai thuộc tính; nhưng:

```text
student_id → student_name
course_id  → course_title, tuition
```

Các thuộc tính mô tả học viên/khóa học phụ thuộc **một phần khóa**. Tách thành `students`, `courses` và `enrollments` loại được bất thường này.

Nếu một bảng chỉ có khóa ứng viên một cột, nó không có **phần thực sự không rỗng** của khóa đó theo nghĩa thông thường, nên không phát sinh đúng loại phụ thuộc bộ phận ấy. Nhưng bảng vẫn **có thể** vi phạm 3NF do phụ thuộc bắc cầu.

### 11.3. Dạng chuẩn thứ ba (3NF)

Một bảng có thể không có phụ thuộc bộ phận nhưng vẫn lưu trùng thông tin vì **thuộc tính không khóa phụ thuộc qua một thuộc tính khác**.

Ví dụ:

```text
students_extended(
  student_id,
  student_name,
  department_id,
  department_name
)
```

Giả sử:

```text
student_id    → student_name, department_id
department_id → department_name
```

Vậy tên khoa được xác định bởi `department_id`, trong khi sinh viên được xác định bởi `student_id`. Nếu có nhiều sinh viên cùng khoa, `department_name` bị lặp. Đổi tên khoa phải sửa nhiều hàng; xóa sinh viên cuối của một khoa có thể làm mất thông tin khoa.

Thiết kế tốt hơn:

```text
departments(department_id, department_name)
students(student_id, student_name, department_id)
```

**Cách hiểu gần đúng để bắt đầu:** các thuộc tính mô tả một thực thể nên phụ thuộc vào **khóa của thực thể ấy**, chứ không phải thuộc một thực thể độc lập khác bị chép vào bảng.

**Chính xác hơn:** 3NF được định nghĩa bằng phụ thuộc hàm và khóa ứng viên: đối với mỗi phụ thuộc hàm không tầm thường `X → A`, hoặc `X` là **siêu khóa** hoặc `A` là **thuộc tính khóa** (*prime attribute*, thuộc ít nhất một khóa ứng viên). Vì vậy khẩu quyết “không có phụ thuộc bắc cầu” chỉ là công cụ nhập môn, không thay cho định nghĩa hình thức trong các lược đồ phức tạp.

### 11.4. BCNF và những dạng chuẩn cao hơn

**BCNF** đặt điều kiện chặt hơn 3NF: với mỗi phụ thuộc hàm không tầm thường `X → Y`, `X` phải là **siêu khóa**. Các dạng chuẩn cao hơn còn xét phụ thuộc đa trị và các loại phụ thuộc khác.

Người mới không nhất thiết phải thuộc toàn bộ hệ thống dạng chuẩn ngay. Điều quan trọng ở bài này là **nhận diện các sự thật bị lưu lặp do phụ thuộc dữ liệu**, rồi kiểm tra cách phân rã có giữ đủ thông tin và quy tắc nghiệp vụ không.

## 12. Phân rã bảng không đơn giản là tách càng nhiều càng tốt

**Phân rã (decomposition)** là thay một quan hệ bằng nhiều quan hệ nhỏ hơn. Một phân rã hữu ích cần xét ít nhất hai mục tiêu:

1. **Ghép không mất mát (*lossless join*):** có thể tái tạo quan hệ ban đầu bằng phép ghép phù hợp mà không làm phát sinh hàng giả hoặc mất hàng, xét các ràng buộc đã xác nhận.
2. **Bảo toàn phụ thuộc (*dependency preservation*):** các ràng buộc quan trọng nên có cách thực thi hợp lý trên những bảng sau phân rã, không đòi hỏi những phép kiểm tra kết hợp quá phức tạp nếu có lựa chọn tốt hơn.

### Ví dụ ghép không mất mát theo khóa

Với:

```text
students(student_id PK, student_name)
courses(course_id PK, course_title, tuition)
enrollments(student_id FK, course_id FK, enrolled_on,
            PK(student_id, course_id))
```

kết hợp `enrollments` với `students` theo `student_id` và `courses` theo `course_id` có thể tái tạo thông tin đăng ký đã lưu trong bản gộp, nếu dữ liệu được phân chuyển đúng và các quy tắc khóa được bảo vệ.

Nhưng nếu tách thành các bảng không có định danh liên kết đúng, chẳng hạn chỉ lưu `student_name` và `course_title` trong hai danh sách riêng rồi cố ghép theo một thuộc tính không phải khóa, có thể tạo **các cặp giả** không có trong dữ liệu gốc.

**Không phải mọi phép tách cột đều là chuẩn hóa tốt.** Phải có khóa và mối liên hệ để tái dựng sự thật ban đầu.

### Đừng bỏ mất quy tắc riêng của lượt đăng ký

Nếu mỗi cặp học viên–khóa chỉ đăng ký một lần, `PRIMARY KEY(student_id, course_id)` diễn đạt đúng. Nếu học viên được hủy rồi đăng ký lại và phải giữ **mỗi lần như một sự kiện**, khóa ghép sẽ quá chặt. Khi đó nên có:

```text
enrollments(
  enrollment_id PK,
  student_id FK,
  course_id FK,
  status,
  enrolled_at
)
```

và một ràng buộc cho **tối đa một đăng ký đang hiệu lực** nếu nghiệp vụ yêu cầu. Điều đó không phải “kém chuẩn hóa”; nó phản ánh rằng **grain của bảng** đã thay đổi từ “một cặp học viên–khóa” thành “một lần đăng ký”.

## 13. Dư thừa dữ liệu và tính nhất quán dưới truy cập đồng thời

Chuẩn hóa làm giảm số nơi cần cập nhật một sự thật, nhưng **không tự giải quyết mọi xung đột đồng thời**.

Ví dụ hai yêu cầu cùng cố tạo một học viên với cùng mã:

```text
Giao dịch A: kiểm tra chưa có S03
Giao dịch B: kiểm tra chưa có S03
Giao dịch A: INSERT S03
Giao dịch B: INSERT S03
```

Nếu `students.student_id` là `PRIMARY KEY`, DBMS có cơ chế ngăn hai hàng cùng ID dù các yêu cầu gần như đồng thời. Kiểm tra bằng `SELECT` trước khi ghi **không thay** ràng buộc.

Tuy nhiên, nếu mô hình lưu một bộ đếm `active_enrollment_count` trong `courses` để tăng tốc báo cáo, nhiều giao dịch thêm/hủy đăng ký cần cập nhật bộ đếm **đúng và nhất quán**. Khi hai giao dịch cùng sửa số đếm, phải xét khóa, cập nhật nguyên tử, retry và xử lý lỗi.

Bài học thiết kế:

- **Chuẩn hóa:** giảm bản sao của cùng một sự thật.
- **Ràng buộc PK/UNIQUE/FK:** bảo vệ các điều kiện toàn vẹn có thể khai báo.
- **Giao dịch, mức cô lập và xử lý đồng thời:** bảo vệ các thao tác nhiều bước và những bất biến liên quan nhiều bản ghi.
- **Đối soát dữ liệu:** giúp phát hiện sai lệch nếu hệ thống cố ý lưu các bản sao/tổng hợp.

Chúng bổ sung cho nhau, không phải các công cụ thay thế hoàn toàn.

## 14. Lưu dữ liệu lặp có chủ đích: snapshot, cache và phi chuẩn hóa

**Phi chuẩn hóa (denormalization)** là việc chủ động thêm những bản sao hoặc cấu trúc dư để đáp ứng nhu cầu cụ thể, thường là hiệu năng truy vấn, lịch sử hoặc tích hợp. Phi chuẩn hóa không nhất thiết sai, nhưng phải **nói rõ vì sao bản sao tồn tại và nó được giữ đúng thế nào**.

### 14.1. Dữ liệu lịch sử tại thời điểm giao dịch

Ví dụ `products.current_price` là giá niêm yết hiện tại. `order_items.unit_price_at_purchase` là **giá tại lúc khách mua**.

Hai cột này có thể khác nhau mà **không bất nhất**: chúng đại diện cho **hai sự thật ở hai thời điểm**.

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    current_price NUMERIC(12, 2) NOT NULL
        CHECK (current_price >= 0)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    unit_price_at_purchase NUMERIC(12, 2) NOT NULL
        CHECK (unit_price_at_purchase >= 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
```

Ví dụ này chỉ tập trung vào giá chụp tại giao dịch, chưa tạo bảng `orders` hoặc FK đến đơn; để triển khai thật cần hoàn thiện phần tham chiếu và quy tắc vòng đời.

Nếu giá hiện tại thay đổi sau giao dịch, **không nên tự động sửa giá trên hóa đơn cũ**.

### 14.2. Bản tổng hợp hoặc cache để tăng tốc

Một trang thống kê có thể cần tổng doanh thu theo ngày. Thay vì quét mọi giao dịch cho mỗi lần mở trang, hệ thống có thể lưu `daily_sales` được xây dựng từ dữ liệu gốc.

Đổi lại cần quyết định:

- **Nguồn dữ liệu chuẩn (source of truth)** là những hàng nào?
- Bộ tổng hợp được tính **theo ngày UTC hay ngày kinh doanh địa phương**?
- Dữ liệu đến muộn, hoàn tiền hay hủy có được **tính lại** không?
- Nếu pipeline gửi một sự kiện hai lần thì có **khử trùng theo ID sự kiện** không?
- Độ trễ cập nhật **chấp nhận được** là bao nhiêu?
- Có quy trình **đối soát và tái tạo** bảng tổng hợp không?

Một cấu trúc dư giúp đọc nhanh vẫn có thể là lựa chọn tốt nếu được quản lý có kỷ luật. Khác biệt với dư thừa do thiết kế kém là **có lý do, có chủ sở hữu và có cơ chế giữ đúng**.

### 14.3. Sao chép tên khách để hiển thị không đồng nghĩa snapshot hợp lệ

Nếu bảng đơn hàng chép `customer_name` để luôn hiển thị **tên khách hiện tại**, đó là bản sao cần đồng bộ khi tên khách thay đổi.

Nếu bảng đơn hàng lưu `customer_name_on_invoice` để giữ **tên xuất hiện trên chứng từ tại ngày bán**, đó là một sự thật lịch sử khác. Hãy đặt tên cột và mô tả yêu cầu để phân biệt rõ hai mục đích.

## 15. Những dấu hiệu phát hiện bảng dễ gây bất thường

Hãy xem một bảng mới và đặt câu hỏi:

| Dấu hiệu | Câu hỏi kiểm tra |
| --- | --- |
| Cùng tên/giá/mô tả xuất hiện lặp rất nhiều | Đây là cùng một thuộc tính của thực thể khác hay là ảnh chụp theo sự kiện? |
| Khóa chính ghép nhưng nhiều thuộc tính chỉ phụ thuộc một thành phần | Có phụ thuộc bộ phận, cần xét 2NF không? |
| Một cột không khóa quyết định tên/thuộc tính của cột không khóa khác | Có phụ thuộc bắc cầu, cần xét 3NF không? |
| Không thể thêm khóa học/nhân viên nếu chưa có đơn/đăng ký | Có bất thường khi thêm không? |
| Đổi một thuộc tính phải sửa hàng nghìn bản ghi | Có một sự thật bị sao chép nhiều lần không? |
| Xóa bản ghi cuối của quan hệ làm mất thông tin thực thể cha | Có bất thường khi xóa không? |
| Báo cáo dùng `DISTINCT` để che dữ liệu trùng | Trùng do `JOIN` hợp lệ, dữ liệu nạp lặp hay lược đồ lưu dư? |
| Không có PK/FK hoặc FK không khớp phạm vi tổ chức | Có thể phát sinh hàng mồ côi hoặc liên kết sai tenant không? |
| Cột `total` được lưu cạnh các thành phần cấu thành | Ai cập nhật tổng, kiểm tra bất biến và xử lý giao dịch đồng thời? |
| Nhiều ứng dụng tự cập nhật cùng dữ liệu mô tả | Ai là nguồn chuẩn, có hợp đồng dữ liệu và cơ chế đồng bộ không? |

**Phân tích đúng trước khi tách bảng:** Một số dữ liệu lặp có nguyên nhân nằm ở **câu truy vấn nhân hàng** hoặc **pipeline nạp sự kiện lặp**, không phải ở chuẩn hóa. Ví dụ `JOIN` đơn hàng với dòng sản phẩm làm tổng tiền đơn hàng bị nhân khi `SUM(orders.total)`; cần sửa **grain của truy vấn**, không nhất thiết phải chia thêm bảng.

## 16. Kiểm thử thiết kế bằng ba thao tác nghiệp vụ

Sau khi tách bảng, hãy dùng ba thử nghiệm đơn giản:

### Thử nghiệm A — Thêm độc lập

**Yêu cầu:** thêm khóa mới `AI301` khi chưa có học viên.

```sql
INSERT INTO courses (course_id, course_title, tuition)
VALUES ('AI301', 'Nhập môn AI', 1800000);
```

Nếu chưa có khóa AI301, câu lệnh thành công ngay mà không cần tạo một đăng ký giả. **Bảng `courses` tồn tại độc lập** với `enrollments`.

### Thử nghiệm B — Sửa đúng một nguồn

**Yêu cầu:** đổi tên khóa SQL101 sang “Nhập môn SQL”.

```sql
UPDATE courses
SET course_title = 'Nhập môn SQL'
WHERE course_id = 'SQL101';
```

Tên chỉ được lưu ở một hàng của `courses`; khi `JOIN` để đọc đăng ký, các lượt đăng ký tương ứng nhận cùng tên hiện hành.

### Thử nghiệm C — Xóa đúng đối tượng

**Yêu cầu:** xóa lượt đăng ký của S01 ở DB201.

```sql
DELETE FROM enrollments
WHERE student_id = 'S01'
  AND course_id = 'DB201';
```

Sau đó:

```sql
SELECT course_id, course_title
FROM courses
WHERE course_id = 'DB201';
```

Khóa DB201 vẫn tồn tại, vì xóa liên kết không xóa thực thể khóa học. Nếu ứng dụng cần lưu lịch sử hủy, thao tác **`UPDATE status` thay vì `DELETE`** có thể phù hợp hơn; điều đó phụ thuộc mô hình vòng đời đã chọn.

### Kiểm tra tính nhất quán khi ghi

Trong lược đồ chuẩn hóa:

```sql
-- Bị từ chối nếu S99 chưa tồn tại trong students.
INSERT INTO enrollments (student_id, course_id, enrolled_on)
VALUES ('S99', 'SQL101', DATE '2026-01-15');
```

Khóa ngoại bảo vệ tham chiếu. Hãy thực hiện từng thử nghiệm trên **database thử nghiệm** và có thể hoàn tác/khởi tạo lại dữ liệu để tránh các lệnh chèn trùng khi chạy nhiều lần.

## 17. Cách giải thích bài toán cho đồng đội và người làm nghiệp vụ

Khi đề xuất chuẩn hóa, thay vì chỉ nói “bảng này chưa đạt 3NF”, hãy diễn đạt tác động:

> “Hiện tại, mỗi lần thêm người học, ta lại chép tên khóa học và học phí. Nếu giá niêm yết đổi, phải cập nhật mọi bản ghi đăng ký. Nếu một khóa chưa có người học, ta không lưu được khóa đó. Nếu xóa lượt đăng ký cuối, thông tin khóa có thể biến mất. Tôi đề xuất lưu thông tin khóa học một lần trong `courses`, thông tin học viên một lần trong `students` và chỉ lưu mối liên kết trong `enrollments`.”

Cách giải thích này giúp người nghiệp vụ kiểm tra **quy tắc độc lập của các đối tượng**, còn người kỹ thuật có thể kiểm tra PK, FK và SQL.

Một bước quan trọng là hỏi lại: **Học phí ở từng đăng ký có cần giữ nguyên theo thời điểm học viên đăng ký không?** Nếu có, mô hình chuẩn hóa cần bổ sung thông tin **học phí đã chốt** trên lượt đăng ký hoặc đối tượng thanh toán tương ứng. Đừng tự động gộp “học phí niêm yết hiện tại” với “học phí giao dịch lịch sử”.

## 18. Quy trình xem xét một bảng có dấu hiệu dư thừa

1. **Ghi rõ grain:** mỗi hàng đại diện cho thực thể, sự kiện hay mối liên kết gì?
2. **Liệt kê khóa ứng viên:** các cột nào thực sự định danh hàng theo nghiệp vụ?
3. **Xác nhận phụ thuộc hàm:** cột nào quyết định giá trị cột nào trong mọi trạng thái hợp lệ?
4. **Thử thêm độc lập:** có lưu được một thực thể chưa có liên kết không?
5. **Thử sửa:** thay một sự thật có cần sửa nhiều hàng không, có thể bỏ sót không?
6. **Thử xóa:** xóa sự kiện/liên kết cuối có làm mất dữ liệu về thực thể khác không?
7. **Đề xuất phân rã:** đưa thuộc tính về bảng được định danh bởi đúng khóa và nối bằng FK.
8. **Kiểm tra ghép không mất mát:** có tái tạo được các sự thật ban đầu mà không sinh hàng giả không?
9. **Kiểm tra phụ thuộc và ràng buộc:** PK, FK, `UNIQUE`, `NOT NULL`, `CHECK` và những quy tắc liên hàng đã được bảo vệ chưa?
10. **Xem yêu cầu lịch sử và hiệu năng:** dữ liệu có cần snapshot theo sự kiện hay tổng hợp/cache có kiểm soát không?
11. **Kiểm thử giao dịch đồng thời:** việc tạo, xóa hoặc tính số lượng có bị lỗi khi nhiều yêu cầu cùng chạy không?
12. **Đánh giá chuyển đổi dữ liệu cũ:** các giá trị lặp đã bất nhất thì chọn nguồn nào, ai xác nhận giá trị đúng?

### Khi chuyển dữ liệu từ bảng gộp sang bảng chuẩn hóa

Một quá trình di chuyển dữ liệu thực tế cần lưu ý:

- **Phát hiện bất nhất trước:** nếu `SQL101` có hai tên khác nhau trong dữ liệu cũ, một câu `SELECT DISTINCT course_id, course_title` sẽ tạo **hai bản ghi tên** chứ không tự chọn giá trị đúng.
- **Xác định bản ghi chuẩn:** bộ phận nghiệp vụ cần quyết định tên/giá nào là đúng hoặc xây dựng cơ chế xét theo lịch sử.
- **Nạp bảng cha trước:** học viên và khóa học phải tồn tại trước khi nạp các FK của đăng ký, trừ khi dùng một quy trình phù hợp khác với DBMS.
- **Đối soát số hàng và quan hệ:** tổng số đăng ký, số học viên, số khóa học và các cặp tham chiếu phải được kiểm tra.
- **Chuyển ứng dụng và báo cáo:** các truy vấn cũ đọc bảng gộp cần thay bằng `JOIN` hoặc view; cân nhắc kiểm thử hiệu năng.
- **Lập phương án phục hồi:** không xóa bảng cũ trước khi kiểm tra đầy đủ, sao lưu và chính sách chuyển đổi được phê duyệt.

Trong bài thực hành này không thực hiện chuyển đổi tự động từ bảng gộp; các bước trên giải thích **vì sao chuẩn hóa dữ liệu thực tế cần xác nhận nghiệp vụ**, không chỉ viết ba câu `CREATE TABLE`.

## 19. Bài tập tự kiểm tra

### Bài 1 — Nhận diện bất thường khi sửa

Bảng `order_flat(order_id, customer_id, customer_name, product_id, quantity)` có nhiều dòng cho cùng khách. Một khách đổi tên nhưng chỉ một số dòng được sửa. Đây là bất thường nào?

**Gợi ý:** **Bất thường khi sửa**; tên hiện tại của khách bị sao chép vào nhiều dòng. Nếu `customer_id → customer_name` theo nghiệp vụ, nên lưu tên hiện hành ở `customers` và tham chiếu bằng `customer_id`.

### Bài 2 — Nhận diện bất thường khi thêm

Một bảng `teacher_classes(teacher_id, teacher_name, class_id, class_name)` chỉ có thể lưu giảng viên khi đã có lớp. Trung tâm vừa tuyển giảng viên chưa phân công lớp. Đây là bất thường nào?

**Gợi ý:** **Bất thường khi thêm**. Thực thể giảng viên có vòng đời độc lập, nên cần bảng `teachers` riêng, còn phân công là quan hệ có thể chưa tồn tại.

### Bài 3 — Nhận diện bất thường khi xóa

Bảng `room_bookings(room_id, room_name, booking_id, start_time)` lưu thông tin phòng trên mỗi lượt đặt. Xóa lượt đặt cuối của phòng làm mất cả tên phòng. Đây là bất thường nào?

**Gợi ý:** **Bất thường khi xóa**. Phòng vẫn tồn tại ngay cả khi chưa có lượt đặt nào; cần tách `rooms` và `bookings`.

### Bài 4 — Khóa ngoại lặp có sai không?

Bảng `orders` có các hàng `(101, 7)` và `(102, 7)` với `customer_id = 7` ở cả hai. Có cần tách bảng chỉ để loại bỏ giá trị `7` lặp không?

**Gợi ý:** **Không**. Lặp FK thể hiện một khách có nhiều đơn, là quan hệ hợp lệ. Vấn đề là lưu lặp những thuộc tính mô tả khách như tên/email **hiện tại** ở nhiều đơn mà không có lý do lịch sử.

### Bài 5 — Phụ thuộc bộ phận

Với `enrollment_flat` có PK `(student_id, course_id)`, hãy chỉ ra hai phụ thuộc bộ phận.

**Gợi ý:** `student_id → student_name` và `course_id → course_title` (cũng có `course_id → tuition` nếu học phí là mức niêm yết hiện tại của khóa).

### Bài 6 — Vì sao 1NF chưa đủ?

Bảng `enrollment_flat` có mỗi ô một giá trị đơn lẻ, nhưng vẫn xảy ra bất thường cập nhật và xóa. Có mâu thuẫn không?

**Gợi ý:** **Không**. 1NF không tự loại tất cả các phụ thuộc không phù hợp. 2NF/3NF xem xét những phụ thuộc hàm khác để giảm bất thường.

### Bài 7 — Phụ thuộc bắc cầu

Bảng `employees(employee_id, name, department_id, department_name)` có `employee_id → department_id` và `department_id → department_name`. Nếu mỗi khoa có nhiều nhân viên, nên làm gì?

**Gợi ý:** Tách `departments(department_id, department_name)` và `employees(employee_id, name, department_id)`, dùng FK để liên kết. Như vậy tên khoa được cập nhật ở một nơi.

### Bài 8 — Lưu lịch sử giá

Một sản phẩm hiện giá 180.000 đồng nhưng đã được bán ở mức 150.000 đồng tháng trước. Có nên bỏ `unit_price_at_purchase` khỏi dòng đơn vì đã có `products.current_price`?

**Gợi ý:** **Không nhất thiết; thường cần giữ giá tại thời điểm mua** để chứng từ và lịch sử không thay đổi theo giá hiện tại. Hai giá trị có ý nghĩa thời gian khác nhau.

### Bài 9 — Kiểm tra sau khi tách bảng

Bạn tạo `students`, `courses`, `enrollments`. Một lượt đăng ký tham chiếu mã `S99` chưa tồn tại. Ràng buộc nào cần ngăn?

**Gợi ý:** `FOREIGN KEY (student_id) REFERENCES students(student_id)`. Khóa chính trên `enrollments` không thay thế FK này.

### Bài 10 — Chuẩn hóa có chặn vượt sức chứa không?

Lớp `SQL101` có `capacity = 1`. Hai học viên cùng đăng ký lúc còn một chỗ. Chỉ tách bảng và thêm FK đã đủ để chặn cả hai cùng thành công chưa?

**Gợi ý:** **Chưa**. Đây là bất biến liên quan **nhiều hàng và truy cập đồng thời**, cần giao dịch và chiến lược phân bổ chỗ phù hợp.

### Bài 11 — Lỗi trong bước di chuyển

Dữ liệu cũ có `('SQL101', 'SQL cơ bản')` và `('SQL101', 'Nhập môn SQL')`. Có thể dùng `SELECT DISTINCT course_id, course_title` để quyết định tên khóa chính thức không?

**Gợi ý:** **Không**. `DISTINCT` vẫn trả cả hai cặp, không biết tên nào đúng. Cần quy tắc hoặc người có thẩm quyền xác nhận bản ghi chuẩn.

### Bài 12 — Định nghĩa cột thay đổi theo thời gian

Trung tâm có học phí khác nhau cho từng đợt khai giảng của cùng một chương trình. Có chắc `course_id → tuition` là đúng không?

**Gợi ý:** **Không chắc**. Nếu học phí thuộc từng đợt mở lớp, có thể có `offering_id → tuition`; nếu giá cần thay đổi theo hiệu lực thời gian, mô hình cũng cần thuộc tính thời gian. Phải xác nhận phụ thuộc theo nghiệp vụ trước khi phân rã.

---

**Ghi nhớ:** Dư thừa có hại là **cùng một sự thật phải được lưu và giữ đồng nhất ở nhiều nơi**. Điều đó có thể khiến **sửa một chỗ nhưng quên chỗ khác**, **không thể thêm thực thể chưa có liên kết**, hoặc **xóa liên kết cuối làm mất thông tin độc lập**. Chuẩn hóa dựa trên **khóa, phụ thuộc hàm và phân rã hợp lý** để lưu mỗi sự thật tại đúng nơi quản lý. Tuy nhiên, những dữ liệu có ý nghĩa **lịch sử khác nhau**, bản tổng hợp có kiểm soát và các yêu cầu đồng thời cần được thiết kế theo nghiệp vụ thực tế, không xử lý máy móc bằng khẩu hiệu “xóa mọi cột lặp”.
