# Rẽ nhánh, điều kiện kết hợp và cách tránh logic khó theo dõi

Một nền tảng học tập cần quyết định có cho phép người học đăng ký khóa học hay không. Người học phải đăng nhập, tài khoản không bị khóa, khóa học còn mở, đã hoàn tất các bài tiên quyết và vẫn còn chỗ. Nếu viết mọi yêu cầu vào một biểu thức `if` dài, chương trình có thể chạy được nhưng khó trả lời: **điều kiện nào không thỏa, điều kiện nào được kiểm tra trước, và có trường hợp nào vô tình được phép đăng ký không?**

Rẽ nhánh (*branching*) giúp chương trình thực hiện những hành động khác nhau tùy theo trạng thái và dữ liệu. Nhưng rẽ nhánh đúng không chỉ là đặt `if`, `elif` và `else` đúng cú pháp. Ta phải chuyển yêu cầu thành **mệnh đề logic**, xét **mọi tổ hợp đầu vào quan trọng**, quản lý **thứ tự đánh giá** và tổ chức mã để người khác kiểm chứng được điều kiện nào dẫn đến kết quả nào.

Bài học thuộc chương **Nền tảng lập trình** của nền tảng khoa học máy tính. Các ví dụ chủ yếu dùng **Python 3** để tập trung vào tư duy, nhưng nguyên tắc áp dụng rộng cho Java, JavaScript, C#, SQL và các ngôn ngữ khác nếu lưu ý sự khác biệt về toán tử, kiểu dữ liệu và cách đánh giá biểu thức.

Sau bài học, bạn có thể giải thích và áp dụng các kỹ thuật:

1. Chuyển quy tắc nghiệp vụ thành biểu thức Boolean đúng.
2. Phân biệt các nhánh độc lập, loại trừ nhau và thứ tự ưu tiên.
3. Dùng `and`, `or`, `not`, dấu ngoặc và đánh giá ngắn mạch một cách an toàn.
4. Giảm độ sâu lồng nhau bằng **guard clause**, tên điều kiện có nghĩa và bảng quyết định.
5. Kiểm thử trường hợp biên, các tổ hợp điều kiện và chính sách từ chối.
6. Phân biệt logic trong chương trình với những ràng buộc thực tế của dữ liệu, cơ sở dữ liệu và hệ thống đồng thời.

## 1. Rẽ nhánh điều khiển luồng thực thi như thế nào?

Chương trình không nhất thiết chạy mọi câu lệnh theo một đường thẳng. Một **câu lệnh điều kiện** quyết định thực thi hoặc bỏ qua một nhánh tùy theo kết quả đánh giá điều kiện.

~~~python
completed_lessons = 8

if completed_lessons >= 5:
    print("Đủ điều kiện nhận chứng nhận")
else:
    print("Chưa đủ điều kiện")
~~~

Với dữ liệu mẫu, chương trình in thông báo đủ điều kiện. Khi `completed_lessons = 4`, nhánh `else` được thực thi.

Sơ đồ đơn giản:

~~~text
             [completed_lessons >= 5?]
                        |
              +---------+---------+
              |                   |
             Đúng                Sai
              |                   |
       [Đủ điều kiện]     [Chưa đủ điều kiện]
              |                   |
              +---------+---------+
                        |
                     Tiếp tục
~~~

### 1.1. Điều kiện phải được định nghĩa từ đặc tả

Tại sao là **5** bài học? Điều kiện dùng `>=` hay `>`? Có tính những bài đang học dở không? Đây là câu hỏi **đặc tả bài toán**, không phải câu hỏi cú pháp.

Nếu yêu cầu là “hoàn thành **ít nhất** 5 bài”, phép so sánh đúng là:

\[
completed\_lessons\ge5.
\]

Nếu dùng `> 5`, người đã hoàn thành đúng 5 bài sẽ bị từ chối. Một ký tự khác nhau trong toán tử có thể làm sai cả quy tắc nghiệp vụ.

### 1.2. Điều kiện không nhất thiết chỉ là phép so sánh số

Điều kiện có thể dựa vào:

- Giá trị Boolean: `is_active`.
- Quan hệ so sánh: `score >= 80`.
- Tính thuộc tập: `role in allowed_roles`.
- Sự tồn tại của dữ liệu: `lesson is not None`.
- Kết quả gọi hàm kiểm tra: `has_completed_prerequisites(user, course)`.

Điểm chung là điều kiện phải được diễn giải thành **đúng hoặc sai** theo quy tắc của ngôn ngữ. Đừng đồng nhất “biểu thức có thể dùng trong `if`” với “biểu thức đã được thiết kế đúng về mặt nghiệp vụ”.

## 2. `if`, `elif`, `else` và các nhánh độc lập

Trong Python, chuỗi:

~~~python
if condition_a:
    action_a()
elif condition_b:
    action_b()
else:
    action_default()
~~~

có nghĩa:

1. Kiểm tra `condition_a`. Nếu đúng, chạy `action_a()` và **không kiểm tra** `condition_b` của cùng chuỗi.
2. Nếu A sai, kiểm tra B. Nếu B đúng, chạy `action_b()`.
3. Nếu tất cả điều kiện trước đều sai, chạy nhánh `else`.

**Tối đa một nhánh** trong một chuỗi `if/elif/else` được chọn. Điều đó khác với **nhiều câu lệnh `if` độc lập**.

### 2.1. Hai điều kiện độc lập có thể cùng đúng

~~~python
is_student = True
has_discount_code = True

benefits = []

if is_student:
    benefits.append("student")

if has_discount_code:
    benefits.append("coupon")

assert benefits == ["student", "coupon"]
~~~

Hai `if` riêng biệt đều có thể chạy. Nếu thay `if` thứ hai bằng `elif`, điều kiện mã giảm giá sẽ bị **bỏ qua khi `is_student` đã đúng**.

Vì vậy:

- Dùng **các `if` độc lập** khi nhiều quy tắc có thể được áp dụng cùng lúc.
- Dùng **`if/elif/else`** khi cần chọn **một nhánh trong số nhiều lựa chọn theo thứ tự ưu tiên**.

Nếu các hành động có tác động cộng dồn (giảm giá, cấp huy hiệu, ghi log), còn phải xác định **chúng có được kết hợp hay không**. Việc chuyển `if` sang `elif` không chỉ là thay đổi cách trình bày; nó có thể làm thay đổi kết quả.

### 2.2. `else` là phần còn lại, không phải một điều kiện mới

~~~python
if score >= 80:
    level = "Giỏi"
elif score >= 50:
    level = "Đạt"
else:
    level = "Chưa đạt"
~~~

Nhánh `else` có nghĩa “**không thỏa bất kỳ điều kiện nào ở trên**”. Trong phạm vi `score` là điểm số hợp lệ, trường hợp đó tương ứng `score < 50`.

Nếu đầu vào có thể là `None` hoặc chuỗi không chuyển được sang số, phép so sánh có thể **ném lỗi trước khi tới `else`**. `else` không tự xử lý mọi dữ liệu không hợp lệ.

## 3. Đại số Boolean: nền tảng để kết hợp điều kiện

Một **mệnh đề Boolean** có hai giá trị logic: **True** và **False**. Các phép toán cơ bản:

- \(A\land B\): “A **và** B”, đúng khi cả hai đúng.
- \(A\lor B\): “A **hoặc** B”, đúng khi ít nhất một trong hai đúng.
- \(\neg A\): “**không** A”, đảo giá trị đúng/sai.

Trong Python, chúng thường được viết bằng `and`, `or` và `not`.

### 3.1. Bảng chân trị

| A | B | `A and B` | `A or B` | `not A` |
| --- | --- | --- | --- | --- |
| False | False | False | False | True |
| False | True | False | True | True |
| True | False | False | True | False |
| True | True | True | True | False |

Điểm cần nhớ:

**AND** yêu cầu **cả hai** điều kiện.

\[
\text{được đăng ký}=
\text{đã đăng nhập}\land\text{còn chỗ}.
\]

**OR** chỉ yêu cầu **ít nhất một** điều kiện.

\[
\text{được xem tài liệu}=
\text{đã mua}\lor\text{được cấp quyền miễn phí}.
\]

**NOT** phủ định một điều kiện.

\[
\text{bị khóa}=\neg\text{đang hoạt động}.
\]

Với điều kiện nghiệp vụ, cần kiểm tra xem từ “hoặc” trong ngôn ngữ tự nhiên có thật sự là **OR bao hàm** (cả A và B cùng đúng vẫn chấp nhận) hay muốn **đúng một trong hai** (*exclusive OR*, XOR).

### 3.2. “Hoặc” bao hàm và XOR

~~~python
has_email = True
has_phone = True

either_contact = has_email or has_phone
exactly_one_contact = has_email != has_phone

assert either_contact is True
assert exactly_one_contact is False
~~~

Ví dụ “người dùng cung cấp email **hoặc** số điện thoại” cần làm rõ:

- **Ít nhất một phương thức:** `email_present or phone_present`.
- **Đúng một phương thức:** `email_present != phone_present` khi cả hai là Boolean thực sự.

Không thể suy ra ý nghĩa XOR chỉ từ chữ “hoặc” trong một mô tả chưa được xác nhận.

### 3.3. Phép kéo theo trong yêu cầu nghiệp vụ

Quy tắc “nếu tài khoản là giáo viên thì phải xác minh danh tính” có dạng:

\[
is\_teacher\Rightarrow is\_verified.
\]

Mệnh đề này tương đương:

\[
\neg is\_teacher\lor is\_verified.
\]

