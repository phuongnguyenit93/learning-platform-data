# Chi phí thích nghi theo số nghịch thế hoặc các đoạn đã có thứ tự

Hai dãy có cùng \(n\) phần tử có thể khác nhau rất nhiều về mức độ gần với thứ tự đã sắp xếp. Một dãy gần như có thứ tự thường có thể được xử lý nhanh hơn dãy bị xáo trộn hoàn toàn. Phân tích chỉ theo \(n\) không thể hiện sự khác biệt này. Phân tích thích nghi bổ sung các tham số mô tả cấu trúc đầu vào, chẳng hạn số nghịch thế \(I\) hoặc số đoạn liên tiếp đã có thứ tự \(r\).

Insertion sort có thời gian \(O(n+I)\): mỗi nghịch thế tương ứng với một lần dịch phần tử trong quá trình chèn. Natural mergesort phát hiện các đoạn không giảm có sẵn rồi trộn chúng, đạt \(O(n(1+\log r))\) với \(r\) là số đoạn như vậy. Hai cận đo hai dạng mất trật tự khác nhau. Số nghịch thế phản ánh mức độ đảo thứ tự giữa các cặp phần tử; số đoạn phản ánh cấu trúc các vùng liên tiếp đã có thứ tự.

Bài học thuộc chương **Tham số và dữ liệu** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất, đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Định nghĩa số nghịch thế \(I\) và số đoạn không giảm \(r\).
- Phân tích insertion sort theo số nghịch thế thay vì chỉ theo \(n\).
- Phân tích natural mergesort theo số đoạn có thứ tự.
- Chọn thuật toán dựa trên dạng mất trật tự của dữ liệu.
- Phân biệt cận thích nghi với cận xấu nhất theo kích thước đầu vào.
- Đánh giá chi phí so sánh, dịch chuyển, bộ nhớ và đọc dữ liệu.
- Thiết kế thí nghiệm để kiểm tra mối quan hệ giữa \(n\), \(I\), \(r\) và thời gian chạy.

## 1. Vì sao chỉ dùng n có thể chưa đủ?

Ký hiệu \(n\) là số phần tử của dãy. Cận \(O(n^2)\) cho insertion sort mô tả trường hợp xấu nhất, nhưng không nói rằng mọi dãy đều cần thời gian bậc hai.

Xét hai dãy có cùng 8 phần tử:

\[
A=[1,2,3,4,5,6,7,8]
\]

\[
B=[8,7,6,5,4,3,2,1]
\]

Dãy \(A\) đã có thứ tự. Insertion sort chỉ cần quét qua dãy và xác nhận từng phần tử không nhỏ hơn phần tử đứng trước. Dãy \(B\) có nhiều cặp đảo thứ tự, nên insertion sort phải dịch nhiều phần tử.

Cùng \(n=8\), nhưng công việc thực tế rất khác. Ta cần một tham số bổ sung để mô tả mức độ mất trật tự.

Hai tham số hữu ích:

- \(I\): số nghịch thế của dãy.
- \(r\): số đoạn con liên tiếp cực đại đã có thứ tự không giảm.

Một thuật toán thích nghi có cận thời gian phụ thuộc vào các tham số này được gọi là adaptive algorithm. Cận thích nghi cho biết thuật toán tận dụng được cấu trúc sẵn có trong đầu vào đến mức nào.

## 2. Số nghịch thế

Với dãy \(A=(a_1,\ldots,a_n)\), một cặp chỉ số \((i,j)\) là nghịch thế nếu:

\[
1\leq i<j\leq n
\quad\text{và}\quad
a_i>a_j
\]

Số nghịch thế:

\[
\boxed{
I(A)=
|\{(i,j):i<j,\ a_i>a_j\}|
}
\]

Nếu các khóa phân biệt:

- Dãy tăng dần có \(I=0\).
- Dãy chỉ có một cặp đứng sai thứ tự có \(I=1\).
- Dãy giảm dần có \(I=n(n-1)/2\), là số nghịch thế lớn nhất.

Khi có khóa trùng nhau, cặp bằng nhau không được tính là nghịch thế. Định nghĩa dùng điều kiện nghiêm ngặt \(a_i>a_j\).

### 2.1. Ví dụ tính số nghịch thế

Cho:

\[
A=[2,4,1,3]
\]

Các nghịch thế là:

- \((2,1)\): giá trị 2 đứng trước 1.
- \((4,1)\): giá trị 4 đứng trước 1.
- \((4,3)\): giá trị 4 đứng trước 3.

Do đó:

\[
I(A)=3
\]

Nếu sắp xếp tăng dần, ba cặp này phải đổi quan hệ thứ tự. Số nghịch thế vì thế đo một dạng khoảng cách của dãy đến thứ tự tăng dần.

## 3. Số đoạn liên tiếp không giảm

Một đoạn liên tiếp không giảm là một đoạn:

\[
A[l..r]
\]

thỏa:

\[
a_l\leq a_{l+1}\leq\cdots\leq a_r
\]

Ta chia dãy thành các đoạn không giảm cực đại, nghĩa là không thể mở rộng đoạn sang trái hoặc phải mà vẫn giữ thứ tự không giảm. Gọi \(r\) là số đoạn như vậy.

Một cách xác định \(r\) đơn giản: bắt đầu một đoạn mới tại mọi vị trí \(i\) mà:

\[
a_i>a_{i+1}
\]

Vì vậy:

\[
\boxed{
r=1+|\{i:1\leq i<n,\ a_i>a_{i+1}\}|
}
\]

Với \(n\geq1\), ta có \(1\leq r\leq n\).

### 3.1. Ví dụ

Cho:

\[
A=[1,3,5,\ 2,4,\ 0,7,9]
\]

Các đoạn không giảm cực đại là:

- \([1,3,5]\)
- \([2,4]\)
- \([0,7,9]\)

Do đó \(r=3\).

Nếu toàn bộ dãy đã tăng dần, \(r=1\). Nếu dãy giảm nghiêm ngặt, mỗi phần tử tạo thành một đoạn riêng và \(r=n\).

## 4. Quan hệ giữa I và r

Mỗi điểm bắt đầu đoạn mới tương ứng với một cặp phần tử kề nhau bị giảm:

\[
a_i>a_{i+1}
\]

Cặp \((i,i+1)\) này là một nghịch thế. Các điểm giảm nằm ở các vị trí khác nhau nên tạo ra các nghịch thế khác nhau.

Do đó:

\[
\boxed{r-1\leq I}
\]

Hệ quả:

- Nếu \(I=0\), thì \(r=1\): dãy đã không giảm.
- Nếu \(I\) nhỏ, số đoạn không giảm cũng nhỏ.
- Nếu \(r\) nhỏ, \(I\) vẫn có thể rất lớn.

Ví dụ:

\[
A=[5,6,7,8,\ 1,2,3,4]
\]

Có hai đoạn không giảm nên \(r=2\). Tuy nhiên, mỗi trong bốn phần tử đầu lớn hơn mỗi phần tử trong bốn phần tử sau, tạo \(4\cdot4=16\) nghịch thế. Vì vậy \(I=16\).

Ngược lại:

\[
B=[2,1,4,3,6,5]
\]

có ba nghịch thế, mỗi nghịch thế nằm giữa hai phần tử kề nhau, và có bốn đoạn không giảm:

\[
[2],\ [1,4],\ [3,6],\ [5]
\]

Ở đây \(I=3\), \(r=4\). Dãy có ít nghịch thế nhưng số đoạn không giảm lớn hơn.

Hai tham số có liên hệ nhưng không thể thay thế hoàn toàn cho nhau.

## 5. Insertion sort thích nghi theo số nghịch thế

Insertion sort duy trì một tiền tố đã được sắp xếp. Mỗi phần tử tiếp theo được chèn vào vị trí đúng trong tiền tố đó.

Mã giả:

~~~text
INSERTION-SORT(A, n):
    for i = 1 to n - 1:
        key = A[i]
        j = i - 1

        while j >= 0 and A[j] > key:
            A[j + 1] = A[j]
            j = j - 1

        A[j + 1] = key
~~~

Điều kiện so sánh nghiêm ngặt \(A[j]>key\) giữ thứ tự ổn định đối với các khóa bằng nhau: phần tử bằng khóa đang chèn không bị đẩy qua phần tử bằng nó đã xuất hiện trước.

## 6. Vì sao số lần dịch bằng I?

Xét lần chèn phần tử \(A[i]\) vào tiền tố đã sắp xếp \(A[0..i-1]\).

Vòng lặp dịch sang phải mọi phần tử trước đó có khóa lớn hơn key. Mỗi phần tử được dịch chính là một chỉ số \(j<i\) thỏa:

\[
A[j]>A[i]
\]

Đó là một nghịch thế có phần tử bên phải ở vị trí \(i\).

Mỗi nghịch thế \((j,i)\) được xử lý đúng một lần, tại lần chèn \(A[i]\). Không có lần chèn nào khác xử lý lại cặp đó. Vì vậy, tổng số lần dịch phần tử là chính xác:

\[
\boxed{\text{shifts}=I}
\]

Kết quả này giả định insertion sort dùng phép dịch từng phần tử như mã giả và không tính thao tác ghi phần tử khóa vào vị trí cuối là một lần dịch nghịch thế.

## 7. Cận thời gian O(n+I) của insertion sort

Mỗi vòng ngoài xử lý một phần tử, nên có \(n-1\) lần chèn. Mỗi lần chèn:

- Đọc và lưu key tốn \(O(1)\).
- Mỗi lần dịch ứng với một nghịch thế.
- Kiểm tra điều kiện dừng của vòng while thêm tối đa một số hằng phép so sánh ngoài số lần dịch.
- Ghi key về vị trí đúng tốn \(O(1)\).

Tổng số lần dịch là \(I\), tổng số lần chèn là \(n-1\). Do đó:

\[
\boxed{T_{\text{insertion}}(n,I)=O(n+I)}
\]

Với cài đặt chuẩn, số phép so sánh cũng bị chặn bởi \(O(n+I)\). Bộ nhớ phụ là \(O(1)\).

### 7.1. Các trường hợp đặc biệt

**Dãy đã tăng dần:** \(I=0\). Mỗi lần chèn chỉ cần một phép kiểm tra rồi dừng:

\[
T(n,0)=\Theta(n)
\]

**Dãy gần tăng dần:** nếu \(I=O(n)\), thời gian:

\[
T(n,I)=O(n)
\]

**Dãy giảm dần nghiêm ngặt:** \(I=n(n-1)/2\), nên:

\[
T(n,I)=O(n^2)
\]

Đây là cận thích nghi bao quát cả đầu vào thuận lợi lẫn trường hợp xấu nhất.

## 8. Cận dưới liên quan đến số nghịch thế

Với thuật toán sắp xếp dựa trên đổi chỗ hai phần tử kề nhau, một lần đổi chỗ kề nhau của hai phần tử khác nhau làm số nghịch thế thay đổi đúng một đơn vị. Muốn biến dãy có \(I\) nghịch thế thành dãy tăng dần, cần ít nhất \(I\) lần đổi chỗ kề nhau.

Insertion sort thực hiện đúng \(I\) lần dịch phần tử qua các phần tử lớn hơn. Vì vậy, số lần dịch là tối ưu trong nhóm thuật toán sắp xếp bằng đổi chỗ kề nhau.

Không được mở rộng kết luận này thành cận dưới \(I\) phép so sánh cho mọi thuật toán sắp xếp. Một thuật toán dùng phép so sánh và di chuyển không kề nhau có thể loại bỏ nhiều nghịch thế trong một thao tác. \(I\) mô tả mức độ mất trật tự và cho cận chặt đối với số lần đổi chỗ kề nhau, không phải một cận dưới phổ quát cho mọi mô hình sắp xếp.

## 9. Natural mergesort thích nghi theo số đoạn r

Natural mergesort khai thác các đoạn liên tiếp đã có thứ tự. Thay vì chia mảng thành các đoạn có kích thước cố định ngay từ đầu, thuật toán quét để phát hiện các đoạn không giảm cực đại rồi trộn chúng.

Các bước:

1. Quét dãy từ trái sang phải để xác định \(r\) đoạn không giảm.
2. Trộn các đoạn kề nhau thành các đoạn lớn hơn.
3. Tiếp tục trộn theo từng tầng cho đến khi chỉ còn một đoạn.

Nếu \(r=1\), dãy đã không giảm và thuật toán có thể dừng sau một lượt quét.

### 9.1. Phát hiện các đoạn

Mã giả:

~~~text
DETECT-RUNS(A, n):
    runs = empty list
    start = 0

    for i = 0 to n - 2:
        if A[i] > A[i + 1]:
            append A[start .. i] to runs
            start = i + 1

    if n > 0:
        append A[start .. n - 1] to runs

    return runs
~~~

Mỗi phần tử được đọc qua một số hằng lần. Vì vậy:

\[
T_{\text{detect}}(n)=O(n)
\]

Phép quét cũng có thể đếm \(r\) mà chưa cần tạo bản sao các đoạn.

## 10. Trộn hai đoạn đã có thứ tự

Giả sử có hai đoạn đã sắp xếp:

\[
L=(l_1,\ldots,l_p),\qquad
R=(r_1,\ldots,r_q)
\]

Ta dùng hai chỉ số để so sánh phần tử đầu tiên chưa lấy của mỗi đoạn, đưa phần tử nhỏ hơn vào đầu ra, rồi tăng chỉ số tương ứng. Khi một đoạn hết phần tử, sao chép phần còn lại của đoạn kia.

Mã giả:

~~~text
MERGE(L, R):
    i = 0
    j = 0
    output = empty array

    while i < length(L) and j < length(R):
        if L[i] <= R[j]:
            append L[i] to output
            i = i + 1
        else:
            append R[j] to output
            j = j + 1

    append remaining elements of L to output
    append remaining elements of R to output
    return output
~~~

Phép trộn bảo toàn thứ tự vì mỗi lần lấy phần tử nhỏ nhất trong hai phần tử đầu chưa xử lý. Mỗi phần tử được đưa vào đầu ra đúng một lần, nên thời gian trộn hai đoạn tổng cộng \(p+q\) là:

\[
T_{\text{merge}}(p,q)=O(p+q)
\]

Với cách dùng bộ đệm phụ, bộ nhớ tạm cũng là \(O(p+q)\).

## 11. Cận O(n log r) của natural mergesort

Sau khi phát hiện \(r\) đoạn ban đầu, ta trộn từng cặp đoạn kề nhau. Mỗi tầng làm số đoạn giảm xấp xỉ một nửa:

\[
r,\quad
\left\lceil\frac r2\right\rceil,\quad
\left\lceil\frac r4\right\rceil,\quad\ldots,\quad1
\]

Số tầng trộn không vượt:

\[
\lceil\log_2 r\rceil
\]

Ở mỗi tầng, các đoạn được trộn không chồng lặp phần tử. Tổng độ dài của tất cả đoạn tại một tầng không vượt \(n\), nên tổng chi phí trộn mỗi tầng là \(O(n)\).

Do đó:

\[
T_{\text{merge-levels}}=O(n\log r)
\]

Kết hợp chi phí phát hiện đoạn:

\[
\boxed{
T_{\text{natural-merge}}(n,r)
=O(n(1+\log r))
}
\]

Viết \(1+\log r\) giúp công thức vẫn thể hiện đúng chi phí quét tuyến tính khi \(r=1\). Với \(r\geq2\), cận thường được viết gọn là \(O(n\log r)\).

Với chiến lược trộn chuẩn dùng bộ đệm, bộ nhớ phụ là \(O(n)\). Có thể giảm bộ nhớ bằng kỹ thuật trộn tại chỗ phức tạp hơn, nhưng chi phí và tính ổn định cần được phân tích riêng.

## 12. Ví dụ natural mergesort với ba đoạn

Cho:

\[
A=[1,3,5,\ 2,4,\ 0,7,9]
\]

Phát hiện ba đoạn:

\[
R_1=[1,3,5],\quad
R_2=[2,4],\quad
R_3=[0,7,9]
\]

Ở tầng đầu:

- Trộn \(R_1\) và \(R_2\) thành \([1,2,3,4,5]\).
- Chuyển \(R_3\) sang tầng kế tiếp vì chưa có cặp thứ tư.

Ở tầng tiếp:

- Trộn \([1,2,3,4,5]\) với \([0,7,9]\).
- Kết quả là \([0,1,2,3,4,5,7,9]\).

Chỉ có \(\lceil\log_2 3\rceil=2\) tầng trộn. Mỗi tầng xử lý tổng cộng không quá \(n=8\) phần tử.

## 13. Hai tham số phản ánh hai cấu trúc khác nhau

Insertion sort và natural mergesort đều thích nghi, nhưng chúng khai thác cấu trúc khác nhau:

| Thuật toán | Tham số chính | Cận thời gian | Cấu trúc được tận dụng |
|---|---|---|---|
| Insertion sort | Số nghịch thế \(I\) | \(O(n+I)\) | Số cặp phần tử đảo thứ tự |
| Natural mergesort | Số đoạn không giảm \(r\) | \(O(n(1+\log r))\) | Các vùng liên tiếp đã có thứ tự |

