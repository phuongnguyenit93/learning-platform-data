# Bộ đệm có giới hạn: từ chối, chờ hoặc ghi đè dữ liệu

## 1. Khi dữ liệu đến nhanh hơn khả năng xử lý

Một hệ thống thu thập sự kiện nhận dữ liệu từ các thiết bị cảm biến. Bộ phận nhận sự kiện (**producer**) có lúc gửi 1.000 bản ghi mỗi giây, còn bộ phận ghi xuống ổ đĩa (**consumer**) chỉ kịp xử lý 700 bản ghi mỗi giây. Nếu mọi bản ghi đều được nối mãi vào một hàng đợi không giới hạn, số phần tử đang chờ có thể tăng liên tục, kéo theo mức sử dụng bộ nhớ và độ trễ.

**Bộ đệm có giới hạn** (*bounded buffer*) là một cấu trúc lưu tạm có sức chứa tối đa \(C\) phần tử. Khi bộ đệm đầy, hệ thống buộc phải đưa ra một quyết định:

1. **Từ chối dữ liệu mới** (*reject*, hoặc *drop-newest* nếu chấp nhận mất dữ liệu).
2. **Chờ có chỗ trống** (*block/wait*), tạo áp lực ngược lên nguồn gửi.
3. **Ghi đè dữ liệu cũ nhất** (*overwrite/drop-oldest*), ưu tiên giữ các bản ghi mới.

Không có một chính sách đúng cho mọi ứng dụng. Chọn chính sách là một phần của **đặc tả sản phẩm và hợp đồng dữ liệu**, chứ không chỉ là một tùy chọn hiệu năng.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, chúng ta học mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, cùng bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Hàng đợi và deque** này tập trung vào cách triển khai và vận hành một **queue/deque có sức chứa hữu hạn** trước các tình huống quá tải.

Sau bài học, bạn có thể:

- Phân biệt **FIFO queue**, **deque**, bộ đệm vòng và giới hạn sức chứa.
- Giải thích rõ hậu quả của ba chính sách từ chối, chờ, ghi đè khi đầy.
- Thiết kế các bất biến \(0\le size\le C\), chỉ số đầu/cuối và điều kiện rỗng/đầy.
- Cài đặt queue vòng có thao tác O(1), hiểu phiên bản có/không đồng bộ.
- Dùng đúng **queue.Queue** và **collections.deque(maxlen=...)** trong Python.
- Phân tích throughput, độ trễ, backpressure, mất dữ liệu, bộ nhớ và tình huống đóng hàng đợi.
- Viết kiểm thử cho bộ đệm rỗng, đầy, wrap-around và tương tác producer–consumer.

## 2. Kiểu dữ liệu trừu tượng: queue và deque

### 2.1. Queue FIFO

**Queue** tuân theo **First In, First Out (FIFO)**: bản ghi vào trước sẽ được lấy ra trước, nếu chưa bị loại bỏ bởi một chính sách quá tải.

~~~text
           FRONT                 BACK
             |                     |
             v                     v
            [A] -> [B] -> [C] -> [D]

Producer thêm ở BACK: E
Consumer lấy ở FRONT: A
Trật tự lấy ra khi không mất dữ liệu: A, B, C, D, E
~~~

Các thao tác:

| Thao tác | Ý nghĩa | Chi phí với cài đặt phù hợp |
| --- | --- | --- |
| **enqueue(x)** | Thêm x vào cuối hàng đợi | O(1) khi còn chỗ |
| **dequeue()** | Lấy và loại phần tử đầu | O(1) |
| **front()/peek()** | Xem phần tử đầu mà không xóa | O(1) |
| **size()** | Số phần tử đang chờ | O(1) nếu duy trì bộ đếm |
| **is_empty()/is_full()** | Kiểm tra trạng thái | O(1) |

**Điều kiện:** O(1) ở trên mô tả **công việc xử lý cấu trúc dữ liệu**; không tính thời gian chờ luồng khác, chi phí tranh chấp khóa hay ghi xuống thiết bị lưu trữ.

### 2.2. Deque: thao tác ở cả hai đầu

**Deque** (*double-ended queue*) cho phép thêm/xóa ở **front lẫn back**. Một queue FIFO chỉ dùng tập con thao tác **append ở back và pop ở front**; deque có thể làm queue, stack hoặc bộ đệm hai đầu.

~~~text
               FRONT                   BACK
                 |                       |
                 v                       v
                [A] <-> [B] <-> [C]

appendleft(X): [X, A, B, C]
append(Y):     [X, A, B, C, Y]
popleft():     [A, B, C, Y]
pop():         [A, B, C]
~~~

**Deque là giao diện thao tác hai đầu**, không tự định nghĩa phải làm gì khi bộ đệm đầy. Chính sách bounded buffer là **hợp đồng bổ sung**.

### 2.3. Giới hạn sức chứa

Đặt \(C\) là sức chứa tối đa và \(n\) là số phần tử hiện có:

\[
0\le n\le C.
\]

- **Rỗng:** \(n=0\). Thao tác lấy ra trả dấu hiệu rỗng, chờ hoặc báo lỗi theo API.
- **Còn chỗ:** \(n<C\). Có thể nhận phần tử mới mà không loại phần tử đang chờ.
- **Đầy:** \(n=C\). Muốn nhận thêm phải **từ chối**, **chờ** hoặc **bỏ một phần tử cũ**.

**Giới hạn theo số phần tử không phải giới hạn chính xác theo byte.** Một queue chứa 100 tham chiếu tới các đối tượng lớn có thể tiêu thụ RAM khác hẳn queue chứa 100 số nguyên. Nếu phải giới hạn bộ nhớ nghiêm ngặt, cần tính cả kích thước payload.

## 3. Ba chính sách khi bộ đệm đầy

Giả sử \(C=3\), thứ tự dữ liệu là:

~~~text
front [A, B, C] back       (đã đầy)
Producer muốn thêm D.
~~~

| Chính sách | Kết quả ngay khi D đến | Ai chịu hậu quả? | Ý nghĩa |
| --- | --- | --- | --- |
| **Từ chối** | [A, B, C]; báo D không nhận | Producer/caller | Giữ dữ liệu cũ và báo quá tải |
| **Chờ** | [A, B, C]; producer đợi có chỗ | Producer/upstream | Không tự bỏ D, có thể tăng độ trễ |
| **Ghi đè cũ nhất** | [B, C, D] | Consumer/dữ liệu A | Bỏ A chưa tiêu thụ, giữ dữ liệu mới |

Nếu consumer thực sự lấy A trước khi producer đang chờ thêm D, queue cũng thành **[B, C, D]**, nhưng **khác ghi đè** ở chỗ A đã được consumer nhận. Không được coi ba chính sách tương đương chỉ vì đôi khi kết quả cuối có cùng danh sách.

### 3.1. Hợp đồng nên được công bố rõ

Trước khi lập trình, hãy trả lời:

1. Khi đầy, thao tác thêm **trả gì**: boolean, ngoại lệ, cấu trúc kết quả hay tự chờ?
2. Nếu từ chối, producer được **thử lại** thế nào để tránh gửi dữ liệu trùng?
3. Nếu chờ, có **timeout, hủy, đóng queue** và cách đánh thức lúc shutdown không?
4. Nếu ghi đè, **phần tử nào bị bỏ**, có cần thống kê hay thông báo không?
5. Nếu nhiều producer gửi đồng thời, quy tắc nào xác định thứ tự các phần tử được nhận?

Thiếu đặc tả dễ gây mất dữ liệu âm thầm hoặc chương trình treo khi quá tải.

## 4. Chính sách 1 — Từ chối dữ liệu mới

Với chính sách **reject**, khi queue đầy, thêm trả về **không thành công** mà không sửa các phần tử đang có:

~~~text
Trước:  front [A, B, C] back
Thêm D: queue đầy -> trả FULL hoặc false
Sau:    front [A, B, C] back
~~~

**Bất biến:** Nếu thao tác bị từ chối, size, chỉ số đầu/cuối và thứ tự phần tử đều **không đổi**.

Chính sách này hợp lý khi:

- Caller có thể **giảm tốc độ gửi**, lưu chờ nơi khác hoặc thông báo lỗi cho người dùng.
- Không được phép **xóa bản ghi cũ đang chờ** chỉ để nhận dữ liệu mới.
- Cần **giới hạn độ trễ** của chính lời gọi thêm: trả ngay thay vì chờ.
- Dịch vụ công bố giới hạn lưu lượng và yêu cầu client điều tiết.

### 4.1. Từ chối có báo lỗi khác bỏ âm thầm

Trong **reject có báo lỗi**, producer biết D chưa được nhận. Nếu gọi hàm thêm mà **bỏ qua kết quả false**, thực tế ứng dụng đã biến reject thành **drop-newest âm thầm**. Hai hành vi có tác động nghiệp vụ khác nhau.

Khi retry:

- Không chạy vòng lặp bận (*busy loop*) với tốc độ tối đa.
- Cân nhắc backoff, jitter hoặc chờ tín hiệu có chỗ.
- Giới hạn tổng thời gian và số lần thử lại.
- Thiết kế chống xử lý trùng nếu trạng thái gửi trước đó không chắc chắn.

## 5. Chính sách 2 — Chờ chỗ trống và backpressure

Với **block**, producer chỉ thêm thành công sau khi queue có chỗ, hoặc trả về theo hợp đồng **timeout, hủy, đóng queue hay lỗi**.

~~~text
Thời điểm t0: queue = [A, B, C]  (đầy)
Producer P muốn thêm D -> CHỜ

Thời điểm t1: consumer lấy A, queue = [B, C]
P được đánh thức, kiểm tra lại điều kiện rồi thêm D

Thời điểm t2: queue = [B, C, D], P thành công
~~~

**Backpressure** là việc nguồn nhận chậm truyền ngược áp lực tới nguồn gửi, để producer không tiếp tục tạo hàng đợi tăng vô hạn. Blocking queue là một cơ chế backpressure **trong cùng tiến trình**; điều tiết qua mạng hoặc nhiều dịch vụ còn cần giao thức và giới hạn phù hợp ở các lớp khác.

### 5.1. Không dùng vòng lặp bận

~~~python
# Không nên: lặp bận khi queue đầy.
while buffer_is_full():
    pass
# Sau đó mới định thêm dữ liệu.
~~~

Việc này lãng phí CPU và còn không an toàn đa luồng: trạng thái có thể thay đổi giữa lần kiểm tra và lần ghi. Cần **mutex/lock** kết hợp **condition variable** hoặc semaphore để phối hợp cập nhật với chờ.

### 5.2. Chờ phải kiểm tra lại điều kiện

~~~text
lock(mutex)
while size == capacity AND buffer_not_closed:
    wait(not_full, mutex)    # Nhả khóa khi chờ, lấy lại trước khi trả về

if buffer_closed:
    unlock(mutex)
    return CLOSED

enqueue_unchecked(item)       # Vẫn giữ khóa
signal(not_empty)
unlock(mutex)
return SUCCESS
~~~

**Vì sao dùng while, không chỉ if?** Một condition variable có thể thức dậy mà điều kiện chưa thỏa; hoặc một producer khác chiếm chỗ trước khi producer đang chờ lấy lại được mutex. Tín hiệu chỉ có nghĩa **hãy kiểm tra lại trạng thái**, không bảo đảm slot đã được dành riêng.

Consumer cũng phải chờ trên một điều kiện tương tự **khi queue rỗng**, kiểm tra lại điều kiện sau khi được đánh thức.

### 5.3. Timeout, hủy và đóng queue

Chờ vô hạn có thể khiến luồng xử lý request giữ tài nguyên quá lâu; producer không thể kết thúc nếu consumer đã dừng; chương trình có thể mắc kẹt khi shutdown. Một API tốt nên cho phép **timeout** và cơ chế **đóng queue** để đánh thức các bên đang chờ.

Đặc tả phải nói rõ: sau khi đóng có được nhận thêm không; các mục còn lại có được consumer lấy hết không; và điều gì xảy ra với các producer đang chờ. Với ứng dụng yêu cầu mất dữ liệu bằng 0 sau khi tiến trình chết, **blocking queue trong RAM vẫn chưa đủ**: cần log/queue bền vững hoặc cơ chế xác nhận.

## 6. Chính sách 3 — Ghi đè dữ liệu cũ nhất

**Overwrite/drop-oldest** bỏ phần tử **đang chờ lâu nhất** để lấy chỗ cho phần tử mới:

~~~text
capacity = 3
Thêm A, B, C:  front [A, B, C] back
Thêm D:        front [B, C, D] back  (A bị bỏ)
Thêm E:        front [C, D, E] back  (B bị bỏ)
~~~

Các phần tử **còn lại** vẫn được lấy theo FIFO, nhưng toàn bộ chuỗi sự kiện **không còn đầy đủ**.

### 6.1. Khi nào phù hợp?

- **Mẫu trạng thái mới nhất** quan trọng hơn các mẫu cũ: bảng điều khiển cảm biến cập nhật liên tục.
- **Khung hình thời gian thực** có thể bỏ khung cũ để tránh hiển thị hình ảnh quá trễ.
- **Lịch sử log trong RAM** chỉ cần giữ cửa sổ gần nhất.

Không phù hợp với **thanh toán, lệnh phải xử lý, bản ghi kiểm toán cần đủ** hoặc dữ liệu mà mỗi mục mang ý nghĩa không thể thay thế.

### 6.2. Ghi đè logic khác tái sử dụng ô nhớ

Trong **ring buffer**, ô vật lý được tái sử dụng sau khi con trỏ quay vòng. Điều đó **không đồng nghĩa chính sách overwrite**: với reject/block, ô chỉ được ghi lại **sau khi consumer đã lấy phần tử cũ**. Drop-oldest cho phép producer loại luôn **phần tử chưa được tiêu thụ**.

Nên ghi nhận số mục đã ghi đè và cân nhắc **sequence number** để consumer nhận biết các khoảng dữ liệu bị thiếu. Không nên để mất dữ liệu âm thầm nếu người dùng cần quan sát tính đầy đủ.

## 7. Mảng vòng (ring/circular buffer): biểu diễn cơ bản

Một queue có sức chứa \(C>0\) có thể dùng mảng dài C, cùng biến **head** và **size**. Vị trí ghi thêm kế tiếp:

\[
tail=(head+size)\bmod C.
\]

### 7.1. Bất biến

| Đại lượng | Bất biến |
| --- | --- |
| capacity | C nguyên dương cố định |
| head | \(0\le head<C\); khi size > 0 là vị trí phần tử đầu |
| size | \(0\le size\le C\) |
| tail | \((head+size)\bmod C\), vị trí thêm khi chưa đầy |
| Thứ tự logic | Phần tử thứ j nằm tại ô \((head+j)\bmod C\), với \(0\le j<size\) |

Khi size = C, **tail có thể trùng head**. Không được kết luận rỗng chỉ bằng so sánh hai chỉ số; trong mô hình này **size** phân biệt đầy và rỗng. Có triển khai khác dùng hai chỉ số và dành trống một slot hoặc thêm cờ trạng thái; cách nào cũng được nếu hợp đồng nhất quán.

### 7.2. Wrap-around với C = 4

~~~text
Ban đầu:     head=0, size=0, slots=[_, _, _, _]
Thêm A,B,C:  head=0, size=3, slots=[A, B, C, _]
Lấy A,B:     head=2, size=1, slots=[_, _, C, _]
Thêm D,E,F:  head=2, size=4, slots=[E, F, C, D]

Thứ tự LOGIC từ head=2: [C, D, E, F].
Thứ tự VẬT LÝ từ index 0 không phải FIFO.
~~~

Phép modulo đưa chỉ số về 0 khi đạt C, nên có thể thêm/lấy ở hai đầu mà không phải dồn toàn bộ phần tử. Không duyệt queue bằng cách đọc các ô từ chỉ số 0 đến C−1 như thể đó là thứ tự logic.

## 8. Cài đặt ring buffer: reject và overwrite bằng Python

