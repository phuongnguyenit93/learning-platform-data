# Heapsort và tổng chi phí xây heap rồi lấy phần tử

Heapsort sắp xếp một mảng bằng cách xây dựng heap, sau đó liên tục lấy phần tử lớn nhất và đưa nó về cuối vùng chưa sắp xếp. Phân tích thuật toán cần tách hai giai đoạn: xây heap ban đầu bằng cách hiệu chỉnh từ dưới lên tốn \(O(n)\), còn lấy phần tử lớn nhất và khôi phục heap lặp lại \(n-1\) lần tốn tổng cộng \(O(n\log n)\). Vì vậy, thời gian worst-case của Heapsort là \(\Theta(n\log n)\).

Một lỗi phân tích thường gặp là cho rằng xây heap bằng cách gọi **sift-down** cho từng nút sẽ tốn \(O(n\log n)\), vì mỗi lần hiệu chỉnh có thể tốn \(O(\log n)\). Cách nhân số nút với chi phí lớn nhất của một nút bỏ qua việc phần lớn nút nằm gần lá và chỉ có thể đi xuống rất ít mức. Bài học này chứng minh tổng chi phí xây heap là tuyến tính, rồi cộng với chi phí của toàn bộ giai đoạn lấy phần tử.

## 1. Heap nhị phân và biểu diễn bằng mảng

Heap nhị phân (binary heap) là một cây nhị phân hoàn chỉnh: mọi tầng, trừ tầng cuối, đều đầy; các nút ở tầng cuối được điền từ trái sang phải.

Với **max-heap**, mỗi nút cha có khóa không nhỏ hơn khóa của các nút con:

\[
A[\operatorname{parent}(i)]\geq A[i]
\]

Do đó, phần tử lớn nhất luôn nằm ở gốc. Heap không phải là một mảng đã được sắp xếp; nó chỉ bảo đảm quan hệ thứ tự giữa cha và con.

Với mảng đánh chỉ số từ 0, các quan hệ được tính như sau:

| Vị trí | Chỉ số |
|---|---|
| Nút cha của \(i>0\) | \(\lfloor(i-1)/2\rfloor\) |
| Con trái của \(i\) | \(2i+1\) |
| Con phải của \(i\) | \(2i+2\) |

Ví dụ, mảng:

\[
[10,5,3,4,1]
\]

biểu diễn max-heap:

    tree:
            10
           /  \
          5    3
         / \
        4   1

Mỗi nút cha đều lớn hơn hoặc bằng các nút con. Vì vậy, gốc 10 là phần tử lớn nhất.

## 2. Hai thao tác cơ bản: sift-down và lấy cực đại

### Sift-down

Thao tác **sift-down** khôi phục tính chất max-heap tại nút \(i\), giả sử các cây con trái và phải đã là max-heap. Nếu một nút con lớn hơn nút hiện tại, ta đổi chỗ với nút con lớn nhất rồi tiếp tục ở vị trí mới.

Mã giả dùng vòng lặp:

    function sift_down(A, i, heap_size):
        while true:
            largest = i
            left = 2 * i + 1
            right = 2 * i + 2

            if left < heap_size and A[left] > A[largest]:
                largest = left

            if right < heap_size and A[right] > A[largest]:
                largest = right

            if largest == i:
                return

            swap(A[i], A[largest])
            i = largest

Mỗi vòng lặp đi xuống đúng một tầng của cây. Chiều cao heap là \(O(\log n)\), nên:

\[
T_{\mathrm{sift-down}}(n)=O(\log n)
\]

Vòng lặp có thể dừng sớm nếu nút hiện tại đã lớn hơn hoặc bằng các nút con. Cận \(O(\log n)\) là cận trên cho một lần gọi.

### Lấy phần tử lớn nhất

Trong max-heap, phần tử lớn nhất nằm ở gốc. Để lấy nó:

1. Lưu giá trị ở gốc.
2. Đưa phần tử cuối vùng heap lên gốc.
3. Giảm kích thước heap đi một.
4. Gọi **sift-down** từ gốc để khôi phục tính chất heap.

