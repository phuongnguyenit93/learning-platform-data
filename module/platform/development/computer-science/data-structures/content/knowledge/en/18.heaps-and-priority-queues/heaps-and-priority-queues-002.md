# Min-heap, max-heap và bất biến thứ tự bộ phận

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Heap và hàng đợi ưu tiên

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **bất biến cấu trúc** của heap (cây nhị phân hoàn chỉnh) với **bất biến thứ tự bộ phận**.
2. Phát biểu đúng quy tắc của **min-heap** và **max-heap**.
3. Giải thích vì sao heap chỉ bảo đảm quan hệ giữa cha và con, không sắp xếp toàn bộ mảng.
4. Biểu diễn heap bằng mảng và tính chỉ số cha, con trái, con phải.
5. Mô tả peek, push, pop, sift_up, sift_down và dựng heap bottom-up.
6. Phân tích thời gian O(1), O(log n), O(n) của các thao tác và chứng minh vì sao build-heap là O(n).
7. Chọn min-heap hoặc max-heap cho hàng đợi ưu tiên và xử lý trường hợp khóa ưu tiên trùng nhau.

## 1. Vì sao cần heap?

Một hệ thống xử lý công việc có nhiều tác vụ đang chờ. Mỗi tác vụ có một mức ưu tiên; hệ thống cần lấy tác vụ ưu tiên cao nhất tiếp theo. Nếu mỗi lần phải quét toàn bộ danh sách để tìm phần tử tốt nhất, một lần lấy phần tử tốn O(n).

**Heap nhị phân (binary heap)** tổ chức dữ liệu sao cho phần tử tốt nhất luôn nằm ở gốc:

- **Min-heap:** phần tử có khóa nhỏ nhất nằm ở gốc.
- **Max-heap:** phần tử có khóa lớn nhất nằm ở gốc.

Ta có thể đọc phần tử ở gốc trong O(1), thêm phần tử mới trong O(log n), và lấy phần tử ở gốc ra trong O(log n).

Ví dụ, nếu số nhỏ hơn có nghĩa là ưu tiên cao hơn, hàng đợi:

~~~text
Tác vụ:       A    B    C    D
Ưu tiên:      8    2    5    3
~~~

Min-heap sẽ cho phép lấy tác vụ có ưu tiên 2 trước, sau đó đến 3, 5, 8 (nếu không có cập nhật ưu tiên xen giữa).

**Heap phù hợp khi ta thường xuyên cần phần tử nhỏ nhất/lớn nhất**, nhưng không cần duy trì toàn bộ dữ liệu theo thứ tự đã sắp xếp.

## 2. Hai bất biến khác nhau của heap

Một binary heap cần thỏa **hai điều kiện độc lập**.

### 2.1. Bất biến cấu trúc: cây nhị phân hoàn chỉnh

Heap nhị phân có hình dạng của một **complete binary tree**:

- Mọi tầng, trừ tầng cuối, đều đầy đủ.
- Tầng cuối được điền từ trái sang phải, không có khoảng trống ở giữa.

Ví dụ hợp lệ:

~~~text
            1
          /   \
         3     2
        / \   /
       7   6 5
~~~

Ví dụ không hợp lệ:

~~~text
            1
          /   \
         3     2
          \   /
           6 5
~~~

Ở hình thứ hai, vị trí con trái của 3 bị bỏ trống nhưng lại có con phải; tầng cuối không được điền liên tục từ trái sang phải.

Tính chất hoàn chỉnh giúp chiều cao heap có O(log n), và cho phép lưu cây trong **mảng liên tục** mà không cần các con trỏ trái/phải.

### 2.2. Bất biến thứ tự bộ phận: cha không kém ưu tiên hơn con

Trong **min-heap**, với mọi nút con:

~~~text
key(parent) <= key(child)
~~~

Trong **max-heap**:

~~~text
key(parent) >= key(child)
~~~

Ví dụ min-heap:

~~~text
             1
           /   \
          3     2
         / \   /
        7   6 5
~~~

Ví dụ max-heap:

~~~text
             9
           /   \
          6     8
         / \   /
        2   4 7
~~~

Hai điều kiện cấu trúc và thứ tự đều cần thiết:

- Cây hoàn chỉnh nhưng cha-con sai thứ tự thì không phải heap.
- Các khóa có quan hệ cha-con đúng nhưng cây không hoàn chỉnh thì không phải **binary heap** theo mô hình đang học.

## 3. “Thứ tự bộ phận” nghĩa là gì?

Min-heap chỉ yêu cầu **mỗi cha nhỏ hơn hoặc bằng các con trực tiếp**. Từ quan hệ này, theo đường đi từ root, ta suy ra một tổ tiên không lớn hơn hậu duệ của nó. Nhưng giữa hai nút ở hai nhánh khác nhau, heap không quy định thứ tự.

Xét:

~~~text
             1
           /   \
          4     2
         / \   / \
        9   6 7   3
~~~

Đây là min-heap hợp lệ vì:

- 1 ≤ 4 và 1 ≤ 2.
- 4 ≤ 9 và 4 ≤ 6.
- 2 ≤ 7 và 2 ≤ 3.

Nhưng:

- 4 lớn hơn 2: không vấn đề gì, vì chúng là anh em.
- 9 lớn hơn 3: cũng không vi phạm, vì hai nút ở hai nhánh khác nhau.
- Mảng biểu diễn heap không nhất thiết tăng dần từ trái sang phải.

### 3.1. Heap không phải BST

