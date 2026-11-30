# Heap có chỉ mục và ánh xạ ngược từ phần tử sang vị trí

## 1. Vấn đề: heap thường không tìm nhanh một phần tử bất kỳ

**Heap nhị phân** là cấu trúc phù hợp để lấy phần tử có độ ưu tiên cao nhất hoặc thấp nhất. Với min-heap, phần tử có priority nhỏ nhất nằm ở gốc; với max-heap, phần tử lớn nhất nằm ở gốc. Khi lưu heap bằng mảng, thao tác xem gốc rất nhanh, còn chèn và lấy gốc cần điều chỉnh một đường đi trong cây.

Tuy nhiên, heap thông thường không hỗ trợ tìm một phần tử bất kỳ theo định danh trong thời gian hằng số. Nếu chỉ có mảng heap, muốn tìm phần tử `task-42` ta thường phải quét toàn bộ mảng, tốn `O(n)`. Sau khi tìm được, nếu muốn đổi priority hoặc xóa phần tử đó, ta còn phải phục hồi bất biến heap.

**Heap có chỉ mục** (*indexed heap* hoặc *indexed priority queue*) giải quyết vấn đề này bằng cách duy trì thêm một ánh xạ ngược:

\[
\boxed{position[item]=index\_in\_heap}
\]

Mảng heap vẫn quyết định thứ tự ưu tiên. Bảng `position` cho biết một phần tử đang nằm ở chỉ số nào trong mảng. Khi một phần tử đổi vị trí trong quá trình sift hoặc swap, ánh xạ cũng được cập nhật.

Nhờ đó, cấu trúc có thể tìm vị trí một phần tử trong thời gian kỳ vọng `O(1)`, rồi cập nhật hoặc xóa nó trong `O(log n)`.

Trong chương **Heap và hàng đợi ưu tiên** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài này tập trung vào mối quan hệ giữa heap array và reverse position map. Ta sẽ xây dựng bất biến của hai cấu trúc, cài đặt thao tác cập nhật priority, xóa phần tử tùy ý, phân tích độ phức tạp và liên hệ với thuật toán Dijkstra.

**Sau bài học, bạn có thể:**

1. Giải thích vì sao heap thường phải quét `O(n)` khi tìm một phần tử bất kỳ.
2. Mô tả cách `position` ánh xạ định danh phần tử tới chỉ số hiện tại trong heap.
3. Phát biểu bất biến heap và bất biến hai chiều giữa mảng với bảng chỉ mục.
4. Cập nhật bảng chỉ mục đúng sau mọi phép swap hoặc thay gốc.
5. Cài đặt `push`, `pop`, `remove`, `decrease_key`, `increase_key` và `update_priority`.
6. Phân tích chi phí thời gian, bộ nhớ và các lỗi đồng bộ thường gặp.

## 2. Ôn lại heap nhị phân lưu bằng mảng

Với heap nhị phân hoàn chỉnh, ta thường lưu các nút trong một mảng liên tiếp. Dùng chỉ số bắt đầu từ 0:

- Nút tại chỉ số `i` có cha ở `floor((i-1)/2)` nếu `i > 0`.
- Con trái ở `2i+1`.
- Con phải ở `2i+2`.

Với **min-heap**, bất biến thứ tự là:

\[
priority(parent)\le priority(child)
\]

cho mọi cạnh cha-con. Vì thế phần tử gốc luôn có priority nhỏ nhất.

Ví dụ:

```text
Heap array:
index:       0    1    2    3    4    5
priority:   [2,   5,   4,   9,   7,   8]

              2
            /   \
           5     4
          / \   /
         9   7 8
```

Mảng thể hiện cây hoàn chỉnh theo thứ tự tầng. Ta có thể lấy gốc trong `O(1)`, chèn phần tử mới rồi sift-up, hoặc thay gốc bằng phần tử cuối rồi sift-down.

### 2.1. Vì sao tìm phần tử bất kỳ vẫn chậm?

Heap chỉ bảo đảm quan hệ giữa cha và con. Nó **không sắp xếp toàn bộ mảng**. Trong ví dụ trên, biết `priority=8` không cho phép kết luận phần tử nằm bên trái hay bên phải một nút cụ thể.

Nếu muốn tìm một định danh tùy ý trong heap array:

```python
def find_item_linear(heap, item_id):
    for index, entry in enumerate(heap):
        if entry[0] == item_id:
            return index
    return None
```

Quét tuyến tính cần tối đa `n` lần kiểm tra, nên có thời gian `O(n)`. Với một hàng đợi ưu tiên mà thường xuyên cần cập nhật hoặc hủy tác vụ theo ID, đây có thể là nút thắt.

## 3. Biểu diễn heap có chỉ mục

Ta lưu hai cấu trúc:

1. `heap`: mảng các entry `(item_id, priority)`.
2. `position`: dictionary ánh xạ `item_id` tới chỉ số hiện tại trong `heap`.

Ví dụ:

```text
heap:
index       0            1            2            3
         [job-B, 3]   [job-D, 7]   [job-C, 5]   [job-A, 8]

position:
job-A → 3
job-B → 0
job-C → 2
job-D → 1
```

Ở đây `item_id` xác định phần tử, còn `priority` quyết định thứ tự trong heap. Hai khái niệm này phải tách biệt:

- `item_id` phải duy nhất trong hàng đợi và có thể dùng làm khóa dictionary.
- `priority` có thể trùng giữa nhiều phần tử.
- Một phần tử có thể đổi priority mà không đổi định danh.

