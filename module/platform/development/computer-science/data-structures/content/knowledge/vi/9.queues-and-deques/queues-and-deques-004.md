# Hàng đợi vòng bằng mảng và chỉ số quay vòng

Giả sử một hàng đợi nhận năm tác vụ `A, B, C, D, E`. Khi lấy `A` ra, liệu có cần chuyển cả bốn tác vụ còn lại sang trái một ô? **Không.** Nếu biểu diễn bằng **mảng vòng** (*circular array/ring buffer*), ta giữ nguyên các phần tử trong mảng, chỉ dời **chỉ số đầu hàng đợi** tới ô kế tiếp. Khi chạm cuối mảng, chỉ số quay về `0`, tận dụng lại các ô đã được giải phóng ở đầu.

Bài thuộc chương **Hàng đợi và deque** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Trong lộ trình về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, ta cần nắm **bất biến, thao tác và chi phí thời gian/bộ nhớ** để chọn cách biểu diễn phù hợp. Trọng tâm bài này là xây dựng hàng đợi **FIFO** (*First In, First Out*) trên mảng vòng, chứng minh công thức chỉ số quay vòng, xử lý đúng trạng thái rỗng/đầy, phân tích cách mở rộng và liên hệ với deque hai đầu.

## 1. Vì sao cần biến mảng thành một vòng logic?

Hàng đợi FIFO có hai thao tác chính:

- **`enqueue(x)`**: thêm `x` vào **cuối** hàng đợi.
- **`dequeue()`**: lấy phần tử ở **đầu** hàng đợi, chính là phần tử được thêm sớm nhất trong số các phần tử còn lại.

Nếu lưu hàng đợi trong mảng liên tiếp, luôn cố giữ đầu ở chỉ số `0` và sau mỗi lần `dequeue` dịch mọi phần tử còn lại sang trái, một lần lấy đầu có thể mất **`O(n)`** thời gian.

```text
Mảng thường, luôn ép đầu ở vị trí 0:

Trước: [A, B, C, D, _]
dequeue A
Sau:   [B, C, D, _, _]   ← phải dịch B, C, D

Mảng vòng, giữ nguyên các ô đang sử dụng:

Chỉ số:  0  1  2  3  4
Trước:  [A, B, C, D, _], head=0
dequeue A
Sau:    [_, B, C, D, _], head=1   ← chỉ dời head
```

Một queue vòng dùng mảng làm **vùng lưu trữ vật lý**, nhưng hiểu thứ tự FIFO theo một **vòng chỉ số logic**. Các phần tử đang thuộc queue có thể nằm trên **hai đoạn vật lý**: cuối mảng rồi quay về đầu mảng. Điều đó không có nghĩa thứ tự FIFO thay đổi.

Đừng nhầm:

- **Hàng đợi vòng** mô tả **cách lưu trữ** các phần tử.
- **Queue** mô tả **giao diện FIFO**.
- **Deque** (*double-ended queue*) cho phép thêm và lấy ở **cả hai đầu**; có thể cài deque bằng cùng kỹ thuật mảng vòng.
- **Ring buffer ghi đè dữ liệu cũ** là một chính sách khi đầy **khác** queue FIFO thông thường; chỉ dùng khi bài toán công khai cho phép bỏ dữ liệu cũ.

## 2. Bốn đại lượng: `capacity`, `head`, `size` và `tail`

Giả sử mảng `buffer` có dung lượng cố định `C > 0`. Ta lưu:

- `capacity = C`: tổng số ô của mảng vật lý.
- `head`: chỉ số vật lý của **phần tử đầu tiên** khi queue không rỗng; khi rỗng, nó vẫn là một chỉ số hợp lệ dùng cho lần thêm kế tiếp.
- `size = n`: số phần tử **đang thuộc queue**.
- `tail`: trong bài này, **vị trí trống kế tiếp để ghi khi chưa đầy**, được **tính** từ `head` và `size`, thay vì lưu thành một biến độc lập.

Công thức:

\[
\operatorname{tail}=(\operatorname{head}+\operatorname{size})\bmod C.
\]

Phần tử thứ `i` theo thứ tự FIFO, với `0 <= i < size`, nằm ở:

\[
\operatorname{physical}(i)=(\operatorname{head}+i)\bmod C.
\]

Ví dụ `C = 5`, `head = 3`, `size = 4` và bốn phần tử logic `A, B, C, D`:

```text
Chỉ số vật lý:  0    1    2    3    4
buffer:        [C,   D,   _,   A,   B]
head=3, size=4, tail=(3+4)%5=2

Thứ tự FIFO: A → B → C → D
Vị trí:      3   4   0   1
Vị trí ghi kế tiếp khi chưa đầy: 2
```

Ở ví dụ này, mảng vật lý bắt đầu bằng `C`, nhưng **đầu hàng đợi là `A` ở ô 3**. Không được suy ra thứ tự FIFO bằng cách duyệt `buffer[0]` đến `buffer[C-1]`.

### 2.1. Các bất biến cần đúng sau mọi thao tác

Với queue vòng không sử dụng ô đệm giả:

1. `C > 0`.
2. `0 <= head < C`.
3. `0 <= size <= C`.
4. Các phần tử logic theo thứ tự FIFO nằm tại `buffer[(head+i)%C]` với mọi `0 <= i < size`.
5. Nếu `size > 0`, phần tử đầu là `buffer[head]`, phần tử cuối là `buffer[(head+size-1)%C]`.
6. Nếu `size < C`, ô `buffer[(head+size)%C]` **không thuộc tập ô đang chứa phần tử logic**, nên có thể dùng cho lần `enqueue` tiếp theo.

Ta có:

```text
Rỗng: size == 0
Đầy:  size == C
```

**Không phải** `head == tail` tự nó chứng minh queue rỗng. Theo công thức `tail=(head+size)%C`, **cả khi rỗng** (`size=0`) lẫn **khi đầy** (`size=C`) đều có `tail == head`. Biến `size` giúp phân biệt hai trạng thái này.

### 2.2. Quy ước `tail` phải được nói rõ

