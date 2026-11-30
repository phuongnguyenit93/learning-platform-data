# Danh tính đối tượng và sự bằng nhau về giá trị

Một nền tảng học tập có hai bản ghi cùng tên “Nhập môn thuật toán”. Chúng có phải là **cùng một khóa học** không? Hai biến trong một chương trình cùng chứa danh sách `[1, 2, 3]` có trỏ đến **cùng một danh sách trong bộ nhớ** không? Một khóa học đổi tên sau khi cập nhật có còn là **chính khóa học trước đó** không?

Các câu hỏi này nghe giống nhau, nhưng đòi ba khái niệm khác nhau: **danh tính đối tượng**, **định danh nghiệp vụ** và **sự bằng nhau theo giá trị**. Nhầm lẫn chúng có thể gây sửa nhầm dữ liệu, lỗi cache, xóa nhầm bản ghi, kết quả loại trùng không đúng, hoặc lỗ hổng kiểm tra quyền.

Trong chương *Mô hình dữ liệu* của nền tảng khoa học máy tính, ta sẽ xây dựng các khái niệm từ logic và cấu trúc dữ liệu, thử bằng Python, rồi kết nối với **thuật toán, cơ sở dữ liệu, mạng và hệ thống phân tán**. Mục tiêu là chọn được quy tắc “hai thứ có giống nhau không?” đúng với **từng tình huống**, thay vì áp dụng máy móc một phép so sánh.

## 1. Ba câu hỏi “có giống nhau không?” thực ra khác nhau

Giả sử ứng dụng quản lý ba bản ghi:

| Bản ghi | `course_id` | `title` | `level` |
| --- | --- | --- | --- |
| A | `CS-101` | Nhập môn thuật toán | Cơ bản |
| B | `CS-102` | Nhập môn thuật toán | Cơ bản |
| C | `CS-101` | Nhập môn thuật toán — bản cập nhật | Cơ bản |

Ta có thể hỏi:

1. **A và B có cùng giá trị ở các trường nội dung được chọn không?** Có, nếu chỉ so `title` và `level`.
2. **A và B có biểu diễn cùng một thực thể khóa học không?** Không, nếu `course_id` là định danh duy nhất, ổn định của khóa học.
3. **A và C có biểu diễn cùng một thực thể không?** Có, nếu đó là hai phiên bản của khóa học `CS-101`, dù tiêu đề khác nhau.
4. **A và C có phải đúng một đối tượng trong bộ nhớ của chương trình không?** Không thể kết luận chỉ từ dữ liệu bảng. Hai biến có thể trỏ vào cùng đối tượng hoặc là hai đối tượng khác nhau.

Có ba tầng cần tách bạch:

| Khái niệm | Câu hỏi | Thường dựa vào |
| --- | --- | --- |
| **Danh tính tham chiếu / bộ nhớ** (*reference identity*) | Hai tham chiếu có trỏ tới **cùng một đối tượng đang tồn tại trong một môi trường thực thi** không? | Quan hệ tham chiếu, không phải các trường dữ liệu. |
| **Định danh thực thể miền nghiệp vụ** (*entity identity*) | Hai biểu diễn có nói về **cùng một thực thể được quản lý theo thời gian** không? | Khóa ổn định, ví dụ `course_id`. |
| **Sự bằng nhau về giá trị** (*value equality*) | Các giá trị có giống nhau theo **quy tắc so sánh đã định nghĩa** không? | Các thuộc tính được chọn, cấu trúc, chuẩn hóa, đơn vị. |

**Điểm mấu chốt:** hai đối tượng có thể **khác tham chiếu nhưng cùng giá trị**; hai bản chụp dữ liệu có thể **cùng định danh nghiệp vụ nhưng khác giá trị**.

## 2. Khái niệm hình thức: danh tính và quan hệ bằng nhau

Trong một mô hình đối tượng, **danh tính** là khả năng phân biệt “đối tượng này” với “đối tượng khác”, ngay cả khi các thuộc tính hiện tại trùng khớp. Tùy môi trường, quan hệ danh tính có thể được quan sát bằng tham chiếu, địa chỉ trừu tượng hoặc khóa định danh.

Giả sử \(x,y\) là hai tham chiếu trong cùng một chương trình:

\[
\operatorname{sameObject}(x,y)
\]

đúng khi chúng chỉ đến **chính một đối tượng** trong mô hình bộ nhớ đang xét.

Một quan hệ khác:

\[
\operatorname{equalValue}(x,y)
\]

đúng khi quy tắc bằng nhau về giá trị của kiểu dữ liệu cho rằng hai giá trị tương đương.

Trong nhiều kiểu dữ liệu thông thường, cùng một đối tượng ở cùng thời điểm sẽ bằng chính nó về giá trị; nhưng chiều ngược lại **không đúng**:

\[
\operatorname{sameObject}(x,y)
\quad\not\Longleftarrow\quad
\operatorname{equalValue}(x,y).
\]

Tức là **bằng giá trị không suy ra cùng đối tượng**.

### 2.1. Một đối tượng có thể thay đổi giá trị mà không đổi danh tính

Giả sử đối tượng biểu diễn số lượng người đã đăng ký:

~~~text
Đối tượng Counter #A
    value = 8

Sau thao tác tăng:
Đối tượng Counter #A
    value = 9
~~~

Đối tượng vẫn là **Counter #A**, nhưng trạng thái thuộc tính `value` thay đổi. Điều này khác với việc tạo đối tượng mới `Counter #B` có `value = 9`.

Khái niệm này quan trọng với dữ liệu **có thể thay đổi** (*mutable*): nhận diện một thực thể **qua thời gian** không đồng nghĩa mọi thuộc tính của nó bất biến.

### 2.2. “Bằng nhau” luôn cần biết bằng nhau theo tiêu chí nào

Hai bài học có thể:

- Bằng nhau về **tiêu đề**.
- Bằng nhau về **nội dung văn bản đã chuẩn hóa**.
- Bằng nhau về **mã định danh**.
- Bằng nhau về **toàn bộ trường của một bản chụp**.

Không có quy tắc mặc định nào bảo đảm cả bốn cách hiểu đưa đến cùng kết quả. Câu “hai khóa học bằng nhau” nên được thay bằng một mệnh đề có tiêu chí kiểm chứng, chẳng hạn “hai bản ghi có cùng `course_id`” hoặc “hai cấu hình có cùng tập cặp khóa–giá trị sau chuẩn hóa”.

## 3. Python: phân biệt toán tử `is` và `==`

Trong Python, hai phép so sánh quen thuộc là:

- `a is b`: kiểm tra **danh tính đối tượng** — hai tham chiếu có chỉ đến cùng một đối tượng hay không.
- `a == b`: thực hiện **so sánh bằng nhau** theo ngữ nghĩa của kiểu dữ liệu, thường thông qua `__eq__`.

~~~python
a = [1, 2, 3]
b = [1, 2, 3]
c = a

assert a == b       # Hai danh sách có các phần tử bằng nhau
assert a is not b   # Hai đối tượng danh sách khác nhau

assert a == c
assert a is c       # c tham chiếu đến chính danh sách a
~~~

Hai dòng tạo `a` và `b` xây hai danh sách riêng. Phép gán `c = a` **không sao chép danh sách**: nó tạo một tên khác tham chiếu đến đối tượng mà `a` đang tham chiếu.

### 3.1. Đừng dùng `is` để so sánh chuỗi hoặc số theo giá trị

~~~python
left = "CS-101"
right = "".join(["CS", "-101"])

assert left == right

# Không dùng: left is right để kiểm tra hai mã có bằng nhau.
# Danh tính đối tượng không phải quy tắc so sánh mã.
~~~

Python và trình thông dịch có thể **tái sử dụng một số đối tượng bất biến** như chuỗi hoặc số nguyên nhỏ vì mục đích tối ưu. Do đó, kết quả `is` giữa hai chuỗi/số được tạo theo những cách khác nhau **không phải hợp đồng về giá trị**, ngay cả khi đôi lúc kết quả tình cờ là `True`.

Dùng `==` để so sánh **giá trị** của số, chuỗi hoặc cấu trúc dữ liệu; dùng `is` khi thực sự muốn hỏi **có cùng một đối tượng**.

### 3.2. Trường hợp điển hình của `is`: giá trị đơn nhất `None`

~~~python
def display_title(title):
    if title is None:
        return "(chưa có tiêu đề)"
    return title


assert display_title(None) == "(chưa có tiêu đề)"
assert display_title("") == ""
~~~

`None` là đối tượng đơn nhất (*singleton*) theo ngữ nghĩa Python, nên `is None` là cách kiểm tra phù hợp. Đồng thời, `None` và chuỗi rỗng `""` là **hai trạng thái dữ liệu khác nhau**: chưa cung cấp giá trị và đã cung cấp chuỗi rỗng.

### 3.3. Vai trò và giới hạn của `id()`

