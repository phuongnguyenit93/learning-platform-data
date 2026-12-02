# Kết hợp heap với bảng vị trí để cập nhật ưu tiên

Một **priority queue có chỉ mục** (*indexed priority queue*) kết hợp heap với bảng ánh xạ từ khóa phần tử sang vị trí của nó trong heap. Heap giúp lấy phần tử có ưu tiên cao nhất (hoặc thấp nhất) nhanh; bảng vị trí giúp tìm một phần tử bất kỳ theo khóa mà không phải quét toàn bộ heap. Khi ưu tiên của một phần tử thay đổi, ta tìm được nó trong thời gian kỳ vọng O(1), rồi khôi phục thứ tự heap trong O(log n).

Một binary heap thông thường chỉ bảo đảm phần tử nhỏ nhất nằm ở gốc. Nó không sắp xếp toàn bộ phần tử, vì vậy tìm một phần tử theo ID thường cần O(n). Nếu ứng dụng cần thao tác “giảm ưu tiên của tác vụ 42” hoặc “xóa đỉnh đồ thị v khỏi hàng đợi”, ta cần thêm một cấu trúc chỉ mục.

Bảng vị trí lưu `position[key] = index`. Mỗi lần hai phần tử đổi chỗ trong heap, ta cập nhật cả hai vị trí tương ứng. Hai cấu trúc cùng duy trì một trạng thái logic: heap quản lý thứ tự ưu tiên, còn bảng vị trí quản lý nơi lưu mỗi khóa.

Bài thuộc chương **Lựa chọn và thiết kế** của học phần cấu trúc dữ liệu. Ta sẽ xây dựng indexed min-priority queue, xác định các bất biến giữa heap và bảng vị trí, cài đặt insert/extract/change-priority/remove, phân tích chi phí và áp dụng vào Dijkstra, Prim cùng các bộ lập lịch tác vụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao binary heap đơn lẻ khó cập nhật ưu tiên theo khóa.
- Mô tả indexed priority queue và vai trò của bảng `key → index`.
- Nêu hai bất biến: heap-order và tính nhất quán của bảng vị trí.
- Cài đặt thao tác swap sao cho heap và map luôn đồng bộ.
- Thực hiện insert, peek, extract-min, change-priority và remove theo khóa.
- Phân biệt decrease-key với increase-key và chọn hướng sift phù hợp.
- Xây heap từ một tập phần tử bằng bottom-up heapify.
- Phân tích thời gian kỳ vọng và bộ nhớ của từng thao tác.
- Áp dụng indexed priority queue vào Dijkstra, Prim và lập lịch.
- Nhận biết khi nào nên dùng lazy duplicate heap, balanced tree hoặc indexed heap.

## 1. Bài toán: thay đổi ưu tiên của một phần tử đang chờ

Giả sử bộ lập lịch có các tác vụ:

| ID tác vụ | Ưu tiên | Ý nghĩa |
|---|---:|---|
| compile | 8 | Biên dịch |
| backup | 5 | Sao lưu |
| email | 9 | Gửi thư |
| alert | 3 | Cảnh báo |

Ta dùng min-heap, nghĩa là số ưu tiên nhỏ hơn được xử lý trước. Phần tử có ưu tiên 3 là `alert`.

Sau khi một tác vụ đang chờ, hệ thống có thể nhận thông tin mới: `email` cần được xử lý khẩn cấp, ưu tiên đổi từ 9 thành 2. Ta muốn cập nhật phần tử đó mà không phải xóa toàn bộ heap rồi xây lại.

Với binary heap chỉ có mảng:

- Phần tử nhỏ nhất ở index 0.
- Heap không bảo đảm phần tử có ID cụ thể nằm ở vị trí nào.
- Tìm `email` cần quét tối đa n phần tử: O(n).
- Sau khi tìm thấy, cập nhật ưu tiên và sift có thể tốn O(log n).