Một số tài liệu định nghĩa `tail` là **chỉ số phần tử cuối** thay vì **ô ghi tiếp theo**. Hai quy ước này khác nhau:

| Quy ước | Khi không rỗng | Dùng để thêm mới |
| --- | --- | --- |
| `tail` là ô ghi kế tiếp (bài này) | `tail=(head+size)%C` | Ghi ở `tail`, rồi tăng `size` |
| `tail` là chỉ số phần tử cuối | `last=(head+size-1)%C` | Ghi vào ô ngay **sau** `last` |

Không được lấy thuật toán theo quy ước thứ nhất rồi gắn vào biến `tail` được quản lý theo quy ước thứ hai. Cách dễ tránh lỗi là đặt tên rõ **`next_write`** cho chỉ số ghi tiếp theo và **`last_index`** cho phần tử cuối.

## 3. Phép quay vòng bằng modulo

Để tăng chỉ số `i` trong mảng dài `C`:

\[
\operatorname{next}(i)=(i+1)\bmod C.
\]

Với `C=5`:

```text
0 → 1 → 2 → 3 → 4
↑               │
└───────────────┘
```

Những phép tính thường dùng:

```text
next(i)       = (i + 1) % C
previous(i)   = (i - 1 + C) % C
index(i)      = (head + i) % C
next_write    = (head + size) % C
last_index    = (head + size - 1) % C    # chỉ khi size > 0
```

Vì `C > 0`, phép chia lấy dư được xác định. Trong Python, các biểu thức trên không gặp tràn số nguyên thông thường. Với C/C++ và số nguyên độ rộng cố định, cần tính toán để **`head + size` không bị tràn trước khi lấy modulo**, và phải cẩn thận với số âm hoặc kiểu unsigned khi tính `i-1`. Có thể dùng các nhánh `i == C-1 ? 0 : i+1` và `i == 0 ? C-1 : i-1` để tránh một số rủi ro tràn số.

### 3.1. Vì sao modulo không đồng nghĩa “mảng có kích thước lũy thừa của hai”?

Modulo dùng được với **mọi** `C > 0`, ví dụ `C=5`, `C=10` hay `C=1024`. Trong một số triển khai tối ưu hóa thấp cấp, khi `C` là lũy thừa của hai và các giá trị chỉ số là số nguyên không dấu không âm, có thể tính `i % C` bằng `i & (C-1)`. Nhưng công thức dùng **bitmask không đúng với dung lượng tùy ý**; trong bài học nền tảng, hãy ưu tiên modulo rõ nghĩa rồi chỉ tối ưu khi thực sự cần và đã đo đạc.

## 4. Theo dõi một chuỗi thao tác có quay vòng

Lấy `C = 5`, bắt đầu bằng queue rỗng. Ký hiệu `-` là ô **không chứa phần tử logic**; `tail` là **vị trí ghi kế tiếp**, kể cả khi queue đang đầy (lúc ấy không được ghi vào đó).

| Bước | Thao tác | `buffer[0..4]` | `head` | `size` | `tail` | Thứ tự FIFO |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 0 | Bắt đầu | `[-, -, -, -, -]` | 0 | 0 | 0 | `[]` |
| 1 | `enqueue(A)` | `[A, -, -, -, -]` | 0 | 1 | 1 | `[A]` |
| 2 | `enqueue(B)` | `[A, B, -, -, -]` | 0 | 2 | 2 | `[A, B]` |
| 3 | `enqueue(C), enqueue(D)` | `[A, B, C, D, -]` | 0 | 4 | 4 | `[A, B, C, D]` |
| 4 | `dequeue()` trả A | `[-, B, C, D, -]` | 1 | 3 | 4 | `[B, C, D]` |
| 5 | `dequeue()` trả B | `[-, -, C, D, -]` | 2 | 2 | 4 | `[C, D]` |
| 6 | `enqueue(E)` | `[-, -, C, D, E]` | 2 | 3 | 0 | `[C, D, E]` |
| 7 | `enqueue(F)` | `[F, -, C, D, E]` | 2 | 4 | 1 | `[C, D, E, F]` |
| 8 | `enqueue(G)` | `[F, G, C, D, E]` | 2 | 5 | 2 | `[C, D, E, F, G]` |
| 9 | `enqueue(H)` | **Từ chối vì đầy**, không đổi | 2 | 5 | 2 | `[C, D, E, F, G]` |
| 10 | `dequeue()` trả C | `[F, G, -, D, E]` | 3 | 4 | 2 | `[D, E, F, G]` |
| 11 | `enqueue(H)` | `[F, G, H, D, E]` | 3 | 5 | 3 | `[D, E, F, G, H]` |

Điểm quan trọng ở bước 6: `tail` đang là `4` trước khi thêm `E`. Sau khi thêm, ô kế tiếp để ghi là **`0`**, không phải `5`. Ở bước 8, `head == tail == 2` nhưng queue đang **đầy**, không phải rỗng.

### 4.1. Khi queue trở về rỗng

Nếu lấy tiếp `D, E, F, G, H`, `size` sẽ về `0`. `head` có thể là một chỉ số bất kỳ từ `0` đến `C-1`; **không bắt buộc phải đặt lại `head=0`**. Ở trạng thái rỗng, `tail=(head+0)%C=head`, vì vậy lần `enqueue` kế tiếp vẫn ghi đúng ô.

Chọn reset `head=0` khi queue rỗng có thể giúp dễ quan sát, nhưng nếu không reset thì thuật toán cũng đúng. Điều cần nhất quán là **công thức chỉ số**, không phải “queue rỗng thì `head` phải bằng 0”.

## 5. Thuật toán enqueue, dequeue và peek

Giả sử lưu `head`, `size` và một mảng `buffer` dài `C`.

### 5.1. Thêm cuối: `enqueue(x)`

```text
enqueue(x):
    if size == C:
        báo FULL, không thay đổi queue

    write_index = (head + size) % C
    buffer[write_index] = x
    size = size + 1
```

**Thứ tự thao tác:** phải kiểm tra `size < C` trước khi ghi, vì khi đầy, `write_index == head` và thao tác ghi sẽ **đè lên phần tử đầu**. Sau khi ghi thành công mới tăng `size`. Nhờ đó, thao tác thêm thành công bảo toàn thứ tự FIFO cũ rồi gắn `x` ở cuối.

