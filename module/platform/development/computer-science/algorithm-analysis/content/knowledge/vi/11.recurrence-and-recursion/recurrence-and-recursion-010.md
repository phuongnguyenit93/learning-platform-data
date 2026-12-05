# Phân biệt truy hồi bằng nhau với bất đẳng thức truy hồi

Khi phân tích thuật toán đệ quy, ta thường chuyển số phép toán thành một hệ thức có chứa chi phí của các lời gọi con. Hệ thức đó có thể là một đẳng thức hoặc một bất đẳng thức. Hai dạng biểu thức này mang ý nghĩa khác nhau và cho phép kết luận khác nhau về độ phức tạp.

Một đẳng thức truy hồi mô tả chính xác cách chi phí ở kích thước hiện tại được tạo thành từ chi phí các bài toán con và công việc tại nút hiện tại, theo mô hình đã chọn. Một bất đẳng thức truy hồi chỉ đưa ra một phía của quan hệ: nó có thể là cận trên hoặc cận dưới. Từ cận trên, ta thường chứng minh được một bảo đảm dạng \(O\); từ cận dưới, ta chứng minh được một bảo đảm dạng \(\Omega\). Muốn kết luận cận chặt \(\Theta\), thông thường cần cả hai phía cùng bậc.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta học cách đánh giá tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Bài học này thuộc chương **Đệ quy và truy hồi** và tập trung vào việc phân biệt truy hồi bằng nhau với bất đẳng thức truy hồi, hiểu phạm vi kết luận của từng dạng, giải chúng bằng thế lặp và chứng minh quy nạp.

Sau bài học, bạn có thể:

- Phân biệt đẳng thức truy hồi chính xác, truy hồi tiệm cận và bất đẳng thức truy hồi.
- Xác định bất đẳng thức đang cho cận trên hay cận dưới của chi phí.
- Giải thích vì sao một phía bất đẳng thức không đủ để kết luận \(\Theta\).
- Lập truy hồi cho thuật toán đệ quy có số bài toán con cố định hoặc phụ thuộc dữ liệu.
- Giải truy hồi bằng cách khai triển nhiều lần và bằng cây đệ quy.
- Chứng minh cận bằng quy nạp, chọn hằng số và xử lý điều kiện cơ sở.
- Sử dụng định lý Master đúng phạm vi và nhận biết khi nào chỉ có thể dùng một phía của kết quả.
- Trình bày rõ giả định về kích thước bài toán con, chi phí tại mỗi lời gọi và loại bảo đảm đang phân tích.

## 1. Truy hồi trong phân tích thuật toán

Một hệ thức truy hồi mô tả một đại lượng tại kích thước \(n\) bằng các giá trị của chính đại lượng đó ở kích thước nhỏ hơn, cùng với một phần chi phí phát sinh ở bước hiện tại.

Ví dụ, thuật toán giảm kích thước bài toán đi một đơn vị, thực hiện một lượng công việc hằng số rồi gọi lại chính nó. Nếu \(T(n)\) là số phép toán, mô hình có thể là:

\[
T(0)=c_0,\qquad T(n)=T(n-1)+c \quad (n\geq1)
\]

Trong đó \(c_0\) là chi phí ở trường hợp cơ sở và \(c>0\) là chi phí tăng thêm ở mỗi bước. Đây là một đẳng thức truy hồi nếu mô hình đang đếm chính xác số phép toán và chi phí mỗi bước đúng bằng \(c\).

Khai triển:

\[
\begin{aligned}
T(n)&=T(n-1)+c\\
&=T(n-2)+2c\\
&=T(n-3)+3c\\
&=\cdots\\
&=T(0)+nc
\end{aligned}
\]

Do đó:

\[
T(n)=c_0+nc=\Theta(n)
\]

Đẳng thức cho phép ta tìm biểu thức chính xác trong mô hình này. Nếu chỉ cần tốc độ tăng trưởng, ta rút gọn thành \(\Theta(n)\).

### 1.1. Những thành phần thường có trong truy hồi

Một truy hồi phân tích thời gian thường chứa:

- \(T(n)\): chi phí của lời gọi xử lý đầu vào kích thước \(n\).
- \(a\): số lời gọi con, nếu số lời gọi cố định.
- \(n/b\): kích thước mỗi bài toán con, nếu kích thước giảm theo tỉ lệ.
- \(f(n)\): chi phí tại lời gọi hiện tại, chẳng hạn chia dữ liệu, ghép kết quả hoặc duyệt đầu vào.
- Điều kiện cơ sở: chi phí khi kích thước đủ nhỏ để không gọi đệ quy nữa.

Một dạng quen thuộc là:

\[
T(n)=aT(n/b)+f(n)
\]

Công thức này mô tả \(a\) bài toán con, mỗi bài toán có kích thước \(n/b\), cùng chi phí \(f(n)\) tại lời gọi hiện tại. Nó là đẳng thức chính xác khi cấu trúc lời gọi và chi phí được mô tả chính xác; nó có thể là truy hồi tiệm cận khi \(f(n)\) chỉ được biết đến trong một lớp \(\Theta\).

