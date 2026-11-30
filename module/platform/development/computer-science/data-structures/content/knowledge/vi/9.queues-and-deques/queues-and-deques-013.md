# Phân biệt hàng đợi thường với hàng đợi ưu tiên

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Hàng đợi và deque

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **hàng đợi thường (FIFO queue)** với **hàng đợi ưu tiên (priority queue)** dựa trên quy tắc chọn phần tử tiếp theo, không chỉ dựa trên tên phương thức.
2. Mô tả hợp đồng của **enqueue/insert**, **dequeue/extract**, **peek**, **is_empty** và xác định điều gì xảy ra khi nhiều phần tử có cùng độ ưu tiên.
3. Giải thích vì sao **deque** không tự động là priority queue và vì sao **heap** là một cách cài đặt priority queue chứ không phải bản thân hợp đồng ADT.
4. Sử dụng **collections.deque** cho FIFO và **heapq** cho priority queue ổn định theo thứ tự đến trong cùng một mức ưu tiên.
5. So sánh các phương án lưu trữ theo **bất biến**, **thời gian thao tác**, **bộ nhớ** và các yêu cầu thực tế như công bằng, thay đổi độ ưu tiên hay hủy tác vụ.
6. Chọn cấu trúc phù hợp cho những tình huống như xử lý đơn hàng, điều phối công việc, BFS, Dijkstra và xử lý sự kiện.

## 1. Hai hàng đợi nhận cùng dữ liệu nhưng xử lý theo thứ tự khác nhau

Một hệ thống tiếp nhận bốn yêu cầu theo đúng thứ tự thời gian:

| Thứ tự đến | Yêu cầu | Mức ưu tiên | Ý nghĩa |
| ---: | --- | ---: | --- |
| 1 | A | 3 | Bình thường |
| 2 | B | 1 | Khẩn cấp |
| 3 | C | 5 | Thấp |
| 4 | D | 1 | Khẩn cấp |

Giả sử **số ưu tiên càng nhỏ thì càng khẩn cấp**. Đây là quy ước của ví dụ, không phải quy định chung cho mọi ứng dụng.

**Nếu dùng hàng đợi FIFO:**

~~~text
ĐẦU                                           CUỐI
 |                                              |
 v                                              v
[ A, p=3 ] -> [ B, p=1 ] -> [ C, p=5 ] -> [ D, p=1 ]

Thứ tự lấy ra: A -> B -> C -> D
~~~

FIFO chỉ quan tâm **thời điểm thêm vào**, không quan tâm số p gắn với phần tử.

**Nếu dùng hàng đợi ưu tiên với số nhỏ hơn được lấy trước:**

~~~text
Các yêu cầu chờ: A(p=3), B(p=1), C(p=5), D(p=1)

Thứ tự lấy theo mức ưu tiên: B/D -> A -> C
~~~

B và D đều có ưu tiên 1. Nếu yêu cầu **FIFO trong cùng mức ưu tiên**, thứ tự cụ thể là:

~~~text
B -> D -> A -> C
~~~

Nếu **không có quy tắc phá hòa** giữa các phần tử có cùng ưu tiên, kết quả có thể là **D -> B -> A -> C**. Đó vẫn có thể là một priority queue hợp lệ nếu hợp đồng chỉ quy định chọn **một phần tử có ưu tiên cao nhất**, chứ không cam kết ổn định.

**Kết luận trung tâm:** Cả hai đều lưu các phần tử đang chờ, nhưng **FIFO chọn theo thứ tự đến**; **priority queue chọn theo mức ưu tiên**. Thứ tự nhận và thứ tự xử lý có thể khác nhau.

## 2. ADT mô tả hành vi, không quy định phải dùng mảng hay heap

**Kiểu dữ liệu trừu tượng (Abstract Data Type — ADT)** xác định những thao tác và kết quả có thể quan sát. Nó không bắt buộc sử dụng một cách lưu trữ cụ thể.

### 2.1. Hợp đồng hàng đợi FIFO

Mô hình hàng đợi thường là dãy:

~~~text
Q = [q0, q1, ..., q(n-1)]

q0       : phần tử vào sớm nhất còn nằm trong hàng đợi
q(n-1)   : phần tử vào gần nhất
~~~

Các phép toán:

- **enqueue(x):** Thêm x vào cuối dãy.
- **dequeue():** Khi không rỗng, trả và xóa **q0**, phần tử đầu tiên.
- **peek()/front():** Khi không rỗng, trả q0 **không xóa**.
- **is_empty(), size():** Kiểm tra trạng thái; không thay đổi thứ tự.

Hợp đồng FIFO là: **nếu x được enqueue trước y và cả hai vẫn đang chờ, x sẽ được dequeue trước y**.

### 2.2. Hợp đồng hàng đợi ưu tiên

Mỗi phần tử được gắn một **khóa ưu tiên (priority key)**. Với chính sách **min-priority**, khóa nhỏ nhất sẽ được lấy trước:

~~~text
P = tập hoặc đa tập các mục (priority, value)

insert(value, priority)
extract_min()  -> trả và xóa một mục có priority nhỏ nhất
peek_min()     -> xem một mục có priority nhỏ nhất, không xóa
~~~

Với **max-priority**, khóa lớn nhất được lấy trước (**extract_max**, **peek_max**).

**Khái niệm “ưu tiên cao nhất” là quyết định của ứng dụng.** Khi dùng min-priority, số 1 thắng số 3; khi dùng max-priority, số 10 có thể thắng số 3. Phải định nghĩa chiều so sánh trước khi viết mã.

Priority queue có thể chứa các phần tử trùng giá trị hoặc trùng khóa. Khi bằng nhau, một hợp đồng cơ bản **không tự đảm bảo FIFO**; muốn có tính ổn định phải nêu rõ và cài đặt thêm.

### 2.3. Phép toán tên giống nhau, ngữ nghĩa không giống nhau

