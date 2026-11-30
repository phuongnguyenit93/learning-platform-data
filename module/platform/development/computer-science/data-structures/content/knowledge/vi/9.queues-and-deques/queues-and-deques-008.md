# Hàng đợi hai đầu (deque) và bốn phép thêm–lấy ở hai phía

**Hàng đợi hai đầu** (*double-ended queue*, viết tắt **deque**, thường đọc là “deck”) là cấu trúc dữ liệu tuyến tính cho phép **thêm và lấy phần tử ở cả đầu trái lẫn đầu phải**. Queue FIFO truyền thống chủ yếu thêm ở đuôi và lấy ở đầu; stack LIFO chủ yếu thêm và lấy ở cùng một đầu. Deque tổng quát hóa cả hai mô hình này mà không bắt buộc dịch chuyển toàn bộ phần tử sau mỗi lần thao tác ở đầu.

Bài học thuộc chương **Hàng đợi và deque** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta đi từ đặc tả và bất biến đến hai cách cài đặt bằng **mảng vòng** và **danh sách liên kết đôi**, phân tích thời gian/bộ nhớ, xử lý trường hợp rỗng/đầy, rồi áp dụng deque vào queue, stack, cửa sổ trượt và bài toán duyệt đồ thị. Mục tiêu là biết **bốn phép thêm–lấy**, hiểu vì sao chúng hiệu quả, và lựa chọn cấu trúc phù hợp với tải công việc thực tế.

## 1. Đặc tả: một dãy có hai đầu

Một deque lưu một dãy phần tử có thứ tự:

~~~text
        ĐẦU TRÁI (front)                 ĐẦU PHẢI (back)
                │                              │
                ▼                              ▼
             ┌─────┬─────┬─────┬─────┐
             │  A  │  B  │  C  │  D  │
             └─────┴─────┴─────┴─────┘
                ◄── thứ tự logic ──►
~~~

Deque **không tự sắp xếp theo giá trị** và **không tự gắn mức ưu tiên**. Thứ tự quan sát được chỉ được quyết định bởi các lần thêm/lấy ở đầu trái và phải. Phần tử A không phải “nhỏ nhất”; nó chỉ đang ở **đầu trái**.

Trong API, hai đầu có thể được gọi là **front/back**, **head/tail**, **left/right** hoặc **first/last**. Bài này quy ước:

- **Trái = front = đầu**.
- **Phải = back = cuối**.
- Mỗi thao tác thực hiện trên **một đầu của dãy logic**, bất kể phần tử nằm tại ô nhớ vật lý nào.

### Bốn phép cốt lõi

| Phép toán trừu tượng | Python collections.deque | Hiệu ứng trên dãy [A, B, C] |
| --- | --- | --- |
| **add_front(X)**: thêm đầu trái | **appendleft(X)** | [X, A, B, C] |
| **add_back(X)**: thêm đầu phải | **append(X)** | [A, B, C, X] |
| **remove_front()**: lấy và xóa đầu trái | **popleft()** | Trả A; còn [B, C] |
| **remove_back()**: lấy và xóa đầu phải | **pop()** | Trả C; còn [A, B] |

Hai thao tác **xem mà không xóa**, thường gọi **peek_front** và **peek_back**, cũng hữu ích. Tuy nhiên, chúng không phải hai trong bốn phép cập nhật chính. Với một deque không rỗng, xem đầu trái/phải thường O(1).

## 2. Theo dõi bốn thao tác trong một ví dụ

Khởi tạo deque rỗng, sau đó lần lượt thực hiện:

~~~text
Thao tác                   Dãy logic (trái → phải)       Kết quả trả về
────────────────────────────────────────────────────────────────────
Khởi tạo                   []                            —
add_back(B)                [B]                           —
add_front(A)               [A, B]                        —
add_back(C)                [A, B, C]                     —
add_front(Z)               [Z, A, B, C]                  —
remove_front()             [A, B, C]                     Z
remove_back()              [A, B]                        C
remove_back()              [A]                           B
remove_front()             []                            A
~~~

Quan sát rằng **remove_front** không phải là “lấy mục được thêm trước gần đây nhất”: phần tử rời khỏi đầu trái là phần tử **đang ở bên trái** sau toàn bộ lịch sử cập nhật. Khi đã có **add_front**, thứ tự thêm toàn cục không còn giống thứ tự FIFO của queue thông thường.

### Python: thao tác trực tiếp

~~~python
from collections import deque

d = deque()
d.append("B")          # ["B"]
d.appendleft("A")      # ["A", "B"]
d.append("C")          # ["A", "B", "C"]
d.appendleft("Z")      # ["Z", "A", "B", "C"]

assert list(d) == ["Z", "A", "B", "C"]
assert d.popleft() == "Z"
assert d.pop() == "C"
assert list(d) == ["A", "B"]

assert d[0] == "A"      # Xem đầu trái.
assert d[-1] == "B"     # Xem đầu phải.
~~~

**Các giá trị có thể trùng nhau** và có thể là **None** nếu kiểu chứa cho phép. Deque không dùng giá trị phần tử để phân biệt vị trí đầu/cuối; nó dựa vào **số phần tử và các liên kết/chỉ mục**.

## 3. Deque, queue và stack khác nhau ra sao?

| Cấu trúc | Thêm phần tử | Lấy/xóa phần tử | Tính chất thứ tự |
| --- | --- | --- | --- |
| **Queue** | Thường thêm vào back | Lấy từ front | **FIFO**: vào trước, ra trước. |
| **Stack** | Thêm vào top, có thể chọn back | Lấy từ chính top/back | **LIFO**: vào sau, ra trước. |
| **Deque** | Thêm được ở front **hoặc** back | Lấy được ở front **hoặc** back | Thứ tự phụ thuộc tổ hợp thao tác; không mặc nhiên FIFO hoặc LIFO. |

Cùng một deque có thể đóng vai queue:

~~~python
from collections import deque

fifo = deque()
fifo.append("yêu cầu 1")
fifo.append("yêu cầu 2")
assert fifo.popleft() == "yêu cầu 1"
~~~

Hoặc đóng vai stack:

~~~python
lifo = deque()
lifo.append("thao tác 1")
lifo.append("thao tác 2")
assert lifo.pop() == "thao tác 2"
~~~

**Điểm khác biệt nằm ở hợp đồng API**, không chỉ kiểu container. Nếu nghiệp vụ bắt buộc FIFO, tốt nhất chỉ công khai hai thao tác enqueue/dequeue của queue; nếu công khai cả bốn phép deque, người gọi có thể vô tình phá chính sách thứ tự.

## 4. Bất biến quan trọng của deque

Với một deque chứa n phần tử, cần giữ các tính chất:

1. **0 ≤ size ≤ capacity** nếu dùng bộ đệm có dung lượng xác định; deque không giới hạn có thể thay đổi capacity khi cần.
2. Dãy logic có đúng **size** phần tử, mỗi phần tử xuất hiện đúng một vị trí logic cho mỗi lần lưu (giá trị trùng vẫn được phép).
3. **front** là phần tử được **remove_front** lấy tiếp theo; **back** là phần tử được **remove_back** lấy tiếp theo.
4. Sau mỗi lần thêm/lấy, thứ tự tương đối của các phần tử **không bị tác động** phải giữ nguyên.
5. Khi rỗng, hai phép remove/peek phải có hành vi xác định; không được đọc một ô cũ như phần tử hợp lệ.
6. Nếu dữ liệu là tham chiếu đối tượng, những ô/nút đã bị loại bỏ không nên giữ tham chiếu mạnh ngoài ý muốn.

Ví dụ, từ **[A, B, C]**, gọi **add_front(X)** phải thu được **[X, A, B, C]**, không phải **[X, C, B, A]**. Các phần tử A, B, C vẫn theo thứ tự cũ.

### Trạng thái rỗng

Một API có thể chọn:

- **Ném ngoại lệ** khi pop/popleft/peek trên deque rỗng.
- **Trả kiểu tùy chọn** (*Option/Maybe/Result*) biểu diễn “không có phần tử”.
- **Chặn chờ phần tử mới** nếu đó là hàng đợi đồng thời có chính sách chờ.

Python **collections.deque** ném **IndexError** cho **pop/popleft** khi rỗng. Dùng **None** làm dấu “không có mục” là nhập nhằng nếu deque có thể lưu **None** hợp lệ. Nếu muốn có thao tác thử lấy (*try_remove*), nên có cờ thành công hoặc kiểu kết quả riêng.

## 5. Vì sao không đơn giản dùng mảng và dịch phần tử?

Một mảng liên tục hỗ trợ truy cập chỉ mục nhanh, nhưng nếu cấu trúc giữ phần tử logic bắt đầu ở chỉ mục 0:

~~~text
Mảng: [A][B][C][D]

add_front(X):
  phải dịch A, B, C, D sang phải rồi ghi X vào ô đầu.
  [X][A][B][C][D]

remove_front():
  lấy X, rồi dịch A, B, C, D sang trái để lấp khoảng trống.
  [A][B][C][D]
~~~

Mỗi thao tác ở đầu có thể phải dịch **Θ(n)** phần tử. Nếu thực hiện n lượt **remove_front** từ một mảng kích thước n bằng cách dịch trái, tổng số lần dời phần tử là:

\[
(n-1)+(n-2)+\cdots+1=\Theta(n^2).
\]

Trong Python, **list.insert(0, x)** và **list.pop(0)** thường có chi phí O(n). **list.append(x)** là O(1) phân bổ và **list.pop()** cuối là O(1), nên list rất phù hợp làm stack nhưng có thể không phù hợp làm queue/deque với nhiều thao tác ở đầu.

Giải pháp hiệu quả cho deque là **không cố giữ phần tử đầu tại ô vật lý 0 sau mỗi thao tác**. Một cách thực hiện là **mảng vòng** (*circular buffer*); cách khác là **danh sách liên kết đôi** có đầu/đuôi.

## 6. Mảng vòng: thứ tự logic không cần liên tục từ ô 0

Với buffer dung lượng **C**, giữ:

- **head**: chỉ mục vật lý của phần tử đầu trái khi size > 0.
- **size**: số phần tử đang tồn tại.
- **buffer**: vùng lưu trữ C ô.

Phần tử logic thứ **i** tính từ đầu trái nằm ở chỉ mục vật lý:

\[
\operatorname{physical}(i)=(head+i)\bmod C,\qquad 0\le i<size.
\]

Vị trí **thêm vào cuối phải** là:

\[
tail_{\text{next}}=(head+size)\bmod C.
\]

Khi **size = 0**, ta quy ước **head = 0** trong cài đặt ví dụ bên dưới. Khi **C > 0**, phép chia lấy dư luôn hợp lệ. Việc giữ **size** giúp phân biệt deque rỗng và deque đầy mà không cần dùng riêng một ô làm dấu.

### Mô phỏng vòng qua cuối buffer

~~~text
C = 6

Trạng thái 1:
chỉ mục vật lý:     0    1    2    3    4    5
buffer:          [ A ][ B ][ C ][   ][   ][   ]
head=0, size=3
Deque logic: A, B, C

remove_front hai lần:
buffer:          [   ][   ][ C ][   ][   ][   ]
head=2, size=1
Deque logic: C

add_back(D), add_back(E), add_back(F), add_back(G):
buffer:          [ G ][   ][ C ][ D ][ E ][ F ]
head=2, size=5
Deque logic: C, D, E, F, G

Lưu ý: phần tử G ở ô 0 nhưng nằm ở CUỐI PHẢI logic.
~~~

Ở trạng thái cuối, các chỉ mục logic 0..4 ánh xạ thành **2, 3, 4, 5, 0**. Đây là cơ chế giúp tránh dịch chuyển n phần tử chỉ vì đầu trái tiến lên hoặc đầu phải đi qua cuối bộ đệm.

## 7. Công thức cho cả bốn phép trên mảng vòng

Giả sử **0 < C**, **0 ≤ size ≤ C**, buffer còn đủ chỗ khi thêm và không rỗng khi lấy. Viết **h = head**, **n = size**:

| Phép | Cập nhật vị trí vật lý | Cập nhật size |
| --- | --- | --- |
| **add_front(x)** | **h ← (h − 1 + C) mod C**, rồi ghi **buffer[h] = x** | n ← n + 1 |
| **add_back(x)** | Ghi **buffer[(h + n) mod C] = x** | n ← n + 1 |
| **remove_front()** | Lấy **buffer[h]**, dọn slot, rồi **h ← (h + 1) mod C** | n ← n − 1 |
| **remove_back()** | Lấy **buffer[(h + n − 1) mod C]**, dọn slot | n ← n − 1 |

Nếu sau một lần remove **n = 0**, có thể đặt **head = 0** để trạng thái rỗng trở về dạng chuẩn. Điều này không bắt buộc đối với mọi thiết kế mảng vòng, nhưng giúp kiểm tra bất biến và mô phỏng dễ hơn.

**Không được dùng chỉ mục cuối của mảng vật lý như đồng nghĩa với back.** Đầu phải logic có thể nằm ở bất kỳ ô nào tùy head và size.

### Điều kiện đầy/rỗng

Với thiết kế có trường size:

- **Rỗng** khi **size == 0**.
- **Đầy** khi **size == capacity**.
- Cần **mở rộng** hoặc thực hiện chính sách đầy trước khi gọi add trên deque đầy.

Trong cách cài khác chỉ lưu head và tail, **head == tail** có thể chỉ cả rỗng lẫn đầy; khi đó cần **size**, **cờ** hoặc quy ước **chừa một ô** để phân biệt. Đừng trộn công thức của các quy ước khác nhau trong cùng một chương trình.

## 8. Cài đặt deque bằng mảng vòng có tự tăng dung lượng

Ví dụ dưới đây dùng Python list làm **buffer nội bộ cố định độ dài tại từng thời điểm**. Ta không dùng **list.insert(0, ...)** hoặc **list.pop(0)**; thay vào đó tự quản lý **head**, **size** và phép modulo.

~~~python
class CircularDeque:
    def __init__(self, initial_capacity=4):
        if initial_capacity < 1:
            raise ValueError("Dung lượng ban đầu phải >= 1")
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

    def _physical_index(self, logical_index):
        return (self._head + logical_index) % self.capacity

    def _grow(self):
        old_capacity = self.capacity
        new_buffer = [None] * (2 * old_capacity)
        for i in range(self._size):
            new_buffer[i] = self._buffer[self._physical_index(i)]
        self._buffer = new_buffer
        self._head = 0

    def append(self, value):
        if self._size == self.capacity:
            self._grow()
        index = self._physical_index(self._size)
        self._buffer[index] = value
        self._size += 1

    def appendleft(self, value):
        if self._size == self.capacity:
            self._grow()
        self._head = (self._head - 1) % self.capacity
        self._buffer[self._head] = value
        self._size += 1

    def popleft(self):
        if self.is_empty():
            raise IndexError("popleft từ deque rỗng")
        value = self._buffer[self._head]
        self._buffer[self._head] = None  # Bỏ tham chiếu cũ.
        self._head = (self._head + 1) % self.capacity
        self._size -= 1
        if self.is_empty():
            self._head = 0
        return value

    def pop(self):
        if self.is_empty():
            raise IndexError("pop từ deque rỗng")
        index = self._physical_index(self._size - 1)
        value = self._buffer[index]
        self._buffer[index] = None
        self._size -= 1
        if self.is_empty():
            self._head = 0
        return value

    def peekleft(self):
        if self.is_empty():
            raise IndexError("Deque rỗng")
        return self._buffer[self._head]

    def peekright(self):
        if self.is_empty():
            raise IndexError("Deque rỗng")
        return self._buffer[self._physical_index(self._size - 1)]

    def to_list(self):
        return [
            self._buffer[self._physical_index(i)]
            for i in range(self._size)
        ]


d = CircularDeque(initial_capacity=2)
d.append("B")
d.appendleft("A")
assert d.to_list() == ["A", "B"]

d.append("C")         # Đầy -> tăng capacity 2 lên 4.
d.appendleft("Z")
assert d.to_list() == ["Z", "A", "B", "C"]
assert d.capacity == 4
assert d.peekleft() == "Z" and d.peekright() == "C"

assert d.popleft() == "Z"
assert d.pop() == "C"
assert d.to_list() == ["A", "B"]
assert d.popleft() == "A"
assert d.pop() == "B"
assert d.is_empty()

d.append(None)        # None là dữ liệu hợp lệ, không phải dấu rỗng.
assert d.popleft() is None
assert d.is_empty()
~~~

**Tại sao phép tăng dung lượng phải chép theo thứ tự logic?** Khi head khác 0, vùng lưu trữ có thể vòng qua cuối mảng. Không thể chỉ sao chép nguyên mảng vật lý rồi tùy tiện đặt head về 0; phải chép **buffer[(head+i) mod old_capacity]** theo i từ 0 đến size−1.

Trong ví dụ, **_grow** đưa tất cả phần tử về **[0, size)** của buffer mới và đặt head = 0. Sau đó hai phép thêm ở hai phía tiếp tục hoạt động với cùng công thức.

## 9. Phân tích chi phí của deque mảng vòng

Với một buffer còn chỗ, mỗi thao tác đầu/cuối cần một số hằng định phép cộng, modulo, truy cập ô và cập nhật metadata:

- **add_front / add_back**: O(1) nếu không cần mở rộng.
- **remove_front / remove_back**: O(1) khi không thu hẹp buffer.
- **peek_front / peek_back**: O(1).
- **Duyệt n phần tử**: O(n).
- **Sao chép n phần tử để tăng dung lượng**: O(n) cho lần tăng đó.

Nếu capacity **gấp đôi khi đầy**, các lần mở rộng từ 1 đến n phần tử có tổng số mục bị sao chép bị chặn bởi tổng cấp số nhân:

\[
1+2+4+\cdots < 2n.
\]

Vì vậy, qua n lượt thêm từ trạng thái rỗng, tổng chi phí di chuyển do mở rộng là O(n); trung bình phân bổ theo lượt thêm là **O(1)**. Điều này đúng dù các lần thêm ở trái, ở phải hoặc xen kẽ: khi mở rộng, thuật toán chép **toàn bộ dãy logic** đúng một lần.

