# Ngăn xếp và xử lý theo thứ tự vào sau ra trước

Khi người học bấm **Hoàn tác (Undo)** sau vài lần chỉnh sửa một ghi chú, thao tác cần khôi phục thường là **thay đổi gần nhất**, không phải thay đổi đầu tiên. Khi chương trình phân tích một biểu thức có dấu ngoặc lồng nhau, dấu đóng tiếp theo phải khớp với **dấu mở gần nhất chưa được đóng**. Khi một hàm gọi hàm khác, chương trình cần quay lại **lời gọi đang chờ gần nhất**.

Các tình huống này có cùng một nguyên tắc: **vào sau, ra trước** (*Last In, First Out*, LIFO). Cấu trúc dữ liệu thể hiện nguyên tắc đó là **ngăn xếp (stack)**.

Bài học thuộc chương *Cấu trúc dữ liệu* của nền tảng khoa học máy tính, sẽ đi từ mô hình trừu tượng, triển khai trong bộ nhớ và phân tích độ phức tạp đến những bài toán thực tế: kiểm tra ngoặc, tính biểu thức, duyệt đồ thị, ngăn xếp lời gọi, lịch sử thao tác và xử lý dữ liệu theo luồng. Mục tiêu không chỉ là biết gọi `append()` và `pop()`, mà còn hiểu **vì sao LIFO đúng với một bài toán, khi nào nó sai, và những bất biến nào bảo đảm kết quả**.

## 1. Trực giác LIFO: phần tử đến cuối được xử lý trước

Hãy tưởng tượng một chồng khay trong căng-tin. Bạn đặt khay mới **lên trên đỉnh**, và người tiếp theo thường lấy **khay trên cùng**. Nếu không nhấc các khay phía trên, bạn không thể lấy trực tiếp khay nằm ở giữa.

~~~text
Ban đầu:           Push A:             Push B:             Pop:

  (rỗng)             +-----+             +-----+          lấy B ra
                     |  A  |             |  B  |            +-----+
                     +-----+             +-----+            |  A  |
                                         |  A  |            +-----+
                                         +-----+

Thứ tự đưa vào: A, rồi B.
Thứ tự lấy ra:  B, rồi A.
~~~

**LIFO** mô tả quy tắc lựa chọn phần tử tiếp theo khi thao tác trên ngăn xếp. Nó không có nghĩa phần tử đưa vào trước **sẽ không bao giờ** được xử lý: phần tử cũ vẫn được lấy ra sau khi những phần tử ở trên đã được lấy hết.

### 1.1. Đỉnh ngăn xếp là điểm truy cập chính

Với một stack chuẩn, người dùng cấu trúc dữ liệu có thể:

- Đặt một phần tử lên **đỉnh**.
- Lấy và xóa phần tử ở **đỉnh**.
- Xem phần tử ở **đỉnh** mà không xóa.
- Kiểm tra stack rỗng hay không.

Stack **không hứa hỗ trợ truy cập tùy ý phần tử thứ \(i\)**. Một triển khai có thể dùng mảng, vốn có khả năng truy cập theo chỉ số, nhưng **giao diện trừu tượng của stack** vẫn có chủ đích giới hạn các thao tác để bảo toàn quy tắc LIFO.

### 1.2. Khi nào LIFO là lựa chọn tự nhiên?

LIFO phù hợp khi:

1. Thông tin mới nhất cần được giải quyết **trước** thông tin cũ.
2. Một công việc phát sinh **bên trong** công việc khác và phải kết thúc trước khi quay lại công việc ngoài.
3. Cần **quay lui** về trạng thái gần nhất.
4. Cần nhớ các dấu mốc **chưa được ghép cặp** theo thứ tự lồng nhau.

Đây là các đặc tính về **thứ tự xử lý**, không phải yêu cầu rằng toàn bộ dữ liệu phải nằm liên tiếp trong RAM.

## 2. Đặc tả ngăn xếp như một kiểu dữ liệu trừu tượng

**Kiểu dữ liệu trừu tượng (Abstract Data Type, ADT)** định nghĩa **các thao tác và hành vi quan sát được**, không buộc phải sử dụng một cấu trúc bộ nhớ cụ thể.

Ta biểu diễn một ngăn xếp bằng dãy:

\[
S=[x_0,x_1,\ldots,x_{k-1}],
\]

trong đó \(x_0\) là phần tử **đáy**, \(x_{k-1}\) là phần tử **đỉnh**.

| Thao tác | Tiền điều kiện | Hậu điều kiện / kết quả |
| --- | --- | --- |
| `push(x)` | Có chỗ chứa nếu stack có sức chứa cố định | Stack mới là \([x_0,\ldots,x_{k-1},x]\). |
| `pop()` | Stack không rỗng | Trả \(x_{k-1}\), stack còn \([x_0,\ldots,x_{k-2}]\). |
| `peek()` hoặc `top()` | Stack không rỗng | Trả \(x_{k-1}\), **không xóa** phần tử. |
| `is_empty()` | Không có | Đúng khi \(k=0\). |
| `size()` | Không có | Trả số phần tử \(k\). |

Một giao diện tối thiểu không cần đủ tất cả phương thức trên; ví dụ, có thư viện chỉ cung cấp `push`, `pop` và kiểm tra rỗng.

### 2.1. Quy tắc xử lý stack rỗng

Nếu gọi `pop()` hoặc `peek()` trên stack rỗng, **không có phần tử đỉnh hợp lệ**. Một API cần quy định một trong các hành vi:

- Ném ngoại lệ hoặc trả lỗi tường minh.
- Trả một kiểu kết quả như `Option`/`Result` biểu diễn “không có giá trị”.
- Dùng một quy ước sentinel, nhưng chỉ khi sentinel **không thể bị nhầm** với dữ liệu hợp lệ.

Không nên tự động trả `0` hoặc `None` nếu chính `0` hoặc `None` là một phần tử được phép lưu, vì khi ấy bên gọi không phân biệt được “rỗng” với “giá trị hợp lệ”.

### 2.2. Sức chứa cố định và sức chứa động

Một stack dựa trên mảng kích thước cố định \(C\) có thể chứa tối đa \(C\) phần tử. Nếu đã có \(C\) phần tử mà lại gọi `push`, xảy ra **overflow theo hợp đồng sức chứa của stack**.

Stack dùng mảng động hoặc danh sách liên kết thường có thể mở rộng đến khi cạn tài nguyên. “Có thể mở rộng” **không có nghĩa vô hạn**: ứng dụng vẫn có giới hạn bộ nhớ, số đối tượng và chính sách cấp phát.

**Underflow** là cố lấy phần tử khi stack rỗng; **overflow** trong ngữ cảnh này là vượt sức chứa được phép. Hai tình huống phải được xử lý bằng hợp đồng API rõ ràng.

## 3. Mô phỏng các thao tác để hiểu trạng thái

Giả sử ban đầu \(S=[]\). Thực hiện lần lượt:

~~~text
push("A")
push("B")
push("C")
pop()
push("D")
peek()
pop()
pop()
~~~

| Bước | Thao tác | Stack sau thao tác (đáy → đỉnh) | Giá trị trả ra |
| ---: | --- | --- | --- |
| 0 | Bắt đầu | `[]` | — |
| 1 | `push("A")` | `["A"]` | — |
| 2 | `push("B")` | `["A","B"]` | — |
| 3 | `push("C")` | `["A","B","C"]` | — |
| 4 | `pop()` | `["A","B"]` | `"C"` |
| 5 | `push("D")` | `["A","B","D"]` | — |
| 6 | `peek()` | `["A","B","D"]` | `"D"` |
| 7 | `pop()` | `["A","B"]` | `"D"` |
| 8 | `pop()` | `["A"]` | `"B"` |

Sau cùng stack vẫn còn `"A"`. Thao tác `peek()` không làm thay đổi stack nên `"D"` vẫn ở đỉnh để lần `pop()` sau lấy ra.

### 3.1. Một phép kiểm tra suy luận nhanh

Nếu lần lượt `push(1)`, `push(2)`, `push(3)` mà không `pop` xen giữa, các lần `pop` tiếp theo phải trả `3, 2, 1`.

Nhưng nếu chèn thêm `pop` và `push` giữa chừng, phải **mô phỏng trạng thái hiện tại**, không chỉ đảo ngược toàn bộ lịch sử. Ví dụ:

~~~text
push(1), push(2), pop(), push(3), pop()
~~~

cho kết quả lấy ra `2, 3`; không phải `3, 2`. LIFO áp dụng cho **đỉnh ở từng thời điểm**.

## 4. Triển khai stack bằng mảng động: Python `list`

Trong Python, `list` là một cấu trúc dựa trên mảng động, thuận tiện để cài stack:

- `append(x)` thêm vào **cuối danh sách**, chọn đó làm đỉnh.
- `pop()` không truyền chỉ số sẽ lấy phần tử **cuối danh sách**.
- `items[-1]` đọc phần tử cuối mà không xóa.