Mã giả:

    function extract_max(A, heap_size):
        if heap_size == 0:
            return EMPTY

        maximum = A[0]
        A[0] = A[heap_size - 1]
        heap_size = heap_size - 1

        if heap_size > 0:
            sift_down(A, 0, heap_size)

        return (maximum, heap_size)

Một lần lấy cực đại tốn \(O(\log n)\) trong trường hợp xấu nhất, vì chỉ cần hiệu chỉnh một đường từ gốc xuống lá.

## 3. Xây max-heap từ dưới lên

Một cách xây heap là chèn từng phần tử vào heap đang có. Mỗi lần chèn có thể đi lên \(O(\log n)\) tầng, nên xây \(n\) phần tử theo cách này có cận \(O(n\log n)\).

Heapsort dùng cách xây khác: bắt đầu từ nút cha cuối cùng và gọi **sift-down** theo thứ tự chỉ số giảm dần:

    function build_max_heap(A):
        n = length(A)
        heap_size = n

        for i = floor(n / 2) - 1 down to 0:
            sift_down(A, i, heap_size)

        return heap_size

Các lá không cần hiệu chỉnh vì một nút không có con đã tự thỏa tính chất heap. Trong mảng đánh chỉ số từ 0, các lá bắt đầu tại floor(n/2), nên nút cha cuối cùng là floor(n/2)-1.

Thứ tự đi từ phải sang trái bảo đảm rằng khi xử lý nút \(i\), các cây con của nó đã được xây thành heap. **Sift-down** tại \(i\) chỉ cần đưa giá trị hiện tại xuống đúng vị trí để toàn bộ cây con gốc \(i\) trở thành heap.

## 4. Vì sao xây heap bottom-up tốn O(n)?

Một lời gọi **sift-down** có thể tốn \(O(\log n)\), nhưng không phải mọi nút đều có thể đi xuống \(\log n\) tầng. Nút ở gần lá chỉ có chiều cao nhỏ.

Gọi \(h(v)\) là chiều cao của nút \(v\), tức số cạnh lớn nhất trên đường từ nút đó xuống một lá trong cây con của nó. Chi phí **sift-down** tại \(v\) là \(O(h(v)+1)\).

Trong một cây nhị phân hoàn chỉnh có \(n\) nút, số nút có chiều cao đúng bằng \(h\) không vượt quá:

\[
\left\lceil\frac{n}{2^{h+1}}\right\rceil
\]

Do đó, tổng chi phí xây heap được chặn bởi:

\[
\begin{aligned}
T_{\mathrm{build}}(n)
&=O\left(\sum_{h=0}^{\lfloor\log_2 n\rfloor}
\left(\frac{n}{2^{h+1}}+1\right)(h+1)\right)\\
&=O\left(
n\sum_{h=0}^{\infty}\frac{h+1}{2^{h+1}}
+\sum_{h=0}^{\lfloor\log_2 n\rfloor}(h+1)
\right)
\end{aligned}
\]

Chuỗi:

\[
\sum_{h=0}^{\infty}\frac{h+1}{2^{h+1}}
=2
\]

là một hằng số; tổng thứ hai là \(O((\log n)^2)\), cũng bị chặn bởi \(O(n)\). Vì vậy:

\[
\boxed{T_{\mathrm{build}}(n)=O(n)}
\]

Mặt khác, vòng lặp build-heap có \(\lfloor n/2\rfloor\) lượt cho các nút không phải lá; mỗi lượt phải kiểm tra ít nhất con trái và thực hiện phép so sánh tương ứng. Vì vậy có cận dưới \(\Omega(n)\). Kết hợp với cận trên, thời gian xây heap là \(\Theta(n)\). Điểm quan trọng là tổng số công việc bị chặn tuyến tính, không phải \(n\) lần chi phí tối đa \(O(\log n)\).

### Trực giác qua số nút ở mỗi chiều cao

