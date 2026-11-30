# Phong cách viết mã rõ ràng: đặt tên, độ dài hàm và mức lồng nhau

Một chương trình có thể chạy đúng hôm nay nhưng vẫn khó bảo trì ngày mai. Khi quay lại một hàm dài 180 dòng, có nhiều biến tên một chữ cái và năm tầng điều kiện lồng nhau, người đọc phải giữ quá nhiều chi tiết trong đầu để hiểu một quyết định nhỏ. Những thay đổi tưởng như đơn giản — thêm một điều kiện nghiệp vụ, xử lý dữ liệu thiếu hoặc sửa một lỗi phân quyền — vì vậy trở nên tốn thời gian và dễ tạo lỗi mới.

**Mã rõ ràng (clear code)** là mã giúp người đọc suy ra được **ý định**, **dữ liệu đang biểu diễn điều gì**, **luồng điều khiển đi đâu** và **những điều kiện nào phải luôn đúng** mà không phải đoán. Ba đòn bẩy rất hữu ích là **đặt tên có nghĩa**, **giữ hàm có một trọng tâm dễ mô tả** và **giảm độ lồng nhau không cần thiết**. Chúng bổ trợ cho thiết kế hợp đồng hàm, tổ chức mô-đun, kiểm thử và lựa chọn cấu trúc dữ liệu.

Bài thuộc chương **Nền tảng lập trình** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung kết nối cách viết chương trình với tư duy tính toán, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; đồng thời xem xét tác động của phong cách mã tới cơ sở dữ liệu, hệ điều hành, mạng, việc xử lý lỗi và những bài toán thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Đặt tên biến, hàm, lớp và hằng số theo **vai trò, miền nghiệp vụ, đơn vị và phạm vi**.
2. Nhận diện những tên mơ hồ, tên gây hiểu sai hoặc tên chứa quá nhiều chi tiết triển khai.
3. Đánh giá độ dài hàm bằng **mức độ kết dính (cohesion)**, số trách nhiệm và độ khó suy luận thay vì chỉ đếm dòng.
4. Phân biệt việc **tách hàm để làm rõ ý định** với việc tách máy móc tạo ra quá nhiều hàm vô nghĩa.
5. Giảm mức lồng nhau bằng **guard clause, early return, continue, helper function** và cách tổ chức điều kiện hợp lý.
6. Đọc được tác động của các nhánh điều kiện lên **đường thực thi, bất biến, ngoại lệ và kiểu dữ liệu**.
7. Thực hiện refactor giữ nguyên hành vi với **kiểm thử đặc trưng (characterization test)** và kiểm thử biên.
8. Nhận diện đánh đổi giữa độ dễ đọc, hiệu năng, khả năng kiểm thử và ngữ nghĩa nghiệp vụ.
9. Thực hiện code review có căn cứ, tránh áp đặt số dòng hoặc số tầng lồng nhau như một quy luật tuyệt đối.

## 2. “Rõ ràng” nghĩa là gì?

Có thể xem một đoạn mã rõ ràng khi người bảo trì trả lời được năm câu hỏi:

1. **Dữ liệu này là gì?** Nó có kiểu, đơn vị, giới hạn và ý nghĩa nghiệp vụ nào?
2. **Hàm này làm gì?** Có thể mô tả bằng một câu ngắn, chính xác không?
3. **Vì sao nó làm như vậy?** Điều kiện có gắn với quy tắc nghiệp vụ hay ràng buộc kỹ thuật nào?
4. **Điều gì xảy ra khi đầu vào bất thường?** Trả về giá trị, phát sinh lỗi, bỏ qua hay thử lại?
5. **Điều gì phải đúng sau khi chạy?** Đầu ra, trạng thái bị thay đổi và các bất biến nào được bảo đảm?

“Rõ ràng” không đồng nghĩa với **mã ngắn nhất**. Một biểu thức một dòng có thể khó hiểu hơn năm dòng diễn giải các bước. Ngược lại, một hàm nhỏ, thẳng và có tên tốt có thể rõ ràng hơn việc chia nó thành mười hàm một dòng rồi buộc người đọc nhảy qua nhiều tệp.

### 2.1. Chi phí nhận thức

Khi đọc mã, người đọc phải theo dõi:

- Những biến nào còn hiệu lực trong phạm vi hiện tại.
- Những điều kiện nào đã được kiểm tra.
- Những nhánh nào vẫn có thể chạy.
- Những giá trị nào đã được biến đổi.
- Những trạng thái hoặc tác dụng phụ nào có thể thay đổi.

Nếu mỗi nhánh lồng thêm yêu cầu ghi nhớ một điều kiện, **gánh nặng nhận thức** thường tăng. Tên tốt và cấu trúc hàm hợp lý giúp người đọc bớt phải tự tái tạo ý nghĩa.

### 2.2. Mã rõ ràng là một phần của tính đúng

Một hàm kiểm tra quyền truy cập có điều kiện lồng sâu, tên phủ định kép và xử lý ngoại lệ mơ hồ không chỉ “xấu về phong cách”. Nó khiến việc kiểm tra liệu **người dùng bị chặn có thể vượt qua kiểm tra quyền không** trở nên khó khăn.

Tương tự, đặt tên thời gian không có đơn vị có thể dẫn tới nhân hoặc chia sai; dùng tên **is_valid** cho một kiểm tra chỉ xác nhận “không rỗng” có thể khiến nơi gọi hiểu nhầm rằng toàn bộ dữ liệu đã hợp lệ.

**Mục tiêu của phong cách rõ ràng là giảm khả năng hiểu sai và sửa sai**, chứ không phải làm cho mã đẹp theo một bộ quy tắc thẩm mỹ độc lập.

## 3. Đặt tên: biến mã nguồn thành một ngôn ngữ nhỏ

Tên là một phần của **giao diện giao tiếp** giữa người viết mã và người đọc. Tên không chỉ để trình biên dịch định vị dữ liệu.

So sánh:

~~~python
def f(a, b):
    return a * b
~~~

và:

~~~python
def calculate_line_total(unit_price, quantity):
    return unit_price * quantity
~~~

Hai hàm thực hiện cùng phép nhân, nhưng hàm thứ hai giúp người đọc suy ra **đơn giá**, **số lượng** và **thành tiền**. Nó cũng đặt ra câu hỏi nghiệp vụ có ích: đơn giá đã gồm thuế chưa, dùng tiền tệ nào và có cần làm tròn không?

Một tên tốt không thay thế hợp đồng dữ liệu đầy đủ, nhưng **đưa đúng ý định lên bề mặt**.

### 3.1. Mục tiêu của tên

Tên nên:

- **Phân biệt được** đối tượng này với đối tượng khác.
- **Chỉ ra vai trò** khi người đọc chưa biết chi tiết bên trong.
- **Dùng thuật ngữ thống nhất** trong cùng miền nghiệp vụ.
- **Tránh đánh lừa** về kiểu, đơn vị, tính thuần hoặc tác dụng phụ.
- **Phù hợp phạm vi:** tên cho biến đếm cục bộ khác tên cho trường dữ liệu công khai.

### 3.2. Đừng dùng tên quá tổng quát cho dữ liệu quan trọng

| Tên mơ hồ | Vấn đề | Tên có nghĩa hơn |
| --- | --- | --- |
| data | Không nói dữ liệu gì | enrollment_rows, course_catalog |
| item | Không rõ đối tượng | current_course, invoice_line |
| tmp | Không rõ mục đích lưu tạm | normalized_email, cached_total |
| value | Không cho biết đơn vị hoặc vai trò | duration_ms, capacity_limit |
| flag | Không biết đang kiểm tra điều gì | is_archived, has_consent |
| process | Không rõ kết quả | validate_submission, send_report |
| handle | Không rõ tình huống | retry_failed_upload, record_login_attempt |
| result | Đôi khi quá mơ hồ trong hàm dài | eligible_recipients, shortest_path |

Không phải từ **result** hay **data** luôn sai. Trong một hàm ba dòng, tên **result** có thể không gây hiểu lầm. Cần xét **phạm vi và thông tin sẵn có** tại vị trí đọc.

## 4. Đặt tên theo vai trò: danh từ, động từ và điều kiện

Một quy ước hữu ích:

- **Biến và đối tượng:** dùng danh từ hoặc cụm danh từ.
- **Hàm thực hiện hành động:** dùng động từ hoặc cụm động từ.
- **Hàm kiểm tra điều kiện:** dùng tên phản ánh câu hỏi đúng/sai.
- **Kiểu và lớp:** dùng danh từ đại diện một khái niệm.
- **Hằng số:** dùng tên thể hiện quy tắc bất biến trong phạm vi áp dụng.

Ví dụ:

~~~python
MAX_ACTIVE_ENROLLMENTS = 5

def count_active_enrollments(enrollments):
    return sum(1 for record in enrollments if record["is_active"])

def can_enroll(active_count, enrollment_limit):
    return active_count < enrollment_limit
~~~

Hàm **count_active_enrollments** cho biết nó **đếm**. Hàm **can_enroll** hỏi về **khả năng/cho phép**. Hằng **MAX_ACTIVE_ENROLLMENTS** biểu thị một ngưỡng, khác một số ngẫu nhiên trong dữ liệu.

### 4.1. Tên điều kiện nên biểu diễn mệnh đề

So sánh:

~~~python
if user:
    ...
~~~

và:

~~~python
if user is not None:
    ...
~~~

Câu đầu có thể bỏ qua những giá trị **falsy** như dictionary rỗng, trong khi câu sau kiểm tra đúng “đã có đối tượng hay chưa”.

Tương tự:

~~~python
if is_authenticated and has_course_access:
    ...
~~~

dễ đọc hơn:

~~~python
if a and b:
    ...
~~~

và thường ít gây nhầm hơn khi điều kiện có nhiều phủ định.

