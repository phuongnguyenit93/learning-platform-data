# Vì sao xóa đầu mảng bằng dịch chuyển gây chi phí tuyến tính

Một **hàng đợi (queue)** hoạt động theo nguyên tắc **FIFO — First In, First Out**: phần tử vào trước được lấy ra trước. Nếu dùng một mảng mà phần tử đầu luôn phải nằm ở chỉ số `0`, thao tác lấy phần tử đầu có vẻ rất đơn giản. Nhưng sau khi lấy, ta thường phải **dịch toàn bộ các phần tử còn lại sang trái một vị trí** để giữ cách biểu diễn ấy. Chính việc dịch chuyển này làm chi phí xóa đầu mảng tăng theo số phần tử.

Bài thuộc chương **Hàng đợi và deque** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời chú trọng bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc thích hợp. Bài này làm rõ **vì sao xóa đầu mảng thường là `Θ(n)`**, vì sao nhiều lần xóa có thể dẫn tới `Θ(n²)`, và các cách biểu diễn hàng đợi giúp tránh chi phí đó.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt hàng đợi FIFO, ngăn xếp LIFO và deque cho phép thao tác ở hai đầu.
2. Giải thích chính xác việc **xóa đầu khỏi một mảng liên tiếp mà phải giữ các phần tử còn lại bắt đầu từ chỉ số `0`**.
3. Đếm số phần tử phải dời trong một lần xóa và tổng số lần dời khi xóa liên tiếp.
4. Phân biệt `O(1)` để **đọc phần tử đầu** với `Θ(n)` để **xóa đầu bằng dịch chuyển**.
5. Sử dụng **chỉ số đầu logic (`head`)** và **bộ đệm vòng (circular buffer)** để tránh dịch chuyển.
6. Cài đặt một deque dung lượng cố định có `append`, `appendleft`, `pop`, `popleft` bằng `O(1)`.
7. Lựa chọn giữa mảng động, deque, bộ đệm vòng và danh sách liên kết theo mẫu thao tác, bộ nhớ và yêu cầu hiệu năng.

## 2. Vì sao queue thường cần xóa ở đầu?

Một queue FIFO có các thao tác cốt lõi:

| Thao tác | Ý nghĩa | Ví dụ trạng thái từ đầu đến cuối |
|---|---|---|
| `enqueue(x)` | Thêm `x` vào cuối | `[A, B] → [A, B, X]` |
| `dequeue()` | Lấy và xóa phần tử đầu | `[A, B, X] → [B, X]`; trả `A` |
| `front()` / `peek()` | Xem phần tử đầu, không xóa | `[A, B]` trả `A` |
| `is_empty()` | Kiểm tra rỗng | `[]` là rỗng |

Queue khác **stack**: stack đưa vào và lấy ra **cùng một đầu** theo LIFO; queue đưa vào cuối và lấy ra đầu theo FIFO. **Deque** (*double-ended queue*) tổng quát hơn: nó cho phép thêm/xóa ở cả đầu trước và đầu sau.

Ví dụ hệ thống xử lý đơn hàng theo thứ tự nhận: `enqueue(A)`, `enqueue(B)`, `enqueue(C)` tạo queue `[A, B, C]`. Lần `dequeue` đầu phải trả `A`, rồi `B`, rồi `C`, không phụ thuộc giá trị hoặc độ ưu tiên của từng đơn hàng.

Khi dùng mảng để biểu diễn queue, điều quyết định hiệu năng là: **sau khi lấy `A`, có bắt buộc phải dời `B` và `C` về phía chỉ số `0` hay không?**

## 3. Minh họa trực quan: xóa phần tử ở chỉ số 0

Giả sử mảng lưu năm phần tử liên tiếp và `size = 5`:

```text
Trước khi xóa đầu:
index:      0     1     2     3     4
          ┌─────┬─────┬─────┬─────┬─────┐
array:    │  A  │  B  │  C  │  D  │  E  │
          └─────┴─────┴─────┴─────┴─────┘
           ↑ front

Lấy A ra. Nếu phần tử đầu còn lại bắt buộc ở index 0:

          B ← 1; C ← 2; D ← 3; E ← 4

Sau khi dịch trái:
index:      0     1     2     3     4
          ┌─────┬─────┬─────┬─────┬─────┐
array:    │  B  │  C  │  D  │  E  │     │
          └─────┴─────┴─────┴─────┴─────┘
           ↑ front                ô không còn thuộc dữ liệu

size = 4
```

Chỉ có **một phần tử `A` bị xóa**, nhưng **bốn phần tử `B`, `C`, `D`, `E` phải đổi vị trí**. Với `n` phần tử, tổng quát có đúng `n - 1` vị trí còn lại phải dời nếu ta yêu cầu:

- Dữ liệu tiếp tục nằm trong vùng liên tiếp bắt đầu tại chỉ số `0`.
- Thứ tự các phần tử còn lại không thay đổi.
- Không cho phép để một “khoảng trống” ở đầu và không dùng chỉ số `head` riêng.

**Đọc `array[0]` chỉ cần `O(1)`.** Nhưng “xóa `array[0]` và làm các phần tử còn lại lấp kín chỗ trống” là một yêu cầu khác: nó thay đổi cách bố trí của `n-1` phần tử.

## 4. Chứng minh chi phí tuyến tính của một lần xóa

