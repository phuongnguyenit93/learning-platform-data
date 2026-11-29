# Phân phối Poisson và mô hình đếm sự kiện

Một máy chủ nhận bao nhiêu yêu cầu trong hai phút? Có bao nhiêu lỗi xuất hiện trên một đoạn dữ liệu? Có bao nhiêu sự kiện được ghi nhận trong một vùng hoặc một khoảng theo dõi? Đây là những câu hỏi về **số lượng sự kiện**, không phải về thời gian chờ đến sự kiện đầu tiên.

Phân phối Poisson là một mô hình rời rạc quan trọng cho các số đếm không âm. Tuy nhiên, không phải mọi đại lượng đếm đều có phân phối Poisson. Việc dùng mô hình này cần dựa vào cơ chế tạo sự kiện, cấu trúc phụ thuộc và cách chọn khoảng quan sát.

## 1. Định nghĩa phân phối Poisson

Một biến ngẫu nhiên X có phân phối Poisson với tham số \(\lambda>0\), ký hiệu:

\[
X\sim\operatorname{Pois}(\lambda),
\]

nếu hàm khối xác suất của nó là:

\[
\boxed{
P(X=k)=e^{-\lambda}\frac{\lambda^k}{k!},
\qquad k=0,1,2,\ldots.
}
\]

Trong đó:

- k là số sự kiện được ghi nhận.
- \(k!\) là giai thừa, với \(0!=1\).
- \(\lambda\) là số sự kiện kỳ vọng trong phạm vi quan sát đang xét.

X không nhận giá trị âm hoặc không nguyên. Những giá trị như 1.5 có thể là kỳ vọng, nhưng không phải một kết quả của biến đếm X.

Trường hợp \(\lambda=0\) được định nghĩa riêng: X bằng 0 với xác suất 1. Cách định nghĩa này tránh phải diễn giải biểu thức \(0^0\) trong công thức tại k bằng 0.

### 1.1. Kiểm tra tổng xác suất

Mọi khối đều không âm. Dùng khai triển hàm mũ:

\[
\sum_{k=0}^{\infty}\frac{\lambda^k}{k!}=e^\lambda,
\]

ta có:

\[
\sum_{k=0}^{\infty}P(X=k)
=e^{-\lambda}e^\lambda=1.
\]

Do đó công thức xác định một PMF hợp lệ trên các số nguyên không âm.

Phân phối có vô hạn giá trị có thể nhận, dù các khối ở xa vùng tập trung có thể rất nhỏ. Nếu một bài toán có một giới hạn số đếm cố định, Poisson có thể là xấp xỉ chứ không nhất thiết là mô hình chính xác.

## 2. Phân biệt tốc độ sự kiện với tham số của một cửa sổ

Giả sử một nguồn sự kiện có tốc độ không đổi \(\rho\) sự kiện trên một đơn vị thời gian. Với cửa sổ dài t, tham số đếm là:

\[
\boxed{\lambda=\rho t.}
\]

\(\rho\) là tốc độ, còn \(\lambda\) là số sự kiện kỳ vọng trong cửa sổ cụ thể. Hai đại lượng không được thay thế tùy ý cho nhau.

Ví dụ, tốc độ là 3 yêu cầu mỗi phút:

| Độ dài cửa sổ | Số sự kiện kỳ vọng \(\lambda\) |
|---|---:|
| 30 giây, tức 0.5 phút | 1.5 |
| 1 phút | 3 |
| 2 phút | 6 |
| 4 phút | 12 |

Trước khi nhân tốc độ với thời gian, phải đổi về cùng đơn vị. Nếu tốc độ được ghi theo giờ mà thời gian dùng phút, cần chia thời gian cho 60 hoặc đổi tốc độ tương ứng.

Cách mô hình tương tự có thể dùng cho số sự kiện trên một diện tích hoặc một chiều dài, khi các giả định phù hợp. Khi đó \(\rho\) là cường độ trên đơn vị diện tích hoặc chiều dài, và \(\lambda\) ứng với toàn vùng được xét.