Không phải thuật toán đệ quy nào cũng có số bài toán con và kích thước giống nhau. Khi kích thước phụ thuộc dữ liệu hoặc các nhánh có kích thước khác nhau, ta có thể cần tổng nhiều hạng:

\[
T(n)=T(n_1)+T(n_2)+\cdots+T(n_k)+f(n)
\]

Nếu các \(n_i\) phụ thuộc vào dữ liệu, cần mô tả cách chọn chúng và loại trường hợp đang phân tích.

## 2. Đẳng thức truy hồi chính xác

Đẳng thức truy hồi chính xác dùng dấu bằng để biểu diễn toàn bộ chi phí trong mô hình đã xác định.

Xét thuật toán có một lời gọi con kích thước \(n-1\), cùng đúng \(c\) phép toán ngoài lời gọi. Nếu \(T(n)\) đếm đúng các phép toán đó, ta viết:

\[
T(n)=T(n-1)+c
\]

Nếu thuật toán chia bài toán thành hai nửa bằng nhau, giải hai nửa và ghép kết quả với đúng \(cn\) phép toán, ta có thể viết cho \(n\) là lũy thừa của 2:

\[
T(1)=d,\qquad T(n)=2T(n/2)+cn
\]

Với mô hình này, mỗi lời gọi tạo hai bài toán con kích thước \(n/2\) và thực hiện \(cn\) thao tác ghép. Nếu giả định \(cn\) là số thao tác chính xác, đây là đẳng thức chính xác.

### 2.1. Ví dụ chia để trị

Xét truy hồi:

\[
T(1)=d,\qquad T(n)=2T(n/2)+cn
\]

với \(n=2^m\), \(c,d\) là các hằng số dương.

Khai triển hai cấp:

\[
\begin{aligned}
T(n)
&=2T(n/2)+cn\\
&=2\left(2T(n/4)+c(n/2)\right)+cn\\
&=4T(n/4)+2cn
\end{aligned}
\]

Khai triển tiếp \(k\) cấp:

\[
T(n)=2^kT(n/2^k)+kcn
\]

Khi \(k=\log_2 n\), kích thước bài toán con đạt 1:

\[
T(n)=nT(1)+cn\log_2 n
\]

Suy ra:

\[
T(n)=dn+cn\log_2 n=\Theta(n\log n)
\]

Ở mỗi tầng của cây đệ quy, tổng chi phí ghép là \(cn\). Có \(\log_2 n\) tầng trước tầng lá, và tổng chi phí lá là \(dn\). Vì vậy, tổng thời gian có bậc \(\Theta(n\log n)\).

### 2.2. Đẳng thức chính xác vẫn cần điều kiện cơ sở

Một công thức như:

\[
T(n)=T(n-1)+c
\]

chưa xác định duy nhất một hàm nếu không có điều kiện cơ sở hoặc giá trị ban đầu. Ví dụ, các hàm khác nhau có thể thỏa cùng quan hệ tăng thêm \(c\), chỉ khác hằng số ban đầu.

Khi giải truy hồi, luôn ghi rõ:

- Miền kích thước \(n\), thường là số nguyên không âm.
- Điều kiện cơ sở và chi phí cơ sở.
- Miền mà công thức truy hồi có hiệu lực.
- Quy ước làm tròn nếu kích thước bài toán con không chia hết.

Đối với độ phức tạp tiệm cận, các sai khác do làm tròn thường không đổi bậc, nhưng vẫn cần nêu giả định để lập luận không bị thiếu.

## 3. Truy hồi tiệm cận và ý nghĩa của dấu bằng

Trong tài liệu phân tích thuật toán, ta thường gặp:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Biểu thức này không phải đẳng thức số học chính xác theo nghĩa \(f(n)\) được xác định cụ thể. Ký hiệu \(\Theta(n)\) đại diện cho một hàm có cả cận trên và cận dưới tuyến tính: tồn tại các hằng số dương \(c_1,c_2\) sao cho với \(n\) đủ lớn:

\[
c_1n\leq f(n)\leq c_2n
\]

Do đó, truy hồi trên là một **mô tả tiệm cận**: hai bài toán con có kích thước \(n/2\), còn chi phí ngoài các lời gọi con có bậc \(\Theta(n)\).

Khi giải bằng định lý Master, ta suy ra:

\[
T(n)=\Theta(n\log n)
\]

Điểm quan trọng là \(\Theta(n)\) trong hạng chi phí đã chứa cả một cận trên và cận dưới. Đây là lý do có thể thu được kết luận chặt nếu cấu trúc truy hồi và điều kiện áp dụng định lý phù hợp.

### 3.1. Không nhầm ba cách viết

