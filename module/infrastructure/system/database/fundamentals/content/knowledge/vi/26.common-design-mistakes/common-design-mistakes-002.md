# Thiết kế một bảng quá rộng hoặc tách bảng thiếu căn cứ

Khi thiết kế cơ sở dữ liệu cho hệ thống quản lý khóa học, một bảng học viên có thể bắt đầu với mã học viên, họ tên và email. Sau đó, yêu cầu mới liên tục xuất hiện: ảnh đại diện, địa chỉ, thông tin liên hệ khẩn cấp, tùy chọn thông báo, hồ sơ thanh toán, giấy tờ xác minh, ghi chú hỗ trợ và lịch sử hoạt động. Nếu mọi thuộc tính đều được thêm vào cùng một bảng, bảng có thể trở nên rộng, khó quản lý và chứa nhiều cột ít khi được sử dụng. Nhưng nếu tách mỗi vài cột thành một bảng riêng mà không có lý do nghiệp vụ hoặc truy cập rõ ràng, truy vấn lại phải JOIN nhiều hơn và ứng dụng phải điều phối nhiều thao tác hơn.

**Ranh giới bảng cần phản ánh mô hình nghiệp vụ, phụ thuộc dữ liệu và cách hệ thống sử dụng dữ liệu.** Một bảng rộng không mặc nhiên sai; một thiết kế nhiều bảng cũng không mặc nhiên tốt. Quyết định nên dựa trên thực thể, quan hệ, tính tùy chọn, vòng đời, quyền truy cập, kích thước dữ liệu và mẫu truy vấn đã quan sát.

Bài học thuộc chương **Lỗi thiết kế thường gặp** của module **DATABASE_FUNDAMENTALS**. Nội dung dùng ví dụ SQL quan hệ và PostgreSQL để minh họa. Mục tiêu là nhận diện hai thái cực: dồn mọi thứ vào một bảng quá rộng và chia bảng tùy tiện thiếu căn cứ; từ đó chọn cấu trúc cân bằng giữa tính đúng đắn, khả năng bảo trì và hiệu năng.

Sau bài học, bạn có thể:

- Nhận diện dấu hiệu của một bảng quá rộng và hiểu vì sao số lượng cột đơn thuần chưa đủ kết luận.
- Phân biệt tách bảng theo thực thể, quan hệ, chiều dọc và chiều ngang.
- Dùng phụ thuộc hàm, khóa và lực lượng quan hệ để xác định ranh giới dữ liệu.
- Đánh giá cột tùy chọn, nhóm thuộc tính lặp, dữ liệu lớn và dữ liệu nhạy cảm.
- Hiểu chi phí của JOIN, đồng bộ ghi, chỉ mục và truy vấn nhiều bảng.
- Nhận diện lạm dụng JSON, mô hình EAV và chuẩn hóa quá mức.
- Thiết kế bảng chính, bảng hồ sơ, bảng con và bảng liên kết phù hợp.
- Đưa ra quyết định dựa trên truy vấn thực tế và phép đo thay vì cảm tính.

## 1. Hai thái cực trong thiết kế bảng

### 1.1. Dồn tất cả vào một bảng

Một bảng có thể chứa thông tin định danh, thông tin liên hệ, tùy chọn, dữ liệu thanh toán và các thuộc tính hiếm khi sử dụng:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(320) NOT NULL,
    phone VARCHAR(30),
    birth_date DATE,
    street_address TEXT,
    city VARCHAR(100),
    emergency_contact_name VARCHAR(200),
    emergency_contact_phone VARCHAR(30),
    avatar_data BYTEA,
    notification_email BOOLEAN,
    notification_sms BOOLEAN,
    payment_provider VARCHAR(50),
    payment_customer_ref VARCHAR(200),
    identity_document_data BYTEA,
    support_notes TEXT,
    marketing_segment VARCHAR(100),
    legacy_code VARCHAR(100)
);
```

Bảng này có thể hợp lệ ở giai đoạn đầu, nhưng nếu tiếp tục mở rộng mà không có quy tắc, các vấn đề có thể xuất hiện:

- Nhiều cột chỉ được một phần nhỏ hàng sử dụng.
- Nhóm thuộc tính thuộc các quy trình và quyền truy cập khác nhau bị trộn lẫn.
- Dữ liệu lớn làm tăng chi phí đọc hoặc cập nhật khi truy vấn không cần chúng.
- Thay đổi một nhóm dữ liệu có thể kéo theo migration, quyền và kiểm thử của cả bảng.
- Quan hệ một-nhiều có thể bị biểu diễn bằng các cột lặp như phone_1, phone_2, phone_3.
- Khó xác định đâu là nguồn sự thật khi nhiều dịch vụ cập nhật các nhóm cột khác nhau.

Điều này không có nghĩa mọi bảng có nhiều cột đều phải tách. Nếu các cột cùng mô tả một thực thể, thường được truy cập cùng nhau và có cùng vòng đời, giữ chúng trong một bảng có thể đơn giản và hiệu quả.

### 1.2. Chia bảng tùy tiện

Một thiết kế khác tách bảng theo số lượng cột hoặc theo cảm giác muốn “nhỏ gọn”:

```sql
CREATE TABLE student_names (
    student_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL
);

CREATE TABLE student_emails (
    student_id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL
);

CREATE TABLE student_phones (
    student_id BIGINT PRIMARY KEY,
    phone VARCHAR(30)
);

