# Hợp thành chức năng và tránh lặp lại quy tắc xử lý

Trong một nền tảng học tập, người dùng có thể ghi danh khóa học từ trang web, ứng dụng di động hoặc một API dành cho đối tác. Cả ba kênh đều phải tuân thủ những quy tắc giống nhau: tài khoản phải hoạt động, khóa học phải được công bố, người học chưa ghi danh trước đó và khóa học còn chỗ. Nếu mỗi kênh tự sao chép bốn điều kiện vào mã của mình, một thay đổi nhỏ trong quy định ghi danh có thể dẫn đến ba kết quả khác nhau.

**Hợp thành chức năng (function composition)** là cách xây hành vi phức tạp bằng việc ghép những chức năng nhỏ, có hợp đồng và ý nghĩa rõ ràng. **Tránh lặp lại quy tắc xử lý** là cách giữ cho mỗi quyết định nghiệp vụ có một nơi được định nghĩa có thẩm quyền, thay vì rải những bản sao dễ lệch nhau khắp hệ thống.

Hai ý tưởng này liên quan chặt chẽ nhưng **không đồng nhất**: tách mã thành nhiều hàm không tự xóa được sự lặp lại; dùng lại một hàm cũng chưa chắc tạo ra một quy trình đúng. Mục tiêu là tìm được **ranh giới chức năng hợp lý**, **dòng dữ liệu minh bạch** và **bất biến nghiệp vụ thống nhất**.

Bài thuộc chương **Hàm và mô-đun** của **COMPUTER_SCIENCE_FUNDAMENTALS**, kết nối tư duy tính toán, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp với việc tổ chức chương trình chạy trên hệ điều hành, mạng, cơ sở dữ liệu và những bài toán thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích phép **hợp thành hàm** \(f\circ g\) và điều kiện tương thích giữa đầu ra của hàm này với đầu vào của hàm khác.
2. Phân biệt **hàm thuần**, **hàm có tác dụng phụ**, **hàm điều phối** và **mô-đun chứa chính sách nghiệp vụ**.
3. Phát hiện sự lặp lại về **tri thức/quy tắc**, không chỉ các dòng mã giống nhau.
4. Thiết kế các hàm có **hợp đồng đầu vào–đầu ra**, điều kiện tiên quyết, điều kiện hậu nghiệm và ngoại lệ được xác định.
5. Xây dựng **pipeline** từ các chức năng nhỏ, giữ đúng thứ tự biến đổi và xử lý lỗi.
6. Tách **kiểm tra khả năng ghi danh** khỏi **thực hiện ghi danh có cập nhật cơ sở dữ liệu**.
7. Tránh các lỗi như sao chép quy tắc giữa API và giao diện, trừu tượng hóa quá sớm, hàm dùng nhiều cờ và chức năng trung tâm biết quá nhiều thứ.
8. Đánh giá chi phí gọi hàm, sao chép dữ liệu, I/O, số truy vấn và tính nhất quán khi hợp thành.
9. Viết kiểm thử đơn vị, kiểm thử hợp đồng và kiểm thử tích hợp để bảo vệ việc tái sử dụng.
10. Đưa ra quyết định **khi nào nên trích hàm**, **khi nào nên chia mô-đun** và **khi nào không nên cố gắng gom hai đoạn mã tương tự**.

## 2. Vì sao sao chép quy tắc nguy hiểm hơn sao chép vài dòng?

Xét hai nơi đều kiểm tra một học viên có được ghi danh không.

Ở API:

~~~python
def can_enroll_from_api(user, course, active_enrollments):
    return (
        user["active"]
        and course["published"]
        and not active_enrollments
        and course["enrollment_count"] < course["capacity"]
    )
~~~

Ở một tác vụ chạy theo lô:

~~~python
def can_enroll_from_batch(user, course, active_enrollments):
    return (
        user["active"]
        and course["published"]
        and not active_enrollments
        and course["enrollment_count"] <= course["capacity"]
    )
~~~

Hai phiên bản chỉ khác một ký hiệu: **<** và **<=**. Nhưng khi số người đã ghi danh bằng đúng sức chứa, API từ chối còn batch lại cho phép. Đây là một **sự lệch quy tắc nghiệp vụ**, không phải chỉ là khác biệt về phong cách.

Nếu đội ngũ bổ sung chính sách “tài khoản bị khóa không được ghi danh”, việc sửa tất cả bản sao trở nên dễ thiếu sót. Hệ quả có thể bao gồm:

- Kênh web và API cho kết quả khác nhau.
- Kiểm thử một kênh không bảo vệ kênh còn lại.
- Khó biết phiên bản nào phản ánh quy tắc được phê duyệt.
- Lỗ hổng phân quyền hoặc sai lệch dữ liệu phát sinh từ một bản sao cũ.
- Việc giải thích lý do từ chối cho người dùng thiếu nhất quán.

**Quy tắc nên có một nơi định nghĩa có thẩm quyền, còn các kênh gọi lại quy tắc ấy.** Tuy nhiên, nơi kiểm tra trên giao diện có thể chỉ để hỗ trợ trải nghiệm; hệ thống xử lý ghi cuối cùng vẫn phải kiểm tra với dữ liệu đáng tin cậy.

## 3. Hiểu đúng nguyên tắc DRY

**DRY — Don't Repeat Yourself** thường được hiểu ngắn là “đừng lặp lại code”. Diễn giải hữu ích hơn là **không duy trì cùng một tri thức hoặc quy tắc tại nhiều nơi độc lập**.

Cần phân biệt hai tình huống.

### 3.1. Trùng nhau về cú pháp

~~~python
def square(x):
    return x * x

def calculate_area_of_square(side):
    return side * side
~~~

Hai dòng có phép nhân giống nhau nhưng **ý nghĩa có thể khác**: bình phương một số và tính diện tích hình vuông. Việc gom vào một hàm đôi khi có ích, đôi khi lại che khuất từ vựng của từng miền.

### 3.2. Trùng nhau về quy tắc nghiệp vụ

~~~python
# Tại API ghi danh:
if active_count >= enrollment_limit:
    reject("full")

# Tại tác vụ import:
if active_count >= enrollment_limit:
    reject("full")
~~~

Hai điều kiện mô tả **cùng một chính sách hạn mức**. Khi chính sách đổi, cả hai phải đổi. Đây là dấu hiệu mạnh nên thống nhất một hàm/chính sách chung.

### 3.3. Quy tắc “hai đoạn giống nhau” không đủ để quyết định

Hãy hỏi:

1. Chúng biểu diễn **cùng một khái niệm** hay chỉ tình cờ giống thao tác?
2. Chúng có khả năng thay đổi **cùng một lý do** không?
3. Nếu một quy tắc đổi, có phải cả hai đều cần đổi?
4. Nếu gom lại, tên và hợp đồng chung có còn rõ không?
5. Việc dùng chung có khiến hai miền nghiệp vụ **phụ thuộc không cần thiết** vào nhau không?

**DRY là quản lý tri thức; trừu tượng hóa là công cụ thực hiện.** Không phải mọi câu lệnh giống nhau đều phải đi qua một helper chung.

## 4. Hợp thành hàm từ góc nhìn toán học

Giả sử:

\[
g:A\rightarrow B,\qquad f:B\rightarrow C.
\]

Hợp thành **f sau g** được ký hiệu:

\[
(f\circ g)(x)=f(g(x)).
\]

Dữ liệu đi qua các bước:

~~~mermaid
flowchart LR
    A["Đầu vào x thuộc A"] --> G["g: A → B"]
    G --> B["Giá trị thuộc B"]
    B --> F["f: B → C"]
    F --> C["Kết quả thuộc C"]
~~~

Để phép hợp thành có nghĩa, **đầu ra của g phải thuộc miền giá trị mà f chấp nhận**.

Ví dụ:

~~~python
def normalize_course_code(raw_code: str) -> str:
    return raw_code.strip().upper().replace(" ", "-")

def require_nonempty_code(normalized_code: str) -> str:
    if not normalized_code:
        raise ValueError("Ma khoa hoc khong duoc rong")
    return normalized_code

def parse_course_code(raw_code: str) -> str:
    return require_nonempty_code(normalize_course_code(raw_code))


print(parse_course_code(" cs 101 "))  # CS-101
~~~

Ở đây:

- **g** = normalize_course_code, biến chuỗi thô thành chuỗi đã chuẩn hóa.
- **f** = require_nonempty_code, kiểm tra chuỗi chuẩn hóa không rỗng.
- **f∘g** = parse_course_code.

### 4.1. Thứ tự hợp thành có thể thay đổi kết quả

Nếu kiểm tra không rỗng **trước** khi strip, chuỗi chứa toàn dấu cách vẫn không rỗng ở bước kiểm tra đầu:

~~~python
raw_code = "   "
print(bool(raw_code))         # True
print(bool(raw_code.strip())) # False
~~~

Vì vậy:

\[
f(g(x))\neq g(f(x))
\]

nói chung. **Phép hợp thành không có tính giao hoán**.

### 4.2. Tính kết hợp

Với các hàm thích hợp:

\[
h\circ(g\circ f)=(h\circ g)\circ f.
\]

Nếu cùng áp dụng f, rồi g, rồi h lên một giá trị, cách **nhóm dấu ngoặc** không làm thay đổi kết quả toán học. Nhưng thứ tự áp dụng f–g–h vẫn phải được giữ.

Trong chương trình có **I/O, trạng thái, ngoại lệ hoặc bất đồng bộ**, việc nhóm các lời gọi thường đòi hỏi điều kiện cụ thể về thời điểm và cách thực thi; không nên tùy tiện đổi thứ tự tác dụng phụ chỉ dựa trên công thức đại số của hàm thuần.

### 4.3. Hàm đồng nhất

Hàm đồng nhất là:

\[
id_A(x)=x.
\]

Với kiểu tương thích:

\[
id\circ f=f,\qquad f\circ id=f.
\]

Ý tưởng này hữu ích khi thiết kế pipeline có bước chuyển đổi tùy chọn, nhưng không phải lý do để tạo những hàm wrapper không có giá trị trong mọi tình huống.