Nếu \(I\) nhỏ, insertion sort thường có lợi vì số lần dịch ít. Nếu \(r\) nhỏ nhưng các đoạn nằm ở những miền giá trị xa nhau và tạo nhiều nghịch thế giữa các đoạn, natural mergesort có thể hiệu quả hơn.

Ví dụ:

\[
A=[100,101,\ldots,199,\ 0,1,\ldots,99]
\]

Dãy có hai đoạn không giảm, nên \(r=2\), nhưng có \(100\cdot100=10\,000\) nghịch thế giữa hai đoạn. Insertion sort cần thời gian tỷ lệ với \(n+I\), trong khi natural mergesort chỉ cần một số tầng trộn tỷ lệ với \(\log r\).

Ngược lại, nếu chỉ có vài nghịch thế rải rác, insertion sort có thể xử lý trong thời gian gần tuyến tính.

## 14. Cận thích nghi không đồng nghĩa cận xấu nhất

Vì:

\[
0\leq I\leq\frac{n(n-1)}2
\]

nên cận insertion sort:

\[
O(n+I)
\]

trở thành \(O(n^2)\) khi xét trường hợp xấu nhất.

Tương tự:

\[
1\leq r\leq n
\]

nên cận natural mergesort:

\[
O(n(1+\log r))
\]

trở thành \(O(n\log n)\) trong trường hợp xấu nhất.

Khi \(I=0\) hoặc \(r=1\), thuật toán vẫn cần \(\Omega(n)\) thời gian nếu phải đọc toàn bộ dãy tùy ý. Vì vậy, cận tuyến tính là phù hợp và không thể kỳ vọng thời gian hằng số chỉ vì dữ liệu đã có thứ tự.

## 15. Chọn thuật toán theo dữ liệu

Một chiến lược thực tế có thể chọn thuật toán theo kích thước và cấu trúc đầu vào:

- Với mảng nhỏ, insertion sort có hằng số thấp và ít bộ nhớ phụ.
- Với mảng gần tăng dần, insertion sort có cận tốt theo \(I\).
- Với dữ liệu gồm một số ít đoạn đã có thứ tự, natural mergesort khai thác \(r\).
- Với dữ liệu tổng quát, một thuật toán sắp xếp \(O(n\log n)\) có bảo đảm trường hợp xấu nhất có thể phù hợp hơn.

Không nên chọn thuật toán chỉ dựa trên một mẫu dữ liệu. Nếu \(I\) và \(r\) chưa biết, có thể ước lượng chúng bằng một lượt quét tuyến tính, nhưng chi phí quét phải được cộng vào tổng thời gian. Việc đo cấu trúc trước có thể có lợi nếu nó giúp chọn thuật toán tiết kiệm nhiều công việc hơn phần chi phí đo.

## 16. Kết hợp các chiến lược thích nghi

Một hệ thống sắp xếp có thể dùng nhiều chiến lược:

1. Quét để phát hiện các đoạn có thứ tự.
2. Với các đoạn rất nhỏ, dùng insertion sort để hoàn thiện hoặc mở rộng đoạn.
3. Trộn các đoạn theo lịch cân bằng hoặc theo kích thước.
4. Chọn ngưỡng chuyển đổi dựa trên chi phí thực tế của so sánh và di chuyển.

Đây là ý tưởng xuất hiện trong các thuật toán sắp xếp thực tế như Timsort: nhận diện run, khai thác các đoạn đã có thứ tự, dùng insertion sort nhị phân hoặc biến thể cho đoạn nhỏ, rồi trộn các run theo quy tắc nhằm kiểm soát độ sâu và chi phí.

Một triển khai cụ thể có thể dùng định nghĩa run khác, chẳng hạn phát hiện cả run tăng và run giảm. Nếu đảo run giảm, cần chú ý tính ổn định: đảo một đoạn không tăng có phần tử bằng nhau có thể làm thay đổi thứ tự tương đối của chúng. Một cách xử lý an toàn là chỉ đảo run giảm nghiêm ngặt hoặc dùng quy tắc phù hợp với đặc tả ổn định.

Không nên gán trực tiếp mọi bảo đảm của Timsort cho natural mergesort đơn giản trong bài này. Cận \(O(n(1+\log r))\) ở đây được chứng minh cho số run không giảm và lịch trộn cân bằng đã mô tả.

