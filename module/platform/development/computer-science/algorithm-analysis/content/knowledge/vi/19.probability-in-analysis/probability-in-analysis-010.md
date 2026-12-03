# Phương sai và độ phân tán quanh kỳ vọng

Kỳ vọng mô tả giá trị trung bình theo một mô hình xác suất, nhưng không cho biết các lần chạy tập trung gần trung bình hay dao động rất rộng. Hai thuật toán có thể có cùng thời gian chạy kỳ vọng nhưng mức độ ổn định hoàn toàn khác nhau. Để đo sự dao động đó, ta dùng **phương sai** (variance) và **độ lệch chuẩn** (standard deviation).

Trong phân tích thuật toán, biến ngẫu nhiên có thể là thời gian chạy, số phép so sánh, số lần thử, số lần va chạm hoặc lượng bộ nhớ sử dụng. Phương sai cho biết độ phân tán bình phương quanh kỳ vọng; độ lệch chuẩn đưa độ phân tán về cùng đơn vị với đại lượng ban đầu. Kết hợp với bất đẳng thức Chebyshev và các thông tin về phân phối, ta có thể đánh giá xác suất thời gian chạy lệch xa giá trị kỳ vọng.

Bài học này định nghĩa phương sai, nêu các tính chất quan trọng, phân tích tổng của nhiều biến ngẫu nhiên, phân biệt biến động do đầu vào với biến động do thuật toán ngẫu nhiên, và chỉ ra cách sử dụng phương sai khi đánh giá hiệu năng.

## 1. Biến ngẫu nhiên biểu diễn chi phí thuật toán

Giả sử thuật toán `A` chạy trên một đầu vào được chọn theo phân phối `D`. Thời gian chạy là một biến ngẫu nhiên:

\[
X=T_A(I),\qquad I\sim D.
\]

Nếu thuật toán có ngẫu nhiên nội bộ, chẳng hạn chọn pivot ngẫu nhiên hoặc lấy mẫu, thời gian chạy còn phụ thuộc vào các lựa chọn ngẫu nhiên `R`:

\[
X=T_A(I;R).
\]

Kỳ vọng của `X` là:

\[
\mu=\mathbb E[X].
\]

Kỳ vọng cho biết mức chi phí trung bình theo mô hình xác suất đã chọn. Tuy nhiên, chỉ biết `μ` chưa đủ để biết một lần chạy cụ thể thường gần hay xa `μ`.

Ví dụ, hai thuật toán đều có thời gian chạy kỳ vọng `10` đơn vị. Thuật toán thứ nhất luôn mất đúng `10`; thuật toán thứ hai có thể rất nhanh trong đa số lần chạy nhưng đôi khi cực kỳ chậm. Kỳ vọng giống nhau, độ ổn định khác nhau.

## 2. Định nghĩa phương sai

Với biến ngẫu nhiên `X` có kỳ vọng hữu hạn và moment bậc hai hữu hạn, phương sai được định nghĩa là kỳ vọng của bình phương độ lệch so với trung bình:

\[
\boxed{\operatorname{Var}(X)
=\mathbb E[(X-\mu)^2],\qquad \mu=\mathbb E[X].}
\]

Với biến ngẫu nhiên rời rạc có các giá trị `x` và xác suất `P(X=x)`:

\[
\operatorname{Var}(X)
=\sum_x (x-\mu)^2P(X=x).
\]

Với biến ngẫu nhiên liên tục có mật độ xác suất `f(x)`:

\[
\operatorname{Var}(X)
=\int_{-\infty}^{\infty}(x-\mu)^2f(x)\,dx.
\]

Bình phương làm cho độ lệch âm và dương không triệt tiêu nhau. Những giá trị nằm xa trung bình đóng góp nhiều hơn vì độ lệch được bình phương.

## 3. Công thức tính nhanh

Khai triển bình phương:

\[
\begin{aligned}
\operatorname{Var}(X)
&=\mathbb E[X^2-2\mu X+\mu^2]\\
&=\mathbb E[X^2]-2\mu\mathbb E[X]+\mu^2\\
&=\mathbb E[X^2]-2\mu^2+\mu^2.
\end{aligned}
\]

