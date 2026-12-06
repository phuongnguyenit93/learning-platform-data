# Kỳ vọng trong trường hợp rời rạc và liên tục

Kỳ vọng của một biến ngẫu nhiên là trung bình có trọng số của các giá trị mà biến đó có thể nhận, trong đó trọng số là xác suất tương ứng. Với biến ngẫu nhiên rời rạc, ta tính bằng tổng các giá trị nhân với xác suất; với biến ngẫu nhiên liên tục có mật độ, ta tính bằng tích phân của giá trị nhân với mật độ. Kỳ vọng mô tả tâm cân bằng của phân phối theo nghĩa trung bình, nhưng không nhất thiết là một giá trị mà biến ngẫu nhiên có thể nhận.

Kỳ vọng được dùng để mô tả thời gian chạy trung bình, số yêu cầu trung bình, số lỗi kỳ vọng, tải hệ thống và nhiều đại lượng trong khoa học máy tính. Bài học thuộc chương **Kỳ vọng và hội tụ** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, nơi các mô hình xác suất hỗ trợ phân tích cấu trúc rời rạc và hành vi của hệ thống. Ta sẽ xây dựng công thức cho trường hợp rời rạc và liên tục, làm rõ điều kiện tồn tại, rồi áp dụng các tính chất quan trọng vào ví dụ.

## 1. Ý nghĩa của kỳ vọng

Ký hiệu kỳ vọng của biến ngẫu nhiên `X` là:

\[
\mathbb E[X]\quad\text{hoặc}\quad E[X].
\]

Nếu `X` chỉ nhận một số hữu hạn giá trị `x₁,...,xₙ` với xác suất tương ứng `p₁,...,pₙ`, kỳ vọng là:

\[
\boxed{E[X]=\sum_{i=1}^{n}x_ip_i.}
\]

Các xác suất thỏa:

\[
p_i\ge0,\qquad \sum_{i=1}^{n}p_i=1.
\]

Do đó kỳ vọng là trung bình có trọng số: giá trị có xác suất lớn đóng góp nhiều hơn vào kết quả.

### Ví dụ trực quan

Một trò chơi trả 0 điểm với xác suất `1/2` và 10 điểm với xác suất `1/2`. Điểm kỳ vọng là:

\[
E[X]=0\cdot\frac12+10\cdot\frac12=5.
\]

Không có lần chơi nào nhận đúng 5 điểm, nhưng 5 vẫn là trung bình lý thuyết của kết quả qua nhiều lần chơi độc lập theo cùng mô hình. Kỳ vọng không phải lúc nào cũng là giá trị có thể xuất hiện trong một lần thử.

## 2. Kỳ vọng của biến ngẫu nhiên rời rạc

Biến ngẫu nhiên `X` là **rời rạc** nếu tập giá trị có thể nhận là hữu hạn hoặc đếm được. Hàm khối xác suất (*probability mass function*, PMF) được định nghĩa:

\[
p_X(x)=P(X=x).
\]

Với mọi giá trị `x`:

\[
p_X(x)\ge0,\qquad \sum_xp_X(x)=1.
\]

Nếu tổng hội tụ tuyệt đối, kỳ vọng là:

\[
\boxed{E[X]=\sum_x xp_X(x).}
\]

Nếu miền giá trị là `{x₁,x₂,...}`, ta cũng viết:

\[
E[X]=\sum_{i}x_iP(X=x_i).
\]

Với biến ngẫu nhiên chỉ nhận các giá trị nguyên không âm:

\[
E[X]=\sum_{k=0}^{\infty}kP(X=k),
\]

khi tổng có nghĩa hữu hạn.

### Ví dụ: gieo xúc xắc cân đối

Gọi `X` là số chấm xuất hiện khi gieo một xúc xắc cân đối. Ta có:

\[
P(X=k)=\frac16,\qquad k=1,2,3,4,5,6.
\]

Kỳ vọng:

\[
\begin{aligned}
E[X]
&=1\cdot\frac16+2\cdot\frac16+\cdots+6\cdot\frac16\\
&=\frac{1+2+3+4+5+6}{6}\\
&=\boxed{3.5}.
\end{aligned}
\]

