# Đa hình tham số, kiểu con và tái sử dụng theo hợp đồng

Một thư viện cho nền tảng học tập cần xử lý danh sách bài học, học viên, kết quả kiểm tra và thông báo. Ta có nên viết một hàm tìm phần tử đầu tiên cho **mỗi loại dữ liệu**, hay có thể tạo một hàm tổng quát mà vẫn giữ thông tin kiểu? Nếu hai lớp đều có phương thức `save()`, một dịch vụ có thể dùng chúng thay thế nhau không? Và liệu việc một lớp **kế thừa** lớp khác đã đủ bảo đảm mọi chương trình sử dụng lớp cha đều chạy đúng?

Ba khái niệm giúp trả lời là **đa hình tham số** (*parametric polymorphism*), **kiểu con** (*subtyping*) và **tái sử dụng theo hợp đồng** (*contract-based reuse*).

- **Đa hình tham số** giúp viết thuật toán hoặc cấu trúc dữ liệu một lần cho nhiều kiểu, đồng thời bảo toàn những quan hệ kiểu cần thiết giữa đầu vào và đầu ra.
- **Đa hình kiểu con** cho phép mã làm việc với một giao diện trừu tượng và nhận những hiện thực tương thích của giao diện đó.
- **Hợp đồng hành vi** xác định **điều gì phải đúng**, không chỉ **phương thức có tên gì**. Một hiện thực thay thế phải đáp ứng các kỳ vọng mà người gọi đã được hứa.

Bài thuộc chương **Ngôn ngữ lập trình** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Phạm vi module là xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; đồng thời kết nối kiến thức với chương trình trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế. Phần mã minh họa sử dụng **Python 3.10+** và cách diễn đạt kiểu tĩnh của `typing`; các nguyên tắc về thay thế và hợp đồng còn áp dụng cho nhiều ngôn ngữ khác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **đa hình tham số**, **đa hình kiểu con** và **đa hình theo nạp chồng** (*ad-hoc/overloading*).
2. Viết hàm generic bằng `TypeVar`, `Generic`, `Sequence` và giữ được quan hệ giữa kiểu phần tử đầu vào với kiểu kết quả.
3. Giải thích sự khác nhau giữa `Any`, `object`, `T` và một **kiểu hợp/union**; tránh làm mất thông tin kiểu không cần thiết.
4. Phân biệt **kế thừa**, **kiểu con danh nghĩa** (*nominal subtyping*) và **kiểu con cấu trúc** (*structural subtyping*).
5. Tạo và sử dụng `Protocol`, lớp trừu tượng và các giao diện chỉ có những thao tác thực sự cần.
6. Hiểu **hiệp biến**, **nghịch biến**, **bất biến** của tham số kiểu; biết vì sao container mutable thường không hiệp biến.
7. Diễn giải **nguyên lý thay thế Liskov** (LSP): không thắt chặt tiền điều kiện, không làm yếu hậu điều kiện, bảo toàn bất biến và quy ước lỗi/tác động phụ.
8. Phát hiện thiết kế “đúng chữ ký nhưng sai hành vi” bằng phản ví dụ, phép thử hợp đồng và thay thế dependency.
9. Thiết kế một repository generic và nhiều adapter để tái sử dụng logic tiến độ học tập.
10. Phân biệt bảo đảm của bộ kiểm tra kiểu tĩnh với kiểm chứng khi chạy và với các thuộc tính của hệ thống như giao dịch, đồng thời, hiệu năng.

## 2. Tại sao chương trình cần đa hình?

**Đa hình** (*polymorphism*) là khả năng một giao diện hoặc một biểu thức chương trình được dùng trong nhiều ngữ cảnh kiểu hay nhiều hiện thực phù hợp. Mục đích không chỉ là tránh lặp mã: đa hình giúp biểu diễn **một quy tắc chung** mà không gắn chặt với các chi tiết không liên quan.

Giả sử có hai hàm:

```python
def first_lesson(values: list[str]) -> str:
    return values[0]


def first_score(values: list[int]) -> int:
    return values[0]
```

Hai hàm có cùng thuật toán: lấy phần tử ở chỉ số 0. Điểm khác nhau chỉ là **kiểu phần tử**. Nếu có hàng chục loại dữ liệu, viết mỗi kiểu một bản không tạo thêm tri thức thuật toán mà tăng chi phí bảo trì.

Với **đa hình tham số**, ta có thể mô tả một hàm duy nhất:

```python
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def first(values: Sequence[T]) -> T:
    if not values:
        raise ValueError("Cần ít nhất một phần tử")
    return values[0]


lesson: str = first(["logic", "algorithm"])
score: int = first((70, 90))

assert lesson == "logic"
assert score == 70
```

Tham số kiểu `T` có ý nghĩa quan trọng: **đầu ra là cùng kiểu phần tử mà `values` chứa**, chứ không chỉ là “một đối tượng bất kỳ”. Nếu đầu vào là `Sequence[str]`, công cụ phân tích kiểu có thể suy luận kết quả là `str`.

### 2.1. Tổng quát nhưng không vô điều kiện

Hàm trên giả định đầu vào hỗ trợ `len` hoặc kiểm tra rỗng và truy cập phần tử bằng chỉ số 0. Nó **không** nhận mọi đối tượng chỉ vì tên `T` xuất hiện: `Sequence[T]` là một **ràng buộc giao diện**.

Ngoài ra, hàm chỉ đáp ứng hợp đồng với dãy **không rỗng**. Sự tổng quát về kiểu phần tử **không làm biến mất tiền điều kiện**.

## 3. Ba hình thức đa hình thường gặp

| Hình thức | Ý tưởng | Ví dụ |
| --- | --- | --- |
| **Đa hình tham số** | Một định nghĩa dùng tham số kiểu, không cần biết trước kiểu cụ thể | `first(Sequence[T]) -> T` |
| **Đa hình kiểu con** | Đối tượng của kiểu con được dùng nơi yêu cầu kiểu/giao diện cha | `notify(sender: Sender)` nhận nhiều adapter |
| **Đa hình theo nạp chồng / ad-hoc** | Cùng tên thao tác được định nghĩa theo những kiểu hoặc phép toán cụ thể | Phép `+` trên số và chuỗi có ý nghĩa khác nhau |

Chúng có thể cùng xuất hiện. Một hàm generic có thể yêu cầu phần tử thỏa một giao diện, và một toán tử bên trong có thể có nhiều hiện thực tùy loại dữ liệu.

### 3.1. Nạp chồng cú pháp và nạp chồng hàm không hoàn toàn giống nhau

Trong Python:

```python
assert 2 + 3 == 5
assert "a" + "b" == "ab"
```

Ký hiệu `+` được hiện thực khác nhau theo kiểu toán hạng. Đây là ví dụ **ad-hoc polymorphism** ở góc nhìn ngữ nghĩa. Ở những ngôn ngữ như Java, tên phương thức còn có thể được **overload** theo danh sách tham số. Python không tự chọn giữa nhiều `def` cùng tên dựa trên chữ ký theo cách Java làm; định nghĩa tên lại thông thường **ghi đè liên kết tên trước đó**.

### 3.2. Đừng đồng nhất mọi đa hình với kế thừa lớp

Một hàm `first[T]` không cần phân cấp lớp `Animal → Dog → Cat`. Ngược lại, một dịch vụ sử dụng `Protocol` có thể nhận đối tượng từ những lớp **không kế thừa cùng một lớp cơ sở**. Tính tái sử dụng có thể đến từ **quan hệ kiểu**, **giao diện** hoặc **ràng buộc hành vi**, không nhất thiết từ việc chia sẻ mã trong lớp cha.

## 4. Đa hình tham số: quan hệ kiểu được giữ qua hàm

Một hàm generic thường có những phần không phụ thuộc kiểu phần tử: lấy phần tử, đổi vị trí, đếm, ánh xạ hoặc quản lý một container. Tham số kiểu giúp phát biểu những **quan hệ cần giữ**, thay vì chỉ nói “đầu vào có thể là bất cứ thứ gì”.

### 4.1. Chọn phần tử cuối của dãy

```python
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def last(items: Sequence[T]) -> T:
    if len(items) == 0:
        raise ValueError("Dãy phải không rỗng")
    return items[-1]


assert last(["cs-01", "logic-01"]) == "logic-01"
assert last((4, 8, 12)) == 12
```

Không có nhánh `if isinstance(items[0], str)` hoặc phân loại theo kiểu cụ thể, bởi thuật toán **không cần biết** phần tử là chuỗi, số hay một bản ghi.

### 4.2. Đổi vị trí hai phần tử

```python
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def swap_first_two(items: Sequence[T]) -> tuple[T, T]:
    if len(items) < 2:
        raise ValueError("Cần ít nhất hai phần tử")
    return items[1], items[0]


assert swap_first_two([1, 2]) == (2, 1)
assert swap_first_two(["A", "B"]) == ("B", "A")
```

Kết quả giữ mối liên hệ: **cả hai phần tử vẫn có kiểu T của dãy đầu vào**. Hàm không sửa `items` và chỉ trả cặp mới; tổng quát về kiểu không đòi hỏi đối tượng đầu vào khả biến.

### 4.3. `map` biến đầu vào kiểu T thành đầu ra kiểu U

```python
from collections.abc import Callable, Iterable
from typing import TypeVar

T = TypeVar("T")
U = TypeVar("U")


def map_values(
    items: Iterable[T],
    transform: Callable[[T], U],
) -> list[U]:
    return [transform(item) for item in items]


lengths: list[int] = map_values(
    ["logic", "data"],
    len,
)
assert lengths == [5, 4]

labels: list[str] = map_values(
    [1, 2, 3],
    lambda x: f"lesson-{x}",
)
assert labels == ["lesson-1", "lesson-2", "lesson-3"]
```

Hàm `map_values` diễn đạt quan hệ **T đầu vào, U đầu ra**. Nếu chỉ ghi `object` cho cả hai, ta không nói được dữ liệu kết quả phụ thuộc kiểu trả của `transform` như thế nào.

## 5. `T`, `object`, `Any` và union có nghĩa khác nhau

Các kiểu rộng không phải là từ đồng nghĩa.

| Cách ghi | Ý nghĩa trọng tâm | Hệ quả |
| --- | --- | --- |
| `object` | Bất kỳ đối tượng Python nào | Không giả định đối tượng có thuộc tính chuyên biệt |
| `Any` | Vùng bỏ qua đáng kể kiểm tra kiểu tĩnh | Linh hoạt nhưng dễ che giấu lỗi |
| `T = TypeVar("T")` | Một biến kiểu được ràng buộc nhất quán ở các vị trí dùng T | Giữ quan hệ giữa đầu vào và đầu ra |
| `Union[int, str]` | Giá trị thuộc một trong các kiểu được nêu | Cần xử lý phù hợp từng trường hợp |
| `Sequence[T]` | Dãy có giao diện đọc theo chỉ số, phần tử kiểu T | Không cần biết kiểu container cụ thể |

### 5.1. Một hàm trả `object` mất quan hệ kiểu

