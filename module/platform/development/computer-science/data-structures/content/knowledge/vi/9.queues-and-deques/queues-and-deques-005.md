# Phân biệt trạng thái đầy và rỗng trong bộ đệm vòng

> **Chương:** Hàng đợi và deque  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Một **bộ đệm vòng** (*circular buffer*, *ring buffer*) dùng một mảng có số slot hữu hạn để lưu dữ liệu theo thứ tự, nhưng thay vì dịch toàn bộ phần tử sau mỗi lần lấy ra, nó cho các chỉ số di chuyển **theo vòng**. Đến cuối mảng, chỉ số quay lại `0`. Cách này là nền tảng để cài **hàng đợi FIFO** (*queue*) và **hàng đợi hai đầu** (*deque*) hiệu quả.

Khó khăn quan trọng nhất không phải công thức modulo, mà là **phân biệt trạng thái rỗng và trạng thái đầy**. Trong nhiều cách cài đặt, cả hai trạng thái đều có thể dẫn đến `head == tail`. Nếu chỉ dựa vào hai chỉ số ấy, chương trình sẽ không biết nên từ chối thao tác lấy hay từ chối thao tác thêm.

Bài học xây dựng hợp đồng, bất biến và bốn cách giải quyết phổ biến: **lưu số phần tử `size`**, **chừa một slot**, **dùng cờ `full`**, và **dùng bộ đếm đọc/ghi tăng dần**. Ta cũng khảo sát áp dụng cho deque, dữ liệu đi qua ranh giới mảng, lỗi thường gặp, độ phức tạp thời gian và bộ nhớ. Các kiến thức này gắn với mục tiêu chung của `COMPUTER_SCIENCE_DATA_STRUCTURES`: chọn cấu trúc phù hợp giữa mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị dựa trên thao tác và bất biến.

## 1. Quy ước chỉ số trước khi nói đến đầy/rỗng

Xét bộ đệm có `C` slot, các chỉ số vật lý hợp lệ là `0,1,...,C-1`, với `C > 0`.

Trong bài này dùng quy ước:

- `head`: **chỉ số slot chứa phần tử sẽ được lấy ra tiếp theo** nếu hàng đợi không rỗng.
- `tail`: **chỉ số slot sẽ được ghi phần tử mới vào tiếp theo** nếu hàng đợi chưa đầy. `tail` là *next write index*, **không phải** chỉ số phần tử cuối.
- `size`: số phần tử logic đang có, khi cài đặt dùng biến đếm.
- `capacity = C`: số slot vật lý của mảng.
- `next(i) = (i + 1) mod C`: chỉ số ngay sau `i` theo vòng.

Với hàng đợi FIFO, phần tử **vào trước được lấy ra trước**:

```text
enqueue(A), enqueue(B), enqueue(C)

Thứ tự logic:
front → [ A | B | C ] ← back

dequeue() → A
dequeue() → B
dequeue() → C
```

Một vòng vật lý có thể trông như sau:

```text
C = 5
Chỉ số:    0     1     2     3     4
Slot:    [ D | E | · | B | C ]
                       ↑
                      head = 3

Thứ tự logic: B → C → D → E
tail = 2 (vị trí sẽ ghi tiếp theo)
size = 4
```

Dù `D` và `E` nằm ở đầu mảng, chúng **đến sau** `B` và `C` theo thứ tự hàng đợi. Không thể suy thứ tự logic chỉ bằng cách đọc mảng vật lý từ trái qua phải.

### 1.1. Chỉ số chuyển theo vòng

Nếu `C = 5`, chuỗi chỉ số sau khi liên tục tăng là:

```text
0 → 1 → 2 → 3 → 4 → 0 → 1 → 2 → ...
```

Điểm mấu chốt:

\[
\operatorname{next}(i) = (i+1)\bmod C.
\]

Với `C > 0` và `0 ≤ i < C`, kết quả luôn trong `[0,C)`. Thao tác `enqueue` thường ghi vào `tail` rồi tăng `tail`; thao tác `dequeue` thường đọc tại `head` rồi tăng `head`. Số bước là hằng số, không cần dịch các phần tử còn lại.

Trong một số tài liệu, `rear` hoặc `tail` lại được định nghĩa là **vị trí phần tử cuối hiện có**. Khi đọc một thuật toán khác, hãy kiểm tra quy ước của nó trước khi sao chép điều kiện đầy/rỗng: các công thức ở đây dành cho `tail = vị trí ghi tiếp theo`.

## 2. Vì sao chỉ có `head` và `tail` là chưa đủ?

Bắt đầu với mảng bốn slot, `head=tail=0`. Hàng đợi rỗng:

```text
Chỉ số:  0     1     2     3
        [ · | · | · | · ]
          ↑
       head=tail=0
Trạng thái: RỖNG
```

Thêm liên tiếp bốn phần tử:

```text
enqueue(A) → ghi slot 0, tail=1
enqueue(B) → ghi slot 1, tail=2
enqueue(C) → ghi slot 2, tail=3
enqueue(D) → ghi slot 3, tail=0

Chỉ số:  0     1     2     3
        [ A | B | C | D ]
          ↑
       head=tail=0
Trạng thái: ĐẦY
```

Cả **rỗng** và **đầy** đều có `head == tail == 0`. Công thức modulo đã quên mất “đã đi qua bao nhiêu vị trí kể từ lần kiểm tra trước”.

Nói cách khác, nếu chỉ lưu phần dư của hai bộ đếm theo `C`, ta không phân biệt được khoảng cách logic `0` và `C`:

\[
0 \bmod C = C \bmod C = 0.
\]

Chương trình cần **thêm một bất biến hoặc một quy ước biểu diễn** để xác định trạng thái. Đây không chỉ là lỗi cú pháp: nếu kiểm tra sai, ta có thể ghi đè phần tử chưa được đọc hoặc cố lấy dữ liệu khi hàng đợi không còn phần tử logic.