### 4.2. Đặt tên hàm theo mức bảo đảm thật

Một hàm tên **validate_email** có thể bị hiểu là kiểm tra đầy đủ cú pháp, chính sách và tính sở hữu địa chỉ email. Nếu nó chỉ bỏ khoảng trắng và kiểm tra không rỗng, tên như **normalize_nonempty_email** hoặc **nonempty_email_or_none** chính xác hơn.

Không nên chọn tên mạnh hơn **điều hàm thực sự chứng minh**.

## 5. Bối cảnh quyết định độ dài tên

Tên dài không tự động tốt; tên ngắn không tự động xấu.

Trong vòng lặp nhỏ:

~~~python
for i in range(len(scores)):
    print(i, scores[i])
~~~

**i** dễ hiểu vì phạm vi hẹp và vai trò chỉ số rõ. Nhưng nếu một hàm dài dùng đồng thời i, j, k, x, y cho nhiều mục đích khác nhau, người đọc khó theo dõi.

So sánh:

~~~python
for student_id, completed_lessons in progress_by_student.items():
    if completed_lessons >= required_lessons:
        eligible_student_ids.append(student_id)
~~~

Tên dài hơn giúp người đọc hiểu mỗi biến đang mô tả gì.

### 5.1. Phạm vi càng rộng, tên càng nên rõ

- Biến tạm trong hai dòng: có thể ngắn nếu không mơ hồ.
- Tham số được dùng trong nhiều nhánh: nên bộc lộ vai trò.
- Thuộc tính công khai hoặc tên hàm API: phải ổn định và được hiểu đúng bởi nhiều nơi gọi.
- Tên dùng xuyên mô-đun: cần thống nhất từ vựng nghiệp vụ.

### 5.2. Tránh nhắc lại thông tin đã có

~~~python
class Course:
    def course_title_for_course(self):
        ...
~~~

Trong ngữ cảnh của lớp Course, tên **title** hoặc **get_title** có thể đã đủ nếu hợp đồng thật sự chỉ lấy tiêu đề. Ngược lại, nếu phương thức trả **tiêu đề đã bản địa hóa**, tên **localized_title** hoặc **title_for_locale** mang thông tin bổ sung hữu ích.

Nguyên tắc là **tăng tín hiệu, giảm nhiễu**, không phải “càng dài càng tốt”.

## 6. Từ vựng nghiệp vụ và tính nhất quán

Trong một hệ thống, có thể tồn tại các khái niệm khác nhau:

- **Course:** khóa học.
- **Lesson:** bài học.
- **Enrollment:** bản ghi đăng ký.
- **Submission:** bài nộp.
- **Attempt:** một lượt thử.
- **Completion:** trạng thái hoặc sự kiện hoàn tất.

Đừng sử dụng các từ này thay thế nhau nếu chúng biểu diễn những đối tượng khác nhau.

Ví dụ, **active_enrollment_count** không giống **active_student_count** nếu một học viên có thể đăng ký nhiều khóa. Việc trộn hai tên có thể dẫn tới lỗi hạn mức.

### 6.1. Dùng một thuật ngữ cho một khái niệm

Nếu đã dùng **student_id**, không nên đổi sang **learner_code**, **student_key** và **user_ref** trong cùng một quy trình nếu chúng thực sự là cùng một loại định danh. Điều này chỉ khiến người đọc đoán xem liệu có phép chuyển đổi nào đang diễn ra không.

Ngược lại, **account_id** và **student_id** có thể là hai định danh khác nhau; không nên ép chúng thành một tên chỉ để “đồng nhất”.

### 6.2. Không đặt tên theo chi tiết triển khai không cần thiết

Một hàm **get_courses_from_mysql** có thể phù hợp ở lớp adapter MySQL, nhưng nếu nó là cổng truy cập dữ liệu của miền nghiệp vụ, tên **list_available_courses** ít ràng buộc vào công nghệ hơn.

Phân biệt:

- **Lớp miền nghiệp vụ:** tên mô tả quy tắc/khái niệm.
- **Lớp hạ tầng:** tên có thể mô tả giao thức, cache, truy vấn hoặc công nghệ.

Không giấu công nghệ nếu người dùng của hàm cần biết tính chất quan trọng của nó, ví dụ **fetch_remote_courses** nhắc rằng hàm có thể truy cập mạng.

## 7. Đơn vị và miền giá trị phải hiện rõ

Tên **timeout** không cho biết thời gian tính bằng giây, mili giây hay micro giây. Nếu hai phần của hệ thống dùng đơn vị khác nhau, lỗi có thể lớn gấp hàng nghìn lần.

~~~python
request_timeout_ms = 2500
retry_delay_seconds = 2.5
max_payload_bytes = 10 * 1024 * 1024
completion_ratio = 0.75
completion_percent = 75
~~~

Cần phân biệt **ratio 0–1** và **percent 0–100**. Cũng nên phân biệt thời gian **deadline tuyệt đối** với **duration**:

~~~python
from datetime import datetime, timedelta, timezone

started_at = datetime.now(timezone.utc)
timeout_duration = timedelta(seconds=30)
deadline_at = started_at + timeout_duration
~~~

### 7.1. Kiểu có thể giúp bảo vệ đơn vị

Trong một hệ thống lớn, có thể dùng kiểu dữ liệu dành riêng cho thời lượng, tiền tệ hoặc dung lượng thay vì truyền mọi thứ bằng số nguyên thuần.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class DurationMs:
    value: int

def configure_timeout(timeout: DurationMs):
    if timeout.value < 0:
        raise ValueError("Timeout phai khong am")
    return timeout.value
~~~

Đây là ví dụ minh họa khả năng làm rõ miền dữ liệu; trong hệ thống thật, cần quyết định kiểu được xác minh ở đâu và có thể chuyển sang thư viện thời gian chuẩn.

**Tên rõ ràng và kiểu phù hợp hỗ trợ nhau.** Không nên dựa hoàn toàn vào chú thích văn bản để ngăn lỗi đơn vị.

## 8. Tên Boolean: đừng tạo phủ định kép

Ví dụ:

~~~python
if not is_not_verified:
    allow_submission()
~~~

Người đọc phải thực hiện hai lần phủ định trong đầu. Nếu trạng thái thật là **đã xác minh**, dùng:

~~~python
if is_verified:
    allow_submission()
~~~

Tuy nhiên, đổi tên không được làm đổi nghĩa. **is_verified**, **is_valid** và **can_submit** không tự động tương đương:

- is_verified: đã qua một bước xác minh nhất định.
- is_valid: thỏa một tập quy tắc hợp lệ.
- can_submit: có quyền hoặc khả năng nộp tại thời điểm hiện tại.

### 8.1. Đặt câu hỏi đúng/sai thành biến có ý nghĩa

~~~python
has_remaining_attempts = attempts_used < max_attempts
is_submission_open = opened_at <= now < closed_at

if has_remaining_attempts and is_submission_open:
    accept_submission()
~~~

Hai tên diễn tả **quy tắc nghiệp vụ**, giảm việc người đọc phải giải mã phép so sánh mỗi lần xuất hiện.

### 8.2. Không nhét quá nhiều cờ vào một hàm

~~~python
def generate_report(data, fast=False, compact=False, cached=False, strict=True):
    ...
~~~

Người gọi **generate_report(data, True, False, True, False)** khó hiểu. Nếu các cờ tạo ra những chế độ có ngữ nghĩa khác nhau, cân nhắc:

- Dùng tham số có tên tại nơi gọi.
- Dùng một cấu hình có kiểu rõ.
- Tách những hành vi thực sự khác nhau thành các hàm có tên.
- Đảm bảo những kết hợp cờ không hợp lệ bị từ chối.

Không nên tạo thêm lớp cấu hình phức tạp cho một hàm nhỏ chỉ có một tùy chọn hiển nhiên.

## 9. Quy ước đặt tên và phong cách thống nhất

Quy ước giúp mã dễ quét hơn vì người đọc không phải đoán dạng đối tượng.

Trong Python, các quy ước phổ biến gồm:

| Loại | Dạng thường dùng | Ví dụ |
| --- | --- | --- |
| Biến, hàm | snake_case | active_course_count, load_student |
| Lớp/kiểu | PascalCase | EnrollmentRecord, CourseCatalog |
| Hằng số ở cấp mô-đun | UPPER_SNAKE_CASE | MAX_RETRIES |
| Thuộc tính nội bộ theo quy ước | Dấu gạch dưới đầu | _cached_tokens |
| Tham số kiểu (nếu cần) | Theo quy tắc dự án | StudentId, T |

Trong Java, JavaScript hoặc Go, quy ước thường khác. **Không sao chép máy móc quy tắc của Python sang mọi ngôn ngữ.** Hãy theo tiêu chuẩn của ngôn ngữ và codebase hiện tại.

### 9.1. Viết tắt

Viết tắt phổ biến như **id**, **url**, **http** đôi khi rất rõ trong ngữ cảnh. Nhưng viết tắt tự tạo, ví dụ **usrEnrCnt**, có thể không rõ với người mới tiếp nhận dự án.

Nên ưu tiên tên **student_enrollment_count** khi ý nghĩa quan trọng và phạm vi không quá hẹp.

### 9.2. Đừng gắn số thứ tự vô nghĩa

~~~python
user1 = ...
user2 = ...
value3 = ...
~~~

Nếu hai đối tượng có vai trò khác nhau, hãy thể hiện vai trò:

~~~python
requesting_user = ...
resource_owner = ...
previous_total = ...
~~~

Nếu thực sự là một chuỗi phần tử cùng loại, danh sách hoặc iterator thường phù hợp hơn nhiều biến đặt tên theo số.

## 10. Hàm là một đơn vị ý định

Một hàm tốt giúp người đọc trả lời: **“Để đạt được mục đích gì, hệ thống gọi hàm này?”**

