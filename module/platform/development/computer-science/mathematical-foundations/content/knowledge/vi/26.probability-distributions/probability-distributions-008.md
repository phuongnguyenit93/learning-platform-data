# Phân phối mũ và thời gian chờ

Trong một hệ thống máy tính, ta thường quan tâm đến thời gian phải chờ trước khi một sự kiện xảy ra: gói tin tiếp theo đến máy chủ, yêu cầu tiếp theo được gửi đến hàng đợi, linh kiện gặp lỗi, hoặc một tác vụ hoàn tất. Nếu các sự kiện xuất hiện với tốc độ trung bình ổn định và không phụ thuộc vào lịch sử theo mô hình thích hợp, **phân phối mũ** là một mô hình cơ bản cho thời gian chờ.

Phân phối mũ có mật độ giảm theo hàm mũ, một tham số tốc độ \(\lambda\), và tính chất không nhớ: biết rằng ta đã chờ một khoảng thời gian mà sự kiện vẫn chưa xảy ra không làm thay đổi phân phối của thời gian chờ còn lại. Tính chất này làm cho phân phối mũ đặc biệt hữu ích trong mô hình hàng đợi, độ tin cậy và quá trình Poisson.

Bài học xây dựng phân phối mũ từ hàm mật độ và xác suất sống sót, giải thích tính không nhớ, liên hệ với số sự kiện Poisson, tính kỳ vọng và phân vị, rồi mở rộng sang thời gian chờ nhiều sự kiện và nhiều đồng hồ cạnh tranh.

## 1. Biến ngẫu nhiên biểu diễn thời gian chờ

Gọi \(T\) là thời gian từ một mốc bắt đầu cho đến khi sự kiện đầu tiên xảy ra. Vì thời gian không âm:

\[
T\ge0
\]

Ta có thể đặt \(T\) là:

- Thời gian từ lúc máy chủ sẵn sàng đến khi nhận yêu cầu tiếp theo.
- Thời gian từ lúc một linh kiện bắt đầu hoạt động đến khi hỏng.
- Thời gian giữa hai gói tin liên tiếp đến một nút mạng.
- Thời gian chờ cho đến khi một tác vụ ngẫu nhiên hoàn tất.

Thời gian chờ thường được mô hình hóa bằng biến ngẫu nhiên liên tục. Thay vì hỏi xác suất sự kiện xảy ra chính xác tại giây thứ \(t\), ta hỏi xác suất nó xảy ra trước \(t\), sau \(t\), hoặc trong một khoảng thời gian.

## 2. Định nghĩa phân phối mũ

Biến ngẫu nhiên \(T\) có **phân phối mũ** với tham số tốc độ \(\lambda>0\), ký hiệu:

\[
T\sim\operatorname{Exp}(\lambda)
\]

nếu hàm mật độ xác suất (PDF) là:

\[
\boxed{
f_T(t)=
\begin{cases}
\lambda e^{-\lambda t},&t\ge0\\
0,&t<0
\end{cases}}
\]

Trong đó:

- \(t\) là thời gian chờ.
- \(\lambda\) là tốc độ sự kiện trung bình trên một đơn vị thời gian.
- \(e\) là cơ số của logarit tự nhiên.

Tham số \(\lambda\) phải dương. Đơn vị của \(\lambda\) là nghịch đảo đơn vị thời gian. Nếu thời gian được đo bằng giây, \(\lambda\) có đơn vị sự kiện/giây; nếu thời gian được đo bằng phút, \(\lambda\) có đơn vị sự kiện/phút.

### Kiểm tra mật độ

Mật độ không âm vì \(\lambda>0\) và \(e^{-\lambda t}>0\). Tích phân trên miền thời gian không âm:

\[
\begin{aligned}
\int_{-\infty}^{+\infty}f_T(t)\,dt
&=\int_0^{+\infty}\lambda e^{-\lambda t}\,dt\\
&=\left[-e^{-\lambda t}\right]_0^{+\infty}\\
&=0-(-1)=1
\end{aligned}
\]

Vậy đây là một mật độ xác suất hợp lệ.

## 3. Hàm phân phối tích lũy và xác suất sống sót

Hàm phân phối tích lũy (CDF) là:

\[
F_T(t)=P(T\le t)
\]

