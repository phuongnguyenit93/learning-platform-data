# Lựa chọn phân phối từ cơ chế sinh dữ liệu

Trong chương **Phân phối xác suất**, bài học này trình bày cách chọn một mô hình phân phối dựa trên cơ chế đã tạo ra dữ liệu. Thay vì bắt đầu bằng hình dạng biểu đồ rồi chọn một đường cong có vẻ phù hợp, ta xác định đại lượng đang đo, miền giá trị, cách lấy mẫu, quy trình tạo sự kiện, mức độ độc lập và các yếu tố tác động. Những cơ chế khác nhau dẫn đến các phân phối khác nhau: số thành công trong số lần thử cố định gợi ý phân phối nhị thức; số sự kiện trong khoảng thời gian với tốc độ ổn định gợi ý Poisson; thời gian chờ giữa các sự kiện Poisson gợi ý phân phối mũ; tổng nhiều tác động nhỏ có thể dẫn đến phân phối chuẩn.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Chọn đúng phân phối giúp mô hình hóa số yêu cầu, thời gian phản hồi, lỗi hệ thống, tỷ lệ thành công, mức sử dụng tài nguyên và các đại lượng ngẫu nhiên trong thuật toán.

Sau bài học, người học có thể:

- Phân biệt biến ngẫu nhiên rời rạc và liên tục từ cách dữ liệu được tạo ra.
- Chọn phân phối phù hợp với số lần thử, lấy mẫu có/không hoàn lại, số sự kiện và thời gian chờ.
- Nhận diện cơ chế phù hợp với Bernoulli, nhị thức, hình học, nhị thức âm, siêu bội và Poisson.
- Nhận diện cơ chế phù hợp với đều, chuẩn, mũ, gamma, Weibull, lognormal và beta.
- Giải thích các giả thiết đứng sau một lựa chọn phân phối.
- Phân biệt mô hình cơ chế sinh dữ liệu với việc khớp tham số từ mẫu quan sát.
- Nhận ra dấu hiệu của quá phân tán, nhiều số 0, hỗn hợp nhóm và dữ liệu bị kiểm duyệt.
- Kiểm tra mô hình bằng miền hỗ trợ, trung bình, phương sai, xác suất đuôi và mô phỏng.
- Trình bày lý do chọn mô hình và giới hạn của mô hình đó.

## 1. Bắt đầu từ cơ chế sinh dữ liệu

Một **phân phối xác suất** mô tả cách xác suất được phân bổ trên các giá trị có thể của biến ngẫu nhiên. Lựa chọn phân phối là quá trình xác định mô hình xác suất phù hợp với đại lượng và cơ chế tạo ra quan sát.

Ví dụ, các câu hỏi sau có vẻ đều liên quan đến “số lượng”, nhưng cơ chế tạo ra chúng khác nhau:

- Số lần một yêu cầu thành công trong 20 lần thử độc lập.
- Số lỗi trong một giờ trên một máy chủ có tốc độ lỗi ổn định.
- Số sản phẩm lỗi lấy được khi kiểm tra 10 sản phẩm từ một lô hữu hạn mà không hoàn lại.
- Số lần thử cho đến khi nhận được thành công đầu tiên.

Chúng lần lượt gợi ý phân phối nhị thức, Poisson, siêu bội và hình học. Chọn cùng một phân phối chỉ vì các biến đều là số nguyên sẽ bỏ qua cấu trúc quan trọng của thí nghiệm.

Một quy trình chọn mô hình nên trả lời được:

1. **Đang đo gì?** Số đếm, thời gian chờ, tỷ lệ, giá trị đo liên tục hay tổng nhiều thành phần?
2. **Giá trị nào có thể xảy ra?** Số nguyên không âm, giá trị trong một khoảng, hay toàn trục số?
3. **Cơ chế tạo ra quan sát là gì?** Thử lặp, lấy mẫu từ quần thể hữu hạn, sự kiện xuất hiện theo thời gian, hay tác động cộng/nhân?
4. **Các quan sát có độc lập không?** Có phụ thuộc theo thời gian, theo nhóm hoặc do lấy mẫu không hoàn lại không?
5. **Các tham số có ổn định không?** Xác suất thành công, tốc độ sự kiện hoặc mức trung bình có thay đổi giữa các quan sát không?
6. **Quá trình ghi nhận có đầy đủ không?** Có ngưỡng phát hiện, làm tròn, cắt ngọn, kiểm duyệt hoặc bỏ sót dữ liệu không?

## 2. Phân biệt biến rời rạc và liên tục

Trước khi chọn một phân phối cụ thể, hãy xác định kiểu giá trị của biến ngẫu nhiên `X`.

### Biến rời rạc

Biến rời rạc nhận một tập giá trị hữu hạn hoặc đếm được, thường là số lần, số đối tượng hoặc số sự kiện:

\[
X\in\{0,1,2,\ldots\}.
\]

Ta mô tả nó bằng hàm khối xác suất:

\[
p_X(k)=P(X=k),\qquad \sum_k p_X(k)=1.
\]

Ví dụ: số yêu cầu đến trong một phút, số lỗi trong một bản dựng hoặc số lần thử trước khi thành công.

### Biến liên tục

Biến liên tục thường nhận giá trị trong một khoảng của trục số, chẳng hạn thời gian, dung lượng, nhiệt độ hoặc độ trễ. Nếu có mật độ `f_X`, xác suất trên một khoảng được tính bằng tích phân:

\[
P(a\le X\le b)=\int_a^b f_X(x)\,dx.
\]

Với biến liên tục có mật độ, xác suất tại một điểm riêng lẻ bằng 0:

\[
P(X=x)=0.
\]

Thời gian thực thường được mô hình hóa như biến liên tục dù hệ thống ghi nhận theo mili giây. Độ phân giải của thiết bị đo không nhất thiết biến bản chất đại lượng thành rời rạc; nó có thể chỉ là quá trình làm tròn hoặc lượng tử hóa.

## 3. Chọn phân phối cho số lần thử và kết quả thành công

### 3.1. Bernoulli: một phép thử hai kết quả

Nếu một phép thử chỉ có hai kết quả, thường gọi là thành công và thất bại, đặt:

\[
X=\begin{cases}
1,&\text{thành công},\\
0,&\text{thất bại}.
\end{cases}
\]

Nếu xác suất thành công là `p`, ta có:

\[
X\sim Bernoulli(p),
\]

\[
P(X=1)=p,\qquad P(X=0)=1-p.
\]

Các moment cơ bản:

\[
E[X]=p,\qquad Var(X)=p(1-p).
\]

**Cơ chế phù hợp:** một yêu cầu thành công hay thất bại; một gói tin được nhận hay mất; một bản ghi hợp lệ hay không hợp lệ.

### 3.2. Nhị thức: số thành công trong số lần thử cố định

Giả sử thực hiện `n` phép thử độc lập, mỗi phép thử có cùng xác suất thành công `p`, và `X` đếm tổng số thành công. Khi đó:

\[
X\sim Binomial(n,p),
\]

\[
P(X=k)=\binom nk p^k(1-p)^{n-k},
\quad k=0,1,\ldots,n.
\]

Kỳ vọng và phương sai:

\[
E[X]=np,\qquad Var(X)=np(1-p).
\]

**Cơ chế phù hợp:** số lần xử lý thành công trong 100 yêu cầu độc lập, số câu trả lời đúng trong một bài kiểm tra gồm `n` câu có cùng xác suất trả lời đúng, hoặc số linh kiện đạt chuẩn trong `n` lần kiểm tra độc lập.

Các giả thiết quan trọng là:

- Số lần thử `n` được cố định trước.
- Mỗi lần thử chỉ có hai trạng thái theo định nghĩa thành công/thất bại.
- Xác suất thành công `p` giống nhau ở mọi lần thử.
- Các kết quả thử độc lập.

Nếu xác suất thay đổi theo lần thử hoặc các lần thử phụ thuộc nhau, phân phối nhị thức chuẩn có thể không còn phù hợp.

### 3.3. Siêu bội: lấy mẫu không hoàn lại

Giả sử quần thể có `N` phần tử, trong đó `K` phần tử là loại cần quan tâm. Ta lấy ngẫu nhiên `n` phần tử **không hoàn lại** và đếm số phần tử thuộc loại đó. Khi ấy:

\[
X\sim Hypergeometric(N,K,n),
\]

\[
P(X=k)=\frac{\binom Kk\binom{N-K}{n-k}}{\binom Nn}.
\]

Miền giá trị hợp lệ là:

\[
\max(0,n-(N-K))\le k\le\min(n,K).
\]

Kỳ vọng và phương sai:

\[
E[X]=n\frac KN,
\]

\[
Var(X)=n\frac KN\left(1-\frac KN\right)
\frac{N-n}{N-1}.
\]

Hệ số `(N−n)/(N−1)` là hiệu chỉnh quần thể hữu hạn. Lấy mẫu không hoàn lại tạo ra phụ thuộc giữa các lần rút: sau khi lấy một phần tử, thành phần còn lại của quần thể thay đổi.

**Cơ chế phù hợp:** kiểm tra 10 sản phẩm từ một lô 100 sản phẩm có số lượng lỗi cố định; rút bài từ bộ bài; chọn hồ sơ từ danh sách hữu hạn mà không chọn trùng.

### 3.4. Khi nào nhị thức có thể xấp xỉ siêu bội?

Nếu quần thể rất lớn so với cỡ mẫu, việc lấy mẫu không hoàn lại có thể gần giống các phép thử độc lập. Khi tỷ lệ lấy mẫu `n/N` nhỏ, phân phối siêu bội thường được xấp xỉ bằng nhị thức với:

\[
p=\frac KN.
\]

Đây là xấp xỉ, không phải đẳng thức tổng quát. Nếu lấy một phần đáng kể của quần thể, hiệu chỉnh quần thể hữu hạn có thể quan trọng và nên giữ mô hình siêu bội.

## 4. Chọn phân phối khi số lần thử không cố định

### 4.1. Hình học: số lần thất bại trước thành công đầu tiên

Giả sử các phép thử Bernoulli độc lập có xác suất thành công không đổi `p`. Gọi `X` là số lần thất bại trước thành công đầu tiên. Khi đó:

\[
X\sim Geometric(p),\qquad X=0,1,2,\ldots
\]

và:

\[
P(X=k)=(1-p)^kp.
\]

\[
E[X]=\frac{1-p}{p},\qquad
Var(X)=\frac{1-p}{p^2}.
\]

Một quy ước khác đếm **tổng số phép thử cho đến và bao gồm thành công đầu tiên**, ký hiệu `T=X+1`. Khi đó `T` nhận giá trị `1,2,...` và:

\[
P(T=t)=(1-p)^{t-1}p.
\]

