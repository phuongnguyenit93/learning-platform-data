# Các phân phối Bernoulli, nhị thức, Gaussian và Poisson

Giả sử bạn đang xây dựng một hệ thống hỗ trợ vận hành: dự đoán **một giao dịch có gian lận hay không**, đếm **bao nhiêu giao dịch gian lận trong 100 giao dịch**, dự đoán **thời gian xử lý một yêu cầu**, và ước lượng **số yêu cầu đến trong một giờ**. Cả bốn câu hỏi đều liên quan đến xác suất, nhưng chúng đòi hỏi **những phân phối khác nhau** vì kết quả cần dự đoán có dạng khác nhau.

Trong chương **Toán học nền tảng** của module **AI_MACHINE_LEARNING**, bốn phân phối Bernoulli, nhị thức (Binomial), Gaussian (Normal) và Poisson giúp chúng ta biến bài toán thực tế thành biến ngẫu nhiên có thể mô hình hóa. Chúng cũng là nền tảng để chuẩn bị dữ liệu, chọn đặc trưng, thiết kế hàm mất mát, huấn luyện và so sánh các mô hình học máy cổ điển, cũng như phân tích sai số và khả năng khái quát hóa. Đây là những công cụ hỗ trợ ra quyết định; không phải dữ liệu nào cũng tự động tuân theo các phân phối này.

Sau bài học, bạn có thể:

- Phân biệt biến ngẫu nhiên rời rạc và liên tục, PMF và PDF, tham số và dữ liệu quan sát.
- Viết công thức, tính kỳ vọng, phương sai và xác suất trong bốn phân phối.
- Nhận biết các điều kiện cần khi chọn Bernoulli, Binomial, Gaussian hoặc Poisson.
- Giải thích mối quan hệ Bernoulli → Binomial, gần đúng Binomial → Poisson và các gần đúng Gaussian.
- Kết nối phân phối với Logistic Regression, Naive Bayes, hồi quy tuyến tính và Poisson Regression.
- Kiểm tra giả định trên dữ liệu thực, diễn giải giới hạn và tránh chọn mô hình chỉ từ một con số.

## 1. Trước hết: ta đang mô hình hóa đại lượng nào?

**Biến ngẫu nhiên** $X$ gán một giá trị số cho kết quả của một hiện tượng chưa biết chắc. Ví dụ, $X=1$ nếu khách hàng rời bỏ dịch vụ và $X=0$ nếu không; hoặc $X$ là số yêu cầu đến trong 10 phút.

Hai kiểu biến quan trọng:

| Kiểu biến | Ví dụ | Cách biểu diễn xác suất |
| --- | --- | --- |
| **Rời rạc** | Cờ 0/1; số lỗi; số lượt truy cập | **Hàm khối xác suất (PMF)**: $P(X=k)$, tổng các giá trị bằng 1 |
| **Liên tục** | Sai số đo nhiệt độ; thời gian phản hồi; chiều cao | **Hàm mật độ xác suất (PDF)**: $f(x)$, diện tích dưới đường cong trên toàn trục bằng 1 |

Với biến liên tục, **mật độ tại một điểm không phải xác suất tại điểm đó**. Ta tính xác suất trên một khoảng:

$$
P(a\le X\le b)=\int_a^b f(x)\,dx,\qquad P(X=a)=0
$$

Hãy phân biệt:

- **Tham số** của một phân phối: chẳng hạn $p$ là xác suất thành công, $\lambda$ là số sự kiện kỳ vọng trong một khoảng, $\mu$ là trung bình và $\sigma$ là độ lệch chuẩn.
- **Quan sát**: chẳng hạn dữ liệu thực có 7 giao dịch gian lận trong 50 giao dịch; con số quan sát có thể khác kỳ vọng.
- **Kỳ vọng** $E[X]$: giá trị trung bình lý thuyết nếu quá trình được lặp lại nhiều lần dưới cùng điều kiện.
- **Phương sai** $\operatorname{Var}(X)=E[(X-E[X])^2]$: mức dao động bình phương quanh kỳ vọng. **Độ lệch chuẩn** $\sqrt{\operatorname{Var}(X)}$ có cùng đơn vị với $X$.

Với bài toán dự đoán có đặc trưng $\mathbf{x}$, ta thường quan tâm phân phối **có điều kiện** $P(Y\mid\mathbf{x})$: ví dụ xác suất rời bỏ khác nhau giữa các khách hàng. Đây là lý do cùng một họ phân phối có thể có tham số thay đổi theo từng quan sát.

## 2. Bernoulli — một phép thử có hai kết quả

### 2.1. Định nghĩa và công thức

Nếu $X$ nhận đúng hai giá trị $0$ hoặc $1$, với $P(X=1)=p$ và $P(X=0)=1-p$, ta viết:

$$
X\sim\operatorname{Bernoulli}(p),\quad 0\le p\le1.
$$

Hàm khối xác suất là:

$$
P(X=x)=p^x(1-p)^{1-x},\quad x\in\{0,1\}.
$$

Kỳ vọng và phương sai:

$$
E[X]=p,\qquad\operatorname{Var}(X)=p(1-p).
$$