| Phép toán trừu tượng | FIFO queue | Priority queue |
| --- | --- | --- |
| **Thêm x** | X vào **cuối thứ tự đến** | X được đăng ký với một **mức ưu tiên** |
| **Lấy và xóa** | Lấy **phần tử đến sớm nhất** | Lấy **phần tử có khóa ưu tiên tốt nhất** |
| **Xem phần tử kế tiếp** | Xem **đầu hàng FIFO** | Xem **phần tử đứng đầu theo ưu tiên** |
| **Cùng ưu tiên** | Không liên quan đến thứ tự | Cần quy định cách phá hòa nếu muốn thứ tự ổn định |
| **Có cần sắp xếp mọi phần tử?** | Không | Không bắt buộc; heap chỉ bảo đảm phần tử tốt nhất ở gốc |
| **Có thể đổi thứ tự lấy khi thêm mục mới?** | Mục mới luôn đợi sau các mục đã có | Có; mục mới khẩn cấp hơn có thể được lấy ngay ở lần extract kế tiếp |

Ví dụ, sau khi enqueue A rồi B, FIFO sẽ lấy A trước dù B rất khẩn cấp. Priority queue có thể lấy B trước A nếu B có khóa ưu tiên tốt hơn.

## 3. Đặt queue, deque, stack và priority queue cạnh nhau

Các cấu trúc này gần nhau ở hình thức “lưu các phần tử chờ”, nhưng **bất biến thao tác** khác nhau:

| Cấu trúc | Quy tắc chính | Thao tác lấy thông dụng | Trường hợp sử dụng |
| --- | --- | --- | --- |
| **Queue** | FIFO, vào trước ra trước | dequeue ở đầu | Hàng đợi yêu cầu theo thứ tự đến |
| **Stack** | LIFO, vào sau ra trước | pop ở đỉnh | Undo, kiểm tra ngoặc, backtracking |
| **Deque** | Cho phép thêm/xóa **cả hai đầu** | pop trái hoặc phải theo lựa chọn | Sliding window, hai đầu công việc |
| **Priority queue** | Theo khóa ưu tiên | extract-min/max | Lập lịch ưu tiên, Dijkstra |

Một **deque** có thể được dùng **như queue** bằng cách thêm bên phải và lấy bên trái, hoặc **như stack** bằng cách thêm/lấy cùng một đầu. Nhưng deque **không tự đánh giá priority** của các phần tử.

Tương tự, **heap** không phải định nghĩa của priority queue. Heap là **một biểu diễn** có tính chất thuận lợi cho tìm phần tử ưu tiên tốt nhất.

~~~text
FIFO queue:      A -> B -> C          lấy A
Stack:           A -> B -> C          lấy C (nếu C là đỉnh)
Min-priority:    A(3), B(1), C(5)     lấy B
~~~

Nếu bài toán yêu cầu “mục đến sau nhưng khẩn cấp được xử lý trước”, FIFO hoặc deque thuần túy không đáp ứng yêu cầu ấy **nếu không bổ sung logic chọn ưu tiên**.

## 4. Thứ tự ưu tiên phải có quy tắc rõ ràng

Một priority queue chỉ cho kết quả xác định theo nghĩa nghiệp vụ khi ta định nghĩa khóa và quy tắc so sánh:

1. **Min hay max?** Khóa nhỏ nhất hay lớn nhất đứng trước?
2. **Khóa có so sánh được không?** Số nguyên, thời hạn, hoặc tuple nhiều tiêu chí cần có thứ tự tổng/quy tắc phù hợp.
3. **Nhiều phần tử cùng khóa thì sao?** Lấy bất kỳ, lấy theo thứ tự đến, hay phá hòa bằng ID?
4. **Có thể thay đổi priority không?** Nếu có, làm sao cập nhật vị trí phần tử và giữ bất biến cấu trúc?
5. **Có công việc đang chạy không?** Việc thêm tác vụ ưu tiên cao hơn thường chỉ quyết định **lần lấy tiếp theo**, không tự động ngắt tác vụ đang chạy.

### 4.1. Tính ổn định khi bằng ưu tiên

**Priority queue ổn định (stable priority queue)** giữ **FIFO giữa các mục có cùng mức ưu tiên**.

Ví dụ có bốn tác vụ theo thứ tự đến:

~~~text
A(p=2), B(p=1), C(p=2), D(p=1)

Min-priority ổn định:
B -> D -> A -> C
~~~

Ta có thể đạt điều này bằng khóa tổng hợp:

~~~text
key = (priority, arrival_sequence)

So sánh từ trái sang phải:
  1) priority nhỏ hơn được chọn trước
  2) nếu bằng nhau, arrival_sequence nhỏ hơn được chọn trước
~~~

Từng lần enqueue được cấp một **số thứ tự tăng dần**. Khi đó cùng ưu tiên, phần tử tới sớm hơn sẽ thắng.

**Lưu ý:** Một cấu trúc heap thông thường **không tự hứa hẹn** giữ thứ tự đến khi khóa ưu tiên bằng nhau. Stable là một yêu cầu bổ sung, không nên mặc định có sẵn.

### 4.2. Nhiều tiêu chí ưu tiên

Ví dụ hệ thống thông báo chọn:

~~~text
priority_key = (severity, deadline, arrival_sequence)
~~~

Khi đó thứ tự so sánh là **severity trước**, nếu bằng nhau xét deadline, sau đó mới xét thứ tự đến. Quy tắc này là một **thứ tự từ điển (lexicographic)**.

Việc chọn thứ tự các tiêu chí là một quyết định nghiệp vụ: nếu deadline cần quan trọng hơn severity, phải đổi thứ tự trường. Đừng chỉ vì tuple dễ lập trình mà chọn một thứ tự không đúng yêu cầu.

## 5. Cài đặt FIFO bằng collections.deque

Trong Python, **collections.deque** hỗ trợ thêm và lấy phần tử ở hai đầu hiệu quả. Để cài **FIFO queue**, ta quy ước:

- **append(x)** tương đương enqueue ở cuối.
- **popleft()** tương đương dequeue ở đầu.
- **q[0]** là peek, sau khi kiểm tra không rỗng.

~~~python
from collections import deque

fifo = deque()

fifo.append(("A", 3))
fifo.append(("B", 1))
fifo.append(("C", 5))
fifo.append(("D", 1))

assert fifo[0] == ("A", 3)

order = []
while fifo:
    name, priority = fifo.popleft()
    order.append(name)