~~~python
items = []

items.append("A")
items.append("B")

assert items[-1] == "B"
assert items.pop() == "B"
assert items.pop() == "A"
assert items == []
~~~

Chỉ cần thống nhất **cuối `list` là đỉnh**. Nếu lại dùng `insert(0,x)` hoặc `pop(0)`, chương trình có thể vẫn giữ một quy tắc LIFO theo cách riêng, nhưng các thao tác dịch chuyển phần tử ở đầu thường tốn \(O(n)\) trên danh sách Python. `append` và `pop()` ở cuối phù hợp hơn.

### 4.1. Đóng gói để tránh người dùng sửa tùy tiện

~~~python
from typing import Generic, TypeVar

T = TypeVar("T")


class Stack(Generic[T]):
    def __init__(self) -> None:
        self._items: list[T] = []

    def push(self, value: T) -> None:
        self._items.append(value)

    def pop(self) -> T:
        if not self._items:
            raise IndexError("pop from empty stack")
        return self._items.pop()

    def peek(self) -> T:
        if not self._items:
            raise IndexError("peek from empty stack")
        return self._items[-1]

    def is_empty(self) -> bool:
        return not self._items

    def __len__(self) -> int:
        return len(self._items)


s = Stack[int]()
s.push(7)
s.push(11)
assert len(s) == 2
assert s.peek() == 11
assert len(s) == 2
assert s.pop() == 11
assert s.pop() == 7
assert s.is_empty()
~~~

Lớp `Stack` giúp người gọi chỉ thấy những thao tác nằm trong **hợp đồng LIFO**. Tiền tố gạch dưới trong `_items` là quy ước rằng đây là chi tiết triển khai; nó **không phải cơ chế bảo mật** ngăn mọi mã bên ngoài can thiệp.

### 4.2. Bất biến biểu diễn

Ở mọi thời điểm sau khi một phương thức hoàn tất:

\[
\text{phần tử đỉnh của ADT}
=\text{phần tử cuối của }\_items.
\]

Đồng thời, số phần tử logic bằng `len(_items)`. Mỗi `push` nối đúng một phần tử vào cuối; mỗi `pop` loại đúng phần tử cuối; `peek` không thay đổi danh sách.

Đó là **bất biến biểu diễn** (*representation invariant*) kết nối ý nghĩa trừu tượng của stack với cách lưu trữ trong bộ nhớ.

## 5. Triển khai stack bằng danh sách liên kết

Stack cũng có thể dùng **danh sách liên kết đơn** (*singly linked list*). Đỉnh stack là **nút đầu (head)**. Mỗi nút chứa một giá trị và tham chiếu đến nút ngay dưới nó.

~~~text
top/head
   |
   v
+-----+------+    +-----+------+    +-----+------+
|  C  | next | -> |  B  | next | -> |  A  | None |
+-----+------+    +-----+------+    +-----+------+

pop(): bỏ nút C; head trở thành nút B.
push(D): tạo nút D trỏ đến head cũ rồi đặt head=D.
~~~

### 5.1. Mã Python tham chiếu

~~~python
class _Node:
    __slots__ = ("value", "next")

    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class LinkedStack:
    def __init__(self):
        self._head = None
        self._size = 0

    def push(self, value):
        self._head = _Node(value, self._head)
        self._size += 1

    def pop(self):
        if self._head is None:
            raise IndexError("pop from empty stack")

        node = self._head
        self._head = node.next
        self._size -= 1
        return node.value

    def peek(self):
        if self._head is None:
            raise IndexError("peek from empty stack")
        return self._head.value

    def is_empty(self):
        return self._head is None

    def __len__(self):
        return self._size


s = LinkedStack()
s.push("A")
s.push("B")
assert s.peek() == "B"
assert s.pop() == "B"
assert s.pop() == "A"
assert len(s) == 0
~~~

Mỗi `push` tạo một nút mới và nối nó vào đầu; mỗi `pop` chuyển con trỏ `_head` sang nút kế tiếp. Không cần duyệt toàn bộ danh sách.

### 5.2. Mảng động hay danh sách liên kết?

| Tiêu chí | Mảng động (`list`) | Danh sách liên kết đơn |
| --- | --- | --- |
| `push` ở đỉnh | Thường \(O(1)\) **khấu hao** | \(O(1)\) cho việc liên kết, giả định cấp phát nút hoàn tất với chi phí hằng số |
| `pop` ở đỉnh | Thường \(O(1)\) **khấu hao** | \(O(1)\) |
| `peek` | \(O(1)\) | \(O(1)\) |
| Bộ nhớ bổ sung mỗi phần tử | Dãy tham chiếu liên tiếp, có thể dư dung lượng | Mỗi nút có tham chiếu liên kết và overhead đối tượng |
| Tính cục bộ bộ nhớ | Thường tốt hơn vì các ô tham chiếu liên tiếp | Thường kém hơn vì nút phân tán trong RAM |
| Cấp phát | Mở rộng theo đợt | Thường tạo nút mỗi lần `push` |
| Độ đơn giản trong Python | Rất cao | Cao hơn về chi phí mã, quản lý nút |

Trong Python thông dụng, `list` là lựa chọn hợp lý cho stack phổ biến. Danh sách liên kết giúp hiểu cơ chế cấu trúc dữ liệu, nhưng không mặc nhiên nhanh hơn vì các đối tượng nút tạo thêm overhead và truy cập kém liên tục.

### 5.3. Stack không đồng nghĩa với một cách lưu trữ

**ADT stack** chỉ quy định phép toán và thứ tự LIFO. **Mảng động** và **danh sách liên kết** là các lựa chọn **biểu diễn**. Một triển khai khác có thể dùng bộ nhớ cố định, buffer tùy biến hoặc cấu trúc bất biến.

Phân biệt **hợp đồng trừu tượng** với **cấu trúc vật lý** giúp ta đổi cách triển khai mà không đổi chương trình bên ngoài đang gọi `push`, `pop`, `peek`.

## 6. Phân tích độ phức tạp và chi phí bộ nhớ

Giả sử stack hiện có \(n\) phần tử, dữ liệu được lưu như các **tham chiếu có kích thước cố định**, không tính công việc sâu bên trong các phần tử.

| Thao tác | Mảng động | Danh sách liên kết |
| --- | --- | --- |
| Kiểm tra rỗng | \(\Theta(1)\) | \(\Theta(1)\) |
| Xem đỉnh | \(\Theta(1)\) | \(\Theta(1)\) |
| `push` | Thường \(O(1)\) khấu hao, có lần \(O(n)\) khi mở rộng | \(O(1)\) với giả thiết cấp phát nút \(O(1)\) |
| `pop` | Thường \(O(1)\) khấu hao, một số lần có thể liên quan thay đổi dung lượng | \(O(1)\) |
| Sao chép toàn stack | \(O(n)\) | \(O(n)\) nếu sao chép từng nút |
| Duyệt toàn bộ phần tử | \(O(n)\) | \(O(n)\) |

Các cận trên nói về **mô hình thao tác trên cấu trúc**, không phải cam kết độ trễ mili-giây của bộ cấp phát hoặc runtime trong mọi hoàn cảnh.

### 6.1. Vì sao mảng động có `push` \(O(1)\) khấu hao?

Giả sử dung lượng một mảng động tăng theo hệ số gần 2 khi đầy. Phần lớn lần `push` chỉ ghi vào một ô trống. Một số lần phải:

1. Cấp phát mảng lớn hơn.
2. Sao chép các tham chiếu cũ.
3. Thêm phần tử mới.

Một lần mở rộng từ \(n\) phần tử có thể tốn \(O(n)\), nhưng nếu các mức dung lượng gần \(1,2,4,8,\ldots\), tổng số tham chiếu sao chép trong \(N\) lần thêm bị chặn bởi tổng hình học:

\[
1+2+4+\cdots < 2N.
\]

Vì vậy tổng công việc của \(N\) lần thêm là \(O(N)\), suy ra **chi phí khấu hao \(O(1)\) mỗi lần thêm**. Đây là lập luận cho **chiến lược mở rộng hình học lý tưởng hóa**; thư viện cụ thể có thể dùng hệ số và chính sách cấp phát khác.

### 6.2. Thời gian và bộ nhớ là hai hàm khác nhau

Stack chứa \(n\) phần tử cần **\(O(n)\)** vùng lưu trữ tham chiếu hoặc nút, dù mỗi `push`/`pop` có chi phí hằng số theo thao tác. Nếu `push` giữ các đối tượng lớn còn được tham chiếu từ nơi khác, bộ nhớ toàn ứng dụng còn phụ thuộc kích thước đối tượng và vòng đời của chúng.