Ví dụ dưới đây hiện thực một **queue vòng dùng mảng cố định**. Nó dành sẵn C ô trong danh sách Python, nhưng chỉ **size** ô được coi là phần tử hợp lệ. Thao tác **try_put** từ chối khi đầy; **put_overwrite** trả về thông tin về phần tử bị loại khi đầy. Trả về cặp **(đã_ghi_đè, phần_tử_cũ)** để phân biệt rõ trường hợp phần tử cũ thực sự có giá trị None.

~~~python
class BoundedRing:
    def __init__(self, capacity: int):
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity phải là số nguyên dương")
        self.capacity = capacity
        self._slots = [None] * capacity
        self._head = 0
        self._size = 0
        self.overwrites = 0

    def __len__(self):
        return self._size

    def is_full(self):
        return self._size == self.capacity

    def is_empty(self):
        return self._size == 0

    def try_put(self, item):
        """Thêm cuối nếu còn chỗ. True=nhận, False=từ chối."""
        if self.is_full():
            return False

        tail = (self._head + self._size) % self.capacity
        self._slots[tail] = item
        self._size += 1
        return True

    def put_overwrite(self, item):
        """Thêm cuối, loại phần tử đầu nếu đầy.
        Trả (overwritten, old_value).
        """
        if not self.is_full():
            self.try_put(item)
            return (False, None)

        old = self._slots[self._head]
        self._slots[self._head] = item
        self._head = (self._head + 1) % self.capacity
        self.overwrites += 1
        return (True, old)

    def get(self):
        """Lấy phần tử đầu; báo lỗi khi rỗng."""
        if self.is_empty():
            raise IndexError("buffer rỗng")
        item = self._slots[self._head]
        self._slots[self._head] = None  # Nhả tham chiếu cũ.
        self._head = (self._head + 1) % self.capacity
        self._size -= 1
        return item

    def snapshot(self):
        """Liệt kê theo thứ tự logic FIFO, dùng để kiểm tra."""
        return [
            self._slots[(self._head + j) % self.capacity]
            for j in range(self._size)
        ]


buf = BoundedRing(3)
assert buf.try_put("A")
assert buf.try_put("B")
assert buf.try_put("C")
assert not buf.try_put("D")
assert buf.snapshot() == ["A", "B", "C"]
assert len(buf) == 3

overwritten, old = buf.put_overwrite("D")
assert overwritten and old == "A"
assert buf.snapshot() == ["B", "C", "D"]
assert buf.overwrites == 1

assert buf.get() == "B"
assert buf.get() == "C"
assert buf.get() == "D"
assert buf.is_empty()
~~~

### 8.1. Vì sao ghi đè bằng một phép ghi và tăng head?

Khi **đầy**, tail tính theo công thức bằng đúng head. Ô tại head chứa **phần tử cũ nhất**. Ta thay giá trị ở ô ấy bằng phần tử mới, rồi tăng head để phần tử cũ thứ hai trở thành phần tử đầu:

~~~text
capacity=3; head=0; slots=[A, B, C], size=3
Ghi D vào slots[0] -> [D, B, C]
Tăng head từ 0 thành 1; size vẫn bằng 3
Dãy logic từ head mới: B, C, D
~~~

Nhờ đó mỗi thao tác thêm/lấy chỉ cần một số phép tính chỉ số và gán ô cố định, chi phí **O(1)** theo mô hình thao tác mảng và phần tử có kích thước cố định. Không cần dời B và C sang trái khi loại A.

### 8.2. Các giới hạn quan trọng của ví dụ

- **Không thread-safe.** Nếu nhiều producer/consumer gọi đồng thời, các bước kiểm tra size, ghi ô và cập nhật head/size cần được **đồng bộ**. Không dựa vào GIL của Python để mặc định cả thao tác ghép này là nguyên tử.
- **Không có chờ.** BoundedRing cố ý chỉ thực hiện reject hoặc overwrite; phương thức get trên queue rỗng báo lỗi.
- **Giới hạn theo số phần tử.** Danh sách Python lưu các **tham chiếu**; payload có thể lớn hoặc thay đổi kích thước bên trong.
- **Phần tử None hợp lệ.** Vì thế trả riêng cờ overwritten; không được dùng old is None làm dấu hiệu “không có phần tử bị ghi đè”.
- **Bộ nhớ tham chiếu.** Sau khi get, ô được đặt thành None để không vô tình giữ đối tượng cũ sống trong vòng đệm.

### 8.3. Thử wrap-around

~~~python
q = BoundedRing(4)
for value in "ABC":
    assert q.try_put(value)
assert q.get() == "A"
assert q.get() == "B"

for value in "DEF":
    assert q.try_put(value)

assert len(q) == 4
assert q.snapshot() == ["C", "D", "E", "F"]
assert [q.get() for _ in range(4)] == ["C", "D", "E", "F"]
assert q.snapshot() == []
~~~

Các phép kiểm tra trên làm rõ rằng vị trí vật lý của C, D, E, F có thể không bắt đầu ở ô 0, nhưng thứ tự **dequeue** vẫn đúng FIFO.

## 9. Python queue.Queue: giới hạn và chính sách từ chối/chờ

Thư viện chuẩn **queue.Queue** đã cung cấp đồng bộ đa luồng và giới hạn theo phần tử. Khởi tạo **Queue(maxsize=C)** với C dương để có queue hữu hạn. **maxsize=0** theo giao diện Queue có nghĩa queue không giới hạn số mục về mặt cấu hình, **không phải queue sức chứa bằng 0**.

### 9.1. Không chờ: put_nowait và ngoại lệ Full

~~~python
from queue import Queue, Full, Empty

q = Queue(maxsize=2)
q.put_nowait("A")
q.put_nowait("B")

try:
    q.put_nowait("C")
except Full:
    print("Từ chối C: queue đầy")

assert q.get_nowait() == "A"
q.task_done()
assert q.get_nowait() == "B"
q.task_done()

try:
    q.get_nowait()
except Empty:
    print("Queue đang rỗng")

q.join()  # Không còn mục put nào đang chờ task_done.
~~~

**put_nowait(x)** tương đương yêu cầu thêm không chờ. Nếu đầy, nó ném **Full**; caller phải xử lý ngoại lệ thay vì bỏ qua. **get_nowait()** ném **Empty** nếu rỗng.

**task_done()** và **join()** là cơ chế theo dõi số công việc đã được xử lý theo giao diện Queue, **khác** với size hiện tại. Sau mỗi lần get thành công, consumer phải gọi task_done **đúng một lần** khi công việc tương ứng đã được xử lý xong; gọi thiếu làm join chờ, gọi thừa gây lỗi. **Lấy ra khỏi queue chưa có nghĩa nghiệp vụ đã xử lý xong**.

### 9.2. Chờ với timeout

~~~python
from queue import Queue, Full

jobs = Queue(maxsize=1)
jobs.put_nowait("first")

try:
    # Nếu không có consumer lấy first trong 0,2 giây,
    # queue sẽ báo Full thay vì chờ vô hạn.
    jobs.put("second", block=True, timeout=0.2)
except Full:
    print("Hết thời gian chờ; second chưa được nhận")

assert jobs.get_nowait() == "first"
jobs.task_done()
jobs.join()
~~~

Ở ví dụ này không có consumer chạy song song, nên second không được thêm. Trong chương trình thực tế, một consumer có thể lấy first trong thời gian chờ và producer sẽ thêm second thành công. Vì vậy kết quả của blocking put **phụ thuộc thời điểm**.

Với người gửi nhạy về độ trễ, cần đặt timeout phù hợp với tổng ngân sách thời gian của yêu cầu. Nếu hết thời gian chờ, việc trả lỗi hoặc retry thuộc **hợp đồng nghiệp vụ**, không thể tự xem thao tác đã thành công.

### 9.3. Không dùng empty/full/qsize để bảo đảm thao tác kế tiếp

Trong môi trường đa luồng, **q.full()**, **q.empty()** và **q.qsize()** là ảnh chụp trạng thái tại một thời điểm. Sau đó luồng khác có thể thay đổi queue.

~~~python
# Không đủ để bảo đảm put sẽ thành công:
if not q.full():
    q.put_nowait(item)  # Vẫn có thể ném Full.
~~~