Vì `μ=E[X]`, ta có công thức tương đương:

\[
\boxed{\operatorname{Var}(X)
=\mathbb E[X^2]-(\mathbb E[X])^2.}
\]

Công thức này thường tiện khi biết moment bậc nhất và bậc hai. Tuy nhiên, khi tính số bằng dấu phẩy động, phép trừ hai số gần nhau có thể gây mất chính xác; trong thống kê thực nghiệm nên dùng thuật toán tính phương sai ổn định thay vì luôn áp dụng công thức này trực tiếp.

## 4. Độ lệch chuẩn và đơn vị đo

Độ lệch chuẩn là căn bậc hai của phương sai:

\[
\boxed{\sigma_X=\sqrt{\operatorname{Var}(X)}.}
\]

Nếu `X` đo bằng mili giây, phương sai có đơn vị mili giây bình phương, còn độ lệch chuẩn có đơn vị mili giây. Vì thế, độ lệch chuẩn thường dễ diễn giải hơn khi so sánh với thời gian chạy trung bình.

Phương sai luôn không âm:

\[
\operatorname{Var}(X)\ge0.
\]

Phương sai bằng `0` khi và chỉ khi `X=μ` với xác suất `1`, tức biến ngẫu nhiên không dao động ngoại trừ các sự kiện có xác suất bằng `0`.

## 5. Ví dụ: cùng kỳ vọng nhưng độ phân tán khác nhau

Xét hai cách triển khai có thời gian chạy `X` (đơn vị tùy ý).

**Thuật toán A:** luôn chạy trong `10` đơn vị thời gian:

\[
P(X_A=10)=1.
\]

Do đó:

\[
\mathbb E[X_A]=10,\qquad
\operatorname{Var}(X_A)=0.
\]

**Thuật toán B:** chạy trong `0` đơn vị với xác suất `0,9` và `100` đơn vị với xác suất `0,1`:

\[
P(X_B=0)=0.9,\qquad P(X_B=100)=0.1.
\]

Kỳ vọng:

\[
\mathbb E[X_B]=0(0.9)+100(0.1)=10.
\]

Phương sai:

\[
\begin{aligned}
\operatorname{Var}(X_B)
&=(0-10)^2(0.9)+(100-10)^2(0.1)\\
&=100(0.9)+8100(0.1)\\
&=900.
\end{aligned}
\]

Độ lệch chuẩn là `30`. Hai thuật toán có cùng kỳ vọng `10`, nhưng B có độ phân tán lớn hơn nhiều và có xác suất `0,1` gặp lần chạy rất chậm.

| Đại lượng | Thuật toán A | Thuật toán B |
| --- | ---: | ---: |
| Kỳ vọng | `10` | `10` |
| Phương sai | `0` | `900` |
| Độ lệch chuẩn | `0` | `30` |
| Xác suất thời gian bằng `100` | `0` | `0,1` |

Kỳ vọng hữu ích để so sánh chi phí trung bình; phương sai bổ sung thông tin về độ ổn định và rủi ro của các lần chạy.

## 6. Một số phân phối cơ bản

### Bernoulli

Biến `X` nhận giá trị `1` với xác suất `p` và `0` với xác suất `1-p`. Khi đó:

\[
\mathbb E[X]=p,
\qquad \operatorname{Var}(X)=p(1-p).
\]

Trong thuật toán, `X` có thể biểu diễn việc một phép thử có thành công hay không, hoặc một sự kiện va chạm xảy ra hay không.

### Nhị thức

Nếu `X` là tổng của `n` biến Bernoulli độc lập cùng xác suất thành công `p`, thì:

\[
\mathbb E[X]=np,
\qquad \operatorname{Var}(X)=np(1-p).
\]

Ví dụ, nếu mỗi lần trong `n` phép thử độc lập có xác suất `p` tạo va chạm, `X` là số lần va chạm thì phương sai được tính theo công thức này. Giả định độc lập cần được kiểm tra; các phép thử phụ thuộc nhau không nhất thiết có phương sai nhị thức.

### Phân phối đều liên tục

Nếu `X` phân bố đều trên đoạn `[a,b]`, thì:

\[
\mathbb E[X]=\frac{a+b}{2},
\qquad \operatorname{Var}(X)=\frac{(b-a)^2}{12}.
\]

### Phân phối hình học

Nếu `X` là số lần thử độc lập cho đến thành công đầu tiên, mỗi lần thành công với xác suất `p`, theo quy ước `X∈{1,2,...}`:

\[
\mathbb E[X]=\frac1p,
\qquad \operatorname{Var}(X)=\frac{1-p}{p^2}.
\]

Mô hình này có thể mô tả số lần thử cho đến khi tìm được một sự kiện hiếm hoặc đến khi một bước ngẫu nhiên thành công.

## 7. Các tính chất đại số quan trọng

Với các hằng số `a,b` và biến ngẫu nhiên `X` có phương sai hữu hạn:

\[
\boxed{\operatorname{Var}(aX+b)=a^2\operatorname{Var}(X).}
\]

Cộng hằng số `b` chỉ dịch toàn bộ phân phối, không làm thay đổi độ phân tán. Nhân với `a` làm độ lệch được nhân `|a|`, nên phương sai được nhân `a²`.

Đối với hai biến ngẫu nhiên `X,Y`:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y),
\]

trong đó hiệp phương sai là:

\[
\operatorname{Cov}(X,Y)
=\mathbb E[(X-\mathbb E[X])(Y-\mathbb E[Y])].
\]

Nếu `X` và `Y` độc lập, hiệp phương sai bằng `0`, do đó:

\[
\boxed{\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y).}
\]

Độc lập là điều kiện đủ để cộng phương sai trực tiếp. Không được bỏ hạng hiệp phương sai chỉ vì hai biến được đo ở hai bước khác nhau; trạng thái thuật toán có thể khiến chi phí các bước phụ thuộc nhau.

## 8. Tổng chi phí của nhiều bước thuật toán

Giả sử tổng thời gian chạy là tổng chi phí của `n` bước:

\[
T=\sum_{i=1}^{n}X_i.
\]

Trong trường hợp tổng quát:

\[
\operatorname{Var}(T)
=\sum_{i=1}^{n}\operatorname{Var}(X_i)
+2\sum_{1\le i<j\le n}\operatorname{Cov}(X_i,X_j).
\]

Nếu các chi phí `Xᵢ` độc lập:

\[
\operatorname{Var}(T)=\sum_{i=1}^{n}\operatorname{Var}(X_i).
\]

Nếu chúng độc lập và cùng phương sai `σ²`:

\[
\operatorname{Var}(T)=n\sigma^2,
\qquad SD(T)=\sqrt n\,\sigma.
\]

Độ lệch chuẩn của tổng tăng theo `√n` trong trường hợp độc lập cùng phân phối, trong khi kỳ vọng của tổng tăng tuyến tính theo `n` nếu mỗi bước có cùng kỳ vọng. Vì vậy, độ lệch tương đối có thể giảm khi số bước tăng.

Trong thuật toán tuần tự, các bước thường không độc lập: một nhánh được chọn ở bước trước có thể quyết định kích thước dữ liệu ở bước sau. Khi đó cần giữ các hạng hiệp phương sai hoặc dùng một lập luận khác để chặn phương sai.

## 9. Hiệp phương sai: vì sao không thể luôn cộng phương sai?

Hiệp phương sai đo xu hướng hai biến cùng tăng hoặc một biến tăng khi biến kia giảm:

- `Cov(X,Y)>0`: hai biến thường lệch cùng chiều so với kỳ vọng.
- `Cov(X,Y)<0`: một biến thường cao khi biến kia thấp.
- `Cov(X,Y)=0`: không có tương quan tuyến tính theo nghĩa hiệp phương sai, nhưng chưa đủ để kết luận độc lập.

Ví dụ, một thuật toán có hai giai đoạn. Nếu giai đoạn đầu xử lý nhiều phần tử hơn, giai đoạn sau có thể còn ít phần tử hơn; chi phí hai giai đoạn có thể tương quan âm. Ngược lại, khi đầu vào khó làm cả hai giai đoạn đều chậm, tương quan có thể dương.