Với stack được tạo để phục vụ một thuật toán đọc \(n\) ký tự, cần nêu rõ **bộ nhớ phụ của thuật toán**: có thể \(O(n)\) trong trường hợp xấu nhất, hoặc \(O(d)\) theo độ sâu lồng nhau \(d\) tùy bài toán.

### 6.3. Đừng nhầm khấu hao và trường hợp xấu nhất

Chi phí khấu hao \(O(1)\) không có nghĩa **mọi lần `push` đều có cận thời gian hằng số** nếu mảng động đôi khi cần cấp phát lại và sao chép.

Trong hệ thống thời gian thực có deadline nghiêm ngặt cho từng thao tác, phải xem **trường hợp xấu nhất**, chính sách cấp phát và khả năng chặn thời gian. Một stack sức chứa cố định có thể phù hợp hơn nếu đầu vào được giới hạn trước và xử lý overflow rõ ràng.

## 7. Ví dụ 1 — Kiểm tra dấu ngoặc cân bằng

Xét một chuỗi chỉ chứa các loại ngoặc `()`, `[]` và `{}`. Mục tiêu: xác định các dấu ngoặc có **đúng loại, đúng thứ tự lồng nhau và đóng đủ** hay không.

~~~text
()         hợp lệ
([])       hợp lệ
{[()]}     hợp lệ
([)]       không hợp lệ
(()        không hợp lệ
())(       không hợp lệ
~~~

**Vì sao dùng stack?** Khi gặp dấu đóng, ta cần kiểm tra dấu mở **gần nhất chưa được đóng**. Đó chính là phần tử ở đỉnh stack.

### 7.1. Thuật toán

1. Khởi tạo stack rỗng.
2. Đọc từng ký tự từ trái sang phải.
3. Nếu là dấu **mở**, đẩy vào stack.
4. Nếu là dấu **đóng**, stack phải không rỗng và đỉnh phải là dấu mở tương ứng; nếu không, từ chối. Nếu đúng, lấy đỉnh ra.
5. Khi đọc hết chuỗi, chấp nhận **chỉ nếu stack rỗng**.

~~~python
PAIRS = {")": "(", "]": "[", "}": "{"}
OPENERS = set(PAIRS.values())


def balanced_brackets(text: str) -> bool:
    stack = []

    for char in text:
        if char in OPENERS:
            stack.append(char)
        elif char in PAIRS:
            if not stack:
                return False
            if stack.pop() != PAIRS[char]:
                return False
        else:
            raise ValueError("Chỉ chấp nhận các ký tự ngoặc")

    return not stack


assert balanced_brackets("") is True
assert balanced_brackets("({[]})") is True
assert balanced_brackets("([])") is True
assert balanced_brackets("([)]") is False
assert balanced_brackets("(()") is False
assert balanced_brackets("())(") is False
~~~

Đặc tả này coi **chuỗi rỗng là hợp lệ** vì không có dấu ngoặc nào chưa được đóng. Nếu bài toán yêu cầu chuỗi phải chứa ít nhất một cặp ngoặc, cần thêm điều kiện đầu vào hoặc hậu điều kiện tương ứng.

### 7.2. Vết thực thi

Với `{[()]}`:

| Ký tự vừa đọc | Hành động | Stack (đáy → đỉnh) |
| --- | --- | --- |
| `{` | Push | `["{"]` |
| `[` | Push | `["{","["]` |
| `(` | Push | `["{","[","("]` |
| `)` | Khớp `(`, pop | `["{","["]` |
| `]` | Khớp `[`, pop | `["{"]` |
| `}` | Khớp `{`, pop | `[]` |

Cuối chuỗi stack rỗng nên hợp lệ.

Với `([)]`, khi gặp dấu `)`, đỉnh stack là `[`, không phải `(`, nên chuỗi bị từ chối ngay. Chỉ đếm số dấu mở/đóng **không đủ** để phát hiện lỗi lồng nhau kiểu này.

## 8. Chứng minh tính đúng của thuật toán kiểm tra ngoặc

Để khẳng định thuật toán đúng với mọi chuỗi hợp lệ trong miền đã chọn, ta cần một **bất biến**:

> Sau khi xử lý một tiền tố không phát hiện lỗi, stack chứa **chính xác những dấu mở của tiền tố chưa được ghép**, giữ thứ tự xuất hiện từ đáy lên đỉnh. Vì thế, đỉnh là dấu mở gần nhất chưa được đóng.

### 8.1. Khởi tạo

Trước khi đọc ký tự, tiền tố rỗng không có dấu mở chưa ghép. Stack khởi đầu rỗng, nên bất biến đúng.

### 8.2. Duy trì

- Gặp dấu mở: chưa có dấu đóng tương ứng, nên đẩy nó lên đỉnh; bất biến vẫn đúng.
- Gặp dấu đóng: trong quy tắc ngoặc lồng nhau, nó **phải** khớp với dấu mở gần nhất chưa đóng. Nếu stack rỗng hoặc đỉnh khác loại, không thể hoàn thành một chuỗi ngoặc đúng với tiền tố đã đọc, nên từ chối là chính xác. Nếu khớp, pop loại bỏ cặp vừa hoàn tất, bất biến được giữ.

### 8.3. Kết thúc

Nếu thuật toán không từ chối sớm, sau khi đọc hết:

- Stack rỗng: mọi dấu mở đã được ghép đúng thứ tự, nên chuỗi hợp lệ.
- Stack không rỗng: còn dấu mở chưa đóng, nên chuỗi không hợp lệ.

Mỗi vòng xử lý đúng một ký tự từ một chuỗi hữu hạn, nên thuật toán **dừng**. Kết hợp bất biến và tính dừng cho chứng minh tính đúng toàn phần trong miền đầu vào đã định.

### 8.4. Phân tích chi phí

Với chuỗi dài \(n\), mỗi ký tự được xét một lần và gây tối đa một `push` hoặc `pop`:

\[
T(n)=\Theta(n)
\]

trong mô hình tra cứu ký tự, so sánh và thao tác stack \(O(1)\).

Bộ nhớ phụ tối đa bằng số dấu mở **đồng thời chưa được đóng**, ký hiệu \(d\):

\[
S(n)=O(d),\qquad 0\le d\le n.
\]

Trong trường hợp chuỗi gồm \(n\) dấu mở, stack tăng đến \(n\) phần tử, nên trường hợp xấu nhất dùng \(O(n)\) bộ nhớ phụ.

### 8.5. Ngoặc trong mã nguồn thực tế

Đối với mã Python, JavaScript hoặc JSON, dấu ngoặc trong **chuỗi ký tự** hay **chú thích** không nhất thiết là dấu cấu trúc. Ví dụ `print(")")` là một dòng mã có ngoặc đóng ở **bên trong literal chuỗi**. Hàm `balanced_brackets` trên cố ý chỉ chấp nhận **ký tự ngoặc**, nên không phải một bộ phân tích cú pháp ngôn ngữ lập trình.

Một parser thực tế thường có tầng **phân tích từ vựng** để phân biệt mã, chuỗi, chú thích, ký tự escape, rồi mới xử lý ngoặc cấu trúc. Stack là thành phần hữu ích nhưng không thay thế toàn bộ bộ quy tắc cú pháp.

## 9. Ví dụ 2 — Tính biểu thức hậu tố bằng stack

Trong biểu thức **trung tố (infix)**, toán tử thường nằm giữa hai toán hạng:

~~~text
(3 + 4) * 2
~~~

Trong **biểu thức hậu tố (postfix / Reverse Polish Notation, RPN)**, toán tử đứng **sau** các toán hạng:

~~~text
3 4 + 2 *
~~~

Biểu thức hậu tố không cần dấu ngoặc để diễn đạt thứ tự phép tính, nếu toán tử và số lượng toán hạng của mỗi toán tử được xác định rõ.

### 9.1. Quy tắc đánh giá

Khi đọc token từ trái sang phải:

1. Token là **toán hạng**: push giá trị vào stack.
2. Token là **toán tử hai ngôi**: pop toán hạng **bên phải** trước, pop toán hạng **bên trái** sau; tính `left op right` rồi push kết quả.
3. Cuối chuỗi, stack phải có **đúng một** phần tử: đó là kết quả.

Với `3 4 + 2 *`:

| Token | Thao tác | Stack (đáy → đỉnh) |
| --- | --- | --- |
| `3` | Push 3 | `[3]` |
| `4` | Push 4 | `[3,4]` |
| `+` | Pop 4, 3; push 7 | `[7]` |
| `2` | Push 2 | `[7,2]` |
| `*` | Pop 2, 7; push 14 | `[14]` |

Kết quả là 14.

### 9.2. Triển khai Python có kiểm tra lỗi

~~~python
def evaluate_postfix(tokens: list[str]) -> float:
    """Tính biểu thức hậu tố gồm số và +, -, *, /.

    Các token đã được tách sẵn; mỗi toán tử cần hai toán hạng.
    """
    stack: list[float] = []

    for token in tokens:
        if token not in {"+", "-", "*", "/"}:
            try:
                stack.append(float(token))
            except ValueError as exc:
                raise ValueError(f"Token không hợp lệ: {token}") from exc
            continue

        if len(stack) < 2:
            raise ValueError("Thiếu toán hạng")

        right = stack.pop()
        left = stack.pop()

        if token == "+":
            result = left + right
        elif token == "-":
            result = left - right
        elif token == "*":
            result = left * right
        else:
            if right == 0:
                raise ZeroDivisionError("Chia cho 0")
            result = left / right

        stack.append(result)

    if len(stack) != 1:
        raise ValueError("Biểu thức hậu tố không hợp lệ")
    return stack[0]


assert evaluate_postfix(["3", "4", "+", "2", "*"]) == 14.0
assert evaluate_postfix(["10", "2", "3", "*", "-"]) == 4.0
assert evaluate_postfix(["8", "2", "/"]) == 4.0
~~~

Đoạn mã dùng `float` nhằm đơn giản hóa minh họa. Với bài toán cần **số nguyên chính xác**, **Decimal** hoặc biểu thức có số rất lớn, phải chọn kiểu số và quy tắc làm tròn phù hợp. Giá trị vô hạn, NaN, kết quả tràn và biểu thức chứa phép lũy thừa cần đặc tả riêng.

### 9.3. Thứ tự lấy toán hạng không được đảo

Với `10 3 -`, ta phải tính:

\[
10-3=7,
\]

không phải \(3-10=-7\). Phần tử pop đầu tiên là **toán hạng bên phải**. Với toán tử trừ và chia, nhầm thứ tự làm sai kết quả.

### 9.4. Tại sao cần kiểm tra số phần tử cuối cùng?

Biểu thức `3 4` không có toán tử để kết hợp hai giá trị. Nếu hàm chỉ trả `stack[-1]`, nó sẽ lặng lẽ bỏ qua số `3` và coi biểu thức sai là hợp lệ.

Ngược lại, `3 +` không có đủ hai toán hạng và phải bị từ chối. **Underflow của stack** trong khi tính biểu thức không chỉ là lỗi cài đặt, mà còn có thể là dấu hiệu **đầu vào sai cú pháp**.

### 9.5. Chi phí

Với \(n\) token và phép toán số học được tính \(O(1)\), mỗi token được đọc một lần; mỗi toán hạng được push rồi có thể pop một lần. Vì vậy:

\[
T(n)=O(n),\qquad S(n)=O(n).
\]

Trong biểu thức hợp lệ dài \(n\) với phép toán có chi phí hữu hạn, thời gian duyệt thường là \(\Theta(n)\). Bộ nhớ thực tế phụ thuộc **số kết quả trung gian đang chờ**; số phần tử stack không thể vượt số token đã đọc.

## 10. Stack toán tử và chuyển biểu thức trung tố sang hậu tố

Ngăn xếp còn hữu ích khi **phân tích thứ tự ưu tiên** của phép toán.

Ví dụ:

~~~text
3 + 4 * 2
~~~

Vì nhân có ưu tiên cao hơn cộng, biểu thức hậu tố là:

~~~text
3 4 2 * +
~~~

Ý tưởng của thuật toán **shunting-yard**:

- Đưa toán hạng trực tiếp vào danh sách kết quả.
- Giữ các **toán tử chưa đưa ra** trong stack.
- Khi gặp toán tử mới, lấy ra những toán tử ở đỉnh có mức ưu tiên cần được thực hiện trước (xét thêm tính kết hợp trái/phải).
- Khi gặp `(`, push như dấu mốc; gặp `)` thì pop toán tử đến dấu mốc mở tương ứng.
- Kết thúc, đưa các toán tử còn lại ra theo thứ tự pop.

### 10.1. Một vết minh họa

| Token | Đầu ra hậu tố | Stack toán tử (đáy → đỉnh) |
| --- | --- | --- |
| `3` | `3` | `[]` |
| `+` | `3` | `[+]` |
| `4` | `3 4` | `[+]` |
| `*` | `3 4` | `[+,*]` |
| `2` | `3 4 2` | `[+,*]` |
| Kết thúc | `3 4 2 * +` | `[]` |

Đây là ý tưởng cơ bản; một parser hoàn chỉnh còn phải xử lý **toán tử một ngôi**, dấu âm trước số, hàm gọi, dấu phẩy, token không hợp lệ, ưu tiên và tính kết hợp của từng toán tử.

Stack xuất hiện vì những toán tử mới **có thể làm thay đổi việc khi nào toán tử cũ được hoàn thành**, và những ngữ cảnh trong ngoặc phải được hoàn thành **từ trong ra ngoài**.

## 11. Ví dụ 3 — Duyệt đồ thị theo chiều sâu với stack

Trong **duyệt theo chiều sâu** (*Depth-First Search*, DFS), ta ưu tiên khám phá một nhánh trước khi quay lại những lựa chọn khác. Đây là hành vi gần với LIFO: các đỉnh mới khám phá được đưa lên stack, rồi được xử lý trước những đỉnh đang chờ lâu hơn.

Xét đồ thị có hướng:

~~~text
A --> B --> D
|           ^
v           |
C ----------+
~~~

Ta có thể dùng một stack tường minh để duyệt các đỉnh có thể đến từ `A`.

### 11.1. Phiên bản duyệt có stack và tập đã thăm

~~~python
def dfs_reachable(graph: dict[str, list[str]], start: str):
    """Trả một thứ tự thăm các đỉnh có thể đến từ start.

    Giả thiết: đồ thị hữu hạn, các đỉnh kề được mô tả nhất quán.
    """
    visited = set()
    stack = [start]
    order = []

    while stack:
        vertex = stack.pop()
        if vertex in visited:
            continue

        visited.add(vertex)
        order.append(vertex)

        # Đảo khi push để với danh sách kề này, đỉnh bên trái
        # thường được lấy ra trước ở lần pop kế tiếp.
        stack.extend(reversed(graph.get(vertex, [])))

    return order


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}

