# Thay đổi khóa, xóa phần tử và nhu cầu biết vị trí

Một hàng đợi ưu tiên thường hỗ trợ lấy phần tử có độ ưu tiên cao nhất hoặc thấp nhất rất nhanh. Nhưng trong ứng dụng thực tế, ưu tiên của một phần tử có thể thay đổi sau khi nó đã được đưa vào hàng đợi: một công việc được đẩy lên mức khẩn cấp, một tuyến đường tìm được chi phí tốt hơn, hoặc một sự kiện bị hủy trước thời điểm thực thi. Ta cũng có thể cần xóa một phần tử cụ thể đang nằm giữa heap. Những thao tác này đặt ra một câu hỏi quan trọng: **làm sao tìm đúng phần tử trong heap để cập nhật hoặc xóa nó?**

Heap nhị phân lưu phần tử trong mảng và chỉ bảo đảm quan hệ thứ tự giữa cha với các con. Nó không sắp xếp toàn bộ mảng. Vì vậy, nếu chỉ biết giá trị hoặc ID của một phần tử mà không biết vị trí, tìm phần tử bất kỳ có thể mất **O(n)**. Sau khi tìm được vị trí, việc sửa cấu trúc chỉ cần đi dọc một đường bằng **sift-up** hoặc **sift-down**, tốn O(log n). Muốn cả bước định vị cũng nhanh, ta cần lưu thêm thông tin vị trí — thường là một bảng băm ánh xạ ID ổn định sang chỉ số hiện tại trong mảng heap.

Bài thuộc chương **Heap và hàng đợi ưu tiên** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này giải thích cách thay đổi khóa, xóa phần tử tùy ý, lý do cần biết vị trí, và cách xây dựng indexed priority queue để duy trì ánh xạ vị trí đúng sau mỗi lần hoán đổi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhắc lại bất biến của min-heap và max-heap, cùng cách biểu diễn heap nhị phân bằng mảng.
2. Giải thích vì sao tìm phần tử tùy ý trong heap thường cần O(n), dù lấy phần tử cực trị chỉ O(1).
3. Phân biệt thay đổi khóa theo hướng cần sift-up hay sift-down.
4. Xóa một phần tử ở vị trí bất kỳ bằng cách thay nó bằng phần tử cuối rồi khôi phục heap.
5. Phát biểu bất biến của bảng vị trí: ID nào cũng ánh xạ tới đúng chỉ số hiện tại của phần tử trong heap.
6. Cài đặt indexed min-heap hỗ trợ push, peek, pop, change-priority và remove theo ID.
7. Cập nhật bảng vị trí trong mọi phép swap để không lưu chỉ số lỗi thời.
8. Xử lý khóa ưu tiên trùng nhau bằng ID duy nhất và quy tắc phá hòa rõ ràng.
9. Phân tích thời gian O(log n), tra cứu ID kỳ vọng O(1) và bộ nhớ phụ O(n).
10. So sánh indexed heap với heapq/lazy deletion và lựa chọn cách làm theo workload.

## 2. Ôn lại heap nhị phân và bất biến thứ tự

### 2.1. Min-heap

Min-heap là cây nhị phân hoàn chỉnh thỏa mãn:

> Khóa của mỗi nút cha nhỏ hơn hoặc bằng khóa của từng nút con.

Nút gốc chứa khóa nhỏ nhất. Các nút ở những nhánh khác nhau không nhất thiết được sắp thứ tự với nhau.

~~~text
                 2
               /   \
              5     3
             / \   /
            9   7 8

Mảng theo thứ tự tầng: [2, 5, 3, 9, 7, 8]
~~~

Ở đây 2 ≤ 5 và 2 ≤ 3; 5 ≤ 9 và 5 ≤ 7; 3 ≤ 8. Nhưng không có yêu cầu 5 phải nhỏ hơn 3, cũng không có yêu cầu mảng phải tăng dần.

### 2.2. Max-heap

Max-heap đảo chiều quan hệ:

> Khóa của mỗi nút cha lớn hơn hoặc bằng khóa của từng nút con.

Gốc chứa khóa lớn nhất. Các thao tác thay đổi khóa và xóa phần tử vẫn có cấu trúc tương tự, chỉ đảo chiều so sánh.

### 2.3. Công thức chỉ số trong mảng

Với mảng đánh chỉ số từ 0, nút ở vị trí i có:

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor
\]

\[
left(i)=2i+1,\qquad right(i)=2i+2.
\]

Các vị trí con chỉ tồn tại nếu chỉ số nhỏ hơn kích thước heap. Nhờ cây hoàn chỉnh, heap không cần lưu con trỏ trái/phải riêng cho từng nút; một mảng là đủ.

### 2.4. Hai bất biến cần giữ

Mỗi thao tác cập nhật heap phải bảo toàn:

1. **Shape invariant:** các nút chiếm liên tục từ đầu mảng, tương ứng cây nhị phân hoàn chỉnh.
2. **Heap-order invariant:** mỗi nút cha thỏa thứ tự với các nút con.

Thêm phần tử vào cuối mảng giữ shape invariant nhưng có thể phá heap order ở đường từ nút mới lên gốc. Xóa phần tử giữa mảng cần lấp chỗ trống bằng phần tử cuối để giữ hình dạng hoàn chỉnh, rồi sửa heap order.

## 3. Vì sao heap không tìm phần tử bất kỳ trong O(log n)?

