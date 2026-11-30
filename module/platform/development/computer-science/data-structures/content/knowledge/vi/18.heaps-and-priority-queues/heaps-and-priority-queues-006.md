# Xây heap từ dưới lên với chi phí tuyến tính

Khi đã có một mảng chưa sắp xếp gồm n phần tử và muốn biến nó thành heap, có hai cách thường gặp: chèn từng phần tử vào heap đang rỗng, hoặc **xây heap từ dưới lên** (*bottom-up heap construction*). Cách thứ hai bắt đầu ở các nút cha cuối cùng, sửa từng cây con để thành heap, rồi đi ngược dần về gốc. Dù một lần sift-down có thể tốn O(log n), tổng chi phí của toàn bộ quá trình chỉ là **O(n)**.

Điểm dễ nhầm là: “n nút, mỗi nút có thể đi xuống O(log n)” không có nghĩa tổng thời gian là O(n log n). Hầu hết nút nằm gần lá nên chỉ có thể đi xuống một hoặc vài mức; chỉ một số rất ít nút gần gốc mới có thể đi xa. Khi cộng chi phí theo chiều cao từng nút, tổng là tuyến tính.

Bài thuộc chương **Heap và hàng đợi ưu tiên** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này giải thích biểu diễn heap bằng mảng, thuật toán bottom-up, chứng minh tính đúng, phân tích O(n), so sánh với chèn lặp và triển khai bằng Python.

## 1. Heap nhị phân và bất biến cần giữ

Heap nhị phân (*binary heap*) là cây nhị phân hoàn chỉnh (*complete binary tree*) thỏa bất biến thứ tự giữa cha và con.

Có hai dạng phổ biến:

- **Max-heap:** khóa của mỗi nút cha lớn hơn hoặc bằng khóa của từng con. Gốc chứa phần tử lớn nhất.
- **Min-heap:** khóa của mỗi nút cha nhỏ hơn hoặc bằng khóa của từng con. Gốc chứa phần tử nhỏ nhất.

Ví dụ max-heap:

~~~text
             90
           /    \
         70      80
        /  \    /  \
       20  50  60  30
~~~

Mỗi cạnh cha–con thỏa cha >= con. Tuy nhiên, heap **không phải mảng đã sắp xếp**: không có yêu cầu mọi phần tử bên trái nhỏ hơn hoặc lớn hơn mọi phần tử bên phải. Ta chỉ biết quan hệ ưu tiên cục bộ giữa cha và con.

### 1.1. Hai bất biến độc lập

Một binary heap phải giữ đồng thời:

1. **Shape invariant:** cây là complete binary tree; mọi mức trước mức cuối đầy, mức cuối được lấp từ trái sang phải.
2. **Heap-order invariant:** max-heap có cha >= con; min-heap có cha <= con.

Khi biểu diễn bằng mảng liên tục, shape invariant được bảo đảm tự nhiên: các nút được đặt theo thứ tự level-order và không có lỗ ở giữa. Thuật toán heapify chủ yếu phải khôi phục heap-order.

## 2. Biểu diễn heap bằng mảng

Với mảng đánh chỉ số từ 0, nút tại index i có:

\[
left(i)=2i+1,\qquad right(i)=2i+2.
\]

Nếu i > 0, chỉ số cha là:

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor.
\]

Ví dụ:

~~~text
Mảng: [90, 70, 80, 20, 50, 60, 30]

Chỉ số:  0   1   2   3   4   5   6

                  90 (0)
                /        \
             70 (1)      80 (2)
             /   \        /   \
          20 (3) 50 (4) 60 (5) 30 (6)
~~~

Nhờ complete shape, ta không cần lưu con trỏ trái/phải cho từng nút. Quan hệ cha/con được tính bằng phép toán chỉ số O(1).

### 2.1. Nút lá và nút trong cuối cùng

Với mảng có n phần tử, các lá nằm ở những chỉ số từ:

\[
\left\lfloor\frac{n}{2}\right\rfloor
\]

đến n-1.

Vì vậy, nút trong cuối cùng có chỉ số:

\[
last\_parent=\left\lfloor\frac{n}{2}\right\rfloor-1.
\]

Nếu n < 2, biểu thức này nhỏ hơn 0 và vòng lặp xây heap không chạy; mảng rỗng hoặc chỉ có một phần tử đã là heap.

## 3. Ý tưởng xây heap từ dưới lên

Giả sử mảng ban đầu chứa các phần tử bất kỳ:

~~~text
[4, 10, 3, 5, 1]
~~~

Ta không chèn từng phần tử từ đầu. Thay vào đó:

1. Xem tất cả nút lá là heap hợp lệ một phần tử.
2. Bắt đầu từ nút cha cuối cùng.
3. Dùng sift-down để biến cây con gốc tại nút đó thành heap.
4. Đi lùi về các nút cha trước đó cho tới gốc.

Với mảng 0-based có n phần tử:

~~~text
for i = floor(n / 2) - 1 downto 0:
    sift_down(i)
~~~

Tại thời điểm xử lý index i, các cây con của i đã được xử lý trước đó. Vì thế chỉ cần đẩy giá trị tại i xuống đúng vị trí để khôi phục heap-order của cây con gốc i.

### 3.1. Ví dụ theo từng bước

Mảng đầu vào:

~~~text
Index:  0   1   2   3   4
Value: [4, 10, 3, 5, 1]
~~~

Với n = 5, nút cha cuối cùng là floor(5/2)-1 = 1. Ta xử lý i = 1 trước, rồi i = 0.

**Bước 1 — i = 1**

Nút 10 có hai con 5 và 1. Trong max-heap, 10 đã lớn hơn cả hai con, nên không cần đổi chỗ.

~~~text
[4, 10, 3, 5, 1]
~~~

**Bước 2 — i = 0**

Nút 4 có hai con 10 và 3. Chọn con lớn hơn là 10 rồi đổi chỗ:

~~~text
[10, 4, 3, 5, 1]
~~~

Giá trị 4 đi xuống index 1. Tại đó, hai con là 5 và 1; chọn 5 và đổi chỗ:

~~~text
[10, 5, 3, 4, 1]
~~~

Mảng cuối là max-heap:

~~~text
             10
           /    \
          5      3
         / \
        4   1
~~~

Mỗi nút cha đều lớn hơn hoặc bằng các con.

## 4. Sift-down: đưa một nút xuống vị trí hợp lệ

Với max-heap, sift-down tại index i giả định hai cây con trái/phải đã là max-heap. Ta cần sửa quan hệ giữa nút i và các con.

Quy tắc:

1. Tìm con lớn nhất trong các con tồn tại.
2. Nếu nút hiện tại >= con lớn nhất, dừng.
3. Nếu không, đổi chỗ nút hiện tại với con lớn nhất.
4. Tiếp tục sift-down ở vị trí mới của nút vừa đi xuống.

Pseudocode:

~~~text
sift_down_max(a, i, n):
    while i có ít nhất một con:
        left = 2*i + 1
        right = left + 1
        largest = i

        nếu left < n và a[left] > a[largest]:
            largest = left

        nếu right < n và a[right] > a[largest]:
            largest = right

        nếu largest == i:
            dừng

        swap(a[i], a[largest])
        i = largest
~~~

Trong mỗi vòng, nút đi xuống đúng một mức. Vì chiều cao binary heap là O(log n), một lần sift-down tốn O(log n) trong trường hợp xấu nhất.

### 4.1. Vì sao phải đổi với con lớn nhất?

Giả sử max-heap có nút cha x và hai cây con đã là heap. Nếu x nhỏ hơn một hoặc cả hai con, ta cần đưa giá trị lớn nhất trong ba giá trị lên vị trí cha.

