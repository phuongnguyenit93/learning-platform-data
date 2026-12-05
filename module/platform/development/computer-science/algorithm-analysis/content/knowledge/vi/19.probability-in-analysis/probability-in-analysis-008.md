# Lấy mẫu có hoàn lại so với không hoàn lại

Trong phân tích xác suất của thuật toán, cách lấy mẫu ảnh hưởng trực tiếp đến phân phối xác suất, tính độc lập của các lần chọn, xác suất trùng lặp và chi phí thực hiện. **Lấy mẫu có hoàn lại** cho phép một phần tử được chọn nhiều lần; sau mỗi lần chọn, phần tử được đưa trở lại quần thể. **Lấy mẫu không hoàn lại** loại phần tử đã chọn khỏi các lần chọn tiếp theo, nên mỗi phần tử xuất hiện tối đa một lần.

Hai mô hình có thể có cùng giá trị kỳ vọng cho một đại lượng nhưng phương sai và xác suất của từng kết quả khác nhau. Vì vậy, không thể thay một mô hình bằng mô hình kia chỉ vì cả hai đều chọn ngẫu nhiên. Khi phân tích thuật toán, cần nêu rõ quần thể, số lần lấy, cách hoàn lại, thứ tự có được tính hay không và đại lượng đang đo.

Bài học này thuộc chương **Xác suất trong phân tích** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào mô hình xác suất của lấy mẫu có hoàn lại và không hoàn lại, các phân phối nhị thức và siêu bội, kỳ vọng, phương sai, xác suất trùng lặp, cùng ứng dụng trong thuật toán ngẫu nhiên và xử lý dữ liệu.

## 1. Mô hình quần thể và mẫu

Giả sử có một quần thể hữu hạn gồm \(N\) phần tử phân biệt:

\[
U=\{u_1,u_2,\ldots,u_N\}.
\]

Ta lấy \(n\) lần, với \(n\) là số mẫu cần thu thập. Một phần tử có thể mang thuộc tính đang quan tâm, chẳng hạn:

- Một bản ghi có nhãn lỗi hoặc không lỗi.
- Một cạnh thuộc một nhóm trọng số.
- Một khóa thuộc tập khóa cần truy vấn.
- Một khách hàng thuộc nhóm đã chuyển đổi hoặc chưa chuyển đổi.

Gọi \(K\) là số phần tử trong quần thể có thuộc tính “thành công”. Tỷ lệ thành công của quần thể là:

\[
p=\frac KN,\qquad 0\leq p\leq1.
\]

Ta quan tâm đến biến ngẫu nhiên \(X\), là số phần tử thành công trong mẫu gồm \(n\) lần lấy.

Hai mô hình cần phân biệt:

1. **Có hoàn lại:** sau mỗi lần lấy, phần tử được trả về quần thể. Mỗi lần lấy tiếp theo có lại đủ \(N\) phần tử.
2. **Không hoàn lại:** phần tử đã lấy bị loại khỏi quần thể của các lần lấy tiếp theo. Không thể chọn cùng một phần tử hai lần.

Trong cả hai mô hình, nếu mỗi phần tử ban đầu có cơ hội như nhau được chọn thì mẫu là ngẫu nhiên theo thiết kế đã nêu. Nhưng xác suất có điều kiện sau các lần lấy trước là khác nhau.

## 2. Lấy mẫu có hoàn lại

Ở mỗi lần lấy có hoàn lại:

- Quần thể vẫn có \(N\) phần tử.
- Xác suất chọn một phần tử cụ thể luôn là \(1/N\).
- Nếu các lần lấy dùng nguồn ngẫu nhiên độc lập, kết quả các lần lấy độc lập.
- Một phần tử có thể xuất hiện nhiều lần trong dãy kết quả.

Ví dụ, quần thể gồm bốn phần tử:

\[
U=\{A,B,C,D\}.
\]

Một chuỗi lấy mẫu hợp lệ có thể là:

~~~text
A, C, A, D, A
~~~

Phần tử \(A\) xuất hiện ba lần. Mỗi lần xuất hiện là một kết quả lấy riêng, dù chúng tham chiếu cùng một phần tử của quần thể.

Nếu xét một phần tử cụ thể \(u_j\), số lần nó được lấy trong \(n\) lần có hoàn lại tuân theo phân phối nhị thức với xác suất thành công \(1/N\):

\[
X_j\sim\operatorname{Binomial}\left(n,\frac1N\right).
\]

Do đó:

\[
\mathbb E[X_j]=\frac nN,
\qquad
\operatorname{Var}(X_j)=n\frac1N\left(1-\frac1N\right).
\]

## 3. Lấy mẫu không hoàn lại

Ở mỗi lần lấy không hoàn lại:

- Kích thước quần thể còn lại giảm một sau mỗi lần chọn.
- Một phần tử đã lấy không còn khả năng được chọn lại.
- Xác suất chọn một phần tử cụ thể ở lần sau phụ thuộc vào những gì đã được lấy.
- Mẫu gồm \(n\) phần tử phân biệt nếu \(n\leq N\).

Với cùng quần thể bốn phần tử, một mẫu không hoàn lại có thể là:

~~~text
A, C, D, B
~~~

Nhưng không thể là:

~~~text
A, C, A, D
~~~

vì \(A\) đã được chọn ở lần đầu.

Nếu chỉ quan tâm tập hợp phần tử được chọn và mọi tập con kích thước \(n\) có xác suất như nhau, đây là **mẫu ngẫu nhiên đơn không hoàn lại**. Nếu quan tâm cả thứ tự, ta có một mẫu có thứ tự gồm \(n\) phần tử phân biệt; mỗi dãy có thứ tự có xác suất \(1/(N)_n\), trong đó:

\[
(N)_n=N(N-1)\cdots(N-n+1)
\]

là giai thừa giảm.

Không hoàn lại yêu cầu \(n\leq N\). Nếu cần lấy nhiều hơn \(N\) lần, phải đổi mô hình hoặc chia thành nhiều đợt có hoàn lại.