CREATE TABLE student_birthdays (
    student_id BIGINT PRIMARY KEY,
    birth_date DATE
);
```

Nếu các thuộc tính luôn được đọc cùng nhau, mỗi request có thể cần JOIN nhiều bảng. Ứng dụng cũng phải xử lý nhiều thao tác ghi và đảm bảo chúng nằm trong cùng transaction khi cần tính nguyên tử.

Tách bảng không dựa trên ranh giới nghiệp vụ còn gây khó khăn:

- Một học viên có thể không có hàng tương ứng ở một bảng phụ; truy vấn phải xử lý trường hợp thiếu hàng.
- Một thay đổi tên có thể đòi hỏi kiểm tra nhiều luồng và nhiều bảng.
- Khóa ngoại, quyền và migration tăng lên.
- Câu truy vấn đơn giản trở nên dài và dễ sai.
- Các bảng một-một có thể chỉ là các mảnh cắt tùy ý của cùng một thực thể.

## 2. Bảng rộng có thực sự là vấn đề?

Không có một ngưỡng số cột chung để xác định bảng quá rộng. Một bảng có 80 cột có thể hợp lý nếu chúng mô tả một thực thể ổn định và thường được sử dụng cùng nhau. Một bảng chỉ có 15 cột vẫn có thể thiết kế tệ nếu nó trộn nhiều thực thể, nhiều vòng đời hoặc các nhóm thuộc tính không có quan hệ phụ thuộc phù hợp.

Hãy xem xét các dấu hiệu sau:

| Dấu hiệu | Câu hỏi cần đặt ra |
| --- | --- |
| Nhiều cột NULL ở phần lớn hàng | Cột có thật sự thuộc mọi bản ghi hay là một thực thể tùy chọn? |
| Nhiều nhóm cột độc lập | Các nhóm có vòng đời, quyền sở hữu hoặc người cập nhật khác nhau không? |
| Các cột lặp theo số thứ tự | Đây có phải quan hệ một-nhiều đang bị ép vào một hàng? |
| Cột lớn ít khi đọc | Có nên tách dữ liệu lớn hoặc dữ liệu ít truy cập? |
| Một bảng có nhiều quy trình cập nhật | Có nhiều aggregate hoặc ranh giới nghiệp vụ bị trộn lẫn? |
| Câu truy vấn thường chỉ dùng một nhóm nhỏ | Có thể cải thiện bằng projection, index hoặc vertical partition? |
| Mỗi thay đổi nhỏ làm ảnh hưởng nhiều module | Schema đang có mức ghép nối quá cao? |
| Các cột có quyền truy cập khác nhau | Có cần tách để kiểm soát quyền và dữ liệu nhạy cảm? |

Một dấu hiệu đơn lẻ không đủ để quyết định. Ví dụ, cột tùy chọn không nhất thiết phải tách; NULL có thể là cách biểu diễn đúng cho thuộc tính thực sự tùy chọn. Cần xem xét cả ngữ nghĩa và mẫu sử dụng.

## 3. Bắt đầu từ thực thể và phụ thuộc hàm

Một bảng quan hệ thường mô tả một loại thực thể hoặc một quan hệ có ý nghĩa nghiệp vụ. Mỗi hàng biểu diễn một trường hợp, khóa xác định hàng và các thuộc tính phụ thuộc vào khóa theo quy tắc dữ liệu.

Ví dụ:

- student_id xác định một học viên.
- course_id xác định một khóa học.
- enrollment_id xác định một lượt đăng ký.
- Một học viên có thể có nhiều lượt đăng ký.
- Một lượt đăng ký thuộc về một học viên và một khóa học.

**Phụ thuộc hàm (functional dependency)** X → Y có nghĩa là giá trị X xác định duy nhất giá trị Y trong quan hệ đang xét.

Nếu student_id xác định full_name và email, có thể viết:

```text
student_id → full_name, email
```

Nếu enrollment_id xác định student_id, course_id và enrolled_at:

```text
enrollment_id → student_id, course_id, enrolled_at
```

Các phụ thuộc này giúp xác định thuộc tính nào thuộc thực thể nào. Nếu đưa course_title vào bảng enrollment và course_title phụ thuộc vào course_id chứ không phụ thuộc trực tiếp vào enrollment_id, dữ liệu tên khóa học có thể bị lặp ở nhiều lượt đăng ký. Đây là dấu hiệu cần xem lại mô hình.

### Đặt câu hỏi trước khi tách

1. Khóa nào xác định nhóm cột này?
2. Các cột có mô tả cùng một đối tượng trong thế giới nghiệp vụ không?
3. Chúng có cùng vòng đời không?
4. Chúng có được tạo, cập nhật và xóa cùng nhau không?
5. Chúng có cùng chính sách quyền và lưu giữ không?
6. Truy vấn phổ biến có thường cần chúng cùng nhau không?

Nếu các câu trả lời cho thấy một nhóm cột có danh tính, vòng đời hoặc quan hệ riêng, tách bảng có cơ sở hơn.

## 4. Tách bảng theo thực thể khác với tách bảng theo chiều dọc

Hai cách tách này có thể tạo ra kết quả SQL giống nhau nhưng mục tiêu khác nhau.

### Tách theo thực thể hoặc quan hệ

Tách khi dữ liệu đại diện cho đối tượng hoặc quan hệ riêng:

- Student và Enrollment.
- Course và Lesson.
- Student và EmergencyContact.
- Student và PaymentMethod.
- Course và Instructor thông qua bảng liên kết.

Mỗi bảng có khóa và quy tắc nghiệp vụ riêng.

### Tách theo chiều dọc (vertical partitioning)

Tách một tập cột của cùng một thực thể thành nhiều bảng, thường dùng chung khóa chính:

- Bảng chính giữ thuộc tính thường xuyên truy cập.
- Bảng phụ giữ dữ liệu lớn, ít truy cập hoặc nhạy cảm.
- Hai bảng liên kết một-một qua cùng khóa.

Ví dụ:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(320) NOT NULL UNIQUE
);

CREATE TABLE student_private_profiles (
    student_id BIGINT PRIMARY KEY
        REFERENCES students(student_id),
    birth_date DATE,
    identity_document_ref VARCHAR(200),
    emergency_contact_name VARCHAR(200),
    emergency_contact_phone VARCHAR(30)
);
```

Tách theo chiều dọc có thể giúp giới hạn quyền hoặc tránh đọc các cột ít dùng trong đường truy vấn chính. Tuy nhiên, nếu mọi truy vấn đều cần cả hai bảng, chi phí JOIN và quản lý có thể lớn hơn lợi ích.

## 5. Tách theo chiều ngang không phải là tách cột

**Horizontal partitioning** chia các hàng của cùng một bảng thành các phần theo một tiêu chí như thời gian, khu vực hoặc giá trị khóa. Các phần vẫn có cùng cấu trúc cột.

Ví dụ bảng audit_events có thể được partition theo tháng:

```sql
CREATE TABLE audit_events (
    event_id BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB
) PARTITION BY RANGE (occurred_at);
```

Đây là phân vùng theo hàng, không phải tách một bảng rộng thành các bảng nhỏ theo nhóm cột.

Partitioning thường nhằm quản lý dữ liệu lớn, pruning truy vấn, retention và bảo trì. Nó không tự giải quyết mô hình thực thể sai hoặc phụ thuộc hàm không phù hợp.

