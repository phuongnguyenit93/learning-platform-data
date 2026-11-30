# Cú pháp, ngữ nghĩa và sự khác nhau giữa mã hợp lệ với mã đúng yêu cầu

Một chương trình có thể được trình thông dịch chấp nhận, chạy hết mà không báo lỗi và vẫn **cho kết quả sai**. Ví dụ, đề bài yêu cầu “học viên đạt từ 60 điểm trở lên thì qua môn”, nhưng lập trình viên viết `score > 60`. Đoạn mã này hoàn toàn hợp lệ theo cú pháp Python; giá trị 60 lại bị đánh trượt, trái với quy tắc nghiệp vụ.

Để hiểu điều đó, cần phân biệt **cú pháp** (*syntax*) và **ngữ nghĩa** (*semantics*) của ngôn ngữ lập trình, rồi so cả hai với **đặc tả bài toán** (*specification*). Cú pháp trả lời “mã nguồn có được viết theo những quy tắc của ngôn ngữ không?”. Ngữ nghĩa trả lời “khi thực hiện, các cấu trúc đó có ý nghĩa và hành vi gì?”. Đặc tả trả lời “hành vi nào mới là điều người dùng thực sự cần?”.

Bài này thuộc chương **Ngôn ngữ lập trình** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Những phân biệt trên là nền tảng để học tư duy tính toán, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp, đồng thời giúp đọc đúng những gì chương trình thực sự làm khi giao tiếp với hệ điều hành, mạng, cơ sở dữ liệu và người dùng.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích sự khác nhau giữa **ký hiệu/token, cú pháp, quy tắc kiểu, ngữ nghĩa thực thi và đặc tả yêu cầu**.
2. Nhận ra mã sai cú pháp, mã hợp cú pháp nhưng gây lỗi lúc chạy, mã chạy xong nhưng trả kết quả sai.
3. Phân tích ý nghĩa biểu thức, câu lệnh, biến, phép gán, điều kiện, vòng lặp và lời gọi hàm theo một mô hình trạng thái đơn giản.
4. Phân biệt **kiểu dữ liệu**, **giá trị**, **đồng nhất đối tượng**, **bằng nhau về giá trị** và **tác dụng phụ**.
5. Chuyển yêu cầu bằng lời thành **tiền điều kiện, hậu điều kiện, bất biến** và các trường hợp biên.
6. Phát hiện lỗi logic qua ví dụ phản chứng, kiểm thử đơn vị, kiểm thử tính chất và đối chiếu với đặc tả.
7. Giải thích vì sao kiểm tra cú pháp, bộ kiểm tra kiểu, chạy thử và kiểm thử đều **không thay thế hoàn toàn** chứng minh tính đúng.
8. Nêu những khác biệt giữa “mã đúng” và “mã đủ dùng” về hiệu năng, bảo mật, tính ổn định và tương thích môi trường.

## 1. Bốn lớp cần tách khi nói “đoạn mã này đúng”

Từ một tệp mã nguồn tới một chức năng hoạt động, có thể hình dung nhiều lớp:

~~~mermaid
flowchart TD
    A["Mã nguồn: ký tự"] --> B["Phân tích từ vựng và cú pháp"]
    B --> C{"Hợp cú pháp?"}
    C -- "Không" --> X["Lỗi cú pháp"]
    C -- "Có" --> D["Kiểm tra tên, kiểu, ràng buộc ngôn ngữ"]
    D --> E["Thực thi trong môi trường cụ thể"]
    E --> F{"Chạy xong theo trường hợp này?"}
    F -- "Không" --> G["Ngoại lệ, lỗi runtime, treo, hết tài nguyên"]
    F -- "Có" --> H["So đầu ra và tác dụng với đặc tả"]
    H --> I{"Thỏa yêu cầu?"}
    I -- "Không" --> J["Lỗi logic / sai hợp đồng"]
    I -- "Có" --> K["Kiểm tra thêm yêu cầu phi chức năng"]
~~~

Sơ đồ là **mô hình tư duy**, không phải thứ tự bắt buộc của mọi công cụ. Một ngôn ngữ có thể kiểm tra kiểu khi biên dịch, ngôn ngữ khác kiểm tra nhiều lỗi khi chạy; một số phép kiểm tra diễn ra theo nhiều giai đoạn.

| Lớp | Câu hỏi | Ví dụ lỗi |
| --- | --- | --- |
| **Cú pháp** | Mã nguồn có theo ngữ pháp ngôn ngữ? | Thiếu dấu `:` sau `if` trong Python |
| **Ngữ nghĩa/kiểu ngôn ngữ** | Tên, kiểu và phép toán được hiểu thế nào? | Gọi biến chưa được định nghĩa |
| **Hành vi thực thi** | Chương trình làm gì với dữ liệu, trạng thái và môi trường? | Chia cho 0, vòng lặp không dừng |
| **Đặc tả nghiệp vụ** | Kết quả có đúng việc cần giải quyết? | Dùng `>` thay vì `>=` |
| **Yêu cầu phi chức năng** | Chạy đủ nhanh, an toàn, tiết kiệm bộ nhớ, tin cậy? | O(n²) trên hàng triệu bản ghi, lộ dữ liệu |

**Thông điệp cốt lõi:** cú pháp đúng là **điều kiện cần** để mã được xử lý như chương trình theo ngôn ngữ đã chọn, nhưng **không đủ** để kết luận chương trình đúng yêu cầu.

## 2. Từ ký tự tới token và cấu trúc cú pháp

Mã nguồn là một dãy ký tự. Bộ phân tích của ngôn ngữ thường đi qua những khái niệm:

1. **Ký tự và cách mã hóa**: tệp được đọc/giải mã thành văn bản.
2. **Token**: tên biến, số, từ khóa, toán tử, dấu phân cách, chuỗi.
3. **Cấu trúc ngữ pháp**: tổ hợp token có tạo thành biểu thức/câu lệnh hợp lệ không?
4. **Cây cú pháp**: cấu trúc mà trình biên dịch hoặc trình thông dịch dùng để xử lý.

Ví dụ:

~~~python
total = price * quantity + shipping
~~~

Có thể nhận ra các token `total`, `=`, `price`, `*`, `quantity`, `+`, `shipping`. Nhưng một chuỗi token bất kỳ chưa chắc ghép thành câu lệnh hợp lệ.

### 2.1. Ngữ pháp quy định hình dạng, chưa quy định mục tiêu bài toán

Một quy tắc minh họa đơn giản, **không phải toàn bộ ngữ pháp Python**:

~~~text
assignment := NAME "=" expression
expression := term (("+" | "-") term)*
term       := factor (("*" | "/") factor)*
factor     := NUMBER | NAME | "(" expression ")"
~~~

Quy tắc này giúp giải thích vì sao phép nhân có cấu trúc ưu tiên hơn phép cộng trong những biểu thức quen thuộc:

~~~python
result_a = 2 + 3 * 4   # 14
result_b = (2 + 3) * 4 # 20
~~~

Hai biểu thức đều hợp cú pháp, nhưng **cây cú pháp khác nhau** dẫn đến **nghĩa tính toán khác nhau**.

### 2.2. Cú pháp thường gồm cả xuống dòng hoặc thụt lề

Python dùng thụt lề để nhận biết khối lệnh:

~~~python
if score >= 60:
    print("Qua môn")
else:
    print("Chưa qua môn")
~~~

Ví dụ sai:

~~~python
# Sai cú pháp Python: thiếu dấu ':' sau điều kiện.
if score >= 60
    print("Qua môn")
~~~

Bộ phân tích cú pháp có thể báo `SyntaxError` trước khi logic chương trình được thực hiện. Nếu thụt lề không nhất quán, cũng có thể gặp `IndentationError`.

**Lưu ý:** mỗi ngôn ngữ có ngữ pháp riêng. Ngoặc nhọn và dấu chấm phẩy hợp lệ trong ngữ cảnh của một số ngôn ngữ khác nhưng không thể bê nguyên cách viết đó sang Python.

## 3. Cú pháp hợp lệ, ngữ nghĩa ngôn ngữ và đặc tả là ba chuyện khác