## 3. Cách 1 — Lưu biến `size`: dùng đủ tất cả các slot

Đây là phương án dễ dạy và dễ kiểm chứng. Lưu ba biến `head`, `tail`, `size` cùng mảng có `C` slot.

### 3.1. Bất biến

\[
0 \le \text{size} \le C,\qquad
0 \le \text{head},\text{tail}<C.
\]

Với quy ước `tail` là vị trí ghi kế tiếp, luôn có:

\[
\text{tail}=(\text{head}+\text{size})\bmod C.
\]

Vị trí vật lý của phần tử logic thứ `i`, tính từ đầu, là:

\[
\operatorname{slot}(i)=(\text{head}+i)\bmod C,\quad
0\le i<\text{size}.
\]

Hai điều kiện trạng thái không còn nhập nhằng:

```text
empty ⇔ size == 0
full  ⇔ size == C
```

Khi `head == tail`, ta nhìn `size` để biết:

- `size = 0`: rỗng;
- `size = C`: đầy.

Với những trạng thái hợp lệ theo bất biến trên, không còn trường hợp `head == tail` nào khác.

### 3.2. Enqueue và dequeue

Mã giả:

```text
enqueue(x):
    if size == C:
        báo "đầy"
    buffer[tail] = x
    tail = (tail + 1) mod C
    size = size + 1

dequeue():
    if size == 0:
        báo "rỗng"
    x = buffer[head]
    giải phóng tham chiếu ở buffer[head] nếu cần
    head = (head + 1) mod C
    size = size - 1
    return x
```

**Tiền điều kiện** của `enqueue` là `size < C`; hậu điều kiện là thêm `x` vào cuối dãy logic và `size' = size + 1`. **Tiền điều kiện** của `dequeue` là `size > 0`; hậu điều kiện là trả phần tử đầu cũ và `size' = size - 1`. Các phần tử logic còn lại giữ nguyên thứ tự.

Đáng chú ý, sau khi lấy phần tử cuối, có thể có `head == tail` tại **bất kỳ chỉ số vật lý** nào. Không cần đặt cả hai về `0` để biểu diễn rỗng; điều đó chỉ là lựa chọn chuẩn hóa tùy cài đặt.

### 3.3. Theo dõi một chuỗi thao tác qua ranh giới mảng

Dùng `C=4`. Bảng dưới dùng dấu `·` cho slot chưa chứa phần tử logic.

| Thao tác đã hoàn tất | Bộ đệm theo chỉ số `0..3` | `head` | `tail` | `size` | Dãy FIFO logic |
|---|---|---:|---:|---:|---|
| Khởi tạo | `[·,·,·,·]` | 0 | 0 | 0 | `[]` |
| `enqueue(A)` | `[A,·,·,·]` | 0 | 1 | 1 | `[A]` |
| `enqueue(B)` | `[A,B,·,·]` | 0 | 2 | 2 | `[A,B]` |
| `enqueue(C)` | `[A,B,C,·]` | 0 | 3 | 3 | `[A,B,C]` |
| `enqueue(D)` | `[A,B,C,D]` | 0 | 0 | 4 | `[A,B,C,D]` |
| `dequeue() → A` | `[·,B,C,D]` | 1 | 0 | 3 | `[B,C,D]` |
| `dequeue() → B` | `[·,·,C,D]` | 2 | 0 | 2 | `[C,D]` |
| `enqueue(E)` | `[E,·,C,D]` | 2 | 1 | 3 | `[C,D,E]` |
| `enqueue(F)` | `[E,F,C,D]` | 2 | 2 | 4 | `[C,D,E,F]` |

Ở dòng cuối, `head == tail == 2` nhưng `size=4` nên hàng đợi **đầy**, không phải rỗng. Nếu tiếp tục `dequeue()`, thứ tự trả phải là `C, D, E, F`, không phải `E, F, C, D`.

Đây là cách phân biệt rõ nhất giữa **thứ tự slot vật lý** và **thứ tự dữ liệu logic**.

### 3.4. Trường hợp `C=1`

Cách lưu `size` vẫn hoạt động với đúng một slot:

```text
Ban đầu: head=tail=0, size=0 → rỗng
Thêm X:  head=tail=0, size=1 → đầy
Lấy X:   head=tail=0, size=0 → rỗng
```

Nếu dùng modulo với `C=0` sẽ có lỗi chia lấy dư cho 0. Vì vậy cần quy định `C>0`, hoặc có nhánh xử lý đặc biệt cho cấu trúc không có slot.

## 4. Cách 2 — Chừa một slot trống: không cần biến `size` để phân biệt trạng thái

Một kỹ thuật thường dùng là **không cho phép bộ đệm dùng hết tất cả các slot vật lý**. Với mảng có `C` slot, ta chỉ chứa tối đa `C-1` phần tử.

Quy tắc:

```text
empty ⇔ head == tail
full  ⇔ next(tail) == head
next(i) = (i + 1) mod C
```

Khi khoảng cách từ `tail` tới `head` chỉ còn một slot, ta coi bộ đệm **đầy theo hợp đồng**; một slot còn trống về vật lý đóng vai trò dấu phân biệt.

### 4.1. Minh họa với năm slot vật lý

```text
C = 5
Dung lượng sử dụng tối đa = 4

Rỗng:
[ · | · | · | · | · ]
  ↑
head=tail=0

Đã thêm A,B,C,D:
[ A | B | C | D | · ]
  ↑               ↑
head=0           tail=4

next(tail) = next(4) = 0 = head
→ ĐẦY theo quy ước chừa một slot
```

Nếu cho thêm phần tử thứ năm, `tail` sẽ quay về `head` và trở nên không phân biệt được với rỗng. Chính vì vậy bước kiểm tra “đầy” **phải diễn ra trước** khi ghi thêm.

### 4.2. Mã giả

