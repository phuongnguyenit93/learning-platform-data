# Chuyển thực thể và thuộc tính thành bảng và cột

Một trung tâm đào tạo muốn quản lý **học viên**, **khóa học**, **lớp mở** và **lượt đăng ký học**. Ở giai đoạn phân tích yêu cầu, ta vẽ được một mô hình thực thể–liên kết (ER): mỗi khóa học có nhiều lớp mở, mỗi học viên có thể đăng ký nhiều lớp, và mỗi lớp có thể nhận nhiều học viên. Nhưng **làm thế nào để chuyển mô hình đó thành bảng, cột, khóa và ràng buộc trong cơ sở dữ liệu quan hệ?**

Câu trả lời không đơn giản là “mỗi danh từ thành một bảng”. Cần xem xét thuộc tính đơn hay nhiều giá trị, khóa nào định danh thực thể, quan hệ có bội số bao nhiêu, giá trị nào được phép thiếu, và thông tin nào nên được tính thay vì lưu lặp.

Bài học thuộc chương **Thiết kế quan hệ** của **DATABASE_FUNDAMENTALS**. Việc chuyển mô hình thực thể sang lược đồ quan hệ là cầu nối giữa phân tích nghiệp vụ, thiết kế bảng, SQL, chuẩn hóa, ràng buộc toàn vẹn, giao dịch và truy vấn dữ liệu.

Sau bài học, bạn có thể:

- Chuyển một **thực thể** thành bảng và một **thuộc tính đơn trị** thành cột phù hợp.
- Phân biệt thuộc tính **đơn**, **phức hợp**, **đa trị**, **tùy chọn** và **dẫn xuất** để chọn cấu trúc lưu trữ.
- Chuyển liên kết **1–1**, **1–N**, **N–N**, liên kết đệ quy và thực thể yếu thành khóa ngoại hoặc bảng liên kết.
- Chọn `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL` và `CHECK` dựa trên quy tắc nghiệp vụ.
- Đọc một ví dụ PostgreSQL hoàn chỉnh, truy vấn thử, phát hiện các lỗi phổ biến và lập bảng kiểm thiết kế.

## 1. Từ ERD sang lược đồ quan hệ: ta đang chuyển đổi điều gì?

**Mô hình ER** (Entity–Relationship) diễn đạt **đối tượng nghiệp vụ**, **thuộc tính** và **mối liên hệ giữa chúng**. **Lược đồ quan hệ** biểu diễn dữ liệu dưới dạng những bảng có cấu trúc, nơi mỗi hàng mô tả một bộ giá trị, các khóa và ràng buộc giữ dữ liệu hợp lệ.

| Thành phần ở mô hình ER | Dạng hiện thực thường gặp trong lược đồ quan hệ |
| --- | --- |
| Thực thể mạnh (*strong entity*) | Một bảng có khóa chính riêng. |
| Thuộc tính đơn trị | Một cột trong bảng thực thể. |
| Thuộc tính phức hợp (*composite attribute*) | Những cột thành phần, nếu cần tra cứu/quản lý riêng. |
| Thuộc tính đa trị (*multivalued attribute*) | Bảng con hoặc bảng liên kết chứa từng giá trị. |
| Thuộc tính dẫn xuất (*derived attribute*) | Biểu thức/truy vấn tính toán; đôi khi cột tính sẵn có cơ chế đồng bộ. |
| Liên kết 1–N | Thường là khóa ngoại ở phía N. |
| Liên kết 1–1 | Khóa ngoại có tính duy nhất hoặc khóa chính đồng thời là khóa ngoại. |
| Liên kết N–N | Bảng liên kết chứa khóa ngoại đến các phía. |
| Liên kết có thuộc tính riêng | Bảng liên kết mang thêm các thuộc tính của liên kết. |
| Thực thể yếu (*weak entity*) | Bảng có khóa ngoại chủ sở hữu và khóa nhận diện trong phạm vi chủ sở hữu. |

Đây là **quy tắc ánh xạ phổ biến**, không phải “công thức duy nhất”. Một mô hình ER có thể được chuyển thành nhiều thiết kế vật lý, tùy quy tắc nghiệp vụ, truy vấn và DBMS.

**Phân biệt ba mức thiết kế:**

1. **Khái niệm (conceptual):** Học viên đăng ký lớp; lớp được mở từ khóa học.
2. **Lô-gic (logical):** `Students(student_id, full_name, ...)`, `ClassOfferings(offering_id, course_id, ...)` và `Enrollments(student_id, offering_id, ...)` cùng các ràng buộc.
3. **Vật lý (physical):** Cú pháp `CREATE TABLE` trên PostgreSQL, kiểu `BIGINT`, `VARCHAR`, `TIMESTAMPTZ`, chỉ mục và chính sách lưu trữ.

Không nên để lựa chọn kiểu cột hoặc tên hàm DBMS che khuất các câu hỏi **thực thể đại diện cho gì** và **quy tắc dữ liệu nào phải luôn đúng**.

## 2. Ví dụ xuyên suốt: nền tảng đăng ký lớp học

Giả sử đã thống nhất những yêu cầu cho phiên bản học tập:

- Một **học viên** có mã nội bộ, họ tên, email, ngày sinh, địa chỉ tùy chọn và **nhiều số điện thoại liên hệ**.
- Một **khóa học** mô tả nội dung đào tạo, có mã như `SQL101`. Một khóa học có thể được **mở nhiều lớp** ở các thời điểm khác nhau.
- Mỗi **lớp mở** thuộc đúng một khóa học, do một giảng viên phụ trách, có thời điểm khai giảng và sức chứa lớn hơn 0.
- Mỗi **học viên** có thể đăng ký nhiều lớp; mỗi lớp có thể có nhiều học viên.
- Mỗi cặp học viên–lớp trong **phiên bản đơn giản** có tối đa **một bản ghi đăng ký**; trạng thái bản ghi có thể thay đổi thành `cancelled` nhưng không tạo thêm bản ghi đăng ký lại.
- Email của học viên và mã khóa học là duy nhất trong phạm vi cơ sở dữ liệu ví dụ.
- Số học viên đăng ký một lớp là số đo **dẫn xuất** từ các đăng ký theo trạng thái.

Đây là **những quyết định giả định của bài học**, không phải quy tắc bắt buộc cho tất cả hệ thống đào tạo. Nếu phải giữ **nhiều lần đăng ký/hủy/đăng ký lại**, thiết kế `Enrollments` sẽ cần thay đổi, như phân tích ở phần sau.