Gọi `T(n)` là số thao tác cơ bản của phép **xóa đầu và dịch trái**, với `n ≥ 1` là số phần tử trước khi xóa. Ta cần:

1. Đọc/lưu giá trị `array[0]` để trả về: một số hằng định bước.
2. Với mỗi `i = 1, 2, …, n-1`, gán `array[i-1] = array[i]`: **`n-1` phép chuyển vị trí**.
3. Giảm `size` và xử lý ô cuối không còn hợp lệ: thêm một số hằng định bước.

Vậy theo mô hình mỗi thao tác chuyển một ô có chi phí hằng số:

\[
T(n)=a(n-1)+b \quad\text{với }a,b>0,
\]

suy ra:

\[
\boxed{T(n)=\Theta(n)}.
\]

Đây là **giới hạn chặt** trong mô hình đã nêu, không chỉ là một giới hạn trên lỏng. Với yêu cầu giữ mảng chặt từ chỉ số `0`, tất cả `n-1` phần tử còn lại cần được đặt vào địa chỉ ô đứng ngay trước, nên không thể hoàn thành chỉ bằng một số cố định phép chuyển ô khi `n` tăng.

### Tại sao vẫn là tuyến tính nếu dùng hàm bộ nhớ tối ưu?

Một thư viện hoặc runtime có thể sử dụng lệnh máy được tối ưu hóa như thao tác sao chép khối thay vì vòng lặp gán từng phần tử. Điều đó có thể **giảm hệ số thời gian thực tế**, nhưng vẫn phải dịch một lượng dữ liệu tăng theo `n`. Nếu mỗi ô chứa một con trỏ kích thước cố định, số byte phải dời vẫn tỷ lệ với `n-1`. Nếu phần tử là đối tượng mà phép di chuyển/sao chép tốn kém, chi phí còn có thể lớn hơn mô hình một ô `O(1)`.

**Trường hợp `n=1`:** không có phần tử nào phải dời; xóa phần tử duy nhất mất `Θ(1)`. Điều này không mâu thuẫn với `T(n)=Θ(n)` khi xem `n` là tham số tăng. Với `n=0`, thao tác `dequeue` phải báo **underflow** hoặc trả trạng thái thất bại, không được đọc `array[0]`.

## 5. Một mô phỏng đơn giản bằng Python

Đối với `list` Python, `pop(0)` trả về phần tử đầu và xóa nó, còn các phần tử sau vẫn có thể được truy cập tại chỉ số liên tiếp từ `0`. Vì vậy, chi phí của `pop(0)` là `O(n)` theo độ dài danh sách, dù phần dịch chuyển được thực hiện bằng mã ở tầng runtime.

```python
data = ["A", "B", "C", "D", "E"]

first = data.pop(0)
print(first)   # A
print(data)    # ['B', 'C', 'D', 'E']
```

Để nhìn thấy số phép dịch chuyển, có thể tự mô phỏng một **bộ đệm có sức chứa cố định**. Hàm sau giữ `size` là số phần tử còn hợp lệ:

```python
def remove_front_by_shifting(buffer, size):
    if not (0 <= size <= len(buffer)):
        raise ValueError("size không hợp lệ")
    if size == 0:
        raise IndexError("dequeue from empty buffer")

    removed = buffer[0]
    for i in range(1, size):
        buffer[i - 1] = buffer[i]   # Dịch trái một ô.

    buffer[size - 1] = None        # Bỏ tham chiếu không còn dùng.
    return removed, size - 1


storage = ["A", "B", "C", "D", "E"]
size = 5
first, size = remove_front_by_shifting(storage, size)

print(first)             # A
print(storage)           # ['B', 'C', 'D', 'E', None]
print(storage[:size])    # ['B', 'C', 'D', 'E']
```

Vòng `for` chạy `size - 1` lần. Nếu `size = 5`, có 4 lần gán dịch trái; nếu `size = 1000`, có 999 lần gán. Việc gán `None` vào ô cuối trong ví dụ giúp không giữ tham chiếu tới một đối tượng không còn thuộc phần dữ liệu hợp lệ; nó không làm giảm số ô đã được cấp phát cho bộ đệm.

Trong mã Python, một `list` thường lưu các **tham chiếu tới đối tượng**; khi dịch trái, runtime chủ yếu dời các ô tham chiếu, không tự sao chép sâu mọi đối tượng. Nhưng lượng ô phải xử lý vẫn tăng theo số phần tử.

## 6. Nhiều lần xóa đầu: tại sao có thể thành Θ(n²)?

Giả sử queue ban đầu có `n` phần tử, không thêm mới, và ta xóa đầu cho đến khi rỗng. Số phần tử cần dịch sau mỗi lần xóa lần lượt là:

\[
(n-1),\;(n-2),\;\ldots,\;2,\;1,\;0.
\]

Tổng số ô được chuyển:

\[
\begin{aligned}
M(n)
&=(n-1)+(n-2)+\cdots+1+0\\
&=\frac{n(n-1)}2\\
&=\Theta(n^2).
\end{aligned}
\]

Ví dụ, một queue chứa 5 phần tử cần `4+3+2+1+0=10` lần chuyển ô để lấy hết. Với `n=1000`, số lần chuyển là:

\[
\frac{1000\times999}{2}=499\,500.
\]

