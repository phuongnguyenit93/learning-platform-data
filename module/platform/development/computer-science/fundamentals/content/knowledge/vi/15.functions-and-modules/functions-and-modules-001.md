# Trừu tượng hóa bằng hàm và che giấu chi tiết xử lý

> **Chương:** Hàm và mô-đun  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối những khái niệm đó với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Khi một chương trình lớn dần, vấn đề không chỉ là số dòng mã. Mỗi lần đọc một phần chương trình, người phát triển phải ghi nhớ những biến nào đang thay đổi, dữ liệu nào hợp lệ, đoạn mã nào tính toán, đoạn nào đọc/ghi bên ngoài và một thay đổi nhỏ có thể ảnh hưởng những nơi nào khác. **Hàm (function)** giúp kiểm soát độ phức tạp ấy bằng cách đặt tên cho một thao tác có ý nghĩa và cho phép những phần khác sử dụng thao tác thông qua **giao diện (interface)**, thay vì phải biết từng bước bên trong.

Ví dụ, khi gọi `calculate_total(items)`, người dùng hàm muốn biết **tổng được tính theo quy tắc nào**, **đầu vào hợp lệ ra sao** và **kết quả có ý nghĩa gì**. Họ không nhất thiết cần biết hàm dùng vòng `for`, `sum`, quy hoạch động hay một thư viện số học. Việc tách “**làm gì**” khỏi “**làm như thế nào**” chính là trọng tâm của **trừu tượng hóa (abstraction)** và **che giấu chi tiết triển khai (information hiding)**.

Che giấu chi tiết không có nghĩa code được bảo vệ như một bí mật. Một chương trình có thể công khai mã nguồn nhưng vẫn có giao diện được thiết kế tốt: người sử dụng chỉ cần dựa vào hợp đồng mà không phụ thuộc vào cấu trúc nội bộ. Ngược lại, một hàm mang tên đẹp nhưng làm thay đổi nhiều biến toàn cục hoặc có kết quả khó đoán **chưa tạo được trừu tượng hữu ích**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **trừu tượng hóa bằng hàm** và phân biệt giao diện công khai với phần hiện thực.
2. Xác định **tiền điều kiện**, **hậu điều kiện**, giá trị trả về, tác dụng phụ và cách xử lý lỗi trong hợp đồng hàm.
3. Chuyển một đoạn chương trình dài, lặp lại hoặc chứa nhiều trách nhiệm thành những hàm có tên và ranh giới rõ ràng.
4. Phân biệt **tham số**, **đối số**, **biến cục bộ**, **giá trị trả về**, **trạng thái chia sẻ** và ảnh hưởng của kiểu dữ liệu có thể thay đổi.
5. Giải thích cách **che giấu dữ liệu và thuật toán nội bộ** giúp giảm phụ thuộc giữa các phần chương trình.
6. Nhận diện lợi ích và giới hạn của **hàm thuần**, **tính quyết định**, **tác dụng phụ** và **dependency injection**.
7. Thiết kế giao diện hàm/mô-đun có thể kiểm thử, thay đổi cách xử lý mà không buộc mọi nơi gọi phải sửa.
8. Phân tích rủi ro của trừu tượng hóa sai: hợp đồng mơ hồ, tham số ẩn, rò rỉ trạng thái, nuốt lỗi, sai số học và tối ưu làm đổi kết quả.

## 2. Trừu tượng hóa: tập trung vào điều cần biết

### 2.1. “Làm gì?” và “làm thế nào?”

Hãy so sánh hai cách diễn đạt:

~~~text
Cách diễn đạt chi tiết:
  đặt biến total bằng 0
  duyệt từng giá trị trong prices
  thêm giá trị hiện tại vào total
  trả total

Cách diễn đạt qua hàm:
  total = calculate_subtotal(prices)
~~~

Câu thứ hai **không xóa bỏ việc tính toán**. Nó thay cách nhìn: tại nơi gọi, ta dùng một **tên thao tác có ý nghĩa**, còn các bước cụ thể nằm phía sau giao diện của hàm.

Một trừu tượng tốt giúp người đọc giữ trong đầu **ít chi tiết hơn tại một thời điểm**. Khi cần sửa thuật toán bên trong `calculate_subtotal`, ta đi tới định nghĩa của hàm; khi chỉ cần hiểu luồng nghiệp vụ, ta nhìn tên hàm và hợp đồng của nó.

### 2.2. Các tầng trừu tượng thường gặp

Trong một ứng dụng:

~~~mermaid
flowchart TD
    A["Luồng nghiệp vụ: tạo báo cáo"] --> B["Hàm load_records()"]
    A --> C["Hàm summarize(records)"]
    A --> D["Hàm render_report(summary)"]
    B --> E["Đọc file, mạng hoặc cơ sở dữ liệu"]
    C --> F["Duyệt, lọc, cộng và nhóm dữ liệu"]
    D --> G["Định dạng JSON, HTML hoặc văn bản"]
~~~

Ở tầng trên, ta thấy các **bước nghiệp vụ**. Ở tầng dưới, mỗi bước lại có thể dùng nhiều hàm xử lý dữ liệu. Người thiết kế quyết định **chi tiết nào cần công khai** qua tên, tham số, kết quả và lỗi.

**Không nên trừu tượng hóa mọi câu lệnh thành một hàm riêng.** Nếu một hàm chỉ bọc một phép cộng đơn giản, có tên không giúp hiểu thêm và được dùng đúng một lần, việc tách có thể làm người đọc phải nhảy qua nhiều định nghĩa mà không nhận được giá trị. Trừu tượng tốt xuất phát từ **ranh giới ý nghĩa**, không chỉ từ mục tiêu giảm số dòng trong một hàm.

### 2.3. Hàm như một hộp đen có hợp đồng

Xét:

~~~python
def is_even(number: int) -> bool:
    return number % 2 == 0


assert is_even(4) is True
assert is_even(-3) is False
~~~

Người gọi chỉ cần biết: đưa vào một số nguyên, nhận về giá trị đúng/sai cho tính chẵn. Họ không cần phụ thuộc vào biểu thức `number % 2 == 0`; một hiện thực khác như `number & 1 == 0` cũng có thể đáp ứng cùng hợp đồng trong miền số nguyên đang xét.

Một **hộp đen** không phải lời bảo đảm rằng hàm sẽ chạy mãi đúng: người dùng vẫn cần biết đầu vào hợp lệ, chi phí, các trường hợp đặc biệt và tác dụng phụ. Che giấu **cách thực hiện** không đồng nghĩa che giấu **những thông tin cần để sử dụng đúng**.

### 2.4. Hàm và thủ tục

Trong nhiều tài liệu, **hàm** thường nhấn mạnh việc **trả một giá trị**, còn **thủ tục** nhấn mạnh việc **thực hiện hành động**. Nhiều ngôn ngữ dùng cùng một cơ chế `function` hoặc `def` cho cả hai:

~~~python
def square(x: int) -> int:
    return x * x  # Trả giá trị.


def log_message(message: str) -> None:
    print(message)  # Tác dụng phụ: ghi ra đầu ra chuẩn.
~~~

Từ khóa `return` hay chú thích kiểu `None` không phải tiêu chí duy nhất để phân biệt hàm **thuần** và **có tác dụng phụ**. Một hàm trả `int` vẫn có thể ghi file hoặc sửa biến toàn cục; một hàm trả `None` có thể chỉ thực hiện kiểm tra rồi kết thúc. Khi thiết kế, cần xem **hành vi quan sát được** hơn là tên gọi.

## 3. Hợp đồng hàm: đầu vào, đầu ra và điều được bảo đảm

### 3.1. Giao diện không chỉ là chữ ký

**Chữ ký (signature)** thường cho biết tên hàm và thông tin tham số, có thể gồm kiểu và kiểu trả về. Nhưng hai hàm có chữ ký giống nhau vẫn có thể mang **ngữ nghĩa khác nhau**.

~~~python
def average(numbers: list[int]) -> float:
    ...
~~~

Chữ ký ấy chưa trả lời được:

- Danh sách rỗng thì thế nào?
- Kết quả có được phép có sai số dấu phẩy động không?
- Hàm có sửa `numbers` không?
- Có giới hạn kích thước dữ liệu không?
- Nếu phép cộng quá lớn thì sao?

Một hợp đồng đầy đủ cần nêu ít nhất **miền đầu vào**, **kết quả mong đợi**, **trường hợp lỗi** và **tác dụng phụ**. Các yêu cầu về độ phức tạp, ổn định thứ tự, quyền truy cập hoặc thời gian phản hồi cũng có thể là một phần hợp đồng khi ứng dụng cần.

### 3.2. Tiền điều kiện và hậu điều kiện

**Tiền điều kiện (precondition)** là điều người gọi hoặc lớp bảo vệ bên ngoài phải bảo đảm trước khi gọi. **Hậu điều kiện (postcondition)** là điều hàm cam kết khi kết thúc thành công dưới tiền điều kiện đó.

Ví dụ:

~~~python
def average_nonempty(numbers: list[int]) -> float:
    """Tính trung bình số học của danh sách số nguyên không rỗng.

    Preconditions:
        numbers chứa ít nhất một phần tử số nguyên.
    Postconditions (nếu hoàn thành bình thường):
        trả về tổng các phần tử chia số phần tử,
        dưới ngữ nghĩa làm tròn của float Python.
    Side effects:
        không thay đổi danh sách đầu vào.
    """
    if not numbers:
        raise ValueError("Cần ít nhất một giá trị")
    return sum(numbers) / len(numbers)


assert average_nonempty([2, 4, 6]) == 4.0
~~~

Ở đây hàm **chủ động kiểm tra** điều kiện không rỗng và báo `ValueError` thay vì chia cho 0. Hàm không tự xác minh mọi phần tử là `int` ở runtime; chú thích kiểu trong Python **không tự chặn** một danh sách chứa giá trị không phù hợp. Nếu dữ liệu từ bên ngoài không tin cậy, cần kiểm tra/chuẩn hóa kiểu ở ranh giới thích hợp.

### 3.3. Diễn đạt bằng Hoare triple

Trong logic chương trình, một hàm hoặc đoạn code C có thể được mô tả bởi:

\[
\{P\}\ C\ \{Q\}.
\]

Ở cách hiểu **đúng một phần**, biểu thức có nghĩa: nếu chạy C từ trạng thái thỏa P **và C kết thúc bình thường**, thì trạng thái cuối thỏa Q. Để kết luận **đúng toàn phần**, còn cần bảo đảm kết thúc dưới tiền điều kiện đã nêu.

Với hàm tính tổng số nguyên:

\[
P:\ \texttt{values}\text{ là danh sách hữu hạn các số nguyên},
\]

\[
Q:\ \texttt{result}=\sum_{i=0}^{n-1}\texttt{values}[i].
\]

Một thuật toán duyệt từ trái sang phải có thể chứng minh hậu điều kiện qua bất biến: sau khi xử lý i phần tử, `total` bằng tổng i phần tử đầu. Đặc tả hàm trở thành **điểm nối** giữa thiết kế thuật toán và tính đúng chương trình.

### 3.4. Tác dụng phụ là phần của hợp đồng

**Tác dụng phụ (side effect)** là thay đổi trạng thái có thể quan sát ngoài giá trị trả về, ví dụ:

- Ghi một tệp hoặc cập nhật cơ sở dữ liệu.
- In log hoặc gửi yêu cầu mạng.
- Thay đổi một danh sách được truyền vào.
- Sửa biến toàn cục hoặc một đối tượng dùng chung.
- Đọc thời gian hiện tại hoặc sinh số ngẫu nhiên làm kết quả phụ thuộc môi trường.

Không phải tác dụng phụ nào cũng xấu: một hàm lưu đơn hàng phải gây thay đổi dữ liệu. Vấn đề là **người gọi phải biết điều gì có thể xảy ra**; hàm mang tên `calculate_tax` mà âm thầm gửi email hoặc cập nhật bảng hóa đơn sẽ khiến giao diện trở nên khó đoán.

### 3.5. Lỗi và trường hợp không có kết quả

Hãy phân biệt:

| Tình huống | Ý nghĩa | Một hợp đồng có thể chọn |
| --- | --- | --- |
| Có kết quả hợp lệ | Tính toán thành công | Trả giá trị |
| Không tìm thấy | Một trạng thái bình thường của bài toán | Trả `None` hoặc kiểu `Option` |
| Đầu vào không hợp lệ | Tiền điều kiện bị vi phạm | `ValueError`, lỗi xác thực, kiểu lỗi rõ ràng |
| I/O thất bại | Mạng/đĩa/cơ sở dữ liệu không đáp ứng | Ngoại lệ hoặc kết quả lỗi có cấu trúc |
| Hết tài nguyên | Không đủ RAM/thời gian | Báo lỗi, timeout hoặc hủy với chính sách cụ thể |

Không có một cách dùng ngoại lệ hay `None` là “đúng nhất” trong mọi ngôn ngữ. Điều quan trọng là **nhất quán** và **không nhập nhằng lỗi với kết quả hợp lệ**. Nếu hàm tìm chỉ số có thể trả 0, không được dùng `if result:` để nhận biết có tìm thấy hay không trong Python.

### 3.6. Đặc tả tường minh làm giảm phụ thuộc

Giả sử một hàm cam kết trả **một danh sách mới, giữ thứ tự các phần tử hợp lệ**. Người gọi có thể phụ thuộc vào cam kết ấy mà **không phụ thuộc vào thuật toán lọc** bên trong. Ta có thể chuyển từ vòng lặp `for` sang list comprehension, generator rồi chuyển thành list, hoặc dùng thư viện tối ưu, miễn giữ đúng kết quả, thứ tự, kiểu trả về và quy tắc lỗi.

