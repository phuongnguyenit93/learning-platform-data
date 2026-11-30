# Mở rộng hàng đợi vòng và sắp xếp lại phần tử khi sao chép

Hàng đợi (*queue*) là cấu trúc dữ liệu tuân theo nguyên tắc **vào trước, ra trước** (*First In, First Out — FIFO*). Khi được lưu trong một **mảng vòng** (*circular array* hoặc *ring buffer*), các phần tử hợp lệ có thể nằm thành **hai đoạn ở hai đầu bộ đệm vật lý**, dù về mặt logic chúng vẫn tạo thành một dãy liên tục. Điều này giúp thêm ở cuối và lấy ở đầu mà không phải dịch tất cả phần tử sau mỗi lần lấy.

Vấn đề xuất hiện khi bộ đệm **đầy và cần tăng dung lượng**: nếu chỉ sao chép các ô theo thứ tự địa chỉ vật lý, chúng ta có thể làm sai thứ tự FIFO. Bài học thuộc chương **Hàng đợi và deque**, tập trung vào cách **tăng kích thước bộ đệm, sao chép theo thứ tự logic, chuẩn hóa chỉ số đầu và cập nhật bất biến**. Đây là một ví dụ điển hình cho việc kết hợp biểu diễn mảng, chi phí bộ nhớ, độ phức tạp khấu hao và tính đúng đắn của cấu trúc dữ liệu.

Sau bài này, bạn có thể:

1. Phân biệt **thứ tự logic của queue** với **thứ tự các ô trong mảng vòng**.
2. Tính chỉ số vật lý bằng `head`, `size` và `capacity`; xử lý cả trường hợp bộ đệm quấn vòng.
3. Viết thuật toán mở rộng mà không làm mất hoặc đảo thứ tự phần tử; giải thích vì sao sau sao chép có thể đặt `head = 0`.
4. Cài đặt queue động bằng Python hoặc C, với quy trình xử lý lỗi cấp phát và tràn kích thước.
5. Mở rộng ý tưởng sang deque, đánh giá chi phí `O(n)` khi tăng dung lượng và `O(1)` khấu hao khi thêm cuối.

## 1. Queue, deque và nhu cầu dùng bộ đệm vòng

Một queue chỉ cho phép thêm ở **đuôi** và lấy khỏi **đầu**:

~~~text
enqueue(A), enqueue(B), enqueue(C)

front                          back
  │                              │
  ▼                              ▼
[ A ]  →  [ B ]  →  [ C ]

dequeue() trả A; phần tử kế tiếp được lấy là B.
~~~

**Deque** (*double-ended queue*) mở rộng giao diện: thêm và lấy ở **cả hai đầu**. Dù dùng một đầu hay hai đầu, điều cần bảo toàn là thứ tự logic của các phần tử còn lại.

| Phép toán | Queue FIFO | Deque |
| --- | --- | --- |
| Thêm cuối | `enqueue(x)` | `push_back(x)` |
| Lấy đầu | `dequeue()` | `pop_front()` |
| Thêm đầu | Không thuộc API queue FIFO thông thường | `push_front(x)` |
| Lấy cuối | Không thuộc API queue FIFO thông thường | `pop_back()` |
| Xem đầu/cuối | `front()` và có thể `back()` | `front()`, `back()` |

Nếu lưu queue trong mảng thường với đầu tại chỉ số 0, sau mỗi lần `dequeue` ta có thể phải dịch tất cả phần tử còn lại sang trái. Khi đó một lần lấy đầu có thể tốn **`O(n)`**. Mảng vòng tránh dịch bằng cách **di chuyển chỉ số đầu** thay vì di chuyển dữ liệu.

~~~text
Mảng tuyến tính, cách làm không hiệu quả:
[ A ][ B ][ C ][ D ]  -- lấy A và dịch --> [ B ][ C ][ D ][ -- ]

Mảng vòng, cách làm:
[ A ][ B ][ C ][ D ][ -- ]
  ^
 head=0

dequeue() trả A, head tăng thành 1:
[ -- ][ B ][ C ][ D ][ -- ]
        ^
       head=1

Không cần sao chép B, C, D.
~~~

## 2. Biểu diễn và các bất biến cần giữ

Ta chọn một biểu diễn mảng vòng gồm ba trường:

- **`buffer`:** một mảng có `capacity` ô liên tiếp trong bộ nhớ.
- **`head`:** chỉ số vật lý của phần tử đầu, khi `size > 0`.
- **`size`:** số phần tử logic đang lưu.

**`capacity`** có thể được lưu riêng hoặc lấy từ độ dài `buffer`. Để thuận tiện cho giải thích và mở rộng động, ta dùng cả bốn tên `buffer, head, size, capacity`.

Các bất biến:

\[
0\le size\le capacity.
\]

Với `capacity > 0`, luôn có `0 \le head < capacity`. Khi `capacity = 0`, ta quy ước `size = head = 0` và **không thực hiện phép modulo 0**.

Khi `size > 0`, phần tử logic thứ `i`, với `0 ≤ i < size`, nằm tại:

\[
\boxed{\operatorname{physical}(i)=(head+i)\bmod capacity}
\]

Số nguyên `i` biểu diễn vị trí **từ đầu queue**, chứ không phải địa chỉ vật lý. Công thức này được dùng để đọc, duyệt và **sao chép đúng thứ tự**.

**Vị trí để thêm cuối** khi còn chỗ là:

\[
\operatorname{tail\_slot}=(head+size)\bmod capacity.
\]

Đây là ô trống tiếp theo khi `size < capacity`, không nhất thiết là vị trí của phần tử cuối hiện tại. Khi `size > 0`, **vị trí phần tử cuối hiện tại** là `(head + size - 1) mod capacity`. Nếu triển khai lưu thêm `tail`, phải định nghĩa rõ nó là chỉ số **phần tử cuối** hay **ô sẽ ghi tiếp**; hai quy ước khác nhau.

### Rỗng, đầy và số phần tử

