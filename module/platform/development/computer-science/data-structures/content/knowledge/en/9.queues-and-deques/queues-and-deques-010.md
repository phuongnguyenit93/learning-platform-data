# Cài đặt hàng đợi bằng hai ngăn xếp và chi phí khấu hao

**Hàng đợi** (*queue*) tuân theo nguyên tắc **FIFO — First In, First Out**: phần tử vào trước được lấy ra trước. **Ngăn xếp** (*stack*) lại tuân theo **LIFO — Last In, First Out**: phần tử vào sau được lấy ra trước. Thoạt nhìn, hai quy tắc trái ngược này dường như khiến việc dùng stack để cài đặt queue trở nên bất tiện. Tuy nhiên, nếu phối hợp **hai stack** đúng cách, ta có thể giữ thứ tự FIFO mà vẫn đạt **O(1) thời gian khấu hao** cho mỗi thao tác thêm, lấy hoặc xem đầu hàng đợi.

Điểm thú vị là một lệnh `dequeue()` đôi lúc phải di chuyển toàn bộ phần tử từ stack này sang stack kia, tốn **O(n)** trong lần gọi đó. Vì sao vẫn kết luận O(1) khấu hao? Câu trả lời nằm ở **bất biến về hướng dữ liệu** và thực tế **mỗi phần tử chỉ được chuyển giữa hai stack tối đa một lần**.

Bài thuộc chương **Hàng đợi và deque** của học phần cấu trúc dữ liệu. Kiến thức về mảng động, stack, bất biến, thời gian và bộ nhớ giúp ta hiểu không chỉ *làm thế nào* xây dựng một queue bằng hai stack, mà còn *khi nào* giải pháp này đáng dùng so với một deque, mảng vòng hoặc danh sách liên kết.

Sau bài học, bạn có thể:

- Mô tả chính xác nội dung hai stack `in_stack` và `out_stack`.
- Giải thích và chứng minh bất biến FIFO khi thao tác `enqueue`, `dequeue`, `peek` xen kẽ.
- Cài đặt queue bằng hai stack trong Python, xử lý cả hàng đợi rỗng.
- Phân biệt **O(n) trường hợp xấu nhất của một lần chuyển** với **O(1) khấu hao trên một chuỗi thao tác**.
- Chứng minh cận khấu hao bằng **đếm số lần dịch chuyển**, **phương pháp kế toán** và **hàm thế năng**.
- Phân tích bộ nhớ O(n), điều kiện đúng đắn, các phương án cài đặt khác và ứng dụng FIFO như BFS.

## 1. Đặc tả hàng đợi và lý do một stack chưa thuận tiện

Một queue cung cấp các thao tác cốt lõi:

| Thao tác | Ý nghĩa | Trạng thái cần bảo toàn |
|---|---|---|
| `enqueue(x)` | Thêm `x` vào **cuối** hàng đợi. | Những phần tử đang chờ vẫn đứng trước `x`. |
| `dequeue()` | Lấy và loại phần tử ở **đầu** hàng đợi. | Phần tử đến sớm nhất được lấy trước. |
| `peek()` hoặc `front()` | Xem phần tử đầu **không xóa**. | Trật tự và số phần tử không đổi. |
| `is_empty()` / `len()` | Kiểm tra rỗng hoặc số phần tử. | Không thay đổi dữ liệu. |

Giả sử gọi:

```text
enqueue(A)
enqueue(B)
enqueue(C)
```

Khi đó queue theo thứ tự logic là:

```text
front                                    rear
  |                                       |
  v                                       v
 [A]  --->  [B]  --->  [C]
```

Ba lần `dequeue()` liên tiếp phải trả về `A`, `B`, `C`.

Nếu dùng **một stack**, sau khi lần lượt `push(A)`, `push(B)`, `push(C)`, đỉnh stack sẽ là `C`. Lệnh `pop()` trả `C` trước, **trái FIFO**. Ta có thể tìm cách lấy phần tử đáy stack, nhưng giao diện stack cơ bản chỉ cho phép truy cập ở **đỉnh**. Nếu liên tục lật dữ liệu để tiếp cận đáy, thao tác dễ trở thành O(n).

**Hai stack** giải quyết vấn đề bằng cách sử dụng một stack để nhận phần tử mới và một stack để phục vụ phần tử cũ. Một lần chuyển dữ liệu giữa chúng sẽ **đảo ngược thứ tự**, biến phần tử được thêm sớm nhất thành phần tử trên đỉnh của stack lấy ra.

## 2. Ý tưởng hai stack: một để nhận, một để lấy

Đặt tên:

- **`in_stack`:** nhận các phần tử mới bằng `push`. Đỉnh là phần tử **mới nhất** trong nhóm chưa chuyển.
- **`out_stack`:** dùng để `pop` phần tử đầu queue. Đỉnh là phần tử **cũ nhất** trong nhóm đã chuyển.

Mỗi stack được ghi trong sơ đồ **từ đáy sang đỉnh**, theo thứ tự trái sang phải.

```text
Sau enqueue(A), enqueue(B), enqueue(C):

in_stack:   [ A | B | C ]       (C ở đỉnh)
out_stack:  [           ]       (rỗng)

Cần dequeue():
    chuyển C: in.pop() -> out.push(C)
    chuyển B: in.pop() -> out.push(B)
    chuyển A: in.pop() -> out.push(A)

in_stack:   [           ]
out_stack:  [ C | B | A ]       (A ở đỉnh)

out.pop() trả A — đúng phần tử đến đầu tiên.
```

