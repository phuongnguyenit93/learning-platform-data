# Đổi đệ quy thành ngăn xếp tường minh

> **Chương:** Ngăn xếp  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Khi một hàm tự gọi lại chính nó, chương trình cần nhớ những lời gọi đang chờ hoàn thành. Những thông tin đó thường được giữ trong **ngăn xếp lời gọi** (*call stack*). Ta có thể chuyển phần lớn thuật toán đệ quy sang dạng vòng lặp bằng cách tự tạo một **ngăn xếp tường minh** (*explicit stack*) và đưa các trạng thái công việc vào đó.

Phép chuyển đổi này không chỉ là “thay `recursive_call()` bằng `stack.append()`”. Nếu lời gọi còn công việc cần làm **sau khi hàm con trả về**, ta phải ghi nhớ cả vị trí tiếp tục, biến cục bộ và đôi khi là giá trị trả về. Bài học giải thích quy trình chuyển đổi ấy, từ bài toán đơn giản đến duyệt cây, DFS trên đồ thị và thuật toán có nhiều nhánh.

Trong học phần `COMPUTER_SCIENCE_DATA_STRUCTURES`, stack là một trong các cấu trúc nền tảng bên cạnh mảng, danh sách liên kết, queue, bảng băm, cây, heap và đồ thị. Hiểu cách đổi đệ quy sang stack giúp phân tích **bất biến, thời gian và bộ nhớ**, thay vì chỉ viết mã tránh lời gọi hàm.

## 1. Vì sao đệ quy cần ngăn xếp?

Xét hàm tính giai thừa:

```python
def factorial(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n <= 1:
        return 1
    return n * factorial(n - 1)
```

Khi chạy `factorial(4)`, lời gọi ngoài chưa thể nhân `4` cho tới khi `factorial(3)` trả kết quả. Tương tự, lời gọi `factorial(3)` cần đợi `factorial(2)`.

```text
Đang gọi xuống (push các lời gọi):
factorial(4)
  └─ factorial(3)
       └─ factorial(2)
            └─ factorial(1)  → 1

Đang trở về (pop theo LIFO):
factorial(2) → 2 × 1  = 2
factorial(3) → 3 × 2  = 6
factorial(4) → 4 × 6  = 24
```

Mỗi lời gọi đang hoạt động có một **khung lời gọi** (*call frame*) chứa thông tin cần thiết để tiếp tục sau khi lời gọi con hoàn thành. Tùy ngôn ngữ và runtime, khung có thể cần lưu:

- **Đối số và biến cục bộ:** ví dụ `n = 4`.
- **Điểm tiếp tục:** cần nhân `n` sau khi nhận kết quả từ lời gọi con.
- **Kết quả trung gian:** giá trị đã tính từ một nhánh trước.
- **Thông tin điều khiển trả về:** vị trí để chương trình tiếp tục sau lời gọi.

Ngăn xếp vận hành theo **LIFO** (*last in, first out*): khung được thêm vào sau cùng sẽ được hoàn tất và gỡ ra trước.

Một **stack tường minh** cũng dùng các thao tác cơ bản:

| Thao tác | Ý nghĩa | Ví dụ Python với `list` |
|---|---|---|
| `push(x)` | Đặt công việc mới lên đỉnh | `stack.append(x)` |
| `pop()` | Lấy công việc ở đỉnh | `stack.pop()` |
| `peek()` | Xem công việc ở đỉnh mà chưa lấy ra | `stack[-1]` |
| Kiểm tra rỗng | Biết còn công việc đang chờ không | `while stack:` |

Với `list` của Python, thêm/xóa cuối có chi phí **khấu hao `O(1)`** cho `append` và `O(1)` cho `pop()` cuối trong mô hình thường dùng; trong một lần mở rộng bộ đệm, `append` có thể tốn nhiều hơn. Một stack cũng có thể được cài bằng danh sách liên kết, nhưng cấu trúc phù hợp nhất phụ thuộc tải công việc.

### 1.1. Ngăn xếp lời gọi và ngăn xếp tường minh khác gì nhau?

**Call stack** được runtime quản lý khi chạy hàm đệ quy. Lập trình viên không trực tiếp quyết định chính xác bố cục của từng frame. **Explicit stack** là cấu trúc dữ liệu lập trình viên tự quản lý (chẳng hạn một `list` các đối tượng frame trong Python).

Chuyển sang ngăn xếp tường minh có thể giúp tránh giới hạn **độ sâu đệ quy của ngôn ngữ/runtime**, dễ quan sát các trạng thái chờ, hoặc tạm dừng và tiếp tục thuật toán theo ý muốn. Tuy nhiên:

- Nó **không xóa** nhu cầu lưu các trạng thái đang chờ; bộ nhớ vẫn có thể tăng theo độ sâu bài toán.
- Nó **không tự giảm** độ phức tạp thời gian của thuật toán.
- Stack tường minh thường được cấp phát trong vùng bộ nhớ quản lý đối tượng của chương trình, vẫn có thể hết bộ nhớ.
- Chi phí thực tế phụ thuộc cách biểu diễn frame, chi phí cấp phát và môi trường chạy.

## 2. Nguyên tắc chuyển đổi: từ lời gọi sang một bản ghi công việc