Giá trị 3.5 không thể xuất hiện trên một mặt xúc xắc, nhưng là trung bình dài hạn của số chấm trong mô hình này.

## 3. Bảng phân phối và cách tính kỳ vọng

Khi một biến ngẫu nhiên rời rạc được cho bằng bảng, ta nhân từng giá trị với xác suất của nó rồi cộng lại.

Ví dụ:

| Giá trị `x` | 0 | 1 | 2 | 5 |
|---:|---:|---:|---:|---:|
| `P(X=x)` | 0.1 | 0.4 | 0.3 | 0.2 |
| `x·P(X=x)` | 0 | 0.4 | 0.6 | 1.0 |

Ta có:

\[
E[X]=0+0.4+0.6+1.0=2.
\]

Trước khi tính, hãy kiểm tra tổng xác suất:

\[
0.1+0.4+0.3+0.2=1.
\]

Nếu tổng xác suất khác 1, bảng có thể bị thiếu giá trị hoặc dữ liệu chưa phải một phân phối xác suất hợp lệ.

## 4. Điều kiện tồn tại của kỳ vọng rời rạc

Với biến rời rạc có thể nhận cả giá trị âm và dương, điều kiện chuẩn để kỳ vọng hữu hạn tồn tại là:

\[
\boxed{E[|X|]=\sum_x|x|p_X(x)<\infty.}
\]

Khi tổng trị tuyệt đối hữu hạn, ta có thể cộng các số hạng theo thứ tự phù hợp mà không làm thay đổi kết quả.

Nếu `X≥0`, tổng:

\[
\sum_xxp_X(x)
\]

luôn xác định trong `[0,+∞]`. Kết quả có thể là một số hữu hạn hoặc `+∞`.

Với biến có cả phần dương và phần âm, nếu tổng phần dương và tổng độ lớn phần âm đều vô hạn, biểu thức có dạng `+∞-∞` và kỳ vọng không được xác định. Không được tùy tiện ghép hoặc đổi thứ tự các số hạng để tạo ra một giá trị.

### Ví dụ tổng vô hạn nhưng kỳ vọng vẫn hữu hạn

Cho `P(X=n)=2^{-n}` với `n=1,2,...`. Vì:

\[
\sum_{n=1}^{\infty}2^{-n}=1,
\]

đây là một phân phối xác suất hợp lệ. Kỳ vọng:

\[
E[X]=\sum_{n=1}^{\infty}\frac{n}{2^n}=2.
\]

Miền giá trị là vô hạn, nhưng kỳ vọng vẫn hữu hạn vì tổng hội tụ.

## 5. Kỳ vọng của một biến ngẫu nhiên liên tục

Biến ngẫu nhiên `X` là liên tục nếu phân phối của nó có thể được mô tả bằng mật độ xác suất `f_X(x)` theo cách:

\[
P(a\le X\le b)=\int_a^bf_X(x)\,dx.
\]

Mật độ thỏa:

\[
f_X(x)\ge0,\qquad
\int_{-\infty}^{\infty}f_X(x)\,dx=1.
\]

Kỳ vọng của `X`, nếu tích phân tồn tại hữu hạn, là:

\[
\boxed{E[X]=\int_{-\infty}^{\infty}xf_X(x)\,dx.}
\]

Nếu miền giá trị chỉ nằm trong `[a,b]`, có thể viết:

\[
E[X]=\int_a^bxf_X(x)\,dx.
\]

Tích phân đóng vai trò tương tự tổng trong trường hợp rời rạc. Thay vì cộng các giá trị riêng lẻ, ta cộng liên tục các đóng góp `x f_X(x)` trên toàn miền.

### Một điểm có xác suất bằng 0

Với biến ngẫu nhiên liên tục:

\[
P(X=x)=0
\]

cho mọi giá trị đơn lẻ `x`. Xác suất được gán cho khoảng, không phải cho một điểm. Mật độ `f_X(x)` không phải xác suất tại điểm `x`; nó mô tả mật độ xác suất quanh điểm đó.

