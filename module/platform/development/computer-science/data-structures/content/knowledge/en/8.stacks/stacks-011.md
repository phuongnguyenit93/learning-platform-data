# So sánh chi phí và lựa chọn cách biểu diễn ngăn xếp

Trong chương **Ngăn xếp** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, chúng ta đã biết **stack** tổ chức phần tử theo nguyên tắc **vào sau, ra trước (LIFO – Last In, First Out)**. Tuy nhiên, tên gọi “ngăn xếp” mới chỉ mô tả **hành vi cần có**, chưa nói dữ liệu được đặt ở đâu trong bộ nhớ hoặc mỗi lần `push`, `pop` cần làm bao nhiêu công.

Ta có thể hiện thực cùng một stack bằng **mảng có kích thước cố định**, **mảng động**, **danh sách liên kết**, **deque**, hoặc một **danh sách liên kết bất biến bền vững**. Chúng cùng có thể tuân thủ LIFO nhưng khác về số lần cấp phát, bộ nhớ dự phòng, tính cục bộ cache, thời gian chậm nhất của một thao tác và khả năng giữ phiên bản cũ.

Bài học tập trung trả lời ba câu hỏi:

1. Các biểu diễn stack khác nhau ở **chi phí thời gian và bộ nhớ** như thế nào?
2. Những khẳng định “`push` và `pop` là O(1)” dựa trên **giả định gì**?
3. Khi nào nên chọn mỗi biểu diễn dựa trên tải công việc và ràng buộc thực tế, thay vì chỉ nhìn bảng Big-O?

Tư duy phân biệt **đặc tả thao tác, invariant, thời gian và bộ nhớ** còn giúp lựa chọn mảng, danh sách liên kết, queue, bảng băm, cây, heap và đồ thị trong các bài toán khác.

## 1. Stack là kiểu dữ liệu trừu tượng, không phải một cách bố trí bộ nhớ

Một **kiểu dữ liệu trừu tượng** (*abstract data type – ADT*) mô tả thao tác được phép thực hiện và hành vi quan sát được; nó không bắt buộc phải dùng một cấu trúc bộ nhớ cụ thể.

Với stack, những thao tác cơ bản là:

| Thao tác | Đặc tả |
|---|---|
| `push(x)` | Đưa `x` lên **đỉnh** stack. |
| `pop()` | Lấy và loại bỏ phần tử **trên đỉnh**; nếu rỗng thì xử lý *underflow*. |
| `peek()/top()` | Đọc phần tử trên đỉnh mà **không loại bỏ**. |
| `is_empty()` | Kiểm tra stack có phần tử hay không. |
| `size()` | Trả về số phần tử đang chứa; có thể được lưu sẵn để đọc O(1). |

Ví dụ bắt đầu với stack rỗng, gọi `push(10)`, `push(20)`, `push(30)`:

```text
          Đỉnh (top)
               │
               ▼
             ┌────┐
             │ 30 │  ← pop() lấy 30 trước
             ├────┤
             │ 20 │
             ├────┤
             │ 10 │
             └────┘
              đáy

pop() → 30, sau đó đỉnh là 20.
```

**Invariant LIFO:** nếu hai phần tử `a` và `b` được đẩy lên theo thứ tự `a` trước `b`, và chưa phần tử nào bị loại bỏ, thì `b` phải được lấy ra trước `a`. Stack không có hợp đồng chuẩn cho việc chèn/xóa tùy ý ở giữa hoặc tìm phần tử theo chỉ số.

### 1.1. Bất biến logic và bất biến biểu diễn

Cần phân biệt:

- **Bất biến logic:** các thao tác `push`, `pop`, `peek` quan sát đúng LIFO.
- **Bất biến biểu diễn:** những trường và tham chiếu nội bộ luôn nhất quán, tùy cách cài đặt.

Ví dụ:

```text
Mảng:
    0 <= size <= capacity
    Các ô [0, size) chứa phần tử logic.
    top là ô size - 1 nếu size > 0.

Danh sách liên kết đơn:
    top_node = None khi stack rỗng.
    top_node.next dẫn đến nút ngay dưới đỉnh.
    Đi theo next tới None sẽ duyệt toàn bộ stack.
    Nếu duy trì size, số nút tới được phải bằng size.
```

Một chương trình có thể giữ đúng dữ liệu trong bộ nhớ nhưng làm sai LIFO, chẳng hạn thêm cuối mảng mà lại lấy phần tử ở đầu. Ngược lại, một thuật toán cho đúng một vài kết quả thử vẫn có thể vi phạm bất biến nội bộ và gây lỗi về sau.

### 1.2. Lỗi dưới đáy và giới hạn trên đỉnh

**Underflow:** gọi `pop` hoặc `peek` khi stack rỗng. API phải xác định cách xử lý: ném ngoại lệ, trả về một trạng thái lỗi, hoặc yêu cầu người gọi kiểm tra `is_empty`. Không nên âm thầm trả về `None` nếu `None` cũng là giá trị hợp lệ, trừ khi hợp đồng có cách phân biệt rõ.

**Overflow:** thử `push` khi stack cố định đã đầy. Một stack dung lượng cố định có thể từ chối thao tác, trả mã lỗi hoặc ném ngoại lệ. Stack dùng bộ nhớ động cũng có thể thất bại khi không còn bộ nhớ; “không giới hạn sẵn” không có nghĩa là vô hạn.

## 2. Những loại chi phí cần so sánh

Một phép so sánh đúng phải chỉ rõ:

- **Chi phí một thao tác:** `push`, `pop`, `peek`, `is_empty`.
- **Chi phí của cả chuỗi:** ví dụ thực hiện `n` lần `push` liên tiếp rồi `n` lần `pop`.
- **Trường hợp xấu nhất (worst-case):** một lần thao tác chậm nhất có thể phát sinh bao nhiêu công.
- **Chi phí khấu hao (amortized):** tổng chi phí một chuỗi hợp lệ chia trên số thao tác; **không phải** kỳ vọng xác suất.
- **Bộ nhớ hiện hành và bộ nhớ đỉnh:** số phần tử, số nút, ô dự phòng, buffer tạm khi tăng dung lượng.
- **Chi phí môi trường thực thi:** cache, allocator, bộ thu gom rác, cơ chế đồng bộ, cách lưu giá trị hoặc tham chiếu.

Các ký hiệu sử dụng trong bài:

| Ký hiệu | Ý nghĩa |
|---|---|
| `n` | Số phần tử hiện có hoặc số thao tác trong ngữ cảnh được nêu. |
| `K` | Sức chứa tối đa đã định trước của stack cố định. |
| `capacity` | Số ô hiện tại trong buffer của stack dựa trên mảng động. |
| `H` | Độ sâu stack lớn nhất trong suốt một lần chạy (*high-water mark*). |
| `S` | Kích thước dữ liệu của một phần tử, không tính overhead cấu trúc. |

