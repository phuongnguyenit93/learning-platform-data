# Quản lý trạng thái dùng chung và giảm phụ thuộc ngầm

Một hàm kiểm tra số lượng tồn kho có thể trả `True` với cùng một mã hàng ở lần gọi đầu, nhưng `False` ở lần gọi thứ hai dù người gọi không truyền đầu vào khác. Một ca kiểm thử chạy riêng lẻ thành công nhưng thất bại khi chạy sau một ca khác. Một dịch vụ ghi đúng đơn hàng khi chỉ có một yêu cầu, nhưng cho phép bán vượt tồn kho khi hai yêu cầu đến đồng thời. Điểm chung là **kết quả của chương trình phụ thuộc vào trạng thái mà chữ ký hàm không cho thấy đầy đủ**.

Hãy xem ví dụ nhỏ:

~~~python
stock = {"P01": 2}

def reserve(product_id: str) -> bool:
    if stock.get(product_id, 0) <= 0:
        return False
    stock[product_id] -= 1
    return True

print(reserve("P01"))  # True
print(reserve("P01"))  # True
print(reserve("P01"))  # False
~~~

Ba lời gọi có cùng đối số `"P01"` nhưng cho kết quả khác nhau vì hàm **đọc và sửa biến trạng thái ở phạm vi module**. Đây có thể là hành vi nghiệp vụ mong muốn, nhưng tác dụng phụ không được biểu diễn rõ trong chữ ký hàm; thêm nữa, đoạn mã không an toàn khi nhiều luồng cùng thực hiện phép kiểm tra và cập nhật mà không có cơ chế đồng bộ phù hợp.

Cốt lõi của bài học **“Quản lý trạng thái dùng chung và giảm phụ thuộc ngầm”** là học cách xác định **trạng thái nào thật sự phải được chia sẻ**, ai sở hữu nó, phạm vi và thời gian sống đến đâu, thay đổi thế nào để giữ bất biến, và làm sao khiến các phụ thuộc của hàm trở nên **nhìn thấy được, thay thế được, kiểm thử được**. Chủ đề thuộc chương **Hàm và mô-đun** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**; kết nối tư duy tính toán, logic, thiết kế thuật toán và mô hình dữ liệu với cách chương trình vận hành qua bộ nhớ, hệ điều hành, mạng và cơ sở dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **trạng thái cục bộ**, **trạng thái đối tượng**, **trạng thái dùng chung** và dữ liệu chỉ-đọc.
2. Giải thích **phụ thuộc tường minh** và **phụ thuộc ngầm**, kể cả biến toàn cục, thời gian hệ thống, môi trường chạy, bộ sinh số ngẫu nhiên, tệp, cache và kết nối ngoài.
3. Nhận diện những dấu hiệu của **độ kết dính cao**, **liên kết chặt** (*tight coupling*), phụ thuộc vào thứ tự lời gọi và rò rỉ trạng thái giữa kiểm thử.
4. Biến một hàm phụ thuộc global state thành hàm nhận trạng thái hoặc dịch vụ thông qua **tham số** hay **dependency injection**.
5. Vận dụng **functional core, imperative shell**, bất biến dữ liệu và API có hợp đồng rõ ràng để cô lập tác dụng phụ.
6. Phát biểu **bất biến trạng thái** và bảo vệ chúng qua nhiều bước đọc–sửa–ghi.
7. Phân biệt trạng thái dùng chung giữa các **hàm**, **đối tượng**, **luồng**, **tiến trình** và **dịch vụ phân tán**.
8. Giải thích nguyên nhân **race condition**, **lost update**, yêu cầu khóa/transaction và các giới hạn của chúng.
9. Xây dựng kiểm thử có thể lặp lại với **fake clock**, **fake repository**, fixture độc lập và kiểm thử đồng thời khi cần.
10. Đánh giá đúng chi phí của việc tránh chia sẻ: sao chép, cấp phát, đồng bộ, truy cập DB, độ trễ mạng và tính nhất quán.

## 2. Trạng thái dùng chung và phụ thuộc ngầm là gì?

### 2.1. Trạng thái (*state*) là thông tin tồn tại giữa các bước

**Trạng thái** là thông tin mà chương trình giữ lại hoặc quan sát và có thể dùng để quyết định hành vi ở thời điểm sau. Ví dụ:

- Số dư còn lại trong tài khoản.
- Các phần tử đang có trong hàng đợi.
- Dữ liệu giỏ hàng của một phiên người dùng.
- Một cờ cấu hình `maintenance_mode`.
- Bộ nhớ đệm chứa kết quả truy vấn trước.
- Con trỏ vị trí đang đọc của một tệp.
- Giá trị của bộ đếm hoặc bộ sinh số ngẫu nhiên.

Không phải mọi trạng thái đều sai. Nhiều chương trình tồn tại để **duy trì và thay đổi trạng thái có kiểm soát**. Vấn đề là trạng thái bị chia sẻ không rõ ràng, vượt quá phạm vi cần thiết, hoặc thiếu quy tắc đồng bộ và kiểm tra bất biến.

### 2.2. “Dùng chung” phụ thuộc phạm vi

Ta gọi một trạng thái là **dùng chung** khi có từ hai chủ thể trở lên có khả năng quan sát hoặc tác động vào cùng trạng thái logic. Chủ thể có thể là hai hàm, hai object, hai luồng, hai yêu cầu HTTP hoặc hai dịch vụ.

| Phạm vi | Ví dụ | Nguy cơ thường gặp |
|---|---|---|
| Lời gọi hàm | Biến `subtotal` bên trong một lời gọi | Thường ít chia sẻ, nhưng có thể chứa tham chiếu tới object chung |
| Đối tượng | Trường `self.balance` | Nhiều phương thức cùng sửa; object bị chia sẻ cho nhiều nơi |
| Mô-đun | `cache = {}` ở cấp file Python | Mọi nơi import module dùng chung object |
| Tiến trình | Cache singleton hoặc registry | Dữ liệu của các yêu cầu cùng worker có thể ảnh hưởng lẫn nhau |
| Nhiều luồng | Counter/list trong cùng bộ nhớ tiến trình | Race condition và tính nhất quán khi cập nhật |
| Nhiều tiến trình | Redis, shared memory, DB | Không thể dùng khóa trong một tiến trình để bảo vệ tất cả |
| Nhiều dịch vụ | Cùng bảng dữ liệu, hàng đợi sự kiện | Giao dịch, retry, phiên bản, nhất quán phân tán |

Chia sẻ **danh tính object trong bộ nhớ** và chia sẻ **một bản ghi logic trong cơ sở dữ liệu** không phải cùng cơ chế. Không thể gửi trực tiếp một tham chiếu Python qua HTTP và mong bên nhận sửa đúng object bộ nhớ ở máy gửi.

### 2.3. Phụ thuộc tường minh và phụ thuộc ngầm

Một hàm có **phụ thuộc tường minh** khi những giá trị hoặc dịch vụ cần thiết được nêu rõ qua tham số, đối tượng cấu hình hoặc hợp đồng đã công bố.

~~~python
def price_after_discount(price: int, rate_percent: int) -> int:
    return price - price * rate_percent // 100
~~~

Đầu ra của hàm trên, với các số nguyên trong miền được chấp nhận và không có phụ thuộc ngoài, được quyết định bởi hai đối số.

Ngược lại:

~~~python
CURRENT_DISCOUNT = 10

def price_after_current_discount(price: int) -> int:
    return price - price * CURRENT_DISCOUNT // 100
~~~

Hàm thứ hai cần thông tin `CURRENT_DISCOUNT` không xuất hiện trong tham số. Nếu giá trị module thay đổi, cùng `price` có thể cho kết quả khác. Đây là **phụ thuộc ngầm**.

**Phụ thuộc ngầm không nhất thiết là biến có thể ghi.** Đọc múi giờ hệ thống, thời gian hiện tại, thư mục làm việc, cấu hình môi trường hoặc kết quả truy vấn mạng cũng tạo phụ thuộc dù hàm không sửa một biến toàn cục nào.

### 2.4. Pure function, deterministic và side effect

Ba khái niệm liên quan nhưng không giống nhau:

- **Hàm thuần** (*pure function*): với cùng đầu vào và cùng ngữ nghĩa, trả cùng kết quả; không tạo tác dụng phụ quan sát được ngoài kết quả trong mô hình xét.
- **Tính xác định** (*determinism*): cùng trạng thái/đầu vào đầy đủ dẫn đến cùng kết quả, dù hàm vẫn có thể sửa trạng thái.
- **Tác dụng phụ** (*side effect*): thay đổi trạng thái ngoài giá trị trả, ví dụ ghi tệp, cập nhật DB, sửa một list mà người gọi giữ, gửi thông điệp.

Một hàm có thể **xác định nhưng không thuần**, như `counter.increment()` sửa bộ đếm theo quy tắc xác định. Một hàm có thể đọc thời gian và không sửa gì nhưng vẫn **không thuần** vì đầu ra phụ thuộc đồng hồ ngoài tham số.

## 3. Cơ chế lỗi khi phụ thuộc vào global state

### 3.1. Lời gọi có cùng đối số nhưng phụ thuộc lịch sử

~~~python
last_result = None

def remember_result(value: int) -> int:
    global last_result
    previous = last_result
    last_result = value
    return -1 if previous is None else previous

print(remember_result(10))  # -1
print(remember_result(10))  # 10
~~~

Giá trị trả phụ thuộc vào **lịch sử lời gọi**. Nếu đây là đặc tả của một bộ nhớ một ô thì hoàn toàn hợp lệ; nếu người dùng mong “hàm tính toán chỉ phụ thuộc `value`”, đây là lỗi thiết kế. Chỉ nhìn chữ ký `remember_result(value)` chưa đủ để suy luận.

### 3.2. Kiểm thử phụ thuộc thứ tự

~~~python
ACTIVE_USERS = set()

def login(user_id: str) -> None:
    ACTIVE_USERS.add(user_id)

def is_logged_in(user_id: str) -> bool:
    return user_id in ACTIVE_USERS
~~~

Một kiểm thử `assert not is_logged_in("u1")` sẽ có kết quả khác nếu trước đó một ca khác đã gọi `login("u1")` mà không dọn trạng thái.

Nếu các ca kiểm thử cùng dùng global set:

- Chạy một ca riêng có thể PASS.
- Chạy cả bộ kiểm thử có thể FAIL.
- Đổi thứ tự chạy có thể đổi kết quả.
- Chạy song song có thể tạo thêm lỗi phụ thuộc thời điểm.

**Lỗi không nằm ở bộ kiểm thử “khó tính”**, mà ở việc các ca không có trạng thái khởi tạo độc lập theo hợp đồng.

### 3.3. Thay đổi toàn cục làm phạm vi ảnh hưởng khó thấy

~~~python
FEATURE_ENABLED = False

def render_page(user_id: str) -> str:
    if FEATURE_ENABLED:
        return f"new:{user_id}"
    return f"old:{user_id}"
~~~

Một nơi khác gán `FEATURE_ENABLED = True` có thể thay đổi mọi lời gọi sau đó. Cần phân biệt:

- **Cấu hình ứng dụng được chốt tại khởi động** và chỉ đọc.
- **Feature flag có thể thay đổi** trong thời gian phục vụ, cần quy tắc tải lại, phiên bản và thời điểm hiệu lực.
- **Feature flag theo từng người dùng/tenant**, không được gộp bừa thành một Boolean global.

Sử dụng cùng một tên global cho ba nhu cầu khác nhau dễ sinh thiết kế sai.

### 3.4. Trạng thái “ẩn trong đối tượng” cũng có thể là dùng chung

Chỉ chuyển biến global vào thuộc tính của một object singleton **chưa giải quyết phụ thuộc ngầm**:

~~~python
class Settings:
    discount_percent = 10

settings = Settings()

def calculate(price: int) -> int:
    return price - price * settings.discount_percent // 100
~~~

Hàm `calculate` vẫn đọc `settings` từ module, không biểu lộ dependency. **Đổi chỗ lưu trạng thái** không đồng nghĩa **làm rõ quan hệ phụ thuộc**. Bước tiến quan trọng là quyết định ai tạo, ai sở hữu và ai đưa dependency vào nơi cần dùng.

## 4. Nguồn phụ thuộc ngầm không chỉ là biến toàn cục