| Chiều cao \(h\) | Số nút tối đa theo bậc | Chi phí mỗi nút | Tổng chi phí mức |
|---:|---:|---:|---:|
| 0 | khoảng \(n/2\) | \(O(1)\) | \(O(n)\) |
| 1 | khoảng \(n/4\) | \(O(2)\) | \(O(n)\) |
| 2 | khoảng \(n/8\) | \(O(3)\) | \(O(n)\) |
| 3 | khoảng \(n/16\) | \(O(4)\) | \(O(n)\) |
| \(h\) | khoảng \(n/2^{h+1}\) | \(O(h+1)\) | \(O(n(h+1)/2^{h+1})\) |

Có rất ít nút ở gần gốc, nơi **sift-down** có thể đi xa. Phần lớn nút nằm gần lá, nơi việc hiệu chỉnh rất ngắn.

## 5. Heapsort: xây heap rồi lấy phần tử

Để sắp xếp tăng dần, Heapsort dùng max-heap. Sau khi xây heap, phần tử lớn nhất ở gốc. Ta đổi nó với phần tử cuối vùng heap, thu nhỏ heap và khôi phục max-heap trên phần còn lại.

Mã giả hoàn chỉnh:

    function heapsort(A):
        n = length(A)
        build_max_heap(A)

        for end = n - 1 down to 1:
            swap(A[0], A[end])
            sift_down(A, 0, end)

        return A

Sau mỗi vòng:

- A[end] là phần tử lớn nhất trong heap trước đó.
- Đoạn từ end đến n-1 đã được sắp xếp tăng dần.
- Vùng heap còn lại là A[0..end-1].
- **Sift-down** khôi phục tính chất max-heap trong vùng chưa sắp xếp.

Khi end giảm đến 1, chỉ còn một phần tử trong heap; toàn bộ mảng đã được sắp xếp.

## 6. Ví dụ chạy Heapsort

Xét mảng:

\[
A=[4,10,3,5,1]
\]

### Bước 1: xây max-heap

Xử lý các nút cha từ chỉ số 1 về 0:

- Nút 1 có giá trị 10, lớn hơn hai con 5 và 1 nên không cần đổi.
- Nút 0 có giá trị 4, nhỏ hơn con trái 10 nên đổi chỗ.
- Sau đó, giá trị 4 ở chỉ số 1 nhỏ hơn con 5 nên tiếp tục đổi.

Kết quả:

\[
[10,5,3,4,1]
\]

Đây là max-heap hợp lệ.

### Bước 2: lấy phần tử lớn nhất

Mỗi dòng dưới đây biểu diễn mảng sau khi đổi gốc với phần tử cuối heap và **sift-down** trên vùng còn lại. Phần bên phải dấu | là hậu tố đã được sắp xếp.

| Lần lấy | Mảng sau hiệu chỉnh | Hậu tố đã sắp xếp |
|---:|---|---|
| Ban đầu | [10,5,3,4,1] | rỗng |
| 1 | [5,4,3,1 \| 10] | [10] |
| 2 | [4,1,3 \| 5,10] | [5,10] |
| 3 | [3,1 \| 4,5,10] | [4,5,10] |
| 4 | [1 \| 3,4,5,10] | [3,4,5,10] |

Kết quả cuối cùng:

\[
[1,3,4,5,10]
\]

Mỗi lần lấy đặt phần tử lớn nhất còn lại vào vị trí cuối cùng của vùng chưa sắp xếp. Vì vậy, hậu tố được mở rộng từ phải sang trái và luôn có thứ tự tăng dần.

## 7. Tổng chi phí của giai đoạn lấy phần tử

Sau khi xây heap, thuật toán thực hiện \(n-1\) lần lấy cực đại. Ở lần lấy khi heap có kích thước \(k\), thao tác **sift-down** có chi phí tối đa \(O(\log k)\).

Tổng chi phí giai đoạn này:

\[
\begin{aligned}
T_{\mathrm{extract}}(n)
&=O\left(\sum_{k=2}^{n}\log k\right)\\
&=O(\log(n!))\\
&=O(n\log n)
\end{aligned}
\]

Ta cũng có thể dùng cận đơn giản hơn: có \(n-1\) lần lấy, mỗi lần không vượt quá \(O(\log n)\), nên tổng không vượt \(O(n\log n)\).