## 3. Từ phân phối đếm đến quá trình Poisson

Một biến \(X\sim\operatorname{Pois}(\lambda)\) chỉ mô tả số đếm trong một phạm vi. Muốn mô tả các sự kiện xuất hiện theo thời gian và quan hệ giữa nhiều cửa sổ, cần một mô hình quá trình.

Gọi \(N(t)\) là số sự kiện từ thời điểm 0 đến thời điểm t. Một quá trình Poisson đồng nhất với tốc độ \(\rho>0\) có các đặc trưng:

1. \(N(0)=0\).
2. Số sự kiện trong các khoảng thời gian rời nhau độc lập.
3. Phân phối số sự kiện trong một khoảng chỉ phụ thuộc độ dài khoảng, không phụ thuộc vị trí bắt đầu.
4. Với một khoảng rất ngắn h, xác suất có đúng một sự kiện là \(\rho h+o(h)\), còn xác suất có từ hai sự kiện trở lên là \(o(h)\).

Ký hiệu \(o(h)\) nghĩa là một đại lượng mà khi chia cho h sẽ tiến về 0 lúc \(h\to0\). Điều kiện cuối mô tả sự xuất hiện đơn lẻ trong những khoảng đủ nhỏ, không phải cấm nhiều sự kiện trong một khoảng dài.

Từ mô hình này:

\[
\boxed{N(t)\sim\operatorname{Pois}(\rho t),}
\]

và với \(a<b\):

\[
N(b)-N(a)\sim\operatorname{Pois}(\rho(b-a)).
\]

### 3.1. Ý nghĩa của các giả định

Độc lập giữa các khoảng có thể không phù hợp nếu sự kiện đến thành cụm hoặc một sự kiện làm tăng khả năng xuất hiện sự kiện tiếp theo. Tốc độ không đổi có thể không phù hợp nếu tải thay đổi theo giờ trong ngày.

Các cửa sổ chồng lấn cũng không phải các khoảng rời nhau. Chúng có thể cùng đếm một nhóm sự kiện, nên không được tự áp dụng độc lập giữa hai số đếm đó.

Việc một cửa sổ có số đếm gần giống Poisson không tự chứng minh toàn bộ chuỗi thời gian là một quá trình Poisson. Những giả định về quan hệ giữa các khoảng là thông tin bổ sung.

## 4. Ví dụ tính xác suất số yêu cầu đến

Giả sử các yêu cầu đến theo quá trình Poisson đồng nhất với tốc độ 3 yêu cầu mỗi phút. Gọi X là số yêu cầu đến trong hai phút:

\[
\lambda=3\cdot2=6,
\qquad X\sim\operatorname{Pois}(6).
\]

### 4.1. Không có yêu cầu nào

\[
P(X=0)=e^{-6}\frac{6^0}{0!}=e^{-6}\approx0.0025.
\]

### 4.2. Có đúng bốn yêu cầu

\[
P(X=4)=e^{-6}\frac{6^4}{4!}
=54e^{-6}\approx0.1339.
\]

### 4.3. Có ít nhất một yêu cầu

Dùng phần bù:

\[
P(X\ge1)=1-P(X=0)=1-e^{-6}\approx0.9975.
\]

### 4.4. Có ít nhất ba yêu cầu

\[
\begin{aligned}
P(X\ge3)
&=1-P(X\le2)\\
&=1-e^{-6}\left(1+6+\frac{6^2}{2}\right)\\
&=1-25e^{-6}\\
&\approx0.9380.
\end{aligned}
\]

Các câu “đúng ba”, “ít nhất ba” và “nhiều hơn ba” khác nhau. Với biến đếm, dấu bằng ở ngưỡng có thể chứa khối xác suất đáng kể.

## 5. Hàm phân phối tích lũy và xác suất đuôi

Với số nguyên \(r\ge0\):