**Cách đúng:** trực tiếp gọi phương thức có hành vi nguyên tử theo giao diện Queue (**put_nowait** rồi bắt Full, hoặc **put** với chính sách chờ thích hợp). Đừng dùng một lần kiểm tra ngoài làm “khóa” cho thao tác tiếp theo.

## 10. Python collections.deque(maxlen): tự bỏ phần tử cũ

**collections.deque** hỗ trợ thao tác hai đầu. Nếu truyền **maxlen=C**, khi thêm ở một đầu mà deque đầy, một phần tử ở **đầu đối diện** bị loại tự động.

~~~python
from collections import deque

recent = deque(maxlen=3)
recent.append("A")
recent.append("B")
recent.append("C")
assert list(recent) == ["A", "B", "C"]

recent.append("D")       # Tự loại A bên trái.
assert list(recent) == ["B", "C", "D"]

recent.appendleft("X")   # Tự loại D bên phải.
assert list(recent) == ["X", "B", "C"]
~~~

**Phân biệt đầu thêm:**

- Dùng **append** ở phải: phần tử **trái nhất/cũ nhất** bị loại.
- Dùng **appendleft** ở trái: phần tử **phải nhất** bị loại.
- Dùng **popleft** để lấy theo FIFO khi producer append ở phải.

Deque có maxlen rất phù hợp để **giữ N sự kiện gần nhất**. Nhưng nó **không cho biết trực tiếp phần tử nào đã bị bỏ** khi append vào deque đầy. Nếu cần thông báo mất dữ liệu, phải phối hợp cơ chế theo dõi/đóng gói thao tác an toàn theo thiết kế đồng thời.

### 10.1. Không nhầm append với insert

Một số thao tác như **insert(index, value)** trên deque đã đầy có hành vi khác append tự loại đầu đối diện: nó có thể ném **IndexError** nếu không thể tăng kích thước. Không suy rằng “mọi phương thức thêm trên deque(maxlen)” đều ghi đè theo cùng một cách.

### 10.2. Maxlen=0 là trường hợp đặc biệt

Deque có maxlen bằng 0 có thể nhận lời gọi append mà không giữ lại phần tử. Đó là chính sách **loại mọi phần tử ngay lập tức**, không tương đương với queue blocking, và thường không phải lựa chọn nên dùng trong pipeline cần xử lý dữ liệu. Trong API tự thiết kế, có thể từ chối capacity bằng 0 để tránh nhập nhằng.

### 10.3. Thread safety không phải giao dịch nhiều bước

Một số thao tác đơn lẻ của deque được triển khai an toàn trước các tương tác luồng trong những runtime Python cụ thể. Nhưng biểu thức **kiểm tra độ dài → lấy phần tử cũ → append → cập nhật bộ đếm** là một chuỗi nhiều bước; không được xem toàn chuỗi là một giao dịch nguyên tử. Nếu cần nhiều producer/consumer, trạng thái bổ sung, giới hạn chờ và tín hiệu đánh thức, **queue.Queue** hoặc lớp có đồng bộ riêng thường thích hợp hơn.

## 11. Producer–consumer: cần điều phối cả lúc đầy và lúc rỗng

Trong mô hình producer–consumer:

- Producer cố gắng **đưa việc mới** vào queue.
- Consumer **lấy việc ra** và xử lý.
- Khi đầy, producer có thể bị từ chối/chờ/ghi đè tùy chính sách.
- Khi rỗng, consumer có thể chờ hoặc nhận kết quả không có mục.

~~~mermaid
flowchart LR
    P["Producer"] -->|"enqueue"| Q["Bounded queue, capacity=C"]
    Q -->|"dequeue"| W["Consumer"]
    Q -->|"FULL"| F{"Chính sách khi đầy"}
    F --> R["Reject: báo không nhận"]
    F --> B["Block: chờ not_full"]
    F --> O["Overwrite: bỏ oldest"]
    W -->|"sau khi lấy ra"| S["Có chỗ trống"]
    S -->|"đánh thức"| B
~~~

**Bất biến an toàn (safety):** không bao giờ có hơn C phần tử trong queue; không lấy một phần tử chưa tồn tại; không đưa cùng một mục ra hai lần do lỗi tranh chấp.

**Tính sống (liveness):** hệ thống không bị kẹt vô hạn khi có đủ điều kiện để tiến lên. Safety và liveness là hai vấn đề khác nhau: một queue khóa chặt không cho ai ghi có thể giữ capacity luôn đúng nhưng vẫn vô dụng.

### 11.1. Điều kiện đúng trong hệ nhiều luồng

Với nhiều producer/consumer cần đảm bảo:

1. Việc **kiểm tra còn chỗ** và **ghi phần tử** được bảo vệ cùng một cơ chế đồng bộ.
2. Việc **kiểm tra có phần tử** và **lấy phần tử** cũng được bảo vệ phù hợp.
3. Khi producer thêm thành công, các consumer đang chờ **not_empty** có thể được đánh thức.
4. Khi consumer lấy xong, các producer chờ **not_full** có thể được đánh thức.
5. Khi queue được đóng, **cả hai phía đang chờ** được đánh thức để ra quyết định kết thúc.

Không dùng **sleep cố định** thay cho một giao thức đồng bộ chuẩn. Sleep có thể giảm tranh chấp trong một số trường hợp nhưng không bảo đảm điều kiện trở nên đúng sau khi thức dậy.

## 12. Cài đặt blocking buffer với Condition và cơ chế đóng

Để hiểu hợp đồng chờ rõ hơn, ta xây dựng một **blocking FIFO buffer** nhỏ bằng Python. Ví dụ dùng **collections.deque** lưu dữ liệu và **threading.Condition** để đồng bộ producer/consumer. Mọi lần kiểm tra điều kiện và sửa deque đều diễn ra khi đang giữ cùng một condition lock.

Thiết kế được công bố:

- **Capacity** là số nguyên dương.
- **put(item)** chờ khi đầy; **get()** chờ khi rỗng.
- Cả hai chấp nhận timeout tính bằng **giây**, với None nghĩa là không đặt hạn chờ.
- **close()** ngăn mọi put mới, đánh thức bên chờ và cho phép get **lấy hết các mục đã có**.
- Sau khi queue **đã đóng và đã hết dữ liệu**, get ném **BufferClosed**.
- **TimeoutError** có nghĩa hết thời gian chờ, không có mục được chèn/lấy ở lần gọi đó.

~~~python
from collections import deque
from threading import Condition
from time import monotonic


class BufferClosed(Exception):
    pass


class BlockingBuffer:
    def __init__(self, capacity):
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity phải là số nguyên dương")
        self._capacity = capacity
        self._items = deque()
        self._closed = False
        self._cv = Condition()

    @staticmethod
    def _deadline(timeout):
        if timeout is None:
            return None
        if timeout < 0:
            raise ValueError("timeout phải không âm")
        return monotonic() + timeout

    def put(self, item, timeout=None):
        deadline = self._deadline(timeout)
        with self._cv:
            # Phải kiểm tra lại sau mỗi lần thức dậy.
            while len(self._items) == self._capacity:
                if self._closed:
                    raise BufferClosed()
                if deadline is None:
                    self._cv.wait()
                else:
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        raise TimeoutError("chờ chỗ trống quá hạn")
                    self._cv.wait(remaining)

            # Có thể close trong lúc luồng đang chờ.
            if self._closed:
                raise BufferClosed()
            self._items.append(item)
            self._cv.notify_all()  # Có thể có consumer chờ.

    def get(self, timeout=None):
        deadline = self._deadline(timeout)
        with self._cv:
            while not self._items:
                if self._closed:
                    raise BufferClosed()
                if deadline is None:
                    self._cv.wait()
                else:
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        raise TimeoutError("chờ dữ liệu quá hạn")
                    self._cv.wait(remaining)

            item = self._items.popleft()
            self._cv.notify_all()  # Có thể có producer chờ.
            return item

    def close(self):
        with self._cv:
            self._closed = True
            self._cv.notify_all()  # Đánh thức cả hai phía.


buffer = BlockingBuffer(2)
buffer.put("A")
buffer.put("B")
assert buffer.get() == "A"
buffer.put("C")
buffer.close()

