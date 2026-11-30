# Hàm thuần, tác dụng phụ và tính dễ kiểm chứng

> **Chương:** Hàm và mô-đun  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Hai hàm cùng trả số `15000` có thể rất khác nhau. Một hàm chỉ nhận `price=5000` và `quantity=3`, tính rồi trả kết quả. Hàm khác nhận hai tham số ấy, đồng thời **ghi giao dịch, gửi thông báo và trừ số lượng hàng trong kho**. Nếu gọi hàm thứ nhất hai lần, ta thường chỉ tính lại cùng giá trị; nếu gọi hàm thứ hai hai lần, rất có thể khách bị tính phí hai lần.

Khác biệt ấy dẫn đến ba ý niệm quan trọng: **hàm thuần** (*pure function*) chỉ tạo ra kết quả từ dữ liệu đầu vào theo mô hình đã định; **tác dụng phụ** (*side effect*) là những hiệu ứng có thể quan sát được ngoài giá trị mà hàm trả về; và **tính dễ kiểm chứng** là khả năng phân tích, kiểm thử và lập luận về hành vi của từng thành phần mà không cần mô phỏng toàn bộ môi trường xung quanh.

Hàm thuần không phải lúc nào cũng tốt nhất, vì một chương trình hữu ích phải **đọc tệp, nhận yêu cầu, ghi dữ liệu, giao tiếp qua mạng và thay đổi trạng thái thật**. Mục tiêu của bài này là biết **đặt tính toán thuần ở đâu, cô lập tác dụng phụ ở đâu và kết hợp hai phần ra sao** để chương trình vẫn đúng, có thể bảo trì và dễ kiểm tra.

Sau bài này, bạn có thể:

1. Định nghĩa hàm thuần và **tính thay thế biểu thức** (*referential transparency*) với các giả định phù hợp.
2. Phân biệt phụ thuộc tường minh qua tham số với phụ thuộc ngầm vào thời gian, biến toàn cục, tệp, mạng, cơ sở dữ liệu hoặc bộ sinh ngẫu nhiên.
3. Nhận diện hiệu ứng quan sát được và phân biệt thay đổi biến cục bộ với sửa trạng thái dùng chung.
4. Viết các hàm tính toán không làm biến đổi đầu vào và định nghĩa rõ tiền/hậu điều kiện.
5. Tránh lỗi aliasing, đối số mặc định có thể thay đổi và copy nông trong Python.
6. Tổ chức mô-đun theo nguyên tắc **functional core, imperative shell**: tính toán thuần ở lõi, I/O và điều phối ở biên.
7. Kiểm thử hàm thuần theo ví dụ, thuộc tính và bất biến; kiểm thử thành phần có tác dụng phụ bằng mô hình môi trường phù hợp.
8. Giải thích lợi ích và giới hạn của cache, song song hóa, retry và thiết kế API dựa trên mức độ thuần của thành phần.

## 1. Hàm không chỉ là một đoạn mã có tên

Trong lập trình, một **hàm** đóng gói một hành vi có thể gọi lại. Nhưng để hiểu và kiểm chứng hàm, ta cần xem nó như một **hợp đồng**:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Đầu vào** | Hàm nhận gì? | `unit_price_cents`, `quantity` |
| **Tiền điều kiện** | Khi nào lời gọi hợp lệ? | Giá không âm, số lượng nguyên dương |
| **Đầu ra** | Hàm trả về giá trị nào? | Tổng tiền nguyên đơn vị xu |
| **Hậu điều kiện** | Kết quả phải thỏa gì? | `total = price * quantity` |
| **Tác dụng phụ** | Hàm được phép làm gì ngoài trả kết quả? | Không ghi tệp, không thay đổi đầu vào |
| **Hành vi lỗi** | Đầu vào không hợp lệ thì sao? | Phát sinh `ValueError` theo hợp đồng |

Ví dụ đầu tiên:

~~~python
def line_total_cents(unit_price_cents: int, quantity: int) -> int:
    """Giá không âm và số lượng dương; trả giá nhân số lượng."""
    if type(unit_price_cents) is not int or unit_price_cents < 0:
        raise ValueError("unit price must be a non-negative integer")
    if type(quantity) is not int or quantity <= 0:
        raise ValueError("quantity must be a positive integer")
    return unit_price_cents * quantity


assert line_total_cents(5000, 3) == 15000
assert line_total_cents(0, 2) == 0
~~~

Trong các lần gọi có đầu vào hợp lệ, hàm chỉ tính và trả kết quả. Không có phép ghi vào trạng thái bên ngoài. Cùng hai đối số, kết quả luôn theo cùng một công thức; điều này giúp giải thích tính thuần của hàm.

**Chú ý:** kiểm tra `type(x) is int` là lựa chọn cho hợp đồng **chỉ nhận đúng kiểu `int`**, không nhận `True` làm số lượng dù trong Python `bool` là kiểu con của `int`. Một API khác có thể chọn miền dữ liệu rộng hơn; điều quan trọng là hợp đồng phải thống nhất.

## 2. Hàm thuần (*pure function*) là gì?

Trong cách hiểu thông dụng của lập trình hàm, một hàm được xem là **thuần** khi thỏa hai tính chất cốt lõi:

1. **Kết quả được xác định bởi các đối số và những quy tắc đã cố định của mô hình.** Với cùng đầu vào theo cùng một trạng thái bất biến được thỏa thuận, ta nhận cùng giá trị kết quả.
2. **Không có tác dụng phụ quan sát được ở bên ngoài lời gọi.** Hàm không tự sửa biến toàn cục, đối tượng đầu vào dùng chung, tệp, CSDL, màn hình, trạng thái mạng hoặc tài nguyên bên ngoài.

Có thể hình dung:

\[
f:X\longrightarrow Y,\qquad y=f(x).
\]

Với một giá trị \(x\), lời gọi `f(x)` có thể được hiểu như **giá trị toán học** mà hàm trả về, thay vì một sự kiện làm thế giới bên ngoài thay đổi.

### 2.1. Ví dụ hàm thuần

~~~python
def square(x: int) -> int:
    return x * x


def normalise_name(name: str) -> str:
    return " ".join(name.strip().split()).casefold()


def is_even(n: int) -> bool:
    return n % 2 == 0
~~~

Với các kiểu dữ liệu được giả định đúng, các hàm trên không đọc trạng thái thay đổi bên ngoài và không ghi trạng thái bên ngoài. Cùng giá trị đối số dẫn đến cùng kết quả.

Ví dụ `normalise_name("  Lan   Anh  ")` trả `"lan anh"`, không thay đổi chuỗi truyền vào vì **chuỗi Python là kiểu bất biến** theo cách sử dụng thông thường.

### 2.2. Một hàm không thuần

~~~python
visits = 0


def next_visit_number() -> int:
    global visits
    visits += 1
    return visits
~~~

Lần gọi đầu có thể trả 1, lần gọi sau trả 2. Hàm không nhận đối số, nhưng kết quả phụ thuộc **trạng thái ẩn** là biến `visits`; nó đồng thời thay đổi biến ấy.

~~~python
from datetime import datetime, timezone


def current_year() -> int:
    return datetime.now(timezone.utc).year
~~~

`current_year()` không ghi biến toàn cục, nhưng kết quả vẫn phụ thuộc **đồng hồ ngoài các tham số**. Do đó nó không thuần theo mô hình coi thời gian là một đầu vào cần được nêu tường minh.

### 2.3. “Không thay đổi đầu vào” là điều kiện cần nhưng chưa đủ

Một hàm không sửa đối số nhưng vẫn **gọi API**, **đọc tệp**, **ghi log**, **đọc biến môi trường** hoặc **lấy số ngẫu nhiên từ bộ sinh có trạng thái**. Không thể kết luận nó thuần chỉ từ việc “không thấy phép gán vào tham số”.

Ngược lại, một hàm có thể dùng **biến cục bộ thay đổi được** để tính toán mà vẫn thuần nếu toàn bộ thay đổi đó **không quan sát được từ bên ngoài** và không làm thay đổi dữ liệu chia sẻ.

## 3. Tính thay thế biểu thức (*referential transparency*)

Một biểu thức có **tính thay thế** khi ta có thể thay lần xuất hiện của nó bằng **giá trị tương ứng** mà không thay đổi hành vi quan sát được của chương trình, trong phạm vi mô hình đang xét.

Với `square(4)`:

~~~python
result = square(4) + square(4)
~~~

Ta có thể suy luận:

\[
square(4)+square(4)=16+16=32.
\]

Nếu biểu thức `square(4)` được thay bằng `16` ở mọi nơi, không có hiệu ứng bên ngoài nào bị bỏ sót.

### 3.1. Vì sao biểu thức có tác dụng phụ không thay thế tùy ý được?

~~~python
counter = 0


def bump() -> int:
    global counter
    counter += 1
    return counter


result = bump() + bump()
~~~

Nếu bắt đầu `counter=0`, hai lời gọi có thể trả lần lượt 1 và 2, cho `result=3` và kết thúc với `counter=2`. Ta không thể thay `bump()` bằng “giá trị của lời gọi đầu” ở mọi chỗ: lần gọi thứ hai còn **thay đổi trạng thái**.

### 3.2. Tính dễ suy luận khi ghép hàm

Giả sử:

~~~python
def double(x: int) -> int:
    return 2 * x


def add_three(x: int) -> int:
    return x + 3


def transform(x: int) -> int:
    return add_three(double(x))
~~~

Khi các hàm con thuần, ta có thể suy luận trực tiếp:

\[
transform(x)=2x+3.
\]

Chứng minh một tính chất của `transform` không cần mô phỏng đồng hồ, mạng hay trạng thái CSDL. Nếu `double` lén ghi log hoặc `add_three` đọc cấu hình động, lập luận về **giá trị** có thể vẫn đúng trong một số trường hợp, nhưng việc **thay thế biểu thức** không còn đầy đủ về **hành vi quan sát được**.

### 3.3. Ngoại lệ và tính dừng cần được mô tả

Trong một mô hình có xét lỗi, **việc phát sinh ngoại lệ**, không kết thúc hoặc trả một giá trị có thể ảnh hưởng đến khả năng thay thế và ghép biểu thức. Có các quy ước khác nhau về việc một hàm có thể phát sinh ngoại lệ một cách **xác định** có còn được gọi là “thuần” không.

Để tránh mơ hồ trong bài này:

- Các ví dụ thuần về mặt tính toán có **hợp đồng đầu vào hợp lệ** và kết thúc bình thường, hoặc một cách xử lý lỗi xác định được nêu rõ.
- Một hàm trả kiểu kết quả `Ok(value)`/`Err(reason)` thay vì ném ngoại lệ có thể giúp **đưa lỗi thành giá trị dữ liệu**, dễ ghép bằng biểu thức.
- **Ngoại lệ không tự động là một phép ghi ra bên ngoài**, nhưng bỏ qua luồng lỗi và tính dừng thì chưa phải là chứng minh đầy đủ về hành vi chương trình.