Ví dụ hai công việc có cùng priority `5` vẫn là hai phần tử khác nhau nếu ID của chúng khác nhau.

### 3.1. Ánh xạ ngược là gì?

Nếu heap array trả lời câu hỏi “phần tử nào ở chỉ số `i`?”, thì `position` trả lời câu hỏi ngược lại: “phần tử `x` đang ở chỉ số nào?”.

Đây là một **inverse map**:

\[
heap[i].item\_id=x\iff position[x]=i.
\]

Ánh xạ hai chiều giúp tìm phần tử bằng ID mà không cần quét heap. Tuy nhiên, nó chỉ đúng khi được cập nhật sau mọi thay đổi thứ tự trong mảng.

## 4. Các bất biến phải được giữ đồng thời

Heap có chỉ mục không chỉ có một bất biến. Nó phải giữ ít nhất ba nhóm quy tắc.

### 4.1. Bất biến thứ tự heap

Với min-heap, mọi nút cha có priority không lớn hơn priority của con:

\[
\forall i>0,\quad priority(heap[parent(i)])\le priority(heap[i]).
\]

Nếu hai priority bằng nhau, cả hai thứ tự đều hợp lệ. Heap không tự bảo đảm thứ tự ổn định giữa các phần tử cùng priority.

### 4.2. Bất biến ánh xạ ngược

Với mọi chỉ số hợp lệ `i`:

\[
position[heap[i].item\_id]=i.
\]

Và với mọi ID có trong `position`, chỉ số của nó phải nằm trong mảng và trỏ lại đúng ID:

\[
heap[position[x]].item\_id=x.
\]

### 4.3. Bất biến tính duy nhất và kích thước

- Không có hai entry trong heap có cùng `item_id`.
- Mỗi entry trong heap có đúng một mục tương ứng trong `position`.
- Không có mục `position` trỏ tới phần tử không tồn tại.
- `len(heap) == len(position)`.

Nói cách khác, `heap` và `position` tạo thành một ánh xạ một-một giữa tập ID đang hoạt động và tập chỉ số `0..n-1`.

### 4.4. Bất biến kết hợp

Một heap có thể vẫn thỏa thứ tự priority nhưng `position` đã sai. Khi ấy `peek` và `pop` có thể vẫn hoạt động, nhưng `remove(item_id)` hoặc `update_priority(item_id, ...)` có thể sửa nhầm phần tử.

Ngược lại, bảng `position` có thể trỏ đúng mọi phần tử nhưng thứ tự heap bị hỏng. Khi ấy phần tử ở gốc không còn chắc chắn là phần tử có priority nhỏ nhất.

**Cấu trúc chỉ đúng khi cả bất biến heap và bất biến ánh xạ ngược đều đúng.**

## 5. Vì sao không dùng priority làm khóa của position?

Priority không phải định danh ổn định:

- Nhiều phần tử có thể cùng priority.
- Priority thay đổi khi cập nhật.
- Một phần tử có thể đi qua nhiều priority trong vòng đời.

Nếu dùng `position[priority] = index`, hai phần tử cùng priority sẽ ghi đè vị trí của nhau. Vì vậy bảng chỉ mục phải dùng **ID duy nhất của phần tử**, không dùng giá trị ưu tiên.

Ví dụ:

```text
heap:
[("email-17", 4), ("email-21", 4)]

Không hợp lệ:
position[4] = 0
position[4] = 1   # mất thông tin phần tử đầu

Hợp lệ:
position["email-17"] = 0
position["email-21"] = 1
```

Nếu ứng dụng có nhiều bản ghi giống nhau về nội dung và cần giữ tất cả, hãy gán cho mỗi bản ghi một ID riêng hoặc một handle duy nhất.

## 6. Cập nhật position khi hai phần tử đổi chỗ

Đây là thao tác quan trọng nhất của indexed heap. Mỗi lần sift-up hoặc sift-down đổi hai entry trong mảng, ta phải cập nhật lại cả hai vị trí trong dictionary.

### 6.1. Swap đúng

```python
def swap(heap, position, i, j):
    heap[i], heap[j] = heap[j], heap[i]
    position[heap[i][0]] = i
    position[heap[j][0]] = j
```

Thứ tự thực hiện:

1. Đổi hai entry trong mảng.
2. Đọc ID của entry hiện nằm tại `i`, ghi `position[id] = i`.
3. Đọc ID của entry hiện nằm tại `j`, ghi `position[id] = j`.

Có thể viết theo cách lưu ID trước khi đổi chỗ, miễn là kết quả cuối cùng tương đương.

### 6.2. Ví dụ một phép swap

Trước:

```text
heap[1] = [job-D, 7]
heap[3] = [job-A, 8]

position[job-D] = 1
position[job-A] = 3
```

Sau swap:

```text
heap[1] = [job-A, 8]
heap[3] = [job-D, 7]

position[job-A] = 1
position[job-D] = 3
```

Nếu chỉ đổi mảng mà quên đổi dictionary, heap array vẫn nhìn có vẻ đúng nhưng bảng chỉ mục đã hỏng.

### 6.3. Mọi phép đổi vị trí phải đi qua một hàm thống nhất

Trong implementation, nên dùng một hàm `_swap(i, j)` duy nhất để mọi thuật toán sift gọi đến. Không tự đổi hai phần tử trực tiếp ở nhiều nơi, vì một đường code quên cập nhật map có thể làm hỏng cấu trúc.

## 7. Sift-up và sift-down có chỉ mục

Heap có chỉ mục dùng cùng logic điều chỉnh như heap thường, nhưng mọi swap đều cập nhật `position`.

