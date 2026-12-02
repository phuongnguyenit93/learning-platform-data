# Đóng gói, đa hình và hợp thành trong thiết kế hướng đối tượng

Một ứng dụng bán hàng cần tính giá đơn hàng, lưu dữ liệu và thông báo cho khách. Ban đầu, tất cả chức năng có thể đặt trong một lớp lớn. Khi thêm cách giảm giá mới, chuyển cơ sở dữ liệu hoặc đổi nhà cung cấp email, lập trình viên phải sửa nhiều nhánh điều kiện trong lớp ấy. Một thay đổi nhỏ trở thành rủi ro vì **mỗi phần của hệ thống biết quá nhiều chi tiết của các phần khác**.

**Lập trình hướng đối tượng (Object-Oriented Programming — OOP)** cung cấp một cách tổ chức chương trình quanh các đối tượng có **trạng thái** và **hành vi**. Ba công cụ thiết kế quan trọng là:

- **Đóng gói (encapsulation):** giới hạn cách bên ngoài quan sát và thay đổi trạng thái, giữ các bất biến của đối tượng.
- **Đa hình (polymorphism):** nhiều đối tượng có thể được sử dụng qua cùng một giao diện, trong khi hành vi cụ thể do đối tượng phù hợp thực hiện.
- **Hợp thành (composition):** xây dựng hành vi lớn bằng cách kết hợp các đối tượng/thành phần nhỏ, thay vì bắt một lớp kế thừa mọi khả năng.

Ba ý tưởng này bổ sung cho nhau. Đóng gói tạo **ranh giới trách nhiệm**; đa hình giúp **thay thế cách thực hiện**; hợp thành giúp **lắp ghép các khả năng**. Không ý tưởng nào tự bảo đảm phần mềm đúng hoặc nhanh: hiệu quả phụ thuộc hợp đồng được thiết kế, cách cài đặt, phép kiểm thử và điều kiện hệ thống.

Trong nền tảng khoa học máy tính, bài học kết nối OOP với **trừu tượng hóa, hệ thống kiểu, hợp đồng hàm, cấu trúc dữ liệu, độ phức tạp, cơ sở dữ liệu, mạng và tính đúng chương trình**. Mục tiêu là biết *khi nào* dùng các cơ chế này và *vì sao* chúng giúp hệ thống dễ thay đổi.

## 1. Đối tượng, lớp, trạng thái và hành vi

Một **đối tượng (object)** là một thực thể trong chương trình có thể mang dữ liệu và cung cấp thao tác. **Lớp (class)** trong nhiều ngôn ngữ là bản thiết kế mô tả cách khởi tạo và hành vi chung cho các đối tượng.

Ví dụ Python:

```python
class Counter:
    def __init__(self, start: int = 0) -> None:
        self.value = start

    def increment(self) -> None:
        self.value += 1

    def read(self) -> int:
        return self.value


a = Counter()
b = Counter(10)
a.increment()
print(a.read())  # 1
print(b.read())  # 10
```

Hai đối tượng `a` và `b` là hai **thể hiện (instance)** khác nhau, mỗi đối tượng có trạng thái riêng. Các lời gọi phương thức dùng `self` để tham chiếu đối tượng đang thao tác.

### OOP không đồng nghĩa “mọi thứ phải thành lớp”

Một hàm thuần túy tính tổng hay kiểm tra biểu thức logic có thể rõ ràng hơn một lớp chỉ chứa một phương thức. Một hệ thống có thể kết hợp **OOP**, hàm thuần túy, xử lý dữ liệu dạng bảng và lập trình bất đồng bộ. Phong cách lập trình là **cách tổ chức giải pháp**, không phải quy tắc rằng mọi dòng mã phải nằm trong một class.

### Cần phân biệt ba cấp

| Cấp | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Mô hình trừu tượng | Đối tượng có nghĩa gì, thao tác nào hợp lệ? | Tài khoản có thể gửi và rút tiền |
| Giao diện công khai | Bên ngoài gọi thao tác bằng cách nào? | `deposit(amount)`, `withdraw(amount)`, `balance` |
| Chi tiết cài đặt | Trạng thái lưu thế nào và thuật toán ra sao? | Lưu `_balance_minor`, ghi log, kiểm tra hạn mức |

Tách được các cấp này là nền tảng để hiểu cả **đóng gói**, **đa hình** và **hợp thành**.

## 2. Đóng gói: bảo vệ bất biến thay vì chỉ giấu biến

Giả sử đối tượng tài khoản ngân hàng có quy tắc **số dư không âm**. Nếu phần khác của chương trình có thể đặt số dư tùy ý, đối tượng dễ rơi vào trạng thái sai:

```python
class WeakAccount:
    def __init__(self) -> None:
        self.balance = 0


account = WeakAccount()
account.balance = -10_000  # Không có cơ chế nào của lớp từ chối.
```

Vấn đề không chỉ là việc công bố một trường dữ liệu. Vấn đề là bên ngoài có thể **phá quy tắc mà những phương thức khác đang giả định là đúng**.

**Bất biến đối tượng (object invariant)** là điều kiện phải đúng ở các thời điểm được hợp đồng quy định. Một bất biến điển hình:

\[
\operatorname{balance}(a)\ge 0.
\]

Đóng gói hướng tới việc giữ trạng thái sau các thao tác có kiểm soát, để người gọi không cần tự quản lý mọi quan hệ nội bộ.

### Bản chất của đóng gói

1. **Gom dữ liệu và hành vi liên quan** vào một đơn vị.
2. **Công bố những thao tác có nghĩa** đối với đơn vị ấy.
3. **Giới hạn đường thay đổi trạng thái**, để bất biến được kiểm tra tại một nơi.
4. **Ẩn hoặc không cam kết chi tiết biểu diễn**, cho phép đổi cách cài đặt.

Không nhất thiết một class phải giấu mọi trường hoặc có hàng chục getter/setter. Một bản ghi bất biến chứa tọa độ hoặc tham số cấu hình có thể hoàn toàn hợp lý khi công khai dữ liệu. Câu hỏi là **phần nào cần được bảo vệ để giữ hợp đồng?**

## 3. Đóng gói bằng hợp đồng tiền điều kiện và hậu điều kiện

Ta dùng đơn vị tiền nhỏ nhất là số nguyên để tránh sai số của phép cộng tiền dạng dấu phẩy động. Đây là mô hình minh họa một tài khoản không cho thấu chi, không phải hệ thống tài chính sản xuất.

```python
class Account:
    def __init__(self, initial_minor: int = 0) -> None:
        self._require_nonnegative_int(initial_minor)
        self._balance_minor = initial_minor

    @staticmethod
    def _require_nonnegative_int(value: int) -> None:
        if type(value) is not int:
            raise TypeError("Số tiền phải là số nguyên")
        if value < 0:
            raise ValueError("Số tiền không được âm")

    @property
    def balance_minor(self) -> int:
        return self._balance_minor

    def deposit(self, amount_minor: int) -> None:
        self._require_nonnegative_int(amount_minor)
        self._balance_minor += amount_minor

    def withdraw(self, amount_minor: int) -> None:
        self._require_nonnegative_int(amount_minor)
        if amount_minor > self._balance_minor:
            raise ValueError("Không đủ số dư")
        self._balance_minor -= amount_minor
```

Sử dụng:

```python
account = Account(2_000)
account.deposit(500)
account.withdraw(1_000)
print(account.balance_minor)  # 1500

# Không cung cấp setter công khai:
# account.balance_minor = -5  # AttributeError thông thường.
```

### Hợp đồng của `withdraw`

**Tiền điều kiện với lời gọi thành công:**

\[
\mathrm{amount}\in \mathbb Z,\quad
0\le\mathrm{amount}\le\mathrm{balance}_{\mathrm{old}}.
\]

**Hậu điều kiện khi kết thúc bình thường:**

\[
\mathrm{balance}_{\mathrm{new}}
=\mathrm{balance}_{\mathrm{old}}-\mathrm{amount},
\qquad \mathrm{balance}_{\mathrm{new}}\ge0.
\]

**Nhánh lỗi được công bố:** sai kiểu gây `TypeError`; giá trị âm hoặc vượt số dư gây `ValueError`. Trong cài đặt này, những lỗi đó xảy ra trước khi sửa `_balance_minor` nên **trạng thái không đổi**.

Từ những quy tắc này, có thể suy luận bằng quy nạp: trạng thái mới hợp lệ nếu trạng thái cũ hợp lệ và mọi phương thức cập nhật giữ bất biến. Đây là kết nối giữa OOP và **độ đúng chương trình**.

### Vì sao `_balance_minor` không phải “private tuyệt đối”?

Trong Python, dấu gạch dưới là **quy ước dùng nội bộ**. Người gọi vẫn có thể viết `account._balance_minor = -5`, nhưng đó là hành vi vượt ranh giới được công bố. Python có cơ chế `__name` để làm biến đổi tên nhằm tránh đụng tên khi kế thừa; cơ chế ấy **không phải bảo mật hoặc cách ngăn truy cập tuyệt đối**.

Một hệ thống có yêu cầu an ninh phải dùng cơ chế **phân quyền, xác thực, kiểm tra ở tầng dịch vụ và lưu trữ**, không dựa vào việc người khác không biết tên trường nội bộ.

## 4. Cẩn thận: trả đối tượng nội bộ có thể phá đóng gói

Ẩn trường bằng tên riêng chưa đủ nếu một phương thức lại trả **tham chiếu tới cấu trúc có thể thay đổi**.

```python
class UnsafeCart:
    def __init__(self) -> None:
        self._items: list[str] = []

    def add(self, item: str) -> None:
        self._items.append(item)

    def items(self) -> list[str]:
        return self._items  # Trả chính danh sách nội bộ.


cart = UnsafeCart()
cart.add("Sách")
external = cart.items()
external.clear()  # Xóa trạng thái mà không qua thao tác được kiểm soát.
```

Nếu bất biến là “chỉ chứa mã mặt hàng hợp lệ” hoặc “mọi mục thêm phải ghi nhật ký”, việc sửa trực tiếp danh sách có thể vượt qua các kiểm tra.

### Một giao diện ít rò rỉ hơn

```python
class Cart:
    def __init__(self) -> None:
        self._items: list[str] = []

    def add(self, item: str) -> None:
        if not item:
            raise ValueError("Mã mặt hàng không được rỗng")
        self._items.append(item)

    def items(self) -> tuple[str, ...]:
        return tuple(self._items)


cart = Cart()
cart.add("Sách")
snapshot = cart.items()
# snapshot.clear()  # tuple không có phương thức clear.
```

Trả tuple giúp người gọi không sửa **cấu trúc danh sách nội bộ** qua kết quả này. Vì phần tử ở đây là `str` bất biến nên snapshot tương đối đơn giản. Nếu phần tử là một object mutable, tuple **chỉ ngăn sửa container ngoài**, không tự làm object bên trong bất biến.

### Đánh đổi

Tạo snapshot bằng `tuple(self._items)` cần `O(n)` thời gian và bộ nhớ phụ theo số phần tử được sao chép tham chiếu. Trả iterator hoặc một giao diện chỉ đọc có thể tránh sao chép nhưng đòi hỏi quy tắc rõ khi trạng thái thay đổi trong lúc duyệt.

**Đóng gói tốt** phải giữ bất biến và quyền sở hữu dữ liệu, đồng thời cân nhắc chi phí sao chép và nhu cầu đọc thực tế.

## 5. Public/private và giới hạn của bộ sửa truy cập

Các ngôn ngữ cung cấp cơ chế đóng gói khác nhau.