**Quy tắc chuyển quan trọng:** Chỉ chuyển tất cả phần tử từ `in_stack` sang `out_stack` khi **`out_stack` đang rỗng** và cần thực hiện `dequeue` hoặc `peek`. Nếu `out_stack` vẫn có phần tử, cứ dùng nó trước; **không chuyển các phần tử mới vào quá sớm**.

Ví dụ sau khi lấy `A`, ta thêm `D`:

```text
in_stack:   [ D ]        (D vừa đến)
out_stack:  [ C | B ]    (B ở đỉnh, còn chờ trước D)

Thứ tự queue lúc này: B -> C -> D.
```

Nếu chuyển `D` sang `out_stack` ngay, đỉnh mới có thể thành `D`, khiến `D` được lấy trước `B` và `C` — **sai FIFO**. Việc **trì hoãn chuyển cho tới lúc out rỗng** đồng thời bảo đảm thứ tự và giảm số lần dịch chuyển.

### Sơ đồ luồng dữ liệu

```mermaid
flowchart LR
    New["enqueue(x)"] --> In["in_stack"]
    In -->|"chỉ khi out rỗng"| Out["out_stack"]
    Out --> Front["peek / dequeue"]
```

Các phần tử chỉ đi theo hướng `in_stack → out_stack → ra khỏi queue`. **Không chuyển ngược từ out về in**. Hướng di chuyển một chiều này là chìa khóa của phân tích khấu hao.

## 3. Thuật toán và trường hợp rỗng

### Enqueue

Thêm ngay vào `in_stack`:

```text
enqueue(x):
    in_stack.push(x)
```

Không cần đụng đến `out_stack` và không làm xáo trộn phần tử đã đến trước. Trong mô hình stack có `push` O(1), `enqueue` mất **O(1) thời gian trường hợp xấu nhất**. Nếu stack dùng mảng động, `push` là O(1) **khấu hao**, đôi lúc phải cấp phát lại.

### Chuẩn bị để lấy: ensure_out

```text
ensure_out():
    if out_stack không rỗng:
        return

    while in_stack không rỗng:
        out_stack.push(in_stack.pop())
```

Nếu đã có phần tử trong `out_stack`, không làm gì. Nếu out rỗng, lật toàn bộ `in_stack` để phần tử cũ nhất nằm trên đỉnh của out.

### Dequeue và peek

```text
dequeue():
    ensure_out()
    if out_stack rỗng:
        báo lỗi EMPTY_QUEUE
    return out_stack.pop()

peek():
    ensure_out()
    if out_stack rỗng:
        báo lỗi EMPTY_QUEUE
    return out_stack.top()
```

**Đặc tả queue rỗng:** Nếu cả hai stack đều rỗng, không có phần tử để `dequeue` hoặc `peek`. API có thể ném ngoại lệ, trả sentinel hay dùng kiểu `Option` tùy ngôn ngữ. Ví dụ Python bên dưới chọn `IndexError`; không được âm thầm trả một giá trị nghiệp vụ tùy ý vì có thể gây nhầm với dữ liệu hợp lệ.

`peek` cũng có thể kích hoạt chuyển cả `in_stack`, mặc dù nó không xóa phần tử. Do đó, lần `peek` đầu tiên sau nhiều lần enqueue có thể mất O(n), nhưng những lần `peek` sau khi out đã có dữ liệu chỉ cần đọc đỉnh trong O(1).

## 4. Chứng minh bất biến FIFO bằng cách biểu diễn thứ tự logic

Để kiểm tra tính đúng đắn, hãy định nghĩa:

- `reverse(S)` là dãy phần tử từ **đỉnh xuống đáy** của stack `S` khi ta lưu nó theo thứ tự đáy → đỉnh.
- `A + B` là phép nối hai dãy.

**Bất biến cốt lõi:**

\[
\boxed{\operatorname{queue\_order}=\operatorname{reverse}(\text{out\_stack})+\text{in\_stack}}
\]

Trong biểu thức này, `out_stack` và `in_stack` được hiểu là dãy từ **đáy lên đỉnh**; `queue_order` là thứ tự phần tử từ **đầu tới cuối** hàng đợi.

Ví dụ:

```text
out_stack = [C, B]          in_stack = [D, E]

reverse(out_stack) = [B, C]

queue_order = [B, C] + [D, E] = [B, C, D, E]
               ^                        ^
             front                     rear
```

Chứng minh quy tắc duy trì FIFO theo từng thao tác:

1. **Khởi tạo:** cả hai stack rỗng, biểu thức cho dãy rỗng — đúng.
2. **Enqueue(x):** thêm `x` vào cuối `in_stack`, vì thế nối thêm `x` vào cuối `queue_order` — đúng FIFO.
3. **Chuyển khi out rỗng:** nếu `in_stack` ban đầu là `[A,B,C]` từ đáy lên đỉnh, sau chuyển `out_stack` là `[C,B,A]` và `in_stack` rỗng. `reverse(out_stack)=[A,B,C]`, nên thứ tự logic không đổi.
4. **Dequeue:** khi out không rỗng, `out.pop()` lấy chính phần tử **cuối dãy out từ đáy lên đỉnh**, tức phần tử **đầu tiên của reverse(out)** — đúng phần tử đầu queue.
5. **Peek:** đọc đỉnh out nhưng không xóa, nên thứ tự logic không đổi.