```text
enqueue(x):
    if (tail + 1) mod C == head:
        báo "đầy"
    buffer[tail] = x
    tail = (tail + 1) mod C

dequeue():
    if head == tail:
        báo "rỗng"
    x = buffer[head]
    giải phóng tham chiếu cũ nếu cần
    head = (head + 1) mod C
    return x
```

Vì không lưu `size`, nếu muốn tính độ dài từ hai chỉ số trong mô hình tuần tự hợp lệ, có thể dùng:

\[
\text{size}=(\text{tail}-\text{head}+C)\bmod C.
\]

Công thức này trả giá trị từ `0` đến `C-1`; nó **không bao giờ bằng `C`**, đúng với quyết định chừa một slot.

**Điều kiện sử dụng:** thường cần `C≥2` để chứa được ít nhất một phần tử. Với `C=1`, cấu trúc có thể biểu diễn trạng thái rỗng nhưng dung lượng logic tối đa bằng 0.

### 4.3. Ưu và nhược điểm

Ưu điểm:

- Chỉ cần `head` và `tail` để suy ra trạng thái trong mô hình tuần tự thông thường.
- Điều kiện rỗng/đầy ngắn gọn và có thể áp dụng hiệu quả khi dung lượng cố định.
- Có thể phù hợp với một số thiết kế bộ đệm luồng dữ liệu hoặc vòng sản xuất–tiêu thụ.

Nhược điểm:

- **Mất một slot sử dụng được.** Muốn lưu tối đa `K` phần tử, phải cấp ít nhất `K+1` slot vật lý.
- Người đọc mã dễ nhầm `capacity` vật lý với số phần tử tối đa.
- Khả năng dùng trong nhiều luồng **không tự phát sinh** từ việc bỏ biến `size`; vẫn cần thiết kế đồng bộ bộ nhớ đúng.

Có thể chọn đặt tên `physical_capacity` và `usable_capacity` để tránh nhập nhằng: với quy ước này, `usable_capacity = physical_capacity - 1`.

## 5. Cách 3 — Dùng cờ `full` để tách hai trạng thái khi chỉ số trùng nhau

Cách thứ ba lưu thêm một giá trị boolean `full` bên cạnh `head` và `tail`, nhờ đó dùng được cả `C` slot.

Bất biến trạng thái:

```text
empty ⇔ (head == tail) AND (full == False)
full  ⇔ full == True

Trong các trạng thái hợp lệ:
full == True ⇒ head == tail
Nếu head != tail ⇒ vừa không rỗng vừa không đầy
```

Có thể dùng một dạng kiểm tra đầy đối xứng hơn:

```text
is_full()  = (head == tail) and full
is_empty() = (head == tail) and not full
```

Lưu ý rằng với một thuật toán hợp lệ, sau mỗi thao tác `full=True` chỉ khi `head==tail`. Không nên cho phép trạng thái `full=True` mà hai chỉ số khác nhau.

### 5.1. Thứ tự cập nhật cờ

Mã giả:

```text
enqueue(x):
    if full:
        báo "đầy"
    buffer[tail] = x
    tail = (tail + 1) mod C
    full = (tail == head)

dequeue():
    if head == tail AND not full:
        báo "rỗng"
    x = buffer[head]
    giải phóng tham chiếu cũ nếu cần
    head = (head + 1) mod C
    full = False
    return x
```

Sau mỗi lần lấy ra thành công, cấu trúc chắc chắn **không còn đầy**, nên `full=False` là đúng. Sau mỗi lần thêm thành công, nếu `tail` tiến đến `head`, nó vừa chiếm slot cuối cùng và trở nên đầy.

Khi rỗng, `head==tail` và `full=False`. Khi đầy, `head==tail` và `full=True`. Đối với `C=1`, phương pháp này vẫn phân biệt được hai trạng thái.

### 5.2. Điểm đánh đổi

- Không bỏ phí slot.
- Không cần biến đếm phần tử nếu API không cần trả độ dài thường xuyên.
- Phải cập nhật `full` nhất quán **sau mỗi enqueue/dequeue**; bỏ quên một lần có thể khiến các điều kiện sai.
- Nếu cần trả số phần tử trong `O(1)`, phải duy trì thêm bộ đếm hoặc suy từ chỉ số và cờ: khi `full=True` thì `size=C`, còn khi không đầy thì `size=(tail-head+C) mod C`.

Cả biến `size` và cờ `full` chỉ tốn `O(1)` bộ nhớ metadata. Nên ưu tiên phương án đơn giản và phù hợp với hợp đồng API thay vì mặc định cách nào “nhanh nhất” trong mọi môi trường.

## 6. Cách 4 — Bộ đếm đọc/ghi tăng dần: giữ lại khoảng cách logic

Thay vì lưu chỉ số đã lấy modulo, có thể lưu hai **bộ đếm logic**:

- `read_count`: tổng số phần tử đã lấy ra thành công.
- `write_count`: tổng số phần tử đã thêm vào thành công.

Trong một mô hình số nguyên **không tràn**:

\[
\text{size} = \text{write_count}-\text{read_count}.
\]

Vị trí đọc và ghi trong mảng:

\[
\text{head}=\text{read_count}\bmod C,\quad
\text{tail}=\text{write_count}\bmod C.
\]

Điều kiện:

```text
empty ⇔ write_count == read_count
full  ⇔ write_count - read_count == C

Bất biến:
0 ≤ write_count - read_count ≤ C
```

Với `C=4`, nếu đã ghi 8 phần tử và đọc 4 phần tử:

```text
write_count = 8
read_count  = 4
head = 4 mod 4 = 0
tail = 8 mod 4 = 0

write_count - read_count = 4 = C → ĐẦY
```

Nếu `write_count=read_count=8` thì hai chỉ số modulo vẫn là 0, nhưng hiệu bằng 0 → **RỖNG**.

### 6.1. Tràn số và phép trừ bộ đếm

