# Heap và hàng đợi ưu tiên

Một hệ thống học tập nhận hàng nghìn yêu cầu chấm bài. Có yêu cầu cần phản hồi ngay, có yêu cầu chạy nền; một số yêu cầu có thời hạn hoàn tất sớm hơn những yêu cầu khác. Nếu lưu tất cả vào hàng đợi FIFO, hệ thống xử lý theo thứ tự đến, không phản ánh mức độ khẩn cấp. Nếu sắp xếp lại toàn bộ danh sách mỗi khi có yêu cầu mới, chi phí có thể không cần thiết.

**Hàng đợi ưu tiên (priority queue)** giải quyết bài toán quản lý các tác vụ sao cho có thể nhanh chóng lấy ra tác vụ có **độ ưu tiên cao nhất** theo quy tắc đã định. **Heap**, đặc biệt là **binary heap**, là một cấu trúc dữ liệu phổ biến để triển khai hàng đợi ưu tiên hiệu quả.

Bài thuộc chương **Cấu trúc dữ liệu** của **COMPUTER_SCIENCE_FUNDAMENTALS**, xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp, rồi kết nối với hệ điều hành, mạng, cơ sở dữ liệu và các ứng dụng thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **hàng đợi FIFO** và **hàng đợi ưu tiên**, hiểu cấu trúc dữ liệu trừu tượng (ADT) khác cách triển khai cụ thể.
2. Giải thích bất biến của **min-heap**, **max-heap** và hình dạng **cây nhị phân hoàn chỉnh**.
3. Chuyển đổi giữa vị trí nút trong heap và chỉ số của mảng lưu trữ.
4. Mô phỏng các thao tác **insert/push**, **peek**, **extract/pop**, **sift-up** và **sift-down**.
5. Phân tích thời gian **O(1)**, **O(log n)** và cách xây heap bottom-up **O(n)**.
6. Viết và sử dụng hàng đợi ưu tiên trong Python với thư viện **heapq**.
7. Xử lý các phần tử **cùng độ ưu tiên**, cập nhật ưu tiên và xóa tác vụ với quy tắc rõ ràng.
8. Chọn heap cho bài toán **top-k**, trộn nhiều dãy đã sắp, tìm đường đi ngắn nhất và lập lịch tác vụ.
9. Phân biệt **heap sort** với **priority queue**, hiểu đánh đổi về tính ổn định, RAM và độ phức tạp.
10. Kiểm thử tính đúng của heap và bảo vệ hệ thống trước đầu vào sai, ưu tiên không nhất quán hoặc tải công việc lớn.

## 2. Hàng đợi ưu tiên là gì?

### 2.1. So sánh với hàng đợi thường

**Queue (hàng đợi FIFO)** lấy ra phần tử được đưa vào sớm nhất: **First In, First Out**. Nếu thêm A, B, C thì lấy ra A, rồi B, rồi C.

**Priority queue (hàng đợi ưu tiên)** lấy ra phần tử có mức ưu tiên tốt nhất theo quy tắc so sánh, **không nhất thiết là phần tử đến trước**.

Giả sử giá trị số **nhỏ hơn nghĩa là khẩn cấp hơn**:

| Thứ tự đến | Tác vụ | Priority |
| ---: | --- | ---: |
| 1 | A: tạo báo cáo nền | 5 |
| 2 | B: phản hồi lỗi hệ thống | 1 |
| 3 | C: gửi thông báo | 3 |
| 4 | D: xử lý yêu cầu khẩn cấp | 0 |

FIFO lấy A trước. Priority queue kiểu **min-priority** lấy D trước, tiếp theo B, C, A nếu tất cả tác vụ đã có trong hàng đợi trước khi bắt đầu lấy.

**Lưu ý:** Nếu tác vụ đang được một worker thực thi, việc thêm tác vụ khẩn cấp mới không tự động khiến tác vụ đang chạy bị tạm dừng. Hàng đợi ưu tiên thường quyết định **tác vụ nào sẽ được chọn kế tiếp**, còn khả năng ngắt hoặc ưu tiên lại công việc đang chạy thuộc về cơ chế lập lịch khác.

### 2.2. Giao diện trừu tượng của priority queue

Một priority queue có thể cung cấp:

| Thao tác | Ý nghĩa |
| --- | --- |
| **insert(x, priority)** | Thêm một phần tử và độ ưu tiên |
| **peek()** | Xem phần tử ưu tiên nhất mà chưa loại |
| **extract() / pop()** | Lấy và loại phần tử ưu tiên nhất |
| **is_empty()** | Kiểm tra rỗng |
| **update_priority(id, p)** | Thay đổi độ ưu tiên nếu giao diện có hỗ trợ |
| **remove(id)** | Xóa theo định danh nếu giao diện có hỗ trợ |

Hai thao tác cuối không bắt buộc có trong mọi thư viện heap. Không nên giả định một cấu trúc chỉ hỗ trợ push/pop có thể cập nhật hoặc xóa phần tử bất kỳ trong O(log n) nếu không có thêm cấu trúc định vị.

### 2.3. Min-priority và max-priority

Nếu số nhỏ hơn được chọn trước, ta dùng **min-priority queue**. Nếu số lớn hơn được chọn trước, ta dùng **max-priority queue**.

Ví dụ:

- **Lịch sự kiện:** Sự kiện có thời điểm xảy ra sớm nhất được xử lý trước → min-heap theo thời điểm.
- **Top điểm cao:** Điểm cao nhất được lấy trước → max-heap theo điểm.
- **Duy trì k điểm cao nhất:** Min-heap kích thước k giữ phần tử *kém nhất trong top-k* ở đỉnh để dễ loại khi gặp ứng viên tốt hơn.

**“Ưu tiên cao nhất” là quy tắc nghiệp vụ, không đồng nghĩa với số lớn nhất.** Hãy định nghĩa rõ chiều so sánh trước khi chọn min-heap hay max-heap.

## 3. Heap là gì và không phải là gì?

**Heap** là họ cấu trúc dữ liệu duy trì một quan hệ thứ tự cục bộ. Loại thường gặp nhất là **binary heap (heap nhị phân)**.

Một binary heap phải đồng thời thỏa hai tính chất:

1. **Shape property:** Có hình dạng **cây nhị phân hoàn chỉnh**.
2. **Heap-order property:** Giá trị của cha có thứ tự phù hợp với giá trị của các con.

### 3.1. Cây nhị phân hoàn chỉnh

Một cây nhị phân hoàn chỉnh (*complete binary tree*) có:

- Mọi tầng, trừ có thể tầng cuối, được lấp đầy.
- Các nút trên tầng cuối được điền liên tục **từ trái sang phải**.

Ví dụ cây với bảy nút:

~~~mermaid
flowchart TD
    A["2"] --> B["5"]
    A --> C["3"]
    B --> D["9"]
    B --> E["8"]
    C --> F["6"]
    C --> G["7"]
~~~

Nếu thêm một nút nữa, nó được thêm vào vị trí trống bên trái nhất trên tầng tiếp theo, không đặt tùy ý.

Tính hoàn chỉnh giúp cây có chiều cao:

\[
h=\lfloor\log_2 n\rfloor
\]

với n≥1 nếu tính độ cao bằng số cạnh trên đường dài nhất từ gốc đến lá. Vì vậy số nút trên đường từ một lá tới gốc là O(log n).

### 3.2. Min-heap

Trong **min-heap**, với mọi cạnh cha → con:

\[
key(parent)\le key(child).
\]

Hệ quả: **nút gốc có khóa nhỏ nhất** toàn bộ heap. Các con có thể lớn hoặc nhỏ hơn nhau; heap **không** bắt buộc toàn bộ mảng đã được sắp xếp.

Một min-heap hợp lệ:

~~~text
             2
          /     \
         5       3
       /   \    / \
      9     8  6   7
~~~

Nút 5 lớn hơn nút 3 dù đứng bên trái. Điều đó **không vi phạm** min-heap: ta chỉ yêu cầu mỗi cha không lớn hơn con trực tiếp.

### 3.3. Max-heap

Trong **max-heap**, với mọi cạnh cha → con:

\[
key(parent)\ge key(child).
\]

Gốc chứa khóa lớn nhất. Ví dụ:

~~~text
             9
          /     \
         7       8
       /   \    / \
      2     5  6   3
~~~

### 3.4. Heap khác binary search tree

| Thuộc tính | Binary heap | Binary search tree (BST) |
| --- | --- | --- |
| Bất biến chính | Cha ≤ con (min-heap) hoặc cha ≥ con (max-heap) | Nhánh trái nhỏ hơn, nhánh phải lớn hơn theo quy tắc khóa |
| Truy cập phần tử tốt nhất | O(1) tại gốc | Phụ thuộc dạng BST; có thể tìm cực trị theo nhánh |
| Tìm một khóa bất kỳ | Thường O(n) nếu không có chỉ mục khác | O(h), có thể O(log n) nếu cây cân bằng |
| Hình dạng | Cây nhị phân hoàn chỉnh | BST không nhất thiết hoàn chỉnh |
| Lưu bằng mảng | Rất tự nhiên | Có thể nhưng thường dùng nút/liên kết |

**Heap không phải mảng đã sắp** và **không phải BST**. Đó là hai nhầm lẫn làm sai cách suy luận về tìm kiếm phần tử bất kỳ.

## 4. Biểu diễn binary heap bằng mảng

Do cây hoàn chỉnh, ta có thể lưu heap trong một mảng **không cần con trỏ cha/con**. Các vị trí được điền theo thứ tự tầng, từ trái sang phải.

Với chỉ số **bắt đầu từ 0**:

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor\quad(i>0),
\]

\[
left(i)=2i+1,\qquad right(i)=2i+2.
\]

