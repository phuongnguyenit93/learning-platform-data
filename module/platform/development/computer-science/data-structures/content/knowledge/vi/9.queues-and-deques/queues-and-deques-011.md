# Cài đặt ngăn xếp bằng hàng đợi và đánh đổi phép toán

Trong học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, một cấu trúc dữ liệu không chỉ được nhận diện bằng cách lưu các phần tử trong bộ nhớ mà còn bằng **hợp đồng thao tác** mà nó cung cấp. Ta có thể mô phỏng một **ngăn xếp (stack)** chỉ bằng những thao tác của **hàng đợi (queue)**, nhưng phải chủ động trả chi phí để biến thứ tự **FIFO** thành **LIFO**.

Bài học thuộc chương **Hàng đợi và deque**, tập trung vào hai cách đánh đổi:

- **`push` đắt, `pop` rẻ:** tổ chức lại hàng đợi ngay khi thêm phần tử để phần tử mới nằm ở đầu hàng đợi.
- **`push` rẻ, `pop` đắt:** cứ đưa phần tử mới vào cuối hàng đợi, đến khi lấy ra mới chuyển các phần tử cũ ra phía sau.

Ta sẽ cài đặt bằng **một hàng đợi** và mô tả biến thể dùng **hai hàng đợi**, chứng minh tính đúng theo bất biến, lập bảng độ phức tạp thời gian/bộ nhớ, tính chi phí của các chuỗi thao tác và chọn chiến lược theo tải sử dụng. Cách tư duy này còn giúp hiểu các cấu trúc xây dựng từ mảng, danh sách liên kết, bảng băm, cây, heap và đồ thị.

## 1. Hai hợp đồng trừu tượng trái chiều: LIFO và FIFO

### 1.1. Ngăn xếp (stack)

Stack tuân theo **LIFO — Last In, First Out**: phần tử được thêm sau cùng là phần tử được lấy ra đầu tiên. Các thao tác thường gặp:

| Thao tác | Ý nghĩa |
|---|---|
| `push(x)` | Đưa `x` lên **đỉnh** ngăn xếp. |
| `pop()` | Lấy ra và loại bỏ phần tử tại đỉnh. |
| `top()` hoặc `peek()` | Đọc phần tử đỉnh mà không loại bỏ. |
| `is_empty()` / `size()` | Kiểm tra rỗng hoặc số phần tử. |

Sau các lệnh:

```text
push(A)
push(B)
push(C)
```

Ngăn xếp có thứ tự từ **đỉnh đến đáy** là:

```text
     ┌───┐
top  │ C │  ← pop() phải trả C
     ├───┤
     │ B │
     ├───┤
     │ A │
     └───┘
```

`pop()` tiếp theo trả `B`, rồi `A`. Nếu stack rỗng, `pop()` và `top()` phải có hành vi được đặc tả, chẳng hạn ném ngoại lệ; không được âm thầm trả một giá trị có thể là phần tử hợp lệ.

### 1.2. Hàng đợi (queue)

Queue tuân theo **FIFO — First In, First Out**: phần tử vào trước được lấy ra trước.

| Thao tác | Ý nghĩa |
|---|---|
| `enqueue(x)` | Thêm `x` vào **cuối** hàng đợi. |
| `dequeue()` | Lấy và xóa phần tử ở **đầu** hàng đợi. |
| `front()` hoặc `peek()` | Đọc phần tử đầu, không xóa. |
| `is_empty()` / `size()` | Kiểm tra rỗng hoặc đếm phần tử. |

Ví dụ:

```text
enqueue(A), enqueue(B), enqueue(C)

ĐẦU                                  CUỐI
 ↓                                     ↓
[A] ─────────────────► [B] ─────────► [C]

dequeue() trả A, không phải C.
```

Như vậy, stack và queue **khác nhau về hợp đồng lấy phần tử**, dù đều có thể lưu cùng các giá trị. Nếu chỉ gọi `enqueue` khi thêm và `dequeue` khi lấy, ta thu được queue chứ **không phải stack**.

### 1.3. Đặc tả bài toán

Yêu cầu: xây một đối tượng hỗ trợ `push`, `pop`, `top`, `size` bằng cách dùng một hoặc hai queue làm nơi lưu các phần tử. Trong các thuật toán chính, ta chỉ sử dụng **thao tác hàng đợi ở hai đầu**:

- Thêm vào cuối: `enqueue`.
- Lấy/xóa ở đầu: `dequeue`.
- Đọc ở đầu: `front`.
- Hỏi số phần tử: `size`.

Ta **không** giả định queue hỗ trợ lấy trực tiếp phần tử ở cuối, truy cập theo chỉ số bất kỳ hay xóa ở đuôi. Nếu dùng những chức năng đó của một `deque` cụ thể, bài toán không còn bị giới hạn bởi giao diện queue thuần túy.

## 2. Giả định để phân tích Big-O

Các lập luận dưới đây dùng mô hình queue mà:

- `enqueue` vào cuối có thời gian **O(1)**; nếu queue được cài bằng mảng động, đây có thể là **O(1) khấu hao** khi tăng dung lượng theo chiến lược phù hợp.
- `dequeue` từ đầu và `front` của queue có **O(1)** trong cài đặt phù hợp, chẳng hạn danh sách liên kết có `head/tail` hoặc bộ đệm vòng.
- `size` và kiểm tra rỗng có O(1), bằng cách duy trì bộ đếm.
- Một phần tử được truyền hoặc chuyển giữa các queue có chi phí O(1) cho **tham chiếu/giá trị kích thước cố định**; không tính sao chép sâu đối tượng phức tạp.
- `n` là số phần tử trong **stack tại thời điểm thao tác**; với `push`, ta nêu rõ đang tính trước hay sau khi thêm.