| Ngôn ngữ | Cơ chế thường gặp | Điều cần hiểu |
| --- | --- | --- |
| Python | `_name` theo quy ước, `property`, module/Protocol | Tên nội bộ không phải hàng rào an ninh |
| Java | `private`, `protected`, package-private, `public` | Compiler kiểm soát truy cập theo quy tắc Java |
| C++ | `private`, `protected`, `public`, `friend` | Truy cập và layout/ABI là các vấn đề liên quan nhưng khác nhau |
| TypeScript/JavaScript | `private` của TypeScript, trường `#private` của JavaScript | `private` kiểu TypeScript chủ yếu kiểm tra tĩnh; `#private` là cơ chế riêng tư runtime của JavaScript |

Ví dụ Java:

```java
public final class Temperature {
    private final double celsius;

    public Temperature(double celsius) {
        if (!Double.isFinite(celsius)) {
            throw new IllegalArgumentException("Nhiệt độ phải hữu hạn");
        }
        this.celsius = celsius;
    }

    public double inCelsius() {
        return celsius;
    }
}
```

Trường `private final` làm việc thay đổi từ mã Java thông thường bị hạn chế; constructor kiểm tra giá trị không hữu hạn. **Tuy nhiên**, việc một kiểu dữ liệu không thể bị sửa qua phương thức công khai **không chứng minh** công thức nghiệp vụ hoặc hệ thống vận hành luôn đúng.

### Đừng biến đóng gói thành “getter/setter cho mọi trường”

Nếu tạo `setBalance(value)` cho phép đặt số dư bất kỳ, ta có thể đã bỏ mất ý nghĩa của thao tác `deposit` và `withdraw`. Việc đặt tên khác cho thao tác gán **không đủ để bảo vệ bất biến**.

Thiết kế có ý nghĩa:

- Với **giá trị bất biến đơn giản**, cung cấp giá trị hoặc accessor có thể phù hợp.
- Với **trạng thái có quy tắc chuyển đổi**, ưu tiên thao tác biểu diễn nghiệp vụ.
- Với **cấu trúc có nhiều bất biến**, chỉ công bố đủ thao tác để giữ chúng.

Một đối tượng tốt không chỉ “giữ dữ liệu kín”; nó làm cho **cách sử dụng hợp lệ trở nên dễ thực hiện và cách sử dụng sai trở nên khó hơn**.

## 6. Kế thừa và hợp thành không phải cùng một quan hệ

**Kế thừa (inheritance)** cho phép định nghĩa một kiểu/lớp dựa trên lớp khác và có thể tái sử dụng hoặc ghi đè một phần hành vi. Trong thiết kế, kế thừa thường được gắn với quan hệ **“là một” (is-a)**, nhưng chỉ nên coi là thay thế đúng khi hợp đồng hành vi phù hợp.

**Hợp thành (composition)** xây đối tượng bằng cách **chứa, giữ tham chiếu hoặc sử dụng** những đối tượng thành phần khác. Quan hệ thường được diễn đạt là **“có một / sử dụng một” (has-a / uses-a)**.

Ví dụ:

```text
Một chiếc xe CÓ một động cơ.
Một đơn hàng CÓ những dòng hàng.
Một trình gửi thông báo SỬ DỤNG phương thức vận chuyển.

Một chiếc xe KHÔNG PHẢI LÀ một động cơ.
Một đơn hàng KHÔNG PHẢI LÀ một dòng hàng.
```

Mô hình hóa `Car extends Engine` chỉ để dùng lại hàm `start()` sẽ khiến người dùng có thể xem xe như động cơ, một quan hệ không đúng về ý nghĩa. Phù hợp hơn là `Car` có một thành phần `Engine` và gọi hành vi cần thiết.

### Một ví dụ kế thừa có ý nghĩa

```python
from abc import ABC, abstractmethod


class Shape(ABC):
    @abstractmethod
    def area(self) -> float:
        pass


class Circle(Shape):
    def __init__(self, radius: float) -> None:
        if radius < 0:
            raise ValueError("Bán kính không được âm")
        self._radius = radius

    def area(self) -> float:
        import math
        return math.pi * self._radius**2
```

Đây là một **lớp trừu tượng** diễn đạt giao diện `area`. Một `Circle` có thể được dùng như `Shape` trong những ngữ cảnh chỉ đòi diện tích, với điều kiện toàn bộ hợp đồng của `Shape` được giữ.

Ví dụ này **chưa** kiểm tra NaN hoặc vô cực của `radius`; nếu giao diện cam kết diện tích luôn hữu hạn, cần kiểm tra thêm miền giá trị và giới hạn số học. Không nên đồng nhất việc lớp có phương thức `area` với việc phương thức đã thỏa mọi bất biến hình học.

### So sánh nhanh

| Góc nhìn | Kế thừa | Hợp thành |
| --- | --- | --- |
| Quan hệ điển hình | Một loại cụ thể là một trường hợp của trừu tượng chung | Một đối tượng sở hữu/sử dụng thành phần khác |
| Cách tái sử dụng | Dùng hoặc ghi đè hành vi từ lớp cơ sở | Gọi hành vi của đối tượng thành phần |
| Điểm mở rộng | Tạo lớp con hoặc cung cấp implementation khác | Cấu hình/thay thành phần cung cấp giao diện |
| Nguy cơ | Phụ thuộc chi tiết lớp cha, cây phân cấp cứng, vi phạm hợp đồng ghi đè | Nhiều lớp nhỏ, thêm mã ủy quyền, phải quản lý vòng đời |
| Khi phù hợp | Hợp đồng “is-a” bền vững và cơ chế kế thừa thực sự hữu ích | Nhiều khả năng có thể kết hợp/thay độc lập |

**Nguyên tắc thực dụng:** cân nhắc hợp thành trước khi dùng kế thừa **chỉ để tái sử dụng mã**; nhưng cũng không biến hợp thành thành luật tuyệt đối, vì có những phân cấp kiểu và framework cần kế thừa rõ ràng.

## 7. Hợp thành: ghép hành vi từ những thành phần nhỏ

Giả sử ứng dụng cần gửi thông báo. Có thể gửi tới màn hình, email hoặc một dịch vụ khác. Thay vì một lớp gửi thông báo tự kiểm tra mọi kiểu kênh bằng chuỗi `if/elif`, ta tách:

1. Thành phần **tạo nội dung**.
2. Thành phần **chuyển nội dung**.
3. Thành phần **điều phối gửi**.

Ví dụ bằng Python:

```python
from typing import Protocol


class Formatter(Protocol):
    def format(self, user: str, message: str) -> str: ...


class Transport(Protocol):
    def send(self, destination: str, body: str) -> None: ...


class PlainFormatter:
    def format(self, user: str, message: str) -> str:
        return f"Xin chào {user}: {message}"


class ConsoleTransport:
    def send(self, destination: str, body: str) -> None:
        print(f"[{destination}] {body}")


class NotificationService:
    def __init__(
        self, formatter: Formatter, transport: Transport
    ) -> None:
        self._formatter = formatter
        self._transport = transport

    def notify(self, user: str, destination: str, message: str) -> None:
        body = self._formatter.format(user, message)
        self._transport.send(destination, body)


service = NotificationService(PlainFormatter(), ConsoleTransport())
service.notify("Lan", "terminal", "Đơn hàng đã tạo")
# [terminal] Xin chào Lan: Đơn hàng đã tạo
```

Ở đây, `NotificationService` **chứa hai thành phần** qua các giao diện nhỏ. Nó không cần kế thừa `ConsoleTransport`, cũng không cần biết transport dùng `print` hay một API mạng.

### Lợi ích trực tiếp

- **Thay thế độc lập:** đổi định dạng nội dung mà không đổi cách gửi; đổi cách gửi mà không đổi nội dung.
- **Kiểm thử riêng:** formatter có thể kiểm thử như hàm tính chuỗi; transport có thể được thay bằng một bản giả thu thập thông điệp.
- **Giảm điều kiện phân nhánh:** hành vi cụ thể do thành phần được cấu hình quyết định.
- **Cấu hình tại điểm khởi tạo:** ứng dụng quyết định sử dụng cặp formatter/transport nào.

### Hợp thành có thêm chi phí gì?

Cần tạo và quản lý các thành phần, chuyển tiếp lời gọi và xác định ai chịu trách nhiệm đóng kết nối hoặc giải phóng tài nguyên. Nếu chia một phép cộng rất đơn giản thành mười lớp không có vai trò riêng, thiết kế có thể **khó hiểu hơn**.

Hợp thành phù hợp nhất khi mỗi thành phần có **trách nhiệm độc lập, hợp đồng có thể mô tả và lý do có thể thay đổi riêng**.

## 8. Ủy quyền (delegation): hành vi chuyển qua thành phần

Trong mô hình hợp thành, đối tượng bên ngoài thường **ủy quyền** một phần công việc cho đối tượng thành phần.

Ví dụ:

```python
class Engine:
    def __init__(self) -> None:
        self.running = False

    def start(self) -> None:
        self.running = True

    def stop(self) -> None:
        self.running = False


class Car:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def start(self) -> None:
        self._engine.start()

    def stop(self) -> None:
        self._engine.stop()


engine = Engine()
car = Car(engine)
car.start()
print(engine.running)  # True
```

`Car.start()` **ủy quyền** cho `Engine.start()`. Đối tượng `Car` giữ ranh giới công khai với người điều khiển xe; phần khởi động cụ thể thuộc `Engine`.

### Delegation không đồng nghĩa mọi phương thức đều được chuyển tiếp

Không nhất thiết công bố nguyên tất cả phương thức của `Engine` qua `Car`. Người dùng xe có thể cần `start`, `stop` và `drive`, nhưng không cần chỉnh trực tiếp những chi tiết vận hành động cơ.

Mỗi phương thức ủy quyền được công bố thêm là một **cam kết giao diện** cần duy trì. Một thiết kế tốt chỉ công bố thao tác phù hợp với **trách nhiệm của đối tượng bên ngoài**.

### Quan hệ vòng đời

Trong OOP, từ “composition” đôi khi được dùng theo **nghĩa rộng** là lắp ghép các đối tượng; trong UML, **composition** theo nghĩa hẹp thường biểu diễn quan hệ *whole–part* với **quyền sở hữu và vòng đời** mạnh hơn quan hệ aggregation.

Ví dụ `Car` ở trên được truyền một `Engine` từ ngoài; biến `engine` vẫn tồn tại và có thể được dùng riêng. Đây chắc chắn là **hợp thành hành vi theo nghĩa rộng**, nhưng không được suy rằng `Car` có quyền sở hữu độc quyền đối với `Engine` chỉ từ mã đó.

Trong hệ thống có quy tắc sở hữu chặt, cần làm rõ: ai tạo, ai hủy, ai được thay, và liệu cùng một thành phần có được chia sẻ giữa nhiều đối tượng hay không.

## 9. Đa hình: một giao diện, nhiều cách thực hiện

**Đa hình (polymorphism)** cho phép cùng một biểu thức hoặc lời gọi phù hợp với nhiều kiểu/cài đặt và lựa chọn hành vi theo những quy tắc xác định.

Ở ví dụ `Transport`, `NotificationService` chỉ biết:

```text
transport.send(destination, body)
```

Nó không cần biết `transport` là `ConsoleTransport`, `EmailTransport` hay một implementation dành cho kiểm thử.

Một transport khác:

```python
class MemoryTransport:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    def send(self, destination: str, body: str) -> None:
        self.messages.append((destination, body))


memory = MemoryTransport()
service = NotificationService(PlainFormatter(), memory)
service.notify("Minh", "inbox", "Đã xác nhận đơn")

assert memory.messages == [
    ("inbox", "Xin chào Minh: Đã xác nhận đơn")
]
```

Đây là một kiểu **đa hình qua giao diện**: cùng chỗ gọi `send` nhưng các đối tượng cung cấp hành vi cụ thể khác nhau.

### Kiểu khai báo và hành vi lúc chạy

`NotificationService` được khai báo nhận một `Transport` theo `Protocol` của Python. Công cụ kiểm tra kiểu tĩnh có thể xác minh đối tượng có phương thức `send` với chữ ký tương thích, còn lúc chạy Python thực hiện lời gọi trên **đối tượng cụ thể đang được giữ**.

