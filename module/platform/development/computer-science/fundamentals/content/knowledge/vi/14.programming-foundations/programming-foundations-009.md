# Lỗi có thể dự kiến, ngoại lệ và lựa chọn cách biểu diễn thất bại

Một người học đăng ký khóa học nhưng lớp đã hết chỗ. Đó có phải lỗi chương trình? Một dịch vụ gửi yêu cầu qua mạng rồi hết thời gian chờ. Có nên thử lại? Một hàm chia hai số nhận mẫu số bằng 0. Nên trả `None`, trả một đối tượng `Result` hay ném ngoại lệ? Nếu ứng dụng bắt mọi ngoại lệ rồi chỉ in “Có lỗi xảy ra”, liệu vấn đề đã được xử lý?

**Không phải mọi thất bại đều có cùng ý nghĩa.** Hết chỗ là một kết quả nghiệp vụ hoàn toàn có thể xảy ra. Mất kết nối có thể là sự cố tạm thời. Truy cập chỉ số ngoài mảng có thể là lỗi lập trình. Mỗi tình huống yêu cầu một **hợp đồng xử lý** khác nhau: cách biểu diễn, mức nào chịu trách nhiệm khôi phục, thông tin nào cần giữ lại, và khi nào nên dừng.

Trong chương **Nền tảng lập trình** của mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, bài học này kết nối luồng điều khiển, kiểu dữ liệu, tính đúng chương trình và độ phức tạp với các tình huống từ **hệ điều hành, mạng, API và cơ sở dữ liệu**. Python 3 được dùng làm ngôn ngữ minh họa, nhưng nguyên tắc thiết kế áp dụng rộng hơn.

Sau bài học, bạn có thể:

1. Phân loại **thất bại dự kiến**, vi phạm tiền điều kiện, lỗi lập trình và sự cố môi trường.
2. Chọn giữa **giá trị trả về**, `None`, sentinel, mã trạng thái, `Result` và **ngoại lệ**.
3. Dùng `try/except/else/finally` đúng phạm vi, giữ nguyên nhân và tránh nuốt lỗi.
4. Thiết kế lỗi có cấu trúc, dễ kiểm thử và an toàn khi xuất qua API.
5. Xác định khi nào **retry**, **rollback**, **báo người dùng**, **ghi log** hoặc **chuyển lỗi lên tầng cao hơn**.
6. Viết và kiểm thử đường thất bại như một phần của **đặc tả**, không phải phần bổ sung vào phút cuối.

## 1. Thất bại là một phần của đặc tả chương trình

Một hàm thường được giới thiệu theo đầu vào và giá trị trả về:

~~~python
def average(values: list[float]) -> float:
    return sum(values) / len(values)
~~~

Hàm hoạt động với danh sách không rỗng gồm các số thích hợp. Nhưng với `[]`, mẫu số bằng 0 và Python ném `ZeroDivisionError`. Câu hỏi quan trọng là: **hàm đã có hợp đồng đầy đủ chưa?**

Một hợp đồng thực tế nên nêu:

- **Tiền điều kiện:** đầu vào nào được chấp nhận?
- **Kết quả thành công:** trả kiểu gì, thỏa tính chất nào?
- **Kết quả thất bại dự kiến:** ví dụ dữ liệu rỗng, không tìm thấy, hết quyền, hết chỗ.
- **Lỗi bất thường:** trường hợp nào được phép lan truyền như ngoại lệ?
- **Tác dụng phụ:** dữ liệu đã bị ghi, giao dịch đã commit hay tài nguyên đã được mở?
- **Hành vi khi hủy/hết hạn:** có dừng, rollback, giải phóng tài nguyên và trả đúng trạng thái không?

Ví dụ có thể quy định rõ:

> `average(values)` chỉ chấp nhận danh sách không rỗng chứa số hữu hạn; trả trung bình số học. Nếu danh sách rỗng, báo lỗi đầu vào thay vì tự chọn giá trị trung bình bằng 0.

Hoặc một API khác có thể định nghĩa: “Không có dữ liệu thì trả một kết quả `NO_DATA`.” Hai cách đều có thể đúng **nếu nhất quán với nhu cầu người gọi**.

### 1.1. “Có lỗi” và “không có kết quả” không đồng nghĩa

Hãy xem hàm tra cứu bài học:

~~~text
find_lesson("L-101")
    -> tìm thấy một bài học
    -> không tồn tại bài học đó
    -> không truy cập được cơ sở dữ liệu
    -> dữ liệu nội bộ có cấu trúc không hợp lệ
~~~

Các kết quả này không nên được gộp thành một giá trị rỗng duy nhất nếu người gọi cần phản ứng khác nhau. **Không tìm thấy** có thể là kết quả bình thường; **không truy cập được cơ sở dữ liệu** nghĩa là chưa biết bài học có tồn tại hay không.

Nếu gộp cả hai thành `None`, ứng dụng có thể báo sai “Bài học không tồn tại” trong khi nguyên nhân là cơ sở dữ liệu đang ngừng hoạt động.

## 2. Phân loại lỗi theo nguyên nhân và khả năng xử lý

Một cách phân loại hữu ích:

| Nhóm | Ví dụ | Ý nghĩa | Hướng xử lý thường gặp |
| --- | --- | --- | --- |
| **Kết quả nghiệp vụ không thành công** | Lớp hết chỗ, học viên chưa đủ điều kiện | Điều kiện hợp lệ nhưng mục tiêu không đạt | Trả lý do có cấu trúc, cho người dùng lựa chọn. |
| **Đầu vào không hợp lệ** | Mã sai định dạng, điểm ngoài \([0,100]\) | Vi phạm hợp đồng ở ranh giới đầu vào | Từ chối và trả thông tin sửa đầu vào. |
| **Không tìm thấy** | ID bài học chưa tồn tại | Có thể là kết quả tra cứu thông thường | `None`, `Option` hoặc lỗi `NOT_FOUND` tùy API. |
| **Xung đột trạng thái** | Sửa bản ghi dựa trên version cũ | Dữ liệu đã thay đổi giữa hai thao tác | Trả `CONFLICT`, tải lại dữ liệu, có thể thử quy trình lại. |
| **Sự cố tạm thời của hạ tầng** | Timeout, mất kết nối, service bận | Không nhất thiết do người dùng | Retry có giới hạn nếu an toàn; hoặc báo tạm thời chưa thực hiện được. |
| **Hết tài nguyên** | Bộ nhớ/đĩa đầy, quá giới hạn file | Không thể tiếp tục với tài nguyên hiện tại | Dọn dẹp hoặc dừng an toàn, cảnh báo vận hành. |
| **Lỗi lập trình / vi phạm bất biến** | Sai chỉ số, trạng thái “không thể xảy ra”, lỗi kiểu | Giả định nội bộ bị phá vỡ | Giữ dấu vết, sửa mã; tránh che giấu. |

Không tồn tại ranh giới tuyệt đối “lỗi dự kiến luôn trả giá trị, lỗi bất ngờ luôn ném ngoại lệ”. Một quy trình nghiệp vụ có thể dùng ngoại lệ riêng để biểu diễn kết quả dự kiến, và một thư viện có thể trả `Result` cho lỗi I/O. Quan trọng hơn là **hợp đồng phải rõ, người gọi có khả năng xử lý và không làm mất thông tin**.

### 2.1. Đánh giá dự kiến theo vị trí trong hệ thống

Với tầng giao diện người dùng, `InvalidPassword` là tình huống dự kiến cần báo người dùng. Với một hàm nội bộ đã được gọi sau khi xác thực thành công, nhận mật khẩu sai định dạng có thể là **vi phạm hợp đồng nội bộ**.

Với một bộ xử lý tệp, “không có tệp” có thể là kết quả bình thường khi kiểm tra tùy chọn; nhưng lại là lỗi nghiêm trọng khi khởi động một dịch vụ mà tệp cấu hình bắt buộc phải tồn tại.

Do đó, cần hỏi: **người gọi này có dự kiến và biết cách phản ứng với trạng thái đó không?**

### 2.2. Phân biệt nguyên nhân và chính sách

“Mất kết nối mạng” là **nguyên nhân**. “Thử lại sau 2 giây” là **chính sách xử lý**. Không nên nhúng mọi quyết định chính sách vào một ngoại lệ cấp thấp.

Ví dụ, `TimeoutError` không tự cho biết:

- Thao tác có an toàn để thực hiện lại không?
- Yêu cầu đã được server xử lý thành công nhưng phản hồi bị mất chưa?
- Còn thời gian trước deadline không?
- Đây là lần thử thứ mấy?

Chính sách retry cần thêm ngữ cảnh ngoài **tên lỗi**.

## 3. Thiết kế hợp đồng: thành công và thất bại được nhận biết ra sao?

Xét chức năng đăng ký khóa học. Một hợp đồng có thể biểu diễn:

~~~text
ENROLL(course_id, learner_id)

Thành công:
  enrollment_id của lần đăng ký đã được tạo.

Thất bại dự kiến:
  COURSE_FULL
  PREREQUISITES_MISSING
  ALREADY_ENROLLED
  COURSE_CLOSED

Thất bại hạ tầng:
  DATABASE_UNAVAILABLE
  DEADLINE_EXCEEDED

Vi phạm hợp đồng:
  course_id/learner_id sai kiểu hoặc dữ liệu nội bộ sai bất biến.
~~~

Thiết kế này giúp người gọi biết:

- Khi nào được hiển thị **“Khóa học đã đầy”**.
- Khi nào nên **cho thử lại**.
- Khi nào phải **báo lỗi hệ thống** thay vì giải thích sai thành lỗi người dùng.

### 3.1. Đảm bảo về tác dụng phụ

Nếu hàm trả lỗi, cần biết dữ liệu đã bị thay đổi hay chưa:

- **Không có thay đổi:** có thể thử hướng khác mà không cần hoàn tác.
- **Có thay đổi một phần:** cần hoàn tác, đối soát hoặc tiếp tục bù trừ.
- **Không rõ trạng thái:** ví dụ timeout sau khi gửi yêu cầu ghi, có thể thao tác ở server đã thành công.

Một thiết kế tốt không mặc định **“nhận lỗi” = “không có gì đã xảy ra”**. Điều này đặc biệt quan trọng với giao dịch CSDL, thanh toán, cấp quyền và thông điệp phân tán.

### 3.2. Bảo đảm dừng và hậu điều kiện

Trong chứng minh tính đúng chương trình, một hàm có thể:

- Trả kết quả thành công.
- Trả kết quả thất bại được đặc tả.
- Ném ngoại lệ theo hợp đồng.
- Không dừng nếu mắc trong vòng lặp chờ không giới hạn.