Nếu dùng một mảng Python thông thường với `pop(0)` để mô phỏng `dequeue`, việc xóa đầu phải dịch phần tử và có thể tốn **O(n)**. Khi đó, bảng độ phức tạp bên dưới không còn áp dụng. Ta sẽ sử dụng `collections.deque`, vốn hỗ trợ thao tác hai đầu hiệu quả, nhưng chỉ gọi `append` ở đuôi và `popleft` ở đầu để mô phỏng giao diện queue.

## 3. Chiến lược A: một queue, `push` đắt và `pop` rẻ

**Ý tưởng:** luôn giữ phần tử **đỉnh stack ở đầu queue**. Khi đó `pop` chỉ cần `dequeue`, còn `top` chỉ cần `front`.

### 3.1. Bất biến

Giả sử thứ tự stack từ đỉnh đến đáy là `[s_n, s_{n-1}, ..., s_1]`. Bất biến của queue nội bộ là:

```text
front → [s_n, s_(n-1), ..., s_1] → rear
          ↑
       stack top
```

Phần tử mới nhất luôn nằm ở **front**. Để bảo toàn bất biến khi `push(x)`, ta làm:

1. `enqueue(x)` vào cuối queue.
2. Gọi `dequeue` rồi `enqueue` lại **`n` lần**, với `n` là số phần tử *trước* khi thêm.
3. Sau khi xoay `n` phần tử cũ ra phía sau, `x` đứng ở đầu queue.

### 3.2. Mô phỏng từng bước

Stack hiện có `A` ở đáy, `B` ở đỉnh; queue nội bộ là `[B, A]`, theo thứ tự đầu → cuối.

```text
Trước push(C):
front [B, A] rear

enqueue(C):
front [B, A, C] rear

Xoay phần tử cũ thứ nhất: dequeue(B), enqueue(B)
front [A, C, B] rear

Xoay phần tử cũ thứ hai: dequeue(A), enqueue(A)
front [C, B, A] rear

Sau push(C):
front [C, B, A] rear
      ↑
   top stack

pop() = dequeue() → C
Còn lại: [B, A].
```

Chính việc xoay **các phần tử cũ** làm đảo vai trò của hai đầu queue trong cách biểu diễn stack, không phải vì queue tự trở thành LIFO.

### 3.3. Mã giả

```text
push(x):
    old_size = queue.size()
    queue.enqueue(x)
    repeat old_size times:
        queue.enqueue(queue.dequeue())

pop():
    if queue.empty(): báo lỗi
    return queue.dequeue()

top():
    if queue.empty(): báo lỗi
    return queue.front()
```

### 3.4. Python có thể chạy

```python
from collections import deque


class StackPushCostly:
    """Một FIFO queue. Đỉnh stack luôn ở đầu queue."""

    def __init__(self) -> None:
        self._q = deque()

    def push(self, value) -> None:
        old_size = len(self._q)
        self._q.append(value)  # enqueue vào cuối.

        # Đưa từng phần tử cũ từ đầu về cuối.
        for _ in range(old_size):
            self._q.append(self._q.popleft())

    def pop(self):
        if not self._q:
            raise IndexError("pop từ stack rỗng")
        return self._q.popleft()

    def top(self):
        if not self._q:
            raise IndexError("top của stack rỗng")
        return self._q[0]  # Chỉ peek phần tử đầu queue.

    def __len__(self) -> int:
        return len(self._q)


stack = StackPushCostly()
stack.push("A")
stack.push("B")
stack.push("C")

assert stack.top() == "C"
assert stack.pop() == "C"
assert stack.pop() == "B"
assert stack.pop() == "A"
assert len(stack) == 0
```

`deque` của Python có thêm thao tác ở đuôi như `pop()`, nhưng ví dụ cố ý **không sử dụng** nó. `_q[0]` chỉ có vai trò **front/peek**, thao tác được cho phép của queue.

### 3.5. Chứng minh bất biến bằng quy nạp

- **Cơ sở:** stack rỗng thì queue rỗng, bất biến đúng. `push(A)` đưa `A` vào queue; không phải xoay phần tử nào, nên `A` ở đầu.
- **Giả thiết:** trước `push(x)`, queue theo thứ tự đầu → cuối biểu diễn chính xác stack từ đỉnh → đáy.
- **Bước quy nạp:** thêm `x` vào cuối queue, rồi lần lượt chuyển `n` phần tử cũ từ đầu xuống cuối. Thứ tự tương đối giữa các phần tử cũ không đổi, nhưng `x` được đưa ra đầu. Queue trở thành `[x, s_n, ..., s_1]`, đúng thứ tự stack mới.
- **Lấy phần tử:** `pop` xóa phần tử đầu, tức đỉnh stack. Phần còn lại vẫn theo đúng thứ tự đỉnh → đáy.

Do đó, mọi chuỗi `push/pop/top` hợp lệ bảo toàn LIFO.

### 3.6. Chi phí của chiến lược A

Giả sử trước `push` có `n` phần tử:

- Một lần `enqueue(x)` và `n` cặp `dequeue/enqueue` → **Θ(n + 1)** thao tác queue.
- `pop()` → một `dequeue` → **O(1)**.
- `top()` → một `front` → **O(1)**.
- `size()` → **O(1)**.
- **Bộ nhớ toàn cấu trúc:** O(n) cho một queue có n phần tử; vùng nhớ phụ ngoài queue chỉ O(1).

Nếu `m` lần `push` liên tiếp từ rỗng, số lần chuyển các phần tử cũ là:

\[
0 + 1 + 2 + \cdots + (m-1) = \frac{m(m-1)}{2} = \Theta(m^2).
\]

Vì thế, dù `pop` nhanh, **xây stack bằng rất nhiều lần `push` theo chiến lược này có thể tốn Θ(m²) thời gian**. Không được gọi `push` là O(1) khấu hao chỉ vì queue nền có `enqueue` O(1) khấu hao.

## 4. Chiến lược B: một queue, `push` rẻ và `pop` đắt

**Ý tưởng ngược lại:** không tổ chức lại queue khi thêm. Phần tử mới cứ vào cuối queue như bình thường. Khi `pop`, ta chuyển `n-1` phần tử cũ ở đầu xuống cuối, để phần tử **mới nhất** trở thành đầu queue rồi lấy ra.

### 4.1. Bất biến

Queue giữ các phần tử theo **thứ tự thêm vào, cũ nhất ở đầu và mới nhất ở cuối**:

```text
front → [s_1, s_2, ..., s_n] → rear
                              ↑
                           stack top
```

Với `push(x)`, chỉ `enqueue(x)`. Với `pop` khi có `n` phần tử:

1. Lặp `n-1` lần: `enqueue(dequeue())`, để đưa các phần tử cũ ra sau.
2. Phần tử mới nhất `s_n` lúc này đứng đầu.
3. `dequeue()` và trả về `s_n`.
4. Các phần tử còn lại trở về thứ tự cũ nhất → mới nhất.

### 4.2. Theo dõi một lần `pop`

```text
Sau push(A), push(B), push(C):
front [A, B, C] rear

pop():
  Chuyển A về cuối → [B, C, A]
  Chuyển B về cuối → [C, A, B]
  Lấy phần tử đầu C → trả C

Queue còn [A, B]:
  A ở đầu, B ở cuối; B là đỉnh stack mới.
```

Điều quan trọng là chỉ xoay **`n-1` phần tử**, không phải `n`. Xoay cả `n` lần sẽ đưa queue về đúng trạng thái ban đầu, khiến `dequeue` lấy phần tử **cũ nhất** và vi phạm LIFO.

### 4.3. `top` sẽ có giá bao nhiêu?

Trong bất biến này, đỉnh stack nằm ở **cuối queue**, nhưng queue thuần túy chỉ có `front` để xem phần tử đầu. Có hai lựa chọn:

**Không giữ thông tin phụ:** để xem đỉnh, có thể duyệt vòng bằng `n` cặp `dequeue/enqueue` và ghi lại giá trị ở lần cuối. Queue sau đủ `n` vòng trở lại thứ tự ban đầu; thời gian của `top` là **O(n)**.

**Giữ một biến `_top`:** sau mỗi `push(x)` đặt `_top = x`. Trong `pop`, phần tử cũ cuối cùng được xoay trong `n-1` bước chính là đỉnh mới, nên cập nhật `_top` bằng phần tử chuyển ở bước cuối. Khi stack trở thành rỗng, đánh dấu trạng thái rỗng. Như vậy, `top` trở thành **O(1)**, chỉ tốn thêm O(1) bộ nhớ cho một tham chiếu.

Điểm đánh đổi: biến `_top` là **metadata cần được duy trì chính xác**. Nếu quên cập nhật sau `pop`, giá trị trả về của `top` sai dù queue vẫn chứa đúng các phần tử.

### 4.4. Python với metadata `_top`

```python
from collections import deque


class StackPopCostly:
    """Một FIFO queue. Đỉnh stack là phần tử thêm cuối cùng."""

    def __init__(self) -> None:
        self._q = deque()
        self._top = None

    def push(self, value) -> None:
        self._q.append(value)
        self._top = value

    def pop(self):
        if not self._q:
            raise IndexError("pop từ stack rỗng")

        # Chuyển tất cả phần tử trừ phần tử mới nhất.
        for _ in range(len(self._q) - 1):
            moved = self._q.popleft()
            self._q.append(moved)
            self._top = moved  # Lần chuyển cuối là đỉnh mới.

        result = self._q.popleft()

        if not self._q:
            self._top = None
        return result

    def top(self):
        if not self._q:
            raise IndexError("top của stack rỗng")
        return self._top

    def __len__(self) -> int:
        return len(self._q)


stack = StackPopCostly()
stack.push("A")
stack.push("B")
stack.push("C")

assert stack.top() == "C"
assert stack.pop() == "C"
assert stack.top() == "B"
assert stack.pop() == "B"
assert stack.pop() == "A"
assert len(stack) == 0
```

Có thể `push(None)`, vì `None` là giá trị Python hợp lệ. Do đó, hàm `top` kiểm tra **queue có rỗng hay không**, không dùng `_top is None` để quyết định stack rỗng. Đây là một invariant API quan trọng.

### 4.5. Chứng minh tính đúng