Nếu chỉ số con ≥ n thì nút con ấy **không tồn tại**.

Min-heap ở Mục 3 được lưu là:

~~~text
Index:   0  1  2  3  4  5  6
Value:  [2, 5, 3, 9, 8, 6, 7]
~~~

Ví dụ nút ở vị trí i=2 có giá trị 3:

- Cha ở \(\lfloor(2-1)/2\rfloor=0\), giá trị 2.
- Con trái ở \(2\cdot2+1=5\), giá trị 6.
- Con phải ở \(2\cdot2+2=6\), giá trị 7.

### 4.1. Vì sao lưu bằng mảng hiệu quả?

- Không cần lưu hai tham chiếu con cho từng nút.
- Truy cập cha/con bằng công thức chỉ số.
- Dữ liệu nằm trong vùng bộ nhớ mảng động; có thể tận dụng tính liên tục bộ nhớ tốt hơn cấu trúc nút cấp phát rải rác.
- Thêm phần tử vào cuối mảng duy trì hình dạng hoàn chỉnh trước khi sửa thứ tự.

Chi phí cụ thể còn phụ thuộc ngôn ngữ và cách mảng lưu đối tượng. Trong Python, danh sách lưu **tham chiếu tới đối tượng**, nên không có nghĩa mọi dữ liệu của đối tượng nằm liên tiếp theo byte.

### 4.2. Công thức nếu đánh số từ 1

Một số tài liệu dùng mảng từ chỉ số 1:

\[
parent(i)=\lfloor i/2\rfloor,\quad left(i)=2i,\quad right(i)=2i+1.
\]

**Không được trộn hai hệ chỉ số.** Bài này sử dụng hệ **0-based**, phù hợp với danh sách Python.

## 5. Bất biến heap và ý nghĩa của phần tử gốc

Bất biến quan trọng của min-heap:

> Sau mỗi thao tác hoàn chỉnh, với mọi nút khác gốc, khóa của cha không lớn hơn khóa của nút.

Từ quan hệ bắc cầu:

\[
key(root)\le key(child)\le key(descendant)
\]

dọc theo mỗi đường đi từ gốc tới lá, ta suy ra **gốc có khóa nhỏ nhất**.

Nhưng không thể suy ra phần tử nhỏ thứ hai luôn ở vị trí cụ thể như **chỉ số 1**. Nó nằm trong số các con của gốc ở min-heap có ít nhất ba phần tử, nhưng thứ tự bên trong từng nhánh chưa được sắp toàn cục.

### 5.1. Hai bất biến phải cùng được giữ

1. **Hình dạng hoàn chỉnh:** Khi thêm, vị trí mới là ô cuối; khi bớt, lấy nút cuối thay vị trí gốc.
2. **Quan hệ thứ tự cha–con:** Sau khi thay đổi hình dạng, sửa heap bằng cách đưa một phần tử lên hoặc xuống.

Đây là lý do heap có những thao tác riêng **sift-up** và **sift-down**, thay vì gọi một thuật toán sắp xếp toàn bộ sau mỗi thay đổi.

## 6. Thêm phần tử: push và sift-up

Giả sử min-heap ban đầu:

~~~text
[2, 5, 3, 9, 8, 6, 7]
~~~

Ta thêm giá trị **1**.

### 6.1. Bước 1 — thêm ở cuối

~~~text
[2, 5, 3, 9, 8, 6, 7, 1]
                       ^
                    vị trí 7
~~~

Hình dạng cây vẫn hoàn chỉnh, nhưng 1 nhỏ hơn cha là 9 nên vi phạm thứ tự min-heap.

### 6.2. Bước 2 — so sánh với cha và đổi chỗ

Cha của vị trí 7 là vị trí 3, giá trị 9:

~~~text
[2, 5, 3, 1, 8, 6, 7, 9]
~~~

Giá trị 1 ở vị trí 3; cha của nó là vị trí 1, giá trị 5:

~~~text
[2, 1, 3, 5, 8, 6, 7, 9]
~~~

Giá trị 1 ở vị trí 1; cha là vị trí 0, giá trị 2:

~~~text
[1, 2, 3, 5, 8, 6, 7, 9]
~~~

Giá trị 1 đã tới gốc, heap hợp lệ.

### 6.3. Quy tắc sift-up

Trong min-heap, sau khi thêm ở cuối:

1. Đặt i là chỉ số phần tử vừa thêm.
2. Trong khi i>0 và khóa tại i **nhỏ hơn** khóa tại cha của i:
   - Đổi chỗ hai phần tử.
   - Đặt i thành chỉ số cha.
3. Dừng khi đã tới gốc hoặc cha không lớn hơn phần tử.

Với khóa bằng nhau, **không cần đổi chỗ** nếu dùng quy tắc so sánh nghiêm ngặt. Nhưng điều này **không đủ bảo đảm tính ổn định của toàn bộ priority queue** vì những thao tác pop về sau có thể làm đảo thứ tự các phần tử ngang khóa.

### 6.4. Độ phức tạp

Một phần tử đi qua tối đa chiều cao của heap:

\[
T_{push}(n)=O(\log n).
\]

Thêm vào cuối mảng động thường O(1) khấu hao; bước sửa heap O(log n) trường hợp xấu. Bộ nhớ phụ của sift-up lặp là O(1), không tính việc mảng cần chỗ chứa phần tử mới.

Trường hợp tốt nhất, phần tử mới không nhỏ hơn cha, nên sift-up chỉ cần O(1) phép so sánh.

## 7. Lấy phần tử ưu tiên nhất: pop và sift-down

Với min-heap:

~~~text
[1, 2, 3, 5, 8, 6, 7, 9]
~~~

Ta muốn **pop** phần tử nhỏ nhất là 1.

### 7.1. Bước 1 — lấy gốc, đưa nút cuối lên gốc

Lấy gốc 1 ra và chuyển phần tử cuối **9** tới gốc:

~~~text
[9, 2, 3, 5, 8, 6, 7]
~~~

Cây vẫn hoàn chỉnh, nhưng 9 lớn hơn các con 2 và 3, vi phạm thứ tự heap.

### 7.2. Bước 2 — chọn con nhỏ hơn để hoán đổi

So sánh 9 với hai con 2 và 3, chọn **2**:

~~~text
[2, 9, 3, 5, 8, 6, 7]
~~~

Giá trị 9 ở vị trí 1 có các con 5 và 8; chọn 5:

~~~text
[2, 5, 3, 9, 8, 6, 7]
~~~

Giá trị 9 ở vị trí 3 không còn con. Heap hợp lệ.

### 7.3. Quy tắc sift-down

1. Đặt i ở gốc hoặc vị trí cần sửa.
2. Tìm con có khóa **nhỏ nhất** giữa con trái và con phải đang tồn tại.
3. Nếu khóa tại i không lớn hơn khóa của con nhỏ nhất thì dừng.
4. Nếu lớn hơn, đổi chỗ với con đó và tiếp tục từ vị trí mới.

Nếu heap là **max-heap**, quy tắc đảo chiều: chọn **con lớn hơn** và đổi chỗ khi cha nhỏ hơn con đó.

### 7.4. Độ phức tạp

- **peek/root:** O(1), với điều kiện heap không rỗng.
- **pop:** O(log n) trường hợp xấu vì phần tử thay gốc có thể đi từ gốc xuống lá.
- **Bộ nhớ phụ** của sift-down lặp: O(1).

Nếu heap rỗng, pop phải trả lỗi hoặc giá trị báo rỗng theo hợp đồng giao diện. Python heapq.heappop trên list rỗng phát sinh **IndexError**.

## 8. Mô phỏng một heap nhị phân bằng Python

Đoạn mã dưới đây hiện thực **min-heap với các khóa số** để thấy thuật toán bên trong; trong dự án thật, nên ưu tiên thư viện chuẩn khi chỉ cần push/pop.

~~~python
class MinHeap:
    def __init__(self):
        self.data = []

    def __len__(self):
        return len(self.data)

    def peek(self):
        if not self.data:
            raise IndexError("peek from empty heap")
        return self.data[0]

    def push(self, value):
        a = self.data
        a.append(value)
        i = len(a) - 1

        while i > 0:
            parent = (i - 1) // 2
            if a[parent] <= a[i]:
                break
            a[parent], a[i] = a[i], a[parent]
            i = parent

    def pop(self):
        a = self.data
        if not a:
            raise IndexError("pop from empty heap")

        result = a[0]
        last = a.pop()

        if a:
            a[0] = last
            i = 0
            n = len(a)

            while True:
                left = 2 * i + 1
                if left >= n:
                    break

                right = left + 1
                smaller = left

                if right < n and a[right] < a[left]:
                    smaller = right

                if a[i] <= a[smaller]:
                    break

                a[i], a[smaller] = a[smaller], a[i]
                i = smaller

        return result


h = MinHeap()
for x in [7, 2, 9, 1, 5, 3]:
    h.push(x)

print(h.peek())                # 1
print([h.pop() for _ in range(len(h))])
# [1, 2, 3, 5, 7, 9]
~~~

### 8.1. Các trường hợp biên cần kiểm tra

- Heap rỗng: peek/pop phát sinh lỗi theo hợp đồng.
- Một phần tử: pop trả chính phần tử đó và heap trở thành rỗng.
- Hai phần tử: chỉ có con trái, không được truy cập con phải ngoài phạm vi.
- Nhiều phần tử bằng nhau: không vi phạm bất biến khi cha bằng con.
- Số âm và số 0: vẫn hợp lệ nếu dùng phép so sánh số thống nhất.
- Giá trị **NaN** hoặc các kiểu không so sánh được: cần chính sách dữ liệu, không nên đưa trực tiếp vào heap như các khóa số thông thường.