Ví dụ:

~~~python
def eligible_students(progress_by_student, min_completed_lessons):
    return [
        student_id
        for student_id, completed in progress_by_student.items()
        if completed >= min_completed_lessons
    ]
~~~

Tên mô tả kết quả, tham số mô tả ngưỡng và dữ liệu đầu vào, kết quả cũng dễ dự đoán.

Trong khi đó:

~~~python
def run(x):
    ...
~~~

không truyền đạt đủ ý định, nhất là nếu hàm còn ghi database, gọi API và gửi email.

### 10.1. Đầu vào, đầu ra và tác dụng phụ

Khi đánh giá một hàm, hãy hỏi:

- Tham số nào là **dữ liệu bắt buộc**?
- Hàm **trả giá trị** hay **thay đổi trạng thái**?
- Có thể **phát sinh ngoại lệ** nào?
- Có thể gọi lại nhiều lần mà giữ cùng kết quả không?
- Có truy cập hệ thống bên ngoài (mạng, tệp, database) không?

Ví dụ tên **get_user** thường gợi ý truy xuất, nhưng có thể không nói nó thực hiện truy vấn mạng, truy vấn database hay dùng cache. Trong những chỗ tính chất I/O ảnh hưởng đến quyết định của người gọi, tên hoặc giao diện và tài liệu cần làm rõ.

### 10.2. Hàm thuần và hàm có tác dụng phụ

Hàm thuần tạo đầu ra từ đầu vào mà không thay đổi trạng thái có thể quan sát được bên ngoài, trong những giả định thích hợp. Chúng thường dễ kiểm thử.

~~~python
def calculate_discounted_price(price, discount_ratio):
    return price * (1 - discount_ratio)
~~~

Hàm sau có tác dụng phụ:

~~~python
def save_discounted_price(repository, product_id, new_price):
    repository.update_price(product_id, new_price)
~~~

Không nhất thiết mọi chương trình phải chỉ có hàm thuần. Nhưng **tách tính toán khỏi I/O khi phù hợp** giúp giảm số phụ thuộc mà kiểm thử phải mô phỏng.

## 11. Độ dài hàm: không có ngưỡng dòng tuyệt đối

Người mới học thường hỏi “một hàm nên dài tối đa bao nhiêu dòng?”. Không có con số luôn đúng cho mọi ngôn ngữ và bài toán.

Một hàm 12 dòng với nhiều cờ, nhiều nhánh và tác dụng phụ khó đoán có thể khó hiểu hơn một hàm 35 dòng gồm các bước tuần tự, được đặt tên rõ ràng và chỉ giải quyết một trách nhiệm.

Thay vì chỉ đếm dòng, hãy xem:

1. Hàm có **một mục tiêu được diễn đạt bằng một câu** không?
2. Những bước trong hàm có cùng **mức trừu tượng** không?
3. Có nhiều **lý do độc lập khiến hàm phải thay đổi** không?
4. Có nhiều nhánh khó theo dõi, nhiều biến tồn tại lâu hoặc nhiều trạng thái ẩn không?
5. Có thể kiểm thử từng quy tắc quan trọng mà không cần mô phỏng nhiều hệ thống không?
6. Người đọc có hiểu luồng chính bằng cách xem phần đầu mà không phải đọc hết mọi chi tiết hạ tầng không?

### 11.1. Dấu hiệu hàm quá tải trách nhiệm

~~~python
def process_submission(submission, database, email_client):
    # Kiểm tra định dạng, quyền nộp, chấm điểm, lưu điểm,
    # cập nhật tiến độ, gửi email, ghi audit, retry...
    ...
~~~

Hàm này có thể đang trộn:

- **Validation**.
- **Authorization**.
- **Business rules**.
- **Persistence**.
- **Notification**.
- **Retry và logging**.

Những quy tắc này có thể thay đổi vì các lý do khác nhau. Chúng cũng có nhu cầu kiểm thử khác nhau. Việc tách một số bước thành các hàm có tên tốt sẽ giúp người đọc thấy rõ điều gì xảy ra.

### 11.2. Khi hàm dài vẫn có thể hợp lý

Một thuật toán có nhiều bước tuần tự nhưng cùng giải quyết một bất biến duy nhất, ít nhánh và có dữ liệu cục bộ rõ ràng có thể dễ đọc khi giữ chung. Nếu việc tách buộc truyền hàng chục tham số hoặc tạo ra nhiều lớp trung gian, ta cần xem lại điểm chia.

**Mục tiêu là giảm độ khó suy luận, không phải đạt một chỉ tiêu số dòng.**

## 12. Cohesion: các dòng có cùng phục vụ một nhiệm vụ?

**Kết dính (cohesion)** diễn tả mức độ các thành phần trong cùng một đơn vị cùng phục vụ một mục đích.

Ví dụ:

~~~python
def normalize_course_code(raw_code):
    code = raw_code.strip()
    code = code.upper()
    return code.replace(" ", "-")
~~~

Các bước liên quan chặt chẽ: đều biến đổi một mã khóa học theo quy tắc được định nghĩa.

Ngược lại:

~~~python
def normalize_and_save_and_notify(raw_code, repository, email_client):
    ...
~~~

Tên đã gợi ý ba trách nhiệm. Có thể tách:

~~~python
def normalize_course_code(raw_code):
    ...

def store_course_code(repository, course_id, normalized_code):
    ...

def notify_course_change(email_client, course_id):
    ...
~~~

Rồi dùng một hàm điều phối cấp cao. Tuy nhiên, tách quá sớm hoặc áp dụng “một chức năng” theo nghĩa **mỗi phép toán một hàm** sẽ gây khó theo dõi.

### 12.1. Một lý do thay đổi không phải một dòng code

Một hàm có thể cần:

- Kiểm tra dữ liệu.
- Tính toán.
- Tạo kết quả.

Nếu ba bước đều là một phần không thể tách rời của **một quy tắc nghiệp vụ đơn giản**, nó vẫn có thể có tính kết dính tốt.

### 12.2. Đặt tên trước khi tách

Nếu không thể đặt tên cho một nhóm dòng bằng một **ý định có nghĩa**, có thể nhóm ấy chưa thực sự là một đơn vị trừu tượng. Những tên như **step_1**, **helper_2** hoặc **do_part** thường làm người đọc khó hiểu hơn.

Trước khi tạo hàm mới, hãy viết một câu:

> Hàm này trả lời câu hỏi nào hoặc hoàn thành hành động nào?

Nếu không trả lời được, hãy xét lại ranh giới trách nhiệm.

## 13. Mức trừu tượng: đừng trộn “việc gì” với “làm bằng cách nào”

Một hàm điều phối cấp cao nên thể hiện **quy trình nghiệp vụ**, thay vì trộn liên tiếp các thao tác rất thấp cấp.

Ví dụ một quy trình:

~~~python
def publish_course(course_id, repository, notifier):
    course = repository.get(course_id)
    ensure_course_can_be_published(course)
    repository.mark_published(course_id)
    notifier.notify_subscribers(course_id)
~~~

Nhìn vào hàm, ta hiểu các bước:

1. Lấy khóa học.
2. Kiểm tra điều kiện.
3. Đánh dấu đã công bố.
4. Gửi thông báo.

Chi tiết “kiểm tra điều kiện” có thể được chứa trong hàm mang tên nghiệp vụ:

~~~python
def ensure_course_can_be_published(course):
    if not course["title"].strip():
        raise ValueError("Thieu tieu de")
    if not course["lessons"]:
        raise ValueError("Khoa hoc chua co bai hoc")
~~~

### 13.1. Nhưng vẫn cần xem tính nhất quán hệ thống

Ví dụ trên **chỉ minh họa cách chia trách nhiệm**, chưa phải một giao dịch xuất bản hoàn chỉnh. Nếu database ghi thành công nhưng gửi thông báo thất bại, cần xác định chính sách retry, outbox hoặc trạng thái công bố. Việc tách hàm không tự bảo đảm tính nguyên tử của các tác dụng phụ.

Trong lập trình thực tế, ta vừa muốn **mã dễ đọc** vừa muốn **hành vi hệ thống đúng**. Tên đẹp không thay thế thiết kế giao dịch.

### 13.2. Hạn chế nhảy qua nhiều hàm không mang giá trị

~~~python
def publish_course(course_id):
    return do_publish(course_id)

def do_publish(course_id):
    return execute_publish(course_id)
~~~

Nếu các lớp trung gian không thêm một hợp đồng, chính sách hoặc mức trừu tượng có ích, việc đi qua nhiều hàm chỉ làm tăng số nơi người đọc phải tra cứu.

**Hãy trừu tượng hóa những ý định có ý nghĩa, không trừu tượng hóa chỉ để giảm số dòng.**

## 14. Tham số và giá trị trả về cũng ảnh hưởng độ rõ

Một hàm có quá nhiều tham số cùng kiểu dễ bị gọi nhầm:

~~~python
def allocate_quota(user_id, course_id, max_count, current_count, allow_override):
    ...
~~~

Nếu **max_count** và **current_count** đảo chỗ, chương trình có thể không phát hiện ngay vì cả hai là số nguyên. Có thể cải thiện bằng:

- Đặt tên rõ và dùng **keyword arguments** tại nơi gọi.
- Gói nhóm tham số thực sự cùng một khái niệm vào một kiểu.
- Tránh truyền những trường không dùng.
- Đặt điều kiện miền dữ liệu vào kiểu hoặc validation phù hợp.

Ví dụ:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class QuotaState:
    active_enrollments: int
    enrollment_limit: int

def can_enroll(quota: QuotaState) -> bool:
    return quota.active_enrollments < quota.enrollment_limit
~~~

### 14.1. Trả kết quả có nghĩa thay vì nhiều biến mơ hồ

