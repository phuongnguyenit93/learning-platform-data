# Thứ tự giữa các phần tử có cùng ưu tiên và cách giữ tính ổn định

**Hàng đợi ưu tiên** (*priority queue*) lấy phần tử dựa trên mức ưu tiên, không nhất thiết theo thứ tự đến trước như hàng đợi FIFO thông thường. Nhưng khi hai phần tử có **cùng mức ưu tiên**, hệ thống cần một quy tắc để quyết định phần tử nào được lấy trước. Nếu yêu cầu phần tử đến trước được phục vụ trước trong nhóm cùng ưu tiên, hàng đợi cần có **tính ổn định** (*stability*).

Heap nhị phân tự nó không bảo đảm tính ổn định. Khi hai phần tử có cùng khóa ưu tiên, thứ tự của chúng có thể thay đổi sau các lần đổi chỗ trong sift-up, sift-down hoặc heapify. Cách phổ biến để giữ ổn định là gắn thêm một **số thứ tự tăng dần** (*sequence number*) vào mỗi phần tử. Hàng đợi so sánh theo cặp `(priority, sequence)`: ưu tiên quyết định nhóm nào được lấy trước; sequence quyết định thứ tự bên trong nhóm đó.

Bài thuộc chương **Heap và hàng đợi ưu tiên** của học phần cấu trúc dữ liệu. Ta sẽ định nghĩa chính xác tính ổn định, thiết kế khóa ghép cho min-heap và max-heap, cài đặt bằng Python, xử lý payload không thể so sánh, và phân tích các trường hợp cập nhật ưu tiên, hủy phần tử, đồng thời và fairness.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt thứ tự ưu tiên với thứ tự đến của các phần tử.
- Định nghĩa tính ổn định: FIFO chỉ trong nhóm có cùng mức ưu tiên.
- Giải thích vì sao heap thông thường không tự giữ thứ tự giữa các phần tử bằng ưu tiên.
- Dùng sequence number làm khóa phụ để tạo thứ tự từ điển `(priority, sequence)`.
- Chọn đúng dấu và thứ tự trường cho min-priority queue và max-priority queue.
- Cài đặt hàng đợi ưu tiên ổn định bằng `heapq`.
- Hiểu vì sao sequence number còn tránh việc so sánh payload không hỗ trợ thứ tự.
- Xác định chính sách khi cập nhật ưu tiên, hủy tác vụ hoặc có nhiều luồng thêm phần tử.
- Phân tích chi phí O(log n), bộ nhớ O(n) và giới hạn fairness của FIFO trong nhóm ưu tiên.

## 1. Thứ tự ưu tiên và thứ tự đến là hai tiêu chí khác nhau

Hàng đợi FIFO thông thường phục vụ phần tử theo thứ tự được thêm:

~~~text
Thêm:  A -> B -> C
Lấy:   A -> B -> C
~~~

Hàng đợi ưu tiên chọn phần tử có mức ưu tiên tốt nhất trước. Giả sử số nhỏ hơn nghĩa là ưu tiên cao hơn:

| Tác vụ | Ưu tiên | Thứ tự đến |
|---|---:|---:|
| A | 3 | 1 |
| B | 1 | 2 |
| C | 1 | 3 |
| D | 2 | 4 |

Thứ tự lấy theo ưu tiên tăng dần là:

~~~text
B -> C -> D -> A
~~~

B và C cùng ưu tiên 1 nên tính ổn định yêu cầu B (đến trước) đứng trước C. D đến sau nhưng có ưu tiên 2, vì vậy vẫn được lấy trước A có ưu tiên 3.

**Ổn định không có nghĩa toàn bộ hàng đợi là FIFO.** Nó chỉ giữ thứ tự đến giữa các phần tử được xem là bằng nhau theo mức ưu tiên.

### Định nghĩa vận hành

Một priority queue ổn định thỏa điều kiện:

> Nếu hai phần tử x và y có cùng mức ưu tiên, và x được đưa vào hàng đợi trước y, thì nếu cả hai vẫn còn trong hàng đợi, x phải được lấy ra trước y.