assert buffer.get() == "B"   # Dữ liệu trước close còn được lấy.
assert buffer.get() == "C"
try:
    buffer.get(timeout=0)
except BufferClosed:
    pass
else:
    raise AssertionError("phải báo đã đóng và hết dữ liệu")

try:
    buffer.put("D", timeout=0)
except BufferClosed:
    pass
else:
    raise AssertionError("không nhận thêm sau khi đóng")
~~~

### 12.1. Vì sao đồng bộ bằng một Condition?

Khi luồng gọi **wait**, Condition tạm **nhả khóa**, để consumer hoặc producer khác có thể thay đổi trạng thái. Khi wait kết thúc, luồng **lấy lại khóa** trước khi kiểm tra điều kiện. Đó là điểm khác biệt quyết định so với việc tự khóa rồi ngủ: nếu giữ khóa trong lúc chờ, bên còn lại không thể tiến lên, dễ tạo **deadlock**.

Ví dụ dùng **notify_all()** để đơn giản hóa lập luận; tất cả bên chờ sẽ thức và tự kiểm tra lại. Trong hệ tải cao, việc đánh thức quá nhiều luồng có thể tạo thêm tranh chấp. Một triển khai tối ưu có thể dùng hai condition riêng cho **not_full** và **not_empty**, hoặc notify có chọn lọc, miễn vẫn bảo đảm đúng đắn khi đóng và thức dậy bất ngờ.

### 12.2. Đóng đúng khi queue đầy

Giả sử queue đã đầy và một producer đang chờ. Một luồng khác gọi **close()**. Vì close đặt cờ và **notify_all()**, producer thức dậy, thấy đã đóng và trả lỗi **BufferClosed**, chứ không phải chờ vô hạn.

Nếu consumer đang chờ queue rỗng khi close xảy ra, nó cũng thức dậy và nhận BufferClosed. Nếu vẫn còn phần tử, consumer tiếp tục lấy hết trước khi BufferClosed xuất hiện.

Đây là một **chính sách đóng cụ thể**, không phải hành vi tự nhiên bắt buộc của mọi queue. Một ứng dụng khác có thể muốn hủy và bỏ toàn bộ phần tử đang chờ; nếu vậy phải thiết kế rõ tác động của việc bỏ dữ liệu.

### 12.3. Producer–consumer chạy trên các luồng

Ví dụ dưới đây minh họa luồng producer chủ động đóng sau khi đã gửi hết dữ liệu. Consumer tiếp tục nhận cho tới khi hàng đợi đóng **và** rỗng:

~~~python
from threading import Thread

shared = BlockingBuffer(3)
processed = []   # Trong ví dụ chỉ có một consumer ghi danh sách này.

def producer():
    try:
        for number in range(10):
            shared.put(number)
    finally:
        shared.close()

def consumer():
    while True:
        try:
            item = shared.get()
        except BufferClosed:
            break
        processed.append(item)

sender = Thread(target=producer)
receiver = Thread(target=consumer)
receiver.start()
sender.start()
sender.join()
receiver.join()
assert processed == list(range(10))
~~~

Với **một producer và một consumer**, các mục nhận thành công được lấy theo FIFO, nên danh sách phải chứa 0 đến 9 theo thứ tự. Với **nhiều consumer**, thứ tự bắt đầu hoặc **hoàn tất xử lý** có thể khác thứ tự lấy từ queue, dù thao tác dequeue tự nó có thứ tự xác định. Nếu cần giữ thứ tự đầu ra cuối cùng, phải có một cơ chế sắp/đồng bộ kết quả riêng.

**Giới hạn:** Đây là ví dụ dành cho học thuật, chưa có cơ chế hủy từng producer, xử lý lỗi bất thường toàn tiến trình, đảm bảo giao hàng bền vững hoặc công bằng tuyệt đối giữa các luồng. Trong ứng dụng sản xuất, ưu tiên các thư viện queue/stream đã có cơ chế đồng bộ và theo dõi trạng thái phù hợp thay vì tự viết lại khi không cần thiết.

## 13. Sức chứa không giải quyết được chênh lệch tốc độ lâu dài

Đặt:

- \(\lambda\): tốc độ trung bình producer tạo phần tử (phần tử/giây).
- \(\mu\): tốc độ trung bình consumer hoàn thành lấy/xử lý (phần tử/giây).
- \(C\): sức chứa bộ đệm theo số phần tử.
- \(n_0\): số phần tử ban đầu.

Nếu \(\lambda > \mu\) **liên tục**, lượng tồn chờ có xu hướng tăng. Trong mô hình tốc độ gần như đều và bỏ qua dao động, mức tăng xấp xỉ:

\[
\Delta n(t)\approx(\lambda-\mu)t.
\]

Thời gian tới đầy khi chưa chạm giới hạn:

\[
t_{\text{đầy}}\approx
\frac{C-n_0}{\lambda-\mu},\qquad \lambda>\mu.
\]

**Ví dụ:** producer tạo 80 mục/giây, consumer xử lý 50 mục/giây, queue ban đầu rỗng và C = 120. Chênh lệch là 30 mục/giây; theo mô hình liên tục, sau khoảng **4 giây** queue có thể đầy. Tăng capacity từ 120 lên 240 chỉ kéo dài thời điểm quá tải trong cùng điều kiện, **không giải quyết chênh lệch bền vững**.

### 13.1. Khi tốc độ hai phía tương đối cân bằng

Nếu về dài hạn \(\lambda < \mu\), queue có khả năng tiêu thụ kịp các mục trung bình, nhưng vẫn có thể đầy trong **đợt burst ngắn**. Dung lượng C khi ấy giúp hấp thụ những đợt tăng nhất thời. Cần chọn C theo **phân phối lưu lượng và thời gian xử lý**, không chỉ lấy trung bình.

Trong hệ thống ổn định, **định luật Little** liên hệ số mục trung bình đang ở trong hệ thống, tốc độ đi qua và thời gian lưu trung bình: \(L=\lambda W\), với các điều kiện quan sát ổn định thích hợp. Đây là công cụ suy luận về độ trễ, **không phải công thức bảo đảm một queue chọn capacity bằng L sẽ không bao giờ đầy**.

### 13.2. Những lựa chọn khi producer nhanh hơn liên tục

Nếu tốc độ tới luôn lớn hơn khả năng xử lý, một bộ đệm hữu hạn buộc phải làm ít nhất một trong các điều:

1. **Giảm tốc producer** (block, rate limit hoặc backpressure).
2. **Từ chối một phần tải** và cho producer/client xử lý phản hồi.
3. **Bỏ dữ liệu** có chủ đích theo độ ưu tiên hoặc theo thời điểm.
4. **Tăng năng lực consumer**, tối ưu xử lý hoặc song song hóa.
5. **Chuyển sang tầng lưu bền** hoặc hệ thống hàng đợi lớn hơn, nhưng ngay cả tầng đó cũng có giới hạn và cần quản lý tốc độ.

Không có cách chỉ tăng kích thước bộ đệm mà giữ được dữ liệu vô hạn trong bộ nhớ hữu hạn khi tải tới cao hơn tải tiêu thụ mãi mãi.

## 14. So sánh các chính sách theo yêu cầu hệ thống

| Tiêu chí | Reject | Block | Overwrite oldest |
| --- | --- | --- | --- |
| Có làm mất phần tử cũ đang chờ? | Không | Không, nếu thao tác được xử lý theo hợp đồng | Có khi đầy |
| Phần tử mới chắc được nhận ngay? | Không | Không; có thể phải chờ | Có nếu thao tác ghi đè thành công |
| Thời gian gọi enqueue khi đầy | Trả nhanh | Có thể chờ lâu hoặc timeout | Thường O(1) xử lý cấu trúc |
| Có tạo backpressure trực tiếp? | Qua phản hồi để caller tự điều tiết | Có, bằng chờ | Không, thường ưu tiên dữ liệu mới |
| Tính đầy đủ của chuỗi sự kiện | Phụ thuộc caller xử lý reject | Có thể giữ nếu không lỗi và không bỏ dữ liệu ở tầng khác | Bị mất những phần tử bị ghi đè |
| Phù hợp dữ liệu mới nhất | Có thể mất mẫu mới nếu caller bỏ qua lỗi | Có nguy cơ nhìn dữ liệu trễ | Thường phù hợp |
| Phù hợp lệnh không được phép mất | Chỉ khi caller xử lý từ chối an toàn | Phù hợp hơn nhưng vẫn cần lưu bền/xác nhận | Không phù hợp |
| Quan sát cần thiết | Số lần reject, retry, lỗi client | Thời gian chờ, timeout, độ sâu queue | Số lần ghi đè, sequence gap |