### 7.1. Sift-up

Sau khi thêm entry ở cuối mảng hoặc giảm priority, entry có thể nhỏ hơn cha. Ta đổi chỗ nó với cha cho đến khi bất biến được khôi phục:

```text
SIFT_UP(i):
    trong khi i > 0:
        p = floor((i - 1) / 2)
        nếu priority(heap[i]) >= priority(heap[p]):
            dừng
        SWAP(i, p)
        i = p
```

### 7.2. Sift-down

Sau khi lấy gốc, thay entry ở một vị trí bằng phần tử cuối, hoặc tăng priority, entry có thể lớn hơn một trong hai con:

```text
SIFT_DOWN(i):
    lặp:
        left = 2*i + 1
        right = 2*i + 2
        smallest = i

        nếu left còn trong mảng và priority(left) < priority(smallest):
            smallest = left

        nếu right còn trong mảng và priority(right) < priority(smallest):
            smallest = right

        nếu smallest == i:
            dừng

        SWAP(i, smallest)
        i = smallest
```

Với mỗi vòng, chỉ số đi xuống một tầng. Chiều cao heap nhị phân hoàn chỉnh là `O(log n)`, nên mỗi thao tác sift tốn `O(log n)`.

## 8. Chèn một phần tử mới

Để chèn `(item_id, priority)`:

1. Kiểm tra ID chưa tồn tại.
2. Thêm entry vào cuối mảng.
3. Ghi `position[item_id]` bằng chỉ số cuối.
4. Sift-up để phục hồi thứ tự heap.

Thứ tự ghi map trước khi sift-up giúp `_swap` có thể cập nhật vị trí của phần tử mới giống mọi entry khác.

### 8.1. Mã giả

```text
PUSH(item, priority):
    nếu item đã có trong position:
        báo lỗi ID trùng

    i = len(heap)
    thêm (item, priority) vào heap
    position[item] = i
    SIFT_UP(i)
```

### 8.2. Ví dụ

Heap đang chứa:

```text
heap = [(job-B, 3), (job-D, 7), (job-C, 5)]
position = {job-B: 0, job-D: 1, job-C: 2}
```

Chèn `(job-A, 2)`:

1. Thêm `job-A` ở chỉ số 3.
2. `position[job-A] = 3`.
3. Priority 2 nhỏ hơn priority 7 ở cha chỉ số 1, nên swap.
4. Entry đi lên chỉ số 1; map được cập nhật.
5. Priority 2 nhỏ hơn priority 3 ở gốc, nên swap tiếp.

Kết quả:

```text
heap:
0 [job-A, 2]
1 [job-B, 3]
2 [job-C, 5]
3 [job-D, 7]

position:
job-A → 0
job-B → 1
job-C → 2
job-D → 3
```

## 9. Xem phần tử ưu tiên nhất

Với min-heap, phần tử ở chỉ số 0 luôn có priority nhỏ nhất:

```text
PEEK():
    nếu heap rỗng:
        báo lỗi
    trả heap[0]
```

Không cần thay đổi mảng hay bảng chỉ mục, nên:

\[
T_{peek}=O(1).
\]

`peek` chỉ đọc gốc; nó không xóa phần tử. Nếu cần lấy và xóa phần tử ưu tiên nhất, dùng `pop`.

## 10. Lấy phần tử ưu tiên nhất (pop)

Để pop min:

1. Lưu entry ở gốc để trả về.
2. Lấy entry cuối mảng ra.
3. Xóa ID của gốc cũ khỏi `position`.
4. Nếu mảng còn phần tử, đưa entry cuối vào gốc và ghi vị trí mới bằng 0.
5. Sift-down từ gốc.

```text
POP():
    nếu heap rỗng:
        báo lỗi

    result = heap[0]
    last = bỏ phần tử cuối khỏi heap
    xóa position[result.item]

    nếu heap không rỗng:
        heap[0] = last
        position[last.item] = 0
        SIFT_DOWN(0)

    trả result
```

Nếu heap chỉ có một phần tử, entry cuối cũng chính là gốc. Sau khi pop, xóa ID khỏi map và không cần thay gốc.

### 10.1. Tại sao phải cập nhật map trước khi sift-down?

Entry cuối được chuyển lên chỉ số 0. Trước khi sift-down bắt đầu, `position` phải phản ánh vị trí mới của entry đó. Những swap tiếp theo sẽ tiếp tục cập nhật map qua hàm `_swap`.

Nếu quên cập nhật `position[last.item] = 0`, thao tác `remove(last.item)` ngay sau đó có thể truy cập nhầm chỉ số.

## 11. Xóa một phần tử bất kỳ theo ID

Đây là thao tác indexed heap làm tốt hơn heap thường.

Với `item_id`, tra cứu:

\[
i=position[item\_id]
\]

Tra cứu dictionary có thời gian kỳ vọng `O(1)`. Sau đó:

1. Lưu entry cần xóa.
2. Lấy entry cuối mảng ra.
3. Xóa ID cần xóa khỏi `position`.
4. Nếu vị trí `i` vẫn nằm trong mảng, đưa entry cuối vào `i` và cập nhật map.
5. So sánh entry thay thế với cha: nếu nhỏ hơn cha thì sift-up, ngược lại sift-down.

### 11.1. Vì sao phải chọn sift-up hay sift-down?

Sau khi thay một nút bằng entry cuối:

- Nó có thể nhỏ hơn cha, làm vi phạm bất biến theo hướng lên.
- Hoặc nó có thể lớn hơn một con, làm vi phạm bất biến theo hướng xuống.
- Một trong hai hướng đủ để sửa vì trước khi thay, mọi phần khác của heap đã hợp lệ.

Chọn hướng dựa trên so sánh với cha:

```text
REMOVE(item):
    i = position[item]
    removed = heap[i]
    last = bỏ phần tử cuối khỏi heap
    xóa position[item]

    nếu i < len(heap):
        heap[i] = last
        position[last.item] = i

        nếu i > 0 và priority(heap[i]) < priority(parent(i)):
            SIFT_UP(i)
        ngược lại:
            SIFT_DOWN(i)

    trả removed
```

Nếu phần tử cần xóa nằm ở cuối mảng, không có entry thay thế và không cần sift.

### 11.2. Ví dụ xóa phần tử ở giữa

Trước:

```text
heap:
0 [job-A, 2]
1 [job-B, 3]
2 [job-C, 5]
3 [job-D, 7]

position[job-C] = 2
```

Xóa `job-C`:

- Lấy entry cuối `[job-D, 7]`.
- Xóa `position[job-C]`.
- Đặt `job-D` tại chỉ số 2, cập nhật `position[job-D] = 2`.
- Chỉ số 2 không có con, heap vẫn hợp lệ.

Kết quả:

```text
heap:
0 [job-A, 2]
1 [job-B, 3]
2 [job-D, 7]

position:
job-A → 0
job-B → 1
job-D → 2
```

## 12. Thay đổi priority của một phần tử

Khi đã biết ID, ta có thể tra vị trí trong `O(1)` kỳ vọng, thay priority rồi phục hồi heap.

Với **min-heap**:

- Nếu priority mới nhỏ hơn priority cũ, phần tử có thể phải đi lên: sift-up.
- Nếu priority mới lớn hơn priority cũ, phần tử có thể phải đi xuống: sift-down.
- Nếu không đổi, không cần điều chỉnh.

### 12.1. Giảm priority (decrease-key)

```text
DECREASE_KEY(item, new_priority):
    i = position[item]
    nếu new_priority > heap[i].priority:
        báo lỗi
    heap[i].priority = new_priority
    SIFT_UP(i)
```

Đối với min-heap, priority nhỏ hơn nghĩa là phần tử quan trọng hơn. Nó có thể vi phạm quan hệ với cha, nhưng không thể làm nó lớn hơn con, nên sift-up là đủ.

### 12.2. Tăng priority (increase-key)

```text
INCREASE_KEY(item, new_priority):
    i = position[item]
    nếu new_priority < heap[i].priority:
        báo lỗi
    heap[i].priority = new_priority
    SIFT_DOWN(i)
```

Priority lớn hơn có thể làm phần tử lớn hơn một trong hai con, nhưng không thể làm nó nhỏ hơn cha. Vì vậy sift-down là đủ.

### 12.3. Cập nhật tổng quát

Một API tổng quát có thể nhận priority mới và tự chọn hướng:

```text
UPDATE_PRIORITY(item, new_priority):
    i = position[item]
    old_priority = heap[i].priority
    heap[i].priority = new_priority

    nếu new_priority < old_priority:
        SIFT_UP(i)
    nếu new_priority > old_priority:
        SIFT_DOWN(i)
```

Nếu ứng dụng dùng max-heap, ý nghĩa “tăng” và “giảm” đảo ngược. Cần định nghĩa rõ priority lớn hay nhỏ là ưu tiên cao hơn.

## 13. Cài đặt Indexed Min-Heap bằng Python

Đoạn cài đặt sau dùng:

- ID phần tử phải hashable và duy nhất.
- Priority phải hỗ trợ so sánh thứ tự nhất quán.
- Priority trùng được phép.
- Chính sách ID trùng là từ chối để tránh vô tình tạo hai entry không phân biệt được.