```python
from collections.abc import Sequence


def first_as_object(values: Sequence[object]) -> object:
    return values[0]


value: object = first_as_object(["a", "b"])
```

Người gọi biết `value` là một đối tượng, nhưng không biết **tĩnh** rằng nó là chuỗi nếu chỉ dựa vào chữ ký của hàm. Ngược lại, `first(Sequence[T]) -> T` cho phép giữ mối quan hệ kiểu qua lời gọi.

### 5.2. `Any` là công cụ thoát kiểm tra, không phải tham số generic

```python
from typing import Any


def identity_any(value: Any) -> Any:
    return value
```

Chữ ký trên không diễn đạt chặt chẽ rằng kiểu trả phải **trùng với kiểu đầu vào** đối với bộ kiểm tra kiểu. Nó cho phép nhiều thao tác có thể sai mà kiểm tra tĩnh không phát hiện.

Một hàm generic diễn đạt rõ hơn:

```python
from typing import TypeVar

T = TypeVar("T")


def identity(value: T) -> T:
    return value


assert identity("abc") == "abc"
assert identity(123) == 123
```

### 5.3. Union là tập lựa chọn, không phải lời hứa “cùng kiểu”

```python
def normalize_id(value: int | str) -> str:
    return str(value)


assert normalize_id(12) == "12"
assert normalize_id("12") == "12"
```

Đầu vào chấp nhận số hoặc chuỗi, nhưng đầu ra **luôn là chuỗi**. Đây không phải hàm `T -> T`. Nếu thay union bằng TypeVar mà không xét điều hàm thực sự làm, chữ ký sẽ gây hiểu nhầm.

## 6. Generics cho cấu trúc dữ liệu: `Generic[T]`

Tham số kiểu không chỉ xuất hiện trong hàm. Ta cũng có thể viết một container lưu các giá trị cùng một kiểu T, rồi dùng T trong những thao tác đọc và ghi.

```python
from typing import Generic, TypeVar

T = TypeVar("T")


class Stack(Generic[T]):
    def __init__(self) -> None:
        self._items: list[T] = []

    def push(self, value: T) -> None:
        self._items.append(value)

    def pop(self) -> T:
        if not self._items:
            raise IndexError("Stack rỗng")
        return self._items.pop()

    def __len__(self) -> int:
        return len(self._items)


strings: Stack[str] = Stack()
strings.push("cs-01")
strings.push("logic-01")
assert strings.pop() == "logic-01"
assert strings.pop() == "cs-01"
assert len(strings) == 0

numbers: Stack[int] = Stack()
numbers.push(1)
numbers.push(2)
assert numbers.pop() == 2
```

Thuật toán `push/pop` giống nhau; kiểu T cho phép phân biệt **Stack[str]** với **Stack[int]** ở tầng công cụ phân tích kiểu. Cơ chế kiểm tra kiểu tĩnh có thể cảnh báo khi gọi `strings.push(42)`, nhưng Python **không tự kiểm tra tất cả tham số kiểu ở runtime**.

### 6.1. Phân tích độ phức tạp

Với `list` của Python:

- `push` thường `O(1)` khấu hao cho thao tác thêm cuối.
- `pop` ở cuối thường `O(1)`.
- `len` thường `O(1)`.
- Bộ nhớ lưu trữ `O(n)` khi có n phần tử.

Việc thêm `Generic[T]` hoặc annotation **không biến thuật toán thành nhanh hơn về mặt tiệm cận**. Chi phí phụ thuộc vào cấu trúc dữ liệu và cách hiện thực; tham số kiểu chủ yếu giúp **mô hình hóa và kiểm tra giao diện**.

### 6.2. Đừng dùng generics nếu kiểu không thực sự biến thiên

Nếu lớp chỉ quản lý các bài học có `lesson_id: str` và không có nhu cầu thay thế kiểu đối tượng khác, một lớp thông thường có trường rõ ràng có thể dễ hiểu hơn `Generic[T]` với T không cần thiết.

Một tham số generic có ích khi **quan hệ kiểu của nó xuất hiện trong nhiều vị trí** hoặc ứng dụng thực sự cần nhiều loại hiện thực cùng một thuật toán/giao diện.

## 7. Ràng buộc tham số kiểu: thao tác nào được phép?

Hàm `first` có thể nhận phần tử bất kỳ vì chỉ cần lấy phần tử ra. Nhưng một hàm gọi `close()` hoặc `read()` trên phần tử phải yêu cầu **khả năng tương ứng**.

### 7.1. Giới hạn kiểu theo giao diện bằng `Protocol`

```python
from typing import Protocol, TypeVar


class Closable(Protocol):
    def close(self) -> None:
        ...


TClosable = TypeVar("TClosable", bound=Closable)


def close_and_return(resource: TClosable) -> TClosable:
    resource.close()
    return resource


class MemoryStream:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


stream = MemoryStream()
same_stream = close_and_return(stream)

assert same_stream is stream
assert stream.closed is True
```

`TClosable` giữ kiểu cụ thể của đầu vào ở kết quả, còn `bound=Closable` bảo đảm **theo mô hình kiểu tĩnh** rằng đối tượng cung cấp phương thức `close()` phù hợp. Một đối tượng không có `close()` không đáp ứng giao diện.

Lưu ý: tên `close_and_return` chỉ minh họa khả năng gọi phương thức. Trong chương trình thật, **gọi `close()` có tác động phụ** và không phải tài nguyên nào cũng cho phép thao tác khác sau khi đóng. Hợp đồng của tài nguyên cần quy định điều đó.

### 7.2. Ràng buộc theo tập kiểu lựa chọn

Một `TypeVar` cũng có thể nêu các kiểu được phép:

```python
from typing import TypeVar

Text = TypeVar("Text", str, bytes)


def mirror(value: Text) -> Text:
    return value + value


assert mirror("ab") == "abab"
assert mirror(b"ab") == b"abab"
```

Điều này minh họa một tập lựa chọn kiểu **str hoặc bytes** với quan hệ giữ kiểu kết quả. Tuy nhiên, thiết kế và khả năng suy luận TypeVar có giới hạn ở các trường hợp phức tạp, ví dụ các kiểu con đặc biệt; khi API có những chế độ hoạt động riêng, đôi khi **overload** hoặc các hàm có tên khác nhau rõ hơn.

## 8. Kiểu con là quan hệ thay thế trong ngữ cảnh kiểu

Nếu `Dog` là kiểu con của `Animal` theo hệ thống kiểu đang xét, một biểu thức có kiểu `Dog` có thể được dùng ở vị trí yêu cầu `Animal` (miễn tuân thủ các quy tắc kiểu và hợp đồng).

```python
class Animal:
    def speak(self) -> str:
        return "..."


class Dog(Animal):
    def speak(self) -> str:
        return "gâu"


class Cat(Animal):
    def speak(self) -> str:
        return "meo"


def animal_sound(animal: Animal) -> str:
    return animal.speak()


assert animal_sound(Dog()) == "gâu"
assert animal_sound(Cat()) == "meo"
```

`animal_sound` chỉ phụ thuộc vào **giao diện `speak() -> str`** của `Animal`. Nó không cần kiểm tra `if type(animal) is Dog` để quyết định phương thức nào được gọi; cơ chế điều phối phương thức của đối tượng thực hiện điều đó.

### 8.1. “Kiểu con” và “lớp con” không phải từ đồng nghĩa tuyệt đối

- **Kế thừa lớp** là cơ chế tổ chức mã và quan hệ lớp của một ngôn ngữ.
- **Kiểu con** là quan hệ mà hệ thống kiểu chấp nhận cho việc sử dụng đối tượng ở một vị trí yêu cầu kiểu khác.
- **Thay thế hành vi** là yêu cầu mạnh hơn: đối tượng thay thế phải đáp ứng những kỳ vọng người gọi có quyền dựa vào.

Một lớp con có thể kế thừa tên phương thức nhưng thực hiện theo cách **vi phạm hợp đồng**. Ngược lại, hai lớp không kế thừa nhau vẫn có thể đáp ứng cùng **giao diện cấu trúc**.

### 8.2. Không giả định mọi ngôn ngữ xử lý subtyping như nhau

Một số ngôn ngữ nhấn mạnh **nominal subtyping** (quan hệ được khai báo thông qua `extends/implements`), số khác hỗ trợ **structural subtyping** (dựa vào hình dạng giao diện). Quy tắc về kế thừa, visibility, generics và variance cũng khác nhau. Bài sẽ dùng Python `Protocol` để minh họa kiểu con cấu trúc, không khẳng định đây là mô hình duy nhất.

## 9. Kiểu con danh nghĩa và cấu trúc

### 9.1. Kiểu con danh nghĩa (*nominal subtyping*)

Một lớp được xem là hiện thực giao diện vì nó **khai báo quan hệ** với giao diện/lớp cha, tùy quy tắc ngôn ngữ.

Trong Python, kế thừa một lớp cơ sở là một cách tạo quan hệ danh nghĩa:

```python
class NotificationSender:
    def send(self, recipient: str, message: str) -> None:
        raise NotImplementedError


class ConsoleSender(NotificationSender):
    def send(self, recipient: str, message: str) -> None:
        print(f"To {recipient}: {message}")
```

`ConsoleSender` kế thừa rõ ràng `NotificationSender`. Nhưng việc lớp cha có một phương thức ném lỗi ở runtime là **một quy ước thủ công**, không phải một cơ chế kiểm tra trừu tượng chặt chẽ.

### 9.2. Kiểu con cấu trúc với `Protocol`

```python
from typing import Protocol


class Sender(Protocol):
    def send(self, recipient: str, message: str) -> None:
        ...


class RecordingSender:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send(self, recipient: str, message: str) -> None:
        self.sent.append((recipient, message))


def notify(
    sender: Sender,
    recipient: str,
    message: str,
) -> None:
    sender.send(recipient, message)


fake = RecordingSender()
notify(fake, "sv-01", "Bạn đã hoàn thành bài học")

assert fake.sent == [
    ("sv-01", "Bạn đã hoàn thành bài học")
]
```

`RecordingSender` **không cần kế thừa `Sender`** để đáp ứng `Protocol` ở tầng kiểm tra kiểu cấu trúc, miễn là phương thức có chữ ký tương thích.

### 9.3. Duck typing khi chạy khác với static structural typing

Python thường dùng nguyên tắc “nếu đối tượng cung cấp hành vi cần thiết thì dùng”. Trong runtime, `notify` gọi `sender.send(...)`; nếu đối tượng không có phương thức đó, sẽ phát sinh lỗi thích hợp.

`Protocol` mang lại **tài liệu hóa và khả năng kiểm tra tĩnh**, không tự bảo đảm kiểm tra sâu mọi tham số và hậu điều kiện lúc chạy. **Duck typing** là cách viết mã dựa vào hành vi sẵn có; **structural typing** là cách mô hình quan hệ kiểu bằng giao diện cấu trúc.

### 9.4. `@runtime_checkable` không phải kiểm thử hợp đồng