- Ban đầu queue rỗng, stack rỗng.
- Mỗi `push(x)` thêm `x` vào cuối, nên queue tiếp tục lưu các phần tử theo thứ tự **cũ nhất → mới nhất**. `x` là đỉnh stack.
- Khi `pop`, việc luân chuyển `n-1` phần tử đầu xuống cuối bảo toàn thứ tự tương đối của chúng. Phần tử `s_n` mới nhất trở thành đầu và bị lấy ra. Queue còn lại đúng thứ tự `[s_1, ..., s_{n-1}]`.
- Biến `_top` được cập nhật thành phần tử cuối trong nhóm còn lại, tức `s_{n-1}`. Nếu không còn phần tử, stack được đánh dấu rỗng.

Do đó, phần tử trả về mỗi lần `pop` đúng là phần tử được `push` gần nhất trong số các phần tử còn tồn tại.

### 4.6. Chi phí của chiến lược B

Giả sử trước `pop` có `n > 0` phần tử:

- `push(x)`: một `enqueue` và một phép gán metadata → **O(1)** với giả định thao tác queue nền O(1).
- `pop()`: `n-1` lần chuyển qua đầu/đuôi, cộng một `dequeue` → **Θ(n)**.
- `top()`: **O(1)** khi lưu `_top`; **O(n)** nếu chỉ dùng thao tác FIFO và không lưu thông tin đỉnh.
- `size()`: O(1).
- Bộ nhớ: O(n) cho queue, thêm O(1) metadata.

Nếu đẩy `m` phần tử rồi lấy ra hết `m` phần tử, chi phí `pop` trải qua các kích thước `m, m-1, ..., 1`:

\[
m+(m-1)+\cdots+1=\frac{m(m+1)}{2}=\Theta(m^2).
\]

Vì thế, chiến lược B **không bảo đảm `pop` O(1) khấu hao** trong chuỗi nhiều lần lấy ra. Nó chỉ chuyển phần công từ `push` sang `pop`.

## 5. Biến thể dùng hai hàng đợi

Có thể dùng **hai queue**, ký hiệu `primary` và `helper`. Ý tưởng vẫn là chuyển dữ liệu để mô phỏng thứ tự LIFO, nhưng thay vì xoay dữ liệu trong cùng một queue, ta chuyển các phần tử giữa hai queue.

Đối với cả hai biến thể, chỉ có `primary` chứa trạng thái stack hoàn chỉnh **sau khi mỗi thao tác kết thúc**; `helper` trở lại rỗng. Việc **hoán đổi hai biến tham chiếu queue** là O(1); nó không sao chép toàn bộ phần tử.

### 5.1. Hai queue, `push` đắt

Giữ queue chính theo thứ tự **đỉnh → đáy**:

```text
push(x):
    helper.enqueue(x)
    while not primary.empty():
        helper.enqueue(primary.dequeue())
    swap(primary, helper)

pop():
    if primary.empty(): báo lỗi
    return primary.dequeue()

top():
    if primary.empty(): báo lỗi
    return primary.front()
```

Ví dụ `primary = [B, A]`, gọi `push(C)`:

```text
helper ← [C]
Chuyển B từ primary sang helper → [C, B]
Chuyển A từ primary sang helper → [C, B, A]
Đổi primary ↔ helper

primary = [C, B, A], helper = [].
```

`push` tốn **Θ(n+1)** khi có `n` phần tử trước đó; `pop` và `top` O(1). Đó là cùng kiểu đánh đổi với chiến lược một queue, `push` đắt.

### 5.2. Hai queue, `pop` đắt

Giữ queue chính theo thứ tự **đáy → đỉnh**:

```text
push(x):
    primary.enqueue(x)

pop():
    if primary.empty(): báo lỗi
    while primary.size() > 1:
        helper.enqueue(primary.dequeue())
    result = primary.dequeue()
    swap(primary, helper)
    return result
```

Ví dụ `primary = [A, B, C]`. Khi `pop`:

```text
helper ← [A], primary = [B, C]
helper ← [A, B], primary = [C]
result ← dequeue(primary) = C
swap(primary, helper)
primary = [A, B], helper = [].
```

`push` O(1); `pop` Θ(n). Trong phiên bản cơ bản, `top` có thể mất O(n) khi chỉ truy cập được đầu queue. Có thể duy trì một biến `_top` tương tự phiên bản một queue, cập nhật nó bằng phần tử chuyển cuối cùng khi `pop`, để `top` O(1).

### 5.3. Thực tế dùng hai queue có khác gì một queue?

- **Một queue:** chuyển phần tử từ đầu về cuối của chính nó, tận dụng khả năng FIFO để xoay vị trí.
- **Hai queue:** chuyển sang queue tạm; cuối thao tác đổi vai trò hai queue.
- **Cùng bất biến LIFO:** một chiến lược chuẩn bị vị trí đỉnh khi đẩy, chiến lược kia chuẩn bị khi lấy.
- **Chi phí bộ nhớ:** tổng số phần tử logic vẫn `n`. Nhưng hai queue cần hai đối tượng chứa; queue phụ có thể phải sử dụng **O(n) sức chứa phụ** ở một số thời điểm. Toàn bộ bộ nhớ vẫn O(n), với hệ số và bộ nhớ đỉnh có thể khác.
- **Hạn chế capacity:** nếu queue có dung lượng cố định, queue tạm phải đủ lớn để chứa các phần tử chuyển sang; nếu không, thao tác có thể thất bại. Không được ngầm giả định cả hai queue luôn mở rộng vô hạn.

## 6. Bảng so sánh độ phức tạp