Điều kiện “nếu cả hai vẫn còn” quan trọng: nếu x bị hủy trước khi được lấy, y có thể trở thành phần tử tiếp theo của nhóm.

## 2. Heap thông thường không bảo đảm ổn định

Heap nhị phân chỉ duy trì quan hệ giữa cha và con. Trong min-heap:

\[
priority(parent)\le priority(child).
\]

Nếu hai phần tử có cùng ưu tiên, cả hai cách sắp xếp sau đều hợp lệ:

~~~text
Heap A:                 Heap B:

       1(A)                    1(B)
       /                       /
    1(B)                    1(A)
~~~

Nếu heap chỉ lưu priority và payload, thao tác sift có thể đổi vị trí các phần tử bằng ưu tiên. Ví dụ, khi pop gốc, phần tử cuối được đưa lên đầu rồi sift-down; phần tử bằng ưu tiên có thể đi qua phần tử khác mà không vi phạm heap-order.

Một số lần chạy có thể tình cờ giữ thứ tự đến, nhưng đó không phải bảo đảm của cấu trúc. Nếu API hứa tính ổn định, thứ tự đến phải là một phần của khóa so sánh.

### Ví dụ tình huống

Thêm ba tác vụ cùng ưu tiên:

~~~python
push(5, "A")
push(5, "B")
push(5, "C")
~~~

Heap chỉ so sánh số 5 không có đủ thông tin để biết A đến trước B và C. Cần thêm một trường phụ có thứ tự duy nhất.

## 3. Khóa ghép: priority cộng sequence number

Mỗi lần thêm phần tử, cấp một số thứ tự tăng dần:

| Phần tử | Priority | Sequence | Khóa so sánh |
|---|---:|---:|---|
| A | 5 | 0 | (5, 0) |
| B | 5 | 1 | (5, 1) |
| C | 3 | 2 | (3, 2) |
| D | 5 | 3 | (5, 3) |

Với min-priority queue, so sánh tuple theo thứ tự từ trái sang phải:

1. So sánh priority trước.
2. Nếu priority khác nhau, priority quyết định.
3. Nếu priority bằng nhau, sequence nhỏ hơn đứng trước.

Kết quả lấy:

~~~text
C (3, 2) -> A (5, 0) -> B (5, 1) -> D (5, 3)
~~~

Sequence number đóng vai trò **tie-breaker**. Nó không thay đổi mức ưu tiên nghiệp vụ; nó chỉ xác định thứ tự trong nhóm đồng hạng.

### Vì sao sequence phải duy nhất?

Nếu hai phần tử cùng priority và cùng sequence, heap có thể phải so sánh tiếp payload. Payload có thể là đối tượng không hỗ trợ phép nhỏ hơn, gây `TypeError` trong Python. Một bộ đếm tăng dần bảo đảm mỗi lần thêm có sequence khác nhau trong vòng đời của hàng đợi.

Một số hệ thống có thể dùng ID duy nhất khác, nhưng nếu ID không phản ánh thứ tự đến thì nó chỉ tạo thứ tự xác định, chưa chắc tạo FIFO. Muốn ổn định theo thời điểm enqueue, tie-breaker phải phản ánh thứ tự enqueue.

## 4. Min-priority queue ổn định

Nếu số priority nhỏ hơn được lấy trước, khóa so sánh là:

\[
(priority,\ sequence).
\]

Sequence tăng dần theo thời điểm thêm. Ví dụ:

~~~text
Thứ tự enqueue:
A: priority 2, sequence 0
B: priority 1, sequence 1
C: priority 1, sequence 2
D: priority 2, sequence 3

Thứ tự dequeue:
B -> C -> A -> D
~~~

Trong Python, tuple được so sánh từ trái sang phải. Vì vậy `(1, 1, payload_B)` đứng trước `(1, 2, payload_C)`, và cả hai đứng trước `(2, 0, payload_A)`.