`id(obj)` trả về một số nguyên đại diện cho **danh tính của đối tượng trong lần thực thi Python hiện tại**. Giá trị này duy nhất giữa các đối tượng **còn sống đồng thời**; sau khi đối tượng bị hủy, giá trị nhận diện có thể được tái sử dụng.

~~~python
first = []
alias = first
second = []

assert id(first) == id(alias)
assert first is alias
assert first is not second
~~~

Không được sử dụng `id()` làm **khóa lưu trong cơ sở dữ liệu**, mã định danh xuyên tiến trình, định danh qua lần khởi động mới hoặc token bảo mật. Danh tính tham chiếu trong RAM không được thiết kế để đóng vai trò định danh nghiệp vụ bền vững.

## 4. Aliasing: nhiều tên cùng trỏ tới một đối tượng

**Aliasing** là hiện tượng nhiều biến, trường hoặc đường dẫn truy cập cùng tham chiếu tới **một đối tượng mutable**.

~~~text
Biến first ----+
               +----> Danh sách L: [10, 20]
Biến second ---+

Biến third ---------> Danh sách M: [10, 20]
~~~

Với biểu đồ này:

- `first is second` là đúng.
- `first == third` có thể đúng.
- `first is third` là sai.

### 4.1. Một phép sửa có thể quan sát được từ tên khác

~~~python
first = [10, 20]
second = first
third = first.copy()

first.append(30)

assert second == [10, 20, 30]
assert third == [10, 20]

assert first is second
assert first is not third
~~~

`first.append(30)` **thay đổi đối tượng danh sách**. `second` nhìn thấy thay đổi đó vì nó tham chiếu đúng đối tượng ấy. `third` là danh sách mới do `copy()` tạo ra và không bị ảnh hưởng bởi thao tác thêm trực tiếp này.

### 4.2. Gán lại biến khác với sửa đối tượng

~~~python
a = [1, 2]
b = a

a = [7, 8]       # a được gán tham chiếu mới

assert a == [7, 8]
assert b == [1, 2]
assert a is not b
~~~

Phép gán lại `a` **không thay đổi** danh sách cũ; nó chỉ làm `a` trỏ sang đối tượng mới. Phân biệt `a = other_list` với `a[:] = new_values` hoặc `a.append(...)` đặc biệt quan trọng khi nhiều phần của chương trình cùng giữ tham chiếu.

### 4.3. Vì sao aliasing ảnh hưởng đến tính đúng thuật toán?

Giả sử một thuật toán nhận danh sách với ý định “trả phiên bản đã sắp mà **không sửa đầu vào**”. Nếu nó gọi `values.sort()`, đối tượng danh sách gốc bị sửa, nên những nơi khác giữ tham chiếu đến nó có thể quan sát thấy dữ liệu thay đổi. Thuật toán có thể sắp đúng nhưng vẫn **vi phạm hậu điều kiện không làm thay đổi đầu vào**.

Ngược lại, `sorted(values)` tạo danh sách kết quả mới. Khi giá trị đầu vào là đối tượng mutable lồng nhau, cần nhớ rằng các phần tử bên trong **có thể vẫn là những tham chiếu dùng chung**; tạo danh sách ngoài mới không có nghĩa sao chép sâu toàn bộ cấu trúc.

## 5. Sao chép nông và sao chép sâu

Một cấu trúc dữ liệu có thể chứa **tham chiếu đến những cấu trúc khác**. Vì vậy “sao chép” cần quy định mức độ.

**Sao chép nông (shallow copy):** tạo đối tượng chứa ở mức ngoài mới, nhưng thường **giữ các tham chiếu đến đối tượng con**.

**Sao chép sâu (deep copy):** cố gắng sao chép đệ quy các đối tượng con, theo cơ chế của thư viện và kiểu dữ liệu, đồng thời theo dõi những đối tượng đã xử lý để tránh sao chép lặp vô hạn trong đồ thị đối tượng.

~~~python
import copy

original = {
    "course": "CS-101",
    "lessons": ["Biến", "Hàm"],
}

shallow = copy.copy(original)
deep = copy.deepcopy(original)

assert shallow is not original
assert deep is not original

assert shallow["lessons"] is original["lessons"]
assert deep["lessons"] is not original["lessons"]

original["lessons"].append("Đệ quy")

assert shallow["lessons"] == ["Biến", "Hàm", "Đệ quy"]
assert deep["lessons"] == ["Biến", "Hàm"]
~~~

### 5.1. Bảng so sánh

| Thao tác | Đối tượng ngoài có mới không? | Đối tượng con mutable có mới không? |
| --- | --- | --- |
| `alias = original` | Không | Không |
| `copy.copy(original)` | Có, với cấu trúc hỗ trợ sao chép | Thường không |
| `copy.deepcopy(original)` | Thường có | Thường có, theo quy tắc của kiểu |
| Tạo cấu trúc bất biến mới từ các giá trị | Tùy cách biểu diễn | Có thể dùng chung các phần bất biến an toàn |

**Cảnh báo:** `deepcopy` không phải lời hứa rằng mọi đối tượng đều có thể được “nhân bản” theo ý nghĩa nghiệp vụ. Tệp đang mở, kết nối mạng, khóa, đối tượng CSDL hoặc đối tượng có phương thức sao chép tùy biến cần quy tắc xử lý riêng. Với một **thực thể nghiệp vụ**, nhân bản dữ liệu mà giữ nguyên khóa định danh có thể tạo ra hai biểu diễn cùng định danh, chứ không tạo một thực thể mới.

### 5.2. Chi phí của việc sao chép

Nếu chỉ tính danh sách ngoài có \(n\) phần tử, sao chép nông thường cần \(O(n)\) thời gian để sao chép các tham chiếu. Sao chép sâu có thể duyệt một **đồ thị đối tượng** với nhiều nút và cạnh; chi phí phụ thuộc vào kích thước cấu trúc có thể đạt tới và quy tắc sao chép.

Trong hệ thống dữ liệu lớn, sao chép sâu một cấu trúc chỉ để “tránh aliasing” có thể làm tăng đáng kể bộ nhớ và thời gian. Có thể thay bằng:

- **Đối tượng bất biến** ở những tầng phù hợp.
- **Copy-on-write**: chỉ sao chép phần thực sự được sửa.
- **Cập nhật có kiểm soát** ở một nơi sở hữu dữ liệu.
- **Giao diện chỉ đọc** hoặc hợp đồng rõ ràng về việc hàm có quyền sửa đầu vào hay không.

Lựa chọn cần phù hợp với ngữ nghĩa dữ liệu và yêu cầu hiệu năng, không chỉ dựa trên việc `a is b` đúng hay sai.

## 6. Bằng nhau theo cấu trúc và bằng nhau theo ngữ nghĩa

Với **giá trị có cấu trúc** như danh sách, tuple, bản ghi và cây, một cách so sánh phổ biến là **bằng nhau theo cấu trúc** (*structural equality*): so các thành phần tương ứng theo một quy tắc đệ quy.

~~~python
left = {"title": "Cơ sở dữ liệu", "tags": ["SQL", "Query"]}
right = {"tags": ["SQL", "Query"], "title": "Cơ sở dữ liệu"}

assert left == right
assert left is not right

assert [1, 2] != [2, 1]  # Thứ tự là một phần của giá trị list
assert {1, 2} == {2, 1}  # Thứ tự không phải ngữ nghĩa của set
~~~

Điều quan trọng: **bằng nhau theo cấu trúc phụ thuộc kiểu dữ liệu**. Danh sách có thứ tự; tập hợp không có thứ tự về mặt ngữ nghĩa; từ điển so sánh theo các cặp khóa–giá trị, không theo thứ tự chèn vào.

### 6.1. Bằng nhau theo ngữ nghĩa không nhất thiết là so từng trường

Giả sử hai mã học phần:

~~~text
"cs-101"
"CS-101"
~~~

Chúng **không bằng nhau về chuỗi** nếu so phân biệt hoa/thường. Nhưng nếu hệ thống quy định mã không phân biệt hoa/thường, có thể xem chúng là **mã tương đương sau chuẩn hóa**.

~~~python
def normalize_course_code(code: str) -> str:
    return code.strip().casefold()


assert "cs-101" != "CS-101"
assert normalize_course_code("cs-101") == normalize_course_code("CS-101")
~~~

Không nên tự động dùng chuẩn hóa này trong mọi hệ thống. Nếu mã **phân biệt** hoa/thường theo đặc tả, hai mã phải được xem là khác nhau. Quy tắc chuẩn hóa là **quyết định của miền dữ liệu**, cần dùng nhất quán khi nhập, lưu, tìm kiếm và kiểm tra trùng.

### 6.2. So toàn bộ thuộc tính không phải lúc nào cũng đúng

Hai bản ghi có:

~~~text
{course_id: "CS-101", title: "Nhập môn", updated_at: "T1"}
{course_id: "CS-101", title: "Nhập môn", updated_at: "T2"}
~~~

khác nhau ở thời điểm cập nhật. Chúng **không bằng nhau toàn bộ bản chụp**, nhưng vẫn có thể đại diện **cùng khóa học** theo `course_id`. Nếu muốn so cấu hình mà bỏ qua metadata, phải định nghĩa phép so sánh chỉ xét các trường cấu hình.

Đó là lý do trong thiết kế API thường cần những hàm có tên rõ nghĩa như `same_course_identity(a, b)` và `same_course_content(a, b)` thay vì dùng một khái niệm mơ hồ “bằng nhau”.

## 7. Mô hình miền nghiệp vụ: Entity và Value Object

Trong **thiết kế theo miền nghiệp vụ** (*domain-driven design*), hai khái niệm rất hữu ích là **Entity** (thực thể có danh tính) và **Value Object** (đối tượng giá trị).

### 7.1. Entity: danh tính tồn tại qua thay đổi

Một khóa học có thể đổi tiêu đề, cập nhật nội dung, thêm bài học hoặc chuyển từ bản nháp sang phát hành. Nếu ứng dụng cần theo dõi đó vẫn là **một khóa học**, mô hình nên có một **định danh ổn định**.

~~~text
Course entity
  course_id = "CS-101"      <-- danh tính nghiệp vụ
  title     = "Nhập môn"
  status    = "DRAFT"

Sau cập nhật:
  course_id = "CS-101"      <-- vẫn là thực thể ấy
  title     = "Nhập môn thuật toán"
  status    = "PUBLISHED"
~~~

Hai khóa học khác nhau vẫn có thể có **cùng tiêu đề**. Ngược lại, thay đổi tiêu đề **không tự tạo ra một khóa học mới**.

### 7.2. Value Object: chính các thuộc tính xác định giá trị

Một **tọa độ** \((x,y)\), **khoảng ngày** hoặc **số tiền kèm đơn vị tiền tệ** thường được mô hình hóa như một giá trị. Hai đối tượng khác nhau trong bộ nhớ nhưng có cùng các thành phần liên quan có thể được coi là bằng nhau.

~~~python
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str


a = Money(Decimal("150000"), "VND")
b = Money(Decimal("150000"), "VND")
c = Money(Decimal("150000"), "USD")

assert a == b
assert a is not b
assert a != c
~~~

Ở đây cả `amount` lẫn `currency` đều thuộc giá trị. Không được so `150000 VND` và `150000 USD` chỉ bằng số tiền. Với nghiệp vụ tiền tệ, còn cần các quy tắc riêng về đơn vị nhỏ nhất, làm tròn, tỷ giá và tính hợp lệ của mã tiền tệ.

### 7.3. Một cách mô hình hóa Entity bằng Python

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class CourseSnapshot:
    course_id: str
    title: str
    version: int


old = CourseSnapshot("CS-101", "Nhập môn", 1)
new = CourseSnapshot("CS-101", "Nhập môn thuật toán", 2)
another = CourseSnapshot("CS-102", "Nhập môn", 1)

# Mặc định dataclass so toàn bộ các field:
assert old != new

# Danh tính nghiệp vụ cần so qua khóa đã định nghĩa:
assert old.course_id == new.course_id
assert old.course_id != another.course_id
~~~

Đây là **bản chụp bất biến của dữ liệu thực thể**, không phải một đối tượng Entity tự thay đổi. Hai bản chụp có cùng `course_id` và khác `version` có thể mô tả **cùng thực thể tại hai thời điểm**.

**Không nên suy ra rằng mọi `dataclass` tự động có quy tắc bằng nhau theo danh tính nghiệp vụ.** Mặc định, `@dataclass` với `eq=True` thường sinh phép so sánh theo các trường được cấu hình, tức so **giá trị bản chụp**, không tự hiểu ý nghĩa của `course_id`.

### 7.4. Khi nào chọn Entity, khi nào chọn Value Object?

| Câu hỏi | Nghiêng về Entity | Nghiêng về Value Object |
| --- | --- | --- |
| Có cần theo dõi một thứ **qua nhiều lần thay đổi**? | Có | Thường không |
| Hai đối tượng cùng thuộc tính có nhất thiết là cùng một thứ? | Không | Thường có, theo quy tắc giá trị |
| Có một khóa ổn định được các hệ thống khác tham chiếu? | Thường có | Thường không cần |
| “Thay đổi” được xem là cập nhật chính thực thể hay tạo giá trị mới? | Cập nhật trạng thái | Tạo giá trị mới thường rõ ràng hơn |
| Ví dụ | Khóa học, người học, đơn đăng ký | Tiền, khoảng thời gian, tọa độ |

Đây là **lựa chọn mô hình hóa**, không phải quy tắc chỉ dựa trên tên lớp. Một “địa chỉ” có thể là Value Object khi chỉ mô tả nơi giao hàng, nhưng cũng có thể trở thành Entity trong hệ thống quản lý tài sản với một mã địa điểm ổn định.

## 8. Bằng nhau hợp lệ cần những tính chất logic nào?

Trong toán học, **quan hệ tương đương** (*equivalence relation*) thường thỏa ba tính chất:

1. **Phản xạ:** \(x\sim x\).
2. **Đối xứng:** nếu \(x\sim y\) thì \(y\sim x\).
3. **Bắc cầu:** nếu \(x\sim y\) và \(y\sim z\) thì \(x\sim z\).

Đối với một quy tắc “bằng nhau” dùng để chia dữ liệu thành các nhóm hoặc làm khóa trong tập hợp, ba tính chất này rất quan trọng. Chúng cho phép coi dữ liệu thuộc những **lớp tương đương** rõ ràng.

### 8.1. Tại sao bắc cầu quan trọng?

Giả sử hệ thống quyết định hai giá trị số “gần bằng nhau” nếu khoảng cách không quá \(0{,}1\):

\[
a\approx b\iff |a-b|\le0{,}1.
\]

Ta có:

\[
1{,}00\approx1{,}08,\qquad
1{,}08\approx1{,}16,
\]

nhưng:

\[
1{,}00\not\approx1{,}16.
\]

Quan hệ “gần nhau theo ngưỡng” **không bắc cầu**. Nếu dùng nó trực tiếp như “bằng nhau” để gộp bản ghi, kết quả có thể phụ thuộc vào **thứ tự gộp** và cách thuật toán duyệt dữ liệu.

Khi cần chia nhóm ổn định, có thể chọn **quy tắc chuẩn hóa hoặc lượng tử hóa** rõ ràng (ví dụ đưa vào các khoảng đã xác định), hoặc mô hình hóa đúng bài toán **tìm cụm gần nhau** thay vì giả vờ có một quan hệ bằng nhau lý tưởng.

### 8.2. So sánh số dấu phẩy động

~~~python
import math

computed = 0.1 + 0.2
expected = 0.3

assert computed != expected
assert math.isclose(computed, expected,
                    rel_tol=1e-9, abs_tol=0.0)
~~~

Phép tính số dấu phẩy động có làm tròn nên không phải lúc nào bằng nhau theo `==` cũng tương ứng với mong đợi của phép tính số thực lý tưởng. `math.isclose` là **kiểm tra gần nhau theo dung sai**, rất hữu ích cho kiểm thử số học, nhưng không nên mặc định dùng nó để định nghĩa `__eq__` cho khóa trong `dict` hoặc `set` vì quan hệ gần nhau không nhất thiết bắc cầu.

### 8.3. NaN: một trường hợp không phản xạ theo so sánh số

~~~python
nan_value = float("nan")

assert nan_value != nan_value
~~~

Theo quy tắc so sánh số dấu phẩy động chuẩn, **NaN không bằng chính nó**. Điều này cho thấy không phải mọi phép `==` trên mọi kiểu đều là một quan hệ tương đương toán học.

Nếu dữ liệu nghiệp vụ cho phép NaN, cần quy định rõ xử lý giá trị này trước khi phân nhóm, so sánh, lập chỉ mục hoặc áp dụng các thuật toán cần thứ tự toàn phần. Một bản triển khai có thể có các tối ưu nội bộ khi so đối tượng chứa NaN; không nên dựa vào các trường hợp đặc biệt ấy để suy ra ngữ nghĩa số học mong muốn.

## 9. Chuẩn hóa chuỗi: cùng nội dung hiển thị chưa chắc cùng byte

Chuỗi Unicode có thể biểu diễn các ký tự nhìn giống nhau theo nhiều cách, chẳng hạn một ký tự có dấu được mã hóa sẵn hoặc kết hợp chữ cái cơ sở với dấu.

~~~python
import unicodedata

a = "\u00e9"       # Một ký tự e có dấu sắc
b = "e\u0301"      # e và dấu sắc kết hợp

assert a != b
assert unicodedata.normalize("NFC", a) == \
       unicodedata.normalize("NFC", b)