| Thao tác | Thời gian thường gặp | Trường hợp gây tăng chi phí | Bộ nhớ phụ |
| --- | --- | --- | --- |
| Thêm trái/phải | O(1) **phân bổ** | O(n) ở lượt mở rộng buffer | O(n) tạm khi tăng dung lượng |
| Lấy trái/phải | O(1) nếu không co buffer | Có thể khác nếu cài chính sách co | O(1) |
| Xem đầu trái/phải | O(1) | Deque rỗng phải báo lỗi | O(1) |
| Lấy mục tại vị trí logic i trong **mảng vòng này** | O(1) qua modulo | Không đồng nghĩa mọi thư viện deque hỗ trợ truy cập giữa O(1) | O(1) |
| Duyệt toàn deque | O(n) | Truy cập bộ nhớ có thể vòng qua cuối | O(1) ngoài kết quả, nếu duyệt trực tiếp |

**Bộ nhớ:** với n phần tử đang dùng, buffer cần **capacity ≥ n** ô. Khi nhân đôi mà không thu hẹp, capacity có thể phản ánh **kích thước cực đại trong quá khứ**, không chỉ n hiện tại. Có thể cân nhắc co buffer khi size xuống dưới một ngưỡng nhỏ, nhưng **không co ngay ở ngưỡng một nửa rồi nở ngay khi thêm một mục**, vì chuỗi thêm/xóa qua lại có thể gây sao chép liên tục. Nếu dùng ngưỡng co, nên thiết kế khoảng cách hợp lý giữa ngưỡng co và nở.

### Dọn ô sau khi lấy

Trong buffer chứa **tham chiếu đối tượng**, nếu chỉ giảm size mà quên **buffer[index] = None**, một phần tử đã bị xóa khỏi deque logic có thể vẫn bị bộ đệm giữ lại, không đủ điều kiện thu hồi nếu không còn ai khác cần nó. Vì vậy cài đặt trên **dọn đúng ô vật lý vừa lấy**.

Khi buffer có dạng vòng, vùng hợp lệ không nhất thiết là **[0, size)**. Không thể đơn giản dọn mọi ô từ **size đến capacity** như một mảng động có dữ liệu liên tục bắt đầu tại 0. Phải dựa vào **head**, **size**, **modulo**.

## 10. Cách cài đặt khác: danh sách liên kết đôi

Nếu dùng **danh sách liên kết đơn**, thao tác thêm ở đầu và lấy ở đầu có thể O(1), thêm cuối cũng O(1) nếu giữ tail; nhưng lấy ở cuối thường phải đi tìm nút **đứng trước tail**, tốn O(n). Muốn **cả bốn phép O(1)** với cấu trúc nút, cách phổ biến là **danh sách liên kết đôi** có con trỏ đến hai đầu.

Một biến thể dễ quản lý là **sentinel vòng**:

~~~text
Deque rỗng:
          sentinel.next = sentinel
          sentinel.prev = sentinel

Deque [A, B, C]:

          sentinel ⇄ A ⇄ B ⇄ C
              ▲               │
              └───────────────┘

          front = sentinel.next (A)
          back  = sentinel.prev (C)
~~~

Nút sentinel **không mang phần tử dữ liệu**. Khi danh sách rỗng, cả next và prev của sentinel trỏ lại chính nó. Khi có dữ liệu, các nút tạo thành vòng hai chiều qua sentinel.

### Thao tác thêm một nút giữa hai nút đã biết

~~~text
insert_between(left, right, x):
    node = new Node(x)
    node.prev = left
    node.next = right
    left.next = node
    right.prev = node
~~~

Để **thêm trái**, chèn giữa **sentinel** và **sentinel.next**. Để **thêm phải**, chèn giữa **sentinel.prev** và **sentinel**. Khi xóa nút đầu/cuối, nối lại hai nút hàng xóm của nó.

### Ví dụ Python

~~~python
class LinkedNode:
    def __init__(self, value=None):
        self.value = value
        self.prev = None
        self.next = None


class LinkedDeque:
    def __init__(self):
        self._sentinel = LinkedNode()
        self._sentinel.prev = self._sentinel
        self._sentinel.next = self._sentinel
        self._size = 0

    def __len__(self):
        return self._size

    def _insert_between(self, left, right, value):
        node = LinkedNode(value)
        node.prev = left
        node.next = right
        left.next = node
        right.prev = node
        self._size += 1

    def appendleft(self, value):
        s = self._sentinel
        self._insert_between(s, s.next, value)

    def append(self, value):
        s = self._sentinel
        self._insert_between(s.prev, s, value)

    def _remove_node(self, node):
        s = self._sentinel
        if node is s:
            raise IndexError("Deque rỗng")
        node.prev.next = node.next
        node.next.prev = node.prev
        self._size -= 1
        value = node.value
        node.prev = None
        node.next = None
        node.value = None
        return value

    def popleft(self):
        return self._remove_node(self._sentinel.next)

    def pop(self):
        return self._remove_node(self._sentinel.prev)

    def to_list(self):
        result = []
        current = self._sentinel.next
        while current is not self._sentinel:
            result.append(current.value)
            current = current.next
        return result


d = LinkedDeque()
d.append("B")
d.appendleft("A")
d.append("C")
assert d.to_list() == ["A", "B", "C"]
assert d.popleft() == "A"
assert d.pop() == "C"
assert d.to_list() == ["B"]
assert d.pop() == "B"
assert len(d) == 0 and d.to_list() == []
~~~

### Bất biến danh sách liên kết đôi

Với mọi nút trong vòng, kể cả sentinel:

\[
x.next.prev=x,\qquad x.prev.next=x.
\]

Với deque rỗng, **sentinel.next is sentinel** và **sentinel.prev is sentinel**; khi không rỗng, **size** phải bằng số nút dữ liệu có thể duyệt từ sentinel.next đến trước sentinel.

Cả bốn phép đầu/cuối của LinkedDeque là **O(1) thao tác liên kết** và không phải dịch chuyển n phần tử; mỗi lần thêm lại phải **cấp phát một nút mới**. Bộ nhớ toàn bộ là **O(n)** với thêm hai tham chiếu prev/next và overhead cấp phát trên từng nút. So với mảng vòng, cấu trúc nút không cần dời cả dãy khi tăng dung lượng nhưng thường kém cục bộ bộ nhớ hơn khi duyệt.

