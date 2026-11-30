# Lấy phần tử ưu tiên nhất bằng đẩy xuống

Trong **heap nhị phân** (*binary heap*), phần tử có độ ưu tiên cao nhất luôn nằm ở gốc. Với min-heap, đó là phần tử nhỏ nhất; với max-heap, đó là phần tử lớn nhất. Khi lấy phần tử này ra, ta phải khôi phục cấu trúc heap: đưa phần tử cuối mảng lên gốc rồi **đẩy xuống** (*sift-down*, còn gọi là heapify-down) cho đến khi bất biến thứ tự được khôi phục.

Bài thuộc chương **Heap và hàng đợi ưu tiên** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ tìm hiểu biểu diễn heap bằng mảng, thao tác extract-root, chọn đúng con có ưu tiên cao hơn, chứng minh bất biến của vòng lặp, cài đặt bằng Python với cả cách đổi chỗ và cách giữ một “lỗ”, phân tích độ phức tạp, xử lý phần tử bằng ưu tiên và các trường hợp biên. Trọng tâm là hiểu vì sao **chỉ đẩy xuống một đường từ gốc** là đủ để phục hồi heap sau khi lấy phần tử ưu tiên nhất.

## 1. Heap dùng để làm gì?

**Heap** là một cấu trúc cây gần hoàn chỉnh (*complete binary tree*) thỏa mãn quan hệ ưu tiên giữa cha và con. Heap thường được dùng để cài đặt **priority queue** (*hàng đợi ưu tiên*): phần tử được lấy ra theo độ ưu tiên thay vì thứ tự đến trước.

Ví dụ, một hệ thống xử lý tác vụ có thể ưu tiên:

- Sự kiện có thời điểm gần nhất.
- Công việc có mức khẩn cấp cao nhất.
- Đường đi có tổng chi phí tạm thời nhỏ nhất trong một thuật toán đồ thị.
- Phần tử lớn nhất hoặc nhỏ nhất trong một luồng dữ liệu.

Với một **min-heap**, phần tử nhỏ nhất luôn ở root. Với **max-heap**, phần tử lớn nhất ở root.

~~~text
Min-heap:                     Max-heap:

        2                           90
       / \                         /  \
      5   4                       70  80
     / \                         / \
    9   7                       20  30

Root là nhỏ nhất.              Root là lớn nhất.
~~~

Heap **không phải** một cây tìm kiếm nhị phân. Ta chỉ biết quan hệ giữa cha và con; không có quy tắc rằng mọi khóa bên trái nhỏ hơn mọi khóa bên phải. Vì vậy, heap rất phù hợp để lấy phần tử ưu tiên nhất, nhưng không phù hợp để tìm một khóa bất kỳ theo đường đi có thứ tự như BST.

## 2. Hai bất biến của heap

Một heap nhị phân cần giữ hai điều kiện độc lập:

1. **Hình dạng hoàn chỉnh:** mọi tầng, trừ có thể tầng cuối, được lấp đầy; tầng cuối được lấp từ trái sang phải.
2. **Bất biến heap:** cha có độ ưu tiên ít nhất ngang với mỗi con.

Với min-heap:

\[
key(parent)\le key(child)
\]

Với max-heap:

\[
key(parent)\ge key(child)
\]

Trong các công thức này, dấu bằng được phép. Hai phần tử có cùng khóa vẫn có thể nằm ở những vị trí khác nhau miễn là quan hệ cha–con hợp lệ.

**Hình dạng hoàn chỉnh** giúp heap có chiều cao O(log n). **Bất biến thứ tự** giúp phần tử ưu tiên nhất nằm ở gốc. Khi lấy root, ta cần giữ cả hai điều kiện.

## 3. Biểu diễn heap nhị phân bằng mảng

Do cây hoàn chỉnh không có khoảng trống giữa các nút, ta lưu các nút theo thứ tự từng tầng trong một mảng:

~~~text
Heap:

             2
           /   \
          5     4
         / \   /
        9   7  8

Mảng theo tầng:
index:  0  1  2  3  4  5
value: [2, 5, 4, 9, 7, 8]
~~~

Với chỉ số bắt đầu từ 0, tại vị trí i:

| Quan hệ | Công thức |
| --- | --- |
| Cha | (i − 1) // 2, nếu i > 0 |
| Con trái | 2i + 1 |
| Con phải | 2i + 2 |

Một nút có con trái khi 2*i + 1 < n; có con phải khi 2*i + 2 < n, với n là số phần tử hiện tại.

Ta không cần lưu các con trỏ left/right. Chỉ số mảng đã xác định vị trí cha và con, giúp việc đổi chỗ trong heap thực hiện trực tiếp.

## 4. Vì sao lấy root cần đẩy xuống?

Xét min-heap:

~~~text
             2
           /   \
          5     4
         / \   /
        9   7  8

Mảng: [2, 5, 4, 9, 7, 8]
~~~

Ta muốn lấy 2:

1. Lưu lại root để trả về.
2. Lấy phần tử cuối cùng (8) ra khỏi mảng.
3. Đưa 8 lên vị trí root.
4. Root có thể vi phạm heap vì 8 lớn hơn các con 5 và 4.
5. Đẩy 8 xuống để đưa phần tử có ưu tiên cao hơn lên trước.

~~~text
Sau khi đưa 8 lên root:

             8
           /   \
          5     4
         / \
        9   7

Chưa phải min-heap vì 8 > 4 và 8 > 5.
~~~

Ta không thể xóa root rồi dịch toàn bộ mảng như một danh sách, vì làm vậy vừa tốn O(n), vừa phá quan hệ chỉ số cha/con. Thay bằng phần tử cuối giữ hình dạng hoàn chỉnh; chỉ cần sửa bất biến thứ tự trên đường đi từ gốc xuống.

## 5. Chọn con nào khi đẩy xuống?

Trong min-heap, nếu nút hiện tại vi phạm với một hoặc cả hai con, ta phải đổi với **con nhỏ hơn** (con có ưu tiên cao hơn).

~~~text
             8
           /   \
          5     4

Chọn 4, không chọn 5.
~~~

Nếu đổi 8 với 5, ta có:

~~~text
             5
           /   \
          8     4
~~~

Heap vẫn sai vì 5 > 4. Do đó, việc chọn con nhỏ nhất là điều kiện cần để sau một lần đổi chỗ, nút được đưa lên không vi phạm với con còn lại.

Với max-heap thì đối xứng: chọn **con lớn hơn**. Quy tắc tổng quát là chọn **con có độ ưu tiên cao nhất trong các con hiện có**, rồi so với nút cha đang cần đẩy xuống.

Nếu chỉ có một con (thường là con trái ở tầng cuối), ta vẫn phải xét con đó. Không được giả định luôn tồn tại hai con.

## 6. Theo dõi một lần extract-min

Bắt đầu từ mảng:

~~~text
[2, 5, 4, 9, 7, 8]
~~~

Lấy 2 ra, đưa 8 lên đầu:

~~~text
[8, 5, 4, 9, 7]
~~~

**Bước 1:** hai con của vị trí 0 là 5 và 4. Chọn 4, đổi chỗ:

~~~text
[4, 5, 8, 9, 7]
~~~

**Bước 2:** vị trí 2 hiện không còn con nào thuộc heap (chỉ số 5 đã nằm ngoài heap vì n = 5). Không có con nào ưu tiên hơn 8, dừng.

Heap sau khi lấy 2:

~~~text
             4
           /   \
          5     8
         / \
        9   7

Mảng: [4, 5, 8, 9, 7]
~~~

Phần tử nhỏ nhất mới là 4 và bất biến min-heap được khôi phục.

## 7. Thuật toán đẩy xuống bằng cách đổi chỗ

Ta dùng sift_down(heap, i) để sửa cây con có gốc tại i, giả sử các cây con của i đã là heap:

~~~text
sift_down(heap, i, n):
    while i còn con trái:
        child = con trái

        nếu có con phải và con phải ưu tiên hơn con trái:
            child = con phải

        nếu heap[i] đã ưu tiên ít nhất ngang heap[child]:
            dừng

        đổi heap[i] với heap[child]
        i = child
~~~

Với min-heap, “ưu tiên hơn” nghĩa là giá trị nhỏ hơn. Với max-heap, “ưu tiên hơn” nghĩa là giá trị lớn hơn.

### Cài đặt Python cho min-heap