Vì thế, nên phát biểu “thuần **theo hợp đồng và mô hình quan sát nào**” khi cần lập luận hình thức nghiêm ngặt.

## 4. Tác dụng phụ (*side effect*) là gì?

Một tác dụng phụ là **thay đổi hoặc tương tác có thể quan sát được** không chỉ thể hiện qua giá trị trả về của hàm.

| Hành động | Có thể có tác dụng phụ? | Lý do |
|---|---|---|
| Trả `x*x` | Không | Tính từ đối số, không thay đổi thế giới bên ngoài |
| Gán `temp=x+1` cho biến cục bộ | Không nhất thiết | Nếu trạng thái tạm không thoát ra và không được quan sát |
| `items.append(x)` với danh sách do bên gọi giữ | Có | Sửa dữ liệu có thể quan sát sau lời gọi |
| `print(message)` | Có | Ghi ra luồng xuất chuẩn |
| `open(...).read()` | Là tương tác I/O, không thuần theo mô hình chuẩn | Kết quả phụ thuộc nội dung tệp, vị trí đọc và môi trường |
| `write_file(...)` | Có | Ghi trạng thái bên ngoài |
| Gửi HTTP request | Có | Tương tác mạng, có thể gây thay đổi ở dịch vụ khác |
| Chạy `UPDATE` trên CSDL | Có | Sửa dữ liệu lưu trữ |
| Lấy `random.random()` | Không thuần theo mô hình chuẩn | Phụ thuộc và thường cập nhật trạng thái bộ sinh ngẫu nhiên |
| Đọc đồng hồ hệ thống | Không thuần theo mô hình chuẩn | Kết quả phụ thuộc thời gian ẩn |

**Đọc dữ liệu ngoài không nhất thiết sửa dữ liệu ấy**, nhưng vẫn là **hiệu ứng I/O hoặc phụ thuộc ngoài** khiến hàm không thể được coi là ánh xạ chỉ từ các đối số. Khi dùng từ “tác dụng phụ” theo nghĩa hẹp của *thay đổi trạng thái*, đọc tệp không phải một phép ghi; khi phân tích **hàm thuần**, cả đọc I/O lẫn ghi I/O đều thường được đặt ở ranh giới hiệu ứng.

### 4.1. Ghi log cũng là một hiệu ứng

~~~python
def calculate_total_with_print(price: int, qty: int) -> int:
    total = price * qty
    print(f"Total: {total}")  # Hiệu ứng quan sát được.
    return total
~~~

Giá trị trả về vẫn là `price*qty`, nhưng gọi hai lần sẽ **in hai dòng**. Nếu thay lời gọi bằng giá trị số học thuần túy, hiệu ứng in bị mất. Do đó hàm này **không thuần hoàn toàn**.

**Giải pháp thiết kế:** hàm tính trả kết quả, còn bên gọi quyết định có in, ghi log hoặc gửi giá trị tới đâu:

~~~python
def calculate_total(price: int, qty: int) -> int:
    return price * qty


value = calculate_total(5000, 3)
print(f"Total: {value}")  # Hiệu ứng ở ranh giới bên ngoài.
~~~

Mục tiêu không phải “xóa hết `print`”, mà **đặt hiệu ứng tại vị trí được phép và có thể kiểm soát**.

### 4.2. Hàm thuần có thể tạo đối tượng mới

~~~python
def append_copy(items: tuple[int, ...], value: int) -> tuple[int, ...]:
    return items + (value,)


before = (1, 2)
after = append_copy(before, 3)
assert before == (1, 2)
assert after == (1, 2, 3)
~~~

Hàm này **tạo giá trị mới** mà không sửa `before`. Thay đổi giá trị được **trả về** không đồng nghĩa với làm biến đổi trạng thái bên ngoài.

## 5. Biến cục bộ, dữ liệu có thể thay đổi và dữ liệu bất biến

Trong Python, `list` và `dict` là kiểu dữ liệu **có thể thay đổi** (*mutable*), còn `int`, `str` và `tuple` với các phần tử bất biến thường dễ dùng làm dữ liệu **không sửa tại chỗ**.

### 5.1. Thay đổi vùng làm việc nội bộ có thể vẫn thuần

~~~python
def squares(numbers: tuple[int, ...]) -> tuple[int, ...]:
    output = []
    for number in numbers:
        output.append(number * number)
    return tuple(output)


assert squares((2, 3, 4)) == (4, 9, 16)
~~~

Hàm dùng `output.append(...)` nhưng `output` được **tạo mới trong mỗi lần gọi**, không được đưa ra ngoài trước khi tạo thành tuple kết quả. Không bên gọi nào có tham chiếu tới danh sách tạm ấy. Trong mô hình không quan sát phân bổ bộ nhớ, hàm có thể được coi là **thuần về hành vi**.

### 5.2. Sửa trực tiếp tham số làm mất tính thuần

~~~python
def append_in_place(items: list[int], value: int) -> None:
    items.append(value)


data = [1, 2]
append_in_place(data, 3)
assert data == [1, 2, 3]
~~~

`append_in_place` không trả giá trị có ích, nhưng **thay đổi dữ liệu do bên gọi sở hữu**. Nếu gọi hai lần, dữ liệu có thêm hai phần tử. Điều này khác bản thuần:

~~~python
def appended(items: tuple[int, ...], value: int) -> tuple[int, ...]:
    return (*items, value)
~~~

### 5.3. Không nhất thiết phải tránh mọi kiểu mutable

Một hàm có thể nhận danh sách nhưng **chỉ đọc** nó; nó có thể tạo danh sách kết quả mới mà không sửa đầu vào. Tuy nhiên, nếu danh sách đó bị **luồng khác sửa trong lúc tính** hoặc có đối tượng lồng nhau thay đổi, kết quả có thể phụ thuộc trạng thái ẩn. Vì vậy, khi gọi một hàm “thuần” trên dữ liệu mutable, cần quy định **snapshot hoặc yêu cầu dữ liệu ổn định trong lời gọi**.

## 6. Aliasing và sao chép nông: những đường sửa dữ liệu khó nhìn thấy

**Aliasing** là trường hợp hai tên tham chiếu cùng một đối tượng.

~~~python
first = [10, 20]
second = first
second.append(30)

assert first == [10, 20, 30]
~~~

Một hàm sửa `second` cũng làm thay đổi dữ liệu bên gọi có thể quan sát qua `first`. Nếu hợp đồng cam kết **không sửa đầu vào**, chỉ kiểm tra tên biến trong hàm là chưa đủ: phải xem đối tượng thực sự được tham chiếu.

### 6.1. Bẫy copy nông

~~~python
source = {"items": [{"price": 100}]}
copy_data = source.copy()
copy_data["items"][0]["price"] = 500

assert source["items"][0]["price"] == 500
~~~

`dict.copy()` tạo dict ngoài mới nhưng **vẫn tham chiếu** danh sách và dict bên trong. Muốn chuyển dữ liệu lồng nhau thành giá trị ổn định, cần thiết kế rõ chiến lược **đóng gói, chuyển sang dạng bất biến, sao chép sâu có kiểm soát hoặc quyền sở hữu**.

### 6.2. Tham số mặc định có thể thay đổi

~~~python
def add_bad(item, items=[]):
    items.append(item)
    return items


first = add_bad("A")   # ["A"]
second = add_bad("B")  # ["A", "B"], không phải ["B"].
~~~

Trong Python, danh sách mặc định `[]` được **tạo khi định nghĩa hàm**, rồi được tái sử dụng giữa nhiều lần gọi không truyền `items`. Hàm có **trạng thái ẩn qua đối tượng mặc định**.

Sửa nếu muốn một danh sách mới mỗi lần:

~~~python
def add_with_fresh_default(item, items=None):
    if items is None:
        items = []
    items.append(item)
    return items
~~~

Phiên bản này tránh **chia sẻ danh sách mặc định giữa các lần gọi**, nhưng vẫn **sửa tại chỗ** nếu bên gọi truyền một danh sách vào; vì vậy nó chưa phải hàm thuần theo mọi cách dùng.

Nếu muốn giao diện thuần rõ ràng, hãy trả một giá trị mới:

~~~python
def add_pure(item, items: tuple = ()) -> tuple:
    return (*items, item)


assert add_pure("A") == ("A",)
assert add_pure("B") == ("B",)
~~~

### 6.3. `frozen=True` không làm bất biến sâu mọi trường

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Box:
    values: list[int]


box = Box([1, 2])
box.values.append(3)  # Vẫn sửa được danh sách bên trong!
~~~

`frozen=True` bảo vệ phép **gán lại thuộc tính thông thường**, nhưng không tự biến `list` bên trong thành kiểu bất biến. Nếu cần một tập giá trị không đổi, có thể chọn `tuple[int, ...]` và bảo đảm các phần tử của tuple cũng không bị sửa qua tham chiếu khác.

## 7. Phụ thuộc ẩn: thời gian, ngẫu nhiên, cấu hình và dữ liệu lưu trữ

Không phải mọi trạng thái ẩn đều được ghi thành biến `global`. Một hàm có thể phụ thuộc môi trường theo những cách khó thấy hơn:

~~~python
import os


def calculate_price_bad(base_price: int) -> int:
    # Cùng base_price có thể trả kết quả khác vì biến môi trường đổi.
    tax_rate_percent = int(os.environ.get("TAX_RATE_PERCENT", "0"))
    return base_price * (100 + tax_rate_percent) // 100
~~~

Nếu giá trị `TAX_RATE_PERCENT` đổi giữa hai lần gọi, cùng `base_price` có thể cho kết quả khác. Hàm không thuần theo chỉ một đối số `base_price`.

Một phiên bản rõ phụ thuộc hơn:

~~~python
def price_with_tax(base_price: int, tax_rate_percent: int) -> int:
    return base_price * (100 + tax_rate_percent) // 100


assert price_with_tax(10000, 10) == 11000
~~~

Ở đây, **tỷ lệ thuế được đưa thành tham số**. Dưới miền đầu vào hợp lệ và quy tắc làm tròn được xác định, kết quả phụ thuộc tường minh vào các đối số.

**Lưu ý phạm vi:** phép chia nguyên `//100` là một cách làm tròn xuống đối với kết quả không âm; trong phần mềm tính thuế thực cần quy tắc chính thức về **đối tượng chịu thuế, cơ sở tính thuế, đơn vị tiền và làm tròn**. Ví dụ này chỉ minh họa việc tách phụ thuộc, không phải hướng dẫn tính thuế theo một quy định cụ thể.

### 7.1. Đồng hồ: truyền thời điểm làm đầu vào

~~~python
from datetime import datetime, timezone


def is_expired(expires_at: datetime, now: datetime) -> bool:
    if expires_at.tzinfo is None or now.tzinfo is None:
        raise ValueError("datetimes must include time zones")
    return now >= expires_at