\[
\boxed{
P(X\le r)=e^{-\lambda}\sum_{k=0}^{r}\frac{\lambda^k}{k!}.
}
\]

Với \(r\ge1\):

\[
\boxed{
P(X\ge r)=1-e^{-\lambda}
\sum_{k=0}^{r-1}\frac{\lambda^k}{k!}.
}
\]

Còn:

\[
P(X>r)=1-P(X\le r).
\]

Nếu ngưỡng a không nguyên, điều kiện \(X\le a\) tương đương \(X\le\lfloor a\rfloor\). Ví dụ \(X\le2.7\) cũng chỉ gồm các giá trị 0, 1, 2.

Khi tính một dải giá trị:

\[
P(a\le X\le b)
=\sum_{k=a}^{b}e^{-\lambda}\frac{\lambda^k}{k!}
\]

cho các số nguyên \(0\le a\le b\).

Không lấy độ dài của khoảng để thay cho tổng khối xác suất. Poisson là một phân phối rời rạc, không phải một mật độ đều trên trục số.

## 6. Kỳ vọng và phương sai

Một đặc trưng nổi bật của phân phối Poisson là:

\[
\boxed{\mathbb E[X]=\lambda,\qquad
\operatorname{Var}(X)=\lambda.}
\]

Độ lệch chuẩn là \(\sqrt\lambda\), không phải \(\lambda\).

### 6.1. Chứng minh kỳ vọng

\[
\begin{aligned}
\mathbb E[X]
&=e^{-\lambda}\sum_{k=1}^{\infty}
 k\frac{\lambda^k}{k!}\\
&=\lambda e^{-\lambda}
\sum_{k=1}^{\infty}\frac{\lambda^{k-1}}{(k-1)!}\\
&=\lambda e^{-\lambda}e^\lambda\\
&=\lambda.
\end{aligned}
\]

### 6.2. Chứng minh phương sai

Tính mômen giai thừa:

\[
\begin{aligned}
\mathbb E[X(X-1)]
&=e^{-\lambda}\sum_{k=2}^{\infty}
 k(k-1)\frac{\lambda^k}{k!}\\
&=\lambda^2e^{-\lambda}
\sum_{k=2}^{\infty}\frac{\lambda^{k-2}}{(k-2)!}\\
&=\lambda^2.
\end{aligned}
\]

Vì \(X^2=X(X-1)+X\):

\[
\mathbb E[X^2]=\lambda^2+\lambda.
\]

Do đó:

\[
\operatorname{Var}(X)
=\mathbb E[X^2]-(\mathbb E[X])^2
=\lambda.
\]

Với số yêu cầu trong ví dụ, kỳ vọng là 6 và phương sai là 6. Không có nghĩa mọi cửa sổ đều có sáu yêu cầu, cũng không có nghĩa xác suất vượt sáu bằng 0.

### 6.3. Trung bình bằng phương sai chưa đủ xác nhận Poisson

Cho một biến nhận 0 và 2, mỗi giá trị xác suất \(1/2\). Nó có kỳ vọng 1 và phương sai 1, nhưng không phải Poisson vì chỉ có hai giá trị có khối dương.

Do đó, quan hệ trung bình–phương sai là một tính chất cần của mô hình Poisson, không phải một phép kiểm tra đầy đủ. Với dữ liệu hữu hạn, trung bình và phương sai thực nghiệm còn có dao động lấy mẫu nên cũng không bắt buộc bằng nhau chính xác.

## 7. Vì sao Poisson xuất hiện khi đếm nhiều sự kiện hiếm?

Một cơ chế quan trọng là giới hạn của phân phối nhị thức. Xét:

\[
X_n\sim\operatorname{Bin}\left(n,\frac\lambda n\right),
\]

với n đủ lớn để \(\lambda/n\le1\). Có n cơ hội độc lập, mỗi cơ hội có xác suất thành công \(\lambda/n\); số thành công kỳ vọng luôn bằng \(\lambda\).

Với một số nguyên k cố định:

\[
P(X_n=k)
=\binom nk\left(\frac\lambda n\right)^k
\left(1-\frac\lambda n\right)^{n-k}.
\]

Viết lại:

\[
\begin{aligned}
P(X_n=k)
={}&\frac{\lambda^k}{k!}
\frac{n(n-1)\cdots(n-k+1)}{n^k}\\
&\cdot\left(1-\frac\lambda n\right)^n
\left(1-\frac\lambda n\right)^{-k}.
\end{aligned}
\]

Khi \(n\to\infty\):

\[
\frac{n(n-1)\cdots(n-k+1)}{n^k}\to1,
\]

\[
\left(1-\frac\lambda n\right)^n\to e^{-\lambda},
\qquad
\left(1-\frac\lambda n\right)^{-k}\to1.
\]

Do đó:

\[
P(X_n=k)\longrightarrow e^{-\lambda}\frac{\lambda^k}{k!}.
\]

Đây là cơ sở cho xấp xỉ:

\[
\boxed{\operatorname{Bin}(n,p)\approx\operatorname{Pois}(np)}
\]

khi có nhiều cơ hội độc lập và xác suất riêng p nhỏ, trong phạm vi sai số chấp nhận được của bài toán.

### 7.1. Ví dụ xấp xỉ

Có 1000 cơ hội độc lập, mỗi cơ hội tạo một sự kiện với xác suất 0.002. Số sự kiện X có phân phối nhị thức chính xác, còn Poisson với \(\lambda=2\) là một xấp xỉ.

Xác suất không có sự kiện theo mô hình chính xác:

\[
P(X=0)=0.998^{1000}\approx0.1351.
\]

Theo xấp xỉ Poisson:

\[
P(X=0)\approx e^{-2}\approx0.1353.
\]

Không có một quy tắc “n lớn” đủ để bỏ qua mọi điều kiện khác. Sự phụ thuộc giữa các cơ hội hoặc p không nhỏ có thể làm xấp xỉ không phù hợp.

Sự hiếm ở đây nói về từng cơ hội hoặc từng khoảng rất nhỏ. Tham số \(\lambda=np\) của toàn phạm vi không bắt buộc nhỏ.

## 8. Cộng các số đếm Poisson độc lập

Nếu:

\[
X\sim\operatorname{Pois}(\lambda),\qquad
Y\sim\operatorname{Pois}(\mu),
\]

và X, Y độc lập, thì:

\[
\boxed{X+Y\sim\operatorname{Pois}(\lambda+\mu).}
\]

### 8.1. Chứng minh bằng tích chập

Với \(k\ge0\):

\[
\begin{aligned}
P(X+Y=k)
&=\sum_{j=0}^{k}P(X=j)P(Y=k-j)\\
&=e^{-(\lambda+\mu)}
\sum_{j=0}^{k}\frac{\lambda^j\mu^{k-j}}{j!(k-j)!}\\
&=e^{-(\lambda+\mu)}\frac{(\lambda+\mu)^k}{k!}.
\end{aligned}
\]

Bước cuối dùng khai triển nhị thức. Đó là PMF Poisson với tham số tổng.

Ví dụ, hai nguồn yêu cầu độc lập có tốc độ 3 và 2 yêu cầu mỗi phút. Tổng số yêu cầu của cả hai nguồn trong hai phút có tham số:

\[
\lambda=(3+2)\cdot2=10.
\]

### 8.2. Vì sao cần độc lập?

Nếu \(Y=X\), dù mỗi thành phần riêng đều có phân phối \(\operatorname{Pois}(\lambda)\), tổng \(X+Y=2X\) chỉ nhận số chẵn. Nó không thể có phân phối \(\operatorname{Pois}(2\lambda)\) khi \(\lambda>0\), vì phân phối đó có khối dương tại các số lẻ.

Khi cộng số đếm từ nhiều nguồn, cần kiểm tra chúng có phải những dòng độc lập hay có thể cùng phản ánh một nhóm sự kiện chung.