## 5. Điều kiện quan trọng nhất: hợp đồng giữa các hàm

Một hàm không chỉ có tên. Nó còn có **hợp đồng**:

- **Đầu vào:** Kiểu và ý nghĩa tham số.
- **Điều kiện tiên quyết:** Điều kiện để lời gọi hợp lệ.
- **Đầu ra:** Kiểu, đơn vị và ý nghĩa kết quả.
- **Điều kiện hậu nghiệm:** Điều gì được bảo đảm khi hàm hoàn tất thành công.
- **Tác dụng phụ:** Có thay đổi trạng thái, ghi tệp, truy vấn database hoặc gọi mạng không?
- **Lỗi:** Những trường hợp nào trả về giá trị báo lỗi, những trường hợp nào phát sinh ngoại lệ?

Ví dụ:

~~~python
def calculate_completion_ratio(completed: int, total: int) -> float:
    """
    Trả tỷ lệ hoàn tất trong [0, 1].

    Điều kiện:
    - total > 0.
    - 0 <= completed <= total.

    Phát sinh ValueError nếu điều kiện không thỏa.
    """
    if total <= 0:
        raise ValueError("total phai duong")
    if not 0 <= completed <= total:
        raise ValueError("completed ngoai khoang")

    return completed / total
~~~

Hàm trả float thuộc [0,1] nếu đầu vào hợp lệ. Một bước tiếp theo muốn nhận **phần trăm [0,100]** phải chuyển đơn vị; không được ngầm coi ratio và percent là một.

### 5.1. Bề mặt hợp đồng nên nhỏ nhưng đủ nghĩa

So sánh:

~~~python
def calculate_fee(x, a, b, c):
    ...
~~~

với:

~~~python
def calculate_final_fee(base_fee, discount_ratio, tax_ratio):
    ...
~~~

Tên rõ hơn, nhưng vẫn cần đặc tả:

- ratio thuộc [0,1] hay [0,100]?
- Thuế áp trước hay sau giảm giá?
- Có giới hạn làm tròn không?
- Dùng số thực hay số thập phân chính xác cho tiền tệ?

**Tên tốt giảm đoán mò; hợp đồng chính xác loại bỏ những mơ hồ còn lại.**

## 6. Hàm thuần: một nền tảng để hợp thành an toàn

Một **hàm thuần (pure function)** thường được hiểu là hàm:

1. Với cùng đầu vào, cho cùng đầu ra.
2. Không tạo tác dụng phụ có thể quan sát được bên ngoài.

~~~python
def is_enrollment_full(active_count: int, capacity: int) -> bool:
    return active_count >= capacity
~~~

Khi đầu vào được giả định hợp lệ và không có trạng thái bên ngoài thay đổi, hàm trả cùng kết quả cho cùng đối số.

Ngược lại:

~~~python
def enroll_student(repository, student_id, course_id):
    repository.insert_enrollment(student_id, course_id)
~~~

hàm này ghi dữ liệu, là **tác dụng phụ**. Nó có thể phát sinh lỗi khi database không sẵn sàng, khi khóa học đã đầy hoặc khi hai yêu cầu cạnh tranh.

### 6.1. Vì sao hàm thuần dễ hợp thành?

- Dễ kiểm thử bằng dữ liệu đầu vào/đầu ra.
- Ít phụ thuộc vào thứ tự gọi và trạng thái ẩn.
- Dễ tái sử dụng trong API, CLI, tác vụ nền và kiểm thử.
- Có thể lưu cache trong điều kiện đúng nếu kết quả phụ thuộc đầy đủ vào đầu vào.
- Dễ suy luận về bất biến và đầu ra mong đợi.

### 6.2. Không nhất thiết phải biến mọi thứ thành hàm thuần

Ứng dụng thực tế phải đọc dữ liệu và ghi kết quả. Mục tiêu là **đưa quy tắc thuần vào những đơn vị có hợp đồng rõ**, rồi để **hàm điều phối** quản lý I/O, giao dịch, retry và xử lý lỗi.

Một chương trình tốt có thể có:

- **Lõi nghiệp vụ:** những phép tính và quyết định có thể kiểm thử độc lập.
- **Lớp điều phối:** kết hợp nhiều quyết định, gọi những cổng I/O cần thiết.
- **Lớp hạ tầng:** triển khai truy cập database, file hoặc HTTP.

Đó là một hướng thiết kế hữu ích, **không phải bộ lớp bắt buộc** cho mọi script nhỏ.

## 7. Hợp thành từng bước thành pipeline

**Pipeline** là chuỗi biến đổi, trong đó đầu ra của bước trước trở thành đầu vào của bước sau.

Ví dụ chuẩn hóa mã khóa học và xây khóa lưu trữ:

~~~python
def strip_code(raw: str) -> str:
    return raw.strip()

def uppercase_code(code: str) -> str:
    return code.upper()

def replace_spaces(code: str) -> str:
    return code.replace(" ", "-")

def to_storage_key(code: str) -> str:
    return f"course:{code}"

def prepare_course_key(raw: str) -> str:
    stripped = strip_code(raw)
    upper = uppercase_code(stripped)
    normalized = replace_spaces(upper)

    if not normalized:
        raise ValueError("Ma khoa hoc rong")

    return to_storage_key(normalized)


print(prepare_course_key(" cs 101 "))  # course:CS-101
~~~

Các tên trung gian làm rõ **đường đi của dữ liệu** và là những điểm dễ quan sát khi debug.

### 7.1. Cách viết lồng lời gọi

~~~python
key = to_storage_key(
    replace_spaces(
        uppercase_code(
            strip_code(" cs 101 ")
        )
    )
)
~~~

Đây vẫn là hợp thành, nhưng chuỗi lồng sâu có thể khó đọc, nhất là nếu mỗi bước có thêm tham số hoặc ngoại lệ khác nhau.

### 7.2. Không có một cú pháp pipeline tốt nhất cho mọi tình huống

- **Biến trung gian:** rõ luồng, dễ đặt breakpoint, dễ ghi log có kiểm soát.
- **Lồng lời gọi:** ngắn gọn khi chỉ có 2–3 bước đơn giản.
- **Helper compose:** hữu ích khi nhiều hàm có cùng kiểu đầu vào/đầu ra và cần ghép linh hoạt.
- **Lớp pipeline chuyên dụng:** chỉ đáng giá nếu cần cấu hình, xử lý lỗi, quan sát hoặc triển khai nhiều biến thể phức tạp.

Chọn cách thể hiện khiến **hợp đồng và lỗi dễ hiểu nhất**, không chỉ ít ký tự nhất.

## 8. Một helper compose đơn giản

Ta có thể viết một helper hợp thành hai hàm:

~~~python
from collections.abc import Callable
from typing import TypeVar

A = TypeVar("A")
B = TypeVar("B")
C = TypeVar("C")

def compose(
    outer: Callable[[B], C],
    inner: Callable[[A], B],
) -> Callable[[A], C]:
    def combined(value: A) -> C:
        return outer(inner(value))
    return combined


def trim(text: str) -> str:
    return text.strip()

def shout(text: str) -> str:
    return text.upper()

normalize = compose(shout, trim)

print(normalize("  hello "))  # HELLO
~~~

**compose(outer, inner)** chạy **inner trước, outer sau**. Cú pháp kiểu trên mang tính minh họa của Python có hỗ trợ generic theo typing thông dụng.

### 8.1. Khi nào không nên dùng helper tổng quát?

Đoạn:

~~~python
def normalize_name(raw_name):
    return raw_name.strip().title()
~~~

đã rất rõ. Thay nó bằng một bộ kết hợp hàm nhiều tầng chỉ để biểu diễn hai phép chuyển đổi có thể làm mã **trừu tượng hóa quá mức**.

Helper compose hữu ích nhất khi:

- Có nhiều bước **độc lập** và thật sự cần kết hợp lại.
- Kiểu/đơn vị của các bước tương thích.
- Quy tắc truyền lỗi được quy định.
- Người trong nhóm hiểu cách đọc pipeline.

**Không tạo abstraction chỉ vì có thể tạo.**

## 9. Ghép hàm không tự động bảo đảm đúng kiểu

Xét:

~~~python
def parse_limit(text: str) -> int:
    return int(text)

def percent_of_limit(limit: int) -> float:
    return limit / 100

def label_percentage(value: float) -> str:
    return f"{value:.0%}"
~~~

Pipeline hợp lệ:

~~~python
def display_limit_percentage(raw_text: str) -> str:
    limit = parse_limit(raw_text)
    ratio = percent_of_limit(limit)
    return label_percentage(ratio)

print(display_limit_percentage("75"))  # 75%
~~~

Nhưng nếu thay **parse_limit** bằng một hàm trả dictionary, bước **percent_of_limit** sẽ không còn nhận loại dữ liệu mà nó mong đợi. Kiểu dữ liệu và kiểm tra đầu vào giúp phát hiện lỗi này.

### 9.1. Phân biệt kiểu với ý nghĩa

Hai giá trị đều là int nhưng khác đơn vị:

~~~python
timeout_ms = 5000
timeout_seconds = 5
~~~

Một hàm nhận **seconds** có thể vẫn chạy khi nhận **milliseconds** vì cả hai là số. Lỗi không nằm ở kiểu runtime mà ở **ngữ nghĩa của hợp đồng**.

Nên dùng tên và kiểu có khả năng phân biệt đơn vị:

~~~python
from datetime import timedelta

def should_retry(elapsed: timedelta, timeout: timedelta) -> bool:
    return elapsed < timeout
~~~

### 9.2. Không cố ép tương thích bằng chuyển kiểu tùy tiện

Nếu bước tiếp theo cần **ID khóa học** mà bước trước trả **tên hiển thị**, chuyển kiểu str không sửa được sai lệch. Cần xác định một phép **tra cứu/ánh xạ đúng ngữ nghĩa** hoặc sửa thiết kế pipeline.

## 10. Lỗi trong pipeline: thất bại ở bước nào?