Khi dùng phân phối hình học, cần nói rõ biến đang đếm số lần thất bại hay số lần thử.

**Cơ chế phù hợp:** số lần gửi lại trước khi một yêu cầu được chấp nhận, số lần thử đăng nhập trước lần thành công đầu tiên (nếu giả thiết xác suất không đổi và độc lập), hoặc số phép thử cho đến khi gặp một sự kiện.

### 4.2. Nhị thức âm: số thất bại trước thành công thứ `r`

Nếu tiếp tục các phép thử Bernoulli độc lập với xác suất thành công `p` cho đến khi đạt `r` thành công, gọi `X` là số lần thất bại trước thành công thứ `r`. Khi đó:

\[
X\sim NegativeBinomial(r,p),
\]

\[
P(X=k)=\binom{k+r-1}{r-1}p^r(1-p)^k,
\quad k=0,1,2,\ldots
\]

Kỳ vọng và phương sai:

\[
E[X]=\frac{r(1-p)}p,
\qquad Var(X)=\frac{r(1-p)}{p^2}.
\]

Nếu biến đếm tổng số phép thử đến thành công thứ `r`, giá trị là `T=X+r`; cần dịch chỉ số tương ứng.

**Cơ chế phù hợp:** số lần thất bại trước khi hoàn thành đủ 5 tác vụ thành công độc lập; số gói tin lỗi trước khi nhận đủ `r` gói hợp lệ, nếu xác suất thành công ổn định.

### 4.3. Phân biệt nhị thức, hình học và nhị thức âm

| Câu hỏi của cơ chế | Mô hình thường dùng | Đại lượng được giữ cố định |
|---|---|---|
| Có bao nhiêu thành công trong `n` lần thử? | Nhị thức | Số lần thử `n` |
| Cần bao nhiêu thất bại trước thành công đầu tiên? | Hình học | Số thành công cần đạt là 1 |
| Cần bao nhiêu thất bại trước thành công thứ `r`? | Nhị thức âm | Số thành công cần đạt là `r` |

Ba phân phối có liên hệ vì đều xuất phát từ các phép thử Bernoulli độc lập với xác suất thành công không đổi. Câu hỏi đếm quyết định phân phối nào phù hợp.

## 5. Chọn phân phối cho số sự kiện trong một khoảng

### 5.1. Poisson: số sự kiện với tốc độ ổn định

Phân phối Poisson mô tả số sự kiện xuất hiện trong một khoảng thời gian, không gian hoặc vùng quan sát khi các sự kiện xảy ra theo cơ chế có tốc độ trung bình ổn định và độc lập trên các khoảng rời nhau.

Nếu `X` là số sự kiện trong khoảng có độ dài đã cố định và cường độ trung bình là `λ`, thì:

\[
X\sim Poisson(\lambda),
\]

\[
P(X=k)=e^{-\lambda}\frac{\lambda^k}{k!},
\quad k=0,1,2,\ldots
\]

\[
E[X]=Var(X)=\lambda.
\]

Nếu tốc độ là `λ` sự kiện trên một đơn vị thời gian và quan sát trong khoảng dài `t`, tham số của số sự kiện là `λt`:

\[
N(t)\sim Poisson(\lambda t).
\]

**Cơ chế phù hợp:** số yêu cầu đến trong một phút, số lỗi phát sinh trên một triệu thao tác, hoặc số cuộc gọi đến tổng đài trong một khoảng cố định, nếu tốc độ sự kiện gần ổn định và các lần xuất hiện không gây phụ thuộc đáng kể.

### 5.2. Các giả thiết của quá trình Poisson

Mô hình Poisson cơ bản thường dựa trên các giả thiết:

- Số sự kiện trong các khoảng thời gian rời nhau độc lập.
- Tốc độ trung bình `λ` không đổi theo thời gian trong khoảng đang xét.
- Trong một khoảng rất ngắn `Δt`, xác suất có một sự kiện xấp xỉ `λΔt`.
- Xác suất có từ hai sự kiện trở lên trong một khoảng rất ngắn là bậc nhỏ hơn `Δt`.

Nếu lưu lượng thay đổi theo giờ, mùa hoặc nhóm người dùng, mô hình Poisson đồng nhất với một `λ` cố định có thể không phù hợp. Có thể cần mô hình Poisson không đồng nhất với tốc độ `λ(t)`, phân tầng theo thời gian hoặc mô hình hỗn hợp.

### 5.3. Xấp xỉ Poisson cho nhị thức

Khi có `n` phép thử độc lập, `p` nhỏ và `np=λ` ở mức hữu hạn, phân phối nhị thức có thể được xấp xỉ bằng Poisson:

\[
Binomial(n,p)\approx Poisson(np).
\]

Xấp xỉ này thường hữu ích cho các sự kiện hiếm trong số lượng cơ hội lớn. Cần kiểm tra `n` đủ lớn và `p` đủ nhỏ; không nên thay thế chính xác mô hình nhị thức khi số lần thử ít hoặc xác suất thành công không nhỏ.

## 6. Chọn phân phối cho thời gian chờ

### 6.1. Mũ: thời gian chờ đến sự kiện đầu tiên

Nếu các sự kiện tuân theo quá trình Poisson đồng nhất với tốc độ `λ`, thời gian chờ `T` đến sự kiện tiếp theo có phân phối mũ:

\[
T\sim Exponential(\lambda),
\]