## 9. Giữ lại ngẫu nhiên các sự kiện: tính chất tách dòng

Giả sử \(N\sim\operatorname{Pois}(\lambda)\). Mỗi sự kiện được giữ lại với xác suất p, độc lập giữa các sự kiện và độc lập với cơ chế tạo số lượng N. Gọi K là số sự kiện được giữ lại.

Khi đó:

\[
\boxed{K\sim\operatorname{Pois}(p\lambda).}
\]

Số sự kiện bị bỏ D có phân phối:

\[
D\sim\operatorname{Pois}((1-p)\lambda),
\]

và K, D độc lập trong mô hình không điều kiện theo N.

Để thấy sự phân tích, với \(k,d\ge0\):

\[
\begin{aligned}
P(K=k,D=d)
&=P(N=k+d)\binom{k+d}{k}p^k(1-p)^d\\
&=e^{-\lambda}
\frac{(p\lambda)^k}{k!}
\frac{((1-p)\lambda)^d}{d!}\\
&=\left[e^{-p\lambda}\frac{(p\lambda)^k}{k!}\right]
\left[e^{-(1-p)\lambda}
\frac{((1-p)\lambda)^d}{d!}\right].
\end{aligned}
\]

Biểu thức tách thành tích hai PMF.

Ví dụ, số yêu cầu đến trong hai phút là \(\operatorname{Pois}(6)\). Nếu mỗi yêu cầu được gắn một nhãn với xác suất 0.1 độc lập theo các giả định trên, số yêu cầu mang nhãn có phân phối \(\operatorname{Pois}(0.6)\).

Nếu đã biết N bằng một giá trị cố định, K và D không còn độc lập vì \(K+D=N\) cố định. Cần giữ rõ đang xét mô hình không điều kiện hay mô hình khi đã biết tổng.

Việc gắn nhãn theo những cụm lỗi chung hoặc theo trạng thái phụ thuộc giữa các yêu cầu không thỏa ngay giả định tách dòng này.

## 10. Số sự kiện và thời gian chờ là hai đại lượng khác nhau

Trong quá trình Poisson tốc độ \(\rho\), số sự kiện trong thời gian t có phân phối \(\operatorname{Pois}(\rho t)\). Nếu T là thời gian đến sự kiện đầu tiên, thì:

\[
\{T>t\}=\{N(t)=0\}.
\]

Vì vậy:

\[
P(T>t)=e^{-\rho t},\qquad t\ge0.
\]

T là đại lượng thời gian liên tục, không phải một biến Poisson. Quan hệ này nối mô hình đếm với mô hình chờ nhưng không làm hai phân phối đồng nhất.

Cũng cần phân biệt với phân phối hình học: hình học đếm số phép thử rời rạc tới thành công đầu tiên, còn Poisson đếm số sự kiện trong một phạm vi cố định.

| Câu hỏi | Dạng đại lượng |
|---|---|
| Có bao nhiêu thành công trong n phép thử độc lập? | Số đếm nhị thức |
| Có bao nhiêu sự kiện trong một cửa sổ Poisson? | Số đếm Poisson |
| Phải thử bao nhiêu lần tới thành công đầu tiên? | Số lần chờ hình học |
| Phải chờ bao lâu tới sự kiện đầu tiên của quá trình Poisson? | Thời gian chờ liên tục |

## 11. Nhận diện những tình huống cần mô hình khác

Một mô hình Poisson đồng nhất có thể không phù hợp khi:

- Sự kiện đến theo đợt, có phụ thuộc giữa các khoảng.
- Tốc độ thay đổi theo thời điểm.
- Có khoảng cấm hoặc cơ chế chờ bắt buộc sau mỗi sự kiện.
- Hệ thống giới hạn cứng số sự kiện được ghi nhận trong một cửa sổ.
- Số đếm là kết quả trộn nhiều trạng thái tải khác nhau mà chưa tách điều kiện.