Giả sử pipeline:

~~~text
Chuỗi nhận từ API
  -> chuẩn hóa
  -> kiểm tra định dạng
  -> tìm khóa học
  -> kiểm tra quyền
  -> thực hiện ghi danh
~~~

Các lỗi có bản chất khác nhau:

| Bước | Ví dụ lỗi | Cách xử lý điển hình |
| --- | --- | --- |
| Chuẩn hóa | Đầu vào không phải chuỗi | Trả lỗi đầu vào |
| Kiểm tra định dạng | Mã rỗng hoặc sai cấu trúc | Trả lỗi validation |
| Tìm khóa học | Không có ID tương ứng | Báo không tìm thấy |
| Kiểm tra quyền | Tài khoản bị khóa | Từ chối theo chính sách |
| Ghi database | Xung đột ghi, kết nối thất bại | Giao dịch, retry có kiểm soát |
| Gửi thông báo | Dịch vụ ngoài tạm lỗi | Retry theo chính sách riêng |

Nếu mọi bước đều chỉ trả **None** khi thất bại, nơi gọi khó phân biệt **đầu vào sai**, **không có dữ liệu** và **lỗi hạ tầng**.

### 10.1. Dùng ngoại lệ có chủ đích

~~~python
class InvalidCourseCode(ValueError):
    pass

def require_nonempty_code(code: str) -> str:
    if not code:
        raise InvalidCourseCode("Ma khoa hoc rong")
    return code
~~~

Nơi gọi có thể xử lý **InvalidCourseCode** như lỗi đầu vào, nhưng không nên tự động xử lý một lỗi mạng theo cùng cách.

### 10.2. Dùng kiểu kết quả khi cần biểu diễn nhiều nhánh

Một hàm nghiệp vụ có thể trả một đối tượng mô tả **cho phép/từ chối cùng lý do**, thay vì phát sinh ngoại lệ cho mọi trường hợp bị từ chối. Điều này phù hợp khi từ chối là **kết quả bình thường** của quy tắc nghiệp vụ.

Không có quy tắc tuyệt đối rằng **mọi lỗi phải dùng exception** hoặc **mọi lỗi phải trả Result**. Điều quan trọng là **quy ước nhất quán**, để các bước hợp thành không tự ý che giấu thông tin.

## 11. Một trường hợp xuyên suốt: quy tắc ghi danh khóa học

Ta thiết kế chức năng kiểm tra xem một học viên có được ghi danh mới vào một khóa học không.

### 11.1. Quy tắc nghiệp vụ

Một yêu cầu ghi danh được chấp nhận nếu:

1. **Tài khoản đang hoạt động**.
2. **Khóa học đã được công bố**.
3. **Học viên chưa ghi danh vào khóa học ấy**.
4. **Số lượt ghi danh đang hoạt động nhỏ hơn sức chứa**.

Với một ảnh chụp dữ liệu hợp lệ:

\[
can\_enroll =
is\_active
\land is\_published
\land \neg already\_enrolled
\land (active\_count < capacity).
\]

Nhưng hệ thống cần phân biệt **kiểm tra trên ảnh chụp** với **cam kết ghi danh thành công**: kết quả đếm chỗ trống có thể thay đổi trước khi transaction ghi dữ liệu.

### 11.2. Quy định rõ miền dữ liệu

- **active_count** và **capacity** là số nguyên không âm.
- **capacity** có thể bằng 0, nghĩa là không tiếp nhận người mới.
- **already_enrolled** là Boolean được lấy từ dữ liệu đáng tin cậy.
- Một người dùng có thể bấm nhiều lần; nghiệp vụ phải quyết định đăng ký lại là từ chối hay trả kết quả đã tồn tại.
- Các quyết định trong bài dùng chính sách **từ chối nếu đã ghi danh**.

Nếu thay chính sách thành **ghi danh lại là thao tác idempotent thành công**, đó là thay đổi yêu cầu, không phải refactor thuần túy.

## 12. Biểu diễn đầu vào bằng một ảnh chụp rõ ràng

Dùng **dataclass** để gom dữ liệu mà quyết định cần:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class EnrollmentSnapshot:
    account_active: bool
    course_published: bool
    already_enrolled: bool
    active_count: int
    capacity: int
~~~

**frozen=True** ngăn gán lại các trường trực tiếp của instance theo cách thông thường, phù hợp ý tưởng một ảnh chụp bất biến. Nó **không làm cho mọi đối tượng lồng sâu tự động bất biến** nếu trường chứa object có thể thay đổi, nhưng ở ví dụ này các trường là Boolean/int.

### 12.1. Đầu vào phải được kiểm tra theo hợp đồng

~~~python
def validate_enrollment_snapshot(snapshot: EnrollmentSnapshot) -> None:
    if type(snapshot.active_count) is not int:
        raise ValueError("active_count phai la int")
    if type(snapshot.capacity) is not int:
        raise ValueError("capacity phai la int")
    if snapshot.active_count < 0 or snapshot.capacity < 0:
        raise ValueError("So luong va suc chua phai khong am")

    for field_name in ("account_active", "course_published", "already_enrolled"):
        if type(getattr(snapshot, field_name)) is not bool:
            raise ValueError(f"{field_name} phai la bool")
~~~

Việc dùng **type(...) is int** trong ví dụ nhằm loại giá trị bool, vì trong Python **bool là lớp con của int**. Ứng dụng thật có thể lựa chọn quy ước kiểu khác nhưng cần nhất quán.

Hàm validation giữ một quy tắc riêng: **ảnh chụp hợp lệ về mặt hình thức**. Nó chưa quyết định học viên có được ghi danh.

## 13. Một nguồn quy tắc có thẩm quyền

Ta viết một hàm trả **mã lý do từ chối** hoặc **None** nếu được chấp nhận.

~~~python
def enrollment_denial_reason(snapshot: EnrollmentSnapshot) -> str | None:
    validate_enrollment_snapshot(snapshot)

    if not snapshot.account_active:
        return "account_inactive"

    if not snapshot.course_published:
        return "course_unpublished"

    if snapshot.already_enrolled:
        return "already_enrolled"

    if snapshot.active_count >= snapshot.capacity:
        return "course_full"

    return None


def can_enroll(snapshot: EnrollmentSnapshot) -> bool:
    return enrollment_denial_reason(snapshot) is None
~~~

Đây là một **đơn vị chính sách**:

- Tập điều kiện có một nơi định nghĩa.
- Thứ tự kiểm tra thể hiện thứ tự **ưu tiên lý do từ chối**.
- Hàm **can_enroll** chỉ chuyển kết quả sang Boolean.
- Cả API và tác vụ nền có thể dùng chung quy tắc.
- Các chuỗi mã lý do có thể được ánh xạ thành thông báo hiển thị theo ngôn ngữ hoặc giao diện.

### 13.1. Tại sao không dùng ba bản sao của cùng biểu thức?

Nếu API muốn Boolean, màn hình muốn lý do và tác vụ nền muốn thống kê, không cần viết ba bộ điều kiện. Tất cả có thể dựa vào **enrollment_denial_reason**:

~~~python
def api_decision(snapshot):
    reason = enrollment_denial_reason(snapshot)
    return {"allowed": reason is None, "reason": reason}

def batch_is_eligible(snapshot):
    return enrollment_denial_reason(snapshot) is None
~~~

Khi thêm một chính sách **account_suspended**, ta sửa **một nơi** và bổ sung test cho quy tắc đó.

### 13.2. “Một nguồn quy tắc” không đồng nghĩa “một lần kiểm tra là đủ”

Một màn hình có thể gọi hàm để hiển thị nút **Ghi danh** bị vô hiệu hóa. Nhưng dữ liệu trong màn hình có thể **cũ** hoặc **không đáng tin cậy**. Khi người dùng gửi yêu cầu thật, backend phải kiểm tra lại bằng trạng thái có thẩm quyền.

Tái sử dụng cùng logic **không thay thế xác minh quyền và ràng buộc dữ liệu ở nơi ghi**.

### 13.3. Khi có nhiều lý do từ chối

Hàm trên trả **lý do đầu tiên** theo thứ tự chính sách. Nếu yêu cầu nghiệp vụ là hiển thị **tất cả lý do**, cần một hợp đồng khác, chẳng hạn trả danh sách mã lỗi.

Không nên thay kiểu đầu ra từ **str|None** sang **list[str]** mà không cập nhật người gọi và kiểm thử. Đây là thay đổi API của hàm.

## 14. Hợp thành quy tắc thành một dịch vụ ghi danh

Đến đây, **enrollment_denial_reason** là một hàm quyết định thuần dựa trên snapshot. Để thực sự ghi danh, cần:

1. Xác thực và xác định người dùng.
2. Nạp trạng thái khóa học/ghi danh từ nguồn đáng tin cậy.
3. Kiểm tra quy tắc.
4. **Bảo vệ bất biến khi cập nhật dữ liệu đồng thời**.
5. Ghi thay đổi và phát sinh sự kiện theo thiết kế.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Yêu cầu ghi danh"] --> B["Xác thực và chuẩn hóa định danh"]
    B --> C["Nạp trạng thái có thẩm quyền"]
    C --> D["enrollment_denial_reason(snapshot)"]
    D --> E{"Có lý do từ chối?"}
    E -->|Có| F["Trả kết quả từ chối"]
    E -->|Không| G["Ghi danh trong transaction có ràng buộc"]
    G --> H["Ghi sự kiện cần gửi thông báo"]
    H --> I["Hoàn tất transaction"]
    I --> J["Worker gửi thông báo qua cơ chế riêng"]
~~~

### 14.1. Mã giả của hàm điều phối

