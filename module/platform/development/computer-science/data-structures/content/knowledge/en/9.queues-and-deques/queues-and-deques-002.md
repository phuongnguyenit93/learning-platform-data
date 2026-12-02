# Hàng đợi bằng danh sách đơn có đầu và cuối

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Hàng đợi và deque

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích quy tắc **FIFO (First In, First Out)** và hợp đồng các phép **enqueue**, **dequeue**, **peek/front**, **is_empty**.
2. Biểu diễn hàng đợi bằng **danh sách liên kết đơn** với hai tham chiếu **head** (đầu) và **tail** (cuối), cùng biến đếm **size** khi cần.
3. Cập nhật đúng liên kết **next**, **head**, **tail** khi thêm cuối và lấy đầu, đặc biệt ở trạng thái **rỗng** và **chỉ có một nút**.
4. Phát biểu, kiểm tra và giải thích **bất biến biểu diễn**, từ đó chứng minh rằng các thao tác giữ đúng thứ tự FIFO.
5. Phân tích vì sao **enqueue/dequeue đều O(1)** khi có head và tail; phân biệt với cách chỉ có head, Python list, mảng vòng và deque.
6. Vận dụng queue trong xử lý tác vụ tuần tự và **duyệt rộng BFS**, đồng thời nhận biết chi phí bộ nhớ và các giới hạn của cài đặt liên kết đơn.

## 1. Bài toán: tác vụ đến trước được xử lý trước

Giả sử dịch vụ nhận các yêu cầu in tài liệu theo thứ tự:

~~~text
Thời điểm nhận:         1          2          3
Yêu cầu:               A          B          C

Thứ tự cần xử lý:       A   ->     B   ->     C
~~~

Nếu dịch vụ muốn tôn trọng thứ tự đến, nó cần **hàng đợi (queue)** theo nguyên tắc **FIFO — vào trước, ra trước**. Phần tử đến sớm nhất đang chờ sẽ được lấy ra trước:

~~~text
ĐẦU (front/head)                              CUỐI (rear/tail)
       |                                            |
       v                                            v
   +-------+        +-------+        +-------+
   |   A   | -----> |   B   | -----> |   C   | -----> None
   +-------+        +-------+        +-------+
       ^                                            ^
    dequeue()                                    enqueue(D)
     lấy A                                   thêm phía sau C
~~~

Khi **enqueue(D)**, thứ tự logic trở thành **A, B, C, D**. Khi **dequeue()**, kết quả trả về là **A**, và phần còn lại là **B, C, D**.

Điểm cốt lõi: **thêm ở một đầu, lấy ở đầu đối diện**. Điều này khác **stack** (LIFO), vốn thêm và lấy tại cùng một đỉnh.

## 2. Queue là ADT; linked list là cách biểu diễn

**Kiểu dữ liệu trừu tượng (ADT)** mô tả những gì mã sử dụng được phép kỳ vọng, không bắt buộc một bố trí bộ nhớ cụ thể.

Với một queue, trạng thái logic được mô tả bằng dãy:

~~~text
Q = [q0, q1, ..., q(n-1)]

q0       : phần tử đầu, được enqueue sớm nhất trong các phần tử còn lại
q(n-1)   : phần tử cuối, được enqueue gần nhất
n        : số phần tử đang nằm trong queue
~~~

Hợp đồng cơ bản:

| Phép toán | Điều kiện | Kết quả quan sát | Trạng thái sau |
| --- | --- | --- | --- |
| **enqueue(x)** | Có khả năng nhận thêm phần tử | Thêm x vào cuối | Q' = Q nối thêm [x] |
| **dequeue()** | Q không rỗng | Trả q0 | Q' bỏ phần tử đầu |
| **peek() / front()** | Q không rỗng | Trả q0 | Q không thay đổi |
| **is_empty()** | Không có | Trả true khi n = 0 | Q không thay đổi |
| **size() / len()** | Không có | Trả n | Q không thay đổi |

Khi hàng đợi rỗng, **dequeue** và **peek** không có giá trị đầu để trả. Cần một hợp đồng lỗi rõ ràng; ví dụ Python trong bài chọn **IndexError**. Queue có sức chứa cố định có thể từ chối enqueue khi đầy; queue liên kết động có thể thất bại vì thiếu bộ nhớ. Các điều kiện đó không làm thay đổi quy tắc FIFO.

**Đừng nhầm:** Queue không tự sắp xếp theo giá trị hay độ ưu tiên. Một yêu cầu quan trọng đến sau không tự vượt lên đầu hàng nếu ta chỉ dùng FIFO.

### Vì sao chọn danh sách liên kết đơn?

Một **nút (node)** chứa dữ liệu và liên kết đến nút tiếp theo:

~~~text
Node:
    value : dữ liệu
    next  : nút kế tiếp hoặc None
~~~

Danh sách liên kết đơn giữ thứ tự logic bằng các con trỏ/tham chiếu **next**, không đòi hỏi các nút nằm liên tiếp trong bộ nhớ. Với queue, ta thêm ở **tail** và lấy ở **head**. Nếu duy trì cả hai tham chiếu, không cần đi qua toàn bộ danh sách trong mỗi thao tác.

## 3. Mô hình có head, tail và size