- **Rỗng:** `size = 0`. Không được gọi `front` hoặc `dequeue` mà không xử lý underflow.
- **Đầy:** `size = capacity`. Khi capacity khác 0, `tail_slot` tính theo công thức có thể trùng `head` dù queue không rỗng.
- **Đang chứa dữ liệu:** chính xác `size` ô, bắt đầu từ `head` theo thứ tự vòng, là phần tử logic.

Lưu `size` giúp **phân biệt rỗng với đầy**. Một biến thể khác dành riêng một ô trống để phân biệt trạng thái qua chỉ số head/tail; khi đó sức chứa logic bằng `capacity - 1`, không phải capacity. Hai cách hợp lệ nhưng không được trộn lẫn. Bài này sử dụng **size rõ ràng, dùng được tất cả capacity ô**.

### Vì sao không được suy luận từ dấu trống trong buffer?

Giá trị `None`, `null` hoặc 0 có thể là dữ liệu hợp lệ. Cũng có trường hợp một ô đã dequeue vẫn chứa bit cũ. Vì vậy, **size và head**, chứ không phải nội dung byte ở một ô, xác định ô nào thuộc queue logic.

## 3. Khi dữ liệu quấn vòng: hai thứ tự khác nhau

Xét bộ đệm `capacity = 5`. Đầu tiên ta thêm A, B, C, D, E, rồi lấy lần lượt A, B, C, sau đó thêm F, G, H:

| Bước | Dữ liệu logic từ đầu đến cuối | `head` | `size` | Bộ đệm vật lý (chỉ số 0 đến 4) |
| --- | --- | ---: | ---: | --- |
| Sau enqueue A–E | A, B, C, D, E | 0 | 5 | [A, B, C, D, E] |
| Sau dequeue A, B, C | D, E | 3 | 2 | [—, —, —, D, E] |
| Sau enqueue F | D, E, F | 3 | 3 | [F, —, —, D, E] |
| Sau enqueue G | D, E, F, G | 3 | 4 | [F, G, —, D, E] |
| Sau enqueue H | D, E, F, G, H | 3 | 5 | [F, G, H, D, E] |

Trạng thái cuối:

~~~text
Chỉ số vật lý:    0     1     2     3     4
                 ┌─────┬─────┬─────┬─────┬─────┐
buffer:          │  F  │  G  │  H  │  D  │  E  │
                 └─────┴─────┴─────┴─────┴─────┘
                                   ▲
                                  head=3

Thứ tự logic:      D  →  E  →  F  →  G  →  H
Chỉ số vật lý:     3     4     0     1     2

size=5, capacity=5: buffer đã đầy.
~~~

Về mặt logic, phần tử đầu là D, không phải F. Đọc thẳng `buffer[0], buffer[1], ...` sẽ cho **F, G, H, D, E**, sai thứ tự FIFO.

**Bài toán mở rộng:** Khi thêm I, ta cần tạo buffer lớn hơn, đồng thời đảm bảo:

1. D vẫn là phần tử đầu, E thứ hai, tiếp theo F, G, H.
2. I được thêm **sau H**, không xen vào trước D.
3. Không có phần tử nào bị mất hoặc lặp.
4. Metadata mới phản ánh chính xác layout mới.

## 4. Cách mở rộng đúng: sao chép theo thứ tự logic

Giải pháp dễ chứng minh nhất là **tạo một bộ đệm mới đủ lớn, chép phần tử theo thứ tự queue rồi chuẩn hóa head về 0**.

Thuật toán:

~~~text
grow(minimum):
    bảo đảm minimum > capacity hoặc đã có lý do tăng
    tính new_capacity >= minimum và new_capacity > capacity
    cấp phát new_buffer có new_capacity ô
    nếu cấp phát lỗi: giữ nguyên buffer/head/size/capacity, báo thất bại

    for i = 0 .. size-1:
        old_index = (head + i) mod capacity
        new_buffer[i] = buffer[old_index]

    buffer = new_buffer
    capacity = new_capacity
    head = 0
    // size giữ nguyên
~~~

Đây là mã giả; khi `size = 0`, vòng lặp không chạy, nên không cần tính `mod capacity` cho buffer cũ có capacity bằng 0. Việc thay buffer cần kèm quản lý bộ nhớ đúng ngôn ngữ: giải phóng buffer cũ sau khi chuyển thành công và tránh dùng tham chiếu cũ.

Áp dụng cho ví dụ `head = 3, size = 5, capacity = 5`, mở rộng lên 10 ô:

~~~text
buffer cũ:      [ F ][ G ][ H ][ D ][ E ]
chỉ số cũ:        0     1     2     3     4

Sao chép:
  new[0] = old[(3+0)%5] = old[3] = D
  new[1] = old[(3+1)%5] = old[4] = E
  new[2] = old[(3+2)%5] = old[0] = F
  new[3] = old[(3+3)%5] = old[1] = G
  new[4] = old[(3+4)%5] = old[2] = H

buffer mới:
  [ D ][ E ][ F ][ G ][ H ][ -- ][ -- ][ -- ][ -- ][ -- ]

head=0, size=5, capacity=10
~~~

Bây giờ `enqueue(I)` ghi I vào ô `(0+5)%10 = 5`:

~~~text
Sau enqueue(I):
  [ D ][ E ][ F ][ G ][ H ][ I ][ -- ][ -- ][ -- ][ -- ]
head=0, size=6, capacity=10
Thứ tự logic D → E → F → G → H → I được giữ nguyên.
~~~

**Vì sao đặt head = 0 là hợp lệ?** Vì ta đã định nghĩa `new_buffer[i]` đúng bằng **phần tử logic thứ i của queue cũ**. Sau đó, công thức mới `physical(i) = (0+i) mod new_capacity = i` đúng với toàn bộ i trong vùng `[0,size)`. Không bắt buộc mọi cách mở rộng đều phải đưa head về 0, nhưng **chuẩn hóa** làm bước tiếp theo dễ hiểu và kiểm thử.

### Chứng minh ngắn về tính đúng đắn

Giả sử trước mở rộng các phần tử logic là `Q[0], ..., Q[size-1]` và bất biến chỉ số vòng đúng. Ở lần lặp i, ta lấy từ `buffer[(head+i) mod capacity]`, chính là `Q[i]`, rồi ghi vào `new_buffer[i]`. Vì mỗi i trong `[0,size)` được sao chép đúng một lần theo thứ tự tăng dần, mảng mới chứa chính xác `Q[0], ..., Q[size-1]`. Đặt `head = 0` và giữ nguyên `size` làm cho bất biến truy cập đúng sau mở rộng; FIFO được bảo toàn.

