# Heapsort và tổng chi phí xây heap rồi lấy phần tử

Heapsort là thuật toán sắp xếp dựa trên cấu trúc heap (đống nhị phân). Ý tưởng chính là biến mảng đầu vào thành một max-heap, sau đó lặp lại thao tác lấy phần tử lớn nhất và đặt nó vào cuối vùng chưa sắp xếp. Khi heap được xây bằng thuật toán bottom-up, chi phí xây heap là \(O(n)\), không phải \(O(n\log n)\). Tuy nhiên, lấy phần tử lớn nhất \(n-1\) lần, mỗi lần cần khôi phục heap trong \(O(\log n)\), nên tổng chi phí của giai đoạn lấy phần tử là \(O(n\log n)\).

Vì vậy, tổng thời gian của heapsort là:

\[
T(n)=O(n)+O(n\log n)=O(n\log n).
\]

Muốn hiểu đúng kết quả này, cần phân biệt chi phí xây heap với chi phí của từng lần lấy phần tử, đồng thời phân biệt xây heap bottom-up với cách chèn từng phần tử vào heap. Bài học này trình bày biểu diễn heap bằng mảng, tính đúng đắn của quy trình heapsort, phép cộng chi phí theo từng giai đoạn, bộ nhớ phụ và các biến thể thường gặp.

Bài học thuộc chương **Tìm kiếm và sắp xếp** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài này tập trung vào heapsort và cách cộng chi phí của quá trình xây heap rồi lấy phần tử.

## 1. Heap nhị phân là gì?

Heap nhị phân là một cây nhị phân gần đầy (complete binary tree) thỏa mãn tính chất heap. “Gần đầy” nghĩa là mọi mức, trừ có thể mức cuối, đều được lấp đầy; các nút ở mức cuối được đặt liên tiếp từ trái sang phải.

Có hai dạng heap phổ biến:

- **Max-heap:** khóa tại mỗi nút lớn hơn hoặc bằng khóa ở các nút con. Gốc chứa phần tử lớn nhất.
- **Min-heap:** khóa tại mỗi nút nhỏ hơn hoặc bằng khóa ở các nút con. Gốc chứa phần tử nhỏ nhất.

Heap không phải cây tìm kiếm nhị phân. Trong max-heap, ta biết cha không nhỏ hơn con, nhưng không có quy tắc rằng mọi khóa bên trái nhỏ hơn mọi khóa bên phải. Vì vậy, heap phù hợp để lấy cực đại hoặc cực tiểu nhanh, không phù hợp để tìm một khóa bất kỳ nhanh như bảng băm hay cây tìm kiếm cân bằng.

### 1.1. Ví dụ max-heap

Một max-heap có thể có dạng:

~~~text
              16
            /    \
           14     10
          /  \   /  \
         8    7  9    3
        / \
       2   4
~~~

Mỗi nút cha có giá trị không nhỏ hơn các nút con trực tiếp. Gốc là 16, phần tử lớn nhất trong heap.

Heap có chiều cao \(O(\log n)\), vì cây nhị phân gần đầy có số nút tăng theo cấp số nhân theo chiều cao. Do đó, một thao tác đi dọc một đường từ gốc đến lá chỉ cần \(O(\log n)\) bước.

## 2. Biểu diễn heap bằng mảng

Vì cây heap là cây nhị phân gần đầy, có thể lưu các nút theo thứ tự từng mức trong một mảng liên tiếp. Cách này không cần lưu con trỏ trái/phải cho từng nút.

Với mảng đánh chỉ số từ 0, nút tại vị trí \(i\) có:

\[
\operatorname{parent}(i)=\left\lfloor\frac{i-1}{2}\right\rfloor
\quad (i>0),
\]

\[
\operatorname{left}(i)=2i+1,
\qquad
\operatorname{right}(i)=2i+2.
\]

Nếu dùng chỉ số bắt đầu từ 1, công thức tương ứng là cha \(\lfloor i/2\rfloor\), con trái \(2i\) và con phải \(2i+1\). Cần thống nhất một quy ước chỉ số trong toàn bộ mã và phép phân tích.

Ví dụ, mảng:

~~~text
A = [16, 14, 10, 8, 7, 9, 3, 2, 4]
~~~