```python
from typing import Protocol, runtime_checkable


@runtime_checkable
class HasClose(Protocol):
    def close(self) -> None:
        ...


class SocketLike:
    def close(self) -> None:
        pass


assert isinstance(SocketLike(), HasClose)
```

Kiểm tra runtime đối với protocol kiểu này chủ yếu xác nhận **sự hiện diện của thành viên**; không kiểm tra đầy đủ kiểu tham số, kiểu trả về hoặc ngữ nghĩa `close()`. Đừng dùng `isinstance(obj, HasClose)` để kết luận đối tượng **đóng tài nguyên đúng, an toàn luồng hay không thất bại**.

## 10. Lớp trừu tượng, Protocol và lựa chọn giao diện

Python hỗ trợ lớp trừu tượng bằng `abc.ABC` và `@abstractmethod`:

```python
from abc import ABC, abstractmethod


class Storage(ABC):
    @abstractmethod
    def read(self, key: str) -> bytes:
        raise NotImplementedError


class InMemoryStorage(Storage):
    def __init__(self) -> None:
        self._data: dict[str, bytes] = {}

    def read(self, key: str) -> bytes:
        return self._data[key]

    def put(self, key: str, value: bytes) -> None:
        self._data[key] = value


storage: Storage = InMemoryStorage()
assert isinstance(storage, Storage)
```

`ABC` có thể yêu cầu các lớp con triển khai những phương thức trừu tượng **trước khi khởi tạo**, trong khi `Protocol` thuận tiện cho các đối tượng từ lớp độc lập chỉ cần khớp giao diện. Nhưng cả hai **không chứng minh được hợp đồng nghiệp vụ** chỉ bằng chữ ký.

### 10.1. Chọn công cụ theo nhu cầu

| Nhu cầu | Một lựa chọn có thể phù hợp | Lưu ý |
| --- | --- | --- |
| Chỉ cần hành vi đọc dữ liệu | `Protocol` nhỏ có `read` | Không kéo cả API ghi/xóa nếu không cần |
| Các lớp con có logic chung và kiểm soát họ lớp | `ABC` và kế thừa | Có thể tạo coupling với triển khai cha |
| Hàm tổng quát chỉ giữ phần tử | `TypeVar` và `Sequence[T]` | Không cần tạo class hierarchy |
| Cần nhiều hiện thực có thể thay thế | Protocol/ABC + kiểm thử hợp đồng | Chữ ký đúng chưa đủ |
| Chỉ có một hiện thực đơn giản, ít thay đổi | Một hàm/lớp cụ thể | Tránh tạo nhiều lớp trừu tượng vô ích |

### 10.2. Giao diện hẹp giảm giả định

Nếu một hàm chỉ cần `read(key)`, đừng yêu cầu interface toàn diện bao gồm `delete`, `commit`, `rollback`, `replicate`. Một interface hẹp giúp:

- Viết fake cho kiểm thử nhanh hơn.
- Dễ tạo adapter từ nhiều hệ thống.
- Giảm số hành vi mà mọi hiện thực phải hỗ trợ.
- Giảm khả năng một lớp “giả hỗ trợ” bằng cách ném `NotImplementedError` cho những thao tác bắt buộc.

Tính tái sử dụng **tăng** khi hợp đồng vừa đủ cho nhu cầu, chứ không phải khi giao diện phình ra để chứa mọi khả năng có thể tưởng tượng.

## 11. Động lực của hiệp biến, nghịch biến và bất biến

Cho `Dog` là kiểu con của `Animal`. Câu hỏi: có thể xem `Container[Dog]` như `Container[Animal]` không?

Đáp án phụ thuộc **Container sử dụng tham số kiểu T như thế nào**.

- **Hiệp biến** (*covariant*): nếu Dog là kiểu con của Animal, `Container[Dog]` cũng là kiểu con của `Container[Animal]`.
- **Nghịch biến** (*contravariant*): quan hệ bị đảo chiều; kiểu nhận đầu vào rộng hơn có thể dùng ở nơi cần xử lý đầu vào hẹp hơn.
- **Bất biến** (*invariant*): `Container[Dog]` và `Container[Animal]` không được coi là thay thế cho nhau chỉ vì Dog <: Animal.

### 11.1. Vì sao danh sách khả biến thường bất biến theo kiểu phần tử?

```python
class Animal:
    pass


class Dog(Animal):
    def bark(self) -> str:
        return "gâu"


class Cat(Animal):
    pass


def add_cat(animals: list[Animal]) -> None:
    animals.append(Cat())


dogs: list[Dog] = [Dog()]

# Bộ kiểm tra kiểu tĩnh đúng đắn không chấp nhận:
# add_cat(dogs)
#
# Nếu vẫn cho phép, dogs sẽ có một Cat trong khi được
# công bố là danh sách chỉ chứa Dog.
```

Nếu `list[Dog]` được tự động xem là `list[Animal]`, hàm `add_cat` sẽ có quyền thêm một Cat vào danh sách được người gọi cam kết chỉ chứa Dog. Điều đó làm hỏng bảo đảm kiểu và có thể khiến mã gọi `dog.bark()` trên Cat.

Vì vậy `list[T]` của Python được các công cụ kiểu tĩnh coi là **bất biến** đối với T. Runtime Python vẫn cho phép những thao tác nhất định nếu người lập trình bỏ qua type checker: **annotation không phải hàng rào an toàn lúc chạy**.

### 11.2. Tại sao giao diện chỉ đọc có thể hiệp biến?

```python
from collections.abc import Sequence


class Animal:
    def speak(self) -> str:
        return "..."


class Dog(Animal):
    def speak(self) -> str:
        return "gâu"


def chorus(animals: Sequence[Animal]) -> list[str]:
    return [animal.speak() for animal in animals]


dogs: list[Dog] = [Dog(), Dog()]
assert chorus(dogs) == ["gâu", "gâu"]
```

`Sequence[Animal]` chỉ công bố khả năng **đọc** các phần tử như Animal, không có thao tác thêm một Cat vào danh sách người gọi. Vì vậy `Sequence` được mô hình là **hiệp biến** trong kiểu phần tử: `Sequence[Dog]` có thể thay `Sequence[Animal]`.

Điều này nói về **giao diện được cấp** cho hàm, không khẳng định đối tượng gốc ngoài đời bất biến sâu hoặc không thể bị nơi khác sửa đồng thời.

### 11.3. Bảng quy tắc

| Khái niệm | Chiều quan hệ giả định Dog <: Animal | Trực giác |
| --- | --- | --- |
| Hiệp biến | `ReadOnly[Dog] <: ReadOnly[Animal]` | Nơi cần đọc Animal có thể nhận Dog |
| Nghịch biến | `Consumer[Animal] <: Consumer[Dog]` | Bộ xử lý mọi Animal chắc chắn xử lý được Dog |
| Bất biến | `MutableBox[Dog]` không tự thay `MutableBox[Animal]` | Đọc/ghi cả hai chiều có thể phá bảo đảm kiểu |

Ký hiệu `<:` ở đây biểu diễn **quan hệ kiểu con** về mặt khái niệm, không phải toán tử của Python.

## 12. Hàm nhận tham số và trả kết quả: chiều variance

Kiểu hàm có hai vai trò:

- **Đầu vào** là thứ hàm phải **chấp nhận**.
- **Đầu ra** là thứ hàm cam kết **cung cấp**.

Một hàm xử lý **mọi Animal** chắc chắn xử lý được Dog. Do đó, nếu người gọi chỉ cần một bộ xử lý Dog, ta có thể cung cấp hàm rộng hơn nhận Animal.

Ngược lại, nơi mong một hàm xử lý **mọi Animal** không thể chỉ nhận hàm chỉ biết xử lý Dog, vì người gọi có thể đưa Cat tới.

### 12.1. Ví dụ `Callable`

```python
from collections.abc import Callable


class Animal:
    pass


class Dog(Animal):
    pass


def describe_any_animal(animal: Animal) -> str:
    return "Động vật"


def describe_dog(dog: Dog) -> str:
    return "Chó"


def show_dog(
    dog: Dog,
    describe: Callable[[Dog], str],
) -> str:
    return describe(dog)


assert show_dog(Dog(), describe_any_animal) == "Động vật"
assert show_dog(Dog(), describe_dog) == "Chó"
```

Tham số `describe` trong `show_dog` được gọi **chỉ với Dog**. Cả hai hàm nhận Animal và nhận Dog đều có thể được dùng.

### 12.2. Quy tắc tổng quát cho kiểu hàm

Xét hai kiểu hàm `A -> R` và `B -> S`. Khi `A` rộng hơn `B` và `S` hẹp hơn `R` một cách phù hợp, một hàm nhận A/trả S có thể thay hàm chỉ cần nhận B/trả R:

**Tham số đầu vào nghịch biến; kiểu kết quả hiệp biến.**

Ví dụ một bộ hiển thị cần:

```text
Dog -> Animal
```

Ta có thể thay bằng:

```text
Animal -> Dog
```

vì hàm thay thế **chấp nhận nhiều loại đầu vào hơn** và **trả một loại đầu ra cụ thể hơn**. Điều này là quy tắc kiểu hàm trong bối cảnh nhất định; ngôn ngữ có thể có các ngoại lệ cho method, callback hoặc cơ chế tương thích lịch sử.

### 12.3. Ví dụ về kiểu đầu ra

```python
from collections.abc import Callable


def make_dog() -> Dog:
    return Dog()


def take_factory(factory: Callable[[], Animal]) -> Animal:
    return factory()


animal: Animal = take_factory(make_dog)
assert isinstance(animal, Dog)
```

Người gọi chỉ cần Animal; factory trả Dog là **lời hứa mạnh hơn** về kết quả, nên được dùng ở vị trí này.

## 13. Khai báo variance trong generic interface

Trong Python 3.10, `TypeVar` có tham số `covariant=True` hoặc `contravariant=True` cho các cấu trúc generic tự định nghĩa.

### 13.1. Giao diện đọc hiệp biến

```python
from typing import Generic, TypeVar

T_co = TypeVar("T_co", covariant=True)


class ReadBox(Generic[T_co]):
    def __init__(self, item: T_co) -> None:
        self._item = item

    def get(self) -> T_co:
        return self._item
```

Một `ReadBox[Dog]` có thể được dùng ở nơi cần `ReadBox[Animal]`, vì khách hàng chỉ được **đọc kết quả kiểu Animal**, không có phương thức công khai để đưa một Cat vào hộp Dog.

```python
box_of_dogs: ReadBox[Dog] = ReadBox(Dog())
box_of_animals: ReadBox[Animal] = box_of_dogs

assert isinstance(box_of_animals.get(), Animal)
```

Đoạn mã giả sử `Animal` và `Dog` đã được định nghĩa như ở mục 12. **Hiệp biến là bảo đảm của giao diện kiểu tĩnh**; nếu mã lén sửa `_item` bằng cách vượt qua API công khai, có thể phá giả định thiết kế.

### 13.2. Giao diện ghi nghịch biến

