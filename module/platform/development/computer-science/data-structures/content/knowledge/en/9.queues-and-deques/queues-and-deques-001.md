# Kiểu dữ liệu trừu tượng FIFO và các phép thêm–lấy

Hãy tưởng tượng một quầy tiếp nhận yêu cầu: người đến trước được phục vụ trước, người đến sau đứng ở cuối hàng. **Hàng đợi (queue)** mô hình hóa chính quy tắc ấy trong chương trình. Thao tác thêm phần tử vào cuối gọi là **enqueue**; thao tác lấy và loại bỏ phần tử ở đầu gọi là **dequeue**. Quy tắc này có tên **FIFO — First In, First Out**: vào trước, ra trước.

Điều quan trọng là FIFO mô tả **hành vi của kiểu dữ liệu trừu tượng (ADT)**, không bắt buộc một cách bố trí bộ nhớ duy nhất. Ta có thể cài hàng đợi bằng mảng vòng, danh sách liên kết, deque hoặc một cấu trúc lưu trữ khác. Mỗi biểu diễn cần bảo đảm cùng thứ tự đầu ra, nhưng có thể khác về dung lượng, chi phí cấp phát, độ phức tạp thao tác và khả năng dùng đồng thời.

Bài học thuộc chương **Hàng đợi và deque** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng cấu trúc dữ liệu qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**; chú trọng bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp với từng bài toán. Bài này đi từ đặc tả FIFO đến các phép thêm–lấy, cài đặt, kiểm chứng bất biến và ứng dụng thực tế.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **ADT queue** với cách triển khai cụ thể và phát biểu đúng quy tắc FIFO.
2. Mô tả `enqueue`, `dequeue`, `peek/front`, `is_empty` và `size`, gồm điều kiện trước–sau.
3. Phân biệt **front/head** với **rear/back/tail**, xử lý đúng hàng đợi rỗng hoặc chỉ có một phần tử.
4. Mô phỏng một chuỗi thao tác và xác định chính xác phần tử bị lấy ra ở từng bước.
5. Cài FIFO bằng **mảng vòng (circular buffer)** và bằng **danh sách liên kết đầu–cuối**, đồng thời nêu bất biến của mỗi cách.
6. Giải thích vì sao `list.pop(0)` thường O(n), trong khi `deque.popleft()` hoặc dequeue trên mảng vòng có thể O(1).
7. Phân biệt queue FIFO, **deque** (hàng đợi hai đầu), stack LIFO và priority queue.
8. Sử dụng queue để duyệt đồ thị theo **BFS**, đồng thời nhận diện yêu cầu về giới hạn dung lượng và đồng bộ trong hệ thống thực tế.

## 2. ADT là gì và FIFO cam kết điều gì?

### 2.1. Kiểu dữ liệu trừu tượng mô tả hành vi

**Kiểu dữ liệu trừu tượng (Abstract Data Type — ADT)** quy định chương trình có thể thực hiện những thao tác nào và kết quả phải thỏa các điều kiện gì. ADT **không** nhất thiết quy định rằng dữ liệu phải nằm trên heap memory, trong mảng hay trong các nút có con trỏ.

Với queue, trạng thái logic là một dãy hữu hạn theo thứ tự:

\[
Q = [x_0, x_1, \ldots, x_{n-1}]
\]

Trong đó:

- `x_0` ở **đầu hàng** (`front`): là phần tử sẽ được lấy ra tiếp theo.
- `x_{n-1}` ở **cuối hàng** (`rear`): là phần tử được thêm gần đây nhất còn trong queue.
- `n` là số phần tử hiện có, hay `size`.

Ví dụ:

~~~text
                 Lấy ra (dequeue)
                        ^
                        |
front                   |                        rear
  |                     |                          |
  v                     |                          v
[A] ------------------> [B] ---------------------->[C]
        thứ tự FIFO: A, rồi B, rồi C

Thêm vào cuối (enqueue D):
[A] -> [B] -> [C] -> [D]
~~~

Mũi tên ở đây minh họa thứ tự logic, **không bắt buộc là con trỏ `next`**. Khi queue lưu bằng mảng vòng, hai phần tử kề nhau về mặt logic thậm chí có thể nằm ở hai đầu khác nhau của vùng nhớ.

### 2.2. Bất biến FIFO

Giả sử hai phần tử A và B được thêm lần lượt, A trước B, và cả hai vẫn ở trong cùng một queue FIFO. **Không thể dequeue B trước A** nếu không có thao tác đặc biệt ngoài giao diện FIFO như xóa trực tiếp A, đổi thứ tự hoặc ưu tiên phần tử.

Một cách diễn đạt chính xác:

> Trong những phần tử còn ở queue, phần tử được enqueue sớm hơn luôn nằm trước phần tử được enqueue muộn hơn.

FIFO **không** yêu cầu giá trị phần tử tăng dần hay giảm dần. Nếu thêm `[7, 2, 9]`, thứ tự lấy là `7, 2, 9`, không phải `2, 7, 9`.

FIFO cũng **không** có nghĩa “mọi công việc chắc chắn hoàn thành theo thứ tự”. Một hệ thống có nhiều worker có thể dequeue theo thứ tự FIFO nhưng các công việc hoàn tất theo thời gian khác nhau. FIFO của ADT chỉ cam kết **thứ tự lấy phần tử từ hàng đợi**.

### 2.3. Ví dụ từng thao tác

Ban đầu queue rỗng:

~~~text
enqueue(A)      [A]
enqueue(B)      [A, B]
enqueue(C)      [A, B, C]
dequeue() -> A  [B, C]
enqueue(D)      [B, C, D]
peek() -> B     [B, C, D]   (không xóa B)
dequeue() -> B  [C, D]
dequeue() -> C  [D]
dequeue() -> D  []
~~~

Tại bước `peek()`, trạng thái giữ nguyên. Đây là khác biệt quan trọng giữa **xem phần tử đầu** và **lấy phần tử đầu ra khỏi queue**.

## 3. Các phép toán cơ bản và hợp đồng trước–sau

Một queue có thể được mô tả qua các phép:

| Phép toán | Mục đích | Trạng thái logic sau thao tác |
| --- | --- | --- |
| `enqueue(x)` | Thêm x vào cuối queue | `[a,b] → [a,b,x]` |
| `dequeue()` | Loại bỏ và thường trả phần tử đầu | `[a,b] → [b]`, trả a |
| `peek()` hoặc `front()` | Xem phần tử đầu, không xóa | `[a,b] → [a,b]`, trả a |
| `is_empty()` | Kiểm tra queue không chứa phần tử | Trả `True` khi size = 0 |
| `size()` / `len(q)` | Lấy số phần tử đang có | Không thay đổi trạng thái |
| `is_full()` | Kiểm tra đã hết dung lượng | Chỉ có ý nghĩa rõ ràng khi queue có capacity hữu hạn |

Tên phương thức thay đổi tùy ngôn ngữ/thư viện. Có nơi `offer` biểu thị thử thêm và trả kết quả thành công/thất bại, `poll` thử lấy nhưng trả dấu hiệu rỗng, còn `remove` hoặc `dequeue` có thể ném ngoại lệ nếu rỗng. **Không được tự suy ra quy tắc xử lý lỗi từ cái tên**; phải đọc hợp đồng API.

### 3.1. Đặc tả enqueue

Tiền điều kiện với queue **không giới hạn về mặt logic** là có một phần tử x hợp lệ. Với queue có capacity cố định C, còn cần `size < C`.

Nếu trạng thái cũ là `Q = [a_0, ..., a_{n-1}]`, thì sau khi thêm thành công:

\[
Q' = [a_0, ..., a_{n-1}, x],
\qquad size' = size+1.
\]

Các phần tử cũ giữ nguyên thứ tự tương đối. Nếu cấp phát hoặc thêm phần tử thất bại, một cài đặt đúng cần có **chính sách thất bại rõ ràng**, thường giữ queue không đổi thay vì làm mất dữ liệu.

### 3.2. Đặc tả dequeue

Với queue không rỗng `Q = [a_0,a_1,\ldots,a_{n-1}]`, thao tác thành công trả `a_0` và tạo:

\[
Q'=[a_1,\ldots,a_{n-1}],
\qquad size'=size-1.
\]

Nó **không** lấy phần tử được thêm gần đây nhất. Khi queue rỗng, không có `a_0` để lấy; API phải quy định sẽ **ném lỗi**, trả một giá trị đặc biệt, hay **chờ phần tử đến** (trong hàng đợi đồng bộ).

### 3.3. Đặc tả peek

Với queue không rỗng, `peek` trả `a_0` và **không đổi** `Q`, `size` hay thứ tự.

Nếu queue rỗng, `peek` cũng phải có chính sách rõ ràng, thường ném lỗi hoặc trả dấu hiệu rỗng. Trả `None` làm dấu hiệu rỗng chỉ an toàn nếu `None` không thể là giá trị hợp lệ của phần tử; nếu queue được phép chứa `None`, kết quả này trở nên mơ hồ.

### 3.4. Kiểm tra rỗng và đầy

`is_empty()` phải phản ánh `size == 0`. Trong buffer giới hạn C, `is_full()` tương đương `size == C`.

**Rỗng** và **đầy** là hai khái niệm khác nhau:

- Queue rỗng: chưa có phần tử chờ lấy.
- Queue đầy: không còn chỗ dự trữ theo giới hạn hiện tại.
- Một queue có thể rỗng nhưng vẫn sở hữu một buffer đã cấp phát.
- Queue mở rộng động có thể đầy buffer hiện tại nhưng còn khả năng cấp phát vùng mới; queue giới hạn cố định thì phải từ chối hoặc chờ.

## 4. Mô phỏng và kiểm tra quy tắc FIFO

Trước khi chọn cấu trúc dữ liệu, hãy mô phỏng chuỗi thao tác như một dãy logic:

| Bước | Thao tác | Kết quả trả về | Queue sau bước |
| --- | --- | --- | --- |
| 0 | Khởi tạo | — | `[]` |
| 1 | `enqueue(4)` | — | `[4]` |
| 2 | `enqueue(1)` | — | `[4,1]` |
| 3 | `peek()` | `4` | `[4,1]` |
| 4 | `enqueue(7)` | — | `[4,1,7]` |
| 5 | `dequeue()` | `4` | `[1,7]` |
| 6 | `enqueue(2)` | — | `[1,7,2]` |
| 7 | `dequeue()` | `1` | `[7,2]` |
| 8 | `dequeue()` | `7` | `[2]` |
| 9 | `dequeue()` | `2` | `[]` |

Thứ tự những phần tử đã bị lấy ra là **4, 1, 7, 2**. Không được thay thứ tự đó bằng giá trị nhỏ nhất trước hay phần tử vào gần nhất trước.

Một cách kiểm tra tính đúng đắn ở mức ADT là so sánh việc cài đặt với **mô hình dãy logic**: mọi `enqueue` thêm vào bên phải mô hình, mọi `dequeue` lấy từ bên trái, và `peek` phải trả phần tử bên trái mà không làm thay đổi mô hình.

## 5. Vì sao cài bằng Python list theo cách ngây thơ có thể chậm?

Một cách cài đặt dễ nghĩ tới:

~~~python
queue = []

queue.append("A")
queue.append("B")
queue.append("C")

assert queue.pop(0) == "A"
assert queue == ["B", "C"]
~~~

Kết quả **đúng về FIFO**. Tuy nhiên, `list` trong Python là mảng động các tham chiếu. Khi `pop(0)` xóa phần tử đầu, các tham chiếu còn lại thường phải **dịch sang trái một ô**, nên `pop(0)` có chi phí **O(n)** trong trường hợp điển hình/xấu nhất với n phần tử.

Tương tự, `list.insert(0, x)` thường O(n) do dịch các phần tử. `list.append(x)` thường O(1) khấu hao, nhưng điều đó **không biến `pop(0)` thành O(1)**.

Nếu có n phần tử và cứ lấy đầu cho tới hết:

\[
(n-1)+(n-2)+\cdots+1=\Theta(n^2)
\]

là tổng số lượt dịch phần tử trong mô hình mảng liên tiếp. Vì thế, nếu FIFO cần enqueue/dequeue liên tục trên dữ liệu lớn, hãy chọn biểu diễn không phải dịch toàn bộ phần tử khi lấy đầu.

Một cách sử dụng tốt hơn trong Python là `collections.deque`.

## 6. Cài queue FIFO bằng collections.deque