## 6. Điều kiện tồn tại của kỳ vọng liên tục

Để kỳ vọng hữu hạn được xác định ổn định, yêu cầu:

\[
\boxed{E[|X|]
=\int_{-\infty}^{\infty}|x|f_X(x)\,dx<\infty.}
\]

Nếu `X≥0`, tích phân:

\[
\int_0^{\infty}xf_X(x)\,dx
\]

có thể hữu hạn hoặc bằng `+∞`.

Nếu `X` nhận cả giá trị âm và dương, cần kiểm tra tính khả tích tuyệt đối. Việc phần dương và phần âm đều có tích phân vô hạn sẽ tạo ra dạng không xác định `+∞-∞`.

### Ví dụ: mật độ đều trên một khoảng

Cho `X~Uniform(a,b)` với `a<b`. Mật độ:

\[
f_X(x)=\begin{cases}
\frac1{b-a},&a\le x\le b,\\
0,&\text{ngược lại}.
\end{cases}
\]

Kỳ vọng:

\[
\begin{aligned}
E[X]
&=\int_a^b x\frac1{b-a}\,dx\\
&=\frac1{b-a}\left[\frac{x^2}{2}\right]_a^b\\
&=\frac{b^2-a^2}{2(b-a)}\\
&=\boxed{\frac{a+b}{2}}.
\end{aligned}
\]

Kỳ vọng nằm ở trung điểm của khoảng, do mật độ đều và đối xứng quanh trung điểm.

## 7. Ví dụ: phân phối đều trên [0,1]

Nếu `X~Uniform(0,1)`, mật độ là:

\[
f_X(x)=\begin{cases}
1,&0\le x\le1,\\
0,&\text{ngược lại}.
\end{cases}
\]

Kỳ vọng:

\[
E[X]=\int_0^1x\,dx
=\left[\frac{x^2}{2}\right]_0^1
=\boxed{\frac12}.
\]

Xác suất của một điểm riêng lẻ bằng 0, nhưng kỳ vọng là 1/2. Đây tiếp tục là ví dụ cho thấy kỳ vọng không phải một kết quả đơn lẻ của phép thử.

## 8. Ví dụ: phân phối mũ

Biến ngẫu nhiên `X` có phân phối mũ với tham số tốc độ `λ>0`, ký hiệu `X~Exp(λ)`, có mật độ:

\[
f_X(x)=\begin{cases}
\lambda e^{-\lambda x},&x\ge0,\\
0,&x<0.
\end{cases}
\]

Kỳ vọng:

\[
E[X]=\int_0^{\infty}x\lambda e^{-\lambda x}\,dx.
\]

Dùng tích phân từng phần, đặt `u=x`, `dv=λe^{-λx}dx`; khi đó `du=dx`, `v=-e^{-λx}`:

\[
\begin{aligned}
E[X]
&=\left[-xe^{-\lambda x}\right]_0^{\infty}
+\int_0^{\infty}e^{-\lambda x}\,dx\\
&=0+\left[-\frac1\lambda e^{-\lambda x}\right]_0^{\infty}\\
&=\boxed{\frac1\lambda}.
\end{aligned}
\]

Nếu `X` là thời gian chờ giữa các sự kiện Poisson có tốc độ trung bình `λ` sự kiện trên một đơn vị thời gian, kỳ vọng thời gian chờ là `1/λ`.

## 9. Ví dụ: phân phối chuẩn

Nếu `X~N(μ,σ²)` với `σ>0`, mật độ là:

\[
f_X(x)=\frac1{\sigma\sqrt{2\pi}}
\exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right).
\]

Phân phối chuẩn đối xứng quanh `μ`, vì vậy kỳ vọng bằng:

\[
\boxed{E[X]=\mu.}
\]

Có thể chứng minh bằng phép đổi biến `z=(x-μ)/σ`. Phần lệch quanh `μ` có tích phân bằng 0 do hàm mật độ chuẩn tắc đối xứng quanh 0:

\[
E[X]
=\mu+\sigma\int_{-\infty}^{\infty}z\phi(z)\,dz
=\mu.
\]