biểu diễn cây ở mục trước. Với \(i=1\), giá trị 14 có con trái ở vị trí 3 (giá trị 8) và con phải ở vị trí 4 (giá trị 7).

### 2.1. Heap-size và chiều dài mảng

Trong heapsort, ta thường giữ hai đại lượng:

- \(n\): số phần tử ban đầu.
- heap-size: số phần tử hiện còn thuộc heap.

Sau khi đưa phần tử lớn nhất ra cuối vùng chưa sắp xếp, heap-size giảm đi 1. Mảng vẫn có \(n\) phần tử, nhưng phần đuôi đã được sắp xếp không còn thuộc heap.

Nếu heap-size bằng \(h\), các phần tử của heap nằm trong đoạn:

\[
A[0],A[1],\ldots,A[h-1].
\]

Mọi phép tính con trái/phải phải kiểm tra chỉ số con có nhỏ hơn heap-size hay không, không chỉ nhỏ hơn độ dài mảng ban đầu.

## 3. Hai thao tác nền tảng

Heapsort dựa trên hai thao tác chính:

1. **Sift-down (đẩy xuống):** khôi phục tính chất heap tại một nút khi các cây con của nó đã là heap.
2. **Build-heap (xây heap):** biến một mảng tùy ý thành max-heap hoặc min-heap.

Sau khi có max-heap, thao tác lấy phần tử lớn nhất được thực hiện bằng cách đổi chỗ gốc với phần tử cuối heap, giảm kích thước heap rồi sift-down từ gốc.

### 3.1. Sift-down trong max-heap

Giả sử nút root có thể vi phạm tính chất max-heap, nhưng các cây con của nó đã là max-heap. Ta:

1. Tìm phần tử lớn nhất trong nút gốc và hai con tồn tại.
2. Nếu nút gốc đã lớn nhất, dừng.
3. Nếu một con lớn hơn, đổi chỗ gốc với con lớn nhất.
4. Tiếp tục sift-down tại vị trí mới của phần tử vừa bị đẩy xuống.

Mã giả dạng lặp:

~~~text
SIFT_DOWN_MAX(A, root, heap_size):
    while left(root) < heap_size:
        largest = root
        l = left(root)
        r = right(root)

        if A[l] > A[largest]:
            largest = l

        if r < heap_size and A[r] > A[largest]:
            largest = r

        if largest == root:
            break

        swap(A[root], A[largest])
        root = largest
~~~

Mỗi vòng lặp đi xuống nhiều nhất một mức của cây. Vì chiều cao heap là \(O(\log n)\), ta có:

\[
T_{\text{sift-down}}(n)=O(\log n).
\]

Trong trường hợp nút đã thỏa heap property, vòng lặp có thể dừng ngay, nên chi phí thực tế của một lần gọi có thể thấp hơn. Cận \(O(\log n)\) là cận trên trong trường hợp xấu nhất.

### 3.2. Vì sao sift-down đúng?

Giả sử hai cây con của root đều là max-heap. Nếu root không nhỏ hơn cả hai con, toàn bộ cây con gốc root đã là max-heap và ta có thể dừng.

Nếu một con lớn hơn root, đổi root với con lớn nhất:

- Nút mới ở vị trí gốc lớn hơn hoặc bằng nút con còn lại.
- Cây con vốn thuộc về nút con lớn nhất vẫn giữ tính chất heap bên dưới, trừ vị trí mà giá trị cũ của root vừa được chuyển xuống.
- Chỉ vị trí mới đó có thể tiếp tục vi phạm heap property.

Do đó, tiếp tục sift-down tại vị trí mới sẽ khôi phục heap property. Mỗi lần đổi chỗ đưa vị trí cần kiểm tra xuống một mức; thuật toán kết thúc khi không còn vi phạm hoặc chạm lá.

## 4. Xây max-heap bottom-up

Một cách xây heap là chèn từng phần tử vào heap đang có. Nhưng nếu tất cả phần tử đã nằm trong mảng, cách hiệu quả hơn là xây từ dưới lên.

Trong mảng 0-based có \(n\) phần tử:

- Các nút từ \(\lfloor n/2\rfloor\) đến \(n-1\) là lá.
- Lá tự nó đã là heap có một nút.
- Nút trong cuối cùng nằm tại \(\lfloor n/2\rfloor-1\).
- Duyệt các nút trong theo thứ tự giảm dần chỉ số, gọi sift-down tại từng nút.

Mã giả:

~~~text
BUILD_MAX_HEAP(A):
    heap_size = length(A)

    for i = floor(heap_size / 2) - 1 downto 0:
        SIFT_DOWN_MAX(A, i, heap_size)

    return heap_size
~~~

Khi xử lý nút \(i\), các nút con của nó có chỉ số lớn hơn \(i\), nên đã được xử lý trước đó. Vì thế, các cây con của \(i\) đã là max-heap; điều kiện áp dụng sift-down được thỏa.

### 4.1. Ví dụ xây heap

Cho mảng:

~~~text
A = [4, 10, 3, 5, 1]
~~~

Với \(n=5\), nút trong cuối cùng là:

\[
\left\lfloor\frac{5}{2}\right\rfloor-1=1.
\]

Ta xử lý \(i=1\) rồi \(i=0\).

- Tại \(i=1\), giá trị 10 có hai con 5 và 1. Nút đã thỏa max-heap.
- Tại \(i=0\), giá trị 4 có hai con 10 và 3. Đổi 4 với 10.
- Tiếp tục tại vị trí 1: giá trị 4 có hai con 5 và 1. Đổi 4 với 5.

Kết quả:

~~~text
A = [10, 5, 3, 4, 1]
~~~

Gốc là phần tử lớn nhất và mọi nút cha đều không nhỏ hơn các con.

## 5. Vì sao Build-Heap bottom-up chỉ tốn O(n)?

Một nhầm lẫn thường gặp là: có \(n\) nút, mỗi lần sift-down tốn \(O(\log n)\), vậy xây heap phải tốn \(O(n\log n)\). Lập luận này dùng cùng cận xấu nhất cho mọi nút và bỏ qua việc phần lớn nút nằm gần lá.

Thực tế:

- Gần một nửa số nút là lá, không cần sift-down.
- Khoảng một phần tư số nút có chiều cao tối đa 1.
- Khoảng một phần tám số nút có chiều cao tối đa 2.
- Số nút có thể đi xuống \(h\) mức giảm theo cấp số nhân khi \(h\) tăng.

Gọi \(h(v)\) là chiều cao của nút \(v\), tức số cạnh tối đa từ \(v\) đến một lá trong cây con của nó. Chi phí sift-down tại nút \(v\) là \(O(h(v))\). Tổng chi phí xây heap bị chặn bởi:

\[
T_{\text{build}}(n)
=
O\left(\sum_{v}h(v)\right).
\]

Trong cây nhị phân gần đầy, số nút có chiều cao \(h\) không vượt quá một hằng số nhân \(n/2^{h+1}\). Vì vậy:

\[
\begin{aligned}
T_{\text{build}}(n)
&=O\left(
\sum_{h=0}^{\lfloor\log n\rfloor}
\frac{n}{2^{h+1}}\cdot h
\right)\\
&=O\left(
n\sum_{h=0}^{\infty}\frac{h}{2^{h+1}}
\right)\\
&=O(n).
\end{aligned}
\]

Chuỗi vô hạn \(\sum_{h=0}^{\infty}h/2^{h+1}\) hội tụ đến một hằng số. Do đó, tổng chi phí bottom-up là tuyến tính.

Mặt khác, một thuật toán xây heap phải xem xét các phần tử đầu vào để tổ chức chúng; với mô hình xây heap tổng quát, chi phí là \(\Omega(n)\). Kết hợp hai cận:

\[
\boxed{T_{\text{build}}(n)=\Theta(n).}
\]

### 5.1. Một cách nhìn theo tổng chiều cao

Với cây gần đầy, có thể hình dung tổng số mức mà các nút phải đi xuống:

| Chiều cao tối đa \(h\) | Số nút ở nhóm đó (xấp xỉ) | Tổng công việc nhóm (xấp xỉ) |
|---:|---:|---:|
| 0 | \(n/2\) | \(0\) |
| 1 | \(n/4\) | \(n/4\) |
| 2 | \(n/8\) | \(n/4\) |
| 3 | \(n/16\) | \(3n/16\) |
| 4 | \(n/32\) | \(n/8\) |