## 4. Xác suất có điều kiện và tính độc lập

Giả sử quần thể có \(K\) phần tử thành công trong \(N\) phần tử.

### 4.1. Có hoàn lại

Xác suất một lần lấy thành công luôn là:

\[
\Pr(\text{thành công ở lần }i)=\frac KN=p.
\]

Ngay cả khi lần trước thành công hay thất bại, tỷ lệ thành công của quần thể không đổi. Với cách lấy độc lập:

\[
\Pr(A_i\cap A_j)=\Pr(A_i)\Pr(A_j)
\]

cho hai biến cố ở hai lần lấy khác nhau.

### 4.2. Không hoàn lại

Nếu lần đầu lấy được phần tử thành công, lần thứ hai có xác suất thành công:

\[
\frac{K-1}{N-1}.
\]

Nếu lần đầu lấy phần tử thất bại, lần thứ hai có xác suất thành công:

\[
\frac K{N-1}.
\]

Xác suất ở lần sau thay đổi theo kết quả trước. Vì vậy các chỉ báo thành công theo từng lượt lấy không độc lập.

Tuy nhiên, xác suất biên của mỗi lượt vẫn là \(K/N\), nếu mọi vị trí trong thứ tự mẫu đều đối xứng. Do đó, số thành công kỳ vọng trong \(n\) lần lấy không hoàn lại vẫn là \(nK/N\), dù phân phối và phương sai khác mô hình có hoàn lại.

## 5. Phân phối nhị thức khi lấy có hoàn lại

Gọi \(X\) là số lần lấy được phần tử thành công trong \(n\) lần lấy có hoàn lại. Mỗi lần lấy là một phép thử Bernoulli độc lập với xác suất thành công \(p=K/N\).

Do đó:

\[
\boxed{X\sim\operatorname{Binomial}(n,p).}
\]

Xác suất có đúng \(x\) lần thành công:

\[
\boxed{
\Pr(X=x)=
\binom nx p^x(1-p)^{n-x},
\quad x=0,1,\ldots,n.
}
\]

Trong đó:

\[
\binom nx=\frac{n!}{x!(n-x)!}
\]

là số cách chọn \(x\) vị trí thành công trong \(n\) lần lấy.

Kỳ vọng và phương sai:

\[
\boxed{\mathbb E[X]=np}
\]

và:

\[
\boxed{\operatorname{Var}(X)=np(1-p).}
\]

Kỳ vọng có thể được suy ra bằng cách đặt \(I_i=1\) nếu lần \(i\) thành công và \(I_i=0\) nếu thất bại:

\[
X=\sum_{i=1}^{n}I_i.
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb E[X]=\sum_{i=1}^{n}\mathbb E[I_i]
=np.
\]

Do các chỉ báo độc lập, phương sai của tổng bằng tổng phương sai:

\[
\operatorname{Var}(X)
=\sum_{i=1}^{n}p(1-p)
=np(1-p).
\]

## 6. Phân phối siêu bội khi lấy không hoàn lại

Với lấy mẫu ngẫu nhiên đơn không hoàn lại, để có đúng \(x\) phần tử thành công:

- Chọn \(x\) phần tử trong \(K\) phần tử thành công.
- Chọn \(n-x\) phần tử trong \(N-K\) phần tử còn lại.
- Tổng số tập con kích thước \(n\) là \(\binom Nn\).

Vì vậy:

\[
\boxed{
\Pr(X=x)=
\frac{\binom Kx\binom{N-K}{n-x}}{\binom Nn}.
}
\]

Đây là **phân phối siêu bội**:

\[
X\sim\operatorname{Hypergeometric}(N,K,n).
\]

Giá trị \(x\) hợp lệ phải thỏa:

\[
\max(0,n-(N-K))\leq x\leq\min(n,K).
\]

Kỳ vọng:

\[
\boxed{\mathbb E[X]=n\frac KN=np.}
\]

Phương sai:

\[
\boxed{
\operatorname{Var}(X)
=np(1-p)\frac{N-n}{N-1}
}
\]

khi \(N>1\). Hệ số:

\[
\frac{N-n}{N-1}
\]

được gọi là hệ số hiệu chỉnh quần thể hữu hạn trong biểu thức phương sai này.

Với \(n=N\), mẫu chứa toàn bộ quần thể, nên \(X=K\) chắc chắn và phương sai bằng 0. Công thức trên cũng cho kết quả 0.

## 7. Vì sao phương sai không hoàn lại nhỏ hơn?

Trong lấy mẫu có hoàn lại, các lượt lấy độc lập. Một kết quả thành công không làm giảm cơ hội thành công ở lượt sau.

Trong lấy mẫu không hoàn lại, nếu đã lấy được một phần tử thành công, số phần tử thành công còn lại giảm. Điều này tạo ra phụ thuộc âm giữa các lượt lấy và làm tổng số thành công ít biến động hơn.

Với \(0<n<N\), hệ số:

\[
\frac{N-n}{N-1}<1.
\]

Vì thế:

\[
\operatorname{Var}_{\mathrm{without}}(X)
<
\operatorname{Var}_{\mathrm{with}}(X)
\]

khi \(0<p<1\).

Đây là lý do mẫu không hoàn lại thường cho ước lượng tỷ lệ trong quần thể hữu hạn chính xác hơn với cùng kích thước mẫu, nếu thiết kế lấy mẫu là ngẫu nhiên đơn và các điều kiện khác giống nhau.

## 8. Ví dụ: hai phần tử đỏ trong bốn phần tử

Giả sử quần thể có:

~~~text
Đỏ, Đỏ, Xanh, Xanh
~~~

Ta lấy \(n=2\) lần và đặt \(X\) là số phần tử đỏ được lấy. Khi đó:

\[
N=4,\quad K=2,\quad p=\frac12.
\]

### 8.1. Có hoàn lại

