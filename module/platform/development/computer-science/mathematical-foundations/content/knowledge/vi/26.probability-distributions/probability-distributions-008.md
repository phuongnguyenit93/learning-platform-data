# Phân phối mũ và thời gian chờ

Một hệ thống chờ sự kiện tiếp theo: yêu cầu mới đến, thông báo được phát ra hoặc một tác vụ kết thúc trong một mô hình lý tưởng. Nếu tốc độ xuất hiện sự kiện được mô tả bằng một tham số không đổi và thời gian đã chờ không làm thay đổi phân phối của phần chờ còn lại, **phân phối mũ** là một mô hình tự nhiên.

Phân phối này có công thức đơn giản, nhưng giả thiết của nó khá cụ thể. Một đại lượng là thời gian và không âm chưa đủ để kết luận nó có phân phối mũ. Đặc biệt, thời gian phục vụ một yêu cầu, thời gian giữa hai yêu cầu đến và tổng thời gian trong hàng đợi là những đại lượng khác nhau.

Bài học xây dựng các công thức xác suất, diễn giải tính không nhớ, liên hệ với quá trình Poisson và chỉ ra cách dùng mô hình để phân tích ngưỡng thời gian chờ.

## 1. Định nghĩa và tham số tốc độ

Biến ngẫu nhiên \(T\) có phân phối mũ với tham số tốc độ \(\lambda>0\), ký hiệu

\[
T\sim\operatorname{Exp}(\lambda),
\]

nếu có mật độ:

\[
\boxed{
f_T(t)=
\begin{cases}
\lambda e^{-\lambda t},&t\ge0,\\
0,&t<0.
\end{cases}
}
\]

Miền giá trị không âm phù hợp với việc đo thời gian chờ từ một mốc tham chiếu.

Tham số \(\lambda\) là **tốc độ**, có đơn vị nghịch đảo thời gian. Nếu \(T\) tính bằng giây thì \(\lambda\) tính theo mỗi giây. Tích \(\lambda t\) không có đơn vị.

### 1.1. Tham số lớn hơn nghĩa là chờ ngắn hơn

Với cùng một ngưỡng \(t>0\), xác suất vẫn phải chờ sau ngưỡng đó sẽ là \(e^{-\lambda t}\). Khi \(\lambda\) tăng, xác suất này giảm.

Vì vậy, \(\lambda\) lớn tương ứng với sự kiện đến nhanh hơn và thời gian chờ điển hình ngắn hơn.

Không nên đọc \(\lambda\) là thời gian chờ trung bình. Trung bình bằng \(1/\lambda\), sẽ được suy ra ở phần sau.

### 1.2. Hai quy ước tham số

Một số tài liệu dùng tham số tỷ lệ thời gian, hay scale:

\[
\theta=1/\lambda.
\]

Khi đó mật độ được viết:

\[
f_T(t)=\frac1\theta e^{-t/\theta}\qquad(t\ge0).
\]

Hai dạng mô tả cùng họ phân phối, nhưng ý nghĩa tham số đảo nhau. Khi dùng một công thức hoặc hàm thư viện, phải kiểm tra nó nhận rate \(\lambda\) hay scale \(\theta\).

## 2. Kiểm tra mật độ hợp lệ

Mật độ không âm vì \(\lambda>0\) và hàm mũ luôn dương.

Tổng diện tích:

\[
\begin{aligned}
\int_{-\infty}^{\infty}f_T(t)\,dt
&=\int_0^\infty\lambda e^{-\lambda t}\,dt\\
&=[-e^{-\lambda t}]_0^\infty\\
&=1.
\end{aligned}
\]

Do đó đây là mật độ xác suất hợp lệ.

Giá trị \(f_T(0)=\lambda\) có thể lớn hơn \(1\). Điều đó không có nghĩa xác suất bằng 0 vượt quá 1. Mật độ không phải xác suất tại một điểm; với phân phối mũ:

\[
P(T=t)=0\qquad\text{với mọi }t.
\]

Xác suất được tính bằng tích phân trên một khoảng.