`deque` viết tắt của **double-ended queue** — cấu trúc cho phép thêm và lấy ở **cả hai đầu**. Muốn dùng nó như queue FIFO, ta **quy ước cố định** thêm ở phải bằng `append` và lấy ở trái bằng `popleft`.

~~~python
from collections import deque

q = deque()

q.append("A")       # enqueue A vào cuối
q.append("B")       # enqueue B vào cuối
q.append("C")       # enqueue C vào cuối

assert q[0] == "A"  # xem phần tử đầu; không xóa
assert len(q) == 3

assert q.popleft() == "A"
assert q.popleft() == "B"

q.append("D")
assert list(q) == ["C", "D"]

assert q.popleft() == "C"
assert q.popleft() == "D"
assert len(q) == 0
~~~

Với deque của Python, các thao tác `append` và `popleft` ở hai đầu được thiết kế để có chi phí **O(1)**. `len(q)` cũng O(1); xem phần tử đầu bằng `q[0]` có chi phí O(1). Truy cập vào **vị trí giữa** của deque không có cùng lợi thế O(1) như truy cập chỉ số mảng động: deque không nhằm tối ưu `q[i]` cho i bất kỳ.

Nếu dùng:

~~~python
from collections import deque

q = deque(["A", "B"])
assert q.pop() == "B"  # Lấy phía phải: giống hành vi stack.
assert q.popleft() == "A"
~~~

thì `pop()` lấy **cuối**, không phải đầu. Đây là thao tác hợp lệ của deque nhưng **không phù hợp với cách sử dụng FIFO đang quy ước**. Đừng nhầm deque (cấu trúc hai đầu) với dequeue (phép lấy đầu của queue).

### 6.1. Xử lý queue rỗng

Trong Python, `deque.popleft()` trên deque rỗng ném `IndexError`. Với queue rỗng, truy cập `q[0]` cũng ném lỗi:

~~~python
from collections import deque

q = deque()

if q:
    first = q.popleft()
else:
    first = None  # Chỉ là chính sách xử lý của ví dụ.
~~~

Lưu ý `None` hoàn toàn có thể là **phần tử hợp lệ** được enqueue vào một deque Python. Vì vậy trong API thư viện của bạn, việc trả `None` để biểu thị rỗng chỉ nên dùng nếu hợp đồng nghiêm cấm phần tử `None`, hoặc có thêm cờ trạng thái phân biệt.

### 6.2. maxlen không phải hàng đợi “chờ đến khi có chỗ”

Deque Python có tùy chọn `maxlen`. Khi deque có `maxlen` đã đầy, thao tác `append` có thể **tự loại bỏ phần tử ở đầu đối diện**:

~~~python
from collections import deque

recent = deque(maxlen=3)
recent.extend(["A", "B", "C"])
recent.append("D")

assert list(recent) == ["B", "C", "D"]
~~~

Đây là hành vi thích hợp cho **cửa sổ giữ N mục gần nhất**, nhưng **không tương đương queue giới hạn dung lượng phải bảo toàn mọi mục hoặc từ chối/chờ khi đầy**. Nếu làm hệ thống giao việc không được mất nhiệm vụ, không nên dùng `deque(maxlen=C)` mà không chủ ý chấp nhận chính sách bỏ dữ liệu cũ.

## 7. Cài FIFO bằng mảng vòng (circular buffer)

### 7.1. Lý do phải xoay vòng

Giả sử có buffer với capacity C = 5. Sau khi enqueue ba phần tử:

~~~text
Chỉ số: 0   1   2   3   4
       +---+---+---+---+---+
       | A | B | C |   |   |
       +---+---+---+---+---+
         ^
       front = 0, size = 3
~~~

Nếu dequeue A rồi B, hai ô đầu có thể sử dụng lại:

~~~text
Chỉ số: 0   1   2   3   4
       +---+---+---+---+---+
       |   |   | C |   |   |
       +---+---+---+---+---+
                 ^
               front = 2, size = 1
~~~

Enqueue D, E, F, G:

~~~text
Chỉ số: 0   1   2   3   4
       +---+---+---+---+---+
       | F | G | C | D | E |
       +---+---+---+---+---+

front = 2, size = 5, capacity = 5
Thứ tự LOGIC từ front: C, D, E, F, G
~~~

Thứ tự vật lý `[F,G,C,D,E]` **không** phải thứ tự FIFO. Mảng vòng dùng chỉ số modulo để tiếp tục từ ô cuối quay về ô đầu, không cần dịch toàn bộ phần tử khi dequeue.

### 7.2. Bất biến và công thức chỉ số

Giữ ba trạng thái:

- `data`: mảng có **C ô**.
- `front`: chỉ số vật lý của phần tử **đầu queue**, khi không rỗng.
- `size`: số phần tử logic hiện có.

Bất biến:

\[
0\le size\le C,\qquad 0\le front<C,\qquad C>0.
\]

Vị trí của phần tử logic thứ i tính từ đầu hàng là:

\[
\operatorname{physical}(i) = (front+i)\bmod C,
\qquad 0\le i<size.
\]

Vị trí ghi enqueue tiếp theo khi chưa đầy là:

\[
rear_{\text{next}}=(front+size)\bmod C.
\]

Khi dequeue một phần tử, cập nhật:

\[
front'=(front+1)\bmod C,\qquad size'=size-1.
\]

Không cần dùng một biến rear riêng nếu đã có `front`, `size` và C. Một số cách cài khác giữ cả `head` và `tail` cùng số lượng hoặc một ô trống dự phòng để phân biệt **rỗng** với **đầy**. Không có một công thức duy nhất áp dụng cho mọi lựa chọn metadata.

### 7.3. Mã Python minh họa queue cố định dung lượng

Ví dụ sau cho phép enqueue **mọi giá trị Python, kể cả `None`**. Giá trị `None` ở ô chưa dùng chỉ là lựa chọn xóa tham chiếu để thu hồi đối tượng sớm; **`size` mới là dữ liệu quyết định ô nào hợp lệ**.

