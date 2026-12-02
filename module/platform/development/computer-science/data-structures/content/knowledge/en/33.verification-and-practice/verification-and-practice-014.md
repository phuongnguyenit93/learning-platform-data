# Bài tập tổng hợp từ yêu cầu sử dụng đến cài đặt và chứng minh bất biến

Một bài toán cấu trúc dữ liệu thực tế hiếm khi bắt đầu bằng câu hỏi “dùng cây hay bảng băm?”. Nó thường bắt đầu bằng một yêu cầu sử dụng: cần tra cứu nhanh, giữ thứ tự gần đây nhất, giới hạn bộ nhớ, hỗ trợ cập nhật, hoặc trả lời truy vấn trong một giới hạn thời gian. Công việc của người thiết kế là chuyển yêu cầu đó thành các thao tác và ràng buộc có thể kiểm tra, chọn cấu trúc phù hợp, xác định cách biểu diễn, viết các bất biến rồi chứng minh rằng từng thao tác giữ được chúng.

Bài này kết nối toàn bộ quy trình đó. Ta sẽ phân tích yêu cầu, lập hợp đồng API, chọn cấu trúc dữ liệu, thiết kế representation, nêu invariant, cài đặt một LRU cache, lập luận tính đúng đắn và độ phức tạp, sau đó kiểm thử bằng mô hình tham chiếu. Các bài tập cuối bài yêu cầu áp dụng cùng quy trình cho scheduler, đồ thị, chỉ mục và các hệ thống nhỏ khác.

Bài thuộc chương **Kiểm chứng và thực hành** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **bài tập tổng hợp từ yêu cầu sử dụng đến cài đặt và chứng minh bất biến**, giúp nối quyết định thiết kế với tính đúng đắn có thể giải thích và kiểm tra.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chuyển mô tả sản phẩm thành thao tác, giới hạn và hợp đồng API.
2. Phân biệt yêu cầu chức năng, phi chức năng và invariant.
3. Chọn cấu trúc dữ liệu theo thao tác nóng, quy mô và thứ tự cần duy trì.
4. Thiết kế representation kết hợp nhiều cấu trúc khi một cấu trúc đơn lẻ không đủ.
5. Viết invariant cho trạng thái và các liên kết nội bộ.
6. Dùng lập luận trước/sau thao tác để chứng minh invariant được bảo toàn.
7. Phân tích thời gian và bộ nhớ theo từng thao tác.
8. Cài đặt một LRU cache bằng hash map và doubly linked list.
9. Đối chiếu implementation với mô hình tham chiếu đơn giản.
10. Thiết kế test cho trường hợp biên, chuỗi thao tác và lỗi.
11. Nhận diện trade-off giữa đơn giản, hiệu năng, bộ nhớ và khả năng mở rộng.
12. Áp dụng quy trình vào scheduler, graph index và các bài toán tổng hợp.

## 2. Quy trình giải một bài toán cấu trúc dữ liệu

Một quy trình hữu ích gồm tám bước:

```text
Yêu cầu sử dụng
      |
      v
Thao tác + ràng buộc + hợp đồng
      |
      v
Chọn ADT / cấu trúc
      |
      v
Thiết kế representation
      |
      v
Viết invariant
      |
      v
Cài đặt thao tác
      |
      v
Chứng minh + phân tích chi phí
      |
      v
Kiểm thử + đo workload + điều chỉnh
```

Không nên nhảy thẳng từ mô tả sang code. Nếu chưa xác định thao tác nào cần nhanh, cấu trúc được chọn có thể tối ưu sai thứ. Nếu chưa nêu invariant, code có thể chạy đúng ở ví dụ đơn giản nhưng hỏng sau chuỗi update/delete/resize.

## 3. Bước 1 — Chuyển yêu cầu thành thao tác

Đọc mô tả và liệt kê động từ mà hệ thống cần thực hiện. Ví dụ yêu cầu:

> Xây dựng cache giữ tối đa C mục. Khi cache đầy, mục ít được truy cập gần đây nhất bị loại. Tra cứu một mục phải nhanh.

Ta chuyển thành các thao tác:

| Thao tác | Ý nghĩa |
|---|---|
| get(key) | Trả giá trị nếu có; mục vừa truy cập trở thành gần đây nhất |
| put(key, value) | Thêm hoặc cập nhật; mục được ghi trở thành gần đây nhất |
| evict | Khi vượt capacity, loại mục ít được dùng gần đây nhất |
| size() | Trả số mục hiện tại |

Từ “gần đây nhất” là một yêu cầu về thứ tự. Từ “tra cứu nhanh” gợi ý lookup trung bình O(1). Từ “tối đa C mục” tạo invariant về capacity.

## 4. Bước 2 — Ghi rõ ràng buộc và giả định

Yêu cầu ban đầu thường thiếu chi tiết. Hãy liệt kê các câu hỏi cần chốt:

- Capacity có thể bằng 0 không? Có cho phép capacity âm không?
- Key có duy nhất không?
- Put một key đã tồn tại sẽ thay value và cập nhật recency hay tạo bản ghi mới?
- Get một key không tồn tại trả gì?
- Value có thể là None/null không?
- Capacity có thể thay đổi sau khi tạo cache không?
- Cache có cần thread-safe không?
- Recency được tính theo thao tác get thành công, put hay cả get thất bại?
- Khi nhiều thao tác xảy ra đồng thời, thứ tự nào được xem là hợp lệ?

Trong bài thực hành, ta chọn contract:

1. Capacity là số nguyên không âm và cố định sau khi khởi tạo.
2. Key là duy nhất; put key cũ sẽ ghi đè value.
3. Get thành công và put đều đưa key lên đầu danh sách recency.
4. Get thất bại không làm thay đổi trạng thái.
5. Nếu capacity bằng 0, put không lưu mục nào.
6. Cache không thread-safe; đồng bộ đa luồng là một phần mở rộng riêng.
7. Get trả cặp (found, value) để phân biệt key thiếu với key có value None.