Heap chỉ bảo đảm quan hệ cha–con. Ví dụ trong min-heap:

~~~text
                 2
               /   \
              5     3
             / \   /
            9   7 8
~~~

Muốn tìm phần tử có khóa 7, ta không thể kết luận rằng nếu 7 nhỏ hơn hay lớn hơn nút hiện tại thì chỉ cần đi một nhánh như BST:

- 7 lớn hơn 2, nhưng 7 có thể nằm ở cả hai cây con.
- 7 lớn hơn 5, song heap không cho biết nó phải ở nhánh trái hay nhánh phải của 5.
- Heap không có quy tắc sắp thứ tự giữa các cây con.

Trong trường hợp xấu, phải kiểm tra mọi phần tử:

\[
T_{find\ arbitrary}=O(n).
\]

Ngược lại, phần tử nhỏ nhất của min-heap luôn ở gốc nên peek-min là O(1). Đây là sự khác biệt giữa **truy vấn cực trị** và **truy vấn theo định danh**.

### 3.1. Biết chỉ số làm thay đổi chi phí

Nếu caller đã biết phần tử ở chỉ số i:

- Đọc phần tử: O(1).
- Thay khóa rồi sửa heap: O(log n).
- Xóa phần tử rồi sửa heap: O(log n).

Như vậy, vấn đề chính không nằm ở việc khôi phục heap order; vấn đề là **làm sao biết chỉ số i hiện tại**.

### 3.2. Chỉ số không ổn định sau swap

Giả sử phần tử X đang ở chỉ số 5. Một thao tác sift-up có thể hoán đổi X với cha ở chỉ số 2 rồi tiếp tục lên chỉ số 0. Chỉ số cũ 5 không còn trỏ tới X.

Vì vậy, caller không thể giữ một chỉ số cũ lâu dài nếu heap có thể thay đổi. Ta cần một handle ổn định hoặc một cấu trúc theo dõi vị trí được cập nhật sau mỗi swap.

## 4. Thay đổi khóa: khi nào sift-up, khi nào sift-down?

Trong phần này, xét **min-heap**.

Giả sử một phần tử đang ở vị trí i có khóa cũ k và được đổi thành khóa mới k'.

### 4.1. Giảm khóa: sift-up

Nếu k' < k, phần tử trở nên nhỏ hơn. Quan hệ với các con vẫn hợp lệ vì trước đó:

\[
k \le key(left),\quad k \le key(right).
\]

Giảm k chỉ làm phần tử nhỏ hơn so với các con. Vi phạm có thể xảy ra với cha, vì cha có thể lớn hơn k'. Ta liên tục đổi phần tử với cha khi nó nhỏ hơn cha cho đến khi:

- Nó trở thành gốc, hoặc
- Cha có khóa nhỏ hơn hoặc bằng nó.

~~~text
Trước khi giảm khóa 9 thành 1:

             2
           /   \
          5     3
         / \   /
        9   7 8

Mảng: [2, 5, 3, 9, 7, 8]

Đổi 9 -> 1:

             2
           /   \
          5     3
         / \   /
        1   7 8

Sift-up: đổi 1 với 5, rồi đổi 1 với 2.

Kết quả:

             1
           /   \
          2     3
         / \   /
        5   7 8

Mảng: [1, 2, 3, 5, 7, 8]
~~~

### 4.2. Tăng khóa: sift-down

Nếu k' > k, phần tử trở nên lớn hơn. Quan hệ với cha vẫn hợp lệ vì trước đó cha ≤ k; tăng k chỉ làm nó lớn hơn. Vi phạm có thể xảy ra với một hoặc cả hai con.

Ta đổi phần tử với **con nhỏ hơn** nếu con ấy nhỏ hơn phần tử hiện tại. Lặp lại cho đến khi:

- Không còn con nhỏ hơn, hoặc
- Phần tử đi tới lá.

Phải chọn con nhỏ hơn trong hai con. Nếu chọn con lớn hơn, phần tử sau swap có thể vẫn lớn hơn con còn lại và heap order vẫn bị vi phạm.

~~~text
Trước khi tăng khóa gốc 2 thành 10:

             2
           /   \
          5     3
         / \   /
        9   7 8

Thay 2 -> 10, rồi sift-down:

             10
           /    \
          5      3
         / \    /
        9   7  8

Đổi 10 với con nhỏ hơn là 3:

              3
            /   \
           5     10
          / \    /
         9   7  8

Đổi tiếp 10 với con 8:

              3
            /   \
           5     8
          / \   /
         9   7 10

Mảng: [3, 5, 8, 9, 7, 10]
~~~

### 4.3. Khóa mới có thể tăng hoặc giảm

Nếu API cho phép đổi sang một giá trị bất kỳ, hãy so sánh khóa mới với khóa cũ:

- Với min-heap, khóa mới nhỏ hơn → sift-up.
- Khóa mới lớn hơn → sift-down.
- Khóa không đổi → không cần sửa.

Với max-heap, chiều xử lý đảo lại:

- Tăng khóa → sift-up.
- Giảm khóa → sift-down.

Không nên luôn gọi cả hai thao tác một cách máy móc. Chọn đúng hướng giúp code dễ kiểm tra và chỉ đi một đường.

## 5. Xóa phần tử ở vị trí bất kỳ