## 3. CDF và hàm sống sót

Hàm phân phối tích lũy:

\[
F_T(t)=P(T\le t).
\]

Với \(t\ge0\):

\[
\begin{aligned}
F_T(t)
&=\int_0^t\lambda e^{-\lambda u}\,du\\
&=1-e^{-\lambda t}.
\end{aligned}
\]

Vậy:

\[
\boxed{
F_T(t)=
\begin{cases}
0,&t<0,\\
1-e^{-\lambda t},&t\ge0.
\end{cases}
}
\]

Hàm sống sót, hay xác suất đuôi, là:

\[
S_T(t)=P(T>t).
\]

Với \(t\ge0\):

\[
\boxed{S_T(t)=e^{-\lambda t}.}
\]

Trong ngữ cảnh chờ sự kiện, “sống sót sau \(t\)” được hiểu là sự kiện chưa xảy ra sau thời gian \(t\). Tên gọi không giới hạn công thức vào bài toán tuổi thọ.

### 3.1. Xác suất nằm trong một khoảng

Nếu \(0\le a<b\):

\[
\boxed{
P(a<T\le b)
=F_T(b)-F_T(a)
=e^{-\lambda a}-e^{-\lambda b}.
}
\]

Do không có khối xác suất tại điểm, thêm hoặc bỏ dấu bằng ở đầu mút không làm thay đổi xác suất khoảng.

### 3.2. Các công thức cần đọc đúng

| Câu hỏi | Xác suất, với \(t\ge0\) |
|---|---|
| Chờ không quá \(t\) | \(1-e^{-\lambda t}\) |
| Chờ lâu hơn \(t\) | \(e^{-\lambda t}\) |
| Chờ đúng \(t\) | 0 |
| Chờ từ \(a\) tới \(b\), \(0\le a<b\) | \(e^{-\lambda a}-e^{-\lambda b}\) |

Một lỗi thường gặp là dùng \(\lambda e^{-\lambda t}\) làm xác suất vượt ngưỡng. Biểu thức đó là mật độ, còn xác suất vượt ngưỡng là \(e^{-\lambda t}\).

## 4. Ví dụ tính xác suất với tốc độ 0,5 mỗi giây

Giả sử:

\[
T\sim\operatorname{Exp}(0{,}5),
\]

trong đó \(T\) tính bằng giây.

Xác suất sự kiện xảy ra trong vòng 1 giây:

\[
P(T\le1)=1-e^{-0{,}5}\approx0{,}39347.
\]

Xác suất vẫn phải chờ sau 3 giây:

\[
P(T>3)=e^{-1{,}5}\approx0{,}22313.
\]

Xác suất thời gian chờ nằm giữa 2 và 5 giây:

\[
P(2<T\le5)=e^{-1}-e^{-2{,}5}\approx0{,}28579.
\]

Các xác suất này được suy ra từ mô hình. Việc một hệ thống thật có thời gian trung bình gần 2 giây không tự chứng minh nó tuân theo phân phối mũ hoặc có các xác suất đuôi trên.

## 5. Kỳ vọng và phương sai

Kỳ vọng được tính bằng:

\[
\mathbb E[T]=\int_0^\infty t\lambda e^{-\lambda t}\,dt.
\]

Lấy tích phân từng phần:

\[
\mathbb E[T]
=[-te^{-\lambda t}]_0^\infty
+\int_0^\infty e^{-\lambda t}\,dt
=\frac1\lambda.
\]

Do đó:

\[
\boxed{\mathbb E[T]=1/\lambda.}
\]

Tương tự, tích phân từng phần cho:

\[
\mathbb E[T^2]=\frac2{\lambda^2}.
\]

Suy ra:

\[
\begin{aligned}
\operatorname{Var}(T)
&=\mathbb E[T^2]-(\mathbb E[T])^2\\
&=\frac2{\lambda^2}-\frac1{\lambda^2}\\
&=\frac1{\lambda^2}.
\end{aligned}
\]

Vì vậy:

\[
\boxed{\operatorname{Var}(T)=1/\lambda^2,
\qquad\sigma_T=1/\lambda.}
\]

Độ lệch chuẩn bằng trung bình. Đây là một đặc trưng của họ phân phối mũ, không phải tính chất chung của mọi thời gian chờ.

Với \(\lambda=0{,}5\) mỗi giây:

\[
\mathbb E[T]=2\text{ giây},
\qquad
\operatorname{Var}(T)=4\text{ giây}^2.
\]

Một lần chờ không bắt buộc kéo dài gần đúng trung bình. Phân phối mũ có đuôi kéo dài về phía thời gian lớn.

## 6. Trung vị và các phân vị

Phân vị mức \(q\in(0,1)\) là giá trị \(t_q\) thỏa:

\[
P(T\le t_q)=q.
\]

Giải:

\[
1-e^{-\lambda t_q}=q,
\]

cho:

\[
\boxed{t_q=-\frac{\ln(1-q)}{\lambda}.}
\]

Trung vị là phân vị \(q=1/2\):

\[
\boxed{t_{0{,}5}=\frac{\ln2}{\lambda}.}
\]

Trung vị nhỏ hơn trung bình vì \(\ln2<1\).

Với \(\lambda=0{,}5\) mỗi giây:

| Đại lượng | Giá trị gần đúng |
|---|---:|
| Trung vị | 1,3863 giây |
| Trung bình | 2 giây |
| Phân vị 95% | 5,9915 giây |
| Phân vị 99% | 9,2103 giây |

Bảng cho thấy thời gian trung bình không đại diện cho ngưỡng mà gần như mọi yêu cầu đều hoàn thành. Nếu cần kiểm soát xác suất vượt ngưỡng, phải dùng xác suất đuôi hoặc phân vị.

## 7. Tính không nhớ

Phân phối mũ có tính chất:

\[
\boxed{
P(T>s+t\mid T>s)=P(T>t)
\qquad s,t\ge0.
}
\]

Điều kiện \(T>s\) nói sự kiện chưa xảy ra sau \(s\) đơn vị thời gian. Vế trái là xác suất phải chờ thêm hơn \(t\) đơn vị nữa. Nó bằng xác suất chờ hơn \(t\) ngay từ đầu.

### 7.1. Chứng minh

Vì \(\{T>s+t\}\subseteq\{T>s\}\), và \(P(T>s)>0\):

\[
\begin{aligned}
P(T>s+t\mid T>s)
&=\frac{P(T>s+t)}{P(T>s)}\\
&=\frac{e^{-\lambda(s+t)}}{e^{-\lambda s}}\\
&=e^{-\lambda t}\\
&=P(T>t).
\end{aligned}
\]

### 7.2. Ví dụ đã chờ 4 giây

Với \(\lambda=0{,}5\), giả sử sự kiện chưa xảy ra sau 4 giây. Xác suất vẫn phải chờ thêm hơn 1 giây là:

\[
P(T>5\mid T>4)=e^{-0{,}5}\approx0{,}60653.
\]

Không dùng \(P(T>5)=e^{-2{,}5}\), vì câu hỏi mới đã biết sự kiện chưa xảy ra trong 4 giây đầu.

Phần chờ còn lại \(T-4\), khi điều kiện \(T>4\), vẫn có phân phối mũ cùng tốc độ. Vì thế kỳ vọng phần chờ thêm vẫn bằng 2 giây.

### 7.3. Không nhớ không có nghĩa các biến cố theo thời gian độc lập

Các biến cố \(\{T>s+t\}\) và \(\{T>s\}\) có quan hệ bao hàm, không phải hai biến cố độc lập nói chung. Tính không nhớ là một đẳng thức về phân phối phần thời gian còn lại khi đã có điều kiện chưa xảy ra sự kiện.

Cũng không nên hiểu rằng thời gian đã chờ bị xóa khỏi tổng thời gian. Nếu đã chờ \(s\) mà sự kiện chưa xảy ra, kỳ vọng tổng thời gian theo điều kiện đó là \(s+1/\lambda\), còn kỳ vọng phần chờ thêm là \(1/\lambda\).