Nếu bỏ qua hiệp phương sai dương, ta có thể đánh giá thấp phương sai tổng. Nếu bỏ qua hiệp phương sai âm, ta có thể đánh giá cao phương sai tổng. Chỉ khi có độc lập hoặc chứng minh được hiệp phương sai bằng `0`, ta mới được cộng riêng các phương sai.

## 10. Định luật phương sai toàn phần

Thời gian chạy có thể dao động vì hai nguồn: loại đầu vào và ngẫu nhiên nội bộ của thuật toán. Gọi `I` là đầu vào và `R` là ngẫu nhiên nội bộ. Đặt `X=T_A(I;R)`.

Định luật phương sai toàn phần cho:

\[
\boxed{\operatorname{Var}(X)
=\mathbb E[\operatorname{Var}(X\mid I)]
+\operatorname{Var}(\mathbb E[X\mid I]).}
\]

Hai thành phần có ý nghĩa:

- `E[Var(X|I)]`: biến động do thuật toán ngẫu nhiên khi giữ cố định đầu vào.
- `Var(E[X|I])`: biến động giữa các đầu vào về thời gian chạy kỳ vọng có điều kiện.

Nếu thuật toán tất định, khi cố định `I` thì thời gian chạy không còn ngẫu nhiên do `R`, nên thành phần thứ nhất bằng `0`; phương sai đến từ phân bố đầu vào. Nếu dùng cùng một đầu vào nhưng chạy thuật toán ngẫu nhiên nhiều lần, ta có thể đo thành phần biến động nội bộ.

Phân rã này hữu ích khi thiết kế benchmark: muốn biết thuật toán không ổn định vì đầu vào khó khác nhau hay vì ngẫu nhiên nội bộ, cần kiểm soát một nguồn trong khi đo nguồn còn lại.

## 11. Phương sai và bất đẳng thức Chebyshev

Nếu `X` có kỳ vọng `μ` và phương sai hữu hạn `σ²`, bất đẳng thức Chebyshev cho mọi `t>0`:

\[
\boxed{P(|X-\mu|\ge t)\le\frac{\sigma^2}{t^2}.}
\]

Viết theo độ lệch chuẩn, với `k>0`:

\[
P(|X-\mu|\ge k\sigma)\le\frac1{k^2}.
\]

Ví dụ, xác suất thời gian chạy lệch khỏi kỳ vọng ít nhất `3` độ lệch chuẩn không vượt quá `1/9`. Đây là cận tổng quát, đúng với mọi phân phối có phương sai hữu hạn, nhưng thường không chặt.

Chebyshev không yêu cầu phân phối chuẩn. Tuy nhiên, nó chỉ cho cận trên xác suất lệch xa, không cho biết hình dạng chính xác của đuôi phân phối.

## 12. So sánh với bất đẳng thức Markov

Nếu `X` là biến ngẫu nhiên không âm và `a>0`, Markov cho:

\[
P(X\ge a)\le\frac{\mathbb E[X]}{a}.
\]

Chebyshev có thể được suy ra bằng cách áp dụng Markov cho biến không âm `(X-μ)²`:

\[
\begin{aligned}
P(|X-\mu|\ge t)
&=P((X-\mu)^2\ge t^2)\\
&\le\frac{\mathbb E[(X-\mu)^2]}{t^2}\\
&=\frac{\operatorname{Var}(X)}{t^2}.
\end{aligned}
\]

Markov chặn xác suất vượt một ngưỡng dựa trên kỳ vọng của biến không âm. Chebyshev chặn xác suất lệch khỏi trung bình dựa trên phương sai. Nếu quan tâm một thuật toán có thời gian chạy không âm vượt ngưỡng lớn, Markov là lựa chọn cơ bản; nếu quan tâm mức dao động quanh kỳ vọng, Chebyshev trực tiếp hơn.

## 13. Hệ số biến thiên để so sánh độ phân tán tương đối

Độ lệch chuẩn có cùng đơn vị với đại lượng đo. Khi so sánh các thuật toán có kỳ vọng khác nhau, ta có thể dùng hệ số biến thiên:

\[
\boxed{CV=\frac{\sigma_X}{|\mu|}},\qquad \mu\ne0.
\]