**Giả định khi trình bày Big-O:** truy cập/gán một ô mảng, đọc/ghi một tham chiếu và so sánh trạng thái rỗng có O(1) trên mô hình RAM. Chi phí allocator được nói riêng; một lần cấp phát thực tế không có bảo đảm thời gian hằng số trên mọi runtime.

## 3. Biểu diễn thứ nhất: stack dùng mảng cố định

Khi biết giới hạn tối đa `K`, ta có thể cấp phát buffer đủ `K` ô ngay từ đầu. Hai đại lượng cần giữ:

- `size`: số phần tử đang có.
- `capacity = K`: số ô có thể chứa.

Đỉnh nằm tại chỉ số `size - 1` nếu `size > 0`:

```text
size=3, capacity=6

             đáy         đỉnh
              │            │
              ▼            ▼
Buffer:     [ 7 | 4 | 9 | - | - | - ]
Chỉ số:       0   1   2   3   4   5

push(5):
Buffer:     [ 7 | 4 | 9 | 5 | - | - ]
size=4, top=5

pop() → 5:
Buffer logic: [ 7 | 4 | 9 | - | - | - ]
size=3, top=9
```

### 3.1. Thuật toán và bất biến

```text
push(x):
    nếu size == capacity: báo overflow
    buffer[size] = x
    size += 1

pop():
    nếu size == 0: báo underflow
    size -= 1
    x = buffer[size]
    xóa tham chiếu ở ô vừa bỏ nếu cần
    trả x

peek():
    nếu size == 0: báo underflow
    trả buffer[size - 1]
```

Vì chỉ cập nhật một vài ô và biến metadata, **`push`, `pop`, `peek` và `is_empty` đều O(1) trong trường hợp xấu nhất của mô hình thao tác cấu trúc**. Không có bước sao chép toàn bộ phần tử chỉ vì stack tăng thêm một giá trị.

### 3.2. Ví dụ Python: stack có dung lượng giới hạn

Dùng `list` có sẵn `K` ô để minh họa một stack có sức chứa cố định. Đây là **mô hình ở mức Python**; nó không giống mảng C chứa trực tiếp `K` giá trị ở các địa chỉ cố định.

```python
class FixedStack:
    def __init__(self, capacity: int):
        if capacity < 0:
            raise ValueError("capacity phải không âm")
        self._buffer = [None] * capacity
        self._size = 0

    def push(self, value):
        if self._size == len(self._buffer):
            raise OverflowError("Ngăn xếp đã đầy")
        self._buffer[self._size] = value
        self._size += 1

    def pop(self):
        if self._size == 0:
            raise IndexError("pop từ ngăn xếp rỗng")
        self._size -= 1
        value = self._buffer[self._size]
        self._buffer[self._size] = None  # Nhả tham chiếu khỏi ô đã bỏ.
        return value

    def peek(self):
        if self._size == 0:
            raise IndexError("peek từ ngăn xếp rỗng")
        return self._buffer[self._size - 1]

    def __len__(self):
        return self._size


stack = FixedStack(3)
stack.push("A")
stack.push("B")
assert stack.peek() == "B"
assert stack.pop() == "B"
assert stack.pop() == "A"
assert len(stack) == 0

stack.push("X")
stack.push("Y")
stack.push("Z")

try:
    stack.push("OVERFLOW")
except OverflowError:
    print("Đã chạm giới hạn dung lượng")
```

Lợi ích của việc gán `None` vào ô vừa `pop` là không giữ tham chiếu dư tới object đã rời stack. Giá trị `None` **vẫn có thể được `push` hợp lệ**, vì trạng thái rỗng/đầy được xác định bằng `_size` chứ không phải bằng giá trị trong ô.

### 3.3. Độ phức tạp và đánh đổi

- **Khởi tạo:** trong mã Python dùng `[None] * K`, tạo `K` ô mất O(K) thời gian và bộ nhớ; cài đặt mảng ở ngôn ngữ khác có thể có chi phí khởi tạo khác.
- **`push/pop/peek`:** O(1) thao tác cấu trúc; không cần cấp phát buffer khi thao tác bình thường.
- **Bộ nhớ đã dành:** O(K), kể cả khi chỉ chứa vài phần tử.
- **Giới hạn:** `push` thứ `K+1` phải thất bại hoặc kích hoạt chính sách khác do ứng dụng quy định.

**Khi phù hợp:** hệ thống nhúng, bộ phân tích có giới hạn độ sâu rõ ràng, vùng nhớ phải được dự toán trước, hoặc đường thực thi quan trọng không muốn gặp độ trễ cấp phát lại. Đổi lại, phải tính giới hạn `K` và chính sách overflow theo yêu cầu nghiệp vụ.

## 4. Biểu diễn thứ hai: stack dùng mảng động

Khi chưa biết `H`, một **mảng động** có thể tăng capacity lúc cần. Ta đặt đỉnh tại **cuối dãy**, dùng thao tác tương đương `append` để `push` và `pop` cuối để lấy đỉnh.

```python
stack = []
stack.append(10)    # push(10)
stack.append(20)    # push(20)
stack.append(30)    # push(30)

print(stack[-1])    # peek() → 30
print(stack.pop())  # pop()  → 30
print(stack.pop())  # pop()  → 20
print(stack)        # [10]
```

Trong Python, `list` là **mảng động**, không phải danh sách liên kết. `append` ở cuối thường có O(1) **khấu hao**; `pop()` cuối cũng phù hợp với thao tác stack. Không dùng `pop(0)` để thực hiện `pop` của stack này: nó lấy phần tử **đáy**, đồng thời có thể dịch phần còn lại O(n), khiến mô hình thao tác khác hẳn.

### 4.1. Vì sao `push` có thể mất O(n) trong một lần?

Giả sử buffer có `size=capacity=4`:

```text
Buffer cũ: [ A | B | C | D ]
                                 push(E)
                                    │
                                    ▼
Buffer mới: [ A | B | C | D | E | - | - | - ]
```

Nếu phải cấp phát vùng mới và sao chép bốn ô cũ, chính lần `push(E)` có chi phí O(n) với `n` là số phần tử cũ. Các lần `push` khác khi vẫn còn ô dự phòng chỉ cần ghi vào vị trí `size` và tăng biến đếm: O(1).

Vì vậy không được nói **“mọi lần `push` trên mảng động đều O(1) trường hợp xấu nhất”**. Kết luận đúng là O(1) **khấu hao** dưới chiến lược tăng dung lượng phù hợp.

### 4.2. Chứng minh O(1) khấu hao khi tăng capacity gấp đôi

Giả sử bắt đầu từ buffer rỗng, khi đầy tăng capacity `1, 2, 4, 8, ...`. Để thêm `n` phần tử, các lần phải chép dữ liệu cũ xảy ra ở những sức chứa:

```text
1, 2, 4, 8, 16, ..., lũy thừa của 2 nhỏ hơn n
```

Tổng số ô cũ phải chép nhỏ hơn `2n`:

\[
C(n)=1+2+4+\cdots<2n.
\]

Cộng với `n` lần ghi phần tử mới, tổng công là O(n), nên:

\[
\text{Chi phí khấu hao mỗi push}
=\frac{O(n)}{n}=O(1).
\]

Kết quả **không dựa trên dữ liệu ngẫu nhiên**. Nó dựa trên cách sắp xếp các lần mở rộng trong cả một chuỗi thao tác. Một lần mở rộng vẫn có thể sao chép nhiều phần tử, nhưng các lần mở rộng lớn đủ thưa để tổng chi phí giữ tuyến tính.

### 4.3. Vì sao tăng từng đơn vị là thiết kế kém?

Nếu mỗi lần đầy chỉ thêm một ô rồi buộc cấp phát lại và sao chép toàn bộ, các lần `push` liên tiếp từ rỗng sẽ chuyển:

\[
0+1+2+\cdots+(n-1)=\frac{n(n-1)}2=\Theta(n^2)
\]

phần tử cũ. Chi phí khấu hao là Θ(n) mỗi lần `push`, không phải O(1).

**Điều kiện:** đây là mô hình phải chuyển buffer khi tăng capacity. Một allocator cụ thể có thể đôi lúc mở rộng tại chỗ, nhưng không nên dựa vào tình huống tối ưu ngoài hợp đồng để khẳng định thuật toán có O(1) khấu hao.

### 4.4. `pop` và chính sách co buffer

`pop` cuối về mặt logic chỉ cần giảm `size` và trả phần tử cuối: O(1). Nhưng có cài đặt quyết định **thu nhỏ buffer** khi phần lớn dung lượng không dùng. Nếu việc co lại đòi hỏi cấp phát/chép `n` phần tử còn sống, **một lần `pop` cũng có thể mất O(n)**.

Một chính sách co dung lượng quá nóng vội, ví dụ vừa giảm từ `2K` xuống `K` khi `size=K` rồi tăng lại ngay khi thêm phần tử mới, có thể gây **dao động mở rộng/co lại liên tiếp**. Vì vậy, thiết kế thường dùng **hysteresis**: chẳng hạn chỉ co khi `size` giảm tới khoảng một phần tư capacity, rồi co còn một nửa, để tránh các lần chép O(n) xuất hiện sát nhau.

Với chính sách tăng và giảm có ngưỡng cách nhau thích hợp, cả `push` và `pop` có thể có **O(1) khấu hao**. Nếu không có thông tin về chính sách co của một container cụ thể, không nên đưa ra bảo đảm worst-case cho mọi lần `pop`.

### 4.5. Bộ nhớ của mảng động

Mảng động giữ `capacity >= size`. Dưới chính sách tăng gấp đôi, sau khi có `n>0` phần tử và chưa xét những trường hợp chủ ý giữ dung lượng lớn sau nhiều lần `pop`, capacity thường nhỏ hơn khoảng `2n` nếu chỉ thực hiện các lần thêm từ rỗng.

Tuy nhiên, nếu đã từng có `H` phần tử rồi liên tục `pop` mà **không co buffer**, mảng vẫn có thể giữ bộ đệm O(H) dù `size` hiện chỉ còn rất nhỏ. Khi cấp phát lại, buffer cũ và mới có thể cùng tồn tại tạm thời, làm tăng **bộ nhớ đỉnh**.

**Khi phù hợp:** phần lớn bài toán ứng dụng cần stack tăng linh hoạt, thao tác liên tục trên đỉnh, và có thể chấp nhận một số lần mở rộng chậm hơn thông thường.

## 5. Biểu diễn thứ ba: stack dùng danh sách liên kết đơn

Một stack chỉ sử dụng đầu danh sách liên kết đơn là đủ: `top_node` trỏ đến phần tử trên cùng; `next` của nút này trỏ xuống phần tử ngay bên dưới.

```text
top_node
    │
    ▼
[30 | next] ───► [20 | next] ───► [10 | None]
     ▲
    đỉnh
```

### 5.1. Thao tác đổi liên kết

```text
push(x):
    new_node = Node(value=x, next=top_node)
    top_node = new_node
    size += 1

pop():
    nếu top_node == None: báo underflow
    result = top_node.value
    top_node = top_node.next
    size -= 1
    trả result

peek():
    nếu top_node == None: báo underflow
    trả top_node.value
```

Không có chuyện phải dời mọi nút để tạo chỗ ở đỉnh. Nếu cấp phát một nút mới có O(1) và thao tác con trỏ O(1), **`push` và `pop` đều có O(1) thời gian ở mức cấu trúc**, kể cả trong trường hợp xấu nhất về số nút phải xử lý.

Điều cần phân biệt là **cấp phát hoặc giải phóng nút thực tế** có thể tốn thời gian biến thiên do allocator, hệ thống quản lý bộ nhớ hoặc garbage collector. Bảng Big-O về liên kết không tự chứng minh độ trễ `push` luôn bị chặn bởi một hằng số thời gian thực tế.

### 5.2. Cài đặt Python

```python
from dataclasses import dataclass


@dataclass(slots=True)
class Node:
    value: int
    next: "Node | None" = None


class LinkedStack:
    def __init__(self):
        self._top: Node | None = None
        self._size = 0

    def push(self, value: int) -> None:
        self._top = Node(value, self._top)
        self._size += 1

    def pop(self) -> int:
        if self._top is None:
            raise IndexError("pop từ ngăn xếp rỗng")

        old_top = self._top
        self._top = old_top.next
        self._size -= 1
        return old_top.value

    def peek(self) -> int:
        if self._top is None:
            raise IndexError("peek từ ngăn xếp rỗng")
        return self._top.value

    def __len__(self) -> int:
        return self._size


stack = LinkedStack()
stack.push(10)
stack.push(20)
stack.push(30)

assert stack.peek() == 30
assert stack.pop() == 30
assert stack.pop() == 20
assert stack.pop() == 10
assert len(stack) == 0
```

Trong ví dụ, `Node` là một object riêng của Python. Sau `pop`, nếu không còn tham chiếu nào khác tới `old_top`, nút có thể được hệ thống quản lý bộ nhớ thu hồi theo cơ chế của runtime. Nếu nơi khác vẫn giữ tham chiếu tới nút cũ thì nút có thể tiếp tục tồn tại dù không còn nằm trong stack.

### 5.3. Điểm mạnh và điểm yếu

**Điểm mạnh:**