Trong đó `φ(z)` là mật độ chuẩn tắc. Tích phân thứ hai bằng 0 vì hàm dưới dấu tích phân là hàm lẻ trên miền đối xứng.

## 10. So sánh công thức rời rạc và liên tục

| Nội dung | Rời rạc | Liên tục có mật độ |
|---|---|---|
| Phân phối | `p_X(x)=P(X=x)` | `f_X(x)` |
| Chuẩn hóa | `Σₓ p_X(x)=1` | `∫ f_X(x)dx=1` |
| Kỳ vọng | `Σₓ x p_X(x)` | `∫ x f_X(x)dx` |
| Trị tuyệt đối | `Σₓ |x|p_X(x)` | `∫ |x|f_X(x)dx` |
| Xác suất tại một điểm | Có thể dương | Bằng 0 |
| Đóng góp vào kỳ vọng | `x·p_X(x)` | `x·f_X(x)dx` |

Hai công thức có cùng ý tưởng: lấy giá trị nhân với trọng số xác suất rồi cộng trên toàn miền. Khác biệt nằm ở cách phân phối xác suất: khối xác suất tại các điểm đối với biến rời rạc, mật độ trên miền đối với biến liên tục.

## 11. Công thức kỳ vọng cho hàm của biến ngẫu nhiên

Nếu `Y=g(X)`, ta có thể tính kỳ vọng trực tiếp từ phân phối của `X`, không cần tìm riêng phân phối của `Y`. Đây thường được gọi là **quy tắc LOTUS** (*Law of the Unconscious Statistician*).

### Trường hợp rời rạc

\[
\boxed{E[g(X)]=\sum_xg(x)p_X(x),}
\]

nếu tổng có nghĩa.

### Trường hợp liên tục

\[
\boxed{E[g(X)]=\int_{-\infty}^{\infty}g(x)f_X(x)\,dx,}
\]

nếu tích phân có nghĩa.

### Ví dụ tính E[X²]

Với `X~Uniform(0,1)`:

\[
E[X^2]=\int_0^1x^2\,dx
=\left[\frac{x^3}{3}\right]_0^1
=\frac13.
\]

Không cần tìm mật độ của biến mới `Y=X²`.

### Ví dụ rời rạc

Nếu `X` nhận `0,1,2` với xác suất lần lượt `0.2,0.5,0.3`, thì:

\[
E[X^2]=0^2(0.2)+1^2(0.5)+2^2(0.3)=1.7.
\]

## 12. Kỳ vọng của biến chỉ thị

Với một biến cố `A`, biến chỉ thị của A được định nghĩa:

\[
\mathbf1_A=\begin{cases}
1,&\text{nếu A xảy ra},\\
0,&\text{nếu A không xảy ra}.
\end{cases}
\]

Kỳ vọng của biến chỉ thị:

\[
\boxed{E[\mathbf1_A]=P(A).}
\]

Thật vậy, biến chỉ thị chỉ nhận 1 với xác suất `P(A)` và 0 với xác suất `1-P(A)`, nên:

\[
E[\mathbf1_A]=1\cdot P(A)+0\cdot(1-P(A))=P(A).
\]

Đây là công cụ mạnh để đếm kỳ vọng. Nếu `X` đếm số sự kiện trong `n` vị trí và có thể viết:

\[
X=\mathbf1_{A_1}+\cdots+\mathbf1_{A_n},
\]

thì:

\[
E[X]=\sum_{i=1}^{n}P(A_i).
\]

Không cần giả sử các biến cố độc lập. Ta chỉ dùng tính tuyến tính của kỳ vọng.

## 13. Tính tuyến tính của kỳ vọng

Với các biến ngẫu nhiên có kỳ vọng hữu hạn và các hằng số `a,b`:

\[
\boxed{E[aX+b]=aE[X]+b.}
\]

Tổng quát, với `X₁,...,Xₙ` có kỳ vọng hữu hạn:

\[
\boxed{E\left[\sum_{i=1}^{n}a_iX_i\right]
=\sum_{i=1}^{n}a_iE[X_i].}
\]