Ký hiệu `n` là số phần tử hiện có ngay trước thao tác. Trong bảng, queue hỗ trợ `enqueue/dequeue/front/size` trong O(1), còn chi phí cấp phát bộ nhớ của queue nền có thể gây độ trễ riêng theo triển khai.

| Cài đặt stack bằng queue | `push` | `pop` | `top` | Bộ nhớ |
|---|---:|---:|---:|---:|
| **Một queue, xoay khi `push`** | O(n+1) | O(1) | O(1) | O(n), thêm O(1) trạng thái điều khiển |
| **Một queue, xoay khi `pop`; có `_top`** | O(1) | O(n) | O(1) | O(n), thêm O(1) metadata |
| **Một queue, xoay khi `pop`; không có `_top`** | O(1) | O(n) | O(n) nếu chỉ có FIFO front | O(n) |
| **Hai queue, chuyển khi `push`** | O(n+1) | O(1) | O(1) | O(n) tổng, queue phụ có thể cần O(n) |
| **Hai queue, chuyển khi `pop`; có `_top`** | O(1) | O(n) | O(1) | O(n) tổng, queue phụ có thể cần O(n) |
| **Stack xây trực tiếp bằng mảng động hoặc deque** | Thường O(1) khấu hao hoặc O(1) tùy cài đặt | Thường O(1) ở cuối | O(1) | O(n) |

**Điểm quan trọng:** dùng `deque.append` rồi `deque.pop` trực tiếp ở **cùng một đầu** là cách triển khai stack thông thường rất hiệu quả trong Python. Nhưng nó **dùng quyền truy cập hai đầu của deque**, không phải một cài đặt bị ràng buộc chỉ được sử dụng các thao tác của queue FIFO. Bài tập này nhằm hiểu khả năng mô phỏng một giao diện trừu tượng bằng giao diện khác và chi phí phải trả.

Cụm “O(1) `enqueue`” trong mô hình có thể là O(1) **khấu hao** với queue dùng mảng động; không đồng nghĩa mọi lần thêm trong runtime đều không có cấp phát lại. Nếu queue nền dùng `list.pop(0)`, việc `dequeue` có thể là O(n), khiến tổng chi phí còn cao hơn bảng.

## 7. Tổng chi phí theo khối lượng công việc

Không có phương án “đắt `push`” hay “đắt `pop`” nào luôn tốt hơn trong mọi tình huống. Hãy xem **loại thao tác nào xuất hiện thường xuyên và kích thước stack thường lớn bao nhiêu**.

### 7.1. Phân tích theo chuỗi

Gọi `P` là số lần `push`, `R` là số lần `pop`, và `N` là số phần tử lớn nhất trong stack trong suốt chuỗi. Với mô hình trên:

- **Xoay khi `push`:** tổng chi phí có cận O(PN + R), không tính `top` nếu `top` đã O(1).
- **Xoay khi `pop`:** tổng chi phí có cận O(P + RN), không tính `top` nếu có metadata `_top`.

Hai cận này dùng `N` cực đại để tiện so sánh; không phải dự đoán chính xác mọi chuỗi thao tác. Phân tích chặt hơn là cộng số phần tử trước **từng thao tác thực tế**:

```text
Push-costly:
T ≈ Σ (size_before_each_push + 1) + O(number_of_pops)

Pop-costly:
T ≈ O(number_of_pushes) + Σ size_before_each_pop
```

Nếu `size` thường nhỏ, cả hai cách có thể đủ nhanh. Nếu một loại thao tác luôn xảy ra khi stack chứa rất nhiều phần tử, chuyển chi phí sang loại còn lại có thể mang lại lợi ích lớn.

### 7.2. Chỉ đẩy nhiều phần tử rồi đọc/lấy ít

Giả sử `m` lần `push` liên tiếp từ rỗng, sau đó chỉ một lần `pop`:

- **Push-costly:** `push` thứ `i` xoay `i-1` phần tử cũ; tổng Θ(m²).
- **Pop-costly:** `m` lần `push` O(m) tổng, một lần `pop` O(m); tổng O(m).

Với workload chủ yếu **ghi thêm, rất ít lấy ra**, phương án `push` rẻ là một lựa chọn hợp lý nếu bị buộc chỉ dùng queue.

### 7.3. Đẩy nhiều rồi lấy ra hết

Giả sử đẩy `m` phần tử rồi gọi `pop` `m` lần:

- **Push-costly:** tổng công tạo stack Θ(m²); các lần lấy ra O(m).
- **Pop-costly:** tổng công thêm O(m); các lần lấy ra có chi phí `m+(m-1)+...+1` = Θ(m²).

Cả hai có tổng chi phí **Θ(m²)** trong trường hợp này, chỉ khác **thời điểm phải trả công**. Chọn phương án cần xem đường xử lý nào yêu cầu phản hồi nhanh.

### 7.4. Vì sao không thể tự gán O(1) khấu hao?

Mảng động tăng capacity theo hệ số có `append` O(1) khấu hao nhờ những lần sao chép O(n) xuất hiện **thưa dần**. Trong hai chiến lược stack bằng queue ở trên, nếu liên tục thực hiện phép toán đắt khi stack lớn, việc chuyển `n` phần tử có thể xuất hiện **rất thường xuyên**.

Ví dụ, với `m` lần `push` liên tiếp của phương án đắt `push`, tổng công Θ(m²), nên bình quân theo `m` thao tác vẫn Θ(m), **không phải O(1) khấu hao**. Không được lấy độ phức tạp của queue nền rồi tự gán y nguyên cho giao diện stack đã mô phỏng.