```python
from typing import Generic, TypeVar

T_contra = TypeVar("T_contra", contravariant=True)


class Consumer(Generic[T_contra]):
    def consume(self, item: T_contra) -> None:
        print(type(item).__name__)


any_animal_consumer: Consumer[Animal] = Consumer()
dog_consumer: Consumer[Dog] = any_animal_consumer
dog_consumer.consume(Dog())
```

Vì `Consumer[Animal]` có thể nhận mọi Animal, nó đáp ứng nơi cần `Consumer[Dog]`. Hướng gán này là **nghịch biến**, ngược với `ReadBox`.

### 13.3. Container vừa đọc vừa ghi thường bất biến

```python
from typing import Generic, TypeVar

T = TypeVar("T")


class MutableBox(Generic[T]):
    def __init__(self, item: T) -> None:
        self.item = item

    def get(self) -> T:
        return self.item

    def set(self, item: T) -> None:
        self.item = item
```

Một `MutableBox[Dog]` vừa **trả Dog**, vừa **cho thay phần tử bằng Dog**. Nếu xem nó như `MutableBox[Animal]`, ai đó có thể `set(Cat())`; nếu xem nó theo chiều ngược lại, `get()` không còn bảo đảm Dog. Vì vậy, thiết kế an toàn thường chọn **bất biến**.

### 13.4. Phân biệt variance với giá trị dữ liệu bất biến

Từ tiếng Anh *invariant* xuất hiện trong hai ngữ cảnh:

1. **Type invariance:** quan hệ kiểu của `Container[T]` không thay đổi theo quan hệ kiểu con giữa các T.
2. **Program invariant:** một mệnh đề phải được bảo toàn qua các trạng thái chương trình.

Hai khái niệm không giống nhau. `MutableBox[T]` bất biến theo **tham số kiểu** nhưng dữ liệu bên trong vẫn **mutable**. Một tuple có thể là dữ liệu bất biến ở lớp ngoài nhưng có những quy tắc variance riêng cho kiểu phần tử.

## 14. Nguyên lý thay thế Liskov (LSP)

**LSP — Liskov Substitution Principle** thường được diễn đạt: nếu S thực sự là kiểu con thích hợp của T, chương trình chỉ dựa vào **hợp đồng của T** vẫn phải hoạt động đúng khi thay một đối tượng T bằng đối tượng S.

Đây là yêu cầu về **hành vi quan sát được**, không chỉ về cú pháp hoặc danh sách phương thức. Một subclass có đủ các method như lớp cha nhưng thực hiện chúng trái đặc tả thì **không phải sự thay thế an toàn** cho những người dùng dựa vào hợp đồng.

### 14.1. Nhìn từ phía người gọi

Giả sử một hàm yêu cầu `Repository` với hợp đồng:

```text
get(key):
    - Trả bản ghi tương ứng nếu tồn tại.
    - Báo NotFound nếu không tồn tại.
    - Không làm thay đổi bản ghi chỉ do thao tác đọc.

save(key, value):
    - Nếu thành công, lần đọc tiếp theo trong phạm vi nhất quán
      được cam kết sẽ quan sát giá trị vừa ghi.
    - Nếu thất bại, báo lỗi theo hợp đồng; không giả thành công.
```

Một adapter lưu trong bộ nhớ, một adapter SQLite hoặc một adapter gọi API từ xa có thể cung cấp **chữ ký giống nhau**. Nhưng nếu adapter thứ hai âm thầm bỏ qua `save` mà vẫn báo thành công, nó **vi phạm hậu điều kiện**, khiến dịch vụ nghiệp vụ bị sai.

### 14.2. Bốn nhóm điều kiện quan trọng

| Khía cạnh hợp đồng | Yêu cầu ở hiện thực thay thế |
| --- | --- |
| **Tiền điều kiện** | Không yêu cầu điều kiện **mạnh hơn** so với hợp đồng gốc |
| **Hậu điều kiện** | Không bảo đảm **ít hơn** so với hợp đồng gốc |
| **Bất biến** | Không phá những tính chất người gọi được phép dựa vào |
| **Lỗi/tác động phụ quan sát được** | Không đưa ra kiểu thất bại hay tác động trái với cam kết |

Quy tắc “không làm mạnh tiền điều kiện, không làm yếu hậu điều kiện” là một cách kiểm tra thông dụng về **behavioral subtyping**. Các hệ thống thực tế còn có hợp đồng liên quan đến thời gian, tài nguyên, thứ tự, đồng thời hoặc độ bền khi chúng được **đặc tả** và khách hàng có quyền dựa vào.

## 15. Phản ví dụ: hình vuông và hình chữ nhật mutable

Một hình vuông là hình chữ nhật theo hình học, nhưng **một đối tượng Square mutable** không nhất thiết là kiểu con hành vi phù hợp của **Rectangle mutable** với hai phép gán chiều rộng và chiều cao độc lập.

### 15.1. Hợp đồng của Rectangle

```python
class Rectangle:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height

    def set_width(self, width: int) -> None:
        self.width = width

    def set_height(self, height: int) -> None:
        self.height = height

    def area(self) -> int:
        return self.width * self.height


def resize_then_area(rect: Rectangle) -> int:
    rect.set_width(5)
    rect.set_height(4)
    assert rect.width == 5
    assert rect.height == 4
    return rect.area()


assert resize_then_area(Rectangle(1, 1)) == 20
```

Người gọi dựa vào hợp đồng: **cài width không làm đổi height** và **cài height không làm đổi width**.

### 15.2. Square giữ bất biến cạnh bằng nhau nhưng phá hợp đồng cha

```python
class Square(Rectangle):
    def __init__(self, side: int) -> None:
        super().__init__(side, side)

    def set_width(self, width: int) -> None:
        self.width = width
        self.height = width

    def set_height(self, height: int) -> None:
        self.width = height
        self.height = height


square = Square(2)
square.set_width(5)
square.set_height(4)
assert (square.width, square.height) == (4, 4)
```

Hàm `resize_then_area(square)` không đáp ứng khẳng định `width==5` như ở Rectangle; hậu điều kiện kỳ vọng của người gọi bị phá. **Kế thừa cú pháp vẫn tồn tại, nhưng thay thế hành vi không đúng.**

### 15.3. Cách mô hình phù hợp hơn

Định nghĩa giao diện **hình có diện tích** thay vì cố buộc Square kế thừa một Rectangle có thao tác sửa hai chiều độc lập:

```python
from dataclasses import dataclass
from typing import Protocol


class Shape(Protocol):
    def area(self) -> int:
        ...


@dataclass(frozen=True)
class ImmutableRectangle:
    width: int
    height: int

    def area(self) -> int:
        return self.width * self.height


@dataclass(frozen=True)
class ImmutableSquare:
    side: int

    def area(self) -> int:
        return self.side * self.side


def total_area(shapes: list[Shape]) -> int:
    return sum(shape.area() for shape in shapes)


assert total_area([
    ImmutableRectangle(5, 4),
    ImmutableSquare(3),
]) == 29
```

Hai lớp **không cần là lớp con của nhau**. Chúng chia sẻ hợp đồng **`area() -> int`**, đáp ứng nhu cầu thực của `total_area` mà không gây nhầm lẫn về phép thay đổi chiều rộng/chiều cao.

**Lưu ý:** ví dụ đơn giản dùng số nguyên và chưa kiểm tra chiều dài phải không âm. Nếu hợp đồng `Shape` yêu cầu diện tích không âm, các lớp hiện thực cần **xác thực kích thước** để bảo toàn bảo đảm đó.

## 16. Tiền điều kiện và hậu điều kiện trong thực tế

Một loại vi phạm thường thấy là lớp con **thắt chặt tiền điều kiện**.

### 16.1. Từ chối đầu vào vốn hợp lệ ở lớp cha

Giả sử một bộ ghi `Writer` cam kết nhận **chuỗi bất kỳ**, bao gồm chuỗi rỗng:

```python
from typing import Protocol


class Writer(Protocol):
    def write(self, text: str) -> None:
        """Chấp nhận mọi chuỗi; chuỗi rỗng là tác vụ hợp lệ."""
        ...
```

Một hiện thực:

```python
class RejectEmptyWriter:
    def write(self, text: str) -> None:
        if not text:
            raise ValueError("Không nhận chuỗi rỗng")
```

có chữ ký phù hợp nhưng **vi phạm tiền điều kiện** của Writer: người gọi được hứa rằng `write("")` hợp lệ, còn hiện thực lại từ chối. Bộ kiểm tra kiểu tĩnh không thể tự nhìn ra sự mâu thuẫn từ tên phương thức và type hint.

Một cách sửa là **thay hợp đồng gốc** nếu nghiệp vụ thực sự không cho chuỗi rỗng, hoặc sửa hiện thực để chấp nhận chuỗi rỗng theo hợp đồng. Không nên âm thầm thay đổi ý nghĩa đầu vào khi viết adapter mới.

### 16.2. Hậu điều kiện bị làm yếu

Giả sử hợp đồng `save(value)` bảo đảm sau khi thành công, `get()` trả giá trị đã ghi. Một `NoOpRepository` thực hiện `save` bằng `pass` rồi báo thành công là **thay thế sai**, dù có đủ method.

Nếu hệ thống cung cấp **ghi bất đồng bộ** và kết quả chỉ chắc chắn xuất hiện sau một tín hiệu xác nhận, hợp đồng phải nói đúng về **thời điểm** và **mức nhất quán**. Khi đó, các adapter được so sánh dựa trên hợp đồng đã được công bố, không phải trên giả định riêng của người lập trình.

### 16.3. Lỗi và tác động phụ cũng là hành vi

Một adapter `read` bất ngờ **xóa dữ liệu sau khi đọc**, hoặc `get` biến mọi lỗi DB thành `None` “không tồn tại”, có thể phá logic người gọi.

Ngược lại, một implementation cho thêm **khả năng tùy chọn** thường không phá LSP nếu những thao tác **đã được cam kết** vẫn giữ nguyên ngữ nghĩa. Cần phân biệt thêm tính năng ở giao diện riêng với sửa đổi hành vi của giao diện gốc.

## 17. Phân biệt kiểu con tĩnh với đúng hợp đồng động

Bộ kiểm tra kiểu tĩnh thường trả lời: một giá trị **có dạng giao diện và quan hệ kiểu phù hợp không?** Nó khó chứng minh:

- `sort` thật sự trả dãy **đã sắp xếp**.
- `save` thật sự lưu bền vững trước khi trả thành công.
- `withdraw` không làm số dư âm ngoài chính sách.
- `send` không gửi thông báo trùng khi retry.
- `read` có tuân thủ giới hạn quyền truy cập không.

### 17.1. Hai tầng kiểm chứng

| Tầng | Công cụ thường dùng | Khả năng |
| --- | --- | --- |
| **Tương thích kiểu/giao diện** | Type checker, `Protocol`, `ABC` | Phát hiện thiếu method, sai nhiều kiểu tham số/kết quả |
| **Tương thích hành vi** | Đặc tả, bất biến, kiểm thử hợp đồng, chứng minh, integration test | Kiểm tra đúng kết quả, lỗi, thay đổi trạng thái và tác động phụ |

