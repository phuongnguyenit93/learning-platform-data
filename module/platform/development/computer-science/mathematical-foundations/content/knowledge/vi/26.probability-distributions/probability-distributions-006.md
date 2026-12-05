# Phân phối Poisson và mô hình đếm sự kiện

Nhiều bài toán trong khoa học máy tính và đời sống cần dự đoán **số lần một sự kiện xảy ra trong một khoảng quan sát cố định**: số yêu cầu đến máy chủ trong một giây, số lỗi xuất hiện trong một lô sản phẩm, số cuộc gọi đến tổng đài trong mười phút hoặc số gói tin bị mất trong một khoảng thời gian. Khi các sự kiện xuất hiện ngẫu nhiên, tương đối độc lập và có tốc độ trung bình ổn định, phân phối Poisson là một mô hình xác suất hữu ích.

Phân phối Poisson mô tả một biến ngẫu nhiên nhận giá trị nguyên không âm. Tham số \(\lambda\) cho biết số sự kiện trung bình trong khoảng đang xét. Từ một tham số này, ta có thể tính xác suất không có sự kiện, có đúng k sự kiện hoặc có ít nhất một số sự kiện nhất định.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, phân phối Poisson kết nối biến ngẫu nhiên rời rạc, kỳ vọng, phương sai, mô hình hóa và phân tích dữ liệu. Trọng tâm của bài là hiểu rõ ý nghĩa của \(\lambda\), điều kiện dùng mô hình và cách diễn giải kết quả trong bài toán đếm.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa phân phối Poisson và hàm khối xác suất của nó.
- Giải thích tham số \(\lambda\) là số sự kiện kỳ vọng trong khoảng quan sát.
- Chuyển tốc độ sự kiện thành tham số Poisson theo độ dài khoảng.
- Tính xác suất có đúng k, không có, ít nhất hoặc nhiều nhất một số sự kiện.
- Nhận biết mối liên hệ giữa phân phối Poisson và phân phối nhị thức trong giới hạn sự kiện hiếm.
- Sử dụng kỳ vọng, phương sai và tính chất cộng của các biến Poisson độc lập.
- Phân biệt phân phối Poisson với quá trình Poisson.
- Đánh giá các giả định và giới hạn khi áp dụng mô hình đếm sự kiện.

## 1. Bài toán đếm sự kiện

Một **biến đếm** là biến ngẫu nhiên biểu diễn số lần một sự kiện xảy ra trong một miền quan sát. Miền quan sát có thể là:

- Một khoảng thời gian, chẳng hạn số yêu cầu trong một phút.
- Một vùng không gian, chẳng hạn số lỗi trên một mét dây cáp.
- Một đơn vị sản phẩm, chẳng hạn số khuyết tật trên một bảng mạch.
- Một lượng dữ liệu, chẳng hạn số gói lỗi trong một triệu gói được truyền.

Gọi X là số sự kiện trong miền quan sát. Vì X đếm số lần xuất hiện, miền giá trị của X là:

\[
X\in\{0,1,2,3,\ldots\}
\]

Ta thường cần trả lời những câu hỏi như:

- Xác suất không có yêu cầu nào đến trong một giây là bao nhiêu?
- Xác suất có đúng ba lỗi trong một lô là bao nhiêu?
- Xác suất máy chủ nhận ít nhất năm yêu cầu trong một khoảng thời gian là bao nhiêu?
- Số sự kiện trung bình có thay đổi thế nào khi tăng gấp đôi thời gian quan sát?

Phân phối Poisson cung cấp một mô hình đơn giản cho loại biến đếm này.

### 1.1. Ví dụ về số đếm

Giả sử một API nhận trung bình 12 yêu cầu mỗi giây. Trong một giây cụ thể, số yêu cầu có thể là 8, 10, 12, 15 hoặc một số nguyên không âm khác. Giá trị trung bình 12 không có nghĩa giây nào cũng có đúng 12 yêu cầu.

Nếu tốc độ đến ổn định và các yêu cầu xuất hiện độc lập theo giả định của mô hình, ta có thể dùng phân phối Poisson với tham số \(\lambda=12\) để mô tả số yêu cầu trong một giây.

Nếu quan sát trong nửa giây, tham số tương ứng là 6; nếu quan sát trong hai giây, tham số là 24. Tham số phải gắn với khoảng quan sát cụ thể.

## 2. Định nghĩa phân phối Poisson

Biến ngẫu nhiên rời rạc X có **phân phối Poisson** với tham số \(\lambda\) nếu:

\[
\boxed{
P(X=k)=\frac{e^{-\lambda}\lambda^k}{k!},
\quad k=0,1,2,\ldots
}
\]

Ta viết:

\[
X\sim\operatorname{Poisson}(\lambda)
\]

Trong đó:

- \(\lambda\geq0\) là tham số của phân phối.
- \(e\) là cơ số của logarit tự nhiên, xấp xỉ 2,71828.
- \(k!\) là giai thừa của k, với \(0!=1\).
- k là số sự kiện cần tính xác suất.

Khi \(\lambda=0\), X bằng 0 với xác suất 1. Trong các mô hình đếm thông thường, ta thường xét \(\lambda>0\).

### 2.1. Hàm khối xác suất

Hàm:

\[
f(k)=P(X=k)=\frac{e^{-\lambda}\lambda^k}{k!}
\]

được gọi là hàm khối xác suất (probability mass function, PMF).

Với mỗi k, f(k) cho biết xác suất có đúng k sự kiện trong khoảng quan sát.

### 2.2. Kiểm tra tổng xác suất

Một phân phối xác suất hợp lệ phải có tổng xác suất bằng 1. Với Poisson:

\[
\begin{aligned}
\sum_{k=0}^{\infty}P(X=k)
&=\sum_{k=0}^{\infty}
\frac{e^{-\lambda}\lambda^k}{k!}\\
&=e^{-\lambda}
\sum_{k=0}^{\infty}\frac{\lambda^k}{k!}\\
&=e^{-\lambda}e^\lambda\\
&=1
\end{aligned}
\]

Ta dùng khai triển chuỗi mũ:

\[
e^\lambda=\sum_{k=0}^{\infty}\frac{\lambda^k}{k!}
\]

Vì tổng xác suất bằng 1 và mọi số hạng không âm, công thức PMF xác định một phân phối hợp lệ.

### 2.3. Vai trò của tham số lambda

\(\lambda\) là số sự kiện kỳ vọng trong đúng miền quan sát đang xét. Nó không phải xác suất của một sự kiện và cũng không nhất thiết là số nguyên.

Ví dụ:

- \(\lambda=0,5\): trung bình nửa sự kiện trong một khoảng quan sát.
- \(\lambda=3\): trung bình ba sự kiện trong khoảng đó.
- \(\lambda=20\): trung bình hai mươi sự kiện trong khoảng đó.

X vẫn chỉ nhận các giá trị nguyên không âm, dù \(\lambda\) có thể là số thập phân.

## 3. Tính xác suất từ công thức Poisson

### 3.1. Xác suất có đúng k sự kiện

Cho \(X\sim\operatorname{Poisson}(\lambda)\). Xác suất có đúng k sự kiện được tính trực tiếp:

\[
P(X=k)=\frac{e^{-\lambda}\lambda^k}{k!}
\]

**Ví dụ:** Một hệ thống ghi nhận trung bình 3 cảnh báo trong mỗi giờ. Giả sử số cảnh báo theo mô hình Poisson. Xác suất có đúng 2 cảnh báo trong một giờ là:

\[
\begin{aligned}
P(X=2)
&=\frac{e^{-3}3^2}{2!}\\
&=\frac{9e^{-3}}{2}\\
&\approx0,2240
\end{aligned}
\]

Vậy xác suất có đúng hai cảnh báo xấp xỉ 22,40%.

### 3.2. Xác suất không có sự kiện

Đặt k = 0:

\[
\boxed{P(X=0)=e^{-\lambda}}
\]

Với \(\lambda=3\):

\[
P(X=0)=e^{-3}\approx0,0498
\]

Tức xác suất không có cảnh báo trong một giờ xấp xỉ 4,98%.

### 3.3. Xác suất có ít nhất một sự kiện

Sự kiện “có ít nhất một” là phần bù của “không có sự kiện”:

\[
\boxed{P(X\geq1)=1-e^{-\lambda}}
\]

Với \(\lambda=3\):

\[
P(X\geq1)=1-e^{-3}\approx0,9502
\]

Vậy xác suất có ít nhất một cảnh báo xấp xỉ 95,02%.

### 3.4. Xác suất có nhiều nhất k sự kiện

Với k là số nguyên không âm:

\[
\boxed{
P(X\leq k)=
\sum_{i=0}^{k}\frac{e^{-\lambda}\lambda^i}{i!}
}
\]

Đây là hàm phân phối tích lũy (cumulative distribution function, CDF) tại k.

Ví dụ, với \(\lambda=3\), xác suất có nhiều nhất hai cảnh báo là:

\[
\begin{aligned}
P(X\leq2)
&=P(X=0)+P(X=1)+P(X=2)\\
&=e^{-3}\left(1+3+\frac{3^2}{2}\right)\\
&\approx0,4232
\end{aligned}
\]

### 3.5. Xác suất ít nhất k sự kiện

Ta dùng biến cố đối:

\[
\boxed{P(X\geq k)=1-P(X\leq k-1)}
\]

Với k từ 1 trở lên:

\[
P(X\geq k)
=1-\sum_{i=0}^{k-1}
\frac{e^{-\lambda}\lambda^i}{i!}
\]

Ví dụ, với \(\lambda=3\), xác suất có ít nhất hai cảnh báo là:

\[
\begin{aligned}
P(X\geq2)
&=1-P(X=0)-P(X=1)\\
&=1-e^{-3}(1+3)\\
&\approx0,8009
\end{aligned}
\]

### 3.6. Xác suất nằm trong một khoảng

Với hai số nguyên \(a,b\) thỏa \(0\leq a\leq b\):

\[
P(a\leq X\leq b)
=\sum_{k=a}^{b}
\frac{e^{-\lambda}\lambda^k}{k!}
\]

Hoặc dùng CDF:

\[
P(a\leq X\leq b)
=P(X\leq b)-P(X\leq a-1)
\]

Nếu a = 0, ta quy ước \(P(X\leq-1)=0\).

## 4. Mối liên hệ với phân phối nhị thức

Phân phối Poisson có thể được suy ra như một giới hạn của phân phối nhị thức khi có rất nhiều cơ hội xảy ra sự kiện, mỗi cơ hội có xác suất thành công rất nhỏ, nhưng số lần thành công kỳ vọng giữ ở mức hữu hạn.

Giả sử:

\[
X_n\sim\operatorname{Binomial}(n,p)
\]

và chọn:

\[
p=\frac{\lambda}{n}
\]

Khi đó số lần thành công kỳ vọng là:

\[
np=\lambda
\]

Giữ \(\lambda\) cố định và cho n tăng rất lớn, p tiến về 0. Với k cố định:

\[
\begin{aligned}
P(X_n=k)
&=\binom nk
\left(\frac{\lambda}{n}\right)^k
\left(1-\frac{\lambda}{n}\right)^{n-k}\\
&\longrightarrow
\frac{\lambda^k}{k!}e^{-\lambda}
\end{aligned}
\]

Vế phải chính là PMF của phân phối Poisson.

### 4.1. Trực giác về sự kiện hiếm