Bất biến này mạnh hơn việc chỉ thử một ví dụ ba phần tử: nó giải thích vì sao thuật toán vẫn đúng với **mọi chuỗi enqueue, dequeue, peek xen kẽ**, miễn chỉ chuyển khi out rỗng.

### Vì sao không thể lật liên tục?

Giả sử out đang chứa những phần tử cũ còn chờ, còn in có phần tử mới. Nếu đưa các phần tử mới lên out, chúng sẽ nằm trên các phần tử cũ và có thể được lấy quá sớm. Nếu chuyển ngược out về in để sửa thứ tự, các phần tử có thể bị di chuyển lặp lại nhiều lần, phá lập luận khấu hao đơn giản.

**Cả tính đúng FIFO lẫn độ phức tạp khấu hao đều dựa trên cùng một quy tắc:** mỗi phần tử đi từ in sang out **một lần**, không chuyển đi chuyển lại.

## 5. Cài đặt hoàn chỉnh bằng Python

Trong Python, `list.append` và `list.pop()` ở cuối phù hợp để mô phỏng stack. Lớp dưới đây chỉ dùng các thao tác ở **cuối list**, không dùng `pop(0)` — thao tác vốn phải dịch các phần tử còn lại.

```python
from __future__ import annotations

from typing import Generic, TypeVar

T = TypeVar("T")


class TwoStackQueue(Generic[T]):
    def __init__(self) -> None:
        self._in: list[T] = []
        self._out: list[T] = []

    def __len__(self) -> int:
        return len(self._in) + len(self._out)

    def is_empty(self) -> bool:
        return not self._in and not self._out

    def enqueue(self, value: T) -> None:
        self._in.append(value)

    def _ensure_out(self) -> None:
        if not self._out:
            while self._in:
                self._out.append(self._in.pop())

    def dequeue(self) -> T:
        self._ensure_out()
        if not self._out:
            raise IndexError("dequeue from empty queue")
        return self._out.pop()

    def peek(self) -> T:
        self._ensure_out()
        if not self._out:
            raise IndexError("peek from empty queue")
        return self._out[-1]


queue = TwoStackQueue[str]()

queue.enqueue("A")
queue.enqueue("B")
queue.enqueue("C")

assert len(queue) == 3
assert queue.peek() == "A"       # Lần đầu có thể chuyển cả ba phần tử.
assert queue.dequeue() == "A"

queue.enqueue("D")
assert queue.dequeue() == "B"    # out vẫn còn B, C.
assert queue.dequeue() == "C"

assert queue.peek() == "D"       # Lúc này out rỗng, chuyển D từ in.
assert queue.dequeue() == "D"
assert queue.is_empty()

try:
    queue.dequeue()
except IndexError:
    pass
else:
    raise AssertionError("Queue rỗng phải báo lỗi")
```

**Đặc trưng của cài đặt:**

- `_in` và `_out` là **hai stack độc lập**; cả hai đều giữ tham chiếu tới phần tử được enqueue, không tạo bản sao sâu của đối tượng.
- `__len__` dùng độ dài hai list được quản lý sẵn, nên **O(1)** theo mô hình Python list.
- `_ensure_out` chỉ chuyển khi out rỗng. Phép `pop` cuối list không có chi phí dịch toàn bộ như `pop(0)`.
- Cả `peek` và `dequeue` đều dùng `_ensure_out`, nhưng chỉ `dequeue` thực sự loại phần tử.
- Đối tượng chứa trong queue có thể là mutable; FIFO nói về **thứ tự tham chiếu**, không tự bảo đảm dữ liệu bên trong đối tượng bất biến hay được sao chép độc lập.

### Tự kiểm tra trạng thái trong quá trình chạy

Với dữ liệu `A,B,C,D`, hai stack thay đổi như sau (đỉnh ở phía phải):

| Thao tác | `in_stack` | `out_stack` | Thứ tự queue | Kết quả |
|---|---|---|---|---|
| Khởi đầu | `[]` | `[]` | `[]` | — |
| `enqueue(A)` | `[A]` | `[]` | `[A]` | — |
| `enqueue(B)` | `[A,B]` | `[]` | `[A,B]` | — |
| `enqueue(C)` | `[A,B,C]` | `[]` | `[A,B,C]` | — |
| `peek()` | `[]` | `[C,B,A]` | `[A,B,C]` | A |
| `dequeue()` | `[]` | `[C,B]` | `[B,C]` | A |
| `enqueue(D)` | `[D]` | `[C,B]` | `[B,C,D]` | — |
| `dequeue()` | `[D]` | `[C]` | `[C,D]` | B |
| `dequeue()` | `[D]` | `[]` | `[D]` | C |
| `dequeue()` | `[]` | `[]` | `[]` | D |

**Hai điểm dễ sai:** sau `enqueue(D)`, không chuyển D lên out khi B và C chưa được lấy; và khi cả hai stack đều rỗng, `peek/dequeue` không được cố `pop`.

## 6. Chi phí từng thao tác: một lần có thể O(n)

Giả sử có `n` phần tử đang chờ trong `in_stack` và `out_stack` rỗng.