## 8. Tốc độ rủi ro không đổi

Hàm tốc độ rủi ro, hay hazard, được định nghĩa tại những thời điểm thích hợp bởi:

\[
h(t)=\frac{f_T(t)}{S_T(t)}.
\]

Với phân phối mũ:

\[
\boxed{h(t)=\lambda\qquad(t\ge0).}
\]

Một cách đọc cục bộ: nếu chưa có sự kiện tới thời điểm \(t\), thì với \(\Delta t>0\) nhỏ:

\[
P(t<T\le t+\Delta t\mid T>t)
\approx\lambda\Delta t.
\]

Chính xác hơn:

\[
P(t<T\le t+\Delta t\mid T>t)
=1-e^{-\lambda\Delta t}.
\]

Xác suất trong khoảng thời gian tiếp theo phụ thuộc độ dài khoảng, không phụ thuộc đã chờ bao lâu.

Tốc độ \(\lambda\) không phải một xác suất. Nó có thể lớn hơn 1 theo đơn vị đang dùng. Chỉ biểu thức như \(1-e^{-\lambda\Delta t}\) mới là xác suất trên một khoảng.

Nếu một thành phần càng dùng lâu càng dễ hỏng, hoặc một tiến trình càng chờ lâu càng gần hạn kết thúc xác định, giả thiết tốc độ không đổi có thể không phù hợp.

## 9. Liên hệ với quá trình Poisson thuần nhất

Giả sử sự kiện đến theo một **quá trình Poisson thuần nhất** tốc độ \(\lambda\). Những đặc trưng cốt lõi gồm:

- Số sự kiện trong khoảng độ dài \(t\) có phân phối Poisson với tham số \(\lambda t\).
- Số sự kiện trên các khoảng thời gian không giao nhau độc lập.
- Phân phối số sự kiện phụ thuộc độ dài khoảng, không phụ thuộc vị trí của khoảng trên trục thời gian.

Gọi \(N(t)\) là số sự kiện từ mốc 0 tới thời điểm \(t\), và \(T\) là thời gian tới sự kiện đầu tiên. Khi đó:

\[
\{T>t\}=\{N(t)=0\}.
\]

Vì \(N(t)\sim\operatorname{Poisson}(\lambda t)\):

\[
P(T>t)=P(N(t)=0)=e^{-\lambda t}.
\]

Đây đúng là hàm sống sót của \(\operatorname{Exp}(\lambda)\).

Trong quá trình Poisson thuần nhất, các khoảng thời gian liên tiếp giữa hai sự kiện độc lập và cùng có phân phối mũ tốc độ \(\lambda\).

### 9.1. Đếm và chờ là hai đại lượng khác nhau

| Đại lượng | Phân phối trong mô hình Poisson thuần nhất |
|---|---|
| Số sự kiện trong một khoảng thời gian cố định \(t\) | Poisson\((\lambda t)\) |
| Thời gian tới sự kiện tiếp theo | Mũ\((\lambda)\) |

Một bên nhận giá trị nguyên không âm, bên kia nhận thời gian liên tục. Tham số \(\lambda t\) của số đếm không có đơn vị, còn \(\lambda\) là tốc độ.

### 9.2. Trung bình tốc độ chưa đủ để suy ra mô hình Poisson

Một luồng yêu cầu có trung bình 10 yêu cầu/giây không tự động là quá trình Poisson. Nó có thể đến thành từng đợt, theo chu kỳ hoặc chịu ảnh hưởng của một nguồn chung.

Nếu tốc độ thay đổi rõ theo thời gian, giả thiết thuần nhất không phù hợp. Cần mô hình khác hoặc chia phạm vi để các giả thiết được nêu chính xác hơn.

## 10. Chọn ngưỡng thời gian từ xác suất đuôi

Giả sử \(T\sim\operatorname{Exp}(\lambda)\) và muốn ngưỡng \(d\) thỏa:

\[
P(T>d)\le\varepsilon,
\qquad0<\varepsilon<1.
\]

