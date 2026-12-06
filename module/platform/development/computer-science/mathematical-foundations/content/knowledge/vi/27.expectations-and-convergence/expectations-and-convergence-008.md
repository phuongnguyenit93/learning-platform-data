# Hàm sinh mômen và cách dùng để đánh giá xác suất

Khi phân tích một biến ngẫu nhiên, ta thường muốn biết kỳ vọng, phương sai hoặc xác suất một giá trị vượt quá ngưỡng. Tính trực tiếp từ hàm khối xác suất hay mật độ có thể dài, nhất là khi biến ngẫu nhiên là tổng của nhiều biến thành phần. **Hàm sinh mômen** (moment generating function, MGF) gom thông tin về các mômen vào một hàm duy nhất. Nó giúp tính mômen, nhận diện phân phối của tổng các biến độc lập và xây dựng cận trên cho xác suất đuôi.

MGF được định nghĩa bằng kỳ vọng của hàm mũ `e^(tX)`. Khi hàm này hữu hạn trong một khoảng mở quanh 0, các đạo hàm tại 0 cho ta các mômen của X. Với tổng các biến độc lập, MGF của tổng bằng tích các MGF thành phần. Khi cần đánh giá xác suất một tổng vượt ngưỡng, ta kết hợp MGF với bất đẳng thức Markov để thu được **bất đẳng thức Chernoff**.

Bài học thuộc chương **Kỳ vọng và hội tụ** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Các công cụ này được dùng trong phân tích thuật toán ngẫu nhiên, độ tin cậy hệ thống, mô hình hóa tải và đánh giá xác suất lỗi hiếm. Trọng tâm là hiểu điều kiện tồn tại của MGF, suy ra mômen và dùng phép biến đổi mũ một cách có căn cứ.

Sau bài học, bạn có thể:

- Định nghĩa MGF và xác định miền mà MGF hữu hạn.
- Tính MGF từ hàm khối xác suất hoặc mật độ.
- Tìm kỳ vọng, mômen bậc cao và phương sai bằng đạo hàm tại 0.
- Dùng MGF của phép biến đổi tuyến tính và tổng các biến độc lập.
- Nhận diện một phân phối khi MGF của nó tồn tại quanh 0.
- Kết hợp MGF với bất đẳng thức Markov để chặn xác suất đuôi.
- Tối ưu tham số trong cận Chernoff cho các tổng độc lập.
- Phân biệt xác suất chính xác với cận xác suất và nêu rõ giả thiết của mỗi kết quả.

## 1. Mômen của biến ngẫu nhiên

Cho X là biến ngẫu nhiên. Nếu các kỳ vọng tương ứng tồn tại, mômen bậc k của X là:

\[
\boxed{\mu'_k=E[X^k].}
\]

Các mômen đầu tiên có ý nghĩa quen thuộc:

- Mômen bậc 0: `E[X⁰]=1`.
- Mômen bậc 1: `E[X]`, chính là kỳ vọng.
- Mômen bậc 2: `E[X²]`, dùng để tính phương sai.
- Mômen bậc 3, 4 và cao hơn: cung cấp thông tin về hình dạng và độ tập trung của phân phối.

Phương sai được tính từ hai mômen đầu:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2.}
\]

Tính từng mômen bằng tổng hoặc tích phân có thể không thuận tiện. MGF tạo ra một biểu thức mà ta có thể đạo hàm để lấy các mômen.

## 2. Định nghĩa hàm sinh mômen

**Hàm sinh mômen** của X được định nghĩa:

\[
\boxed{M_X(t)=E[e^{tX}]}
\]

tại những giá trị thực t mà kỳ vọng này hữu hạn.

Ký hiệu `t` là một tham số thực, không phải biến ngẫu nhiên. MGF có thể chỉ hữu hạn trên một khoảng nhất định; không được mặc định rằng nó tồn tại với mọi t.

### Trường hợp rời rạc

Nếu X nhận các giá trị `x₁,x₂,...` với xác suất tương ứng `p₁,p₂,...`, thì:

\[
\boxed{M_X(t)=\sum_i e^{tx_i}p_i.}
\]

Tổng có thể hữu hạn hoặc vô hạn. Với tổng vô hạn, cần kiểm tra tổng hội tụ hữu hạn tại t đang xét.

### Trường hợp liên tục

Nếu X có mật độ xác suất `f_X(x)`, thì:

\[
\boxed{M_X(t)=\int_{-\infty}^{\infty}e^{tx}f_X(x)\,dx,}
\]

miễn tích phân tồn tại hữu hạn.

### Giá trị tại 0

Nếu MGF được xác định tại t=0, ta có:

\[
M_X(0)=E[e^0]=E[1]=1.
\]

Đây là một phép kiểm tra nhanh cho kết quả tính MGF. Nếu biểu thức thu được không bằng 1 tại 0, thường đã có sai sót trong phép tính hoặc chuẩn hóa phân phối.

## 3. Vì sao MGF sinh ra các mômen?

Giả sử MGF của X hữu hạn trên một khoảng mở chứa 0. Khi đó, ta có thể lấy đạo hàm dưới dấu kỳ vọng trong lân cận 0:

\[
M'_X(t)=E[Xe^{tX}].
\]

Tại `t=0`:

\[
\boxed{M'_X(0)=E[X].}
\]

Lấy đạo hàm lần thứ hai:

\[
M''_X(t)=E[X^2e^{tX}],
\]

và do đó:

\[
\boxed{M''_X(0)=E[X^2].}
\]

Tổng quát, với số nguyên k không âm:

\[
\boxed{M_X^{(k)}(0)=E[X^k]}
\]

khi các điều kiện tồn tại tương ứng được thỏa mãn. Vì thế:

\[
\operatorname{Var}(X)=M''_X(0)-[M'_X(0)]^2.
\]

### Ví dụ đơn giản

Cho MGF:

\[
M_X(t)=e^{3t+2t^2}.
\]

Đạo hàm thứ nhất:

\[
M'_X(t)=(3+4t)e^{3t+2t^2}.
\]

Suy ra:

\[
E[X]=M'_X(0)=3.
\]

Đạo hàm thứ hai:

\[
M''_X(t)=\left(4+(3+4t)^2\right)e^{3t+2t^2}.
\]

Do đó:

\[
E[X^2]=M''_X(0)=13,
\]

\[
\operatorname{Var}(X)=13-3^2=4.
\]

Ta đã lấy được kỳ vọng và phương sai mà không cần biết trực tiếp hàm khối xác suất hay mật độ của X.

## 4. Điều kiện tồn tại và giới hạn của MGF

MGF không phải lúc nào cũng tồn tại trên toàn trục số. Điều kiện thường dùng trong lý thuyết là MGF hữu hạn trên một khoảng mở chứa 0. Khi điều kiện này đúng, các mômen bậc hữu hạn đều tồn tại và MGF xác định duy nhất phân phối.

### Biến ngẫu nhiên bị chặn

Nếu `|X|≤c` với một hằng số hữu hạn c, thì với mọi t thực:

\[
0<e^{tX}\le e^{|t|c}.
\]

Vì vậy:

\[
M_X(t)=E[e^{tX}]\le e^{|t|c}<\infty.
\]

MGF tồn tại với mọi t. Đây là trường hợp thuận lợi thường gặp khi phân tích số lần thành công trong một số hữu hạn phép thử.

### Ví dụ MGF chỉ tồn tại trên một khoảng

Nếu X có phân phối mũ với tham số tốc độ `λ>0`, mật độ là:

\[
f_X(x)=\lambda e^{-\lambda x},\qquad x\ge0.
\]

Ta có:

\[
\begin{aligned}
M_X(t)
&=\int_0^\infty e^{tx}\lambda e^{-\lambda x}\,dx\\
&=\lambda\int_0^\infty e^{-(\lambda-t)x}\,dx\\
&=\frac{\lambda}{\lambda-t},\qquad t<\lambda.
\end{aligned}
\]

Nếu `t≥λ`, tích phân phân kỳ, nên MGF không hữu hạn. Miền tồn tại là `(-∞,λ)`; khoảng này có chứa 0.

### Có phân phối không có MGF quanh 0

Phân phối Cauchy chuẩn có mật độ:

\[
f_X(x)=\frac1{\pi(1+x^2)}.
\]

Vì mật độ giảm theo cấp số `1/x²`, tích phân `E[e^{tX}]` phân kỳ với mọi `t≠0` ở ít nhất một phía của trục số: phía dương khi `t>0`, phía âm khi `t<0`. Do đó MGF không tồn tại trên bất kỳ khoảng mở nào chứa 0. Phân phối này cũng không có kỳ vọng hữu hạn.

Khi MGF không tồn tại, ta vẫn có thể nghiên cứu phân phối bằng hàm phân phối tích lũy, hàm đặc trưng hoặc các công cụ khác. Không tồn tại MGF không có nghĩa phân phối không hợp lệ.

## 5. Tính MGF của một số phân phối quen thuộc

### Biến Bernoulli

Cho X nhận 1 với xác suất p và 0 với xác suất `1−p`. Khi đó:

\[
\begin{aligned}
M_X(t)
&=e^t p+e^0(1-p)\\
&=\boxed{1-p+pe^t}.
\end{aligned}
\]

Đạo hàm:

\[
M'_X(t)=pe^t\Rightarrow E[X]=p,
\]

\[
M''_X(t)=pe^t\Rightarrow E[X^2]=p.
\]

Vì `X²=X` với biến Bernoulli:

\[
\operatorname{Var}(X)=p-p^2=p(1-p).
\]

### Phân phối nhị thức

Cho `X∼Binomial(n,p)`, tức X là tổng của n biến Bernoulli độc lập cùng tham số p. Dùng tính chất MGF của tổng độc lập ở phần sau:

\[
\boxed{M_X(t)=(1-p+pe^t)^n.}
\]

Từ đó suy ra:

\[
E[X]=np,\qquad \operatorname{Var}(X)=np(1-p).
\]

### Phân phối Poisson

Cho `X∼Poisson(λ)`, với `λ>0` và:

\[
P(X=k)=e^{-\lambda}\frac{\lambda^k}{k!},
\qquad k=0,1,2,\ldots
\]

MGF là:

\[
\begin{aligned}
M_X(t)
&=\sum_{k=0}^{\infty}e^{tk}e^{-\lambda}\frac{\lambda^k}{k!}\\
&=e^{-\lambda}\sum_{k=0}^{\infty}\frac{(\lambda e^t)^k}{k!}\\
&=e^{-\lambda}e^{\lambda e^t}\\
&=\boxed{e^{\lambda(e^t-1)}}.
\end{aligned}
\]

Suy ra:

\[
E[X]=\lambda,\qquad \operatorname{Var}(X)=\lambda.
\]

### Phân phối chuẩn

Nếu `X∼N(μ,σ²)`, với `σ>0`, MGF là:

\[
\boxed{M_X(t)=e^{\mu t+\frac12\sigma^2t^2}.}
\]

MGF này hữu hạn với mọi t thực. Đạo hàm tại 0 cho:

\[
E[X]=\mu,\qquad \operatorname{Var}(X)=\sigma^2.
\]

| Phân phối | MGF | Miền t hữu hạn |
|---|---|---|
| Bernoulli(p) | `1−p+peᵗ` | Mọi t thực |
| Nhị thức(n,p) | `(1−p+peᵗ)ⁿ` | Mọi t thực |
| Poisson(λ) | `exp(λ(eᵗ−1))` | Mọi t thực |
| Chuẩn `N(μ,σ²)` | `exp(μt+σ²t²/2)` | Mọi t thực |
| Mũ(λ) | `λ/(λ−t)` | `t<λ` |

## 6. MGF của phép biến đổi tuyến tính

Cho `Y=aX+b`, với a,b là hằng số. Khi đó:

\[
\begin{aligned}
M_Y(t)
&=E[e^{t(aX+b)}]\\
&=e^{bt}E[e^{(at)X}]\\
&=\boxed{e^{bt}M_X(at)}.
\end{aligned}
\]

Công thức này cho phép suy ra MGF của biến đã đổi tỷ lệ và tịnh tiến mà không phải tính lại tổng hoặc tích phân từ đầu.

Từ đó cũng có:

\[
E[Y]=aE[X]+b,
\]

\[
\operatorname{Var}(Y)=a^2\operatorname{Var}(X).
\]

### Ví dụ

Nếu `X∼N(0,1)` và `Y=2X+3`, thì:

\[
\begin{aligned}
M_Y(t)
&=e^{3t}M_X(2t)\\
&=e^{3t}e^{(2t)^2/2}\\
&=e^{3t+2t^2}.
\end{aligned}
\]

Đây là MGF của `N(3,4)`. Vì thế `E[Y]=3` và `Var(Y)=4`.

## 7. MGF của tổng các biến ngẫu nhiên độc lập

Cho X và Y độc lập. Khi đó:

\[
\begin{aligned}
M_{X+Y}(t)
&=E[e^{t(X+Y)}]\\
&=E[e^{tX}e^{tY}]\\
&=E[e^{tX}]E[e^{tY}]\\
&=M_X(t)M_Y(t).
\end{aligned}
\]

Do đó:

\[
\boxed{M_{X+Y}(t)=M_X(t)M_Y(t)}
\]

khi X và Y độc lập và các kỳ vọng liên quan hữu hạn.

Tổng quát, nếu `X₁,...,Xₙ` độc lập:

\[
\boxed{M_{X_1+\cdots+X_n}(t)=\prod_{i=1}^{n}M_{X_i}(t).}
\]

Đây là một lý do MGF hữu ích trong thuật toán và hệ thống: một đại lượng tổng hợp có thể được phân tích từ các thành phần độc lập.

### Ví dụ: tổng các biến Bernoulli

Cho `X₁,...,Xₙ` độc lập và cùng phân phối Bernoulli(p). Đặt:

\[
S_n=X_1+\cdots+X_n.
\]

Mỗi biến có MGF `1−p+peᵗ`, nên:

\[
M_{S_n}(t)=(1-p+pe^t)^n.
\]

Đây là MGF của phân phối nhị thức `Binomial(n,p)`. Như vậy, MGF giúp nhận ra phân phối của tổng mà không cần liệt kê mọi tổ hợp thành công và thất bại.

### Nếu các biến không độc lập

Không được tự động viết MGF của tổng thành tích các MGF biên. Nếu X và Y phụ thuộc, nói chung:

\[
M_{X+Y}(t)\ne M_X(t)M_Y(t).
\]

Khi đó cần biết phân phối chung hoặc một cấu trúc phụ thuộc đủ để tính `E[e^{t(X+Y)}]`. Độc lập là giả thiết cần thiết cho quy tắc nhân đơn giản.

## 8. MGF giúp nhận diện phân phối

Nếu hai biến ngẫu nhiên X và Y có MGF hữu hạn trên một khoảng mở chứa 0 và:

\[
M_X(t)=M_Y(t)
\]

trên khoảng đó, thì X và Y có cùng phân phối.

Tính chất này gọi là định lý duy nhất của MGF. Nó biến việc so sánh phân phối thành việc so sánh hai hàm. Tuy nhiên, điều kiện tồn tại quanh 0 rất quan trọng; không thể kết luận chỉ từ một vài mômen đầu bằng nhau.

### Ví dụ nhận diện tổng chuẩn

Cho X và Y độc lập, với:

\[
X\sim N(\mu_1,\sigma_1^2),\qquad
Y\sim N(\mu_2,\sigma_2^2).
\]

MGF của tổng:

\[
\begin{aligned}
M_{X+Y}(t)
&=e^{\mu_1t+\frac12\sigma_1^2t^2}
  e^{\mu_2t+\frac12\sigma_2^2t^2}\\
&=e^{(\mu_1+\mu_2)t+
\frac12(\sigma_1^2+\sigma_2^2)t^2}.
\end{aligned}
\]

Đây là MGF của phân phối chuẩn:

\[
\boxed{X+Y\sim N(\mu_1+\mu_2,\sigma_1^2+\sigma_2^2).}
\]

Kết luận này dựa trên tính độc lập. Nếu hai biến chuẩn có tương quan khác 0, phương sai tổng còn có thêm `2Cov(X,Y)` và công thức MGF tích không áp dụng.

## 9. Từ MGF đến xác suất đuôi: bất đẳng thức Markov

MGF không chỉ sinh ra mômen. Vì `e^{tX}` luôn không âm, ta có thể áp dụng bất đẳng thức Markov.

**Bất đẳng thức Markov:** nếu Y là biến ngẫu nhiên không âm và `c>0`, thì:

\[
\boxed{P(Y\ge c)\le\frac{E[Y]}c.}
\]

Chọn `Y=e^{tX}` với `t>0` và `c=e^{ta}`. Vì hàm mũ tăng, sự kiện `X≥a` tương đương `e^{tX}≥e^{ta}`. Do đó:

\[
\begin{aligned}
P(X\ge a)
&=P(e^{tX}\ge e^{ta})\\
&\le\frac{E[e^{tX}]}{e^{ta}}\\
&=e^{-ta}M_X(t).
\end{aligned}
\]

Suy ra với mọi `t>0` mà MGF hữu hạn:

\[
\boxed{P(X\ge a)\le e^{-ta}M_X(t).}
\]

Vì bất đẳng thức đúng với mọi t dương trong miền tồn tại, ta có thể chọn t để làm vế phải nhỏ nhất:

\[
\boxed{P(X\ge a)\le
\inf_{t>0}e^{-ta}M_X(t).}
\]

Đây là dạng cơ bản của cận Chernoff cho đuôi phải.

### Cận đuôi trái

Nếu `t<0`, hàm `e^{tx}` giảm theo x. Sự kiện `X≤a` kéo theo `e^{tX}≥e^{ta}`. Áp dụng Markov:

\[
\boxed{P(X\le a)\le e^{-ta}M_X(t),\quad t<0.}
\]

Ta tối ưu vế phải trên các t âm mà MGF hữu hạn để thu được cận đuôi trái.

## 10. Cận Chernoff cho tổng biến Bernoulli

Cho `X₁,...,Xₙ` độc lập Bernoulli(p) và `Sₙ=ΣXᵢ`. Ta biết:

\[
M_{S_n}(t)=(1-p+pe^t)^n.
\]

Với `a>np`, bất đẳng thức Markov cho:

\[
P(S_n\ge a)
\le e^{-ta}(1-p+pe^t)^n
\]

với mọi `t>0`. Chọn t để tối thiểu hóa vế phải. Lấy đạo hàm logarit:

\[
-a+n\frac{pe^t}{1-p+pe^t}=0.
\]

Nếu đặt `a=nq` với `p<q<1`, nghiệm tối ưu là:

\[
e^t=\frac{q(1-p)}{p(1-q)},
\]

và nghiệm này dương vì `q>p`. Thay vào biểu thức cận, ta được:

\[
\boxed{
P(S_n\ge nq)\le
\exp\left[-nD(q\Vert p)\right],
}
\]

trong đó:

\[
D(q\Vert p)=q\ln\frac qp+(1-q)\ln\frac{1-q}{1-p}
\]

là độ phân kỳ nhị phân (binary relative entropy), với `0<p<1` và `p<q<1`.

### Ví dụ: ít nhất 60 lần thành công trong 100 phép thử

Giả sử 100 phép thử độc lập, mỗi phép thử thành công với xác suất `p=0,5`. Gọi S là số lần thành công. Ta cần chặn:

\[
P(S\ge60).
\]

Ở đây `n=100`, `q=0,6`. Cận Chernoff:

\[
P(S\ge60)\le e^{-100D(0,6\Vert0,5)}.
\]

Ta tính:

\[
D(0,6\Vert0,5)
=0,6\ln(1,2)+0,4\ln(0,8)
\approx0,02014.
\]

Do đó:

\[
\boxed{P(S\ge60)\lesssim0,134.}
\]

Đây là cận trên, không phải xác suất chính xác. Xác suất chính xác có thể tính bằng tổng các xác suất nhị thức từ k=60 đến 100; cận Chernoff thường hữu ích khi tổng đó khó tính hoặc khi cần một bảo đảm đơn giản.

## 11. Ví dụ cận xác suất đuôi bằng MGF của phân phối chuẩn

Cho `X∼N(μ,σ²)`. MGF là:

\[
M_X(t)=e^{\mu t+\frac12\sigma^2t^2}.
\]

Với `a>μ`, dùng cận đuôi phải:

\[
P(X\ge a)\le
\inf_{t>0}\exp\left(-ta+\mu t+
\frac12\sigma^2t^2\right).
\]

Lấy đạo hàm số mũ theo t:

\[
-(a-\mu)+\sigma^2t=0
\quad\Rightarrow\quad
t^*=\frac{a-\mu}{\sigma^2}.
\]

Thay t* vào cận:

\[
\boxed{
P(X\ge a)\le
\exp\left(-\frac{(a-\mu)^2}{2\sigma^2}\right).
}
\]

Cận này không cần tích phân hàm mật độ chuẩn. Nó có thể không sắc bằng xác suất đuôi chính xác, nhưng dễ tổng quát hóa cho tổng các biến độc lập.

## 12. Ví dụ cận Chernoff cho phân phối Poisson

Cho `X∼Poisson(λ)`, MGF:

\[
M_X(t)=e^{\lambda(e^t-1)}.
\]

Với `a>λ`, ta có:

\[
P(X\ge a)\le
\inf_{t>0}\exp\left(-ta+\lambda(e^t-1)\right).
\]

Lấy đạo hàm phần số mũ:

\[
-a+\lambda e^t=0
\quad\Rightarrow\quad
t^*=\ln\frac a\lambda>0.
\]

Thay lại:

\[
\boxed{
P(X\ge a)\le
\exp\left(-a\ln\frac a\lambda+a-\lambda\right).
}
\]

Nếu a không nguyên, sự kiện `X≥a` tương đương `X≥ceil(a)`; khi áp dụng công thức đếm, có thể chọn ngưỡng nguyên để diễn giải trực tiếp.

## 13. MGF dùng để tính xác suất chính xác hay chỉ tạo cận?

MGF có hai vai trò cần phân biệt.

**Vai trò thứ nhất: xác định phân phối và mômen.** Nếu biết MGF đầy đủ và nó tồn tại trong khoảng mở quanh 0, ta có thể nhận diện phân phối duy nhất. Khi đã biết phân phối, có thể dùng PMF hoặc CDF để tính xác suất chính xác. Các đạo hàm của MGF cho kỳ vọng, phương sai và mômen bậc cao.

**Vai trò thứ hai: chặn xác suất đuôi.** Khi không cần hoặc không thể tính chính xác xác suất `P(X≥a)`, ta dùng:

\[
P(X\ge a)\le e^{-ta}M_X(t),\quad t>0,
\]

rồi tối ưu theo t. Kết quả là cận trên có bảo đảm, không phải giá trị xác suất thật.

MGF không phải công thức trực tiếp để lấy `P(X=a)` bằng cách thay a vào MGF. Thay t vào MGF cho kỳ vọng `E[e^{tX}]`, không phải xác suất tại một giá trị. Muốn tính xác suất cụ thể, cần nhận diện phân phối, dùng CDF/PMF hoặc một phương pháp suy luận phân phối thích hợp.

## 14. Quy trình sử dụng MGF trong bài toán

Khi gặp một biến ngẫu nhiên hoặc tổng các biến, hãy thực hiện:

1. **Xác định biến và giả thiết:** biến rời rạc hay liên tục, các thành phần có độc lập không, tham số nào đã biết.
2. **Viết định nghĩa:** `M_X(t)=E[e^(tX)]`.
3. **Tính MGF:** dùng tổng PMF hoặc tích phân PDF; ghi rõ miền t mà biểu thức hữu hạn.
4. **Kiểm tra tại 0:** xác nhận `M_X(0)=1`.
5. **Nếu cần mômen:** đạo hàm và thay `t=0`; dùng `Var(X)=M''(0)−(M'(0))²`.
6. **Nếu biến được biến đổi:** dùng `M_(aX+b)(t)=e^(bt)M_X(at)`.
7. **Nếu là tổng độc lập:** nhân các MGF thành phần; nếu phụ thuộc, cần phân phối chung.
8. **Nếu cần nhận diện phân phối:** so sánh với MGF chuẩn đã biết và kiểm tra điều kiện tồn tại quanh 0.
9. **Nếu cần chặn đuôi:** chọn t dương cho đuôi phải hoặc t âm cho đuôi trái, áp dụng Markov rồi tối ưu cận.
10. **Diễn giải kết quả:** phân biệt mômen, phân phối được nhận diện, xác suất chính xác và cận trên.

| Mục tiêu | Công cụ từ MGF |
|---|---|
| Tính kỳ vọng | `M'_X(0)` |
| Tính mômen bậc k | `M_X^(k)(0)` |
| Tính phương sai | `M''_X(0)−(M'_X(0))²` |
| Biến đổi `aX+b` | `e^(bt)M_X(at)` |
| Tổng biến độc lập | Tích các MGF |
| Nhận diện phân phối | Định lý duy nhất của MGF |
| Chặn `P(X≥a)` | `inf_(t>0) e^(−ta)M_X(t)` |
| Chặn `P(X≤a)` | `inf_(t<0) e^(−ta)M_X(t)` |

## 15. Những lỗi thường gặp

- **Giả định MGF tồn tại với mọi t:** MGF có thể chỉ hữu hạn trên một khoảng; phải tìm miền tồn tại.
- **Nhầm MGF với hàm phân phối:** MGF không trực tiếp trả về `P(X≤x)` hay `P(X=x)`.
- **Quên kiểm tra `M_X(0)=1`:** đây là điều kiện kiểm tra cơ bản.
- **Dùng đạo hàm sai bậc:** `M'(0)` cho kỳ vọng, `M''(0)` cho mômen bậc hai, không phải phương sai trực tiếp.
- **Quên bình phương kỳ vọng khi tính phương sai:** `Var(X)=M''(0)−[M'(0)]²`.
- **Nhân MGF của hai biến phụ thuộc:** quy tắc tích đòi hỏi độc lập.
- **Dùng cận Chernoff với tham số sai dấu:** đuôi phải dùng `t>0`, đuôi trái dùng `t<0`.
- **Không kiểm tra MGF hữu hạn tại t chọn:** bất đẳng thức chỉ dùng được khi `E[e^(tX)]` hữu hạn.
- **Xem cận là xác suất chính xác:** Markov/Chernoff tạo cận trên; cận có thể lỏng.
- **Tối ưu ngoài miền hợp lệ:** nghiệm t tối ưu phải thuộc miền MGF hữu hạn và đúng dấu yêu cầu.
- **Dùng một vài mômen để kết luận hai phân phối giống nhau:** các mômen đầu bằng nhau chưa đủ; định lý duy nhất dùng toàn bộ MGF trong khoảng quanh 0.
- **Quên điều kiện ngưỡng trong ví dụ:** nghiệm t dương cho đuôi phải thường cần ngưỡng lớn hơn kỳ vọng; nếu ngưỡng không vượt kỳ vọng, cận Markov mũ có thể không hữu ích.

## 16. Bài tập tự kiểm tra

**Bài 1 – Định nghĩa.** Phát biểu định nghĩa MGF và giải thích vì sao `M_X(0)=1`.

**Bài 2 – Bernoulli.** Với `X∼Bernoulli(p)`, tính MGF, đạo hàm tại 0, kỳ vọng và phương sai.

**Bài 3 – Poisson.** Từ PMF của phân phối Poisson(λ), suy ra `M_X(t)=exp(λ(e^t−1))`; dùng đạo hàm để tìm kỳ vọng và phương sai.

**Bài 4 – Biến đổi tuyến tính.** Cho MGF của X là `M_X(t)=exp(2t+3t²)`. Nếu `Y=−2X+5`, viết MGF của Y và tính kỳ vọng, phương sai.

**Bài 5 – Tổng độc lập.** Cho X và Y độc lập, cùng phân phối Bernoulli(p). Tính MGF của `S=X+Y`, nhận diện phân phối và tìm kỳ vọng, phương sai.

**Bài 6 – Miền tồn tại.** Với `X∼Exponential(λ)`, tính MGF và nêu miền t mà MGF hữu hạn.

**Bài 7 – Markov mũ.** Từ bất đẳng thức Markov, chứng minh `P(X≥a)≤e^(−ta)M_X(t)` với `t>0`.

**Bài 8 – Cận chuẩn.** Cho `X∼N(0,4)`. Dùng MGF để tìm cận Chernoff cho `P(X≥4)`.

**Bài 9 – Tổng Bernoulli.** Có 50 phép thử Bernoulli độc lập với xác suất thành công 0,4. Viết MGF của tổng và thiết lập cận Chernoff cho xác suất có ít nhất 25 lần thành công. Không cần tính giá trị thập phân, nhưng phải xác định miền t và phương trình tìm t tối ưu.

**Bài tập tổng hợp:** Một hệ thống nhận n yêu cầu độc lập. Mỗi yêu cầu tạo một biến chỉ báo lỗi Bernoulli(q). Gọi S là tổng số lỗi. Hãy (a) viết MGF của S; (b) tìm kỳ vọng và phương sai; (c) dùng Markov mũ để thiết lập cận cho xác suất `S≥a` với `a>nq`; (d) tìm t tối ưu khi `a=n r` và `q<r<1`; (e) giải thích vì sao kết quả là cận trên chứ không phải xác suất chính xác; (f) nêu điều gì thay đổi nếu các lỗi phụ thuộc do cùng chịu ảnh hưởng của một sự cố chung.

MGF mã hóa các mômen bằng đạo hàm tại 0 và biến phép cộng các biến độc lập thành phép nhân hàm. Khi cần đánh giá xác suất đuôi, ta biến biến cố thành một ngưỡng của `e^(tX)`, áp dụng Markov rồi chọn t để cận nhỏ nhất. Luôn kiểm tra miền tồn tại, tính độc lập và dấu của t, đồng thời nói rõ kết quả đang là mômen, phân phối được nhận diện hay một cận xác suất.