~~~

Khi thiết kế định danh chuỗi hoặc tìm kiếm, cần xác định:

- Có chuẩn hóa Unicode không, và theo chuẩn nào?
- Có phân biệt chữ hoa và chữ thường không?
- Có giữ khoảng trắng ở đầu/cuối không?
- Có phân biệt dấu tiếng Việt không?
- Chuỗi hiển thị có phải là khóa danh tính, hay chỉ là **nhãn** để người dùng xem?

**Cảnh báo:** chuẩn hóa quá mức có thể **làm mất khác biệt có ý nghĩa**. Ví dụ, không thể tùy ý bỏ hết dấu tiếng Việt khi so tên người hay tiêu đề nếu sản phẩm cần phân biệt chúng.

### 9.1. Quy tắc chuẩn hóa phải nhất quán ở mọi tầng

Nếu giao diện coi `"CS-101"` và `"cs-101"` là cùng mã, nhưng cơ sở dữ liệu dùng phép so sánh phân biệt hoa/thường, có thể xảy ra các bản ghi trùng theo góc nhìn người dùng. Ngược lại, nếu cơ sở dữ liệu gộp những chuỗi mà ứng dụng định nghĩa là khác nhau, một thao tác ghi có thể bị từ chối bất ngờ.

Quy tắc bằng nhau cần được áp dụng nhất quán ở:

1. **Đặc tả API**.
2. **Chuẩn hóa đầu vào**.
3. **Ràng buộc duy nhất và chỉ mục** trong lưu trữ.
4. **Thuật toán tìm kiếm, phân nhóm và loại trùng**.

Khi có thay đổi quy tắc chuẩn hóa, cần xem lại dữ liệu cũ, khả năng va chạm khóa và quy trình di chuyển dữ liệu.

## 10. Bằng nhau và hàm băm: điều kiện của `dict` và `set`

**Bảng băm (hash table)** dùng một **hàm băm** để đưa khóa vào vị trí hoặc nhóm lưu trữ, rồi dùng phép so sánh bằng nhau để phân biệt các khóa trong cùng nhóm.

Trong Python:

~~~python
courses = {"CS-101": "Nhập môn"}

assert courses["CS-101"] == "Nhập môn"
assert "CS-102" not in courses

codes = {"CS-101", "CS-101", "CS-102"}
assert len(codes) == 2
~~~

### 10.1. Hợp đồng bắt buộc giữa bằng nhau và hàm băm

Đối với các đối tượng được dùng làm khóa băm, cần đảm bảo:

\[
\boxed{x==y\ \Longrightarrow\ \operatorname{hash}(x)
=\operatorname{hash}(y).}
\]

Chiều ngược **không bắt buộc đúng**: hai đối tượng khác nhau có thể có cùng mã băm (**va chạm hash**). Bảng băm đúng phải xử lý va chạm bằng cơ chế phù hợp.

Đặc biệt, giá trị dùng xác định `hash(x)` và quan hệ bằng nhau **không nên thay đổi trong thời gian đối tượng còn được sử dụng làm khóa**. Nếu chúng thay đổi, việc tìm lại khóa có thể thất bại hoặc cấu trúc dữ liệu bị rơi vào trạng thái khó dự đoán.

### 10.2. Ví dụ an toàn với Value Object bất biến

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Point:
    x: int
    y: int


p = Point(3, 5)
q = Point(3, 5)

assert p == q
assert p is not q
assert hash(p) == hash(q)

locations = {p: "Phòng học A"}
assert locations[q] == "Phòng học A"
~~~

`@dataclass(frozen=True)` giúp ngăn **gán lại thuộc tính** của một instance theo giao diện thông thường và, với các trường có thể băm phù hợp, có thể tạo hàm băm dựa trên các trường bằng nhau.

**Nhưng `frozen=True` không bảo đảm bất biến sâu.** Nếu một trường chứa một danh sách mutable, bản thân danh sách đó vẫn có thể thay đổi và thường **không thể băm**. Phải chọn thành phần dữ liệu phù hợp với hợp đồng khóa.

### 10.3. Vì sao danh sách không làm khóa từ điển mặc định?

~~~python
try:
    hash([1, 2])
except TypeError:
    pass          # list là mutable và không hashable theo mặc định

assert hash((1, 2)) == hash((1, 2))
~~~

`list` có ngữ nghĩa bằng nhau theo các phần tử và có thể bị sửa tại chỗ; Python chủ động không cho dùng trực tiếp nó làm khóa băm. `tuple` bất biến về cấu trúc ngoài, nhưng chỉ băm được nếu **các thành phần bên trong cũng băm được**.

### 10.4. Không gán quá nhiều ý nghĩa cho mã băm

Mã băm:

- Không phải định danh duy nhất chắc chắn không trùng.
- Không thay thế được khóa chính CSDL.
- Có thể phụ thuộc cấu hình, runtime hoặc lần thực thi.
- Không chứng minh hai đối tượng cùng giá trị chỉ vì hai mã băm bằng nhau.

Nếu cần nhận dạng đối tượng bền vững, hãy dùng **một cơ chế định danh được thiết kế cho miền đó**. Nếu cần xác minh nội dung, có thể dùng hash mật mã theo một quy trình phù hợp, nhưng ngay cả hash mật mã cũng không phải bằng chứng tuyệt đối “không bao giờ va chạm” hoặc “dữ liệu đáng tin” nếu thiếu xác thực nguồn.

## 11. Bằng nhau ảnh hưởng đến thuật toán và độ phức tạp

So sánh danh tính tham chiếu và so sánh giá trị không chỉ khác ý nghĩa mà còn có thể khác **chi phí tính toán**.

Giả sử hai danh sách dài \(n\):

~~~python
a = list(range(1000))
b = list(range(1000))

assert a is not b
assert a == b
~~~

Trong mô hình thao tác Python thông thường:

- Kiểm tra **danh tính tham chiếu** là một thao tác hằng số theo kích thước danh sách: \(O(1)\).
- Kiểm tra **bằng nhau theo nội dung** của hai danh sách có thể cần xem tới \(n\) cặp phần tử; trường hợp xấu nhất có chi phí \(O(n)\) **nếu phép so sánh từng phần tử tốn \(O(1)\)**.
- So sánh các đối tượng lồng nhau hoặc chuỗi dài có thể đắt hơn, tùy số phần tử thực sự phải xem và chi phí so các phần tử.

### 11.1. Kiểm tra phần tử trong các cấu trúc khác nhau

| Cấu trúc và thao tác | Chi phí thường gặp | Giả thiết |
| --- | --- | --- |
| `x in list_values` | \(O(n)\) trường hợp xấu nhất | So sánh mỗi phần tử có chi phí hằng số. |
| `x in set_values` | Kỳ vọng thường \(O(1)\) | Băm/phép so sánh khóa hiệu quả, phân bố hash phù hợp. |
| `mapping[key]` | Kỳ vọng thường \(O(1)\) | Khóa có hash ổn định, cấu trúc bảng băm hoạt động bình thường. |
| Tìm theo khóa trong mảng đã sắp | \(O(\log n)\) | So sánh và truy cập chỉ số hiệu quả. |
| Tìm theo chỉ mục CSDL | Phụ thuộc chỉ mục và I/O | Kế hoạch truy vấn, kích thước khóa, bộ nhớ đệm và lưu trữ. |

Nếu phép so sánh khóa là so một cấu trúc có kích thước \(m\), việc gọi nó “\(O(1)\)” mà không nêu giả thiết có thể khiến phân tích chi phí sai.

### 11.2. Loại trùng theo tiêu chí nào?

Xét ba bản chụp:

~~~python
records = [
    {"course_id": "CS-101", "title": "Nhập môn"},
    {"course_id": "CS-102", "title": "Nhập môn"},
    {"course_id": "CS-101", "title": "Nhập môn — cập nhật"},
]
~~~

Nếu loại trùng **theo tiêu đề**, bản ghi `CS-102` có thể bị loại dù là một khóa học riêng. Nếu loại trùng **theo toàn bộ trường**, hai phiên bản `CS-101` có thể đều còn. Nếu mục tiêu là **mỗi khóa học một bản**, cần chọn khóa `course_id` và quy định giữ **phiên bản nào**.

~~~python
latest_by_id = {}

for record in records:
    latest_by_id[record["course_id"]] = record

assert len(latest_by_id) == 2
assert latest_by_id["CS-101"]["title"] == "Nhập môn — cập nhật"
~~~

Đoạn mã giữ **bản ghi xuất hiện sau cùng trong danh sách đầu vào** cho mỗi mã; nó **không tự biết đâu là bản cập nhật mới nhất theo thời gian**. Nếu cần “mới nhất”, phải có `version` hoặc thời điểm tin cậy và xử lý xung đột theo quy tắc đã định nghĩa.

## 12. Đối tượng có chu trình và cấu trúc đồ thị

