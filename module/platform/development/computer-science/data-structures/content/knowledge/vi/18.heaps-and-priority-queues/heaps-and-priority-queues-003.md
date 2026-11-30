# Heap nhị phân bằng mảng và quan hệ cha–con theo chỉ số

**Heap nhị phân** (*binary heap*) là cây nhị phân có hai đặc điểm: cây luôn **hoàn chỉnh** (*complete binary tree*) và các khóa tuân theo **bất biến thứ tự heap** (*heap-order property*). Nhờ hình dạng hoàn chỉnh, ta không cần lưu con trỏ trái/phải cho từng nút. Chỉ cần đặt các nút vào một mảng theo thứ tự từng mức (*level order*), quan hệ cha–con được tính trực tiếp từ chỉ số.

Heap thường được dùng để cài đặt **hàng đợi ưu tiên** (*priority queue*): lấy phần tử có độ ưu tiên cao nhất hoặc thấp nhất nhanh chóng. Với min-heap, phần tử nhỏ nhất ở gốc; với max-heap, phần tử lớn nhất ở gốc. Heap không sắp xếp toàn bộ mảng — nó chỉ bảo đảm quan hệ thứ tự giữa cha và con.

Bài thuộc chương **Heap và hàng đợi ưu tiên** của học phần cấu trúc dữ liệu. Ta sẽ xây dựng công thức chỉ số cho cả mảng 0-based và 1-based, hiểu vì sao chúng đúng, cài đặt push/pop/heapify và phân tích thời gian, bộ nhớ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao heap nhị phân có thể lưu trong mảng mà không cần con trỏ trái/phải.
- Phân biệt **tính hoàn chỉnh của cây** với **bất biến thứ tự heap**.
- Tính chỉ số cha, con trái, con phải theo công thức 0-based và 1-based.
- Xác định nút nào là nút trong, nút lá và khi nào một con không tồn tại.
- Theo dấu thao tác chèn bằng **sift-up** và lấy gốc bằng **sift-down**.
- Giải thích vì sao heapify bottom-up xây heap từ mảng bất kỳ trong O(n).
- Phân tích chi phí O(1), O(log n), O(n) và phân biệt heap với BST, mảng đã sắp xếp.

## 1. Hai bất biến tạo nên heap nhị phân

Heap nhị phân phải đồng thời giữ hai điều kiện độc lập.

### Bất biến hình dạng: cây nhị phân hoàn chỉnh

Một cây nhị phân hoàn chỉnh thỏa:

- Mọi mức trước mức cuối đều đầy đủ.
- Mức cuối có thể chưa đầy, nhưng các nút được điền **từ trái sang phải**.
- Không có nút ở mức cuối nằm bên phải một vị trí trống ở cùng mức.

Ví dụ hoàn chỉnh:

~~~text
          2
        /   \
       4     3
      / \   /
     9   7 5
~~~

Ví dụ không hoàn chỉnh:

~~~text
          2
        /   \
       4     3
        \   /
         7 5
~~~

Cây thứ hai có khoảng trống ở vị trí con trái của 4 nhưng lại có con phải của 4 và con trái của 3; mức cuối không được lấp liên tục từ trái sang phải.

### Bất biến thứ tự: min-heap hoặc max-heap

Với **min-heap**, khóa ở cha không lớn hơn khóa ở bất kỳ con nào:

\[
key(parent)\le key(child).
\]

Với **max-heap**, khóa ở cha không nhỏ hơn khóa ở con:

\[
key(parent)\ge key(child).
\]

Ví dụ min-heap:

~~~text
          2
        /   \
       4     3
      / \   /
     9   7 5
~~~

Ví dụ max-heap:

~~~text
          9
        /   \
       7     8
      / \   /
     2   4 3
~~~

**Cây hoàn chỉnh chưa chắc là heap.** Nếu cha nhỏ hơn con nhưng một nút con khác lại vi phạm thứ tự, cấu trúc vẫn có thể hoàn chỉnh nhưng không phải min-heap. Ngược lại, một cây thỏa thứ tự cha–con nhưng có khoảng trống giữa các vị trí ở mức cuối cũng không phải heap nhị phân theo định nghĩa.