Với \(t<0\), thời gian chờ không thể âm nên \(F_T(t)=0\). Với \(t\ge0\):

\[
\begin{aligned}
F_T(t)
&=\int_0^t\lambda e^{-\lambda u}\,du\\
&=\left[-e^{-\lambda u}\right]_0^t\\
&=1-e^{-\lambda t}
\end{aligned}
\]

Do đó:

\[
\boxed{
F_T(t)=
\begin{cases}
0,&t<0\\
1-e^{-\lambda t},&t\ge0
\end{cases}}
\]

**Hàm sống sót** (survival function) cho biết xác suất thời gian chờ vượt quá \(t\):

\[
S_T(t)=P(T>t)
\]

Với \(t\ge0\):

\[
\boxed{S_T(t)=1-F_T(t)=e^{-\lambda t}}
\]

CDF tăng từ 0 đến 1, còn hàm sống sót giảm từ 1 về 0.

### Xác suất trong một khoảng

Với \(0\le a<b\):

\[
\begin{aligned}
P(a<T\le b)
&=F_T(b)-F_T(a)\\
&=(1-e^{-\lambda b})-(1-e^{-\lambda a})\\
&=\boxed{e^{-\lambda a}-e^{-\lambda b}}
\end{aligned}
\]

Vì phân phối mũ có mật độ nên xác suất tại một thời điểm chính xác bằng 0. Do đó, việc dùng dấu \(<\) hay \(\le\) ở hai đầu mút không làm thay đổi xác suất khoảng.

## 4. Ý nghĩa của tham số tốc độ \(\lambda\)

Tham số \(\lambda\) điều khiển mức độ chờ:

- \(\lambda\) lớn: sự kiện có tốc độ xuất hiện cao hơn, thời gian chờ thường ngắn hơn.
- \(\lambda\) nhỏ: sự kiện xuất hiện chậm hơn, thời gian chờ thường dài hơn.

Không nên nhầm tốc độ \(\lambda\) với thời gian chờ trung bình \(1/\lambda\).

| Đại lượng | Công thức | Đơn vị nếu \(T\) đo bằng giây |
|---|---|---|
| Tốc độ | \(\lambda\) | giây\(^{-1}\) |
| Thời gian chờ trung bình | \(1/\lambda\) | giây |
| Phương sai thời gian chờ | \(1/\lambda^2\) | giây\(^2\) |
| Độ lệch chuẩn | \(1/\lambda\) | giây |

Ví dụ, nếu tốc độ đến trung bình là 4 yêu cầu mỗi giây, ta dùng \(\lambda=4\ \text{s}^{-1}\). Thời gian chờ trung bình giữa hai yêu cầu là:

\[
E[T]=\frac14\text{ giây}=250\text{ ms}
\]

Tốc độ trung bình không có nghĩa mọi khoảng chờ đều bằng 250 ms. Mỗi khoảng chờ vẫn là một giá trị ngẫu nhiên.

## 5. Ví dụ tính xác suất thời gian chờ

Giả sử thời gian giữa các yêu cầu đến một dịch vụ có phân phối mũ với tốc độ:

\[
\lambda=3\text{ yêu cầu/giờ}
\]

### Xác suất phải chờ hơn 30 phút

Đổi 30 phút thành \(0.5\) giờ. Dùng hàm sống sót:

\[
\begin{aligned}
P(T>0.5)
&=e^{-3\cdot0.5}\\
&=e^{-1.5}\\
&\approx\boxed{0.2231}
\end{aligned}
\]

Xác suất phải chờ hơn nửa giờ khoảng 22.31%.

### Xác suất sự kiện xảy ra trong 10 đến 30 phút

Đổi sang giờ: 10 phút là \(1/6\) giờ, 30 phút là \(1/2\) giờ.

\[
\begin{aligned}
P(1/6<T\le1/2)
&=e^{-3(1/6)}-e^{-3(1/2)}\\
&=e^{-0.5}-e^{-1.5}\\
&\approx0.6065-0.2231\\
&=\boxed{0.3834}
\end{aligned}
\]

Vậy xác suất sự kiện xảy ra trong khoảng đó khoảng 38.34%.

### Xác suất sự kiện xảy ra trong 10 phút đầu