### 8.2. Bất biến và chứng minh ngắn

**Push:** Trước khi thêm, heap hợp lệ. Thêm phần tử ở cuối chỉ có thể vi phạm trên đường từ phần tử mới về gốc. Sift-up sửa từng cặp cha–con bị vi phạm và dừng khi quan hệ hợp lệ; các nhánh còn lại không đổi.

**Pop:** Trước khi lấy, gốc là phần tử nhỏ nhất. Đưa nút cuối vào gốc giữ hình dạng hoàn chỉnh; các nhánh còn lại vẫn có thứ tự. Sift-down đưa phần tử thay thế xuống đúng vị trí, khôi phục quan hệ cha–con.

Tính đúng không dựa trên việc mảng đã được sắp toàn bộ, mà dựa trên **bất biến cục bộ** kết hợp với hình dạng hoàn chỉnh.

## 9. Xây heap từ một mảng: vì sao heapify là O(n)?

Giả sử có sẵn n phần tử trong mảng và muốn biến nó thành heap.

Có hai cách:

1. **Lần lượt push:** n thao tác push, chặn trên thời gian O(n log n).
2. **Bottom-up heapify:** Bắt đầu từ nút trong cuối cùng và sift-down từng nút về phía gốc, tổng thời gian **O(n)**.

### 9.1. Thuật toán bottom-up

Mọi nút lá đều đã là một heap hợp lệ gồm đúng một nút. Với cách đánh số từ 0, các nút có con nằm ở những chỉ số:

\[
0,1,\ldots,\lfloor n/2\rfloor-1.
\]

Ta duyệt từ \(\lfloor n/2\rfloor-1\) về 0, gọi sift-down tại mỗi nút. Khi đến nút i, các cây con của nó đã được heapify.

Ví dụ bằng thư viện Python:

~~~python
import heapq

a = [9, 4, 7, 1, 3, 8, 2]
heapq.heapify(a)

print(a[0])  # 1
# Không giả định toàn bộ a được sắp tăng dần.
~~~

### 9.2. Tại sao không phải O(n log n)?

Nhìn sơ, có O(n) nút và mỗi sift-down tốn tối đa O(log n), nên O(n log n) là **chặn trên đúng nhưng lỏng**. Phân tích chặt hơn:

- Khoảng một nửa các nút là **lá**, không cần sift-down.
- Khoảng một phần tư số nút cách lá nhiều nhất một tầng.
- Khoảng một phần tám số nút cách lá nhiều nhất hai tầng.
- Chỉ rất ít nút ở gần gốc mới có thể đi xuống nhiều tầng.

Tổng công việc bị chặn bởi biểu thức dạng:

\[
T(n)\le Cn\sum_{h=0}^{\infty}\frac{h}{2^{h+1}}.
\]

Tổng chuỗi trên hội tụ về một hằng số, nên:

\[
\boxed{T_{heapify}(n)=O(n).}
\]

Với phép so sánh các khóa kích thước bị chặn, xây heap từ n phần tử cũng có chặn dưới Ω(n) trong mô hình này, nên thường nói **Θ(n)**.

### 9.3. Không nhầm heapify với sort

**heapify(a)** đưa a về trạng thái thỏa bất biến heap. Nó **không sắp toàn bộ phần tử trong mảng**.

Nếu muốn lấy tất cả phần tử theo thứ tự tăng dần, cần lặp **heappop** n lần, với tổng thời gian O(n log n). Đó là một tác vụ khác.

## 10. Dùng heapq trong Python

Thư viện chuẩn **heapq** cung cấp thao tác min-heap trên **list**.

~~~python
import heapq

h = []

heapq.heappush(h, 5)
heapq.heappush(h, 2)
heapq.heappush(h, 8)
heapq.heappush(h, 1)

print(h[0])                  # 1
print(heapq.heappop(h))      # 1
print(heapq.heappop(h))      # 2
print(len(h))                # 2
~~~

### 10.1. Một số thao tác phổ biến

| Hàm / thao tác | Ý nghĩa | Thời gian điển hình |
| --- | --- | --- |
| **heapq.heapify(h)** | Biến list thành min-heap tại chỗ | O(n) |
| **heapq.heappush(h, x)** | Thêm x | O(log n) |
| **heapq.heappop(h)** | Lấy phần tử nhỏ nhất | O(log n) |
| **h[0]** | Xem phần tử nhỏ nhất nếu h không rỗng | O(1) |
| **heapq.heappushpop(h, x)** | Đưa x vào rồi lấy phần tử nhỏ nhất trong một thao tác kết hợp | O(log n) trường hợp xấu |
| **heapq.heapreplace(h, x)** | Lấy phần tử nhỏ nhất cũ rồi đưa x vào | O(log n), yêu cầu heap không rỗng |
| **heapq.nsmallest(k, items)** | Lấy k phần tử nhỏ nhất | Phụ thuộc k và cách triển khai |
| **heapq.nlargest(k, items)** | Lấy k phần tử lớn nhất | Phụ thuộc k và cách triển khai |

**heappushpop** và **heapreplace** không giống nhau:

- heappushpop(h, x) trả **phần tử nhỏ nhất của heap sau khi thêm x**; x có thể chính là phần tử trả về, nên heap cũ có thể giữ nguyên.
- heapreplace(h, x) luôn trả **gốc cũ**, rồi đặt x vào heap; x có thể nhỏ hơn giá trị đã trả.

Ví dụ:

~~~python
h1 = [3, 5, 7]
heapq.heapify(h1)
print(heapq.heappushpop(h1, 1))  # 1
print(h1[0])                     # 3

h2 = [3, 5, 7]
heapq.heapify(h2)
print(heapq.heapreplace(h2, 1))  # 3
print(h2[0])                     # 1
~~~

Không dùng heapreplace trên heap rỗng: nó phát sinh IndexError.

### 10.2. Có sẵn max-heap không?

Một cách thông dụng với khóa số là đưa vào **giá trị âm**:

~~~python
import heapq

scores = [72, 95, 81]
max_heap = []

for score in scores:
    heapq.heappush(max_heap, -score)

print(-heapq.heappop(max_heap))  # 95
print(-heapq.heappop(max_heap))  # 81
~~~

Cách đảo dấu chỉ phù hợp với **khóa số có phép âm hợp lệ**; không thể áp dụng trực tiếp cho chuỗi hoặc đối tượng tùy ý. Với dữ liệu phức tạp, hãy xây khóa so sánh phù hợp hoặc dùng giao diện max-heap nếu môi trường Python cụ thể cung cấp và đã xác nhận phiên bản.

## 11. Đưa bản ghi có nhiều trường vào heap

Tác vụ thường không chỉ là một số:

~~~text
task_id: "grading-17"
priority: 2
created_at: "..."
payload: {...}
~~~

Một cách thông dụng là đẩy **tuple**, vì Python so sánh tuple theo thứ tự từ điển: so trường đầu tiên, nếu bằng thì so trường tiếp theo.

~~~python
import heapq

heap = []
heapq.heappush(heap, (3, "notify"))
heapq.heappush(heap, (1, "urgent"))
heapq.heappush(heap, (2, "grade"))

while heap:
    priority, name = heapq.heappop(heap)
    print(priority, name)

# 1 urgent
# 2 grade
# 3 notify
~~~

Trong ví dụ, số priority **nhỏ hơn nghĩa là được xử lý trước**. Nếu hai task có cùng priority, Python tiếp tục so sánh **name** theo thứ tự từ điển, nên kết quả **không dựa trên thời điểm thêm**.

### 11.1. Vấn đề khi hai khóa ngang nhau

Giả sử đẩy:

~~~python
heapq.heappush(heap, (1, {"task": "A"}))
heapq.heappush(heap, (1, {"task": "B"}))
~~~

Hai phần tử có cùng số 1; khi cần so sánh đến dictionary, Python không định nghĩa phép nhỏ hơn giữa hai dictionary trong Python 3. Thao tác có thể phát sinh **TypeError**. Thậm chí thao tác bị lỗi giữa chừng có thể khiến danh sách không còn đáng tin để tiếp tục dùng mà không kiểm tra.

Không nên dựa vào việc payload ngẫu nhiên có thể so sánh được. Cách tốt hơn là **tách khóa so sánh khỏi payload** và thêm một khóa phá hòa duy nhất.

## 12. Tính ổn định: dùng bộ đếm thứ tự đến

**Heap không tự bảo đảm FIFO giữa những phần tử bằng độ ưu tiên.** Nếu muốn các tác vụ cùng ưu tiên được phục vụ theo thứ tự thêm, hãy đưa **chỉ số thứ tự đến** vào khóa.

~~~python
import heapq
from itertools import count

sequence = count()
queue = []

def add_task(task, priority):
    heapq.heappush(
        queue,
        (priority, next(sequence), task)
    )

add_task({"name": "A"}, 2)
add_task({"name": "B"}, 1)
add_task({"name": "C"}, 2)
add_task({"name": "D"}, 1)

while queue:
    priority, order, task = heapq.heappop(queue)
    print(priority, order, task["name"])

# 1 1 B
# 1 3 D
# 2 0 A
# 2 2 C
~~~

Tuple được so sánh theo:

1. **priority** tăng dần;
2. **sequence** tăng dần nếu priority bằng nhau;
3. **task** không bao giờ cần đem ra so sánh vì sequence là duy nhất trong phạm vi hàng đợi.

Cách này đạt được thứ tự **ưu tiên trước, FIFO giữa các phần tử ngang ưu tiên** theo thời điểm thêm.

### 12.1. Phân biệt ổn định và tất định