## 2. Vì sao có thể lưu cây hoàn chỉnh trong mảng?

Khi cây hoàn chỉnh được duyệt theo thứ tự từng mức, từ trái sang phải, các nút xuất hiện liên tục và không có vị trí bị bỏ trống. Ta có thể lưu:

- Gốc ở phần tử đầu tiên.
- Hai con của một nút ở các vị trí được xác định bằng chỉ số.
- Cha của một nút ở vị trí tính ngược từ chỉ số con.

Ví dụ cây:

~~~text
          2
        /   \
       4     3
      / \   /
     9   7 5
~~~

Mảng level-order:

~~~text
Index:  0  1  2  3  4  5
Value: [2, 4, 3, 9, 7, 5]
~~~

Sơ đồ ánh xạ:

~~~mermaid
flowchart TD
    A["index 0: 2"] --> B["index 1: 4"]
    A --> C["index 2: 3"]
    B --> D["index 3: 9"]
    B --> E["index 4: 7"]
    C --> F["index 5: 5"]
~~~

Không cần lưu các liên kết trong sơ đồ. Chúng được suy ra từ vị trí trong mảng. Nếu cây không hoàn chỉnh và ta vẫn cố lưu bằng cách bỏ qua vị trí trống mà không có quy ước khác, công thức chỉ số đơn giản sẽ không còn mô tả đúng cấu trúc.

## 3. Công thức chỉ số với mảng 0-based

Python và nhiều ngôn ngữ dùng mảng bắt đầu từ chỉ số 0. Gốc ở index 0.

Với một nút ở chỉ số i:

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor,\quad i>0
\]

\[
left(i)=2i+1
\]

\[
right(i)=2i+2.
\]

Cha không tồn tại khi i=0. Con trái tồn tại khi `2i+1<n`; con phải tồn tại khi `2i+2<n`, với n là số phần tử trong heap.

### Ví dụ tính chỉ số

Với mảng [2, 4, 3, 9, 7, 5]:

| i | Giá trị | Parent index | Left index | Right index |
|---:|---:|---:|---:|---:|
| 0 | 2 | — | 1 | 2 |
| 1 | 4 | 0 | 3 | 4 |
| 2 | 3 | 0 | 5 | 6 (không tồn tại) |
| 3 | 9 | 1 | 7 (không tồn tại) | 8 (không tồn tại) |
| 4 | 7 | 1 | 9 (không tồn tại) | 10 (không tồn tại) |
| 5 | 5 | 2 | 11 (không tồn tại) | 12 (không tồn tại) |

Chỉ số có thể tính ra lớn hơn n−1; điều đó không có nghĩa con tồn tại. Luôn kiểm tra giới hạn trước khi truy cập mảng.

### Vì sao công thức đúng?

Trong cây nhị phân hoàn chỉnh, gốc có hai con ở vị trí tiếp theo nếu cả hai con tồn tại. Mỗi nút ở mức trước đó có tối đa hai con. Khi liệt kê theo từng mức từ trái sang phải, hai vị trí con của nút i nằm ngay sau các cặp con của những nút đứng trước nó. Vì vậy vị trí của chúng là `2*i+1` và `2*i+2`.

Công thức cha là phép đảo của công thức con. Với i>0, nếu i là con trái thì i=2p+1; nếu là con phải thì i=2p+2. Cả hai trường hợp cho:

\[
p=\left\lfloor\frac{i-1}{2}\right\rfloor.
\]

## 4. Công thức chỉ số với mảng 1-based

Một số sách và implementation dành index 0 làm ô không sử dụng, đặt gốc ở index 1. Khi đó:

\[
parent(i)=\left\lfloor\frac{i}{2}\right\rfloor,\quad i>1
\]

\[
left(i)=2i,\qquad right(i)=2i+1.
\]

Ví dụ cùng cây:

~~~text
Index:  1  2  3  4  5  6
Value: [2, 4, 3, 9, 7, 5]
~~~

| i | Giá trị | Parent | Left | Right |
|---:|---:|---:|---:|---:|
| 1 | 2 | — | 2 | 3 |
| 2 | 4 | 1 | 4 | 5 |
| 3 | 3 | 1 | 6 | 7 (không tồn tại) |
| 4 | 9 | 2 | 8 (không tồn tại) | 9 (không tồn tại) |
| 5 | 7 | 2 | 10 (không tồn tại) | 11 (không tồn tại) |
| 6 | 5 | 3 | 12 (không tồn tại) | 13 (không tồn tại) |