Hàm có thể phụ thuộc rất nhiều vào môi trường ngay cả khi mã không có từ khóa `global`.

| Nguồn phụ thuộc | Ví dụ | Vấn đề khi kiểm thử hoặc tái hiện |
|---|---|---|
| Đồng hồ | `datetime.now()` | Kết quả khác nhau theo thời điểm |
| Múi giờ | Giờ hệ thống, biến `TZ` | Chuyển ngày, lịch hẹn khác môi trường |
| Số ngẫu nhiên | `random.random()` | Khó tái hiện dãy quyết định |
| Biến môi trường | `os.environ["MODE"]` | Dev/test/prod có hành vi khác |
| Thư mục làm việc | Đường dẫn tương đối | Chạy từ folder khác đọc tệp khác |
| Hệ tệp | Nội dung tệp, quyền truy cập | File bị đổi hoặc bị xóa |
| Mạng/DNS | HTTP, socket | Timeout, lỗi kết nối, phiên bản API |
| Cơ sở dữ liệu | Kết quả SELECT hiện tại | Dữ liệu thay đổi do người dùng khác |
| Cache | Giá trị đã lưu, TTL | Hit/miss và dữ liệu cũ không ổn định |
| Singleton/registry | Trạng thái ở cấp mô-đun | Test chạy sau test khác ảnh hưởng |
| Bộ lập lịch | Thread/async timing | Thứ tự thực hiện thay đổi |
| Bộ sinh ID | Bộ đếm hoặc UUID | Giá trị khác qua mỗi lần gọi |

Không nên cố đưa **mọi chi tiết vật lý** vào danh sách tham số của mọi hàm. Mục tiêu là **chọn ranh giới trừu tượng phù hợp**: ví dụ nhận một `Clock` có phương thức `now()`, không cần mọi hàm đều nhận tên file timezone, thiết bị đồng hồ và mọi đối tượng hệ điều hành.

### 4.1. Đồng hồ là dependency

~~~python
from datetime import datetime, timezone

def is_expired_bad(expires_at: datetime) -> bool:
    return datetime.now(timezone.utc) >= expires_at
~~~

Cùng `expires_at` cho kết quả khác nhau vào các thời điểm khác nhau. Đây có thể là đúng nghiệp vụ, nhưng khó kiểm thử các thời điểm sát hạn nếu chỉ dựa vào đồng hồ thực.

Một phiên bản tách dependency:

~~~python
from datetime import datetime

def is_expired(expires_at: datetime, now: datetime) -> bool:
    return now >= expires_at
~~~

Giờ đây phần so sánh có thể được kiểm tra bằng dữ liệu cố định. Bên ngoài chịu trách nhiệm lấy `now` từ một nguồn thời gian phù hợp và bảo đảm hai giá trị có ngữ nghĩa múi giờ tương thích.

### 4.2. Bộ sinh số ngẫu nhiên là dependency

~~~python
import random

def choose_winner_bad(players: list[str]) -> str:
    return random.choice(players)
~~~

Một cách dễ kiểm thử hơn là truyền nguồn chọn:

~~~python
import random

def choose_winner(players: list[str], rng: random.Random) -> str:
    if not players:
        raise ValueError("players phải không rỗng")
    return rng.choice(players)


rng = random.Random(12345)
print(choose_winner(["A", "B", "C"], rng))
~~~

Dùng seed làm cho dãy lựa chọn **có thể tái hiện trong phạm vi thuật toán/phiên bản đã quy định**, không biến số ngẫu nhiên giả thành nguồn mật mã an toàn. Khi cần token bảo mật, cần nguồn ngẫu nhiên có đặc tính bảo mật phù hợp, không thay bằng `random.Random(seed)` chỉ để dễ kiểm thử.

### 4.3. Cấu hình môi trường nên có điểm đọc rõ

Thay vì đọc `os.environ` lặp lại trong mọi hàm nghiệp vụ, một thiết kế có thể:

1. Đọc cấu hình tại **điểm khởi động**.
2. Kiểm tra và chuẩn hóa kiểu, miền, giá trị mặc định.
3. Tạo đối tượng cấu hình có ranh giới thay đổi rõ.
4. Truyền cấu hình hoặc những phần liên quan tới module cần dùng.
5. Nếu cấu hình cần cập nhật nóng, cung cấp **cơ chế đổi phiên bản/snapshot** thay vì giả định cấu hình bất biến.

Điều này giúp một lần chạy có cấu hình được ghi nhận rõ và giảm sự khác nhau không chủ đích giữa môi trường phát triển, kiểm thử và sản xuất.

## 5. Vòng đời và phạm vi của trạng thái: chọn đúng chỗ lưu

Một quy tắc thiết kế hữu ích: **đặt trạng thái trong phạm vi nhỏ nhất vẫn đáp ứng đúng yêu cầu chia sẻ của bài toán**. Không phải mọi dữ liệu đều cần được lưu ở biến module, và cũng không phải mọi dữ liệu đều cần tạo lại sau mỗi lời gọi.

### 5.1. Trạng thái cục bộ của lời gọi

~~~python
def calculate_total(items: list[tuple[int, int]]) -> int:
    total = 0
    for quantity, unit_price in items:
        total += quantity * unit_price
    return total
~~~

`total` chỉ tồn tại phục vụ việc tính toán trong lời gọi. Các lời gọi độc lập không dùng chung biến `total`. Tuy nhiên list `items` có thể là object được chia sẻ nếu nơi khác đang giữ tham chiếu; **cục bộ về tên không có nghĩa mọi object được truy cập đều cục bộ**.

### 5.2. Trạng thái thuộc một đối tượng

~~~python
class Cart:
    def __init__(self) -> None:
        self._items: list[str] = []

    def add(self, product_id: str) -> None:
        self._items.append(product_id)

    def items(self) -> tuple[str, ...]:
        return tuple(self._items)


cart_a = Cart()
cart_b = Cart()

cart_a.add("P01")
assert cart_a.items() == ("P01",)
assert cart_b.items() == ()
~~~

Mỗi instance của `Cart` sở hữu list riêng. Hàm `items()` trả tuple mới gồm những ID chuỗi để tránh đưa trực tiếp list mutable nội bộ cho người gọi. Nếu phần tử là record mutable thay vì chuỗi immutable, tuple bên ngoài **không tự biến record bên trong thành bất biến sâu**.

### 5.3. Trạng thái module/singleton

~~~python
connections: dict[str, object] = {}

def register_connection(name: str, connection: object) -> None:
    connections[name] = connection
~~~

Object `connections` ở cấp module được chia sẻ trong **tiến trình đang dùng cùng module instance**. Đây có thể là thiết kế chủ động cho registry nhưng mang hệ quả:

- Phải định nghĩa ai được thêm/xóa và khi nào.
- Mã gọi phụ thuộc vào thời điểm registry đã được khởi tạo.
- Test có thể cần khởi tạo/dọn trạng thái.
- Một số môi trường test/hot reload/import khác nhau có thể có hành vi riêng.
- Không được giả định registry trong tiến trình A đồng bộ tự động với tiến trình B.

### 5.4. Trạng thái theo yêu cầu, phiên, ứng dụng và toàn hệ thống

| Phạm vi | Ví dụ | Thời gian sống mong muốn |
|---|---|---|
| Mỗi lời gọi | Biến tổng trung gian | Trong lời gọi |
| Mỗi request | ID tương quan, dữ liệu xác thực request | Trong một request |
| Mỗi session | Giỏ hàng của một phiên | Theo phiên với quy định hết hạn |
| Mỗi instance | Bộ đếm của một đối tượng | Khi instance còn được sở hữu |
| Mỗi tiến trình | Pool kết nối, cache local | Theo vòng đời tiến trình |
| Dùng chung toàn hệ thống | Tồn kho thực, đơn hàng đã xác nhận | Qua nhiều yêu cầu/tiến trình; cần kho lưu bền |

Không được dùng một `global current_user` để chứa thông tin người dùng đang xử lý trong một web server có nhiều request đồng thời: các request có thể ghi đè dữ liệu của nhau. Tùy framework, trạng thái theo request nên đi qua tham số/context request được quản lý đúng, không bị nhầm thành biến module.

### 5.5. Mutable default tạo chia sẻ bất ngờ

~~~python
def add_label(label: str, labels: list[str] = []) -> list[str]:
    labels.append(label)
    return labels

print(add_label("A"))  # ['A']
print(add_label("B"))  # ['A', 'B'] — dùng lại cùng list mặc định
~~~

Trong Python, đối tượng list mặc định được tạo **khi định nghĩa hàm** rồi được tái sử dụng giữa những lời gọi không truyền `labels`. Sửa bằng:

~~~python
def add_label(label: str, labels: list[str] | None = None) -> list[str]:
    result = [] if labels is None else list(labels)
    result.append(label)
    return result


assert add_label("A") == ["A"]
assert add_label("B") == ["B"]
~~~

Ở phiên bản này, ngay cả khi truyền list, hàm cũng **tạo bản sao nông** rồi trả list mới. Nếu cần sửa tại chỗ, nên dùng hợp đồng và tên API khác. Chọn một chính sách rõ ràng; không âm thầm thay đổi semantics.

## 6. Aliasing, mutation, rebinding và trạng thái rò rỉ

Chia sẻ object có thể tạo **aliasing**: hai tên hoặc nhiều đường dẫn cùng dẫn tới một object. Muốn hiểu tác dụng phụ, phải phân biệt:

- **Rebinding:** gán một tên sang object khác.
- **Mutation:** thay đổi trạng thái của object hiện có.
- **Copy:** tạo object/container mới, có thể vẫn chia sẻ các phần tử con.
- **Exposure:** trả object mutable nội bộ cho mã bên ngoài thao tác trực tiếp.

### 6.1. Gán lại tên không đồng nghĩa sửa object

~~~python
def rebind(values: list[int]) -> None:
    values = [99]

def mutate(values: list[int]) -> None:
    values.append(99)


numbers = [1]
rebind(numbers)
assert numbers == [1]

mutate(numbers)
assert numbers == [1, 99]
~~~

Trong Python, cả hai tham số được ràng buộc tới object mà đối số đánh giá thành. `values = [99]` chỉ đổi tên cục bộ; `values.append(99)` sửa list chia sẻ. **Đừng gọi một cách máy móc “list truyền tham chiếu, int truyền tham trị”**: cơ chế ràng buộc tham số của Python là nhất quán.

### 6.2. Bản sao nông không giải quyết mọi chia sẻ

~~~python
original = {
    "items": [{"sku": "P01", "quantity": 1}],
    "status": "DRAFT",
}

copied = original.copy()
copied["status"] = "READY"
copied["items"][0]["quantity"] = 5

assert original["status"] == "DRAFT"
assert original["items"][0]["quantity"] == 5
~~~

Bản sao dictionary bên ngoài mới nhưng list `items` và dictionary dòng hàng vẫn được chia sẻ. Nếu API hứa không thay đổi mọi tầng dữ liệu đầu vào, một bản sao nông có thể vi phạm hậu điều kiện.

Có thể dùng `copy.deepcopy` với dữ liệu thuần JSON-like trong phạm vi thích hợp, nhưng phải tính chi phí và tránh coi nó an toàn với tài nguyên như socket, khóa, file hoặc đối tượng tùy biến.

### 6.3. Encapsulation: đừng trả trực tiếp container nội bộ nếu không chủ ý

~~~python
class BadCart:
    def __init__(self) -> None:
        self.items = []

    def get_items(self) -> list:
        return self.items


cart = BadCart()
cart.get_items().append("unverified-sku")
~~~

Dù lớp không có phương thức `add`, người gọi vẫn có thể thay đổi trạng thái qua list trả về. Nếu yêu cầu là mọi thay đổi phải qua validation, nên cung cấp phương thức cập nhật và một giao diện đọc không mở quyền sửa list nội bộ.

~~~python
class ValidatedCart:
    def __init__(self) -> None:
        self._items: list[str] = []

    def add(self, product_id: str) -> None:
        if not product_id or not product_id.strip():
            raise ValueError("product_id phải không rỗng")
        self._items.append(product_id)

    def snapshot_items(self) -> tuple[str, ...]:
        return tuple(self._items)
~~~

Chính sách trên giới hạn một số đường sửa qua public API; Python vẫn có khả năng truy cập thuộc tính bắt đầu bằng dấu gạch dưới theo quy ước, không phải một hàng rào bảo mật tuyệt đối.