~~~python
def enroll_student(command, repository, outbox):
    # Mã giả: các phương thức transaction/load_for_update/insert
    # phải được triển khai theo DB và chính sách cô lập cụ thể.
    with repository.transaction():
        snapshot = repository.load_for_update(
            command.student_id, command.course_id
        )

        reason = enrollment_denial_reason(snapshot)
        if reason is not None:
            return {"accepted": False, "reason": reason}

        # Ghi với ràng buộc duy nhất và kiểm soát sức chứa.
        enrollment_id = repository.insert_enrollment(
            command.student_id, command.course_id
        )

        outbox.add({
            "type": "enrollment_created",
            "enrollment_id": enrollment_id,
        })

    return {"accepted": True, "enrollment_id": enrollment_id}
~~~

Đoạn trên **chỉ là mã giả kiến trúc**, không được hiểu là đủ an toàn nếu chỉ viết đúng những dòng đó. Phương thức **load_for_update** phải bảo vệ cả trạng thái sức chứa dùng chung giữa nhiều người đăng ký, không chỉ khóa một hàng ghi danh chưa tồn tại. Có thể cần khóa hàng khóa học, cập nhật đếm có điều kiện, mức cô lập phù hợp hoặc cách thiết kế khác.

### 14.2. Vì sao cần giao dịch và ràng buộc dữ liệu?

Giả sử còn một chỗ và hai yêu cầu đến gần đồng thời:

~~~text
Yêu cầu A đọc: còn 1 chỗ
Yêu cầu B đọc: còn 1 chỗ
A kiểm tra: được phép
B kiểm tra: được phép
A ghi danh
B cũng ghi danh
=> Quá sức chứa nếu không bảo vệ cạnh tranh.
~~~

Không thể giải quyết bằng việc **đặt tên hàm tốt hơn** hay **tái sử dụng một hàm Boolean**. Đây là vấn đề **đồng thời và tính nhất quán** của trạng thái.

Có thể cần:

- **Unique constraint** trên cặp học viên–khóa học đối với đăng ký hoạt động theo mô hình phù hợp.
- **Atomic update** với điều kiện số lượng chưa đạt sức chứa.
- **Transaction** và cơ chế khóa/cô lập được thiết kế cho nguồn dữ liệu.
- Quy tắc xử lý khi retry hoặc xung đột.

**Một nguồn quy tắc giúp các kênh thống nhất; cơ sở dữ liệu và giao dịch bảo vệ bất biến khi nhiều yêu cầu chạy đồng thời.**

## 15. Phân tách quyết định, thao tác ghi và thông báo

Một antipattern:

~~~python
def enroll_and_notify(student_id, course_id):
    # Nạp nhiều dữ liệu...
    # Kiểm tra quyền...
    # Tính hạn mức...
    # Ghi vào database...
    # Gọi email API...
    # Retry...
    ...
~~~

Hàm này không chỉ dài; nó có nhiều **lý do phải thay đổi** và nhiều kết quả lỗi khác nhau. Việc tách có thể diễn ra theo trách nhiệm:

| Đơn vị | Trách nhiệm | Đầu ra / tác dụng phụ |
| --- | --- | --- |
| **validate_enrollment_snapshot** | Kiểm tra miền dữ liệu | Trả None hoặc phát sinh lỗi đầu vào |
| **enrollment_denial_reason** | Đánh giá chính sách | Trả lý do hoặc None |
| **repository.load_for_update** | Lấy trạng thái đáng tin cậy | Đọc/khóa dữ liệu theo giao dịch |
| **repository.insert_enrollment** | Ghi đăng ký | Thay đổi database |
| **outbox.add** | Ghi sự kiện cần gửi | Ghi dữ liệu giao dịch |
| **notification_worker** | Gửi thông báo | Truy cập mạng, retry theo chính sách |

### 15.1. Vì sao dùng outbox?

Nếu ghi danh thành công rồi gọi email **bên trong một hàm** và email thất bại, ta có thể rơi vào trạng thái:

~~~text
Đã ghi danh = True
Đã gửi email = False
API trả lỗi => người dùng không biết đăng ký đã thành công chưa.
~~~

**Transactional outbox** là một mô hình có thể ghi cả thay đổi nghiệp vụ và sự kiện cần gửi trong cùng transaction database, rồi worker xử lý việc gửi sau. Nó giúp tránh một số tình huống mất sự kiện khi cập nhật chính đã thành công, nhưng vẫn cần thiết kế **retry, idempotency và xử lý gửi trùng**.

Không nhất thiết mọi script nhỏ cần outbox. Đây là ví dụ cho thấy ranh giới hàm còn liên quan tới **độ tin cậy của tác dụng phụ**.

## 16. Mô-đun: nơi đặt các chức năng liên quan

Hàm là đơn vị hành vi; **mô-đun** nhóm các chức năng, kiểu dữ liệu và giao diện có cùng mối quan tâm.

Một cách tổ chức minh họa:

~~~text
enrollment/
    domain/
        policy.py
        models.py
    application/
        enroll_service.py
    infrastructure/
        repository.py
        notifications.py
    interfaces/
        api.py
        batch.py
    tests/
        test_policy.py
        test_enroll_service.py
~~~

Đây là **một phương án tổ chức**, không phải cấu trúc bắt buộc. Một dự án nhỏ có thể chỉ cần hai tệp; một hệ thống lớn có thể cần nhiều gói hơn.

### 16.1. Nguyên tắc phụ thuộc

Các chính sách miền nghiệp vụ thuần nên hạn chế phụ thuộc trực tiếp vào chi tiết HTTP, SQL hoặc thư viện gửi email.

~~~mermaid
flowchart TD
    API["API / giao diện web"] --> APP["Dịch vụ ghi danh"]
    BATCH["Tác vụ nhập dữ liệu"] --> APP
    APP --> DOMAIN["Chính sách ghi danh"]
    APP --> PORT["Hợp đồng repository / outbox"]
    INFRA["Triển khai SQL / broker"] --> PORT
~~~

Trong sơ đồ, **Domain** có thể được kiểm thử mà không cần database. Tầng **Infrastructure** triển khai những giao diện dữ liệu mà dịch vụ sử dụng.

Tuy nhiên, không nên tạo hàng chục giao diện giả nếu chương trình chỉ có vài dòng. Ranh giới tốt là ranh giới **phục vụ thay đổi có thật**.

### 16.2. Nội bộ và công khai

Một mô-đun nên bộc lộ những hàm thực sự cần được sử dụng. Helper chỉ phục vụ chi tiết triển khai có thể được giữ nội bộ theo quy ước ngôn ngữ.

Nếu nhiều nơi import trực tiếp một helper sâu trong cấu trúc thư mục, chúng có thể bị **ràng buộc vào cách hiện thực** thay vì hợp đồng công khai. Khi thay đổi cấu trúc, số nơi cần sửa tăng.

## 17. Tránh trùng lặp giữa API, CLI và tác vụ nền

Khi một quy tắc áp dụng ở nhiều điểm vào hệ thống:

~~~text
HTTP API  ───┐
CLI nhập dữ liệu ─┤
Batch job ───┤──> use case / application service
Mobile backend ┘               |
                               v
                       Domain policy chung
~~~

Một hướng thiết kế là:

- **Adapter mỗi kênh:** chuyển dữ liệu đầu vào và lỗi ra định dạng của kênh.
- **Application service:** điều phối use case và các tác dụng phụ.
- **Domain policy:** quyết định nhất quán dựa trên dữ liệu đã chuẩn hóa.
- **Repository:** cung cấp trạng thái và ghi dữ liệu.

Ví dụ, cùng mã lý do **course_full** được chuyển thành:

- HTTP API: mã phản hồi và JSON lỗi theo hợp đồng API.
- CLI: thông báo cho người vận hành và mã thoát thích hợp.
- Batch: thống kê số bản ghi bị từ chối theo lý do.
- UI: thông điệp đã dịch và gợi ý bước tiếp theo.

**Dùng chung quyết định, nhưng không nhất thiết dùng chung toàn bộ cách trình bày hoặc giao thức.**

### 17.1. Không sao chép logic nhạy cảm sang client như nguồn duy nhất

Ứng dụng di động có thể dự đoán “còn chỗ” để cải thiện trải nghiệm, nhưng giá trị đó có thể trở nên cũ. Client cũng có thể bị sửa đổi.

Do đó:

> Kiểm tra ở client có thể hỗ trợ UX; kiểm tra có thẩm quyền tại backend/giao dịch là bắt buộc khi thực hiện thay đổi trạng thái cần bảo vệ.

## 18. Tái sử dụng khác với phụ thuộc chặt

Nếu mọi chức năng gọi một mô-đun “utils” khổng lồ chứa đủ từ format ngày, kiểm tra quyền, gửi email đến truy cập database, mô-đun đó có thể trở thành **điểm phụ thuộc chung dễ gây thay đổi dây chuyền**.

### 18.1. Dấu hiệu abstraction quá rộng

~~~python
def process(data, mode, strict, notify, use_cache, retry):
    ...
~~~

Hàm có thể đang chứa nhiều luồng nghiệp vụ khác nhau dưới một tên rất tổng quát. Người gọi cần nhớ hàng loạt cờ và những tổ hợp hợp lệ.

Thay vì:

~~~python
process(payload, "enrollment", True, False, True, False)
~~~

có thể dùng:

~~~python
decision = evaluate_enrollment(snapshot)
~~~

hoặc một dịch vụ có tên cụ thể cho use case. Nếu thật sự có nhiều biến thể cùng cấu trúc, có thể truyền **policy object** hoặc một callback phù hợp thay vì mở rộng liên tục các cờ.

### 18.2. Không gom những miền có cùng thao tác nhưng khác nghĩa

Ví dụ:

~~~python
def check_limit(current, maximum):
    return current < maximum
~~~

Có thể dùng cho hạn mức ghi danh, giới hạn số lần đăng nhập và số kết nối mạng. Nhưng ba miền có thể có **quy tắc ngoại lệ, kiểu dữ liệu và thời điểm cập nhật khác nhau**.

Một helper toán học chung không sai, nhưng nếu nó khiến người đọc nghĩ ba miền **có cùng chính sách**, abstraction ấy có thể gây hiểu lầm. Đôi khi phép so sánh được viết rõ trong từng **policy miền** dễ bảo trì hơn.

## 19. Dùng callback và hàm bậc cao để hợp thành hành vi

