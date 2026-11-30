# Deque bằng mảng vòng hoặc các khối liên kết

## 1. Vì sao deque cần một cách biểu diễn riêng?

**Deque** (*double-ended queue*, hàng đợi hai đầu) là cấu trúc dữ liệu cho phép **thêm và lấy phần tử ở cả đầu trái lẫn đầu phải**. Nó mở rộng khả năng của queue FIFO (thêm cuối, lấy đầu) và cũng có thể dùng như stack LIFO (thêm cuối, lấy cuối).

Ví dụ, một bộ xử lý công việc có thể lấy tác vụ thường từ đầu hàng đợi, nhưng thỉnh thoảng cần đưa tác vụ khẩn cấp vào đầu; một thuật toán **sliding window** vừa loại phần tử cũ ở đầu, vừa thêm phần tử mới vào cuối; một lịch sử xử lý có thể thêm hoặc hoàn tác ở cả hai biên.

Nếu cài deque bằng **mảng động thông thường** rồi thực hiện `insert(0, x)` và `pop(0)`, mỗi thao tác ở đầu có thể cần dịch chuyển `O(n)` tham chiếu. Hai cách cài đặt được nghiên cứu trong bài này khắc phục điểm yếu đó:

1. **Mảng vòng** (*circular array/ring buffer*): tái sử dụng các ô đầu–cuối theo phép chia lấy dư, không phải dời cả dãy sau mỗi thao tác.
2. **Các khối liên kết** (*linked blocks/segmented deque*): chia dữ liệu thành nhiều khối chứa nhiều phần tử, nối các khối để mở rộng ở hai đầu mà không cần sao chép toàn bộ dãy sang một mảng lớn.

Trong chương **Hàng đợi và deque** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta sẽ phân tích **bất biến, thao tác, thời gian và bộ nhớ** của hai cách biểu diễn. Kiến thức này giúp lựa chọn cấu trúc phù hợp trong hệ sinh thái mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị.

**Sau bài học, bạn có thể:**

- Mô tả chính xác các thao tác và bất biến của deque.
- Cài đặt deque bằng mảng vòng có `head`, `size` và `capacity`, kể cả khi chỉ số quay vòng.
- Hiểu cách tăng dung lượng, chuẩn hóa vị trí logic và phân tích thời gian *amortized*.
- Xây dựng deque bằng các khối liên kết hai chiều, theo dõi vùng phần tử hợp lệ trong mỗi khối.
- So sánh hai biểu diễn theo bộ nhớ, tính cục bộ cache, cấp phát, truy cập ngẫu nhiên và nhu cầu ứng dụng.

## 2. Đặc tả trừu tượng và bất biến L/R

Deque là **kiểu dữ liệu trừu tượng** (*ADT*). Đặc tả nói **có thể làm gì**, chưa quy định phải sử dụng mảng hay nút liên kết nào.

| Thao tác | Ý nghĩa | Dãy logic sau thao tác |
| --- | --- | --- |
| `append(x)` / `push_right(x)` | Thêm vào phải | `[a, b] → [a, b, x]` |
| `appendleft(x)` / `push_left(x)` | Thêm vào trái | `[a, b] → [x, a, b]` |
| `pop()` / `pop_right()` | Lấy và xóa cuối phải | `[a, b, x] → [a, b]`, trả `x` |
| `popleft()` / `pop_left()` | Lấy và xóa đầu trái | `[x, a, b] → [a, b]`, trả `x` |
| `peekleft()`, `peekright()` | Xem hai đầu mà không xóa | Dãy giữ nguyên |
| `is_empty()`, `size()` | Kiểm tra rỗng và số phần tử | Không làm thay đổi dãy |

Mỗi thao tác lấy/xem đầu phải kiểm tra **không rỗng**. Trật tự các phần tử còn lại phải được giữ nguyên nếu không có thao tác sắp xếp hoặc yêu cầu đặc biệt nào khác.

Ví dụ:

```text
Khởi tạo       []
append("B")    [B]
appendleft("A") [A, B]
append("C")    [A, B, C]
popleft()      [B, C]       trả A
pop()          [B]          trả C
```

**Bất biến logic:** sau mọi thao tác thành công, nếu duyệt từ trái sang phải, ta gặp đúng `n` phần tử đang có, không bỏ sót, không lặp, không đổi thứ tự của những phần tử không bị xóa.

### Deque khác queue, stack và priority queue thế nào?

| Cấu trúc | Thứ tự xử lý | Đầu được phép thao tác |
| --- | --- | --- |
| **Stack** | LIFO | Thường chỉ một đầu |
| **Queue** | FIFO | Thêm một đầu, lấy đầu còn lại |
| **Deque** | Quyết định ở mỗi lần thêm/lấy | Cả hai đầu |
| **Priority queue/heap** | Theo khóa ưu tiên | Theo ưu tiên, không nhất thiết theo thời điểm vào |

Deque **không phải** cấu trúc tự giữ các phần tử có ưu tiên cao ở đầu. Việc `appendleft` có nghĩa là **người gọi chủ động chọn** đặt phần tử vào đầu. Muốn tự lấy phần tử có ưu tiên nhỏ nhất/lớn nhất từ tập tác vụ bất kỳ, heap thường thích hợp hơn.

## 3. Cách 1: mảng vòng

### 3.1. Vì sao gọi là “vòng”?

Một **mảng vòng** vẫn có một vùng chứa vật lý với các ô đánh số `0, 1, ..., c-1`. “Vòng” là **cách diễn giải chỉ số**: sau ô `c-1`, vị trí kế tiếp về mặt logic quay lại ô `0`.

```text
Vùng chứa vật lý có capacity c = 5:

  Chỉ số       0    1    2    3    4
             ┌────┬────┬────┬────┬────┐
  buffer     │ C  │ ·  │ ·  │ A  │ B  │
             └────┴────┴────┴────┴────┘
                                  ↑    ↑
                                 head  |

Dãy logic: [A, B, C]

Đi từ head = 3:
    3 → 4 → 0 → 1 → 2 → 3 → ...
```

Chỉ số **logic** của phần tử khác với chỉ số **vật lý** trong buffer. Không phải lúc nào phần tử đầu cũng nằm ở ô `0`.

### 3.2. Ba biến quản lý chính

Một mảng vòng động có thể duy trì:

- `buffer`: vùng chứa có `capacity = c > 0` ô.
- `head`: chỉ số vật lý của **phần tử logic đầu tiên**, hoặc một vị trí quy ước khi rỗng.
- `size = n`: số phần tử hợp lệ, với `0 ≤ n ≤ c`.

Khi `n > 0`, phần tử logic ở vị trí `i` (`0 ≤ i < n`) nằm tại:

\[
\operatorname{physical}(i)=(head+i)\bmod c
\]

Chỉ số nơi sẽ **thêm bên phải** nếu còn chỗ là:

\[
tail_{\text{slot}}=(head+n)\bmod c
\]

**Chú ý:** `tail_slot` là **ô trống để thêm mới**, không phải chỉ số của phần tử cuối cùng. Phần tử cuối, nếu `n > 0`, nằm tại `(head+n-1) mod c`.

### 3.3. Bất biến biểu diễn

1. `capacity > 0`; `0 ≤ size ≤ capacity`.
2. `0 ≤ head < capacity`.
3. Các phần tử logic là đúng `size` ô tại chỉ số `(head+i) mod capacity` với `i=0..size-1`.
4. Không có hai vị trí logic hợp lệ khác nhau trỏ vào cùng một ô vật lý khi `size ≤ capacity`.
5. Các ô nằm ngoài dãy logic **không được xem là phần tử**, kể cả khi tình cờ còn dữ liệu cũ.

Vì có biến `size`, ta phân biệt được **rỗng** (`size == 0`) và **đầy** (`size == capacity`), dù biểu thức `(head+size) mod capacity` có thể bằng `head` trong **cả hai trạng thái**.

> Một số cách cài queue vòng không lưu `size` mà dành riêng **một ô không dùng** để phân biệt rỗng/đầy. Đó là một bất biến khác. Không trộn lẫn công thức của hai thiết kế.

## 4. Thao tác ở hai đầu mảng vòng

Giả sử đã còn ít nhất một ô dự phòng. Tất cả thao tác này chỉ tính một vài chỉ số và ghi/đọc tối đa một ô.

### 4.1. Thêm bên phải: `append(x)`

```text
Yêu cầu: size < capacity
slot = (head + size) mod capacity
buffer[slot] = x
size = size + 1
```

Không cần dịch những phần tử đang có. Nếu `head + size` vượt `capacity - 1`, phép modulo đưa vị trí về đầu vùng chứa.

### 4.2. Thêm bên trái: `appendleft(x)`

```text
Yêu cầu: size < capacity
head = (head - 1 + capacity) mod capacity
buffer[head] = x
size = size + 1
```

Vì thay `head` trước khi ghi, phần tử mới trở thành đầu logic. Công thức `(head-1+capacity) mod capacity` giữ chỉ số không âm trong môi trường sử dụng số nguyên không dấu. Trong Python, có thể viết `(head - 1) % capacity`.

### 4.3. Lấy bên trái: `popleft()`

```text
Yêu cầu: size > 0
value = buffer[head]
xóa tham chiếu ở buffer[head] nếu cần
head = (head + 1) mod capacity
size = size - 1
return value
```

**Không cần dời** các phần tử còn lại về đầu buffer: ta chỉ đổi vị trí `head` để bỏ qua ô vừa lấy.

### 4.4. Lấy bên phải: `pop()`

```text
Yêu cầu: size > 0
slot = (head + size - 1) mod capacity
value = buffer[slot]
xóa tham chiếu ở buffer[slot] nếu cần
size = size - 1
return value
```

Phần tử cuối nằm tại `(head+size-1) mod capacity`, nên việc `pop()` không làm thay đổi `head`, trừ khi ta chọn **đặt lại `head = 0` khi rỗng** để thuận tiện kiểm thử.

### 4.5. Minh họa toàn bộ quá trình quay vòng

Giả sử `c = 5`, `head = 3`, `size = 3` và dãy logic là `[A, B, C]`:

| Bước | Thao tác | `head` | `size` | Dãy logic từ trái sang phải |
| --- | --- | ---: | ---: | --- |
| 0 | Ban đầu | 3 | 3 | `[A, B, C]` |
| 1 | `append(D)`, ghi vào ô 1 | 3 | 4 | `[A, B, C, D]` |
| 2 | `appendleft(X)`, ghi vào ô 2 | 2 | 5 | `[X, A, B, C, D]` |
| 3 | `popleft()`, trả X | 3 | 4 | `[A, B, C, D]` |
| 4 | `pop()`, trả D | 3 | 3 | `[A, B, C]` |

Sau bước 2, vùng chứa **vật lý** là:

```text
Chỉ số       0    1    2    3    4
buffer      [C,   D,   X,   A,   B]
                        ↑
                      head=2

Dãy logic: X → A → B → C → D
            2   3   4   0   1    (chỉ số vật lý)
```

Đây là lý do không được chỉ in `buffer[0:size]` để thu được dãy logic khi có wrap-around.

## 5. Cài mảng vòng động bằng Python

Mô hình giáo dục sau dùng `list` làm **buffer vật lý** với capacity do lớp tự quản lý. Chính `list` Python đã có cơ chế cấp phát riêng; mục đích ở đây là minh họa công thức chỉ số và bất biến, không phải khẳng định cách cài này tiết kiệm RAM hơn `collections.deque`.

```python
class CircularDeque:
    def __init__(self, initial_capacity=4):
        if initial_capacity <= 0:
            raise ValueError("capacity phải dương")
        self._buffer = [None] * initial_capacity
        self._head = 0
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self._size == 0

    @property
    def capacity(self):
        return len(self._buffer)

    def _physical(self, logical_index):
        return (self._head + logical_index) % self.capacity

    def _grow(self):
        old_capacity = self.capacity
        new_capacity = max(2, 2 * old_capacity)
        new_buffer = [None] * new_capacity

        # Chép theo thứ tự LOGIC, kể cả khi vòng đang bị chia đôi.
        for i in range(self._size):
            new_buffer[i] = self._buffer[self._physical(i)]

        self._buffer = new_buffer
        self._head = 0

    def append(self, value):
        if self._size == self.capacity:
            self._grow()
        slot = self._physical(self._size)
        self._buffer[slot] = value
        self._size += 1

    def appendleft(self, value):
        if self._size == self.capacity:
            self._grow()
        self._head = (self._head - 1) % self.capacity
        self._buffer[self._head] = value
        self._size += 1

    def popleft(self):
        if self._size == 0:
            raise IndexError("popleft từ deque rỗng")
        value = self._buffer[self._head]
        self._buffer[self._head] = None
        self._head = (self._head + 1) % self.capacity
        self._size -= 1
        if self._size == 0:
            self._head = 0
        return value

    def pop(self):
        if self._size == 0:
            raise IndexError("pop từ deque rỗng")
        slot = self._physical(self._size - 1)
        value = self._buffer[slot]
        self._buffer[slot] = None
        self._size -= 1
        if self._size == 0:
            self._head = 0
        return value

    def peekleft(self):
        if self._size == 0:
            raise IndexError("peekleft từ deque rỗng")
        return self._buffer[self._head]

    def peekright(self):
        if self._size == 0:
            raise IndexError("peekright từ deque rỗng")
        return self._buffer[self._physical(self._size - 1)]

    def __iter__(self):
        # Giả định deque không bị sửa trong khi đang duyệt.
        for i in range(self._size):
            yield self._buffer[self._physical(i)]


d = CircularDeque(2)
d.append("B")
d.appendleft("A")
d.append("C")                 # Kích hoạt tăng capacity
print(list(d))                # ['A', 'B', 'C']
print(d.peekleft(), d.peekright())  # A C
print(d.capacity)             # 4
print(d.popleft())            # A
d.appendleft("X")
print(list(d))                # ['X', 'B', 'C']
print(d.pop())                # C
print(list(d))                # ['X', 'B']
```