Xem các ví dụ Python:

~~~python
# A. Sai cú pháp: không thể phân tích thành câu lệnh Python hợp lệ.
# if x > 0 print(x)

# B. Hợp cú pháp nhưng gặp lỗi khi chạy tới đây.
x = 0
# print(10 / x)           # ZeroDivisionError

# C. Hợp cú pháp, có thể chạy thành công, nhưng sai yêu cầu.
def passed_wrong(score: int) -> bool:
    return score > 60      # Đề bài: từ 60 trở lên.

# D. Đáp ứng quy tắc ngưỡng với đầu vào điểm đã hợp lệ.
def passed_threshold(score: int) -> bool:
    return score >= 60
~~~

Ví dụ C thường **nguy hiểm hơn lỗi cú pháp**: chương trình không phát cảnh báo, và phần lớn trường hợp thử như 70, 80, 90 có thể vẫn trả kết quả đúng. Chỉ tại **biên 60** mới xuất hiện sai khác.

### 3.1. Ma trận nhận diện

| Đoạn mã/trường hợp | Hợp cú pháp? | Thực thi thành công trong trường hợp đó? | Đúng yêu cầu? |
| --- | :---: | :---: | :---: |
| Thiếu `:` sau `if` | Không | Không chạy theo cách mong đợi | Không thể đánh giá như một chương trình hợp lệ |
| `10 / 0` | Có | Không, ném `ZeroDivisionError` | Không nếu hợp đồng yêu cầu trả giá trị bình thường |
| `score > 60` với `score=60` | Có | Có | **Không** theo đề “từ 60” |
| `score >= 60` với điểm hợp lệ | Có | Có | Có cho quy tắc ngưỡng đơn giản |
| `score >= 60` với `score="60"` | Có | Không, phép so sánh string–int lỗi trong Python 3 | Chưa đáp ứng hợp đồng đầu vào tùy ý |

Phát biểu “đúng yêu cầu” phải kèm **phạm vi đầu vào và hậu điều kiện**. Hàm D không có chức năng xác thực kiểu hoặc miền điểm; nó chỉ đúng với phần yêu cầu đã nêu khi đầu vào được bảo đảm hợp lệ.

## 4. Ngữ nghĩa nghĩa là gì?

**Ngữ nghĩa của ngôn ngữ lập trình** mô tả cách một biểu thức hoặc câu lệnh được hiểu và thực hiện trong một mô hình.

Ví dụ, với Python:

- `x = 5`: gán/buộc tên `x` tới một giá trị đối tượng.
- `x + 1`: tính phép cộng theo quy tắc của kiểu dữ liệu.
- `if condition: ...`: quyết định nhánh theo giá trị chân lý của điều kiện.
- `while condition: ...`: lặp khi điều kiện còn đúng và đánh giá lại sau mỗi lượt.
- `return value`: kết thúc lời gọi hàm hiện tại với giá trị trả về.
- `raise Error(...)`: phát ngoại lệ và chuyển điều khiển theo cơ chế xử lý ngoại lệ.

### 4.1. Ngữ nghĩa không chỉ là “kết quả được in ra”

Một chương trình có thể:

- Trả giá trị.
- Thay đổi danh sách được truyền vào.
- Ghi tệp.
- Gửi yêu cầu mạng.
- Thay đổi hàng trong cơ sở dữ liệu.
- Ném ngoại lệ.
- Không kết thúc.

Tất cả đều là **hành vi quan sát được** và có thể quan trọng với đặc tả.

~~~python
def append_item(items: list[int], value: int) -> None:
    items.append(value)


data = [1, 2]
result = append_item(data, 3)

assert data == [1, 2, 3]  # Danh sách bị thay đổi.
assert result is None     # Không trả danh sách mới.
~~~

Nếu yêu cầu là “trả một danh sách mới và không sửa đầu vào”, đoạn mã này **sai yêu cầu** dù chạy thành công. Khi đánh giá tính đúng, cần xét **giá trị trả về và tác dụng phụ**.

### 4.2. Ba cách thường dùng để mô tả ngữ nghĩa

| Cách tiếp cận | Ý tưởng | Câu hỏi phù hợp |
| --- | --- | --- |
| **Ngữ nghĩa thao tác** (*operational semantics*) | Chương trình biến đổi trạng thái qua các bước | “Sau lệnh này, biến và bộ nhớ đổi ra sao?” |
| **Ngữ nghĩa biểu thị** (*denotational semantics*) | Gán cho chương trình một đối tượng/ánh xạ toán học | “Chương trình này tính hàm nào?” |
| **Ngữ nghĩa tiên đề** (*axiomatic semantics*) | Dùng tiền điều kiện, hậu điều kiện và lập luận logic | “Nếu đầu vào thỏa P, sau khi chạy có bảo đảm Q?” |

Đối với người mới, ta có thể bắt đầu bằng **lần vết trạng thái**, sau đó chuyển sang **hợp đồng hàm** và **bất biến** để lập luận tổng quát.

## 5. Lần vết trạng thái: mã nguồn mô tả phép biến đổi nào?

Xem:

~~~python
x = 2
y = x + 3
x = y * 2
print(x, y)
~~~

Một cách lần vết:

| Bước | Câu lệnh vừa chạy | `x` | `y` | Ghi chú |
| ---: | --- | ---: | ---: | --- |
| 0 | Chưa chạy | — | — | Chưa có binding trong phạm vi minh họa |
| 1 | `x = 2` | 2 | — | Buộc x tới 2 |
| 2 | `y = x + 3` | 2 | 5 | Đánh giá x trước khi gán y |
| 3 | `x = y * 2` | 10 | 5 | Tên x được gán lại |
| 4 | `print(x, y)` | 10 | 5 | In `10 5` |

Một lỗi khi đọc mã là **hiểu phép gán như phương trình toán học bất biến**. Trong đại số, `x = x + 1` là phương trình vô nghiệm với số thực. Trong lập trình, `x += 1` thường có nghĩa **đọc giá trị x hiện tại, cộng 1, rồi cập nhật x** theo quy tắc của ngôn ngữ.

### 5.1. Giá trị và biến không phải cùng khái niệm

Trong Python, tên thường **tham chiếu tới đối tượng**, không phải ô chứa số theo cách mô tả vật lý đơn giản. Với đối tượng bất biến như `int`, phép gán `x = x + 1` ràng buộc tên x tới một số nguyên mới hoặc giá trị tương ứng. Với đối tượng có thể thay đổi như `list`, một phép thao tác trên đối tượng có thể tác động tới nhiều tên đang tham chiếu cùng nó.

Ngữ nghĩa chính xác của phép toán còn phụ thuộc kiểu dữ liệu và cách ngôn ngữ định nghĩa toán tử đó.

## 6. Thứ tự đánh giá và dấu ngoặc có thể đổi nghĩa

~~~python
a = 10 - 3 - 2       # 5: phép trừ kết hợp trái.
b = 10 - (3 - 2)     # 9
c = 2 + 3 * 4        # 14
d = (2 + 3) * 4      # 20
~~~

Tất cả đều hợp cú pháp. **Quy tắc ưu tiên toán tử**, **tính kết hợp** và **thứ tự đánh giá** giúp xác định kết quả.

### 6.1. Chia lấy phần nguyên và chia thực

~~~python
assert 7 / 2 == 3.5
assert 7 // 2 == 3
assert -7 // 2 == -4  # Python làm tròn xuống âm vô cực.
~~~

Nếu yêu cầu “chia thành các nhóm không quá 2 người”, dùng `n // 2` cho n lẻ sẽ **thiếu một nhóm**. Đề bài này cần số nhóm là \(\lceil n/2 \rceil\), có thể tính với n nguyên không âm:

~~~python
def groups_needed(n: int, group_size: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")
    if type(group_size) is not int or group_size <= 0:
        raise ValueError("group_size phải là số nguyên dương")
    return (n + group_size - 1) // group_size


assert groups_needed(7, 2) == 4
assert groups_needed(8, 2) == 4
assert groups_needed(0, 2) == 0
~~~

Cú pháp của `//` không cho biết liệu nó có phù hợp với **mục tiêu làm tròn** của người dùng hay không.

### 6.2. Logic ngắn mạch (*short-circuit*)

~~~python
def valid_ratio(numerator: float, denominator: float) -> bool:
    return denominator != 0 and numerator / denominator > 0.5


assert valid_ratio(3, 4) is True
assert valid_ratio(1, 0) is False
~~~

Trong Python, `and` đánh giá vế trái trước; nếu vế trái là falsy thì không đánh giá vế phải. Nhờ đó khi mẫu số bằng 0, phép chia không xảy ra.

**Lưu ý:** `and` và `or` trong Python trả về **một trong các toán hạng**, không nhất thiết trả kiểu `bool`. Trong hàm trên, các toán hạng đều là kết quả so sánh Boolean nên kết quả là Boolean.

## 7. Kiểu dữ liệu ảnh hưởng ngữ nghĩa của cùng một toán tử

~~~python
assert 2 + 3 == 5
assert "2" + "3" == "23"
assert [2] + [3] == [2, 3]
~~~

Toán tử `+` có các hành vi khác nhau theo kiểu toán hạng. Cũng không phải mọi cặp kiểu đều có phép cộng hợp lệ:

~~~python
# Python 3: hợp cú pháp nhưng gây TypeError khi thực thi.
# result = "2" + 3
~~~

### 7.1. Kiểm tra kiểu tĩnh và động

**Kiểm tra kiểu tĩnh** (*static type checking*) xét các ràng buộc kiểu trước khi chạy chương trình, theo quy tắc của ngôn ngữ và công cụ. **Kiểm tra kiểu động** (*dynamic type checking*) xác định tính hợp lệ của thao tác với những giá trị thực tại thời điểm chạy.

Python có cơ chế kiểu động; các **type hint** có ích cho tài liệu, IDE và các công cụ như mypy/Pyright nhưng **thông thường không được Python tự ép thực thi ở ranh giới gọi hàm**.

~~~python
def double(value: int) -> int:
    return value * 2


assert double(3) == 6
assert double("ha") == "haha"  # Python vẫn có thể chạy.
~~~

Đoạn gọi với chuỗi **vi phạm ý định kiểu của hàm**, nhưng không nhất thiết bị Python chặn khi chạy; toán tử nhân chuỗi với số nguyên vẫn có ngữ nghĩa hợp lệ.

Một bộ kiểm tra kiểu tĩnh có thể cảnh báo lời gọi ấy nếu biết kiểu đối số. **Kiểu tĩnh giúp loại một lớp lỗi**, nhưng không chứng minh kết quả đúng về nghiệp vụ.

### 7.2. Mã well-typed vẫn có thể sai yêu cầu

~~~python
def calculate_discount(price: int) -> int:
    return price + 10  # Sai nếu đặc tả là giảm giá 10 đơn vị.
~~~

Kiểu đầu vào và đầu ra đều là `int`; không có gì trong type hint buộc phép toán phải là `-` thay vì `+`.

### 7.3. Boolean là trường hợp cần lưu ý ở Python

~~~python
assert isinstance(True, int) is True
assert (type(True) is int) is False
~~~

Trong Python, `bool` là lớp con của `int`. Nếu hợp đồng yêu cầu **điểm là số nguyên thực sự, không nhận true/false**, cần kiểm tra phù hợp:

~~~python
def validate_score(score: object) -> int:
    if type(score) is not int:
        raise TypeError("score phải là integer, không phải bool")
    if not 0 <= score <= 100:
        raise ValueError("score phải nằm trong [0, 100]")
    return score
~~~

Một mô hình kiểu tốt giúp kiểm tra cấu trúc dữ liệu, nhưng cần bổ sung **miền giá trị** và **quy tắc nghiệp vụ**.

## 8. Bằng nhau về giá trị, đồng nhất đối tượng và dữ liệu có thể thay đổi

Python phân biệt:

- `a == b`: hai giá trị được xem là bằng nhau theo định nghĩa của kiểu.
- `a is b`: hai tên có đang trỏ tới **cùng một đối tượng** không?

~~~python
a = [1, 2]
b = [1, 2]
c = a

assert a == b
assert a is not b
assert a is c

c.append(3)
assert a == [1, 2, 3]
assert b == [1, 2]
~~~

Việc hai danh sách có nội dung bằng nhau không có nghĩa chúng là cùng một đối tượng. Nếu một hàm vô tình sửa danh sách được tham chiếu bởi nhiều nơi, chương trình có thể gây ra **tác dụng phụ không mong muốn**.

### 8.1. Bẫy đối số mặc định có thể thay đổi

~~~python
# Sai khi muốn mỗi lần gọi có danh sách riêng:
def add_wrong(item, bucket=[]):
    bucket.append(item)
    return bucket
~~~

Danh sách mặc định được tạo **khi định nghĩa hàm**, không tạo lại mỗi lần gọi. Vì thế những lời gọi không truyền `bucket` có thể chia sẻ cùng danh sách.

Cách viết rõ ràng:

~~~python
def add_item(item, bucket=None):
    if bucket is None:
        bucket = []
    bucket.append(item)
    return bucket


assert add_item(1) == [1]
assert add_item(2) == [2]
~~~

Cả hai cách đều **hợp cú pháp**. Chỉ cách thứ hai đáp ứng đặc tả “mỗi lần gọi mặc định dùng danh sách mới”.

## 9. “Chạy không lỗi” không đồng nghĩa đúng giá trị trả về

Xét hai hàm:

~~~python
def average_wrong(numbers: list[int]) -> float:
    return sum(numbers) / (len(numbers) + 1)


def average_correct(numbers: list[int]) -> float:
    if not numbers:
        raise ValueError("Không tính trung bình danh sách rỗng")
    return sum(numbers) / len(numbers)
~~~

`average_wrong([4, 6])` trả \(10/3\), một con số hợp lệ và không tạo ngoại lệ, nhưng **trung bình cộng yêu cầu là 5**.

Hàm `average_correct` kiểm tra trường hợp rỗng trước khi chia. Nếu đặc tả muốn trả `None` cho danh sách rỗng thay vì ném lỗi, cần sửa hợp đồng và cách hiện thực tương ứng. **Không có quy tắc trả lỗi phổ quát cho mọi nghiệp vụ.**

### 9.1. Đầu ra có thể sai dù mọi phép tính từng bước đều hợp lệ

~~~python
def total_price_wrong(unit_price: int, quantity: int) -> int:
    return unit_price + quantity
~~~

Toán tử `+` được dùng hoàn toàn hợp lệ trên hai số nguyên, nhưng nếu yêu cầu “tổng tiền = đơn giá × số lượng”, công thức đúng phải dùng phép nhân.

Lỗi ở đây **không thuộc cú pháp của ngôn ngữ**; nó thuộc về **ánh xạ từ mô tả bài toán sang thuật toán**.

## 10. Viết đặc tả đủ rõ trước khi lập trình

Để kiểm tra đúng/sai, trước hết phải biết **thế nào là đúng**. Một đặc tả tốt thường trả lời:

1. **Dữ liệu vào là gì?** Kiểu, đơn vị, miền giá trị, trường bắt buộc/tùy chọn.
2. **Dữ liệu ra là gì?** Kiểu, ý nghĩa và cách biểu diễn kết quả.
3. **Quan hệ vào–ra nào phải đúng?** Công thức, điều kiện biên, thứ tự.
4. **Lỗi xử lý ra sao?** Ngoại lệ, giá trị báo lỗi, mã HTTP, log.
5. **Có được thay đổi trạng thái không?** Sửa input, ghi DB, phát sự kiện.
6. **Có giới hạn tài nguyên không?** Thời gian, RAM, kích thước payload.
7. **Có yêu cầu an toàn hoặc quyền truy cập không?**

### 10.1. Tiền điều kiện và hậu điều kiện

Ví dụ yêu cầu tính điểm đạt:

**Tiền điều kiện (P):**

- `score` là số nguyên (không phải Boolean).
- `0 <= score <= 100`.
- Ngưỡng đạt cố định 60 cho ví dụ này.

**Hậu điều kiện (Q):**

- Kết quả là `bool`.
- Kết quả `True` **khi và chỉ khi** `score >= 60`.
- Hàm không thay đổi trạng thái bên ngoài.

### 10.2. Đừng suy đặc tả từ mã đang có lỗi

Nếu code dùng `score > 60`, không thể lấy code làm “nguồn chân lý” rồi tuyên bố “60 không đỗ”. Cần một tài liệu/tiêu chí chấp nhận hoặc quyết định nghiệp vụ có thẩm quyền để xác định **ngưỡng 60 có bao gồm hay không**.

Khi đề bài bằng lời mơ hồ như “điểm trên 60 là đạt” khác với “từ 60 trở lên là đạt”, phải làm rõ nghĩa trước khi chọn toán tử. Hai câu đó có thể dẫn tới **hai đặc tả khác nhau**.

## 11. Ví dụ xuyên suốt: hàm xét qua môn có hợp đồng

Trong bài, ta chọn quy tắc minh họa:

- Điểm là **số nguyên từ 0 đến 100**, không nhận `bool`.
- Đạt nếu và chỉ nếu `score >= 60`.
- Hàm chỉ kiểm tra điểm, **không** quyết định học viên có đủ điều kiện dự thi, nộp bài đúng hạn hay các quy định đào tạo khác.
- Điểm không hợp lệ phải báo lỗi, **không** tự động chuyển thành 0.

### 11.1. Hiện thực phù hợp với đặc tả

~~~python
def passed_course(score: int) -> bool:
    if type(score) is not int:
        raise TypeError("score phải là số nguyên, không nhận bool")
    if not 0 <= score <= 100:
        raise ValueError("score phải nằm trong [0, 100]")
    return score >= 60


assert passed_course(0) is False
assert passed_course(59) is False
assert passed_course(60) is True
assert passed_course(61) is True
assert passed_course(100) is True
~~~

### 11.2. Ba loại “đúng” đối với hàm trên

| Mức | Điều gì được bảo đảm? | Điều gì **chưa** được bảo đảm? |
| --- | --- | --- |
| Hợp cú pháp | Trình phân tích Python đọc được định nghĩa | Không nói gì về công thức đạt |
| Hợp đồng kiểu/miền | Hàm tự từ chối kiểu hoặc điểm ngoài miền | Chưa kiểm tra các quy tắc học vụ khác |
| Đúng quy tắc ngưỡng | Với điểm hợp lệ, trả `True` iff điểm ≥ 60 | Chưa chứng minh tính đúng của cả hệ thống |

Một hàm đơn giản, đúng quy tắc ngưỡng, vẫn có thể bị **dùng sai ngữ cảnh** nếu hệ thống bỏ qua những điều kiện nghiệp vụ khác như học viên chưa hoàn thành học phần bắt buộc.

### 11.3. Xử lý lỗi có thuộc đầu ra không?

Có. Nếu hợp đồng nêu “điểm ngoài [0, 100] phải bị từ chối”, ném `ValueError` là một hành vi có thể phù hợp. Nếu API công khai yêu cầu trả JSON lỗi với mã `INVALID_SCORE`, một lớp ranh giới có thể **chuyển ngoại lệ thành phản hồi hợp đồng**.

Không nên dùng `except Exception: return False` cho mọi lỗi: cách đó có thể che cả lỗi lập trình hoặc lỗi hệ thống thành kết luận “trượt”, làm sai dữ liệu nghiệp vụ.

## 12. Phản ví dụ và kiểm thử trường hợp biên

Để chứng minh một hiện thực **sai**, thường chỉ cần **một đầu vào hợp lệ** mà kết quả trái đặc tả. Đầu vào ấy gọi là *phản ví dụ*.

Với hàm sai `score > 60`, phản ví dụ là `score=60`.

~~~python
def passed_wrong(score: int) -> bool:
    return score > 60


assert passed_wrong(70) is True    # Vẫn trùng với yêu cầu.
assert passed_wrong(60) is False   # Trái với yêu cầu.
~~~

### 12.1. Kiểm thử theo lớp tương đương

Ta chia miền đầu vào thành những nhóm có hành vi mong đợi tương tự:

| Lớp đầu vào | Ví dụ | Kỳ vọng |
| --- | --- | --- |
| Điểm hợp lệ dưới ngưỡng | 0, 30, 59 | `False` |
| Đúng ngưỡng | 60 | `True` |
| Trên ngưỡng | 61, 85, 100 | `True` |
| Điểm âm | -1 | `ValueError` |
| Vượt 100 | 101 | `ValueError` |
| Sai kiểu số nguyên | `"60"`, `60.0`, `True`, `None` | `TypeError` |

### 12.2. Kiểm thử sát biên (*boundary-value analysis*)

Với điều kiện `score >= 60`, ba giá trị **59, 60, 61** có giá trị đặc biệt: chúng phân biệt `>` với `>=` và phát hiện một số lỗi *off-by-one*.

Tương tự, với giới hạn 0..100, nên thử -1, 0, 1 và 99, 100, 101. Những điểm biên thường có xác suất bộc lộ lỗi cao hơn việc chỉ thử 50 hoặc 80.

### 12.3. Kiểm thử lỗi theo hợp đồng

~~~python
def expect_error(exc_type, value):
    try:
        passed_course(value)
    except exc_type:
        return
    raise AssertionError(
        f"Thiếu ngoại lệ {exc_type.__name__} cho {value!r}"
    )


expect_error(ValueError, -1)
expect_error(ValueError, 101)
expect_error(TypeError, "60")
expect_error(TypeError, 60.0)
expect_error(TypeError, True)
expect_error(TypeError, None)
~~~

Các đoạn `assert` trong bài là **mã minh họa để học viên tự thực hành**, không phải báo cáo rằng đã chạy kiểm thử trong dự án.

## 13. Kiểm thử nhiều trường hợp không tương đương với chứng minh tổng quát

Giả sử hàm có vô số đầu vào (như danh sách số nguyên tùy độ dài). Dù kiểm thử một triệu danh sách, vẫn có thể tồn tại danh sách **chưa được thử** làm chương trình trả sai.

Cần phân biệt:

- **Ví dụ kiểm thử**: minh họa hành vi trên tập đầu vào cụ thể.
- **Kiểm thử tính chất**: tạo nhiều đầu vào và kiểm tra một quy luật chung.
- **Kiểm thử vi sai**: so với một triển khai tham chiếu độc lập.
- **Chứng minh**: lập luận rằng điều kiện đúng cho **mọi đầu vào thuộc miền đã định**, theo giả định mô hình.

### 13.1. Kiểm thử theo tính chất

Ví dụ với danh sách số nguyên, nếu hàm `sum_list` được thiết kế để tính tổng:

\[
\operatorname{sum\_list}(a \mathbin{+\!\!+} b)
=\operatorname{sum\_list}(a)+\operatorname{sum\_list}(b),
\]

trong đó \(\mathbin{+\!\!+}\) ký hiệu **nối danh sách**, không phải cộng từng phần tử. Đây là **tính chất tuyến tính theo phép nối danh sách** trong toán học số nguyên.

~~~python
def sum_list(values: list[int]) -> int:
    total = 0
    for value in values:
        total += value
    return total


assert sum_list([]) == 0
assert sum_list([1, 2] + [3, 4]) == (
    sum_list([1, 2]) + sum_list([3, 4])
)
~~~

Một bộ sinh dữ liệu có thể tự động thử nhiều cặp danh sách. Nhưng việc mọi ca đã thử vượt qua kiểm thử **chưa chứng minh được** hàm đúng cho mọi danh sách.

### 13.2. Oracle: lấy đâu làm chuẩn đúng?

Muốn phát hiện lỗi, kiểm thử phải có **kết quả kỳ vọng độc lập**. Nếu test tính expected bằng cách gọi chính hàm đang test, kiểm thử không có sức phát hiện sai công thức.

Nguồn chuẩn có thể là:

- Ví dụ tính tay từ đặc tả.
- Một thuật toán tham chiếu đơn giản, đã được kiểm tra độc lập.
- Bất biến hoặc tính chất toán học.
- Hợp đồng nghiệp vụ được chấp thuận.

Trong nhiều bài toán khó, **xác định oracle đúng** cũng là một nhiệm vụ thiết kế quan trọng.

## 14. Lập luận bằng tiền điều kiện, hậu điều kiện và bất biến

Một cách diễn đạt phổ biến là **bộ ba Hoare**:

\[
\{P\}\ C\ \{Q\}.
\]

- \(P\): tiền điều kiện.
- \(C\): câu lệnh hoặc chương trình.
- \(Q\): hậu điều kiện được bảo đảm **nếu C kết thúc bình thường** từ một trạng thái thỏa P (cách hiểu của tính đúng bộ phận).

Nếu còn chứng minh **chương trình kết thúc** trên mọi đầu vào trong miền P, ta có thể đạt **tính đúng toàn phần** (*total correctness*) đối với hợp đồng ấy.

### 14.1. Ví dụ bất biến của vòng lặp tính tổng

~~~python
def sum_prefix(values: list[int]) -> int:
    total = 0
    index = 0
    while index < len(values):
        total += values[index]
        index += 1
    return total
~~~

Bất biến sau mỗi lượt kiểm tra điều kiện:

\[
0\le index\le n
\quad\text{và}\quad
total=\sum_{j=0}^{index-1}values[j],
\]

với \(n=\operatorname{len}(values)\) và tổng của dãy rỗng bằng 0.

**Khởi tạo:** `index=0`, `total=0`; tổng của 0 phần tử đầu là 0.

**Duy trì:** nếu `index<n`, vòng lặp cộng phần tử thứ `index` rồi tăng chỉ số lên 1. Vì thế tổng đang lưu vẫn bằng tổng của số phần tử đầu tương ứng với chỉ số mới.

**Kết thúc:** điều kiện `index<n` sai. Kết hợp bất biến `index<=n` suy ra `index=n`; do đó tổng đúng bằng tổng của mọi phần tử.

**Dừng:** mỗi lần lặp `index` tăng đúng 1, được chặn trên bởi n. Với n hữu hạn và không thay đổi trong lúc lặp, số vòng không vượt n.

Chứng minh này giả định phần tử có thể cộng theo nghĩa toán học mong muốn, không phát ngoại lệ hoặc tràn số gây sai khác; nếu dùng kiểu số dấu chấm động, quy luật tính tổng còn chịu sai số làm tròn.

## 15. Ngữ nghĩa điều khiển: nhánh, vòng lặp và thứ tự

Một thuật toán không chỉ xác định *làm gì*, mà còn xác định **khi nào** thực hiện từng bước.

### 15.1. `if` độc lập và `elif` không tương đương

~~~python
def classify_v1(score: int) -> str:
    result = "Chưa đạt"
    if score >= 60:
        result = "Đạt"
    if score >= 90:
        result = "Xuất sắc"
    return result


def classify_v2(score: int) -> str:
    if score >= 90:
        return "Xuất sắc"
    elif score >= 60:
        return "Đạt"
    return "Chưa đạt"
~~~

Hai hàm có thể trả cùng kết quả trong các trường hợp chuẩn, nhưng thứ tự điều kiện và chính sách gán rất quan trọng. Nếu đổi nhánh `if score >= 60` lên trước trong chuỗi `if/elif` và trả ngay, học viên điểm 95 sẽ bị phân loại **“Đạt”** thay vì “Xuất sắc”.

### 15.2. Vòng lặp sai điều kiện dừng

~~~python
def find_first(values: list[int], target: int) -> int | None:
    for index, value in enumerate(values):
        if value == target:
            return index
    return None
~~~

Đặc tả: trả **vị trí đầu tiên** hoặc `None` nếu không tồn tại. Một phiên bản lưu vị trí mỗi lần gặp target nhưng không dừng sẽ trả **vị trí cuối cùng**. Nó vẫn hợp cú pháp, vẫn chạy và vẫn trả một chỉ số hợp lệ, nhưng sai chữ **“đầu tiên”**.

### 15.3. Thuật toán có thể không dừng

~~~python
# Hợp cú pháp, nhưng không có điều kiện kết thúc:
# while True:
#     pass
~~~

Đoạn mã trên không vi phạm ngữ pháp Python. Nếu đặc tả là “trả kết quả trong thời gian hữu hạn”, vòng lặp vô hạn **không đáp ứng**, dù không nhất thiết ném ngoại lệ.

## 16. Tác dụng phụ, trạng thái và thứ tự quan sát

Xét hai phiên bản:

~~~python
def sorted_copy(values: list[int]) -> list[int]:
    return sorted(values)


def sort_in_place(values: list[int]) -> None:
    values.sort()
~~~

Với `data=[3,1,2]`:

- `sorted_copy(data)` tạo và trả một danh sách mới đã sắp xếp; `data` vẫn giữ thứ tự cũ.
- `sort_in_place(data)` sửa **chính danh sách** và trả `None`.

Nếu yêu cầu “trả bản sao đã sắp nhưng không thay đổi dữ liệu gốc”, chỉ hàm đầu đáp ứng.

### 16.1. Thứ tự tác dụng phụ có thể làm đổi kết quả

~~~python
events = []
events.append("validate")
events.append("save")
events.append("notify")
~~~

Danh sách sự kiện trên có thể biểu diễn thứ tự mong muốn. Nếu gửi `notify` **trước khi lưu `save` thành công**, người nhận thông báo có thể thấy dữ liệu chưa tồn tại. Vì thế trong hệ thống nhiều thành phần, **ngữ nghĩa tác dụng phụ** bao gồm thời điểm, giao dịch, lỗi và khả năng phát lại.

### 16.2. Không được che lỗi bằng kết quả có vẻ hợp lệ

~~~python
# Sai nếu lỗi DB nghĩa là chưa thể xác minh bài đã lưu:
# try:
#     repository.save(record)
# except Exception:
#     return {"status": "saved"}
~~~

Đoạn mã có thể chạy bình thường và trả JSON đúng kiểu, nhưng **nói sai về trạng thái hệ thống**. Tính đúng không chỉ là phép tính số học; nó còn là **cam kết của đầu ra với tác dụng thực tế**.

## 17. Một hành vi có thể khác nhau giữa các ngôn ngữ

Cú pháp và ngữ nghĩa được quy định bởi **ngôn ngữ cụ thể**, không phải trực giác chung về lập trình.

| Chủ đề | Python | JavaScript | Điều phải kiểm tra |
| --- | --- | --- | --- |
| Cộng chuỗi và số | `"2" + 3` gây `TypeError` | `"2" + 3` tạo `"23"` | Quy tắc chuyển kiểu |
| Chia hai số nguyên | `5 / 2` → `2.5` | `5 / 2` → `2.5` với Number | Kiểu kết quả |
| Chia nguyên | `5 // 2` → `2` | Không có toán tử `//` chia nguyên | Phép toán tương đương |
| Danh sách/array rỗng trong điều kiện | `bool([])` là `False` | `Boolean([])` là `true` | Quy tắc truthiness |
| So sánh bằng nhau | `==` theo kiểu; `is` kiểm tra identity | `===` so sánh nghiêm ngặt hơn `==` trong nhiều trường hợp | Kiểu và ép kiểu |
| Kiểu số nguyên | `int` độ chính xác tùy bộ nhớ | `Number` là dạng số dấu chấm động; có `BigInt` riêng | Tràn số, độ chính xác |

Ví dụ JavaScript:

~~~javascript
console.log("2" + 3);          // "23"
console.log(5 / 2);            // 2.5
console.log(Boolean([]));      // true
console.log(0 === false);      // false
console.log(0 == false);       // true (ép kiểu)
~~~

Khi chuyển thuật toán từ ngôn ngữ này sang ngôn ngữ khác, không chỉ cần đổi **cú pháp**. Phải kiểm tra **quy tắc kiểu, thứ tự đánh giá, giá trị truthy/falsy, giới hạn số và tác dụng phụ**.

### 17.1. Phân biệt ngôn ngữ, phiên bản và môi trường

Một số hành vi được ngôn ngữ bảo đảm, số khác phụ thuộc phiên bản/runtime/thư viện. Ví dụ, Python 3 có những quy tắc khác Python 2; môi trường browser JavaScript khác môi trường Node.js về API hệ thống.

Vì vậy khi nêu “đoạn mã chạy được”, cần biết **ngôn ngữ và phiên bản**, thư viện và môi trường đích.

## 18. Biên dịch và thông dịch không quyết định mã có đúng hay không

Một trình biên dịch có thể:

- Phân tích cú pháp.
- Kiểm tra kiểu và nhiều quy tắc tĩnh.
- Tạo mã máy hoặc mã trung gian.
- Tối ưu chương trình theo những giả định và quy tắc ngữ nghĩa của ngôn ngữ.

Một trình thông dịch có thể đọc và thực thi chương trình theo nhiều cách, đôi khi cũng có giai đoạn biên dịch trung gian. Python thường biên dịch mã nguồn thành bytecode trước khi chạy trên máy ảo Python; JavaScript engine thường có nhiều tầng thông dịch/JIT.

**Không nên chia giản đơn “ngôn ngữ biên dịch là đúng, ngôn ngữ thông dịch là không kiểm tra”.** Hai cơ chế là cách thực hiện chương trình, không phải bảo đảm về việc công thức nghiệp vụ có chính xác.

### 18.1. Mã biên dịch thành công vẫn có thể sai

~~~c
/* Ví dụ C hợp cú pháp và biểu thức kiểu số nguyên hợp lệ.
   Nếu yêu cầu là "từ 60 trở lên", dấu > vẫn sai đặc tả. */
int passed(int score) {
    return score > 60;
}
~~~

Trình biên dịch không có cách tự suy ra yêu cầu “60 phải đỗ” nếu điều kiện ấy **không được mô tả** ở một hình thức mà công cụ có thể kiểm tra.

### 18.2. Lỗi runtime và hành vi không xác định

Một số ngôn ngữ, như C/C++, có khái niệm **undefined behavior** đối với những thao tác nhất định ngoài quy tắc hợp lệ của ngôn ngữ (ví dụ truy cập bộ nhớ vượt phạm vi cho phép). Chương trình có thể có mã nguồn hợp cú pháp và biên dịch được nhưng **không có hành vi được bảo đảm** khi thực hiện thao tác đó.

Trong ngôn ngữ khác, thao tác tương tự có thể bị chặn bằng ngoại lệ hoặc kiểm tra chỉ số. Không thể suy từ một lần chạy “không crash” rằng hành vi sai đó là an toàn.

## 19. Khi đi qua ranh giới đầu vào/đầu ra, ngữ nghĩa còn phụ thuộc biểu diễn

Một API có thể nhận:

~~~json
{
  "score": 60,
  "lesson_id": "intro-cs"
}
~~~

Trước khi tính toán cần phân biệt:

- **Byte** trên mạng (ví dụ UTF-8).
- **Văn bản JSON** được giải mã.
- **Giá trị dữ liệu** sau parse: object, số, chuỗi.
- **Quy tắc schema**: `score` phải là integer trong [0, 100], `lesson_id` đúng mẫu.
- **Quy tắc nghiệp vụ**: người học có được phép nhận điểm ấy không?

### 19.1. JSON parse thành công chưa bảo đảm đúng kiểu

~~~python
import json

payload = json.loads('{"score": "60"}')
assert type(payload["score"]) is str
~~~

Ngôn ngữ Python có thể xử lý chuỗi `"60"`, nhưng đặc tả “`score` phải là số nguyên trong JSON” đã bị vi phạm. Tự ép chuỗi thành số có thể che lỗi của client nếu hợp đồng không cho phép.

### 19.2. Những trường hợp dễ nhầm

| Đầu vào | Vấn đề | Quyết định cần có |
| --- | --- | --- |
| `"score": 60` | JSON number, Python thường thành int | Kiểm tra miền 0..100 |
| `"score": "60"` | Chuỗi thay vì số | Từ chối hay chuyển đổi theo hợp đồng? |
| `"score": true` | Boolean, trong Python có liên hệ với int | Không chấp nhận nếu đòi int thật |
| `"score": null` | Thiếu giá trị theo kiểu null | Có cho phép không? |
| Không có `score` | Trường vắng mặt | Bắt buộc hay có default? |
| `"score": 60.0` | JSON number, Python parser có thể thành float | Có cho phép số thực biểu diễn điểm nguyên không? |

Các trường hợp trên cho thấy **một giá trị nhìn giống nhau trên màn hình** chưa chắc có **kiểu và ngữ nghĩa giống nhau**.

## 20. Kết quả đúng về giá trị nhưng sai về hệ thống

Trong ứng dụng thực tế, đầu ra có thể phụ thuộc **trạng thái** và **tính nhất quán**. Ví dụ dịch vụ chuyển điểm thưởng giữa hai tài khoản:

1. Kiểm tra người gửi có đủ điểm.
2. Trừ điểm tài khoản A.
3. Cộng điểm tài khoản B.
4. Xác nhận giao dịch.

Nếu bước 2 thành công nhưng bước 3 thất bại mà hệ thống vẫn xác nhận “chuyển thành công”, chương trình **sai yêu cầu**, dù các phép cộng trừ đều đúng.

### 20.1. Giao dịch và bất biến

Một bất biến có thể là:

\[
\text{số điểm của A}+\text{số điểm của B}
=\text{tổng trước khi chuyển}
\]

nếu không có phí, thưởng bổ sung hay biến đổi khác. Cần cơ chế **giao dịch** hoặc quy trình bù trừ thích hợp để bảo đảm bất biến sau thao tác hoàn tất hay xử lý lỗi.

### 20.2. SQL có cú pháp hợp lệ vẫn có thể cập nhật nhầm dữ liệu

~~~sql
-- Cú pháp ví dụ hợp lệ với hệ quản trị hỗ trợ cách viết này,
-- nhưng câu lệnh có thể sửa mọi người dùng thay vì một người.
UPDATE users
SET active = FALSE;
~~~

Nếu yêu cầu chỉ vô hiệu hóa **một tài khoản**, thiếu `WHERE` là lỗi nghiêm trọng về đặc tả. Câu SQL có thể parse, execute và commit thành công mà hậu quả vẫn sai.

### 20.3. Ngữ nghĩa đồng thời

Hai worker cùng đọc `balance=10`, mỗi worker tính `balance+1` rồi ghi 11. Nếu không có bảo vệ đồng thời, kết quả cuối có thể là 11 thay vì 12. Mỗi luồng xử lý riêng lẻ có thể có cú pháp và phép tính đúng, nhưng hệ thống không đáp ứng hợp đồng “mỗi yêu cầu tăng đúng một lần”.

Cần phân tích **atomicity, isolation, khóa/giao dịch** hoặc thao tác nguyên tử phù hợp, không chỉ kiểm tra biểu thức `x+1`.

## 21. Đúng chức năng nhưng chưa đạt yêu cầu phi chức năng

Một chương trình có thể trả đúng kết quả trên mọi đầu vào được phép nhưng vẫn không phù hợp để đưa vào vận hành nếu:

- Quá chậm khi dữ liệu lớn.
- Dùng nhiều RAM hơn giới hạn.
- Không đáp ứng độ trễ thời gian thực.
- Có lỗ hổng bảo mật.
- Không chịu được lỗi mạng hoặc mất kết nối DB.
- Trả dữ liệu nội bộ hoặc bí mật cho người dùng không có quyền.

### 21.1. Cùng kết quả, khác độ phức tạp

~~~python
def has_duplicate_slow(values: list[int]) -> bool:
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            if values[i] == values[j]:
                return True
    return False


def has_duplicate_fast(values: list[int]) -> bool:
    seen = set()
    for value in values:
        if value in seen:
            return True
        seen.add(value)
    return False
~~~

Với danh sách các số nguyên có thể băm:

- Hai hàm đều trả lời “có ít nhất một phần tử trùng không?”.
- Hàm hai vòng lặp có trường hợp xấu nhất \(\Theta(n^2)\) phép so sánh và O(1) bộ nhớ phụ.
- Hàm dùng set có thời gian kỳ vọng O(n) theo mô hình hash phù hợp và dùng O(n) bộ nhớ phụ trong trường hợp xấu nhất về số khóa phân biệt.

**Đúng logic** không tự quyết định thuật toán nào phù hợp. Nếu RAM cực kỳ hạn chế và n nhỏ, phương án hai vòng lặp có thể hợp lý; nếu n lớn và có đủ RAM, set thường có lợi hơn.

### 21.2. Bảo mật là một phần của yêu cầu

Một đoạn mã tạo chuỗi SQL bằng cách nối trực tiếp dữ liệu từ người dùng có thể hoạt động với đầu vào thông thường nhưng dễ bị **SQL injection**. Cần dùng **truy vấn tham số hóa** theo driver, đồng thời kiểm tra quyền và dữ liệu:

~~~python
# Cú pháp placeholder "?" là ví dụ của sqlite3.
cursor.execute(
    "SELECT score FROM results WHERE learner_id = ?",
    (learner_id,),
)
~~~

Validation không thay thế tham số hóa hoặc phân quyền. Một câu truy vấn **đúng cú pháp và trả dữ liệu** vẫn sai yêu cầu bảo mật nếu người dùng đọc được điểm của người khác.

## 22. Một quy trình đánh giá mã có thể lặp lại

~~~mermaid
flowchart TD
    A["Đọc yêu cầu và ví dụ chấp nhận"] --> B["Viết tiền điều kiện / hậu điều kiện"]
    B --> C["Xác định trường hợp biên và phản ví dụ"]
    C --> D["Chọn thuật toán và cấu trúc dữ liệu"]
    D --> E["Viết mã hợp ngôn ngữ và kiểm tra kiểu"]
    E --> F["Lập luận bất biến / tính đúng"]
    F --> G["Kiểm thử đơn vị, tính chất, lỗi"]
    G --> H["Kiểm thử tích hợp và tác dụng phụ"]
    H --> I["Đo thời gian, bộ nhớ và bảo mật"]
    I --> J{"Đáp ứng đặc tả?"}
    J -- "Có" --> K["Ghi giả định, bàn giao và giám sát"]
    J -- "Không" --> C
~~~

**Bước 1 — Phát biểu yêu cầu bằng ví dụ và quy tắc.** Xác định “đạt” là `>= 60` hay `> 60`; định nghĩa dữ liệu nào không hợp lệ; các trường hợp lỗi phải xử lý ra sao.

**Bước 2 — Tách đầu vào/đầu ra.** Quy định loại dữ liệu, đơn vị, giới hạn, trạng thái, ngoại lệ và những tác dụng phụ được phép.

**Bước 3 — Kiểm tra cú pháp và kiểu.** Dùng parser, linter, bộ kiểm tra kiểu khi có; không coi “tool báo xanh” là giấy chứng nhận đúng nghiệp vụ.

**Bước 4 — Lập luận thuật toán.** Dùng bảng trạng thái, bất biến vòng lặp hoặc chứng minh theo trường hợp; khi không thể chứng minh toàn phần, ghi rõ phạm vi tin cậy.

**Bước 5 — Kiểm thử theo đặc tả.** Bao gồm giá trị biên, sai kiểu, dữ liệu rỗng, đầu vào bất lợi và kết quả/thay đổi trạng thái.

**Bước 6 — Xác thực với môi trường thật.** Kiểm tra hệ điều hành, DB, mạng, phiên bản thư viện, hiệu năng, an toàn và hành vi khi lỗi.

**Bước 7 — Ghi lại những điều đã/ chưa được chứng minh.** Tránh phát biểu “đảm bảo không lỗi” khi mới thử một vài ca; phân biệt bằng chứng và giả định.

## 23. Những sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| “Chạy được là đúng” | Chỉ cho thấy một đường thực thi không lỗi | So với đặc tả và trường hợp biên |
| “Không có SyntaxError nghĩa là kiểu đúng” | Lỗi kiểu có thể chỉ xuất hiện lúc chạy | Kiểm tra kiểu và dữ liệu |
| “Có type hint thì Python tự chặn mọi kiểu sai” | Type hint không mặc định là runtime validator | Dùng type checker hoặc validation ở ranh giới |
| “Kiểm thử vài ví dụ là chứng minh” | Không bao phủ mọi đầu vào | Tìm phản ví dụ, lập luận bất biến/tính đúng |
| “`>` và `>=` gần như giống nhau” | Khác ở điểm biên | Lấy đúng yêu cầu và test biên |
| “`==` luôn giống `is`” | Một cái so giá trị, một cái so identity | Chọn phép so sánh theo nghĩa |
| “Dùng `if value` kiểm tra trường bắt buộc” | 0/False có thể là giá trị hợp lệ | Kiểm tra hiện diện và kiểu |
| “Chỉ cần đúng giá trị trả về” | Tác dụng phụ có thể phá dữ liệu | Mô tả và test trạng thái |
| “Hàm có thể chạy vô hạn mà không lỗi là ổn” | Không đáp ứng yêu cầu kết thúc | Chứng minh biến tiến triển và điều kiện dừng |
| “Cùng cú pháp toán tử thì cùng nghĩa mọi ngôn ngữ” | Ép kiểu, chia, truthiness khác nhau | Xem đặc tả ngôn ngữ và phiên bản |
| “Chứng minh O(n) là chứng minh đúng kết quả” | Độ phức tạp và tính đúng là hai câu hỏi | Chứng minh cả hàm vào–ra và chi phí |
| “Trả 201 dù DB chưa lưu xong” | Phản hồi sai về tác dụng hệ thống | Gắn thành công với hậu điều kiện giao dịch |
| “Đọc được JSON thì dữ liệu an toàn” | Parse chưa kiểm tra quyền, schema, kích thước | Validate, authorize, giới hạn tài nguyên |
| “Có SQL chạy thành công thì chắc đúng” | Có thể cập nhật nhầm toàn bộ bảng | Ràng buộc phạm vi và test tác dụng |

## 24. Bài tập thực hành

### Bài 1 — Phân loại lỗi

Cho các tình huống:

1. Thiếu dấu `:` trong câu `if` Python.
2. `10/0` ném ngoại lệ.
3. Hàm tính tổng dùng phép trừ, nhưng chạy bình thường.
4. Hàm trả đúng số nhưng ghi đè tệp đầu vào.
5. Thuật toán đúng kết quả nhưng vượt giới hạn RAM.

Hãy phân loại lỗi theo **cú pháp, runtime, logic đặc tả, tác dụng phụ và yêu cầu phi chức năng**. Một tình huống có thể liên quan nhiều lớp.

### Bài 2 — Chứng minh bằng phản ví dụ

Đề bài: “Điểm từ 60 trở lên là đạt”. Đoạn mã dùng `score > 60`. Hãy chỉ ra một đầu vào làm mã sai và giải thích vì sao một trăm lần thử điểm 80 vẫn không chứng minh nó đúng.

### Bài 3 — Cú pháp và cây biểu thức

Hãy tính kết quả của `2 + 3 * 4` và `(2 + 3) * 4`. Vẽ cây biểu thức đơn giản và giải thích vì sao hai đoạn đều hợp cú pháp nhưng khác ngữ nghĩa.

### Bài 4 — Chuyển kiểu giữa các ngôn ngữ

So sánh `"2" + 3` trong Python 3 và JavaScript. Tại sao việc dịch mã từ ngôn ngữ này sang ngôn ngữ khác bằng cách đổi dấu ngoặc và dấu chấm phẩy là chưa đủ?

### Bài 5 — Giá trị và tham chiếu

Cho:

~~~python
a = [1, 2]
b = a
c = [1, 2]
b.append(3)
~~~

Hãy dự đoán `a`, `b`, `c`; sau đó đánh giá `a == b`, `a is b`, `a == c`, `a is c`.

### Bài 6 — Hợp đồng trung bình cộng

Viết tiền điều kiện và hậu điều kiện cho hàm tính trung bình các số. Danh sách rỗng phải bị xử lý thế nào? Có được tự trả 0 nếu đặc tả chưa nói không? Đưa ra ít nhất ba trường hợp kiểm thử.

### Bài 7 — Bất biến vòng lặp

Với `sum_prefix`, giải thích vì sao bất biến “`total` bằng tổng các phần tử trước `index`” đúng khi khởi tạo, được duy trì và đủ để kết luận khi vòng lặp kết thúc.

### Bài 8 — Nhánh `if/elif`

Hãy viết hàm phân loại:

- `score >= 90`: Xuất sắc.
- `60 <= score < 90`: Đạt.
- `score < 60`: Chưa đạt.

Cho điểm hợp lệ [0, 100], hãy kiểm thử 59, 60, 89, 90 và 100. Điều gì xảy ra nếu xét `score >= 60` trước và trả kết quả ngay?

### Bài 9 — Kiểu và Boolean

Vì sao `double("ha")` có thể chạy trong Python dù type hint yêu cầu `int`? Vì sao `True` có thể vượt qua `isinstance(value, int)`? Hãy sửa một hàm chỉ được phép nhận số nguyên thực sự.

### Bài 10 — Trường hợp ngoại lệ

Hãy sửa `average_wrong` để đúng công thức và xử lý danh sách rỗng theo một hợp đồng được ghi rõ. Viết test cho `[]`, `[5]`, `[4,6]`.

### Bài 11 — Chứng minh tính chất

Tìm một tính chất toán học của hàm tổng danh sách, viết mã kiểm thử cho nhiều cặp danh sách. Giải thích tại sao kiểm thử tính chất làm tăng niềm tin nhưng chưa phải chứng minh cho mọi đầu vào.

### Bài 12 — Runtime và lỗi môi trường

Một chương trình đọc tệp cấu hình rồi gửi API. Nó hợp cú pháp nhưng tệp không tồn tại; ở máy khác tệp có nhưng API timeout. Các lỗi này thuộc lớp nào? Những giả định môi trường nào cần ghi rõ?

### Bài 13 — SQL đúng cú pháp nhưng sai yêu cầu

Một câu `UPDATE users SET active = FALSE` chạy thành công. Đề bài yêu cầu chỉ vô hiệu hóa tài khoản `U42`. Hãy tìm lỗi về phạm vi, đề xuất một câu truy vấn với điều kiện và cách kiểm tra số hàng bị tác động.

### Bài 14 — Đúng kết quả nhưng sai tài nguyên

Hai hàm kiểm tra phần tử trùng, một dùng hai vòng lặp, một dùng set. So sánh trường hợp xấu nhất hoặc kỳ vọng về thời gian, bộ nhớ phụ và điều kiện để lựa chọn đúng.

### Bài 15 — Hệ thống đồng thời

Hai worker cùng đọc bộ đếm 10, cùng tăng rồi ghi 11. Vì sao mỗi biểu thức `x+1` đúng vẫn có kết quả chung sai? Hãy nêu một cơ chế tránh mất cập nhật.

### Bài 16 — Viết đặc tả trước mã

Thiết kế hàm tính phí giao hàng theo quy tắc giả định: phí gốc 15.000 VND; nếu trọng lượng **lớn hơn** 2 kg thì cộng 5.000 VND cho mỗi kg vượt, làm tròn phần vượt lên kg; trọng lượng âm là sai. Hãy viết tiền điều kiện, hậu điều kiện, cách làm tròn và test tại 0, 2, 2,1 và 3 kg **trước khi viết mã**.

### Bài 17 — Câu hỏi đúng/sai có giải thích

1. “Mã được parser chấp nhận thì chắc chắn không có lỗi runtime.”
2. “Mã chạy hết mà không lỗi thì chắc chắn đúng yêu cầu.”
3. “Bộ kiểm tra kiểu có thể phát hiện mọi lỗi công thức.”
4. “Một phản ví dụ hợp lệ đủ để bác bỏ khẳng định đúng với mọi đầu vào.”
5. “Chứng minh thuật toán trả đúng giá trị đồng nghĩa nó đáp ứng mọi yêu cầu về bảo mật và hiệu năng.”

*Đáp án đối chiếu:* (1) Sai; (2) Sai; (3) Sai; (4) Đúng; (5) Sai.

## 25. Checklist đánh giá “mã đã đúng chưa?”

1. **Ngôn ngữ và phiên bản là gì?** Mã có được parser/compiler chấp nhận?
2. **Kiểu và tên có đúng không?** Có lỗi type, name, phạm vi hoặc chuyển kiểu ngầm?
3. **Biểu thức có đúng nghĩa không?** Độ ưu tiên, chia, so sánh, truthiness, short-circuit?
4. **Đặc tả bằng lời đã rõ chưa?** “Trên 60” hay “từ 60”, “đầu tiên” hay “cuối cùng”?
5. **Tiền điều kiện và hậu điều kiện là gì?** Đầu vào hợp lệ, ngoại lệ, đầu ra và đơn vị?
6. **Có phản ví dụ sát biên không?** -1/0/1, 59/60/61, rỗng, sai kiểu, dữ liệu rất lớn?
7. **Có tác dụng phụ không?** Sửa input, ghi DB, ghi tệp, gửi sự kiện, thay đổi đối tượng chia sẻ?
8. **Vòng lặp có bất biến và điều kiện dừng không?** Đệ quy có trường hợp cơ sở?
9. **Kiểm thử có oracle độc lập không?** Có test lỗi và tính chất, không chỉ đường thành công?
10. **Mã có đúng trong hệ thống thật không?** Đồng thời, quyền truy cập, lỗi mạng, giao dịch, rollback?
11. **Chi phí có phù hợp không?** Thời gian, RAM, I/O và giới hạn tài nguyên?
12. **Bảo mật có được xét không?** Validation, tham số hóa SQL, phân quyền, dữ liệu nhạy cảm?
13. **Các giả định được ghi rõ chưa?** Kiểu số, Unicode, phiên bản runtime, cấu trúc dữ liệu?
14. **Mức bằng chứng là gì?** Parse PASS, type-check PASS, unit test PASS, chứng minh bộ phận/toàn phần hay benchmark?
15. **Có đánh đồng “không thấy lỗi” với “không có lỗi” không?** Kết luận phải đúng với bằng chứng.

## Ghi nhớ

- **Cú pháp** là các quy tắc tạo mã nguồn có cấu trúc hợp lệ; **ngữ nghĩa ngôn ngữ** quy định mã đó thực hiện những thao tác và tác dụng gì; **đặc tả** quy định hành vi người dùng thực sự cần.
- Có ít nhất ba kiểu lỗi khác nhau: **sai cú pháp**, **hợp cú pháp nhưng lỗi khi chạy**, và **chạy xong nhưng sai yêu cầu**. Một chương trình còn có thể sai về hiệu năng, an toàn hoặc tính nhất quán.
- **Type hint hoặc biên dịch thành công không chứng minh đúng nghiệp vụ.** Kiểm tra kiểu là một lớp bảo đảm hữu ích nhưng không thể tự suy ra công thức cần dùng.
- Tính đúng phụ thuộc vào **tiền điều kiện, hậu điều kiện, tác dụng phụ, trường hợp biên và điều kiện kết thúc**. Hãy dùng phản ví dụ, bảng trạng thái và bất biến để phân tích.
- **Kiểm thử** cung cấp bằng chứng trên các trường hợp đã thử; **chứng minh** là lập luận tổng quát dựa trên giả định. Kiểm thử vài trường hợp không đồng nghĩa chứng minh cho mọi đầu vào.
- Cùng đoạn mã có thể cho nghĩa khác khi chuyển **ngôn ngữ, phiên bản hoặc môi trường** do kiểu, phép toán, thư viện và cách thực thi khác nhau.
- Một lời giải có giá trị thực tế phải **đúng đặc tả và đáp ứng ràng buộc hệ thống**, bao gồm tài nguyên, lỗi vận hành và bảo mật.

**Câu hỏi tự kiểm tra:** Nếu một hàm có mã Python hợp cú pháp, vượt qua bộ kiểm tra kiểu và một trăm ca kiểm thử thông thường, bạn cần thêm bằng chứng gì để khẳng định nó **đúng với mọi điểm hợp lệ**, **đúng cả trường hợp biên 60** và **không gây tác dụng phụ trái hợp đồng**?