Trong chương trình thực, bộ đếm có kiểu nguyên hữu hạn, có thể **quay vòng do tràn số**. Không được đơn giản dùng một phép trừ có dấu bị tràn rồi coi kết quả đúng.

Một thiết kế dùng bộ đếm nguyên không dấu có thể tính hiệu theo modulo độ rộng số, nhưng phải **chứng minh các giới hạn** (ví dụ `C` nhỏ hơn phạm vi mà phép hiệu có thể phân biệt), có chính sách xử lý việc quay vòng và quy tắc đồng bộ nếu truy cập đa luồng. Không nên sao chép thủ thuật hiệu bộ đếm từ một ring buffer lock-free mà thiếu các ràng buộc ấy.

Bộ đếm đơn điệu còn hữu ích cho việc tính thứ tự sự kiện hoặc giám sát số lượt đã qua mảng, nhưng chỉ số vật lý vẫn phải áp dụng `mod C` khi truy cập.

## 7. So sánh bốn chiến lược

| Chiến lược | Rỗng khi | Đầy khi | Số phần tử tối đa | Metadata thêm | Điểm cần chú ý |
|---|---|---|---|---|---|
| **Biến `size`** | `size=0` | `size=C` | `C` | Một bộ đếm | Giữ `0≤size≤C` và `tail=(head+size) mod C` |
| **Chừa một slot** | `head=tail` | `next(tail)=head` | `C-1` | Không cần `size`/cờ | Phải phân biệt dung lượng vật lý và logic |
| **Cờ `full`** | `head=tail` và `not full` | `full=True` | `C` | Một boolean | Phải cập nhật cờ sau mỗi thao tác |
| **Bộ đếm tăng dần** | `write=read` | `write-read=C` | `C` | Hai bộ đếm logic | Phải xử lý overflow/đồng bộ đúng |

Không có lựa chọn tốt nhất tuyệt đối. Với queue đơn luồng và API `len()`, phương án `size` thường dễ diễn giải. Với một bộ đệm cố định nhỏ, bỏ một slot có thể đơn giản hóa kiểm tra. Với code đã theo dõi số lượt đọc/ghi, bộ đếm tăng dần có thể tự nhiên hơn. Riêng các cấu trúc đa luồng không khóa đòi hỏi chứng minh thêm về **thứ tự bộ nhớ, tính nguyên tử và quyền sở hữu slot**; bảng trên chỉ phân loại cách nhận biết trạng thái.

## 8. Ví dụ Python hoàn chỉnh: queue vòng sử dụng biến `size`

Ví dụ này dùng một mảng Python làm vùng slot và các biến `head`, `tail`, `size`. Để cho phép phần tử người dùng có giá trị `None`, ta dùng một **sentinel riêng** để biểu diễn slot trống.

Mã được viết cho Python 3.10 trở lên:

```python
from __future__ import annotations

from typing import Generic, Iterator, TypeVar, cast

T = TypeVar("T")
_EMPTY = object()


class RingQueue(Generic[T]):
    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self._slots: list[object] = [_EMPTY] * capacity
        self._head = 0
        self._tail = 0
        self._size = 0

    @property
    def capacity(self) -> int:
        return len(self._slots)

    def __len__(self) -> int:
        return self._size

    def is_empty(self) -> bool:
        return self._size == 0

    def is_full(self) -> bool:
        return self._size == self.capacity

    def enqueue(self, value: T) -> None:
        if self.is_full():
            raise OverflowError("ring queue is full")

        self._slots[self._tail] = value
        self._tail = (self._tail + 1) % self.capacity
        self._size += 1

    def dequeue(self) -> T:
        if self.is_empty():
            raise IndexError("ring queue is empty")

        value = self._slots[self._head]
        assert value is not _EMPTY

        # Không giữ tham chiếu đến phần tử đã lấy ra.
        self._slots[self._head] = _EMPTY
        self._head = (self._head + 1) % self.capacity
        self._size -= 1
        return cast(T, value)

    def peek(self) -> T:
        if self.is_empty():
            raise IndexError("ring queue is empty")
        value = self._slots[self._head]
        assert value is not _EMPTY
        return cast(T, value)

    def __iter__(self) -> Iterator[T]:
        # Không thay đổi cấu trúc trong lúc đang duyệt.
        for offset in range(self._size):
            index = (self._head + offset) % self.capacity
            value = self._slots[index]
            assert value is not _EMPTY
            yield cast(T, value)

    def check_invariants(self) -> None:
        c = self.capacity
        assert 0 < c
        assert 0 <= self._head < c
        assert 0 <= self._tail < c
        assert 0 <= self._size <= c
        assert self._tail == (self._head + self._size) % c


q = RingQueue[str | None](4)
assert q.is_empty()
q.enqueue("A")
q.enqueue("B")
q.enqueue("C")
q.enqueue("D")

assert q.is_full()
assert len(q) == 4
assert list(q) == ["A", "B", "C", "D"]
q.check_invariants()

try:
    q.enqueue("E")
except OverflowError:
    pass
else:
    raise AssertionError("phải từ chối enqueue khi đầy")

assert q.dequeue() == "A"
assert q.dequeue() == "B"
q.enqueue("E")
q.enqueue("F")

assert q.is_full()
assert list(q) == ["C", "D", "E", "F"]
q.check_invariants()

assert [q.dequeue() for _ in range(4)] == [
    "C", "D", "E", "F"
]
assert q.is_empty()
q.check_invariants()

# Capacity = 1 vẫn hoạt động.
single = RingQueue[str | None](1)
single.enqueue(None)
assert single.is_full()
assert single.peek() is None
assert single.dequeue() is None
assert single.is_empty()
```

Một vài chi tiết có chủ đích:

1. **Kiểm tra trước khi ghi/lấy:** không viết vào slot của phần tử còn sống khi đã đầy và không lấy khi đã rỗng.
2. **Slot bị lấy ra được gán về `_EMPTY`:** nếu slot chứa tham chiếu tới đối tượng lớn, việc dọn tham chiếu tránh giữ đối tượng không cần thiết. Đây là chi tiết quản lý tài nguyên, không làm thay đổi dãy FIFO logic.
3. **Không dùng `None` để nhận biết rỗng:** phần tử `None` cũng là một giá trị hợp lệ của người dùng trong ví dụ.
4. **Duyệt theo `size` và áp dụng modulo:** thứ tự quan sát đúng FIFO ngay cả khi các phần tử bọc qua cuối mảng.
5. **Chỉ số `_tail` luôn là nơi ghi tiếp theo**, kể cả lúc đầy; khi đầy, thao tác ghi bị từ chối và không được xem `_tail` là ô trống.
6. **Không bảo đảm đồng thời:** lớp trên không dùng khóa hoặc primitive đồng bộ; không được tự cho là an toàn nếu nhiều thread gọi `enqueue/dequeue` đồng thời.

Hàm `check_invariants` kiểm tra các quan hệ giữa chỉ số và bộ đếm. Nó chưa kiểm tra chi tiết sự sống/chết của từng slot; một bộ kiểm thử sâu hơn có thể xác minh mọi vị trí logic có giá trị khác `_EMPTY` và mọi vị trí không còn được sử dụng đã dọn tham chiếu đúng quy ước.

## 9. Deque: vẫn cùng bài toán đầy/rỗng, nhưng thêm hai chiều

**Deque** (*double-ended queue*) cho phép thêm và lấy phần tử ở **cả đầu lẫn cuối**. Nó có thể dùng cùng bộ đệm vòng và cùng chiến lược phân biệt đầy/rỗng.

Giữ nguyên quy ước:

- `head` là chỉ số phần tử đầu.
- `tail` là chỉ số **ngay sau phần tử cuối**.
- `size` là số phần tử logic.
- `0 ≤ size ≤ C` và `tail = (head + size) mod C`.

Bốn thao tác trong biểu diễn có biến `size`:

### 9.1. Thêm cuối — `push_back(x)`

```text
Nếu size == C: báo đầy

buffer[tail] = x
tail = (tail + 1) mod C
size += 1
```

### 9.2. Lấy đầu — `pop_front()`

```text
Nếu size == 0: báo rỗng

x = buffer[head]
dọn buffer[head] nếu cần
head = (head + 1) mod C
size -= 1
return x
```

Đây chính là hai thao tác FIFO thông thường.

### 9.3. Thêm đầu — `push_front(x)`

```text
Nếu size == C: báo đầy

head = (head - 1 + C) mod C
buffer[head] = x
size += 1
```

Lưu ý phải **giảm `head` trước khi ghi** để tạo phần tử đầu mới. Nếu `head=0`, chỉ số đầu mới là `C-1`.

### 9.4. Lấy cuối — `pop_back()`

```text
Nếu size == 0: báo rỗng

tail = (tail - 1 + C) mod C
x = buffer[tail]
dọn buffer[tail] nếu cần
size -= 1
return x
```

Phải **giảm `tail` trước khi đọc**, bởi `tail` ban đầu trỏ tới slot **sau** phần tử cuối.

### 9.5. Kiểm chứng bằng một ví dụ nhỏ

Với `C=4`:

```text
Bắt đầu:       []          head=0, tail=0, size=0
push_front(A): [A]         head=3, tail=0, size=1
push_back(B):  [A,B]       head=3, tail=1, size=2
push_front(C): [C,A,B]     head=2, tail=1, size=3
push_back(D):  [C,A,B,D]   head=2, tail=2, size=4 (đầy)
pop_back():    [C,A,B]     head=2, tail=1, size=3
pop_front():   [A,B]       head=3, tail=1, size=2
```

Ở thời điểm đầy, `head=tail=2`. Sau khi lấy cuối, `tail` quay về 1; sau khi lấy đầu, `head` tăng từ 2 lên 3. Công thức bất biến `tail=(head+size) mod C` vẫn đúng tại mọi dòng.

Trong một deque có dữ liệu bất biến và capacity cố định, bốn thao tác ở hai đầu đều mất `O(1)` thời gian theo mô hình RAM. Chèn/xóa tại một **vị trí bất kỳ ở giữa** lại có thể phải dịch nhiều phần tử, không tự trở thành `O(1)` chỉ vì đây là deque.

## 10. Những sai lầm điển hình và cách sửa

| Sai lầm | Tại sao sai? | Hướng sửa |
|---|---|---|
| `empty ⇔ head == tail` và `full ⇔ head == tail` khi dùng đủ `C` slot | Hai trạng thái có cùng chỉ số, không đủ thông tin | Thêm `size` hoặc cờ `full`, dùng bộ đếm logic, hoặc chừa slot |
| Dùng `head == tail` để kết luận rỗng trong cách đếm `size` | Lúc đầy cũng có thể `head == tail` | Kiểm tra `size == 0` |
| Dùng `next(tail) == head` cho buffer có biến `size` và dùng đủ `C` slot | Nhầm điều kiện đầy của chiến lược chừa slot với chiến lược đếm | Với biến đếm dùng `size == C` |
| Cấp `C` slot nhưng yêu cầu lưu `C` phần tử khi dùng chiến lược chừa slot | Cách này chỉ chứa được `C-1` phần tử | Cấp `C+1` slot hoặc đổi chiến lược |
| Tăng chỉ số với `(i+1) % size` | `size` có thể bằng 0 hoặc thay đổi; vòng vật lý dựa vào `C` | Dùng `% capacity` |
| Chỉ đọc mảng từ `buffer[0]` đến `buffer[size-1]` để xuất queue | Sau wrap-around, thứ tự logic bắt đầu ở `head` | Đọc `buffer[(head+i) % C]` |
| Đọc `buffer[tail]` để lấy phần tử cuối | `tail` là **slot ghi tiếp theo**, có thể không chứa phần tử | Đọc `buffer[(tail-1+C) % C]` sau kiểm tra không rỗng |
| Không dọn tham chiếu cũ sau khi dequeue | Có thể giữ đối tượng không còn thuộc queue | Gán sentinel/giá trị rỗng nội bộ vào slot đã lấy |
| Coi một giá trị `None` trong dữ liệu là dấu queue rỗng | `None` có thể là dữ liệu hợp lệ | Theo dõi trạng thái độc lập với giá trị lưu |
| Đổi `head/tail` trước khi kiểm tra full/empty | Có thể làm hỏng trạng thái hoặc ghi đè phần tử | Kiểm tra tiền điều kiện, sau đó mới cập nhật |
| Dùng `write_count-read_count` trên số nguyên có dấu đã tràn | Kết quả có thể sai hoặc gây hành vi không xác định tùy ngôn ngữ | Quy định kiểu bộ đếm, giới hạn và xử lý overflow |
| Nhiều producer/consumer cùng sửa chỉ số mà không đồng bộ | Race condition, đọc dữ liệu chưa công bố, mất phần tử | Dùng khóa, queue thread-safe hoặc thuật toán lock-free đã chứng minh đúng |