Trong dữ liệu, phương sai lớn hơn trung bình có thể gợi ý biến động tốc độ hoặc cụm sự kiện; phương sai nhỏ hơn trung bình có thể gợi ý một cơ chế làm các sự kiện đều hơn. Đây là những dấu hiệu để xem lại mô hình, không phải một kết luận đầy đủ chỉ từ hai thống kê mẫu.

Nếu dùng quá trình Poisson không đồng nhất với tốc độ xác định \(\rho(u)\), tham số của khoảng \([a,b]\) được tính bằng:

\[
\lambda_{[a,b]}=\int_a^b\rho(u)\,du.
\]

Nhưng sự thay đổi tốc độ đơn thuần không tự bảo đảm mọi giả định Poisson khác. Cần xác định mô hình quá trình phù hợp rồi mới dùng tham số tích lũy này.

Trong bài toán hệ thống, cũng phải nói rõ đang đếm yêu cầu **đến**, yêu cầu **được chấp nhận** hay yêu cầu **hoàn tất**. Hàng đợi và giới hạn xử lý có thể làm các đại lượng này có phân phối khác nhau.

## 12. Tính PMF trong thực hành

Các khối liên tiếp thỏa:

\[
\boxed{p_{k+1}=p_k\frac{\lambda}{k+1},
\qquad p_0=e^{-\lambda}.}
\]

Công thức truy hồi giúp tránh tính lại lũy thừa và giai thừa cho từng k. Nó cũng cho biết PMF tăng khi \(k+1<\lambda\), giảm khi \(k+1>\lambda\).

Với \(\lambda>0\) không nguyên, giá trị có khối lớn nhất là \(\lfloor\lambda\rfloor\). Nếu \(\lambda\) là một số nguyên dương, hai giá trị \(\lambda-1\) và \(\lambda\) cùng có khối lớn nhất.

Khi tham số hoặc số đếm lớn, tính trực tiếp \(e^{-\lambda}\lambda^k/k!\) có thể gặp tràn hoặc hụt số. Biểu thức log là:

\[
\log p_k=-\lambda+k\log\lambda-\log(k!).
\]

Trong tính toán số, cần một cách tính log-giai-thừa hoặc hàm phân phối phù hợp thay vì tạo giai thừa rất lớn. Với xác suất đuôi rất nhỏ, phép lấy 1 trừ một CDF gần 1 cũng có thể làm mất độ chính xác.

Những lưu ý số học không thay thế việc kiểm tra giả định. Một phép tính chính xác trên tham số sai đơn vị hoặc trên mô hình không phù hợp vẫn cho câu trả lời không đúng với bài toán.

## 13. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Dùng tốc độ làm \(\lambda\) cho mọi cửa sổ | Bỏ qua độ dài quan sát | Tính \(\lambda=\rho t\) với đơn vị thống nhất |
| Dùng Poisson chỉ vì đại lượng là số đếm | Thiếu cơ sở về cơ chế xuất hiện | Xét phụ thuộc, tốc độ và giới hạn đếm |
| Coi \(\lambda\) phải là số nguyên | Kỳ vọng không nhất thiết là kết quả có thể nhận | Cho phép \(\lambda\) thực không âm |
| Nhầm \(P(X\ge k)\) với \(P(X>k)\) | Bỏ hoặc thêm khối tại k | Viết rõ tập giá trị trước khi cộng |
| Cộng tham số khi các số đếm phụ thuộc | Tính chất cộng cần độc lập | Kiểm tra mô hình chung của các nguồn |
| Tách dòng với các nhãn phụ thuộc mà không kiểm tra | Không thỏa cơ chế giữ lại độc lập | Mô hình hóa cách gắn nhãn cụ thể |
| Coi trung bình bằng phương sai là chứng minh Poisson | Hai mômen chưa xác định toàn bộ phân phối | Xem cả phân bố và cấu trúc theo thời gian |
| Nhầm số sự kiện với thời gian chờ | Khác tập giá trị và tham số | Định nghĩa biến cần tính trước |
| Coi hai cửa sổ chồng lấn độc lập | Có thể cùng chứa các sự kiện | Dùng giả định độc lập chỉ cho các khoảng rời nhau |