## 6. Khi nào nên giữ các cột trong cùng một bảng?

Giữ cùng bảng thường phù hợp khi:

- Các cột cùng mô tả một thực thể.
- Chúng được tạo và cập nhật cùng nhau.
- Chúng có cùng vòng đời và quy tắc lưu giữ.
- Hầu hết truy vấn nghiệp vụ cần chúng cùng nhau.
- Chúng có cùng mức nhạy cảm và quyền truy cập.
- Tách ra sẽ tạo quan hệ một-một không có lợi ích rõ.
- Kích thước hàng và hiệu năng vẫn đáp ứng yêu cầu.

Ví dụ bảng courses:

```sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    course_code VARCHAR(30) NOT NULL UNIQUE,
    title VARCHAR(250) NOT NULL,
    description TEXT,
    duration_minutes INTEGER NOT NULL,
    is_published BOOLEAN NOT NULL DEFAULT FALSE
);
```

Các cột trên đều mô tả một khóa học. Nếu ứng dụng thường hiển thị mã, tên, mô tả và thời lượng cùng nhau, giữ trong một bảng là hợp lý.

Không nên tách course_code, title và duration_minutes thành ba bảng riêng chỉ để giảm số cột.

## 7. Khi nào nên tách thành bảng riêng?

Tách bảng có cơ sở khi một hoặc nhiều điều kiện sau đúng:

### 7.1. Đó là thực thể riêng

Một học viên có nhiều địa chỉ liên hệ. Mỗi địa chỉ có thể có loại, trạng thái xác minh và thời điểm cập nhật riêng. Đây là một quan hệ một-nhiều, nên dùng bảng con:

```sql
CREATE TABLE student_contacts (
    contact_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL
        REFERENCES students(student_id),
    contact_type VARCHAR(30) NOT NULL,
    contact_value VARCHAR(320) NOT NULL,
    is_verified BOOLEAN NOT NULL DEFAULT FALSE
);
```

Không nên thêm phone_1, phone_2, phone_3 vào bảng students nếu số liên hệ có thể thay đổi.

### 7.2. Dữ liệu có vòng đời riêng

Một payment_method có thể được thêm, xác minh, vô hiệu hóa hoặc xóa độc lập với học viên. Nó có danh tính và trạng thái riêng, nên không chỉ là vài cột của student.

### 7.3. Dữ liệu có quyền truy cập khác nhau

Thông tin định danh hoặc dữ liệu nhạy cảm có thể cần role và audit riêng. Tách bảng giúp cấp quyền trên đối tượng rõ ràng hơn, dù phải kiểm tra quyền join, view và các đường truy cập khác.

### 7.4. Dữ liệu lớn hoặc ít được truy cập

Ảnh, tài liệu hoặc payload lớn có thể được lưu ngoài database và chỉ giữ URI/object key, checksum, kích thước và metadata trong bảng. Nếu vẫn lưu trong database, có thể tách nhóm cột lớn khỏi bảng thường xuyên đọc.

### 7.5. Nhóm thuộc tính có quy tắc riêng

Một nhóm cột có thể có constraint, validation và quy trình cập nhật riêng. Tách bảng giúp thể hiện ranh giới đó bằng khóa, ràng buộc và quyền.

Tuy nhiên, “khác module ứng dụng” không tự động có nghĩa phải khác bảng. Ranh giới cần dựa vào dữ liệu và giao dịch, không chỉ dựa vào cách chia thư mục source code.

## 8. Quan hệ một-một, một-nhiều và nhiều-nhiều

Cardinality (lực lượng quan hệ) là căn cứ quan trọng khi quyết định cấu trúc.

### Một-một (1:1)

Mỗi hàng ở A tương ứng tối đa một hàng ở B. Ví dụ một học viên có tối đa một hồ sơ xác minh.

```sql
CREATE TABLE student_verification (
    student_id BIGINT PRIMARY KEY
        REFERENCES students(student_id),
    verified_at TIMESTAMPTZ,
    verification_status VARCHAR(30) NOT NULL
);
```

Khóa chính đồng thời là khóa ngoại đảm bảo mỗi student_id xuất hiện tối đa một lần trong bảng phụ.

Dùng 1:1 khi dữ liệu thực sự có vòng đời, quyền hoặc mẫu truy cập riêng. Nếu bảng phụ luôn có mặt, rất nhỏ và luôn được truy cập cùng bảng chính, có thể giữ chung.

### Một-nhiều (1:N)

Một học viên có nhiều liên hệ hoặc nhiều đăng ký. Đặt khóa ngoại ở phía nhiều:

```sql
CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Không dùng nhiều cột lặp để mô phỏng quan hệ này.

### Nhiều-nhiều (N:N)

Một khóa học có nhiều giảng viên và một giảng viên có thể dạy nhiều khóa. Dùng bảng liên kết:

```sql
CREATE TABLE course_instructors (
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    instructor_id BIGINT NOT NULL REFERENCES instructors(instructor_id),
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (course_id, instructor_id)
);
```

Bảng liên kết có thể chứa thuộc tính của chính quan hệ, như vai trò giảng viên hoặc thời gian phân công.

## 9. Cột tùy chọn và giá trị NULL

Nhiều cột NULL có thể là dấu hiệu bảng đang trộn các loại dữ liệu, nhưng NULL tự nó không phải lỗi thiết kế.

Ví dụ birth_date có thể thực sự chưa biết hoặc không được yêu cầu; cột này vẫn thuộc student nếu nó mô tả học viên và có cùng vòng đời.

Hãy phân biệt:

- **Không áp dụng:** thuộc tính không có ý nghĩa với loại bản ghi đó.
- **Chưa biết:** thuộc tính có ý nghĩa nhưng chưa có giá trị.
- **Chưa cung cấp:** người dùng chưa nhập.
- **Đã xóa hoặc bị ẩn:** dữ liệu từng có nhưng không còn được công bố.
- **Lỗi đồng bộ:** dữ liệu đáng lẽ có nhưng chưa được ghi.

Nếu một cột có nhiều ý nghĩa NULL khác nhau, ứng dụng có thể cần trạng thái rõ ràng hoặc mô hình riêng thay vì chỉ dựa vào NULL.

### Khi nào nhóm cột tùy chọn nên tách?

Giả sử phần lớn học viên không có thông tin doanh nghiệp, nhưng một nhóm học viên doanh nghiệp cần mã số thuế, tên công ty và người đại diện. Nếu các thuộc tính chỉ có ý nghĩa với loại học viên doanh nghiệp, có thể mô hình hóa subtype:

```sql
CREATE TABLE student_business_profiles (
    student_id BIGINT PRIMARY KEY REFERENCES students(student_id),
    company_name VARCHAR(250) NOT NULL,
    tax_code VARCHAR(50) NOT NULL,
    representative_name VARCHAR(200)
);
```

Bảng riêng diễn tả rằng chỉ một số học viên có hồ sơ doanh nghiệp. Nó cũng giúp áp đặt constraint NOT NULL cho các thuộc tính bắt buộc trong subtype.

## 10. Nhóm cột lặp là dấu hiệu cần mô hình hóa quan hệ

Thiết kế như:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    phone_1 VARCHAR(30),
    phone_2 VARCHAR(30),
    phone_3 VARCHAR(30)
);
```