### Phác họa quan hệ nghiệp vụ

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : "đăng ký"
    CLASS_OFFERINGS ||--o{ ENROLLMENTS : "nhận"
    COURSES ||--o{ CLASS_OFFERINGS : "mở thành"
    INSTRUCTORS ||--o{ CLASS_OFFERINGS : "phụ trách"
    STUDENTS ||--o{ STUDENT_PHONES : "có"

    STUDENTS {
        bigint student_id PK
        string full_name
        string email UK
        date birth_date
    }
    COURSES {
        bigint course_id PK
        string code UK
        string title
    }
    INSTRUCTORS {
        bigint instructor_id PK
        string full_name
    }
    CLASS_OFFERINGS {
        bigint offering_id PK
        bigint course_id FK
        bigint instructor_id FK
        int capacity
        datetime starts_at
    }
    ENROLLMENTS {
        bigint student_id PK,FK
        bigint offering_id PK,FK
        string status
        datetime enrolled_at
    }
    STUDENT_PHONES {
        bigint student_id PK,FK
        string phone_number PK
        string label
    }
```

Sơ đồ cho thấy **thực thể**, **liên kết** và một số thuộc tính cốt lõi. Việc chọn kiểu SQL, ràng buộc và cách lưu các thuộc tính tùy chọn được hoàn thiện trong những bước tiếp theo.

## 3. Bước một: xác định thực thể nào cần một bảng riêng

Một **thực thể** là một đối tượng hoặc sự kiện nghiệp vụ có thể được nhận diện và quản lý theo thời gian. Những dấu hiệu thường cho thấy nên tạo bảng riêng:

- Đối tượng có **định danh** của riêng nó: học viên `student_id`, khóa học `course_id`.
- Đối tượng có **vòng đời**: lớp mở, đăng ký, hủy hoặc hoàn thành.
- Đối tượng được **nhiều nơi tham chiếu**: giảng viên được nhiều lớp phân công.
- Đối tượng có **thuộc tính hoặc quy tắc riêng**: sức chứa của từng lớp mở, trạng thái của lượt đăng ký.
- Đối tượng cần **truy vấn, kiểm toán hoặc lưu lịch sử** độc lập.

Với yêu cầu ví dụ, có năm bảng cốt lõi:

| Bảng | Mỗi hàng đại diện cho | Vì sao không gộp tùy tiện? |
| --- | --- | --- |
| `students` | Một học viên được định danh. | Một học viên có thể đăng ký nhiều lớp; tên và email không nên chép vào mọi đăng ký. |
| `courses` | Một chương trình/khóa học. | Nội dung `SQL101` có thể được mở nhiều lần. |
| `instructors` | Một giảng viên. | Một người có thể phụ trách nhiều lớp. |
| `class_offerings` | Một lần mở lớp cụ thể. | Lớp tháng 3 và lớp tháng 6 có lịch, giảng viên, chỉ tiêu khác nhau dù cùng khóa học. |
| `enrollments` | Một quan hệ đăng ký của học viên đối với lớp mở. | Có thời điểm, trạng thái và có thể có quy tắc vòng đời của chính lượt đăng ký. |

Một số “danh từ” **không tự tạo ra bảng**:

- **Số chỗ còn lại:** có thể tính từ `capacity` và số đăng ký `active`.
- **Tên đầy đủ:** có thể là một thuộc tính; chỉ tách nếu nghiệp vụ cần các thành phần.
- **Nút “Đăng ký”:** là hành vi của giao diện, không phải thực thể.
- **Thông báo thành công:** thường là kết quả của hành vi, trừ khi cần lưu nhật ký gửi thông báo.

Câu hỏi cốt lõi là: **một hàng trong bảng sẽ biểu diễn chính xác một điều gì?** Nếu câu trả lời mơ hồ, cấu trúc bảng cũng dễ mơ hồ.

## 4. Bước hai: chuyển thuộc tính đơn trị thành cột

**Thuộc tính đơn trị** là thuộc tính mà một thực thể có nhiều nhất **một giá trị tại một thời điểm** theo quy tắc nghiệp vụ đã chọn. Ví dụ một học viên có `student_id`, `full_name` và `birth_date`.

Một bảng khởi đầu:

```sql
-- Cú pháp PostgreSQL minh họa.
CREATE TABLE students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    birth_date DATE
);
```

Diễn giải:

- `student_id`: định danh kỹ thuật; kiểu số nguyên lớn, là khóa chính.
- `full_name`: chuỗi bắt buộc; độ dài tối đa được chọn theo giả định của sản phẩm.
- `email`: chuỗi bắt buộc và duy nhất **theo quy tắc so sánh của DBMS đang dùng**.
- `birth_date`: ngày lịch tùy chọn, không phải một thời điểm UTC.

Cột cần phản ánh **ngữ nghĩa** chứ không chỉ loại ký tự nhập:

| Thuộc tính | Kiểu thường phù hợp | Vì sao? |
| --- | --- | --- |
| Số lượng/sức chứa | `INTEGER` hoặc kiểu số nguyên tương đương | Là đại lượng đếm, cần kiểm tra số dương. |
| Giá tiền | `DECIMAL`/`NUMERIC` với độ chính xác thích hợp | Tránh lỗi biểu diễn số thực nhị phân khi tính tiền. |
| Ngày sinh | `DATE` | Là ngày lịch, không yêu cầu giờ/múi giờ. |
| Thời điểm tạo đăng ký | Kiểu timestamp biểu diễn instant | Cần so sánh, sắp thứ tự sự kiện. |
| Số điện thoại | Chuỗi ký tự | Có thể chứa dấu `+` và số 0 ở đầu; không thực hiện số học. |
| Mã lớp hoặc mã khóa học | Chuỗi ký tự | Dù có chữ số, mã là định danh, không phải số đo. |
| Trạng thái | `VARCHAR` có `CHECK`, bảng tham chiếu hoặc dạng enum theo hệ quản trị | Cần khống chế tập giá trị hợp lệ. |

**Không có một bộ kiểu SQL đồng nhất giữa mọi DBMS.** Cần xem cú pháp, độ dài, cách so sánh chuỗi và ánh xạ với ứng dụng theo hệ quản trị được triển khai.

## 5. Thuộc tính phức hợp: tách thành phần khi cần

Một **thuộc tính phức hợp (composite attribute)** có thể chia thành các thành phần có ý nghĩa riêng. Ví dụ địa chỉ gồm số nhà, đường, phường/xã, thành phố và quốc gia.

Nếu ứng dụng chỉ lưu một chuỗi để hiển thị, `address_text` có thể đủ. Nhưng nếu cần **lọc học viên theo thành phố**, chuẩn hóa địa chỉ hoặc gửi hàng theo khu vực, cấu trúc thành phần sẽ hữu ích hơn:

```text
Student
└── Address
    ├── street_address
    ├── ward
    ├── city
    └── country_code
```

Có thể đưa vào các cột:

```sql
-- Minh họa các cột được thêm vào định nghĩa students.
street_address VARCHAR(200),
ward VARCHAR(100),
city VARCHAR(100),
country_code CHAR(2)
```

Đây là **một đoạn định nghĩa cột**, không phải câu lệnh SQL chạy độc lập. Lược đồ `CREATE TABLE` đầy đủ ở mục 11 sẽ đưa các cột này vào bảng thực tế.

Cần hỏi thêm:

- Một học viên có **một địa chỉ** hay có cả địa chỉ thường trú, liên hệ, giao hàng?
- Địa chỉ có cần **lưu lịch sử** khi thay đổi không?
- Tên địa giới hành chính có thể đổi theo thời gian không?
- Quốc gia cần mã theo quy chuẩn nào?
- Có bắt buộc phải nhập toàn bộ thành phần không?

**Nếu một học viên có nhiều địa chỉ**, việc tách nhiều cột trong cùng hàng không còn đáp ứng tốt. Khi đó nên xem xét một bảng con `student_addresses`, mỗi hàng đại diện một địa chỉ với loại và trạng thái phù hợp.

## 6. Thuộc tính đa trị: tạo bảng con thay vì nhồi danh sách vào ô

Một học viên có thể cung cấp **nhiều số điện thoại**. Đây là ví dụ của **thuộc tính đa trị (multivalued attribute)**.

Thiết kế dễ sai:

```text
students
student_id | full_name | phone_numbers
1          | An        | "090..., 091..., +84..."
```

Cột `phone_numbers` chứa nhiều giá trị trong một ô, gây khó cho việc xác định từng số, chuẩn hóa, tìm kiếm hoặc đặt ràng buộc duy nhất.

Nếu mỗi học viên có một tập số liên hệ, có thể chuyển thành **bảng con**:

```sql
CREATE TABLE student_phones (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    phone_number VARCHAR(25) NOT NULL,
    label VARCHAR(20),
    PRIMARY KEY (student_id, phone_number)
);
```

Ví dụ:

| student_id | phone_number | label |
| ---: | --- | --- |
| 1 | +84901234567 | mobile |
| 1 | +842838001234 | work |
| 2 | +84909999888 | mobile |

Khóa `(student_id, phone_number)` ngăn một học viên lưu **cùng một số** hai lần; không cấm số đó xuất hiện ở học viên khác. Nếu nghiệp vụ bắt buộc **một số điện thoại chỉ thuộc một tài khoản trong toàn hệ thống**, cần thêm quy tắc duy nhất khác và xử lý trường hợp gia đình dùng chung số.

### Khi nào nên dùng ID riêng cho hàng con?

Có thể dùng:

- **Khóa ghép `(student_id, phone_number)`:** phù hợp khi một số chỉ xuất hiện một lần trong danh sách của học viên và số được xem là một phần của định danh liên kết.
- **`phone_id` riêng:** phù hợp khi một bản ghi số liên hệ có vòng đời, được đối tượng khác tham chiếu, hoặc cần quản lý lịch sử xác thực và thay số.

Nếu dữ liệu đa trị là **những bản ghi có ý nghĩa riêng** (ngày thêm, xác minh, ưu tiên, trạng thái), một bảng riêng sẽ diễn đạt tốt hơn việc cố gắng tạo `phone_1`, `phone_2`, `phone_3`. Không nên đặt số lượng cột theo một giới hạn tùy tiện mà nghiệp vụ chưa bảo đảm.

## 7. Thuộc tính dẫn xuất: khi nào không nên lưu cột?

**Thuộc tính dẫn xuất (derived attribute)** có thể tính từ dữ liệu khác, ví dụ:

- `age` tính từ `birth_date` và ngày tham chiếu.
- `active_enrollment_count` tính bằng số đăng ký có trạng thái `active`.
- `remaining_seats` tính từ `capacity - active_enrollment_count`.
- `order_total` có thể tính từ các dòng hàng, thuế và giảm giá theo quy tắc.

Nếu lưu cả `birth_date` và `age` trong bảng, tuổi sẽ **trở nên lỗi thời** theo thời gian mà không ai sửa dữ liệu. Với bài toán thông thường, lưu ngày sinh và **tính tuổi lúc cần** sẽ an toàn hơn.

Truy vấn đếm đăng ký còn hiệu lực:

```sql
SELECT o.offering_id,
       o.capacity,
       COUNT(e.student_id) AS active_count,
       o.capacity - COUNT(e.student_id) AS remaining_seats
FROM class_offerings AS o
LEFT JOIN enrollments AS e
       ON e.offering_id = o.offering_id
      AND e.status = 'active'
GROUP BY o.offering_id, o.capacity
ORDER BY o.offering_id;
```

Điều kiện `e.status = 'active'` đặt trong `ON` giúp giữ cả lớp chưa có người đăng ký. `COUNT(e.student_id)` cho 0 khi không có hàng khớp vì `student_id` không `NULL` ở các bản ghi đăng ký thật.

**Ranh giới quan trọng:** truy vấn này dùng để **hiển thị số chỗ**, không tự ngăn hai người đồng thời tranh chỗ cuối. Quy tắc “không vượt sức chứa” cần **chiến lược giao dịch/kiểm soát đồng thời** phù hợp.

Có trường hợp nên lưu dữ liệu tính sẵn vì hiệu năng, nhưng khi đó phải xác định **nguồn dữ liệu chuẩn**, cơ chế cập nhật nguyên tử, đối soát và phục hồi khi sai lệch. “Dẫn xuất” không đồng nghĩa “tuyệt đối không bao giờ được lưu”.

## 8. Bước ba: chọn khóa chính và quy tắc duy nhất

Một bảng quan hệ nên có cách xác định từng hàng rõ ràng.

### 8.1. Khóa ứng viên, khóa chính và khóa nghiệp vụ

- **Khóa ứng viên:** tập thuộc tính tối thiểu đủ phân biệt từng hàng theo nghiệp vụ.
- **Khóa chính (`PRIMARY KEY`):** một khóa ứng viên được chọn làm định danh chính; cột PK không `NULL`.
- **Khóa thay thế:** khóa ứng viên khác PK, thường được thực thi bằng `UNIQUE` cùng `NOT NULL` khi cần.
- **Khóa kỹ thuật (`surrogate key`):** mã như `student_id` hoặc `offering_id` được sinh để tham chiếu ổn định.
- **Khóa tự nhiên/nghiệp vụ:** thuộc tính như `course.code` nếu tổ chức đã xác nhận mã này là duy nhất.

Ví dụ `courses`:

```sql
CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code VARCHAR(30) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL
);
```

`course_id` được dùng cho liên kết; `code` bảo vệ mã nghiệp vụ. Đổi mã khóa học có thể không cần đổi `course_id` trong các bảng tham chiếu.

### 8.2. Phạm vi duy nhất quyết định tập cột

`UNIQUE(code)` có nghĩa mã không trùng trong **toàn bộ bảng**. Nếu nền tảng phục vụ nhiều trung tâm và mỗi trung tâm được dùng cùng mã `SQL101`, có thể cần:

```sql
UNIQUE (organization_id, code)
```

Ràng buộc này chỉ cấm trùng **cặp tổ chức–mã**, không cấm cùng mã ở các tổ chức khác nhau. Đồng thời cần bảo vệ FK đúng tenant và quyền truy cập, không chỉ đặt `UNIQUE`.

### 8.3. Không tùy tiện dùng tên hoặc email làm PK

Tên có thể trùng; email có thể thay đổi và cách viết hoa/thường khác nhau; mã nghiệp vụ có thể được tái sử dụng. Một PK ổn định giúp tránh phải cập nhật hàng loạt liên kết.

Tuy nhiên, ID kỹ thuật **không loại bỏ** nhu cầu kiểm soát trùng nghiệp vụ. Nếu hai học viên là cùng một tài khoản nhưng được tạo hai `student_id`, PK vẫn hợp lệ trong khi chất lượng dữ liệu sai. Quy tắc định danh thực thể phải được xác nhận và áp dụng riêng.

## 9. Bước bốn: chuyển quan hệ một–nhiều (1–N) thành khóa ngoại

Một khóa học `Course` có thể có **nhiều lớp mở `ClassOffering`**, nhưng mỗi lớp mở thuộc **đúng một khóa học**.

Ánh xạ thông thường:

```text
courses (1)  ─────────  (0..N) class_offerings
course_id PK             course_id FK NOT NULL
```

**Đặt khóa ngoại ở phía N:**

```sql
CREATE TABLE class_offerings (
    offering_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    starts_at TIMESTAMPTZ NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0)
);
```

Bảng `class_offerings` trong ví dụ đầy đủ còn cần `instructor_id` và `status`; mã SQL trên chỉ minh họa cách ánh xạ **một liên kết 1–N**, không phải tạo bảng này hai lần.

Với FK `course_id NOT NULL`:

- Một lớp mở **bắt buộc** có khóa học.
- Nhiều lớp mở được phép có cùng `course_id`.
- Một khóa học **có thể chưa có lớp nào**; chỉ đặt FK ở bảng con không bắt buộc cha phải có con.
- Nếu khóa học không tồn tại, DBMS từ chối tạo lớp tham chiếu khóa đó khi FK được thực thi.

**Không đặt `UNIQUE(course_id)` ở bảng `class_offerings`** nếu một khóa học được mở nhiều lớp: ràng buộc ấy sẽ biến quan hệ thành tối đa một lớp cho mỗi khóa học.

### Liên kết tùy chọn

Nếu một bản ghi con **được phép chưa có bản ghi cha** theo nghiệp vụ, FK có thể được phép `NULL`. Ví dụ một nhiệm vụ chưa được gán nhân viên. Nhưng không nên tùy tiện cho `NULL` nếu yêu cầu nói “mỗi lớp phải thuộc đúng một khóa học”.

**`NULL` và FK** là hai vấn đề khác nhau: FK bảo đảm tham chiếu tồn tại **khi có giá trị tham chiếu**, còn `NOT NULL` bảo đảm **liên kết bắt buộc hiện diện**.

## 10. Bước năm: chuyển quan hệ một–một (1–1)

Ví dụ một học viên có thể có **tối đa một hồ sơ thông tin mở rộng**, và mỗi hồ sơ chỉ thuộc về một học viên.

Có hai cách phổ biến:

### 10.1. Khóa ngoại đồng thời là khóa chính

```sql
CREATE TABLE student_profiles (
    student_id BIGINT PRIMARY KEY
        REFERENCES students(student_id),
    biography TEXT,
    preferred_language VARCHAR(10)
);
```

`student_id` vừa là PK vừa là FK, nên không thể có hai `student_profiles` mang cùng ID học viên. Quan hệ là:

```text
Một students          → có 0 hoặc 1 student_profiles
Một student_profiles  → thuộc đúng 1 students
```

**Không có gì trong PK/FK trên bắt buộc mọi học viên phải có hồ sơ mở rộng.** Muốn quan hệ **bắt buộc ở cả hai phía** cần thiết kế thêm cơ chế nghiệp vụ hoặc ràng buộc phù hợp; không thể tự suy ra từ câu “quan hệ 1–1”.

### 10.2. Khóa ngoại có `UNIQUE`

Một bảng có PK riêng vẫn có thể khai báo `student_id BIGINT NOT NULL UNIQUE REFERENCES students(student_id)`. Điều này bảo đảm nhiều nhất một hàng con cho mỗi học viên, nhưng định danh của hàng con tách khỏi `student_id`.

Chọn cách nào tùy vòng đời và nhu cầu tham chiếu. Không nên tách bảng 1–1 chỉ vì “mỗi nhóm cột phải có bảng riêng”; tách có thể hợp lý khi dữ liệu mở rộng ít dùng, có quyền truy cập khác, hoặc vòng đời khác biệt.

## 11. Bước sáu: chuyển quan hệ nhiều–nhiều (N–N) thành bảng liên kết

Một học viên có thể tham gia nhiều lớp; một lớp có thể có nhiều học viên. Đây là quan hệ **N–N**:

```text
students (N)  <──── Đăng ký ────> (N) class_offerings
```

Không thể biểu diễn trọn vẹn bằng một FK đơn trong `students` hoặc `class_offerings` mà vẫn giữ đúng bội số. Giải pháp quan hệ phổ biến là **bảng liên kết `enrollments`**.

```sql
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    offering_id BIGINT NOT NULL
        REFERENCES class_offerings(offering_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(12) NOT NULL DEFAULT 'active',
    PRIMARY KEY (student_id, offering_id),
    CHECK (status IN ('active', 'cancelled'))
);
```

Mỗi hàng `enrollments` biểu diễn **một cặp học viên–lớp**, kèm thuộc tính của **chính quan hệ đăng ký**.

Ví dụ:

| student_id | offering_id | status |
| ---: | ---: | --- |
| 1 | 100 | active |
| 1 | 200 | active |
| 2 | 100 | cancelled |

- Học viên 1 học hai lớp.
- Lớp 100 có hai bản ghi đăng ký, một còn hiệu lực và một đã hủy.
- Cặp `(1, 100)` không thể chèn hai lần vì PK ghép.

**Khóa ghép xác định một quy tắc nghiệp vụ:** mỗi cặp học viên–lớp có tối đa một bản ghi đăng ký **trong toàn bộ thời gian**. Khi hủy, trạng thái của hàng đó thay đổi; không thể tạo một hàng `enrollments` thứ hai cùng cặp để lưu lần đăng ký lại.

### Nếu cần nhiều lần đăng ký cùng lớp?

Chọn một mô hình khác, ví dụ:

```sql
-- Mô hình thay thế, KHÔNG chạy cùng bảng enrollments ở trên.
CREATE TABLE enrollment_attempts (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    offering_id BIGINT NOT NULL
        REFERENCES class_offerings(offering_id),
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('active', 'cancelled')),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- PostgreSQL: chỉ cho một bản ghi active cho mỗi học viên–lớp.
CREATE UNIQUE INDEX uq_active_enrollment_attempt
ON enrollment_attempts (student_id, offering_id)
WHERE status = 'active';
```

Thiết kế này giữ nhiều lần hủy trong lịch sử, nhưng chỉ cho một lượt `active` tại một thời điểm. `enrollment_attempts` là **phương án thay thế** cho ví dụ đơn giản; không cần sử dụng cả hai mô hình để lưu cùng một nghiệp vụ.

Đây là minh chứng rõ nhất rằng **chuyển quan hệ N–N thành bảng liên kết chưa phải kết thúc thiết kế**. Cần quyết định hàng liên kết đại diện **trạng thái hiện tại** hay **một sự kiện/lần tham gia trong lịch sử**.

## 12. Lược đồ PostgreSQL hoàn chỉnh cho ví dụ học viên–lớp

Các ví dụ `CREATE TABLE` ở những mục trước chỉ dùng để giải thích từng quy tắc riêng. Dưới đây là **phiên bản hoàn chỉnh để chạy trong một cơ sở dữ liệu trống**, thống nhất các thực thể và liên kết đã chọn cho mô hình đơn giản.

```sql
-- 1. Học viên: thuộc tính đơn trị, phức hợp và tùy chọn.
CREATE TABLE students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    birth_date DATE,
    street_address VARCHAR(200),
    ward VARCHAR(100),
    city VARCHAR(100),
    country_code CHAR(2)
);

