# Heap: thêm, lấy cực trị, đổi ưu tiên và xây từ dưới lên

Heap nhị phân (binary heap) là cấu trúc dữ liệu dạng cây gần hoàn chỉnh, thường được dùng để cài đặt hàng đợi ưu tiên. Nó cho phép xem phần tử có ưu tiên cao nhất hoặc thấp nhất ở đỉnh trong \(O(1)\), thêm phần tử trong \(O(\log n)\), và lấy phần tử cực trị trong \(O(\log n)\). Khi cần tạo heap từ một dãy có sẵn, thuật toán xây heap từ dưới lên (bottom-up build-heap) chỉ cần \(\Theta(n)\), tốt hơn cách chèn từng phần tử với \(O(n\log n)\).

Chi phí của heap đến từ một bất biến đơn giản: mỗi nút phải có thứ tự ưu tiên phù hợp với các nút con. Sau khi thêm, xóa hoặc đổi khóa ưu tiên, một đường đi từ nút bị ảnh hưởng lên gốc hoặc xuống lá có thể vi phạm bất biến. Heap sửa đường đi đó bằng cách đổi chỗ các phần tử, mỗi lần đi qua một mức của cây.

Bài này tập trung vào heap nhị phân lưu trong mảng, gồm min-heap và max-heap. Ta sẽ học cách biểu diễn cây, thực hiện các thao tác cơ bản, xử lý đổi ưu tiên và phần tử tùy ý, xây heap từ dưới lên, chứng minh độ phức tạp và nhận diện các điều kiện cần có để một thao tác đạt \(O(1)\), \(O(\log n)\) hoặc \(O(n)\).

Sau bài học, người học có thể:

- Phát biểu tính chất cây gần hoàn chỉnh và bất biến thứ tự của min-heap/max-heap.
- Tính chỉ số cha và con khi heap được lưu trong mảng.
- Phân tích thao tác xem cực trị, thêm, lấy cực trị và đổi ưu tiên.
- Phân biệt cập nhật một phần tử khi đã biết chỉ số với việc tìm phần tử theo giá trị.
- Dùng sift-up và sift-down để khôi phục bất biến heap.
- Giải thích vì sao xây heap bottom-up tốn \(\Theta(n)\), không phải \(\Theta(n\log n)\).
- Chọn cách cài đặt heap phù hợp với hàng đợi ưu tiên và các thao tác của ứng dụng.

## 1. Heap là gì?

Heap nhị phân là một cây nhị phân thỏa mãn đồng thời hai tính chất.

**Tính chất hình dạng:** cây là cây nhị phân gần hoàn chỉnh (complete binary tree). Mọi mức, ngoại trừ có thể mức cuối, đều được lấp đầy; các nút ở mức cuối được đặt liên tiếp từ trái sang phải. Tính chất này giữ chiều cao cây ở mức logarithm theo số nút.

**Tính chất thứ tự:** mỗi nút có khóa ưu tiên được sắp xếp tương đối với các nút con.

- **Min-heap:** khóa của cha không lớn hơn khóa của từng con. Phần tử nhỏ nhất nằm ở gốc.
- **Max-heap:** khóa của cha không nhỏ hơn khóa của từng con. Phần tử lớn nhất nằm ở gốc.

Với min-heap, bất biến thứ tự là:

\[
key(parent(i))\le key(i)
\]

cho mọi nút khác gốc. Với max-heap, dấu bất đẳng thức đổi chiều.

Heap chỉ bảo đảm quan hệ giữa cha và con. Nó không bảo đảm toàn bộ mảng được sắp xếp, cũng không bảo đảm hai nút cùng mức có thứ tự với nhau. Vì vậy, heap hỗ trợ lấy cực trị nhanh nhưng không hỗ trợ tìm kiếm một khóa bất kỳ nhanh như cây tìm kiếm cân bằng hoặc bảng băm.

    Heap ví dụ (min-heap):
              2
            /   \
           5     7
          / \   /
         9   8 11