Hai tầng **bổ sung nhau**. Một đoạn mã có thể “type-check PASS” nhưng sai nghiệp vụ; cũng có thể chạy được trên một số đầu vào nhưng **không được kiểm tra tĩnh** khi thiếu annotation hoặc dùng `Any`.

### 17.2. Mã chạy được không có nghĩa lời hứa kiểu đúng

```python
from typing import Any


def risky_first(data: Any) -> Any:
    return data[0]
```

Với list không rỗng, có thể hoạt động. Với một số nguyên, dict không có khóa 0 hoặc list rỗng, có thể lỗi. Dùng `Any` giúp biểu diễn mã linh hoạt, nhưng **không biến mọi đầu vào thành hợp lệ**.

Đừng thay toàn bộ interface bằng `Any` để “giải quyết” một thông báo type checker. Hãy xác định giao diện chính xác, kiểu dữ liệu thực, hoặc điều kiện kiểm tra trước khi dùng giá trị.

## 18. Phép thử hợp đồng cho nhiều hiện thực

Khi một giao diện có nhiều adapter, có thể dùng **cùng bộ phép thử** cho mỗi adapter để kiểm tra những kỳ vọng chung.

### 18.1. Ví dụ giao diện tập hợp đơn giản

```python
from typing import Protocol


class StringSet(Protocol):
    def add(self, value: str) -> None:
        ...

    def contains(self, value: str) -> bool:
        ...


def check_string_set_contract(store: StringSet) -> None:
    store.add("cs-01")
    assert store.contains("cs-01")
    store.add("cs-01")  # Thêm trùng không làm mất phần tử.
    assert store.contains("cs-01")
    store.add("logic-01")
    assert store.contains("logic-01")
    assert store.contains("cs-01")
```

Một hiện thực bằng tập Python:

```python
class PythonStringSet:
    def __init__(self) -> None:
        self._items: set[str] = set()

    def add(self, value: str) -> None:
        self._items.add(value)

    def contains(self, value: str) -> bool:
        return value in self._items


check_string_set_contract(PythonStringSet())
```

Một adapter khác có thể dùng cơ sở dữ liệu, miễn **đáp ứng cùng hợp đồng**. Khi chạy trên DB thật, bộ thử cần tạo dữ liệu riêng, dọn dữ liệu sau thử, bảo đảm transaction và kiểm tra lỗi hạ tầng; không thể coi một unit test trong RAM chứng minh mọi hành vi của DB.

### 18.2. Kiểm thử hợp đồng cần đủ mạnh

Nếu bộ thử chỉ xác nhận `contains("A")` trả True sau một lần `add("A")`, một adapter có thể hard-code True mà vẫn qua. Vì vậy nên có:

- Trạng thái ban đầu trống hoặc đã xác định.
- Nhiều giá trị phân biệt.
- Thao tác lặp, thao tác cạnh biên.
- Kỳ vọng khi không có phần tử.
- Tác động phụ và tính ổn định sau các chuỗi thao tác.
- Trường hợp lỗi/timeout/xung đột nếu thuộc hợp đồng.

Kiểm thử không thể bao phủ mọi trạng thái vô hạn. Với hợp đồng quan trọng, nên kết hợp **phân tích bất biến**, kiểm thử property-based và kiểm thử tích hợp.

## 19. Tách khả năng đọc và ghi: ảnh hưởng lên kiểu con và thiết kế

Một repository thường có cả `get` và `put`. Nhưng những hàm chỉ **đọc dữ liệu** không nhất thiết cần quyền ghi.

### 19.1. Reader hiệp biến, Writer nghịch biến

```python
from typing import Protocol, TypeVar

T_co = TypeVar("T_co", covariant=True)
T_contra = TypeVar("T_contra", contravariant=True)


class Reader(Protocol[T_co]):
    def read(self) -> T_co:
        ...


class Writer(Protocol[T_contra]):
    def write(self, value: T_contra) -> None:
        ...
```

- `Reader[Dog]` có thể phục vụ người chỉ cần `Reader[Animal]` nếu Dog là kiểu con Animal.
- `Writer[Animal]` có thể phục vụ nơi chỉ cần `Writer[Dog]`.

Khi một giao diện vừa đọc vừa ghi cùng một T, tính an toàn thường dẫn đến **bất biến**, như trường hợp `MutableBox[T]`.

### 19.2. Quyền truy cập tối thiểu và tính kiểm thử

Một hàm báo cáo:

```python
from collections.abc import Iterable
from typing import Protocol, TypeVar

T_co = TypeVar("T_co", covariant=True)


class Supplier(Protocol[T_co]):
    def get(self) -> T_co:
        ...


def count_records(source: Supplier[Iterable[object]]) -> int:
    return sum(1 for _ in source.get())
```

Hàm chỉ cần **lấy iterable và đếm**. Nó không nên được cấp thêm một adapter có quyền xóa dữ liệu nếu không cần. Cấp interface tối thiểu còn có lợi khi kiểm thử vì có thể cung cấp một fake rất nhỏ.

**Lưu ý:** `Iterable` có thể chỉ tiêu thụ được một lần và có thể vô hạn; hàm đếm trên không tự dừng trong trường hợp vô hạn. Sự tương thích kiểu **không tự bảo đảm tính dừng**.

## 20. Tái sử dụng mã khác tái sử dụng hành vi

Kế thừa đôi khi được dùng để **chia sẻ mã hiện thực**. Nhưng **tái sử dụng hành vi** cần giao diện và hợp đồng đủ rõ để người gọi độc lập với hiện thực cụ thể.

### 20.1. Kế thừa để dùng chung một thuật toán

```python
class BaseExporter:
    def export(self, values: list[str]) -> str:
        return "\n".join(values)


class CsvExporter(BaseExporter):
    pass
```

Ví dụ này tái sử dụng phương thức `export` bằng kế thừa; nhưng `CsvExporter` không có xử lý dấu phẩy, dấu nháy hoặc escaping chuẩn CSV, nên tên lớp **gây hiểu nhầm về hợp đồng**. Chỉ chia sẻ một implementation không tạo ra một exporter CSV đúng.

### 20.2. Thành phần và composition

Thay vì buộc mọi exporter kế thừa thuật toán chung, ta có thể tổ chức:

```python
from collections.abc import Callable, Iterable


def export_lines(
    values: Iterable[str],
    *,
    encode: Callable[[str], str],
) -> str:
    return "\n".join(encode(v) for v in values)


assert export_lines(
    [" a ", " b "],
    encode=str.strip,
) == "a\nb"
```

Hàm nhận một **hành vi xử lý từng bản ghi** theo tham số; mỗi định dạng thực tế vẫn cần xác định quy tắc encode đúng. Cách này tái sử dụng **quy trình duyệt và ghép**, trong khi chính sách mã hóa được truyền từ ngoài.

### 20.3. Chọn giữa kế thừa và composition

| Kế thừa | Composition / truyền hành vi |
| --- | --- |
| Tốt khi có quan hệ kiểu và hợp đồng cha rõ ràng | Tốt khi chỉ cần dùng chung một khả năng |
| Có thể chia sẻ mã hoặc hooks nội bộ | Dễ thay đổi thành phần tại runtime |
| Dễ tạo quan hệ cha–con khó thay đổi | Thường giảm phụ thuộc vào chi tiết lớp cha |
| Cần kiểm tra LSP thật kỹ | Vẫn cần kiểm tra hợp đồng thành phần được truyền |

**Composition không tự bảo đảm đúng**; nó chỉ tránh một số ràng buộc kế thừa không cần thiết. Nếu callback được truyền vào thực hiện sai, kết quả vẫn sai.

## 21. Mối quan hệ với dependency injection

**Dependency injection** cung cấp dependency cho một thành phần từ bên ngoài, thường qua tham số hàm hoặc constructor. **Subtype polymorphism** và **Protocol** giúp thành phần nhận nhiều hiện thực dependency theo một giao diện thống nhất.

```mermaid
flowchart TD
    Entry["Composition root"] --> Service["CompletionService"]
    Service --> Port["Repository[Progress] — hợp đồng"]
    Memory["MemoryRepository[Progress]"] -. thực hiện .-> Port
    Database["DatabaseRepository[Progress]"] -. thực hiện .-> Port
    Test["Kiểm thử hợp đồng"] --> Memory
    Test --> Database
```

Điều cần đạt không phải “có nhiều lớp” mà là:

1. Logic nghiệp vụ chỉ gọi **những thao tác cần thiết**.
2. Mỗi adapter **đáp ứng cùng hợp đồng** về kết quả và lỗi.
3. Nơi khởi động chọn **adapter thật** hoặc **fake** theo môi trường.
4. Kiểm thử dùng **giao diện chung**, không phụ thuộc vào sự may mắn của một implementation.

### 21.1. Vì sao cần cả generics và subtyping?

Một repository có thể lưu:

- `Progress` cho trạng thái học viên.
- `Lesson` cho danh mục bài.
- `Attempt` cho lượt làm bài.

**Generic `Repository[T]`** giữ thông tin kiểu bản ghi T. **Subtyping qua `Protocol`** cho phép nhiều adapter khác nhau lưu cùng kiểu T. Hai chiều này **độc lập nhưng bổ trợ**.

Ví dụ:

```text
Repository[Progress]
   ^ có thể được đáp ứng bởi:
   +-- MemoryRepository[Progress]
   +-- SQLiteProgressRepository
   +-- FakeProgressRepository

Repository[Lesson]
   ^ cũng có thể dùng:
   +-- MemoryRepository[Lesson]
   +-- Adapter dành cho Lesson
```

Không phải mọi backend hỗ trợ mọi loại bản ghi như nhau. Nếu schema hoặc ràng buộc lưu trữ khác nhau, một generic repository **không tự tạo khả năng lưu mọi T**; hợp đồng và adapter cần công bố giới hạn đúng.

## 22. Case study: repository generic và logic hoàn thành bài

Ta thiết kế một repository **đọc/ghi một loại bản ghi T**. Mục tiêu là giữ quan hệ kiểu và cho phép thay adapter khi **hành vi tương đương theo hợp đồng**.

### 22.1. Đặc tả repository

Giao diện minh họa có hai phương thức:

```text
read(key: str) -> T
    - Nếu key tồn tại, trả đối tượng mang giá trị đã lưu.
    - Nếu key không tồn tại, ném KeyError.
    - Không xóa bản ghi chỉ vì đọc.

write(key: str, value: T) -> None
    - Khi trả về thành công, read(key) tiếp theo trong cùng
      phạm vi nhất quán trả giá trị đã ghi.
    - Ghi thay thế giá trị gắn với key.
    - Nếu có lỗi phải báo, không trả thành công giả.
```

**Giới hạn của hợp đồng ví dụ:** chưa cam kết lưu bền sau mất điện, an toàn cập nhật đồng thời, kiểm tra phiên bản hay transaction đa bản ghi. Những yêu cầu đó cần hợp đồng bổ sung và adapter phù hợp.