**Không có một cột “tốt nhất” độc lập với bài toán.** Dữ liệu thời gian thực có thể ưu tiên **mới nhất**, còn dữ liệu giao dịch cần **đủ và đúng**. Có ứng dụng muốn kết hợp: thử chờ một khoảng ngắn, nếu vẫn đầy thì từ chối; hoặc chỉ bỏ **mục ưu tiên thấp**, thay vì luôn bỏ cũ nhất.

### 14.1. Drop-newest và drop-oldest

Khi hệ thống được phép bỏ dữ liệu, cần phân biệt:

- **Drop-newest:** từ chối/bỏ mục vừa đến, giữ các mục cũ. Dữ liệu đã xếp hàng được xử lý theo thứ tự, nhưng thiếu các sự kiện mới.
- **Drop-oldest:** bỏ mục cũ chưa xử lý để nhận mục mới. Giữ cửa sổ dữ liệu gần hiện tại hơn nhưng có thể bỏ những sự kiện đã chờ rất lâu.

Nếu producer **không được thông báo**, drop-newest là mất dữ liệu âm thầm; nếu được báo, hành vi tương đương **reject** ở tầng cấu trúc nhưng hợp đồng bên ngoài có thể khác.

### 14.2. Ưu tiên không tự giải quyết tính đầy đủ

Một **priority queue** hay heap chọn mục theo độ ưu tiên, không nhất thiết theo FIFO. Nếu vẫn giữ C mục và từ chối/bỏ các mục thấp ưu tiên khi đầy, hệ thống phải mô tả **chính sách loại**, tính công bằng và khả năng mục ưu tiên thấp bị đói (*starvation*). Đổi queue FIFO sang heap có thể làm độ phức tạp thêm/lấy thành O(log C), không còn O(1) đơn giản như vòng đệm.

## 15. Độ phức tạp thời gian, bộ nhớ và độ trễ thực tế

Trong mô hình mảng vòng với các thao tác được đồng bộ thích hợp và phần tử có chi phí gán/di chuyển tham chiếu O(1):

| Thao tác | Thời gian xử lý cấu trúc | Bộ nhớ phụ mỗi thao tác | Ghi chú |
| --- | --- | --- | --- |
| Kiểm tra rỗng/đầy | O(1) | O(1) | Dùng size và capacity |
| Thêm khi còn chỗ | O(1) | O(1) | Ghi tại tail rồi tăng size |
| Lấy phần tử đầu | O(1) | O(1) | Đọc tại head rồi tăng head |
| Từ chối khi đầy | O(1) | O(1) | Không thay đổi nội dung |
| Ghi đè oldest khi đầy | O(1) | O(1) | Thay ô head, tăng head, size không đổi |
| Thử lấy khi rỗng | O(1) | O(1) | Trả trạng thái rỗng/báo lỗi |
| Chờ khi đầy hoặc rỗng | Không có chặn O(1) cho **thời gian chờ** | Tùy cơ chế đồng bộ | Có thể chờ vô hạn |
| Duyệt toàn bộ n mục | O(n) | O(1) nếu xử lý từng mục | Snapshot cần O(n) bộ nhớ thêm |
| Khởi tạo mảng C ô | O(C) nếu tạo đủ các ô | O(C) vùng chứa | Tùy runtime/cấp phát |

### 15.1. Thời gian chờ không phải thời gian xử lý

Một enqueue có thể chỉ cần O(1) công việc CPU để ghi ô, nhưng khi consumer chưa giải phóng chỗ trong **5 giây**, độ trễ thực tế của producer là khoảng 5 giây cộng chi phí xử lý. Vì vậy **O(1) cho thao tác hàng đợi không phải cam kết độ trễ O(1)** khi dùng chính sách chờ.

Timeout giới hạn thời gian chờ theo hợp đồng và điều kiện thực thi, nhưng không bảo đảm chính xác thời điểm trả về đến mili giây: hệ điều hành, lịch chạy và lock contention vẫn có ảnh hưởng.

### 15.2. Bộ nhớ queue hữu hạn

Nếu C ô chứa trực tiếp các phần tử có kích thước b byte, vùng lưu ô dữ liệu có cỡ **C × b byte**, chưa kể metadata/cấp phát. Với Python, các container thường giữ **tham chiếu tới đối tượng**; giới hạn số mục **không tự giới hạn kích thước các đối tượng được tham chiếu**.

Một thiết kế giới hạn RAM nghiêm ngặt có thể kiểm soát cả **số mục C** và **tổng kích thước payload B byte**. Trong hệ nhiều producer, việc kiểm tra hai điều kiện và cập nhật bộ đếm byte phải được đồng bộ trong cùng giao dịch logic.

### 15.3. Queue depth khác số việc chưa hoàn tất

Consumer có thể **lấy một mục ra khỏi queue** rồi mất thời gian xử lý. Mục ấy không còn chiếm slot, nhưng nghiệp vụ vẫn đang dở. Ví dụ: năm consumer đang giữ năm công việc, queue đang chứa mười công việc khác; số mục **chưa hoàn tất** là 15 dù queue depth chỉ 10.

Nếu cần giới hạn **tổng việc tồn đọng**, phải kiểm soát thêm công việc **in-flight** và cơ chế xác nhận. Điều này liên quan tới task_done/join, retry và quy tắc xử lý lỗi consumer.

## 16. Các trường hợp sử dụng thực tế

### 16.1. Camera thời gian thực

Camera tạo frame nhanh hơn giao diện hiển thị. Nếu chờ mọi frame, hình trên màn hình có thể chậm hàng giây. Khi yêu cầu là **ảnh mới nhất càng tốt**, **drop-oldest** hoặc chỉ giữ vài frame gần nhất là hợp lý.

Nhưng nếu cũng phải **ghi đầy đủ** để điều tra, luồng lưu trữ cần hợp đồng khác, có thể sử dụng queue bền vững hoặc công bố số frame bị mất. Cùng loại dữ liệu có thể cần **hai pipeline với chính sách khác nhau**.

### 16.2. Gửi email giao dịch hoặc thanh toán

Mỗi yêu cầu là **công việc có ý nghĩa riêng**. Tự bỏ một yêu cầu cũ khi queue đầy có thể gây mất chức năng. Thường cần **reject có thông báo**, **chờ có timeout** hoặc chuyển sang **tầng lưu bền có xác nhận**.

Nếu producer retry, phải xử lý nguy cơ **trùng yêu cầu**. “Không chủ ý làm rơi vì buffer đầy” và “xử lý đúng một lần” là hai yêu cầu độc lập; queue RAM không tự chứng minh được cả hai.

### 16.3. Log chẩn đoán gần nhất

Thiết bị RAM hạn chế muốn giữ **500 dòng log gần nhất**. Deque có maxlen = 500 là một lựa chọn gọn. Nếu cần biết đã mất bao nhiêu dòng, hãy lưu số thứ tự và thống kê ghi đè. Log phục vụ kiểm toán không nên bị ghi đè âm thầm.

### 16.4. HTTP API khi quá tải

Một API nhận tác vụ vào queue nội bộ có giới hạn. Khi còn chỗ, API trả xác nhận đã nhận và ID theo dõi. Khi đầy, nó có thể trả **phản hồi quá tải** để client tự điều tiết, thay vì giữ kết nối lâu đến lúc hết tài nguyên.

Nếu API chọn chờ ngắn trước khi từ chối, thời gian chờ phải nằm trong **ngân sách độ trễ request**, với cách dừng khi client hủy. Chính sách queue cần phù hợp với rate limiting, số worker và yêu cầu lưu bền của dịch vụ.