**Ý nghĩa của việc gán `None` sau pop:** buffer ở ví dụ chứa tham chiếu Python; khi bỏ một phần tử khỏi dãy logic, xóa tham chiếu tại ô cũ giúp nó không bị buffer giữ sống ngoài ý muốn. `None` vẫn có thể là **giá trị dữ liệu hợp lệ** vì việc xác định ô hợp lệ phụ thuộc `size`, **không phụ thuộc giá trị ô**.

### 5.1. Bất biến sau mỗi thao tác

Sau `append`, `appendleft`, `pop` hoặc `popleft`:

1. `0 ≤ _size ≤ capacity`.
2. `0 ≤ _head < capacity`.
3. Duyệt `i=0.._size-1` bằng `_physical(i)` cho đúng thứ tự dữ liệu.
4. Không cần dời một đoạn phần tử chỉ vì thêm/lấy ở hai đầu, khi vẫn còn chỗ.
5. Các ô đã xóa không được tính trong dãy logic.

Ví dụ này **không tự thu hẹp** capacity khi deque ít phần tử. Thu hẹp có thể tiết kiệm bộ nhớ ổn định nhưng cần một chính sách tránh liên tục tăng–giảm dung lượng khi `size` dao động quanh ngưỡng.

## 6. Khi mảng vòng đầy: mở rộng mà vẫn bảo toàn thứ tự

Với `size == capacity`, không thể thêm vào bất cứ đầu nào nếu không thay đổi cách lưu. Một **deque có capacity cố định** có thể từ chối thao tác hoặc áp dụng chính sách ghi đè có chủ đích. Một **deque động** thông thường sẽ mở rộng vùng chứa.

Quy trình mở rộng:

1. Cấp phát vùng mới có capacity `c_{\text{new}} > c_{\text{old}}`.
2. Duyệt `i = 0..n-1` và chép phần tử logic thứ `i` ở `old[(head+i) mod c_old]` sang `new[i]`.
3. Đổi buffer sang vùng mới, đặt `head = 0`; giữ nguyên `size = n`.
4. Thêm phần tử mới bằng công thức thao tác ở đầu hoặc cuối.

```text
Mảng cũ đầy (capacity = 4, head = 2):

Chỉ số:      0    1    2    3
old        [C,   D,   A,   B]
Dãy logic:  A → B → C → D

Mảng mới (capacity = 8):

Chỉ số:      0    1    2    3    4    5    6    7
new        [A,   B,   C,   D,   ·,   ·,   ·,   ·]
head = 0, size = 4
```

**Lỗi dễ gặp:** sao chép một đoạn vật lý từ `old[0]` thay vì theo `head` sẽ biến `[A, B, C, D]` thành `[C, D, A, B]`, làm hỏng **thứ tự logic** dù toàn bộ phần tử vẫn còn.

### 6.1. Thời gian amortized

Nếu `capacity` tăng theo một hệ số cố định lớn hơn 1 (chẳng hạn gấp đôi), chuỗi nhiều lần thêm ở hai đầu có tổng chi phí sao chép do resize được phân bổ cho các lần thêm. Khi đó:

- Thêm trái/phải **khi còn chỗ**: `O(1)`.
- Một lần thêm đúng lúc phải resize: có thể `O(n)`.
- Thêm trái/phải **amortized** qua chuỗi thao tác với chính sách tăng hợp lý: `O(1)`.
- Xóa trái/phải khi không thu hẹp: `O(1)`.

Không nên phát biểu “mọi lần thêm đều `O(1)`” nếu implementation có thể sao chép `n` phần tử ở lần resize.

### 6.2. Bộ nhớ và đỉnh cấp phát

Nếu mỗi ô vật lý lưu `s` byte và capacity là `c`, phần vùng chứa cần xấp xỉ `c × s` byte, chưa tính header, padding hoặc đối tượng được tham chiếu.

Trong lúc mở rộng, nếu vùng cũ và vùng mới cùng tồn tại, bộ nhớ đỉnh của **hai vùng chứa** có thể xấp xỉ:

\[
M_{\text{peak, buffers}} \approx (c_{\text{old}} + c_{\text{new}})\,s
\]

Ví dụ buffer 1.024 ô được nhân đôi thành 2.048 ô, mỗi ô 8 byte: hai buffer có thể đồng thời chiếm `(1024+2048) × 8 = 24.576` byte, trong khi sau mở rộng buffer mới chỉ cần `16.384` byte. Đây là **ước lượng trong mô hình** và không tính dữ liệu đối tượng ngoài buffer.

Một số allocator có thể mở rộng tại chỗ, nhưng mô hình copy-to-new-buffer là cách dễ giải thích và kiểm chứng cho deque vòng.

### 6.3. Dùng phép AND thay modulo?

Nếu `capacity` luôn là lũy thừa của 2, phép `i % capacity` trên chỉ số nguyên không âm có thể viết tương đương thành `i & (capacity - 1)`. Một số thư viện/biên dịch có thể tối ưu biểu thức này.

**Không được thay `% capacity` bằng `& (capacity - 1)` nếu capacity không phải lũy thừa của 2**. Ưu tiên mã dễ hiểu trước, sau đó đo thực tế nếu cần tối ưu.

## 7. Cách 2: deque bằng các khối liên kết

Mảng vòng động cần **một vùng chứa lớn**, và việc mở rộng có thể di chuyển toàn bộ các phần tử sang vùng mới. Một hướng khác là **chia dãy thành nhiều khối kích cỡ cố định hoặc gần cố định**, mỗi khối chứa nhiều phần tử. Các khối nối với nhau bằng liên kết `prev`/`next`.

Ví dụ mỗi khối có tối đa `B = 4` ô:

```text
Đầu trái                                                  Đầu phải
   │                                                         │
   ▼                                                         ▼
┌──────────────┐       ┌──────────────┐       ┌──────────────┐
│ · │ A │ B │ C│ ◄───► │ D │ E │ F │ G│ ◄───► │ H │ I │ · │ ·│
└──────────────┘       └──────────────┘       └──────────────┘
  head_block                  khối giữa              tail_block

Dãy logic: [A, B, C, D, E, F, G, H, I]
```

Trong mô hình đơn giản này, mỗi khối có mảng `values` cùng **hai chỉ số nửa mở**:

- `lo`: vị trí phần tử đầu trong khối.
- `hi`: vị trí ngay sau phần tử cuối trong khối.
- Các phần tử hợp lệ trong khối ở đoạn `values[lo:hi]`.
- `0 ≤ lo ≤ hi ≤ B`.

Chỉ **đầu và cuối của toàn deque** mới nhận thêm hoặc mất phần tử qua API thông thường. Không cần dời dữ liệu của những khối giữa khi mở rộng hai đầu.

### 7.1. Bất biến của chuỗi khối

1. Deque duy trì tham chiếu tới `first_block` và `last_block`.
2. Mỗi khối có `prev`/`next`, nối đúng chiều; khối đầu có `prev is None`, khối cuối có `next is None`.
3. Trong mỗi khối, phần tử hợp lệ nằm liên tiếp ở `[lo, hi)`.
4. Duyệt từ `first_block` qua `next` đến `last_block`, rồi qua các phần tử mỗi khối từ `lo` đến `hi - 1`, thu được đúng dãy logic và đúng `size` phần tử.
5. Các khối ở giữa không được rỗng. Khi một khối ở đầu hoặc cuối đã hết phần tử, nếu deque còn phần tử ở khối khác thì tháo khối rỗng khỏi chuỗi.
6. Khi deque rỗng, có thể giữ **một khối rỗng** để sẵn sàng thêm mới, hoặc không giữ khối nào và dùng sentinel/`None`; phải chọn một quy ước nhất quán.

**Lưu ý:** khối liên kết không giống danh sách liên kết từng phần tử. Mỗi khối chứa **nhiều** phần tử, nên giảm số lần cấp phát và số liên kết cần có so với mô hình mỗi phần tử một nút, đồng thời cải thiện tính cục bộ bên trong từng khối.

### 7.2. Thêm và lấy ở đầu trái

Giả sử `first_block` đang có `lo > 0`:

```text
APPENDLEFT(x):
    nếu first_block.lo == 0:
        tạo khối mới bên trái (lo = hi = B)
        nối khối mới vào đầu
    first_block.lo = first_block.lo - 1
    first_block.values[first_block.lo] = x
    size = size + 1
```

Nếu khối đầu đã chạm mép trái (`lo = 0`), ta **cấp phát khối mới** và nối về phía trước. Khối mới có `lo = hi = B`, sau đó giảm `lo` và ghi một phần tử ở vị trí `B - 1`. Khi lấy đầu, tăng `lo`; nếu khối đầu trở nên rỗng, tháo nó ra nếu còn khối phía sau.

### 7.3. Thêm và lấy ở đầu phải

Tương tự, nếu `last_block.hi < B`, ghi `x` vào `values[hi]` rồi tăng `hi`. Khi `hi == B`, tạo khối mới bên phải với `lo = hi = 0`.

`pop()` giảm `hi` và lấy phần tử ở vị trí đó; nếu khối cuối trở nên rỗng và còn khối phía trước, tháo khối rỗng. **Không phải dời toàn bộ dãy** từ một khối sang khối khác.

### 7.4. Trường hợp biên cần xử lý

- **Deque rỗng:** hai đầu trỏ về một khối rỗng hoặc cùng ở trạng thái rỗng được quy định; không được `pop`/`popleft`.
- **Deque có một phần tử:** xóa từ bất kỳ đầu nào phải đưa cấu trúc về trạng thái rỗng hợp lệ.
- **Một khối đầy ở một đầu:** thêm phần tử ở đầu đó có thể tạo khối mới, ngay cả khi một khối khác còn ô dư không nằm ở biên đang thao tác.
- **Vừa tháo một khối:** cập nhật đúng cả `prev` và `next` để không giữ chuỗi khối bị đứt hoặc tham chiếu thừa.
- **Giá trị `None` hợp lệ:** số phần tử được xác định bằng `lo`, `hi` và `size`, không phải bằng cách tìm ô có giá trị khác `None`.

## 8. Cài đặt minh họa deque theo khối bằng Python

Đoạn mã sau dùng danh sách liên kết đôi giữa các khối. Để dễ quan sát và kiểm thử, khi deque trở về rỗng, nó tạo lại **một khối rỗng đặt ở giữa**, để lần thêm tiếp theo có thể bắt đầu ở cả hai hướng.

```python
class _Block:
    __slots__ = ("values", "prev", "next", "lo", "hi")

    def __init__(self, block_size, lo, hi):
        self.values = [None] * block_size
        self.prev = None
        self.next = None
        self.lo = lo
        self.hi = hi


class BlockDeque:
    def __init__(self, block_size=8):
        if block_size < 2:
            raise ValueError("block_size phải ít nhất là 2")
        self._block_size = block_size
        self._size = 0
        self._reset_empty()

    def _reset_empty(self):
        middle = self._block_size // 2
        block = _Block(self._block_size, middle, middle)
        self._first = block
        self._last = block

    def __len__(self):
        return self._size

    def append(self, value):
        block = self._last
        if block.hi == self._block_size:
            new_block = _Block(self._block_size, 0, 0)
            block.next = new_block
            new_block.prev = block
            self._last = new_block
            block = new_block

        block.values[block.hi] = value
        block.hi += 1
        self._size += 1

    def appendleft(self, value):
        block = self._first
        if block.lo == 0:
            new_block = _Block(
                self._block_size,
                self._block_size,
                self._block_size,
            )
            new_block.next = block
            block.prev = new_block
            self._first = new_block
            block = new_block

        block.lo -= 1
        block.values[block.lo] = value
        self._size += 1

    def popleft(self):
        if self._size == 0:
            raise IndexError("popleft từ deque rỗng")

        block = self._first
        value = block.values[block.lo]
        block.values[block.lo] = None
        block.lo += 1
        self._size -= 1

        if self._size == 0:
            self._reset_empty()
        elif block.lo == block.hi:
            next_block = block.next
            next_block.prev = None
            block.next = None
            self._first = next_block

        return value

    def pop(self):
        if self._size == 0:
            raise IndexError("pop từ deque rỗng")

        block = self._last
        block.hi -= 1
        value = block.values[block.hi]
        block.values[block.hi] = None
        self._size -= 1

        if self._size == 0:
            self._reset_empty()
        elif block.lo == block.hi:
            prev_block = block.prev
            prev_block.next = None
            block.prev = None
            self._last = prev_block

        return value

    def __iter__(self):
        # Chỉ dùng khi không có thao tác sửa deque đồng thời.
        block = self._first
        while block is not None:
            for i in range(block.lo, block.hi):
                yield block.values[i]
            block = block.next


d = BlockDeque(block_size=4)
d.append("A")
d.append("B")
d.append("C")          # Có thể tạo khối mới bên phải
d.appendleft("X")
d.appendleft("Y")
d.appendleft("Z")      # Có thể tạo khối mới bên trái
print(list(d))         # ['Z', 'Y', 'X', 'A', 'B', 'C']

print(d.popleft())     # Z
print(d.pop())         # C
print(list(d))         # ['Y', 'X', 'A', 'B']
```