- **Ổn định giữa khóa bằng nhau:** Bảo toàn thứ tự đến trong phạm vi queue.
- **Tất định:** Cùng thứ tự sự kiện và cùng quy tắc thì cho kết quả giống nhau.
- **Đúng thứ tự nghiệp vụ:** Có thể cần thêm deadline, loại công việc hoặc chính sách điều phối khác.

Trong hệ thống phân tán, thứ tự đến tại hai máy có thể khác nhau. Bộ đếm cục bộ chỉ ghi nhận **thứ tự nhận trong cùng một queue**, không tạo thứ tự nhân quả toàn cục của mọi sự kiện.

## 13. Thay đổi ưu tiên và xóa tác vụ: điểm khó của heap

Giả sử một tác vụ đang có ưu tiên 5 và được nâng thành ưu tiên 1. Ta muốn hàng đợi chọn nó sớm hơn.

**Heapq không cung cấp trực tiếp phương thức decrease-key theo task ID** hoặc xóa một task tùy ý trong O(log n). Vì sao?

- Heap biết vị trí phần tử trong mảng, nhưng **không có ánh xạ mặc định từ task ID tới chỉ số hiện tại**.
- Tìm một task bất kỳ bằng quét mảng có thể tốn O(n).
- Nếu đã biết vị trí, có thể sửa khóa và sift-up/sift-down theo hướng thích hợp, nhưng mọi lần hoán đổi phải cập nhật ánh xạ ID → chỉ số nếu có.

### 13.1. Cách 1 — indexed heap

Dùng thêm dictionary:

~~~text
task_id -> heap_index
~~~

Mỗi khi hai phần tử đổi chỗ, cập nhật chỉ số của cả hai. Khi đó có thể:

- Tìm vị trí task trung bình O(1).
- Sửa priority rồi sift-up hoặc sift-down O(log n).
- Xóa task bằng đổi chỗ với phần tử cuối rồi sửa heap O(log n).

Nhưng triển khai phức tạp hơn và cần giữ bất biến **dictionary luôn khớp vị trí thực trong heap**.

### 13.2. Cách 2 — lazy deletion

Một chiến lược dễ dùng với heapq là **không tìm/xóa phần tử cũ ngay**. Khi ưu tiên thay đổi:

1. Đưa một **entry mới** vào heap.
2. Cập nhật dictionary cho biết entry nào **còn hiệu lực** với task ID.
3. Khi pop gặp entry đã cũ, bỏ qua.
4. Chỉ trả entry đang hợp lệ.

~~~python
import heapq
from itertools import count

class UpdatablePriorityQueue:
    def __init__(self):
        self.heap = []
        self.current = {}  # task_id -> (priority, sequence)
        self.sequence = count()

    def add_or_update(self, task_id, priority):
        order = next(self.sequence)
        self.current[task_id] = (priority, order)
        heapq.heappush(self.heap, (priority, order, task_id))

    def remove(self, task_id):
        # O(1) trung bình; entry cũ còn nằm trong heap cho tới khi được pop.
        return self.current.pop(task_id, None) is not None

    def pop(self):
        while self.heap:
            priority, order, task_id = heapq.heappop(self.heap)
            if self.current.get(task_id) == (priority, order):
                del self.current[task_id]
                return task_id, priority
        raise IndexError("pop from empty priority queue")

    def __len__(self):
        # Số task còn hoạt động, không phải số entry trong heap.
        return len(self.current)


q = UpdatablePriorityQueue()
q.add_or_update("A", 5)
q.add_or_update("B", 2)
q.add_or_update("A", 1)

print(q.pop())  # ('A', 1)
print(q.pop())  # ('B', 2)
print(len(q))   # 0
~~~

### 13.3. Đánh đổi của lazy deletion

Ưu điểm:

- Không cần cập nhật chỉ số mỗi lần swap.
- Mỗi lần thêm/cập nhật dùng heappush O(log m), với m là **số entry đang lưu trong heap**, bao gồm entry hết hiệu lực.
- Mỗi entry hết hiệu lực được bỏ qua nhiều nhất một lần khi pop, nên chi phí bỏ qua có thể phân tích khấu hao qua một chuỗi thao tác.

Nhược điểm:

- **heap có thể chứa nhiều entry cũ**, lớn hơn nhiều so với số task đang hoạt động.
- Một lời gọi pop có thể phải lấy ra nhiều entry cũ, vì vậy **không bảo đảm O(log n) trường hợp xấu cho riêng một pop** nếu n chỉ đếm số task còn hoạt động.
- Nếu không có thao tác pop hoặc có quá nhiều lần cập nhật, bộ nhớ có thể tăng.

Khi cần hệ thống chạy dài hạn, cân nhắc **rebuild heap từ các entry còn hiệu lực** theo ngưỡng thích hợp, hoặc dùng indexed heap nếu yêu cầu cập nhật liên tục. Việc rebuild có chi phí O(m) theo số entry được xem xét, nhưng có thể khống chế kích thước heap.

## 14. Bài toán top-k: vì sao dùng min-heap để tìm điểm cao?

Giả sử có n bài làm và chỉ cần **k bài có điểm cao nhất**. Sắp toàn bộ n bản ghi có thể tốn O(n log n), dù chỉ xuất k phần tử.

Một cách làm là duy trì **min-heap kích thước k**:

1. Đưa k ứng viên đầu tiên vào heap.
2. Gốc heap là **ứng viên kém nhất trong top-k hiện có**.
3. Với ứng viên mới, nếu tốt hơn gốc, thay gốc bằng ứng viên mới.
4. Sau khi duyệt hết, heap chứa k ứng viên tốt nhất theo quy tắc đã định.
5. Nếu cần xuất theo thứ tự giảm, sắp hoặc pop k phần tử cuối cùng.

### 14.1. Mã Python có quy tắc phá hòa

Yêu cầu: điểm cao hơn ưu tiên hơn; nếu điểm bằng nhau, bài đến **sớm hơn** được chọn trước. Giả sử mỗi bản ghi có khóa số **score** hợp lệ.

~~~python
import heapq

def top_k(records, k):
    if type(k) is not int or k < 0:
        raise ValueError("k phai la so nguyen khong am")
    if k == 0:
        return []

    heap = []

    for index, record in enumerate(records):
        score = record["score"]

        # Khóa tốt hơn là (score lớn, index nhỏ).
        # Trong min-heap, ứng viên tệ nhất là tuple nhỏ nhất.
        entry = (score, -index, record)

        if len(heap) < k:
            heapq.heappush(heap, entry)
        elif entry[:2] > heap[0][:2]:
            heapq.heapreplace(heap, entry)

    # Trả điểm giảm dần, nếu hòa thì chỉ số gốc tăng dần.
    return [
        entry[2]
        for entry in sorted(heap, key=lambda e: (-e[0], -e[1]))
    ]


records = [
    {"id": "A", "score": 8},
    {"id": "B", "score": 9},
    {"id": "C", "score": 9},
    {"id": "D", "score": 7},
]

print([x["id"] for x in top_k(records, 2)])
# ['B', 'C']
~~~

Khóa \((score,-index)\) làm cho điểm cao là tốt hơn; với điểm hòa, bản ghi đến sớm có \(-index\) lớn hơn và vì vậy được giữ lại trước. **Index duy nhất** cũng ngăn Python phải so sánh trực tiếp các dictionary payload khi hai khóa số hòa.

### 14.2. Phân tích chi phí

Với n phần tử và k>0:

- Bộ nhớ giữ heap là **O(min(k,n))**.
- Mỗi ứng viên sau khi heap đầy cần tối đa O(log k) để thay gốc.
- Chi phí duyệt thường **O(n log k)** trong trường hợp xấu khi n≥k.
- Sắp k kết quả cuối để xuất theo thứ tự tốn **O(k log k)**.

Vì vậy có thể ghi tổng:

\[
T(n,k)=O(n\log(k+1)+k\log(k+1)).
\]

Nếu k nhỏ so với n, bộ nhớ và công việc thường thấp hơn sắp toàn bộ. Nếu k gần n, lợi ích giảm; có thể cân nhắc sorted hoặc một thuật toán khác.

### 14.3. Phải định nghĩa “top-k” khi đồng hạng

Có ít nhất hai chính sách:

1. **Trả đúng k bản ghi:** Phải có quy tắc phá hòa như thời gian hoặc ID.
2. **Trả tất cả bản ghi cùng hạng k:** Số kết quả có thể **lớn hơn k**, nên heap kích thước đúng k không tự chứa đủ mọi bản ghi đồng hạng.

Các chính sách này khác nhau cả về kết quả và chi phí bộ nhớ. Không thể chọn cấu trúc dữ liệu chính xác nếu chưa xác định ngữ nghĩa của “top-k”.

## 15. Heap sort: sắp xếp toàn bộ bằng heap

Heap còn là nền tảng của **heapsort**.

Để sắp mảng tăng dần theo kiểu **max-heap tại chỗ**:

1. Biến mảng thành max-heap.
2. Hoán đổi gốc (phần tử lớn nhất) với phần tử cuối vùng chưa sắp.
3. Giảm kích thước heap hiệu lực đi một.
4. Sift-down từ gốc để sửa heap.
5. Lặp tới khi không còn vùng chưa sắp.

~~~text
Max-heap ban đầu:   [9, 7, 8, 2, 5, 6, 3]
Lấy gốc 9:          [3, 7, 8, 2, 5, 6 | 9]
Sửa heap vùng trái: [8, 7, 6, 2, 5, 3 | 9]
Lấy gốc 8:          [... | 8, 9]
...
Cuối cùng:          [2, 3, 5, 6, 7, 8, 9]
~~~

Dấu **|** chia vùng heap chưa sắp và phần hậu tố đã được đưa vào đúng vị trí lớn nhất.