### 16.5. Pipeline đọc file

Một luồng đọc file phát các lô dữ liệu; một luồng khác mã hóa rồi ghi. Nếu phải xử lý **đủ mọi lô**, blocking queue giúp giảm tốc luồng đọc khi luồng ghi chưa theo kịp.

Khi kết thúc, consumer phải biết producer đã xong, còn producer không được kẹt vĩnh viễn nếu queue đầy. **Close + drain** ở mục 12 là một lựa chọn. Có thể dùng **sentinel end-of-stream**, nhưng muốn thêm sentinel vào queue đầy vẫn phải có cơ chế chờ/hủy đúng đắn.

## 17. Kiểm thử hành vi của bounded buffer

Một buffer hoạt động đúng không chỉ khi số phần tử ít hơn capacity:

| Ca kiểm thử | Điều cần xác nhận |
| --- | --- |
| Vừa tạo | size=0, rỗng, không lấy được mục |
| Thêm đúng C mục | size=C, FIFO đúng |
| Thêm C+1 với reject | Trả FULL, queue không đổi |
| Thêm C+1 với overwrite | Oldest bị loại, size vẫn C |
| Lấy hết | Không mất hoặc trùng mục trong chính sách giữ đủ dữ liệu |
| Wrap-around | Đúng FIFO dù head quay qua 0 |
| Capacity=1 | Chèn, lấy, reject, overwrite đều đúng |
| Capacity=0 | API từ chối hoặc công bố chính sách riêng |
| Payload None hoặc chuỗi rỗng | Không nhầm dữ liệu hợp lệ với dấu hiệu thiếu mục |
| Nhiều producer lúc đầy | Không vượt C hoặc ghi hỏng dữ liệu do race |
| Nhiều consumer lúc rỗng | Không hai luồng nào lấy cùng một mục |
| Close khi producer đang chờ | Producer thoát bằng CLOSED |
| Close khi consumer đang chờ | Consumer được đánh thức |
| Close khi vẫn còn mục | Drain hay bỏ đúng theo hợp đồng |
| Timeout | Thao tác thành công khi có cơ hội; báo quá hạn khi cần |

### 17.1. Kiểm thử lớp BoundedRing

~~~python
# Reject không được thay đổi nội dung.
r = BoundedRing(1)
assert r.try_put(None)
before = r.snapshot()
assert not r.try_put("X")
assert r.snapshot() == before == [None]
assert r.get() is None

# Phải có cờ riêng khi old_value hợp lệ bằng None.
assert r.try_put(None)
overwritten, old = r.put_overwrite("Y")
assert overwritten is True
assert old is None
assert r.snapshot() == ["Y"]

# Kiểm tra nhiều vòng quay của chỉ số.
r = BoundedRing(3)
for round_id in range(50):
    values = [round_id * 3 + i for i in range(3)]
    for value in values:
        assert r.try_put(value)
    assert r.snapshot() == values
    assert [r.get() for _ in range(3)] == values
assert r.is_empty()

# Thêm nhiều hơn capacity ở chế độ overwrite.
r = BoundedRing(2)
for value in "ABCDE":
    r.put_overwrite(value)
assert r.snapshot() == ["D", "E"]
assert r.overwrites == 3
~~~

### 17.2. Model-based testing

Có thể dùng một danh sách nhỏ làm **mô hình tham chiếu**:

1. Sinh ngẫu nhiên thao tác enqueue và dequeue.
2. Cập nhật danh sách mô hình bằng cùng quy tắc giới hạn sức chứa C.
3. Thực hiện tương ứng trên BoundedRing.
4. Sau **mỗi bước**, so sánh size, nội dung, thứ tự FIFO, giá trị trả về và trạng thái thành công/thất bại.

Với overwrite, khi mô hình đầy thì bỏ phần tử đầu rồi thêm phần tử mới. Cần thử nhiều vòng quay, không chỉ so kết quả cuối cùng. Trong kiểm thử đa luồng, không thể đòi một lịch thực thi cố định; nên kiểm bất biến, việc không trùng/mất mục trái chính sách và khả năng kết thúc. Một lần chạy thành công không chứng minh không có race.

### 17.3. Kiểm thử quá tải có chủ đích

Hãy mô phỏng producer chạy nhanh, consumer bị làm chậm; một consumer ngừng đột ngột; nhiều producer cùng thức khi chỉ có một slot; queue bị đóng đúng lúc một luồng chờ; payload lớn; và một đợt burst rồi giảm. Các trường hợp này kiểm tra **liveness, phản hồi lỗi, xử lý shutdown và phục hồi**, không chỉ kiểm tra thứ tự FIFO.

## 18. Mini project: bộ đệm sự kiện cảm biến có ba chính sách

**Bối cảnh:** Một gateway nhận các sự kiện dạng **(sequence, timestamp, temperature)** rồi đẩy vào bộ đệm có C = 100. Consumer lấy sự kiện để cập nhật bảng điều khiển. Hệ thống cần hỗ trợ:

- **Reject:** từ chối sự kiện mới và báo lỗi cho thiết bị gửi.
- **Block:** chờ tối đa một khoảng thời gian rồi báo quá tải nếu vẫn chưa có chỗ.
- **Overwrite:** bỏ sự kiện cũ nhất, giữ tối đa 100 sự kiện gần nhất.

### 18.1. Thiết kế giao diện rõ ràng

~~~text
offer(event, policy, timeout?)
    -> ACCEPTED
    -> REJECTED_FULL
    -> TIMED_OUT
    -> ACCEPTED_WITH_EVICTION(evicted_sequence)
    -> CLOSED

take(timeout?)
    -> EVENT
    -> TIMED_OUT
    -> CLOSED_AND_EMPTY
~~~

Các trạng thái nên được biểu diễn bằng **enum hoặc kiểu kết quả có cấu trúc**, không chỉ bằng None; dữ liệu hợp lệ có thể chứa giá trị None. API cũng cần công bố rõ **đơn vị timeout**, cách đồng bộ và liệu việc nhận thành công đã có nghĩa lưu bền hay chưa.

### 18.2. Bất biến cần giữ

1. Số mục trong buffer luôn từ 0 đến C.
2. Những phần tử đang chờ được lấy ra theo FIFO tương ứng với thứ tự nhận thành công.
3. Ở reject, **không thay đổi queue** khi trả FULL.
4. Ở block, **không chủ ý loại dữ liệu** do thiếu chỗ; producer không tiếp tục chờ sau khi queue đóng.
5. Ở overwrite, mỗi lần nhận vào lúc đầy làm **mất đúng một phần tử cũ nhất**.
6. Sequence của mục còn lại theo thứ tự hợp lệ và khi ghi đè phải báo đúng sequence bị bỏ.
7. Đóng queue đánh thức bên chờ; không bên nào bị treo vô hạn do thiếu tín hiệu.

### 18.3. Lộ trình thực hiện

**Bước 1 — Ring buffer không đồng thời:** dùng BoundedRing ở mục 8 cho reject và overwrite. Thử C = 1, C = 3 và wrap-around trước khi thêm luồng.

**Bước 2 — Đồng bộ:** sử dụng Condition hoặc một queue thư viện có sẵn để biến kiểm tra điều kiện và cập nhật nội dung thành một thao tác logic an toàn giữa nhiều luồng.

**Bước 3 — Chờ có hạn:** triển khai timeout tính theo **mốc thời gian tuyệt đối** dùng đồng hồ monotonic, tránh khởi động lại tổng thời gian chờ sau mỗi lần thức dậy.

**Bước 4 — Thống kê:** theo dõi số mục accepted, rejected, timed out, overwritten; queue depth hiện tại, mức đầy cao nhất (**high-water mark**), tổng thời gian chờ của producer.

**Bước 5 — Thử tải:** cho consumer tạm dừng rồi chạy lại. Quan sát mục nào còn và tốc độ phục hồi với từng chính sách.

**Bước 6 — Phản biện:** giải thích tại sao bộ đệm “giữ dữ liệu gần nhất” phù hợp để vẽ biểu đồ nhiệt độ trực tiếp, nhưng có thể sai hoàn toàn nếu chứa **cảnh báo cháy** phải được lưu và xác nhận.