**Lưu ý:** dọn **node.value = None** sau khi lấy giúp một tham chiếu còn sót tới nút đã tách không vô tình giữ payload; đây là chính sách riêng của cài đặt mẫu. Nếu người gọi được phép giữ tham chiếu tới nút và đọc lại giá trị sau khi tách, API phải xác định hành vi đó thay vì tự động dọn một cách tùy tiện.

## 11. So sánh mảng vòng, danh sách liên kết đôi và Python deque

| Tiêu chí | Mảng vòng tự cài | Danh sách liên kết đôi | Python collections.deque |
| --- | --- | --- | --- |
| Thêm/lấy ở hai đầu | O(1) phân bổ khi tăng theo cấp số nhân | O(1) thao tác liên kết | Hiệu quả O(1) gần hai đầu theo hợp đồng sử dụng thông dụng |
| Tăng kích thước | Đôi lúc cấp buffer lớn và chép lại O(n) | Cấp phát từng nút | Quản lý vùng chứa theo triển khai thư viện |
| Truy cập theo chỉ mục bất kỳ | O(1) trong ví dụ mảng vòng | O(n) | Nhanh ở hai đầu; truy cập giữa có thể O(n) |
| Duyệt tuần tự | Tốt về tính cục bộ khi phần dữ liệu gần nhau | Nhiều nút riêng, nhiều lần theo con trỏ | Tùy cách bố trí các khối trong triển khai |
| Bộ nhớ dự phòng | Có thể giữ capacity > size | Mỗi nút có overhead con trỏ | Có overhead của các khối/metadata nội bộ |
| Kiểm soát sức chứa | Cần viết chính sách đầy/co/nở | Không cố định nếu chưa áp giới hạn | Có tham số **maxlen** tùy chọn |
| Cài đặt/kiểm tra | Cần đúng head, size, modulo, resize | Cần đúng prev/next và sentinel | Dùng API thư viện, ít lỗi cài đặt hơn |

Đừng mặc định mọi ngôn ngữ triển khai deque bằng đúng một mảng vòng. Ví dụ một thư viện có thể dùng **các khối chứa phần tử nối với nhau** để giảm số lần sao chép và giữ thao tác hai đầu nhanh. Cách tổ chức vật lý là chi tiết triển khai; **hợp đồng trừu tượng** vẫn là bốn phép trên hai đầu.

Trong Python, **collections.deque** thích hợp khi cần nhiều **appendleft/popleft**; **list** thường đơn giản hơn và cho truy cập giữa theo chỉ mục O(1) nếu chủ yếu thao tác ở cuối hay cần truy cập ngẫu nhiên.

## 12. Deque giới hạn độ dài và chính sách khi đầy

Một **deque có capacity cố định** cần xác định chuyện gì xảy ra khi thêm vào lúc đầy:

1. **Từ chối/ngoại lệ:** không thêm phần tử; phù hợp khi không được mất dữ liệu.
2. **Chặn đợi còn chỗ:** dùng trong thiết kế queue đồng thời/backpressure.
3. **Bỏ phần tử phía đối diện:** giữ lại một cửa sổ các mục mới nhất theo chính sách.
4. **Loại bớt phần tử theo quy tắc nghiệp vụ khác:** cần đặc tả riêng; không còn là hành vi deque chung mặc định.

Python hỗ trợ **deque(maxlen=k)**. Khi deque đã đầy, **append ở phải** sẽ tự bỏ phần tử trái nhất; **appendleft ở trái** sẽ tự bỏ phần tử phải nhất.

~~~python
from collections import deque

recent = deque(["A", "B", "C"], maxlen=3)

recent.append("D")
assert list(recent) == ["B", "C", "D"]

recent.appendleft("Z")
assert list(recent) == ["Z", "B", "C"]
~~~

Đây là **chính sách mất dữ liệu có chủ đích**. Nó hữu ích cho lịch sử **k** sự kiện gần nhất, nhưng **không phù hợp** với hàng đợi giao dịch nếu mọi mục phải được xử lý. Nếu nghiệp vụ cần báo lỗi thay vì loại tự động, không thể dùng **maxlen** rồi mặc định mọi phần tử đều còn.

**Phân biệt:** độ dài tối đa được khai báo trong API không nhất thiết bằng **capacity bộ nhớ nội bộ hiện tại**. Một cấu trúc có thể giữ khối lưu trữ dự phòng hoặc dùng biểu diễn khác.

## 13. Ứng dụng 1: xử lý BFS theo thứ tự FIFO

Thuật toán **BFS** (*breadth-first search*) trên đồ thị cần hàng đợi để xử lý các đỉnh theo từng lớp khoảng cách số cạnh. Deque có thể làm queue bằng hai thao tác:

- **append(vertex)**: đưa đỉnh mới được phát hiện vào cuối.
- **popleft()**: lấy đỉnh chờ lâu nhất ở đầu.

~~~python
from collections import deque

def bfs_order(adjacency, start):
    if start not in adjacency:
        raise KeyError("Đỉnh bắt đầu không tồn tại")

    visited = {start}
    waiting = deque([start])
    order = []

    while waiting:
        vertex = waiting.popleft()
        order.append(vertex)
        for neighbor in adjacency[vertex]:
            if neighbor not in visited:
                visited.add(neighbor)
                waiting.append(neighbor)

    return order


graph = {
    "A": ["B", "C"],
    "B": ["A", "D"],
    "C": ["A"],
    "D": ["B"],
}
assert bfs_order(graph, "A") == ["A", "B", "C", "D"]
~~~

Giả định danh sách kề hợp lệ và mỗi đỉnh được đánh dấu **ngay khi thêm vào queue**, mỗi đỉnh được đưa vào/lấy ra tối đa một lần. BFS trên danh sách kề có độ phức tạp **O(V + E)** thời gian và O(V) bộ nhớ cho visited và hàng đợi, ngoài biểu diễn đồ thị.