Ngược lại, nếu người gọi tự đọc biến cục bộ, dựa vào chi tiết sắp xếp chưa được hứa hoặc sửa trực tiếp cấu trúc nội bộ, thay đổi bên trong dễ làm nhiều nơi hỏng. **Che giấu chi tiết xử lý chính là ngăn những phụ thuộc không cần thiết hình thành.**

## 4. Từ đoạn mã lặp lại đến một hàm có ý nghĩa

### 4.1. Nhận diện công việc chung

Giả sử một chương trình cần tính tổng các số **dương** trong nhiều danh sách:

~~~python
data_a = [3, -1, 5]
data_b = [-2, 7, 0, 4]

total_a = 0
for number in data_a:
    if number > 0:
        total_a += number

total_b = 0
for number in data_b:
    if number > 0:
        total_b += number
~~~

Hai khối lặp có cùng một **chính sách nghiệp vụ rõ ràng**: cộng các phần tử lớn hơn 0. Việc sao chép code làm tăng nguy cơ khi quy tắc thay đổi: có thể một nơi đổi điều kiện thành `>= 0`, nơi khác vẫn giữ cũ; hoặc một nơi thêm xử lý kiểu mà nơi khác không có.

### 4.2. Đặt tên thao tác và tham số hóa phần thay đổi

~~~python
def sum_positive(numbers: list[int]) -> int:
    """Trả tổng các số nguyên lớn hơn 0, giữ nguyên đầu vào."""
    total = 0
    for number in numbers:
        if number > 0:
            total += number
    return total


assert sum_positive([3, -1, 5]) == 8
assert sum_positive([-2, 7, 0, 4]) == 11
assert sum_positive([]) == 0
assert sum_positive([-5, -1]) == 0
~~~

Hàm mới có **một trách nhiệm có tên**, nhận dữ liệu cần xử lý và trả kết quả. Người gọi không cần giữ các biến `total_a`, `total_b` hay biết chi tiết vòng lặp:

~~~python
totals = [
    sum_positive([3, -1, 5]),
    sum_positive([-2, 7, 0, 4]),
]
assert totals == [8, 11]
~~~

### 4.3. Khi nào việc tách hàm là hợp lý?

Tín hiệu tốt cho việc tách hàm gồm:

- Một nhóm bước có **ý nghĩa độc lập**, có thể đặt tên rõ ràng.
- Logic được sử dụng ở nhiều nơi và nên có **một nguồn sự thật**.
- Một phần code cần **kiểm thử độc lập** hoặc có nhiều trường hợp biên.
- Phần triển khai có khả năng thay đổi nhưng **hợp đồng sử dụng** nên ổn định.
- Một đoạn code đang xử lý **nhiều mức trừu tượng** khiến người đọc khó thấy quy trình chính.

Tuy nhiên, số dòng ngắn không tự tạo chất lượng. Một chuỗi hàm `step1()`, `step2()`, `do_it()` chỉ di chuyển code vào nơi khác mà không làm rõ ý nghĩa, ràng buộc hoặc trách nhiệm.

### 4.4. Một hàm không nhất thiết chỉ có một câu lệnh

“Single responsibility” trong thiết kế không có nghĩa mỗi hàm phải chỉ làm **một phép toán CPU**. Một hàm `parse_user_record` có thể cần kiểm tra nhiều trường, chuẩn hóa và tạo đối tượng; tất cả vẫn thuộc **một trách nhiệm** nếu chúng phục vụ cùng kết quả có ý nghĩa và cùng lý do thay đổi.

Ngược lại, một hàm `handle_everything` vừa đọc dữ liệu, tính thuế, gửi email, ghi DB, định dạng giao diện và mở kết nối mạng có nhiều lý do để thay đổi. Nó khó kiểm thử và dễ tạo hiệu ứng phụ ngoài ý muốn. **Ranh giới dựa trên ý nghĩa và hợp đồng**, không dựa trên con số dòng.

## 5. Phân rã từ trên xuống: một luồng xử lý đơn hàng

### 5.1. Bắt đầu bằng ngôn ngữ của bài toán

Giả sử cần tính **tổng thanh toán sau một mức giảm giá phần trăm**, chưa bao gồm thuế, phí vận chuyển hoặc quy định khuyến mãi đặc biệt. Một mặt hàng có **đơn giá tính bằng đơn vị tiền nhỏ nhất (cents)** và **số lượng nguyên dương**. Phần trăm giảm là số nguyên từ 0 đến 100; số tiền giảm được **làm tròn xuống theo cents**. Đây là một mô hình minh họa, không phải quy tắc thanh toán phổ quát.

Ở tầng cao, có thể phát biểu:

~~~text
calculate_checkout_total(lines, discount_percent):
    kiểm tra và chuẩn hóa các dòng hàng
    tính tạm tính
    tính số tiền giảm
    trả tổng thanh toán
~~~

Người đọc có thể hiểu quy trình mà không biết các phép nhân, cộng hoặc làm tròn. Việc mô tả rõ **các bước ở cùng mức trừu tượng** giúp tìm đúng ranh giới hàm.

### 5.2. Mô hình dữ liệu có tên

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class LineItem:
    unit_price_cents: int
    quantity: int


def validate_line(item: LineItem) -> None:
    if type(item.unit_price_cents) is not int or item.unit_price_cents < 0:
        raise ValueError("Đơn giá phải là số nguyên không âm")
    if type(item.quantity) is not int or item.quantity <= 0:
        raise ValueError("Số lượng phải là số nguyên dương")
~~~

Kiểu `LineItem` đặt **tên cho hai khái niệm** thay vì truyền các cặp số dễ nhầm vị trí. `frozen=True` hạn chế việc gán lại thuộc tính của đối tượng sau khi tạo trong cách dùng thông thường; nó **không tự kiểm tra tiền điều kiện**, nên vẫn cần `validate_line`. Nó cũng không phải cơ chế bảo mật tuyệt đối hay bảo đảm bất biến với mọi kiểu thuộc tính lồng bên trong.

### 5.3. Tách các phép tính theo trách nhiệm

~~~python
def subtotal_cents(items: list[LineItem]) -> int:
    for item in items:
        validate_line(item)
    return sum(item.unit_price_cents * item.quantity for item in items)


def percentage_discount_cents(subtotal: int, percent: int) -> int:
    if type(subtotal) is not int or subtotal < 0:
        raise ValueError("Subtotal phải là số nguyên không âm")
    if type(percent) is not int or not (0 <= percent <= 100):
        raise ValueError("Phần trăm giảm phải là số nguyên trong [0,100]")

    # Làm tròn xuống tới đơn vị cents theo quy tắc bài toán.
    return subtotal * percent // 100


def calculate_checkout_total(
    items: list[LineItem], discount_percent: int
) -> int:
    subtotal = subtotal_cents(items)
    discount = percentage_discount_cents(subtotal, discount_percent)
    return subtotal - discount


cart = [
    LineItem(unit_price_cents=2500, quantity=2),
    LineItem(unit_price_cents=750, quantity=1),
]

assert subtotal_cents(cart) == 5750
assert percentage_discount_cents(5750, 10) == 575
assert calculate_checkout_total(cart, 10) == 5175
assert calculate_checkout_total([], 0) == 0
~~~

Hợp đồng và phần xử lý được chia thành ba thao tác:

| Hàm | Người gọi cần biết | Chi tiết có thể thay đổi phía sau |
| --- | --- | --- |
| `subtotal_cents` | Trả tổng đơn giá × số lượng, dữ liệu không hợp lệ bị từ chối | Dùng vòng lặp, `sum`, tính theo batch |
| `percentage_discount_cents` | Tính giảm theo phần trăm nguyên và làm tròn xuống | Cách hiện thực phép nhân/chia nguyên |
| `calculate_checkout_total` | Trả subtotal trừ discount theo quy tắc hai hàm trên | Cách phối hợp các bước xử lý |

Ví dụ này dùng **số nguyên cents** để tránh việc đưa sai số nhị phân của `float` vào các phép tính tiền đơn giản. Trong sản phẩm thật phải xác định thêm tiền tệ, thuế, hoàn tiền, chính sách làm tròn và trường hợp giá trị rất lớn; không nên mở rộng một hợp đồng minh họa sang mọi giao dịch.

### 5.4. Luồng phụ thuộc được hiển thị rõ

~~~mermaid
flowchart TD
    A["calculate_checkout_total(items, percent)"] --> B["subtotal_cents(items)"]
    B --> C["validate_line(item)"]
    A --> D["percentage_discount_cents(subtotal, percent)"]
    B --> E["Tổng cents của các dòng"]
    D --> F["Giảm giá theo quy tắc làm tròn"]
    E --> G["Tổng thanh toán"]
    F --> G
~~~

**Che giấu chi tiết** không có nghĩa loại bỏ mọi phụ thuộc. `calculate_checkout_total` phụ thuộc **hợp đồng** của `subtotal_cents` và `percentage_discount_cents`; những phụ thuộc đó là **cần thiết và có chủ đích**. Điều cần tránh là việc hàm cấp trên biết cả tên biến tạm, cách duyệt, bảng cache hoặc cấu trúc nội bộ mà nó không cần sử dụng.

### 5.5. Khi thay đổi quy tắc, thay ở đúng nơi

Nếu sản phẩm đổi chính sách giảm giá từ “làm tròn xuống” sang “làm tròn theo quy tắc nửa lên”, phải sửa **hợp đồng và kiểm thử** của `percentage_discount_cents` trước khi sửa triển khai. Nếu chỉ đổi biểu thức bên trong mà giữ nguyên tài liệu “làm tròn xuống”, đã có **thay đổi ngữ nghĩa công khai**, không chỉ thay chi tiết cài đặt.

Ngược lại, thay vòng `sum` bằng một vòng `for` trong `subtotal_cents`, với cùng miền dữ liệu và cùng kết quả, thường là thay đổi **triển khai nội bộ**. Những nơi gọi không cần sửa.

## 6. Tham số, giá trị trả về và trạng thái: thiết kế đường biên rõ ràng

### 6.1. Tham số khác đối số

Trong:

~~~python
def repeat_text(text: str, times: int) -> str:
    if times < 0:
        raise ValueError("times phải không âm")
    return text * times


result = repeat_text("CS", 3)
assert result == "CSCSCS"
~~~

`text` và `times` là **tham số (parameters)** trong định nghĩa hàm; `"CS"` và `3` là **đối số (arguments)** tại nơi gọi. Hàm nhận dữ liệu cần thiết thông qua tham số thay vì tự đọc một biến có tên cố định ở đâu đó trong chương trình.

Đưa phụ thuộc vào tham số giúp một hàm được dùng lại với nhiều dữ liệu, dễ kiểm thử và ít lệ thuộc vào bối cảnh gọi. Tuy nhiên, không nên gom mọi yếu tố của hệ thống vào một danh sách hai mươi tham số không có cấu trúc; khi các tham số thuộc cùng một khái niệm, có thể đóng gói bằng kiểu dữ liệu phù hợp.

### 6.2. Biến cục bộ và phạm vi nhìn thấy

~~~python
def rectangle_area(width: int, height: int) -> int:
    area = width * height
    return area


assert rectangle_area(3, 4) == 12
~~~

`area` là **biến cục bộ** bên trong lời gọi hàm. Người gọi nhận **giá trị trả về**, không nên phụ thuộc vào tên `area` hoặc việc hàm có dùng biến tạm hay không. Nếu đổi thành `return width * height`, hợp đồng kết quả vẫn giữ.

Phạm vi biến là một cơ chế giúp giảm va chạm tên và tránh vô tình sửa trạng thái của phần khác. Nhưng biến cục bộ có thể giữ **tham chiếu tới đối tượng dùng chung**, nên “biến cục bộ” không đồng nghĩa “dữ liệu chắc chắn chỉ riêng hàm thấy”.

### 6.3. Tham chiếu và đối tượng có thể thay đổi

Trong Python, hàm nhận tham chiếu đến đối tượng được truyền. Nếu đối tượng là `list`, thao tác thay đổi tại chỗ có thể được người gọi nhìn thấy:

~~~python
def append_marker_in_place(items: list[str]) -> None:
    items.append("DONE")


def with_marker_copy(items: list[str]) -> list[str]:
    return [*items, "DONE"]


names = ["A", "B"]
append_marker_in_place(names)
assert names == ["A", "B", "DONE"]

more_names = with_marker_copy(names)
assert names == ["A", "B", "DONE"]
assert more_names == ["A", "B", "DONE", "DONE"]
~~~

**Hai hợp đồng khác nhau**:

- `append_marker_in_place`: thay đổi chính danh sách được truyền vào và không trả danh sách mới.
- `with_marker_copy`: tạo danh sách mới, không sửa danh sách đầu vào.

Tên hàm, tài liệu và kiểm thử phải thể hiện sự khác biệt. Không có quy tắc rằng “hàm luôn phải tránh biến đổi dữ liệu”: thuật toán sắp xếp tại chỗ và thao tác cập nhật có thể được thiết kế đúng. Nhưng việc thay đổi dữ liệu dùng chung phải **có chủ ý**, không gây bất ngờ.

### 6.4. Bẫy đối số mặc định mutable trong Python

Một lỗi điển hình:

~~~python
# KHÔNG NÊN DÙNG nếu muốn một danh sách mới ở mỗi lời gọi:
def bad_collect(value, bucket=[]):
    bucket.append(value)
    return bucket


first = bad_collect(1)
second = bad_collect(2)
assert first is second
assert second == [1, 2]
~~~