### 10.1. Sai lệch một đơn vị (*off-by-one*) và modulo âm

Một số ngôn ngữ xử lý phép chia lấy dư với số âm khác Python. Công thức toán học `(head-1+C) mod C` bảo đảm kết quả từ `0` tới `C-1` với `0 ≤ head < C` và `C>0`.

Chẳng hạn:

```text
head = 0, C = 5
head - 1 = -1                  (không phải chỉ số hợp lệ)
(head - 1 + C) mod C = 4       (chỉ số cuối, hợp lệ)
```

Không nên truy cập mảng với chỉ số âm theo ngôn ngữ có cơ chế riêng (như Python) rồi kỳ vọng nó giống logic modulo của mọi ngôn ngữ.

### 10.2. Không đồng nhất kích thước sử dụng và capacity

Với cách lưu `size`:

```text
size = 0, capacity = 8  → rỗng
size = 8, capacity = 8  → đầy
```

Với cách chừa một slot:

```text
physical_capacity = 8
usable_capacity   = 7

Số phần tử logic tối đa = 7
```

Nếu sử dụng deque hoặc queue **động**, còn phải phân biệt số phần tử đang dùng với số slot hiện có; khi mở rộng, mọi công thức modulo phải chuyển sang capacity **mới** sau khi sắp xếp lại các phần tử đúng thứ tự.

## 11. Khi bộ đệm vòng cần mở rộng

Bộ đệm vòng không bắt buộc cố định. Một số **deque động** hoặc **queue động** có thể mở rộng khi đầy thay vì báo lỗi. Thao tác này phải giữ đúng thứ tự logic trong khi thay đổi cách ánh xạ chỉ số vật lý.

Giả sử:

```text
Cũ: C=4, head=2, tail=2, size=4
buffer = [E, F, C, D]
Thứ tự logic = [C, D, E, F]
```

Muốn mở rộng lên `new_capacity=8`, không được chỉ sao chép `buffer[0..3]` rồi đặt `head=0`: cách đó sẽ biến thứ tự thành `[E,F,C,D]`, sai FIFO.

Thuật toán đúng là sao chép theo **thứ tự logic**:

```text
for i from 0 to size-1:
    new_buffer[i] = old_buffer[(head + i) mod old_capacity]

old_buffer = new_buffer
head = 0
tail = size
capacity = new_capacity
```

Kết quả:

```text
new_buffer = [C, D, E, F, ·, ·, ·, ·]
head = 0
tail = 4
size = 4
capacity = 8
```

Nhờ đó những lần `enqueue/dequeue` tiếp theo vẫn giữ đúng FIFO.

### 11.1. Chi phí mở rộng

- Thêm/lấy trên bộ đệm còn chỗ: `O(1)` thời gian.
- Mở rộng khi đầy và cần sao chép `n` phần tử: `O(n)` thời gian và có thể cần `O(n)` bộ nhớ phụ tạm thời.
- Nếu mở rộng theo cấp số nhân và có chiến lược phù hợp, `enqueue` có chi phí **khấu hao `O(1)`**.
- Nếu cấp lại **mỗi lần thêm đúng một slot**, tổng chi phí sao chép có thể lên `Θ(n²)` cho `n` lần thêm từ rỗng.

Khi thu nhỏ bộ đệm, phải bảo đảm `new_capacity ≥ size` với chiến lược dùng đủ slot, hoặc `new_capacity ≥ size+1` với chiến lược chừa slot. Thu nhỏ quá thường xuyên ở ngưỡng đầy/rỗng có thể gây cấp phát qua lại tốn kém.

## 12. Độ phức tạp thời gian và bộ nhớ

Giả định bộ đệm vòng có `C` slot và các thao tác trên một slot có chi phí hằng số. Nếu `size` được lưu, ta có:

| Thao tác | Bộ đệm vòng cố định | Giải thích |
|---|---|---|
| Kiểm tra `is_empty` / `is_full` | `O(1)` | So biến đếm/cờ/chỉ số |
| `enqueue` khi chưa đầy | `O(1)` | Ghi một slot, tiến chỉ số |
| `dequeue` khi chưa rỗng | `O(1)` | Đọc một slot, tiến chỉ số |
| `peek` đầu/cuối | `O(1)` | Đọc tại `head` hoặc slot ngay trước `tail` |
| `push_front` / `push_back` cho deque | `O(1)` | Ghi ở một trong hai đầu |
| `pop_front` / `pop_back` cho deque | `O(1)` | Lấy một trong hai đầu |
| Lấy phần tử logic thứ `i` | `O(1)` khi API hỗ trợ và biết chỉ số | Ánh xạ `(head+i) mod C` |
| Duyệt mọi phần tử đang có | `O(size)` | Phải xử lý mỗi phần tử |
| Sao chép để mở rộng | `O(size)` | Sắp xếp lại theo thứ tự logic |
| Bộ nhớ vùng slot | `O(C)` | Dung lượng cấp sẵn, kể cả khi queue rỗng |
| Metadata bổ sung | `O(1)` | Một vài biến chỉ số, count hoặc cờ |