~~~python
def sift_down_min(heap, start=0):
    n = len(heap)
    i = start

    while True:
        left = 2 * i + 1
        right = left + 1

        if left >= n:
            break

        best = left
        if right < n and heap[right] < heap[left]:
            best = right

        if heap[i] <= heap[best]:
            break

        heap[i], heap[best] = heap[best], heap[i]
        i = best


heap = [8, 5, 4, 9, 7]
sift_down_min(heap)
assert heap == [4, 5, 8, 9, 7]
~~~

Trong ví dụ này, mảng ban đầu chỉ vi phạm tại root; hai cây con dưới vị trí 1 và 2 đã là min-heap. Hàm đẩy phần tử ở root xuống đúng vị trí.

## 8. Cài đặt extract-min đầy đủ

Thao tác lấy phần tử nhỏ nhất:

~~~python
def extract_min(heap):
    if not heap:
        raise IndexError("extract_min từ heap rỗng")

    minimum = heap[0]
    last = heap.pop()

    if heap:
        heap[0] = last
        sift_down_min(heap, 0)

    return minimum


heap = [2, 5, 4, 9, 7, 8]
assert extract_min(heap) == 2
assert heap == [4, 5, 8, 9, 7]
assert extract_min(heap) == 4
~~~

**Tại sao xử lý heap một phần tử đúng?** Nếu heap chỉ có một phần tử, pop() lấy nó ra và làm mảng rỗng. Nhánh kiểm tra heap còn phần tử không chạy, vì không còn root cần sửa. Phần tử đã lưu trong minimum vẫn được trả về đúng.

Hàm trên thay đổi mảng tại chỗ. Nếu cần giữ heap ban đầu, phải sao chép dữ liệu trước khi gọi hoặc cung cấp một API làm việc trên bản sao.

## 9. Đẩy xuống bằng kỹ thuật “lỗ” (hole method)

Cách đổi chỗ ở mỗi tầng thường ghi hai vị trí mảng: vị trí cha và vị trí con. Có thể giảm số lần ghi bằng cách **giữ phần tử cần đẩy xuống trong một biến tạm**, coi vị trí hiện tại là một “lỗ”.

Với min-heap:

1. Lưu item = heap[i].
2. Tìm con nhỏ hơn.
3. Nếu con nhỏ hơn item, chép con lên vị trí lỗ.
4. Di chuyển lỗ xuống vị trí con vừa lấy.
5. Lặp lại; cuối cùng đặt item vào lỗ cuối.

~~~text
Ban đầu:
             8
           /   \
          5     4

Giữ item = 8; lỗ ở root.

Chép 4 lên root:
             4
           /   \
          5    (lỗ)

Không có con tốt hơn 8 ở vị trí lỗ mới.
Đặt 8 vào lỗ:
             4
           /   \
          5     8
~~~

### Mã Python

~~~python
def sift_down_min_hole(heap, start=0):
    n = len(heap)
    item = heap[start]
    i = start

    while True:
        left = 2 * i + 1
        if left >= n:
            break

        right = left + 1
        best = left
        if right < n and heap[right] < heap[left]:
            best = right

        if item <= heap[best]:
            break

        heap[i] = heap[best]
        i = best

    heap[i] = item


def extract_min_hole(heap):
    if not heap:
        raise IndexError("extract_min từ heap rỗng")

    minimum = heap[0]
    last = heap.pop()

    if heap:
        heap[0] = last
        sift_down_min_hole(heap, 0)

    return minimum
~~~

Khi gọi sift_down_min_hole, heap phải có ít nhất một phần tử; hàm extract bảo đảm điều kiện đó trước khi gọi. Cách “lỗ” vẫn chọn con tốt hơn trong hai con, nhưng chỉ chép mỗi con lên một lần rồi ghi item đúng một lần ở cuối đường đi.

## 10. Vì sao không thể chọn con bất kỳ?

Xét min-heap có root 8, con trái 4 và con phải 5:

~~~text
             8
           /   \
          4     5
~~~

Nếu chọn con phải 5 để đổi chỗ:

~~~text
             5
           /   \
          4     8
~~~

Bất biến vẫn sai vì 5 > 4. Nếu chọn con trái 4:

~~~text
             4
           /   \
          8     5