**Không trộn hai hệ chỉ số.** Nếu code dùng 0-based nhưng áp dụng công thức 1-based, quan hệ cha–con sẽ sai ngay từ gốc.

### Bảng đối chiếu

| Quan hệ | 0-based | 1-based |
|---|---|---|
| Gốc | 0 | 1 |
| Cha của i | (i−1)//2, i>0 | i//2, i>1 |
| Con trái | 2i+1 | 2i |
| Con phải | 2i+2 | 2i+1 |
| Nút đầu tiên không phải lá | 0 nếu n>1 | 1 nếu n>1 |
| Nút lá đầu tiên | n//2 | n//2 + 1 |

Trong bảng dòng cuối, “nút lá đầu tiên” dùng cách đếm số nút thật n, không tính ô 0 bỏ trống ở 1-based. Với 0-based, các nút lá có index từ `n//2` tới `n-1`; với 1-based, các nút lá có index từ `n//2+1` tới n.

## 5. Nhận diện nút trong và nút lá bằng chỉ số

Với heap 0-based có n phần tử:

- Nút có ít nhất một con khi `2*i+1<n`.
- Nút là lá khi `2*i+1>=n`.
- Nút trong nằm trong khoảng index 0 tới `n//2 - 1` khi n>1.
- Nút lá nằm trong khoảng `n//2` tới n−1.

Ví dụ n=6:

~~~text
Index:       0  1  2 | 3  4  5
Vai trò:     I  I  I | L  L  L
~~~

Các nút index 0, 1, 2 là nút trong; index 3, 4, 5 là lá. Một nút có thể chỉ có con trái mà không có con phải — ví dụ index 2 trong mảng 6 phần tử có con trái ở index 5, còn con phải index 6 không tồn tại. Đây là trạng thái hợp lệ vì mức cuối được lấp từ trái sang phải.

### Độ sâu của nút từ chỉ số

Với 0-based, nút ở index i có độ sâu:

\[
depth(i)=\lfloor\log_2(i+1)\rfloor.
\]

Ví dụ:

| Index | i+1 | Độ sâu |
|---:|---:|---:|
| 0 | 1 | 0 |
| 1, 2 | 2, 3 | 1 |
| 3, 4, 5, 6 | 4, 5, 6, 7 | 2 |
| 7–14 | 8–15 | 3 |

Đây là một lý do mảng level-order biểu diễn heap rất gọn: độ sâu và quan hệ họ hàng đều suy ra từ index.

## 6. Min-heap và max-heap

**Min-heap** bảo đảm:

\[
A[parent(i)]\le A[i]\quad\text{với mọi }i>0.
\]

Vì cha luôn nhỏ hơn hoặc bằng con, phần tử nhỏ nhất luôn nằm ở gốc `A[0]`.

**Max-heap** bảo đảm:

\[
A[parent(i)]\ge A[i]\quad\text{với mọi }i>0.
\]

Phần tử lớn nhất nằm ở gốc.

Heap chỉ bảo đảm thứ tự giữa một nút và các con trực tiếp; theo tính bắc cầu, cha cũng không lớn hơn mọi hậu duệ trong min-heap, nhưng hai nhánh không có thứ tự tương đối. Vì vậy mảng heap **không được sắp tăng dần**.

Ví dụ min-heap hợp lệ:

~~~text
          1
        /   \
       4     2
      / \   /
     9   7 5
~~~

Mảng [1, 4, 2, 9, 7, 5] là min-heap, dù phần tử 4 đứng trước 2 và 9 đứng trước 5.

### Heap không phải BST

| Đặc điểm | Binary heap | BST |
|---|---|---|
| Hình dạng | Hoàn chỉnh | Không bắt buộc hoàn chỉnh |
| Thứ tự | Cha ≤ con (min) hoặc cha ≥ con (max) | Mọi khóa trái < nút < mọi khóa phải |
| Phần tử ưu tiên | Ở gốc | Min/max thường ở một đường biên |
| Tìm khóa tùy ý | O(n) | O(h), O(log n) nếu cân bằng |
| Lấy min/max | O(1) ở gốc theo loại heap | O(h) nếu đi tới nút trái/phải nhất |
| Lấy phần tử kế tiếp theo thứ tự | Không tự nhiên | Có thể hỗ trợ bằng inorder/successor |