Đối với một hàm đệ quy tổng quát, hãy coi mỗi lời gọi như một **frame** có ít nhất ba nhóm thông tin:

```text
Frame = {
    arguments,      # đầu vào của lời gọi
    locals,         # dữ liệu cục bộ cần giữ khi trở về
    phase           # đang ở bước nào của hàm
}
```

Khi đó vòng lặp chính thường có dạng:

```text
stack = [frame_cho_loi_goi_dau_tien]

while stack không rỗng:
    frame = stack[-1]

    nếu frame ở ca cơ sở:
        tính kết quả của lời gọi này
        pop frame
        chuyển kết quả cho lời gọi cha (nếu có)

    ngược lại nếu frame cần gọi hàm con:
        lưu phase / dữ liệu sẽ cần sau khi con trả về
        push frame của hàm con

    ngược lại:
        dùng kết quả các lời gọi con để hoàn tất frame
        pop frame và truyền kết quả lên trên
```

### 2.1. Sáu bước để chuyển một hàm

1. **Xác định ca cơ sở**: lời gọi nào trả kết quả ngay và không tạo thêm lời gọi con?
2. **Liệt kê tham số và biến cần giữ**: sau khi gọi con xong, lời gọi cha còn dùng những giá trị nào?
3. **Đánh số trạng thái** (*phase* hoặc *program counter*): trước lời gọi con thứ nhất, chờ kết quả con thứ nhất, chờ kết quả con thứ hai, v.v.
4. **Chọn cách xử lý kết quả**: dùng biến `last_return`, lưu vào frame cha, hoặc phát sự kiện `EXIT` để xử lý sau.
5. **Thay lời gọi con bằng `push`**: cập nhật trạng thái cha **trước** khi đưa frame con lên stack; khung con sẽ chạy trước theo LIFO.
6. **Xác định bất biến và điều kiện dừng**: stack rỗng nghĩa là mọi công việc đã hoàn thành; mỗi khung phải tiến tới một trạng thái có thể kết thúc.

Không phải hàm đệ quy nào cũng cần một frame phức tạp. Nếu hàm chỉ gọi con rồi không còn việc gì phải làm, đôi khi mỗi mục của stack chỉ cần chứa **đầu vào**. Nếu hàm có tính toán hậu duyệt hoặc cần hai kết quả con, frame phải lưu **điểm tiếp tục và kết quả trung gian**.

### 2.2. Bất biến mô phỏng cần giữ

Một bất biến quan trọng là:

> Các frame trong explicit stack biểu diễn đúng những lời gọi đệ quy **đã bắt đầu nhưng chưa hoàn tất**, theo thứ tự từ lời gọi ngoài cùng đến lời gọi trong cùng. Frame trên đỉnh là công việc cần thực hiện kế tiếp.

Mỗi lần `push` mô phỏng một lời gọi sâu hơn. Mỗi lần `pop` mô phỏng một hàm hoàn thành. Với thuật toán có các bước trước và sau lời gọi con, trường `phase` cho phép trở về **đúng điểm tiếp tục**, thay vì lặp lại các công việc đã làm.

## 3. Ví dụ đơn giản: giai thừa và dữ liệu đang chờ

Hàm giai thừa ở phần mở đầu có một thao tác chờ: **nhân với `n` sau khi hàm con trả về**. Có thể mô phỏng bằng stack chỉ chứa các số cần nhân khi quay lui:

```python
def factorial_explicit_stack(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    pending = []
    for k in range(n, 1, -1):
        pending.append(k)       # công việc đang chờ sau lời gọi con

    result = 1                  # kết quả của ca cơ sở n <= 1
    while pending:
        k = pending.pop()       # lần lượt 2, 3, ..., n
        result *= k

    return result


assert factorial_explicit_stack(0) == 1
assert factorial_explicit_stack(1) == 1
assert factorial_explicit_stack(4) == 24
assert factorial_explicit_stack(6) == 720
```

Với `n = 4`:

| Bước | Stack `pending` (đáy → đỉnh) | `result` |
|---|---|---:|
| Đã mô phỏng các lời gọi xuống | `[4, 3, 2]` | 1 |
| Pop `2` | `[4, 3]` | 2 |
| Pop `3` | `[4]` | 6 |
| Pop `4` | `[]` | 24 |

Mỗi phần tử `k` là công việc “sau khi `factorial(k-1)` trả về, nhân với `k`”. Thứ tự pop `2,3,4` đúng bằng thứ tự các lời gọi đệ quy hoàn thành khi quay về.

**Độ phức tạp theo mô hình phép nhân đơn vị:** `O(n)` lượt nhân và `O(n)` bộ nhớ phụ cho stack. Với số nguyên rất lớn, chi phí nhân phụ thuộc số bit của số nguyên; `O(n)` ở đây nói đến **số thao tác** nhân, không phải thời gian tính toán bit chính xác.

### 3.1. Khi có thể thay hẳn bằng vòng lặp

Giai thừa còn có cách lặp gọn hơn:

```python
def factorial_loop(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    result = 1
    for k in range(2, n + 1):
        result *= k
    return result
```

Vòng lặp này không cần giữ toàn bộ danh sách các số sẽ nhân; bộ nhớ phụ là `O(1)` theo số biến thuật toán, bỏ qua bộ nhớ lưu số nguyên kết quả. **Không phải mọi thuật toán đệ quy đều rút được stack về vài biến như vậy.**