Ta chọn danh sách **tuyến tính** (không vòng):

~~~text
head                                           tail
  |                                              |
  v                                              v
[ A | next ] ---> [ B | next ] ---> [ C | None ]
  ^                                              ^
  |                                              |
phần tử đầu                                 phần tử cuối

size = 3
~~~

Ý nghĩa của các thành phần:

- **head:** Tham chiếu đến nút đầu tiên sẽ được dequeue; bằng **None** nếu rỗng.
- **tail:** Tham chiếu đến nút cuối cùng để enqueue nhanh; bằng **None** nếu rỗng.
- **next:** Liên kết từ mỗi nút tới nút ngay sau nó.
- **size:** Số nút logic hiện có; giữ biến đếm để trả độ dài O(1). Nếu không duy trì size, muốn đếm toàn bộ thường phải duyệt O(n).

### Ba trạng thái quan trọng

~~~text
(1) HÀNG ĐỢI RỖNG
    head = None
    tail = None
    size = 0

(2) ĐÚNG MỘT NÚT
    head --+
           v
         [ A | None ]
           ^
    tail --+
    size = 1

(3) TỪ HAI NÚT TRỞ LÊN
    head -> [ A ] -> [ B ] -> [ C ] -> None
                                ^
                               tail
    size = 3
~~~

Trong trạng thái chỉ có một nút, **head và tail là hai tham chiếu đến cùng một nút**, không phải hai nút có giá trị giống nhau.

## 4. Bất biến biểu diễn: tiêu chuẩn để biết queue đúng

Trước và sau một thao tác thành công, cấu trúc phải duy trì các bất biến:

1. **size ≥ 0**.
2. **size = 0** khi và chỉ khi **head is None** và **tail is None**.
3. Nếu **size > 0**, head và tail đều khác None.
4. Từ head, đi theo next phải gặp **đúng size nút** rồi kết thúc ở None; không được có chu trình.
5. Khi không rỗng, **tail là nút cuối có thể tới được từ head**, và **tail.next is None**.
6. Các phần tử theo đường đi từ head tới tail chính là dãy FIFO; thao tác không được tự đảo thứ tự của các phần tử đang chờ.

Các bất biến này giúp phát hiện lỗi khó nhìn thấy: một queue vẫn có thể đọc ra A, B nhưng **tail** lại trỏ sai, khiến lần enqueue sau làm mất nút hoặc tạo nhánh không thể duyệt đến.

Với danh sách liên kết **vòng**, tail.next có thể trỏ về head; đó là một biểu diễn khác, **không** tuân bất biến tail.next is None và không dùng nguyên xi mã giả trong bài.

## 5. Enqueue: thêm một nút vào cuối

**Yêu cầu:** Nhận x, tạo nút mới chứa x, đưa nó vào cuối queue; mọi phần tử cũ giữ nguyên thứ tự. size tăng đúng một.

### 5.1. Trường hợp queue không rỗng

Ban đầu:

~~~text
head -> [ A ] -> [ B ] -> None
                  ^
                 tail
~~~

Thêm C:

1. Tạo **new_node = Node(C)** với **new_node.next = None**.
2. Gán **tail.next = new_node** bằng tham chiếu tail **cũ**.
3. Gán **tail = new_node**.
4. Tăng size thêm 1.

~~~text
Sau enqueue(C):
head -> [ A ] -> [ B ] -> [ C ] -> None
                            ^
                           tail mới
~~~

Chỉ có một liên kết **next** ở cuối và biến tail bị thay đổi; không có nút A hoặc B nào phải dịch chuyển.

### 5.2. Trường hợp queue rỗng

Nếu **head = tail = None**, không thể thực hiện **tail.next = new_node** vì tail chưa có nút.

Thao tác đúng là:

~~~text
enqueue(A) trên queue rỗng:

head ----+
         v
       [ A | None ]
         ^
tail ----+

size = 1
~~~

Nút mới vừa là đầu vừa là cuối, nên phải gán **cả head và tail**.

### 5.3. Mã giả enqueue

~~~text
enqueue(x):
    new_node = Node(value=x, next=null)

    if tail == null:          # Queue đang rỗng
        head = new_node
        tail = new_node
    else:
        tail.next = new_node  # Nối từ tail cũ
        tail = new_node       # Cập nhật tail mới

    size = size + 1
~~~

**Độ phức tạp:** Thao tác liên kết cần **O(1)** thời gian khi đã có tail, theo mô hình cấp phát một nút có chi phí hằng số; cần thêm **O(1)** bộ nhớ cho nút mới, không tính payload có kích thước biến đổi.

### 5.4. Vì sao thứ tự hai phép gán quan trọng?

Sai:

~~~python
self._tail = new_node
self._tail.next = new_node
~~~

Sau dòng đầu tiên, **self._tail** đã trỏ đến nút mới. Dòng thứ hai khiến **nút mới trỏ vào chính nó**, và nút cuối cũ không được nối với nút mới. Đây là lỗi tạo chu trình tự trỏ và mất đường đi từ head.

Đúng:

~~~python
self._tail.next = new_node
self._tail = new_node
~~~

