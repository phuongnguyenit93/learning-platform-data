# Kiểu dữ liệu trừu tượng và phân biệt giao diện với cách cài đặt

Khi viết một trình duyệt, ta cần quản lý lịch sử nút **Quay lại**. Khi xử lý yêu cầu mạng, ta cần giữ các công việc chờ đến lượt. Khi xây dựng công cụ tra cứu, ta cần tìm giá trị theo khóa. Cả ba bài toán đều liên quan đến việc lưu giữ và thao tác trên dữ liệu, nhưng **cách dữ liệu được tổ chức bên trong không nhất thiết là điều người dùng cấu trúc đó cần biết**.

Ví dụ, người dùng một **ngăn xếp (stack)** chỉ cần biết: thêm một phần tử vào đỉnh và lấy phần tử ở đỉnh ra. Người đó không cần biết stack dùng mảng, danh sách liên kết hay một vùng nhớ tự quản lý. Nếu thay cách lưu trữ mà mọi thao tác vẫn có cùng kết quả quan sát được theo hợp đồng, phần chương trình sử dụng stack không cần thay đổi.

Đó là tư tưởng của **kiểu dữ liệu trừu tượng (Abstract Data Type — ADT)**: mô tả một kiểu dữ liệu qua **các giá trị và các thao tác có ý nghĩa**, tách biệt với **chi tiết biểu diễn và thuật toán cài đặt**. Trong chương *Mô hình dữ liệu* của nền tảng khoa học máy tính, việc hiểu ADT giúp kết nối tư duy trừu tượng, đặc tả, cấu trúc dữ liệu, độ phức tạp và cách thiết kế phần mềm có thể kiểm thử, thay thế và mở rộng.

## 1. Kiểu dữ liệu trừu tượng là gì?

Một ADT là một mô hình khái niệm xác định:

1. **Miền giá trị trừu tượng** mà người dùng có thể hình dung, ví dụ một dãy có thứ tự hoặc một tập khóa–giá trị.
2. **Các thao tác được phép**, ví dụ thêm, lấy, xóa hoặc tra cứu.
3. **Ngữ nghĩa của thao tác**, tức với một trạng thái và đầu vào hợp lệ, thao tác trả kết quả nào và tạo ra trạng thái mới nào.
4. **Điều kiện sử dụng và hành vi khi lỗi**, ví dụ lấy phần tử khỏi stack rỗng phải báo lỗi hay trả một giá trị biểu thị không có kết quả.

Ví dụ, Stack có quy tắc **LIFO — Last In, First Out**: phần tử được thêm sau cùng sẽ được lấy ra trước tiên, miễn là chưa có thao tác khác làm thay đổi thứ tự đó.

Nếu thực hiện:

```text
push("A")
push("B")
push("C")
pop()       -> "C"
pop()       -> "B"
pop()       -> "A"
```

thì mọi cách cài đặt thỏa hợp đồng Stack phải có cùng hành vi LIFO. Hợp đồng **không bắt buộc** phải dùng một mảng có các ô đặt liên tiếp, cũng không bắt buộc dùng con trỏ để liên kết từng phần tử.

### “Trừu tượng” không có nghĩa “mơ hồ”

Một mô tả như “đây là cấu trúc lưu nhiều giá trị, có hàm thêm và xóa” **chưa phải đặc tả đầy đủ**: xóa phần tử đầu, cuối, ngẫu nhiên hay theo độ ưu tiên? Điều gì xảy ra khi rỗng? Phần tử trùng có được giữ không?

Trừu tượng nghĩa là **bỏ qua những chi tiết không cần cho người sử dụng**, nhưng những hành vi quan sát được vẫn cần được định nghĩa rõ. ADT tốt có thể rất chặt chẽ về ngữ nghĩa mà vẫn không nói một byte nào về cấu trúc lưu trữ bên trong.

## 2. Phân biệt ADT, giao diện và cấu trúc dữ liệu

Ba thuật ngữ thường được dùng gần nhau, nhưng trả lời những câu hỏi khác nhau:

| Khái niệm | Câu hỏi nó trả lời | Ví dụ với Stack |
| --- | --- | --- |
| **ADT — kiểu dữ liệu trừu tượng** | Dữ liệu có ý nghĩa gì và thao tác phải tuân theo quy tắc nào? | `push` thêm vào đỉnh, `pop` lấy phần tử ở đỉnh theo LIFO |
| **Giao diện (interface/API)** | Thành phần bên ngoài gọi thao tác bằng tên, tham số, kiểu trả về và lỗi gì? | `push(value)`, `pop()`, `peek()`, `is_empty()` |
| **Cấu trúc dữ liệu / biểu diễn (representation)** | Trạng thái được tổ chức trong bộ nhớ hoặc lưu trữ thế nào? | Mảng động, danh sách liên kết, mảng cố định |
| **Cài đặt (implementation)** | Dùng thuật toán nào để thực hiện những thao tác trên biểu diễn? | `append`/`pop` ở cuối mảng, hay thêm/xóa nút đầu danh sách |

Một **giao diện bằng mã nguồn** là cách cụ thể hóa các thao tác, nhưng riêng chữ ký hàm chưa nêu đủ ngữ nghĩa. Hai lớp cùng có phương thức `remove()` vẫn có thể có hành vi rất khác nếu một lớp xóa đầu hàng đợi còn lớp kia xóa một phần tử bất kỳ.

Ngược lại, ADT là mô hình mang tính **ngôn ngữ lập trình độc lập**: có thể được cài đặt trong Python, Java, C++, Rust hoặc một hệ thống phân tán. Ngôn ngữ và hệ thống kiểu ảnh hưởng cách hiện thực hợp đồng, nhưng không đổi ý tưởng LIFO của Stack.

### ADT không đồng nghĩa lớp trừu tượng

Trong lập trình hướng đối tượng, `abstract class` hoặc `interface` là **cơ chế ngôn ngữ** để tổ chức và ràng buộc các thao tác. ADT là **khái niệm đặc tả**; không bắt buộc phải có kế thừa, lớp trừu tượng hoặc một ngôn ngữ hướng đối tượng.

Một module cung cấp các hàm thao tác trên một kiểu dữ liệu được đóng gói, hoặc một giao thức các thao tác được kiểm tra bởi hệ thống kiểu, cũng có thể hiện thực ADT. Điều quan trọng vẫn là **hợp đồng hành vi và tính che giấu biểu diễn**.

### ADT và mô hình dữ liệu không hoàn toàn giống nhau

Một schema JSON mô tả bản ghi gồm `user_id`, `email` và `created_at` chủ yếu cho biết **hình dạng và ràng buộc dữ liệu**. Một ADT còn quy định **các thao tác và quy tắc biến đổi trạng thái**; ví dụ Set quy định thêm phần tử đã có không làm tăng số phần tử. Hai góc nhìn có thể bổ sung nhau khi thiết kế hệ thống.

## 3. Đặc tả hình thức một Stack

Để thấy rõ phân biệt giữa hành vi và cài đặt, ta mô tả Stack các phần tử thuộc kiểu `T` bằng **một dãy trừu tượng**:

\[
s=\langle x_1,x_2,\ldots,x_n\rangle,
\]

trong đó `x_1` ở **đáy**, `x_n` ở **đỉnh**, và `n\ge0`. Dãy rỗng ký hiệu `\langle\rangle`.

Các thao tác có thể được mô tả như sau:

| Thao tác | Tiền điều kiện | Giá trị trả về | Trạng thái sau thao tác |
| --- | --- | --- | --- |
| `empty()` | Không | Stack rỗng | `\langle\rangle` |
| `push(x)` | Có một Stack hợp lệ | Không bắt buộc trả giá trị | `\langle x_1,\ldots,x_n,x\rangle` |
| `peek()` | `n>0` | `x_n` | Không đổi |
| `pop()` | `n>0` | `x_n` | `\langle x_1,\ldots,x_{n-1}\rangle` |
| `is_empty()` | Không | `n=0` | Không đổi |
| `len()` | Không | `n` | Không đổi |

**Hành vi khi rỗng:** trong bài học này, ta chọn `peek` và `pop` **ném `IndexError`** nếu Stack rỗng. Đây là một quyết định của hợp đồng; một thiết kế khác có thể chọn kiểu kết quả `Option[T]` hoặc mã lỗi rõ ràng. Không có quy tắc duy nhất phù hợp với mọi ngôn ngữ và ứng dụng.

### Các định luật quan sát được của Stack

Với mọi Stack hợp lệ `s` và giá trị `x`:

\[
\operatorname{peek}(\operatorname{push}(s,x))=x.
\]

Nếu `push` được biểu diễn như phép biến đổi trạng thái thuần túy, thì `pop` ngay sau `push` trả lại `x` **và khôi phục trạng thái `s`**:

\[
\operatorname{pop}(\operatorname{push}(s,x))=(x,s).
\]

Ngoài ra:

\[
\begin{aligned}
&\operatorname{isEmpty}(\operatorname{empty}())=\text{true},\\
&\operatorname{len}(\operatorname{push}(s,x))=\operatorname{len}(s)+1.
\end{aligned}
\]

Trong mã có trạng thái thay đổi tại chỗ, `push(s,x)` không nhất thiết trả một Stack mới; các công thức trên là **ký hiệu mô hình** để diễn tả điều quan sát được sau một chuỗi lời gọi, không phải cú pháp Python cần thực thi nguyên văn.

### Điều không được suy ra từ đặc tả

Hợp đồng Stack ở trên **không nói**:

- Bộ nhớ dùng mảng hay con trỏ.
- Có cấp phát động khi thêm phần tử hay không.
- Lấy phần tử mất bao nhiêu nanosecond.
- Thứ tự vật lý của những ô lưu trữ.
- Có an toàn khi nhiều luồng gọi đồng thời hay không.
- Có giới hạn dung lượng hay không, ngoài những ràng buộc mà giao diện công bố.

Những điều này là **thuộc tính cài đặt hoặc bảo đảm phi chức năng**, cần xem tài liệu riêng nếu người dùng phụ thuộc vào chúng.

## 4. Viết giao diện Stack bằng Python Protocol

Python hỗ trợ khái niệm `Protocol` trong hệ thống gợi ý kiểu. Ta có thể viết **giao diện cấu trúc** cho các thao tác của Stack như sau:

```python
from typing import Protocol, TypeVar

T = TypeVar("T")


class Stack(Protocol[T]):
    def push(self, value: T) -> None: ...
    def pop(self) -> T: ...
    def peek(self) -> T: ...
    def is_empty(self) -> bool: ...
    def __len__(self) -> int: ...
```

Hình thức này mô tả rằng đối tượng tương thích cần có những phương thức với chữ ký thích hợp. Một công cụ kiểm tra kiểu tĩnh có thể giúp phát hiện những trường hợp thiếu phương thức hoặc sử dụng kiểu không phù hợp.

Tuy nhiên, `Protocol` **không tự chứng minh quy tắc LIFO**. Một lớp có các chữ ký trên nhưng `pop` luôn trả phần tử cũ nhất vẫn sai về **hợp đồng ADT**. Trong Python, type hints cũng không tự thực thi kiểm tra kiểu tại runtime trong mọi lời gọi.

Muốn đặc tả đầy đủ, ta cần kết hợp:

1. **Chữ ký và kiểu** của những thao tác.
2. **Tiền điều kiện, hậu điều kiện và quy tắc lỗi**.
3. **Các định luật hành vi**, như `pop` sau `push` trả phần tử vừa thêm.
4. **Kiểm thử hoặc chứng minh** xác nhận mỗi cài đặt tuân thủ hợp đồng.

```text
Ứng dụng / thuật toán
        |
        v
   Giao diện Stack
      /      \
     v        v
Stack bằng  Stack bằng
mảng động   danh sách liên kết
```

Đường phụ thuộc mong muốn là **ứng dụng phụ thuộc giao diện**, còn cách biểu diễn là chi tiết có thể thay đổi bên dưới.

## 5. Cài đặt thứ nhất: Stack bằng mảng động

Trong Python, `list` là một dãy có thứ tự, thường được triển khai bằng mảng động. Ta có thể dùng cuối danh sách làm đỉnh Stack:

```python
from typing import Generic


class ArrayStack(Generic[T]):
    def __init__(self) -> None:
        self._data: list[T] = []

    def push(self, value: T) -> None:
        self._data.append(value)

    def pop(self) -> T:
        if not self._data:
            raise IndexError("Stack rỗng")
        return self._data.pop()

    def peek(self) -> T:
        if not self._data:
            raise IndexError("Stack rỗng")
        return self._data[-1]

    def is_empty(self) -> bool:
        return len(self._data) == 0

    def __len__(self) -> int:
        return len(self._data)
```

Thử thao tác:

```python
s = ArrayStack[int]()
s.push(10)
s.push(20)
print(s.peek())      # 20
print(len(s))        # 2
print(s.pop())       # 20
print(s.pop())       # 10
print(s.is_empty())  # True
```

### Điểm quan trọng về chi phí

- `peek` và `len` dùng `O(1)` thao tác ở mức mô hình dãy của Python.
- `pop` ở **cuối** `list` thường có chi phí `O(1)`.
- `append` ở cuối có chi phí **`O(1)` phân bổ (amortized)**, không cam kết mọi lần gọi có thời gian y hệt nhau: có thời điểm mảng phải tăng dung lượng và sao chép tham chiếu.
- Bộ nhớ chứa `n` phần tử có quy mô `O(n)`, còn có thể có **dung lượng dự phòng** do chính sách mở rộng mảng.

Nếu viết `pop(0)` thay vì `pop()`, Python phải dịch các phần tử sau vị trí 0, nên thường có chi phí `O(n)`. Cùng một `list`, việc chọn **đầu hay cuối** làm đỉnh ảnh hưởng độ phức tạp của thao tác.

### Vì sao thuộc tính `_data` nên được xem là riêng tư?

Dấu gạch dưới trong Python là **quy ước giao tiếp**, không ngăn truy cập tuyệt đối. Người dùng vẫn có thể viết `s._data.clear()`, nhưng làm vậy đã **vượt qua giao diện**. Một thuật toán phụ thuộc vào `_data` không còn độc lập với cách cài đặt và có thể hỏng khi chuyển sang Stack bằng danh sách liên kết.

Trong thiết kế ADT, ta cố ý giữ chi tiết biểu diễn sau một **ranh giới trừu tượng**, đồng thời quy định những thao tác được hỗ trợ công khai.

## 6. Cài đặt thứ hai: Stack bằng danh sách liên kết

Thay vì cất mọi phần tử trong một mảng động, ta có thể lưu chúng vào các **nút (node)**. Mỗi nút giữ một giá trị và một tham chiếu tới nút kế tiếp. Tham chiếu `head` trỏ tới **đỉnh** Stack.

```text
Sau push("A"), push("B"), push("C"):

head
 |
 v
["C"] -> ["B"] -> ["A"] -> None

pop() trả "C", rồi head chuyển tới nút "B".
```

Một cách cài đặt có thể dùng lớp nút và đối tượng Stack như sau. Đoạn mã tiếp tục dùng `T` và `Generic` đã khai báo trong các ví dụ trước:

```python
from dataclasses import dataclass
from typing import Optional


@dataclass
class _Node(Generic[T]):
    value: T
    next: Optional["_Node[T]"] = None


class LinkedStack(Generic[T]):
    def __init__(self) -> None:
        self._head: Optional[_Node[T]] = None
        self._size = 0

    def push(self, value: T) -> None:
        self._head = _Node(value, self._head)
        self._size += 1

    def pop(self) -> T:
        node = self._head
        if node is None:
            raise IndexError("Stack rỗng")
        self._head = node.next
        self._size -= 1
        return node.value

    def peek(self) -> T:
        if self._head is None:
            raise IndexError("Stack rỗng")
        return self._head.value

    def is_empty(self) -> bool:
        return self._head is None

    def __len__(self) -> int:
        return self._size
```

Nếu người dùng chỉ quan sát qua các phương thức đã định nghĩa, `LinkedStack` có hành vi LIFO giống `ArrayStack`:

```python
s = LinkedStack[str]()
s.push("A")
s.push("B")
s.push("C")

print(s.peek())       # C
print(s.pop())        # C
print(s.pop())        # B
print(len(s))         # 1
print(s.pop())        # A
print(s.is_empty())   # True
```

### Đổi cách lưu không có nghĩa đổi ADT

So sánh ở mức mô hình chi phí cơ bản:

| Đặc điểm | Stack bằng `list` | Stack bằng danh sách liên kết |
| --- | --- | --- |
| `push` | `O(1)` phân bổ, đôi lúc phải tăng dung lượng mảng | `O(1)` thao tác liên kết, thường cấp phát một nút |
| `pop` | `O(1)` ở cuối mảng | `O(1)` ở nút đầu |
| `peek` | `O(1)` | `O(1)` |
| `len` | `O(1)` | `O(1)` nếu lưu `_size` |
| Đặc trưng bộ nhớ | Tham chiếu nằm liên tiếp trong mảng động, có thể dư dung lượng | Mỗi phần tử có thêm nút và tham chiếu liên kết |
| Tính cục bộ bộ nhớ | Thường thuận lợi hơn khi duyệt vùng tham chiếu liên tục | Nút có thể phân tán trong bộ nhớ |

Không thể kết luận `LinkedStack` luôn nhanh hơn chỉ vì `push` có `O(1)` trong trường hợp xấu ở mô hình thao tác liên kết. **Cấp phát nút, thu gom rác, cache và bộ nhớ phụ** có thể làm chênh lệch thời gian thực. Hai cấu trúc có cùng Big O ở các thao tác công khai nhưng hệ số và hành vi phân bổ bộ nhớ khác nhau.

Với `LinkedStack`, nếu bỏ `_size` thì `len` có thể cần duyệt mọi nút `O(n)`. Do vậy ngay cả trong cùng một biểu diễn liên kết, **lựa chọn cài đặt** còn quyết định một số bảo đảm chi phí.

## 7. Thay thế cài đặt mà không sửa thuật toán sử dụng

Một lợi ích thực tế của việc phụ thuộc vào giao diện là viết thuật toán **độc lập với biểu diễn**. Ví dụ, hàm sau lấy mọi phần tử khỏi Stack và trả thành một danh sách theo thứ tự từ đỉnh xuống đáy:

```python
def drain_stack(stack: Stack[T]) -> list[T]:
    result: list[T] = []
    while not stack.is_empty():
        result.append(stack.pop())
    return result
```

Hàm sử dụng `pop`, `is_empty` và quy tắc LIFO; nó **không đọc** `_data` hoặc `_head`.

```python
a = ArrayStack[int]()
b = LinkedStack[int]()

for item in (10, 20, 30):
    a.push(item)
    b.push(item)

print(drain_stack(a))  # [30, 20, 10]
print(drain_stack(b))  # [30, 20, 10]
```