expiry = datetime(2030, 1, 1, tzinfo=timezone.utc)
instant = datetime(2029, 12, 31, tzinfo=timezone.utc)
assert is_expired(expiry, instant) is False
~~~

**Phần lõi** xác định hạn sử dụng từ hai giá trị thời gian, không tự đọc đồng hồ. **Bên gọi** có thể lấy `datetime.now(timezone.utc)` một lần rồi truyền vào; như vậy khi kiểm thử, ta dễ cố định thời điểm và kiểm tra các ranh giới.

### 7.2. Ngẫu nhiên: phân biệt “một lần lấy mẫu” và “tính trên mẫu”

~~~python
import random


def random_code_bad() -> int:
    return random.randrange(100000, 1000000)


def format_code(number: int) -> str:
    return f"{number:06d}"
~~~

`random_code_bad` phụ thuộc bộ sinh ngẫu nhiên có trạng thái. `format_code` thuần theo số được truyền vào. Có thể tách **việc lấy mẫu ngẫu nhiên** tại lớp I/O/điều phối và **việc xử lý mẫu** tại lớp tính toán.

Truyền một đối tượng RNG vào hàm giúp **kiểm soát nguồn ngẫu nhiên**, nhưng nếu hàm gọi `rng.randrange()` và cập nhật trạng thái RNG thì **hàm ấy vẫn có hiệu ứng lên đối tượng RNG**. **Dependency injection không tự động biến mọi hàm thành thuần**.

## 8. Tại sao hàm thuần dễ kiểm tra và chứng minh hơn?

Với một hàm thuần có hợp đồng đủ rõ, để kiểm tra lời gọi ta thường chỉ cần:

1. **Giá trị đầu vào** và các tiền điều kiện.
2. **Công thức hoặc thuật toán** của hàm.
3. **Giá trị đầu ra** và hậu điều kiện.

Không cần tạo cơ sở dữ liệu giả, khởi chạy server, cấp quyền truy cập tệp hay điều chỉnh đồng hồ thật chỉ để chứng minh một phép tính đơn thuần.

### 8.1. Tính đúng đắn một phần trong logic Hoare

Có thể dùng ký pháp:

\[
\{P\}\ C\ \{Q\},
\]

với \(P\) là tiền điều kiện, \(C\) là đoạn chương trình và \(Q\) là hậu điều kiện. Theo nghĩa **đúng một phần**, nếu \(P\) đúng và \(C\) kết thúc bình thường thì \(Q\) đúng.

Với hàm tính tổng một dòng:

\[
\begin{aligned}
P:&\ price\ge0,\ quantity>0,\\
C:&\ result\gets price\times quantity,\\
Q:&\ result=price\times quantity\land result\ge0.
\end{aligned}
\]

Khi các phép toán số học tuân theo mô hình đã chọn, hậu điều kiện suy ra trực tiếp từ phép gán và dấu của các đối số.

### 8.2. Không nhầm “thuần” với “đã được chứng minh đúng”

~~~python
def wrong_area(width: int, height: int) -> int:
    return width + height  # Thuần nhưng sai nếu cần diện tích.
~~~

Hàm `wrong_area` có thể hoàn toàn thuần nhưng **không đáp ứng đặc tả diện tích**. Tính thuần làm cho việc kiểm chứng **dễ hơn**, không bảo đảm tự động rằng thuật toán đúng.

Tương tự, một hàm có tác dụng phụ có thể được thiết kế và kiểm chứng rất kỹ. Nó khó suy luận hơn vì cần xét **trạng thái ngoài**, nhưng không đồng nghĩa bản chất nó sai.

### 8.3. Chứng minh ghép hàm

Giả sử hàm thuần A có hợp đồng \(\{P\}\ A\ \{Q\}\), và hàm B có hợp đồng \(\{Q\}\ B\ \{R\}\). Ta có thể ghép A→B và suy ra \(\{P\}\ A;B\ \{R\}\), miễn là những giá trị/trạng thái cần thiết thực sự được chuyển tiếp và không có giả định bên ngoài bị phá.

Lợi thế của các hàm thuần là ít có **hiệu ứng âm thầm** khiến điều kiện `Q` mà A đã bảo đảm trở nên sai ngay trước khi B sử dụng.

## 9. Ví dụ xuyên suốt: lõi tính báo giá thuần

Giả sử một hệ thống bán hàng có chức năng tính báo giá từ **các dòng hàng**, **tỷ lệ giảm giá** và **phí vận chuyển**. Ta muốn có một mô-đun tính toán mà:

- Không đọc giá từ CSDL ngay trong hàm tính.
- Không tự lấy thời điểm hiện tại hoặc cấu hình môi trường.
- Không cập nhật tồn kho, không tạo đơn, không tính phí khách hàng.
- Không sửa những dòng hàng đã nhận.
- Với cùng dữ liệu đầu vào, luôn trả **cùng báo giá** theo công thức đã định.

Đây là phần **lõi nghiệp vụ** thích hợp để viết thuần, trước khi kết nối vào hệ thống có I/O.

### 9.1. Đặc tả bài toán

Mỗi dòng hàng gồm `sku`, `quantity` và `unit_price_cents`. Ta chọn các quy tắc:

1. `sku` là chuỗi không rỗng, `quantity` là số nguyên dương.
2. `unit_price_cents` là số nguyên không âm, tránh dùng số thực nhị phân để cộng số tiền theo đơn vị nhỏ nhất.
3. `discount_bps` là **số điểm cơ bản** (*basis points*) từ 0 đến 10000; 10000 tương ứng 100%.
4. `shipping_cents` là số nguyên không âm.
5. Tổng trước giảm giá bằng **tổng giá từng dòng**.
6. Tiền giảm giá được **làm tròn tới đơn vị xu gần nhất, trường hợp đúng nửa xu làm tròn lên**, cho giá trị không âm.
7. Tổng cuối bằng **tổng trước giảm giá − tiền giảm giá + phí vận chuyển**.

Đối với báo giá, ta **cho phép tuple dòng rỗng**; nếu có phí vận chuyển dương trong trường hợp đó, tổng báo giá vẫn bằng phí theo công thức. Một **đơn hàng đã đặt** có thể yêu cầu ít nhất một dòng, nhưng đó là hợp đồng **khác** của mô-đun đặt hàng.

### 9.2. Mô hình dữ liệu đầu vào/đầu ra ổn định

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Line:
    sku: str
    quantity: int
    unit_price_cents: int

    def __post_init__(self):
        if type(self.sku) is not str or not self.sku.strip():
            raise ValueError("sku must be a non-empty string")
        if type(self.quantity) is not int or self.quantity <= 0:
            raise ValueError("quantity must be a positive integer")
        if (
            type(self.unit_price_cents) is not int
            or self.unit_price_cents < 0
        ):
            raise ValueError("unit price must be non-negative")


@dataclass(frozen=True)
class Quote:
    subtotal_cents: int
    discount_cents: int
    shipping_cents: int
    total_cents: int
~~~

Các trường của `Line` và `Quote` trong ví dụ đều là số nguyên hoặc chuỗi, không phải danh sách/dict có thể sửa. `frozen=True` giảm đường thay đổi thuộc tính trong cách dùng Python thông thường. Nó **không phải cơ chế bảo mật** chống mã cố tình can thiệp nội bộ và không tự đưa ra bất biến nghiệp vụ cho `Quote` nếu ai đó gọi trực tiếp constructor với các số sai.

Chính hàm tính bên dưới là thành phần chịu trách nhiệm tạo `Quote` đúng **theo công thức**.

### 9.3. Hàm tính báo giá

~~~python
def make_quote(
    lines: tuple[Line, ...],
    discount_bps: int,
    shipping_cents: int = 0,
) -> Quote:
    if type(lines) is not tuple or any(type(x) is not Line for x in lines):
        raise TypeError("lines must be a tuple of Line")
    if (
        type(discount_bps) is not int
        or not (0 <= discount_bps <= 10000)
    ):
        raise ValueError("discount_bps must be from 0 to 10000")
    if type(shipping_cents) is not int or shipping_cents < 0:
        raise ValueError("shipping must be non-negative")

    subtotal = sum(
        line.quantity * line.unit_price_cents for line in lines
    )

    # Làm tròn số không âm: (x + 1/2) rồi lấy phần nguyên.
    discount = (subtotal * discount_bps + 5000) // 10000
    total = subtotal - discount + shipping_cents

    return Quote(
        subtotal_cents=subtotal,
        discount_cents=discount,
        shipping_cents=shipping_cents,
        total_cents=total,
    )


items = (
    Line("BOOK-001", 2, 10000),
    Line("PEN-002", 3, 1500),
)
quote = make_quote(items, discount_bps=1000, shipping_cents=1200)
assert quote.subtotal_cents == 24500
assert quote.discount_cents == 2450
assert quote.total_cents == 23250
~~~

**Đơn vị:** `discount_bps=1000` nghĩa là **10%**, vì 1000/10000=0,1. Với `subtotal=24500`, giảm giá là 2450; cộng phí 1200 cho tổng 23250.

Đây là **một quy tắc làm tròn minh họa**, không phải quy tắc thuế hay giảm giá áp dụng cho mọi quốc gia/sản phẩm. Nếu yêu cầu thực tế là làm tròn **trên từng dòng** thay vì làm tròn **trên tổng**, kết quả có thể khác. Hợp đồng phải chọn một cách và viết kiểm thử theo cách ấy.

### 9.4. Vì sao đây là lõi thuần?

`make_quote`:

- Chỉ nhận `lines`, `discount_bps`, `shipping_cents`.
- Chỉ đọc `Line` có các trường thuộc kiểu bất biến theo giả định.
- Không gọi đồng hồ, RNG, tệp, CSDL hay mạng.
- Không sửa đối số hoặc biến toàn cục.
- Tạo các giá trị cục bộ rồi trả một `Quote` mới.

Với cùng các giá trị đối số hợp lệ, nó trả kết quả **bằng nhau về giá trị**. Mỗi lần gọi có thể tạo ra **một đối tượng Quote khác về định danh bộ nhớ**; phép so sánh định danh `is` sẽ phân biệt hai lần phân bổ. Trong phân tích hàm thuần theo giá trị, ta xét **hành vi nội dung** chứ không giả định danh tính của đối tượng mới tạo luôn giống nhau.

### 9.5. Hợp đồng hình thức của `make_quote`

Với \(n=|lines|\), đặt:

\[
S=\sum_{i=0}^{n-1}quantity_i\cdot unitPrice_i.
\]

Tiền giảm giá theo quy tắc đã chọn:

\[
D=\left\lfloor\frac{S\cdot discountBps+5000}{10000}\right\rfloor.
\]

Tổng cuối:

\[
\boxed{T=S-D+shipping.}
\]

Hậu điều kiện của kết quả:

\[
\begin{aligned}
&quote.subtotal=S,\\
&quote.discount=D,\\
&quote.shipping=shipping,\\
&quote.total=T,\quad T\ge0.
\end{aligned}
\]