Trong BST, mọi khóa ở cây con trái nhỏ hơn nút và mọi khóa ở cây con phải lớn hơn nút (với quy ước khóa phân biệt). Trong min-heap, con trái và con phải đều có thể lớn hơn cha, và không có quan hệ thứ tự bắt buộc giữa hai cây con.

| Cấu trúc | Bất biến thứ tự | Phần tử cực trị |
| --- | --- | --- |
| **Min-heap** | Cha ≤ con | Nhỏ nhất ở root |
| **Max-heap** | Cha ≥ con | Lớn nhất ở root |
| **BST** | Toàn bộ cây trái < nút < toàn bộ cây phải | Min ở nút trái nhất, max ở nút phải nhất |

### 3.2. Muốn lấy phần tử nhỏ thứ hai thì sao?

Trong min-heap có **khóa phân biệt**, root là phần tử nhỏ nhất và phần tử nhỏ thứ hai phải nằm trong **một trong hai con trực tiếp của root**, vì mọi nút sâu hơn đều có một tổ tiên là một trong hai con đó và không thể nhỏ hơn tổ tiên.

Do đó, phần tử nhỏ thứ hai là min của các con root đang tồn tại (nếu heap có ít nhất hai nút). Khi cho phép khóa trùng, một hậu duệ có thể bằng root và trở thành phần tử thứ hai theo thứ tự đa tập; khi ấy không thể chỉ xét hai con trực tiếp để tìm phần tử thứ hai theo vị trí. Phần tử nhỏ thứ ba cũng cần xét thêm các ứng viên.

## 4. Biểu diễn heap bằng mảng

Vì cây hoàn chỉnh không có khoảng trống giữa các vị trí, ta lưu các nút theo thứ tự **tầng (level order)** trong mảng.

~~~text
             1
           /   \
          3     2
         / \   /
        7   6 5

Mảng:
index:  0  1  2  3  4  5
value: [1, 3, 2, 7, 6, 5]
~~~

Với chỉ số bắt đầu từ 0, nút ở index i có:

~~~text
parent(i) = (i - 1) // 2       nếu i > 0
left(i)   = 2*i + 1
right(i)  = 2*i + 2
~~~

Nếu dùng chỉ số bắt đầu từ 1:

~~~text
parent(i) = i // 2
left(i)   = 2*i
right(i)  = 2*i + 1
~~~

Trong bài này, mọi ví dụ code dùng **0-based indexing**.

### 4.1. Tính chỉ số trên ví dụ

Với mảng [1, 3, 2, 7, 6, 5]:

| Index i | Giá trị | Parent index | Left index | Right index |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 1 | Không có | 1 | 2 |
| 1 | 3 | 0 | 3 | 4 |
| 2 | 2 | 0 | 5 | 6 (ngoài mảng) |
| 3 | 7 | 1 | 7 | 8 (ngoài mảng) |
| 4 | 6 | 1 | 9 | 10 (ngoài mảng) |
| 5 | 5 | 2 | 11 | 12 (ngoài mảng) |

Một index con tồn tại khi nó nhỏ hơn len(heap). Không cần lưu con trỏ null cho các vị trí không tồn tại.

### 4.2. Vì sao chiều cao là O(log n)?

Một cây nhị phân hoàn chỉnh có chiều cao xấp xỉ log₂(n). Mỗi tầng đầy đủ chứa số nút gấp đôi tầng trước:

~~~text
Tầng 0: 1 nút
Tầng 1: 2 nút
Tầng 2: 4 nút
...
Tầng h: tối đa 2^h nút
~~~

Tổng số nút sau h tầng tăng theo cấp số nhân. Vì vậy, độ sâu lớn nhất là O(log n). Đây là cơ sở để các thao tác chỉ đi dọc một đường root-lá có thời gian O(log n).

## 5. Bất biến heap được duy trì như thế nào?

Xét min-heap:

~~~text
             2
           /   \
          5     4
         / \   /
        9   8 7
~~~

Nếu thêm khóa 1 vào cuối mảng, ta có:

~~~text
             2
           /   \
          5     4
         / \   / \
        9   8 7   1
~~~

Cấu trúc vẫn là cây hoàn chỉnh vì phần tử mới được thêm vào vị trí trống tiếp theo ở tầng cuối. Nhưng bất biến thứ tự bị vi phạm: 1 nhỏ hơn cha 4.

Ta phải đưa 1 lên bằng cách **đổi chỗ với cha khi nó nhỏ hơn cha**. Lặp lại đến khi không còn vi phạm hoặc đã lên root.

~~~text
Sau lần đổi đầu:

             2
           /   \
          5     1
         / \   / \
        9   8 7   4

Sau lần đổi tiếp:

             1
           /   \
          5     2
         / \   / \
        9   8 7   4
~~~

Đây là thao tác **sift-up** (còn gọi là bubble-up).

Khi lấy root ra, ta làm ngược lại:

1. Lưu phần tử root để trả về.
2. Đưa phần tử cuối mảng lên root.
3. Nếu root mới lớn hơn một trong các con, đổi với con nhỏ hơn.
4. Lặp xuống đến khi không còn vi phạm.

Đây là **sift-down** (còn gọi là bubble-down).

## 6. Sift-up: sửa heap từ lá đi lên

Với min-heap, tại index i:

1. Tính parent = (i−1)//2.
2. Nếu heap[i] không nhỏ hơn heap[parent], dừng.
3. Nếu nhỏ hơn, đổi chỗ hai phần tử và tiếp tục tại parent.

Với max-heap, đổi điều kiện so sánh: dừng khi phần tử con không lớn hơn cha.

~~~python
def sift_up_min(data, index):
    while index > 0:
        parent = (index - 1) // 2
        if data[parent] <= data[index]:
            break
        data[parent], data[index] = data[index], data[parent]
        index = parent
