# Nút và liên kết trong danh sách đơn

Trong mảng, ta hình dung các phần tử nằm ở những vị trí có chỉ số liên tiếp. **Danh sách liên kết đơn** (*singly linked list*) tổ chức dữ liệu theo cách khác: mỗi phần tử nằm trong một **nút** (*node*) và mỗi nút giữ một **liên kết tới nút tiếp theo**. Muốn đi đến phần tử thứ \(i\), ta thường phải bắt đầu từ nút đầu và lần lượt lần theo các liên kết.

Danh sách liên kết đơn là ví dụ điển hình trong học phần **Cấu trúc dữ liệu** cho thấy **biểu diễn bộ nhớ**, **bất biến**, **thao tác** và **độ phức tạp** liên hệ với nhau như thế nào. Nó có thể cài đặt Stack, Queue hoặc các chuỗi phần tử thay đổi thường xuyên, nhưng không phải lúc nào cũng thay thế mảng tốt hơn.

Sau bài học thuộc chương **Danh sách liên kết**, bạn có thể:

- Giải thích vai trò của `Node`, trường `value`, liên kết `next` và tham chiếu `head`, `tail`.
- Minh họa cấu trúc rỗng, một nút, nhiều nút và xác định các **bất biến** cần duy trì.
- Duyệt, tìm kiếm, chèn đầu, chèn sau một nút, thêm cuối, xóa đầu và xóa sau nút cho trước.
- Xác định **đúng thứ tự gán liên kết** để không làm mất phần còn lại của danh sách.
- Phân tích khi nào chèn/xóa là **O(1)** và khi nào phải cộng thêm **O(n)** để tìm vị trí.
- Phân biệt chia sẻ nút, sao chép dữ liệu, nút bị tách, chu trình và các lỗi con trỏ thường gặp.

## 1. Một nút chứa những gì?

Trong danh sách liên kết đơn tối giản, mỗi nút gồm hai trường:

1. **`value` hoặc `data`:** giá trị mà nút đại diện, ví dụ số nguyên, công việc hoặc tham chiếu tới một đối tượng.
2. **`next`:** tham chiếu tới **nút kế tiếp**; với nút cuối của danh sách tuyến tính, `next = None` (tương đương `null` trong một số ngôn ngữ).

Ví dụ danh sách chứa ba giá trị `10, 20, 30`:

```text
head
 |
 v
+------+-----+      +------+-----+      +------+------+
|  10  |  o-------->|  20  |  o-------->|  30  | None |
+------+-----+      +------+-----+      +------+------+
                                             ^
                                            tail
```

Mỗi hình chữ nhật là **một nút**. Mũi tên xuất phát từ ô `next` thể hiện một liên kết tới nút tiếp theo. Hai nút kề nhau về mặt **logic** không nhất thiết nằm cạnh nhau trong RAM.

```mermaid
flowchart LR
    H["head"] --> A["Node(value=10)"]
    A --> B["Node(value=20)"]
    B --> C["Node(value=30)"]
    C --> N["None"]
    T["tail"] --> C
```

Có thể biểu diễn một nút trong Python như sau:

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(eq=False)
class Node(Generic[T]):
    value: T
    next: Node[T] | None = None


first = Node(10)
second = Node(20)
third = Node(30)

first.next = second
second.next = third

head = first