Vì \(0\le discountBps\le10000\) và \(S\) là số nguyên không âm, quy tắc làm tròn trong ví dụ cho \(0\le D\le S\); cộng `shipping>=0` suy ra \(T\ge0\). Một đặc tả đầy đủ có thể ghi cả **không sửa `lines`**, **bảo toàn thứ tự các dòng** và hành vi lỗi với đầu vào sai miền.

### 9.6. Khả năng thay thế bằng một cách cài đặt khác

Ta có thể thay vòng `sum(... for ...)` bằng vòng `for` cộng dồn, hoặc dùng một thuật toán tối ưu hóa khác, miễn là **mọi đầu vào hợp lệ** cho cùng `Quote` và cùng hành vi về hiệu ứng/lỗi theo hợp đồng.

Điều này minh họa **kiểm chứng mô-đun**: các thành phần khác không cần biết báo giá được tính bằng generator expression hay vòng lặp, chỉ cần tin vào **cam kết đầu vào–đầu ra**.

## 10. Phần có tác dụng phụ: đọc giá, lưu đơn và gửi thông báo

Một hệ thống bán hàng không thể hoạt động nếu chỉ tính báo giá trong bộ nhớ. Nó còn phải **đọc dữ liệu thật**, **lưu giao dịch** và có thể **gửi thông báo**. Các thao tác ấy có tác dụng phụ hoặc phụ thuộc môi trường.

Ta có thể thiết kế luồng:

~~~text
HTTP request
    |
    v
Đọc danh mục/đơn giá từ CSDL  ----> snapshot dữ liệu
    |                                  |
    |                                  v
    |                            make_quote(...)
    |                                  |
    |                           Quote (giá trị)
    |                                  |
    v                                  v
Kiểm tra quyền, điều kiện mua ---> Ghi đơn và giữ tồn kho
                                         |
                                         v
                                  Phát sự kiện / phản hồi
~~~

**Phần tính toán thuần** thường nằm trong khung `make_quote(...)`; việc đọc/ghi, xác thực và điều phối nằm ở **lớp hiệu ứng**.

### 10.1. Ví dụ điều phối ở mức mã giả

~~~python
def create_order(request, repository, notifier):
    # IMPURE: đọc dữ liệu ngoài và phụ thuộc trạng thái kho.
    lines = repository.load_priced_lines(request)

    # PURE CORE: chỉ tính từ snapshot dữ liệu truyền vào.
    quote = make_quote(
        lines,
        discount_bps=request.discount_bps,
        shipping_cents=request.shipping_cents,
    )

    # IMPURE: giao dịch ghi đơn, giữ hàng và trả kết quả thực.
    order_id = repository.commit_order(request, lines, quote)

    # IMPURE: gửi thông báo; có thể thất bại sau khi đã ghi đơn.
    notifier.order_created(order_id)
    return order_id
~~~

Đây là **mã giả Python có giao diện phụ thuộc do ứng dụng định nghĩa**, không phải một chương trình hoàn chỉnh để chạy độc lập. Nó **chưa cung cấp** bảo đảm về giao dịch, giá không đổi trong khi đặt hàng, xử lý lỗi gửi thông báo hoặc idempotency khi yêu cầu được gửi lại.

Điều quan trọng của ví dụ là **nhận diện nơi có hiệu ứng**. Việc chia hàm không tự giải quyết các vấn đề này, nhưng giúp đặt các **nghĩa vụ kiểm tra** vào ranh giới phù hợp.

### 10.2. Functional core, imperative shell

Mô hình **functional core, imperative shell** có thể hiểu:

| Phần | Nhiệm vụ | Ví dụ |
|---|---|---|
| **Functional core** | Biến dữ liệu đầu vào thành dữ liệu đầu ra một cách xác định | Tính báo giá, kiểm tra quy tắc tĩnh, lập kế hoạch phân bổ |
| **Imperative shell** | Đọc/ghi thế giới bên ngoài, điều phối hiệu ứng | HTTP endpoint, DB repository, gửi email, lấy giờ |

**Shell không nhất thiết chỉ có vài dòng mã.** Với hệ thống phức tạp, nó có thể phải quản lý giao dịch, timeout, retry, khóa đồng thời, quyền truy cập và giám sát. Điều quan trọng là các phép tính có thể thuần được **tách khỏi đường thực hiện hiệu ứng**, để chúng dễ kiểm chứng riêng.

### 10.3. Đặt hiệu ứng ở biên không làm chúng biến mất

Nếu `create_order` gọi `repository.commit_order`, cả hàm `create_order` **vẫn không thuần**, cho dù `make_quote` thuần. **Tính thuần không tự động lan từ một hàm con lên hàm bao ngoài** khi hàm bao ngoài có I/O.

Hệ thống vẫn cần kiểm thử tích hợp và ràng buộc bảo vệ dữ liệu thật. Tách lõi thuần chỉ giúp ta **cô lập phạm vi suy luận**.

## 11. Kiểm thử hàm thuần: đầu vào, đầu ra và các thuộc tính

### 11.1. Kiểm thử ví dụ cụ thể

~~~python
def test_make_quote_examples():
    lines = (Line("A", 2, 1000), Line("B", 1, 500))

    no_discount = make_quote(lines, discount_bps=0, shipping_cents=0)
    assert no_discount.subtotal_cents == 2500
    assert no_discount.discount_cents == 0
    assert no_discount.total_cents == 2500

    free_items = make_quote(lines, discount_bps=10000, shipping_cents=300)
    assert free_items.discount_cents == 2500
    assert free_items.total_cents == 300

    empty = make_quote((), discount_bps=0, shipping_cents=0)
    assert empty.total_cents == 0
~~~

Các `assert` này minh họa **kỳ vọng có thể tự kiểm tra**. Chúng không phải báo cáo đã chạy kiểm thử trong quá trình biên soạn bài.

Vì không cần CSDL hay mạng, mỗi kiểm thử có thể:

1. Tạo đầu vào.
2. Gọi hàm.
3. So sánh đầu ra với kết quả mong đợi.

Khi test thất bại, nguyên nhân thường nằm trong dữ liệu test, đặc tả hoặc phép tính, thay vì một dịch vụ bên ngoài không sẵn sàng.

### 11.2. Kiểm thử ca biên

| Ca | Đầu vào | Kỳ vọng |
|---|---|---|
| Không có dòng | `lines=()`, phí 0 | Báo giá 0 |
| Giá 0 | Dòng có giá 0 | Hợp lệ, subtotal có thể 0 |
| Số lượng 0 | `Line("A",0,100)` | Từ chối theo hợp đồng |
| Giá âm | `Line("A",1,-100)` | Từ chối |
| Giảm giá 0% | `discount_bps=0` | Không giảm |
| Giảm giá 100% | `discount_bps=10000` | Phần hàng được giảm hết |
| Giảm giá ngoài miền | `discount_bps=10001` | Từ chối |
| Phí âm | `shipping_cents=-1` | Từ chối |
| Sai kiểu | `quantity=True` | Từ chối theo hợp đồng đã chọn |

### 11.3. Kiểm thử theo tính chất (*property-based testing*)

Ngoài các ví dụ, ta còn có thể phát biểu những **tính chất cho mọi dữ liệu hợp lệ**:

\[
\begin{aligned}
&subtotal\ge0,\\
&0\le discount\le subtotal,\\
&total=subtotal-discount+shipping,\\
&total\ge0.
\end{aligned}
\]

Trong trường hợp **không giảm giá và không phí**, ta còn có:

\[
makeQuote(lines,0,0).total=
\sum_{line\in lines}quantity(line)\cdot price(line).
\]

Ví dụ kiểm tra một phần các tính chất:

~~~python
def check_quote_properties(lines, bps, shipping):
    quote = make_quote(lines, bps, shipping)
    assert quote.subtotal_cents >= 0
    assert 0 <= quote.discount_cents <= quote.subtotal_cents
    assert quote.total_cents == (
        quote.subtotal_cents - quote.discount_cents + shipping
    )
    assert quote.total_cents >= 0
~~~

Một công cụ tạo dữ liệu kiểm thử có thể thử nhiều tuple `Line`, tỷ lệ giảm giá và phí hợp lệ. Điều này giúp **phát hiện lỗi** nhưng không thay thế chứng minh tổng quát.

### 11.4. Tính chất biến đổi (*metamorphic property*)

Với báo giá có **giảm giá 0%** và phí vận chuyển **0**, thay đổi **thứ tự các dòng** không làm thay đổi tổng:

~~~python
def test_order_independent_without_discount():
    a = Line("A", 1, 1000)
    b = Line("B", 2, 2000)
    left = make_quote((a, b), 0, 0).total_cents
    right = make_quote((b, a), 0, 0).total_cents
    assert left == right == 5000
~~~

Tính chất ấy đến từ tính **giao hoán của phép cộng** trên số nguyên. Trong những phép tính có **làm tròn từng dòng** hoặc tích lũy số thực dấu phẩy động, một số phép biến đổi tưởng tương đương có thể cho kết quả khác; không được dùng tính chất biến đổi khi chưa kiểm tra mô hình số học.

## 12. Kiểm thử thành phần có tác dụng phụ: phải kiểm soát môi trường

Với hàm gửi email hoặc ghi đơn hàng, đầu ra có thể là `None` trong khi công việc chính là **thay đổi trạng thái bên ngoài**. Kiểm thử chỉ so sánh giá trị trả về không đủ.

Ta cần xem các câu hỏi:

- Hàm có **gửi đúng một yêu cầu** tới dịch vụ không?
- Nội dung yêu cầu có đúng không?
- Nếu dịch vụ trả lỗi, hàm có thực hiện hành vi được quy định không?
- Nếu thao tác thành công nhưng phản hồi bị mất, cơ chế **thử lại** có tạo tác động trùng không?
- Có bảo vệ dữ liệu của người dùng khác và giữ trạng thái nhất quán không?

### 12.1. Fake repository minh họa

~~~python
class FakeRepository:
    def __init__(self):
        self.saved = []

    def save_quote(self, quote):
        self.saved.append(quote)
        return len(self.saved)


def save_computed_quote(lines, bps, shipping, repository):
    quote = make_quote(lines, bps, shipping)
    return repository.save_quote(quote)


def test_save_computed_quote():
    fake = FakeRepository()
    result_id = save_computed_quote(
        (Line("A", 1, 1000),), 0, 0, fake
    )
    assert result_id == 1
    assert len(fake.saved) == 1
    assert fake.saved[0].total_cents == 1000
~~~

`FakeRepository` giúp ta kiểm tra **hàm điều phối có gọi phương thức lưu và truyền dữ liệu đúng không**. Nó không chứng minh repository thật có giao dịch đúng, không bị lỗi kết nối hoặc không ghi trùng dưới đồng thời.

### 12.2. Mock, fake và kiểm thử tích hợp