Các nhóm ở chiều cao nhỏ chứa nhiều nút nhưng mỗi nút chỉ cần rất ít bước. Các nhóm ở chiều cao lớn có thể cần nhiều bước hơn nhưng số nút ít. Tổng các nhóm vẫn là \(O(n)\).

## 6. Xây heap bằng chèn từng phần tử khác gì?

Một cách khác để xây heap là bắt đầu với heap rỗng rồi chèn lần lượt \(n\) phần tử. Mỗi lần chèn đặt phần tử vào cuối mảng và sift-up (đẩy lên) để khôi phục heap.

Chi phí một lần chèn trong trường hợp xấu nhất là \(O(\log n)\). Vì vậy, cận trên tổng quát cho \(n\) lần chèn là:

\[
T_{\text{insert-build}}(n)=O(n\log n).
\]

Có thể viết chi tiết:

\[
T_{\text{insert-build}}(n)
=
\sum_{i=1}^{n}O(\log i)
=
O(n\log n).
\]

Điều này không mâu thuẫn với \(O(n)\) của bottom-up Build-Heap. Hai cách xây heap thực hiện các chuỗi thao tác khác nhau:

| Cách xây | Công việc chính | Tổng thời gian |
|---|---|---:|
| Bottom-up | Sift-down từ các nút trong theo thứ tự giảm dần | \(\Theta(n)\) |
| Chèn từng phần tử | Mỗi phần tử mới được thêm rồi sift-up | \(O(n\log n)\) |

Khi đã có toàn bộ mảng và mục tiêu chỉ là biến nó thành heap, bottom-up thường là lựa chọn hiệu quả hơn. Khi dữ liệu đến trực tuyến từng phần tử và cần heap hợp lệ sau mỗi lần nhận, chèn từng phần tử có thể phù hợp hơn.

## 7. Lấy phần tử lớn nhất khỏi max-heap

Trong max-heap, phần tử lớn nhất ở gốc \(A[0]\). Để lấy phần tử này:

1. Lưu giá trị tại gốc làm kết quả.
2. Đổi gốc với phần tử cuối của heap.
3. Giảm heap-size đi 1; phần tử vừa lấy nằm ngoài heap.
4. Sift-down từ gốc để khôi phục max-heap.
5. Trả về giá trị lớn nhất đã lấy.

Mã giả:

~~~text
EXTRACT_MAX(A, heap_size):
    if heap_size == 0:
        error "heap is empty"

    maximum = A[0]
    swap(A[0], A[heap_size - 1])
    heap_size = heap_size - 1

    if heap_size > 0:
        SIFT_DOWN_MAX(A, 0, heap_size)

    return maximum, heap_size
~~~

Đổi chỗ gốc với phần tử cuối chỉ tốn \(O(1)\). Sift-down tốn tối đa \(O(\log h)\) khi heap hiện có \(h\) phần tử. Do đó:

\[
T_{\text{extract-max}}(h)=O(\log h).
\]

Truy cập phần tử lớn nhất trước khi xóa chỉ tốn \(O(1)\), nhưng lấy nó ra và duy trì heap có chi phí \(O(\log h)\).

## 8. Heapsort: xây heap rồi lấy phần tử

Để sắp xếp tăng dần, heapsort dùng max-heap:

1. Xây max-heap từ toàn bộ mảng.
2. Phần tử lớn nhất đang ở gốc.
3. Đổi gốc với phần tử cuối vùng heap.
4. Thu nhỏ heap đi 1; phần tử vừa chuyển ra cuối đã ở đúng vị trí cuối cùng trong mảng tăng dần.
5. Sift-down để khôi phục max-heap trên phần chưa sắp xếp.
6. Lặp lại cho đến khi heap chỉ còn một phần tử.

Mã giả đầy đủ:

~~~text
HEAPSORT(A):
    n = length(A)
    BUILD_MAX_HEAP(A)

    heap_size = n

    for end = n - 1 downto 1:
        swap(A[0], A[end])
        heap_size = heap_size - 1
        SIFT_DOWN_MAX(A, 0, heap_size)

    return A
~~~

Sau vòng lặp, mảng được sắp xếp tăng dần. Mỗi lần lặp cố định thêm một phần tử lớn nhất vào cuối vùng chưa sắp xếp.