## 8. Tính đúng dưới các trường hợp biên

### 8.1. Stack rỗng

Cả hai cài đặt `StackPushCostly` và `StackPopCostly` phải xử lý:

- `size() == 0`.
- `pop()` trên stack rỗng: báo lỗi theo hợp đồng.
- `top()` trên stack rỗng: báo lỗi theo hợp đồng.

Không được giả định `dequeue` trên queue rỗng tự trả một giá trị đặc biệt nếu API không cam kết như vậy. Ví dụ Python dùng `IndexError` nhất quán.

### 8.2. Một phần tử

Với queue có đúng một phần tử:

- **Push-costly:** phần tử đó ở đầu, `pop` lấy thẳng.
- **Pop-costly:** vòng lặp `range(n-1)` có `n-1 = 0` lần; `pop` lấy thẳng rồi đánh dấu rỗng.

Đây là trường hợp quan trọng để kiểm tra lỗi lệch một đơn vị (*off-by-one*) trong thuật toán xoay.

### 8.3. Các giá trị trùng nhau

Nếu gọi `push(7)` ba lần, stack phải chứa ba **lần xuất hiện** của 7. Hai lần `pop` đầu đều trả 7 nhưng không có nghĩa đã mất phần tử thứ ba. Các thuật toán xoay dựa trên **vị trí/thứ tự lần thêm**, không dựa trên sự khác nhau của giá trị.

### 8.4. Giá trị `None` hoặc object khả biến

Một phần tử stack có thể là `None` hoặc một object khả biến. Không dùng `None` làm dấu hiệu rỗng nếu chưa kiểm tra `size`. Khi chuyển object qua queue, các thuật toán Python ở đây chuyển **tham chiếu**; chúng không tự tạo snapshot sâu:

```python
task = {"state": "waiting"}
stack = StackPushCostly()
stack.push(task)

task["state"] = "ready"
assert stack.top()["state"] == "ready"
```

Nếu ứng dụng cần lưu trạng thái tại lúc đẩy, phải có chính sách sao chép hoặc bất biến hóa giá trị. LIFO quy định **thứ tự lấy phần tử**, không bảo đảm dữ liệu bên trong phần tử không đổi.

### 8.5. Đồng thời và lỗi giữa thao tác

Các bước xoay/di chuyển chỉ duy trì bất biến ở **cuối thao tác hoàn chỉnh**. Nếu hai luồng cùng gọi `push/pop` trên stack dùng chung mà không đồng bộ, những thao tác có thể xen kẽ khiến thứ tự sai; một queue nền an toàn luồng riêng lẻ không tự làm cả chuỗi xoay trở thành một thao tác nguyên tử.

Nếu một lần `enqueue` có thể thất bại do hết bộ nhớ hoặc đầy queue giữa quá trình, cài đặt phải định nghĩa cách khôi phục hoặc không để lộ trạng thái trung gian. Mã minh họa không cung cấp bảo đảm exception-safety/atomicity cho tất cả trường hợp của hệ thống sản xuất.

## 9. Bộ kiểm tra hành vi bằng Python

Ta có thể chạy cùng một chuỗi thao tác trên hai cài đặt và so sánh với một `list` Python được sử dụng trực tiếp như stack tham chiếu. Phần này là **ví dụ kiểm thử**, không phải cơ sở thay cho chứng minh bất biến.

```python
def check_stack(StackClass):
    s = StackClass()
    reference = []

    assert len(s) == 0

    for x in ("A", None, "B", "B", 42):
        s.push(x)
        reference.append(x)
        assert s.top() == reference[-1]
        assert len(s) == len(reference)

    while reference:
        assert s.top() == reference[-1]
        assert s.pop() == reference.pop()
        assert len(s) == len(reference)

    try:
        s.pop()
        assert False, "Phải báo lỗi khi pop stack rỗng"
    except IndexError:
        pass

    try:
        s.top()
        assert False, "Phải báo lỗi khi top stack rỗng"
    except IndexError:
        pass


check_stack(StackPushCostly)
check_stack(StackPopCostly)
```

Các trường hợp thử gồm stack rỗng, một phần tử, giá trị `None`, phần tử trùng và lấy ra theo thứ tự ngược lần thêm. Các kiểm thử bổ sung nên sinh những chuỗi `push/pop/top` ngẫu nhiên **hợp lệ**, kiểm tra invariant sau mỗi thao tác và đo hiệu năng với kích thước lớn.

## 10. Khi nào nên dùng cách cài nào?

### 10.1. Bài tập về giao diện và bất biến

Cài stack bằng queue là bài tập rất tốt về **ADT (abstract data type)**: cùng một hợp đồng LIFO nhưng nhiều cách biểu diễn nội bộ. Nó giúp rèn luyện:

- Xây dựng bất biến mô tả quan hệ giữa trạng thái trong queue và stack.
- Chứng minh các thao tác giữ invariant bằng quy nạp.
- Phân tích thời gian không chỉ của một thao tác queue, mà của **số thao tác queue cần thực hiện**.
- Chọn đánh đổi theo tải thực tế: thường xuyên `push` hay thường xuyên `pop`.

### 10.2. Hệ thống có nhiều thao tác `pop` yêu cầu phản hồi nhanh