Một **hàm bậc cao (higher-order function)** nhận hàm làm tham số hoặc trả về hàm.

Ví dụ, muốn lọc các học viên theo một quy tắc được truyền vào:

~~~python
from collections.abc import Callable, Iterable

def filter_students(
    students: Iterable[dict],
    predicate: Callable[[dict], bool],
) -> list[dict]:
    return [student for student in students if predicate(student)]


def is_active_student(student: dict) -> bool:
    return student["active"]


students = [
    {"id": "u1", "active": True},
    {"id": "u2", "active": False},
    {"id": "u3", "active": True},
]

print([x["id"] for x in filter_students(students, is_active_student)])
# ['u1', 'u3']
~~~

Tại đây:

- **filter_students** biết cách duyệt và tạo danh sách kết quả.
- **is_active_student** biết quy tắc được lựa chọn.
- Có thể thay predicate nếu cùng hợp đồng **dict → bool**.

### 19.1. Khi nào callback có ích?

- Một thuật toán tổng quát cần một phép so sánh hoặc kiểm tra có thể thay thế.
- Cần cấu hình chính sách thực sự có nhiều biến thể.
- Muốn kiểm thử chức năng điều phối bằng một fake đơn giản.
- Cần ghép những bước độc lập mà không đưa nhiều điều kiện if vào cùng một hàm.

### 19.2. Khi nào callback làm mã khó hiểu?

Nếu chỉ có một cách kiểm tra duy nhất và không có nhu cầu thay đổi, truyền callback qua nhiều tầng có thể làm người đọc khó biết **quy tắc nào đang chạy**.

Ưu tiên **hàm trực tiếp và tên rõ** cho trường hợp đơn giản. Chỉ thêm mức linh hoạt khi nó giải quyết nhu cầu thật.

## 20. Hợp thành với đối tượng và dependency injection

Hợp thành không chỉ áp dụng cho hàm thuần. Một **đối tượng dịch vụ** có thể phối hợp các thành phần qua giao diện rõ ràng.

~~~python
class EnrollmentService:
    def __init__(self, repository, event_publisher):
        self.repository = repository
        self.event_publisher = event_publisher

    def preview(self, student_id, course_id):
        snapshot = self.repository.load_snapshot(student_id, course_id)
        return enrollment_denial_reason(snapshot)
~~~

Ở ví dụ này, **repository** được truyền từ ngoài vào thay vì tạo kết nối database ngay trong phương thức. Đó là một hình thức **dependency injection**.

Lợi ích:

- Trong kiểm thử, có thể dùng repository giả.
- Dịch vụ không cần biết chi tiết SQL.
- Hợp đồng của thành phần phụ thuộc được thể hiện rõ ở nơi khởi tạo.
- Có thể thay triển khai mà không thay quy tắc miền.

### 20.1. Đừng nhầm dependency injection với đảm bảo đúng

Một fake repository có thể trả dữ liệu đẹp để test pass, trong khi triển khai SQL thật dùng sai transaction hoặc sai điều kiện khóa. Do đó vẫn cần **kiểm thử tích hợp** đối với phần truy cập dữ liệu và concurrency.

### 20.2. Composition với inheritance

**Composition** xây hành vi bằng việc ghép những thành phần; **inheritance** chia sẻ hành vi qua quan hệ lớp cha–lớp con.

Ví dụ hệ thống cần nhiều chiến lược tính phí có thể ghép một **fee_policy** vào dịch vụ. Không phải lúc nào cũng cần một hệ phân cấp lớp phức tạp như **BaseFeeCalculator** với nhiều lớp con.

Tuy nhiên, kế thừa có thể phù hợp khi có một **quan hệ kiểu** rõ ràng. Không có nguyên tắc tuyệt đối “composition luôn tốt, inheritance luôn xấu”. Hãy chọn công cụ giúp **hợp đồng và biến thể** dễ hiểu, dễ kiểm thử.

## 21. Thiết kế biến thể: quy tắc chung và quy tắc riêng

Giả sử chương trình đào tạo có hai chính sách:

- Khóa tự học: ghi danh nếu tài khoản hoạt động và khóa học công bố.
- Khóa có giới hạn lớp: thêm điều kiện chỗ trống và số lượt đăng ký.

Không nên sao chép toàn bộ quy trình ghi danh nếu phần lớn các bước giống nhau. Nhưng cũng không nên viết một hàm có vô số cờ **is_self_paced, has_capacity, is_partner, allow_retry, ...**.

Có thể chia:

~~~python
def basic_enrollment_reason(account_active, course_published):
    if not account_active:
        return "account_inactive"
    if not course_published:
        return "course_unpublished"
    return None


def capacity_reason(active_count, capacity):
    if active_count >= capacity:
        return "course_full"
    return None
~~~

Rồi từng chính sách hợp thành các bước thực sự áp dụng:

~~~python
def self_paced_reason(account_active, course_published):
    return basic_enrollment_reason(account_active, course_published)


def limited_class_reason(account_active, course_published, count, capacity):
    base_reason = basic_enrollment_reason(account_active, course_published)
    if base_reason is not None:
        return base_reason
    return capacity_reason(count, capacity)
~~~

Các đoạn minh họa cách **chia quy tắc chung và phần khác biệt**, không thay thế mô hình đầy đủ ở Mục 11–14: một chính sách thực tế còn cần kiểm tra **đã ghi danh**, dữ liệu hợp lệ và quy tắc đồng thời.

### 21.1. Tránh quy tắc chung quá cao tầng

Nếu hai biến thể đã bắt đầu có điều kiện thay đổi độc lập, hãy để chúng **có phần riêng** thay vì buộc mọi khác biệt đi qua một abstraction chung khó hiểu. Tái sử dụng phần ổn định, không cố gắng đồng nhất toàn bộ use case.

## 22. Khi quy tắc thay đổi theo thời gian hoặc phiên bản

Một nền tảng có thể thay đổi hạn mức ghi danh từ 20 lên 30 người vào học kỳ mới. Nếu hồ sơ cũ cần được xét theo **chính sách hiệu lực tại thời điểm đã ghi danh**, việc chỉ đọc **giá trị cấu hình hiện tại** có thể tạo sai lệch.

### 22.1. Chính sách có phiên bản

Có thể lưu:

~~~text
policy_version = "enrollment-v3"
effective_from = "2027-01-01"
capacity = 30
~~~

Khi ra quyết định, hệ thống phải xác định **phiên bản chính sách áp dụng** dựa trên ngày, loại khóa học hoặc hợp đồng nghiệp vụ.

### 22.2. “Một nguồn sự thật” không có nghĩa “một giá trị cố định mãi mãi”

Tri thức thống nhất có thể là **cơ chế chọn phiên bản + các bản chính sách bất biến theo thời gian**, thay vì một if luôn dùng cấu hình mới nhất.

Ví dụ:

- Báo cáo lịch sử cần đánh giá theo chính sách cũ.
- Yêu cầu ghi danh mới dùng chính sách hiện tại.
- Kiểm thử cần mô phỏng chính sách đúng thời điểm.

Đây là ví dụ cho thấy việc tránh trùng lặp vẫn phải tôn trọng **tính thời gian của dữ liệu**.

## 23. Một nguồn quy tắc không đồng nghĩa một bản triển khai vật lý

Trong một monolith, nhiều mô-đun có thể gọi **một hàm miền nghiệp vụ** trực tiếp. Trong hệ thống phân tán, một ứng dụng web và một dịch vụ nền có thể chạy **những bản triển khai khác nhau** của cùng một quy tắc.

Có vài lựa chọn:

1. **Thư viện chia sẻ có phiên bản**, được dùng bởi các dịch vụ tương thích.
2. **Dịch vụ nghiệp vụ có thẩm quyền**, cung cấp API để đánh giá hoặc thực hiện use case.
3. **Quy tắc được mô tả bằng cấu hình dữ liệu**, với một cơ chế thực thi thống nhất và kiểm soát phiên bản.
4. **Tái triển khai có kiểm soát**, khi bắt buộc vì ngôn ngữ/nền tảng khác nhau, kèm contract test và giám sát sai lệch.

Mỗi cách có đánh đổi:

| Phương án | Lợi ích | Rủi ro/chi phí |
| --- | --- | --- |
| Thư viện dùng chung | Nhất quán mã ở nhiều nơi | Phải đồng bộ phiên bản và triển khai |
| API chính sách trung tâm | Một nơi ra quyết định có thẩm quyền | Tăng phụ thuộc mạng, độ trễ, tính sẵn sàng |
| Quy tắc dạng dữ liệu | Dễ quản lý phiên bản/cấu hình | Cần kiểm tra tính hợp lệ và công cụ thực thi |
| Triển khai độc lập | Linh hoạt công nghệ | Nguy cơ lệch ngữ nghĩa, cần kiểm thử hợp đồng |

**Một nguồn thẩm quyền về ngữ nghĩa** không phải lúc nào cũng tương đương **một tiến trình duy nhất**. Hệ thống phải tính cả tính sẵn sàng, phiên bản, khả năng phục hồi và chi phí mạng.

## 24. Hiệu năng khi hợp thành: chi phí nào đang tăng?

Việc thêm một lời gọi hàm nhỏ thường không đáng kể so với truy vấn database hoặc HTTP, nhưng không được xem mọi abstraction đều “miễn phí”.

### 24.1. Số bước có thể cộng lại

Giả sử pipeline có k bước, mỗi bước duyệt toàn bộ n phần tử:

\[
T(n,k)=\Theta(kn)
\]

nếu mỗi bước có chi phí Θ(n) và đều thực hiện, bỏ qua các chi phí khác. Khi k là hằng số cố định, ta có O(n). Nhưng nếu k tăng theo đầu vào, không được ẩn k trong một hằng số.

### 24.2. Sao chép dữ liệu trung gian

~~~python
def positives(a):
    return [x for x in a if x > 0]

def squares(a):
    return [x * x for x in a]

def transform(a):
    return squares(positives(a))
~~~