Xóa gốc trong min-heap chính là pop-min. Nhưng xóa một phần tử ở giữa mảng cần giữ cây hoàn chỉnh.

### 5.1. Chiến lược thay bằng phần tử cuối

Giả sử cần xóa khóa 5 ở chỉ số 1:

~~~text
Heap ban đầu:

             2
           /   \
          5     3
         / \   /
        9   7 8

Mảng: [2, 5, 3, 9, 7, 8]
~~~

Quy trình:

1. Lưu phần tử cần xóa.
2. Lấy phần tử cuối mảng.
3. Đưa phần tử cuối vào vị trí vừa xóa.
4. Bỏ phần tử cuối khỏi mảng.
5. Nếu phần tử thay thế vi phạm với cha, sift-up; nếu không, kiểm tra và sift-down.

Ví dụ:

~~~text
Xóa 5 ở chỉ số 1, đưa 8 vào chỗ trống:

             2
           /   \
          8     3
         / \
        9   7

Mảng: [2, 8, 3, 9, 7]

8 > con nhỏ hơn 3, nên sift-down:

             2
           /   \
          3     8
         / \
        9   7

Mảng: [2, 3, 8, 9, 7]
~~~

### 5.2. Vì sao chỉ cần chọn một hướng sửa?

Gọi x là phần tử cuối được đưa tới vị trí i; y là phần tử cũ tại vị trí i.

Trước khi xóa, heap hợp lệ nên:

\[
parent(i)\le y\le child(i)
\]

cho mọi con hiện có (nếu có).

- Nếu x nhỏ hơn cha mới, ta có thể vi phạm quan hệ với cha. Khi đó x cũng nhỏ hơn y, mà y không lớn hơn các con; do đó x không lớn hơn các con và hướng cần sửa là **sift-up**.
- Nếu x không nhỏ hơn cha, quan hệ với cha vẫn hợp lệ. Vi phạm chỉ có thể nằm ở quan hệ với các con; hướng cần sửa là **sift-down**.
- Nếu i là gốc, không có cha nên chỉ cần sift-down.
- Nếu i là lá, không có con; có thể không cần sift-down.

Vì thế, so sánh phần tử thay thế với cha giúp chọn đúng một hướng.

### 5.3. Xóa gốc, xóa lá và xóa nút giữa

- **Xóa gốc:** thay bằng phần tử cuối rồi sift-down.
- **Xóa lá cuối cùng:** chỉ pop khỏi mảng; không cần sửa heap order.
- **Xóa nút lá không ở cuối:** thay bằng phần tử cuối rồi kiểm tra hướng sửa; vị trí ấy có thể không còn là lá sau khi phần tử cuối được đưa tới.
- **Xóa nút giữa:** áp dụng quy tắc thay bằng phần tử cuối và sửa một đường.

Tất cả trường hợp đều giữ shape invariant vì sau khi pop, mảng vẫn liên tục và biểu diễn một cây nhị phân hoàn chỉnh.

## 6. Bảng độ phức tạp khi biết và không biết vị trí

Gọi n là số phần tử heap.

| Thao tác | Không biết vị trí | Đã biết chỉ số hiện tại |
| --- | --- | --- |
| Peek cực trị | O(1) | O(1) |
| Push | O(log n) | O(log n) |
| Pop cực trị | O(log n) | O(log n) |
| Tìm phần tử tùy ý | O(n) | O(1) để truy cập |
| Đổi khóa | O(n) tìm + O(log n) sửa | O(log n) |
| Xóa phần tử tùy ý | O(n) tìm + O(log n) sửa | O(log n) |

Biết chỉ số giúp giảm chi phí định vị từ O(n) xuống O(1), nhưng chỉ số phải là chỉ số **hiện tại**, không phải một con số lưu từ trước khi heap thay đổi.

### 6.1. Nếu có ID ổn định thì sao?

Trong ứng dụng, mỗi phần tử thường có một ID không đổi:

- job_id trong bộ lập lịch.
- vertex_id trong thuật toán đường đi ngắn.
- event_id trong hàng đợi sự kiện.
- request_id trong hệ thống xử lý tác vụ.

Ta có thể duy trì:

\[
position[id]=index\_in\_heap.
\]

Khi biết ID, tra dictionary để lấy chỉ số kỳ vọng O(1), rồi cập nhật/xóa trong O(log n).

## 7. Indexed priority queue: heap đi kèm bảng vị trí

Một **indexed priority queue** kết hợp:

1. Mảng heap lưu các cặp (priority, item_id).
2. Bảng băm position ánh xạ item_id → chỉ số hiện tại trong heap.

Ví dụ:

~~~text
heap:
index      0       1       2       3
         (2,A)   (5,B)   (3,C)   (9,D)

position:
A -> 0
B -> 1
C -> 2
D -> 3
~~~

Nếu đổi khóa của C, ta tra position[C] để tìm đúng vị trí. Nếu swap C với cha, hàm swap phải cập nhật cả hai mục trong bảng position.

### 7.1. Bất biến của bảng vị trí

Sau mọi thao tác công khai và trong mọi bước swap:

> Với mọi phần tử heap[i] có ID là id, position[id] phải bằng i.

Có thể viết theo hai chiều:

- Mỗi ID trong heap xuất hiện đúng một lần trong position.
- Với mỗi cặp (id, i) trong position, heap[i] phải chứa đúng ID đó.