- `push/pop` không cần mở rộng một buffer liên tiếp, nên không phát sinh bước chép **toàn bộ stack** vì hết capacity.
- Thêm/xóa đỉnh chỉ thay số lượng hằng số tham chiếu.
- Không phải đặt sẵn một capacity tối đa; tăng đến khi hết tài nguyên bộ nhớ hoặc chạm giới hạn ứng dụng.
- Những nút còn tồn tại không cần di chuyển khi chèn/xóa ở đỉnh trong mô hình cấp phát nút riêng lẻ.

**Điểm yếu:**

- Mỗi nút cần ít nhất một tham chiếu `next`, thường còn có header đối tượng, căn chỉnh và metadata cấp phát.
- Thao tác `push` thường tạo một nút mới; allocator/GC có thể trở thành nguồn chi phí đáng kể.
- Các nút có thể rải rác; duyệt toàn bộ stack dễ gặp **pointer chasing** và cache miss hơn so với buffer liên tiếp.
- Truy cập phần tử sâu thứ `i` phải theo `next` nhiều lần: O(i+1), trong khi mảng cho phép truy cập theo chỉ số O(1). Dù truy cập sâu **không thuộc giao diện stack chuẩn**, nó vẫn ảnh hưởng các thuật toán cần kiểm tra toàn bộ trạng thái.

**Khi phù hợp:** cần tăng giảm mạnh không có giới hạn rõ, cần tránh việc chép buffer lớn trong `push`, có thể quản lý nút bằng pool, hoặc sử dụng chung cấu trúc danh sách liên kết vì những yêu cầu khác. Không nên chọn chỉ vì khẩu quyết “linked list luôn O(1) còn array O(n)”.

## 6. Biểu diễn thứ tư: deque và các container có sẵn

Nhiều thư viện cung cấp cấu trúc `deque` hỗ trợ thêm/xóa ở cả hai đầu. Stack chỉ cần dùng **cùng một đầu** để `push` và `pop`.

Trong Python:

```python
from collections import deque

stack = deque()
stack.append("A")  # push tại đầu bên phải.
stack.append("B")
stack.append("C")

assert stack[-1] == "C"  # peek.
assert stack.pop() == "C"
assert stack.pop() == "B"
assert list(stack) == ["A"]
```

`collections.deque` được triển khai với cấu trúc chuyên hỗ trợ thao tác ở hai đầu; **không nên mô tả nó như một danh sách liên kết đơn có một node riêng cho mỗi phần tử**. Chi phí ở hai đầu được thiết kế gần O(1) cho ứng dụng thông thường, nhưng chi tiết lưu trữ, allocator và hằng số thời gian phụ thuộc runtime.

### 6.1. Vì sao không mặc định deque tốt hơn list?

Cả `list.append/pop()` ở cuối lẫn `deque.append/pop()` ở cùng một đầu đều thích hợp để làm stack. Chúng khác về:

- Mức độ liên tục của vùng tham chiếu và locality.
- Cách cấp phát, giữ khoảng trống và giải phóng block.
- Số thao tác API khác mà ứng dụng cần: deque thuận tiện khi còn muốn thêm/xóa cả hai đầu, trong khi stack thuần túy không cần khả năng đó.
- Hệ số thời gian thực tế theo workload và phiên bản runtime.

Nếu chỉ cần LIFO trên Python, **`list` thường là điểm khởi đầu đơn giản và hiệu quả**. Nếu ứng dụng còn cần thao tác hai đầu theo giao diện `deque`, có thể chọn `deque`. Không nên chọn theo suy đoán tuyệt đối mà không xét mẫu sử dụng.

**Đừng nhầm stack với queue:** stack dùng LIFO, queue dùng FIFO. Nếu `append` ở một đầu rồi `popleft` ở đầu kia, ta đang cài **queue**, không còn là stack.

## 7. Biểu diễn thứ năm: stack bất biến bền vững

Các biểu diễn trên thường **khả biến** (*mutable*): gọi `push` hoặc `pop` làm thay đổi trạng thái một đối tượng stack hiện có. Nhưng đôi khi ta muốn giữ cả phiên bản trước và sau thao tác, ví dụ tính năng undo, quay lui hoặc so sánh nhiều nhánh xử lý.

Một **persistent stack** dùng danh sách liên kết **bất biến** có thể tạo phiên bản mới bằng cách thêm một nút đầu, trong khi chia sẻ toàn bộ đuôi cũ:

```text
version_1: top ──► [20] ──► [10] ──► None
                    ▲
                    │
version_2: top ──► [30] ───┘

Hai phiên bản chia sẻ các nút [20] và [10].
```

Ở đây không được sửa `next` hay `value` của những nút đã tạo. Bất biến vật lý của nút giúp việc chia sẻ đuôi không làm phiên bản cũ bất ngờ thay đổi.

### 7.1. Ví dụ Python bất biến

```python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PersistentNode:
    value: int
    next: PersistentNode | None = None


def persistent_push(
    top: PersistentNode | None, value: int
) -> PersistentNode:
    return PersistentNode(value, top)


def persistent_pop(
    top: PersistentNode | None
) -> tuple[int, PersistentNode | None]:
    if top is None:
        raise IndexError("pop từ ngăn xếp rỗng")
    return top.value, top.next


v0 = None
v1 = persistent_push(v0, 10)
v2 = persistent_push(v1, 20)
v3 = persistent_push(v2, 30)

removed, after_pop = persistent_pop(v3)
assert removed == 30
assert after_pop is v2
assert v3.value == 30     # v3 vẫn tồn tại, không bị sửa.
assert v2.value == 20
```

Mỗi lần `persistent_push` tạo **một nút** và nối tới `top` cũ: O(1) thời gian và O(1) bộ nhớ bổ sung theo mô hình cấp phát nút O(1). `persistent_pop` trả về tham chiếu đến đuôi có sẵn: O(1) thao tác cấu trúc. Nhiều phiên bản chia sẻ nút, không cần sao chép toàn bộ stack.

**Giới hạn của “bất biến”:** `frozen=True` ngăn gán lại các trường `value/next` của `PersistentNode` theo cơ chế dataclass, nhưng nếu `value` trỏ đến một object khả biến, nội dung sâu bên trong object đó vẫn có thể bị sửa. Ví dụ trên dùng số nguyên bất biến nên tránh được vấn đề đó.

### 7.2. Đổi lại phải trả chi phí gì?

- Giữ `m` phiên bản sau nhiều lần thay đổi có thể giữ nhiều nút không còn thuộc phiên bản mới nhất. Tổng bộ nhớ phụ thuộc **số nút khác nhau vẫn được tham chiếu**, không chỉ độ sâu stack hiện tại.
- Đọc/lần theo phần tử sâu vẫn là O(i+1), không có truy cập ngẫu nhiên O(1).
- Nếu dùng **tuple** bất biến rồi tạo tuple mới bằng `old + (x,)`, mỗi lần thêm có thể chép O(n) tham chiếu và thực hiện `n` lần thêm sẽ dẫn tới Θ(n²). Đó **không phải** cùng đặc tính với persistent linked stack O(1) trên mỗi thao tác.
- Trong hệ thống nhiều luồng, snapshot bất biến dễ chia sẻ hơn, nhưng việc cập nhật biến giữ “phiên bản hiện tại” vẫn cần quy tắc đồng bộ/nhất quán phù hợp; dữ liệu bất biến không tự giải quyết mọi vấn đề đồng thời.