Với n phần tử, từng bước có thể tạo **list mới**. Tổng thời gian O(n); bộ nhớ bổ sung của các danh sách trung gian và kết quả có thể O(n).

Nếu cần xử lý streaming:

~~~python
def transformed_values(a):
    for x in a:
        if x > 0:
            yield x * x
~~~

Generator xử lý từng phần tử khi được yêu cầu, có thể giảm bộ nhớ trung gian xuống O(1) trong ví dụ này, **không tính bộ nhớ của nguồn đầu vào và nơi tiêu thụ đầu ra**.

### 24.3. Lặp lại truy vấn I/O

~~~python
def active_course_titles(course_ids, repository):
    return [
        repository.get_course(course_id)["title"]
        for course_id in course_ids
    ]
~~~

Nếu **repository.get_course** phát sinh một truy vấn database cho mỗi ID, n khóa học có thể tạo **n round-trip**. Đặt mã trong một comprehension không làm mất chi phí mạng/đĩa.

Có thể dùng **batch query** hoặc cấu trúc cache phù hợp, nhưng cần xem:

- Dữ liệu cập nhật và tính nhất quán.
- Độ lớn lô, giới hạn SQL/API.
- Quy tắc phân quyền theo từng đối tượng.
- Cách xử lý bản ghi không tồn tại.
- Thứ tự kết quả phải giữ hay không.

**Khả năng đọc tốt và độ phức tạp tốt là hai mục tiêu cần đánh giá cùng nhau**, không thay thế nhau.

## 25. Cache và memoization: tái sử dụng kết quả có an toàn không?

**Memoization** lưu kết quả của những lời gọi trước để tránh tính lại. Nó hiệu quả nhất khi hàm có kết quả phụ thuộc đầy đủ vào các tham số và **không có tác dụng phụ cần lặp lại**.

~~~python
from functools import lru_cache

@lru_cache(maxsize=None)
def fibonacci(n):
    if n < 2:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)
~~~

Trong mô hình phép cộng số kích thước bị chặn, memoization giúp tránh số lời gọi tăng theo hàm mũ của Fibonacci đệ quy ngây thơ, giảm số trạng thái tính xuống O(n). Với số nguyên rất lớn, cần tính chi phí bit-level và giới hạn stack.

### 25.1. Không cache tùy tiện quyết định dựa trên trạng thái sống

~~~python
def enrollment_denial_reason(snapshot):
    ...
~~~

Một snapshot bất biến có thể được đánh giá lại nhất quán, nhưng nếu cache kết quả chỉ theo **student_id** và **course_id**, trạng thái:

- Tài khoản có thể bị khóa.
- Khóa học có thể đóng.
- Sức chứa có thể hết.
- Người học có thể vừa ghi danh.

Kết quả cache cũ có thể sai.

**Một hàm có vẻ thuần theo đối số nhưng nhận dữ liệu stale từ bên ngoài vẫn không bảo đảm quyết định hiện tại đúng.** Cần định nghĩa khóa cache đầy đủ, thời hạn hiệu lực hoặc cơ chế vô hiệu hóa, và không dùng cache để bỏ qua ràng buộc có thẩm quyền tại nơi ghi.

### 25.2. Cache không thay transaction

Ngay cả khi cache nói khóa học còn chỗ, hai yêu cầu đồng thời vẫn có thể cố nhận cùng một chỗ. Cần bảo vệ bất biến ở nguồn dữ liệu có thẩm quyền.

## 26. Hợp thành với xử lý bất đồng bộ

Các bước có I/O thường được gọi theo cơ chế **async/await** trong nhiều ngôn ngữ. Hợp thành bất đồng bộ phải làm rõ:

- Bước nào phải **chờ kết quả bước trước**?
- Bước nào có thể chạy **song song**?
- Lỗi một bước có hủy các bước khác không?
- Có timeout hoặc cơ chế cancel không?
- Việc chạy lại có gây tác dụng phụ trùng không?

### 26.1. Chuỗi phụ thuộc

~~~python
# Mã minh họa:
async def load_and_summarize(student_id, repository):
    progress = await repository.fetch_progress(student_id)
    return summarize_progress(progress)
~~~

Hàm **summarize_progress** có thể thuần, còn **fetch_progress** là I/O. Bước tóm tắt phải đợi dữ liệu được tải.

### 26.2. Chạy song song không phải lúc nào cũng được phép

Hai tác vụ **gửi email** và **ghi dữ liệu** không thể hoán đổi tùy tiện nếu email không được gửi trước khi ghi thành công. Ngược lại, lấy hai danh sách tham chiếu độc lập có thể chạy song song nếu hợp đồng và hạ tầng cho phép.

Nếu pipeline có tác dụng phụ, tính kết hợp trong đại số hàm thuần **không trao quyền thay đổi thứ tự hiệu ứng**.

### 26.3. Retry và idempotency

Một lời gọi cập nhật dữ liệu bị timeout có thể đã được server xử lý thành công dù client chưa nhận phản hồi. Nếu gửi lại không có cơ chế idempotency, có thể tạo bản ghi trùng hoặc gửi thông báo hai lần.

Khi hợp thành các bước có I/O, hãy định nghĩa:

- **Mã yêu cầu idempotency** nếu phù hợp.
- Cách phân biệt lỗi có thể thử lại và lỗi vĩnh viễn.
- Giới hạn số lần retry.
- Cách bảo đảm trạng thái cuối cùng nhất quán.
- Cách ghi log và theo dõi từng bước.

## 27. Kiểm thử chức năng hợp thành

Một pipeline có nhiều bước nên được kiểm thử ở **hai mức**:

1. **Kiểm thử đơn vị** của từng quy tắc hoặc phép chuyển đổi.
2. **Kiểm thử hợp thành/tích hợp** xác minh các bước được nối đúng, kiểu dữ liệu và tác dụng phụ phù hợp.

### 27.1. Kiểm thử bảng cho chính sách ghi danh

~~~python
def test_enrollment_policy():
    cases = [
        (
            EnrollmentSnapshot(
                account_active=True,
                course_published=True,
                already_enrolled=False,
                active_count=9,
                capacity=10,
            ),
            None,
        ),
        (
            EnrollmentSnapshot(
                account_active=False,
                course_published=True,
                already_enrolled=False,
                active_count=0,
                capacity=10,
            ),
            "account_inactive",
        ),
        (
            EnrollmentSnapshot(
                account_active=True,
                course_published=False,
                already_enrolled=False,
                active_count=0,
                capacity=10,
            ),
            "course_unpublished",
        ),
        (
            EnrollmentSnapshot(
                account_active=True,
                course_published=True,
                already_enrolled=True,
                active_count=0,
                capacity=10,
            ),
            "already_enrolled",
        ),
        (
            EnrollmentSnapshot(
                account_active=True,
                course_published=True,
                already_enrolled=False,
                active_count=10,
                capacity=10,
            ),
            "course_full",
        ),
    ]

    for snapshot, expected_reason in cases:
        assert enrollment_denial_reason(snapshot) == expected_reason
        assert can_enroll(snapshot) is (expected_reason is None)
~~~

Hàm này giả định các định nghĩa **EnrollmentSnapshot**, **enrollment_denial_reason** và **can_enroll** từ phần trước được dùng trong cùng chương trình hoặc import tương ứng.

### 27.2. Kiểm tra các điều kiện biên

- active_count=0, capacity=0 → không còn chỗ.
- active_count=capacity−1 với capacity>0 → còn một chỗ nếu các điều kiện khác đúng.
- active_count=capacity → đầy.
- active_count âm hoặc capacity âm → đầu vào không hợp lệ.
- Kiểu Boolean bị truyền thành số nguyên → validation từ chối theo hợp đồng.
- Nhiều điều kiện cùng sai → lý do trả về theo thứ tự ưu tiên đã quy định.
- Đã ghi danh nhưng khóa học vẫn còn chỗ → từ chối vì đã ghi danh.
- Chính sách được gọi từ hai adapter khác nhau → cùng snapshot cho cùng quyết định.

### 27.3. Property-based thinking

Ngoài ví dụ cụ thể, có thể mô tả những thuộc tính:

- Nếu chỉ **giảm capacity** trong khi các trường khác giữ nguyên, một yêu cầu đã bị từ chối vì hết chỗ không thể tự trở thành được phép.
- Nếu **account_active=False**, kết quả không được phép bất kể những trường khác.
- Nếu **already_enrolled=True**, kết quả không được phép bất kể sức chứa.
- Với một snapshot hợp lệ, **can_enroll(snapshot)** tương đương việc không có lý do từ chối.

Các thuộc tính giúp phát hiện sai sót khi quy tắc được thay đổi hoặc refactor.

## 28. Kiểm thử mô-đun điều phối và hợp đồng hạ tầng

### 28.1. Dùng fake cho các phụ thuộc

Giả sử application service nạp snapshot từ repository:

~~~python
class FakeEnrollmentRepository:
    def __init__(self, snapshots):
        self.snapshots = snapshots

    def load_snapshot(self, student_id, course_id):
        return self.snapshots[(student_id, course_id)]


def preview_enrollment(repository, student_id, course_id):
    snapshot = repository.load_snapshot(student_id, course_id)
    return enrollment_denial_reason(snapshot)


snapshot = EnrollmentSnapshot(
    account_active=True,
    course_published=True,
    already_enrolled=False,
    active_count=2,
    capacity=5,
)

fake = FakeEnrollmentRepository({
    ("u1", "CS-101"): snapshot,
})

print(preview_enrollment(fake, "u1", "CS-101"))  # None
~~~

Fake giúp kiểm tra **dịch vụ nối đúng bước nạp dữ liệu và đánh giá chính sách**, không cần database thật.

### 28.2. Fake không thay thế kiểm thử tích hợp

Một fake repository có thể được cài đặt “quá lý tưởng”:

- Không mô phỏng transaction bị xung đột.
- Không mô phỏng dữ liệu bị cập nhật đồng thời.
- Không áp dụng unique constraint.
- Không mô phỏng timeout hoặc deadlock.
- Không phản ánh cách DB xử lý NULL, khóa ngoại và chỉ mục.