### 6.4. Chia sẻ dữ liệu bất biến giúp giảm rủi ro

Nếu nhiều hàm chỉ cần cùng đọc một cấu hình đã xác nhận, một **giá trị bất biến** có thể được truyền và chia sẻ an toàn hơn object mutable:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class PricingConfig:
    default_discount_percent: int
    max_discount_percent: int


config = PricingConfig(default_discount_percent=8, max_discount_percent=20)
~~~

`frozen=True` ngăn phép gán lại trường theo cơ chế dataclass, nhưng **không bảo đảm bất biến sâu** nếu trường là list hoặc dictionary mutable. Ví dụ dùng hai trường int immutable để mô hình minh họa thực sự ít đường mutation.

### 6.5. Giá trị thay đổi theo phiên bản thay vì sửa tại chỗ

Một phương án cho cấu hình cần cập nhật là tạo bản cấu hình mới và **thay thế tham chiếu ở một ranh giới được kiểm soát**, thay vì cho mọi module sửa từng trường trên một singleton:

~~~text
CONFIG v1 ─────> request A sử dụng nhất quán bản v1
    |
    +-- cập nhật qua ConfigProvider ---> CONFIG v2
                                           |
                                           +--> request B dùng bản v2
~~~

Cần xác định cụ thể request nào nhận bản nào và cách đồng bộ khi cập nhật. **Snapshot cấu hình theo request** giúp tránh việc hai bước trong một nghiệp vụ dùng hai bộ quy tắc khác nhau ngoài ý muốn.

## 7. Giảm phụ thuộc ngầm bằng truyền tham số và dependency injection

**Dependency injection (DI)** là cách cung cấp những thành phần mà một hàm/lớp cần từ **bên ngoài**, thay vì để nó âm thầm tự tìm hoặc tự tạo mọi dependency. Nó không bắt buộc phải dùng một framework hay container.

### 7.1. Cách viết có dependency bị giấu

~~~python
# Ví dụ minh họa hạn chế: business logic phụ thuộc global repository.
DB = {"P01": 5}

def available_bad(product_id: str) -> bool:
    return DB.get(product_id, 0) > 0
~~~

Hàm này chỉ dùng một đối số nhưng còn phụ thuộc object `DB` toàn cục. Một test muốn thử `P01` hết hàng phải sửa/khôi phục `DB`, có thể ảnh hưởng các ca khác.

### 7.2. Truyền dữ liệu qua tham số

~~~python
def available(stock_by_product: dict[str, int], product_id: str) -> bool:
    return stock_by_product.get(product_id, 0) > 0


assert available({"P01": 2}, "P01")
assert not available({"P01": 0}, "P01")
~~~

Hàm trở nên dễ dự đoán và kiểm thử. Tuy nhiên `stock_by_product` là một dictionary mutable. Một nơi khác có thể sửa nó trong khi hàm chạy; với yêu cầu đồng thời nghiêm ngặt, việc truyền tham số **không tự tạo snapshot hoặc khóa**.

### 7.3. Tiêm một interface thay cho kho dữ liệu cụ thể

Khi nghiệp vụ dùng một kho dữ liệu bên ngoài, thay vì tiêm toàn bộ dictionary hay cho service tự gọi một global DB, có thể tiêm một **repository interface** theo hành vi cần dùng.

~~~python
from typing import Protocol

class StockReader(Protocol):
    def get_quantity(self, product_id: str) -> int: ...


class InMemoryStock:
    def __init__(self, initial: dict[str, int]):
        self._data = dict(initial)

    def get_quantity(self, product_id: str) -> int:
        return self._data.get(product_id, 0)


def can_order(reader: StockReader, product_id: str, quantity: int) -> bool:
    if quantity < 1:
        return False
    return reader.get_quantity(product_id) >= quantity


fake = InMemoryStock({"P01": 4})
assert can_order(fake, "P01", 3)
assert not can_order(fake, "P01", 5)
~~~

`Protocol` mô tả interface ở mức kiểm tra kiểu tĩnh/thiết kế; **không tự thực thi validation runtime**. `StockReader` mới chỉ đáp ứng nghiệp vụ **đọc**, không bảo đảm hành động **đặt hàng** có thể thực hiện nguyên tử giữa kiểm tra và cập nhật tồn kho.

### 7.4. Constructor injection và composition root

~~~python
class AvailabilityService:
    def __init__(self, reader: StockReader):
        self._reader = reader

    def can_order(self, product_id: str, quantity: int) -> bool:
        if quantity < 1:
            return False
        return self._reader.get_quantity(product_id) >= quantity


# Composition root: nơi khởi tạo và kết nối các thành phần.
repository = InMemoryStock({"P01": 10})
service = AvailabilityService(repository)

assert service.can_order("P01", 4)
~~~

**Composition root** là vùng khởi tạo chương trình nơi dependency được tạo và ghép nối. Thay đổi repository dùng trong test không đòi sửa mã nghiệp vụ; ứng dụng thật có thể truyền một adapter DB triển khai đúng interface.

DI giúp **hiển lộ dependency và thay thế triển khai**, nhưng không bảo đảm dependency tự nhiên bất biến, thread-safe hoặc không có side effect. Những thuộc tính đó vẫn cần được định nghĩa/kiểm tra.

### 7.5. Không nhất thiết tiêm từng phép cộng

DI tốt không có nghĩa tạo một lớp dịch vụ cho mọi phép toán. Đối với logic đơn giản như `subtotal = quantity * price`, truyền các giá trị cần thiết thường rõ hơn một chuỗi lớp trừu tượng.

Nên tạo interface tại những **ranh giới có khả năng biến đổi hoặc cần kiểm thử độc lập**: đồng hồ, nguồn số ngẫu nhiên, kho dữ liệu, client HTTP, nguồn cấu hình, bộ gửi thông điệp, hệ tệp.

### 7.6. Service locator ẩn dependency

Một kiểu tổ chức như:

~~~python
def checkout(order):
    payment_service = global_registry.get("payment")
    payment_service.charge(order)
~~~

vẫn giữ phụ thuộc vào `global_registry`. Đây là **service locator**: hàm tự tìm dịch vụ trong một nơi lưu toàn cục. Có thể hữu ích trong một số kiến trúc, nhưng nó không cho người đọc thấy đầy đủ dependencies chỉ từ chữ ký.

Nếu mục tiêu là giảm phụ thuộc ngầm, có thể ưu tiên:

~~~python
def checkout(order, payment_service):
    payment_service.charge(order)
~~~

hoặc tiêm dịch vụ qua constructor của một thành phần có vòng đời rõ. Cần thêm hợp đồng về xử lý lỗi, idempotency và giao dịch; việc tiêm dependency chỉ giải quyết **đường cấp dependency**.

## 8. Functional core, imperative shell: tách quyết định khỏi tác dụng phụ

Một kỹ thuật thực dụng là tách:

- **Functional core**: hàm tính toán/quy tắc nghiệp vụ trên đầu vào đã biết, không tự đọc đồng hồ, tệp hoặc DB, không gửi mạng.
- **Imperative shell**: nhận request, đọc nguồn dữ liệu, thực hiện giao dịch và tác dụng phụ, gọi core với các giá trị cụ thể.

Sơ đồ:

~~~text
              HTTP / CLI / Job
                    |
                    v
          IMPERATIVE SHELL
    - đọc cấu hình/đồng hồ/DB
    - xác thực và phân quyền
                    |
                    v
            FUNCTIONAL CORE
     - tính giá, áp dụng quy tắc
     - quyết định trạng thái mới
                    |
                    v
          IMPERATIVE SHELL
       - ghi DB / gửi thông báo
       - trả kết quả hoặc lỗi
~~~

### 8.1. Bắt đầu bằng một hàm tính tiền thuần

Đặc tả minh họa: tiền hàng được lưu bằng **số nguyên VND**, không âm; giảm giá theo tỷ lệ nguyên từ 0 tới 100; tiền giảm làm tròn xuống.

~~~python
def amount_after_discount(subtotal_vnd: int, discount_percent: int) -> int:
    if type(subtotal_vnd) is not int or subtotal_vnd < 0:
        raise ValueError("subtotal_vnd phải là số nguyên không âm")
    if type(discount_percent) is not int or not 0 <= discount_percent <= 100:
        raise ValueError("discount_percent phải từ 0 đến 100")

    discount_vnd = subtotal_vnd * discount_percent // 100
    return subtotal_vnd - discount_vnd


assert amount_after_discount(105, 10) == 95
assert amount_after_discount(100, 100) == 0
~~~

Hàm này dễ kiểm tra vì không cần DB, clock hay mock network. Các quy tắc làm tròn phải dựa trên **đặc tả nghiệp vụ**; đây là một quy tắc được chọn để minh họa, không phải quy tắc chung cho mọi hệ thống thanh toán.

### 8.2. Shell quyết định lấy dữ liệu ở đâu

~~~python
def quote_order(
    subtotal_vnd: int,
    config: PricingConfig,
) -> int:
    if config.max_discount_percent < 0:
        raise ValueError("Cấu hình không hợp lệ")
    chosen_rate = min(config.default_discount_percent, config.max_discount_percent)
    return amount_after_discount(subtotal_vnd, chosen_rate)
~~~

Ví dụ tiêm một cấu hình chứa hai giới hạn liên quan đến chiết khấu thay vì để hàm tự đọc biến toàn cục. Trong hệ thống thật, quy tắc lựa chọn tỷ lệ giảm phải được định nghĩa theo hợp đồng nghiệp vụ; `min(...)` ở đây chỉ minh họa chính sách không vượt mức tối đa. Nếu mô-đun định giá còn xử lý thuế hoặc phí giao hàng, nên tách chúng thành những quy tắc có tên rõ ràng.

Bài học thiết kế: **đặt tên dữ liệu đúng ý nghĩa và chỉ tiêm những phần liên quan**. Nếu shell truyền cùng một object cấu hình nhiều trường, core vẫn nên phụ thuộc những điều kiện thực sự cần và được đặc tả, không âm thầm đọc các cờ không liên quan.

### 8.3. Tách ra không có nghĩa shell không cần kiểm thử

Kết quả đúng của hàm `amount_after_discount` không chứng minh toàn bộ API thanh toán đúng. Shell còn có trách nhiệm:

- Chọn đúng giá và chính sách có hiệu lực.
- Xác thực người gọi và quyền thao tác.
- Xác định thời điểm/phiên bản dữ liệu.
- Đọc/ghi theo transaction thích hợp.
- Xử lý lỗi, retry và phản hồi idempotent.
- Không để thay đổi trạng thái một nửa khi thất bại.

**Functional core** giảm phạm vi phải suy luận với trạng thái ngoài; **imperative shell** vẫn phải được kiểm thử tích hợp và kiểm chứng những ràng buộc hệ thống.

## 9. Bất biến trạng thái và giao diện cập nhật

**Bất biến** (*invariant*) là điều kiện phải đúng tại những thời điểm quan sát mà hệ thống cam kết. Với số lượng tồn kho:

\[
stock(p)\in\mathbb{Z}_{\ge0}
\]

và khi một yêu cầu đặt \(q>0\) đơn vị thành công:

\[
stock_{\text{sau}}(p)=stock_{\text{trước}}(p)-q.
\]

Nếu đơn thất bại vì thiếu hàng, trạng thái tồn kho không được giảm theo hợp đồng minh họa này.

### 9.1. Chia sẻ một dictionary không bảo đảm bất biến

~~~python
stock = {"P01": 2}

def decrease_bad(product_id: str, quantity: int) -> None:
    stock[product_id] -= quantity
~~~

Hàm trên có thể làm số lượng âm, có thể nhận `quantity=-100` làm tồn kho tăng, không rõ xử lý khóa vắng mặt ra sao, và không có bảo đảm nguyên tử dưới thao tác đồng thời.

Ngay cả khi đổi thành:

~~~python
def decrease_still_unsafe(
    stock_by_product: dict[str, int],
    product_id: str,
    quantity: int,
) -> bool:
    if stock_by_product.get(product_id, 0) < quantity:
        return False
    stock_by_product[product_id] -= quantity
    return True
~~~