Phần tìm kiếm O(n) là nút thắt. Indexed priority queue bổ sung map để tìm index theo ID trong thời gian kỳ vọng O(1).

## 2. Binary heap nhắc lại

Binary heap là cây nhị phân hoàn chỉnh được lưu trong mảng. Với index i:

- Cha: \(\lfloor(i-1)/2\rfloor\), nếu i>0.
- Con trái: \(2i+1\).
- Con phải: \(2i+2\).

Trong **min-heap**, mỗi node không lớn hơn các con của nó:

\[
priority(parent)\le priority(child).
\]

Vì cây hoàn chỉnh có chiều cao O(log n), thao tác sift-up hoặc sift-down đi qua tối đa O(log n) mức.

Heap chỉ duy trì quan hệ cục bộ giữa cha và con. Ví dụ, phần tử ở index 1 có thể lớn hơn phần tử ở index 2; heap không phải mảng đã sắp xếp. Do đó không thể dùng binary search để tìm một khóa tùy ý.

### Sift-up

Sau khi chèn một phần tử ở cuối mảng, so sánh nó với cha. Nếu nó có ưu tiên nhỏ hơn cha, đổi chỗ và tiếp tục đi lên cho đến khi heap-order được khôi phục.

### Sift-down

Sau khi thay root bằng phần tử cuối hoặc thay một node bằng phần tử khác, so sánh với các con. Đổi chỗ với con có ưu tiên nhỏ hơn nếu con đó nhỏ hơn node hiện tại; tiếp tục đi xuống.

## 3. Thêm bảng vị trí: indexed min-priority queue

Ta lưu hai cấu trúc:

1. `heap`: mảng các entry theo thứ tự heap.
2. `position`: hash map ánh xạ khóa duy nhất sang index trong `heap`.

Một entry có thể gồm:

\[
(priority,\ insertionOrder,\ key).
\]

- `priority`: giá trị dùng để sắp thứ tự.
- `insertionOrder`: số thứ tự thêm vào, giúp xử lý hòa ưu tiên ổn định.
- `key`: ID duy nhất của phần tử.

Bảng vị trí chỉ cần lưu `key → index`. Khi cần lấy ưu tiên hiện tại, tra index rồi đọc entry ở heap.

Ví dụ:

~~~text
heap:
index      0             1             2             3
        (3,alert)    (5,backup)    (9,email)    (8,compile)

position:
alert   -> 0
backup  -> 1
email   -> 2
compile -> 3
~~~

Trong hình này, thứ tự trong heap thỏa min-heap: 3 ở root, 5 và 9 ở tầng kế, 8 là con của 5. Map cho phép tìm `email` tại index 2 ngay lập tức theo chi phí kỳ vọng.

## 4. Hai bất biến phải được duy trì

Indexed priority queue đúng khi cả heap lẫn map cùng nhất quán.

### Bất biến 1: heap-order

Với mọi index i>0:

\[
heap[parent(i)]\preceq heap[i],
\]

trong đó thứ tự so sánh xét `priority` trước, rồi `insertionOrder` để phá hòa.

### Bất biến 2: position là ánh xạ ngược của heap

Với mọi index i:

\[
position[heap[i].key]=i.
\]

Đồng thời:

- Mỗi key xuất hiện đúng một lần trong heap.
- Mỗi key trong map tương ứng với một entry trong heap.
- `len(position) == len(heap)`.
- Không có index map nào nằm ngoài khoảng `0..len(heap)-1`.

Nếu heap đổi chỗ hai entry mà map không đổi theo, thao tác cập nhật theo key sau đó sẽ chạm nhầm phần tử. Vì vậy mọi swap phải đi qua một hàm duy nhất có trách nhiệm cập nhật map.

### Vì sao cần khóa duy nhất?

Map `key → index` chỉ xác định một vị trí. Nếu cho phép hai entry cùng key, map không thể biểu diễn cả hai. Nếu ứng dụng cần nhiều tác vụ cùng một loại, hãy dùng task ID riêng cho từng tác vụ.