- `enqueue(x)`: một lần push vào in, **O(1)** trong mô hình stack push O(1).
- `dequeue()`: chuyển n phần tử, mỗi phần tử có **một pop từ in và một push vào out**, sau đó pop từ out. Tổng khoảng **2n + 1 thao tác stack**, nên **Θ(n)** thời gian cho lần gọi này.
- `peek()` trong cùng tình huống: chuyển n phần tử và đọc đỉnh, cũng có thể **Θ(n)**.
- `dequeue()/peek()` khi out không rỗng: chỉ pop/top ở out, **O(1)**.
- `is_empty()` và `len()`: **O(1)** nếu hai stack có phép kiểm tra size/rỗng O(1).

Bảng phân biệt **lần gọi đơn lẻ** và **khấu hao trên chuỗi**:

| Thao tác | Thời gian xấu nhất của một lần | Chi phí khấu hao trên chuỗi |
|---|---:|---:|
| `enqueue` | O(1) với stack push O(1); có thể O(n) nếu dùng mảng động tái cấp phát trong lần đó | **O(1)** |
| `dequeue` khi queue không rỗng | **O(n)** do có thể chuyển toàn bộ in sang out | **O(1)** |
| `peek` khi queue không rỗng | **O(n)** do có thể phải chuyển | **O(1)** |
| `len` / `is_empty` | **O(1)** | **O(1)** |
| Xóa toàn bộ queue bằng cách lần lượt dequeue n phần tử | O(n) cho toàn bộ chuỗi | O(1) khấu hao cho mỗi phần tử |

Ở đây `n` là số phần tử queue trước thao tác. Chi phí **khấu hao** không nói mọi lần gọi đều hoàn thành trong thời gian hằng số; nó nói **tổng thời gian** của một chuỗi thao tác được chặn bởi một hằng số nhân với số thao tác, theo giả định chi phí stack phù hợp.

## 7. Chứng minh khấu hao bằng cách đếm từng phần tử

Xét một chuỗi bất kỳ gồm `m` thao tác thành công `enqueue`, `dequeue` và `peek`, với `N` lần `enqueue` trong chuỗi.

Mỗi phần tử được enqueue đi theo đường:

```text
enqueue -> push vào in -> pop khỏi in -> push vào out -> pop khỏi out
               1              2              3               4
```

**Mỗi loại di chuyển xảy ra tối đa một lần cho mỗi phần tử**, vì không bao giờ đưa phần tử từ out trở về in.

Vì vậy, với `N` phần tử từng được enqueue:

- Có đúng **N lần push vào in**.
- Có **không quá N lần pop khỏi in** để chuyển.
- Có **không quá N lần push vào out** khi chuyển.
- Có **không quá N lần pop khỏi out** khi dequeue thành công.
- Mỗi lần `peek` chỉ thêm O(1) thao tác đọc đỉnh sau khi quá trình chuyển, còn chi phí chuyển đã được đếm ở trên.

Tổng số thao tác push/pop để xử lý tất cả phần tử **không quá 4N**, ngoài O(m) bước kiểm tra hoặc peek. Do đó:

\[
T(m)=O(N+m)=O(m),\qquad N\le m.
\]

Với các thao tác có chi phí hằng số tối thiểu, tổng thời gian thuộc **Θ(m)** trong mô hình chi phí đơn vị khi có `m` lời gọi hợp lệ. Suy ra:

\[
\boxed{\text{Chi phí khấu hao cho enqueue, dequeue, peek là }O(1).}
\]

Lập luận không cần giả định độ dài hàng đợi cố định, đầu vào ngẫu nhiên hay tần suất enqueue/dequeue cụ thể. Nó đúng với **mọi thứ tự xen kẽ các thao tác** miễn giữ nguyên chính sách chuyển một chiều.

### Phản ví dụ cho cách suy luận sai

Sau `N` lần enqueue, lần dequeue đầu tiên phải chuyển `N` phần tử và tốn Θ(N). Nếu nhân mức tốn Θ(N) này với **N lần dequeue**, ta có cận trên O(N²) nhưng rất **lỏng**: những lần dequeue tiếp theo lấy ngay từ out, không chuyển lại `N` phần tử. Phân tích khấu hao tính đến việc **các thao tác không độc lập với nhau**.

## 8. Phương pháp kế toán: trả trước chi phí chuyển

Có thể hình dung mỗi phần tử được enqueue mang theo **tín dụng** đủ cho những việc sau:

1. Trả một đơn vị cho `push` vào in ngay khi enqueue.
2. Dành một đơn vị để trả cho `pop` khỏi in khi chuyển.
3. Dành một đơn vị để trả cho `push` vào out khi chuyển.
4. Khi dequeuing phần tử, trả thêm một đơn vị cho `pop` khỏi out.

Như vậy, có thể tính **3 đơn vị khấu hao mỗi enqueue** và **1 đơn vị khấu hao mỗi dequeue**. `peek` trả O(1) cho việc đọc đỉnh, còn việc chuyển đã được những phần tử trong in **trả trước** khi enqueue.

Khi queue chuyển k phần tử, k phần tử đó mang tổng **2k đơn vị tín dụng chưa dùng**, đủ trả k lần pop từ in và k lần push vào out. Không cần “vay” công việc từ những phần tử chưa enqueue.

Đây là một **cách phân bổ chi phí để chứng minh**, không phải chương trình thực sự gắn bộ đếm tiền vào từng phần tử. Điều quan trọng là tín dụng không âm và tổng phí khấu hao mỗi thao tác là hằng số.