Đối tượng danh sách mặc định được tạo khi **định nghĩa hàm**, không được tạo lại cho mỗi lời gọi. Vì vậy các lần gọi không truyền `bucket` chia sẻ cùng danh sách, làm trạng thái tồn tại **ngoài phạm vi một lời gọi**.

Cách viết nếu muốn mỗi lời gọi có danh sách mới:

~~~python
def collect(value, bucket=None):
    if bucket is None:
        bucket = []
    bucket.append(value)
    return bucket


assert collect(1) == [1]
assert collect(2) == [2]
~~~

Đây không phải quy tắc chung cho mọi ngôn ngữ; nó là đặc điểm của **cách Python đánh giá đối số mặc định**. Với các kiểu bất biến như số nguyên và chuỗi, đối số mặc định thường không gây chính lỗi chia sẻ mutable này, dù vẫn cần xem logic hàm.

### 6.5. Kiểu trả về và tính rõ ràng

Một hàm có thể trả nhiều giá trị bằng tuple, hoặc một kiểu có tên:

~~~python
from typing import NamedTuple


class Stats(NamedTuple):
    minimum: int
    maximum: int
    count: int


def stats_nonempty(values: list[int]) -> Stats:
    if not values:
        raise ValueError("Cần ít nhất một phần tử")
    return Stats(min(values), max(values), len(values))


summary = stats_nonempty([4, 1, 8])
assert summary.minimum == 1
assert summary.maximum == 8
assert summary.count == 3
~~~

Tên trường giúp người gọi tránh nhầm `result[0]` với `result[1]`. Đối với giao diện công khai, một kiểu kết quả có cấu trúc thường dễ mở rộng, tài liệu hóa và kiểm thử hơn một tuple nhiều vị trí khó nhớ. Tuy nhiên, thay kiểu trả về của API hiện có có thể làm hỏng code gọi; cần phân biệt **thiết kế từ đầu** với **thay đổi sau khi đã phát hành**.

## 7. Che giấu chi tiết trạng thái qua giao diện có kiểm soát

### 7.1. Không cho người gọi phụ thuộc trực tiếp vào biểu diễn bên trong

Giả sử một hệ thống lưu số lượng hàng còn trong kho. Nếu công khai một danh sách hay dictionary mutable và cho mọi nơi sửa tùy ý, khó giữ bất biến “số lượng không âm”.

Thiết kế có thể dùng **một đối tượng với các thao tác có tên** thay vì cho người gọi gán trực tiếp biến trạng thái:

~~~python
class Stock:
    def __init__(self, initial_quantity: int):
        self._check_positive_or_zero(initial_quantity)
        self._quantity = initial_quantity

    @staticmethod
    def _check_positive_or_zero(value: int) -> None:
        if type(value) is not int or value < 0:
            raise ValueError("Số lượng phải là số nguyên không âm")

    @property
    def quantity(self) -> int:
        return self._quantity

    def add(self, amount: int) -> None:
        self._check_positive_or_zero(amount)
        self._quantity += amount

    def take(self, amount: int) -> bool:
        self._check_positive_or_zero(amount)
        if amount > self._quantity:
            return False
        self._quantity -= amount
        return True


stock = Stock(5)
assert stock.quantity == 5
assert stock.take(3) is True
assert stock.quantity == 2
assert stock.take(9) is False
assert stock.quantity == 2
stock.add(4)
assert stock.quantity == 6
~~~

Người gọi sử dụng `add`, `take` và thuộc tính đọc `quantity` mà không cần biết số lượng được lưu trong `_quantity`, trong một bản ghi DB hay được tính từ nhiều sự kiện. Bất biến **`quantity >= 0`** được duy trì nếu mọi cập nhật đi qua API đã kiểm tra, dùng đúng kiểu đầu vào và không có thay đổi ngoài những thao tác đó.

### 7.2. Bất biến biểu diễn và tính đóng gói

**Bất biến biểu diễn (representation invariant)** là điều phải luôn đúng về trạng thái nội bộ của một đối tượng sau các thao tác công khai hoàn tất. Với `Stock`:

\[
I:\quad \texttt{quantity}\in\mathbb{Z}
\ \land\ \texttt{quantity}\ge0.
\]

**Khởi tạo:** constructor từ chối số lượng âm và không phải số nguyên thông thường. **Duy trì:** `add` chỉ cộng giá trị không âm; `take` chỉ trừ khi còn đủ số lượng. **Kết luận:** người gọi có thể sử dụng API với kỳ vọng `quantity` vẫn không âm khi các thao tác hoàn tất bình thường.

Nếu người gọi có thể sửa `_quantity` bằng kỹ thuật ngoài giao diện, lập luận “mọi thay đổi đi qua API” không còn đúng. Trong Python, dấu gạch dưới đầu tên là **quy ước về thuộc tính nội bộ**, không phải tường bảo mật hay cơ chế private cứng.

### 7.3. Che giấu chi tiết khác bảo mật

Một API không phơi ra `_quantity` giúp **giảm sự lệ thuộc vào cách lưu trạng thái**, nhưng không ngăn kẻ tấn công sửa dữ liệu ngoài quy tắc nếu họ có quyền chạy mã trong cùng tiến trình hoặc truy cập trực tiếp cơ sở dữ liệu.

Để bảo vệ dữ liệu, hệ thống còn cần **xác thực, phân quyền, ràng buộc DB, giao dịch, cách ly tiến trình và kiểm soát quyền ở tầng phù hợp**. **Information hiding là nguyên tắc thiết kế phần mềm; access control là biện pháp thực thi quyền**. Chúng có thể hỗ trợ nhau nhưng không tương đương.

### 7.4. Không dùng ví dụ đơn luồng để khẳng định an toàn đồng thời

Hàm `Stock.take` minh họa bất biến của **một luồng thực thi nối tiếp**. Nếu nhiều tiến trình/luồng cùng đọc rồi cập nhật số lượng, một chuỗi kiểm tra–trừ có thể không nguyên tử dưới mô hình đồng thời. Trong hệ thống thực cần mutex, giao dịch cập nhật có điều kiện, mức cô lập và các cơ chế nhất quán phù hợp.

Không thể kết luận một thiết kế đã tránh bán vượt tồn kho chỉ vì đã che biến `_quantity`. **Trừu tượng hóa làm rõ ranh giới thao tác, nhưng tính nguyên tử phải được bảo đảm riêng.**

### 7.5. Che giấu cách lưu trữ để dễ thay đổi

Hôm nay `Stock` giữ một số nguyên trong RAM. Ngày mai có thể dùng một kho dữ liệu bền vững. Nếu người gọi chỉ phụ thuộc `take(amount)` và `quantity`, ta có cơ hội đổi **cơ chế lưu trữ** mà giảm tác động đến code khác.

Tuy nhiên, thay bộ nhớ cục bộ bằng cơ sở dữ liệu làm phát sinh **độ trễ, lỗi kết nối, giao dịch và khả năng không thành công**. Nếu phiên bản mới có thể lỗi mạng, hợp đồng có thể cần mở rộng để mô tả các lỗi ấy. Không nên tuyên bố “che giấu mọi khác biệt” khi những khác biệt **đang ảnh hưởng hành vi quan sát được**.

## 8. Hàm trong mô-đun: đặt ranh giới lớn hơn một file

### 8.1. Mô-đun là gì?

Một **mô-đun (module)** thường là đơn vị tổ chức code, tên, giao diện và phụ thuộc. Trong Python, một tệp `.py` thường là một mô-đun; trong ngôn ngữ khác, mô-đun có thể là package, namespace, thư viện hoặc đơn vị xuất/nhập định nghĩa với quy tắc riêng.

Nếu một chương trình có những nhóm trách nhiệm như **quy tắc tính giá**, **lưu trữ dữ liệu** và **giao diện người dùng**, tách chúng thành các mô-đun giúp:

- Gom những hàm cùng chủ đề thành một nơi.
- Công bố một tập tên **public API**.
- Giữ những helper triển khai ở phía trong.
- Thử riêng từng phần và theo dõi phụ thuộc.
- Thay cách thực hiện mà không sửa toàn bộ dự án nếu hợp đồng còn phù hợp.

### 8.2. Minh họa hai mô-đun Python

Giả sử đây là nội dung của **hai tệp riêng** trong một ví dụ cấu trúc dự án, không phải tệp cần tạo cho bài học này:

~~~python
# File: pricing.py

def discount_amount(subtotal_cents: int, percent: int) -> int:
    """Công khai: trả số cents giảm, làm tròn xuống."""
    _validate_discount(subtotal_cents, percent)
    return subtotal_cents * percent // 100


def _validate_discount(subtotal: int, percent: int) -> None:
    """Helper nội bộ theo quy ước Python."""
    if type(subtotal) is not int or subtotal < 0:
        raise ValueError("subtotal không hợp lệ")
    if type(percent) is not int or not (0 <= percent <= 100):
        raise ValueError("percent không hợp lệ")
~~~

~~~python
# File: app.py
from pricing import discount_amount


def checkout(subtotal_cents: int, percent: int) -> int:
    return subtotal_cents - discount_amount(subtotal_cents, percent)


if __name__ == "__main__":
    print(checkout(2500, 10))  # 2250
~~~

Trong `app.py`, code chỉ dựa vào hàm công khai `discount_amount`, không gọi `_validate_discount`. Nếu thay cách xác minh hoặc cách tính nội bộ mà giữ nguyên hợp đồng, `app.py` có thể không cần sửa.

**Dấu `_` trong Python là quy ước** cho tên nội bộ; về mặt kỹ thuật, người gọi vẫn có thể import trực tiếp helper. Sự ổn định của ranh giới phụ thuộc vào **thiết kế API và kỷ luật sử dụng**, không phải chỉ dựa vào một ký tự trong tên.

### 8.3. Import có hành vi thực thi

Khi import một mô-đun Python, các câu lệnh ở mức trên cùng của mô-đun có thể được thực thi trong quá trình nạp (với cơ chế cache module của runtime trong cùng tiến trình). Bởi vậy không nên đặt những tác dụng phụ lớn hoặc không mong muốn trong phần khởi tạo import:

~~~python
# Tránh làm điều này chỉ vì module được import:
# request_payment()
# delete_old_files()
# start_background_server()
~~~

Những công việc có ảnh hưởng lớn nên được đặt trong **hàm có tên và được gọi tại điểm điều phối phù hợp**, hoặc một quy trình khởi động được đặc tả. Cấu trúc `if __name__ == "__main__":` giúp phân biệt chạy một tệp như chương trình chính với import nó như mô-đun trong Python.

### 8.4. Phụ thuộc một chiều giúp dễ thay thế

Một hệ thống đơn giản có thể có hướng phụ thuộc:

~~~mermaid
flowchart TD
    A["Ứng dụng / API"] --> B["Quy tắc nghiệp vụ"]
    A --> C["Lớp điều phối I/O"]
    C --> D["Database adapter"]
    B --> E["Hàm tính toán và kiểu dữ liệu"]
~~~

Nếu lớp tính toán thuần lại import trực tiếp ứng dụng để đọc cấu hình, còn ứng dụng import nó để tính kết quả, có thể tạo **vòng phụ thuộc (circular dependency)** khó khởi tạo, kiểm thử và bảo trì.

Một nguyên tắc hữu ích là các tầng trừu tượng **không nên phụ thuộc vào chi tiết không cần thiết của tầng khác**. Tuy nhiên không phải mọi sơ đồ nhiều tầng đều tốt: với ứng dụng nhỏ, tách hàng chục mô-đun chỉ để thêm lớp chuyển tiếp vô nghĩa có thể làm code khó theo dõi hơn.

### 8.5. Công khai vừa đủ

Một mô-đun cung cấp càng nhiều tên và trạng thái mutable công khai, càng có nhiều cơ hội các nơi khác phụ thuộc vào chi tiết mà sau này muốn thay đổi. **Public API nên nhỏ và nhất quán**, nhưng đủ thông tin để dùng đúng:

| Nên công khai | Có thể giữ nội bộ |
| --- | --- |
| Hàm mang ý nghĩa nghiệp vụ | Vòng lặp, helper chỉ phục vụ thuật toán |
| Kiểu và cấu trúc dữ liệu được người gọi cần | Vùng cache tạm, chỉ số trung gian |
| Ràng buộc đầu vào và lỗi quan sát được | Cách tổ chức các nhánh xử lý |
| Cam kết thứ tự, độ chính xác và tác dụng phụ | Tối ưu hóa mà không đổi ngữ nghĩa |
| Chi phí/giới hạn quan trọng đối với người gọi | Cấu trúc lưu trữ nếu không phải cam kết API |

**Che giấu không có nghĩa viết tài liệu ít đi.** Giao diện càng nhỏ thì những thông tin đã chọn công khai — tiền điều kiện, hậu điều kiện, kiểu, lỗi, tính nhất quán — càng cần rõ ràng.

## 9. Hàm thuần, tính quyết định và ranh giới với I/O

### 9.1. Hàm thuần là gì?

Một **hàm thuần (pure function)** có hai tính chất cốt lõi trong mô hình đang xét:

1. **Cùng đối số đầu vào, cùng kết quả**, không phụ thuộc trạng thái ẩn có thể thay đổi.
2. **Không tạo tác dụng phụ quan sát được** bên ngoài kết quả trả về.

Ví dụ:

~~~python
def area_rectangle(width: int, height: int) -> int:
    if width < 0 or height < 0:
        raise ValueError("Kích thước phải không âm")
    return width * height


assert area_rectangle(3, 5) == 15
assert area_rectangle(3, 5) == 15
~~~