Đơn vị của $p$ là **xác suất, không phải số sự kiện**. Phương sai lớn nhất bằng $0{,}25$ tại $p=0{,}5$, và bằng 0 tại $p=0$ hoặc $p=1$.

**Ví dụ.** Nếu một giao dịch có xác suất gian lận $p=0{,}2$:

| $x$ | Diễn giải | $P(X=x)$ |
| ---: | --- | ---: |
| 0 | Không gian lận | $0{,}8$ |
| 1 | Gian lận | $0{,}2$ |

Khi đó $E[X]=0{,}2$ và $\operatorname{Var}(X)=0{,}2\times0{,}8=0{,}16$. **Kỳ vọng 0,2 không có nghĩa một giao dịch có 0,2 lần gian lận**; đó là tỷ lệ thành công về dài hạn của các phép thử cùng xác suất.

### 2.2. Từ dữ liệu sang tham số

Cho các quan sát $x_1,\ldots,x_n\in\{0,1\}$ độc lập, cùng xác suất $p$. **Likelihood** (độ hợp lý của dữ liệu dưới tham số $p$) là:

$$
L(p)=\prod_{i=1}^n p^{x_i}(1-p)^{1-x_i}.
$$

Lấy log giúp biến tích thành tổng:

$$
\ell(p)=\sum_{i=1}^n\left[x_i\log p+(1-x_i)\log(1-p)\right].
$$

Ước lượng hợp lý cực đại (MLE) là **tỷ lệ số lần xảy ra kết quả 1**:

$$
\widehat p=\frac{\sum_i x_i}{n}.
$$

Nếu có 3 giao dịch gian lận trong 10 giao dịch và tạm chấp nhận giả định các phép thử có cùng xác suất, $\widehat p=3/10=0{,}3$. Đây là **ước lượng**, không phải bảo đảm rằng xác suất thực đúng bằng 30%. Với mẫu ít hoặc các quan sát phụ thuộc, cần đặc biệt thận trọng.

### 2.3. Liên hệ học máy

**Logistic Regression** dự đoán một tham số Bernoulli riêng cho từng bộ đặc trưng:

$$
P(Y=1\mid\mathbf{x})=p(\mathbf{x})
=\sigma(\mathbf{w}^{\mathsf T}\mathbf{x}+b),\qquad
\sigma(z)=\frac{1}{1+e^{-z}}.
$$

Khi tối đa hóa log-likelihood Bernoulli theo dữ liệu gán nhãn, ta tương đương tối thiểu hóa **binary cross-entropy (log loss)**:

$$
\operatorname{BCE}(y,p)=-[y\log p+(1-y)\log(1-p)].
$$

Giá trị $p$ là xác suất dự đoán; việc chuyển thành quyết định 0/1 bằng ngưỡng (ví dụ $0{,}5$) là **bước khác**, có thể cần điều chỉnh theo chi phí bỏ sót và cảnh báo nhầm. Một mô hình có thể dự đoán đúng nhãn phần lớn thời gian nhưng vẫn có xác suất **kém hiệu chỉnh** (*poorly calibrated*).

**Bernoulli Naive Bayes** cũng dùng biến Bernoulli để mô tả **đặc trưng nhị phân** (ví dụ từ khóa có xuất hiện hay không) theo từng lớp; mô hình giả định các đặc trưng độc lập có điều kiện khi biết lớp. Giả định này khác với việc các bản ghi người dùng độc lập với nhau.

## 3. Nhị thức (Binomial) — đếm kết quả 1 trong $n$ phép thử

### 3.1. Từ Bernoulli đến Binomial

Giả sử $X_1,\ldots,X_n$ là **$n$ phép thử Bernoulli độc lập**, mỗi phép thử cùng xác suất thành công $p$. Số lần thành công:

$$
K=X_1+\cdots+X_n\sim\operatorname{Binomial}(n,p).
$$

Khi đó, với $k=0,1,\ldots,n$:

$$
P(K=k)=\binom nk p^k(1-p)^{n-k},
\qquad \binom nk=\frac{n!}{k!(n-k)!}.
$$

Hệ số $\binom nk$ đếm số cách sắp xếp $k$ lần thành công trong $n$ phép thử. Kỳ vọng và phương sai:

$$
E[K]=np,\qquad \operatorname{Var}(K)=np(1-p).
$$

**Để nhận diện đúng Binomial**, cần trả lời được: số phép thử $n$ có cố định trước không; mỗi phép thử có đúng hai kết quả không; xác suất $p$ có giữ nguyên không; các kết quả có đủ độc lập không? Nếu một khách hàng có nhiều lần đăng nhập liên quan nhau, ta không được tự động coi tất cả các lần đăng nhập là độc lập.

### 3.2. Ví dụ tính tay

Chọn ngẫu nhiên **10 giao dịch độc lập**, mỗi giao dịch có xác suất gian lận $p=0{,}2$ theo mô hình giả định. Gọi $K$ là số giao dịch gian lận.

Xác suất **chính xác 2** giao dịch gian lận:

$$
\begin{aligned}
P(K=2)
&=\binom{10}{2}(0{,}2)^2(0{,}8)^8\\
&=45\times0{,}04\times0{,}16777216\\
&\approx0{,}30199\quad\text{(30,20%)}.
\end{aligned}
$$

