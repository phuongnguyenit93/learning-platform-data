# Biến chỉ báo và cách biểu diễn số lượng sự kiện

Khi một thí nghiệm có nhiều sự kiện có thể xảy ra, ta thường muốn biết có bao nhiêu sự kiện trong số đó đã xảy ra. Ví dụ: có bao nhiêu yêu cầu được xử lý thành công, bao nhiêu máy chủ đang hoạt động, có bao nhiêu cặp người trùng ngày sinh, hoặc có bao nhiêu hộp còn rỗng sau khi phân phối vật thể.

Một cách biểu diễn rất hữu ích là gán cho mỗi sự kiện một **biến chỉ báo** (indicator random variable): giá trị bằng 1 nếu sự kiện xảy ra và bằng 0 nếu không. Khi cộng các biến chỉ báo, ta thu được số lượng sự kiện đã xảy ra. Cách viết này giúp tính kỳ vọng bằng tính tuyến tính, ngay cả khi các sự kiện phụ thuộc nhau; đồng thời cho phép phân tích phương sai thông qua hiệp phương sai.

## 1. Từ sự kiện đến biến ngẫu nhiên

### 1.1. Sự kiện trong không gian mẫu

Một thí nghiệm ngẫu nhiên có không gian mẫu \(\Omega\). Mỗi kết quả \(\omega\in\Omega\) mô tả một khả năng có thể xảy ra. Một sự kiện \(A\) là một tập con của \(\Omega\):

\[
A\subseteq\Omega.
\]

Sự kiện \(A\) xảy ra khi kết quả quan sát \(\omega\) thuộc \(A\).

Ví dụ, gieo một xúc xắc cân đối:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Sự kiện ra số chẵn:

\[
A=\{2,4,6\}.
\]

Ta có \(P(A)=3/6=1/2\).

### 1.2. Biến ngẫu nhiên

Biến ngẫu nhiên là một hàm gán một giá trị số cho mỗi kết quả của thí nghiệm:

\[
X:\Omega\rightarrow\mathbb{R}.
\]

Giá trị của \(X\) chưa biết trước khi thí nghiệm diễn ra, vì nó phụ thuộc vào kết quả ngẫu nhiên. Sau khi quan sát kết quả \(\omega\), ta biết giá trị \(X(\omega)\).

Ví dụ, nếu gieo xúc xắc và đặt \(X\) bằng số chấm xuất hiện, thì \(X\) nhận một trong các giá trị 1 đến 6.

### 1.3. Biến ngẫu nhiên chỉ báo

Với một sự kiện \(A\), **biến chỉ báo** của A được ký hiệu \(\mathbf{1}_A\) hoặc \(I_A\), định nghĩa:

\[
\boxed{
I_A(\omega)=
\begin{cases}
1,&\omega\in A,\\
0,&\omega\notin A.
\end{cases}
}
\]

Biến chỉ báo chỉ có hai giá trị:

- 1 nếu sự kiện xảy ra.
- 0 nếu sự kiện không xảy ra.

Do đó, \(I_A\) là một biến ngẫu nhiên Bernoulli với tham số \(p=P(A)\).

### 1.4. Ví dụ: chỉ báo số chẵn

Gieo một xúc xắc và gọi \(A\) là sự kiện ra số chẵn. Khi đó:

| Kết quả \(\omega\) | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|
| \(I_A(\omega)\) | 0 | 1 | 0 | 1 | 0 | 1 |

Nếu kết quả là 4 thì \(I_A=1\); nếu kết quả là 5 thì \(I_A=0\).

## 2. Các tính chất cơ bản của biến chỉ báo

### 2.1. Phân phối Bernoulli

Đặt \(p=P(A)\). Vì \(I_A\) chỉ nhận 0 hoặc 1:

\[
P(I_A=1)=p,\qquad P(I_A=0)=1-p.
\]

Đây chính là phân phối Bernoulli:

\[
I_A\sim\operatorname{Bernoulli}(p).
\]

### 2.2. Bình phương của biến chỉ báo

Vì \(I_A\) chỉ nhận 0 và 1 nên:

\[
0^2=0,\qquad1^2=1.
\]

Do đó:

\[
\boxed{I_A^2=I_A.}
\]

Đẳng thức này đúng với mọi kết quả của thí nghiệm, không chỉ đúng theo kỳ vọng.

### 2.3. Biến chỉ báo của sự kiện đối

Sự kiện đối \(A^c\) xảy ra đúng khi A không xảy ra. Vì vậy:

\[
\boxed{I_{A^c}=1-I_A.}
\]