| Phương pháp | Dùng để kiểm tra | Giới hạn |
|---|---|---|
| **Unit test lõi thuần** | Công thức và bất biến trên dữ liệu đầu vào | Không thử I/O thật |
| **Fake repository** | Tương tác đơn giản và trạng thái ghi trong bộ nhớ | Có thể không giống hành vi DB thật |
| **Mock** | Số lần gọi, đối số và thứ tự tương tác dự kiến | Dễ phụ thuộc vào chi tiết triển khai |
| **Integration test** | Tương tác với CSDL, mạng hoặc dịch vụ trong môi trường thử | Chậm hơn, cần quản lý môi trường |
| **End-to-end test** | Luồng người dùng đi qua nhiều thành phần | Khó định vị nguyên nhân và bao phủ toàn bộ trường hợp |

Một hệ thống tin cậy thường cần **nhiều tầng bằng chứng**, không chỉ một loại kiểm thử.

## 13. Dependency injection giúp kiểm soát phụ thuộc

**Dependency injection** là kỹ thuật cung cấp các phụ thuộc từ bên ngoài cho hàm hoặc đối tượng, thay vì để nó tự tạo/đọc phụ thuộc toàn cục.

Ví dụ, thay vì:

~~~python
from datetime import datetime, timezone


def is_subscription_expired_bad(expires_at):
    return datetime.now(timezone.utc) >= expires_at
~~~

ta có thể viết:

~~~python
def is_subscription_expired(expires_at, now):
    return now >= expires_at
~~~

Hàm thứ hai cho phép **cố định thời gian trong kiểm thử**; việc đọc đồng hồ xảy ra bên ngoài. Nó còn làm phụ thuộc vào thời điểm trở nên **hiển thị trong chữ ký hàm**.

### 13.1. Đưa hàm lấy thời gian vào như dependency

Một cách khác:

~~~python
def notify_if_expired(expires_at, clock, notifier):
    now = clock()
    if now >= expires_at:
        notifier.send("Subscription expired")
~~~

`clock` và `notifier` được cung cấp từ ngoài nên dễ thay bằng fake. Nhưng **`notify_if_expired` không trở thành thuần**: nó vẫn gọi đồng hồ và có thể gửi thông báo. Dependency injection làm **hiệu ứng dễ kiểm soát và kiểm thử**, không xóa hiệu ứng.

### 13.2. Khi nên truyền “giá trị” thay vì “dịch vụ”

Nếu nghiệp vụ chỉ cần biết “đã hết hạn chưa?”, truyền **`now` là giá trị** thường giúp hàm thuần hơn. Nếu nghiệp vụ phải liên tục lấy giờ trong một quá trình dài, truyền **dịch vụ `clock`** có thể phù hợp; hàm điều phối sẽ không thuần nhưng phụ thuộc được quản lý rõ.

**Quy tắc hữu ích:** tách hàm **đọc dữ liệu ngoài** khỏi hàm **ra quyết định từ dữ liệu đã đọc**, khi đặc tả cho phép.

## 14. Hợp đồng mô-đun: phân biệt API tính toán với API có hiệu ứng

Một mô-đun không chỉ là tệp chứa nhiều hàm. Nó còn xác định **giao diện công khai**, dữ liệu nào được sở hữu và tác dụng phụ nào người gọi phải dự kiến.

Ví dụ tách trách nhiệm:

~~~text
pricing/
  domain.py       → Line, Quote và make_quote (tính toán)
  repository.py   → đọc/ghi dữ liệu giá hoặc báo giá
  service.py      → điều phối tính toán và I/O
  api.py          → xử lý HTTP request/response
~~~

Sơ đồ chỉ là **đề xuất tổ chức**, không yêu cầu tạo các tệp này trong bài học.

### 14.1. Giao diện nên công bố hiệu ứng

Tên hàm và hợp đồng nên cho người dùng biết hành vi:

| Hàm | Giá trị trả về | Hiệu ứng/điều kiện cần ghi rõ |
|---|---|---|
| `make_quote(lines,bps,shipping)` | `Quote` | Không ghi trạng thái ngoài |
| `load_product(sku)` | Thông tin sản phẩm | Đọc từ CSDL, có thể lỗi hoặc dữ liệu đổi |
| `save_order(order)` | Mã đơn hoặc lỗi | Ghi CSDL; cần cam kết giao dịch |
| `send_confirmation(order_id)` | Trạng thái gửi | I/O mạng; có thể timeout |
| `reserve_stock(sku,qty)` | Kết quả giữ hàng | Cập nhật tồn kho; phải bảo vệ bất biến |

Tên `get_price` có thể gây hiểu nhầm nếu nó **đồng thời thanh toán**. Ranh giới chức năng nên đủ rõ để người gọi không vô tình kích hoạt một tác dụng phụ đắt tiền.

### 14.2. Chú ý chi phí và hiệu ứng lúc import mô-đun

Trong Python, mã cấp mô-đun có thể chạy khi mô-đun được **import lần đầu trong tiến trình**. Nếu một tệp tự mở kết nối, gửi yêu cầu hoặc thay đổi cơ sở dữ liệu ngay khi import, việc chỉ **sử dụng một hàm thuần** trong mô-đun đó cũng có thể kích hoạt tác dụng phụ lúc khởi tạo.

Một cách giảm bất ngờ là đặt việc kết nối hoặc khởi chạy dịch vụ trong **hàm khởi tạo rõ ràng** hoặc lớp điều phối, tránh I/O không cần thiết ở cấp mô-đun. Tuy nhiên, có những mô-đun cần thiết lập tài nguyên lúc tải; khi ấy phải ghi rõ hợp đồng và quản lý vòng đời.

## 15. Tính thuần và lập luận về chương trình đồng thời

Nếu một hàm chỉ đọc các **giá trị đầu vào bất biến** và không ghi trạng thái dùng chung, nhiều luồng có thể gọi nó với cùng hoặc khác dữ liệu mà không gây **race condition do chính hàm đó sửa dữ liệu chung**.

Điều này giúp **song song hóa phần tính toán**: nhiều công việc tính báo giá độc lập có thể phân chia mà không cần khóa cho trạng thái trong hàm thuần.

### 15.1. Nhưng không tự động có hiệu năng song song

Hàm thuần giúp **lý luận về độc lập dữ liệu**, không bảo đảm chạy nhiều luồng Python CPU-bound sẽ nhanh hơn trên mọi trình thông dịch. Ví dụ, các giới hạn runtime như GIL trong một số cấu hình CPython, chi phí chuyển dữ liệu và tạo tiến trình có thể ảnh hưởng hiệu năng.

Tương tự, nếu hàm đọc một danh sách đang bị luồng khác sửa, đầu vào thực chất **không bất biến trong thời gian thực thi**, nên kết luận “thuần và an toàn” không còn áp dụng cho cách sử dụng ấy.

### 15.2. Tác dụng phụ gây phụ thuộc thứ tự

~~~python
balance = 100


def debit(amount):
    global balance
    if balance >= amount:
        balance -= amount
        return True
    return False
~~~

Hai luồng cùng gọi `debit(80)` có thể tạo lỗi do thao tác kiểm tra–cập nhật không nguyên tử trong mô hình có xen kẽ; không được suy rằng `if balance >= amount` tự bảo vệ bất biến số dư không âm.

Ngược lại, một phép tính thuần như `new_balance = old_balance - amount` dễ chứng minh bằng số học, nhưng để áp dụng kết quả **vào trạng thái dùng chung** vẫn cần cơ chế cập nhật nguyên tử, khóa hoặc giao dịch phù hợp.

**Kết luận:** đưa công thức ra lõi thuần giúp cô lập phần tính, nhưng **an toàn đồng thời nằm ở ranh giới sở hữu và cập nhật trạng thái**.

## 16. Tính thuần, thử lại yêu cầu và idempotency

Một phép tính thuần:

~~~python
make_quote(lines, bps, shipping)
~~~

được gọi nhiều lần với cùng đầu vào cho **cùng giá trị** theo hợp đồng; không làm trừ thêm hàng hay tạo thêm đơn.

Một thao tác có hiệu ứng:

~~~text
charge_card(payment_id, amount)
~~~

có thể làm thay đổi trạng thái tại hệ thống thanh toán. Nếu gửi hai lần, kết quả phụ thuộc **hợp đồng của API thanh toán**, không thể suy ra từ tên hàm rằng chỉ tính tiền một lần.

### 16.1. Idempotency là gì?

Một thao tác **idempotent** khi thực hiện lại cùng thao tác theo hợp đồng đem đến **trạng thái hiệu lực tương đương** với thực hiện một lần, trong phạm vi được quy định.

Ví dụ trên một trạng thái đơn giản, lệnh “đặt trạng thái thành `PAID`” có thể idempotent nếu mọi lần đều đặt cùng một giá trị và không phát sinh hiệu ứng phụ khác; lệnh “tăng số lượt thanh toán thêm một” thường **không idempotent**.

**Idempotent không đồng nghĩa thuần.** Một thao tác `PUT` cập nhật bản ghi có thể làm thay đổi CSDL, nên không thuần, nhưng vẫn có thể được thiết kế để lần gửi lại **không tạo thêm hiệu ứng nghiệp vụ**.

### 16.2. Vì sao retry đòi hỏi hợp đồng riêng?

~~~text
Client                 Server
  | --- charge(123) ---> |
  |                      | commit thanh toán
  | <--- mạng lỗi ------ X
  |
  | --- charge(123) ---> |  thử lại
~~~

Client không biết lần đầu đã commit hay chưa. Nếu server không nhận diện **một giao dịch logic** bằng khóa idempotency và cập nhật kiểm soát trùng, retry có thể tính phí hai lần.

Hàm thuần trong luồng giúp tính lại **số tiền** một cách ổn định, nhưng không thể thay thế **cơ chế xác nhận, giao dịch và chống trùng** tại dịch vụ thanh toán.

### 16.3. Thứ tự hiệu ứng là một phần hợp đồng

Nếu một quy trình gọi:

~~~text
Ghi đơn → Thanh toán → Gửi xác nhận
~~~

thì lỗi giữa các bước dẫn tới trạng thái khác với:

~~~text
Thanh toán → Ghi đơn → Gửi xác nhận
~~~

Không thể tự ý **hoán đổi** hai thao tác có hiệu ứng như cách hoán đổi các phép cộng thuần. Phải thiết kế trạng thái trung gian, phục hồi, bù trừ hoặc giao dịch theo quy tắc nghiệp vụ.

## 17. Memoization và cache: tối ưu dựa trên tính xác định

Nếu một phép tính phụ thuộc chỉ vào dữ liệu đầu vào, việc lưu **kết quả đã tính** để dùng lại cho cùng đầu vào có thể tiết kiệm thời gian.

~~~python
from functools import lru_cache


@lru_cache(maxsize=None)
def fibonacci(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n < 2:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)


assert fibonacci(10) == 55
~~~