~~~

### 6.1. Vì sao chỉ cần đi lên một đường?

Khi thêm phần tử mới, mọi quan hệ cha-con khác vẫn đúng vì không có giá trị cũ nào thay đổi vị trí. Chỉ cạnh nối phần tử mới với cha của nó có thể sai.

Sau khi đổi phần tử mới với cha:

- Nút vừa đổi xuống dưới là cha cũ. Quan hệ với các con cũ của cha vẫn hợp lệ vì giá trị của cha cũ không đổi khi xét các con ấy.
- Nút mới đi lên. Chỉ quan hệ với cha mới của nó còn có thể sai.

Vì vậy, ta chỉ cần tiếp tục trên đường từ vị trí ban đầu lên root.

### 6.2. Độ phức tạp

Sift-up đi qua tối đa chiều cao heap, là O(log n). Mỗi bước thực hiện một phép so sánh và tối đa một lần đổi chỗ.

## 7. Sift-down: sửa heap từ root đi xuống

Sau khi bỏ root và đưa phần tử cuối lên đầu, bất biến chỉ có thể sai tại root mới. Các cây con trái/phải vẫn là heap hợp lệ.

Với min-heap, tại index i:

1. Tính chỉ số con trái và con phải.
2. Chọn **con có khóa nhỏ nhất** trong các con tồn tại.
3. Nếu cha không lớn hơn con nhỏ nhất, dừng.
4. Nếu cha lớn hơn con nhỏ nhất, đổi chỗ rồi tiếp tục ở vị trí con vừa chọn.

~~~python
def sift_down_min(data, index):
    n = len(data)

    while True:
        left = 2 * index + 1
        right = 2 * index + 2
        smallest = index

        if left < n and data[left] < data[smallest]:
            smallest = left

        if right < n and data[right] < data[smallest]:
            smallest = right

        if smallest == index:
            break

        data[index], data[smallest] = data[smallest], data[index]
        index = smallest
~~~

### 7.1. Vì sao phải chọn con nhỏ hơn?

Giả sử:

~~~text
          1
        /   \
       3     2
~~~

Nếu thay root bằng 4, cả hai cạnh đều vi phạm:

~~~text
          4
        /   \
       3     2
~~~

Nếu đổi 4 với con trái 3:

~~~text
          3
        /   \
       4     2
~~~

Heap vẫn sai vì 3 lớn hơn con phải 2. Đổi với con nhỏ hơn (2) mới giữ được khả năng sửa:

~~~text
          2
        /   \
       3     4
~~~

Nếu chỉ có một con, chọn con duy nhất đó.

### 7.2. Bất biến trong lúc sift-down

Trước khi bắt đầu, hai cây con của vị trí đang sửa là heap hợp lệ. Khi đổi cha với con nhỏ nhất:

- Cha cũ đi xuống vị trí con.
- Con nhỏ nhất đi lên vị trí cha.
- Quan hệ với cây con còn lại ở vị trí cha được bảo đảm vì con được chọn là nhỏ nhất.
- Chỉ vị trí mới của cha cũ có thể vi phạm với các con của nó.

Do đó, tiếp tục sift-down ở vị trí mới là đủ.

### 7.3. Độ phức tạp

Sift-down đi qua tối đa chiều cao heap, nên O(log n). Bộ nhớ phụ O(1) nếu cài đặt lặp.

## 8. Min-heap và max-heap đối xứng nhau

Các thuật toán min-heap và max-heap giống nhau về cấu trúc. Chỉ quan hệ so sánh thay đổi:

| Thành phần | Min-heap | Max-heap |
| --- | --- | --- |
| Bất biến cha-con | parent ≤ child | parent ≥ child |
| Phần tử ở root | Nhỏ nhất | Lớn nhất |
| Sift-up đổi chỗ khi | child < parent | child > parent |
| Sift-down chọn | Con nhỏ nhất | Con lớn nhất |
| Dừng sift-down khi | parent ≤ mọi con | parent ≥ mọi con |
| Ứng dụng ví dụ | Lấy deadline sớm nhất | Lấy điểm cao nhất |

Với cùng tập giá trị phân biệt, một mảng hợp lệ cho min-heap không nhất thiết hợp lệ cho max-heap.

### 8.1. Ví dụ

~~~text
Min-heap:
             1
           /   \
          3     2
         / \
        7   6

Max-heap:
             7
           /   \
          6     2
         / \
        1   3
~~~

Các mảng trên chỉ là hai cách tổ chức hợp lệ; không có một hình dạng duy nhất cho mỗi tập khóa.

## 9. Các thao tác cơ bản và độ phức tạp

### 9.1. Peek

Trả phần tử ở root mà không xóa:

~~~python
def peek_min(data):
    if not data:
        raise IndexError("peek from empty heap")
    return data[0]
~~~

Vì root luôn chứa phần tử nhỏ nhất của min-heap, thao tác này O(1).

### 9.2. Push

~~~python
def push_min(data, value):
    data.append(value)
    sift_up_min(data, len(data) - 1)
~~~

Append vào cuối giữ cây hoàn chỉnh; sift-up sửa bất biến thứ tự. Thời gian O(log n).

### 9.3. Pop

~~~python
def pop_min(data):
    if not data:
        raise IndexError("pop from empty heap")

    result = data[0]
    last = data.pop()

    if data:
        data[0] = last
        sift_down_min(data, 0)

    return result
~~~

Lấy root, đưa phần tử cuối lên root rồi sift-down. Thời gian O(log n), ngoại trừ heap có một phần tử thì chỉ O(1).