-- 2. Khóa học: mã nghiệp vụ + định danh kỹ thuật.
CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code VARCHAR(30) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL
);

-- 3. Giảng viên.
CREATE TABLE instructors (
    instructor_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

-- 4. Mỗi lần mở lớp tham chiếu một khóa học và một giảng viên.
CREATE TABLE class_offerings (
    offering_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    instructor_id BIGINT NOT NULL
        REFERENCES instructors(instructor_id),
    starts_at TIMESTAMPTZ NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    status VARCHAR(12) NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'open', 'closed'))
);

-- 5. Quan hệ học viên–lớp có thuộc tính riêng.
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    offering_id BIGINT NOT NULL
        REFERENCES class_offerings(offering_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(12) NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'cancelled')),
    PRIMARY KEY (student_id, offering_id)
);

-- 6. Thuộc tính đa trị: nhiều số điện thoại của học viên.
CREATE TABLE student_phones (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    phone_number VARCHAR(25) NOT NULL,
    label VARCHAR(20),
    PRIMARY KEY (student_id, phone_number)
);
```

Lược đồ này bảo vệ được:

1. Không có hai học viên cùng `student_id`, hai khóa học cùng `course_id` hay hai lớp cùng `offering_id`.
2. Email học viên và mã khóa học không trùng **theo quy tắc so sánh của cột**.
3. Mỗi lớp mở phải tham chiếu khóa học và giảng viên tồn tại.
4. `capacity` phải lớn hơn 0.
5. Mỗi lượt đăng ký phải thuộc học viên và lớp tồn tại.
6. Không có hai hàng đăng ký của cùng cặp `(student_id, offering_id)`.
7. Số điện thoại là nhiều hàng ở bảng con, không phải danh sách nhồi vào một cột.

**Chưa được bảo đảm chỉ bằng DDL này:** một lớp chỉ nhận đăng ký khi `status = 'open'`, số `active` không vượt sức chứa, email có hợp lệ theo quy tắc riêng hay không, hoặc việc hủy và đăng ký lại diễn ra theo chính sách nào. Những quy tắc vượt qua nhiều hàng hoặc phụ thuộc trạng thái thay đổi cần thêm thiết kế nghiệp vụ/giao dịch.

### Khóa ngoại khi xóa bản ghi

Trong DDL trên, FK không chỉ rõ `ON DELETE CASCADE`; chính sách mặc định và thời điểm kiểm tra cụ thể phụ thuộc DBMS. Khi triển khai thật, cần quyết định:

- Có được xóa học viên nếu đã có lịch sử đăng ký không?
- Xóa một khóa học có được xóa luôn các lớp mở và lượt đăng ký không?
- Có cần **xóa mềm** hoặc ẩn nội dung thay cho xóa vật lý không?
- Những dữ liệu nào phải giữ theo yêu cầu lưu trữ, bảo mật hoặc kiểm toán?

Không nên chọn `CASCADE` hàng loạt chỉ để các câu lệnh `DELETE` ít bị chặn. **Ràng buộc liên kết còn có nhiệm vụ bảo vệ lịch sử có ý nghĩa**.

## 13. Kiểm tra thiết kế bằng dữ liệu và truy vấn cụ thể

Sau khi tạo bảng, nên nạp dữ liệu nhỏ để xác minh các quy tắc. Vì PostgreSQL trong ví dụ tạo ID tự động, ta tra cứu ID qua những thuộc tính nghiệp vụ đã biết thay vì giả định mọi ID luôn là 1, 2, 3.

```sql
INSERT INTO students (full_name, email, city, country_code)
VALUES ('An', 'an@example.edu', 'Hà Nội', 'VN'),
       ('Bình', 'binh@example.edu', 'Đà Nẵng', 'VN');