~~~

Nút mới ở root là 4, nhỏ hơn cả hai con. Ta chỉ cần tiếp tục sửa cây con chứa 8. Vì vậy **chọn con ưu tiên cao hơn** vừa bảo đảm quan hệ tại vị trí mới, vừa giới hạn vùng còn có thể vi phạm xuống đúng một nhánh.

Với max-heap, nếu chọn con nhỏ hơn thay vì con lớn hơn, ta có thể để lại một con lớn hơn cha mới. Quy tắc chọn con phải khớp với comparator của heap.

## 11. Bất biến của vòng lặp sift-down

Xét min-heap và cách đổi chỗ. Trước mỗi vòng lặp:

1. Các cây con nằm dưới hai con của vị trí i là **min-heap hợp lệ**.
2. Mọi quan hệ cha–con ngoài đường từ vị trí ban đầu tới i vẫn hợp lệ.
3. Nếu còn vi phạm, nó chỉ có thể nằm giữa phần tử ở i và một trong các con trực tiếp.
4. Mọi phần tử được chọn để đưa lên là con nhỏ nhất trong các con hiện có.

Tại một bước:

- Nếu heap[i] <= heap[best], vì best là con nhỏ nhất, heap[i] nhỏ hơn hoặc bằng mọi con. Vị trí i hợp lệ và có thể dừng.
- Nếu heap[i] > heap[best], đổi chỗ i với best. Nút nhỏ hơn đi lên nên quan hệ tại i được khôi phục; phần tử lớn hơn đi xuống vị trí best, và chỉ vị trí đó có thể còn vi phạm với con của nó.

Mỗi bước di chuyển i xuống đúng một tầng. Khi i không còn con, hoặc phần tử đã nhỏ hơn/equal con ưu tiên nhất, không còn vi phạm. Vì thế khi kết thúc, toàn bộ cây con gốc ban đầu là min-heap.

Đối với hole method, lập luận tương tự: mỗi lần chép con tốt hơn lên lỗ, vị trí vừa lấp trở nên hợp lệ; lỗ mới là vị trí duy nhất có thể cần sửa. Cuối cùng item được đặt vào vị trí không lớn hơn con tốt nhất, nên bất biến được khôi phục.

## 12. Vì sao chỉ cần đẩy xuống một đường?

Khi lấy root:

- Các nút con và toàn bộ hậu duệ của chúng vẫn giữ quan hệ heap như trước.
- Phần tử cuối được đưa lên root.
- Chỉ các quan hệ giữa phần tử mới ở root và hai cây con có thể sai.

Khi đổi nó với con ưu tiên cao hơn, cây con còn lại không bị thay đổi. Cây con được chọn vẫn là heap bên trong; phần tử cũ ở cha đi xuống và chỉ có thể sai với con của vị trí mới.

Vì vậy mỗi lần sửa chỉ tạo ra **một vị trí vi phạm tiếp theo**, không tạo ra hai cây con cần sửa độc lập. Đường đi tiếp tục xuống một nhánh cho tới khi dừng.

Đây là lý do sift-down có thời gian theo **chiều cao cây O(log n)** thay vì phải duyệt lại toàn bộ n phần tử.

## 13. Đẩy xuống cho max-heap

Max-heap chỉ đổi quan hệ so sánh:

- Chọn con lớn hơn.
- Nếu cha đã lớn hơn hoặc bằng con lớn nhất, dừng.
- Nếu cha nhỏ hơn, đổi/chuyển con lớn nhất lên.

~~~python
def sift_down_max(heap, start=0):
    n = len(heap)
    i = start

    while True:
        left = 2 * i + 1
        right = left + 1

        if left >= n:
            break

        best = left
        if right < n and heap[right] > heap[left]:
            best = right

        if heap[i] >= heap[best]:
            break

        heap[i], heap[best] = heap[best], heap[i]
        i = best


def extract_max(heap):
    if not heap:
        raise IndexError("extract_max từ heap rỗng")

    maximum = heap[0]
    last = heap.pop()

    if heap:
        heap[0] = last
        sift_down_max(heap)

    return maximum


heap = [90, 70, 80, 20, 30, 60]
assert extract_max(heap) == 90
assert heap[0] == 80
~~~

