# Phương sai của tổng và vai trò của giả thiết độc lập

Tổng thời gian của nhiều giai đoạn có thể ổn định hoặc biến động mạnh, dù từng giai đoạn có cùng phân bố riêng. Điểm khác biệt nằm ở cách các giai đoạn cùng tăng, cùng giảm hoặc bù trừ cho nhau. Vì vậy, biết phương sai từng thành phần chưa đủ để tính phương sai tổng nếu chưa biết quan hệ giữa chúng.

Công thức tổng quát dùng **hiệp phương sai** để giữ lại thông tin đó. Giả thiết độc lập là một điều kiện đủ làm các hiệp phương sai bằng 0, nhưng không phải điều kiện cần. Phân biệt những mức yêu cầu này giúp áp dụng đúng công thức cho số lỗi, chi phí thuật toán, trung bình quan sát và các phép đo ghép cặp.

## 1. Điều kiện và các khái niệm cần dùng

Trong bài, các biến \(X_1,\ldots,X_n\) có mômen bậc hai hữu hạn:

\[
\mathbb E[X_i^2]<\infty.
\]

Điều kiện này bảo đảm kỳ vọng, phương sai và các hiệp phương sai cần thiết đều hữu hạn.

Phương sai của X là:

\[
\operatorname{Var}(X)
=\mathbb E[(X-\mathbb E[X])^2]
=\mathbb E[X^2]-(\mathbb E[X])^2.
\]

Hiệp phương sai của X và Y là:

\[
\boxed{
\operatorname{Cov}(X,Y)
=\mathbb E[(X-\mathbb E[X])(Y-\mathbb E[Y])]
=\mathbb E[XY]-\mathbb E[X]\mathbb E[Y].
}
\]

Nếu hai biến thường lệch khỏi trung bình theo cùng chiều, hiệp phương sai có thể dương. Nếu chúng có xu hướng bù trừ theo hai chiều ngược nhau, nó có thể âm. Dấu này nói về trung bình tích độ lệch, không khẳng định một quan hệ nhân quả.

Hai biến có hiệp phương sai bằng 0 được gọi là không tương quan. Đây là một tính chất yếu hơn độc lập.

## 2. Suy ra phương sai của tổng hai biến

Đặt \(\mu_X=\mathbb E[X]\), \(\mu_Y=\mathbb E[Y]\). Nhờ tính tuyến tính:

\[
(X+Y)-\mathbb E[X+Y]
=(X-\mu_X)+(Y-\mu_Y).
\]

Bình phương rồi lấy kỳ vọng:

\[
\begin{aligned}
\operatorname{Var}(X+Y)
={}&\mathbb E[(X-\mu_X)^2]
+\mathbb E[(Y-\mu_Y)^2]\\
&+2\mathbb E[(X-\mu_X)(Y-\mu_Y)].
\end{aligned}
\]

Vì vậy:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
}
\]

Số hạng chéo xuất hiện ngay từ phép khai triển \((a+b)^2\). Bỏ nó mà chưa có căn cứ là bỏ một phần của phép tính.

Tương tự:

\[
\boxed{
\operatorname{Var}(X-Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
-2\operatorname{Cov}(X,Y).
}
\]

Dù có dấu trừ ở biến Y, phương sai của riêng Y vẫn được cộng vì hệ số bị bình phương. Phần thay đổi dấu là hiệp phương sai.

### 2.1. Ví dụ số

Nếu:

\[
\operatorname{Var}(X)=4,\quad
\operatorname{Var}(Y)=9,\quad
\operatorname{Cov}(X,Y)=3,
\]

thì:

\[
\operatorname{Var}(X+Y)=4+9+6=19,
\]

\[
\operatorname{Var}(X-Y)=4+9-6=7.
\]

Hiệp phương sai dương làm tổng biến động hơn nhưng có thể làm hiệu ổn định hơn, vì các biến cùng tăng hoặc giảm được bù trừ khi lấy hiệu.

## 3. Công thức tổng quát cho nhiều biến

Với:

\[
S=\sum_{i=1}^{n}X_i,
\]

khai triển bình phương tổng các độ lệch cho:

\[
\boxed{
\operatorname{Var}(S)
=\sum_{i=1}^{n}\operatorname{Var}(X_i)
+2\sum_{1\le i<j\le n}\operatorname{Cov}(X_i,X_j).
}
\]

Có thể viết tương đương:

\[
\operatorname{Var}(S)
=\sum_{i=1}^{n}\sum_{j=1}^{n}\operatorname{Cov}(X_i,X_j),
\]

vì \(\operatorname{Cov}(X_i,X_i)=\operatorname{Var}(X_i)\) và hiệp phương sai đối xứng.

Ở công thức thứ nhất, mỗi cặp không thứ tự \(i<j\) được tính một lần rồi nhân 2. Không vừa duyệt mọi cặp có thứ tự \(i\ne j\) vừa nhân thêm 2, vì như vậy sẽ đếm gấp đôi phần chéo.

### 3.1. Tổng có trọng số

Nếu a, \(a_1,\ldots,a_n\) là những hằng số:

\[
T=a+\sum_{i=1}^{n}a_iX_i,
\]

thì:

\[
\boxed{
\operatorname{Var}(T)
=\sum_i a_i^2\operatorname{Var}(X_i)
+2\sum_{i<j}a_ia_j\operatorname{Cov}(X_i,X_j).
}
\]

Hằng số a không làm đổi phương sai. Đổi thang đo X thành cX làm phương sai nhân với \(c^2\), không phải c.

Nếu \(\Sigma\) là ma trận có phần tử \(\Sigma_{ij}=\operatorname{Cov}(X_i,X_j)\), có thể viết gọn:

\[
\operatorname{Var}(T)=\mathbf a^{\mathsf T}\Sigma\mathbf a.
\]

Ma trận hiệp phương sai luôn nửa xác định dương, nên biểu thức này không âm với mọi hệ số thực.

## 4. Độc lập giúp rút gọn ở bước nào?

Nếu X và Y độc lập, với mômen bậc hai hữu hạn, thì:

\[
\mathbb E[XY]=\mathbb E[X]\mathbb E[Y].
\]

Suy ra:

\[
\operatorname{Cov}(X,Y)=0.
\]

Do đó, nếu \(X_1,\ldots,X_n\) độc lập từng đôi:

\[
\boxed{
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=\sum_{i=1}^{n}\operatorname{Var}(X_i).
}
\]

Độc lập đồng thời cũng bảo đảm kết luận này vì nó kéo theo độc lập từng đôi. Nhưng để rút gọn phương sai, không cần mức yêu cầu mạnh đến độc lập đồng thời: chỉ cần các hiệp phương sai đôi bằng 0.

Chuỗi điều kiện đủ là:

\[
\text{độc lập đồng thời}
\Longrightarrow\text{độc lập từng đôi}
\Longrightarrow\text{không tương quan từng đôi}
\Longrightarrow\text{phương sai của tổng bằng tổng phương sai}.
\]

Các chiều đảo nói chung không đúng.

### 4.1. Cộng kỳ vọng và cộng phương sai có yêu cầu khác nhau

| Đại lượng | Công thức luôn dùng được khi các mômen cần thiết hữu hạn | Điều kiện để bỏ phần phụ thuộc |
|---|---|---|
| Kỳ vọng tổng | \(\mathbb E[\sum_iX_i]=\sum_i\mathbb E[X_i]\) | Không cần độc lập |
| Phương sai tổng | Tổng phương sai cộng hai lần tổng hiệp phương sai | Các hiệp phương sai phải triệt tiêu trong tổng |

Không tương quan từng đôi là điều kiện đủ đơn giản để mọi số hạng chéo bằng 0. Với từ ba biến trở lên, tổng các hiệp phương sai cũng có thể bằng 0 do phần dương và phần âm bù nhau, dù không phải từng số hạng đều bằng 0.

Vì vậy, việc một tổng cụ thể có phương sai cộng được chưa chứng minh các thành phần độc lập hoặc thậm chí không tương quan từng đôi.

## 5. Phụ thuộc nhưng vẫn có phương sai cộng được

Cho X nhận \(-1,0,1\) với xác suất bằng nhau, và đặt \(Y=X^2\). Ta có:

\[
\mathbb E[X]=0,\qquad\mathbb E[Y]=\frac23,
\qquad\mathbb E[XY]=0.
\]

Do đó:

\[
\operatorname{Cov}(X,Y)=0.
\]

Hai phương sai là:

\[
\operatorname{Var}(X)=\frac23,
\qquad\operatorname{Var}(Y)=\frac29.
\]

Vì vậy:

\[
\operatorname{Var}(X+Y)=\frac23+\frac29=\frac89.
\]

Nhưng X và Y không độc lập: biết X xác định được Y. Sự phụ thuộc phi tuyến không nhất thiết tạo hiệp phương sai khác 0.

Ngược lại, nếu \(Y=X\) và X có phương sai \(\sigma^2>0\), thì:

\[
\operatorname{Var}(X+Y)=\operatorname{Var}(2X)=4\sigma^2,
\]

khác tổng hai phương sai \(2\sigma^2\). Nếu \(Y=-X\), tổng bằng 0 và phương sai bằng 0 dù mỗi thành phần vẫn có phương sai \(\sigma^2\).

Cùng các mức biến động riêng, quan hệ phụ thuộc có thể làm tổng biến động nhiều hơn hoặc ít hơn đáng kể.

## 6. Tổng chỉ báo và số lượng lỗi

Cho biến cố \(A_i\) có xác suất \(p_i\), và:

\[
I_i=\mathbf 1_{A_i},\qquad N=\sum_{i=1}^{n}I_i.
\]

N là số sự kiện xảy ra. Vì \(I_i^2=I_i\):

\[
\operatorname{Var}(I_i)=p_i-p_i^2=p_i(1-p_i).
\]

Ngoài ra:

\[
\operatorname{Cov}(I_i,I_j)
=P(A_i\cap A_j)-p_ip_j.
\]

Do đó:

\[
\boxed{
\operatorname{Var}(N)
=\sum_i p_i(1-p_i)
+2\sum_{i<j}\bigl(P(A_i\cap A_j)-p_ip_j\bigr).
}
\]

Kỳ vọng \(\mathbb E[N]=\sum_i p_i\) chỉ cần các xác suất riêng, còn phương sai cần thêm thông tin giao đôi.

Nếu các chỉ báo độc lập từng đôi, phần chéo bằng 0. Nếu cùng có xác suất p:

\[
\operatorname{Var}(N)=np(1-p).
\]

Nhưng chỉ từ công thức phương sai này chưa được kết luận N có phân phối nhị thức. Để dùng công thức nhị thức quen thuộc như một hệ quả của các phép thử, điều kiện đủ là các chỉ báo độc lập đồng thời và cùng tham số p.

### 6.1. Cùng số lỗi kỳ vọng, mức biến động rất khác

Có 100 tác vụ, mỗi tác vụ lỗi với xác suất 0.01.

Trong mô hình độc lập:

\[
\mathbb E[N]=1,
\qquad\operatorname{Var}(N)=100\cdot0.01\cdot0.99=0.99.
\]

Trong một mô hình lỗi chung, hoặc cả 100 cùng lỗi với xác suất 0.01, hoặc không tác vụ nào lỗi với xác suất 0.99. Khi đó \(N=100B\), với B là chỉ báo lỗi chung:

\[
\mathbb E[N]=100\cdot0.01=1,
\]

\[
\operatorname{Var}(N)=100^2\cdot0.01\cdot0.99=99.
\]

Các xác suất lỗi riêng và số lỗi kỳ vọng giống nhau, nhưng phương sai khác nhau 100 lần. Một nguyên nhân chung có thể tạo ra những đợt lỗi tập trung mà mô hình độc lập bỏ sót.

## 7. Độc lập từng đôi đủ cho phương sai, chưa đủ cho phân phối tổng

Chọn đều một trong bốn bộ bit:

\[
000,\quad011,\quad101,\quad110.
\]

Gọi \(I_1,I_2,I_3\) là các bit, và \(N=I_1+I_2+I_3\). Mỗi bit bằng 1 với xác suất \(1/2\). Mỗi cặp đều có bốn tổ hợp 00, 01, 10, 11 với xác suất \(1/4\), nên các bit độc lập từng đôi.

Vì vậy:

\[
\operatorname{Var}(N)=3\cdot\frac12\cdot\frac12=\frac34.
\]

Nhưng phân phối thực tế của N là:

\[
P(N=0)=\frac14,
\qquad P(N=2)=\frac34.
\]

N không thể bằng 1 hoặc 3, nên không có phân phối \(\operatorname{Bin}(3,1/2)\), dù kỳ vọng và phương sai trùng với phân phối đó.

Những mômen bậc hai chỉ thấy các giao đôi. Phân phối đầy đủ có thể phụ thuộc những quan hệ đồng thời của ba hoặc nhiều thành phần.

## 8. Lấy mẫu không hoàn lại tạo hiệp phương sai âm

Có một tập M phần tử, trong đó K phần tử thuộc loại cần đếm. Lấy đều n phần tử theo thứ tự, không hoàn lại, với \(1\le n\le M\), \(M\ge2\). Đặt:

\[
p=\frac KM,
\qquad I_i=\mathbf 1_{\{\text{lần lấy thứ i thuộc loại cần đếm}\}}.
\]

Mỗi vị trí riêng có xác suất p. Với \(i\ne j\):

\[
P(I_i=1,I_j=1)=\frac KM\frac{K-1}{M-1}.
\]

Suy ra:

\[
\begin{aligned}
\operatorname{Cov}(I_i,I_j)
&=\frac{K(K-1)}{M(M-1)}-\frac{K^2}{M^2}\\
&=-\frac{p(1-p)}{M-1}.
\end{aligned}
\]

Một lần đã lấy được phần tử thuộc loại đó làm giảm cơ hội lấy tiếp cùng loại, nên có hiệp phương sai âm.

Với \(N=\sum_{i=1}^{n}I_i\):

\[
\begin{aligned}
\operatorname{Var}(N)
&=np(1-p)-n(n-1)\frac{p(1-p)}{M-1}\\
&=\boxed{np(1-p)\frac{M-n}{M-1}}.
\end{aligned}
\]

Hệ số \((M-n)/(M-1)\) làm phương sai nhỏ hơn mô hình n lần lấy độc lập có hoàn lại. Khi \(n=M\), ta lấy toàn bộ tập, N luôn bằng K và phương sai bằng 0.

Ví dụ, M bằng 10, K bằng 4, n bằng 5:

\[
\operatorname{Var}(N)
=5\cdot0.4\cdot0.6\cdot\frac59=\frac23.
\]

Nếu dùng sai mô hình độc lập, ta sẽ tính 1.2. Đây là một tình huống việc bỏ phụ thuộc làm phương sai lớn hơn thực tế, khác với ví dụ lỗi chung ở phần trước.

## 9. Phương sai của trung bình

Với:

\[
\bar X_n=\frac1n\sum_{i=1}^{n}X_i,
\]

ta có:

\[
\boxed{
\operatorname{Var}(\bar X_n)
=\frac1{n^2}\left(
\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\right).
}
\]

Nếu các thành phần không tương quan từng đôi và cùng phương sai \(\sigma^2\):

\[
\boxed{\operatorname{Var}(\bar X_n)=\frac{\sigma^2}{n}.}
\]

Độ lệch chuẩn của trung bình là \(\sigma/\sqrt n\). Công thức này không chỉ cần các quan sát có cùng phân phối riêng; nó còn cần kiểm soát phần hiệp phương sai.

### 9.1. Khi mọi cặp có cùng tương quan

Giả sử các phương sai đều bằng \(\sigma^2>0\) và mọi cặp khác nhau có tương quan \(\rho\), nên hiệp phương sai bằng \(\rho\sigma^2\). Khi đó:

\[
\boxed{
\operatorname{Var}(\bar X_n)
=\frac{\sigma^2}{n}\bigl(1+(n-1)\rho\bigr).
}
\]

Với \(n=100\), \(\rho=0.1\):

\[
\operatorname{Var}(\bar X_n)=0.109\sigma^2,
\]

trong khi mô hình không tương quan cho \(0.01\sigma^2\). Một tương quan đôi dương không quá lớn vẫn có thể tạo ảnh hưởng đáng kể vì có rất nhiều cặp.

Không phải mọi số \(\rho\in[-1,1]\) đều cho một mô hình tương quan đều hợp lệ ở n chiều. Ma trận hiệp phương sai nửa xác định dương yêu cầu:

\[
-\frac1{n-1}\le\rho\le1
\]

khi \(n\ge2\). Đặc biệt, không thể giữ một tương quan âm cố định cho mọi cặp rồi tăng n không giới hạn.

## 10. Nhiễu chung không biến mất bằng cách lặp nhiều lần

Một mô hình đơn giản cho các phép đo là:

\[
X_i=\mu+Z+\varepsilon_i.
\]

Trong đó:

- Z là tác động chung cho cả nhóm phép đo, có phương sai \(\tau^2\).
- Các \(\varepsilon_i\) độc lập với nhau và độc lập với Z, có kỳ vọng 0 và cùng phương sai \(\sigma^2\).
- \(\mathbb E[Z]=0\).

Ta có:

\[
\operatorname{Var}(X_i)=\tau^2+\sigma^2,
\]

và với \(i\ne j\):

\[
\operatorname{Cov}(X_i,X_j)=\tau^2.
\]

Trung bình nhóm là:

\[
\bar X_n=\mu+Z+\frac1n\sum_i\varepsilon_i,
\]

nên:

\[
\boxed{\operatorname{Var}(\bar X_n)=\tau^2+\frac{\sigma^2}{n}.}
\]

Phần nhiễu riêng giảm khi n tăng, nhưng tác động chung vẫn còn. Nếu \(\tau^2>0\), phương sai trung bình không tiến về 0 trong mô hình này.

Trong phép đo hiệu năng, Z có thể biểu diễn một điều kiện chung của cả lượt thí nghiệm như trạng thái tải. Lặp thêm nhiều phép đo trong cùng điều kiện không tương đương với tạo ra nhiều điều kiện độc lập mới.

Đây là một lý do phải xác định đúng đơn vị độc lập: các thao tác trong một lượt, các lượt chạy hay các nhóm thí nghiệm có thể có cấu trúc phụ thuộc khác nhau.

## 11. Hiệp phương sai dương có thể hữu ích khi so sánh ghép cặp

Giả sử hai thuật toán được đo trên cùng một đầu vào, với chi phí X và Y. Ta quan tâm hiệu:

\[
D=X-Y.
\]

Phương sai của chênh lệch là:

\[
\operatorname{Var}(D)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
-2\operatorname{Cov}(X,Y).
\]

Nếu đầu vào khó làm cả hai cùng chậm, hiệp phương sai dương có thể giúp hiệu D ổn định hơn, vì ảnh hưởng chung bị trừ đi.

Ví dụ, \(\operatorname{Var}(X)=\operatorname{Var}(Y)=100\), hiệp phương sai bằng 80:

\[
\operatorname{Var}(D)=100+100-160=40.
\]

Nếu hai phép đo thực sự độc lập với cùng các phương sai riêng, phương sai hiệu sẽ là 200. Việc dùng đúng cặp quan sát thay đổi lượng thông tin về chênh lệch.

Tuy nhiên, chỉ được dùng các cặp tương ứng theo mô hình. Ghép tùy ý thời gian của một đầu vào với thời gian của đầu vào khác có thể làm sai hiệp phương sai. Quan hệ phụ thuộc cần được giữ đúng, không phải luôn bị loại bỏ.

## 12. Cách kiểm tra một phép tính phương sai tổng

Có thể thực hiện theo trình tự:

1. Viết đại lượng cần tính thành tổng hoặc tổ hợp tuyến tính của các biến cụ thể.
2. Kiểm tra các mômen bậc hai hữu hạn và đơn vị của các thành phần.
3. Viết công thức đầy đủ có hiệp phương sai.
4. Chỉ cho một số hạng chéo bằng 0 khi có căn cứ: độc lập, không tương quan hoặc một phép tính trực tiếp.
5. Nếu thiếu thông tin phụ thuộc, giữ công thức theo các hiệp phương sai hoặc đưa ra cận phù hợp.
6. Kiểm tra kết quả không âm và có đơn vị bình phương của đại lượng đang xét.

Với hai biến có phương sai \(\sigma_X^2,\sigma_Y^2\), bất đẳng thức Cauchy–Schwarz cho:

\[
|\operatorname{Cov}(X,Y)|\le\sigma_X\sigma_Y.
\]

Do đó:

\[
\boxed{
(\sigma_X-\sigma_Y)^2
\le\operatorname{Var}(X+Y)
\le(\sigma_X+\sigma_Y)^2.
}
\]

Các cận này có thể dùng khi chỉ biết hai phương sai riêng. Chúng không xác định một giá trị duy nhất, nhưng cho biết phạm vi luôn đúng của phương sai tổng.

## 13. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Cộng phương sai như cộng kỳ vọng trong mọi trường hợp | Bỏ các số hạng chéo | Viết công thức có hiệp phương sai trước |
| Cho rằng cùng phân phối riêng là độc lập | Phân phối riêng không xác định quan hệ chung | Xét giả định hoặc phân phối chung |
| Đòi độc lập đồng thời chỉ để cộng phương sai | Mạnh hơn yêu cầu cần dùng | Không tương quan từng đôi đã đủ |
| Coi cộng phương sai được là chứng minh độc lập | Phụ thuộc phi tuyến hoặc triệt tiêu vẫn có thể xảy ra | Kiểm tra độc lập bằng định nghĩa riêng |
| Trừ phương sai khi tính phương sai của hiệu | Hệ số của từng biến phải bình phương | Chỉ dấu của phần hiệp phương sai thay đổi |
| Cộng độ lệch chuẩn của các biến độc lập | Đại lượng cộng được là phương sai | Cộng phương sai rồi lấy căn |
| Dùng \(\sigma^2/n\) cho dữ liệu có nhiễu chung | Các hiệp phương sai chưa bằng 0 | Giữ phần biến động chung trong mô hình |
| Coi tổng chỉ báo có phương sai nhị thức thì cũng có phân phối nhị thức | Hai mômen không xác định PMF | Kiểm tra độc lập đồng thời và tham số khi cần PMF |
| Coi phụ thuộc luôn làm phương sai tăng | Hiệp phương sai có thể âm | Xem dấu và hệ số của từng cặp |

## 14. Bài tập tự kiểm tra

### Bài 1: Tổng và hiệu

Cho \(\operatorname{Var}(X)=9\), \(\operatorname{Var}(Y)=4\), \(\operatorname{Cov}(X,Y)=-1\). Tính phương sai của tổng và hiệu.

**Lời giải:**

\[
\operatorname{Var}(X+Y)=9+4-2=11,
\]

\[
\operatorname{Var}(X-Y)=9+4+2=15.
\]

### Bài 2: Tổng có trọng số

Với các dữ kiện của Bài 1, tính \(\operatorname{Var}(2X-3Y)\).

**Lời giải:**

\[
\operatorname{Var}(2X-3Y)
=4\cdot9+9\cdot4+2\cdot2\cdot(-3)\cdot(-1)=84.
\]

### Bài 3: Trung bình không tương quan

Có 25 biến không tương quan từng đôi, cùng phương sai 100. Tính phương sai và độ lệch chuẩn của trung bình.

**Lời giải:** Phương sai bằng \(100/25=4\), độ lệch chuẩn bằng 2. Không cần độc lập đồng thời để có kết quả phương sai này.

### Bài 4: Lỗi chung

Có 10 chỉ báo lỗi đều bằng cùng một biến B, với \(P(B=1)=0.1\). Tính phương sai tổng số lỗi.

**Lời giải:** Tổng bằng \(10B\), nên:

\[
\operatorname{Var}(10B)=100\cdot0.1\cdot0.9=9.
\]

Cộng riêng các phương sai mà bỏ hiệp phương sai sẽ chỉ cho 0.9, không đúng với mô hình.

### Bài 5: Lấy mẫu không hoàn lại

Một tập có 20 phần tử, gồm 5 phần tử đánh dấu. Lấy đều 4 phần tử không hoàn lại. Tính phương sai số phần tử đánh dấu lấy được.

**Lời giải:** \(p=5/20=1/4\). Do đó:

\[
\operatorname{Var}(N)
=4\cdot\frac14\cdot\frac34\cdot\frac{20-4}{20-1}
=\frac{12}{19}.
\]

### Bài 6: Giới hạn của việc lấy trung bình

Trong mô hình \(X_i=\mu+Z+\varepsilon_i\), cho \(\operatorname{Var}(Z)=4\), \(\operatorname{Var}(\varepsilon_i)=9\), với các giả định độc lập đã nêu. Phương sai trung bình n quan sát tiến tới bao nhiêu khi n tăng?

**Lời giải:**

\[
\operatorname{Var}(\bar X_n)=4+\frac9n\longrightarrow4.
\]

Phần nhiễu chung không biến mất khi chỉ tăng số phép đo trong cùng nhóm điều kiện.

## 15. Các điểm cần ghi nhớ

Phương sai tổng bằng tổng phương sai cộng các hiệp phương sai chéo. Độc lập làm những số hạng chéo bằng 0, nhưng không tương quan từng đôi đã là điều kiện đủ để cộng phương sai. Tính tuyến tính của kỳ vọng có phạm vi rộng hơn và không cần những điều kiện đó.

Quan hệ phụ thuộc có thể làm phương sai tổng tăng hoặc giảm. Với tổng chỉ báo, kỳ vọng cần xác suất riêng còn phương sai cần các xác suất giao đôi; phân phối đầy đủ có thể cần thông tin đồng thời mạnh hơn nữa.

Khi phân tích nhiều lượt chạy hoặc trung bình quan sát, cần kiểm tra ảnh hưởng của điều kiện chung và cách ghép các thành phần. Công thức \(\sigma^2/n\) chỉ phản ánh đúng mức biến động khi phần hiệp phương sai đã được xử lý theo mô hình phù hợp.