Tính chất này **không đòi hỏi các biến ngẫu nhiên độc lập**.

### Chứng minh trong trường hợp rời rạc

Với hai biến `X,Y` có phân phối chung:

\[
\begin{aligned}
E[X+Y]
&=\sum_{x,y}(x+y)P(X=x,Y=y)\\
&=\sum_{x,y}xP(X=x,Y=y)
+\sum_{x,y}yP(X=x,Y=y)\\
&=E[X]+E[Y].
\end{aligned}
\]

Phép biến đổi chỉ dùng tính phân phối của tổng; không dùng giả thiết độc lập. Lập luận tương tự áp dụng cho tích phân trong trường hợp liên tục khi các kỳ vọng liên quan tồn tại.

### Ví dụ: số lỗi trong nhiều dịch vụ

Gọi `Xᵢ` là số lỗi của dịch vụ thứ `i` trong một khoảng thời gian và tổng số lỗi là:

\[
T=X_1+X_2+\cdots+X_n.
\]

Nếu mỗi dịch vụ có kỳ vọng lỗi lần lượt `2, 1.5, 0.5`, thì:

\[
E[T]=2+1.5+0.5=4.
\]

Kết quả đúng dù số lỗi giữa các dịch vụ có phụ thuộc nhau.

## 14. Kỳ vọng của phân phối Bernoulli và nhị thức

### Bernoulli

Biến ngẫu nhiên Bernoulli `X~Bernoulli(p)` nhận:

\[
P(X=1)=p,\qquad P(X=0)=1-p.
\]

Do đó:

\[
\boxed{E[X]=1\cdot p+0\cdot(1-p)=p.}
\]

Biến chỉ thị là một trường hợp Bernoulli.

### Nhị thức

Nếu `X~Binomial(n,p)`, có thể xem `X` là tổng của `n` biến chỉ thị Bernoulli:

\[
X=I_1+\cdots+I_n,
\qquad E[I_i]=p.
\]

Bởi tính tuyến tính:

\[
\boxed{E[X]=np.}
\]

Lập luận này không cần khai triển toàn bộ hàm khối xác suất nhị thức. Trong mô hình nhị thức chuẩn, các phép thử độc lập và cùng xác suất thành công `p`, nhưng để tính kỳ vọng của tổng, tính tuyến tính là đủ nếu từng biến chỉ thị có kỳ vọng `p`.

## 15. Kỳ vọng của phân phối hình học

Giả sử `X` là số lần thử cho đến thành công đầu tiên, với mỗi lần thử độc lập và xác suất thành công `p`, `0<p≤1`. Khi đó:

\[
P(X=k)=(1-p)^{k-1}p,\qquad k=1,2,\ldots
\]

Kỳ vọng là:

\[
E[X]=\sum_{k=1}^{\infty}k(1-p)^{k-1}p.
\]

Đặt `q=1-p`. Dùng tổng hình học và đạo hàm:

\[
\sum_{k=1}^{\infty}kq^{k-1}
=\frac1{(1-q)^2},\qquad |q|<1.
\]

Vì `1-q=p`, ta có:

\[
\boxed{E[X]=p\cdot\frac1{p^2}=\frac1p.}
\]

Ví dụ, nếu mỗi yêu cầu có xác suất `0.2` được xử lý thành công độc lập, số lần thử trung bình đến thành công đầu tiên là `1/0.2=5`.

## 16. Công thức đuôi cho biến ngẫu nhiên không âm

Với biến ngẫu nhiên nguyên không âm `X`:

\[
\boxed{E[X]=\sum_{k=1}^{\infty}P(X\ge k).}
\]

Ý tưởng: nếu `X=m`, thì đúng `m` biến chỉ thị `1_{X≥k}` bằng 1, với `k=1,...,m`. Vì vậy:

\[
X=\sum_{k=1}^{\infty}\mathbf1_{\{X\ge k\}},
\]

và lấy kỳ vọng cho công thức trên. Với các số hạng không âm, có thể đổi thứ tự tổng theo định lý hội tụ đơn điệu/Tonelli.