| Cách viết | Ý nghĩa | Kết luận trực tiếp |
|---|---|---|
| \(T(n)=2T(n/2)+cn\) | Đẳng thức với chi phí ngoài được xác định chính xác | Có thể giải để tìm biểu thức chính xác |
| \(T(n)=2T(n/2)+\Theta(n)\) | Truy hồi tiệm cận với chi phí ngoài tuyến tính chặt | Có thể suy ra bậc chặt nếu điều kiện giải phù hợp |
| \(T(n)\leq2T(n/2)+cn\) | Một cận trên của chi phí | Chỉ cho phép kết luận cận trên từ phép giải tương ứng |

Dấu bằng trong \(T(n)=\Theta(f(n))\) cũng là cách viết quy ước để nói \(T(n)\) thuộc lớp \(\Theta(f(n))\). Nó không có nghĩa hai hàm có cùng giá trị tại từng \(n\).

## 4. Bất đẳng thức truy hồi: cận trên và cận dưới

Một bất đẳng thức truy hồi chỉ mô tả một phía của chi phí.

**Bất đẳng thức cận trên**:

\[
T(n)\leq F(n)
\]

nói rằng chi phí thực tế không vượt quá \(F(n)\) trong miền kích thước đang xét. Nếu giải được \(F(n)=O(g(n))\), ta thường suy ra \(T(n)=O(g(n))\).

**Bất đẳng thức cận dưới**:

\[
T(n)\geq G(n)
\]

nói rằng chi phí thực tế ít nhất bằng \(G(n)\). Nếu giải được \(G(n)=\Omega(g(n))\), ta suy ra \(T(n)=\Omega(g(n))\).

Nếu có cả hai:

\[
c_1g(n)\leq T(n)\leq c_2g(n)
\]

với các hằng số dương và \(n\) đủ lớn, ta kết luận:

\[
T(n)=\Theta(g(n))
\]

Đây là quan hệ giữa hai cận cùng bậc. Một bất đẳng thức đơn lẻ thường không đủ để xác định tốc độ tăng trưởng chặt.

### 4.1. Cận trên không chứng minh cận dưới

Xét:

\[
T(1)=1,\qquad T(n)\leq T(n-1)+1
\]

Khai triển bất đẳng thức:

\[
T(n)\leq T(1)+(n-1)=n
\]

Do đó \(T(n)=O(n)\).

Nhưng không thể kết luận \(T(n)=\Theta(n)\). Hàm \(T(n)=1\) cũng thỏa mãn bất đẳng thức này và có bậc \(\Theta(1)\). Cận trên chỉ nói rằng chi phí không tăng nhanh hơn tuyến tính; nó không cho biết chi phí có thực sự tăng tuyến tính hay không.

### 4.2. Cận dưới không chứng minh cận trên

Xét:

\[
T(1)=1,\qquad T(n)\geq T(n-1)+1
\]

Khai triển:

\[
T(n)\geq T(1)+(n-1)=n
\]

Do đó \(T(n)=\Omega(n)\).

Tuy nhiên, hàm \(T(n)=n^2\) cũng thỏa mãn bất đẳng thức trên với \(n\) đủ lớn. Vì vậy, ta không thể kết luận \(T(n)=\Theta(n)\) chỉ từ cận dưới tuyến tính.

### 4.3. Hai phía cùng bậc tạo cận chặt

Nếu ta chứng minh được:

\[
T(n)\leq T(n-1)+c_2
\]

và:

\[
T(n)\geq T(n-1)+c_1
\]

với \(c_1,c_2>0\) và cùng điều kiện cơ sở bị chặn, thì khai triển cho:

\[
T(n)=O(n)
\]

và:

\[
T(n)=\Omega(n)
\]

Kết hợp:

\[
T(n)=\Theta(n)
\]

Hai bất đẳng thức không nhất thiết phải có cùng hằng số. Điều cần thiết là cả cận trên và cận dưới đều có cùng bậc tiệm cận.

## 5. Ví dụ: một phía bất đẳng thức có thể rất lỏng

Xét cận trên:

\[
T(n)\leq 2T(n/2)+n
\]

với \(n\) là lũy thừa của 2 và chi phí cơ sở bị chặn. Giải truy hồi ở vế phải cho cận:

\[
T(n)=O(n\log n)
\]

Nhưng không thể suy ra cận chặt từ thông tin này.

Chẳng hạn, \(T(n)=n\) thỏa mãn:

\[
n\leq 2(n/2)+n=2n
\]

trong khi \(T(n)\) chỉ có bậc \(\Theta(n)\). Với điều kiện cơ sở bị chặn và bất đẳng thức đúng trên toàn miền kích thước, mọi hàm thỏa quan hệ này đều bị chặn trên bởi \(O(n\log n)\); tuy nhiên, chúng không nhất thiết đạt cận đó. Bất đẳng thức trên chỉ chứng minh cận trên, không chứng minh cận chặt.

Để chứng minh \(\Theta(n\log n)\), cần thêm một cận dưới tương ứng, chẳng hạn:

\[
T(n)\geq 2T(n/2)+c_1n
\]

với \(c_1>0\) và điều kiện cơ sở thích hợp. Khi giải cả hai phía, ta có:

\[
T(n)=\Theta(n\log n)
\]

### 5.1. Một cận dưới cũng có thể lỏng

Nếu chỉ biết:

\[
T(n)\geq 2T(n/2)+n
\]

ta có thể chứng minh \(T(n)=\Omega(n\log n)\). Nhưng hàm \(T(n)=n^2\) cũng lớn hơn vế phải ở kích thước đủ lớn:

\[
n^2\geq 2(n/2)^2+n
=\frac{n^2}{2}+n
\]

Vì vậy, cận dưới \(n\log n\) không loại trừ khả năng chi phí thực tế là bậc hai hoặc lớn hơn.

## 6. Phân biệt truy hồi của chi phí chính xác với truy hồi của cận xấu nhất

Khi phân tích thuật toán, \(T(n)\) có thể đại diện cho nhiều đại lượng:

- Chi phí trên một đầu vào cụ thể.
- Chi phí xấu nhất trong mọi đầu vào kích thước n.
- Chi phí trung bình theo một phân phối đầu vào.
- Chi phí kỳ vọng theo ngẫu nhiên nội tại của thuật toán.
- Số phép toán của một mô hình máy trừu tượng.

Mỗi đại lượng có thể cần một truy hồi khác nhau.

### 6.1. Một đầu vào cụ thể

Nếu đầu vào \(x\) tạo ra các bài toán con có kích thước \(n_1(x),\ldots,n_k(x)\), chi phí có thể được viết:

\[
C(x)=c(x)+\sum_{i=1}^{k}C(x_i)
\]

Đây là đẳng thức nếu mọi chi phí và các lời gọi con được liệt kê đầy đủ.

### 6.2. Chi phí xấu nhất

Đặt:

\[
W(n)=\max_{|x|=n}C(x)
\]

Nếu mọi đầu vào kích thước n đều tạo ra đúng một bài toán con kích thước \(n-1\) và chi phí ngoài là c, ta có:

\[
W(n)=W(n-1)+c
\]

Nếu kích thước bài toán con thay đổi theo đầu vào, truy hồi chính xác có thể cần phép lấy cực đại:

\[
W(n)=\max_{x:|x|=n}
\left(c(x)+\sum_i C(x_i)\right)
\]

Trong đó \(x_i\) là các đầu vào con thực sự sinh ra từ đầu vào \(x\), còn \(C(x_i)\) là chi phí thực tế của từng lời gọi con. Đây là đẳng thức định nghĩa chi phí xấu nhất nếu tập đầu vào và toàn bộ công việc được mô hình hóa đầy đủ. Không thể luôn thay từng \(C(x_i)\) bằng \(W(n_i(x))\) rồi giữ dấu bằng: đầu vào cha tạo ra các bài toán con có ràng buộc, nên các trường hợp xấu nhất của từng bài toán con có thể không đồng thời đạt được. Phép thay đó thường cho một cận trên. Nếu chỉ biết rằng mỗi bài toán con không lớn hơn một cận nào đó, ta cũng viết bất đẳng thức cận trên thay vì đẳng thức.

### 6.3. Chi phí trung bình và kỳ vọng

Nếu một nhánh được chọn theo phân phối xác suất, chi phí kỳ vọng thường có dạng tổng có trọng số:

\[
\mathbb{E}[T(n)]
=
f(n)+\sum_i p_i(n)\mathbb{E}[T(n_i)]
\]

với \(p_i(n)\) là xác suất chọn nhánh i và tổng các xác suất bằng 1.

Nếu chỉ biết các xác suất hoặc kích thước nhánh nằm trong một miền, có thể chỉ lập được bất đẳng thức cho kỳ vọng. Không nên lấy truy hồi xấu nhất rồi gọi đó là truy hồi trung bình, hoặc ngược lại.

## 7. Ví dụ: tìm kiếm nhị phân

Trong tìm kiếm nhị phân, mỗi bước kiểm tra phần tử giữa rồi tiếp tục ở tối đa một nửa mảng. Nếu phân tích số phép so sánh xấu nhất và mỗi bước có chi phí hằng số, ta có cận:

\[
W(n)\leq W(\lceil n/2\rceil)+c
\]

Khai triển nhiều lần:

\[
W(n)\leq W(\lceil n/2^k\rceil)+kc'
\]