\[
\begin{aligned}
P(T\le1/6)
&=1-e^{-3(1/6)}\\
&=1-e^{-0.5}\\
&\approx\boxed{0.3935}
\end{aligned}
\]

Ba phép tính đều dùng cùng một tham số tốc độ và cùng một đơn vị thời gian.

## 6. Tính chất không nhớ

Điểm đặc biệt của phân phối mũ là **tính không nhớ** (memoryless property):

\[
\boxed{P(T>s+t\mid T>s)=P(T>t)}
\]

với \(s,t\ge0\).

Vế trái là xác suất phải chờ thêm hơn \(t\) đơn vị thời gian, biết rằng ta đã chờ \(s\) đơn vị mà sự kiện vẫn chưa xảy ra. Vế phải chính là xác suất phải chờ hơn \(t\) đơn vị tính từ lúc bắt đầu.

### Chứng minh

Theo định nghĩa xác suất có điều kiện:

\[
P(T>s+t\mid T>s)
=\frac{P(T>s+t\ \cap\ T>s)}{P(T>s)}
\]

Vì \(s,t\ge0\), biến cố \(T>s+t\) kéo theo \(T>s\). Do đó:

\[
P(T>s+t\mid T>s)
=\frac{P(T>s+t)}{P(T>s)}
\]

Thay hàm sống sót \(S_T(u)=e^{-\lambda u}\):

\[
\begin{aligned}
P(T>s+t\mid T>s)
&=\frac{e^{-\lambda(s+t)}}{e^{-\lambda s}}\\
&=e^{-\lambda t}\\
&=P(T>t)
\end{aligned}
\]

Tính chất được chứng minh.

### Diễn giải bằng một ví dụ

Một máy chủ nhận yêu cầu theo mô hình thời gian giữa hai lần đến có phân phối mũ với tốc độ 3 yêu cầu/giờ. Ta đã chờ 20 phút mà chưa có yêu cầu mới. Xác suất phải chờ thêm hơn 10 phút vẫn là:

\[
P(T_{\text{còn lại}}>1/6)
=e^{-3(1/6)}=e^{-0.5}\approx0.6065
\]

Không cần cộng 20 phút đã chờ vào thời gian dự báo. Theo mô hình mũ, thời gian đã chờ không làm thay đổi phân phối của phần thời gian còn lại.

Điều này không nói rằng sự kiện chắc chắn sắp xảy ra, cũng không nói thời gian chờ còn lại bằng thời gian chờ trung bình. Nó chỉ khẳng định phân phối có điều kiện của thời gian chờ còn lại giống phân phối ban đầu.

## 7. Phân phối mũ là phân phối liên tục không nhớ

Tính không nhớ là một tính chất rất đặc biệt. Nếu \(T\) là biến ngẫu nhiên không âm, có phân phối liên tục và hàm sống sót dương trên miền đang xét, điều kiện không nhớ tương đương:

\[
S(s+t)=S(s)S(t)
\]

Với hàm sống sót liên tục, nghiệm không suy biến của phương trình hàm này có dạng:

\[
S(t)=e^{-\lambda t}
\]

với \(\lambda>0\). Đó chính là hàm sống sót của phân phối mũ.

Vì vậy, trong lớp phân phối liên tục không suy biến trên thời gian không âm, phân phối mũ là mô hình không nhớ duy nhất.

Các phân phối thời gian khác, chẳng hạn phân phối đều, phân phối chuẩn cắt cụt hoặc Weibull với tham số hình dạng khác 1, nói chung không có tính không nhớ.

## 8. Hàm nguy cơ và tốc độ sự kiện tức thời

Trong phân tích sống sót và độ tin cậy, **hàm nguy cơ** (hazard rate) mô tả tốc độ xảy ra sự kiện trong một khoảng rất ngắn, với điều kiện sự kiện chưa xảy ra trước đó.

Với biến ngẫu nhiên có mật độ:

\[
h(t)=\lim_{\Delta t\to0^+}
\frac{P(t\le T<t+\Delta t\mid T\ge t)}{\Delta t}
\]

Khi các hàm đủ trơn, ta có:

\[
\boxed{h(t)=\frac{f_T(t)}{S_T(t)}}
\]

Đối với phân phối mũ:

\[
h(t)=\frac{\lambda e^{-\lambda t}}{e^{-\lambda t}}
=\boxed{\lambda}
\]