### 8.1. Ví dụ trực quan

Với mảng:

~~~text
[4, 10, 3, 5, 1]
~~~

Sau khi xây max-heap:

~~~text
[10, 5, 3, 4, 1]
~~~

Lấy 10: đổi gốc với cuối heap, giảm heap-size rồi sift-down:

~~~text
[5, 4, 3, 1 | 10]
~~~

Lấy 5:

~~~text
[4, 1, 3 | 5, 10]
~~~

Lấy 4:

~~~text
[3, 1 | 4, 5, 10]
~~~

Lấy 3:

~~~text
[1 | 3, 4, 5, 10]
~~~

Mảng cuối cùng:

~~~text
[1, 3, 4, 5, 10]
~~~

Ký hiệu dấu gạch đứng phân tách vùng còn là heap ở bên trái và vùng đã được sắp xếp ở bên phải.

## 9. Tính đúng đắn của heapsort

Có thể chứng minh tính đúng đắn bằng bất biến vòng lặp.

Trước mỗi vòng lặp:

1. Vùng \(A[0\ldots heap\_size-1]\) là một max-heap.
2. Vùng \(A[heap\_size\ldots n-1]\) đã được sắp xếp tăng dần.
3. Mọi phần tử trong heap không lớn hơn mọi phần tử trong vùng đã sắp xếp.

**Khởi tạo:** Sau Build-Max-Heap, toàn bộ mảng là max-heap. Vùng đã sắp xếp rỗng, nên bất biến đúng.

**Duy trì:** Gốc của max-heap là phần tử lớn nhất trong vùng chưa sắp xếp. Đổi gốc với phần tử cuối heap đặt giá trị lớn nhất vào đầu vùng đã sắp xếp. Vì giá trị này không nhỏ hơn các phần tử còn lại trong heap, nó có thể đứng trước các giá trị đã được cố định ở cuối theo thứ tự tăng dần. Sau khi giảm heap-size, sift-down khôi phục max-heap cho vùng còn lại. Bất biến tiếp tục đúng.

**Kết thúc:** Khi heap-size còn 1, phần còn lại chỉ có một phần tử. Vùng cuối đã sắp xếp và phần tử còn lại không lớn hơn các phần tử phía sau. Do đó, toàn bộ mảng được sắp xếp tăng dần.

## 10. Cộng tổng chi phí: Build-Heap + n-1 lần Extract-Max

Đây là phần cốt lõi của bài học. Không được chỉ nêu chi phí của một lần lấy phần tử rồi quên số lần thao tác.

### 10.1. Chi phí xây heap

Bottom-up Build-Max-Heap có:

\[
T_{\text{build}}(n)=\Theta(n).
\]

Đây là chi phí một lần ở đầu thuật toán.

### 10.2. Chi phí mỗi lần lấy phần tử

Khi heap hiện có \(h\) phần tử, một lần Extract-Max cần sift-down trên heap còn \(h-1\) phần tử. Chi phí xấu nhất:

\[
T_{\text{extract}}(h)=O(\log h).
\]

Trong heapsort, số phần tử trong heap giảm lần lượt từ \(n\) xuống 1. Ta thực hiện \(n-1\) lần lấy phần tử.

### 10.3. Tổng chi phí giai đoạn lấy phần tử

Tổng thời gian được chặn trên bởi:

\[
\begin{aligned}
T_{\text{extract-all}}(n)
&=\sum_{h=2}^{n}O(\log h)\\
&=O\left(\sum_{h=2}^{n}\log h\right)\\
&=O(n\log n).
\end{aligned}
\]

Cách chặn đơn giản hơn cũng cho cùng kết quả: mỗi lần lấy phần tử không quá \(O(\log n)\), có \(n-1\) lần, nên tổng không quá \(O(n\log n)\).

### 10.4. Tổng thời gian heapsort

Cộng hai giai đoạn:

\[
\begin{aligned}
T_{\text{heapsort}}(n)
&=T_{\text{build}}(n)+T_{\text{extract-all}}(n)\\
&=O(n)+O(n\log n)\\
&=O(n\log n).
\end{aligned}
\]