Dùng hàm sống sót:

\[
e^{-\lambda d}\le\varepsilon.
\]

Lấy logarit và giải:

\[
\boxed{d\ge-\frac{\ln\varepsilon}{\lambda}.}
\]

Với \(\lambda=0{,}5\) mỗi giây, muốn xác suất vượt ngưỡng không quá \(1\%\), cần:

\[
d\ge-\frac{\ln0{,}01}{0{,}5}\approx9{,}2103\text{ giây}.
\]

Con số này là kết luận trong mô hình mũ đã giả định. Khi dùng cho hệ thống thật, cần kiểm tra rằng biến được mô hình hóa đúng là thời gian liên quan tới ngưỡng đó.

Nếu \(T\) là khoảng chờ yêu cầu đến, kết quả không trực tiếp cho thời gian xử lý yêu cầu. Nếu \(T\) là thời gian xử lý, nó chưa tự bao gồm thời gian xếp hàng trước khi xử lý.

## 11. Cắt thời gian quan sát tạo ra một mô hình khác

Nếu hệ thống đặt thời hạn \(d\), thời gian được ghi lại có thể là:

\[
Y=\min(T,d).
\]

Mọi trường hợp \(T\ge d\) bị gộp thành \(Y=d\). Vì vậy:

\[
P(Y=d)=P(T\ge d)=e^{-\lambda d}.
\]

Biến \(Y\) không còn có phân phối mũ thuần túy. Nó có:

- Phần liên tục trên \([0,d)\).
- Khối xác suất tại \(d\) do những lần bị cắt ngưỡng.

Một bảng dữ liệu chứa nhiều giá trị đúng bằng thời hạn không có nghĩa thời gian nền \(T\) thật sự tập trung tại đó. Đó có thể là tác động của cách quan sát.

Tương tự, nếu chỉ giữ các yêu cầu hoàn thành trước thời hạn, phân phối dữ liệu đã bị điều kiện hóa theo \(T<d\), không còn là toàn bộ phân phối ban đầu.

## 12. Nhiều thời gian chờ độc lập: giá trị nhỏ nhất

Giả sử:

\[
T_i\sim\operatorname{Exp}(\lambda_i),
\qquad i=1,\ldots,n,
\]

và các biến độc lập đồng thời. Đặt:

\[
M=\min(T_1,\ldots,T_n).
\]

Muốn \(M>t\), tất cả thời gian phải lớn hơn \(t\). Do độc lập:

\[
\begin{aligned}
P(M>t)
&=\prod_{i=1}^{n}P(T_i>t)\\
&=\prod_{i=1}^{n}e^{-\lambda_i t}\\
&=e^{-(\lambda_1+\cdots+\lambda_n)t}.
\end{aligned}
\]

Do đó:

\[
\boxed{M\sim\operatorname{Exp}(\lambda_1+\cdots+\lambda_n).}
\]

Ví dụ, hai nguồn sự kiện độc lập có tốc độ 2 và 3 mỗi giây. Thời gian tới sự kiện đầu tiên từ bất kỳ nguồn nào có tốc độ 5 mỗi giây, trung bình \(1/5\) giây.

Tính độc lập là điều kiện quan trọng. Nếu hai thời gian luôn bằng nhau vì cùng một cơ chế, lấy giá trị nhỏ nhất không làm tốc độ tăng gấp đôi.

### 12.1. Giá trị nhỏ nhất khác tổng thời gian

Không áp dụng công thức cộng tốc độ cho \(T_1+T_2\). Nếu hai biến độc lập cùng tốc độ \(\lambda\), tổng có mật độ:

\[
f_{T_1+T_2}(t)=\lambda^2t e^{-\lambda t}
\qquad(t\ge0),
\]

không phải mật độ mũ. Trung bình tổng bằng \(2/\lambda\), còn trung bình giá trị nhỏ nhất bằng \(1/(2\lambda)\).

Một hệ thống chạy hai bước nối tiếp cần xét tổng; một hệ thống chờ sự kiện sớm nhất từ hai nguồn cần xét giá trị nhỏ nhất. Cấu trúc quy trình quyết định phép toán lên biến ngẫu nhiên.