### Những việc không được làm

**Sai:** sao chép nguyên các ô vật lý `old[0..capacity-1]` sang đầu buffer mới, đặt `head = 0`, rồi tiếp tục enqueue. Trong ví dụ, queue sẽ bắt đầu bằng F thay vì D.

**Cũng có thể sai:** chỉ dùng `realloc` để làm buffer lớn hơn rồi giữ nguyên `head` và các ô cũ. Với cấu trúc đã quấn vòng, công thức modulo **capacity mới** thay đổi vị trí tương ứng của các phần tử ở đoạn đầu mảng. Dữ liệu cũ không tự chuyển đến những vị trí mới phù hợp.

**Sai metadata:** sau khi chép dữ liệu liên tiếp vào buffer mới, đặt `head = 0` nhưng quên cập nhật `capacity`, hoặc lưu `tail` theo quy ước cũ. Nếu có trường `tail_slot` riêng, nó phải được đồng bộ về `size mod new_capacity` (hoặc vị trí tương ứng theo quy ước đã chọn).

## 5. Tối ưu sao chép bằng hai đoạn liên tiếp

Thuật toán vòng lặp theo chỉ số logic dễ hiểu và áp dụng cho mọi kiểu phần tử. Với dữ liệu đơn giản được lưu liên tiếp, ta cũng có thể nhận diện tối đa **hai đoạn vật lý** cần chép:

~~~text
Thứ tự vật lý (capacity=5, head=3, size=5):

    [ F ][ G ][ H ][ D ][ E ]
    └── đoạn 2 ─┘ └─ đoạn 1 ┘

Thứ tự logic:
    [ D ][ E ] + [ F ][ G ][ H ]

buffer mới:
    [ D ][ E ][ F ][ G ][ H ][ -- ] ...
~~~

Gọi:

\[
\begin{aligned}
first &= \min(size, capacity-head),\\
second &= size-first.
\end{aligned}
\]

Với `size > 0`, `capacity > 0` và `0 ≤ head < capacity`:

1. Sao chép `first` phần tử từ `buffer[head..head+first)` tới `new_buffer[0..first)`.
2. Sao chép `second` phần tử từ `buffer[0..second)` tới `new_buffer[first..size)`.
3. Đặt `head = 0`, giữ `size`, cập nhật `buffer` và `capacity`.

Ví dụ ở trên có `first = min(5, 5-3) = 2` và `second = 5-2 = 3`. Hai phép sao chép tạo dãy D, E, F, G, H.

**Khi chưa quấn vòng:** ví dụ `head = 1, size = 2, capacity = 5`, ta có `first=2` và `second=0`. Chỉ cần một đoạn chép; không bắt buộc phải có hai đoạn.

**Khi size = 0:** không cần chép phần tử nào; có thể chuẩn hóa head về 0. Khi capacity cũ bằng 0, thuật toán cũng không được tính `capacity-head` rồi lấy con trỏ từ buffer null để sao chép.

**Lưu ý với đối tượng không thể chép thô:** hai lệnh `memcpy` chỉ phù hợp với vùng lưu những giá trị mà sao chép byte được cho phép, chẳng hạn mảng `int` trong C. Trong C++ hoặc khi mỗi phần tử quản lý tài nguyên riêng, phải dùng phép copy/move/construct thích hợp, xử lý ngoại lệ và destructor, không sao chép bit tùy tiện.

## 6. Enqueue và dequeue sau khi hỗ trợ mở rộng

Với biểu diễn lưu `head` và `size`, thuật toán queue động có thể viết:

~~~text
enqueue(x):
    if size == capacity:
        grow(size + 1)  // có thể thất bại
    index = (head + size) mod capacity
    buffer[index] = x
    size = size + 1

dequeue():
    if size == 0: báo lỗi rỗng
    x = buffer[head]
    bỏ tham chiếu dữ liệu ở ô head nếu cần
    head = (head + 1) mod capacity
    size = size - 1
    nếu size == 0: có thể đặt head = 0
    trả x
~~~

**Điểm thiết kế quan trọng:** nên thực hiện `grow` **trước khi** tính ô để ghi và trước khi tăng `size`. Nếu hết bộ nhớ, queue cũ giữ nguyên trạng thái. Với `capacity = 0`, lần enqueue đầu tiên phải cấp ít nhất một ô trước phép modulo.

Trong thực hành với kiểu số nguyên máy có giới hạn, phép cộng `head + size` có thể tràn trước khi lấy modulo nếu capacity rất lớn. Một cách tính chỉ số không cần cộng vượt ngưỡng là:

~~~text
physical(head, offset, capacity):
    // 0 <= head < capacity; 0 <= offset < capacity
    until_end = capacity - head
    if offset < until_end:
        return head + offset
    return offset - until_end
~~~

Khi dùng cách trên cho **enqueue**, phải bảo đảm `size < capacity` sau khi mở rộng (nên offset = size < capacity). Khi tính vị trí của phần tử hợp lệ thì offset i luôn nhỏ hơn size ≤ capacity. Cách viết này hữu ích khi cài bằng `size_t` ở C, tránh giả định mọi phép cộng chỉ số đều có thể biểu diễn được.

### Có thể tránh di chuyển dữ liệu lúc dequeue

Một lần lấy đầu thông thường chỉ cập nhật `head`, `size` và giải phóng/loại bỏ tham chiếu ở ô đã lấy nếu cần. Không có yêu cầu dịch các phần tử khác về chỉ số 0. Đó là lý do mảng vòng có `dequeue` **O(1)**.

Nếu queue dùng `buffer` chứa tham chiếu tới đối tượng (ví dụ `list` của Python), nên đặt ô đã lấy thành `None` hoặc một dấu nội bộ khác để không vô tình giữ đối tượng sống. Việc trả dữ liệu `None` hợp lệ cho người dùng không phải vấn đề nếu **size** và ngoại lệ rỗng được dùng để phân biệt trạng thái.