Hoặc có thể lưu **old_tail** rồi cập nhật qua biến đó. Yêu cầu cốt lõi: **nối từ nút cuối cũ trước khi thay tham chiếu tail**.

## 6. Dequeue: lấy và bỏ nút đầu

**Yêu cầu:** Nếu queue không rỗng, trả giá trị của phần tử đầu cũ, đồng thời loại nút đó khỏi queue; size giảm đúng một. Những nút còn lại phải giữ nguyên thứ tự.

### 6.1. Có ít nhất hai nút

~~~text
Trước:
head -> [ A ] -> [ B ] -> [ C ] -> None
                           ^
                          tail

dequeue() trả A.

Sau:
head -> [ B ] -> [ C ] -> None
                  ^
                 tail
~~~

Trình tự:

1. Kiểm tra **head** không phải None.
2. Lưu **giá trị ở head cũ** để trả về.
3. Gán **head = head.next**.
4. Giảm size; nếu head mới khác None thì giữ tail cũ.
5. Loại nút đầu cũ khỏi cấu trúc; trong môi trường cần tự giải phóng bộ nhớ thì xử lý vòng đời nút đã lấy một cách phù hợp.

Không cần đi dọc danh sách, vì head chứa trực tiếp vị trí cần lấy.

### 6.2. Chỉ còn một nút — trường hợp quan trọng nhất

~~~text
Trước: head/tail -> [ A | None ], size = 1

dequeue() trả A

Sau:
head = None
tail = None
size = 0
~~~

Gán **head = head.next** sẽ đưa head về None. Nhưng nếu quên **tail = None**, cấu trúc có trạng thái sai:

~~~text
SAI:
head = None
tail -> [ A | None ]    # Nút A đã bị lấy khỏi queue
size = 0
~~~

Một lần enqueue(B) sau đó có thể nối B vào nút A **không còn thuộc queue**, trong khi head vẫn bằng None. Hậu quả là B không thể duyệt đến từ head và bất biến FIFO bị phá vỡ.

**Quy tắc:** Sau khi dời head, **nếu head mới là None thì tail cũng phải là None**.

### 6.3. Queue rỗng

Nếu head là None, không tồn tại phần tử đầu để trả. Theo hợp đồng ví dụ, **dequeue() báo IndexError và không thay đổi trạng thái**.

~~~text
dequeue():
    if head == null:
        raise EmptyQueue

    old_head = head
    value = old_head.value
    head = old_head.next
    size = size - 1

    if head == null:
        tail = null

    # Trong môi trường quản lý bộ nhớ thủ công,
    # giải phóng hoặc bàn giao nút cũ theo hợp đồng riêng.
    return value
~~~

**Độ phức tạp:** O(1) thao tác trên tham chiếu và biến đếm, không phụ thuộc số phần tử đang chờ. Chi phí quản lý đối tượng cụ thể phụ thuộc ngôn ngữ và allocator.

## 7. Peek/front, is_empty và size

Ba phép này **không thay đổi cấu trúc**:

~~~text
peek():
    if head == null:
        raise EmptyQueue
    return head.value

is_empty():
    return size == 0

size():
    return n
~~~

Ví dụ:

~~~text
Q = [A, B, C]  (đầu -> cuối)

peek()     -> trả A; Q vẫn [A, B, C]
peek()     -> trả A; Q vẫn [A, B, C]
dequeue()  -> trả A; Q thành [B, C]
peek()     -> trả B; Q vẫn [B, C]
~~~

**Không nên dùng None làm tín hiệu rỗng một cách mơ hồ.** Nếu người dùng được phép **enqueue(None)**, thì **peek() trả None** có thể là kết quả hợp lệ khi queue **không rỗng**. Một API nên lựa chọn rõ: phát sinh ngoại lệ, trả kiểu Optional/Result có phân biệt, hay dùng phương thức kiểm tra trạng thái.

## 8. Cài đặt Python hoàn chỉnh

Phiên bản sau đóng gói các nút nội bộ và duy trì **head**, **tail**, **size**. Lớp không công bố tham chiếu nút ra ngoài; người gọi chỉ thao tác với **giá trị** theo giao diện queue.

~~~python
class _Node:
    __slots__ = ("value", "next")

    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class LinkedQueue:
    __slots__ = ("_head", "_tail", "_size")

    def __init__(self):
        self._head = None
        self._tail = None
        self._size = 0

    def enqueue(self, value):
        new_node = _Node(value)

        if self._tail is None:      # Hàng đợi rỗng
            self._head = new_node
            self._tail = new_node
        else:
            self._tail.next = new_node
            self._tail = new_node

        self._size += 1

    def dequeue(self):
        if self._head is None:
            raise IndexError("dequeue from empty queue")

        old_head = self._head
        value = old_head.value
        self._head = old_head.next
        self._size -= 1

        if self._head is None:
            self._tail = None      # Đã lấy nút cuối cùng

        old_head.next = None       # Tách liên kết từ nút đã lấy
        return value

    def peek(self):
        if self._head is None:
            raise IndexError("peek from empty queue")
        return self._head.value

    def is_empty(self):
        return self._size == 0

    def __len__(self):
        return self._size

    def to_list(self):
        """Chỉ phục vụ quan sát/kiểm thử; mất O(n)."""
        result = []
        current = self._head
        while current is not None:
            result.append(current.value)
            current = current.next
        return result