Viết contract tránh việc test và implementation hiểu khác nhau.

## 5. Bước 3 — Xác định workload và mục tiêu chi phí

Không phải mọi thao tác đều quan trọng như nhau. Với LRU cache, mục tiêu thường là:

| Thao tác | Mục tiêu |
|---|---|
| get | O(1) trung bình |
| put/update | O(1) trung bình |
| evict một mục | O(1) |
| size | O(1) |
| Bộ nhớ | O(C) |

Nếu dùng một list thông thường, tìm key hoặc xóa mục ở giữa tốn O(C). Nếu dùng hash map để tra cứu nhưng không có cấu trúc thứ tự, tìm mục cũ nhất cũng tốn O(C). Vì vậy cần kết hợp hai cấu trúc.

## 6. Bước 4 — Chọn ADT và cấu trúc biểu diễn

Một hash map cung cấp liên kết key → node để tra cứu nhanh. Một doubly linked list giữ thứ tự recency:

- Đầu danh sách: mục vừa được truy cập/ghi gần đây nhất (MRU).
- Cuối danh sách: mục ít được dùng gần đây nhất (LRU).
- Mỗi node có prev và next nên có thể gỡ khỏi danh sách trong O(1).

Representation:

```text
Hash map:
key A ----+
key B ----+----> node
key C ----+

Doubly linked list:
MRU <-> node B <-> node A <-> node C <-> LRU

get(B):
MRU <-> node B <-> node A <-> node C <-> LRU
  (B vẫn ở đầu)

get(C):
MRU <-> node C <-> node B <-> node A <-> LRU
```

Hai cấu trúc lưu hai góc nhìn của cùng tập mục. Hash map hỗ trợ tìm node; linked list hỗ trợ cập nhật thứ tự và loại LRU.

## 7. Bước 5 — Viết invariant trước khi cài đặt

Invariant là mệnh đề phải đúng ở mọi trạng thái quan sát được của cấu trúc. Với LRU cache, ta cần:

1. Số node dữ liệu trong list bằng số entry trong map.
2. Mọi key trong map trỏ tới đúng một node trong list.
3. Mọi node dữ liệu trong list có đúng một entry tương ứng trong map.
4. Liên kết hai chiều nhất quán: nếu x.next=y thì y.prev=x; nếu x.prev=y thì y.next=x.
5. Sentinel head/tail luôn tồn tại; head.next và tail.prev trỏ tới biên hợp lệ.
6. Danh sách không có chu trình ngoài chu trình sentinel có chủ đích.
7. Số entry không vượt capacity.
8. Thứ tự list từ đầu tới cuối là MRU → LRU.

Invariant 1–3 bảo đảm map và list biểu diễn cùng tập key. Invariant 4–6 bảo đảm cấu trúc liên kết không hỏng. Invariant 7 giữ giới hạn dung lượng. Invariant 8 định nghĩa chính sách eviction.

## 8. Vì sao dùng sentinel node?

Nếu dùng null để biểu diễn đầu/cuối, insert/delete phải có nhiều nhánh cho:

- Danh sách rỗng.
- Chèn node đầu.
- Chèn node cuối.
- Xóa node duy nhất.
- Xóa node ở giữa.

Sentinel head và tail là hai node giả không chứa entry người dùng. Khi đó mọi node dữ liệu đều nằm giữa hai sentinel:

```text
head <-> first <-> ... <-> last <-> tail
```

Danh sách rỗng có:

```text
head.next = tail
tail.prev = head
```

Các thao tác chèn/gỡ node dùng cùng một quy tắc liên kết, giảm số trường hợp biên.

## 9. Bước 6 — Cài đặt các primitive của linked list

Trước khi viết get/put, tách hai thao tác nội bộ:

- unlink(node): gỡ node khỏi vị trí hiện tại.
- insert_after_head(node): đưa node thành MRU.

Pseudocode:

```text
UNLINK(x):
    x.prev.next = x.next
    x.next.prev = x.prev

INSERT_AFTER_HEAD(x):
    x.prev = head
    x.next = head.next
    head.next.prev = x
    head.next = x
```

Mỗi primitive chỉ cập nhật số lượng con trỏ cố định, nên O(1). Node phải đang thuộc list trước khi unlink; node mới phải chưa thuộc list trước khi insert.

## 10. Cài đặt LRU cache bằng Python

Code dưới đây dùng sentinel node và hash map. Các method nội bộ không gọi lại public API để tránh lặp thao tác cập nhật recency.