**Khi phù hợp:** cần lịch sử phiên bản, undo, quay lui hoặc chia sẻ nhiều trạng thái LIFO đọc nhiều và sửa theo nhánh.

## 8. Bảng tổng hợp độ phức tạp

Giả định bảng dưới đây:

- `n` là độ sâu stack ngay trước thao tác; `K` là capacity của stack cố định.
- **Mảng động** tăng capacity theo hệ số và co lại có hysteresis thích hợp; nhiều cài đặt có thể giữ buffer không co.
- **Linked stack** có nút đỉnh sẵn, một phép cấp phát/giải phóng nút được xem O(1) trong mô hình trừu tượng; thời gian allocator/GC thực tế không được bảo đảm.
- **Persistent linked stack** tạo/giữ các phiên bản bằng chia sẻ nút; bảng không tính chi phí đối tượng người dùng được chứa bên trong.
- **Deque** có API thêm/xóa hiệu quả ở cùng một đầu, như `collections.deque` thông dụng.

| Thao tác / thuộc tính | Mảng cố định | Mảng động | Linked stack | Deque | Persistent linked stack |
|---|---|---|---|---|---|
| `push` bình thường | O(1) | O(1) khấu hao | O(1) thao tác liên kết | O(1) theo mô hình thao tác đầu/cuối | O(1) tạo phiên bản/nút mới |
| `push` trường hợp xấu nhất | O(1), hoặc báo đầy | O(n) khi phải mở rộng | O(1) về số thao tác nút, không bảo đảm allocator | Phụ thuộc cài đặt cấp phát block | O(1) về số nút, không bảo đảm allocator |
| `pop` | O(1) | O(1) khấu hao; có thể O(n) lúc co buffer | O(1) thao tác liên kết | O(1) theo mô hình thao tác đầu/cuối | O(1) trả về đuôi phiên bản |
| `peek` | O(1) | O(1) | O(1) | O(1) | O(1) nếu phiên bản không rỗng |
| `is_empty` | O(1) | O(1) | O(1) | O(1) | O(1) |
| Xây từ `n` lần `push` | Θ(n) nếu đã đủ `K` và không tính cấp phát/khởi tạo | Θ(n) tổng với tăng dung lượng tốt | Θ(n) trong mô hình cấp phát nút | Thường Θ(n) tổng trong mô hình phù hợp | Θ(n) cho `n` nút |
| Bộ nhớ chứa stack hiện tại | O(K) | O(capacity), thường O(H) nếu từng đạt độ sâu `H` | O(n) nút và tham chiếu | O(n) cộng dung lượng block dự phòng | O(số nút còn được tham chiếu qua các phiên bản) |
| Truy cập phần tử sâu thứ `i` (ngoài ADT chuẩn) | O(1) theo chỉ số | O(1) theo chỉ số | O(i+1) | Phụ thuộc biểu diễn; không phải mục tiêu chính | O(i+1) |
| Đặc điểm nổi bật | Giới hạn và dự toán trước | Gọn, linh hoạt, locality thường tốt | Không cần chép buffer khi tăng | Thuận tiện nếu cần cả hai đầu | Giữ lịch sử, chia sẻ đuôi bất biến |

Các ô O(1) không chứng minh rằng mọi hệ thống đều có **độ trễ tính bằng giây bị chặn bởi một hằng số**. Đặc biệt, bộ cấp phát, thu gom rác và đồng bộ có thể tạo những lần chậm không hiện trong mô hình thao tác con trỏ.

### 8.1. Một stack có O(1) thao tác đỉnh vẫn có thể có hoạt động O(n)

- **Duyệt hoặc sao chép** toàn bộ stack: O(n).
- **Tìm một giá trị** nếu không có chỉ mục phụ: O(n).
- **Kiểm tra toàn bộ phần tử hợp lệ**: O(n).
- **Giải phóng toàn bộ `n` phần tử**: có thể tốn O(n) công để giải phóng từng nút hoặc xử lý tham chiếu/thu gom rác.
- **Chuyển đổi giữa hai biểu diễn**: thường O(n) để đọc và tạo lại `n` phần tử.

Vì vậy, đừng suy từ `push/pop` O(1) rằng mọi API liên quan tới stack đều O(1).

## 9. So sánh bộ nhớ và khả năng tận dụng CPU cache

### 9.1. Mảng liên tiếp và locality

Một stack dựa trên mảng lưu các phần tử hoặc **ô tham chiếu** trong một buffer liên tiếp. `push/pop` ở cuối thường truy cập những ô gần nhau; khi duyệt từ đỉnh xuống đáy, các ô cũng được đọc tuần tự theo chỉ số. Điều này thường tận dụng **spatial locality** và cache hiệu quả.

```text
Buffer mảng:
đáy                                đỉnh
 │                                    │
 ▼                                    ▼
[A][B][C][D][E][F][G][H] [ô dự phòng...]
                                 ↑
                    push/pop chủ yếu ở vùng cuối
```

Nếu mảng chứa trực tiếp những giá trị nhỏ, dữ liệu có thể rất gọn. Nếu là Python `list`, buffer chứa tham chiếu liên tiếp, nhưng object đích có thể nằm rải rác; lợi thế cache không tự động bao phủ toàn bộ nội dung object.

### 9.2. Linked stack và pointer chasing

Mỗi nút linked stack phải chứa tham chiếu `next`. Các nút có thể được cấp phát ở vị trí xa nhau, nên khi duyệt qua stack, chương trình phải đọc tham chiếu trong nút hiện tại để biết địa chỉ nút kế tiếp. Đó là **pointer chasing**, có thể làm tăng cache miss.

Khi chỉ thực hiện `push/pop` ở đỉnh, stack liên kết không nhất thiết duyệt nhiều nút, nên chi phí pointer chasing toàn danh sách **không phải** thứ chi phối mọi workload. Ngược lại, nếu thường xuyên đọc/lọc toàn bộ stack, mảng có thể chiếm ưu thế rõ hơn.

Một **memory pool** có thể cấp phát nhiều nút trong các block gần nhau, giảm phân mảnh và overhead allocator; tuy nhiên linked stack vẫn cần lưu và đi theo `next`.

### 9.3. Mô hình byte minh họa

Giả sử máy có con trỏ 8 byte, một giá trị nguyên được lưu trực tiếp trong 8 byte, **bỏ qua metadata và căn chỉnh**:

| Biểu diễn | Bộ nhớ gần đúng |
|---|---|
| Mảng cố định capacity `K` | `8K` byte dữ liệu ô. |
| Mảng động capacity `c` | `8c` byte dữ liệu ô; `c` có thể lớn hơn `n`. |
| Linked stack đơn | `n × (8 byte giá trị + 8 byte next) = 16n` byte dữ liệu nút tối thiểu theo mô hình. |
| Persistent linked stack | Tương tự mỗi nút; tổng theo **số nút khác nhau còn được giữ** trong các phiên bản, không phải một stack đơn. |

Đây **không phải** kích thước thật của Python `list`, `Node` hay Java object. Với ngôn ngữ quản lý object, header, GC, căn chỉnh và allocator có thể làm node lớn hơn nhiều; với mảng tham chiếu, dữ liệu object được cấp phát ngoài buffer cũng phải tính.

Bậc bộ nhớ có thể đều là O(n), nhưng hệ số hằng và **bộ nhớ đỉnh** khác nhau. Khi mảng động cấp phát buffer mới, vùng cũ và vùng mới có thể cùng tồn tại tạm thời; khi linked stack liên tục tạo node, chi phí metadata và quản lý node có thể tăng.

### 9.4. Chia sẻ tham chiếu và tác dụng phụ

Hai stack có thể chứa tham chiếu tới **cùng một object khả biến**:

```python
task = {"status": "waiting"}

array_stack = [task]
another_stack = [task]

task["status"] = "done"
assert array_stack[-1]["status"] == "done"
assert another_stack[-1]["status"] == "done"
```

Dù hai **container** khác nhau, phần tử object vẫn được chia sẻ. Sao chép `list` hoặc chuyển sang linked stack không mặc nhiên tạo snapshot độc lập của các object con.

Nếu stack cần lưu trạng thái để undo, phải phân biệt **lưu tham chiếu object khả biến** với **lưu trạng thái bất biến hoặc bản sao có kiểm soát**. LIFO đúng không bảo đảm dữ liệu trong các bản ghi lịch sử không bị sửa từ nơi khác.

## 10. Lựa chọn bằng chi phí toàn vòng đời

Giả sử ứng dụng thực hiện:

- `P` lần `push`.
- `R` lần `pop`.
- `T` lần `peek`.
- Độ sâu lớn nhất là `H`.

Thời gian tổng quát có thể được mô hình hóa:

\[
T_{\text{total}}
=T_{\text{init}}+\sum_{i=1}^{P}T_{\text{push},i}
+\sum_{j=1}^{R}T_{\text{pop},j}
+\sum_{k=1}^{T}T_{\text{peek},k}
+T_{\text{other}}.
\]

Trong đó `T_other` có thể gồm duyệt, sao chép, chuyển biểu diễn, ghi log, đồng bộ hoặc giải phóng tài nguyên. Bộ nhớ cần đánh giá **riêng** với thời gian.

Với thao tác chỉ trên đỉnh và mô hình cấp phát phù hợp:

- **Mảng cố định:** thời gian thao tác O(P + R + T), nhưng phải cấp phát/khởi tạo đủ `K >= H` và có chính sách khi không đủ chỗ.
- **Mảng động tăng theo hệ số:** tổng chi phí tích lũy `push/pop/peek` thường O(P + R + T), với điều kiện co buffer được quản lý hợp lý và không có thao tác bất thường. Một lần `push/pop` vẫn có thể chậm do resize.
- **Linked stack:** số thao tác liên kết O(P + R + T), nhưng mỗi `push` thường tạo nút mới, còn chi phí allocator/GC và overhead nút cần tính ngoài mô hình.
- **Persistent linked stack:** mỗi cập nhật tạo phiên bản mới và có thể giữ các nút lịch sử; phân tích bộ nhớ phải dựa trên số phiên bản/nút còn sống, không chỉ `H`.

**Không có phương án chiến thắng trong mọi khối lượng công việc.** Sự khác biệt có thể nằm ở giới hạn cứng, độ trễ xấu nhất, số node được tạo, bộ nhớ đỉnh, khả năng giữ lịch sử, và API mà thư viện cung cấp.

## 11. Các tình huống lựa chọn cụ thể

### 11.1. Bộ phân tích biểu thức và dấu ngoặc

Một trình kiểm tra dấu ngoặc lưu các dấu mở gặp trước đó, rồi so khớp với dấu đóng theo LIFO. Số lượng phần tử cần chứa bằng **độ sâu lồng nhau lớn nhất**, không phải nhất thiết bằng tổng độ dài văn bản.

Với văn bản có độ dài `L`, duyệt một lượt O(L) thời gian, stack có nhiều nhất O(H) phần tử, với `H <= L`:

```python
def balanced_brackets(text: str) -> bool:
    pairs = {")": "(", "]": "[", "}": "{"}
    openings = set(pairs.values())
    stack = []

    for char in text:
        if char in openings:
            stack.append(char)
        elif char in pairs:
            if not stack or stack.pop() != pairs[char]:
                return False

    return not stack


assert balanced_brackets("{a[(b+c)]}") is True
assert balanced_brackets("([)]") is False
assert balanced_brackets("(()") is False
```

Trong bài toán này, Python `list` là lựa chọn đơn giản, tận dụng được `append/pop` cuối. Nếu ứng dụng nhận đầu vào không tin cậy và cần khống chế tài nguyên, có thể đặt ngưỡng độ sâu và từ chối khi `H` vượt giới hạn.

### 11.2. DFS trên đồ thị: explicit stack thay cho đệ quy

Duyệt sâu (*depth-first search – DFS*) có thể dùng **call stack** của chương trình hoặc tự quản lý một stack.

```python
def dfs_iterative(graph: dict[str, list[str]], start: str) -> list[str]:
    visited = {start}
    stack = [start]
    result = []

    while stack:
        vertex = stack.pop()
        result.append(vertex)

        for neighbor in graph.get(vertex, []):
            if neighbor not in visited:
                visited.add(neighbor)
                stack.append(neighbor)

    return result


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}
order = dfs_iterative(graph, "A")
assert set(order) == {"A", "B", "C", "D"}
```

Trong biểu diễn danh sách kề, thuật toán trên duyệt mỗi đỉnh không quá một lần và xét các cạnh khi duyệt đỉnh: **O(V + E)** thời gian; `visited` và stack có thể dùng tổng O(V) bộ nhớ phụ trợ. Thứ tự cụ thể phụ thuộc thứ tự duyệt danh sách hàng xóm và cách đẩy lên stack.

**Liên hệ với cây:** DFS trên cây cũng có thể dùng stack để tránh sâu đệ quy quá lớn. Tuy nhiên, stack dùng để duyệt không thay thế cấu trúc cây; nó chỉ lưu những đỉnh/nút sẽ xử lý tiếp theo.