\[
f_T(t)=\lambda e^{-\lambda t},\qquad t\ge0.
\]

Hàm sống sót:

\[
P(T>t)=e^{-\lambda t}.
\]

Kỳ vọng và phương sai:

\[
E[T]=\frac1\lambda,\qquad
Var(T)=\frac1{\lambda^2}.
\]

Đặc tính quan trọng của phân phối mũ là **không nhớ** (*memoryless*):

\[
P(T>s+t\mid T>s)=P(T>t).
\]

Nếu thời gian chờ có tỷ lệ nguy cơ không đổi, phân phối mũ là mô hình tự nhiên. Ví dụ: thời gian đến yêu cầu tiếp theo trong hệ thống có tốc độ đến ổn định.

### 6.2. Gamma: thời gian chờ đến nhiều sự kiện

Nếu chờ đến sự kiện thứ `r` trong một quá trình Poisson đồng nhất tốc độ `λ`, thời gian chờ có phân phối gamma với shape `r` và rate `λ`:

\[
T_r\sim Gamma(r,\lambda),
\]

\[
f(t)=\frac{\lambda^r}{\Gamma(r)}
t^{r-1}e^{-\lambda t},\qquad t>0.
\]

Với `r` nguyên dương, đây là tổng của `r` thời gian chờ độc lập có phân phối mũ cùng tốc độ `λ`.

\[
E[T_r]=\frac r\lambda,\qquad
Var(T_r)=\frac r{\lambda^2}.
\]

**Cơ chế phù hợp:** thời gian để nhận đủ 5 yêu cầu, thời gian hoàn thành một số lượng sự kiện độc lập hoặc tổng nhiều giai đoạn chờ mũ.

### 6.3. Weibull: thời gian đến hỏng với nguy cơ thay đổi

Phân phối Weibull thường được dùng cho thời gian sống hoặc thời gian đến hỏng khi tỷ lệ nguy cơ thay đổi theo tuổi hoặc thời gian.

Với shape `k>0` và scale `η>0`:

\[
f(t)=\frac{k}{\eta}
\left(\frac t\eta\right)^{k-1}
e^{-(t/\eta)^k},\qquad t\ge0.
\]

Hàm sống sót:

\[
S(t)=P(T>t)=e^{-(t/\eta)^k}.
\]

Tỷ lệ nguy cơ là:

\[
h(t)=\frac{k}{\eta}
\left(\frac t\eta\right)^{k-1}.
\]

- `k=1`: Weibull trở thành phân phối mũ, nguy cơ không đổi.
- `k>1`: nguy cơ tăng theo thời gian.
- `0<k<1`: nguy cơ giảm theo thời gian.

Weibull thường phù hợp khi cơ chế hỏng có ảnh hưởng của tuổi thọ, hao mòn hoặc giai đoạn lỗi sớm. Cần dựa vào hiểu biết hệ thống và kiểm tra dữ liệu để chọn shape phù hợp.

## 7. Chọn phân phối cho đại lượng liên tục

### 7.1. Đều: mọi khoảng con có cùng độ dài có xác suất như nhau

Nếu một giá trị được chọn ngẫu nhiên đồng đều trên đoạn `[a,b]`, ta dùng:

\[
X\sim Uniform(a,b),
\]

với mật độ:

\[
f_X(x)=\begin{cases}
\frac1{b-a},&a\le x\le b,\\
0,&\text{ngoài }[a,b].
\end{cases}
\]

Kỳ vọng và phương sai:

\[
E[X]=\frac{a+b}{2},\qquad
Var(X)=\frac{(b-a)^2}{12}.
\]

**Cơ chế phù hợp:** chọn một thời điểm ngẫu nhiên trong một chu kỳ khi mọi thời điểm đều có khả năng như nhau; sinh một số ngẫu nhiên liên tục trên đoạn; chọn vị trí đều trên một đoạn thẳng.

Không nên chọn phân phối đều chỉ vì dữ liệu nằm trong một khoảng. Phân phối đều giả định mật độ không đổi trên khoảng đó; giới hạn đo lường tự nó không chứng minh giả thiết này.

### 7.2. Chuẩn: tổng của nhiều tác động nhỏ

Phân phối chuẩn có mật độ:

\[
f_X(x)=\frac1{\sigma\sqrt{2\pi}}
\exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right),
\]

với `μ` là trung bình và `σ²` là phương sai:

\[
X\sim N(\mu,\sigma^2).
\]

Mô hình chuẩn thường xuất hiện khi đại lượng là tổng hoặc trung bình của nhiều thành phần nhỏ, không thành phần nào chi phối quá mạnh, và các điều kiện của định lý giới hạn trung tâm được đáp ứng ở mức phù hợp.

**Cơ chế phù hợp:** sai số đo tổng hợp, tổng nhiều nhiễu nhỏ, trung bình mẫu của các quan sát độc lập có phương sai hữu hạn khi cỡ mẫu đủ lớn.

Không phải mọi dữ liệu có dạng chuông đều được tạo ra bởi cơ chế cộng; cũng không phải mọi tổng đều chuẩn chính xác. Phân phối chuẩn có thể là xấp xỉ tốt khi cỡ mẫu và điều kiện độc lập phù hợp.

### 7.3. Lognormal: tác động nhân và tăng trưởng theo tỷ lệ

Biến `X` có phân phối lognormal nếu logarit của nó có phân phối chuẩn:

\[
\ln X\sim N(\mu,\sigma^2),\qquad X>0.
\]