Nếu priority là số nguyên hoặc số thực thông thường, cách này trực tiếp và dễ kiểm tra. Với kiểu priority tùy chỉnh, cần một quy tắc so sánh nhất quán; phần 11 sẽ bàn thêm.

## 5. Max-priority queue ổn định

Nếu số priority lớn hơn được lấy trước, ta vẫn muốn sequence nhỏ hơn đứng trước khi priority bằng nhau.

Với priority số, một cách dùng min-heap có sẵn là đổi dấu priority:

\[
(-priority,\ sequence).
\]

Ví dụ:

~~~text
Thứ tự enqueue:
A: priority 5, sequence 0
B: priority 8, sequence 1
C: priority 8, sequence 2
D: priority 3, sequence 3

Khóa trong min-heap:
A: (-5, 0)
B: (-8, 1)
C: (-8, 2)
D: (-3, 3)

Thứ tự dequeue:
B -> C -> A -> D
~~~

Không đảo dấu sequence. Nếu dùng `-sequence`, phần tử đến sau trong nhóm bằng ưu tiên sẽ bị lấy trước, phá tính ổn định.

### Bảng chọn khóa

| Loại hàng đợi | Khóa dùng trong min-heap nội bộ | Phần tử được lấy trước |
|---|---|---|
| Min-priority queue | (priority, sequence) | Priority nhỏ nhất; hòa thì đến trước |
| Max-priority queue, priority số | (-priority, sequence) | Priority lớn nhất; hòa thì đến trước |
| Min-priority queue với comparator riêng | (normalized_priority, sequence) | Theo thứ tự chuẩn hóa |
| Max-priority queue với comparator riêng | Wrapper đảo comparator, rồi sequence tăng | Theo comparator đảo; hòa thì đến trước |

## 6. Cài đặt Python bằng heapq

Mô-đun `heapq` duy trì min-heap trên list. Ta thêm sequence vào tuple để có thứ tự ổn định.

~~~python
from heapq import heappush, heappop
from itertools import count


class StablePriorityQueue:
    """Min-priority queue ổn định; priority là int hoặc float."""

    def __init__(self, *, highest_first: bool = False):
        self._heap = []
        self._sequence = count()
        self._highest_first = highest_first

    def __len__(self) -> int:
        return len(self._heap)

    def __bool__(self) -> bool:
        return bool(self._heap)

    def _stored_priority(self, priority: int | float) -> int | float:
        return -priority if self._highest_first else priority

    def _original_priority(self, stored: int | float) -> int | float:
        return -stored if self._highest_first else stored

    def push(self, priority: int | float, item: object) -> None:
        stored = self._stored_priority(priority)
        sequence = next(self._sequence)
        heappush(self._heap, (stored, sequence, item))

    def peek(self) -> tuple[int | float, object]:
        if not self._heap:
            raise IndexError("peek from empty priority queue")

        stored, _, item = self._heap[0]
        return self._original_priority(stored), item

    def pop(self) -> tuple[int | float, object]:
        if not self._heap:
            raise IndexError("pop from empty priority queue")

        stored, _, item = heappop(self._heap)
        return self._original_priority(stored), item


queue = StablePriorityQueue()
queue.push(2, "A")
queue.push(1, "B")
queue.push(1, "C")
queue.push(2, "D")

assert [queue.pop() for _ in range(len(queue))] == [
    (1, "B"),
    (1, "C"),
    (2, "A"),
    (2, "D"),
]

max_queue = StablePriorityQueue(highest_first=True)
max_queue.push(5, "A")
max_queue.push(8, "B")
max_queue.push(8, "C")
max_queue.push(3, "D")

assert [max_queue.pop() for _ in range(len(max_queue))] == [
    (8, "B"),
    (8, "C"),
    (5, "A"),
    (3, "D"),
]

payload_queue = StablePriorityQueue()
payload_queue.push(4, {"name": "first"})
payload_queue.push(4, {"name": "second"})

assert [
    payload_queue.pop()[1]["name"]
    for _ in range(len(payload_queue))
] == ["first", "second"]
~~~