Nếu đổi x với con nhỏ hơn trong khi con còn lại lớn hơn, nút cha mới vẫn nhỏ hơn con còn lại và heap-order tiếp tục sai. Đổi với con lớn nhất bảo đảm nút vừa đưa lên lớn hơn hoặc bằng cả hai con ở mức đó.

Sau phép đổi, cây con ở vị trí cũ của x có thể chưa là heap vì x vừa được đưa xuống. Ta tiếp tục sửa đúng cây con ấy. Các cây con còn lại không bị thay đổi.

Với min-heap, quy tắc đối xứng: chọn con nhỏ nhất và đổi khi cha lớn hơn con đó.

## 5. Thuật toán build max-heap bottom-up

Cài đặt lặp:

~~~python
def sift_down_max(a, start, end):
    # end là cận trên exclusive của vùng heap.
    root = start

    while True:
        left = 2 * root + 1
        if left >= end:
            return

        right = left + 1
        largest = left

        if right < end and a[right] > a[left]:
            largest = right

        if a[root] >= a[largest]:
            return

        a[root], a[largest] = a[largest], a[root]
        root = largest


def build_max_heap(a):
    n = len(a)

    # Các nút từ n//2 tới n-1 là lá.
    for start in range(n // 2 - 1, -1, -1):
        sift_down_max(a, start, n)

    return a
~~~

Hàm sửa trực tiếp mảng đầu vào (*in-place*) và trả lại chính mảng đó. Nếu caller cần giữ nguyên mảng ban đầu, hãy truyền một bản sao.

### 5.1. Cài đặt min-heap

Min-heap chọn con nhỏ hơn thay vì con lớn hơn:

~~~python
def sift_down_min(a, start, end):
    root = start

    while True:
        left = 2 * root + 1
        if left >= end:
            return

        right = left + 1
        smallest = left

        if right < end and a[right] < a[left]:
            smallest = right

        if a[root] <= a[smallest]:
            return

        a[root], a[smallest] = a[smallest], a[root]
        root = smallest


def build_min_heap(a):
    n = len(a)

    for start in range(n // 2 - 1, -1, -1):
        sift_down_min(a, start, n)

    return a
~~~

Cả hai thuật toán có cùng độ phức tạp O(n). Khác biệt chỉ là hướng so sánh và loại cực trị được đưa lên gốc.

## 6. Vì sao phải đi từ dưới lên?

Giả sử ta xử lý gốc trước. Khi sift-down gốc, các cây con bên dưới có thể chưa là heap; đổi chỗ một nút xuống cây con chưa được sửa không bảo đảm kết thúc với một heap hợp lệ.

Bottom-up dùng thứ tự ngược level-order:

- Lá đã là heap vì cây chỉ có một nút.
- Cha của lá được sửa sau khi các con đã là heap.
- Cha của các cây con đã hợp lệ được sửa tiếp.
- Cuối cùng gốc được sửa khi toàn bộ cây con trái/phải đã là heap.

Đây là một lập luận quy nạp theo thứ tự xử lý.

### 6.1. Bất biến vòng lặp

Khi vòng lặp đang chuẩn bị xử lý index i, mọi nút có chỉ số lớn hơn i đã được xử lý nếu chúng là nút trong; các lá vốn đã là heap. Vì các con của i luôn có index lớn hơn i, hai cây con gốc tại left(i) và right(i) đều đã là heap.

Sau khi sift-down(i), cây con gốc tại i trở thành heap. Khi vòng lặp tiếp tục sang i-1, bất biến này vẫn đúng.

Khi i = 0 được xử lý xong, toàn bộ mảng là max-heap.

## 7. Chứng minh tính đúng đắn

Có thể tách chứng minh thành hai phần: sift-down đúng khi các cây con đã là heap, và thứ tự bottom-up bảo đảm tiền đề đó.

### 7.1. Sift-down khôi phục heap-order

Giả sử hai cây con của nút i đã là max-heap.

- Nếu a[i] >= cả hai con, quan hệ cha–con tại i đã đúng; hai cây con vẫn đúng, nên toàn cây con gốc i là heap.
- Nếu a[i] nhỏ hơn con lớn nhất, đổi a[i] với con lớn nhất. Giá trị đưa lên vị trí i >= cả hai con, nên quan hệ ở i đúng.
- Hai cây con vốn hợp lệ; sau đổi, chỉ cây con chứa giá trị a[i] có thể bị sai tại gốc mới. Tiếp tục sift-down ở đó.
- Khi thuật toán dừng, nút đang xét không nhỏ hơn bất kỳ con nào. Các mức phía trên đã đúng và các cây con không bị ảnh hưởng đều hợp lệ.

Vì vậy, sau sift-down, cây con gốc tại i là max-heap.

### 7.2. Bottom-up cung cấp các cây con hợp lệ

Các nút lá không có con nên tự động là heap. Vòng lặp đi từ chỉ số lớn về nhỏ; con của i luôn có chỉ số lớn hơn i và đã được xử lý hoặc là lá. Do đó tiền đề của sift-down luôn đúng.

Khi xử lý xong gốc index 0, cây con gốc tại 0 là toàn bộ heap. Thuật toán đúng.

## 8. Vì sao tổng thời gian là O(n), không phải O(n log n)?

Một lần sift-down có thể tốn O(log n), nhưng không phải mọi nút đều có thể đi xuống log n mức.

- Gần một nửa số nút là lá: không cần sift-down.
- Khoảng một phần tư số nút ở độ cao tối đa 1: chỉ có thể đi xuống một mức.
- Khoảng một phần tám số nút ở độ cao tối đa 2.
- Càng gần gốc, số nút càng ít dù mỗi nút có thể đi xa hơn.

Gọi height(v) là số cạnh từ nút v tới lá sâu nhất trong cây con của nó. Chi phí sift-down tại v là O(height(v)+1). Tổng công việc:

\[
T(n)=O\left(\sum_{v} (height(v)+1)\right).
\]

Trong complete binary tree, số nút có chiều cao h giảm theo cấp số nhân khi h tăng. Có thể chặn số nút chiều cao h bởi O(n/2^h). Vì thế:

\[
T(n)=O\left(n\sum_{h\ge 0}\frac{h+1}{2^h}\right).
\]

Chuỗi:

\[
\sum_{h\ge 0}\frac{h+1}{2^h}
\]

hội tụ về một hằng số. Do đó:

\[
\boxed{T(n)=O(n)}.
\]

Đây là lý do cốt lõi của chi phí tuyến tính.

### 8.1. Cách nhìn bằng tổng chiều cao

Có một cách diễn giải tương đương: thay vì cộng số tầng theo từng lần gọi sift-down, hãy cộng tổng số mức mà mọi nút có thể bị đẩy xuống. Nút ở gần lá đóng góp rất ít; số nút ở gần gốc ít hơn theo cấp số nhân. Tổng chiều cao của các nút trong complete binary tree là O(n).

Điều này không mâu thuẫn với chiều cao heap là O(log n). Chiều cao O(log n) là đường đi dài nhất; heapify làm việc trên **tất cả nút trong**, nhưng phần lớn nút có đường đi xuống rất ngắn.

### 8.2. So sánh với chèn từng phần tử

Nếu bắt đầu từ heap rỗng và chèn n phần tử một lần:

- Mỗi lần push có thể sift-up O(log n).
- Tổng worst-case là O(n log n).

Nếu mảng đã có sẵn và dùng bottom-up heapify:

- Mỗi nút được xử lý tối đa một lần làm gốc sift-down.
- Phần lớn nút chỉ đi xuống ít mức.
- Tổng là O(n).

| Cách xây heap | Tổng thời gian worst-case | Bộ nhớ phụ |
| --- | --- | --- |
| Chèn lần lượt n phần tử | O(n log n) | O(1) nếu in-place |
| Bottom-up heapify | O(n) | O(1) với sift-down lặp |
| Bottom-up heapify đệ quy | O(n) | O(log n) call stack tối đa |

Chèn từng phần tử vẫn hữu ích khi dữ liệu đến từng phần tử theo thời gian và cần duy trì heap sau mỗi lần nhận. Bottom-up phù hợp khi đã có toàn bộ mảng và muốn xây heap một lần.

## 9. Ví dụ đầy đủ: từ mảng bất kỳ tới max-heap

~~~python
data = [4, 10, 3, 5, 1]

heap = build_max_heap(data)

assert heap == [10, 5, 3, 4, 1]
assert all(heap[(i - 1) // 2] >= heap[i]
           for i in range(1, len(heap)))
~~~

Kiểm tra bất biến bằng vòng lặp:

~~~python
def is_max_heap(a):
    for child in range(1, len(a)):
        parent = (child - 1) // 2
        if a[parent] < a[child]:
            return False
    return True


def is_min_heap(a):
    for child in range(1, len(a)):
        parent = (child - 1) // 2
        if a[parent] > a[child]:
            return False
    return True
~~~

Validator kiểm tra từng cạnh cha–con. Với heap nhị phân, điều kiện cục bộ này chính là heap-order invariant; không cần kiểm tra mọi cặp nút.

### 9.1. Kiểm tra shape khi biểu diễn bằng mảng

Nếu heap được lưu bằng một list liên tục không có lỗ, shape invariant được thỏa tự nhiên. Nếu implementation dùng cấu trúc node hoặc mảng có capacity và size riêng, cần xác minh:

- Mọi index logic từ 0 đến size-1 đều chứa đúng một nút.
- Không có child index hợp lệ nằm ngoài size.
- Không có node bị tham chiếu từ nhiều vị trí.
- Nếu có parent pointer, chỉ số cha phải khớp công thức.

## 10. Heapify tổng quát và xử lý khóa bằng nhau

Ví dụ trước dùng số nguyên có thể so sánh. Với object, cần một khóa ưu tiên hoặc comparator ổn định.

Ví dụ task có trường priority:

~~~python
tasks = [
    {"priority": 4, "name": "email"},
    {"priority": 1, "name": "urgent"},
    {"priority": 3, "name": "report"},
]
~~~

Có thể heapify trên một mảng tuple (priority, sequence, task) để xác định thứ tự khi priority bằng nhau. Nếu payload không so sánh được, sequence là tie-breaker an toàn.

Heap thường cho phép phần tử có priority bằng nhau. Bất biến max-heap là cha >= con, không nhất thiết nghiêm ngặt. Nếu hai phần tử bằng nhau, không cần đổi chỗ chỉ vì bằng nhau.

### 10.1. Không giả định heapify ổn định

Bottom-up heapify không bảo đảm giữ thứ tự ban đầu giữa các phần tử có khóa ưu tiên bằng nhau. Nếu cần FIFO trong cùng mức ưu tiên, phải đưa sequence number vào khóa so sánh. Không thể dựa vào vị trí ban đầu để mong heap tự giữ ổn định.

## 11. Dùng heapify trong Python heapq

Thư viện chuẩn Python cung cấp heapq.heapify(list), biến list thành **min-heap tại chỗ** với chi phí tuyến tính O(n).

~~~python
import heapq

values = [4, 10, 3, 5, 1]
heapq.heapify(values)

assert values[0] == 1
assert all(values[(i - 1) // 2] <= values[i]
           for i in range(1, len(values)))
~~~

Sau đó:

- heap[0] là phần tử nhỏ nhất.
- heapq.heappush(heap, x) thêm phần tử.
- heapq.heappop(heap) lấy phần tử nhỏ nhất.
- heapq.heappushpop và heapq.heapreplace kết hợp thao tác thêm/lấy theo semantics riêng.

Không nên kiểm tra rằng list sau heapify đã được sắp tăng dần. Chỉ cần mỗi cha <= con. Nhiều mảng khác nhau đều có thể là biểu diễn hợp lệ của cùng một tập phần tử.

### 11.1. Max-heap với heapq

Các phiên bản Python truyền thống dùng min-heap. Một cách phổ biến để mô phỏng max-heap với số có thể đổi dấu là lưu -priority. Với object hoặc khóa phức tạp, dùng wrapper comparator hoặc API max-heap nếu phiên bản Python đang dùng cung cấp. Không nên giả định mọi phiên bản runtime đều có cùng API max-heap.

## 12. Độ phức tạp thời gian và bộ nhớ

| Công việc | Thời gian | Bộ nhớ phụ |
| --- | --- | --- |
| Tìm nút trong mảng heap | O(n) nếu tìm khóa tùy ý | O(1) |
| Sift-down một nút | O(log n) worst-case | O(1) bản lặp |
| Bottom-up build heap | O(n) | O(1) bản lặp |
| Chèn lần lượt n phần tử | O(n log n) worst-case | O(1) nếu in-place |
| Kiểm tra heap-order | O(n) | O(1) |
| Pop phần tử gốc | O(log n) | O(1) |
| Peek phần tử gốc | O(1) | O(1) |

Heapify in-place không cần tạo node mới hoặc mảng phụ; chỉ đổi chỗ các phần tử trong mảng. Nếu tạo bản sao để giữ nguyên input, bộ nhớ phụ tăng lên O(n) cho bản sao.

### 12.1. Chi phí so sánh và chi phí di chuyển

O(n) giả định phép so sánh và phép đổi chỗ là O(1). Nếu khóa là object lớn, comparator tốn chi phí hoặc thao tác swap phải di chuyển payload lớn, thời gian thực tế còn phụ thuộc các chi phí đó. Có thể heapify trên các chỉ số hoặc tuple khóa gọn để giảm di chuyển dữ liệu lớn.

## 13. Các lỗi thường gặp

1. **Bắt đầu từ gốc rồi đi xuống.** Các cây con chưa phải heap, nên tiền đề của sift-down không đúng.
2. **Dùng sai chỉ số nút cha cuối cùng.** Với 0-based, phải bắt đầu ở n//2 - 1.
3. **Xử lý cả lá như nút trong.** Không cần; lá tự động là heap.
4. **Chọn con nhỏ hơn khi xây max-heap.** Phải đổi với con lớn nhất để đưa cực đại lên.
5. **Chọn con lớn hơn khi xây min-heap.** Phải đổi với con nhỏ nhất.
6. **Dừng sau một lần swap.** Nút vừa đi xuống có thể vẫn vi phạm với các con mới.
7. **Quên kiểm tra right < n.** Nút cuối có thể chỉ có con trái.
8. **Dùng điều kiện dừng sai khi hai khóa bằng nhau.** Heap cho phép cha bằng con; không cần đổi chỗ.
9. **Nhầm heap-order với mảng đã sắp xếp.** Các nút cùng tầng hoặc hai nhánh không có thứ tự toàn cục.
10. **Kết luận heapify là O(n log n) vì có n lần sift-down.** Mỗi lần có chi phí theo chiều cao nút, phần lớn là hằng số nhỏ; tổng O(n).
11. **Dùng heapify khi dữ liệu vẫn đang đến từng phần tử.** Nếu cần heap hợp lệ sau mỗi lần nhận, push từng phần tử phù hợp hơn.
12. **Quên heapify sau khi thay đổi trực tiếp nhiều phần tử.** Nếu sửa giá trị trong mảng tùy ý, heap-order có thể bị phá; cần sửa lại hoặc xây lại heap.
13. **Giả định heapify ổn định với khóa bằng nhau.** Cần tie-breaker nếu thứ tự bằng ưu tiên có ý nghĩa.
14. **Dùng heapq rồi kiểm tra list tăng dần.** Chỉ heap-order mới được bảo đảm.

## 14. Kiểm thử với các trường hợp biên

Nên kiểm thử:

- Mảng rỗng.
- Mảng một phần tử.
- Hai phần tử theo cả hai thứ tự.
- Mảng đã là heap.
- Mảng đã sắp tăng hoặc giảm.
- Nhiều phần tử bằng nhau.
- Giá trị âm và dương.
- Kích thước lẻ và chẵn.
- Nút cuối chỉ có con trái.
- Dữ liệu lớn có phân bố ngẫu nhiên.

Một helper kiểm thử cả heap-order và bảo toàn phần tử:

~~~python
def test_build_max_heap(build_max_heap):
    cases = [
        [],
        [7],
        [1, 2],
        [2, 1],
        [4, 10, 3, 5, 1],
        [1, 2, 3, 4, 5, 6, 7],
        [7, 6, 5, 4, 3, 2, 1],
        [5, 5, 5, 5],
        [-3, 0, 8, -10, 2],
    ]

    for original in cases:
        result = build_max_heap(original.copy())

        assert is_max_heap(result)
        assert sorted(result) == sorted(original)
        assert len(result) == len(original)
~~~

Điều kiện sorted(result) == sorted(original) xác nhận không mất hoặc nhân đôi phần tử. Nó không kiểm tra thứ tự heap; is_max_heap kiểm tra riêng bất biến cha–con.

### 14.1. Kiểm tra tính đúng với mô hình tham chiếu

Một cách khác là sau heapify, liên tục pop max và so sánh với danh sách đã sắp giảm dần:

~~~python
def drain_max_heap(heap):
    result = []
    while heap:
        result.append(heap[0])
        last = heap.pop()
        if heap:
            heap[0] = last
            sift_down_max(heap, 0, len(heap))
    return result


original = [4, 10, 3, 5, 1]
heap = build_max_heap(original.copy())

assert drain_max_heap(heap) == sorted(original, reverse=True)
~~~

Đây là kiểm tra tích hợp heapify với pop. Phần pop ở đây dùng chính hàm sift-down max đã xây dựng.

## 15. Khi nào nên dùng bottom-up heapify?

Dùng bottom-up khi:

- Toàn bộ dữ liệu đã có trong một mảng.
- Cần tạo priority queue ban đầu từ batch dữ liệu.
- Cần biến một list chưa sắp xếp thành heap tại chỗ.
- Cần khởi tạo heap cho heap sort.
- Cần dựng heap từ dữ liệu đọc theo lô.

Dùng push từng phần tử khi:

- Dữ liệu đến từng phần tử và cần heap hợp lệ sau mỗi lần nhận.
- Mỗi lần thêm cần phản hồi ngay.
- Không có sẵn toàn bộ batch để heapify.

Nếu nhận một batch mới sau khi heap đã tồn tại, có thể cân nhắc append cả batch rồi heapify lại O(n+m), hoặc push từng phần tử O(m log(n+m)). Lựa chọn phụ thuộc kích thước batch và tần suất cập nhật.

## 16. Bài tập tự luyện và gợi ý

**Bài 1.** Với mảng 0-based có 11 phần tử, nút cha cuối cùng có index nào? Những index nào là lá?

*Gợi ý:* last_parent = 11//2 - 1 = 4; các lá nằm từ index 5 tới 10.

**Bài 2.** Vì sao bottom-up xử lý index giảm dần từ n//2-1 về 0?

*Gợi ý:* Con luôn có index lớn hơn cha. Khi xử lý cha, các cây con đã là heap hoặc là lá.

**Bài 3.** Sift-down max-heap có nút cha 4, hai con 9 và 7. Nên đổi với nút nào? Vì sao?

*Gợi ý:* Đổi với 9. Nếu đổi với 7, cha mới 7 vẫn nhỏ hơn con 9 và bất biến tiếp tục sai.

**Bài 4.** Vì sao heapify một mảng 1 triệu phần tử vẫn có thể O(n) dù sift-down ở gốc có thể O(log n)?

*Gợi ý:* Chỉ một số rất ít nút ở gần gốc có chiều cao lớn; đa số nút gần lá chỉ đi xuống 0 hoặc vài mức.

**Bài 5.** So sánh O(n) của bottom-up với O(n log n) của chèn n phần tử. Khi nào mỗi cách phù hợp?

*Gợi ý:* Bottom-up khi có toàn bộ batch; repeated push khi dữ liệu đến dần và cần duy trì heap sau mỗi lần thêm.

**Bài 6.** Mảng sau heapify có bắt buộc tăng dần hoặc giảm dần không?

*Gợi ý:* Không. Nó chỉ phải thỏa quan hệ cha–con của min-heap hoặc max-heap.

**Bài 7.** Nếu hai con bằng nhau và cùng lớn nhất trong max-heap, có bắt buộc chọn con trái không?

*Gợi ý:* Không. Chọn trái hoặc phải đều hợp lệ nếu comparator coi chúng bằng nhau; kết quả hình dạng có thể khác nhưng heap-order vẫn đúng.

**Bài 8.** Vì sao phải kiểm tra right < n trước khi đọc a[right]?

*Gợi ý:* Nút cuối có thể chỉ có con trái; index right có thể vượt vùng mảng hợp lệ.

**Bài 9.** Viết bất biến vòng lặp của build_max_heap trước khi xử lý index i.

*Gợi ý:* Mọi cây con có gốc tại nút có index lớn hơn i đã là max-heap; lá tự động thỏa.

**Bài 10.** Nếu cần FIFO giữa các task cùng priority, heapify có bảo đảm giữ thứ tự đầu vào không? Cần làm gì?

*Gợi ý:* Không. Thêm sequence number vào khóa so sánh để tạo thứ tự xác định giữa các task cùng priority.

## 17. Ghi nhớ trọng tâm

- Binary heap giữ **complete shape** và **heap-order**; max-heap đặt cực đại ở gốc, min-heap đặt cực tiểu ở gốc.
- Với mảng 0-based, left = 2i+1, right = 2i+2, parent = floor((i-1)/2).
- Các lá bắt đầu từ index n//2; nút trong cuối cùng là n//2-1.
- Bottom-up heapify xử lý các nút cha từ n//2-1 về 0, dùng sift-down để sửa từng cây con.
- Khi xử lý một nút, hai cây con đã là heap; chọn con ưu tiên hơn để đổi chỗ và tiếp tục đi xuống.
- Một lần sift-down có thể O(log n), nhưng tổng chiều cao của các nút trong complete tree là O(n), nên xây heap bottom-up là **O(n)**.
- Chèn lần lượt n phần tử có worst-case O(n log n); bottom-up phù hợp khi toàn bộ mảng đã sẵn.
- Bản lặp in-place dùng O(1) bộ nhớ phụ; bản đệ quy dùng stack O(log n).
- Heapify không sắp xếp mảng và không bảo đảm ổn định với phần tử bằng ưu tiên; dùng sequence tie-breaker nếu cần FIFO.
- Kiểm thử cần xác minh cả heap-order và bảo toàn tập phần tử, không so sánh kết quả với một mảng đã sắp như thể heap là sorted array.

Khi cần xây priority queue từ một batch dữ liệu, hãy nhìn vào vị trí các lá và nút cha cuối cùng: bắt đầu ở nút cha cuối, sửa các cây con nhỏ trước rồi mới tới gốc. Thứ tự bottom-up bảo đảm mỗi lần sift-down làm việc trên các cây con đã hợp lệ; tổng công việc tuyến tính vì phần lớn nút chỉ cách lá một vài bước.