Nếu A xảy ra, vế phải bằng 0; nếu A không xảy ra, vế phải bằng 1.

### 2.4. Giao của hai sự kiện

Hai sự kiện A và B cùng xảy ra khi cả hai biến chỉ báo đều bằng 1. Vì vậy:

\[
\boxed{I_{A\cap B}=I_AI_B.}
\]

Phép nhân có tác dụng giống phép AND logic đối với hai giá trị 0 và 1.

### 2.5. Hợp của hai sự kiện

Sự kiện \(A\cup B\) xảy ra nếu ít nhất một trong A hoặc B xảy ra. Ta có:

\[
\boxed{I_{A\cup B}=I_A+I_B-I_AI_B.}
\]

Nếu cả hai cùng xảy ra, tổng \(I_A+I_B\) bằng 2 nên phải trừ 1 để kết quả chỉ còn 1. Nếu chỉ một sự kiện xảy ra, tổng đã bằng 1; nếu cả hai đều không xảy ra, biểu thức bằng 0.

### 2.6. Nhiều sự kiện

Với các sự kiện \(A_1,\ldots,A_n\):

\[
I_{\cap_{i=1}^{n}A_i}=\prod_{i=1}^{n}I_{A_i}.
\]

Biến chỉ báo của hợp có thể viết:

\[
I_{\cup_{i=1}^{n}A_i}
=1-\prod_{i=1}^{n}(1-I_{A_i}).
\]

Các công thức này biến phép toán trên sự kiện thành phép toán đại số trên những biến chỉ báo 0–1.

## 3. Kỳ vọng của một biến chỉ báo

### 3.1. Tính trực tiếp

Với \(I_A\sim\operatorname{Bernoulli}(p)\):

\[
\begin{aligned}
E[I_A]
&=0\cdot P(I_A=0)+1\cdot P(I_A=1)\\
&=0\cdot(1-p)+1\cdot p\\
&=p.
\end{aligned}
\]

Vì \(p=P(A)\), ta có kết quả quan trọng:

\[
\boxed{E[I_A]=P(A).}
\]

Kỳ vọng của biến chỉ báo chính là xác suất sự kiện tương ứng xảy ra.

### 3.2. Ý nghĩa trực quan

Nếu lặp lại thí nghiệm rất nhiều lần và ghi 1 khi A xảy ra, 0 khi A không xảy ra, trung bình các giá trị chỉ báo sẽ tiến gần xác suất A theo luật số lớn trong các điều kiện thích hợp.

Ví dụ, nếu xác suất một yêu cầu được xử lý thành công là 0,9, chỉ báo thành công có kỳ vọng 0,9. Điều này không có nghĩa một yêu cầu cụ thể thành công “0,9 lần”; nó mô tả trung bình dài hạn của chuỗi giá trị 0 và 1.

### 3.3. Phương sai

Vì \(I_A^2=I_A\):

\[
E[I_A^2]=E[I_A]=p.
\]

Phương sai:

\[
\begin{aligned}
\operatorname{Var}(I_A)
&=E[I_A^2]-(E[I_A])^2\\
&=p-p^2\\
&=\boxed{p(1-p)}.
\end{aligned}
\]

Phương sai lớn nhất khi \(p=1/2\), bằng \(1/4\). Nếu \(p=0\) hoặc \(p=1\), biến chỉ báo không còn ngẫu nhiên và phương sai bằng 0.

## 4. Biểu diễn số lượng sự kiện bằng tổng biến chỉ báo

### 4.1. Số sự kiện xảy ra

Cho \(A_1,A_2,\ldots,A_n\) là các sự kiện. Đặt:

\[
\boxed{
N=\sum_{i=1}^{n}I_{A_i}.
}
\]

Với mỗi kết quả của thí nghiệm, mỗi sự kiện xảy ra đóng góp 1 vào tổng; mỗi sự kiện không xảy ra đóng góp 0. Vì vậy N bằng đúng số sự kiện đã xảy ra.

N nhận giá trị nguyên:

\[
N\in\{0,1,\ldots,n\}.
\]

### 4.2. Ví dụ: số bài kiểm tra đạt

Một học sinh làm 5 bài kiểm tra. Gọi \(A_i\) là sự kiện bài thứ i đạt yêu cầu. Đặt:

\[
N=I_{A_1}+I_{A_2}+I_{A_3}+I_{A_4}+I_{A_5}.
\]

Nếu kết quả lần lượt là Đạt, Trượt, Đạt, Đạt, Trượt thì:

\[
N=1+0+1+1+0=3.
\]

N chính là số bài đạt.