### Đọc mã theo thứ tự so sánh

Mỗi entry trong heap là bộ ba:

- stored: priority gốc hoặc priority đã đổi dấu.
- sequence: số thứ tự tăng dần.
- item: payload cần trả về.

Python so sánh tuple theo thứ tự từ trái sang phải. Nếu stored khác nhau, nó quyết định. Nếu bằng nhau, sequence duy nhất quyết định trước khi Python cần so sánh item. Vì vậy payload có thể là chuỗi, dictionary hoặc đối tượng không định nghĩa phép nhỏ hơn.

Lớp ví dụ chỉ nhận priority số để phép đổi dấu ở max-priority queue có nghĩa. Nếu priority là kiểu tùy chỉnh, hãy cung cấp một khóa chuẩn hóa hoặc wrapper comparator có thứ tự nhất quán.

## 7. Payload không thể so sánh và lỗi TypeError

Một priority queue thường chứa đối tượng nghiệp vụ:

~~~python
job_a = {"name": "resize-image", "owner": "team-a"}
job_b = {"name": "send-email", "owner": "team-b"}
~~~

Dictionary không hỗ trợ thứ tự nhỏ hơn giữa hai payload. Nếu heap lưu tuple chỉ gồm (priority, item), hai phần tử cùng priority buộc Python phải so sánh item để phá hòa:

~~~python
# Có thể gây TypeError khi hai priority bằng nhau:
# heappush(heap, (5, job_a))
# heappush(heap, (5, job_b))
~~~

Tuple (priority, sequence, item) tránh vấn đề này vì sequence khác nhau. Python dừng so sánh tại trường sequence và không cần xét payload.

### Không nên dùng payload làm tie-breaker

Dùng tên task, địa chỉ object hoặc repr(item) làm tie-breaker có thể tạo thứ tự xác định, nhưng không phản ánh thứ tự đến. Nó cũng có thể thay đổi theo dữ liệu hoặc phiên chạy. Nếu yêu cầu là FIFO trong nhóm ưu tiên, hãy dùng sequence được cấp lúc enqueue.

## 8. Sequence number và thời điểm enqueue

Sequence number nên được cấp **ngay khi phần tử được chấp nhận vào hàng đợi**, không phải khi phần tử được lấy ra hoặc khi bắt đầu xử lý.

~~~text
t0: enqueue A, priority 4 -> seq 0
t1: enqueue B, priority 2 -> seq 1
t2: enqueue C, priority 2 -> seq 2
t3: enqueue D, priority 4 -> seq 3

Lấy theo priority:
B(seq 1), C(seq 2), A(seq 0), D(seq 3)
~~~

Điều này xác định thứ tự đến trong từng nhóm ưu tiên độc lập với thời gian xử lý. Nếu sequence được cấp khi pop, các phần tử đã mất thông tin thứ tự enqueue và không còn bảo đảm FIFO khi hòa.

### Định nghĩa “đến trước” trong hệ thống

Trong một tiến trình đơn luồng, thứ tự gọi push là rõ ràng. Trong hệ thống nhiều producer, hai lời gọi có thể chồng lấn. Khi đó hệ thống phải định nghĩa điểm tuyến tính hóa (*linearization point*): thời điểm một enqueue được xem là đã xảy ra.

Nếu yêu cầu FIFO toàn cục giữa các producer, cấp sequence và thêm entry vào heap cần được đồng bộ như một thao tác nguyên tử theo thứ tự đó. Nếu chỉ cấp sequence trong từng worker, hai worker có thể tạo sequence trùng hoặc không có thứ tự toàn cục.

## 9. Khi ưu tiên thay đổi sau lúc enqueue

Một phần tử có thể đang chờ nhưng mức ưu tiên được cập nhật. Ví dụ tác vụ gần deadline hơn nên được tăng ưu tiên.

Cần quyết định một trong hai semantics:

1. **Giữ thời điểm đến ban đầu:** phần tử giữ sequence cũ. Khi nó quay lại cùng nhóm ưu tiên, nó đứng theo vị trí enqueue ban đầu.
2. **Coi cập nhật là enqueue mới:** cấp sequence mới. Trong nhóm ưu tiên mới, phần tử đứng sau những phần tử đã chờ ở mức đó.

Không có lựa chọn nào đúng cho mọi hệ thống. Scheduling, retry queue và tác vụ tương tác có thể cần chính sách khác nhau. Hợp đồng API nên nói rõ.

### Vì sao không sửa tuple đang nằm trong heap?

Nếu sửa priority hoặc sequence trực tiếp mà không khôi phục heap-order, phần tử có thể nằm sai vị trí. Heap không tự biết khóa đã thay đổi.

Các cách xử lý phổ biến:

- Xóa entry cũ và chèn entry mới bằng API hỗ trợ.
- Dùng indexed heap để tìm vị trí phần tử và cập nhật rồi sift.
- Dùng lazy invalidation: đánh dấu entry cũ đã lỗi thời, chèn entry mới, bỏ qua entry cũ khi pop.

Với lazy invalidation, cần quản lý bộ nhớ của entry cũ và có thể định kỳ rebuild heap nếu tombstone tích lũy nhiều.

## 10. Hủy phần tử và lazy invalidation

Heap thông thường không tìm nhanh một payload bất kỳ để xóa; tìm kiếm có thể O(n). Một kỹ thuật phổ biến là **lazy invalidation**:

- Mỗi tác vụ có một entry hiện hành.
- Khi hủy hoặc cập nhật, đánh dấu entry cũ là removed.
- Nếu cần cập nhật, thêm entry mới với sequence theo chính sách đã chọn.
- Khi pop, bỏ qua các entry đã bị đánh dấu.

Ví dụ minh họa ý tưởng:

~~~python
from heapq import heappush, heappop
from itertools import count

REMOVED = object()


class MutableStableQueue:
    def __init__(self):
        self._heap = []
        self._entries = {}
        self._sequence = count()

    def add_or_update(self, task_id, priority, item):
        old = self._entries.pop(task_id, None)
        if old is not None:
            old[2] = REMOVED

        entry = [priority, next(self._sequence), item, task_id]
        self._entries[task_id] = entry
        heappush(self._heap, entry)

    def cancel(self, task_id):
        entry = self._entries.pop(task_id, None)
        if entry is not None:
            entry[2] = REMOVED
            return True
        return False

    def pop(self):
        while self._heap:
            priority, sequence, item, task_id = heappop(self._heap)

            if item is REMOVED:
                continue

            current = self._entries.get(task_id)
            if current is None or current[1] != sequence:
                continue

            del self._entries[task_id]
            return priority, item

        raise IndexError("pop from empty priority queue")
~~~

Ví dụ trên minh họa semantics “update là enqueue mới”: entry mới nhận sequence mới. Nó giả định task_id duy nhất và hashable; trong code production, nên dùng entry type rõ ràng, tránh so sánh trường item/tombstone và thêm cơ chế compaction khi heap chứa quá nhiều entry lỗi thời.

### Lưu ý về thứ tự tuple của entry mutable

Trong ví dụ, entry là list có dạng [priority, sequence, item, task_id]. Nếu hai trường đầu cùng bằng nhau, Python có thể tiếp tục so sánh item; điều này không xảy ra nếu sequence là duy nhất. Với hệ thống có thể khôi phục counter từ dữ liệu lưu bền vững, phải bảo đảm sequence không trùng trong cùng miền ưu tiên và cùng heap. Một cách chắc chắn hơn là giữ counter tăng đơn điệu hoặc dùng ID tie-breaker duy nhất.

## 11. Comparator và khái niệm “cùng ưu tiên”

Với số nguyên, hai priority bằng nhau khi a == b. Nhưng kiểu priority tùy chỉnh có thể xác định thứ tự qua comparator. Khi đó “cùng ưu tiên” nên được hiểu là **tương đương theo comparator**, không nhất thiết là cùng object hoặc cùng biểu diễn.