Vì thế cần thêm:

- **Integration test** với triển khai dữ liệu thật.
- **Concurrency test** cho hạn mức chỗ trống.
- **Contract test** giữa interface và adapter.
- **End-to-end test** cho những luồng trọng yếu.

Việc tái sử dụng hàm chính sách giảm khả năng lệch logic, nhưng **không loại bỏ lỗi ở những bước ghép và hạ tầng**.

## 29. Refactor để tái sử dụng mà không đổi hành vi

Refactor là thay đổi cấu trúc nội bộ, **không chủ ý thay đổi hành vi quan sát được** trong phạm vi hợp đồng.

Một quy trình an toàn:

1. **Xác định quy tắc đang tồn tại** và các điểm gọi.
2. **Tạo characterization tests** cho cả những kết quả tưởng như bất ngờ nhưng đang được hợp đồng bảo vệ.
3. So sánh các bản sao để tìm **khác biệt thật**.
4. Đặt tên và viết hợp đồng cho quy tắc chung.
5. Di chuyển quy tắc vào **một hàm/mô-đun đúng trách nhiệm**.
6. Thay từng nơi dùng bản sao bằng lời gọi chung.
7. Kiểm tra **thứ tự xử lý, lỗi và tác dụng phụ** sau mỗi bước.
8. Chạy kiểm thử và xem lại số truy vấn, bộ nhớ và thời gian nếu cách ghép làm thay đổi những chi phí ấy.
9. Xem xét cơ chế phiên bản nếu nhiều dịch vụ được triển khai độc lập.

### 29.1. Phân biệt “gom quy tắc” với “đổi chính sách”

Nếu API hiện dùng **active_count < capacity** nhưng batch dùng **active_count <= capacity**, hai bản sao đang **khác hành vi**. Trước khi hợp nhất cần quyết định **quy tắc nào đúng**, rồi:

- Ghi quyết định nghiệp vụ.
- Viết test cho ngưỡng bằng capacity.
- Chỉnh bản sai.
- Sau đó mới đưa cả hai điểm gọi về một nguồn chung.

Không nên che một **thay đổi hành vi nghiệp vụ** dưới nhãn “chỉ refactor”.

### 29.2. Những dấu hiệu cần xem lại sau khi trích hàm

- Helper có quá nhiều tham số không?
- Tên chung có đủ nghĩa hay quá tổng quát?
- Các mô-đun có vòng import không?
- Một thay đổi nhỏ có buộc sửa hàng loạt người gọi không?
- Chính sách có bị trộn với định dạng HTTP hoặc SQL không?
- Nếu có dữ liệu cũ/phiên bản cũ, việc hợp nhất có làm thay đổi cách đánh giá lịch sử không?

## 30. Những antipattern thường gặp

| Antipattern | Hậu quả | Hướng cải thiện |
| --- | --- | --- |
| Copy–paste quy tắc giữa API và batch | Chính sách lệch sau khi sửa một nơi | Một nguồn chính sách có hợp đồng và test |
| Gom mã chỉ vì cú pháp giống | Hai miền khác nghĩa bị phụ thuộc | Tách khái niệm, giữ những khác biệt chính đáng |
| Hàm tổng quát có nhiều cờ | Nhiều tổ hợp khó hiểu | Hợp thành những bước có tên và policy phù hợp |
| Mô-đun utils chứa mọi thứ | Phụ thuộc chéo, trách nhiệm mờ | Nhóm theo ngữ nghĩa và ranh giới thay đổi |
| Hàm có tên get nhưng âm thầm ghi dữ liệu | Người gọi hiểu nhầm tác dụng phụ | Tên/hợp đồng phản ánh hiệu ứng |
| Pipeline thay đổi thứ tự kiểm tra | Lỗi và kết quả khác trước | Bảo vệ thứ tự bằng test và đặc tả |
| Mọi lỗi đều trả None | Không phân biệt từ chối với timeout | Kiểu lỗi/kết quả có ý nghĩa |
| Gọi I/O từ mỗi bước lọc | Phát sinh N+1 queries hoặc nhiều HTTP call | Batching, cache phù hợp, đo I/O |
| Trích hàm không cần thiết | Khó lần theo luồng, nhiều wrapper vô nghĩa | Tách khi trừu tượng hóa thật có giá trị |
| Trộn tác dụng phụ vào hàm tính toán | Khó test và retry | Lõi chính sách thuần, điều phối riêng |
| Cache quyết định có trạng thái sống | Kết quả cũ, có thể sai quyền hoặc hạn mức | Đọc dữ liệu có thẩm quyền, chiến lược cache rõ |
| Kiểm tra tại UI rồi bỏ kiểm tra ở backend | Lỗ hổng logic và cạnh tranh | Kiểm tra tại điểm ghi có transaction |
| Retry tác vụ ghi mà không idempotent | Dữ liệu trùng hoặc tác dụng phụ lặp | Idempotency key và xử lý giao dịch |
| Shared library không kiểm soát phiên bản | Nhiều dịch vụ thực thi luật khác nhau | Versioning, contract tests và rollout |
| Tưởng test fake đủ bảo đảm transaction | Sai dưới cạnh tranh đồng thời | Integration/concurrency tests |

## 31. Bài tập vận dụng

### Bài 1 — Thứ tự hợp thành

Cho:

~~~python
def strip_text(s):
    return s.strip()

def require_nonempty(s):
    if not s:
        raise ValueError("empty")
    return s
~~~

Với đầu vào ba dấu cách, điều gì xảy ra khi gọi **require_nonempty(strip_text(x))**? Vì sao đảo thứ tự thành **strip_text(require_nonempty(x))** có thể cho hành vi khác?

### Bài 2 — Kiểu đầu vào và đầu ra

Cho \(g:\mathrm{str}\to\mathrm{int}\) và \(f:\mathrm{int}\to\mathrm{bool}\). Hãy mô tả \(f\circ g\) nhận và trả kiểu nào. Nếu một hàm h lại nhận **list[int]**, có thể thay f bằng h mà không có bước chuyển đổi không?

### Bài 3 — Sao chép quy tắc

API ghi danh dùng **active_count < capacity**; tác vụ batch dùng **active_count <= capacity**. Một khóa có capacity=10 và active_count=10. Hai kênh trả kết quả gì? Trước khi trích một hàm chung cần làm bước gì?

### Bài 4 — DRY hay trùng cú pháp?

Hai module đều có dòng **current < limit**, một nơi kiểm tra số lượt gửi email trong ngày, nơi khác kiểm tra số ghế còn trống. Có nên gom ngay thành một policy toàn cục không? Giải thích dựa trên lý do thay đổi và ngữ nghĩa.

### Bài 5 — Hàm thuần và tác dụng phụ

Phân loại hai hàm:

~~~python
def compute_total(unit_price, quantity):
    return unit_price * quantity

def save_total(repository, order_id, total):
    repository.update_total(order_id, total)
~~~

Hàm nào dễ kiểm thử bằng bảng đầu vào/đầu ra hơn? Có thể hợp thành cả hai trong một dịch vụ không?

### Bài 6 — Kiểm tra khả năng ghi danh

Với snapshot hợp lệ:

~~~text
account_active = True
course_published = True
already_enrolled = False
active_count = 12
capacity = 12
~~~

Hàm **enrollment_denial_reason** trả gì? Nếu **already_enrolled=True** cùng lúc, hàm trả lý do nào theo thứ tự đã thiết kế?

### Bài 7 — Cạnh tranh đồng thời

Một khóa còn đúng một chỗ. Hai yêu cầu kiểm tra cùng lúc và đều được phép. Vì sao dùng chung một hàm **can_enroll** không ngăn việc ghi danh quá sức chứa? Cần cơ chế gì ngoài hàm kiểm tra?

### Bài 8 — Tách mô-đun

Một ứng dụng có chức năng: đọc JSON từ HTTP, xác thực người dùng, đánh giá chính sách ghi danh, ghi DB và gửi email. Hãy đề xuất ba hoặc bốn đơn vị trách nhiệm và xác định phần nào có thể là hàm thuần.

### Bài 9 — Pipeline và bộ nhớ

Cho hai hàm, mỗi hàm tạo một danh sách mới dài tối đa n. Hợp thành hai hàm cần thời gian và bộ nhớ trung gian theo bậc nào? Generator có thể thay đổi điều gì nếu phép biến đổi có thể thực hiện theo luồng?

### Bài 10 — Số truy vấn

Một helper kiểm tra quyền bằng một truy vấn SQL được gọi bên trong vòng lặp n học viên. Vì sao mã chỉ có một vòng lặp vẫn có thể chậm? Nêu hai hướng thiết kế lại cùng điều kiện cần cân nhắc.

### Bài 11 — Cache quyết định

Một app cache kết quả **can_enroll(student_id, course_id)** trong một giờ. Trong thời gian đó khóa học đầy. Có vấn đề gì nếu backend dùng trực tiếp kết quả cache để ghi? Cách bảo vệ là gì?

### Bài 12 — Policy version

Quy định sức chứa đổi từ 20 sang 30 giữa hai học kỳ. Một báo cáo cần giải thích quyết định ghi danh của học kỳ cũ. Vì sao chỉ dùng policy hiện tại có thể không phù hợp?

### Bài 13 — Lỗi trong pipeline

Một quy trình gồm **parse → validate → fetch from API → persist**. Hãy phân biệt đầu vào sai định dạng, API timeout và ghi database xung đột. Vì sao không nên trả None cho cả ba rồi xem là “không có dữ liệu”?

### Bài 14 — Refactor hay đổi hành vi?

Trước đây một batch job cho phép ghi danh lại và tạo hai bản ghi. Khi chuyển về chính sách chung, bạn đổi thành từ chối nếu đã ghi danh. Đây có phải refactor không? Cần làm gì trước khi thay đổi?

### Bài 15 — Phân tán và quy tắc chung

