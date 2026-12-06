# Phương sai của tổng và vai trò của giả thiết độc lập

Khi một đại lượng được tạo thành từ nhiều biến ngẫu nhiên, ta thường muốn biết tổng đó biến động mạnh đến mức nào. Ví dụ, tổng thời gian xử lý của nhiều tác vụ, tổng số yêu cầu thành công trong một nhóm máy chủ, hoặc sai số tổng hợp từ nhiều phép đo đều phụ thuộc vào độ biến động của từng thành phần và mối liên hệ giữa chúng.

Phương sai của tổng không phải lúc nào cũng bằng tổng các phương sai. Công thức tổng quát còn chứa các **hiệp phương sai**, đo mức độ hai biến ngẫu nhiên cùng thay đổi. Giả thiết độc lập làm các hiệp phương sai bằng 0 và cho phép cộng phương sai trực tiếp. Hiểu rõ điều kiện này giúp tránh đánh giá sai độ bất định trong xác suất, thống kê và phân tích thuật toán.

## 1. Phương sai và hiệp phương sai

Với biến ngẫu nhiên \(X\) có kỳ vọng hữu hạn và mômen bậc hai hữu hạn, phương sai được định nghĩa:

\[
\operatorname{Var}(X)
=\mathbb{E}\left[(X-\mathbb{E}[X])^2\right].
\]

Phương sai đo mức độ phân tán của X quanh kỳ vọng. Khai triển bình phương cho ta công thức tương đương:

\[
\boxed{
\operatorname{Var}(X)
=\mathbb{E}[X^2]-(\mathbb{E}[X])^2
}.
\]

Với hai biến ngẫu nhiên \(X,Y\) có mômen bậc hai hữu hạn, **hiệp phương sai** được định nghĩa:

\[
\boxed{
\operatorname{Cov}(X,Y)
=\mathbb{E}\left[
(X-\mathbb{E}[X])(Y-\mathbb{E}[Y])
\right]
}.
\]

Khai triển biểu thức:

\[
\operatorname{Cov}(X,Y)
=\mathbb{E}[XY]-\mathbb{E}[X]\mathbb{E}[Y].
\]

Hiệp phương sai cho biết xu hướng biến động chung:

- \(\operatorname{Cov}(X,Y)>0\): khi X lớn hơn mức trung bình, Y có xu hướng cũng lớn hơn mức trung bình.
- \(\operatorname{Cov}(X,Y)<0\): khi X lớn hơn mức trung bình, Y có xu hướng nhỏ hơn mức trung bình.
- \(\operatorname{Cov}(X,Y)=0\): X và Y không có quan hệ tuyến tính theo nghĩa hiệp phương sai; điều này chưa đủ để kết luận chúng độc lập.

Hiệp phương sai phụ thuộc đơn vị đo của hai biến. Hệ số tương quan chuẩn hóa hiệp phương sai về khoảng \([-1,1]\) khi hai phương sai đều dương:

\[
\rho_{X,Y}
=\frac{\operatorname{Cov}(X,Y)}
{\sqrt{\operatorname{Var}(X)\operatorname{Var}(Y)}}.
\]

## 2. Phương sai của tổng hai biến

Với hai biến ngẫu nhiên \(X,Y\), ta có:

\[
\operatorname{Var}(X+Y)
=\mathbb{E}\left[
((X-\mathbb{E}[X])+(Y-\mathbb{E}[Y]))^2
\right].
\]

Khai triển bình phương:

\[
\begin{aligned}
\operatorname{Var}(X+Y)
={}&\mathbb{E}[(X-\mathbb{E}[X])^2]\\
&+\mathbb{E}[(Y-\mathbb{E}[Y])^2]\\
&+2\mathbb{E}[(X-\mathbb{E}[X])(Y-\mathbb{E}[Y])].
\end{aligned}
\]

Nhận ra các thành phần lần lượt là phương sai của X, phương sai của Y và hiệp phương sai:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y)
}.
\]

Đây là công thức quan trọng nhất khi phân tích phương sai của tổng. Hai phương sai riêng chưa đủ để xác định phương sai tổng; ta còn cần biết X và Y có biến động cùng nhau hay không.