thì **dependency đã tường minh hơn**, nhưng chưa giải quyết đồng thời, thiếu kiểm tra `quantity>0` và có thể gây lỗi nếu khóa vắng mặt với các yêu cầu không phù hợp. Việc làm rõ đường cấp dữ liệu và việc bảo toàn bất biến là **hai yêu cầu riêng**.

### 9.2. State transition: mô tả thay đổi trước khi cài đặt

Một giao diện `reserve(product_id, quantity)` nên quy định:

- **Tiền điều kiện/validation:** mã sản phẩm hợp lệ; `quantity` là số nguyên dương.
- **Trạng thái ban đầu:** tồn kho là số nguyên không âm.
- **Thành công:** tồn kho giảm đúng `quantity` và trả trạng thái thành công.
- **Thiếu hàng:** không thay đổi tồn kho, trả trạng thái không thành công.
- **Lỗi hệ thống:** không được xác nhận thành công nếu giao dịch cập nhật chưa hoàn tất.
- **Tính nguyên tử:** trong hệ thống có nhiều chủ thể cùng đặt hàng, kiểm tra và giảm hàng phải là một hành động nhất quán theo cơ chế lưu trữ.

Có thể biểu diễn bước chuyển trạng thái thuần bằng một hàm không tự chạm DB:

~~~python
def plan_reservation(available: int, requested: int) -> tuple[bool, int]:
    if type(available) is not int or available < 0:
        raise ValueError("available không hợp lệ")
    if type(requested) is not int or requested <= 0:
        raise ValueError("requested phải nguyên dương")

    if available < requested:
        return False, available
    return True, available - requested


assert plan_reservation(5, 2) == (True, 3)
assert plan_reservation(1, 2) == (False, 1)
~~~

Hàm `plan_reservation` giúp kiểm tra logic nghiệp vụ độc lập. Tuy nhiên nếu gọi nó sau khi đọc trạng thái DB rồi ghi lại kết quả **không có giao dịch phù hợp**, vẫn có thể xuất hiện race condition. **Đúng ở cấp core không suy ra đúng toàn hệ thống.**

### 9.3. Một đối tượng bảo vệ trạng thái nội bộ

Trong một tiến trình có nhiều luồng cùng dùng chung instance, có thể giữ cả bất biến và khóa ở cùng một đối tượng:

~~~python
from threading import Lock

class InMemoryInventory:
    def __init__(self, initial: dict[str, int]):
        if any(type(v) is not int or v < 0 for v in initial.values()):
            raise ValueError("Tồn kho ban đầu phải là số nguyên không âm")
        self._stock = dict(initial)  # tránh giữ trực tiếp dict người gọi
        self._lock = Lock()

    def reserve(self, product_id: str, quantity: int) -> bool:
        if type(quantity) is not int or quantity <= 0:
            raise ValueError("quantity phải là số nguyên dương")

        with self._lock:
            current = self._stock.get(product_id, 0)
            if current < quantity:
                return False
            self._stock[product_id] = current - quantity
            return True

    def quantity_of(self, product_id: str) -> int:
        with self._lock:
            return self._stock.get(product_id, 0)


inventory = InMemoryInventory({"P01": 1})
assert inventory.reserve("P01", 1)
assert not inventory.reserve("P01", 1)
assert inventory.quantity_of("P01") == 0
~~~

Trong phạm vi **một instance được dùng chung, mọi truy cập đều đi qua API tuân thủ cùng khóa**, ví dụ bảo vệ được phép kiểm tra–cập nhật như một critical section. Nó **không** tự đồng bộ nhiều tiến trình, container hoặc máy chủ; nếu thực sự có một kho hàng toàn hệ thống, cần cơ chế transaction/lưu trữ chia sẻ ở tầng tương ứng.

### 9.4. Tính nguyên tử và tính cô lập

**Atomicity** ở mức thao tác là việc một chuyển đổi trạng thái được quan sát như một đơn vị không bị chèn nửa chừng bởi thao tác đối kháng trong phạm vi mô hình. **Isolation** trong giao dịch DB mô tả cách các giao dịch đồng thời quan sát nhau theo mức cô lập cụ thể. Hai khái niệm liên quan nhưng không hoàn toàn đồng nhất.

Một thao tác có thể được bảo vệ trong một đối tượng Python, nhưng vẫn cần thêm transaction khi nó ảnh hưởng **nhiều bản ghi**, **nhiều hệ thống** hoặc cần được lưu bền. Ngược lại, một transaction DB đúng không tự bảo vệ danh sách mutable nằm trong cache của ứng dụng.

## 10. Race condition: cùng dữ liệu, kết quả phụ thuộc lịch chạy

**Race condition** xuất hiện khi tính đúng phụ thuộc thứ tự hoặc thời điểm các hoạt động đồng thời mà chương trình chưa kiểm soát đủ.

### 10.1. Lost update bằng bảng thời gian

Tồn kho của sản phẩm `P01` là 1. Hai luồng xử lý mua 1 đơn vị bằng phương pháp “đọc trước, kiểm tra, ghi sau”:

~~~text
Luồng A                       Luồng B
--------------------------    --------------------------
Đọc stock = 1                 Đọc stock = 1
Kiểm tra stock >= 1           Kiểm tra stock >= 1
Dự định ghi stock = 0         Dự định ghi stock = 0
Ghi stock = 0                 Ghi stock = 0
Báo đặt thành công            Báo đặt thành công
~~~

Nếu cả hai cùng báo thành công, hệ thống xác nhận **hai đơn** dù chỉ có một đơn vị tồn kho. Mỗi luồng riêng lẻ dường như làm đúng phép tính, nhưng tổ hợp các thao tác **không bảo toàn bất biến nghiệp vụ**.

### 10.2. “Có GIL” không phải bằng chứng an toàn cho một giao dịch

Trong Python, việc runtime dùng hoặc không dùng Global Interpreter Lock tùy phiên bản/triển khai không đồng nghĩa mọi chuỗi câu lệnh đều nguyên tử. Phép kiểm tra rồi ghi có nhiều bước logic, và những thao tác I/O hoặc phần mã khác có thể cho phép xen kẽ.

**Không dùng dự đoán về từng bytecode để thay cho hợp đồng đồng bộ.** Nếu nhiều luồng cần sửa chung trạng thái, lựa chọn đồng bộ thích hợp (Lock, Queue, actor, event loop với quy tắc rõ, v.v.) phải bảo vệ đúng **bất biến và vùng thao tác**.

### 10.3. Khóa cần bao cả kiểm tra lẫn cập nhật

Sai:

~~~python
with lock:
    current = stock["P01"]

if current > 0:
    with lock:
        stock["P01"] = current - 1
~~~

Mặc dù có hai khối khóa, khoảng giữa chúng cho phép thao tác khác thay đổi `stock`; giá trị `current` đã cũ. Đúng theo ý tưởng cho một vùng nhớ chung:

~~~python
with lock:
    current = stock["P01"]
    if current > 0:
        stock["P01"] = current - 1
        reserved = True
    else:
        reserved = False
~~~

Bất biến cần bảo vệ nằm **trong cùng vùng khóa**, và mọi bên cập nhật cùng trạng thái phải dùng cùng cơ chế. Khối mã chỉ minh họa; `stock` và `lock` cần được tạo/thuộc cùng một owner với thời gian sống hợp lệ.

### 10.4. Khóa quá rộng làm giảm hiệu năng; khóa quá hẹp gây sai

Nếu giữ lock trong lúc gọi API thanh toán chậm hoặc truy vấn mạng chưa biết thời gian trả, các luồng khác có thể bị chặn lâu. Nhưng nếu thả lock trước khi hoàn tất thao tác thay đổi trạng thái cần đồng bộ, hệ thống có thể sai.

Chiến lược thiết kế:

- Giữ **critical section nhỏ nhưng đủ để bảo toàn bất biến**.
- Tránh I/O chậm trong khóa nếu không bắt buộc theo thiết kế.
- Tách **lập kế hoạch thuần** khỏi **chuyển trạng thái nguyên tử**.
- Định nghĩa thứ tự lấy nhiều khóa để tránh deadlock.
- Xét lại các bước “đã kiểm tra trước” khi trạng thái có thể đổi.
- Ưu tiên giao dịch/primitive nguyên tử ở tầng sở hữu dữ liệu khi phạm vi vượt một tiến trình.

### 10.5. Deadlock và reentrancy

Hai luồng có thể deadlock nếu luồng A giữ khóa X và chờ Y, trong khi luồng B giữ Y và chờ X. Một kỹ thuật là áp dụng **thứ tự lấy khóa nhất quán** và giảm số khóa phải giữ.

Một hàm cũng cần xem xét **reentrancy**: nếu trong lúc giữ lock nó gọi callback có thể gọi lại chính hàm hoặc lấy cùng lock, hành vi có thể chờ vô hạn với lock không tái nhập. Dùng reentrant lock chỉ là một lựa chọn và không tự giải quyết mọi sai sót do trạng thái bị thay đổi giữa chừng.

### 10.6. Async không có nghĩa không có tranh chấp

Trong mô hình async/event loop, nhiều coroutine có thể xen kẽ tại các điểm `await`. Nếu thao tác đọc–kiểm tra–ghi bị chia bởi `await`, một coroutine khác có thể làm dữ liệu thay đổi. Cần dùng `asyncio.Lock` hoặc thiết kế thông điệp/owner phù hợp để bảo vệ bất biến **trong một event loop** khi cần.

Một khóa trong một event loop không tự đồng bộ giữa nhiều event loop ở tiến trình khác hay DB phân tán. **Chọn khóa theo đúng phạm vi thực tế của trạng thái.**

## 11. Trạng thái dùng chung trong cơ sở dữ liệu

Trong hệ thống phục vụ nhiều máy chủ, kho dữ liệu bền như database thường là **nguồn sự thật chung**. Hai web worker có thể mỗi worker có dictionary riêng; việc đặt `threading.Lock` ở worker A không bảo vệ bản ghi cùng khóa đang được worker B cập nhật.

### 11.1. Cập nhật tồn kho có điều kiện tại DB

Thay vì:

~~~text
SELECT stock;
if stock >= q:
    UPDATE stock = stock - q;
~~~

có thể dùng một thao tác cập nhật có điều kiện theo ý tưởng SQL:

~~~sql
UPDATE inventory
SET stock = stock - :quantity
WHERE product_id = :product_id
  AND stock >= :quantity;
~~~

Với tiền điều kiện `quantity > 0` đã được kiểm tra và kiểu số phù hợp, ứng dụng cần kiểm tra **số dòng thực sự được cập nhật**:

- Một dòng được cập nhật: việc giảm tồn kho đã diễn ra ở mức thao tác DB.
- Không dòng nào: có thể sản phẩm không tồn tại hoặc thiếu hàng; cần quy tắc phân biệt khi nghiệp vụ yêu cầu.
- Nếu lỗi DB hoặc rollback: **không** xác nhận thành công.

Cách này phát biểu trực tiếp điều kiện và biến đổi ở ranh giới dữ liệu chung. Tuy nhiên thiết kế sản xuất còn cần transaction khi ghi đơn hàng và giảm tồn kho phải thành công/thất bại cùng nhau, cùng với ràng buộc khóa, tính toàn vẹn và mức cô lập thích hợp.

### 11.2. Optimistic concurrency control qua phiên bản

Một lựa chọn khác là lưu số phiên bản:

~~~text
product_id = "P01"
stock = 5
version = 12
~~~

Sau khi đọc, phía ứng dụng dự định cập nhật tồn kho và điều kiện phiên bản. Ý tưởng:

~~~sql
UPDATE inventory
SET stock = :new_stock,
    version = version + 1
WHERE product_id = :product_id
  AND version = :observed_version;
~~~

Nếu **không có hàng nào được cập nhật**, có thể bản ghi đã bị sửa giữa lần đọc và ghi; ứng dụng cần đọc lại, tính lại hoặc báo xung đột theo chính sách. Không được cứ retry vô hạn không giới hạn hay ghi đè kết quả cũ.

Nếu còn có bất biến như tồn kho không âm, nó phải được bảo vệ bằng validation/ràng buộc và điều kiện cập nhật thích hợp; **chỉ kiểm tra version chưa phải toàn bộ đặc tả nghiệp vụ**.

### 11.3. Transaction khi thay đổi nhiều bảng

Đặt hàng thường liên quan:

1. Tạo hàng `orders`.
2. Tạo các hàng `order_items`.
3. Giảm tồn kho.
4. Ghi nhận trạng thái thanh toán/đơn theo quy tắc.

Nếu bước 3 thất bại nhưng bước 1–2 đã được commit, dữ liệu có thể rơi vào trạng thái sai. Một transaction phù hợp giúp phối hợp các thay đổi được DB quản lý và hỗ trợ rollback theo chính sách. Nhưng **gửi email hay gọi cổng thanh toán ngoài** thường không nằm trong cùng transaction DB; cần thiết kế thêm cơ chế giao tiếp an toàn với hệ ngoài.

### 11.4. Trạng thái đọc từ DB không phải object “live”

~~~python
customer = {"id": "C05", "status": "ACTIVE"}
~~~

Dictionary trên có thể là một **snapshot cục bộ** được dựng từ hàng cơ sở dữ liệu. Khi worker khác thay đổi hàng nguồn, dictionary không tự đổi theo. Nếu cần trạng thái mới nhất, phải truy vấn hoặc đồng bộ theo cơ chế ứng dụng.

Ngược lại, sửa dictionary cục bộ **không tự cập nhật DB** nếu không có một thao tác ghi tương ứng. Phân biệt các bản sao logic và “nguồn sự thật” là nền tảng để tránh phụ thuộc ngầm vào cache và kết quả truy vấn cũ.

## 12. Cache: trạng thái dùng chung có hạn sử dụng

Cache thường cải thiện hiệu năng nhưng đưa thêm một trạng thái có thể **cũ, bị vô hiệu hóa, bị chia sẻ sai người dùng hoặc nằm trong nhiều bản sao**.

### 12.1. Cache đúng với một khóa đầy đủ

Giả sử response của hồ sơ phụ thuộc:

\[
response=f(user\_id,locale,permissions,data\_version).
\]

Nếu cache chỉ dùng `user_id`, hai lời gọi cùng user nhưng khác `locale` hoặc quyền có thể nhận nhầm dữ liệu. Một khóa đầy đủ hơn:

~~~python
cache_key = (user_id, locale, permission_scope, data_version)
~~~

Nhưng **thêm mọi thứ vào khóa** có thể gây phân mảnh cache và tốn bộ nhớ. Cần dựa trên những yếu tố thực sự ảnh hưởng kết quả, cũng như ranh giới bảo mật; không tự đưa thông tin nhạy cảm vào khóa ghi log hoặc xuất công khai.

### 12.2. Cache miss khác giá trị None hợp lệ

~~~python
CACHE = {"user:1": None}

# Không đủ thông tin nếu None cũng là giá trị hợp lệ:
value = CACHE.get("user:1")
~~~

`value is None` không cho biết khóa có vắng mặt hay không. Dùng kiểm tra hiện diện:

~~~python
if "user:1" in CACHE:
    result = CACHE["user:1"]
else:
    result = "CACHE_MISS"
~~~

hoặc sentinel riêng:

~~~python
MISSING = object()
result = CACHE.get("user:1", MISSING)

if result is MISSING:
    print("Không có cache entry")
else:
    print("Có cache entry, giá trị có thể là None")
~~~

Đây là ví dụ **hợp đồng dữ liệu của trạng thái dùng chung**: phải phân biệt dữ liệu hợp lệ với trạng thái không có dữ liệu.

### 12.3. TTL và invalidation

Một cache cần làm rõ:

- **Đơn vị TTL:** giây, phút và thời điểm bắt đầu tính.
- **Đồng hồ:** dùng nguồn phù hợp; đo thời lượng trong tiến trình thường ưu tiên đồng hồ monotonic thay vì giờ lịch có thể bị điều chỉnh.
- **Stale data:** có được phép trả kết quả cũ không, trong bao lâu?
- **Invalidation:** ai thông báo cache khi dữ liệu nguồn thay đổi?
- **Memory limit:** bao nhiêu entry/byte, chính sách loại bỏ?
- **Concurrency:** hai luồng cùng tạo entry, cập nhật/xóa có an toàn?
- **Scope:** cache theo user/tenant, theo worker hay toàn hệ thống?

Một API cache có thể có dependency `Clock` và `Storage` được tiêm rõ, giúp test tình huống hết hạn mà không cần chờ đồng hồ thực.

### 12.4. Không trả mutable cache value bừa bãi

~~~python
cache = {"C05": {"roles": ["viewer"]}}

def get_cached_profile(customer_id: str) -> dict:
    return cache[customer_id]


profile = get_cached_profile("C05")
profile["roles"].append("admin")

assert cache["C05"]["roles"] == ["viewer", "admin"]
~~~

Caller có thể sửa object cache mà không qua quy tắc phân quyền. Một API rõ ràng có thể trả cấu trúc bất biến, snapshot đủ sâu, hoặc yêu cầu mọi cập nhật đi qua một phương thức đã kiểm tra. Bản sao nông dictionary bên ngoài chưa đủ nếu trường con vẫn mutable.

### 12.5. Cache một tiến trình không đồng nhất với kho dữ liệu chung

Nếu chạy bốn worker, mỗi worker có một cache local độc lập. Cùng khóa có thể có bốn giá trị khác nhau nếu invalidation không được phối hợp. Đó không phải lỗi của cơ chế truyền tham số; là **đặc tính phạm vi trạng thái**.

Một distributed cache làm rõ khả năng chia sẻ giữa tiến trình, nhưng phát sinh vấn đề mới: mạng, timeout, consistency, serialization, key ownership và các quy tắc phân quyền. Giảm số dependency ngầm ở code chỉ là một phần của thiết kế; **quy tắc nhất quán của dữ liệu cần được công bố**.

## 13. Trạng thái dùng chung qua mạng: không có một object bộ nhớ duy nhất

Một dịch vụ A gửi JSON tới dịch vụ B:

~~~json
{"order_id": "O10", "quantity": 2}
~~~

Dịch vụ B giải mã thành dữ liệu **trong không gian nhớ của B**, không phải cùng dictionary Python mà A đang giữ. Sửa object của B không làm object của A tự thay đổi. Hai dịch vụ chia sẻ **một sự thật nghiệp vụ** chỉ khi có giao thức, nguồn lưu trữ, thông điệp hoặc cơ chế đồng bộ tương ứng.

### 13.1. Đồng bộ dữ liệu khác aliasing bộ nhớ

~~~text
Service A                      Network                 Service B
---------                      -------                 ---------
order_A                      JSON bytes             order_B
   |                          ------->                 |
   |                                                  | cập nhật B
   |                                                  v
   |                                          không tự đổi order_A
   v
A chỉ thấy thay đổi nếu tự nhận và xử lý dữ liệu mới
~~~

Nếu một hệ thống diễn đạt các sự kiện như `OrderConfirmed` hoặc `StockReserved`, các thành phần khác có thể tái dựng trạng thái nghiệp vụ từ sự kiện. Nhưng chúng phải đối mặt với **thông điệp đến trễ, đến lặp, sai thứ tự, thất lạc hoặc bị retry** theo cam kết cụ thể của hạ tầng.

### 13.2. Retry và hiệu ứng kép

Giả sử A gửi yêu cầu tạo thanh toán, B xử lý thành công nhưng phản hồi bị mất. A timeout và gửi lại. Nếu B tạo thanh toán mới cho mỗi request, khách có thể bị xử lý **hai lần**.

Thiết kế thường dùng **idempotency key**:

~~~text
request_id = "req-123"
action     = "create_payment"
order_id   = "O10"
amount     = 200000
~~~

Với cùng yêu cầu logic và khóa idempotency phù hợp, B cần đảm bảo các lần gửi lại không tạo thêm tác dụng nghiệp vụ ngoài chính sách đã định.

Điều đó đòi hỏi **lưu kết quả hoặc trạng thái xử lý**, kiểm tra nội dung yêu cầu tương ứng, giới hạn thời hạn khóa và kiểm soát cạnh tranh giữa các request cùng khóa. **Chỉ thêm trường `request_id` vào JSON không tự làm thao tác idempotent**.

### 13.3. Eventual consistency và dữ liệu cũ

Nếu cập nhật được truyền qua message queue, mỗi dịch vụ có thể quan sát thay đổi ở những thời điểm khác nhau. Khi ấy hệ thống cần định nghĩa rõ:

- Thao tác nào cần **nhất quán mạnh** trước khi báo thành công?
- Thao tác nào có thể chấp nhận **độ trễ đồng bộ**?
- Người dùng có cần **read-your-writes** sau một thao tác cập nhật?
- Nếu thông điệp đến lặp hoặc đảo thứ tự, có cần phiên bản/số thứ tự không?
- Nếu cập nhật lỗi, cơ chế retry hoặc bù trừ ở đâu?

Không được dùng “các service đều tham chiếu cùng đơn hàng” để suy luận như hai biến cùng trỏ một object Python. Trong hệ phân tán, **đồng nhất về ID** khác **đồng nhất về bản sao trạng thái**, và các bảo đảm nhất quán cần được thiết kế riêng.

### 13.4. Ranh giới module là ranh giới API, không phải ranh giới an toàn đồng thời

Một module có thể cung cấp một hàm duy nhất `reserve_stock()`, khiến mọi nơi gọi qua cùng interface. Điều này cải thiện encapsulation trong codebase, nhưng nếu nhiều tiến trình cùng dùng DB, giao diện module **không tự tạo nguyên tử xuyên tiến trình**.

Cần bảo đảm bất biến ở **tầng thực sự sở hữu nguồn sự thật**: DB transaction, thao tác cập nhật có điều kiện, hệ thống thông điệp với cơ chế nhất quán hoặc một dịch vụ owner có giao thức phù hợp.

## 14. Kiểm thử trạng thái dùng chung: tính lặp lại và cô lập

Một chương trình có phụ thuộc ngầm thường khó test vì không biết ca kiểm thử cần khởi tạo những gì và phải dọn những gì. Mục tiêu là làm test **độc lập về dữ liệu và không phụ thuộc thứ tự chạy**.

### 14.1. Trước và sau khi tiêm dependency

Giả sử hàm cần trả thông báo hết hạn theo thời gian hiện tại:

~~~python
from datetime import datetime, timezone

def expired_bad(expires_at: datetime) -> bool:
    return datetime.now(timezone.utc) >= expires_at
~~~

Một test với `expires_at` gần thời điểm hiện tại có thể lúc PASS lúc FAIL tùy tốc độ máy và lịch chạy. Sửa bằng cách tách so sánh:

~~~python
def expired(expires_at: datetime, now: datetime) -> bool:
    return now >= expires_at


deadline = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
before = datetime(2026, 11, 30, 23, 59, tzinfo=timezone.utc)
after = datetime(2026, 12, 1, 0, 1, tzinfo=timezone.utc)

assert not expired(deadline, before)
assert expired(deadline, deadline)
assert expired(deadline, after)
~~~

Không cần chờ đồng hồ thực đến đúng thời điểm để test cả ba ca.

### 14.2. Fake clock qua interface

Khi nhiều thành phần phải lấy thời gian tại các thời điểm khác nhau, có thể cung cấp một object `Clock`:

~~~python
from datetime import datetime, timezone
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)


class FixedClock:
    def __init__(self, current: datetime):
        self._current = current

    def now(self) -> datetime:
        return self._current

    def advance_to(self, value: datetime) -> None:
        self._current = value


class ExpirationService:
    def __init__(self, clock: Clock):
        self._clock = clock

    def has_expired(self, expires_at: datetime) -> bool:
        return self._clock.now() >= expires_at


t0 = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
t1 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
clock = FixedClock(t0)
service = ExpirationService(clock)

assert not service.has_expired(t1)
clock.advance_to(t1)
assert service.has_expired(t1)
~~~

Đặc tả thực tế phải ghi rõ **timezone**, cách xử lý datetime không có timezone và quy tắc so sánh. Interface chỉ làm nguồn thời gian thay thế được; không tự giải quyết mọi lỗi thời gian.

### 14.3. Fake repository và kiểm thử business rule

~~~python
class FakeStock:
    def __init__(self, values: dict[str, int]):
        self.values = dict(values)

    def get_quantity(self, product_id: str) -> int:
        return self.values.get(product_id, 0)


def can_reserve(reader: StockReader, product_id: str, quantity: int) -> bool:
    if type(quantity) is not int or quantity <= 0:
        return False
    return reader.get_quantity(product_id) >= quantity