## 17. Chi phí bộ nhớ và di chuyển dữ liệu

Hai thuật toán có thể có thời gian so sánh gần nhau nhưng khác nhau về bộ nhớ:

| Thành phần | Insertion sort | Natural mergesort |
|---|---|---|
| Bộ nhớ phụ | \(O(1)\) | Thường \(O(n)\) với bộ đệm trộn |
| Di chuyển phần tử | Có thể \(I\) lần dịch | Mỗi tầng trộn xử lý tổng \(O(n)\) phần tử |
| Tính ổn định | Có nếu chỉ dịch khi \(>\) | Có nếu khi bằng nhau ưu tiên phần tử từ đoạn trái |
| Cận thích nghi | Theo \(I\) | Theo \(r\) |

Nếu phần tử là bản ghi lớn, chi phí di chuyển có thể đáng kể. Có thể sắp xếp mảng chỉ số hoặc tham chiếu thay vì di chuyển toàn bộ bản ghi, nhưng khi đó cần tính thêm bộ nhớ chỉ số và chi phí truy cập gián tiếp.

Trong mô hình I/O, natural mergesort có thể cần đọc và ghi toàn bộ dãy ở mỗi tầng trộn. Nếu dữ liệu lớn hơn bộ nhớ, số lượt quét và số block I/O có thể chi phối thời gian. Cận theo số phép so sánh chưa mô tả đầy đủ chi phí này.

## 18. Đo I và r trong thực nghiệm

Để đánh giá thuật toán thích nghi, nên đo cả cấu trúc đầu vào lẫn thời gian:

- \(n\): số phần tử.
- \(I\): số nghịch thế.
- \(r\): số đoạn không giảm cực đại.
- Số phép so sánh.
- Số lần dịch hoặc di chuyển phần tử.
- Bộ nhớ phụ và số byte cấp phát.
- Thời gian chạy và độ biến thiên giữa các lần đo.

Đếm \(r\) cần một lượt quét \(O(n)\). Đếm chính xác \(I\) theo cách so sánh mọi cặp tốn \(O(n^2)\), có thể làm sai lệch benchmark nếu chỉ dùng để đo. Có thể dùng cấu trúc Fenwick tree hoặc cây thứ tự thống kê để đếm nghịch thế trong \(O(n\log n)\), nhưng chi phí đó vẫn phải tách khỏi thời gian thuật toán được đo.

Nên tạo nhiều nhóm dữ liệu:

1. Dãy đã tăng dần: \(I=0,r=1\).
2. Dãy gần tăng dần với một số ít phép đổi chỗ cục bộ.
3. Dãy gồm ít đoạn tăng nhưng các miền giá trị đảo thứ tự mạnh.
4. Dãy ngẫu nhiên.
5. Dãy giảm dần.
6. Dãy có nhiều khóa trùng nhau.

Những nhóm này giúp kiểm tra thuật toán phản ứng với \(I\) và \(r\) như thế nào, thay vì chỉ so sánh trên dữ liệu ngẫu nhiên.

## 19. Quy trình phân tích một thuật toán thích nghi

Khi phân tích một thuật toán có chi phí phụ thuộc cấu trúc đầu vào:

1. Giữ \(n\) làm kích thước cơ bản.
2. Định nghĩa rõ tham số thích nghi, chẳng hạn \(I\) hoặc \(r\).
3. Xác định tham số có thể đạt giá trị nhỏ nhất và lớn nhất nào.
4. Viết chi phí từng thao tác theo tham số đó.
5. Đếm tổng số lần thao tác đặc biệt xảy ra.
6. Cộng chi phí quét hoặc tiền xử lý cần để nhận diện cấu trúc.
7. Kiểm tra cận khi đầu vào đã có thứ tự và khi đầu vào xấu nhất.
8. Xác định bộ nhớ, số lần di chuyển và I/O.
9. So sánh với thuật toán khác khai thác một tham số khác.
10. Đo thực nghiệm trên workload có \(I,r\) được kiểm soát.

Một cận thích nghi có ý nghĩa khi tham số được định nghĩa độc lập với cách cài đặt và phản ánh thuộc tính của đầu vào, không chỉ là số lần vòng lặp chạy trong chính thuật toán.

## 20. Những lỗi thường gặp