Xác suất **ít nhất 1** giao dịch gian lận dễ tính qua biến cố bù:

$$
P(K\ge1)=1-P(K=0)=1-(0{,}8)^{10}
\approx0{,}89263\quad\text{(89,26%)}.
$$

Kỳ vọng $E[K]=10\times0{,}2=2$ giao dịch; phương sai $10\times0{,}2\times0{,}8=1{,}6$; độ lệch chuẩn $\sqrt{1{,}6}\approx1{,}265$ giao dịch. **Kỳ vọng bằng 2 không có nghĩa $K$ luôn bằng 2**, và cũng không có nghĩa xác suất $K=2$ bằng 100%.

### 3.3. Khi nào dùng và khi nào không?

Phân phối nhị thức phù hợp để mô hình hóa số khách hàng chấp nhận đề nghị trong **một nhóm $n$ khách hàng đã định**, nếu điều kiện xác suất thành công và tính độc lập hợp lý. Tỷ lệ thành công quan sát là $\widehat p=K/n$, với:

$$
E[K/n]=p,\qquad\operatorname{Var}(K/n)=\frac{p(1-p)}{n}.
$$

Kết quả trên giả định $n$ phép thử Bernoulli độc lập cùng $p$. **Không dùng trực tiếp** công thức này nếu khách hàng bị ảnh hưởng lẫn nhau, có mức xác suất rất khác nhau hoặc nhóm mẫu được chọn có thiên lệch. Nếu các xác suất khác nhau $p_i$ nhưng các phép thử vẫn độc lập, tổng có phân phối **Poisson-binomial**, không phải Binomial thông thường.

Nếu lấy mẫu **không hoàn lại** từ một quần thể hữu hạn với số phần tử dương đã biết, mô hình phù hợp có thể là **siêu bội (Hypergeometric)**; không nên mặc nhiên dùng Binomial.

## 4. Poisson — đếm sự kiện theo khoảng thời gian hoặc không gian

### 4.1. Định nghĩa

Gọi $N$ là số sự kiện xảy ra trong một khoảng quan sát cố định. Khi các sự kiện xuất hiện theo một quá trình có **cường độ trung bình ổn định**, các khoảng không giao nhau có số đếm độc lập, và sự kiện xuất hiện đơn lẻ trong khoảng rất ngắn, mô hình **Poisson** thường là điểm xuất phát:

$$
N\sim\operatorname{Poisson}(\lambda),\qquad \lambda\ge0,
$$

$$
P(N=k)=e^{-\lambda}\frac{\lambda^k}{k!},
\quad k=0,1,2,\ldots
$$

Trong đó $\lambda$ là **số sự kiện kỳ vọng trong đúng khoảng quan sát**, không phải xác suất. Với Poisson:

$$
E[N]=\lambda,\qquad\operatorname{Var}(N)=\lambda.
$$

Tính chất “trung bình bằng phương sai” rất quan trọng khi kiểm tra xem một mô hình Poisson có quá đơn giản so với dữ liệu thực hay không. $\lambda=0$ là trường hợp suy biến với $P(N=0)=1$.

### 4.2. Tốc độ và độ dài khoảng quan sát

Nếu số yêu cầu đến có **tốc độ trung bình** $r=3$ yêu cầu/giờ và tốc độ ổn định theo giả định, trong khoảng $t$ giờ ta có $\lambda=rt$. Với $t=1$ giờ:

$$
P(N=5)=e^{-3}\frac{3^5}{5!}
\approx0{,}10082\quad\text{(10,08%)}.
$$

Xác suất có **ít nhất một** yêu cầu trong một giờ:

$$
P(N\ge1)=1-e^{-3}\approx0{,}95021\quad\text{(95,02%)}.
$$

Trong **30 phút**, khoảng quan sát là $0{,}5$ giờ nên $\lambda=3\times0{,}5=1{,}5$:

$$
P(N=0\text{ trong 30 phút})=e^{-1{,}5}
\approx0{,}22313\quad\text{(22,31%)}.
$$

Không được giữ nguyên $\lambda=3$ khi thay đổi khoảng từ 1 giờ sang 30 phút. Khi so nhiều nhóm có **thời lượng quan sát hoặc quy mô tiếp xúc khác nhau**, phải dùng cường độ (*rate*) hoặc điều chỉnh cho **exposure**.

### 4.3. Liên hệ với Binomial và với học máy

Nếu $n$ rất lớn và $p$ rất nhỏ, trong khi $\lambda=np$ giữ ở mức hữu hạn, thì:

$$
\operatorname{Binomial}(n,p)\ \approx\
\operatorname{Poisson}(\lambda=np).
$$

Đây là **phép gần đúng cho sự kiện hiếm**, không có nghĩa hai phân phối bằng nhau ở mọi $n,p$. Ví dụ $n=1000$, $p=0{,}002$ cho $\lambda=2$, ta có:

$$
P_{\text{Binomial}}(K=0)=(0{,}998)^{1000}\approx0{,}13506,
\quad
P_{\text{Poisson}}(N=0)=e^{-2}\approx0{,}13534.
$$