Ví dụ hai mức ưu tiên có thể khác nhãn nhưng được quy về cùng rank:

~~~python
priority_rank = {
    "urgent": 0,
    "high": 1,
    "normal": 2,
    "low": 3,
}
~~~

Ta có thể dùng rank làm trường đầu tiên và sequence làm trường thứ hai:

~~~python
queue.push(priority_rank["high"], job_a)
queue.push(priority_rank["high"], job_b)
~~~

Cần bảo đảm phép so sánh có tính nhất quán (thứ tự nghiêm ngặt yếu hoặc một thứ tự toàn phần phù hợp). Các giá trị như NaN có thể làm quan hệ so sánh không phản xạ theo cách mong đợi; không nên đưa chúng vào heap nếu chưa chuẩn hóa.

### Độ ổn định không thay thế comparator

Sequence chỉ phá hòa sau khi hai priority được xem là tương đương. Nó không sửa một comparator không bắc cầu hoặc thay đổi trong lúc phần tử đang nằm trong heap. Nếu quy tắc ưu tiên thay đổi theo thời gian, cần cập nhật/rebuild queue theo hợp đồng mới.

## 12. Tính ổn định và fairness

FIFO trong nhóm cùng ưu tiên giúp giảm tình trạng một phần tử bị vượt qua bởi phần tử mới có cùng mức ưu tiên. Tuy nhiên, nó **không bảo đảm fairness giữa các mức ưu tiên khác nhau**.

Ví dụ:

- Tác vụ priority 1 luôn được lấy trước priority 5.
- Nếu liên tục có tác vụ priority 1 mới đến, một tác vụ priority 5 có thể chờ rất lâu.
- Sequence chỉ sắp xếp các tác vụ cùng priority; nó không nâng priority của tác vụ chờ lâu.

Một số hệ thống dùng **aging**: tăng ưu tiên theo thời gian chờ để tránh starvation. Aging làm thay đổi priority theo thời gian, vì vậy cần cập nhật khóa trong heap hoặc dùng một cấu trúc phù hợp với priority động. Không thể chỉ thêm sequence rồi coi fairness đã được giải quyết.

### Các thuộc tính khác nhau

| Thuộc tính | Câu hỏi được trả lời |
|---|---|
| Priority ordering | Nhóm ưu tiên nào được phục vụ trước? |
| Stability | Trong cùng nhóm, ai đến trước được lấy trước? |
| Fairness | Các nhóm/tác vụ có cơ hội được phục vụ hợp lý theo chính sách không? |
| Starvation freedom | Có bảo đảm một tác vụ không phải chờ vô hạn không? |
| Determinism | Cùng đầu vào và cùng thứ tự enqueue có cho cùng thứ tự lấy không? |

Một priority queue ổn định thường cải thiện tính xác định trong nhóm hòa, nhưng chưa tự bảo đảm starvation freedom.

## 13. Độ phức tạp thời gian và bộ nhớ

Với n entry đang hoạt động, heap có chiều cao O(log n). Sequence number làm khóa so sánh dài hơn một trường nhưng không làm thay đổi bậc độ phức tạp.

| Thao tác | Độ phức tạp | Ghi chú |
|---|---:|---|
| Cấp sequence | O(1) amortized | Bộ đếm tăng đơn điệu |
| Push | O(log n) | Sift-up theo khóa ghép |
| Peek | O(1) | Đọc entry gốc |
| Pop | O(log n) | Sift-down theo khóa ghép |
| Tìm task bất kỳ | O(n) nếu không có index | Heap không định vị payload tùy ý |
| Hủy bằng lazy invalidation | O(1) kỳ vọng với dictionary | Entry cũ vẫn chiếm chỗ tới khi được pop/compact |
| Pop bỏ qua tombstone | Có thể pop nhiều entry | Chi phí amortized phụ thuộc số entry lỗi thời |
| Bộ nhớ | O(n) entry | Thêm sequence và metadata |