Hàm nguy cơ là hằng số, không phụ thuộc thời gian đã tồn tại hoặc đã chờ.

### Ý nghĩa trong độ tin cậy

Nếu \(T\) là thời gian đến khi một linh kiện hỏng, mô hình mũ giả định tốc độ hỏng tức thời luôn bằng \(\lambda\), miễn là linh kiện vẫn đang hoạt động.

Hàm sống sót:

\[
R(t)=P(T>t)=e^{-\lambda t}
\]

được diễn giải là xác suất linh kiện vẫn hoạt động sau thời gian \(t\).

Mô hình này phù hợp khi giả định nguy cơ hỏng gần như không đổi. Nó không mô tả tốt mọi giai đoạn của vòng đời linh kiện: lỗi sớm do khuyết tật sản xuất hoặc hao mòn tăng theo tuổi có thể làm nguy cơ thay đổi theo thời gian.

## 9. Kỳ vọng, phương sai và độ lệch chuẩn

Với \(T\sim\operatorname{Exp}(\lambda)\), kỳ vọng là:

\[
\begin{aligned}
E[T]
&=\int_0^\infty t\lambda e^{-\lambda t}\,dt\\
&=\boxed{\frac1\lambda}
\end{aligned}
\]

Có thể tính bằng tích phân từng phần. Chọn \(u=t\), \(dv=\lambda e^{-\lambda t}dt\), khi đó \(du=dt\), \(v=-e^{-\lambda t}\). Biên ở vô cực bằng 0 và phần còn lại là:

\[
\int_0^\infty e^{-\lambda t}\,dt=\frac1\lambda
\]

Moment bậc hai:

\[
E[T^2]=\int_0^\infty t^2\lambda e^{-\lambda t}\,dt
=\frac{2}{\lambda^2}
\]

Do đó phương sai:

\[
\begin{aligned}
\operatorname{Var}(T)
&=E[T^2]-(E[T])^2\\
&=\frac2{\lambda^2}-\frac1{\lambda^2}\\
&=\boxed{\frac1{\lambda^2}}
\end{aligned}
\]

Độ lệch chuẩn:

\[
\boxed{\sigma_T=\frac1\lambda}
\]

Với phân phối mũ, độ lệch chuẩn bằng kỳ vọng. Điều đó phản ánh mức biến động tương đối khá lớn của thời gian chờ.

### Ví dụ

Nếu \(\lambda=0.2\) sự kiện/phút:

\[
E[T]=5\text{ phút}
\]

\[
\operatorname{Var}(T)=25\text{ phút}^2,\qquad
\sigma_T=5\text{ phút}
\]

Thời gian chờ trung bình 5 phút không có nghĩa phần lớn thời gian chờ tập trung sát 5 phút; phân phối có đuôi phải dài.

## 10. Trung vị và phân vị thời gian chờ

Phân vị mức \(p\) là thời điểm \(t_p\) sao cho:

\[
F_T(t_p)=p
\]

Với phân phối mũ:

\[
1-e^{-\lambda t_p}=p
\]

Suy ra:

\[
e^{-\lambda t_p}=1-p
\]

Lấy logarit:

\[
\boxed{t_p=-\frac{\ln(1-p)}{\lambda}}
\]

### Trung vị

Trung vị tương ứng với \(p=0.5\):

\[
\boxed{t_{0.5}=\frac{\ln2}{\lambda}}
\]

Trung vị nhỏ hơn kỳ vọng vì \(\ln2\approx0.693<1\).

### Phân vị 90%

Với \(p=0.9\):

\[
t_{0.9}=-\frac{\ln0.1}{\lambda}
=\frac{\ln10}{\lambda}
\]

Phân vị 90% là ngưỡng mà 90% thời gian chờ không vượt quá ngưỡng đó.

Trong giám sát hệ thống, phân vị thường bổ sung thông tin quan trọng cho giá trị trung bình. Nếu cần giới hạn thời gian chờ của phần lớn yêu cầu, ta nên xem phân vị phù hợp thay vì chỉ nhìn \(E[T]\).

## 11. Liên hệ với quá trình Poisson

Phân phối mũ gắn chặt với **quá trình Poisson đồng nhất** có tốc độ \(\lambda\). Gọi \(N(t)\) là số sự kiện xảy ra trong khoảng thời gian dài \(t\), tính từ mốc bắt đầu.