Nếu một bài toán có nhánh con và bước xử lý khi trở về, chúng ta cần cách mô phỏng tổng quát hơn dưới đây.

## 4. Ví dụ đầy đủ: Fibonacci với frame, phase và kết quả trả về

Xét định nghĩa Fibonacci đệ quy trực tiếp:

```python
def fibonacci_recursive(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n <= 1:
        return n
    return fibonacci_recursive(n - 1) + fibonacci_recursive(n - 2)
```

Một lời gọi `fib(n)` với `n > 1` cần tính **hai** lời gọi con và chỉ cộng kết quả khi cả hai hoàn tất. Do đó một frame cần lưu:

- `n`: đối số lời gọi hiện tại;
- `phase`: đã gọi con thứ nhất/con thứ hai chưa;
- `left`: kết quả của `fib(n-1)` sau khi nhận về.

Ta quy ước:

| `phase` | Ý nghĩa | Hành động kế tiếp |
|---:|---|---|
| 0 | Chưa gọi con thứ nhất | Đặt `phase=1` rồi push `fib(n-1)` |
| 1 | Con thứ nhất vừa trả về | Lưu kết quả vào `left`, đặt `phase=2`, push `fib(n-2)` |
| 2 | Con thứ hai vừa trả về | Cộng `left + last_return`, pop frame |
| Ca cơ sở `n≤1` | Không gọi con | Trả `n` và pop frame |

```python
from dataclasses import dataclass


@dataclass
class FibFrame:
    n: int
    phase: int = 0
    left: int = 0


def fibonacci_explicit_stack(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    stack = [FibFrame(n)]
    last_return = 0

    while stack:
        frame = stack[-1]

        if frame.n <= 1:
            last_return = frame.n
            stack.pop()
        elif frame.phase == 0:
            frame.phase = 1
            stack.append(FibFrame(frame.n - 1))
        elif frame.phase == 1:
            frame.left = last_return
            frame.phase = 2
            stack.append(FibFrame(frame.n - 2))
        else:
            last_return = frame.left + last_return
            stack.pop()

    return last_return


assert [fibonacci_explicit_stack(i) for i in range(8)] == [
    0, 1, 1, 2, 3, 5, 8, 13
]
```

### 4.1. Vì sao biến `last_return` không bị lẫn?

Vòng lặp luôn xử lý **frame trên cùng**. Khi frame con hoàn tất và bị pop, `last_return` là giá trị nó vừa trả. Frame cha lúc này nằm trên đỉnh:

- Nếu cha ở `phase=1`, giá trị mới trả là kết quả con thứ nhất; lưu vào `frame.left`.
- Nếu cha ở `phase=2`, `frame.left` đã giữ kết quả con thứ nhất, còn `last_return` là kết quả con thứ hai; cộng lại rồi trả lên cha tiếp theo.

Việc **đổi phase trước khi push con** là quyết định quan trọng. Nếu quên đổi, sau khi con hoàn thành, frame cha sẽ lặp lại lời gọi con đầu tiên vô hạn.

### 4.2. Đổi đệ quy không tự cải thiện thuật toán

Cách trên **mô phỏng đúng cây lời gọi Fibonacci ngây thơ**, vốn lặp lại nhiều bài toán con. Nó có thời gian tăng theo cấp số nhân (`Θ(φ^n)` trong mô hình cộng số nguyên đơn vị, với `φ = (1+√5)/2`) và độ sâu stack `O(n)`.

Nếu chỉ cần giá trị Fibonacci, giải pháp lặp với hai biến đạt `O(n)` phép cộng và `O(1)` bộ nhớ phụ:

```python
def fibonacci_linear(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a
```

Sự khác biệt này đến từ **thay đổi thuật toán**, không chỉ từ việc dùng stack tường minh. Nếu vẫn thực hiện y nguyên các lời gọi con, số lần tính toán không giảm.

## 5. Cây nhị phân: mô phỏng thao tác trước và sau lời gọi con

Một ví dụ rất phổ biến là duyệt **hậu tự** (*postorder*): xử lý cây con trái, rồi cây con phải, cuối cùng mới xử lý nút hiện tại.

```python
def postorder_recursive(root) -> list[str]:
    output = []

    def visit(node) -> None:
        if node is None:
            return
        visit(node.left)
        visit(node.right)
        output.append(node.value)

    visit(root)
    return output
```

Nếu chỉ đưa các nút vào stack mà không lưu trạng thái, ta dễ xử lý nút **trước** các cây con, dẫn đến thứ tự tiền tự (*preorder*) thay vì hậu tự.

### 5.1. Cặp sự kiện `ENTER` / `EXIT`

Giải pháp là đặt vào stack hai loại công việc:

- `ENTER(node)`: còn phải khám phá các cây con của nút.
- `EXIT(node)`: đã hoàn tất các cây con; có thể xử lý nút.

Vì stack là LIFO, muốn thực thi **trái → phải → nút**, ta phải **push theo thứ tự ngược**:

```text
Khi ENTER(node) được lấy ra:
    push EXIT(node)
    push ENTER(node.right)
    push ENTER(node.left)

Thứ tự thực thi:
    ENTER(left), ... , ENTER(right), ... , EXIT(node)
```