Điều đó **không** có nghĩa “chỉ giáo viên mới được xác minh”. Người không phải giáo viên có thể đã được xác minh; khi đó quy tắc vẫn đúng.

Phân biệt **điều kiện cần**, **điều kiện đủ** và **hai chiều tương đương** giúp tránh viết những nhánh chặn sai người dùng.

## 4. Thứ tự ưu tiên toán tử và dấu ngoặc

Trong Python, khi chỉ xét ba phép logic này, thứ tự ưu tiên từ cao xuống thấp là:

1. `not`.
2. `and`.
3. `or`.

Ví dụ:

~~~python
is_teacher = False
is_admin = True
course_is_open = False

a = is_teacher or is_admin and course_is_open
b = (is_teacher or is_admin) and course_is_open

assert a is False  # False or (True and False)
assert b is False  # (False or True) and False
~~~

Ví dụ trên tình cờ cho cùng kết quả; để thấy khác biệt, đổi `is_teacher=True`:

~~~python
is_teacher = True
is_admin = False
course_is_open = False

a = is_teacher or is_admin and course_is_open
b = (is_teacher or is_admin) and course_is_open

assert a is True
assert b is False
~~~

Hai biểu thức có **ngữ nghĩa khác nhau**:

\[
A\lor(B\land C)
\quad\ne\quad
(A\lor B)\land C
\]

trong tổng quát.

### 4.1. Đặt ngoặc để thể hiện ý nghĩa, không chỉ để làm đúng cú pháp

Nếu quy tắc là “giáo viên **hoặc** quản trị viên, **và** khóa học phải đang mở”, hãy viết:

~~~python
can_access = (is_teacher or is_admin) and course_is_open
~~~

Nếu quy tắc là “giáo viên luôn được quyền truy cập; quản trị viên chỉ được vào khi khóa học mở”, biểu thức là:

~~~python
can_access = is_teacher or (is_admin and course_is_open)
~~~

Trước khi thêm dấu ngoặc, cần xác định **quy tắc thực tế**. Dấu ngoặc không thể sửa một yêu cầu nghiệp vụ chưa rõ.

### 4.2. Một số toán tử so sánh

~~~python
score = 75

assert 0 <= score <= 100
assert score >= 50 and score < 80
assert not (score < 50 or score >= 80)
~~~

Python cho phép **so sánh nối chuỗi** như `0 <= score <= 100`. Đây không phải phép so từng phần rồi so `True` với 100. Nó là một cách diễn đạt hai điều kiện liên tiếp, với ngữ nghĩa đánh giá riêng của so sánh nối chuỗi.

Không nên sao chép cú pháp nối chuỗi sang ngôn ngữ khác mà chưa kiểm tra: không phải ngôn ngữ nào cũng hỗ trợ hoặc hiểu như Python.

### 4.3. So sánh không đồng nghĩa với phép gán

Trong Python:

- `x = 5`: gán giá trị cho biến.
- `x == 5`: kiểm tra bằng nhau.
- `x != 5`: kiểm tra khác nhau.
- `x is None`: kiểm tra danh tính với đối tượng đơn nhất `None`.

Nhầm phép gán và phép so sánh là lỗi cổ điển trong nhiều ngôn ngữ. Một số ngôn ngữ cho phép phép gán trong biểu thức điều kiện, nên kiểm tra kiểu, cảnh báo compiler và review mã rất quan trọng.

## 5. Đánh giá ngắn mạch: `and` và `or` không luôn tính cả hai vế

Python đánh giá các toán hạng của `and` và `or` theo thứ tự từ trái sang phải và **dừng khi đã xác định được kết quả theo tính đúng/sai**:

- Với `A and B`: nếu A sai, B **không được đánh giá**.
- Với `A or B`: nếu A đúng, B **không được đánh giá**.

Đó là **short-circuit evaluation** (đánh giá ngắn mạch).

### 5.1. Dùng short-circuit để kiểm tra an toàn

~~~python
def first_item_or_none(values):
    if values is not None and len(values) > 0:
        return values[0]
    return None


assert first_item_or_none(None) is None
assert first_item_or_none([]) is None
assert first_item_or_none([7, 8]) == 7
~~~

Điều kiện `len(values) > 0` chỉ được đánh giá khi `values is not None` đúng. Đảo thứ tự có thể gây lỗi:

~~~python
# Có thể ném TypeError nếu values là None:
# if len(values) > 0 and values is not None:
#     ...
~~~

Một cách tổ chức an toàn khác là dùng guard clause:

~~~python
def first_item_or_none(values):
    if values is None:
        return None
    if not values:
        return None
    return values[0]
~~~

### 5.2. Đánh giá ngắn mạch và chi phí

Giả sử `is_cached(key)` rẻ, còn `fetch_remote(key)` cần gọi dịch vụ mạng. Điều kiện:

~~~python
if is_cached(key) or fetch_remote(key):
    ...
~~~

có thể tránh gọi mạng khi dữ liệu cache đủ để cho giá trị đúng theo logic **đã định nghĩa**. Nhưng biểu thức này thường là dấu hiệu cần rà soát: `fetch_remote` có thể trả dữ liệu chứ không trả Boolean, có thể gây lỗi, và **cache hit** không nhất thiết nghĩa là được phép bỏ mọi bước kiểm tra khác.

Đừng tối ưu thứ tự điều kiện mà vô tình thay đổi **quy tắc bảo mật, dữ liệu hoặc tác động phụ**.

### 5.3. Python `and` và `or` trả về toán hạng, không luôn trả bool

~~~python
value = "" or "Mặc định"
assert value == "Mặc định"

result = 0 and 123
assert result == 0
assert type(result) is int
~~~

Trong Python, `A or B` trả toán hạng có tính chân trị (*truthiness*) đầu tiên là đúng, hoặc toán hạng cuối; `A and B` trả toán hạng đầu tiên có tính chân trị sai, hoặc toán hạng cuối. Vì vậy:

~~~python
requested_limit = 0
limit = requested_limit or 100
assert limit == 100
~~~

Đoạn trên **làm mất giá trị 0 hợp lệ** nếu 0 có nghĩa “không trả kết quả”. Khi muốn dùng mặc định **chỉ khi thiếu giá trị**:

~~~python
requested_limit = 0
limit = 100 if requested_limit is None else requested_limit
assert limit == 0
~~~

### 5.4. Đừng dựa vào tác dụng phụ bị ngắn mạch bỏ qua

~~~python
calls = []

def record_second():
    calls.append("called")
    return True

if True or record_second():
    pass

assert calls == []
~~~

Nếu chương trình cần ghi log, đo lường hoặc thay đổi dữ liệu, không nên giấu thao tác đó ở vế phải của một biểu thức Boolean mà **không chắc nó sẽ được thực hiện**.

Tốt hơn: tách **kiểm tra điều kiện** khỏi **hành động có tác dụng phụ**, trừ khi ngắn mạch chính là hợp đồng được thiết kế và kiểm thử.

## 6. Giá trị Boolean thực sự và truthiness

Python cho phép nhiều giá trị không phải `bool` xuất hiện trong câu lệnh `if`:

| Giá trị | Kết quả khi dùng làm điều kiện |
| --- | --- |
| `False` | Sai |
| `None` | Sai |
| `0`, `0.0` | Sai |
| `""` | Sai |
| `[]`, `{}`, `set()` | Sai |
| Số khác 0 | Đúng |
| Chuỗi không rỗng | Đúng |
| Danh sách/tập hợp không rỗng | Đúng |

Điều này được gọi là **truthiness**. Nó rất tiện khi kiểm tra dữ liệu rỗng, nhưng có thể làm mất những **khác biệt nghiệp vụ**.

### 6.1. “Thiếu”, “rỗng” và “không” có thể khác nhau

Giả sử API có trường `comment`:

- Không truyền trường: không đổi ghi chú hiện tại.
- Truyền `""`: xóa nội dung ghi chú.
- Truyền một chuỗi khác: cập nhật ghi chú.

Nếu viết:

~~~python
if payload.get("comment"):
    update_comment(payload["comment"])
~~~

thì chuỗi rỗng sẽ bị bỏ qua, khiến thao tác **xóa ghi chú không bao giờ diễn ra**.

Một cách xử lý rõ ràng:

~~~python
MISSING = object()

def requested_comment_update(payload: dict):
    value = payload.get("comment", MISSING)

    if value is MISSING:
        return ("NO_CHANGE", None)
    if not isinstance(value, str):
        return ("INVALID", None)
    return ("UPDATE", value)


assert requested_comment_update({})[0] == "NO_CHANGE"
assert requested_comment_update({"comment": ""}) == ("UPDATE", "")
assert requested_comment_update({"comment": "Mới"}) == ("UPDATE", "Mới")
~~~

Khi dữ liệu phân biệt **thiếu**, **null**, **rỗng** và **giá trị cụ thể**, cần mô hình hóa từng trạng thái thay vì gộp tất cả dưới `if not value`.

### 6.2. Kiểu tường minh cho quy tắc quan trọng

Nếu một trường “đã xác minh” bắt buộc là Boolean, đừng giả định chuỗi `"false"` có nghĩa là False:

~~~python
assert bool("false") is True
assert bool("") is False
~~~

Chuỗi không rỗng có truthiness đúng. Với dữ liệu JSON, form hay biến môi trường, phải **parse và kiểm tra kiểu** theo hợp đồng trước khi dùng trong nhánh điều kiện. Python type hints không tự động biến dữ liệu bên ngoài thành đúng kiểu.

## 7. Các nhánh chồng lấn và thứ tự ưu tiên