assert order == ["A", "B", "C", "D"]
~~~

Mức ưu tiên được lưu trong tuple, nhưng **không tham gia vào quy tắc lấy phần tử**. Trên FIFO queue, các mục luôn được lấy theo thứ tự đưa vào.

### Vì sao không nên dùng list.pop(0) cho queue lớn?

~~~python
items = []
items.append("A")
items.append("B")

first = items.pop(0)  # Đúng thứ tự FIFO nhưng thường phải dịch chuyển phần tử.
~~~

**list.pop(0)** của Python thường tốn **O(n)** thời gian vì cần dịch chuyển các phần tử phía sau. **deque.popleft()** hỗ trợ **O(1)** thời gian tại đầu theo đặc tính của deque. Một **danh sách liên kết đơn có head/tail** hoặc **mảng vòng** cũng có thể triển khai FIFO enqueue/dequeue trong **O(1)** thao tác theo mô hình thích hợp.

## 6. Priority queue không nhất thiết cần heap

Có nhiều cách cài priority queue. Quan trọng là **hợp đồng lấy phần tử ưu tiên tốt nhất**, chứ không phải cấu trúc nội bộ bắt buộc.

Giả sử có n phần tử và cần min-priority:

| Biểu diễn | Chèn (insert) | Xem min (peek) | Lấy min (extract) | Ghi chú |
| --- | --- | --- | --- | --- |
| **Danh sách chưa sắp xếp** | O(1) khi thêm cuối | O(n) vì phải tìm | O(n) vì phải tìm (và có thể xóa) | Phù hợp nếu chèn rất nhiều, lấy rất ít |
| **Danh sách/mảng giữ thứ tự** | O(n) khi cần tìm vị trí/dịch chuyển | O(1) nếu luôn giữ min ở một đầu | O(1) ở đầu thích hợp | Với mảng Python, nên đặt min tại **cuối** nếu muốn pop() O(1) |
| **Binary heap** | **O(log n)** | **O(1)** | **O(log n)** | Lựa chọn tổng quát phổ biến |
| **Các bucket theo mức ưu tiên** | Phụ thuộc số mức và cách quản lý | Phụ thuộc cách tìm bucket tốt nhất | Phụ thuộc số mức và cách quản lý | Hữu ích nếu các mức ưu tiên nhỏ, rời rạc, biết trước |

Đối với danh sách **đã sắp xếp**, không thể tùy tiện vừa khẳng định **peek O(1), extract O(1)** vừa đặt min ở **đầu của Python list** rồi dùng **pop(0)**: việc dịch chuyển làm pop(0) là O(n). Nếu giữ thứ tự **giảm dần** và đặt min ở **cuối**, có thể peek bằng **items[-1]** và lấy bằng **items.pop()**, cả hai O(1), nhưng **chèn đúng vị trí** vẫn thường O(n).

**Lưu ý về bucket:** Với P mức ưu tiên cố định, có thể giữ một FIFO queue cho từng mức. Chọn bucket tốt nhất bằng cách quét có thể tốn **O(P)**; nếu P là hằng số nhỏ, chi phí theo số phần tử n là hằng số, nhưng vẫn cần tính chi phí quản lý nhiều bucket.

## 7. Binary heap: cách lưu phổ biến của priority queue

**Binary min-heap** là một cây nhị phân gần đầy hoàn toàn, thường lưu trong **mảng**, với bất biến:

> Khóa của mỗi nút cha **không lớn hơn** khóa của các nút con.

Điều này bảo đảm **gốc chứa khóa nhỏ nhất**, nhưng **không yêu cầu mọi phần tử trong mảng được sắp xếp hoàn toàn**.

Ví dụ một min-heap hợp lệ:

~~~text
            1
          /   \
         3     2
        / \   /
       9   6 5

Mảng biểu diễn theo thứ tự tầng:
       [1, 3, 2, 9, 6, 5]

Mỗi cha <= các con của mình.
Nhưng 3 ở trước 2 trong mảng: mảng KHÔNG tăng dần toàn bộ.
~~~

Với chỉ số mảng bắt đầu từ 0:

~~~text
parent(i) = (i - 1) // 2      khi i > 0
left(i)   = 2*i + 1
right(i)  = 2*i + 2
~~~

Chỉ số con chỉ được truy cập nếu **< size** của heap.

### Chèn vào heap

1. Đặt mục mới vào cuối mảng để giữ hình dạng cây.
2. Nếu khóa mục mới tốt hơn khóa cha, **đổi chỗ lên trên (sift-up)**.
3. Dừng khi bất biến cha–con thỏa hoặc đã tới gốc.

Chiều cao binary heap là O(log n), nên chèn tốn **O(log n)** thời gian trong trường hợp xấu nhất.

### Lấy phần tử ưu tiên tốt nhất

1. Lưu và trả mục ở **gốc** (min).
2. Chuyển mục cuối mảng lên gốc, giảm size.
3. **Đẩy xuống (sift-down)** với nút con có khóa tốt hơn đến khi khôi phục bất biến.

Chi phí là **O(log n)** trường hợp xấu nhất. Peek gốc là **O(1)**.

### Heap không phải mảng đã sắp xếp

Đọc từng phần tử liên tiếp từ mảng heap **không** cho ra thứ tự ưu tiên. Muốn xuất ra thứ tự từ tốt nhất tới kém nhất, cần liên tục **extract-min**, thay đổi heap, hoặc sao chép cấu trúc rồi extract trên bản sao.

Việc xây một heap từ n phần tử bằng thuật toán **heapify bottom-up** có thể tốn **O(n)** thời gian, tốt hơn chèn lần lượt n mục O(n log n) nếu dữ liệu ban đầu đã sẵn có.

## 8. Python heapq: priority queue theo min-heap

**heapq** cung cấp các phép thao tác trên list biểu diễn **min-heap**:

- **heapq.heappush(heap, item):** Chèn và duy trì bất biến heap, O(log n).
- **heapq.heappop(heap):** Lấy mục nhỏ nhất, O(log n), phát sinh IndexError khi rỗng.
- **heap[0]:** Xem mục nhỏ nhất, O(1) khi không rỗng.
- **heapq.heapify(heap):** Biến list sẵn có thành heap, O(n).