### 5.2. Mã Python hoàn chỉnh

```python
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TreeNode:
    value: str
    left: TreeNode | None = None
    right: TreeNode | None = None


def postorder_explicit_stack(root: TreeNode | None) -> list[str]:
    output: list[str] = []
    stack: list[tuple[TreeNode | None, bool]] = [(root, False)]

    while stack:
        node, exiting = stack.pop()

        if node is None:
            continue

        if exiting:
            output.append(node.value)
        else:
            stack.append((node, True))          # xử lý sau hai con
            stack.append((node.right, False))  # con phải chạy sau
            stack.append((node.left, False))   # con trái chạy trước

    return output


#          A
#        /   \
#       B     C
#      /
#     D

tree = TreeNode(
    "A",
    left=TreeNode("B", left=TreeNode("D")),
    right=TreeNode("C"),
)

assert postorder_explicit_stack(tree) == ["D", "B", "C", "A"]
assert postorder_explicit_stack(None) == []
```

Mã trên giả định **cây hữu hạn, không có chu trình**; với một đồ thị có chu trình, tự push các liên kết con như vậy có thể không kết thúc. Để duyệt đồ thị cần theo dõi đỉnh đã thăm hoặc một trạng thái duyệt phù hợp.

### 5.3. Theo dõi thứ tự phát sự kiện

Với cây trên:

```text
            A
           / \
          B   C
         /
        D

ENTER(A)
  ENTER(B)
    ENTER(D)
    EXIT(D)    → xuất D
  EXIT(B)      → xuất B
  ENTER(C)
  EXIT(C)      → xuất C
EXIT(A)        → xuất A
```

**Độ phức tạp:** mỗi nút được lấy ra trong sự kiện ENTER và EXIT một lần, nên tổng thời gian `O(n)`, chưa tính công việc xử lý mỗi nút. Stack tại một thời điểm chứa các nhánh/công việc còn chờ, có cận `O(h)` với cây nhị phân và cách push này, trong đó `h` là chiều cao cây; kết quả `output` dùng thêm `O(n)` bộ nhớ.

Nếu cây bị lệch thành chuỗi, `h = Θ(n)`. Với cây cân bằng, `h = Θ(log n)`. Cả đệ quy và stack tường minh đều phải trả chi phí theo độ sâu khi mô phỏng một lượt duyệt sâu trước như vậy.

## 6. DFS trên đồ thị: lưu trạng thái duyệt láng giềng

Cây có một cấu trúc cha–con rõ ràng; **đồ thị** có thể có chu trình và nhiều đường tới cùng đỉnh. Thuật toán **DFS** (*depth-first search*) phải lưu tập `visited` để không mở lại vô hạn một đỉnh đã xử lý.

Giả sử `graph[v]` là **danh sách có thứ tự** các đỉnh kề của `v`, và mọi đỉnh được tham chiếu đều có khóa trong `graph`.

### 6.1. DFS đệ quy

```python
def dfs_recursive(graph: dict[str, list[str]], start: str) -> list[str]:
    visited: set[str] = set()
    order: list[str] = []

    def visit(vertex: str) -> None:
        if vertex in visited:
            return

        visited.add(vertex)
        order.append(vertex)

        for neighbor in graph[vertex]:
            visit(neighbor)

    visit(start)
    return order
```

Khác với duyệt hậu tự của cây, hàm này ghi nhận đỉnh lúc **vừa vào lời gọi**. Sau đó nó duyệt từng láng giềng theo thứ tự và phải biết **mình đã duyệt tới láng giềng thứ mấy** khi quay về.

### 6.2. Frame có chỉ số láng giềng tiếp theo

Để giữ **đúng cùng thứ tự DFS như phiên bản đệ quy**, có thể lưu `next_index` trong mỗi frame:

```python
from dataclasses import dataclass


@dataclass
class DFSFrame:
    vertex: str
    next_index: int = 0


def dfs_explicit_stack(
    graph: dict[str, list[str]], start: str
) -> list[str]:
    visited = {start}
    order = [start]
    stack = [DFSFrame(start)]

    while stack:
        frame = stack[-1]
        neighbors = graph[frame.vertex]

        if frame.next_index == len(neighbors):
            stack.pop()  # đã đi hết các cạnh của đỉnh này
            continue

        neighbor = neighbors[frame.next_index]
        frame.next_index += 1  # lưu chỗ tiếp tục trước khi đi sâu

        if neighbor in visited:
            continue

        visited.add(neighbor)
        order.append(neighbor)
        stack.append(DFSFrame(neighbor))

    return order


graph = {
    "A": ["B", "C"],
    "B": ["C", "D"],
    "C": ["X"],
    "D": [],
    "X": [],
}

assert dfs_recursive(graph, "A") == ["A", "B", "C", "X", "D"]
assert dfs_explicit_stack(graph, "A") == ["A", "B", "C", "X", "D"]
```

**Bất biến:** mỗi đỉnh trong `visited` đã được đánh dấu đúng một lần; với mỗi `DFSFrame(v,i)`, các láng giềng ở vị trí `0..i-1` đã được xem xét, còn các vị trí `i..len(graph[v])-1` chưa được xử lý bởi frame đó. Khi một frame con hoàn thành, frame cha tiếp tục đúng từ `next_index` đã lưu.