assert head.value == 10
assert head.next is second
assert head.next.next is third
assert third.next is None
```

Ở đây `Node(10)` tạo một đối tượng, còn `first.next = second` tạo **liên kết tham chiếu**. Câu lệnh đó không sao chép nội dung `second`. Nếu một đối tượng khác cũng giữ tham chiếu tới `second`, cả hai có thể quan sát cùng đối tượng nút.

### Vì sao gọi là “liên kết đơn”?

Mỗi nút chỉ có **một liên kết định hướng tới nút tiếp theo**. Từ `head` ta có thể đi theo chiều:

```text
10 -> 20 -> 30 -> None
```

Nhưng từ nút `30` không có sẵn tham chiếu trở lại nút `20`. Muốn tìm **nút đứng trước** một nút bất kỳ, thông thường cần duyệt từ `head`. Đây là khác biệt quan trọng với **danh sách liên kết đôi**, nơi mỗi nút thường có thêm trường `prev`.

## 2. Head, tail, size và các bất biến biểu diễn

Một đối tượng danh sách có thể lưu:

- **`head`:** tham chiếu tới nút đầu tiên, hoặc `None` nếu rỗng.
- **`tail` (tùy chọn):** tham chiếu tới nút cuối cùng, giúp thêm cuối nhanh hơn.
- **`size` (tùy chọn):** số nút đang thuộc danh sách.

Bất biến cơ bản của danh sách liên kết đơn tuyến tính **không có chu trình**:

| Tình huống | Bất biến bắt buộc |
|---|---|
| Danh sách rỗng | `head is None`; nếu lưu `tail` thì `tail is None`; `size == 0`. |
| Danh sách có một nút | `head is tail`; `head.next is None`; `size == 1`. |
| Danh sách có ít nhất hai nút | `head` và `tail` đều hợp lệ; đi theo `next` từ `head` cuối cùng tới `tail`. |
| Nút cuối | `tail.next is None`, nếu duy trì `tail`. |
| Danh sách tuyến tính | Không có chu trình; mỗi nút có thể tới được bằng cách đi theo `next` từ `head` đúng một lần. |
| Có trường `size` | `size` bằng chính xác số nút có thể duyệt từ `head` tới trước `None`. |

Với danh sách chỉ lưu `head`, `tail` và `size` **không bắt buộc** tồn tại. Nhưng nếu đã lưu thêm hai trường này, **mọi thao tác thay đổi danh sách phải cập nhật chúng nhất quán**. Một `tail` cũ sau khi xóa nút cuối có thể làm cho lần `append` kế tiếp sửa một nút không còn thuộc danh sách.

### Hai trạng thái biên

```text
Rỗng:
head = None
tail = None
size = 0

Một nút:
head ----+
         |
         v
      [ 42 | None ] <---- tail
size = 1
```

Nhiều lỗi phát sinh khi mã chỉ đúng với danh sách có từ hai nút trở lên. Vì thế, cần kiểm tra riêng **rỗng**, **một nút**, và **nhiều nút**.

## 3. Duyệt danh sách: đi theo từng liên kết

Để duyệt tất cả phần tử, bắt đầu từ `head` và liên tục theo `next`:

```python
def values_from(head: Node[int] | None) -> list[int]:
    result: list[int] = []
    current = head

    while current is not None:
        result.append(current.value)
        current = current.next

    return result


assert values_from(head) == [10, 20, 30]
```

Với `n` nút, vòng lặp chạy **n lần**, nên thời gian là **Θ(n)**. Hàm trên tạo danh sách `result` mới có `n` phần tử, vì vậy dùng **Θ(n) bộ nhớ cho đầu ra**. Nếu chỉ **in**, **đếm** hoặc xử lý từng nút mà không lưu kết quả, việc duyệt bằng biến `current` cần **Θ(1) bộ nhớ phụ trợ**.

### Truy cập theo chỉ số khác mảng

Muốn lấy nút tại vị trí `i` (đánh số từ 0), phải theo `next` đúng `i` bước từ `head`, trừ khi có chỉ mục phụ:

```python
def node_at(head: Node[int] | None, index: int) -> Node[int]:
    if index < 0:
        raise IndexError("negative index")

    current = head
    for _ in range(index):
        if current is None:
            raise IndexError("index out of range")
        current = current.next

    if current is None:
        raise IndexError("index out of range")
    return current


assert node_at(head, 0).value == 10
assert node_at(head, 2).value == 30
```

Thời gian để tìm nút thứ `i` là **O(i+1)**, trong trường hợp xấu nhất **O(n)**. Lưu `tail` chỉ giúp truy cập **nút cuối**, không giúp lấy nút giữa theo chỉ số trong O(1).

Khi so với mảng động, sự đánh đổi là rõ ràng: mảng hỗ trợ `a[i]` O(1), nhưng chèn/xóa giữa thường phải dịch đuôi O(n); danh sách liên kết không phải dịch phần tử, nhưng trước tiên có thể mất O(n) để đi tới vị trí cần thao tác.

## 4. Chèn vào đầu danh sách

Để chèn giá trị `5` vào danh sách `10 → 20 → 30`:

1. Tạo nút mới mang giá trị `5`.
2. Cho `new.next` trỏ tới `head` hiện tại.
3. Cập nhật `head = new`.

```text
Trước:
head -> [10] -> [20] -> [30] -> None