Fibonacci từ các số nguyên n không âm là hàm toán học xác định; mỗi `F(k)` có thể dùng lại. Đây là một ví dụ quen thuộc về **memoization** và quy hoạch động.

### 17.1. Cache là trạng thái nội bộ, sao vẫn gần “thuần”?

`lru_cache` **cập nhật một cache nội bộ**. Nếu chỉ quan sát **giá trị trả về** với cùng đầu vào, kết quả của `fibonacci` vẫn đúng và có thể dùng như một phép tính thuần về giá trị. Nhưng nếu mô hình quan sát **thời gian chạy, mức dùng bộ nhớ hoặc trạng thái cache**, ta không thể nói mọi tác động là hoàn toàn không quan sát được.

Trong thiết kế hệ thống, thường phân biệt:

- **Hàm toán học thuần** mà kết quả không phụ thuộc trạng thái ngoài.
- **Cài đặt có cache nội bộ** nhưng bảo toàn hành vi giá trị của hàm thuần dưới các giả định về khóa và dữ liệu.

Sự phân biệt này giúp tận dụng cache mà không giấu các hệ quả vận hành khi cần phân tích tài nguyên.

### 17.2. Không cache tùy tiện hàm có phụ thuộc ngoài

~~~python
def price_from_database(sku):
    return db.query_price(sku)
~~~

Nếu giá trong CSDL thay đổi, cache kết quả cũ của `price_from_database("A")` có thể làm ứng dụng dùng giá **lỗi thời**. Muốn cache đúng, cần **chính sách hết hạn, phiên bản dữ liệu hoặc vô hiệu hóa cache** phù hợp với hợp đồng.

**Không nên giả định cache làm một hàm phụ thuộc CSDL trở thành hàm thuần.** Nó chỉ thay đổi cách lưu và tái sử dụng **kết quả quan sát được ở một thời điểm**, trong khi nguồn sự thật vẫn có thể thay đổi.

### 17.3. Phân tích chi phí sau memoization

Với Fibonacci đệ quy trực tiếp, cùng trạng thái được tính nhiều lần. Với memoization, mỗi trạng thái cần thiết chỉ tính một lần trong mô hình tra cache hằng số, nên số lời gọi tính thực sự cho `F(0)..F(n)` tăng tuyến tính theo n.

Tuy nhiên, trên Python:

- Số Fibonacci có **số bit tăng theo n**; cộng số nguyên lớn không phải luôn hằng số nếu đếm chi phí theo bit.
- Đệ quy sâu có thể vượt giới hạn của trình thông dịch.
- Cache cần bộ nhớ và phải giữ khóa/kết quả đủ ổn định để dùng lại.

Vì vậy, bậc \(O(n)\) thường được hiểu là **số trạng thái và số phép cộng** trong mô hình số học đơn vị, không phải một phát biểu tuyệt đối về mọi chi phí máy thực.

## 18. Xử lý lỗi: lỗi có thể là dữ liệu

Trong một số chức năng, không tìm thấy giá trị hoặc không thực hiện được phép tính là **một kết quả hợp lệ của nghiệp vụ**, không nhất thiết là lỗi hạ tầng.

Ví dụ, chia hai số nguyên để tìm **thương nguyên chính xác** có thể thất bại nếu mẫu số bằng 0 hoặc phép chia không hết:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class DivisionError:
    reason: str


def exact_divide(a: int, b: int) -> int | DivisionError:
    if type(a) is not int or type(b) is not int:
        return DivisionError("INVALID_TYPE")
    if b == 0:
        return DivisionError("DIVISION_BY_ZERO")
    if a % b != 0:
        return DivisionError("NOT_DIVISIBLE")
    return a // b


assert exact_divide(12, 3) == 4
assert exact_divide(7, 2) == DivisionError("NOT_DIVISIBLE")
assert exact_divide(7, 0) == DivisionError("DIVISION_BY_ZERO")
~~~

Hàm không ghi trạng thái bên ngoài và kết quả phụ thuộc vào cặp số đầu vào. Cả giá trị `int` lẫn `DivisionError` đều được trả như **dữ liệu**, nên bên gọi có thể phân nhánh theo loại kết quả.

### 18.1. Lợi ích của kết quả có phân loại

Hợp đồng trả kiểu “thành công hoặc thất bại” giúp:

- Liệt kê rõ những trường hợp mà bên gọi phải xử lý.
- Kiểm thử đường lỗi như kiểm thử đường thành công.
- Giữ phần quyết định nghiệp vụ gần với **phép biến đổi dữ liệu**.
- Tránh dùng `None` cho nhiều nguyên nhân thất bại khác nhau mà không giải thích.

Ví dụ có thể quy định:

~~~text
Result = Ok(value) | Err(reason)
~~~

Đây là **ký pháp ý tưởng**; một ngôn ngữ có thể hỗ trợ kiểu tổng (*sum type*), trong khi Python có thể mô phỏng bằng union của dataclass, enum hoặc cấu trúc kết quả khác.

### 18.2. Không phải mọi lỗi nên biến thành giá trị

Lỗi hết bộ nhớ, hỏng thiết bị lưu trữ, mất kết nối mạng hoặc lỗi lập trình không nhất thiết phù hợp với cùng kiểu lỗi nghiệp vụ như “không chia hết”. Một API nên phân biệt:

| Loại | Ví dụ | Chính sách có thể có |
|---|---|---|
| **Dữ liệu sai miền** | `quantity=-1` | Từ chối có thông báo rõ ràng |
| **Kết quả hợp lệ nhưng không có** | Không tìm thấy sản phẩm | Trả `None` hoặc `NotFound` theo hợp đồng |
| **Điều kiện nghiệp vụ không thỏa** | Không đủ tồn kho | Trả kết quả từ chối có cấu trúc |
| **Hạ tầng thất bại** | Timeout DB, mất mạng | Báo lỗi, phục hồi hoặc thử lại có kiểm soát |
| **Lỗi lập trình** | Vi phạm bất biến nội bộ | Phát hiện, ghi nhận và khắc phục |

Trong trường hợp dùng ngoại lệ, một hàm tính toán vẫn có thể được phân tích theo **hợp đồng xác định cả kết quả bình thường và nhánh lỗi**. Nhưng muốn gọi nó “thuần” theo nghĩa mạnh phải nêu rõ **mô hình quan sát ngoại lệ**. Đừng dùng nhãn “thuần” để ngầm bỏ qua hậu quả của việc ném lỗi.

## 19. Tính thuần không tự bảo đảm hiệu năng tốt

Hàm thuần và hàm có tác dụng phụ được phân biệt bởi **ngữ nghĩa và hiệu ứng**, không phải bởi độ phức tạp.

~~~python
def append_to_tuple(items: tuple[int, ...], x: int) -> tuple[int, ...]:
    return items + (x,)
~~~

Hàm `append_to_tuple` có thể được xem là thuần theo giá trị, nhưng để tạo tuple mới từ n phần tử, Python phải tạo đối tượng mới và sao chép các tham chiếu. Chi phí thời gian và bộ nhớ cho một lần nối thường là **\(\Theta(n)\)**.

Trong khi đó:

~~~python
def append_to_list(items: list[int], x: int) -> None:
    items.append(x)
~~~

là thao tác **có tác dụng phụ trên danh sách đầu vào**, nhưng việc thêm cuối một Python list thông thường có chi phí **trung bình dàn trải \(O(1)\)** theo mô hình bộ nhớ động.

### 19.1. Không chọn thiết kế chỉ dựa trên nhãn thuần/không thuần

Nếu cần thêm một triệu phần tử, tạo lại tuple ở mỗi lần thêm có thể dẫn tới tổng công việc **bậc hai**. Một cách hợp lý hơn:

1. Tạo **danh sách cục bộ mới** trong hàm.
2. Thêm tất cả phần tử cần thiết vào danh sách ấy.
3. Chuyển sang `tuple` **một lần** khi trả kết quả.

~~~python
def build_sequence(values: tuple[int, ...]) -> tuple[int, ...]:
    result = []
    for value in values:
        result.append(value * 2)
    return tuple(result)
~~~

Trong mô hình phần tử số nguyên độ rộng cố định, cách này có thời gian **\(\Theta(n)\)** và bộ nhớ phụ \(O(n)\). Thay đổi danh sách `result` là nội bộ nên không phá tính thuần quan sát được.

### 19.2. Cấu trúc dữ liệu bất biến chia sẻ cấu trúc

Một số cấu trúc dữ liệu chức năng (*persistent data structures*) có thể tạo “phiên bản mới” mà **chia sẻ những phần cấu trúc không đổi** với phiên bản cũ. Chúng giúp tránh sao chép toàn bộ trong nhiều thao tác, nhưng cần thiết kế phức tạp hơn và có những đánh đổi về phân bổ, cache và truy cập.

Vì vậy, không nên suy rằng:

- Thuần luôn chậm hơn vì phải sao chép.
- Không thuần luôn nhanh hơn vì sửa tại chỗ.
- Chỉ dùng tuple/dict bất biến là tự tối ưu bộ nhớ.

**Cần phân tích cấu trúc dữ liệu và phép toán cụ thể.**

### 19.3. Ranh giới I/O thường chi phối thời gian thực

Nếu `make_quote` mất rất ít phép toán nhưng `repository.load_priced_lines` gọi qua mạng mất nhiều thời gian, tối ưu vài phép cộng trong lõi có thể không cải thiện độ trễ đáng kể.

Ngược lại, với hàng triệu dòng dữ liệu cần tính giá, độ phức tạp của lõi vẫn quan trọng. Các phép đọc tệp, truy vấn CSDL, truyền mạng, phân bổ và khóa đồng thời cần được đo bằng profiling/benchmark trong môi trường đại diện.

## 20. Liên hệ với hệ điều hành, mạng và cơ sở dữ liệu

### 20.1. Hệ điều hành: I/O là giao tiếp với tài nguyên ngoài

Khi chương trình đọc tệp, yêu cầu thời gian hệ thống hoặc ghi vào thiết bị, nó phải giao tiếp qua các cơ chế do hệ điều hành và runtime cung cấp. Các thao tác này có thể:

- Thất bại vì quyền truy cập hoặc tài nguyên không tồn tại.
- Có độ trễ biến động do bộ nhớ đệm, đĩa và lịch CPU.
- Trả dữ liệu khác giữa hai lần gọi vì môi trường đã thay đổi.

Một hàm **phân tích nội dung tệp** có thể được viết thuần:

~~~python
def count_nonempty_lines(text: str) -> int:
    return sum(1 for line in text.splitlines() if line.strip())
~~~

Hàm **đọc tệp** không thuần theo mô hình chuẩn:

~~~python
def count_lines_in_file(path: str) -> int:
    with open(path, encoding="utf-8") as handle:
        content = handle.read()
    return count_nonempty_lines(content)
~~~

Tách hai phần giúp kiểm tra thuật toán đếm bằng những chuỗi đã cho mà không phải tạo tệp thật. Còn thao tác đọc tệp cần kiểm thử với đường dẫn, quyền truy cập, encoding và các lỗi I/O.