~~~

### Sử dụng hàng đợi

~~~python
q = LinkedQueue()
assert q.is_empty()
assert len(q) == 0

q.enqueue("A")
q.enqueue("B")
q.enqueue("C")
assert q.to_list() == ["A", "B", "C"]
assert q.peek() == "A"
assert len(q) == 3

assert q.dequeue() == "A"
assert q.dequeue() == "B"
assert q.peek() == "C"
assert q.dequeue() == "C"

assert q.is_empty()
assert len(q) == 0

q.enqueue("D")               # Thêm lại sau khi đã lấy hết
assert q.to_list() == ["D"]
assert q.dequeue() == "D"
assert q.is_empty()
~~~

Trong phương thức **dequeue**, dòng **old_head.next = None** làm nút đã tách không còn liên kết tới chuỗi còn lại. Vì **old_head** là nút nội bộ và mã sử dụng không giữ tham chiếu đến nó, dòng này không cần thiết để giữ FIFO trong ví dụ đơn luồng; nó giúp diễn đạt rõ việc tách nút. Trong ngôn ngữ quản lý bộ nhớ thủ công, cần chính sách hủy/giải phóng nút riêng. Không coi phép gán None là thao tác tự động giải phóng tức thời trên mọi runtime.

**Giới hạn:** Ví dụ này **không an toàn cho nhiều luồng truy cập đồng thời** nếu không có cơ chế đồng bộ. Tính đúng của các phép gán trên một luồng không tự suy ra queue đáp ứng hợp đồng thread-safe.

## 9. Diễn tiến các thao tác hỗn hợp

Một cách kiểm tra tốt là ghi **head**, **tail**, **size** sau từng thao tác. Ví dụ với queue bắt đầu rỗng:

| Bước | Thao tác | Kết quả trả về | Dãy từ head đến tail | head | tail | size |
| ---: | --- | --- | --- | --- | --- | ---: |
| 0 | Khởi tạo | — | [] | None | None | 0 |
| 1 | enqueue(10) | — | [10] | 10 | 10 | 1 |
| 2 | enqueue(20) | — | [10, 20] | 10 | 20 | 2 |
| 3 | peek() | 10 | [10, 20] | 10 | 20 | 2 |
| 4 | dequeue() | 10 | [20] | 20 | 20 | 1 |
| 5 | enqueue(30) | — | [20, 30] | 20 | 30 | 2 |
| 6 | dequeue() | 20 | [30] | 30 | 30 | 1 |
| 7 | dequeue() | 30 | [] | None | None | 0 |
| 8 | enqueue(40) | — | [40] | 40 | 40 | 1 |

Trong bảng này, các ô head/tail là **giá trị lưu trong nút được trỏ đến** để dễ quan sát; trong cài đặt thực, head/tail giữ **tham chiếu đến nút**, không chỉ giá trị 10/20/30/40. Nếu có hai nút cùng giá trị, vẫn phải phân biệt chúng bằng **danh tính nút**.

### Dòng chuyển trạng thái quan trọng

~~~text
RỖNG  --enqueue(A)-->  MỘT NÚT  --enqueue(B)-->  NHIỀU NÚT
  ^                       |                        |
  |                       | dequeue()              | dequeue()
  +-----------------------+                        v
                                           MỘT HOẶC NHIỀU NÚT
~~~

Lỗi thường xảy ra tại các chuyển trạng thái **rỗng ↔ một nút**, vì chúng tác động đồng thời tới cả hai tham chiếu.

## 10. Kiểm tra bất biến bằng một hàm độc lập

Trong lúc học hoặc kiểm thử, có thể duyệt toàn bộ queue và kiểm tra số nút thực:

~~~python
def assert_queue_valid(q):
    assert q._size >= 0

    if q._size == 0:
        assert q._head is None
        assert q._tail is None
        return

    assert q._head is not None
    assert q._tail is not None
    assert q._tail.next is None

    current = q._head
    last = None
    count = 0

    while current is not None:
        count += 1
        assert count <= q._size, "cycle or wrong size"
        last = current
        current = current.next

    assert count == q._size
    assert last is q._tail
~~~

Hàm này chỉ được dùng để **kiểm thử bất biến**, nên nó cố ý đọc các trường nội bộ. Vì cần duyệt n nút, chi phí kiểm tra là **O(n)**; không nên thêm nó vào mỗi enqueue/dequeue rồi vẫn khẳng định toàn bộ phương thức có thời gian O(1).

### Bộ kiểm thử trạng thái biên

~~~python
def check_linked_queue():
    q = LinkedQueue()
    assert_queue_valid(q)

    # Rỗng: hai phép đọc/lấy không thành công và không sửa trạng thái.
    for action in (q.dequeue, q.peek):
        try:
            action()
        except IndexError:
            pass
        else:
            raise AssertionError("Expected IndexError on empty queue")
    assert_queue_valid(q)

    # Chỉ một nút: head và tail phải cùng là nút đó.
    q.enqueue("only")
    assert q._head is q._tail
    assert q.peek() == "only"
    assert_queue_valid(q)

    assert q.dequeue() == "only"
    assert q._head is None and q._tail is None
    assert_queue_valid(q)

    # Có thể enqueue lại sau khi đã rỗng hoàn toàn.
    for x in (1, 2, 3):
        q.enqueue(x)
        assert_queue_valid(q)

    assert [q.dequeue(), q.dequeue(), q.dequeue()] == [1, 2, 3]
    assert_queue_valid(q)

    # None có thể là dữ liệu hợp lệ; không lẫn với trạng thái rỗng.
    q.enqueue(None)
    assert not q.is_empty()
    assert q.peek() is None
    assert q.dequeue() is None
    assert q.is_empty()
    assert_queue_valid(q)