## 13. Đổi đơn vị thời gian

Nếu \(T\) tính bằng giây và \(Y=1000T\) tính bằng mili giây, thì:

\[
P(Y>y)
=P(T>y/1000)
=e^{-\lambda y/1000}.
\]

Vậy:

\[
\boxed{Y\sim\operatorname{Exp}(\lambda/1000).}
\]

Tốc độ 2 mỗi giây tương ứng tốc độ \(0{,}002\) mỗi mili giây. Trung bình 0,5 giây tương ứng 500 mili giây.

Tổng quát, nếu \(a>0\) và \(Y=aT\), thì \(Y\) có tốc độ \(\lambda/a\). Giá trị số của rate thay đổi ngược với hệ số đổi thời gian; xác suất của cùng một tình huống thực tế vẫn giữ nguyên.

## 14. Mô phỏng bằng biến đổi ngược

Nếu \(U\) đều trên \((0,1)\), đặt:

\[
\boxed{T=-\frac{\ln U}{\lambda}.}
\]

Với \(t\ge0\):

\[
\begin{aligned}
P(T>t)
&=P(-\ln U>\lambda t)\\
&=P(U<e^{-\lambda t})\\
&=e^{-\lambda t}.
\end{aligned}
\]

Vì thế \(T\sim\operatorname{Exp}(\lambda)\).

Một dạng tương đương là \(-\ln(1-U)/\lambda\) khi \(U\) đều. Trong mã phải chú ý đầu mút để không lấy logarit của 0.

Ví dụ minh họa Python:

```python
import math
from random import Random


def sample_exponential(rate, rng):
    if rate <= 0:
        raise ValueError("rate phải dương")

    # random() cho giá trị trong [0, 1).
    # Bỏ riêng giá trị 0 để phép log được xác định.
    u = rng.random()
    while u == 0.0:
        u = rng.random()
    return -math.log(u) / rate


rng = Random(2026)
rate = 0.5
samples = [sample_exponential(rate, rng) for _ in range(10_000)]

sample_mean = sum(samples) / len(samples)
print(sample_mean)
# So sánh với trung bình mô hình 1 / rate = 2 giây.
```

Bộ sinh giả ngẫu nhiên mô phỏng giả thiết biến đều; seed cố định giúp tái lập dãy số. Một trung bình mẫu gần \(1/\lambda\) chỉ là một kiểm tra hạn chế, không tự xác nhận toàn bộ phân phối hoặc tính không nhớ của dữ liệu thực.

## 15. Kiểm tra mức phù hợp của mô hình

Trước khi dùng phân phối mũ cho một đại lượng trong phần mềm, cần xem:

- Đại lượng có phải thời gian không âm từ một mốc xác định không?
- Có lý do cho tốc độ gần như không đổi trong phạm vi đang xét không?
- Thời gian đã chờ có làm thay đổi rõ khả năng sự kiện xảy ra tiếp theo không?
- Dữ liệu có bị làm tròn, cắt thời hạn, lọc chỉ trường hợp thành công hoặc trộn nhiều nhóm khác tốc độ không?
- Các khoảng thời gian được kết hợp có thật sự độc lập khi công thức yêu cầu không?

Nếu trộn nhiều nhóm có tốc độ khác nhau, phân phối tổng thể thường không còn là một phân phối mũ duy nhất. Một trung bình chung không đủ để xóa khác biệt giữa các nhóm.