Mật độ:

\[
f_X(x)=\frac1{x\sigma\sqrt{2\pi}}
\exp\left(-\frac{(\ln x-\mu)^2}{2\sigma^2}\right),
\quad x>0.
\]

Phân phối lognormal thường xuất hiện khi đại lượng là tích của nhiều hệ số dương hoặc chịu tăng trưởng theo tỷ lệ. Lấy logarit biến tích thành tổng, và tổng của nhiều thành phần có thể gần chuẩn theo các điều kiện thích hợp.

**Cơ chế phù hợp:** kích thước tệp, thời gian xử lý hoặc quy mô tài sản khi các yếu tố tác động theo tỷ lệ; tăng trưởng qua nhiều giai đoạn nhân.

Lognormal có miền dương và thường lệch phải. Nếu dữ liệu có giá trị 0 hoặc âm, mô hình lognormal trực tiếp không phù hợp nếu chưa có cách xử lý cơ chế tạo ra các giá trị đó.

### 7.4. Beta: tỷ lệ hoặc xác suất nằm trong khoảng 0 đến 1

Phân phối beta có hỗ trợ trên `(0,1)`:

\[
X\sim Beta(\alpha,\beta),\qquad \alpha,\beta>0,
\]

với mật độ:

\[
f_X(x)=\frac{x^{\alpha-1}(1-x)^{\beta-1}}
B(\alpha,\beta),\qquad 0<x<1,
\]

trong đó `B(α,β)` là hàm beta chuẩn hóa.

Kỳ vọng và phương sai:

\[
E[X]=\frac{\alpha}{\alpha+\beta},
\]

\[
Var(X)=\frac{\alpha\beta}
{(\alpha+\beta)^2(\alpha+\beta+1)}.
\]

Beta linh hoạt với dữ liệu tỷ lệ hoặc xác suất thực nằm giữa 0 và 1. Nó thường được dùng làm mô hình cho tỷ lệ nền chưa biết trong thống kê Bayes.

Nếu quan sát là số thành công trên tổng số thử cố định, dữ liệu đếm thường được mô hình hóa bằng nhị thức; beta có thể mô tả bất định về tham số `p`, chứ không tự động thay thế nhị thức cho số thành công.

## 8. Bảng chọn nhanh theo cơ chế sinh dữ liệu

| Cơ chế hoặc câu hỏi | Phân phối gợi ý | Điều kiện cần kiểm tra |
|---|---|---|
| Một lần thử có/không thành công | Bernoulli | Hai kết quả và xác suất thành công `p` |
| Số thành công trong `n` lần thử độc lập | Nhị thức | `n` cố định, cùng `p`, độc lập |
| Số thành công khi lấy mẫu không hoàn lại từ quần thể hữu hạn | Siêu bội | Biết `N`, `K`, `n`; không hoàn lại |
| Số thất bại trước thành công đầu tiên | Hình học | Thử độc lập, xác suất thành công không đổi |
| Số thất bại trước thành công thứ `r` | Nhị thức âm | Thử độc lập, xác suất thành công không đổi |
| Số sự kiện trong khoảng cố định | Poisson | Tốc độ ổn định, độc lập trên khoảng rời nhau |
| Thời gian chờ đến sự kiện đầu tiên trong Poisson | Mũ | Quá trình Poisson đồng nhất |
| Thời gian chờ đến sự kiện thứ `r` trong Poisson | Gamma | Quá trình Poisson đồng nhất |
| Thời gian đến hỏng với nguy cơ thay đổi theo tuổi | Weibull | Cơ chế nguy cơ phù hợp với shape |
| Giá trị chọn đều trên một khoảng | Đều | Mọi vị trí trong khoảng có mật độ bằng nhau |
| Tổng nhiều tác động nhỏ | Chuẩn hoặc xấp xỉ chuẩn | Điều kiện độc lập, phương sai hữu hạn và không bị một thành phần chi phối |
| Tích nhiều hệ số dương | Lognormal có thể phù hợp | Logarit có cơ chế gần tổng các tác động |
| Tỷ lệ hoặc xác suất liên tục trong `(0,1)` | Beta | Không có khối xác suất tại 0 hoặc 1 nếu dùng beta chuẩn |

Bảng này là bản đồ định hướng. Một cơ chế có thể cần mô hình phức tạp hơn nếu giả thiết cơ bản không được thỏa mãn.

## 9. Một số phép cộng và kết hợp phân phối hữu ích

Hiểu cơ chế của từng thành phần còn giúp chọn phân phối cho tổng hoặc trung bình.

### Tổng các biến Bernoulli độc lập cùng xác suất

Nếu `X₁,...,Xₙ` độc lập và cùng có phân phối Bernoulli(`p`), thì:

\[
X_1+\cdots+X_n\sim Binomial(n,p).
\]

### Tổng các biến Poisson độc lập

Nếu `Xᵢ∼Poisson(λᵢ)` độc lập, thì:

\[
\sum_iX_i\sim Poisson\left(\sum_i\lambda_i\right).
\]

### Tổng các biến chuẩn độc lập

Nếu `Xᵢ∼N(μᵢ,σᵢ²)` độc lập, thì:

\[
\sum_iX_i\sim N\left(\sum_i\mu_i,\sum_i\sigma_i^2\right).
\]

Tính độc lập là giả thiết quan trọng trong các công thức tổng phương sai. Nếu các biến phụ thuộc, cần tính thêm hiệp phương sai hoặc dùng mô hình chung.

