# Tìm kiếm tuyến tính và phân bố vị trí cần tìm

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng xem xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Tìm kiếm và sắp xếp**. Tìm kiếm tuyến tính là cách tìm một giá trị bằng cách kiểm tra lần lượt các phần tử từ đầu dãy đến khi gặp phần tử cần tìm hoặc hết dãy. Cách làm rất đơn giản, không yêu cầu dữ liệu đã sắp xếp và thường chỉ cần bộ nhớ phụ hằng số.

Tuy nhiên, thời gian thực tế không chỉ phụ thuộc vào số phần tử n. Nó còn phụ thuộc vào **vị trí xuất hiện đầu tiên của phần tử cần tìm** và xác suất mỗi vị trí được truy vấn. Nếu phần tử thường nằm gần đầu dãy, số phép so sánh kỳ vọng có thể nhỏ; nếu vị trí phân bố đều, số phép so sánh trung bình tăng tuyến tính theo n; nếu phần tử thường vắng mặt hoặc nằm gần cuối, thuật toán thường phải quét gần hết dãy.

Vì vậy, khi phân tích tìm kiếm tuyến tính, cần tách ba câu hỏi: chi phí theo một vị trí cụ thể, chi phí xấu nhất và chi phí kỳ vọng theo một mô hình phân bố được nêu rõ.

## 1. Mô hình bài toán và thuật toán

Cho một dãy chưa được sắp xếp:

\[
A[0],A[1],\ldots,A[n-1]
\]

và một giá trị cần tìm x. Ta muốn trả về chỉ số xuất hiện đầu tiên của x; nếu x không xuất hiện, trả về -1.

Mã giả:

~~~text
LINEAR-SEARCH(A, n, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return -1
~~~

Thuật toán kiểm tra từng phần tử theo thứ tự từ trái sang phải. Khi phép so sánh thành công, nó dừng ngay. Nếu không có phần tử nào khớp, vòng lặp đi hết n phần tử.

### 1.1. Bất biến và tính đúng đắn

Ở đầu mỗi lượt với chỉ số i, ta có bất biến:

**Mọi vị trí từ 0 đến i−1 đều không chứa x.**

- Trước lượt đầu tiên, đoạn đã kiểm tra là rỗng nên bất biến đúng.
- Nếu A[i] khác x, sau lượt này mọi vị trí từ 0 đến i đều không chứa x; bất biến được duy trì cho lượt tiếp theo.
- Nếu A[i] bằng x, do mọi vị trí trước i đã được kiểm tra và không bằng x, i chính là vị trí xuất hiện đầu tiên của x. Trả về i là đúng.
- Nếu vòng lặp kết thúc, mọi vị trí trong dãy đều đã được kiểm tra và không bằng x; trả về -1 là đúng.

Vì vậy, thuật toán trả về chỉ số xuất hiện đầu tiên nếu có, và trả về -1 nếu không có.

### 1.2. Số phép so sánh là thước đo chính

Trong mô hình cơ bản, mỗi lần kiểm tra A[i] == x được tính là một phép so sánh có chi phí O(1). Số phép so sánh phụ thuộc kết quả tìm kiếm:

- Nếu x ở vị trí đầu tiên, chỉ cần 1 phép so sánh.
- Nếu x ở vị trí k theo cách đánh số từ 1, cần k phép so sánh.
- Nếu x không có trong dãy, cần n phép so sánh.

Phân tích theo phép so sánh giúp ta tách hành vi thuật toán khỏi chi phí phụ của ngôn ngữ, cấp phát hoặc hệ thống. Nếu phép so sánh đối tượng có chi phí lớn, cần nhân số phép so sánh với chi phí thực tế của nó.

## 2. Chi phí theo vị trí xuất hiện

Dùng chỉ số từ 1 đến n để diễn đạt vị trí dễ hơn. Gọi K là vị trí xuất hiện đầu tiên của x.

Nếu x xuất hiện ở vị trí K, thuật toán thực hiện đúng K phép so sánh:

\[
C(n\mid K=k)=k,\qquad 1\leq k\leq n
\]

Nếu x không xuất hiện, đặt \(K=\bot\), khi đó:

\[
C(n\mid K=\bot)=n
\]

Đây là công thức chi phí chính xác theo vị trí, với giả định mỗi phép so sánh có chi phí bằng nhau.

### 2.1. Trường hợp tốt nhất

Trường hợp tốt nhất xảy ra khi phần tử cần tìm ở vị trí đầu tiên:

\[
C_{\mathrm{best}}(n)=1=\Theta(1)
\]

Nếu n có thể bằng 0, dãy rỗng cần 0 phép so sánh. Với n ít nhất bằng 1, cận tốt nhất là một phép so sánh.

### 2.2. Trường hợp xấu nhất

Trường hợp xấu nhất xảy ra khi x nằm ở vị trí cuối cùng hoặc không xuất hiện:

\[
C_{\mathrm{worst}}(n)=n=\Theta(n)
\]

Không có cách nào biết chắc x không nằm ở một vị trí chưa kiểm tra nếu không có thêm thông tin về dãy. Với một dãy chưa sắp xếp và chỉ có phép truy cập/so sánh thông thường, thuật toán phải có khả năng kiểm tra đến phần tử cuối.

### 2.3. Trường hợp trung bình không có một giá trị cố định nếu chưa nêu phân bố

Không thể kết luận số phép so sánh trung bình chỉ từ n. Ta phải biết hoặc giả định xác suất x xuất hiện ở từng vị trí và xác suất x vắng mặt.

Ví dụ, nếu x luôn có mặt và mỗi vị trí có xác suất như nhau, số phép so sánh kỳ vọng là \((n+1)/2\). Nhưng nếu x luôn xuất hiện ở đầu dãy, kỳ vọng chỉ là 1. Nếu x thường vắng mặt, kỳ vọng có thể gần n.

Vì thế, “trường hợp trung bình” luôn cần một mô hình phân bố hoặc một tập đầu vào có quy tắc chọn rõ ràng.

## 3. Mô hình xác suất cho vị trí cần tìm

Giả sử ta có một truy vấn ngẫu nhiên. Đặt:

- \(p_k\) là xác suất vị trí xuất hiện đầu tiên của x là k, với \(1\leq k\leq n\).
- \(p_{\bot}\) là xác suất x không xuất hiện trong dãy.

Các xác suất thỏa:

\[
\sum_{k=1}^{n}p_k+p_{\bot}=1
\]

Số phép so sánh kỳ vọng là:

\[
\boxed{
\mathbb E[C]
=\sum_{k=1}^{n}k\,p_k+n\,p_{\bot}
}
\]

Đây là công thức tổng quát cho tìm kiếm tuyến tính trên dãy chưa sắp xếp. Nó cho thấy mỗi vị trí đóng góp theo chi phí k của vị trí đó, còn truy vấn không tìm thấy đóng góp n phép so sánh.

Nếu xác suất thay đổi theo thời gian hoặc theo loại truy vấn, cần dùng phân bố tương ứng với workload đang phân tích. Không được mặc định phân bố đều nếu chưa có lý do.

### 3.1. Phần tử luôn có mặt và vị trí phân bố đều

Giả sử x luôn xuất hiện đúng một lần và mỗi vị trí từ 1 đến n có xác suất \(1/n\):

\[
p_k=\frac1n,\qquad p_{\bot}=0
\]

Khi đó:

\[
\begin{aligned}
\mathbb E[C]
&=\sum_{k=1}^{n}k\frac1n\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\frac{n+1}{2}
\end{aligned}
\]

Do đó:

\[
\mathbb E[C]=\Theta(n)
\]

Đây là kết quả thường được gọi là chi phí trung bình của tìm kiếm tuyến tính khi vị trí cần tìm phân bố đều và phần tử chắc chắn tồn tại.

### 3.2. Có xác suất truy vấn không tìm thấy

Giả sử xác suất x vắng mặt là q. Với xác suất \(1-q\), x có mặt và vị trí của nó phân bố đều trong n vị trí.

Kỳ vọng có điều kiện khi x có mặt là \((n+1)/2\); khi x vắng mặt là n. Theo quy tắc kỳ vọng toàn phần:

\[
\begin{aligned}
\mathbb E[C]
&=(1-q)\frac{n+1}{2}+qn\\
&=\frac{n+1+q(n-1)}2
\end{aligned}
\]

Một vài trường hợp:

- q = 0: \((n+1)/2\) phép so sánh.
- q = 1: n phép so sánh.
- q là một hằng số dương: kỳ vọng vẫn là \(\Theta(n)\).

Tỷ lệ truy vấn thất bại có thể làm tăng hệ số của chi phí tuyến tính, dù không nhất thiết đổi bậc tiệm cận.

### 3.3. Ví dụ tính kỳ vọng khi phân bố không đều

Giả sử n = 4, phần tử luôn có mặt và xác suất vị trí đầu tiên là:

\[
p_1=\frac12,\quad
p_2=\frac14,\quad
p_3=\frac18,\quad
p_4=\frac18
\]

Ta có:

\[
\begin{aligned}
\mathbb E[C]
&=1\cdot\frac12
+2\cdot\frac14
+3\cdot\frac18
+4\cdot\frac18\\
&=\frac{15}{8}=1.875
\end{aligned}
\]

Nếu vị trí phân bố đều trên bốn vị trí, kỳ vọng là 2.5 phép so sánh. Trong ví dụ này, phần tử thường xuất hiện gần đầu nên kỳ vọng thấp hơn.

Điều này không làm thay đổi cận xấu nhất: vẫn có thể có truy vấn cần 4 phép so sánh.

## 4. Phân bố tập trung ở đầu có thể cho kỳ vọng hằng số

Giả sử xác suất vị trí xuất hiện đầu tiên giảm theo cấp số nhân:

\[
p_k=2^{-k},\quad 1\leq k<n
\]

và:

\[
p_n=2^{-(n-1)}
\]

Tổng các xác suất bằng 1. Kỳ vọng số phép so sánh là:

\[
\mathbb E[C]
=\sum_{k=1}^{n-1}\frac{k}{2^k}
+\frac{n}{2^{n-1}}
\]

Dùng công thức tổng:

\[
\sum_{k=1}^{m}\frac{k}{2^k}
=2-\frac{m+2}{2^m}
\]

với m = n−1, ta được:

\[
\mathbb E[C]=2-\frac1{2^{n-1}}
\]

Do đó:

\[
\mathbb E[C]<2
\]

và kỳ vọng là \(O(1)\), dù trường hợp xấu nhất vẫn là \(\Theta(n)\).

Ví dụ này cho thấy hai phát biểu sau có thể đồng thời đúng:

- Trường hợp xấu nhất của tìm kiếm tuyến tính là tuyến tính.
- Theo một phân bố vị trí tập trung mạnh ở đầu, số phép so sánh kỳ vọng là hằng số.

Kết luận kỳ vọng hằng số chỉ đúng dưới mô hình xác suất đã nêu. Nếu workload thay đổi và phần tử xuất hiện gần cuối nhiều hơn, kỳ vọng sẽ tăng.

### 4.1. Không được suy từ một phân bố sang mọi đầu vào

Phân tích kỳ vọng không bảo đảm mọi truy vấn đều nhanh. Nó chỉ mô tả trung bình có trọng số theo xác suất.

Một hệ thống có thể xử lý rất nhanh phần lớn truy vấn nhưng vẫn có một số truy vấn phải quét toàn bộ dãy. Nếu các truy vấn chậm ảnh hưởng đến cam kết độ trễ tối đa, cần xem thêm cận xấu nhất hoặc phân vị thời gian, không chỉ kỳ vọng.

### 4.2. Kỳ vọng số phép so sánh và thời gian chạy thực tế

Nếu mỗi phép so sánh có chi phí c và vòng lặp có chi phí cố định h, một mô hình đơn giản là:

\[
T\approx h+cC
\]

Khi đó:

\[
\mathbb E[T]\approx h+c\mathbb E[C]
\]

Trong thực tế, chi phí mỗi lượt có thể không giống nhau do cache, phân trang, nhánh rẽ và vị trí dữ liệu. Công thức kỳ vọng trên mô hình phép so sánh vẫn là điểm khởi đầu để hiểu hành vi thuật toán; benchmark cần đo thêm các yếu tố hệ thống.

## 5. Từ xác suất vị trí đến thứ tự lưu trữ

Nếu có nhiều truy vấn và biết phần tử nào thường được tìm hơn, thứ tự các phần tử trong dãy có thể ảnh hưởng đến tổng số phép so sánh.

Giả sử các khóa khác nhau, khóa i được truy vấn với xác suất \(p_i\), và mỗi truy vấn đều thành công. Nếu khóa i được đặt ở vị trí \(r_i\), số phép so sánh kỳ vọng là:

\[
\mathbb E[C]=\sum_i p_i r_i
\]

Muốn giảm kỳ vọng, ta nên đặt khóa có xác suất truy vấn lớn ở vị trí nhỏ.

### 5.1. Lập luận đổi chỗ

Xét hai khóa A và B có xác suất truy vấn lần lượt là \(p_A\) và \(p_B\), với \(p_A\geq p_B\). Giả sử A ở trước B tại hai vị trí liên tiếp r và r+1.

Chi phí đóng góp của hai khóa khi giữ thứ tự A, B là:

\[
p_A r+p_B(r+1)
\]

Nếu đổi thành B, A:

\[
p_B r+p_A(r+1)
\]

Hiệu giữa chi phí cũ và chi phí mới là:

\[
p_B-p_A\leq 0
\]

Vì vậy, đặt khóa có xác suất truy vấn cao hơn ở trước không làm tăng kỳ vọng. Lặp lại phép đổi chỗ cho thấy thứ tự không tăng xác suất truy vấn sẽ tối thiểu hóa tổng số phép so sánh trong mô hình này.

### 5.2. Ví dụ

Có ba khóa A, B, C với xác suất truy vấn:

\[
p_A=0.6,\quad p_B=0.3,\quad p_C=0.1
\]

Nếu lưu theo thứ tự A, B, C:

\[
\mathbb E[C]=0.6(1)+0.3(2)+0.1(3)=1.5
\]

Nếu lưu theo thứ tự C, B, A:

\[
\mathbb E[C]=0.1(1)+0.3(2)+0.6(3)=2.5
\]

Hai thứ tự có cùng số phần tử và cùng cận xấu nhất, nhưng kỳ vọng khác nhau đáng kể.

### 5.3. Khi nào được phép sắp xếp lại?

Sắp xếp phần tử theo tần suất truy vấn chỉ phù hợp nếu thứ tự ban đầu không mang ý nghĩa cần bảo toàn. Nếu dãy biểu diễn lịch sử, thứ tự ưu tiên, dữ liệu có chỉ số cố định hoặc kết quả phải giữ nguyên thứ tự đầu vào, ta không thể tùy ý hoán đổi.

Có thể duy trì một chỉ mục phụ theo tần suất, dùng bảng băm hoặc cấu trúc tìm kiếm khác. Khi đó cần tính chi phí xây dựng, cập nhật, bộ nhớ và tra cứu của cấu trúc mới. Không thể so sánh riêng số phép so sánh của tìm kiếm tuyến tính với chi phí truy vấn của một cấu trúc đã được xây dựng miễn phí.

## 6. Tìm kiếm tuyến tính thích nghi: move-to-front

Khi cùng một dãy được truy vấn nhiều lần và thứ tự có thể thay đổi, một chiến lược thích nghi là move-to-front: sau khi tìm thấy phần tử, chuyển nó lên đầu dãy.

Mã giả khái quát:

~~~text
MOVE-TO-FRONT-SEARCH(list, x):
    previous = null
    current = list.head

    while current != null:
        if current.value == x:
            if previous != null:
                unlink current
                insert current at list.head
            return current

        previous = current
        current = current.next

    return NOT_FOUND
~~~

Chi phí của một truy vấn vẫn bằng vị trí hiện tại của phần tử được tìm thấy; truy vấn thất bại vẫn phải duyệt toàn bộ danh sách. Nhưng các phần tử được truy vấn thường xuyên có xu hướng dịch về đầu, làm giảm chi phí của các truy vấn tiếp theo.

Chiến lược này hữu ích khi tần suất truy vấn không biết trước nhưng có tính ổn định theo thời gian. Nó không bảo đảm mọi truy vấn đều O(1), và một phần tử ít được truy vấn vẫn có thể nằm cuối danh sách.

### 6.1. Chi phí cập nhật thứ tự

Move-to-front có thêm chi phí cập nhật liên kết sau khi tìm thấy phần tử. Với danh sách liên kết, nếu đã giữ con trỏ nút trước đó, thao tác tháo và chèn đầu có thể là O(1). Với mảng, chuyển phần tử lên đầu thường cần dịch chuyển các phần tử phía trước, có thể tốn O(n).

Vì vậy, khi đánh giá chiến lược thích nghi, phải tính cả:

- Số phép so sánh để tìm.
- Chi phí thay đổi vị trí.
- Ảnh hưởng đến các truy vấn sau.
- Chi phí duy trì thứ tự hoặc chỉ mục phụ.

### 6.2. Truy vấn thất bại không làm phần tử nào di chuyển

Nếu x không có trong danh sách, move-to-front không có phần tử để đưa lên đầu. Chi phí vẫn là n phép so sánh và thứ tự không đổi. Nếu tỷ lệ truy vấn thất bại cao, lợi ích của chiến lược này có thể nhỏ.

## 7. Tìm kiếm tuyến tính trên mảng và danh sách liên kết

Số phép so sánh có thể giống nhau nhưng chi phí truy cập bộ nhớ khác nhau.

### 7.1. Mảng

Với mảng, phần tử nằm liên tiếp trong bộ nhớ. Duyệt tuần tự thường tận dụng tốt cache và prefetch của bộ xử lý. Truy cập A[i] trong mỗi lượt có chi phí hằng số theo mô hình RAM.

Bộ nhớ phụ của thuật toán là O(1). Nếu chỉ cần tìm vị trí đầu tiên, không cần tạo cấu trúc phụ.

### 7.2. Danh sách liên kết

Với danh sách liên kết đơn, mỗi lượt đi từ nút hiện tại sang nút tiếp theo. Số phép so sánh vẫn là k nếu phần tử đầu tiên cần tìm ở nút thứ k, nhưng các nút có thể nằm rải rác trong bộ nhớ.

Duyệt danh sách có thể có nhiều cache miss hơn mảng. Truy cập theo chỉ số thứ k cũng không phải O(1); phải đi qua các nút trước đó. Tìm kiếm tuyến tính vốn đã đi tuần tự nên không cần truy cập ngẫu nhiên, nhưng locality vẫn có thể khác nhau.

### 7.3. So sánh

| Đặc điểm | Mảng | Danh sách liên kết đơn |
|---|---|---|
| Số phép so sánh khi tìm vị trí k | k | k |
| Truy cập phần tử kế tiếp | O(1) | O(1) qua liên kết |
| Tính liên tục bộ nhớ | Thường cao | Không bảo đảm |
| Bộ nhớ phụ của tìm kiếm | O(1) | O(1) |
| Lấy phần tử theo chỉ số tùy ý | O(1) | O(n) |
| Chi phí cache khi quét | Thường thuận lợi | Phụ thuộc cách cấp phát nút |

Ký pháp tiệm cận mô tả số thao tác theo n. Nó không mô tả đầy đủ độ trễ bộ nhớ, locality hay chi phí I/O. Với dữ liệu lớn hơn cache, đo thực nghiệm có thể cho thấy chênh lệch đáng kể dù số phép so sánh giống nhau.

## 8. Tìm kiếm tuyến tính có dừng sớm trong dãy đã sắp xếp

Bài học tập trung vào dãy chưa sắp xếp, nhưng cần phân biệt một biến thể thường gặp. Nếu dãy đã được sắp xếp tăng dần, ta có thể dừng khi A[i] lớn hơn x:

~~~text
LINEAR-SEARCH-SORTED(A, n, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
        if A[i] > x:
            return -1
    return -1
~~~

Nếu x vắng mặt, thuật toán chỉ cần đi đến vị trí chèn của x rồi dừng, thay vì luôn quét hết n phần tử. Chi phí phụ thuộc vị trí chèn.

Tuy nhiên, nếu cần nhiều truy vấn trên dữ liệu đã sắp xếp, tìm kiếm nhị phân thường giảm số phép so sánh xuống O(log n). Chi phí sắp xếp ban đầu cũng phải được tính nếu dữ liệu chưa được sắp xếp.

Không được áp dụng công thức “truy vấn thất bại tốn n phép so sánh” cho biến thể có dừng sớm trên dãy đã sắp xếp. Công thức đó thuộc tìm kiếm tuyến tính trên dãy chưa sắp xếp.

## 9. Cận dưới và khi nào tìm kiếm tuyến tính là phù hợp

Với dãy chưa sắp xếp, nếu không có chỉ mục hoặc thông tin bổ sung, một thuật toán tìm kiếm chính xác trong trường hợp xấu nhất phải kiểm tra n phần tử.

Lý do: nếu thuật toán dừng sau khi kiểm tra ít hơn n phần tử và chưa tìm thấy x, vẫn còn ít nhất một phần tử chưa kiểm tra. Đầu vào có thể được hoàn thiện sao cho phần tử chưa kiểm tra đó chính là x. Thuật toán không thể phân biệt đầu vào ấy với đầu vào không chứa x dựa trên các phép so sánh đã thực hiện.

Vì vậy, cận dưới trường hợp xấu nhất là:

\[
\Omega(n)
\]

Tìm kiếm tuyến tính dùng O(n) phép so sánh trong trường hợp xấu nhất, nên đạt cận tối ưu:

\[
T_{\mathrm{worst}}(n)=\Theta(n)
\]

Cận dưới này giả định dãy chưa sắp xếp, không có chỉ mục phụ và thuật toán chỉ có thể thu thập thông tin về phần tử bằng cách kiểm tra chúng. Nếu có cấu trúc dữ liệu phụ được xây dựng trước, mô hình bài toán đã khác.

### 9.1. Khi tìm kiếm tuyến tính là lựa chọn tốt

- Dãy nhỏ, số phần tử ít.
- Chỉ có một vài truy vấn nên chi phí xây dựng chỉ mục không đáng.
- Dữ liệu không được sắp xếp và không thể sắp xếp vì cần giữ thứ tự.
- Phần tử thường xuất hiện gần đầu và phân bố truy vấn có thể tận dụng điều đó.
- Dữ liệu đến theo luồng và cần xử lý tuần tự.
- Cấu trúc dữ liệu hỗ trợ duyệt tuần tự nhưng không hỗ trợ truy cập ngẫu nhiên.

### 9.2. Khi nên cân nhắc cấu trúc khác

Nếu có nhiều truy vấn trên cùng dữ liệu, có thể đáng để xây dựng bảng băm, cây tìm kiếm hoặc sắp xếp dãy rồi dùng tìm kiếm nhị phân.

Một so sánh đơn giản:

| Cách tiếp cận | Tiền xử lý | Một truy vấn | Ghi chú |
|---|---:|---:|---|
| Tìm kiếm tuyến tính | O(1) | O(n) xấu nhất | Không cần sắp xếp |
| Sắp xếp rồi tìm kiếm nhị phân | Thường O(n log n) | O(log n) | Cần bảo toàn ánh xạ nếu phải trả chỉ số ban đầu |
| Bảng băm | Thường O(n) kỳ vọng để xây dựng | O(1) kỳ vọng | Phụ thuộc hàm băm và xử lý va chạm |
| Cây tìm kiếm cân bằng | O(n log n) để xây dựng từ n khóa tùy cách | O(log n) | Hỗ trợ cập nhật có thứ tự |

Nếu có Q truy vấn, tổng chi phí của tìm kiếm tuyến tính là khoảng O(Qn) trong trường hợp xấu nhất. Sắp xếp một lần rồi thực hiện Q truy vấn nhị phân có chi phí thường là O(n log n + Q log n), chưa tính chi phí giữ chỉ số gốc. Bảng băm có chi phí xây dựng và truy vấn kỳ vọng riêng.

Không nên so sánh một truy vấn đơn lẻ với cấu trúc đã được tiền xử lý miễn phí. Hãy tính tổng chi phí trong vòng đời sử dụng dữ liệu.

## 10. Đo thực nghiệm theo phân bố vị trí

Benchmark tìm kiếm tuyến tính phải phản ánh phân bố truy vấn thực tế. Chỉ đo một mảng ngẫu nhiên và một giá trị ngẫu nhiên chưa đủ nếu workload sản xuất có tỷ lệ tìm thấy hoặc phân bố vị trí khác.

Nên tạo các nhóm trường hợp:

1. Tìm thấy ở đầu dãy.
2. Tìm thấy ở giữa dãy.
3. Tìm thấy ở cuối dãy.
4. Không tìm thấy.
5. Vị trí phân bố đều.
6. Phân bố tập trung ở đầu.
7. Phân bố không đều theo tần suất truy vấn.
8. Dãy rỗng hoặc chỉ có một phần tử.

Ghi lại số phép so sánh cùng thời gian chạy. Số phép so sánh giúp kiểm tra mô hình lý thuyết; thời gian thực tế còn chịu ảnh hưởng của cache, nhánh rẽ, cấp phát và môi trường.

### 10.1. Phân biệt số đo trung bình và phân vị

Một workload có phần lớn truy vấn nhanh nhưng một số truy vấn rất chậm có thể có kỳ vọng tương đối thấp mà độ trễ p95 hoặc p99 vẫn cao.

Nếu hệ thống có yêu cầu đáp ứng theo thời hạn, hãy đo thêm:

- Trung bình số phép so sánh.
- Trung vị và các phân vị thời gian.
- Tỷ lệ truy vấn thất bại.
- Vị trí phần tử khi tìm thấy.
- Kích thước dãy.
- Mức độ nóng của dữ liệu trong cache.

Không thay thế cận xấu nhất bằng một benchmark trung bình.

## 11. Những lỗi thường gặp

**Nói tìm kiếm tuyến tính luôn cần n phép so sánh.** Nếu phần tử xuất hiện sớm, thuật toán dừng ngay. n là cận xấu nhất, không phải chi phí của mọi truy vấn.

**Nói chi phí trung bình là (n+1)/2 mà không nêu giả định.** Công thức này giả định phần tử chắc chắn có mặt và vị trí phân bố đều. Truy vấn thất bại hoặc phân bố lệch làm thay đổi kỳ vọng.

**Bỏ qua xác suất không tìm thấy.** Nếu phần tử vắng mặt, tìm kiếm tuyến tính trên dãy chưa sắp xếp phải kiểm tra toàn bộ n phần tử.

**Dùng xác suất khóa thay cho xác suất vị trí mà không ánh xạ.** Xác suất truy vấn một khóa chỉ quyết định chi phí khi biết khóa đó nằm ở vị trí nào. Nếu thứ tự thay đổi, phân bố vị trí cũng thay đổi.

**Nhầm kỳ vọng với bảo đảm cho từng truy vấn.** Kỳ vọng thấp không ngăn một truy vấn cụ thể phải quét hết dãy.

**So sánh với tìm kiếm nhị phân khi dữ liệu chưa được sắp xếp mà bỏ qua chi phí sắp xếp.** Muốn dùng tìm kiếm nhị phân, dữ liệu phải có thứ tự hoặc cấu trúc hỗ trợ thứ tự.

**Bỏ qua chi phí cập nhật khi dùng move-to-front.** Tìm kiếm có thể giảm so sánh trong tương lai nhưng thao tác di chuyển phần tử cũng có chi phí.

**Coi mảng và danh sách có thời gian thực tế giống hệt nhau.** Số phép so sánh có thể giống nhau, nhưng locality và cache miss có thể khác.

**Kết luận O(1) từ một phân bố thuận lợi cho mọi workload.** Kỳ vọng O(1) chỉ áp dụng khi xác suất vị trí tập trung như mô hình đã giả định.

**Quên xử lý phần tử trùng.** Nếu yêu cầu trả về lần xuất hiện đầu tiên, chi phí được xác định bởi vị trí trùng đầu tiên, không phải một vị trí bất kỳ.

## 12. Quy trình phân tích tìm kiếm tuyến tính

Khi phân tích một bài toán tìm kiếm tuyến tính, hãy thực hiện các bước:

1. **Xác định cấu trúc dữ liệu:** dãy có sắp xếp không, là mảng hay danh sách?
2. **Xác định điều kiện dừng:** trả về lần xuất hiện đầu tiên, bất kỳ lần xuất hiện nào hay chỉ kiểm tra tồn tại?
3. **Đếm chi phí theo vị trí:** phần tử ở vị trí k cần bao nhiêu phép so sánh?
4. **Xác định chi phí khi vắng mặt:** có phải quét hết dãy không, hay có thể dừng sớm nhờ thứ tự?
5. **Nêu phân bố:** xác suất mỗi vị trí và xác suất truy vấn thất bại là bao nhiêu?
6. **Tính kỳ vọng:** dùng tổng có trọng số theo phân bố, không mặc định đều.
7. **Tách best, expected và worst:** không dùng một kết quả thay cho cả ba.
8. **Xét nhiều truy vấn:** cộng chi phí tiền xử lý, cập nhật và toàn bộ Q truy vấn.
9. **Xét bộ nhớ và locality:** thuật toán có tạo cấu trúc phụ không, dữ liệu có nằm liên tục không?
10. **Đối chiếu benchmark:** workload đo có phản ánh phân bố truy vấn thực tế không?

Công thức cần nhớ:

\[
\mathbb E[C]
=\sum_{k=1}^{n}k\,p_k+n\,p_{\bot}
\]

và trong trường hợp vị trí thành công phân bố đều, phần tử luôn có mặt:

\[
\mathbb E[C]=\frac{n+1}{2}
\]

## 13. Bài tập tự kiểm tra

**Bài 1.** Một dãy có n phần tử. Nếu x nằm ở vị trí thứ k theo chỉ số bắt đầu từ 1, tìm kiếm tuyến tính thực hiện bao nhiêu phép so sánh?

**Bài 2.** Nếu x chắc chắn có mặt và vị trí của nó phân bố đều, hãy tính số phép so sánh kỳ vọng.

**Bài 3.** Nếu x vắng mặt với xác suất q và khi có mặt thì vị trí phân bố đều, hãy viết công thức kỳ vọng.

**Bài 4.** Với n = 4 và phân bố vị trí \(p=(1/2,1/4,1/8,1/8)\), hãy tính kỳ vọng số phép so sánh.

**Bài 5.** Một workload có phân bố vị trí \(p_k=2^{-k}\) với k từ 1 đến n−1 và \(p_n=2^{-(n-1)}\). Kỳ vọng số phép so sánh tiến tới giá trị nào khi n tăng?

**Bài 6.** Vì sao kỳ vọng O(1) theo một phân bố tập trung ở đầu không mâu thuẫn với cận xấu nhất Θ(n)?

**Bài 7.** Có ba khóa A, B, C với xác suất truy vấn lần lượt 0.6, 0.3, 0.1. Tính kỳ vọng khi lưu A-B-C và khi lưu C-B-A.

**Bài 8.** Vì sao tìm kiếm tuyến tính trên danh sách đã sắp xếp có thể dừng trước khi đến cuối khi không tìm thấy x?

**Bài 9.** Nếu có Q truy vấn trên cùng một dãy chưa sắp xếp, cận xấu nhất tổng số phép so sánh của tìm kiếm tuyến tính là bao nhiêu?

**Bài 10.** Khi nào move-to-front có thể giảm chi phí trung bình và vì sao truy vấn thất bại không được hưởng lợi trực tiếp?

### Gợi ý đáp án

1. k phép so sánh, vì thuật toán kiểm tra từ đầu đến vị trí k.
2. \((1+2+\cdots+n)/n=(n+1)/2\).
3. \(\mathbb E[C]=(1-q)(n+1)/2+qn=(n+1+q(n-1))/2\).
4. \(1(1/2)+2(1/4)+3(1/8)+4(1/8)=15/8=1.875\).
5. Kỳ vọng là \(2-2^{-(n-1)}\), tiến tới 2.
6. Cận xấu nhất xét vị trí bất lợi nhất, còn kỳ vọng có trọng số theo phân bố. Một số vị trí cuối vẫn tồn tại nhưng có xác suất rất nhỏ.
7. A-B-C: \(0.6+0.6+0.3=1.5\). C-B-A: \(0.1+0.6+1.8=2.5\).
8. Khi A[i] lớn hơn x, mọi phần tử sau cũng lớn hơn x, nên không thể có kết quả ở phần còn lại.
9. \(O(Qn)\), và có thể đạt \(\Theta(Qn)\) nếu mọi truy vấn đều vắng mặt hoặc ở cuối.
10. Khi các phần tử được truy vấn thường xuyên có xu hướng được đưa lên đầu, các lần tìm tiếp theo cần ít so sánh hơn. Truy vấn thất bại không tìm thấy nút để di chuyển và vẫn phải quét hết danh sách.

## Kết luận

Tìm kiếm tuyến tính có chi phí chính xác bằng vị trí xuất hiện đầu tiên của phần tử cần tìm; nếu phần tử vắng mặt trong dãy chưa sắp xếp, thuật toán phải kiểm tra toàn bộ n phần tử. Vì vậy, best case là \(\Theta(1)\), worst case là \(\Theta(n)\), còn chi phí kỳ vọng phụ thuộc phân bố vị trí và tỷ lệ truy vấn thất bại.

Hãy dùng mô hình xác suất rõ ràng để tính kỳ vọng, phân biệt kết quả trung bình với bảo đảm xấu nhất và tính cả chi phí tiền xử lý khi so sánh với cấu trúc dữ liệu khác. Nếu tần suất truy vấn tập trung ở một số khóa và thứ tự có thể thay đổi, sắp xếp theo xác suất hoặc move-to-front có thể giảm số phép so sánh kỳ vọng. Mọi kết luận đều cần nêu điều kiện về dữ liệu, thứ tự và workload.