## 7. Cài đặt queue vòng tự mở rộng bằng Python

Đoạn mã dưới đây chủ động quản lý buffer để quan sát cơ chế mở rộng; `collections.deque` của Python có thể được dùng trong ứng dụng thực tế khi chỉ cần API queue/deque mà không cần tự triển khai.

~~~python
class RingQueue:
    def __init__(self, initial_capacity=0):
        if initial_capacity < 0:
            raise ValueError("capacity phải không âm")
        self._buffer = [None] * initial_capacity
        self._capacity = initial_capacity
        self._head = 0
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self._size == 0

    def _grow_to_fit(self, required):
        if required <= self._capacity:
            return

        new_capacity = max(1, self._capacity)
        while new_capacity < required:
            new_capacity *= 2

        new_buffer = [None] * new_capacity
        # Không được sao chép self._buffer[0:self._size]!
        for i in range(self._size):
            old_index = (self._head + i) % self._capacity
            new_buffer[i] = self._buffer[old_index]

        # Chỉ công bố trạng thái mới sau khi đã chuẩn bị xong.
        self._buffer = new_buffer
        self._capacity = new_capacity
        self._head = 0

    def enqueue(self, value):
        if self._size == self._capacity:
            self._grow_to_fit(self._size + 1)
        index = (self._head + self._size) % self._capacity
        self._buffer[index] = value
        self._size += 1

    def dequeue(self):
        if self._size == 0:
            raise IndexError("dequeue từ queue rỗng")

        index = self._head
        value = self._buffer[index]
        self._buffer[index] = None  # Bỏ tham chiếu khỏi ô vừa lấy.
        self._size -= 1
        if self._size == 0:
            self._head = 0
        else:
            self._head = (index + 1) % self._capacity
        return value

    def front(self):
        if self._size == 0:
            raise IndexError("front trên queue rỗng")
        return self._buffer[self._head]

    def to_list(self):
        return [
            self._buffer[(self._head + i) % self._capacity]
            for i in range(self._size)
        ]

    def debug_state(self):
        return self._head, self._size, self._capacity, list(self._buffer)


q = RingQueue(initial_capacity=5)
for x in "ABCDE":
    q.enqueue(x)

for _ in range(3):
    q.dequeue()            # Lần lượt lấy A, B, C.
for x in "FGH":
    q.enqueue(x)

print(q.debug_state())
# (3, 5, 5, ['F', 'G', 'H', 'D', 'E'])
print(q.to_list())         # ['D', 'E', 'F', 'G', 'H']

q.enqueue("I")            # Làm queue tăng capacity từ 5 lên 10.
print(q.debug_state())
# (0, 6, 10, ['D', 'E', 'F', 'G', 'H', 'I', None, None, None, None])
print(q.to_list())         # ['D', 'E', 'F', 'G', 'H', 'I']

print([q.dequeue() for _ in range(len(q))])
# ['D', 'E', 'F', 'G', 'H', 'I']
print(q.is_empty())        # True
~~~

### Giải thích những lựa chọn trong mã

**1. Không chia cho 0.** Khi khởi tạo với capacity 0, chỉ lần đầu `enqueue` gọi `_grow_to_fit(1)` rồi mới tính phép modulo. Trong `to_list`, range(0) rỗng nên không xảy ra modulo 0.

**2. Chỉ sao chép size phần tử.** Không cần chép các ô dự phòng vì chúng không thuộc nội dung queue. Chỉ số vật lý cũ được tính từ head và capacity **cũ**, trước khi cập nhật metadata.

**3. Chuẩn hóa sau sao chép.** `new_buffer[0..size)` chứa phần tử logic theo thứ tự FIFO, nên đặt head về 0. Size giữ nguyên; capacity là độ dài buffer mới.

**4. Không dùng None để nhận diện rỗng.** Phần tử người dùng thực sự có thể là `None`. Độ dài `_size` quyết định queue có phần tử không; khi rỗng, dequeue và front ném ngoại lệ.

**5. Không hứa cấp phát luôn thành công.** Trong Python, việc tạo `[None] * new_capacity` có thể ném `MemoryError`. Vì buffer mới được tạo trước khi gán lại trạng thái của đối tượng, một lỗi cấp phát không làm mất dữ liệu cũ. Ví dụ đơn giản này không thiết kế giao thức đa luồng hoặc xử lý mọi trường hợp đối tượng phức tạp.

**6. Phân biệt cấu trúc tự cài với thư viện.** `list.pop(0)` phải dịch các phần tử trong một list thông thường nên không tương đương với `dequeue` bằng ring buffer. `collections.deque` là lựa chọn tiêu chuẩn khi cần thêm/lấy ở hai đầu; không cần giả định chi tiết nội bộ của nó là một buffer liên tiếp duy nhất.

## 8. Cài đặt C: sao chép hai đoạn rồi đưa head về 0

Ví dụ tiếp theo lưu `int` trong bộ đệm do `malloc` quản lý, dùng hai lệnh `memcpy` để sao chép hai đoạn khi tăng capacity. Lần đầu có thể yêu cầu 5 ô để tái tạo tình huống quấn vòng ở mục 3; các lần mở rộng sau tăng theo tỉ lệ. Nếu cấp phát mới thất bại, trạng thái cũ của queue được giữ.

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    int *data;
    size_t head;
    size_t size;
    size_t capacity;
} RingQueue;

static void rq_init(RingQueue *q) {
    q->data = NULL;
    q->head = 0;
    q->size = 0;
    q->capacity = 0;
}

/* Điều kiện: 0 <= head < capacity, offset < capacity. */
static size_t rq_physical(size_t head,
                          size_t offset,
                          size_t capacity) {
    size_t to_end = capacity - head;
    if (offset < to_end) {
        return head + offset;
    }
    return offset - to_end;
}