Mỗi lần lấy có xác suất đỏ bằng \(1/2\), độc lập:

\[
\Pr(X=2)=\left(\frac12\right)^2=\frac14.
\]

\[
\Pr(X=0)=\left(\frac12\right)^2=\frac14.
\]

\[
\Pr(X=1)=2\cdot\frac12\cdot\frac12=\frac12.
\]

Kỳ vọng:

\[
\mathbb E[X]=2\cdot\frac12=1.
\]

Phương sai:

\[
\operatorname{Var}(X)
=2\cdot\frac12\cdot\frac12
=\frac12.
\]

### 8.2. Không hoàn lại

Có \(\binom42=6\) tập con kích thước 2, đồng xác suất:

- Chọn cả hai đỏ: 1 cách.
- Chọn cả hai xanh: 1 cách.
- Chọn một đỏ và một xanh: 4 cách.

Do đó:

\[
\Pr(X=2)=\frac16,\quad
\Pr(X=0)=\frac16,\quad
\Pr(X=1)=\frac46=\frac23.
\]

Kỳ vọng:

\[
\mathbb E[X]=2\cdot\frac24=1.
\]

Phương sai:

\[
\operatorname{Var}(X)
=2\cdot\frac12\cdot\frac12
\cdot\frac{4-2}{4-1}
=\frac13.
\]

Hai mô hình có cùng kỳ vọng là 1, nhưng xác suất lấy hai phần tử cùng màu và phương sai khác nhau. Không thể suy ra hai phân phối giống nhau chỉ từ việc kỳ vọng bằng nhau.

## 9. Xác suất một phần tử được chọn ít nhất một lần

Xét một phần tử cụ thể \(u\) trong quần thể.

### 9.1. Có hoàn lại

Mỗi lần lấy không chọn \(u\) với xác suất \(1-1/N\). Các lần lấy độc lập, nên xác suất \(u\) không xuất hiện trong cả \(n\) lần là:

\[
\left(1-\frac1N\right)^n.
\]

Vì vậy:

\[
\boxed{
\Pr(u\text{ xuất hiện ít nhất một lần})
=1-\left(1-\frac1N\right)^n.
}
\]

### 9.2. Không hoàn lại

Nếu \(n\leq N\), mỗi tập con kích thước \(n\) đồng xác suất. Xác suất không chọn \(u\) là:

\[
\frac{\binom{N-1}{n}}{\binom Nn}
=\frac{N-n}{N}.
\]

Do đó:

\[
\boxed{
\Pr(u\text{ được chọn})=\frac nN.
}
\]

Xác suất này đúng vì trong mẫu không hoàn lại, mỗi phần tử có xác suất biên \(n/N\) được xuất hiện.

## 10. Số phần tử phân biệt kỳ vọng trong mẫu có hoàn lại

Khi lấy có hoàn lại, số lần lấy là \(n\), nhưng số phần tử phân biệt có thể nhỏ hơn \(n\) do trùng lặp.

Đặt \(D\) là số phần tử phân biệt xuất hiện. Với mỗi phần tử \(u_j\), đặt:

\[
I_j=
\begin{cases}
1,&u_j\text{ xuất hiện ít nhất một lần},\\
0,&\text{ngược lại}.
\end{cases}
\]

Khi đó:

\[
D=\sum_{j=1}^{N}I_j.
\]

Theo tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
\mathbb E[D]
&=\sum_{j=1}^{N}\Pr(I_j=1)\\
&=N\left[1-\left(1-\frac1N\right)^n\right].
\end{aligned}
\]

Vậy:

\[
\boxed{
\mathbb E[D]
=N\left[1-\left(1-\frac1N\right)^n\right].
}
\]

Với \(n\) nhỏ so với \(N\), số phần tử phân biệt kỳ vọng gần \(n\). Khi \(n\) tăng, số lần trùng lặp tăng và \(\mathbb E[D]\) tiến gần \(N\).

Với lấy mẫu không hoàn lại:

\[
D=n
\]

chắc chắn, nên \(\mathbb E[D]=n\).

## 11. Xác suất có ít nhất một lần trùng lặp

Với \(n\) lần lấy có hoàn lại từ \(N\) phần tử đồng xác suất, giả sử \(n\leq N\). Xác suất không có phần tử nào lặp:

\[
\Pr(\text{không trùng})
=\frac{N}{N}\cdot\frac{N-1}{N}
\cdots\frac{N-n+1}{N}.
\]

Do đó:

\[
\boxed{
\Pr(\text{không trùng})
=\frac{(N)_n}{N^n}.
}
\]

Xác suất có ít nhất một lần trùng:

\[
\boxed{
\Pr(\text{có trùng})
=1-\frac{(N)_n}{N^n}.
}
\]

Nếu \(n>N\), chắc chắn có trùng theo nguyên lý Dirichlet.

Khi \(n\) nhỏ so với \(N\), có thể dùng xấp xỉ:

\[
\Pr(\text{có trùng})
\approx 1-\exp\left(-\frac{n(n-1)}{2N}\right).
\]

Nếu xác suất trùng còn nhỏ, khai triển gần đúng hơn:

\[
\Pr(\text{có trùng})
\approx\frac{n(n-1)}{2N}.
\]

Đây là dạng nghịch lý ngày sinh. Nó cho thấy chỉ cần cỡ \(\sqrt N\) lần lấy đã có thể tạo xác suất trùng đáng kể, dù quần thể có \(N\) phần tử lớn.

Với lấy mẫu không hoàn lại, xác suất trùng bằng 0 theo định nghĩa.

## 12. Bài toán thu thập phiếu (coupon collector)

Một ứng dụng quan trọng của lấy mẫu có hoàn lại là bài toán thu thập phiếu. Mỗi lần lấy độc lập, ta chọn đều một trong \(N\) loại. Mục tiêu là đã thấy đủ cả \(N\) loại.

Khi đã thu được \(k\) loại khác nhau, xác suất lần tiếp theo là loại mới bằng:

\[
\frac{N-k}{N}.
\]

Số lần lấy kỳ vọng để nhận được loại mới tiếp theo là:

\[
\frac{N}{N-k}.
\]

Đặt \(X_k\) là số lần chờ để tăng số loại đã thu thập từ \(k\) lên \(k+1\). Theo tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
\mathbb E[T]
&=\sum_{k=0}^{N-1}\mathbb E[X_k]\\
&=\sum_{k=0}^{N-1}\frac{N}{N-k}\\
&=N\sum_{j=1}^{N}\frac1j.
\end{aligned}
\]

Đặt số điều hòa:

\[
H_N=\sum_{j=1}^{N}\frac1j.
\]

Ta có:

\[
\boxed{\mathbb E[T]=NH_N=\Theta(N\log N).}
\]

Với lấy mẫu không hoàn lại từ đúng \(N\) loại và lấy đủ \(N\) phần tử, số lần lấy là chính xác \(N\). Khác biệt này rất lớn: lấy có hoàn lại có thể lặp lại nhiều loại đã thấy, còn lấy không hoàn lại bảo đảm mỗi lần cung cấp một phần tử mới.

Nếu chỉ cần thu thập \(k<N\) loại, công thức kỳ vọng tương ứng là:

\[
\mathbb E[T_k]
=N(H_N-H_{N-k}).
\]

## 13. Xấp xỉ nhị thức cho siêu bội

Phân phối siêu bội mô tả chính xác số thành công trong mẫu không hoàn lại. Khi quần thể lớn và mẫu chiếm tỷ lệ nhỏ, phụ thuộc giữa các lần lấy yếu hơn; phân phối nhị thức có thể là xấp xỉ hữu ích.

Hai phân phối có cùng kỳ vọng:

\[
\mathbb E[X]=np.
\]

Nhưng phương sai khác:

\[
\operatorname{Var}_{\mathrm{with}}(X)=np(1-p),
\]

\[
\operatorname{Var}_{\mathrm{without}}(X)
=np(1-p)\frac{N-n}{N-1}.
\]

Nếu \(n/N\) rất nhỏ, hệ số hiệu chỉnh gần 1:

\[
\frac{N-n}{N-1}\approx1.
\]

Khi đó phân phối nhị thức có thể xấp xỉ siêu bội cho các phép tính thực tế. Nếu mẫu chiếm phần đáng kể của quần thể, hệ số hiệu chỉnh không thể bỏ qua.

Quy tắc “mẫu nhỏ hơn khoảng 5% quần thể” đôi khi được dùng như một hướng dẫn thực hành để coi các lượt lấy gần độc lập; đây là quy ước gần đúng, không phải định lý phổ quát. Độ chính xác cần thiết và dạng đại lượng đang ước lượng có thể đòi hỏi điều kiện chặt hơn.

## 14. Ước lượng trung bình của quần thể

Giả sử mỗi phần tử \(u_i\) có một giá trị cố định \(y_i\). Trung bình quần thể:

\[
\mu=\frac1N\sum_{i=1}^{N}y_i.
\]

Ta lấy \(n\) mẫu và dùng trung bình mẫu:

\[
\overline Y=\frac1n\sum_{j=1}^{n}Y_j.
\]

### 14.1. Có hoàn lại

Các \(Y_j\) độc lập và cùng phân phối đều trên quần thể. Nếu phương sai của một lần lấy là:

\[
\sigma_N^2=\frac1N\sum_{i=1}^{N}(y_i-\mu)^2,
\]

thì:

\[
\mathbb E[\overline Y]=\mu,
\qquad
\operatorname{Var}(\overline Y)=\frac{\sigma_N^2}{n}.
\]

### 14.2. Không hoàn lại

Đặt phương sai quần thể theo quy ước mẫu hữu hạn:

\[
S^2=\frac1{N-1}\sum_{i=1}^{N}(y_i-\mu)^2.
\]

Với mẫu ngẫu nhiên đơn không hoàn lại:

\[
\mathbb E[\overline Y]=\mu
\]

và:

\[
\boxed{
\operatorname{Var}(\overline Y)
=\left(1-\frac nN\right)\frac{S^2}{n}.
}
\]

Hệ số:

\[
1-\frac nN
\]

là hiệu chỉnh quần thể hữu hạn (finite population correction) theo quy ước phương sai \(S^2\) ở trên.

Khi lấy toàn bộ quần thể, \(n=N\), trung bình mẫu bằng đúng trung bình quần thể và phương sai bằng 0. Khi \(n\ll N\), hiệu chỉnh gần 1.

## 15. Chọn mẫu trong thuật toán ngẫu nhiên

Trong thuật toán, lấy mẫu có thể được dùng để:

- Ước lượng một thống kê mà không quét toàn bộ dữ liệu.
- Chọn ứng viên cho pivot hoặc cấu trúc phân hoạch.
- Kiểm tra ngẫu nhiên một phần ràng buộc.
- Lấy tập con để huấn luyện, thử nghiệm hoặc đánh giá.
- Chọn một số cạnh, đỉnh hoặc bản ghi để khảo sát.

Mô hình phải phù hợp với câu hỏi.

Nếu muốn mỗi lần chọn là một thử nghiệm độc lập từ cùng phân phối, dùng lấy có hoàn lại. Nếu muốn một tập con gồm các phần tử khác nhau, dùng lấy không hoàn lại.

Ví dụ, khi chọn 100 bản ghi để kiểm tra:

- Có hoàn lại: một bản ghi có thể được kiểm tra nhiều lần và một số bản ghi có thể không xuất hiện.
- Không hoàn lại: có đúng 100 bản ghi phân biệt nếu quần thể có ít nhất 100 bản ghi.

Nếu kết quả kiểm tra một bản ghi là cố định, lấy có hoàn lại không tạo thêm thông tin mới khi chọn lại cùng bản ghi. Điều đó có thể làm giảm số mẫu phân biệt thực tế.