Nếu phần tử thường được đẩy ở mức tải vừa phải nhưng cần lấy đỉnh nhanh và thường xuyên, có thể chọn **`push` đắt, `pop` O(1)** trong ràng buộc chỉ dùng queue. Điều này chuyển phần việc chuẩn bị sang lúc ghi.

Nhưng nếu một stack có hàng trăm nghìn phần tử và mỗi lần đẩy mới phải xoay cả queue, `push` có thể trở thành nút thắt. Hãy đánh giá số phần tử **tại thời điểm thao tác**, không chỉ tổng số lời gọi.

### 10.3. Hệ thống ghi rất nhiều, hiếm khi lấy

Nếu `push` rất thường xuyên và `pop` hiếm, **`push` O(1), `pop` O(n)** có thể hợp lý hơn. Nếu cũng có nhiều `top`, lưu metadata `_top` giúp đọc đỉnh O(1), nhưng phải cập nhật biến này khi pop.

### 10.4. Khi được phép chọn cấu trúc trực tiếp

Trong phần lớn ứng dụng thực tế, nếu không có ràng buộc buộc dùng FIFO queue, ta thường cài stack bằng:

- **Mảng động:** thêm cuối và xóa cuối, truy cập đỉnh theo chỉ số cuối; O(1) khấu hao khi thêm với chiến lược capacity phù hợp.
- **Danh sách liên kết đơn:** thêm/xóa đầu bằng thay con trỏ, thường O(1) theo mô hình cấp phát nút phù hợp.
- **Deque:** nếu API cho phép thao tác **cùng một đầu** (`append/pop`), có thể cài stack thuận tiện.

Ví dụ Python:

```python
from collections import deque

stack = deque()
stack.append("A")  # Đẩy lên đỉnh.
stack.append("B")
assert stack[-1] == "B"
assert stack.pop() == "B"  # Lấy ở chính đầu vừa thêm.
```

Đây là **stack bằng deque**, không phải bài toán stack bằng **giao diện FIFO queue**: hai yêu cầu khác nhau. Không nên đánh đổi O(n) một cách không cần thiết khi cấu trúc trực tiếp đã đáp ứng hợp đồng và giới hạn hệ thống.

### 10.5. Liên hệ tới cấu trúc dữ liệu khác

- **Mảng và mảng động:** chọn chính sách capacity giúp `append` O(1) khấu hao, nhưng không tự giảm chi phí xoay `n` phần tử của thuật toán stack bằng queue.
- **Danh sách liên kết:** một queue cài bằng linked list có `head/tail` hỗ trợ enqueue/dequeue O(1); một stack cài trực tiếp bằng linked list có thể thêm/xóa tại head O(1).
- **Bảng băm:** tra cứu theo khóa nhanh không tự tạo ra thứ tự LIFO; nếu cần tra cứu ID đồng thời giữ stack, có thể cần thêm chỉ mục phụ và duy trì bất biến giữa các cấu trúc.
- **Cây và heap:** ưu tiên theo khóa hay thứ tự tìm kiếm không đồng nghĩa thứ tự **lần thêm**. Heap lấy phần tử ưu tiên nhất, không phải phần tử mới nhất; cây tìm kiếm tổ chức theo khóa.
- **Đồ thị:** thuật toán DFS thường dùng stack để giữ trạng thái duyệt sâu, trong khi BFS dùng queue để duyệt theo lớp. Thay thế stack bằng queue mà không mô phỏng LIFO sẽ **đổi thuật toán**, không chỉ đổi cách lưu trữ.

## 11. Các sai lầm thường gặp

1. **Dùng queue trực tiếp rồi gọi đó là stack.** Nếu `push = enqueue` và `pop = dequeue`, kết quả là FIFO, không phải LIFO.
2. **Xoay sai số lần.** Với phiên bản đắt `push`, phải xoay đúng số phần tử cũ; với phiên bản đắt `pop`, phải xoay đúng `n-1` phần tử.
3. **Nhầm đầu và cuối.** Nếu bất biến đỉnh ở đầu thì `pop` nhanh; nếu đỉnh ở cuối thì `push` nhanh nhưng `pop` phải chuyển dữ liệu.
4. **Quên chi phí `top`.** Queue FIFO thường chỉ có `front`, không có `back`. Ở phiên bản đắt `pop`, muốn `top` O(1) cần metadata hoặc giao diện khác.
5. **Giữ `_top` nhưng không cập nhật sau `pop`.** LIFO có thể đúng cho `pop` nhưng `top` trả sai phần tử.
6. **Dùng `list.pop(0)` rồi gán chi phí O(1).** Python list phải dịch phần tử khi xóa đầu; hãy dùng queue thực sự hỗ trợ lấy đầu hiệu quả.
7. **Gán độ phức tạp của queue nền cho cả stack.** Một lệnh `push` của stack có thể thực hiện hàng nghìn lần `enqueue/dequeue`.
8. **Gọi phép toán đắt là O(1) khấu hao.** Chuỗi nhiều `push` hoặc nhiều `pop` có thể có tổng Θ(n²), nên không có bảo đảm như vậy.
9. **Quên trường hợp rỗng hoặc một phần tử.** Lỗi lệch vòng lặp có thể khiến pop lấy nhầm hoặc cố dequeue từ queue rỗng.
10. **Nhầm deque với FIFO-only queue.** Một deque cho phép thêm/lấy ở cả hai đầu; dùng trực tiếp `pop` ở đuôi là một khả năng ngoài các thao tác FIFO thuần.
11. **Không tính bộ nhớ queue phụ.** Hai queue có thể cần chỗ cho gần toàn bộ `n` phần tử trong helper; dù tổng O(n), dung lượng giới hạn cần được xử lý.
12. **Bỏ qua tính nguyên tử.** Xoay nhiều bước không tự an toàn trước thao tác đồng thời hoặc lỗi giữa chừng.