```python
class IndexedMinHeap:
    def __init__(self, entries=()):
        self.heap = []
        self.position = {}

        # Xây mảng và reverse map ban đầu.
        for item_id, priority in entries:
            if item_id in self.position:
                raise ValueError(f"Duplicate item id: {item_id!r}")

            self.position[item_id] = len(self.heap)
            self.heap.append([item_id, priority])

        # Heapify từ nút trong cuối cùng về gốc.
        for index in range(len(self.heap) // 2 - 1, -1, -1):
            self._sift_down(index)

    def __len__(self):
        return len(self.heap)

    def __contains__(self, item_id):
        return item_id in self.position

    def _swap(self, i, j):
        if i == j:
            return

        self.heap[i], self.heap[j] = self.heap[j], self.heap[i]
        self.position[self.heap[i][0]] = i
        self.position[self.heap[j][0]] = j

    def _sift_up(self, index):
        while index > 0:
            parent = (index - 1) // 2

            if not self.heap[index][1] < self.heap[parent][1]:
                break

            self._swap(index, parent)
            index = parent

    def _sift_down(self, index):
        size = len(self.heap)

        while True:
            left = 2 * index + 1
            right = 2 * index + 2
            smallest = index

            if (
                left < size
                and self.heap[left][1] < self.heap[smallest][1]
            ):
                smallest = left

            if (
                right < size
                and self.heap[right][1] < self.heap[smallest][1]
            ):
                smallest = right

            if smallest == index:
                break

            self._swap(index, smallest)
            index = smallest

    def push(self, item_id, priority):
        if item_id in self.position:
            raise ValueError(f"Duplicate item id: {item_id!r}")

        index = len(self.heap)
        self.heap.append([item_id, priority])
        self.position[item_id] = index
        self._sift_up(index)

    def peek(self):
        if not self.heap:
            raise IndexError("peek from an empty priority queue")

        item_id, priority = self.heap[0]
        return item_id, priority

    def pop(self):
        if not self.heap:
            raise IndexError("pop from an empty priority queue")

        result = self.heap[0]
        last = self.heap.pop()
        del self.position[result[0]]

        if self.heap:
            self.heap[0] = last
            self.position[last[0]] = 0
            self._sift_down(0)

        return tuple(result)

    def remove(self, item_id):
        if item_id not in self.position:
            raise KeyError(item_id)

        index = self.position[item_id]
        removed = self.heap[index]
        last = self.heap.pop()
        del self.position[item_id]

        if index < len(self.heap):
            self.heap[index] = last
            self.position[last[0]] = index

            if index > 0:
                parent = (index - 1) // 2
                if self.heap[index][1] < self.heap[parent][1]:
                    self._sift_up(index)
                else:
                    self._sift_down(index)
            else:
                self._sift_down(index)

        return tuple(removed)

    def update_priority(self, item_id, new_priority):
        if item_id not in self.position:
            raise KeyError(item_id)

        index = self.position[item_id]
        old_priority = self.heap[index][1]
        self.heap[index][1] = new_priority

        if new_priority < old_priority:
            self._sift_up(index)
        elif old_priority < new_priority:
            self._sift_down(index)

    def decrease_key(self, item_id, new_priority):
        if item_id not in self.position:
            raise KeyError(item_id)

        index = self.position[item_id]
        if self.heap[index][1] < new_priority:
            raise ValueError("decrease_key cannot increase priority")

        self.update_priority(item_id, new_priority)

    def increase_key(self, item_id, new_priority):
        if item_id not in self.position:
            raise KeyError(item_id)

        index = self.position[item_id]
        if new_priority < self.heap[index][1]:
            raise ValueError("increase_key cannot decrease priority")

        self.update_priority(item_id, new_priority)

    def validate(self):
        if len(self.heap) != len(self.position):
            return False

        for index, (item_id, priority) in enumerate(self.heap):
            if self.position.get(item_id) != index:
                return False

            left = 2 * index + 1
            right = 2 * index + 2

            if left < len(self.heap):
                if self.heap[left][1] < priority:
                    return False

            if right < len(self.heap):
                if self.heap[right][1] < priority:
                    return False

        return True
```

`validate()` kiểm tra cả hai nhóm bất biến: vị trí ngược của mọi ID và thứ tự min-heap trên từng cạnh cha-con. Hàm không thay đổi cấu trúc.

## 14. Theo dõi một chuỗi thao tác

Ta bắt đầu với heap rỗng và thực hiện:

```python
pq = IndexedMinHeap()
pq.push("A", 8)
pq.push("B", 3)
pq.push("C", 5)
pq.push("D", 7)

assert pq.validate()
print(pq.peek())  # ("B", 3)

pq.decrease_key("A", 2)
assert pq.validate()

print(pq.peek())  # ("A", 2)

removed = pq.remove("C")
assert removed == ("C", 5)
assert pq.validate()

print(pq.pop())   # ("A", 2)
assert pq.validate()
```

Sau bốn lần chèn, heap có thể có dạng:

```text
index 0: [B, 3]
index 1: [D, 7]
index 2: [C, 5]
index 3: [A, 8]

position = {B: 0, D: 1, C: 2, A: 3}
```

Khi giảm priority của `A` từ 8 xuống 2, nó đi lên qua `D` rồi `B`:

```text
index 0: [A, 2]
index 1: [B, 3]
index 2: [C, 5]
index 3: [D, 7]

position = {A: 0, B: 1, C: 2, D: 3}
```

Mỗi lần swap cập nhật hai mục trong `position`. Khi xóa `C`, phần tử cuối `D` thay vào vị trí của `C`; map được cập nhật để `position[D]` trỏ tới vị trí mới.

## 15. Xây heap từ một tập phần tử

Nếu đã có `n` entry, có thể thêm từng entry bằng `push`, tổng thời gian `O(n log n)`. Nhưng heap có chỉ mục có thể xây dựng nhanh hơn:

1. Đưa tất cả entry vào mảng và ghi vị trí ban đầu vào `position`.
2. Bắt đầu từ nút trong cuối cùng `floor(n/2)-1`.
3. Sift-down từng nút theo thứ tự ngược về gốc.

Đây là bottom-up heapify. Tổng thời gian heapify là `O(n)`, không phải `O(n log n)`, vì phần lớn nút nằm gần lá và chỉ cần sift một quãng ngắn. Mỗi swap trong sift-down vẫn cập nhật map, nên reverse map cuối cùng đồng bộ.

### 15.1. Vì sao bottom-up là O(n)?

Có khoảng `n/2` nút ở tầng lá hoặc sát lá, `n/4` nút có thể đi xuống tối đa một tầng, `n/8` nút có thể đi xuống hai tầng, v.v. Tổng công việc bị chặn bởi một chuỗi dạng:

\[
\frac{n}{2}\cdot0+\frac{n}{4}\cdot1+\frac{n}{8}\cdot2+\dots=O(n).
\]

Vì vậy, khi có sẵn cả lô phần tử, xây mảng rồi heapify thường hiệu quả hơn chèn từng phần tử một.

## 16. Độ phức tạp thời gian và bộ nhớ

Gọi `n` là số phần tử đang có trong indexed heap.