**Tại sao không dùng Python list.pop(0)?** Nếu hàng đợi dài, pop(0) dịch các phần tử còn lại, khiến thao tác này O(n). Deque giữ việc lấy đầu hiệu quả, tránh tăng thêm chi phí dịch mảng trên từng đỉnh.

## 14. Ứng dụng 2: hàng đợi ưu tiên 0–1 bằng hai đầu

Trong **0–1 BFS**, các cạnh của đồ thị chỉ có trọng số **0 hoặc 1**. Deque được dùng để ưu tiên các đường đi có chi phí tăng **0** trước các đường đi có chi phí tăng **1**:

- Khi tìm được khoảng cách tốt hơn qua cạnh trọng số **0**, đưa đỉnh vào **đầu trái** bằng **appendleft**.
- Khi tìm được khoảng cách tốt hơn qua cạnh trọng số **1**, đưa đỉnh vào **cuối phải** bằng **append**.
- Luôn **popleft** để xử lý ứng viên kế tiếp.

~~~text
Đang xử lý u có dist[u] = d:

u --0--> v:  dist[v] có thể là d       -> appendleft(v)
u --1--> w:  dist[w] có thể là d + 1   -> append(w)

Deque ưu tiên các ứng viên gần hơn trước,
không cần một min-heap tổng quát cho hai mức chi phí 0/1.
~~~

Một ví dụ có xử lý bản ghi lỗi thời bằng cách lưu khoảng cách đi kèm:

~~~python
from collections import deque

def zero_one_bfs(adj, source):
    if source not in adj:
        raise KeyError("Đỉnh nguồn không tồn tại")

    dist = {vertex: float("inf") for vertex in adj}
    dist[source] = 0
    pending = deque([(source, 0)])

    while pending:
        vertex, known_distance = pending.popleft()
        if known_distance != dist[vertex]:
            continue  # Bản ghi lỗi thời do có đường đi tốt hơn.

        for neighbor, weight in adj[vertex]:
            if weight not in (0, 1):
                raise ValueError("0-1 BFS chỉ hỗ trợ trọng số 0 hoặc 1")
            candidate = known_distance + weight
            if candidate < dist[neighbor]:
                dist[neighbor] = candidate
                if weight == 0:
                    pending.appendleft((neighbor, candidate))
                else:
                    pending.append((neighbor, candidate))
    return dist


weighted = {
    "A": [("B", 1), ("C", 0)],
    "B": [("D", 0)],
    "C": [("B", 0), ("D", 1)],
    "D": [],
}
assert zero_one_bfs(weighted, "A")["D"] == 0
~~~

Trong ví dụ, có đường **A → C → B → D** với tổng trọng số 0. Deque phù hợp vì có đúng hai mức chi phí cạnh; với trọng số không âm bất kỳ, thuật toán **Dijkstra với priority queue/heap** thường là lựa chọn tổng quát hơn.

**Bất biến của 0–1 BFS** khác queue FIFO thông thường: thêm trái có chủ đích để giữ ứng viên khoảng cách nhỏ hơn ở phía đầu. Vì vậy deque ở đây không còn vận hành theo thứ tự đến trước-ra trước tuyệt đối.

## 15. Ứng dụng 3: cực đại cửa sổ trượt bằng monotonic deque

Cho mảng **a** và một cửa sổ liên tiếp gồm **k** phần tử. Bài toán: với mỗi cửa sổ, trả về **giá trị lớn nhất**.

Ví dụ:

~~~text
a = [1, 3, -1, -3, 5, 3, 6, 7], k = 3

[ 1,  3, -1] -> 3
[ 3, -1, -3] -> 3
[-1, -3,  5] -> 5
[-3,  5,  3] -> 5
[ 5,  3,  6] -> 6
[ 3,  6,  7] -> 7

Kết quả: [3, 3, 5, 5, 6, 7]
~~~

Nếu lấy **max(a[i:i+k])** riêng cho mỗi cửa sổ, có thể mất O(nk) thời gian. Một **monotonic deque** lưu **chỉ mục** các ứng viên có giá trị **giảm dần từ trái sang phải**.

Với mỗi chỉ mục **right** mới:

1. **popleft** những chỉ mục đã nằm ngoài cửa sổ: **index ≤ right − k**.
2. **pop** ở phía phải những ứng viên có giá trị **≤ a[right]**, vì phần tử mới vừa lớn hơn/bằng, vừa xuất hiện muộn hơn, nên ứng viên cũ không thể là cực đại cho những cửa sổ về sau còn chứa phần tử mới.
3. **append(right)**.
4. Khi đã có đủ k mục, cực đại nằm ở **a[dq[0]]**.

~~~python
from collections import deque

def sliding_window_max(a, k):
    if not (1 <= k <= len(a)):
        raise ValueError("k không hợp lệ")

    candidates = deque()  # Lưu chỉ mục, không lưu giá trị.
    result = []

    for right, value in enumerate(a):
        # Bỏ những vị trí đã ra ngoài cửa sổ.
        while candidates and candidates[0] <= right - k:
            candidates.popleft()

        # Giữ giá trị ứng viên giảm dần từ trái sang phải.
        while candidates and a[candidates[-1]] <= value:
            candidates.pop()

        candidates.append(right)

        if right >= k - 1:
            result.append(a[candidates[0]])

    return result


nums = [1, 3, -1, -3, 5, 3, 6, 7]
assert sliding_window_max(nums, 3) == [3, 3, 5, 5, 6, 7]
~~~

### Vì sao tổng thời gian vẫn O(n) dù có while?

Mỗi chỉ mục được **append đúng một lần**. Nó có thể bị **pop** từ phía phải hoặc **popleft** khi hết hạn, nhưng sau khi rời deque sẽ **không quay lại**. Do đó tổng số lần loại chỉ mục không vượt n; toàn bộ thuật toán chạy **O(n)** thời gian, bộ nhớ phụ **O(k)** cho deque (ngoài mảng kết quả).

Đây là ví dụ điển hình trong đó **cả bốn phép ở hai đầu đều có giá trị**: thêm phần tử mới ở phải, xóa ứng viên kém ở phải, xóa ứng viên hết hạn ở trái, và xem cực đại ở trái.