check_linked_queue()
~~~

Những ca **rỗng**, **một nút**, **nhiều nút**, **lấy hết rồi thêm lại**, **giá trị None** giúp phát hiện phần lớn lỗi cập nhật head/tail và cách sử dụng sentinel.

## 11. Chứng minh ngắn rằng cài đặt giữ FIFO

Giả sử queue ban đầu hợp lệ và dãy trừu tượng là **Q = [q0, ..., q(n-1)]**.

### Trường hợp enqueue(x)

- Nếu Q rỗng, new_node được gán cho cả head và tail, tạo dãy **[x]**. Bất biến giữ đúng vì có một nút duy nhất và **next = None**.
- Nếu Q không rỗng, gán **tail cũ.next = new_node** rồi **tail = new_node**. Từ head vẫn đi qua tất cả các nút cũ theo thứ tự trước khi tới x. Dãy mới là **Q nối thêm [x]**.

Không có nút cũ nào bị xóa hay đảo vị trí. Thế nên một phần tử đến sau không vượt lên trước phần tử đến trước.

### Trường hợp dequeue()

- Nếu Q rỗng, phương thức phát sinh lỗi và không sửa cấu trúc.
- Nếu Q có ít nhất hai phần tử, giá trị trả về là **q0**, head chuyển tới q1, tail giữ nguyên. Dãy mới là **[q1, ..., q(n-1)]**.
- Nếu Q chỉ có một phần tử, giá trị trả về là q0 và cả head/tail trở về None, tạo queue rỗng.

Như vậy **dequeue luôn lấy phần tử đã được enqueue sớm nhất trong số phần tử chưa bị lấy**. Đây chính là FIFO.

### Trường hợp peek()

Khi không rỗng, peek trả **head.value = q0** mà không thay đổi liên kết hay size, nên không làm mất thứ tự FIFO.

Các phép toán duy trì dãy logic và bất biến từ trạng thái rỗng; suy ra mọi chuỗi thao tác hợp lệ đều cho hành vi đúng theo queue ADT.

## 12. Phân tích độ phức tạp

Với n phần tử, giả sử mỗi lần cấp phát một nút là O(1) theo mô hình thuật toán:

| Thao tác | Linked queue có head + tail | Linked queue chỉ giữ head |
| --- | --- | --- |
| **enqueue(x)** | **O(1)** | **O(n)** nếu phải tìm nút cuối |
| **dequeue()** | **O(1)** | **O(1)** |
| **peek()** | **O(1)** | **O(1)** |
| **is_empty()** | **O(1)** | **O(1)** |
| **size()** | **O(1)** nếu có biến đếm | **O(1)** nếu có biến đếm; không thì O(n) khi duyệt |
| Duyệt toàn bộ | **O(n)** | **O(n)** |
| Bộ nhớ cho n nút | **O(n)** | **O(n)** |

### Vì sao tail làm enqueue từ O(n) thành O(1)?

Nếu chỉ biết **head**, muốn thêm X sau nút cuối:

~~~text
current = head
while current.next != null:
    current = current.next
current.next = Node(X)
~~~

Ta cần duyệt qua các nút để tìm cuối. Khi giữ sẵn **tail**, nút cuối đã được biết, nên chỉ cần **tail.next = new_node** và **tail = new_node**.

**Đánh đổi:** Một tham chiếu tail bổ sung giúp enqueue nhanh, nhưng tăng trách nhiệm duy trì bất biến, đặc biệt khi dequeue xóa nút cuối.

### O(1) trong mô hình không có nghĩa độ trễ thực tế luôn cố định

Một phép enqueue có thể phải gọi allocator để xin vùng nhớ mới. Độ trễ phân bổ bộ nhớ và quản lý đối tượng tùy hệ điều hành/runtime; vì vậy phát biểu O(1) nói về **số bước thay đổi liên kết và chi phí cấp phát giả định**.

Ngoài ra, một nút thường cần payload, con trỏ **next**, padding và metadata bộ cấp phát. Các nút có thể nằm phân tán trong bộ nhớ, khiến duyệt toàn bộ queue có locality kém hơn một mảng liên tiếp.

## 13. So sánh với mảng, mảng vòng và deque

Các biểu diễn khác nhau có thể tuân cùng **FIFO**, nhưng chi phí bộ nhớ và tốc độ thao tác khác nhau.