## 12. Tự kiểm tra

**Câu 1.** Có queue `[B, A]` theo thứ tự đầu → cuối và nó biểu diễn stack có `B` ở đỉnh. Với chiến lược đắt `push`, sau `push(C)` queue có thứ tự nào?

**Đáp án:** `[C, B, A]`. Thêm `C` ở cuối rồi xoay hai phần tử cũ `B` và `A` xuống cuối, đưa `C` ra đầu.

**Câu 2.** Tại sao `pop` của chiến lược đắt `push` chỉ cần O(1)?

**Đáp án:** Bất biến luôn đặt phần tử mới nhất ở `front` của queue. `dequeue` từ đầu trả đúng đỉnh stack trong O(1) theo giả định queue nền.

**Câu 3.** Chiến lược đắt `pop` có queue `[A, B, C, D]`, đầu ở trái. Khi gọi `pop`, phải xoay bao nhiêu phần tử và trả về gì?

**Đáp án:** Xoay **3** phần tử đầu (`A, B, C`) xuống cuối; `D` trở thành đầu và bị lấy ra. Queue còn `[A, B, C]`.

**Câu 4.** Với một FIFO queue thuần, `push` O(1) và `pop` O(n), liệu `top` mặc nhiên là O(1) không?

**Đáp án:** Không. Đỉnh nằm ở cuối queue trong chiến lược này, còn API queue thuần chỉ peek đầu. Muốn `top` O(1) có thể duy trì biến `_top`, cập nhật sau mỗi lần `push/pop`.

**Câu 5.** Với `m` lần `push` liên tiếp từ stack rỗng, vì sao chiến lược đắt `push` có thể mất Θ(m²)?

**Đáp án:** Lần `push` thứ `i` phải xoay `i-1` phần tử; tổng số phần tử chuyển là `0+1+\cdots+(m-1)=m(m-1)/2=Θ(m²)`.

**Câu 6.** Với `m` lần `push` rồi `m` lần `pop`, chiến lược đắt `pop` có tổng thời gian bao nhiêu?

**Đáp án:** O(m) cho các lần thêm và Θ(m²) cho những lần lấy ra ở kích thước giảm từ `m` xuống 1; tổng Θ(m²).

**Câu 7.** Nếu code Python dùng `list.pop(0)` thay cho `deque.popleft()`, bảng chi phí có còn chính xác không?

**Đáp án:** Không. Xóa đầu của Python list cần dịch các phần tử còn lại, có thể O(n), làm thay đổi chi phí của từng thao tác nền và cả thuật toán mô phỏng.

**Câu 8.** Tại sao hai queue không tự giúp cả `push` và `pop` đạt O(1) trong hai chiến lược được học?

**Đáp án:** Chúng chỉ chuyển quá trình sắp xếp lại các phần tử sang một queue phụ. Một trong hai thao tác vẫn phải chuyển nhiều phần tử để bảo đảm LIFO. Đây là kết luận cho **các chiến lược đã mô tả**, không phải định lý phủ định mọi cấu trúc có thêm metadata hoặc thao tác khác.

**Câu 9.** Vì sao BFS và DFS thường dùng queue và stack tương ứng?

**Đáp án:** Queue FIFO xử lý các đỉnh theo thứ tự vào trước, phù hợp duyệt từng lớp của BFS; stack LIFO lấy trạng thái mới nhất, phù hợp đi sâu và quay lui trong DFS. Thay đổi kỷ luật lấy phần tử có thể làm thay đổi thứ tự duyệt và hành vi thuật toán.

**Câu 10.** Khi nào nên cài stack trực tiếp bằng deque thay vì mô phỏng bằng queue FIFO?

**Đáp án:** Khi bài toán không bắt buộc chỉ dùng các thao tác FIFO. `deque.append/pop` ở cùng một đầu hỗ trợ LIFO một cách tự nhiên và thường tránh việc xoay O(n) phần tử.

## Ghi nhớ

- **Stack = LIFO**, còn **queue = FIFO**. Muốn mô phỏng stack chỉ bằng queue phải thay đổi vị trí các phần tử hoặc duy trì trạng thái hỗ trợ.
- Với **một queue hoặc hai queue**, có thể chọn **`push` O(n), `pop` O(1), `top` O(1)** bằng cách đặt đỉnh stack ở đầu queue ngay sau khi đẩy.
- Hoặc chọn **`push` O(1), `pop` O(n)** bằng cách giữ thứ tự thêm ở queue và xoay/chuyển `n-1` phần tử trước khi lấy đỉnh. `top` có thể O(1) nếu duy trì đúng metadata `_top`.
- **Tổng chi phí phụ thuộc chuỗi thao tác**: nhiều lần thực hiện phép toán đắt ở kích thước lớn có thể dẫn đến Θ(m²); không nhầm chi phí khấu hao của queue nền với của stack được mô phỏng.
- Khi không bị giới hạn giao diện, hãy cân nhắc **mảng động, danh sách liên kết hoặc deque trực tiếp** để đạt thao tác stack hiệu quả hơn, đồng thời xét bất biến, bộ nhớ, lỗi và đồng thời.