Phần đọc/trả về `n` giá trị chỉ cần tổng `Θ(n)`; **phần dịch chuyển `Θ(n²)` chi phối thời gian** khi `n` lớn.

```python
queue = list(range(1_000))

while queue:
    queue.pop(0)  # Mỗi lần có thể phải dời gần như toàn bộ phần còn lại.
```

Với chuỗi thao tác cụ thể gồm `n` phần tử lúc đầu rồi `n` lần xóa, tổng công việc là `Θ(n²)` trong mô hình mảng chặt. **Không phải mọi chuỗi thao tác có `n` lần dequeue đều tốn `Θ(n²)`**: nếu hàng đợi thường chỉ chứa rất ít phần tử thì mỗi lần dịch cũng ít. Độ phức tạp phụ thuộc **độ dài hàng đợi tại từng lần xóa**.

Nếu gọi `q_t` là số phần tử ngay trước lần dequeue thứ `t`, tổng số lần dời trong `m` lần xóa bằng:

\[
\boxed{\sum_{t=1}^{m}(q_t-1)}
\]

(chỉ tính những lần xóa hợp lệ, `q_t \ge 1`). Công thức này diễn đạt chính xác chi phí theo **tải thực tế**.

## 7. Hai bất biến khác nhau dẫn đến hai độ phức tạp khác nhau

Vấn đề không nằm ở tên “mảng” mà ở **bất biến biểu diễn** mà ta áp đặt:

**Biểu diễn A — Mảng chặt bắt đầu ở chỉ số 0.**

- Phần tử đầu luôn nằm tại `data[0]`.
- Phần tử thứ `i` nằm tại `data[i]`.
- Sau `dequeue`, phải dịch mọi phần tử còn lại nếu muốn giữ bất biến.

**Biểu diễn B — Vùng chứa có chỉ số đầu logic.**

- Phần tử đầu nằm tại `data[head]`.
- Phần tử thứ `i` nằm tại vị trí được tính từ `head`.
- Sau `dequeue`, chỉ cần thay đổi `head`; **không buộc phải dịch các phần tử**.

Chỉ cần thay đổi **cách diễn giải dữ liệu**, thao tác xóa đầu có thể từ `Θ(n)` trở thành `O(1)` về số phép cập nhật metadata. Điều này minh họa mối liên hệ giữa **bất biến của cấu trúc dữ liệu** và **chi phí thuật toán**.

## 8. Giải pháp thứ nhất: tăng chỉ số head, chưa dịch ngay

Thay vì luôn giữ phần tử đầu tại chỉ số `0`, ta lưu một số `head` chỉ vị trí đầu còn hiệu lực. Ví dụ:

```text
Ban đầu:
index:      0     1     2     3     4
          ┌─────┬─────┬─────┬─────┬─────┐
data:     │  A  │  B  │  C  │  D  │  E  │
          └─────┴─────┴─────┴─────┴─────┘
head = 0

Sau dequeue() → A:
index:      0     1     2     3     4
          ┌─────┬─────┬─────┬─────┬─────┐
data:     │     │  B  │  C  │  D  │  E  │
          └─────┴─────┴─────┴─────┴─────┘
                  ↑
                head = 1
```

Khi đọc phần tử đầu, dùng `data[head]` rồi tăng `head` lên 1. Đây là **`O(1)`**. Nhưng nếu chỉ tăng `head` và tiếp tục thêm ở cuối một mảng thông thường, vùng nhớ phía trước sẽ ngày càng **không được tái sử dụng**, và mảng vật lý có thể tăng dù số phần tử còn sống rất nhỏ.

Vì vậy, phương án này cần thêm **chính sách dọn phần tiền tố đã bỏ** hoặc **cơ chế quay vòng về các ô đầu**.

### Dồn mảng theo đợt thay vì mỗi lần xóa

Một chiến lược đơn giản là:

1. Sau `dequeue`, xóa tham chiếu ở ô vừa đọc rồi tăng `head`.
2. Khi `head` chiếm ít nhất **một nửa** độ dài bộ đệm vật lý, sao chép phần còn sống vào mảng mới và đặt `head = 0`.

```python
class OffsetQueue:
    def __init__(self):
        self._data = []
        self._head = 0

    def enqueue(self, value):
        self._data.append(value)

    def dequeue(self):
        if self._head == len(self._data):
            raise IndexError("dequeue from empty queue")

        value = self._data[self._head]
        self._data[self._head] = None  # Tránh giữ tham chiếu không cần.
        self._head += 1

        if self._head * 2 >= len(self._data):
            self._data = self._data[self._head:]  # Dồn theo đợt.
            self._head = 0
        return value

    def __len__(self):
        return len(self._data) - self._head


q = OffsetQueue()
for value in ("A", "B", "C"):
    q.enqueue(value)
print(q.dequeue())  # A
print(q.dequeue())  # B
print(len(q))       # 1
```

Trong ví dụ này, lần dồn mảng có thể tốn `O(k)` với `k` phần tử còn sống. Nhưng vì chỉ dồn khi số ô ở tiền tố đã bỏ **ít nhất bằng** số phần tử còn sống, chi phí dồn có thể được phân bổ cho nhiều lần dequeue trước đó. Với chính sách đã nêu, thao tác thêm cuối của mảng động và phép dồn theo ngưỡng cho chi phí **khấu hao `O(1)`** trên một chuỗi thao tác trong mô hình thông dụng; vẫn có những lần thao tác đơn lẻ tốn `O(n)`.