INSERT INTO courses (code, title)
VALUES ('SQL101', 'SQL cơ bản');

INSERT INTO instructors (full_name)
VALUES ('Giảng viên Minh');
```

Tạo lớp mở cho khóa `SQL101`:

```sql
INSERT INTO class_offerings (
    course_id, instructor_id, starts_at, capacity, status
)
SELECT c.course_id,
       i.instructor_id,
       TIMESTAMPTZ '2026-04-10 09:00:00+07:00',
       25,
       'open'
FROM courses AS c
CROSS JOIN instructors AS i
WHERE c.code = 'SQL101'
  AND i.full_name = 'Giảng viên Minh';
```

Trong dữ liệu minh họa chỉ có **một giảng viên** có tên đó. Ở hệ thống thật, **tên người không nhất thiết duy nhất**; nên chọn giảng viên bằng khóa/định danh đáng tin. Khi lệnh `INSERT ... SELECT` không tìm được dữ liệu nguồn, có thể không chèn hàng nào, vì thế ứng dụng cần kiểm tra số hàng được chèn.

Đăng ký học viên An vào lớp `SQL101` đã tạo:

```sql
INSERT INTO enrollments (student_id, offering_id)
SELECT s.student_id, o.offering_id
FROM students AS s
JOIN class_offerings AS o ON o.status = 'open'
JOIN courses AS c ON c.course_id = o.course_id
WHERE s.email = 'an@example.edu'
  AND c.code = 'SQL101';