### 18.4. Tiêu chí hoàn thành

Bài làm đạt yêu cầu khi code bảo vệ giới hạn C, giữ đúng FIFO trong các mục không bị bỏ, báo đúng kết quả mỗi chính sách, không kẹt khi close hoặc timeout, có kiểm thử đồng thời và nêu được trade-off **bộ nhớ – độ trễ – mất dữ liệu**.

## 19. Bài tập tự luyện có gợi ý

### Bài 1 — Mô phỏng ba chính sách

Một queue có C = 2, ban đầu chứa [A, B]. Producer thêm C, consumer chưa lấy gì. Hãy ghi trạng thái và kết quả theo **reject**, **block**, **overwrite-oldest**.

**Gợi ý:** Reject giữ [A, B] và báo FULL; block giữ [A, B] và producer chờ; overwrite thành [B, C], loại A.

### Bài 2 — Consumer đã lấy khác với dữ liệu bị ghi đè

Queue C = 2 chứa [A, B]. Consumer lấy A, producer thêm C. So sánh kết quả với việc producer ghi đè A để nhận C khi đầy. Vì sao queue cuối giống nhau nhưng ý nghĩa nghiệp vụ khác?

**Gợi ý:** Cùng có [B, C]. Ở cách đầu, A đã được consumer lấy; ở cách ghi đè, A bị bỏ mà chưa được lấy.

### Bài 3 — Chỉ số vòng

Ring C = 5 có head = 4, size = 3. Hãy chỉ ra vị trí ba phần tử logic và chỉ số thêm tiếp theo.

**Gợi ý:** Các ô 4, 0, 1; tail = (4 + 3) mod 5 = 2.

### Bài 4 — Đầy hay rỗng?

Ring buffer có head = tail = 3. Có thể kết luận queue rỗng không? Nếu có size, hai giá trị nào phân biệt rỗng với đầy?

**Gợi ý:** Không thể kết luận chỉ từ head = tail. Size = 0 là rỗng; size = C là đầy.

### Bài 5 — Vì sao dùng while khi chờ?

Hai producer đang chờ vì queue đầy. Consumer lấy đúng một mục rồi phát tín hiệu. Vì sao hai producer không được tự tin cùng thêm thành công?

**Gợi ý:** Chỉ có một slot. Sau khi một producer đã thêm, producer còn lại phải kiểm tra lại điều kiện. Spurious wakeup cũng đòi hỏi kiểm tra lại.

### Bài 6 — Timeout không phải xác nhận đã nhận

Producer gọi put với timeout 200 ms trên queue đầy; consumer không lấy mục nào trong thời gian đó. Hàm phải trả gì và caller có được khẳng định mục đã được nhận không?

**Gợi ý:** Báo timeout/Full theo API. Caller không được giả định đã enqueue thành công.

### Bài 7 — Ước lượng thời điểm đầy

Producer tạo 120 sự kiện/giây, consumer xử lý 90 sự kiện/giây. Queue rỗng có capacity 300. Theo mô hình tốc độ đều, sau bao lâu queue đầy? Tăng capacity lên 600 có loại bỏ chênh lệch không?

**Gợi ý:** Chênh lệch 30 sự kiện/giây, lần lượt khoảng 10 và 20 giây; chênh lệch tốc độ vẫn tồn tại.

### Bài 8 — Chọn chính sách

Ứng dụng A cần lưu 100 dòng log mới nhất. Ứng dụng B nhận yêu cầu thanh toán cần có phản hồi rõ ràng khi quá tải. Ứng dụng C xử lý các lô file, không được bỏ lô và có thể chờ producer giảm tốc. Chọn chính sách và API Python phù hợp.

**Gợi ý:** A phù hợp deque(maxlen=100); B cần reject minh bạch hoặc tầng lưu bền; C phù hợp queue.Queue(maxsize=C) với put blocking/timeout.

### Bài 9 — Phát hiện khoảng dữ liệu bị ghi đè

Một buffer overwrite C = 3 đang chứa các sự kiện có sequence 10, 11, 12. Tiếp tục thêm 13, 14 khi đầy. Những sequence nào còn? Làm thế nào để consumer nhận biết các sequence đã mất?

**Gợi ý:** Còn 12, 13, 14; dùng số thứ tự, kiểm tra khoảng thiếu và bộ đếm overwritten.

### Bài 10 — Queue rỗng nhưng công việc chưa xong

Consumer vừa lấy một công việc rồi xử lý rất lâu; queue hiện tại rỗng. Có thể kết luận hệ thống không còn việc đang dở không?

**Gợi ý:** Không. Phải theo dõi **in-flight work** hoặc outstanding task, không chỉ queue depth.

### Bài 11 — Đóng queue khi có bên đang chờ

Producer đang chờ vì queue đầy. Một tác vụ khác gọi close. Tại sao chỉ đặt cờ closed mà không phát tín hiệu có thể khiến producer vẫn bị kẹt? Nêu thứ tự xử lý đúng.

**Gợi ý:** Đặt cờ dưới lock rồi đánh thức bên chờ. Sau khi lấy lại lock, producer phải kiểm tra closed trước khi thao tác ghi.

### Bài 12 — Kiểm thử ngẫu nhiên

Viết một mô hình tham chiếu bằng list rồi sinh ngẫu nhiên 1.000 thao tác put/get trên BoundedRing với capacity 1, 2, 7. So sánh kết quả sau **mỗi bước**, không chỉ ở cuối.

**Gợi ý:** Kiểm size, snapshot, kết quả reject/overwrite, FIFO và nhiều lần wrap-around.

## 20. Checklist lựa chọn và tổng kết

Trước khi đưa bounded buffer vào hệ thống, hãy tự hỏi:

1. **Sức chứa:** C tính theo số mục, số byte hay cả hai? Đầu vào đã được xác thực?
2. **Ý nghĩa dữ liệu:** Có được bỏ mục không? Cần dữ liệu đầy đủ hay mới nhất?
3. **Khi đầy:** Reject, block hay overwrite? Caller nhận biết thất bại/mất dữ liệu thế nào?
4. **Thứ tự:** FIFO cho các mục còn được giữ có được bảo đảm? Nhiều consumer có thể hoàn thành khác thứ tự không?
5. **Độ trễ:** Có timeout và ngân sách thời gian cho yêu cầu nghiệp vụ không?
6. **Đồng bộ:** Kiểm tra điều kiện và cập nhật dữ liệu có được bảo vệ đúng cách không?
7. **Đóng queue:** Producer và consumer đang chờ có được đánh thức và thoát không?
8. **Đang xử lý:** Có theo dõi in-flight, xác nhận xử lý, retry và chống trùng khi cần không?
9. **Quan sát:** Có số reject, timeout, overwrite, queue depth, high-water mark và thời gian chờ không?
10. **Độ phức tạp:** Đã phân biệt O(1) xử lý cấu trúc với thời gian chờ có thể rất dài?
11. **Tốc độ:** Producer và consumer có chênh lệch lâu dài hay chỉ burst? Capacity có dựa vào tải thực tế?
12. **Kiểm thử:** Đã thử rỗng, đầy, C=1, wrap-around, chờ, đóng và cập nhật đồng thời?

**Kết luận:** Một **queue hoặc deque có giới hạn** giúp giữ phần bộ nhớ của cấu trúc trong sức chứa hữu hạn, nhưng **không tự giải quyết quá tải**. **Reject** giữ dữ liệu cũ và báo không nhận mục mới; **block** tạo backpressure nhưng có thể tăng độ trễ; **overwrite** giữ dữ liệu mới hơn bằng cách bỏ phần tử cũ chưa được tiêu thụ. Với **ring buffer**, thêm/lấy và xử lý đầy có thể mất O(1) công việc trong mô hình ô nhớ cố định; các yêu cầu về **đồng bộ, timeout, shutdown, quan sát mất dữ liệu và lưu bền** vẫn phải thiết kế riêng. Hãy chọn theo **tính đầy đủ của dữ liệu, mức độ mới cần thiết, giới hạn bộ nhớ và năng lực tiêu thụ** của ứng dụng.