```python
class _Node:
    __slots__ = ("key", "value", "prev", "next")

    def __init__(self, key=None, value=None):
        self.key = key
        self.value = value
        self.prev = None
        self.next = None


class LRUCache:
    """LRU cache: O(1) average get/put, not thread-safe."""

    def __init__(self, capacity):
        if not isinstance(capacity, int) or isinstance(capacity, bool):
            raise TypeError("capacity must be an integer")
        if capacity < 0:
            raise ValueError("capacity must be non-negative")

        self.capacity = capacity
        self.nodes = {}
        self.head = _Node()  # sentinel MRU side
        self.tail = _Node()  # sentinel LRU side
        self.head.next = self.tail
        self.tail.prev = self.head

    def _unlink(self, node):
        node.prev.next = node.next
        node.next.prev = node.prev
        node.prev = None
        node.next = None

    def _insert_after_head(self, node):
        first = self.head.next
        node.prev = self.head
        node.next = first
        first.prev = node
        self.head.next = node

    def _mark_recent(self, node):
        self._unlink(node)
        self._insert_after_head(node)

    def get(self, key):
        node = self.nodes.get(key)
        if node is None:
            return False, None
        self._mark_recent(node)
        return True, node.value

    def put(self, key, value):
        if self.capacity == 0:
            return

        node = self.nodes.get(key)
        if node is not None:
            node.value = value
            self._mark_recent(node)
            return

        node = _Node(key, value)
        self.nodes[key] = node
        self._insert_after_head(node)

        if len(self.nodes) > self.capacity:
            lru = self.tail.prev
            self._unlink(lru)
            del self.nodes[lru.key]

    def size(self):
        return len(self.nodes)

    def keys_mru_to_lru(self):
        result = []
        node = self.head.next
        while node is not self.tail:
            result.append(node.key)
            node = node.next
        return result

    def check_invariants(self):
        assert self.head.prev is None
        assert self.tail.next is None
        assert self.head.next is not None
        assert self.tail.prev is not None

        seen = set()
        visited_nodes = set()
        node = self.head
        count = 0
        while node is not self.tail:
            assert id(node) not in visited_nodes
            visited_nodes.add(id(node))
            nxt = node.next
            assert nxt is not None
            assert nxt.prev is node
            if node is not self.head:
                assert node.key not in seen
                seen.add(node.key)
                assert self.nodes.get(node.key) is node
                count += 1
            node = nxt

        assert self.tail.prev.next is self.tail
        assert count == len(self.nodes)
        assert count <= self.capacity
        assert seen == set(self.nodes)
        return True
```

Get trả (False, None) nếu không có key và (True, value) nếu có. Nhờ đó value None vẫn là giá trị hợp lệ. Hàm keys_mru_to_lru là hàm quan sát phục vụ debug/test; không phải thao tác bắt buộc của API sản phẩm.

## 11. Chứng minh primitive unlink giữ invariant liên kết

Giả sử trước khi gọi unlink(x), x đang nằm giữa hai node p và q:

\[
p.next=x,\quad x.prev=p,\quad x.next=q,\quad q.prev=x.
\]

Primitive thực hiện:

\[
p.next\leftarrow q,\qquad q.prev\leftarrow p.
\]

Sau cập nhật, hai node còn lại nối trực tiếp với nhau:

\[
p.next=q,\qquad q.prev=p.
\]

Do đó, invariant hai chiều được giữ cho phần danh sách còn lại. x được tách ra bằng cách đặt prev/next thành None. Điều kiện tiền đề quan trọng là x đang thuộc list và p/q còn hợp lệ.

## 12. Chứng minh insert_after_head giữ invariant liên kết

Gọi f là node đầu tiên hiện tại, tức head.next=f. Khi chèn x:

\[
x.prev=head,\quad x.next=f,
\]

\[
f.prev=x,\quad head.next=x.
\]

Sau thao tác:

- head.next trỏ x và x.prev trỏ head.
- x.next trỏ f và f.prev trỏ x.
- Các liên kết phía sau f không đổi.

Vì vậy invariant liên kết hai chiều vẫn đúng. Nếu list rỗng thì f chính là tail; cùng công thức vẫn hoạt động mà không cần nhánh đặc biệt.

## 13. Chứng minh get giữ invariant và cập nhật recency

Xét hai trường hợp:

**Không tìm thấy key.** Map không thay đổi, list không thay đổi. Mọi invariant được giữ nguyên.

**Tìm thấy node x.** Map đã trỏ tới x. Ta unlink x rồi insert_after_head(x). Node x vẫn tồn tại duy nhất, không tạo hoặc xóa entry map. Tập node không đổi, số node không đổi và map vẫn trỏ đúng node. Các liên kết được hai primitive duy trì. x trở thành node đầu, nên recency được cập nhật đúng.

Do đó get giữ các invariant và có hiệu ứng đưa key được truy cập thành MRU.

## 14. Chứng minh put giữ invariant

Có ba trường hợp:

**Capacity bằng 0.** Put trả về mà không thay đổi map/list. Số entry vẫn bằng 0 và không vượt capacity.

**Key đã tồn tại.** Node cũ được tìm qua map. Cập nhật value không đổi tập node; đưa node lên đầu bằng hai primitive. Map vẫn trỏ tới node đó, do đó invariant được giữ.

**Key mới.** Tạo node, thêm map entry và chèn node vào đầu list. Hai biểu diễn cùng thêm một key. Nếu số entry vượt capacity, lấy tail.prev (node LRU), unlink node đó và xóa đúng key khỏi map. Sau eviction, map và list cùng mất một node; số entry trở lại capacity.

Vì mọi nhánh đều giữ các quan hệ map/list, capacity và recency, put bảo toàn invariant.

## 15. Tính đúng đắn của eviction

Invariant 8 quy định list đi từ MRU tới LRU. Do đó node ngay trước tail luôn là node LRU:

\[
LRU=tail.prev.
\]

Khi cache vượt capacity, xóa tail.prev loại đúng mục ít được sử dụng gần đây nhất. Nếu list rỗng thì không thể có overflow vì capacity không âm và node vừa chèn chỉ xảy ra khi capacity lớn hơn 0.

Điểm mấu chốt là mọi get thành công và put đều chuyển node lên đầu. Vì thế thứ tự trong list phản ánh thứ tự truy cập được contract định nghĩa.

## 16. Phân tích độ phức tạp LRU

Gọi C là capacity và n là số mục hiện có, với n≤C:

| Thao tác | Thành phần chi phí | Độ phức tạp |
|---|---|---|
| Map lookup | Hash table trung bình | O(1) trung bình |
| unlink(node) | Cập nhật số con trỏ cố định | O(1) |
| insert_after_head(node) | Cập nhật số con trỏ cố định | O(1) |
| get | Lookup + move-to-front | O(1) trung bình |
| put key cũ | Lookup + update + move | O(1) trung bình |
| put key mới | Lookup + insert + có thể evict | O(1) trung bình |
| size | Đọc số entry map | O(1) |
| keys_mru_to_lru | Duyệt toàn list | O(n) |