`Protocol` không tự chứng minh một transport thực sự gửi thông điệp tới đúng người, hay bảo đảm không gửi trùng. Đó là **hợp đồng hành vi** cần được định nghĩa và kiểm tra riêng.

## 10. Ba dạng đa hình thường được nhắc tới

“Đa hình” có nghĩa rộng hơn riêng kế thừa phương thức. Trong lý thuyết ngôn ngữ lập trình thường phân biệt:

| Dạng | Ý tưởng | Ví dụ |
| --- | --- | --- |
| **Subtype polymorphism** | Một giá trị của kiểu tương thích có thể dùng ở nơi đòi giao diện/kiểu cơ sở | `Transport` và nhiều implementation |
| **Parametric polymorphism** | Một hàm hoặc container dùng tham số kiểu chung | `Stack[T]`, `first(list[T]) -> T` |
| **Ad-hoc polymorphism** | Cùng tên thao tác được định nghĩa nhiều cách tùy kiểu/ngữ cảnh | Overloading, toán tử `+` của số và chuỗi theo quy tắc ngôn ngữ |

### Parametric polymorphism

```python
from typing import TypeVar

T = TypeVar("T")


def last(items: list[T]) -> T:
    if not items:
        raise ValueError("Danh sách rỗng")
    return items[-1]
```

`last` không cần bản riêng cho chuỗi, số nguyên hay đối tượng nghiệp vụ. Kiểu `T` giúp giữ liên hệ giữa phần tử đầu vào và giá trị trả về trong hệ thống type hints.

### Ad-hoc polymorphism

```python
print(2 + 3)          # 5
print("a" + "b")      # "ab"
```

Cùng cú pháp `+` nhưng được định nghĩa theo kiểu toán hạng và cơ chế toán tử của Python. Không phải mọi cặp đối tượng đều cộng được: `"a" + 2` gây `TypeError`.

### Subtype polymorphism

```java
interface Greeter {
    String greet(String name);
}

class FormalGreeter implements Greeter {
    public String greet(String name) {
        return "Kính chào " + name;
    }
}

class FriendlyGreeter implements Greeter {
    public String greet(String name) {
        return "Chào " + name;
    }
}

class Application {
    static String welcome(Greeter greeter, String name) {
        return greeter.greet(name);
    }
}
```

`Application.welcome` hoạt động với bất kỳ implementation `Greeter` tương thích; Java sẽ chọn phương thức ghi đè thích hợp theo đối tượng runtime khi lời gọi có cơ chế dispatch động.

**Lưu ý:** Trong Java, overload theo chữ ký và override qua phân cấp là hai cơ chế khác nhau. Chọn overload thường dựa trên kiểu tĩnh và quy tắc giải quyết lời gọi ở lúc biên dịch, không phải mọi trường hợp đều chọn dựa trên lớp runtime như override.

## 11. Giao diện, lớp trừu tượng và duck typing

Một chương trình cần có cách mô tả “những thao tác phải được hỗ trợ”. Các ngôn ngữ tiếp cận điều này khác nhau:

- **Interface:** công bố các phương thức và ràng buộc kiểu theo cơ chế ngôn ngữ. Ví dụ `interface` trong Java.
- **Abstract class:** có thể vừa định nghĩa thao tác bắt buộc vừa cung cấp một phần cài đặt dùng chung.
- **Structural typing / Protocol:** quan hệ tương thích dựa trên việc có đủ thành phần được yêu cầu.
- **Duck typing:** chương trình sử dụng một giá trị dựa trên khả năng thao tác thực tế, thường được kiểm tra khi chạy; không nhất thiết cần khai báo quan hệ kế thừa.

### Ví dụ duck typing trong Python

```python
class JsonPrinter:
    def write(self, text: str) -> None:
        print(f"JSON: {text}")


class LogPrinter:
    def write(self, text: str) -> None:
        print(f"LOG: {text}")


def output(printer, text: str) -> None:
    printer.write(text)


output(JsonPrinter(), '{"ok": true}')
output(LogPrinter(), "Đã khởi động")
```

Hàm `output` không yêu cầu các lớp cùng kế thừa một lớp cha; nó chỉ gọi `write`. Nếu đối tượng thiếu `write`, một lỗi có thể phát sinh khi nhánh mã đó được thực thi.

### Vì sao vẫn cần hợp đồng?

Hai đối tượng đều có `write(text)` nhưng có thể khác:

- Có ghi xuống thiết bị hay chỉ đẩy vào bộ đệm?
- Có giữ thứ tự ghi không?
- Khi lỗi thì ném ngoại lệ hay bỏ qua?
- Có an toàn khi gọi đồng thời không?

**Cùng chữ ký không đảm bảo cùng ý nghĩa.** Với ứng dụng cần thay thế nhiều implementation, viết tài liệu về ngữ nghĩa của `write` và chạy bộ kiểm thử hợp đồng là cần thiết.

### Khi nào cần abstract class?

Nếu nhiều lớp dùng một thuật toán khung chung và chỉ thay một vài bước, abstract class có thể phù hợp. Tuy nhiên, nếu kế thừa chỉ để lấy vài phương thức tiện ích, hợp thành một helper hoặc một dịch vụ riêng có thể giảm ràng buộc lớp cha/lớp con.

Mỗi phương án có đánh đổi về bảo đảm kiểu, khả năng tái sử dụng, kiểm thử và khả năng thay thế.

## 12. Liskov Substitution Principle: đa hình phải giữ hợp đồng

**Nguyên lý thay thế Liskov (LSP)** yêu cầu đối tượng của một kiểu con/cài đặt có thể thay đối tượng của kiểu trừu tượng ở nơi sử dụng mà không làm mất những **thuộc tính đúng được mong đợi**.

Một cách diễn đạt thực dụng:

> Nếu một module đã được viết đúng dựa trên hợp đồng của `T`, đưa một implementation của `T` vào không được khiến module ấy sai chỉ vì implementation thay thế.

### Phản ví dụ: lớp con thay đổi quy tắc rút tiền

Giả sử hợp đồng:

```text
withdraw(amount):
  - nhận số nguyên không âm
  - nếu đủ số dư, trừ đúng amount
  - nếu không đủ, báo lỗi và không đổi số dư
```

Một lớp con ghi đè `withdraw` và trừ thêm phí không công bố sẽ phá hậu điều kiện:

\[
\mathrm{balance}_{new}
\ne\mathrm{balance}_{old}-\mathrm{amount}.
\]

Dù tên phương thức và kiểu tham số giữ nguyên, người gọi dựa trên quy tắc số dư sẽ tính sai.

### Tiền điều kiện và hậu điều kiện khi thay thế

Theo tư tưởng *design by contract*, một implementation thay thế nên:

- **Không làm tiền điều kiện chặt hơn** so với điều mà người gọi kiểu cơ sở đã được phép sử dụng.
- **Không làm hậu điều kiện yếu hơn** hoặc thay đổi bảo đảm đầu ra mà người gọi cần.
- **Giữ bất biến và các quy tắc lỗi đã cam kết**.

Giả sử `Shape.area()` cam kết trả số thực hữu hạn không âm cho mọi đối tượng hợp lệ. Một lớp con bất ngờ từ chối tất cả hình có diện tích trên 100 — dù kiểu trả về vẫn là `float` — đã đưa thêm tiền điều kiện hoặc thay đổi hợp đồng không được thông báo.

### Bẫy hình chữ nhật và hình vuông mutable

Trong hình học, hình vuông là một loại hình chữ nhật. Nhưng giả sử kiểu `Rectangle` mutable cho phép:

```text
set_width(w)
set_height(h)
get_width()
get_height()
```

và người dùng hợp đồng `Rectangle` mong đợi `set_width` **chỉ đổi chiều rộng**, giữ nguyên chiều cao.

Một lớp con `Square` luôn ép chiều rộng bằng chiều cao phải **đổi cả hai chiều** để giữ hình vuông. Điều này phá quy tắc của `Rectangle` mutable, cho dù quan hệ hình học “square is-a rectangle” là đúng.

**Hướng thiết kế:**

1. Dùng các **giá trị hình học bất biến** cùng giao diện đọc diện tích nếu bài toán phù hợp.
2. Dùng giao diện chung như `Shape` có những thao tác mà mọi hình đều giữ đúng.
3. Không ép kế thừa mutable khi các bất biến không tương thích.

LSP yêu cầu suy nghĩ về **hành vi quan sát được**, không chỉ cây phân loại tên lớp.

## 13. Vì sao “hợp thành thay vì kế thừa” thường hữu ích?

Một thiết kế có nhiều đặc tính độc lập dễ gặp hiện tượng **bùng nổ số lớp con**.

Giả sử thông báo có:

- ba cách định dạng: văn bản ngắn, HTML, JSON;
- ba cách vận chuyển: console, email, webhook;
- hai chính sách retry: không thử lại, thử lại có giới hạn.

Nếu tạo **một lớp con cho mọi tổ hợp**, số tổ hợp là:

\[
3\times3\times2=18.
\]

Thêm một biến thể vận chuyển thứ tư thì đã có `3\times4\times2=24` tổ hợp cần xét. Đó không phải bằng chứng chắc chắn phải viết 24 lớp, nhưng minh họa vì sao một **cây kế thừa mô phỏng mọi tổ hợp** khó mở rộng.

Với hợp thành, ta tách mỗi chiều hành vi thành thành phần riêng:

```text
NotificationService
    |
    +-- Formatter (Text / HTML / JSON)
    |
    +-- Transport (Console / Email / Webhook)
    |
    +-- RetryPolicy (None / BoundedRetry)
```

Ứng dụng chọn một implementation cho mỗi giao diện, thay vì viết riêng tất cả tổ hợp. Tuy nhiên, vẫn phải kiểm tra **tính tương thích giữa các thành phần**: ví dụ HTML formatter không chắc phù hợp với mọi transport, retry của thao tác không idempotent có thể gây gửi trùng.

### Giảm phụ thuộc nhưng không loại bỏ hợp đồng

Hợp thành giúp đổi chiến lược mà không phải sửa mã điều phối, nhưng các interface vẫn phải nêu:

- Tham số và kết quả.
- Hành vi lỗi.
- Trạng thái có được giữ qua lời gọi không.
- Có được gọi đồng thời không.
- Trường hợp nào được retry.

Thiết kế linh hoạt không đến từ số lượng class, mà từ **ranh giới thay đổi và hợp đồng rõ ràng**.

## 14. Strategy: đa hình và hợp thành trong một thiết kế

**Strategy pattern** cho phép đối tượng điều phối nhận một đối tượng khác chứa **thuật toán/chính sách có thể thay thế**. Nó là một cách sử dụng kết hợp hợp thành và đa hình.

Ví dụ nghiệp vụ cần tính giá trước chiết khấu của các dòng hàng, rồi chọn chính sách giảm giá. Ta tránh thay đổi tổng tiền qua số thực nhị phân hoặc dấu âm không rõ nghĩa bằng cách dùng số nguyên đơn vị nhỏ nhất.