```

**Lưu ý khi thực hành:** câu truy vấn này có thể chèn nhiều hàng nếu khóa học `SQL101` có **nhiều lớp đang mở**. Nó chỉ dùng được như minh họa khi biết có đúng một lớp đáp ứng điều kiện; trong ứng dụng thật, người học phải chọn **`offering_id` cụ thể**. Không nên dùng tên khóa học để suy ra duy nhất một lớp mở.

Một truy vấn kết hợp các bảng:

```sql
SELECT s.full_name AS student_name,
       c.code AS course_code,
       o.starts_at,
       e.status AS enrollment_status
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN class_offerings AS o
    ON o.offering_id = e.offering_id
JOIN courses AS c
    ON c.course_id = o.course_id
ORDER BY o.starts_at, s.full_name;
```

Truy vấn trả lại những thông tin đã được **tách chuẩn hóa** trong nhiều bảng, mà không cần sao chép tên học viên hoặc tên khóa học vào từng lượt đăng ký.

### Ba thử nghiệm ràng buộc quan trọng

- **Trùng khóa chính:** chèn lại cùng `(student_id, offering_id)` bị từ chối.
- **Khóa ngoại không tồn tại:** chèn một đăng ký có `student_id` không có trong `students` bị từ chối.
- **Sai miền giá trị:** tạo lớp với `capacity = 0` bị từ chối do `CHECK (capacity > 0)`.

DBMS thực thi quy tắc cho những thao tác ghi phù hợp. Ứng dụng phải bắt lỗi và thông báo theo nghiệp vụ; kiểm tra trước bằng `SELECT` không thay thế ràng buộc khi có nhiều yêu cầu đồng thời.

## 14. Thực thể yếu và khóa định danh phụ thuộc chủ sở hữu

**Thực thể yếu (weak entity)** được nhận diện một phần qua thực thể chủ sở hữu. Ví dụ **dòng sản phẩm trong đơn hàng** thường được định danh bằng:

```text
order_id  = định danh đơn hàng
line_no   = số thứ tự dòng bên trong đơn
```

Số `line_no = 1` có thể có ở hàng nghìn đơn; nhưng cặp `(order_id, line_no)` phải duy nhất.

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_name VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Trong ví dụ:

- `order_items` phụ thuộc vào đơn hàng để định danh.
- Khóa `(order_id, line_no)` là **khóa ghép**.
- Có thể dùng `ON DELETE CASCADE` nếu nghiệp vụ thật sự yêu cầu xóa đơn thì xóa tất cả dòng; nhưng với đơn hàng lịch sử, có thể cần chặn xóa hoặc dùng lưu trữ khác.

**Không nên đánh đồng mọi bảng con với thực thể yếu.** Một thực thể có `surrogate key` riêng và FK tới thực thể khác có thể tồn tại dưới quan hệ sở hữu nhưng vẫn được định danh độc lập. Sự lựa chọn phụ thuộc cách nghiệp vụ định nghĩa danh tính và vòng đời.

## 15. Liên kết đệ quy: một bảng tham chiếu chính nó

Một nhân viên có thể có **một quản lý trực tiếp**, còn một quản lý có thể quản lý **nhiều nhân viên**. Đây là quan hệ **đệ quy (recursive/self-referential relationship)** 1–N.

```sql
CREATE TABLE employees (
    employee_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    manager_id BIGINT REFERENCES employees(employee_id),
    CONSTRAINT ck_not_own_manager
        CHECK (manager_id IS NULL OR manager_id <> employee_id)
);
```

Cột `manager_id` là FK trỏ về `employees.employee_id`. Người đứng đầu có thể có `manager_id IS NULL`.

Câu truy vấn lấy tên quản lý:

```sql
SELECT e.full_name AS employee_name,
       m.full_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON m.employee_id = e.manager_id;