Ở đây `drain_stack` **tiêu thụ** Stack đầu vào; sau khi chạy, Stack rỗng. Đây là tác dụng phụ thuộc hợp đồng, cần nêu rõ. Nếu người gọi muốn giữ trạng thái ban đầu, giao diện phải hỗ trợ một cách đọc không phá hủy, bản sao hoặc thuật toán khác; không được tự giả định `pop` chỉ đọc.

### Tính thay thế (substitutability)

Ta có thể thay `ArrayStack` bằng `LinkedStack` khi:

1. Cả hai cung cấp **cùng giao diện mà chương trình cần**.
2. Cả hai giữ **cùng ngữ nghĩa thao tác**, kể cả kết quả, thay đổi trạng thái và xử lý trường hợp rỗng.
3. Không có khác biệt phi chức năng nào vi phạm yêu cầu **đã công bố và được người gọi phụ thuộc**, chẳng hạn thời hạn phản hồi hoặc an toàn đồng thời.

Việc có cùng tên phương thức **không đủ**. Một “Stack” có `pop` trả phần tử đầu tiên được thêm vào thực chất có hành vi giống Queue trong chuỗi thao tác nêu trên; nó không phải một thay thế đúng của Stack LIFO.

### Kiểm thử cùng một bộ hợp đồng

Thay vì viết test phụ thuộc vào từng cấu trúc nội bộ, ta có thể áp dụng **một bộ kiểm thử hành vi** cho mọi cài đặt:

```python
def check_stack_contract(make_stack) -> None:
    s = make_stack()
    assert s.is_empty()
    assert len(s) == 0

    s.push(10)
    s.push(20)
    assert len(s) == 2
    assert s.peek() == 20
    assert len(s) == 2  # peek không được xóa
    assert s.pop() == 20
    assert s.pop() == 10
    assert s.is_empty()

    try:
        s.pop()
    except IndexError:
        pass
    else:
        raise AssertionError("pop trên Stack rỗng phải báo IndexError")


check_stack_contract(ArrayStack)
check_stack_contract(LinkedStack)
```

Bộ test này kiểm tra một số quy tắc quan trọng, nhưng không chứng minh được tất cả chuỗi thao tác tùy ý. Với kiểm thử dựa trên thuộc tính (*property-based testing*), ta có thể sinh nhiều chuỗi `push`, `pop`, `peek` hợp lệ và so kết quả quan sát được với **mô hình tham chiếu** của Stack.

**Lưu ý:** Một test làm cả hai cài đặt chạy qua nhưng đặc tả test sai vẫn không bảo đảm ADT đúng. Phải tách **đặc tả hành vi** khỏi **mã cài đặt** và kiểm tra rằng bộ test thực sự nắm bắt những quy luật nghiệp vụ cần thiết.

## 8. Bất biến biểu diễn và hàm trừu tượng hóa

Để giải thích chặt chẽ tại sao hai cách cài đặt đại diện cho cùng một ADT, ta phân biệt hai tầng trạng thái:

- **Trạng thái cụ thể (concrete state):** dữ liệu thật trong đối tượng, ví dụ một `list` hoặc những nút liên kết.
- **Trạng thái trừu tượng (abstract state):** dãy giá trị từ đáy đến đỉnh mà người dùng Stack được phép quan sát.

Một **hàm trừu tượng hóa (abstraction function)** ánh xạ trạng thái cụ thể hợp lệ thành trạng thái trừu tượng:

\[
\alpha:\mathrm{ConcreteState}\longrightarrow\mathrm{AbstractState}.
\]

### Với ArrayStack

Nếu `_data=[A,B,C]` và cuối danh sách là đỉnh, ta định nghĩa:

\[
\alpha_{\mathrm{array}}([A,B,C])=\langle A,B,C\rangle.
\]

### Với LinkedStack

Nếu chuỗi nút từ `_head` có thứ tự `C\to B\to A\to None`, `C` là đỉnh và `A` là đáy. Ta định nghĩa:

\[
\alpha_{\mathrm{linked}}(C\to B\to A)=\langle A,B,C\rangle.
\]

Với hai trạng thái cụ thể khác nhau, hàm `\alpha` cho **cùng một trạng thái trừu tượng**.

### Bất biến biểu diễn (representation invariant)

Không phải mọi cấu hình dữ liệu trong bộ nhớ đều là trạng thái hợp lệ. Ví dụ với `LinkedStack`, cần giữ:

1. Chuỗi nút bắt đầu từ `_head` **không có chu trình**.
2. Mọi nút trong chuỗi đều là phần tử thuộc Stack này.
3. `_size` bằng đúng số nút có thể đi tới từ `_head`.
4. `_head is None` khi và chỉ khi `_size == 0`.

Các tính chất đó là **bất biến biểu diễn**. Khi `push` thêm nút hoặc `pop` bỏ nút, cài đặt phải giữ chúng đúng. Nếu `_size` bằng 3 trong khi chỉ có 2 nút, kết quả `len(s)` không còn nhất quán với mô hình trừu tượng.

### Sơ đồ quan hệ

```mermaid
flowchart TB
    A["Hợp đồng ADT Stack: dãy từ đáy đến đỉnh"] 
    B["ArrayStack: _data = [A, B, C]"]
    C["LinkedStack: head -> C -> B -> A"]
    B -- "Hàm trừu tượng hóa alpha_array" --> A
    C -- "Hàm trừu tượng hóa alpha_linked" --> A
    D["Các thao tác push / pop / peek"] --> B
    D --> C
```

Một chứng minh cài đặt đúng có thể dựa trên **mô phỏng (simulation)**: nếu một trạng thái cụ thể biểu diễn trạng thái trừu tượng `s`, thì thực hiện thao tác trên cài đặt phải đưa tới trạng thái cụ thể mới biểu diễn đúng trạng thái được định nghĩa bởi thao tác trừu tượng, đồng thời trả đúng kết quả.

Ví dụ `pop` của `LinkedStack` phải trả `value` của nút đầu, đổi `_head` sang `next` và giảm `_size`. Nếu ban đầu `\alpha` là `\langle A,B,C\rangle`, sau `pop` nó phải là `\langle A,B\rangle` và kết quả trả về là `C`.

Đây là liên hệ trực tiếp giữa **ADT**, **đặc tả tiền/hậu điều kiện**, **bất biến** và **độ đúng chương trình**.

## 9. Queue: cùng thao tác thêm và lấy nhưng ngữ nghĩa khác

**Hàng đợi (Queue)** có quy tắc **FIFO — First In, First Out**: phần tử vào trước được lấy ra trước. Một giao diện Queue có thể gồm:

- `enqueue(x)`: thêm `x` vào cuối hàng.
- `dequeue()`: lấy và trả phần tử đầu hàng.
- `front()`: xem phần tử đầu mà không xóa.
- `is_empty()` và `len()`.

Với trạng thái trừu tượng là `\langle A,B,C\rangle`, trong đó `A` là đầu hàng:

\[
\operatorname{enqueue}(\langle A,B,C\rangle,D)
=\langle A,B,C,D\rangle,
\]

\[
\operatorname{dequeue}(\langle A,B,C\rangle)
=(A,\langle B,C\rangle).
\]

Thứ tự quan sát được:

```text
enqueue("A")
enqueue("B")
enqueue("C")
dequeue()    -> "A"
dequeue()    -> "B"
dequeue()    -> "C"
```

### Chọn cấu trúc dữ liệu cho Queue

| Cài đặt | `enqueue` | `dequeue` | Ghi chú |
| --- | --- | --- | --- |
| Mảng động, thêm cuối, xóa đầu trực tiếp | `O(1)` phân bổ | `O(n)` nếu phải dịch các phần tử | Dễ viết, nhưng không phù hợp hàng đợi lớn cần xóa đầu liên tục |
| Bộ đệm vòng trên mảng | `O(1)` | `O(1)` | Cần quản lý `head`, `tail`, rỗng/đầy và chính sách dung lượng |
| Danh sách liên kết có đầu/cuối | `O(1)` | `O(1)` | Cần giữ đúng liên kết và trạng thái rỗng |
| `collections.deque` trong Python | Thường `O(1)` ở hai đầu | Thường `O(1)` ở hai đầu | Phù hợp cho nhiều hàng đợi thông thường trong bộ nhớ |

Ví dụ Python:

```python
from collections import deque

queue = deque()
queue.append("A")
queue.append("B")
queue.append("C")

print(queue.popleft())  # A
print(queue.popleft())  # B
print(queue.popleft())  # C
```

**Tính đúng FIFO** và **chi phí `O(1)` của thao tác** là hai khía cạnh khác nhau. Một cách cài đặt Queue xóa đầu mảng bằng dịch `n-1` phần tử vẫn có thể **đúng về kết quả**, nhưng không phù hợp nếu hợp đồng hiệu năng yêu cầu lấy đầu hàng nhanh khi `n` lớn.

### Khi nào thứ tự FIFO không đủ?

Một hàng đợi xử lý tác vụ có thể thêm yêu cầu về:

- dung lượng tối đa và cách xử lý khi đầy;
- nhiều người sản xuất/nhiều người tiêu thụ đồng thời;
- bảo đảm mỗi tác vụ chỉ xử lý một lần hay có thể giao lại;
- dữ liệu được giữ bền vững khi tiến trình chết;
- công bằng, ưu tiên hoặc thời hạn xử lý.

Những yêu cầu này **không tự suy ra từ ADT Queue FIFO cơ bản**. Chúng thuộc **hợp đồng mở rộng của hệ thống** và có thể đòi hỏi kỹ thuật cài đặt ở nhiều tầng.