### 20.2. Mạng: một lời gọi hàm có thể thực hiện thao tác ở máy khác

Một hàm `fetch_user(user_id)` có thể trông giống phép tra cứu nhưng thực tế gửi yêu cầu tới một dịch vụ ngoài. Kết quả còn phụ thuộc:

- Dữ liệu của dịch vụ ở thời điểm xử lý.
- Mạng có hoạt động không.
- Dịch vụ có trả lời hay timeout.
- Yêu cầu có bị gửi lại hay nhận phản hồi trùng không.
- Quyền và phiên xác thực có còn hợp lệ không.

Nếu tách thành `fetch_user` và `format_user` (hàm chỉ nhận một bản ghi và tạo chuỗi hiển thị), ta có thể kiểm chứng `format_user` riêng và giới hạn các kịch bản lỗi mạng ở điểm nối.

### 20.3. Cơ sở dữ liệu: tính toán thuần không thay thế giao dịch

Giả sử:

~~~text
1. Đọc số lượng tồn kho.
2. Tính tồn kho mới = tồn cũ - số lượng đặt.
3. Ghi tồn kho mới.
~~~

Phép tính ở bước 2 có thể thuần và đúng theo số học. Nhưng giữa bước 1 và bước 3, giao dịch khác có thể sửa số lượng tồn; cách ghi trên có thể tạo **lost update** hoặc vi phạm bất biến.

Một cách tiếp cận ở CSDL là thao tác cập nhật **có điều kiện** hoặc giao dịch với cơ chế cách ly phù hợp:

~~~sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE sku = :sku
  AND quantity >= :requested;
~~~

Ứng dụng còn phải kiểm tra `:requested` là số nguyên **dương** và xem kết quả cập nhật đúng **một hàng** theo hợp đồng. Nếu thao tác có cả tạo đơn và thanh toán, cần thiết kế thêm giao dịch và xử lý lỗi xuyên các thành phần.

**Kết luận:** tính thuần hỗ trợ kiểm chứng **phép tính**, còn bất biến dữ liệu thật phải được bảo vệ ở **ranh giới cập nhật và lưu trữ**.

## 21. Các ngộ nhận thường gặp

| Ngộ nhận | Vì sao không đúng | Cách sửa suy nghĩ |
|---|---|---|
| “Hàm có `return` là hàm thuần.” | Hàm có thể vừa trả giá trị vừa ghi log/CSDL | Xét cả hiệu ứng ngoài giá trị trả về |
| “Hàm không có tham số chắc chắn thuần.” | Nó có thể đọc thời gian, biến toàn cục hay tệp | Xác định tất cả phụ thuộc |
| “Không sửa đối số là đủ.” | Vẫn có thể đọc/ghi trạng thái khác | Kiểm tra I/O, global, thời gian, RNG |
| “Một lệnh `append` làm mọi hàm không thuần.” | `append` trên danh sách cục bộ mới không nhất thiết quan sát được | Xem vùng nhớ có bị chia sẻ/thoát ra không |
| “`frozen=True` ngăn sửa mọi dữ liệu bên trong.” | Các trường mutable lồng nhau vẫn có thể đổi | Dùng dữ liệu con bất biến hoặc quyền sở hữu |
| “`copy()` luôn tách toàn bộ dữ liệu.” | Copy nông giữ tham chiếu vào đối tượng lồng | Xét aliasing và cấu trúc dữ liệu |
| “Truyền RNG/clock vào hàm là biến hàm thành thuần.” | Gọi RNG/clock vẫn là tương tác với trạng thái | Truyền **giá trị đã đọc** vào lõi tính |
| “Hàm thuần tự động đúng.” | Có thể dùng công thức sai | Kiểm tra hợp đồng và chứng minh |
| “Hàm thuần luôn nhanh hơn hoặc chậm hơn.” | Hiệu năng phụ thuộc thuật toán và biểu diễn | Phân tích số thao tác, bộ nhớ và I/O |
| “Một cache làm nguồn dữ liệu ngoài trở nên thuần.” | Nguồn vẫn có thể đổi, cache có thể cũ | Thiết kế phiên bản/hết hạn/vô hiệu hóa |
| “Test thuần đủ chứng minh toàn bộ ứng dụng.” | I/O, giao dịch, đồng thời vẫn có thể sai | Bổ sung kiểm thử tích hợp |
| “Idempotent nghĩa là không có tác dụng phụ.” | Một phép cập nhật có hiệu ứng vẫn có thể idempotent | Phân biệt thuần, idempotent, đọc/ghi |
| “Có thể đổi thứ tự mọi lời gọi hàm.” | Thao tác thanh toán/gửi thông báo phụ thuộc thứ tự | Chỉ biến đổi dựa trên hợp đồng hiệu ứng |
| “Một hàm thuần bảo đảm toàn chương trình thread-safe.” | Vùng dữ liệu dùng chung ở shell vẫn có race | Bảo vệ ranh giới cập nhật |
| “Muốn test nghiệp vụ phải bật server thật.” | Lõi thuần có thể test trực tiếp | Cô lập phần tính và kiểm thử shell riêng |

## 22. Quy trình thiết kế hàm và mô-đun dễ kiểm chứng

Với một yêu cầu mới, hãy đi theo từng bước:

**Bước 1 — Xác định phép tính và hiệu ứng.** Phân biệt phần biến đổi dữ liệu với phần đọc tệp, gọi mạng, ghi CSDL, lấy thời gian, gửi thông báo hoặc cập nhật dữ liệu chia sẻ.

**Bước 2 — Viết hợp đồng.** Ghi kiểu và miền đầu vào, tiền điều kiện, kết quả cần trả, hành vi lỗi và những trạng thái **được phép thay đổi**.

**Bước 3 — Đưa phụ thuộc thành dữ liệu tường minh khi hợp lý.** Ví dụ, thay việc tự đọc thời điểm bằng tham số `now`, thay việc tự đọc cấu hình giá bằng `discount_bps` hoặc snapshot giá.

**Bước 4 — Chọn dữ liệu đầu vào ổn định.** Dùng kiểu bất biến, snapshot hoặc quy tắc không thay đổi dữ liệu trong thời gian tính nếu cần.

**Bước 5 — Viết lõi tính toán.** Hàm nên làm **một công việc rõ ràng**, trả kết quả, không tự ghi trạng thái bên ngoài nếu không cần.

**Bước 6 — Thiết kế shell có hiệu ứng.** Shell nhận request, xác thực, lấy dữ liệu ngoài, gọi lõi, điều phối ghi và xử lý ngoại lệ hoặc kết quả lỗi.

**Bước 7 — Kiểm tra điểm nối giữa mô-đun.** Hậu điều kiện của nguồn dữ liệu có đáp ứng tiền điều kiện của hàm tính không? Dữ liệu có bị thay đổi trước lúc sử dụng không? Có cần bảo vệ bằng giao dịch/snapshot không?

**Bước 8 — Viết unit test theo dữ liệu.** Kiểm tra ca thường, ca biên, sai miền, giới hạn làm tròn, những bất biến có thể phát biểu.

**Bước 9 — Kiểm thử hiệu ứng.** Dùng fake/mock khi cần và kiểm thử tích hợp cho hành vi CSDL, API, mạng, quyền truy cập, timeout, retry và đồng thời.

**Bước 10 — Đo chi phí.** Kiểm tra số lần sao chép, số phép toán, số lần gọi mạng/DB, độ trễ và lượng bộ nhớ; không tối ưu chỉ vì một hàm được gắn nhãn “thuần”.

### 22.1. Bảng quyết định nhanh

| Nếu yêu cầu là... | Thiết kế nên cân nhắc |
|---|---|
| Tính tổng tiền từ các dòng đã biết | Hàm thuần nhận tuple các dòng |
| Tra giá mới nhất trong CSDL | Hàm I/O có hợp đồng lỗi và snapshot |
| Xác định token đã hết hạn chưa | Hàm thuần nhận `expires_at` và `now` |
| Lấy thời gian hiện tại | Thao tác có phụ thuộc đồng hồ tại biên |
| Tạo mã ngẫu nhiên | Lấy mẫu có hiệu ứng; phần định dạng kiểm chứng riêng |
| Trừ tồn kho hoặc thanh toán | Cập nhật có giao dịch và chống trùng |
| Cache kết quả đếm phức tạp | Memoization khi khóa đầy đủ và đầu vào ổn định |
| Trả báo giá cho người dùng | Ghép lõi thuần với lớp đọc dữ liệu và HTTP |

## 23. Bài tập vận dụng

Hãy xác định **hợp đồng quan sát**, tránh phân loại một hàm chỉ dựa vào tên. Các bài tập sử dụng Python 3 theo những giả định về dữ liệu đã nêu.

**Bài 1 — Phân loại cơ bản.**

~~~python
def f(x):
    return x * 2

def g(x):
    print(x)
    return x * 2
~~~

Hàm nào thuần về giá trị và không có tác dụng phụ? Vì sao hàm còn lại không thuần?

**Bài 2 — Biến toàn cục.**

~~~python
count = 0

def get_number():
    global count
    count += 1
    return count
~~~

Nếu `count=0`, hai lần gọi liên tiếp trả gì? Thay lần gọi đầu bằng một hằng số có giữ nguyên hành vi cuối không?

**Bài 3 — Tính thay thế.** Với `square(5)`, có thể thay biểu thức bằng 25 trong một phép tính thuần không? Với `random.random()`, vì sao không thể tùy ý thay mọi lần gọi bằng một giá trị cố định?

**Bài 4 — Mutation đầu vào.** Hàm sau có thuần không? Viết một phiên bản không sửa đầu vào.

~~~python
def add_item(items, x):
    items.append(x)
    return items
~~~

**Bài 5 — Mutable default.** Điều gì xảy ra khi gọi `add_bad("A")` rồi `add_bad("B")` ở mục 6? Vì sao thay mặc định bằng `None` tránh chia sẻ trạng thái ngầm, nhưng không bảo đảm hàm thuần khi nhận list từ bên gọi?

**Bài 6 — Aliasing.** Cho `a=[1,2]`, `b=a`, gọi `b.append(3)`. Giá trị `a` ra sao? Tại sao đổi tên biến không tạo bản sao?

**Bài 7 — Local mutation.** Hàm `squares(numbers)` tạo một list cục bộ, thêm phần tử và cuối cùng trả tuple. Có nhất thiết làm mất tính thuần không? Nêu giả định quan trọng.

**Bài 8 — Đồng hồ.** Viết lại một hàm `is_expired(expires_at)` tự đọc đồng hồ thành hàm kiểm tra được bằng dữ liệu cố định. Khi kiểm thử, hãy chọn một thời điểm trước và một thời điểm đúng bằng hạn.

**Bài 9 — Cấu hình ẩn.** Hàm đọc `TAX_RATE_PERCENT` từ biến môi trường rồi tính giá có thuần theo `base_price` không? Làm sao đưa phụ thuộc vào chữ ký hàm?