Hàm này tính kết quả dựa trên tham số và không sửa trạng thái bên ngoài trong miền số nguyên đã định. Cách viết ấy cho phép người đọc **suy luận cục bộ**: không cần kiểm tra một biến toàn cục có thể thay đổi giữa hai lời gọi.

### 9.2. Một hàm có vẻ đơn giản nhưng có phụ thuộc ẩn

~~~python
from datetime import date


def is_past_due_hidden(due_date: date) -> bool:
    return due_date < date.today()
~~~

Kết quả của `is_past_due_hidden(d)` có thể khác vào ngày mai, dù đối số `due_date` giữ nguyên. Điều này không làm hàm vô dụng, nhưng thời gian hiện tại là **một phụ thuộc** chưa hiện trên giao diện hàm.

Để tạo phần logic dễ kiểm tra:

~~~python
from datetime import date


def is_past_due(due_date: date, today: date) -> bool:
    return due_date < today


assert is_past_due(date(2026, 1, 1), date(2026, 1, 2))
assert not is_past_due(date(2026, 1, 2), date(2026, 1, 2))


def check_past_due_now(due_date: date) -> bool:
    return is_past_due(due_date, date.today())
~~~

`is_past_due` là phần **logic thuần**; `check_past_due_now` thực hiện việc **đọc đồng hồ hệ thống** ở ranh giới bên ngoài. Nếu ứng dụng quan tâm múi giờ, lịch kinh doanh hoặc timestamp thay vì date, hợp đồng phải bổ sung chính sách tương ứng; không tự coi “hôm nay” là khái niệm duy nhất trong mọi hệ thống.

### 9.3. Functional core, imperative shell

Một cách tổ chức hữu ích là:

- **Functional core:** các hàm nhận dữ liệu, tính toán và trả dữ liệu mà không làm I/O.
- **Imperative shell:** phần đọc file, nhận HTTP, lấy dữ liệu DB, gọi đồng hồ, ghi kết quả hoặc gửi sự kiện.

~~~mermaid
flowchart TD
    A["HTTP/file/DB: lấy dữ liệu"] --> B["Chuẩn hóa đầu vào"]
    B --> C["Các hàm nghiệp vụ thuần"]
    C --> D["Tạo dữ liệu kết quả"]
    D --> E["Ghi DB / trả HTTP / in báo cáo"]
~~~

Mục đích không phải “mọi chương trình đều phải thuần”. Một dịch vụ hữu ích phải tương tác với thế giới bên ngoài. Mục đích là **đưa phần tính toán vào vùng có hợp đồng rõ và dễ kiểm thử**, còn những tác dụng phụ cần thiết được **thực hiện có kiểm soát**.

### 9.4. Dependency injection: biến phụ thuộc thành đầu vào

**Dependency injection** nghĩa là cung cấp phụ thuộc cho một thành phần từ bên ngoài, thay vì để nó tự tạo hoặc tự tìm phụ thuộc cứng trong nội bộ. Với hàm, đôi khi chỉ cần truyền **một callable**.

~~~python
from collections.abc import Callable


def sum_external_values(fetch: Callable[[], list[int]]) -> int:
    values = fetch()
    return sum(values)


def fake_fetch() -> list[int]:
    return [4, -1, 7]


assert sum_external_values(fake_fetch) == 10
~~~

Trong test, `fake_fetch` thay thế thao tác đọc file/DB. Trong ứng dụng thật, `fetch` có thể là một hàm truy vấn cơ sở dữ liệu với cùng hợp đồng. Người viết `sum_external_values` không cần biết chuỗi kết nối hay câu SQL; phụ thuộc **được chỉ ra ở tham số**, nhờ đó dễ kiểm thử.

Nhưng dependency injection **không tự biến hàm thành thuần**: `fetch()` vẫn có thể làm I/O, báo lỗi hoặc trả dữ liệu thay đổi. Muốn suy luận thuần cho phép cộng, nên tách thêm `sum_values(values)` chỉ nhận dữ liệu đã được cung cấp.

### 9.5. Khi nào không cần một lớp trừu tượng?

Trong chương trình nhỏ, truyền một hàm hoặc một object rõ ràng đã đủ; tạo nhiều interface và adapter chỉ để gọi `a+b` có thể tăng độ phức tạp không cần thiết. Chọn mức trừu tượng dựa trên **những phụ thuộc thực sự cần thay thế, kiểm thử hoặc giữ ổn định**, không dựa vào mong muốn áp dụng mọi mẫu thiết kế.

## 10. Thiết kế hành vi lỗi: chi tiết xử lý phải ẩn, lỗi quan trọng phải rõ

### 10.1. Phân biệt kết quả hợp lệ và lỗi

Giả sử hàm tìm vị trí xuất hiện đầu tiên của một giá trị:

~~~python
def first_index(values: list[int], target: int) -> int | None:
    for i, value in enumerate(values):
        if value == target:
            return i
    return None


assert first_index([5, 3, 5], 5) == 0
assert first_index([5, 3, 5], 9) is None
~~~

`0` là một **kết quả hợp lệ**: phần tử được tìm ở vị trí đầu tiên. Trong Python:

~~~python
answer = first_index([5, 3, 5], 5)
assert answer is not None  # Đúng.
assert not bool(answer)     # 0 là falsy, nhưng không có nghĩa là "không tìm thấy".
~~~

Do đó `None` được dùng làm tín hiệu **không có kết quả**, thay vì dùng kiểm tra truthiness. Một API khác có thể chọn `-1`, `Option` hoặc một kiểu `Result`, nhưng phải xác định rõ để không nhập nhằng với miền giá trị thật.

### 10.2. Báo lỗi thay vì âm thầm sửa hoặc nuốt lỗi

Ví dụ parse số nguyên không âm từ chuỗi:

~~~python
def parse_nonnegative_integer(text: str) -> int:
    if not isinstance(text, str):
        raise TypeError("Cần chuỗi")

    normalized = text.strip()
    if not normalized:
        raise ValueError("Không được để trống")

    try:
        result = int(normalized, 10)
    except ValueError as exc:
        raise ValueError("Chuỗi không biểu diễn số nguyên thập phân") from exc

    if result < 0:
        raise ValueError("Giá trị phải không âm")
    return result


assert parse_nonnegative_integer(" 42 ") == 42
assert parse_nonnegative_integer("0") == 0
~~~

Hợp đồng ở đây dùng **quy tắc parse của `int(text,10)` trong Python** (với các hình thức chuỗi mà runtime chấp nhận), bỏ khoảng trắng đầu/cuối và từ chối số âm. Nếu ứng dụng yêu cầu **chỉ ASCII digits 0–9** hoặc cấm dấu `+`, phải đặc tả và kiểm tra bổ sung; tên `parse_nonnegative_integer` một mình không cho biết mọi quy tắc nhập liệu.

Không nên viết:

~~~python
def bad_parse(text: str) -> int:
    try:
        return int(text)
    except Exception:
        return 0  # Sai: lỗi nhập liệu bị ngụy trang thành số 0 hợp lệ.
~~~

Nếu người gọi dùng kết quả để tính giá, xác thực giới hạn hay ghi số lượng, việc coi mọi lỗi như 0 có thể tạo sai lệch nghiêm trọng. Một **hàm được trừu tượng hóa tốt không che giấu lỗi có ý nghĩa đối với người gọi**.

### 10.3. Không bắt rồi bỏ qua mọi exception

~~~python
# Mẫu nguy hiểm:
# try:
#     save_order(order)
# except Exception:
#     pass
~~~

Trong thực tế, `save_order` có thể thất bại vì mạng, kiểm tra ràng buộc, hết đĩa hoặc bug lập trình. Nuốt mọi lỗi rồi tiếp tục như thể đã lưu xong làm phá **hậu điều kiện nghiệp vụ**. Có thể cần **retry có giới hạn**, trả lỗi có cấu trúc, ghi log phù hợp hoặc hủy giao dịch, tùy đặc tả.

Nếu chuyển một ngoại lệ hạ tầng thành một lỗi nghiệp vụ có tên, nên **giữ ngữ cảnh cần thiết** và tránh rò rỉ thông tin nhạy cảm trong thông báo trả cho khách hàng.

### 10.4. Lỗi như một phần của public API

Một giao diện hữu ích có thể ghi:

> `lookup_user(user_id)` trả `User` nếu tìm thấy, `None` nếu ID hợp lệ nhưng không có người dùng, ném `InvalidIdError` nếu ID sai định dạng và `StorageUnavailableError` khi kho dữ liệu không đáp ứng.

Người dùng không cần biết hệ thống dùng câu SQL nào, nhưng **phải phân biệt không có dữ liệu với việc không thể truy vấn dữ liệu**. Nếu không, chương trình có thể hiểu nhầm “DB đang lỗi” là “người dùng không tồn tại”.

### 10.5. Hợp đồng có thể gồm tính kết thúc và giới hạn tài nguyên

Một hàm đệ quy trên đồ thị có chu trình có thể chạy mãi nếu không quản lý tập đỉnh đã thăm; một hàm xử lý tệp lớn có thể dùng hết RAM nếu đọc toàn bộ thay vì streaming. Không thể coi “che giấu xử lý” là lý do bỏ qua giới hạn quan trọng.

Với API phục vụ truy vấn mạng, giới hạn **timeout**, **số bản ghi tối đa**, **kích thước dữ liệu**, **retry** và **hủy yêu cầu** có thể là phần thiết yếu của hợp đồng. Người gọi cần biết khi nào một lời gọi **có thể chặn** hoặc **có thể thất bại** để thiết kế phần còn lại an toàn.

## 11. Kiểu dữ liệu và giao diện hàm có thể kiểm tra

### 11.1. Type hints giúp mô tả miền giá trị

Trong Python:

~~~python
def find_nonnegative(values: list[int]) -> list[int]:
    return [x for x in values if x >= 0]


assert find_nonnegative([-1, 0, 2]) == [0, 2]
~~~

Các type hints `list[int]` có ích cho người đọc, IDE và công cụ phân tích tĩnh, nhưng Python không tự xác minh tất cả phần tử đầu vào ở runtime. Một lời gọi truyền `["a", "b"]` vẫn có thể tới thân hàm rồi gây lỗi khi so sánh với 0.

Do đó khi nhận dữ liệu từ file, HTTP hoặc cơ sở dữ liệu, cần **validation tại ranh giới tin cậy**, thay vì xem type hint là bằng chứng đầu vào chắc chắn đúng.

### 11.2. Kiểu trả về làm rõ kết quả không tồn tại

`int | None` gợi ý rằng hàm có thể trả một số nguyên hoặc không có kết quả. Nhưng kiểu này **không nói hết** ý nghĩa: `None` là “không tìm thấy”, “chưa xử lý”, “không có quyền” hay “dịch vụ lỗi”? Nếu có nhiều trạng thái, nên cân nhắc kiểu kết quả có nhãn:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class LookupFound:
    value: str


@dataclass(frozen=True)
class LookupMissing:
    reason: str = "not_found"


LookupResult = LookupFound | LookupMissing


def local_lookup(data: dict[str, str], key: str) -> LookupResult:
    if key in data:
        return LookupFound(data[key])
    return LookupMissing()


outcome = local_lookup({"a": "Alice"}, "a")
assert isinstance(outcome, LookupFound)
assert outcome.value == "Alice"
~~~

Hai kiểu kết quả tạo **nhãn ngữ nghĩa** rõ hơn một giá trị đặc biệt. Nếu thêm trạng thái lỗi kết nối, có thể tạo kiểu tương ứng hoặc dùng ngoại lệ theo phong cách dự án. Việc chuyển từ API cũ trả `None` sang union kiểu mới là **thay đổi hợp đồng**, cần xem nơi gọi và kiểm thử.

### 11.3. Tổng quát hóa bằng tham số kiểu khi có quy luật chung

Một hàm “tìm phần tử đầu tiên thỏa điều kiện” có thể hoạt động với nhiều kiểu phần tử:

~~~python
from collections.abc import Callable, Iterable
from typing import TypeVar

T = TypeVar("T")


def first_matching(
    values: Iterable[T],
    predicate: Callable[[T], bool]
) -> T | None:
    for value in values:
        if predicate(value):
            return value
    return None


assert first_matching([3, 8, 11], lambda x: x > 5) == 8
assert first_matching(["a", "bb"], lambda s: len(s) == 3) is None
~~~

Ở đây, `first_matching` trừu tượng hóa **cơ chế duyệt và dừng khi thỏa**, còn `predicate` biểu diễn **điều kiện có thể thay đổi**. Đối với dữ liệu có thể có chính giá trị `None`, việc dùng `None` làm tín hiệu không tìm thấy có thể nhập nhằng. Khi cần hỗ trợ mọi T kể cả `None`, hãy dùng **sentinel riêng** hoặc kiểu kết quả có nhãn.

Không phải mọi thuật toán cần được làm generic. Tổng quát hóa quá mức có thể khiến hợp đồng khó hiểu, đòi nhiều callback và làm che khuất bài toán gốc. Chỉ nên tổng quát hóa những phần **thực sự chung và ổn định**.

### 11.4. Interface ở ngôn ngữ có kiểu tĩnh

Trong TypeScript, Java, C# hoặc C++, giao diện hàm có thể được kiểm tra theo hệ thống kiểu mạnh hơn so với type hints Python theo cấu hình thông thường. Ví dụ TypeScript:

~~~typescript
type PriceLine = {
  unitPriceCents: number;
  quantity: number;
};

function lineTotal(line: PriceLine): number {
  return line.unitPriceCents * line.quantity;
}