~~~python
def check_submission(submission):
    # Ví dụ minh họa: trả kết quả kèm lý do.
    if not submission["content"]:
        return False, "empty_content"
    return True, None
~~~

Với nhiều trạng thái, có thể dùng một kiểu kết quả:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class ValidationResult:
    is_valid: bool
    reason: str | None
~~~

Cần lưu ý cú pháp **str | None** yêu cầu phiên bản Python hỗ trợ union type bằng dấu |, chẳng hạn Python 3.10 trở lên. Trong môi trường khác phải dùng cách ghi kiểu tương thích.

### 14.2. Không trả về nhiều nghĩa bằng cùng một giá trị

Nếu hàm trả **None** khi “không tìm thấy” nhưng cũng trả None khi “lỗi mạng”, người gọi không thể phân biệt. Hãy định nghĩa hợp đồng:

- Không tìm thấy: None hoặc một kết quả cụ thể.
- Lỗi đầu vào: ValueError hoặc lỗi validation.
- Lỗi hạ tầng: ngoại lệ hoặc trạng thái lỗi riêng.

Chọn một giao diện nhất quán; không phải mọi lỗi đều nên bị gom thành None.

## 15. Mức lồng nhau là gì và vì sao nên quan tâm?

**Độ lồng nhau** là số tầng điều khiển mà người đọc đang phải theo dõi: if trong for, if trong if, try trong while...

Ví dụ:

~~~python
def has_access(user, course):
    if user is not None:
        if user["is_active"]:
            if course is not None:
                if course["is_published"]:
                    if course["id"] in user["enrolled_course_ids"]:
                        return True
    return False
~~~

Điều kiện này không quá dài về số dòng, nhưng để hiểu dòng **return True**, ta phải nhớ đồng thời nhiều điều kiện.

### 15.1. Vì sao sâu hơn thường khó đọc hơn?

Cấu trúc trên đặt **đường thành công** tận tầng sâu nhất, còn các trường hợp từ chối được phân tán theo nhánh bên ngoài.

Một cách tương đương trong miền đầu vào đã định nghĩa là **trả về sớm ở trường hợp không đáp ứng**:

~~~python
def has_access(user, course):
    if user is None or course is None:
        return False

    if not user["is_active"]:
        return False

    if not course["is_published"]:
        return False

    return course["id"] in user["enrolled_course_ids"]
~~~

Hàm mới vẫn kiểm tra đủ quy tắc, nhưng luồng chính ở cùng một mức lề.

### 15.2. Không phải mọi nesting đều xấu

Một vòng for bên trong một vòng for có thể đúng bản chất của bài toán xét cặp phần tử. Một try bên trong vòng lặp xử lý từng bản ghi có thể phản ánh yêu cầu “một bản ghi lỗi không làm hỏng cả lô”.

Không nên xóa tất cả cấu trúc lồng nếu việc làm phẳng **thay đổi ý nghĩa** hoặc che khuất một ranh giới xử lý lỗi quan trọng.

**Câu hỏi cần đặt:** Có thể giảm số điều kiện người đọc phải nhớ cùng lúc mà vẫn giữ nguyên ngữ nghĩa không?

## 16. Guard clause và early return

**Guard clause** kiểm tra điều kiện loại trừ ở đầu hàm hoặc đầu một bước, rồi dừng nhanh khi điều kiện không đạt.

~~~python
def calculate_completion_ratio(completed_lessons, total_lessons):
    if total_lessons <= 0:
        raise ValueError("total_lessons phai duong")

    if completed_lessons < 0 or completed_lessons > total_lessons:
        raise ValueError("completed_lessons ngoai mien hop le")

    return completed_lessons / total_lessons
~~~

Lợi ích:

- Điều kiện bất thường xuất hiện sớm.
- Đường xử lý chính ít lồng hơn.
- Có thể thấy rõ hợp đồng đầu vào.
- Dễ đặt kiểm thử cho từng trường hợp biên.

### 16.1. Return, raise và continue khác nhau

| Cách xử lý | Hiệu ứng |
| --- | --- |
| **return** | Thoát khỏi hàm hiện tại, có thể trả giá trị |
| **raise** | Phát sinh ngoại lệ; việc xử lý phụ thuộc nơi bắt |
| **continue** | Bỏ phần còn lại của lượt lặp hiện tại, sang lượt kế |
| **break** | Thoát khỏi vòng lặp gần nhất |
| **pass** | Không làm gì ở vị trí đó; không thoát luồng |

Không nên đổi **raise** thành **return None** chỉ để làm hàm ngắn hơn: đó là thay đổi hợp đồng lỗi và có thể che giấu dữ liệu không hợp lệ.

### 16.2. Early return có nhiều nhánh không?

Có, và đó không phải vấn đề tự thân. Một hàm có ba guard clause rõ ràng đôi khi dễ hiểu hơn một hàm giữ biến **result** rồi gán lại nhiều lần đến cuối.

Nhưng nếu có hàng chục return phân tán, nhiều tác dụng phụ trước từng return và công việc dọn dẹp phức tạp, cần xem lại. Quy tắc quan trọng là **mọi đường thoát phải giữ đúng bất biến và dọn tài nguyên**.

## 17. Làm phẳng vòng lặp bằng continue

Một mẫu thường gặp:

~~~python
def active_student_ids(students):
    result = []

    for student in students:
        if student["is_active"]:
            if student["has_valid_id"]:
                if not student["is_blocked"]:
                    result.append(student["id"])

    return result
~~~

Có thể viết:

~~~python
def active_student_ids(students):
    result = []

    for student in students:
        if not student["is_active"]:
            continue
        if not student["has_valid_id"]:
            continue
        if student["is_blocked"]:
            continue

        result.append(student["id"])

    return result
~~~

Mỗi guard clause loại một trường hợp không đủ điều kiện. Dòng xử lý chính trở nên dễ nhìn.

### 17.1. Nhưng không được thay đổi thứ tự kiểm tra tùy tiện

Thứ tự đôi khi quan trọng do:

- Một trường có thể không tồn tại nếu trường khác chưa hợp lệ.
- Một phép kiểm tra có tác dụng phụ, truy cập mạng hoặc database.
- Một điều kiện rẻ nên kiểm tra trước điều kiện đắt.
- Có điều kiện bắt buộc phải đánh giá trước để bảo vệ dữ liệu.

Ví dụ:

~~~python
if user is None:
    return False

if user["is_active"]:
    ...
~~~

khác với việc truy cập **user["is_active"]** trước khi kiểm tra user có tồn tại.

Trong Python, **and** và **or** đánh giá ngắn mạch từ trái sang phải; thay đổi cách gom điều kiện có thể làm khác hành vi nếu điều kiện bên phải có ngoại lệ hoặc tác dụng phụ.

## 18. Điều kiện phức tạp: đặt tên cho chính sách

Xét:

~~~python
if (is_owner or is_admin) and not is_suspended and resource_is_visible:
    grant_access()
~~~

Khi luật truy cập phát triển, biểu thức có thể trở nên dài. Ta có thể đặt tên cho các phần có ý nghĩa:

~~~python
has_management_role = is_owner or is_admin
account_can_act = not is_suspended

if has_management_role and account_can_act and resource_is_visible:
    grant_access()
~~~

Hoặc đưa quy tắc vào hàm:

~~~python
def can_manage_resource(is_owner, is_admin, is_suspended, is_visible):
    has_management_role = is_owner or is_admin
    return has_management_role and not is_suspended and is_visible
~~~

### 18.1. Thứ tự ưu tiên toán tử

Trong Python, **not**, **and** và **or** có thứ tự ưu tiên khác nhau. Không nên dựa vào trí nhớ của người đọc khi biểu thức liên quan tới chính sách quan trọng.

~~~python
# Khác nhau:
can_edit = is_admin or (is_owner and not is_blocked)
can_edit = (is_admin or is_owner) and not is_blocked
~~~

Ở dòng đầu, **admin có thể vượt qua điều kiện not is_blocked**. Ở dòng thứ hai, người dùng bị chặn không được chỉnh sửa dù là admin. Đây là **khác biệt nghiệp vụ và an toàn**, không chỉ khác biệt phong cách.

### 18.2. Bảng quyết định khi có nhiều quy tắc

| Admin | Chủ sở hữu | Bị chặn | Có quyền sửa theo quy tắc “bị chặn luôn từ chối”? |
| --- | --- | --- | --- |
| Không | Không | Không | Không |
| Không | Có | Không | Có |
| Có | Không | Không | Có |
| Có | Có | Không | Có |
| Không | Có | Có | Không |
| Có | Có | Có | Không |

Bảng giúp kiểm tra những tổ hợp quan trọng và là cơ sở viết test. Khi nhiều điều kiện có độ ưu tiên, **decision table** hoặc một tập quy tắc rõ ràng đôi khi tốt hơn biểu thức if dài.

### 18.3. Đừng ẩn I/O trong một điều kiện Boolean

~~~python
if is_active and fetch_permission_from_remote_service(user_id):
    ...
~~~

Hàm kiểm tra có thể tốn mạng hoặc phát sinh timeout. Nên cân nhắc tách rõ:

~~~python
if not is_active:
    return False

permission = permission_service.fetch(user_id)
return permission.can_view
~~~

Trong một hợp đồng phù hợp, cách tách cho thấy rõ **điểm truy cập hạ tầng** và cho phép xử lý lỗi có chủ đích.

## 19. Rút gọn lồng nhau bằng hàm phụ: chọn ranh giới có nghĩa

Ví dụ xử lý nhiều bài nộp:

~~~python
def collect_accepted_submissions(submissions):
    accepted = []

    for submission in submissions:
        if submission["student_is_active"]:
            if submission["course_is_open"]:
                if submission["has_required_fields"]:
                    if not submission["is_duplicate"]:
                        accepted.append(submission)

    return accepted
~~~

Có thể gom các quy tắc thành một hàm:

~~~python
def is_eligible_submission(submission):
    if not submission["student_is_active"]:
        return False
    if not submission["course_is_open"]:
        return False
    if not submission["has_required_fields"]:
        return False
    return not submission["is_duplicate"]


def collect_accepted_submissions(submissions):
    return [
        submission
        for submission in submissions
        if is_eligible_submission(submission)
    ]
~~~

Điểm lợi là nơi gọi bộc lộ **ý định lựa chọn bản ghi**, còn quy tắc kiểm tra có thể được thử riêng.

Tuy nhiên, **is_eligible_submission** ở đây chỉ dùng những cờ đã được tính trước; nó **không xác minh lại** rằng các cờ ấy thật sự đúng. Trong hệ thống thật, cần xác định nguồn tin cậy của những trường này, nhất là nếu chúng đến từ client hoặc dữ liệu không tin cậy.

### 19.1. Tách theo tính kết dính, không tách mỗi if

Không nên tạo:

~~~python
def is_active(x):
    return x["student_is_active"]

def is_open(x):
    return x["course_is_open"]

def has_fields(x):
    return x["has_required_fields"]
~~~

chỉ để giảm số dòng trong một hàm, nếu các wrapper này không thêm ngữ nghĩa, kiểm tra hoặc khả năng tái sử dụng. Một hàm **is_eligible_submission** mô tả một quy tắc đầy đủ thường hữu ích hơn một mạng lưới hàm nhỏ chỉ đọc một trường.

## 20. Vòng lặp lồng: khi nào dùng any, all hoặc cấu trúc dữ liệu khác?

Giả sử cần kiểm tra một người học có đăng ký một khóa hay không:

~~~python
def has_enrollment(enrollments, student_id, course_id):
    for enrollment in enrollments:
        if enrollment["student_id"] == student_id:
            if enrollment["course_id"] == course_id:
                return True
    return False
~~~

Có thể gộp điều kiện:

~~~python
def has_enrollment(enrollments, student_id, course_id):
    return any(
        entry["student_id"] == student_id
        and entry["course_id"] == course_id
        for entry in enrollments
    )
~~~

**any** dừng ngay khi thấy phần tử đúng. Biểu thức này gọn và rõ nếu người đọc quen Python và logic ngắn mạch.

### 20.1. Đừng lạm dụng biểu thức nén

Một comprehension có nhiều tầng if và for, phép biến đổi phức tạp hoặc tác dụng phụ có thể khó đọc hơn vòng for bình thường.

~~~python
# Khi quy tắc có nhiều bước, vòng lặp rõ ràng đôi khi tốt hơn:
normalized_ids = []
for raw_id in ids:
    if raw_id is None:
        continue

    normalized = raw_id.strip().upper()
    if not normalized:
        continue

    normalized_ids.append(normalized)
~~~

Chọn cách diễn đạt giúp **luồng dữ liệu và quy tắc lỗi** rõ hơn, không phải cách có ít dòng nhất.

### 20.2. Cấu trúc dữ liệu thay đổi độ phức tạp

Nếu phải kiểm tra tồn tại nhiều lần trên hàng trăm nghìn đăng ký, lặp quét O(n) cho mỗi truy vấn có thể tốn kém. Có thể xây một set:

~~~python
enrollment_keys = {
    (entry["student_id"], entry["course_id"])
    for entry in enrollments
}

is_enrolled = (student_id, course_id) in enrollment_keys
~~~

Tra cứu set trung bình O(1) nhưng tốn O(n) bộ nhớ bổ sung để xây; cần tính cả cập nhật dữ liệu và chi phí dựng chỉ mục.

**Mã rõ ràng không chỉ là trình bày vòng lặp, mà còn cần cấu trúc dữ liệu phù hợp với công việc.**

## 21. Ca refactor xuyên suốt: chọn người nhận thông báo khóa học

Xét chức năng chọn người nhận thông báo khi một khóa học đã được công bố.

### 21.1. Đặc tả trước khi sửa mã

Đầu vào:

- **users**: danh sách người dùng, mỗi bản ghi có **id**, **active**, **wants_updates**, **email**.
- **published_course_ids**: tập ID khóa học đã công bố.
- **enrollments**: tập cặp **(user_id, course_id)** thể hiện đăng ký.
- **course_id**: khóa học cần gửi thông báo.

Chỉ chọn người dùng khi:

1. Khóa học đã công bố.
2. Người dùng đang hoạt động.
3. Người dùng đồng ý nhận cập nhật.
4. Email không phải None và không chỉ gồm khoảng trắng.
5. Người dùng đã đăng ký khóa học.

Đầu ra là danh sách **(user_id, normalized_email)** giữ **thứ tự người dùng trong đầu vào**. Email chỉ được **strip khoảng trắng đầu/cuối**; không tuyên bố đã xác thực địa chỉ email hay quyền sở hữu hộp thư.

Giả định miền dữ liệu để so sánh hành vi: mỗi user có đủ khóa cần thiết; email thuộc loại **str hoặc None**; các tập tra cứu hợp lệ; không có yêu cầu tự loại bản ghi người dùng trùng nhau.

### 21.2. Phiên bản lồng sâu

~~~python
def select_recipients_nested(users, published_course_ids, enrollments, course_id):
    recipients = []

    if course_id in published_course_ids:
        for user in users:
            if user["active"]:
                if user["wants_updates"]:
                    if user["email"] is not None:
                        if user["email"].strip() != "":
                            if (user["id"], course_id) in enrollments:
                                recipients.append(
                                    (user["id"], user["email"].strip())
                                )

    return recipients
~~~

Hàm đúng trong miền dữ liệu đã nêu nhưng có nhiều tầng:

- Nhánh công bố bao quanh toàn bộ vòng lặp.
- Các điều kiện từ chối bị thể hiện dưới dạng bao bọc.
- Đường thêm người nhận nằm rất sâu.
- Phép **strip** xuất hiện hai lần trên cùng email khi bản ghi hợp lệ.

Không có nghĩa đây là mã “không thể bảo trì”, nhưng có cơ hội trình bày rõ hơn.

### 21.3. Phiên bản làm phẳng bằng guard và helper có nghĩa

~~~python
def nonempty_email_or_none(email):
    if email is None:
        return None

    normalized = email.strip()
    return normalized if normalized else None


def select_recipients(users, published_course_ids, enrollments, course_id):
    if course_id not in published_course_ids:
        return []

    recipients = []

    for user in users:
        if not user["active"]:
            continue

        if not user["wants_updates"]:
            continue

        email = nonempty_email_or_none(user["email"])
        if email is None:
            continue

        enrollment_key = (user["id"], course_id)
        if enrollment_key not in enrollments:
            continue

        recipients.append((user["id"], email))

    return recipients
~~~

Khác biệt quan trọng:

- **Guard công bố** ở đầu hàm; phần còn lại chỉ chạy khi khóa học hợp lệ.
- Các trường hợp không đủ điều kiện đều đi qua **continue**, không cần lồng sâu.
- **nonempty_email_or_none** nói rõ việc chuẩn hóa chỉ kiểm tra không rỗng.
- **enrollment_key** chỉ rõ ý nghĩa của tuple dùng tra cứu.
- Mỗi email được strip một lần nếu người dùng thỏa hai điều kiện đầu.

### 21.4. Hai phiên bản có giữ nguyên hành vi không?

Trong **miền đầu vào đã đặc tả**, cả hai:

- Trả [] nếu course_id không nằm trong published_course_ids.
- Loại user inactive, không muốn nhận thông báo, email None/rỗng.
- Loại user chưa đăng ký.
- Trả cặp (user_id, email đã strip).
- Giữ thứ tự của danh sách users.
- Giữ cả những bản ghi người dùng lặp lại nếu đầu vào chứa lặp — **không tự deduplicate**.

Phần refactor **không tự sửa chính sách nghiệp vụ**.

Ngoài miền đầu vào, chẳng hạn email có kiểu int, cả hai đều có thể phát sinh lỗi khi gọi strip ở nhánh tương ứng. Nếu muốn thay đổi để xử lý kiểu sai một cách có chủ đích, đó là một **thay đổi hợp đồng cần kiểm thử và xem xét riêng**, không nên âm thầm gộp vào “dọn code”.

## 22. Kiểm thử trước và sau refactor

**Refactor** là thay đổi cấu trúc bên trong mà **không chủ ý thay đổi hành vi quan sát được** trong phạm vi hợp đồng đã định.

Một bước an toàn là viết **characterization tests** cho chức năng hiện tại trước khi sửa.

### 22.1. Kiểm thử tình huống chính

~~~python
def test_select_recipients():
    users = [
        {"id": "u1", "active": True,  "wants_updates": True,  "email": " a@example.org "},
        {"id": "u2", "active": False, "wants_updates": True,  "email": "b@example.org"},
        {"id": "u3", "active": True,  "wants_updates": False, "email": "c@example.org"},
        {"id": "u4", "active": True,  "wants_updates": True,  "email": "  "},
        {"id": "u5", "active": True,  "wants_updates": True,  "email": None},
        {"id": "u6", "active": True,  "wants_updates": True,  "email": "d@example.org"},
    ]

    published_course_ids = {"course-1"}
    enrollments = {
        ("u1", "course-1"),
        ("u2", "course-1"),
        ("u3", "course-1"),
        ("u4", "course-1"),
        ("u5", "course-1"),
    }

    expected = [("u1", "a@example.org")]

    assert select_recipients_nested(
        users, published_course_ids, enrollments, "course-1"
    ) == expected

    assert select_recipients(
        users, published_course_ids, enrollments, "course-1"
    ) == expected

    assert select_recipients(
        users, published_course_ids, enrollments, "course-2"
    ) == []
~~~