**Lưu ý:** kết quả khấu hao giả định chính sách giữ ngưỡng nhất quán, chi phí chép một ô là hằng số và mảng động tăng sức chứa hiệu quả. Việc tạo danh sách mới lúc dồn có thể tạm thời làm tăng **bộ nhớ đỉnh**.

## 9. Giải pháp thứ hai: bộ đệm vòng (circular buffer)

**Bộ đệm vòng** dùng một mảng có sức chứa `C`, nhưng xem các chỉ số theo vòng tròn: sau chỉ số `C-1` lại quay về `0`. Ta lưu:

- `data`: mảng sức chứa `C > 0`.
- `head`: vị trí vật lý của phần tử đầu.
- `size`: số phần tử có hiệu lực.

**Bất biến cơ bản**:

\[
0\le \mathrm{size}\le C,\qquad 0\le\mathrm{head}<C.
\]

Với chỉ số logic `i` thỏa `0 \le i < size`, phần tử thứ `i` từ đầu nằm tại:

\[
\boxed{\mathrm{physical}(i)=(\mathrm{head}+i)\bmod C}.
\]

Vị trí sẽ thêm vào cuối khi chưa đầy là:

\[
\boxed{\mathrm{tail}=(\mathrm{head}+\mathrm{size})\bmod C}.
\]

### Cách thao tác

- **Enqueue vào cuối:** ghi `data[tail] = x` rồi tăng `size`.
- **Dequeue ở đầu:** đọc `data[head]`, bỏ tham chiếu tại ô này, cập nhật `head=(head+1)\bmod C` rồi giảm `size`.
- **Thêm vào đầu (deque):** cập nhật `head=(head-1)\bmod C`, ghi dữ liệu tại `head`, tăng `size`.
- **Xóa cuối (deque):** đọc và bỏ dữ liệu ở `(head+size-1)\bmod C`, giảm `size`.

Trong mỗi thao tác, số phép tính và số ô cập nhật là **hằng số**, không cần dời hàng loạt phần tử. Với bộ đệm vòng **dung lượng cố định**, các thao tác ở hai đầu có **`O(1)` worst-case** theo mô hình truy cập mảng và số học trên chỉ số `O(1)`.

### Ví dụ quay vòng

```text
capacity = 4

enqueue A, B, C:
index:       0     1     2     3
           ┌─────┬─────┬─────┬─────┐
buffer:    │  A  │  B  │  C  │     │
           └─────┴─────┴─────┴─────┘
head = 0; size = 3; logical = [A, B, C]

dequeue() trả A:
index:       0     1     2     3
           ┌─────┬─────┬─────┬─────┐
buffer:    │     │  B  │  C  │     │
           └─────┴─────┴─────┴─────┘
head = 1; size = 2; logical = [B, C]

enqueue D rồi E:
index:       0     1     2     3
           ┌─────┬─────┬─────┬─────┐
buffer:    │  E  │  B  │  C  │  D  │
           └─────┴─────┴─────┴─────┘
head = 1; size = 4; logical = [B, C, D, E]
```

Khi thêm `E`, chỉ số đuôi bằng `(1+3) % 4 = 0`; ta **tận dụng ô số 0 đã được giải phóng**. Không phải dịch `B`, `C`, `D` sang trái, cũng không phải tạo mảng mới. Đây là khác biệt quan trọng so với mảng chặt luôn bắt đầu ở chỉ số `0`.

## 10. Cài đặt deque vòng dung lượng cố định bằng Python

Ví dụ sau cài đủ bốn thao tác ở hai đầu. Nó dùng `size` để phân biệt **rỗng** và **đầy**, nên không cần dành một giá trị đặc biệt làm sentinel dữ liệu.

```python
class CircularDeque:
    def __init__(self, capacity):
        if capacity <= 0:
            raise ValueError("capacity phải > 0")
        self._data = [None] * capacity
        self._head = 0
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self._size == 0

    def is_full(self):
        return self._size == len(self._data)

    def append(self, value):
        """Thêm vào cuối."""
        if self.is_full():
            raise OverflowError("deque is full")
        capacity = len(self._data)
        tail = (self._head + self._size) % capacity
        self._data[tail] = value
        self._size += 1

    def appendleft(self, value):
        """Thêm vào đầu."""
        if self.is_full():
            raise OverflowError("deque is full")
        capacity = len(self._data)
        self._head = (self._head - 1) % capacity
        self._data[self._head] = value
        self._size += 1

    def popleft(self):
        """Xóa và trả về phần tử đầu."""
        if self.is_empty():
            raise IndexError("pop from empty deque")
        value = self._data[self._head]
        self._data[self._head] = None
        self._head = (self._head + 1) % len(self._data)
        self._size -= 1
        return value

    def pop(self):
        """Xóa và trả về phần tử cuối."""
        if self.is_empty():
            raise IndexError("pop from empty deque")
        capacity = len(self._data)
        last = (self._head + self._size - 1) % capacity
        value = self._data[last]
        self._data[last] = None
        self._size -= 1
        return value

    def to_list(self):
        """Chuyển thành danh sách từ đầu đến cuối: O(size)."""
        capacity = len(self._data)
        return [
            self._data[(self._head + i) % capacity]
            for i in range(self._size)
        ]


dq = CircularDeque(4)
dq.append("A")
dq.append("B")
dq.append("C")
print(dq.popleft())      # A
dq.append("D")
dq.append("E")          # Quay vòng về chỉ số 0.
print(dq.to_list())      # ['B', 'C', 'D', 'E']

print(dq.popleft())      # B
dq.appendleft("X")
print(dq.to_list())      # ['X', 'C', 'D', 'E']
print(dq.pop())          # E
print(dq.to_list())      # ['X', 'C', 'D']
```