## 10. Ví dụ lựa chọn mô hình: số yêu cầu đến máy chủ

Một máy chủ ghi nhận số yêu cầu đến trong từng khoảng một phút. Ta muốn mô hình hóa số yêu cầu `N` trong một phút.

**Bước 1 — Xác định đại lượng:** `N` là số đếm không âm, nên mô hình phải có hỗ trợ `0,1,2,...`.

**Bước 2 — Xác định cơ chế:** giả sử các yêu cầu đến độc lập, tốc độ trung bình gần ổn định trong khoảng quan sát và xác suất có nhiều yêu cầu trong một khoảng cực ngắn là rất nhỏ.

**Bước 3 — Chọn mô hình:** quá trình Poisson đồng nhất là mô hình tự nhiên. Nếu tốc độ trung bình là 12 yêu cầu mỗi phút, ta đặt:

\[
N\sim Poisson(12).
\]

Khi đó:

\[
E[N]=12,\qquad Var(N)=12.
\]

Xác suất không có yêu cầu trong một phút là:

\[
P(N=0)=e^{-12}.
\]

**Bước 4 — Kiểm tra giả thiết:** nếu lưu lượng tăng mạnh vào giờ cao điểm, các phút có tốc độ khác nhau. Ta có thể phân tích theo khung giờ hoặc dùng tốc độ biến thiên theo thời gian `λ(t)`. Nếu phương sai đếm lớn hơn trung bình đáng kể, có thể có dị biệt tốc độ giữa các phút, phụ thuộc hoặc quá phân tán; Poisson đơn giản cần được xem xét lại.

Điểm quan trọng là Poisson được chọn vì cơ chế sự kiện, không chỉ vì dữ liệu là số đếm.

## 11. Ví dụ lựa chọn mô hình: kiểm tra sản phẩm từ lô hàng

Một lô có `N=200` sản phẩm, trong đó có `K=12` sản phẩm lỗi. Bộ phận kiểm tra lấy ngẫu nhiên `n=20` sản phẩm không hoàn lại và đếm số sản phẩm lỗi `X`.

Vì số sản phẩm lỗi trong quần thể là cố định và việc lấy mẫu không hoàn lại, mô hình chính xác là:

\[
X\sim Hypergeometric(200,12,20).
\]

Kỳ vọng:

\[
E[X]=20\cdot\frac{12}{200}=1.2.
\]

Nếu thay bằng nhị thức với `p=12/200=0.06`, ta có mô hình xấp xỉ khi tỷ lệ lấy mẫu nhỏ. Ở đây lấy 10% quần thể, việc lấy không hoàn lại có thể tạo khác biệt; mô hình siêu bội giữ chính xác cơ chế lấy mẫu.

Nếu sau mỗi lần rút ta trả sản phẩm về lô và trộn đều trước lần tiếp theo, các lần rút có thể gần độc lập với xác suất lỗi 0.06, khi đó mô hình nhị thức phù hợp hơn.

## 12. Ví dụ lựa chọn mô hình: thời gian phản hồi

Giả sử hệ thống có thời gian phản hồi `T>0`. Chỉ biết thời gian dương chưa đủ để chọn phân phối.

- Nếu thời gian là chờ đến yêu cầu tiếp theo trong một quá trình đến có tốc độ không đổi, phân phối mũ là ứng viên tự nhiên.
- Nếu thời gian là tổng của nhiều giai đoạn chờ độc lập có phân phối mũ cùng tốc độ, phân phối gamma có thể phù hợp.
- Nếu thời gian đến lỗi phụ thuộc tuổi thiết bị và nguy cơ tăng theo thời gian, Weibull với shape lớn hơn 1 có thể phù hợp.
- Nếu thời gian phản hồi chịu tác động nhân từ nhiều yếu tố và logarit của nó gần chuẩn, lognormal có thể phù hợp.
- Nếu thời gian là tổng nhiều nhiễu cộng nhỏ quanh một mức nền, phân phối chuẩn có thể là xấp xỉ, nhưng cần kiểm tra vì chuẩn cho phép giá trị âm.

Ta cần hiểu hệ thống tạo thời gian như thế nào trước khi so sánh độ phù hợp của các phân phối.

## 13. Khi cơ chế đơn giản không còn phù hợp

Trong dữ liệu thực, các giả thiết lý tưởng có thể bị vi phạm. Một số dấu hiệu thường gặp:

### Quá phân tán

Với dữ liệu đếm, Poisson cơ bản có:

\[
E[X]=Var(X)=\lambda.
\]

Nếu phương sai quan sát lớn hơn trung bình đáng kể, có thể có dị biệt cường độ giữa các nhóm hoặc khoảng thời gian, sự kiện phụ thuộc hoặc một cơ chế tạo biến thiên bổ sung. Phân phối nhị thức âm thường được dùng để mô hình hóa số đếm quá phân tán, nhưng cần kiểm tra nguyên nhân thay vì tự động đổi mô hình.

### Nhiều số 0 hơn dự kiến

Nếu dữ liệu có nhiều số 0 hơn mức mô hình Poisson hoặc nhị thức dự đoán, có thể tồn tại hai cơ chế: một nhóm không có khả năng phát sinh sự kiện và nhóm còn lại có thể phát sinh. Mô hình zero-inflated hoặc hurdle có thể phù hợp nếu cơ chế hai giai đoạn được biện minh.