Trong quá trình Poisson đồng nhất:

\[
N(t)\sim\operatorname{Poisson}(\lambda t)
\]

Do đó:

\[
P(N(t)=k)=e^{-\lambda t}\frac{(\lambda t)^k}{k!}
\]

Thời gian \(T_1\) chờ đến sự kiện đầu tiên lớn hơn \(t\) khi và chỉ khi chưa có sự kiện nào xảy ra trong khoảng thời gian đó:

\[
\begin{aligned}
P(T_1>t)
&=P(N(t)=0)\\
&=e^{-\lambda t}\frac{(\lambda t)^0}{0!}\\
&=\boxed{e^{-\lambda t}}
\end{aligned}
\]

Đây chính là hàm sống sót của phân phối mũ. Vì vậy:

\[
T_1\sim\operatorname{Exp}(\lambda)
\]

### Khoảng thời gian giữa các sự kiện

Trong quá trình Poisson đồng nhất, các khoảng thời gian giữa hai sự kiện liên tiếp là các biến ngẫu nhiên độc lập và cùng phân phối mũ với tốc độ \(\lambda\):

\[
T_1,T_2,\ldots\overset{\text{iid}}{\sim}
\operatorname{Exp}(\lambda)
\]

Tính độc lập và cùng phân phối này dựa trên các giả thiết của quá trình Poisson: tốc độ không đổi và số sự kiện trong các khoảng thời gian rời nhau độc lập.

### Phân biệt tốc độ và số sự kiện

- \(\lambda\) là tốc độ trung bình trên một đơn vị thời gian.
- \(N(t)\) là số sự kiện trong khoảng thời gian \(t\).
- \(T_1\) là thời gian chờ đến sự kiện đầu tiên.

Các đại lượng liên hệ qua:

\[
E[N(t)]=\lambda t,\qquad E[T_1]=\frac1\lambda
\]

Không được nhầm \(N(t)\), là biến ngẫu nhiên rời rạc, với \(T_1\), là biến ngẫu nhiên liên tục.

## 12. Thời gian chờ đến sự kiện thứ \(k\): phân phối Erlang

Gọi \(T_1,\ldots,T_k\) là các khoảng thời gian độc lập giữa những sự kiện liên tiếp trong quá trình Poisson đồng nhất, cùng có phân phối \(\operatorname{Exp}(\lambda)\). Thời gian từ lúc bắt đầu đến sự kiện thứ \(k\) là:

\[
S_k=T_1+\cdots+T_k
\]

Tổng của \(k\) biến mũ độc lập cùng tốc độ có phân phối **Erlang** (một trường hợp của phân phối Gamma), với mật độ:

\[
\boxed{
f_{S_k}(t)=
\begin{cases}
\dfrac{\lambda^k t^{k-1}e^{-\lambda t}}{(k-1)!},
&t\ge0\\
0,&t<0
\end{cases}}
\]

CDF bằng 0 khi \(t<0\). Với \(t\ge0\):

\[
\boxed{
F_{S_k}(t)=
1-e^{-\lambda t}\left(\sum_{j=0}^{k-1}\frac{(\lambda t)^j}{j!}\right),
\quad t\ge0
}
\]

Kỳ vọng và phương sai:

\[
E[S_k]=\frac{k}{\lambda},\qquad
\operatorname{Var}(S_k)=\frac{k}{\lambda^2}
\]

Ví dụ, nếu yêu cầu đến theo quá trình Poisson với tốc độ 2 yêu cầu/phút, thời gian chờ đến yêu cầu thứ ba có kỳ vọng:

\[
E[S_3]=\frac32\text{ phút}
\]

Thời gian chờ đến sự kiện đầu tiên có phân phối mũ; thời gian chờ đến sự kiện thứ \(k\) có phân phối Erlang khi \(k>1\).

## 13. Nhiều sự kiện cạnh tranh: đồng hồ mũ

Giả sử có \(m\) loại sự kiện độc lập. Thời gian chờ đến sự kiện loại \(i\) là:

\[
T_i\sim\operatorname{Exp}(\lambda_i)
\]

và các \(T_i\) độc lập. Ta quan tâm thời gian đến sự kiện đầu tiên trong tất cả các loại:

\[
T_{\min}=\min(T_1,\ldots,T_m)
\]

### Phân phối của thời gian nhỏ nhất

Với \(t\ge0\):

\[
\begin{aligned}
P(T_{\min}>t)
&=P(T_1>t,\ldots,T_m>t)\\
&=\prod_{i=1}^{m}P(T_i>t)\\
&=\prod_{i=1}^{m}e^{-\lambda_i t}\\
&=e^{-t\sum_{i=1}^{m}\lambda_i}
\end{aligned}
\]

Vì vậy:

\[
\boxed{
T_{\min}\sim
\operatorname{Exp}\left(\sum_{i=1}^{m}\lambda_i\right)
}
\]

Các tốc độ độc lập cộng lại.

### Xác suất loại sự kiện nào xảy ra trước

Với hai đồng hồ độc lập:

\[
T_1\sim\operatorname{Exp}(\lambda_1),\quad
T_2\sim\operatorname{Exp}(\lambda_2)
\]

ta có:

\[
P(T_1<T_2)=\frac{\lambda_1}{\lambda_1+\lambda_2}
\]

Tổng quát:

\[
\boxed{
P(T_i=\min_jT_j)=
\frac{\lambda_i}{\sum_{j=1}^{m}\lambda_j}
}
\]

vì các biến có mật độ nên xác suất hai đồng hồ hòa đúng cùng thời điểm bằng 0.

### Ví dụ

Một máy chủ có hai loại sự kiện độc lập:

- Yêu cầu mới đến với tốc độ 4 lần/giây.
- Một tín hiệu kiểm tra đến với tốc độ 1 lần/giây.

Thời gian đến sự kiện bất kỳ tiếp theo có tốc độ tổng:

\[
\lambda_{\text{tổng}}=4+1=5\text{ lần/giây}
\]

Xác suất sự kiện tiếp theo là yêu cầu mới:

\[
P(\text{yêu cầu đến trước})=\frac45=0.8
\]

Xác suất tín hiệu kiểm tra đến trước là \(1/5=0.2\).

Kết quả này dựa trên giả thiết hai đồng hồ độc lập và có tốc độ không đổi.

## 14. Ứng dụng trong hàng đợi và hệ thống máy tính

### Thời gian giữa các yêu cầu đến

Nếu yêu cầu đến theo quá trình Poisson đồng nhất với tốc độ \(\lambda\), khoảng thời gian giữa hai yêu cầu liên tiếp có phân phối mũ. Mô hình này thường được dùng làm giả thiết đầu vào trong lý thuyết hàng đợi.

### Thời gian phục vụ

Một mô hình hàng đợi có thể giả sử thời gian phục vụ của mỗi yêu cầu độc lập và có phân phối mũ với tốc độ \(\mu\). Khi kết hợp với luồng đến Poisson, mô hình thường được gọi là M/M/1 nếu có một máy phục vụ và các giả thiết hàng đợi tương ứng được thỏa.

Không phải mọi hệ thống thực đều có thời gian đến hoặc thời gian phục vụ theo phân phối mũ. Đây là mô hình để phân tích; cần kiểm tra dữ liệu và giả thiết trước khi sử dụng kết quả.

### Thời gian đến khi hỏng

Nếu nguy cơ hỏng của một linh kiện không đổi theo tuổi, thời gian đến khi hỏng có thể được mô hình hóa bằng phân phối mũ. Xác suất còn hoạt động sau thời gian \(t\) là:

\[
R(t)=e^{-\lambda t}
\]

Mô hình này đơn giản và có tính không nhớ. Nếu nguy cơ tăng do hao mòn hoặc giảm sau giai đoạn lỗi sớm, cần dùng mô hình khác có hazard thay đổi theo thời gian.

### Mô phỏng sự kiện

Để mô phỏng khoảng thời gian giữa các sự kiện có phân phối mũ, nếu \(U\sim U(0,1)\), có thể dùng biến đổi nghịch đảo:

\[
\boxed{T=-\frac{\ln U}{\lambda}}
\]

Biến thu được có phân phối \(\operatorname{Exp}(\lambda)\). Trong cài đặt, cần tránh \(U=0\) để không lấy logarit của 0; bộ sinh số giả ngẫu nhiên thường được xử lý để tạo giá trị nằm trong khoảng mở thích hợp.