~~~python
class RingQueue:
    def __init__(self, capacity):
        if not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity phải là số nguyên dương")

        self._data = [None] * capacity
        self._front = 0
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self._size == 0

    def is_full(self):
        return self._size == len(self._data)

    def enqueue(self, value):
        if self.is_full():
            raise OverflowError("Hàng đợi đã đầy")

        capacity = len(self._data)
        rear = (self._front + self._size) % capacity
        self._data[rear] = value
        self._size += 1

    def peek(self):
        if self.is_empty():
            raise IndexError("Không thể peek hàng đợi rỗng")
        return self._data[self._front]

    def dequeue(self):
        if self.is_empty():
            raise IndexError("Không thể dequeue hàng đợi rỗng")

        value = self._data[self._front]
        self._data[self._front] = None
        self._front = (self._front + 1) % len(self._data)
        self._size -= 1
        return value

    def snapshot(self):
        """Chỉ dùng để minh họa: sao chép trạng thái logic O(size)."""
        capacity = len(self._data)
        return [
            self._data[(self._front + i) % capacity]
            for i in range(self._size)
        ]


q = RingQueue(3)

q.enqueue("A")
q.enqueue("B")
q.enqueue("C")
assert q.is_full()

assert q.dequeue() == "A"
q.enqueue("D")  # D được ghi vào ô vừa rỗng ở đầu buffer.

assert q.snapshot() == ["B", "C", "D"]
assert q.peek() == "B"

assert q.dequeue() == "B"
assert q.dequeue() == "C"
assert q.dequeue() == "D"
assert q.is_empty()

q.enqueue(None)
assert q.peek() is None
assert q.dequeue() is None
~~~

Đặc điểm:

- `enqueue`: **O(1)** với buffer C cố định khi còn chỗ.
- `dequeue`: **O(1)** khi có phần tử.
- `peek`, `is_empty`, `is_full`, `len`: **O(1)**.
- `snapshot`: **O(n)** thời gian và **O(n)** bộ nhớ cho bản sao n phần tử, không phải thao tác lõi của ADT.
- Bộ nhớ buffer: **O(C)**, đã được cấp khi khởi tạo.
- Khi đầy, ví dụ **ném OverflowError**; nó không tự mở rộng hoặc âm thầm ghi đè dữ liệu.

Nếu cần hàng đợi có thể tăng dung lượng, ta có thể cấp buffer lớn hơn và chép các phần tử theo **thứ tự logic từ front**, rồi đặt `front=0`. Với chính sách tăng capacity theo cấp số nhân, thêm nhiều lần có chi phí **O(1) khấu hao** nhưng **một lần mở rộng** vẫn có thể O(n). Phải phân biệt điều đó với buffer cố định ở trên, nơi mỗi thao tác thành công có số bước O(1) mà không mở rộng.

### 7.4. Chứng minh FIFO cho mảng vòng

Bất biến quan trọng là các phần tử ở vị trí logic `i = 0,1,...,size-1` giữ đúng thứ tự enqueue của những phần tử còn lại.

- Ban đầu `size=0`, bất biến đúng hiển nhiên.
- Khi enqueue, phần tử mới được ghi tại `(front+size)%C`, sau mọi phần tử logic đang có. Phần tử cũ không di chuyển; thứ tự không đổi.
- Khi dequeue, trả `data[front]` tức phần tử logic thứ 0, rồi tăng front modulo C. Dãy logic còn lại chính là dãy cũ bỏ phần tử đầu.
- Modulo chỉ biến đổi **vị trí vật lý**, không biến đổi thứ tự logic.

Vì vậy cả hai thao tác duy trì quy tắc FIFO. Không cần dịch các phần tử sau dequeue vì **front di chuyển**, thay vì nội dung các ô đều bị dịch.

## 8. Cài FIFO bằng danh sách liên kết đầu–cuối

Một cách khác là giữ liên kết giữa các nút và hai tham chiếu:

- `head` trỏ tới **nút đầu** (phần tử lấy tiếp theo).
- `tail` trỏ tới **nút cuối** (vị trí nối nút mới).
- `size` đếm số nút trong đường liên kết từ head tới tail.

~~~text
head                              tail
 |                                  |
 v                                  v
[A | next] -> [B | next] -> [C | None]
~~~

Enqueue nối nút mới sau tail; dequeue bỏ head rồi chuyển head tới `head.next`. Không cần dịch dãy phần tử.

### 8.1. Mã Python

~~~python
class Node:
    def __init__(self, value):
        self.value = value
        self.next = None


class LinkedQueue:
    def __init__(self):
        self.head = None
        self.tail = None
        self.size = 0

    def is_empty(self):
        return self.size == 0

    def enqueue(self, value):
        node = Node(value)

        if self.tail is None:
            self.head = node
            self.tail = node
        else:
            self.tail.next = node
            self.tail = node

        self.size += 1

    def peek(self):
        if self.head is None:
            raise IndexError("Hàng đợi rỗng")
        return self.head.value

    def dequeue(self):
        if self.head is None:
            raise IndexError("Hàng đợi rỗng")

        old_head = self.head
        self.head = old_head.next

        if self.head is None:
            self.tail = None

        old_head.next = None  # Tách liên kết nút đã lấy.
        self.size -= 1
        return old_head.value


q = LinkedQueue()
q.enqueue("A")
q.enqueue("B")
assert q.peek() == "A"
assert q.dequeue() == "A"
assert q.dequeue() == "B"
assert q.is_empty()
assert q.head is None and q.tail is None

q.enqueue("C")
assert q.dequeue() == "C"
assert q.size == 0
~~~

### 8.2. Bất biến quan trọng

Với danh sách liên kết đơn tuyến tính:

1. **Queue rỗng** khi và chỉ khi `head is None`, `tail is None`, `size == 0`.
2. **Queue không rỗng**: head và tail đều trỏ tới nút hợp lệ; đi theo `next` từ head tới tail phải gặp đúng `size` nút.
3. `tail.next is None`: đường liên kết **kết thúc** ở tail và không có chu trình.
4. Các nút xuất hiện theo đúng thứ tự enqueue của phần tử đang chờ.
5. Sau dequeue phần tử cuối cùng, phải đặt **cả head lẫn tail** về None. Nếu chỉ đổi head, tail cũ có thể làm hỏng lần enqueue tiếp theo.

Nếu có tail, enqueue không cần duyệt từ head tới cuối, nên có thể O(1) với giả định tạo một nút có chi phí hằng số. Nếu **chỉ lưu head** và phải duyệt tìm nút cuối mỗi lần thêm, enqueue có thể thành **O(n)**.