**Poisson Regression** là mô hình hồi quy cho **số đếm**. Với các đặc trưng $\mathbf{x}_i$, số sự kiện kỳ vọng có thể được mô hình hóa:

$$
\log\lambda_i=\mathbf{w}^{\mathsf T}\mathbf{x}_i+b.
$$

Nếu mỗi hàng được quan sát trong thời gian $t_i>0$ khác nhau, dạng hay dùng là:

$$
\log\lambda_i=\log t_i+\mathbf{w}^{\mathsf T}\mathbf{x}_i+b.
$$

$\log t_i$ gọi là **offset**: nó giúp mô hình dự đoán **tốc độ** sự kiện thay vì đánh đồng một giờ quan sát với tám giờ quan sát. Kỹ thuật tương tự áp dụng với lượng tiếp xúc khác, chẳng hạn số khách ghé cửa hàng.

### 4.4. Giới hạn của giả định Poisson

- **Quá phân tán (*overdispersion*)**: nếu phương sai đếm lớn hơn trung bình rõ rệt, Poisson thông thường có thể đánh giá quá thấp độ bất định. Khi phù hợp, cân nhắc Negative Binomial Regression hoặc cấu trúc phân tán khác.
- **Nhiều số 0** hơn mô hình dự kiến: cần phân tích nguyên nhân; có thể cần mô hình hai giai đoạn hay zero-inflated, nhưng số 0 nhiều một mình chưa chứng minh cần mô hình đó.
- **Cường độ thay đổi theo thời gian**: số yêu cầu giờ cao điểm khác ban đêm. Có thể đưa thời gian vào đặc trưng, chia giai đoạn hoặc dùng quá trình Poisson không đồng nhất.
- **Sự kiện đến theo cụm hoặc phụ thuộc nhau**: một lỗi hệ thống có thể tạo nhiều cảnh báo liên tiếp; số đếm ở các khoảng không còn độc lập theo giả định ban đầu.

Trong **quá trình Poisson đồng nhất**, thời gian chờ tới sự kiện kế tiếp có phân phối mũ (*Exponential*); đây là một mối liên hệ khác giữa số đếm và thời gian, nhưng không được suy ra khi dữ liệu vi phạm các giả định về quá trình.

## 5. Gaussian (Normal) — mô hình hóa biến liên tục quanh một trung tâm

### 5.1. Định nghĩa và ý nghĩa tham số

Gaussian thích hợp làm mô hình ban đầu cho đại lượng liên tục có phân bố đối xứng hình chuông quanh một giá trị trung tâm:

$$
X\sim\mathcal N(\mu,\sigma^2),\qquad
\mu\in\mathbb R,\ \sigma>0.
$$

Hàm **mật độ**, không phải PMF, là:

$$
f(x)=\frac{1}{\sigma\sqrt{2\pi}}\,
\exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right).
$$

Ở đây $E[X]=\mu$ và $\operatorname{Var}(X)=\sigma^2$. Độ lệch chuẩn $\sigma$ cùng đơn vị với $X$; phương sai $\sigma^2$ có đơn vị bình phương. Đường cong đối xứng quanh $\mu$ và trải dài trên toàn trục số thực, kể cả các giá trị âm.

Với Gaussian liên tục:

$$
P(X=120)=0
$$

dù $f(120)$ có thể lớn hơn 0. Muốn tính “khả năng kết quả gần 120”, phải xác định một **khoảng**, ví dụ $P(119{,}5\le X\le120{,}5)$ theo đơn vị đo.

### 5.2. Chuẩn hóa và xác suất trong khoảng

Biến đổi điểm số thành **z-score**:

$$
Z=\frac{X-\mu}{\sigma}\sim\mathcal N(0,1).
$$

Gọi $\Phi(z)=P(Z\le z)$ là hàm phân phối tích lũy (*CDF*) chuẩn tắc. Khi đó:

$$
P(a\le X\le b)
=\Phi\left(\frac{b-\mu}{\sigma}\right)
-\Phi\left(\frac{a-\mu}{\sigma}\right).
$$

**Ví dụ.** Giả sử một phép đo có $X\sim\mathcal N(100,15^2)$ (đơn vị đo tùy bài toán, giả sử là điểm). Ta có:

- $P(85\le X\le115)=P(-1\le Z\le1)\approx0{,}6827$ (68,27%).
- $P(X>130)=P(Z>2)\approx0{,}0228$ (2,28%).
- $P(X=130)=0$: giá trị tại đúng một điểm không có xác suất dương trong mô hình liên tục.

Quy tắc nhớ cho **Gaussian lý tưởng**: khoảng $\mu\pm\sigma$ chứa xấp xỉ **68,3%**, $\mu\pm2\sigma$ chứa **95,4%**, và $\mu\pm3\sigma$ chứa **99,7%** xác suất. Không áp dụng máy móc quy tắc này nếu dữ liệu lệch, có đuôi dày hoặc không có dạng gần chuẩn.

### 5.3. Ước lượng trung bình và phương sai

Với $n$ quan sát độc lập cùng phân phối Gaussian và chưa biết cả $\mu,\sigma^2$:

$$
\widehat\mu=\bar x=\frac1n\sum_{i=1}^n x_i,
\qquad
\widehat{\sigma^2}_{\mathrm{MLE}}
=\frac1n\sum_{i=1}^n(x_i-\bar x)^2.
$$

Phương sai mẫu **không chệch** thường dùng mẫu số $n-1$ (với $n>1$), còn công thức MLE dùng $n$. Ví dụ các giá trị $2,4,6$ có trung bình 4 và tổng bình phương sai lệch $8$: MLE phương sai là $8/3\approx2{,}67$, phương sai mẫu không chệch là $8/2=4$. Nói “phương sai mẫu” mà không nêu quy ước đôi khi tạo ra sai khác khi kiểm tra kết quả.

### 5.4. Liên hệ các mô hình học máy cổ điển

- **Gaussian Naive Bayes** giả định mỗi đặc trưng số, sau khi đã biết lớp, xấp xỉ Gaussian với trung bình và phương sai riêng theo lớp; đồng thời giả định các đặc trưng độc lập có điều kiện theo lớp. Không nhất thiết phân phối *gộp chung mọi lớp* phải Gaussian.
- **Hồi quy tuyến tính** với giả định nhiễu $\varepsilon_i\sim\mathcal N(0,\sigma^2)$ độc lập, cùng phương sai và $Y_i=\mathbf{w}^{\mathsf T}\mathbf{x}_i+b+\varepsilon_i$ sẽ dẫn đến tối đa hóa likelihood tương đương tối thiểu hóa **tổng bình phương phần dư (SSE)** khi $\sigma^2$ cố định. Gaussian là giả định về **sai số có điều kiện theo đặc trưng**, không bắt buộc biến mục tiêu gộp chung phải phân phối chuẩn.
- **Phát hiện bất thường** có thể dùng độ lệch so với Gaussian tham chiếu, nhưng xác suất nhỏ dưới mô hình không tự động chứng minh một bản ghi là gian lận; phải kiểm tra chất lượng phân phối nền và chi phí cảnh báo sai.

**Chuẩn hóa đặc trưng** bằng $(x-\bar x)/s$ chỉ thay đổi thang đo; nó **không biến dữ liệu lệch thành Gaussian**. Tương tự, định lý giới hạn trung tâm giải thích vì sao **trung bình mẫu** của nhiều quan sát độc lập (hoặc thỏa những điều kiện phù hợp) có thể gần chuẩn khi kích thước mẫu tăng, chứ không đảm bảo từng quan sát gốc có phân phối chuẩn.

## 6. So sánh bốn phân phối trong một bảng

| Phân phối | Giá trị có thể nhận | Tham số | Kỳ vọng | Phương sai | Tình huống điển hình |
| --- | --- | --- | --- | --- | --- |
| **Bernoulli** | $0,1$ | $p\in[0,1]$ | $p$ | $p(1-p)$ | Một giao dịch có gian lận? |
| **Binomial** | $0,1,\ldots,n$ | $n\in\mathbb N,\ p\in[0,1]$ | $np$ | $np(1-p)$ | Trong 100 giao dịch, bao nhiêu giao dịch gian lận? |
| **Poisson** | $0,1,2,\ldots$ | $\lambda\ge0$ | $\lambda$ | $\lambda$ | Trong một giờ, có bao nhiêu yêu cầu mới? |
| **Gaussian** | Mọi số thực | $\mu\in\mathbb R,\ \sigma>0$ | $\mu$ | $\sigma^2$ | Sai số đo hoặc phần dư hồi quy liên tục |

**Mẹo chọn nhanh:**

1. Chỉ có **một câu trả lời 0/1** → cân nhắc Bernoulli.
2. Đếm số lần trả lời 1 trong **$n$ phép thử đã biết**, cùng $p$ và độc lập → Binomial.
3. Đếm **sự kiện xảy ra theo thời gian/diện tích**, không cố định số phép thử ban đầu → Poisson nếu giả định về cường độ và tính độc lập phù hợp.
4. Giá trị **liên tục** tập trung quanh trung bình, tương đối đối xứng → cân nhắc Gaussian; nếu có giới hạn vật lý (ví dụ chỉ số không thể âm), hãy xem mô hình có gán xác suất đáng kể cho giá trị bất khả thi không.

**Không được chọn chỉ vì hình dáng biểu đồ “trông giống”.** Cần xét cơ chế tạo dữ liệu, đơn vị quan sát, biến hỗ trợ (*support*) và quá trình lấy mẫu.

### 6.1. Quan hệ và phép xấp xỉ

```text
Một phép thử 0/1                 Bernoulli(p)
   └─ n phép thử độc lập, cùng p  → Binomial(n, p)
        └─ n lớn, p nhỏ, np=λ    ≈ Poisson(λ)

Giá trị liên tục quanh trung bình → Gaussian(μ, σ²)
Binomial hoặc Poisson khi đủ lớn  ≈ Gaussian (có hiệu chỉnh rời rạc)
```