## 15. Kiểm tra một mô hình thời gian chờ

Trước khi chọn phân phối mũ, cần xem xét:

1. **Đại lượng có không âm không?** Thời gian chờ phải từ 0 trở lên.
2. **Tốc độ có ổn định không?** Nếu tốc độ sự kiện thay đổi theo thời gian, mô hình mũ đồng nhất có thể không phù hợp.
3. **Các khoảng đến có độc lập không?** Quá trình Poisson đồng nhất giả định các số đếm trên những khoảng rời nhau độc lập.
4. **Hazard có gần hằng số không?** Đây là dấu hiệu quan trọng của mô hình mũ trong phân tích thời gian đến sự kiện.
5. **Có tính không nhớ hợp lý không?** Nếu thời gian đã chờ làm thay đổi khả năng sự kiện sắp xảy ra, mô hình mũ có thể không phù hợp.
6. **Đơn vị của \(\lambda\) có nhất quán không?** Không trộn tốc độ theo giây với thời gian theo phút khi tính \(\lambda t\).
7. **Có nhiều cơ chế sự kiện không?** Nếu có nhiều đồng hồ độc lập, cần xem xét mô hình cạnh tranh và tốc độ tổng.

Có thể ước lượng \(\lambda\) từ dữ liệu thời gian chờ độc lập bằng nghịch đảo trung bình mẫu:

\[
\widehat{\lambda}=\frac{1}{\overline{T}}
\]

Đây là ước lượng hợp lý cực đại cho mẫu độc lập từ phân phối mũ. Tuy nhiên, việc ước lượng tham số không chứng minh dữ liệu thực sự tuân theo phân phối mũ; cần đánh giá độ phù hợp mô hình riêng.

## 16. Phân biệt phân phối mũ với các phân phối thời gian khác

| Phân phối | Đặc điểm | Ví dụ mô hình |
|---|---|---|
| Mũ \(\operatorname{Exp}(\lambda)\) | Hazard không đổi, không nhớ | Khoảng giữa sự kiện của Poisson đồng nhất |
| Weibull | Hazard có thể tăng hoặc giảm theo thời gian | Tuổi thọ có hao mòn hoặc nguy cơ thay đổi |
| Gamma/Erlang | Tổng nhiều thời gian chờ mũ độc lập | Thời gian đến sự kiện thứ \(k\) |
| Log-normal | Logarit thời gian có phân phối chuẩn | Thời gian bị chi phối bởi nhiều yếu tố nhân |
| Đều liên tục | Mọi khoảng con cùng độ dài có xác suất bằng nhau | Thời điểm ngẫu nhiên trong một cửa sổ cố định |

Không nên chọn phân phối mũ chỉ vì đại lượng là thời gian. Cần có lý do về cơ chế sinh sự kiện hoặc bằng chứng thực nghiệm hỗ trợ giả thiết tốc độ không đổi.

## 17. Những lỗi thường gặp

- **Nhầm tốc độ \(\lambda\) với thời gian trung bình:** kỳ vọng là \(1/\lambda\), không phải \(\lambda\).
- **Sai đơn vị:** trong \(e^{-\lambda t}\), tích \(\lambda t\) phải không có đơn vị.
- **Dùng mật độ thay cho xác suất:** \(f_T(t)\) không phải \(P(T=t)\); xác suất khoảng phải lấy tích phân.
- **Nhầm CDF với hàm sống sót:** \(F_T(t)=1-e^{-\lambda t}\), còn \(P(T>t)=e^{-\lambda t}\).
- **Quên miền \(t\ge0\):** thời gian chờ âm có xác suất 0.
- **Hiểu sai tính không nhớ:** thời gian đã chờ không làm thay đổi phân phối phần chờ còn lại, nhưng không bảo đảm sự kiện sắp xảy ra ngay.
- **Áp dụng cho tốc độ thay đổi:** phân phối mũ có hazard hằng; tốc độ thay đổi theo thời gian thường cần mô hình khác.
- **Cho rằng mọi thời gian giữa các sự kiện đều độc lập mũ:** điều này đúng trong quá trình Poisson đồng nhất, không đúng cho mọi quá trình sự kiện.
- **Cộng tốc độ của các sự kiện phụ thuộc:** công thức tốc độ tổng trong phần đồng hồ cạnh tranh yêu cầu các thời gian chờ độc lập.
- **Dùng phân phối mũ cho thời gian đến sự kiện thứ \(k>1\):** tổng \(k\) khoảng chờ mũ có phân phối Erlang, không còn là phân phối mũ đơn lẻ.