assert dfs_reachable(graph, "A") == ["A", "B", "D", "C"]
~~~

### 11.2. Vai trò của `visited`

Đồ thị có thể có chu trình `A → B → A`. Nếu không ghi nhớ các đỉnh đã thăm, thuật toán có thể đưa cùng đỉnh vào stack mãi và **không dừng**.

Ở phiên bản trên, một đỉnh có thể được **push nhiều lần** từ nhiều cạnh, nhưng thân xử lý danh sách kề chỉ chạy **một lần cho mỗi đỉnh** vì `visited` được kiểm tra sau `pop`.

Với đồ thị hữu hạn, mỗi đỉnh được xử lý tối đa một lần, mỗi cạnh của đỉnh đã xử lý được duyệt một lần để push đỉnh đích. Số phần tử push hữu hạn, nên vòng lặp dừng.

### 11.3. Phân tích chi phí

Đặt \(|V|\) là số đỉnh, \(|E|\) là số cạnh, với biểu diễn bằng **danh sách kề** và phép kiểm tra tập băm có chi phí kỳ vọng \(O(1)\).

- Mỗi đỉnh được xử lý danh sách kề nhiều nhất một lần.
- Mỗi cạnh của những đỉnh đã xử lý tạo tối đa một lần push.
- Số lần pop không vượt quá số push.

Do đó:

\[
T=O(|V|+|E|).
\]

Trong phiên bản **đánh dấu khi pop**, stack có thể chứa nhiều bản sao của cùng một đỉnh, nên số phần tử đang chờ có thể lên đến \(O(|V|+|E|)\) ở trường hợp xấu nhất; `visited` và `order` cần \(O(|V|)\) bộ nhớ. Tổng bộ nhớ phụ vì vậy có cận trên \(O(|V|+|E|)\).

Một phiên bản **đánh dấu ngay khi push** có thể giữ số đỉnh đang chờ ở \(O(|V|)\), nhưng thứ tự thăm và dạng cây duyệt có thể khác so với DFS đệ quy trong một số đồ thị có cạnh chéo. Cần chọn biến thể dựa trên **đặc tả cần kết quả gì**: chỉ kiểm tra tính đạt tới, lấy thứ tự thăm hay cần chính xác thời điểm vào/ra phục vụ phân loại cạnh.

### 11.4. So sánh với BFS

**Breadth-First Search (BFS)** ưu tiên các đỉnh theo lớp khoảng cách, nên thường dùng **hàng đợi FIFO (First In, First Out)**, không phải stack LIFO.

| Khía cạnh | DFS — stack | BFS — queue |
| --- | --- | --- |
| Phần tử được lấy tiếp theo | Phần tử thêm **gần nhất** | Phần tử chờ **lâu nhất** |
| Hướng khám phá | Đi sâu một nhánh trước | Đi theo từng lớp |
| Tìm đường đi ít cạnh nhất trong đồ thị không trọng số | Không tự bảo đảm | Có thể bảo đảm với BFS chuẩn |
| Cấu trúc cơ bản | Stack hoặc ngăn xếp đệ quy | Queue / deque |