**Phân biệt với queue:** nếu thay `pop()` cuối bằng lấy đầu queue, thuật toán sẽ có xu hướng duyệt theo chiều rộng (BFS) khi thực hiện đúng quy tắc enqueue/visited. Chọn LIFO hay FIFO thay đổi thứ tự và ý nghĩa duyệt.

### 11.3. Ứng dụng undo/redo

Mỗi hành động có thể đẩy một **lệnh đảo ngược** hoặc **snapshot** vào stack undo. Khi undo, `pop` lấy hành động gần nhất; một stack khác có thể giữ các hành động để redo.

Nếu snapshot là một object khả biến được dùng chung, sửa object từ bên ngoài có thể làm lịch sử không còn đúng. Trong trường hợp cần nhiều nhánh lịch sử hoặc snapshot bất biến, **persistent linked stack** là phương án đáng cân nhắc.

Cần nhớ: mỗi phiên bản giữ một cấu trúc tham chiếu khác nhau có thể làm tăng bộ nhớ, nhất là khi giữ lịch sử rất dài. Một giới hạn số bước undo hoặc cơ chế nén/checkpoint có thể cần thiết, tùy đặc tả.

### 11.4. Hệ thống nhúng hoặc xử lý có giới hạn độ trễ

Nếu **độ sâu tối đa `H` đã biết và đáng tin cậy**, dùng mảng cố định capacity `K >= H` giúp tránh các lần buffer resize khi thao tác. Điều này hữu ích khi phải dự toán bộ nhớ và độ trễ. Cần định nghĩa rõ hành vi overflow; không nên âm thầm ghi vượt buffer.

Linked stack với pool cấp phát cố định có thể cung cấp một lựa chọn khác, nhưng pool cũng có giới hạn và yêu cầu xử lý trạng thái hết nút. Không được khẳng định cấp phát động tổng quát luôn có thời gian bị chặn tuyệt đối.

### 11.5. Stack rất lớn nhưng ít thao tác sâu

Nếu stack chỉ `push/pop` ở đỉnh và có thể phát triển lớn, mảng động thường có ít overhead trên mỗi phần tử, locality tốt và API đơn giản. Linked stack có thể tránh chép toàn bộ buffer khi tăng nhưng phải trả chi phí node và allocator; cần đo tổng công và RAM trong khối lượng thực.

Nếu dữ liệu từng vượt mức cao `H` rồi giảm nhiều, hãy kiểm tra cơ chế giữ capacity của mảng động; bộ nhớ đang giữ có thể phản ánh độ sâu cực đại chứ không phải độ sâu hiện tại.

### 11.6. Khi cần thêm thao tác ngoài LIFO

Nếu ứng dụng thường xuyên **truy cập phần tử ở giữa, tìm theo khóa, loại bỏ một phần tử bất kỳ**, stack thuần túy có thể không phải ADT phù hợp.

- Nếu cần tìm theo ID: cân nhắc **bảng băm** làm chỉ mục bổ sung.
- Nếu cần lấy phần tử có **độ ưu tiên cao nhất** thay vì phần tử mới nhất: dùng **heap/priority queue**.
- Nếu cần thêm cuối và lấy đầu theo thứ tự đến: dùng **queue**, thường là deque hoặc ring buffer.
- Nếu cần duy trì thứ tự khóa và truy vấn khoảng: xem xét **cây tìm kiếm cân bằng** hoặc mảng đã sắp.
- Nếu cần các cạnh/quan hệ giữa phần tử: **đồ thị** là mô hình dữ liệu khác, stack chỉ có thể là công cụ phụ khi duyệt.

Chọn cấu trúc theo **giao diện thao tác cần dùng**, không ép một stack thực hiện bài toán nằm ngoài đặc tả LIFO.

## 12. Checklist quyết định biểu diễn

Trước khi chọn, hãy tự trả lời:

1. **Chỉ cần LIFO hay còn cần truy cập theo chỉ số/khóa?** Nếu chỉ LIFO, một stack đơn giản thường đủ.
2. **Biết chắc `H` không?** Nếu có giới hạn đáng tin cậy, cân nhắc mảng cố định.
3. **Độ trễ chậm nhất của `push` có bị ràng buộc?** Nếu không chấp nhận bước chép O(n) đột xuất, không nên mặc định mảng động resize tự do.
4. **Có thể chịu overhead cấp phát theo từng nút không?** Linked stack tiết kiệm công dịch buffer nhưng có overhead node/allocator.
5. **Đọc toàn bộ stack thường xuyên không?** Mảng liên tiếp thường tận dụng cache tốt hơn.
6. **Có yêu cầu undo, branching hoặc giữ snapshot không?** Persistent stack chia sẻ đuôi có thể phù hợp; cần tính các phiên bản còn sống.
7. **Bộ nhớ đỉnh là giới hạn quan trọng không?** Xét capacity dự phòng, bản sao khi resize, node overhead và dung lượng còn bị giữ sau nhiều lần `pop`.
8. **Ngôn ngữ/thư viện đã có container nào?** Trong Python, `list` thường phù hợp cho stack LIFO; `deque` hữu ích khi cần thao tác cả hai đầu.
9. **Có thao tác đồng thời không?** Chọn cách đồng bộ/ownership phù hợp; stack bình thường không tự bảo đảm các chuỗi thao tác đa luồng là nguyên tử.
10. **Các phép đo thực tế nói gì?** Thử với độ sâu và phân bố `push/pop` đại diện, không kết luận chỉ từ nhãn O(1).

## 13. Các nhầm lẫn dễ gây lỗi

- **“Stack bắt buộc phải là linked list.”** Sai. Stack là ADT LIFO, có thể dùng nhiều biểu diễn khác nhau.
- **“Stack dùng mảng có `push` O(n).”** Không đúng nếu đang có chỗ trống. Mảng động tăng theo hệ số có `push` O(1) khấu hao; O(n) chỉ có thể xuất hiện ở lần mở rộng.
- **“Stack dùng linked list chắc chắn nhanh hơn mảng.”** Không nhất thiết. Node allocation, cache và overhead con trỏ có thể làm linked stack chậm hơn trên workload cụ thể.
- **“Mảng động không giới hạn bộ nhớ.”** Sai. Mọi buffer bị giới hạn bởi tài nguyên và chính sách cấp phát.
- **“Linked stack không bao giờ thất bại vì đầy.”** Sai. Dù không có capacity cố định, vẫn có thể hết bộ nhớ hoặc hết node trong pool.
- **“`pop(0)` và `pop()` đều cài stack như nhau.”** Sai. `pop(0)` lấy phần tử ở đầu list và có thể O(n), còn `pop()` lấy phần tử cuối.
- **“O(1) khấu hao nghĩa là không có lần chậm.”** Sai. Một lần mở rộng/co buffer có thể O(n).
- **“Mảng cố định chỉ dùng đúng số ô hiện có.”** Sai. Nó có thể dành O(K) bộ nhớ ngay từ đầu dù `size` nhỏ hơn nhiều.
- **“Xóa node đầu tiên đồng nghĩa lập tức trả RAM về hệ điều hành.”** Không phải lúc nào cũng vậy; phụ thuộc allocator, GC và tham chiếu còn giữ.
- **“Sao chép container stack tạo snapshot sâu.”** Không. Các object khả biến được lưu bằng tham chiếu có thể vẫn được chia sẻ.
- **“Persistent stack tạo bản sao đầy đủ mỗi lần `push`.”** Không, nếu dùng cấu trúc liên kết bất biến chia sẻ đuôi. Nhưng nối tuple phẳng lại có thể phải sao chép.
- **“DFS dùng stack luôn duyệt cùng thứ tự với DFS đệ quy.”** Không bảo đảm nếu thứ tự đẩy/đọc hàng xóm khác; độ phức tạp và tập đỉnh được thăm vẫn có thể giống.