### 15.1. Độ phức tạp

- Xây max-heap bottom-up: O(n).
- Thực hiện n−1 lần lấy gốc và sửa heap: O(n log n).
- Tổng thời gian: **O(n log n)** cả trường hợp xấu.
- Phiên bản heapsort **thực sự sửa mảng tại chỗ** có thể dùng **O(1) bộ nhớ phụ** cho bước hoán đổi/sift-down lặp.

Nếu hiện thực bằng **tạo bản sao rồi liên tục heappop vào danh sách kết quả**, bộ nhớ phụ sẽ là **O(n)**. Phải phân biệt thuật toán heapsort tại chỗ với phiên bản dùng priority queue như một cấu trúc trung gian.

### 15.2. Heapsort có ổn định không?

**Heapsort tại chỗ thông dụng không ổn định**: các bản ghi bằng khóa có thể bị đổi thứ tự tương đối bởi thao tác hoán đổi gốc với phần tử cuối.

Nếu tính ổn định quan trọng, có thể:

- Chọn một thuật toán ổn định phù hợp (ví dụ merge sort theo cách gộp ổn định).
- Gắn **chỉ số gốc** làm tiêu chí phụ, nhưng khi đó phải tính thêm chi phí lưu chỉ số hoặc cách biểu diễn tương ứng.

Sắp xếp ổn định là **yêu cầu nghiệp vụ**, không phải tính chất tự có của heap.

## 16. Ứng dụng: Dijkstra và đường đi ngắn nhất

Trong đồ thị có hướng hoặc vô hướng với **trọng số cạnh không âm**, thuật toán **Dijkstra** tính khoảng cách ngắn nhất từ một đỉnh nguồn tới các đỉnh có thể tới được.

Priority queue lưu ứng viên:

~~~text
(khoảng cách tạm thời, đỉnh)
~~~

Mỗi lần, ta lấy ứng viên có **khoảng cách nhỏ nhất** để xử lý trước.

### 16.1. Ví dụ

~~~mermaid
flowchart LR
    A["A"] -->|4| B["B"]
    A -->|1| C["C"]
    C -->|2| B
    B -->|1| D["D"]
    C -->|7| D
~~~

Khoảng cách:

- A → C = 1.
- A → C → B = 1 + 2 = 3, ngắn hơn A → B = 4.
- A → C → B → D = 1 + 2 + 1 = 4, ngắn hơn A → C → D = 8.

### 16.2. Mã Python với heapq

~~~python
import heapq
from math import inf

def dijkstra(graph, source):
    # graph[u] = list các (v, weight), với weight >= 0.
    distances = {source: 0}
    heap = [(0, source)]

    while heap:
        dist_u, u = heapq.heappop(heap)

        # Bỏ bản ghi cũ: khoảng cách tốt hơn đã được tìm thấy.
        if dist_u != distances.get(u, inf):
            continue

        for v, weight in graph.get(u, []):
            if weight < 0:
                raise ValueError("Dijkstra yeu cau trong so khong am")

            candidate = dist_u + weight
            if candidate < distances.get(v, inf):
                distances[v] = candidate
                heapq.heappush(heap, (candidate, v))

    return distances


graph = {
    "A": [("B", 4), ("C", 1)],
    "B": [("D", 1)],
    "C": [("B", 2), ("D", 7)],
    "D": [],
}

print(dijkstra(graph, "A"))
# {'A': 0, 'B': 3, 'C': 1, 'D': 4}
~~~

Đoạn mã dùng **lazy duplicate entries**: khi tìm được khoảng cách nhỏ hơn, ta đẩy bản ghi mới thay vì tìm bản ghi cũ để decrease-key. Khi lấy bản ghi cũ ra, so với distances và bỏ qua.

**Giả định của ví dụ:** Trọng số số hữu hạn có phép so sánh hợp lệ, không có cạnh âm ở phần đồ thị được xử lý. Với phần mềm cần bảo đảm toàn đồ thị hợp lệ trước khi chạy, hãy kiểm tra dữ liệu trước; không chỉ kiểm tra các cạnh được truy cập khi duyệt.

### 16.3. Vì sao trọng số không âm quan trọng?

Dijkstra dựa trên ý tưởng: khi đỉnh có khoảng cách tạm thời nhỏ nhất được chọn xử lý trong điều kiện trọng số không âm, một đường đi khác qua các đỉnh chưa xử lý không thể làm khoảng cách ấy nhỏ hơn sau đó theo lập luận chuẩn của thuật toán.

Nếu có cạnh âm, kết luận đó không còn được bảo đảm. Cần chọn thuật toán khác như Bellman–Ford khi bài toán cho phép trọng số âm và cần phát hiện các chu trình âm phù hợp.

### 16.4. Độ phức tạp

Với danh sách kề, **V** đỉnh và **E** cạnh, mỗi lần cải thiện khoảng cách có thể đẩy một entry mới. Heap có thể chứa các bản ghi cũ, tối đa liên quan số lần cập nhật O(E).

Một chặn trên thuận tiện cho phiên bản dùng lazy heap là:

\[
O((V+E)\log(V+E))
\]

thời gian trong mô hình so sánh đơn vị, và **O(V+E)** bộ nhớ phụ trong trường hợp xấu (tính heap và distances). Với đồ thị đơn thông thường, người ta cũng thường viết thời gian O((V+E)log V), vì \(\log E=O(\log V)\) trong phạm vi E bị chặn đa thức theo V.

Nếu thuật toán hỗ trợ decrease-key với cấu trúc phù hợp, biểu thức chi phí có thể khác.

## 17. Ứng dụng: trộn k dãy đã sắp xếp

Giả sử có k tệp log, mỗi tệp đã sắp tăng theo thời gian. Cần tạo một luồng log hợp nhất theo thời gian mà không tải toàn bộ dữ liệu vào RAM.

**Ý tưởng:** Giữ **phần tử đầu hiện tại** của mỗi luồng trong min-heap. Mỗi lần lấy phần tử nhỏ nhất, xuất nó và đọc phần tử tiếp theo từ đúng luồng đã cung cấp phần tử đó.

### 17.1. Ví dụ

~~~text
Stream A: 1, 4, 9
Stream B: 2, 5, 8
Stream C: 3, 6, 7

Kết quả: 1, 2, 3, 4, 5, 6, 7, 8, 9
~~~

### 17.2. Mã Python

~~~python
import heapq

def merge_sorted_streams(streams):
    iterators = [iter(stream) for stream in streams]
    heap = []

    for stream_id, iterator in enumerate(iterators):
        value = next(iterator, None)
        if value is not None:
            heapq.heappush(heap, (value, stream_id))

    while heap:
        value, stream_id = heapq.heappop(heap)
        yield value

        next_value = next(iterators[stream_id], None)
        if next_value is not None:
            heapq.heappush(heap, (next_value, stream_id))


streams = [
    [1, 4, 9],
    [2, 5, 8],
    [3, 6, 7],
]
print(list(merge_sorted_streams(streams)))
# [1, 2, 3, 4, 5, 6, 7, 8, 9]
~~~

Đoạn mã giả định **None không phải giá trị dữ liệu hợp lệ**, vì None được dùng làm dấu kết thúc luồng. Nếu luồng có thể chứa None, hãy dùng một **sentinel object duy nhất** để phân biệt “hết dữ liệu” với “giá trị None hợp lệ”.

### 17.3. Độ phức tạp

Với N là tổng số phần tử của k luồng không rỗng:

- Heap có tối đa k entry.
- Mỗi phần tử được lấy ra một lần và hầu hết được thay bằng phần tử mới.
- Thời gian: **O(N log k)** khi k≥2.
- Bộ nhớ phụ cho heap và danh sách iterator: **O(k)**, không tính bộ nhớ mà chính các nguồn dữ liệu phải giữ.

Nếu các nguồn là **iterator đọc từ tệp**, ta có thể merge mà không cần giữ toàn bộ N phần tử trong RAM. Nhưng việc ghi toàn bộ kết quả vào **list**, như câu lệnh print ở ví dụ, sẽ dùng thêm O(N) bộ nhớ. Trong hệ thống streaming, hãy tiêu thụ generator và ghi đầu ra từng phần để giữ lợi thế bộ nhớ.

## 18. Ứng dụng: lập lịch sự kiện và hệ điều hành

### 18.1. Bộ xử lý sự kiện theo thời điểm

Một bộ mô phỏng sự kiện rời rạc có thể lưu:

~~~text
(timestamp, sequence, event)
~~~

Min-heap chọn sự kiện có timestamp nhỏ nhất; nếu hai sự kiện cùng mốc thời gian, sequence quy định thứ tự xử lý để kết quả dễ tái lập.

Ví dụ:

~~~python
import heapq
from itertools import count

seq = count()
events = []

heapq.heappush(events, (10, next(seq), "send_email"))
heapq.heappush(events, (3, next(seq), "retry_job"))
heapq.heappush(events, (3, next(seq), "refresh_cache"))

while events:
    timestamp, order, event = heapq.heappop(events)
    print(timestamp, event)

# 3 retry_job
# 3 refresh_cache
# 10 send_email
~~~

### 18.2. Scheduler và priority queue

Hệ điều hành hoặc runtime có thể dùng cấu trúc ưu tiên như một thành phần của bộ lập lịch, nhưng **chính sách lập lịch hoàn chỉnh** còn gồm:

- Công việc đang chạy có thể bị ngắt không?
- Tác vụ ưu tiên thấp có thể bị **starvation** không?
- Có giới hạn CPU cho từng tác vụ hoặc nhóm không?
- Có thời hạn (deadline) và độ dài tác vụ ước lượng không?
- Một tác vụ có thể chờ I/O hoặc bị khóa bởi tài nguyên không?
- Có nhiều lõi CPU, nhiều worker hoặc các mức ưu tiên động không?