### Tổng và hiệu

Vì \(\operatorname{Cov}(X,-Y)=-\operatorname{Cov}(X,Y)\), ta có:

\[
\boxed{
\operatorname{Var}(X-Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
-2\operatorname{Cov}(X,Y)
}.
\]

Nếu X và Y có hiệp phương sai dương, hiệu của chúng có thể ít biến động hơn tổng. Nếu hiệp phương sai âm, hiệu có thể biến động mạnh hơn.

## 3. Công thức tổng quát cho nhiều biến

Cho \(X_1,X_2,\ldots,X_n\) có mômen bậc hai hữu hạn và đặt:

\[
S=X_1+X_2+\cdots+X_n.
\]

Khai triển bình phương tổng các độ lệch:

\[
\left(\sum_{i=1}^{n}(X_i-\mathbb{E}[X_i])\right)^2.
\]

Mỗi bình phương riêng tạo ra một phương sai; mỗi cặp khác nhau tạo ra hai lần hiệp phương sai. Do đó:

\[
\boxed{
\operatorname{Var}(S)
=\sum_{i=1}^{n}\operatorname{Var}(X_i)
+2\sum_{1\leq i<j\leq n}
\operatorname{Cov}(X_i,X_j)
}.
\]

Tổng thứ hai chạy qua mọi cặp chỉ số \(i<j\), vì mỗi cặp được tính đúng một lần trước khi nhân 2.

Nếu tổng có các hệ số:

\[
S=a_1X_1+\cdots+a_nX_n,
\]

thì:

\[
\boxed{
\operatorname{Var}(S)
=\sum_{i=1}^{n}a_i^2\operatorname{Var}(X_i)
+2\sum_{1\leq i<j\leq n}
a_i a_j\operatorname{Cov}(X_i,X_j)
}.
\]

Hệ số của từng phương sai được bình phương, còn hệ số của hiệp phương sai là tích hai hệ số tương ứng.

## 4. Độc lập làm hiệp phương sai bằng 0

Hai biến ngẫu nhiên X và Y được gọi là độc lập nếu thông tin về giá trị của biến này không làm thay đổi phân phối của biến kia. Khi X và Y độc lập và có mômen bậc hai hữu hạn:

\[
\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y].
\]

Vì vậy:

\[
\boxed{\operatorname{Cov}(X,Y)=0}.
\]

Thay vào công thức phương sai của tổng:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
}
\]

khi X và Y độc lập, với các phương sai hữu hạn.

Nếu \(X_1,\ldots,X_n\) độc lập từng đôi một và có phương sai hữu hạn, mọi hiệp phương sai giữa hai biến khác nhau đều bằng 0. Khi đó:

\[
\boxed{
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=\sum_{i=1}^{n}\operatorname{Var}(X_i)
}.
\]

Độc lập toàn bộ (mutual independence) là một giả thiết mạnh hơn độc lập từng đôi. Để cộng phương sai, độc lập từng đôi đã đủ; không cần độc lập toàn bộ.

## 5. Không độc lập không có nghĩa hiệp phương sai luôn khác 0

Chiều suy luận “độc lập thì hiệp phương sai bằng 0” đúng khi các kỳ vọng tồn tại. Chiều ngược lại nói chung không đúng:

\[
\operatorname{Cov}(X,Y)=0
\quad\centernot\Longrightarrow\quad
X,Y\text{ độc lập}.
\]

Hai biến không tương quan tuyến tính vẫn có thể phụ thuộc qua một quan hệ phi tuyến.

Ví dụ, cho X nhận đều một trong ba giá trị \(-1,0,1\), và đặt \(Y=X^2\). Khi đó:

\[
\mathbb{E}[X]=0,\qquad
\mathbb{E}[Y]=\frac23,\qquad
\mathbb{E}[XY]=\mathbb{E}[X^3]=0.
\]

Suy ra:

\[
\operatorname{Cov}(X,Y)
=0-0\cdot\frac23=0.
\]