Với danh sách lồng nhau hoặc cây, so sánh cấu trúc thường dễ hiểu. Nhưng với **đồ thị đối tượng**, nhiều đường đi có thể cùng tham chiếu một nút, và có thể tồn tại **chu trình**.

~~~text
       A ------> C <------ B
       |                   |
       +------> D <--------+

Hai đường khác nhau có thể cùng đi đến chính nút C.
~~~

Điều này đặt ra hai câu hỏi:

1. **Giá trị của các nút có bằng nhau không?**
2. **Cấu trúc chia sẻ tham chiếu có giống nhau không?**

Hai đồ thị có thể chứa các nút với cùng nhãn và cạnh “tương tự”, nhưng một đồ thị dùng chung một nút, còn đồ thị khác dùng hai nút khác nhau có cùng nhãn. Nếu thuật toán sửa một nút, sự khác biệt chia sẻ tham chiếu sẽ trở nên quan trọng.

### 12.1. Một ví dụ alias trong đồ thị

~~~python
shared = {"value": 10}
graph_a = {"left": shared, "right": shared}

graph_b = {
    "left": {"value": 10},
    "right": {"value": 10},
}

assert graph_a == graph_b  # Bằng giá trị theo dict lồng nhau
assert graph_a["left"] is graph_a["right"]
assert graph_b["left"] is not graph_b["right"]

graph_a["left"]["value"] = 20
assert graph_a["right"]["value"] == 20
~~~

So sánh theo giá trị của cấu trúc lồng nhau **không nhất thiết bảo toàn thông tin về việc các nút có chung danh tính tham chiếu hay không**.

### 12.2. So sánh đồ thị có chu trình

Một hàm so sánh đệ quy tự viết có thể chạy mãi nếu duyệt qua cạnh tạo chu trình mà không ghi nhớ các cặp nút đã xét. Cần định nghĩa rõ phép so sánh mong muốn:

- So **nhãn và cạnh** theo một quy tắc cụ thể?
- So **cùng một cấu trúc có chia sẻ danh tính**?
- So hai đồ thị **đẳng cấu** (có phép ghép tương ứng giữa các nút bảo toàn cạnh)?

Các bài toán này không đồng nhất, và có thể khác đáng kể về độ phức tạp. Không nên lấy phép `==` mặc định của một kiểu dữ liệu rồi suy ra nó đã giải được mọi khái niệm “hai đồ thị giống nhau”.

## 13. Khi dữ liệu đi qua JSON, API hoặc mạng

Trong cùng một tiến trình, chương trình có thể giữ **tham chiếu đến cùng đối tượng**. Nhưng khi chuyển dữ liệu qua JSON, HTTP hoặc một hàng đợi thông điệp, hệ thống thường gửi **biểu diễn giá trị**, không gửi một tham chiếu RAM có thể dùng trực tiếp ở tiến trình khác.

~~~python
import json

original = {"course_id": "CS-101", "title": "Nhập môn"}
encoded = json.dumps(original)
restored = json.loads(encoded)

assert restored == original
assert restored is not original
~~~

`restored` có nội dung tương đương, nhưng là đối tượng mới trong bộ nhớ Python. Nếu bên nhận muốn biết bản ghi đang nói về **khóa học nào**, nó phải dựa vào **định danh trong dữ liệu** (ví dụ `course_id`), không dựa vào `is`.

### 13.1. Danh tính tham chiếu không đi qua ranh giới tiến trình

~~~text
Service A                            Service B
  Object in RAM                        Object in RAM
  course_id="CS-101"                    course_id="CS-101"
          |                                   ^
          +--- JSON / message / network ------+

Đối tượng RAM khác nhau.
Định danh miền có thể là cùng một khóa học.
~~~

Đây là lý do các API cần một quy tắc **định danh tài nguyên** rõ ràng. Tên hiển thị không đủ bền vững, còn “địa chỉ tham chiếu” trong bộ nhớ của một service không có ý nghĩa với service khác.

### 13.2. JSON không tự biểu diễn mọi đồ thị tham chiếu

JSON tiêu chuẩn biểu diễn mảng, đối tượng, chuỗi, số, boolean và null theo cấu trúc giá trị. Nó **không có khái niệm tích hợp cho tham chiếu dùng chung hoặc chu trình đối tượng**.

Ví dụ, hai trường cùng trỏ đến một đối tượng con trong bộ nhớ có thể được mã hóa thành hai đoạn cấu trúc tương tự nhau. Khi giải mã, quan hệ **cùng tham chiếu** có thể không được giữ. Với đồ thị có chu trình, bộ mã hóa JSON thông thường có thể báo lỗi.

Nếu cần khôi phục **danh tính của nút và liên kết**, phải dùng một sơ đồ dữ liệu có **ID và tham chiếu theo ID**, ví dụ:

~~~json
{
  "nodes": [
    {"id": "A", "next_id": "C"},
    {"id": "B", "next_id": "C"},
    {"id": "C", "next_id": null}
  ]
}
~~~

Khi giải mã, ứng dụng tạo các nút và nối quan hệ theo `next_id`. Như vậy, nó có thể khôi phục việc A và B **cùng tham chiếu tới một nút C của mô hình**, dù danh tính tham chiếu RAM cụ thể ở hai tiến trình vẫn khác nhau.

## 14. Cơ sở dữ liệu: khóa chính không giống phép so tất cả thuộc tính

Trong cơ sở dữ liệu quan hệ, một bản ghi thường được xác định bằng **khóa chính** (*primary key*) hoặc khóa định danh nghiệp vụ đã chọn. Khóa này giúp tham chiếu, cập nhật và liên kết dữ liệu.

Ví dụ:

~~~sql
CREATE TABLE courses (
    course_id VARCHAR(40) PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    version INTEGER NOT NULL
);

INSERT INTO courses (course_id, code, title, version)
VALUES ('course-001', 'CS-101', 'Nhập môn thuật toán', 1);
~~~

Trong ví dụ, `course_id` là định danh kỹ thuật ổn định của một khóa học, còn `code` là mã nghiệp vụ được yêu cầu duy nhất ở thời điểm lưu. `title` là thuộc tính có thể đổi. **Cần xác định theo thiết kế** liệu `code` có được thay đổi hay không; nếu có, không nên mặc định nó là khóa danh tính vĩnh viễn.

### 14.1. Khóa tự nhiên và khóa thay thế

| Loại khóa | Ví dụ | Ưu điểm | Điều cần cân nhắc |
| --- | --- | --- | --- |
| **Khóa tự nhiên (natural key)** | Mã bài học có ý nghĩa nghiệp vụ | Người dùng dễ nhận biết, có thể sẵn quy tắc duy nhất | Có thể đổi theo quy trình nghiệp vụ, tái sử dụng hoặc thay chuẩn. |
| **Khóa thay thế (surrogate key)** | `course-001`, UUID do hệ thống cấp | Tách danh tính khỏi thuộc tính có thể đổi | Cần quy trình cấp phát, lưu và bảo vệ tính duy nhất. |
| **Khóa ghép (composite key)** | (`course_id`, `lesson_no`) | Mô tả danh tính theo nhiều chiều | Cần nhất quán ở mọi khóa ngoại và API. |

Không có một loại khóa tốt nhất cho mọi hệ thống. Một khóa tốt phải **phục vụ đúng quy tắc danh tính của miền**, có cơ chế bảo đảm duy nhất, và phù hợp với cách cập nhật, hợp nhất hoặc di chuyển dữ liệu.

### 14.2. Hai dòng trùng nội dung có phải một thực thể không?

Giả sử hai khóa học có cùng tiêu đề, người hướng dẫn, số tiết và cấp độ. Nếu chúng có hai `course_id` khác nhau, hệ thống có thể coi chúng là **hai thực thể riêng**, ví dụ hai đợt mở lớp độc lập. Không được xóa một dòng chỉ vì thấy các trường mô tả trùng nhau nếu chưa có quy tắc loại trùng hợp lệ.

Ngược lại, hai bản chụp từ hai lần truy vấn khác nhau có thể có cùng `course_id` nhưng khác `version`. Đó có thể là **cùng một thực thể ở hai trạng thái**, không phải hai khóa học.

### 14.3. `NULL` trong SQL không giống phép `==` của Python

Trong SQL tiêu chuẩn, điều kiện:

~~~sql
WHERE some_column = NULL
~~~

không phải cách kiểm tra giá trị `NULL`. Phép so sánh với `NULL` thường tạo ra **UNKNOWN** trong logic ba giá trị, nên điều kiện `WHERE` không chọn những hàng ấy. Cần viết:

~~~sql
WHERE some_column IS NULL
~~~

Điều này đặc biệt quan trọng khi làm sạch dữ liệu: “hai trường cùng thiếu” có được coi là bằng nhau không là **quy tắc nghiệp vụ**, còn ngữ nghĩa so sánh `NULL` của SQL là **quy tắc ngôn ngữ truy vấn**.