Khi $np$ và $n(1-p)$ đều đủ lớn, Binomial thường có thể xấp xỉ bằng Gaussian với $\mu=np$ và $\sigma^2=np(1-p)$. Poisson với $\lambda$ đủ lớn cũng có thể xấp xỉ Gaussian với $\mu=\lambda$, $\sigma^2=\lambda$. Đây là **phép xấp xỉ**, phụ thuộc mức sai số chấp nhận được; các quy tắc ngưỡng như “ít nhất 5 hoặc 10” chỉ là kinh nghiệm, không phải định lý đảm bảo độ chính xác.

Khi dùng Gaussian để xấp xỉ xác suất tại một số đếm $K=k$, có thể áp dụng **hiệu chỉnh liên tục**:

$$
P(K=k)\approx
P\!\left(k-\frac12 < X < k+\frac12\right)
\quad\text{với $X$ là Gaussian gần đúng.}
$$

## 7. Cùng dữ liệu, bốn câu hỏi khác nhau

Giả sử một nền tảng có dữ liệu giao dịch và nhật ký hệ thống. Các số dưới đây chỉ là **ví dụ giả định**:

| Câu hỏi | Biến mục tiêu | Gợi ý mô hình ban đầu | Điều cần xác minh |
| --- | --- | --- | --- |
| Một giao dịch có bị gian lận không? | $Y\in\{0,1\}$ | Bernoulli / Logistic Regression | Định nghĩa nhãn, mất cân bằng lớp, xác suất đã hiệu chỉnh |
| Trong 20 giao dịch độc lập cùng điều kiện, có bao nhiêu gian lận? | $K\in\{0,\ldots,20\}$ | Binomial$(20,p)$ | Cùng $p$? Các giao dịch có phụ thuộc không? |
| Trong 10 phút, có bao nhiêu yêu cầu hỗ trợ? | $N\in\{0,1,\ldots\}$ | Poisson$(\lambda)$ | Tốc độ theo ca làm, cụm sự kiện, phương sai so với trung bình |
| Sai số dự đoán thời gian xử lý là bao nhiêu phút? | $\varepsilon\in\mathbb R$ | Gaussian$(0,\sigma^2)$ nếu hợp lý | Sai số có lệch, đuôi dày, thay đổi theo tải hoặc nhóm không? |

Không nên nói “số yêu cầu hỗ trợ là Binomial” nếu không xác định được số phép thử cố định $n$ và điều kiện mỗi phép thử. Ngược lại, không nên dùng Poisson cho số lần thành công trong đúng 20 phép thử có hai kết quả khi mô hình Binomial phù hợp hơn.

### Kiểm tra dữ liệu trước khi huấn luyện

Với **dữ liệu đếm**, hãy tính trung bình và phương sai theo những khoảng quan sát có điều kiện tương đương, rồi xem số 0, các giá trị rất cao, sự thay đổi theo giờ và sự phụ thuộc giữa các khoảng. Ví dụ phương sai mẫu xấp xỉ 12 trong khi trung bình mẫu xấp xỉ 3 cho thấy **khả năng quá phân tán** so với Poisson($\lambda=3$), nhưng cần thêm dữ liệu và kiểm tra sự khác biệt về mức độ tiếp xúc trước khi kết luận.

Với **dữ liệu liên tục**, xem histogram, quantile, điểm bất thường và **phân bố phần dư theo nhóm/giá trị dự đoán**. Với **nhãn nhị phân**, kiểm tra tỷ lệ lớp và chất lượng nhãn. Với **các phép thử nhị thức**, xem tính độc lập, xác suất có đổi giữa cá thể hay không và cách hình thành nhóm.

Phải tính các tham số tiền xử lý và ước lượng mô hình **từ tập train**; dùng validation để chọn mô hình/siêu tham số, rồi đánh giá một lần trên test độc lập đã giữ riêng. Nếu dùng cùng test để thử đi thử lại cách chọn phân phối và ngưỡng, ta có nguy cơ quá khớp vào kết quả kiểm tra.

## 8. Từ phân phối sang hàm mất mát và kiểm tra mô hình

### 8.1. Vì sao likelihood quan trọng?

Khi ta giả định $Y\mid\mathbf{x}$ tuân theo một họ phân phối, các tham số cho biết mô hình đánh giá dữ liệu đã quan sát “hợp lý” đến đâu. Với những quan sát **độc lập có điều kiện phù hợp**, likelihood chung là tích likelihood từng quan sát; tối đa hóa **log-likelihood** sẽ tối thiểu hóa **negative log-likelihood (NLL)**.

| Giả định cho $Y\mid\mathbf{x}$ | Đại lượng mô hình dự đoán | Ví dụ mục tiêu tối ưu |
| --- | --- | --- |
| Bernoulli | Xác suất $p(\mathbf{x})$ | Binary cross-entropy |
| Binomial | Xác suất $p(\mathbf{x})$ với số thử $n$ được biết | Âm log-likelihood của phân phối Binomial |
| Poisson | Số đếm kỳ vọng $\lambda(\mathbf{x})$ | Poisson NLL / Poisson deviance |
| Gaussian | Trung bình $\mu(\mathbf{x})$, có thể cả phương sai | Gaussian NLL; nếu phương sai cố định, tương đương SSE theo tham số trung bình |

Lưu ý: tên **Negative Binomial distribution** là một họ phân phối số đếm riêng, thường dùng khi quá phân tán; cụm “negative log-likelihood của Binomial” chỉ là **âm log-likelihood**, không phải mô hình Negative Binomial.