Bước 1 và 2:
new -> [ 5 ] ------------+
                         |
head ------------------> [10] -> [20] -> [30] -> None

Bước 3:
head -> [ 5 ] -> [10] -> [20] -> [30] -> None
```

Mã đơn giản:

```python
new = Node(5, head)
head = new

assert values_from(head) == [5, 10, 20, 30]
```

**Bất biến quan trọng:** trước khi thay `head`, `new.next` phải giữ liên kết tới nút đầu cũ. Nếu viết `head = new` rồi mới tìm cách nối phần còn lại mà không giữ tham chiếu cũ, ta có nguy cơ làm mất đường đi tới các nút cũ.

Nếu danh sách rỗng, `new.next` nhận `None`; lúc này cả `head` và `tail` (nếu có) phải cùng trỏ tới nút mới.

**Độ phức tạp:** chèn đầu có **O(1) thời gian và O(1) bộ nhớ mới cho một nút**, không phụ thuộc số nút `n`. Không có thao tác dịch chuyển `n` phần tử như chèn đầu mảng.

## 5. Chèn sau một nút đã biết

Giả sử đang có `10 → 20 → 30` và **đã giữ tham chiếu tới nút chứa 20**. Muốn chèn `25` ngay sau nó, phải nối nút mới với phần đuôi trước, rồi mới nối nút trước với nút mới:

```text
Trước:   [10] -> [20] ------------> [30] -> None
                    ^
                    p

Bước 1: new = [25], new.next = p.next
Bước 2: p.next = new

Sau:     [10] -> [20] -> [25] -> [30] -> None
```

```python
# Tạo danh sách riêng để minh họa.
a = Node(10)
b = Node(20)
c = Node(30)
a.next = b
b.next = c

new_node = Node(25)
new_node.next = b.next
b.next = new_node

assert values_from(a) == [10, 20, 25, 30]
```

**Thứ tự gán liên kết:** nếu viết `b.next = new_node` **trước** khi đặt `new_node.next = b.next` thì `b.next` đã thay đổi; giá trị cũ chứa nút `30` có thể không còn được giữ trong quá trình nối nếu không có một biến khác lưu nó. Vòng liên kết sai hoặc mất phần đuôi là lỗi rất thường gặp.

Khi **đã có tham chiếu hợp lệ tới nút `p` thuộc danh sách**, thao tác chèn sau `p` có chi phí **O(1)**. Nhưng nếu người dùng chỉ biết “chèn sau giá trị 20” hoặc “chèn ở chỉ số 2” mà chưa có `p`, việc **tìm `p`** có thể mất **O(n)**. Khi giữ `tail`, nếu `p` chính là nút cuối cũ thì phải cập nhật `tail = new_node`.

### Chèn trước một nút thì sao?

Trong danh sách liên kết đơn, nút chỉ giữ `next`; muốn chèn **trước** nút `p`, ta thường cần nút đứng trước `p` để thay `previous.next`. Nếu chỉ có tham chiếu tới `p` mà không biết nút trước, ta thường phải duyệt từ `head`. Vì thế, “chèn liên kết O(1)” luôn phải đi kèm điều kiện **đã có vị trí nối phù hợp**.

## 6. Xóa đầu và xóa sau một nút

### Xóa nút đầu

Với danh sách không rỗng:

1. Lưu nút đầu hiện tại vào `old_head`.
2. Chuyển `head` tới `old_head.next`.
3. Nếu danh sách trở thành rỗng, đặt `tail = None`.
4. Nếu cần, ngắt `old_head.next` để tách nút đã loại khỏi chuỗi.

```python
old_head = head
if old_head is None:
    raise IndexError("empty list")

head = old_head.next
old_head.next = None

assert values_from(head) == [10, 20, 30]
```

Đoạn mã dùng trạng thái `head` sau ví dụ chèn `5` ở mục 4; vì vậy xóa đầu trả danh sách lại thành `10 → 20 → 30`.

**Độ phức tạp:** O(1) thời gian; chỉ thay vài tham chiếu. Lưu ý số nút được **giải phóng thực sự** và thời điểm thu hồi bộ nhớ phụ thuộc vào ngôn ngữ/runtime cũng như các tham chiếu khác còn giữ nút đã xóa.

### Xóa nút ngay sau một nút đã biết

Giả sử đã có tham chiếu `p` tới nút chứa `20` trong `10 → 20 → 25 → 30`, và cần xóa nút `25`:

```text
Trước:   [10] -> [20] -> [25] -> [30] -> None
                    p      doomed