Cây trên là một min-heap: mỗi cha không lớn hơn con của nó. Các nút 5 và 7 không cần được sắp xếp theo một quan hệ nào khác ngoài điều kiện với cha chung là 2.

## 2. Biểu diễn heap bằng mảng

Do cây gần hoàn chỉnh, có thể lưu các nút theo thứ tự từng mức, từ trái sang phải, trong một mảng liên tiếp. Không cần lưu con trỏ trái/phải cho từng nút.

Với mảng đánh chỉ số từ 0, nút ở vị trí \(i\) có:

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor
\quad (i>0)
\]

\[
left(i)=2i+1
\]

\[
right(i)=2i+2.
\]

Chỉ số con hợp lệ khi nhỏ hơn kích thước heap \(n\). Gốc nằm tại **A[0]**; nút cuối cùng nằm tại **A[n-1]**.

Ví dụ:

    Heap dạng cây:                  Mảng theo thứ tự mức:
              2                     index:  0  1  2  3  4  5
            /   \                   value: [2, 5, 7, 9, 8, 11]
           5     7
          / \   /
         9   8 11

Để tìm cha hoặc con, chỉ cần tính chỉ số bằng một vài phép toán số học, nên thao tác này là \(O(1)\). Vì cây gần hoàn chỉnh, chiều cao của heap có \(n\) nút là:

\[
h=\lfloor\log_2 n\rfloor.
\]

Chiều cao là số cạnh trên đường đi dài nhất từ gốc đến lá. Các thao tác sift-up và sift-down chỉ đi qua tối đa một đường như vậy, nên có thời gian \(O(\log n)\).

Nếu dùng mảng đánh chỉ số từ 1, công thức sẽ là **parent(i)=floor(i/2)**, **left(i)=2i**, **right(i)=2i+1**. Cần chọn một quy ước và dùng nhất quán trong toàn bộ cài đặt.

## 3. Xem phần tử cực trị: peek

Với min-heap, phần tử nhỏ nhất luôn nằm ở gốc; với max-heap, phần tử lớn nhất nằm ở gốc. Vì vậy thao tác **peek** chỉ đọc phần tử đầu mảng:

    function peek(heap):
        if heap.size == 0:
            return EMPTY
        return heap[0]

Thời gian là \(O(1)\), không phụ thuộc số phần tử. Thao tác này không xóa phần tử và không làm thay đổi heap.

Nếu heap rỗng, chương trình cần quy định hành vi rõ ràng: trả về trạng thái rỗng, giá trị tùy chọn, hoặc báo lỗi. Không nên truy cập **A[0]** khi kích thước bằng 0.

## 4. Thêm phần tử: sift-up

Khi thêm phần tử vào heap, trước hết đặt nó ở vị trí cuối cùng của mảng. Vị trí đó giữ tính chất cây gần hoàn chỉnh. Tuy nhiên, khóa mới có thể vi phạm thứ tự với cha của nó.

Với min-heap, nếu khóa mới nhỏ hơn cha, ta đổi chỗ hai nút. Tiếp tục đi lên cho đến khi:

- Nút mới không còn nhỏ hơn cha; hoặc
- Nút mới đã trở thành gốc.

Quá trình này gọi là **sift-up** (còn gọi là bubble-up hoặc percolate-up).

Mã giả:

    function sift_up(A, i):
        while i > 0:
            p = floor((i - 1) / 2)
            if A[p] <= A[i]:
                break
            swap(A[p], A[i])
            i = p

    function insert(heap, x):
        A = heap.array
        A.append(x)
        sift_up(A, length(A) - 1)
        heap.size = length(A)

Trong mã giả, **append** tăng kích thước mảng; chỉ số phần tử mới vì vậy là **length(A)-1**. Nếu cài đặt lưu thêm biến kích thước riêng, hãy đồng bộ nó với kích thước mảng sau khi thêm.

Với max-heap, điều kiện đổi chỗ đảo lại: đổi khi cha nhỏ hơn nút mới.

Một phần tử mới có thể đi từ lá lên đến gốc, tối đa \(h\) lần đổi chỗ. Mỗi vòng lặp tốn \(O(1)\), nên:

\[
T_{\text{insert}}(n)=O(h)=O(\log n).
\]

Trường hợp tốt nhất là khóa mới đã thỏa quan hệ với cha, khi đó chỉ cần một lần kiểm tra và không đổi chỗ: \(O(1)\). Cận worst-case vẫn là \(O(\log n)\).

Nếu mảng nền phải tự tăng sức chứa, một lần thêm có thể còn tốn \(O(n)\) để cấp phát và sao chép. Với mảng động tăng theo hệ số cố định, phần chi phí lưu trữ có thể được phân tích amortized; chi phí sửa heap vẫn là \(O(\log n)\). Vì thế, nhiều thư viện mô tả **insert** là \(O(\log n)\) theo mô hình heap có chỗ lưu trữ, hoặc \(O(\log n)\) amortized nếu tính cả resize của mảng động.

## 5. Lấy phần tử cực trị: extract-min hoặc extract-max

Với min-heap, **extract-min** lấy và xóa gốc; với max-heap, **extract-max** làm tương tự với phần tử lớn nhất.

Không thể chỉ xóa **A[0]**, vì điều đó sẽ để lại một khoảng trống ở gốc và làm hỏng hình dạng cây gần hoàn chỉnh. Cách làm chuẩn:

1. Lưu giá trị ở gốc để trả về.
2. Chuyển phần tử cuối cùng lên gốc.
3. Xóa ô cuối cùng khỏi mảng.
4. Gọi sift-down từ gốc để khôi phục thứ tự heap.

Với min-heap, ở mỗi bước chọn con có khóa nhỏ hơn. Nếu cha đã không lớn hơn con nhỏ hơn, bất biến được khôi phục. Nếu không, đổi cha với con nhỏ hơn rồi tiếp tục đi xuống.

Mã giả:

    function sift_down(A, n, i):
        while true:
            left = 2 * i + 1
            right = 2 * i + 2
            smallest = i

            if left < n and A[left] < A[smallest]:
                smallest = left

            if right < n and A[right] < A[smallest]:
                smallest = right

            if smallest == i:
                break

            swap(A[i], A[smallest])
            i = smallest

    function extract_min(heap):
        A = heap.array
        if length(A) == 0:
            return EMPTY

        result = A[0]
        A[0] = A[length(A) - 1]
        remove_last(A)
        heap.size = length(A)

        if heap.size > 0:
            sift_down(A, heap.size, 0)

        return result

Với max-heap, thay **smallest** bằng **largest** và chọn con có khóa lớn hơn. Nếu chỉ có một con, thuật toán chỉ so sánh với con tồn tại.

Sift-down đi qua tối đa chiều cao \(h\). Mỗi mức cần tối đa hai phép so sánh và một lần đổi chỗ, đều là \(O(1)\). Do đó:

\[
T_{\text{extract}}(n)=O(\log n).
\]

Đọc gốc là \(O(1)\), nhưng xóa gốc cần khôi phục heap nên tổng thời gian là \(O(\log n)\).

## 6. Đổi ưu tiên: decrease-key và increase-key

Trong hàng đợi ưu tiên, một phần tử đang chờ có thể được cập nhật độ ưu tiên. Ví dụ, thuật toán đường đi ngắn nhất phát hiện ra một đường đi tốt hơn và cần giảm khoảng cách tạm thời của một đỉnh.

Với min-heap:

- Nếu khóa giảm, phần tử có thể nhỏ hơn cha; cần **sift-up**.
- Nếu khóa tăng, phần tử có thể lớn hơn con; cần **sift-down**.
- Nếu khóa không đổi, không cần di chuyển.

Với max-heap, hướng xử lý đảo lại:

- Tăng khóa có thể cần sift-up.
- Giảm khóa có thể cần sift-down.

Mã giả khi đã biết chỉ số phần tử:

    function update_key(A, n, i, new_key):
        old_key = A[i]
        A[i] = new_key

        if new_key < old_key:
            sift_up(A, i)
        else if new_key > old_key:
            sift_down(A, n, i)