def test_can_reserve():
    reader = FakeStock({"P01": 3})  # fixture riêng cho ca này
    assert can_reserve(reader, "P01", 3)
    assert not can_reserve(reader, "P01", 4)
    assert not can_reserve(reader, "P02", 1)


test_can_reserve()
~~~

Đây là kiểm thử **quyết định có đủ hàng tại một trạng thái đọc được**, không phải kiểm thử tính nguyên tử của thao tác cập nhật tồn kho thật. Những bất biến đồng thời còn cần kiểm thử ở tầng repository/DB.

### 14.4. Mỗi test sở hữu fixture của mình

Một nguyên tắc thực dụng:

~~~python
def make_cart() -> Cart:
    return Cart()


def test_add_one():
    cart = make_cart()
    cart.add("P01")
    assert cart.items() == ("P01",)


def test_cart_starts_empty():
    cart = make_cart()
    assert cart.items() == ()
~~~

Hai test không dùng chung object cart. Nếu cùng dùng một module-level cart, kết quả test phụ thuộc thứ tự chạy. Với DB thật, cần transaction rollback, dữ liệu test riêng hoặc môi trường cô lập tương ứng; không tự giả định tạo object Python mới sẽ xóa trạng thái DB.

### 14.5. Test double nào giúp điều gì?

| Loại | Vai trò | Giới hạn |
|---|---|---|
| **Fake** | Triển khai đơn giản có hành vi đủ thật, ví dụ repository in-memory | Có thể không mô phỏng transaction và lỗi mạng |
| **Stub** | Trả dữ liệu định trước để điều khiển nhánh | Không kiểm tra nhiều về tương tác |
| **Mock** | Ghi nhận/xác nhận lời gọi và đối số | Dễ bị phụ thuộc chi tiết triển khai nếu lạm dụng |
| **Spy** | Theo dõi các tương tác thực tế hơn theo thiết kế | Không thay bằng chứng kết quả nghiệp vụ |
| **Fixed clock** | Kiểm soát thời gian quan sát | Cần test tích hợp với clock thật nếu có quy tắc múi giờ/hệ thống |
| **Seeded random source** | Tái hiện một chuỗi lựa chọn giả ngẫu nhiên | Không kiểm chứng phân phối lý tưởng và không phải nguồn mật mã |

Test double làm rõ dependency và giúp test nhanh. Nhưng **fake không tự chứng minh adapter thật đúng**, nhất là với DB transaction, timeout, retry, encoding và dữ liệu cạnh tranh.

### 14.6. Kiểm thử đồng thời và hạn chế

Đối với một inventory có lock, test có thể khởi tạo nhiều luồng cùng cố đặt một sản phẩm có tồn kho 1, rồi xác nhận **chỉ một lời gọi thành công** và tồn kho cuối không âm. Tuy nhiên một vài lần chạy thành công không chứng minh hệ thống an toàn trước mọi lịch xen kẽ.

Nên kết hợp:

1. **Lập luận bất biến**: bước kiểm tra và giảm tồn kho được bảo vệ nguyên tử theo mô hình.
2. **Kiểm thử nhiều lịch chạy** khi có công cụ.
3. **Kiểm thử tích hợp** trên DB và cấu hình nhiều worker thực tế.
4. **Giám sát vận hành** để phát hiện vi phạm bất biến, retry bất thường hoặc cập nhật trùng.

Thực thi test song song có thể tìm lỗi khó tái hiện, nhưng không thay cho việc chọn đúng cơ chế đồng bộ.

## 15. Chi phí và đánh đổi của việc giảm trạng thái dùng chung

Giảm phụ thuộc ngầm thường làm hệ thống dễ hiểu và dễ kiểm thử hơn, nhưng không phải lúc nào cũng nên sao chép toàn bộ dữ liệu hoặc tạo mọi dependency mới cho từng lời gọi.

### 15.1. So sánh lựa chọn về bộ nhớ

| Phương án | Lợi ích | Chi phí/rủi ro |
|---|---|---|
| Trả tham chiếu tới object mutable | Ít tạo bản sao | Caller có thể sửa trạng thái ngoài ý muốn |
| Trả bản sao nông | Tạo container ngoài riêng | Các đối tượng con mutable có thể vẫn chia sẻ |
| Trả bản sao sâu | Giảm aliasing của cấu trúc con phù hợp | Có thể tốn \(O(N)\) thời gian/bộ nhớ, không phù hợp mọi loại object |
| Trả cấu trúc bất biến | Giảm mutation qua alias | Chi phí chuyển đổi và giới hạn của bất biến nông/sâu |
| Trả read-only view | Hạn chế thao tác ghi qua interface | Có thể vẫn phản ánh thay đổi từ owner, không phải snapshot |
| Chỉ trả ID và truy vấn lại | Giảm chia sẻ object nội bộ | Thêm độ trễ và trạng thái nguồn có thể thay đổi |

Nếu có \(N\) phần tử và mỗi phần tử tốn chi phí hằng số để sao chép ở mô hình đã chọn, copy một cấu trúc có thể cần \(\Theta(N)\) công việc; truyền một tham chiếu có chi phí biên nhỏ hơn, **nhưng** việc sử dụng nội dung sau đó vẫn phải trả chi phí đọc và xử lý tương ứng.

### 15.2. Chia sẻ một pool kết nối có thể là hợp lý

Một pool kết nối DB là ví dụ về **trạng thái dùng chung có chủ đích**. Tạo kết nối mới cho từng phép đọc có thể tốn đáng kể thời gian và tài nguyên. Thay vì để mọi hàm tự tìm global connection, ứng dụng có thể tiêm **connection pool hoặc repository** có vòng đời rõ, đồng thời quy định:

- Cách mượn/trả kết nối.
- Giới hạn số kết nối.
- Xử lý timeout/lỗi.
- Ai được phép dùng cùng một connection và có thread-safe hay không.
- Transaction nào gắn với lời gọi nào.

Không phải cứ chia sẻ là xấu; **chia sẻ vô chủ, mơ hồ và không bảo vệ bất biến** mới là nguồn rủi ro.

### 15.3. Khóa và tranh chấp

Dùng lock giúp bảo vệ tính đúng trong phạm vi thích hợp nhưng làm các thao tác chờ nhau khi tranh chấp. Lock quá rộng có thể làm giảm throughput, lock quá nhỏ có thể làm sai bất biến. Trong các trường hợp tải cao, có thể xem xét:

- Phân vùng trạng thái theo khóa độc lập.
- Một owner xử lý thông điệp tuần tự cho một tập khóa.
- Thao tác nguyên tử ở lớp lưu trữ.
- Cấu trúc bất biến và snapshot.
- Chiến lược optimistic concurrency và retry có giới hạn.

Không chọn các kỹ thuật này chỉ từ tên gọi; phải so với yêu cầu nhất quán, độ trễ, mức tranh chấp, chi phí I/O và những trường hợp thất bại được phép.

### 15.4. Stateless không có nghĩa không có trạng thái

Một API có thể được gọi là **stateless** nếu từng request mang đủ thông tin cần thiết và service không giữ session state cục bộ giữa các request. Tuy vậy, nghiệp vụ vẫn có thể lưu đơn hàng, người dùng hoặc tồn kho trong **DB chung**. Trạng thái không biến mất; nó được chuyển tới một owner rõ ràng.

Thiết kế stateless ở tầng xử lý request có thể giúp mở rộng nhiều worker, nhưng vẫn cần cơ chế truy cập DB và cache đúng về transaction, tính nhất quán và idempotency.

### 15.5. Khi nào trạng thái chia sẻ là lựa chọn hợp lý?

Trạng thái chia sẻ phù hợp khi có **ngữ nghĩa cần chia sẻ**, ví dụ:

- Registry các connection trong phạm vi tiến trình.
- Hàng đợi việc chung với cơ chế nhận việc.
- Cache có chính sách hết hạn và kiểm soát quyền.
- Bộ đếm, quota hoặc token bucket có owner/đồng bộ đúng.
- Cơ sở dữ liệu duy trì nguồn sự thật bền vững.

Câu hỏi là “**ai sở hữu và điều phối?**”, không phải “có thể loại bỏ mọi trạng thái không?”.

## 16. Từng bước cải tiến mã đang có nhiều phụ thuộc ngầm

Giả sử có một module cũ:

~~~python
DISCOUNT = 10
ORDERS = []
CLOCK = ...  # nguồn thời gian bị giấu

def create_order(subtotal):
    total = subtotal - subtotal * DISCOUNT // 100
    order = {"total": total, "created_at": CLOCK.now()}
    ORDERS.append(order)
    return order
~~~

Đoạn mã minh họa phụ thuộc vào ba trạng thái module: chính sách chiết khấu, đồng hồ và danh sách lưu đơn. Nó còn trả chính dictionary mới thêm vào `ORDERS`, cho phép caller sửa record được lưu mà không qua validation.

### 16.1. Bước 1 — Ghi lại hợp đồng và tác dụng phụ

Trước khi sửa, cần xác định:

- `subtotal` có phải số nguyên VND không âm?
- `DISCOUNT` có được phép thay đổi khi đang chạy không?
- Có bắt buộc mọi đơn hàng chứa `created_at` có timezone?
- `ORDERS` được chia sẻ cho toàn tiến trình hay chỉ một phiên?
- Mọi đơn có cần ID duy nhất không?
- Caller có được sửa record đã lưu không?
- Nếu lưu thất bại, hàm phải trả gì?
- Có cần transaction và chống tạo đơn trùng không?

Nếu chưa trả lời, việc chuyển mã sang class mới chỉ là **đổi hình dạng lỗi**.

### 16.2. Bước 2 — Tách phần tính thuần

~~~python
def calculate_payable(subtotal_vnd: int, discount_percent: int) -> int:
    if type(subtotal_vnd) is not int or subtotal_vnd < 0:
        raise ValueError("subtotal không hợp lệ")
    if type(discount_percent) is not int or not 0 <= discount_percent <= 100:
        raise ValueError("discount không hợp lệ")
    return subtotal_vnd - subtotal_vnd * discount_percent // 100
~~~

Hàm này không tự đọc global nào, có thể test tính tiền trên mọi trường hợp biên bằng số nguyên.

### 16.3. Bước 3 — Tiêm clock và repository

~~~python
from datetime import datetime, timezone

class FixedTime:
    def __init__(self, moment: datetime):
        self._moment = moment

    def now(self) -> datetime:
        return self._moment


class OrderRepository:
    def __init__(self):
        self._orders: list[dict] = []

    def save(self, order: dict) -> None:
        self._orders.append(dict(order))  # snapshot nông cho record scalar

    def count(self) -> int:
        return len(self._orders)


class OrderService:
    def __init__(self, repo: OrderRepository, clock, discount_percent: int):
        self._repo = repo
        self._clock = clock
        self._discount_percent = discount_percent

    def create(self, subtotal_vnd: int) -> dict:
        total = calculate_payable(subtotal_vnd, self._discount_percent)
        order = {"total_vnd": total, "created_at": self._clock.now()}
        self._repo.save(order)
        return dict(order)


clock = FixedTime(datetime(2026, 11, 29, tzinfo=timezone.utc))
repo = OrderRepository()
service = OrderService(repo, clock, discount_percent=10)

assert service.create(105)["total_vnd"] == 95
assert repo.count() == 1
~~~

Ví dụ này phù hợp để minh họa **phân tách dependency và trạng thái test**. Nhưng repository in-memory chưa hỗ trợ khóa, ID đơn, cập nhật đồng thời, lưu bền hoặc rollback. Vì record chỉ chứa các scalar/đối tượng datetime bất biến theo cách sử dụng này, bản sao nông tương đối rõ; nếu thêm cấu trúc con mutable, cần xem lại hợp đồng sao chép.

### 16.4. Bước 4 — Đưa composition vào ranh giới khởi động

Thay vì tạo `OrderRepository()` hay `SystemClock()` trong mọi phương thức nghiệp vụ, đưa việc lựa chọn triển khai vào **điểm khởi động của ứng dụng**. Môi trường sản xuất có thể dùng repository DB; test dùng fake; logic `calculate_payable` giữ nguyên.

Mỗi dependency nên có thời gian sống phù hợp:

- Config snapshot: có thể là một object dùng chung chỉ đọc.
- Clock: có thể là service stateless được chia sẻ.
- Repository DB: có thể là facade/pool chia sẻ, nhưng transaction/connection cụ thể cần scope đúng.
- Request context: không được rò giữa những request khác nhau.
- Cache: cần chính sách riêng về invalidation, concurrency và thời hạn.

### 16.5. Bước 5 — Giữ tương thích trong lúc chuyển đổi

Nếu module cũ có nhiều caller, có thể tạm giữ một **adapter** với API cũ nhưng chuyển dần dependency vào service được khởi tạo rõ. Sau đó:

1. Thêm kiểm thử hồi quy mô tả hành vi cũ cần bảo toàn.
2. Viết test cho core không phụ thuộc global.
3. Chuyển các caller theo từng nhóm.
4. Giảm nơi còn truy cập trực tiếp biến toàn cục.
5. Bỏ adapter khi không còn cần hoặc công bố thay đổi API theo phiên bản.

**Đừng “sửa” bằng cách thay một global dictionary thành một global singleton có 20 phương thức** mà không thay đổi quyền sở hữu, vòng đời, kiểm thử và ranh giới giao tiếp. Mục tiêu là giảm **phụ thuộc ngầm**, không chỉ làm code dài hơn.

## 17. Những sai lầm phổ biến và cách nhận diện

| Ngộ nhận hoặc lỗi | Hệ quả | Cách đánh giá hoặc sửa |
|---|---|---|
| “Biến global luôn sai” | Có thể bỏ mất cấu hình/pool chia sẻ hợp lý | Chia sẻ có chủ đích, owner/lifetime và ranh giới rõ |
| “Chỉ có biến global mới là phụ thuộc ngầm” | Bỏ sót clock, random, file, DB, môi trường | Liệt kê mọi nguồn dữ liệu ngoài tham số |
| “Đưa global vào singleton là đủ” | Nơi gọi vẫn phụ thuộc registry ẩn | Tiêm dependency qua composition root |
| “Tham số làm dữ liệu thread-safe” | Nhiều lời gọi vẫn tham chiếu cùng dict | Xác định owner và bảo vệ thao tác cập nhật |
| “Đã dùng `Lock` nên toàn hệ thống an toàn” | Khóa chỉ bảo vệ những chủ thể cùng dùng lock | Chọn đồng bộ theo phạm vi thật của nguồn sự thật |
| “Khóa từng câu lệnh là đủ” | Kiểm tra–ghi vẫn có khoảng tranh chấp | Bảo vệ cả chuyển trạng thái cần nguyên tử |
| “GIL tự làm mọi logic Python nguyên tử” | Dễ xuất hiện lost update và dữ liệu sai | Dựa vào hợp đồng đồng bộ, không vào giả định bytecode |
| “Có DB transaction thì cache cũng nhất quán” | Bản sao cache có thể cũ | Thiết kế invalidation và chính sách nhất quán |
| “Một cache global dùng chung mọi request là an toàn” | Rò dữ liệu tenant, quyền hoặc locale | Định nghĩa khóa, phạm vi và phân quyền |
| “Gán `copy = original` là đã sao chép” | Hai tên cùng object mutable | Phân biệt alias và copy |
| “Bản sao nông tách toàn bộ object graph” | Record lồng nhau vẫn bị sửa qua alias | Tạo bản sao đúng mức, hoặc dùng dữ liệu bất biến |
| “Trả tuple luôn bảo đảm immutable” | Tuple có thể chứa list/dict mutable | Kiểm tra tính bất biến của từng tầng |
| “Chỉ cần ghi `frozen=True`” | Object con vẫn có thể mutate | Định nghĩa bất biến sâu khi cần |
| “Đầu vào không đổi thì kết quả luôn giống” | Hàm còn đọc giờ, random hoặc DB | Tiêm snapshot/clock/nguồn dữ liệu phù hợp |
| “Dùng seed làm mã bảo mật an toàn” | RNG giả ngẫu nhiên có thể dự đoán | Tách nguồn mật mã và nguồn ngẫu nhiên kiểm thử |
| “Test fake PASS tức DB thật đúng” | Fake không mô hình hóa isolation/timeout | Kiểm thử tích hợp trên DB thật |
| “Test đa luồng PASS vài lần là đã chứng minh an toàn” | Không bao phủ mọi lịch thực thi | Kết hợp bất biến, đồng bộ và kiểm thử áp lực |
| “Timeout nghĩa là request không được thực hiện” | Retry có thể tạo tác dụng lặp | Cần idempotency và cơ chế xác nhận trạng thái |
| “JSON qua mạng là cùng object Python” | Hiểu nhầm cập nhật giữa tiến trình | Xem như serialize–transmit–parse và đồng bộ riêng |
| “Stateless nghĩa là không có trạng thái” | Bỏ qua DB/queue/remote state | Phân biệt trạng thái của request handler và nghiệp vụ |
| “Cứ copy mọi thứ sẽ an toàn và nhanh” | Tốn bộ nhớ, có thể vẫn chia sẻ tài nguyên | Chọn ownership/snapshot theo nhu cầu |
| “Callback trong lock không ảnh hưởng gì” | Deadlock, reentrancy, chờ lâu | Thiết kế lock scope và lời gọi phụ rõ ràng |
| “Chỉ cần có `request_id` thì sẽ không xử lý lặp” | Nhiều request cùng key vẫn có thể thực hiện hai lần | Lưu và kiểm soát nguyên tử kết quả idempotency |
| “Module che hết implementation là đủ giảm coupling” | Caller vẫn phụ thuộc vào global registry và hành vi ẩn | Công bố interface và lifecycle/dependency |
| “Cùng ID trong DB nghĩa là cùng tham chiếu bộ nhớ” | Snapshot không tự cập nhật | Phân biệt danh tính logic và object local |

**Tự kiểm tra nhanh:** Nếu một hàm có thể thất bại vì chạy sau hàm khác, hoặc hành vi đổi theo môi trường mà chữ ký không cho biết lý do, hãy rà soát trước tiên những **dependency không hiện diện trong hợp đồng**.

## 18. Bài luyện tập có lời giải định hướng

Các bài được sắp từ truy vết trạng thái đơn giản tới kiến trúc nhiều thành phần. Với mỗi bài, hãy xác định: **trạng thái nào đang được chia sẻ, thuộc ai, phụ thuộc nào bị ẩn, kết quả đúng cần bảo đảm gì, và cách kiểm tra/sửa**.

### Bài 1 — Cùng đối số, khác kết quả

~~~python
counter = 0

def next_id(prefix: str) -> str:
    global counter
    counter += 1
    return f"{prefix}-{counter}"

print(next_id("INV"))
print(next_id("INV"))
~~~

**Yêu cầu:** Dự đoán đầu ra; vì sao hàm không thuần? Có phải việc tạo ID có trạng thái luôn là lỗi?

**Hướng giải:** In `INV-1` rồi `INV-2`. Hàm đọc/sửa biến module `counter`. Đây không phải hàm thuần vì cùng `prefix` cho kết quả khác và có tác dụng phụ. Nhưng tạo ID liên tiếp có thể cần trạng thái; vấn đề là **owner, tính duy nhất, phạm vi tiến trình, tính bền vững và đồng thời**. Bộ đếm global trong một tiến trình không bảo đảm ID duy nhất giữa nhiều worker hoặc sau khi restart.

### Bài 2 — Truyền dependency tường minh

Cho:

~~~python
DISCOUNT_PERCENT = 10

def payable(price: int) -> int:
    return price - price * DISCOUNT_PERCENT // 100
~~~

**Yêu cầu:** Viết lại hàm sao cho phần tính chỉ phụ thuộc đối số.

**Hướng giải:**

~~~python
def payable(price: int, discount_percent: int) -> int:
    if type(price) is not int or price < 0:
        raise ValueError("price không hợp lệ")
    if type(discount_percent) is not int or not 0 <= discount_percent <= 100:
        raise ValueError("discount_percent không hợp lệ")
    return price - price * discount_percent // 100
~~~

Bên ngoài chọn giá trị chiết khấu theo chính sách rồi truyền vào; test phần tính không phải sửa biến global.

### Bài 3 — Test chạy riêng PASS, chạy chung FAIL

~~~python
visited = set()

def mark(x: str) -> None:
    visited.add(x)

def test_a():
    assert "P01" not in visited
    mark("P01")

def test_b():
    assert "P01" not in visited
~~~

**Yêu cầu:** Vì sao `test_b` có thể FAIL nếu chạy sau `test_a`? Đề xuất một hướng khắc phục không chỉ dựa vào xóa global thủ công.

**Hướng giải:** Hai test dùng chung `visited`; test A để lại trạng thái. Có thể tạo một `VisitedStore`/set riêng ở fixture mỗi test và **tiêm** vào hàm cần dùng. Việc dọn global trong setup/teardown cũng có thể dùng cho mã cũ, nhưng dễ bỏ sót hoặc gặp lỗi khi chạy song song.

### Bài 4 — Tham số có tự ngăn aliasing không?

~~~python
def set_flag(options: dict) -> None:
    options["debug"] = True

a = {"debug": False}
b = a
set_flag(a)
print(b["debug"])
~~~

**Yêu cầu:** Giá trị in ra? Việc đổi chữ ký từ dùng global sang nhận `options` có bảo đảm không có tác dụng phụ không?

**Hướng giải:** In `True` vì hai tên cùng tham chiếu dictionary mutable. Tiêm dependency làm đường phụ thuộc rõ hơn nhưng **không loại bỏ mutation**. Nếu hợp đồng cần tránh tác dụng phụ, hàm phải tạo dữ liệu mới hoặc nhận đối tượng bất biến/copy phù hợp.

### Bài 5 — Copy nông và object lồng nhau

~~~python
source = {"tags": ["new"], "paid": False}
copy_1 = source.copy()

copy_1["tags"].append("vip")
copy_1["paid"] = True
print(source)
~~~

**Hướng giải:** `source["tags"]` trở thành `["new","vip"]`, nhưng `source["paid"]` vẫn `False`. Bản sao nông tách dictionary ngoài, còn list trong trường `tags` vẫn chia sẻ. Nếu cần không thay đổi source ở mọi tầng, phải sao chép đủ sâu hoặc thiết kế giá trị bất biến.

### Bài 6 — Hàm đọc thời gian hiện tại

Một hàm `is_expired(expires_at)` gọi trực tiếp đồng hồ hệ thống.

**Yêu cầu:** Nêu ít nhất hai vấn đề kiểm thử và một cách refactor.

**Hướng giải:** Test gần thời điểm deadline dễ chập chờn; test phụ thuộc múi giờ/đồng hồ; khó mô phỏng thời điểm trong tương lai hoặc quá khứ. Có thể đổi thành `is_expired(expires_at, now)` để core thuần, hoặc tiêm `Clock` có fake trong test. Cần định nghĩa quy tắc múi giờ và so sánh chính xác.

### Bài 7 — Trạng thái mutable mặc định

~~~python
def collect(value: int, buffer: list[int] = []) -> list[int]:
    buffer.append(value)
    return buffer

x = collect(1)
y = collect(2)
print(x, y, x is y)
~~~

**Hướng giải:** Sau lời gọi thứ hai, cả `x` và `y` cùng là list `[1,2]`, và `x is y` là `True`. Đối số mặc định list được tạo một lần khi định nghĩa hàm. Sửa bằng mặc định `None` và tạo list mới hoặc thiết kế API sửa tại chỗ có hợp đồng rõ.

### Bài 8 — Có thể dùng lock ở phạm vi nào?

Một web service chạy bốn **tiến trình** trên hai máy chủ. Mỗi worker sở hữu một `threading.Lock` riêng, nhưng tất cả cùng thay đổi bảng `inventory` trong một DB.

**Yêu cầu:** Khóa của mỗi worker có bảo đảm không bán vượt tồn kho toàn hệ thống không?

**Hướng giải:** Không. Lock của từng tiến trình chỉ phối hợp những chủ thể cùng dùng lock đó. Các worker ở các tiến trình/máy khác vẫn có thể ghi đồng thời. Cần ràng buộc nghiệp vụ và transaction hoặc thao tác cập nhật có điều kiện ở **DB nguồn sự thật** hay cơ chế phối hợp tương đương.

### Bài 9 — Khóa sai phạm vi

~~~python
with lock:
    current = inventory["P01"]

if current >= 1:
    with lock:
        inventory["P01"] = current - 1