Thay stack bằng queue có thể tạo một **thuật toán khác**, không chỉ là đổi tên biến.

## 12. Ngăn xếp lời gọi hàm và đệ quy

Khi một hàm gọi một hàm khác, môi trường thực thi thường phải lưu **ngữ cảnh cần để quay về sau khi lời gọi con hoàn tất**. Một mô hình phổ biến là **ngăn xếp lời gọi** (*call stack*).

Mỗi **khung ngăn xếp (stack frame)** có thể chứa thông tin như vị trí quay lại, biến cục bộ, tham số hoặc dữ liệu quản lý lời gọi, tùy ngôn ngữ, runtime và tối ưu hóa.

### 12.1. Ví dụ tính giai thừa

~~~python
def factorial(n: int) -> int:
    if n < 0:
        raise ValueError("n phải là số nguyên không âm")
    if n == 0:
        return 1
    return n * factorial(n - 1)


assert factorial(0) == 1
assert factorial(4) == 24
~~~

Với `factorial(4)`, có thể hình dung:

~~~text
Gọi xuống:
factorial(4) đang chờ 4 * factorial(3)
  factorial(3) đang chờ 3 * factorial(2)
    factorial(2) đang chờ 2 * factorial(1)
      factorial(1) đang chờ 1 * factorial(0)
        factorial(0) trả 1

Quay lên (vào sau ra trước):
      factorial(1) trả 1
    factorial(2) trả 2
  factorial(3) trả 6
factorial(4) trả 24
~~~

Lời gọi `factorial(0)` vào sau cùng nhưng hoàn tất trước; sau đó lần lượt quay về những khung lời gọi đang chờ. Đây là quan hệ LIFO tự nhiên của lời gọi lồng nhau.

### 12.2. Tính dừng và chi phí bộ nhớ

Đại lượng giảm cho đệ quy là \(V=n\). Với \(n>0\), lời gọi con nhận \(n-1<n\), và cuối cùng đến cơ sở \(n=0\). Đó là một chứng minh **tính dừng** trong mô hình số nguyên không âm.

Với \(n\) hữu hạn, số mức lời gọi là \(\Theta(n)\); trong một mô hình mỗi khung dùng \(O(1)\) thông tin điều khiển, bộ nhớ stack là \(O(n)\). Tuy nhiên, khi tính thực tế với số nguyên lớn, **giá trị trung gian** có thể chiếm nhiều bit, nên tổng bộ nhớ và thời gian số học không nhất thiết chỉ phụ thuộc vào số khung.

Python có **giới hạn độ sâu đệ quy**. Một thuật toán toán học dừng sau hữu hạn bước vẫn có thể bị `RecursionError` trước khi đạt cơ sở nếu gọi lồng nhau quá sâu. Chứng minh tính dừng **không bảo đảm chạy thành công với mọi đầu vào trên một runtime hữu hạn**.

### 12.3. Chuyển đệ quy thành một stack tường minh

Với một số thuật toán như DFS, có thể thay stack lời gọi bằng stack tự quản lý. Điều này:

- Giúp kiểm soát cách lưu và xử lý trạng thái chờ.
- Có thể tránh giới hạn độ sâu lời gọi của runtime.
- Không tự động giảm lượng công việc hoặc bộ nhớ về \(O(1)\).

Nếu thuật toán đệ quy cần thực hiện một hành động **sau khi lời gọi con quay về**, bản lặp phải lưu đủ trạng thái để biết đang ở **giai đoạn nào của khung**; không phải lúc nào chỉ push danh sách nút là tái tạo đúng hành vi.

## 13. Ví dụ 4 — Hoàn tác và làm lại bằng hai stack

Trong trình soạn nội dung học tập, ta thường muốn:

- **Undo:** quay về trạng thái ngay trước thay đổi gần nhất.
- **Redo:** làm lại thao tác vừa hoàn tác gần nhất.

Mô hình đơn giản nhất dùng **hai stack**:

1. `undo_stack` giữ các trạng thái **trước mỗi lần sửa**.
2. `redo_stack` giữ các trạng thái có thể **làm lại**.

### 13.1. Quy tắc chuyển

Khi có một thay đổi mới:

- Push trạng thái hiện tại vào `undo_stack`.
- Áp dụng thay đổi thành trạng thái mới.
- **Xóa `redo_stack`**, vì nhánh lịch sử cũ không còn phù hợp.

Khi Undo:

- Nếu `undo_stack` rỗng, không có gì để hoàn tác.
- Push trạng thái hiện tại vào `redo_stack`.
- Pop trạng thái trước đó từ `undo_stack` thành trạng thái hiện tại.

Khi Redo thì làm ngược lại giữa hai stack.

### 13.2. Mã Python

~~~python
class EditorHistory:
    def __init__(self, initial_text=""):
        self.current = initial_text
        self.undo_stack = []
        self.redo_stack = []

    def edit(self, new_text):
        self.undo_stack.append(self.current)
        self.current = new_text
        self.redo_stack.clear()

    def undo(self):
        if not self.undo_stack:
            return False
        self.redo_stack.append(self.current)
        self.current = self.undo_stack.pop()
        return True

    def redo(self):
        if not self.redo_stack:
            return False
        self.undo_stack.append(self.current)
        self.current = self.redo_stack.pop()
        return True


editor = EditorHistory("A")
editor.edit("AB")
editor.edit("ABC")

assert editor.undo() is True
assert editor.current == "AB"
assert editor.undo() is True
assert editor.current == "A"

assert editor.redo() is True
assert editor.current == "AB"

editor.edit("AX")
assert editor.redo() is False
~~~

Ở đây trạng thái là **chuỗi bất biến**, nên lưu tham chiếu đến chuỗi cũ giúp giữ nội dung của phiên bản trước. Nếu `current` là một danh sách hoặc từ điển **mutable**, chỉ push cùng tham chiếu vào history có thể khiến lịch sử bị sửa theo; cần lưu **snapshot độc lập**, thao tác đảo ngược hoặc dùng cấu trúc bất biến.

### 13.3. Chi phí và giới hạn lịch sử

Ví dụ lưu **toàn bộ văn bản** mỗi lần sửa có thể tốn rất nhiều bộ nhớ nếu tài liệu lớn và thay đổi thường xuyên. Trong sản phẩm thực tế, có thể dùng:

- **Lệnh đảo ngược (inverse command)** thay vì bản sao đầy đủ.
- **Bản vá / diff** của thay đổi.
- **Snapshot định kỳ** cộng nhật ký thao tác.
- **Giới hạn độ sâu Undo** hoặc chính sách dọn lịch sử.

Phép `push`/`pop` vẫn nhanh, nhưng **chi phí lưu mỗi phần tử** có thể rất lớn. Phân tích hệ thống không được đồng nhất “thao tác stack \(O(1)\)” với “lưu toàn bộ một tài liệu \(O(1)\)”.

### 13.4. Lịch sử trình duyệt không nhất thiết là hai stack thuần túy

Các thao tác **Back / Forward** có vẻ giống hai stack, nhưng trình duyệt thực tế còn có điều hướng thay thế, chuyển hướng, cache, lịch sử tab và vòng đời tài liệu. Mô hình hai stack là **trừu tượng học tập hữu ích**, không phải khẳng định mọi trình duyệt được triển khai chính xác như đoạn mã Undo/Redo.

## 14. Ví dụ 5 — Stack đơn điệu và phần tử lớn hơn gần nhất

Một ứng dụng phân tích dữ liệu có dãy số:

~~~text
[2, 1, 2, 4, 3]
~~~

Với mỗi vị trí \(i\), tìm **giá trị phần tử đầu tiên bên phải** có giá trị **lớn hơn nghiêm ngặt** \(a_i\). Nếu không tồn tại, trả \(-1\).

Kết quả:

~~~text
Đầu vào:  [ 2,  1,  2,  4,  3]
Đầu ra:  [ 4,  2,  4, -1, -1]
~~~

Nếu tại mỗi vị trí lại quét toàn bộ các vị trí sau nó, thời gian trường hợp xấu nhất có thể là \(O(n^2)\).

### 14.1. Ý tưởng stack đơn điệu

Duyệt từ trái sang phải, duy trì stack chứa **chỉ số của các vị trí chưa tìm thấy phần tử lớn hơn ở bên phải**.

Khi gặp một giá trị mới \(x\):

- Chừng nào stack còn đỉnh có giá trị **nhỏ hơn** \(x\), pop chỉ số đó. Giá trị \(x\) chính là phần tử lớn hơn gần nhất bên phải của chỉ số vừa pop.
- Sau đó push chỉ số hiện tại, vì nó chưa có phần tử nào ở bên phải được đọc.

Các giá trị tương ứng với stack còn lại có dạng **không tăng** từ đáy lên đỉnh. Đây là một **stack đơn điệu giảm (non-increasing)** theo giá trị.