Trong trường hợp xấu nhất, Heapsort là thuật toán sắp xếp dựa trên so sánh và cần \(\Omega(n\log n)\) phép so sánh theo cận dưới của bài toán sắp xếp. Kết hợp với cận trên vừa chứng minh:

\[
\boxed{T_{\mathrm{extract,worst}}(n)=\Theta(n\log n)}
\]

## 8. Cộng hai giai đoạn để có độ phức tạp Heapsort

Toàn bộ thuật toán gồm:

1. Xây max-heap: \(\Theta(n)\).
2. Lấy phần tử lớn nhất và hiệu chỉnh heap: worst-case \(\Theta(n\log n)\).

Tổng thời gian:

\[
\begin{aligned}
T_{\mathrm{heapsort}}(n)
&=\Theta(n)+\Theta(n\log n)\\
&=\Theta(n\log n)
\end{aligned}
\]

Số hạng \(n\log n\) chi phối khi \(n\) tăng. Tuy nhiên, việc tách hai giai đoạn vẫn quan trọng: nó cho thấy xây heap bottom-up là tuyến tính, và tổng chi phí lớn hơn chủ yếu đến từ nhiều lần lấy phần tử.

Không nên viết \(n\cdot O(\log n)\) cho toàn bộ Heapsort mà không phân biệt xây heap. Cách viết đó có thể cho cận trên đúng \(O(n\log n)\), nhưng che khuất lý do giai đoạn xây heap chỉ tốn \(O(n)\).

## 9. Bộ nhớ phụ và tính tại chỗ

Heapsort thao tác trực tiếp trên mảng đầu vào:

- Heap được lưu ngay trong vùng mảng.
- Việc đổi chỗ dùng một số biến tạm có kích thước hằng số.
- Biến heap_size, chỉ số nút và biến theo dõi cần \(O(1)\) bộ nhớ.

Trong mã giả ở bài này, **sift-down** được cài bằng vòng lặp nên không tạo stack đệ quy. Vì vậy:

\[
S_{\mathrm{aux}}(n)=O(1)
\]

Heapsort là thuật toán sắp xếp tại chỗ theo nghĩa sử dụng bộ nhớ phụ hằng số, không tính vùng nhớ của mảng đầu vào. Nếu cài **sift-down** bằng đệ quy, stack có thể dùng \(O(\log n)\) bộ nhớ do độ sâu cây; khi đó không gian phụ không còn là \(O(1)\) theo cách tính chặt.

## 10. Tính đúng đắn của Heapsort

Có thể chứng minh bằng bất biến vòng lặp cho vòng end:

**Bất biến:** trước mỗi lần lặp, đoạn A[end+1..n-1] đã được sắp xếp tăng dần và chứa đúng các phần tử lớn nhất đã lấy ra; đoạn A[0..end] là một max-heap chứa các phần tử còn lại.

### Khởi tạo

Sau build_max_heap, toàn bộ mảng là max-heap. Hậu tố đã sắp xếp rỗng, nên bất biến đúng.

### Duy trì

Gốc của max-heap là phần tử lớn nhất trong vùng A[0..end]. Đổi gốc với A[end] đặt phần tử lớn nhất còn lại vào đúng vị trí kế tiếp của hậu tố. Sau đó giảm phạm vi heap và gọi **sift-down**; thao tác này khôi phục max-heap trên A[0..end-1]. Hậu tố mới vẫn được sắp xếp và mọi phần tử trong đó không nhỏ hơn bất kỳ phần tử nào còn trong heap.

### Kết thúc

Khi vòng lặp kết thúc, heap còn tối đa một phần tử. Hậu tố đã chứa các phần tử theo thứ tự tăng dần, và phần còn lại không thể làm thay đổi thứ tự đó. Do đó toàn bộ mảng được sắp xếp tăng dần.

Tính đúng đắn của bước xây heap dựa trên thứ tự bottom-up: khi xử lý một nút, hai cây con đã là heap; **sift-down** biến cây có gốc tại nút đó thành heap. Sau khi xử lý đến gốc, toàn bộ mảng là max-heap.