Ví dụ đơn giản dùng tuple:

~~~python
import heapq

pending = []
heapq.heappush(pending, (3, "A"))
heapq.heappush(pending, (1, "B"))
heapq.heappush(pending, (5, "C"))
heapq.heappush(pending, (1, "D"))

assert pending[0][0] == 1

order = []
while pending:
    priority, name = heapq.heappop(pending)
    order.append(name)

assert order == ["B", "D", "A", "C"]
~~~

Ở ví dụ này, B đứng trước D vì tuple Python so sánh trường thứ hai ("B" nhỏ hơn "D") khi hai priority bằng nhau. **Đó là thứ tự theo tên, không phải bảo đảm FIFO trong cùng mức ưu tiên.**

Nếu dữ liệu có tên khác, hoặc payload là các đối tượng không hỗ trợ so sánh, cách dùng **(priority, payload)** có thể cho thứ tự phá hòa không mong muốn hoặc phát sinh TypeError.

Vì vậy, với tác vụ thực tế, nên tạo **khóa phá hòa chủ động**, thường bằng số thứ tự đến.

## 9. Cài đặt priority queue ổn định theo thời gian đến

Ta dùng bộ ba:

~~~text
(priority, sequence, payload)
~~~

**sequence** là số nguyên tăng dần, khác nhau giữa các lần thêm. Khi hai mục cùng priority, mục có sequence nhỏ hơn được lấy trước. Vì sequence phân biệt các mục nên Python không cần so sánh payload để phá hòa.

~~~python
import heapq
from itertools import count


class StableMinPriorityQueue:
    def __init__(self):
        self._heap = []
        self._sequence = count()

    def enqueue(self, value, priority):
        # Tiền điều kiện: các priority phải so sánh được với nhau.
        item = (priority, next(self._sequence), value)
        heapq.heappush(self._heap, item)

    def dequeue(self):
        if self.is_empty():
            raise IndexError("dequeue from empty priority queue")
        priority, sequence, value = heapq.heappop(self._heap)
        return value

    def peek(self):
        if self.is_empty():
            raise IndexError("peek from empty priority queue")
        return self._heap[0][2]

    def is_empty(self):
        return not self._heap

    def __len__(self):
        return len(self._heap)
~~~

### Sử dụng với cùng dữ liệu ở đầu bài

~~~python
pq = StableMinPriorityQueue()
pq.enqueue("A", priority=3)
pq.enqueue("B", priority=1)
pq.enqueue("C", priority=5)
pq.enqueue("D", priority=1)

assert len(pq) == 4
assert pq.peek() == "B"          # Xem, không xóa.
assert len(pq) == 4

order = [pq.dequeue() for _ in range(4)]
assert order == ["B", "D", "A", "C"]
assert pq.is_empty()
~~~

### Vì sao vẫn FIFO khi priority bằng nhau?

Các khóa tạo ra là:

~~~text
A -> (3, 0, "A")
B -> (1, 1, "B")
C -> (5, 2, "C")
D -> (1, 3, "D")

So sánh trường priority:
  B và D đều tốt nhất vì p=1.

So sánh tiếp trường sequence:
  B có 1, D có 3 => B trước D.
~~~

**Bất biến logic:** Trong mọi thời điểm, **dequeue** chọn mục có cặp khóa **(priority, sequence)** nhỏ nhất. Điều đó kết hợp **ưu tiên trước** và **FIFO trong cùng mức ưu tiên**.

**Bất biến biểu diễn:** **_heap** thỏa quan hệ heap theo các khóa tuple; sequence của mỗi mục được tạo một lần và duy nhất. Mọi mục sống trong heap tương ứng với đúng một lần enqueue chưa bị dequeue.

### Nếu hệ thống định nghĩa số lớn hơn là khẩn cấp hơn

Một lựa chọn đơn giản cho priority nguyên là đưa **-priority** vào min-heap, vẫn giữ sequence tăng dần:

~~~python
heapq.heappush(heap, (-priority, next(sequence), task))
~~~

Khi đó priority lớn hơn sẽ có **-priority nhỏ hơn**, được ưu tiên trước. Nếu khóa không phải số có thể đổi dấu (chẳng hạn enum phức tạp), cần cung cấp khóa so sánh thích hợp thay vì áp dụng dấu âm máy móc.

## 10. So sánh độ phức tạp của hai cấu trúc

Với **queue bằng deque** và **priority queue bằng binary heap**, gọi n là số phần tử đang chờ:

| Thao tác | FIFO queue (deque) | Min-priority queue (binary heap) |
| --- | --- | --- |
| **enqueue/insert** | **O(1)** ở cuối | **O(log n)** |
| **dequeue/extract** | **O(1)** ở đầu | **O(log n)** |
| **peek** | **O(1)** | **O(1)** |
| **is_empty** | **O(1)** | **O(1)** |
| **size** | **O(1)** | **O(1)** |
| **Tạo từ n phần tử có sẵn** | **O(n)** để đưa các phần tử vào deque | **O(n)** bằng heapify bottom-up |
| **Bộ nhớ lưu n phần tử** | **O(n)** | **O(n)** |
| **Thứ tự lấy** | Theo thứ tự đến | Theo khóa ưu tiên, với tie-break tùy hợp đồng |

Các phép toán trên giả định so sánh priority có chi phí O(1) và thao tác bộ nhớ/cấp phát theo mô hình thông thường. Nếu khóa là chuỗi rất dài hoặc hàm so sánh đắt, chi phí thực tế của việc sàng heap còn nhân với chi phí so sánh khóa.

**Không hiểu O(log n) là “luôn chậm”.** Với n lớn, log n tăng chậm; heap rất hữu ích vì không phải quét O(n) phần tử mỗi lần lấy mục ưu tiên nhất. Nhưng nếu bài toán thực sự chỉ cần FIFO, sử dụng heap thường thêm độ phức tạp và overhead không cần thiết.

### Chi phí sau khi đưa vào hàng đợi