```python
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class OrderLine:
    unit_price_minor: int
    quantity: int

    def __post_init__(self) -> None:
        if type(self.unit_price_minor) is not int:
            raise TypeError("Giá phải là số nguyên")
        if type(self.quantity) is not int:
            raise TypeError("Số lượng phải là số nguyên")
        if self.unit_price_minor < 0 or self.quantity < 0:
            raise ValueError("Giá và số lượng phải không âm")


class DiscountPolicy(Protocol):
    def discount_minor(self, subtotal_minor: int) -> int: ...


class NoDiscount:
    def discount_minor(self, subtotal_minor: int) -> int:
        return 0


class FixedDiscount:
    def __init__(self, amount_minor: int) -> None:
        if type(amount_minor) is not int or amount_minor < 0:
            raise ValueError("Mức giảm phải là số nguyên không âm")
        self._amount_minor = amount_minor

    def discount_minor(self, subtotal_minor: int) -> int:
        return min(self._amount_minor, subtotal_minor)


class CheckoutCalculator:
    def __init__(self, discount: DiscountPolicy) -> None:
        self._discount = discount

    def total_minor(self, lines: Sequence[OrderLine]) -> int:
        subtotal = sum(
            line.unit_price_minor * line.quantity for line in lines
        )
        discount = self._discount.discount_minor(subtotal)
        if type(discount) is not int or not 0 <= discount <= subtotal:
            raise ValueError("Chính sách giảm giá trả kết quả sai")
        return subtotal - discount


lines = [OrderLine(1200, 2), OrderLine(300, 1)]
full = CheckoutCalculator(NoDiscount())
promo = CheckoutCalculator(FixedDiscount(500))
print(full.total_minor(lines))   # 2700
print(promo.total_minor(lines))  # 2200
```

### Xác định vai trò

| Thành phần | Vai trò |
| --- | --- |
| `CheckoutCalculator` | **Context:** điều phối việc tính tổng |
| `DiscountPolicy` | **Giao diện đa hình:** hợp đồng thuật toán giảm giá |
| `NoDiscount`, `FixedDiscount` | **Concrete strategies:** các cách tính giảm giá |
| `CheckoutCalculator._discount` | **Hợp thành:** giữ một đối tượng chiến lược |
| `OrderLine` | **Kiểu dữ liệu:** mô tả một dòng hàng có bất biến |

Đây là ví dụ đồng thời của:

- **Đóng gói:** số giảm cố định được giữ nội bộ, đầu vào được kiểm tra.
- **Đa hình:** cùng lời gọi `discount_minor` dùng nhiều chính sách.
- **Hợp thành:** calculator giữ một policy thay vì kế thừa `FixedDiscountCalculator`.

### Vì sao calculator còn kiểm tra kết quả của strategy?

`Protocol` chỉ mô tả chữ ký, không bảo đảm một implementation khác không trả mức giảm âm hoặc lớn hơn tổng. Nếu `CheckoutCalculator` có bất biến “tổng cuối không âm và không lớn hơn tổng trước giảm”, nó phải **kiểm tra biên hợp đồng** hoặc dựa vào một cơ chế chứng minh/hợp đồng đáng tin cậy.

Nếu chính sách giảm giá có thể gọi dịch vụ ngoài hoặc thay trạng thái, cần bổ sung quy tắc lỗi, timeout, retry và tính lặp lại; ví dụ hiện tại chỉ xử lý tính toán trong bộ nhớ.

## 15. Decorator và Adapter: các biến thể hợp thành hữu ích

Không phải mọi vấn đề yêu cầu kế thừa lớp nghiệp vụ. Hai mẫu khác dùng hợp thành là **Decorator** và **Adapter**.

### Decorator thêm hành vi quanh giao diện

Một transport có thể được bọc để ghi lại các lần gửi:

```python
class LoggingTransport:
    def __init__(self, inner: Transport) -> None:
        self._inner = inner

    def send(self, destination: str, body: str) -> None:
        print(f"Gửi tới {destination}")
        self._inner.send(destination, body)
```

`LoggingTransport` **cung cấp cùng giao diện `send`** và ủy quyền cho thành phần `inner` sau khi thêm hành vi log. Đoạn mã dùng `Transport` đã định nghĩa ở mục 7.

Đối với hệ thống thật, **không nên ghi thẳng nội dung nhạy cảm vào log**, và phải định nghĩa rõ hành vi khi log lỗi hoặc transport gửi không thành công. Nếu decorator làm thay đổi quy tắc lỗi hoặc thứ tự đã cam kết, việc bọc có thể phá khả năng thay thế.

### Adapter chuyển một giao diện sang giao diện khác

Giả sử thư viện cũ có:

```python
class LegacyEmailClient:
    def deliver(self, address: str, content: str) -> None:
        print(f"Email -> {address}: {content}")
```

Ta tạo adapter:

```python
class EmailTransportAdapter:
    def __init__(self, client: LegacyEmailClient) -> None:
        self._client = client

    def send(self, destination: str, body: str) -> None:
        self._client.deliver(destination, body)
```

`EmailTransportAdapter` đóng vai trò `Transport` mặc dù API gốc dùng tên `deliver`. `NotificationService` không cần biết chi tiết thư viện email cũ.

Adapter không chỉ đổi tên hàm trong mọi trường hợp; nếu thư viện gốc dùng kiểu kết quả, lỗi hoặc quy tắc gửi khác, adapter còn phải **chuyển đổi đúng ý nghĩa** hoặc công bố chỗ không thể tương thích.

### Bảng phân biệt

| Mẫu | Câu hỏi chính | Cách dùng hợp thành |
| --- | --- | --- |
| Strategy | Chọn **thuật toán/chính sách** nào? | Context giữ đối tượng strategy |
| Decorator | Thêm **hành vi quanh** thao tác đã có thế nào? | Wrapper giữ một implementation cùng giao diện |
| Adapter | Kết nối **hai giao diện không giống nhau** thế nào? | Adapter giữ thư viện/đối tượng gốc và chuyển đổi lời gọi |

Đây là những cách mô tả giải pháp, không phải nghĩa vụ phải dùng “pattern” cho mọi lớp.

## 16. Dependency inversion và interface segregation

Hai nguyên tắc thường gặp trong thiết kế OOP là:

- **Dependency Inversion Principle (DIP):** thành phần mức cao không nên bị buộc phụ thuộc trực tiếp vào những chi tiết cụ thể của thành phần mức thấp khi có một hợp đồng trừu tượng phù hợp. Cả hai có thể phụ thuộc vào **giao diện ổn định**.
- **Interface Segregation Principle (ISP):** người dùng một giao diện không nên bị ép phụ thuộc vào hàng loạt thao tác mà họ không cần.

Đây là các **nguyên tắc thiết kế**, không phải định luật toán học áp dụng máy móc cho mọi dòng code.

### Phụ thuộc trực tiếp vào công nghệ lưu trữ

Ví dụ thiết kế chặt:

```python
class OrderService:
    def __init__(self) -> None:
        self._db = SQLiteOrderRepository("orders.db")

    def create(self, order) -> None:
        self._db.save(order)
```

Đoạn này giả định `SQLiteOrderRepository` có cài đặt phù hợp trong dự án. Vấn đề thiết kế là `OrderService` **tạo cứng một công nghệ lưu trữ**, nên kiểm thử không có database thật hoặc đổi nguồn lưu trữ sẽ khó.

### Phụ thuộc vào một hợp đồng nhỏ

```python
from typing import Protocol


class OrderWriter(Protocol):
    def save(self, order: "Order") -> None: ...


class OrderService:
    def __init__(self, writer: OrderWriter) -> None:
        self._writer = writer

    def create(self, order: "Order") -> None:
        self._writer.save(order)
```

Ở đây `Order` là một kiểu miền cần định nghĩa trong ứng dụng thật; đoạn mã chủ yếu minh họa **quan hệ phụ thuộc**. Điểm lắp ghép ứng dụng có trách nhiệm chọn và cung cấp implementation cụ thể.

### Vì sao giao diện nên nhỏ?

Giả sử một interface `Storage` chứa 30 phương thức: `save`, `delete`, `migrate`, `vacuum`, `backup`, `restore`, ... Nhưng `OrderService` chỉ cần `save`. Nếu bắt mọi implementation cung cấp cả 30 phương thức, các bản giả dành cho test sẽ phức tạp và thêm chức năng quản trị vào interface có thể làm nhiều module phải thay đổi.

Một `OrderWriter` chỉ có `save` đáp ứng sát nhu cầu của consumer. Nhưng giao diện nhỏ vẫn cần mô tả **ngữ nghĩa lưu, lỗi và tính nhất quán**.

### Cân bằng

Không cần viết interface cho mỗi phép tính đơn giản. Nếu chỉ có một cách thực hiện, khó có lý do thay thế và không có ranh giới hạ tầng, một hàm trực tiếp có thể dễ hiểu hơn.

**Trừu tượng hóa có giá trị khi cô lập sự thay đổi thật sự**, không phải khi làm số lượng lớp tăng lên.

## 17. Kiểm thử qua giao diện: chứng minh tính thay thế bằng hành vi

Một trong những lợi ích lớn của đa hình và hợp thành là **kiểm thử thành phần điều phối mà không cần mọi phụ thuộc thật**.

### Test với transport giả

```python
def test_notification_uses_format_and_transport() -> None:
    memory = MemoryTransport()
    service = NotificationService(PlainFormatter(), memory)

    service.notify("Lan", "user-42", "Giao hàng thành công")

    assert memory.messages == [
        ("user-42", "Xin chào Lan: Giao hàng thành công")
    ]
```

Các class `MemoryTransport`, `PlainFormatter` và `NotificationService` đã được định nghĩa ở mục 7 và 9.

Test không cần gửi mạng thật nhưng vẫn kiểm tra **luồng dữ liệu qua giao diện**.

### Test bất biến của Account

```python
def test_account_invariant() -> None:
    account = Account(200)
    account.withdraw(150)
    assert account.balance_minor == 50

    try:
        account.withdraw(100)
    except ValueError:
        pass
    else:
        raise AssertionError("Phải từ chối rút vượt số dư")

    assert account.balance_minor == 50
```

Bộ test này xác nhận một số hành vi quan trọng: cập nhật thành công, từ chối thấu chi và **giữ trạng thái khi lỗi**.

### Contract tests cho nhiều implementation

Nếu có nhiều `DiscountPolicy`, một bộ test chung có thể kiểm tra:

\[
0\le \operatorname{discount}(subtotal)\le subtotal
\quad\text{với }subtotal\ge0.
\]

Ví dụ:

```python
def check_discount_contract(policy, subtotals: list[int]) -> None:
    for subtotal in subtotals:
        result = policy.discount_minor(subtotal)
        assert type(result) is int
        assert 0 <= result <= subtotal


check_discount_contract(NoDiscount(), [0, 100, 1000])
check_discount_contract(FixedDiscount(150), [0, 100, 1000])
```

Đây là một bộ **test ví dụ hữu hạn**, không chứng minh mọi số nguyên không âm. Có thể mở rộng bằng property-based testing và lập luận về điều kiện biên.

### Không dùng mock để “chứng minh” hạ tầng thật luôn hoạt động

Một mock database có thể cho `save` thành công tức thì, trong khi database thật có transaction, khóa, mất kết nối, giới hạn payload và lỗi uniqueness. Vì vậy cần phân biệt:

1. **Unit test/contract test:** kiểm tra phần mềm ở ranh giới giao diện.
2. **Integration test:** kiểm tra implementation với database, hệ thống tệp hoặc API thật hay môi trường mô phỏng sát hợp đồng.
3. **End-to-end test:** kiểm tra nghiệp vụ từ đầu vào tới kết quả trên toàn tuyến.

Khả năng **thay thế trong test** là lợi ích của hợp thành, nhưng tính đúng của toàn hệ thống còn phụ thuộc **hợp đồng giữa các thành phần và môi trường thực thi**.

## 18. Case study: xử lý đơn hàng bằng những thành phần thay thế được

Ta xây một ứng dụng đơn giản cần:

1. Nhận các dòng hàng hợp lệ.
2. Tính tổng bằng một chính sách giảm giá.
3. Lưu kết quả đơn hàng.
4. Gửi thông báo sau khi lưu thành công.

Ba nhu cầu độc lập là **pricing**, **persistence** và **notification**.

### Sơ đồ phụ thuộc