**Điểm cần lưu ý:**

1. `capacity` phải dương để phép lấy dư `% capacity` hợp lệ.
2. `size` là nguồn thông tin xác định rỗng/đầy. Nếu chỉ giữ `head` và `tail` thì `head == tail` có thể xảy ra cả khi rỗng và khi đầy, trừ khi thiết kế dành riêng một ô hoặc dùng một trạng thái bổ sung.
3. Sau `popleft`/`pop`, ô vừa bỏ được gán `None` để không giữ tham chiếu tới đối tượng không còn thuộc deque. Giá trị `None` vẫn **có thể là dữ liệu hợp lệ** vì trạng thái trống không suy ra từ nội dung ô.
4. `to_list()` phải duyệt `size` phần tử, nên tốn `Θ(size)` thời gian và bộ nhớ cho danh sách kết quả. Chỉ các thao tác ở đầu/cuối được cài đặt `O(1)`; không có tuyên bố rằng mọi phép biến đổi đều `O(1)`.
5. Đây là mô hình **một luồng, dung lượng cố định**. Khi đầy, `append`/`appendleft` phát sinh lỗi thay vì tự động tăng bộ đệm.

## 11. Nếu cần tăng dung lượng bộ đệm vòng?

Một queue/deque thực tế có thể cần sức chứa thay đổi linh hoạt. Khi bộ đệm vòng đầy, ta có thể cấp phát một bộ đệm lớn hơn và **sao chép các phần tử theo thứ tự logic**, không phải theo thứ tự chỉ số vật lý.

Giả sử dung lượng cũ `C`, `head = h` và `size = C`. Mảng mới có dung lượng `C' > C`. Thao tác mở rộng đúng thứ tự là:

```text
grow():
    new_data = array(new_capacity)
    for i = 0 .. size-1:
        new_data[i] = old_data[(head + i) % old_capacity]
    data = new_data
    head = 0
```

Với ví dụ trước khi mở rộng, mảng vật lý là `[E, B, C, D]` và `head = 1`; thứ tự logic phải được chép thành `[B, C, D, E]` trong bộ đệm mới, không phải `[E, B, C, D]`.

Một lần tăng cần chuyển `Θ(n)` phần tử nên có thể tốn `Θ(n)`. Tuy nhiên, nếu dung lượng tăng theo tỷ lệ cố định lớn hơn `1` (ví dụ gấp đôi), tổng chi phí chuyển trong nhiều lần thêm có thể được phân tích **khấu hao `O(1)` mỗi lần**. Điều này tương tự mảng động:

- **Deque vòng dung lượng cố định:** thao tác hai đầu `O(1)` worst-case nếu chưa đầy.
- **Deque vòng tự mở rộng theo cấp số nhân:** thao tác thêm hai đầu thường `O(1)` **khấu hao**, nhưng một lần tăng có thể `Θ(n)`.
- **Xóa đầu/cuối:** không cần dịch phần tử, `O(1)` nếu không tự thu hẹp bộ đệm mỗi lần; chính sách giảm dung lượng cần được phân tích riêng.

Không nên tự áp dụng kết luận “mảng động `pop(0)` là `O(n)`” cho **mọi** cấu trúc được lưu bằng mảng: chính **layout và quy tắc cập nhật** mới quyết định chi phí.

## 12. Dùng deque có sẵn thay vì list.pop(0)

Trong Python, `collections.deque` là lựa chọn trực tiếp khi thường xuyên thêm/xóa ở cả hai đầu:

```python
from collections import deque

tasks = deque()
tasks.append("task-A")
tasks.append("task-B")
tasks.append("task-C")

print(tasks.popleft())  # task-A
tasks.append("task-D")
print(list(tasks))      # ['task-B', 'task-C', 'task-D']

tasks.appendleft("urgent")
print(tasks.pop())      # task-D
print(list(tasks))      # ['urgent', 'task-B', 'task-C']
```

Các thao tác `append`, `appendleft`, `pop` và `popleft` của `collections.deque` được thiết kế cho chi phí `O(1)` ở hai đầu, khác với `list.pop(0)` có chi phí `O(n)`. `deque` trong thư viện có thể được tổ chức theo **khối bộ nhớ hoặc cấu trúc nội bộ khác**, không nhất thiết dùng đúng một bộ đệm vòng đơn như lớp minh họa; điều cần dựa vào là **hợp đồng độ phức tạp của API**.

Đối với JavaScript, `Array.prototype.shift()` thường yêu cầu các phần tử còn lại được đánh lại chỉ số; không nên mặc định là `O(1)`. Trong C++, `std::vector::erase(begin())` phải dịch các phần tử về phía đầu, nên là thao tác tuyến tính theo số phần tử phía sau; `std::deque::pop_front()` hoặc bộ thích nghi `std::queue` với container thích hợp cho thao tác hàng đợi sẽ phù hợp hơn.