Hãy chia một khoảng thời gian thành n khoảng nhỏ. Trong mỗi khoảng nhỏ, xác suất có một sự kiện là rất nhỏ; xác suất có nhiều sự kiện trong cùng khoảng nhỏ cũng rất nhỏ.

Nếu các khoảng nhỏ gần như độc lập và tổng số sự kiện kỳ vọng trong toàn bộ khoảng quan sát là \(\lambda\), số sự kiện tổng có thể được xấp xỉ bằng Poisson(\(\lambda\)).

Ví dụ, một lỗi phần cứng có xác suất rất nhỏ trên mỗi chu kỳ hoạt động. Nếu có rất nhiều chu kỳ gần như độc lập, số lỗi trong một khoảng vận hành có thể được xấp xỉ bằng phân phối Poisson.

### 4.2. Khi nào xấp xỉ Poisson cho nhị thức hữu ích?

Xấp xỉ thường hữu ích khi:

- n lớn.
- p nhỏ.
- Tích \(np=\lambda\) ở mức hữu hạn.
- Các phép thử độc lập hoặc gần độc lập.

Không có một ngưỡng n và p áp dụng cho mọi bài toán. Cần so sánh sai số chấp nhận được, đặc biệt khi xác suất ở đuôi phân phối là mục tiêu quan trọng.

## 5. Tốc độ sự kiện và khoảng quan sát

Trong nhiều bài toán, ta biết tốc độ trung bình thay vì biết trực tiếp \(\lambda\).

Giả sử sự kiện xảy ra với tốc độ trung bình r sự kiện trên một đơn vị thời gian. Nếu quan sát trong thời gian T và tốc độ ổn định, tham số Poisson là:

\[
\boxed{\lambda=rT}
\]

Đơn vị của r và T phải tương thích. Nếu r được đo bằng sự kiện/phút thì T phải tính bằng phút.

### 5.1. Ví dụ đổi khoảng thời gian

Một dịch vụ nhận trung bình 6 yêu cầu mỗi phút. Giả sử tốc độ ổn định.

- Trong 1 phút: \(\lambda=6\).
- Trong 30 giây: \(\lambda=6\cdot0,5=3\).
- Trong 5 phút: \(\lambda=6\cdot5=30\).

Nếu X là số yêu cầu trong 30 giây thì:

\[
X\sim\operatorname{Poisson}(3)
\]

Xác suất không có yêu cầu trong 30 giây:

\[
P(X=0)=e^{-3}\approx0,0498
\]

### 5.2. Đổi đơn vị phải nhất quán

Giả sử một hệ thống nhận trung bình 120 yêu cầu mỗi giờ. Tốc độ theo phút là:

\[
r=\frac{120}{60}=2
\quad\text{yêu cầu/phút}
\]

Trong 15 phút:

\[
\lambda=2\cdot15=30
\]

Không được nhân 120 với 15 vì hai đại lượng đó đang dùng đơn vị giờ và phút khác nhau.

### 5.3. Khoảng quan sát không phải lúc nào cũng là thời gian

Công thức \(\lambda=rT\) có thể mở rộng cho lượng phơi nhiễm (exposure) khác thời gian. Ví dụ:

- Số lỗi trên mỗi triệu dòng mã.
- Số khuyết tật trên mỗi mét vật liệu.
- Số sự cố trên mỗi nghìn giờ máy chạy.

Nếu \(\rho\) là tốc độ trên một đơn vị phơi nhiễm và E là lượng phơi nhiễm, ta đặt:

\[
\lambda=\rho E
\]

Điều quan trọng là đơn vị của tốc độ phải khớp với đơn vị của lượng quan sát.

## 6. Quá trình Poisson

Phân phối Poisson mô tả số sự kiện trong một khoảng đã chọn. Một **quá trình Poisson đồng nhất** (homogeneous Poisson process) mô tả cách các sự kiện xuất hiện theo thời gian sao cho số sự kiện trong những khoảng khác nhau có các tính chất nhất định.

Gọi \(N(t)\) là số sự kiện đã xảy ra từ thời điểm 0 đến thời điểm t. Với tốc độ không đổi r:

\[
N(t)\sim\operatorname{Poisson}(rt)
\]

Do đó:

\[
P(N(t)=k)=\frac{e^{-rt}(rt)^k}{k!}
\]

### 6.1. Các giả định cốt lõi

Quá trình Poisson đồng nhất thường được mô tả bằng ba tính chất:

1. **Số gia độc lập:** số sự kiện trong các khoảng thời gian rời nhau là độc lập.
2. **Số gia dừng:** phân phối số sự kiện trong một khoảng chỉ phụ thuộc vào độ dài khoảng, không phụ thuộc vị trí bắt đầu.
3. **Sự kiện đơn trong khoảng rất nhỏ:** với \(\Delta t\) đủ nhỏ:

\[
P(N(\Delta t)=1)=r\Delta t+o(\Delta t)
\]

và:

\[
P(N(\Delta t)\geq2)=o(\Delta t)
\]

Ký hiệu \(o(\Delta t)\) biểu thị một đại lượng tiến về 0 nhanh hơn \(\Delta t\) khi \(\Delta t\) tiến về 0. Vì vậy xác suất có từ hai sự kiện trở lên là rất nhỏ so với độ dài khoảng.

Ba tính chất này thể hiện tốc độ trung bình ổn định, tính độc lập giữa các khoảng và việc các sự kiện không thường xuyên dồn thành nhiều lần trong một khoảng cực nhỏ.

### 6.2. Phân phối Poisson và quá trình Poisson

| Khái niệm | Mô tả |
|---|---|
| Phân phối Poisson | Số sự kiện trong một khoảng quan sát cố định |
| Quá trình Poisson | Cơ chế xuất hiện sự kiện qua thời gian |
| Tham số \(\lambda\) | Số sự kiện kỳ vọng trong khoảng cụ thể |
| Tốc độ r | Số sự kiện kỳ vọng trên một đơn vị thời gian |