### 8.3. Đánh đổi với mảng vòng

Danh sách liên kết không yêu cầu một buffer liên tiếp có dung lượng cố định, nhưng mỗi nút cần vùng lưu trữ và trường `next`. Các nút có thể nằm rải rác, gây overhead cấp phát và truy cập bộ nhớ không liên tiếp.

Mảng vòng cần buffer liên tiếp và capacity đã định, nhưng có thể tối ưu tính cục bộ bộ nhớ và tránh cấp phát một nút mới cho mỗi enqueue. Chọn cách nào tùy nhu cầu về giới hạn dung lượng, tần suất cấp phát, chi phí bộ nhớ và cách dùng thực tế.

## 9. Deque: thêm–lấy ở cả hai đầu

**Deque** là ADT hai đầu (double-ended queue). Khác với queue FIFO thuần, deque thường cho phép **bốn** thao tác chỉnh sửa chính:

| Phép | Kết quả trên `[A,B,C]` | Ví dụ Python deque |
| --- | --- | --- |
| Thêm trái | `[X,A,B,C]` | `appendleft("X")` |
| Thêm phải | `[A,B,C,X]` | `append("X")` |
| Lấy trái | Trả A, còn `[B,C]` | `popleft()` |
| Lấy phải | Trả C, còn `[A,B]` | `pop()` |

~~~python
from collections import deque

d = deque(["A", "B", "C"])
d.appendleft("X")
d.append("Y")

assert list(d) == ["X", "A", "B", "C", "Y"]
assert d.pop() == "Y"
assert d.popleft() == "X"
assert list(d) == ["A", "B", "C"]
~~~

Deque **không tự ép** một quy tắc FIFO nếu người dùng tùy ý chọn cả hai phía để lấy. Nó là công cụ **linh hoạt hơn**. Khi cố định enqueue ở phải và dequeue ở trái (hoặc enqueue trái và dequeue phải), deque thực hiện đúng FIFO. Khi thao tác thêm và lấy **cùng một đầu**, nó có thể đóng vai trò stack LIFO.

Deque của Python hỗ trợ thêm/lấy ở hai đầu với thời gian O(1), thích hợp cho queue và cho bài toán **cửa sổ trượt**, nơi cần bỏ một phần tử ở đầu và thêm một phần tử ở cuối liên tục.

Một số deque được lưu bằng các khối (blocks), mảng vòng hoặc danh sách liên kết đôi; **ADT không buộc** một hình thức biểu diễn duy nhất.

## 10. Queue FIFO khác stack LIFO và priority queue

Ba kiểu dữ liệu đều có thao tác thêm/lấy, nhưng tiêu chí **phần tử tiếp theo** khác nhau.

| Cấu trúc | Phần tử được lấy tiếp theo | Ví dụ thứ tự thêm A, B, C |
| --- | --- | --- |
| **Queue FIFO** | Phần tử vào sớm nhất còn trong queue | `A, B, C` |
| **Stack LIFO** | Phần tử vào gần đây nhất | `C, B, A` |
| **Priority queue** | Phần tử có ưu tiên cao nhất theo thứ tự được quy định | Phụ thuộc mức ưu tiên, không nhất thiết là A |
| **Deque** | Do phía lấy được chỉ định | Có thể FIFO hoặc LIFO tùy cách dùng |

**Priority queue** thường được cài bằng **heap**, nhưng heap ưu tiên không tự bảo đảm FIFO giữa các phần tử cùng mức ưu tiên trừ khi cấu trúc dùng một quy tắc ổn định, ví dụ cặp `(priority, sequence_number)`. Không nên dùng priority queue để thay cho queue FIFO nếu thứ tự đến phải được giữ nghiêm ngặt.

Một queue FIFO cũng không tự cung cấp thao tác tìm theo khóa O(1); nếu yêu cầu “tìm yêu cầu có ID X”, có thể cần thêm bảng băm hoặc chỉ mục phụ. Mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap, đồ thị giải quyết **những kiểu truy cập khác nhau**, không hoán đổi đơn giản chỉ vì đều giữ dữ liệu.

## 11. FIFO trong BFS: duyệt theo từng lớp

**BFS (Breadth-First Search)** khám phá đồ thị theo số cạnh từ đỉnh xuất phát. Queue FIFO là một thành phần thiết yếu giúp những đỉnh được phát hiện trước được xử lý trước, tạo ra thứ tự theo **lớp khoảng cách** khi mọi cạnh có trọng số bằng nhau hoặc khi chỉ xét số cạnh.

Giả sử:

~~~text
      A
     / \
    B   C
    |  / \
    D     E

Cả B và C đều được phát hiện từ A.
D, E được phát hiện ở những bước xa hơn.
~~~

Một cách biểu diễn đồ thị bằng **danh sách kề**:

~~~python
from collections import deque


def bfs(graph, start):
    if start not in graph:
        raise KeyError("Đỉnh bắt đầu không tồn tại")

    visited = {start}
    queue = deque([start])
    order = []

    while queue:
        vertex = queue.popleft()
        order.append(vertex)

        for neighbor in graph[vertex]:
            if neighbor not in visited:
                visited.add(neighbor)  # Đánh dấu ngay khi enqueue.
                queue.append(neighbor)

    return order


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D", "E"],
    "D": [],
    "E": [],
}

assert bfs(graph, "A") == ["A", "B", "C", "D", "E"]
~~~

### 11.1. Vì sao FIFO quan trọng?

- Ban đầu queue giữ A.
- Khi dequeue A, enqueue B và C.
- Vì FIFO, B và C sẽ được xử lý **trước** D và E, là những đỉnh phát hiện sau.
- Đỉnh D được phát hiện khi xét B, đánh dấu ngay khi enqueue; khi xét C, không enqueue D lần nữa.

**Bất biến của BFS:** trước mỗi bước, queue chứa các đỉnh đã phát hiện nhưng chưa xử lý, theo thứ tự được khám phá; một đỉnh chỉ được enqueue một lần nếu đánh dấu khi enqueue. Các đỉnh ở khoảng cách ít cạnh hơn không bị các đỉnh phát hiện ở lớp sau vượt qua trong quá trình dequeue.