~~~

**Yêu cầu:** Vì sao hai khối lock riêng không đủ để bảo vệ bất biến?

**Hướng giải:** Sau khi thả khóa lần đầu, một luồng khác có thể cập nhật tồn kho; biến `current` trở nên cũ. Cần giữ cùng khóa qua toàn bộ bước **đọc–kiểm tra–cập nhật**, và mọi bên sửa cùng trạng thái cũng phải tuân thủ khóa ấy. Nếu nguồn thật là DB nhiều tiến trình, dùng primitive/transaction ở DB.

### Bài 10 — Phát hiện lost update

Một sản phẩm còn 1 đơn vị. Hai request cùng đọc 1, đều quyết định bán và đều ghi tồn kho 0.

**Yêu cầu:** Kết quả cuối 0 có chứng minh hệ thống đúng không?

**Hướng giải:** Không. Tồn kho cuối không âm nhưng hệ thống có thể xác nhận **hai đơn thành công** cho một đơn vị. Bất biến cần xét cả số đơn đã xác nhận và số lượng tồn kho; phép chuyển trạng thái phải nguyên tử. Chỉ kiểm tra một trường số dư sau cùng chưa đủ để phát hiện mọi sai lệch.

### Bài 11 — Cập nhật có điều kiện trong SQL

~~~sql
UPDATE inventory
SET stock = stock - :qty
WHERE product_id = :product_id
  AND stock >= :qty;
~~~

**Yêu cầu:** Ứng dụng cần làm gì trước và sau lệnh để kết luận đặt hàng thành công?

**Hướng giải:** Kiểm tra `qty` là số nguyên dương; thực thi trong bối cảnh giao dịch phù hợp; kiểm tra số dòng cập nhật, xử lý lỗi/rollback. Nếu cần tạo đơn hàng và giảm tồn kho cùng lúc, phối hợp bằng transaction và ràng buộc nhất quán; không gửi thông báo thành công trước khi trạng thái cần thiết được commit theo hợp đồng.

### Bài 12 — Cache thiếu một chiều khóa

Cache lưu thông báo hồ sơ theo `user_id`. Kết quả còn phụ thuộc `locale` và `role`. Hai request cùng user nhưng khác role nhận cùng bản cache.

**Yêu cầu:** Lỗi nằm ở đâu, có chỉ cần thêm `locale` và `role` vào key là đủ không?

**Hướng giải:** Cache key thiếu các yếu tố ảnh hưởng kết quả, có nguy cơ sai ngôn ngữ hoặc lộ dữ liệu quyền cao. Thêm các chiều cần thiết vào key là một phần; còn cần kiểm tra quyền ở tầng thích hợp, chính sách invalidation khi role thay đổi, giới hạn dữ liệu nhạy cảm và vòng đời cache.

### Bài 13 — Cache miss với giá trị None

~~~python
cache = {"x": None}
result = cache.get("x")
~~~

**Yêu cầu:** `result is None` có chứng minh khóa `x` vắng mặt không? Hãy phân biệt bằng mã.

**Hướng giải:** Không; `"x" in cache` là `True`. Có thể kiểm tra hiện diện trước, hoặc dùng sentinel:

~~~python
MISSING = object()
result = cache.get("x", MISSING)
assert result is not MISSING
assert result is None
~~~

### Bài 14 — Fake repository và tính đúng đồng thời

Một test `can_order(fake, "P01", 2)` trả đúng khi fake có 3 đơn vị tồn kho.

**Yêu cầu:** Test này chứng minh gì và chưa chứng minh gì?

**Hướng giải:** Nó chứng minh **quy tắc quyết định tại trạng thái đọc được** theo fake và ca test, nhưng không chứng minh thao tác đặt hàng trên DB thật có transaction đúng, chịu được cạnh tranh, timeout hoặc rollback. Cần kiểm thử integration/concurrency ở adapter DB, đồng thời lập luận bất biến.

### Bài 15 — HTTP JSON không phải cùng object

Client gửi `{"items":[1,2]}` lên server. Server giải mã và thêm 3 vào danh sách.

**Yêu cầu:** Danh sách trong bộ nhớ client có tự đổi không? Vì sao?

**Hướng giải:** Thông thường không. Dữ liệu được serialize qua network rồi parse thành object khác ở server. Client chỉ cập nhật nếu nhận response/event và có logic áp dụng thay đổi. Cùng dữ liệu hoặc cùng ID nghiệp vụ không phải cùng object memory.

### Bài 16 — Retry thanh toán

Server đã ghi giao dịch, nhưng response bị mất. Client gửi lại request.

**Yêu cầu:** Vì sao callback xử lý mỗi request chạy đúng chưa bảo đảm nghiệp vụ đúng? Đề xuất một cơ chế.

**Hướng giải:** Nếu mỗi request tạo thêm giao dịch, hiệu ứng nghiệp vụ xảy ra hai lần. Dùng idempotency key và bảng/record lưu trạng thái xử lý với ràng buộc nguyên tử, đối chiếu cùng nội dung yêu cầu và quy tắc retry. Nếu nhiều request cùng key đến đồng thời, cơ chế phải xử lý tranh chấp chứ không chỉ `if key in seen` rồi ghi sau.

### Bài 17 — View chỉ đọc hay snapshot?

Một service cung cấp `get_settings()` dưới hai dạng: read-only view của object cấu hình hiện tại, hoặc bản snapshot bất biến tại thời điểm gọi.

**Yêu cầu:** Hai phương án khác nhau gì khi cấu hình được cập nhật?

**Hướng giải:** Read-only view có thể cấm caller sửa qua view nhưng vẫn **phản ánh cập nhật** từ owner. Snapshot giữ giá trị theo một thời điểm, giúp các bước nghiệp vụ dùng cùng phiên bản, nhưng cần chi phí tạo/lưu snapshot. Chọn theo yêu cầu nhất quán và ranh giới cập nhật.

### Bài 18 — Test có phụ thuộc thứ tự

Một test thay đổi biến môi trường `MODE="test"` rồi không khôi phục; test sau kiểm tra hành vi mặc định.

**Yêu cầu:** Nêu hai cách cải thiện.

**Hướng giải:** Tiêm cấu hình qua object khởi tạo riêng cho test, thay vì đọc `os.environ` ở mọi hàm. Nếu cần thử chính chức năng đọc môi trường, dùng fixture/monkeypatch có **khôi phục sau test** và kiểm tra phạm vi tác động; tránh chạy các test sửa cùng process environment song song khi không có cô lập thích hợp.

### Bài 19 — Đánh đổi chi phí copy và chia sẻ

Một API nhận list gồm một triệu record và cần tính tổng cột số nguyên mà không sửa dữ liệu.

**Yêu cầu:** Có nhất thiết phải dùng `deepcopy` trước khi tính tổng? Vì sao?

**Hướng giải:** Không nhất thiết. Nếu dữ liệu được giữ ổn định trong thời gian tính theo hợp đồng, có thể chỉ đọc một lượt \(O(n)\) và không tạo bản sao. `deepcopy` tăng chi phí thời gian/bộ nhớ theo dữ liệu; tuy nhiên nếu có chủ thể khác sửa đồng thời, phải giải quyết tính nhất quán bằng snapshot, đồng bộ hoặc cơ chế đọc phù hợp, không chỉ dựa vào ý định “không sửa trong hàm”.

### Bài 20 — Đưa dependency về composition root

Một lớp `ReportService` trong constructor tự lấy `DatabaseClient.instance()`, `SystemClock.now()` và `GlobalConfig.current()`.

**Yêu cầu:** Chỉ ra ít nhất ba dependency và gợi ý thiết kế thay thế.

**Hướng giải:** Phụ thuộc vào DB client/singleton, clock, và cấu hình; ngoài ra có thể có logger, filesystem hoặc network. Tạo các interface/giá trị phù hợp (repository, clock, config snapshot) ở composition root rồi truyền vào constructor. Test sử dụng fake DB, fixed clock và config riêng. Việc tiêm dependency không thay kiểm chứng transaction và lỗi mạng.

## 19. Tổng kết và checklist

Một chương trình dễ bảo trì không cần loại bỏ toàn bộ trạng thái; nó cần làm cho **trạng thái và những tác dụng phụ quan trọng trở nên dễ nhìn, dễ kiểm soát và đúng phạm vi sở hữu**.

Năm nguyên tắc cốt lõi:

1. **Công bố dependency:** giá trị, thời gian, cấu hình, nguồn dữ liệu và dịch vụ mà hàm cần dùng nên xuất hiện trong hợp đồng hoặc được cấp rõ qua object/component.
2. **Đặt trạng thái đúng scope:** cục bộ, theo request, theo đối tượng, theo tiến trình hay toàn hệ thống; không dùng global cho dữ liệu đáng ra thuộc một người dùng hoặc giao dịch.
3. **Bảo vệ bất biến khi cập nhật:** kiểm tra và thay đổi phải được phối hợp nguyên tử theo phạm vi nguồn sự thật; tiêm dependency không tự làm điều đó.
4. **Tách logic khỏi tác dụng phụ:** functional core giúp kiểm thử quy tắc; imperative shell quản lý I/O, giao dịch, mạng và vòng đời tài nguyên.
5. **Kiểm thử độc lập và đo chi phí:** giả lập clock/repository nơi phù hợp; test transaction thật, đồng thời và lỗi ngoài; đánh đổi copy, lock, cache và độ trễ đúng theo mục tiêu.

Checklist trước khi hoàn thành một hàm hoặc mô-đun:

- [ ] Có biết **mọi trạng thái** mà kết quả phụ thuộc, kể cả clock, random, env, cache, file, DB?
- [ ] Những dependency quan trọng đã **tường minh trong tham số, constructor hoặc hợp đồng**?
- [ ] Đã biết **ai sở hữu** trạng thái, ai được đọc/sửa, và khi nào trạng thái hết hiệu lực?
- [ ] Trạng thái có được đặt trong **scope nhỏ nhất đáp ứng nhu cầu chia sẻ**?
- [ ] Có vô tình dùng **module global, singleton, default mutable** giữa các test/request không?
- [ ] Hàm có **mutation** hoặc trả object nội bộ mutable cho caller không? Điều đó có được công bố?
- [ ] Bản sao là **shallow/deep/snapshot/view**? Các object con có còn chia sẻ?
- [ ] Đã viết **bất biến trạng thái** và kiểm tra tiền/hậu điều kiện cập nhật?
- [ ] Nếu có concurrency, bước đọc–kiểm tra–ghi đã có cơ chế **atomicity** đúng phạm vi chưa?
- [ ] Lock đang bảo vệ một object, một tiến trình hay nguồn sự thật đa tiến trình?
- [ ] Nếu dùng DB, transaction/constraint/row count/retry có đáp ứng nghiệp vụ không?
- [ ] Nếu dùng cache, khóa và phạm vi đã bao gồm **role/tenant/locale/version** khi cần?
- [ ] Cache có quy tắc **TTL, invalidation, dữ liệu cũ và giá trị null** không?
- [ ] Nếu qua mạng, đã xét **serialization, timeout, retry, idempotency và thông điệp lặp**?
- [ ] Đã tạo **fixture riêng, fake clock và fake repository** cho unit test khi phù hợp?
- [ ] Kiểm thử tích hợp có kiểm tra adapter thật, DB transaction, dữ liệu cạnh tranh?
- [ ] Đã phân tích chi phí của **copy, lock, I/O và vòng đời resource**?
- [ ] Những nơi cần chia sẻ có owner hoặc interface được định nghĩa rõ thay vì registry ẩn?

**Kết luận:** Phụ thuộc ngầm khiến một hàm có thể thay đổi hành vi vì những yếu tố không xuất hiện trong lời gọi; trạng thái dùng chung không được kiểm soát khiến chương trình khó kiểm thử, khó suy luận và dễ sai khi chạy đồng thời. Giải pháp không chỉ là bỏ từ khóa `global`, mà là **thiết kế lại quan hệ giữa trạng thái, chủ sở hữu, dependency, thao tác chuyển trạng thái và ranh giới I/O**. Khi những quan hệ này được nêu rõ, ta có thể chứng minh từng quy tắc nghiệp vụ, kiểm thử trong môi trường lặp lại, kiểm soát hiệu năng và xây dựng các mô-đun phối hợp đáng tin cậy.