### 5.2. Lấy đầu: `dequeue()`

```text
dequeue():
    if size == 0:
        báo EMPTY, không thay đổi queue

    value = buffer[head]
    buffer[head] = EMPTY_SLOT   # nếu lưu đối tượng, bỏ tham chiếu cũ
    head = (head + 1) % C
    size = size - 1
    return value
```

Khi `size=1`, thao tác này đưa queue về rỗng. Không cần tìm hoặc dịch phần tử khác. Trường `buffer[head]` cũ được **xóa tham chiếu** nếu môi trường quản lý đối tượng cần điều đó, tránh giữ các đối tượng lớn đã lấy ra.

**Cảnh báo về `EMPTY_SLOT`:** đây là mô tả về **trạng thái ô lưu trữ**, không phải giá trị trả ra cho người dùng. Nếu `None/null` là dữ liệu hợp lệ, không được chỉ nhìn một ô chứa `None` để kết luận queue rỗng; phải căn cứ vào `size`.

### 5.3. Đọc đầu/cuối mà không lấy: `front()`, `back()`

```text
front():
    if size == 0: báo EMPTY
    return buffer[head]

back():
    if size == 0: báo EMPTY
    last = (head + size - 1) % C
    return buffer[last]
```

Hai phép đọc không làm thay đổi bất biến hay thứ tự FIFO. Cả ba phép `enqueue`, `dequeue` và `front` chỉ truy cập một số ô cố định, nên là **`O(1)`** trong mô hình RAM khi dung lượng cố định.

## 6. Cài đặt hoàn chỉnh bằng Python

Đoạn mã sau dùng queue vòng **cố định dung lượng**. Chúng ta chọn policy: `enqueue` khi đầy ném `OverflowError`; `dequeue` hoặc `front/back` khi rỗng ném `IndexError`. Khi lỗi, queue không đổi.

```python
class RingQueue:
    def __init__(self, capacity: int):
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity phải là số nguyên dương")

        self._buffer = [None] * capacity
        self._head = 0
        self._size = 0

    def __len__(self):
        return self._size

    @property
    def capacity(self):
        return len(self._buffer)

    def is_empty(self):
        return self._size == 0

    def is_full(self):
        return self._size == self.capacity

    def _next_write(self):
        return (self._head + self._size) % self.capacity

    def enqueue(self, value):
        if self.is_full():
            raise OverflowError("hàng đợi đã đầy")

        index = self._next_write()
        self._buffer[index] = value
        self._size += 1

    def dequeue(self):
        if self.is_empty():
            raise IndexError("không thể dequeue hàng đợi rỗng")

        value = self._buffer[self._head]
        self._buffer[self._head] = None
        self._head = (self._head + 1) % self.capacity
        self._size -= 1
        return value

    def front(self):
        if self.is_empty():
            raise IndexError("không có phần tử đầu")
        return self._buffer[self._head]

    def back(self):
        if self.is_empty():
            raise IndexError("không có phần tử cuối")
        index = (self._head + self._size - 1) % self.capacity
        return self._buffer[index]

    def to_list(self):
        """Xuất phần tử theo thứ tự FIFO; dùng O(n) thời gian."""
        return [
            self._buffer[(self._head + i) % self.capacity]
            for i in range(self._size)
        ]
```

Ví dụ sử dụng và phân biệt dữ liệu `None` với ô rỗng:

```python
q = RingQueue(3)
q.enqueue(None)             # None là phần tử thật
q.enqueue("A")
assert q.front() is None
assert q.back() == "A"
assert q.to_list() == [None, "A"]

assert q.dequeue() is None  # Lấy phần tử None hợp lệ
q.enqueue("B")
q.enqueue("C")
assert q.is_full()
assert q.to_list() == ["A", "B", "C"]

try:
    q.enqueue("D")
except OverflowError:
    pass
assert q.to_list() == ["A", "B", "C"]

assert q.dequeue() == "A"
assert q.dequeue() == "B"
assert q.dequeue() == "C"
assert q.is_empty()

try:
    q.dequeue()
except IndexError:
    pass
assert q.to_list() == []
```

**Độ phức tạp của mã mẫu:** khởi tạo `RingQueue(C)` dùng `O(C)` thời gian và bộ nhớ vì tạo mảng `C` ô. `enqueue/dequeue/front/back/is_empty/is_full` mất `O(1)` thời gian; `to_list` tạo kết quả dài `n`, nên `O(n)` thời gian và bộ nhớ phụ.

Lưu ý: `self._buffer` là danh sách Python chứa tham chiếu đến đối tượng, không phải một mảng byte thô. Việc gán ô sau `dequeue` thành `None` giúp GC không còn bị queue giữ đối tượng đã loại, nhưng đối tượng có thể tiếp tục tồn tại nếu nơi khác vẫn giữ tham chiếu.

### 6.1. Vì sao không dùng `None` để đánh dấu ô đang trống?

Nếu queue được phép chứa `None`, các ô **đang có dữ liệu thật `None`** và ô chưa dùng đều có giá trị vật lý `None`. Điều này **không phá bất biến** vì tập vị trí đang hoạt động được xác định bằng `head` và `size`. Cụ thể:

```text
capacity=3, head=0, size=1
buffer=[None, None, None]

Về mặt logic: queue = [None] (có đúng một phần tử)
Không thể kết luận rỗng bằng cách đếm ô khác None.
```

Đây là lý do nên **tách metadata cấu trúc khỏi dữ liệu người dùng**. Cũng không nên dùng `dequeue() -> None` để báo rỗng nếu `None` là phần tử hợp lệ; hãy ném ngoại lệ hoặc dùng kiểu `Result`/tuple `(success, value)`.

## 7. Chứng minh đúng bằng bất biến và quy nạp

Ta chứng minh sau mỗi thao tác hợp lệ, thứ tự FIFO và các chỉ số đều đúng.