Tuy nhiên Y được xác định hoàn toàn từ X: nếu biết \(X=0\) thì chắc chắn \(Y=0\), còn nếu biết \(X=-1\) hoặc \(X=1\) thì \(Y=1\). Vì vậy X và Y phụ thuộc.

Điều kiện chính xác để phương sai của tổng bằng tổng phương sai là tổng các hiệp phương sai giữa các cặp bằng 0:

\[
\sum_{i<j}\operatorname{Cov}(X_i,X_j)=0.
\]

Một điều kiện đủ đơn giản và thường được dùng là các biến không tương quan từng đôi một, tức từng hiệp phương sai đều bằng 0. Độc lập từng đôi là một điều kiện mạnh hơn để bảo đảm điều đó.

## 6. Ví dụ: Hai biến Bernoulli độc lập

Cho \(X_1,X_2\) là hai biến chỉ báo độc lập, mỗi biến nhận:

\[
P(X_i=1)=p,\qquad P(X_i=0)=1-p.
\]

Mỗi biến có:

\[
\mathbb{E}[X_i]=p,\qquad
\operatorname{Var}(X_i)=p(1-p).
\]

Đặt \(S=X_1+X_2\), là tổng số lần thành công trong hai phép thử. Vì hai biến độc lập:

\[
\operatorname{Var}(S)
=p(1-p)+p(1-p)
=2p(1-p).
\]

Với \(p=0.5\):

\[
\operatorname{Var}(S)=2\cdot0.5\cdot0.5=0.5.
\]

Phân phối của S là:

| Giá trị S | Xác suất |
|---:|---:|
| 0 | \(1/4\) |
| 1 | \(1/2\) |
| 2 | \(1/4\) |

Kết quả này cũng có thể kiểm tra trực tiếp bằng công thức \(\mathbb{E}[S^2]-(\mathbb{E}[S])^2\).

## 7. Ví dụ: Hai biến hoàn toàn phụ thuộc

Giữ nguyên một biến chỉ báo X với xác suất thành công \(p\), nhưng đặt:

\[
X_1=X_2=X.
\]

Hai biến có cùng phương sai \(p(1-p)\), nhưng chúng không độc lập. Hiệp phương sai là:

\[
\operatorname{Cov}(X_1,X_2)
=\operatorname{Cov}(X,X)
=\operatorname{Var}(X)
=p(1-p).
\]

Tổng \(S=X_1+X_2=2X\), nên:

\[
\operatorname{Var}(S)=4\operatorname{Var}(X)=4p(1-p).
\]

Nếu bỏ qua hiệp phương sai và chỉ cộng hai phương sai riêng, ta nhận \(2p(1-p)\), nhỏ hơn một nửa giá trị đúng. Với \(p=0.5\), phương sai thật là 1, còn phép cộng sai cho kết quả 0.5.

Ví dụ cho thấy các thành phần cùng chịu một yếu tố ngẫu nhiên có thể biến động đồng thời. Khi đó tổng có độ biến động lớn hơn dự đoán từ các phương sai riêng.

## 8. Ví dụ: Lấy mẫu không hoàn lại tạo hiệp phương sai âm

Một hộp có \(N=4\) vật, trong đó có \(K=2\) vật được đánh dấu. Chọn ngẫu nhiên hai vật liên tiếp, không hoàn lại. Đặt \(I_1,I_2\) lần lượt bằng 1 nếu vật ở lần chọn tương ứng được đánh dấu, và bằng 0 nếu không.

Xác suất một lần chọn được vật đánh dấu là:

\[
p=\frac{K}{N}=\frac12.
\]

Do đó:

\[
\operatorname{Var}(I_1)=\operatorname{Var}(I_2)
=p(1-p)=\frac14.
\]

Nếu lần chọn đầu đã lấy được vật đánh dấu, trong ba vật còn lại chỉ có một vật được đánh dấu. Vì vậy:

\[
P(I_2=1\mid I_1=1)=\frac13.
\]

Suy ra:

\[
\begin{aligned}
\mathbb{E}[I_1I_2]
&=P(I_1=1,I_2=1)\\
&=P(I_1=1)P(I_2=1\mid I_1=1)\\
&=\frac12\cdot\frac13=\frac16.
\end{aligned}
\]