Không được dùng công thức tìm kiếm BST để tìm một khóa trong heap: hai cây con không được sắp theo miền khóa trái/phải.

## 7. Thêm phần tử: sift-up

Trong min-heap, thêm phần tử mới vào **cuối mảng** để giữ hình dạng cây hoàn chỉnh. Sau đó, nếu phần tử nhỏ hơn cha, đổi chỗ với cha. Tiếp tục cho tới khi:

- Đã lên tới gốc, hoặc
- Cha nhỏ hơn hoặc bằng phần tử hiện tại.

Quá trình này gọi là **sift-up**, **bubble-up** hoặc **percolate-up**.

Ví dụ thêm 1 vào heap:

~~~text
Trước:
          2
        /   \
       4     3
      / \
     9   7

Bước 1: thêm 1 vào cuối (index 5)
          2
        /   \
       4     3
      / \   /
     9   7 1

Bước 2: so với cha index 2 (giá trị 3), đổi chỗ
          2
        /   \
       4     1
      / \   /
     9   7 3

Bước 3: so với cha index 0 (giá trị 2), đổi chỗ
          1
        /   \
       4     2
      / \   /
     9   7 3
~~~

Đường đi của phần tử mới chỉ đi qua các tổ tiên. Vì heap hoàn chỉnh có chiều cao O(log n), số lần đổi chỗ tối đa là O(log n).

### Pseudocode 0-based

~~~python
def push(heap, value):
    heap.append(value)
    i = len(heap) - 1

    while i > 0:
        parent = (i - 1) // 2
        if heap[parent] <= heap[i]:
            break
        heap[parent], heap[i] = heap[i], heap[parent]
        i = parent
~~~

Với max-heap, đổi điều kiện so sánh: dừng khi cha ≥ phần tử mới; nếu không, đổi chỗ.

## 8. Lấy phần tử gốc: sift-down

Trong min-heap, phần tử nhỏ nhất nằm ở index 0. Khi lấy nó ra:

1. Lưu giá trị gốc để trả về.
2. Lấy phần tử cuối mảng đặt vào index 0.
3. Bỏ phần tử cuối khỏi mảng.
4. So sánh nút hiện tại với các con đang tồn tại.
5. Đổi với **con nhỏ hơn** nếu con đó nhỏ hơn cha.
6. Lặp xuống cho tới khi bất biến heap được khôi phục.

Quá trình này gọi là **sift-down**, **bubble-down** hoặc **heapify-down**.

~~~text
Heap ban đầu:
          1
        /   \
       4     2
      / \   /
     9   7 5

Lấy 1, đưa phần tử cuối 5 lên gốc:
          5
        /   \
       4     2
      / \
     9   7

Đổi với con nhỏ hơn là 2:
          2
        /   \
       4     5
      / \
     9   7
~~~

**Phải chọn con nhỏ hơn trong min-heap.** Nếu đổi với con lớn hơn, có thể vẫn vi phạm heap-order với con còn lại.

### Pseudocode 0-based

~~~python
def pop_min(heap):
    if not heap:
        raise IndexError("pop from empty heap")

    minimum = heap[0]
    last = heap.pop()

    if heap:
        heap[0] = last
        i = 0
        n = len(heap)

        while True:
            left = 2 * i + 1
            right = left + 1
            smallest = i

            if left < n and heap[left] < heap[smallest]:
                smallest = left
            if right < n and heap[right] < heap[smallest]:
                smallest = right

            if smallest == i:
                break

            heap[i], heap[smallest] = heap[smallest], heap[i]
            i = smallest

    return minimum
~~~

Nếu heap chỉ có một phần tử, last chính là gốc vừa lấy; mảng trở thành rỗng và không cần sift-down. Nếu nút chỉ có con trái, vòng lặp vẫn xử lý đúng vì điều kiện kiểm tra left < n và right < n độc lập.