Với đồ thị biểu diễn bằng danh sách kề, BFS có thời gian **O(V+E)** và bộ nhớ **O(V)** cho visited, queue và kết quả, dưới giả định thao tác queue O(1) và tra/tìm trong set có chi phí kỳ vọng O(1). Ở đây V là số đỉnh, E là số cạnh. Thứ tự của các đỉnh **trong cùng một lớp** phụ thuộc thứ tự hàng xóm trong danh sách kề; BFS không bắt buộc một thứ tự duy nhất giữa các đỉnh cùng khoảng cách.

### 11.2. Điều gì xảy ra nếu dùng stack?

Nếu thay queue FIFO bằng stack LIFO để giữ các đỉnh chờ xử lý, ta tiến tới cơ chế **DFS** hoặc một phương pháp duyệt khác, không còn bảo đảm xử lý theo lớp như BFS. Sự khác biệt nằm ở **hợp đồng lấy phần tử tiếp theo**, không chỉ ở cách lưu trữ.

## 12. Hàng đợi giới hạn dung lượng và bài toán sản xuất–tiêu thụ

Trong hệ thống thực tế, bên tạo công việc (**producer**) có thể enqueue nhanh hơn tốc độ xử lý của bên lấy (**consumer**).

Nếu queue tăng không giới hạn, số phần tử tồn đọng có thể tăng liên tục và gây áp lực RAM. Một **bounded queue** có capacity C rõ ràng giúp giới hạn lượng dữ liệu đang chờ, nhưng buộc hệ thống chọn hành vi khi đầy:

1. **Từ chối ngay:** báo lỗi hoặc trả `False` nếu không thể enqueue.
2. **Chờ đến khi có chỗ:** producer bị chặn cho tới khi consumer lấy bớt phần tử.
3. **Timeout:** chờ tối đa một khoảng rồi báo thất bại.
4. **Bỏ hoặc ghi đè dữ liệu:** chỉ phù hợp khi yêu cầu nghiệp vụ cho phép, ví dụ giữ N mẫu gần nhất; không thể áp mặc định cho nhiệm vụ cần xử lý đủ.

Những chính sách này là một phần của **hợp đồng giao diện**, không phải hệ quả tất yếu của từ FIFO.

### 12.1. queue.Queue của Python cho nhiều luồng

`queue.Queue` trong thư viện chuẩn Python cung cấp các thao tác đồng bộ phục vụ trao đổi dữ liệu giữa các luồng:

~~~python
from queue import Queue, Empty, Full

q = Queue(maxsize=2)

q.put("A")
q.put("B")

try:
    q.put_nowait("C")
except Full:
    pass  # Queue đã đạt giới hạn.

assert q.get_nowait() == "A"
q.task_done()

assert q.get_nowait() == "B"
q.task_done()

try:
    q.get_nowait()
except Empty:
    pass

q.join()  # Không còn công việc nào chưa được task_done().
~~~

**Phân biệt ba khái niệm:**

- `Queue.put`: thêm công việc vào queue; có thể chặn nếu đầy.
- `Queue.get`: lấy công việc ra; có thể chặn nếu rỗng.
- `Queue.task_done`: thông báo công việc đã **được xử lý xong**; `join` dùng số nhiệm vụ chưa hoàn thành, không chỉ dựa trên số phần tử hiện đang nằm trong queue.

FIFO quyết định thứ tự **lấy ra khỏi queue**. Nó **không** đảm bảo các worker hoàn tất xử lý đúng thứ tự nếu có nhiều worker chạy song song. Ngoài ra, thời điểm các producer gọi `put` đồng thời không nhất thiết cung cấp một “thứ tự toàn cầu theo đồng hồ” giống mong muốn nghiệp vụ; cần định nghĩa cách tuần tự hóa các lần thêm thành công.

Không nên tự ý thay `queue.Queue` bằng một deque chia sẻ mà thiếu thiết kế đồng bộ khi cần nhiều thao tác phối hợp như “kiểm tra rỗng rồi lấy”, “kiểm tra dung lượng rồi thêm”, chờ điều kiện hoặc quản lý vòng đời nhiệm vụ.

### 12.2. Backpressure và độ trễ

**Backpressure** là cơ chế hạn chế tốc độ tạo dữ liệu khi phía xử lý không theo kịp. Bounded queue có thể giúp triển khai backpressure bằng cách chặn, từ chối hoặc điều tiết producer.

Tuy nhiên, queue hữu hạn không tự làm tăng tốc consumer. Nếu tốc độ đến dài hạn lớn hơn tốc độ xử lý dài hạn, hệ thống vẫn phải tăng năng lực xử lý, giảm tốc/giảm tải đầu vào hoặc thay đổi chính sách xử lý. FIFO bảo đảm thứ tự lấy, **không** bảo đảm độ trễ tối đa cho từng nhiệm vụ.

## 13. Bất biến và các trường hợp biên

### 13.1. Những trạng thái cần kiểm thử

| Tình huống | Yêu cầu đúng |
| --- | --- |
| Queue vừa khởi tạo | `size == 0`, `is_empty() == True` |
| Enqueue một phần tử | `front == rear` theo nghĩa cùng phần tử logic; `size == 1` |
| Peek một phần tử | Trả đúng giá trị và không giảm size |
| Dequeue phần tử cuối | Size trở về 0; head/tail hoặc chỉ số được cập nhật nhất quán |
| Dequeue khi rỗng | Áp dụng chính sách lỗi/chờ/giá trị đặc biệt đã công bố; không đọc ô rác |
| Enqueue vào buffer đầy | Từ chối/chờ hoặc mở rộng theo hợp đồng; không ghi ngoài biên |
| Nhiều vòng enqueue/dequeue | Không mất thứ tự FIFO sau khi chỉ số modulo quay về đầu buffer |
| Các phần tử trùng giá trị | Vẫn phân biệt từng lần enqueue, không tự loại bỏ phần tử trùng |
| Enqueue `None` nếu cho phép | Không nhầm với trạng thái rỗng |
| Nhiều producer/consumer | Đồng bộ đúng, không mất hoặc xử lý hai lần do race condition |

### 13.2. Vì sao cài đặt liên kết cần cập nhật cả head và tail?

Xét queue liên kết chỉ có một nút `A`:

~~~text
head -> [A | None] <- tail
size = 1
~~~

