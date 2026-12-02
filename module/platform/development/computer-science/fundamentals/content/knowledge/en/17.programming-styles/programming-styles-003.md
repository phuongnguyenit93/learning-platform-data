# Lập trình hướng đối tượng: đối tượng, trách nhiệm và sự cộng tác

Trong một hệ thống bán hàng, yêu cầu “khách đặt một đơn hàng” không chỉ là việc gọi một hàm. Chương trình phải ghi nhận sản phẩm, kiểm tra số lượng, tính tổng tiền, xác nhận còn hàng, lưu đơn và phản hồi cho người dùng. Ta có thể đặt tất cả vào một hàm rất dài; nhưng khi quy tắc giao hàng, ưu đãi và phương thức thanh toán thay đổi, hàm ấy thường trở nên khó hiểu và khó kiểm thử. **Lập trình hướng đối tượng** (*object-oriented programming*, OOP) đề xuất một cách tổ chức: xác định những đối tượng có ý nghĩa, trao cho mỗi đối tượng **trách nhiệm rõ ràng**, rồi để chúng **cộng tác qua giao diện/hành vi** nhằm thực hiện một yêu cầu.

OOP không đơn thuần là “viết nhiều `class`”, càng không phải quy tắc “mọi dữ liệu đều phải nằm trong đối tượng”. Một thiết kế hữu ích cần trả lời: Đối tượng nào biết thông tin gì? Ai được phép thay đổi trạng thái? Ai ra quyết định nghiệp vụ? Những thành phần nào cần biết nhau, và biết đến mức nào? Một đối tượng có bảo vệ bất biến của chính nó không? Sự phối hợp giữa nhiều đối tượng có vô tình tạo phụ thuộc vòng, rò rỉ trạng thái hoặc giao dịch không nhất quán không?

Bài học **“Lập trình hướng đối tượng: đối tượng, trách nhiệm và sự cộng tác”** nằm trong chương **Phong cách lập trình** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung kết nối tư duy tính toán, biểu diễn dữ liệu, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp với cách chương trình vận hành trên bộ nhớ, hệ điều hành, mạng và cơ sở dữ liệu. Các ví dụ chính dùng Python để người học có thể thực hành; khi cần, bài chỉ ra những kết luận phụ thuộc vào ngôn ngữ, thư viện và môi trường.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **đối tượng, lớp, danh tính, trạng thái, hành vi, thuộc tính và phương thức**, phân biệt lớp với đối tượng cụ thể.
2. Phân biệt **thực thể có danh tính** (*entity*), **đối tượng giá trị** (*value object*) và đối tượng điều phối hay dịch vụ theo trách nhiệm.
3. Diễn đạt quy tắc “**đối tượng nào chịu trách nhiệm việc gì?**”, tránh đối tượng làm quá nhiều việc hoặc chỉ chứa dữ liệu cho nơi khác thao tác tùy ý.
4. Dùng **đóng gói** (*encapsulation*) và các phương thức có hợp đồng để bảo vệ bất biến trạng thái.
5. Giải thích **cộng tác qua thông điệp/phương thức**, vẽ luồng xử lý một yêu cầu từ điểm vào tới các đối tượng chuyên trách.
6. Phân biệt **hợp thành/kết hợp** (*composition/association*) với **kế thừa** (*inheritance*); chọn kế thừa khi có quan hệ thay thế được theo hợp đồng.
7. Dùng **đa hình** (*polymorphism*) và giao diện trừu tượng để giảm phụ thuộc vào một triển khai cụ thể.
8. Nhận diện mức **gắn kết nội bộ** (*cohesion*), **phụ thuộc giữa thành phần** (*coupling*) và các dấu hiệu thiết kế không lành mạnh.
9. Thiết kế một mô hình đơn hàng nhỏ, có kiểm tra đầu vào, trạng thái hợp lệ, điều phối kho hàng và điểm lưu trữ.
10. Kiểm thử riêng hành vi đối tượng và kiểm thử sự cộng tác; hiểu giới hạn của unit test với DB, mạng và tính đồng thời.
11. Phân tích ảnh hưởng của cách chia đối tượng tới **độ phức tạp, bộ nhớ, I/O, số lượt gọi mạng** và khả năng thay đổi.
12. So sánh OOP với phong cách thủ tục, hàm và hướng dữ liệu để lựa chọn dựa trên vấn đề chứ không dựa vào khẩu hiệu.

## 2. Mô hình tư duy: đối tượng có danh tính, trạng thái và hành vi

Một **đối tượng** trong OOP thường được hiểu là một đơn vị có:

- **Danh tính (*identity*)**: cách phân biệt một đối tượng cụ thể với các đối tượng khác, tùy ngôn ngữ và mô hình.
- **Trạng thái (*state*)**: những giá trị mà đối tượng lưu hoặc tham chiếu tại một thời điểm.
- **Hành vi (*behavior*)**: các thao tác mà đối tượng cung cấp; có thể đọc hoặc chuyển trạng thái theo quy tắc.
- **Giao diện (*interface*)**: các cách hợp lệ mà bên ngoài có thể tương tác với đối tượng.
- **Bất biến (*invariants*)**: điều kiện phải được giữ trong các trạng thái mà giao diện cam kết.

Ví dụ một giỏ hàng:

~~~text
┌─────────────────────────┐
│ Cart                    │
├─────────────────────────┤
│ owner_id = "C05"        │  ← trạng thái
│ items = [...]           │
├─────────────────────────┤
│ add(product, quantity)  │  ← hành vi
│ remove(product)         │
│ total_vnd()             │
│ snapshot_items()        │
└─────────────────────────┘
~~~

Nếu giỏ hàng quy định số lượng từng dòng phải là số nguyên dương thì `add` không nên chấp nhận số lượng âm. Nếu danh sách hàng là dữ liệu nội bộ, bên ngoài không nên được tự do sửa nó theo một đường khác làm mất bất biến.

### 2.1. Lớp khác đối tượng

**Lớp (*class*)** là cách mô tả cấu trúc và hành vi dùng để tạo các instance; **đối tượng (*object/instance*)** là thực thể cụ thể được tạo trong lúc chạy.

~~~python
class Counter:
    def __init__(self, start: int = 0) -> None:
        self._value = start

    def increment(self) -> None:
        self._value += 1

    def value(self) -> int:
        return self._value


a = Counter(2)
b = Counter(2)

a.increment()
print(a.value())  # 3
print(b.value())  # 2
print(a is b)     # False
~~~

`a` và `b` là hai instance khác nhau, dù ban đầu cùng giá trị. Chúng có trạng thái riêng, trừ khi ta cố ý cho cả hai tham chiếu tới một tài nguyên chung. Class mô tả cách tạo và thao tác; không có nghĩa mọi instance chia sẻ cùng một biến `_value`.

### 2.2. Danh tính và bằng nhau về giá trị

Trong Python:

~~~python
a = {"code": "P01"}
b = {"code": "P01"}
alias = a

print(a == b)      # True: nội dung bằng nhau
print(a is b)      # False: hai dictionary khác nhau
print(alias is a)  # True: alias cùng đối tượng
~~~

Hai đối tượng có thể có nội dung bằng nhau nhưng không phải cùng một đối tượng trong bộ nhớ. Đồng thời, **danh tính nghiệp vụ** như `order_id="O10"` khác với `is` của Python: hai bản ghi được tải từ DB vào hai object riêng vẫn có thể cùng biểu diễn **một đơn hàng logic**.

**Không đồng nhất** danh tính bộ nhớ, khóa định danh nghiệp vụ và phép so sánh bằng nhau. Mỗi khái niệm có phạm vi và quy tắc riêng.

### 2.3. Trạng thái nội bộ có thể thay đổi theo thời gian

Nếu một đơn hàng đi qua các trạng thái:

~~~text
DRAFT ──submit()──> SUBMITTED ──confirm()──> CONFIRMED
   │                     │
   └────cancel()─────────┘
                         └──cancel()──> CANCELLED
~~~

thì đối tượng không chỉ giữ chuỗi trạng thái; nó cần quyết định **chuyển trạng thái nào hợp lệ**. Ví dụ không thể tùy tiện `confirm()` một đơn đã bị hủy nếu nghiệp vụ cấm. Hành vi giúp đóng gói quy tắc này thay vì để mọi module tự gán `order.status="CONFIRMED"`.

## 3. Từ bài toán tới đối tượng: đừng biến mọi danh từ thành một lớp

Khi đọc yêu cầu, việc đánh dấu các danh từ như “khách hàng”, “đơn hàng”, “sản phẩm” là **gợi ý khám phá mô hình**, không phải thuật toán tự động tạo class. Có những danh từ là giá trị đơn giản, những danh từ là thực thể có vòng đời, và những khái niệm cần được thể hiện bằng hành vi hoặc ràng buộc thay vì lớp.

### 3.1. Tình huống: đặt hàng

Đặc tả nhỏ:

> Khách hàng tạo đơn gồm một hoặc nhiều dòng hàng. Mỗi dòng ghi mã sản phẩm, số lượng nguyên dương và đơn giá VND không âm. Trước khi xác nhận, hệ thống phải kiểm tra tồn kho đủ. Sau khi xác nhận thành công, đơn không được sửa danh sách hàng trong ví dụ này.

Các khái niệm có thể chọn:

| Khái niệm | Vai trò | Quyết định thiết kế |
|---|---|---|
| `Order` | Thực thể nghiệp vụ có `order_id` và trạng thái | Giữ dòng hàng, quy tắc chuyển trạng thái |
| `OrderLine` | Giá trị gồm mã, số lượng, đơn giá | Kiểm tra tính hợp lệ, tính thành tiền |
| `Inventory` hoặc `InventoryPort` | Dịch vụ/đối tượng quản lý khả năng cấp hàng | Cung cấp thao tác giữ/trừ tồn kho |
| `OrderRepository` | Điểm lưu/tải đơn hàng | Ẩn chi tiết DB hoặc bộ nhớ |
| `CheckoutService` | Điều phối quy trình dùng nhiều thành phần | Không tự làm tất cả phép tính của dòng hàng |
| `CustomerId` | Giá trị định danh hoặc chuỗi có ràng buộc | Không bắt buộc cần một object riêng ngay từ đầu |

Bảng chỉ là **một phương án**. Nếu ứng dụng rất nhỏ, dùng vài cấu trúc dữ liệu và hàm thuần có thể rõ hơn. Nếu hệ thống có hủy đơn, hoàn tiền, hàng tồn nhiều kho hoặc phân quyền phức tạp, cần phát triển mô hình khác. Chọn đối tượng dựa trên **trách nhiệm, vòng đời và các thay đổi dự kiến**, không dựa vào số lượng danh từ.

### 3.2. Thực thể (*entity*) và đối tượng giá trị (*value object*)

**Thực thể** thường được nhận diện qua một ID ổn định ngay cả khi các thuộc tính khác thay đổi. Hai đơn hàng có tổng tiền bằng nhau không phải cùng đơn.

**Đối tượng giá trị** được mô tả chủ yếu bằng nội dung; hai giá trị `Money(100_000, "VND")` có thể coi là bằng nhau nếu cùng số tiền và đơn vị. Các đối tượng giá trị thường được thiết kế **bất biến** để dễ chia sẻ và so sánh.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Money:
    amount: int
    currency: str

    def __post_init__(self) -> None:
        if type(self.amount) is not int or self.amount < 0:
            raise ValueError("amount phải là số nguyên không âm")
        if self.currency != "VND":
            raise ValueError("Ví dụ này chỉ hỗ trợ VND")


a = Money(100_000, "VND")
b = Money(100_000, "VND")
print(a == b)  # True
~~~

`frozen=True` của Python ngăn gán lại các trường theo cơ chế dataclass, nhưng không tạo bất biến sâu nếu trường chứa container mutable. Ví dụ dùng hai trường `int` và `str` bất biến nên phù hợp với ý đồ. Trong hệ thống tiền tệ thực, cần đặc tả riêng về tiền âm, hoàn tiền, phân số đơn vị, tỷ giá, cách làm tròn và nghiệp vụ kế toán.

### 3.3. Phân biệt đối tượng dữ liệu với đối tượng hành vi

Một record bất biến chỉ chứa thông tin vẫn có thể là một mô hình hữu ích. Không bắt buộc `Money` hay `OrderLine` phải có nhiều phương thức mới được xem là OOP.

Ngược lại, một class chỉ gói dictionary rồi cung cấp toàn bộ setter/getter mà không giữ ràng buộc hay hành vi có thể **không cải thiện mô hình** so với dùng record. Thước đo là **những quyết định nghiệp vụ có được đặt đúng nơi và được bảo vệ không**, chứ không phải số phương thức.

## 4. Trách nhiệm: ai biết, ai làm, ai quyết định?