**Heap giải quyết chọn phần tử ưu tiên nhất trong tập chờ**. Nó không tự bảo đảm tính công bằng, không tự lập lịch đa lõi, không kiểm soát tài nguyên và không tự cung cấp cơ chế ngắt một tác vụ đang chạy.

### 18.3. Starvation và aging

Nếu tác vụ ưu tiên cao liên tục tới, tác vụ ưu tiên thấp có thể chờ rất lâu. Một số hệ thống áp dụng **aging**: tăng dần ưu tiên của tác vụ chờ lâu.

Nhưng nếu ưu tiên thay đổi theo thời gian, heap phải được **cập nhật hoặc xây lại** cho phù hợp. Không thể chỉ thay đổi một trường priority bên trong đối tượng mà không sửa heap rồi kỳ vọng bất biến thứ tự vẫn đúng.

Một chính sách tốt phải xác định rõ **công bằng**, **thời gian chờ tối đa nếu có**, **SLA** và chi phí điều phối.

## 19. Ứng dụng: xử lý tác vụ từ mạng và cơ sở dữ liệu

Một dịch vụ nhận yêu cầu xử lý từ nhiều nguồn có thể dùng priority queue để điều phối:

~~~text
API / message broker
         |
         v
  Validate / authorize
         |
         v
   Priority queue
         |
         v
      Workers
         |
         v
   DB / Storage
~~~

### 19.1. Những câu hỏi nghiệp vụ cần làm rõ

- Priority là **số nhỏ trước** hay **số lớn trước**?
- Nếu bằng nhau, FIFO hay theo thời điểm tạo/ID?
- Có được **thay đổi priority** khi tác vụ đang chờ không?
- Tác vụ bị hủy hoặc hết hạn xử lý thế nào?
- Có giới hạn số tác vụ chờ và backpressure không?
- Khi worker chết, tác vụ đang xử lý được đưa lại queue thế nào?
- Có cần bảo đảm thứ tự toàn cục giữa nhiều máy không?
- Có cần lưu queue bền vững khi tiến trình khởi động lại không?

Một heap trong RAM **không tự là hàng đợi bền vững**. Nếu tiến trình dừng, các phần tử trong bộ nhớ có thể mất. Hệ thống cần cơ chế lưu trữ, xác nhận xử lý, retry và chống xử lý trùng phù hợp nếu nghiệp vụ yêu cầu.

### 19.2. Ưu tiên không đồng nghĩa thứ tự hoàn tất

Ngay cả khi tác vụ A được lấy khỏi queue trước B, A có thể hoàn tất sau B nếu:

- Có nhiều worker.
- A chờ mạng/đĩa lâu hơn.
- B nhỏ hơn hoặc ít phụ thuộc hơn.
- A được thử lại sau lỗi.

Vì vậy phải phân biệt **thứ tự chọn để bắt đầu xử lý** và **thứ tự hoàn tất**. Một priority queue không tự bảo đảm thứ tự hoàn tất của các tác vụ chạy song song.

### 19.3. Bảo vệ tài nguyên

Một dịch vụ có thể bị quá tải dù thao tác heap chỉ O(log n), vì:

- n tăng quá lớn, heap chiếm nhiều RAM.
- Thời gian thực thi task lớn hơn nhiều so với thời gian push/pop.
- Tác vụ có payload lớn; mỗi entry có thể giữ tham chiếu tới dữ liệu nặng.
- Tác vụ được cập nhật liên tục tạo nhiều entry cũ trong lazy-deletion heap.
- Nhiều producer gửi nhanh hơn tốc độ worker xử lý.

Cần chính sách **giới hạn hàng đợi**, **backpressure**, **đo độ dài queue và độ trễ chờ**, cùng cơ chế lưu trữ và xử lý lỗi phù hợp.

## 20. Concurrency: heapq khác PriorityQueue

Trong Python, **heapq** là tập hợp thuật toán thao tác trực tiếp trên list; nó **không cung cấp cơ chế đồng bộ hóa an toàn cho nhiều luồng cùng sửa heap**.

Nếu nhiều thread cùng push/pop một queue trong cùng tiến trình, có thể sử dụng **queue.PriorityQueue**, vốn được thiết kế có cơ chế khóa cho các thao tác queue.

~~~python
from queue import PriorityQueue
from itertools import count

q = PriorityQueue()
seq = count()

q.put((2, next(seq), "background"))
q.put((1, next(seq), "urgent"))
q.put((2, next(seq), "notify"))

print(q.get())  # (1, 1, 'urgent')
print(q.get())  # (2, 0, 'background')
print(q.get())  # (2, 2, 'notify')
~~~

### 20.1. Điều PriorityQueue không tự bảo đảm

- Không tự biến toàn bộ xử lý task thành một giao dịch.
- Không tự bảo đảm **hoàn tất theo thứ tự ưu tiên** nếu có nhiều consumer.
- Không tự đồng bộ dữ liệu giữa nhiều tiến trình hoặc nhiều máy.
- Không tự xử lý task thất bại, retry hay lưu bền vững.
- Không tự xác định chính sách công bằng giữa các mức ưu tiên.

**Thread-safe queue** chỉ giải quyết một phần vấn đề **truy cập đồng thời vào cấu trúc hàng đợi**. Tính đúng hệ thống còn phụ thuộc hợp đồng nghiệp vụ và các thao tác bên ngoài queue.

### 20.2. Khóa so sánh vẫn phải hợp lệ

PriorityQueue cũng có thể gặp lỗi so sánh tuple hoặc payload nếu những trường dùng làm khóa không có quan hệ thứ tự nhất quán. Bộ đếm thứ tự đến là một cách tránh so sánh trực tiếp payload khi priority bằng nhau.

## 21. Khi nào heap là lựa chọn tốt và khi nào không?

| Cấu trúc | Xem phần tử ưu tiên nhất | Thêm | Lấy phần tử ưu tiên nhất | Tìm/xóa phần tử bất kỳ | Đặc điểm |
| --- | --- | --- | --- | --- | --- |
| **Mảng chưa sắp** | O(n) để tìm | O(1) khấu hao ở cuối | O(n) để tìm và loại | O(n) tìm | Thêm nhanh, lấy min chậm |
| **Mảng đã sắp** | O(1) nếu cực trị ở đầu/cuối | O(n) để tìm chỗ và dịch | O(1) nếu cực trị ở cuối; O(n) nếu xóa đầu phải dịch | O(log n) tìm vị trí + O(n) dịch | Thuận tiện duyệt theo thứ tự toàn bộ |
| **Binary heap** | O(1) | O(log n) | O(log n) | O(n) để tìm nếu không có chỉ mục | Cân bằng push/pop |
| **Cây tìm kiếm cân bằng** | O(log n) để tìm cực trị không có con trỏ bổ trợ | O(log n) | O(log n) | O(log n) nếu có khóa định vị | Hỗ trợ tìm theo khóa và duyệt có thứ tự |
| **Hash map** | Không có thứ tự ưu tiên tự nhiên | O(1) trung bình | Không hỗ trợ min trực tiếp | O(1) trung bình theo khóa | Tra cứu định danh nhanh |

**Bảng mô tả các cách hiện thực tiêu biểu**, không phải bảo đảm cho mọi thư viện. Mảng đã sắp nếu cực trị ở đầu mà xóa phải dịch O(n); nếu giữ **min ở cuối** thì pop min có thể O(1), nhưng đưa phần tử mới vào vẫn phải dịch O(n). Phải nêu rõ hướng sắp và vị trí cực trị khi đánh giá.

### 21.1. Heap phù hợp khi

- Thường xuyên thêm phần tử mới.
- Thường xuyên lấy phần tử **tốt nhất hiện tại**.
- Không cần toàn bộ phần tử được sắp xếp sau mỗi thao tác.
- Có thể chấp nhận chi phí O(log n) cho thêm/lấy.
- Có giới hạn hoặc cơ chế kiểm soát số phần tử lưu.

### 21.2. Heap không tự giải quyết khi

- Muốn kiểm tra một ID có tồn tại trong queue thật nhanh mà không có chỉ mục.
- Muốn tìm phần tử đứng hạng thứ 17 liên tục.
- Muốn xóa bất kỳ phần tử nào theo ID với O(log n) mà không duy trì vị trí.
- Muốn duyệt tất cả phần tử theo thứ tự tăng mà không pop hoặc copy.
- Muốn FIFO tuyệt đối, không có ưu tiên — một deque thường đơn giản hơn.
- Muốn hàng đợi bền vững, phân tán, có giao dịch — cần thêm thành phần hệ thống.

## 22. Các biến thể heap và phạm vi bài học

### 22.1. d-ary heap

Một heap có thể có **d con mỗi nút**, thay vì chỉ hai con. Khi d là hằng số lớn hơn 1:

- Chiều cao khoảng \(O(\log_d n)\).
- Sift-up có thể qua ít tầng hơn.
- Sift-down có thể phải xét nhiều con mỗi tầng, nên số phép so sánh có thể tăng theo d.

Đây là một đánh đổi hữu ích trong một số cấu trúc hàng đợi ưu tiên, nhưng kết quả tốt nhất phụ thuộc cách cài đặt và loại workload.

### 22.2. Binomial heap và Fibonacci heap

Có những heap nâng cao hỗ trợ hiệu quả các thao tác như **merge (meld)** hoặc **decrease-key** theo các bảo đảm lý thuyết khác nhau.

Ví dụ, Fibonacci heap có chi phí decrease-key **O(1) khấu hao** trong mô hình lý thuyết thích hợp, nhưng cách hiện thực và hằng số có thể phức tạp hơn binary heap.