**Cơ sở:** khi khởi tạo, `head=0`, `size=0`, `C>0`. Không có phần tử logic, bất biến `0<=head<C`, `0<=size<=C` và công thức vị trí đều đúng.

**Bước `enqueue(x)` khi chưa đầy:** giả sử trước thao tác, các phần tử logic là `Q=[q0,q1,...,q(n-1)]`, nằm lần lượt ở `(head+i)%C` với `0<=i<n`. Vì `n<C`, ô `(head+n)%C` không trùng vị trí của bất kỳ phần tử logic nào: các phần dư `(head+i)%C` với `i=0..n` là phân biệt khi có tối đa `C` giá trị. Ghi `x` vào ô này và tăng `size` cho kết quả `[q0,...,q(n-1),x]`, không làm đổi phần tử cũ.

**Bước `dequeue()` khi không rỗng:** phần tử đầu ở `buffer[head]` nên giá trị trả ra đúng `q0`. Sau khi tăng `head` một vị trí theo modulo và giảm `size`, phần tử logic thứ `j` mới nằm tại:

\[
((head+1)+j)\bmod C
= (head+(j+1))\bmod C.
\]

Đó chính là vị trí cũ của `q(j+1)`. Vì thế hàng đợi mới là `[q1,q2,...]` như FIFO yêu cầu. Nếu chỉ có một phần tử, `size` mới bằng `0` và queue rỗng hợp lệ.

**Bước lỗi:** nếu `enqueue` gặp đầy hoặc `dequeue` gặp rỗng, phương thức kiểm tra trước khi sửa, nên nội dung và chỉ số không đổi. Do đó các bất biến tiếp tục đúng.

Vậy theo quy nạp, mọi chuỗi `enqueue/dequeue` hợp lệ giữ nguyên **thứ tự FIFO**, **giới hạn dung lượng** và **công thức địa chỉ quay vòng**.

### 7.1. Những bất biến dễ bị kiểm tra thiếu

Chỉ kiểm tra `size<=C` **chưa đủ**. Một cài đặt có thể có `size` đúng nhưng ghi sai chỉ số và trả dữ liệu lệch thứ tự. Một phép kiểm tra khi phát triển nên so sánh **dãy logic từ đầu đến cuối** với một mô hình tham chiếu, không chỉ nhìn vào số lượng.

Với phiên bản tối ưu, không nên duyệt toàn bộ queue để kiểm tra bất biến sau mỗi lần thêm: làm vậy biến một `enqueue` vốn `O(1)` thành `O(n)` nếu tính cả kiểm tra.

## 8. Ba cách phân biệt trạng thái rỗng và đầy

Những cài đặt mảng vòng khác nhau có thể dùng metadata khác nhau, nhưng **phải nêu chính xác hợp đồng**.

### 8.1. Cách A: `head + size` (bài này)

Lưu `head`, `size`, `C`, tính `next_write=(head+size)%C`.

```text
Rỗng ⇔ size == 0
Đầy  ⇔ size == C
```

Ưu điểm: tận dụng **đủ `C` ô**; số phần tử luôn biết trực tiếp; ít rủi ro hai con trỏ bị cập nhật lệch vì không lưu riêng `tail`. Nhược điểm: tính `tail` từ `head+size` và phải duy trì `size` đúng.

### 8.2. Cách B: lưu `head`, `tail` và `size`

`head` là ô đọc, `tail` là ô ghi kế tiếp:

```text
enqueue(x): buffer[tail] = x; tail = (tail+1)%C; size++
dequeue():  value = buffer[head]; head = (head+1)%C; size--
```

Vẫn dùng `size==0` để rỗng và `size==C` để đầy. `tail` được cập nhật độc lập, nên có thêm bất biến `tail == (head+size)%C`. Nếu quên cập nhật `tail` ở một nhánh, lỗi có thể xuất hiện sau nhiều lần quay vòng.

### 8.3. Cách C: cố ý chừa một ô trống

Một cách phổ biến là chỉ lưu **hai chỉ số** `head` (ô đọc) và `tail` (ô ghi kế tiếp), rồi quy ước **luôn chừa một ô không dùng**:

```text
Rỗng ⇔ head == tail
Đầy  ⇔ (tail+1)%N == head
```

Với mảng vật lý dài `N`, cách này chỉ chứa tối đa **`N-1` phần tử**. Nếu yêu cầu chứa tối đa `C` phần tử, phải cấp phát **`N=C+1` ô**. Ưu điểm là phân biệt rỗng/đầy chỉ qua hai con trỏ; đánh đổi là không dùng một ô, và công thức `size` có thể cần tính từ chênh lệch modulo.

| Cách biểu diễn | Dữ liệu giữ thêm | Dung lượng logic tối đa | Điều kiện rỗng/đầy |
| --- | --- | --- | --- |
| `head + size` | Hai số `head, size` | `C` trên `C` ô | `size=0` / `size=C` |
| `head + tail + size` | Ba số | `C` trên `C` ô | `size=0` / `size=C` |
| Một ô dự phòng | Hai số `head, tail` | `N-1` trên `N` ô | `head=tail` / `next(tail)=head` |

Cũng có cách dùng **bộ đếm đọc/ghi tăng đơn điệu** rồi lấy modulo khi truy cập mảng. Khi đó `write_count - read_count` cho biết số phần tử nếu số đếm không bị tràn hoặc được quản lý đúng. Kỹ thuật này hữu ích trong một số ring buffer đồng thời, nhưng mang theo yêu cầu riêng về **tràn bộ đếm, đồng bộ và thứ tự bộ nhớ**; nó không tự biến queue thường thành lock-free.

## 9. Tăng dung lượng mảng vòng mà không đảo thứ tự FIFO

Một queue vòng có dung lượng **tự mở rộng** phải giữ nguyên thứ tự logic ngay cả khi dữ liệu đang bị chia thành hai đoạn vật lý. Đây là chỗ dễ mắc lỗi nếu sao chép thẳng `buffer[0:C]` sang mảng mới rồi đặt `head=0`.

Giả sử:

```text
Cũ: capacity=5, head=3, size=5
Vị trí:  0  1  2  3  4
buffer: [C, D, E, A, B]

Thứ tự logic: [A, B, C, D, E]
```