## 14. Bài tập tự kiểm tra

### Bài 1: Đổi đơn vị cửa sổ

Sự kiện xuất hiện theo quá trình Poisson với tốc độ 12 sự kiện mỗi giờ. Tìm phân phối số sự kiện trong 10 phút và xác suất không có sự kiện.

**Lời giải:** 10 phút bằng \(1/6\) giờ, nên \(\lambda=12/6=2\). Số đếm có phân phối \(\operatorname{Pois}(2)\), và xác suất bằng 0 là \(e^{-2}\).

### Bài 2: Khối và đuôi

Với \(X\sim\operatorname{Pois}(2)\), tính \(P(X=2)\) và \(P(X\ge1)\).

**Lời giải:**

\[
P(X=2)=e^{-2}\frac{2^2}{2!}=2e^{-2},
\]

\[
P(X\ge1)=1-e^{-2}.
\]

### Bài 3: Mômen bậc hai

Nếu \(X\sim\operatorname{Pois}(4)\), tìm \(\mathbb E[X]\), \(\operatorname{Var}(X)\) và \(\mathbb E[X^2]\).

**Lời giải:**

\[
\mathbb E[X]=4,\quad\operatorname{Var}(X)=4,
\quad\mathbb E[X^2]=4^2+4=20.
\]

### Bài 4: Cộng nguồn độc lập

X và Y độc lập, có phân phối \(\operatorname{Pois}(2)\) và \(\operatorname{Pois}(3)\). Tìm phân phối tổng và xác suất tổng bằng 0.

**Lời giải:** \(X+Y\sim\operatorname{Pois}(5)\), nên xác suất tổng bằng 0 là \(e^{-5}\).

### Bài 5: Tách dòng

Số sự kiện có phân phối \(\operatorname{Pois}(20)\). Mỗi sự kiện được chọn độc lập với xác suất 0.1 theo các giả định tách dòng. Tìm phân phối số sự kiện được chọn và xác suất không chọn được sự kiện nào.

**Lời giải:** Số được chọn có phân phối \(\operatorname{Pois}(2)\), xác suất bằng 0 là \(e^{-2}\).

### Bài 6: Kiểm tra một suy luận

Một biến chỉ nhận 0 và 2 với xác suất bằng nhau. Vì trung bình và phương sai đều bằng 1, một người kết luận nó có phân phối \(\operatorname{Pois}(1)\). Kết luận có đúng không?

**Lời giải:** Không. \(\operatorname{Pois}(1)\) có khối dương ở mọi số nguyên không âm, chẳng hạn \(P(X=1)=e^{-1}>0\). Biến đã cho có xác suất bằng 0 tại 1, nên hai phân phối khác nhau.

## 15. Các điểm cần ghi nhớ

Phân phối Poisson mô tả số đếm không âm với PMF \(e^{-\lambda}\lambda^k/k!\). Tham số \(\lambda\) là số sự kiện kỳ vọng trong phạm vi đang xét; với quá trình đồng nhất, nó bằng tốc độ nhân độ dài cửa sổ.

Kỳ vọng và phương sai đều bằng \(\lambda\), nhưng chỉ tính chất này chưa đủ xác nhận mô hình. Các giả định về sự xuất hiện đơn lẻ trong khoảng nhỏ, tốc độ và độc lập giữa các khoảng rời nhau là cơ sở của mô hình quá trình Poisson.

Poisson liên hệ với giới hạn của các phép thử hiếm, có tính chất cộng cho các số đếm độc lập và tính chất tách dòng dưới cơ chế chọn độc lập. Mỗi phép áp dụng cần giữ rõ đối tượng đang đếm, đơn vị quan sát và điều kiện phụ thuộc của bài toán.