### 4.3. Số sự kiện xảy ra đúng một lần

Nếu muốn chỉ báo sự kiện có đúng một trong \(A_1,\ldots,A_n\) xảy ra, ta có thể viết:

\[
I_{\{N=1\}}.
\]

Một biểu thức khác là:

\[
\boxed{
I_{\{N=1\}}
=\sum_{i=1}^{n}
I_{A_i}\prod_{j\ne i}(1-I_{A_j}).
}
\]

Mỗi số hạng bằng 1 khi sự kiện \(A_i\) xảy ra và tất cả sự kiện còn lại không xảy ra. Tại một kết quả có đúng một sự kiện xảy ra, đúng một số hạng bằng 1.

### 4.4. Số sự kiện xảy ra ít nhất một lần

Chỉ báo của sự kiện có ít nhất một \(A_i\) xảy ra:

\[
\boxed{
I_{\{N\geq1\}}
=1-\prod_{i=1}^{n}(1-I_{A_i}).
}
\]

Đây là biến chỉ báo của hợp:

\[
I_{\cup_i A_i}=I_{\{N\geq1\}}.
\]

Lưu ý \(N\) và \(I_{\{N\geq1\}}\) là hai biến khác nhau. Nếu có ba sự kiện cùng xảy ra, N bằng 3 nhưng chỉ báo “ít nhất một” vẫn bằng 1.

## 5. Kỳ vọng số lượng sự kiện: tính tuyến tính

### 5.1. Công thức tổng quát

Với:

\[
N=\sum_{i=1}^{n}I_{A_i},
\]

tính tuyến tính của kỳ vọng cho:

\[
\begin{aligned}
E[N]
&=E\left[\sum_{i=1}^{n}I_{A_i}\right]\\
&=\sum_{i=1}^{n}E[I_{A_i}]\\
&=\sum_{i=1}^{n}P(A_i).
\end{aligned}
\]

Do đó:

\[
\boxed{
E[N]=\sum_{i=1}^{n}P(A_i).
}
\]

### 5.2. Không cần độc lập

Đây là một trong những ứng dụng quan trọng nhất của biến chỉ báo: **tính tuyến tính của kỳ vọng không yêu cầu các sự kiện độc lập**.

Các sự kiện có thể phụ thuộc mạnh vào nhau. Chỉ cần xác định được xác suất từng sự kiện, ta vẫn cộng chúng để tính kỳ vọng số sự kiện xảy ra.

Độc lập sẽ cần thiết cho một số công thức phân phối hoặc phương sai đơn giản hơn, nhưng không cần để tính kỳ vọng của tổng.

### 5.3. Ví dụ: số yêu cầu thành công

Một hệ thống nhận 4 yêu cầu. Xác suất thành công của từng yêu cầu lần lượt là:

\[
0.95,\quad0.90,\quad0.80,\quad0.75.
\]

Đặt \(I_i=1\) nếu yêu cầu i thành công và 0 nếu thất bại. Số yêu cầu thành công:

\[
N=I_1+I_2+I_3+I_4.
\]

Kỳ vọng:

\[
\begin{aligned}
E[N]
&=0.95+0.90+0.80+0.75\\
&=\boxed{3.40}.
\end{aligned}
\]

Trung bình dài hạn, hệ thống xử lý thành công 3,4 yêu cầu trong mỗi nhóm 4 yêu cầu. Không cần giả định các yêu cầu độc lập để có kết quả này.

### 5.4. Kỳ vọng không nhất thiết là số nguyên

N luôn nhận giá trị nguyên, nhưng \(E[N]\) có thể là số thực. Giá trị 3,4 không mô tả một lần chạy cụ thể; nó là trung bình có trọng số theo xác suất của tất cả kết quả có thể.

## 6. Phân phối của tổng biến chỉ báo

### 6.1. Khi các chỉ báo độc lập và cùng xác suất

Nếu \(I_1,\ldots,I_n\) độc lập và:

\[
P(I_i=1)=p
\]

cho mọi i, thì:

\[
N=\sum_{i=1}^{n}I_i
\]

có phân phối nhị thức:

\[
\boxed{N\sim\operatorname{Binomial}(n,p).}
\]

Xác suất có đúng k sự kiện xảy ra:

\[
\boxed{
P(N=k)=\binom nk p^k(1-p)^{n-k}.
}
\]

Có \(\binom nk\) cách chọn k chỉ báo bằng 1; mỗi cấu hình có xác suất \(p^k(1-p)^{n-k}\) do tính độc lập.

### 6.2. Khi xác suất khác nhau

Nếu các chỉ báo độc lập nhưng:

\[
P(I_i=1)=p_i
\]

không nhất thiết bằng nhau, tổng N có phân phối Poisson nhị thức (Poisson binomial).

Kỳ vọng:

\[
E[N]=\sum_{i=1}^{n}p_i.
\]

Phương sai:

\[
\operatorname{Var}(N)=\sum_{i=1}^{n}p_i(1-p_i),
\]

do các chỉ báo độc lập nên các hiệp phương sai bằng 0.

Không thể dùng công thức nhị thức với một p chung nếu các xác suất thành công khác nhau, trừ khi có phép biến đổi hoặc xấp xỉ được biện minh.

### 6.3. Khi các chỉ báo phụ thuộc

Nếu các sự kiện phụ thuộc, tổng N vẫn được định nghĩa và công thức kỳ vọng vẫn đúng:

\[
E[N]=\sum_iP(A_i).
\]

Tuy nhiên, phân phối của N thường không còn là nhị thức hay Poisson nhị thức. Muốn tìm \(P(N=k)\), cần mô hình hóa sự phụ thuộc hoặc dùng quy tắc xác suất phù hợp.

## 7. Phương sai của số lượng sự kiện

### 7.1. Khai triển bình phương

Với:

\[
N=\sum_{i=1}^{n}I_i,
\]

ta có:

\[
N^2=\left(\sum_iI_i\right)^2
=\sum_iI_i^2+2\sum_{i<j}I_iI_j.
\]

Vì \(I_i^2=I_i\):

\[
E[N^2]=\sum_iP(A_i)
+2\sum_{i<j}P(A_i\cap A_j).
\]

Sau đó:

\[
\operatorname{Var}(N)=E[N^2]-(E[N])^2.
\]

### 7.2. Công thức phương sai qua hiệp phương sai

Viết gọn bằng hiệp phương sai:

\[
\boxed{
\operatorname{Var}(N)
=\sum_{i=1}^{n}\operatorname{Var}(I_i)
+2\sum_{i<j}\operatorname{Cov}(I_i,I_j).
}
\]

Với biến chỉ báo:

\[
\operatorname{Var}(I_i)=p_i(1-p_i),
\]

và:

\[
\begin{aligned}
\operatorname{Cov}(I_i,I_j)
&=E[I_iI_j]-E[I_i]E[I_j]\\
&=P(A_i\cap A_j)-p_ip_j.
\end{aligned}
\]

Do đó:

\[
\boxed{
\begin{aligned}
\operatorname{Var}(N)
={}&\sum_i p_i(1-p_i)\\
&+2\sum_{i<j}
\left(P(A_i\cap A_j)-p_ip_j\right).
\end{aligned}
}
\]

### 7.3. Diễn giải hiệp phương sai

- Nếu \(\operatorname{Cov}(I_i,I_j)>0\), hai sự kiện có xu hướng cùng xảy ra hoặc cùng không xảy ra nhiều hơn so với trường hợp độc lập có cùng xác suất biên.
- Nếu hiệp phương sai âm, việc một sự kiện xảy ra thường làm sự kiện kia ít có khả năng xảy ra hơn.
- Nếu hiệp phương sai bằng 0, hai biến chỉ báo không tương quan; điều này chưa luôn đủ để kết luận độc lập.

Độc lập kéo theo hiệp phương sai bằng 0, nhưng chiều ngược lại nói chung không đúng.

### 7.4. Khi nào phương sai chỉ là tổng các phương sai?

Nếu các chỉ báo độc lập từng cặp, mọi hiệp phương sai đều bằng 0. Khi đó:

\[
\boxed{
\operatorname{Var}(N)=\sum_i p_i(1-p_i).
}
\]

Để tính phương sai của tổng, độc lập từng cặp là đủ. Để kết luận toàn bộ phân phối của tổng có dạng Poisson nhị thức, ta cần các chỉ báo độc lập lẫn nhau.

## 8. Ví dụ: số lần thành công trong các phép thử

### 8.1. Các phép thử độc lập cùng xác suất

Một thiết bị thực hiện 10 phép thử độc lập. Mỗi phép thử thành công với xác suất \(p=0.8\). Gọi N là số phép thử thành công.

\[
N\sim\operatorname{Binomial}(10,0.8).
\]

Kỳ vọng:

\[
E[N]=10\cdot0.8=8.
\]

Phương sai:

\[
\operatorname{Var}(N)=10\cdot0.8\cdot0.2=1.6.
\]

Độ lệch chuẩn:

\[
\sigma_N=\sqrt{1.6}\approx1.265.
\]

### 8.2. Xác suất đúng 8 lần thành công