**Chỉ xử lý được ngoại lệ sau khi nó xảy ra** không bảo đảm mọi lời gọi mạng hay vòng lặp sẽ kết thúc. Cần chính sách timeout, hủy hoặc giả thiết tiến triển rõ ràng khi chứng minh tính đúng toàn phần.

## 4. Cách 1 — Trả một giá trị đặc biệt: `None` hoặc sentinel

Đối với việc **không có kết quả** là điều bình thường, trả `None` rất dễ hiểu:

~~~python
def find_first_even(values: list[int]) -> int | None:
    for value in values:
        if value % 2 == 0:
            return value
    return None


assert find_first_even([1, 7, 4, 9]) == 4
assert find_first_even([1, 3, 7]) is None
~~~

Người gọi có thể xử lý trực tiếp:

~~~python
result = find_first_even([1, 3, 7])
if result is None:
    print("Không có số chẵn")
else:
    print("Số chẵn:", result)
~~~

Điều kiện quan trọng là **`None` không phải một giá trị thành công hợp lệ** của hàm. Nếu giá trị tìm được có thể chính là `None`, trả `None` để báo “không tìm thấy” sẽ tạo nhập nhằng.

### 4.1. Khi `None` không đủ thông tin

Giả sử:

~~~python
def fetch_course(course_id):
    ...
    return None
~~~

Người gọi không thể biết `None` nghĩa là:

1. Bài học không tồn tại.
2. Người dùng không có quyền xem.
3. Dịch vụ bị timeout.
4. Dữ liệu bị lỗi.

Nếu các trường hợp đòi cách xử lý khác nhau, phải dùng **mã lỗi / kiểu kết quả phong phú hơn** hoặc để ngoại lệ hạ tầng lan truyền.

### 4.2. Sentinel riêng khi `None` là dữ liệu hợp lệ

~~~python
MISSING = object()

def read_optional_field(payload: dict, key: str):
    return payload.get(key, MISSING)


payload = {"nickname": None}

assert read_optional_field(payload, "nickname") is None
assert read_optional_field(payload, "timezone") is MISSING
~~~

Ở đây:

- `None` có nghĩa khóa **đã được truyền với giá trị null**.
- `MISSING` có nghĩa khóa **không được truyền**.

Đây là một ví dụ về việc **biểu diễn đủ số trạng thái dữ liệu**, tránh gộp “thiếu” với “rỗng”.

**Hạn chế:** sentinel `object()` chỉ có ý nghĩa danh tính trong tiến trình hiện tại; khi serialize qua JSON, cần biểu diễn trạng thái bằng một schema rõ ràng.

### 4.3. Không dùng giá trị hợp lệ làm mã lỗi

Hàm tìm vị trí có thể trả `-1` để báo không tìm thấy vì chỉ số hợp lệ là \(0,\ldots,n-1\). Nhưng nếu một API khác chấp nhận chỉ số âm như dữ liệu, dùng `-1` sẽ gây nhập nhằng.

Tương tự, đừng trả `0` để báo “tính tổng thất bại” nếu tổng thành công có thể bằng 0.

## 5. Cách 2 — Cờ thành công, mã trạng thái và kết quả có tên

Thay vì sentinel, một API có thể trả **cặp trạng thái–dữ liệu**:

~~~python
def safe_divide(a: float, b: float) -> tuple[bool, float | None]:
    if b == 0:
        return False, None
    return True, a / b


ok, value = safe_divide(12, 3)
assert ok is True and value == 4

ok, value = safe_divide(12, 0)
assert ok is False and value is None
~~~

Ưu điểm là bên gọi nhìn thấy một chỉ báo **thành công hay thất bại**. Tuy nhiên, nếu có nhiều lỗi, `False` không cho biết **lý do**.

Ta có thể mở rộng:

~~~text
(success, value, error_code)
~~~

Nhưng cách này tạo ra các tổ hợp không hợp lệ như `success=True` mà `error_code="FAILED"`, hoặc `success=False` nhưng `value` lại chứa một kết quả đáng tin. Phần lớn ngôn ngữ không tự ngăn người lập trình tạo ra các tổ hợp mâu thuẫn nếu dùng một tuple tùy ý.

### 5.1. Enum cho các trạng thái hữu hạn

~~~python
from enum import Enum


class EnrollmentProblem(Enum):
    COURSE_FULL = "course_full"
    COURSE_CLOSED = "course_closed"
    PREREQUISITES_MISSING = "prerequisites_missing"


def check_enrollment(
    course_open: bool,
    seats: int,
    prerequisites_met: bool,
) -> EnrollmentProblem | None:
    if not course_open:
        return EnrollmentProblem.COURSE_CLOSED
    if not prerequisites_met:
        return EnrollmentProblem.PREREQUISITES_MISSING
    if seats <= 0:
        return EnrollmentProblem.COURSE_FULL
    return None


assert check_enrollment(True, 0, True) is EnrollmentProblem.COURSE_FULL
assert check_enrollment(True, 3, True) is None
~~~

Ở đây hàm **chỉ kiểm tra** điều kiện. `None` được quy định là **không có vấn đề**, còn `EnrollmentProblem` mang một trong ba lý do thất bại. Đặc tả này có thể phù hợp với predicate kiểm tra; với một hàm **thực sự tạo đăng ký**, ta còn cần biểu diễn **ID của kết quả thành công**.

## 6. Cách 3 — Ngoại lệ: chuyển luồng điều khiển ra khỏi đường thành công

**Ngoại lệ (exception)** là cơ chế báo một tình huống khiến đường chạy hiện tại không thể tiếp tục như dự kiến. Khi ngoại lệ được ném ra, runtime tìm một **trình xử lý phù hợp** ở phạm vi gọi hiện tại hoặc các phạm vi bên ngoài.

~~~python
def reciprocal(x: float) -> float:
    if x == 0:
        raise ValueError("Không thể tính nghịch đảo của 0")
    return 1 / x


try:
    value = reciprocal(0)
except ValueError as exc:
    print("Đầu vào không hợp lệ:", exc)
~~~

Trong ví dụ, `reciprocal(0)` không trả giá trị thành công. Nó ném `ValueError`; nhánh `except ValueError` bắt và quyết định hành động tiếp theo.

### 6.1. Ngoại lệ không nhất thiết có nghĩa chương trình đã sụp đổ

Ngoại lệ có thể:

- Được bắt và chuyển thành **một kết quả thất bại**.
- Được bắt rồi **thử lại** hoặc dùng phương án dự phòng.
- Được ghi nhận và **ném lại** cho tầng cao hơn.
- Không được bắt, khiến tác vụ hoặc chương trình kết thúc bất thường, theo cách vận hành của môi trường thực thi.

Vì vậy, một ngoại lệ là **cơ chế truyền tín hiệu và luồng điều khiển**, không tự quyết định chính sách nghiệp vụ.

### 6.2. Khi dùng ngoại lệ thường phù hợp

Ngoại lệ hữu ích khi:

- Hàm không thể cung cấp giá trị theo **hợp đồng bình thường**.
- Có lỗi trong thư viện cấp thấp mà tầng gọi cao hơn mới biết cách xử lý.
- Cần giữ **nguyên nhân, traceback** để chẩn đoán.
- Một đường thất bại hiếm hoặc bất thường sẽ khiến nhiều tầng lời gọi phải dừng công việc hiện tại.

Tuy nhiên, một phép tra cứu “không tìm thấy” xảy ra thường xuyên có thể dễ đọc hơn nếu trả `None` hoặc `Option` thay vì bắt ngoại lệ mỗi lần, tùy giao diện thư viện và phong cách ứng dụng.

## 7. `try`, `except`, `else` và `finally`

Python có bốn thành phần quan trọng:

~~~python
try:
    result = operation()
except ExpectedError as exc:
    handle_expected_failure(exc)
else:
    handle_success(result)
finally:
    release_resource()
~~~

Đây là sơ đồ khái niệm; `ExpectedError` và các hàm xử lý cần được định nghĩa trong chương trình thật.

- `try`: vùng chạy có thể phát sinh ngoại lệ.
- `except`: bắt các loại ngoại lệ được nêu, nếu ngoại lệ phát sinh trong vùng `try`.
- `else`: chỉ chạy khi khối `try` **hoàn tất bình thường, không ném ngoại lệ và không bị rời sớm**.
- `finally`: được thực hiện khi rời cấu trúc `try` theo cơ chế ngôn ngữ, dù thành công, ngoại lệ hay có `return`, trừ những tình huống kết thúc tiến trình cưỡng bức hoặc môi trường không thể thực hiện dọn dẹp.

### 7.1. `else` giúp giới hạn phạm vi bắt lỗi

~~~python
def parse_positive_integer(text: str) -> int:
    try:
        value = int(text)
    except ValueError as exc:
        raise ValueError("Cần một số nguyên hợp lệ") from exc
    else:
        if value <= 0:
            raise ValueError("Cần số nguyên dương")
        return value


assert parse_positive_integer("12") == 12
~~~

Nếu đưa cả xử lý sau parse vào một vùng `try` quá rộng, một `ValueError` phát sinh ở bước xử lý **khác** cũng có thể bị hiểu nhầm là “chuỗi không phải số nguyên”.

Nguyên tắc: **chỉ bắt ngoại lệ quanh thao tác mà ta thực sự muốn xử lý lỗi của nó**.

### 7.2. `finally` để dọn dẹp, không để che mất lỗi gốc

~~~python
resource = acquire_resource()
try:
    use_resource(resource)
finally:
    resource.close()
~~~

Mẫu này mô tả mục tiêu bảo đảm tài nguyên được đóng khi rời khối. Tuy nhiên, nếu `resource.close()` **tự ném ngoại lệ**, ngoại lệ khi dọn dẹp có thể làm việc truy vết lỗi gốc phức tạp hơn.

Tránh viết `return` trong `finally`: nó có thể **che khuất kết quả hoặc ngoại lệ đang được truyền**. Dùng cơ chế quản lý tài nguyên phù hợp và để lỗi dọn dẹp được xử lý có chủ đích.

### 7.3. Context manager thuận tiện hơn cho tài nguyên

~~~python
def first_line(path: str) -> str | None:
    with open(path, encoding="utf-8") as file:
        line = file.readline()
    if line == "":
        return None
    return line.rstrip("\n")
~~~

`with` điều phối việc giải phóng tài nguyên theo **hợp đồng context manager**, ngay cả khi thao tác trong khối phát sinh ngoại lệ. Việc mở tệp vẫn có thể thất bại trước khi có tài nguyên để đóng.

Ở đây, tệp rỗng được biểu diễn bằng `None`. Trường hợp **tệp không tồn tại** vẫn có thể tạo `FileNotFoundError`, giúp người gọi phân biệt “tệp có nhưng không có dòng” với “không mở được tệp”.

## 8. Bắt đúng loại ngoại lệ, đúng tầng

Một lỗi phổ biến là bắt quá rộng:

~~~python
try:
    process_enrollment()