| Thao tác | Heap thường không có map | Indexed heap |
| --- | ---: | ---: |
| Xem min (`peek`) | `O(1)` | `O(1)` |
| Lấy min (`pop`) | `O(log n)` | `O(log n)` |
| Chèn (`push`) | `O(log n)` | `O(log n)` |
| Tìm theo ID | `O(n)` | `O(1)` kỳ vọng |
| Đổi priority theo ID | Tìm `O(n)` + sift `O(log n)` | `O(log n)` |
| Xóa theo ID | Tìm `O(n)` + sift `O(log n)` | `O(log n)` |
| Xây heap từ lô dữ liệu | `O(n)` heapify | `O(n)` heapify và tạo map |

Dictionary thường có tra cứu `O(1)` kỳ vọng, không phải bảo đảm tuyệt đối trong mọi trường hợp. Sau khi tìm được chỉ số, sift đi qua tối đa chiều cao heap `O(log n)`.

### 16.1. Bộ nhớ

Indexed heap lưu:

- Mảng heap: `O(n)`.
- Dictionary position: `O(n)`.
- Mỗi entry lưu ID và priority.

Do đó tổng bộ nhớ là `O(n)`, nhưng có hằng số lớn hơn heap thường vì mỗi phần tử cần thêm một mục hash map. Dictionary còn có overhead cho bucket, hash và cấp phát.

### 16.2. Chi phí cập nhật map

Mỗi swap thực hiện số phép ghi dictionary hằng số: hai ID được cập nhật. Một lần sift có tối đa `O(log n)` swap, nên chi phí map không đổi bậc độ phức tạp của thao tác.

Nếu dùng một mảng `position` thay dictionary, tra cứu có thể nhanh và tiết kiệm hơn khi ID là số nguyên trong miền nhỏ, liên tục. Nhưng nếu ID thưa hoặc phức tạp, dictionary linh hoạt hơn.

## 17. Ứng dụng: Dijkstra với decrease-key

Thuật toán Dijkstra tìm đường đi ngắn nhất từ một đỉnh nguồn trong đồ thị có trọng số cạnh không âm. Nó cần ưu tiên xử lý đỉnh có khoảng cách tạm thời nhỏ nhất.

Nếu dùng heap thường không có chỉ mục, khi tìm được đường đi tốt hơn tới một đỉnh đã nằm trong priority queue, ta có vài lựa chọn:

- Quét heap để tìm đỉnh rồi cập nhật, tốn `O(n)`.
- Thêm một entry mới và bỏ qua entry cũ khi pop, tạo các entry lỗi thời (*stale entries*).

Indexed min-heap hỗ trợ `decrease_key(vertex, new_distance)` trực tiếp:

```python
def dijkstra(graph, source):
    import math

    distance = {source: 0}
    queue = IndexedMinHeap([(source, 0)])
    settled = set()

    while len(queue) > 0:
        vertex, current_distance = queue.pop()

        if vertex in settled:
            continue
        settled.add(vertex)

        for neighbor, weight in graph[vertex]:
            if weight < 0:
                raise ValueError("Dijkstra requires non-negative weights")
            if neighbor in settled:
                continue

            candidate = current_distance + weight
            old_distance = distance.get(neighbor, math.inf)

            if candidate < old_distance:
                distance[neighbor] = candidate

                if neighbor in queue:
                    queue.decrease_key(neighbor, candidate)
                else:
                    queue.push(neighbor, candidate)

    return distance
```

Mỗi đỉnh chưa được xử lý có tối đa một entry đang hoạt động trong queue. Khi tìm được khoảng cách tốt hơn, bảng `position` định vị đỉnh để giảm priority mà không quét heap.

Đoạn minh họa giả định đồ thị được biểu diễn bằng danh sách kề và mọi trọng số không âm. Để tái dựng đường đi, cần lưu thêm `predecessor[neighbor] = vertex` khi cập nhật khoảng cách.

### 17.1. So sánh với lazy deletion

Một cách cài Dijkstra phổ biến là chèn entry mới mỗi khi tìm được khoảng cách tốt hơn. Khi pop, nếu priority không còn bằng khoảng cách hiện tại thì bỏ qua entry cũ.

| Cách dùng | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Heap thường + lazy deletion | Code đơn giản, không cần map vị trí | Có thể có nhiều entry lỗi thời, heap lớn hơn |
| Indexed heap + decrease-key | Một entry hoạt động cho mỗi ID, cập nhật trực tiếp | Phải duy trì map chính xác sau mọi swap |

Không phải mọi thư viện priority queue đều cung cấp decrease-key. Khi không có indexed heap, lazy deletion thường là lựa chọn thực tế và đúng đắn.

## 18. Các lựa chọn thiết kế và giới hạn

### 18.1. ID phải ổn định

`position` dùng ID làm khóa. Nếu ID thay đổi sau khi đã chèn, dictionary không tự biết phải đổi khóa. Vì vậy:

- Dùng ID bất biến trong suốt thời gian phần tử nằm trong heap.
- Không dùng priority làm ID.
- Nếu một bản ghi có khóa nghiệp vụ thay đổi, hãy dùng một handle ổn định khác.

### 18.2. ID phải hashable

Python dictionary yêu cầu khóa hashable và hash/equality ổn định. Số nguyên, chuỗi và tuple chứa các phần tử hashable thường phù hợp. Một list hoặc dict mutable không thể làm key trực tiếp.

Nếu ID không hashable, có thể:

- Tạo một ID số nguyên riêng.
- Dùng object identity có quản lý vòng đời rõ ràng.
- Dùng cấu trúc map khác phù hợp với kiểu định danh.