Mã giả trên dành cho min-heap. Với khóa là một cấu trúc gồm nhiều trường, phép so sánh phải dùng cùng quy tắc ưu tiên mà heap đang duy trì. Nếu hai phần tử có cùng mức ưu tiên, heap không tự bảo đảm thứ tự FIFO; muốn có tính ổn định cần thêm bộ đếm thứ tự vào khóa so sánh.

Nếu đã biết chỉ số, đổi ưu tiên chỉ cần đi lên hoặc đi xuống một đường trong cây:

\[
T_{\text{update-key}}(n)=O(\log n).
\]

Nếu chỉ biết mã định danh hoặc giá trị phần tử mà chưa biết vị trí trong heap, trước tiên phải tìm phần tử. Tìm tuyến tính trong mảng heap tốn \(O(n)\), vì heap không có tính chất tìm kiếm toàn cục. Khi đó tổng thời gian là \(O(n)\) để tìm và \(O(\log n)\) để sửa, tức \(O(n)\).

### Lưu chỉ số để cập nhật nhanh

Một cách cài đặt hàng đợi ưu tiên hỗ trợ đổi ưu tiên nhanh là duy trì bảng ánh xạ:

\[
position[id]=i,
\]

cho biết phần tử có định danh **id** đang nằm ở chỉ số \(i\) trong mảng heap.

Mỗi khi hai phần tử đổi chỗ, phải cập nhật lại hai mục tương ứng trong bảng **position**. Nhờ đó, tìm vị trí theo định danh có thể là \(O(1)\) expected nếu dùng bảng băm, sau đó sift-up hoặc sift-down tốn \(O(\log n)\).

Nếu không cập nhật bảng vị trí trong mọi phép swap, ánh xạ sẽ sai và thao tác đổi ưu tiên có thể sửa nhầm phần tử. Chi phí và tính đúng đắn của bảng chỉ số là một phần của cấu trúc hàng đợi ưu tiên.

## 7. Xóa một phần tử bất kỳ

Để xóa một phần tử không nằm ở gốc, cần biết chỉ số \(i\) của nó. Ta thay phần tử đó bằng phần tử cuối, bỏ ô cuối, rồi khôi phục heap tại \(i\).

Sau khi thay, khóa mới có thể vi phạm quan hệ với cha hoặc với con. Nếu \(i>0\) và phần tử mới ưu tiên hơn cha trong min-heap, gọi sift-up. Ngược lại, gọi sift-down.

    function remove_at(A, n, i):
        if i < 0 or i >= n:
            return INVALID_INDEX

        A[i] = A[n - 1]
        remove_last(A)
        n = n - 1

        if i < n:
            if i > 0 and A[i] < A[floor((i - 1) / 2)]:
                sift_up(A, i)
            else:
                sift_down(A, n, i)

Thời gian sửa heap là \(O(\log n)\), vì chỉ đi theo một đường lên hoặc xuống. Nếu chỉ biết giá trị cần xóa mà chưa biết chỉ số, phải tìm kiếm tuyến tính trước, nên tổng worst-case là \(O(n)\).

Một số cài đặt cho phép xóa theo handle hoặc iterator. Handle thường chứa định danh ổn định và được ánh xạ tới vị trí hiện tại. Khi đó thao tác có thể đạt \(O(\log n)\), với điều kiện cập nhật ánh xạ sau mọi lần đổi chỗ và xử lý handle đã bị xóa.

## 8. Xây heap từ dưới lên: bottom-up build-heap

Giả sử có sẵn một mảng gồm \(n\) phần tử chưa được sắp xếp và muốn biến nó thành min-heap hoặc max-heap. Có hai cách cơ bản:

- Chèn từng phần tử vào heap rỗng: mỗi lần chèn tốn tối đa \(O(\log n)\), tổng \(O(n\log n)\).
- Xem mảng như một cây gần hoàn chỉnh rồi sửa các nút từ dưới lên: tổng chỉ \(O(n)\).