```

`CHECK (manager_id <> employee_id)` chỉ chặn một nhân viên **tự quản lý chính mình**. Nó **không tự chặn chu trình dài** như A quản lý B, B quản lý C, C quản lý A. Nếu nghiệp vụ yêu cầu cơ cấu quản lý là cây không có vòng, cần cơ chế kiểm tra bổ sung.

Quan hệ đệ quy cũng có thể là N–N, ví dụ “môn học A là điều kiện tiên quyết của môn B”, với bảng liên kết `course_prerequisites(course_id, prerequisite_course_id)` và các quy tắc tránh tự tham chiếu, tránh chu trình khi cần.

## 16. Liên kết ba ngôi và quan hệ có nhiều vai trò

Không phải mọi quan hệ đều chỉ có hai phía.

Giả sử nghiệp vụ ghi rằng **giảng viên X dạy môn Y cho lớp Z**, và một người có thể dạy cùng môn ở nhiều lớp. Đây có thể là một sự kiện liên kết **ba thực thể**: giảng viên, môn học, lớp.

Một bảng liên kết có thể là:

```text
teaching_assignments(
    instructor_id,
    course_id,
    class_id,
    assigned_at,
    role
)
```

Cần kiểm tra ý nghĩa của **một hàng**:

- Có được phân nhiều giảng viên cho cùng môn/lớp không?
- Một giảng viên có thể được phân lại ở những giai đoạn khác nhau không?
- Khóa là `(instructor_id, course_id, class_id)` hay cần `assignment_id` để lưu lịch sử?
- `class_id` đã hàm ý `course_id` chưa? Nếu có, lưu thêm có thể gây dư thừa không nhất quán.

**Không tự động thay một quan hệ ba ngôi thành ba quan hệ nhị phân**. Các cặp có thể không xác định được chính xác **bộ ba nào cùng tham gia một sự kiện**.

Tương tự, một bảng có thể tham chiếu cùng một thực thể theo **nhiều vai trò**: một tài liệu có `created_by_user_id` và `approved_by_user_id`, cả hai cùng FK đến `users.user_id` nhưng mang ý nghĩa khác nhau. Nên đặt tên FK/cột theo vai trò để người đọc không nhầm các liên kết.

## 17. Kế thừa và thực thể con: đừng nhân bản các thuộc tính chung

Trong mô hình khái niệm, có thể có một loại **Người dùng** chung và hai vai trò **Học viên** và **Giảng viên**. Nếu cùng một người có thể vừa học vừa dạy, việc chia cứng thành hai bảng không liên quan có thể dẫn đến trùng danh tính.

Ba chiến lược ánh xạ phổ biến:

| Chiến lược | Cấu trúc | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Một bảng chung với cột phân loại** | `people` chứa các thuộc tính của mọi subtype và `person_type`. | Truy vấn đơn giản, ít `JOIN`. | Nhiều cột tùy chọn và ràng buộc theo subtype có thể phức tạp. |
| **Bảng cha + bảng con có PK/FK trùng nhau** | `people(person_id, ...)` và `instructors(person_id PK/FK, ...)`, `students(person_id PK/FK, ...)`. | Tách thuộc tính chung và riêng; có thể cho một người có nhiều vai trò. | Truy vấn cần `JOIN` và phải xác định ràng buộc giữa các subtype. |
| **Bảng riêng cho từng subtype** | `students`, `instructors` chứa cả các thuộc tính chung. | Đơn giản khi các đối tượng thật sự độc lập. | Dễ lặp dữ liệu hoặc khó duy trì định danh chung nếu một người có nhiều vai trò. |

Ví dụ bảng cha–con:

```sql
CREATE TABLE people (
    person_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE student_details (
    person_id BIGINT PRIMARY KEY REFERENCES people(person_id),
    enrollment_number VARCHAR(30) NOT NULL UNIQUE
);

CREATE TABLE instructor_details (
    person_id BIGINT PRIMARY KEY REFERENCES people(person_id),
    specialization VARCHAR(200)
);
```

Một `person_id` có thể có trong **cả hai bảng con**, nếu nghiệp vụ cho phép một người vừa là học viên vừa là giảng viên. Nếu các subtype phải **loại trừ nhau**, cần ràng buộc/logic bổ sung; PK/FK đơn thuần không chặn được việc một ID nằm ở cả hai bảng.

**Đây là ví dụ thay thế thiết kế `students`/`instructors` ở phần 12**, không phải lệnh chạy bổ sung trực tiếp trên cùng lược đồ. Chọn chiến lược dựa trên yêu cầu đã xác nhận.

## 18. Tính tùy chọn, `NULL`, mặc định và điều kiện toàn vẹn

Khi chuyển thuộc tính thành cột, cần quyết định **giá trị thiếu có hợp lệ hay không**.

| Tình huống | Cách thể hiện thường gặp | Câu hỏi nghiệp vụ |
| --- | --- | --- |
| Tên học viên bắt buộc | `full_name ... NOT NULL` | Chuỗi rỗng hoặc chỉ khoảng trắng có được chấp nhận không? |
| Ngày sinh có thể chưa biết | `birth_date DATE` cho phép `NULL` | `NULL` có nghĩa chưa cung cấp hay không áp dụng? |
| Sức chứa lớp phải dương | `capacity INTEGER NOT NULL CHECK (capacity > 0)` | Có lớp không giới hạn chỗ không? |
| Mã khóa học không trùng | `code ... NOT NULL UNIQUE` | Phạm vi duy nhất và phân biệt hoa–thường thế nào? |
| Trạng thái mặc định là nháp | `status ... NOT NULL DEFAULT 'draft'` | Có được trực tiếp tạo lớp ở trạng thái `open` không? |

### Các giới hạn thường bị bỏ qua

- `CHECK (capacity > 0)` **chưa đủ để cấm `NULL`**; cần `NOT NULL` nếu sức chứa bắt buộc.
- `DEFAULT 'draft'` thường được áp dụng khi **bỏ qua cột** trong câu lệnh chèn, không phải khi ứng dụng cố ý ghi `NULL`.
- `UNIQUE` có quy tắc xử lý `NULL` khác nhau theo DBMS/phiên bản; nếu trường phải luôn có, dùng `NOT NULL`.
- `VARCHAR(120) NOT NULL` không nhất thiết loại chuỗi rỗng hoặc chuỗi chỉ có khoảng trắng.
- Ràng buộc FK ngăn tham chiếu không tồn tại nhưng **không quyết định ai được phép xem/sửa** bản ghi được tham chiếu.

Thiết kế cột cần phản ánh **các bất biến được xác nhận**, không dựa vào giả định “ứng dụng sẽ luôn kiểm tra đúng”.

## 19. Chuẩn hóa: kiểm tra một sự thật có bị lưu lặp không

Một dấu hiệu thiết kế chưa tốt là cột phụ thuộc vào **một thực thể khác** nhưng được sao chép vào mọi hàng.

Ví dụ bảng đăng ký chưa tốt:

| student_id | student_name | offering_id | course_title | instructor_name |
| ---: | --- | ---: | --- | --- |
| 1 | An | 100 | SQL cơ bản | Minh |
| 2 | Bình | 100 | SQL cơ bản | Minh |
| 1 | An | 200 | Cơ sở dữ liệu | Lan |

Ở đây:

- `student_name` phụ thuộc vào `student_id`.
- `course_title` thuộc khóa học, có thể dùng chung cho nhiều lần mở lớp.
- `instructor_name` thuộc thực thể giảng viên, không phải bản thân lượt đăng ký.

Lưu lặp các thông tin này làm tăng nguy cơ:

1. **Bất thường cập nhật:** đổi tên giảng viên nhưng chỉ sửa một số hàng.
2. **Bất thường chèn:** muốn mở lớp mới trước khi có học viên có thể phải tạo hàng đăng ký giả.
3. **Bất thường xóa:** xóa đăng ký cuối cùng có thể làm mất thông tin khóa học/lớp.

Tách thành bảng theo thực thể và liên kết bằng khóa giúp giảm các bất thường ấy. Đây là trực giác của **chuẩn hóa**, sau đó có thể kiểm tra cụ thể các dạng chuẩn (1NF, 2NF, 3NF và cao hơn) dựa trên phụ thuộc hàm.

### Đừng áp dụng “không bao giờ được sao chép” một cách máy móc

Có dữ liệu cần **chụp tại thời điểm giao dịch**: giá bán trong dòng đơn hàng, tên sản phẩm hiển thị trên hóa đơn, địa chỉ giao hàng đã xác nhận. Nếu chỉ `JOIN` tới thông tin hiện tại và thông tin ấy thay đổi, lịch sử có thể không còn chính xác.

Quy tắc quan trọng là: **dữ liệu lặp có phải cùng một sự thật cần đồng bộ, hay là hai sự thật ở hai thời điểm khác nhau?** Việc lưu ảnh chụp theo thời điểm có thể là yêu cầu nghiệp vụ hợp lý, miễn được ghi rõ.

## 20. Thiết kế khóa ngoại và trường hợp nhiều tổ chức (multi-tenant)

Một ứng dụng chỉ phục vụ một trung tâm có thể dùng `course.code` duy nhất toàn bảng. Khi mở rộng phục vụ nhiều trung tâm, mỗi trung tâm có thể dùng mã `SQL101` của riêng mình.

Khi ấy cần xét mô hình:

```sql
-- Minh họa một thiết kế theo tổ chức.
UNIQUE (organization_id, code)
```

Nghĩa là mã duy nhất **trong mỗi tổ chức**, không phải trên toàn bộ hệ thống.

Nếu bảng con chứa cả `organization_id` lẫn `course_id`, chỉ dùng FK trên `course_id` có thể cho phép hàng con “mang tổ chức A” nhưng lại trỏ tới khóa học của tổ chức B. Một **FK ghép** đến khóa đủ điều kiện của bảng cha có thể bảo vệ đúng phạm vi:

```sql
FOREIGN KEY (organization_id, course_id)
    REFERENCES courses (organization_id, course_id)
```

Để câu lệnh hợp lệ, bảng cha phải có khóa chính/khóa duy nhất phù hợp trên các cột được tham chiếu theo yêu cầu của DBMS.

**Phân biệt:** khóa ngoại ghép bảo vệ **tính nhất quán tham chiếu**; kiểm tra quyền theo tenant vẫn cần cơ chế phân quyền đáng tin, có thể kết hợp row-level security nếu DBMS hỗ trợ và cấu hình phù hợp.

## 21. Chỉ mục và truy vấn: hệ quả của cách chọn khóa và cột

Chuyển từ ERD sang bảng không dừng ở DDL. Cần biết ứng dụng sẽ truy vấn dữ liệu thế nào.

Một số truy vấn điển hình:

- Tìm học viên theo email.
- Tìm các lớp mở của khóa `SQL101`.
- Liệt kê đăng ký của một học viên.
- Đếm số người `active` trong một lớp.
- Lấy những lớp mở sau một mốc thời gian.

Trong PostgreSQL, khai báo `PRIMARY KEY` và `UNIQUE` thường dẫn tới cấu trúc chỉ mục phục vụ ràng buộc. Tuy nhiên, **khóa ngoại ở bảng con không mặc nhiên luôn được tự tạo chỉ mục theo mọi DBMS**. Đối với truy vấn liệt kê lớp theo `course_id`, có thể cân nhắc:

```sql
CREATE INDEX idx_class_offerings_course_id
    ON class_offerings(course_id);
```

Với PK `(student_id, offering_id)`, chỉ mục theo thứ tự khóa này thường hữu ích khi truy vấn từ **một học viên** sang các lớp. Truy vấn từ **một lớp** tìm tất cả học viên có thể cần một chỉ mục riêng:

```sql
CREATE INDEX idx_enrollments_offering_status
    ON enrollments(offering_id, status);
```

Các chỉ mục trên là **lựa chọn cần đo**, không phải “bắt buộc” trong mọi ứng dụng. Chỉ mục có chi phí lưu trữ, ghi và bảo trì. Sau khi có dữ liệu và truy vấn đại diện, dùng `EXPLAIN`/công cụ tương đương để xem kế hoạch thực thi.

**Một số ràng buộc đảm bảo tính đúng, còn chỉ mục chủ yếu hỗ trợ hiệu năng.** Không nên đổi cấu trúc nghiệp vụ sai thành cấu trúc “chạy nhanh” mà thiếu kiểm tra toàn vẹn.

## 22. Những lỗi thường gặp khi chuyển ERD thành bảng

| Thiết kế dễ sai | Hậu quả | Cách sửa theo nguyên tắc |
| --- | --- | --- |
| Dùng một bảng `courses` cho cả khóa học và từng lần mở lớp. | Không biểu diễn được nhiều đợt mở với lịch/giảng viên/chỉ tiêu riêng. | Tách `courses` và `class_offerings` khi nghiệp vụ phân biệt hai đối tượng. |
| Đưa nhiều số điện thoại vào một chuỗi hoặc tạo `phone1`, `phone2`, `phone3`. | Khó thêm số thứ tư, kiểm tra từng số hoặc tìm kiếm. | Dùng bảng `student_phones` nếu nghiệp vụ có nhiều giá trị. |
| Đặt `UNIQUE(course_id)` ở lớp mở khi một khóa có thể mở nhiều lớp. | Chặn dữ liệu 1–N hợp lệ. | FK ở phía N; chỉ đặt `UNIQUE` nếu quan hệ thật sự 1–1. |
| Bỏ bảng liên kết cho quan hệ N–N. | Phải lưu danh sách ID trong một cột hoặc mất thông tin đăng ký. | Tạo `enrollments` với FK đến hai phía và thuộc tính quan hệ. |
| Đặt PK ghép cố định nhưng nghiệp vụ cần nhiều lần đăng ký lại. | Không lưu được lịch sử nhiều sự kiện. | Dùng khóa riêng/lược đồ lịch sử và ràng buộc cho trạng thái hiện hành. |
| Lưu số chỗ còn lại nhưng không có cơ chế giữ đồng bộ. | Giá trị sai khi đăng ký/hủy đồng thời. | Tính từ dữ liệu nguồn hoặc quản lý bộ đếm trong giao dịch thích hợp. |
| Dùng họ tên làm khóa chính. | Người trùng tên hoặc đổi tên gây lỗi liên kết. | Chọn ID ổn định; đặt quy tắc duy nhất nghiệp vụ riêng nếu cần. |
| Cho phép FK `NULL` dù liên kết bắt buộc. | Lớp mở không có khóa học, đăng ký không có học viên. | Kết hợp FK với `NOT NULL`. |
| Chỉ kiểm tra tính duy nhất ở giao diện trước khi chèn. | Hai yêu cầu đồng thời vẫn có thể tạo trùng. | Đặt PK/`UNIQUE` ở DBMS và xử lý lỗi tranh chấp. |
| Gộp nhiều vai trò của một người vào những bản ghi không liên hệ. | Dễ có hai hồ sơ trùng cùng một người. | Xem xét thực thể cha–con hoặc bảng vai trò nếu cần chung danh tính. |
| Quên yêu cầu lịch sử của thuộc tính. | Không thể tái tạo trạng thái ở thời điểm trước. | Thiết kế event/history/snapshot theo nghiệp vụ. |
| Chọn kiểu `FLOAT` để tính tiền. | Sai số biểu diễn nhị phân có thể gây lệch tổng. | Dùng `DECIMAL`/`NUMERIC` và quy tắc làm tròn rõ ràng. |
| Coi `CHECK` trên `capacity` đã chặn được quá số đăng ký. | Quy tắc liên hàng và đồng thời chưa được bảo vệ. | Thiết kế thao tác ghi và giao dịch an toàn. |

## 23. Quy trình chuyển đổi thực thể thành lược đồ quan hệ

Một quy trình thực hành dễ kiểm tra:

1. **Đọc kỹ mục tiêu và phạm vi:** bảng đang phục vụ yêu cầu nào? Những gì ngoài phạm vi?
2. **Liệt kê thực thể có định danh:** phân biệt đối tượng, sự kiện và kết quả tính toán.
3. **Viết grain của từng bảng:** mỗi hàng đại diện một học viên, một lớp mở hay một lượt đăng ký?
4. **Phân loại thuộc tính:** đơn trị, phức hợp, đa trị, dẫn xuất, tùy chọn.
5. **Chọn cột và kiểu:** chọn theo ý nghĩa dữ liệu, độ chính xác, quy tắc `NULL` và phạm vi giá trị.
6. **Chọn khóa chính/khóa ứng viên:** kiểm tra có thể thay đổi hoặc trùng không.
7. **Chuyển liên kết theo bội số:** 1–N → FK phía N; N–N → bảng liên kết; 1–1 → FK duy nhất/PK–FK khi phù hợp.
8. **Đặt các ràng buộc:** `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY` và chính sách xóa.
9. **Xử lý đặc biệt:** liên kết đệ quy, thực thể yếu, kế thừa, nhiều vai trò và yêu cầu lịch sử.
10. **Kiểm tra chuẩn hóa:** thông tin có bị sao chép dẫn đến bất thường cập nhật không?
11. **Kiểm tra nghiệp vụ liên hàng:** giới hạn số chỗ, trạng thái chuyển đổi và truy cập đồng thời.
12. **Viết SQL thử:** tạo dữ liệu mẫu, thực hiện `JOIN`, đếm, lọc và kiểm tra ràng buộc.
13. **Xem xét chỉ mục và quyền truy cập:** tối ưu theo truy vấn thực, bảo vệ phạm vi dữ liệu.
14. **Truy vết lại ERD:** mỗi yêu cầu quan trọng phải có nơi lưu và quy tắc kiểm tra tương ứng.

### Bảng kiểm trước khi chốt thiết kế

- [ ] Mỗi bảng có **ý nghĩa một hàng** được mô tả rõ.
- [ ] Mỗi thực thể có **khóa chính ổn định** hoặc phương án định danh rõ ràng.
- [ ] Không nhồi **nhiều giá trị độc lập** vào một cột chỉ vì tiện nhập.
- [ ] Thuộc tính **dẫn xuất** được tính hoặc có cơ chế đồng bộ khi lưu.
- [ ] Liên kết 1–N đặt FK đúng phía và có `NOT NULL` nếu bắt buộc.
- [ ] Liên kết N–N có bảng liên kết và khóa phù hợp với **vòng đời** của mối quan hệ.
- [ ] Quy tắc duy nhất ghi rõ **phạm vi** và xử lý chữ hoa–thường/`NULL`.
- [ ] Ràng buộc FK phản ánh đúng thực thể và đúng tenant nếu có nhiều tổ chức.
- [ ] Dữ liệu lịch sử và chính sách xóa được thảo luận.
- [ ] Có kiểm thử **trường hợp trùng, dữ liệu thiếu, tham chiếu sai, đồng thời**.
- [ ] Lược đồ được kiểm tra trên DBMS thực tế, không dựa vào cú pháp của sản phẩm khác.

## 24. Bài tập tự kiểm tra

**Bài 1 — Thuộc tính phức hợp.** Một khách hàng có địa chỉ gồm số nhà, đường, thành phố và quốc gia. Khi nào nên tách thành cột?

**Gợi ý:** Khi cần truy vấn/lọc, xác thực hoặc quản lý riêng các thành phần. Nếu một khách có **nhiều địa chỉ**, có thể cần bảng con riêng thay vì chỉ tách cột của một địa chỉ.

**Bài 2 — Thuộc tính đa trị.** Mỗi học viên được phép nhập tối đa năm số điện thoại. Có nên tạo `phone_1` đến `phone_5` không?

**Gợi ý:** Thường nên dùng bảng con với FK đến học viên. Giới hạn năm số là quy tắc nghiệp vụ cần cơ chế kiểm tra thích hợp, không nhất thiết phải biến thành năm cột cố định.

**Bài 3 — Thuộc tính dẫn xuất.** Lớp mở có `capacity = 20` và 17 đăng ký `active`. `remaining_seats` bằng mấy và có cần lưu thành cột không?

**Gợi ý:** Bằng **3** theo quy tắc ví dụ. Có thể tính từ dữ liệu gốc; nếu lưu bộ đếm vì hiệu năng thì phải đồng bộ an toàn với thao tác đăng ký/hủy.

**Bài 4 — Quan hệ 1–N.** Một khoa có nhiều giảng viên; mỗi giảng viên thuộc một khoa. FK nên nằm ở đâu?

**Gợi ý:** Ở bảng `instructors` phía **N**, ví dụ `department_id NOT NULL REFERENCES departments(department_id)` nếu mọi giảng viên phải thuộc một khoa.

**Bài 5 — Quan hệ N–N.** Học viên có thể học nhiều lớp và một lớp có nhiều học viên. Nên dùng cột `class_ids = '1,2,3'` trong `students` không?

**Gợi ý:** Không nên trong thiết kế quan hệ chuẩn. Dùng `enrollments` với hai FK và thuộc tính như `status`, `enrolled_at`.

**Bài 6 — Quan hệ 1–1.** Mỗi học viên có tối đa một hồ sơ bổ sung, nhưng có thể chưa tạo hồ sơ. Làm sao ngăn hai hồ sơ cho một học viên?

**Gợi ý:** Dùng `student_profiles.student_id` làm PK đồng thời là FK, hoặc FK `UNIQUE NOT NULL`. Cấu trúc đó không bắt buộc mọi học viên phải có hồ sơ.

**Bài 7 — Thực thể yếu.** Trong mỗi đơn hàng, `line_no` bắt đầu từ 1. Hai đơn khác nhau có cùng `line_no = 1` được không?

**Gợi ý:** **Được.** Khóa phù hợp là `(order_id, line_no)` nếu số dòng chỉ duy nhất trong từng đơn.

**Bài 8 — Khóa và lịch sử.** Học viên hủy rồi đăng ký lại cùng một lớp; hệ thống phải giữ cả hai lần. `PRIMARY KEY(student_id, offering_id)` còn đủ không?

**Gợi ý:** **Không**, nếu mỗi lần là một bản ghi độc lập. Cần một ID riêng cho lượt đăng ký hoặc mô hình sự kiện/lịch sử, cùng quy tắc ngăn hai lượt đang hiệu lực đồng thời.

**Bài 9 — SQL và `NULL`.** Cột `capacity` khai báo `CHECK (capacity > 0)` nhưng không có `NOT NULL`. Liệu có thể chèn `NULL` không?

**Gợi ý:** Trong SQL thông thường, **có thể**. `CHECK` thường chỉ loại điều kiện `FALSE`; phép so sánh với `NULL` là `UNKNOWN`. Cần `NOT NULL` nếu bắt buộc có giá trị.

**Bài 10 — Mô hình hóa sự kiện.** Hệ thống cần biết ai đã đổi giảng viên phụ trách và thời điểm đổi. Chỉ một cột `instructor_id` hiện tại có đủ không?

**Gợi ý:** Chưa đủ để tái tạo **lịch sử thay đổi**. Cần thêm mô hình phân công theo thời gian hoặc bảng sự kiện/audit với người thực hiện và thời điểm, tùy yêu cầu.

**Bài 11 — Kiểm tra liên kết sai tổ chức.** Bảng `class_offerings` mang `organization_id = 10` nhưng `course_id` thuộc tổ chức 20. FK chỉ trên `course_id` có phát hiện sai phạm vi tổ chức không?

**Gợi ý:** Không, nếu `course_id` tồn tại. Có thể cần FK ghép theo `(organization_id, course_id)` đến một khóa phù hợp ở bảng cha, kết hợp phân quyền tenant.

**Bài 12 — Đúng SQL nhưng sai nghiệp vụ.** Một lớp có `capacity = 1`. Hai yêu cầu đồng thời cùng đếm 0 đăng ký rồi chèn thành công. Thêm `CHECK(capacity > 0)` đã đủ chưa?

**Gợi ý:** **Chưa.** Cần cơ chế kiểm soát đồng thời/giao dịch bảo đảm số đăng ký hợp lệ không vượt giới hạn. `CHECK` một hàng không kiểm soát số hàng ở bảng `enrollments`.

---

**Ghi nhớ:** Chuyển ERD thành lược đồ quan hệ là chuyển **ý nghĩa nghiệp vụ** thành **cấu trúc bảng và ràng buộc kiểm tra được**. Thực thể thường thành bảng; thuộc tính đơn trị thành cột; thuộc tính đa trị cần các hàng riêng; liên kết 1–N thành FK phía N, còn N–N thành bảng liên kết. Nhưng **khóa, giá trị `NULL`, lịch sử, bội số, quy tắc duy nhất và đồng thời** phải được quyết định theo hành vi thực của hệ thống. Một thiết kế tốt vừa giúp ghi dữ liệu đúng, vừa giúp truy vấn và phát triển chức năng về sau mà không phá vỡ ý nghĩa đã thống nhất.