Sau:     [10] -> [20] --------> [30] -> None
```

```python
a = Node(10)
p = Node(20)
doomed = Node(25)
last = Node(30)

a.next = p
p.next = doomed
doomed.next = last

removed = p.next
if removed is None:
    raise IndexError("no node after p")

p.next = removed.next
removed.next = None  # Tách nút khỏi chuỗi đang đi từ a.

assert values_from(a) == [10, 20, 30]
assert removed.value == 25
```

Chỉ cần một số phép gán nên **O(1)** nếu biết `p`. Nếu nút bị xóa là `tail`, phải đặt `tail = p`. Nếu chỉ biết nút cần xóa mà không biết **nút trước nó**, danh sách đơn nói chung cần duyệt từ đầu để tìm nút trước, mất O(n).

**Điều kiện đầu vào:** thao tác `remove_after(p)` chỉ hợp lệ khi `p` thực sự thuộc danh sách và `p.next` khác `None`. Một tham chiếu trỏ tới nút của danh sách khác có thể làm hỏng cấu trúc nếu API không kiểm soát quyền sở hữu nút.

## 7. Cài đặt hoàn chỉnh: danh sách đơn có head, tail và size

Ví dụ dưới đây dùng Python 3.10+, cài đặt các thao tác cơ bản và giữ đủ ba bất biến `head`, `tail`, `size`. Để minh họa thao tác O(1) sau nút đã biết, lớp cho phép tìm/nhận tham chiếu tới nút. Trong mã sản phẩm, nên **đóng gói nút nội bộ**, hoặc có cơ chế xác thực nút thuộc danh sách, để người dùng không tùy ý sửa `next`.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(eq=False)
class _Node(Generic[T]):
    value: T
    next: _Node[T] | None = None


class SinglyLinkedList(Generic[T]):
    def __init__(self) -> None:
        self._head: _Node[T] | None = None
        self._tail: _Node[T] | None = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def prepend(self, value: T) -> None:
        new = _Node(value, self._head)
        if self._head is None:
            self._tail = new
        self._head = new
        self._size += 1

    def append(self, value: T) -> None:
        new = _Node(value)
        if self._tail is None:
            self._head = new
        else:
            self._tail.next = new
        self._tail = new
        self._size += 1

    def pop_front(self) -> T:
        first = self._head
        if first is None:
            raise IndexError("pop from empty list")

        self._head = first.next
        if self._head is None:
            self._tail = None
        self._size -= 1
        first.next = None
        return first.value

    def find_node(self, value: T) -> _Node[T] | None:
        current = self._head
        while current is not None:
            if current.value == value:
                return current
            current = current.next
        return None

    def insert_after(self, node: _Node[T], value: T) -> None:
        # Tiền điều kiện: node thực sự thuộc chính danh sách này.
        new = _Node(value, node.next)
        node.next = new
        if self._tail is node:
            self._tail = new
        self._size += 1

    def remove_after(self, node: _Node[T]) -> T:
        # Tiền điều kiện: node thực sự thuộc chính danh sách này.
        removed = node.next
        if removed is None:
            raise IndexError("no node after the given node")
        node.next = removed.next
        if self._tail is removed:
            self._tail = node
        self._size -= 1
        removed.next = None
        return removed.value

    def to_list(self) -> list[T]:
        result: list[T] = []
        current = self._head
        while current is not None:
            result.append(current.value)
            current = current.next
        return result


lst = SinglyLinkedList[str]()
assert len(lst) == 0

lst.append("B")
lst.prepend("A")
lst.append("D")
assert lst.to_list() == ["A", "B", "D"]

b = lst.find_node("B")
assert b is not None
lst.insert_after(b, "C")
assert lst.to_list() == ["A", "B", "C", "D"]

assert lst.remove_after(b) == "C"
assert lst.pop_front() == "A"
assert lst.to_list() == ["B", "D"]
assert len(lst) == 2

assert lst.pop_front() == "B"
assert lst.pop_front() == "D"
assert len(lst) == 0
assert lst.to_list() == []
```