## 11. Các đặc tính của Heapsort

| Đặc tính | Heapsort |
|---|---|
| Thời gian worst-case | \(\Theta(n\log n)\) |
| Cận trên cho mọi đầu vào | \(O(n\log n)\) |
| Xây heap bottom-up | \(\Theta(n)\) |
| Tổng giai đoạn lấy phần tử | Worst-case \(\Theta(n\log n)\) |
| Bộ nhớ phụ với sift-down lặp | \(O(1)\) |
| Sắp xếp tại chỗ | Có |
| Ổn định | Không, nói chung |
| Yêu cầu đầu vào đã sắp xếp | Không |

Heapsort không ổn định vì các lần đổi chỗ giữa gốc và cuối heap có thể đảo thứ tự tương đối của hai phần tử bằng khóa. Nếu cần sắp xếp ổn định, có thể bổ sung chỉ số ban đầu vào khóa so sánh hoặc chọn thuật toán ổn định khác, nhưng việc bổ sung chỉ số làm thay đổi cách biểu diễn khóa và có thể cần thêm bộ nhớ.

## 12. So sánh xây heap bottom-up với chèn từng phần tử

Có hai cách phổ biến để tạo heap từ \(n\) phần tử:

| Cách xây dựng | Công việc | Tổng thời gian |
|---|---|---:|
| Chèn lần lượt từng phần tử | Mỗi lần chèn có thể đi lên \(O(\log n)\) tầng | \(O(n\log n)\) |
| Bottom-up bằng sift-down | Nút gần lá tốn ít; số nút giảm theo chiều cao | \(O(n)\) |

Hai cách đều tạo heap hợp lệ, nhưng thứ tự xử lý khác nhau dẫn đến tổng chi phí khác nhau. Khi đã có toàn bộ mảng, bottom-up thường là lựa chọn hiệu quả hơn.

## 13. Phân biệt heapify một nút và build-heap toàn mảng

Tên gọi “heapify” đôi khi được dùng cho hai việc khác nhau:

- **Sift-down/heapify tại một nút:** khôi phục heap dưới một nút khi các cây con đã là heap; cận trên \(O(\log n)\).
- **Build-heap:** gọi thao tác hiệu chỉnh tại các nút không phải lá theo thứ tự bottom-up; tổng thời gian \(O(n)\).

Không nên lấy cận \(O(\log n)\) của một lần **sift-down** rồi nhân với \(n\) để kết luận build-heap phải tốn \(O(n\log n)\). Cách nhân đó bỏ qua chiều cao khác nhau của các nút.

## 14. Những lỗi thường gặp

**Cho rằng build-heap luôn là \(O(n\log n)\).** Đây là cận của cách chèn từng phần tử hoặc một cận thô; build bottom-up có tổng chi phí \(O(n)\).

**Cho rằng một lần sift-down luôn tốn \(\Theta(\log n)\).** Đó là cận trên. Nút có thể dừng sớm và nút gần lá có chiều cao nhỏ.

**Quên thu nhỏ heap sau khi đặt cực đại vào cuối.** Nếu sift-down vẫn xét phần tử đã được đưa vào hậu tố, heap sẽ bao gồm cả vùng đã sắp xếp và kết quả có thể sai.

**Dùng sai chỉ số con.** Với mảng bắt đầu từ 0, con trái là \(2i+1\), con phải là \(2i+2\). Công thức của mảng bắt đầu từ 1 khác đi.

**Dùng min-heap nhưng kỳ vọng kết quả tăng dần theo cùng quy trình.** Max-heap đặt cực đại về cuối để tạo thứ tự tăng dần; min-heap cần quy trình tương ứng khác.

**Khẳng định Heapsort ổn định.** Đổi chỗ các phần tử xa nhau có thể làm thay đổi thứ tự tương đối của phần tử bằng khóa.

**Khẳng định bộ nhớ phụ \(O(1)\) khi dùng phiên bản đệ quy.** Stack của đệ quy có thể cần \(O(\log n)\); phiên bản lặp mới giữ được \(O(1)\) phụ trợ.