Nếu chỉ cần đếm số sự kiện trong một khoảng và chấp nhận mô hình, PMF Poisson là đủ. Nếu cần mô tả thời điểm đến hoặc quan hệ giữa nhiều khoảng, cần xét toàn bộ quá trình Poisson.

### 6.3. Thời gian chờ giữa các sự kiện

Trong quá trình Poisson đồng nhất có tốc độ r, thời gian W chờ đến sự kiện tiếp theo có phân phối mũ:

\[
W\sim\operatorname{Exponential}(r)
\]

Hàm phân phối tích lũy là:

\[
P(W\leq t)=1-e^{-rt},\qquad t\geq0
\]

và xác suất phải chờ lâu hơn t là:

\[
P(W>t)=e^{-rt}
\]

Điều này phù hợp với xác suất không có sự kiện trong khoảng dài t của quá trình Poisson. Đây là mối liên hệ giữa mô hình đếm Poisson và mô hình thời gian chờ mũ.

Các khoảng thời gian giữa những lần đến liên tiếp cũng độc lập và có cùng phân phối mũ với tốc độ r trong quá trình Poisson đồng nhất.

## 7. Kỳ vọng và phương sai

Nếu:

\[
X\sim\operatorname{Poisson}(\lambda)
\]

thì:

\[
\boxed{\mathbb E[X]=\lambda}
\]

và:

\[
\boxed{\operatorname{Var}(X)=\lambda}
\]

Độ lệch chuẩn là:

\[
\boxed{\sigma_X=\sqrt{\lambda}}
\]

### 7.1. Ý nghĩa

Kỳ vọng \(\lambda\) là số sự kiện trung bình nếu lặp lại cùng điều kiện quan sát nhiều lần. Phương sai \(\lambda\) mô tả mức độ biến động quanh giá trị trung bình.

Ví dụ, nếu số yêu cầu mỗi phút có phân phối Poisson với \(\lambda=9\):

- Số yêu cầu trung bình mỗi phút là 9.
- Phương sai là 9 yêu cầu bình phương theo đơn vị đếm.
- Độ lệch chuẩn là 3 yêu cầu.

Kết quả không có nghĩa mọi phút đều có từ 6 đến 12 yêu cầu; độ lệch chuẩn chỉ mô tả độ phân tán, không phải giới hạn chắc chắn.

### 7.2. Hàm sinh mômen

Hàm sinh mômen của X là:

\[
M_X(t)=\mathbb E[e^{tX}]
=\exp\left(\lambda(e^t-1)\right)
\]

Lấy đạo hàm tại t = 0 cho:

\[
M_X'(0)=\lambda
\]

và:

\[
M_X''(0)=\lambda^2+\lambda
\]

Suy ra:

\[
\operatorname{Var}(X)
=M_X''(0)-\left(M_X'(0)\right)^2
=\lambda
\]

Hàm sinh mômen còn giúp suy ra các tính chất phân phối và tổng của các biến Poisson độc lập.

## 8. Các tính chất quan trọng

### 8.1. Tổng của các biến Poisson độc lập

Nếu X và Y độc lập, với:

\[
X\sim\operatorname{Poisson}(\lambda_1),
\qquad
Y\sim\operatorname{Poisson}(\lambda_2)
\]

thì:

\[
\boxed{X+Y\sim
\operatorname{Poisson}(\lambda_1+\lambda_2)}
\]

Tính chất này mở rộng cho nhiều biến độc lập:

\[
\sum_{i=1}^{n}X_i
\sim
\operatorname{Poisson}\left(
\sum_{i=1}^{n}\lambda_i
\right)
\]

**Ví dụ:** Một máy chủ nhận yêu cầu từ hai nguồn độc lập. Nguồn A trung bình 4 yêu cầu/phút, nguồn B trung bình 7 yêu cầu/phút. Tổng số yêu cầu mỗi phút có phân phối:

\[
X_A+X_B\sim\operatorname{Poisson}(4+7)
=\operatorname{Poisson}(11)
\]

Tính độc lập là điều kiện quan trọng. Hai biến có phân phối Poisson riêng lẻ nhưng phụ thuộc nhau thì tổng của chúng không nhất thiết có phân phối Poisson.

### 8.2. Chia loại sự kiện (thinning)

Giả sử tổng số sự kiện:

\[
N\sim\operatorname{Poisson}(\lambda)
\]

và mỗi sự kiện được phân loại độc lập vào nhóm A với xác suất q, vào nhóm B với xác suất \(1-q\). Khi đó:

\[
N_A\sim\operatorname{Poisson}(q\lambda)
\]

\[
N_B\sim\operatorname{Poisson}((1-q)\lambda)
\]

Hai số đếm \(N_A\) và \(N_B\) độc lập.

**Ví dụ:** Một hệ thống nhận trung bình 10 sự kiện mỗi giờ. Mỗi sự kiện được đánh dấu là loại ưu tiên với xác suất 0,2, độc lập với các sự kiện khác. Số sự kiện ưu tiên trong một giờ có phân phối:

\[
N_{\text{ưu tiên}}\sim\operatorname{Poisson}(10\cdot0,2)
=\operatorname{Poisson}(2)
\]

Tính chất thinning hữu ích khi chia lưu lượng mạng, phân loại lỗi hoặc lấy mẫu ngẫu nhiên từ một luồng sự kiện.

### 8.3. Thay đổi độ dài khoảng quan sát

Trong quá trình Poisson đồng nhất tốc độ r, số đếm trong khoảng dài T có tham số rT. Nếu tăng độ dài khoảng lên a lần, tham số và kỳ vọng cũng tăng a lần:

\[
\lambda_{\text{mới}}=a\lambda_{\text{cũ}}
\]

Ví dụ, trung bình 2 sự kiện trong 5 phút tương ứng trung bình 6 sự kiện trong 15 phút, nếu tốc độ không đổi.

Không được kết luận xác suất có ít nhất một sự kiện cũng tăng tuyến tính. Xác suất đó là:

\[
1-e^{-\lambda}
\]

nên tăng theo \(\lambda\) nhưng luôn nhỏ hơn 1.

### 8.4. Vị trí của xác suất lớn nhất

Tỷ số hai xác suất liên tiếp là:

\[
\frac{P(X=k+1)}{P(X=k)}
=\frac{\lambda}{k+1}
\]

Nếu \(k+1<\lambda\), xác suất tăng khi chuyển từ k sang k+1. Nếu \(k+1>\lambda\), xác suất giảm. Vì vậy mode (giá trị có xác suất lớn nhất) là:

- \(\lfloor\lambda\rfloor\), nếu \(\lambda\) không phải số nguyên.
- Nếu \(\lambda\) là số nguyên dương, có hai mode là \(\lambda-1\) và \(\lambda\).

Mode không nhất thiết bằng kỳ vọng trong mọi trường hợp; khi \(\lambda\) là số nguyên, phân phối có hai giá trị mode liền nhau.

## 9. Cách tính xác suất hiệu quả

Với k nhỏ, có thể thay trực tiếp vào PMF. Với k lớn, việc tính giai thừa \(k!\) và lũy thừa \(\lambda^k\) trực tiếp có thể gây tràn số hoặc mất độ chính xác.

### 9.1. Tính lần lượt từ xác suất đầu

Ta bắt đầu với:

\[
P(X=0)=e^{-\lambda}
\]

Sau đó dùng truy hồi:

\[
\boxed{
P(X=k+1)=P(X=k)\frac{\lambda}{k+1}
}
\]

Ví dụ, nếu \(\lambda=3\):

\[
P(X=0)=e^{-3}
\]

\[
P(X=1)=P(X=0)\cdot3
\]

\[
P(X=2)=P(X=1)\cdot\frac32
\]

Ta không cần tính lại lũy thừa và giai thừa cho từng k.

### 9.2. Mã giả tính PMF

~~~text
poissonPMF(lambda, k):
    if lambda < 0 or k < 0 or k is not an integer:
        return invalid

    if lambda == 0:
        if k == 0:
            return 1
        return 0

    p = exp(-lambda)

    for i = 1 to k:
        p = p * lambda / i

    return p
~~~

Mã giả phù hợp để minh họa công thức. Với \(\lambda\) rất lớn hoặc k rất lớn, phép tính số thực có thể bị underflow hoặc mất chính xác; thư viện thống kê chuyên dụng thường dùng log-gamma, log xác suất hoặc thuật toán ổn định hơn.

### 9.3. Tính xác suất đuôi

Để tính \(P(X\geq k)\), có thể dùng:

\[
P(X\geq k)=1-P(X\leq k-1)
\]

Nhưng khi xác suất CDF rất gần 1, phép trừ có thể làm mất độ chính xác số học. Trong tính toán thực tế, nên dùng hàm survival function (SF) hoặc log-survival function nếu thư viện cung cấp.

## 10. Ước lượng tham số từ dữ liệu

Giả sử ta quan sát số sự kiện trong nhiều khoảng có cùng độ dài:

\[
x_1,x_2,\ldots,x_n
\]

Nếu các khoảng có cùng điều kiện và độc lập theo mô hình Poisson, ước lượng hợp lý cực đại của \(\lambda\) là trung bình mẫu:

\[
\boxed{
\widehat{\lambda}
=\bar{x}
=\frac{x_1+x_2+\cdots+x_n}{n}
}
\]

Điều này phù hợp với ý nghĩa của \(\lambda\): số sự kiện trung bình trong một khoảng quan sát.

### 10.1. Ví dụ ước lượng

Số lỗi ghi nhận trong năm khoảng có cùng độ dài là:

\[
2,\ 1,\ 0,\ 3,\ 4
\]

Ước lượng tham số:

\[
\widehat{\lambda}
=\frac{2+1+0+3+4}{5}=2
\]

Mô hình ước lượng là:

\[
X\sim\operatorname{Poisson}(2)
\]

Ta có thể dùng mô hình này để tính xác suất cho một khoảng cùng độ dài trong điều kiện tương tự.

### 10.2. Khi các khoảng có độ dài khác nhau

Nếu khoảng i có lượng phơi nhiễm \(E_i\) và tốc độ chung cần ước lượng là r, số đếm \(X_i\) có tham số \(rE_i\). Ước lượng hợp lý cực đại cho tốc độ là:

\[
\boxed{
\widehat r=
\frac{\sum_i x_i}{\sum_i E_i}
}
\]

Ví dụ, quan sát tổng cộng 30 lỗi trong 100 giờ máy hoạt động thì tốc độ ước lượng là:

\[
\widehat r=\frac{30}{100}=0,3
\quad\text{lỗi/giờ}
\]

Nếu dùng tốc độ này để dự đoán số lỗi trong 10 giờ với giả định tốc độ ổn định:

\[
\widehat\lambda=0,3\cdot10=3
\]

### 10.3. Ước lượng không đồng nghĩa với xác nhận mô hình

Trung bình mẫu luôn có thể được tính, nhưng điều đó không chứng minh dữ liệu tuân theo Poisson. Cần kiểm tra tính độc lập, sự ổn định của tốc độ và mức độ phù hợp giữa phương sai thực nghiệm với kỳ vọng Poisson.

## 11. Kiểm tra giả định và độ phù hợp

Phân phối Poisson có một số dấu hiệu đặc trưng. Việc kiểm tra các dấu hiệu này giúp tránh dùng mô hình chỉ vì dữ liệu là số đếm.

### 11.1. So sánh trung bình và phương sai

Với Poisson:

\[
\mathbb E[X]=\operatorname{Var}(X)=\lambda
\]

Trong dữ liệu, ta có thể so sánh trung bình mẫu và phương sai mẫu:

- Phương sai lớn hơn trung bình đáng kể: có thể có **quá phân tán** (overdispersion), do tốc độ thay đổi, sự kiện tụ cụm hoặc phụ thuộc.
- Phương sai nhỏ hơn trung bình đáng kể: có thể có **thiếu phân tán** (underdispersion), do cơ chế giới hạn hoặc sự kiện có xu hướng phân bố đều.
- Hai giá trị gần nhau: phù hợp với một đặc trưng của Poisson, nhưng chưa đủ để chứng minh toàn bộ mô hình đúng.

### 11.2. Kiểm tra tốc độ theo thời gian

Nếu số yêu cầu trung bình vào ban ngày cao hơn ban đêm, một tốc độ duy nhất cho cả ngày có thể không phù hợp. Có thể chia dữ liệu thành các khung giờ đồng nhất hơn, hoặc dùng mô hình Poisson có tốc độ thay đổi theo thời gian.

Nếu các sự kiện xảy ra thành cụm, chẳng hạn một lỗi làm phát sinh hàng loạt lỗi tiếp theo, giả định độc lập có thể bị vi phạm.

### 11.3. So sánh tần suất quan sát và tần suất dự đoán

Với một \(\lambda\) đã ước lượng, xác suất mỗi giá trị k được tính bằng PMF. Nếu có n khoảng quan sát, số lần kỳ vọng thấy k sự kiện là:

\[
\text{Tần suất kỳ vọng tại k}
=nP(X=k)
\]

Ta có thể so sánh với số lần quan sát thực tế. Khi dùng kiểm định chi-bình phương, các nhóm có tần suất kỳ vọng quá nhỏ thường cần gộp lại; cần bảo đảm các điều kiện của kiểm định được thỏa mãn.

### 11.4. Dấu hiệu mô hình chưa phù hợp

Hãy xem xét mô hình khác hoặc mô hình mở rộng nếu:

- Tốc độ thay đổi mạnh theo thời gian hoặc theo điều kiện.
- Các sự kiện có xu hướng xảy ra theo cụm.
- Một sự kiện làm tăng hoặc giảm khả năng xảy ra sự kiện kế tiếp.
- Có giới hạn cứng về số sự kiện tối đa trong khoảng.
- Số 0 xuất hiện nhiều hơn mức Poisson dự đoán.

Các lựa chọn có thể gồm mô hình Poisson không đồng nhất, mô hình nhị thức âm cho quá phân tán, mô hình zero-inflated hoặc mô hình có phụ thuộc thời gian. Việc chọn mô hình cần dựa vào cơ chế sinh dữ liệu và mục tiêu phân tích.

## 12. Ví dụ ứng dụng trong khoa học máy tính

### 12.1. Số yêu cầu đến máy chủ

Một máy chủ nhận trung bình 120 yêu cầu mỗi phút. Giả sử các yêu cầu đến theo quá trình Poisson đồng nhất.

Tốc độ theo giây:

\[
r=\frac{120}{60}=2
\quad\text{yêu cầu/giây}
\]

Gọi X là số yêu cầu trong một giây. Khi đó:

\[
X\sim\operatorname{Poisson}(2)
\]

Xác suất không có yêu cầu trong một giây:

\[
P(X=0)=e^{-2}\approx0,1353
\]

Xác suất có đúng ba yêu cầu:

\[
\begin{aligned}
P(X=3)
&=\frac{e^{-2}2^3}{3!}\\
&=\frac{4}{3}e^{-2}\\
&\approx0,1804
\end{aligned}
\]

Xác suất có ít nhất một yêu cầu:

\[
P(X\geq1)=1-e^{-2}\approx0,8647
\]

Kết quả mô tả số yêu cầu trong từng giây nếu tốc độ và giả định của mô hình giữ ổn định. Nó không dự đoán chính xác giây kế tiếp sẽ có bao nhiêu yêu cầu.

### 12.2. Số lỗi trong một lô sản phẩm

Một dây chuyền có trung bình 0,4 lỗi trên mỗi sản phẩm. Giả sử số lỗi trong một sản phẩm có thể được mô hình hóa bằng Poisson.

Với một sản phẩm:

\[
X\sim\operatorname{Poisson}(0,4)
\]

Xác suất sản phẩm không có lỗi:

\[
P(X=0)=e^{-0,4}\approx0,6703
\]

Xác suất sản phẩm có ít nhất một lỗi:

\[
P(X\geq1)=1-e^{-0,4}\approx0,3297
\]

Nếu xét 10 sản phẩm độc lập với cùng điều kiện, tổng số lỗi kỳ vọng theo mô hình là:

\[
\lambda_{\text{tổng}}=10\cdot0,4=4
\]

Vì tổng các biến Poisson độc lập vẫn là Poisson, số lỗi trong cả lô có phân phối:

\[
X_{\text{lô}}\sim\operatorname{Poisson}(4)
\]

Giả định độc lập giữa sản phẩm cần được xem xét. Nếu lỗi của một sản phẩm làm ảnh hưởng đến sản phẩm kế tiếp, mô hình đơn giản này có thể không phù hợp.

### 12.3. Cảnh báo khi tải tăng

Một API thường nhận trung bình 5 yêu cầu mỗi giây. Nếu cần ước lượng số yêu cầu trong 2 giây, tham số là:

\[
\lambda=5\cdot2=10
\]

Xác suất có nhiều nhất 8 yêu cầu trong hai giây:

\[
P(X\leq8)=
\sum_{k=0}^{8}\frac{e^{-10}10^k}{k!}
\]

Ta có thể tính tổng này bằng máy tính hoặc thư viện thống kê. Nếu câu hỏi là xác suất vượt quá ngưỡng 8, dùng:

\[
P(X>8)=1-P(X\leq8)
\]

Trong vận hành, cần phân biệt xác suất vượt ngưỡng với xác suất hệ thống quá tải. Hệ thống chỉ quá tải nếu ngưỡng 8 thực sự phản ánh năng lực xử lý trong khoảng hai giây và các yêu cầu không được xử lý song song theo cách khác.

## 13. Phân biệt Poisson với một số mô hình đếm khác

| Mô hình | Tình huống điển hình | Đặc điểm |
|---|---|---|
| Nhị thức | Đếm số thành công trong n phép thử cố định | Số lần thử hữu hạn, xác suất thành công p |
| Poisson | Đếm sự kiện trong khoảng thời gian hoặc lượng phơi nhiễm | Hỗ trợ số nguyên không âm, tham số là số đếm kỳ vọng |
| Nhị thức âm | Đếm dữ liệu có phương sai lớn hơn trung bình | Có thể mô tả quá phân tán |
| Siêu hình học | Đếm số phần tử loại cần tìm trong mẫu lấy không hoàn lại | Số lượng thành công phụ thuộc thành phần quần thể hữu hạn |

### 13.1. Poisson và nhị thức

Nhị thức phù hợp khi có n cơ hội riêng biệt và mỗi cơ hội có xác suất thành công p. Poisson thường phù hợp khi có rất nhiều cơ hội nhỏ, sự kiện hiếm và tích \(np\) là mức trung bình hữu hạn.

Nếu n không lớn hoặc p không nhỏ, nên dùng phân phối nhị thức chính xác thay vì tự động xấp xỉ bằng Poisson.

### 13.2. Poisson và nhị thức âm

Poisson ràng buộc kỳ vọng và phương sai bằng nhau. Nếu dữ liệu đếm có phương sai lớn hơn kỳ vọng đáng kể, nhị thức âm thường linh hoạt hơn vì cho phép phương sai lớn hơn trung bình.

Không nên chọn nhị thức âm chỉ dựa vào một mẫu nhỏ; cần kiểm tra dữ liệu, cơ chế tạo sự kiện và độ phù hợp của mô hình.

### 13.3. Poisson không đồng nhất

Nếu tốc độ sự kiện thay đổi theo thời gian, ta có thể dùng quá trình Poisson không đồng nhất với tốc độ \(r(t)\). Số sự kiện trong khoảng từ a đến b có phân phối Poisson với tham số:

\[
\lambda_{a,b}=\int_a^b r(t)\,dt
\]

Các số đếm trên các khoảng rời nhau vẫn độc lập theo mô hình, nhưng phân phối số đếm phụ thuộc vào tích phân tốc độ trên từng khoảng, không chỉ vào độ dài khoảng.

## 14. Những lỗi thường gặp

**Nhầm \(\lambda\) với xác suất.** \(\lambda\) là số sự kiện kỳ vọng trong khoảng quan sát, có thể lớn hơn 1 và không bị giới hạn trong đoạn [0,1].

**Không ghi rõ khoảng quan sát.** Tham số 3 có thể là ba sự kiện mỗi phút hoặc ba sự kiện mỗi giờ; phải nêu đơn vị và khoảng tương ứng.

**Quên đổi đơn vị.** Tốc độ theo phút phải nhân với thời gian tính bằng phút; tốc độ theo giờ phải nhân với số giờ.

**Dùng k không nguyên.** Biến đếm chỉ nhận số nguyên không âm. Công thức PMF chỉ áp dụng cho \(k=0,1,2,\ldots\).

**Nhầm xác suất đúng k với xác suất ít nhất k.** \(P(X=k)\) chỉ là một giá trị; \(P(X\geq k)\) phải cộng xác suất từ k trở lên hoặc dùng biến cố đối.

**Cộng xác suất không đúng miền.** \(P(X\leq k)\) gồm các giá trị từ 0 đến k; \(P(X<k)\) chỉ gồm đến k−1.

**Dùng tổng Poisson khi các biến phụ thuộc.** Tổng các biến Poisson độc lập là Poisson. Chỉ biết từng biến có phân phối Poisson chưa đủ để kết luận tổng cũng là Poisson.

**Giả định tốc độ ổn định trong mọi tình huống.** Lưu lượng theo giờ cao điểm, lỗi theo nhiệt độ hoặc sự kiện theo mùa có thể làm tốc độ thay đổi.

**Bỏ qua sự kiện tụ cụm.** Nếu một sự kiện kích hoạt nhiều sự kiện khác, giả định độc lập và mô hình Poisson đồng nhất có thể thất bại.

**Xem trung bình là giá trị chắc chắn.** \(\lambda=5\) không có nghĩa mỗi khoảng đều có đúng 5 sự kiện; nó là trung bình dài hạn theo mô hình.

**Kết luận mô hình đúng chỉ vì trung bình bằng phương sai.** Đây là một dấu hiệu phù hợp, không phải bằng chứng đủ. Cần kiểm tra thêm phân phối, tính độc lập và tốc độ.

**Dùng xác suất đuôi để kết luận quá tải mà không xét năng lực.** Cần xác định rõ ngưỡng vận hành và cách hệ thống xử lý các sự kiện đồng thời.

## 15. Quy trình xây dựng mô hình Poisson

Khi gặp bài toán đếm sự kiện, hãy thực hiện theo trình tự:

1. **Xác định sự kiện.** Nêu chính xác điều gì được tính là một lần xảy ra.
2. **Xác định miền quan sát.** Chọn khoảng thời gian, không gian hoặc lượng phơi nhiễm.
3. **Xác định tốc độ.** Tính số sự kiện trung bình trên một đơn vị tương ứng.
4. **Tính tham số.** Dùng \(\lambda=rT\) hoặc \(\lambda=\rho E\), bảo đảm đơn vị thống nhất.
5. **Kiểm tra giả định.** Đánh giá tốc độ có ổn định không, các sự kiện có độc lập gần đúng không và có tụ cụm hay không.
6. **Xác định biến cố.** Phân biệt đúng k, nhiều nhất k, ít nhất k hoặc nằm trong một khoảng.
7. **Chọn công thức.** Dùng PMF, CDF hoặc biến cố đối.
8. **Tính và diễn giải.** Ghi kết quả dưới dạng xác suất hoặc phần trăm, nêu rõ khoảng quan sát.
9. **Đánh giá giới hạn.** So sánh mô hình với dữ liệu và nêu điều kiện có thể làm dự đoán sai lệch.

## 16. Bài tập tự kiểm tra

### Bài 1: Xác định tham số

Một hệ thống nhận trung bình 8 yêu cầu mỗi phút. Xác định tham số Poisson cho số yêu cầu trong 15 giây.

**Đáp án:** 15 giây bằng 0,25 phút:

\[
\lambda=8\cdot0,25=2
\]

### Bài 2: Xác suất không có sự kiện

Nếu \(X\sim\operatorname{Poisson}(2)\), tính \(P(X=0)\).

**Đáp án:**

\[
P(X=0)=e^{-2}\approx0,1353
\]

### Bài 3: Xác suất đúng k

Nếu \(X\sim\operatorname{Poisson}(3)\), tính \(P(X=2)\).

**Đáp án:**

\[
P(X=2)=\frac{e^{-3}3^2}{2!}
=4,5e^{-3}\approx0,2240
\]

### Bài 4: Ít nhất một sự kiện

Nếu trung bình có 0,5 sự kiện trong một khoảng, xác suất có ít nhất một sự kiện là bao nhiêu?

**Đáp án:**

\[
P(X\geq1)=1-e^{-0,5}\approx0,3935
\]

### Bài 5: Nhiều nhất một sự kiện

Với \(X\sim\operatorname{Poisson}(2)\), tính \(P(X\leq1)\).

**Đáp án:**

\[
\begin{aligned}
P(X\leq1)
&=P(X=0)+P(X=1)\\
&=e^{-2}+2e^{-2}\\
&=3e^{-2}\approx0,4060
\end{aligned}
\]

### Bài 6: Ít nhất hai sự kiện

Với \(X\sim\operatorname{Poisson}(2)\), tính \(P(X\geq2)\).

**Đáp án:**

\[
P(X\geq2)=1-3e^{-2}\approx0,5940
\]

### Bài 7: Kỳ vọng và phương sai

Một biến đếm có phân phối Poisson với tham số 7. Kỳ vọng, phương sai và độ lệch chuẩn là bao nhiêu?

**Đáp án:**

\[
\mathbb E[X]=7,\quad
\operatorname{Var}(X)=7,\quad
\sigma=\sqrt7\approx2,646
\]

### Bài 8: Cộng hai luồng độc lập

Hai luồng sự kiện độc lập có số đếm lần lượt là Poisson(3) và Poisson(5) trong cùng khoảng. Phân phối của tổng là gì?

**Đáp án:**

\[
X+Y\sim\operatorname{Poisson}(3+5)
=\operatorname{Poisson}(8)
\]

### Bài 9: Phân loại sự kiện

Một luồng có trung bình 20 sự kiện mỗi giờ. Mỗi sự kiện độc lập được chọn vào nhóm A với xác suất 0,1. Số sự kiện nhóm A mỗi giờ có tham số nào?

**Đáp án:**

\[
\lambda_A=20\cdot0,1=2
\]

Số đếm nhóm A có phân phối Poisson(2) theo tính chất thinning.

### Bài 10: Ước lượng tham số

Trong bốn khoảng bằng nhau, số sự kiện quan sát là 1, 2, 3, 2. Ước lượng \(\lambda\) cho mỗi khoảng.

**Đáp án:**

\[
\widehat\lambda=\frac{1+2+3+2}{4}=2
\]

### Bài 11: Đổi tốc độ

Một hệ thống ghi nhận trung bình 90 lỗi mỗi giờ. Số lỗi kỳ vọng trong 20 phút là bao nhiêu?

**Đáp án:** 20 phút bằng một phần ba giờ:

\[
\lambda=90\cdot\frac13=30
\]

### Bài 12: Kiểm tra giả định

Một dịch vụ nhận yêu cầu tăng mạnh vào giờ cao điểm và giảm mạnh vào ban đêm. Dùng một tham số Poisson cố định cho cả ngày có thể gặp vấn đề gì?

**Đáp án:** Tốc độ không ổn định theo thời gian, nên giả định số gia dừng của quá trình Poisson đồng nhất không phù hợp. Có thể chia khung giờ hoặc dùng quá trình Poisson không đồng nhất với tốc độ thay đổi.

## Kết luận

Phân phối Poisson mô hình hóa số sự kiện trong một khoảng quan sát với tham số \(\lambda\) là số sự kiện kỳ vọng. Hàm khối xác suất là \(P(X=k)=e^{-\lambda}\lambda^k/k!\); kỳ vọng và phương sai đều bằng \(\lambda\). Khi biết tốc độ r và độ dài khoảng T, ta dùng \(\lambda=rT\). Mô hình liên hệ với giới hạn sự kiện hiếm của phân phối nhị thức, có tính chất cộng cho các biến độc lập và hỗ trợ phân loại ngẫu nhiên sự kiện. Để sử dụng đúng, cần xác định rõ đơn vị, kiểm tra tốc độ ổn định, tính độc lập và mức độ phù hợp với dữ liệu; kết quả xác suất luôn phải được diễn giải trong phạm vi các giả định đó.