## 10. Set và Map: hai ADT thường gặp khi mô hình hóa dữ liệu

Không phải ADT nào cũng mô tả một chuỗi có thứ tự. **Set** và **Map** thể hiện rõ sự khác biệt giữa **ý nghĩa của dữ liệu** và **cách lưu trữ**.

### Set: tập các phần tử phân biệt

ADT Set mô hình hóa một tập các giá trị **không có phần tử trùng theo quan hệ bằng nhau đã định nghĩa**. Những thao tác có thể gồm:

| Thao tác | Ý nghĩa trừu tượng |
| --- | --- |
| `add(x)` | Bảo đảm `x` thuộc tập |
| `remove(x)` | Loại `x` khỏi tập theo quy tắc nếu thiếu |
| `contains(x)` | Cho biết `x` có thuộc tập không |
| `size()` | Trả số phần tử phân biệt |
| `union(A,B)` | Tập gồm phần tử thuộc `A` hoặc `B` |
| `intersection(A,B)` | Tập gồm phần tử đồng thời thuộc `A` và `B` |

Hai định luật đặc trưng:

\[
\operatorname{add}(\operatorname{add}(S,x),x)
=\operatorname{add}(S,x)
\]

xét theo **trạng thái tập hợp**, và:

\[
x\in\operatorname{add}(S,x).
\]

Tính chất thêm lại không tạo phần tử thứ hai là một **hợp đồng ngữ nghĩa**. Cài đặt bằng mảng đã sắp hoặc bảng băm đều phải giữ quy tắc đó.

```python
permissions = set()
permissions.add("read")
permissions.add("read")
permissions.add("write")

print(len(permissions))    # 2
print("read" in permissions)  # True
```

Không được mặc định **thứ tự duyệt** là một phần của hợp đồng Set toán học. Một cài đặt có thể lưu phần tử theo thứ tự tăng, theo vị trí băm hoặc theo quy tắc khác. Nếu ứng dụng cần thứ tự duyệt ổn định, phải chọn hoặc công bố **ADT/giao diện có bảo đảm thứ tự**.

### Map: ánh xạ từ khóa sang giá trị

ADT Map, còn gọi là Dictionary hoặc Associative Array tùy ngôn ngữ và quy ước, mô hình hóa một ánh xạ hữu hạn:

\[
M:K\rightharpoonup V,
\]

nghĩa là mỗi khóa hiện diện ánh xạ tới **một** giá trị thuộc miền `V`.

Các thao tác thường có:

- `put(k,v)`: thêm hoặc cập nhật giá trị tại khóa `k`.
- `get(k)`: tìm giá trị theo khóa, hoặc áp dụng quy tắc thiếu khóa.
- `contains_key(k)`: kiểm tra khóa hiện diện.
- `remove(k)`: xóa ánh xạ tại khóa, với hợp đồng lỗi hoặc giá trị trả về cụ thể.
- `size()`: số khóa hiện diện.

Định luật đặc trưng:

\[
\operatorname{get}(\operatorname{put}(M,k,v),k)=v,
\]

theo ký hiệu thao tác thuần túy trên trạng thái trừu tượng. Nếu `put` trên một khóa đã tồn tại mang nghĩa **ghi đè**, số khóa không tăng.

```python
scores = {}
scores["U1"] = 70
scores["U2"] = 85
scores["U1"] = 90

print(len(scores))    # 2, không phải 3
print(scores["U1"])   # 90
```

### Hash Map và Tree Map là các cài đặt có đặc tính khác nhau

Map có thể được cài đặt bằng:

| Biểu diễn | Tra cứu theo khóa | Duyệt theo thứ tự khóa | Ghi chú |
| --- | --- | --- | --- |
| Bảng băm (*hash table*) | `O(1)` trung bình/kỳ vọng dưới giả định phân bố phù hợp | Không tự bảo đảm thứ tự khóa | Cần hàm băm phù hợp với quan hệ bằng nhau, xử lý va chạm và hệ số tải |
| Cây tìm kiếm nhị phân cân bằng | `O(\log n)` trường hợp xấu theo mô hình so sánh | Thuận tiện để duyệt theo khóa tăng | Cần quan hệ thứ tự và thao tác cân bằng |
| Danh sách các cặp khóa–giá trị | `O(n)` tìm tuyến tính | Tùy cách lưu | Đơn giản, có thể hợp lý khi `n` rất nhỏ |

Không có cách cài đặt nào luôn tốt hơn. Nếu bài toán cần truy vấn khóa trong **một khoảng** hoặc duyệt theo **thứ tự sắp xếp**, cây cân bằng thường cung cấp thao tác phù hợp hơn bảng băm cơ bản. Nếu mục tiêu chủ yếu là tra cứu chính xác theo khóa, bảng băm thường rất hiệu quả trong điều kiện phù hợp.

**Cảnh báo về khóa:** nếu dùng băm, các khóa được xem là bằng nhau phải có mã băm tương thích; việc thay đổi nội dung khóa làm thay đổi mã băm sau khi đã đưa vào bảng có thể khiến tra cứu sai. Nếu dùng cây, bộ so sánh phải có tính chất thứ tự đủ nhất quán. Những điều kiện này thuộc **hợp đồng về khóa và phép so sánh**.

## 11. Priority Queue: cùng tên “hàng đợi”, quy tắc lấy khác FIFO

**Hàng đợi ưu tiên (Priority Queue)** không nhất thiết trả phần tử được thêm sớm nhất. Trong một **min-priority queue**, thao tác `extract_min` lấy phần tử có **độ ưu tiên nhỏ nhất** theo quan hệ thứ tự đã định nghĩa.

Giả sử các tác vụ có cặp `(priority, task)`:

```text
insert(5, "Làm báo cáo")
insert(1, "Xử lý cảnh báo")
insert(3, "Dọn bộ nhớ đệm")

extract_min() -> (1, "Xử lý cảnh báo")
extract_min() -> (3, "Dọn bộ nhớ đệm")
extract_min() -> (5, "Làm báo cáo")
```

Thao tác có thể gồm:

| Thao tác | Hợp đồng |
| --- | --- |
| `insert(priority, item)` | Thêm mục mới với độ ưu tiên |
| `peek_min()` | Xem mục nhỏ nhất nhưng không xóa |
| `extract_min()` | Trả và xóa một mục có độ ưu tiên nhỏ nhất |
| `is_empty()` | Kiểm tra rỗng |

**Nếu có nhiều mục cùng độ ưu tiên**, một Priority Queue cơ bản có thể **không cam kết thứ tự lấy giữa chúng**. Nếu yêu cầu vào trước lấy trước trong cùng mức ưu tiên, cần đưa sự **ổn định (stability)** vào hợp đồng.

### Hai cài đặt khác nhau

1. **Mảng không sắp:** thêm `O(1)` phân bổ, nhưng lấy phần tử nhỏ nhất có thể cần quét `O(n)`.
2. **Binary heap:** giữ một cấu trúc cây nhị phân gần đầy với bất biến thứ tự cha–con, giúp thêm và lấy cực tiểu `O(\log n)`, xem cực tiểu `O(1)`.

Heap là **cấu trúc dữ liệu cài đặt**, còn Priority Queue là **ADT**. Một heap cũng có thể được dùng để xây dựng heapsort hoặc những thao tác khác; tên cấu trúc dữ liệu không quy định duy nhất giao diện.

### Ví dụ min-priority queue ổn định bằng heap của Python

```python
import heapq


class StableMinPriorityQueue:
    def __init__(self):
        self._heap = []
        self._next_sequence = 0

    def insert(self, priority: int, item):
        sequence = self._next_sequence
        self._next_sequence += 1
        heapq.heappush(self._heap, (priority, sequence, item))

    def extract_min(self):
        if not self._heap:
            raise IndexError("Priority Queue rỗng")
        priority, _, item = heapq.heappop(self._heap)
        return priority, item

    def is_empty(self):
        return not self._heap


q = StableMinPriorityQueue()
q.insert(2, "A")
q.insert(1, "B")
q.insert(2, "C")

print(q.extract_min())  # (1, 'B')
print(q.extract_min())  # (2, 'A')
print(q.extract_min())  # (2, 'C')
```

Vì mỗi mục có `sequence` **khác nhau và tăng dần**, hai mục cùng mức ưu tiên được so sánh theo thứ tự chèn. Trong phạm vi chương trình này, `priority` phải là các số nguyên so sánh nhất quán; ví dụ chưa hỗ trợ thay độ ưu tiên của mục đã có, hủy mục theo khóa hoặc đồng thời nhiều luồng.

Ở một hệ thống lập lịch thực tế, độ ưu tiên còn có thể liên quan tới **đói tài nguyên (starvation)**: tác vụ có ưu tiên thấp có thể chờ rất lâu nếu tác vụ ưu tiên cao liên tục xuất hiện. Đó là vấn đề chính sách lập lịch, không tự được giải quyết chỉ vì dùng heap.

## 12. Hợp đồng chức năng và hợp đồng phi chức năng

**Hợp đồng chức năng** trả lời “thao tác có kết quả và thay đổi trạng thái thế nào?”. **Hợp đồng phi chức năng** nêu các bảo đảm mà ứng dụng có thể cần nhưng không phải là quy luật dữ liệu thuần túy:

- Độ phức tạp `O(1)`, `O(\log n)` hay `O(n)`; có phải phân bổ/kỳ vọng không?
- Bộ nhớ phụ; có giới hạn dung lượng hay không?
- Có an toàn cho nhiều luồng, nhiều tiến trình hoặc nhiều máy không?
- Có bền vững sau khi ứng dụng tắt hoặc máy mất điện không?
- Có giữ thứ tự duyệt, thứ tự chèn hay thứ tự theo khóa không?
- Có thể chặn đợi, trả lỗi timeout hoặc hủy thao tác không?