Mã kiểm thử này minh họa các hàm đã định nghĩa ở Mục 21; cần để chúng trong cùng phạm vi chạy hoặc import phù hợp. Không cần gọi mạng hoặc gửi email thật để kiểm tra logic chọn người nhận.

### 22.2. Bộ trường hợp cần bổ sung

| Trường hợp | Kết quả cần xác định |
| --- | --- |
| Không có users | Trả [] |
| Khóa chưa công bố | Trả [] |
| User inactive | Không chọn |
| User không muốn cập nhật | Không chọn |
| Email None / chỉ có khoảng trắng | Không chọn |
| Email có khoảng trắng hai đầu | Chọn và strip nếu hợp lệ |
| Không đăng ký khóa học | Không chọn |
| Nhiều user hợp lệ | Giữ đúng thứ tự đầu vào |
| Một user lặp lại trong users | Giữ hoặc bỏ trùng theo hợp đồng, không tự thay |
| User thiếu khóa | Lỗi hoặc cơ chế validation đã quy định |
| Hệ thống gửi email thất bại | Quy tắc lỗi ở bước gửi, khác bước chọn người nhận |

### 22.3. Đừng lẫn refactor và sửa lỗi

Nếu phát hiện phiên bản cũ không kiểm tra email đúng chuẩn RFC, không nên tự mở rộng kiểm tra trong cùng commit rồi gọi toàn bộ thay đổi là refactor. Hãy phân biệt:

1. **Refactor không đổi hành vi**.
2. **Sửa lỗi hoặc thay đổi chính sách** với test mới và yêu cầu được xác nhận.

Sự phân biệt giúp review đánh giá được **rủi ro** và **phạm vi thay đổi**.

## 23. Nhiều nhánh lỗi: chọn cách tổ chức có cấu trúc

Khi hàm vừa xử lý ngoại lệ vừa có nhiều bước nghiệp vụ, lồng nhau có thể tăng vì các khối try/except.

Ví dụ:

~~~python
def fetch_score(client, student_id):
    try:
        response = client.fetch(student_id)
        if response is None:
            return None
        if "score" not in response:
            return None
        return response["score"]
    except TimeoutError:
        return None
~~~

Ở đây **None** có thể nghĩa “không tìm thấy”, “thiếu score” hoặc “timeout”. Mã ngắn và ít lồng nhưng **hợp đồng lỗi mơ hồ**.

Một phương án rõ hơn trong hệ thống cần phân biệt lỗi:

~~~python
class MissingScoreError(Exception):
    pass

def fetch_score(client, student_id):
    response = client.fetch(student_id)

    if response is None or "score" not in response:
        raise MissingScoreError(student_id)

    return response["score"]
~~~

TimeoutError nếu xảy ra sẽ được chuyển lên tầng gọi để áp dụng chính sách retry riêng, thay vì bị đồng nhất với dữ liệu thiếu.

### 23.1. Đừng nuốt ngoại lệ quá rộng

~~~python
try:
    do_everything()
except Exception:
    return None
~~~

Cách này có thể che lỗi lập trình, mất dữ liệu hoặc khiến hệ thống lầm tưởng thao tác đã thất bại “bình thường”. Hãy:

- Bắt **loại lỗi biết cách xử lý**.
- Bảo toàn thông tin đủ để tìm nguyên nhân.
- Không tiết lộ dữ liệu nhạy cảm qua thông báo lỗi.
- Để lỗi chưa xử lý được lan tới tầng có chính sách phù hợp.

### 23.2. Early return và dọn tài nguyên

Với file hoặc kết nối, nên sử dụng cơ chế quản lý tài nguyên:

~~~python
def read_first_line(path):
    with open(path, "r", encoding="utf-8") as stream:
        line = stream.readline()
        if not line:
            return None
        return line.rstrip("\n")
~~~

Khối **with** đóng file theo cơ chế context manager ngay cả khi hàm return từ bên trong. Đây là ví dụ giúp early return **không bỏ quên bước dọn tài nguyên**.

Với giao dịch database, cần ranh giới transaction rõ ràng và chính sách rollback khi có lỗi. Việc trích hàm không tự bảo đảm giao dịch được quản lý đúng.

## 24. Bình luận, docstring và tài liệu hợp đồng

Tên rõ giúp giảm nhu cầu giải thích **“dòng này đang làm gì”**, nhưng bình luận vẫn rất quan trọng để ghi **“vì sao phải làm vậy”**.

### 24.1. Bình luận thừa

~~~python
# Tang count len 1
count += 1
~~~

Bình luận lặp lại y nguyên thao tác và có thể nhanh chóng trở nên lỗi thời.

### 24.2. Bình luận hữu ích

~~~python
# Hệ thống nhận sự kiện trễ tối đa 2 phút; chỉ đóng cửa sổ
# sau khoảng đệm này để tránh bỏ sót các bản ghi đến muộn.
window_close_at = window_end_at + lateness_allowance
~~~

Bình luận giải thích **lý do nghiệp vụ và giả định**, thứ không nhất thiết thể hiện đầy đủ ở một phép cộng.

### 24.3. Docstring cho giao diện công khai

~~~python
def completion_ratio(completed_lessons: int, total_lessons: int) -> float:
    """
    Trả tỷ lệ hoàn tất trong [0, 1].

    Điều kiện:
    - total_lessons phải > 0.
    - 0 <= completed_lessons <= total_lessons.

    Phát sinh ValueError nếu các điều kiện trên không thỏa.
    """
    if total_lessons <= 0:
        raise ValueError("total_lessons phai > 0")
    if not 0 <= completed_lessons <= total_lessons:
        raise ValueError("completed_lessons khong hop le")

    return completed_lessons / total_lessons
~~~

Docstring có giá trị khi người dùng của hàm cần biết:

- Ý nghĩa và phạm vi kết quả.
- Miền hợp lệ của tham số.
- Ngoại lệ.
- Tác dụng phụ.
- Đơn vị dữ liệu.
- Tính nhất quán hoặc yêu cầu về thời gian/phiên bản nếu có.

Không nhất thiết viết một trang tài liệu cho mọi helper nội bộ ba dòng.

## 25. Kiểu dữ liệu, bất biến và cách đặt tên

Tên nên nhất quán với kiểu và miền giá trị:

- **student_ids** thường gợi ý một tập hợp ID.
- **student_id** gợi ý một ID đơn.
- **students_by_id** gợi ý một ánh xạ ID → đối tượng.
- **is_active** gợi ý Boolean.
- **deadline_at** gợi ý thời điểm.
- **timeout_duration** gợi ý khoảng thời gian.

~~~python
students_by_id = {
    "u1": {"name": "Lan"},
    "u2": {"name": "Minh"},
}

student_ids = list(students_by_id)
student_id = "u1"
~~~

### 25.1. Tên không thể thay thế validation

Một biến tên **validated_payload** không chứng minh nó đã được kiểm tra ở mọi đường đi. Nếu dữ liệu đến từ API, database hoặc file, vẫn cần:

- Xác minh kiểu và trường bắt buộc.
- Kiểm tra miền giá trị.
- Bảo vệ quy tắc quyền truy cập.
- Xác định dữ liệu có thể thiếu hoặc null.
- Giới hạn độ lớn đầu vào.

Đây là điểm kết nối trực tiếp với **logic vị từ**, **hợp đồng chương trình** và **an toàn hệ thống**.

### 25.2. Xác định bất biến của một hàm

Ví dụ hàm ghi danh học viên có thể phải bảo đảm:

> Sau khi thành công, học viên không có hơn một bản ghi đăng ký hoạt động cho cùng khóa và số lượng đăng ký không vượt hạn mức.

Một tên đẹp như **enroll_student** không tự bảo đảm điều đó khi có hai yêu cầu đồng thời. Có thể cần **unique constraint**, transaction, kiểm tra điều kiện cạnh tranh hoặc khóa ở tầng dữ liệu.

**Phong cách mã giúp thấy bất biến, còn kiến trúc và cơ sở dữ liệu giúp bảo vệ nó trong hệ thống thực.**

## 26. Code review: nhận xét có căn cứ, không áp đặt máy móc

Một review hiệu quả mô tả **rủi ro cụ thể** thay vì chỉ nói “hàm quá dài” hoặc “tên chưa clean”.

Ví dụ phản hồi hữu ích:

> Hàm này vừa tính điểm vừa gửi email. Nếu email thất bại, người gọi có thể không biết điểm đã lưu thành công. Có thể tách phần tính điểm và phần điều phối gửi thông báo để ranh giới lỗi rõ hơn không?

Hoặc:

> Biến timeout không ghi đơn vị; phía cấu hình dùng mili giây nhưng thư viện HTTP nhận giây. Đề xuất đổi thành timeout_seconds tại điểm gọi và chuyển đổi có kiểm tra.

Những phản hồi này chỉ ra **vì sao** cần sửa và **hành vi nào đang có nguy cơ sai**.

### 26.1. Checklist review đặt tên

- Tên có phản ánh đúng dữ liệu và đơn vị?
- Có tên nào mơ hồ hoặc gây hiểu sai?
- Tên Boolean biểu diễn đúng câu hỏi?
- Có hai thuật ngữ cho cùng khái niệm hoặc một thuật ngữ cho hai khái niệm khác?
- Tên hàm có che giấu tác dụng phụ quan trọng?
- Các giá trị rỗng, null và lỗi được phân biệt?

### 26.2. Checklist review hàm và lồng nhau

- Hàm có mục tiêu chính rõ?
- Có trộn I/O, quy tắc nghiệp vụ và điều phối mà không có lý do?
- Có thể giảm lồng sâu bằng guard/continue mà không đổi hành vi?
- Đã xác định thứ tự đánh giá điều kiện và short-circuit?
- Có nhiều biến trạng thái sống quá lâu?
- Đã chọn cách tách hàm thật sự cải thiện khả năng đọc và kiểm thử?
- Có cần ranh giới transaction, khóa hoặc quản lý tài nguyên?