### 9.4. Bảng chi phí

Gọi n là số phần tử trong heap:

| Thao tác | Thời gian | Bộ nhớ phụ | Giải thích |
| --- | --- | --- | --- |
| Peek min/max | O(1) | O(1) | Đọc index 0 |
| Push | O(log n) | O(1) | Append và sift-up |
| Pop min/max | O(log n) | O(1) | Thay root và sift-down |
| Sift-up/down | O(log n) | O(1) | Đi dọc một đường |
| Build-heap bottom-up | O(n) | O(1) ngoài mảng | Sửa các nút trong theo thứ tự ngược |
| Tìm một giá trị bất kỳ | O(n) | O(1) | Heap không có thứ tự toàn cục để tìm theo nhánh |
| Duyệt toàn bộ heap | O(n) | O(1) nếu duyệt trực tiếp | Duyệt mảng |

**Lưu ý:** Nếu một thao tác cấp phát lại mảng do dynamic array, chi phí của lần append cụ thể có thể lớn; push thường được xem là O(log n) theo chi phí heapify, cộng chi phí append O(1) khấu hao.

## 10. Dựng heap từ một mảng có sẵn

Giả sử ta có mảng bất kỳ:

~~~text
[9, 4, 7, 1, 6, 2]
~~~

Ta muốn biến nó thành min-heap. Có hai cách thường gặp:

1. Tạo heap rỗng rồi push từng phần tử.
2. Đặt toàn bộ phần tử vào mảng và **heapify bottom-up**.

Cách thứ nhất có thời gian O(n log n). Cách thứ hai chỉ O(n).

### 10.1. Nút nào cần sift-down?

Trong heap biểu diễn bằng mảng 0-based:

- Các nút có index từ n//2 đến n−1 là lá.
- Lá không có con nên tự thỏa bất biến heap.
- Nút trong cùng cuối cùng có thể có con là n//2 − 1.

Vì vậy, bắt đầu từ n//2 − 1 và đi ngược về 0, gọi sift-down cho từng nút:

~~~python
def build_min_heap(data):
    for index in range(len(data) // 2 - 1, -1, -1):
        sift_down_min(data, index)
    return data
~~~

### 10.2. Theo dõi ví dụ

Ban đầu:

~~~text
index:  0  1  2  3  4  5
data:  [9, 4, 7, 1, 6, 2]
~~~

Sift-down từ index 2:

~~~text
          9
        /   \
       4     2
      / \   /
     1   6 7
~~~

Mảng lúc này là [9, 4, 2, 1, 6, 7].

Sau đó sift-down index 1:

~~~text
          9
        /   \
       1     2
      / \   /
     4   6 7
~~~

Mảng lúc này là [9, 1, 2, 4, 6, 7].

Cuối cùng sift-down root:

~~~text
          1
        /   \
       4     2
      / \   /
     9   6 7
~~~

Mảng kết quả:

~~~text
[1, 4, 2, 9, 6, 7]
~~~

Đây là một min-heap hợp lệ. Không phải mảng đã sắp xếp tăng dần.

### 10.3. Vì sao phải đi từ dưới lên?

Khi xử lý một nút, ta cần giả định các cây con trái và phải của nó đã là heap. Nếu đi từ các nút trong thấp nhất lên root:

- Lá đã hợp lệ ngay từ đầu.
- Các nút cha gần lá được sift-down khi hai cây con của chúng đã hợp lệ.
- Khi đến root, cả hai cây con của root đã là heap.

Do đó, sau khi xử lý root, toàn cây thỏa bất biến.

### 10.4. Chứng minh build-heap là O(n)

Một phân tích đơn giản có thể nhầm rằng có O(n) nút, mỗi sift-down O(log n), nên build-heap là O(n log n). Cận này đúng nhưng quá lỏng.

Điểm quan trọng: **không phải mọi nút đều có thể đi xuống log n tầng**.

- Gần một nửa số nút là lá: không cần sift-down.
- Khoảng một phần tư số nút có thể ở độ cao tối đa 1.
- Khoảng một phần tám số nút có thể ở độ cao tối đa 2.
- Số nút ở độ cao h giảm theo cấp số nhân.

Số nút có chiều cao ít nhất h bị chặn bởi O(n/2^h). Công việc sift-down của một nút cao h là O(h). Tổng công việc:

~~~text
T(n) <= O(n) * Σ(h / 2^h)
       với h = 1..∞
~~~

Chuỗi Σ(h/2^h) hội tụ về một hằng số. Vì thế:

~~~text
T(n) = O(n)
~~~

Đây là lý do **build-heap bottom-up O(n)** dù một lần sift-down riêng lẻ có thể O(log n).

## 11. Lớp heap Python hoàn chỉnh

Ta có thể dùng một lớp chung cho min-heap và max-heap. Tham số is_min=True chọn min-heap; False chọn max-heap. Các phần tử cần so sánh được bằng toán tử <.

~~~python
class BinaryHeap:
    def __init__(self, items=(), is_min=True):
        self._data = list(items)
        self._is_min = is_min
        self._heapify()

    def __len__(self):
        return len(self._data)

    def __bool__(self):
        return bool(self._data)

    def _before(self, a, b):
        """True nếu a cần đứng trước b ở heap này."""
        if self._is_min:
            return a < b
        return b < a

    def _heapify(self):
        for index in range(len(self._data) // 2 - 1, -1, -1):
            self._sift_down(index)

    def _sift_up(self, index):
        while index > 0:
            parent = (index - 1) // 2
            if not self._before(
                self._data[index], self._data[parent]
            ):
                break

            self._data[index], self._data[parent] = (
                self._data[parent], self._data[index]
            )
            index = parent

    def _sift_down(self, index):
        n = len(self._data)

        while True:
            left = 2 * index + 1
            right = 2 * index + 2
            best = index

            if (left < n and self._before(
                    self._data[left], self._data[best])):
                best = left

            if (right < n and self._before(
                    self._data[right], self._data[best])):
                best = right

            if best == index:
                return

            self._data[index], self._data[best] = (
                self._data[best], self._data[index]
            )
            index = best

    def peek(self):
        if not self._data:
            raise IndexError("peek from empty heap")
        return self._data[0]

    def push(self, value):
        self._data.append(value)
        self._sift_up(len(self._data) - 1)

    def pop(self):
        if not self._data:
            raise IndexError("pop from empty heap")

        result = self._data[0]
        last = self._data.pop()

        if self._data:
            self._data[0] = last
            self._sift_down(0)

        return result

    def is_valid(self):
        for child in range(1, len(self._data)):
            parent = (child - 1) // 2
            if self._before(
                self._data[child], self._data[parent]
            ):
                return False
        return True

    def to_list(self):
        """Trả bản sao mảng nội bộ; không phải dãy đã sắp xếp."""
        return self._data.copy()
~~~

Constructor gọi list(items), nên tạo bản sao O(n) nếu đầu vào là một mảng có sẵn. Bản thân vòng heapify bottom-up vẫn chạy O(n) và dùng O(1) bộ nhớ phụ ngoài mảng đang được biến đổi. Nếu cần biến đổi một list hiện có tại chỗ, gọi hàm build-heap trực tiếp trên list đó.

### 11.1. Dùng min-heap

~~~python
min_heap = BinaryHeap([9, 4, 7, 1, 6, 2])

assert min_heap.is_valid()
assert min_heap.peek() == 1

min_heap.push(0)
assert min_heap.peek() == 0

assert min_heap.pop() == 0
assert min_heap.pop() == 1
assert min_heap.is_valid()
~~~

### 11.2. Dùng max-heap

~~~python
max_heap = BinaryHeap([9, 4, 7, 1, 6, 2], is_min=False)

assert max_heap.is_valid()
assert max_heap.peek() == 9

max_heap.push(10)
assert max_heap.pop() == 10
assert max_heap.pop() == 9
assert max_heap.is_valid()
~~~

### 11.3. Vì sao is_valid kiểm tra từng con?

Với min-heap, phép so sánh child-before-parent chỉ đúng khi child nhỏ hơn parent. Nếu điều này xảy ra, bất biến bị vi phạm. Nếu không có con nào nhỏ hơn cha, mọi cạnh cha-con đều hợp lệ.

Với max-heap, phép so sánh này được định nghĩa là child lớn hơn parent, nên cùng phép kiểm tra hoạt động đối xứng.

Hàm này kiểm tra bất biến thứ tự trong O(n). Nó giả định mảng đã có hình dạng cây hoàn chỉnh theo cách đánh index; mọi mảng Python đều có thể được diễn giải thành cây hoàn chỉnh theo chỉ số này.

## 12. Heap làm hàng đợi ưu tiên

**Hàng đợi thông thường (FIFO)** lấy phần tử được thêm sớm nhất. **Priority queue** lấy phần tử có mức ưu tiên tốt nhất theo comparator, bất kể nó được thêm lúc nào.

Min-heap thường được dùng khi khóa ưu tiên nhỏ hơn nghĩa là cần xử lý sớm hơn:

~~~text
push((priority=8, task="A"))
push((priority=2, task="B"))
push((priority=5, task="C"))

pop() -> task B, priority 2
pop() -> task C, priority 5
pop() -> task A, priority 8
~~~

Nếu ưu tiên lớn hơn nghĩa là quan trọng hơn, dùng max-heap hoặc đảo chiều so sánh.

### 12.1. Hợp đồng API thường gặp

| Thao tác | Ý nghĩa | Độ phức tạp |
| --- | --- | --- |
| **insert(item, priority)** | Thêm phần tử | O(log n) |
| **peek()** | Xem phần tử ưu tiên cao nhất mà không lấy ra | O(1) |
| **extract() / pop()** | Lấy và xóa phần tử ưu tiên cao nhất | O(log n) |
| **is_empty()** | Kiểm tra rỗng | O(1) |
| **build(items)** | Tạo hàng đợi từ tập phần tử có sẵn | O(n) bottom-up |

Tên hàm khác nhau tùy thư viện, nhưng hợp đồng dữ liệu tương tự.

### 12.2. Ví dụ lịch xử lý

Giả sử hệ thống nhận:

| Công việc | Deadline dạng số | Thời điểm đến |
| --- | ---: | ---: |
| Sao lưu | 8 | 09:00 |
| Thanh toán | 2 | 09:01 |
| Gửi email | 5 | 09:02 |
| Cảnh báo | 1 | 09:03 |

Nếu deadline nhỏ hơn cần xử lý trước, min-heap trả Cảnh báo (1), Thanh toán (2), Gửi email (5), Sao lưu (8). Thời điểm đến không quyết định thứ tự nếu priority khác nhau.

Nếu hai công việc có cùng priority, heap cơ bản không bảo đảm thứ tự FIFO giữa chúng. Cần bổ sung quy tắc tie-break nếu nghiệp vụ yêu cầu.

## 13. Khóa ưu tiên trùng nhau và tính ổn định

Heap cho phép các phần tử có cùng khóa. Bất biến dùng quan hệ **≤** hoặc **≥**, không yêu cầu mọi khóa khác nhau.

Ví dụ min-heap:

~~~text
             2
           /   \
          2     4
         / \
        5   2
~~~

Đây là heap hợp lệ. Khi so sánh bằng nhau, thuật toán sift có thể không đổi chỗ. Tuy nhiên, nếu có nhiều phần tử cùng priority, thứ tự pop giữa chúng không được bảo đảm ổn định trừ khi ta thêm tiêu chí phụ.

### 13.1. Thêm số thứ tự để giữ FIFO khi hòa ưu tiên

Trong Python, tuple được so sánh theo thứ tự từ trái sang phải. Ta có thể lưu:

~~~python
from itertools import count


sequence = count()
queue = BinaryHeap()

def enqueue(priority, task):
    queue.push((priority, next(sequence), task))


enqueue(2, "task-A")
enqueue(1, "task-B")
enqueue(2, "task-C")

assert queue.pop()[2] == "task-B"
assert queue.pop()[2] == "task-A"
assert queue.pop()[2] == "task-C"
~~~

Số thứ tự tăng dần khiến task đến trước được lấy trước khi priority bằng nhau. Vì sequence là duy nhất, Python không cần so sánh hai đối tượng task ở trường thứ ba.

### 13.2. Max-priority với thứ tự FIFO khi hòa

Nếu dùng min-heap để mô phỏng max-priority, có thể đảo dấu priority:

~~~python
max_queue = BinaryHeap()
sequence = count()

def enqueue_max(priority, task):
    # Cách đảo dấu này giả định priority là số.
    max_queue.push((-priority, next(sequence), task))
~~~

Priority gốc càng lớn thì số âm càng nhỏ và được pop trước. Sequence vẫn giữ FIFO khi priority bằng nhau.

### 13.3. Ổn định là chính sách của ứng dụng

Nếu không thêm sequence, hai phần tử bằng nhau có thể đổi vị trí tương đối qua các lần sift. Điều đó không vi phạm heap property. Chỉ thêm tie-break khi ứng dụng cần thứ tự ổn định, công bằng hoặc tái lập.

## 14. Cập nhật hoặc xóa một phần tử không ở root

Heap hỗ trợ hiệu quả nhất việc thêm phần tử mới và lấy cực trị. Tìm một phần tử tùy ý theo giá trị thường O(n), vì heap không có thứ tự toàn cục để rẽ trái/phải như BST.

Nếu đã biết **index** của phần tử cần cập nhật:

- Nếu priority mới tốt hơn cha theo thứ tự heap, sift-up.
- Nếu priority mới kém hơn các con, sift-down.
- Nếu không vi phạm, không cần sửa.

~~~python
def update_at(heap, index, new_value):
    if index < 0 or index >= len(heap._data):
        raise IndexError("heap index out of range")

    heap._data[index] = new_value

    if index > 0:
        parent = (index - 1) // 2
        if heap._before(heap._data[index], heap._data[parent]):
            heap._sift_up(index)
            return

    heap._sift_down(index)
~~~

Đoạn trên dùng các phương thức nội bộ của lớp BinaryHeap ở phần 11 để giữ đúng comparator min/max. Trong thư viện thực tế, nên cung cấp update_priority công khai và không để mã gọi sửa trực tiếp mảng nội bộ.

### 14.1. Vì sao cần biết index?

Nếu phải quét mảng để tìm phần tử trước, riêng bước tìm đã O(n). Sau đó sửa heap O(log n) không làm tổng chi phí giảm xuống O(log n).

Một số implementation duy trì **map từ ID phần tử tới index** để hỗ trợ cập nhật/xóa theo ID. Khi đổi chỗ hai phần tử trong heap, map cũng phải được cập nhật. Cấu trúc phụ này làm tăng bộ nhớ và độ phức tạp triển khai.

### 14.2. Lazy deletion

Một chiến lược khác là không sửa trực tiếp heap:

1. Đánh dấu bản ghi cũ là hết hiệu lực trong một map.
2. Đẩy phiên bản mới vào heap.
3. Khi pop, bỏ qua các phần tử đã lỗi thời cho tới khi gặp phần tử còn hiệu lực.

Cách này đơn giản trong một số ứng dụng nhưng heap có thể tích lũy nhiều bản ghi cũ. Cần có chính sách rebuild/compact khi phần tử lỗi thời chiếm quá nhiều.

## 15. Heap có giới hạn gì?

### 15.1. Không tìm kiếm tùy ý nhanh như BST

Trong min-heap, nếu cần tìm khóa 42:

- Nếu root lớn hơn 42, có thể kết luận không tồn tại 42.
- Nếu root nhỏ hơn 42, không biết 42 nằm ở nhánh nào; cả hai nhánh đều có thể chứa nó.

Trong trường hợp chung, tìm một giá trị bất kỳ là O(n).

### 15.2. Không duyệt theo thứ tự tăng chỉ bằng cách đi qua mảng

Mảng nội bộ của heap không được sắp xếp. Nếu cần tất cả khóa theo thứ tự, có thể:

- Pop liên tiếp từ một bản sao heap: O(n log n).
- Dùng heapsort: O(n log n), với cách cài đặt tại chỗ thích hợp.
- Chọn cấu trúc có thứ tự nếu truy vấn khoảng và duyệt tăng dần là nhu cầu chính.

### 15.3. Thay đổi priority trực tiếp có thể phá heap

Nếu phần tử trong heap là một object mutable và priority của nó bị thay đổi bên ngoài, heap không tự biết để sift lại. Sau khi đổi priority, bất biến có thể sai.

Giải pháp:

- Không sửa khóa so sánh của phần tử khi nó đang ở trong heap.
- Dùng API update_priority có index/handle và repair.
- Dùng lazy deletion với phiên bản mới.

### 15.4. Không có bảo đảm thứ tự giữa các phần tử bằng nhau

Heap chỉ bảo đảm phần tử có khóa ưu tiên tốt nhất nằm ở root. Thứ tự tương đối của các phần tử hòa ưu tiên cần được ứng dụng bổ sung nếu quan trọng.

## 16. Chọn min-heap, max-heap hay cấu trúc khác?

| Nhu cầu | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Lấy phần tử nhỏ nhất liên tục | Min-heap | Min luôn ở root |
| Lấy phần tử lớn nhất liên tục | Max-heap | Max luôn ở root |
| Duy trì lịch công việc theo deadline | Min-heap | Deadline sớm nhất được lấy trước |
| Luôn xử lý điểm/rank cao nhất | Max-heap | Điểm lớn nhất ở root |
| Tìm khóa bất kỳ thường xuyên | Hash map hoặc BST | Heap không hỗ trợ lookup tùy ý nhanh |
| Duyệt mọi khóa theo thứ tự | BST cân bằng hoặc mảng sắp xếp | Có cấu trúc thứ tự toàn cục |
| Lấy min và max đều thường xuyên | Min-max heap hoặc hai heap có đồng bộ | Một binary heap thông thường chỉ đặt một cực trị ở root |

Nếu chỉ cần lấy cực trị một lần từ dữ liệu tĩnh, có thể quét O(n) thay vì xây heap. Heap có lợi khi có nhiều thao tác thêm/lấy cực trị hoặc khi cần giữ ưu tiên cập nhật liên tục.

## 17. Heap sort: dùng heap để sắp xếp

Heap cũng có thể dùng để sắp xếp:

1. Dựng min-heap từ n phần tử trong O(n).
2. Pop n lần, mỗi lần lấy phần tử nhỏ nhất trong O(log n).
3. Dãy pop tạo ra thứ tự tăng dần.

Tổng thời gian:

~~~text
O(n) + n * O(log n) = O(n log n)
~~~

Nếu giữ heap ban đầu và ghi kết quả ra mảng mới, cần thêm O(n) bộ nhớ cho kết quả. **Heapsort tại chỗ** thường dùng max-heap: xây max-heap, đổi root với phần tử cuối vùng chưa sắp xếp, giảm kích thước heap, rồi sift-down root. Lặp lại sẽ đặt các phần tử lớn nhất về cuối mảng, tạo dãy tăng dần.

### 17.1. Vì sao heap sort không phải chỉ đọc mảng heap?

Mảng heap chỉ bảo đảm cha-con. Nếu đọc trực tiếp từ trái sang phải, không có bảo đảm nhận được thứ tự tăng hoặc giảm. Muốn sắp xếp, phải lặp thao tác extract hoặc thực hiện quy trình heapsort.

## 18. Kiểm thử heap theo bất biến

Một bộ kiểm thử tốt nên kiểm tra cả **kết quả quan sát được** và **bất biến sau mỗi thao tác**.

### 18.1. Kiểm tra min-heap

~~~python
def assert_min_heap(data):
    for child in range(1, len(data)):
        parent = (child - 1) // 2
        assert data[parent] <= data[child]
~~~

### 18.2. Kiểm tra max-heap

~~~python
def assert_max_heap(data):
    for child in range(1, len(data)):
        parent = (child - 1) // 2
        assert data[parent] >= data[child]
~~~

### 18.3. Kiểm tra thứ tự pop

~~~python
values = [9, 4, 7, 1, 6, 2]

min_heap = BinaryHeap(values)
min_output = [min_heap.pop() for _ in range(len(min_heap))]
assert min_output == sorted(values)

max_heap = BinaryHeap(values, is_min=False)
max_output = [max_heap.pop() for _ in range(len(max_heap))]
assert max_output == sorted(values, reverse=True)
~~~

### 18.4. Các ca biên

~~~python
empty = BinaryHeap()
assert len(empty) == 0
assert empty.is_valid()

single = BinaryHeap([5])
assert single.peek() == 5
assert single.pop() == 5
assert len(single) == 0

duplicates = BinaryHeap([4, 1, 1, 3, 1])
assert duplicates.is_valid()
assert [duplicates.pop() for _ in range(len(duplicates))] == [
    1, 1, 1, 3, 4
]
~~~

Nên bổ sung kiểm thử:

- Chỉ có một con trái ở tầng cuối.
- Dữ liệu đã là heap.
- Dữ liệu được sắp tăng hoặc giảm hoàn toàn.
- Nhiều giá trị bằng nhau.
- Push rồi pop phải trả đúng phần tử vừa thêm theo thứ tự ưu tiên.
- Build-heap phải tạo cùng thứ tự pop với cách push từng phần tử.

## 19. Những lỗi thường gặp

1. **Nhầm heap với mảng đã sắp xếp:** Heap chỉ giữ quan hệ cha-con, không sắp xếp toàn cục.
2. **Chỉ kiểm tra root:** Root là cực trị, nhưng các nút còn lại vẫn phải thỏa bất biến với cha.
3. **Quên điều kiện cây hoàn chỉnh:** Binary heap phải điền tầng cuối từ trái sang phải.
4. **Nhầm công thức index:** Với 0-based, con trái là 2i+1 và con phải là 2i+2.
5. **Sift-up sai hướng:** Min-heap đổi khi con nhỏ hơn cha; max-heap đổi khi con lớn hơn cha.
6. **Sift-down chọn sai con:** Min-heap phải chọn con nhỏ hơn; max-heap phải chọn con lớn hơn.
7. **Chỉ đổi root với một con tùy ý:** Có thể vẫn vi phạm quan hệ với con còn lại.
8. **Không xử lý heap rỗng:** peek/pop cần hợp đồng rõ ràng, chẳng hạn phát sinh IndexError.
9. **Quên trường hợp chỉ còn một phần tử khi pop:** Không được truy cập root sau khi mảng đã rỗng.
10. **Dựng heap bằng cách sift từ root xuống:** Khi các cây con chưa là heap, giả định của sift-down không còn đúng.
11. **Nghĩ build-heap là O(n log n):** Cận đó đúng nhưng không chặt; bottom-up thực tế O(n).
12. **Tìm phần tử bất kỳ như tìm trong BST:** Heap không có thứ tự trái/phải toàn cục.
13. **Giả định phần tử hòa ưu tiên được pop FIFO:** Cần thêm sequence hoặc tie-break.
14. **Sửa priority bên ngoài mà không repair:** Thay đổi khóa so sánh có thể phá bất biến.
15. **Quên cập nhật index map khi swap:** Nếu dùng map ID → index, mọi lần đổi chỗ phải cập nhật map.

## 20. Tự kiểm tra

**Câu 1.** Binary heap cần thỏa hai bất biến nào?

**Câu 2.** Phát biểu bất biến thứ tự của min-heap và max-heap.

**Câu 3.** Vì sao nói heap có thứ tự bộ phận?

**Câu 4.** Mảng [1, 4, 2, 9, 6, 7, 3] có phải min-heap không? Vì sao?

**Câu 5.** Với index i trong mảng 0-based, công thức parent, left, right là gì?

**Câu 6.** Vì sao phần tử nhỏ thứ hai của min-heap nằm trong các con trực tiếp của root?

**Câu 7.** Push vào min-heap cần append ở đâu và sau đó làm gì?

**Câu 8.** Khi pop min, tại sao phải đưa phần tử cuối lên root?

**Câu 9.** Trong sift-down min-heap, tại sao phải chọn con nhỏ hơn?

**Câu 10.** Vì sao sift-up và sift-down có thời gian O(log n)?

**Câu 11.** Tại sao build-heap bottom-up là O(n), không phải O(n log n)?

**Câu 12.** Nếu cần tìm một giá trị tùy ý trong heap, độ phức tạp xấu nhất là bao nhiêu?

**Câu 13.** Heap có tự bảo đảm FIFO giữa hai phần tử cùng priority không?

**Câu 14.** Làm thế nào để giữ FIFO khi priority bằng nhau trong Python?

**Câu 15.** Nếu priority của một object trong heap bị thay đổi trực tiếp, điều gì có thể xảy ra?

**Câu 16.** Khi nào nên chọn BST cân bằng thay vì heap?

<details>
<summary>Gợi ý đáp án</summary>

1. Cây nhị phân hoàn chỉnh và bất biến thứ tự cha-con.
2. Min-heap: parent ≤ child. Max-heap: parent ≥ child.
3. Chỉ có quan hệ thứ tự bắt buộc giữa cha và con (và suy ra giữa tổ tiên/hậu duệ); hai nhánh khác nhau không được sắp thứ tự với nhau.
4. Có. 1 ≤ 4,2; 4 ≤ 9,6; 2 ≤ 7,3.
5. parent=(i−1)//2 nếu i>0; left=2i+1; right=2i+2.
6. Mọi nút sâu hơn có một tổ tiên là một trong hai con root và không thể nhỏ hơn tổ tiên ấy.
7. Append vào cuối mảng để giữ complete-tree shape, sau đó sift-up.
8. Xóa phần tử cuối giữ hình dạng cây hoàn chỉnh; đưa nó lên root rồi sift-down để sửa thứ tự.
9. Nếu đổi với con lớn hơn, cha mới vẫn có thể lớn hơn con nhỏ còn lại và heap vẫn sai.
10. Mỗi bước đi lên hoặc xuống tối đa chiều cao cây hoàn chỉnh, O(log n).
11. Phần lớn nút ở gần lá và chỉ có thể đi xuống ít tầng; tổng Σ(h/2^h) hội tụ, nên tổng công việc O(n).
12. O(n) trong trường hợp xấu nhất vì không có thứ tự toàn cục để loại bỏ nhánh.
13. Không. Heap không cam kết ổn định giữa các phần tử bằng priority.
14. Thêm sequence tăng dần vào tuple (priority, sequence, payload).
15. Bất biến có thể bị phá; cần update API và sift lại hoặc dùng lazy deletion.
16. Khi cần tìm khóa tùy ý, duyệt theo thứ tự, tìm khoảng hoặc predecessor/successor hiệu quả.

</details>

## Ghi nhớ

**Binary heap** có hai bất biến: hình dạng **cây nhị phân hoàn chỉnh** và thứ tự **bộ phận** giữa cha-con. Min-heap đặt khóa nhỏ nhất ở root với parent ≤ child; max-heap đặt khóa lớn nhất ở root với parent ≥ child. Các nhánh không được sắp thứ tự toàn cục, nên heap không phải BST và tìm một giá trị bất kỳ có thể O(n).

Heap thường được lưu trong mảng 0-based: parent=(i−1)//2, left=2i+1, right=2i+2. Push dùng sift-up; pop thay root bằng phần tử cuối rồi sift-down; peek O(1), push/pop O(log n). Dựng heap bottom-up từ các nút trong theo thứ tự ngược là **O(n)** vì phần lớn nút ở gần lá. Dùng min-heap/max-heap cho priority queue khi thường xuyên cần lấy một cực trị; bổ sung sequence nếu cần FIFO giữa các phần tử hòa ưu tiên.