Nếu heap có khóa ưu tiên trùng, ID vẫn phải duy nhất. Không dùng priority làm khóa của bảng vị trí vì nhiều phần tử có thể cùng priority.

### 7.2. Vì sao phải cập nhật map ở mỗi swap?

Giả sử heap đổi chỗ phần tử tại i và j:

~~~text
Trước:
heap[i] = (5, A)      position[A] = i
heap[j] = (9, B)      position[B] = j

Sau swap:
heap[i] = (9, B)      position[B] = i
heap[j] = (5, A)      position[A] = j
~~~

Nếu chỉ đổi chỗ trong mảng mà quên cập nhật position, lần đổi khóa tiếp theo theo ID A hoặc B sẽ sửa nhầm phần tử. Lỗi này thường khó phát hiện vì heap array vẫn có thể trông hợp lệ sau thao tác swap, nhưng bảng vị trí đã sai.

### 7.3. Không lưu chỉ số thô ở caller

Caller nên giữ item_id hoặc handle ổn định, rồi hỏi heap vị trí hiện tại. Nếu caller giữ số nguyên index từ trước, mọi swap có thể làm index đó trỏ sang phần tử khác.

Một handle có thể là ID nghiệp vụ duy nhất hoặc object token do heap cấp. Điều quan trọng là handle không đổi khi phần tử di chuyển trong mảng.

## 8. Cài đặt indexed min-heap bằng Python

Đoạn mã sau triển khai min-heap với:

- ID chuỗi duy nhất.
- Priority là số nguyên.
- Bảng position được cập nhật ở mọi swap.
- Hỗ trợ push, peek-min, pop-min, đổi priority và xóa theo ID.
- Khi hai priority bằng nhau, ID được dùng làm tiêu chí phụ để tạo thứ tự toàn phần ổn định theo giá trị ID.

### 8.1. Lớp IndexedMinHeap

~~~python
class IndexedMinHeap:
    def __init__(self):
        self.heap = []       # list[(priority, item_id)]
        self.position = {}   # item_id -> current array index

    def __len__(self):
        return len(self.heap)

    def __contains__(self, item_id):
        return item_id in self.position

    def _swap(self, i, j):
        if i == j:
            return

        self.heap[i], self.heap[j] = self.heap[j], self.heap[i]

        # Cập nhật vị trí của cả hai phần tử sau swap.
        self.position[self.heap[i][1]] = i
        self.position[self.heap[j][1]] = j

    def _sift_up(self, index):
        while index > 0:
            parent = (index - 1) // 2

            if self.heap[parent] <= self.heap[index]:
                break

            self._swap(parent, index)
            index = parent

    def _sift_down(self, index):
        size = len(self.heap)

        while True:
            left = 2 * index + 1
            right = left + 1
            smallest = index

            if left < size and self.heap[left] < self.heap[smallest]:
                smallest = left

            if right < size and self.heap[right] < self.heap[smallest]:
                smallest = right

            if smallest == index:
                break

            self._swap(index, smallest)
            index = smallest

    def push(self, item_id, priority):
        if item_id in self.position:
            raise ValueError("item_id đã tồn tại")

        index = len(self.heap)
        self.heap.append((priority, item_id))
        self.position[item_id] = index
        self._sift_up(index)

    def peek_min(self):
        if not self.heap:
            raise IndexError("peek từ heap rỗng")

        return self.heap[0]

    def _remove_at(self, index):
        removed = self.heap[index]
        last = self.heap.pop()

        del self.position[removed[1]]

        if index < len(self.heap):
            self.heap[index] = last
            self.position[last[1]] = index

            if index > 0:
                parent = (index - 1) // 2
                if self.heap[index] < self.heap[parent]:
                    self._sift_up(index)
                else:
                    self._sift_down(index)
            else:
                self._sift_down(index)

        return removed

    def pop_min(self):
        if not self.heap:
            raise IndexError("pop từ heap rỗng")

        return self._remove_at(0)

    def change_priority(self, item_id, new_priority):
        if item_id not in self.position:
            raise KeyError(item_id)

        index = self.position[item_id]
        old_entry = self.heap[index]
        new_entry = (new_priority, item_id)

        if new_entry == old_entry:
            return

        self.heap[index] = new_entry

        if new_entry < old_entry:
            self._sift_up(index)
        else:
            self._sift_down(index)

    def remove(self, item_id):
        if item_id not in self.position:
            raise KeyError(item_id)

        index = self.position[item_id]
        return self._remove_at(index)

    def validate(self):
        """Kiểm tra heap order và ánh xạ position hai chiều."""
        if len(self.heap) != len(self.position):
            return False

        for index, entry in enumerate(self.heap):
            priority, item_id = entry

            if self.position.get(item_id) != index:
                return False

            left = 2 * index + 1
            right = left + 1

            if left < len(self.heap) and self.heap[index] > self.heap[left]:
                return False

            if right < len(self.heap) and self.heap[index] > self.heap[right]:
                return False

        return True
~~~

### 8.2. Ví dụ thay đổi khóa và xóa

~~~python
pq = IndexedMinHeap()

pq.push("job-A", 8)
pq.push("job-B", 3)
pq.push("job-C", 5)
pq.push("job-D", 10)

assert pq.validate()
assert pq.peek_min() == (3, "job-B")

# job-A trở nên khẩn cấp hơn: priority giảm từ 8 xuống 2.
pq.change_priority("job-A", 2)