**Bài 10 — Báo giá.** Với `Line("A",2,10000)`, `Line("B",3,1500)`, giảm giá 10% và phí 1200, hãy tính subtotal, discount, total theo hợp đồng ở mục 9.

**Bài 11 — Giảm giá tối đa.** Với các dòng có subtotal 2500, `discount_bps=10000` và phí 300, tổng cuối là bao nhiêu? Có được âm không?

**Bài 12 — Chứng minh bất biến.** Từ \(0\le discountBps\le10000\), \(S\ge0\), chứng minh `total>=0` theo công thức bài học; giải thích vì sao dùng số nguyên đơn vị xu giúp kết quả xác định hơn so với cộng số thực nhị phân trong mô hình này.

**Bài 13 — Unit test và integration test.** Phần nào của chức năng tạo đơn có thể test bằng cách truyền trực tiếp dữ liệu? Phần nào cần test với repository/gateway hoặc một môi trường mô phỏng?

**Bài 14 — Dependency injection.** Nếu một hàm được truyền đối tượng `clock` rồi gọi `clock()`, nó có chắc chắn thuần không? Phân biệt việc truyền **thời điểm** với truyền **hàm lấy thời điểm**.

**Bài 15 — Memoization.** Vì sao có thể lưu kết quả `fibonacci(10)` để dùng lại? Vì sao việc lưu vĩnh viễn kết quả `price_from_database("A")` dễ sai nếu giá được phép thay đổi?

**Bài 16 — Retry thanh toán.** Nếu client không nhận phản hồi sau khi gọi `charge_card`, vì sao chỉ gửi lại cùng số tiền chưa đủ bảo đảm không tính phí hai lần? Nêu một cơ chế cần có.

**Bài 17 — Hiệu năng.** Một hàm thuần nối tuple `items + (x,)` tốn bao nhiêu thời gian theo số phần tử n trong mô hình sao chép tham chiếu? Nếu lặp thao tác ấy n lần, tổng công việc có thể đạt bậc nào?

**Bài 18 — Hệ điều hành.** Tách chức năng “đọc tệp và đếm dòng không rỗng” thành hai hàm. Hàm nào có hiệu ứng I/O? Hàm nào có thể kiểm thử chỉ bằng chuỗi ký tự?

**Bài 19 — CSDL và đồng thời.** Phép tính `new_stock=old_stock-qty` có thể thuần, nhưng tại sao điều đó không bảo đảm hai yêu cầu đặt hàng đồng thời luôn giữ tồn kho không âm?

**Bài 20 — Thiết kế mô-đun.** Hãy đề xuất vị trí cho các thao tác: xác thực yêu cầu HTTP, đọc danh mục giá, tính giảm giá, giữ tồn kho, phát thông báo; xác định thao tác nào có thể thuộc lõi thuần.

### Đáp án và gợi ý đối chiếu

1. **`f`** thuần trong mô hình số học với đối số hợp lệ: chỉ tính `x*2`. **`g`** có hiệu ứng `print` dù cũng trả cùng giá trị.
2. Hai lần gọi trả **1, 2**, kết thúc `count=2`. Thay lời gọi đầu bằng một hằng số làm mất phép tăng biến, nên hành vi cuối khác và kết quả lần gọi sau cũng đổi.
3. **Có** với `square(5)`, vì kết quả 25 xác định và không có hiệu ứng ngoài. `random.random()` phụ thuộc trạng thái bộ sinh và thường làm thay đổi trạng thái ấy; thay tất cả bằng một hằng số sẽ làm sai hành vi.
4. **Không thuần**, vì sửa list của bên gọi. Có thể viết `def added(items:tuple,x): return (*items,x)` hoặc tạo một list mới rồi trả lại, không sửa list cũ.
5. Kết quả lần lượt **`["A"]`** và **`["A","B"]`** vì đối số mặc định được tái dùng; các giá trị lần đầu giữ tham chiếu tới cùng list còn có thể thay đổi sau lần gọi sau. Dùng `None` tạo list mới khi không truyền, nhưng vẫn `append` vào list bên gọi nếu list được truyền.
6. `a` trở thành **`[1,2,3]`**. Hai tên cùng tham chiếu một list; gán `b=a` không copy.
7. **Không nhất thiết.** Nếu list được tạo mới trong hàm, không lộ ra trước khi đóng gói thành tuple và không ảnh hưởng dữ liệu ngoài, mutation chỉ thuộc trạng thái cục bộ.
8. Viết `is_expired(expires_at, now)`, trả `now>=expires_at`. Ví dụ với hạn `2030-01-01T00:00:00Z`, trước hạn trả **False**, đúng bằng hạn trả **True**.
9. **Không**, vì tỷ lệ thuế lấy từ môi trường có thể thay đổi. Chuyển thành `price_with_tax(base_price, tax_rate_percent)` và quy định quy tắc làm tròn/miền hợp lệ.
10. Subtotal \(2\times10000+3\times1500=\mathbf{24500}\); giảm **2450**; tổng \(24500-2450+1200=\mathbf{23250}\) đơn vị xu.
11. Giảm 100% phần hàng là **2500**, nên tổng bằng **300** phí vận chuyển. Không âm trong miền đã quy định.
12. Vì \(D\) được làm tròn từ tỷ lệ nằm trong \([0,1]\) trên tổng nguyên không âm S theo công thức minh họa, \(0\le D\le S\). Do đó \(T=S-D+shipping\ge0\). Dùng số nguyên xu tránh nhiều sai lệch của biểu diễn số thực nhị phân trong phép cộng tiền; vẫn phải quy định đúng cách làm tròn.
13. **`make_quote`** có thể unit test trực tiếp. Đọc giá, ghi đơn, thanh toán và gửi thông báo cần kiểm thử tương tác và/hoặc tích hợp với phụ thuộc thích hợp.
14. **Không chắc.** Gọi `clock()` vẫn lấy dữ liệu từ một nguồn có thể thay đổi. Truyền **`now` là giá trị** làm phụ thuộc thời gian trở thành tường minh trong lõi quyết định.
15. Fibonacci là hàm xác định theo n nên giá trị cũ vẫn đúng cho cùng n. Giá CSDL có thể đổi, nên cache không có cơ chế hết hạn/phiên bản sẽ trả dữ liệu cũ.
16. Phản hồi có thể bị mất **sau khi thanh toán đã commit**. Phải có cơ chế nhận diện giao dịch logic (ví dụ khóa **idempotency** được bảo vệ nhất quán ở hệ thống thanh toán) và xử lý retry.
17. Nối tuple mới từ n phần tử tốn **\(\Theta(n)\)** thời gian và bộ nhớ cho một lần, theo mô hình sao chép tham chiếu. Nối từ độ dài 0 tới n−1 theo từng lượt có tổng \(\sum_{i=0}^{n-1}\Theta(i+1)=\Theta(n^2)\).
18. `read_text(path)` là phần **I/O**, còn `count_nonempty_lines(text)` chỉ xử lý chuỗi và có thể kiểm thử với chuỗi cho trước. Việc ghép hai hàm tạo một chức năng có phụ thuộc I/O.
19. Hai yêu cầu có thể đọc cùng số lượng cũ rồi cùng ghi kết quả, tạo lost update hoặc cấp quá tồn. Cần **kiểm tra và cập nhật tại ranh giới đồng thời** bằng giao dịch, khóa hoặc cập nhật điều kiện phù hợp.
20. HTTP validation, đọc giá, giữ kho, gửi thông báo thuộc lớp **giao tiếp/điều phối có hiệu ứng** (một phần validation cú pháp có thể là hàm thuần). **Tính giảm giá và báo giá từ dữ liệu đã xác định** có thể đặt ở functional core. Shell chịu trách nhiệm điều phối và bảo vệ giao dịch.

## 24. Checklist tự đánh giá

- [ ] Tôi mô tả được hợp đồng của một hàm gồm đầu vào, tiền điều kiện, kết quả và hiệu ứng.
- [ ] Tôi hiểu **hàm thuần** theo giá trị và **tính thay thế biểu thức**.
- [ ] Tôi phân biệt tính xác định của kết quả với việc **không có hiệu ứng ngoài**.
- [ ] Tôi nhận diện được biến toàn cục, đồng hồ, RNG, cấu hình, tệp, mạng và CSDL như các phụ thuộc có thể ẩn.
- [ ] Tôi hiểu vì sao **đọc trạng thái ngoài** cũng làm suy luận về tính thuần trở nên khó.
- [ ] Tôi phân biệt mutation của **biến cục bộ mới** với mutation của **đối tượng được chia sẻ**.
- [ ] Tôi có thể giải thích aliasing, copy nông và bẫy đối số mặc định mutable trong Python.
- [ ] Tôi biết cách chuyển phụ thuộc thời gian hoặc cấu hình thành **tham số tường minh**.
- [ ] Tôi có thể viết hàm tính toán không sửa đầu vào và trả một cấu trúc giá trị rõ ràng.
- [ ] Tôi có thể phân tích và kiểm tra các bất biến đầu ra của hàm báo giá minh họa.
- [ ] Tôi biết đặt hàm thuần vào **functional core** và I/O vào **imperative shell**.
- [ ] Tôi không nhầm dependency injection với việc tự động biến mọi hàm thành thuần.
- [ ] Tôi viết được unit test theo dữ liệu, ca biên và property test cho phần thuần.
- [ ] Tôi biết khi nào cần fake/mock và kiểm thử tích hợp cho hàm có hiệu ứng.
- [ ] Tôi phân biệt **thuần**, **idempotent** và **an toàn đồng thời**.
- [ ] Tôi hiểu giới hạn của cache khi đầu vào hoặc dữ liệu nguồn có thể đổi.
- [ ] Tôi phân tích được chi phí sao chép, bộ nhớ và I/O thay vì cho rằng hàm thuần luôn nhanh.
- [ ] Tôi nhớ rằng một chương trình thực tế cần tác dụng phụ, nhưng **phải làm rõ, cô lập và kiểm soát** chúng.

**Điểm cốt lõi:** một hàm thuần cho phép ta suy luận về kết quả **từ các đối số** mà không phải theo dõi mọi thay đổi của thế giới bên ngoài. Điều ấy giúp **ghép hợp đồng, kiểm thử, chứng minh và tái sử dụng kết quả** dễ hơn. Nhưng chương trình thực tế vẫn cần I/O, ghi dữ liệu, mạng và tương tác với hệ điều hành; những tác dụng phụ đó cần được **đưa ra ranh giới rõ ràng**, bảo vệ bằng hợp đồng, xử lý lỗi và cơ chế đồng thời phù hợp. Tư duy **lõi tính toán thuần – lớp điều phối có hiệu ứng** là một cách thiết kế mô-đun đáng tin cậy, không phải một lời hứa rằng mọi vấn đề hiệu năng hay tính đúng đắn đều tự biến mất.