Một mô hình dự đoán điểm trung bình tốt chưa chắc dự đoán **độ bất định** tốt. Ví dụ hai mô hình Gaussian cùng dự đoán $\mu=50$ nhưng một mô hình dự đoán $\sigma=1$, mô hình kia $\sigma=10$: hai mô hình gán xác suất rất khác nhau cho kết quả $Y=60$. Vì vậy nên dùng thước đo như NLL, kiểm tra khoảng dự đoán và hiệu chỉnh khi mục tiêu là dự báo phân phối.

### 8.2. Phân phối phù hợp tới đâu?

Có thể kết hợp các kiểm tra sau:

- **Bernoulli:** đối chiếu tỷ lệ quan sát với xác suất dự đoán theo nhóm xác suất (*calibration*), xem log loss và Brier score, đánh giá Precision/Recall theo ngưỡng ra quyết định.
- **Binomial:** đối chiếu số lần thành công theo từng nhóm có cùng $n,p$ dự kiến; xem có phương sai lớn hơn $np(1-p)$ hoặc phụ thuộc giữa phép thử không.
- **Poisson:** đối chiếu số đếm trung bình, phương sai, tỷ lệ bằng 0 và phần đuôi; kiểm tra mô hình theo từng khung thời gian và mức tiếp xúc.
- **Gaussian:** xem Q–Q plot hoặc quantile của **phần dư có điều kiện**, phương sai theo giá trị dự đoán và ảnh hưởng của outlier; đừng chỉ nhìn histogram của biến mục tiêu gộp chung.

**Phân phối là mô hình có điều kiện áp dụng**, không phải một sự thật bất biến của dữ liệu. Khi giả định sai, có thể chọn họ phân phối khác, biến đổi dữ liệu một cách có giải thích hoặc mô hình hóa các yếu tố gây khác biệt bằng đặc trưng thích hợp.

### 8.3. Ví dụ đối chiếu bằng Python

Nếu có `scipy`, các phép tính mục 2–5 có thể kiểm tra bằng đoạn mã sau. `pmf` trả xác suất cho giá trị rời rạc, `cdf` là xác suất nhỏ hơn hoặc bằng, `sf` là xác suất lớn hơn; trong tính toán đuôi, `sf` thường ổn định số hơn cách lấy `1 - cdf`:

```python
from scipy.stats import bernoulli, binom, norm, poisson

# 1) Một giao dịch có xác suất gian lận 0.2
print("Bernoulli P(X=1):", bernoulli.pmf(1, 0.2))

# 2) Chính xác 2 trong 10 giao dịch; ít nhất 1 giao dịch
print("Binomial P(K=2):", binom.pmf(2, n=10, p=0.2))
print("Binomial P(K>=1):", binom.sf(0, n=10, p=0.2))

# 3) Sai số/điểm số liên tục, trung bình 100, độ lệch chuẩn 15
print("Gaussian P(85<=X<=115):",
      norm.cdf(115, loc=100, scale=15) -
      norm.cdf(85, loc=100, scale=15))
print("Gaussian P(X>130):", norm.sf(130, loc=100, scale=15))

# 4) Trung bình 3 sự kiện mỗi giờ
print("Poisson P(N=5):", poisson.pmf(5, mu=3))
print("Poisson P(N>=1):", poisson.sf(0, mu=3))
```

Kết quả xấp xỉ tương ứng: **0,2; 0,30199; 0,89263; 0,68269; 0,02275; 0,10082; 0,95021**. Đoạn mã là minh họa phép tính xác suất, chưa phải quy trình huấn luyện hoặc kiểm định giả định của một bộ dữ liệu thực.

## 9. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách sửa |
| --- | --- |
| $P(X=x)=f(x)$ với Gaussian | $f(x)$ là mật độ; xác suất liên tục cần tích phân trên một khoảng. |
| Bernoulli và Binomial là cùng một bài toán | Bernoulli là **một phép thử**; Binomial đếm tổng thành công trong $n$ phép thử Bernoulli độc lập, cùng $p$. |
| Binomial dùng được cho mọi loại số đếm | Binomial đòi hỏi số phép thử $n$ xác định và điều kiện về $p$/độc lập; đếm sự kiện theo thời gian thường dùng mô hình khác. |
| $\lambda$ là xác suất xảy ra sự kiện | Với Poisson, $\lambda$ là **số sự kiện kỳ vọng trong khoảng**; nó có thể lớn hơn 1. |
| Kỳ vọng bằng số sự kiện chắc chắn xảy ra | Kỳ vọng là trung bình lý thuyết; số đếm quan sát có thể thấp hoặc cao hơn. |
| Gaussian dùng được cho mọi dữ liệu liên tục | Dữ liệu lệch mạnh, có giới hạn, nhiều đỉnh hoặc đuôi dày có thể cần phân phối khác. |
| Trung bình bằng phương sai của Poisson nghĩa là mọi mẫu phải đúng bằng nhau | Đây là tính chất **phân phối lý thuyết**; thống kê mẫu vẫn dao động và chịu ảnh hưởng của cách thu thập dữ liệu. |
| Dữ liệu được standardize thì trở thành chuẩn | Standardization chỉ dịch/chia thang đo, không tự sửa hình dạng phân phối. |
| Fit tốt trên train chứng tỏ phân phối đúng | Cần kiểm tra validation/test, phần dư, hiệu chỉnh, độ ổn định theo thời gian và nhóm dữ liệu. |