~~~python
def next_greater_to_right(values: list[int]) -> list[int]:
    result = [-1] * len(values)
    stack = []  # Lưu các chỉ số chưa giải được

    for i, value in enumerate(values):
        while stack and values[stack[-1]] < value:
            previous_index = stack.pop()
            result[previous_index] = value
        stack.append(i)

    return result


assert next_greater_to_right([2, 1, 2, 4, 3]) == [
    4, 2, 4, -1, -1
]
assert next_greater_to_right([5, 5, 1]) == [-1, -1, -1]
assert next_greater_to_right([]) == []
~~~

### 14.2. Vì sao điều kiện là `<` chứ không phải `<=`?

Đặc tả yêu cầu phần tử **lớn hơn nghiêm ngặt**. Nếu một giá trị mới **bằng** phần tử đang chờ, nó chưa phải đáp án. Dùng `<=` trong vòng `while` sẽ tìm phần tử **lớn hơn hoặc bằng**, một bài toán khác.

### 14.3. Vì sao thuật toán đúng?

Khi vị trí \(i\) chưa được pop khỏi stack, các phần tử đã quét ở bên phải nó **chưa có giá trị lớn hơn** \(a_i\); nếu đã có thì ở lần gặp đầu tiên phù hợp, nó đã bị pop.

Khi một giá trị tại \(j>i\) đủ lớn để pop \(i\), đây là vị trí đầu tiên bên phải thỏa điều kiện do duyệt tuần tự từ trái sang phải. Vậy kết quả gán cho \(i\) là đúng.

Các vị trí còn lại trong stack sau khi duyệt hết dãy không có phần tử bên phải lớn hơn, nên để \(-1\) là đúng.

### 14.4. Tại sao có vòng `while` bên trong `for` mà vẫn \(O(n)\)?

Mỗi chỉ số:

- Được **push đúng một lần**.
- Được **pop tối đa một lần**.

Trong toàn bộ thuật toán, có đúng \(n\) lần push và **không quá \(n\) lần pop**. Vì vậy, dù một vòng ngoài có thể thực hiện nhiều lần pop, **tổng số lần pop qua mọi vòng ngoài** chỉ là \(O(n)\).

Do đó:

\[
T(n)=O(n),\qquad S(n)=O(n).
\]

Đây là ví dụ điển hình của **phân tích khấu hao**: không được nhìn thấy hai vòng lặp lồng nhau rồi kết luận \(O(n^2)\) khi mỗi phần tử chỉ có thể bị loại bỏ một lần.

Ứng dụng của stack đơn điệu gồm bài toán **ngày ấm hơn tiếp theo**, **giá chứng khoán gần nhất thỏa điều kiện**, **diện tích hình chữ nhật lớn nhất trong histogram**, và nhiều truy vấn về phần tử gần nhất trong dãy.

## 15. Stack và backtracking: lưu những lựa chọn chưa giải

Trong bài toán có nhiều nhánh, ta có thể:

1. Chọn một phương án.
2. Đi sâu vào hệ quả của phương án đó.
3. Nếu nhánh hiện tại không còn phù hợp, quay lại **lựa chọn gần nhất còn chưa thử**.

Đó là tư tưởng **quay lui (backtracking)**. Một stack có thể lưu:

- Vị trí đang xét.
- Các lựa chọn chưa thử.
- Trạng thái cần khôi phục khi quay lui.

### 15.1. Tìm đường trong mê cung

~~~text
START -- A -- B -- ngõ cụt
          \
           C -- GOAL
~~~

Nếu thuật toán chọn `B` trước, khi gặp ngõ cụt cần quay về `A` để thử nhánh `C`. Stack lưu ngữ cảnh “đang ở A, còn lựa chọn C” giúp quay lui đúng điểm gần nhất.

### 15.2. Khác biệt với “đã thăm” của DFS đồ thị

Trong backtracking liệt kê **tất cả đường đi đơn** hoặc **tất cả cấu hình**, đôi khi ta cần **bỏ đánh dấu một lựa chọn sau khi quay lui** để cho phép nó xuất hiện trong một lời giải khác.

Trong DFS dùng để tìm **các đỉnh có thể tới**, tập `visited` toàn cục thường được giữ lại để tránh xử lý cùng đỉnh nhiều lần. Không được sao chép cơ chế `visited` của một bài toán sang bài toán khác mà không xét **đối tượng nào được phép lặp lại giữa các nhánh lời giải**.

### 15.3. Chi phí có thể tăng rất nhanh

Stack giúp tổ chức thứ tự nhánh, nhưng **không tự giảm số phương án cần thử**. Một bài toán có \(b\) lựa chọn ở mỗi mức và độ sâu \(d\) có thể có tới \(b^d\) nhánh trong cây tìm kiếm.

Thời gian backtracking có thể **theo hàm mũ** dù thao tác push/pop đều \(O(1)\). Cắt tỉa (*pruning*), các ràng buộc và lựa chọn nhánh là những yếu tố quyết định hiệu năng tổng thể.

## 16. Stack trong bộ nhớ hệ điều hành và trong mạng

Từ *stack* xuất hiện ở nhiều lĩnh vực, nhưng không phải nơi nào cũng chỉ cùng một cấu trúc trừu tượng.

### 16.1. Call stack và stack memory

Trong nhiều hệ thống, một luồng có **vùng ngăn xếp lời gọi** để quản lý lời gọi hàm. Vùng này có giới hạn kích thước và chịu quy ước gọi hàm, cơ chế bảo vệ bộ nhớ, cách cấp phát và tối ưu hóa của runtime.

**Stack overflow do đệ quy quá sâu** không giống **ADT stack overflow vì mảng cố định đầy**, dù cả hai đều liên quan đến giới hạn lưu trữ theo nguyên tắc stack. Và các biến cục bộ không phải lúc nào cũng bắt buộc nằm trên stack vật lý: trình biên dịch có thể tối ưu, đưa giá trị vào thanh ghi hoặc cấp phát theo cách khác.

### 16.2. Network stack không phải chỉ là LIFO

Cụm từ **network stack** thường chỉ **chồng giao thức** như các tầng xử lý IP, TCP, HTTP, v.v. Từ *stack* ở đây mô tả **các tầng xếp chồng theo chức năng**, không có nghĩa gói tin luôn được xử lý theo quy tắc LIFO của ADT stack.

Khi thiết kế một ứng dụng mạng, cần phân biệt:

- **Protocol stack:** tổ chức chức năng giao thức theo tầng.
- **Call stack:** quản lý ngữ cảnh lời gọi hàm khi xử lý gói tin.
- **ADT stack:** một cấu trúc LIFO có thể được dùng nội bộ cho một thao tác cụ thể.

### 16.3. Sự kiện, truy vết và xử lý lỗi

**Stack trace** là dấu vết các khung lời gọi tại một thời điểm lỗi, giúp thấy một hàm được gọi qua những hàm nào. Nó không phải bản ghi **mọi thao tác push/pop** từng xảy ra trong hệ thống.

Trong bộ xử lý sự kiện, nếu yêu cầu là phục vụ **theo thứ tự đến**, queue FIFO thường hợp lý hơn stack. Nếu dùng stack cho hàng đợi yêu cầu mới đến liên tục, các yêu cầu cũ có thể bị trì hoãn vô thời hạn do yêu cầu mới luôn nằm trên đỉnh.

**Chọn cấu trúc dữ liệu là chọn chính sách thứ tự**, không chỉ chọn thao tác chạy nhanh.

## 17. An toàn khi dùng stack trong chương trình thật

### 17.1. Không tự động an toàn đa luồng

Một stack được nhiều luồng cùng dùng có thể gặp **race condition** nếu các thao tác như “kiểm tra rỗng rồi pop” không được đồng bộ theo một hợp đồng nguyên tử.

~~~text
Luồng A: kiểm tra stack không rỗng
Luồng B: pop phần tử cuối
Luồng A: pop -> stack đã rỗng
~~~

Ngay cả khi một thao tác riêng lẻ được runtime triển khai nguyên tử trong một hoàn cảnh cụ thể, **chuỗi hai thao tác** vẫn có thể không nguyên tử.

Đối với ứng dụng đa luồng, cần dùng khóa, cấu trúc dữ liệu đồng thời hoặc giao diện `try_pop` nguyên tử phù hợp. Không nên dựa vào hành vi ngẫu nhiên của trình thông dịch, GIL hay lịch chạy để bảo đảm tính đúng trên mọi runtime.

### 17.2. Kiểm tra giới hạn độ sâu

Khi stack xử lý đầu vào không đáng tin cậy, một chuỗi gồm hàng triệu dấu mở ngoặc có thể làm stack tăng theo \(O(n)\), sử dụng nhiều bộ nhớ. Cần cân nhắc:

- Giới hạn chiều dài đầu vào.
- Giới hạn **độ sâu lồng nhau** theo đặc tả.
- Dừng và báo lỗi khi vượt giới hạn.
- Tránh đệ quy sâu dễ gây lỗi call stack.

Ví dụ một parser có thể chỉ cho phép độ sâu tối đa \(D\). Sau khi push mà stack dài hơn \(D\), nó trả lỗi “vượt độ sâu”. Khi đó bảo đảm bộ nhớ phụ \(O(D)\) gắn với **giới hạn nghiệp vụ đã được công bố**, không phải giả định mọi đầu vào đều ngắn.

### 17.3. Không giữ tham chiếu lâu hơn cần thiết

Một stack chứa các đối tượng lớn có thể khiến chúng **chưa được giải phóng**, dù chương trình đã không còn cần đến chúng ở nơi khác, vì stack vẫn giữ tham chiếu. Khi kết thúc công việc, cần pop hoặc giải phóng stack theo vòng đời hợp lý.

Trong ứng dụng Undo/Redo, việc lưu quá nhiều snapshot cũng có thể làm RAM tăng không kiểm soát. Giới hạn lịch sử và phương án nén/diff có thể quan trọng hơn tối ưu phép push/pop.

### 17.4. Hợp đồng lỗi phải rõ

Không nên dùng một API `pop` trên stack rỗng mà mặc định dữ liệu sẽ hợp lệ. Với dữ liệu người dùng:

- Kiểm tra trước khi pop.
- Quy định ngoại lệ/lỗi trả ra.
- Giữ trạng thái nhất quán khi thao tác thất bại.
- Không lặng lẽ bỏ qua token lỗi trong parser hoặc bộ đánh giá biểu thức.

Một cấu trúc dữ liệu có thể đúng, nhưng **cách sử dụng** vẫn sai nếu không xử lý tiền điều kiện.

## 18. Kiểm thử và chứng minh hợp đồng stack

### 18.1. Những thuộc tính nên kiểm tra

| Thuộc tính | Cách kiểm tra |
| --- | --- |
| LIFO | Push \(a\), push \(b\), pop phải trả \(b\) rồi \(a\). |
| Peek không xóa | Trước và sau `peek`, kích thước không đổi. |
| Kích thước đúng | Mỗi push tăng 1; mỗi pop hợp lệ giảm 1. |
| Rỗng đúng | Sau khi pop hết, `is_empty()` phải đúng. |
| Underflow | `pop` và `peek` trên stack rỗng xử lý đúng hợp đồng. |
| Giữ dữ liệu | Pop trả đúng phần tử đã push, không tự ý thay nội dung. |
| Hỗ trợ dữ liệu trùng | Push hai giá trị bằng nhau vẫn lưu hai **lần xuất hiện**. |
| Không phụ thuộc giá trị | `0`, `None` hoặc chuỗi rỗng có thể là phần tử hợp lệ nếu kiểu/API cho phép. |

### 18.2. Một kiểm thử đơn giản

~~~python
s = Stack[object]()

assert s.is_empty()
s.push(None)
s.push(0)
s.push("")

assert len(s) == 3
assert s.peek() == ""
assert len(s) == 3
assert s.pop() == ""
assert s.pop() == 0
assert s.pop() is None
assert s.is_empty()

try:
    s.pop()
    raise AssertionError("Phải báo lỗi khi pop từ stack rỗng")
except IndexError:
    pass
~~~

Kiểm thử này minh họa rằng **giá trị `None` có thể được push hợp lệ**; do đó một phương thức `pop` dùng `None` làm dấu hiệu “stack rỗng” mà không có kiểu kết quả bổ sung sẽ gây nhập nhằng.

### 18.3. Bất biến và tính đúng của bản triển khai

Với `Stack` dựa trên `list`, bất biến:

\[
|\text{stack}|=\operatorname{len}(\_items),
\quad
\operatorname{top}(S)=\_items[-1]\quad\text{khi không rỗng}.
\]

- **Cơ sở:** stack mới rỗng, bất biến đúng.
- **Push:** phần tử mới được nối vào cuối, trở thành đỉnh, kích thước tăng 1.
- **Pop:** xóa phần tử cuối và trả đúng giá trị đó, kích thước giảm 1.
- **Peek:** trả phần tử cuối mà không thay đổi biểu diễn.

Mọi chuỗi thao tác hợp lệ bảo toàn quy tắc LIFO. Đó là một **chứng minh tính đúng của giao diện**, độc lập với việc stack được dùng cho ngoặc, DFS hay Undo.

### 18.4. Kiểm thử ứng dụng khác kiểm thử ADT

Một stack có thể hoạt động đúng theo LIFO mà **thuật toán sử dụng nó vẫn sai**. Ví dụ:

- Parser pop dấu mở nhưng không kiểm tra loại ngoặc.
- Bộ tính hậu tố đảo thứ tự hai toán hạng của phép trừ.
- DFS quên `visited` trên đồ thị có chu trình.
- Undo dùng chung một đối tượng mutable thay vì snapshot.

Vì vậy cần kiểm thử hai tầng: **cấu trúc dữ liệu thực hiện đúng hợp đồng**, và **thuật toán sử dụng cấu trúc đó đáp ứng đặc tả nghiệp vụ**.

## 19. Cách nhận biết bài toán có nên dùng stack không

Hãy tự hỏi:

**Câu 1 — Công việc nào cần được giải quyết trước?** Nếu đó là **công việc vừa phát sinh gần nhất**, LIFO có thể phù hợp. Nếu là công việc chờ lâu nhất, queue thường phù hợp hơn.

**Câu 2 — Có quan hệ lồng nhau không?** Dấu mở–đóng, lời gọi hàm, một thao tác chứa thao tác con, hoặc backtracking đều gợi ý stack.

**Câu 3 — Có cần truy cập phần tử ở giữa không?** Nếu thường xuyên tìm, xóa hoặc cập nhật một phần tử tùy ý, stack thuần túy có thể là giao diện quá hạn chế.

**Câu 4 — Có cần giữ toàn bộ lịch sử hay chỉ phần chưa xử lý?** Với Undo có thể cần nhiều snapshot. Với kiểm tra ngoặc, chỉ cần các dấu mở chưa đóng. Với next-greater, chỉ cần các **chỉ số chưa tìm được đáp án**.

**Câu 5 — Phần tử có thể trùng hoặc có định danh riêng không?** Hai lần push cùng một giá trị vẫn là **hai lần xuất hiện**. Nếu cần phân biệt công việc, có thể lưu **ID và trạng thái** thay vì chỉ lưu một chuỗi nhãn.

**Câu 6 — Đầu vào có thể dài đến mức nào?** Đánh giá cận stack tối đa, chính sách overflow và ảnh hưởng đến bộ nhớ.

**Câu 7 — Có nhiều luồng hoặc nhiều máy xử lý không?** LIFO trong một tiến trình không tự bảo đảm thứ tự phân tán, tính nguyên tử, công bằng hoặc giao đúng một lần.

### 19.1. Bảng chọn nhanh

| Bài toán | Cấu trúc thích hợp | Lý do |
| --- | --- | --- |
| Kiểm tra ngoặc lồng nhau | Stack | Dấu đóng ghép với dấu mở gần nhất chưa đóng. |
| Đánh giá biểu thức hậu tố | Stack | Toán tử dùng những toán hạng/kết quả trung gian gần nhất. |
| DFS, duyệt sâu nhánh | Stack hoặc đệ quy | Ưu tiên xử lý nhánh mới được khám phá. |
| Hoàn tác nhiều bước | Một hoặc hai stack | Khôi phục thao tác gần nhất, quản lý redo. |
| Tìm phần tử lớn hơn tiếp theo | Stack đơn điệu | Theo dõi những vị trí chưa có đáp án, loại mỗi vị trí một lần. |
| Xử lý yêu cầu theo thứ tự đến | Queue FIFO | Phục vụ yêu cầu đến trước trước. |
| Tìm đường ngắn nhất theo số cạnh trong đồ thị không trọng số | Queue (BFS) | Duyệt theo lớp khoảng cách. |
| Tra cứu phần tử bằng khóa | Hash map hoặc cây tra cứu | Stack không cung cấp truy cập ngẫu nhiên theo khóa. |
| Hàng đợi ưu tiên theo mức quan trọng | Priority queue / heap | Chọn theo độ ưu tiên, không theo thời gian push. |

## 20. Bài tập thực hành có hướng dẫn giải

### Bài 1 — Mô phỏng LIFO

**Đề:** Từ stack rỗng, thực hiện `push(5)`, `push(8)`, `pop()`, `push(3)`, `peek()`, `pop()`. Hai lần pop trả giá trị gì và stack cuối còn gì?

**Gợi ý giải:** sau hai push là `[5,8]`; pop đầu trả 8, còn `[5]`; push 3 thành `[5,3]`; peek trả 3 nhưng không xóa; pop tiếp trả 3, còn `[5]`.