Khi mở rộng thành `newC=10`, phải **sao chép theo thứ tự logic**:

```text
Mới:
Vị trí:  0  1  2  3  4  5  6  7  8  9
buffer: [A, B, C, D, E, -, -, -, -, -]
head=0, size=5, tail=5
```

Giả mã:

```text
grow():
    oldC = capacity
    newC = oldC * 2
    newBuffer = array(newC)

    for i = 0 .. size-1:
        newBuffer[i] = buffer[(head + i) % oldC]

    buffer = newBuffer
    capacity = newC
    head = 0
    # size giữ nguyên
```

Sau đó `enqueue(x)` bình thường ghi tại `tail=size`. Vòng sao chép mất **`O(n)`** thời gian nếu có `n` phần tử, và cần thêm vùng nhớ `O(newC)` khi cấp phát. Tuy nhiên, nếu mảng tăng gấp đôi mỗi khi đầy, tổng các phần tử phải sao chép qua `m` lần thêm liên tục có giới hạn tuyến tính theo `m` (tổng hình học `1+2+4+...<2m`), nên **`enqueue` có chi phí khấu hao `O(1)`** trong mô hình phần tử chi phí hằng số.

Điểm cần phân biệt:

- **Queue cố định dung lượng:** `enqueue/dequeue` có thời gian liên kết/chỉ số **`O(1)` cho từng thao tác**, nhưng `enqueue` có thể bị từ chối khi đầy.
- **Queue tự tăng dung lượng:** `enqueue` thường **`O(1)` khấu hao**, riêng lần mở rộng có thể là **`O(n)`**.
- **Bộ nhớ:** mảng động có `capacity >= size`; không phải lúc nào chỉ dùng đúng `O(size)` byte ngay sau một chuỗi xóa, trừ khi có chính sách thu nhỏ phù hợp.

### 9.1. Khi thu nhỏ dung lượng

Không nên giảm dung lượng xuống một nửa **ngay khi `size=C/2`** rồi lại tăng gấp đôi khi thêm một phần tử: các thao tác gần ngưỡng có thể gây **co/giãn liên tục** (*thrashing*).

Một chính sách thông dụng là tăng gấp đôi khi đầy nhưng chỉ giảm xuống một nửa khi số phần tử giảm còn khoảng **một phần tư capacity**, đồng thời giữ một **dung lượng tối thiểu**. Khi thay kích thước, vẫn phải sao chép theo thứ tự FIFO và đặt `head=0`. Chính sách này có thể hỗ trợ phân tích khấu hao tốt cho cả chuỗi thêm/xóa, nhưng cần xử lý đúng trường hợp rỗng, ngân sách bộ nhớ và chi phí dọn dẹp đối tượng.

### 9.2. Không giữ con trỏ vật lý cũ sau khi tái cấp phát

Nếu cài bằng `std::vector` trong C++, việc mở rộng có thể di chuyển vùng nhớ. Những con trỏ/iterator cũ vào ô `buffer[i]` có thể bị **vô hiệu hóa**. Hơn nữa, ngay cả khi không di chuyển bộ nhớ, một chỉ số vật lý `i` có thể được tái sử dụng cho **phần tử logic khác** sau nhiều lần quay vòng. Nếu ứng dụng cần định danh ổn định, phải có lớp ID/handle riêng và quy tắc kiểm tra vòng đời; **không dùng chỉ số vòng như ID lâu dài**.

## 10. Mở rộng thành deque: thêm và lấy ở cả hai đầu

**Deque** (phát âm gần “deck”) dùng cùng mảng vòng nhưng hỗ trợ bốn thao tác:

- `push_back(x)`: thêm ở cuối, như `enqueue`.
- `pop_front()`: lấy ở đầu, như `dequeue`.
- `push_front(x)`: thêm ở đầu.
- `pop_back()`: lấy ở cuối.

Với `head` là vị trí phần tử đầu và `size` là số phần tử, hai thao tác mới có thể viết:

```text
push_front(x):
    if size == C: báo FULL
    head = (head - 1 + C) % C
    buffer[head] = x
    size = size + 1

pop_back():
    if size == 0: báo EMPTY
    last = (head + size - 1) % C
    value = buffer[last]
    buffer[last] = EMPTY_SLOT
    size = size - 1
    return value
```

Ví dụ `C=4`, `head=0`, `size=0`:

```text
push_front(A):
  head=3, size=1, buffer=[_, _, _, A], FIFO=[A]

push_back(B):
  head=3, size=2, buffer=[B, _, _, A], FIFO=[A, B]

push_front(C):
  head=2, size=3, buffer=[B, _, C, A], FIFO=[C, A, B]

pop_back():
  trả B; head=2, size=2, buffer=[_, _, C, A], FIFO=[C, A]
```

Trong deque mảng vòng cố định, **cả bốn thao tác ở hai đầu đều `O(1)`**, không cần dời toàn bộ mảng. Đổi lại, truy cập và chèn/xóa ở **giữa** deque vẫn có thể cần di chuyển nhiều phần tử, nên đừng suy ra mọi thao tác đều `O(1)`.

Một queue FIFO thuần túy chỉ cho **thêm cuối, lấy đầu**. Nếu dùng `push_front` để chen việc khẩn cấp lên trước, dữ liệu sẽ không còn tuân thủ FIFO theo thời gian đến; đây là một thay đổi **chính sách xếp lịch**, cần được mô tả rõ.

## 11. So sánh độ phức tạp với các cấu trúc khác

Đặt `n` là số phần tử hiện có, `C` là dung lượng mảng. Bảng dưới mô tả mô hình thông dụng, chưa tính chi phí xử lý payload lớn hoặc đồng bộ đa luồng.