Heapsort là thuật toán sắp xếp dựa trên so sánh; trong trường hợp xấu nhất, cận dưới cho bài toán sắp xếp tổng quát là \(\Omega(n\log n)\). Heapsort đạt cận trên \(O(n\log n)\), nên thời gian trường hợp xấu nhất là:

\[
\boxed{T_{\text{worst}}(n)=\Theta(n\log n).}
\]

Chi phí xây heap tuyến tính không làm thay đổi bậc tổng thể vì giai đoạn lấy phần tử chiếm \(O(n\log n)\).

## 11. Nếu chỉ lấy k phần tử lớn nhất thì sao?

Không phải ứng dụng nào cũng cần sắp xếp toàn bộ mảng. Có thể chỉ cần \(k\) phần tử lớn nhất.

Nếu xây max-heap bottom-up rồi lấy tối đa \(k\) phần tử, với \(0\le k\le n\), tổng chi phí là:

\[
T(n,k)=O(n+k\log n).
\]

Trong đó:

- \(O(n)\) để xây heap.
- Mỗi lần lấy phần tử tốn tối đa \(O(\log n)\).
- Có tối đa \(k\) lần lấy.

Nếu \(k\) nhỏ hơn nhiều so với \(n\), cách này có thể tránh chi phí sắp xếp toàn bộ \(O(n\log n)\). Nếu cần mọi phần tử theo thứ tự, phải lấy gần hết heap và kết quả trở lại \(O(n\log n)\).

Một lựa chọn khác là duy trì một min-heap kích thước \(k\) khi quét mảng để giữ top-k; chi phí của cách đó thường được phân tích riêng là \(O(n\log k)\), với bộ nhớ \(O(k)\). Không nên nhầm cách này với việc xây max-heap trên toàn bộ mảng rồi lấy \(k\) phần tử.

## 12. Độ phức tạp thời gian và bộ nhớ

| Thành phần | Thời gian | Ghi chú |
|---|---:|---|
| Tính cha/con theo chỉ số | \(O(1)\) | Phép toán số nguyên |
| Đọc gốc max-heap | \(O(1)\) | Không xóa phần tử |
| Sift-down | \(O(\log n)\) | Cận xấu nhất |
| Extract-Max | \(O(\log n)\) | Gồm đổi chỗ và sift-down |
| Build-Heap bottom-up | \(\Theta(n)\) | Xử lý nút trong từ dưới lên |
| \(n-1\) lần Extract-Max | \(O(n\log n)\) | Tổng các chiều cao heap |
| Heapsort | \(\Theta(n\log n)\) trường hợp xấu nhất | Sắp xếp toàn bộ mảng |

### 12.1. Bộ nhớ phụ

Heapsort có thể sắp xếp trực tiếp trên mảng đầu vào. Nếu dùng sift-down dạng lặp, thuật toán chỉ cần một số biến tạm và một biến chỉ số:

\[
S_{\text{aux}}(n)=O(1).
\]

Vì vậy, heapsort thường được gọi là thuật toán sắp xếp tại chỗ (in-place).

Nếu cài đặt sift-down bằng đệ quy, độ sâu ngăn xếp có thể là \(O(\log n)\). Khi cần bảo đảm bộ nhớ phụ hằng số, có thể dùng phiên bản lặp.

Heap được biểu diễn ngay trong mảng nên không cần cấp phát một cây nút riêng.

## 13. Heapsort có ổn định không?

Một thuật toán sắp xếp ổn định (stable) giữ nguyên thứ tự tương đối của các phần tử có khóa bằng nhau.

Heapsort thông thường **không ổn định**. Các phép đổi chỗ giữa gốc và phần tử cuối, hoặc giữa nút cha và con trong sift-down, có thể đảo thứ tự tương đối của hai phần tử có khóa bằng nhau.

Ví dụ, nếu hai bản ghi có cùng điểm số nhưng có thứ tự ban đầu khác nhau, sau nhiều lần đổi chỗ chúng có thể xuất hiện theo thứ tự ngược lại trong kết quả.

Nếu cần ổn định, có thể gắn thêm chỉ số ban đầu vào khóa so sánh hoặc chọn một thuật toán ổn định khác. Tuy nhiên, gắn chỉ số có thể làm thay đổi chi phí bộ nhớ và cách so sánh; không nên gọi heapsort nguyên bản là ổn định.