Thuật toán bottom-up bắt đầu từ nút trong cùng bên phải, tức nút cuối cùng còn có con, rồi gọi sift-down lần lượt cho các nút cha cho đến gốc.

Với mảng đánh chỉ số từ 0, nút cuối cùng có con nằm tại:

\[
\left\lfloor\frac n2\right\rfloor-1.
\]

Mã giả cho min-heap:

    function build_min_heap(A):
        n = length(A)

        for i = floor(n / 2) - 1 down to 0:
            sift_down(A, n, i)

Sau khi xử lý một nút \(i\), hai cây con của nó đã là heap vì chúng nằm thấp hơn và đã được xử lý trước. Sift-down chỉ cần kết hợp hai heap con thành một heap có gốc tại \(i\). Khi vòng lặp kết thúc, gốc cũng được xử lý và toàn bộ cây là min-heap.

### Ví dụ

Cho mảng:

\[
A=[9,4,7,1,3,6,2].
\]

Coi mảng là cây gần hoàn chỉnh:

    Cây ban đầu:
              9
            /   \
           4     7
          / \   / \
         1   3 6   2

Các nút lá đã tự thỏa điều kiện heap vì không có con. Bắt đầu từ nút có con cuối cùng, lần lượt sift-down:

- Nút ở chỉ số 2 có giá trị 7, hai con là 6 và 2. Đổi 7 với 2.
- Nút ở chỉ số 1 có giá trị 4, hai con là 1 và 3. Đổi 4 với 1.
- Nút gốc có giá trị 9, hai con hiện tại là 1 và 2. Đổi 9 với 1; tiếp tục sift-down trong cây con để đưa 9 xuống đúng vị trí.

Một kết quả min-heap hợp lệ là:

\[
[1,3,2,4,9,6,7].
\]

Có thể có nhiều mảng kết quả khác nhau vẫn là heap hợp lệ, vì heap không quy định thứ tự giữa các nút không có quan hệ cha-con.

## 9. Vì sao bottom-up build-heap là O(n)?

Một phân tích đơn giản có thể nói có \(n\) nút và mỗi lần sift-down tốn \(O(\log n)\), rồi kết luận \(O(n\log n)\). Cận này đúng nhưng quá lỏng vì hầu hết nút nằm gần lá, nơi chúng chỉ có thể đi xuống rất ít mức.

Số nút có chiều cao ít nhất \(h\) trong cây nhị phân gần hoàn chỉnh bị chặn bởi khoảng \(n/2^h\). Vì vậy, số nút có chiều cao đúng bằng hoặc ở mức \(h\) giảm theo cấp số nhân khi \(h\) tăng.

Một cách chặn tổng công việc là:

\[
T(n)
\le
\sum_{h=0}^{\lfloor\log_2 n\rfloor}
O\left(\frac{n}{2^{h+1}}\cdot(h+1)\right).
\]

Đưa \(n\) ra ngoài:

\[
T(n)
=O\left(
n\sum_{h=0}^{\lfloor\log_2 n\rfloor}
\frac{h+1}{2^{h+1}}
\right).
\]

Chuỗi:

\[
\sum_{h=0}^{\infty}\frac{h+1}{2^{h+1}}
\]

hội tụ về một hằng số. Do đó:

\[
T(n)=O(n).
\]

Mặt khác, thuật toán phải đọc hoặc xử lý các phần tử đầu vào để xây heap; trong mô hình thông thường cần ít nhất \(\Omega(n)\) công việc. Kết hợp hai cận:

\[
\boxed{T_{\text{build-heap}}(n)=\Theta(n).}
\]

Trực giác là phần lớn nút ở gần đáy và chỉ sift-down một hoặc hai mức. Chỉ một số rất nhỏ nút gần gốc có thể đi qua nhiều mức. Vì vậy không thể nhân \(n\) với chiều cao cực đại rồi coi đó là chi phí thực tế của toàn bộ thuật toán.

### So sánh hai cách xây heap

| Cách xây dựng | Chi phí worst-case |
|---|---:|
| Chèn lần lượt \(n\) phần tử, mỗi lần tối đa \(O(\log n)\) | \(O(n\log n)\) |
| Bottom-up build-heap, sift-down từ nút cha cuối về gốc | \(\Theta(n)\) |