### Bài 2 — LIFO hay FIFO?

**Đề:** Một hệ thống phải xử lý yêu cầu theo đúng thứ tự khách gửi đến. Có nên dùng stack không?

**Gợi ý giải:** không nên nếu mục tiêu là phục vụ theo thứ tự đến. Stack lấy yêu cầu mới nhất trước; yêu cầu cũ có thể bị trì hoãn. Queue FIFO là mô hình trực tiếp hơn.

### Bài 3 — Underflow

**Đề:** Với một stack rỗng, tại sao `pop()` không thể cứ trả `None` mà không có quy ước bổ sung?

**Gợi ý giải:** nếu stack cho phép push chính `None` như một phần tử hợp lệ, bên gọi không phân biệt được “vừa pop được None” với “stack rỗng”. Nên dùng ngoại lệ hoặc kiểu kết quả phân biệt giá trị và lỗi.

### Bài 4 — Kiểm tra ngoặc

**Đề:** Phân loại `{[()]}`, `([)]`, `{[]}()`, `((]`.

**Gợi ý giải:** `{[()]}` và `{[]}()` hợp lệ. `([)]` sai khi dấu `)` gặp đỉnh `[`; `((]` sai vì `]` không khớp `(` gần nhất. Không thể chỉ đếm tổng dấu mở/đóng.

### Bài 5 — Chứng minh kiểm tra ngoặc

**Đề:** Phát biểu một bất biến cho vòng lặp dùng stack để kiểm tra ngoặc.

**Gợi ý giải:** sau mỗi tiền tố chưa phát hiện lỗi, stack chứa theo thứ tự từ đáy lên đỉnh **chính các dấu mở chưa được đóng đúng cặp**. Dấu đóng phải khớp đỉnh vì đó là dấu mở gần nhất chưa đóng.

### Bài 6 — Tính biểu thức hậu tố

**Đề:** Tính `8 2 / 3 1 - *`.

**Gợi ý giải:** `8 2 /` cho 4; `3 1 -` cho 2; `4 2 *` cho 8. Kết quả là 8. Với phép chia và trừ, nhớ pop **toán hạng phải trước**, rồi toán hạng trái.

### Bài 7 — Biểu thức hậu tố sai

**Đề:** Tại sao `5 6` và `5 +` đều không hợp lệ trong bộ đánh giá chỉ hỗ trợ toán tử hai ngôi?

**Gợi ý giải:** `5 6` để lại hai phần tử khi kết thúc, không có toán tử kết hợp. `5 +` chỉ có một toán hạng khi gặp `+` nên bị underflow. Đầu vào đúng phải kết thúc với **chính một** kết quả.

### Bài 8 — Độ phức tạp mảng động

**Đề:** Vì sao `push` trên stack dùng mảng động thường được mô tả \(O(1)\) khấu hao nhưng đôi lúc mất \(O(n)\)?

**Gợi ý giải:** đa số lần push chỉ thêm vào một ô sẵn có. Khi mảng đầy, phải cấp phát vùng lớn hơn và sao chép \(n\) tham chiếu cũ. Nếu dung lượng mở rộng theo hệ số hình học, tổng số lần sao chép qua nhiều push vẫn \(O(N)\), cho chi phí khấu hao \(O(1)\).

### Bài 9 — DFS có chu trình

**Đề:** Đồ thị có cạnh `A→B` và `B→A`. Nếu dùng stack duyệt các đỉnh kề mà không kiểm tra đã thăm, điều gì có thể xảy ra?

**Gợi ý giải:** chương trình có thể liên tục push A, rồi B, rồi A, ... và không dừng. Cần cơ chế `visited` hoặc theo dõi trạng thái khám phá phù hợp với đặc tả để tránh xử lý vô hạn trên chu trình.

### Bài 10 — Undo và đối tượng mutable

**Đề:** Vì sao `undo_stack.append(current_dict)` rồi sửa `current_dict["title"]` tại chỗ có thể làm Undo sai?

**Gợi ý giải:** stack giữ **tham chiếu tới đúng dict đang được sửa**, không phải bản chụp độc lập. Khi pop, nội dung đã biến đổi. Cần copy phù hợp, đối tượng bất biến, diff hoặc lệnh đảo ngược.

### Bài 11 — Stack đơn điệu

**Đề:** Với `[3,1,4,2]`, tìm phần tử lớn hơn gần nhất ở bên phải của từng vị trí.

**Gợi ý giải:** kết quả `[4,4,-1,-1]`. Stack giữ những chỉ số chưa tìm được đáp án. Khi gặp 4, pop các vị trí có giá trị nhỏ hơn (1 rồi 3) và gán kết quả 4.

### Bài 12 — Vì sao next-greater là tuyến tính?

**Đề:** Thuật toán next-greater có vòng `while` nằm bên trong `for`. Tại sao tổng thời gian vẫn \(O(n)\)?

**Gợi ý giải:** mỗi chỉ số được **push đúng một lần** và **pop nhiều nhất một lần**. Tổng số lần push/pop không vượt quá \(2n\), nên dù có một vòng ngoài pop nhiều phần tử, toàn bộ chi phí vẫn tuyến tính trong mô hình thao tác hằng số.

### Bài 13 — Call stack

**Đề:** Khi tính `factorial(4)` bằng đệ quy, lời gọi nào hoàn tất đầu tiên và vì sao?

**Gợi ý giải:** `factorial(0)` đạt trường hợp cơ sở trước và trả 1. Sau đó lần lượt quay về `factorial(1)`, `factorial(2)`, `factorial(3)` và `factorial(4)` vì các khung lời gọi hoàn tất **từ trong ra ngoài** theo LIFO.

### Bài 14 — Chọn mô hình đúng

**Đề:** Một dịch vụ cần xử lý tác vụ ưu tiên cao trước, nhưng vẫn phải tránh để tác vụ ưu tiên thấp chờ mãi. Chỉ dùng một stack LIFO có đủ không?

**Gợi ý giải:** không đủ. LIFO không định nghĩa độ ưu tiên và có thể gây đói tác vụ cũ. Có thể cần priority queue cùng chính sách công bằng (*aging*, quota hoặc phân lớp), theo yêu cầu xử lý thực tế.

## 21. Checklist áp dụng stack trong thiết kế thuật toán

~~~text
[ ] Bài toán thực sự cần thứ tự LIFO, không phải FIFO hay ưu tiên.
[ ] Tôi biết phần tử "đỉnh" tượng trưng cho thông tin gì.
[ ] Tôi đã xác định chính xác các thao tác push, pop, peek.
[ ] Tôi có quy tắc xử lý pop/peek khi stack rỗng.
[ ] Nếu stack có sức chứa cố định, tôi xử lý overflow.
[ ] Tôi đã tách ADT stack khỏi cách biểu diễn bằng mảng/nút.
[ ] Tôi đã nêu bất biến về dữ liệu đang chờ trong stack.
[ ] Tôi xét đủ mọi nhánh, kể cả đầu vào rỗng và dữ liệu trùng.
[ ] Tôi không làm mất thứ tự toán hạng khi dùng postfix.
[ ] Tôi có cơ chế visited hoặc tiến triển khi duyệt đồ thị.
[ ] Tôi đã tính chi phí push/pop và kích thước stack tối đa.
[ ] Tôi không nhầm chi phí khấu hao với cận của từng thao tác.
[ ] Tôi đã xét aliasing nếu lưu snapshot/đối tượng mutable.
[ ] Tôi không giả định stack tự an toàn đa luồng.
[ ] Tôi đã kiểm tra giới hạn bộ nhớ và độ sâu đệ quy.
[ ] Tôi biết khi nào queue, heap, map hoặc cấu trúc khác tốt hơn.
~~~

**Kết luận:** **Ngăn xếp (stack)** là một kiểu dữ liệu trừu tượng cung cấp quy tắc **vào sau ra trước (LIFO)** qua các thao tác chủ chốt `push`, `pop` và `peek`. Ta có thể triển khai stack bằng mảng động, danh sách liên kết hoặc những biểu diễn khác, miễn hành vi quan sát được giữ đúng hợp đồng.

Trong các thuật toán kiểm tra ngoặc, đánh giá biểu thức, duyệt đồ thị, backtracking, lưu ngữ cảnh lời gọi và hoàn tác, stack giúp giữ **đúng phần thông tin gần nhất cần xử lý hoặc khôi phục**. Hiểu cả **bất biến, thứ tự thao tác, giới hạn bộ nhớ và chi phí khấu hao** cho phép dùng cấu trúc này một cách chính xác, thay vì chỉ biết gọi một phương thức của thư viện. Khi kết nối với hệ điều hành, mạng và cơ sở dữ liệu, câu hỏi quyết định vẫn là: **thứ tự LIFO có thật sự khớp với quy tắc xử lý và đặc tả của hệ thống hay không?**