Với hàng đợi bằng **danh sách liên kết** có `head` và `tail`, thêm cuối và lấy đầu cũng thường đạt `O(1)` nếu cấu trúc đúng. Nhưng bộ đệm vòng thường tránh cấp phát nút riêng lẻ và có tính cục bộ bộ nhớ tốt hơn. Đánh đổi: hàng đợi vòng cố định phải có chính sách rõ khi đầy, hoặc cần cơ chế mở rộng.

**Queue khác stack:** queue lấy trước phần tử vào trước (FIFO), còn stack lấy trước phần tử vào sau (LIFO). **Deque** hỗ trợ cả hai đầu; dùng nó như stack hoặc queue tùy tập thao tác. **Heap** hỗ trợ lấy phần tử theo thứ tự ưu tiên, không phải thứ tự đến. Sự khác nhau này quyết định cấu trúc phù hợp với bài toán.

## 13. Truy cập đồng thời: phân biệt trạng thái chưa đủ để tránh race

Trong hệ thống producer–consumer, có thể có một luồng thêm và một luồng lấy dữ liệu. Ngay cả khi điều kiện full/empty hoàn toàn đúng **trong một lần chạy đơn luồng**, nhiều luồng vẫn có thể thấy trạng thái chưa nhất quán hoặc truy cập một slot trước khi dữ liệu của slot được công bố.

Ví dụ, một producer có thể ghi dữ liệu vào `buffer[tail]` rồi cập nhật `tail`. Consumer không được thấy `tail` mới trước khi thấy dữ liệu mới; điều này liên quan tới **thứ tự bộ nhớ** (*memory ordering*) và biến nguyên tử trong cài đặt lock-free.

Ngoài ra:

- Nếu có **nhiều producer**, hai luồng có thể cùng chọn một `tail` và ghi đè nhau nếu không có cơ chế phân chia slot.
- Nếu có **nhiều consumer**, hai luồng có thể cùng đọc/xóa một phần tử.
- Dùng một biến `size` không nguyên tử, cờ `full` thông thường, hoặc phép so chỉ số đơn thuần **không** làm queue an toàn cho truy cập đa luồng.
- Trong một số thuật toán lock-free còn xuất hiện bài toán *ABA* hoặc thứ tự tuần tự các lượt truy cập slot, cần cơ chế sequence number hay giao thức phù hợp.

Khi cần đồng thời, hãy chọn một queue đã được thiết kế cho mô hình **SPSC** (một producer–một consumer), **MPSC**, **SPMC** hoặc **MPMC** tương ứng, hoặc dùng khóa/điều kiện chờ có hợp đồng rõ. Không nên tự nhận một cài đặt đơn luồng là lock-free chỉ vì dùng vòng và hai chỉ số.

Bộ đệm cũng có thể có chính sách **ghi đè phần tử cũ nhất khi đầy** (thường dùng cho lịch sử sự kiện). Khi đó `enqueue` lúc đầy không nhất thiết báo lỗi mà có thể vừa thêm mới vừa loại cũ. Đây là một **hợp đồng khác**: cần quy định rõ dữ liệu bị mất, cập nhật `head` và điều kiện đánh dấu đầy sau ghi đè.

## 14. Kiểm thử các trường hợp biên

Các lỗi bộ đệm vòng thường không xuất hiện khi chỉ thêm ba phần tử vào mảng lớn. Chúng xuất hiện khi chạm ngưỡng đầy, lấy hết, hoặc đi qua ranh giới `C-1 → 0`.

| Tình huống | Kỳ vọng với queue cố định có `size` |
|---|---|
| Vừa khởi tạo `C>0` | `size=0`, `head=tail`, `is_empty=True` |
| Thêm đúng `C` phần tử | `size=C`, `is_full=True`, `head=tail` |
| Thêm phần tử thứ `C+1` | Báo đầy; không ghi đè và không đổi trạng thái |
| Lấy đúng `C` phần tử | Trả đúng thứ tự FIFO; `size=0` |
| Lấy thêm khi rỗng | Báo rỗng; không đổi trạng thái |
| Xen kẽ thêm/lấy qua cuối mảng | Thứ tự logic không đổi và modulo luôn hợp lệ |
| `C=1` | Phân biệt được đầy/rỗng bằng `size` hoặc cờ |
| Thêm giá trị `None` hợp lệ | Không bị nhầm với trạng thái rỗng |
| Deque `push_front` khi `head=0` | Chỉ số quay tới `C-1` |
| Deque `pop_back` khi `tail=0` | Đọc phần tử ở `C-1` |
| Thay capacity khi có wrap-around | Copy theo thứ tự logic, không theo thứ tự slot vật lý |

Một cách kiểm tra thực tế là xây một **mô hình tham chiếu** dựa trên dãy đơn giản và so sánh sau mỗi thao tác nhỏ:

```text
Với mỗi thao tác trong chuỗi kiểm thử:
    - thực hiện trên ring buffer
    - thực hiện trên dãy tham chiếu
    - so kết quả trả về và thứ tự phần tử còn lại
    - xác nhận 0 <= size <= capacity
    - xác nhận tail == (head + size) mod capacity
```

Với dequeue, phần tử trả về phải trùng **phần tử đầu** của mô hình. Với enqueue lúc đầy, phải tuân thủ chính sách đã công bố: báo lỗi hoặc ghi đè, không tùy tiện thay đổi hành vi.

## 15. Bài tập tự luyện và gợi ý