### 26.3. Quy tắc đội nhóm nên là điểm khởi đầu

Một nhóm có thể dùng cảnh báo “hàm vượt một ngưỡng dòng” hoặc “mức lồng quá sâu” như **tín hiệu xem xét**, không phải quy tắc tự động cho rằng mã sai.

Chỉ số như số dòng, cyclomatic complexity hoặc cognitive complexity cung cấp góc nhìn có ích, nhưng không thay thế việc đọc **ngữ nghĩa, bất biến và giao diện**. Một hàm có độ phức tạp tính toán cao có thể cần trình bày đặc biệt; ngược lại một biểu thức rất ngắn vẫn có thể che rủi ro nghiêm trọng.

## 27. Refactor theo các bước nhỏ, có thể kiểm chứng

Một quy trình thực tế:

1. **Xác định hành vi hiện tại** từ đặc tả, người dùng và kiểm thử.
2. **Viết hoặc bổ sung test** cho đường chính, biên, lỗi và thứ tự kết quả.
3. **Đổi tên** biến/hàm có nghĩa rõ hơn, kiểm tra mọi chỗ gọi.
4. **Làm phẳng điều kiện** bằng guard hoặc continue khi giữ nguyên thứ tự đánh giá và tác dụng phụ.
5. **Trích hàm theo ý định** nếu giúp phân tách trách nhiệm hoặc quy tắc.
6. **Kiểm tra lại kết quả** sau từng thay đổi nhỏ.
7. **Xem lại thời gian và bộ nhớ** nếu cấu trúc dữ liệu hoặc số lần gọi hạ tầng bị thay đổi.
8. **Review phạm vi thay đổi** trước khi đưa vào hệ thống.

### 27.1. Tối ưu code rõ ràng không đồng nghĩa tối ưu Big-O

Việc tách điều kiện thành một hàm nhỏ thường không thay đổi bậc tăng trưởng theo n. Nhưng có thể vô tình tạo thao tác đắt:

~~~python
def is_enrolled(repository, student_id, course_id):
    return repository.exists(student_id, course_id)

def eligible_students(repository, students, course_id):
    return [
        student
        for student in students
        if is_enrolled(repository, student["id"], course_id)
    ]
~~~

Nếu mỗi **repository.exists** truy vấn database một lần, danh sách n người có thể tạo **n lượt truy vấn**. Mã nhìn gọn nhưng hiệu năng I/O kém.

Có thể cần **batch query** hoặc xây set đăng ký trước; lúc đó thêm bước chuẩn bị nhưng giảm số lượt round-trip. Phải giữ đúng quyền truy cập và snapshot dữ liệu khi thay đổi cách truy vấn.

### 27.2. Đo lại sau refactor có liên quan tới cấu trúc dữ liệu

Không nên hứa “refactor luôn làm chương trình nhanh hơn”. Tên tốt và giảm nesting chủ yếu cải thiện **khả năng hiểu và bảo trì**.

Nếu đổi từ vòng quét sang set, từ truy vấn từng dòng sang batch, hoặc từ đệ quy sang lặp, đó còn là một thay đổi **thuật toán/cấu trúc dữ liệu** cần phân tích Big-O, bộ nhớ và hành vi.

## 28. Những lỗi thường gặp khi cố viết mã “sạch”

| Sai lầm | Hậu quả | Cách tiếp cận tốt hơn |
| --- | --- | --- |
| Tên dài nhưng không có ý nghĩa | Người đọc vẫn phải đoán | Dùng từ nghiệp vụ chính xác |
| Đặt tên không nhất quán | Nhầm giữa các khái niệm | Xây dựng từ vựng dùng chung |
| Hàm rất ngắn nhưng làm nhiều việc | Trách nhiệm khó thấy | Xét cohesion, không chỉ số dòng |
| Tách mọi câu lệnh thành helper | Người đọc phải nhảy qua nhiều nơi | Tách theo ý định có nghĩa |
| Tránh mọi early return | Điều kiện lồng sâu, biến result thay đổi liên tục | Dùng guard phù hợp |
| Dùng early return tùy tiện | Bỏ qua dọn tài nguyên hoặc ghi trạng thái | Quản lý tài nguyên và bất biến |
| Gộp mọi điều kiện vào một dòng | Khó thấy quy tắc và thứ tự ưu tiên | Đặt tên cho chính sách, dùng ngoặc |
| Đổi thứ tự kiểm tra khi refactor | Thay đổi ngoại lệ, I/O hoặc quyền | Giữ short-circuit và thứ tự bắt buộc |
| Dùng try/except quá rộng | Nuốt lỗi và che bug | Bắt ngoại lệ cụ thể |
| Dùng None cho mọi thất bại | Không phân biệt dữ liệu thiếu và lỗi hạ tầng | Định nghĩa hợp đồng lỗi |
| Bình luận lặp lại code | Nhiễu và có thể lỗi thời | Giải thích vì sao, không chỉ làm gì |
| Đổi tên hàm nhưng không sửa hành vi | Tên hứa quá mức | Đặt tên theo bảo đảm thật |
| Refactor đồng thời đổi nghiệp vụ | Khó biết lỗi do đâu | Tách commit/thay đổi |
| Chỉ kiểm thử happy path | Bỏ sót dữ liệu thiếu, quyền, lỗi mạng | Kiểm thử nhánh và trường hợp biên |
| Làm code gọn nhưng thêm N+1 queries | Tăng độ trễ và tải DB | Đo end-to-end, batch khi phù hợp |
| Xem lint là bằng chứng mã đúng | Có thể qua lint nhưng sai chính sách | Kết hợp test, review, type check |
| Dùng một ngưỡng dòng cho mọi hàm | Đưa ra refactor vô nghĩa | Dùng số dòng như tín hiệu |

## 29. Bài tập thực hành

### Bài 1 — Đổi tên

Đề xuất tên rõ hơn cho những biến sau trong chức năng ghi danh:

~~~python
a = 5       # Hạn mức đăng ký đang hoạt động
b = 3       # Số đăng ký đang hoạt động
c = b < a   # Có thể đăng ký thêm hay không
~~~

Giải thích vì sao tên mới giúp tránh nhầm.

### Bài 2 — Đơn vị

Một hàm nhận tham số **timeout=5000**, trong khi thư viện được gọi nhận thời gian bằng giây. Hãy đề xuất tên tham số và bước chuyển đổi an toàn.

### Bài 3 — Boolean

Hai biểu thức sau có tương đương không?

~~~python
a = is_admin or (is_owner and not is_blocked)
b = (is_admin or is_owner) and not is_blocked
~~~

Nêu một tổ hợp giá trị làm kết quả khác nhau.

### Bài 4 — Độ dài hàm

Một hàm 12 dòng vừa kiểm tra thanh toán, ghi database, gửi email và bắt mọi ngoại lệ bằng **except Exception**. Một hàm 40 dòng khác thực hiện một thuật toán duyệt đồ thị có tên biến rõ, không I/O và có một bất biến nhất quán. Hàm nào đáng xem xét refactor trước? Vì sao không thể trả lời chỉ bằng số dòng?

### Bài 5 — Giảm nesting

Viết lại hàm dưới bằng guard clauses:

~~~python
def can_access(user, document):
    if user is not None:
        if document is not None:
            if user["active"]:
                if document["published"]:
                    return document["id"] in user["allowed_document_ids"]
    return False
~~~

### Bài 6 — Continue

Viết hàm trả danh sách ID người dùng đang hoạt động, đồng ý nhận email và không bị chặn. Dùng vòng for cùng continue để giữ phần xử lý chính chỉ một mức lề.

### Bài 7 — Hợp đồng lỗi

Một hàm truy vấn trả None khi không tìm thấy, khi timeout và khi server trả dữ liệu sai. Nêu ít nhất hai vấn đề của thiết kế và đề xuất hợp đồng rõ hơn.

### Bài 8 — Refactor không đổi hành vi

Trong ca thông báo ở Mục 21, nếu dữ liệu users có hai bản ghi cùng ID và cùng email, việc tự thêm **set** để deduplicate kết quả có còn là refactor không? Vì sao?

### Bài 9 — Chi phí ẩn

Một hàm lọc n học viên gọi API kiểm tra quyền từng học viên. Dù chỉ có một vòng for, vì sao có thể chậm? Cần những thông tin nào để đánh giá thực tế?

### Bài 10 — Đặt tên theo miền

Hệ thống có **course_id**, **lesson_id** và **student_id**. Một tham số đặt tên **id** dùng trong hàm truy vấn quan hệ giữa hai loại đối tượng. Đề xuất tên rõ hơn và giải thích rủi ro khi truyền nhầm.

### Bài 11 — Kiểm thử biên

Hãy liệt kê ít nhất sáu ca kiểm thử cần có trước khi refactor hàm chọn người nhận thông báo ở Mục 21.

### Bài 12 — Độ lồng nhau và điều kiện ngắn mạch

Vì sao đoạn sau có thể gây lỗi?

~~~python
def is_active_user(user):
    if user["active"] and user is not None:
        return True
    return False
~~~

Viết phiên bản rõ và đúng hơn.

### Bài 13 — Tài liệu

Một bình luận ghi “cộng 1 vào biến count” ngay trước **count += 1**. Hãy thay bằng một bình luận chỉ thực sự có ích khi quy tắc nghiệp vụ khác thường, hoặc giải thích vì sao nên xóa.

### Bài 14 — Gợi ý code review

Viết một nhận xét review ngắn, có lý do kỹ thuật, cho đoạn:

~~~python
def update_user(user_id, db, mailer):
    user = db.get(user_id)
    user["status"] = "active"
    db.save(user)
    mailer.send_activation(user)
~~~

Giả sử có thể xảy ra lỗi gửi mail sau khi database đã ghi.