Các hệ quản trị có thể khác nhau về **unique constraint**, cách xử lý nhiều `NULL` và các phép so sánh null-safe. Khi triển khai thực tế, phải dựa vào ngữ nghĩa của hệ quản trị đang dùng, thay vì suy luận từ Python `None`.

## 15. Cùng danh tính nhưng khác phiên bản: dữ liệu theo thời gian

Một ứng dụng lớn thường giữ nhiều **bản chụp (snapshot)** của cùng một thực thể, chẳng hạn dữ liệu cache ở ứng dụng và dữ liệu mới trong cơ sở dữ liệu.

~~~text
Snapshot X
  course_id = "course-001"
  version = 5
  title = "Nhập môn"

Snapshot Y
  course_id = "course-001"
  version = 6
  title = "Nhập môn thuật toán"
~~~

Hai snapshot có **cùng danh tính thực thể**, nhưng **không cùng trạng thái**. Nếu chỉ so `course_id` để quyết định “dữ liệu giống nhau” và bỏ qua `version`, ứng dụng có thể dùng dữ liệu cũ làm mới hoặc ghi đè thay đổi mới hơn.

### 15.1. Kiểm soát cập nhật bằng phiên bản

Một kỹ thuật là **optimistic concurrency control**: mỗi bản ghi có `version`; chỉ cập nhật nếu phiên bản hiện tại vẫn bằng phiên bản người dùng đã đọc.

~~~sql
UPDATE courses
SET title = :new_title,
    version = version + 1
WHERE course_id = :course_id
  AND version = :expected_version;
~~~

Ứng dụng kiểm tra **số dòng đã được cập nhật**:

- Nếu đúng 1 dòng: cập nhật đã đi qua điều kiện phiên bản, trong phạm vi giao dịch và các ràng buộc liên quan.
- Nếu 0 dòng: bản ghi có thể không còn, đã đổi phiên bản, hoặc điều kiện khác không còn thỏa; cần xử lý xung đột theo thiết kế.

**Danh tính** trả lời “cập nhật **thực thể nào**”; **phiên bản** trả lời “cập nhật dựa trên **trạng thái nào**”. Không nên coi hai kiểm tra là thay thế cho nhau.

### 15.2. Sự bằng nhau và cache

Nếu cache có khóa là `course_id`, hai lần đọc cùng khóa đều trỏ tới **cùng mục cache về mặt logic**. Nhưng dữ liệu chứa trong cache có thể cũ. Chiến lược cache cần xem thêm:

- Phiên bản, ETag hoặc thời điểm cập nhật đáng tin.
- Quy tắc hết hạn và vô hiệu hóa.
- Mức nhất quán được yêu cầu.
- Việc một đối tượng cached có bị sửa tại chỗ và chia sẻ cho nhiều nơi hay không.

Khi cập nhật tại chỗ một đối tượng dùng chung, những nơi khác đang tham chiếu đến nó có thể thấy thay đổi mà không trải qua một sự kiện “cache miss”. Đây là tương tác giữa **aliasing trong RAM** và **quản lý trạng thái theo thời gian**.

## 16. Định danh trong hệ thống phân tán

Một hệ thống nhiều dịch vụ có thể có nhiều bản sao của cùng khóa học hoặc đơn đăng ký. Danh tính tham chiếu của đối tượng trong từng service **không thể dùng để xác định chúng là cùng thực thể** trên mạng.

Ví dụ:

~~~text
Course Service:
  course_id = "course-001"

Enrollment Service:
  enrollment_id = "enrollment-742"
  course_id = "course-001"
  learner_id = "learner-509"

Learning Progress Service:
  learner_id = "learner-509"
  course_id = "course-001"
  completed_lessons = 4
~~~

Ở đây `course_id` cho phép các dịch vụ **nhắc tới cùng một khóa học**. `enrollment_id` là danh tính của **một lần đăng ký**, không phải danh tính của khóa học hoặc người học. Nếu một người có thể đăng ký lại sau khi hủy, hai đơn đăng ký có thể liên quan cùng người và cùng khóa học nhưng vẫn là **hai thực thể đăng ký khác nhau**.

### 16.1. Một mã UUID có tự bảo đảm danh tính không?

UUID hoặc những mã sinh phân tán thường giúp giảm nhu cầu điều phối khi cấp ID. Nhưng việc sinh mã:

- Không thay thế **ràng buộc duy nhất** tại nơi lưu trữ có thẩm quyền.
- Không chứng minh một request **được phép** truy cập tài nguyên.
- Không tự giải quyết việc hai nguồn dữ liệu đã có từ trước vô tình cùng nói về một thực thể.
- Không tự cung cấp quy tắc **hợp nhất/ tách thực thể** trong nghiệp vụ.

ID là công cụ biểu diễn **một quyết định danh tính**, không thay thế logic nghiệp vụ.

### 16.2. Danh tính của thông điệp khác danh tính của thực thể

Một sự kiện:

~~~json
{
  "event_id": "evt-908",
  "event_type": "CourseRenamed",
  "course_id": "course-001",
  "version": 6,
  "new_title": "Nhập môn thuật toán"
}
~~~

chứa ba thông tin khác nhau:

- `event_id`: danh tính của **thông điệp/sự kiện**.
- `course_id`: danh tính của **thực thể khóa học** được nhắc tới.
- `version`: trạng thái hoặc thứ tự phiên bản của thực thể, theo quy ước của hệ thống.

Nếu hạ tầng chuyển phát cùng một sự kiện nhiều lần, bên nhận có thể dùng `event_id` như một phần của chiến lược **xử lý idempotent**, nhưng phải có phạm vi lưu trữ, cơ chế đánh dấu đã xử lý và giao dịch phù hợp.

Hai sự kiện **khác `event_id`** có thể vẫn mang cùng nội dung và cùng nói về một khóa học. Ngược lại, hai lần chuyển phát **cùng `event_id`** không phải hai thay đổi nghiệp vụ mới nếu đó là bản sao của một sự kiện. Không được đồng nhất danh tính thông điệp với danh tính thực thể.

### 16.3. Idempotency key và nghiệp vụ

Với API đăng ký khóa học, client có thể gửi lại yêu cầu vì timeout. Một **idempotency key** giúp server nhận biết lần thử lại của **cùng một thao tác logic**, tránh tạo hai giao dịch ngoài ý muốn, nếu server duy trì bản ghi kết quả theo khóa và phạm vi phù hợp.

Đây không phải khóa danh tính của **người học**, **khóa học** hay thậm chí **mọi lần đăng ký trong tương lai**. Phải mô tả rõ: khóa áp dụng cho endpoint/người dùng nào, có thời hạn bao lâu, xử lý trường hợp cùng khóa nhưng payload khác thế nào và thao tác lưu kết quả có nguyên tử không.

## 17. Nhận diện người dùng và kiểm tra quyền: một ứng dụng an toàn dữ liệu

Nhầm “cùng thuộc tính” với “cùng danh tính” đặc biệt nguy hiểm trong bảo mật.

Ví dụ:

> “Hai tài khoản có cùng tên hiển thị và ngày sinh nên chắc là cùng người.”

Kết luận này **không hợp lệ**: nhiều người có thể có các thuộc tính trùng nhau. Tương tự, địa chỉ email có thể thay đổi, được thu hồi hoặc được xác minh theo các quy tắc khác nhau. Nếu hệ thống định nghĩa danh tính tài khoản bằng `account_id` ổn định, thì quá trình cấp quyền phải dựa trên **định danh và trạng thái xác thực/ủy quyền đáng tin cậy**, không dựa vào việc khớp tên hiển thị.

### 17.1. Một quy tắc nghiệp vụ minh họa

Giả sử tiến độ học thuộc về tài khoản với `learner_id`. Khi client gửi yêu cầu:

~~~text
GET /learners/learner-509/progress
~~~

máy chủ phải xác thực danh tính người gọi rồi kiểm tra **người gọi được phép xem tiến độ của `learner-509` hay không**. Việc chuỗi `learner_id` trên đường dẫn **bằng** với một chuỗi trong dữ liệu không tự chứng minh người gọi có quyền truy cập.

Định danh ổn định là điều kiện thuận tiện để **chỉ định đối tượng cần kiểm tra quyền**, không phải bằng chứng ủy quyền.

### 17.2. Không lộ danh tính nội bộ một cách tùy tiện

Không nên gửi `id()` hoặc địa chỉ đối tượng RAM như một dạng ID công khai. Khi công bố ID qua API, cần xem xét phạm vi, khả năng đoán, phân quyền và chính sách lộ thông tin. Một ID khó đoán không thay thế việc kiểm tra quyền; một ID tuần tự cũng không mặc nhiên không an toàn nếu hệ thống kiểm tra quyền đúng, nhưng có thể làm lộ thông tin về quy mô hoặc thứ tự tạo thực thể.