Sau `dequeue()`, nếu chỉ gán `head = None` mà để `tail` vẫn trỏ A, lần enqueue B tiếp theo có thể nối B vào A cũ **không còn reachable từ head**. Đây là một lỗi liên kết phá bất biến.

Cách sửa là khi queue trở nên rỗng, đặt **`head = tail = None`**. Với mảng vòng, không có nút như vậy, nhưng cần bảo đảm `0 ≤ size ≤ capacity` và các công thức modulo luôn lấy đúng phần tử logic.

### 13.3. Vì sao dùng kích thước và capacity để phân biệt đầy/rỗng?

Một mảng vòng chỉ giữ `head` và `tail` mà không có size có thể gặp tình huống `head == tail` cả khi **rỗng** lẫn khi **đầy**, tùy quy ước. Các giải pháp phổ biến là:

- Lưu thêm biến `size` như ví dụ.
- Giữ một ô luôn trống để `head == tail` chỉ biểu thị rỗng.
- Lưu thêm cờ `full` hay thông tin tương đương.

Phải chọn một quy ước và duy trì nó trong mọi nhánh thêm–lấy. Một lỗi tăng/giảm chỉ số khi vòng quay có thể làm dequeuing sai thứ tự dù nhiều trường hợp ban đầu vẫn chạy đúng.

## 14. Bảng so sánh lựa chọn triển khai

| Biểu diễn | Enqueue cuối | Dequeue đầu | Peek đầu | Bộ nhớ & đánh đổi |
| --- | --- | --- | --- | --- |
| Python `list` với `append`/`pop(0)` | **O(1) khấu hao** | **O(n)** | **O(1)** | Đơn giản nhưng dịch n−1 phần tử khi lấy đầu |
| Mảng vòng capacity cố định | **O(1)** khi chưa đầy | **O(1)** | **O(1)** | **O(C)** vùng dự trữ, phải có chính sách khi đầy |
| Mảng vòng có mở rộng theo tỷ lệ | **O(1) khấu hao** | **O(1)** khi không thu nhỏ | **O(1)** | Có đợt tăng O(n), giữ dung lượng dự phòng |
| Danh sách liên kết có head và tail | **O(1)** theo mô hình nút đơn giản | **O(1)** | **O(1)** | **O(n)** nút và con trỏ, nhiều cấp phát, cache kém hơn |
| Python `collections.deque` | **O(1)** ở phía append | **O(1)** ở phía popleft | **O(1)** ở đầu | Hỗ trợ hai đầu, không tối ưu random access ở giữa |
| Python `queue.Queue` | Phụ thuộc cơ chế đồng bộ và trạng thái đầy | Phụ thuộc đồng bộ và trạng thái rỗng | API có quy tắc riêng | Dành cho trao đổi giữa luồng, có chặn/timeout, không cam kết thời gian chờ O(1) |

C là capacity, n là số phần tử đang trong queue. Các cận O(1) của thao tác cài đặt đơn giản giả định chi phí đọc/ghi tham chiếu và cấp phát nút cơ bản có thể xem là hằng số. Với queue đa luồng có chặn, **thời gian chờ** do tranh chấp và tốc độ producer/consumer có thể lớn hoặc không xác định; không nên đồng nhất nó với độ phức tạp của phép chỉnh sửa dữ liệu.

**Lưu ý:** danh sách liên kết không tự cho tra theo chỉ số O(1), còn deque không thay thế bảng băm khi cần tìm bằng khóa. Lựa chọn cấu trúc phải dựa trên các thao tác chủ đạo của bài toán.

## 15. Các lỗi tư duy phổ biến

**“FIFO có nghĩa phần tử nhỏ nhất ra trước.”** Không. FIFO dựa vào **thứ tự được enqueue**, còn lấy cực trị là mục tiêu của priority queue/heap.

**“Một queue luôn dùng linked list.”** Không. Queue là ADT; mảng vòng, deque hay danh sách liên kết đều có thể cài đúng.

**“Python list append nhanh nên pop(0) cũng nhanh.”** Không. `pop(0)` dịch phần tử và thường O(n).

**“Mảng vòng sau vài dequeue sẽ hết chỗ vì chỉ số tail tới cuối mảng.”** Không, nếu dùng modulo đúng, ô đầu được tái sử dụng khi đã trống.

**“Mảng vòng lưu `[F,G,C,D,E]` thì phải dequeue F trước.”** Không. Thứ tự logic bắt đầu từ `front`, có thể là `C,D,E,F,G`.

**“Peek và dequeue tương đương.”** Peek chỉ đọc phần tử đầu, không thay đổi queue; dequeue phải loại bỏ phần tử.

**“Dequeue là deque.”** Dequeue là **động từ/thao tác lấy phần tử**; deque là **double-ended queue**, cấu trúc dữ liệu hai đầu.

**“Deque luôn là FIFO.”** Deque có thể dùng cho FIFO hoặc LIFO; phải giữ nhất quán phía thêm/lấy.

**“Hàng đợi rỗng trả None là an toàn cho mọi kiểu phần tử.”** Không, vì có thể enqueue chính `None`. Nên dùng ngoại lệ, kết quả có cờ thành công hoặc kiểu sentinel riêng tùy hợp đồng.

**“Bounded deque(maxlen=N) sẽ chờ khi đầy.”** Với Python deque, maxlen làm phát sinh hành vi **bỏ phần tử ở đầu đối diện** khi thêm; không phải queue chờ có chỗ.

**“FIFO của queue đồng nghĩa các job hoàn thành FIFO.”** Với nhiều worker, hoàn thành có thể đảo thứ tự do thời gian xử lý khác nhau.

**“Chỉ lưu head là đủ cho linked queue O(1) enqueue.”** Nếu không có tail hoặc thông tin nối cuối khác, có thể phải duyệt O(n) để tìm vị trí thêm.

## 16. Bài tập vận dụng có đáp án

### Bài 1 — Theo dõi trạng thái queue

Ban đầu `Q=[]`. Thực hiện lần lượt: `enqueue(3)`, `enqueue(8)`, `enqueue(1)`, `dequeue()`, `enqueue(5)`, `peek()`, `dequeue()`. Hai lần dequeue trả gì và queue cuối còn gì?