**Độ phức tạp:** mỗi đỉnh được push một lần và mỗi cạnh trong danh sách kề được xem xét một lần, nên thời gian `O(V+E)` cho phần đồ thị có thể đi tới từ `start`. Tập `visited` dùng `O(V)` bộ nhớ; stack có tối đa `O(V)` frame (mỗi đỉnh đang trên nhánh DFS xuất hiện một lần). Nếu chỉ cần duyệt **một thành phần liên thông hoặc vùng có thể đi tới**, các cận có thể tính theo số đỉnh/cạnh thực sự được xét.

### 6.3. Vì sao `stack.extend(reversed(neighbors))` không phải lúc nào cũng tương đương tuyệt đối?

Một biến thể ngắn thường dùng:

```python
stack = [start]
while stack:
    vertex = stack.pop()
    # xử lý vertex ...
    for neighbor in reversed(graph[vertex]):
        stack.append(neighbor)
```

Mẫu này chỉ là **khung ý tưởng**, chưa xử lý chu trình hay đỉnh lặp, nên **chưa thể dùng trực tiếp** trên đồ thị tổng quát. Cần chính sách `visited`, và cần phân biệt **đánh dấu khi push** với **đánh dấu khi pop**.

Ví dụ đồ thị ở trên:

```text
A: B, C
B: C, D
C: X
D: (không có cạnh)
X: (không có cạnh)
```

Nếu đánh dấu đỉnh là visited **ngay khi push tất cả láng giềng**, `C` có thể đã được đánh dấu từ lúc xử lý `A`; khi xử lý `B`, cạnh `B → C` sẽ bị bỏ qua, nên thứ tự kết quả có thể là `A, B, D, C, X` thay vì thứ tự đệ quy `A, B, C, X, D`.

Nếu đánh dấu khi pop và cho phép nhiều bản sao đang chờ trong stack, một biến thể có thể tái tạo thứ tự tiền duyệt trong nhiều trường hợp, nhưng số phần tử **đang chờ** có thể tăng đến `O(E)`. Muốn mô phỏng chính xác tiến trình lời gọi đệ quy và có cận stack `O(V)`, cách dùng **frame giữ chỉ số láng giềng** ở trên là dễ kiểm chứng hơn.

Đừng nhầm **DFS dùng stack** với **BFS dùng queue**: thay stack bằng queue làm thay đổi chiến lược khám phá, không chỉ là một chi tiết triển khai.

## 7. Quay lui (*backtracking*): phải mô phỏng cả bước hoàn tác

Một số lời gọi đệ quy thay đổi trạng thái dùng chung trước khi đi sâu, rồi **hoàn tác** sau khi hàm con trở về. Nếu chỉ push các đầu vào mà quên bước hoàn tác, các nhánh có thể làm nhiễm trạng thái của nhau.

Ví dụ liệt kê các tập con của danh sách `items`, theo thứ tự **không chọn phần tử trước, chọn sau**:

```python
def subsets_recursive(items: list[str]) -> list[tuple[str, ...]]:
    result: list[tuple[str, ...]] = []
    path: list[str] = []

    def visit(i: int) -> None:
        if i == len(items):
            result.append(tuple(path))
            return

        visit(i + 1)             # nhánh không chọn items[i]
        path.append(items[i])    # chọn
        visit(i + 1)             # nhánh có chọn
        path.pop()               # hoàn tác khi quay về

    visit(0)
    return result
```

Có thể mô phỏng bằng stack chứa **sự kiện điều khiển**:

- `VISIT(i)`: xử lý lựa chọn ở vị trí `i`.
- `CHOOSE(i)`: thêm `items[i]` vào `path`.
- `UNDO`: bỏ phần tử vừa thêm sau khi nhánh chọn đã hoàn thành.

```python
def subsets_explicit_stack(items: list[str]) -> list[tuple[str, ...]]:
    result: list[tuple[str, ...]] = []
    path: list[str] = []
    stack: list[tuple[str, int]] = [("VISIT", 0)]

    while stack:
        action, i = stack.pop()

        if action == "CHOOSE":
            path.append(items[i])
        elif action == "UNDO":
            path.pop()
        else:  # VISIT
            if i == len(items):
                result.append(tuple(path))
                continue

            # Push ngược thứ tự cần chạy:
            # VISIT(không chọn), CHOOSE, VISIT(có chọn), UNDO
            stack.append(("UNDO", i))
            stack.append(("VISIT", i + 1))
            stack.append(("CHOOSE", i))
            stack.append(("VISIT", i + 1))

    return result


items = ["A", "B"]
expected = [(), ("B",), ("A",), ("A", "B")]
assert subsets_recursive(items) == expected
assert subsets_explicit_stack(items) == expected
```

**Bất biến:** `path` luôn là tập các lựa chọn đang có hiệu lực của nhánh đang xử lý; mỗi sự kiện `CHOOSE` được ghép với một `UNDO` sau khi nhánh chọn kết thúc. Với input `n` phần tử, có `2^n` tập con; chỉ riêng việc tạo và lưu toàn bộ kết quả đã có thể tốn `Θ(n·2^n)` thời gian/bộ nhớ trong trường hợp xấu nhất. Việc đổi đệ quy sang stack không làm mất bản chất tăng theo hàm mũ của bài toán liệt kê.