## 14. Tự kiểm tra

**Câu 1.** Stack là một cấu trúc bộ nhớ cụ thể hay một ADT?

**Đáp án:** Stack là **ADT** quy định hành vi LIFO. Nó có thể được cài bằng mảng cố định, mảng động, linked list hoặc container phù hợp khác.

**Câu 2.** Một stack mảng cố định có capacity `K=5` đang chứa ba phần tử. `push` thêm phần tử thứ tư tốn bao nhiêu và có cần cấp phát lại không?

**Đáp án:** O(1) thao tác cấu trúc; buffer có sẵn hai ô trống nên không cần cấp phát lại.

**Câu 3.** Vì sao stack mảng động tăng capacity gấp đôi có `push` O(1) khấu hao nhưng có lần O(n)?

**Đáp án:** Lần đầy phải cấp phát buffer lớn hơn và chép O(n) phần tử cũ. Các mốc mở rộng 1, 2, 4, 8, ... làm tổng số phần tử chép qua `n` lần thêm chỉ O(n), nên trung bình khấu hao O(1).

**Câu 4.** Nếu stack mảng động tăng capacity thêm đúng một ô và mỗi lần mở rộng phải chép mọi phần tử cũ, tổng `n` lần `push` là bao nhiêu?

**Đáp án:** `0 + 1 + \dots + (n-1) = n(n-1)/2 = Θ(n²)` lần chép; O(1) khấu hao không còn đúng trong mô hình đó.

**Câu 5.** `push` trên linked stack có cần duyệt từ `top` tới đáy không?

**Đáp án:** Không. Tạo node mới với `next` trỏ tới `top` cũ rồi đổi `top` là O(1) thao tác con trỏ, nếu xem việc cấp phát node là O(1).

**Câu 6.** Vì sao linked stack có thể tốn nhiều bộ nhớ hơn mảng khi cùng lưu `n` số nguyên nhỏ?

**Đáp án:** Mỗi node phải chứa `next`, thường có thêm header, padding và overhead cấp phát. Mảng lưu các ô liên tiếp, nhưng mảng động có thể có capacity dự phòng.

**Câu 7.** Trong Python, thao tác nào phù hợp hơn để tạo stack LIFO bằng `list`: `pop()` hay `pop(0)`?

**Đáp án:** `pop()`, kết hợp `append` để thao tác cùng một đầu (cuối list). `pop(0)` lấy đáy nếu đã `append` ở cuối và có thể phải dịch O(n) phần tử.

**Câu 8.** Khi ứng dụng yêu cầu lưu mọi phiên bản trước của stack để quay lui, cách biểu diễn nào đáng xem xét?

**Đáp án:** Persistent stack dựa trên các node bất biến chia sẻ đuôi; mỗi `push` có thể chỉ tạo một node, mỗi `pop` trả tham chiếu tới đuôi cũ. Cần tính bộ nhớ của mọi phiên bản còn được giữ.

**Câu 9.** Mảng động đã từng chứa 100.000 phần tử, giờ còn 10. Chi phí bộ nhớ hiện hành chắc chắn là O(10) không?

**Đáp án:** Không. Nếu buffer không co sau các lần `pop`, capacity có thể vẫn phản ánh mức lớn trước đó; vùng nhớ đang giữ có thể là O(H) với `H=100.000`. Cần biết chính sách co của container.

**Câu 10.** Một hệ thống không chấp nhận độ trễ `push` do cấp phát lại và có độ sâu tối đa đã xác minh. Nên cân nhắc biểu diễn nào?

**Đáp án:** Mảng cố định với capacity đủ lớn hoặc node pool cấp phát trước; cả hai cần đặc tả overflow/hết tài nguyên và kiểm tra độ trễ thực tế.

**Câu 11.** Tại sao O(1) `push/pop` không đồng nghĩa mọi thao tác trên stack là O(1)?

**Đáp án:** Duyệt, tìm một giá trị, sao chép toàn bộ hoặc giải phóng `n` node có thể mất O(n). Độ phức tạp phải gắn với thao tác cụ thể.

**Câu 12.** Khi nào không nên dùng stack để chọn phần tử tiếp theo?

**Đáp án:** Khi quy tắc không phải LIFO: FIFO cần queue; lấy ưu tiên cao nhất cần heap/priority queue; tra khóa cần bảng băm hoặc cây theo yêu cầu. Stack chỉ phù hợp nếu đỉnh mới nhất thực sự là phần tử cần xử lý tiếp.

## Ghi nhớ

- **Stack là ADT LIFO; cách biểu diễn không làm thay đổi hợp đồng `push/pop/peek`.** Tuy nhiên, nó quyết định chi phí bộ nhớ, cấp phát, locality và trường hợp chậm nhất.
- **Mảng cố định** có thao tác đỉnh O(1) trong mô hình, bộ nhớ O(K) dành trước và giới hạn overflow rõ ràng.
- **Mảng động** thường là lựa chọn mặc định hợp lý khi cần tăng linh hoạt: `push/pop` O(1) khấu hao với chính sách capacity phù hợp, nhưng có thể có lần resize O(n).
- **Linked stack** chỉ sửa vài liên kết mỗi lần `push/pop`, tránh chép cả buffer khi tăng, đổi lại chi phí node, allocator và cache locality.
- **Deque** là một lựa chọn thư viện thuận tiện; **persistent linked stack** hỗ trợ giữ phiên bản cũ bằng chia sẻ node bất biến.
- **Chọn theo đặc tả và tải công việc**: độ sâu lớn nhất, giới hạn RAM, độ trễ worst-case, tính ổn định tham chiếu, tần suất truy cập, nhu cầu snapshot và các thao tác ngoài LIFO. Đánh giá cả **thời gian** lẫn **bộ nhớ**, không chỉ ghi “O(1)” vào bảng.