## 9. Cài đặt MinHeap bằng Python

Ví dụ lớp sau dùng mảng 0-based và cung cấp các thao tác phổ biến:

~~~python
from __future__ import annotations


class MinHeap:
    def __init__(self, values=()):
        self.data = list(values)
        self._heapify()

    def __len__(self) -> int:
        return len(self.data)

    def __bool__(self) -> bool:
        return bool(self.data)

    def peek(self) -> int:
        if not self.data:
            raise IndexError("peek from empty heap")
        return self.data[0]

    def push(self, value: int) -> None:
        self.data.append(value)
        i = len(self.data) - 1

        while i > 0:
            parent = (i - 1) // 2
            if self.data[parent] <= self.data[i]:
                break

            self.data[parent], self.data[i] = (
                self.data[i],
                self.data[parent],
            )
            i = parent

    def pop(self) -> int:
        if not self.data:
            raise IndexError("pop from empty heap")

        minimum = self.data[0]
        last = self.data.pop()

        if self.data:
            self.data[0] = last
            self._sift_down(0)

        return minimum

    def _sift_down(self, i: int) -> None:
        n = len(self.data)

        while True:
            left = 2 * i + 1
            right = left + 1
            smallest = i

            if left < n and self.data[left] < self.data[smallest]:
                smallest = left
            if right < n and self.data[right] < self.data[smallest]:
                smallest = right

            if smallest == i:
                return

            self.data[i], self.data[smallest] = (
                self.data[smallest],
                self.data[i],
            )
            i = smallest

    def _heapify(self) -> None:
        # Lá không cần sift-down; bắt đầu từ nút trong cuối cùng.
        for i in range(len(self.data) // 2 - 1, -1, -1):
            self._sift_down(i)


heap = MinHeap([9, 4, 7, 1, 0, 3, 2])

assert heap.peek() == 0
assert heap.pop() == 0
heap.push(1)
assert heap.peek() == 1
assert [heap.pop() for _ in range(len(heap))] == [1, 2, 3, 4, 7, 9]
~~~

Lớp này minh họa min-heap số nguyên. Trong thư viện tổng quát, ta có thể nhận một comparator hoặc key function để xác định độ ưu tiên của đối tượng; khi đó phải bảo đảm phép so sánh nhất quán và xử lý trường hợp hai độ ưu tiên bằng nhau.

## 10. Heapify bottom-up: xây heap trong O(n)

Nếu có sẵn một mảng bất kỳ, cách trực tiếp là lần lượt push từng phần tử. Mỗi push O(log n), nên tổng O(n log n). Nhưng có cách tốt hơn: **heapify bottom-up** (thuật toán Floyd).

Ý tưởng:

1. Các nút lá tự thỏa heap-order vì không có con.
2. Bắt đầu từ nút trong cuối cùng, index `n//2 - 1`.
3. Sift-down từng nút theo thứ tự ngược về gốc.
4. Khi xử lý một nút, các cây con của nó đã là heap; chỉ cần đẩy nút đó xuống vị trí phù hợp.

~~~text
Mảng ban đầu:
[9, 4, 7, 1, 0, 3, 2]

Các nút trong theo thứ tự xử lý: 2, 1, 0
- Sift-down index 2
- Sift-down index 1
- Sift-down index 0

Một kết quả min-heap hợp lệ:
[0, 1, 2, 9, 4, 3, 7]
~~~

### Vì sao không phải O(n log n)?

Không phải mọi nút đều phải đi xuống chiều cao log n:

- Khoảng một nửa số nút là lá, không cần sift.
- Khoảng một phần tư số nút có thể đi xuống tối đa một mức.
- Khoảng một phần tám có thể đi xuống tối đa hai mức.
- Số nút có thể đi xuống t mức giảm theo cấp số nhân.

Tổng số bước bị chặn bởi một tổng dạng:

\[
n\left(\frac{1}{2}\cdot 0+
\frac{1}{4}\cdot 1+
\frac{1}{8}\cdot 2+\cdots\right)=O(n).
\]

Vì vậy heapify bottom-up chạy **O(n)**, nhanh hơn việc push n phần tử độc lập O(n log n).

## 11. Độ phức tạp thời gian và bộ nhớ

Với heap có n phần tử, chiều cao là O(log n) vì hình dạng cây hoàn chỉnh.

| Thao tác | Độ phức tạp | Giải thích |
|---|---:|---|
| peek | O(1) | Đọc gốc ở index 0 |
| push | O(log n) | Thêm cuối rồi sift-up |
| pop | O(log n) | Thay gốc bằng phần tử cuối rồi sift-down |
| heapify bottom-up | O(n) | Xử lý các nút trong từ dưới lên |
| Tìm khóa bất kỳ | O(n) | Heap không có thứ tự giữa hai nhánh |
| Duyệt tất cả phần tử | Θ(n) | Phải thăm mọi phần tử |
| Lưu trữ | O(n) | Một mảng chứa n phần tử |
| Đổi chỗ trong sift | O(1) mỗi lần | Số lần đổi chỗ tối đa O(log n) |

### Bộ nhớ phụ trợ

Heap lưu trực tiếp n phần tử trong mảng, nên phần lưu trữ là O(n). Các thao tác sift-up/sift-down lặp dùng O(1) bộ nhớ phụ trợ. Nếu cài đặt đệ quy, call stack có thể O(log n), nhưng phiên bản lặp tránh phần chi phí này.

### Vì sao peek nhanh hơn pop?

peek chỉ đọc gốc và không thay đổi cấu trúc. pop phải đưa phần tử cuối lên gốc rồi sửa lại thứ tự trên một đường đi xuống, nên O(log n).

## 12. Heap không giữ mảng được sắp xếp

Min-heap chỉ bảo đảm mỗi cha không lớn hơn con. Nó không bảo đảm phần tử ở cây con trái nhỏ hơn mọi phần tử ở cây con phải.

Ví dụ:

~~~text
          1
        /   \
       4     2
      / \   /
     9   7 5
~~~

Mảng level-order là [1, 4, 2, 9, 7, 5]. Mảng này không tăng dần, nhưng vẫn là min-heap.

Nếu cần tất cả phần tử theo thứ tự tăng dần, có thể lặp pop n lần với tổng O(n log n), hoặc dùng heapsort. Không nên đọc tuần tự mảng heap rồi cho rằng đã có thứ tự.

### Tìm một giá trị cụ thể

Nếu tìm 7 trong heap trên, không thể so với 1 rồi chọn duy nhất trái/phải như BST. Sau gốc, cả hai cây con đều có thể chứa 7. Trong trường hợp xấu nhất phải duyệt O(n) phần tử.

Heap được tối ưu cho **truy cập phần tử ưu tiên ở gốc**, không phải tra cứu khóa tùy ý.

## 13. Dùng heap làm hàng đợi ưu tiên

Hàng đợi thông thường thường xử lý theo FIFO; hàng đợi ưu tiên xử lý phần tử có mức ưu tiên cao nhất/thấp nhất trước.

Ví dụ hệ thống lập lịch:

- Task có deadline gần nhất được xử lý trước.
- Sự kiện mô phỏng có timestamp nhỏ nhất được lấy trước.
- Công việc có chi phí nhỏ nhất được chọn trước trong một thuật toán tối ưu.

Min-heap phù hợp khi độ ưu tiên nhỏ hơn nghĩa là quan trọng hơn. Max-heap phù hợp khi độ ưu tiên lớn hơn cần được lấy trước.

Nếu hai phần tử có cùng độ ưu tiên, heap không tự bảo đảm thứ tự FIFO. Muốn ổn định, có thể dùng khóa ghép (priority, sequence_number) để phá hòa theo thứ tự thêm vào.

Trong Python, thư viện `heapq` cung cấp các thao tác heap min-heap trên list; nó dùng cùng quy ước 0-based và không bọc list thành một lớp cây có con trỏ.

## 14. Kiểm tra heap invariant và các trường hợp biên

Một validator min-heap có thể kiểm tra mọi phần tử con không nhỏ hơn cha:

~~~python
def is_min_heap(values: list[int]) -> bool:
    n = len(values)

    for i in range(1, n):
        parent = (i - 1) // 2
        if values[parent] > values[i]:
            return False

    return True


assert is_min_heap([])
assert is_min_heap([5])
assert is_min_heap([1, 4, 2, 9, 7, 5])
assert not is_min_heap([1, 4, 0])
~~~

Nếu heap được biểu diễn bằng mảng 0-based, chỉ cần kiểm tra từng index từ 1 tới n−1; không cần dựng lại cây. Validator chạy O(n) thời gian và O(1) bộ nhớ phụ trợ.

### Các trường hợp biên cần chú ý

- **Heap rỗng:** peek và pop cần báo lỗi hoặc trả kết quả vắng mặt theo hợp đồng API.
- **Một phần tử:** pop làm mảng rỗng; không sift-down.
- **Hai phần tử:** gốc chỉ có con trái; không truy cập con phải ngoài phạm vi.
- **Số phần tử lẻ/chẵn:** không giả định mọi nút trong đều có hai con.
- **Khóa trùng:** min-heap cho phép cha bằng con nếu invariant dùng <=; không cần loại bỏ duplicate.
- **Ưu tiên bằng nhau:** nếu cần thứ tự ổn định, thêm sequence number.
- **So sánh tùy chỉnh:** comparator phải nhất quán; giá trị NaN hoặc thứ tự không toàn phần có thể phá giả định.

## 15. Những lỗi thường gặp

1. **Trộn công thức 0-based và 1-based.** Phải chọn một quy ước và dùng xuyên suốt.
2. **Quên kiểm tra biên con.** Chỉ số tính được không đồng nghĩa phần tử tồn tại.
3. **Nhầm cây hoàn chỉnh với cây đầy đủ/perfect.** Heap có thể thiếu các nút ở mức cuối nhưng phải lấp từ trái sang phải.
4. **Chỉ giữ heap-order mà bỏ qua shape invariant.** Khi đó công thức chỉ số không còn mô tả đúng cây hoàn chỉnh.
5. **Cho rằng mảng heap đã sắp xếp.** Nó chỉ có quan hệ cha–con.
6. **Dùng heap để tìm khóa tùy ý.** Tìm kiếm worst-case O(n), không phải O(log n).
7. **Trong sift-down chọn con lớn hơn ở min-heap.** Phải đổi với con nhỏ hơn để giữ cả hai cạnh.
8. **Sau pop quên giảm kích thước trước khi sift.** Phần tử cuối đã lấy ra không còn thuộc heap.
9. **Trong sift-up không cập nhật index sau swap.** Cần tiếp tục từ vị trí cha vừa nhận phần tử.
10. **Heapify từ lá lên nhưng bắt đầu sai index.** Nút trong cuối cùng của 0-based là n//2 - 1.
11. **Nghĩ heapify bottom-up là O(n log n).** Tổng công việc là O(n) vì phần lớn nút ở gần lá.
12. **Giả định mỗi nút trong luôn có hai con.** Nút cuối cùng có thể chỉ có con trái.
13. **Dùng comparator không nhất quán.** Quan hệ ưu tiên phải có thứ tự đủ ổn định.
14. **Mong heap ổn định khi priority bằng nhau.** Cần sequence number nếu muốn FIFO khi hòa.
15. **Dùng max-heap/min-heap ngược ý nghĩa ưu tiên.** Xác định rõ giá trị nhỏ hơn hay lớn hơn được lấy trước.

## 16. Bài tập tự kiểm tra

Dùng min-heap 0-based sau cho các câu 1–6:

~~~text
Index:  0  1  2  3  4  5
Value: [2, 4, 3, 9, 7, 5]
~~~

**Câu 1.** Tính parent, left child và right child của nút index 2. Con nào thực sự tồn tại?

**Câu 2.** Nút index 4 có cha ở index nào? Hãy kiểm tra bằng công thức 0-based.

**Câu 3.** Với n=6, liệt kê các index của nút trong và nút lá.

**Câu 4.** Nếu thêm giá trị 1, phần tử mới được thêm ở index nào? Mô tả các lần sift-up và mảng kết quả.

**Câu 5.** Nếu pop min khỏi heap ban đầu, phần tử nào được đưa lên gốc tạm thời? Sau sift-down, mảng heap hợp lệ là gì?

**Câu 6.** Tại sao khi sift-down min-heap phải chọn con nhỏ hơn trong hai con?

**Câu 7.** Viết công thức parent/left/right cho mảng 1-based và nêu vị trí gốc.

**Câu 8.** Một cây có thứ tự cha–con hợp lệ nhưng mức cuối có một khoảng trống bên trái và có nút ở bên phải. Nó có phải heap nhị phân lưu bằng mảng theo công thức chuẩn không? Vì sao?

**Câu 9.** Tại sao peek O(1) còn pop O(log n)?

**Câu 10.** Vì sao heapify bottom-up O(n), trong khi push từng phần tử có thể O(n log n)?

**Câu 11.** Một ứng dụng cần lấy task có deadline sớm nhất. Nên dùng min-heap hay max-heap nếu deadline nhỏ hơn nghĩa là sớm hơn? Nếu hai task cùng deadline và cần FIFO thì bổ sung gì?

**Câu 12.** So sánh heap và BST cân bằng khi cần lấy phần tử nhỏ nhất, tìm khóa bất kỳ và duyệt tất cả khóa tăng dần.

### Gợi ý đáp án

1. Với i=2: parent=(2−1)//2=0; left=5; right=6. Index 5 tồn tại, index 6 không tồn tại.
2. parent(4)=(4−1)//2=1.
3. Nút trong: 0, 1, 2. Nút lá: 3, 4, 5.
4. Thêm 1 ở index 6; cha index 2 có giá trị 3 nên đổi chỗ, sau đó cha index 0 có giá trị 2 nên đổi tiếp. Mảng: **[1, 4, 2, 9, 7, 5, 3]**.
5. Đưa phần tử cuối 5 lên gốc tạm thời: [5, 4, 3, 9, 7]. Sift với con nhỏ hơn 3: [3, 4, 5, 9, 7].
6. Nếu đổi với con lớn hơn, con nhỏ hơn còn lại vẫn nhỏ hơn cha mới và vi phạm min-heap.
7. Gốc index 1; parent=i//2; left=2i; right=2i+1.
8. Không. Vi phạm shape invariant của complete binary tree; các công thức index chuẩn giả định mức cuối lấp liên tục từ trái sang phải.
9. Peek chỉ đọc index 0. Pop thay gốc bằng phần tử cuối rồi đi xuống tối đa chiều cao O(log n).
10. Phần lớn nút ở gần lá nên sift-down rất ngắn; tổng công việc theo các tầng là O(n). Push riêng lẻ có thể đi lên O(log n) mỗi lần, lặp n lần thành O(n log n).
11. **Min-heap**. Thêm sequence_number vào khóa ghép (deadline, sequence_number) để task cùng deadline theo FIFO.
12. Heap lấy min O(1) và pop min O(log n), nhưng tìm khóa tùy ý O(n), duyệt tăng dần cần pop nhiều lần. BST cân bằng tìm khóa O(log n), lấy min O(log n) hoặc O(1) nếu giữ con trỏ min, và inorder Θ(n) cho toàn bộ thứ tự.

## Ghi nhớ

Heap nhị phân lưu bằng mảng vì nó luôn là **cây nhị phân hoàn chỉnh**, các nút được đặt liên tục theo level-order. Với mảng 0-based, parent(i)=(i−1)//2, left(i)=2i+1, right(i)=2i+2; với 1-based, parent(i)=i//2, left(i)=2i, right(i)=2i+1. Luôn kiểm tra index con có nhỏ hơn n trước khi truy cập.

**Shape invariant** bảo đảm ánh xạ mảng–cây; **heap-order invariant** bảo đảm cha có độ ưu tiên ít nhất bằng con trong min-heap (hoặc lớn nhất trong max-heap). Hai điều kiện này khác nhau và đều cần thiết. Thêm phần tử dùng **sift-up**, lấy gốc dùng **sift-down**, còn xây heap từ mảng bất kỳ bằng Floyd bottom-up tốn O(n).

Heap cho peek O(1), push/pop O(log n), heapify O(n), nhưng tìm khóa bất kỳ O(n). Nó phù hợp cho hàng đợi ưu tiên khi cần lấy min/max liên tục; nếu cần tra cứu theo khóa và duyệt toàn bộ theo thứ tự, hãy cân nhắc BST cân bằng hoặc cấu trúc khác.