## 16. Chọn mẫu có hoàn lại bằng chỉ số ngẫu nhiên

Nếu mảng có \(N\) phần tử và hỗ trợ truy cập ngẫu nhiên:

~~~text
SAMPLE-WITH-REPLACEMENT(A, n):
    result = empty list
    repeat n times:
        j = RANDOM-INTEGER(0, length(A) - 1)
        append A[j] to result
    return result
~~~

Nếu bộ sinh số ngẫu nhiên chọn đều mỗi chỉ số, mỗi lượt có xác suất \(1/N\). Với bộ sinh độc lập, các lượt lấy độc lập.

Thời gian:

\[
T(n)=O(n)
\]

và bộ nhớ danh sách kết quả:

\[
S(n)=O(n).
\]

Nếu chỉ cần xử lý từng mẫu rồi bỏ đi, có thể giảm bộ nhớ phụ xuống \(O(1)\), không tính bộ nhớ của dữ liệu đầu vào.

## 17. Chọn mẫu không hoàn lại bằng Fisher-Yates một phần

Nếu mảng có thể thay đổi thứ tự, Fisher-Yates một phần chọn \(n\) phần tử phân biệt:

~~~text
PARTIAL-FISHER-YATES(A, n):
    N = length(A)
    for i = 0 to n - 1:
        j = RANDOM-INTEGER(i, N - 1)
        swap(A[i], A[j])
    return A[0 .. n - 1]
~~~

Ở bước \(i\), thuật toán chọn đều một vị trí trong phần chưa chọn \([i,N-1]\), đưa phần tử đó vào vị trí \(i\). Sau bước này, phần tử tại vị trí \(i\) không được xét lại.

Số lựa chọn có thể có theo thứ tự là:

\[
N(N-1)\cdots(N-n+1)=(N)_n.
\]

Mỗi dãy có thứ tự được tạo với xác suất:

\[
\frac1N\cdot\frac1{N-1}\cdots\frac1{N-n+1}
=\frac1{(N)_n}.
\]

Vì vậy, mọi dãy \(n\) phần tử phân biệt có thứ tự đều đồng xác suất. Khi bỏ thứ tự, mọi tập con kích thước \(n\) cũng đồng xác suất.

Thuật toán dùng \(O(n)\) lần chọn ngẫu nhiên và hoán đổi, nhưng thường thay đổi mảng đầu vào. Nếu phải giữ nguyên mảng, có thể sao chép mảng trước, làm tăng bộ nhớ lên \(O(N)\), hoặc dùng reservoir sampling nếu dữ liệu đến theo luồng.

## 18. Reservoir sampling cho luồng dữ liệu

Khi dữ liệu quá lớn hoặc chỉ đọc được một lượt, không thể lưu toàn bộ mảng rồi hoán đổi. Reservoir sampling chọn một mẫu không hoàn lại kích thước \(k\) từ luồng có \(N\) phần tử chưa biết trước.

Thuật toán Reservoir Sampling (Algorithm R):

~~~text
RESERVOIR-SAMPLE(stream, k):
    R = first k elements of stream

    for i = k to N - 1:
        j = RANDOM-INTEGER(0, i)
        if j < k:
            R[j] = next stream element

    return R
~~~

Ở bước xử lý phần tử thứ \(i+1\), thuật toán chọn một số nguyên đều trong \([0,i]\). Nếu \(j<k\), phần tử mới thay thế phần tử đang ở vị trí \(j\) trong reservoir.

### 18.1. Vì sao mỗi phần tử có xác suất được giữ bằng \(k/N\)?

Xét một phần tử ở vị trí \(t\), với \(t\geq k\). Khi nó đến:

\[
\Pr(\text{được đưa vào reservoir})=\frac{k}{t+1}.
\]

Sau đó, để phần tử này còn ở reservoir đến cuối luồng, nó không được thay thế ở các bước tiếp theo.

Ở bước xử lý phần tử \(i+1\), với \(i>t\), xác suất phần tử đang có trong reservoir không bị thay thế là:

\[
1-\frac1{i+1}=\frac i{i+1},
\]

vì có đúng một lựa chọn chỉ số làm thay thế vị trí đang chứa nó.

Do đó:

\[
\begin{aligned}
\Pr(t\text{ còn trong mẫu cuối})
&=\frac{k}{t+1}
\prod_{i=t+1}^{N-1}\frac{i}{i+1}\\
&=\frac{k}{t+1}\cdot\frac{t+1}{N}\\
&=\frac{k}{N}.
\end{aligned}
\]

Các phần tử trong \(k\) vị trí ban đầu cũng có xác suất cuối cùng bằng \(k/N\), do mỗi phần tử ban đầu có thể bị thay thế qua các bước với cùng cơ chế đối xứng.

Thuật toán tạo mẫu ngẫu nhiên đơn không hoàn lại. Thời gian là \(O(N)\), bộ nhớ phụ là \(O(k)\), và chỉ cần một lượt đọc luồng.

## 19. Lấy mẫu lặp lại đến khi đủ phần tử phân biệt

Một cách đơn giản để lấy \(n\) phần tử không hoàn lại là:

1. Lấy một phần tử ngẫu nhiên có hoàn lại.
2. Nếu phần tử chưa xuất hiện, thêm vào tập kết quả.
3. Nếu đã xuất hiện, bỏ lượt lấy và thử lại.
4. Dừng khi có đủ \(n\) phần tử phân biệt.

Cách này đúng nếu mỗi lượt lấy đều và ta chỉ chấp nhận phần tử chưa có. Nhưng chi phí có thể lớn khi \(n\) gần \(N\).

Khi đã có \(k\) phần tử phân biệt, xác suất lượt tiếp theo tạo phần tử mới là:

\[
\frac{N-k}{N}.
\]

Số lần thử kỳ vọng để có phần tử mới tiếp theo là:

\[
\frac{N}{N-k}.
\]

Tổng số lần thử kỳ vọng để thu được \(n\) phần tử phân biệt:

\[
\mathbb E[T_n]
=\sum_{k=0}^{n-1}\frac{N}{N-k}
=N(H_N-H_{N-n}).
\]

Nếu \(n\) nhỏ so với \(N\), chi phí gần \(n\). Nếu \(n=N\), chi phí trở thành \(NH_N=\Theta(N\log N)\).

Để lấy một mẫu lớn hoặc lấy gần toàn bộ quần thể, Fisher-Yates một phần hoặc thuật toán chuyên dụng thường hiệu quả hơn việc thử lại và loại trùng.

## 20. Chi phí bộ nhớ và cấu trúc dữ liệu chống trùng

Lấy có hoàn lại có thể xuất kết quả trực tiếp từng lượt; nếu cần lưu toàn bộ dãy, bộ nhớ là \(O(n)\).

Lấy không hoàn lại cần bảo đảm không chọn trùng. Các lựa chọn:

- Mảng hoán vị hoặc Fisher-Yates: thường cần quyền truy cập và có thể thay đổi mảng.
- Reservoir sampling: \(O(k)\) bộ nhớ cho mẫu kích thước \(k\), phù hợp luồng dữ liệu.
- Hash set: lưu các phần tử đã chọn, kiểm tra trùng kỳ vọng \(O(1)\) mỗi lần; chi phí bộ nhớ \(O(k)\).
- Bitmap: phù hợp khi miền phần tử là các chỉ số nguyên có giới hạn, cần \(O(N)\) bit.

Nếu dùng hash set và lấy lại cho đến khi đủ mẫu, tổng số lần thử kỳ vọng phải được tính riêng. Không thể chỉ ghi \(O(k)\) thao tác mà bỏ các lượt bị loại do trùng.

## 21. Lấy mẫu và ước lượng thời gian thuật toán

Giả sử một tập dữ liệu gồm \(N\) truy vấn, mỗi truy vấn có thời gian xử lý \(y_i\). Ta muốn ước lượng thời gian trung bình bằng cách lấy mẫu \(n\) truy vấn.

Nếu lấy có hoàn lại:

- Có thể đo cùng truy vấn nhiều lần.
- Kết quả phản ánh biến thiên giữa các lần chạy nếu thời gian có nhiễu ngẫu nhiên.
- Các phép đo độc lập chỉ khi môi trường và nguồn ngẫu nhiên được mô hình hóa phù hợp.

Nếu lấy không hoàn lại:

- Mỗi truy vấn trong tập được đo tối đa một lần.
- Mẫu phủ các truy vấn phân biệt tốt hơn khi \(n\) không quá nhỏ.
- Với quần thể hữu hạn và phép đo cố định, phương sai trung bình mẫu có hệ số hiệu chỉnh quần thể hữu hạn.

Nếu mục tiêu là đo nhiễu thời gian của cùng một tác vụ, lấy có hoàn lại hoặc lặp lại có chủ đích có thể phù hợp. Nếu mục tiêu là khảo sát các trường hợp đầu vào khác nhau, lấy không hoàn lại thường hợp lý hơn.

## 22. Lấy mẫu trong Quickselect và chọn pivot

Một thuật toán chọn pivot có thể lấy một số ứng viên ngẫu nhiên rồi dùng trung vị của chúng làm pivot.

Nếu chọn \(s\) vị trí có hoàn lại:

- Một vị trí có thể được chọn nhiều lần.
- Mẫu có thể có ít hơn \(s\) phần tử phân biệt.
- Các quan sát trùng không cung cấp thêm thông tin về vị trí khác.

Nếu chọn \(s\) vị trí không hoàn lại:

- Có đúng \(s\) vị trí phân biệt khi \(s\leq N\).
- Mẫu là một tập con ngẫu nhiên đơn nếu thuật toán chọn đều.
- Phân tích thứ hạng mẫu cần dùng mô hình siêu bội thay vì giả định các lượt độc lập.

Không hoàn lại thường phù hợp khi muốn khảo sát một tập con các phần tử khác nhau. Có hoàn lại vẫn có thể dùng trong một số thuật toán xác suất, nhưng phải đưa khả năng lặp vào phân tích chất lượng pivot.

## 23. Cận tập trung và xác suất lệch khỏi kỳ vọng

Để phân tích một thuật toán ngẫu nhiên, kỳ vọng chưa đủ nếu cần bảo đảm xác suất chạy quá chậm hoặc sai lệch lớn. Ta còn cần cận tập trung.

Với \(X\sim\operatorname{Binomial}(n,p)\), các bất đẳng thức Chernoff cho cận xác suất \(X\) lệch khỏi \(np\). Ví dụ, với \(0<\delta\leq1\):

\[
\Pr(X\geq(1+\delta)np)
\leq\exp\left(-\frac{\delta^2np}{3}\right).
\]

Với lấy mẫu không hoàn lại, các cận kiểu Hoeffding cũng áp dụng cho tổng các giá trị bị chặn; lấy mẫu không hoàn lại thường có mức tập trung ít nhất tương đương hoặc tốt hơn lấy độc lập trong các điều kiện phù hợp.

Nếu các giá trị trong quần thể nằm trong đoạn \([a,b]\), với mẫu ngẫu nhiên đơn không hoàn lại, một dạng cận Hoeffding là:

\[
\Pr(|\overline Y-\mu|\geq\varepsilon)
\leq
2\exp\left(
-\frac{2n\varepsilon^2}{(b-a)^2}
\right).
\]

Các cận này giúp chuyển phát biểu kỳ vọng thành bảo đảm xác suất. Khi dùng một bất đẳng thức, phải kiểm tra điều kiện về tính độc lập, giới hạn giá trị và cách lấy mẫu.

## 24. Phân biệt xác suất của dãy và xác suất của tập con

Với lấy mẫu có hoàn lại, một dãy kết quả có thứ tự dài \(n\) có xác suất:

\[
\frac1{N^n}
\]