Hiệp phương sai:

\[
\operatorname{Cov}(I_1,I_2)
=\frac16-\frac12\cdot\frac12
=-\frac1{12}.
\]

Đặt \(S=I_1+I_2\), là số vật được đánh dấu trong mẫu. Khi đó:

\[
\begin{aligned}
\operatorname{Var}(S)
&=\frac14+\frac14+2\left(-\frac1{12}\right)\\
&=\boxed{\frac13}.
\end{aligned}
\]

Nếu giả định sai rằng hai lần chọn độc lập, ta sẽ tính phương sai là \(1/2\), lớn hơn giá trị đúng \(1/3\). Việc không hoàn lại làm hai chỉ báo phụ thuộc âm: lấy được một vật đánh dấu ở lần đầu làm giảm khả năng lấy được vật đánh dấu ở lần sau.

Tổng quát, nếu chọn \(n\) vật từ quần thể \(N\) vật có \(K\) vật đánh dấu mà không hoàn lại, số vật đánh dấu \(S\) có phân phối siêu bội và:

\[
\boxed{
\operatorname{Var}(S)
=n p(1-p)\frac{N-n}{N-1},
\qquad p=\frac{K}{N}
}
\]

với \(N>1\). Hệ số \((N-n)/(N-1)\) phản ánh tác động của việc lấy mẫu không hoàn lại. Khi \(n=N\), toàn bộ quần thể được chọn nên số vật đánh dấu không còn ngẫu nhiên và phương sai bằng 0.

## 9. Tổng có trọng số và trung bình mẫu

Trong nhiều bài toán, các biến ngẫu nhiên có trọng số khác nhau. Với:

\[
S=a_1X_1+\cdots+a_nX_n,
\]

phương sai là:

\[
\operatorname{Var}(S)
=\sum_i a_i^2\operatorname{Var}(X_i)
+2\sum_{i<j}a_i a_j\operatorname{Cov}(X_i,X_j).
\]

Nếu các biến độc lập từng đôi một:

\[
\operatorname{Var}(S)
=\sum_i a_i^2\operatorname{Var}(X_i).
\]

Đặc biệt, với \(n\) biến độc lập cùng phân phối, có kỳ vọng \(\mu\) và phương sai \(\sigma^2\), trung bình mẫu:

\[
\overline{X}
=\frac{X_1+\cdots+X_n}{n}
\]

có:

\[
\mathbb{E}[\overline{X}]=\mu,\qquad
\boxed{\operatorname{Var}(\overline{X})=\frac{\sigma^2}{n}}.
\]

Kỳ vọng của trung bình mẫu vẫn bằng kỳ vọng của từng quan sát, trong khi phương sai giảm theo \(1/n\). Độ lệch chuẩn của trung bình mẫu giảm theo \(1/\sqrt{n}\).

Nếu các biến có tương quan, phương sai trung bình mẫu phải giữ các thành phần hiệp phương sai:

\[
\operatorname{Var}(\overline{X})
=\frac{1}{n^2}
\left(
\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\right).
\]

Do đó, tăng số lượng quan sát không tự động làm phương sai trung bình giảm theo \(1/n\); cấu trúc phụ thuộc giữa các quan sát cũng quan trọng.

## 10. Kết nối với hội tụ xác suất

Phương sai của tổng giải thích vì sao giả thiết độc lập thường xuất hiện trong các định lý về hội tụ.

Giả sử \(X_1,\ldots,X_n\) độc lập, cùng phân phối, có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2\). Với trung bình mẫu:

\[
\overline{X}_n=\frac1n\sum_{i=1}^{n}X_i,
\]

ta đã có:

\[
\mathbb{E}[\overline{X}_n]=\mu,\qquad
\operatorname{Var}(\overline{X}_n)=\frac{\sigma^2}{n}.
\]

Theo bất đẳng thức Chebyshev, với mọi \(\varepsilon>0\):

\[
\begin{aligned}
P(|\overline{X}_n-\mu|\geq\varepsilon)
&\leq
\frac{\operatorname{Var}(\overline{X}_n)}{\varepsilon^2}\\
&=\frac{\sigma^2}{n\varepsilon^2}.
\end{aligned}
\]