### Vì sao sự phân biệt này quan trọng?

Giả sử một chương trình yêu cầu:

> “Tôi cần Queue FIFO, lấy và thêm mỗi phần tử có thời gian tối đa nhỏ hơn một ngưỡng trong mọi trường hợp.”

Một cài đặt dùng `list.pop(0)` có thể đúng FIFO nhưng không phù hợp với **bảo đảm hiệu năng** khi hàng dài. Một cài đặt bộ đệm vòng có thể thỏa chi phí thao tác nhưng có **dung lượng cố định** và báo lỗi khi đầy; nếu nghiệp vụ yêu cầu hàng đợi có thể tăng không giới hạn theo tài nguyên, nó cũng không hoàn toàn thay thế được mà không đổi hợp đồng.

Ngược lại, nếu ứng dụng xử lý hàng chờ nhỏ vài phần tử và không có yêu cầu hiệu năng nghiêm ngặt, một cài đặt đơn giản có thể phù hợp hơn giải pháp phức tạp.

### Bảng đối chiếu mô hình và yêu cầu

| Yêu cầu quan sát được | Là một phần của ADT cơ bản? | Thường cần đặc tả thêm? |
| --- | --- | --- |
| Stack trả phần tử cuối được thêm | Có, định nghĩa LIFO | Không |
| Queue trả phần tử đầu được thêm | Có, định nghĩa FIFO | Không |
| Set không có phần tử trùng | Có | Cần nêu quan hệ bằng nhau |
| Priority Queue lấy độ ưu tiên nhỏ nhất | Có với min-priority queue | Cần nêu thứ tự giữa các mục bằng ưu tiên |
| `pop` chạy dưới 1 ms trong mọi trường hợp | Không | Có, hợp đồng hiệu năng/môi trường |
| Dữ liệu còn sau khi tiến trình chết | Không | Có, hợp đồng bền vững |
| Cùng lúc 20 luồng gọi `push` và `pop` an toàn | Không | Có, hợp đồng đồng thời |
| Có thể duyệt Map theo thứ tự khóa | Không với Map chung | Có, ví dụ Ordered Map |

Trong hệ thống phần mềm, **ngữ nghĩa đúng** là điều kiện cần, nhưng chưa đủ để đáp ứng mọi yêu cầu về tốc độ, độ bền và khả năng phối hợp.

## 13. Đóng gói, dữ liệu có thể thay đổi và quyền sở hữu

**Đóng gói (encapsulation)** giúp giữ trạng thái cụ thể sau một giao diện và giới hạn cách phần còn lại của chương trình thay đổi nó. Nhưng chỉ giấu tên trường chưa đủ: giá trị được truyền vào hoặc trả ra cũng có thể là **đối tượng có thể thay đổi**.

### Aliasing: hai tên cùng tham chiếu một đối tượng

Xét Python:

```python
record = {"status": "new"}
stack = ArrayStack[dict]()
stack.push(record)

record["status"] = "done"
print(stack.peek()["status"])  # done
```

`push` lưu **tham chiếu** đến `record`, nên thay đổi đối tượng thông qua tên `record` cũng ảnh hưởng giá trị quan sát được qua Stack. Điều này **không vi phạm LIFO**: phần tử ở đỉnh vẫn là cùng đối tượng. Nhưng nếu hợp đồng mong muốn **giữ ảnh chụp bất biến tại thời điểm thêm**, cài đặt phải sao chép, dùng giá trị bất biến hoặc áp dụng quy định quyền sở hữu phù hợp.

### Các chính sách có thể chọn

| Chính sách | Ý nghĩa | Đánh đổi |
| --- | --- | --- |
| Giữ tham chiếu | Nhiều nơi cùng nhìn một đối tượng | Nhanh và ít sao chép, nhưng thay đổi từ bên ngoài có thể quan sát được |
| Sao chép nông (*shallow copy*) | Sao chép lớp chứa bên ngoài | Các đối tượng lồng bên trong có thể vẫn được dùng chung |
| Sao chép sâu (*deep copy*) | Sao chép cả đồ thị đối tượng theo cơ chế hỗ trợ | Có thể tốn thời gian/bộ nhớ; khó với tài nguyên, chu trình, đối tượng đặc biệt |
| Chỉ chấp nhận giá trị bất biến | Hạn chế thay đổi sau khi thêm | Phù hợp nhiều bài toán, nhưng cần quy tắc về tính bất biến |
| Chuyển quyền sở hữu | Bên giao không được sửa dữ liệu sau khi chuyển | Cần hỗ trợ từ hệ thống kiểu hoặc kỷ luật chương trình |

**ADT không tự ra quyết định** giữa các cách này. Cần quy định trong hợp đồng nếu sự khác biệt có thể ảnh hưởng tới ứng dụng.

### Trả cấu trúc bên trong có thể phá bất biến

Giả sử `ArrayStack` bổ sung phương thức:

```python
def data(self):
    return self._data
```

Người dùng có thể gọi `stack.data().clear()` hoặc chèn/xóa trực tiếp mà bỏ qua những ràng buộc mong muốn. Với một số ADT như Priority Queue, việc sửa trực tiếp mảng heap có thể **phá bất biến thứ tự** và làm `extract_min` cho kết quả sai.

Nếu cần khả năng duyệt mà không cho sửa nội bộ, có thể trả một bản sao, một đối tượng chỉ đọc hoặc một iterator có ngữ nghĩa rõ. Mỗi cách có thể thêm chi phí và phải nêu **thứ tự duyệt, tính nhất quán khi có sửa đổi và độ phức tạp**.

### Quy tắc bằng nhau cũng là một phần của mô hình

Trong Set hoặc Map, câu “hai khóa bằng nhau” cần được xác định bằng một quan hệ ổn định. Với bảng băm, nếu `a == b` thì cần mã băm tương thích để không đặt hai giá trị bằng nhau vào những nhóm không thể tìm thấy nhau. Với cây tìm kiếm, phép so sánh thứ tự phải tương thích với ý nghĩa khóa.

Một đối tượng có những trường định danh **thay đổi sau khi đã đưa vào Set/Map** dễ tạo ra lỗi. Trong Python, nhiều kiểu có thể thay đổi như `list` không hashable; việc này giúp ngăn một nhóm sai sót, nhưng lập trình viên vẫn cần hiểu yêu cầu về khóa của cấu trúc mình dùng.

## 14. Thiết kế giao diện để có thể phát triển theo thời gian

Một giao diện hữu ích là giao diện **đủ để biểu đạt nhu cầu** mà không buộc người gọi phải biết chi tiết cài đặt.

### Chỉ công bố những thao tác có ý nghĩa

Với Stack, nên ưu tiên:

```text
push(value)
pop()
peek()
is_empty()
len()
```

thay vì công bố:

```text
get_internal_array()
set_head_pointer(...)
resize_raw_storage(...)
```

Nhóm thứ hai là những thao tác gắn chặt với biểu diễn. Nếu ứng dụng sử dụng chúng, chuyển từ mảng sang danh sách liên kết sẽ khó hơn hoặc không thể thay thế mà không sửa mã.

### Có nên thêm `clear`, `copy`, `iterate` không?

Có thể, nếu ứng dụng thực sự cần và có thể xác định rõ:

- `clear` xóa toàn bộ phần tử; có làm giải phóng tài nguyên ngay không?
- `copy` là sao chép nông hay sâu? Trạng thái trừu tượng được sao chép bằng cách nào?
- `iterate` duyệt từ đỉnh tới đáy hay ngược lại? Có được sửa Stack trong lúc duyệt không?
- `push_all` nếu gặp lỗi ở giữa thì giữ các phần tử đã thêm hay hoàn tác toàn bộ?

Thêm phương thức **làm tăng bề mặt hợp đồng**. Mỗi cài đặt mới phải thực thi các phương thức được yêu cầu theo đúng nghĩa, đồng thời bộ kiểm thử và tài liệu phải bao phủ thêm các đường xử lý.

### Tính tương thích khi thay đổi API

Thay đổi từ `pop() -> T` sang `pop() -> Optional[T]` có thể phá cách dùng của người gọi, nhất là nếu `None` cũng có thể là phần tử hợp lệ. Tương tự, chuyển hành vi `pop` trên Stack rỗng từ ném lỗi sang trả `None` là **thay đổi ngữ nghĩa**, không chỉ là đổi kiểu trả về.

Một cách mở rộng có thể dùng **phương thức mới** với tên thể hiện sự khác biệt, chẳng hạn `try_pop()`, hoặc một kiểu kết quả phân biệt rõ “không có giá trị” và “giá trị hợp lệ bằng None”. Cần thiết kế theo ngôn ngữ và nhu cầu, thay vì dựa vào một giá trị sentinel có thể trùng dữ liệu thật.

### Interface Segregation: phụ thuộc ít hơn

Nếu một thuật toán chỉ cần `push` và `pop`, không nhất thiết buộc nó phụ thuộc vào một giao diện có thêm `sort`, `serialize`, `transaction` và những phương thức không liên quan. Những giao diện tập trung giúp dễ tạo bộ cài đặt thay thế và mô hình giả cho kiểm thử.

**Giữ giao diện nhỏ không có nghĩa bỏ bớt đặc tả**. Giao diện có hai phương thức vẫn cần quy định chính xác tác dụng của chúng.