## 9. Phương pháp thế năng: chứng minh từng trường hợp

Ta còn có thể phát biểu chặt chẽ bằng **hàm thế năng**. Với hai stack mà `push/pop/top` tốn một đơn vị chi phí, đặt:

\[
\Phi=2\cdot|\text{in\_stack}|.
\]

Đây là lượng “công việc chuyển còn nợ” vì mỗi phần tử đang nằm trong in có thể cần một pop và một push trong tương lai. Thế năng luôn không âm và lúc queue rỗng ban đầu có \(\Phi_0=0\).

Định nghĩa chi phí khấu hao:

\[
\widehat{c}=c_{\text{thực}}+\Phi_{\text{sau}}-\Phi_{\text{trước}}.
\]

### Enqueue(x)

Một lần push vào in có chi phí thực `1`; số phần tử của in tăng thêm `1`, nên \(\Delta\Phi=2\):

\[
\widehat{c}_{\text{enqueue}}=1+2=3.
\]

### Dequeue khi out không rỗng

Pop trực tiếp từ out, chi phí thực `1`; in không đổi, \(\Delta\Phi=0\):

\[
\widehat{c}_{\text{dequeue}}=1.
\]

### Dequeue khi out rỗng và in có k phần tử

Cần k lần pop khỏi in, k lần push vào out và một lần pop từ out. Chi phí thực là `2k+1`. Sau đó in rỗng, nên thế năng giảm `2k`:

\[
\widehat{c}_{\text{dequeue}}=(2k+1)-2k=1.
\]

### Peek

Nếu out không rỗng, chỉ đọc đỉnh: chi phí `1`, thế năng không đổi. Nếu out rỗng và in có k phần tử, chuyển `2k` thao tác stack rồi đọc đỉnh `1`; thế năng giảm `2k`, nên:

\[
\widehat{c}_{\text{peek}}=(2k+1)-2k=1.
\]

Khi queue rỗng, một lời gọi kiểm tra và báo lỗi có chi phí O(1), không có phần tử phải chuyển.

Tất cả lời gọi có chi phí khấu hao **được chặn bởi hằng số**, theo mô hình stack cơ sở. Cộng `m` lời gọi:

\[
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\widehat{c}_i+\Phi_0-\Phi_m
\le 3m,
\]

vì \(\Phi_0=0\) và \(\Phi_m\ge0\), bỏ qua một số hằng số kiểm tra điều kiện đã quy đổi vào mỗi thao tác. Do đó tổng công việc **O(m)**.

**Điều kiện của chứng minh:** `\Phi` trên mô tả công việc **di chuyển giữa hai stack** có thao tác cơ bản chi phí hằng số. Nếu stack được cài bằng **mảng động**, `append` có thể cấp phát lại và bản thân nó là O(1) **khấu hao**, không nhất thiết O(1) xấu nhất. Cộng hai tầng phân tích khấu hao vẫn cho O(1) khấu hao cho queue theo chính sách cấp phát tăng hợp lý, nhưng phép tính “1 đơn vị cho mỗi push” ở trên là một **mô hình trừu tượng**, không phải đỉnh thời gian thực của Python list.

## 10. Bộ nhớ và những chi phí phụ phải tính đúng

Queue giữ mỗi phần tử đang chờ ở **chính một trong hai stack**, không đồng thời ở cả hai:

\[
|\text{queue}|=|\text{in\_stack}|+|\text{out\_stack}|.
\]

Với `n` phần tử hiện đang chờ, tổng số ô tham chiếu **đang sử dụng về mặt logic** trong hai stack là `n`, tức **Θ(n)**. Số ô **đã cấp phát vật lý** có thể lớn hơn vì mảng động giữ chỗ dự trữ; muốn chặn bộ nhớ theo `n` hiện tại phải biết thêm chính sách thu hẹp capacity. Các biến quản lý như hai tham chiếu tới stack, con trỏ cục bộ, chỉ số vòng lặp có chi phí **O(1)** ngoài vùng lưu trữ chứa phần tử.

| Khía cạnh | Chi phí / lưu ý |
|---|---|
| Thêm một phần tử | Tăng số ô tham chiếu đang dùng thêm 1; không tạo bản sao sâu đối tượng. |
| Chuyển k phần tử | Không làm tăng số phần tử logic; mỗi phần tử rời in rồi sang out. |
| Dung lượng dự phòng của mảng động | Python list có thể giữ capacity lớn hơn length; vùng cấp phát thực tế vẫn có thể lớn hơn số ô logic. |
| Bộ nhớ đỉnh trong quá trình chuyển | Có thể có vùng dự phòng hoặc cấp phát lại của out; độ lớn tiệm cận vẫn O(n). |
| Đối tượng mutable | Hai stack giữ tham chiếu tới đối tượng được enqueue; thay đổi đối tượng từ bên ngoài vẫn có thể quan sát được khi dequeue. |
| Xóa hoặc dọn queue | Có thể phải giải phóng/giảm tham chiếu tới nhiều phần tử, nên việc dọn toàn bộ không tự là O(1). |

Với chính sách tăng capacity theo cấp số nhân **và thu hẹp khi kích thước giảm đủ sâu**, tổng vùng chứa thường được chặn bởi O(n) cho `n` phần tử hiện có (bỏ qua dung lượng tối thiểu). Nếu mảng **không bao giờ thu hẹp**, vùng dự trữ có thể phụ thuộc số phần tử lớn nhất từng lưu, chứ không chỉ `n` hiện tại. Ngoài ra, **đỉnh bộ nhớ** có thể tăng khi cấp phát lại, và dữ liệu mà một tham chiếu trỏ tới không được tính như chỉ một ô tham chiếu.