Xét việc phân loại điểm:

~~~python
def classify_wrong(score: int) -> str:
    if score >= 50:
        return "Đạt"
    elif score >= 80:
        return "Giỏi"
    return "Chưa đạt"
~~~

Nhánh `score >= 80` **không bao giờ được chọn**: mọi điểm từ 80 trở lên đều đã thỏa `score >= 50` và quay về ở nhánh đầu.

Sửa lại:

~~~python
def classify_score(score: int) -> str:
    if not 0 <= score <= 100:
        raise ValueError("Điểm phải thuộc [0, 100]")
    if score >= 80:
        return "Giỏi"
    elif score >= 50:
        return "Đạt"
    return "Chưa đạt"


assert classify_score(100) == "Giỏi"
assert classify_score(80) == "Giỏi"
assert classify_score(79) == "Đạt"
assert classify_score(50) == "Đạt"
assert classify_score(49) == "Chưa đạt"
~~~

### 7.1. Thứ tự là một phần của đặc tả

Chuỗi nhánh có thể mô tả một **ưu tiên**:

1. Từ chối dữ liệu không hợp lệ.
2. Xử lý trường hợp đặc biệt nghiêm trọng.
3. Xử lý các trường hợp ưu tiên thấp hơn.
4. Có nhánh mặc định.

Đổi thứ tự có thể đổi kết quả khi **nhiều điều kiện cùng đúng**. Nếu không chủ ý ưu tiên, nên thiết kế các điều kiện **loại trừ lẫn nhau** hoặc tách những thao tác độc lập thành các `if` riêng.

### 7.2. Khoảng giá trị: hiểu rõ đầu mút

Đối với điểm số nguyên trong \([0,100]\):

| Khoảng | Kết quả |
| --- | --- |
| \(80\le score\le100\) | Giỏi |
| \(50\le score<80\) | Đạt |
| \(0\le score<50\) | Chưa đạt |

Viết rành mạch các khoảng giúp tránh:

- **Khe hở:** điểm nào đó không thuộc nhánh nào.
- **Chồng lấn ngoài ý muốn:** một điểm thỏa nhiều nhánh nhưng thứ tự che giấu.
- **Sai biên:** điểm đúng bằng 50 hoặc 80 bị xử lý sai.

Nếu điểm là số thực, cần định nghĩa xử lý **NaN**, vô hạn hoặc giá trị làm tròn. Trong Python, so sánh lớn/nhỏ với NaN có thể đều cho kết quả False, khiến một chuỗi nhánh rơi xuống `else` một cách khó nhận ra.

## 8. Logic lồng sâu và guard clause

Một biểu hiện mã khó theo dõi là **mũi tên lồng nhau** (*arrow code*): mỗi quy tắc lại mở thêm một mức thụt lề.

~~~python
def may_start_course_nested(user, course):
    if user is not None:
        if user.is_authenticated:
            if not user.is_suspended:
                if course is not None:
                    if course.is_open:
                        if course.seats_available:
                            return True
    return False
~~~

Mã này có thể đáp ứng một số điều kiện, nhưng để biết “tại sao bị từ chối” phải lần qua nhiều cấp. Nó cũng chưa xét điều kiện tiên quyết hoặc đã đăng ký nếu nghiệp vụ yêu cầu.

**Guard clause** (nhánh chặn sớm) xử lý từng điều kiện không thỏa rồi **kết thúc đường đi hiện tại**:

~~~python
def may_start_course(user, course):
    if user is None:
        return False
    if not user.is_authenticated:
        return False
    if user.is_suspended:
        return False
    if course is None:
        return False
    if not course.is_open:
        return False
    if not course.seats_available:
        return False
    return True
~~~

Các nhánh gần như **phẳng**, dễ đọc từng điều kiện và dễ bổ sung lý do từ chối.

### 8.1. Guard clause không phải “luôn return càng sớm càng tốt”

Nhiều điểm `return` phù hợp nếu mỗi điểm có ý nghĩa rõ và không cần chung bước dọn dẹp. Nhưng với tài nguyên cần giải phóng, giao dịch hoặc thao tác phải chạy chắc chắn, cần dùng cơ chế như `try/finally`, context manager hoặc transaction thay vì để nhánh sớm bỏ qua công việc bắt buộc.

~~~python
def load_lines(path):
    with open(path, encoding="utf-8") as file:
        lines = file.readlines()

    if not lines:
        return []
    return [line.strip() for line in lines]
~~~

Context manager xử lý việc đóng tệp theo hợp đồng, kể cả khi có ngoại lệ trong khối. **Cấu trúc dễ đọc** phải đi cùng **quản lý tài nguyên đúng**, không chỉ ít thụt lề.

### 8.2. Khi vẫn nên giữ một nhánh lồng?

Nếu hai điều kiện cùng tạo một **ngữ cảnh**, ví dụ “chỉ khi xác thực thành công mới thực hiện nhiều thao tác phụ thuộc quyền”, việc đặt các thao tác trong một khối có thể làm ý nghĩa rõ hơn.

Mục tiêu không phải **xóa sạch mọi `if` lồng nhau**, mà là giảm những mức lồng khiến người đọc phải nhớ quá nhiều điều kiện cùng lúc.

## 9. Đặt tên điều kiện để chương trình diễn đạt quy tắc

So sánh hai cách:

~~~python
if (user is not None and user.active and
        course is not None and course.open and
        user.completed >= course.required and
        not user.blocked):
    ...
~~~

và:

~~~python
authenticated = user is not None and user.active
course_available = course is not None and course.open
prerequisites_met = (
    course_available
    and authenticated
    and user.completed >= course.required
)
account_allowed = authenticated and not user.blocked

if prerequisites_met and account_allowed:
    ...
~~~

Phiên bản đặt tên giúp bộc lộ các khái niệm, nhưng đoạn minh họa trên có một chi tiết quan trọng: `user.active` chưa chắc đồng nghĩa **đã xác thực**. Tên `authenticated` chỉ đúng nếu đó là **quy tắc hệ thống đã định nghĩa**. Nếu không, tên đẹp vẫn có thể che giấu một kiểm tra sai.

### 9.1. Tên điều kiện nên trả lời câu hỏi nghiệp vụ

Ưu tiên:

- `is_authenticated`.
- `has_active_subscription`.
- `prerequisites_met`.
- `can_view_private_material`.
- `course_has_capacity`.

Hạn chế các tên như:

- `flag1`, `check2`, `ok`.
- `is_not_unavailable`.
- `status_valid_flag` nếu không nói rõ “valid” theo tiêu chí nào.

Tên có nghĩa làm mã giống một **bản dịch có thể kiểm tra của yêu cầu**.

### 9.2. Tách điều kiện dài thành hàm nhỏ

~~~python
def has_required_lessons(completed_ids, required_ids):
    """Mọi bài tiên quyết đều đã hoàn thành."""
    return set(required_ids).issubset(completed_ids)


completed = {"L01", "L02", "L03"}
required = {"L01", "L03"}
assert has_required_lessons(completed, required)
~~~

Hàm có tên rõ giúp tái sử dụng logic và kiểm thử độc lập. Nhưng **không nên trích xuất mỗi phép so sánh đơn giản thành một hàm** khiến mã nhảy qua nhiều tệp chỉ để hiểu một điều kiện.

### 9.3. Điều kiện thuần (pure predicate) dễ suy luận

Một **predicate** nên ưu tiên nhận dữ liệu và trả kết quả mà **không tự cập nhật dữ liệu hoặc gọi dịch vụ không cần thiết**.

~~~python
def is_passing(score: int) -> bool:
    return score >= 50
~~~

Với cùng đầu vào, hàm này trả cùng kết quả, dễ kiểm thử và dùng trong biểu thức kết hợp.

Ngược lại, một hàm tên `has_capacity()` mà đồng thời **giảm số chỗ còn lại** sẽ làm điều kiện thay đổi trạng thái và trở nên nguy hiểm nếu được gọi hai lần. Tách **kiểm tra** khỏi **thao tác cập nhật** là mặc định tốt, nhưng khi cần bảo đảm nguyên tử trong hệ thống đồng thời, thao tác cập nhật phải kết hợp kiểm tra tại nơi lưu trữ có thẩm quyền.

## 10. Bảng quyết định: nhìn đủ tổ hợp thay vì đọc một biểu thức dài

Khi có nhiều điều kiện, **decision table** (bảng quyết định) mô tả kết quả cho những tình huống có ý nghĩa.

Ví dụ hệ thống cho đăng ký khóa học khi:

- Người dùng đã đăng nhập.
- Tài khoản không bị khóa.
- Khóa học đang mở.
- Đã hoàn thành bài tiên quyết.
- Còn chỗ.

Một bảng **ưu tiên kiểm tra** có thể như sau:

| Thứ tự | Đăng nhập | Bị khóa | Khóa mở | Đạt tiên quyết | Còn chỗ | Kết quả |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | Không | * | * | * | * | `UNAUTHENTICATED` |
| 2 | Có | Có | * | * | * | `ACCOUNT_LOCKED` |
| 3 | Có | Không | Không | * | * | `COURSE_CLOSED` |
| 4 | Có | Không | Có | Không | * | `PREREQUISITES_MISSING` |
| 5 | Có | Không | Có | Có | Không | `COURSE_FULL` |
| 6 | Có | Không | Có | Có | Có | `ALLOWED` |

Ký hiệu `*` nghĩa là **giá trị không cần xét cho hàng đó** vì một quy tắc có ưu tiên cao hơn đã quyết định kết quả.