## 15. Đồng thời, lỗi và môi trường phân tán: ranh giới của ADT

Một ADT đơn giản thường được mô tả theo chuỗi thao tác **thực hiện tuần tự**. Nhưng trong hệ thống thật, hai luồng có thể gọi thao tác cùng lúc, hoặc một lời gọi từ xa có thể hoàn tất ở máy chủ nhưng phản hồi bị mất.

### Stack trong môi trường nhiều luồng

Giả sử hai luồng đồng thời gọi `push(A)` và `push(B)` trên cùng một Stack. Hợp đồng LIFO tuần tự **không tự xác định** thứ tự giữa hai thao tác xảy ra chồng lấp.

Một giao diện Stack dành cho nhiều luồng có thể yêu cầu **linearizability (tuyến tính hóa)**: kết quả quan sát được phải tương đương với một thứ tự tuần tự hợp lệ, tôn trọng thứ tự thời gian thực của những thao tác không chồng lấp. Khi hai `push` chồng lấp, thứ tự tuyến tính hóa có thể là A rồi B hoặc B rồi A, miễn tương thích với các thao tác khác và hợp đồng.

Để đạt bảo đảm ấy, cài đặt có thể dùng:

- khóa bảo vệ thao tác;
- thao tác nguyên tử và thuật toán không khóa được chứng minh;
- hệ thống hàng đợi có giao thức đồng bộ.

**Không được suy ra** rằng `ArrayStack` hoặc `LinkedStack` ở trên là an toàn cho nhiều luồng chỉ vì mỗi thao tác nhìn có vẻ ngắn hoặc vì một trình thông dịch có cơ chế khóa nội bộ. Tính an toàn phụ thuộc các thao tác kết hợp, phiên bản runtime và hợp đồng đồng thời cụ thể.

### Queue trên mạng và sự khác biệt với Queue trong RAM

Queue trong RAM có thể cam kết:

> “Sau khi `enqueue(A)` hoàn tất thành công, `dequeue()` tiếp theo trên Queue đang có một phần tử sẽ trả A.”

Một dịch vụ hàng đợi qua mạng còn cần quyết định:

- Ghi dữ liệu tới mức nào được xem là thành công?
- Nếu mạng mất phản hồi, người gửi có được thử lại không?
- Thông điệp có thể giao **ít nhất một lần** và bị trùng không?
- Khi người nhận chết trước khi xác nhận, thông điệp có được giao lại không?
- FIFO áp dụng toàn cục, theo khóa, theo phân vùng hay chỉ trong một tiến trình tiêu thụ?
- Có giới hạn thời gian chờ, dung lượng và cơ chế backpressure không?

Đây là những **hợp đồng bổ sung của hệ thống phân tán**. Gọi cả hai là “Queue” không có nghĩa chúng có đầy đủ cùng các bảo đảm như nhau.

### Cấu trúc bất biến và giao dịch

Một ứng dụng nhiều luồng có thể chọn **cấu trúc dữ liệu bất biến (persistent/immutable data structure)**, trong đó thao tác cập nhật tạo phiên bản logic mới thay vì sửa trực tiếp phiên bản cũ. Cách này có thể làm chia sẻ dữ liệu dễ suy luận hơn nhưng có thể phải dùng kỹ thuật chia sẻ cấu trúc để tránh sao chép toàn bộ và vẫn cần cơ chế phối hợp cập nhật trạng thái chung.

Với cơ sở dữ liệu, một lệnh cập nhật Map dạng khóa–giá trị không tương đương một transaction đầy đủ. Khi một nghiệp vụ cần **nhiều khóa thay đổi đồng thời hoặc tất cả đều thất bại**, phải bổ sung giao diện và cơ chế giao dịch tương ứng.

## 16. Ứng dụng ADT trong hệ điều hành, mạng và cơ sở dữ liệu

Một số nhu cầu thực tế có thể được bắt đầu từ câu hỏi: **Tôi cần các thao tác và quy luật nào, trước khi chọn công nghệ lưu trữ?**

| Tình huống | ADT hoặc mô hình trừu tượng phù hợp | Lý do | Điều phải bổ sung ngoài ADT |
| --- | --- | --- | --- |
| Quay lại lịch sử thao tác trong trình soạn thảo | Stack | Undo thường lấy thao tác được lưu sau cùng | Kích thước lịch sử, nhóm thao tác, tác dụng phụ khi hoàn tác |
| Xử lý công việc theo thứ tự đến | Queue | FIFO thể hiện quy tắc vào trước ra trước | Đồng thời, retry, giới hạn tải, độ bền |
| Chọn công việc có hạn xử lý sớm nhất | Min-Priority Queue | Lấy mục có khóa ưu tiên nhỏ nhất | Khi bằng ưu tiên, deadline mới, starvation |
| Tra thông tin người dùng theo mã | Map | Một khóa tra giá trị tương ứng | Dữ liệu cũ, phân quyền, nhất quán, cách xử lý khóa thiếu |
| Lưu các quyền đã cấp không trùng lặp | Set | Mỗi quyền xuất hiện tối đa một lần | Quy tắc bằng nhau, thứ tự hiển thị nếu cần |
| Lưu các kết quả đã ghé trong thuật toán duyệt đồ thị | Set | Kiểm tra đỉnh đã thăm, không đếm trùng | Biểu diễn đỉnh, băm và bộ nhớ |
| Lập lịch theo độ ưu tiên trên hệ điều hành | Priority Queue | Lấy tác vụ có mức ưu tiên thích hợp | Tiền nhiệm, phân quyền, công bằng và cạnh tranh |
| Lưu kết quả truy vấn theo khóa | Map hoặc cache key–value | Tra cứu theo định danh | TTL, vô hiệu hóa cache, đồng bộ với nguồn |

### Ví dụ: lựa chọn sai ADT làm thuật toán sai

Trong **Breadth-First Search (BFS)** trên đồ thị không trọng số, cấu trúc Queue giúp lấy những đỉnh được phát hiện **theo thứ tự lớp khoảng cách**; đó là một lý do BFS tìm được đường ít cạnh nhất theo các giả định tiêu chuẩn.

Nếu thay Queue bằng Stack mà giữ nguyên các bước xử lý, thuật toán chuyển gần với **Depth-First Search (DFS)**. Cả hai vẫn có thể duyệt đồ thị, nhưng thứ tự thăm và bảo đảm về đường ít cạnh nhất **khác nhau**. Đây không phải thay đổi thuần túy về biểu diễn; đó là **thay đổi ADT và hành vi thuật toán**.

Ngược lại, thay cài đặt Queue dùng danh sách liên kết bằng bộ đệm vòng mà vẫn giữ FIFO và quy tắc lỗi tương thích có thể là **thay đổi cài đặt mà không đổi thuật toán BFS**. Sự khác biệt này là một trong những giá trị lớn nhất của tư duy ADT.

### Ví dụ: Map cục bộ và cơ sở dữ liệu khóa–giá trị

Một `dict` trong RAM và một dịch vụ key–value đều có thể cung cấp `get(k)` và `put(k,v)`. Nhưng dịch vụ từ xa có thể cần:

- xử lý timeout và lỗi kết nối;
- quy định consistency của đọc sau ghi;
- định dạng tuần tự hóa khóa–giá trị;
- quyền truy cập, phiên bản bản ghi hoặc transaction;
- giới hạn kích thước dữ liệu và băng thông.

Vì vậy, **cùng hình thức thao tác không có nghĩa cùng ngữ nghĩa đầu–cuối**. Khi thay Map trong RAM bằng cơ sở dữ liệu, phải đánh giá các hợp đồng lỗi, thời gian và tính nhất quán, không chỉ thay tên thư viện.

## 17. Quy trình thiết kế một ADT từ yêu cầu bài toán

Giả sử đang xây dựng phần mềm quản lý các công việc in tài liệu. Người dùng có thể thêm một công việc, xem công việc tiếp theo, lấy một công việc ra để in và kiểm tra xem còn công việc nào không.

Thay vì chọn ngay `list` hoặc bảng băm, hãy đi theo các bước:

### Bước 1 — Xác định quan hệ giữa các phần tử

Nếu yêu cầu là **in đúng theo thứ tự gửi đến**, quy tắc phù hợp là FIFO. Nếu công việc khẩn cấp được ưu tiên, mô hình có thể chuyển sang Priority Queue, với câu hỏi bổ sung về cách xử lý hai công việc cùng độ ưu tiên.

**Quyết định ở đây là về ý nghĩa dữ liệu, không phải về cấu trúc trong RAM.**

### Bước 2 — Liệt kê các thao tác thực sự cần

Ví dụ với Queue:

```text
enqueue(job) -> None
dequeue() -> Job
front() -> Job
is_empty() -> bool
size() -> int
```

Nếu hệ thống có thao tác **hủy công việc bất kỳ theo ID**, Queue FIFO cơ bản chưa chắc hỗ trợ hủy nhanh. Có thể cần bổ sung một thao tác và chọn cài đặt phù hợp, hoặc kết hợp Queue với Map định danh.

### Bước 3 — Viết tiền điều kiện và kết quả quan sát

Ví dụ:

- `enqueue(job)` chỉ chấp nhận đối tượng công việc có ID hợp lệ.
- `dequeue()` lấy công việc được thêm sớm nhất trong số những công việc chưa bị lấy/xóa, hoặc báo `EmptyQueueError` khi rỗng.
- `front()` không được xóa công việc.
- `size()` phải bằng số công việc đang chờ.