### Không nhầm deque với danh sách liên kết đơn

Một **danh sách liên kết đơn** có `head` và `tail` cũng cài queue FIFO hiệu quả:

- `enqueue`: nối nút mới sau `tail`, cập nhật `tail` — `O(1)`.
- `dequeue`: tháo `head`, cập nhật `head`; nếu vừa xóa nút cuối thì đặt `tail = null` — `O(1)`.

Cách này tránh dịch mảng nhưng thường **cấp phát riêng từng nút** và thêm overhead con trỏ, có thể kém tính cục bộ cache hơn bộ đệm vòng. Vì vậy chọn giữa queue liên kết và deque/bộ đệm vòng còn tùy khối lượng dữ liệu, chi phí cấp phát, bộ nhớ và tính ổn định của địa chỉ phần tử.

## 13. Bảng so sánh độ phức tạp

Giả sử `n` là số phần tử hiện có, truy cập/ghi một ô và xử lý một nút có chi phí hằng số.

| Biểu diễn | Thêm cuối | Lấy/xóa đầu | Thêm đầu | Xóa cuối | Bộ nhớ/ghi chú |
|---|---|---|---|---|---|
| Mảng chặt, luôn bắt đầu ở `0` | `O(1)` khấu hao nếu dùng mảng động | **`Θ(n)`** do dịch `n-1` ô | **`Θ(n)`** do dịch ô | Thường `O(1)` | Liên tiếp, thuận lợi truy cập theo chỉ số |
| Mảng với `head` và dồn theo ngưỡng | `O(1)` khấu hao | **`O(1)` khấu hao** | Không trực tiếp thuận lợi | Tùy API | Có lần dồn `O(n)`; phải quản lý tiền tố bỏ |
| Bộ đệm vòng cố định | `O(1)` nếu chưa đầy | **`O(1)`** | `O(1)` nếu chưa đầy | `O(1)` | Bộ nhớ `O(C)`, đầy phải xử lý |
| Bộ đệm vòng tăng theo tỷ lệ | `O(1)` khấu hao | **`O(1)`** nếu không dồn/thu hẹp | `O(1)` khấu hao | `O(1)` | Lần mở rộng riêng có thể `O(n)` |
| Deque thư viện phù hợp | `O(1)` theo hợp đồng thao tác đầu/cuối | **`O(1)`** | `O(1)` | `O(1)` | Không được suy ra truy cập giữa luôn `O(1)` |
| Queue trên danh sách liên kết đơn có `head` và `tail` | `O(1)` | **`O(1)`** | Có thể `O(1)` ở đầu | Xóa cuối thường `O(n)` | `O(n)` lưu nút và liên kết |

Các giá trị trong bảng không bao gồm chi phí sao chép sâu hoặc destructor phức tạp của từng phần tử. Với mảng động, chính sách tăng/giảm sức chứa cũng ảnh hưởng độ phức tạp **khấu hao** và thời gian xấu nhất của mỗi thao tác.

Một sai lầm phổ biến là lấy kết luận `append` cuối mảng động **khấu hao `O(1)`** rồi suy ra mọi phép thêm/xóa ở mọi vị trí của mảng đều `O(1)`. **Tăng dung lượng theo cấp số nhân chỉ tối ưu chi phí cấp phát lại**; nó không loại bỏ nhu cầu dịch `n-1` phần tử khi xóa đầu mảng chặt.

## 14. Tác động đến bộ nhớ và tính đúng đắn

Xóa đầu bằng dịch chuyển còn mang các hệ quả khác ngoài thời gian:

**Tham chiếu, chỉ số và iterator.** Nếu phần tử đứng ở chỉ số `i` trước khi xóa đầu, nó thường đứng ở `i-1` sau đó. Một chỉ số lưu sẵn có thể không còn chỉ đúng phần tử logic. Trong các thư viện như C++ `std::vector`, `erase` còn có các quy tắc **vô hiệu hóa iterator/reference** tại và sau vị trí xóa; phải tuân thủ hợp đồng API, không dùng lại tham chiếu đã mất hiệu lực.

**Vòng đời đối tượng.** Việc dịch chuyển có thể dùng thao tác gán/di chuyển cho từng phần tử; phần tử bị xóa phải được hủy hoặc ngừng được quản lý đúng quy tắc của ngôn ngữ. Với mảng lưu tham chiếu, giữ một bản sao tham chiếu ở ô ngoài `size` có thể làm đối tượng không được thu hồi như mong muốn nếu không dọn ô đó.

**Cache locality.** Mảng liên tiếp có thể giúp việc quét dữ liệu nhanh nhờ cache. Dù vậy, xóa đầu thường xuyên vẫn gây công việc dịch các ô. Một bộ đệm vòng cũng dùng bộ nhớ liên tiếp ở mức vật lý, nhưng dãy logic có thể bị chia qua ranh giới cuối/đầu bộ đệm; hai khối vật lý đó vẫn có thể được truy cập hiệu quả theo từng đoạn.