## 18. Những lỗi thiết kế phổ biến

| Lỗi | Ví dụ | Tại sao nguy hiểm? | Cách xử lý |
| --- | --- | --- | --- |
| Dùng `is` thay `==` | Kiểm tra hai chuỗi mã khóa học | Kết quả phụ thuộc danh tính RAM, không phải giá trị. | So giá trị theo quy tắc chuẩn hóa. |
| Nghĩ phép gán là sao chép | `b = a` rồi sửa `a` | `b` có thể cùng trỏ đến đối tượng mutable. | Làm rõ sở hữu; sao chép hoặc dùng bất biến khi cần. |
| Nghĩ sao chép nông là độc lập hoàn toàn | `copy.copy` trên dict có list con | Các đối tượng con vẫn dùng chung tham chiếu. | Chọn độ sâu sao chép theo yêu cầu. |
| Dùng nội dung để thay danh tính | Hai khóa học cùng tiêu đề bị gộp | Có thể xóa/ghi đè thực thể riêng. | Dùng khóa thực thể ổn định. |
| Dùng khóa nghiệp vụ có thể đổi làm ID vĩnh viễn | Dùng tên khóa học làm khóa liên kết | Đổi tên phá quan hệ hoặc lịch sử. | Phân biệt khóa ổn định và thuộc tính hiển thị. |
| Dùng toàn bộ trường làm phép bằng nhau của Entity | Đổi `title` khiến “không còn cùng khóa học” | Nhầm trạng thái với danh tính. | So `course_id` riêng; so snapshot riêng. |
| Dùng so gần đúng làm khóa hash | So float bằng dung sai trong `__eq__` | Có thể không bắc cầu và khó thỏa hợp đồng băm. | Chuẩn hóa/lượng tử hóa hoặc dùng khóa ổn định. |
| Sửa trường quyết định hash khi đối tượng đang là khóa | Thay đổi mã dùng để hash | Tra cứu bảng băm có thể thất bại. | Dùng khóa bất biến, cập nhật qua xây lại cấu trúc. |
| So tên hiển thị để xác định người dùng | Hai người trùng tên | Sai phân quyền, gộp nhầm dữ liệu. | Dùng ID tài khoản và kiểm tra quyền. |
| Dùng `id()` xuyên tiến trình | Lưu ID Python trong cơ sở dữ liệu | Không ổn định qua thời gian/chạy lại. | Cấp ID nghiệp vụ hoặc ID hệ thống bền vững. |
| Dùng `== NULL` trong SQL | Tìm các bản ghi thiếu tiêu đề | Có thể không chọn các hàng mong muốn. | Dùng `IS NULL` và hiểu logic ba giá trị. |
| Gộp các snapshot cùng ID mà bỏ phiên bản | Ghi đè dữ liệu mới bằng bản cache cũ | Mất cập nhật, đọc trạng thái cũ. | Dùng version, điều kiện cập nhật hoặc cơ chế nhất quán. |
| Gộp event ID với entity ID | Xem mọi `CourseRenamed` là cùng một event | Bỏ sót sự kiện hoặc xử lý trùng. | Phân biệt danh tính sự kiện, thực thể và phiên bản. |
| Tưởng hash không bao giờ va chạm | Dùng giá trị hash làm khóa duy nhất | Có thể gộp các giá trị khác nhau. | So bằng nhau khi xử lý va chạm; dùng khóa được bảo đảm duy nhất. |

### 18.1. Lỗi khi dùng `@dataclass` theo mặc định

~~~python
from dataclasses import dataclass


@dataclass
class Course:
    course_id: str
    title: str


first = Course("course-001", "Nhập môn")
second = Course("course-001", "Nhập môn — mới")

assert first != second   # dataclass so cả course_id và title
assert first.course_id == second.course_id
~~~

Nếu mã nghiệp vụ đòi “bằng nhau theo `course_id`”, có thể viết một hàm `same_entity` riêng hoặc thiết kế quy tắc so sánh tùy biến. **Không nên thay đổi `__eq__`** chỉ để một bài kiểm thử thuận tiện hơn nếu các cấu trúc khác (hash, set, cache, ORM) đang phụ thuộc ngữ nghĩa cũ.

### 18.2. Lỗi khi coi thuộc tính hiển thị là danh tính

Ví dụ một bài học được đổi tên từ “Hàm số” sang “Hàm và lời gọi”. Nếu ứng dụng dùng `title` làm khóa dữ liệu tiến độ, việc đổi tên có thể khiến lịch sử học tập bị **đứt liên kết**. Nếu dùng `lesson_id` ổn định, tên chỉ là thuộc tính thay đổi.

Ngược lại, trong một hệ thống chỉ xử lý **từ điển tra nghĩa** mà “từ” chính là đối tượng miền, chuỗi đã chuẩn hóa có thể là một **khóa tự nhiên** hợp lệ. Vấn đề không nằm ở việc “không bao giờ dùng chuỗi làm ID”, mà ở chỗ **chuỗi đó có thật sự là danh tính bền vững theo quy tắc miền hay không**.

## 19. Quy trình quyết định tiêu chí bằng nhau trong một bài toán

Khi thiết kế một mô hình dữ liệu, nên đi theo thứ tự:

**Bước 1 — Xác định điều muốn phân biệt.** Hai **vị trí bộ nhớ**, hai **thực thể nghiệp vụ**, hai **bản chụp trạng thái**, hay hai **giá trị**?

**Bước 2 — Xác định phạm vi thời gian.** So trong cùng một lần chạy, giữa hai lần đọc CSDL, hay giữa các dịch vụ và nhiều năm dữ liệu?

**Bước 3 — Nêu rõ các trường tham gia.** Nếu so giá trị, trường nào là nội dung, trường nào chỉ là metadata như `updated_at` hoặc `version`?

**Bước 4 — Quy định chuẩn hóa.** Nếu so chuỗi, số thực, tiền tệ hoặc thời điểm, cần chuẩn hóa đơn vị, múi giờ, case hoặc Unicode thế nào?

**Bước 5 — Kiểm tra tính chất logic.** Quan hệ có phản xạ, đối xứng, bắc cầu không? Có giá trị đặc biệt như NaN, NULL hoặc dữ liệu thiếu?

**Bước 6 — Kiểm tra hợp đồng dữ liệu.** Nếu dùng làm khóa hash, giá trị có bền vững không và có thỏa “bằng nhau thì cùng hash” không?

**Bước 7 — Kiểm tra danh tính qua các ranh giới.** Nếu dữ liệu được sao chép, serialize, cache hoặc chuyển mạng, khóa nào giúp nhận biết thực thể?

**Bước 8 — Xác định chính sách cập nhật/phiên bản.** Cùng ID nhưng khác version thì có được gộp, ghi đè hay cần phát hiện xung đột?

**Bước 9 — Xác định chi phí.** So từng trường có tốn \(O(n)\) không? Băm hoặc tìm theo chỉ mục có phù hợp dữ liệu và tải không?

**Bước 10 — Viết kiểm thử.** Có các ca bằng giá trị khác tham chiếu, cùng ID khác nội dung, khác ID cùng nội dung, dữ liệu NULL, Unicode, float và bản chụp cũ/mới không?

### 19.1. Một bảng lựa chọn nhanh

| Nhu cầu | So sánh phù hợp |
| --- | --- |
| Kiểm tra hai biến Python có cùng trỏ tới một đối tượng | `a is b` |
| Kiểm tra danh sách có cùng phần tử theo thứ tự | `a == b` với ngữ nghĩa list |
| Kiểm tra hai số tiền là cùng giá trị | So số tiền **và đơn vị tiền tệ** sau chuẩn hóa cần thiết |
| Kiểm tra hai bản chụp nói về cùng khóa học | So `course_id` |
| Kiểm tra hai bản chụp có cùng trạng thái | So các trường được quy định, có thể kèm `version` |
| Kiểm tra yêu cầu cập nhật còn hợp lệ | So ID **và phiên bản dự kiến**, theo cơ chế nhất quán |
| Kiểm tra hai sự kiện chuyển phát có phải cùng một event | So `event_id` theo phạm vi/nguồn đã quy định |
| Loại trùng bản ghi theo nội dung | Dùng quy tắc chuẩn hóa và tiêu chí giá trị riêng |
| Kiểm tra người gọi có quyền truy cập | **Xác thực và ủy quyền**, không chỉ so chuỗi ID |

## 20. Bài tập thực hành có hướng dẫn giải

### Bài 1 — `is` và `==`

**Đề:** Xác định kết quả:

~~~python
a = [3, 5]
b = [3, 5]
c = a

print(a == b)
print(a is b)
print(a == c)
print(a is c)
~~~

**Gợi ý giải:** lần lượt là `True`, `False`, `True`, `True`. `a` và `b` là hai danh sách khác nhau nhưng bằng nhau theo phần tử; `c` cùng tham chiếu đối tượng của `a`.