static bool rq_reserve(RingQueue *q, size_t minimum) {
    if (minimum <= q->capacity) {
        return true;
    }

    const size_t limit = SIZE_MAX / sizeof *q->data;
    if (minimum > limit) {
        return false;
    }

    size_t next = q->capacity;
    if (next == 0) {
        next = minimum < 4 ? 4 : minimum;
        if (next > limit) {
            next = limit;
        }
    }
    while (next < minimum) {
        next = (next > limit / 2) ? limit : next * 2;
    }

    int *new_data = malloc(next * sizeof *q->data);
    if (new_data == NULL) {
        return false; /* Dữ liệu cũ vẫn nguyên vẹn. */
    }

    /* Sao chép đúng thứ tự logic, tối đa hai đoạn vật lý. */
    if (q->size != 0) {
        size_t to_end = q->capacity - q->head;
        size_t first = q->size < to_end ? q->size : to_end;
        size_t second = q->size - first;

        if (first != 0) {
            memcpy(new_data, q->data + q->head,
                   first * sizeof *q->data);
        }
        if (second != 0) {
            memcpy(new_data + first, q->data,
                   second * sizeof *q->data);
        }
    }

    free(q->data);
    q->data = new_data;
    q->capacity = next;
    q->head = 0;
    /* q->size giữ nguyên. */
    return true;
}

static bool rq_enqueue(RingQueue *q, int value) {
    if (q->size == q->capacity) {
        if (q->size == SIZE_MAX ||
            !rq_reserve(q, q->size + 1)) {
            return false;
        }
    }

    size_t slot = rq_physical(q->head, q->size, q->capacity);
    q->data[slot] = value;
    q->size += 1;
    return true;
}

static bool rq_dequeue(RingQueue *q, int *out) {
    if (out == NULL || q->size == 0) {
        return false;
    }

    *out = q->data[q->head];
    q->size -= 1;
    if (q->size == 0) {
        q->head = 0;
    } else {
        q->head = (q->head == q->capacity - 1) ? 0 : q->head + 1;
    }
    return true;
}

static void rq_destroy(RingQueue *q) {
    free(q->data);
    q->data = NULL;
    q->head = 0;
    q->size = 0;
    q->capacity = 0;
}

int main(void) {
    RingQueue q;
    rq_init(&q);

    if (!rq_reserve(&q, 5)) {
        return EXIT_FAILURE;
    }
    for (int ch = 'A'; ch <= 'E'; ++ch) {
        if (!rq_enqueue(&q, ch)) {
            rq_destroy(&q);
            return EXIT_FAILURE;
        }
    }

    int removed;
    for (int i = 0; i < 3; ++i) {
        rq_dequeue(&q, &removed); /* Lần lượt lấy A, B, C. */
    }
    for (int ch = 'F'; ch <= 'H'; ++ch) {
        if (!rq_enqueue(&q, ch)) {
            rq_destroy(&q);
            return EXIT_FAILURE;
        }
    }

    printf("before: head=%zu, size=%zu, cap=%zu\n",
           q.head, q.size, q.capacity);

    if (!rq_enqueue(&q, 'I')) {
        rq_destroy(&q);
        return EXIT_FAILURE;
    }
    printf("after: head=%zu, size=%zu, cap=%zu\n",
           q.head, q.size, q.capacity);

    while (rq_dequeue(&q, &removed)) {
        printf("%c ", removed);
    }
    printf("\n");
    rq_destroy(&q);
    return EXIT_SUCCESS;
}
~~~

Kết quả mong đợi:

~~~text
before: head=3, size=5, cap=5
after: head=0, size=6, cap=10
D E F G H I
~~~

### Vì sao ví dụ C dùng malloc và memcpy thay vì chỉ realloc?

Khi dữ liệu bị quấn vòng, việc tăng kích thước vùng nhớ **không tự động đặt dữ liệu theo thứ tự logic mới**. `malloc` tạo vùng khác để sao chép và chuẩn hóa; sau khi chép thành công, giải phóng vùng cũ. Cách này dễ kiểm tra tính đúng đắn, dù có thể cần đồng thời hai vùng nhớ trong lúc mở rộng.

`memcpy` đúng ở ví dụ vì buffer chứa những giá trị `int` thông thường, không có destructor hay quan hệ sở hữu tài nguyên đặc biệt. Trong C++ với các đối tượng quản lý tài nguyên, một phép nhân bản byte có thể sai về mặt ngữ nghĩa; phải dùng phép copy/move và xử lý lỗi phù hợp.

Hàm `rq_physical` tránh cộng `head + offset` vượt giới hạn `size_t` bằng cách xét **độ dài đoạn từ head tới hết buffer**. Hàm chỉ được gọi khi `capacity > 0` và `offset < capacity`; `rq_enqueue` bảo đảm điều đó bằng cách mở rộng trước khi ghi.

Đây là bản minh họa một luồng: các tham số con trỏ tới đối tượng queue được giả định hợp lệ, không có thao tác đồng thời và chưa hỗ trợ giới hạn thời gian cứng hoặc quản lý payload phức tạp.

## 9. Áp dụng cùng cách mở rộng cho deque

Deque cho phép thao tác ở **cả đầu lẫn cuối**, nên vị trí `head` có thể di chuyển theo hai hướng:

- `push_back(x)`: ghi tại `physical(size)` khi còn chỗ, rồi tăng size — giống enqueue.
- `pop_front()`: lấy `buffer[head]` và tăng head theo vòng — giống dequeue.
- `push_front(x)`: trước tiên **giảm head theo vòng**, ghi x vào ô head mới, rồi tăng size.
- `pop_back()`: lấy phần tử ở `physical(size-1)`, giảm size; head không cần đổi nếu queue vẫn còn phần tử.

Tất cả phải kiểm tra **rỗng** trước khi lấy, và **đầy** trước khi thêm. Khi đầy, cả `push_back` lẫn `push_front` đều có thể gọi cùng một thuật toán `grow` để **sao chép từ đầu logic đến cuối logic**, đưa head về 0 rồi tiếp tục thao tác ở đầu tương ứng.

~~~text
Deque logic: [ A, B, C ], đang đầy trong buffer có 3 ô.
Muốn push_front(Z):

1. Mở rộng, sao chép A, B, C vào new[0..3), head=0:
   [ A ][ B ][ C ][ -- ][ -- ][ -- ]
     ^
    head

2. Di chuyển head ngược một ô theo vòng, thành 5:
   [ A ][ B ][ C ][ -- ][ -- ][ Z ]
                                 ^
                                head