### Bài 15 — Quy tắc đội nhóm

Một nhóm muốn đặt luật: “Mọi hàm phải không quá 15 dòng; mọi if chỉ tối đa hai tầng.” Nêu lợi ích của việc có ngưỡng cảnh báo, hạn chế nếu áp dụng tuyệt đối và cách thiết kế tiêu chuẩn review linh hoạt hơn.

## 30. Gợi ý lời giải

**Bài 1.** Có thể dùng **max_active_enrollments**, **active_enrollment_count**, **can_enroll**. Hai số nguyên có vai trò rõ: hạn mức và số hiện tại; Boolean phản ánh câu hỏi “còn được đăng ký không?”.

**Bài 2.** Dùng **timeout_ms** hoặc **request_timeout_ms** ở nơi nhận dữ liệu, sau đó đổi sang giây bằng **timeout_seconds = timeout_ms / 1000** và kiểm tra miền không âm/các giới hạn liên quan trước khi gọi thư viện. Không đổi tên đơn thuần mà quên phép chuyển đổi.

**Bài 3.** Không tương đương. Nếu is_admin=True, is_owner=False, is_blocked=True thì **a=True**, **b=False**. Biểu thức thứ hai từ chối mọi tài khoản bị chặn; biểu thức đầu cho admin vượt kiểm tra block.

**Bài 4.** Hàm 12 dòng đáng xem kỹ vì trộn nhiều tác dụng phụ và nuốt ngoại lệ; độ dài ngắn không làm nó rõ hơn. Hàm 40 dòng có thể hợp lý nếu có một trách nhiệm và bất biến dễ chứng minh. Cần đọc nội dung thật để quyết định.

**Bài 5.** Một phiên bản:

~~~python
def can_access(user, document):
    if user is None or document is None:
        return False
    if not user["active"]:
        return False
    if not document["published"]:
        return False
    return document["id"] in user["allowed_document_ids"]
~~~

**Bài 6.** Ví dụ:

~~~python
def eligible_user_ids(users):
    result = []
    for user in users:
        if not user["active"]:
            continue
        if not user["wants_email"]:
            continue
        if user["blocked"]:
            continue
        result.append(user["id"])
    return result
~~~

**Bài 7.** Người gọi không biết nên hiển thị “không tìm thấy”, retry hay cảnh báo lỗi dữ liệu. Có thể định nghĩa **None chỉ nghĩa không tìm thấy**, **TimeoutError** cho timeout, **DataFormatError** hoặc một kiểu lỗi phù hợp cho dữ liệu không hợp lệ; tầng gọi xử lý từng trường hợp theo chính sách.

**Bài 8.** Không, nếu hợp đồng cũ giữ cả các dòng trùng. Deduplicate thay đổi độ dài/thứ tự hoặc nội dung kết quả quan sát được, nên là một thay đổi chính sách riêng cần được quyết định và kiểm thử.

**Bài 9.** Vì có thể có **n lượt gọi mạng**, mỗi lượt tốn độ trễ đáng kể; tổng thời gian có thể lớn ngay cả khi số vòng là O(n). Cần biết độ trễ API, có được batching/concurrency không, rate limit, dữ liệu trả về, chính sách lỗi, cache và n thực tế.

**Bài 10.** Dùng **course_id** và **lesson_id** cho từng tham số riêng thay vì **id**. Nếu hai ID cùng kiểu chuỗi, trình kiểm tra kiểu có thể không phát hiện việc đảo chúng; tên có nghĩa và kiểu định danh riêng có thể giúp giảm lỗi.

**Bài 11.** Các ca tối thiểu: course chưa công bố; danh sách users rỗng; user inactive; không đồng ý nhận cập nhật; email None; email chỉ có khoảng trắng; chưa đăng ký; email cần strip; nhiều người hợp lệ và thứ tự; ID trùng; dữ liệu thiếu khóa theo hợp đồng.

**Bài 12.** Phép truy cập **user["active"]** diễn ra trước khi kiểm tra **user is not None**, nên với user=None sẽ gây TypeError. Phiên bản đúng:

~~~python
def is_active_user(user):
    return user is not None and bool(user["active"])
~~~

Trong phiên bản này, **bool(...)** nêu rõ kết quả Boolean. Nếu hợp đồng đòi trường **active** chính xác là bool, cần validation phù hợp thay vì tự chuyển mọi giá trị truthy.

**Bài 13.** Nếu không có lý do đặc biệt, xóa bình luận lặp lại phép toán. Nếu biến đếm cần cộng ở một thời điểm không hiển nhiên, bình luận nên ghi **lý do**, ví dụ “Chỉ tăng bộ đếm sau khi giao dịch xác nhận thành công để không tính bản ghi thất bại”.

**Bài 14.** Ví dụ: “Hàm đã lưu status=active trước khi gửi mail. Nếu mailer.send_activation thất bại, người dùng vẫn active nhưng người gọi có thể hiểu toàn tác vụ thất bại. Nên định nghĩa ranh giới trạng thái và cơ chế retry/outbox hoặc trạng thái gửi mail riêng, rồi kiểm thử tình huống lỗi gửi.”

**Bài 15.** Ngưỡng số dòng và mức lồng giúp phát hiện nơi cần xem xét, nhưng nếu áp dụng tuyệt đối có thể ép tách những thuật toán dễ hiểu thành nhiều helper gây phân mảnh hoặc đổi luồng kiểm soát không an toàn. Nên dùng ngưỡng làm **cảnh báo**, kết hợp đánh giá **cohesion, ý nghĩa tên, độ phức tạp nhận thức, hợp đồng, test và số lần truy cập I/O**.

## 31. Danh sách tự kiểm tra trước khi hoàn tất một thay đổi

### Đặt tên

- [ ] Tên biến có chỉ ra **vai trò và loại dữ liệu**?
- [ ] Thuật ngữ nghiệp vụ có nhất quán trong cùng mô-đun?
- [ ] Thời gian, tiền, dung lượng và tỷ lệ có **đơn vị rõ ràng**?
- [ ] Tên Boolean có phản ánh câu hỏi cụ thể và tránh phủ định kép?
- [ ] Tên hàm có phản ánh đúng **bảo đảm** và **tác dụng phụ**?
- [ ] Có tên nào chỉ khác nhau bằng số hoặc những chữ viết tắt khó hiểu?
- [ ] Có tên quá dài nhưng lặp lại thông tin đã có ở phạm vi lớp/mô-đun?

### Hàm

- [ ] Hàm có **một mục đích chính** và ranh giới trách nhiệm hợp lý?
- [ ] Người đọc có thể hiểu luồng chính ở cùng mức trừu tượng?
- [ ] Có trộn quy tắc nghiệp vụ với I/O mà không có lý do?
- [ ] Đầu vào, đầu ra, lỗi và bất biến đã rõ?
- [ ] Việc tách helper có tăng khả năng đọc/kiểm thử thay vì tạo quá nhiều lần nhảy?
- [ ] Có tham số cờ hoặc tham số cùng kiểu dễ bị đảo thứ tự?
- [ ] Có sinh cấu trúc dữ liệu/copy không cần thiết?

### Mức lồng nhau

- [ ] Các điều kiện từ chối có thể dùng **guard/continue**?
- [ ] Thứ tự kiểm tra có bảo vệ dữ liệu thiếu và giữ short-circuit?
- [ ] Biểu thức Boolean quan trọng có ngoặc hoặc tên chính sách rõ?
- [ ] Có đường return nào bỏ qua dọn tài nguyên hoặc ranh giới transaction?
- [ ] Có vòng lặp lồng thể hiện đúng bản chất bài toán hay có cấu trúc dữ liệu tốt hơn?
- [ ] Có lạm dụng try/except hoặc gom mọi lỗi thành None?

### Xác minh

- [ ] Có test đường chính, biên và lỗi?
- [ ] Đã phân biệt **refactor** với **thay đổi hành vi**?
- [ ] Đã kiểm tra output order, giá trị rỗng, dữ liệu trùng và ngoại lệ?
- [ ] Nếu số lần truy vấn hoặc thao tác dữ liệu thay đổi, đã đánh giá **Big-O/I/O**?
- [ ] Mọi thay đổi liên quan quyền và cập nhật đồng thời đã được xem xét?
- [ ] Code review chỉ ra **rủi ro cụ thể**, không chỉ phán xét phong cách?

## 32. Tổng kết

**Đặt tên** làm rõ ý nghĩa dữ liệu, quy tắc nghiệp vụ, đơn vị và phạm vi. **Độ dài hàm** chỉ là một tín hiệu; điều quan trọng hơn là mỗi hàm có mục tiêu rõ, tính kết dính tốt, hợp đồng dễ hiểu và mức trừu tượng nhất quán. **Mức lồng nhau** tác động tới gánh nặng nhận thức; guard clause, early return, continue và các helper có ý nghĩa có thể đưa đường xử lý chính ra khỏi nhiều tầng điều kiện.

Mã rõ ràng không được đánh đổi với tính đúng. Khi refactor cần bảo vệ **thứ tự đánh giá**, **ngoại lệ**, **tác dụng phụ**, **thứ tự kết quả** và **bất biến dữ liệu** bằng kiểm thử. Mã dễ đọc cũng phải được xem xét cùng cấu trúc dữ liệu, độ phức tạp, RAM, I/O, mạng và tính nhất quán database.

Thay vì áp đặt “mọi hàm ngắn hơn X dòng” hay “mọi if không quá Y tầng”, hãy đặt câu hỏi: **“Người đọc có hiểu đúng ý định và điều kiện của mã này không, có thể kiểm chứng hành vi của nó không, và thay đổi tiếp theo có làm tăng rủi ro hiểu sai hay không?”** Đó là nền tảng của một phong cách viết mã rõ ràng, có thể bảo trì và phù hợp với hệ thống thực tế.