### Bài 2 — Gán lại và thay đổi tại chỗ

**Đề:** Sau đoạn mã:

~~~python
x = [1, 2]
y = x
x.append(3)
x = [8]
~~~

`x` và `y` có giá trị gì? `x is y` đúng không?

**Gợi ý giải:** `x == [8]`, `y == [1, 2, 3]`, `x is y` sai. `append` đã sửa đối tượng cũ mà `y` trỏ đến; sau đó phép gán `x = [8]` chuyển riêng `x` sang danh sách mới.

### Bài 3 — Sao chép nông

**Đề:** Với:

~~~python
import copy
data = [[1], [2]]
other = copy.copy(data)
data[0].append(9)
~~~

Giá trị của `other` là gì?

**Gợi ý giải:** `other == [[1, 9], [2]]`. Sao chép nông tạo danh sách ngoài mới nhưng hai danh sách con vẫn được tham chiếu chung.

### Bài 4 — Entity hay Value Object?

**Đề:** Phân loại: (a) tài khoản người học, (b) điểm 2D \((x,y)\), (c) một lần đăng ký học, (d) số tiền và loại tiền tệ.

**Gợi ý giải:** trong mô hình quản lý học tập điển hình, (a) và (c) là **Entity** có danh tính ổn định; (b) và (d) là **Value Object** có thể so theo giá trị. Nhưng quyết định cuối cùng phụ thuộc miền: nếu hệ thống quản lý từng “điểm đo” có lịch sử riêng, điểm đo có thể cần danh tính Entity.

### Bài 5 — Cùng ID nhưng khác nội dung

**Đề:** Hai bản ghi có `course_id="CS-101"`, nhưng `title` và `version` khác nhau. Chúng bằng nhau theo tiêu chí nào?

**Gợi ý giải:** cùng **định danh nghiệp vụ** nếu `course_id` là khóa ổn định. Không bằng nhau về **toàn bộ giá trị snapshot**. Nếu cần quyết định bản nào mới hơn, phải dựa trên quy tắc phiên bản đáng tin, không chỉ ID.

### Bài 6 — Bằng nhau và hash

**Đề:** Vì sao hai khóa bằng nhau phải có cùng mã băm, nhưng hai mã băm bằng nhau chưa chắc là cùng khóa?

**Gợi ý giải:** bảng băm dùng mã băm để định vị nhóm lưu trữ. Nếu hai khóa được xem là bằng nhau mà sinh mã băm khác nhau, tra cứu có thể đi sai nhóm. Ngược lại, **va chạm** cho phép các khóa khác nhau cùng mã băm; cấu trúc phải kiểm tra bằng nhau để phân biệt.

### Bài 7 — So số thực gần đúng

**Đề:** Vì sao không nên tự định nghĩa bằng nhau của mọi số thực bằng quy tắc \(|a-b|\le0{,}1\) rồi dùng làm khóa trong `set`?

**Gợi ý giải:** quy tắc này không **bắc cầu**. Chẳng hạn 1,00 gần 1,08; 1,08 gần 1,16; nhưng 1,00 không gần 1,16 theo ngưỡng 0,1. Quan hệ thiếu tính chất cần cho các lớp tương đương ổn định và gây khó khăn cho hợp đồng hash.

### Bài 8 — Unicode

**Đề:** Hai chuỗi Unicode hiển thị giống nhau nhưng so `==` trả `False`. Có thể nguyên nhân là gì?

**Gợi ý giải:** cùng ký tự có thể được biểu diễn bằng mã ghép sẵn hoặc tổ hợp ký tự cơ sở với dấu. Có thể áp dụng một chuẩn Unicode như NFC trước khi so, **nếu đặc tả miền cho phép**. Không nên mặc định xóa dấu hoặc biến đổi nội dung ngoài chính sách đã thống nhất.

### Bài 9 — Serialize qua mạng

**Đề:** Service A gửi JSON biểu diễn khóa học đến Service B. Vì sao B không thể dùng danh tính tham chiếu RAM của A để nhận biết khóa học?

**Gợi ý giải:** khi giải mã JSON, B có đối tượng **mới trong bộ nhớ của B**. Tham chiếu RAM của A không tồn tại theo cùng ý nghĩa ở B. Phải truyền một **định danh nghiệp vụ** như `course_id` và quy định cách diễn giải nó.

### Bài 10 — Khóa tự nhiên và thay đổi tiêu đề

**Đề:** Hệ thống lưu tiến độ học tập với khóa là `lesson_title`. Khi đổi tên bài học, dữ liệu tiến độ bị mất liên kết. Cách mô hình hóa tốt hơn?

**Gợi ý giải:** dùng `lesson_id` ổn định làm khóa tham chiếu và giữ `title` như thuộc tính có thể cập nhật. Nếu có quy tắc đổi/ghép/tách bài học, thiết kế thêm chính sách di chuyển tiến độ phù hợp, không chỉ đổi tên cột.

### Bài 11 — Phân biệt event và entity

**Đề:** Có hai thông điệp `CourseRenamed` cùng `course_id`, nhưng `event_id` khác. Chúng có nhất thiết là cùng một sự kiện không?

**Gợi ý giải:** không. Cùng `course_id` chỉ chứng minh chúng nhắc tới **cùng khóa học** trong phạm vi định danh; `event_id` khác có thể biểu diễn **hai sự kiện khác nhau**. Cần xem `version`, nội dung và chính sách sự kiện để quyết định xử lý, không được tự gộp.

### Bài 12 — Loại trùng đúng mục tiêu

**Đề:** Tập dữ liệu có hai khóa học khác ID nhưng cùng tiêu đề và ba bản chụp của một khóa học cùng ID nhưng khác version. Nếu yêu cầu “mỗi khóa học một bản mới nhất”, nên làm gì?

**Gợi ý giải:** nhóm **theo ID ổn định**, không theo tiêu đề; trong mỗi nhóm chọn bản có **version mới nhất theo quy tắc hệ thống**. Cần xử lý xung đột và bảo đảm version có ý nghĩa tin cậy. Nếu thiếu version hoặc thời điểm đáng tin, không thể suy ra “mới nhất” chỉ từ thứ tự bản ghi tình cờ.

## 21. Khung ghi nhớ cuối bài

~~~text
[ ] Tôi biết đang hỏi về cùng tham chiếu, cùng entity hay cùng giá trị.
[ ] Tôi không dùng "is" để kiểm tra hai chuỗi/số có giá trị bằng nhau.
[ ] Tôi hiểu phép gán tham chiếu khác thao tác sao chép.
[ ] Tôi biết shallow copy vẫn có thể chia sẻ các đối tượng con.
[ ] Tôi đã nêu tiêu chí bằng nhau đúng với từng kiểu dữ liệu.
[ ] Tôi phân biệt ID thực thể với trạng thái, phiên bản và tên hiển thị.
[ ] Tôi đã xem xét tính phản xạ, đối xứng, bắc cầu khi cần gộp nhóm.
[ ] Tôi có quy tắc rõ cho float, NaN, Unicode, NULL và dữ liệu thiếu.
[ ] Nếu dùng dict/set, phép bằng nhau và hash phải nhất quán, ổn định.
[ ] Tôi không dùng id() của Python làm ID lưu trữ bền vững.
[ ] Tôi không giả định serialization giữ danh tính tham chiếu.
[ ] Tôi phân biệt course_id, enrollment_id, event_id, idempotency key.
[ ] Tôi có cơ chế kiểm soát version khi cập nhật dữ liệu dùng chung.
[ ] Tôi dùng định danh để xác định tài nguyên, nhưng vẫn kiểm tra quyền.
[ ] Tôi cân nhắc chi phí so giá trị, băm, sao chép và truy vấn CSDL.
~~~

**Kết luận:** **Danh tính** trả lời câu hỏi *“Đây có phải chính đối tượng/thực thể đó không?”*, còn **bằng nhau theo giá trị** trả lời *“Hai giá trị có tương đương theo quy tắc đã định nghĩa không?”*. Hai đối tượng có thể cùng giá trị mà khác danh tính; một thực thể có thể giữ danh tính qua nhiều lần thay đổi giá trị; và danh tính tham chiếu trong RAM không thay thế được ID bền vững qua mạng hoặc cơ sở dữ liệu.

Phân biệt đúng các tầng này là nền tảng của **mô hình dữ liệu đáng tin cậy**. Nó ảnh hưởng trực tiếp đến tính đúng thuật toán, độ phức tạp so sánh và tra cứu, cấu trúc dữ liệu hash, cách sao chép/bất biến, phiên bản hóa, giao dịch CSDL, idempotency và kiểm tra quyền trong hệ thống thật. Quy tắc nên nhớ là: **hãy xác định chính xác “bằng nhau theo nghĩa nào” trước khi chọn toán tử, khóa hoặc thuật toán để kiểm tra**.