| Cấu trúc | Thêm cuối | Lấy đầu | Xem đầu | Bộ nhớ cấu trúc | Nhận xét |
| --- | --- | --- | --- | --- | --- |
| Mảng thường, dịch trái sau lấy đầu | `O(1)` khấu hao nếu mảng động | `O(n)` | `O(1)` | `O(C)` | Chậm vì phải dịch phần tử |
| Mảng vòng cố định có `head,size` | `O(1)` hoặc từ chối khi đầy | `O(1)` | `O(1)` | `O(C)` | Bố trí liên tiếp, quản lý chỉ số quay vòng |
| Mảng vòng tự tăng gấp đôi | `O(1)` khấu hao, xấu nhất `O(n)` | `O(1)` khi không co | `O(1)` | `O(C)` | Phải sao chép đúng thứ tự logic khi resize |
| Danh sách liên kết đơn lưu `head,tail` | `O(1)` | `O(1)` | `O(1)` | `O(n)` | Thêm con trỏ trên mỗi nút, cấp phát từng nút |
| Deque mảng vòng cố định | `O(1)` | `O(1)` | `O(1)` | `O(C)` | Hỗ trợ thêm/lấy cả hai đầu |

Mảng vòng thường có **tính cục bộ bộ nhớ** tốt hơn danh sách liên kết vì các ô của mảng nằm gần nhau; danh sách liên kết phải đi theo con trỏ giữa những nút có thể được cấp phát rải rác. Tuy nhiên, queue vòng **không cam kết mọi phần tử logic nằm thành một đoạn vật lý liên tiếp**; khi quay vòng, chúng có thể nằm trong hai đoạn. Một số thuật toán batch có thể xử lý **tối đa hai đoạn liên tiếp** thay vì bắt buộc sao chép toàn queue.

Trong Python, `list.pop(0)` cần dịch các tham chiếu còn lại nên thường **`O(n)`**. Nếu cần queue/deque để sử dụng trong ứng dụng, thư viện chuẩn cung cấp `collections.deque` với `append`, `appendleft`, `pop`, `popleft` hiệu quả ở hai đầu. Không nên giả định chi tiết biểu diễn nội bộ của mọi triển khai `deque` giống hệt một mảng vòng đơn như bài học này.

## 12. Ứng dụng thực tế và chính sách khi queue đầy

### 12.1. BFS trên đồ thị

Tìm kiếm theo chiều rộng (*Breadth-First Search, BFS*) sử dụng FIFO:

```text
enqueue(start)
while queue không rỗng:
    u = dequeue()
    for mỗi v kề u chưa được thăm:
        đánh dấu v đã được thăm
        enqueue(v)
```

Queue vòng phù hợp vì thêm cuối và lấy đầu đều `O(1)`. Với đồ thị `V` đỉnh, nếu đánh dấu lúc đưa vào queue để **không đưa trùng**, số phần tử chờ không vượt `V`. Khi chọn queue cố định, dung lượng phải đủ theo giới hạn bài toán; nếu không biết trước giới hạn, dùng queue tự mở rộng hoặc chính sách lỗi rõ ràng. Bản thân BFS vẫn có độ phức tạp **`O(V+E)`** khi biểu diễn danh sách kề và thao tác queue `O(1)`.

### 12.2. Hàng đợi sự kiện, luồng dữ liệu và gói mạng

Một producer đưa sự kiện vào cuối, consumer lấy sự kiện ở đầu. Mảng vòng giúp sử dụng lại bộ đệm mà không cấp phát lại cho mỗi sự kiện. Nhưng một queue có dung lượng hữu hạn phải có chính sách khi đầy:

| Chính sách | Hành vi | Trường hợp sử dụng |
| --- | --- | --- |
| **Từ chối thêm** | Trả `Full`/ném ngoại lệ, giữ nguyên dữ liệu cũ | Tác vụ không được tự ý mất |
| **Backpressure/chờ** | Producer tạm dừng hoặc đợi tới khi có ô trống | Pipeline có khả năng điều tiết tốc độ |
| **Bỏ bản ghi mới** | Không nhận sự kiện mới, báo rõ việc mất dữ liệu | Telemetry cho phép mất mẫu |
| **Ghi đè bản ghi cũ nhất** | Bỏ đầu để nhường chỗ cho dữ liệu mới | Lưu “K mẫu gần nhất”, log vòng |
| **Tăng dung lượng** | Cấp phát mảng lớn hơn khi cần | Tải biến động và còn ngân sách RAM |

**Ghi đè khi đầy không phải là `enqueue` FIFO không mất dữ liệu.** Nếu muốn giữ `C` mẫu mới nhất, cần nói rõ thao tác có thể loại mẫu cũ nhất, đồng thời điều chỉnh `head` và `size` theo đúng hợp đồng. Với hệ thống chấm bài hoặc thanh toán, âm thầm mất tác vụ thường không thể chấp nhận.

### 12.3. Buffer vòng và xử lý theo lô

Khi đọc nhiều phần tử cùng lúc, dãy logic của một ring buffer có thể bị chia thành:

```text
buffer vật lý: [D, E, -, A, B, C]
head=3, size=5, C=6
FIFO: [A, B, C, D, E]

Đoạn 1: buffer[3:6] = [A, B, C]
Đoạn 2: buffer[0:2] = [D, E]
```

Trong ví dụ, số phần tử của đoạn thứ nhất là `min(size, C-head) = min(5,3)=3`; đoạn thứ hai có `size-3=2` phần tử. Thiết kế API trả tối đa hai đoạn (*spans*) có thể tránh một lần sao chép để tạo dãy liên tiếp. Tuy nhiên, nếu một thao tác `enqueue/dequeue/resize` diễn ra trong khi client đang giữ span tới buffer, các địa chỉ hoặc ranh giới logic có thể mất hiệu lực; cần quy định vòng đời của span.

## 13. Mảng vòng không tự động an toàn đa luồng

Ví dụ Python ở mục 6 giả định sử dụng tuần tự hoặc có lớp đồng bộ bên ngoài. Nếu nhiều luồng cùng gọi `enqueue/dequeue`, các biến `head`, `size` và ô `buffer` có thể bị đọc/ghi xen kẽ.

```text
capacity=1, size=0

Producer P1: kiểm tra chưa đầy
Producer P2: kiểm tra chưa đầy
P1 và P2 cùng ghi một ô, cùng cập nhật size
→ có thể mất dữ liệu hoặc hỏng bất biến
```

Để triển khai **queue đồng thời** cần bổ sung thiết kế riêng:

- **Khóa/mutex** bảo vệ kiểm tra và cập nhật trạng thái trong cùng thao tác; nếu hỗ trợ chờ khi đầy/rỗng có thể thêm condition variable và timeout/cancellation.
- Với **SPSC** (*single producer, single consumer*), một số thuật toán dùng head/tail atomics và quy tắc công bố dữ liệu, đọc dữ liệu, thứ tự bộ nhớ (*memory ordering*).
- Với **MPSC/MPMC**, cần xử lý nhiều producer/consumer tranh chấp các vị trí và khả năng tái sử dụng ô; không thể chỉ thay `int` bằng atomic rồi coi như thuật toán đã đúng.

**`is_empty()` rồi `dequeue()` là hai thao tác riêng**: giữa chúng, luồng khác có thể lấy hết dữ liệu. Nếu muốn hành vi nguyên tử, API `try_dequeue()` phải kiểm tra và lấy trong **cùng vùng đồng bộ**. Không nên suy ra một ring buffer là lock-free hoặc thread-safe chỉ từ việc dùng modulo.

## 14. Lỗi thường gặp và cách tránh

1. **Quên modulo:** khi `head=C-1`, tăng `head++` thành `C` sẽ vượt phạm vi mảng; cần quay về `0`.
2. **Nhầm `tail` là phần tử cuối với ô trống kế tiếp:** dùng sai công thức dẫn đến ghi đè hoặc bỏ trống ô.
3. **Xem `head==tail` là rỗng mà không biết quy ước:** trong biểu diễn dùng đủ `C` ô, điều đó cũng xảy ra khi đầy.
4. **Không kiểm tra đầy trước khi thêm:** lần `enqueue` tiếp theo có thể đè lên phần tử đầu còn hợp lệ, gây mất dữ liệu.
5. **Không kiểm tra rỗng trước khi lấy:** đọc một ô chưa chứa dữ liệu logic hoặc trả giá trị cũ.
6. **Quên xóa tham chiếu ở ô vừa `dequeue`:** về mặt logic đã lấy phần tử, nhưng bộ đệm vẫn có thể giữ đối tượng sống không cần thiết.
7. **Dùng `None/null` làm bằng chứng ô không chứa phần tử:** sai nếu dữ liệu được phép là `None/null`; phải dùng `head, size` hoặc metadata hợp lệ.
8. **Sao chép mảng vật lý khi resize mà không chuẩn hóa thứ tự:** đặt `head=0` sau khi copy thẳng toàn buffer sẽ đảo thứ tự FIFO trong trường hợp đã quay vòng.
9. **Quên cập nhật `size` hoặc `tail`:** lần thêm/xóa sau có thể ghi sai ô, dù thao tác vừa rồi trông có vẻ thành công.
10. **Bắt buộc `head=0` khi rỗng:** không cần; có thể che giấu lỗi hiểu sai chỉ số quay vòng.
11. **Dùng phép `& (C-1)` với `C` không phải lũy thừa của hai:** không tương đương phép modulo tổng quát.
12. **Coi queue tự mở rộng luôn `O(1)` worst-case:** lần mở rộng phải sao chép `O(n)` phần tử.
13. **Giả định kiểm tra đầy/rỗng trước thao tác là đủ trong đa luồng:** có thể bị *check-then-act race* nếu không có đồng bộ.
14. **Nhầm vị trí vật lý thành định danh cố định:** ô `buffer[i]` có thể được dùng nhiều lần cho các đối tượng logic khác nhau.

## 15. Kiểm thử các ranh giới quan trọng

Một cài đặt queue vòng nên được thử ở **rỗng, một phần tử, đầy, vừa quay vòng, quay vòng nhiều lần và resize** (nếu có). Đặc biệt, dung lượng `C=1` giúp lộ nhiều lỗi về sự trùng nhau giữa `head` và vị trí ghi.

| Tình huống | Kỳ vọng |
| --- | --- |
| Queue rỗng, gọi `dequeue/front/back` | Báo `EMPTY`, không sửa chỉ số |
| Queue `C=1`, thêm một phần tử | Đầy; `head == tail` theo công thức nhưng vẫn có một phần tử |
| Queue đầy, `enqueue` thêm | Báo `FULL`, giữ nguyên FIFO và metadata |
| Queue đã `dequeue` vài lần rồi thêm tiếp | Tái dùng ô đầu, không dịch mảng |
| Thêm `None` là giá trị hợp lệ | `size` vẫn tăng, `dequeue` trả `None` như dữ liệu |
| Lấy hết phần tử rồi thêm lại | Không mắc kẹt ở chỉ số khác `0` |
| Có nhiều chu kỳ thêm/lấy | Thứ tự `to_list()` khớp FIFO tham chiếu |
| Resize khi `head != 0` và dữ liệu chia hai đoạn | Sao chép đúng thứ tự, đặt `head=0` |

### 15.1. Ví dụ kiểm tra với một mô hình tham chiếu

Đoạn mã tiếp tục sử dụng lớp `RingQueue` ở mục 6:

```python
from collections import deque

q = RingQueue(3)
reference = deque()

operations = [
    ("put", "A"),
    ("put", "B"),
    ("get", None),
    ("put", "C"),
    ("put", "D"),  # Quay vòng vào ô 0 và đầy
    ("get", None),
    ("put", "E"),
    ("get", None),
    ("get", None),
    ("get", None),
]

for action, value in operations:
    if action == "put":
        assert len(reference) < q.capacity
        q.enqueue(value)
        reference.append(value)
    else:
        assert len(reference) > 0
        assert q.dequeue() == reference.popleft()

    assert len(q) == len(reference)
    assert q.to_list() == list(reference)

assert q.is_empty()
```

Phép so sánh mô hình này kiểm tra **thứ tự logic và số phần tử** sau mọi thao tác. Với kiểm thử lớn hơn, có thể sinh các chuỗi `enqueue/dequeue` ngẫu nhiên, tự quản lý điều kiện đầy/rỗng, rồi so với `collections.deque`. Không cần lạm dụng `to_list()` trong đường chạy nóng: nó là phép duyệt `O(n)` dùng cho kiểm thử và quan sát.