**Lưu ý:** monotonic deque không giữ **mọi phần tử** của cửa sổ. Nó giữ một **tập ứng viên có bất biến riêng**; không thể thay nó bằng một queue FIFO đơn thuần rồi đòi trả cực đại O(1) mà không có thông tin bổ sung.

## 16. Ứng dụng 4: đọc từ hai đầu và kiểm tra đối xứng

Một tình huống đơn giản là **so sánh phần tử đầu và cuối** của một dãy, rồi bỏ hai phần tử ấy. Ví dụ kiểm tra một dãy token đối xứng:

~~~python
from collections import deque

def is_symmetric(tokens):
    work = deque(tokens)
    while len(work) > 1:
        if work.popleft() != work.pop():
            return False
    return True


assert is_symmetric(["A", "B", "C", "B", "A"])
assert not is_symmetric(["A", "B", "C"])
assert is_symmetric([])
~~~

Hàm dùng **O(n) thời gian, O(n) bộ nhớ** vì tạo deque từ dữ liệu vào, sau đó lấy lần lượt hai đầu. Nếu nguồn đã là một mảng có truy cập chỉ mục O(1), hai con trỏ **left/right** có thể thực hiện cùng phép kiểm tra bằng **O(1) bộ nhớ phụ**, không cần deque mới.

Với **chuỗi Unicode hiển thị**, “đối xứng theo ký tự” cần làm rõ đơn vị so sánh là byte, code point hay grapheme. Ví dụ trên kiểm tra **đối xứng của các token đã được cung cấp**, không tự giải quyết chuẩn hóa Unicode.

## 17. Lỗi điển hình khi cài đặt và sử dụng deque

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dùng **list.pop(0)** cho hàng đợi lớn | Dịch nhiều phần tử, chi phí có thể O(n) mỗi lượt | Dùng deque hoặc buffer vòng phù hợp. |
| Nhầm **front** với chỉ mục vật lý 0 | Trả sai phần tử sau khi head đã dịch | Dùng **head** và ánh xạ modulo. |
| Nhầm **back** với ô vật lý cuối buffer | Lấy sai khi dữ liệu vòng qua cuối | Dùng **(head + size − 1) mod capacity**. |
| Quên tăng/giảm size | Rỗng/đầy hoặc vị trí thêm kế tiếp sai | Đặt bất biến **0 ≤ size ≤ capacity**. |
| Không chép theo thứ tự logic khi tăng capacity | Dãy bị đảo hoặc bị xáo sau resize | Sao chép theo i từ 0 đến size−1, đặt head mới = 0. |
| Quên dọn ô vừa popleft/pop | Giữ tham chiếu đối tượng đã xóa | Gán trạng thái rỗng cho đúng ô vật lý. |
| Coi **head == tail** luôn là rỗng | Có thể nhầm trường hợp đầy | Dùng size/cờ hoặc quy ước chừa một ô nhất quán. |
| Quên cập nhật **prev** ở danh sách đôi | Hỏng thao tác xóa đầu/cuối sau đó | Kiểm tra liên kết hai chiều sau mỗi phép. |
| Đưa sentinel vào dữ liệu trả về | Duyệt sai hoặc trả giá trị giả khi rỗng | Dừng duyệt tại sentinel; không tính sentinel vào size. |
| Dùng **maxlen** mà không hiểu cơ chế bỏ phần tử cũ | Mất mục đáng lẽ phải xử lý | Chỉ dùng loại tự động khi nghiệp vụ chấp nhận. |
| Tưởng deque có thể tìm min/max O(1) chỉ vì có hai đầu | Nhầm truy cập đầu/cuối với truy vấn theo giá trị | Dùng monotonic deque/metadata hoặc cấu trúc ưu tiên đúng đặc tả. |
| Giả định mọi phép nhiều bước đều an toàn đồng thời | Dữ liệu thay đổi giữa kiểm tra và thao tác | Xem cam kết thread-safety của API, dùng đồng bộ nếu cần. |

## 18. Kiểm thử bốn phép và bất biến

Để kiểm thử một deque tự cài, hãy đối chiếu với **một danh sách làm mô hình tham chiếu**. Mô hình có thể O(n) ở phía trái nhưng dễ hiểu và phù hợp làm kiểm thử:

~~~python
def check_deque(operations):
    actual = CircularDeque(initial_capacity=2)
    reference = []

    for operation in operations:
        action = operation[0]

        if action == "add_front":
            actual.appendleft(operation[1])
            reference.insert(0, operation[1])
        elif action == "add_back":
            actual.append(operation[1])
            reference.append(operation[1])
        elif action == "remove_front":
            if reference:
                assert actual.popleft() == reference.pop(0)
        elif action == "remove_back":
            if reference:
                assert actual.pop() == reference.pop()
        else:
            raise ValueError("Thao tác không hỗ trợ")

        assert len(actual) == len(reference)
        assert actual.to_list() == reference
        assert actual.is_empty() == (len(reference) == 0)


check_deque([
    ("add_back", "A"),
    ("add_front", "B"),
    ("add_back", "C"),
    ("add_front", "D"),   # Có thể kích hoạt resize.
    ("remove_front",),
    ("add_back", None),   # Payload None hợp lệ.
    ("remove_back",),
    ("remove_front",),
    ("add_front", "Z"),
    ("remove_back",),
    ("remove_front",),
    ("remove_back",),
])
~~~

**Các trường hợp bắt buộc thử:**

- Deque rỗng → thêm một phần tử ở trái/phải → lấy ở chính đầu hoặc đầu đối diện → rỗng.
- Thêm liên tục **C + 1** phần tử để bắt buộc tăng capacity.
- Dịch **head** qua ô cuối về 0 nhiều lần.
- Trộn **appendleft**, **append**, **popleft**, **pop** để dãy logic nhiều lần vòng qua cuối.
- Thêm **None**, giá trị 0, giá trị trùng; không được hiểu chúng là “ô rỗng”.
- Với deque dùng sentinel: kiểm tra **sentinel.next.prev is sentinel**, **sentinel.prev.next is sentinel** và size đúng sau xóa phần tử cuối.
- Với deque bounded: thử trạng thái đầy theo **đúng chính sách nghiệp vụ** và xác nhận phần tử nào bị giữ/bị bỏ.