**Chỉ nêu \(O(n\log n)\) mà không giải thích tổng chi phí.** Cần tách xây heap tuyến tính và các lần lấy phần tử để hiểu nguồn gốc độ phức tạp.

## 15. Quy trình phân tích tổng chi phí của Heapsort

Khi phân tích Heapsort, hãy thực hiện:

1. **Xác định biểu diễn heap:** chỉ số mảng, phạm vi heap và quan hệ cha-con.
2. **Phân tích sift-down:** mỗi lần đi xuống tối đa một tầng, nên chi phí bị chặn bởi chiều cao heap.
3. **Phân tích build-heap:** đếm số nút theo chiều cao và cộng chi phí hiệu chỉnh.
4. **Phân tích extract-max:** mỗi lần lấy giảm kích thước heap một đơn vị và có một lần sift-down.
5. **Cộng toàn bộ lần lấy:** dùng \(\sum_{k=2}^{n}O(\log k)=O(n\log n)\).
6. **Cộng hai giai đoạn:** \(O(n)+O(n\log n)=O(n\log n)\).
7. **Xác định cận chặt:** dùng cận dưới của sắp xếp dựa trên so sánh để kết luận worst-case \(\Theta(n\log n)\).
8. **Phân tích bộ nhớ:** phân biệt mảng đầu vào, bộ nhớ phụ hằng số và stack nếu cài đệ quy.
9. **Kiểm tra bất biến:** xác nhận heap prefix và sorted suffix sau mỗi lần lấy.

## 16. Bài tập tự kiểm tra

**Bài 1.** Trong max-heap lưu bằng mảng đánh chỉ số từ 0, con trái và con phải của nút \(i\) có chỉ số nào?

Đáp án: Con trái \(2i+1\), con phải \(2i+2\).

**Bài 2.** Vì sao sift-down tại một nút có thời gian \(O(\log n)\)?

Đáp án: Mỗi lần đổi chỗ, nút đi xuống một tầng; chiều cao heap không vượt \(O(\log n)\).

**Bài 3.** Vì sao xây heap bottom-up có thời gian \(O(n)\) dù một lần sift-down có thể tốn \(O(\log n)\)?

Đáp án: Phần lớn nút nằm gần lá và có chiều cao nhỏ. Tổng chi phí theo chiều cao là \(O(n\sum_{h\geq0}(h+1)/2^{h+1})=O(n)\).

**Bài 4.** Heapsort lấy phần tử lớn nhất bao nhiêu lần khi sắp xếp \(n\) phần tử?

Đáp án: \(n-1\) lần; phần tử cuối cùng tự nằm đúng vị trí khi heap còn một phần tử.

**Bài 5.** Tổng thời gian worst-case của giai đoạn lấy phần tử là bao nhiêu?

Đáp án:

\[
\sum_{k=2}^{n}O(\log k)=O(n\log n)
\]

Kết hợp cận dưới của sắp xếp dựa trên so sánh, worst-case của Heapsort là \(\Theta(n\log n)\).

**Bài 6.** Phiên bản Heapsort dùng sift-down lặp có bộ nhớ phụ bao nhiêu?

Đáp án: \(O(1)\), không tính mảng đầu vào.

## 17. Kết luận

Heapsort gồm hai giai đoạn có chi phí khác nhau. Xây heap bottom-up tốn \(\Theta(n)\), vì số nút có chiều cao lớn giảm theo cấp số nhân. Sau đó, thuật toán lấy cực đại \(n-1\) lần; mỗi lần khôi phục heap tốn tối đa \(O(\log n)\), nên tổng giai đoạn này có cận \(O(n\log n)\). Kết hợp với cận dưới của sắp xếp dựa trên so sánh, thời gian worst-case là \(\Theta(n\log n)\).

Với sift-down cài bằng vòng lặp, Heapsort sắp xếp tại chỗ và dùng \(O(1)\) bộ nhớ phụ. Khi phân tích, hãy phân biệt chi phí của một lần hiệu chỉnh với tổng chi phí xây heap, rồi cộng riêng giai đoạn lấy phần tử để tránh đánh giá sai nguồn gốc độ phức tạp.