Khóa cũng phải hashable và giữ nguyên quy tắc equality/hash trong suốt thời gian nằm trong queue. Không thay đổi field ảnh hưởng đến hash của một object đang được dùng làm key.

## 5. Hàm swap là điểm đồng bộ quan trọng nhất

Khi hai entry ở index i và j đổi chỗ:

1. Đổi `heap[i]` và `heap[j]`.
2. Ghi `position[heap[i].key] = i`.
3. Ghi `position[heap[j].key] = j`.

Pseudocode:

~~~text
swap(i, j):
    heap[i], heap[j] = heap[j], heap[i]
    position[heap[i].key] = i
    position[heap[j].key] = j
~~~

Mọi thao tác sift-up và sift-down đều phải dùng swap này. Nếu một đoạn code tự đổi chỗ trực tiếp trong mảng, bảng vị trí sẽ trở nên lỗi thời.

Khi i=j, hàm có thể trả về ngay. Điều này không ảnh hưởng đến tính đúng đắn.

## 6. Các thao tác cơ bản

### Insert

Để thêm `(key, priority)`:

1. Kiểm tra key chưa tồn tại.
2. Thêm entry vào cuối heap.
3. Ghi index cuối vào map.
4. Sift-up từ index mới.

Chi phí tìm key trùng trong map là O(1) kỳ vọng; sift-up là O(log n). Tổng là O(log n).

### Peek-min

Trả entry ở `heap[0]`, không xóa. Nếu heap rỗng, báo lỗi hoặc trả kết quả rỗng theo API. Thời gian O(1).

### Extract-min

1. Lưu entry ở root.
2. Đổi root với entry cuối.
3. Xóa entry cuối khỏi heap và xóa key của nó khỏi map.
4. Nếu heap còn phần tử, sift-down từ root.
5. Trả entry vừa lấy ra.

Thời gian O(log n), cộng thao tác hash map kỳ vọng O(1).

### Change-priority

Với key đã tồn tại:

1. Tìm index bằng `position[key]`.
2. Lưu ưu tiên cũ.
3. Thay ưu tiên trong entry, giữ nguyên key và insertionOrder.
4. Nếu ưu tiên mới nhỏ hơn, sift-up.
5. Nếu ưu tiên mới lớn hơn, sift-down.
6. Nếu không đổi, không cần sift.

Một node trong heap chỉ có thể vi phạm heap-order với cha hoặc các con của nó. Đi lên sửa quan hệ với cha hoặc đi xuống sửa quan hệ với con là đủ; không cần xây lại toàn heap.

### Decrease-key và increase-key

- `decrease_priority(key, p)`: yêu cầu p nhỏ hơn ưu tiên hiện tại; chỉ cần sift-up trong min-heap.
- `increase_priority(key, p)`: yêu cầu p lớn hơn ưu tiên hiện tại; chỉ cần sift-down.
- `change_priority`: chấp nhận cả hai chiều và chọn hướng phù hợp.

Không được gọi decrease-key với giá trị lớn hơn cũ rồi vẫn chỉ sift-up; điều đó có thể phá heap-order với các con.

## 7. Xóa một phần tử theo key

Xóa một phần tử bất kỳ là thao tác khó nếu chỉ có heap vì phải tìm vị trí trước. Với bảng vị trí:

1. Tra index i từ `position[key]`.
2. Lưu entry cần xóa.
3. Lấy entry cuối và bỏ nó khỏi cuối heap.
4. Xóa key khỏi map.
5. Nếu i vẫn còn trong heap, đặt entry cuối vào i và cập nhật map của nó.
6. Nếu entry thay thế nhỏ hơn cha, sift-up; nếu không, sift-down.
7. Trả entry bị xóa.

Tại sao phải chọn hướng? Entry cuối có thể nhỏ hơn cha của vị trí i, hoặc lớn hơn một trong hai con. Chỉ kiểm tra hướng vi phạm là đủ.