Với biến ngẫu nhiên thực không âm:

\[
\boxed{E[X]=\int_0^{\infty}P(X>t)\,dt.}
\]

Hai công thức đuôi hữu ích khi xác suất sống sót `P(X≥k)` hoặc `P(X>t)` dễ tính hơn hàm khối hoặc mật độ.

### Ví dụ: phân phối hình học qua công thức đuôi

Với `X` là số lần thử đến thành công đầu tiên:

\[
P(X\ge k)=(1-p)^{k-1}.
\]

Do đó:

\[
E[X]=\sum_{k=1}^{\infty}(1-p)^{k-1}
=\frac1p.
\]

Kết quả trùng với cách tính trực tiếp ở phần trước.

## 17. Kỳ vọng của hỗn hợp rời rạc và liên tục

Không phải mọi biến ngẫu nhiên đều thuần rời rạc hoặc thuần liên tục. Một biến có thể có khối xác suất tại một số điểm và đồng thời có phần liên tục.

Ví dụ, một hệ thống có xác suất `0.1` bị tắt hoàn toàn với thời gian xử lý bằng 0; nếu không bị tắt, thời gian xử lý có phân phối liên tục. Khi đó phân phối có một khối tại 0 và một phần mật độ trên miền dương.

Nếu phân phối gồm các điểm khối `x_i` với xác suất `p_i` và một phần có mật độ `f_c(x)`, kỳ vọng (khi hữu hạn) là:

\[
\boxed{E[X]=\sum_i x_ip_i+\int_{-\infty}^{\infty}xf_c(x)\,dx.}
\]

Ở đây tổng khối xác suất cộng với tích phân mật độ phải bằng 1. Nếu phân phối còn có thành phần kỳ dị không có mật độ theo độ dài, cần dùng định nghĩa tổng quát theo phân phối xác suất thay vì chỉ công thức hỗn hợp đơn giản này.

Định nghĩa tổng quát thống nhất cho mọi loại biến ngẫu nhiên là tích phân của hàm đồng nhất `x` theo phân phối của `X`:

\[
E[X]=\int_{\mathbb R}x\,dF_X(x),
\]

với điều kiện khả tích phù hợp. Công thức tổng và tích phân ở các phần trước là những trường hợp cụ thể của biểu thức này.

## 18. Kỳ vọng có thể khác trung vị và mode

Kỳ vọng, trung vị và mode mô tả những khía cạnh khác nhau của phân phối.

- **Kỳ vọng:** trung bình có trọng số theo xác suất.
- **Trung vị:** một giá trị mà xác suất ở mỗi phía không vượt quá một nửa theo định nghĩa trung vị phù hợp.
- **Mode:** giá trị hoặc vùng có khối xác suất lớn nhất (rời rạc) hoặc nơi mật độ đạt cực đại (liên tục, khi mode được xác định).

Với phân phối đối xứng có kỳ vọng hữu hạn, kỳ vọng thường nằm tại tâm đối xứng; nhưng với phân phối lệch hoặc có đuôi nặng, kỳ vọng có thể bị kéo về phía đuôi.

Ví dụ, biến rời rạc nhận 0 với xác suất 0.99 và 100 với xác suất 0.01 có:

\[
E[X]=0(0.99)+100(0.01)=1.
\]

Mode là 0, còn kỳ vọng là 1. Kỳ vọng phản ánh cả kết quả hiếm có giá trị lớn.

## 19. Kỳ vọng trong phân tích thuật toán

Trong phân tích thuật toán ngẫu nhiên, thời gian chạy `T` hoặc số phép so sánh có thể là biến ngẫu nhiên. Kỳ vọng cho biết chi phí trung bình theo mô hình phân phối của đầu vào hoặc các lựa chọn ngẫu nhiên của thuật toán.

Ví dụ, nếu thời gian chạy `T` có bảng phân phối:

| Thời gian (ms) | 1 | 2 | 5 | 10 |
|---:|---:|---:|---:|---:|
| Xác suất | 0.2 | 0.4 | 0.3 | 0.1 |

thì:

\[
E[T]=1(0.2)+2(0.4)+5(0.3)+10(0.1)=3.5\text{ ms}.
\]

Kỳ vọng hữu ích nhưng không mô tả toàn bộ hiệu năng. Hai thuật toán có cùng thời gian chạy kỳ vọng vẫn có thể khác nhau về phương sai, xác suất vượt ngưỡng thời gian hoặc hành vi ở trường hợp xấu nhất. Khi đánh giá hệ thống, nên xem thêm phân phối, phân vị và xác suất đuôi nếu chúng quan trọng.

## 20. Mã Python tính kỳ vọng

### Phân phối rời rạc

```python
def discrete_expectation(distribution):
    """distribution maps values to probabilities."""
    total_probability = sum(distribution.values())
    if abs(total_probability - 1.0) > 1e-12:
        raise ValueError("Probabilities must sum to 1")
    return sum(x * p for x, p in distribution.items())

die = {1: 1/6, 2: 1/6, 3: 1/6,
       4: 1/6, 5: 1/6, 6: 1/6}
print(discrete_expectation(die))  # 3.5
```

Hàm trên giả định phân phối có hữu hạn giá trị và xác suất hợp lệ. Với phân phối có vô hạn giá trị, cần tính tổng bằng phương pháp phù hợp và kiểm tra hội tụ.

### Phân phối liên tục

Với mật độ đã biết, có thể dùng tích phân số:

```python
import math
from scipy.integrate import quad

def exponential_pdf(x, rate):
    return rate * math.exp(-rate * x) if x >= 0 else 0.0

rate = 2.0
mean, estimated_error = quad(
    lambda x: x * exponential_pdf(x, rate),
    0,
    float("inf")
)
print(mean)  # approximately 0.5
```

Đoạn mã cần `math` và `scipy.integrate.quad` được cài đặt trước. Tích phân số trả về giá trị gần đúng cùng ước lượng sai số; với phân phối có công thức giải tích, nên dùng kết quả chính xác để kiểm tra.

## 21. Những lỗi thường gặp

**Nhầm kỳ vọng với giá trị có khả năng cao nhất.** Kỳ vọng là trung bình có trọng số; nó có thể không thuộc miền giá trị hoặc khác mode.

**Quên nhân với xác suất.** Với biến rời rạc, không lấy trung bình cộng đơn giản trừ khi mọi giá trị có xác suất bằng nhau.

**Coi mật độ là xác suất tại một điểm.** Với biến liên tục, xác suất điểm đơn lẻ bằng 0; mật độ cần được tích phân trên khoảng.

**Quên kiểm tra tổng xác suất.** PMF phải có tổng bằng 1; PDF phải có tích phân trên toàn trục bằng 1.

**Giả sử mọi biến ngẫu nhiên đều có kỳ vọng hữu hạn.** Một phân phối có thể có kỳ vọng vô hạn hoặc kỳ vọng không xác định; cần kiểm tra `E[|X|]` khi có cả giá trị âm và dương.

**Tách `E[X+Y]` thành `E[X]+E[Y]` rồi cho rằng cần độc lập.** Tính tuyến tính không yêu cầu độc lập, miễn các kỳ vọng liên quan tồn tại theo điều kiện phù hợp.

**Dùng `E[g(X)]=g(E[X])` một cách tùy tiện.** Nói chung công thức này sai. Ví dụ `E[X²]` không nhất thiết bằng `(E[X])²`.

**Quên phần khối xác suất của phân phối hỗn hợp.** Nếu biến có xác suất dương tại điểm riêng lẻ, chỉ tích phân mật độ là chưa đủ.

**Đồng nhất kỳ vọng với hiệu năng được bảo đảm.** Thời gian chạy kỳ vọng không phải giới hạn thời gian cho mọi lần chạy; cần xem thêm đuôi phân phối và trường hợp xấu nhất.

## 22. Quy trình tính kỳ vọng