### Dị biệt giữa các nhóm

Nếu các máy chủ, người dùng hoặc ngày quan sát có tốc độ khác nhau, gộp tất cả vào một phân phối với một tham số chung có thể tạo quá phân tán. Có thể phân tầng, thêm biến giải thích hoặc dùng mô hình phân cấp.

### Phụ thuộc theo thời gian

Nếu một sự kiện làm tăng hoặc giảm khả năng xuất hiện sự kiện tiếp theo, giả thiết độc lập của Bernoulli hoặc Poisson có thể không đúng. Cần xem xét mô hình chuỗi thời gian, quá trình điểm có tự kích thích hoặc mô hình phụ thuộc phù hợp.

### Dữ liệu kiểm duyệt và cắt cụt

- **Kiểm duyệt (censoring):** thời gian thực sự đến sự kiện chưa được quan sát đầy đủ, ví dụ kết thúc theo dõi khi đối tượng chưa hỏng. Không được coi thời điểm kết thúc theo dõi là thời gian hỏng chính xác.
- **Cắt cụt (truncation):** một số đối tượng không xuất hiện trong dữ liệu vì chỉ quan sát khi giá trị nằm trong một miền nhất định.

Đây là cơ chế quan sát dữ liệu. Ta cần đưa nó vào hàm hợp lý hoặc mô hình quan sát; chỉ đổi sang một phân phối khác thường không giải quyết được vấn đề.

## 14. Cơ chế sinh dữ liệu và khớp phân phối là hai bước khác nhau

**Chọn họ phân phối** dựa trên cơ chế là quyết định mô hình hóa: tại sao Bernoulli, Poisson, chuẩn hoặc Weibull có thể mô tả đại lượng đang xét?

**Ước lượng tham số** là bước dùng dữ liệu để xác định giá trị như `p`, `λ`, `μ`, `σ` hoặc các tham số shape/scale.

Ví dụ, nếu cơ chế là số sự kiện Poisson trong các khoảng thời gian bằng nhau, ta chọn họ Poisson trước. Với các quan sát độc lập `X₁,...,Xₙ`, ước lượng hợp lý cực đại của `λ` là trung bình mẫu:

\[
\widehat\lambda=\overline X
=\frac1n\sum_{i=1}^nX_i.
\]

Việc `\widehat\lambda` có giá trị nào không làm thay đổi lý do cơ chế Poisson được chọn. Ngược lại, một histogram có vẻ giống Poisson không chứng minh quá trình sinh dữ liệu thật sự là Poisson.

## 15. Kiểm tra lựa chọn phân phối sau khi xây dựng mô hình

Sau khi chọn phân phối, cần kiểm tra mô hình có hợp lý với dữ liệu và mục tiêu sử dụng hay không.

### 15.1. Miền hỗ trợ

Kiểm tra phân phối có cho phép các giá trị mà cơ chế không thể tạo ra không:

- Số lỗi không thể âm và thường là số nguyên.
- Tỷ lệ thông thường nằm trong `[0,1]`.
- Thời gian chờ không âm.
- Một biến đo quanh mức trung bình có thể nhận cả giá trị âm và dương.

Nếu mô hình gán xác suất dương cho các giá trị bất khả thi, cần giải thích xấp xỉ hoặc chọn mô hình khác.

### 15.2. Trung bình và phương sai

So sánh trung bình và phương sai quan sát với quan hệ mà mô hình dự đoán. Ví dụ:

- Poisson cơ bản dự đoán trung bình bằng phương sai.
- Nhị thức dự đoán `np` và `np(1−p)`.
- Mũ dự đoán trung bình `1/λ` và phương sai `1/λ²`.
- Chuẩn được xác định bởi `μ` và `σ²`.

Khác biệt lớn có thể chỉ ra mô hình sai, tham số thay đổi, dữ liệu phụ thuộc hoặc có ngoại lệ.

### 15.3. Hình dạng và xác suất đuôi

Histogram và biểu đồ mật độ giúp phát hiện lệch, nhiều đỉnh hoặc đuôi dài. Tuy nhiên, hình dạng chỉ là bằng chứng mô tả. Cần kiểm tra thêm xác suất ở vùng đuôi vì các rủi ro hiếm có thể quan trọng hơn phần trung tâm, chẳng hạn thời gian phản hồi rất lớn hoặc số lỗi vượt ngưỡng.

### 15.4. Kiểm tra dự báo và mô phỏng

Có thể mô phỏng dữ liệu từ mô hình đã chọn rồi so sánh các thống kê với dữ liệu thực:

- Trung bình, phương sai và các phân vị.
- Tỷ lệ số 0 hoặc các giá trị cực trị.
- Số lần vượt ngưỡng vận hành.
- Mẫu phụ thuộc theo thời gian hoặc theo nhóm.

Nếu mô hình không tái tạo được những đặc điểm quan trọng, cần xem lại cơ chế hoặc cấu trúc mô hình.

## 16. Quy trình chọn phân phối

Khi mô hình hóa một đại lượng ngẫu nhiên, hãy thực hiện:

1. **Mô tả đại lượng:** ghi rõ đơn vị, cách đo và ý nghĩa của một quan sát.
2. **Xác định miền giá trị:** số nguyên, không âm, trong `[0,1]`, hay liên tục trên trục số.
3. **Mô tả cơ chế:** số lần thử cố định, lấy mẫu không hoàn lại, số sự kiện theo thời gian, thời gian chờ, tổng tác động hay tích các yếu tố.
4. **Kiểm tra phụ thuộc:** các lần thử có độc lập không; tốc độ hoặc xác suất có ổn định không; có khác biệt giữa nhóm không.
5. **Chọn họ phân phối:** dùng cơ chế làm căn cứ, sau đó xác định tham số.
6. **Nêu giả thiết:** liệt kê các điều kiện mà mô hình cần.
7. **Ước lượng tham số:** dùng dữ liệu hoặc thông tin hệ thống để ước lượng tham số thích hợp.
8. **Kiểm tra mô hình:** so sánh miền hỗ trợ, moment, hình dạng, xác suất đuôi và mô phỏng.
9. **Kiểm tra cơ chế quan sát:** xem có kiểm duyệt, cắt cụt, làm tròn, bỏ sót hoặc nhiều giai đoạn ghi nhận không.
10. **Báo cáo giới hạn:** nêu trường hợp mô hình có thể không còn phù hợp và tác động đến kết luận.

Trước khi kết luận, hãy tự hỏi:

- Mô hình có xuất phát từ cơ chế sinh dữ liệu hay chỉ từ hình dạng biểu đồ?
- Số lần thử hoặc khoảng quan sát có được cố định không?
- Có lấy mẫu không hoàn lại hoặc có phụ thuộc không?
- Xác suất/tốc độ có ổn định giữa các lần và các nhóm không?
- Phân phối có miền hỗ trợ phù hợp với đại lượng không?
- Trung bình, phương sai và xác suất đuôi có hợp lý không?
- Quá trình quan sát có làm mất hoặc biến đổi một phần dữ liệu không?

## 17. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Chọn phân phối chỉ vì histogram có hình dạng quen thuộc | Nhiều cơ chế khác nhau có thể tạo hình dạng gần giống nhau | Bắt đầu từ cách tạo dữ liệu và kiểm tra giả thiết |
| Dùng nhị thức cho lấy mẫu không hoàn lại | Các lần rút phụ thuộc nhau trong quần thể hữu hạn | Dùng siêu bội hoặc chứng minh xấp xỉ nhị thức hợp lý |
| Dùng Poisson cho mọi dữ liệu đếm | Poisson cơ bản yêu cầu tốc độ ổn định và cấu trúc độc lập phù hợp | Kiểm tra quá phân tán, dị biệt và phụ thuộc |
| Nhầm số lần thử với số lần thất bại | Hình học và nhị thức âm có nhiều quy ước đếm | Nêu rõ biến đếm trước hay sau thành công |
| Dùng mũ cho mọi thời gian dương | Mũ giả định nguy cơ không đổi | Kiểm tra cơ chế chờ và tỷ lệ nguy cơ; cân nhắc gamma hoặc Weibull |
| Dùng chuẩn cho biến bị chặn hoặc không âm mà không xét phần âm | Chuẩn có hỗ trợ toàn trục số | Kiểm tra xác suất ngoài miền hợp lệ và cân nhắc mô hình khác |
| Dùng beta cho số thành công trên số lần thử | Beta mô tả tỷ lệ liên tục hoặc tham số xác suất; số thành công là dữ liệu đếm | Dùng nhị thức cho số đếm; dùng beta cho tỷ lệ nền chưa biết khi phù hợp |
| Bỏ qua tham số thay đổi theo thời gian | Một phân phối đồng nhất có thể che giấu xu hướng | Phân tầng hoặc mô hình hóa tham số biến thiên |
| Coi dữ liệu kiểm duyệt là quan sát chính xác | Thời điểm sự kiện thực tế chưa được biết | Dùng phương pháp xử lý kiểm duyệt trong mô hình hợp lý |
| Cho rằng khớp tốt chứng minh cơ chế đúng | Nhiều mô hình có thể khớp dữ liệu quan sát tương tự | Kết hợp kiến thức miền, thiết kế đo và kiểm tra ngoài mẫu |

## 18. Ghi nhớ

- Chọn phân phối từ cơ chế sinh dữ liệu, miền giá trị và cách quan sát; không chỉ dựa vào hình dạng histogram.
- Bernoulli mô tả một phép thử hai kết quả; nhị thức đếm thành công trong số lần thử cố định và độc lập.
- Siêu bội phù hợp với lấy mẫu không hoàn lại từ quần thể hữu hạn.
- Hình học đếm số thất bại đến thành công đầu tiên; nhị thức âm đếm số thất bại đến thành công thứ `r`.
- Poisson mô tả số sự kiện trong khoảng khi tốc độ và cấu trúc độc lập phù hợp; mũ mô tả thời gian chờ đầu tiên trong quá trình Poisson đồng nhất.
- Gamma mô tả thời gian chờ đến nhiều sự kiện Poisson; Weibull linh hoạt cho thời gian sống với nguy cơ thay đổi.
- Đều cần mật độ không đổi trên khoảng; chuẩn thường gắn với tổng tác động cộng; lognormal thường gắn với tác động nhân; beta mô tả tỷ lệ liên tục trong `(0,1)`.
- Chọn họ phân phối và ước lượng tham số là hai quyết định khác nhau.
- Quá phân tán, nhiều số 0, dị biệt, phụ thuộc, kiểm duyệt và cắt cụt có thể yêu cầu mô hình mở rộng.
- Luôn kiểm tra miền hỗ trợ, moment, xác suất đuôi, giả thiết và khả năng dự báo của mô hình.