\[
\begin{aligned}
P(N=8)
&=\binom{10}{8}(0.8)^8(0.2)^2\\
&\approx0.3020.
\end{aligned}
\]

Kỳ vọng bằng 8 không có nghĩa xác suất N bằng 8 là 1. Kỳ vọng là trung bình của phân phối; xác suất tại một giá trị cụ thể cần được tính riêng.

### 8.3. Các phép thử không cùng xác suất

Nếu 10 phép thử độc lập nhưng xác suất thành công lần lượt là \(p_1,\ldots,p_{10}\), kỳ vọng vẫn là:

\[
E[N]=\sum_{i=1}^{10}p_i.
\]

Phương sai cũng là tổng \(p_i(1-p_i)\) do độc lập. Nhưng công thức xác suất nhị thức đơn giản không còn áp dụng với một p chung.

## 9. Ví dụ: đếm số cặp trùng ngày sinh

### 9.1. Định nghĩa chỉ báo theo từng cặp

Giả sử có \(n\) người và bỏ qua năm nhuận, coi ngày sinh của mỗi người độc lập, phân bố đều trên 365 ngày.

Với mỗi cặp người \(i<j\), định nghĩa:

\[
I_{ij}=
\begin{cases}
1,&\text{nếu người i và j cùng ngày sinh},\\
0,&\text{nếu khác ngày sinh}.
\end{cases}
\]

Số cặp trùng ngày sinh:

\[
\boxed{
N=\sum_{1\leq i<j\leq n}I_{ij}.
}
\]

Có \(\binom n2\) cặp người.

### 9.2. Kỳ vọng

Với mỗi cặp:

\[
P(I_{ij}=1)=\frac1{365}.
\]

Theo tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
E[N]
&=\sum_{i<j}E[I_{ij}]\\
&=\binom n2\frac1{365}.
\end{aligned}
\]

Vậy:

\[
\boxed{E[N]=\frac{n(n-1)}{2\cdot365}.}
\]

Không cần giả định mọi chỉ báo cặp đôi độc lập để tính kỳ vọng này.

### 9.3. Ví dụ với 23 người

Với \(n=23\):

\[
\binom{23}{2}=253,
\]

nên:

\[
E[N]=\frac{253}{365}\approx0.693.
\]

Điều này có nghĩa số cặp trùng ngày sinh trung bình là khoảng 0,693 trên các nhóm 23 người được lấy mẫu theo giả định đã nêu.

### 9.4. Không nhầm kỳ vọng số cặp với xác suất có ít nhất một cặp

\[
E[N]\approx0.693
\]

không có nghĩa xác suất có ít nhất một cặp trùng ngày sinh bằng 69,3%. N có thể bằng 0, 1, 2 hoặc lớn hơn; kỳ vọng cộng các giá trị có trọng số xác suất.

Xác suất có ít nhất một cặp trùng ngày sinh là:

\[
P(N\geq1)=1-P(N=0).
\]

Trong mô hình ngày sinh đều và độc lập, với \(n\leq365\):

\[
P(N=0)=\frac{365\cdot364\cdots(365-n+1)}{365^n}.
\]

Do đó:

\[
P(N\geq1)
=1-\prod_{j=0}^{n-1}\left(1-\frac j{365}\right).
\]

Đây là một đại lượng khác với \(E[N]\).

## 10. Ví dụ: số hộp rỗng trong bài toán phân phối

### 10.1. Mô hình

Có \(n\) quả bóng được thả độc lập vào \(m\) hộp. Mỗi quả chọn một hộp với xác suất \(1/m\). Đặt \(I_j=1\) nếu hộp j rỗng và 0 nếu hộp j có ít nhất một quả.

Số hộp rỗng:

\[
N_0=\sum_{j=1}^{m}I_j.
\]

### 10.2. Xác suất một hộp rỗng

Một quả bóng không rơi vào hộp j với xác suất \(1-1/m\). Vì các quả bóng được phân phối độc lập:

\[
P(I_j=1)=\left(1-\frac1m\right)^n.
\]

### 10.3. Kỳ vọng số hộp rỗng

\[
\begin{aligned}
E[N_0]
&=\sum_{j=1}^{m}E[I_j]\\
&=m\left(1-\frac1m\right)^n.
\end{aligned}
\]

Vì vậy:

\[
\boxed{
E[N_0]=m\left(1-\frac1m\right)^n.
}
\]

Kết quả không cần các chỉ báo “hộp j rỗng” độc lập. Thực tế, chúng phụ thuộc vì số bóng được phân phối độc lập nhưng mỗi quả chỉ vào đúng một hộp.