### 22.2. Kiểu tổng quát, bản ghi nghiệp vụ và adapter bộ nhớ

```python
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Generic, Protocol, TypeVar


T = TypeVar("T")


class Repository(Protocol[T]):
    def read(self, key: str) -> T:
        """KeyError nếu key chưa tồn tại."""
        ...

    def write(self, key: str, value: T) -> None:
        """Ghi thay thế; đọc ngay sau đó phải thấy giá trị mới."""
        ...


class MemoryRepository(Generic[T]):
    def __init__(self, initial: dict[str, T] | None = None) -> None:
        self._items: dict[str, T] = dict(initial or {})

    def read(self, key: str) -> T:
        return self._items[key]

    def write(self, key: str, value: T) -> None:
        self._items[key] = value


@dataclass(frozen=True)
class Progress:
    learner_id: str
    completed: frozenset[str]
```

`MemoryRepository[T]` là generic; nó lưu Progress, Lesson hoặc một loại bản ghi khác nếu người gọi chọn đúng T. `Repository[T]` là **Protocol**, nên class MemoryRepository không phải kế thừa Protocol mới có thể phù hợp với nó.

**Bất biến của repository:** phương thức `read` và `write` dùng **cùng T**. Vì T xuất hiện ở vị trí kết quả và đầu vào, giao diện này thường **bất biến** theo T. Không nên giả định `Repository[Dog]` có thể dùng như `Repository[Animal]` khi cho phép ghi.

### 22.3. Hàm nghiệp vụ chỉ phụ thuộc vào hợp đồng

```python
def complete_lesson(
    repository: Repository[Progress],
    learner_id: str,
    lesson_id: str,
    *,
    catalog: frozenset[str],
) -> Progress:
    if not learner_id:
        raise ValueError("learner_id không được rỗng")
    if not lesson_id or lesson_id not in catalog:
        raise ValueError("lesson_id không thuộc danh mục")

    current = repository.read(learner_id)
    if current.learner_id != learner_id:
        raise ValueError("Repository trả sai học viên")
    if not current.completed <= catalog:
        raise ValueError("Dữ liệu tiến độ không hợp lệ")

    if lesson_id in current.completed:
        return current

    updated = replace(
        current,
        completed=current.completed | {lesson_id},
    )
    repository.write(learner_id, updated)
    return updated
```

Hàm hoàn thành bài:

1. Xác thực yêu cầu.
2. Đọc tiến độ qua giao diện.
3. Giữ nguyên trạng thái nếu bài đã hoàn thành.
4. Tạo giá trị `Progress` mới với tập hoàn thành mở rộng.
5. Yêu cầu lưu qua `Repository[Progress]` và trả kết quả.

Hàm không quan tâm dữ liệu nằm ở dict, SQLite hay dịch vụ HTTP. **Nhưng muốn thay adapter an toàn, mọi adapter phải đáp ứng cùng hợp đồng đọc–ghi** về dữ liệu, lỗi và nhất quán.

### 22.4. Chạy với repository trong bộ nhớ

```python
catalog = frozenset({"cs-01", "logic-01", "db-01"})
before = Progress(
    learner_id="sv-01",
    completed=frozenset({"cs-01"}),
)

memory: MemoryRepository[Progress] = MemoryRepository({
    "sv-01": before,
})

after = complete_lesson(
    memory,
    "sv-01",
    "logic-01",
    catalog=catalog,
)

assert before.completed == frozenset({"cs-01"})
assert after.completed == frozenset({"cs-01", "logic-01"})
assert memory.read("sv-01") == after

again = complete_lesson(
    memory,
    "sv-01",
    "logic-01",
    catalog=catalog,
)
assert again is after
```

Mã trên giả định các định nghĩa ở mục 22.2 và 22.3 nằm cùng module/ngữ cảnh. Bản ghi `Progress` chứa `frozenset` giúp bảo vệ trạng thái cũ khỏi **mutation tại chỗ qua trường completed**.

### 22.5. Adapter giả để quan sát tác động phụ

Muốn chứng minh **không ghi lại nếu bài đã hoàn thành**, ta có thể tạo fake đếm lời gọi ghi:

```python
class CountingRepository(MemoryRepository[Progress]):
    def __init__(self, initial: dict[str, Progress]) -> None:
        super().__init__(initial)
        self.writes = 0

    def write(self, key: str, value: Progress) -> None:
        self.writes += 1
        super().write(key, value)


fake = CountingRepository({
    "sv-01": Progress("sv-01", frozenset({"cs-01"}))
})

complete_lesson(
    fake, "sv-01", "logic-01", catalog=catalog
)
assert fake.writes == 1

complete_lesson(
    fake, "sv-01", "logic-01", catalog=catalog
)
assert fake.writes == 1  # Không ghi khi không có thay đổi.
```

Fake này phục vụ **unit test** của hợp đồng nghiệp vụ. Nó không chứng minh adapter thật an toàn khi truy cập đồng thời; muốn có bảo đảm đó phải thiết kế và kiểm thử riêng.

## 23. Dùng cùng bộ kiểm thử cho nhiều repository

Để thật sự thay adapter, nên có bộ **contract tests** chạy được trên mọi hiện thực của giao diện. Bộ thử dưới đây kiểm tra một số hậu điều kiện của repository đơn giản.

```python
from collections.abc import Callable


def check_repository_contract(
    make_repo: Callable[[], Repository[str]]
) -> None:
    repo = make_repo()

    try:
        repo.read("missing")
    except KeyError:
        pass
    else:
        raise AssertionError("read thiếu key phải báo KeyError")

    repo.write("a", "first")
    assert repo.read("a") == "first"

    repo.write("b", "second")
    assert repo.read("a") == "first"
    assert repo.read("b") == "second"

    repo.write("a", "updated")
    assert repo.read("a") == "updated"
    assert repo.read("b") == "second"


check_repository_contract(lambda: MemoryRepository[str]())
```

### 23.1. Vì sao không chỉ thử method có tồn tại?

Một adapter có thể có đủ `read` và `write` nhưng:

- `write` không lưu dữ liệu.
- `read` trả giá trị của khóa khác.
- `write("b",...)` vô tình xóa khóa "a".
- `read` trả `None` thay vì `KeyError` cho khóa thiếu.

Tất cả đều có thể **đúng chữ ký** mà **sai hợp đồng**. Kiểm thử các chuỗi thao tác giúp quan sát hành vi thực tế.

### 23.2. Bộ thử chưa chứng minh đầy đủ

Những ca trên không xác minh:

- Độ bền dữ liệu sau khi khởi động lại.
- Điều kiện race giữa nhiều thread/process.
- Tính nguyên tử khi ghi.
- Lỗi mạng, giới hạn dung lượng, phân quyền.
- Khả năng serialization của các kiểu T.

Nếu thêm yêu cầu vào hợp đồng, phải bổ sung kiểm thử cho các thuộc tính đó. Không nên gọi adapter “có thể thay thế hoàn toàn” nếu chỉ kiểm tra vài thao tác trên đường thành công.

## 24. Nâng cấp hợp đồng để tránh mất cập nhật

Một repository đọc–ghi đơn giản dễ gặp **lost update** khi hai tiến trình cùng đọc trạng thái cũ.

```text
Ban đầu:
  {cs-01}, version=4

Yêu cầu A đọc version 4, đề xuất thêm logic-01.
Yêu cầu B đọc version 4, đề xuất thêm db-01.

A ghi đề xuất của mình.
B ghi đề xuất của mình từ version cũ.

Kết quả:
  B có thể ghi đè, làm mất logic-01.
```

Một hợp đồng mới cần thao tác **ghi có điều kiện theo phiên bản**. Đó không chỉ là đổi tên method; đó là **thêm cam kết về tính nhất quán**.

### 24.1. Interface cho cập nhật có phiên bản

```python
from typing import Protocol, TypeVar

T = TypeVar("T")


class VersionedRepository(Protocol[T]):
    def read(self, key: str) -> tuple[T, int]:
        """Trả dữ liệu và version hiện hành."""
        ...

    def compare_and_write(
        self,
        key: str,
        value: T,
        *,
        expected_version: int,
    ) -> int:
        """Ghi nguyên tử nếu version khớp; trả version mới.

        Nếu không khớp phải báo VersionConflict.
        """
        ...
```

Một adapter SQL có thể dùng điều kiện `WHERE version = :expected_version` trong **câu lệnh UPDATE nguyên tử**, rồi kiểm tra số dòng thực sự cập nhật. Ứng dụng muốn thử lại phải **đọc phiên bản mới và tính lại phép chuyển trạng thái**. Ghi đè vô điều kiện là vi phạm hợp đồng mới.

### 24.2. Không ép adapter cũ “hỗ trợ” bằng no-op

Nếu một adapter cũ không có khả năng compare-and-swap nguyên tử, việc thêm method `compare_and_write` nhưng **bỏ qua expected_version** không biến nó thành VersionedRepository đúng hành vi. Đây là trường hợp điển hình của **“fake interface compliance”**.

Các cách hợp lệ có thể là:

- Đổi adapter hoặc bổ sung cơ chế đồng bộ thực sự.
- Cung cấp một giao diện nhỏ hơn, chỉ cam kết đọc/ghi tuần tự.
- Thay kiến trúc để có **một tác nhân duy nhất** công bố trạng thái trong phạm vi đã thiết kế.

### 24.3. Sự phụ thuộc vào môi trường không thể được giải quyết chỉ bằng kiểu

Trong hệ thống thật, một repository có thể phụ thuộc:

- Transaction, isolation level, schema và chỉ mục của DB.
- Retry sau timeout.
- Quy tắc khử sự kiện trùng.
- Kết nối bị cắt trước khi nhận ACK.
- Chính sách nhất quán giữa các bản sao dữ liệu.

Generics và Protocol giúp **hiển lộ ranh giới và hợp đồng cần thiết**, nhưng không thể tự hiện thực những bảo đảm đó. Cần thuật toán giao dịch, kiểm thử tích hợp và giám sát hoạt động.

## 25. Generics trong các ngôn ngữ: ý tưởng chung, runtime khác nhau

Các ngôn ngữ có cách thực hiện đa hình tham số khác nhau:

| Ngôn ngữ / cơ chế | Cách biểu diễn khái niệm | Lưu ý |
| --- | --- | --- |
| **Python `typing.TypeVar`, `Generic`** | Kiểu tổng quát được mô tả cho checker/IDE | Annotation không tự cưỡng chế kiểu phần tử ở runtime |
| **Java generics** | `List<String>`, tham số kiểu với ràng buộc | Thường sử dụng **type erasure** ở runtime |
| **C++ templates** | `template<typename T>` | Thường sinh/biên dịch mã tương ứng các kiểu được dùng; mô hình khác Java |
| **TypeScript generics** | `function identity<T>(x:T):T` | Kiểu chủ yếu được kiểm tra lúc biên dịch rồi xóa trong JavaScript phát hành |
| **Rust generics/traits** | `fn f<T: Trait>(...)` | Ràng buộc bằng trait, thường monomorphization cho generic tĩnh |