### Không đồng nhất O(1) khấu hao với độ trễ hằng số

Nếu hàng đợi có một triệu phần tử nằm trong in, lần gọi `dequeue` đầu tiên có thể phải chuyển cả triệu phần tử. Một ứng dụng yêu cầu thời hạn xử lý nghiêm ngặt (*hard real-time*) có thể không chấp nhận độ trễ đó dù tổng chi phí vẫn tuyến tính theo số thao tác.

Có những biến thể queue với lịch chuyển được **phân bổ dần** hoặc dùng cấu trúc dữ liệu bền vững để đạt cận xấu nhất tốt hơn trong những mô hình nhất định, nhưng chúng cần **bất biến và lịch công việc khác**, không phải thuật toán hai stack cơ bản này.

## 11. Một cách cài đặt hai stack khác: dồn chi phí vào enqueue

Ta cũng có thể cài đặt queue với **một stack chính có đỉnh là phần tử đầu queue** và một stack phụ:

```text
enqueue(x):
    chuyển toàn bộ main -> temp
    main.push(x)
    chuyển toàn bộ temp -> main

dequeue():
    return main.pop()
```

Giả sử main lưu đỉnh là phần tử cũ nhất. Mỗi `enqueue` phải chuyển `n` phần tử sang temp rồi chuyển lại, nên **O(n)** thời gian trong trường hợp có n phần tử; `dequeue` chỉ pop, **O(1)**. Đây là một thiết kế **đúng FIFO** nhưng không đạt mục tiêu O(1) khấu hao cho **mọi enqueue** trong chuỗi toàn thao tác thêm, vì chuyển đi chuyển lại các phần tử cũ.

Ví dụ nếu liên tục enqueue từ 1 đến N vào hàng đợi tăng dần, tổng số lượt di chuyển của cách dồn chi phí vào enqueue là:

\[
0+2+4+\cdots+2(N-1)=N(N-1)=\Theta(N^2).
\]

Ngược lại, **thuật toán lazy transfer** của bài giữ các phần tử trong in cho tới khi out rỗng, và **không chuyển ngược về in**. Vì vậy, cùng chuỗi N enqueue chỉ cần N lần push vào in, và các lần chuyển về sau cộng lại không quá N phần tử.

**Bài học thiết kế:** cùng là “hai stack cài một queue”, nhưng **quy tắc chuyển dữ liệu quyết định độ phức tạp**. Không thể khẳng định O(1) khấu hao nếu chưa biết các phần tử có bị chuyển lặp lại hay không.

## 12. So sánh với deque, mảng vòng và danh sách liên kết

**Deque** (*double-ended queue*) hỗ trợ thêm/xóa ở **cả đầu và cuối**, còn queue FIFO cơ bản chỉ cần thêm cuối và lấy đầu.

| Biểu diễn | Enqueue cuối | Dequeue đầu | Truy cập theo chỉ số | Ghi chú |
|---|---|---|---|---|
| **Hai stack, lazy transfer** | O(1) khấu hao | O(1) khấu hao; O(n) xấu nhất của một lần | Không tự hỗ trợ hiệu quả | Đơn giản để chứng minh amortized; có thể có đột biến độ trễ. |
| **Mảng vòng (circular buffer)** | O(1) khi còn ô; khấu hao nếu mở rộng theo cấp số nhân | O(1) khi không cần thu hẹp phức tạp | O(1) nếu có chỉ số vòng và dữ liệu liên tiếp | Giữ front/rear, không phải dời toàn bộ đuôi ở mỗi dequeue. |
| **Danh sách liên kết đơn có head và tail** | O(1) | O(1) | O(n) | Cấp phát hoặc quản lý nút cho mỗi phần tử. |
| **Deque thư viện chuẩn Python** | `append` ở cuối O(1) | `popleft` ở đầu O(1) | Chỉ số giữa không tối ưu như list | Hỗ trợ thêm/xóa hai đầu, nên thường là lựa chọn trực tiếp cho FIFO. |
| **Python list với `append` và `pop(0)`** | O(1) khấu hao | **O(n)** vì dịch phần tử phía sau | O(1) | Không thích hợp nếu thường xuyên lấy đầu. |

Trong Python, giải pháp thông dụng cho hàng đợi FIFO là `collections.deque`:

```python
from collections import deque

q = deque(["A", "B"])
q.append("C")
assert q.popleft() == "A"
assert q.popleft() == "B"
assert q.popleft() == "C"
assert not q
```

Tại sao vẫn học cài đặt bằng hai stack? Vì nó rèn cách **biến đổi giao diện trừu tượng**, **thiết kế bất biến** và **chứng minh khấu hao** — các kỹ năng còn áp dụng khi phân tích mảng động, heap, bảng băm hoặc cấu trúc dữ liệu có chuyển trạng thái từng đợt.

Nếu bài toán thật sự cần **thêm/xóa ở cả hai đầu**, cấu trúc hai stack như trình bày ở đây chỉ cung cấp **queue FIFO**, chưa phải **deque tổng quát**. Cần thêm giao diện, logic tái cân bằng và chứng minh riêng, hoặc chọn deque phù hợp.