Đây là **bảng theo thứ tự ưu tiên**, không phải bảng chân trị liệt kê đủ \(2^5=32\) tổ hợp. Bảng đã nén các trường hợp bằng quy tắc **first match wins** (hàng khớp đầu tiên quyết định).

### 10.1. Một triển khai thuần để tính quyết định

~~~python
from dataclasses import dataclass
from enum import Enum


class EnrollmentDecision(Enum):
    UNAUTHENTICATED = "unauthenticated"
    ACCOUNT_LOCKED = "account_locked"
    COURSE_CLOSED = "course_closed"
    PREREQUISITES_MISSING = "prerequisites_missing"
    COURSE_FULL = "course_full"
    ALLOWED = "allowed"


@dataclass(frozen=True)
class EnrollmentFacts:
    authenticated: bool
    account_locked: bool
    course_open: bool
    prerequisites_met: bool
    seats_available: bool


def decide_enrollment(facts: EnrollmentFacts) -> EnrollmentDecision:
    if not facts.authenticated:
        return EnrollmentDecision.UNAUTHENTICATED
    if facts.account_locked:
        return EnrollmentDecision.ACCOUNT_LOCKED
    if not facts.course_open:
        return EnrollmentDecision.COURSE_CLOSED
    if not facts.prerequisites_met:
        return EnrollmentDecision.PREREQUISITES_MISSING
    if not facts.seats_available:
        return EnrollmentDecision.COURSE_FULL
    return EnrollmentDecision.ALLOWED


ready = EnrollmentFacts(True, False, True, True, True)
assert decide_enrollment(ready) is EnrollmentDecision.ALLOWED

full = EnrollmentFacts(True, False, True, True, False)
assert decide_enrollment(full) is EnrollmentDecision.COURSE_FULL

locked = EnrollmentFacts(True, True, False, False, False)
assert decide_enrollment(locked) is EnrollmentDecision.ACCOUNT_LOCKED
~~~

Mã trên trả một **kết quả quyết định có tên rõ ràng**. Các nhánh được sắp đúng thứ tự bảng; trường hợp người dùng bị khóa và khóa học cũng đóng sẽ trả `ACCOUNT_LOCKED` trước theo ưu tiên đã định.

### 10.2. Vì sao dùng `Enum` thay vì chuỗi tùy tiện?

Nếu một nơi trả `"COURSE_FULL"`, nơi khác kiểm tra `"FULL"`, mã dễ phát sinh lỗi đánh máy khó phát hiện. Một tập kết quả được định nghĩa tập trung giúp kiểm tra những trạng thái hợp lệ và hỗ trợ kiểm thử.

Tuy nhiên, kiểu liệt kê cũng cần **quy tắc tương thích** khi dữ liệu được lưu hoặc truyền qua API. Khi thêm một lý do từ chối mới, ứng dụng khách cũ có thể chưa biết cách hiển thị nó.

### 10.3. Quy tắc ưu tiên phải được xác nhận

Không có quy luật phổ quát rằng “tài khoản bị khóa” phải được báo trước “khóa học đóng”. Sản phẩm có thể quyết định **không tiết lộ sự tồn tại của khóa học** cho người chưa xác thực; hoặc cần một mã lỗi chung để không làm lộ thông tin.

**Bảng quyết định phản ánh chính sách đã chọn**. Nó không tự quyết định chính sách thay người thiết kế.

## 11. Tránh tổ hợp điều kiện bùng nổ

Với \(k\) điều kiện Boolean độc lập, có:

\[
2^k
\]

tổ hợp giá trị. Mười điều kiện đã tạo tối đa **1.024 tổ hợp**; hai mươi điều kiện tạo hơn một triệu.

Không thể mặc định mỗi tổ hợp đều hợp lệ hoặc đều cần một hành động riêng. Một số tổ hợp là **trạng thái không thể có** theo bất biến hệ thống, số khác cho cùng kết quả.

### 11.1. Nhóm điều kiện theo ý nghĩa

Thay vì một chuỗi 15 điều kiện:

~~~text
is_logged_in
and email_verified
and not suspended
and correct_tenant
and course_open
and ...
~~~

có thể chia thành các nhóm:

~~~text
access_allowed
    = identity_valid
      AND authorization_valid

enrollment_allowed
    = access_allowed
      AND course_accepting_enrollments
      AND learning_prerequisites_met
      AND duplicate_enrollment_absent
~~~

Mỗi nhóm cần một **hợp đồng rõ và kiểm thử riêng**. Không nên sử dụng nhóm mang tên chung chung như `all_ok` mà không biết nó bảo đảm điều gì.

### 11.2. Phân tách quyết định và thực thi

Một cách tổ chức hữu ích:

~~~text
Đầu vào đã kiểm tra kiểu
          |
          v
Thu thập các sự kiện/trạng thái cần thiết
          |
          v
Tính quyết định (pure decision)
          |
          +-- từ chối --> lý do / kết quả API
          |
          +-- cho phép --> thực thi thao tác có kiểm soát
                                |
                                v
                         kiểm tra ràng buộc khi ghi
~~~

Việc tách bước quyết định giúp dễ kiểm thử, nhưng không thay thế **ràng buộc nguyên tử** tại thời điểm cập nhật dữ liệu dùng chung. Một quyết định hợp lệ tại \(t_1\) có thể không còn hợp lệ tại \(t_2\).

## 12. Các nhánh đầy đủ và loại trừ lẫn nhau

Với một biến trạng thái chỉ có vài giá trị hợp lệ, các nhánh nên bao phủ **mọi trạng thái được phép** và không vô tình xử lý một trạng thái bằng hai hành động mâu thuẫn.

~~~python
from enum import Enum