Deque logic: Z, A, B, C.
~~~

Điểm thú vị: sau `push_front`, dữ liệu **lại quấn vòng** ngay cả khi vừa được chuẩn hóa trong lần grow. Điều này **không sai**. Chuẩn hóa là một trạng thái trung gian thuận tiện cho sao chép; các thao tác vòng tiếp theo có thể đặt head ở bất kỳ chỉ số hợp lệ nào.

### Python: mở rộng lớp RingQueue thành deque

Đoạn mã sau sử dụng lớp `RingQueue` ở mục 7; đây là một cách tái sử dụng minh họa chứ không phải yêu cầu phải kế thừa trong sản phẩm thực tế.

~~~python
class RingDeque(RingQueue):
    def push_back(self, value):
        self.enqueue(value)

    def pop_front(self):
        return self.dequeue()

    def push_front(self, value):
        if self._size == self._capacity:
            self._grow_to_fit(self._size + 1)
        self._head = (self._head - 1) % self._capacity
        self._buffer[self._head] = value
        self._size += 1

    def pop_back(self):
        if self._size == 0:
            raise IndexError("pop_back từ deque rỗng")
        index = (self._head + self._size - 1) % self._capacity
        value = self._buffer[index]
        self._buffer[index] = None
        self._size -= 1
        if self._size == 0:
            self._head = 0
        return value


d = RingDeque(initial_capacity=3)
d.push_back("B")
d.push_front("A")
d.push_back("C")
print(d.to_list())        # ['A', 'B', 'C']

d.push_front("Z")        # Grow 3 -> 6 rồi quấn head về ô cuối.
print(d.to_list())        # ['Z', 'A', 'B', 'C']
print(d.debug_state()[0])  # 5

print(d.pop_back())       # C
print(d.pop_front())      # Z
print(d.to_list())        # ['A', 'B']
~~~

Trong kiểu dữ liệu thực tế, có thể dùng những tên khác nhau như `appendleft` và `popleft`. Quan trọng là mỗi phép toán phải đặt giá trị vào đúng **đầu hoặc cuối logic**, không đánh đồng đầu vật lý của mảng với đầu logic của deque.

## 10. Phân tích chi phí: mở rộng O(n), thêm khấu hao O(1)

Gọi `n = size` trước thao tác; giả định sao chép/di chuyển một phần tử tốn O(1) và chính sách tăng dung lượng theo **tỉ lệ hằng lớn hơn 1**, ví dụ nhân đôi.

| Thao tác | Thời gian | Bộ nhớ phụ | Lý do |
| --- | --- | --- | --- |
| `enqueue` khi còn ô | **O(1)** | O(1) | Tính chỉ số ô trống, ghi một phần tử, tăng size. |
| `dequeue` khi không rỗng | **O(1)** | O(1) | Đọc một ô, di chuyển head, giảm size. |
| `push_front` hoặc `pop_back` trên deque không cần grow | **O(1)** | O(1) | Chỉnh một chỉ số và một ô. |
| Mở rộng đầy đủ bằng sao chép | **O(n)** | **O(n)** trong giai đoạn giữ buffer mới | Chép n phần tử theo thứ tự logic, sau đó thay buffer. |
| Một lần `enqueue`/`push_front` gây grow | **O(n)** trường hợp xấu | O(n) tạm thời | Bao gồm chi phí sao chép n phần tử. |
| Một lần thêm xét trên chuỗi dài với tăng hình học | **O(1) khấu hao** | Cấu trúc giữ O(capacity) ô | Các lần grow trở nên thưa khi capacity lớn. |
| Duyệt/ghi ra toàn bộ queue theo FIFO | **Θ(n)** | O(1) phụ nếu xử lý từng phần tử | Phải thăm n phần tử logic. |
| Tìm một giá trị không có chỉ mục phụ | **O(n)** trường hợp xấu | O(1) | Queue không hỗ trợ tìm theo khóa trực tiếp. |

### Lập luận khấu hao

Giả sử capacity khởi đầu 1 rồi tăng gấp đôi khi đầy. Các lần grow phải sao chép lần lượt khoảng:

\[
1+2+4+8+\cdots<2N
\]

phần tử qua một chuỗi gồm N lần thêm. Cộng với N lần ghi phần tử mới, tổng công việc dành cho các thao tác thêm là **O(N)**, nên **O(1) khấu hao trên mỗi lần thêm**. Chèn ở đầu deque cũng được hưởng lập luận này vì mỗi lần không grow chỉ ghi một ô và chỉnh head.

Điều kiện của lập luận là **chính sách tăng hình học và không thu nhỏ liên tục**. Nếu mỗi lần đầy chỉ thêm đúng một ô rồi sao chép lại toàn bộ n phần tử, tổng số phần tử được chép qua N lần thêm có thể là:

\[
1+2+\cdots+(N-1)=\Theta(N^2),
\]

không còn O(1) khấu hao.

### Bộ nhớ dự phòng và bộ nhớ đỉnh

Sau khi tăng từ 5 lên 10 ô và ghi phần tử thứ 6, queue dùng sáu ô và giữ bốn ô trống để thêm tiếp. Với chính sách tăng hình học, chi phí bộ nhớ thường được đánh đổi để giảm số lần cấp phát.

Khi chuẩn bị mở rộng, **buffer cũ và buffer mới tồn tại đồng thời** cho đến khi sao chép xong. Đỉnh bộ nhớ có thể chứa hai vùng, tương ứng thêm O(n) vị trí phần tử tạm thời. Sau nhiều lần dequeue, nếu không thu nhỏ thì capacity có thể lớn dù size hiện tại nhỏ; vì vậy cách mô tả chính xác bộ nhớ đang giữ là **O(capacity)**, không phải luôn O(size hiện tại).

### Thu nhỏ buffer có ảnh hưởng gì?

Một queue động có thể có thao tác `shrink_to_fit` riêng hoặc một chính sách thu nhỏ khi số phần tử trở nên ít so với capacity. Nếu thu nhỏ, **vẫn phải sao chép theo thứ tự logic**, không được giả định các phần tử vật lý đang bắt đầu từ index 0.