với một hằng số \(c'\) đủ lớn để xử lý phép làm tròn. Sau \(k=\Theta(\log n)\) bước, kích thước đạt hằng số. Do đó:

\[
W(n)=O(\log n)
\]

Để có cận dưới cho trường hợp xấu nhất, xét đầu vào khiến quá trình tiếp tục qua gần như toàn bộ các mức chia đôi trước khi dừng. Số mức là \(\Omega(\log n)\), nên:

\[
W(n)=\Omega(\log n)
\]

Kết hợp:

\[
W(n)=\Theta(\log n)
\]

Có thể viết một truy hồi bằng nhau cho một mô hình đếm chính xác nếu xác định đầy đủ số so sánh ở mỗi bước và cách làm tròn. Nhưng khi chỉ cần chứng minh bậc xấu nhất, cặp bất đẳng thức trên thường dễ trình bày hơn.

## 8. Ví dụ: thuật toán chia để trị với hai bài toán con

Xét một thuật toán tạo hai bài toán con kích thước \(n/2\), sau đó ghép kết quả bằng công việc tuyến tính. Trong mô hình chuẩn:

\[
T(1)=d,\qquad T(n)=2T(n/2)+cn
\]

Nếu công việc ghép có số thao tác chính xác là \(cn\), đây là đẳng thức. Nếu chỉ biết công việc ghép bị chặn trên và dưới bởi các bội dương của n, ta có thể viết:

\[
2T(n/2)+c_1n
\leq T(n)\leq
2T(n/2)+c_2n
\]

với \(c_1,c_2>0\).

Cả hai truy hồi biên đều có nghiệm bậc \(\Theta(n\log n)\). Do đó:

\[
T(n)=\Theta(n\log n)
\]

Cách viết hai phía đặc biệt hữu ích khi không cần biết chính xác số phép toán ghép, nhưng biết nó có bậc tuyến tính.

### 8.1. Không tự động thay đổi dấu bất đẳng thức

Nếu biết:

\[
T(n)\leq F(n)
\]

và chứng minh \(F(n)=O(g(n))\), ta suy ra \(T(n)=O(g(n))\).

Nếu biết:

\[
T(n)\geq G(n)
\]

và chứng minh \(G(n)=\Omega(g(n))\), ta suy ra \(T(n)=\Omega(g(n))\).

Không được đổi chiều chỉ vì muốn có kết luận chặt. Muốn có cận dưới, cần một lập luận độc lập cho cận dưới. Muốn có cận trên, cần một lập luận độc lập cho cận trên.

## 9. Giải bất đẳng thức truy hồi bằng thế lặp

Thế lặp là cách thay một bất đẳng thức bằng chính bất đẳng thức đó ở kích thước nhỏ hơn, rồi tiếp tục cho đến điều kiện cơ sở.

Xét:

\[
T(n)\leq T(n/2)+c
\]

với \(n\) là lũy thừa của 2 và \(T(1)\leq d\).

Thế một lần:

\[
T(n)\leq T(n/4)+2c
\]

Thế k lần:

\[
T(n)\leq T(n/2^k)+kc
\]

Chọn \(k=\log_2 n\), ta được:

\[
T(n)\leq T(1)+c\log_2 n
\]

Suy ra:

\[
T(n)=O(\log n)
\]

Nếu thay dấu \(\leq\) bằng \(\geq\), cùng cách khai triển cho một cận dưới:

\[
T(n)=\Omega(\log n)
\]

Nếu có cả hai phía với hằng số dương, ta kết luận \(\Theta(\log n)\).

### 9.1. Thế lặp với chi phí tăng theo n

Xét:

\[
T(n)\leq 2T(n/2)+cn
\]

Sau k lần thế:

\[
T(n)\leq 2^kT(n/2^k)+kcn
\]

Vì ở mỗi mức, số bài toán con tăng gấp đôi còn kích thước mỗi bài toán giảm một nửa, tổng chi phí ngoài tại một mức không vượt quá \(cn\). Có \(\Theta(\log n)\) mức, và tổng chi phí lá là \(O(n)\). Do đó:

\[
T(n)=O(n\log n)
\]

Để chứng minh cận dưới \(\Omega(n\log n)\), cần có một bất đẳng thức theo chiều ngược lại với chi phí tuyến tính dương ở mỗi mức, hoặc một lập luận trực tiếp cho thấy có \(\Theta(\log n)\) mức, mỗi mức tốn ít nhất \(\Omega(n)\).

## 10. Chứng minh bằng quy nạp và phương pháp thế

Sau khi đoán một cận, ta có thể chứng minh bằng quy nạp. Với bất đẳng thức truy hồi, phải chọn chiều quy nạp tương ứng.

### 10.1. Chứng minh cận trên

Giả sử:

\[
T(n)\leq 2T(n/2)+cn
\]

Giả sử n là lũy thừa của 2. Ta muốn chứng minh \(T(n)\leq Cn\log_2 n\) cho n đủ lớn.

Giả thuyết quy nạp:

\[
T(n/2)\leq C\frac n2\log_2(n/2)
\]

Thế vào truy hồi:

\[
\begin{aligned}
T(n)
&\leq 2C\frac n2\log_2(n/2)+cn\\
&=Cn(\log_2 n-1)+cn\\
&=Cn\log_2 n-(C-c)n
\end{aligned}
\]

Chọn \(C\geq c\), ta có:

\[
T(n)\leq Cn\log_2 n
\]

Cố định trường hợp cơ sở tại \(n=2\) (và các kích thước nhỏ hơn nếu cần); với \(n\geq4\), giả thuyết quy nạp áp dụng cho \(n/2\geq2\). Chọn C đủ lớn để bao phủ các trường hợp cơ sở, ta được \(T(n)=O(n\log n)\). Cách chọn điểm bắt đầu này tránh dùng biểu thức \(n\log n\) tại \(n=1\), nơi giá trị bằng 0.

### 10.2. Chứng minh cận dưới

Giả sử:

\[
T(n)\geq 2T(n/2)+c_1n
\]

với \(c_1>0\) và n là lũy thừa của 2. Muốn chứng minh \(T(n)\geq C_1n\log_2 n\), ta dùng giả thuyết quy nạp:

\[
T(n/2)\geq C_1\frac n2\log_2(n/2)
\]

Suy ra:

\[
\begin{aligned}
T(n)
&\geq C_1n(\log_2 n-1)+c_1n\\
&=C_1n\log_2 n+(c_1-C_1)n
\end{aligned}
\]

Chọn \(C_1\leq c_1\) và phù hợp với điều kiện cơ sở, ta được cận dưới:

\[
T(n)=\Omega(n\log n)
\]

Kết hợp cận trên và cận dưới cho kết luận \(\Theta(n\log n)\).

### 10.3. Vì sao hằng số quan trọng?

Trong chứng minh quy nạp, không thể bỏ qua các hằng số tùy ý. Một cận đúng về bậc có thể cần chọn C đủ lớn cho cận trên hoặc đủ nhỏ cho cận dưới.

Nếu phép thế tạo ra một hạng dư không có dấu mong muốn, hãy điều chỉnh giả thuyết bằng cách thêm hạng bậc thấp, chẳng hạn:

\[
T(n)\leq Cn\log n-Dn
\]

hoặc chọn một dạng cận phù hợp hơn. Đừng kết luận chứng minh thất bại chỉ vì một lựa chọn hằng số ban đầu chưa tốt.

## 11. Dùng cây đệ quy cho đẳng thức và bất đẳng thức

Cây đệ quy biểu diễn các lời gọi con ở mỗi tầng. Mỗi nút có chi phí tại chỗ; tổng chi phí là tổng chi phí của tất cả các nút.

Với đẳng thức truy hồi:

\[
T(n)=2T(n/2)+cn
\]

mỗi tầng có tổng chi phí chính xác \(cn\) trong mô hình đã chọn. Cây có \(\log_2 n\) tầng nội bộ, nên tổng chi phí nội bộ là \(cn\log_2 n\), cộng chi phí lá.

Với bất đẳng thức:

\[
T(n)\leq 2T(n/2)+cn
\]

ta chỉ biết chi phí thực tế không vượt quá chi phí mà cây cận trên mô tả. Tổng chi phí của cây cho ta một cận trên, không nhất thiết là chi phí thực tế.

Tương tự, nếu:

\[
T(n)\geq 2T(n/2)+c_1n
\]

thì cây mô tả một lượng công việc tối thiểu. Ta có thể dùng nó để chứng minh cận dưới.

### 11.1. Tính tổng theo tầng

Ở tầng i của cây chia đôi:

- Số nút là \(2^i\).
- Kích thước mỗi nút là \(n/2^i\).
- Chi phí tại mỗi nút có bậc \(n/2^i\).

Tổng chi phí tầng:

\[
2^i\cdot c\frac{n}{2^i}=cn
\]

Có \(\Theta(\log n)\) tầng nội bộ. Do đó, tổng chi phí có bậc \(n\log n\).

Khi làm việc với bất đẳng thức, thay đẳng thức ở bước tính chi phí tầng bằng dấu phù hợp. Không được dùng một cây cận trên để tuyên bố chi phí thực tế đạt đúng giá trị của cây.

## 12. Định lý Master và phạm vi áp dụng

Định lý Master thường được dùng cho truy hồi dạng:

\[
T(n)=aT(n/b)+f(n)
\]

với các giả định về số bài toán con, tỉ lệ giảm kích thước và hàm chi phí ngoài. Trong các phiên bản chuẩn, \(a\geq1\), \(b>1\), và các điều kiện chính quy hoặc điều kiện tăng trưởng phải được thỏa mãn theo từng trường hợp.

Nếu truy hồi có dạng tiệm cận:

\[
T(n)=aT(n/b)+\Theta(f(n))
\]

ta có thể áp dụng phiên bản định lý Master phù hợp để tìm bậc chặt.

Nếu chỉ có:

\[
T(n)\leq aT(n/b)+cf(n)
\]

thì có thể dùng lập luận cận trên tương ứng để chứng minh \(O\), nếu các điều kiện cần thiết được thỏa. Ta không được lấy kết quả \(\Theta\) của truy hồi bằng nhau rồi tự động áp dụng cho hàm T chỉ bị chặn ở một phía.

Tương tự, bất đẳng thức cận dưới chỉ hỗ trợ kết luận \(\Omega\).

### 12.1. Khi định lý Master không phù hợp

Cần dùng phương pháp khác nếu:

- Số bài toán con không cố định.
- Kích thước bài toán con không cùng một tỉ lệ.
- Có nhiều kích thước con khác nhau và không thể rút về dạng chuẩn.
- Chi phí ngoài không thỏa điều kiện của trường hợp Master đang dùng.
- Truy hồi có dạng giảm một đơn vị như \(T(n-1)+f(n)\).
- Chỉ biết một bất đẳng thức và muốn chứng minh phía còn thiếu.
- Điều kiện cơ sở, tính đơn điệu hoặc phép làm tròn chưa được xử lý.

Các công cụ thay thế gồm thế lặp, cây đệ quy, quy nạp, tổng hóa và các định lý truy hồi tổng quát hơn.

## 13. Trường hợp kích thước bài toán con không chia hết

Trong chương trình thực tế, n thường không phải lũy thừa của b. Vì vậy, ta có thể gặp:

\[
T(n)\leq T(\lfloor n/2\rfloor)+c
\]

hoặc:

\[
T(n)\leq 2T(\lceil n/2\rceil)+cn
\]

Phép làm tròn không nên bị bỏ qua một cách tùy tiện trong chứng minh. Tuy nhiên, với các cận tiệm cận thông thường, floor và ceiling thường chỉ làm thay đổi hằng số hoặc số hạng bậc thấp.

Một cách xử lý là chọn \(k=\lceil\log_2 n\rceil\). Sau k lần chia đôi bằng floor hoặc ceiling, kích thước bài toán con không vượt quá một hằng số. Khi đó, số tầng vẫn là \(O(\log n)\).

Nếu cần chứng minh chặt, hãy nêu điều kiện cơ sở cho mọi kích thước dưới một ngưỡng cố định và chọn hằng số đủ lớn để bao phủ phần làm tròn.

## 14. Truy hồi bất đẳng thức cho thời gian và bộ nhớ

Bất đẳng thức truy hồi không chỉ dùng cho thời gian. Ta cũng có thể mô tả bộ nhớ phụ của thuật toán đệ quy.

Ví dụ, nếu thuật toán xử lý một bài toán con kích thước \(n/2\) theo kiểu tuần tự và mỗi khung cần thêm một lượng bộ nhớ hằng số, bộ nhớ ngăn xếp có thể thỏa:

\[
S(n)\leq S(n/2)+c
\]

Thế lặp cho:

\[
S(n)=O(\log n)
\]

Nếu thuật toán gọi hai bài toán con đồng thời hoặc giữ kết quả của nhánh thứ nhất trong khi xử lý nhánh thứ hai, bộ nhớ có thể cần một truy hồi khác. Cần xác định rõ thứ tự gọi và dữ liệu nào còn sống trong từng thời điểm.

Đối với thuật toán chia để trị xử lý hai nhánh tuần tự, không phải lúc nào cũng cộng bộ nhớ hai nhánh như khi cộng thời gian. Bộ nhớ đỉnh phụ thuộc số vùng nhớ sống đồng thời, không phải tổng mọi vùng nhớ từng được cấp phát.

Vì vậy, khi lập truy hồi không gian, hãy xác định đại lượng là:

- Bộ nhớ ngăn xếp cực đại.
- Bộ nhớ phụ cực đại đang sống đồng thời.
- Tổng lượng cấp phát trong suốt quá trình.
- Bộ nhớ đầu ra, nếu được tính vào yêu cầu.

Các đại lượng này có thể có truy hồi khác nhau.

## 15. Quy trình chọn và giải đúng loại truy hồi

Khi phân tích một thuật toán đệ quy, hãy thực hiện theo trình tự:

1. **Xác định đại lượng cần đo.** Thời gian, số phép so sánh, bộ nhớ ngăn xếp, bộ nhớ phụ hay chi phí kỳ vọng.
2. **Xác định trường hợp phân tích.** Đầu vào cụ thể, xấu nhất, tốt nhất, trung bình hay kỳ vọng.
3. **Liệt kê lời gọi con.** Xác định số lượng và kích thước từng bài toán con.
4. **Đếm chi phí tại chỗ.** Bao gồm chia dữ liệu, ghép kết quả, kiểm tra điều kiện và cập nhật trạng thái.
5. **Chọn dấu phù hợp.** Dùng dấu bằng khi mô hình mô tả chính xác; dùng \(\leq\) cho cận trên và \(\geq\) cho cận dưới.
6. **Ghi điều kiện cơ sở.** Không để truy hồi thiếu giá trị ban đầu.
7. **Giải truy hồi.** Chọn thế lặp, cây đệ quy, quy nạp hoặc định lý phù hợp.
8. **Giữ đúng chiều suy luận.** Cận trên dẫn đến O; cận dưới dẫn đến \(\Omega\).
9. **Tìm phía còn thiếu.** Nếu cần \(\Theta\), chứng minh cả hai phía cùng bậc.
10. **Kiểm tra giả định.** Xem lại làm tròn, tính đơn điệu, kích thước dữ liệu và mô hình chi phí.

Khi trình bày, hãy ghi rõ kết luận là cận trên, cận dưới hay cận chặt. Một lời giải có thể đúng dù chưa xác định được \(\Theta\), miễn là không khẳng định vượt quá điều đã chứng minh.

## 16. Bài tập tự kiểm tra

### Bài 1: Đẳng thức truy hồi tuyến tính

Cho:

\[
T(0)=2,\qquad T(n)=T(n-1)+3
\]

Hãy giải truy hồi.

**Đáp án tham khảo:**

\[
T(n)=2+3n
\]

Do đó \(T(n)=\Theta(n)\).

### Bài 2: Cận trên một phía

Cho:

\[
T(1)=1,\qquad T(n)\leq T(n-1)+4
\]

Có thể kết luận điều gì?

**Đáp án tham khảo:** Thế lặp cho \(T(n)\leq 1+4(n-1)\), nên \(T(n)=O(n)\). Không đủ dữ kiện để kết luận \(\Theta(n)\), vì hàm hằng cũng có thể thỏa cận trên.

### Bài 3: Cận dưới một phía

Cho:

\[
T(1)=1,\qquad T(n)\geq T(n-1)+2
\]

Có thể kết luận điều gì?

**Đáp án tham khảo:** Thế lặp cho \(T(n)\geq 1+2(n-1)\), nên \(T(n)=\Omega(n)\). Không có cận trên nên chưa thể kết luận \(\Theta(n)\).

### Bài 4: Hai phía của truy hồi

Cho hai bất đẳng thức:

\[
T(n)\leq T(n-1)+c_2
\]

và:

\[
T(n)\geq T(n-1)+c_1
\]

với \(c_1,c_2>0\) và điều kiện cơ sở bị chặn. Kết luận bậc nào?

**Đáp án tham khảo:** Cận trên cho \(O(n)\), cận dưới cho \(\Omega(n)\). Kết hợp được \(T(n)=\Theta(n)\).

### Bài 5: Truy hồi chia đôi

Cho:

\[
T(1)=1,\qquad T(n)=2T(n/2)+n
\]

với n là lũy thừa của 2. Hãy giải bằng thế lặp.

**Đáp án tham khảo:** Sau k mức:

\[
T(n)=2^kT(n/2^k)+kn
\]

Chọn \(k=\log_2 n\), được \(T(n)=n+n\log_2 n=\Theta(n\log n)\).

### Bài 6: Bất đẳng thức chia đôi

Cho:

\[
T(n)\leq 2T(n/2)+cn
\]

Có thể kết luận \(\Theta(n\log n)\) không?

**Đáp án tham khảo:** Không. Ta chỉ có thể kết luận \(O(n\log n)\) từ cận trên. Cần thêm cận dưới tương ứng để kết luận \(\Theta(n\log n)\).

### Bài 7: Phân biệt thời gian và không gian

Một thuật toán gọi hai bài toán con kích thước n/2 tuần tự. Thời gian cộng chi phí hai nhánh, nhưng bộ nhớ đỉnh có nhất thiết bằng tổng bộ nhớ hai nhánh không?

**Đáp án tham khảo:** Không. Nếu nhánh thứ nhất kết thúc và giải phóng vùng nhớ trước khi nhánh thứ hai chạy, bộ nhớ đỉnh có thể chỉ gồm khung hiện tại, dữ liệu đang giữ và bộ nhớ của một nhánh con. Phải lập mô hình vùng nhớ sống đồng thời.

### Bài 8: Chọn dấu bất đẳng thức

Một thuật toán thực hiện không quá ba lời gọi con, mỗi lời gọi có kích thước không vượt quá n/2, và chi phí tại chỗ không vượt quá cn. Nên lập loại truy hồi nào cho cận xấu nhất?

**Đáp án tham khảo:** Có thể lập một cận trên dạng:

\[
W(n)\leq 3W(\lceil n/2\rceil)+cn
\]

kèm điều kiện cơ sở. Đây là cận trên; không thể xem nó là đẳng thức nếu thuật toán không phải lúc nào cũng tạo đủ ba bài toán con kích thước cực đại.

## 17. Ghi nhớ

Đẳng thức truy hồi mô tả chi phí theo một mô hình chính xác hoặc một mô tả tiệm cận đã nêu rõ. Bất đẳng thức truy hồi chỉ cung cấp một phía của quan hệ: dấu \(\leq\) hỗ trợ chứng minh cận trên \(O\), còn dấu \(\geq\) hỗ trợ chứng minh cận dưới \(\Omega\). Một phía không đủ để kết luận cận chặt \(\Theta\).

Hãy xác định đúng đại lượng đang đo, trường hợp phân tích, số lượng và kích thước bài toán con, chi phí tại chỗ và điều kiện cơ sở trước khi lập truy hồi. Khi giải, giữ nguyên chiều bất đẳng thức, xử lý hằng số và phép làm tròn, rồi tìm thêm phía còn thiếu nếu cần kết luận \(\Theta\).