Queue FIFO thường giữ thứ tự nhận; một mục mới đi vào cuối và không “vượt mặt” các mục trước. Priority queue phải tái tổ chức một phần heap khi có mục ưu tiên mới, nhưng chỉ dọc một đường cao O(log n), không cần sắp xếp lại toàn bộ các mục.

## 11. Bất biến và các tình huống biên

### FIFO queue

- **Rỗng:** Không có phần tử đầu; dequeue/peek thất bại theo hợp đồng.
- **Một phần tử:** enqueue thêm tiếp thì phần tử cũ vẫn ở đầu; dequeue phần tử duy nhất đưa queue về rỗng.
- **Thứ tự:** Nếu A đến trước B và cả hai chưa bị lấy, dequeue sẽ trả A trước B.

### Priority queue

- **Rỗng:** Không có mục tốt nhất; extract/peek thất bại theo hợp đồng.
- **Một phần tử:** Mục đó đương nhiên tốt nhất; sau extract queue rỗng.
- **Trùng priority:** Nếu không nêu tie-break, thứ tự trả giữa các mục cùng ưu tiên không xác định theo FIFO.
- **Trùng payload:** Hai lần enqueue cùng giá trị vẫn là **hai mục riêng biệt**, trừ khi API đặc biệt yêu cầu loại trùng.
- **Tính hợp lệ của khóa:** Các priority cần được so sánh nhất quán. Trong Python, ví dụ trộn khóa không so sánh được như chuỗi và số có thể gây TypeError.

### Thứ tự hoàn toàn không phụ thuộc vị trí trong mảng heap

Giả sử heap nội bộ là:

~~~text
[(1,B), (3,A), (1,D), (5,C)]
~~~

Thứ tự duyệt list từ trái sang phải **không phải thứ tự extract**. Chỉ **phần tử đầu heap[0]** được bảo đảm là một mục có khóa tốt nhất. Khi muốn lấy mục tiếp theo, phải pop và tái lập heap.

## 12. Thay đổi độ ưu tiên và hủy tác vụ không đơn giản như dequeue

Trong thực tế, một tác vụ đang chờ có thể tăng độ khẩn cấp, bị hủy hoặc thay đổi hạn xử lý.

### 12.1. Vì sao không sửa priority tùy tiện trong heap?

Giả sử mục A đang trong heap với khóa 5, rồi độ ưu tiên thay đổi thành 1. Nếu thay trực tiếp trường khóa của một phần tử nằm sâu trong mảng heap mà **không chạy thuật toán sửa heap**, bất biến cha–con có thể sai. Lệnh **heapq.heappop** sau đó không còn bảo đảm lấy mục tốt nhất.

Muốn hỗ trợ thay đổi khóa có vài hướng:

- **Heap có handle và bảng ánh xạ ID → vị trí:** Sửa khóa rồi sift-up/sift-down; duy trì bảng vị trí trong mọi phép hoán đổi. Một lần cập nhật thường **O(log n)**.
- **Lazy invalidation:** Đánh dấu bản ghi cũ là vô hiệu, đẩy bản ghi mới với priority mới; khi pop gặp mục cũ thì bỏ qua. Không sửa trực tiếp khóa trong heap.
- **Cấu trúc khác:** Chọn ordered set/map, bucket hoặc cấu trúc chuyên dụng nếu tập thao tác có yêu cầu đặc biệt.

### 12.2. Cài đặt lazy invalidation cần lưu ý điều gì?

Một cách phổ biến sử dụng:

~~~text
entry_finder[task_id] -> mục đang hợp lệ
heap chứa cả mục hợp lệ và mục bị vô hiệu

update(task_id, new_priority):
    đánh dấu mục cũ là REMOVED (nếu có)
    tạo mục mới với sequence mới
    cập nhật entry_finder
    heappush(mục mới)

dequeue():
    lặp heappop đến khi gặp mục còn hợp lệ
    xóa mục đó khỏi entry_finder
    trả mục
~~~

**Hậu quả về độ phức tạp:**

- Một **update** có thể mất O(log H) do heappush với H là số phần tử thực có trong heap.
- Một lần **dequeue** có thể phải bỏ nhiều mục vô hiệu trước khi gặp mục thật, nên **không bảo đảm mỗi lần dequeue vẫn O(log n) theo số mục sống**.
- Bộ nhớ heap có thể lớn hơn số tác vụ sống vì chứa các mục cũ; cần chiến lược dọn rác/tái dựng heap nếu cập nhật quá nhiều.

Nếu phải cập nhật thường xuyên, yêu cầu về **memory retention**, độ trễ và quy tắc ưu tiên trong cùng một mục cần được ghi rõ. Ví dụ, sau khi cập nhật priority, tác vụ có được xem là **mới đến** tại mức ưu tiên mới không? Việc cấp sequence mới là một lựa chọn chính sách, không phải đáp án duy nhất.

### 12.3. FIFO queue hủy phần tử giữa hàng cũng có chi phí

FIFO hỗ trợ lấy đầu O(1), nhưng nếu cần **hủy một yêu cầu cụ thể ở giữa**, deque hoặc danh sách đơn không tự cho xóa theo ID O(1). Có thể phải tìm O(n) hoặc bổ sung bảng đánh dấu và cơ chế bỏ qua mục bị hủy. Vì vậy, **chọn cấu trúc theo toàn bộ tập thao tác**, không chỉ enqueue/dequeue.

## 13. Công bằng: priority queue có thể gây starvation

Giả sử queue luôn nhận liên tục các tác vụ mức ưu tiên 1, trong khi tác vụ C có ưu tiên 5 đang chờ:

~~~text
Thời điểm t0: C(p=5) vào hàng.
t1: B1(p=1) vào, được xử lý.
t2: B2(p=1) vào, được xử lý.
t3: B3(p=1) vào, được xử lý.
...
C vẫn chưa được chọn.
~~~

Trong **strict priority scheduling**, các tác vụ ưu tiên thấp có thể phải chờ rất lâu, thậm chí không bao giờ được phục vụ nếu nguồn công việc ưu tiên cao tiếp tục đến. Đây là **starvation**.

FIFO thường đơn giản và công bằng theo **thứ tự đến**, nhưng có thể làm yêu cầu khẩn cấp chờ sau công việc dài. Priority queue giúp phục vụ yêu cầu quan trọng trước nhưng cần chính sách để hạn chế sự bất công.