nếu mỗi lần chọn đều và độc lập.

Với lấy mẫu không hoàn lại, một dãy có thứ tự gồm \(n\) phần tử phân biệt có xác suất:

\[
\frac1{(N)_n}.
\]

Nếu bỏ thứ tự, một tập con kích thước \(n\) có xác suất:

\[
\frac1{\binom Nn}.
\]

Không được dùng mẫu số \(N^n\) cho tập con không hoàn lại, hoặc dùng \(\binom Nn\) để đếm dãy có thứ tự mà không xử lý hệ số hoán vị.

Ví dụ, tập con \(\{A,B\}\) có \(2!\) thứ tự là \(A,B\) và \(B,A\). Xác suất của tập con là tổng xác suất hai dãy này.

## 25. Khi nào hai mô hình gần giống nhau?

Nếu \(n/N\) nhỏ, xác suất lấy lại một phần tử đã chọn trong mô hình có hoàn lại còn thấp. Khi đó:

- Kỳ vọng số thành công của hai mô hình giống nhau.
- Phương sai của siêu bội gần phương sai nhị thức.
- Xác suất trùng lặp trong lấy có hoàn lại có thể nhỏ.

Nhưng “gần giống” phải được lượng hóa theo đại lượng cần phân tích. Chẳng hạn:

- Với \(n\) cỡ \(\sqrt N\), xác suất có trùng có thể đã đáng kể.
- Với tỷ lệ thành công \(p\) rất nhỏ, chênh lệch tương đối của phương sai có thể vẫn cần quan tâm.
- Nếu thuật toán nhạy với một mẫu trùng, một xác suất trùng nhỏ vẫn có thể ảnh hưởng tính đúng đắn hoặc thời gian.

Khi không cần xấp xỉ, nên dùng phân phối đúng của thiết kế lấy mẫu.

## 26. Các giả định về tính đều và nguồn ngẫu nhiên

Các công thức trên giả sử mỗi phần tử có cơ hội được chọn như nhau và nguồn ngẫu nhiên thực hiện lựa chọn theo phân phối yêu cầu.

Trong chương trình:

- RANDOM-INTEGER(a,b) phải chọn đều trên các số nguyên trong đoạn đóng.
- Nếu dùng phép modulo trên một số ngẫu nhiên có miền không chia hết cho số lượng lựa chọn, có thể tạo modulo bias.
- Nếu bộ sinh số giả ngẫu nhiên có trạng thái hoặc chu kỳ, các lần lấy không nhất thiết độc lập tuyệt đối.
- Nếu quần thể thay đổi trong khi lấy mẫu, mô hình tĩnh \(N,K\) không còn áp dụng trực tiếp.

Với thuật toán xác suất, cần nêu rõ kết quả dựa trên mô hình ngẫu nhiên lý tưởng hay bộ sinh giả ngẫu nhiên cụ thể. Phân tích lý thuyết thường giả sử các lựa chọn độc lập và đều; triển khai cần tránh sai lệch do cách sinh số.

## 27. Quần thể có trọng số chọn khác nhau

Không phải mọi thiết kế đều chọn đều. Nếu phần tử \(u_i\) có trọng số \(w_i\), xác suất chọn nó có thể là:

\[
\Pr(u_i)=\frac{w_i}{\sum_j w_j}.
\]

Khi lấy có hoàn lại, nếu mỗi lần dùng cùng phân phối trọng số và độc lập, các lượt là độc lập cùng phân phối.

Khi lấy không hoàn lại có trọng số, có nhiều thiết kế khác nhau:

- Xác suất tỷ lệ với trọng số ở từng bước và cập nhật trọng số còn lại.
- Lấy mẫu có xác suất bao hàm được quy định trước.
- Các thuật toán reservoir có trọng số.

Không tồn tại một công thức siêu bội duy nhất cho mọi thiết kế không hoàn lại có trọng số. Công thức siêu bội ở các phần trước yêu cầu mẫu ngẫu nhiên đơn với xác suất chọn đều.

## 28. So sánh tổng hợp

| Thuộc tính | Có hoàn lại | Không hoàn lại |
|---|---|---|
| Kích thước quần thể giữa các lượt | Luôn là \(N\) | Giảm sau mỗi lượt |
| Chọn trùng phần tử | Có thể | Không thể |
| Tính độc lập giữa các lượt | Có, nếu lấy độc lập cùng phân phối | Không; các lượt phụ thuộc |
| Số thành công | Nhị thức | Siêu bội |
| Kỳ vọng số thành công | \(np\) | \(np\) |
| Phương sai số thành công | \(np(1-p)\) | \(np(1-p)(N-n)/(N-1)\) |
| Số phần tử phân biệt trong mẫu | Ngẫu nhiên | Chính xác \(n\) |
| Số mẫu có thứ tự | \(N^n\) | \((N)_n\) |
| Phù hợp | Thử nghiệm độc lập, mô phỏng lặp | Tập con phân biệt, kiểm tra quần thể hữu hạn |

## 29. Quy trình chọn mô hình trong phân tích thuật toán

Khi bài toán nói “lấy ngẫu nhiên \(n\) phần tử”, hãy làm rõ:

1. **Quần thể:** có bao nhiêu phần tử \(N\), có thay đổi trong lúc lấy không?
2. **Mục tiêu:** cần một dãy quan sát, một tập con phân biệt hay số lần xuất hiện của một thuộc tính?
3. **Hoàn lại:** phần tử đã chọn có thể được chọn lần nữa không?
4. **Tính đều:** mọi phần tử có cùng xác suất được chọn không?
5. **Thứ tự:** hai mẫu khác thứ tự có được xem là khác kết quả không?
6. **Biến ngẫu nhiên:** đang đếm số thành công, số phần tử phân biệt, số lần trùng hay thời gian hoàn thành?
7. **Phân phối:** dùng nhị thức cho các lượt độc lập có hoàn lại; dùng siêu bội cho mẫu ngẫu nhiên đơn không hoàn lại.
8. **Kỳ vọng và phương sai:** tính cả hai nếu cần đánh giá độ biến động.
9. **Xác suất đuôi:** dùng cận tập trung khi cần xác suất vượt ngưỡng.
10. **Chi phí triển khai:** tính thời gian sinh số, kiểm tra trùng, lưu mẫu và truy cập dữ liệu.
11. **Xấp xỉ:** chỉ thay siêu bội bằng nhị thức khi tỷ lệ mẫu/quần thể và sai số chấp nhận được.
12. **Kiểm chứng:** thử các trường hợp \(n=0\), \(n=1\), \(n=N\), \(K=0\), \(K=N\) và miền giá trị biên.