Không nên suy ra cấu trúc có Big-O tốt hơn trong một thao tác sẽ luôn chạy nhanh hơn cho mọi dữ liệu. Với nhu cầu push/pop thông thường, binary heap thường là lựa chọn đơn giản và hiệu quả.

### 22.3. Heap trong quản lý bộ nhớ khác binary heap

Từ **heap** cũng xuất hiện trong khái niệm **heap memory**: vùng cấp phát bộ nhớ động trong mô hình runtime. **Heap memory và heap data structure không phải cùng một khái niệm**.

Tên giống nhau nhưng:

- **Heap data structure:** duy trì thứ tự ưu tiên bằng quan hệ cha–con.
- **Heap memory:** cách quản lý vùng nhớ động cho đối tượng, có thể sử dụng nhiều thuật toán và cấu trúc nội bộ khác nhau.

Không nên nhầm hai khái niệm khi đọc tài liệu về hệ điều hành hoặc runtime.

## 23. Những lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cho rằng mảng heap đã sắp toàn bộ | Tra cứu hoặc duyệt sai | Chỉ dựa vào gốc là cực trị và bất biến cha–con |
| Quên điều kiện hình dạng hoàn chỉnh | Phân tích chiều cao sai | Chèn ở cuối, pop thay gốc bằng nút cuối |
| Dùng nhầm công thức 0-based và 1-based | Truy cập sai cha/con | Dùng nhất quán công thức chỉ số |
| Chỉ so sánh con trái khi sift-down | Bỏ qua con phải nhỏ hơn | Chọn con có khóa ưu tiên tốt nhất |
| Pop rỗng không kiểm tra | Gây IndexError ngoài dự kiến | Xác định hợp đồng rỗng |
| Cho rằng heap mặc nhiên stable | Các task ngang ưu tiên có thể đảo | Thêm sequence/tie-breaker |
| Đưa dictionary làm trường so sánh thứ hai | Có thể TypeError khi priority hòa | Dùng (priority, unique_order, payload) |
| Sửa trực tiếp priority bên trong heap | Vi phạm heap-order | Dùng update/sift đúng cách hoặc lazy deletion |
| Lazy deletion không dọn entry cũ | RAM tăng dù active task ít | Rebuild và đặt giới hạn |
| Dùng max-heap để giữ top-k lớn nhất | Khó loại phần tử kém nhất trong tập k | Thường dùng min-heap kích thước k |
| Dùng heapq chung cho nhiều thread không khóa | Rủi ro race condition | Dùng đồng bộ hoặc PriorityQueue |
| Dijkstra với cạnh âm | Không bảo đảm đúng | Xác thực trọng số, chọn thuật toán thích hợp |
| Bỏ qua chi phí task và I/O | Heap nhanh nhưng dịch vụ vẫn chậm | Đo end-to-end và kiểm soát tài nguyên |
| Dùng float NaN làm priority | Quan hệ so sánh không còn theo thứ tự mong đợi | Từ chối hoặc chuẩn hóa giá trị |
| Cho rằng ưu tiên quyết định thứ tự hoàn tất | Task song song kết thúc khác thứ tự | Phân biệt dequeue và completion |
| Quên thứ tự gốc trong top-k đồng hạng | Kết quả bất định/khó giải thích | Quy định tie-breaker rõ ràng |

## 24. Kiểm thử heap theo bất biến và hành vi

Một bộ kiểm thử tốt phải kiểm tra **không chỉ kết quả pop có tăng dần** mà còn cả hình dạng và quan hệ cha–con sau những chuỗi thao tác.

### 24.1. Hàm xác minh min-heap

~~~python
def is_min_heap(a):
    n = len(a)
    for i in range(n):
        left = 2 * i + 1
        right = 2 * i + 2

        if left < n and a[i] > a[left]:
            return False
        if right < n and a[i] > a[right]:
            return False

    return True


print(is_min_heap([1, 2, 3, 5, 8, 6, 7]))  # True
print(is_min_heap([5, 1, 3]))              # False
~~~

Vì mảng lưu các nút theo thứ tự tầng liên tục, hình dạng hoàn chỉnh đã được mã hóa bởi cách biểu diễn; hàm trên kiểm tra **heap-order property**. Nó giả định khóa có phép so sánh phù hợp.

### 24.2. Đối chiếu với sorted trên tập nhỏ

~~~python
import heapq

samples = [
    [],
    [5],
    [2, 2, 2],
    [9, -1, 3, 0, -7],
    list(range(20, -1, -1)),
]

for values in samples:
    heap = values[:]
    heapq.heapify(heap)

    assert is_min_heap(heap)
    popped = [heapq.heappop(heap) for _ in range(len(heap))]

    assert popped == sorted(values)

print("All sample heap checks passed")
~~~

Việc đối chiếu với sorted là kiểm thử **hành vi lấy ra phần tử nhỏ nhất liên tiếp**. Với priority queue chứa payload và tie-breaker, cần kiểm tra thêm các quy tắc **đồng hạng**, **hủy**, **cập nhật** và **entry hết hiệu lực**.

### 24.3. Kiểm thử tính đúng và tài nguyên

Nên có những ca:

- Heap rỗng, một phần tử và hai phần tử.
- Mảng đã tăng dần, giảm dần, ngẫu nhiên.
- Nhiều khóa bằng nhau; khóa âm và 0.
- Dãy push/pop xen kẽ; pop hết rồi dùng lại queue.
- Cập nhật cùng task ID nhiều lần.
- Xóa một task có entry cũ vẫn ở heap.
- Số lượng lớn phần tử, kiểm tra tăng trưởng bộ nhớ.
- Task producer nhanh hơn consumer; queue đầy.
- Dữ liệu ưu tiên không hợp lệ hoặc giá trị không so sánh được.

Kiểm thử hữu hạn giúp phát hiện lỗi, còn lập luận về bất biến push/pop giúp giải thích **vì sao cấu trúc đúng cho mọi chuỗi thao tác hợp lệ**, không chỉ với các mẫu đã thử.

## 25. Bài tập vận dụng

### Bài 1 — Priority queue hay FIFO?

Một hệ thống nhận A(priority=4), B(priority=1), C(priority=3), D(priority=1) theo thứ tự A, B, C, D. Giả sử **số nhỏ hơn được phục vụ trước**, mọi phần tử đều đã vào queue trước khi lấy ra.

1. FIFO trả thứ tự nào?
2. Priority queue trả nhóm ưu tiên theo thứ tự nào?
3. Nếu cần FIFO giữa các task bằng priority, kết quả cụ thể là gì?

### Bài 2 — Kiểm tra min-heap

Mảng nào là min-heap hợp lệ?

~~~text
A = [1, 4, 2, 8, 7, 3]
B = [1, 5, 2, 3, 7, 4]
C = [2, 3, 4, 5, 8, 7]
~~~

Giải thích dựa trên quan hệ cha–con, không dựa vào việc dãy đã được sắp toàn bộ.

### Bài 3 — Chỉ số cha và con

Trong heap 0-based có n=11, nút i=4 có cha, con trái và con phải tại chỉ số nào? Hai chỉ số con có hợp lệ không?

### Bài 4 — Sift-up

Min-heap ban đầu là:

~~~text
[2, 5, 3, 9, 8, 6, 7]
~~~

Thêm 1 bằng push. Hãy ghi từng mảng sau mỗi lần đổi chỗ cho đến khi hợp lệ.

### Bài 5 — Sift-down

Với min-heap:

~~~text
[1, 2, 3, 5, 8, 6, 7, 9]
~~~

Thực hiện pop. Giá trị trả về là gì? Sau khi chuyển nút cuối lên gốc, các bước sửa heap ra sao?

### Bài 6 — Độ phức tạp

Hãy nêu Big-O thời gian của: peek, push, pop, heapify bottom-up, push n phần tử lần lượt, pop n phần tử sau khi đã xây heap.

### Bài 7 — Tại sao heapify không phải O(n log n)?

Giải thích vì sao việc gọi sift-down tại khoảng n/2 nút không nhất thiết tốn n log n trong phân tích chặt, dù mỗi sift-down có chặn trên O(log n).

### Bài 8 — Tuple và tính ổn định

Vì sao priority queue lưu (priority, payload) có thể lỗi khi hai priority bằng nhau và payload không so sánh được? Cách giải quyết bằng bộ đếm thứ tự đến là gì?

### Bài 9 — Lazy deletion

Một task X được thêm với priority 5, sau đó cập nhật thành priority 1 bằng cách thêm entry mới. Vì sao không thể chỉ pop mọi entry như nhau? Với 10.000 lần cập nhật mà ít lần pop, bộ nhớ heap có vấn đề gì?

### Bài 10 — Top-k

Có điểm:

~~~text
A=8, B=9, C=7, D=10, E=9
~~~

Cần top-3, nếu hòa thì bản ghi đến sớm hơn đứng trước. Kết quả là gì? Vì sao dùng **min-heap kích thước 3** thay vì max-heap toàn bộ n phần tử?

### Bài 11 — Dijkstra

Đồ thị có cạnh A→B trọng số 4, A→C trọng số 1, C→B trọng số 2, B→D trọng số 1, C→D trọng số 7. Khoảng cách ngắn nhất từ A tới B, C, D là bao nhiêu? Vì sao có entry tới B với khoảng cách 4 trở thành cũ?

### Bài 12 — Merge k streams

Ba dãy đã sắp là [1,4,9], [2,5,8] và [3,6,7]. Nêu các phần tử đầu cần đưa vào heap, thứ tự kết quả và độ phức tạp theo N tổng phần tử, k số dãy.

### Bài 13 — Heap sort và bộ nhớ

