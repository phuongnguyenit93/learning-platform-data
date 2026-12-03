# Biến chỉ báo và kỹ thuật đếm bằng tổng chỉ báo

Trong phân tích thuật toán, ta thường cần tính kỳ vọng của một số lượng. Biến chỉ báo nhận giá trị 1 nếu sự kiện xảy ra và 0 nếu không. Nhờ tính tuyến tính của kỳ vọng, số sự kiện kỳ vọng bằng tổng xác suất của từng sự kiện.

Trước khi tính, cần nêu mô hình xác suất: đầu vào có được chọn ngẫu nhiên không, thuật toán có tự dùng bit ngẫu nhiên không, và các lựa chọn có độc lập hay không. Xác suất của một sự kiện chỉ có ý nghĩa khi nguồn ngẫu nhiên và phân phối đã được xác định.

## 1. Định nghĩa

Cho sự kiện \(A\). Biến chỉ báo:

\[
I_A=
\begin{cases}
1,& A\text{ xảy ra},\\
0,& A\text{ không xảy ra}.
\end{cases}
\]

Vì vậy:

\[
\mathbb E[I_A]=\Pr(A).
\]

## 2. Tổng chỉ báo

Với các sự kiện \(A_1,\ldots,A_r\), đặt \(X_i=\mathbf{1}_{A_i}\). Số sự kiện xảy ra là:

\[
X=\sum_{i=1}^{r}X_i.
\]

Theo tính tuyến tính:

\[
\boxed{\mathbb E[X]=\sum_{i=1}^{r}\Pr(A_i)}.
\]

Đẳng thức này không yêu cầu các sự kiện độc lập. Nếu nhiều sự kiện cùng xảy ra, tổng chỉ báo đếm tất cả chúng; nó khác với chỉ báo của hợp các sự kiện.

## 3. Ví dụ: số nghịch thế

Với hoán vị đều của \(n\) khóa phân biệt, đặt \(X_{ij}=1\) nếu \(i<j\) và \(\pi_i>\pi_j\). Mỗi cặp có xác suất nghịch thế bằng \(1/2\), và có \(\binom n2\) cặp. Do đó:

Theo định nghĩa, tổng số nghịch thế là I = sum_{0 <= i < j < n} X_ij.

\[
\mathbb E[I]=\binom n2\frac12=\frac{n(n-1)}4.
\]

Insertion sort có thời gian \(\Theta(n+I)\), nên thời gian kỳ vọng trên phân phối hoán vị đều là \(\Theta(n^2)\).

## 4. Ví dụ: điểm cố định

Với hoán vị đều, \(X_i=1\) nếu \(\pi(i)=i\). Mỗi vị trí có xác suất \(1/n\) là điểm cố định. Số điểm cố định \(F=\sum_iX_i\), nên:

\[
\mathbb E[F]=\sum_{i=1}^{n}\frac1n=1.
\]

## 5. Ví dụ: số hộp được chiếm

Ném độc lập \(n\) quả bóng vào \(m\) hộp, mỗi hộp được chọn đều. Đặt \(X_j=1\) nếu hộp \(j\) không rỗng. Gọi Y = sum_{j=1}^{m} X_j là số hộp được chiếm. Xác suất hộp \(j\) rỗng là \((1-1/m)^n\), do đó:

\[
\mathbb E\left[\sum_{j=1}^{m}X_j\right]
=
m\left(1-\left(1-\frac1m\right)^n\right).
\]

Các chỉ báo hộp không độc lập, nhưng công thức kỳ vọng vẫn đúng.

## 6. Ví dụ: va chạm trong bảng băm

Nếu \(n\) khóa được băm độc lập và đều vào \(m\) bucket, mỗi cặp khóa va chạm với xác suất \(1/m\). Số cặp va chạm \(C\) có kỳ vọng:

\[
\mathbb E[C]=\binom n2\frac1m.
\]

Đây là kỳ vọng số cặp va chạm, không phải xác suất có ít nhất một va chạm.

Biến C đếm từng cặp khóa cùng bucket, vì vậy một kết quả có ba khóa cùng bucket đóng góp ba cặp va chạm.

Nếu các khóa được gán bucket độc lập và đều, với n <= m, xác suất không có va chạm là:

~~~text
P(C = 0) = product_{k=0}^{n-1} (1 - k/m)
P(C >= 1) = 1 - product_{k=0}^{n-1} (1 - k/m)
~~~

Công thức thứ hai tính xác suất có ít nhất một va chạm. Nó khác với E[C] = n(n-1)/(2m), vốn đếm trung bình số cặp va chạm. Nếu n > m, nguyên lý Dirichlet bảo đảm có ít nhất một va chạm.

## 7. Ví dụ: quicksort ngẫu nhiên

Với các khóa phân biệt có thứ hạng \(1,\ldots,n\), đặt \(X_{ij}=1\) nếu khóa hạng \(i<j\) được so sánh. Chúng được so sánh khi một trong hai là pivot đầu tiên được chọn trong đoạn thứ hạng từ \(i\) đến \(j\). Vì vậy:

\[
\Pr(X_{ij}=1)=\frac{2}{j-i+1}.
\]

Cộng trên mọi cặp:

Biến C là tổng các chỉ báo X_ij trên tất cả cặp thứ hạng i < j.

\[
\mathbb E[C]
=2\sum_{d=1}^{n-1}\frac{n-d}{d+1}
=2(n+1)H_n-4n
=\Theta(n\log n).
\]

Ở đây H_n = 1 + 1/2 + ... + 1/n là số điều hòa thứ n, có bậc Theta(log n).

Để rút gọn tổng, đặt k = d + 1:

~~~text
sum_{d=1}^{n-1} (n-d)/(d+1)
= sum_{k=2}^{n} (n+1-k)/k
= (n+1)(H_n-1) - (n-1)
= (n+1)H_n - 2n
~~~

Nhân hai vế với 2 thu được công thức kỳ vọng. Vì H_n = ln(n) + O(1), số phép so sánh kỳ vọng có bậc n log n.

## 8. Kỳ vọng và phương sai

Kỳ vọng của tổng không cần độc lập:

\[
\mathbb E\left[\sum_iX_i\right]=\sum_i\mathbb E[X_i].
\]

Phương sai của tổng có thêm hiệp phương sai:

\[
\operatorname{Var}\left(\sum_iX_i\right)
=
\sum_i\operatorname{Var}(X_i)
+
2\sum_{i<j}\operatorname{Cov}(X_i,X_j).
\]

Vì thế, không thể bỏ các số hạng hiệp phương sai nếu chưa chứng minh độc lập hoặc điều kiện tương đương. Kỳ vọng cũng không tự bảo đảm giá trị nằm gần kỳ vọng với xác suất cao.

Nếu X không âm, bất đẳng thức Markov cho:

~~~text
P(X >= a) <= E[X] / a, for a > 0
~~~

Đây là một cách chuyển cận kỳ vọng thành cận xác suất, nhưng thường chưa đủ mạnh để chứng minh tập trung cao. Muốn dùng Chernoff hoặc Hoeffding, cần kiểm tra các điều kiện tương ứng, thường liên quan đến tính độc lập hoặc cấu trúc phụ thuộc của các chỉ báo.

## 9. Tổng có trọng số

Nếu sự kiện \(A_i\) gây chi phí cố định \(w_i\), đặt \(X_i=\mathbf{1}_{A_i}\). Tổng chi phí \(C=\sum_iw_iX_i\) có kỳ vọng:

\[
\mathbb E[C]=\sum_iw_i\Pr(A_i).
\]

Ví dụ, nếu mỗi lần sự kiện A_i xảy ra, thuật toán thực hiện w_i phép toán cố định, thì tổng số phép toán do các sự kiện đó gây ra có kỳ vọng bằng tổng w_i P(A_i). Đây là cách nối kỹ thuật chỉ báo trực tiếp với phân tích thời gian kỳ vọng.

## 10. Quy trình và lỗi thường gặp

1. Nêu nguồn ngẫu nhiên và phân phối.
2. Định nghĩa đại lượng cần đếm.
3. Chọn các sự kiện sao cho tổng chỉ báo bằng đúng đại lượng.
4. Tính xác suất từng sự kiện.
5. Cộng các xác suất để lấy kỳ vọng.
6. Nếu cần xác suất cao, phân tích thêm phương sai hoặc dùng bất đẳng thức tập trung.

Lỗi thường gặp là nhầm tổng chỉ báo với chỉ báo của hợp, giả định độc lập khi không cần, nhầm kỳ vọng số sự kiện với xác suất có ít nhất một sự kiện, hoặc tính phương sai mà bỏ qua hiệp phương sai.

## 11. Câu hỏi tự kiểm tra

1. Biến chỉ báo của sự kiện \(A\) nhận những giá trị nào?
2. Vì sao kỳ vọng của chỉ báo bằng xác suất sự kiện?
3. Vì sao tính tuyến tính của kỳ vọng không cần độc lập?
4. Kỳ vọng số nghịch thế của hoán vị đều là bao nhiêu?
5. Vì sao số điểm cố định kỳ vọng bằng 1?
6. Kỳ vọng số hộp được chiếm trong bài toán ném bóng là bao nhiêu?
7. Kỳ vọng số cặp va chạm khác xác suất có va chạm như thế nào?
8. Xác suất một cặp khóa được so sánh trong quicksort ngẫu nhiên là bao nhiêu?
9. Vì sao phương sai của tổng cần xét hiệp phương sai?

Biến chỉ báo biến việc đếm số lượng ngẫu nhiên thành phép cộng các biến 0–1. Chọn đúng sự kiện và dùng tính tuyến tính của kỳ vọng giúp phân tích nhiều đại lượng trong thuật toán mà không cần giả định độc lập giữa mọi sự kiện.