### 18.3. Priority phải có thứ tự nhất quán

Sift-up và sift-down dựa vào phép so sánh priority. Nếu kiểu priority không thể so sánh hoặc comparator thay đổi giữa các lần gọi, heap có thể mất bất biến.

Với số thực, cần đặc biệt cẩn thận với `NaN`: các phép `<` và `>` với `NaN` đều không tạo thứ tự thông thường. Nên từ chối hoặc chuẩn hóa giá trị này trước khi đưa vào heap.

### 18.4. Priority trùng và thứ tự ổn định

Heap không tự bảo đảm FIFO giữa các phần tử có cùng priority. Nếu cần ổn định, có thể dùng priority tổng hợp:

\[
(priority,\ sequence\_number).
\]

`sequence_number` tăng dần theo thời điểm chèn. Khi priority bằng nhau, phần tử được chèn sớm hơn có thứ tự ưu tiên trước. ID vẫn là khóa của `position`; tuple priority chỉ dùng để so sánh.

### 18.5. Không cho bên ngoài sửa trực tiếp mảng

Nếu caller trực tiếp đổi `heap[i]` hoặc di chuyển entry mà không gọi `_swap`, position map sẽ sai. Trong thiết kế API thực tế, nên giữ `heap` và `position` là trạng thái nội bộ, chỉ cho phép thay đổi qua các phương thức có kiểm soát.

## 19. Lỗi thường gặp

### Lỗi 1 — Chỉ cập nhật mảng khi swap

Mảng có thể vẫn thỏa heap order nhưng map trỏ sai vị trí. Mọi thao tác theo ID sau đó có nguy cơ sửa nhầm entry.

### Lỗi 2 — Dùng priority làm khóa map

Priority có thể trùng và thay đổi. Map phải dùng ID duy nhất của phần tử.

### Lỗi 3 — Quên cập nhật vị trí sau khi thay gốc

Sau `pop`, entry cuối được đưa lên gốc. Phải ghi `position[last.item_id] = 0` trước khi sift-down.

### Lỗi 4 — Xóa ID khỏi map quá muộn hoặc không xóa

Sau `pop` hoặc `remove`, ID đã bị loại phải biến mất khỏi map. Nếu còn lại, map có thể trỏ tới một chỉ số không tồn tại hoặc một phần tử khác.

### Lỗi 5 — Không cập nhật vị trí entry thay thế khi remove

Khi đưa phần tử cuối vào vị trí bị xóa, phải ghi lại vị trí mới của phần tử cuối trước khi sift.

### Lỗi 6 — Luôn sift-down sau remove

Entry thay thế có thể nhỏ hơn cha. Khi ấy phải sift-up. Chọn hướng bằng cách so sánh với cha; nếu không nhỏ hơn cha thì sift-down.

### Lỗi 7 — Luôn sift-up sau update priority

Với min-heap, tăng priority có thể làm entry lớn hơn con, nên cần sift-down. Giảm priority thì mới cần sift-up.

### Lỗi 8 — Cho phép ID trùng

Hai entry cùng ID không thể cùng được biểu diễn chính xác bởi một mục dictionary. Từ chối ID trùng hoặc tạo handle riêng cho từng entry.

### Lỗi 9 — Không phân biệt phần tử với priority

Một phần tử là đối tượng cần quản lý; priority là thuộc tính quyết định thứ tự. Cập nhật priority không được làm mất định danh phần tử.

### Lỗi 10 — Cho rằng dictionary luôn O(1) tuyệt đối

Tra cứu hash map là `O(1)` kỳ vọng. Trong trường hợp va chạm xấu hoặc chi phí hash lớn, thời gian có thể cao hơn.

### Lỗi 11 — Sửa heap từ bên ngoài

Mọi thay đổi trực tiếp vào mảng có thể phá cả heap order lẫn reverse map. Dùng API của cấu trúc.

### Lỗi 12 — Bỏ qua trường hợp heap rỗng hoặc chỉ có một phần tử

`peek` và `pop` cần xác định hành vi khi rỗng. `pop` và `remove` phải xử lý riêng trường hợp phần tử bị xóa cũng chính là entry cuối.

## 20. Kiểm tra bất biến và kiểm thử

Một validator hữu ích nên kiểm tra:

1. `len(heap) == len(position)`.
2. Với mỗi chỉ số `i`, `position[heap[i].item_id] == i`.
3. Không có ID trùng trong heap.
4. Mọi con có priority không nhỏ hơn cha trong min-heap.
5. Không có mục map trỏ ra ngoài mảng.

Có thể kiểm thử bằng một chuỗi thao tác:

```python
pq = IndexedMinHeap()

pq.push("A", 8)
pq.push("B", 3)
pq.push("C", 5)
assert pq.validate()

pq.decrease_key("A", 1)
assert pq.validate()

pq.increase_key("B", 9)
assert pq.validate()

pq.remove("C")
assert pq.validate()

assert pq.pop() == ("A", 1)
assert pq.validate()
assert len(pq) == 1
```

### 20.1. Kiểm thử đối chiếu

Với bộ dữ liệu nhỏ, có thể đối chiếu kết quả với một mô hình đơn giản hơn:

- Lưu các phần tử trong dictionary chuẩn `item_id → priority`.
- Mỗi lần `peek` hoặc `pop`, tìm priority nhỏ nhất bằng cách quét dictionary.
- So sánh kết quả với indexed heap.
- Sau mỗi thao tác, gọi `validate()`.