Nếu dùng dictionary từ task_id tới entry, lookup/cancel có thể O(1) kỳ vọng, nhưng heap có thể chứa tombstone. Khi số entry lỗi thời quá lớn, rebuild heap từ các entry còn sống tốn O(n) và có thể được thực hiện theo ngưỡng.

### Chi phí sequence number

Sequence là số nguyên tăng dần. Trong Python, số nguyên có độ dài tùy giá trị nên không tràn theo kiểu số nguyên cố định; trong ngôn ngữ dùng integer hữu hạn, phải tính đến overflow. Không được để sequence quay vòng rồi trùng với entry còn sống trong cùng nhóm so sánh.

## 14. Các lỗi thường gặp

1. **Cho rằng heap tự ổn định:** heap chỉ duy trì heap-order, không giữ FIFO khi priority bằng nhau.
2. **Dùng priority đơn lẻ làm khóa:** thiếu thông tin thứ tự đến.
3. **Đặt sequence trước priority:** khi đó thứ tự đến có thể lấn át mức ưu tiên.
4. **Đảo cả priority và sequence trong max-heap:** phần tử đến sau sẽ thắng khi hòa.
5. **Dùng payload làm tie-breaker:** payload có thể không so sánh được hoặc không phản ánh FIFO.
6. **Cấp sequence lúc pop:** mất thứ tự enqueue ban đầu.
7. **Dùng sequence cục bộ từng producer:** có thể trùng hoặc không tạo thứ tự toàn cục.
8. **Sửa priority tại chỗ trong heap:** phá heap-order nếu không sift/rebuild.
9. **Không định nghĩa semantics khi update:** giữ sequence cũ và cấp sequence mới tạo hai kết quả khác nhau.
10. **Hủy entry nhưng để nó được trả về sau:** cần tombstone hoặc xóa vật lý có cập nhật heap.
11. **Để tombstone tích lũy vô hạn:** cần compaction/rebuild theo ngưỡng.
12. **Nhầm stability với fairness:** FIFO trong nhóm không ngăn starvation giữa các nhóm.
13. **Không chuẩn hóa comparator:** priority tương đương phải được xác định nhất quán.
14. **Bỏ qua NaN hoặc giá trị không có thứ tự:** có thể làm kết quả heap không xác định theo ý định.
15. **Không đồng bộ cấp sequence và push:** nhiều luồng có thể tạo thứ tự không khớp điểm enqueue được hệ thống công nhận.

## 15. Bài tập tự kiểm tra

Dùng các tác vụ sau cho câu 1–5:

| Tác vụ | Priority | Thứ tự enqueue |
|---|---:|---:|
| A | 3 | 0 |
| B | 1 | 1 |
| C | 1 | 2 |
| D | 2 | 3 |
| E | 1 | 4 |
| F | 3 | 5 |

**Câu 1.** Với min-priority queue ổn định, thứ tự dequeue là gì?

**Câu 2.** Nếu chỉ lưu priority mà không lưu sequence, vì sao không thể bảo đảm B, C, E được lấy đúng thứ tự đó?

**Câu 3.** Với max-priority queue, thứ tự dequeue là gì nếu vẫn giữ FIFO trong nhóm cùng priority?

**Câu 4.** Với max-priority queue dùng min-heap nội bộ, khóa ghép nên là gì? Vì sao sequence không đổi dấu?

**Câu 5.** Nếu C bị hủy trước khi queue bắt đầu pop, thứ tự lấy còn lại là gì?

**Câu 6.** Một payload là dictionary và hai task có cùng priority. Vì sao tuple (priority, payload) có thể lỗi trong Python? Sequence giải quyết vấn đề như thế nào?

**Câu 7.** Một task được enqueue với priority 5, sau đó cập nhật thành priority 2. Nêu hai semantics hợp lệ về sequence và ảnh hưởng của chúng khi có task khác priority 2 đang chờ.

**Câu 8.** Vì sao cấp sequence và push cần được đồng bộ trong hàng đợi nhiều producer nếu cần FIFO toàn cục?

**Câu 9.** Tính ổn định có bảo đảm một task priority thấp không bị starvation không? Giải thích.