Các phương thức `insert_after` và `remove_after` cố ý có **tiền điều kiện** rằng nút được truyền vào thuộc danh sách. Ví dụ không kiểm tra thành viên trong mỗi lệnh vì quét xác thực sẽ thêm O(n) thời gian. Khi phát triển API công khai, có thể chọn một trong hai thiết kế: **ẩn toàn bộ nút** và cho phép chèn/xóa qua chỉ số hoặc iterator có quy tắc chặt, hoặc quản lý handle/ownership để bảo đảm tính hợp lệ.

### Kiểm tra bất biến sau từng thao tác

Với lớp trên, một phép kiểm tra toàn bộ để dùng khi thử nghiệm có thể:

1. Nếu `_size == 0`, xác nhận `_head is None` và `_tail is None`.
2. Nếu `_size > 0`, xác nhận `_head` và `_tail` đều khác `None`.
3. Duyệt từ `_head`, đếm số nút, kiểm tra không có chu trình.
4. Xác nhận nút cuối đi tới `None` chính là `_tail`, `_tail.next is None` và số đếm bằng `_size`.

Phép kiểm tra đầy đủ mất **O(n)** thời gian và có thể dùng bảng đánh dấu O(n) bộ nhớ nếu cần phát hiện chu trình dễ hiểu. Không nên gọi phép kiểm tra toàn bộ này **trong mỗi thao tác O(1)** nếu muốn giữ nguyên bảo đảm hiệu năng của thao tác đó; có thể bật khi debug hoặc trong các bộ kiểm thử phù hợp.

## 8. Bảng độ phức tạp: cần biết nút nào trước khi thao tác

Giả sử danh sách có `n` nút, mỗi phép gán tham chiếu và so sánh phần tử kích thước cố định tính là O(1). Với các phép tìm theo giá trị, nếu phép so sánh có chi phí riêng, cần tính thêm.

| Thao tác | Chỉ lưu `head` | Lưu `head` và `tail` | Điều kiện / giải thích |
|---|---:|---:|---|
| Kiểm tra rỗng | O(1) | O(1) | `head is None`. |
| Lấy giá trị đầu | O(1) | O(1) | Nếu danh sách không rỗng. |
| Thêm đầu | O(1) | O(1) | Tạo nút mới và đổi `head`. |
| Xóa đầu | O(1) | O(1) | Đổi `head`; cập nhật `tail` nếu rỗng. |
| Thêm cuối | O(n) | **O(1)** | Có `tail` thì nối trực tiếp vào nút cuối. |
| Đọc giá trị cuối | O(n) | **O(1)** | Có `tail` thì truy cập trực tiếp. |
| Xóa cuối | O(n) | O(n) | Cần tìm **nút đứng trước tail** trong danh sách đơn. |
| Chèn sau nút đã biết | O(1) | O(1) | Nút đã biết phải thuộc danh sách; cập nhật tail nếu cần. |
| Xóa ngay sau nút đã biết | O(1) | O(1) | Nút trước đã biết, có nút kế; cập nhật tail nếu cần. |
| Tìm theo giá trị | O(n) | O(n) | Phải duyệt tuần tự trong trường hợp xấu nhất. |
| Lấy phần tử thứ `i` | O(i+1), tối đa O(n) | O(i+1), tối đa O(n) | Không có phép tính địa chỉ trực tiếp theo chỉ số. |
| Duyệt toàn bộ | Θ(n) | Θ(n) | Mỗi nút được xét một lần. |
| Lấy `len` | O(n) nếu không lưu `size` | O(n) nếu không lưu `size` | Nếu duy trì thêm `size`, truy cập số đếm là O(1). |

**Bộ nhớ:** mỗi nút lưu dữ liệu hoặc tham chiếu giá trị **và thêm một liên kết `next`**. Danh sách `n` nút cần **Θ(n)** bộ nhớ để giữ nút và liên kết, chưa kể dữ liệu mà giá trị trỏ tới. Một lần chèn cấp thêm một nút O(1); duyệt bằng một biến hiện tại dùng O(1) bộ nhớ phụ trợ. Nếu chuyển cả danh sách thành mảng mới, kết quả cần Θ(n) bộ nhớ.

Việc cấp phát từng nút riêng biệt có thể gây **phân mảnh** và kém tính cục bộ của CPU cache hơn mảng lưu phần tử liên tiếp. Vì vậy, dù chèn sau nút đã biết chỉ O(1), **thời gian thực tế** chưa chắc luôn nhanh hơn phương án dùng mảng.