Không nên thu nhỏ sau **mỗi** lần lấy: một chuỗi thêm/lấy quanh ngưỡng có thể gây **lặp mở rộng và thu nhỏ**, khiến tổng chi phí lớn. Một chính sách có khoảng cách giữa ngưỡng tăng và giảm — chẳng hạn chỉ xem xét thu nhỏ khi `size ≤ capacity/4` rồi giảm capacity theo một tỉ lệ thích hợp — có thể tránh dao động; nhưng việc chứng minh khấu hao lúc có cả tăng và giảm phải xét **chính xác chính sách**.

### Cache và tính cục bộ

Với buffer mảng chứa giá trị trực tiếp, các phần tử thường nằm gần nhau theo địa chỉ. Khi queue quấn vòng, phần tử logic trải trên **hai đoạn vật lý**, nhưng mỗi đoạn vẫn liên tiếp, giúp duyệt và sao chép theo hai đoạn tận dụng các cache line. Sau mở rộng và chuẩn hóa, toàn bộ n phần tử nằm thành một đoạn từ chỉ số 0, thuận tiện cho duyệt tuần tự.

Sự khác biệt với queue dùng danh sách liên kết là tính cục bộ và metadata: danh sách liên kết có thể tránh sao chép một buffer lớn lúc mở rộng, nhưng phải cấp và quản lý từng nút, lưu con trỏ next và thường có truy cập bộ nhớ phân tán hơn. Chọn giải pháp cần dựa trên cả độ phức tạp, bộ nhớ, tần suất thao tác và yêu cầu địa chỉ nút ổn định.

## 11. Kiểm thử bất biến và những lỗi phổ biến

Một bài kiểm thử tốt không chỉ kiểm tra sau khi khởi tạo với `head = 0`. Nó phải ép dữ liệu **quấn vòng** rồi **mở rộng trong trạng thái quấn**. Các trường hợp cần xét:

| Tình huống | Trạng thái đại diện | Kết quả phải bảo đảm |
| --- | --- | --- |
| Queue rỗng và chưa có buffer | size = 0, capacity = 0 | Enqueue đầu phải tạo buffer trước; dequeue xử lý rỗng. |
| Đầy nhưng chưa quấn | head = 0, size = capacity | Sau grow, thứ tự không thay đổi. |
| Chưa đầy và đã quấn | head gần cuối, size nhỏ hơn capacity | Các phép enqueue/dequeue tiếp tục đúng qua ranh giới. |
| Đầy và đã quấn | head khác 0, size = capacity | Grow sao chép từ head rồi vòng về đầu buffer cũ. |
| Chỉ còn một phần tử | size = 1, head bất kỳ hợp lệ | Dequeue trả đúng phần tử và chuyển trạng thái về rỗng. |
| Toàn bộ đã bị lấy ra | size = 0, capacity vẫn dương | Có thể reset head = 0 và tái sử dụng buffer. |
| Phần tử là None hoặc 0 | Dữ liệu trùng “dấu trống” | Không nhầm phần tử hợp lệ với trạng thái rỗng. |
| Cấp phát mới thất bại | Đang đầy, grow thất bại | Không mất dữ liệu, không đổi metadata. |
| Đặt trước capacity | size giữ nguyên | Không phát sinh phần tử logic mới; thứ tự được giữ. |
| Deque thêm đầu ngay sau grow | head chuyển từ 0 về cuối buffer mới | Thứ tự logic đúng dù lại quấn vòng. |

### Tự so sánh với mô hình tham chiếu

Có thể dùng một dãy logic đơn giản làm chuẩn để kiểm thử: mỗi lần enqueue thì thêm cuối dãy; mỗi lần dequeue thì lấy phần tử đầu; sau mỗi thao tác so sánh `queue.to_list()` với dãy tham chiếu và kiểm tra:

\[
0\le size\le capacity,\qquad
\operatorname{logical}(i)=buffer[(head+i)\bmod capacity].
\]

Khi dùng Python, `collections.deque` cũng có thể làm mô hình so sánh cho các phép thêm/lấy hai đầu, miễn hai bên áp dụng cùng quy tắc xử lý rỗng. Kiểm thử ngẫu nhiên với chuỗi thao tác dài giúp phát hiện lỗi chỉ xuất hiện sau nhiều lần quấn vòng. Đây là phép kiểm tra hành vi, không thay thế việc rà soát bất biến và quản lý bộ nhớ trong C.

### Sai lầm thường gặp và cách sửa

| Lỗi | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Sao chép `buffer[0..size)` khi head khác 0 | Mất hoặc đảo thứ tự FIFO | Sao chép theo `(head+i) mod old_capacity`. |
| Sao chép hai đoạn nhưng đảo thứ tự | Đoạn đầu logic bị đưa xuống cuối | Chép từ head đến hết trước, rồi từ đầu buffer cũ. |
| Tăng capacity mà không di chuyển dữ liệu quấn | Chỉ số modulo mới không còn khớp dữ liệu | Chuẩn hóa sang buffer mới hoặc tái bố trí bằng thuật toán được chứng minh đúng. |
| Đưa head về 0 trước khi đọc buffer cũ | Mất thông tin điểm bắt đầu logic cũ | Chỉ commit head/capacity sau khi sao chép thành công. |
| Cập nhật size khi grow, dù chưa enqueue | Xuất hiện phần tử logic “ảo” | Grow chỉ thay buffer/capacity/head; enqueue mới tăng size. |
| Dùng công thức modulo khi capacity = 0 | Chia cho 0 | Cấp ít nhất một ô trước thao tác chỉ số. |
| Chỉ dùng head == tail để phân biệt rỗng/đầy mà không có quy ước | Hai trạng thái nhập nhằng | Lưu size hoặc dùng một ô canh gác có đặc tả rõ. |
| Nhầm tail là ô ghi tiếp với phần tử cuối | Peek hoặc enqueue sai một vị trí | Chọn và giữ nhất quán một quy ước tail. |
| Dùng giá trị ô bằng None làm dấu rỗng | Không thể lưu dữ liệu None hợp lệ | Dùng size và chỉ số; kiểm tra rỗng trước truy cập. |
| Quên xóa tham chiếu sau dequeue | Giữ đối tượng lâu hơn cần thiết | Làm trống ô vật lý vừa được lấy nếu kiểu biểu diễn lưu tham chiếu. |
| Tiếp tục dùng con trỏ vào buffer đã thay | Truy cập vùng đã giải phóng hoặc phần tử sai | Chỉ giữ chỉ số logic/handle có hợp đồng hợp lệ, tính lại địa chỉ. |