Khi \(n\to\infty\), vế phải tiến về 0. Vì vậy:

\[
\boxed{\overline{X}_n\xrightarrow{P}\mu}.
\]

Ký hiệu này có nghĩa trung bình mẫu hội tụ theo xác suất về kỳ vọng \(\mu\): với mọi sai số cố định dương, xác suất trung bình mẫu lệch khỏi \(\mu\) ít nhất bằng sai số đó tiến về 0.

Lập luận trên là một cách chứng minh luật số lớn yếu trong trường hợp các biến độc lập cùng phân phối và có phương sai hữu hạn. Thực tế, điều kiện độc lập từng đôi cùng kỳ vọng và phương sai hữu hạn như nhau cũng đủ cho lập luận Chebyshev này, vì nó đã bảo đảm phương sai tổng cộng được cộng trực tiếp.

Nếu các biến có tương quan dương mạnh, các thành phần hiệp phương sai có thể ngăn phương sai trung bình giảm về 0. Khi đó không thể dùng nguyên lập luận trên nếu chưa phân tích cấu trúc phụ thuộc.

## 11. Tính toán phương sai tổng bằng chương trình

Khi biết phương sai của từng biến và ma trận hiệp phương sai, ta có thể tính phương sai của tổng có trọng số. Đặt vectơ hệ số \(a\) và ma trận hiệp phương sai \(\Sigma\), công thức dạng ma trận là:

\[
\boxed{\operatorname{Var}(a^T X)=a^T\Sigma a}.
\]

Trong đó phần tử \(\Sigma_{ij}\) là \(\operatorname{Cov}(X_i,X_j)\), còn đường chéo chính chứa các phương sai.

Ví dụ Python:

~~~python
def variance_of_weighted_sum(weights, covariance):
    n = len(weights)
    if len(covariance) != n or any(len(row) != n for row in covariance):
        raise ValueError("Covariance matrix must be square and match weights")

    total = 0.0
    for i in range(n):
        for j in range(n):
            total += weights[i] * covariance[i][j] * weights[j]
    return total


variances_and_covariances = [
    [0.25, 0.0],
    [0.0, 0.25],
]

print(variance_of_weighted_sum(
    [1, 1], variances_and_covariances
))  # 0.5
~~~

Ma trận trong ví dụ biểu diễn hai biến có phương sai \(0.25\) và hiệp phương sai bằng 0, nên phương sai tổng là \(0.5\). Khi nhập dữ liệu thực tế, ma trận hiệp phương sai phải đối xứng và phù hợp với các phương sai trên đường chéo. Ma trận hợp lệ còn phải nửa xác định dương; nếu dữ liệu ước lượng tạo ra ma trận không thỏa điều kiện này, cần kiểm tra lại cách tính hoặc dữ liệu.

## 12. Quy trình giải bài toán

Khi cần tính phương sai của một tổng:

1. Viết tổng dưới dạng \(S=\sum_i a_iX_i\).
2. Xác định phương sai của từng biến và kiểm tra chúng hữu hạn.
3. Xác định các cặp biến có độc lập hoặc ít nhất không tương quan hay không.
4. Nếu có thông tin phụ thuộc, tính hiệp phương sai từng cặp.
5. Thay vào công thức tổng quát, chú ý hệ số \(a_i a_j\) và hệ số 2 trước tổng cặp.
6. Kiểm tra kết quả không âm, phù hợp với đơn vị và các trường hợp đặc biệt.

Nếu bài toán khẳng định các biến độc lập, có thể bỏ các hiệp phương sai. Nếu đề chỉ cho biết các biến có cùng phân phối hoặc cùng kỳ vọng, chưa đủ cơ sở để bỏ các thành phần này.

## 13. Lỗi thường gặp