CV không có đơn vị. Nó đo độ lệch chuẩn tương đối so với độ lớn kỳ vọng.

Ví dụ:

- Thuật toán A: kỳ vọng `100 ms`, độ lệch chuẩn `10 ms`, nên `CV=0,1`.
- Thuật toán B: kỳ vọng `20 ms`, độ lệch chuẩn `8 ms`, nên `CV=0,4`.

B nhanh hơn theo kỳ vọng, nhưng thời gian của B biến động tương đối lớn hơn. CV hữu ích khi so sánh thang đo khác nhau, nhưng không ổn định khi kỳ vọng gần `0` và không thay thế phân tích đuôi phân phối.

## 14. Phương sai không mô tả toàn bộ phân phối

Hai phân phối có thể có cùng kỳ vọng và phương sai nhưng xác suất ở các vùng cụ thể vẫn khác nhau. Phương sai chỉ tóm tắt moment bậc hai quanh trung bình.

Nó không tự cho biết:

- Phân phối có lệch trái hay lệch phải.
- Đuôi phải có nặng hay không.
- Có những ngoại lệ cực lớn với xác suất rất nhỏ hay không.
- Trung vị hoặc phân vị 95/99 là bao nhiêu.
- Một ngưỡng thời gian cụ thể bị vượt với xác suất bao nhiêu, ngoài các cận tổng quát như Chebyshev.

Vì vậy, khi đánh giá hiệu năng, nên xem thêm histogram, phân vị, xác suất vượt ngưỡng hoặc các cận đuôi phù hợp nếu yêu cầu ứng dụng quan tâm đến độ trễ cực đoan.

## 15. Ước lượng phương sai từ benchmark

Giả sử chạy benchmark `n` lần và thu được các số đo `x₁,...,xₙ`. Trung bình mẫu là:

\[
\bar x=\frac1n\sum_{i=1}^{n}x_i.
\]

Phương sai mẫu không chệch (với các mẫu độc lập cùng phân phối) là:

\[
\boxed{s^2=\frac1{n-1}\sum_{i=1}^{n}(x_i-\bar x)^2.}
\]

Độ lệch chuẩn mẫu là `s=√s²`. Mẫu số `n-1` hiệu chỉnh việc dùng chính dữ liệu để ước lượng trung bình; nếu chỉ mô tả phương sai của toàn bộ tập số đo đang có, có thể dùng mẫu số `n`, nhưng đó là một đại lượng mô tả khác.

Các số đo benchmark chỉ có thể được xem là mẫu độc lập cùng phân phối khi quy trình đo hỗ trợ giả định đó. Cache nóng dần, JIT warm-up, tải hệ thống thay đổi, bộ gom rác hoặc các phép đo nối tiếp có thể tạo tương quan. Khi có tương quan, công thức mẫu đơn giản vẫn mô tả độ phân tán của các số đo quan sát, nhưng diễn giải suy luận thống kê cần thận trọng.

## 16. Ví dụ tính phương sai mẫu

Giả sử năm lần chạy có thời gian (ms):

```text
8, 9, 10, 11, 12
```

Trung bình mẫu:

\[
\bar x=\frac{8+9+10+11+12}{5}=10.
\]

Tổng bình phương độ lệch:

\[
(8-10)^2+(9-10)^2+0^2+1^2+2^2=10.
\]

Phương sai mẫu:

\[
s^2=\frac{10}{5-1}=2.5\text{ ms}^2.
\]

Độ lệch chuẩn mẫu:

\[
s=\sqrt{2.5}\approx1.58\text{ ms}.
\]

Độ lệch chuẩn cho thấy các số đo dao động quanh trung bình khoảng `1,58 ms` theo thước đo độ phân tán chuẩn. Nó không có nghĩa mọi lần chạy đều nằm trong khoảng `10±1,58 ms`.

## 17. Dùng phương sai khi so sánh thuật toán

Khi hai thuật toán có thời gian chạy ngẫu nhiên, nên báo cáo nhiều đại lượng:

| Đại lượng | Ý nghĩa |
| --- | --- |
| Trung bình | Chi phí kỳ vọng theo mô hình đo |
| Phương sai | Độ phân tán bình phương quanh trung bình |
| Độ lệch chuẩn | Độ phân tán theo cùng đơn vị với thời gian |
| Trung vị | Điểm chia đôi số lần chạy |
| Phân vị 95/99 | Ngưỡng mà phần lớn lần chạy không vượt qua |
| Worst-case hoặc cận lý thuyết | Bảo đảm cho miền đầu vào được nêu |

Ví dụ, thuật toán ngẫu nhiên có thể có thời gian kỳ vọng thấp nhưng độ lệch chuẩn lớn. Nếu hệ thống cần đáp ứng thời hạn, một thuật toán có kỳ vọng nhỉnh hơn nhưng phương sai và đuôi phải nhỏ hơn có thể phù hợp hơn. Quyết định cần dựa trên yêu cầu thực tế, đặc biệt là xác suất vượt ngưỡng thời gian.

Không nên xem phương sai nhỏ là bằng chứng worst-case tốt. Một phân phối có thể có phần lớn xác suất tập trung gần trung bình nhưng vẫn có một ngoại lệ rất lớn với xác suất nhỏ. Muốn bảo đảm cứng, cần cận worst-case hoặc một cận đuôi đủ mạnh.

## 18. Phương sai của số phép so sánh trong thuật toán ngẫu nhiên

Giả sử thuật toán ngẫu nhiên thực hiện số phép so sánh `X`. Kỳ vọng `E[X]` mô tả số phép so sánh trung bình, còn `Var(X)` mô tả mức độ khác nhau giữa các lần chọn ngẫu nhiên.

Ví dụ, trong một thuật toán có nhiều bước thử độc lập, nếu bước `i` dùng số phép so sánh `Xᵢ` với phương sai `σᵢ²`, phương sai tổng là:

\[
\operatorname{Var}\left(\sum_iX_i\right)
=\sum_i\sigma_i^2
\]

nếu các bước độc lập. Nếu một kết quả ngẫu nhiên ảnh hưởng các bước sau, cần tính covariance hoặc dùng định luật phương sai toàn phần.

Phân tích cả kỳ vọng lẫn phương sai giúp phân biệt thuật toán có chi phí trung bình tốt và ổn định với thuật toán có chi phí trung bình tốt nhưng đôi khi dao động mạnh.

## 19. Phương sai và độ tập trung khi số bước tăng

Giả sử `X₁,...,Xₙ` độc lập, cùng kỳ vọng `μ` và phương sai `σ²`. Trung bình mẫu:

\[
\bar X_n=\frac1n\sum_{i=1}^{n}X_i.
\]

Kỳ vọng:

\[
\mathbb E[\bar X_n]=\mu.
\]

Phương sai:

\[
\operatorname{Var}(\bar X_n)
=\frac1{n^2}\operatorname{Var}\left(\sum_iX_i\right)
=\frac{\sigma^2}{n}.
\]

Độ lệch chuẩn của trung bình mẫu là `σ/√n`. Khi số mẫu độc lập tăng, trung bình mẫu thường tập trung hơn quanh kỳ vọng. Đây là cơ sở của luật số lớn và nhiều kết quả thống kê.

Trong benchmark, kết quả này không tự động áp dụng nếu các lần chạy phụ thuộc, môi trường thay đổi theo thời gian hoặc phân phối không ổn định. Tăng số lần đo không khắc phục được một quy trình đo có thiên lệch hệ thống.

## 20. Quy trình phân tích độ phân tán

Khi đánh giá biến động của thời gian chạy hoặc số phép toán, hãy làm theo các bước:

1. Xác định biến ngẫu nhiên cần đo, chẳng hạn thời gian chạy `X`.
2. Xác định nguồn ngẫu nhiên: phân bố đầu vào, ngẫu nhiên nội bộ hoặc cả hai.
3. Xác định miền giá trị và kiểm tra kỳ vọng, phương sai có hữu hạn không.
4. Tính hoặc chặn kỳ vọng `μ`.
5. Tính phương sai bằng `E[(X-μ)²]` hoặc `E[X²]-μ²`.
6. Lấy căn để có độ lệch chuẩn cùng đơn vị với đại lượng đo.
7. Nếu tổng chi phí gồm nhiều biến, kiểm tra tính độc lập và các covariance.
8. Dùng Chebyshev hoặc cận đuôi phù hợp để chặn xác suất lệch xa.
9. Với dữ liệu thực nghiệm, tính trung bình mẫu, phương sai mẫu và kiểm tra sự phụ thuộc giữa các lần đo.
10. Báo cáo thêm phân vị hoặc xác suất vượt ngưỡng nếu độ trễ cực đoan quan trọng.