```mermaid
flowchart TB
    Client["API / UI"] --> Service["OrderApplicationService"]
    Service --> Calc["CheckoutCalculator"]
    Calc --> Policy["DiscountPolicy"]
    Service --> Repo["OrderRepository"]
    Service --> Notifier["NotificationService"]
    Notifier --> Formatter["Formatter"]
    Notifier --> Transport["Transport"]
    Policy -.-> P1["NoDiscount"]
    Policy -.-> P2["FixedDiscount"]
    Repo -.-> R1["MemoryOrderRepository"]
    Repo -.-> R2["SQL OrderRepository"]
    Transport -.-> T1["ConsoleTransport"]
    Transport -.-> T2["EmailTransport"]
```

Nét đứt thể hiện các **implementation có thể được chọn** cho một ranh giới trừu tượng; sơ đồ không hàm ý lớp giao diện chủ động tạo mọi implementation.

### Một ví dụ điều phối

```python
from typing import Protocol


class OrderRepository(Protocol):
    def save(self, order_id: str, total_minor: int) -> None: ...


class MemoryOrderRepository:
    def __init__(self) -> None:
        self.orders: dict[str, int] = {}

    def save(self, order_id: str, total_minor: int) -> None:
        self.orders[order_id] = total_minor


class OrderApplicationService:
    def __init__(
        self,
        calculator: CheckoutCalculator,
        repository: OrderRepository,
        notifier: NotificationService,
    ) -> None:
        self._calculator = calculator
        self._repository = repository
        self._notifier = notifier

    def place(
        self, order_id: str, lines: list[OrderLine], recipient: str
    ) -> int:
        if not order_id or not recipient:
            raise ValueError("Mã đơn và người nhận phải có")

        total = self._calculator.total_minor(lines)
        self._repository.save(order_id, total)
        self._notifier.notify(
            "Khách hàng", recipient, f"Đơn {order_id}: {total}"
        )
        return total


repo = MemoryOrderRepository()
notifier = NotificationService(PlainFormatter(), ConsoleTransport())
app = OrderApplicationService(
    CheckoutCalculator(FixedDiscount(100)), repo, notifier
)
print(app.place("OD-1", [OrderLine(500, 3)], "terminal"))
# In thông báo rồi trả tổng 1400.
```

Đoạn mã dùng lại `OrderLine`, `CheckoutCalculator` và các class thông báo đã giới thiệu trước đó. Nó là **mô hình minh họa**, không phải luồng xử lý đơn hàng sản xuất đầy đủ.

### Điều nào được đóng gói?

- `CheckoutCalculator` giữ chính sách giảm giá và kiểm tra kết quả.
- `MemoryOrderRepository` giữ cấu trúc map lưu đơn.
- `NotificationService` giữ formatter và transport.
- `OrderApplicationService` chỉ biết **giao diện** mà nó cần để điều phối.

### Chỗ nào sử dụng đa hình?

- `DiscountPolicy` có `NoDiscount` hoặc `FixedDiscount`.
- `OrderRepository` có thể dùng map trong RAM hoặc một triển khai SQL.
- `Transport` có thể in console hoặc gửi qua dịch vụ ngoài.

### Chỗ nào sử dụng hợp thành?

`OrderApplicationService` **được cấu thành** từ calculator, repository và notifier. `NotificationService` lại có formatter và transport. Không cần tạo lớp `SQLFixedDiscountEmailOrderService` để kết hợp ba lựa chọn.

### Một vấn đề quan trọng: lỗi sau khi lưu

Giả sử `repository.save` thành công nhưng `notifier.notify` ném lỗi mạng. Đơn hàng có thể đã lưu, nhưng người gọi nhận lỗi từ `place`. Nếu họ **gọi lại** thao tác, hệ thống có thể lưu lại hoặc gửi trùng thông báo tùy cài đặt.

Đây là **partial failure**. Đóng gói, đa hình và hợp thành giúp chia ranh giới, nhưng **không tự tạo giao dịch xuyên database và mạng**.

Một thiết kế sản xuất cần xác định:

- Trạng thái trả về của `place` khi lưu thành công nhưng thông báo lỗi.
- `order_id` có được dùng như khóa chống lặp/idempotency hay không.
- Có dùng **transactional outbox** để ghi đơn và sự kiện thông báo trong cùng giao dịch database rồi gửi bất đồng bộ không.
- Có cần giao lại thông điệp, deduplication, giám sát lỗi và xử lý sự kiện nhiều lần không.

Đây là liên kết quan trọng giữa thiết kế hướng đối tượng và **tính đúng trong hệ thống phân tán**.

## 19. Hiệu năng: các ranh giới đối tượng có chi phí

Đóng gói và đa hình có thể giúp thay implementation, nhưng không có nghĩa mọi cài đặt đều có hiệu năng ngang nhau.

### Chi phí của lời gọi và đối tượng

Một lời gọi phương thức thông qua giao diện có thể có overhead dispatch tùy ngôn ngữ, runtime và bộ tối ưu. Thêm nhiều đối tượng có thể tạo chi phí:

- Cấp phát và thu hồi bộ nhớ.
- Object header, tham chiếu và metadata.
- Truy cập phân tán qua nhiều đối tượng, gây cache miss.
- Thêm lớp ủy quyền và xử lý ngoại lệ.

Trong nhiều ứng dụng, các khoản này nhỏ hơn rất nhiều chi phí database hoặc mạng. Nhưng trong vòng lặp xử lý hàng trăm triệu phần tử, **layout dữ liệu và vector hóa** có thể quan trọng hơn lợi ích của một hệ phân cấp đối tượng dày.

### Big O vẫn chưa đủ

Giả sử hai implementation `OrderRepository` cùng có phương thức `save`:

- Bản A ghi vào một `dict` trong RAM, thời gian tra cứu theo kỳ vọng thường `O(1)`.
- Bản B ghi vào database qua mạng, mỗi thao tác có độ trễ kết nối, transaction, chỉ mục và I/O.

Hai nơi gọi có cùng một dòng mã, nhưng **thời gian thực và bảo đảm bền vững** khác nhau. Vì vậy, trước khi thay một implementation cần so:

1. Kết quả và quy tắc lỗi.
2. Độ bền, nhất quán và đồng thời.
3. Số request, tổng byte, độ trễ, thông lượng.
4. RAM, CPU và chi phí vận hành.

### Khi hợp thành quá chi tiết

Một thiết kế chia một phép tính trong bộ nhớ thành hàng chục class trung gian rồi gọi qua nhiều lớp ủy quyền có thể khó profiling và giảm locality. Với xử lý dữ liệu khối lớn, có thể dùng **mảng dày đặc, hàm vector hoặc xử lý theo batch** bên trong một module, trong khi vẫn công bố một giao diện OOP gọn.

Không có mâu thuẫn: **giao diện hướng đối tượng không buộc cài đặt nội bộ phải tạo một object cho từng phần tử**.

### Không thay đổi kết quả để lấy tốc độ

Gộp thông báo theo batch có thể giảm round trip nhưng đổi thời gian và thứ tự gửi. Cache kết quả có thể giảm truy vấn nhưng tạo dữ liệu cũ. Chuyển từ cộng tuần tự sang song song với số thực có thể đổi sai số làm tròn.

Tối ưu nằm **sau ranh giới giao diện** vẫn phải giữ đúng **hợp đồng hành vi và phi chức năng** mà người dùng được phép kỳ vọng.

## 20. Đồng thời, quyền sở hữu và bất biến trong đối tượng

Một đối tượng có bất biến đúng khi các phương thức được gọi **tuần tự** chưa chắc an toàn khi nhiều luồng cùng gọi.

Xét `Account.withdraw` ở mục 3. Hai luồng cùng đọc số dư ban đầu 100 và cùng cố rút 80:

```text
Số dư ban đầu = 100

Luồng A: kiểm tra 80 <= 100  -> đúng
Luồng B: kiểm tra 80 <= 100  -> đúng
Luồng A: cập nhật balance = 100 - 80
Luồng B: cập nhật balance = ... theo lịch thực thi
```

Nếu việc kiểm tra và cập nhật không phải một thao tác nguyên tử theo cơ chế đồng bộ phù hợp, hai yêu cầu có thể cùng được chấp nhận trong khi bất biến nghiệp vụ “không cho rút vượt số dư tổng” bị phá. Kết quả cụ thể phụ thuộc cách thực thi, nhưng **vấn đề là thao tác tổ hợp không được đồng bộ**.

### Encapsulation chưa đủ để bảo đảm thread safety

Giữ `_balance_minor` sau phương thức công khai chỉ giúp các bên gọi đúng giao diện **không tùy ý sửa trường**. Nó không tự làm chuỗi:

```text
đọc số dư -> kiểm tra -> trừ -> ghi số dư
```

trở thành nguyên tử.

Trong hệ một tiến trình, có thể dùng **lock** bao toàn bộ giao dịch kiểm tra/cập nhật. Trong cơ sở dữ liệu, có thể dùng transaction với cơ chế khóa/phiên bản và mức cô lập thích hợp. Nếu tài khoản nằm trên nhiều dịch vụ, vấn đề còn có thể đòi cơ chế nhất quán phân tán.

**Không nên dựa vào GIL của một phiên bản Python** để suy rằng bất kỳ bất biến nhiều bước nào cũng được bảo vệ, vì các thao tác có thể xen kẽ và ngữ nghĩa các runtime/phiên bản khác nhau.

### Ownership và aliasing khi hợp thành

Nếu đối tượng `NotificationService` nhận `transport` từ bên ngoài rồi giữ tham chiếu, bên ngoài có thể tiếp tục sử dụng hoặc thay đổi trạng thái của transport. Ví dụ một transport giữ connection hoặc cờ `closed`; nếu nơi khác đóng connection, lần gọi `notify` có thể thất bại.

Hợp đồng phải trả lời:

- Thành phần được **sở hữu độc quyền** hay có thể chia sẻ?
- Ai có trách nhiệm **đóng kết nối/giải phóng tài nguyên**?
- Có thể thay strategy trong lúc đang xử lý request không?
- Đối tượng có **thread-safe** hoặc **async-safe** không?

Trong ngôn ngữ có hệ thống kiểu sở hữu như Rust, một số ràng buộc chia sẻ và thay đổi có thể được kiểm tra tĩnh. Trong Python và nhiều thiết kế Java/JavaScript, kỷ luật sử dụng, đồng bộ và tài liệu API vẫn có vai trò quan trọng.

### Đóng gói và immutable object

Một cách giảm rủi ro là dùng **giá trị bất biến** cho những đối tượng mô tả dữ liệu và tạo trạng thái mới khi cập nhật:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class ImmutableBalance:
    amount_minor: int

    def __post_init__(self) -> None:
        if type(self.amount_minor) is not int or self.amount_minor < 0:
            raise ValueError("Số dư không hợp lệ")

    def deposit(self, amount_minor: int) -> "ImmutableBalance":
        if type(amount_minor) is not int or amount_minor < 0:
            raise ValueError("Số tiền không hợp lệ")
        return ImmutableBalance(self.amount_minor + amount_minor)