**Giới hạn của mô hình:** dữ liệu nằm trong các list Python và mỗi khối là đối tượng Python riêng, nên byte thực tế không tương đương một deque theo khối viết bằng C/C++. Cách cài này cũng chưa có tối ưu *pool* tái sử dụng khối, API chèn/xóa giữa deque, indexing hiệu quả hay bảo vệ truy cập đa luồng.

### 8.1. Vì sao thao tác hai đầu vẫn nhanh?

- Khi khối đầu/cuối còn chỗ, một thao tác chỉ sửa một vị trí và một chỉ số: `O(1)`.
- Khi cần khối mới, cấp phát một khối cố định `B` ô và nối bằng số lượng hữu hạn con trỏ. Với **`B` được chọn là hằng số**, mỗi lần thêm/lấy ở hai đầu có chi phí `O(1)` theo mô hình thao tác và allocator thông thường.
- Trong mô hình có kích thước khối `B` được xem là biến, việc **khởi tạo một khối mới `B` ô** có thể mất `O(B)`; điều đó không mâu thuẫn với tính hằng số khi `B` được cố định từ thiết kế.
- Không có bước **sao chép tất cả `n` phần tử** khi deque tăng thêm một khối. Đổi lại, nhiều khối gây thêm header, liên kết, cấp phát và một số ô chưa dùng ở hai đầu.

Một số thư viện thực tế dùng **bảng tham chiếu đến các khối** thay vì liên kết `prev`/`next` trực tiếp, nhằm tăng khả năng truy cập theo chỉ số. Cụm từ *segmented deque* bao gồm nhiều biến thể; thuật toán chính xác phụ thuộc thiết kế thư viện.

## 9. So sánh mảng vòng với các khối liên kết

Giả sử deque đang giữ `n` phần tử, sức chứa mảng vòng là `c ≥ n`, mỗi khối lưu tối đa `B` phần tử.

| Tiêu chí | Mảng vòng động | Các khối liên kết |
| --- | --- | --- |
| Bố trí dữ liệu | Một buffer liên tục về mặt vùng chứa | Nhiều buffer nhỏ nối với nhau |
| Thêm/lấy hai đầu | `O(1)` khi còn chỗ; thêm amortized `O(1)` | `O(1)` điển hình với `B` cố định, cấp phát khối khi cần |
| Mở rộng | Có thể sao chép `O(n)` phần tử sang buffer mới | Thường chỉ cấp phát và nối khối mới |
| Bộ nhớ dành sẵn | `c-n` ô trống, có thể đáng kể sau resize | Ô dư trong các khối và metadata liên kết |
| Bộ nhớ đỉnh khi tăng | Có thể giữ cả buffer cũ và mới | Thường chỉ cần thêm một khối, ngoài overhead allocator |
| Tính cục bộ cache | Thường tốt khi duyệt theo các đoạn vật lý | Tốt trong từng khối, kém liên tục giữa các khối |
| Truy cập theo chỉ số `i` | `O(1)` bằng modulo | Có thể `O(số khối phải đi qua)` nếu chỉ có liên kết khối |
| Vị trí phần tử khi tăng | Resize có thể di chuyển các ô chứa phần tử | Thêm khối mới không cần di chuyển các phần tử ở khối cũ |
| Số lần cấp phát | Thưa hơn với hệ số tăng capacity | Thường phát sinh khi vượt ranh giới khối |
| Độ phức tạp mã | Quản lý chỉ số vòng và resize | Quản lý liên kết khối, các đoạn `lo/hi` và vòng đời khối |

**Không có một người thắng tuyệt đối.** Mảng vòng dễ dự đoán vị trí và thường thuận lợi cho quét liên tục. Deque theo khối tránh đỉnh sao chép cả dãy khi mở rộng, nhưng cần quản lý nhiều khối và liên kết phức tạp hơn.

### 9.1. Ước lượng bộ nhớ theo mô hình đơn giản

Nếu mỗi ô phần tử chiếm `s` byte:

- **Mảng vòng:** `M ≈ c × s + metadata_container`.
- **Các khối liên kết:** `M ≈ K × (B × s + metadata_block) + metadata_container`, với `K` là số khối đang cấp phát.

Trong `metadata_block` có thể có `prev`, `next`, `lo`, `hi`, header cấp phát và căn chỉnh. Với mô hình liên kết mỗi phần tử riêng, mỗi phần tử lại cần ít nhất một hoặc hai liên kết, nên chi phí có thể cao hơn khi số phần tử rất lớn.

Không nên chỉ lấy `n × s` để so RAM: cần tính **capacity dự phòng**, các khối ít phần tử, overhead đối tượng, hiệu ứng allocator và bộ nhớ đỉnh. Trong Python, `list` còn chứa tham chiếu đến các đối tượng phần tử, không nhất thiết lưu trực tiếp giá trị trong cùng một khối.

### 9.2. Truy cập theo chỉ số trong deque khối

Với cấu trúc chỉ có `first_block/last_block` và liên kết khối, để truy cập phần tử thứ `i` có thể cần đi qua nhiều khối và tính tổng số phần tử đã gặp. Trong trường hợp xấu nhất, duyệt đến giữa deque vẫn tốn thời gian tuyến tính theo số khối hoặc số phần tử.

Một triển khai dùng **bảng chỉ mục khối** có thể xác định khối chứa phần tử theo chỉ số nhanh hơn, nhưng sẽ cần thêm metadata và cơ chế cập nhật bảng khi số khối thay đổi. **Không được suy ra deque nào cũng hỗ trợ `a[i]` trong `O(1)` chỉ vì các phần tử nằm trong từng mảng con.**

## 10. Dùng `collections.deque` của Python

Khi viết ứng dụng Python thông thường, nên dùng `collections.deque` thay vì tự xây deque chỉ để có hai thao tác đầu nhanh:

```python
from collections import deque

tasks = deque()
tasks.append("normal-1")
tasks.append("normal-2")
tasks.appendleft("urgent")

print(list(tasks))        # ['urgent', 'normal-1', 'normal-2']
print(tasks.popleft())    # urgent
print(tasks.pop())        # normal-2
print(list(tasks))        # ['normal-1']
```

Trong **CPython**, `collections.deque` sử dụng các khối liên kết ở cấp cài đặt, nhưng **kích thước khối, chiến lược tái sử dụng và chi tiết nội bộ không phải hợp đồng API cố định** cho mọi phiên bản hoặc mọi interpreter Python.

Những điểm nên nhớ:

- `append`, `appendleft`, `pop`, `popleft` được thiết kế để thao tác ở hai đầu nhanh, với chi phí `O(1)` điển hình.
- Truy cập theo chỉ số ở gần hai đầu thường thuận lợi, còn truy cập một phần tử **ở giữa** có thể tốn `O(n)`; nếu thường xuyên cần random access, `list` hoặc mảng là ứng viên tốt hơn.
- `deque(maxlen=k)` là deque **có giới hạn độ dài**: khi đã đầy, thêm vào một đầu có thể **tự động loại phần tử ở đầu đối diện**. Đây là ngữ nghĩa API khác với deque động không giới hạn.
- Một số thao tác đơn lẻ của `collections.deque` có bảo đảm thread-safety theo tài liệu, nhưng **chuỗi nhiều thao tác phụ thuộc nhau không tự trở thành giao dịch nguyên tử**. Không nên kết luận mọi quy trình concurrent đều an toàn chỉ vì dùng deque.

### 10.1. Dùng deque có độ dài tối đa

```python
from collections import deque

recent = deque(maxlen=3)
for item in ("A", "B", "C", "D"):
    recent.append(item)

print(list(recent))       # ['B', 'C', 'D']
recent.appendleft("X")
print(list(recent))       # ['X', 'B', 'C']
```

Điều này phù hợp cho **lưu tối đa `k` sự kiện gần nhất** mà không phải viết logic loại phần tử cũ bằng tay. Nhưng nếu mất dữ liệu cũ là không chấp nhận được, không nên chọn `maxlen` chỉ để giới hạn RAM mà chưa xác định chính sách xử lý khi đầy.

## 11. Ứng dụng deque trong thuật toán và hệ thống

### 11.1. Sliding window maximum: deque đơn điệu

Cho dãy `values` và độ dài cửa sổ `k`, ta cần giá trị **lớn nhất** trong từng đoạn liên tiếp dài `k`.

Nếu dùng vòng lặp tính `max` cho từng cửa sổ, thời gian có thể là `O(nk)`. Một **deque đơn điệu** lưu **chỉ số** ứng viên theo hai bất biến:

1. Chỉ số trong deque tăng dần từ trái sang phải, và mọi chỉ số đều thuộc cửa sổ hiện tại sau bước loại bỏ phần tử quá cũ.
2. Giá trị tại các chỉ số trong deque **giảm dần nghiêm ngặt** từ trái sang phải trong phiên bản dưới đây.

```python
from collections import deque

def window_max(values, k):
    n = len(values)
    if not 1 <= k <= n:
        raise ValueError("Cần 1 <= k <= len(values)")

    candidates = deque()  # Chỉ số, không phải giá trị.
    answer = []

    for i, value in enumerate(values):
        # Bỏ các ứng viên đã ra khỏi cửa sổ [i-k+1, i].
        while candidates and candidates[0] <= i - k:
            candidates.popleft()

        # Ứng viên ở đuôi không tốt hơn giá trị mới.
        while candidates and values[candidates[-1]] <= value:
            candidates.pop()

        candidates.append(i)

        if i >= k - 1:
            answer.append(values[candidates[0]])

    return answer


print(window_max([2, 1, 5, 3, 4, 6], 3))  # [5, 5, 5, 6]
```

**Vì sao đúng?** Chỉ số ở đầu luôn thuộc cửa sổ và có giá trị lớn nhất trong các ứng viên còn lại. Một chỉ số ở cuối có giá trị `≤ value` mới sẽ không bao giờ tốt hơn chỉ số mới trong các cửa sổ tương lai mà cả hai cùng tồn tại, nên có thể bỏ nó đi.

Mỗi chỉ số được **append tối đa một lần**, và bị lấy ra khỏi deque **tối đa một lần**, ở đầu hoặc cuối. Vì thế tổng thời gian là `O(n)` và bộ nhớ phụ `O(k)` trong trường hợp xấu nhất. Đây là lợi ích của deque: **đầu trái** loại phần tử quá cũ, **đầu phải** loại phần tử ứng viên kém.

### 11.2. BFS và 0–1 BFS

**BFS** của đồ thị không trọng số dùng queue FIFO. Deque cũng thực hiện đúng queue khi chỉ dùng `append` và `popleft`.

Với **0–1 BFS** trên đồ thị mà mọi cạnh có trọng số **0 hoặc 1**, có thể dùng deque để ưu tiên những đỉnh được cải thiện khoảng cách qua cạnh trọng số 0 bằng `appendleft`, còn cạnh trọng số 1 bằng `append`:

```python
from collections import deque

def zero_one_bfs(graph, source):
    # graph[u] = [(v, weight)], weight chỉ có 0 hoặc 1.
    n = len(graph)
    if not 0 <= source < n:
        raise IndexError("Đỉnh nguồn không hợp lệ")

    inf = float("inf")
    dist = [inf] * n
    dist[source] = 0
    dq = deque([source])

    while dq:
        u = dq.popleft()
        for v, weight in graph[u]:
            if weight not in (0, 1):
                raise ValueError("0-1 BFS chỉ hỗ trợ trọng số 0 hoặc 1")
            new_dist = dist[u] + weight
            if new_dist < dist[v]:
                dist[v] = new_dist
                if weight == 0:
                    dq.appendleft(v)
                else:
                    dq.append(v)

    return dist


graph = [
    [(1, 0), (2, 1)],
    [(2, 0), (3, 1)],
    [(3, 1)],
    [],
]
print(zero_one_bfs(graph, 0))    # [0, 0, 0, 1]
```

Trong phiên bản đơn giản này, một đỉnh có thể xuất hiện nhiều lần trong deque khi khoảng cách cải thiện. Với điều kiện trọng số 0/1 và thao tác deque phù hợp, thuật toán 0–1 BFS có thể đạt `O(V+E)` thời gian trên danh sách kề; các hiện thực cần duy trì bất biến khoảng cách và kiểm soát dữ liệu đầu vào hợp lệ. **Không sử dụng 0–1 BFS cho trọng số bất kỳ**; với trọng số không âm tổng quát, thuật toán Dijkstra dùng priority queue thường phù hợp hơn.

### 11.3. Các trường hợp khác

- **Lịch sử sự kiện gần đây:** deque giới hạn `maxlen` có thể tự loại các sự kiện cũ nhất.
- **Hàng công việc hai đầu:** tác vụ thông thường thêm bên phải, tác vụ ưu tiên tức thời thêm bên trái, nếu chính sách nghiệp vụ chấp nhận.
- **Tìm kiếm hai đầu:** một số thuật toán có thể thêm/lấy ở cả hai phía để quản lý biên tìm kiếm.
- **Undo/redo có thứ tự đặc biệt:** deque hữu ích nếu cần thao tác hai biên, nhưng với undo đơn giản một stack thường đủ và dễ giữ bất biến hơn.

Việc deque hỗ trợ cả hai đầu không có nghĩa mọi bài toán cần deque. Chọn theo **mẫu truy cập chủ đạo**, không phải chỉ vì API có nhiều thao tác hơn.