```mermaid
flowchart TD
    A[Chọn biến ngẫu nhiên X: thời gian hoặc số phép toán] --> B[Xác định nguồn ngẫu nhiên]
    B --> C[Tính kỳ vọng mu]
    C --> D[Tính Var(X) = E[(X-mu)^2]]
    D --> E[Lấy căn: độ lệch chuẩn]
    E --> F{Tổng của nhiều biến?}
    F -->|Có| G[Kiểm tra độc lập và covariance]
    F -->|Không| H[Đánh giá phân phối]
    G --> H
    H --> I[Chebyshev hoặc cận đuôi]
    I --> J[Báo cáo mean, variance, SD và phân vị]
```

## 21. Những lỗi thường gặp

- **Đồng nhất phương sai với độ lệch chuẩn:** phương sai có đơn vị bình phương; độ lệch chuẩn cùng đơn vị với biến ban đầu.
- **Nghĩ phương sai nhỏ bảo đảm không có ngoại lệ:** một xác suất rất nhỏ vẫn có thể gắn với giá trị cực lớn.
- **Cộng phương sai mà bỏ covariance:** chỉ được cộng trực tiếp khi độc lập hoặc đã chứng minh hiệp phương sai bằng `0`.
- **Cho rằng covariance bằng `0` suy ra độc lập:** điều này không đúng trong trường hợp tổng quát.
- **Nhầm nguồn ngẫu nhiên:** biến động do đầu vào khác với biến động do thuật toán ngẫu nhiên khi giữ đầu vào cố định.
- **Dùng phương sai mẫu sai mẫu số:** `n-1` thường dùng cho ước lượng không chệch từ mẫu iid; `n` dùng cho mô tả tập dữ liệu quan sát.
- **Diễn giải Chebyshev như xác suất chính xác:** đây là cận trên tổng quát, có thể lỏng.
- **Xem các lần benchmark là độc lập mà không kiểm tra:** warm-up, cache và tải hệ thống có thể gây tương quan.
- **Chỉ báo cáo trung bình:** phân vị và độ phân tán có thể quan trọng hơn với hệ thống nhạy độ trễ.
- **Dùng CV khi kỳ vọng gần 0:** tỷ số có thể không ổn định hoặc không có ý nghĩa.

## 22. Danh sách kiểm tra

Trước khi diễn giải phương sai trong phân tích thuật toán, hãy tự hỏi:

- Biến ngẫu nhiên đang đo là thời gian, số phép toán hay đại lượng nào?
- Kỳ vọng được tính theo phân bố đầu vào hay ngẫu nhiên nội bộ?
- Moment bậc hai có hữu hạn không?
- Đã phân biệt phương sai với độ lệch chuẩn chưa?
- Các biến thành phần có độc lập không; nếu không, covariance được xử lý thế nào?
- Có thể dùng định luật phương sai toàn phần để tách nguồn biến động không?
- Cận Chebyshev đang nói về độ lệch bao nhiêu và xác suất tối đa nào?
- Dữ liệu benchmark có đủ điều kiện để dùng phương sai mẫu không chệch không?
- Có cần thêm median, percentile hoặc xác suất vượt ngưỡng không?
- Kết luận về độ phân tán có bị nhầm thành bảo đảm worst-case không?

Kỳ vọng cho biết mức chi phí trung bình, còn phương sai và độ lệch chuẩn cho biết chi phí dao động quanh mức đó ra sao. Khi phân tích thuật toán, cần xác định rõ nguồn ngẫu nhiên, xét covariance khi cộng nhiều thành phần và dùng cận xác suất để diễn giải mức lệch. Kết hợp mean, variance, standard deviation và các phân vị giúp đánh giá cả hiệu năng trung bình lẫn độ ổn định của thuật toán.