**Dung lượng và giới hạn.** Với bộ đệm vòng cố định, `enqueue` phải có chính sách khi đầy: báo lỗi, chặn chờ, hoặc bỏ dữ liệu theo quy ước được thiết kế rõ. Không tự ghi đè phần tử cũ trừ khi giao diện cam kết kiểu **overwrite ring buffer**.

**Đồng thời.** Cập nhật `head` và `size` bằng một vài lệnh **không tự làm cấu trúc an toàn đa luồng**. Khi nhiều producer/consumer cùng thao tác, cần cơ chế đồng bộ, memory ordering và giải pháp tránh tranh chấp phù hợp. Bộ đệm vòng một luồng ở mục 10 không thể dùng nguyên dạng như queue lock-free.

## 15. Khi nào dùng mảng và khi nào dùng deque?

Hãy chọn theo **mẫu thao tác chính**:

- Nếu cần **truy cập ngẫu nhiên theo chỉ số** và hiếm khi xóa đầu, mảng/mảng động vẫn rất phù hợp; một thao tác xóa đầu `O(n)` thỉnh thoảng có thể không đáng kể.
- Nếu chương trình liên tục **thêm cuối và lấy đầu** như hàng đợi tác vụ, `deque` hoặc bộ đệm vòng thường thích hợp hơn, vì tránh phải dịch nhiều phần tử sau mỗi `dequeue`.
- Nếu cần **thêm/xóa cả hai đầu**, deque biểu diễn đúng ADT hơn mảng chặt.
- Nếu số phần tử tối đa được biết rõ, bộ đệm vòng dung lượng cố định có thể tránh cấp phát lại và có thời gian cập nhật đầu/cuối dễ dự đoán trong mô hình thao tác mảng.
- Nếu số phần tử biến thiên và cần tăng dung lượng, deque động hoặc bộ đệm vòng có mở rộng theo tỷ lệ có thể cho thao tác thêm khấu hao `O(1)`; phải kiểm tra bộ nhớ đỉnh khi tăng.
- Nếu cần **địa chỉ phần tử ổn định** trong nhiều thao tác, hãy xem xét cấu trúc nút và hợp đồng hiệu lực tham chiếu của thư viện, thay vì tự cho rằng mọi loại deque giữ địa chỉ phần tử ổn định.

### Một trường hợp không cần chuyển sang deque ngay

Nếu queue chỉ có tối đa vài phần tử hoặc tổng số lần xóa đầu rất nhỏ, việc dùng `list.pop(0)` có thể đơn giản, dễ hiểu và đủ nhanh. Độ phức tạp tiệm cận không thay thế việc đo hiệu năng thực tế. Nhưng khi queue có thể dài hàng chục nghìn phần tử và thao tác `dequeue` xảy ra liên tục, **việc dịch gần như toàn bộ mảng mỗi lần là tín hiệu rõ ràng cần đổi biểu diễn**.

## 16. Những nhầm lẫn cần tránh

1. **“Xóa một phần tử thì luôn `O(1)`.”** Không; muốn giữ mảng chặt, xóa ở đầu đòi hỏi dịch `n-1` ô.
2. **“Đọc `array[0]` là `O(1)` nên `pop(0)` cũng `O(1)`.”** Hai thao tác có hậu điều kiện khác nhau.
3. **“Mảng động có `append` khấu hao `O(1)` nên xóa đầu cũng khấu hao `O(1)`.”** Tăng sức chứa không làm mất chi phí dịch ô khi xóa đầu.
4. **“Bộ đệm vòng phải dời phần tử khi head tới cuối.”** Không; dùng phép modulo để quay lại chỉ số `0` và tái sử dụng ô trống.
5. **“Chỉ cần head và tail là biết rỗng hay đầy.”** Không chắc: trong mô hình tất cả `C` ô đều có thể dùng, `head == tail` xảy ra ở cả hai trạng thái; cần thêm `size`/cờ hoặc để trống một ô theo quy ước.
6. **“Deque luôn truy cập mọi chỉ số trong `O(1)`.”** Không được suy ra điều đó cho mọi loại deque và mọi ngôn ngữ; hãy xem hợp đồng API.
7. **“Nếu dùng vòng lặp C tối ưu, dịch `n` phần tử trở thành `O(1)`.”** Tối ưu hằng số không đổi lượng dữ liệu phải di chuyển theo `n`.
8. **“Không dịch nên không có chi phí bộ nhớ.”** Bộ đệm vòng vẫn chiếm sức chứa `C`, có thể phải cấp phát lại khi tăng và phải bỏ tham chiếu ở ô đã xóa.

## 17. Bài tập vận dụng

**Bài 1 — Một lần xóa.** Mảng chứa `[8, 4, 1, 7, 5, 3]` và buộc phải giữ dữ liệu từ chỉ số `0` sau khi xóa đầu. Có bao nhiêu phần tử phải dịch? Mảng logic sau xóa là gì?

**Gợi ý:** Có `6-1=5` phần tử cần dịch. Kết quả logic là `[4,1,7,5,3]`.

**Bài 2 — Xóa hết.** Một mảng chứa `n=100` phần tử. Nếu liên tục `pop(0)` cho đến rỗng, tổng số lần dịch ô là bao nhiêu?

**Gợi ý:** `99+98+\cdots+1+0=100\times99/2=4\,950` lần.