| Biểu diễn | Thêm cuối | Lấy đầu | Đặc điểm |
| --- | --- | --- | --- |
| **Python list** với append(x), pop(0) | O(1) trung bình phân bổ | **O(n)** vì dịch chuyển phần tử | Đơn giản nhưng không phù hợp cho lấy đầu thường xuyên |
| **Danh sách đơn có head + tail** | **O(1)** | **O(1)** | Một nút/cấp phát cho mỗi phần tử; overhead con trỏ |
| **Mảng vòng (circular array)** | Thường O(1), có thể O(n) khi mở rộng | Thường O(1) | Tận dụng slot liên tiếp, cần quản lý chỉ số head/tail và capacity |
| **collections.deque của Python** | **O(1)** ở hai đầu | **O(1)** ở hai đầu | Phù hợp cho queue/deque; cấu trúc bên trong là chi tiết thư viện |

Trong Python thông thường:

~~~python
from collections import deque

q = deque()
q.append("A")         # Enqueue cuối.
q.append("B")
assert q[0] == "A"    # Xem đầu; cần kiểm tra rỗng trước khi dùng.
assert q.popleft() == "A"
assert q.popleft() == "B"
~~~

Đối tượng **deque** hỗ trợ thêm/lấy cả hai đầu, rộng hơn hợp đồng FIFO queue. Khi dùng nó làm queue, mã sử dụng có thể tự quy ước **chỉ append bên phải và popleft bên trái**.

**Không nên kết luận linked queue luôn nhanh nhất** chỉ vì cả enqueue/dequeue đều O(1). Mảng vòng hoặc deque đã tối ưu có thể giảm số lần cấp phát riêng và có locality tốt hơn. Kết quả thực tế cần đo trên workload đại diện.

## 14. Queue bằng danh sách đơn khác deque như thế nào?

**Deque (double-ended queue)** là cấu trúc hỗ trợ **thêm và lấy ở cả đầu lẫn cuối**:

~~~text
                DEQUE
     thêm/lấy                        thêm/lấy
       <---- [ A ] [ B ] [ C ] ---->
           đầu                 cuối
~~~

Một **danh sách liên kết đơn chỉ có head/tail** cho phép:

- **Thêm đầu:** O(1), nếu mở rộng API.
- **Thêm cuối:** O(1), nhờ tail.
- **Lấy đầu:** O(1), nhờ head.
- **Lấy cuối:** **thường O(n)**, vì muốn chuyển tail về nút trước nó phải tìm nút **có next trỏ tới tail**; danh sách đơn không lưu liên kết prev.

Vì vậy, **có cả head và tail không tự biến singly linked list thành deque với mọi thao tác O(1)**. Muốn hỗ trợ hiệu quả cả bốn thao tác ở hai đầu, có thể cân nhắc **danh sách liên kết đôi** hoặc **mảng vòng**.

Đây cũng là bài học về lựa chọn cấu trúc: không chỉ xét tên gọi "hàng đợi", mà phải xác định chính xác **bộ thao tác** mà ứng dụng cần.

## 15. Ứng dụng: BFS dùng hàng đợi FIFO

**Breadth-First Search (BFS — duyệt theo chiều rộng)** trên đồ thị dùng queue để xử lý các đỉnh theo thứ tự được phát hiện. Trong **đồ thị không trọng số**, BFS có thể tìm khoảng cách ngắn nhất theo **số cạnh** từ đỉnh bắt đầu đến mỗi đỉnh đạt được.

### Ví dụ đồ thị

~~~text
        A
       / \
      B   C
     /     \
    D       E

Thứ tự hàng đợi:
enqueue(A)
dequeue(A), enqueue(B), enqueue(C)
dequeue(B), enqueue(D)
dequeue(C), enqueue(E)
...
~~~

Đỉnh B và C được đặt vào hàng đợi trước D và E; nhờ FIFO, BFS xử lý các lớp khoảng cách gần trước lớp xa hơn.

### Mã Python sử dụng LinkedQueue

~~~python
def bfs_distances(graph, start):
    distances = {start: 0}
    pending = LinkedQueue()
    pending.enqueue(start)

    while not pending.is_empty():
        vertex = pending.dequeue()

        for neighbor in graph.get(vertex, []):
            if neighbor not in distances:
                distances[neighbor] = distances[vertex] + 1
                pending.enqueue(neighbor)

    return distances


graph = {
    "A": ["B", "C"],
    "B": ["A", "D"],
    "C": ["A", "E"],
    "D": ["B"],
    "E": ["C"],
}
assert bfs_distances(graph, "A") == {
    "A": 0, "B": 1, "C": 1, "D": 2, "E": 2
}
~~~

**Vì sao đánh dấu khi enqueue?** Ngay khi tìm được một đỉnh lần đầu, ta ghi khoảng cách và đưa đỉnh ấy vào queue. Các cạnh khác dẫn đến cùng đỉnh sẽ không enqueue trùng. Mỗi đỉnh được đưa vào và lấy ra nhiều nhất một lần.

Nếu dùng **danh sách kề**, BFS trên đồ thị gồm V đỉnh và E cạnh có thời gian **O(V + E)** trong mô hình băm O(1) trung bình cho kiểm tra **distances**. Queue và bảng đánh dấu/khoảng cách cần **O(V)** bộ nhớ phụ; riêng queue có nhiều nhất O(V) đỉnh.

**So sánh với stack:** Thay queue bằng stack thường tạo hành vi **duyệt sâu DFS**, không còn bảo đảm duyệt theo lớp để lấy khoảng cách ngắn nhất theo số cạnh như BFS.