Một dịch vụ Python và một dịch vụ Java cùng cần áp dụng quy tắc học viên được ghi danh. Nêu hai cách giữ nhất quán quy tắc và đánh đổi của từng cách.

### Bài 16 — Thiết kế hàm tổng quát

Cho:

~~~python
def process(data, mode, strict, notify, use_cache, retry):
    ...
~~~

Hãy chỉ ra ba vấn đề của giao diện này và đề xuất cách chia theo nhiệm vụ hoặc chính sách thực sự.

## 32. Gợi ý lời giải

**Bài 1.** **require_nonempty(strip_text("   "))** gọi strip trước, nhận chuỗi rỗng rồi phát sinh ValueError. Nếu gọi **strip_text(require_nonempty("   "))**, bước require_nonempty thấy chuỗi chứa dấu cách là truthy, nên trả về chuỗi đó; strip sau trả chuỗi rỗng mà không phát sinh cùng lỗi. Thứ tự biến đổi có ý nghĩa.

**Bài 2.** Hợp thành \(f\circ g:\mathrm{str}\to\mathrm{bool}\). Không thể thay h nhận list[int] trực tiếp sau g trả int nếu không có bước phù hợp tạo list[int] hoặc đổi hợp đồng.

**Bài 3.** API từ chối vì 10<10 sai; batch chấp nhận vì 10<=10 đúng. Cần xác nhận quy tắc nghiệp vụ đúng, viết test tại ngưỡng rồi mới hợp nhất hai bản triển khai.

**Bài 4.** Chưa nên gom thành một policy chung. Hai phép so sánh giống cú pháp nhưng điều kiện thay đổi, lỗi và miền dữ liệu có thể khác; có thể dùng toán tử chung ở mức thấp nhưng giữ **hai chính sách miền** có tên rõ.

**Bài 5.** compute_total là hàm thuần trong mô hình số học phù hợp, dễ kiểm thử với bảng đầu vào/đầu ra. save_total có tác dụng phụ ghi DB và cần kiểm thử giao diện/hạ tầng. Một application service có thể tính trước rồi ghi, đồng thời xác định hợp đồng lỗi.

**Bài 6.** Với active_count=capacity, lý do là **course_full**. Nếu đồng thời **already_enrolled=True**, vì kiểm tra already_enrolled đứng trước hạn mức, lý do trả về là **already_enrolled**.

**Bài 7.** Hai yêu cầu cùng đọc snapshot cũ và cùng thấy còn chỗ; tính đúng của hàm thuần không bảo đảm dữ liệu không đổi giữa kiểm tra và ghi. Cần transaction, bảo vệ cập nhật số chỗ theo điều kiện, khóa/cô lập phù hợp và ràng buộc duy nhất cho đăng ký.

**Bài 8.** Có thể tách: adapter HTTP parse/validate định dạng; domain policy đánh giá quy tắc; application service điều phối; repository và notification adapter thực hiện I/O. Phần chuẩn hóa dữ liệu và đánh giá chính sách có thể là hàm thuần khi đầu vào đầy đủ.

**Bài 9.** Nếu mỗi bước duyệt toàn bộ n phần tử và tạo list mới, thời gian O(n), bộ nhớ phụ cho danh sách trung gian/kết quả O(n). Generator có thể giảm bộ nhớ trung gian khi dữ liệu được xử lý và tiêu thụ tuần tự; tổng RAM vẫn phụ thuộc nơi lưu đầu vào/đầu ra.

**Bài 10.** Có thể có n round-trip SQL, mỗi lượt có độ trễ, khiến tổng thời gian lớn. Có thể batch truy vấn cho nhiều học viên hoặc xây chỉ mục/cache phù hợp; phải giữ quyền truy cập, tính nhất quán, giới hạn kích thước lô và chính sách dữ liệu thiếu.

**Bài 11.** Kết quả cache cũ có thể nói còn chỗ khi khóa đã đầy. Backend phải đọc/truy vấn trạng thái có thẩm quyền và bảo vệ hạn mức tại bước ghi bằng transaction/ràng buộc phù hợp; cache chỉ có thể hỗ trợ UX hoặc tối ưu có kiểm soát.

**Bài 12.** Báo cáo lịch sử phải đánh giá theo phiên bản chính sách có hiệu lực tại thời điểm của quyết định, nếu đó là yêu cầu nghiệp vụ. Chỉ dùng policy mới có thể giải thích sai kết quả cũ.

**Bài 13.** Parse/validate lỗi là đầu vào không hợp lệ; timeout là lỗi hạ tầng có thể cần retry; xung đột database có thể cần xử lý giao dịch hoặc trả lỗi cạnh tranh. None cho mọi trường hợp che nguyên nhân và làm người gọi không biết nên làm gì.

**Bài 14.** Không. Từ cho phép trùng sang từ chối là thay đổi hành vi nghiệp vụ. Cần xác nhận quy tắc mong muốn, làm rõ dữ liệu cũ, bổ sung kiểm thử, rồi triển khai thay đổi chính sách có chủ đích trước hoặc cùng kế hoạch rõ ràng với refactor.

**Bài 15.** Một phương án là **dịch vụ đánh giá chính sách chung** với API có hợp đồng/version, đổi lại thêm độ trễ và phụ thuộc mạng. Phương án khác là **hai triển khai được quản lý theo một đặc tả và contract tests chung**, đổi lại phải đồng bộ thay đổi và giám sát sai lệch. Nếu các dịch vụ cùng ngôn ngữ, thư viện chia sẻ có phiên bản cũng có thể hữu ích.

**Bài 16.** Tên process không rõ; các cờ tạo ra nhiều tổ hợp và khó hiểu; tác dụng phụ notify/retry/cache bị trộn với biến thể nghiệp vụ. Có thể dùng các hàm **validate_data**, **evaluate_policy**, **persist_result**, **schedule_notification** và cấu hình có kiểu cho trường hợp thực sự cần; không nhất thiết tạo nhiều helper nếu chúng chỉ chuyển tiếp vô nghĩa.

## 33. Checklist trước khi đưa chức năng hợp thành vào hệ thống

### Ngữ nghĩa và hợp đồng

- [ ] Các hàm có tên phản ánh đúng ý định?
- [ ] Đầu ra của bước trước có tương thích với đầu vào bước sau?
- [ ] Đã xác định đơn vị, miền giá trị, None và trường hợp không hợp lệ?
- [ ] Thứ tự chuyển đổi và thứ tự kiểm tra có được bảo vệ?
- [ ] Đã phân biệt trả kết quả bị từ chối với phát sinh lỗi?
- [ ] Hàm có thay đổi trạng thái hoặc truy cập I/O không?

### Tránh trùng lặp

- [ ] Đã phân biệt trùng **quy tắc nghiệp vụ** với trùng cú pháp tình cờ?
- [ ] Những kênh có cùng quyết định đã dùng chung nguồn chính sách?
- [ ] Có bản sao nào chứa dấu so sánh hoặc nhánh khác nhau?
- [ ] Quy tắc có thể được kiểm thử độc lập?
- [ ] Có giữ phần khác biệt chính đáng giữa các miền không?
- [ ] Có trừu tượng hóa quá sớm hoặc tạo mô-đun utils quá rộng không?

### Hệ thống và hiệu năng

- [ ] Quy tắc tại client có được backend xác minh tại nơi ghi?
- [ ] Transaction và ràng buộc DB có bảo vệ cạnh tranh đồng thời?
- [ ] Có xử lý lỗi mạng, retry và idempotency phù hợp?
- [ ] Có nguy cơ N+1 queries hoặc nhiều bản sao trung gian?
- [ ] Nếu cache, có cơ chế hết hạn/vô hiệu hóa và xác thực cuối cùng?
- [ ] Các dịch vụ dùng phiên bản chính sách nhất quán trong phạm vi yêu cầu?
- [ ] Có ranh giới rõ giữa quyết định, ghi dữ liệu và thông báo?

### Kiểm thử và bảo trì

- [ ] Có unit tests cho policy và các phép biến đổi?
- [ ] Có test đường đi của toàn pipeline?
- [ ] Có integration/concurrency tests cho phần DB?
- [ ] Đã kiểm thử các giá trị biên, lý do từ chối và trường hợp nhiều điều kiện sai?
- [ ] Refactor có được tách khỏi thay đổi hành vi?
- [ ] Người bảo trì có thể chỉ đúng **một nơi** để sửa quy tắc khi nghiệp vụ thay đổi?

## 34. Tổng kết

**Hợp thành chức năng** giúp xây hành vi lớn từ những bước nhỏ có hợp đồng rõ ràng. Phép hợp thành toán học \(f\circ g\) nhấn mạnh sự tương thích đầu vào–đầu ra và tầm quan trọng của thứ tự thực thi. Trong chương trình, tư duy này mở rộng thành **pipeline biến đổi dữ liệu**, **hàm điều phối**, **dịch vụ ứng dụng** và **các mô-đun có trách nhiệm rõ**.

**Tránh lặp lại quy tắc xử lý** đòi hỏi nhận diện tri thức nghiệp vụ cần có **một nguồn định nghĩa có thẩm quyền**. Đây không phải lời kêu gọi gom mọi đoạn mã giống nhau vào một hàm chung: những miền khác nghĩa có thể cần những quy tắc riêng, và một abstraction quá rộng cũng tạo thêm chi phí bảo trì.

Khi áp dụng cho ghi danh khóa học, ta có thể dùng **hàm chính sách thuần** để thống nhất quyết định, **dịch vụ điều phối** để ghép các bước và **giao dịch dữ liệu** để bảo vệ bất biến trong môi trường đồng thời. Kiểm thử, hợp đồng, chính sách phiên bản và đánh giá I/O giúp sự tái sử dụng không làm mất tính đúng.

Câu hỏi trọng tâm không phải chỉ là **“đã tách thành bao nhiêu hàm?”**, mà là **“mỗi quy tắc được định nghĩa ở đâu, những bước được ghép theo hợp đồng nào, và điều gì bảo đảm toàn bộ quy trình vẫn đúng khi dữ liệu, người dùng và hệ thống thay đổi?”**