**Đáp án:** Lần dequeue thứ nhất trả 3; sau khi thêm 5, peek trả 8 mà không xóa; lần dequeue thứ hai trả 8. Trạng thái cuối **`[1,5]`**.

### Bài 2 — Phân biệt FIFO và LIFO

Thêm theo thứ tự A, B, C. Nếu dùng queue FIFO thì thứ tự lấy là gì? Nếu dùng stack LIFO thì thứ tự lấy là gì?

**Đáp án:** FIFO: **A, B, C**. LIFO: **C, B, A**.

### Bài 3 — Vì sao pop(0) tốn kém?

Một Python list có 100.000 phần tử, mỗi lần lấy đầu bằng `pop(0)`. Tại sao phép này thường không O(1)? Kể tên một cách thay thế.

**Gợi ý:** các tham chiếu phía sau phải dịch sang trái. Có thể dùng `collections.deque` với `popleft()` hoặc một mảng vòng tự quản lý chỉ số front.

### Bài 4 — Mảng vòng đi qua điểm cuối

Buffer C = 4, `front=0`, `size=0`. Enqueue A, B, C; dequeue A; enqueue D rồi E. Hãy cho biết `front`, `size`, vị trí vật lý và thứ tự FIFO cuối.

**Đáp án:** Sau dequeue A, `front=1`, `size=2`. Enqueue D vào chỉ số 3; E vào chỉ số 0. Cuối cùng `front=1`, `size=4`, các ô vật lý `[E,B,C,D]` và **thứ tự logic `[B,C,D,E]`**.

### Bài 5 — Queue trùng giá trị

Thêm `[7,7,2]` rồi dequeue hai lần. Có được tự bỏ bớt một số 7 vì trùng không?

**Đáp án:** Không. Queue lưu **mỗi lần enqueue** như một phần tử riêng biệt, trừ khi bài toán định nghĩa thêm quy tắc loại trùng ngoài ADT. Hai lần dequeue đều trả 7, còn queue `[2]`.

### Bài 6 — Lỗi cập nhật linked queue

LinkedQueue có một nút A làm cả head lẫn tail. Sau dequeue A, mã chỉ đặt `head=None`, không đặt `tail=None`. Lỗi có thể xảy ra ở lần enqueue kế tiếp?

**Đáp án:** Tail vẫn trỏ tới nút đã rời queue; enqueue mới có thể nối nhầm vào nút cũ và làm cấu trúc mất liên kết tới head. Phải cập nhật cả head và tail khi size về 0.

### Bài 7 — Vì sao BFS cần queue?

Với `A:[B,C]`, `B:[D]`, `C:[E]`, và D, E không có hàng xóm, BFS từ A xử lý theo thứ tự nào nếu xét B trước C? Nếu thay queue bằng stack, điều gì thay đổi?

**Đáp án:** Với FIFO và thứ tự hàng xóm đã cho, thứ tự BFS **A, B, C, D, E**. Stack LIFO có thể đi sâu vào một nhánh trước khi xử lý toàn bộ lớp kế tiếp; không còn cam kết BFS theo lớp.

### Bài 8 — Queue giới hạn khi đầy

Queue capacity 2 đã chứa A và B. Một producer muốn enqueue C. Hãy nêu ba chính sách hợp lý mà **không được âm thầm làm mất A hoặc B**.

**Gợi ý:** từ chối C và trả lỗi; chờ cho đến khi consumer dequeue; hoặc chờ có timeout rồi báo thất bại. Việc ghi đè A chỉ hợp lệ nếu ứng dụng **chủ ý chọn chính sách bỏ cũ**, không đáp ứng yêu cầu bảo toàn mọi công việc.

### Bài 9 — Peek khi giá trị None hợp lệ

Một queue cho phép enqueue `None`. Vì sao API `dequeue()` trả `None` để báo rỗng là mơ hồ? Nêu phương án sửa.

**Đáp án:** Không phân biệt được trường hợp đã lấy một phần tử `None` với trường hợp queue rỗng. Có thể ném `IndexError`, trả `(success, value)`, hoặc dùng sentinel riêng không thể là phần tử hợp lệ.

### Bài 10 — Deque dùng như stack hay queue

Cho `d=deque()`; gọi `d.append("A")`, `d.append("B")`. Lấy bằng `popleft()` khác lấy bằng `pop()` như thế nào?

**Đáp án:** `popleft()` trả A — FIFO theo quy ước thêm phải/lấy trái. `pop()` trả B — LIFO theo quy ước thêm phải/lấy phải.

## 17. Tổng kết

**FIFO** là hợp đồng thứ tự của ADT queue: **phần tử được thêm sớm hơn sẽ được lấy trước** trong số các phần tử còn ở hàng đợi. Các thao tác thường gặp là `enqueue` (thêm cuối), `dequeue` (lấy và xóa đầu), `peek` (xem đầu), `is_empty` và `size`. Một queue tốt phải quy định cả kết quả khi rỗng, khi đầy và khi thao tác thất bại.

Có nhiều cách cài cùng một hợp đồng:

- **Mảng vòng:** dùng `front`, `size`, modulo capacity để tái sử dụng ô, cho enqueue/dequeue O(1) khi buffer cố định và còn chỗ. Nếu tự tăng buffer theo tỷ lệ, cần phân tích O(1) khấu hao.
- **Danh sách liên kết có head/tail:** thêm cuối và lấy đầu O(1) theo mô hình thao tác nút, nhưng tốn bộ nhớ liên kết và cấp phát.
- **Deque:** hỗ trợ thêm/lấy ở hai đầu; khi chọn nhất quán `append` và `popleft`, nó thực hiện FIFO hiệu quả, nhưng cũng có thể phục vụ LIFO.
- **Queue đồng bộ:** có thể hỗ trợ chặn, timeout và quản lý nhiệm vụ; FIFO không tự bảo đảm thứ tự **hoàn thành** giữa nhiều worker.

Khi thiết kế, hãy hỏi: **cần FIFO hay ưu tiên**, **có giới hạn capacity không**, **có nhiều producer/consumer không**, **độ trễ và bộ nhớ cần kiểm soát đến đâu**, và **thao tác thường xuyên nhất là thêm cuối hay lấy đầu**. Đáp án cho những câu hỏi này mới quyết định nên dùng mảng vòng, linked queue, deque hay một cấu trúc chuyên dụng khác.