**Địa chỉ phần tử có thể mất hiệu lực khi mở rộng:** sau khi giải phóng buffer cũ trong C, mọi con trỏ trỏ vào vùng ấy đều không còn hợp lệ. Không nên giữ con trỏ trực tiếp vào các ô qua một thao tác có thể grow nếu API không cam kết tính ổn định địa chỉ.

## 12. Bài tập và câu hỏi vận dụng

### Bài 1 — Nhận diện thứ tự logic

Một queue có `capacity=6, head=4, size=5` và buffer vật lý:

~~~text
chỉ số:   0    1    2    3    4    5
buffer:  [C]  [D]  [E]  [--] [A]  [B]
~~~

Hãy liệt kê thứ tự dequeue và tìm `tail_slot` khi chưa thêm phần tử mới.

**Đáp án:** các chỉ số vật lý theo thứ tự logic là `4, 5, 0, 1, 2`, nên dequeue trả **A, B, C, D, E**. Vị trí ghi tiếp là `(4+5) mod 6 = 3`.

### Bài 2 — Sao chép khi tăng dung lượng

Vẫn với queue ở bài 1, mở rộng `capacity` lên 12 bằng thuật toán chuẩn hóa. Hãy ghi năm ô đầu trong buffer mới, `head` mới, `size` mới.

**Đáp án:** buffer mới bắt đầu bằng **[A, B, C, D, E]**, `head=0`, `size=5`, `capacity=12`. Số phần tử không thay đổi khi chỉ mở rộng.

### Bài 3 — Tính kích thước hai đoạn

Queue có `capacity=8, head=6, size=5`. Tính `first` và `second` khi sao chép theo hai đoạn.

**Đáp án:** `first=min(5,8-6)=2`; `second=5-2=3`. Chép 2 ô từ index 6 và 3 ô từ index 0.

### Bài 4 — Vì sao memcpy thẳng là sai?

Queue `capacity=5, head=3, size=5` có buffer vật lý **[F, G, H, D, E]**. Nếu cấp buffer 10 ô, chép nguyên năm ô vật lý vào index 0–4 rồi đặt head=0, phần tử đầu sẽ là gì?

**Đáp án:** thành **F**, trong khi phần tử đầu đúng phải là **D**. Cần chép đoạn D, E trước rồi F, G, H.

### Bài 5 — Độ phức tạp

Vì sao enqueue bình thường `O(1)`, một lần enqueue gây grow có thể `O(n)`, nhưng N lần enqueue với nhân đôi dung lượng vẫn có tổng thời gian `O(N)`?

**Gợi ý đáp án:** các lần sao chép có kích thước xấp xỉ `1, 2, 4, 8, ...`, tổng nhỏ hơn bội hằng của N; N phép ghi mới cũng chỉ O(N).

### Bài 6 — Xử lý rỗng và None

Với một queue Python cho phép enqueue(None), tại sao không thể dùng `buffer[head] is None` để kết luận queue rỗng? Nên kiểm tra gì?

**Đáp án:** None có thể là dữ liệu hợp lệ; phải kiểm tra `size == 0`. Khi pop/dequeue thất bại, API nên báo trạng thái lỗi rõ ràng thay vì dựa vào một giá trị trùng dữ liệu.

### Bài 7 — Deque sau mở rộng

Deque chứa **[A, B, C]**, `size=capacity=3` và gọi `push_front(Z)`. Sau khi grow lên 6, chuẩn hóa head=0 rồi thêm đầu, head và thứ tự logic là gì?

**Đáp án:** head thành **5**, buffer có A, B, C ở index 0, 1, 2 và Z ở index 5; thứ tự logic là **Z, A, B, C**.

### Bài 8 — Lựa chọn biểu diễn

Một dịch vụ dùng queue để chứa nhiều yêu cầu xử lý. Tần suất enqueue/dequeue cao, lượng yêu cầu tăng giảm theo thời điểm, và thứ tự FIFO bắt buộc. Nên dùng mảng thông thường với pop đầu, ring buffer động hay một cấu trúc khác?

**Gợi ý đáp án:** **ring buffer động** hoặc queue/deque thư viện có thao tác hai đầu hiệu quả thường phù hợp, vì dequeue chỉ di chuyển head O(1) và tăng dung lượng chỉ đôi khi phải sao chép. Cần tính giới hạn bộ nhớ, chính sách xử lý khi đầy/thiếu bộ nhớ và các yêu cầu đồng thời. Một `list.pop(0)` thông thường có thể dịch O(n) phần tử.

### Bài 9 — Phản biện phương án realloc

Tại sao chỉ tăng kích thước buffer vật lý bằng `realloc`, giữ nguyên dữ liệu và head, **không đủ** bảo đảm queue đúng khi trước đó đã quấn vòng?

**Đáp án:** công thức `(head+i) mod capacity` sử dụng capacity mới; vị trí sau chỗ cuối buffer cũ không còn vòng về index 0 tại cùng điểm. Dữ liệu ở đoạn đầu buffer cũ chưa được chuyển tới những ô tương ứng trong bố trí mới.

---

**Ghi nhớ:** **Thứ tự vật lý không nhất thiết là thứ tự FIFO** trong hàng đợi vòng. Khi mở rộng, hãy **duyệt từ head theo thứ tự logic**, sao chép đúng `size` phần tử vào buffer mới, rồi có thể **đặt head = 0**. Hai đoạn cần chép có độ dài `min(size, capacity-head)` và phần còn lại. Bảo toàn bất biến **`0 ≤ size ≤ capacity`**, xử lý đúng rỗng/đầy và lỗi cấp phát, đồng thời phân biệt **O(n) của một lần mở rộng** với **O(1) khấu hao của chuỗi thao tác thêm**.