Nếu cần tạo heap từ một mảng có sẵn, bottom-up thường là lựa chọn hiệu quả hơn. Nếu dữ liệu đến dần theo thời gian và cần hàng đợi ưu tiên hoạt động sau mỗi lần nhận phần tử, chèn từng phần tử là cách phù hợp.

## 10. Bảng độ phức tạp các thao tác heap

Bảng sau xét heap nhị phân được lưu trong mảng. Các cận \(O(\log n)\) giả định đã biết chỉ số phần tử cần sửa; nếu phải tìm phần tử theo giá trị tùy ý, chi phí tìm kiếm \(O(n)\) cần được cộng thêm.

| Thao tác | Min-heap / Max-heap | Độ phức tạp |
|---|---|---:|
| Xem phần tử cực trị (peek) | Đọc gốc | \(O(1)\) |
| Thêm phần tử (insert) | Thêm cuối rồi sift-up | \(O(\log n)\) |
| Lấy cực trị (extract-min/max) | Đưa phần tử cuối lên gốc rồi sift-down | \(O(\log n)\) |
| Giảm khóa trong min-heap | Sift-up | \(O(\log n)\) |
| Tăng khóa trong min-heap | Sift-down | \(O(\log n)\) |
| Tăng khóa trong max-heap | Sift-up | \(O(\log n)\) |
| Giảm khóa trong max-heap | Sift-down | \(O(\log n)\) |
| Cập nhật khóa khi đã biết chỉ số | Sift-up hoặc sift-down | \(O(\log n)\) |
| Tìm một giá trị bất kỳ | Duyệt mảng | \(O(n)\) |
| Xóa phần tử đã biết chỉ số | Thay bằng phần tử cuối rồi sửa heap | \(O(\log n)\) |
| Xây heap bottom-up từ mảng | Sift-down các nút trong | \(\Theta(n)\) |
| Xây bằng chèn từng phần tử | \(n\) lần insert | \(O(n\log n)\) |
| Lấy toàn bộ phần tử theo thứ tự | Lặp extract cực trị | \(O(n\log n)\) |

Chi phí bộ nhớ của heap lưu mảng là \(O(n)\). Các thao tác sift-up và sift-down có thể cài đặt lặp, dùng \(O(1)\) bộ nhớ phụ; nếu cài đặt đệ quy, ngăn xếp lời gọi có thể dùng \(O(\log n)\).

## 11. Heap như một hàng đợi ưu tiên

Hàng đợi ưu tiên (priority queue) lưu các phần tử kèm mức ưu tiên. Khác với hàng đợi FIFO, phần tử được lấy ra dựa trên ưu tiên thay vì thời điểm đến.

Min-heap phù hợp khi cần lấy phần tử có khóa nhỏ nhất; max-heap phù hợp khi cần lấy phần tử có khóa lớn nhất. Ví dụ:

- Bộ lập lịch chọn tác vụ có thời điểm hoặc mức ưu tiên nhỏ nhất.
- Thuật toán Dijkstra lấy đỉnh có khoảng cách tạm thời nhỏ nhất.
- Thuật toán Prim chọn cạnh hoặc đỉnh có trọng số nhỏ nhất tiếp theo.
- Bộ xử lý sự kiện mô phỏng lấy sự kiện có thời điểm xảy ra sớm nhất.
- Hệ thống xử lý tác vụ ưu tiên lấy công việc có mức ưu tiên cao nhất.

Heap không tự quyết định quy tắc nghiệp vụ cho trường hợp hai phần tử có cùng ưu tiên. Nếu cần thứ tự ổn định, có thể dùng khóa ghép:

\[
(priority,\ sequence).
\]

Trong min-heap, so sánh trước theo **priority**; nếu bằng nhau, so sánh theo **sequence** tăng dần để phần tử đến trước được lấy trước. Nếu ưu tiên được biểu diễn theo chiều ngược, cần điều chỉnh comparator tương ứng.