except Exception:
    return None
~~~

Đoạn mã này gộp nhiều nguyên nhân rất khác nhau thành một kết quả `None`:

- Không đủ điều kiện.
- Không kết nối được CSDL.
- Sai kiểu dữ liệu.
- Lỗi lập trình `AttributeError` hoặc `KeyError`.

Nếu người gọi hiểu `None` là “đăng ký không tồn tại”, chương trình đang **che lỗi và báo sai ngữ nghĩa**.

### 8.1. Bắt hẹp và có hành động cụ thể

~~~python
def load_document(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8") as file:
            return file.read()
    except FileNotFoundError:
        return None
~~~

Hợp đồng: “Không có tệp” là tình huống dự kiến và được đổi thành `None`; những lỗi khác như **không có quyền đọc**, lỗi I/O hoặc lỗi giải mã không bị tự động gộp thành “không có tệp”.

Nếu ứng dụng cần trả một trạng thái cho mọi thất bại đọc tệp, hãy xây **kiểu kết quả rõ**, thay vì bắt mọi lỗi và đoán nguyên nhân.

### 8.2. Khi nào `except Exception` chấp nhận được?

Ở **ranh giới cuối cùng** của một tác vụ, ví dụ worker xử lý một thông điệp, có thể bắt `Exception` để:

1. Ghi nhận lỗi với đầy đủ traceback.
2. Hoàn tất rollback và giải phóng tài nguyên cần thiết.
3. Đánh dấu tác vụ thất bại hoặc chuyển sang cơ chế xử lý lỗi của hệ thống.
4. Không để một bản ghi hỏng làm mất kiểm soát toàn bộ worker, nếu đó là chính sách được thiết kế.

Nhưng việc bắt rộng vẫn phải **có hành động đáng tin**, không được chỉ bỏ qua.

Trong Python, `except Exception` không bắt mọi đối tượng dẫn xuất từ `BaseException`; ví dụ các tín hiệu như `KeyboardInterrupt` và `SystemExit` thường không nên bị chặn bởi bộ xử lý lỗi nghiệp vụ thông thường.

### 8.3. Ném lại để giữ nguyên lỗi

~~~python
try:
    perform_operation()
except DatabaseUnavailable:
    log_temporary_failure()
    raise
~~~

Lệnh `raise` không đối số trong một `except` đang xử lý ngoại lệ sẽ **ném lại ngoại lệ hiện tại**, giữ ngữ cảnh lỗi. Không nên viết `raise exc` một cách máy móc nếu mục tiêu chỉ là chuyển tiếp nguyên nhân mà không thay đổi dấu vết.

## 9. Ngoại lệ tự định nghĩa và chuỗi nguyên nhân

Một ứng dụng có thể định nghĩa loại lỗi mang nghĩa nghiệp vụ:

~~~python
class EnrollmentError(Exception):
    """Lỗi thuộc miền đăng ký học."""


class CourseFull(EnrollmentError):
    def __init__(self, course_id: str):
        self.course_id = course_id
        super().__init__(f"Khóa học {course_id} đã hết chỗ")


class PrerequisitesMissing(EnrollmentError):
    def __init__(self, missing_lesson_ids: tuple[str, ...]):
        self.missing_lesson_ids = missing_lesson_ids
        super().__init__("Chưa hoàn thành các bài tiên quyết")
~~~

Lợi ích:

- Tầng gọi có thể bắt **chính xác loại lỗi**.
- Lỗi mang dữ liệu có cấu trúc, không phải chỉ một chuỗi mơ hồ.
- Mọi lỗi thuộc miền có thể được nhận diện bằng lớp cha `EnrollmentError` tại một ranh giới thích hợp.

### 9.1. Không kiểm tra loại lỗi bằng cách tìm chuỗi trong thông báo

Tránh:

~~~python
if "đã hết chỗ" in str(exc):
    ...
~~~

Thông báo có thể thay đổi theo ngôn ngữ, cách diễn đạt hoặc dữ liệu đính kèm. Hãy dùng **loại ngoại lệ** hoặc trường `code` ổn định để điều khiển chương trình; dùng `message` làm nội dung mô tả.

### 9.2. Giữ nguyên nhân bằng `raise ... from ...`

~~~python
class CourseStoreUnavailable(Exception):
    pass


def load_course(store, course_id: str):
    try:
        return store.read(course_id)
    except ConnectionError as exc:
        raise CourseStoreUnavailable(
            "Không thể đọc dữ liệu khóa học"
        ) from exc
~~~

Tầng lưu trữ biết đó là lỗi kết nối; tầng nghiệp vụ công bố rằng **không thể đọc dữ liệu**. `from exc` giữ **quan hệ nguyên nhân** để chẩn đoán.

Không nên biến **mọi** lỗi từ `store.read` thành `CourseStoreUnavailable`. Nếu lỗi do dữ liệu nội bộ không hợp lệ hoặc do lập trình viên gọi sai API, đổi thành “dịch vụ không sẵn sàng” sẽ che mất nguyên nhân cần sửa.

### 9.3. Loại lỗi nên ổn định; thông báo có thể thay đổi

Thiết kế lỗi có thể có:

~~~text
code: "COURSE_FULL"
message: "Khóa học đã hết chỗ"
context: {"course_id": "CS-101"}
retryable: false
~~~

`code` là định danh máy có thể xử lý. `message` dành cho người đọc. `context` chỉ nên chứa **thông tin cần thiết và được phép tiết lộ**. Thuộc tính `retryable` nếu có phải phản ánh **hợp đồng thao tác**, không chỉ tên loại lỗi.

## 10. Cách 4 — Kiểu kết quả `Result`: thành công hoặc thất bại

Một cách biểu diễn rất rõ là **kiểu tổng (sum type)**: kết quả chỉ thuộc **một trong hai nhánh**:

\[
Result(T,E)=Ok(T)\ \vert\ Err(E).
\]

- `Ok(T)` chứa giá trị thành công kiểu \(T\).
- `Err(E)` chứa thông tin thất bại kiểu \(E\).

Các ngôn ngữ như Rust có kiểu `Result` trong thư viện chuẩn. Trong Python, ta có thể minh họa bằng hai dataclass.

### 10.1. Ví dụ triển khai tối giản

~~~python
from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True)
class Ok:
    value: int


class DivideFailure(Enum):
    ZERO_DENOMINATOR = "zero_denominator"


@dataclass(frozen=True)
class Err:
    error: DivideFailure