## 13. Ứng dụng: duyệt đồ thị theo chiều rộng (BFS)

**Breadth-First Search (BFS)** dùng hàng đợi để xử lý các đỉnh theo thứ tự được phát hiện. Sau khi lấy một đỉnh ở đầu, ta thêm các đỉnh kề chưa thăm vào cuối. Điều này cần **FIFO** để duyệt từng lớp khoảng cách trên đồ thị không trọng số.

```python
def bfs(graph: dict[str, list[str]], start: str) -> list[str]:
    visited = {start}
    order: list[str] = []
    queue = TwoStackQueue[str]()
    queue.enqueue(start)

    while not queue.is_empty():
        current = queue.dequeue()
        order.append(current)

        for neighbor in graph.get(current, []):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.enqueue(neighbor)

    return order


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": []
}

assert bfs(graph, "A") == ["A", "B", "C", "D"]
```

Với biểu diễn **danh sách kề**, `V` đỉnh và `E` cạnh, BFS thực hiện O(V) thao tác queue thành công và xem các cạnh kề tổng cộng O(E) lần. Nếu enqueue/dequeue tốn **O(1) khấu hao**, tổng chi phí cho queue là O(V) và thời gian BFS là **O(V+E)** theo giả thiết kiểm tra tập `visited` có chi phí O(1) kỳ vọng cho mỗi đỉnh (trong mô hình bảng băm phù hợp).

Nếu thay bằng Python `list.pop(0)`, việc lấy đầu hàng đợi có thể liên tục dịch phần tử và làm tăng thời gian của phần quản lý queue trong những đồ thị có hàng đợi lớn. Vì vậy, **lựa chọn cấu trúc dữ liệu ảnh hưởng tổng độ phức tạp thuật toán**, dù các bước duyệt đỉnh/cạnh không đổi.

## 14. Những lỗi và giới hạn thường gặp

1. **Chuyển dữ liệu ngay khi có enqueue mới:** khi out vẫn còn phần tử cũ, phần tử mới có thể chen lên đỉnh out và phá FIFO.
2. **Chuyển ngược out về in nhiều lần:** một phần tử có thể bị sao chép qua lại, khiến chi phí tổng lên O(n²) cho một chuỗi dài.
3. **Nhầm chiều đỉnh stack:** danh sách Python `[A,B,C]` dùng cuối làm đỉnh, nên sau khi chuyển sẽ có `out=[C,B,A]` và `out[-1]=A`.
4. **Chỉ nhìn trường hợp xấu nhất một lần dequeue:** từ đó kết luận sai rằng mọi dequeue đều O(n).
5. **Coi khấu hao là kỳ vọng xác suất:** chứng minh bằng số lần chuyển đúng cho mọi chuỗi thao tác, không cần phân phối ngẫu nhiên.
6. **Gọi `pop(0)` trong một stack:** đó không phải thao tác pop ở đỉnh và tốn O(n) đối với Python list.
7. **Không xử lý queue rỗng:** `peek` và `dequeue` phải có hợp đồng khi không có dữ liệu.
8. **Chuyển từng phần tử trong in khi out chưa rỗng:** phá bất biến `reverse(out)+in` và gây lỗi thứ tự.
9. **Cho rằng hai stack này là deque:** thuật toán chỉ đáp ứng FIFO, không tự hỗ trợ `appendleft` hoặc `popright`.
10. **Bỏ qua chi phí cấp phát động:** `list.append` có thể có một lần O(n) khi mở rộng, dù vẫn O(1) khấu hao.
11. **Bỏ qua yêu cầu độ trễ:** một lần dequeue/peek có thể phải chuyển nhiều phần tử, không phù hợp với mọi ràng buộc thời gian thực.
12. **Cho rằng các đối tượng được copy sâu khi chuyển stack:** việc di chuyển tham chiếu không cách ly trạng thái mutable của phần tử.
13. **Không đồng bộ khi nhiều luồng sửa:** các thao tác riêng trên hai stack không tự hình thành một thao tác queue nguyên tử/linearizable khi có nhiều luồng đồng thời.
14. **Đếm thiếu chi phí nghiệp vụ:** queue xử lý thứ tự nhưng chi phí thực thi tác vụ lấy ra, sao chép payload hay truy vấn ngoài vẫn phải tính riêng.

## 15. Bài tập tự kiểm tra

**Câu 1.** Bắt đầu queue rỗng. Thực hiện `enqueue(1), enqueue(2), enqueue(3), dequeue(), enqueue(4), peek(), dequeue(), dequeue(), dequeue()`. Hãy ghi kết quả mỗi lần dequeue/peek và trạng thái hai stack sau từng lần chuyển.

**Câu 2.** Giả sử `out_stack=[7,5,3]` và `in_stack=[8,9]` (ghi từ đáy đến đỉnh). Thứ tự logic của queue từ đầu đến cuối là gì? Lệnh `dequeue` tiếp theo trả về gì?

**Câu 3.** Vì sao chỉ chuyển từ `in_stack` sang `out_stack` **khi out rỗng**? Hãy đưa ra ví dụ cho thấy chuyển sớm có thể làm sai FIFO.

**Câu 4.** Sau 100 lần enqueue liên tiếp, queue chưa từng dequeue/peek. Lần dequeue đầu tiên có thể cần bao nhiêu thao tác pop/push để chuyển dữ liệu? Điều đó có mâu thuẫn với O(1) khấu hao không?