**Câu 10.** Khi dùng lazy invalidation để hủy task, vì sao heap có thể lớn hơn số task đang hoạt động? Cần biện pháp gì?

**Câu 11.** Nếu comparator coi hai priority là tương đương dù chúng có biểu diễn khác nhau, sequence nên được dùng ở bước nào?

**Câu 12.** So sánh độ phức tạp push/pop của heap ổn định với heap thông thường. Việc thêm sequence làm thay đổi bậc độ phức tạp không?

### Gợi ý đáp án

1. **B → C → E → D → A → F**. Priority tăng dần; trong nhóm priority 1 là B, C, E theo thứ tự đến; nhóm 3 là A trước F.
2. Heap chỉ giữ quan hệ cha–con theo priority; các phần tử bằng nhau có thể đổi vị trí sau sift-up/sift-down nên không có bảo đảm FIFO.
3. **A → F → D → B → C → E**. Priority 3 trước 2 trước 1; trong mỗi nhóm giữ sequence tăng.
4. Dùng (-priority, sequence). Đổi dấu priority để số lớn được xếp trước trong min-heap; giữ sequence tăng để phần tử đến trước thắng khi hòa.
5. **B → E → D → A → F**. C bị loại khỏi hàng đợi; thứ tự tương đối của các entry còn lại không đổi.
6. Python có thể so sánh dictionary khi priority bằng nhau và gây TypeError vì dictionary không hỗ trợ thứ tự nhỏ hơn. Sequence duy nhất trở thành trường quyết định trước payload.
7. Có thể giữ sequence cũ để giữ vị trí đến ban đầu, hoặc cấp sequence mới để coi update là enqueue mới và đứng sau các task priority 2 đã chờ.
8. Nếu cấp sequence và push không được tuyến tính hóa cùng nhau, producer có thể nhận số trước nhưng thêm sau, khiến thứ tự sequence khác thứ tự enqueue mà API công nhận.
9. Không. FIFO chỉ áp dụng trong cùng priority; tác vụ priority thấp có thể bị tác vụ priority cao đến liên tục vượt qua. Aging hoặc chính sách fairness khác có thể cần thiết.
10. Entry đã hủy vẫn nằm trong heap cho tới khi pop gặp tombstone. Dùng compaction/rebuild định kỳ hoặc indexed heap để xóa vật lý.
11. Sau khi comparator xác định hai priority tương đương, sequence là tie-breaker thứ hai; không dùng sequence thay thế comparator.
12. Cả hai đều O(log n) cho push/pop, O(1) cho peek. Sequence chỉ thêm một phép so sánh hằng số và một trường metadata, không đổi bậc độ phức tạp.

## Ghi nhớ

Heap không tự bảo đảm thứ tự đến giữa các phần tử có cùng ưu tiên. Để tạo **priority queue ổn định**, gắn một sequence number tăng dần lúc enqueue và so sánh khóa ghép. Với min-priority queue dùng (priority, sequence); với max-priority queue số dùng (-priority, sequence) khi cài trên min-heap. Sequence luôn tăng theo thứ tự đến, không đảo dấu.

Tính ổn định chỉ bảo đảm **FIFO trong nhóm có cùng mức ưu tiên**; priority vẫn quyết định nhóm nào được lấy trước. Sequence duy nhất cũng giúp tránh so sánh payload không có thứ tự trong tuple Python. Nếu priority thay đổi, phải quy định giữ sequence cũ hay cấp sequence mới; nếu hủy bằng lazy invalidation, cần bỏ qua tombstone và quản lý bộ nhớ.

Push/pop vẫn O(log n), peek O(1), bộ nhớ O(n) cho entry đang lưu. Trong hệ thống nhiều producer, việc cấp sequence và enqueue cần được đồng bộ nếu muốn FIFO toàn cục. Đừng nhầm stability với fairness: một hàng đợi ổn định vẫn có thể làm tác vụ ưu tiên thấp chờ vô hạn nếu chính sách không có aging hoặc cơ chế chống starvation.