Không nên tạo hai phiên bản min/max rồi sửa một vài phép so sánh rời rạc mà quên đổi điều kiện dừng hoặc phép chọn con. Comparator giúp gom logic ưu tiên vào một nơi và giảm nguy cơ sai khác giữa các phiên bản.

## 14. Cài đặt tổng quát bằng comparator ưu tiên

Ta định nghĩa higher(a, b) trả True nếu a có ưu tiên cao hơn b. Với min-heap, higher(a, b) tương đương a < b; với max-heap, tương đương a > b.

~~~python
def sift_down(heap, start, higher):
    n = len(heap)
    item = heap[start]
    i = start

    while True:
        left = 2 * i + 1
        if left >= n:
            break

        right = left + 1
        best = left

        if right < n and higher(heap[right], heap[left]):
            best = right

        if not higher(heap[best], item):
            break

        heap[i] = heap[best]
        i = best

    heap[i] = item
~~~

Ví dụ:

~~~python
min_higher = lambda a, b: a < b
max_higher = lambda a, b: a > b

min_values = [8, 5, 4, 9, 7]
sift_down(min_values, 0, min_higher)
assert min_values[0] == 4

max_values = [20, 70, 60, 10, 30]
sift_down(max_values, 0, max_higher)
assert max_values[0] == 70
~~~

Comparator cần tạo ra thứ tự ưu tiên nhất quán. Nếu higher(a,b) và higher(b,a) cùng đúng, hoặc quan hệ so sánh thay đổi trong khi phần tử đang nằm trong heap, bất biến heap không còn được xác định rõ.

## 15. Lấy phần tử ưu tiên nhất trong priority queue

Priority queue cung cấp một giao diện trừu tượng:

| Thao tác | Ý nghĩa | Heap nhị phân |
| --- | --- | --- |
| push/insert | Thêm phần tử | O(log n) |
| peek/top | Xem phần tử ưu tiên nhất, không xóa | O(1) |
| pop/extract | Lấy và xóa phần tử ưu tiên nhất | O(log n) |
| is_empty | Kiểm tra rỗng | O(1) |
| size | Số phần tử | O(1) nếu lưu bộ đếm hoặc lấy độ dài mảng |

Phép lấy ưu tiên nhất thường được gọi là pop, extract_min hoặc extract_max, tùy loại heap. Cả hai cách đều thực hiện cùng chuỗi: **lưu root → lấy phần tử cuối → thay root → sift-down**.

~~~python
class MinPriorityQueue:
    def __init__(self):
        self.data = []

    def __len__(self):
        return len(self.data)

    def is_empty(self):
        return not self.data

    def peek(self):
        if not self.data:
            raise IndexError("peek từ priority queue rỗng")
        return self.data[0]

    def push(self, item):
        self.data.append(item)
        i = len(self.data) - 1
        while i > 0:
            parent = (i - 1) // 2
            if self.data[parent] <= self.data[i]:
                break
            self.data[parent], self.data[i] = (
                self.data[i], self.data[parent]
            )
            i = parent

    def pop(self):
        return extract_min(self.data)
~~~

Trong lớp ví dụ này, extract_min là hàm ở mục 8 và thay đổi trực tiếp mảng data. push dùng sift-up để chèn; pop dùng sift-down để lấy root.

## 16. Phần tử có cùng độ ưu tiên và tính ổn định

Heap tiêu chuẩn **không bảo đảm ổn định** (*stable*). Nếu hai phần tử có cùng độ ưu tiên, heap có thể lấy phần tử đến sau trước phần tử đến trước, tùy cách sắp xếp và các lần đổi chỗ.

Nếu cần giữ thứ tự đến trước khi ưu tiên bằng nhau, hãy thêm một **sequence number** tăng dần:

~~~python
from dataclasses import dataclass


@dataclass
class Entry:
    priority: int
    sequence: int
    payload: object


def entry_higher(a, b):
    if a.priority != b.priority:
        return a.priority < b.priority
    return a.sequence < b.sequence
~~~

Với min-priority queue, priority nhỏ hơn được lấy trước; nếu bằng nhau, sequence nhỏ hơn (được thêm sớm hơn) được lấy trước. Khi so sánh, chỉ so priority rồi sequence, không cần so payload.