Nếu có giới hạn 1.000 công việc, phải nói rõ khi đầy thì chờ, báo lỗi hay loại công việc nào. Không nên để cài đặt tự phát minh ra chính sách.

### Bước 4 — Chọn các bất biến

Với Queue trừu tượng, ta có thể giữ:

\[
\operatorname{size}(Q)\ge0,
\]

và nếu `Q` không rỗng thì `front(Q)` là phần tử sẽ được trả bởi `dequeue(Q)`. Với bộ đệm vòng dung lượng `C`, bất biến biểu diễn còn có:

\[
C>0,\quad 0\le head<C,\quad0\le size\le C.
\]

### Bước 5 — Chọn cách cài đặt theo tải

Giả sử chương trình chỉ chạy một tiến trình và giữ hàng chờ tối đa vài nghìn công việc. Một `deque` có thể đủ đơn giản và hiệu quả.

Nếu hệ thống cần:

- lịch sử bền vững sau khi máy tắt;
- nhiều máy chủ cùng tiêu thụ;
- xác nhận, giao lại, tránh xử lý trùng;
- giới hạn backlog và backpressure;

thì một Queue trong RAM không giải quyết hết yêu cầu. Có thể cần kho lưu trữ bền vững hoặc dịch vụ message queue với hợp đồng phân tán cụ thể.

### Bước 6 — Viết test dựa trên giao diện

Kiểm thử:

1. Queue mới là rỗng.
2. Thêm A rồi B thì `front` là A.
3. `front` không làm giảm số phần tử.
4. `dequeue` trả A rồi B.
5. Sau khi lấy hết thì Queue rỗng.
6. Lấy thêm khi rỗng thực hiện đúng chính sách lỗi.
7. Nếu có giới hạn dung lượng, kiểm thử đúng ở mức `C-1`, `C` và `C+1`.

Sau đó mới đo hiệu năng với kích thước và tần suất truy cập đại diện. **Bộ test hợp đồng có thể tái sử dụng** khi chuyển từ `deque` sang bộ đệm vòng hoặc một cách cài đặt khác.

### Bước 7 — Ghi rõ điều chưa được bảo đảm

Ví dụ: “Cấu trúc Queue hiện tại không an toàn cho nhiều luồng và không lưu lại công việc sau khi tiến trình dừng”. Những câu như vậy giúp người dùng không suy rộng từ một giao diện đơn giản sang những bảo đảm hệ thống chưa được thiết kế.

## 18. Các nhầm lẫn thường gặp

### 18.1. “ADT chính là cấu trúc dữ liệu”

Không. Stack là **kiểu trừu tượng**; mảng động và danh sách liên kết là **hai cách biểu diễn** có thể dùng để cài đặt Stack. Một cấu trúc cụ thể như mảng còn có thể phục vụ nhiều ADT khác nhau.

### 18.2. “Hai lớp có cùng tên phương thức tức là thay thế được cho nhau”

Không. Một lớp có `push` và `pop` nhưng trả phần tử cũ nhất không có ngữ nghĩa Stack LIFO. Phải kiểm tra **hợp đồng hành vi** ngoài chữ ký hàm.

### 18.3. “Dấu gạch dưới trong Python bảo vệ dữ liệu tuyệt đối”

Không. `_head` và `_data` biểu thị quy ước nội bộ; Python vẫn cho phép truy cập. Đóng gói cần cả **thiết kế API, kỷ luật sử dụng và kiểm thử bất biến**.

### 18.4. “ADT trừu tượng nên không cần quy định lỗi”

Không. `pop` khi rỗng, `get` với khóa không tồn tại, `dequeue` khi hết dữ liệu hoặc thêm khi đầy đều là **tình huống người dùng có thể quan sát**. Chúng cần hợp đồng rõ.

### 18.5. “Bảng băm và Map là một”

Không. Map là ADT ánh xạ khóa–giá trị; bảng băm là một cách cài đặt. Map còn có thể dùng cây cân bằng hoặc cấu trúc khác, với các đặc tính duyệt và truy vấn khác nhau.

### 18.6. “Có cùng Big O thì hiệu năng như nhau”

Không. Mảng động và danh sách liên kết có thể cùng `O(1)` cho `pop` ở đỉnh, nhưng khác chi phí cấp phát, locality, cache và bộ nhớ. Big O không nói hết hằng số và thời gian I/O.

### 18.7. “Set luôn trả phần tử theo thứ tự thêm”

Không thể suy ra điều đó từ định nghĩa Set. Thứ tự duyệt phải được nêu riêng hoặc chọn một cấu trúc có bảo đảm phù hợp.

### 18.8. “Priority Queue lấy phần tử đến sớm nhất”

Không. Nó ưu tiên giá trị khóa; FIFO chỉ xuất hiện nếu cài đặt có quy tắc phụ cho **mức ưu tiên bằng nhau** hoặc hợp đồng cụ thể yêu cầu.

### 18.9. “Giao diện đủ để bảo đảm an toàn đồng thời”

Không. Chữ ký `push(x)` và `pop()` không chứng minh thao tác được tuyến tính hóa, không mất cập nhật hoặc không xảy ra race condition. Cần đặc tả và cài đặt đồng thời.

### 18.10. “Một Queue trong RAM tương đương dịch vụ hàng đợi thông điệp”

Không. Dịch vụ có thể phải xử lý lưu bền, giao lại, xác nhận, mất kết nối, retry và đồng bộ nhiều tiến trình. Đây là các bảo đảm vượt quá Queue FIFO cơ bản.

### 18.11. “Nếu đổi biểu diễn mà test đơn giản qua thì chắc chắn đúng”

Không. Một test có thể thiếu ca rỗng, trùng khóa, lỗi thiếu dữ liệu hoặc chuỗi thao tác dài. Cần **test dựa trên quy luật và trường hợp biên**, kết hợp lập luận bất biến khi phù hợp.

### 18.12. “Sao chép dữ liệu khi đưa vào ADT luôn là điều tốt nhất”

Không. Sao chép tăng chi phí và có thể thay đổi ý nghĩa danh tính đối tượng. Có trường hợp cần giữ tham chiếu hoặc chuyển quyền sở hữu. Quan trọng là **quy định cách các đối tượng có thể thay đổi được xử lý**.

## 19. Bài tập thực hành

Hãy trả lời mỗi bài theo ba câu hỏi: **ADT cam kết điều gì? Có những cài đặt nào? Kết quả hoặc lỗi quan sát được là gì?**

**Bài 1 — Stack cơ bản.** Một Stack ban đầu rỗng, thực hiện `push(A), push(B), push(C), pop(), push(D), peek(), pop()`. Hãy cho biết giá trị trả về của ba thao tác đọc/lấy và trạng thái Stack cuối cùng theo thứ tự đáy–đỉnh.

**Bài 2 — Queue cơ bản.** Một Queue rỗng, thực hiện `enqueue(A), enqueue(B), dequeue(), enqueue(C), front(), dequeue()`. Tính các giá trị trả về và hàng đợi cuối.

**Bài 3 — Chọn ADT.** Cần: (a) quay lại thao tác chỉnh sửa mới nhất, (b) xử lý yêu cầu theo thứ tự đến, (c) kiểm tra một mã đã từng xuất hiện chưa, (d) tra tên theo `user_id`, (e) lấy tác vụ có deadline sớm nhất. Hãy chọn Stack, Queue, Set, Map hoặc Priority Queue cho từng nhu cầu.

**Bài 4 — Thay cài đặt.** Một hàm gọi `s._data[-1]` để xem đỉnh Stack. Vì sao hàm đó không dùng được nguyên vẹn với `LinkedStack`? Cần thay bằng thao tác nào?

**Bài 5 — Chi phí.** Một Queue được cài bằng `list.append(x)` để thêm cuối và `list.pop(0)` để lấy đầu. Với `n` phần tử, thao tác nào có thể tốn `O(n)` và vì sao? Đề xuất một cài đặt có `O(1)` cho hai thao tác trong mô hình thông thường.

**Bài 6 — Định luật Stack.** Một cài đặt có `push(x)` thêm cuối mảng nhưng `pop()` lấy phần tử đầu tiên. Hãy đưa ra chuỗi thao tác ngắn nhất cho thấy nó vi phạm LIFO, trong đó có ít nhất hai giá trị phân biệt.

**Bài 7 — Set.** Tập rỗng nhận `add(4), add(4), add(9), add(4)`. Số phần tử cuối cùng là bao nhiêu? Có thể kết luận thứ tự duyệt là `[4,9]` không?

**Bài 8 — Map.** Một Map rỗng nhận `put("A",10)`, `put("B",20)`, `put("A",30)`. Hỏi `size()` và `get("A")`. Nếu `get("C")` được gọi, cần quy định điều gì?

**Bài 9 — Priority Queue.** Min-priority queue nhận `(2,A)`, `(1,B)`, `(2,C)`. Thao tác `extract_min` đầu tiên trả gì? Nếu hợp đồng **không** quy định thứ tự khi bằng ưu tiên, có thể khẳng định lượt tiếp theo luôn trả A trước C không?

**Bài 10 — Bất biến biểu diễn.** Một `LinkedStack` có chuỗi nút `C→B→A→None` nhưng `_size=4`. Điều gì sai? Khi gọi `pop()`, cần cập nhật những trường nào?

**Bài 11 — Aliasing.** Thêm một từ điển `{"count": 1}` vào Stack, sau đó sửa biến gốc thành `{"count": 2}` bằng cách gán lại `record["count"] = 2`. Nếu Stack giữ tham chiếu, `peek()` quan sát gì? Nếu yêu cầu giữ trạng thái ban đầu, cần công bố chính sách nào?