Trong các bài như N-Queens hoặc tìm đường có quay lui, frame còn có thể phải lưu **lựa chọn tiếp theo cần thử**, các thay đổi trạng thái đã thực hiện và thông tin cần khôi phục. Có trường hợp dễ viết hơn bằng cách để mỗi frame có một bản sao trạng thái độc lập; cách đó đơn giản hóa hoàn tác nhưng có thể tăng mạnh bộ nhớ.

## 8. Khi nào stack chỉ cần lưu nút, khi nào phải lưu frame?

Ba kiểu mô phỏng có độ phức tạp cài đặt khác nhau:

| Dạng đệ quy | Nội dung tối thiểu của phần tử stack | Ví dụ |
|---|---|---|
| **Chỉ đi sâu**, xử lý khi lấy công việc ra; không cần quay lại đúng dòng lệnh | Đối số hoặc nút đang chờ | Một kiểu DFS tiền duyệt đơn giản, với quy tắc visited phù hợp |
| **Xử lý sau khi đi sâu** (*postorder*) | Sự kiện `ENTER/EXIT` hoặc trạng thái đã mở rộng | Duyệt cây hậu tự, tính kết quả sau các con |
| **Nhiều lời gọi con, kết quả trung gian** | Đối số, `phase`, biến cục bộ, kết quả con | Fibonacci đệ quy trực tiếp, parser đệ quy |
| **Lặp qua nhiều con theo thứ tự** | Nút + vị trí con tiếp theo hoặc iterator | DFS trên danh sách kề |
| **Thay đổi rồi hoàn tác trạng thái** | Sự kiện `CHOOSE/UNDO` hoặc frame chứa trạng thái cần phục hồi | Sinh tập con, N-Queens, tìm kiếm quay lui |

Điều quyết định không phải tên thuật toán, mà là câu hỏi: **Sau khi lời gọi con trở về, lời gọi cha còn phải làm gì?** Nếu câu trả lời không phải “không làm gì”, hãy biểu diễn phần công việc chờ ấy một cách tường minh.

## 9. So sánh thời gian và bộ nhớ

Gọi `d` là độ sâu lời gọi lớn nhất, `n` là số nút cây và `V,E` lần lượt là số đỉnh và cạnh của đồ thị. Bảng sau dùng mô hình tính toán thao tác cơ bản có chi phí hằng số.

| Bài toán | Đệ quy | Stack tường minh | Bộ nhớ cần lưu công việc |
|---|---|---|---|
| Giai thừa đệ quy trực tiếp | `O(n)` lời gọi | `O(n)` thao tác trong bản mô phỏng | `O(n)` frame/số chờ; vòng lặp tối ưu có thể `O(1)` biến |
| Fibonacci ngây thơ | Tăng theo cấp số nhân | Vẫn tăng theo cấp số nhân nếu mô phỏng y nguyên | `O(n)` theo độ sâu; DP có thể tốt hơn |
| Hậu tự cây nhị phân | `O(n)` | `O(n)` | `O(h)` stack, với `h` là chiều cao |
| DFS đồ thị theo danh sách kề | `O(V+E)` | `O(V+E)` với frame/iterator | `O(V)` visited + `O(V)` stack frame |
| Sinh toàn bộ tập con | Ít nhất số lượng kết quả theo hàm mũ | Tương tự nếu vẫn xuất đủ tập con | Đầu ra có thể `Θ(n·2^n)`, riêng công việc thường `O(n)` |
| Một thuật toán đệ quy tổng quát sâu `d` | Call stack thường theo `d` | Explicit stack thường theo `d` khi mô phỏng sát | Hằng số mỗi frame có thể khác nhau |

**Đổi biểu diễn không phải đổi chiến lược tìm kiếm.** Một số thuật toán có thể được cải thiện bằng quy hoạch động, cắt tỉa hoặc thay cách duyệt, nhưng đó là những **thay đổi thuật toán riêng**. Ví dụ dùng bảng băm để memoize Fibonacci làm giảm số lời gọi lặp lại; nó không phải kết quả tự động của thao tác `push/pop`.

### 9.1. Độ sâu lớn và lỗi tràn stack

Trong Python, đệ quy quá sâu thường gặp giới hạn đệ quy trước khi hoàn tất. Stack tường minh bằng `list` có thể tránh **giới hạn độ sâu lời gọi hàm Python**, vì vòng lặp vẫn nằm trong một lời gọi hàm.

Tuy nhiên, nếu đầu vào tạo hàng triệu frame và mỗi frame là một đối tượng, explicit stack vẫn tiêu tốn rất nhiều bộ nhớ, có thể khiến chương trình hết bộ nhớ. Cũng cần tính chi phí giữ graph, cây, tập `visited` và đầu ra; không thể chỉ so kích thước của call stack với một danh sách đối tượng.

Trong một số ngôn ngữ hoặc trình biên dịch, **tối ưu hóa lời gọi đuôi** (*tail-call optimization*) có thể loại bỏ việc tăng chiều sâu call stack cho một dạng đệ quy nhất định; Python không bảo đảm tối ưu hóa này theo cách có thể dựa vào cho chương trình thông thường. Vì vậy lợi ích của chuyển đổi phải đánh giá theo môi trường chạy thực tế.

## 10. Mẫu kiểm tra tính đúng đắn của phép chuyển đổi