**Trách nhiệm** là điều một đối tượng cam kết biết hoặc làm. Có thể chia:

- **Trách nhiệm biết (*knowing*)**: biết giá trị, quan hệ, quy tắc liên quan trực tiếp.
- **Trách nhiệm làm (*doing*)**: thực hiện phép tính, thay đổi trạng thái hợp lệ, nhờ đối tượng khác thực hiện công việc.
- **Trách nhiệm điều phối (*coordinating*)**: tổ chức một quy trình cần nhiều đối tượng khác nhau.

### 4.1. Giao trách nhiệm cho nơi có thông tin cần thiết

Một dòng hàng biết `quantity` và `unit_price`, nên có thể tự tính thành tiền:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class OrderLine:
    product_id: str
    quantity: int
    unit_price_vnd: int

    def __post_init__(self) -> None:
        if type(self.product_id) is not str or not self.product_id.strip():
            raise ValueError("product_id không hợp lệ")
        if type(self.quantity) is not int or self.quantity <= 0:
            raise ValueError("quantity phải nguyên dương")
        if type(self.unit_price_vnd) is not int or self.unit_price_vnd < 0:
            raise ValueError("unit_price_vnd phải nguyên không âm")

    def subtotal_vnd(self) -> int:
        return self.quantity * self.unit_price_vnd


line = OrderLine("P01", 3, 50_000)
assert line.subtotal_vnd() == 150_000
~~~

Thiết kế này bám vào nguyên tắc **Information Expert**: đặt trách nhiệm ở đối tượng có dữ liệu cần cho nó khi điều đó cải thiện gắn kết và tính đúng. Không cần một “GlobalCalculator” phải biết cấu trúc nội bộ của tất cả dòng hàng chỉ để nhân hai giá trị.

### 4.2. Một đối tượng không nên biết mọi thứ

Nếu `OrderLine` tự đọc database, tự tạo thanh toán và tự gửi email thì nó bị kéo ra khỏi trách nhiệm dòng hàng. Những thay đổi ở network, DB hoặc định dạng email sẽ buộc sửa lớp vốn chỉ cần hiểu sản phẩm, số lượng và đơn giá.

Ngược lại, nếu `Order` chỉ có hàng chục trường public còn mọi quy tắc do một `OrderManager` khổng lồ thực hiện, thiết kế có thể rơi vào kiểu **anemic domain model**: đối tượng dữ liệu mất trách nhiệm giữ bất biến; nơi khác liên tục chọc vào trạng thái. Tuy nhiên mô hình dữ liệu thuần vẫn hợp lý trong các ứng dụng CRUD đơn giản, luồng dữ liệu hoặc hệ thống ưu tiên phong cách hàm. Điều cần đánh giá là **vị trí hợp lý của quy tắc**, không phải cấm dữ liệu thuần.

### 4.3. Gắn kết cao (*high cohesion*)

Một đối tượng có gắn kết tốt khi các trách nhiệm của nó phục vụ **một mục đích rõ ràng** và thay đổi vì các nguyên nhân liên quan.

Ví dụ:

- `OrderLine`: kiểm tra dòng hàng, tính thành tiền.
- `Order`: giữ danh sách dòng, tính tổng, quản lý trạng thái đơn.
- `InventoryPort`: cung cấp thao tác kiểm tra/đặt giữ hàng theo hợp đồng.
- `OrderRepository`: lưu và tải đơn hàng.
- `CheckoutService`: điều phối các bước của một use case.

Không có ngưỡng số phương thức hay số dòng mã nào tự động xác định “gắn kết cao”. Một class dài vẫn có thể hợp lý nếu toàn bộ hành vi cùng phục vụ một bất biến; một class nhỏ vẫn có thể sai nếu pha trộn hai trách nhiệm không liên quan.

### 4.4. Trách nhiệm và khả năng thay đổi

Hãy hỏi: “Nếu quy tắc giảm giá thay đổi, phần nào phải sửa? Nếu DB đổi công nghệ, phần nào phải sửa? Nếu giao diện chuyển từ CLI sang HTTP, phần nào phải sửa?”

Mục tiêu là tránh để một thay đổi cục bộ lan qua hàng chục class. Ví dụ đổi DB không nên buộc viết lại phép nhân số lượng × đơn giá. Tách trách nhiệm **không bảo đảm mọi thay đổi chỉ chạm một file**; nó làm quan hệ thay đổi có chủ đích và dễ dự đoán hơn.

## 5. Đóng gói: bảo vệ bất biến thay vì công khai mọi trường

**Đóng gói (*encapsulation*)** là tổ chức dữ liệu và thao tác theo một ranh giới, cung cấp những cách tương tác được phép và hạn chế bên ngoài phá vỡ quy tắc bên trong.

### 5.1. Vấn đề với trạng thái public dễ sửa

~~~python
class UnsafeOrder:
    def __init__(self) -> None:
        self.status = "DRAFT"
        self.items = []

order = UnsafeOrder()
order.status = "CONFIRMED"
order.items.append({"quantity": -3})
~~~

Không có gì ngăn một đơn vừa tạo đi thẳng tới trạng thái confirmed hoặc chứa dòng số lượng âm. Class tồn tại nhưng **bất biến không được bảo vệ**.

### 5.2. Cung cấp hành vi có ý nghĩa

~~~python
from enum import Enum