Không chỉ kiểm tra nội dung sau **một thao tác**. Một lỗi làm sai head/tail có thể chưa xuất hiện ngay, nhưng sẽ lộ ra sau vài lượt thêm/lấy xen kẽ.

## 19. Khi nào nên chọn deque thay vì cấu trúc khác?

| Tải công việc | Lựa chọn nên cân nhắc | Lý do |
| --- | --- | --- |
| Chỉ thêm và lấy ở cuối | **Mảng động/stack** | API đơn giản, truy cập cuối hiệu quả. |
| Chỉ enqueue ở phải và dequeue ở trái | **Queue**, thường có thể cài bằng deque | Bảo toàn FIFO; không cần công khai hai phép còn lại. |
| Thường xuyên thêm và lấy ở **cả hai đầu** | **Deque** | Bốn thao tác đầu/cuối hiệu quả. |
| Truy cập ngẫu nhiên giữa dãy theo chỉ mục | **Mảng/mảng động** | Thường O(1) tại mọi chỉ mục; Python deque kém phù hợp cho truy cập giữa thường xuyên. |
| Chèn/xóa tại nút bất kỳ **đã có tham chiếu** | **Danh sách liên kết đôi** | Nối lại nút O(1), nhưng tìm nút vẫn có thể O(n). |
| Lấy phần tử có **ưu tiên nhỏ nhất/lớn nhất** | **Heap/priority queue** | Thao tác theo ưu tiên, không theo hai đầu dãy. |
| Tìm chính xác theo khóa | **Bảng băm** | Tra cứu khóa kỳ vọng O(1) với các giả định phù hợp. |
| Duyệt đồ thị theo lớp | **Queue/deque + visited** | Quản lý thứ tự khám phá, còn biểu diễn quan hệ nằm ở đồ thị. |
| Duy trì max/min trên cửa sổ trượt | **Monotonic deque** | Duy trì các ứng viên cực trị ở hai phía trong O(n) tổng thời gian. |

Deque không thay thế mọi cấu trúc tuyến tính. Nếu cần **lấy mục ở giữa thường xuyên**, deque không nhất thiết mang lại lợi thế; nếu cần **truy vấn khóa**, bảng băm/cây phù hợp hơn; nếu cần **truy vấn cực trị theo ưu tiên**, heap hoặc cấu trúc hỗ trợ min/max theo yêu cầu thích hợp hơn.

## 20. Quy trình thiết kế deque cho một bài toán

1. **Chốt hợp đồng:** có cần cả bốn phép hay chỉ queue/stack? Có cần peek, duyệt, truy cập chỉ mục, giới hạn độ dài?
2. **Chọn quy tắc hai đầu:** front/left và back/right nghĩa là gì? Có chính sách thứ tự đặc biệt như monotonic deque hay 0–1 BFS không?
3. **Xác định tình huống rỗng/đầy:** ném lỗi, trả kết quả tùy chọn, chặn chờ hoặc loại mục cũ? Không được chọn ngầm.
4. **Chọn biểu diễn:** mảng vòng nếu muốn dữ liệu gần nhau và truy cập chỉ mục; danh sách liên kết đôi nếu ưu tiên cấp phát từng nút và cập nhật hai đầu; thư viện sẵn có khi không cần tự viết.
5. **Viết bất biến:** size/head/capacity và công thức modulo, hoặc prev/next/sentinel trong danh sách đôi.
6. **Kiểm tra dọn tham chiếu và vòng đời:** khi remove, phần tử bị loại không nên bị buffer/nút thừa giữ lại.
7. **Phân tích chi phí:** O(1) ở hai đầu, **O(1) phân bổ** nếu resize; bộ nhớ theo n/capacity và tác động của các đợt tăng đột ngột.
8. **Kiểm thử chuỗi thao tác:** rỗng → một phần tử → rỗng, đi qua biên buffer, resize giữa các lượt addleft, duplicate và chính sách bounded.

### Câu hỏi tự kiểm tra

1. Bốn phép cập nhật chủ chốt của deque là gì? Mỗi phép tác động ở phía nào và trả về điều gì?
2. Vì sao deque không mặc nhiên là queue FIFO nếu ứng dụng có sử dụng **appendleft**?
3. Với deque logic [A, B, C], lần lượt **appendleft(X)**, **pop()**, **popleft()** cho kết quả gì và dãy còn lại thế nào?
4. Trong buffer vòng dung lượng 8, **head = 6**, **size = 4**. Bốn phần tử logic nằm ở các chỉ mục vật lý nào? Vị trí thêm phải tiếp theo ở đâu?
5. Vì sao tăng capacity bằng cách sao chép buffer vật lý rồi đặt head = 0 có thể làm sai thứ tự?
6. Vì sao các phép add ở hai đầu có thể là **O(1) phân bổ** dù đôi lúc một lần mở rộng phải sao chép O(n) phần tử?
7. Trong danh sách liên kết đơn có head/tail, vì sao **remove_back** thường O(n)? Thêm prev cải thiện điều gì?
8. Khi deque dùng **maxlen** đã đầy, **append** sẽ loại mục nào? Tình huống nghiệp vụ nào không được phép dùng cơ chế đó?
9. Monotonic deque lưu **giá trị hay chỉ mục** trong ví dụ cửa sổ trượt? Vì sao tổng số lần pop/popleft vẫn O(n)?
10. Khi nào một deque có thể thay queue, khi nào nên dùng heap thay deque?

**Ghi nhớ:** deque biểu diễn một **dãy có hai đầu thao tác được**, với bốn phép **thêm trái, thêm phải, lấy trái, lấy phải**. Mảng vòng dùng **head, size, modulo** để cập nhật ở hai phía mà không dịch toàn bộ dữ liệu; danh sách liên kết đôi dùng **prev/next và head/tail hoặc sentinel** để nối, tách nút ở hai đầu. Cả hai hướng có thể cho O(1) mỗi thao tác đầu/cuối trong mô hình phù hợp (thêm bằng mảng động thường là O(1) phân bổ). Chọn deque khi tải thực sự cần hai đầu, và luôn giữ đúng **thứ tự logic, trạng thái rỗng/đầy, bất biến liên kết và vòng đời phần tử**.