Bộ nhớ là O(C): mỗi key có một map entry và một node list; hai sentinel dùng O(1) bộ nhớ. Độ phức tạp hash map là trung bình; trường hợp hash collision cực đoan có thể làm lookup chậm hơn.

## 17. Mô hình tham chiếu cho LRU

Python OrderedDict có thể làm oracle độc lập:

- Đầu hoặc cuối được chọn làm MRU theo một quy ước cố định.
- Get thành công di chuyển key tới đầu MRU.
- Put key cũ cập nhật value và di chuyển key.
- Put key mới thêm key rồi loại key LRU nếu vượt capacity.

Trong ví dụ, ta dùng thứ tự từ LRU tới MRU trong OrderedDict:

```python
from collections import OrderedDict


class LRUModel:
    def __init__(self, capacity):
        self.capacity = capacity
        self.items = OrderedDict()  # LRU -> MRU

    def get(self, key):
        if key not in self.items:
            return False, None
        value = self.items.pop(key)
        self.items[key] = value
        return True, value

    def put(self, key, value):
        if self.capacity == 0:
            return
        if key in self.items:
            del self.items[key]
        self.items[key] = value
        if len(self.items) > self.capacity:
            self.items.popitem(last=False)

    def keys_mru_to_lru(self):
        return list(reversed(self.items.keys()))
```

Oracle có thể dùng cấu trúc thư viện khác với linked list thủ công. Mục tiêu là so hành vi, không yêu cầu hai bên có cùng representation.

## 18. Differential test cho LRU

Chạy cùng trace trên implementation và model. Sau mỗi thao tác, so kết quả, thứ tự MRU/LRU, size và invariant:

```python
def run_lru_trace(capacity, trace):
    actual = LRUCache(capacity)
    expected = LRUModel(capacity)

    for step, (operation, args) in enumerate(trace):
        if operation == "put":
            actual_result = actual.put(*args)
            expected_result = expected.put(*args)
        elif operation == "get":
            actual_result = actual.get(*args)
            expected_result = expected.get(*args)
        else:
            raise ValueError(f"unknown operation: {operation}")

        assert actual_result == expected_result, step
        assert actual.keys_mru_to_lru() == expected.keys_mru_to_lru(), step
        assert actual.size() == len(expected.items), step
        assert actual.check_invariants()


trace = [
    ("put", ("A", 1)),
    ("put", ("B", 2)),
    ("get", ("A",)),
    ("put", ("C", 3)),  # B bị loại vì LRU
    ("get", ("B",)),
    ("put", ("A", 10)),
    ("get", ("A",)),
]

run_lru_trace(capacity=2, trace=trace)
```

Một test tốt không chỉ kiểm tra value của get mà còn kiểm tra thứ tự recency và invariant sau mỗi bước. Nếu eviction sai nhưng chưa lookup key bị loại, chỉ so return value có thể không phát hiện lỗi.

## 19. Sinh trace ngẫu nhiên có seed

Sau trace thủ công, có thể sinh chuỗi dài hơn:

```python
import random


def make_lru_trace(seed, operation_count, key_count=8):
    rng = random.Random(seed)
    trace = []

    for _ in range(operation_count):
        key = f"k{rng.randrange(key_count)}"
        if rng.random() < 0.55:
            trace.append(("get", (key,)))
        else:
            value = rng.randrange(-100, 101)
            trace.append(("put", (key, value)))
    return trace


random_trace = make_lru_trace(
    seed=2026,
    operation_count=2_000,
)
run_lru_trace(capacity=5, trace=random_trace)
```

Khi test thất bại, ghi lại seed và trace. Dùng seed cố định giúp tái tạo lỗi. Có thể chạy nhiều seed trong CI, nhưng khi phát hiện lỗi phải chuyển trace thu nhỏ thành regression test cố định.

## 20. Các trường hợp biên của LRU

| Trường hợp | Điều cần xác minh |
|---|---|
| Capacity 0 | Put không lưu; get luôn miss |
| Capacity 1 | Put key mới loại key cũ |
| Get key thiếu | Không đổi thứ tự |
| Get key đang LRU | Key chuyển lên MRU |
| Put key đã có | Value cập nhật, không tạo node thứ hai |
| Put key mới khi đầy | Loại đúng LRU |
| Value là None | Get phân biệt found với missing |
| Key bằng nhau theo equality | Map nhận diện cùng key theo contract |
| Nhiều lần get cùng key | Thứ tự vẫn hợp lệ, không nhân bản node |
| Capacity âm | Khởi tạo báo ValueError |

Test cả các chuỗi thao tác. Ví dụ, put A, put B, get A, put C phải loại B; nếu bỏ thao tác get A, kết quả eviction sẽ khác.

## 21. Từ yêu cầu sang cấu trúc: bài toán scheduler

Yêu cầu:

> Một scheduler giữ công việc có độ ưu tiên. Mỗi lần lấy công việc, trả về công việc có priority nhỏ nhất; nếu bằng priority thì công việc được thêm trước chạy trước. Có thể hủy công việc theo ID.

Thao tác:

- schedule(id, priority, payload)
- cancel(id)
- pop_next()
- peek_next()
- size()

Phân tích:

- Heap hỗ trợ lấy priority nhỏ nhất O(log n).
- Map ID → entry hỗ trợ tìm/hủy theo ID trung bình O(1).
- Sequence number giải quyết tie-break ổn định.
- Nếu heap không hỗ trợ xóa tùy ý hiệu quả, dùng lazy deletion: đánh dấu entry bị hủy trong map/state và bỏ qua khi nó nổi lên đỉnh heap.

Representation:

```text
Min-heap entries:
(priority, sequence, job_id, payload)

Map:
job_id -> current entry / active marker

pop_next:
pop heap cho tới khi gặp entry còn active
```

Invariant quan trọng: mọi job active có đúng một entry hiện hành được nhận diện bởi map; heap property đúng theo tuple (priority, sequence); entry stale không được trả về cho caller.

## 22. Chứng minh scheduler đúng ở mức thiết kế

Với heap min theo tuple (priority, sequence):

1. Heap root là tuple nhỏ nhất trong các entry đang nằm trong heap.
2. Sequence tăng đơn điệu nên hai job cùng priority được xếp theo thứ tự thêm.
3. Map/state cho biết entry có còn active hay đã bị cancel/thay thế.
4. pop_next loại bỏ entry stale cho tới khi gặp entry active.
5. Entry active nhỏ nhất còn lại theo comparator chính là job cần chạy tiếp.

Khi schedule một ID đã tồn tại, contract phải quy định update hay từ chối. Nếu update bằng cách thêm entry mới, entry cũ phải được đánh dấu stale để không thể phát ra hai lần.

Đánh đổi của lazy deletion là heap có thể chứa entry stale. Cần compaction/rebuild khi tỷ lệ stale vượt ngưỡng để bộ nhớ không tăng vô hạn.

## 23. Từ yêu cầu sang cấu trúc: bài toán định tuyến đồ thị

Yêu cầu:

> Tìm số cạnh ít nhất từ đỉnh nguồn s tới các đỉnh khác trong đồ thị không trọng số; hỗ trợ thêm/xóa cạnh và truy vấn đường đi.

Chọn:

- Adjacency list để lưu neighbor.
- Queue FIFO cho BFS.
- Parent map/array để khôi phục đường đi.
- Visited set/array để không thăm lại đỉnh.

Invariant BFS:

- Mỗi đỉnh được đưa vào queue tối đa một lần.
- Khi đỉnh v được đánh dấu visited lần đầu, parent[v] là đỉnh trước nó trên một đường đi ngắn nhất.
- Queue chứa các đỉnh theo thứ tự không giảm của khoảng cách từ s.

BFS chạy O(V+E) trên adjacency list. Nếu đồ thị có trọng số không âm, BFS không còn phù hợp để tối ưu tổng trọng số; cân nhắc Dijkstra với min-heap.

## 24. Từ yêu cầu sang cấu trúc: chỉ mục sự kiện theo thời gian

Yêu cầu:

> Lưu sự kiện theo timestamp; cần tìm sự kiện trong khoảng [a,b), thêm sự kiện mới và thỉnh thoảng xóa theo ID.

Các lựa chọn:

- Append-only log + sorted index nếu ghi chủ yếu theo thời gian và xóa ít.
- B-tree/ordered map nếu cần range query và cập nhật linh hoạt.
- Hash map ID → record để xóa/tìm theo ID.
- Min-heap nếu chỉ cần lấy sự kiện cũ nhất tiếp theo.

Không có một cấu trúc đơn lẻ tối ưu mọi thao tác. Có thể kết hợp ordered index theo timestamp với hash map theo ID, nhưng phải duy trì invariant rằng hai chỉ mục biểu diễn cùng tập record đang sống.

## 25. Thiết kế invariant cho cấu trúc kết hợp

Khi một bài toán dùng nhiều cấu trúc, invariant cần mô tả quan hệ giữa chúng:

| Hệ thống | Invariant liên cấu trúc |
|---|---|
| LRU cache | Map và linked list chứa đúng cùng tập key/node |
| Scheduler | Map active và heap entry nhất quán; entry stale không được phát |
| Graph index | Mọi cạnh trong adjacency list có representation đối xứng nếu graph vô hướng |
| Event index | ID map và timestamp index cùng phản ánh tập record đang sống |
| Trie + map | Terminal node và metadata từ khóa phải tương ứng với key đã thêm |
| Heap + handle map | Handle trỏ đúng vị trí entry sau mọi swap |

Invariant càng rõ, việc thiết kế thứ tự cập nhật càng dễ. Với thao tác cập nhật hai cấu trúc, hãy xác định trạng thái trung gian có được quan sát hay không; nếu không, cần transaction/lock hoặc build-then-publish để tránh trạng thái nửa chừng.

## 26. Chứng minh một thao tác bằng ba phần

Một lập luận đúng đắn thường có ba phần:

1. **Tiền điều kiện:** invariant đúng trước thao tác và input thỏa contract.
2. **Bảo toàn:** từng bước cập nhật không phá invariant hoặc phục hồi invariant trước khi trả về.
3. **Hậu điều kiện:** kết quả trả về đúng yêu cầu và invariant vẫn đúng.

Ví dụ với BST insert:

- Tiền điều kiện: cây thỏa BST ordering invariant.
- Bảo toàn: đi trái khi key nhỏ hơn, phải khi lớn hơn; gắn node ở vị trí null phù hợp; không đổi các subtree khác.
- Hậu điều kiện: inorder vẫn tăng, key mới xuất hiện đúng một lần, mọi key cũ vẫn còn.

Nếu cây có metadata như subtree_size, cần chứng minh metadata được cập nhật trên toàn đường đi quay về root. Chứng minh ordering thôi chưa đủ.

## 27. Loop invariant cho thuật toán

Với vòng lặp, hãy phát biểu điều đúng trước mỗi vòng và chứng minh:

- **Khởi tạo:** invariant đúng trước lần lặp đầu.
- **Duy trì:** nếu đúng trước một lần lặp, vẫn đúng sau lần lặp đó.
- **Kết thúc:** khi điều kiện dừng, invariant cùng điều kiện dừng suy ra kết quả cần.

Ví dụ binary search tìm lower_bound:

```text
Invariant:
mọi index < left đều có a[index] < target
mọi index >= right đều có a[index] >= target

Vùng [left, right) còn phải tìm.

Khi left == right:
left là vị trí đầu tiên có a[index] >= target.
```

Loop invariant biến trực giác thuật toán thành lập luận có thể kiểm tra.

## 28. Phân tích độ phức tạp từ representation

Đừng chỉ ghi độ phức tạp của ADT. Hãy suy ra từ representation cụ thể:

| Representation | Lookup | Insert | Delete | Ghi chú |
|---|---:|---:|---:|---|
| Unsorted array | O(n) | O(1) amortized ở cuối | O(n) nếu cần tìm | Tốt khi thêm nhiều, tìm ít |
| Sorted array | O(log n) | O(n) | O(n) | Range scan tốt |
| Hash table | O(1) trung bình | O(1) trung bình | O(1) trung bình | Worst case phụ thuộc collision |
| Balanced BST | O(log n) | O(log n) | O(log n) | Giữ thứ tự |
| Binary heap | O(1) peek | O(log n) | O(log n) pop root | Không hỗ trợ lookup tùy key hiệu quả |
| Linked list | O(n) | O(1) nếu đã có node | O(1) nếu đã có node | Cache locality thường kém |

Nếu cần vừa lookup theo key vừa giữ thứ tự, có thể cần hai cấu trúc như LRU. Chi phí tổng không phải “hash map O(1)” mà là tổng các bước map + linked list và invariant liên quan.

## 29. Xử lý lỗi và tính nguyên tử ở cấp thao tác

Một thao tác có thể gồm nhiều cập nhật. Ví dụ LRU put key mới:

1. Tạo node.
2. Thêm vào map.
3. Chèn vào list.
4. Nếu vượt capacity, unlink LRU.
5. Xóa LRU khỏi map.

Nếu exception xảy ra giữa bước 2 và 3, map/list có thể lệch nhau. Với implementation thực tế, hãy cân nhắc:

- Thực hiện thao tác có thể fail trước khi thay đổi state.
- Chuẩn bị node/giá trị trước rồi mới commit.
- Dùng try/rollback nếu có bước có thể ném exception.
- Giữ invariant ở mọi điểm có thể quan sát nếu cấu trúc được chia sẻ.
- Nếu có lock, không để reader quan sát trạng thái trung gian.

Trong ví dụ Python nhỏ, ta giả định hash/equality của key không ném exception và không có callback reentrant. Nếu API nhận key tùy chỉnh có __hash__/__eq__ phức tạp, cần xác định exception guarantee rõ hơn.

## 30. Test theo yêu cầu, không theo chi tiết nội bộ

Một test tốt xác nhận hành vi công khai:

- LRU loại đúng key cũ nhất sau chuỗi get/put.
- Scheduler trả job priority thấp nhất, tie-break theo thứ tự thêm.
- BFS trả khoảng cách cạnh ít nhất.
- Event index trả đúng mọi record thuộc [a,b).

Test invariant có thể cần đọc representation nội bộ, nhưng test API nên tránh phụ thuộc tên field hoặc layout nếu đó không phải contract. Nhờ vậy có thể thay linked list bằng cấu trúc khác mà không phải viết lại toàn bộ test hành vi.

## 31. Differential testing và property testing

Kết hợp ba lớp:

1. **Example-based:** các ví dụ thủ công cho yêu cầu quan trọng.
2. **Differential:** cùng operation trace trên implementation và oracle.
3. **Property/invariant:** kiểm tra quan hệ luôn đúng sau mỗi thao tác.

Với LRU:

- Oracle là OrderedDict.
- Property: size≤capacity.
- Property: mọi key trong map xuất hiện đúng một lần trong list.
- Property: get hit đưa key lên MRU.
- Property: put khi đầy loại LRU.

Với scheduler:

- Oracle là list sort theo (priority, sequence).
- Property: pop không trả job đã cancel.
- Property: job cùng priority theo FIFO.

Với graph:

- Oracle có thể dùng adjacency set.
- Property: cạnh vô hướng u-v tồn tại hai chiều.
- Property: BFS distance của neighbor chưa visited mới là distance[u]+1.

## 32. Ví dụ kiểm thử property cho LRU

Có thể kiểm tra invariant và model sau mỗi thao tác:

```python
def test_lru_examples():
    trace = [
        ("put", ("A", 1)),
        ("put", ("B", 2)),
        ("get", ("A",)),
        ("put", ("C", 3)),
        ("get", ("B",)),
        ("get", ("A",)),
        ("put", ("A", None)),
        ("get", ("A",)),
    ]
    run_lru_trace(capacity=2, trace=trace)


def test_lru_capacity_edges():
    zero = LRUCache(0)
    zero.put("x", 1)
    assert zero.get("x") == (False, None)
    assert zero.size() == 0
    assert zero.check_invariants()

    one = LRUCache(1)
    one.put("a", 1)
    one.put("b", 2)
    assert one.get("a") == (False, None)
    assert one.get("b") == (True, 2)
    assert one.check_invariants()
```

Test value None xác minh cặp found/value phân biệt key tồn tại với key vắng mặt. Test capacity 0 và 1 kiểm tra biên dễ bị bỏ sót.

## 33. Chọn điểm đơn giản hóa có chủ đích

Trong bài tập tổng hợp, có thể giới hạn phạm vi để tập trung vào invariant:

- Chưa cần thread-safe nếu đề không yêu cầu concurrency.
- Chưa cần persistence nếu không yêu cầu lưu qua restart.
- Chưa cần resize động nếu capacity cố định.
- Chưa cần generic comparator nếu khóa là số nguyên.
- Chưa cần distributed consistency nếu dữ liệu nằm trong một process.

Nhưng phải ghi giả định thành contract. Đơn giản hóa có chủ đích giúp bài giải vừa đủ; giả định ngầm có thể làm lời giải sai khi yêu cầu thay đổi.