assert pq.validate()
assert pq.peek_min() == (2, "job-A")

# Xóa job-C dù nó không ở gốc.
removed = pq.remove("job-C")

assert removed == (5, "job-C")
assert "job-C" not in pq
assert pq.validate()

assert pq.pop_min() == (2, "job-A")
assert pq.pop_min() == (3, "job-B")
assert pq.pop_min() == (10, "job-D")
assert len(pq) == 0
~~~

Ví dụ này minh họa rằng caller chỉ cần giữ ID. Vị trí thật của phần tử có thể thay đổi sau mỗi lần sift, nhưng bảng position luôn trỏ tới vị trí hiện tại.

### 8.3. Trường hợp priority tăng

~~~python
pq = IndexedMinHeap()
pq.push("A", 1)
pq.push("B", 4)
pq.push("C", 2)
pq.push("D", 8)
pq.push("E", 6)

# A không còn ưu tiên cao nhất: tăng priority từ 1 lên 9.
pq.change_priority("A", 9)

assert pq.validate()
assert pq.peek_min() == (2, "C")
~~~

Vì đây là min-heap và priority của A tăng, A phải sift-down. Nếu dùng sift-up, heap có thể vẫn vi phạm với con.

### 8.4. Kiểm tra sau từng thao tác

Trong code thực tế, có thể gọi validate trong test hoặc debug sau mỗi thao tác:

~~~python
pq.push("new-job", 7)
assert pq.validate()

pq.change_priority("new-job", 0)
assert pq.validate()

pq.remove("job-B")
assert pq.validate()
~~~

Validator chạy O(n), nên không gọi sau mọi thao tác trong đường chạy production nếu cần hiệu năng cao. Nó hữu ích để phát hiện lỗi cập nhật map và heap order trong quá trình phát triển.

## 9. Chứng minh tính đúng đắn của thao tác

### 9.1. Sift-up

Giả sử trước khi đổi khóa, heap hợp lệ. Khi khóa tại i giảm, quan hệ với các con vẫn hợp lệ vì phần tử chỉ nhỏ hơn. Quan hệ có thể bị vi phạm với cha.

Mỗi lần swap với cha:

- Phần tử đang đi lên trở nên không nhỏ hơn cha mới phía trên nếu điều kiện dừng đúng.
- Nút bị đẩy xuống vị trí con vẫn không nhỏ hơn cha cũ vì trước swap nó là cha của phần tử nhỏ hơn.
- Các cây con không bị thay đổi nội bộ.

Khi dừng tại gốc hoặc khi cha ≤ phần tử, mọi quan hệ trên đường đi được khôi phục; các nhánh ngoài đường không đổi.

### 9.2. Sift-down

Khi khóa tại i tăng, quan hệ với cha vẫn hợp lệ. Chỉ quan hệ với các con có thể bị vi phạm.

Chọn con nhỏ hơn và swap:

- Nút được đẩy lên có khóa nhỏ nhất trong hai con, nên nó không lớn hơn con còn lại.
- Nút bị đẩy xuống tiếp tục được so sánh với các con ở mức kế tiếp.
- Các cây con không nằm trên đường đi không đổi.

Khi không còn con nhỏ hơn, heap order được khôi phục.

### 9.3. Xóa tùy ý

Xóa tại i rồi đưa phần tử cuối vào i giữ hình dạng cây hoàn chỉnh vì chỉ bỏ phần tử cuối cùng của mảng.

Phần tử thay thế có thể vi phạm với cha hoặc với con:

- Nếu nó nhỏ hơn cha, sift-up sửa quan hệ theo hướng lên.
- Nếu nó không nhỏ hơn cha, quan hệ với cha hợp lệ; nếu có vi phạm, nó nằm với con và sift-down sửa hướng xuống.

Chỉ một trong hai hướng cần thiết. Mỗi bước swap cập nhật position nên sau khi sửa xong, cả heap order lẫn bảng vị trí đều đúng.

### 9.4. Bất biến position

Ban đầu, push thêm phần tử vào cuối và ghi position tương ứng. Mỗi swap đổi hai phần tử và ghi lại đúng hai vị trí. Xóa loại ID khỏi map; nếu phần tử cuối thay thế phần tử bị xóa, map của ID thay thế được cập nhật sang chỉ số mới.

Theo quy nạp qua các thao tác, với mọi ID còn trong heap, position[id] luôn là chỉ số chính xác của phần tử ấy.

## 10. Khóa ưu tiên trùng nhau và danh tính phần tử

Priority có thể trùng. Ví dụ hai công việc cùng mức ưu tiên 5. Điều đó không có nghĩa chúng là cùng một phần tử.

### 10.1. Không dùng priority làm khóa vị trí

Nếu position là:

~~~python
position[priority] = index
~~~

thì phần tử thứ hai có cùng priority sẽ ghi đè vị trí phần tử thứ nhất. Xóa hoặc cập nhật một phần tử có thể tác động nhầm phần tử còn lại.

Bảng vị trí phải dùng **ID duy nhất**, không dùng priority có thể trùng.

### 10.2. ID là tie-breaker

Trong cài đặt ở mục 8, mỗi entry là tuple:

~~~python
(priority, item_id)
~~~

Python so sánh tuple theo thứ tự từ điển:

1. So priority.
2. Nếu bằng nhau, so item_id.