có các giới hạn:

- Số điện thoại bị giới hạn tùy tiện.
- Muốn thêm số thứ tư phải sửa schema và ứng dụng.
- Khó tìm kiếm, xác thực hoặc đánh dấu từng số.
- Khó lưu loại số, thời điểm xác minh và trạng thái.
- Có thể tạo nhiều giá trị NULL.

Thiết kế quan hệ một-nhiều rõ hơn:

```sql
CREATE TABLE student_phones (
    phone_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    phone_number VARCHAR(30) NOT NULL,
    phone_type VARCHAR(20) NOT NULL,
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
    verified_at TIMESTAMPTZ
);
```

Nếu chỉ được phép có một số chính cho mỗi học viên, có thể dùng partial unique index trong PostgreSQL:

```sql
CREATE UNIQUE INDEX one_primary_phone_per_student
ON student_phones(student_id)
WHERE is_primary;
```

Đây là quy tắc ở cấp dữ liệu; không chỉ dựa vào giao diện để ngăn hai số chính.

## 11. Dữ liệu lớn và nhóm cột ít truy cập

Một bảng có thể chứa các thuộc tính lớn như ảnh, nội dung tài liệu, JSON payload hoặc ghi chú dài. Nếu hầu hết truy vấn chỉ cần tên và email, việc luôn tải toàn bộ dữ liệu lớn là không cần thiết.

Có thể lưu nội dung lớn ở object storage, database chỉ lưu tham chiếu:

```sql
CREATE TABLE student_documents (
    document_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    object_key TEXT NOT NULL,
    media_type VARCHAR(100) NOT NULL,
    byte_size BIGINT NOT NULL,
    checksum_sha256 CHAR(64) NOT NULL,
    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Hoặc nếu cần giữ blob trong database, có thể tách bảng để các truy vấn hồ sơ cơ bản không cần lấy blob.

Lợi ích cần cân nhắc:

- Giảm dữ liệu phải truyền cho truy vấn phổ biến.
- Có thể áp dụng quyền riêng cho nội dung nhạy cảm.
- Có thể quản lý retention riêng.
- Có thể giảm áp lực cache cho truy vấn thường xuyên.

Đánh đổi:

- Cần thêm JOIN hoặc một lần truy vấn khác.
- Tính nhất quán giữa metadata và object storage cần được quản lý.
- Cần xử lý file mồ côi hoặc tham chiếu bị hỏng.
- Nếu hầu hết request luôn cần blob, tách có thể không đem lại lợi ích.

### PostgreSQL TOAST

PostgreSQL có cơ chế TOAST để lưu trữ một số giá trị lớn ngoài tuple chính khi cần. Vì vậy, không phải mọi cột TEXT hoặc BYTEA lớn đều làm toàn bộ giá trị nằm trực tiếp trong trang heap. Tuy nhiên, truy vấn vẫn có thể chịu chi phí đọc, giải nén, truyền dữ liệu và quản lý các giá trị lớn. Vertical partition là quyết định mô hình/truy cập, không phải cách duy nhất để xử lý dữ liệu lớn.

## 12. Phụ thuộc hàm và bất thường cập nhật

Một lý do quan trọng để chuẩn hóa là tránh các bất thường khi thêm, sửa hoặc xóa dữ liệu.

Ví dụ bảng đăng ký lưu cả thông tin khóa học:

```sql
CREATE TABLE enrollment_flat (
    enrollment_id BIGINT PRIMARY KEY,
    student_id BIGINT NOT NULL,
    student_name VARCHAR(200) NOT NULL,
    course_id BIGINT NOT NULL,
    course_title VARCHAR(250) NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL
);
```

Nếu course_id xác định course_title, tên khóa học bị lặp ở mọi lượt đăng ký. Khi đổi tên khóa học, phải cập nhật nhiều hàng. Nếu một hàng bị bỏ sót, dữ liệu mâu thuẫn.

Tách thành các thực thể:

```sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    course_title VARCHAR(250) NOT NULL
);