### 10.4. Hiệp phương sai giữa hai hộp rỗng

Với hai hộp khác nhau i và j, để cả hai cùng rỗng, mỗi quả bóng phải tránh cả hai hộp. Xác suất:

\[
P(I_i=1,I_j=1)=\left(1-\frac2m\right)^n
\]

khi \(m\geq2\).

Đặt:

\[
q=\left(1-\frac1m\right)^n.
\]

Hiệp phương sai:

\[
\operatorname{Cov}(I_i,I_j)
=\left(1-\frac2m\right)^n-q^2.
\]

Với \(n>0\) và \(m\geq2\), biểu thức này không dương, cho thấy việc một hộp rỗng làm giảm khả năng một hộp khác cũng rỗng trong mô hình có số bóng cố định.

### 10.5. Phương sai số hộp rỗng

Do các chỉ báo có cùng xác suất q:

\[
\begin{aligned}
\operatorname{Var}(N_0)
={}&m q(1-q)\\
&+m(m-1)
\left[
\left(1-\frac2m\right)^n-q^2
\right].
\end{aligned}
\]

Hệ số \(m(m-1)\) xuất hiện vì công thức phương sai có \(2\sum_{i<j}\), và số cặp hộp là \(\binom m2\).

## 11. Đếm số sự kiện và xác suất có ít nhất một sự kiện

### 11.1. Hai đại lượng khác nhau

Với:

\[
N=\sum_i I_{A_i},
\]

ta có:

- \(E[N]\): số sự kiện xảy ra trung bình.
- \(P(N\geq1)\): xác suất có ít nhất một sự kiện xảy ra.

Luôn có:

\[
\boxed{P(N\geq1)\leq E[N].}
\]

Vì \(N\geq I_{\{N\geq1\}}\) với mọi kết quả, lấy kỳ vọng cho bất đẳng thức trên. Đây là một trường hợp của bất đẳng thức Markov cho biến không âm tại ngưỡng 1.

### 11.2. Khi các sự kiện độc lập

Nếu \(A_1,\ldots,A_n\) độc lập:

\[
P(N=0)=P(A_1^c\cap\cdots\cap A_n^c)
=\prod_{i=1}^{n}(1-p_i).
\]

Do đó:

\[
\boxed{
P(N\geq1)=1-\prod_{i=1}^{n}(1-p_i).
}
\]

Nếu không độc lập, không thể tự động dùng tích này. Khi đó cần biết xác suất giao của các sự kiện đối hoặc dùng nguyên lý bao hàm – loại trừ, mô hình phụ thuộc hay các cận xác suất.

### 11.3. Cận hợp

Theo bất đẳng thức hợp (union bound):

\[
P(N\geq1)=P\left(\bigcup_iA_i\right)
\leq\sum_iP(A_i)=E[N].
\]

Cận này không cần độc lập. Nó thường hữu ích khi xác suất chính xác khó tính nhưng tổng xác suất từng sự kiện dễ xác định.

## 12. Tổng quát hóa cách đếm bằng chỉ báo

### 12.1. Đếm phần tử thỏa tính chất

Cho một tập đối tượng \(x_1,\ldots,x_n\) và một tính chất P. Đặt:

\[
I_i=I_{\{x_i\text{ thỏa P}\}}.
\]

Số đối tượng thỏa P là:

\[
N_P=\sum_{i=1}^{n}I_i.
\]

Kỳ vọng:

\[
E[N_P]=\sum_{i=1}^{n}P(x_i\text{ thỏa P}).
\]

### 12.2. Đếm đỉnh có bậc thỏa điều kiện

Trong một đồ thị ngẫu nhiên, đặt \(I_v=1\) nếu đỉnh v có bậc bằng 0 (đỉnh cô lập), và 0 nếu không. Số đỉnh cô lập:

\[
N_{\text{isolated}}=\sum_{v\in V}I_v.
\]

Kỳ vọng số đỉnh cô lập bằng tổng xác suất từng đỉnh cô lập. Nếu các cạnh được sinh độc lập với xác suất p trong đồ thị Erdős–Rényi \(G(n,p)\), xác suất một đỉnh cô lập là:

\[
P(I_v=1)=(1-p)^{n-1}.
\]

Do đó:

\[
\boxed{
E[N_{\text{isolated}}]=n(1-p)^{n-1}.
}
\]

### 12.3. Đếm lần vi phạm ràng buộc