## 9. Liên kết là tham chiếu: cẩn thận khi chia sẻ hoặc tách nút

### Hai biến cùng trỏ tới một nút

```python
shared = Node("X")
alias = shared

alias.value = "Y"
assert shared.value == "Y"
assert alias is shared
```

`alias = shared` không tạo bản sao nút. Điều này giúp kết nối các nút rẻ, nhưng có nghĩa việc sửa `value` hay `next` qua một tham chiếu có thể làm thay đổi cấu trúc mà tham chiếu khác quan sát được.

### Hai danh sách chia sẻ cùng một phần đuôi

```text
A_head -> [A] --+
                +--> [X] --> [Y] --> None
B_head -> [B] --+
```

Nếu các nút `X` và `Y` có thể thay đổi, sửa `X.next` qua một danh sách ảnh hưởng đường đi của danh sách kia. Với **cấu trúc bất biến**, chia sẻ phần đuôi có thể tiết kiệm bộ nhớ; các thao tác cập nhật nên tạo nút mới thay vì sửa nút chung. Trường hợp chia sẻ nút mutable giữa nhiều danh sách còn khiến việc xác định **quyền sở hữu nút** khó khăn.

Đối với lớp `SinglyLinkedList` mutable ở mục 7, không nên cho cùng một nút tham gia nhiều danh sách rồi sử dụng các hàm chèn/xóa thông thường, vì mỗi danh sách sẽ giữ những trường `_tail`/`_size` riêng có thể không còn nhất quán.

### Tách nút và thu hồi bộ nhớ

Khi xóa nút `p`, việc đổi liên kết để không còn đường đi từ `head` tới `p` chỉ **tách nút khỏi danh sách**. Nếu mã bên ngoài còn giữ tham chiếu tới `p`, đối tượng nút vẫn có thể tồn tại. Trong môi trường cần quản lý bộ nhớ thủ công, phải bảo đảm giải phóng đúng lúc và không dùng tham chiếu đã bị giải phóng; trong môi trường có bộ thu gom rác, thời điểm thu hồi thực tế tùy runtime.

## 10. Chu trình: lỗi phá bất biến danh sách đơn tuyến tính

Danh sách đơn tuyến tính đúng kết thúc bằng `None`. Nếu một nút vô tình trỏ lại nút trước đó, ta có **chu trình**:

```text
head -> [10] -> [20] -> [30]
                ^        |
                +--------+
```

Một vòng lặp kiểu `while current is not None` sẽ **không kết thúc** nếu chạy trên danh sách có chu trình. Vì vậy, khi dữ liệu nút có thể bị chỉnh sửa từ nhiều nơi hoặc nhận từ nguồn không đáng tin, có thể cần kiểm tra chu trình.

### Thuật toán hai con trỏ nhanh/chậm (Floyd)

Dùng `slow` đi một liên kết mỗi lần, `fast` đi hai liên kết mỗi lần:

```python
def has_cycle(head: Node[int] | None) -> bool:
    slow = head
    fast = head

    while fast is not None and fast.next is not None:
        assert slow is not None
        slow = slow.next
        fast = fast.next.next
        if slow is fast:
            return True

    return False


a = Node(10)
b = Node(20)
c = Node(30)
a.next = b
b.next = c

assert not has_cycle(a)

c.next = b
assert has_cycle(a)
c.next = None  # Phục hồi danh sách tuyến tính.
```

Nếu có chu trình, hai con trỏ cuối cùng gặp nhau; nếu không, con trỏ nhanh sẽ gặp `None`. Thuật toán dùng **O(n) thời gian** và **O(1) bộ nhớ phụ trợ**, trong đó `n` là số nút khác nhau có thể đến được từ `head`. Phải so **identity** (`is` trong Python) vì hai nút khác nhau có thể chứa giá trị bằng nhau; kiểm tra `slow.value == fast.value` không phát hiện chu trình đúng.

**Không nhầm với danh sách liên kết vòng** (*circular linked list*): đó là một kiểu cấu trúc **cố ý** có vòng nối. Nếu chọn biểu diễn vòng, bất biến và điều kiện dừng khi duyệt phải được thiết kế khác, thay vì chờ `None`.

## 11. Khi nào dùng danh sách liên kết đơn?