## 16. Lỗi phổ biến khi cài linked queue

### Lỗi 1 — Chỉ cập nhật head khi enqueue trên queue rỗng

~~~python
# Sai:
if self._head is None:
    self._head = new_node
# self._tail vẫn None.
~~~

Queue lúc này có dữ liệu nhưng tail chưa trỏ đến nút cuối. Lần enqueue sau không thể dựa vào tail đúng cách. **Cần đặt cả head và tail = new_node** khi ban đầu rỗng.

### Lỗi 2 — Quên xóa tail sau khi dequeue nút cuối

~~~python
# Sai:
self._head = self._head.next
# Nếu head thành None mà tail vẫn giữ nút cũ, bất biến bị phá.
~~~

**Cần:** Nếu head mới là None, gán **tail = None**.

### Lỗi 3 — Chuyển tail trước khi nối

~~~python
# Sai:
self._tail = new_node
self._tail.next = new_node
~~~

Nút mới tự trỏ vào chính nó; đường đi từ head có thể không bao gồm nút mới. **Nối tail cũ với nút mới trước**.

### Lỗi 4 — Lấy ở tail thay vì head

Nếu thêm ở tail nhưng cũng lấy ở tail, hành vi trở thành LIFO trong ý nghĩa phần tử mới nhất được lấy trước. Với danh sách liên kết đơn, việc xóa tail còn cần tìm nút trước tail trong trường hợp chung. **FIFO phải dequeue ở head**.

### Lỗi 5 — Quên tăng/giảm size

Một phép enqueue thành công làm **size tăng 1**, một dequeue thành công làm **size giảm 1**. peek không làm size đổi. Lỗi biến đếm có thể khiến **is_empty** báo sai dù head/tail còn hợp lệ.

### Lỗi 6 — Đọc giá trị sau khi đã mất tham chiếu nút đầu

~~~python
# Sai về ý tưởng nếu không còn lưu old_head:
self._head = self._head.next
# Bây giờ không còn truy cập trực tiếp nút đầu cũ để trả value.
~~~

Hãy **lưu old_head hoặc old_head.value trước**, rồi mới dời head.

### Lỗi 7 — Tạo chu trình hoặc nối nhầm nút cũ

Nếu **tail.next** không còn là None sau enqueue, hoặc một nút next trỏ ngược tới nút đã đi qua, thao tác duyệt **to_list** có thể lặp vô hạn. Dùng kiểm tra bất biến có giới hạn số bước để phát hiện lỗi.

### Lỗi 8 — Dùng None làm giá trị kết thúc mơ hồ

Khi None là dữ liệu hợp lệ, phương thức dequeue không thể vừa trả None để báo rỗng vừa trả None cho phần tử thật mà không có cách phân biệt. Hãy chọn hợp đồng lỗi minh bạch.

### Lỗi 9 — Giả định queue thường là queue đồng thời

Một hàng đợi dùng giữa nhiều luồng hoặc tác vụ bất đồng bộ cần quy tắc đồng bộ, chờ đợi, giới hạn dung lượng và kết thúc. Cài đặt LinkedQueue trong bài chỉ dành cho **môi trường tuần tự**, không có bảo đảm thread-safe hay lock-free.

## 17. Quy trình kiểm tra khi thiết kế queue

**Bước 1 — Xác nhận thao tác và thứ tự.** Có đúng là **thêm cuối, lấy đầu** theo FIFO không? Có cần peek, size, hay hai đầu như deque không?

**Bước 2 — Quy định trạng thái rỗng.** Khi **size = 0**, head và tail phải là None. Quy định rõ cách dequeue/peek thất bại.

**Bước 3 — Quy định trạng thái một nút.** Head và tail phải trỏ cùng một nút, nút ấy có next = None.

**Bước 4 — Viết các phép gán theo thứ tự an toàn.** Enqueue nối **tail cũ.next** trước khi đổi tail; dequeue lưu giá trị head cũ trước khi chuyển head, rồi xóa tail nếu queue trở thành rỗng.

**Bước 5 — Cập nhật biến đếm.** Tăng/giảm size đúng một lần trong mọi nhánh thành công.

**Bước 6 — Kiểm tra bất biến sau chuỗi thao tác.** Đặc biệt **enqueue → dequeue hết → enqueue lại**; kiểm tra độ dài, tail.next, thứ tự FIFO và không có chu trình.

**Bước 7 — Tính chi phí thao tác.** Nếu cần O(1) cho enqueue và dequeue, đừng đưa thao tác duyệt O(n) vào đường xử lý thường xuyên. Nếu cần lấy cuối O(1), singly linked list có thể chưa phù hợp.

**Bước 8 — Đánh giá bộ nhớ và tải thực tế.** Nếu queue rất lớn, nhiều nút nhỏ có thể chịu overhead và cache miss; mảng vòng/deque có thể đáng cân nhắc. Nếu dữ liệu đến nhanh hơn tốc độ xử lý, cần cơ chế giới hạn, backpressure hoặc loại bỏ công việc theo hợp đồng ứng dụng.

## 18. Tự kiểm tra