Trong kiểm thử phần mềm, mỗi ràng buộc có thể được gắn một chỉ báo bằng 1 nếu bị vi phạm. Tổng các chỉ báo là số ràng buộc bị vi phạm trong một lần chạy. Kỳ vọng của tổng cho biết số vi phạm trung bình, hữu ích khi đánh giá chất lượng theo nhiều lần chạy ngẫu nhiên.

## 13. Tính toán bằng chương trình

### 13.1. Biểu diễn chỉ báo

Trong Python, có thể biểu diễn chỉ báo bằng giá trị Boolean chuyển thành số nguyên:

~~~python
def indicator(event_happened):
    return int(bool(event_happened))

outcomes = [True, False, True, True, False]
count = sum(indicator(x) for x in outcomes)

print(count)  # 3
~~~

True được chuyển thành 1 và False thành 0. Tổng thu được số sự kiện đúng.

### 13.2. Tính kỳ vọng số sự kiện

Nếu đã biết xác suất từng sự kiện:

~~~python
def expected_count(probabilities):
    if any(p < 0 or p > 1 for p in probabilities):
        raise ValueError("probabilities must be between 0 and 1")
    return sum(probabilities)

probabilities = [0.95, 0.90, 0.80, 0.75]
print(expected_count(probabilities))  # 3.4
~~~

Hàm chỉ cộng các xác suất biên. Nó không cần thông tin độc lập vì kỳ vọng tổng có tính tuyến tính.

### 13.3. Phương sai khi các chỉ báo độc lập

~~~python
def independent_count_variance(probabilities):
    if any(p < 0 or p > 1 for p in probabilities):
        raise ValueError("probabilities must be between 0 and 1")
    return sum(p * (1 - p) for p in probabilities)
~~~

Hàm này chỉ đúng khi các chỉ báo độc lập từng cặp (để các hiệp phương sai bằng 0). Nếu các sự kiện phụ thuộc, cần bổ sung các xác suất giao hoặc hiệp phương sai.

### 13.4. Tính phương sai tổng quát

Với ma trận hiệp phương sai \(\Sigma\) của vector chỉ báo:

\[
\mathbf{I}=(I_1,\ldots,I_n)^T,
\]

ta có:

\[
\boxed{
\operatorname{Var}(N)
=\mathbf{1}^T\Sigma\mathbf{1}.
}
\]

Ở đây \(\mathbf{1}\) là vector toàn số 1. Công thức này cộng tất cả phương sai trên đường chéo và hai lần mỗi hiệp phương sai ngoài đường chéo.

## 14. Quy trình giải bài toán bằng biến chỉ báo

Khi cần đếm số đối tượng hoặc sự kiện thỏa một điều kiện, hãy làm theo các bước:

1. **Xác định tập đối tượng:** có những sự kiện hoặc đối tượng nào cần xét?
2. **Định nghĩa chỉ báo:** đặt \(I_i=1\) khi đối tượng i thỏa điều kiện, ngược lại bằng 0.
3. **Viết tổng đếm:** \(N=\sum_i I_i\).
4. **Tính kỳ vọng:** dùng \(E[N]=\sum_iP(A_i)\), không tự thêm giả định độc lập.
5. **Nếu cần phân phối:** xác định các chỉ báo có độc lập lẫn nhau không và xác suất của chúng có bằng nhau không.
6. **Nếu cần phương sai:** tính từng \(p_i(1-p_i)\) và các hiệp phương sai.
7. **Nếu cần xác suất ít nhất một:** xét \(P(N\geq1)\), thường dùng biến cố đối hoặc bao hàm – loại trừ.
8. **Kiểm tra cách đếm:** mỗi đối tượng cần được đếm đúng một lần; nếu đếm cặp, bộ ba hoặc cấu hình, xác định rõ đơn vị đếm.

Kỹ thuật chỉ báo đặc biệt hữu ích khi việc liệt kê toàn bộ kết quả rất khó, nhưng xác suất của từng sự kiện thành phần lại dễ tính.

## 15. Những lỗi thường gặp