| Nhu cầu | Mảng động | Danh sách liên kết đơn |
|---|---|---|
| Truy cập phần tử thứ `i` thường xuyên | **Tốt:** O(1) | **Bất lợi:** O(n) trường hợp xấu nhất. |
| Duyệt tuần tự nhiều lần | Thường có tính cục bộ bộ nhớ tốt | O(n), nhưng phải lần theo các liên kết có thể rải rác trong bộ nhớ. |
| Thêm/xóa đầu rất thường xuyên | Chèn/xóa đầu giữ thứ tự thường O(n) | **Tốt:** O(1) với `head`. |
| Thêm cuối thường xuyên | O(1) khấu hao | O(1) nếu duy trì `tail`. |
| Chèn/xóa ngay sau nút đã biết | Mảng thường phải dịch các phần tử phía sau | **Tốt:** O(1) khi đã có tham chiếu nút hợp lệ. |
| Tìm nút theo chỉ số rồi chèn | O(n) để dời phần tử khi chèn giữa | O(n) để tìm vị trí, O(1) để nối nút. |
| Tiết kiệm bộ nhớ trên mỗi phần tử | Ít overhead nếu lưu liên tiếp | Mỗi nút có thêm `next`, metadata và chi phí cấp phát. |
| Dùng làm Stack | `append`/`pop` cuối phù hợp | `prepend`/`pop_front` đều O(1). |
| Dùng làm Queue FIFO | Cần mảng vòng/deque để tránh dịch đầu | `append` với tail và `pop_front` với head đều O(1). |

**Ví dụ áp dụng:** danh sách liên kết đơn có thể dùng cho **Stack** (đỉnh ở đầu), **Queue** (có cả head và tail), danh sách mục có nút được giữ qua iterator/handle, hoặc **chaining** trong một số cách cài đặt bảng băm xử lý va chạm. Nhưng trong nhiều ứng dụng thực tế, mảng động hoặc deque của thư viện chuẩn thường thuận tiện và có hiệu năng tốt hơn nhờ quản lý bộ nhớ, cache và API đã tối ưu.

Không nên chọn danh sách liên kết chỉ vì nghe rằng “chèn/xóa là O(1)”. Câu hỏi đầu tiên là: **đã có tham chiếu tới nút hoặc nút trước cần thay đổi chưa?** Nếu phải tìm vị trí mỗi lần, cả thao tác có thể là O(n).

## 12. Những lỗi thường gặp

1. **Làm mất nút đầu cũ:** gán `head = new` trước khi lưu liên kết của nút mới tới head cũ.
2. **Chèn sai thứ tự:** gán `previous.next = new` rồi mới đọc `previous.next` để nối phần đuôi, tạo liên kết sai.
3. **Quên cập nhật tail:** chèn sau tail hoặc xóa nút cuối nhưng vẫn giữ tail cũ.
4. **Sai trường hợp một nút:** xóa head cuối cùng nhưng không đặt tail thành `None`.
5. **Không giảm/tăng size:** các phép nối thành công nhưng `len` báo sai.
6. **Dùng nút không thuộc danh sách:** chèn/xóa sau một nút của danh sách khác khiến head/tail/size không nhất quán.
7. **Nhầm nút và giá trị:** hai nút có `value` bằng nhau vẫn là hai nút riêng; phải so **identity** khi kiểm tra liên kết.
8. **Tạo chu trình vô tình:** `next` trỏ về nút đã thăm, làm duyệt tới `None` bị treo.
9. **Nghĩ tail giúp xóa cuối O(1):** danh sách đơn vẫn không có liên kết ngược để tìm nút trước tail.
10. **Nhầm O(1) khi đã biết nút với O(1) để tìm nút:** truy cập theo chỉ số hoặc giá trị vẫn thường cần O(n).
11. **Đệ quy để duyệt danh sách rất dài:** duyệt đệ quy có thể tốn O(n) ngăn xếp và vượt giới hạn đệ quy; vòng lặp dùng O(1) bộ nhớ phụ trợ.
12. **Cho rằng các nút nằm liên tiếp:** danh sách liên kết không có bảo đảm về bố trí nút liên tiếp trong bộ nhớ như một mảng.

## 13. Bài tập tự kiểm tra

**Câu 1.** Vẽ danh sách `head → 4 → 7 → 9 → None`. Muốn chèn `6` sau nút chứa `4`, phải thay những liên kết nào và theo thứ tự nào?