old = ImmutableBalance(100)
new = old.deposit(50)
print(old.amount_minor)  # 100
print(new.amount_minor)  # 150
```

Trong ví dụ, `old` không bị sửa tại chỗ. Nhưng một ứng dụng cập nhật **biến chung** trỏ tới giá trị bất biến vẫn phải phối hợp nếu nhiều luồng cùng ghi biến ấy. *Immutable data* giúp một lớp vấn đề dễ suy luận hơn; nó không tự giải quyết race condition khi cập nhật trạng thái chia sẻ.

## 21. Cách nhận biết một ranh giới đối tượng có ích

Một thiết kế hay thường phát triển từ **các thay đổi có khả năng xảy ra** chứ không phải từ danh sách “pattern phải dùng”.

Giả sử đang thiết kế ứng dụng đặt vé. Hãy hỏi:

1. **Bất biến nào phải được bảo vệ?** Ví dụ số ghế đã bán không vượt sức chứa.
2. **Quy tắc nào thường thay đổi?** Giá theo mùa, ưu đãi, hoàn tiền, tính phí.
3. **Dịch vụ nào có thể thay?** Email, SMS, ví điện tử, database.
4. **Thành phần nào thường được kết hợp?** Chính sách giá + kênh thanh toán + cách gửi vé.
5. **Kết quả và lỗi nào là hợp đồng?** Thanh toán thành công, hết chỗ, timeout không rõ trạng thái.

Từ đó:

| Nhu cầu | Công cụ OOP đáng cân nhắc | Lý do |
| --- | --- | --- |
| Giữ số ghế bán không vượt sức chứa | **Đóng gói** trạng thái và kiểm tra trên thao tác đặt chỗ | Tập trung bảo vệ bất biến |
| Nhiều quy tắc hoàn tiền | **Đa hình** qua `RefundPolicy` | Không buộc nơi gọi biết mọi nhánh |
| Phối hợp đặt chỗ, thanh toán, gửi vé | **Hợp thành** dịch vụ ứng dụng từ các giao diện | Lắp ghép và thay thế hạ tầng |
| Thêm khả năng ghi log quanh gửi thông báo | **Decorator** nếu giữ hợp đồng | Bọc hành vi mà không sửa nguồn chính |
| Dùng SDK nhà cung cấp có tên hàm khác | **Adapter** | Tách phụ thuộc SDK khỏi nghiệp vụ |
| Dùng chung một thuật toán không có trạng thái | **Hàm thuần túy** | Tránh tạo đối tượng không cần thiết |

### Không ép các đặc tính độc lập vào cây kế thừa

Một vé có thể có loại `Regular` hoặc `VIP`, đồng thời có kênh thanh toán `Card` hoặc `BankTransfer`. Nếu hai chiều độc lập, một cây lớp chứa `VipCardTicket`, `VipBankTicket`, `RegularCardTicket`... sẽ khó mở rộng khi thêm phương thức thanh toán mới.

Mô hình phù hợp hơn có thể là một **Ticket** có chính sách giá và thanh toán tách biệt. Tuy nhiên nếu các loại vé thực sự có **bất biến riêng** không thể biểu đạt gọn bằng một policy, một phân cấp kiểu phù hợp vẫn có chỗ đứng.

### Khi lớp hiện tại quá lớn

Dấu hiệu một “God Object”:

- Một class vừa tính tiền, vừa tạo giao diện, vừa đọc file, vừa SQL, vừa gửi HTTP.
- Mỗi thay đổi về nhà cung cấp email khiến phải sửa logic giá.
- Test một hàm tính tiền cần khởi động database và mạng.
- Các thuộc tính nội bộ bị nhiều module sửa trực tiếp.

Hướng cải thiện là **tách những trách nhiệm có lý do thay đổi độc lập**, nhưng không cần chia tới mức mỗi dòng thành một class.

## 22. Quy trình thiết kế: từ đặc tả đến kiểm thử

Một quy trình thực dụng cho các bài toán OOP:

```mermaid
flowchart TD
    A["Xác định hành vi và bất biến"] --> B["Chọn đối tượng chịu trách nhiệm"]
    B --> C["Công bố giao diện tối thiểu"]
    C --> D{"Có nhiều cách thực hiện phù hợp?"}
    D -- "Có" --> E["Tạo trừu tượng đa hình"]
    D -- "Chưa" --> F["Dùng cài đặt đơn giản"]
    E --> G["Hợp thành vào đối tượng điều phối"]
    F --> G
    G --> H["Viết contract tests và kiểm tra lỗi"]
    H --> I["Đo hiệu năng và kiểm thử tích hợp"]
    I --> J{"Còn vi phạm hợp đồng?"}
    J -- "Có" --> B
    J -- "Không" --> K["Triển khai và duy trì"]