Điều này tạo thứ tự toàn phần miễn item_id có thể so sánh. Nó không bảo đảm FIFO giữa các phần tử cùng priority; nó chỉ quy định thứ tự phụ theo ID.

Nếu cần FIFO khi priority bằng nhau, dùng tuple:

~~~text
(priority, insertion_sequence, item_id)
~~~

Sequence tăng theo mỗi lần push; ID vẫn dùng để định vị và xóa. Không được tái sử dụng sequence theo cách làm mất thứ tự mong muốn.

### 10.3. Giá trị dữ liệu có thể trùng

Nếu hai tác vụ có cùng payload, vẫn có thể gán hai ID khác nhau:

~~~text
("task-101", priority=4, payload="send-email")
("task-205", priority=4, payload="send-email")
~~~

ID biểu diễn danh tính tác vụ; payload là nội dung. Tách hai khái niệm này giúp update/remove đúng một tác vụ mà không phải xóa tất cả phần tử có cùng giá trị.

## 11. Handle, index map và các chiến lược biết vị trí

Có nhiều cách để giữ tham chiếu tới phần tử trong heap.

### 11.1. Caller truyền index

Caller có thể truyền chỉ số hiện tại vào update/remove. Cách này đơn giản nhưng dễ lỗi:

- Index có thể trở nên cũ sau swap.
- Caller phải nhận thông báo mỗi khi phần tử di chuyển.
- Một index cũ có thể trỏ sang một phần tử hoàn toàn khác.

Chỉ dùng nếu cấu trúc quản lý index và caller có giao thức cập nhật rõ ràng.

### 11.2. Bảng băm ID → index

Đây là cách trong indexed heap:

- ID ổn định.
- Tra vị trí kỳ vọng O(1).
- Mỗi swap cập nhật hai entry.
- Update/remove hoàn tất O(log n).

Đổi lại, cần O(n) bộ nhớ phụ cho bảng map và phải duy trì invariant chặt chẽ.

### 11.3. Handle object

Một API có thể trả về handle khi push:

~~~python
handle = queue.push(priority=5, payload=job)
queue.change_priority(handle, 1)
queue.remove(handle)
~~~

Handle có thể chứa ID nội bộ hoặc token không thể đoán. Caller không cần biết index. Bên trong queue vẫn có thể dùng position map.

Nếu handle được tái sử dụng sau khi phần tử đã xóa, cần generation/version để tránh handle cũ vô tình trỏ tới phần tử mới có cùng slot.

### 11.4. Danh sách các index cho duplicate key

Nếu API bắt buộc định vị bằng một khóa không duy nhất, map có thể ánh xạ key tới tập các index. Nhưng khi phần tử swap, mọi cấu trúc index phụ phải được cập nhật. Việc chọn một phần tử cụ thể trong nhóm trùng cũng cần quy tắc rõ.

Trong đa số ứng dụng, ID duy nhất đơn giản và an toàn hơn việc dùng priority hoặc payload làm định danh.

## 12. Dùng heapq trong Python: lazy deletion

Thư viện heapq cung cấp các thao tác heap trên list, nhưng không có API built-in để tìm nhanh vị trí một item tùy ý và đổi priority tại chỗ.

Một cách thực tế là **lazy deletion**:

1. Giữ dictionary active ánh xạ ID tới phiên bản hiện hành.
2. Khi đổi priority, ghi phiên bản mới vào active và push entry mới vào heap.
3. Entry cũ vẫn nằm trong heap nhưng được đánh dấu stale vì không còn khớp active.
4. Khi pop, bỏ qua các entry stale cho tới khi gặp entry hiện hành.
5. Khi xóa, loại ID khỏi active; entry cũ sẽ bị bỏ qua khi tới lượt pop.

### 12.1. Ví dụ lazy invalidation

~~~python
import heapq
import itertools


class LazyPriorityQueue:
    def __init__(self):
        self.heap = []
        self.active = {}
        self.sequence = itertools.count()

    def add_or_update(self, item_id, priority):
        version = next(self.sequence)
        entry = (priority, version, item_id)

        self.active[item_id] = entry
        heapq.heappush(self.heap, entry)

    def remove(self, item_id):
        if item_id not in self.active:
            raise KeyError(item_id)

        del self.active[item_id]

    def pop_min(self):
        while self.heap:
            entry = heapq.heappop(self.heap)
            priority, version, item_id = entry

            if self.active.get(item_id) == entry:
                del self.active[item_id]
                return priority, item_id

        raise IndexError("pop từ priority queue rỗng")
~~~

Sequence làm cho tuple có thứ tự xác định ngay cả khi priority bằng nhau; item_id không cần được dùng để phá hòa khi sequence đã khác.

### 12.2. Ưu và nhược điểm

| Cách làm | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Indexed heap | Update/remove O(log n) sau tra ID; heap chỉ chứa phần tử hiện hành | Phải cập nhật map mỗi swap |
| Lazy deletion | Code ngắn; dùng trực tiếp heapq; không cần sửa vị trí trong heap | Entry cũ chiếm bộ nhớ và bị bỏ qua khi pop |
| Tìm tuyến tính rồi sửa | Dễ cài đặt | Update/remove O(n) do tìm phần tử |
| Cấu trúc có handle chuyên dụng | API tiện cho caller | Phụ thuộc thư viện và semantics handle |