## 12. Lỗi thường gặp và cách phòng tránh

### Lỗi 1 — Nhầm `tail_slot` với phần tử cuối

Trong mảng vòng, `(head+size) mod capacity` là ô **dành cho lần append tiếp theo** khi chưa đầy. Phần tử cuối thực tế nằm ở `(head+size-1) mod capacity`. Dùng sai công thức có thể đọc một ô trống hoặc ghi đè phần tử.

### Lỗi 2 — Không phân biệt rỗng và đầy

Nếu chỉ có `head` và `tail` mà không lưu `size` hoặc không dành một ô đặc biệt, hai trạng thái có thể cùng cho `head == tail`. Cần chọn **một bất biến rõ ràng** để phân biệt.

### Lỗi 3 — Sao chép buffer vật lý thay vì dãy logic khi resize

Khi `head != 0`, dãy logic có thể nằm ở hai đoạn vật lý. Phải chép theo thứ tự `(head+i) mod capacity` rồi đặt `head=0`.

### Lỗi 4 — Không xử lý deque rỗng

`pop` và `popleft` trên deque rỗng cần lỗi hoặc kết quả thất bại rõ ràng. Không được đọc một ô buffer cũ và coi đó là phần tử hợp lệ.

### Lỗi 5 — Dùng `None` làm tiêu chí ô hợp lệ

`None` có thể là dữ liệu thực. **`size` và chỉ số** mới quyết định phần tử thuộc deque. Xóa tham chiếu `None` sau khi lấy ra chỉ là bước dọn vùng chứa của ví dụ Python.

### Lỗi 6 — Tháo khối mà không nối hai chiều

Với deque khối, nếu khối đầu rỗng và bị bỏ, phải đặt `next_block.prev = None`; nếu khối cuối rỗng, phải đặt `prev_block.next = None`. Quên một chiều có thể làm giữ khối cũ hoặc phá bất biến.

### Lỗi 7 — Quên khôi phục trạng thái rỗng hợp lệ

Sau khi lấy phần tử cuối cùng, `first_block` và `last_block` phải tuân theo cùng một quy ước, chẳng hạn cùng trỏ đến một khối rỗng ở giữa. Không được để một đầu trỏ khối đã giải phóng, đầu kia trỏ sang khối khác.

### Lỗi 8 — Cho rằng deque nào cũng hỗ trợ truy cập giữa nhanh

Deque khối chỉ liên kết khối không có bảng chỉ mục có thể phải đi qua nhiều khối để tới phần tử ở giữa. Đừng suy từ `O(1)` ở **hai đầu** thành `O(1)` cho **mọi chỉ số**.

### Lỗi 9 — Lẫn lộn chi phí thời gian với bộ nhớ đỉnh

Mảng vòng dùng `O(c)` vùng chứa, nhưng trong lúc resize có thể cần đồng thời cả buffer cũ và mới. Deque khối không cần một bản sao toàn dãy khi mở rộng, nhưng có thể dùng nhiều header/khối nhỏ, gây overhead bộ nhớ.

### Lỗi 10 — Nhầm deque với cấu trúc thread-safe hoặc lock-free

Một deque bất kỳ **không tự an toàn khi nhiều luồng cập nhật đồng thời**. Cần đọc hợp đồng API của thư viện hoặc thiết kế đồng bộ hóa phù hợp; không dùng tính chất L/R để suy ra hành vi concurrent.

## 13. Kiểm thử bất biến hai cách cài đặt

### 13.1. Bộ kiểm thử thao tác căn bản

Với cả hai biểu diễn, kiểm tra:

1. Khởi tạo rỗng: `len(d) == 0`, cả `pop` và `popleft` phải xử lý rỗng.
2. Thêm một phần tử từ trái và từ phải; lấy ra từ cả hai đầu.
3. Nhiều lần `appendleft` làm head quay qua ô `0` trong mảng vòng.
4. Nhiều lần `popleft` rồi `append` để tái sử dụng các ô vật lý đã giải phóng.
5. Thêm khi mảng vòng đầy: resize phải giữ **đúng thứ tự logic**.
6. Vượt ranh giới khối trái/phải: cấp khối mới, tháo khối rỗng và cập nhật liên kết hai chiều.
7. Thêm/xóa xen kẽ cho đến rỗng rồi thêm lại.
8. Chèn phần tử có giá trị `None` và các phần tử trùng nhau; không nhầm với ô trống.

### 13.2. Kiểm tra kết quả với một mô hình tham chiếu

Khi phát triển một deque tự cài, một cách kiểm thử tốt là dùng **list đơn giản làm mô hình đúng** và thực hiện cùng chuỗi thao tác. Việc `list.insert(0, ...)` có thể chậm không quan trọng trong bài kiểm thử nhỏ; nó giúp so sánh kết quả logic sau mỗi bước.

```python
def assert_deque_matches(d, expected):
    assert list(d) == expected
    assert len(d) == len(expected)


for deque_type in (CircularDeque, BlockDeque):
    d = deque_type()
    expected = []

    for x in (1, 2, 3, 4, 5, 6):
        d.append(x)
        expected.append(x)
        assert_deque_matches(d, expected)

    for x in (-1, -2, -3):
        d.appendleft(x)
        expected.insert(0, x)
        assert_deque_matches(d, expected)

    while expected:
        if len(expected) % 2:
            assert d.popleft() == expected.pop(0)
        else:
            assert d.pop() == expected.pop()
        assert_deque_matches(d, expected)

    d.append(None)
    assert_deque_matches(d, [None])
    assert d.pop() is None
    assert_deque_matches(d, [])
```

Đoạn kiểm thử này giả định cả hai lớp ở các phần trước **đã được định nghĩa trong cùng chương trình**. Nó chỉ là kiểm tra minh họa; mã sản xuất nên có thêm kiểm thử ngẫu nhiên có hạt giống tái lập, tình huống lỗi cấp phát, stress test và chính sách sửa trong lúc duyệt nếu có hỗ trợ.

### 13.3. Các lỗi cần phát hiện bằng bất biến

Đối với **CircularDeque**, sau mỗi thao tác phải có:

\[
0 \le size \le capacity,\qquad 0\le head < capacity.
\]

Với mỗi `i` hợp lệ, `buffer[(head+i) mod capacity]` bằng đúng phần tử logic thứ `i`.

Đối với **BlockDeque**, đi từ khối đầu qua `next` phải đến khối cuối, không lặp khối; các liên kết `prev/next` đối xứng, và tổng `hi-lo` trên các khối bằng `size`. Không được còn khối rỗng ở giữa khi `size > 0`.

Hàm kiểm tra toàn bộ các bất biến có thể tốn `O(n)` hoặc `O(K)` theo số khối, nên thích hợp chạy trong chế độ debug/kiểm thử, không nhất thiết sau từng thao tác trên đường thực thi tối ưu.