**Câu 1.** FIFO là gì? Nếu lần lượt enqueue(A), enqueue(B), enqueue(C), ba lần dequeue thành công sẽ trả theo thứ tự nào?

**Câu 2.** Với queue rỗng, sau enqueue(X), head và tail phải trỏ đến đâu? Size bằng bao nhiêu?

**Câu 3.** Vì sao enqueue khi đã có tail là O(1), còn enqueue với danh sách chỉ có head thường là O(n)?

**Câu 4.** Với queue [A, B, C], sau peek(), dequeue(), enqueue(D), trạng thái và kết quả trả về là gì?

**Câu 5.** Khi dequeue phần tử duy nhất, tại sao phải cập nhật cả head và tail thành None?

**Câu 6.** Nếu enqueue thực hiện **tail = new_node** trước rồi **tail.next = new_node**, cấu trúc sẽ sai thế nào?

**Câu 7.** Với size = 0 nhưng tail vẫn trỏ tới một nút, bất biến nào bị vi phạm? Lỗi có thể lộ ra lúc nào?

**Câu 8.** Queue chứa một phần tử có giá trị None. Làm sao phân biệt nó với queue rỗng theo API trong bài?

**Câu 9.** Một queue FIFO bằng Python list dùng **append** và **pop(0)** có độ phức tạp dequeue ra sao? Tại sao?

**Câu 10.** Có cả head và tail trong danh sách liên kết đơn thì lấy phần tử cuối có tự động O(1) không?

**Câu 11.** Trong BFS của đồ thị không trọng số, vì sao dùng FIFO queue giúp tìm khoảng cách ngắn nhất theo số cạnh?

**Câu 12.** Vì sao việc chạy hàm kiểm tra toàn bộ bất biến O(n) sau mọi enqueue làm thay đổi độ phức tạp của phương thức thực tế?

**Câu 13.** Viết dãy trạng thái sau các lệnh enqueue(1), enqueue(2), dequeue(), enqueue(3), dequeue(), dequeue().

**Câu 14.** Một queue xử lý yêu cầu từ nhiều luồng. Có thể dùng nguyên vẹn lớp LinkedQueue ở phần 8 và coi là thread-safe không? Vì sao?

<details>
<summary>Gợi ý đáp án</summary>

1. **Vào trước, ra trước**; thứ tự trả về **A, B, C**.
2. Head và tail cùng trỏ đến **nút X**, X.next = None; size = 1.
3. Có tail thì biết ngay nút cuối để nối; chỉ có head phải duyệt các nút từ đầu đến cuối.
4. peek() trả A và không đổi [A, B, C]; dequeue() trả A, còn [B, C]; enqueue(D) thành **[B, C, D]**.
5. Vì khi đã lấy hết, queue phải thỏa **head = tail = None**. Tail giữ nút cũ làm bất biến sai và có thể khiến enqueue tiếp nối nhầm chỗ.
6. Tail mới trỏ new_node rồi gán new_node.next = new_node, tạo chu trình tự trỏ, không nối được từ tail cũ.
7. Vi phạm bất biến **size = 0 khi và chỉ khi head = tail = None**; có thể gây lỗi khi enqueue tiếp.
8. **is_empty()** phân biệt trạng thái; dequeue/peek khi rỗng phát sinh **IndexError**, còn khi chứa None thì trả **None** hợp lệ.
9. **O(n)** vì phải dịch chuyển các phần tử còn lại để xóa vị trí đầu của list.
10. Không; để lấy tail và chọn tail mới thường phải tìm nút đứng trước tail, cần O(n).
11. FIFO xử lý các đỉnh theo thứ tự độ sâu tăng dần kể từ nguồn, nên lần đầu phát hiện một đỉnh cho số cạnh ngắn nhất trong đồ thị không trọng số.
12. Mỗi enqueue thêm kiểm tra duyệt toàn bộ n nút, khiến tổng thời gian thực hiện phương thức trở thành O(n), dù phần cập nhật liên kết là O(1).
13. **[1] → [1, 2] → [2] → [2, 3] → [3] → []**; ba lần dequeue lần lượt trả 1, 2, 3.
14. Không. Các cập nhật head/tail/next/size có thể bị xen kẽ và vi phạm bất biến nếu không có cơ chế đồng bộ và hợp đồng concurrent queue thích hợp.

</details>

## Ghi nhớ

Một **hàng đợi FIFO bằng danh sách liên kết đơn có head và tail** cho phép **enqueue tại tail** và **dequeue tại head** với **O(1)** thao tác liên kết theo mô hình thuật toán. **Head** xác định phần tử cần lấy trước, **tail** giúp nối phần tử mới mà không phải duyệt toàn bộ danh sách, còn **size** cho biết số phần tử logic.

Điểm quan trọng nhất là giữ các **bất biến khi chuyển giữa rỗng, một nút và nhiều nút**: khi thêm vào queue rỗng, gán head = tail = nút mới; khi lấy nút cuối cùng, gán cả head lẫn tail về None. Queue liên kết đơn không tự mang đủ khả năng của deque hai đầu O(1). Hãy chọn biểu diễn theo **bộ thao tác cần thiết**, tính đúng FIFO, chi phí bộ nhớ và độ phức tạp thời gian của bài toán.