- **Nhầm biến chỉ báo với xác suất:** biến chỉ báo nhận 0 hoặc 1 trong mỗi kết quả; xác suất là một số cố định trong \([0,1]\).
- **Cho rằng \(I_A\) luôn bằng \(P(A)\):** chỉ báo là giá trị ngẫu nhiên, còn \(P(A)\) là kỳ vọng của nó.
- **Nhầm tổng chỉ báo với chỉ báo hợp:** \(N\) đếm số sự kiện; \(I_{\cup_iA_i}\) chỉ cho biết có ít nhất một sự kiện.
- **Giả định độc lập để tính kỳ vọng:** tính tuyến tính của kỳ vọng không cần độc lập.
- **Dùng công thức nhị thức khi xác suất khác nhau:** cần phân phối Poisson nhị thức nếu các chỉ báo độc lập nhưng không cùng p.
- **Bỏ qua hiệp phương sai trong phương sai:** nếu sự kiện phụ thuộc, phương sai tổng có các số hạng giao.
- **Nhầm không tương quan với độc lập:** hiệp phương sai bằng 0 không đủ kết luận độc lập nói chung.
- **Nhầm độc lập từng cặp với độc lập lẫn nhau:** với nhiều hơn hai biến, hai điều kiện này khác nhau.
- **Đồng nhất kỳ vọng với xác suất có ít nhất một:** \(E[N]\) và \(P(N\geq1)\) là hai đại lượng khác nhau.
- **Cộng xác suất các sự kiện không rời nhau:** muốn tính xác suất hợp phải tránh đếm trùng phần giao.
- **Đếm sai đơn vị:** trong bài toán ngày sinh, số cặp trùng không giống số người thuộc các cặp trùng.
- **Áp dụng công thức phương sai độc lập cho bài toán hộp rỗng:** các chỉ báo hộp rỗng phụ thuộc khi số bóng cố định.

## 16. Tự kiểm tra

1. Biến chỉ báo \(I_A\) được định nghĩa như thế nào?
2. Vì sao \(I_A^2=I_A\)?
3. Chứng minh \(E[I_A]=P(A)\).
4. Phương sai của một biến chỉ báo Bernoulli(p) bằng bao nhiêu?
5. Viết biến chỉ báo của giao và hợp hai sự kiện theo \(I_A,I_B\).
6. Nếu \(N\) là số sự kiện xảy ra trong \(A_1,\ldots,A_n\), hãy viết N dưới dạng tổng.
7. Vì sao \(E[N]=\sum_iP(A_i)\) không cần độc lập?
8. Khi nào N có phân phối nhị thức?
9. Phương sai của tổng chỉ báo có thêm những số hạng nào khi các sự kiện phụ thuộc?
10. Phân biệt độc lập từng cặp và độc lập lẫn nhau.
11. Vì sao \(E[N]\) không phải là \(P(N\geq1)\)?
12. Viết kỳ vọng số hộp rỗng khi n quả bóng được phân phối độc lập đều vào m hộp.

**Gợi ý trả lời:**

1. \(I_A=1\) nếu A xảy ra, bằng 0 nếu A không xảy ra.
2. Vì cả hai giá trị có thể 0 hoặc 1 đều thỏa \(x^2=x\).
3. \(E[I_A]=0(1-p)+1p=p=P(A)\).
4. \(p(1-p)\).
5. \(I_{A\cap B}=I_AI_B\), \(I_{A\cup B}=I_A+I_B-I_AI_B\).
6. \(N=\sum_{i=1}^{n}I_{A_i}\).
7. Do tính tuyến tính của kỳ vọng đúng với mọi tổng hữu hạn các biến ngẫu nhiên có kỳ vọng hữu hạn.
8. Khi các chỉ báo độc lập lẫn nhau và có cùng xác suất thành công p.
9. Các hiệp phương sai \(2\sum_{i<j}\operatorname{Cov}(I_i,I_j)\).
10. Độc lập từng cặp kiểm tra từng cặp biến; độc lập lẫn nhau yêu cầu phân tích nhân cho mọi tập con.
11. N có thể lớn hơn 1; kỳ vọng tính cả số lượng sự kiện, còn xác suất \(N\geq1\) chỉ đo việc có ít nhất một sự kiện.
12. \(E[N_0]=m(1-1/m)^n\).

## 17. Kết nối với các chủ đề tiếp theo

Biến chỉ báo chuyển một câu hỏi đếm thành tổng các biến ngẫu nhiên Bernoulli. Nhờ \(E[I_A]=P(A)\) và tính tuyến tính của kỳ vọng, ta có thể tính số lượng trung bình mà không cần biết toàn bộ phân phối chung hoặc giả định độc lập. Khi cần phương sai, hiệp phương sai cho biết sự phụ thuộc giữa các sự kiện ảnh hưởng đến độ biến động của tổng như thế nào.

Kỹ thuật này được dùng trong bài toán ngày sinh, phân phối vật thể vào hộp, đồ thị ngẫu nhiên, độ tin cậy hệ thống, kiểm thử thuật toán và phân tích dữ liệu. Nó cũng là nền tảng để nghiên cứu các bất đẳng thức xác suất, luật số lớn và xấp xỉ phân phối của tổng nhiều biến ngẫu nhiên.