## 14. Quy trình chọn biểu diễn cho bài toán

1. **Chốt yêu cầu thao tác:** chỉ FIFO, chỉ LIFO, cả hai đầu, hay thực sự cần truy cập theo chỉ số hoặc ưu tiên?
2. **Xem dung lượng và mức dao động:** `n` gần như cố định hay tăng/giảm mạnh? Có giới hạn cứng hay cho phép mở rộng?
3. **Đánh giá bộ nhớ đỉnh:** resize mảng vòng có thể cần đồng thời hai buffer; deque khối cần thêm metadata và cấp phát nhiều khối.
4. **Đánh giá tính cục bộ:** quét nhiều phần tử liên tiếp thường hưởng lợi từ buffer liên tục; deque khối giữ locality trong từng khối.
5. **Xác định độ phức tạp được chấp nhận:** các thao tác hai đầu thường `O(1)` hoặc amortized `O(1)`, nhưng truy cập giữa và thao tác resize có chi phí khác.
6. **Kiểm soát bất biến:** mảng vòng cần modulo và phân biệt đầy/rỗng; deque khối cần liên kết hai chiều và vùng hợp lệ của từng khối.
7. **Ưu tiên thư viện chuẩn nếu phù hợp:** trong Python dùng `collections.deque`; chỉ tự cài khi cần học thuật hoặc có yêu cầu đặc biệt đã được đo.

**Kết luận lựa chọn:** dùng **mảng vòng** khi muốn thiết kế gọn, dữ liệu có tính cục bộ cao, truy cập vị trí logic thuận tiện và chấp nhận resize; dùng **các khối liên kết** khi cần mở rộng hai đầu mà không di chuyển toàn bộ phần tử, chấp nhận chi phí khối và quản lý liên kết; dùng **cấu trúc khác** nếu bài toán yêu cầu ưu tiên, tra cứu khóa hoặc thay đổi phần tử ở giữa thường xuyên.

## 15. Bài tập tự kiểm tra

**Bài 1 — Ánh xạ chỉ số.** Một mảng vòng có `capacity = 7`, `head = 5`, `size = 4` và các phần tử logic `[A, B, C, D]`. Xác định chỉ số vật lý của từng phần tử, ô sẽ ghi khi `append(E)` và `head` sau `appendleft(X)` (giả sử vẫn còn chỗ theo từng thao tác độc lập).

**Bài 2 — Phân biệt đầy và rỗng.** Vì sao chỉ so sánh `head == tail_slot` là không đủ khi cả hai chỉ số được tính modulo `capacity`? Nêu hai cách khác nhau để phân biệt hai trạng thái.

**Bài 3 — Resize giữ đúng thứ tự.** Buffer có `capacity = 4` và nội dung vật lý `[C, D, A, B]`, với `head = 2`, `size = 4`. Vẽ buffer mới có capacity 8 sau khi chuẩn hóa; giải thích vì sao chép thẳng `buffer[0:4]` là sai.

**Bài 4 — Theo dấu khối.** Trong deque khối `B = 4`, khối đầu có `lo = 0` và khối cuối có `hi = 4`. Khi lần lượt `appendleft(X)` và `append(Y)`, cấu trúc phải tạo những khối nào? Các chỉ số `lo/hi` ban đầu của khối mới là gì?

**Bài 5 — Bất biến rỗng.** Với mô hình `BlockDeque` trong bài, cần làm gì khi `pop()` xóa phần tử cuối cùng? Vì sao không thể chỉ giảm `size` mà bỏ qua các tham chiếu khối?

**Bài 6 — Phân tích độ phức tạp.** So sánh `list.pop(0)`, `CircularDeque.popleft()` và `BlockDeque.popleft()` về thời gian, cấp phát và tính cục bộ bộ nhớ. Nêu rõ giả định `B` là hằng số.

**Bài 7 — Sliding window.** Với `values = [2, 1, 5, 3, 4, 6]` và `k = 3`, viết các giá trị lớn nhất của từng cửa sổ và giải thích vì sao mỗi chỉ số chỉ bị thêm và xóa khỏi deque tối đa một lần.

**Bài 8 — Chọn cấu trúc.** Một hệ thống cần xử lý tác vụ FIFO, một hệ thống cần tự động chọn tác vụ có độ ưu tiên cao nhất, và một hệ thống có tác vụ khẩn được đưa trực tiếp vào đầu. Chọn queue, heap/priority queue hoặc deque cho từng trường hợp và nêu bất biến thứ tự cần giữ.

**Bài 9 — Đánh đổi bộ nhớ.** Với `n = 100.000` phần tử, mảng vòng có `capacity = 131.072` ô, mỗi ô 8 byte. Hãy tính byte của vùng chứa và số ô dự phòng. Với deque khối `B = 64`, hãy liệt kê các thành phần bộ nhớ cần tính trước khi kết luận phương án nào ít RAM hơn.

### Gợi ý đáp án chọn lọc

- **Bài 1:** `A, B, C, D` lần lượt ở ô `5, 6, 0, 1`. `append(E)` vào ô `2`; `appendleft(X)` trên trạng thái ban đầu làm `head = 4`. Đây là **hai thao tác độc lập từ trạng thái đầu**, không phải cùng một chuỗi.
- **Bài 2:** dùng `size` trong `[0, capacity]`, hoặc cố ý để trống một ô và xác định đầy khi vị trí kế tiếp của đuôi trùng đầu.
- **Bài 3:** mảng mới có `[A, B, C, D, ·, ·, ·, ·]`, `head = 0`, `size = 4`.
- **Bài 7:** kết quả `[5, 5, 5, 6]`; chỉ số bị loại vì hết hạn hoặc vì có giá trị mới tốt hơn nên không quay lại deque.
- **Bài 9:** `131.072 × 8 = 1.048.576` byte vùng chứa, `31.072` ô dự phòng; với các khối phải tính số khối, ô trống từng khối, con trỏ `prev/next`, `lo/hi`, header và cấp phát.

## 16. Ghi nhớ

**Deque** hỗ trợ thêm và lấy ở **cả hai đầu**. **Mảng vòng** giữ `head`, `size`, `capacity` và ánh xạ phần tử logic `i` tới `(head+i) mod capacity`, nhờ đó thao tác hai đầu không cần dời dãy; khi đầy, resize có thể sao chép `O(n)` phần tử nhưng việc thêm vẫn `O(1)` amortized với chính sách tăng hợp lý. **Deque bằng các khối liên kết** lưu nhiều phần tử trong mỗi khối, nối khối ở hai đầu để tránh sao chép toàn dãy khi mở rộng; đổi lại phải quản lý liên kết, vùng ô hợp lệ và overhead cấp phát. Chọn theo **bất biến, mẫu thao tác, bộ nhớ đỉnh, khả năng truy cập và độ phức tạp triển khai**, không chỉ nhìn tên cấu trúc.