class LessonState(Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


def label_for_state(state: LessonState) -> str:
    if state is LessonState.DRAFT:
        return "Bản nháp"
    if state is LessonState.PUBLISHED:
        return "Đã phát hành"
    if state is LessonState.ARCHIVED:
        return "Lưu trữ"
    raise ValueError("Trạng thái chưa được hỗ trợ")
~~~

Nhánh lỗi cuối giúp tránh coi một trạng thái mới, chưa được xử lý, là “bản nháp” hoặc “đã phát hành” một cách im lặng.

### 12.1. `match/case` và nhóm giá trị

Từ Python 3.10, `match/case` có thể diễn đạt nhiều lựa chọn theo cấu trúc:

~~~python
def status_label(state: str) -> str:
    match state:
        case "draft":
            return "Bản nháp"
        case "published":
            return "Đã phát hành"
        case "archived":
            return "Lưu trữ"
        case _:
            raise ValueError("Trạng thái không hợp lệ")


assert status_label("draft") == "Bản nháp"
~~~

`match` phù hợp cho một số loại lựa chọn theo **mẫu dữ liệu**, nhưng không làm biến mất nhu cầu đặc tả và kiểm tra đầy đủ. Một chuỗi `if/elif` ngắn có thể rõ hơn nếu chỉ có hai quy tắc Boolean.

**Lưu ý:** `match/case` của Python là **structural pattern matching**, không chỉ là “switch” so sánh giá trị giống nhau trong mọi ngôn ngữ. Những mẫu phức tạp cần được học và kiểm thử riêng.

### 12.2. Khi các điều kiện không loại trừ nhau

Với các huy hiệu thành tích:

~~~python
badges = []
if completed_lessons >= 10:
    badges.append("Chăm chỉ")
if passed_final_exam:
    badges.append("Vượt qua bài thi")
if contributed_examples:
    badges.append("Đóng góp")
~~~

Một người có thể nhận **nhiều huy hiệu**. Ép đoạn này thành `elif` làm mất kết quả. Việc **liệt kê các giá trị trạng thái loại trừ nhau** và việc **tích lũy nhiều đặc tính đồng thời** là hai dạng bài toán rẽ nhánh khác nhau.

## 13. Rút gọn biểu thức: De Morgan và các quy tắc logic

Các phép tương đương Boolean giúp kiểm tra và đơn giản hóa điều kiện.

**Định luật De Morgan:**

\[
\neg(A\land B)\equiv(\neg A)\lor(\neg B),
\]

\[
\neg(A\lor B)\equiv(\neg A)\land(\neg B).
\]

Ví dụ:

~~~python
not_allowed = not (is_authenticated and account_active)
same_meaning = (not is_authenticated) or (not account_active)
assert not_allowed == same_meaning
~~~

### 13.1. Phủ định đúng một khoảng

Điều kiện điểm nằm trong khoảng:

\[
0\le score\le100.
\]

Phủ định:

\[
score<0\quad\lor\quad score>100.
\]

~~~python
def invalid_score(score: int) -> bool:
    return score < 0 or score > 100
~~~

**Sai thường gặp:** viết `score < 0 and score > 100`. Không có một số thực thông thường nào vừa nhỏ hơn 0 vừa lớn hơn 100, nên điều kiện này gần như luôn sai và không phát hiện được dữ liệu ngoài miền.

### 13.2. Tính phân phối

Với Boolean:

\[
A\land(B\lor C)
\equiv(A\land B)\lor(A\land C).
\]

Về logic, cả hai biểu thức tương đương. Nhưng trong chương trình thực tế, nếu các toán hạng **có tác dụng phụ, ném ngoại lệ hoặc đọc trạng thái có thể thay đổi**, hai cách viết có thể gọi hàm khác số lần hoặc khác thứ tự.

Ví dụ, vế A bên phải có thể bị đánh giá **hai lần**, còn ở vế trái chỉ một lần. Với những điều kiện phụ thuộc I/O hoặc dữ liệu thay đổi, đừng biến đổi đại số một cách máy móc.

### 13.3. Tương đương logic không thay thế đặc tả kiểu

Các phép biến đổi trên giả định \(A,B,C\) là **mệnh đề Boolean thuần**. Trong Python, `and`/`or` có thể trả chính **toán hạng**, không nhất thiết là `bool`. Nếu mã phụ thuộc **giá trị trả về** thay vì chỉ truthiness, biến đổi biểu thức còn phải giữ đúng ngữ nghĩa của ngôn ngữ.

Với các số dấu phẩy động đặc biệt như NaN, hoặc dữ liệu thiếu, những luật về quan hệ thứ tự cần giả thiết bổ sung; không được coi mọi phép so sánh số máy là thứ tự toàn phần chuẩn.

## 14. Nhánh điều kiện và chứng minh tính đúng chương trình

Một thuật toán có thể được mô tả bằng:

- **Tiền điều kiện**: đầu vào được phép như thế nào.
- **Các nhánh**: mỗi nhánh bảo đảm điều gì.
- **Hậu điều kiện**: khi kết thúc, kết quả phải thỏa quy tắc nào.

Xét hàm:

~~~python
def shipping_fee(weight_kg: float) -> int:
    """Đơn vị tiền tùy định nghĩa nghiệp vụ.

    0 < weight <= 1  -> phí 10
    1 < weight <= 5  -> phí 20
    5 < weight <= 20 -> phí 40
    """
    if not (0 < weight_kg <= 20):
        raise ValueError("Khối lượng không hợp lệ")
    if weight_kg <= 1:
        return 10
    if weight_kg <= 5:
        return 20
    return 40
~~~

Với tiền điều kiện \(0<w\le20\), ba nhánh:

1. \(0<w\le1\).
2. \(1<w\le5\).
3. \(5<w\le20\).

**Loại trừ nhau** và **phủ hết miền hợp lệ**. Vì hàm trả theo đúng bảng phí, hậu điều kiện được đáp ứng.

### 14.1. Cần chứng minh từng nhánh và tính đầy đủ

Một lập luận có cấu trúc:

1. Sau bước kiểm tra đầu vào, \(w\) thuộc \((0,20]\).
2. Nếu \(w\le1\), nhánh đầu trả đúng 10.
3. Nếu nhánh đầu không chạy, suy ra \(w>1\). Nếu thêm \(w\le5\), trả đúng 20.
4. Nếu hai nhánh đầu không chạy, suy ra \(w>5\). Từ tiền điều kiện \(w\le20\), nhánh cuối trả đúng 40.
5. Không còn miền hợp lệ nào chưa được xử lý.

Đây là **chứng minh bằng phân trường hợp**, kết nối trực tiếp với logic mệnh đề và tính đúng chương trình.

### 14.2. Xử lý NaN và dữ liệu bất thường

Trong Python, `float("nan")` không thỏa các phép so sánh thứ tự thông thường, nên `not (0 < weight_kg <= 20)` là True và hàm từ chối NaN. Tuy vậy, nếu đặc tả yêu cầu chỉ nhận số hữu hạn, nên kiểm tra rõ:

~~~python
import math

def valid_weight(weight: float) -> bool:
    return math.isfinite(weight) and 0 < weight <= 20


assert valid_weight(1.0)
assert not valid_weight(float("nan"))
assert not valid_weight(float("inf"))
assert not valid_weight(0.0)
~~~

Đây là ví dụ việc **làm rõ miền giá trị** giúp cả mã và chứng minh chính xác hơn.

## 15. Quy tắc bảo mật: tránh nhánh “cho phép” ngoài ý muốn

Trong các thao tác nhạy cảm, một lỗi logic có thể biến thành **lỗ hổng cấp quyền**.

Giả sử dữ liệu tiến độ riêng tư chỉ được xem khi:

- Người gọi đã được **xác thực**.
- Người gọi thuộc **đúng tổ chức (tenant)**.
- Người gọi là **chủ dữ liệu** hoặc có **vai trò quản trị được phép**.

Biểu thức đúng theo quy tắc đó:

\[
authenticated
\land same\_tenant
\land (is\_owner\lor is\_authorized\_admin).
\]

~~~python
def can_view_progress(
    authenticated: bool,
    same_tenant: bool,
    is_owner: bool,
    is_authorized_admin: bool,
) -> bool:
    return (
        authenticated
        and same_tenant
        and (is_owner or is_authorized_admin)
    )


assert can_view_progress(True, True, True, False)
assert can_view_progress(True, True, False, True)
assert not can_view_progress(False, True, True, True)
assert not can_view_progress(True, False, True, True)
assert not can_view_progress(True, True, False, False)
~~~

### 15.1. Một dấu ngoặc sai có thể vượt qua kiểm tra bắt buộc

~~~python
# SAI so với đặc tả nêu trên:
allowed = (
    authenticated
    and same_tenant
    and is_owner
    or is_authorized_admin
)
~~~

Vì `and` có ưu tiên cao hơn `or`, biểu thức sai tương đương:

~~~text
(authenticated AND same_tenant AND is_owner)
OR is_authorized_admin
~~~

Khi `is_authorized_admin=True`, chương trình có thể cho phép dù `authenticated=False` hoặc `same_tenant=False`. Đây là kiểu lỗi **bỏ qua một kiểm tra bắt buộc** vì thiếu dấu ngoặc.

### 15.2. Fail closed

Đối với quyền truy cập, một nguyên tắc an toàn là **từ chối mặc định** (*fail closed*): chỉ cho phép khi tất cả điều kiện cần đã được chứng minh đúng theo nguồn dữ liệu đáng tin.

~~~python
def authorize(request, record):
    if request.user is None:
        return False
    if not request.user.authenticated:
        return False
    if record is None:
        return False
    if request.user.tenant_id != record.tenant_id:
        return False
    return (
        request.user.id == record.owner_id
        or request.user.can_administer_progress
    )
~~~

Ví dụ này minh họa **cấu trúc nhánh**, không phải hệ thống xác thực hoàn chỉnh. Trường `authenticated` và vai trò quản trị phải được xác lập bởi **cơ chế xác thực/ủy quyền phía máy chủ**, không tin trực tiếp giá trị do client gửi lên.

### 15.3. Kiểm tra quyền không phải chỉ so ID

Client có thể đưa vào URL một `learner_id` bất kỳ. So sánh nó với giá trị trong request không chứng minh **người gọi có quyền truy cập**; cần xác định danh tính người gọi qua cơ chế tin cậy và kiểm tra quyền với tài nguyên đích.

Nếu dữ liệu riêng tư nằm ở nhiều dịch vụ, việc kiểm tra quyền còn phải gắn với **phạm vi tenant, chính sách chia sẻ và nơi thực thi có thẩm quyền**.

## 16. Từ nhiều cờ Boolean sang mô hình trạng thái

Một đối tượng bài học có thể bị mô tả bởi các cờ:

~~~text
is_draft
is_published
is_archived
~~~

Ba Boolean cho phép \(2^3=8\) tổ hợp. Nhưng có thể hệ thống chỉ chấp nhận **một trạng thái duy nhất tại mỗi thời điểm**. Những tổ hợp như cả `is_draft` và `is_published` đều True sẽ gây mâu thuẫn.

Nếu miền nghiệp vụ thực sự có ba trạng thái loại trừ nhau, nên mô hình hóa một biến:

~~~python
from enum import Enum


class PublicationState(Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"
~~~

Khi đó chỉ có ba trạng thái được định nghĩa, thay vì tám tổ hợp cờ.

### 16.1. State machine: quyết định phụ thuộc trạng thái hiện tại

Giả sử quy trình:

~~~text
DRAFT ------publish------> PUBLISHED
  ^                            |
  |                            | archive
  |                            v
  +------- (không hỗ trợ) ---- ARCHIVED
~~~

Hãy định nghĩa các chuyển trạng thái hợp lệ:

| Trạng thái hiện tại | Hành động | Trạng thái kế tiếp |
| --- | --- | --- |
| `DRAFT` | `publish` | `PUBLISHED` |
| `PUBLISHED` | `archive` | `ARCHIVED` |
| Mọi trường hợp khác | Bất kỳ hành động không được liệt kê | Từ chối |

~~~python
def transition(state: PublicationState, action: str):
    if state is PublicationState.DRAFT and action == "publish":
        return PublicationState.PUBLISHED
    if state is PublicationState.PUBLISHED and action == "archive":
        return PublicationState.ARCHIVED
    raise ValueError("Chuyển trạng thái không được phép")


assert transition(
    PublicationState.DRAFT, "publish"
) is PublicationState.PUBLISHED
~~~

Mô hình **máy trạng thái hữu hạn** giúp nhìn các nhánh theo **trạng thái và sự kiện**, đặc biệt hữu ích với đơn hàng, quy trình học, giao dịch, kết nối mạng và hệ thống có nhiều bước.

### 16.2. Cờ độc lập vẫn có chỗ dùng

Không nên biến mọi Boolean thành Enum. Ví dụ **đã xác thực** và **đã bật thông báo** có thể là hai thuộc tính **độc lập**; một người có thể vừa có vừa không có từng thuộc tính theo mọi tổ hợp hợp lệ.

Chỉ gộp thành trạng thái đơn khi có **ràng buộc loại trừ hoặc quy trình chuyển rõ ràng**.

## 17. Logic điều kiện và dữ liệu nhiều giá trị

Không phải mọi dữ liệu đầu vào đều có đúng hai trạng thái.

### 17.1. `None` khác `False` và `0`

~~~python
progress = None

if progress is None:
    message = "Chưa có dữ liệu tiến độ"
elif progress == 0:
    message = "Đã bắt đầu nhưng chưa hoàn thành bài nào"
else:
    message = "Đã có tiến độ"
~~~

Nếu thay bằng `if not progress`, hai trường hợp **không có dữ liệu** và **tiến độ bằng 0** sẽ bị gộp.

Khi biến là số nguyên không âm, còn nên kiểm tra số âm hoặc kiểu không phù hợp tại ranh giới đầu vào thay vì mặc định mọi giá trị khác 0 là một tiến độ hợp lệ.

### 17.2. SQL có logic ba giá trị

Trong SQL, biểu thức so sánh với `NULL` có thể cho kết quả **UNKNOWN**, không đơn giản giống Boolean `False` của Python.

~~~sql
-- Không dùng phép bằng để kiểm tra NULL:
SELECT id
FROM lessons
WHERE published_at = NULL;

-- Kiểm tra NULL theo cú pháp SQL:
SELECT id
FROM lessons
WHERE published_at IS NULL;
~~~

Trong mệnh đề `WHERE`, những hàng mà biểu thức kết quả là `UNKNOWN` không được chọn như hàng có điều kiện `TRUE`.

Nếu chuyển một quy tắc từ Python sang SQL, không thể giả định `None`/`NULL` và `not`/`NOT` có cùng bảng chân trị trong mọi trường hợp. Cần kiểm tra ngữ nghĩa của nơi thực thi, đặc biệt với ràng buộc duy nhất và phép so sánh chứa dữ liệu thiếu.

### 17.3. So chuỗi và chuẩn hóa

Với mã bài học, có thể phải phân biệt:

~~~text
"cs-101"
"CS-101"
"CS-101 "
~~~

Nếu hệ thống cho rằng chúng là cùng một mã, quy tắc chuẩn hóa phải rõ và nhất quán từ **API** đến **cơ sở dữ liệu**. Nếu mã phân biệt hoa/thường hoặc khoảng trắng có ý nghĩa, chuẩn hóa tự ý có thể làm gộp nhầm dữ liệu.

Điều kiện `code == requested_code` chỉ đúng theo **quy tắc bằng nhau của kiểu chuỗi đang dùng**, không tự mang nghĩa “hai mã nghiệp vụ tương đương”.

## 18. Rẽ nhánh trong hệ thống có dữ liệu thay đổi đồng thời

Rẽ nhánh đơn thuần không ngăn hai yêu cầu cùng vượt qua một kiểm tra khi trạng thái có thể bị thay đổi giữa lúc kiểm tra và lúc cập nhật.

Xét khóa học còn **một chỗ**:

~~~text
Request A: đọc seats=1 -> thấy còn chỗ
Request B: đọc seats=1 -> thấy còn chỗ
Request A: đăng ký thành công
Request B: đăng ký thành công

Kết quả: có thể vượt sức chứa nếu thao tác cập nhật thiếu đồng bộ.
~~~

Điều kiện:

~~~python
if seats_available:
    enroll_user()
~~~

có thể đúng tại thời điểm kiểm tra, nhưng **không đủ bảo đảm** hành động phía sau được thực thi trên **cùng một trạng thái nhất quán**.

### 18.1. TOCTOU: Time Of Check to Time Of Use

Đây là dạng lỗi **kiểm tra rồi mới sử dụng** (*time-of-check to time-of-use*). Khi dữ liệu dùng chung thay đổi, sự thật của điều kiện ở thời điểm \(t_1\) không nhất thiết còn đúng ở \(t_2\).

Với sức chứa, có thể cần thao tác cập nhật có điều kiện trong giao dịch:

~~~sql
UPDATE courses
SET remaining_seats = remaining_seats - 1
WHERE course_id = :course_id
  AND remaining_seats > 0;
~~~

Ứng dụng phải kiểm tra số dòng được cập nhật và thực hiện ràng buộc đăng ký người học trong **giao dịch/thiết kế nhất quán phù hợp**. Đoạn SQL riêng lẻ chưa giải quyết mọi vấn đề như đăng ký trùng, rollback, chính sách khóa và phản hồi lỗi.

### 18.2. Tách logic đơn luồng và hợp đồng hệ thống

Hàm `decide_enrollment` ở phần 10 hữu ích để tính một quyết định **trên snapshot dữ liệu**. Nhưng phép ghi cuối cùng phải tuân thủ các **ràng buộc đang có tại nguồn lưu trữ có thẩm quyền**.

Phân biệt:

- **Logic điều kiện:** quyết định nào đúng trên một bộ dữ kiện?
- **Độ đúng dưới đồng thời:** nhiều tiến trình có thể thay đổi những dữ kiện ấy thế nào?
- **Tính toàn vẹn dữ liệu:** ràng buộc nào phải luôn đúng sau mọi giao dịch?

Không nên coi việc thêm nhiều `if` là cách thay thế giao dịch, khóa hoặc cập nhật nguyên tử.

## 19. Rẽ nhánh và độ phức tạp chương trình

Số lượng câu lệnh `if` không tự cho biết độ phức tạp thời gian của một thuật toán.

~~~python
def choose_result(values, use_sorted_copy):
    if use_sorted_copy:
        return sorted(values)
    return list(values)
~~~

Với \(n\) phần tử:

- Nhánh `sorted(values)` có thể cần \(O(n\log n)\) trong trường hợp xấu nhất theo mô hình sắp xếp so sánh thông dụng.
- Nhánh `list(values)` cần \(O(n)\) để tạo bản sao một danh sách cỡ \(n\).
- Đánh giá điều kiện `use_sorted_copy` chỉ là phần nhỏ; **chi phí nằm ở công việc trong nhánh**.

Vì vậy, phân tích thời gian phải xét:

\[
T_{\text{worst}}(n)
\le T_{\text{condition}}(n)
+\max(T_{\text{branch1}}(n),T_{\text{branch2}}(n))
\]

trong mô hình có đúng một trong hai nhánh được thực thi và các cận phù hợp.

### 19.1. Điều kiện cũng có thể đắt

~~~python
if course_id in all_course_ids:
    ...
~~~

Chi phí của phép `in` phụ thuộc cấu trúc dữ liệu:

- Với `list` dài \(n\), tìm kiếm trường hợp xấu nhất thường \(O(n)\) nếu so khóa có chi phí hằng.
- Với `set`/`dict`, tra cứu thường có chi phí kỳ vọng \(O(1)\) theo giả thiết hàm băm phù hợp.
- Với truy vấn database hoặc dịch vụ mạng, chi phí còn có I/O, độ trễ và điều kiện môi trường.

Một nhánh điều kiện “ngắn một dòng” vẫn có thể làm nhiều công việc.

### 19.2. Sắp điều kiện theo chi phí hay độ ưu tiên?

Short-circuit có thể giúp đặt kiểm tra **rẻ và thường từ chối** ở trước để giảm công việc kỳ vọng. Nhưng điều này chỉ an toàn nếu:

1. Các điều kiện có cùng ý nghĩa khi đổi thứ tự.
2. Không có tác dụng phụ hoặc yêu cầu bắt buộc về thứ tự.
3. Việc không thực hiện những kiểm tra phía sau không vi phạm bảo mật, ghi nhận, tuân thủ hoặc nhất quán.
4. Người đọc vẫn thấy rõ quy tắc nghiệp vụ.

Ưu tiên **độ đúng và dễ kiểm chứng trước**; chỉ tối ưu thứ tự nếu đã hiểu và đo được chi phí.

### 19.3. Độ phức tạp luồng điều khiển khác Big-O

**Cyclomatic complexity** là một chỉ số liên quan đến số đường đi độc lập trong đồ thị luồng điều khiển. Nhiều điểm quyết định và nhiều toán tử Boolean có thể làm việc kiểm thử, review và chứng minh khó hơn.

Nhưng cyclomatic complexity **không phải** độ phức tạp thời gian \(O(f(n))\). Một hàm có một nhánh nhưng chứa vòng lặp bậc hai vẫn có thể chạy chậm; một hàm có nhiều nhánh đơn giản vẫn có thể chạy trong thời gian hằng số đối với kích thước đầu vào.

Các thước đo về **độ khó hiểu mã** và **chi phí thực thi** trả lời những câu hỏi khác nhau.

## 20. Kiểm thử nhánh và điều kiện kết hợp

Kiểm thử một đường chạy thành công chưa đủ để biết các điều kiện từ chối có hoạt động đúng hay không.

### 20.1. Boundary value analysis: kiểm thử đầu mút

Với phân loại điểm ở phần 7, các giá trị quan trọng:

~~~text
  -1  -> không hợp lệ
   0  -> Chưa đạt
  49  -> Chưa đạt
  50  -> Đạt
  79  -> Đạt
  80  -> Giỏi
 100  -> Giỏi
 101  -> không hợp lệ
~~~

Thử **ngay dưới, đúng bằng và ngay trên** mỗi ngưỡng rất hiệu quả để phát hiện nhầm `>` với `>=` hoặc `<` với `<=`.

### 20.2. Kiểm thử bảng quyết định

Với `decide_enrollment`, cần ít nhất một tình huống cho mỗi nhánh:

| Ca | Auth | Locked | Open | Prereq | Seats | Kỳ vọng |
| --- | --- | --- | --- | --- | --- | --- |
| A | False | False | True | True | True | `UNAUTHENTICATED` |
| B | True | True | True | True | True | `ACCOUNT_LOCKED` |
| C | True | False | False | True | True | `COURSE_CLOSED` |
| D | True | False | True | False | True | `PREREQUISITES_MISSING` |
| E | True | False | True | True | False | `COURSE_FULL` |
| F | True | False | True | True | True | `ALLOWED` |

Cần thêm các trường hợp **nhiều điều kiện thất bại đồng thời** để kiểm tra thứ tự ưu tiên, ví dụ tài khoản bị khóa **và** khóa học đóng.

### 20.3. Kiểm thử tự động một hàm quyết định

~~~python
from dataclasses import replace

base = EnrollmentFacts(
    authenticated=True,
    account_locked=False,
    course_open=True,
    prerequisites_met=True,
    seats_available=True,
)

assert decide_enrollment(base) is EnrollmentDecision.ALLOWED
assert decide_enrollment(
    replace(base, authenticated=False)
) is EnrollmentDecision.UNAUTHENTICATED
assert decide_enrollment(
    replace(base, account_locked=True)
) is EnrollmentDecision.ACCOUNT_LOCKED
assert decide_enrollment(
    replace(base, course_open=False)
) is EnrollmentDecision.COURSE_CLOSED
assert decide_enrollment(
    replace(base, prerequisites_met=False)
) is EnrollmentDecision.PREREQUISITES_MISSING
assert decide_enrollment(
    replace(base, seats_available=False)
) is EnrollmentDecision.COURSE_FULL
~~~

Đoạn kiểm thử này dựa trên `EnrollmentFacts`, `EnrollmentDecision` và `decide_enrollment` đã định nghĩa ở phần 10. Mỗi ca thay đổi **một điều kiện** để biết điều kiện đó có ảnh hưởng trực tiếp đến kết quả hay không.

### 20.4. Branch coverage không đồng nghĩa đã thử đủ điều kiện

Với:

~~~python
if is_authenticated and is_admin:
    allow()
else:
    deny()
~~~

Hai ca:

~~~text
auth=True, admin=True  -> allow
auth=False, admin=True -> deny
~~~

đã đi qua cả nhánh True và False. Nhưng chưa kiểm tra `auth=True, admin=False`, nên có thể chưa phát hiện lỗi ở cách xử lý riêng điều kiện `is_admin`.

**Branch coverage** cho biết đã thực thi các nhánh hay chưa, chứ không chứng minh mọi **điều kiện con** được xử lý đúng.

### 20.5. MC/DC ở mức khái niệm

**Modified Condition/Decision Coverage (MC/DC)** là cách kiểm tra sao cho mỗi điều kiện nguyên tử có thể được chứng minh ảnh hưởng **độc lập** đến quyết định tổng thể trong những cặp ca phù hợp.

Với \(D=A\land B\), có thể dùng:

| A | B | D | Vai trò |
| --- | --- | --- | --- |
| True | True | True | Mốc chấp nhận |
| False | True | False | Đổi riêng A làm đổi D |
| True | False | False | Đổi riêng B làm đổi D |

Ba ca thể hiện ý tưởng ảnh hưởng độc lập cho hai điều kiện này. Với những biểu thức nhiều toán tử, điều kiện lặp lại hoặc ngắn mạch, việc thiết kế ca MC/DC đầy đủ phức tạp hơn; cần tuân theo định nghĩa/tiêu chuẩn kiểm thử đang áp dụng.

### 20.6. Kiểm thử thuộc tính

Một số quy tắc nên luôn đúng:

- Nếu `authenticated=False`, kết quả **không bao giờ** là `ALLOWED`.
- Nếu `account_locked=True` và người dùng đã xác thực, kết quả **không bao giờ** là `ALLOWED`.
- Nếu không còn chỗ, dù các điều kiện khác đúng, kết quả không được là `ALLOWED`.
- Tăng điểm từ 79 lên 80 không được hạ phân loại từ “Giỏi” xuống “Đạt”.

Có thể sinh nhiều tổ hợp dữ liệu và kiểm tra những thuộc tính này tự động. Tuy nhiên, **kiểm thử không thay thế chứng minh logic tổng quát**, và việc lập trình viên cùng mắc một sai lầm trong cả hàm lẫn kiểm thử vẫn có thể khiến bộ kiểm thử xanh nhưng sản phẩm sai.

## 21. Các dấu hiệu mã rẽ nhánh khó bảo trì

| Dấu hiệu | Vì sao gây khó | Hướng cải thiện |
| --- | --- | --- |
| Nhiều mức `if` lồng sâu | Phải ghi nhớ hàng loạt tiền điều kiện khi đọc nhánh sâu | Guard clause, tách nhóm kiểm tra. |
| Điều kiện dài trộn `and`/`or` không có ngoặc | Khó xác định thứ tự ưu tiên và ý nghĩa nghiệp vụ | Đặt ngoặc, đặt tên các predicate. |
| Tên `flag`, `ok`, `x1` | Không truyền đạt điều kiện thực sự | Đặt tên theo câu hỏi nghiệp vụ. |
| Nhiều điều kiện vừa kiểm tra vừa ghi dữ liệu | Thứ tự đánh giá thành tác động nghiệp vụ | Tách bước quyết định và thao tác có tác dụng phụ. |
| `elif` sau một điều kiện đã bao phủ hết | Nhánh sau không bao giờ chạy | Sắp từ đặc biệt tới tổng quát; kiểm tra tính đạt tới. |
| `else` bắt tất cả rồi im lặng | Dữ liệu/trạng thái không hợp lệ bị coi như hợp lệ | Từ chối hoặc báo lỗi tường minh. |
| Dùng `if not value` cho dữ liệu có 0/False/rỗng hợp lệ | Gộp các trạng thái cần phân biệt | Kiểm tra `is None`, kiểu hoặc sentinel. |
| Chỉ thử đường thành công | Không xác nhận các nhánh từ chối và ưu tiên | Bảng quyết định, thử biên và thử tổ hợp. |
| Phép kiểm tra quyền thiếu một điều kiện bắt buộc | Có thể cho phép trái phép | Fail closed, so đúng nhóm điều kiện và kiểm thử độc lập. |
| Dùng nhiều cờ mô tả một trạng thái duy nhất | Xuất hiện tổ hợp cờ mâu thuẫn | Enum hoặc state machine nếu phù hợp. |
| Đổi thứ tự kiểm tra để “tối ưu” mà không kiểm tra ngữ nghĩa | Short-circuit có thể bỏ qua tác dụng phụ hoặc kiểm tra quan trọng | Tách pure predicate, xác nhận thứ tự. |
| Kiểm tra rồi cập nhật dữ liệu đồng thời bằng hai bước tách rời | Race condition/TOCTOU | Giao dịch hoặc cập nhật có điều kiện nguyên tử. |

### 21.1. Một quy trình refactor an toàn

Khi gặp một hàm có logic khó theo dõi:

1. **Viết ra đặc tả hiện có**, kể cả thứ tự ưu tiên và các ngoại lệ.
2. **Xây bộ kiểm thử hành vi** đang được kỳ vọng, nhất là các nhánh lỗi.
3. **Lập bảng quyết định** để phát hiện khoảng thiếu hoặc nhánh chồng.
4. **Tách điều kiện thuần và đặt tên**; giữ nguyên thứ tự đánh giá cần thiết.
5. **Giảm lồng nhau** bằng guard clause khi thích hợp.
6. **Đối chiếu kết quả cũ–mới** trên các tổ hợp quan trọng.
7. **Rà soát tác dụng phụ, lỗi và tài nguyên** trước khi coi hai phiên bản tương đương.

Đừng chỉ thay:

~~~python
if A:
    if B:
        action()
~~~

bằng:

~~~python
if A and B:
    action()
~~~

mà không xét **A/B có tác dụng phụ hay ném lỗi không**. Với các predicate Boolean thuần, hai cách có ý nghĩa tương đương; với hành vi quan sát được khác, phép biến đổi cần kiểm tra thêm.

## 22. Bài tập thực hành có lời giải gợi ý

### Bài 1 — Phân biệt nhiều `if` và `elif`

**Đề:** Người dùng có thể đồng thời nhận huy hiệu “hoàn thành 10 bài” và “đạt bài thi cuối”. Nên dùng hai `if` độc lập hay `if/elif`?

**Gợi ý giải:** hai `if` độc lập, vì **cả hai điều kiện có thể đúng và cả hai hành động đều cần thực hiện**. `elif` làm bỏ qua kiểm tra thứ hai khi điều kiện đầu đúng.

### Bài 2 — Thứ tự ưu tiên

**Đề:** Hàm sau có lỗi gì?

~~~python
def rating(score):
    if score >= 50:
        return "Đạt"
    elif score >= 80:
        return "Giỏi"
    return "Chưa đạt"
~~~

**Gợi ý giải:** nhánh `score >= 80` bị che bởi `score >= 50`. Cần kiểm tra mốc **cao nhất trước**, rồi mốc thấp hơn. Nếu điểm chỉ hợp lệ trong \([0,100]\), nên xử lý dữ liệu ngoài miền trước.

### Bài 3 — Ngoặc thay đổi ý nghĩa

**Đề:** So sánh:

\[
A\lor(B\land C)
\quad\text{và}\quad
(A\lor B)\land C.
\]

Tìm một bộ giá trị khiến kết quả khác.

**Gợi ý giải:** chọn \(A=True\), \(B=False\), \(C=False\). Biểu thức thứ nhất đúng do A đúng; biểu thức thứ hai sai vì C sai.

### Bài 4 — Phủ định một khoảng

**Đề:** Viết điều kiện một số nguyên `age` **không thuộc** đoạn \([18,65]\).

**Gợi ý giải:** `age < 18 or age > 65`, tương đương `not (18 <= age <= 65)` với kiểu số được giả định. Dùng `and` giữa hai vế sẽ sai.

### Bài 5 — Short-circuit tránh lỗi

**Đề:** Vì sao `if record is not None and record["active"]:` có thể an toàn hơn đặt phép truy cập từ điển ở vế trái?

**Gợi ý giải:** khi `record is None`, vế sau không được đánh giá. Tuy nhiên, nếu `record` là từ điển nhưng thiếu khóa `"active"`, vẫn có thể xảy ra `KeyError`. Cần thêm quy tắc xử lý khóa thiếu, ví dụ kiểm tra kiểu hoặc dùng `get` nếu đúng yêu cầu.

### Bài 6 — Default sai với 0

**Đề:** Tham số `limit=0` có nghĩa là “không trả dòng nào”. Vì sao `limit = user_limit or 50` là sai?

**Gợi ý giải:** số 0 có truthiness sai nên bị thay bằng 50. Nếu chỉ muốn mặc định khi không cung cấp giá trị, hãy dùng `50 if user_limit is None else user_limit` hoặc sentinel khi cần phân biệt nhiều trạng thái thiếu/rỗng.

### Bài 7 — Tách guard clause

**Đề:** Refactor:

~~~python
def access(user, resource):
    if user:
        if user.authenticated:
            if resource:
                if resource.published:
                    return True
    return False
~~~

**Gợi ý giải:** kiểm tra lần lượt `user is None`, `not user.authenticated`, `resource is None`, `not resource.published` rồi trả False, cuối cùng trả True. Nếu đây là tài nguyên riêng tư, ví dụ còn **thiếu quy tắc ủy quyền**; refactor chỉ làm mã rõ hơn, không tự bổ sung bảo mật.

### Bài 8 — Bảng quyết định

**Đề:** Đăng ký được phép khi đã xác thực, tài khoản không bị khóa và còn chỗ. Hãy liệt kê bốn trường hợp tối thiểu để kiểm tra từng điều kiện ảnh hưởng độc lập đến việc cho phép.

**Gợi ý giải:** (True, False, True) → cho phép; (False, False, True) → từ chối; (True, True, True) → từ chối; (True, False, False) → từ chối. Thử thêm các tổ hợp nhiều điều kiện thất bại nếu cần xác minh **lý do từ chối ưu tiên**.

### Bài 9 — Kiểm tra biên

**Đề:** Điểm từ 0 đến 100; từ 80 là Giỏi, từ 50 là Đạt. Nêu các giá trị biên nên thử.

**Gợi ý giải:** `-1, 0, 49, 50, 79, 80, 100, 101`. Nếu cho phép điểm thực, thêm giá trị sát ngưỡng như `49.9`, `79.9` và kiểm tra cách làm tròn đã được đặc tả.

### Bài 10 — Dữ liệu ba trạng thái

**Đề:** `progress=None` nghĩa là chưa có dữ liệu; `progress=0` nghĩa là chưa hoàn thành bài nào; giá trị dương là số bài đã hoàn thành. Viết nhánh phân biệt.

**Gợi ý giải:** kiểm tra `progress is None` trước, sau đó `progress == 0`, sau đó `progress > 0`. Dữ liệu âm hoặc không phải số cần bị từ chối nếu ngoài miền. Tránh dùng `if not progress` gộp None và 0.

### Bài 11 — Bảo mật và dấu ngoặc

**Đề:** Quy tắc: “đã xác thực **và** cùng tenant **và** (chủ tài nguyên **hoặc** quản trị hợp lệ)”. Biểu thức `authenticated and same_tenant and is_owner or is_admin` có đúng không?

**Gợi ý giải:** không. Biểu thức đó cho phép `is_admin=True` bỏ qua kiểm tra xác thực/tenant. Cần `authenticated and same_tenant and (is_owner or is_admin)`. Các giá trị xác thực và vai trò phải từ nguồn đáng tin của server.

### Bài 12 — Nhánh kết thúc trong Enum

**Đề:** Trạng thái bài học gồm `DRAFT`, `PUBLISHED`, `ARCHIVED`. Vì sao nên có nhánh lỗi khi nhận trạng thái ngoài tập?

**Gợi ý giải:** nếu im lặng rơi về một nhãn mặc định, trạng thái mới hoặc dữ liệu lỗi có thể bị hiển thị như trạng thái hợp lệ. Nhánh lỗi tường minh buộc phía gọi xử lý và giúp phát hiện thiếu trường hợp trong thiết kế.

### Bài 13 — Không nhầm tính đúng đơn luồng với tính đúng đồng thời

**Đề:** Hai người cùng thấy khóa học còn một chỗ. Cả hai thực thi `if seats > 0: enroll()`. Vì sao đoạn này có thể sai?

**Gợi ý giải:** giữa bước kiểm tra và bước ghi, dữ liệu có thể thay đổi. Cần áp dụng các ràng buộc và cập nhật có điều kiện **trong giao dịch hoặc cơ chế nguyên tử phù hợp**, đồng thời xử lý đăng ký trùng, rollback và lỗi giao dịch.

### Bài 14 — Phép biến đổi logic và tác dụng phụ

**Đề:** Vì sao biến đổi `A and (B or C)` thành `(A and B) or (A and C)` có thể thay đổi hành vi chương trình khi A là hàm có tác dụng phụ?

**Gợi ý giải:** cách thứ hai có thể đánh giá A **hơn một lần**, còn cách đầu thường chỉ đánh giá A một lần. Hai biểu thức tương đương về Boolean thuần nhưng không nhất thiết tương đương khi điều kiện đọc/sửa trạng thái, ghi log hoặc ném lỗi.

### Bài 15 — Độ phức tạp của điều kiện

**Đề:** `if target in values:` có luôn \(O(1)\) vì chỉ là một dòng không?

**Gợi ý giải:** không. Với `values` là `list` dài \(n\), phép tìm kiếm phần tử có trường hợp xấu nhất \(O(n)\) trong mô hình so sánh hằng. Với `set`, chi phí kỳ vọng thường \(O(1)\) trong các giả thiết phù hợp. Phải phân tích **thao tác được thực thi**, không phải đếm dòng mã.

### Bài 16 — Rẽ nhánh so với máy trạng thái

**Đề:** Vì sao mô tả một bài học bằng ba cờ `is_draft`, `is_published`, `is_archived` có thể khó hơn dùng một `state`?

**Gợi ý giải:** ba cờ sinh tối đa 8 tổ hợp, trong khi miền chỉ có ba trạng thái loại trừ nhau. Một `Enum` và bảng chuyển trạng thái giúp loại các tổ hợp mâu thuẫn và xác định hành động nào được phép trong từng trạng thái.

## 23. Khung kiểm tra nhanh trước khi gửi mã

~~~text
[ ] Tôi đã chuyển yêu cầu thành điều kiện có thể kiểm chứng.
[ ] Tôi biết các điều kiện là độc lập hay loại trừ nhau.
[ ] Tôi đã dùng if/elif/else đúng với thứ tự ưu tiên.
[ ] Tôi không để nhánh sau bị điều kiện trước che hoàn toàn.
[ ] Tôi đặt ngoặc khi kết hợp AND và OR để làm rõ nghĩa.
[ ] Tôi hiểu short-circuit và các tác dụng phụ có thể bị bỏ qua.
[ ] Tôi không nhầm giá trị thiếu với 0, False hoặc chuỗi rỗng.
[ ] Tôi đã kiểm tra đầu vào không hợp lệ và các giá trị đặc biệt.
[ ] Tôi dùng tên predicate mang nghĩa nghiệp vụ.
[ ] Tôi đã giảm lồng sâu bằng guard clause khi có ích.
[ ] Tôi có bảng quyết định cho quy tắc nhiều điều kiện.
[ ] Mọi trạng thái hợp lệ đều có nhánh xử lý, trạng thái lỗi rõ ràng.
[ ] Tôi đã thử biên và các tổ hợp điều kiện quan trọng.
[ ] Tôi không coi branch coverage là đủ bảo đảm logic.
[ ] Các điều kiện xác thực/ủy quyền bắt buộc không thể bị bỏ qua.
[ ] Tôi không dùng if đơn thuần thay giao dịch khi dữ liệu đổi đồng thời.
[ ] Tôi có kiểm thử bảo vệ hành vi trước và sau refactor.
[ ] Tôi đã xét chi phí thực sự của điều kiện và thao tác trong nhánh.
~~~

**Kết luận:** Rẽ nhánh là công cụ biến **logic mệnh đề** thành **luồng điều khiển có thể thực thi**. `and`, `or`, `not` giúp kết hợp các quy tắc, nhưng ý nghĩa thật phụ thuộc vào **đặc tả, thứ tự đánh giá, kiểu dữ liệu và tác dụng phụ**. Viết điều kiện đúng cú pháp chỉ là bước đầu; bước quan trọng là chứng minh **không bỏ sót, không cho phép nhầm, không từ chối nhầm**, và mọi trường hợp biên đều được xử lý theo chính sách.

Để tránh logic khó theo dõi, hãy **đặt tên điều kiện, tách kiểm tra thuần, dùng guard clause có chủ đích, xây bảng quyết định và kiểm thử từng nhánh quan trọng**. Khi chương trình hoạt động trong hệ điều hành, mạng và cơ sở dữ liệu, còn phải tính tới **dữ liệu thiếu, trạng thái đồng thời, giao dịch và quyền truy cập**. Một hệ thống đáng tin cậy cần cả **điều kiện dễ đọc** lẫn **ràng buộc đúng ở nơi dữ liệu thực sự được cập nhật**.