**Câu 2.** Một danh sách đơn chứa một nút duy nhất. Sau khi gọi `pop_front()`, những trường `head`, `tail`, `size` phải có giá trị gì? Vì sao?

**Câu 3.** Một danh sách có `n` nút, chỉ lưu head. So sánh độ phức tạp của (a) thêm đầu, (b) thêm cuối, (c) lấy phần tử thứ `n-1`.

**Câu 4.** Nếu đã giữ tham chiếu tới nút đứng trước nút cần xóa, chi phí xóa là bao nhiêu? Nếu chỉ biết giá trị của nút cần xóa thì phải tính thêm chi phí gì?

**Câu 5.** Vì sao có tail vẫn thường phải duyệt khi xóa **nút cuối**? Loại danh sách nào có thể giúp biết nút trước tail trực tiếp?

**Câu 6.** Giả sử `a.next = b`, `b.next = c`, `c.next = b`. Có bao nhiêu nút khác nhau có thể đến được từ `a`? Một vòng duyệt `while p is not None` có dừng không?

**Câu 7.** Hai danh sách cùng chia sẻ một nút đuôi `X` có thể thay đổi. Điều gì xảy ra nếu một bên sửa `X.next`? Khi nào chia sẻ phần đuôi có thể an toàn?

**Câu 8.** Với danh sách có head, tail và size, hãy nêu 4 bất biến cần kiểm tra sau khi thêm cuối hoặc xóa đầu.

### Gợi ý đáp án

1. Tạo `new.value = 6`; đặt `new.next` trỏ tới nút `7` cũ; sau đó đặt `node4.next = new`. Kết quả `4 → 6 → 7 → 9`. Cần nối đuôi trước để không mất nút `7`.
2. Cả `head` và `tail` đều là `None`, `size = 0`. Nếu tail vẫn trỏ tới nút cũ, lần thêm cuối kế tiếp có thể nối sai.
3. (a) **O(1)**, (b) **O(n)** vì phải đi tới cuối nếu không giữ tail, (c) **O(n)** vì truy cập theo chỉ số phải lần liên kết từ đầu.
4. Khi có nút trước: **O(1)** để nối bỏ nút kế. Nếu chỉ biết giá trị: **O(n)** trong trường hợp xấu nhất để tìm nút và nút trước, chưa tính chi phí so sánh giá trị phức tạp.
5. Tail chỉ trỏ đến nút cuối, không cho biết nút đứng trước trong danh sách đơn. Danh sách **liên kết đôi** có liên kết `prev` nên có thể truy cập nút trước tail trực tiếp, nếu giữ đúng bất biến.
6. Có **3 nút khác nhau** là `a`, `b`, `c`. Vì `b → c → b` là chu trình, vòng duyệt chờ `None` sẽ không kết thúc.
7. Cả hai đường đi cùng bị ảnh hưởng bởi thay đổi của `X.next`. Chia sẻ an toàn hơn khi các nút chung **bất biến**, hoặc việc sửa được điều phối bằng một giao thức sở hữu/cập nhật rõ ràng.
8. Ví dụ: `0 ≤ size`; size bằng số nút có thể duyệt từ head; `size = 0` khi và chỉ khi head/tail đều `None`; nếu không rỗng thì tail là nút cuối có `tail.next is None`; từ head tới tail không tạo chu trình.

## Ghi nhớ

**Nút** trong danh sách liên kết đơn giữ **giá trị và liên kết `next`**, còn `head` là lối vào toàn bộ danh sách; `tail` và `size` là thông tin bổ sung có thể giúp một số thao tác nhanh hơn nhưng phải được duy trì nhất quán.

- **Duyệt, tìm theo giá trị, truy cập theo chỉ số:** thường O(n).
- **Chèn/xóa đầu:** O(1).
- **Chèn/xóa sau một nút hợp lệ đã biết:** O(1) cho bước nối liên kết.
- **Thêm cuối:** O(1) nếu giữ tail, O(n) nếu phải duyệt từ head.
- **Xóa cuối:** thường O(n) kể cả khi giữ tail vì cần nút trước cuối.

Hãy tách **chi phí tìm đúng vị trí** khỏi **chi phí cập nhật liên kết**, duy trì các bất biến ở trường hợp rỗng/một nút/nhiều nút, và chọn cấu trúc theo thao tác thực sự thường xuyên cùng chi phí thời gian, bộ nhớ.