## 14. Max-heap hay min-heap?

Để sắp xếp tăng dần bằng heapsort tại chỗ, dùng max-heap:

- Gốc chứa phần tử lớn nhất.
- Mỗi lần đưa gốc ra cuối vùng chưa sắp xếp.
- Kết quả lớn dần từ cuối mảng về đầu.

Nếu dùng min-heap và đưa phần tử nhỏ nhất ra cuối theo cùng quy trình, thứ tự kết quả sẽ không phải tăng dần. Có thể dùng min-heap để tạo thứ tự giảm dần khi đặt phần tử nhỏ nhất ở cuối mỗi lượt, hoặc thay đổi cách ghi kết quả.

Điều quan trọng là phải thống nhất quan hệ heap với hướng sắp xếp và vị trí lưu phần tử đã lấy.

## 15. Các lỗi cài đặt thường gặp

- **Dùng sai chỉ số con.** Với mảng 0-based, con trái là \(2i+1\), con phải là \(2i+2\).
- **Quên kiểm tra con phải.** Nút cuối của một mức có thể chỉ có con trái.
- **Dùng độ dài mảng thay cho heap-size.** Phần đuôi đã sắp xếp không còn thuộc heap.
- **Xây heap từ trên xuống.** Bottom-up phải xử lý các nút trong theo thứ tự giảm dần chỉ số.
- **Nhầm Build-Heap là \(O(n\log n)\).** Cận đó phù hợp với cách chèn từng phần tử; bottom-up là \(O(n)\).
- **Chỉ tính một lần Extract-Max.** Heapsort lấy phần tử \(n-1\) lần; phải cộng chi phí của toàn chuỗi.
- **Không giảm heap-size sau khi đổi gốc.** Phần tử đã đặt đúng vị trí cuối phải nằm ngoài heap.
- **Sift-down sai con được chọn.** Trong max-heap phải đổi với con lớn hơn, không phải con bất kỳ.
- **Không tiếp tục sift-down sau khi đổi chỗ.** Vi phạm có thể được chuyển xuống một mức thấp hơn.
- **Dùng điều kiện vòng lặp sai.** Khi heap-size bằng 1, không còn lần lấy phần tử nào cần thực hiện.
- **Cho rằng heap là cây tìm kiếm.** Heap chỉ bảo đảm quan hệ cha–con, không bảo đảm thứ tự giữa các nhánh.
- **Cho rằng heapsort ổn định.** Các phép đổi chỗ có thể đảo thứ tự phần tử bằng khóa.

## 16. Khi nào nên dùng heapsort?

Heapsort hữu ích khi:

- Cần cận thời gian trường hợp xấu nhất \(O(n\log n)\).
- Cần sắp xếp tại chỗ với bộ nhớ phụ \(O(1)\) bằng cài đặt lặp.
- Không yêu cầu tính ổn định.
- Muốn hiểu mối liên hệ giữa heap, hàng đợi ưu tiên và sắp xếp.

Heapsort có thể kém thuận lợi hơn quicksort hoặc mergesort trong một số môi trường do tính cục bộ bộ nhớ và số lần truy cập mảng. Quá trình sift-down nhảy giữa các mức cây trong mảng, có thể gây truy cập cache kém hơn một số thuật toán sắp xếp tuần tự. Đây là nhận xét về hiệu năng thực tế; nó không thay đổi cận tiệm cận.

Nếu cần ổn định, mergesort hoặc một thuật toán ổn định phù hợp có thể là lựa chọn tốt hơn. Nếu cần bảo đảm xấu nhất và bộ nhớ phụ thấp, heapsort là một phương án đáng cân nhắc.

## 17. Đo thực nghiệm từng giai đoạn

Khi benchmark heapsort, nên đo riêng:

1. Thời gian Build-Heap.
2. Thời gian của toàn bộ giai đoạn extract.
3. Tổng thời gian heapsort.
4. Số lần so sánh.
5. Số lần đổi chỗ.
6. Số lần gọi sift-down và số mức đi xuống.
7. Bộ nhớ phụ và chi phí cấp phát.

Có thể dùng các kích thước đầu vào tăng dần:

| \(n\) | Build-Heap | Extract-all | Tổng |
|---:|---:|---:|---:|
| \(n_1\) | ... | ... | ... |
| \(n_2\) | ... | ... | ... |
| \(n_3\) | ... | ... | ... |

Khi \(n\) tăng gấp đôi, thời gian Build-Heap có xu hướng tăng gần tuyến tính, trong khi giai đoạn extract tăng theo \(n\log n\). Đo riêng hai phần giúp kiểm tra mô hình phân tích thay vì chỉ quan sát một con số tổng.

Nên lặp benchmark, dùng cùng môi trường, tách thời gian cấp phát/đọc dữ liệu khỏi thời gian thuật toán khi phù hợp, và thử nhiều kiểu đầu vào: ngẫu nhiên, đã tăng dần, đã giảm dần, nhiều khóa trùng. Thời gian đo có thể chịu ảnh hưởng của cache, bộ cấp phát, compiler và phần cứng.

## 18. Bài tập tự kiểm tra

1. Với mảng 0-based, con trái và con phải của nút ở chỉ số \(i\) là gì?
2. Vì sao các nút từ \(\lfloor n/2\rfloor\) đến \(n-1\) là lá?
3. Vì sao Build-Heap bottom-up có thời gian \(O(n)\), dù một lần sift-down có thể tốn \(O(\log n)\)?
4. Nếu xây heap bằng cách chèn từng phần tử, cận trên tổng thời gian là bao nhiêu?
5. Một lần Extract-Max trên heap có \(h\) phần tử tốn bao nhiêu trong trường hợp xấu nhất?
6. Heapsort thực hiện bao nhiêu lần đưa gốc ra cuối mảng?
7. Vì sao tổng chi phí extract-all là \(O(n\log n)\)?
8. Viết công thức tổng thời gian heapsort từ chi phí build và extract.
9. Heapsort có ổn định không? Vì sao?
10. Nếu chỉ cần \(k\) phần tử lớn nhất, dùng Build-Max-Heap rồi extract \(k\) lần có cận trên nào?

**Đáp án gợi ý**

1. Con trái \(2i+1\), con phải \(2i+2\).
2. Với các chỉ số lớn hơn \(\lfloor n/2\rfloor-1\), công thức chỉ số con vượt ra ngoài mảng; vì vậy chúng không có con.
3. Phần lớn nút ở gần lá nên chiều cao cần sift-down nhỏ; tổng \(\sum_v h(v)\) trên cây gần đầy là \(O(n)\).
4. \(O(n\log n)\), vì có \(n\) lần chèn, mỗi lần có cận trên \(O(\log n)\).
5. \(O(\log h)\).
6. \(n-1\) lần, vì khi heap còn một phần tử thì không cần đổi gốc nữa.
7. Có \(n-1\) lần, mỗi lần không quá \(O(\log n)\), nên tổng không quá \(O(n\log n)\).
8. \(T(n)=\Theta(n)+O(n\log n)=O(n\log n)\); trường hợp xấu nhất là \(\Theta(n\log n)\).
9. Không. Các phép đổi chỗ có thể đảo thứ tự tương đối của phần tử bằng khóa.
10. \(O(n+k\log n)\), gồm xây heap \(O(n)\) và tối đa \(k\) lần extract \(O(\log n)\).

## 19. Ghi nhớ

Heapsort bắt đầu bằng việc xây max-heap bottom-up trong \(\Theta(n)\). Sau đó, thuật toán lấy phần tử lớn nhất \(n-1\) lần; mỗi lần đổi gốc với phần tử cuối heap, giảm heap-size và sift-down trong \(O(\log n)\). Vì vậy:

\[
T(n)=\Theta(n)+O(n\log n)=O(n\log n).
\]

Trong trường hợp xấu nhất, heapsort có thời gian \(\Theta(n\log n)\). Với sift-down dạng lặp, thuật toán dùng \(O(1)\) bộ nhớ phụ và sắp xếp tại chỗ, nhưng không ổn định. Khi phân tích, hãy luôn tách chi phí xây heap bottom-up khỏi tổng chi phí lấy phần tử, không nhầm bottom-up \(O(n)\) với xây heap bằng chèn lặp \(O(n\log n)\), và không quên nhân chi phí một lần extract với số lần thực hiện.