- **Luôn cộng các phương sai:** công thức đó chỉ đúng khi các hiệp phương sai giữa các cặp bằng 0.
- **Coi không tương quan là độc lập:** hiệp phương sai bằng 0 chỉ loại bỏ quan hệ tuyến tính, không loại bỏ mọi dạng phụ thuộc.
- **Dùng độc lập toàn bộ như điều kiện bắt buộc:** độc lập từng đôi đã đủ để phương sai của tổng bằng tổng phương sai.
- **Quên hệ số 2:** trong công thức tổng quát, mỗi hiệp phương sai xuất hiện hai lần khi khai triển bình phương.
- **Bỏ qua dấu của hệ số:** với tổng có trọng số, thành phần hiệp phương sai mang hệ số \(2a_i a_j\), có thể âm nếu hai hệ số trái dấu.
- **Nhầm kỳ vọng và phương sai:** kỳ vọng cộng tuyến tính dù không cần độc lập; phương sai của tổng cần xét hiệp phương sai.
- **Giả định lấy mẫu không hoàn lại là độc lập:** các lần chọn phụ thuộc nhau vì thành phần quần thể thay đổi.
- **Kết luận hội tụ chỉ từ số lượng mẫu:** cần kiểm tra phương sai của trung bình mẫu hoặc điều kiện của định lý hội tụ tương ứng.

## 14. Bài tập tự kiểm tra

**Bài 1.** Cho \(\operatorname{Var}(X)=4\), \(\operatorname{Var}(Y)=9\) và \(\operatorname{Cov}(X,Y)=2\). Tính \(\operatorname{Var}(X+Y)\).

**Đáp án:**

\[
\operatorname{Var}(X+Y)=4+9+2\cdot2=17.
\]

**Bài 2.** X và Y độc lập, mỗi biến có phương sai 5. Tính phương sai của \(3X-2Y\).

**Đáp án:** Do độc lập nên hiệp phương sai bằng 0:

\[
\operatorname{Var}(3X-2Y)
=3^2\cdot5+(-2)^2\cdot5=65.
\]

**Bài 3.** Cho \(X_1=X_2=X\) và \(\operatorname{Var}(X)=0.25\). Tính phương sai của \(X_1+X_2\).

**Đáp án:** Hai biến giống nhau nên hiệp phương sai bằng \(0.25\):

\[
\operatorname{Var}(X_1+X_2)
=0.25+0.25+2(0.25)=1.
\]

**Bài 4.** Nếu \(\operatorname{Cov}(X,Y)=0\), có thể kết luận X và Y độc lập không?

**Đáp án:** Không. Ví dụ \(Y=X^2\) với X nhận đều các giá trị \(-1,0,1\) cho hiệp phương sai bằng 0 nhưng Y phụ thuộc hoàn toàn vào X.

**Bài 5.** Có 10 biến độc lập cùng phương sai 4. Tính phương sai tổng và phương sai trung bình của chúng.

**Đáp án:**

\[
\operatorname{Var}\left(\sum_{i=1}^{10}X_i\right)
=10\cdot4=40,
\]

\[
\operatorname{Var}\left(\frac1{10}\sum_{i=1}^{10}X_i\right)
=\frac{40}{100}=0.4.
\]

**Bài 6.** Trong một mẫu không hoàn lại, hai chỉ báo \(I_1,I_2\) có phương sai mỗi biến bằng \(1/4\) và hiệp phương sai bằng \(-1/12\). Tính phương sai của tổng.

**Đáp án:**

\[
\operatorname{Var}(I_1+I_2)
=\frac14+\frac14+2\left(-\frac1{12}\right)
=\frac13.
\]

**Bài 7.** Các biến độc lập cùng phân phối có phương sai \(\sigma^2=9\). Dùng bất đẳng thức Chebyshev để chặn xác suất trung bình của 100 biến lệch khỏi kỳ vọng ít nhất 0.5.

**Đáp án:**

\[
P(|\overline{X}_{100}-\mu|\geq0.5)
\leq\frac{9}{100\cdot0.5^2}
=0.36.
\]

Phương sai của tổng phản ánh cả độ biến động riêng của từng thành phần lẫn mối liên hệ giữa chúng. Giả thiết độc lập cho phép loại bỏ các hiệp phương sai, nhưng khi các biến phụ thuộc, cần giữ và phân tích những thành phần này trước khi kết luận về độ biến động hoặc hội tụ.