```

### Bước 1 — Viết quy tắc trước tên class

Ví dụ đối với giỏ hàng:

- Mỗi dòng có giá và số lượng hợp lệ.
- Tổng tiền là tổng của giá nhân số lượng.
- Không cho chính sách giảm giá làm tổng âm.
- Thêm/xóa hàng phải giữ dữ liệu nhất quán.

Các quy tắc ấy là **hợp đồng**, chưa cần chọn kế thừa hay hợp thành.

### Bước 2 — Đặt trách nhiệm nơi có thông tin cần thiết

`OrderLine` chịu trách nhiệm giữ bất biến giá/số lượng của chính dòng ấy. `CheckoutCalculator` chịu trách nhiệm tính tổng theo các dòng và policy. `OrderRepository` chịu trách nhiệm lưu trạng thái, không để UI viết SQL.

Đây là một cách giảm coupling: mỗi phần cần biết **ít chi tiết nhất để thực hiện công việc của nó**.

### Bước 3 — Công bố giao diện nhỏ nhưng đủ nghĩa

Đừng chỉ viết `save(order)` rồi bỏ ngỏ mọi thứ nếu hệ thống phụ thuộc vào bảo đảm giao dịch. Tài liệu nên nêu:

- Thành công nghĩa là gì?
- Nếu ID trùng thì sao?
- Khi lỗi có thay trạng thái một phần không?
- Có thể gọi đồng thời không?
- Giao diện dùng kiểu dữ liệu và đơn vị nào?

### Bước 4 — Chọn cơ chế mở rộng

- **Không cần thay hành vi:** hàm hoặc class đơn giản thường đủ.
- **Nhiều thuật toán thay thế:** Strategy hoặc interface đa hình.
- **Thành phần độc lập cùng phối hợp:** composition.
- **Quan hệ “is-a” ổn định và hợp đồng chặt:** có thể dùng interface hoặc kế thừa.
- **Chỉ cần chuyển đổi API thư viện:** Adapter.
- **Thêm hành vi quanh thao tác:** Decorator khi bảo đảm không bị phá.

### Bước 5 — Viết test từ người dùng giao diện

Kiểm tra đầu vào hợp lệ, sai, rỗng, giá trị biên, thứ tự thao tác và bất biến sau khi lỗi. Với nhiều implementation của cùng interface, tái sử dụng **bộ test hợp đồng**.

### Bước 6 — Đo trên workload có thật

Nếu có hàng triệu object, đo RAM, số cấp phát và cache. Nếu có API mạng, đo round trip, retry và độ trễ đuôi. Nếu có nhiều luồng, đo tính đúng đồng thời và tranh chấp.

**Không lấy cảm giác “thiết kế đẹp” làm bằng chứng hiệu năng hoặc tính đúng.**

## 23. Những nhầm lẫn thường gặp

### “Đóng gói nghĩa là đặt mọi trường thành private”

Không. Đóng gói quan trọng ở việc **bảo vệ bất biến và che giấu chi tiết không cam kết**. Một đối tượng dữ liệu bất biến có thể công bố những trường đọc được mà vẫn thiết kế tốt.

### “Có getter và setter là đã đóng gói”

Không. Một setter cho phép gán số dư âm hoặc một getter trả nguyên danh sách mutable có thể để bên ngoài phá bất biến.

### “Dấu gạch dưới trong Python có tác dụng bảo mật”

Không. Nó chủ yếu là quy ước API; bảo mật dữ liệu cần cơ chế quyền và giới hạn ở tầng thích hợp.

### “Đa hình luôn có nghĩa phải kế thừa một lớp cha”

Không. Có thể dùng interface, Protocol, duck typing, generic hoặc các cơ chế overload/trait khác tùy loại đa hình đang xét.

### “Có cùng tên hàm là thay thế được”

Không. Cùng `withdraw` hoặc `send` nhưng khác hậu điều kiện, lỗi, độ bền hoặc thứ tự có thể vi phạm LSP.

### “Kế thừa dùng lại mã luôn tốt hơn hợp thành”

Không. Kế thừa có thể trói lớp con vào giả định về lớp cha. Hợp thành thường phù hợp hơn nếu chỉ cần **sử dụng một năng lực** và muốn thay độc lập.

### “Hợp thành lúc nào cũng tốt hơn kế thừa”

Không. Một phân cấp kiểu có hợp đồng ổn định hoặc framework yêu cầu lớp cơ sở có thể hưởng lợi từ kế thừa. Cần xét ý nghĩa và chi phí của cả hai phương án.

### “Hợp thành nghĩa là thành phần phải sống/chết cùng đối tượng chứa”

Từ “composition” được dùng rộng trong thiết kế phần mềm; trong UML có nghĩa sở hữu vòng đời mạnh hơn. Một class giữ tham chiếu được truyền từ ngoài **không tự có quyền sở hữu độc quyền**.

### “Dùng Strategy là loại bỏ tất cả `if`”

Không. Quyết định **chọn strategy nào** vẫn cần logic cấu hình hoặc quy tắc nghiệp vụ. Strategy giúp tập trung logic thuật toán thay thế, không xóa nhu cầu ra quyết định.

### “Có interface là có kiểm chứng đúng hành vi”

Không. `Protocol` và `interface` thường chỉ kiểm tra cấu trúc/chữ ký. Cần hợp đồng, test và có thể chứng minh để bảo đảm quy tắc nghiệp vụ.

### “Mock chạy tốt nghĩa là kết nối thật chắc chắn tốt”

Không. Database và mạng có timeout, transaction, lỗi từng phần, độ trễ và retry; cần kiểm thử tích hợp.

### “Một lời gọi sau khi lưu thất bại nghĩa là mọi bước đã rollback”

Không. Nếu lưu đơn thành công rồi gửi thông báo lỗi, hai tác dụng phụ không được tự động đưa vào một giao dịch nguyên tử. Phải thiết kế cách hồi phục và chống lặp.

### “Nhiều class hơn là kiến trúc tốt hơn”

Không. Tách quá nhỏ có thể làm tăng coupling, chi phí đọc hiểu, số đối tượng và thời gian đi qua các tầng. Hãy đặt ranh giới theo **trách nhiệm và khả năng thay đổi**.

### “Đối tượng bất biến giải quyết mọi lỗi đồng thời”

Không. Bất biến giảm rủi ro sửa chung một object, nhưng **gán lại trạng thái chia sẻ** hoặc phối hợp nhiều tài nguyên vẫn cần cơ chế đồng bộ/giao dịch.

### “Big O giống nhau thì mọi implementation có cùng hiệu năng”

Không. Số object, bố trí bộ nhớ, dispatch, truy vấn database, mạng và GC có thể làm thời gian thực khác xa.

## 24. Bài tập thực hành

Với mỗi bài, hãy trả lời theo ba câu hỏi: **bất biến nào cần giữ, giao diện nào được công bố, và chi tiết nào được phép thay đổi?** Nếu bài có nhiều giải pháp, giải thích lý do chọn và đánh đổi.

**Bài 1 — Đóng gói số dư.** Một đối tượng `Account` có phương thức `set_balance(value)` cho phép đặt mọi số nguyên. Vì sao API này khó bảo vệ bất biến “số dư không âm”? Đề xuất hai thao tác nghiệp vụ thay thế.

**Bài 2 — Phép rút tiền.** Một tài khoản bắt đầu với 1.000 đơn vị nhỏ. Thực hiện `deposit(200)`, `withdraw(500)`, `withdraw(800)`. Theo hợp đồng ở mục 3, trạng thái cuối và kết quả của thao tác cuối là gì?

**Bài 3 — Rò rỉ mutable.** Một lớp `Cart` trả `self._items` từ phương thức `items()`. Người gọi có thể làm gì khiến bất biến về các mặt hàng bị phá? Đề xuất một cách công bố dữ liệu an toàn hơn và nêu chi phí.

**Bài 4 — Private trong Python.** `account._balance_minor = -10` có thể thực hiện được trong Python thông thường dù lớp chỉ dùng tên bắt đầu bằng `_` không? Đây là vấn đề nào về hợp đồng API và bảo mật?

**Bài 5 — Is-a và has-a.** Với `Car` và `Engine`, nên dùng `Car extends Engine` hay `Car` giữ một `Engine`? Giải thích bằng ý nghĩa miền và khả năng thay thế.

**Bài 6 — Hành vi của đa hình.** `NotificationService` có `transport.send(...)`. Khi truyền `ConsoleTransport` và `MemoryTransport`, lời gọi nào giữ nguyên và kết quả quan sát được khác nhau thế nào?

**Bài 7 — Ba dạng đa hình.** Phân loại từng trường hợp: (a) `last(list[T]) -> T`; (b) `Greeter` có hai implementation cùng `greet`; (c) `2 + 3` và `"a" + "b"` dùng `+` với kiểu khác nhau.

**Bài 8 — LSP và phí ẩn.** Một `Account.withdraw(amount)` cam kết trừ đúng `amount` khi thành công. Lớp con tự trừ thêm 5% phí. Tại sao cùng chữ ký không đủ để xem lớp con thay thế hợp lệ? Có cách nào thiết kế phí minh bạch không?

**Bài 9 — Square/Rectangle.** Vì sao một `Square` mutable ép chiều rộng bằng chiều cao có thể không thay thế đúng `Rectangle` mutable mà `set_width` chỉ được đổi chiều rộng? Đề xuất một giao diện chung ít xung đột.

**Bài 10 — Hợp thành theo ba chiều.** Có 4 formatter, 3 transport và 2 retry policy. Nếu tạo class cho mọi tổ hợp, số trường hợp là bao nhiêu? Hợp thành giảm nhu cầu tạo class tổ hợp như thế nào?

**Bài 11 — Strategy.** `CheckoutCalculator` nhận `FixedDiscount(500)`, với hai dòng hàng `(1000,2)` và `(600,1)`. Tính tổng trước giảm, số giảm và tổng cuối theo mã ở mục 14. Nếu policy sai trả mức giảm âm thì điều gì xảy ra?

**Bài 12 — Decorator.** Một `LoggingTransport` ghi log rồi gọi `inner.send`. Điều kiện nào cần giữ để nó có thể thay `Transport`? Một ví dụ tác dụng phụ log có thể làm thay đổi hợp đồng là gì?

**Bài 13 — Adapter.** Thư viện cũ chỉ có `deliver(address,content)`, trong khi ứng dụng gọi `send(destination,body)`. Adapter nên làm gì? Vì sao đôi khi chỉ đổi tên phương thức chưa đủ?

**Bài 14 — Dependency Inversion.** Một `OrderService` khởi tạo trực tiếp `SQLiteOrderRepository` bên trong constructor. Điều gì làm unit test và thay database khó hơn? Đề xuất giao diện nhỏ và vị trí chọn implementation.

**Bài 15 — Interface Segregation.** Một interface `Storage` có 40 phương thức nhưng component chỉ cần `save(order)`. Nên thay đổi thế nào để test double gọn hơn và giảm coupling? Có cần giao diện riêng cho mọi hàm không?

**Bài 16 — Kiểm thử bất biến.** Đề xuất tối thiểu năm tình huống kiểm thử chung cho `Account`: khởi tạo, gửi tiền, rút tiền, đầu vào sai, thao tác sau lỗi.

**Bài 17 — Lỗi từng phần.** Ứng dụng lưu đơn hàng vào SQL thành công rồi gửi email thất bại. Nếu client retry nguyên tác vụ, có nguy cơ gì? Đề xuất ít nhất hai cơ chế/qui tắc để giảm rủi ro.

**Bài 18 — Đồng thời.** Hai luồng cùng rút 80 từ số dư 100 trong một đối tượng `Account`. Vì sao việc giữ số dư trong một trường `_private` chưa đủ? Nêu một cơ chế bảo đảm tính nguyên tử ở một tiến trình và một hướng kiểm soát ở database.

**Bài 19 — Ownership.** Một `NotificationService` nhận transport từ ngoài; nơi khác sau đó đóng connection của transport. Lỗi phát sinh thuộc về ai? Hợp đồng nào cần công bố để giảm tình trạng này?

**Bài 20 — OOP và dữ liệu lớn.** Một thuật toán tính trung bình hàng trăm triệu số. Thiết kế nào có thể hợp lý hơn: tạo một object cho từng số rồi gọi `value()` đa hình, hay xử lý mảng số dày đặc trong một hàm? Giải thích cân bằng giữa giao diện trừu tượng và hiệu năng.

**Bài 21 — Phân biệt mở rộng với sửa lỗi.** Nếu một lớp `DiscountPolicy` mới có cùng chữ ký nhưng có thể trả số tiền giảm lớn hơn subtotal, điều gì phải được kiểm tra? Khi nào lỗi này bị phát hiện bằng type checker, contract test hoặc kiểm tra runtime?

**Bài 22 — Thiết kế hệ thống.** Một hệ thống đặt vé cần nhiều chính sách hoàn tiền, nhiều nhà cung cấp thanh toán và phải giữ số ghế không âm. Hãy phác họa đối tượng/giao diện sử dụng đóng gói, đa hình và hợp thành; nêu một yêu cầu về giao dịch hoặc idempotency còn phải giải quyết.

**Bài 23 — Kế thừa hay hàm thường?** Có một phép đổi nhiệt độ Celsius sang Fahrenheit không mang trạng thái, không có nhiều chiến lược và không phụ thuộc hạ tầng. Có cần tạo lớp `TemperatureConverterStrategyFactory` không? Giải thích.

**Bài 24 — Trường hợp biên.** Một class có `get_items()` trả tuple các đối tượng `OrderLineMutable`. Người gọi không thể xóa phần tử khỏi tuple. Có thể kết luận toàn bộ giỏ hàng đã bất biến không? Vì sao?

**Bài 25 — Thiết kế test.** Một transport giả thu thập thông điệp vào RAM làm test qua interface thành công. Có được kết luận transport email thật sẽ gửi đúng một lần và đúng thứ tự khi có lỗi mạng không? Cần thêm những loại phép thử nào?

### Gợi ý thực hành nâng cao

Để tự kiểm tra hiểu biết, thử viết **hai implementation cùng một giao diện** rồi chạy cùng tập test:

1. `MemoryTransport` lưu thông điệp trong list.
2. `FileTransport` ghi thông điệp vào tệp UTF-8.

Đặc tả công khai `send` phải nói rõ: thành công nghĩa là gì, thứ tự thông điệp, xử lý ký tự xuống dòng, quy tắc lỗi tệp, quyền sở hữu handle và liệu có hỗ trợ đồng thời hay không. Không nên coi hai implementation tương thích hoàn toàn nếu một bản chỉ lưu trong bộ nhớ tạm còn bản kia cam kết dữ liệu bền vững.

Một bài nâng cao khác là thêm `PercentageDiscount` cho `DiscountPolicy`. Hãy quy định **tỷ lệ hợp lệ, cách làm tròn đến đơn vị nhỏ nhất và biên của mức giảm** trước khi viết mã. Nếu không, hai implementation khác nhau có thể cho kết quả khác một đơn vị tiền dù cùng ý tưởng “giảm 10%”.

## 25. Đáp án và giải thích bài tập

### Bài 1 — Bảo vệ bất biến thay cho setter tùy ý

Nếu `set_balance` nhận mọi số nguyên, mã bên ngoài có thể gán số dư âm và bỏ qua quy tắc nghiệp vụ. Nên công bố `deposit(amount)` và `withdraw(amount)` với kiểm tra đầu vào, số dư và hành vi khi lỗi. Nếu nghiệp vụ cần điều chỉnh số dư bởi người quản trị, có thể định nghĩa một thao tác riêng có **quyền hạn, lý do và nhật ký kiểm toán**.

### Bài 2 — Trạng thái sau lỗi

Ban đầu 1.000. Gửi 200 thành 1.200; rút 500 còn 700. Lần rút 800 bị từ chối bằng `ValueError` vì vượt số dư. Theo implementation đã cho, trạng thái giữ nguyên **700**.

### Bài 3 — Rò rỉ mutable và snapshot

Người gọi có thể `cart.items().clear()`, `append` hoặc sửa trực tiếp phần tử nếu nhận list nội bộ. Một cách giảm rủi ro là trả `tuple(self._items)` đối với phần tử bất biến. Việc tạo tuple tốn `O(n)` thời gian và bộ nhớ để sao chép các tham chiếu. Nếu phần tử bên trong mutable, cần thêm chính sách quyền sở hữu hoặc sao chép phù hợp.

### Bài 4 — Ý nghĩa của `_private`

Trong Python thông thường, gán `account._balance_minor = -10` là có thể nếu class chỉ dùng tên `_balance_minor`. Đây là thao tác **vi phạm ranh giới API theo quy ước**, không phải vượt qua một lớp bảo mật của Python. Muốn bảo vệ tài sản thật, cần xác thực, phân quyền, giao dịch và các ràng buộc ở tầng phù hợp.

### Bài 5 — Xe và động cơ

`Car` **có/sử dụng** `Engine`, không phải một loại động cơ. Dùng hợp thành giúp thay engine mà không làm `Car` bị coi như `Engine` trong những ngữ cảnh không có nghĩa. `Car` chỉ nên công bố thao tác điều khiển phù hợp.

### Bài 6 — Một lời gọi, nhiều implementation

`NotificationService` vẫn gọi `self._transport.send(destination,body)`. Với `ConsoleTransport`, chương trình in thông điệp. Với `MemoryTransport`, chương trình thêm cặp `(destination,body)` vào list để kiểm tra. Ngữ nghĩa chi tiết từng transport khác nhau nhưng **giao diện lời gọi** không đổi.

### Bài 7 — Các loại đa hình

- (a) `last(list[T]) -> T`: **parametric polymorphism**.
- (b) `Greeter` với nhiều implementation: **subtype/interface polymorphism**.
- (c) Toán tử `+` cho số và chuỗi: **ad-hoc polymorphism** theo cách mô tả chung.

Trong từng ngôn ngữ, overload/dispatch có quy tắc cụ thể; không đồng nhất ba cơ chế.

### Bài 8 — Phí ẩn phá hợp đồng

Lớp con trừ thêm phí làm `balance_new != balance_old - amount` dù số tiền đủ, nên vi phạm hậu điều kiện. Có thể thiết kế một `FeePolicy` công khai và công bố `total_debit = amount + fee`, hoặc tạo API rút tiền mới phản ánh phí và cách tính. Phải bảo đảm người gọi chấp nhận hợp đồng mới; không được tự coi đây là thay đổi nội bộ.

### Bài 9 — Hình vuông mutable và LSP

`Rectangle.set_width` trong hợp đồng ban đầu chỉ thay chiều rộng. `Square` cần giữ hai cạnh bằng nhau nên nếu nó đổi cả chiều cao, hành vi quan sát được khác. Một giải pháp là giao diện `Shape` chỉ công bố `area` hoặc các giá trị hình học bất biến; cũng có thể tách các thao tác chỉnh sửa vào những interface phù hợp với từng loại hình.

### Bài 10 — Số tổ hợp

Số tổ hợp là `4\times3\times2=24`. Hợp thành cho phép tạo **4 formatter + 3 transport + 2 retry policy** rồi cấu hình các lựa chọn khi cần, thay vì tạo 24 lớp chỉ đại diện cho tổ hợp. Cần vẫn kiểm tra khả năng tương thích giữa chiến lược, nhất là retry.

### Bài 11 — Tính giảm giá và chặn policy sai

Tổng trước giảm:

\[
1000\times2+600\times1=2600.
\]

`FixedDiscount(500)` trả `min(500,2600)=500`. Tổng cuối **2.100** đơn vị nhỏ. Nếu policy trả mức giảm âm, `CheckoutCalculator` ném `ValueError` trước khi trả tổng, nhờ điều kiện `0 <= discount <= subtotal`.

### Bài 12 — Decorator và sự tương thích

`LoggingTransport` phải giữ chữ ký `send`, bảo đảm kết quả, quy tắc lỗi và tác dụng phụ đã công bố của `Transport`. Log chứa thông tin bí mật, ghi trùng thông báo hoặc ném ngoại lệ khi backend log hỏng làm kết quả gửi thay đổi đều có thể phá hợp đồng.

### Bài 13 — Adapter

`EmailTransportAdapter.send(destination,body)` gọi `LegacyEmailClient.deliver(destination,body)`. Nếu SDK dùng mã lỗi thay ngoại lệ, gọi bất đồng bộ, giới hạn độ dài hoặc chuẩn địa chỉ khác, adapter phải chuyển đổi/kiểm tra đúng các quy tắc ấy; chỉ đổi tên phương thức có thể che giấu sai ngữ nghĩa.

### Bài 14 — Giảm phụ thuộc vào SQLite

Tạo cứng `SQLiteOrderRepository` buộc test phải có môi trường lưu trữ hoặc can thiệp vào chi tiết khởi tạo. Có thể cung cấp giao diện nhỏ `OrderWriter.save(order)`, để `OrderService` nhận implementation qua constructor. Ứng dụng chọn `SQLiteOrderRepository` hoặc `MemoryOrderRepository` ở **composition root** (điểm lắp ghép). Cần so khớp quy tắc trùng khóa, lỗi, transaction và mức bảo đảm lưu thành công.

### Bài 15 — Tách giao diện theo consumer

Thay interface 40 phương thức bằng một `OrderWriter` chỉ yêu cầu `save` cho module này. Test double chỉ cần đáp ứng những thao tác liên quan. Nhưng không cần tạo class giao diện mới cho từng hàm đơn giản; giao diện hữu ích khi giúp giảm coupling và công bố một hợp đồng ổn định.

### Bài 16 — Kiểm thử Account

Có thể kiểm tra:

1. `Account()` bắt đầu từ 0, `Account(100)` có số dư 100.
2. `Account(-1)` báo `ValueError`.
3. `deposit(50)` tăng đúng 50.
4. `withdraw(30)` giảm đúng 30 nếu đủ.
5. `withdraw` vượt số dư báo `ValueError` **và không thay số dư**.
6. Truyền chuỗi hoặc Boolean (bị loại bởi `type(value) is int`) báo `TypeError`.
7. Hai chuỗi thao tác có tổng tăng/giảm tương đương phải để lại trạng thái đúng nếu tất cả bước đều hợp lệ.

Không cần đọc `_balance_minor` để kiểm tra nếu `balance_minor` đã là giao diện công khai.

### Bài 17 — Lỗi từng phần và retry

Lưu thành công nhưng gửi email lỗi làm người gọi không biết chắc trạng thái. Retry có thể **tạo bản ghi trùng hoặc gửi email nhiều lần**. Có thể dùng `order_id` làm idempotency key kèm ràng buộc duy nhất, và dùng **transactional outbox** ghi đơn + sự kiện cần gửi trong cùng transaction rồi xử lý gửi lại với deduplication. Mức “chính xác một lần” của **hiệu ứng ngoài** cần phân tích riêng, không thể hứa chỉ bằng retry.

### Bài 18 — Đồng thời

Việc dùng tên `_balance_minor` chỉ giảm truy cập qua API; nó không bảo vệ bước kiểm tra rồi cập nhật khi hai lời gọi xen kẽ. Trong một tiến trình có thể dùng **lock bao toàn bộ thao tác** phù hợp với runtime. Trong SQL, cần giao dịch với khóa hoặc cập nhật có điều kiện/kiểm tra phiên bản, và kiểm tra kết quả theo mức cô lập đã chọn.

### Bài 19 — Quyền sở hữu transport

Lỗi do một thành phần được chia sẻ bị đóng có thể phát sinh trong `notify` dù `NotificationService` không tự đóng nó. Hợp đồng nên quy định **ai tạo, ai đóng, có được chia sẻ không, trạng thái còn dùng được và quy tắc khi lỗi**. Thiết kế có thể nhận một factory/connection pool thay vì giữ connection trực tiếp nếu vòng đời yêu cầu.

### Bài 20 — OOP và xử lý dữ liệu lớn

Một **mảng số dày đặc** và một vòng lặp/vector operation có thể phù hợp hơn việc tạo một object có header và dispatch cho mỗi số. Ứng dụng vẫn có thể công bố một API hướng đối tượng ở tầng ngoài, còn bên trong dùng bố trí dữ liệu và thuật toán tối ưu. Nên đo CPU, RAM, cache và băng thông thay vì suy từ số class.

### Bài 21 — Kiểm tra policy sai

`DiscountPolicy` chỉ có chữ ký `discount_minor(int)->int` không tự diễn đạt `0<=discount<=subtotal`. Type checker phổ thông không bắt chắc vi phạm này. **Contract test** có thể phát hiện trên các dữ liệu đã thử; **runtime guard** trong `CheckoutCalculator` phát hiện mỗi kết quả sai khi lời gọi đó thực thi. Các hệ kiểu ràng buộc hoặc chứng minh hình thức có thể biểu đạt mạnh hơn nếu sử dụng phù hợp.

### Bài 22 — Thiết kế đặt vé

Một phương án:

- `SeatInventory` đóng gói trạng thái số ghế và thao tác `reserve` với bất biến không bán vượt sức chứa.
- `RefundPolicy` có các implementation hoàn tiền khác nhau.
- `PaymentGateway` là giao diện chung của các nhà cung cấp thanh toán.
- `BookingService` hợp thành inventory, policy và payment gateway.

Cần thiết kế **transaction/locking** khi nhiều người cùng đặt ghế, cùng với **idempotency và đối soát** khi gọi thanh toán qua mạng để tránh trừ tiền hoặc giữ ghế trùng.

### Bài 23 — Hàm đơn giản

Một hàm thuần túy chuyển độ C sang °F, với công thức và miền giá trị được mô tả rõ, thường đủ. Tạo nhiều class Strategy/Factory khi không có nhu cầu thay đổi cách tính hoặc nguồn phụ thuộc sẽ làm mã phức tạp mà không thêm khả năng hữu ích.

### Bài 24 — Tuple chứa object mutable

Tuple ngăn thay các vị trí bên ngoài nhưng những phần tử `OrderLineMutable` vẫn có thể bị sửa qua tham chiếu. Vì vậy chưa thể kết luận **trạng thái nội dung** giỏ hàng bất biến. Có thể dùng phần tử bất biến, sao chép hợp lý hoặc hạn chế quyền sửa theo hợp đồng.

### Bài 25 — Mock và hạ tầng thật

Không. Mock chỉ chứng minh việc điều phối gọi đúng giao diện trong những ca test đã tạo. Cần thêm **integration tests** với email transport và lỗi mạng, test retry/idempotency, test giới hạn tải/thứ tự nếu có cam kết và end-to-end tests cho những kịch bản quan trọng. Gửi “đúng một lần” trong hệ phân tán phải được đặc tả ở mức **hiệu ứng quan sát được** và cơ chế tránh lặp.

## 26. Checklist thực hành: đóng gói, đa hình và hợp thành

Khi thiết kế hoặc đánh giá một phần mềm hướng đối tượng, hãy tự kiểm:

1. **Đối tượng mô tả trách nhiệm gì?** Có lẫn dữ liệu và thao tác thuộc các miền không liên quan không?
2. **Bất biến nào phải luôn đúng?** Có cách gọi công khai nào cho phép phá bất biến không?
3. **Đã phân biệt trạng thái và giao diện chưa?** Người dùng có phải biết tên trường nội bộ hay kiểu collection đang dùng không?
4. **Getter có rò rỉ tham chiếu mutable không?** Nếu trả snapshot, đã xét chi phí và mức sao chép chưa?
5. **Hợp đồng mỗi thao tác đã rõ chưa?** Tiền điều kiện, hậu điều kiện, lỗi và tác dụng phụ ra sao?
6. **Kế thừa có thực sự biểu diễn “is-a” không?** Lớp con có giữ hành vi được cam kết của kiểu cơ sở không?
7. **Có đang kế thừa chỉ để dùng lại một vài hàm không?** Hợp thành hoặc hàm helper có đơn giản hơn không?
8. **Những khả năng có thay đổi độc lập không?** Có thể tách formatter/transport/strategy thay vì nhân số lớp tổ hợp không?
9. **Giao diện đa hình có đủ nhỏ không?** Consumer có bị bắt triển khai thao tác không dùng đến không?
10. **Những implementation có thực sự thay thế được không?** Đã so kết quả, lỗi, giới hạn và tác dụng phụ chưa?
11. **Cần loại đa hình nào?** Subtype/interface, parametric generic hay overload theo kiểu?
12. **Có kiểm tra bất biến của kết quả từ strategy không?** Chữ ký phương thức đơn thuần chưa chắc đủ.
13. **Quan hệ sở hữu/lifecycle của các thành phần đã rõ chưa?** Ai tạo, ai đóng, ai được chia sẻ?
14. **Có cần đồng thời không?** Khóa, transaction hoặc atomic operation nào bảo vệ thao tác nhiều bước?
15. **Đã tách tính toán thuần túy khỏi I/O khi phù hợp chưa?** Có thể test logic mà không cần database/mạng thật không?
16. **Có test qua giao diện công khai không?** Test bất biến, lỗi và cùng bộ contract tests trên nhiều implementation?
17. **Test tích hợp có bao phủ hạ tầng thật chưa?** Timeout, lỗi một phần, retry, idempotency và transaction có được xem xét?
18. **Có nguy cơ tạo quá nhiều object hoặc lời gọi nhỏ không?** Đã đo RAM, cache, CPU, mạng và database chưa?
19. **Việc thay implementation có đổi bảo đảm không?** Ví dụ dữ liệu RAM vs SQL, đồng bộ vs async, thứ tự hay độ bền?
20. **Có dùng “pattern” chỉ vì tên gọi không?** Nếu một hàm đơn giản giải quyết được bài toán, có cần lớp trừu tượng phức tạp?

### Bảng phân biệt ba công cụ chính

| Công cụ | Câu hỏi cần trả lời | Ví dụ | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Đóng gói** | Ai được phép thay đổi trạng thái và phải giữ quy tắc nào? | `Account.withdraw` giữ số dư không âm | Setter tùy ý, trả danh sách nội bộ |
| **Đa hình** | Những cách thực hiện nào cùng tuân một hợp đồng? | `Transport.send` với nhiều backend | Chỉ kiểm chữ ký, bỏ qua hành vi lỗi |
| **Hợp thành** | Những khả năng nào nên được lắp ghép độc lập? | `NotificationService` dùng `Formatter` + `Transport` | Tạo quá nhiều lớp nhỏ, không rõ quyền sở hữu |

### Tóm tắt cuối bài

**Đóng gói** giúp đối tượng giữ được các bất biến và tách cách biểu diễn ra khỏi cách sử dụng. **Đa hình** cho phép một phần mềm gọi qua giao diện chung và thay implementation mà không phải viết lại thuật toán điều phối — với điều kiện các implementation giữ đúng **hợp đồng hành vi**. **Hợp thành** giúp tạo hành vi phức tạp bằng các thành phần có thể thay đổi độc lập, hạn chế việc dùng kế thừa chỉ để tái sử dụng mã.

Ba nguyên tắc này không tồn tại riêng lẻ. Một thiết kế hướng đối tượng thực tế cần kết hợp **hợp đồng hàm, hệ thống kiểu, bất biến, kiểm thử, phân tích hiệu năng và xử lý các lỗi I/O/đồng thời**. Khi hiểu đúng ranh giới giữa cái gì được công bố và cái gì có thể thay đổi, ta xây được phần mềm dễ mở rộng mà vẫn giữ **tính đúng, tính nhất quán và khả năng bảo trì** của hệ thống.