## 18. Quy trình giải bài toán phân phối mũ

Khi gặp bài toán thời gian chờ:

1. Xác định biến ngẫu nhiên \(T\) và đơn vị thời gian.
2. Kiểm tra giả thiết mô hình có phù hợp với phân phối mũ hay không.
3. Xác định tốc độ \(\lambda\) theo đúng đơn vị.
4. Chọn công thức: mật độ, CDF, hàm sống sót hoặc xác suất khoảng.
5. Với điều kiện đã chờ \(s\) mà chưa xảy ra, dùng tính không nhớ để tính thời gian chờ thêm.
6. Nếu cần trung bình, phương sai hoặc phân vị, dùng các công thức tương ứng.
7. Nếu chờ đến sự kiện thứ \(k\), dùng phân phối Erlang.
8. Nếu có nhiều đồng hồ độc lập, dùng tốc độ tổng và xác suất đồng hồ nào xảy ra trước.
9. Kiểm tra xác suất nằm trong \([0,1]\), thời gian không âm và đơn vị nhất quán.

## 19. Tự kiểm tra

**Bài 1.** Nếu \(T\sim\operatorname{Exp}(2)\), kỳ vọng thời gian chờ là bao nhiêu?

\[
E[T]=\frac12
\]

Nếu \(\lambda\) có đơn vị lần/phút thì kỳ vọng là \(0.5\) phút.

**Bài 2.** Với \(\lambda=0.5\) sự kiện/giây, xác suất chờ hơn 4 giây là bao nhiêu?

\[
P(T>4)=e^{-0.5\cdot4}=e^{-2}\approx0.1353
\]

**Bài 3.** Nếu đã chờ 5 phút mà sự kiện chưa xảy ra, xác suất phải chờ thêm hơn 2 phút có thay đổi không?

Không. Theo tính không nhớ:

\[
P(T>5+2\mid T>5)=P(T>2)=e^{-2\lambda}
\]

**Bài 4.** Một quá trình Poisson có tốc độ 6 sự kiện/giờ. Thời gian chờ trung bình giữa hai sự kiện là bao nhiêu?

\[
E[T]=\frac16\text{ giờ}=10\text{ phút}
\]

**Bài 5.** Hai đồng hồ độc lập có tốc độ lần lượt là 2 và 3 lần/phút. Tốc độ của thời gian đến sự kiện đầu tiên là bao nhiêu?

\[
\lambda_{\min}=2+3=5\text{ lần/phút}
\]

Xác suất đồng hồ thứ nhất xảy ra trước:

\[
P(T_1<T_2)=\frac25=0.4
\]

**Bài 6.** Thời gian đến sự kiện thứ tư trong một quá trình Poisson đồng nhất có phân phối gì?

Đó là tổng của bốn khoảng chờ mũ độc lập cùng tốc độ, nên có phân phối Erlang với dạng \(k=4\) và tốc độ \(\lambda\).

**Bài 7.** Một linh kiện có thời gian đến khi hỏng phân phối mũ với \(\lambda=0.01\) lần/giờ. Xác suất nó vẫn hoạt động sau 100 giờ là bao nhiêu?

\[
R(100)=P(T>100)=e^{-0.01\cdot100}=e^{-1}\approx0.3679
\]

Phân phối mũ mô tả thời gian chờ bằng một tốc độ không đổi và có tính không nhớ. Hàm mật độ, CDF và hàm sống sót cho phép tính xác suất trước, sau hoặc trong một khoảng thời gian; kỳ vọng và phân vị tóm tắt mức chờ điển hình. Khi gắn với quá trình Poisson, phân phối mũ mô tả khoảng giữa các sự kiện, còn tổng nhiều khoảng chờ tạo thành phân phối Erlang. Chọn mô hình đúng đòi hỏi kiểm tra tốc độ, tính độc lập, đơn vị và cơ chế thực tế tạo ra sự kiện.