- **Nhầm nghịch thế với điểm giảm kề nhau.** \(I\) đếm mọi cặp đảo thứ tự; \(r-1\) chỉ đếm các cặp kề nhau giảm.
- **Cho rằng \(I\) nhỏ khi và chỉ khi \(r\) nhỏ.** Chỉ có \(r-1\leq I\); ít run không buộc số nghịch thế nhỏ.
- **Bỏ qua chi phí quét ban đầu.** Thuật toán cần đọc dãy để xác định run hoặc kiểm tra thứ tự.
- **Nói insertion sort chỉ tốn \(O(I)\).** Khi \(I=0\), vẫn cần \(O(n)\) để đọc và xác nhận dãy.
- **Viết natural mergesort là \(O(n\log r)\) mà không xử lý \(r=1\).** Cần tính cả lượt phát hiện run, nên viết \(O(n(1+\log r))\) hoặc tách trường hợp.
- **Dùng lịch trộn không cân bằng nhưng vẫn khẳng định \(\log r\) tầng.** Cận cần một lịch trộn có độ sâu được kiểm soát.
- **Đồng nhất số phép so sánh với số lần di chuyển.** Hai đại lượng có thể khác nhau và có chi phí phần cứng khác nhau.
- **Đếm nghịch thế bằng thuật toán bậc hai trong benchmark rồi quên cộng chi phí.** Công cụ đo có thể đắt hơn thuật toán đang khảo sát.
- **Bỏ qua khóa trùng và tính ổn định.** Điều kiện so sánh và cách đảo run có thể làm thay đổi thứ tự các phần tử bằng nhau.
- **Cho rằng mọi biến thể Timsort có đúng cận của thuật toán đơn giản ở đây.** Phải dùng đúng định nghĩa run và quy tắc trộn của từng triển khai.

## 21. Bài tập tự luyện

**Bài 1.** Tính số nghịch thế của dãy \(A=[3,1,2,5,4]\).

**Gợi ý đáp án:** Các nghịch thế là \((3,1)\), \((3,2)\), \((5,4)\). Do đó \(I=3\).

**Bài 2.** Dãy \(A=[2,4,6,1,3,5]\) có bao nhiêu đoạn không giảm cực đại? Có bao nhiêu nghịch thế?

**Gợi ý đáp án:** Hai đoạn là \([2,4,6]\) và \([1,3,5]\), nên \(r=2\). Mỗi phần tử trong đoạn đầu lớn hơn mỗi phần tử trong đoạn sau, nên \(I=3\cdot3=9\). Ví dụ này cho thấy ít run không đồng nghĩa ít nghịch thế.

**Bài 3.** Insertion sort dịch chính xác bao nhiêu phần tử khi sắp xếp một dãy có \(I=25\) nghịch thế, theo cài đặt dịch từng phần tử?

**Gợi ý đáp án:** Mỗi nghịch thế được xử lý đúng một lần khi phần tử bên phải được chèn vào tiền tố đã sắp xếp. Tổng số lần dịch là 25; thời gian tổng thể có cận \(O(n+25)\).

**Bài 4.** Một dãy có \(n=1.024\) phần tử và \(r=8\) đoạn không giảm. Natural mergesort cần tối đa bao nhiêu tầng trộn theo lịch ghép cặp cân bằng? Cận thời gian là gì?

**Gợi ý đáp án:** Số tầng là \(\lceil\log_2 8\rceil=3\). Mỗi tầng tốn \(O(n)\), cộng lượt phát hiện run, nên tổng là \(O(n(1+\log_2 r))=O(n)\) với \(r=8\) cố định.

## Kết luận

Số nghịch thế \(I\) và số đoạn không giảm \(r\) mô tả hai dạng cấu trúc khác nhau của đầu vào. Insertion sort tận dụng số nghịch thế vì mỗi nghịch thế tạo đúng một lần dịch, đạt \(O(n+I)\). Natural mergesort tận dụng các đoạn có thứ tự sẵn, phát hiện chúng trong \(O(n)\) rồi trộn qua \(O(\log r)\) tầng, đạt \(O(n(1+\log r))\). Quan hệ \(r-1\leq I\) cho thấy hai tham số có liên hệ nhưng không tương đương. Khi chọn hoặc đánh giá thuật toán, cần xác định dạng mất trật tự của dữ liệu, cộng chi phí phát hiện cấu trúc và tính cả so sánh, di chuyển, bộ nhớ lẫn I/O.