const total = lineTotal({ unitPriceCents: 2500, quantity: 2 });
// total = 5000
~~~

TypeScript kiểm tra cấu trúc kiểu trong quá trình phát triển nhưng kiểu **không tự xác minh ở runtime** một JSON từ mạng. `number` trong JavaScript/TypeScript còn dùng kiểu số dấu phẩy động thông dụng, nên nếu muốn tính tiền chính xác từng đơn vị với giá trị lớn và nhiều phép toán, phải xét phạm vi số nguyên an toàn, quy tắc làm tròn và biểu diễn phù hợp.

**Kiểu dữ liệu là một lớp của hợp đồng, không thay thế toàn bộ hợp đồng.** Quy tắc “số lượng dương”, “người dùng có quyền” hoặc “dữ liệu phải được sắp xếp” thường cần validation, kiểu tinh hơn hoặc chứng minh riêng.

### 11.5. Đặt tên theo đơn vị để tránh lỗi

`total`, `amount` và `time` là các tên dễ mơ hồ nếu không nói **đơn vị**. Trái lại, `price_cents`, `timeout_seconds`, `distance_meters` cho người gọi nhiều thông tin hơn.

Trong API lớn, có thể định nghĩa **kiểu riêng cho đơn vị đo** thay vì chỉ dùng `int`/ `float`, để giảm khả năng truyền nhầm giữa cents và đồng, giây và mili giây. Đây là một dạng trừu tượng hóa có ý nghĩa: kiểu đặt tên cho một khái niệm và các quy tắc hợp lệ của nó.

## 12. Thay cách triển khai mà không phá vỡ hợp đồng

### 12.1. Thế nào là một thay đổi nội bộ?

Giả sử API công khai:

~~~python
def contains_value(values: list[int], target: int) -> bool:
    return target in values
~~~

Hợp đồng: nhận một danh sách số nguyên và một số nguyên, trả `True` nếu có phần tử bằng `target`, không sửa danh sách đầu vào.

Một phiên bản khác có thể dùng vòng lặp thủ công:

~~~python
def contains_value_loop(values: list[int], target: int) -> bool:
    for value in values:
        if value == target:
            return True
    return False
~~~

Hai cách có cùng kết quả, cùng trường hợp không tìm thấy và cùng tính không thay đổi dữ liệu trong mô hình. Nếu thay thế mà giữ đúng cam kết **bên ngoài**, đó là ví dụ thay **chi tiết xử lý**.

### 12.2. Một thay đổi trông nhỏ nhưng thực ra phá hợp đồng

Giả sử phiên bản mới:

- Chỉ kiểm tra 100 phần tử đầu để chạy nhanh.
- Sắp xếp `values` tại chỗ trước khi tìm.
- Trả chỉ số thay vì boolean.
- Báo `True` khi không thể đọc dữ liệu.
- Chuyển so sánh từ **phân biệt hoa thường** sang **không phân biệt** mà không thông báo.

Những thay đổi này ảnh hưởng **hành vi người gọi có thể quan sát**. Không được gọi chúng là “chỉ refactor” nếu đặc tả cũ không cho phép.

### 12.3. Tương thích ngược có nhiều mức

| Mức | Ví dụ | Rủi ro |
| --- | --- | --- |
| Tương thích cú pháp | Tên, tham số và kiểu trả về còn như cũ | Chưa bảo đảm cùng ngữ nghĩa |
| Tương thích ngữ nghĩa | Cùng kết quả, lỗi và tác dụng phụ theo hợp đồng | Cần kiểm thử và lập luận |
| Tương thích hiệu năng | Không làm xấu các cam kết quan trọng về độ trễ, RAM | Thay thuật toán có thể tăng độ trễ |
| Tương thích dữ liệu | Cùng schema, đơn vị, định dạng, thứ tự được cam kết | Đổi biểu diễn có thể làm mất dữ liệu |
| Tương thích vận hành | Cùng yêu cầu cấu hình, quyền, kết nối, tài nguyên | Thay backend có thể cần hạ tầng mới |

Đôi khi giao diện kỹ thuật không thay, nhưng hệ thống mới phải gọi mạng và có thể timeout, còn bản cũ chỉ đọc RAM. Trong một ứng dụng có deadline nghiêm hoặc cần chạy offline, đó là thay đổi **quan trọng đối với người gọi**. Che giấu chi tiết chỉ thành công khi **giữ được những cam kết đáng kể**.

### 12.4. Phiên bản hóa API và thay đổi có kiểm soát

Nếu cần đổi hợp đồng, có thể:

1. Thêm một API mới có tên/kiểu rõ để cùng tồn tại với bản cũ.
2. Công bố thay đổi, ràng buộc và hướng di chuyển.
3. Tạo kiểm thử hồi quy cho hành vi được giữ.
4. Loại bỏ bản cũ sau một giai đoạn chuyển tiếp theo chính sách dự án.

Quy tắc đánh số phiên bản (ví dụ *semantic versioning*) chỉ có ích khi dự án **định nghĩa public API thực sự là gì**. Tăng số phiên bản không tự làm một thay đổi phá tương thích trở nên an toàn cho chương trình đang dùng.

### 12.5. Che giấu chi tiết là cam kết kiến trúc hai phía

Người **thiết kế** phải giữ giao diện ổn định trong phạm vi cam kết và tránh để thông tin triển khai rò rỉ không cần thiết. Người **sử dụng** phải tránh phụ thuộc vào chi tiết không được hứa: tên helper nội bộ, thứ tự duyệt không cam kết, khóa cache hay tốc độ dựa trên một hiện thực cụ thể.

Nếu cả hai phía tuân theo ranh giới ấy, việc đổi cách tính toán, lưu trữ và tối ưu có thể diễn ra với **ít thay đổi dây chuyền hơn**. Đây là lợi ích thực tế của abstraction và information hiding đối với bảo trì phần mềm.

## 13. Trừu tượng hóa có chi phí: đừng để giao diện che mất độ phức tạp

### 13.1. Hàm ngắn không đồng nghĩa thực thi rẻ

Xét:

~~~python
def sorted_copy(values: list[int]) -> list[int]:
    return sorted(values)
~~~

Thân hàm chỉ có **một dòng**, nhưng `sorted` phải thực hiện công việc sắp xếp. Với trường hợp so sánh tổng quát trên n phần tử dưới mô hình phù hợp, độ phức tạp có thể là **\(O(n\log n)\)** và cần bộ nhớ cho bản sao/cấu trúc tạm. Đổi tên thao tác thành `sorted_copy` không làm công việc biến mất.

Ngược lại, một hàm dài hơn để tính một giá trị cố định từ ba đối số có thể vẫn là \(O(1)\). **Đếm số dòng code hoặc số lời gọi hàm không phải cách phân tích độ phức tạp.**

### 13.2. Chi phí lời gọi và lợi ích bảo trì

Một lời gọi hàm có thể liên quan đến:

- Chuẩn bị đối số và khung thực thi.
- Kiểm tra hoặc chuyển đổi kiểu ở ranh giới.
- Thực hiện code trong hàm và trả giá trị.
- Cấp phát kết quả hoặc dữ liệu tạm.
- Ghi log, đo thời gian, kiểm tra quyền, nếu hợp đồng yêu cầu.

Trình biên dịch hoặc runtime có thể **inline** một hàm, giảm overhead lời gọi trong trường hợp phù hợp. Nhưng đó là **tối ưu hóa của công cụ**, không phải lý do bỏ qua hợp đồng API. Với chương trình thông thường, sự rõ ràng của hàm có thể đáng giá hơn vài phép gọi; còn trong đoạn xử lý hàng tỷ phần tử, cần đo hiệu năng sau khi thiết kế đúng.

### 13.3. Tổng chi phí qua nhiều lớp

Giả sử `process_request` gọi `load_records`, `filter_records` rồi `save_result`. Một mô hình đơn giản:

\[
T_{\mathrm{request}}
=T_{\mathrm{load}}
+T_{\mathrm{filter}}
+T_{\mathrm{save}}
+T_{\mathrm{overhead}}.
\]

Nếu `filter_records` duyệt n phần tử một lần thì chi phí CPU có thể là \(O(n)\), nhưng `load_records` đọc n dòng từ mạng hoặc đĩa có thể chiếm phần lớn **thời gian vật lý**. Nếu `save_result` gọi cơ sở dữ liệu **một lần cho mỗi bản ghi**, số round trip có thể là O(n), kéo theo chi phí I/O cao.

Khi muốn tối ưu:

1. **Đo ở ranh giới thực tế** và xác định nút thắt.
2. Giữ hợp đồng đầu vào/đầu ra và tính đúng.
3. Đổi thuật toán/cấu trúc dữ liệu bên trong, hoặc giảm I/O bằng batch/chỉ mục nếu phù hợp.
4. Kiểm tra lại các tác dụng phụ, thứ tự và trường hợp lỗi.

Một API rõ có thể giúp thay đổi nội bộ; nhưng nếu giao diện buộc gọi DB từng bản ghi, ranh giới ấy **có thể cần thiết kế lại** để cho phép batch. Khi đó đây là thay đổi hợp đồng có chủ ý, không chỉ tối ưu bên trong.

### 13.4. Trừu tượng hóa cũng tác động bộ nhớ

Một hàm có thể trả **danh sách mới** để tránh tác dụng phụ:

~~~python
def doubled_copy(values: list[int]) -> list[int]:
    return [x * 2 for x in values]
~~~

Cách này dễ suy luận vì không thay đổi danh sách đầu vào, nhưng cần **\(O(n)\)** bộ nhớ cho danh sách kết quả, chưa kể đối tượng phần tử. Nếu dữ liệu rất lớn và người gọi chỉ cần duyệt một lần, có thể dùng generator:

~~~python
from collections.abc import Iterable, Iterator


def doubled_stream(values: Iterable[int]) -> Iterator[int]:
    for x in values:
        yield x * 2


assert list(doubled_stream([1, 2, 3])) == [2, 4, 6]
~~~

Generator giữ trạng thái thực thi và chỉ tính khi được duyệt. Nhưng **hợp đồng thay đổi**: kết quả không phải list, có thể chỉ duyệt được một lần nếu nguồn cũng một lần, và lỗi trong quá trình xử lý có thể xuất hiện **khi duyệt**, không phải lúc tạo generator. Vì thế đổi list thành generator không phải luôn là refactor hoàn toàn trong suốt.

### 13.5. Cache/memoization thay đổi bối cảnh

Với **hàm thuần** trên đầu vào có thể làm khóa và kết quả không thay đổi theo thời gian, memoization có thể giảm tính toán lặp:

~~~python
from functools import lru_cache


@lru_cache(maxsize=128)
def fibonacci(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    if n < 2:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)
~~~

Trong phạm vi cache đủ giữ những trạng thái cần thiết và n không vượt giới hạn đệ quy, việc ghi nhớ tránh tính trùng bài toán con. Đổi lại, cache dùng thêm **bộ nhớ** và có chính sách loại bỏ giá trị. Với n lớn, lời gọi đệ quy vẫn có thể chạm giới hạn stack ngay cả khi memoization giảm tổng công việc.

Nếu hàm phụ thuộc **thời gian, quyền người dùng hoặc trạng thái DB** mà không được đưa vào khóa/phiên bản, cache có thể trả **kết quả cũ hoặc không hợp lệ**. Giao diện tốt không che giấu điều kiện **hiệu lực dữ liệu** mà người gọi cần biết.

### 13.6. Độ phức tạp thuộc về hợp đồng khi nó quyết định tính khả thi

Nhiều API không hứa thời gian tuyệt đối, nhưng có hệ thống cần giới hạn n, deadline hoặc ngân sách bộ nhớ rõ ràng. Ví dụ một bộ giải tối ưu có thể mất thời gian mũ trên đầu vào lớn; giấu nó sau tên `optimize()` không khiến thuật toán phù hợp với một HTTP request timeout 2 giây.

Nếu một phương thức có thể chạy rất lâu, dùng nhiều RAM hoặc chặn I/O, nên ghi rõ **giới hạn, khả năng timeout, cách hủy và phạm vi sử dụng**. Che giấu chi tiết triển khai không được dẫn đến **che giấu rủi ro vận hành**.

## 14. Kiểm thử theo hợp đồng thay vì bám vào chi tiết cài đặt

### 14.1. Unit test nên hỏi “đúng điều đã hứa chưa?”

Với `sum_positive`:

~~~python
def test_sum_positive() -> None:
    assert sum_positive([]) == 0
    assert sum_positive([-7, -1]) == 0
    assert sum_positive([0, 3, -2, 5]) == 8
    assert sum_positive([1, 2, 3]) == 6

    original = [4, -1, 2]
    assert sum_positive(original) == 6
    assert original == [4, -1, 2]  # Không sửa đầu vào.
~~~

Các bài kiểm tra này dựa vào **nghĩa đầu ra và side effect**. Chúng không giả định hàm phải dùng một vòng `for` cụ thể. Nếu sau này ta viết lại bằng `sum(x for x in numbers if x > 0)`, các test vẫn có ý nghĩa.

### 14.2. Các lớp kiểm thử nên bổ sung cho nhau

| Loại kiểm thử | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Unit test** | Một hàm giữ hợp đồng không? | `percentage_discount_cents` làm tròn đúng |
| **Property-based test** | Các thuộc tính chung có giữ trên nhiều dữ liệu? | Tổng số dương không âm |
| **Integration test** | Các thành phần ghép lại có tương tác đúng? | Đọc đơn hàng, tính giá, ghi DB |
| **Contract test** | Một adapter có đáp ứng giao diện đã công bố? | Kho lưu trữ thật/fake cùng quy tắc lỗi |
| **Regression test** | Thay code có phá hành vi đã có? | Ca lỗi đã sửa không tái diễn |
| **Performance test** | Thời gian/RAM/I/O có đáp ứng ngưỡng? | Batch 100.000 dòng trong giới hạn tài nguyên |