Một thiết kế khác là lưu tuple (priority, sequence, payload) và bảo đảm phần tử so sánh dừng ở sequence trước khi phải so payload. Sequence duy nhất giúp tránh lỗi khi payload không thể so sánh.

## 17. Chi phí thời gian và bộ nhớ

Với heap nhị phân có n phần tử, chiều cao của cây hoàn chỉnh là O(log n).

Trong extract:

1. Đọc root: O(1).
2. Pop phần tử cuối mảng: O(1) khấu hao.
3. Gán phần tử cuối lên root: O(1).
4. Sift-down đi tối đa một đường từ gốc tới lá: O(log n).

Vì vậy:

| Thao tác | Thời gian |
| --- | --- |
| Peek root | O(1) |
| Lấy root, không sửa heap | O(1) để đọc |
| Extract-min/extract-max | **O(log n)** worst-case |
| Một bước sift-down | O(1) |
| Toàn bộ sift-down | O(log n) |

Sift-down tại chỗ dùng một số biến tạm, không tạo cấu trúc phụ theo n, nên **bộ nhớ phụ O(1)**. Nếu trả phần tử ra ngoài, phần tử đó thuộc kết quả của API chứ không phải vùng nhớ phụ của thuật toán.

Nếu lấy liên tiếp n phần tử, tổng chi phí là **O(n log n)**. Đó là cơ sở để heapsort tạo thứ tự bằng cách lặp extract, nhưng heapsort có thể sắp xếp tại chỗ theo biến thể thích hợp.

## 18. Heapify toàn mảng và extract nhiều lần

Nếu có một mảng chưa phải heap, ta có thể xây dựng heap bằng **bottom-up heapify**:

~~~python
def build_min_heap(values):
    heap = list(values)
    # Nút trong cuối cùng là (n // 2) - 1.
    for i in range(len(heap) // 2 - 1, -1, -1):
        sift_down_min_hole(heap, i)
    return heap


heap = build_min_heap([9, 4, 7, 1, 3, 6, 2])
assert heap[0] == 1
~~~

Bottom-up heapify có thời gian **O(n)**, không phải O(n log n). Trực giác: phần lớn nút nằm gần lá và chỉ có thể đi xuống rất ít tầng; chỉ một số ít nút gần gốc cần sift-down dài.

Nếu sau đó extract toàn bộ n phần tử, chi phí thêm O(n log n). Heapify và extract là hai giai đoạn khác nhau:

- **Build heap:** O(n).
- **Lấy tất cả theo ưu tiên:** O(n log n).

## 19. Kiểm thử và các lỗi thường gặp

### Các ca kiểm thử cần có

~~~python
# Rỗng.
empty = []
try:
    extract_min(empty)
except IndexError:
    pass
else:
    raise AssertionError("Phải báo lỗi khi extract heap rỗng")

# Một phần tử.
one = [42]
assert extract_min(one) == 42
assert one == []

# Hai phần tử.
two = [2, 5]
assert extract_min(two) == 2
assert two == [5]

# Nhiều phần tử.
values = [9, 4, 7, 1, 3, 6, 2]
heap = build_min_heap(values)
ordered = [extract_min(heap) for _ in range(len(heap))]
assert ordered == sorted(values)

# Khóa bằng nhau.
duplicates = build_min_heap([4, 2, 2, 7, 2, 4])
ordered = [extract_min(duplicates) for _ in range(len(duplicates))]
assert ordered == [2, 2, 2, 4, 4, 7]
~~~

Đoạn kiểm thử trên minh họa cách gọi; khi đưa vào một tệp thực thi, các hàm sift_down_min_hole, extract_min và build_min_heap phải được định nghĩa trước đó.

### Bảng lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Thay root bằng một phần tử bất kỳ | Có thể phá hình dạng hoàn chỉnh và nhiều quan hệ heap | Dùng phần tử cuối mảng |
| Quên giảm kích thước trước khi sift-down | Xem phần tử cuối cũ như một con vẫn thuộc heap | Pop cuối trước, dùng n mới |
| Luôn chọn con trái | Có thể để con phải ưu tiên hơn cha mới | Chọn con ưu tiên hơn trong các con hiện có |
| Giả định luôn có hai con | Truy cập vượt chỉ số ở tầng cuối | Kiểm tra left và right riêng |
| So sánh sai chiều ở max-heap | Đẩy phần tử theo thứ tự min | Comparator phải khớp loại heap |
| Dừng khi cha chỉ tốt hơn một con | Con còn lại có thể ưu tiên hơn cha | So với con tốt nhất |
| Dùng chỉ số sai cho mảng 0-based | Đi sai quan hệ cha/con | left = 2*i+1, right = 2*i+2 |
| Quên trường hợp heap một phần tử | Gán root vào mảng rỗng hoặc lỗi index | Chỉ thay root và sift-down nếu mảng còn phần tử |
| Nghĩ heap giữ thứ tự toàn phần | Tìm khóa bất kỳ không hiệu quả | Nhớ heap chỉ đảm bảo cha–con |
| Giả định phần tử cùng ưu tiên luôn FIFO | Kết quả không ổn định | Thêm sequence number |
| Sửa priority của phần tử tại chỗ | Heap có thể mất bất biến | Cập nhật bằng API hỗ trợ hoặc xóa/chèn lại |
| Dùng sort sau mỗi lần insert | Tốn O(n log n) mỗi lần hoặc hơn | Dùng push O(log n), extract O(log n) |

### Câu hỏi tự kiểm tra

1. Vì sao heap nhị phân có thể được lưu trong mảng mà không cần con trỏ trái/phải?
2. Với chỉ số i trong mảng 0-based, công thức con trái, con phải và cha là gì?
3. Vì sao extract-root thay root bằng phần tử cuối?
4. Trong min-heap, vì sao phải chọn con nhỏ hơn trước khi đổi chỗ?
5. Nếu nút chỉ có con trái, sift-down xử lý thế nào?
6. Nêu bất biến của vòng lặp sift-down và giải thích vì sao chỉ một nhánh còn có thể vi phạm.
7. Hole method khác swap method ở số lần ghi mảng như thế nào?
8. Max-heap thay đổi điều kiện chọn con và điều kiện dừng ra sao?
9. Vì sao extract có thời gian O(log n), còn peek chỉ O(1)?
10. Tại sao bottom-up heapify có thể chạy trong O(n)?
11. Heap có ổn định khi hai phần tử cùng priority không? Cách giữ FIFO khi bằng nhau?
12. Nếu thay đổi priority của một phần tử đang ở giữa heap mà không sửa cấu trúc, điều gì có thể xảy ra?
13. Lấy toàn bộ n phần tử bằng extract có tổng chi phí bao nhiêu?

## 20. Quy trình thực hiện extract và ghi nhớ

Khi cài đặt lấy phần tử ưu tiên nhất:

1. **Xác định loại heap:** min-heap hay max-heap, hoặc comparator ưu tiên tùy chỉnh.
2. **Kiểm tra rỗng:** quy định API trả lỗi hay sentinel khi không có phần tử.
3. **Lưu root:** đây là phần tử sẽ trả về.
4. **Pop phần tử cuối:** duy trì hình dạng hoàn chỉnh.
5. **Nếu heap còn phần tử:** đưa phần tử cuối lên root.
6. **Sift-down:** chọn con ưu tiên hơn, so với item đang đẩy xuống và đi tiếp đúng một nhánh.
7. **Dừng đúng điều kiện:** item đã ưu tiên ít nhất ngang con tốt nhất hoặc không còn con.
8. **Kiểm tra bất biến:** mọi cha phải có ưu tiên ít nhất ngang các con; số phần tử giảm đúng một.

**Ghi nhớ:** lấy phần tử ưu tiên nhất trong heap nhị phân gồm **lưu root → lấy phần tử cuối → đưa phần tử cuối lên root → đẩy xuống**. Trong min-heap phải chọn con nhỏ hơn; trong max-heap phải chọn con lớn hơn. Mỗi bước chỉ chuyển vị trí vi phạm xuống một tầng, nên sift-down mất **O(log n) thời gian và O(1) bộ nhớ phụ**. Heap chỉ bảo đảm thứ tự cha–con, không giữ toàn bộ phần tử theo thứ tự; nếu cần FIFO giữa các phần tử cùng ưu tiên, hãy thêm sequence number vào khóa so sánh.