**Câu 5.** Chứng minh mỗi phần tử trong thuật toán lazy transfer được `pop` khỏi in tối đa một lần và được `push` vào out tối đa một lần. Từ đó suy ra tổng độ phức tạp cho `m` thao tác queue.

**Câu 6.** Với hàm thế năng \(\Phi=2|\text{in\_stack}|\), một `dequeue()` gặp out rỗng và in có `k=6` phần tử có chi phí thực và chi phí khấu hao bằng bao nhiêu, nếu một push/pop tính là một đơn vị?

**Câu 7.** Một phương án hai stack chuyển hết phần tử của stack chính qua stack phụ mỗi lần enqueue, chèn mới rồi chuyển lại. Sau `N` lần enqueue liên tiếp, tổng số phần tử di chuyển có thể là bậc bao nhiêu?

**Câu 8.** Tại sao `collections.deque` thường phù hợp hơn khi triển khai một hàng đợi FIFO thực tế trong Python? Thuật toán hai stack có ưu điểm gì về mặt học thuật?

**Câu 9.** Khi dùng queue hai stack trong BFS danh sách kề, tại sao thời gian quản lý hàng đợi không làm tăng bậc O(V+E), với giả thiết quen thuộc về bảng băm?

**Câu 10.** Nếu ứng dụng cần bảo đảm **mỗi dequeue** chạy trong O(1) xấu nhất, có nên dùng thẳng phiên bản hai stack lazy transfer này không? Giải thích ngắn gọn.

### Gợi ý đáp án

1. `dequeue` thứ nhất trả **1**, lần `peek` trả **2**, các `dequeue` tiếp theo trả **2, 3, 4**. Sau ba enqueue đầu, in `[1,2,3]`; khi dequeue đầu tiên, chuyển thành out `[3,2,1]` rồi pop 1. Sau enqueue 4, in `[4]` còn out `[3,2]`; peek 2 không chuyển. Lấy 2, rồi 3, cuối cùng chuyển 4 để lấy 4.
2. `reverse([7,5,3])+[8,9]=[3,5,7,8,9]`. Lần dequeue tiếp theo trả **3**.
3. Vì out chứa các phần tử đã đến trước. Ví dụ out `[C,B]` có B ở đỉnh, in `[D]`; chuyển D lên out ngay sẽ khiến D được lấy trước B/C.
4. Có **100 pop từ in + 100 push vào out + 1 pop từ out**, tổng khoảng **201 thao tác stack**. Không mâu thuẫn: mỗi phần tử chỉ chuyển một lần trong toàn bộ chuỗi, nên tổng công việc vẫn O(m).
5. Mỗi phần tử đi `in → out → ra khỏi queue` và không quay về in. Do đó tổng số lần chuyển không quá số lần enqueue; cộng push/pop và kiểm tra trong m lời gọi được **O(m)**, tương đương O(1) khấu hao.
6. Chi phí thực `2·6+1=13`; thế năng giảm `12`, nên chi phí khấu hao `13-12=1`.
7. Mỗi lần thêm có thể chuyển khoảng `2n` phần tử cũ, tổng `2(0+1+\cdots+(N-1))=\Theta(N^2)`; không có O(1) khấu hao cho enqueue của cách đó.
8. `deque` hỗ trợ thêm/xóa hai đầu với chi phí hiệu quả và API thư viện phù hợp. Hai stack là ví dụ dễ hiểu để học **bất biến**, **chuyển biểu diễn** và **phân tích khấu hao**.
9. Mỗi đỉnh được enqueue tối đa một lần nhờ `visited`. Có O(V) thao tác queue, mỗi thao tác O(1) khấu hao, nên quản lý queue tốn O(V); duyệt danh sách kề tốn O(E), tổng O(V+E) theo giả thiết tra set O(1) kỳ vọng.
10. **Không nên coi phiên bản này là bảo đảm O(1) xấu nhất cho từng dequeue**: một lời gọi có thể chuyển Θ(n) phần tử. Cần mảng vòng không phát sinh chuyển đột ngột trong điều kiện dung lượng phù hợp, hoặc cấu trúc/phương pháp phân bổ lịch chuyển có bảo đảm thời gian xấu nhất.

## Ghi nhớ

**Hai stack có thể cài một queue FIFO** nếu dùng `in_stack` để nhận phần tử mới và `out_stack` để lấy phần tử cũ, **chỉ lật toàn bộ in sang out khi out rỗng**. Bất biến thứ tự là:

\[
\boxed{\operatorname{queue\_order}=\operatorname{reverse}(\text{out\_stack})+\text{in\_stack}}
\]

Mặc dù một `dequeue` hoặc `peek` có thể tốn **Θ(n)** do chuyển phần tử, **mỗi phần tử chỉ chuyển từ in sang out tối đa một lần**, nên tổng chi phí của `m` thao tác là **O(m)** và mỗi thao tác có chi phí **O(1) khấu hao**.

Để chọn cấu trúc cho bài toán thực, hãy xét **độ trễ xấu nhất, nhu cầu thêm/xóa hai đầu, bộ nhớ, đồng thời và API có sẵn**. Một `deque` hoặc mảng vòng có thể đơn giản hơn cho hàng đợi thông thường; hai stack đặc biệt hữu ích như một mô hình chứng minh bất biến và khấu hao.