def divide_integers(a: int, b: int) -> Ok | Err:
    """Chia nguyên chính xác theo phép chia lấy phần nguyên.

    Tiền điều kiện: a và b là số nguyên theo đặc tả.
    """
    if b == 0:
        return Err(DivideFailure.ZERO_DENOMINATOR)
    return Ok(a // b)


result = divide_integers(17, 5)

if isinstance(result, Ok):
    assert result.value == 3
else:
    print("Không thể chia:", result.error.value)

assert divide_integers(17, 0) == Err(
    DivideFailure.ZERO_DENOMINATOR
)
~~~

Đoạn ví dụ sử dụng **phép chia nguyên `//`**, không phải phép chia số thực. Với số nguyên âm, Python làm tròn `//` theo hướng **âm vô cùng**; nếu nghiệp vụ muốn làm tròn về 0, phải định nghĩa và triển khai phép chia khác.

### 10.2. Vì sao `Result` giúp xử lý lỗi tường minh?

Nếu hàm trả `Ok | Err`, bên gọi được nhắc rằng **thành công và thất bại là hai hình dạng dữ liệu khác nhau**. Không cần dùng `None` với nhiều ý nghĩa; không cần nhớ một số mã lỗi bí mật như `-1`.

~~~python
result = divide_integers(20, 0)

match result:
    case Ok(value=value):
        print("Kết quả:", value)
    case Err(error=error):
        print("Lý do thất bại:", error.value)
~~~

Ví dụ `match` yêu cầu Python 3.10 trở lên. `Ok` và `Err` ở đây được định nghĩa rõ bằng dataclass. Trong một chương trình lớn có nhiều loại kết quả, nên dùng **generic type** hoặc thư viện phù hợp để không phải định nghĩa lại cùng một cấu trúc cho từng kiểu giá trị.

### 10.3. `Result` không bảo đảm mọi lỗi đều biến thành giá trị

Trong ví dụ trên, `divide_integers("17", 5)` vi phạm tiền điều kiện và có thể tạo `TypeError`. Bộ nhớ cạn, lỗi runtime hoặc lỗi từ thư viện vẫn có thể gây ngoại lệ.

Một kiểu `Result` hữu ích khi nó **mô tả những thất bại nằm trong hợp đồng được biết trước**. Không có yêu cầu rằng tất cả ngoại lệ của môi trường phải bị bắt rồi nhét vào `Err`.

### 10.4. Điểm mạnh và chi phí

**Ưu điểm:**

- Luồng thất bại được thể hiện trong **kiểu trả về**.
- Dễ kiểm tra tất cả nhánh của một bộ lỗi hữu hạn.
- Dễ truyền `Err` qua nhiều bước xử lý mà không ném ngoại lệ liên tục.
- Dễ viết kiểm thử cho từng mã lỗi.

**Đánh đổi:**

- Mã có thể dài hơn vì phải phân nhánh ở nơi sử dụng.
- Có thể tạo thêm đối tượng để chứa `Ok` hoặc `Err`.
- Nếu người gọi quên kiểm tra, Python không tự bắt buộc xử lý mọi trường hợp như một số ngôn ngữ có hệ thống kiểu chặt hơn.
- Lạm dụng `Result` ở mọi thao tác nhỏ có thể làm mã khó đọc.

Chọn `Result` khi **thất bại là một nhánh dữ liệu quan trọng của giao diện**, không phải vì nó luôn “tốt hơn ngoại lệ”.

## 11. `Option`, `Result` và ngoại lệ: ba ngữ nghĩa khác nhau

| Cách biểu diễn | Hình dạng | Phù hợp khi | Điểm cần chú ý |
| --- | --- | --- | --- |
| **`Option[T]` / `T | None`** | Có giá trị hoặc không có | “Không tìm thấy” là kết quả bình thường, không cần lý do khác | Không gộp lỗi mạng vào “không có”. |
| **`Result[T,E]`** | `Ok(T)` hoặc `Err(E)` | Nhiều thất bại dự kiến cần xử lý rõ ràng | Cần kiểm tra và truyền lỗi có chủ đích. |
| **Ngoại lệ** | Gián đoạn đường trả thành công | Không thể hoàn tất công việc bình thường, tầng cao hơn chịu trách nhiệm | Bắt hẹp, giữ nguyên nhân, tránh nuốt lỗi. |
| **Mã lỗi số/chuỗi** | `"NOT_FOUND"`, `404` | Giao tiếp với giao thức hoặc hệ thống sẵn có hợp đồng mã | Tách mã và thông báo; định nghĩa phiên bản, phạm vi. |
| **Giá trị sentinel** | Một đối tượng đặc biệt | Cần phân biệt “không truyền” với dữ liệu hợp lệ | Không dùng sentinel tiến trình làm ID lâu dài. |

Các cách này **có thể cùng tồn tại** ở những tầng khác nhau:

~~~text
Hàm tra cứu thuần
    -> Optional[Course]

Hàm quyết định đăng ký
    -> Result[Enrollment, EnrollmentError]

Adapter truy vấn cơ sở dữ liệu
    -> có thể ném DatabaseUnavailable

HTTP controller
    -> trả HTTP response có status và error code
~~~

Điều quan trọng là **chuyển đổi ranh giới rõ**, không làm mất thông tin “đã không tìm thấy” hay “đã không truy cập được nguồn dữ liệu”.

## 12. Ví dụ thiết kế hoàn chỉnh: đăng ký khóa học

Giả sử yêu cầu là: người học chỉ được đăng ký khi khóa học mở, đã hoàn thành tiên quyết, còn chỗ, và chưa đăng ký trước đó.

Ta tách hai việc:

1. **Quyết định trên một snapshot dữ liệu**: trả lý do không hợp lệ hoặc cho phép.
2. **Ghi đăng ký thực tế**: phải xử lý đồng thời và ràng buộc CSDL.

### 12.1. Mô hình lỗi nghiệp vụ bằng Enum

~~~python
from dataclasses import dataclass
from enum import Enum


class EnrollmentErrorCode(Enum):
    COURSE_CLOSED = "course_closed"
    PREREQUISITES_MISSING = "prerequisites_missing"
    ALREADY_ENROLLED = "already_enrolled"
    COURSE_FULL = "course_full"


@dataclass(frozen=True)
class EnrollmentAccepted:
    course_id: str
    learner_id: str


@dataclass(frozen=True)
class EnrollmentRejected:
    code: EnrollmentErrorCode


@dataclass(frozen=True)
class EnrollmentFacts:
    course_id: str
    learner_id: str
    course_open: bool
    prerequisites_met: bool
    already_enrolled: bool
    remaining_seats: int


def decide_enrollment(
    facts: EnrollmentFacts,
) -> EnrollmentAccepted | EnrollmentRejected:
    if not facts.course_open:
        return EnrollmentRejected(
            EnrollmentErrorCode.COURSE_CLOSED
        )
    if not facts.prerequisites_met:
        return EnrollmentRejected(
            EnrollmentErrorCode.PREREQUISITES_MISSING
        )
    if facts.already_enrolled:
        return EnrollmentRejected(
            EnrollmentErrorCode.ALREADY_ENROLLED
        )
    if facts.remaining_seats <= 0:
        return EnrollmentRejected(
            EnrollmentErrorCode.COURSE_FULL
        )
    return EnrollmentAccepted(
        facts.course_id, facts.learner_id
    )


ready = EnrollmentFacts(
    "CS-101", "learner-7",
    True, True, False, 2,
)
assert decide_enrollment(ready) == EnrollmentAccepted(
    "CS-101", "learner-7"
)

full = EnrollmentFacts(
    "CS-101", "learner-7",
    True, True, False, 0,
)
assert decide_enrollment(full) == EnrollmentRejected(
    EnrollmentErrorCode.COURSE_FULL
)
~~~

Các nhánh từ chối **có thứ tự ưu tiên**: nếu khóa học đóng và cũng hết chỗ, hàm trả `COURSE_CLOSED`. Thứ tự này phải phù hợp chính sách đã xác nhận, không phải một quy tắc tự nhiên duy nhất.

### 12.2. Vì sao không ném ngoại lệ ở mọi nhánh?

`COURSE_FULL` hoặc `PREREQUISITES_MISSING` là **kết quả dự kiến** của việc đăng ký. Nếu giao diện thường xuyên cần hiển thị lý do và cho người học chọn khóa khác, một `Result` hoặc kiểu có tên giúp luồng xử lý rõ ràng.

Ngoài ra, việc gọi `decide_enrollment` nhiều lần trên cùng dữ liệu **không nên tạo tác dụng phụ**. Đây là một **pure decision function** để dễ kiểm thử. Nó không tự tạo bản ghi đăng ký trong CSDL.

### 12.3. Kết quả “được phép” chưa phải “đã đăng ký thành công”

Ngay sau bước quyết định, một người khác có thể lấy chỗ cuối cùng. Vì vậy, **bảo đảm không vượt số chỗ** phải được duy trì ở tầng lưu trữ, ví dụ bằng một cập nhật có điều kiện trong giao dịch.

Không được coi `EnrollmentAccepted` trả từ snapshot là **bằng chứng giao dịch đã commit**. Cần phân biệt:

~~~text
Được phép theo snapshot
       ≠
Đã lưu thành công
       ≠
Đã gửi thông báo thành công
~~~

Nếu gộp ba kết quả thành một Boolean `True`, rất khó khôi phục đúng khi bước sau bị lỗi.

## 13. Kiểm tra đầu vào ở ranh giới: validation và exception

Dữ liệu từ người dùng, HTTP, tệp và môi trường bên ngoài **không nên được coi là đã đúng kiểu hoặc đúng miền giá trị**.

Giả sử một API nhận `limit` là số nguyên từ 1 đến 100.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class FieldError:
    field: str
    code: str
    message: str


def parse_limit(raw: object) -> int | FieldError:
    if isinstance(raw, bool) or not isinstance(raw, int):
        return FieldError(
            "limit", "INVALID_TYPE",
            "limit phải là số nguyên"
        )
    if not 1 <= raw <= 100:
        return FieldError(
            "limit", "OUT_OF_RANGE",
            "limit phải nằm trong [1, 100]"
        )
    return raw


assert parse_limit(10) == 10
assert parse_limit(True).code == "INVALID_TYPE"
assert parse_limit(0).code == "OUT_OF_RANGE"
~~~

Trong Python, `bool` là lớp con của `int`; vì vậy `isinstance(True, int)` trả `True`. Ta kiểm tra riêng `bool` để không chấp nhận `True` như `limit=1` nếu đặc tả yêu cầu **số nguyên thực sự**.

### 13.1. Thu thập nhiều lỗi hay dừng ở lỗi đầu tiên?

Nếu biểu mẫu có năm trường, giao diện có thể muốn hiển thị **tất cả lỗi nhập liệu trong một lượt**:

~~~text
email: INVALID_FORMAT
age: OUT_OF_RANGE
course_id: MISSING
~~~

Một thiết kế có thể trả **danh sách lỗi xác thực** thay vì ném ngoại lệ ngay tại lỗi đầu tiên. Điều đó tiết kiệm số lần người dùng sửa và gửi lại.

Tuy nhiên, có những bước phải dừng sớm:

- Không thể parse cấu trúc tệp thì chưa thể kiểm tra quy tắc dựa trên cấu trúc đó.
- Chưa xác thực danh tính thì không được truy vấn dữ liệu riêng tư chỉ để tạo danh sách lỗi chi tiết.
- Dữ liệu quá lớn có thể cần giới hạn số lỗi thu thập để tránh tiêu tốn tài nguyên.

### 13.2. Validation khác lỗi lập trình

Một `FieldError("age", "OUT_OF_RANGE", ...)` đến từ dữ liệu người dùng là thất bại **bình thường của ranh giới**. Nhưng hàm nội bộ `calculate_grade(score: int)` được gọi bằng một chuỗi sau khi đã qua bước kiểm tra kiểu có thể cho thấy **lỗi tích hợp nội bộ**.

Không nên âm thầm chuyển mọi `TypeError`/`AttributeError` thành “Bạn nhập sai dữ liệu” nếu nguyên nhân thật là lỗi mã.

## 14. Biểu diễn thất bại qua API HTTP

Một HTTP API cần truyền kết quả qua ranh giới tiến trình. Mã phản hồi và thân JSON có vai trò khác nhau:

- **HTTP status:** cho biết lớp kết quả theo giao thức.
- **Error code ổn định:** giúp client phân biệt các tình huống ứng dụng.
- **Thông điệp:** giải thích cho người dùng hoặc nhà phát triển ở mức được phép.
- **Request / correlation ID:** hỗ trợ đối chiếu log, không phải ID của người dùng.

Ví dụ minh họa:

~~~json
{
  "code": "COURSE_FULL",
  "message": "Khóa học đã hết chỗ",
  "request_id": "req-481"
}
~~~

### 14.1. Một bảng ánh xạ thường gặp

| Tình huống | HTTP status thường cân nhắc | Lưu ý |
| --- | --- | --- |
| JSON không hợp lệ, tham số sai cú pháp | `400 Bad Request` | Nêu lỗi sửa được, không lộ dữ liệu nhạy cảm. |
| Chưa xác thực hợp lệ | `401 Unauthorized` | Thường là vấn đề xác thực, dù tên status dễ gây nhầm. |
| Đã biết danh tính nhưng không có quyền | `403 Forbidden` | Có hệ thống chọn trả `404` để tránh tiết lộ tài nguyên. |
| Tài nguyên không tồn tại | `404 Not Found` | Không tự suy ra từ lỗi mất kết nối CSDL. |
| Xung đột với trạng thái hiện tại | `409 Conflict` | Ví dụ trùng đăng ký hoặc phiên bản lỗi thời, tùy API. |
| Đầu vào hiểu được nhưng vi phạm quy tắc validation | `422 Unprocessable Content` | Không phải API nào cũng dùng mã này; cần hợp đồng nhất quán. |
| Vượt giới hạn tần suất | `429 Too Many Requests` | Có thể có hướng dẫn thời gian thử lại. |
| Lỗi nội bộ không xử lý được | `500 Internal Server Error` | Không trả traceback hoặc chi tiết nội bộ cho client. |
| Dịch vụ tạm thời không sẵn sàng | `503 Service Unavailable` | Có thể gợi ý thử lại nếu thao tác an toàn. |

Không có bảng ánh xạ duy nhất cho mọi nghiệp vụ. Ví dụ `COURSE_FULL` có thể dùng `409` hoặc một mã lỗi miền trong phản hồi `4xx` khác, tùy hợp đồng API. Điều quan trọng là **thống nhất, tài liệu hóa, kiểm thử và giữ tương thích client**.

### 14.2. Không trả `200 OK` cho mọi kết quả mà không có lý do

Một API đôi khi trả `200` kèm `{"success": false}` cho mọi loại lỗi. Cách này khiến client, proxy, hệ thống giám sát và chính sách retry khó phân biệt thành công giao thức với thất bại nghiệp vụ.

Nếu thực sự chọn biểu diễn thất bại trong `200` vì một **giao thức ứng dụng được đặc tả riêng**, phải mô tả rõ. Đối với HTTP API thông thường, sử dụng status phù hợp giúp hệ sinh thái hiểu kết quả hơn.

### 14.3. Không lộ lỗi nội bộ

Tránh đưa trực tiếp vào JSON công khai:

~~~text
DatabaseError: connection to 10.3.5.12 failed
SQL query: SELECT * FROM ... WHERE token='...'
Traceback: ...
~~~

Phản hồi cho client nên có mã lỗi an toàn và thông tin hướng dẫn phù hợp. Chi tiết nội bộ phục vụ chẩn đoán nên đi vào **log có kiểm soát truy cập**, không xuất công khai.

## 15. Giao dịch cơ sở dữ liệu: xung đột, thất bại và rollback

Trong hệ quản trị cơ sở dữ liệu, một thao tác nghiệp vụ có thể gồm nhiều bước:

1. Kiểm tra chỗ còn lại.
2. Tạo bản ghi đăng ký.
3. Giảm số chỗ.
4. Ghi sự kiện thay đổi.

Nếu bước 3 thất bại sau bước 2, hệ thống có thể xuất hiện đăng ký **không tương ứng với chỗ được cấp** nếu thiếu ranh giới giao dịch thích hợp.

### 15.1. Bảo vệ tính toàn vẹn bằng thao tác có điều kiện

Một ví dụ SQL khái niệm:

~~~sql
BEGIN;

UPDATE courses
SET remaining_seats = remaining_seats - 1
WHERE course_id = :course_id
  AND remaining_seats > 0;

-- Ứng dụng phải kiểm tra số hàng đã cập nhật = 1.
-- Sau đó INSERT enrollment, với ràng buộc UNIQUE phù hợp.
-- Nếu bất cứ bước nào thất bại, phải ROLLBACK.

COMMIT;
~~~

Đây là **sơ đồ thao tác**, không phải đoạn SQL có thể chạy độc lập hoàn chỉnh trên mọi hệ quản trị. Cần cách kiểm tra row count, bắt lỗi ràng buộc và phạm vi isolation cụ thể.

### 15.2. Dịch lỗi CSDL sang lỗi miền khi thực sự biết nguyên nhân

Nếu một ràng buộc `UNIQUE(course_id, learner_id)` bị vi phạm, tầng nghiệp vụ có thể trả `ALREADY_ENROLLED`.

Nhưng nếu CSDL ném lỗi chung `IntegrityError`, **không phải mọi IntegrityError đều là đăng ký trùng**. Nó có thể do khóa ngoại không tồn tại, dữ liệu null ở cột bắt buộc hoặc ràng buộc khác.

Chỉ chuyển sang `ALREADY_ENROLLED` khi **xác định được chính xác ràng buộc liên quan** theo giao diện của driver/hệ quản trị. Nếu không chắc, giữ một lỗi có cấu trúc phù hợp hoặc chuyển đến tầng có đủ ngữ cảnh.

### 15.3. Rollback không tự hoàn tác mọi tác dụng phụ

Rollback giao dịch CSDL không nhất thiết thu hồi email đã gửi, tin nhắn đã phát hoặc lời gọi API ngoài giao dịch. Nếu cần phối hợp thay đổi dữ liệu với thông điệp, có thể cân nhắc:

- **Transactional outbox**: ghi sự kiện cần phát vào CSDL cùng giao dịch, rồi phát sau.
- **Idempotent consumer**: xử lý lại thông điệp trùng mà không tạo tác dụng phụ lặp ngoài ý muốn.
- **Compensating action**: hành động bù trừ khi không có một giao dịch phân tán nguyên tử.

Đây là những kỹ thuật hệ thống nâng cao. Điểm cần học trước là: **“hàm ném ngoại lệ” không đảm bảo hệ thống tự quay về trạng thái trước đó**.

## 16. Retry: khi nào nên thử lại?

Một thất bại tạm thời không nhất thiết có nghĩa thao tác **không thể thành công**. Ví dụ:

- Hết thời gian chờ của một yêu cầu GET.
- Dịch vụ trả tín hiệu quá tải tạm thời.
- Kết nối bị ngắt trước khi gửi được yêu cầu.

Nhưng thử lại **không phải** phản ứng hợp lệ cho mọi lỗi.

### 16.1. Phân loại lỗi trước khi retry

| Tình huống | Thường nên retry tự động? | Lý do |
| --- | --- | --- |
| Dữ liệu sai định dạng | Không | Cùng dữ liệu sẽ lại không hợp lệ. |
| Khóa học hết chỗ | Thường không | Cần người học chọn phương án khác; không hứa sẽ có chỗ. |
| Thiếu quyền truy cập | Không | Retry không tự cấp quyền. |
| Timeout khi đọc dữ liệu | Có thể | Nếu phù hợp deadline và an toàn thao tác. |
| HTTP `429` hoặc `503` | Có thể | Theo hợp đồng dịch vụ và chỉ dẫn retry. |
| Timeout sau một yêu cầu ghi | **Cẩn trọng** | Server có thể đã thực thi thao tác; cần idempotency/đối soát. |
| Lỗi lập trình `TypeError` | Không | Cần sửa mã hoặc dữ liệu hợp đồng. |

### 16.2. Retry phải có giới hạn

Một chính sách thực tế thường cần:

1. **Số lần thử tối đa**.
2. **Timeout riêng của mỗi lần gọi**.
3. **Deadline tổng** cho toàn thao tác.
4. **Backoff** giữa các lần thử; có thể thêm **jitter** để tránh các client cùng thử đồng loạt.
5. **Phân loại lỗi có thể retry**.
6. **Bảo đảm an toàn khi lặp lại** thao tác.

~~~text
Attempt 1: lỗi tạm thời
     -> chờ theo chính sách backoff
Attempt 2: lỗi tạm thời
     -> chờ theo chính sách backoff
Attempt 3: thành công
     -> trả kết quả

Nếu hết deadline/số lần thử:
     -> trả thất bại có cấu trúc; không lặp vô hạn
~~~

Không nên dùng `while True` gọi mạng vô hạn rồi hy vọng sự cố sẽ tự hết. Vòng lặp retry không có giới hạn có thể khiến dịch vụ giữ tài nguyên lâu, tạo tải không cần thiết và không đáp ứng yêu cầu độ trễ.

### 16.3. Idempotency là điều kiện quan trọng khi retry thao tác ghi

Một phép đọc thường không tạo tài nguyên mới, nhưng một thao tác **tạo đăng ký** hoặc **thu tiền** có tác dụng phụ. Nếu client timeout sau khi server đã commit thành công, retry không kiểm soát có thể tạo hai bản ghi hoặc hai lần thu.

Một **idempotency key** được server ghi nhận theo phạm vi được định nghĩa có thể giúp các lần gửi lại **cùng một thao tác logic** nhận cùng kết quả hoặc không tạo hiệu ứng trùng. Tuy nhiên:

- Key phải gắn với đúng người gọi, thao tác và payload theo chính sách.
- Server phải lưu/truy vấn kết quả và chặn xử lý trùng một cách **nhất quán**.
- Key có thời hạn tồn tại và quy định khi hết hạn.
- Không được coi việc chỉ gắn một trường `idempotency_key` vào JSON là đã giải quyết xong.

### 16.4. Retry khác fallback

**Retry:** thử lại **cùng mục tiêu** sau một sự cố có khả năng tạm thời.

**Fallback:** dùng **cách xử lý thay thế**, ví dụ trả dữ liệu cache cũ có đánh dấu thời gian khi nguồn chính tạm không sẵn sàng, nếu hợp đồng cho phép.

Một fallback có thể giúp dịch vụ tiếp tục phản hồi nhưng làm giảm **độ mới hoặc độ đầy đủ** của dữ liệu. Cần nói rõ đây là kết quả dự phòng, tránh báo là dữ liệu chính xác thời gian thực khi không có bảo đảm.

## 17. Timeout và hủy: dừng không đồng nghĩa thành công

Khi chờ CSDL, mạng hoặc khóa, chương trình có thể cần một **giới hạn thời gian**. Nếu hết hạn, một thao tác có thể bị hủy hoặc trả lỗi `DEADLINE_EXCEEDED`.

Điểm quan trọng:

> **Timeout giúp giới hạn thời gian chờ trong phạm vi mà cơ chế timeout thực sự kiểm soát được; nó không chứng minh thao tác từ xa chưa xảy ra.**

Ví dụ một lệnh tạo đăng ký có thể đã được ghi thành công ở server, nhưng phản hồi bị mất trên đường về. Client nhận timeout, song trạng thái server đã thay đổi.

### 17.1. Phân biệt các trạng thái

~~~text
SUCCESS:
    Biết thao tác đã hoàn tất thành công theo hợp đồng.

FAILED:
    Biết thao tác thất bại, với nguyên nhân và bảo đảm cụ thể.

UNKNOWN:
    Không biết thao tác đã commit hay chưa, ví dụ timeout khi chờ kết quả.

CANCELLED:
    Người gọi yêu cầu hủy; cần xem hủy đã dừng được phần nào.
~~~

Đối với thao tác ghi quan trọng, trạng thái `UNKNOWN` có thể cần **tra cứu theo request ID/idempotency key** hoặc đối soát thay vì thử lại mù quáng.

### 17.2. Cancellation trong chương trình bất đồng bộ

Trong các hệ thống async, hủy tác vụ cần được **truyền đúng**, nhất là khi dùng ngoại lệ hoặc tín hiệu hủy của runtime.

~~~python
import asyncio


async def run_work():
    try:
        await asyncio.sleep(1)
    finally:
        print("Dọn dẹp tài nguyên cục bộ")
~~~

Đoạn ví dụ minh họa **mẫu giải phóng trong `finally`**; nó không thực hiện I/O thật. Trong `asyncio`, `CancelledError` là tín hiệu điều khiển hủy quan trọng. Không nên bắt rồi nuốt tín hiệu hủy một cách tùy tiện, vì tác vụ cha có thể đang trông chờ tác vụ con **ngừng hoạt động**.

Ngay cả với `finally`, nếu bên trong dọn dẹp có thao tác async hoặc I/O có thể bị hủy/treo, cần cơ chế phù hợp để bảo đảm giải phóng tài nguyên ở mức yêu cầu.

## 18. Ghi log, đo lường và giữ ngữ cảnh lỗi

Một lỗi có thể được xử lý đúng đối với người dùng nhưng vẫn cần **dấu vết vận hành** để tìm nguyên nhân và theo dõi tỷ lệ thất bại.

### 18.1. Thông tin quan sát hữu ích

Một bản ghi lỗi có cấu trúc có thể chứa:

~~~json
{
  "event": "enrollment_failed",
  "error_code": "DATABASE_UNAVAILABLE",
  "request_id": "req-481",
  "operation": "create_enrollment",
  "attempt": 2,
  "retryable": true
}
~~~

Các trường nên được chọn theo nhu cầu vận hành:

- **Mã lỗi ổn định** để tổng hợp.
- **Tên thao tác** để xác định vị trí.
- **Request ID / trace ID** để nối log giữa các tầng.
- **Số lần retry**, thời gian thực hiện, kết quả cuối.
- **Nguyên nhân gốc** hoặc traceback ở nơi có quyền truy cập phù hợp.

### 18.2. Không ghi lộ bí mật

Không đưa trực tiếp vào log:

- Mật khẩu, access token, khóa API.
- Nội dung nhạy cảm của tài liệu riêng tư.
- Toàn bộ truy vấn kèm dữ liệu người dùng nếu không cần thiết.
- Thông tin cá nhân không phục vụ chẩn đoán.

Một lỗi “không tìm thấy khóa học” không nhất thiết cần ghi toàn bộ hồ sơ học viên. **Đủ ngữ cảnh** phải đi cùng **giới hạn thông tin**.

### 18.3. Tránh ghi cùng một lỗi ở mọi tầng

Nếu repository ghi một log lỗi, service ghi lại đúng lỗi đó, HTTP controller cũng ghi một log đầy đủ, hệ thống có thể tạo ra ba bản ghi trùng cho cùng một nguyên nhân.

Một chiến lược thường hữu ích:

- Ở tầng thấp: **thêm ngữ cảnh có cấu trúc** hoặc chuyển loại lỗi, nếu cần.
- Ở **ranh giới chịu trách nhiệm xử lý cuối**: ghi log với mức độ phù hợp.
- Dùng **request ID / trace ID** để nối các sự kiện liên quan.

Không có nguyên tắc “chỉ log đúng một lần trong mọi tình huống”; những sự kiện retry, fallback hay rollback có thể xứng đáng được ghi riêng. Cần tránh **bùng nổ log không mang thêm thông tin**.

### 18.4. Lỗi dự kiến không nhất thiết ở mức ERROR

Người học chưa đủ tiên quyết là một kết quả nghiệp vụ dự kiến, có thể chỉ cần thống kê hoặc trả thông báo. Ngược lại, mất kết nối CSDL kéo dài có thể là lỗi vận hành cần cảnh báo.

Nếu log mọi lần nhập sai mật khẩu ở mức **lỗi hệ thống nghiêm trọng**, dashboard sẽ nhiều nhiễu. Mức log phải phản ánh **tác động và khả năng xử lý**, không chỉ việc hàm đi qua nhánh “thất bại”.

## 19. Xử lý lỗi theo tầng kiến trúc

Một ứng dụng thường có những tầng trách nhiệm:

~~~text
Người dùng / ứng dụng khách
         |
         v
HTTP controller / API boundary
  - parse input
  - authenticate & authorize
  - map failure to HTTP status/code
         |
         v
Application / domain service
  - quyết định nghiệp vụ
  - Result hoặc lỗi miền rõ nghĩa
  - điều phối thao tác
         |
         v
Repository / infrastructure adapter
  - SQL, file, HTTP, queue
  - lỗi kết nối, timeout, constraint
  - dịch lỗi hạ tầng khi biết nguyên nhân
         |
         v
CSDL / hệ điều hành / mạng
~~~

### 19.1. Tầng biết cách phục hồi nên chịu trách nhiệm xử lý

Một repository không biết người dùng nên xem thông báo “thử lại sau” hay “liên hệ hỗ trợ”. Một HTTP controller không nên phải hiểu chi tiết từng SQLSTATE hoặc mã lỗi driver.

Thiết kế thông thường:

- Tầng thấp **bảo toàn nguyên nhân kỹ thuật**.
- Tầng nghiệp vụ **quy đổi lỗi đã hiểu thành ngữ nghĩa miền**.
- Tầng giao tiếp **dịch ngữ nghĩa miền sang hợp đồng phản hồi**.
- Tầng điều phối **quyết định retry, fallback, dừng hoặc rollback** nếu nó sở hữu đủ ngữ cảnh.

Không cần ép một thứ bậc lớp ngoại lệ duy nhất phủ toàn bộ hệ thống. Dữ liệu có cấu trúc và **ranh giới trách nhiệm rõ** quan trọng hơn số lớp lỗi.

### 19.2. Hợp đồng “không có dữ liệu” cần nhất quán

Nếu repository quy định `None` nghĩa là **không có bản ghi**, service không được tự xem `None` là **CSDL mất kết nối**. Và nếu một tầng CSDL trả lỗi kết nối, không được đổi nó thành `None` chỉ để giao diện code dễ gọi.

Một lỗi biểu diễn sai có thể lan truyền qua nhiều tầng:

~~~text
DatabaseUnavailable
    bị đổi thành None
        -> service hiểu NotFound
            -> API trả 404
                -> người dùng nghĩ khóa học đã bị xóa
~~~

Đây là ví dụ hậu quả của việc **làm mất loại lỗi tại ranh giới**.

## 20. Kiểm thử đường thành công và đường thất bại

Một hàm chỉ được thử với dữ liệu hợp lệ chưa chứng minh **hợp đồng thất bại** của nó đúng. Nên kiểm tra nhiều nhóm:

1. Thành công thông thường.
2. Biên hợp lệ.
3. Đầu vào sai kiểu, sai miền.
4. Kết quả nghiệp vụ từ chối.
5. Lỗi hạ tầng, timeout, mất kết nối.
6. Tài nguyên được giải phóng khi có lỗi.
7. Retry, hủy và xung đột đồng thời.

### 20.1. Kiểm thử một hàm trả `Result`

Với `divide_integers` ở phần 10:

~~~python
assert divide_integers(9, 3) == Ok(3)
assert divide_integers(9, 0) == Err(
    DivideFailure.ZERO_DENOMINATOR
)
assert divide_integers(-9, 2) == Ok(-5)
~~~

Ca số âm giúp xác nhận **phép chia làm tròn xuống của Python**, tránh lẫn với cách chia làm tròn về 0 của một số ngôn ngữ.

### 20.2. Kiểm thử ngoại lệ đúng loại

~~~python
def require_positive(n: int) -> int:
    if n <= 0:
        raise ValueError("n phải dương")
    return n


assert require_positive(1) == 1

try:
    require_positive(0)
except ValueError as exc:
    assert "phải dương" in str(exc)
else:
    raise AssertionError("Phải có ValueError")
~~~

Trong kiểm thử nghiêm ngặt, ngoài **loại lỗi**, có thể kiểm tra **code** hoặc các trường dữ liệu có cấu trúc. Không nên quá phụ thuộc vào toàn bộ câu chữ thông báo vì việc sửa văn bản hoặc bản địa hóa có thể làm bài kiểm thử giòn.

### 20.3. Kiểm thử lỗi kết nối bằng dependency injection

Thay vì thật sự ngắt mạng, truyền vào một đối tượng lưu trữ giả:

~~~python
class FakeStoreDisconnected:
    def read(self, course_id):
        raise ConnectionError("Simulated disconnect")


try:
    load_course(FakeStoreDisconnected(), "CS-101")
except CourseStoreUnavailable as exc:
    assert isinstance(exc.__cause__, ConnectionError)
else:
    raise AssertionError("Phải chuyển lỗi kết nối")
~~~

Đoạn kiểm thử xác nhận:

- Tầng hạ tầng tạo `ConnectionError`.
- Tầng `load_course` chuyển lỗi thành `CourseStoreUnavailable`.
- `__cause__` giữ nguyên nhân ban đầu.

Nó **không** chứng minh hệ thống thật sẽ tự reconnect hoặc giao dịch an toàn khi mất mạng; những tính chất đó cần kiểm thử tích hợp và kiểm thử chịu lỗi phù hợp.

### 20.4. Bảng các ca nên có cho đăng ký khóa học

| Ca | Dữ kiện | Kết quả mong đợi |
| --- | --- | --- |
| Thành công | Mở, đủ tiên quyết, chưa đăng ký, còn chỗ | `EnrollmentAccepted` |
| Khóa đóng | `course_open=False` | `COURSE_CLOSED` |
| Thiếu tiên quyết | `prerequisites_met=False` | `PREREQUISITES_MISSING` |
| Trùng đăng ký | `already_enrolled=True` | `ALREADY_ENROLLED` |
| Hết chỗ | `remaining_seats=0` | `COURSE_FULL` |
| Nhiều lỗi cùng lúc | Đóng và hết chỗ | Mã theo **ưu tiên** đã đặc tả |
| Cạnh tranh chỗ cuối | Hai thao tác ghi đồng thời | Không vượt sức chứa, không tạo bản ghi trùng |
| Mất CSDL | Lỗi hạ tầng | Không đổi thành `COURSE_CLOSED` hoặc `NOT_FOUND` |

Tách kiểm thử **hàm quyết định** khỏi kiểm thử **giao dịch ghi** giúp hiểu lỗi thuộc tầng nào.

### 20.5. Property-based testing và fault injection

Một số bất biến có thể kiểm tra trên nhiều đầu vào:

- `divide_integers(a, 0)` luôn trả `Err(ZERO_DENOMINATOR)` cho mọi `a` hợp lệ.
- `decide_enrollment` **không** trả `EnrollmentAccepted` nếu bất kỳ điều kiện bắt buộc nào sai.
- Một lỗi timeout **không được** làm hệ thống tự sinh hai đăng ký cho cùng thao tác logic, nếu giao diện cam kết idempotency.
- Tài nguyên đã mở phải được dọn dẹp khi thao tác đọc thất bại, theo cơ chế đã thiết kế.

**Fault injection** cố tình tạo timeout, mất kết nối hoặc lỗi ghi để kiểm tra **đường thất bại thực tế**. Công cụ mô phỏng có giới hạn: một mô phỏng đơn lẻ không chứng minh mọi tình huống hạ tầng sẽ được xử lý đúng.

## 21. Độ phức tạp và chi phí của biểu diễn thất bại

Lựa chọn giữa ngoại lệ và `Result` chủ yếu là **lựa chọn hợp đồng và cách diễn đạt**. Không nên khẳng định một cách luôn nhanh hơn trong mọi ngôn ngữ và runtime.

### 21.1. Chi phí của đường thành công và thất bại

Với một hàm được gọi \(n\) lần, tổng chi phí phụ thuộc vào:

- Số lần thành công và số lần thất bại.
- Chi phí tạo và truyền đối tượng lỗi.
- Chi phí dựng traceback khi có ngoại lệ.
- Chi phí kiểm tra nhánh kết quả ở nơi gọi.
- Chi phí logging, serialize và truyền lỗi qua mạng.

Trong Python, ném ngoại lệ thường có overhead đáng kể hơn một số phép kiểm tra nhánh đơn giản, nhưng điều đó **không đủ** để chuyển toàn bộ thiết kế sang sentinel. Khi chi phí I/O hoặc CSDL chi phối, chênh lệch trong biểu diễn lỗi có thể nhỏ so với thời gian chờ mạng.

### 21.2. Độ phức tạp tiệm cận không quyết định tất cả

Một thuật toán kiểm tra từng phần tử của mảng dài \(n\) thường có thời gian \(\Theta(n)\), dù nó trả `None` hay `Result` khi không tìm thấy. Nhưng nếu gặp lỗi lại tự động thử lại vô hạn, thời gian **không còn bị chặn** bởi cùng một hàm theo \(n\).

Muốn phân tích tổng chi phí khi retry cần thêm:

\[
T_{\text{total}}
=\sum_{i=1}^{k}T_{\text{attempt},i}
+\sum_{i=1}^{k-1}T_{\text{backoff},i},
\]

với số lần thử \(k\) được giới hạn hoặc có một mô hình xác suất rõ. Chi phí truyền qua mạng và chờ không được xem như phép toán số học hằng số nếu mục tiêu là độ trễ thực tế.

### 21.3. Độ dài lỗi và giới hạn bộ nhớ

Một số lỗi có thể sinh thông báo dài, chứa hàng nghìn lỗi xác thực của một tệp lớn. Nếu không giới hạn số lỗi được gom hoặc kích thước ngữ cảnh, quá trình “báo lỗi đầy đủ” có thể dùng rất nhiều RAM.

Tùy ứng dụng, cần giới hạn:

- Số lỗi hiển thị trong một yêu cầu.
- Kích thước thông báo và dữ liệu đính kèm.
- Số lần retry và số log cho cùng một thao tác.
- Dung lượng lưu traceback, payload và bản chụp.

Một bộ xử lý lỗi tốt không được tạo ra **sự cố tài nguyên mới** chỉ vì cố ghi lại mọi chi tiết.

## 22. Những cách xử lý lỗi dễ gây hậu quả

| Cách làm dễ sai | Vấn đề | Cách thay thế |
| --- | --- | --- |
| `except: pass` ở mọi nơi | Nuốt lỗi, trạng thái có thể sai mà không có dấu vết | Bắt đúng loại, xử lý có mục đích hoặc truyền lên. |
| Trả `None` cho cả “không tìm thấy” và “CSDL hỏng” | Không phân biệt vắng dữ liệu với không truy cập được dữ liệu | Tách `NotFound` và `Unavailable`. |
| Dùng `0` hay `-1` làm lỗi dù đó là dữ liệu hợp lệ | Nhập nhằng kết quả | Sentinel riêng hoặc kiểu `Result`. |
| `except Exception` bọc toàn bộ logic dài rồi trả “Sai đầu vào” | Che cả lỗi lập trình | Giới hạn vùng bắt, dùng validation tường minh. |
| Retry mọi ngoại lệ | Lặp lại cả lỗi vĩnh viễn và thao tác không an toàn | Chỉ retry lỗi phù hợp, có giới hạn và idempotency. |
| Dựa vào câu chữ `str(exc)` để rẽ nhánh | Dễ vỡ khi đổi thông báo/ngôn ngữ | Loại ngoại lệ, mã lỗi hoặc trường có cấu trúc. |
| Đưa traceback/SQL/token vào HTTP response | Lộ chi tiết nội bộ/bí mật | Mã lỗi công khai, log nội bộ có kiểm soát. |
| Ghi log cùng lỗi ở tất cả tầng | Nhiễu, tăng chi phí và khó chẩn đoán | Định ranh giới ghi log và dùng request ID. |
| Dùng `finally: return ...` | Có thể che ngoại lệ và kết quả trước đó | Dùng `finally` chủ yếu để dọn dẹp. |
| Bắt hủy tác vụ rồi bỏ qua | Tác vụ vẫn chạy dù bên gọi yêu cầu dừng | Truyền tín hiệu hủy và dọn dẹp phù hợp. |
| Tin rằng timeout nghĩa là server chưa ghi | Có thể tạo tác dụng phụ trùng | Đối soát trạng thái, idempotency key. |
| Đổi mọi lỗi ràng buộc SQL thành một mã miền | Ánh xạ sai nguyên nhân | Xác định ràng buộc thực sự bị vi phạm. |
| Trả “thành công” khi chỉ mới kiểm tra điều kiện | Dữ liệu có thể đổi trước khi commit | Tách quyết định và xác nhận ghi thành công. |
| Chọn biểu diễn lỗi chỉ dựa trên tốc độ microbenchmark | Bỏ qua tính đúng và khả năng hiểu | Bắt đầu từ hợp đồng, sau đó đo hiệu năng. |

### 22.1. Lỗi “catch rồi tiếp tục như thể thành công”

~~~python
def broken_save(store, record):
    try:
        store.write(record)
    except OSError:
        print("Không ghi được")
    return True               # Sai: chưa chắc đã lưu
~~~

Nếu `store.write` thất bại, hàm vẫn trả `True`. Điều này vi phạm ý nghĩa “đã lưu thành công”.

Một cách sửa theo hợp đồng trả Boolean:

~~~python
def try_save(store, record) -> bool:
    try:
        store.write(record)
    except OSError:
        return False
    return True
~~~

Đoạn sửa chỉ phù hợp nếu tất cả `OSError` từ `store.write` thật sự thuộc nhóm lỗi mà người gọi chỉ cần biết “không thành công”, và `store.write` có hợp đồng rõ về việc đã ghi **toàn bộ** hay có thể ghi **một phần**. Với tác vụ cần biết nguyên nhân hoặc bảo đảm giao dịch, Boolean đơn giản có thể vẫn **thiếu thông tin**.

### 22.2. Không biến lỗi lập trình thành lỗi nghiệp vụ

~~~python
def broken_lookup(course):
    try:
        return course.title
    except AttributeError:
        return "Không tìm thấy khóa học"
~~~

`AttributeError` có thể có nghĩa đối tượng đầu vào không tuân thủ hợp đồng hoặc mã gọi sai thuộc tính, **không phải** “khóa học không tồn tại”. Nên kiểm tra `course is None` hoặc sử dụng một loại `NotFound` được tầng tra cứu trả về, thay vì đoán từ một lỗi lập trình.

## 23. Quy trình chọn cách biểu diễn thất bại

Khi thiết kế một hàm hoặc API mới, có thể áp dụng thứ tự sau:

**Bước 1 — Mô tả đường thành công.** Hàm cần trả cái gì, có tác dụng phụ nào, và khi nào coi là hoàn tất?

**Bước 2 — Liệt kê thất bại dự kiến.** Các tình huống nào chắc chắn có thể xuất hiện với đầu vào hợp lệ: không tìm thấy, hết chỗ, xung đột, quá hạn?

**Bước 3 — Phân biệt vắng dữ liệu với lỗi truy cập.** “Không có bản ghi” và “không đọc được CSDL” có cần phản ứng khác không?

**Bước 4 — Kiểm tra miền giá trị.** `None`, `-1`, chuỗi rỗng, `False` có phải giá trị thành công hợp lệ không? Nếu có, không được tùy tiện dùng chúng làm tín hiệu lỗi.

**Bước 5 — Chọn kiểu kết quả.**

- Chỉ “có/không có”: `Option`/`None`.
- Nhiều thất bại dự kiến cần hiển thị hoặc rẽ nhánh: `Result` với mã lỗi có cấu trúc.
- Thất bại làm đường chạy hiện tại không thể tiếp tục, tầng trên cần xử lý: ngoại lệ phù hợp.
- Ranh giới HTTP/SQL/mạng: dùng status, mã lỗi và hợp đồng giao thức tương ứng.

**Bước 6 — Quy định tầng xử lý.** Ai có trách nhiệm retry, ghi log, rollback, báo người dùng, dừng tác vụ hoặc chuyển ngoại lệ?

**Bước 7 — Bảo toàn nguyên nhân và bối cảnh.** Nếu chuyển lỗi, giữ nguyên nhân kỹ thuật khi cần và không lộ bí mật ra ngoài.

**Bước 8 — Định nghĩa idempotency, timeout và trạng thái commit.** Đặc biệt với thao tác có tác dụng phụ.

**Bước 9 — Viết kiểm thử thành công và thất bại.** Bao gồm lỗi validation, lỗi hạ tầng, đồng thời và đường dọn dẹp.

**Bước 10 — Đo và tinh chỉnh.** Khi hợp đồng rõ và đúng, mới tối ưu chi phí tạo lỗi, log, retry hoặc cách truyền kết quả.

### 23.1. Bảng quyết định ngắn

| Câu hỏi | Trả lời có xu hướng dẫn tới |
| --- | --- |
| “Không tìm thấy” có phải kết quả bình thường, không cần lý do? | `Option` / `None` |
| Người gọi cần biết **một trong nhiều lỗi nghiệp vụ**? | `Result` / kiểu kết quả có tên |
| Có một bất biến nội bộ bị phá vỡ? | Ngoại lệ hoặc lỗi lập trình cần sửa, không che giấu |
| Đây là lỗi I/O mà tầng hiện tại không thể phục hồi? | Truyền ngoại lệ hoặc lỗi cấu trúc lên tầng phù hợp |
| Cần truyền qua API? | Status giao thức + mã lỗi ổn định + thông tin an toàn |
| Có nguy cơ thao tác đã thực hiện nhưng phản hồi mất? | Trạng thái chưa xác định, đối soát/idempotency |
| Có thể thử lại sau sự cố tạm thời? | Retry hữu hạn dựa trên deadline và độ an toàn thao tác |
| Cần báo nhiều lỗi biểu mẫu cùng lúc? | Tập lỗi validation có cấu trúc |

## 24. Bài tập tự luyện có hướng dẫn giải

### Bài 1 — Không tìm thấy hay lỗi mạng?

**Đề:** Hàm `find_course(id)` trả `None` cả khi không có bản ghi và khi CSDL ngừng hoạt động. Thiết kế có vấn đề gì?

**Gợi ý giải:** hai tình huống đòi cách xử lý khác nhau nhưng bị gộp. Nên để “không tìm thấy” là `None` hoặc `NotFound`; còn “CSDL không truy cập được” phải là lỗi có cấu trúc/ngoại lệ riêng. Tránh khiến client hiểu nhầm sự cố thành dữ liệu không tồn tại.

### Bài 2 — Có được dùng `-1` không?

**Đề:** Một hàm tìm chỉ số trong mảng trả `-1` nếu không tìm thấy. Khi nào an toàn?

**Gợi ý giải:** khi mọi kết quả thành công là chỉ số không âm và hợp đồng quy định rõ `-1` chỉ là mã “không có”. Với hàm có thể trả số âm như dữ liệu hợp lệ, phải dùng kiểu biểu diễn khác.

### Bài 3 — Ngoại lệ hay kết quả nghiệp vụ?

**Đề:** Người học đã hoàn thành tiên quyết nhưng khóa học hết chỗ. Có nhất thiết ném ngoại lệ không?

**Gợi ý giải:** không. “Hết chỗ” là thất bại dự kiến của nghiệp vụ; một `EnrollmentRejected(COURSE_FULL)` có thể dễ xử lý hơn. Ngoại lệ miền cũng hợp lệ nếu API đã chọn như vậy và mọi tầng tuân thủ hợp đồng. Không có quy tắc bắt buộc mọi lỗi nghiệp vụ dùng một cơ chế.

### Bài 4 — Phân biệt `None` và không truyền

**Đề:** Trong một HTTP PATCH, không gửi `nickname` nghĩa là giữ nguyên, còn gửi `"nickname": null` nghĩa là xóa biệt danh. Làm sao phân biệt?

**Gợi ý giải:** dùng kiểm tra khóa tồn tại hoặc sentinel `MISSING` khi đọc payload. Không dùng `payload.get("nickname")` rồi coi cả hai trường hợp như nhau.

### Bài 5 — Bắt ngoại lệ quá rộng

**Đề:** Vì sao `except Exception: return "Invalid input"` quanh toàn bộ thao tác có thể nguy hiểm?

**Gợi ý giải:** nó có thể bắt lỗi kết nối, lỗi lập trình, lỗi cơ sở dữ liệu rồi báo sai là dữ liệu người dùng không hợp lệ. Chỉ bắt ngoại lệ của bước parse/validation phù hợp; để lỗi khác được xử lý ở tầng có trách nhiệm.

### Bài 6 — Giữ nguyên nhân gốc

**Đề:** Tầng repository gặp `ConnectionError`. Tầng domain muốn ném `CourseStoreUnavailable`. Cần làm gì để còn biết nguyên nhân kỹ thuật?

**Gợi ý giải:** ném `raise CourseStoreUnavailable(...) from exc` trong `except ConnectionError as exc`. Điều này giữ liên kết nguyên nhân để log/traceback phục vụ chẩn đoán.

### Bài 7 — Dọn dẹp tài nguyên

**Đề:** Một hàm mở tệp rồi xử lý dữ liệu. Nếu xử lý ném ngoại lệ, làm sao bảo đảm đóng tệp?

**Gợi ý giải:** dùng `with open(...) as file:` hoặc `try/finally` phù hợp. Tránh `return` trong `finally` gây che ngoại lệ. Dọn dẹp có giới hạn nếu tiến trình bị chấm dứt cưỡng bức.

### Bài 8 — Không ghi nhầm thành công

**Đề:** Một hàm bắt `OSError` của `store.write`, in lỗi rồi trả `True`. Nó vi phạm điều gì?

**Gợi ý giải:** trả `True` khi thao tác chưa được xác nhận thành công vi phạm hậu điều kiện của `True`. Nên trả một kết quả thất bại rõ hoặc truyền lỗi để tầng cao hơn quyết định; cần phân biệt ghi thất bại hoàn toàn với ghi một phần.

### Bài 9 — Mã lỗi và thông báo

**Đề:** Vì sao client không nên quyết định retry bằng cách kiểm tra chuỗi “Hệ thống bận” trong `message`?

**Gợi ý giải:** thông báo có thể được bản địa hóa hoặc đổi câu chữ. Dùng mã lỗi ổn định và chính sách retry được công bố; với thao tác ghi còn phải kiểm tra an toàn/idempotency.

### Bài 10 — Timeout sau khi ghi

**Đề:** Client gửi yêu cầu tạo đăng ký, hết thời gian chờ trước khi nhận phản hồi. Có thể kết luận đăng ký chưa được tạo không?

**Gợi ý giải:** không. Server có thể đã commit nhưng phản hồi bị mất. Cần tra cứu trạng thái theo ID/request ID, hoặc retry theo cơ chế idempotency được server bảo đảm; không được tự tạo thêm đăng ký một cách mù quáng.

### Bài 11 — Retry sai loại lỗi

**Đề:** Một ứng dụng thử lại 20 lần với mã lỗi `INVALID_EMAIL`. Có hợp lý không?

**Gợi ý giải:** thường không. Cùng đầu vào sai định dạng không tự trở thành hợp lệ. Phải trả thông báo để người dùng sửa. Retry phù hợp hơn với một số lỗi hạ tầng tạm thời, có giới hạn và timeout.

### Bài 12 — Xung đột phiên bản

**Đề:** Hai người cùng sửa tài liệu ở version 7. Người A ghi thành version 8, người B vẫn gửi update dựa trên version 7. Hệ thống nên xử lý gì?

**Gợi ý giải:** với optimistic concurrency control, thao tác B có thể bị từ chối là `CONFLICT` và yêu cầu tải lại/giải quyết xung đột. Không tự động ghi đè vì sẽ làm mất thay đổi của A.

### Bài 13 — Constraint CSDL

**Đề:** Tầng CSDL ném `IntegrityError` khi tạo đăng ký. Có được luôn trả `ALREADY_ENROLLED` không?

**Gợi ý giải:** không. `IntegrityError` có nhiều nguyên nhân: unique, foreign key, not null, check constraint. Chỉ trả `ALREADY_ENROLLED` khi xác định chính xác vi phạm quy tắc đăng ký trùng.

### Bài 14 — Kiểm thử Result

**Đề:** Một hàm `divide_integers(a,b)` trả `Ok(a//b)` hoặc `Err(ZERO_DENOMINATOR)`. Cần ít nhất những ca nào?

**Gợi ý giải:** `(9,3) -> Ok(3)`, `(9,0) -> Err(...)`, và một ca số âm như `(-9,2) -> Ok(-5)` để làm rõ quy tắc chia làm tròn xuống của Python.

### Bài 15 — Tính đúng của một API lỗi

**Đề:** API trả `404` mỗi khi hàm repository trả `None`, nhưng repository còn trả `None` khi CSDL timeout. Hậu quả?

**Gợi ý giải:** client có thể kết luận tài nguyên không tồn tại dù thực chất dịch vụ không truy cập được dữ liệu. Cần sửa hợp đồng repository để phân biệt `NotFound` với `Unavailable`, rồi ánh xạ HTTP phù hợp.

### Bài 16 — Tình huống kiểm tra quyền

**Đề:** Người gọi không có quyền xem khóa học riêng tư. API nên trả chi tiết nội bộ của khóa học trong thông báo “Không đủ quyền” không?

**Gợi ý giải:** không. Thông báo lỗi phải tránh tiết lộ dữ liệu không được phép. Một số hệ thống có thể trả `403` hoặc `404` theo chính sách che giấu sự tồn tại; cần xác thực và ủy quyền từ dữ liệu đáng tin.

### Bài 17 — Ngoại lệ và giá trị trả về

**Đề:** `Result` có làm hệ thống không bao giờ ném ngoại lệ nữa không?

**Gợi ý giải:** không. `Result` mô tả những thất bại nằm trong hợp đồng. Lỗi lập trình, lỗi runtime, lỗi cấp phát, giao tiếp thư viện hoặc thao tác chưa được mô hình hóa vẫn có thể tạo ngoại lệ. Thiết kế tốt tách các loại thất bại và quy định rõ nơi xử lý.

### Bài 18 — Thu thập lỗi biểu mẫu

**Đề:** Một form có email, số điện thoại, mã khóa học. Nên ném lỗi ngay tại trường đầu tiên hay trả danh sách lỗi?

**Gợi ý giải:** nếu các lỗi độc lập và an toàn để kiểm tra, trả **danh sách lỗi xác thực** giúp người dùng sửa trong một lượt. Nếu cấu trúc đầu vào chưa parse được hoặc cần xác thực trước khi xem dữ liệu, phải dừng tại ranh giới thích hợp. Lựa chọn phụ thuộc yêu cầu UX và an toàn.

## 25. Checklist thiết kế đường thất bại

~~~text
[ ] Tôi đã định nghĩa rõ thế nào là thành công.
[ ] Tôi biết thất bại nào là dự kiến với đầu vào hợp lệ.
[ ] Tôi phân biệt NotFound, InvalidInput, Conflict, Unavailable.
[ ] Tôi không dùng một giá trị hợp lệ làm sentinel lỗi.
[ ] Tôi chọn Option/None, Result hay exception có lý do.
[ ] Kiểu/mã lỗi đủ ổn định để client xử lý.
[ ] Tôi chỉ bắt ngoại lệ mà tầng này biết xử lý đúng.
[ ] Tôi không nuốt lỗi lập trình bằng except quá rộng.
[ ] Tôi bảo toàn nguyên nhân khi chuyển loại ngoại lệ.
[ ] Thông báo công khai không lộ bí mật, token, SQL, traceback.
[ ] Tôi biết thao tác thất bại có thể đã thay đổi dữ liệu chưa.
[ ] Tôi có rollback/compensation khi nhiều bước có tác dụng phụ.
[ ] Tôi không retry vô hạn hoặc retry thao tác ghi không an toàn.
[ ] Tôi phân biệt Timeout, Cancelled, Failed, Unknown.
[ ] Các tài nguyên có cơ chế giải phóng khi rời khối.
[ ] Tôi không ghi lặp cùng lỗi ở mọi tầng không cần thiết.
[ ] Tôi có request ID/trace ID khi cần đối chiếu vận hành.
[ ] Tôi kiểm thử cả thành công, thất bại, biên, retry và đồng thời.
[ ] Tôi xem xét chi phí log, retry và đối tượng lỗi.
[ ] Tôi không coi “đã kiểm tra điều kiện” là “đã commit”.
~~~

**Kết luận:** Một thất bại chỉ được xử lý tốt khi chương trình **giữ đúng ý nghĩa của nó**. “Không tìm thấy” không giống “không đọc được dữ liệu”; “hết chỗ” không giống lỗi lập trình; “timeout” không chứng minh yêu cầu chưa được server thực hiện. `None` và sentinel hữu ích khi thiếu giá trị là một trạng thái đơn giản; `Result` hữu ích khi nhiều kết quả thất bại dự kiến cần được biểu diễn tường minh; ngoại lệ hữu ích để chuyển tình huống không thể tiếp tục bình thường tới tầng biết cách phục hồi hoặc chẩn đoán.

Sự lựa chọn đúng phụ thuộc vào **hợp đồng, khả năng xử lý của người gọi, tác dụng phụ và ranh giới hệ thống**. Khi kết hợp rẽ nhánh rõ ràng, ngoại lệ được bắt đúng phạm vi, dữ liệu lỗi có cấu trúc, rollback, retry hữu hạn, idempotency và kiểm thử đường thất bại, chương trình không chỉ biết làm gì khi mọi thứ thuận lợi mà còn **giữ được tính đúng và khả năng phục hồi khi thực tế không diễn ra như mong đợi**.