**Bài 12 — BFS và DFS.** Trong đồ thị không trọng số, tại sao đổi cấu trúc chờ xử lý từ Queue sang Stack không phải chỉ là đổi cài đặt của cùng một ADT?

**Bài 13 — Thiết kế hợp đồng.** Với Stack có dung lượng tối đa 3 phần tử, hãy đề xuất tiền điều kiện/hành vi của `push` khi đầy. Có thể dùng nguyên cài đặt không giới hạn mà vẫn tuyên bố mọi thứ không đổi không?

**Bài 14 — Kiểm thử khả năng thay thế.** Hãy đề xuất tối thiểu năm loại ca kiểm thử chung áp dụng được cho cả `ArrayStack` và `LinkedStack` mà không xem cấu trúc nội bộ.

**Bài 15 — Giao diện từ xa.** Một dịch vụ Map có `put(k,v)` và `get(k)` nhưng chạy qua mạng. Hãy nêu ba vấn đề ngoài phép tra cứu theo khóa mà người thiết kế phải quy định.

### Đáp án và giải thích

**Bài 1.** `pop()` đầu trả C; `peek()` trả D và không xóa; `pop()` tiếp theo trả D. Stack cuối còn `\langle A,B\rangle` theo thứ tự đáy–đỉnh.

**Bài 2.** `dequeue()` đầu trả A; `front()` trả B; `dequeue()` tiếp theo trả B. Queue cuối còn `\langle C\rangle`.

**Bài 3.** (a) Stack, (b) Queue, (c) Set, (d) Map, (e) Min-Priority Queue. Nếu có các điều kiện bổ sung như thứ tự, độ bền hoặc đồng thời thì cần thiết kế thêm hợp đồng.

**Bài 4.** `_data` là chi tiết riêng của `ArrayStack`, còn `LinkedStack` giữ `_head`. Dùng `s.peek()` để đọc đỉnh theo giao diện Stack.

**Bài 5.** `list.pop(0)` thường tốn `O(n)` vì phải dịch các phần tử sau vị trí 0. Có thể dùng bộ đệm vòng trên mảng, danh sách liên kết giữ đầu/cuối hoặc `collections.deque` để thêm/lấy ở hai đầu với `O(1)` theo mô hình phù hợp.

**Bài 6.** `push(A), push(B), pop()` phải trả **B** theo LIFO, nhưng cài đặt sai sẽ trả **A**. Hai phần tử là đủ tạo phản ví dụ.

**Bài 7.** Set cuối có hai phần tử phân biệt, 4 và 9; `size=2`. Định nghĩa Set không cam kết thứ tự duyệt là `[4,9]`.

**Bài 8.** `size=2` vì khóa A được cập nhật chứ không nhân đôi. `get("A")=30`. Với khóa C thiếu, hợp đồng cần nói rõ trả lỗi, giá trị tùy chọn, sentinel hay một kết quả phân biệt thiếu khóa.

**Bài 9.** `extract_min` đầu tiên trả `(1,B)`. Sau đó A và C có cùng độ ưu tiên 2; nếu không có cam kết ổn định, không được kết luận A luôn ra trước C.

**Bài 10.** Bất biến `_size == số nút` bị vi phạm: thực tế có 3 nút. Với `pop` đúng, phải lấy giá trị ở `_head`, chuyển `_head` sang `node.next` và giảm `_size`, đồng thời giữ chuỗi không có chu trình.

**Bài 11.** Nếu Stack giữ tham chiếu tới đối tượng gốc, `peek()["count"]` là **2**. Nếu muốn bảo toàn dữ liệu tại lúc thêm, hợp đồng có thể yêu cầu sao chép phù hợp hoặc chỉ nhận dữ liệu bất biến.

**Bài 12.** Queue có FIFO, Stack có LIFO; đây là **hai quy tắc lấy phần tử khác nhau**. Đổi từ BFS sang cách duyệt kiểu DFS thay đổi thứ tự thăm và có thể thay đổi bảo đảm đường đi ít cạnh nhất.

**Bài 13.** Có thể quy định `push` khi `len==3` phải ném lỗi mà không thay trạng thái, hoặc một chính sách khác nêu rõ. Nếu cài đặt không giới hạn vẫn nhận phần tử thứ tư thì nó **không thỏa hợp đồng giới hạn 3**, dù LIFO vẫn đúng.

**Bài 14.** Kiểm tra Stack mới rỗng; `push` tăng số phần tử; `peek` không xóa; hai lần `push` rồi `pop` trả LIFO; `pop` làm giảm số phần tử; `pop`/`peek` khi rỗng báo đúng lỗi; chuỗi dài nhiều giá trị trùng vẫn duy trì LIFO.

**Bài 15.** Cần nêu rõ ít nhất: timeout và lỗi mạng; đọc sau ghi và mức nhất quán; retry/idempotency; quyền truy cập; tính bền vững; cách tuần tự hóa khóa/giá trị; giới hạn kích thước. Ba yếu tố bất kỳ có căn cứ trong số này là một phần của hợp đồng hệ thống, không tự suy ra từ Map trong bộ nhớ.

## 20. Checklist: chọn đúng ADT và giữ ranh giới trừu tượng

Khi thiết kế hoặc sử dụng một cấu trúc dữ liệu, hãy tự kiểm:

1. **Dữ liệu có ý nghĩa gì?** Là dãy có thứ tự, tập không trùng, ánh xạ khóa–giá trị hay hàng đợi theo độ ưu tiên?
2. **Quy tắc truy cập nào phải đúng?** LIFO, FIFO, cực tiểu theo ưu tiên hay tra cứu theo khóa?
3. **Giao diện cần những thao tác gì?** Người dùng có thật sự cần biết `head`, `tail`, con trỏ hay mảng bên trong không?
4. **Mỗi thao tác có tiền/hậu điều kiện nào?** Giá trị trả về, trạng thái sau thao tác và hành vi khi lỗi đã rõ chưa?
5. **Các trường hợp rỗng, đầy, thiếu khóa và trùng khóa xử lý thế nào?** Có nhầm giá trị sentinel với dữ liệu hợp lệ không?
6. **Có định luật hành vi nào để kiểm thử không?** Ví dụ `peek(push(s,x))=x` hoặc `get(put(M,k,v),k)=v`.
7. **Trạng thái trừu tượng được ánh xạ từ biểu diễn cụ thể ra sao?** Bất biến nội bộ nào phải được giữ?
8. **Cài đặt nào phù hợp yêu cầu chi phí?** Đã phân biệt trường hợp xấu, trung bình/kỳ vọng và phân bổ chưa?
9. **Dữ liệu có thể thay đổi từ bên ngoài không?** Chính sách giữ tham chiếu, sao chép hoặc quyền sở hữu đã rõ chưa?
10. **Thứ tự duyệt và phép so sánh đã được quy định chưa?** Đặc biệt với Set, Map và các mức ưu tiên bằng nhau.
11. **Ứng dụng có đang phụ thuộc vào trường nội bộ không?** Nếu đổi mảng sang danh sách liên kết, phần sử dụng có bị hỏng không?
12. **Cần đồng thời hoặc lưu bền không?** ADT cơ bản không tự cung cấp những bảo đảm ấy.
13. **Có thể kiểm thử cùng một bộ hợp đồng trên nhiều cài đặt không?** Test có kiểm tra đúng hành vi, không gắn với cấu trúc bên trong?
14. **Có yêu cầu mới làm thay đổi ngữ nghĩa không?** Thay Stack bằng Queue hay thay lỗi thành giá trị `None` không phải luôn là một thay thế tương thích.
15. **Giải pháp được đánh giá trên dữ liệu thực tế chưa?** Bộ nhớ, locality, I/O, lỗi mạng và độ trễ có thể quan trọng hơn số phép toán CPU đơn thuần.

### Bảng ghi nhớ cuối bài

| Điều muốn giữ ổn định | Điều có thể thay đổi sau ranh giới giao diện |
| --- | --- |
| Thứ tự LIFO của Stack | Mảng động, danh sách liên kết hoặc cách lưu khác |
| Thứ tự FIFO của Queue | Bộ đệm vòng, danh sách liên kết, `deque` |
| Tập phần tử phân biệt của Set | Bảng băm, cây cân bằng |
| Ánh xạ khóa–giá trị của Map | Hash table, cây tìm kiếm, cấu trúc chuyên dụng |
| Quy tắc chọn độ ưu tiên của Priority Queue | Binary heap, mảng, cây hoặc cấu trúc khác |
| Tiền/hậu điều kiện và hành vi lỗi đã công bố | Thuật toán nội bộ, bố trí bộ nhớ, tối ưu hóa |

**Kiểu dữ liệu trừu tượng** trả lời *dữ liệu có ý nghĩa gì và thao tác phải làm gì*. **Giao diện** giúp những phần khác của chương trình sử dụng hợp đồng ấy. **Cấu trúc dữ liệu và cài đặt** quyết định *cách thực hiện* trên bộ nhớ, thiết bị hoặc hệ thống cụ thể. Tách ba tầng này giúp thuật toán dễ kiểm chứng, cho phép thay cài đặt theo nhu cầu hiệu năng và ngăn các phần mềm phụ thuộc vào chi tiết không thuộc trách nhiệm của chúng. Khi một cài đặt mới giữ nguyên **hành vi quan sát được cùng những bảo đảm đã cam kết**, người dùng ADT có thể tiếp tục giải bài toán của mình mà không phải hiểu hoặc viết lại cấu trúc bên trong.