## 30. Những lỗi thường gặp

- **Cho rằng hai mô hình có cùng phân phối vì cùng kỳ vọng:** kỳ vọng số thành công đều là \(np\), nhưng phương sai và xác suất từng kết quả khác nhau.
- **Giả định các lượt không hoàn lại độc lập:** kết quả trước làm thay đổi quần thể còn lại.
- **Dùng phân phối nhị thức cho mẫu không hoàn lại:** phải dùng siêu bội nếu mẫu ngẫu nhiên đơn từ quần thể hữu hạn.
- **Quên phần tử trùng trong mẫu có hoàn lại:** số lượt lấy \(n\) không đồng nghĩa có \(n\) phần tử phân biệt.
- **Dùng công thức xác suất tập con cho dãy có thứ tự:** phải phân biệt \(\binom Nn\) và \((N)_n\).
- **Dùng xấp xỉ khi mẫu chiếm tỷ lệ lớn:** hệ số hiệu chỉnh quần thể hữu hạn có thể quan trọng.
- **Bỏ chi phí thử lại khi loại trùng:** lấy mẫu không hoàn lại bằng cách lấy có hoàn lại rồi bỏ bản sao có thể tốn nhiều lượt khi \(n\) gần \(N\).
- **Coi reservoir là tự động đều:** thuật toán phải có chứng minh xác suất mỗi phần tử hoặc tập con được chọn.
- **Bỏ modulo bias:** cách chuyển số ngẫu nhiên thành chỉ số có thể làm xác suất không đều.
- **Dùng công thức siêu bội cho lấy mẫu có trọng số:** công thức đó chỉ đúng cho lấy mẫu ngẫu nhiên đơn đồng xác suất.
- **Chỉ đo trung bình:** khi thời gian hoặc số mẫu có đuôi dài, cần xét phương sai và xác suất vượt ngưỡng.
- **Bỏ chi phí lưu trữ:** mẫu không hoàn lại thường cần cơ chế chống trùng hoặc cấu trúc lưu mẫu.

## 31. Tự kiểm tra

**Câu 1.** Khác biệt cơ bản giữa lấy mẫu có hoàn lại và không hoàn lại là gì?

**Đáp án:** Có hoàn lại đưa phần tử đã chọn trở lại quần thể nên có thể chọn lại; không hoàn lại loại phần tử đó khỏi các lượt tiếp theo.

**Câu 2.** Số thành công trong \(n\) lần lấy độc lập có hoàn lại tuân theo phân phối nào?

**Đáp án:** Phân phối nhị thức \(\operatorname{Binomial}(n,p)\), với \(p=K/N\).

**Câu 3.** Số thành công trong mẫu ngẫu nhiên đơn không hoàn lại tuân theo phân phối nào?

**Đáp án:** Phân phối siêu bội với tham số \(N,K,n\).

**Câu 4.** Vì sao kỳ vọng số thành công của hai mô hình đều bằng \(np\)?

**Đáp án:** Mỗi vị trí mẫu có xác suất biên \(p=K/N\) là thành công; dùng tính tuyến tính của kỳ vọng không cần các chỉ báo độc lập.

**Câu 5.** Phương sai của số thành công khi lấy không hoàn lại bằng bao nhiêu?

**Đáp án:** \(np(1-p)(N-n)/(N-1)\), nhỏ hơn phương sai nhị thức khi \(0<n<N\) và \(0<p<1\).

**Câu 6.** Xác suất có ít nhất một lần trùng trong \(n\) lượt lấy có hoàn lại từ \(N\) phần tử là gì, khi \(n\leq N\)?

**Đáp án:** \(1-(N)_n/N^n\), với \((N)_n=N(N-1)\cdots(N-n+1)\).

**Câu 7.** Reservoir sampling kích thước \(k\) cần bao nhiêu bộ nhớ phụ?

**Đáp án:** \(O(k)\), không phụ thuộc việc phải lưu toàn bộ luồng gồm \(N\) phần tử.

**Câu 8.** Khi nào có thể xấp xỉ phân phối siêu bội bằng nhị thức?

**Đáp án:** Khi quần thể lớn và tỷ lệ mẫu \(n/N\) nhỏ, sao cho phụ thuộc do không hoàn lại đủ yếu đối với độ chính xác cần thiết.

## Kết luận

Lấy mẫu có hoàn lại giữ nguyên quần thể ở mọi lượt và tạo các phép thử độc lập nếu nguồn ngẫu nhiên độc lập; số thành công tuân theo phân phối nhị thức. Lấy mẫu không hoàn lại tạo các phần tử phân biệt và các lượt phụ thuộc; số thành công tuân theo phân phối siêu bội. Hai mô hình có cùng kỳ vọng \(np\) nhưng phương sai khác nhau bởi hệ số hiệu chỉnh quần thể hữu hạn. Sự khác biệt còn thể hiện ở xác suất trùng, số phần tử phân biệt và bài toán coupon collector. Trong thuật toán, cần chọn đúng mô hình cho mục tiêu, dùng Fisher-Yates hoặc reservoir sampling khi cần mẫu phân biệt, tính chi phí kiểm tra trùng và chỉ dùng xấp xỉ nhị thức khi điều kiện quần thể lớn, mẫu nhỏ được đáp ứng.