Đây là so sánh ở mức định hướng. Từng ngôn ngữ có cơ chế khác như interface object, dynamic dispatch, specialization, reified generics ở một số hệ sinh thái, hoặc tối ưu của trình biên dịch.

### 25.1. Ví dụ Java (không dùng để chạy trong Python)

```java
static <T> T first(List<T> items) {
    if (items.isEmpty()) {
        throw new IllegalArgumentException("empty");
    }
    return items.get(0);
}
```

`<T>` ở chữ ký giới thiệu tham số kiểu, còn `List<T>` và kiểu trả T giữ quan hệ kiểu của phần tử.

### 25.2. Ví dụ TypeScript

```typescript
function first<T>(values: readonly T[]): T {
  if (values.length === 0) {
    throw new Error("empty");
  }
  return values[0];
}

const name: string = first(["logic", "algorithm"]);
```

`readonly T[]` mô tả không sửa mảng **qua giao diện này**, không bảo đảm một tham chiếu khác không thể sửa cùng mảng ở runtime JavaScript. Khái niệm đó tương tự phân biệt **read-only view** với **bất biến sâu**.

### 25.3. Mô hình thực thi không giống nhau

Không nên suy ra từ chữ `generic` rằng mọi ngôn ngữ tạo một bản mã riêng cho từng kiểu hoặc mọi runtime biết kiểu phần tử chính xác. Chẳng hạn:

- Java thường xóa nhiều thông tin tham số kiểu khi chạy.
- C++ templates thường được biên dịch dựa trên các kiểu được sử dụng.
- Python typing thường phục vụ phân tích tĩnh và introspection có giới hạn, không tự kiểm tra các phần tử `list[str]` khi `append`.

Việc chọn kỹ thuật tối ưu hiệu năng phải dựa trên **ngôn ngữ, cấu trúc dữ liệu và trình biên dịch/runtime cụ thể**.

## 26. Python generics không tự là bộ xác thực dữ liệu runtime

Trong Python:

```python
from typing import TypeVar

T = TypeVar("T")


def identity(value: T) -> T:
    return value


assert identity(5) == 5
assert identity("hello") == "hello"
```

`TypeVar` cung cấp cách mô tả quan hệ kiểu cho công cụ kiểm tra, nhưng hàm `identity` chỉ đơn giản trả đúng đối tượng được truyền vào lúc chạy.

### 26.1. Chú thích kiểu list không kiểm tra mọi phần tử

```python
def sum_scores(scores: list[int]) -> int:
    return sum(scores)


assert sum_scores([2, 3, 5]) == 10
```

Nếu một chương trình bỏ qua type checker và truyền `["a","b"]` vào `sum_scores`, annotation `list[int]` **không** tự chặn lời gọi. Lỗi có thể xảy ra trong phép tính `sum`. Vì vậy, ở ranh giới nhận dữ liệu JSON, DB hoặc API, cần **parse và xác thực cấu trúc/miền dữ liệu** theo hợp đồng.

### 26.2. `isinstance` với generics có giới hạn

```python
values = ["a", "b"]
assert isinstance(values, list)

try:
    isinstance(values, list[str])
except TypeError:
    pass
else:
    raise AssertionError("Parameterized generic không là check runtime này")
```

`isinstance(values, list[str])` không phải cách kiểm tra runtime thông thường để xác nhận **mọi phần tử đều là str**. Trong Python 3.10, phép kiểm tra kiểu đối tượng tham số hóa kiểu này phát sinh `TypeError`. Nếu cần xác thực danh sách mã bài, hãy kiểm tra **container, từng phần tử và quy tắc nghiệp vụ**.

### 26.3. Runtime validation là nghĩa vụ khác

```python
def parse_lesson_ids(value: object) -> list[str]:
    if not isinstance(value, list):
        raise ValueError("Cần danh sách")
    if not all(isinstance(x, str) and x for x in value):
        raise ValueError("Mỗi mã bài phải là chuỗi không rỗng")
    return value.copy()


assert parse_lesson_ids(["cs-01", "logic-01"]) == [
    "cs-01", "logic-01"
]
```

Trả `value.copy()` giúp caller nhận danh sách cấp ngoài tách khỏi list gốc. Vì các phần tử ở đây là **chuỗi bất biến**, bản sao nông đủ để tránh mutation của container gốc tác động lên danh sách kết quả. Đối với cấu trúc lồng mutable, cần thiết kế cô lập sâu hơn.

## 27. Những hiểu nhầm thường gặp

| Nhầm lẫn | Vì sao chưa đúng? | Cách hiểu đúng |
| --- | --- | --- |
| Generic nghĩa là “chấp nhận mọi thứ không kiểm tra” | Generic còn có quan hệ và ràng buộc kiểu | Dùng `TypeVar`, Protocol/Sequence phù hợp |
| `Any` và `TypeVar` tương đương | `Any` làm mất nhiều kiểm tra, T giữ liên hệ kiểu | Dùng T khi quan hệ kiểu có ý nghĩa |
| Có kế thừa là chắc chắn thay thế được | Subclass có thể phá tiền/hậu điều kiện | Kiểm tra behavioral subtyping/LSP |
| Có đủ tên method là hợp đồng đã đúng | Chữ ký không kiểm chứng kết quả và lỗi | Kiểm thử hợp đồng và bất biến |
| Mọi generic container đều hiệp biến | Mutable container cho ghi làm mất an toàn | Phân biệt đọc, ghi và variance |
| `list[Dog]` luôn thay `list[Animal]` | Có thể thêm Cat vào list Dog | Dùng `Sequence` khi chỉ đọc |
| Callback nhận Dog có thể xử lý mọi Animal | Cat có thể không được callback hỗ trợ | Đầu vào hàm nghịch biến |
| Kết quả trả kiểu con cụ thể là nguy hiểm | Kiểu con có thể cung cấp nhiều bảo đảm hơn | Đầu ra hàm hiệp biến khi hợp đồng giữ |
| `@runtime_checkable` xác minh toàn bộ chữ ký | Thường chỉ kiểm tra sự hiện diện thành viên | Kết hợp type checker và behavioral tests |
| ABC bảo đảm tính đúng nghiệp vụ | Nó chỉ đặt ràng buộc hiện thực phương thức | Cần đặc tả hành vi riêng |
| Fake repository đúng thì DB thật cũng đúng | Đồng thời, transaction và lỗi mạng khác | Test tích hợp và điều kiện nhất quán |
| DI tự biến adapter thành tương đương | Dependency được truyền rõ vẫn có thể sai | Dựa vào hợp đồng và validation |
| Interface càng lớn càng tái sử dụng tốt | Các hiện thực phải giả hỗ trợ nhiều method | Chọn giao diện hẹp |
| Generic làm chương trình tự nhanh hơn | Thời gian phụ thuộc thuật toán và runtime | Phân tích độ phức tạp riêng |
| Type hints bảo đảm dữ liệu API hợp lệ | Python không tự xác thực mọi annotation | Parse/validate tại biên |
| Cùng tên `save` nghĩa là cùng durability | Hệ thống có mức nhất quán/độ bền khác | Nêu thời điểm và mức bảo đảm |

## 28. Bài tập vận dụng có đáp án

### Bài 1 — Đa hình tham số

**Đề:** Viết một hàm lấy phần tử cuối của dãy có kiểu phần tử T, không làm mất quan hệ kiểu của kết quả.

**Đáp án:**

```python
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def last_item(items: Sequence[T]) -> T:
    if not items:
        raise ValueError("Dãy rỗng")
    return items[-1]


assert last_item(["A", "B"]) == "B"
assert last_item((1, 2, 3)) == 3
```

Truyền `Sequence[T]` và trả T giữ kiểu phần tử qua lời gọi.

### Bài 2 — `object` và `T`

**Đề:** Tại sao `def first(items: Sequence[object]) -> object` không diễn đạt rõ bằng `def first(items: Sequence[T]) -> T`?

**Đáp án:** Cách dùng `object` chỉ bảo đảm đầu ra là một đối tượng, mất quan hệ cụ thể giữa kiểu phần tử của `items` và kiểu kết quả. `T` cho biết kết quả mang **cùng kiểu phần tử** mà người gọi cung cấp, giúp bộ kiểm tra kiểu suy luận chính xác hơn.

### Bài 3 — Hiệp biến và list mutable

**Đề:** Có `Dog <: Animal`. Vì sao không cho phép tự động gán `list[Dog]` vào biến `list[Animal]`?

**Đáp án:** Qua biến `list[Animal]`, chương trình có thể thêm Cat. Khi đó danh sách gốc vốn công bố là `list[Dog]` có chứa Cat, phá bảo đảm kiểu. `list` bất biến theo T trong typing Python.

### Bài 4 — Giao diện chỉ đọc

**Đề:** Một hàm chỉ duyệt Dog/Animal và gọi `speak()`, không thêm phần tử. Nên nhận `list[Animal]` hay `Sequence[Animal]` để chấp nhận cả `list[Dog]`?

**Đáp án:** `Sequence[Animal]` phù hợp hơn vì nó công bố giao diện đọc, hiệp biến trong kiểu phần tử. Người gọi có thể truyền `list[Dog]` mà hàm không có quyền thêm một Cat qua API này.

### Bài 5 — Nghịch biến của callback

**Đề:** Hàm `process_dog` cần `Callable[[Dog], str]`. Một callback nhận `Animal` và trả str có thể được dùng không?

**Đáp án:** Có. Callback biết xử lý **mọi Animal** đương nhiên xử lý được Dog. Chiều kiểu đầu vào của hàm là **nghịch biến**.

### Bài 6 — Hiệp biến của kết quả

**Đề:** Hàm cần `Callable[[], Animal]`. Có thể truyền một factory trả `Dog` không?

**Đáp án:** Có, nếu Dog là kiểu con Animal. Người gọi chỉ kỳ vọng Animal, còn kết quả Dog thỏa kỳ vọng mạnh hơn. Kiểu kết quả của hàm là **hiệp biến**.

### Bài 7 — Kế thừa nhưng sai LSP

**Đề:** Một lớp `Square` kế thừa `Rectangle` và tự sửa cả chiều cao khi `set_width` được gọi. Nếu hợp đồng Rectangle yêu cầu chỉ đổi chiều rộng, điều gì sai?

**Đáp án:** Square vi phạm **hậu điều kiện** của `set_width` theo hợp đồng Rectangle, vì chiều cao không còn được giữ nguyên. Nên mô hình cả hai qua giao diện như `Shape.area()` nếu người gọi chỉ cần diện tích.

### Bài 8 — Thắt chặt tiền điều kiện

**Đề:** Một interface `parse(text: str)` hứa chấp nhận mọi chuỗi kể cả chuỗi rỗng và trả kết quả hợp lệ đặc biệt. Adapter mới ném lỗi khi chuỗi rỗng. Có thay thế an toàn không?

**Đáp án:** Không. Adapter mới yêu cầu **tiền điều kiện mạnh hơn** so với interface gốc; người gọi hợp lệ theo hợp đồng cũ có thể thất bại.