Trước khi thay mã đệ quy bằng mã lặp trong một dự án, nên kiểm tra bốn lớp tính chất.

### 10.1. Hành vi đầu vào – đầu ra

- **Ca rỗng hoặc ca cơ sở:** cây rỗng, danh sách không có phần tử, `n=0` hoặc `n=1`.
- **Ca nhỏ có thể tính tay:** `factorial(4)=24`, `fib(7)=13`, hậu tự cây `D,B,C,A`.
- **Thứ tự có ý nghĩa:** DFS giữ thứ tự láng giềng, liệt kê tập con theo quy ước đã định.
- **Đầu vào không hợp lệ:** số âm, khóa không có trong graph, cấu trúc có chu trình trái hợp đồng.

### 10.2. Bất biến frame

Đối với mỗi frame đang có trong stack:

1. Đối số là đầu vào của đúng một lời gọi chưa hoàn thành.
2. `phase` phản ánh chính xác các bước và lời gọi con đã hoàn tất.
3. Những kết quả trung gian được lưu không bị ghi đè trước khi sử dụng.
4. Sau một lần pop, frame cha nhận đúng kết quả hoặc bắt đầu đúng công việc tiếp theo.

Một kỹ thuật gỡ lỗi hữu ích là in ra chuỗi sự kiện `ENTER/EXIT` và độ sâu stack ở các ví dụ nhỏ, rồi đối chiếu với thứ tự đi vào/đi ra của bản đệ quy. Không cần in toàn bộ trạng thái với đầu vào lớn.

### 10.3. Điều kiện kết thúc

Vòng lặp `while stack:` chỉ kết thúc nếu số công việc được sinh **hữu hạn** và mọi frame cuối cùng đạt trạng thái pop. Chỉ có điều kiện `stack` không rỗng là **chưa đủ** để chứng minh kết thúc.

Ví dụ:

- Fibonacci: các lời gọi con có đối số nhỏ hơn và dừng ở `n ≤ 1`; mỗi frame có số phase hữu hạn.
- Hậu tự cây: giả định cây hữu hạn, không có chu trình; mỗi nút phát số sự kiện hữu hạn.
- DFS đồ thị: đỉnh được đánh dấu khi khám phá, không push lại đỉnh đã thăm; mỗi cạnh được xét hữu hạn lần.
- Backtracking: `i` tăng cho tới `len(items)`, và các sự kiện hoàn tác không tạo thêm nhánh vô hạn.

### 10.4. Quy tắc lỗi và thay đổi trạng thái

Khi đệ quy có khối `finally`, hoàn tác trạng thái hoặc xử lý ngoại lệ, bản chuyển đổi phải mô phỏng cả phần đó. Không thể chỉ thay các lời gọi bằng `push` rồi bỏ qua những hành động bắt buộc khi thoát sớm.

Nếu có thao tác **hủy giữa chừng**, stack tường minh còn có thể cần một quy tắc dọn các frame hoặc phục hồi trạng thái trước khi trả về. Sự khớp nhau về kết quả bình thường chưa đủ nếu hành vi khi lỗi cũng thuộc hợp đồng thuật toán.

## 11. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Push các nút con theo cùng thứ tự mình muốn duyệt | Stack là LIFO nên thứ tự xử lý bị đảo | Push theo **thứ tự ngược** hoặc lưu chỉ số con tiếp theo |
| Chỉ lưu đối số, không lưu chỗ tiếp tục | Không biết lời gọi cha cần làm gì sau khi con trả về | Thêm `phase`, kết quả trung gian hoặc sự kiện EXIT |
| Không cập nhật `phase` trước khi push con | Quay về lại gọi đúng con cũ mãi | Lưu `phase` mới **trước** `push` |
| Lấy frame khỏi stack quá sớm | Mất biến cục bộ cần dùng khi con trả về | Giữ frame cha cho tới khi hoàn tất |
| Quên đánh dấu `visited` khi duyệt đồ thị | Chu trình có thể gây lặp vô hạn hoặc mở lại đỉnh | Duy trì tập đỉnh đã thăm và thời điểm đánh dấu nhất quán |
| Đánh dấu DFS theo cách khác nhưng kỳ vọng đúng thứ tự cũ | Cạnh chéo có thể đổi thứ tự tiền duyệt | Dùng frame chứa `next_index` nếu yêu cầu khớp đệ quy |
| Chỉ dùng trạng thái `ENTER` cho hậu tự cây | Xử lý cha trước con hoặc bỏ việc xử lý sau con | Thêm `EXIT` hoặc `expanded` |
| Quên `UNDO` trong backtracking | Trạng thái nhánh trước rò sang nhánh sau | Ghép mỗi thay đổi với một bước hoàn tác |
| Nghĩ explicit stack dùng `O(1)` bộ nhớ | Vẫn cần lưu các frame đang chờ | Tính cận theo độ sâu hoặc số mục đã push |
| Nghĩ chuyển sang stack sẽ luôn nhanh hơn | Chi phí thuật toán có thể giữ nguyên, frame tường minh cũng có overhead | Phân tích và đo theo trường hợp sử dụng |
| Dùng kết quả cuối `last_return` sai thời điểm | Ghép kết quả từ hai lời gọi con sai | Chỉ đọc sau khi frame con tương ứng bị pop |
| Không xét đệ quy có tác dụng phụ/ngoại lệ | Hành vi khác bản gốc khi lỗi hoặc thoát sớm | Mô hình hóa cả side effect, hoàn tác và cleanup |