### Các chiến lược giảm starvation

- **Aging:** Tăng mức ưu tiên hiệu lực của một tác vụ khi nó chờ lâu. Cần định nghĩa công thức theo thời gian và cách cập nhật cấu trúc.
- **Nhiều queue theo mức:** Chia năng lực xử lý giữa các mức theo tỷ lệ hoặc vòng luân phiên, thay vì luôn chọn mức cao nhất.
- **Giới hạn lượng việc khẩn cấp:** Chỉ cho một số nhóm được hưởng ưu tiên cao theo quy tắc minh bạch.
- **Deadline hoặc quota:** Thay đổi khóa/chính sách để phản ánh thời hạn hoặc cam kết phục vụ, thay vì chỉ một độ khẩn cấp tĩnh.

**Lưu ý về hệ thống thực:** Priority queue chỉ chọn **công việc kế tiếp trong hàng chờ**. Để ngắt một tác vụ đang chạy và chuyển ngay sang công việc có ưu tiên cao hơn, hệ thống còn cần cơ chế **preemption** và quản lý trạng thái thực thi. Một priority queue đơn thuần không tự làm việc đó.

## 14. Ứng dụng: BFS cần FIFO, Dijkstra cần ưu tiên theo khoảng cách

Hai thuật toán trên đồ thị đều giữ các đỉnh cần xử lý, nhưng **thứ tự lấy đỉnh** tạo ra tính chất khác nhau.

### 14.1. BFS với queue FIFO

Trong đồ thị **không trọng số**, BFS (Breadth-First Search) mở rộng các đỉnh theo **số cạnh** từ nguồn. FIFO bảo đảm các đỉnh được khám phá ở lớp gần được xử lý trước các đỉnh ở lớp xa hơn.

~~~python
from collections import deque


def bfs_hops(graph, start):
    hops = {start: 0}
    pending = deque([start])

    while pending:
        u = pending.popleft()
        for v in graph.get(u, []):
            if v not in hops:
                hops[v] = hops[u] + 1
                pending.append(v)

    return hops


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}
assert bfs_hops(graph, "A") == {"A": 0, "B": 1, "C": 1, "D": 2}
~~~

Với V đỉnh và E cạnh, danh sách kề và các phép tra cứu tập từ điển O(1) trung bình, BFS có thời gian **O(V + E)** và bộ nhớ phụ **O(V)**.

### 14.2. Dijkstra với priority queue

Trong đồ thị có **trọng số cạnh không âm**, Dijkstra liên tục lấy đỉnh có **khoảng cách tạm thời nhỏ nhất**. Đó là quy tắc **min-priority**, không phải FIFO.

Xét:

~~~text
A --(10)--> B
|
(1)
v
C --(1)--> B
~~~

Đường A → B có **1 cạnh** nhưng tổng trọng số 10. Đường A → C → B có **2 cạnh** nhưng tổng trọng số **2**, mới là đường ngắn hơn theo trọng số.

BFS theo số cạnh không giải quyết đúng mục tiêu tối thiểu hóa tổng trọng số trong ví dụ. Dijkstra cần đưa các ứng viên theo **khoảng cách hiện biết** vào priority queue.

~~~python
import heapq


def dijkstra(graph, start):
    distances = {start: 0}
    pending = [(0, start)]  # (khoảng cách, đỉnh)

    while pending:
        distance, u = heapq.heappop(pending)

        # Bỏ mục cũ có khoảng cách không còn tốt nhất.
        if distance != distances[u]:
            continue

        for v, weight in graph.get(u, []):
            if weight < 0:
                raise ValueError("Dijkstra requires nonnegative weights")
            candidate = distance + weight

            if v not in distances or candidate < distances[v]:
                distances[v] = candidate
                heapq.heappush(pending, (candidate, v))

    return distances


weighted = {
    "A": [("B", 10), ("C", 1)],
    "B": [],
    "C": [("B", 1)],
}
assert dijkstra(weighted, "A") == {"A": 0, "B": 2, "C": 1}
~~~

Ví dụ trên dùng **lazy deletion**: một đỉnh có thể có nhiều mục trong heap; mục có khoảng cách cũ được bỏ qua khi pop. Các đỉnh là chuỗi nên tuple có thể so sánh nếu bằng khoảng cách. Trong API tổng quát với payload không so sánh được, thêm **sequence** để phá hòa như phần 9.

Với biến thể lazy heap này, một cận phổ thông là **O((V + E) log(V + E))** trong trường hợp tổng quát, khi số mục heap có thể theo số lần cải thiện khoảng cách; bộ nhớ phụ có thể lên tới **O(V + E)**. Với cấu trúc hỗ trợ decrease-key phù hợp, các phân tích Dijkstra thường nêu **O((V + E) log V)**. Những cận này phụ thuộc cách cài đặt và giả định về đồ thị.

**Điều kiện quan trọng:** Dijkstra thông thường **không bảo đảm đúng** nếu có cạnh âm. Priority queue không thể tự sửa một thuật toán được áp dụng ngoài tiền điều kiện của nó.

## 15. Ứng dụng: xử lý sự kiện theo thời gian

Một bộ mô phỏng sự kiện rời rạc có các sự kiện:

~~~text
Sự kiện A xảy ra lúc t=12
Sự kiện B xảy ra lúc t= 5
Sự kiện C xảy ra lúc t= 9
~~~

Nếu tất cả cùng nằm trong danh sách chờ nhưng được tạo theo thứ tự A, B, C:

- **FIFO:** xử lý A rồi B rồi C, **không đúng thứ tự thời gian**.
- **Min-priority queue với priority = thời điểm:** xử lý B (t=5), C (t=9), A (t=12).

~~~python
events = StableMinPriorityQueue()
events.enqueue("A", priority=12)
events.enqueue("B", priority=5)
events.enqueue("C", priority=9)

assert [events.dequeue() for _ in range(3)] == ["B", "C", "A"]
~~~