CREATE TABLE enrollments (
    enrollment_id BIGINT PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL
);
```

Tên khóa học được lưu một nơi. Truy vấn cần tên sẽ JOIN theo khóa.

### Tách bảng để xử lý phụ thuộc, không phải để tối thiểu số cột

Chuẩn hóa hướng tới biểu diễn dữ liệu đúng và giảm dư thừa có hại. Không phải mục tiêu làm mỗi bảng chỉ có 2–3 cột.

## 13. Chuẩn hóa quá mức (over-normalization)

Một thiết kế có thể tách quá nhiều bảng nhỏ mà không tạo ra lợi ích tương ứng.

Ví dụ:

- student_first_name và student_last_name ở hai bảng riêng.
- Mỗi thuộc tính boolean được lưu thành một hàng trong bảng thuộc tính.
- Mỗi giá trị cấu hình có một bảng riêng dù không có vòng đời hoặc quan hệ độc lập.
- Các bảng 1:1 được tạo chỉ để giảm số cột, rồi luôn JOIN ở mọi truy vấn.

Hậu quả:

- JOIN nhiều hơn.
- Nhiều khóa ngoại và constraint hơn.
- Ghi một thực thể có thể cần nhiều câu lệnh.
- Transaction phức tạp hơn.
- Khó hiểu mô hình và khó debug.
- Tăng chi phí migration và kiểm thử.
- Có thể làm optimizer khó chọn kế hoạch tốt khi truy vấn kết hợp nhiều bảng.

Không có số JOIN tối đa áp dụng cho mọi hệ thống. Một truy vấn JOIN vài bảng được thiết kế đúng có thể nhanh và dễ bảo trì; một truy vấn ít JOIN vẫn có thể chậm nếu thiếu index hoặc lọc dữ liệu kém.

## 14. Mô hình EAV và khi nào không nên dùng

**EAV (Entity-Attribute-Value)** lưu thuộc tính thành hàng thay vì cột:

```sql
CREATE TABLE student_attributes (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    attribute_name VARCHAR(100) NOT NULL,
    attribute_value TEXT,
    PRIMARY KEY (student_id, attribute_name)
);
```

Ví dụ một học viên có các hàng attribute_name như preferred_language, shirt_size hoặc industry.

Mô hình này linh hoạt khi tập thuộc tính thực sự thay đổi theo cấu hình hoặc do người dùng định nghĩa. Nhưng nếu dùng cho dữ liệu nghiệp vụ cốt lõi, nó có thể gây khó khăn:

- Khó áp đặt kiểu dữ liệu riêng cho từng thuộc tính.
- Khó dùng NOT NULL, CHECK và FOREIGN KEY theo từng trường.
- Truy vấn nhiều thuộc tính cần self-join hoặc pivot.
- Khó tìm kiếm, sắp xếp và tổng hợp theo kiểu dữ liệu.
- Đổi tên thuộc tính có thể ảnh hưởng dữ liệu lịch sử.
- Ràng buộc tính duy nhất và phụ thuộc giữa thuộc tính phức tạp.

Nếu các trường ổn định và được truy vấn thường xuyên, cột quan hệ thông thường thường rõ ràng hơn.

Có thể dùng EAV có giới hạn cho metadata tùy biến, nhưng nên có registry định nghĩa thuộc tính, kiểu dữ liệu, validation và chỉ mục phù hợp. Không dùng EAV để né việc thiết kế schema.

## 15. JSON không phải giải pháp mặc định cho bảng rộng

JSON hoặc JSONB hữu ích cho dữ liệu bán cấu trúc, thuộc tính mở rộng hoặc payload có cấu trúc thay đổi. Nhưng đưa mọi cột tùy chọn vào một cột JSON không tự giải quyết thiết kế.

Ví dụ:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(320) NOT NULL,
    preferences JSONB NOT NULL DEFAULT '{}'::jsonb
);
```

Cách này có thể hợp lý cho tùy chọn giao diện ít được truy vấn quan hệ. Nhưng nếu lưu course_id, trạng thái thanh toán, khóa ngoại hoặc dữ liệu cần constraint quan trọng bên trong JSON, database khó bảo đảm tính toàn vẹn như cột quan hệ.

Hãy dùng JSON khi:

- Cấu trúc có biến thể thực sự.
- Dữ liệu thường được đọc/ghi như một đơn vị.
- Không cần JOIN từng thuộc tính như một thực thể độc lập.
- Có schema validation ở tầng phù hợp.
- Có kế hoạch index cho các truy vấn JSON cần thiết.

Hãy ưu tiên cột quan hệ khi dữ liệu cần khóa ngoại, UNIQUE, CHECK, lọc, JOIN, sắp xếp hoặc báo cáo thường xuyên.

## 16. Tách bảng và tính toàn vẹn dữ liệu

Khi tách bảng, cần giữ các quy tắc bằng constraint thay vì chỉ dựa vào code ứng dụng.

### Primary key và foreign key

```sql
CREATE TABLE student_profiles (
    student_id BIGINT PRIMARY KEY
        REFERENCES students(student_id)
        ON DELETE CASCADE,
    biography TEXT,
    preferred_language VARCHAR(20)
);
```

Khóa chính đảm bảo mỗi học viên có tối đa một profile. Khóa ngoại đảm bảo profile tham chiếu một học viên tồn tại.

Cần cân nhắc hành vi ON DELETE:

- CASCADE xóa dữ liệu con khi xóa cha.
- RESTRICT/NO ACTION ngăn xóa cha khi còn dữ liệu tham chiếu.
- SET NULL giữ hàng con nhưng xóa tham chiếu nếu cột cho phép NULL.

Không chọn CASCADE chỉ để thuận tiện. Xóa một học viên có thể làm mất dữ liệu cần giữ theo chính sách kiểm toán hoặc pháp lý.

### Unique constraint và CHECK

```sql
CREATE TABLE student_preferences (
    student_id BIGINT PRIMARY KEY REFERENCES students(student_id),
    preferred_language VARCHAR(10) NOT NULL,
    weekly_digest BOOLEAN NOT NULL DEFAULT TRUE,
    CHECK (preferred_language <> '')
);
```

Constraint nên nằm gần dữ liệu mà nó bảo vệ. Tách bảng không có nghĩa bỏ các ràng buộc đã có ở mô hình cũ.

## 17. Transaction khi ghi qua nhiều bảng

Khi một thao tác nghiệp vụ cập nhật nhiều bảng, cần xác định chúng có phải thành công cùng nhau không.

Ví dụ tạo học viên và hồ sơ:

```sql
BEGIN;

INSERT INTO students (student_id, full_name, email)
VALUES (1001, 'Nguyen An', 'an@example.test');

INSERT INTO student_profiles (student_id, biography)
VALUES (1001, 'Learner profile');

COMMIT;
```

Nếu câu lệnh thứ hai thất bại, ứng dụng cần rollback để không tạo trạng thái nửa vời nếu nghiệp vụ yêu cầu cả hai bản ghi cùng tồn tại.

Tuy nhiên, không phải mọi dữ liệu liên quan đều phải nằm trong một transaction xuyên suốt. Nếu một nhóm dữ liệu có vòng đời độc lập, có thể tạo sau bằng quy trình riêng và thể hiện trạng thái chưa hoàn tất rõ ràng.

Khi tách bảng, hãy xác định:

- Các thao tác nào phải atomic?
- Có thể cập nhật bất đồng bộ không?
- Có cần outbox/event để đồng bộ dịch vụ khác?
- Nếu một bước thất bại, retry hoặc bù trừ thế nào?
- Ràng buộc nào phải được bảo đảm ngay trong database?

## 18. JOIN có đắt không?

JOIN không tự động là xấu. Hệ quản trị quan hệ được thiết kế để kết hợp dữ liệu theo khóa. Với index phù hợp và cardinality hợp lý, JOIN có thể rất hiệu quả.

Ví dụ:

```sql
SELECT
    s.student_id,
    s.full_name,
    p.preferred_language
FROM students AS s
LEFT JOIN student_preferences AS p
    ON p.student_id = s.student_id
WHERE s.student_id = 1001;
```

Cần đánh giá:

- Số hàng ở mỗi phía.
- Điều kiện JOIN có dùng khóa/index phù hợp không.
- Bộ lọc có chọn lọc không.
- Có trả quá nhiều cột hoặc hàng không.
- Có JOIN lặp lại trong nhiều truy vấn nóng không.
- Optimizer chọn nested loop, hash join hay merge join có phù hợp không.

Đừng tách hoặc gộp bảng chỉ vì nghe nói JOIN chậm. Hãy đo query plan và workload thực tế.

## 19. Truy vấn projection thay vì SELECT *

Một bảng rộng làm SELECT * dễ lấy nhiều dữ liệu hơn nhu cầu.

Ví dụ:

```sql
SELECT *
FROM students
WHERE student_id = 1001;
```

Truy vấn này có thể lấy cả ghi chú dài, dữ liệu hồ sơ hoặc blob dù màn hình chỉ cần tên và email.

Nên chỉ lấy cột cần thiết:

```sql
SELECT student_id, full_name, email
FROM students
WHERE student_id = 1001;
```

Projection rõ ràng giúp:

- Giảm dữ liệu truyền qua mạng.
- Giảm chi phí giải mã và ánh xạ kiểu dữ liệu.
- Tránh vô tình tải dữ liệu nhạy cảm.
- Giảm phụ thuộc vào việc thêm cột mới.
- Có cơ hội dùng covering/index-only access khi DBMS và kế hoạch truy vấn hỗ trợ.

Dù vậy, projection không thay thế việc thiết kế schema đúng. Nếu dữ liệu có vòng đời hoặc quyền riêng, vẫn có thể cần tách bảng.

## 20. Quyền truy cập và dữ liệu nhạy cảm

Một bảng có thể trộn thông tin công khai với thông tin nhạy cảm:

- Tên hiển thị và avatar công khai.
- Ngày sinh, giấy tờ định danh.
- Ghi chú hỗ trợ.
- Thông tin liên hệ khẩn cấp.
- Tham chiếu tới khách hàng thanh toán.

Nếu mọi dịch vụ cần đọc tên học viên đều có quyền đọc toàn bảng, dữ liệu nhạy cảm có thể bị lộ ngoài nhu cầu.

Tách bảng nhạy cảm hoặc dùng view/role có thể giảm phạm vi quyền:

```sql
CREATE VIEW public_student_directory AS
SELECT student_id, full_name
FROM students;
```

Role directory chỉ được cấp quyền SELECT trên view; dịch vụ cần hồ sơ riêng được cấp quyền khác theo chính sách.

Tách bảng không tự bảo đảm an toàn. Phải kiểm tra quyền owner, quyền view, quyền function, role membership và các đường truy cập khác. Với dữ liệu cần lọc theo hàng, có thể cần Row-Level Security hoặc lớp kiểm soát bổ sung.

## 21. Vòng đời và tần suất thay đổi

Các thuộc tính có thể thuộc cùng một thực thể nhưng thay đổi theo nhịp khác nhau.

Ví dụ:

- full_name thay đổi hiếm.
- notification_preferences thay đổi thường xuyên.
- student_activity cập nhật liên tục.
- verification_documents có vòng đời xác minh và lưu giữ riêng.

Nếu các nhóm này được cập nhật bởi các quy trình khác nhau, tách bảng có thể làm rõ quyền sở hữu và tránh các luồng ghi không cần thiết va chạm trên cùng hàng.

Nhưng nếu tách chỉ vì một cột được cập nhật thường xuyên, hãy kiểm tra trước:

- Có thật sự có tranh chấp row lock đáng kể không?
- Có truy vấn nóng bị ảnh hưởng không?
- Tách bảng có làm transaction phức tạp hơn?
- Có phải duy trì đồng bộ các giá trị trùng nhau?
- Có cách giải quyết đơn giản hơn bằng index, batch hoặc điều chỉnh truy vấn?

Một lý do có thể đo được tốt hơn một giả định.

## 22. Tách bảng có thể làm tăng chi phí ghi

Nếu trước đây một UPDATE thay đổi ba cột trong một hàng, sau khi tách thành ba bảng, ứng dụng có thể phải chạy ba UPDATE. Khi nghiệp vụ cần tất cả cùng thành công, chúng phải nằm trong một transaction.

Điều đó có thể làm tăng:

- Số round trip giữa ứng dụng và database.
- Số lần kiểm tra constraint.
- Số khóa và cơ hội deadlock.
- Chi phí quản lý transaction.
- Số index cần cập nhật.
- Độ phức tạp xử lý lỗi và retry.

Ngược lại, tách nhóm cột độc lập có thể giảm tranh chấp trên cùng một hàng hoặc giảm lượng dữ liệu cần đọc. Cần đo cả read path và write path, không tối ưu một chiều.

## 23. Một thiết kế cân bằng cho hệ thống khóa học

Có thể tổ chức schema theo các thực thể và nhóm dữ liệu sau:

```mermaid
erDiagram
    STUDENTS ||--o| STUDENT_PROFILES : has
    STUDENTS ||--o{ STUDENT_PHONES : has
    STUDENTS ||--o{ ENROLLMENTS : makes
    COURSES ||--o{ ENROLLMENTS : receives
    STUDENTS ||--o{ STUDENT_DOCUMENTS : uploads
    COURSES ||--o{ COURSE_INSTRUCTORS : assigned
    INSTRUCTORS ||--o{ COURSE_INSTRUCTORS : teaches
```

Mỗi bảng có mục đích:

| Bảng | Nội dung | Lý do tồn tại |
| --- | --- | --- |
| students | ID, tên, email, trạng thái cơ bản. | Thực thể chính, thường xuyên truy cập. |
| student_profiles | Tiểu sử, ngôn ngữ ưu tiên. | Nhóm thuộc tính tùy chọn, có thể có vòng đời riêng. |
| student_phones | Nhiều số liên hệ, loại và xác minh. | Quan hệ một-nhiều. |
| student_documents | Metadata và tham chiếu tài liệu. | Nhiều tài liệu, quyền/retention riêng. |
| courses | Mã, tên và thuộc tính khóa học. | Thực thể khóa học. |
| enrollments | Quan hệ học viên-khóa học và trạng thái đăng ký. | Quan hệ có thuộc tính riêng. |
| course_instructors | Phân công giảng viên. | Quan hệ nhiều-nhiều có thể có thuộc tính riêng. |