## 10. Bài tập thực hành

Hãy tự giải trước khi xem phần đáp án. Các giả định ở mỗi bài là **độc lập với nhau**; không cộng dồn số liệu giữa các tình huống.

**Bài 1 — Bernoulli.** Một nhãn nhị phân $X$ có $P(X=1)=0{,}35$. Tính $P(X=0)$, $E[X]$ và $\operatorname{Var}(X)$. Nếu quan sát 70 lần thành công trong 200 phép thử độc lập, cùng $p$, hãy tính $\widehat p$ bằng MLE.

**Bài 2 — Binomial.** Gọi $K$ là số lần thành công trong 5 phép thử Bernoulli độc lập với $p=0{,}2$. Tính $E[K]$, $\operatorname{Var}(K)$ và $P(K\ge1)$.

**Bài 3 — Gaussian.** Cho $X\sim\mathcal N(50,5^2)$. Tính z-score tại $x=60$, xấp xỉ $P(X>60)$ và $P(X=60)$. Giải thích vì sao hai xác suất khác nhau.

**Bài 4 — Poisson.** Trung bình có 2 yêu cầu trong 10 phút và giả định quá trình Poisson đồng nhất. Tính xác suất không có yêu cầu trong 10 phút. Sau đó tính số yêu cầu kỳ vọng và xác suất không có yêu cầu trong **30 phút**.

**Bài 5 — Chọn phân phối.** Với mỗi tình huống, chọn phân phối phù hợp làm mô hình đầu tiên và nêu **một giả định cần kiểm tra**: (a) một người đăng ký gói trả phí hay không; (b) có bao nhiêu người trong 50 người độc lập cùng xác suất đăng ký; (c) số lượt vào phòng hỗ trợ trong mỗi giờ; (d) phần dư đo nhiệt độ liên tục dao động gần đối xứng quanh 0.

**Bài 6 — Phát hiện giả định yếu.** Một bộ dữ liệu số đếm theo giờ có trung bình mẫu gần 3 và phương sai mẫu gần 12. Vì sao không nên vội chọn Poisson($3$) làm mô hình cuối cùng? Cần xem thêm gì?

### Tự đối chiếu đáp án

1. $P(X=0)=0{,}65$; $E[X]=0{,}35$; $\operatorname{Var}(X)=0{,}35\times0{,}65=0{,}2275$; MLE $\widehat p=70/200=0{,}35$.
2. $E[K]=5\times0{,}2=1$; phương sai $5\times0{,}2\times0{,}8=0{,}8$; $P(K\ge1)=1-0{,}8^5=1-0{,}32768=0{,}67232$ (67,232%).
3. $z=(60-50)/5=2$; $P(X>60)=P(Z>2)\approx0{,}02275$; $P(X=60)=0$ vì Gaussian liên tục: xác suất là **diện tích**, một điểm có diện tích bằng 0.
4. Trong 10 phút $\lambda=2$, nên $P(N=0)=e^{-2}\approx0{,}13534$. Trong 30 phút $\lambda=2\times3=6$, nên $E[N]=6$ và $P(N=0)=e^{-6}\approx0{,}00248$.
5. (a) Bernoulli — nhãn phải là 0/1 rõ ràng. (b) Binomial — kiểm tra xác suất thành công giống nhau và các phép thử độc lập. (c) Poisson — kiểm tra cường độ ổn định trong khoảng và sự kiện không đến theo cụm. (d) Gaussian — kiểm tra phần dư có gần đối xứng, đuôi hợp lý và phương sai có ổn định theo điều kiện hay không.
6. Với Poisson lý tưởng, kỳ vọng và phương sai đều bằng 3; phương sai mẫu 12 gợi ý **quá phân tán**. Nên kiểm tra số lượng khoảng, sự phụ thuộc, thời điểm cao điểm, độ dài khoảng quan sát, số 0 và ngoại lệ; sau đó so sánh mô hình có cường độ thay đổi hoặc Negative Binomial nếu cần. Một thống kê mẫu không đủ để kết luận chắc chắn.

## Ghi nhớ

**Bernoulli** mô tả một kết quả 0/1. **Binomial** đếm thành công trong số phép thử cố định khi các phép thử độc lập và cùng xác suất. **Poisson** đếm sự kiện theo khoảng thời gian/không gian dưới các giả định về cường độ và quá trình. **Gaussian** mô tả một biến liên tục quanh trung bình với độ dao động xác định. Muốn áp dụng chúng đúng trong AI và ML, hãy xác định biến mục tiêu và đơn vị quan sát trước, chọn giả định từ cơ chế tạo dữ liệu, ước lượng tham số trên train, kiểm tra sự phù hợp trên dữ liệu chưa dùng để huấn luyện và luôn diễn giải kết quả theo chi phí quyết định thực tế.