class OrderStatus(str, Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


class Order:
    def __init__(self, order_id: str):
        if type(order_id) is not str or not order_id.strip():
            raise ValueError("order_id không hợp lệ")
        self._order_id = order_id
        self._status = OrderStatus.DRAFT
        self._lines: list[OrderLine] = []

    @property
    def order_id(self) -> str:
        return self._order_id

    @property
    def status(self) -> OrderStatus:
        return self._status

    def add_line(self, line: OrderLine) -> None:
        if self._status is not OrderStatus.DRAFT:
            raise ValueError("Chỉ sửa dòng hàng ở trạng thái DRAFT")
        if not isinstance(line, OrderLine):
            raise TypeError("line phải là OrderLine")
        self._lines.append(line)

    def lines(self) -> tuple[OrderLine, ...]:
        return tuple(self._lines)

    def total_vnd(self) -> int:
        return sum(line.subtotal_vnd() for line in self._lines)

    def submit(self) -> None:
        if self._status is not OrderStatus.DRAFT:
            raise ValueError("Chỉ submit đơn DRAFT")
        if not self._lines:
            raise ValueError("Không thể submit đơn trống")
        self._status = OrderStatus.SUBMITTED

    def confirm(self) -> None:
        if self._status is not OrderStatus.SUBMITTED:
            raise ValueError("Chỉ confirm đơn SUBMITTED")
        self._status = OrderStatus.CONFIRMED

    def cancel(self) -> None:
        if self._status not in (OrderStatus.DRAFT, OrderStatus.SUBMITTED):
            raise ValueError("Không thể hủy đơn ở trạng thái hiện tại")
        self._status = OrderStatus.CANCELLED


order = Order("O10")
order.add_line(OrderLine("P01", 2, 70_000))
order.submit()
order.confirm()

assert order.status is OrderStatus.CONFIRMED
assert order.total_vnd() == 140_000
~~~

Ở thiết kế này, người dùng **yêu cầu đối tượng làm việc** bằng `submit()` hay `confirm()`, thay vì trực tiếp gán một chuỗi trạng thái không kiểm tra. Mỗi phương thức chịu trách nhiệm kiểm tra điều kiện chuyển trạng thái.

### 5.3. Ranh giới của cách đóng gói trong Python

Tên có dấu gạch dưới như `_lines` là **quy ước nội bộ**, không phải rào chắn bảo mật tuyệt đối. Người dùng Python vẫn có thể truy cập `order._lines` nếu cố tình làm vậy. Đóng gói ở đây là **hợp đồng thiết kế và API được tuân thủ**, không phải tính năng bảo mật chống mã độc cùng tiến trình.

Phương thức `lines()` trả **tuple mới** chứa các `OrderLine` được khai báo frozen với các trường immutable ở ví dụ này. Do đó người gọi không thể trực tiếp `append` vào danh sách nội bộ hoặc thay một dòng hàng qua phương thức trả về. Nếu dòng hàng chứa list/dict mutable, tuple bên ngoài **không đủ** để bảo vệ bất biến sâu.

### 5.4. Luật bất biến có hai tầng

- **Bất biến cục bộ của `OrderLine`**: số lượng nguyên dương, giá không âm, mã không rỗng.
- **Bất biến của `Order`**: trạng thái thuộc tập cho phép; không submit khi rỗng; không thêm dòng sau khi submit; chỉ chuyển trạng thái đúng quy tắc.

Trong thực tế còn có **bất biến liên đối tượng**: không xác nhận đơn nếu kho không giữ được hàng; không xác nhận thanh toán nếu tiền thực nhận không đúng; không bán vượt tồn kho giữa nhiều người mua. Những bất biến ấy thường vượt qua phạm vi một object Python, cần phối hợp ở tầng điều phối, lưu trữ hoặc transaction.

### 5.5. Không phải mọi trường đều cần getter/setter

Một loạt phương thức `get_status()` và `set_status(any_value)` chỉ che giấu cú pháp thuộc tính, **chưa bảo vệ bất biến**. Hành vi `submit()`, `confirm()`, `cancel()` thể hiện ý nghĩa hơn vì hạn chế các chuyển trạng thái không hợp lệ.

Khi trạng thái được chủ động thiết kế là record công khai hay DTO, getter/setter có thể không cần thiết. Hãy phân biệt **đối tượng miền có hành vi** với **dữ liệu truyền qua ranh giới**: lựa chọn phụ thuộc mục tiêu của lớp.

## 6. Sự cộng tác: đối tượng trao yêu cầu, không phơi toàn bộ nội bộ

Một chương trình có nhiều đối tượng đạt mục tiêu bằng cách **gọi hành vi của nhau qua giao diện được công bố**. Trong OOP, việc gọi phương thức thường được mô tả là “gửi thông điệp” (*message passing*), nhưng trong Python hoặc Java thông thường đó là một lời gọi phương thức trong tiến trình, **không đồng nghĩa gửi thông điệp qua mạng**.

### 6.1. Một tác vụ được chia cho những đối tượng nào?

Tác vụ: “xác nhận đơn hàng nếu tất cả các dòng hàng đủ tồn kho”.

~~~text
Khách hàng / Controller
           |
           | checkout(order_id)
           v
    CheckoutService
      |       |       |
      |       |       +------> OrderRepository
      |       |                lưu trạng thái đơn
      |       |
      |       +--------------> Inventory
      |                        giữ/trừ hàng theo quy tắc
      |
      +----------------------> Order
                               submit()/confirm()
                               total_vnd()
                                  |
                                  v
                                OrderLine
                                  subtotal_vnd()
~~~

Trong thiết kế hợp lý, `CheckoutService` không cần biết một dòng hàng **tính tích như thế nào**: nó có thể yêu cầu `order.total_vnd()`, còn `Order` hỏi `OrderLine.subtotal_vnd()`. Tương tự, nó không cần biết kho lưu trong dictionary hay DB; nó chỉ cần giao diện giữ hàng phù hợp.

### 6.2. Biểu đồ trình tự một lời gọi

Sơ đồ sau mô tả ý tưởng một use case; **không** tự chứng minh tính nguyên tử khi lưu DB và giữ tồn kho:

~~~mermaid
sequenceDiagram
    actor Customer
    participant API
    participant Checkout as CheckoutService
    participant Order
    participant Inventory
    participant Repo as OrderRepository
    Customer->>API: xác nhận đơn O10
    API->>Checkout: checkout(O10)
    Checkout->>Repo: get(O10)
    Repo-->>Checkout: order
    Checkout->>Order: lines()
    Order-->>Checkout: các dòng hàng
    Checkout->>Inventory: reserve_all(lines)
    alt Không đủ hàng
        Inventory-->>Checkout: False
        Checkout-->>API: báo thiếu hàng
    else Giữ hàng thành công
        Inventory-->>Checkout: True
        Checkout->>Order: submit()
        Checkout->>Order: confirm()
        Checkout->>Repo: save(order)
        Repo-->>Checkout: đã lưu
        Checkout-->>API: thành công
    end
    API-->>Customer: kết quả
~~~

Khi lưu DB thất bại **sau khi** kho đã giữ hàng, sơ đồ trên cần một chính sách bổ sung: rollback giao dịch chung, hoàn trả reservation có định danh hoặc quy trình bù trừ. Bỏ qua điều đó sẽ tạo ra một hệ thống lỗi nghiệp vụ dù mọi class riêng lẻ có mã hợp lệ. Ta sẽ phân tích ranh giới giao dịch ở phần sau.

### 6.3. Sự cộng tác khác việc chuyển mọi việc sang một “manager”

Nếu `CheckoutService` tự cập nhật `order._status`, tự sửa `inventory._stock`, tự tạo SQL và tự tính mọi dòng hàng, nó **biết quá nhiều chi tiết**. Đối tượng khác lúc ấy chỉ là những container bị thao tác từ bên ngoài.

Một sự phân chia cân đối:

- `OrderLine` quyết định thành tiền của chính dòng đó.
- `Order` bảo đảm quy tắc chuyển trạng thái và tính tổng các dòng.
- `Inventory` sở hữu thao tác giữ hàng và bất biến số lượng còn lại.
- `OrderRepository` xử lý truy xuất/lưu theo hợp đồng.
- `CheckoutService` quyết định **thứ tự hợp tác** để thực hiện use case, xử lý lỗi ngoài đối tượng miền.

Sự hợp tác tốt thường có dạng “**hỏi đối tượng có trách nhiệm thực hiện điều nó biết**” hơn là “lấy mọi thuộc tính của nó rồi tự tính toán ở bên ngoài”.

### 6.4. Đừng hỏi quá sâu chuỗi đối tượng

Ví dụ:

~~~python
# Mùi thiết kế nếu caller phải hiểu nhiều tầng cấu trúc nội bộ:
city = order.customer.profile.address.city
~~~

Bản thân chuỗi truy cập thuộc tính **không luôn sai**: đối với một DTO/read model chỉ đọc, nó có thể rõ ràng. Nhưng nếu code nghiệp vụ ở nhiều nơi liên tục phụ thuộc hình dạng sâu của những đối tượng bên trong, thay đổi cấu trúc `customer.profile.address` có thể gây sửa hàng loạt.

Khi phù hợp, có thể đặt hành vi gần đối tượng biết dữ liệu:

~~~python
# Ý tưởng: Order hoặc ShippingAddress cung cấp một hành vi có ý nghĩa
# nếu bài toán có quy tắc xác định điểm giao hàng.
shipping_destination = order.shipping_destination()
~~~

Đừng tạo hàng trăm phương thức chuyển tiếp vô nghĩa chỉ để không nhìn thấy dấu chấm. **Mức đóng gói thích hợp dựa trên bất biến và những thay đổi dự kiến**, không dựa vào việc đếm dấu chấm.

## 7. Quan hệ giữa các đối tượng: association, composition và ownership

Trong mô hình OOP, các đối tượng có thể **biết nhau**, **chứa hoặc tham chiếu nhau** và **phối hợp vòng đời**. Không phải mọi tham chiếu đều có cùng ngữ nghĩa sở hữu.

### 7.1. Association — quan hệ liên kết

Một `Order` có thể tham chiếu tới `CustomerId`, hoặc một service có thể giữ tham chiếu tới repository.

~~~python
class OrderLookupService:
    def __init__(self, repository):
        self._repository = repository
~~~

Đây là một quan hệ liên kết: service biết nơi tìm đơn qua một giao diện. Không thể từ một thuộc tính Python suy rằng service “sở hữu” toàn bộ vòng đời của repository; repo có thể được nhiều service dùng chung.

### 7.2. Composition — thành phần có ý nghĩa là bộ phận của tổng thể

Một đơn hàng gồm các dòng hàng, và trong mô hình đơn giản, dòng hàng có vòng đời phụ thuộc đơn:

~~~text
Order ("O10")
  ├── OrderLine(P01, 2, 70000)
  └── OrderLine(P21, 1, 40000)
~~~

Theo khái niệm composition trong mô hình miền, các dòng hàng là **thành phần** của đơn. Nhưng Python chỉ lưu tham chiếu trong list; ngôn ngữ không tự cưỡng chế mọi quy tắc ownership nghiệp vụ hoặc “xóa đơn thì giải phóng hết object con” theo quan hệ UML.

Vì vậy, composition có hai lớp ý nghĩa:

1. **Mô hình:** phần–toàn thể, bất biến và vòng đời được định nghĩa.
2. **Cài đặt:** các object/ID/tham chiếu và chính sách sở hữu cụ thể trong ngôn ngữ, bộ nhớ hoặc DB.

### 7.3. Aggregation — tập hợp yếu hơn

Một lớp học có nhiều học viên, nhưng học viên vẫn tồn tại khi lớp học kết thúc. Nếu mô hình cần phân biệt, đây là liên kết tổng hợp lỏng hơn composition. Tuy nhiên các định nghĩa UML chi tiết về aggregation thường ít tạo giá trị nếu bài toán không có yêu cầu vòng đời cụ thể.

**Đừng cố dùng mọi loại mũi tên UML** trước khi biết bất biến và ownership. Hãy hỏi: “Nếu đối tượng cha không còn, đối tượng con có còn ý nghĩa và được phép tồn tại độc lập không?”

### 7.4. Tính đa trị và tính duy nhất

Một `Order` có nhiều dòng. Nếu hai dòng có cùng `product_id`, chúng có được coi là hai dòng hợp lệ hay phải gộp? Đây là một **quy tắc nghiệp vụ**, không phải điều tự động đến từ việc dùng list, set hoặc map.

Ví dụ `_lines: list[OrderLine]` cho phép nhiều dòng cùng product ID. Nếu quy định “mỗi sản phẩm chỉ xuất hiện một lần”, có thể kiểm tra trước khi thêm hoặc dùng cấu trúc theo khóa, nhưng phải giữ nhất quán với yêu cầu về thứ tự dòng và lịch sử giá.

### 7.5. Phạm vi sở hữu ảnh hưởng tính đúng khi có alias

Nếu bên ngoài giữ một list rồi truyền nó vào đối tượng:

~~~python
class BadOrder:
    def __init__(self, lines: list[OrderLine]):
        self._lines = lines  # giữ trực tiếp list của caller


lines = [OrderLine("P01", 1, 30_000)]
order = BadOrder(lines)
lines.append(OrderLine("P02", 1, 20_000))
~~~

Người gọi sửa `lines` có thể thay đổi nội dung `order` mà không đi qua quy tắc nghiệp vụ của nó. Khi nhận một cấu trúc mutable, constructor phải quyết định **giữ tham chiếu hay tạo bản sao**. Bản sao nông list là đủ để chặn caller thêm/bớt phần tử ngoài khi từng `OrderLine` bất biến như ví dụ; với phần tử con mutable, cần chính sách mạnh hơn.

## 8. Kế thừa hay hợp thành? Dùng đúng quan hệ

**Kế thừa (*inheritance*)** tạo một quan hệ giữa lớp con và lớp cha, trong đó lớp con có thể dùng hoặc điều chỉnh hành vi được định nghĩa bởi lớp cha. **Hợp thành (*composition*)** ghép một đối tượng từ những thành phần và ủy quyền công việc cho chúng.

Không nên dùng kế thừa chỉ vì hai lớp có một số thuộc tính cùng tên.

### 8.1. Ví dụ kế thừa có quan hệ thay thế được

Giả sử một ứng dụng cần gửi thông báo theo nhiều kênh. Một cách là định nghĩa giao diện:

~~~python
from abc import ABC, abstractmethod

class Notifier(ABC):
    @abstractmethod
    def send(self, recipient: str, message: str) -> None:
        """Gửi thông báo theo hợp đồng; có thể phát sinh lỗi."""


class ConsoleNotifier(Notifier):
    def send(self, recipient: str, message: str) -> None:
        print(f"{recipient}: {message}")
~~~

`ConsoleNotifier` thực hiện giao diện gửi. Một nơi dùng `Notifier` có thể thay bằng triển khai khác nếu mọi triển khai **đáp ứng cùng hợp đồng**. Tuy nhiên nếu một triển khai âm thầm bỏ thông báo hoặc một triển khai yêu cầu điều kiện chặt hơn, tính thay thế có thể bị phá.

### 8.2. Nguyên lý thay thế Liskov: quan trọng hơn tên lớp

Một lớp con không nên phá những kỳ vọng mà client hợp lệ dựa vào lớp cha. Diễn đạt theo hợp đồng:

- Không áp đặt **tiền điều kiện mạnh hơn** mà client cũ không biết.
- Không làm yếu các **hậu điều kiện và bất biến** đã cam kết.
- Không bất ngờ thay đổi ý nghĩa của lỗi hoặc tác dụng phụ quan trọng.

Ví dụ một subtype của `Notifier` chỉ chấp nhận địa chỉ trong một miền nội bộ trong khi hợp đồng `Notifier` cam kết nhận mọi recipient hợp lệ sẽ không thay thế được ở mọi nơi, trừ khi hợp đồng lớp cha đã nêu giới hạn đó.

**Không cần mọi lớp trong hệ thống đều nằm trong cây kế thừa sâu**. Nhiều trường hợp chỉ cần một interface nhỏ rồi triển khai trực tiếp.

### 8.3. Hợp thành bằng chiến lược thay đổi được

Giả sử phí giao hàng phụ thuộc chiến lược tính:

~~~python
from typing import Protocol

class ShippingPolicy(Protocol):
    def fee_vnd(self, weight_grams: int) -> int: ...


class FlatShipping:
    def __init__(self, fee: int):
        if type(fee) is not int or fee < 0:
            raise ValueError("fee phải không âm")
        self._fee = fee

    def fee_vnd(self, weight_grams: int) -> int:
        if type(weight_grams) is not int or weight_grams < 0:
            raise ValueError("weight không hợp lệ")
        return self._fee


class WeightShipping:
    def __init__(self, base_fee: int, per_kg: int):
        if any(type(x) is not int or x < 0 for x in (base_fee, per_kg)):
            raise ValueError("Phí phải không âm")
        self._base_fee = base_fee
        self._per_kg = per_kg

    def fee_vnd(self, weight_grams: int) -> int:
        if type(weight_grams) is not int or weight_grams < 0:
            raise ValueError("weight không hợp lệ")
        whole_kg_rounded_up = (weight_grams + 999) // 1000
        return self._base_fee + whole_kg_rounded_up * self._per_kg


class DeliveryQuote:
    def __init__(self, policy: ShippingPolicy):
        self._policy = policy

    def total_vnd(self, order_total: int, weight_grams: int) -> int:
        return order_total + self._policy.fee_vnd(weight_grams)


flat = DeliveryQuote(FlatShipping(20_000))
by_weight = DeliveryQuote(WeightShipping(10_000, 15_000))

assert flat.total_vnd(100_000, 1500) == 120_000
assert by_weight.total_vnd(100_000, 1500) == 140_000
~~~

`DeliveryQuote` **có một** `ShippingPolicy`; không cần kế thừa từ từng loại phí vận chuyển. Trong Python, `Protocol` hỗ trợ quan hệ tương thích theo **cấu trúc phương thức** ở thời điểm kiểm tra kiểu tĩnh; nó không tự kiểm soát mọi điều kiện miền ở runtime.

Ví dụ phí theo từng kg làm tròn lên là **quy tắc minh họa**, không phải chuẩn vận chuyển chung. Nếu có tính theo khu vực, mức trần hoặc ưu đãi, cần bổ sung hợp đồng và test tương ứng.

### 8.4. Khi nào kế thừa hợp lý?

Có thể cân nhắc khi:

- Có một quan hệ **is-a** có ý nghĩa và đáp ứng thay thế được.
- Nhiều triển khai cần chia sẻ một hành vi cơ sở ổn định.
- Framework/library có extension point được thiết kế bằng kế thừa.
- Nhóm phát triển kiểm soát được hợp đồng giữa lớp cha và lớp con.

Cẩn trọng nếu:

- Lớp con liên tục ghi đè nhiều phương thức để vô hiệu hóa hành vi của cha.
- Một thay đổi của lớp cha phá nhiều lớp con không liên quan.
- Cây kế thừa sâu làm khó hiểu luồng phương thức được gọi.
- Chọn lớp cha vì muốn tái sử dụng vài dòng mã chứ không vì hợp đồng thay thế.

**Ưu tiên hợp thành khi cần lắp ghép các khả năng độc lập**, nhưng không biến câu nói đó thành luật tuyệt đối cấm kế thừa.

## 9. Đa hình: cộng tác với hành vi thay vì phụ thuộc lớp cụ thể

**Đa hình (*polymorphism*)** cho phép nhiều đối tượng có cách thực hiện khác nhau được sử dụng qua **một hợp đồng tương thích**. Trong Python, có thể dùng duck typing, `Protocol` hoặc ABC; ở ngôn ngữ khác có thể dùng interface, virtual method hoặc cơ chế khác.

### 9.1. Một client không cần biết loại notifier cụ thể

~~~python
class CollectingNotifier:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    def send(self, recipient: str, message: str) -> None:
        self.messages.append((recipient, message))


def announce_confirmation(
    notifier: Notifier,
    recipient: str,
    order_id: str,
) -> None:
    notifier.send(recipient, f"Đơn {order_id} đã xác nhận")


fake = CollectingNotifier()
announce_confirmation(fake, "customer@example.test", "O10")
assert fake.messages == [
    ("customer@example.test", "Đơn O10 đã xác nhận")
]
~~~

Đoạn mã theo ngữ nghĩa duck typing của Python có thể chạy với `CollectingNotifier` dù nó không kế thừa `Notifier`, vì có phương thức `send` tương ứng. Nhưng chú thích kiểu `Notifier` là ABC nên công cụ kiểm tra kiểu tĩnh có thể yêu cầu quan hệ danh nghĩa; nếu muốn chấp nhận theo cấu trúc ở static typing, nên dùng một `Protocol` riêng.

### 9.2. Đa hình không loại bỏ yêu cầu về tính đúng

Nếu một đối tượng có `send(...)` nhưng:

- đọc sai địa chỉ người nhận;
- gửi hai lần khi API hứa một lần;
- nuốt mọi lỗi và trả như thành công;
- gửi sang người dùng khác;

thì trùng tên phương thức **không đủ** để nó đáp ứng hợp đồng `Notifier`. Đa hình có giá trị khi các triển khai **thay thế được về hành vi quan sát được**, không chỉ có cùng chữ ký.

### 9.3. Interface nhỏ giúp giảm phụ thuộc

Nếu một service chỉ cần đọc số lượng tồn kho, đừng buộc nó phụ thuộc một interface khổng lồ gồm bán hàng, thanh toán, vận chuyển, thống kê và quản lý người dùng. Một interface tập trung giúp client biết ít hơn:

~~~python
class StockReader(Protocol):
    def quantity_of(self, product_id: str) -> int: ...


class AvailabilityService:
    def __init__(self, stock: StockReader):
        self._stock = stock

    def can_fulfill(self, product_id: str, quantity: int) -> bool:
        if type(quantity) is not int or quantity <= 0:
            return False
        return self._stock.quantity_of(product_id) >= quantity
~~~

Nhưng `can_fulfill` chỉ trả quyết định **ở thời điểm đọc**. Nó không thể cam kết tồn kho sẽ còn nguyên khi thao tác xác nhận diễn ra, nếu có giao dịch đồng thời. Đừng dùng chữ ký interface “đẹp” để che lấp ranh giới tính nguyên tử của nghiệp vụ.

### 9.4. Đa hình và chi phí

Một lời gọi gián tiếp qua interface có thể có overhead nhỏ hoặc được compiler tối ưu, tùy ngôn ngữ/runtime. Nhưng chi phí chính thường nằm ở công việc được gọi: truy vấn DB, gửi mạng, đọc đĩa hoặc thuật toán xử lý dữ liệu.

Không nên từ bỏ khả năng thay thế hợp lý chỉ vì cho rằng “mọi lời gọi phương thức đều đắt”; cũng không nên tạo một mạng lưới lớp trừu tượng dày đặc cho một phép cộng hằng số. **Đo ở môi trường mục tiêu và cân nhắc độ phức tạp thiết kế** là phù hợp hơn.

## 10. Phụ thuộc tường minh: từ object cộng tác tới dependency injection

Một đối tượng thường cần những đối tượng khác: repository, inventory, notifier, clock, client thanh toán. Cách **cung cấp dependency** quyết định mức độ liên kết giữa các thành phần.

### 10.1. Phụ thuộc ngầm khiến lớp khó kiểm thử

~~~python
# Minh họa mùi thiết kế:
class BadCheckout:
    def checkout(self, order_id: str) -> None:
        order = GLOBAL_DATABASE.find_order(order_id)
        GLOBAL_PAYMENT_GATEWAY.charge(order.total_vnd())
        GLOBAL_MAILER.send(order.customer_email, "Đã thanh toán")
~~~

Class có một phương thức ngắn nhưng phụ thuộc ba global mà constructor và chữ ký không cho thấy. Để kiểm thử riêng logic, ta phải thiết lập global database, payment gateway và mailer hoặc monkeypatch chúng. Khi thay provider thanh toán, có thể buộc sửa lớp điều phối.

### 10.2. Constructor injection

~~~python
class CheckoutCoordinator:
    def __init__(self, order_repository, inventory, notifier):
        self._orders = order_repository
        self._inventory = inventory
        self._notifier = notifier
~~~

Dependency được đưa qua constructor, nên người khởi tạo biết service cần gì. Trong một hệ thống lớn, có thể định nghĩa những dependency này qua `Protocol`/interface để hỗ trợ static typing và thay triển khai.

**Dependency injection (DI)** không phải một loại ngôn ngữ lập trình riêng, không bắt buộc dùng container, và không tự bảo đảm dependency được tiêm là thread-safe hoặc có giao dịch đúng. Nó làm rõ **đường cấp thành phần**; hợp đồng nghiệp vụ vẫn phải được thiết kế.

### 10.3. Composition root

**Composition root** là nơi chương trình chọn triển khai và ghép các object thành hệ thống:

~~~text
composition root (khởi động)
 ├── tạo database pool
 ├── tạo SqlOrderRepository(pool)
 ├── tạo SqlInventoryGateway(pool)
 ├── tạo EventNotifier(publisher)
 └── tạo CheckoutService(order_repo, inventory, notifier)
~~~

Khi chạy unit test:

~~~text
test setup
 ├── tạo FakeOrderRepository()
 ├── tạo FakeInventory()
 ├── tạo CollectingNotifier()
 └── tạo CheckoutService(fake_repo, fake_inventory, fake_notifier)
~~~

Dòng khởi tạo ở “vỏ ứng dụng” được phép biết triển khai cụ thể; còn một class nghiệp vụ ít bị ràng buộc với công nghệ lưu trữ.

### 10.4. Không nhất thiết giữ mọi dependency cả vòng đời

Không phải mọi dependency đều cần lưu vào trường `self._x`. Có thể truyền qua tham số phương thức:

~~~python
def create_shipping_quote(
    amount_vnd: int,
    weight_grams: int,
    policy: ShippingPolicy,
) -> int:
    return amount_vnd + policy.fee_vnd(weight_grams)
~~~

Nếu policy khác nhau theo mỗi request, truyền vào phương thức có thể làm scope rõ hơn. Nếu service dùng policy ổn định suốt vòng đời, constructor injection có thể hợp lý hơn. **Chọn phạm vi dependency theo vòng đời thật**, không áp đặt một mẫu chung.

## 11. Ví dụ end-to-end: các đối tượng cùng thực hiện một use case

Ta xây dựng bản **minh họa trong một tiến trình**: hai kiểu miền `OrderLine` và `Order` đã định nghĩa ở phần 4–5; service điều phối dùng interface để truy cập đơn và giữ hàng.

**Mục tiêu:**

- Một đơn ở trạng thái DRAFT có ít nhất một dòng hợp lệ.
- Giữ hàng thành công khi **tổng số lượng cần của từng sản phẩm** không vượt tồn kho.
- Nếu thiếu hàng, không trừ kho và không xác nhận đơn.
- Nếu giữ hàng thành công, đơn được submit rồi confirm.
- Có thể thay kho và repository bằng fake trong test.

### 11.1. Hợp đồng của các đối tượng cộng tác

~~~python
from typing import Protocol

class OrderRepositoryPort(Protocol):
    def get(self, order_id: str) -> Order: ...
    def save(self, order: Order) -> None: ...


class InventoryPort(Protocol):
    def reserve_all(self, lines: tuple[OrderLine, ...]) -> bool:
        """Giữ tất cả dòng hoặc không dòng nào, theo hợp đồng."""
        ...
~~~

`CheckoutService` không cần biết tồn kho được lưu trong dictionary, DB hay một dịch vụ khác. Nhưng chính hợp đồng `reserve_all` phải quy định xử lý nhiều dòng **tất cả hoặc không gì**, nếu không use case có thể giữ một vài sản phẩm rồi bỏ dở.

### 11.2. Service điều phối

~~~python
class CheckoutService:
    def __init__(self, repo: OrderRepositoryPort, inventory: InventoryPort):
        self._repo = repo
        self._inventory = inventory

    def checkout(self, order_id: str) -> bool:
        order = self._repo.get(order_id)

        if order.status is not OrderStatus.DRAFT:
            raise ValueError("Đơn không còn ở trạng thái DRAFT")

        lines = order.lines()
        if not lines:
            raise ValueError("Không thể checkout đơn rỗng")

        if not self._inventory.reserve_all(lines):
            return False

        order.submit()
        order.confirm()
        self._repo.save(order)
        return True
~~~

**Trách nhiệm được chia:** `CheckoutService` điều phối trình tự; `Order` kiểm soát quy tắc trạng thái; `OrderLine` bảo đảm kiểu/miền giá trị; `InventoryPort` cam kết giữ đủ hàng hoặc không giữ; `OrderRepositoryPort` cung cấp ranh giới lưu/tải.

**Giới hạn quan trọng:** Mã trên **không có transaction xuyên inventory và repository**. Nếu `reserve_all` đã giảm tồn kho nhưng `save` thất bại, trạng thái hai nơi có thể lệch. Đây là **ví dụ về phân chia trách nhiệm**, không phải một dịch vụ checkout an toàn cho sản xuất.

### 11.3. Fake inventory: cộng dồn số lượng của một mã

Một đơn có thể có hai dòng cùng mã sản phẩm. Nếu kiểm tra từng dòng độc lập trên tồn kho ban đầu mà không cộng gộp, dễ xác nhận quá số lượng.

~~~python
from collections import Counter
from threading import Lock

class InMemoryInventory:
    def __init__(self, initial: dict[str, int]):
        if any(type(v) is not int or v < 0 for v in initial.values()):
            raise ValueError("Tồn kho phải là số nguyên không âm")
        self._stock = dict(initial)
        self._lock = Lock()

    def reserve_all(self, lines: tuple[OrderLine, ...]) -> bool:
        needed: Counter[str] = Counter()
        for line in lines:
            needed[line.product_id] += line.quantity

        with self._lock:
            if any(
                self._stock.get(product_id, 0) < quantity
                for product_id, quantity in needed.items()
            ):
                return False

            for product_id, quantity in needed.items():
                self._stock[product_id] = self._stock.get(product_id, 0) - quantity
            return True

    def quantity_of(self, product_id: str) -> int:
        with self._lock:
            return self._stock.get(product_id, 0)
~~~

`Counter` cộng số lượng theo mã; lock bảo vệ **toàn bộ bước kiểm tra và trừ** trên một instance, miễn mọi nơi cập nhật dữ liệu ấy tuân thủ cùng lock. Nó **không** bảo vệ tồn kho trên nhiều tiến trình/DB và không làm `repo.save` trở thành một phần cùng giao dịch.

### 11.4. Fake repository và chạy ví dụ

~~~python
class InMemoryOrderRepository:
    def __init__(self):
        self._orders: dict[str, Order] = {}

    def add(self, order: Order) -> None:
        if order.order_id in self._orders:
            raise ValueError("order_id bị trùng")
        self._orders[order.order_id] = order

    def get(self, order_id: str) -> Order:
        return self._orders[order_id]

    def save(self, order: Order) -> None:
        if order.order_id not in self._orders:
            raise KeyError(order.order_id)
        self._orders[order.order_id] = order


order = Order("O10")
order.add_line(OrderLine("P01", 2, 70_000))
order.add_line(OrderLine("P01", 1, 70_000))

repo = InMemoryOrderRepository()
repo.add(order)
stock = InMemoryInventory({"P01": 3})
service = CheckoutService(repo, stock)

assert service.checkout("O10")
assert order.status is OrderStatus.CONFIRMED
assert stock.quantity_of("P01") == 0
assert order.total_vnd() == 210_000
~~~

Kết quả đúng vì hai dòng cùng mã được cộng thành nhu cầu 3 sản phẩm. Nếu kho chỉ có 2, `reserve_all` trả `False`, không trừ kho và service trả `False`; đơn vẫn là DRAFT theo flow này.

**Giới hạn bổ sung:** Fake repository giữ **chính object `Order`** do caller tạo. Mutation từ một tham chiếu khác có thể được nhìn thấy ngay cả khi chưa gọi `save`; fake không mô phỏng serialization/transaction của DB và không cung cấp isolation cho nhiều luồng. Nó phù hợp kiểm thử phối hợp lớp, không phải bằng chứng DB thật an toàn.

### 11.5. Vì sao service điều phối không phải luôn là “God object”?

Một service được phép phối hợp nhiều đối tượng nếu nó tập trung vào **một use case rõ ràng**. Vấn đề xuất hiện khi nó bắt đầu giữ mọi chi tiết cấu trúc, tính mọi quy tắc, dựng SQL, quản lý email, quyết định quyền truy cập và hỗ trợ hàng chục use case không liên quan.

Nguyên tắc thực dụng: **đối tượng miền chịu trách nhiệm luật cục bộ; service điều phối trình tự qua các ranh giới; adapter thực hiện chi tiết bên ngoài**. Không cần một class mới cho mỗi câu lệnh.

## 12. Khi nhiều đối tượng cùng cập nhật: giao dịch và tính nhất quán

Phân chia trách nhiệm hợp lý ở code **chưa đủ** để giữ đúng nghiệp vụ khi trạng thái nằm ở nhiều nơi.

### 12.1. Phản ví dụ giữ hàng rồi lưu đơn thất bại

~~~text
Thời điểm 1: Inventory.reserve_all(...) -> True, đã giảm kho
Thời điểm 2: Order.confirm() -> CONFIRMED trong bộ nhớ
Thời điểm 3: OrderRepository.save(...) -> lỗi mạng hoặc DB
Thời điểm 4: request trả lỗi; tồn kho vẫn bị giữ
~~~

Nếu người dùng retry, có thể giữ hàng thêm lần nữa nếu thiếu idempotency. Nếu sau đó đơn được lưu lại theo đường khác, trạng thái có thể không nhất quán.

Trong trường hợp repository và inventory cùng ở **một cơ sở dữ liệu có giao dịch phù hợp**, thường cần điều phối các thao tác trong **một transaction**, kiểm tra số hàng cập nhật và commit/rollback theo quy tắc.

### 12.2. Thao tác DB có điều kiện

Ví dụ SQL minh họa cho một sản phẩm:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND available >= :quantity;
~~~

Ứng dụng phải xác thực `quantity` nguyên dương, kiểm tra số dòng bị cập nhật, xử lý rollback/lỗi và gắn với transaction tạo hoặc cập nhật đơn hàng. Với nhiều sản phẩm, cần một giao dịch bảo vệ tất cả hàng liên quan và tuân thủ mức isolation phù hợp.

**Không được** coi đoạn SQL này tự đủ cho checkout: còn những rủi ro như order_id trùng, thanh toán, retry, event notification và logic khi không có hàng nào được cập nhật.

### 12.3. Khi các hệ thống không chung transaction

Nếu giữ hàng ở một dịch vụ, thanh toán ở cổng ngoài và lưu đơn ở DB khác, một transaction SQL đơn lẻ thường không bao trùm mọi bước. Có thể cần:

- **Reservation có ID và thời hạn**, không chỉ trừ kho vĩnh viễn.
- **Idempotency key** để retry không tạo hiệu ứng lặp.
- **Outbox/sự kiện đáng tin cậy** giúp phát thông báo sau commit.
- **Bước bù trừ** khi một phần quy trình thất bại.
- **State machine** cho các trạng thái như PENDING, RESERVED, PAID, FAILED và quy tắc chuyển đổi.

Đây là các vấn đề **thiết kế hệ thống phân tán**, không tự được giải quyết chỉ bằng việc tạo class; OOP giúp mô hình hóa owner và hợp đồng để phối hợp dễ hiểu hơn.

### 12.4. Bất biến xuyên đối tượng

Không nên chỉ kiểm tra:

\[
order.status=\mathrm{CONFIRMED}.
\]

Có thể cần bất biến mạnh hơn:

\[
order.status=\mathrm{CONFIRMED}
\Rightarrow inventory\_reserved(order)=\mathrm{true}
\]

theo hợp đồng của hệ thống. Nếu thanh toán là điều kiện bắt buộc, còn phải xét trạng thái thanh toán đã cam kết. Điều đó đòi hỏi những **sự kiện thành công được xác nhận**, không chỉ thao tác gán chuỗi trạng thái trong một object.

### 12.5. Cạnh tranh giữa nhiều request

Nếu hai yêu cầu cùng mua đơn vị hàng cuối cùng, cả hai có thể đọc tồn kho 1 rồi đều quyết định đặt. Hai instance `Order` có method `confirm()` hoàn toàn đúng vẫn không bảo vệ tồn kho. Bất biến giảm tồn kho phải được bảo vệ tại **nguồn sự thật chung**, chẳng hạn thao tác cập nhật nguyên tử hoặc transaction DB.

**Phân lớp để dễ hiểu và đồng bộ để đúng là hai công việc bổ sung cho nhau.**

## 13. Hợp đồng đối tượng, lỗi và điều kiện đúng đắn

Một phương thức OOP không chỉ được đặc tả bằng tên và kiểu. Nó có **tiền điều kiện, hậu điều kiện, bất biến, lỗi và tác dụng phụ**.

### 13.1. Design by Contract

Với `Order.add_line(line)`:

- **Tiền điều kiện**: `line` là `OrderLine` hợp lệ; đơn ở DRAFT.
- **Hậu điều kiện thành công**: dòng hàng xuất hiện thêm đúng một lần ở cuối danh sách; trạng thái không thay đổi.
- **Hậu điều kiện thất bại**: đơn vẫn giữ trạng thái/danh sách cũ theo hợp đồng minh họa.
- **Bất biến**: mọi dòng hàng có số lượng dương và đơn giá không âm; không thêm dòng sau khi submit.

Có thể viết dạng logic:

\[
\{status=DRAFT\land valid(line)\}
\ add\_line(line)\
\{lines'=lines+[line]\}.
\]

Điều này không bắt buộc dùng một thư viện contract riêng; nó là cách **suy luận và kiểm thử** về hành vi được phép.

### 13.2. Lỗi đầu vào khác lỗi hệ thống

Một API rõ ràng phân biệt:

- `ValueError` khi giá trị như số lượng âm vi phạm điều kiện;
- `KeyError` hoặc lỗi miền khi một mã đơn không tồn tại;
- lỗi xung đột trạng thái khi cố confirm đơn đã hủy;
- lỗi DB/network cần retry hoặc báo thất bại;
- lỗi lập trình do bất biến nội bộ đã bị phá.

Không nên dùng mọi ngoại lệ thành `False` rồi để client không biết thiếu hàng hay DB lỗi. Ví dụ `reserve_all(...) -> bool` chỉ nên dành giá trị `False` cho **không đủ hàng theo hợp đồng**; lỗi hệ thống cần có kênh báo lỗi khác. Khi retry một thao tác có tác dụng phụ, cần thêm idempotency để không tạo hiệu ứng lặp.

### 13.3. Đóng gói không thay validation đầu vào bên ngoài

Các object miền giúp giữ quy tắc cục bộ, nhưng input từ JSON vẫn cần giải mã và xác thực. Ví dụ Python nhận:

~~~json
{"quantity": true, "unit_price_vnd": 70000}
~~~

Trong Python, `bool` là lớp con của `int`, vì vậy một kiểm tra chung `isinstance(quantity, int)` có thể chấp nhận `True` như số lượng 1. Mã `OrderLine.__post_init__` trong bài dùng `type(quantity) is int` để tách kiểu Boolean ra khỏi số nguyên theo hợp đồng minh họa.

Vẫn cần giới hạn độ dài mã sản phẩm, mức tiền, số dòng, quyền truy cập và cấu trúc JSON; constructor của class không tự bảo vệ hệ thống khỏi mọi payload lỗi hoặc đối kháng.

### 13.4. Hậu điều kiện phải phản ánh tác dụng phụ bên ngoài

Một `Notifier.send()` có thể hoàn tất việc **gửi yêu cầu** cho hệ thống email nhưng không bảo đảm người nhận đã đọc. Một `PaymentGateway.charge()` trả kết quả cần được định nghĩa là “đã ghi nhận”, “đang chờ” hay “đã hoàn tất”.

Sự cộng tác qua interface tốt đòi hỏi các **hợp đồng trạng thái và lỗi** được diễn đạt đúng ngữ nghĩa, không chỉ chữ ký `send() -> None`.

## 14. Kiểm thử hành vi và sự cộng tác giữa đối tượng

Nên kiểm thử ở nhiều mức:

1. **Unit test đối tượng giá trị**: validation, so sánh, phép tính.
2. **Unit test đối tượng miền**: state machine, bất biến, chuyển trạng thái.
3. **Unit test service điều phối**: service gọi đúng dependency và xử lý kết quả theo hợp đồng, dùng fake có hành vi phù hợp.
4. **Integration test**: adapter DB, network, transaction, serialization và những phụ thuộc thật.
5. **Kiểm thử đồng thời/khả năng chịu lỗi** khi hệ thống có nhiều chủ thể truy cập cùng trạng thái.

### 14.1. Kiểm thử một đối tượng miền

~~~python
def test_order_transitions() -> None:
    order = Order("T01")
    assert order.status is OrderStatus.DRAFT

    try:
        order.submit()
    except ValueError:
        pass
    else:
        raise AssertionError("Đơn rỗng không được submit")

    order.add_line(OrderLine("P01", 1, 100_000))
    order.submit()
    assert order.status is OrderStatus.SUBMITTED

    try:
        order.add_line(OrderLine("P02", 1, 50_000))
    except ValueError:
        pass
    else:
        raise AssertionError("Không được thêm dòng sau submit")

    order.confirm()
    assert order.status is OrderStatus.CONFIRMED
    assert order.total_vnd() == 100_000


test_order_transitions()
~~~

Mã không cần DB hay HTTP. Ta kiểm tra **trạng thái được phép** và hậu điều kiện thực tế của các phương thức.

### 14.2. Kiểm thử service bằng fake

~~~python
def test_checkout_insufficient_stock() -> None:
    order = Order("T02")
    order.add_line(OrderLine("P01", 2, 50_000))

    repo = InMemoryOrderRepository()
    repo.add(order)

    stock = InMemoryInventory({"P01": 1})
    service = CheckoutService(repo, stock)

    assert service.checkout("T02") is False
    assert order.status is OrderStatus.DRAFT
    assert stock.quantity_of("P01") == 1


test_checkout_insufficient_stock()
~~~

Kiểm thử này xác nhận **hợp đồng giả lập trong một tiến trình**: thiếu hàng không giảm kho và không đổi trạng thái đơn. Nó không chứng minh service đúng trên một DB thật khi `save` lỗi, hoặc khi nhiều request cùng checkout với cùng `order_id`.

### 14.3. Kiểm thử tính cộng tác: kiểm tra kết quả trước, chi tiết gọi sau

Có thể tạo fake notifier thu thập thông điệp:

~~~python
class RecordingNotifier:
    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def send(self, recipient: str, message: str) -> None:
        self.sent.append((recipient, message))


notifier = RecordingNotifier()
announce_confirmation(notifier, "customer@example.test", "T01")

assert notifier.sent == [
    ("customer@example.test", "Đơn T01 đã xác nhận")
]
~~~

Chỉ kiểm tra “`send` được gọi một lần” đôi khi chưa đủ: phải xét recipient, nội dung, thời điểm gửi theo trạng thái nghiệp vụ và không gửi khi transaction thất bại. Ngược lại, những mock đếm mọi lời gọi nội bộ có thể khiến test hỏng khi refactor hợp lệ dù **hành vi quan sát được** không đổi.

### 14.4. Kiểm thử đa hình theo hợp đồng

Nếu nhiều lớp triển khai `ShippingPolicy`, có thể chạy cùng bộ test với mỗi policy, ví dụ:

- Phí luôn là số nguyên không âm trong miền hợp lệ.
- Đầu vào trọng lượng âm bị từ chối theo hợp đồng.
- Không sửa trạng thái nguồn ngoài ý muốn.
- Các công thức phí đúng ví dụ nghiệp vụ cho mỗi policy.

Nếu một policy trả `-100` thay vì phí không âm, việc có đúng tên phương thức `fee_vnd` không bảo đảm thay thế được.

### 14.5. Fake không phải DB

`InMemoryOrderRepository` đang lưu tham chiếu object; DB lưu hàng/byte và có giao dịch. Fake không thể thay cho việc kiểm tra:

- Ràng buộc khóa chính/khóa ngoại.
- Isolation khi nhiều luồng/tiến trình.
- Retry và rollback khi lỗi.
- Tải một đơn sau khi dữ liệu cũ đã thay đổi.
- Mapping kiểu và độ chính xác số.
- Outbox/event sau transaction.

Dùng **unit test để suy luận nhanh**; dùng **integration test để xác minh ranh giới hệ thống**. Hai tầng bổ sung chứ không thay nhau.

## 15. Chi phí và giới hạn hiệu năng của mô hình đối tượng

Thiết kế object có thể tăng tính rõ ràng, nhưng cũng ảnh hưởng số lần cấp phát, bộ nhớ, locality và đường truy cập dữ liệu. OOP không tự bảo đảm thuật toán hiệu quả.

### 15.1. Phân tích chi phí phép tính đơn hàng

Với một đơn có \(n\) dòng, `Order.total_vnd()`:

~~~python
def total_vnd(self) -> int:
    return sum(line.subtotal_vnd() for line in self._lines)
~~~

duyệt \(n\) dòng và tính một thành tiền cho mỗi dòng. Trong mô hình số nguyên máy và truy cập danh sách chi phí hằng số, thời gian là:

\[
T(n)=\Theta(n).
\]

Việc gọi phương thức trên mỗi dòng **không biến thuật toán thành \(\Theta(n^2)\)**. Nếu mỗi dòng cần gọi network hoặc thực hiện truy vấn DB, chi phí sẽ khác; không nên nhầm một lời gọi phương thức đơn giản với một lần truy cập từ xa.

### 15.2. Tránh N+1 queries

Nếu có 100 đơn và mỗi `Order.total_vnd()` **tự truy vấn database để lấy dòng hàng**, một vòng qua 100 đơn có thể tạo hơn 100 truy vấn:

~~~text
1 truy vấn lấy danh sách order
100 truy vấn lấy lines của từng order
-------------------------------
101 truy vấn, chưa kể thao tác khác
~~~

Đây là dạng **N+1 query problem**. Một thiết kế có thể tải dữ liệu cần thiết theo lô, dùng join hoặc cơ chế eager loading khi phù hợp. Đóng gói không nên trở thành lý do để che giấu I/O đắt và không được kiểm soát.

### 15.3. Object graph và chi phí bộ nhớ

Một triệu đối tượng Python với nhiều trường, dictionary nội bộ và con trỏ thường có overhead khác một mảng số liên tục. Nếu xử lý dữ liệu khoa học hoặc phân tích cột, một thiết kế **array of structures** có thể có locality kém hơn **structure of arrays** hay mảng số chuyên dụng trong những môi trường cụ thể.

Mô hình logic về đối tượng vẫn có thể tồn tại ở ranh giới API, trong khi xử lý hiệu năng cao dùng vector hóa và cấu trúc theo cột bên trong. **Phong cách lập trình và bố cục bộ nhớ không bắt buộc trùng nhau**.

### 15.4. Không dùng class cho mọi giá trị

Việc tạo một lớp `Adder` chỉ để làm `a+b` hoặc một hệ thống interface nhiều tầng cho một vòng lặp đơn giản có thể thêm độ phức tạp, tăng đường gọi và gây khó đọc mà không bảo vệ bất biến nào. Một hàm thuần hoặc record phù hợp có thể tốt hơn.

Nếu bài toán tập trung vào phép biến đổi dữ liệu, một pipeline hàm rõ ràng có thể giảm số object trung gian. Nếu bài toán có thực thể sống lâu, vòng đời, trạng thái và hành vi thay đổi theo thời gian, OOP có thể hữu ích.

### 15.5. Khi đo hiệu năng, đo đúng tầng

- **Phân tích thuật toán**: số vòng lặp, số phần tử, độ phức tạp phép toán.
- **Memory profiling**: cấp phát, retention do tham chiếu, chi phí object graph.
- **I/O profiling**: số query, số round-trip mạng, khối dữ liệu truyền.
- **Concurrency profiling**: tranh chấp lock, thời gian chờ, throughput.
- **Benchmark**: thời gian thực tế trên dữ liệu và môi trường đặc trưng.

Không suy “interface chậm”, “OOP nhanh” hoặc “hợp thành tiết kiệm bộ nhớ” chỉ từ số lượng class; cần nhìn **công việc được thực hiện và đặc tính runtime**.

## 16. Những nguyên tắc giúp chọn trách nhiệm và kiểm soát phụ thuộc

Có nhiều bộ nguyên tắc OOP như **GRASP**, **SOLID** hoặc các mẫu thiết kế. Chúng nên được dùng làm **câu hỏi đánh giá**, không phải những luật khiến mọi ứng dụng phải có cùng cấu trúc.

### 16.1. Single Responsibility Principle (SRP)

Diễn đạt thực dụng: một module/lớp nên có **một trọng tâm trách nhiệm và những lý do thay đổi có liên hệ**. Ví dụ, một `OrderLine` không nên đồng thời xuất PDF, gửi email và quyết định phương thức vận chuyển.

**Không hiểu SRP thành “một class chỉ có một phương thức”.** Một `Order` có nhiều phương thức `add_line`, `submit`, `cancel` vẫn có thể gắn kết tốt nếu chúng cùng phục vụ bất biến và vòng đời của đơn hàng.

### 16.2. Open/Closed Principle (OCP)

Một thiết kế có thể mở rộng hành vi bằng thêm một triển khai thay vì sửa trực tiếp client ổn định. Ví dụ `DeliveryQuote` nhận `ShippingPolicy`, nên có thể thêm chính sách phí cho một vùng mới mà không viết lại cách phối hợp chung.

Nhưng **không có hệ thống nào đóng với mọi thay đổi**. Nếu hợp đồng tính phí thay đổi căn bản, việc sửa interface có thể hợp lý. Đừng tạo interface cho mọi class chỉ vì một ngày nào đó có thể có phiên bản thứ hai.

### 16.3. Liskov Substitution Principle (LSP)

Như đã trình bày ở phần 8, một lớp con/triển khai phải đáp ứng **hợp đồng** để được thay thế trong code client. Cùng tên phương thức hoặc cùng chữ ký chưa đủ nếu hậu điều kiện hoặc lỗi khác nhau một cách không tương thích.

### 16.4. Interface Segregation Principle (ISP)

Client nên phụ thuộc vào **giao diện tập trung** vào những việc nó cần. Ví dụ `StockReader` chỉ đọc tồn kho có thể phù hợp cho màn hình kiểm tra hàng; một service thực hiện đặt giữ cần interface rõ hơn `InventoryPort.reserve_all`.

Đừng để mọi lớp dùng chung một interface lớn gồm quá nhiều phương thức không liên quan mà một số triển khai phải để `raise NotImplementedError`.

### 16.5. Dependency Inversion Principle (DIP)

Logic cấp cao có thể phụ thuộc một **hợp đồng trừu tượng** thay vì phụ thuộc trực tiếp một cơ sở dữ liệu, một HTTP client hoặc một vendor cụ thể.

~~~text
Trước:
CheckoutService ──────────> SqlInventoryDatabase

Sau:
CheckoutService ──────────> InventoryPort <──────── SqlInventoryAdapter
                                      ^
                                      |
                               FakeInventory (test)
~~~

Quan hệ mũi tên trong sơ đồ chỉ quan hệ phụ thuộc vào giao diện, **không tự tạo một transaction** giữa các adapter. DIP giúp chọn nơi chứa hợp đồng và giảm sự lan truyền thay đổi công nghệ.

### 16.6. Information Expert và Low Coupling (GRASP)

- **Information Expert:** giao trách nhiệm cho nơi biết dữ liệu cần thiết để thực hiện, miễn không kéo trách nhiệm vượt ranh giới.
- **Low Coupling:** giảm những hiểu biết không cần thiết giữa thành phần; thay đổi mô hình nội bộ của một object không bắt nhiều object khác sửa theo.
- **Controller:** một đối tượng có thể nhận/use case và điều phối, nhưng không được trở thành nơi chứa mọi luật nghiệp vụ.

Một mẫu kiểm tra hữu ích: “**Nếu muốn thay cách lưu đơn từ dictionary sang DB, bao nhiêu nơi phải sửa? Nếu thay quy tắc submit, bao nhiêu nơi phải sửa?**” Câu trả lời giúp đánh giá sự phân chia trách nhiệm có đúng ranh giới thay đổi không.

### 16.7. Pattern nào phù hợp, khi nào không?

| Pattern/ý tưởng | Bài toán hỗ trợ | Cẩn trọng |
|---|---|---|
| **Strategy** | Thay quy tắc tính phí/giảm giá theo interface | Không tạo hàng chục class cho một phép tính đơn giản |
| **Repository** | Tách lưu/tải object miền khỏi chi tiết DB | Không che giấu N+1 queries hoặc giao dịch |
| **Factory** | Khởi tạo object nhiều bước có bất biến | Không dùng factory khi constructor rõ và đơn giản |
| **Adapter** | Chuyển interface giữa hệ thống/SDK | Phải xử lý lỗi và thay đổi ngữ nghĩa, không chỉ đổi tên phương thức |
| **Observer/Event** | Một thay đổi kích hoạt nhiều bên quan tâm | Thứ tự, retry, lặp và nhất quán cần quy định |
| **State** | Trạng thái có nhiều quy tắc chuyển phức tạp | Enum + phương thức có thể đủ cho state machine nhỏ |
| **Unit of Work** | Nhóm thao tác repository trong một transaction | Phạm vi transaction phải khớp nguồn sự thật |
| **Dependency Injection** | Tách lựa chọn triển khai khỏi logic | Không bảo đảm dependency tự an toàn hoặc đúng nghiệp vụ |

Sự hiện diện của pattern không phải thước đo chất lượng. Một thiết kế đơn giản được kiểm thử rõ ràng thường tốt hơn một hệ thống có nhiều lớp chỉ để “đúng mẫu”.

## 17. So sánh OOP với những phong cách lập trình khác

Một bài toán có thể được giải theo nhiều phong cách. Các phong cách này **không loại trừ nhau**: một hệ thống OOP vẫn có thể dùng hàm thuần, dữ liệu bất biến và thuật toán dựa trên mảng.

### 17.1. Phong cách thủ tục

Cách thủ tục thường mô tả **chuỗi bước thao tác dữ liệu**:

~~~python
def total_procedural(lines: list[dict]) -> int:
    result = 0
    for line in lines:
        result += line["quantity"] * line["unit_price_vnd"]
    return result
~~~

Phù hợp với tác vụ ngắn và rõ. Nhưng nếu luật liên quan đến nhiều thuộc tính được lặp lại ở hàng chục hàm khác nhau, có thể khó bảo đảm tính nhất quán.

### 17.2. Phong cách hướng đối tượng

~~~python
def total_object_oriented(lines: list[OrderLine]) -> int:
    return sum(line.subtotal_vnd() for line in lines)
~~~

Quy tắc thành tiền được đặt ở `OrderLine`. Client không cần biết tên trường và cách nhân, miễn các `OrderLine` thực thi hợp đồng. Tuy nhiên các object có chi phí tạo/quản lý và cách tổ chức không tự phù hợp nếu bài toán chủ yếu là xử lý hàng triệu dòng dữ liệu phẳng.

### 17.3. Phong cách hàm

Một cách khác là tách **dữ liệu bất biến và hàm thuần**:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class LineData:
    quantity: int
    unit_price_vnd: int


def subtotal(line: LineData) -> int:
    return line.quantity * line.unit_price_vnd


def total_functional(lines: tuple[LineData, ...]) -> int:
    return sum(subtotal(line) for line in lines)
~~~

Mã này không yêu cầu `subtotal` là phương thức của class. Nó vẫn có lợi thế rõ ràng: hàm không sửa input; dễ test đầu ra theo đầu vào. Nhưng giống mọi thiết kế, cần xác thực miền hợp lệ của `LineData` ở ranh giới phù hợp; `frozen=True` không tự kiểm tra số lượng dương.

### 17.4. Hướng dữ liệu (*data-oriented*)

Với ứng dụng phân tích một triệu dòng có số lượng và giá, có thể lưu hai cột:

~~~python
quantities = [1, 3, 2]
unit_prices = [10000, 20000, 15000]

total = sum(q * p for q, p in zip(quantities, unit_prices))
assert total == 100000
~~~

Dữ liệu được bố trí theo cột giúp một số thư viện/CPU tối ưu việc xử lý hàng loạt, nhưng cần bất biến hai mảng cùng độ dài và cùng vị trí biểu diễn cùng dòng. Trong đoạn Python dùng list thông thường, **không tự có** lợi thế SIMD; hiệu năng thật phụ thuộc thư viện, kiểu dữ liệu và bố cục vật lý.

### 17.5. Bảng so sánh có điều kiện

| Nhu cầu chính | Phong cách thường thuận lợi | Lý do |
|---|---|---|
| Viết một thuật toán ngắn, ít trạng thái | Thủ tục hoặc hàm | Ít trừu tượng, dễ theo dõi bước |
| Tính toán thuần, dễ tái sử dụng | Hàm/giá trị bất biến | Đầu ra phụ thuộc đầu vào, dễ kiểm thử |
| Mô hình thực thể có vòng đời và bất biến | OOP | Trạng thái và hành vi có thể đi cùng nhau |
| Nhiều triển khai cùng hợp đồng | OOP với interface/hợp thành | Cho phép thay thế, tiêm dependency |
| Xử lý khối dữ liệu lớn theo cột | Hướng dữ liệu/vectorized | Có thể khai thác locality và thao tác hàng loạt |
| Đồng bộ nhiều hệ thống qua network/DB | Kiến trúc dịch vụ và giao dịch | Cần thêm idempotency, transaction, consistency |

**Không có phong cách tốt nhất tuyệt đối**. Một hệ thống thực tế có thể dùng object miền cho đơn hàng, hàm thuần để tính giảm giá, repository cho DB, và mảng số để chạy báo cáo.

## 18. Những sai lầm khi thiết kế đối tượng và sự cộng tác

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Coi mọi danh từ là class | Bùng nổ lớp không mang trách nhiệm | Chọn class khi có ý nghĩa, bất biến hoặc hợp đồng |
| Class chỉ có getter/setter tùy ý | Bên ngoài vẫn phá được bất biến | Cung cấp thao tác có ý nghĩa nghiệp vụ |
| “God object” biết và làm mọi việc | Thay đổi một nơi gây tác động rộng | Chia trách nhiệm theo dữ liệu và ranh giới |
| Service điều phối tự sửa trường nội bộ của mọi object | Đóng gói không còn giá trị | Nhờ object chịu trách nhiệm thực hiện hành vi |
| Kế thừa để tái sử dụng vài dòng mã | Lớp con bị ràng buộc vào cha không phù hợp | Xét composition và hàm chung |
| Cây kế thừa quá sâu | Khó truy vết method override | Giữ quan hệ is-a có hợp đồng rõ |
| Có cùng phương thức là thay thế được | Một triển khai phá hậu điều kiện | Kiểm thử contract và LSP |
| Mọi class đều cần interface riêng | Tăng độ phức tạp mà không có biến thể thực | Trừu tượng tại ranh giới cần thay thế |
| Global registry/service locator | Phụ thuộc ngầm, test khó cô lập | Constructor injection hoặc tham số rõ |
| Service đọc DB cho từng dòng trong vòng lặp | N+1 queries và độ trễ lớn | Batch query, eager loading, đo I/O |
| Repository fake giữ object rồi giả định như DB thật | Không phát hiện isolation/serialization | Integration test và hợp đồng persistence |
| Trả list nội bộ cho caller | Caller sửa trạng thái vượt qua validation | Snapshot, dữ liệu immutable hoặc API cập nhật |
| Dùng `frozen=True` rồi tin mọi object con bất biến | List/dict bên trong vẫn mutable | Kiểm tra bất biến sâu và ownership |
| Ghép nhiều class rồi cho rằng có transaction | Lưu nửa vời khi một bước lỗi | Đặt transaction đúng nguồn sự thật |
| Gửi network trong critical section không kiểm soát | Tắc nghẽn và nguy cơ deadlock/timeouts | Chọn phạm vi khóa và thứ tự tác vụ |
| Chỉ unit test fake | Bỏ sót lỗi DB, mạng, concurrency | Thêm integration/concurrency tests |
| Trùng product_id không được cộng lượng | Bán vượt tồn kho | Tổng hợp theo khóa trước khi kiểm tra |
| Gán `order.status="CONFIRMED"` từ mọi nơi | State transition vô kiểm soát | Phương thức nghiệp vụ kiểm tra điều kiện |
| Đơn vị tiền/khối lượng không rõ | Tính sai dù đúng kiểu số | Định nghĩa đơn vị và ràng buộc |
| Mặc định “OOP luôn nhanh hơn” | Bỏ qua cấp phát, cache, I/O | Phân tích thuật toán và đo thực tế |
| Mặc định OOP xấu trong xử lý dữ liệu | Bỏ qua lợi ích hợp đồng domain | Kết hợp phong cách theo nhiệm vụ |
| Dùng mẫu thiết kế để khoe cấu trúc | Quá nhiều lớp/boilerplate | Chỉ thêm abstraction khi giải quyết vấn đề cụ thể |

## 19. Bài luyện tập có lời giải định hướng

Các bài tập tập trung vào **cách suy luận khi thiết kế OOP**: xác định danh tính, trách nhiệm, bất biến và sự cộng tác, không chỉ đọc cú pháp. Hãy thử giải trước khi xem hướng dẫn.

### Bài 1 — Class và instance

~~~python
class Lamp:
    def __init__(self):
        self.on = False

    def switch_on(self):
        self.on = True


a = Lamp()
b = Lamp()
a.switch_on()
print(a.on, b.on, a is b)
~~~

**Yêu cầu:** Dự đoán kết quả và giải thích vì sao.

**Lời giải định hướng:** In `True False False`. `a` và `b` là hai instance riêng, mỗi instance có trạng thái `on` của chính nó. Gọi phương thức trên `a` không tự sửa `b`. Biến class hoặc object được chia sẻ cố ý có thể tạo hành vi khác, nhưng đoạn này không có chia sẻ ấy.

### Bài 2 — Danh tính và đẳng trị

~~~python
x = {"id": "O10", "status": "DRAFT"}
y = {"id": "O10", "status": "DRAFT"}
z = x
print(x == y, x is y, x is z)
~~~

**Lời giải định hướng:** `True False True`. Hai dictionary `x` và `y` có nội dung bằng nhau nhưng khác object; `z` là alias của `x`. Cùng mã đơn `O10` có thể biểu diễn cùng thực thể **nghiệp vụ**, nhưng sự đồng nhất logic đó khác phép `is` trong bộ nhớ.

### Bài 3 — Thực thể và đối tượng giá trị

Một hệ thống có `Customer(customer_id, name)` và `Money(amount, currency)`.

**Yêu cầu:** Khái niệm nào thiên về entity, khái niệm nào thiên về value object?

**Lời giải định hướng:** `Customer` thường là entity vì ID duy trì danh tính qua những lần đổi tên; `Money` thường là value object vì giá trị xác định bởi số tiền và đơn vị. Tuy nhiên quy tắc bằng nhau cần được đặc tả: cùng `customer_id` ở hai bản sao dữ liệu có được xem là cùng thực thể; hai lượng tiền khác currency không tự so sánh bằng nhau.

### Bài 4 — Mùi thiết kế setter

~~~python
class Order:
    def __init__(self):
        self.status = "DRAFT"

    def set_status(self, value):
        self.status = value
~~~

**Yêu cầu:** Lớp có thật sự bảo vệ bất biến chuyển trạng thái không? Đề xuất thiết kế.

**Lời giải định hướng:** Không. `set_status("CONFIRMED")` có thể bỏ qua điều kiện submit, kiểm tra dòng hàng và giữ tồn kho. Có thể dùng enum và phương thức `submit()`, `confirm()`, `cancel()` có tiền điều kiện. Nếu confirm còn phụ thuộc kho/DB, cần thiết kế sự cộng tác và transaction, không chỉ thêm `if` trong setter.

### Bài 5 — Giao trách nhiệm tính thành tiền

Dòng hàng có `quantity` và `unit_price_vnd`.

**Yêu cầu:** Thành tiền nên được tính ở đâu? Có bắt buộc phải tạo một class `MathService` không?

**Lời giải định hướng:** Dòng hàng biết những dữ liệu cần thiết, nên `OrderLine.subtotal_vnd()` là lựa chọn dễ hiểu theo **Information Expert**. Không bắt buộc cần `MathService` riêng cho phép nhân đơn giản. Một hàm thuần nhận dòng dữ liệu cũng hợp lệ nếu hệ thống chủ động dùng phong cách data + functions.

### Bài 6 — Đặt sai trách nhiệm

Một lớp `OrderLine` chứa phương thức: `subtotal_vnd()`, `send_email()`, `execute_sql()`, `render_pdf()`.

**Yêu cầu:** Có điểm gì không ổn? Hãy đề xuất cách chia.

**Lời giải định hướng:** `OrderLine` bị pha trộn phép tính miền với infrastructure và presentation. Có thể giữ việc kiểm tra/tính thành tiền tại dòng hàng; email thuộc notifier, SQL thuộc repository/adapter và PDF thuộc formatter/reporting service. Không nhất thiết mỗi thao tác một class, nhưng lý do thay đổi cần được phân chia hợp lý.

### Bài 7 — Kiểm tra state transition

Cho đơn `Order("O10")` vừa tạo, chưa có dòng. Gọi `submit()`; sau đó thêm dòng hợp lệ, gọi `submit()` lần nữa và `confirm()`.

**Yêu cầu:** Lệnh đầu và các lệnh sau dẫn tới trạng thái gì theo class `Order` đã cho?

**Lời giải định hướng:** `submit()` đầu tiên ném `ValueError` vì đơn rỗng và để nguyên DRAFT. Sau khi thêm một `OrderLine` hợp lệ, `submit()` chuyển sang SUBMITTED và `confirm()` chuyển sang CONFIRMED. Một lần gọi `add_line()` sau đó bị từ chối; không được sửa dòng sau khi đã submit theo hợp đồng.

### Bài 8 — Chia sẻ tham chiếu tới list nội bộ

~~~python
class Bag:
    def __init__(self):
        self.items = []

    def get_items(self):
        return self.items


bag = Bag()
values = bag.get_items()
values.append("X")
print(bag.items)
~~~

**Lời giải định hướng:** In `["X"]`. Người gọi nhận cùng list và sửa trực tiếp. Nếu cần bảo vệ bất biến, có thể trả snapshot phù hợp hoặc chỉ cho cập nhật qua phương thức có kiểm tra. Nếu phần tử lồng nhau mutable, một bản sao nông list chưa bảo vệ toàn bộ.

### Bài 9 — Hợp thành hay kế thừa?

Một lớp báo giá cần dùng chính sách tính phí: giao hàng phẳng, theo khối lượng, hoặc theo vùng.

**Yêu cầu:** Nên cho `DeliveryQuote` kế thừa tất cả các loại chính sách, hay sở hữu một `ShippingPolicy`?

**Lời giải định hướng:** Hợp thành thường hợp lý hơn: `DeliveryQuote` **có một** policy và gọi `policy.fee_vnd()` qua interface. Quote không phải một loại chính sách phí. Các chính sách có thể là những triển khai đa hình của một hợp đồng chung. Cần kiểm tra đầu vào và hậu điều kiện phù hợp giữa các policy.

### Bài 10 — LSP và tiền điều kiện bị siết chặt

Một interface `Notifier.send(recipient, message)` cho phép mọi recipient hợp lệ theo hợp đồng. Lớp con chỉ cho phép recipient kết thúc bằng một tên miền riêng và luôn ném lỗi với recipient hợp lệ ở miền khác.

**Yêu cầu:** Lớp con có thay thế được không?

**Lời giải định hướng:** Không trong ngữ cảnh hợp đồng gốc cho phép nhiều miền hợp lệ. Subtype đã **siết chặt tiền điều kiện**, làm hỏng client vốn hợp lệ. Có thể thay bằng interface có điều kiện chặt hơn hoặc thiết kế cơ chế chọn provider/kiểm tra khả năng gửi sao cho client nắm rõ giới hạn.

### Bài 11 — Vì sao cần cộng dồn số lượng?

Kho `P01` còn 3 đơn vị. Đơn hàng có hai dòng `OrderLine("P01", 2, ...)` và `OrderLine("P01", 2, ...)`.

**Yêu cầu:** Nếu kiểm tra hai dòng độc lập mỗi dòng `quantity<=3` thì sao? Tại sao ví dụ `reserve_all` dùng `Counter`?

**Lời giải định hướng:** Cả hai dòng riêng lẻ đều “đủ” nhưng tổng nhu cầu là 4, lớn hơn 3. Cần cộng số lượng theo mã sản phẩm trước rồi kiểm tra tổng. `Counter` giúp tính `needed["P01"]=4`. Nếu không đủ hàng, hợp đồng `reserve_all` phải không trừ kho.

### Bài 12 — Checkout trên nhiều hệ thống

Một service giảm tồn kho thành công rồi lưu đơn thất bại do DB timeout.

**Yêu cầu:** Lớp `Order` kiểm soát chuyển trạng thái đúng có đủ để bảo đảm hệ thống đúng không? Đề xuất hai hướng.

**Lời giải định hướng:** Không. Có thể cần transaction bao cả giảm kho và lưu đơn nếu cùng DB; nếu khác dịch vụ, cần reservation có ID/TTL, retry idempotent, bước bù trừ hoặc quy trình trạng thái phù hợp. Ranh giới đồng bộ ở nguồn dữ liệu chung, không chỉ ở method của một object.

### Bài 13 — Fake repository và DB thật

Trong ví dụ, `InMemoryOrderRepository.get` trả object được lưu trực tiếp. Caller gọi `order.confirm()` nhưng chưa gọi `save()`.

**Yêu cầu:** Có thể thấy thay đổi qua lần `get` tiếp theo không? Điều này có mô phỏng đúng DB không?

**Lời giải định hướng:** Có thể thấy ngay vì repository giữ cùng object trong bộ nhớ, dù chưa gọi `save`. Một DB thật thường cần thao tác ghi/commit, và tải lại có thể tạo object mới. Do đó fake chỉ mô phỏng một phần hợp đồng, không chứng minh transaction, isolation hay serialization.

### Bài 14 — Interface nhiều phương thức

Một interface `CompanyService` có 45 phương thức cho kho, thanh toán, email, xuất báo cáo và phân quyền; nhiều class triển khai chỉ cần 2 phương thức.

**Yêu cầu:** Đây có thể là dấu hiệu gì? Đề xuất hướng cải tiến.

**Lời giải định hướng:** Có thể vi phạm **Interface Segregation** và tạo liên kết chặt. Tách những interface tập trung như `StockReader`, `InventoryReserver`, `Notifier` và `OrderRepository` theo các client thực sự cần, miễn không biến thành vô số abstraction vô ích. Nên xem tác vụ và ranh giới thay đổi trước khi tách.

### Bài 15 — Phân tích số lượt xử lý

Một đơn có \(n\) dòng. `Order.total_vnd()` gọi `subtotal_vnd()` của từng dòng, mỗi lần nhân hai số nguyên máy.

**Yêu cầu:** Bậc thời gian là gì? Có phải \(\Theta(n^2)\) vì có hai phương thức không?

**Lời giải định hướng:** \(\Theta(n)\) dưới mô hình thao tác hằng số trên mỗi dòng. Vòng `sum` duyệt \(n\) dòng, mỗi lần gọi phương thức tính thành tiền là hằng số. Số cấp lời gọi method không tự tạo vòng lặp bậc hai. Nếu mỗi phương thức con truy vấn DB, cần tính thêm số round-trip và chi phí I/O.

### Bài 16 — Phát hiện N+1 queries

Một ứng dụng tải 200 đơn bằng một truy vấn, rồi gọi một phương thức trên từng `Order` và mỗi phương thức chạy một truy vấn riêng để lấy dòng hàng.

**Yêu cầu:** Có bao nhiêu truy vấn? Cách cải thiện?

**Lời giải định hướng:** Có ít nhất **201 truy vấn** cho các bước đã nêu. Có thể batch load, join hoặc eager load phù hợp và theo dõi kích thước dữ liệu/số dòng kết quả. Cần tránh “đóng gói đẹp” nhưng ẩn chi phí I/O lớn bên trong phương thức.

### Bài 17 — DI có tự bảo đảm an toàn đồng thời không?

Một `CheckoutService` nhận `InventoryPort` qua constructor. Hai request ở hai worker cùng gọi `reserve_all` tới một DB.

**Yêu cầu:** Chỉ dùng DI có giải quyết bán vượt tồn kho không?

**Lời giải định hướng:** Không. DI làm rõ dependency và thay triển khai dễ hơn; không bảo vệ atomicity của trạng thái DB. Phải dùng cập nhật có điều kiện/giao dịch hoặc cơ chế owner đúng phạm vi. Những test chỉ dùng fake in-memory không thể chứng minh an toàn toàn hệ thống.

### Bài 18 — OOP hay data-oriented?

Một ứng dụng mỗi giây phải nhân hai triệu cặp số lượng–đơn giá, không có trạng thái sống lâu cho từng dòng. Cách đầu lưu hàng triệu object dictionary.

**Yêu cầu:** Có nên bắt buộc mỗi cặp là một instance class?

**Lời giải định hướng:** Không. Cấu trúc mảng số/vectơ theo cột và phép tính batch có thể phù hợp hơn, tùy thư viện và phần cứng. Có thể giữ lớp `PricingService` ở ranh giới API nhưng xử lý dữ liệu bằng array/vector bên trong. Trọng tâm là tính đúng, chi phí bộ nhớ, locality và throughput.

### Bài 19 — Thiết kế mô hình thông báo

Một yêu cầu sau khi xác nhận đơn phải gửi email và thông báo đẩy. Nhóm đề xuất cho `Order.confirm()` trực tiếp tạo SMTP client và gọi API push.

**Yêu cầu:** Có điểm nào cần cân nhắc về trách nhiệm, lỗi và transaction?

**Lời giải định hướng:** `Order` có thể quyết định trạng thái miền; việc gửi email/push qua mạng nên được giao cho adapter/notifier hay cơ chế sự kiện phù hợp. Nếu gửi trước khi DB commit, người dùng có thể nhận thông báo cho đơn chưa được xác nhận. Có thể cần outbox/sự kiện sau commit, retry và idempotency. Không đơn thuần là “thêm interface là xong”.

### Bài 20 — Thiết kế từ đặc tả

Đề bài: một thư viện có `Book`, `Member` và `Loan`. Thành viên được mượn tối đa 3 cuốn đang mở; mỗi bản sao sách chỉ được cho mượn bởi tối đa một khoản mượn đang mở.

**Yêu cầu:** Đề xuất entity/value object, trách nhiệm và một bất biến liên đối tượng.

**Lời giải định hướng:** Có thể chọn `Member` (ID và quy tắc giới hạn lượt mượn), `BookCopy` (ID bản sao cụ thể), `Loan` (ID, thời điểm mượn, trạng thái) và `LibraryService/LoanService` điều phối tạo khoản mượn. Một `LoanRepository` và `BookCopyRepository` quản lý lưu dữ liệu. Bất biến cần giữ:

\[
open\_loans(member)\le3,
\quad
active\_loan\_count(book\_copy)\le1.
\]

Nếu nhiều nhân viên mượn sách đồng thời, việc kiểm tra cả hai điều kiện và ghi khoản mượn phải có transaction/ràng buộc phù hợp ở nguồn chung. Một check chỉ trên object cục bộ không đủ. Nếu mã sách biểu diễn **tựa sách** chứ không phải **bản sao vật lý**, cần tách hai khái niệm vì một tựa có thể có nhiều bản sao cho mượn.

## 20. Quy trình áp dụng và checklist trước khi bàn giao thiết kế

Để áp dụng OOP cho một tính năng mới, có thể làm theo trình tự dưới đây thay vì bắt đầu bằng việc liệt kê class.

### 20.1. Quy trình thiết kế ngắn gọn

1. **Viết use case dưới dạng hành vi**: người dùng yêu cầu gì, kết quả và lỗi nào có thể xảy ra?
2. **Xác định dữ liệu và ràng buộc**: những giá trị nào, khóa định danh nào, đơn vị nào; bất biến ở cấp trường, đối tượng và toàn hệ thống?
3. **Phác thảo những đối tượng có trách nhiệm thực sự**: entity, value object, service điều phối, adapter; không tự biến mọi danh từ thành class.
4. **Giao luật cho nơi thích hợp**: tính toán cục bộ ở object biết dữ liệu, chuyển trạng thái ở owner của trạng thái, I/O ở adapter, quy trình phối hợp ở service use case.
5. **Thiết kế giao diện từ góc nhìn người gọi**: phương thức nào biểu đạt thao tác nghiệp vụ, tiền/hậu điều kiện gì, có được sửa trạng thái/giữ tham chiếu không?
6. **Vẽ sơ đồ cộng tác đơn giản**: ai gọi ai, dữ liệu chuyển qua đâu, bước nào cần transaction, event hay retry?
7. **Chọn composition và đa hình có lý do**: tạo interface khi có ranh giới biến đổi thực sự, không thêm tầng chỉ để có pattern.
8. **Đặt dependency ở composition root**: những nguồn bên ngoài như DB, clock, payment, notifier cần vòng đời và quyền sở hữu rõ.
9. **Viết unit test cho object và use case**: kiểm tra trạng thái hợp lệ, lỗi, bất biến, sự cộng tác và trường hợp biên.
10. **Kiểm tra ranh giới hệ thống bằng integration test**: database, mạng, transaction, concurrency, dữ liệu thật và đường lỗi.
11. **Đánh giá độ phức tạp và vận hành**: đếm số lần truy vấn, kích thước object graph, chi phí copy, contention và round-trip.
12. **Giảm trừu tượng không tạo giá trị**: nếu một lớp chỉ chuyển tiếp lời gọi mà không bảo vệ hợp đồng hay giúp thay đổi, xem có cần giữ nó không.

### 20.2. Checklist về đối tượng và trạng thái

- [ ] Đã xác định rõ **đối tượng nào là entity, đối tượng nào là value object**?
- [ ] Danh tính nghiệp vụ có được tách khỏi danh tính object trong bộ nhớ?
- [ ] Trạng thái có **bất biến và chuyển trạng thái hợp lệ** được mô tả?
- [ ] Những hành vi quan trọng có nằm ở **đối tượng chịu trách nhiệm** thay vì caller tự sửa trường?
- [ ] Có object mutable nào bị trả thẳng ra ngoài và làm lộ trạng thái nội bộ?
- [ ] Việc sao chép, bất biến nông/sâu và aliasing đã được cân nhắc?
- [ ] Những quy tắc số lượng, tiền tệ, đơn vị và miền giá trị có được kiểm tra?

### 20.3. Checklist về sự cộng tác và kiến trúc

- [ ] Mỗi object có **mục đích gắn kết** và các lý do thay đổi rõ?
- [ ] Các đối tượng cộng tác qua **giao diện có ý nghĩa** thay vì phụ thuộc cấu trúc nội bộ?
- [ ] Mối quan hệ là **association, composition hay inheritance** có được chọn từ ngữ nghĩa thực?
- [ ] Nếu dùng kế thừa/đa hình, các triển khai có **thay thế được theo hợp đồng**?
- [ ] Interface có đủ tập trung cho client, không trở thành “siêu interface”?
- [ ] Những dependency như DB, HTTP client, clock và notifier có được cấp tường minh?
- [ ] Điểm khởi tạo ứng dụng có quản lý vòng đời và chia sẻ dependency đúng phạm vi?
- [ ] Service điều phối có giới hạn vào một use case, không trở thành “God object”?
- [ ] Các ranh giới I/O có xử lý lỗi, timeout và retry theo chính sách rõ?

### 20.4. Checklist về độ đúng, hiệu năng và kiểm thử

- [ ] Có **test cho đối tượng giá trị**, quy tắc miền và chuyển trạng thái?
- [ ] Có test cho **các nhánh cộng tác**, gồm khi dependency báo lỗi?
- [ ] Fake repository có những giới hạn đã được ghi rõ, không bị nhầm với DB thật?
- [ ] Những thay đổi nhiều bản ghi/dịch vụ có **transaction, idempotency hoặc bù trừ** khi cần?
- [ ] Bất biến xuyên object có được bảo đảm **ở nguồn sự thật chung**, không chỉ object Python?
- [ ] Có xét các request đồng thời, khóa/transaction và duplicate request?
- [ ] Chi phí của một phương thức có gọi DB hoặc mạng có được ghi rõ, tránh N+1?
- [ ] Khi có tập dữ liệu lớn, đã cân nhắc biểu diễn **theo object hay theo cột**?
- [ ] Có đo trên dữ liệu và môi trường đặc trưng thay vì suy hiệu năng từ số lượng class?
- [ ] Thiết kế có đủ đơn giản để người khác hiểu **ai sở hữu trách nhiệm nào**?

### 20.5. Năm điều cần nhớ

1. **Đối tượng không chỉ là dữ liệu kèm phương thức**: nó là ranh giới của danh tính, hành vi, bất biến và trách nhiệm theo mô hình.
2. **Giao trách nhiệm đúng nơi** tạo gắn kết và giảm việc các thành phần phải biết chi tiết nội bộ của nhau.
3. **Sự cộng tác tốt cần hợp đồng rõ**: gọi phương thức không đồng nghĩa bảo đảm transaction, gửi email hay xử lý lỗi ngoài.
4. **Hợp thành, đa hình và DI là công cụ**, không phải mục tiêu tự thân; chỉ sử dụng khi chúng giúp mô hình dễ thay đổi, dễ kiểm thử hoặc giữ đúng nghiệp vụ hơn.
5. **OOP nên phối hợp với các phong cách khác**: hàm thuần cho tính toán, dữ liệu có cấu trúc cho trao đổi, vector hóa cho xử lý lớn và giao dịch phù hợp cho trạng thái bền vững.

**Kết luận:** Cốt lõi của lập trình hướng đối tượng là biết **đối tượng nào chịu trách nhiệm điều gì và các đối tượng cộng tác như thế nào để thực hiện một hành vi đúng**. Một hệ thống có hàng trăm class nhưng không có bất biến, quyền sở hữu hay hợp đồng rõ ràng có thể khó bảo trì hơn hệ thống chỉ có vài cấu trúc và hàm. Ngược lại, khi thực thể, giá trị, dịch vụ điều phối và adapter được phân chia theo đúng ranh giới, ta có thể kiểm chứng từng phần, thay thế triển khai có kiểm soát và kết nối các quy tắc miền với bộ nhớ, hệ điều hành, mạng và cơ sở dữ liệu một cách đáng tin cậy.