Các kiểm tra này phục vụ việc xác định giả thiết mô hình. Chúng không phải một kết luận tự động rằng mọi dữ liệu phù hợp hoặc không phù hợp chỉ từ một biểu đồ hay một thống kê.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Rate \(\lambda\) là thời gian trung bình | Trung bình là \(1/\lambda\); kiểm tra đơn vị |
| \(\lambda e^{-\lambda t}\) là xác suất chờ quá \(t\) | Đó là mật độ; xác suất đuôi là \(e^{-\lambda t}\) |
| Đã chờ lâu nên chắc sắp xảy ra trong mô hình mũ | Tính không nhớ giữ nguyên phân phối phần chờ thêm |
| Tính không nhớ nghĩa là các biến cố đuôi độc lập | Đó là một đẳng thức có điều kiện, không phải độc lập giữa các biến cố bao hàm |
| Có thời gian không âm nên dùng mũ | Cần giả thiết phân phối, không chỉ miền giá trị |
| Trung bình tốc độ đủ để suy ra quá trình Poisson | Cần cấu trúc số đếm và độc lập gia số phù hợp |
| Tổng các biến mũ là mũ với tổng tốc độ | Công thức tổng tốc độ áp dụng cho giá trị nhỏ nhất của các biến độc lập |
| Dữ liệu bị cắt thời hạn vẫn là mẫu mũ đầy đủ | Cần mô hình hóa cơ chế quan sát và khối xác suất ở ngưỡng |
| Dùng một rate với mọi đơn vị thời gian | Đổi rate ngược với hệ số đổi thời gian |

## 17. Bài tập tự kiểm tra

### Bài 1: xác suất đuôi

Cho \(T\sim\operatorname{Exp}(2)\), thời gian tính bằng phút. Tính xác suất chờ quá 1 phút và trung bình thời gian chờ.

**Gợi ý lời giải:** \(P(T>1)=e^{-2}\approx0{,}13534\); trung bình bằng \(1/2\) phút, tức 30 giây.

### Bài 2: xác suất khoảng

Với cùng biến ở Bài 1, tính \(P(0{,}5<T\le1{,}5)\).

**Gợi ý lời giải:** \(e^{-1}-e^{-3}\approx0{,}31809\).

### Bài 3: đã chờ một khoảng

Cho \(T\sim\operatorname{Exp}(0{,}5)\), tính \(P(T>7\mid T>5)\).

**Gợi ý lời giải:** Phần chờ thêm là 2, nên xác suất bằng \(e^{-0{,}5\times2}=e^{-1}\).

### Bài 4: tìm ngưỡng

Một thời gian mũ có tốc độ 4 mỗi giây. Tìm ngưỡng \(d\) để xác suất vượt ngưỡng bằng \(0{,}05\).

**Gợi ý lời giải:** \(d=-\ln(0{,}05)/4\approx0{,}74893\) giây.

### Bài 5: hai nguồn độc lập

Hai thời gian chờ độc lập có tốc độ 1 và 3 mỗi giây. Tìm phân phối và kỳ vọng thời gian tới sự kiện sớm nhất.

**Gợi ý lời giải:** Giá trị nhỏ nhất có phân phối mũ tốc độ 4 mỗi giây, trung bình \(1/4\) giây.

### Bài 6: ghi nhận theo thời hạn

Cho \(T\sim\operatorname{Exp}(1)\), hệ thống chỉ ghi \(Y=\min(T,2)\). Xác suất bản ghi đúng bằng 2 là bao nhiêu? \(Y\) còn là một biến có mật độ mũ thuần túy không?

**Gợi ý lời giải:** \(P(Y=2)=e^{-2}\). Không; \(Y\) có khối xác suất tại 2 ngoài phần liên tục trước ngưỡng.

## 18. Những điều cần nắm vững

Phân phối mũ tốc độ \(\lambda\) có mật độ \(\lambda e^{-\lambda t}\), xác suất đuôi \(e^{-\lambda t}\), trung bình \(1/\lambda\) và phương sai \(1/\lambda^2\). Tính không nhớ mô tả phần thời gian còn lại khi đã biết sự kiện chưa xảy ra.

Công thức chỉ có ý nghĩa khi rate, đơn vị, đại lượng được chờ và cơ chế quan sát đã được xác định. Trong mô hình Poisson thuần nhất, thời gian giữa các sự kiện là mũ; trong hệ thống thực tế, cần giữ rõ những giả thiết đó trước khi suy ra xác suất vượt ngưỡng hoặc kết hợp nhiều nguồn chờ.