1. **Xác định loại phân phối:** rời rạc, liên tục hay hỗn hợp.
2. **Viết PMF hoặc PDF:** xác định miền giá trị và các xác suất/mật độ.
3. **Kiểm tra chuẩn hóa:** tổng xác suất hoặc tích phân mật độ phải bằng 1.
4. **Kiểm tra tồn tại:** với biến có dấu, kiểm tra `E[|X|]<∞`; với biến không âm, ghi nhận khả năng kỳ vọng bằng `+∞`.
5. **Chọn công thức:** dùng tổng cho rời rạc, tích phân cho liên tục, hoặc công thức tổng quát/hỗn hợp.
6. **Tìm cách rút gọn:** dùng LOTUS, biến chỉ thị, tính tuyến tính hoặc công thức đuôi khi phù hợp.
7. **Tính và kiểm tra:** kết quả phải có đơn vị đúng, nằm trong khoảng giá trị hợp lý nếu miền bị chặn.
8. **Diễn giải:** nêu rõ đây là trung bình theo mô hình xác suất, không nhất thiết là kết quả của một lần thử.

## 23. Tự kiểm tra

1. Biến ngẫu nhiên `X` nhận 0 và 10 với xác suất mỗi giá trị bằng `1/2`. Tính `E[X]`.
2. Một xúc xắc cân đối có kỳ vọng bao nhiêu?
3. Cho bảng `P(X=0)=0.2`, `P(X=1)=0.5`, `P(X=3)=0.3`. Tính `E[X]`.
4. Nếu `X~Uniform(2,8)`, tính kỳ vọng.
5. Nếu `X~Exp(λ)`, kỳ vọng bằng bao nhiêu?
6. Điều kiện khả tích tuyệt đối để kỳ vọng hữu hạn là gì?
7. Nếu `Y=3X+4` và `E[X]=2`, hãy tính `E[Y]`.
8. Một biến chỉ thị `I_A` có kỳ vọng bằng bao nhiêu?
9. Nếu `X=I_1+...+I_n` và mỗi `P(A_i)=p_i`, tính `E[X]`.
10. Tính `E[X²]` khi `X~Uniform(0,1)`.
11. Với phân phối hình học đếm số lần thử đến thành công đầu tiên, xác suất thành công mỗi lần là `p`. Kỳ vọng bằng bao nhiêu?
12. Vì sao tính tuyến tính của kỳ vọng không yêu cầu các biến độc lập?

**Gợi ý trả lời:**

1. `0·1/2+10·1/2=5`.
2. `3.5`.
3. `0·0.2+1·0.5+3·0.3=1.4`.
4. `(2+8)/2=5`.
5. `1/λ` với `λ>0`.
6. `E[|X|]<∞`; với rời rạc là `Σ|x|p_X(x)<∞`, với liên tục là `∫|x|f_X(x)dx<∞`.
7. `E[Y]=3·2+4=10`.
8. `P(A)`.
9. `E[X]=Σ_i p_i`.
10. `∫₀¹x²dx=1/3`.
11. `1/p`.
12. Vì chứng minh chỉ dùng tính phân phối của tổng và tổng xác suất bằng 1, không dùng giả thiết độc lập.

## Kết luận

Kỳ vọng là trung bình có trọng số của phân phối. Với biến ngẫu nhiên rời rạc, `E[X]=Σₓxp_X(x)`; với biến liên tục có mật độ, `E[X]=∫xf_X(x)dx`. Điều kiện `E[|X|]<∞` bảo đảm kỳ vọng hữu hạn được xác định; biến không âm có thể có kỳ vọng vô hạn. Quy tắc LOTUS cho phép tính kỳ vọng của `g(X)` trực tiếp từ phân phối của `X`; biến chỉ thị biến xác suất thành kỳ vọng; tính tuyến tính cho phép tính kỳ vọng của tổng mà không cần độc lập. Các công thức đuôi, phân phối Bernoulli, nhị thức, hình học, đều, mũ và chuẩn cung cấp những mẫu tính thường gặp. Khi sử dụng kỳ vọng trong phân tích dữ liệu hoặc thuật toán, cần phân biệt trung bình lý thuyết với kết quả của một lần chạy và xem thêm độ phân tán hoặc xác suất đuôi khi cần đánh giá rủi ro.