**Bài 3 — Offset.** Bộ đệm vòng có `capacity=5`, `head=3`, `size=4`. Những vị trí vật lý chứa bốn phần tử logic lần lượt là gì? Vị trí tiếp theo để `append` (nếu còn chỗ) là bao nhiêu?

**Gợi ý:** Các vị trí là `3,4,0,1`. Vị trí thêm tiếp theo là `(3+4)%5=2`.

**Bài 4 — Quay vòng.** Với deque dung lượng 4 ở mục 10, sau khi thêm `A,B,C`, xóa `A` rồi thêm `D,E`, hãy ghi `head`, `size` và mảng vật lý theo chỉ số `0..3`.

**Gợi ý:** `head=1`, `size=4`, bộ đệm vật lý `[E,B,C,D]`; thứ tự logic `[B,C,D,E]`.

**Bài 5 — Tại sao không chỉ tăng head mãi?** Một queue trên `list` chỉ tăng `head` khi dequeue, không bao giờ dùng lại ô cũ hoặc dồn mảng. Nếu đã enqueue một triệu phần tử rồi dequeue gần hết, vấn đề gì có thể xảy ra?

**Gợi ý:** Độ dài bộ đệm vật lý có thể vẫn rất lớn dù số phần tử logic còn ít; nếu không xóa tham chiếu ở các ô cũ, còn có thể giữ đối tượng không cần thiết. Cần dồn theo đợt hoặc dùng bộ đệm vòng.

**Bài 6 — Chọn cấu trúc.** Một hệ thống cứ nhận tác vụ ở cuối queue rồi xử lý tác vụ đầu tiên. Tại thời điểm cao điểm có `50\,000` tác vụ. Vì sao `deque.popleft()` phù hợp hơn `list.pop(0)`?

**Gợi ý:** `list.pop(0)` phải dịch gần như toàn bộ các ô tham chiếu sau mỗi lần lấy, nên `Θ(n)` với hàng đợi dài. `deque.popleft()` được thiết kế cho chi phí `O(1)` ở đầu.

**Bài 7 — Lý giải chính xác.** Hai chương trình đều dùng “mảng”: chương trình A xóa đầu bằng dịch trái, chương trình B dùng vòng chỉ số. Vì sao chỉ biết “đều dùng mảng” chưa đủ để kết luận chúng có cùng độ phức tạp `dequeue`?

**Gợi ý:** Chi phí phụ thuộc bất biến biểu diễn. A giữ phần tử đầu luôn ở chỉ số `0` và phải dời các phần tử khác; B giữ chỉ số `head` và chuyển vị trí logic đầu mà không dời toàn bộ dữ liệu.

## 18. Checklist khi xây dựng queue/deque

1. **Ngữ nghĩa:** phần tử nào được lấy trước? FIFO hay được phép thao tác cả hai đầu?
2. **Vị trí đầu:** luôn là chỉ số `0` hay có `head` logic?
3. **Bất biến:** `0≤size≤capacity` và ánh xạ từ chỉ số logic sang vật lý có nhất quán không?
4. **Chi phí thực:** có đang chuyển `n-1` phần tử mỗi lần xóa đầu không?
5. **Rỗng/đầy:** cấu trúc báo underflow/overflow như thế nào?
6. **Quay vòng:** có tính chỉ số bằng modulo và kiểm soát `capacity>0` không?
7. **Vòng đời:** sau khi lấy một phần tử, ô đã bỏ có còn giữ tham chiếu không cần thiết không?
8. **Tăng dung lượng:** nếu cần mở rộng, có sao chép theo **thứ tự logic** và xử lý bộ nhớ đỉnh không?
9. **Đồng thời:** thao tác queue có cần khóa hoặc cơ chế đồng thời chuyên dụng không?
10. **Kiểm thử:** đã thử rỗng, một phần tử, đầy, nhiều lần quay vòng và xen kẽ thêm/xóa chưa?

## 19. Tổng kết

Với một mảng liên tiếp phải **giữ các phần tử còn lại bắt đầu tại chỉ số `0`**, xóa phần tử đầu buộc **`n-1` phần tử phải dịch trái**. Do đó, thao tác có **chi phí `Θ(n)`**; nếu xóa lần lượt toàn bộ `n` phần tử ban đầu, tổng số lần dời là **`n(n-1)/2 = Θ(n²)`**. Đọc phần tử đầu trong `O(1)` hoàn toàn không có nghĩa xóa nó và giữ mảng chặt cũng `O(1)`.

Muốn xử lý queue FIFO hiệu quả, ta **thay đổi cách biểu diễn**: giữ chỉ số `head` logic, dồn bộ đệm theo đợt, hoặc dùng **bộ đệm vòng/deque** để di chuyển đầu bằng số học chỉ số thay vì dịch cả mảng. Với dung lượng cố định, các thao tác đầu/cuối của bộ đệm vòng có thể đạt **`O(1)` worst-case**; nếu mở rộng theo cấp số nhân, thao tác thêm thường **`O(1)` khấu hao**.

Bài học quan trọng là: **độ phức tạp không chỉ đến từ việc dùng mảng hay danh sách liên kết, mà còn từ bất biến lưu trữ và thao tác phải duy trì sau mỗi thay đổi**. Đó là cơ sở để chọn cấu trúc dữ liệu đúng cho luồng tác vụ, hàng đợi sự kiện và những ứng dụng thường xuyên thêm ở một đầu, lấy ở đầu kia.