**Unit test không thay thế integration test**: fake DB trả dữ liệu đúng không chứng minh câu SQL thật đúng hay giao dịch đã được commit. Ngược lại, integration test thường chậm hơn và khó cô lập nguyên nhân lỗi hơn.

### 14.3. Test double cần mô phỏng đúng hợp đồng

Dependency injection cho phép một adapter giả thay adapter thật:

~~~python
from collections.abc import Callable


def count_positive_from(fetch: Callable[[], list[int]]) -> int:
    values = fetch()
    return sum(1 for x in values if x > 0)


def fake_fetch() -> list[int]:
    return [-2, 0, 3, 9]


assert count_positive_from(fake_fetch) == 2
~~~

Tuy nhiên, một fake quá “hiền” có thể **không bao giờ ném lỗi mạng**, không trả dữ liệu trống hoặc không tạo tình huống trùng lặp như nguồn thật. Vì thế khi kiểm thử thành phần có I/O, cần cả **ca lỗi**, **timeout**, **không tìm thấy** và **kiểm thử tích hợp** với hạ tầng thích hợp.

### 14.4. Kiểm thử thuộc tính giúp phát hiện bug không thấy ở ví dụ đơn lẻ

Với `sum_positive` trên danh sách số nguyên, có các thuộc tính:

\[
\operatorname{sumPositive}(a\mathbin{+\!\!+}b)
=\operatorname{sumPositive}(a)
+\operatorname{sumPositive}(b),
\]

trong đó \(+\!\!+\) là phép **nối dãy**, không phải cộng từng phần tử. Và:

\[
\operatorname{sumPositive}(a)\ge0.
\]

Ta có thể sinh nhiều danh sách nhỏ để kiểm tra cả hai tính chất:

~~~python
from itertools import product


for n in range(5):
    for values in product((-2, -1, 0, 1, 2), repeat=n):
        a = list(values)
        assert sum_positive(a) >= 0
        assert sum_positive(a + [3, -7]) == sum_positive(a) + 3
~~~

Việc vét cạn miền nhỏ là cách tìm phản ví dụ hiệu quả; nhưng **không chứng minh bằng thực nghiệm** cho mọi độ dài và mọi số nguyên. Muốn có chứng minh tổng quát, cần dựa trên tính chất phép cộng và điều kiện lọc.

### 14.5. Kiểm thử không nên dựa vào helper nội bộ không thuộc hợp đồng

Giả sử hàm công khai dùng helper `_normalize`. Nếu test yêu cầu helper ấy có đúng ba câu lệnh hoặc gọi `str.strip` một lần, một thay đổi triển khai vô hại có thể làm test báo lỗi. Điều này làm **giảm lợi ích information hiding**.

Nên ưu tiên kiểm thử **giá trị, ngoại lệ, side effect và những tính chất được cam kết**. Với thuật toán phức tạp, vẫn có thể kiểm thử helper nội bộ để khoanh vùng lỗi, nhưng cần hiểu chúng có thể thay đổi khi refactor.

### 14.6. Một số ca biên cần có khi thiết kế hàm

- Dữ liệu rỗng, một phần tử, nhiều phần tử.
- Giá trị 0, âm, dương, trùng nhau.
- Không có kết quả, có một kết quả, nhiều kết quả.
- Đầu vào sai kiểu, thiếu trường, vượt giới hạn.
- Lỗi từ thư viện/hệ thống: file không tồn tại, mất kết nối, timeout.
- Tác dụng phụ bị thực hiện **hai lần** khi retry.
- Đối tượng mutable được dùng chung giữa các lời gọi.
- Khác biệt về Unicode, múi giờ, tiền tệ, độ dài bit khi thuộc miền dữ liệu.

Các ca này không phải danh sách bắt buộc giống nhau cho mọi bài toán. Hãy chọn từ **tiền điều kiện, hậu điều kiện và môi trường của API**; đó là ưu thế khi hợp đồng đã rõ.

## 15. Che giấu chi tiết trong hệ thống thật: bảo mật, đồng thời và dữ liệu

### 15.1. Ranh giới hàm không phải ranh giới tin cậy

Một hàm `save_user(user)` có thể giấu câu SQL bên dưới, nhưng không tự làm cho dữ liệu an toàn. Tại nơi tiếp nhận dữ liệu từ nguồn không tin cậy, hệ thống vẫn cần:

- Xác minh người gọi **đã được xác thực**.
- Kiểm tra **quyền** trên đối tượng đang thao tác.
- Kiểm tra/chuẩn hóa **định dạng và giới hạn kích thước** đầu vào.
- Dùng **câu truy vấn tham số hóa**, không ghép trực tiếp dữ liệu vào cú pháp SQL.
- Không để thông báo lỗi trả về lộ bí mật, token hoặc truy vấn nhạy cảm.

**Che giấu một câu SQL trong helper không ngăn SQL injection nếu helper vẫn ghép chuỗi sai.** Tính đúng và an toàn phải được bảo đảm ở tầng được phép xử lý các dữ liệu ấy.

### 15.2. API trông đơn giản có thể chứa nhiều thao tác không nguyên tử

Ví dụ:

~~~text
reserve_stock(product_id, quantity):
    đọc tồn kho
    nếu còn đủ, trừ tồn kho
    ghi đơn hàng
~~~

Người gọi nhìn thấy **một lời gọi hàm**, nhưng bên trong vẫn có thể gồm **nhiều câu lệnh DB**. Nếu hai yêu cầu chạy đồng thời hoặc một bước thất bại, thao tác có thể mất nhất quán.

Để cam kết “đặt hàng thành công thì tồn kho giảm đúng một lần và đơn hàng được ghi”, cần thiết kế **transaction**, **cơ chế cập nhật có điều kiện**, **idempotency** và xử lý retry theo hạ tầng. Một hàm gọi tên `reserve_stock` không tự đảm bảo tính nguyên tử.

### 15.3. Dấu vết kiểm toán và thông tin cần quan sát

Che giấu chi tiết không có nghĩa **không cần log hoặc metrics**. Trong vận hành, có thể cần biết:

- Một thao tác gọi DB mất bao lâu?
- Bao nhiêu lần retry xảy ra?
- Lỗi là do dữ liệu đầu vào, hạ tầng hay xung đột giao dịch?
- Một yêu cầu có được thực hiện thành công hay không?

Thiết kế tốt giữ **chi tiết nội bộ khỏi giao diện nghiệp vụ không cần biết**, nhưng vẫn cung cấp **quan sát vận hành** có kiểm soát. Log phải tránh ghi mật khẩu, token và dữ liệu cá nhân không cần thiết; nếu có correlation ID, nó nên giúp truy vết mà không biến thành thông tin bí mật bị rò rỉ.

### 15.4. Thay đổi đối tượng trong khi nhiều luồng đang đọc

Một hàm thuần trên danh sách số nguyên chỉ thực sự dễ suy luận nếu đầu vào **không bị thay đổi bất ngờ** trong lúc tính. Nếu luồng khác sửa cùng danh sách, kết quả có thể phụ thuộc thời điểm đọc, hoặc môi trường có thể phát sinh data race theo ngữ nghĩa ngôn ngữ.

Có thể áp dụng **snapshot bất biến**, **sở hữu dữ liệu một luồng**, **mutex**, **giao tiếp bằng thông điệp** hoặc cấu trúc concurrent đúng hợp đồng. Không nên coi việc “đưa logic vào hàm” đã tự tạo isolation.

### 15.5. Phân biệt ranh giới xử lý và ranh giới lưu trữ

Một hàm `get_summary()` có thể truy vấn DB rồi tổng hợp; nếu một tầng cache trả dữ liệu cũ, kết quả có thể khác dữ liệu nguồn hiện thời. Giao diện cần định nghĩa:

- Có cần **freshness** hay chấp nhận trễ?
- Một lời gọi có thể trả dữ liệu từ snapshot nào?
- Khi không truy vấn được nguồn, trả lỗi hay dữ liệu cũ?
- Thao tác đọc có phải tương thích với cập nhật đồng thời không?

Đây là những điều người gọi **cần biết để sử dụng đúng**, dù thuật toán lưu trữ, cache key và câu SQL vẫn được che giấu. **Abstraction hữu ích che sự phức tạp không cần thiết, không che những rủi ro ảnh hưởng đến hợp đồng.**

## 16. Tình huống tổng hợp: phân tích nhật ký theo từng lớp hàm

### 16.1. Bài toán và đặc tả

Một công cụ cần đọc nhật ký để đếm yêu cầu thành công và thất bại. Mỗi dòng có dạng:

~~~text
kind,count
~~~

Hợp đồng của định dạng:

- `kind` là `ok` hoặc `error`, phân biệt chữ hoa/thường.
- `count` là số nguyên thập phân **không âm**, viết bằng chữ số ASCII `0`–`9`, không có dấu cộng/trừ và tối đa 1.000.000.
- Cho phép khoảng trắng ở đầu/cuối dòng và hai bên dấu phẩy; không cho trường thừa.
- Một dòng dài quá 256 ký tự là không hợp lệ.
- Luồng không có dòng nào cho hai tổng bằng 0. Một **dòng trống** bên trong luồng là **dòng sai định dạng**, không được tự động bỏ qua.

Đầu ra gồm tổng số `ok`, tổng số `error` dưới dạng số nguyên và tỷ lệ lỗi được định dạng tới một chữ số thập phân. Những tổng đếm cần **chính xác**; biểu diễn tỷ lệ phần trăm có thể bị làm tròn theo định dạng.

### 16.2. Phân rã các trách nhiệm

~~~mermaid
flowchart TD
    A["Luồng dòng: file hoặc danh sách"] --> B["parse_event_line(line)"]
    B --> C["Event(kind, count)"]
    C --> D["summarize_events(lines)"]
    D --> E["Summary(ok, error)"]
    E --> F["format_summary(summary)"]
    F --> G["Báo cáo văn bản"]
~~~

Ta có ba nhóm hành vi có thể kiểm thử riêng:

1. **Phân tích một dòng:** cú pháp, kiểu, phạm vi và lỗi.
2. **Tổng hợp nhiều dòng:** tính đúng các tổng, luồng rỗng và xử lý dòng sai.
3. **Định dạng:** chuyển kết quả sang chuỗi mà không thay đổi tổng số nguyên.

Mỗi nhóm có **một lý do thay đổi chính**. Nếu đổi cách hiển thị tỷ lệ, không cần sửa parser; nếu tối ưu cách duyệt, không cần sửa luật định dạng đầu vào.

### 16.3. Kiểu dữ liệu và parser

~~~python
from dataclasses import dataclass
from typing import Literal
import re


@dataclass(frozen=True)
class Event:
    kind: Literal["ok", "error"]
    count: int


@dataclass(frozen=True)
class Summary:
    ok: int
    error: int

    @property
    def total(self) -> int:
        return self.ok + self.error


def parse_event_line(line: str) -> Event:
    if not isinstance(line, str):
        raise TypeError("Bản ghi phải là chuỗi")
    if len(line) > 256:
        raise ValueError("Dòng quá dài")

    pieces = line.strip().split(",")
    if len(pieces) != 2:
        raise ValueError("Cần đúng hai trường kind,count")

    kind, raw_count = (piece.strip() for piece in pieces)
    if re.fullmatch(r"[0-9]+", raw_count) is None:
        raise ValueError("count phải là số nguyên thập phân không âm")

    count = int(raw_count)
    if count > 1_000_000:
        raise ValueError("count vượt mức cho phép")

    if kind == "ok":
        return Event("ok", count)
    if kind == "error":
        return Event("error", count)
    raise ValueError("kind phải là ok hoặc error")


assert parse_event_line("ok,3") == Event("ok", 3)
assert parse_event_line(" error , 2 ") == Event("error", 2)
assert parse_event_line("ok,0") == Event("ok", 0)
~~~

`Event` biểu diễn bản ghi đã qua kiểm tra. `frozen=True` hạn chế gán lại thuộc tính trong cách sử dụng thông thường, nhưng **không tự bắt buộc mọi người gọi tạo Event đều đi qua `parse_event_line`**. Nếu bên ngoài tự tạo `Event("ok", -3)`, họ đã vi phạm quy tắc domain. Nếu cần bảo vệ mạnh hơn, đặt validation trong constructor hoặc dùng bộ tạo được kiểm soát.

### 16.4. Tổng hợp và định dạng

~~~python
from collections.abc import Iterable


def summarize_events(lines: Iterable[str]) -> Summary:
    ok_total = 0
    error_total = 0

    for line_number, line in enumerate(lines, start=1):
        try:
            event = parse_event_line(line)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Dòng {line_number} không hợp lệ") from exc

        if event.kind == "ok":
            ok_total += event.count
        else:
            error_total += event.count

    return Summary(ok=ok_total, error=error_total)


def format_summary(summary: Summary) -> str:
    error_percent = (
        0.0 if summary.total == 0
        else 100.0 * summary.error / summary.total
    )
    return (
        f"ok={summary.ok}; error={summary.error}; "
        f"error_rate={error_percent:.1f}%"
    )


sample_lines = ["ok,3\n", "error,2\n", "ok,5\n"]
summary = summarize_events(sample_lines)
assert summary == Summary(ok=8, error=2)
assert summary.total == 10
assert format_summary(summary) == (
    "ok=8; error=2; error_rate=20.0%"
)