## 16. Bài tập tự luyện

**Bài 1.** Mảng vòng có `C=6`, `head=4`, `size=3` và FIFO là `[A,B,C]`. Hãy xác định vị trí vật lý của từng phần tử và chỉ số `tail`.

*Gợi ý:* Vị trí của `A, B, C` lần lượt là `4,5,0`; `tail=(4+3)%6=1`. Phần tử tiếp theo sẽ được ghi vào ô `1` nếu chưa đầy.

**Bài 2.** Với `C=3`, queue rỗng có `head=2`. Lần lượt `enqueue(10)`, `enqueue(20)`, `dequeue()`, `enqueue(30)`. Ghi `head`, `size`, `tail` và FIFO sau từng bước.

*Gợi ý:* Ban đầu `(h,n,t)=(2,0,2)`. Sau hai lần thêm, FIFO `[10,20]`; sau lấy đầu `head=0, size=1`, còn `[20]`; sau thêm `30`, FIFO `[20,30]`, `head=0, size=2, tail=2`.

**Bài 3.** Vì sao `head==tail` không đủ để xác định queue rỗng trong mô hình `tail=(head+size)%C`?

*Gợi ý:* Vì `size=0` và `size=C` cùng khiến `tail=head`. Hãy dùng `size` hoặc thiết kế “chừa một ô” với điều kiện full riêng.

**Bài 4.** Một queue vòng có `C=5`, `head=3`, `size=4`, FIFO `[A,B,C,D]`. Khi chuyển sang mảng `C=10`, vì sao không được copy `buffer[0:5]` sang `newBuffer[0:5]` rồi đặt `head=0`?

*Gợi ý:* Mảng vật lý cũ có thể là `[C,D,_,A,B]`; sao chép tuần tự sẽ đặt `C,D` trước `A,B`, phá FIFO. Phải copy bằng `old[(head+i)%oldC]` vào `new[i]`.

**Bài 5.** Hãy viết `push_front` và `pop_back` cho deque có `head,size,C`, lưu ý điều kiện rỗng/đầy và việc xóa tham chiếu sau lấy.

*Gợi ý:* Thêm đầu giảm `head` theo modulo rồi ghi; lấy cuối đọc ô `(head+size-1)%C`, xóa ô đó rồi giảm `size`.

**Bài 6.** Một hệ thống cần giữ tối đa `100` mẫu cảm biến **mới nhất**, chấp nhận bỏ mẫu cũ. Còn một hệ thống xử lý thanh toán phải giữ **mọi** tác vụ. Hai hệ thống nên dùng cùng chính sách khi ring buffer đầy không?

*Gợi ý:* Không. Bộ đệm mẫu cảm biến có thể ghi đè mẫu cũ theo hợp đồng. Hệ thống thanh toán phải từ chối/chờ/mở rộng hoặc lưu bền vững, tránh âm thầm làm mất tác vụ.

**Bài 7.** Giả sử queue vòng mảng động tăng gấp đôi khi đầy. Vì sao `enqueue` là `O(1)` khấu hao nhưng không phải `O(1)` trường hợp xấu nhất? Chi phí copy khác gì với queue cố định?

*Gợi ý:* Một lần tăng dung lượng phải copy `n` phần tử theo **thứ tự FIFO**, mất `O(n)`. Nhưng tổng các lần copy trong `m` thao tác thêm được chặn bởi tổng hình học `O(m)`. Queue cố định không resize nên thao tác chỉ số là `O(1)` hoặc trả full.

**Bài 8.** Nêu một chuỗi thao tác nhỏ có thể phát hiện cài đặt quên modulo, một chuỗi phát hiện quên kiểm tra đầy và một chuỗi phát hiện quên xóa tham chiếu khi lấy phần tử.

*Gợi ý:* Dùng `C=1` hoặc `2`, thực hiện nhiều vòng `enqueue/dequeue`; thử `enqueue` lần nữa khi đã đầy; và quan sát các ô nội bộ còn giữ đối tượng sau khi queue rỗng. Để kiểm tra giữ đối tượng trong môi trường GC, cần kiểm soát mọi tham chiếu bên ngoài.

## 17. Ghi nhớ trọng tâm

- **Queue FIFO** lấy phần tử **vào trước ra trước**; mảng vòng chỉ thay cách bố trí vật lý, không thay thứ tự logic.
- Dùng `head` và `size` với `C>0`: phần tử logic thứ `i` ở `(head+i)%C`; vị trí ghi tiếp theo là `(head+size)%C`.
- **Bất biến:** `0<=head<C`, `0<=size<=C`; rỗng khi `size=0`, đầy khi `size=C`.
- Khi `dequeue`, **không dịch mảng**: lấy `buffer[head]`, bỏ tham chiếu cũ, quay `head` sang ô kế tiếp và giảm `size`.
- Khi `enqueue`, phải kiểm tra chưa đầy **trước khi ghi**; việc `head==tail` tự nó không phân biệt được đầy/rỗng trong cách dùng đủ `C` ô.
- Queue vòng cố định hỗ trợ thêm cuối/lấy đầu **`O(1)`**; queue động tăng gấp đôi có **`O(1)` khấu hao** cho thao tác thêm nhưng có lần resize **`O(n)`**.
- **Deque** mở rộng cùng ý tưởng để thêm/lấy ở **cả hai đầu** trong `O(1)`; chèn/xóa ở giữa không tự được `O(1)`.
- Policy khi đầy, vòng đời tham chiếu, đồng bộ đa luồng và xử lý resize đều là **một phần đặc tả**, không phải chi tiết phụ.

Khi cài một hàng đợi vòng, hãy thử ngay ba trạng thái **rỗng, một phần tử, đầy**, rồi thực hiện đủ thao tác để **chỉ số vượt cuối mảng và quay về đầu**. Nếu công thức vị trí, thứ tự FIFO và điều kiện rỗng/đầy vẫn đúng trong những tình huống đó, bạn đã có nền tảng vững chắc để sử dụng queue vòng trong BFS, xử lý tác vụ, streaming và deque.