**Bài 1 — Trạng thái trùng chỉ số.** Một queue vòng có `C=6`, dùng hết các slot. Cho `head=tail=3`. Chỉ dựa vào hai chỉ số, có kết luận được queue đầy hay rỗng không? Cần thông tin nào nữa?

*Gợi ý:* Không; có thể `size=0` hoặc `size=6`. Cần `size`, cờ trạng thái, bộ đếm logic hoặc quy ước chừa một slot.

**Bài 2 — Theo dõi vòng.** Với `C=4`, `head=tail=0`, `size=0`, thực hiện thêm `A,B,C,D` rồi lấy hai phần tử đầu, sau đó thêm `E,F`. Xác định `head`, `tail`, `size`, dãy FIFO và mảng vật lý cuối.

*Gợi ý:* `head=2`, `tail=2`, `size=4`; FIFO `[C,D,E,F]`; slot vật lý `[E,F,C,D]`.

**Bài 3 — Chừa một slot.** Bộ đệm vòng có `C=8` slot vật lý theo chiến lược chừa một slot. Số phần tử tối đa là bao nhiêu? Với `head=3`, giá trị `tail` nào chỉ trạng thái đầy?

*Gợi ý:* Tối đa 7 phần tử; đầy khi `(tail+1) mod 8=3` nên `tail=2`.

**Bài 4 — Cờ đầy.** Một queue dùng `head=tail=2` và `full=False`. Sau khi thêm đủ `C` phần tử, chỉ số lại bằng nhau. Cờ cần có giá trị gì? Sau khi lấy ra một phần tử, cờ đổi ra sao?

*Gợi ý:* `full=True` khi chiếm slot cuối; sau `dequeue` thành công phải đặt `full=False`.

**Bài 5 — Bộ đếm đơn điệu.** Với `C=5`, `write_count=13`, `read_count=9`, queue có bao nhiêu phần tử, `head` và `tail` bằng bao nhiêu? Queue đầy chưa?

*Gợi ý:* `size=4`; `head=9 mod 5=4`, `tail=13 mod 5=3`. Chưa đầy vì `size<5`.

**Bài 6 — Deque.** Bộ đệm `C=5` đang rỗng, `head=tail=0`. Thực hiện `push_front(A)`, `push_back(B)`, `push_front(C)`. Viết dãy logic và `head/tail/size`.

*Gợi ý:* Dãy `[C,A,B]`; `head=3`, `tail=1`, `size=3`. Kiểm tra `(3+3) mod 5=1`.

**Bài 7 — Sửa lỗi modulo.** Một cài đặt tính `head = (head+1) % size` khi `dequeue`. Vì sao có thể gây sai kể cả khi `size>0` lúc bắt đầu?

*Gợi ý:* `size` thay đổi trong suốt vòng đời; modulo phải dùng số slot vật lý `capacity`. Với `size=1`, biểu thức luôn cho chỉ số 0 bất kể vị trí trước đó.

**Bài 8 — Mở rộng khi wrap-around.** Bộ đệm `C=4` có `head=3`, `size=3`, với dãy logic `[X,Y,Z]`. Hãy mô tả cách sao chép sang bộ đệm mới có `C'=8`, xác định `head'` và `tail'`.

*Gợi ý:* Sao chép từ các slot cũ `3,0,1` vào slot mới `0,1,2`; đặt `head'=0`, `tail'=3`, `size'=3`.

**Bài 9 — Truy cập đồng thời.** Một thread thêm và một thread lấy dữ liệu trên queue vòng cùng chia sẻ `head/tail/size` kiểu biến bình thường. Tại sao kiểm tra `size<C` trước khi ghi vẫn có thể chưa đủ an toàn?

*Gợi ý:* Kiểm tra và cập nhật có thể đan xen, dữ liệu hoặc chỉ số bị quan sát ở thời điểm chưa nhất quán; cần đồng bộ hoặc thuật toán đồng thời có hợp đồng.

**Bài 10 — Chính sách khi đầy.** Một bộ ghi log có dung lượng 100 sự kiện muốn luôn giữ **100 sự kiện mới nhất**. Khác gì với queue FIFO từ chối `enqueue` khi đầy? Cần công bố điều gì trong hợp đồng?

*Gợi ý:* Khi thêm sự kiện mới vào buffer đầy, phải loại sự kiện cũ nhất; có mất dữ liệu chủ đích, nên phải cập nhật `head` và bảo đảm `size=100` sau thao tác.

**Bài 11 — Chọn cấu trúc.** Một thuật toán BFS duyệt đồ thị dùng hàng đợi, số đỉnh tối đa đã biết là `V` và mỗi đỉnh được xếp hàng không quá một lần. Có thể dùng ring buffer cố định với dung lượng nào để tránh tình trạng đầy bất ngờ?

*Gợi ý:* Có thể dự trữ `V` slot **sử dụng được** nếu mỗi đỉnh được enqueue tối đa một lần và số đỉnh hữu hạn. Với chiến lược chừa một slot phải cấp ít nhất `V+1` slot vật lý. BFS còn cần tập `visited` phù hợp để tránh xếp trùng nhiều lần.

---

**Điểm cần nắm:** Trong bộ đệm vòng có khả năng dùng đủ `C` slot, `head==tail` **không đủ** để phân biệt đầy và rỗng. Có thể lưu `size`, dùng cờ `full` hoặc bộ đếm đọc/ghi; nếu muốn chỉ dựa vào `head/tail`, có thể **chừa một slot**, đổi lại chỉ lưu được `C-1` phần tử. Luôn xác định rõ `head` là nơi đọc tiếp theo, `tail` là nơi ghi tiếp theo, kiểm tra đầy/rỗng **trước** khi thao tác, và dùng modulo theo **capacity vật lý**. Với deque, công thức được mở rộng cho hai đầu mà vẫn giữ bất biến `tail=(head+size) mod C` trong chiến lược lưu biến đếm.