assert summarize_events([]) == Summary(0, 0)
assert format_summary(Summary(0, 0)).endswith("0.0%")
~~~

`summarize_events` có thể nhận **generator hoặc luồng tệp**, không bắt buộc phải giữ toàn bộ đầu vào trong bộ nhớ. Theo mô hình phép cộng và thao tác số nguyên hằng số, thời gian là **\(O(n)\)** với n dòng và bộ nhớ cộng dồn là **\(O(1)\) ô** ngoài kích thước dòng đang xử lý. Với số nguyên có độ dài bit rất lớn, kích thước hai tổng vẫn tăng; phân tích cần tính thêm chi phí bit nếu muốn chính xác về byte.

Nếu gặp dòng sai định dạng, hàm **ném lỗi**, không trả một bản tổng hợp một phần như thể đã xử lý hết. Đó là quyết định hợp đồng. Một ứng dụng khác có thể chọn bỏ dòng sai, nhưng phải công bố chính sách và đo số dòng bị bỏ; không nên thay đổi âm thầm bên trong parser.

### 16.5. Giữ thao tác đọc file ở ngoài logic thuần

~~~python
from pathlib import Path


def summarize_file(path: Path) -> Summary:
    with path.open("r", encoding="utf-8") as stream:
        return summarize_events(stream)
~~~

Với cách chia này, `parse_event_line` kiểm thử bằng chuỗi, `summarize_events` kiểm thử bằng danh sách/generator và `format_summary` kiểm thử bằng một `Summary` biết trước. Chỉ `summarize_file` cần quyền truy cập file và phải xử lý lỗi I/O.

**Ranh giới bảo mật vẫn phải được thiết kế riêng.** Nếu `path` đến từ đầu vào không tin cậy, hệ thống cần quy định file nào được phép đọc và xác minh quyền/truy cập. Một hàm che `Path.open` **không tự ngăn việc truy cập file ngoài phạm vi được phép**.

### 16.6. Chứng minh qua bất biến và kiểm thử thuộc tính

Ở đầu mỗi lần lặp trong `summarize_events`, bất biến hữu ích:

> `ok_total` bằng tổng `count` của các bản ghi `ok` đã parse thành công; `error_total` bằng tổng `count` của những bản ghi `error` đã parse thành công; cả hai tổng không âm.

**Khởi tạo:** chưa có dòng, hai tổng bằng 0. **Duy trì:** mỗi dòng hợp lệ đóng góp vào chính xác một tổng. **Kết luận:** khi luồng hết mà không có lỗi, hai tổng đại diện cho toàn bộ bản ghi.

Ta có thể kiểm tra thêm tính chất **ghép hai luồng bằng cộng hai kết quả**:

~~~python
def test_summary_contract() -> None:
    first = ["ok,2", "error,3"]
    second = ["ok,5", "error,1"]

    one = summarize_events(first)
    two = summarize_events(second)
    combined = summarize_events(first + second)

    assert combined == Summary(
        ok=one.ok + two.ok,
        error=one.error + two.error,
    )
    assert combined.total == combined.ok + combined.error
    assert combined.ok >= 0 and combined.error >= 0


test_summary_contract()
~~~

Đây là kiểm thử một trường hợp cụ thể và một thuộc tính có cơ sở từ phép cộng; nó không thay thế chứng minh cho mọi đầu vào. Nếu thay cách tổng hợp bằng query DB hay xử lý batch, hợp đồng đầu ra vẫn có thể được giữ. Nhưng nếu đổi định dạng đầu vào từ `ok,3` thành JSON, đó là **thay đổi hợp đồng**, trừ khi tạo lớp chuyển đổi tương thích.

### 16.7. Điều gì được che giấu và điều gì phải công khai?

| Có thể che trong implementation | Phải rõ ở API/hợp đồng |
| --- | --- |
| Dùng `split`, regex hay parser khác | Định dạng hợp lệ và cách báo lỗi |
| Dùng `for` hay phép gộp song song | Kết quả tổng phải chính xác |
| Đọc file theo số byte/chunk thế nào | Encoding, chính sách dữ liệu không hợp lệ |
| Lưu biến trung gian ra sao | Có biến đổi đầu vào không, có side effect không |
| Cách kết xuất tỷ lệ phần trăm | Đơn vị, quy tắc làm tròn và trường hợp tổng 0 |

**Bài học cốt lõi:** tách hàm không chỉ để rút ngắn chương trình. Nó tạo những ranh giới độc lập về **cú pháp đầu vào**, **tính toán nghiệp vụ** và **cách trình bày**, giúp mỗi phần có hợp đồng và kiểm thử riêng.

## 17. Ngộ nhận và dấu hiệu trừu tượng hóa chưa tốt

### 17.1. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng hơn |
| --- | --- |
| “Đưa code vào hàm là đã trừu tượng hóa tốt.” | Hàm phải có **ý nghĩa/hợp đồng rõ**, không chỉ đổi vị trí dòng mã. |
| “Hàm càng ngắn càng tốt.” | Độ dài là tín hiệu để xem xét, **không phải thước đo duy nhất**; một hàm nhiều câu lệnh vẫn có thể làm đúng một trách nhiệm. |
| “Hàm có tên rõ thì không cần tài liệu.” | Tên không thể diễn tả hết tiền điều kiện, lỗi, tác dụng phụ, đơn vị và giới hạn. |
| “Signature quyết định toàn bộ hợp đồng.” | Hai hàm có cùng tham số/kiểu trả về có thể có hành vi rất khác nhau. |
| “Hàm không trả giá trị thì không phải hàm.” | Nhiều ngôn ngữ dùng cùng cơ chế hàm cho thao tác thực hiện hành động và trả `None`/`void`. |
| “Biến cục bộ chắc chắn không liên quan trạng thái chung.” | Một biến cục bộ có thể giữ tham chiếu tới danh sách/object được chia sẻ. |
| “Type hint kiểm tra dữ liệu ở runtime.” | Trong Python, chú thích kiểu thông thường **không tự chặn** mọi giá trị sai kiểu. |
| “Hàm có `@property` và tên `_private` thì bảo mật.” | Đây là cơ chế/quy ước thiết kế, không thay cho phân quyền và isolation. |
| “Nếu không cho người gọi thấy DB thì thao tác đã nguyên tử.” | Nhiều bước bên trong một hàm vẫn có thể bị xen kẽ hoặc lỗi giữa chừng. |
| “Mọi hàm tốt phải thuần.” | Hàm I/O và cập nhật trạng thái có thể cần thiết; điều quan trọng là side effect **rõ ràng và được quản lý**. |
| “Có dependency injection nghĩa là không còn I/O.” | Phụ thuộc được truyền vào vẫn có thể gọi DB, đồng hồ hoặc mạng. |
| “Tối ưu hóa nội bộ không bao giờ làm đổi API.” | Đổi kiểu, thứ tự, lỗi, đơn vị, độ tươi hoặc giới hạn có thể phá hợp đồng. |
| “Không có exception nghĩa là hoạt động thành công.” | Hàm có thể nuốt lỗi và trả giá trị sai; cần hợp đồng xử lý lỗi rõ. |
| “Unit test với fake DB đã chứng minh cả hệ thống đúng.” | Fake chưa kiểm tra SQL, giao dịch, phân quyền hay kết nối thật. |
| “Hàm một dòng chắc chắn chạy \(O(1)\).” | Một dòng có thể gọi sort, đọc file lớn hoặc thực hiện nhiều truy vấn DB. |
| “Che giấu chi tiết nghĩa là không được ghi log.” | Có thể che implementation khỏi người gọi nhưng vẫn **quan sát vận hành** có kiểm soát. |
| “Đổi list thành generator không ảnh hưởng người gọi.” | Kiểu kết quả, thời điểm thực thi, số lần duyệt và thời điểm báo lỗi có thể đổi. |
| “Một lỗi không tìm thấy cũng giống lỗi không đọc được DB.” | Hai trạng thái có ý nghĩa và hành động khắc phục khác nhau. |

### 17.2. Những “mùi” thiết kế cần xem xét

**God function:** một hàm vừa phân tích đầu vào, tính toán, ghi DB, gửi thông báo và tạo HTML. Nên xem liệu có thể chia theo các giai đoạn có hợp đồng riêng, nhưng không tách chỉ vì “quá 20 dòng”.

**Flag điều khiển nhiều chế độ:** một hàm có nhiều boolean như `format(data, compact, json_mode, skip_invalid, send_mail)` có thể biểu diễn quá nhiều trách nhiệm. Khi các chế độ có ý nghĩa rõ và khác nhau, tách thành hàm `to_json`, `to_text` hoặc dùng cấu hình có tên có thể dễ hiểu hơn. Tuy nhiên, một flag nhỏ, trực quan và ổn định **không tự động là lỗi**.

**Phụ thuộc ẩn:** hàm đọc biến global, timezone mặc định, biến môi trường hoặc singleton mà người gọi không biết. Nên xét đưa dữ liệu hoặc phụ thuộc vào tham số, cấu hình được khai báo hoặc adapter.

**Primitive obsession:** cùng một cặp `str, int` dùng để biểu diễn quá nhiều khái niệm, chẳng hạn mã tiền tệ và số cents. Có thể dùng kiểu dữ liệu có tên và validation để giảm nhầm đơn vị.

**Rò rỉ chi tiết triển khai:** người gọi phải truy cập `._cache`, sửa `._items`, biết khóa tạm hoặc thứ tự duyệt chưa được cam kết. Nên thêm thao tác công khai có ý nghĩa và bảo vệ bất biến.

**Shotgun surgery:** đổi một quy tắc nghiệp vụ phải sửa hàng chục nơi. Đây có thể là dấu hiệu **quy tắc chưa được tập trung trong một hàm/mô-đun có tên** hoặc mọi nơi đang tự cài đặt lại.

**Quá nhiều tầng bọc:** `run() → execute() → perform() → apply() → do_work()` mà mỗi hàm chỉ chuyển nguyên đối số và không bổ sung ý nghĩa, bảo đảm hay khả năng thay thế. Cách này có thể che mất luồng xử lý thay vì làm rõ nó.

### 17.3. Một ví dụ “che giấu” sai vì còn phụ thuộc ngầm

~~~python
# Thiết kế khó kiểm thử và dễ gọi sai.
CURRENT_DISCOUNT_PERCENT = 10


def total_after_global_discount(subtotal_cents: int) -> int:
    return subtotal_cents - (
        subtotal_cents * CURRENT_DISCOUNT_PERCENT // 100
    )
~~~

Nếu `CURRENT_DISCOUNT_PERCENT` thay đổi do cấu hình, lời gọi với cùng `subtotal_cents` có thể trả kết quả khác mà giao diện không cho người đọc thấy lý do. Trong môi trường nhiều luồng, trạng thái dùng chung còn làm khó kiểm soát hành vi.

Thiết kế rõ hơn:

~~~python
def total_after_discount(
    subtotal_cents: int, discount_percent: int
) -> int:
    discount = percentage_discount_cents(
        subtotal_cents, discount_percent
    )
    return subtotal_cents - discount


assert total_after_discount(1000, 10) == 900
assert total_after_discount(1000, 20) == 800
~~~

Giờ phụ thuộc vào mức giảm giá là **một đối số tường minh**. Nếu chính sách giảm giá bắt buộc đọc từ DB hoặc theo quyền người dùng, một lớp điều phối có thể lấy chính sách ấy rồi gọi phần tính toán. Không cần đưa câu SQL vào `total_after_discount` chỉ vì nó cần kết quả của một truy vấn.

### 17.4. Bộ câu hỏi để đánh giá một trừu tượng

Trước khi chấp nhận một hàm/mô-đun mới, hãy hỏi:

1. **Tên** có diễn tả công việc có ý nghĩa, ở cùng mức trừu tượng với nơi gọi không?
2. **Đầu vào** có chứa mọi phụ thuộc cần thiết, hay còn dữ liệu ẩn?
3. **Đầu ra** có dễ hiểu, phân biệt kết quả hợp lệ với lỗi không?
4. **Tác dụng phụ** có được nêu rõ và hợp lý với tên thao tác?
5. Có thể **thay cách làm** bên trong mà phần lớn người gọi không phải sửa?
6. Có thể **kiểm thử** bằng dữ liệu nhỏ, kể cả ca biên và ca lỗi?
7. Các tiền điều kiện, hậu điều kiện và bất biến có thể được diễn đạt không?
8. Có thông tin về **chi phí, độ tươi, giao dịch và tài nguyên** mà người gọi cần biết không?
9. Ranh giới ấy có làm hệ thống **ít phụ thuộc hơn**, hay chỉ thêm nhiều lớp chuyển tiếp?

Không phải mọi câu hỏi cần một trang tài liệu riêng. Với hàm rất nhỏ và cục bộ, tên cùng chữ ký có thể đã đủ; với một **public API**, thao tác thanh toán hoặc hàm xử lý dữ liệu nhạy cảm, những cam kết phải rõ hơn nhiều.

## 18. Bài tập thực hành, tự kiểm tra và tổng kết

### Bài 1 — Viết hợp đồng trước khi viết code

**Đề:** Thiết kế hàm `clamp(value, lower, upper)` trả về `value` nếu nó nằm trong khoảng \([lower,upper]\), trả `lower` khi nhỏ hơn lower, và `upper` khi lớn hơn upper.

**Yêu cầu:** nêu tiền điều kiện, hậu điều kiện và ba trường hợp biên.

**Gợi ý đáp án:** xét ba đối số số nguyên, yêu cầu `lower <= upper`. Hậu điều kiện là:

\[
\texttt{lower}\le\texttt{result}\le\texttt{upper}
\]

và \(\texttt{result}\) bằng giá trị gần \(\texttt{value}\) nhất trong khoảng theo quy tắc kẹp. Một hiện thực:

~~~python
def clamp(value: int, lower: int, upper: int) -> int:
    if lower > upper:
        raise ValueError("lower phải <= upper")
    return min(max(value, lower), upper)


assert clamp(5, 0, 10) == 5
assert clamp(-2, 0, 10) == 0
assert clamp(12, 0, 10) == 10
assert clamp(5, 5, 5) == 5
~~~

Nếu muốn hàm chặn mọi đối số sai kiểu ở runtime, cần thêm validation tương ứng; type hints không đủ.

### Bài 2 — Tách code lặp lại thành một thao tác có tên

**Đề:** Hai nơi trong chương trình đều đếm số phần tử lớn hơn một ngưỡng. Một nơi dùng vòng `for`, nơi khác dùng `while`. Hãy thiết kế một hàm dùng chung.

**Gợi ý:**

~~~python
def count_greater_than(values: list[int], threshold: int) -> int:
    return sum(1 for value in values if value > threshold)


assert count_greater_than([2, 5, 1, 9], 4) == 2
assert count_greater_than([], 4) == 0
~~~

Hợp đồng: chỉ đếm số phần tử **lớn hơn nghiêm ngặt** ngưỡng, không sửa danh sách. Nếu bài toán đổi điều kiện thành `>=`, đó là thay đổi ngữ nghĩa cần cập nhật tài liệu và kiểm thử, không chỉ thay triển khai.

### Bài 3 — Nhận diện tác dụng phụ

**Đề:** Hai hàm sau có cùng hành vi quan sát không?

~~~python
def sort_in_place(values: list[int]) -> None:
    values.sort()


def sorted_result(values: list[int]) -> list[int]:
    return sorted(values)
~~~

**Đáp án:** không. Hàm thứ nhất **sửa chính danh sách người gọi truyền vào**, hàm thứ hai **trả danh sách mới**. Kể cả khi hai danh sách cuối có cùng thứ tự giá trị, **hợp đồng về tác dụng phụ và kết quả trả về** khác nhau.

### Bài 4 — Chỉ ra phụ thuộc ẩn

**Đề:** Hàm `is_past_due_hidden(due_date)` đọc `date.today()`. Vì sao kết quả có thể khó kiểm thử? Hãy thiết kế lại.

**Gợi ý:** phụ thuộc đồng hồ là dữ liệu thay đổi theo thời gian và chưa được biểu diễn ở tham số. Dùng `is_past_due(due_date, today)` để test bằng một ngày cố định; phần điều phối bên ngoài lấy `date.today()` khi chạy thật. Đây là cách tách **quy tắc nghiệp vụ** khỏi **nguồn dữ liệu môi trường**.

### Bài 5 — Phân biệt không tìm thấy và lỗi

**Đề:** API `lookup_user(user_id)` đôi khi trả `None` vì ID không có trong DB, đôi khi vì kết nối DB thất bại. Thiết kế này có vấn đề gì?

**Gợi ý:** người gọi không thể phân biệt **không tồn tại** với **không thể xác minh**. Nên trả `None` chỉ khi truy vấn thành công và không thấy, còn lỗi hạ tầng có thể được biểu diễn bằng ngoại lệ/kiểu kết quả riêng. Trong hệ thống phân quyền hoặc thanh toán, nhầm hai trạng thái có thể tạo hành vi sai.

### Bài 6 — Lỗi đối số mặc định mutable

**Đề:** Vì sao `bad_collect(1)` rồi `bad_collect(2)` có thể khiến cả hai biến kết quả trỏ tới cùng danh sách `[1,2]`?

**Đáp án:** danh sách dùng làm default được tạo **một lần lúc định nghĩa hàm**, không tạo lại mỗi lần gọi. Khi muốn một danh sách mới, dùng `None` làm giá trị mặc định và tạo `[]` trong thân khi đối số không được cung cấp.

### Bài 7 — Xây bất biến cho một giao diện có trạng thái

**Đề:** Với lớp `Stock` ở mục 7, hãy phát biểu bất biến và chứng minh `add` cùng `take` duy trì nó trong **mô hình đơn luồng**.

**Gợi ý:** \(quantity\in\mathbb Z\) và \(quantity\ge0\). Constructor từ chối giá trị âm; `add` chỉ cộng số không âm; `take` chỉ trừ số không âm nếu đủ hàng, còn không trả `False` và giữ trạng thái. **Điều chưa được chứng minh** là tính nguyên tử khi nhiều luồng/tiến trình chạy đồng thời; cần cơ chế đồng bộ/giao dịch riêng.

### Bài 8 — Thay đổi nào là refactor, thay đổi nào phá hợp đồng?

**Đề:** Một hàm lọc trả danh sách mới các phần tử hợp lệ theo **thứ tự xuất hiện ban đầu**. Xét bốn thay đổi:

1. Dùng list comprehension thay cho vòng lặp.
2. Đảo ngược thứ tự kết quả.
3. Đổi thành generator, chỉ tính khi duyệt.
4. Dùng một thuật toán khác vẫn trả cùng danh sách và lỗi trên miền đầu vào.

**Gợi ý:** (1) và (4) thường là **thay đổi triển khai** khi mọi cam kết khác giữ nguyên. (2) làm hỏng cam kết thứ tự. (3) đổi kiểu trả về, thời điểm tính toán và có thể đổi thời điểm ném lỗi; không coi là refactor hoàn toàn trong suốt nếu người gọi đang dựa vào list.

### Bài 9 — Thiết kế ranh giới mô-đun

**Đề:** Một chương trình xử lý dữ liệu khách hàng có các bước đọc CSV, chuẩn hóa số điện thoại, nhóm theo tỉnh, tính số lượng và xuất JSON. Hãy đề xuất các hàm và nơi đặt I/O.

**Gợi ý:** có thể dùng `load_rows(path)`, `normalize_phone(text)`, `group_by_province(rows)`, `count_groups(groups)`, `render_json(summary)`. Phần xử lý file và xuất dữ liệu nên nằm ở lớp điều phối; các hàm chuẩn hóa/tổng hợp có thể kiểm thử bằng dữ liệu bộ nhớ. Hợp đồng phải nêu **quy tắc chuẩn hóa**, giá trị thiếu và cách xử lý bản ghi lỗi, không chỉ phân chia tên hàm.

### Bài 10 — Test một phần mềm phụ thuộc cơ sở dữ liệu

**Đề:** `count_positive_from(fetch)` trả số phần tử dương từ dữ liệu được fetch. Hãy viết hai loại test.

**Gợi ý:**

- **Unit test:** truyền `lambda: [-2,0,5]`, kỳ vọng 1, không cần DB thật.
- **Integration test:** chạy adapter đọc dữ liệu từ DB thử nghiệm trong điều kiện quyền truy cập, schema và transaction đã được thiết lập; kiểm tra chính sách không có dữ liệu và lỗi kết nối.

Test với lambda **không chứng minh** SQL thật hay cấu hình DB đã đúng. Integration test cũng không tự chứng minh mọi dữ liệu có thể xuất hiện.

### Bài 11 — Tìm bug do đổi ranh giới dữ liệu

**Đề:** Một API báo cáo trả `Summary(ok, error)`. Bản mới đổi sang `dict` vì “dễ serialize JSON”. Có chắc mọi người gọi tiếp tục hoạt động không?

**Đáp án:** không. Code gọi có thể dùng `summary.ok`, kiểu annotation hoặc so sánh kiểu `Summary`. Đổi sang `dict` là thay đổi **cấu trúc đầu ra công khai**. Có thể giữ kiểu `Summary` ở tầng nghiệp vụ rồi chuyển sang JSON/dict ở **ranh giới HTTP**, hoặc công bố một API mới với lộ trình tương thích.

### Bài 12 — Phân tích chi phí sau một lời gọi ngắn

**Đề:** `def get_all_users(): return database.query("SELECT ...")` có một dòng. Nó có chắc là \(O(1)\) và dùng \(O(1)\) RAM?

**Đáp án:** không. Chi phí phụ thuộc câu truy vấn, số bản ghi, chỉ mục, giao thức truyền, cách driver đọc kết quả và có tạo danh sách toàn bộ trong RAM hay không. Hàm một dòng chỉ là **giao diện gọi**, không phải cận tính toán. Người gọi cần biết những **giới hạn tài nguyên và lỗi quan trọng** ngay cả khi không biết câu SQL.

### 18.1. Tự đánh giá nhanh

**1. Điểm khác biệt giữa abstraction và implementation?**  
Abstraction phát biểu **thao tác có ý nghĩa và hợp đồng của nó**; implementation là **những bước cụ thể thực hiện thao tác**.

**2. Che giấu chi tiết có phải ngăn người khác xem source code?**  
Không. Đó là cách **giảm phụ thuộc vào nội bộ**, không phải cơ chế bảo vệ bí mật hay quyền truy cập.

**3. Một chữ ký hàm có đủ để chứng minh đúng không?**  
Không. Cần quy định ngữ nghĩa, tiền điều kiện, hậu điều kiện, lỗi và tác dụng phụ; cần lập luận hoặc kiểm thử phù hợp để xác minh.

**4. Hàm thuần có lợi gì?**  
Kết quả chỉ phụ thuộc đầu vào và không có side effect, nên dễ suy luận cục bộ, kiểm thử, tái sử dụng và ghi nhớ kết quả khi điều kiện phù hợp.

**5. Vì sao đổi cách làm bên trong vẫn có thể làm hỏng API?**  
Nếu đổi kết quả, kiểu, thứ tự, lỗi, side effect, độ tươi hoặc giới hạn quan trọng, người gọi có thể quan sát khác biệt và phá giả định của họ.

**6. Vì sao function boundary không tạo transaction?**  
Vì nhiều thao tác bên trong vẫn có thể bị xen kẽ hoặc lỗi; phải có cơ chế giao dịch và đồng bộ đúng ở hạ tầng.

**7. Khi nào nên truyền dependency vào hàm?**  
Khi phụ thuộc như đồng hồ, file hoặc DB cần được làm rõ, thay thế trong test hoặc cấu hình theo môi trường, mà không gây phức tạp không cần thiết.

**8. Một hàm không sửa biến toàn cục có chắc thuần không?**  
Chưa chắc: nó có thể đọc thời gian, sinh random, sửa đối tượng được truyền vào hoặc thực hiện I/O.

### 18.2. Checklist thiết kế một hàm

Trước khi xem một hàm là giao diện ổn định, hãy trả lời:

1. **Hàm làm gì?** Tên có truyền tải một hành động hoặc phép tính rõ nghĩa?
2. **Ai gọi?** Những điều gì người gọi được phép giả định?
3. **Đầu vào hợp lệ?** Miền giá trị, đơn vị, trường hợp rỗng, kiểu và giới hạn?
4. **Đầu ra?** Giá trị, loại kết quả, thứ tự, làm tròn, trạng thái không có kết quả?
5. **Lỗi?** Khi vi phạm tiền điều kiện hoặc hạ tầng thất bại thì sao?
6. **Tác dụng phụ?** Có sửa dữ liệu, ghi DB, gửi mạng, đọc đồng hồ hoặc trạng thái ẩn?
7. **Bất biến?** Những điều nào phải được giữ qua các thao tác?
8. **Chi phí?** Thời gian, RAM, số truy vấn hoặc deadline có quan trọng đối với người gọi?
9. **Khả năng thay thế?** Có thể đổi thuật toán hoặc storage mà phần lớn nơi gọi không cần sửa?
10. **Bằng chứng đúng?** Có test biên, test lỗi, kiểm thử tích hợp và lập luận thích hợp?

### 18.3. Kết luận

**Trừu tượng hóa bằng hàm** là cách chuyển một chuỗi bước xử lý thành **một thao tác được đặt tên, có đầu vào, đầu ra và hợp đồng rõ ràng**. Người gọi được phép quan tâm “hàm hứa làm gì” mà không cần phụ thuộc vào vòng lặp, biến tạm, cách lưu dữ liệu hoặc tối ưu bên trong. **Che giấu chi tiết xử lý** có giá trị vì nó giới hạn những giả định mà các phần chương trình tạo ra về nhau, từ đó giảm chi phí sửa đổi và tăng khả năng kiểm thử.

Một hàm tốt không chỉ ngắn, và một mô-đun tốt không chỉ chứa nhiều hàm. Chất lượng nằm ở **ranh giới trách nhiệm**, **các tiền điều kiện và hậu điều kiện có thể hiểu/kiểm tra**, **việc kiểm soát trạng thái và tác dụng phụ**, cùng **sự phân biệt rõ giữa hợp đồng công khai và chi tiết có thể thay đổi**. Những lỗi, giới hạn tài nguyên, quy tắc về tính đúng và quyền truy cập ảnh hưởng người gọi **không được che giấu** chỉ để giao diện trông đơn giản.

Tư duy này kết nối **hàm và mô-đun** với các nền tảng lớn hơn của khoa học máy tính: logic diễn đạt hợp đồng, thuật toán tạo ra kết quả, cấu trúc dữ liệu lưu trạng thái, phân tích chi phí đánh giá khả năng sử dụng, và kỹ nghệ hệ thống bảo đảm các lời gọi làm việc an toàn với **hệ điều hành, mạng và cơ sở dữ liệu**. Khi thiết kế đúng ranh giới, ta có thể **thay đổi cách thực hiện** mà vẫn giữ lời hứa dành cho người sử dụng chương trình.