Mô hình đối chiếu chậm hơn nhưng dễ hiểu và hữu ích để phát hiện lỗi trong cập nhật map.

### 20.2. Các ca biên cần thử

- Chèn vào heap rỗng.
- Pop phần tử duy nhất.
- Xóa phần tử cuối.
- Xóa gốc.
- Xóa phần tử ở giữa cần sift-up.
- Xóa phần tử ở giữa cần sift-down.
- Giảm priority của lá lên thành gốc.
- Tăng priority của gốc xuống sâu.
- Chèn hai ID khác nhau có cùng priority.
- Thử chèn ID đã tồn tại và xác nhận bị từ chối.
- Thử cập nhật hoặc xóa ID không tồn tại.

## 21. Bài tập tự kiểm tra

**Bài 1 — Reverse map.** Heap array có các entry `[("A", 2), ("B", 5), ("C", 4)]`. Hãy viết bảng `position` đúng.

**Bài 2 — Swap.** Đổi entry ở chỉ số 1 và 2. Mảng và hai mục position nào cần thay đổi?

**Bài 3 — Priority trùng.** Hai phần tử `task-1` và `task-2` cùng priority 4. Vì sao `position[4]` không thể biểu diễn đúng cả hai?

**Bài 4 — Decrease-key.** Một phần tử ở chỉ số 6 giảm priority từ 20 xuống 1. Nó cần so sánh với những nút nào khi sift-up?

**Bài 5 — Increase-key.** Một phần tử ở gốc tăng priority từ 2 lên 15. Nó cần so sánh với con trái, con phải ra sao để sift-down?

**Bài 6 — Remove.** Xóa phần tử ở chỉ số 3 trong heap có 8 phần tử. Entry cuối chuyển tới đâu? Sau khi thay, khi nào sift-up, khi nào sift-down?

**Bài 7 — Pop.** Heap có đúng một phần tử. Vì sao code pop không được cố gán entry cuối trở lại `heap[0]` sau khi đã pop?

**Bài 8 — Độ phức tạp.** So sánh thời gian xóa một ID trong heap thường và indexed heap.

**Bài 9 — Xây heap.** Vì sao bottom-up heapify là `O(n)` dù một lần sift-down có thể tốn `O(log n)`?

**Bài 10 — Dijkstra.** Khi tìm được đường đi tốt hơn tới một đỉnh đang nằm trong queue, indexed heap dùng thao tác nào? Vì sao không cần quét mảng?

**Bài 11 — ID.** Một hệ thống muốn giữ hai bản ghi có nội dung giống hệt nhau. Có thể dùng nội dung làm ID không? Hãy đề xuất cách định danh.

**Bài 12 — Validator.** Nêu hai trường hợp mà heap order vẫn đúng nhưng indexed heap đã sai vì reverse map.

### Gợi ý đáp án chọn lọc

- **Bài 1:** `{"A": 0, "B": 1, "C": 2}`.
- **Bài 2:** đổi hai entry trong mảng; cập nhật `position` của ID ở chỉ số 1 và ID ở chỉ số 2 theo vị trí mới.
- **Bài 3:** một khóa dictionary chỉ giữ một giá trị; hai phần tử sẽ ghi đè vị trí của nhau.
- **Bài 4:** so sánh lần lượt với cha ở chỉ số `floor((i-1)/2)`, rồi tiếp tục theo đường cha cho tới khi không còn nhỏ hơn cha hoặc tới gốc.
- **Bài 5:** mỗi bước chọn con có priority nhỏ hơn; đổi chỗ nếu priority của entry hiện tại lớn hơn con nhỏ nhất.
- **Bài 6:** entry ở chỉ số cuối (7) chuyển vào chỉ số 3; nếu nhỏ hơn cha thì sift-up, ngược lại sift-down.
- **Bài 7:** sau khi pop, mảng đã rỗng; không còn chỉ số 0 để gán.
- **Bài 8:** heap thường cần `O(n)` tìm ID rồi `O(log n)` sửa; indexed heap tra ID `O(1)` kỳ vọng rồi sửa `O(log n)`.
- **Bài 9:** phần lớn nút ở gần lá nên sift rất ngắn; tổng số bước theo các tầng là tuyến tính.
- **Bài 10:** `decrease_key(vertex, candidate)`; position map cho biết trực tiếp chỉ số của đỉnh.
- **Bài 11:** dùng ID riêng duy nhất như UUID hoặc số thứ tự bản ghi; nội dung giống nhau không có nghĩa là cùng một phần tử.
- **Bài 12:** swap mảng mà quên cập nhật position; hoặc thay entry cuối vào vị trí đã xóa nhưng không ghi chỉ số mới.

## 22. Ghi nhớ

Heap có chỉ mục kết hợp **mảng heap** với **bảng ánh xạ ngược `position[item_id] = index`**. Mảng giữ bất biến ưu tiên; map cho phép tìm phần tử theo ID trong `O(1)` kỳ vọng. Mỗi swap, thay gốc hoặc thay entry khi xóa phải cập nhật map đồng bộ. Nhờ vậy, `peek` là `O(1)`, còn `push`, `pop`, `remove` và `update_priority` là `O(log n)`; bộ nhớ tăng thêm `O(n)` cho dictionary. ID phải duy nhất, ổn định và hashable; priority có thể trùng nhưng phải so sánh nhất quán. Cấu trúc đặc biệt hữu ích khi cần decrease-key hoặc hủy một phần tử theo ID, chẳng hạn trong Dijkstra và hàng đợi tác vụ.