### Bài 9 — Làm yếu hậu điều kiện

**Đề:** `Repository.write` hứa ghi thành công sẽ được quan sát bởi `read` ngay sau đó. Adapter mới ghi vào queue bất đồng bộ rồi trả `None` ngay, không chờ xác nhận. Có thể thay trực tiếp không?

**Đáp án:** Không nếu không có bảo đảm đọc ngay thấy giá trị vừa ghi. Hợp đồng adapter mới yếu hơn. Có thể thay **giao diện/hợp đồng** thành phiên bản ghi bất đồng bộ có xác nhận riêng, rồi cập nhật người gọi phù hợp.

### Bài 10 — Protocol cấu trúc

**Đề:** Lớp `RecordingSender` có phương thức `send(recipient: str, message: str) -> None` nhưng không kế thừa `Sender(Protocol)`. Nó có thể đáp ứng giao diện không?

**Đáp án:** Có, theo **structural typing** của `Protocol` nếu chữ ký tương thích. Dù vậy, việc method có thực sự gửi/ghi đúng hợp đồng vẫn phải được kiểm chứng hành vi.

### Bài 11 — ABC và Protocol

**Đề:** Khi nào nên dùng `ABC` thay vì Protocol?

**Đáp án:** `ABC` phù hợp khi muốn một họ lớp có quan hệ kế thừa tường minh, có thể chia sẻ hiện thực và ràng buộc phương thức trừu tượng lúc khởi tạo. `Protocol` phù hợp khi chỉ cần nhiều lớp độc lập cùng cung cấp hành vi, đặc biệt ở ranh giới các adapter.

### Bài 12 — Thiết kế API nhỏ

**Đề:** Hàm chỉ đọc tên bài học theo mã; tại sao không nên bắt nó nhận interface gồm đọc, ghi, xóa, backup, migrate và quản lý transaction?

**Đáp án:** Interface quá rộng làm tăng phụ thuộc và khó tạo adapter/fake; hàm có thể vô tình nhận nhiều quyền hơn cần thiết. Một interface **chỉ đọc** như `get_lesson(id)` phù hợp hơn với trách nhiệm.

### Bài 13 — Repository generic

**Đề:** Giải thích vai trò `T` trong `Repository[T]` với `read(key) -> T` và `write(key,value: T)`.

**Đáp án:** T ràng buộc **kiểu bản ghi được đọc và được ghi là cùng một kiểu**. Nếu chọn `Repository[Progress]`, người gọi biết `read` trả Progress và `write` nhận Progress; không trộn nhầm bản ghi Lesson nếu công cụ kiểm tra kiểu được dùng đúng cách.

### Bài 14 — Kiểm thử hợp đồng

**Đề:** Một fake luôn trả `True` cho `contains`. Nó qua thử nghiệm chỉ kiểm tra sau `add("A")` có `contains("A")`. Cần thử thêm gì?

**Đáp án:** Trạng thái ban đầu chưa có "A" phải trả False, nhiều khóa phân biệt, thêm trùng, xóa nếu hợp đồng cho phép, và chuỗi thao tác hỗn hợp. Kiểm thử nên đủ sức phát hiện implementation **hard-code** thay vì thực sự lưu tập.

### Bài 15 — Giới hạn kiểm tra kiểu Python

**Đề:** Vì sao không thể dùng `isinstance(values, list[str])` trong Python 3.10 để xác thực toàn bộ danh sách chuỗi?

**Đáp án:** Parameterized generic `list[str]` không được hỗ trợ làm đối số kiểm tra `isinstance` theo cách đó; có thể gây TypeError. Hãy kiểm tra `isinstance(values,list)` rồi kiểm tra phần tử và ràng buộc dữ liệu.

### Bài 16 — Dependency injection

**Đề:** Một dịch vụ hoàn thành bài học dùng `Repository[Progress]`. Lợi ích của việc truyền repository vào constructor thay vì tạo kết nối DB trong mọi phương thức?

**Đáp án:** Chữ ký làm dependency rõ ràng, có thể thay fake/adapter, cấu hình vòng đời ở nơi khởi động, giảm phụ thuộc nghiệp vụ vào hạ tầng. Tuy nhiên, adapter vẫn phải thỏa **hợp đồng hành vi**, không chỉ có đủ method.

### Bài 17 — Tính đồng thời

**Đề:** A và B cùng đọc `version=4` rồi ghi hai tập bài hoàn thành khác nhau. `Repository[T]` chỉ có `read/write` đủ tránh mất cập nhật không?

**Đáp án:** Không. Cần thêm hợp đồng về **atomic compare-and-write**, kiểm soát transaction hoặc một cơ chế đồng bộ có hiệu lực, và có thể phải đọc lại rồi thử cập nhật sau xung đột.

### Bài 18 — Tái sử dụng qua hợp đồng

**Đề:** Hai adapter `MemoryRepository` và `DatabaseRepository` đều có `read/write`. Điều kiện nào để thay nhau an toàn?

**Đáp án:** Chúng cần cùng **chữ ký kiểu phù hợp**, đồng thời đáp ứng **ngữ nghĩa** về khóa không tồn tại, ghi thay thế, thời điểm quan sát dữ liệu, lỗi và các bảo đảm khác đã công bố. Nên chạy **cùng bộ contract tests** và kiểm thử tích hợp cho đặc tính của DB.

## 29. Checklist thiết kế giao diện có thể tái sử dụng

1. **Mục tiêu tái sử dụng:** cần dùng cùng thuật toán với nhiều kiểu, hay nhiều hiện thực của một giao diện?
2. **Quan hệ kiểu:** T xuất hiện ở đầu vào, đầu ra hay cả hai? Có thật sự cần TypeVar không?
3. **Ràng buộc tối thiểu:** thuật toán chỉ cần Iterable, Sequence, Callable, Protocol hay một lớp cụ thể?
4. **Không làm mất thông tin:** có đang dùng Any/object không cần thiết thay vì T?
5. **Đọc hay ghi:** container có cho thay phần tử không? Variance nên là gì?
6. **Subtyping:** lớp con theo ngôn ngữ có phải thực sự thay thế được về hành vi không?
7. **Giao diện:** có công bố những phương thức không thực sự cần hoặc không thể bảo đảm?
8. **Tiền điều kiện:** adapter mới có từ chối trường hợp vốn được phép ở giao diện cũ không?
9. **Hậu điều kiện:** adapter mới có trả thành công nhưng không thực hiện cam kết không?
10. **Bất biến:** các thao tác có bảo toàn quan hệ dữ liệu và trạng thái không?
11. **Lỗi:** có phân biệt không tìm thấy, đầu vào sai, lỗi mạng và xung đột không?
12. **Tác động phụ:** thao tác “đọc” có vô tình thay đổi hệ thống ngoài phạm vi hứa không?
13. **Kiểm thử hợp đồng:** có cùng bộ thử cho nhiều adapter, gồm cả đầu vào biên không?
14. **Runtime validation:** dữ liệu JSON/DB không tin cậy có được xác thực ngoài type hints không?
15. **Đồng thời:** repository có công bố rõ atomicity, isolation và xử lý retry không?
16. **Vòng đời:** dependency kết nối mạng/DB có được tạo và đóng ở ranh giới phù hợp không?
17. **Hiệu năng:** thay adapter có làm số truy vấn, sao chép hoặc cấp phát khác đáng kể không?
18. **Tính đơn giản:** có thể dùng một hàm generic/Protocol nhỏ thay vì cả phân cấp kế thừa không?

### Bảng ghi nhớ

| Thuật ngữ | Ý chính |
| --- | --- |
| **Parametric polymorphism** | Cùng thuật toán/cấu trúc dùng các tham số kiểu khác nhau |
| **TypeVar** | Giữ quan hệ kiểu qua nhiều vị trí trong chữ ký |
| **Generic[T]** | Lớp/giao diện có tham số kiểu T |
| **Subtype polymorphism** | Dùng kiểu con tại vị trí yêu cầu giao diện cha phù hợp |
| **Nominal typing** | Quan hệ được khai báo theo tên/kế thừa/implements |
| **Structural typing** | Phù hợp dựa trên cấu trúc giao diện |
| **Protocol** | Khai báo giao diện cấu trúc phục vụ typing Python |
| **ABC** | Lớp cơ sở trừu tượng với phương thức trừu tượng |
| **Covariance** | Giữ chiều quan hệ kiểu con khi tham số kiểu thay đổi |
| **Contravariance** | Đảo chiều quan hệ kiểu con đối với tham số kiểu |
| **Invariance** | Không tự cho thay theo hai chiều chỉ từ quan hệ kiểu con |
| **LSP** | Kiểu thay thế phải giữ hợp đồng hành vi của kiểu được yêu cầu |
| **Precondition** | Điều kiện người gọi phải thỏa trước thao tác |
| **Postcondition** | Điều được cam kết sau thao tác thành công |
| **Program invariant** | Tính chất phải được duy trì qua các trạng thái hợp lệ |
| **Contract test** | Bộ thử kiểm tra mọi hiện thực dựa trên cùng yêu cầu hành vi |
| **Dependency injection** | Cung cấp thành phần phụ thuộc từ ngoài qua giao diện |
| **Adapter** | Hiện thực giao diện bằng một công nghệ/tài nguyên cụ thể |

## 30. Kết luận

**Đa hình tham số** giải quyết việc viết cùng một thuật toán hay cấu trúc cho nhiều kiểu mà vẫn giữ được những liên hệ quan trọng giữa kiểu đầu vào và kiểu kết quả. **Đa hình kiểu con** cho phép mã phụ thuộc vào giao diện và sử dụng các hiện thực khác nhau. Chúng không phải hai cách gọi của cùng một thứ: generics trả lời **“thuật toán tổng quát trên kiểu nào?”**, còn subtyping trả lời **“đối tượng nào đáp ứng giao diện đang được yêu cầu?”**

Khả năng tái sử dụng **an toàn** không dừng ở tên lớp, kế thừa hay việc một `Protocol` được type-checker chấp nhận. Người gọi còn dựa vào **tiền điều kiện, hậu điều kiện, bất biến, quy tắc lỗi và tác động phụ**. Nguyên lý thay thế Liskov nhắc chúng ta rằng một adapter hay lớp con chỉ thật sự thay thế được khi nó giữ những lời hứa đó; **đủ chữ ký không bảo đảm đúng hành vi**.

Trong phần mềm thực tế, một `Repository[T]` cho phép dùng chung giao diện trên nhiều loại bản ghi, còn `Protocol` cho phép thay repository bộ nhớ bằng adapter DB hoặc fake kiểm thử. Nhưng generic và DI không tự bảo đảm **giao dịch, đồng thời, độ bền, phân quyền hay hiệu năng**. Khi chọn interface nhỏ, variance đúng, hợp đồng rõ và kiểm thử theo cùng tiêu chuẩn, người học có thể xây dựng những thành phần dễ mở rộng, dễ kiểm chứng và đáng tin cậy hơn trong thuật toán, ngôn ngữ lập trình, hệ điều hành, mạng và cơ sở dữ liệu.