## 12. Bài tập tự luyện và gợi ý

**Bài 1 — Thứ tự pop.** Với `factorial(5)`, phiên bản lưu các phép nhân chờ sẽ push những số nào, và pop theo thứ tự nào? Kết quả cuối?

*Gợi ý:* Push `5,4,3,2` (đáy đến đỉnh), pop `2,3,4,5`; kết quả `120`.

**Bài 2 — Ca cơ sở.** Vì sao phiên bản Fibonacci có frame cần pop ngay khi `n≤1`, và `last_return` nhận giá trị nào trong hai trường hợp `n=0`, `n=1`?

*Gợi ý:* Đây là ca không sinh lời gọi con; trả lần lượt `0` và `1` cho frame cha đang chờ.

**Bài 3 — Phase.** Trong `FibFrame(n)` với `n>1`, vì sao phải đặt `phase=1` trước khi push lời gọi `fib(n-1)`? Sau khi lời gọi con trả về, điều gì phải được lưu?

*Gợi ý:* Nếu không đổi phase, frame sẽ push lại cùng lời gọi khi quay về. Sau khi con thứ nhất xong, lưu `last_return` vào `left`.

**Bài 4 — Hậu tự.** Cho cây nhị phân:

```text
       R
      / \
     P   Q
      \
       S
```

Viết thứ tự hậu tự và thứ tự push các sự kiện từ `ENTER(R)`.

*Gợi ý:* Hậu tự `S, P, Q, R`. Từ `ENTER(R)`, push `EXIT(R)`, `ENTER(Q)`, `ENTER(P)` để `P` được khám phá trước.

**Bài 5 — DFS.** Với `A:[B,C]`, `B:[C,D]`, `C:[X]`, `D:[]`, `X:[]`, giải thích vì sao một frame `DFSFrame(B, 1)` cần giữ `next_index` khi DFS đang đi sâu qua `C`.

*Gợi ý:* Khi xử lý xong `C` và `X`, DFS phải trở về `B` và tiếp tục xét láng giềng kế tiếp (`D`), không xét lại `C`.

**Bài 6 — Độ phức tạp.** Một cây nhị phân có `n` nút và chiều cao `h`. So sánh chi phí stack của hậu tự đệ quy và hậu tự tường minh, không tính mảng kết quả.

*Gợi ý:* Cả hai có thể dùng `O(h)` trạng thái đang chờ. Ở cây lệch, `h=Θ(n)`; ở cây cân bằng, `h=Θ(log n)`.

**Bài 7 — Phân biệt hai cải tiến.** Vì sao `fibonacci_explicit_stack(40)` vẫn chậm hơn nhiều so với `fibonacci_linear(40)` dù bản thứ nhất không gọi đệ quy?

*Gợi ý:* Bản tường minh vẫn duyệt cây lời gọi chứa nhiều bài toán con lặp lại; bản lặp tuyến tính dùng quy hoạch động với hai giá trị.

**Bài 8 — Quay lui.** Khi liệt kê tập con của `["A","B"]`, nếu bỏ sự kiện `UNDO` ở bản tường minh, `path` sẽ sai như thế nào?

*Gợi ý:* Một phần tử đã thêm ở nhánh trước có thể còn nằm trong `path` khi quay về nhánh khác, nên tập con tiếp theo có thể bị thừa giá trị.

**Bài 9 — Điều kiện dừng.** Vì sao một vòng `while stack:` không bảo đảm tự kết thúc nếu mỗi frame có thể push thêm chính nó mà không đổi trạng thái?

*Gợi ý:* Chưa có một đại lượng tiến triển giảm hoặc trạng thái được tiêu thụ; stack có thể phát sinh công việc vô hạn.

**Bài 10 — Chọn cấu trúc.** Một ứng dụng cần DFS trên đồ thị lớn, sâu, đồng thời phải giữ thứ tự thăm đỉnh giống bản đệ quy theo danh sách kề. Đề xuất biểu diễn stack và liệt kê các trường chính của mỗi frame.

*Gợi ý:* Dùng stack các frame `(vertex, next_index)` và tập `visited`; tăng `next_index` trước khi đi sâu. Với danh sách kề cố định trong lúc duyệt, thời gian `O(V+E)`, bộ nhớ `O(V)` cho stack frame và visited.

---

**Điểm cần nắm:** Đổi đệ quy thành ngăn xếp tường minh nghĩa là **chủ động biểu diễn các lời gọi đang chờ**. Một công việc đơn giản có thể chỉ cần đối số; thuật toán cần xử lý sau lời gọi con phải có **`phase`, kết quả trung gian hoặc sự kiện `ENTER/EXIT`**. Với DFS, cần lưu vị trí láng giềng và xử lý `visited`; với quay lui, phải bảo đảm hoàn tác trạng thái. Stack tường minh giúp kiểm soát việc duyệt sâu nhưng **không tự giảm** số thao tác hay bộ nhớ thuật toán: cần luôn kiểm tra bất biến, thứ tự thực hiện, điều kiện kết thúc và độ phức tạp.