Lazy deletion phù hợp khi số lần cập nhật không quá lớn hoặc việc cài indexed heap không đáng chi phí. Nếu một ID bị update liên tục mà không được pop, heap có thể tích tụ nhiều entry cũ. Có thể cần chiến lược rebuild/compaction khi tỷ lệ entry stale vượt ngưỡng.

### 12.3. Tránh tuple so sánh payload

Trong Python, nếu heap entry là (priority, payload) và hai priority bằng nhau, heapq sẽ thử so sánh payload. Nếu payload không hỗ trợ thứ tự, có thể phát sinh TypeError.

Thêm sequence duy nhất hoặc ID có thể so sánh vào tuple để bảo đảm các entry luôn có thứ tự xác định; không để phép so sánh rơi xuống một object payload tùy ý.

## 13. Các lỗi triển khai thường gặp

**Lỗi 1 — Nghĩ heap tìm phần tử tùy ý O(log n).** Heap không có bất biến thứ tự toàn cục; nếu không biết vị trí, phải tìm O(n).

**Lỗi 2 — Luôn sift-up sau khi đổi khóa.** Trong min-heap, tăng priority cần sift-down; chọn hướng dựa trên khóa mới so với khóa cũ.

**Lỗi 3 — Luôn sift-down sau khi đổi khóa.** Giảm priority có thể vi phạm với cha và cần sift-up.

**Lỗi 4 — Khi sift-down chọn con trái mặc định.** Phải chọn con nhỏ hơn trong hai con để sau swap, quan hệ với con còn lại vẫn hợp lệ.

**Lỗi 5 — Xóa phần tử giữa mảng bằng list.remove rồi bỏ qua sửa heap.** Cách xóa theo giá trị có thể O(n), và xóa trực tiếp làm hỏng shape/heap order nếu không thay bằng phần tử cuối và repair.

**Lỗi 6 — Thay bằng phần tử cuối nhưng không sửa heap order.** Phần tử thay thế có thể vi phạm với cha hoặc con.

**Lỗi 7 — Chỉ cập nhật một phía của position map.** Sau swap phải cập nhật vị trí của cả hai ID.

**Lỗi 8 — Không xóa ID khỏi map khi pop/remove.** Map giữ entry mồ côi; lần update sau có thể truy cập index không còn hợp lệ.

**Lỗi 9 — Dùng priority làm định danh.** Priority trùng là bình thường; cần ID riêng cho từng phần tử.

**Lỗi 10 — Caller giữ index cũ.** Index thay đổi sau sift; hãy giữ handle ổn định và tra vị trí hiện tại.

**Lỗi 11 — Cho phép cùng ID xuất hiện hai lần.** Map chỉ có thể ánh xạ một ID tới một vị trí; push phải từ chối ID đang tồn tại hoặc định nghĩa rõ semantics thay thế.

**Lỗi 12 — Lazy deletion không lọc entry stale.** Nếu pop trả entry cũ, queue có thể thực thi một tác vụ đã bị xóa hoặc đã đổi priority.

**Lỗi 13 — Không có tie-breaker.** Các entry cùng priority có thể khiến runtime cố so sánh payload không hỗ trợ thứ tự.

**Lỗi 14 — Không kiểm thử bảng vị trí.** Heap order có thể đúng nhưng map sai; cần kiểm tra cả hai bất biến độc lập.

## 14. Kiểm thử các tình huống biên

Với indexed heap, nên kiểm tra:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Peek/pop heap rỗng | Báo lỗi rõ ràng |
| Push ID đã tồn tại | Từ chối hoặc áp dụng semantics update đã công bố |
| Update ID không tồn tại | Báo KeyError |
| Remove ID không tồn tại | Báo KeyError |
| Update giảm priority | Phần tử có thể sift-up nhiều mức |
| Update tăng priority | Phần tử có thể sift-down nhiều mức |
| Update giữ nguyên priority | Heap và map không đổi |
| Remove root | Thay bằng cuối và sift-down |
| Remove leaf cuối | Chỉ pop và xóa map |
| Remove nút giữa | Thay bằng cuối, chọn hướng repair |
| Nhiều phần tử cùng priority | Vẫn định vị riêng bằng ID |
| Chỉ còn một phần tử | Pop xóa cả heap và map |

Một đoạn kiểm tra thêm:

~~~python
pq = IndexedMinHeap()

pq.push("only", 4)
assert pq.peek_min() == (4, "only")
assert pq.remove("only") == (4, "only")
assert len(pq) == 0
assert pq.position == {}
assert pq.validate()

pq.push("same-A", 7)
pq.push("same-B", 7)
assert pq.validate()
assert pq.remove("same-B") == (7, "same-B")
assert pq.validate()

pq.change_priority("same-A", 7)  # Không đổi khóa.
assert pq.validate()
~~~

Trong test lớn hơn, nên sinh chuỗi thao tác ngẫu nhiên gồm push, update, remove và pop; sau mỗi thao tác, kiểm tra:

- Heap order.
- position map khớp mảng.
- Tập ID trong heap đúng bằng tập ID đang hoạt động.
- Kết quả pop-min không giảm theo thứ tự priority (và tie-breaker nếu có).

## 15. Độ phức tạp và bộ nhớ

Với indexed min-heap gồm n phần tử:

| Thao tác | Chi phí |
| --- | --- |
| Peek min | O(1) |
| Push | O(log n) |
| Pop min | O(log n) |
| Tra vị trí theo ID | O(1) kỳ vọng |
| Change priority theo ID | O(log n) kỳ vọng tổng thể |
| Remove theo ID | O(log n) kỳ vọng tổng thể |
| Validate toàn bộ | O(n) |
| Bộ nhớ heap | O(n) |
| Bộ nhớ position map | O(n) |

Tra ID bằng dictionary có O(1) kỳ vọng; phần sift đi qua tối đa chiều cao heap là O(log n). Vì vậy update/remove theo ID có O(log n) kỳ vọng tổng thể, ngoài giả định về hash và equality của ID.

Nếu không có map hoặc handle, tìm ID trong mảng là O(n), nên update/remove tùy ý vẫn O(n) tổng thể dù bước repair chỉ O(log n).

## 16. Khi nào cần indexed heap?

Indexed heap hữu ích khi phần tử thường xuyên thay đổi priority hoặc bị hủy trước khi tới đầu hàng đợi:

- **Dijkstra:** khi tìm được đường đi tốt hơn tới một đỉnh, giảm distance và đưa đỉnh lên gần gốc heap. Indexed heap cho phép decrease-key theo vertex ID.
- **Lập lịch công việc:** tăng/giảm độ ưu tiên job theo trạng thái; hủy job cụ thể bằng job ID.
- **Mô phỏng sự kiện:** cập nhật thời điểm xảy ra hoặc hủy event theo event ID.
- **Hệ thống retry:** một tác vụ đổi thời điểm retry; cần tìm đúng tác vụ đang nằm trong queue.
- **Quản lý request:** cập nhật priority hoặc hủy request đang chờ.

Nếu ứng dụng chỉ thêm phần tử và liên tục lấy cực trị, heap thông thường là đủ. Nếu update/remove theo ID xảy ra thường xuyên, chi phí bảng vị trí thường đáng để đổi lấy thao tác O(log n).

## 17. Quy trình chọn cách cài đặt

Trước khi chọn heap thông thường, indexed heap hay lazy deletion, hãy trả lời:

1. **Có cần update priority sau khi push không?** Nếu không, heap thường là đủ.
2. **Có cần xóa một phần tử không ở gốc không?** Nếu có, cần biết vị trí hoặc chấp nhận tìm O(n).
3. **Mỗi phần tử có ID duy nhất không?** Nếu chưa, cấp ID/handle riêng.
4. **Caller có thể giữ handle ổn định không?** Ưu tiên handle thay cho index thô.
5. **Update/remove xảy ra thường xuyên đến mức nào?** Nhiều thao tác tùy ý thường phù hợp indexed heap.
6. **Có chấp nhận entry stale không?** Nếu có, lazy deletion với heapq có thể đơn giản hơn.
7. **Priority trùng được xử lý ra sao?** Chọn tie-breaker theo ID hoặc sequence.
8. **Có cần thứ tự FIFO khi hòa không?** Nếu có, đưa insertion sequence vào khóa so sánh.
9. **Bảng vị trí được cập nhật ở đâu?** Mọi swap phải đi qua một hàm chung có cập nhật map.
10. **Kiểm tra bất biến thế nào?** Test cả heap order lẫn position map sau từng thao tác.

Quy tắc lựa chọn:

- **Heap thường:** push và pop cực trị là chủ yếu.
- **Indexed heap:** cần update/remove theo ID với độ trễ O(log n).
- **Lazy deletion:** muốn tận dụng heapq và chấp nhận entry cũ được bỏ qua khi pop.
- **Tìm tuyến tính:** chỉ phù hợp dữ liệu nhỏ hoặc update/remove hiếm tới mức độ đơn giản quan trọng hơn hiệu năng.

## 18. Tổng kết

Heap nhị phân rất hiệu quả để lấy phần tử cực trị, nhưng không sắp xếp toàn bộ phần tử. Vì thế, **biết vị trí** là điều kiện quan trọng khi cần thay đổi khóa hoặc xóa phần tử tùy ý:

- Trong min-heap, giảm khóa cần **sift-up**; tăng khóa cần **sift-down**. Max-heap đảo chiều hai quy tắc này.
- Xóa phần tử ở vị trí i bằng cách thay nó bằng phần tử cuối, pop mảng, rồi chọn sift-up hoặc sift-down để khôi phục heap order.
- Nếu không biết vị trí, tìm phần tử tùy ý có thể tốn O(n), dù bước repair chỉ O(log n).
- Indexed heap duy trì bảng băm **ID → chỉ số hiện tại**. Mọi swap phải cập nhật cả hai vị trí; nhờ đó change/remove theo ID có O(log n) kỳ vọng tổng thể.
- ID phải duy nhất ngay cả khi nhiều phần tử có cùng priority. Tie-breaker cần được định nghĩa nếu ứng dụng yêu cầu thứ tự ổn định.
- Lazy deletion với heapq là phương án đơn giản hơn khi chấp nhận entry cũ nằm trong heap cho tới khi được bỏ qua.

Khi thiết kế hàng đợi ưu tiên, hãy xác định từ đầu liệu phần tử có cần được cập nhật hoặc hủy giữa chừng không. Nếu có, hãy chọn cách định danh và theo dõi vị trí phù hợp; một heap đúng thứ tự nhưng bảng vị trí sai vẫn có thể cập nhật nhầm phần tử và làm hỏng toàn bộ hàng đợi.