Nếu hai sự kiện có cùng thời điểm, quy tắc **sequence** giữ thứ tự đưa vào. Nhưng ứng dụng có thể yêu cầu quy tắc phá hòa khác, chẳng hạn sự kiện “hủy” trước sự kiện “thực hiện”; khi ấy phải thiết kế khóa rõ ràng, không dựa mù vào thứ tự đến.

## 16. Khi nào nên chọn FIFO, khi nào chọn priority queue?

### Chọn FIFO nếu:

- Thứ tự đến là điều quan trọng nhất: yêu cầu đến trước được phục vụ trước.
- Không có nhu cầu cho một phần tử mới “vượt hàng”.
- Ưu tiên thiết kế đơn giản, chi phí enqueue/dequeue O(1) với cấu trúc thích hợp.
- Bài toán cần mở rộng theo lớp như BFS trên đồ thị không trọng số.

### Chọn priority queue nếu:

- Mục có khóa tốt nhất phải được lấy trước, bất kể thời điểm đến.
- Cần chọn công việc theo mức khẩn cấp, deadline, khoảng cách tạm thời hoặc thời điểm sự kiện.
- Có thể chấp nhận O(log n) cho insert/extract với binary heap.
- Đã xác định rõ tie-break, yêu cầu fairness, và cách xử lý thay đổi/hủy khóa ưu tiên.

### Khi cả hai chưa đủ

Một hệ thống có thể cần **nhiều FIFO queue, mỗi queue ứng với một priority**, hoặc chính sách round-robin có quota. Nếu cần thêm/xóa ở hai đầu theo ý người dùng, **deque** có thể là cấu trúc phù hợp hơn. Nếu cần tìm min và max đồng thời, có thể phải cân nhắc cấu trúc **double-ended priority queue** hoặc cấu trúc có hỗ trợ hai cực trị.

**Câu hỏi quyết định:** “Phần tử nào phải được xử lý tiếp theo, theo **thời gian đến** hay theo **khóa ưu tiên**?” Trả lời được câu này trước khi chọn cách lưu trữ.

## 17. Những ngộ nhận và lỗi thường gặp

1. **“Priority queue vẫn phải phục vụ theo thứ tự đến.”** Không. Nó chọn theo khóa ưu tiên; FIFO chỉ áp dụng cho các mức bằng nhau nếu hợp đồng yêu cầu stable.
2. **“Heap là một list đã sắp xếp.”** Sai. Heap chỉ bảo đảm tính chất cha–con và phần tử tốt nhất ở gốc, không sắp xếp toàn bộ.
3. **“Dùng deque là có priority queue.”** Sai. Deque chỉ cung cấp thao tác hai đầu; nó không tự chọn theo khóa.
4. **“Số priority lớn hơn luôn được lấy trước.”** Không. Min-priority hoặc max-priority do ứng dụng quyết định.
5. **“heapq tự giữ thứ tự đến khi cùng priority.”** Không. Với tuple (priority, name), việc phá hòa còn phụ thuộc name; với payload không so sánh được có thể báo lỗi.
6. **“Chèn priority cao sẽ tự ngắt công việc đang chạy.”** Không. Điều đó cần cơ chế điều phối và preemption riêng.
7. **“Lấy min trong heap là O(1) vì min ở heap[0].”** Chỉ **peek O(1)**; **pop** còn phải khôi phục heap nên thường O(log n).
8. **“Có thể sửa trường priority trong mục heap mà không tái cấu trúc.”** Không an toàn đối với bất biến heap.
9. **“Dijkstra chỉ là BFS dùng heap thay deque.”** Không đủ. Dijkstra dùng relax cạnh theo trọng số không âm; thay cấu trúc mà không đổi thuật toán và tiền điều kiện sẽ không đúng.
10. **“Priority queue luôn công bằng hơn FIFO.”** Không. Ưu tiên nghiêm ngặt có thể khiến tác vụ ưu tiên thấp bị đói tài nguyên lâu dài.
11. **“Các mục trùng payload là cùng một mục.”** Không nhất thiết. Một priority queue dạng đa tập có thể chứa nhiều lần enqueue cùng payload và phải lấy ra đủ số lần.
12. **“O(1) dequeue đồng nghĩa việc xử lý tác vụ O(1).”** Không. Chi phí lấy mục ra khỏi queue tách biệt với chi phí **thực thi** tác vụ đó.

## 18. Bộ kiểm thử nhỏ để xác nhận hợp đồng

Các trường hợp biên hữu ích:

- **Queue rỗng:** peek/dequeue phải báo lỗi hoặc trả kết quả thất bại rõ ràng; không được âm thầm trả dữ liệu không tồn tại.
- **Một phần tử:** peek không giảm size; dequeue trả đúng mục và đưa queue về rỗng.
- **Trùng priority:** Stable priority queue giữ thứ tự đến của các mục cùng priority.
- **Mục khẩn cấp đến sau:** Priority queue có thể lấy trước; FIFO không được đảo hàng.
- **Trùng payload:** Hai mục riêng vẫn có thể tồn tại và được lấy hai lần.
- **Thứ tự và số phần tử:** Mỗi enqueue thành công tăng size một, mỗi dequeue thành công giảm một.

~~~python
def verify_stable_priority_queue():
    pq = StableMinPriorityQueue()
    assert pq.is_empty()

    for operation in (pq.peek, pq.dequeue):
        try:
            operation()
        except IndexError:
            pass
        else:
            raise AssertionError("Expected IndexError for empty queue")

    payload = {"id": 1}  # dict không có thứ tự so sánh với dict khác.
    pq.enqueue(payload, 2)
    pq.enqueue({"id": 2}, 2)
    pq.enqueue({"id": 3}, 1)
    assert len(pq) == 3

    assert pq.peek() == {"id": 3}
    assert len(pq) == 3
    assert pq.dequeue() == {"id": 3}
    assert pq.dequeue() == {"id": 1}
    assert pq.dequeue() == {"id": 2}
    assert pq.is_empty()


verify_stable_priority_queue()
~~~

Ví dụ dùng **dict** làm payload để cho thấy trường **sequence** tránh phải so sánh các payload vốn không có thứ tự tự nhiên. Các bài kiểm thử này xác nhận hợp đồng của lớp minh họa; chúng **không thay thế** kiểm thử tải, lỗi cấp phát, khóa so sánh bất thường hoặc tính đồng thời trong hệ thống thật.