Thời gian là O(log n). Map giúp tìm index trong O(1) kỳ vọng, còn sửa heap tốn O(log n).

## 8. Cài đặt Python hoàn chỉnh

Ví dụ dưới đây xây dựng **indexed min-priority queue** với key duy nhất, ưu tiên có thứ tự so sánh nhất quán và tie-break ổn định theo thứ tự chèn. Các entry được lưu thành tuple `(priority, order, key)`; key không cần so sánh với key khác.

~~~python
class IndexedMinPriorityQueue:
    """Min-priority queue with O(1) expected key-to-index lookup."""

    def __init__(self, items=()):
        self.heap = []
        self.position = {}
        self._next_order = 0

        # Build the array and reverse index.
        for key, priority in items:
            if key in self.position:
                raise ValueError(f"duplicate key: {key!r}")
            index = len(self.heap)
            self.heap.append((priority, self._next_order, key))
            self.position[key] = index
            self._next_order += 1

        # Floyd bottom-up heap construction: O(n).
        for index in range(len(self.heap) // 2 - 1, -1, -1):
            self._sift_down(index)

    def __len__(self):
        return len(self.heap)

    def __contains__(self, key):
        return key in self.position

    @staticmethod
    def _less_entry(a, b):
        # Priorities must define a consistent strict ordering.
        if a[0] < b[0]:
            return True
        if b[0] < a[0]:
            return False
        return a[1] < b[1]

    def _swap(self, i, j):
        if i == j:
            return

        self.heap[i], self.heap[j] = self.heap[j], self.heap[i]
        self.position[self.heap[i][2]] = i
        self.position[self.heap[j][2]] = j

    def _sift_up(self, index):
        while index > 0:
            parent = (index - 1) // 2
            if not self._less_entry(self.heap[index], self.heap[parent]):
                break
            self._swap(index, parent)
            index = parent
        return index

    def _sift_down(self, index):
        size = len(self.heap)

        while True:
            left = 2 * index + 1
            right = left + 1
            smallest = index

            if left < size and self._less_entry(
                self.heap[left], self.heap[smallest]
            ):
                smallest = left

            if right < size and self._less_entry(
                self.heap[right], self.heap[smallest]
            ):
                smallest = right

            if smallest == index:
                break

            self._swap(index, smallest)
            index = smallest

        return index

    def peek_min(self):
        if not self.heap:
            raise IndexError("peek from an empty priority queue")
        priority, _, key = self.heap[0]
        return key, priority

    def push(self, key, priority):
        if key in self.position:
            raise ValueError(f"duplicate key: {key!r}")

        index = len(self.heap)
        entry = (priority, self._next_order, key)
        self._next_order += 1

        self.heap.append(entry)
        self.position[key] = index
        self._sift_up(index)

    def _remove_at(self, index):
        removed = self.heap[index]
        last = self.heap.pop()
        del self.position[removed[2]]

        if index < len(self.heap):
            self.heap[index] = last
            self.position[last[2]] = index

            if index > 0:
                parent = (index - 1) // 2
            else:
                parent = None

            if parent is not None and self._less_entry(
                self.heap[index], self.heap[parent]
            ):
                self._sift_up(index)
            else:
                self._sift_down(index)

        return removed

    def pop_min(self):
        if not self.heap:
            raise IndexError("pop from an empty priority queue")

        priority, _, key = self._remove_at(0)
        return key, priority

    def priority_of(self, key):
        if key not in self.position:
            raise KeyError(key)
        index = self.position[key]
        return self.heap[index][0]

    def change_priority(self, key, new_priority):
        if key not in self.position:
            raise KeyError(key)

        index = self.position[key]
        old_entry = self.heap[index]
        new_entry = (new_priority, old_entry[1], key)
        self.heap[index] = new_entry

        if self._less_entry(new_entry, old_entry):
            self._sift_up(index)
        elif self._less_entry(old_entry, new_entry):
            self._sift_down(index)

        return old_entry[0]

    def decrease_priority(self, key, new_priority):
        old_priority = self.priority_of(key)
        if not new_priority < old_priority:
            raise ValueError("new priority must be strictly smaller")
        return self.change_priority(key, new_priority)

    def increase_priority(self, key, new_priority):
        old_priority = self.priority_of(key)
        if not old_priority < new_priority:
            raise ValueError("new priority must be strictly larger")
        return self.change_priority(key, new_priority)

    def remove(self, key):
        if key not in self.position:
            raise KeyError(key)

        index = self.position[key]
        priority, _, removed_key = self._remove_at(index)
        return removed_key, priority


queue = IndexedMinPriorityQueue([
    ("compile", 8),
    ("backup", 5),
    ("email", 9),
    ("alert", 3),
])

assert queue.peek_min() == ("alert", 3)
assert queue.priority_of("email") == 9

queue.decrease_priority("email", 2)
assert queue.peek_min() == ("email", 2)
assert queue.pop_min() == ("email", 2)

queue.increase_priority("compile", 10)
assert queue.priority_of("compile") == 10

assert queue.remove("backup") == ("backup", 5)
assert "backup" not in queue
assert queue.pop_min() == ("alert", 3)
assert queue.pop_min() == ("compile", 10)
assert len(queue) == 0
~~~

### Đọc code theo bất biến

- `position` được tạo đồng thời với heap và luôn ánh xạ key về index hiện tại.
- `_swap` là nơi duy nhất đổi chỗ hai entry; nó cập nhật map ngay sau khi đổi mảng.
- `_sift_up` và `_sift_down` chỉ dùng `_swap`.
- `_remove_at` xóa map của phần tử bị loại, rồi cập nhật index cho entry cuối nếu entry đó được chuyển vào chỗ trống.
- `change_priority` giữ insertionOrder nên thay đổi ưu tiên không làm mất thứ tự FIFO khi hai ưu tiên bằng nhau.
- `__init__` dùng bottom-up heapify; không cần gọi push n lần.

Trong Python, key phải hashable. Priority phải có phép so sánh tạo ra thứ tự nhất quán; không dùng NaN vì NaN không có quan hệ thứ tự thông thường. Ví dụ dùng số nguyên nên đáp ứng điều kiện này.

## 9. Minh họa cập nhật từng bước

Ban đầu, heap và map có thể là:

~~~text
heap:
0: alert(3)
1: backup(5)
2: email(9)
3: compile(8)

position:
alert=0, backup=1, email=2, compile=3
~~~

Cập nhật `email` từ 9 xuống 2:

1. Tra `position[email]`, nhận index 2.
2. Đổi entry tại index 2 thành `email(2)`.
3. Cha của index 2 là index 0, chứa `alert(3)`.
4. Vì 2<3, swap index 2 với index 0.
5. Hàm swap cập nhật map: `email=0`, `alert=2`.

Kết quả:

~~~text
heap:
0: email(2)
1: backup(5)
2: alert(3)
3: compile(8)

position:
email=0, backup=1, alert=2, compile=3
~~~

Chỉ một lần sift-up là đủ. Nếu thay đổi ưu tiên theo hướng tăng, phần tử có thể cần sift-down qua một hoặc nhiều tầng.

### Trường hợp xóa node ở giữa

Ví dụ độc lập này minh họa trường hợp phải sift-down. Giả sử heap hợp lệ có dạng:

~~~text
index:   0      1       2       3       4       5       6
entry:  root1  alpha3  gamma2  delta4  eps5    zeta6   beta7
~~~

Xóa `alpha` ở index 1:

1. Lấy entry cuối `beta(7)` đặt vào index 1, rồi xóa index 6.
2. Cập nhật `position[beta]=1` và xóa `position[alpha]`.
3. Hai con của index 1 là index 3 (`delta(4)`) và index 4 (`eps(5)`).
4. Vì `beta(7)` lớn hơn con nhỏ hơn `delta(4)`, swap index 1 với index 3.
5. Hàm swap cập nhật `position[beta]=3` và `position[delta]=1`.

Heap mới có root1, gamma2, delta4, beta7, eps5, zeta6; heap-order được khôi phục và map vẫn trỏ đúng vị trí.

## 10. Phân tích độ phức tạp

Gọi n là số phần tử đang nằm trong queue. Các thao tác hash map có thời gian O(1) kỳ vọng; thao tác trên heap đi qua chiều cao O(log n).

| Thao tác | Thời gian |
|---|---:|
| Tra key có tồn tại | O(1) kỳ vọng |
| Lấy priority theo key | O(1) kỳ vọng |
| Peek-min | O(1) |
| Insert/push | O(log n) kỳ vọng |
| Extract-min/pop | O(log n) kỳ vọng |
| Decrease-key | O(log n) kỳ vọng |
| Increase-key | O(log n) kỳ vọng |
| Change-priority | O(log n) kỳ vọng |
| Remove theo key | O(log n) kỳ vọng |
| Build bằng heapify | O(n) kỳ vọng |
| Bộ nhớ | O(n) |

Từ “kỳ vọng” xuất hiện vì map thường là hash table. Nếu hash phân phối kém hoặc xảy ra nhiều collision, thao tác map có thể chậm hơn O(1). Phần sift vẫn có cận O(log n).

### Vì sao heapify là O(n), không phải O(n log n)?

Các node gần lá có rất ít tầng để sift xuống; chỉ một số nhỏ node ở gần gốc có thể đi qua nhiều tầng. Tổng công việc của bottom-up heapify là:

\[
\sum_{h=0}^{\lfloor\log n\rfloor} O\left(\frac{n}{2^{h+1}}h\right)=O(n).
\]

Bảng vị trí được tạo khi thêm từng entry vào mảng nên có O(n) thao tác map kỳ vọng; tổng build vẫn O(n) kỳ vọng.

## 11. Ứng dụng: Dijkstra và Prim

### Dijkstra

Dijkstra cần luôn chọn đỉnh chưa xử lý có khoảng cách tạm thời nhỏ nhất. Khi tìm được đường đi tốt hơn đến một đỉnh đang nằm trong queue, ta cần decrease-key.

Với indexed priority queue:

~~~text
dist[source] = 0
push(source, 0)

while queue is not empty:
    u, du = pop_min()
    mark u as settled

    for each edge (u, v, weight):
        if v is settled:
            continue

        candidate = du + weight
        if candidate < dist[v]:
            dist[v] = candidate
            if v is in queue:
                decrease_priority(v, candidate)
            else:
                push(v, candidate)
~~~

Với trọng số cạnh không âm, một đỉnh đã được lấy ra với khoảng cách nhỏ nhất sẽ không cần được đưa trở lại queue. Mỗi đỉnh có tối đa một entry trong queue; mỗi cạnh có thể gây tối đa một lần cập nhật ưu tiên hữu ích.

Với adjacency list và binary indexed heap, độ phức tạp là:

\[
O((V+E)\log V)
\]

và queue giữ tối đa O(V) entry.

### Prim

Prim chọn cạnh nhẹ nhất nối cây khung hiện tại với một đỉnh chưa thuộc cây. Mỗi đỉnh ngoài cây có một key là trọng số cạnh tốt nhất đã biết. Khi tìm được cạnh nhẹ hơn, cập nhật key bằng decrease-key.

Indexed priority queue đảm bảo mỗi đỉnh chỉ xuất hiện một lần trong queue. Với binary heap, thời gian là O(E log V) (thường viết O((V+E) log V)).

### Lập lịch tác vụ

Một scheduler có thể dùng task ID làm key và deadline/priority làm priority. Khi deadline thay đổi, scheduler gọi `change_priority(task_id, new_deadline)`. Bảng vị trí tránh phải quét hàng đợi để tìm tác vụ.

## 12. So sánh với các cách tổ chức khác

| Cấu trúc | Peek min | Lấy min | Cập nhật ưu tiên theo key | Bộ nhớ |
|---|---:|---:|---:|---:|
| Mảng chưa sắp xếp | O(n) | O(n) | O(1) nếu đã có vị trí | O(n) |
| Mảng sắp xếp | O(1) | O(1) nếu lấy cuối phù hợp | O(n) do dịch phần tử | O(n) |
| Binary heap thường | O(1) | O(log n) | O(n) để tìm key + O(log n) sift | O(n) |
| Indexed binary heap | O(1) | O(log n) | O(log n) kỳ vọng | O(n) |
| Balanced BST theo priority | O(log n) hoặc O(1) với min cache | O(log n) | O(log n) nếu có handle/index phụ | O(n) |
| Lazy duplicate heap | O(1) | O(log m) | Push entry mới; bỏ entry cũ khi pop | Có thể O(E) entry |

Trong bảng, m là số entry có thể lớn hơn số phần tử logic n vì lazy duplicate heap giữ các bản ghi cũ. Với Dijkstra, m có thể tăng theo số lần relax cạnh.

### Indexed heap hay lazy duplicate?

Indexed heap phù hợp khi:

- Cần một entry duy nhất cho mỗi key.
- Có nhiều thao tác decrease-key/change-priority.
- Muốn giới hạn queue ở O(V) phần tử trong Dijkstra/Prim.
- Có thể duy trì map vị trí một cách chính xác.

Lazy duplicate heap phù hợp khi:

- Muốn code đơn giản.
- Không cần xóa hoặc cập nhật entry cũ tại chỗ.
- Chấp nhận nhiều entry lỗi thời và bỏ qua chúng khi pop.
- Bộ nhớ tăng thêm vẫn nằm trong giới hạn.

Không có lựa chọn luôn tốt hơn. Với workload ít cập nhật ưu tiên, lazy duplicate có thể đủ tốt; với workload cập nhật theo ID dày đặc, indexed heap thường kiểm soát số entry tốt hơn.

## 13. Các lỗi thường gặp

1. **Quên cập nhật map trong swap:** key trỏ đến index cũ và thao tác sau sửa nhầm entry.
2. **Chỉ cập nhật một trong hai key khi swap:** map mất tính nghịch đảo của heap.
3. **Cho phép key trùng:** một key không thể ánh xạ đến hai vị trí.
4. **Dùng key mutable làm hash key:** nếu hash/equality thay đổi, map có thể không tìm thấy key.
5. **Decrease-key nhưng sift-down:** phần tử nhỏ hơn cha cần đi lên.
6. **Increase-key nhưng sift-up:** phần tử lớn hơn con có thể cần đi xuống.
7. **Change-priority luôn sift một hướng:** cập nhật có thể tăng hoặc giảm.
8. **Xóa phần tử giữa mà không sửa entry cuối:** heap có lỗ và không còn là cây hoàn chỉnh.
9. **Xóa entry nhưng quên xóa key khỏi map:** map chứa key không còn trong heap.
10. **Đưa entry cuối vào index mới nhưng quên cập nhật map:** lần cập nhật tiếp theo sẽ đi sai vị trí.
11. **Sau remove không kiểm tra cả cha lẫn con:** entry thay thế có thể vi phạm heap-order theo một trong hai hướng.
12. **So sánh chỉ bằng priority khi muốn FIFO lúc hòa:** các tác vụ cùng ưu tiên có thể đổi thứ tự không ổn định.
13. **Để key tham gia so sánh tuple:** key không cùng kiểu hoặc không so sánh được sẽ gây lỗi khi priority hòa; dùng insertionOrder làm tie-break.
14. **Dùng NaN làm priority:** phép so sánh không tạo thứ tự nhất quán.
15. **Cho rằng map luôn O(1) trong mọi trường hợp:** đó là thời gian kỳ vọng của hash table, không phải cận worst-case tuyệt đối.
16. **Dùng indexed heap cho mọi priority queue:** nếu không cần tìm/xóa theo key, binary heap thường đơn giản hơn.

## 14. Bài tập tự kiểm tra

**Câu 1.** Vì sao binary heap thông thường cần O(n) để tìm phần tử theo key?

**Câu 2.** Bảng position lưu thông tin gì?

**Câu 3.** Phát biểu hai bất biến của indexed min-heap.

**Câu 4.** Vì sao mọi thao tác đổi chỗ phải đi qua một hàm swap duy nhất?

**Câu 5.** Khi priority giảm trong min-heap, nên sift theo hướng nào? Vì sao?

**Câu 6.** Khi priority tăng, nên sift theo hướng nào?

**Câu 7.** Nếu xóa phần tử ở index i và đưa entry cuối vào i, cần kiểm tra quan hệ nào để chọn sift-up hay sift-down?

**Câu 8.** Vì sao cần key duy nhất?

**Câu 9.** Tại sao change-priority có O(log n) kỳ vọng dù phải tra hash map?

**Câu 10.** Vì sao bottom-up heapify có O(n) thay vì O(n log n)?

**Câu 11.** Trong Dijkstra, indexed heap giúp giới hạn số entry và hỗ trợ thao tác nào?

**Câu 12.** Khi nào lazy duplicate heap có thể là lựa chọn hợp lý hơn indexed heap?

### Gợi ý đáp án

1. Heap chỉ bảo đảm quan hệ cha-con; không sắp xếp toàn bộ mảng nên không thể tìm key bằng binary search.
2. Map key sang index hiện tại trong mảng heap.
3. Heap-order: cha không lớn hơn con; inverse map: position[heap[i].key]=i với mọi i.
4. Vì swap phải đổi cả mảng và hai mục map; tách logic dễ làm một bên không được cập nhật.
5. Sift-up, vì node mới có thể nhỏ hơn cha.
6. Sift-down, vì node mới có thể lớn hơn một trong hai con.
7. Nếu entry thay thế nhỏ hơn cha thì sift-up; nếu không thì sift-down để sửa quan hệ với con.
8. Một key chỉ có một index; key trùng khiến map không thể biểu diễn cả hai entry.
9. Tra map O(1) kỳ vọng; thay entry và sift qua chiều cao O(log n).
10. Phần lớn node ở gần lá chỉ có thể đi xuống rất ít tầng; tổng số bước của tất cả node là O(n).
11. Tối đa một entry cho mỗi đỉnh và decrease-key khi tìm được khoảng cách tốt hơn.
12. Khi muốn code đơn giản, cập nhật không quá dày và chấp nhận nhiều entry lỗi thời được bỏ qua khi pop.

## Ghi nhớ

Indexed priority queue kết hợp binary heap với hash map `key → index`. Heap giữ phần tử ưu tiên nhỏ nhất ở root; map tìm vị trí của một key trong O(1) kỳ vọng. Hai bất biến phải luôn đúng: heap-order và `position[heap[i].key] == i`.

Mọi swap phải cập nhật map. Insert, extract-min, change-priority, decrease-key, increase-key và remove theo key đều cần tối đa một đường sift, nên tốn O(log n) kỳ vọng; peek-min O(1), build bằng bottom-up heapify O(n), bộ nhớ O(n).

Cấu trúc này hữu ích khi ứng dụng thường xuyên cập nhật ưu tiên theo ID, như Dijkstra, Prim và scheduler. Nếu không cần tìm/xóa theo key, binary heap thường là đủ; nếu muốn code đơn giản và chấp nhận entry lỗi thời, lazy duplicate heap cũng là lựa chọn thực tế.