Heapsort dùng max-heap tại chỗ có thời gian xấu nhất và bộ nhớ phụ điển hình thế nào? Nếu sao chép mảng rồi tạo một danh sách kết quả bằng heappop, kết luận bộ nhớ phụ có giữ nguyên không? Heapsort thông dụng có ổn định không?

### Bài 14 — Thiết kế hàng đợi tác vụ

Một dịch vụ chấm bài có task khẩn cấp, task nền, task bị hủy, task thay đổi ưu tiên và nhiều worker. Nêu ít nhất sáu yêu cầu cần đặc tả trước khi chọn cấu trúc và cách triển khai; phân biệt ưu tiên lấy task với thứ tự hoàn tất.

### Bài 15 — So sánh các cấu trúc

Với n task, hệ thống chủ yếu **thêm** và **lấy task ưu tiên nhất**. So sánh mảng chưa sắp, mảng đã sắp, binary heap và cây tìm kiếm cân bằng. Khi nào heap có lợi hơn và khi nào một cấu trúc hỗ trợ tra cứu/xóa tùy ý có thể hữu ích hơn?

## 26. Gợi ý lời giải

**Bài 1.** FIFO: A, B, C, D. Theo mức ưu tiên: nhóm priority 1 trước, rồi 3, rồi 4. Nếu FIFO giữa các task đồng mức thì thứ tự **B, D, C, A**.

**Bài 2.** A hợp lệ: cha 1 ≤ 4,2; cha 4 ≤ 8,7; cha 2 ≤ 3. B không hợp lệ vì phần tử 5 ở chỉ số 1 lớn hơn con 3 ở chỉ số 3. C hợp lệ vì mọi cha đều không lớn hơn con. Hai mảng hợp lệ không cần tăng dần toàn bộ.

**Bài 3.** Cha \(\lfloor(4-1)/2\rfloor=1\); con trái 9, con phải 10. Cả hai hợp lệ vì đều nhỏ hơn n=11.

**Bài 4.** Thêm cuối: [2,5,3,9,8,6,7,1]. Đổi với 9: [2,5,3,1,8,6,7,9]. Đổi với 5: [2,1,3,5,8,6,7,9]. Đổi với 2: **[1,2,3,5,8,6,7,9]**.

**Bài 5.** Pop trả **1**. Đặt 9 lên gốc: [9,2,3,5,8,6,7]; đổi với 2: [2,9,3,5,8,6,7]; đổi với 5: **[2,5,3,9,8,6,7]**.

**Bài 6.** Peek O(1); push O(log n); pop O(log n); bottom-up heapify O(n); n lượt push O(n log n); n lượt pop O(n log n) trong trường hợp xấu.

**Bài 7.** Phần lớn nút ở gần lá, chỉ có rất ít nút gần gốc có thể đi xuống nhiều tầng. Tổng chi phí theo chiều cao nút bị chặn bởi \(n\sum_{h\ge0}h/2^{h+1}=O(n)\).

**Bài 8.** Khi priority hòa, tuple so sang payload; nếu payload không so sánh được (như dictionary) sẽ gây lỗi. Dùng **(priority, sequence_duy_nhất, payload)** để sequence phá hòa và giữ thứ tự đến.

**Bài 9.** Entry priority 5 đã cũ; nếu không kiểm tra entry hợp lệ, nó có thể được trả lại như một task thứ hai hoặc làm sai lịch. Nhiều lần cập nhật tạo nhiều entry cũ, heap có thể chiếm O(số lần cập nhật) chứ không chỉ O(số task hoạt động). Cần dọn khi pop hoặc rebuild theo chính sách.

**Bài 10.** Top-3: **D(10), B(9), E(9)**. Min-heap kích thước k giữ ứng viên kém nhất trong top-k ở gốc để nhanh chóng loại khi gặp điểm cao hơn. Bộ nhớ O(k) thay vì giữ n entry trong một heap toàn bộ.

**Bài 11.** A→C=1; A→C→B=3; A→C→B→D=4. Entry B với dist 4 được tạo từ cạnh A→B; sau đó tìm được dist 3 qua C, nên khi pop entry 4 phải bỏ qua như bản ghi cũ.

**Bài 12.** Ban đầu đẩy (1,A), (2,B), (3,C). Kết quả **1,2,3,4,5,6,7,8,9**. Thời gian O(N log k), bộ nhớ phụ O(k), chưa tính lưu toàn bộ kết quả nếu người dùng chọn tạo một list.

**Bài 13.** Heapsort tại chỗ có thời gian xấu nhất O(n log n), bộ nhớ phụ O(1) nếu dùng sift-down lặp. Nếu sao chép và tạo list kết quả, bộ nhớ phụ trở thành O(n). Heapsort tại chỗ thông dụng **không ổn định**.

**Bài 14.** Cần hỏi: số nhỏ hay lớn có nghĩa ưu tiên cao; xử lý khi đồng mức; có deadline không; tác vụ được hủy/cập nhật thế nào; số worker; giới hạn RAM và queue; cần lưu bền vững không; lỗi/retry; quyền xử lý; chính sách công bằng; có cần thứ tự xác định toàn cục không. Priority queue chọn **task để bắt đầu**, không bảo đảm task được **hoàn tất theo cùng thứ tự** khi có nhiều worker hoặc I/O khác nhau.

**Bài 15.** Mảng chưa sắp có thêm O(1) khấu hao nhưng lấy min O(n); mảng đã sắp thường phải chèn O(n); heap có thêm/lấy min O(log n), peek O(1); cây cân bằng hỗ trợ thêm/tìm/xóa theo khóa O(log n) khi có cách định vị. Heap thường hợp lý nếu chủ yếu cần **phần tử tốt nhất hiện tại**, nhưng nếu phải tìm/xóa theo ID thường xuyên, có thể dùng **indexed heap** hoặc cấu trúc có chỉ mục hỗ trợ truy xuất phù hợp.

## 27. Danh sách tự kiểm tra

Trước khi dùng heap hoặc thiết kế hàng đợi ưu tiên:

- [ ] Đã xác định **chiều ưu tiên**: số nhỏ trước hay số lớn trước?
- [ ] Đã phân biệt **priority queue như ADT** và **binary heap như cách triển khai**?
- [ ] Heap có duy trì cả **cây hoàn chỉnh** và **quan hệ cha–con**?
- [ ] Đã dùng đúng công thức cha/con cho **mảng 0-based**?
- [ ] Push có thêm cuối và sift-up? Pop có thay gốc bằng nút cuối và sift-down?
- [ ] Đã xác định cách xử lý heap rỗng?
- [ ] Đã phân biệt heap với **BST** và mảng đã sắp?
- [ ] Đã dùng **heapify O(n)** khi xây từ một mảng lớn có sẵn?
- [ ] Có cần **FIFO giữa các khóa bằng nhau**, và có sequence phá hòa?
- [ ] Payload có thể là kiểu không so sánh được không?
- [ ] Priority có thể chứa None/NaN hoặc nhiều kiểu dữ liệu không tương thích không?
- [ ] Có cần đổi ưu tiên hoặc xóa theo ID không?
- [ ] Nếu dùng lazy deletion, có kiểm soát **entry cũ** và RAM?
- [ ] Với top-k, đã xác định **đúng k hay bao gồm đồng hạng**?
- [ ] Với Dijkstra, đã bảo đảm **cạnh không âm** và xử lý entry cũ?
- [ ] Với merge luồng, đã phân biệt sentinel kết thúc với dữ liệu hợp lệ?
- [ ] Với queue nhiều thread, đã dùng cơ chế đồng bộ phù hợp?
- [ ] Với hệ thống phân tán, đã xét lưu bền vững, retry và tính nhất quán?
- [ ] Đã phân tích thời gian/bộ nhớ theo **n, k, V, E** và chi phí xử lý task?
- [ ] Đã kiểm thử bất biến heap, các trường hợp biên và dữ liệu lớn?

## 28. Tổng kết

**Priority queue** là cấu trúc dữ liệu trừu tượng quản lý các phần tử theo **thứ tự ưu tiên** thay vì chỉ theo thứ tự đến. **Binary heap** là một cách triển khai hiệu quả nhờ hai bất biến: hình dạng **cây nhị phân hoàn chỉnh** và thứ tự **cha–con** theo min-heap hoặc max-heap.

Với heap nhị phân lưu bằng mảng, **peek** ở gốc tốn O(1), **push/pop** tốn O(log n) trường hợp xấu, còn xây heap từ mảng bằng **bottom-up heapify** tốn O(n). Heap không sắp xếp toàn bộ các phần tử và không tự bảo đảm tính ổn định giữa những task ngang ưu tiên. Cập nhật hoặc xóa theo định danh cần thêm cơ chế như **indexed heap** hoặc **lazy deletion**.

Các ứng dụng điển hình gồm **top-k**, **heapsort**, **Dijkstra**, **trộn nhiều luồng đã sắp**, **bộ mô phỏng sự kiện** và **lập lịch tác vụ**. Nhưng khi triển khai trong hệ thống thật, còn phải cân nhắc tính công bằng, thứ tự hoàn tất, cạnh tranh đồng thời, giới hạn RAM, dữ liệu không tin cậy, lưu trữ bền vững và độ trễ mạng.

Câu hỏi quan trọng là: **“Tôi cần lấy phần tử ưu tiên nhất nhanh đến đâu, có phải cập nhật hoặc xóa phần tử tùy ý không, và các quy tắc nghiệp vụ nào quyết định thứ tự trong trường hợp hòa?”** Trả lời rõ những câu hỏi này giúp chọn đúng cấu trúc, phân tích được chi phí và xây dựng hệ thống dễ kiểm chứng.