## 19. Tự kiểm tra

**Câu 1.** Hàng đợi thường và hàng đợi ưu tiên khác nhau ở quy tắc chọn phần tử nào để dequeue?

**Câu 2.** A(p=3), B(p=1), C(p=5), D(p=1) lần lượt đến. Hãy viết thứ tự lấy ra của FIFO và min-priority queue **ổn định**.

**Câu 3.** Nếu B và D cùng priority nhưng priority queue không cam kết stable, có bắt buộc B luôn được lấy trước D không?

**Câu 4.** Vì sao **deque** không tự động là priority queue, dù có thể thêm/lấy phần tử ở cả hai đầu?

**Câu 5.** Mô tả bất biến cha–con của **binary min-heap**. Mảng lưu heap có phải được sắp xếp tăng dần hoàn toàn không?

**Câu 6.** Với n mục, thời gian insert, peek và extract-min của binary heap là gì? Tại sao extract-min không chỉ O(1)?

**Câu 7.** Trong Python, thêm trường **sequence** vào tuple (priority, sequence, payload) giải quyết hai vấn đề nào?

**Câu 8.** Một queue FIFO dùng Python list với **append(x)** và **pop(0)** có nhược điểm gì về độ phức tạp?

**Câu 9.** Một priority queue có 1000 tác vụ và liên tục nhận tác vụ ưu tiên rất cao. Điều gì có thể xảy ra với tác vụ ưu tiên thấp và có thể giảm rủi ro bằng cách nào?

**Câu 10.** Vì sao **BFS** dùng queue FIFO cho đường ngắn nhất theo số cạnh, còn **Dijkstra** dùng min-priority queue cho trọng số không âm?

**Câu 11.** Một tác vụ đang chạy. Đưa tác vụ khẩn cấp hơn vào priority queue có tự động ngắt tác vụ đang chạy không?

**Câu 12.** Nếu cập nhật priority của một mục đang nằm trong heap, vì sao không nên chỉ thay khóa tại vị trí cũ rồi gọi heappop?

**Câu 13.** Với dữ liệu ưu tiên 4, 2, 8, 1, 3, một min-priority queue sẽ extract theo thứ tự ưu tiên nào? Một FIFO queue sẽ lấy theo thứ tự nào?

**Câu 14.** Nêu một workload mà danh sách không sắp xếp có thể hợp lý hơn heap cho priority queue, và giải thích.

**Câu 15.** Trong mô phỏng sự kiện, sự kiện đến trước có thời gian dự kiến t=20, còn sự kiện đến sau có thời gian t=5. Nên chọn FIFO hay min-priority queue theo thời gian? Vì sao?

<details>
<summary>Gợi ý đáp án</summary>

1. FIFO chọn phần tử **đến sớm nhất** đang chờ; priority queue chọn phần tử có **khóa ưu tiên tốt nhất** theo chính sách min/max.
2. FIFO: **A, B, C, D**. Min-priority stable: **B, D, A, C**.
3. **Không**. Nếu không có quy định phá hòa theo thời gian, các mục cùng priority có thể được lấy theo thứ tự khác.
4. Deque hỗ trợ thao tác ở hai đầu theo yêu cầu của mã gọi, không có hợp đồng tự chọn khóa tốt nhất trong toàn bộ tập mục.
5. Khóa cha **≤ khóa các con**. Không cần toàn bộ mảng heap tăng dần; chỉ gốc bảo đảm có khóa nhỏ nhất.
6. Insert **O(log n)**, peek **O(1)**, extract-min **O(log n)**. Sau bỏ gốc phải chuyển phần tử cuối và sift-down để khôi phục heap.
7. Giữ **FIFO khi priority bằng nhau** và tránh việc Python phải so sánh **payload** không có thứ tự so sánh.
8. **pop(0)** thường **O(n)** vì dịch chuyển các phần tử còn lại; deque.popleft() hỗ trợ O(1).
9. Tác vụ ưu tiên thấp có thể **starvation**. Có thể dùng **aging**, quota, nhiều queue theo mức hoặc chính sách chia tài nguyên.
10. BFS mở rộng theo lớp số cạnh; Dijkstra cần ưu tiên khoảng cách tạm thời nhỏ nhất để xử lý đúng trọng số không âm.
11. **Không**. Priority queue chỉ ảnh hưởng lần chọn kế tiếp; ngắt công việc đang chạy cần cơ chế **preemption** riêng.
12. Sửa trực tiếp có thể phá bất biến cha–con; cần sửa heap bằng sift-up/down, hoặc thay bằng bản ghi mới kèm đánh dấu mục cũ vô hiệu.
13. Min-priority: **1, 2, 3, 4, 8**. FIFO: **4, 2, 8, 1, 3**.
14. Nếu thêm cực nhiều mục nhưng hầu như không bao giờ lấy mục tốt nhất, chèn vào list chưa sắp xếp **O(1)** có thể có lợi; trả giá O(n) lúc cần tìm/lấy min.
15. **Min-priority queue** với khóa thời gian sự kiện, để xử lý t=5 trước t=20. FIFO theo thời gian đến không bảo đảm đúng thứ tự thời gian xảy ra.

</details>

## Ghi nhớ

**Hàng đợi thường** tuân thủ **FIFO**, chọn phần tử đến trước. **Hàng đợi ưu tiên** chọn phần tử theo **khóa ưu tiên**; các phần tử bằng ưu tiên có được phục vụ theo thứ tự đến hay không phụ thuộc **hợp đồng ổn định**. **Deque** cung cấp thao tác hai đầu, còn **binary heap** là cách cài priority queue phổ biến, không phải đồng nghĩa với ADT này.

Với cấu trúc phù hợp, FIFO enqueue/dequeue có thể **O(1)**; binary heap insert/extract-min thường **O(log n)** và peek-min **O(1)**. Việc chọn cấu trúc phải xuất phát từ **thứ tự xử lý cần bảo đảm**, sau đó mới xét bất biến, chi phí bộ nhớ, độ trễ, xử lý trùng khóa, thay đổi priority và tính công bằng của hệ thống.