Không nhất thiết mọi hệ thống phải có đúng các bảng này. Nếu hồ sơ rất nhỏ, luôn đọc cùng student và không có yêu cầu quyền/lifecycle riêng, giữ chung có thể hợp lý. Mô hình là điểm xuất phát để thảo luận, không phải khuôn cứng.

## 24. Quy trình quyết định có nên tách bảng

Trước khi tạo bảng mới, hãy trả lời theo trình tự:

1. **Xác định ý nghĩa:** nhóm cột đang mô tả cùng một thực thể hay một thực thể khác?
2. **Xác định khóa:** thuộc tính phụ thuộc vào khóa nào?
3. **Xác định cardinality:** một-một, một-nhiều hay nhiều-nhiều?
4. **Xem tính tùy chọn:** cột có thực sự không áp dụng với nhiều hàng hay chỉ chưa được nhập?
5. **Xem vòng đời:** nhóm dữ liệu có được tạo, cập nhật, lưu giữ hoặc xóa độc lập không?
6. **Xem quyền:** nhóm dữ liệu có chính sách truy cập khác không?
7. **Xem kích thước:** có cột lớn hoặc ít truy cập cần tách không?
8. **Xem truy vấn:** các cột được đọc cùng nhau hay ở các đường truy cập khác nhau?
9. **Đo hiệu năng:** JOIN, row width, I/O, cache và lock có tạo vấn đề thực tế không?
10. **Đánh giá chi phí:** thêm bảng làm tăng bao nhiêu thao tác, constraint, index và độ phức tạp?
11. **Chọn thiết kế:** giữ chung, tách theo thực thể, vertical partition hoặc horizontal partition.
12. **Kiểm tra tính toàn vẹn:** khóa, FK, UNIQUE, CHECK và transaction có bảo đảm quy tắc nghiệp vụ không?

### Bảng quyết định nhanh

| Tình huống | Hướng thiết kế nên xem xét |
| --- | --- |
| Các cột cùng mô tả một thực thể và thường được đọc cùng nhau | Giữ chung một bảng. |
| Một đối tượng có nhiều giá trị cùng loại | Tạo bảng con một-nhiều. |
| Hai loại thực thể có quan hệ nhiều-nhiều | Tạo bảng liên kết. |
| Một nhóm cột tùy chọn có vòng đời/quyền riêng | Cân nhắc bảng phụ 1:1 hoặc subtype. |
| Cột lớn, ít truy cập | Cân nhắc lưu ngoài DB hoặc vertical partition. |
| Dữ liệu có cấu trúc thay đổi và ít quan hệ | Cân nhắc JSON/metadata có kiểm soát. |
| Chỉ muốn giảm số cột mà không có lý do khác | Chưa đủ căn cứ để tách. |
| Chỉ muốn tránh JOIN bằng cách lặp dữ liệu | Đánh giá nguy cơ dư thừa và bất thường cập nhật trước. |

## 25. Kiểm thử và đánh giá sau khi thay đổi mô hình

Sau khi tách hoặc gộp bảng, kiểm thử cả tính đúng và chi phí vận hành.

### Kiểm thử dữ liệu

- Số lượng thực thể trước và sau có khớp không?
- Có hàng mồ côi do thiếu FK không?
- Có bản ghi bị nhân đôi khi chuyển đổi không?
- NULL có được diễn giải đúng không?
- Giá trị mặc định và constraint có giữ nguyên ý nghĩa không?
- Có dữ liệu bị cắt hoặc mất precision không?

### Kiểm thử truy vấn

- Query plan trước/sau.
- Thời gian truy vấn theo percentile.
- Số hàng đọc và số hàng trả về.
- Số lần JOIN và loại join.
- Buffer hit/read, I/O và dung lượng truyền.
- Index có được dùng hợp lý không?

### Kiểm thử ghi và vận hành

- Transaction có tăng thời gian không?
- Có deadlock hoặc lock wait mới không?
- Ứng dụng có xử lý lỗi giữa nhiều câu lệnh không?
- Migration và backfill có thể chạy lại an toàn không?
- Quyền truy cập có đúng sau khi tách bảng không?
- Báo cáo, ETL và job nền đã được cập nhật chưa?

Đừng kết luận thiết kế tốt hơn chỉ vì schema trông gọn hơn. Cần xác minh tính đúng đắn và đo workload đại diện.

## 26. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đưa mọi thuộc tính vào một bảng | Trộn thực thể, vòng đời và quyền; nhiều cột ít dùng. | Xác định thực thể, quan hệ và nhóm truy cập. |
| Coi số cột lớn là lỗi tự thân | Tách bảng không cần thiết. | Đánh giá ngữ nghĩa, truy vấn và phép đo. |
| Tách mỗi nhóm vài cột thành bảng riêng | JOIN và transaction tăng mà không có lợi ích. | Chỉ tách khi có ranh giới dữ liệu rõ. |
| Dùng phone_1, phone_2, phone_3 | Giới hạn số lượng và khó truy vấn quan hệ. | Tạo bảng con một-nhiều. |
| Lưu tên khóa học trong mọi lượt đăng ký | Dư thừa và bất thường cập nhật. | Tách Course và Enrollment theo phụ thuộc hàm. |
| Tạo bảng 1:1 chỉ để giảm số cột | Luôn phải JOIN và tăng độ phức tạp. | Giữ chung nếu không có lý do lifecycle, quyền hoặc truy cập. |
| Đưa dữ liệu nhạy cảm vào bảng công khai | Khó giới hạn quyền. | Tách nhóm nhạy cảm hoặc dùng view/role phù hợp. |
| Dùng EAV cho mọi thuộc tính | Mất kiểu dữ liệu và constraint rõ ràng. | Dùng cột quan hệ cho dữ liệu cốt lõi; giới hạn EAV cho metadata phù hợp. |
| Đưa mọi thứ vào JSON | Khó FK, UNIQUE, báo cáo và truy vấn kiểu. | Chọn JSON cho dữ liệu bán cấu trúc thực sự. |
| Tách bảng nhưng không có FK | Có thể tạo hàng mồ côi. | Dùng PK/FK và kiểm tra hành vi xóa. |
| Tách bảng nhưng không có transaction | Có thể tạo trạng thái nửa vời. | Xác định ranh giới atomic và rollback. |
| Nhân bản dữ liệu để tránh JOIN | Dữ liệu có thể lệch. | Chỉ denormalize có chủ đích và có quy tắc đồng bộ. |
| Chọn partition để sửa mô hình sai | Không giải quyết phụ thuộc và ranh giới thực thể. | Phân biệt partition theo hàng với vertical partition. |
| Tối ưu theo cảm giác | Có thể làm chậm cả read lẫn write. | Dùng query plan, metrics và workload đại diện. |
| Không cập nhật báo cáo/ETL sau khi tách | Consumer cũ lỗi hoặc dùng dữ liệu không đầy đủ. | Lập danh sách dependency và migration theo giai đoạn. |