## 12. Heap sort và các ứng dụng khác

Heap cũng có thể dùng để sắp xếp. Với heapsort tăng dần:

1. Xây max-heap từ mảng trong \(\Theta(n)\).
2. Đổi gốc (phần tử lớn nhất) với phần tử cuối vùng heap.
3. Giảm kích thước heap đi 1.
4. Sift-down gốc để khôi phục max-heap.
5. Lặp cho đến khi heap còn một phần tử.

Mỗi lần lấy cực trị tốn \(O(\log n)\), thực hiện \(n\) lần, nên tổng thời gian:

\[
T(n)=\Theta(n)+O(n\log n)=O(n\log n).
\]

Cận dưới cho sắp xếp so sánh là \(\Omega(n\log n)\) trong mô hình tổng quát, nên heapsort có thời gian worst-case \(\Theta(n\log n)\). Nếu thực hiện trực tiếp trên mảng đầu vào, heapsort có thể dùng \(O(1)\) bộ nhớ phụ ngoài một số biến tạm.

Một số ứng dụng khác dùng heap để giữ \(k\) phần tử tốt nhất, hợp nhất nhiều dãy đã sắp xếp hoặc quản lý sự kiện tiếp theo. Chẳng hạn, để tìm \(k\) phần tử nhỏ nhất trong luồng dữ liệu lớn, có thể giữ một max-heap kích thước \(k\): gốc là phần tử lớn nhất trong nhóm đang giữ; khi gặp phần tử nhỏ hơn gốc, thay gốc và sift-down. Mỗi phần tử mới cần tối đa \(O(\log k)\) khi được chấp nhận, và bộ nhớ là \(O(k)\).

## 13. Các lỗi thường gặp

**Nhầm heap với mảng đã sắp xếp.** Heap chỉ bảo đảm thứ tự giữa cha và con. Không thể tìm phần tử bất kỳ bằng tìm kiếm nhị phân trên mảng heap.

**Chỉ đổi gốc mà không sift-down.** Sau khi lấy cực trị, đưa phần tử cuối lên gốc có thể phá vỡ bất biến. Phải khôi phục bằng sift-down.

**Chọn sai con khi sift-down.** Với min-heap phải đổi với con nhỏ hơn; với max-heap phải đổi với con lớn hơn. Chọn con còn lại có thể để vi phạm bất biến ở nhánh kia.

**Đổi khóa nhưng luôn sift-up.** Khóa tăng trong min-heap thường phải sift-down; hướng di chuyển phụ thuộc khóa mới so với khóa cũ.

**Nghĩ rằng đổi ưu tiên theo ID luôn là O(log n).** Heap không tìm ID nhanh. Cần biết chỉ số hoặc duy trì bảng ánh xạ vị trí; nếu tìm tuyến tính trước, tổng thời gian là \(O(n)\).

**Quên cập nhật bảng vị trí khi swap.** Nếu có **position[id]**, mọi lần đổi chỗ phải cập nhật ánh xạ của cả hai phần tử.

**Cho rằng build-heap là O(n log n).** Cận này áp dụng cho cách chèn từng phần tử. Bottom-up build-heap là \(\Theta(n)\), vì phần lớn nút ở gần lá và chỉ đi xuống ít mức.

**Bỏ qua trường hợp heap rỗng hoặc chỉ có một phần tử.** **extract** cần xử lý riêng khi kích thước bằng 0; khi kích thước bằng 1, không cần sift-down sau khi xóa gốc.

**Không xử lý khóa bằng nhau.** Comparator cần tạo quy tắc nhất quán. Nếu cần FIFO giữa các phần tử cùng ưu tiên, phải thêm thành phần thứ tự vào khóa.

## 14. Quy trình chọn và phân tích heap

Khi quyết định dùng heap, hãy trả lời lần lượt:

1. **Cực trị cần lấy là gì?** Dùng min-heap cho khóa nhỏ nhất, max-heap cho khóa lớn nhất.
2. **Dữ liệu đến theo lô hay theo luồng?** Có sẵn toàn bộ mảng thì bottom-up build-heap là \(\Theta(n)\); dữ liệu đến dần thì insert từng phần tử.
3. **Có cần đổi ưu tiên không?** Nếu có, xác định ứng dụng giữ chỉ số, handle hay ID và cách ánh xạ đến vị trí.
4. **Có cần xóa phần tử bất kỳ không?** Nếu có, phải biết chỉ số hoặc dùng handle; nếu chỉ có giá trị, tìm kiếm vẫn \(O(n)\).
5. **Có cần thứ tự ổn định khi ưu tiên bằng nhau không?** Nếu có, thêm bộ đếm thứ tự vào comparator.
6. **Tính chi phí chuỗi thao tác.** Cộng số lần insert, extract, update và build; không chỉ nêu chi phí của một thao tác.
7. **Tính bộ nhớ.** Heap mảng cần \(O(n)\); bảng ánh xạ ID-vị trí cần thêm \(O(n)\).
8. **Kiểm tra bất biến sau mọi thay đổi.** Mỗi thao tác phải giữ hình dạng cây gần hoàn chỉnh và khôi phục thứ tự heap.

## 15. Tự kiểm tra cách hiểu

**Tình huống 1.** Vì sao **peek** của min-heap là \(O(1)\)? Vì phần tử nhỏ nhất luôn ở gốc, được lưu tại chỉ số 0.

**Tình huống 2.** Vì sao thêm một phần tử cần tối đa \(O(\log n)\)? Phần tử được thêm ở lá rồi sift-up qua tối đa chiều cao cây, mà chiều cao heap là \(O(\log n)\).

**Tình huống 3.** Vì sao **extract-min** không chỉ đơn giản xóa phần tử đầu mảng? Xóa gốc làm hỏng hình dạng cây; cần đưa phần tử cuối lên gốc rồi sift-down để giữ cây gần hoàn chỉnh và khôi phục thứ tự.

**Tình huống 4.** Trong min-heap, nếu khóa của một phần tử giảm, nên sift-up hay sift-down? Sift-up, vì phần tử có thể nhỏ hơn cha.

**Tình huống 5.** Trong min-heap, nếu khóa tăng, nên sift-up hay sift-down? Sift-down, vì phần tử có thể lớn hơn một trong các con.

**Tình huống 6.** Vì sao bottom-up build-heap là \(\Theta(n)\)? Phần lớn nút nằm gần lá và chỉ sift-down một số mức nhỏ; tổng \(\sum_h O((n/2^{h+1})(h+1))\) là \(O(n)\), đồng thời cần \(\Omega(n)\) để xử lý đầu vào.

**Tình huống 7.** Heap có tìm kiếm một giá trị bất kỳ trong \(O(\log n)\) không? Không. Quan hệ cha-con không tạo ra thứ tự toàn cục; worst-case cần duyệt \(O(n)\) nút.

**Tình huống 8.** Nếu đã có ID của phần tử cần đổi ưu tiên nhưng chưa biết vị trí, làm sao đạt \(O(\log n)\)? Duy trì bảng ánh xạ ID sang chỉ số heap và cập nhật nó sau mọi lần swap; tìm vị trí rồi sift-up hoặc sift-down.

## Kết luận

Heap nhị phân giữ cây gần hoàn chỉnh và bất biến thứ tự cha-con để hỗ trợ hàng đợi ưu tiên. Xem cực trị tốn \(O(1)\); thêm, lấy cực trị, đổi khóa khi đã biết vị trí và xóa phần tử đã biết chỉ số đều cần tối đa \(O(\log n)\). Tìm phần tử bất kỳ vẫn \(O(n)\) nếu không có bảng vị trí. Khi đã có cả mảng, bottom-up build-heap chỉ tốn \(\Theta(n)\), vì phần lớn nút ở gần lá và chỉ di chuyển qua ít mức. Phân tích đúng điều kiện về chỉ số, handle, comparator và hướng sift-up/sift-down giúp lựa chọn heap chính xác cho từng hàng đợi ưu tiên.