## 34. Bài tập tổng hợp A — LRU cache

**Đề bài:** Xây cache capacity C, hỗ trợ get/put trung bình O(1), loại key ít được truy cập gần đây nhất. Value có thể là None.

Yêu cầu nộp:

1. Liệt kê contract cho capacity, get miss, put key trùng và recency.
2. Chọn hash map + doubly linked list; giải thích vai trò từng cấu trúc.
3. Viết ít nhất sáu invariant bao phủ map, list, liên kết và capacity.
4. Cài đặt get, put, unlink và move-to-front.
5. Chứng minh get và put bảo toàn invariant.
6. Phân tích average/worst-case lookup và bộ nhớ.
7. Viết differential test với OrderedDict.
8. Test capacity 0/1, key trùng, value None và chuỗi eviction.

**Gợi ý:** Dùng sentinel head/tail để giảm nhánh biên. Không dùng list Python để xóa một key tùy ý vì thao tác đó O(n).

## 35. Bài tập tổng hợp B — Scheduler có hủy công việc

**Đề bài:** Scheduler trả công việc có priority thấp nhất trước; nếu priority bằng nhau, công việc được thêm trước chạy trước. Cho phép hủy bằng job ID và cập nhật priority.

Yêu cầu nộp:

1. Định nghĩa contract khi schedule ID đã tồn tại.
2. Chọn min-heap, sequence number và map ID → trạng thái.
3. Viết invariant heap property và tính duy nhất của job active.
4. Chọn eager deletion hoặc lazy deletion; nêu trade-off.
5. Chứng minh pop_next không trả job stale/cancelled.
6. Phân tích O(log n) schedule/pop và O(1) trung bình lookup ID.
7. Thiết kế oracle bằng list sort theo (priority, sequence).
8. Test priority trùng, cancel lặp, update priority và heap chỉ còn stale entry.

**Gợi ý:** Với lazy deletion, map/state xác định entry hiện hành. Khi pop heap, bỏ qua entry không còn active. Định kỳ rebuild nếu heap chứa quá nhiều entry stale.

## 36. Bài tập tổng hợp C — Đường đi ngắn nhất trong đồ thị

**Đề bài:** Cho graph có trọng số không âm, hỗ trợ tìm đường đi chi phí thấp nhất từ nguồn s tới đích t.

Yêu cầu nộp:

1. Xác định graph directed hay undirected, có self-loop/parallel edge không.
2. Chọn adjacency list và min-heap.
3. Viết invariant về distance và trạng thái vertex đã xử lý.
4. Mô tả relaxation và điều kiện cập nhật parent.
5. Chứng minh khi pop vertex có distance nhỏ nhất hợp lệ, distance của nó đã tối ưu dưới điều kiện trọng số không âm.
6. Phân tích O((V+E) log V) với binary heap và adjacency list (bỏ qua chi tiết duplicate heap entry trong cận phổ biến).
7. Oracle cho graph nhỏ có thể dùng Bellman–Ford hoặc Floyd–Warshall.
8. Test cạnh trọng số 0, nhiều đường bằng nhau, vertex không tới được và parallel edge.

**Gợi ý:** BFS chỉ tối ưu số cạnh trong graph không trọng số. Với trọng số không âm, dùng Dijkstra; với trọng số âm, cần thuật toán khác và kiểm tra negative cycle.

## 37. Bài tập tổng hợp D — Chỉ mục sự kiện theo timestamp

**Đề bài:** Hệ thống lưu event có ID duy nhất và timestamp. Cần lookup theo ID, range query theo timestamp và xóa event.

Yêu cầu nộp:

1. Liệt kê thao tác và workload dự kiến.
2. Chọn hash map ID → record và ordered index timestamp → IDs.
3. Viết invariant hai index cùng phản ánh tập event đang sống.
4. Quy định cách xử lý nhiều event cùng timestamp.
5. Chứng minh insert/delete cập nhật đồng bộ cả hai index.
6. Phân tích O(1) trung bình cho ID lookup và O(log n+k) cho range query với ordered tree.
7. Thiết kế oracle bằng dict + sorted list.
8. Test timestamp trùng, delete ID thiếu, range rỗng và cập nhật timestamp.

**Gợi ý:** Nếu timestamp thay đổi, phải xóa entry cũ khỏi ordered index trước khi thêm entry mới. Một update nửa chừng có thể khiến hai index không còn nhất quán.

## 38. Bài tập tổng hợp E — Bộ đếm theo cửa sổ thời gian

**Đề bài:** Theo dõi số sự kiện trong 60 giây gần nhất. Sự kiện đến theo thứ tự thời gian không giảm. Cần thêm event và truy vấn count trong O(1) amortized.

Yêu cầu nộp:

1. Xác định timestamp có thể trùng không và xử lý clock monotonic.
2. Chọn deque lưu timestamp hoặc bucketed ring buffer.
3. Viết invariant mọi timestamp còn lưu nằm trong cửa sổ hợp lệ.
4. Mỗi lần add/query, loại timestamp đã quá hạn khỏi đầu deque.
5. Chứng minh mỗi event được thêm một lần và loại tối đa một lần.
6. Phân tích O(1) amortized mỗi thao tác và O(m) bộ nhớ với m event còn trong cửa sổ.
7. Test timestamp trùng, bước nhảy thời gian lớn và truy vấn không có event.

**Gợi ý:** Nếu event có thể đến sai thứ tự, deque đơn giản cần thay đổi thiết kế hoặc phải reorder theo timestamp.

## 39. Bài tập tổng hợp F — Autocomplete bằng Trie

**Đề bài:** Lưu tập từ và trả về các từ có prefix p. Hỗ trợ insert và delete.

Yêu cầu nộp:

1. Xác định alphabet, phân biệt hoa/thường và Unicode normalization.
2. Chọn trie với map ký tự → child.
3. Viết invariant: đường từ root tới terminal node biểu diễn đúng một từ đã lưu.
4. Insert đánh dấu terminal; delete bỏ terminal rồi prune node không còn child/terminal.
5. Chứng minh delete không xóa prefix vẫn thuộc từ khác.
6. Phân tích lookup O(|p|), enumeration O(|p|+output traversal).
7. Oracle bằng set các từ.
8. Test từ là prefix của từ khác, duplicate insert, empty string và Unicode.

**Gợi ý:** Không xóa node chỉ vì nó là terminal của từ vừa xóa; node có thể vẫn là prefix của từ khác.

## 40. Mẫu trình bày lời giải hoàn chỉnh

Với mỗi bài tập, trình bày theo mẫu:

1. **Yêu cầu:** viết lại bài toán bằng câu ngắn và thao tác.
2. **Contract:** input/output, lỗi, duplicate, thứ tự và giả định.
3. **Workload:** thao tác nào thường xuyên, kích thước dữ liệu và giới hạn.
4. **Lựa chọn:** ADT/cấu trúc được chọn và vì sao phương án khác kém phù hợp.
5. **Representation:** field/node/index và quan hệ giữa chúng.
6. **Invariant:** liệt kê các mệnh đề phải đúng trước/sau thao tác.
7. **Algorithm:** pseudocode hoặc code cho từng thao tác.
8. **Correctness:** tiền điều kiện, bảo toàn invariant, hậu điều kiện.
9. **Complexity:** thời gian và bộ nhớ theo biến rõ ràng.
10. **Tests:** ví dụ, boundary, differential, randomized và regression.
11. **Trade-offs:** điểm yếu và khi nào cần đổi thiết kế.

## 41. Những lỗi thường gặp khi giải bài tổng hợp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chọn cấu trúc trước khi liệt kê thao tác | Tối ưu sai workload | Viết operation table trước |
| Bỏ qua contract của duplicate/null/error | API mơ hồ và test sai | Chốt semantics trước code |
| Chỉ dùng một cấu trúc cho mọi thao tác | Một thao tác quan trọng có thể O(n) | Kết hợp index/structure khi cần |
| Không viết invariant | Khó phát hiện trạng thái hỏng | Liệt kê invariant trước implementation |
| Chỉ chứng minh happy path | Lỗi ở empty/full/delete không được xét | Chia trường hợp theo contract |
| Chỉ chứng minh ordering | Metadata/secondary index có thể sai | Chứng minh mọi invariant |
| Quên trạng thái trung gian | Reader có thể thấy cấu trúc nửa cập nhật | Transaction, lock hoặc publish nguyên tử |
| Ghi O(1) mà không nói average/worst | Che giấu collision hoặc resize | Nêu giả định và amortized cost |
| Test chỉ một thao tác | Bỏ sót lỗi tương tác | Dùng operation trace |
| Oracle dùng cùng thuật toán | Hai bên cùng sai | Chọn mô hình độc lập |
| Không kiểm tra bộ nhớ | Snapshot/stale entry tăng vô hạn | Nêu retention và cleanup policy |
| Không nêu giới hạn | Người dùng áp dụng sai workload | Ghi rõ khi nào cấu trúc không phù hợp |

## 42. Checklist trước khi nộp lời giải

Hãy xác nhận:

1. **Requirement:** đã chuyển mô tả thành thao tác cụ thể?
2. **Constraints:** đã nêu quy mô, latency, memory và concurrency?
3. **Contract:** đã xác định duplicate, null, error và ordering?
4. **ADT:** cấu trúc được chọn có đáp ứng các thao tác nóng?
5. **Representation:** mọi field/node/index có vai trò rõ?
6. **Invariant:** đã bao phủ trạng thái và quan hệ liên cấu trúc?
7. **Initialization:** trạng thái rỗng có thỏa invariant?
8. **Mutation:** mỗi thao tác giữ invariant?
9. **Failure:** thao tác lỗi có để lại state hợp lệ?
10. **Correctness:** có lập luận tiền điều kiện/bảo toàn/hậu điều kiện?
11. **Complexity:** đã phân biệt average, worst-case và amortized?
12. **Space:** đã tính node, index, metadata và snapshot?
13. **Examples:** có trace đại diện cho yêu cầu?
14. **Boundary:** có empty, singleton, full, duplicate và missing?
15. **Oracle:** có mô hình tham chiếu độc lập?
16. **Random:** có seed và khả năng tái lập?
17. **Regression:** lỗi đã tìm được có test cố định?
18. **Trade-off:** đã nêu khi nào nên chọn cấu trúc khác?

## 43. Tổng kết

**Giải một bài toán cấu trúc dữ liệu tốt là đi từ yêu cầu sử dụng tới contract, representation, invariant, implementation, chứng minh và kiểm thử.** Yêu cầu quyết định các thao tác; workload quyết định chi phí cần tối ưu; representation quyết định các invariant; invariant định hướng cách cài đặt và lập luận đúng đắn.

LRU cache cho thấy vì sao cần kết hợp hash map với doubly linked list: một cấu trúc tìm node, cấu trúc còn lại giữ recency. Scheduler kết hợp heap với map và sequence number; graph routing kết hợp adjacency list, queue hoặc heap và parent map; event index kết hợp hash map với ordered index. Mỗi lần kết hợp đều tạo invariant liên cấu trúc cần được giữ sau mọi thao tác.

Hãy trình bày lời giải bằng contract rõ ràng, invariant cụ thể, chứng minh từng thao tác và test theo trace. **Khi có thể giải thích vì sao trạng thái luôn hợp lệ và đối chiếu được hành vi với oracle, thiết kế đã tiến từ code chạy được tới một cấu trúc có cơ sở tin cậy.**