## 27. Bài tập tự kiểm tra

### Bài 1 — Bảng rộng

Một bảng students có 60 cột, tất cả đều mô tả thông tin học viên và được truy cập thường xuyên cùng nhau. Có nhất thiết phải tách bảng không?

**Gợi ý:** Không. Số cột không đủ để kết luận. Cần xem phụ thuộc, vòng đời, quyền và mẫu truy vấn.

### Bài 2 — Bảng một-một

Thông tin giấy tờ xác minh chỉ có ở một số học viên và chỉ bộ phận kiểm duyệt được phép truy cập. Có cơ sở nào để tách bảng không?

**Gợi ý:** Có. Nhóm dữ liệu tùy chọn, nhạy cảm và có quyền truy cập riêng có thể là lý do hợp lý cho bảng 1:1.

### Bài 3 — Cột lặp

Bảng lưu phone_1, phone_2, phone_3. Vì sao đây là dấu hiệu mô hình chưa tốt?

**Gợi ý:** Một học viên có quan hệ một-nhiều với số điện thoại. Bảng con giúp số lượng linh hoạt và mỗi số có thể có loại/trạng thái riêng.

### Bài 4 — Phụ thuộc hàm

Trong bảng enrollments, course_id xác định course_title. Vì sao lưu course_title trên mọi hàng đăng ký có thể gây bất thường cập nhật?

**Gợi ý:** Khi tên khóa học thay đổi, nhiều hàng phải được sửa. Nếu một hàng bị bỏ sót, cùng course_id có nhiều tên khác nhau.

### Bài 5 — JOIN

Một bảng student_profile được tách riêng nhưng mọi truy vấn đọc student đều JOIN profile. Có cần xem lại quyết định không?

**Gợi ý:** Có. Nếu không có lợi ích về vòng đời, quyền, kích thước hoặc truy cập, giữ chung có thể đơn giản hơn. Cần đo workload.

### Bài 6 — NULL

Một cột emergency_contact_phone NULL ở 90% học viên. Có đủ căn cứ để tách bảng không?

**Gợi ý:** Chưa. Đây có thể là thuộc tính tùy chọn hợp lệ. Cần xem có nhiều liên hệ, vòng đời hoặc quyền riêng hay không.

### Bài 7 — EAV

Vì sao không nên lưu mọi thuộc tính nghiệp vụ trong bảng entity_attribute_value?

**Gợi ý:** Khó áp đặt kiểu dữ liệu, constraint, FK, truy vấn và báo cáo. EAV phù hợp hơn với metadata tùy biến có kiểm soát.

### Bài 8 — JSON

Một trường preferences chứa các tùy chọn giao diện thay đổi theo sản phẩm, ít cần JOIN. JSON có thể phù hợp không?

**Gợi ý:** Có thể, nếu có validation và index phù hợp. Các thuộc tính nghiệp vụ cần FK hoặc constraint quan trọng nên giữ thành cột quan hệ.

### Bài 9 — Nhiều-nhiều

Một giảng viên dạy nhiều khóa và mỗi khóa có nhiều giảng viên. Nên mô hình hóa thế nào?

**Gợi ý:** Tạo bảng liên kết course_instructors với hai khóa ngoại và khóa chính ghép hoặc khóa thay thế cùng UNIQUE.

### Bài 10 — Dữ liệu lớn

Bảng students chứa blob ảnh lớn nhưng màn hình danh sách chỉ cần tên và email. Có những lựa chọn nào?

**Gợi ý:** Lưu ảnh trong object storage và giữ metadata/reference; hoặc tách bảng blob theo khóa học viên nếu cần lưu trong database.

### Bài 11 — Vertical và horizontal partition

Chia nhóm cột hồ sơ sang bảng khác có phải horizontal partitioning không?

**Gợi ý:** Không. Đó là vertical partitioning. Horizontal partitioning chia các hàng theo khóa hoặc khoảng giá trị.

### Bài 12 — Transaction

Một thao tác tạo học viên và hồ sơ được tách thành hai bảng. Khi nào cần một transaction?

**Gợi ý:** Khi nghiệp vụ yêu cầu cả hai bản ghi phải cùng tồn tại hoặc cùng thất bại. Nếu hồ sơ có thể tạo bất đồng bộ, cần trạng thái và quy trình bù trừ rõ.

### Bài 13 — Quyền truy cập

Tách bảng dữ liệu nhạy cảm có tự động bảo đảm chỉ bộ phận kiểm duyệt đọc được không?

**Gợi ý:** Không. Cần cấp quyền đúng cho bảng, view, role và kiểm tra các đường truy cập gián tiếp.

### Bài 14 — Đánh giá hiệu năng

Sau khi tách bảng, số cột giảm một nửa nhưng p95 latency tăng. Nên kiểm tra điều gì?

**Gợi ý:** Query plan, JOIN, index, số round trip, transaction, lock và lượng dữ liệu truyền. Schema gọn hơn không đồng nghĩa nhanh hơn.

---

**Ghi nhớ:** Một bảng nên phản ánh thực thể và phụ thuộc dữ liệu có ý nghĩa. Giữ các thuộc tính cùng vòng đời và thường được truy cập cùng nhau trong một bảng là lựa chọn hợp lý; tách bảng khi có thực thể/quan hệ riêng, nhóm dữ liệu tùy chọn hoặc nhạy cảm, dữ liệu lớn hay mẫu truy cập độc lập. Tránh cả hai thái cực: dồn mọi thứ vào một bảng và chia nhỏ tùy tiện. Hãy dựa vào khóa, phụ thuộc hàm, cardinality, constraint, quyền truy cập và phép đo workload để quyết định.
