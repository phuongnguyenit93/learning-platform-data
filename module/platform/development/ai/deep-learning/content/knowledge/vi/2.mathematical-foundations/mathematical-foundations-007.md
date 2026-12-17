# Các phân phối thường gặp trong mô hình hóa dữ liệu và nhiễu

Trong học sâu, mạng nơ-ron có thể dự đoán một giá trị, một nhãn hoặc **các tham số của một phân phối xác suất**. Chọn phân phối đúng giúp xác định đầu ra hợp lệ, xây dựng hàm mất mát và diễn giải mức độ bất định của dự đoán. Ví dụ, nhãn “có/không” khác về bản chất với số lần xảy ra sự kiện; nhiễu đo lường nhỏ, đối xứng khác với nhiễu có nhiều ngoại lệ lớn.

Bài học thuộc chương **Toán học nền tảng** của mô-đun **AI_DEEP_LEARNING**. Kiến thức này phục vụ việc thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời làm cơ sở so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng thực nghiệm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt biến ngẫu nhiên rời rạc/liên tục, PMF/PDF, tham số phân phối, kỳ vọng, phương sai và likelihood.
2. Nêu miền giá trị, đặc điểm và ứng dụng của các phân phối Bernoulli, Categorical, Binomial, Poisson, Uniform, Normal, Laplace, Student-t, Exponential, Gamma, Log-normal, Beta và Dirichlet.
3. Chọn mô hình quan sát phù hợp cho nhãn phân loại, dữ liệu đếm, giá trị thực, giá trị dương và dữ liệu có ngoại lệ.
4. Giải thích vì sao các hàm mất mát cross-entropy, MSE, MAE và Poisson NLL có thể xuất phát từ giả định phân phối.
5. Thiết lập một phép thử giả định phân phối bằng dữ liệu validation và đánh giá cả sai số lẫn độ phù hợp của bất định dự đoán.

## 2. Từ dữ liệu đến mô hình xác suất

### 2.1. Biến ngẫu nhiên và miền giá trị

Ký hiệu **`Y`** là biến ngẫu nhiên biểu diễn nhãn hoặc đại lượng cần dự đoán; **`X`** là đầu vào; **`y`** là một giá trị quan sát được. Trong học có giám sát, mô hình thường xây dựng **phân phối có điều kiện**:

\[
p_{\theta}(y\mid x).
\]

Tham số \(\theta\) có thể là trọng số mạng nơ-ron. Với đầu vào \(x\), mạng dự đoán các tham số như xác suất lớp \(\pi_{\theta}(x)\), trung bình \(\mu_{\theta}(x)\), phương sai \(\sigma_{\theta}^{2}(x)\) hoặc cường độ sự kiện \(\lambda_{\theta}(x)\).

Một giả định về phân phối phải tương thích với **miền giá trị** (*support*) của dữ liệu. Không thể dùng phân phối Gaussian thuần túy để buộc kết quả luôn không âm; không thể coi một nhãn lớp là biến số thực liên tục chỉ vì lớp được mã hóa bằng các số 0, 1, 2.

### 2.2. Rời rạc và liên tục

| Khái niệm | Biến rời rạc | Biến liên tục |
|---|---|---|
| Biểu diễn | Hàm khối xác suất (*PMF*) \(P(Y=y)\) | Hàm mật độ (*PDF*) \(f(y)\) |
| Tổng/xác suất | \(\sum_y P(Y=y)=1\) | \(\int f(y)\,dy=1\) |
| Xác suất tại một điểm | Có thể khác 0 | Với phân phối liên tục, \(P(Y=y)=0\) |
| Xác suất của một khoảng | Cộng xác suất các giá trị | Tính tích phân mật độ trên khoảng |
| Ví dụ | Nhãn lớp, số sự kiện | Nhiệt độ, thời gian, biên độ tín hiệu |

**Lưu ý:** giá trị mật độ \(f(y)\) có thể lớn hơn 1; đó không phải xác suất của riêng điểm \(y\). Do vậy, âm log-mật độ của một quan sát liên tục có thể âm mà không sai về toán học.

### 2.3. Các đại lượng dùng để đọc phân phối

- **Kỳ vọng:** \(\mathbb{E}[Y]\), tâm trung bình của phân phối nếu tồn tại.
- **Phương sai:** \(\operatorname{Var}(Y)=\mathbb{E}[(Y-\mathbb{E}[Y])^2]\), đo độ phân tán nếu hữu hạn.
- **Độ lệch chuẩn:** \(\sigma=\sqrt{\operatorname{Var}(Y)}\), cùng đơn vị với dữ liệu; **không** nhầm \(\sigma\) với \(\sigma^2\).
- **Tham số vị trí:** ví dụ \(\mu\); **tham số tỷ lệ:** ví dụ \(\sigma\), \(b\). Không phải mọi tham số phân phối đều là kỳ vọng hay độ lệch chuẩn.
- **Likelihood:** với dữ liệu đã quan sát \(y_1,\ldots,y_n\), xét mật độ/xác suất như một hàm của tham số. Nếu các mẫu độc lập có điều kiện:
  
  \[
  L(\theta)=\prod_{i=1}^{n}p_\theta(y_i\mid x_i),\qquad
  \mathcal L_{\mathrm{NLL}}(\theta)
  =-\sum_{i=1}^{n}\log p_\theta(y_i\mid x_i).
  \]

Cực đại hóa likelihood tương đương cực tiểu hóa **negative log-likelihood (NLL)**. Điều kiện độc lập là một **giả định mô hình**, không mặc nhiên đúng cho các điểm ảnh lân cận, khung âm thanh liên tiếp hoặc nút có liên kết trong đồ thị.

## 3. Nhóm phân phối rời rạc

### 3.1. Bernoulli: một kết quả nhị phân

Cho \(Y\in\{0,1\}\), xác suất thành công \(p\in[0,1]\):

\[
P(Y=y)=p^y(1-p)^{1-y},\quad
\mathbb E[Y]=p,\quad \operatorname{Var}(Y)=p(1-p).
\]

**Dùng khi:** phát hiện có/không có bệnh trên một ảnh, liên kết có/không tồn tại giữa hai nút, một thuộc tính văn bản có/không xuất hiện. Với mạng nơ-ron, đầu ra **logit** \(a\in\mathbb R\) được đưa qua sigmoid để tạo \(p=\sigma(a)\).

**Không nhầm:** nhiều nhãn nhị phân (*multi-label*) có thể được mô hình hóa bằng nhiều Bernoulli, nhưng **một nhãn thuộc đúng một trong nhiều lớp** nên dùng Categorical.

### 3.2. Binomial: số lần thành công trong \(n\) lần thử

Nếu \(K\sim\operatorname{Binomial}(n,p)\), \(K\in\{0,\ldots,n\}\):

\[
P(K=k)=\binom{n}{k}p^k(1-p)^{n-k},\quad
\mathbb E[K]=np,\quad \operatorname{Var}(K)=np(1-p).
\]

**Dùng khi:** đếm số sản phẩm lỗi trong 20 sản phẩm được kiểm tra, với cùng xác suất lỗi \(p\) và giả định các phép thử độc lập. Với \(n=1\), Binomial trở thành Bernoulli.

### 3.3. Categorical và Multinomial: nhiều lớp

Với một nhãn \(Y\in\{1,\ldots,K\}\) và véc-tơ xác suất \(\boldsymbol\pi\), \(\pi_k\geq0,\ \sum_k\pi_k=1\):

\[
P(Y=k)=\pi_k.
\]

Đây là **Categorical**, phù hợp với dự đoán một lớp duy nhất như “mèo/chó/chim”. Mạng thường phát ra các **logit** \(a_k\), chuyển thành xác suất bằng softmax:

\[
\pi_k=\frac{e^{a_k}}{\sum_{j=1}^{K}e^{a_j}}.
\]

**Multinomial** là phân phối cho véc-tơ số lần xuất hiện \((N_1,\ldots,N_K)\) qua \(n\) phép thử Categorical độc lập, với \(\sum_kN_k=n\):

\[
P(N_1=n_1,\ldots,N_K=n_K)
=\frac{n!}{\prod_k n_k!}\prod_k\pi_k^{n_k}.
\]

Trong thực hành, **Categorical cho một nhãn**, **Multinomial cho các số đếm theo lớp**. Không đồng nhất Categorical với “mỗi lớp là một Bernoulli độc lập”.

### 3.4. Poisson: số sự kiện trong một đơn vị quan sát

Với \(Y\in\{0,1,2,\ldots\}\) và cường độ \(\lambda>0\):

\[
P(Y=k)=\frac{e^{-\lambda}\lambda^k}{k!},\quad
\mathbb E[Y]=\operatorname{Var}(Y)=\lambda.
\]

**Dùng khi:** số sự kiện xuất hiện trong một khoảng thời gian, số lần nhấp trong một cửa sổ, số tín hiệu photon được ghi nhận khi giả định quy trình phát sinh phù hợp. Cần chỉ rõ **thời gian hoặc mức phơi nhiễm**: quan sát trong 10 phút và 60 phút thường không thể dùng cùng kỳ vọng đếm nếu các điều kiện khác như nhau. Khi có mức phơi nhiễm \(t_i\), có thể mô hình hóa \(\lambda_i=t_i r_i\), hoặc \(\log\lambda_i=\log t_i+\log r_i\) với \(t_i>0\).

Đặc điểm kiểm tra quan trọng: Poisson giả định phương sai bằng kỳ vọng. Nếu dữ liệu có \(\operatorname{Var}(Y)\) lớn hơn đáng kể kỳ vọng, **Negative Binomial** hoặc một mô hình hỗn hợp có thể phù hợp hơn; nếu có quá nhiều giá trị 0, cân nhắc mô hình *zero-inflated* và kiểm tra nguyên nhân tạo 0.

## 4. Nhóm phân phối liên tục

### 4.1. Uniform: mọi giá trị trong một khoảng có mật độ như nhau

Với \(Y\sim U(a,b)\), \(a<b\):

\[
f(y)=
\begin{cases}
\frac{1}{b-a}, & a\leq y\leq b,\\
0, & \text{ngoài khoảng},
\end{cases}
\qquad
\mathbb E[Y]=\frac{a+b}{2},\quad
\operatorname{Var}(Y)=\frac{(b-a)^2}{12}.
\]

**Dùng khi:** mô phỏng tham số hoặc nhiễu bị giới hạn trong một khoảng, lấy mẫu ngẫu nhiên, khởi tạo tham số theo một quy tắc xác định. Không giả định các giá trị đo thực tế phân bố đều nếu chưa có chứng cứ.

### 4.2. Normal (Gaussian): nhiễu cộng đối xứng

Với \(Y\sim\mathcal N(\mu,\sigma^2)\), \(\sigma>0\):

\[
f(y)=\frac{1}{\sqrt{2\pi}\sigma}
\exp\!\left(-\frac{(y-\mu)^2}{2\sigma^2}\right).
\]

Ở đây, \(\mathbb E[Y]=\mu\), \(\operatorname{Var}(Y)=\sigma^2\). Phân phối có dạng chuông, đối xứng; xác suất cho sai lệch lớn giảm nhanh theo bình phương khoảng cách.

**Dùng khi:** nhiễu đo đạc cộng xấp xỉ đối xứng, phần dư hồi quy, các không gian tiềm ẩn của mô hình sinh. Nếu giả định \(Y=\mu_\theta(x)+\varepsilon\), \(\varepsilon\sim\mathcal N(0,\sigma^2)\), ta được \(Y\mid x\sim\mathcal N(\mu_\theta(x),\sigma^2)\).

**Normal nhiều chiều:** với véc-tơ \(\mathbf y\in\mathbb R^d\),

\[
\mathbf Y\sim\mathcal N(\boldsymbol\mu,\boldsymbol\Sigma),
\]

trong đó ma trận hiệp phương sai \(\boldsymbol\Sigma\) đối xứng, xác định dương với mật độ thông thường. Phần tử ngoài đường chéo có thể biểu diễn tương quan giữa các chiều. Nếu dùng \(\boldsymbol\Sigma=\operatorname{diag}(\sigma_1^2,\ldots,\sigma_d^2)\), ta giả định các thành phần **độc lập có điều kiện** trong mô hình Normal, một lựa chọn đơn giản nhưng có thể bỏ sót cấu trúc phụ thuộc giữa các kênh/đặc trưng.

### 4.3. Laplace: nhiễu đối xứng có đuôi dày hơn Gaussian

Với \(Y\sim\operatorname{Laplace}(\mu,b)\), \(b>0\):

\[
f(y)=\frac{1}{2b}\exp\!\left(-\frac{|y-\mu|}{b}\right),
\quad
\mathbb E[Y]=\mu,\quad \operatorname{Var}(Y)=2b^2.
\]

Laplace có đỉnh nhọn và đuôi dày hơn Gaussian. Giả định nhiễu Laplace với \(b\) cố định cho ra hàm mất mát tỷ lệ **sai số tuyệt đối**. Do hình phạt tăng tuyến tính theo độ lớn phần dư, cách này ít nhạy với ngoại lệ hơn bình phương sai số, dù không miễn nhiễm với dữ liệu lỗi.

**Dùng khi:** hồi quy có phần dư đối xứng nhưng thường xuất hiện sai lệch lớn; ví dụ một số tín hiệu đo có ngoại lệ.

### 4.4. Student-t: mô hình hóa phần dư có đuôi dày

Phân phối Student-t có tham số vị trí \(\mu\), tỷ lệ \(s>0\), bậc tự do \(\nu>0\). Dạng chuẩn hóa với \(t=(y-\mu)/s\) có mật độ:

\[
f(y)=
\frac{\Gamma\left(\frac{\nu+1}{2}\right)}
{s\sqrt{\nu\pi}\,\Gamma\left(\frac{\nu}{2}\right)}
\left(1+\frac{(y-\mu)^2}{\nu s^2}\right)^{-\frac{\nu+1}{2}}.
\]

Đuôi Student-t dày hơn Gaussian khi \(\nu\) hữu hạn và tiến gần Gaussian khi \(\nu\to\infty\). Với cách tham số hóa này, kỳ vọng bằng \(\mu\) nếu \(\nu>1\); phương sai bằng \(s^2\nu/(\nu-2)\) nếu \(\nu>2\). Nếu \(\nu\leq2\), phương sai không hữu hạn; nếu \(\nu\leq1\), kỳ vọng không tồn tại.

**Dùng khi:** dự đoán chuỗi thời gian hoặc tín hiệu có nhiều ngoại lệ lớn. Tham số \(s\) **không mặc nhiên là độ lệch chuẩn**.

### 4.5. Exponential và Gamma: đại lượng dương

**Exponential** với tham số *rate* \(\lambda>0\):

\[
f(y)=\lambda e^{-\lambda y},\quad y\geq0,\qquad
\mathbb E[Y]=\frac1\lambda,\quad \operatorname{Var}(Y)=\frac1{\lambda^2}.
\]

Một ứng dụng là thời gian chờ đến sự kiện tiếp theo trong quá trình Poisson thuần nhất; giả định này tương ứng tốc độ nguy cơ (*hazard*) không đổi.

**Gamma** với tham số *shape* \(k>0\) và *scale* \(\vartheta>0\):

\[
f(y)=\frac{y^{k-1}e^{-y/\vartheta}}
{\Gamma(k)\vartheta^k},\quad y>0,\qquad
\mathbb E[Y]=k\vartheta,\quad \operatorname{Var}(Y)=k\vartheta^2.
\]

Gamma phù hợp với nhiều đại lượng liên tục dương, lệch phải như thời gian hoặc cường độ. **Chú ý tham số hóa:** thư viện có thể dùng *rate* \(\beta=1/\vartheta\), khi đó kỳ vọng là \(k/\beta\). Với \(k=1\), Gamma trở thành Exponential. Không tráo *scale* với *rate*.

### 4.6. Log-normal: biến dương do tác động nhân

Nếu \(\log Y\sim\mathcal N(\mu,\sigma^2)\), \(Y>0\) có phân phối Log-normal:

\[
f(y)=\frac{1}{y\sigma\sqrt{2\pi}}
\exp\!\left(-\frac{(\log y-\mu)^2}{2\sigma^2}\right),
\quad y>0.
\]

Khi đó:

\[
\mathbb E[Y]=e^{\mu+\sigma^2/2},
\qquad
\operatorname{Var}(Y)=(e^{\sigma^2}-1)e^{2\mu+\sigma^2}.
\]

**Dùng khi:** nhiễu tỷ lệ hoặc nhiễu nhân, ví dụ một số đại lượng sinh trưởng/độ lớn dương. Nếu \(Y=\hat y\exp(\varepsilon)\), \(\varepsilon\sim\mathcal N(0,\sigma^2)\), \(Y\) là log-normal; trung vị bằng \(\hat y\), **không phải** kỳ vọng khi \(\sigma>0\).

### 4.7. Beta và Dirichlet: phân phối trên xác suất

**Beta** mô tả một biến \(p\in(0,1)\):

\[
f(p)=\frac{p^{\alpha-1}(1-p)^{\beta-1}}{B(\alpha,\beta)},
\quad \alpha,\beta>0,\qquad
\mathbb E[p]=\frac{\alpha}{\alpha+\beta}.
\]

Dùng để mô hình hóa tỷ lệ, xác suất hoặc làm phân phối tiên nghiệm cho tham số Bernoulli. **Cần phân biệt:** Bernoulli mô hình hóa kết quả 0/1, còn Beta mô hình hóa **giá trị xác suất** nằm trong khoảng từ 0 đến 1. Beta chuẩn không có khối xác suất tại đúng 0 hay 1; tỷ lệ có nhiều 0/1 có thể cần mô hình có khối xác suất ở biên.

**Dirichlet** là mở rộng của Beta cho véc-tơ xác suất \(\boldsymbol\pi\) trên \(K\) lớp, với \(\pi_k>0\), \(\sum_k\pi_k=1\), \(\alpha_k>0\):

\[
f(\boldsymbol\pi)
=\frac{\Gamma(\sum_{k=1}^{K}\alpha_k)}
{\prod_{k=1}^{K}\Gamma(\alpha_k)}
\prod_{k=1}^{K}\pi_k^{\alpha_k-1},
\qquad
\mathbb E[\pi_k]=\frac{\alpha_k}{\sum_j\alpha_j}.
\]

Dirichlet có thể làm tiên nghiệm cho véc-tơ xác suất Categorical. **Categorical chọn một lớp**, còn **Dirichlet mô hình hóa véc-tơ xác suất các lớp**. Với \(K=2\), Dirichlet tương ứng Beta.

## 5. Chọn phân phối theo kiểu dữ liệu và loại nhiễu

| Đại lượng cần dự đoán | Phân phối thường cân nhắc | Tham số mạng cần xuất ra | Điểm phải kiểm tra |
|---|---|---|---|
| Nhãn 0/1 | Bernoulli | Một logit | Nhãn có thực sự nhị phân? |
| Một nhãn trong \(K\) lớp | Categorical | \(K\) logit | Các lớp có loại trừ nhau? |
| Nhiều nhãn cùng tồn tại | Các Bernoulli | \(K\) logit độc lập có điều kiện | Phụ thuộc giữa nhãn có đáng kể? |
| Số thành công trên \(n\) phép thử | Binomial | \(p\), biết \(n\) | Số phép thử cố định? |
| Số sự kiện không âm | Poisson, Negative Binomial | \(\lambda>0\) hoặc các tham số đếm | Có quá phân tán, nhiều 0, khác thời gian phơi nhiễm? |
| Giá trị thực có nhiễu đối xứng | Normal | \(\mu\), tùy chọn \(\sigma>0\) | Phần dư có gần đối xứng, đuôi mỏng? |
| Giá trị thực có ngoại lệ | Laplace, Student-t | Vị trí, tỷ lệ, có thể thêm \(\nu\) | Ngoại lệ do bản chất hay lỗi dữ liệu? |
| Giá trị liên tục luôn dương | Gamma, Log-normal | Tham số dương hoặc tham số log | Độ lệch phải và phụ thuộc phương sai vào trung bình? |
| Thời gian chờ không âm | Exponential, Gamma | Rate hoặc shape/scale | Có kiểm duyệt (*censoring*) và hazard thay đổi? |
| Tỷ lệ nằm trong \((0,1)\) | Beta | \(\alpha,\beta>0\) | Có điểm đúng 0/1 không? |
| Véc-tơ xác suất trên nhiều lớp | Dirichlet | \(\alpha_k>0\) | Đây có thực là dữ liệu về xác suất, hay chỉ là nhãn lớp? |
| Dữ liệu có nhiều cụm/phương thức | Phân phối hỗn hợp (*mixture*) | Trọng số và tham số từng thành phần | Một phân phối đơn có bỏ sót đa phương thức? |

Bảng này là điểm bắt đầu để **đặt giả thuyết**, không phải quy tắc chọn mô hình tự động. Ví dụ, giá trị liên tục không âm có thể chứa 0; Gamma và Log-normal chuẩn chỉ định mật độ trên \(y>0\), nên cần quyết định cách biểu diễn 0 trước khi huấn luyện.

### 5.1. Bốn cơ chế nhiễu tiêu biểu

**Nhiễu cộng (*additive noise*):**

\[
Y=f_\theta(X)+\varepsilon.
\]

Nếu \(\varepsilon\sim\mathcal N(0,\sigma^2)\), ta có Gaussian likelihood. Nếu \(\varepsilon\) có đuôi dày, Laplace hoặc Student-t có thể hợp lý hơn.

**Nhiễu nhân (*multiplicative noise*):**

\[
Y=f_\theta(X)\,\eta,\qquad f_\theta(X)>0,\ \eta>0.
\]

Nếu \(\log\eta\) có phân phối Normal, \(Y\) có phân phối Log-normal. Chú ý cách tham số hóa ảnh hưởng đến việc dự đoán trung bình hay trung vị.

**Nhiễu đếm:** số sự kiện xuất hiện ngẫu nhiên quanh một cường độ \(\lambda_\theta(x)\). Poisson là mô hình cơ sở; Negative Binomial hoặc *zero-inflated* xử lý được một số kiểu phân tán và tập trung ở 0 mà Poisson thuần khó mô tả.

**Nhiễu không đồng nhất (*heteroscedastic noise*):** mức nhiễu biến thiên theo đầu vào, ví dụ cảm biến bất ổn ở cường độ rất thấp. Thay vì \(\sigma\) cố định, mạng học \(\sigma_\theta(x)\), cần kiểm tra xem dự đoán bất định có được hiệu chuẩn và có bị mạng phóng đại để che sai số không.

### 5.2. Nhiễu dữ liệu và bất định mô hình

- **Aleatoric uncertainty:** biến thiên ngẫu nhiên của quan sát ngay cả khi biết đầu vào và quy trình sinh dữ liệu; ví dụ hai phép đo cùng điều kiện cho kết quả khác nhau. Mô hình xác suất của \(Y\mid X\) thường nhằm mô tả phần này.
- **Epistemic uncertainty:** bất định do thiếu hiểu biết về tham số hoặc mô hình, có thể giảm khi có thêm dữ liệu phù hợp. Một đầu ra \(\sigma_\theta(x)\) của hồi quy Gaussian **không tự động** đo được bất định loại này.

Hai loại bất định có thể cùng tồn tại. Ví dụ, mô hình dự báo thời gian còn phải đối mặt với sai số cảm biến và thiếu dữ liệu cho một chế độ vận hành mới.

## 6. Vì sao phân phối quyết định hàm mất mát?

Chọn \(p_\theta(y\mid x)\) tạo ra NLL:

\[
\mathcal L(\theta)=-\frac1n\sum_{i=1}^{n}\log p_\theta(y_i\mid x_i).
\]

Các hàm mất mát quen thuộc là những trường hợp đặc biệt của công thức này.

### 6.1. Gaussian NLL và sai số bình phương

Nếu \(y\mid x\sim\mathcal N(\mu_\theta(x),\sigma^2)\), với \(\sigma\) **cố định**:

\[
-\log p_\theta(y\mid x)
=\frac{(y-\mu_\theta(x))^2}{2\sigma^2}
+\log(\sigma\sqrt{2\pi}).
\]

Vì hạng tử sau không phụ thuộc \(\theta\), cực tiểu hóa NLL theo \(\mu_\theta\) tương đương cực tiểu hóa **MSE**. Đó là một cách hiểu xác suất của bình phương sai số.

Nếu mạng học **cả trung bình và phương sai**, đặt \(s_\theta(x)=\log\sigma_\theta^2(x)\):

\[
\mathcal L_{\mathrm{Gaussian}}
=\frac12\left[
\log(2\pi)+s_\theta(x)
+(y-\mu_\theta(x))^2e^{-s_\theta(x)}
\right].
\]

Thành phần \(s_\theta(x)\) là cần thiết: bỏ nó đi sẽ khuyến khích mô hình tăng phương sai vô hạn để làm nhỏ phần sai số được chia cho phương sai. Khi huấn luyện nên kiểm soát tính ổn định số của phương sai/độ lệch chuẩn.

### 6.2. Laplace NLL và sai số tuyệt đối

Nếu \(y\mid x\sim\operatorname{Laplace}(\mu_\theta(x),b)\) với \(b>0\) **cố định**:

\[
-\log p_\theta(y\mid x)
=\frac{|y-\mu_\theta(x)|}{b}+\log(2b).
\]

Cực tiểu hóa NLL theo \(\mu_\theta\) tương đương cực tiểu hóa **MAE**. Với mất mát bình phương, dự đoán tối ưu ở cấp quần thể là **trung bình có điều kiện** (khi tồn tại); với sai số tuyệt đối là **trung vị có điều kiện**. Nếu phân phối mục tiêu lệch hoặc có ngoại lệ, sự khác nhau này quan trọng.

### 6.3. Bernoulli NLL và binary cross-entropy

Với \(y\in\{0,1\}\), \(p=\sigma(a)\):

\[
\mathcal L_{\mathrm{BCE}}
=-\big[y\log p+(1-y)\log(1-p)\big].
\]

Đây là NLL của Bernoulli. Khi huấn luyện nên dùng hàm nhận trực tiếp **logit** như `BCEWithLogitsLoss`, tránh tự sigmoid rồi log gây vấn đề số học ở xác suất quá gần 0 hoặc 1.

### 6.4. Categorical NLL và cross-entropy đa lớp

Với nhãn đúng \(k\) và xác suất dự đoán \(\pi_k\):

\[
\mathcal L_{\mathrm{CE}}=-\log\pi_k.
\]

Nếu mục tiêu là phân phối nhãn \(q_k\) thay vì một nhãn duy nhất:

\[
H(q,\pi)=-\sum_{k=1}^{K}q_k\log\pi_k.
\]

Một nhãn *one-hot* khôi phục công thức \(-\log\pi_k\). Với mạng phân loại đa lớp, hàm như `CrossEntropyLoss` trong PyTorch nhận **logit** thô, tự xử lý log-softmax ổn định.

### 6.5. Poisson NLL cho dữ liệu đếm

Với số đếm \(y\geq0\) nguyên và \(\lambda_\theta(x)>0\):

\[
\mathcal L_{\mathrm{Poisson}}
=\lambda_\theta(x)-y\log\lambda_\theta(x)+\log(y!).
\]

Hạng tử \(\log(y!)\) không đổi theo tham số mạng, nên có thể bỏ trong quá trình tối ưu. Khi báo cáo **giá trị NLL đầy đủ** hoặc so sánh mật độ với mô hình khác, phải dùng định nghĩa thống nhất; với số đếm lớn, tính \(\log(y!)=\log\Gamma(y+1)\) để ổn định số.

### 6.6. Bảng liên hệ nhanh

| Giả định về \(Y\mid X\) | Hàm mất mát tương ứng | Điều kiện cần nhớ |
|---|---|---|
| Normal, phương sai cố định | MSE (tương đương đến hằng số và hệ số dương) | Phần dư đối xứng; ngoại lệ bị phạt theo bình phương |
| Normal, phương sai học được | Gaussian NLL | Phải có hạng tử log-phương-sai |
| Laplace, tỷ lệ cố định | MAE (tương đương đến hằng số và hệ số dương) | Ngoại lệ bị phạt tuyến tính |
| Bernoulli | Binary cross-entropy | Mỗi nhãn là 0/1 |
| Categorical | Cross-entropy đa lớp | Mỗi mẫu thuộc đúng một lớp |
| Poisson | Poisson NLL | Đầu ra đếm nguyên, kỳ vọng bằng phương sai trong mô hình cơ sở |

**Không suy ngược máy móc:** dùng MSE không chứng minh phần dư là Gaussian; dùng MAE không chứng minh dữ liệu là Laplace. Đó là những **giả định thống kê** cần kiểm tra.

## 7. Ví dụ tính tay: cùng quan sát, cách phạt sai số khác nhau

Giả sử mục tiêu hồi quy quan sát \(y=7\), mô hình dự đoán vị trí \(\mu=5\); phần dư là \(r=y-\mu=2\).

- Với **Gaussian** có \(\sigma=1\):
  
  \[
  \mathrm{NLL}_G
  =\tfrac12\log(2\pi)+\tfrac{2^2}{2}
  \approx 2.919.
  \]

- Với **Laplace** có \(b=1\):
  
  \[
  \mathrm{NLL}_L=\log(2)+|2|\approx2.693.
  \]

Hai kết quả không phải phép so sánh công bằng giữa mô hình, vì \(\sigma=1\) và \(b=1\) tạo **phương sai khác nhau**; đây chỉ là minh họa công thức. Khi phần dư tăng từ 2 lên 8, thành phần phạt của Gaussian tăng từ 2 lên 32, còn của Laplace tăng từ 2 lên 8. Điều đó giải thích tại sao MSE nhạy với ngoại lệ hơn MAE.

Với phân loại nhị phân, nếu nhãn đúng là \(y=1\) và mô hình gán \(p=0.9\), NLL bằng \(-\log(0.9)\approx0.105\). Nếu mô hình rất tự tin nhưng sai, gán \(p=0.01\), NLL tăng lên khoảng \(4.605\). Cross-entropy phạt mạnh các dự đoán sai nhưng quá tự tin.

## 8. Minh họa sử dụng phân phối trong PyTorch

Đoạn mã dưới đây minh họa cách nhận **logit**, tham số Gaussian và **log-rate** của Poisson. Các tensor là dữ liệu giả định để quan sát công thức; trong một mạng thực tế, chúng thường là đầu ra của các nhánh dự đoán.

```python
import math
import torch
import torch.nn.functional as F

# 1) Hai nhãn nhị phân: dùng logit trực tiếp.
binary_logits = torch.tensor([1.2, -0.4])
binary_targets = torch.tensor([1.0, 0.0])
bce = F.binary_cross_entropy_with_logits(
    binary_logits, binary_targets
)

# 2) Ba lớp loại trừ nhau: mục tiêu là chỉ số lớp.
class_logits = torch.tensor([[0.2, 2.0, -0.3]])
class_target = torch.tensor([1], dtype=torch.long)
ce = F.cross_entropy(class_logits, class_target)

# 3) Hồi quy Gaussian: mạng có thể dự đoán mean và log(variance).
mu = torch.tensor([3.1, 4.8])
log_var = torch.tensor([-0.7, 0.2]).clamp(min=-8.0, max=8.0)
target_real = torch.tensor([3.0, 5.0])
gaussian_nll = 0.5 * (
    math.log(2 * math.pi)
    + log_var
    + (target_real - mu).square() * torch.exp(-log_var)
)
gaussian_nll = gaussian_nll.mean()

# 4) Dữ liệu đếm: log_rate là log(lambda), target là số nguyên >= 0.
log_rate = torch.tensor([math.log(2.0), math.log(4.0)])
target_count = torch.tensor([3.0, 2.0])
poisson_nll = F.poisson_nll_loss(
    log_rate,
    target_count,
    log_input=True,
    full=False,  # Bỏ hạng tử log(y!) không phụ thuộc mô hình.
)

print("BCE =", bce.item())
print("Categorical CE =", ce.item())
print("Gaussian NLL =", gaussian_nll.item())
print("Poisson NLL (up to constant) =", poisson_nll.item())
```

Khi chuyển đoạn mã thành mô hình huấn luyện, đầu ra thường cần các ràng buộc phù hợp: sigmoid/softmax để diễn giải xác suất, `softplus` hoặc hàm mũ để tạo tham số dương, và cách kiểm soát giá trị cực lớn/cực nhỏ. Nếu dùng `CrossEntropyLoss` hay `BCEWithLogitsLoss`, **không áp dụng softmax/sigmoid trước khi truyền logit vào loss**.

**Lưu ý thực nghiệm:** Ví dụ mã nhằm làm rõ cấu trúc loss, chưa phải phép so sánh mô hình đã huấn luyện. Việc chọn một phân phối phải dựa trên dữ liệu validation và kiểm tra phần dư/xác suất; không thể kết luận phân phối nào tốt nhất từ các tensor giả định.

## 9. Ứng dụng theo miền học sâu

| Miền | Ví dụ bài toán | Mô hình xác suất có thể phù hợp |
|---|---|---|
| **Ảnh** | Phân loại ảnh thành một trong 100 lớp | Categorical cho nhãn; Gaussian/Laplace cho một số tác vụ tái tạo pixel, tùy cơ chế nhiễu |
| **Âm thanh** | Ước lượng biên độ tín hiệu sạch từ tín hiệu có nhiễu | Gaussian hoặc mô hình đuôi dày cho phần dư; cấu trúc phụ thuộc theo thời gian cần được xét riêng |
| **Văn bản** | Dự đoán token tiếp theo | Categorical trên từ vựng ở mỗi bước; xác suất chuỗi bằng tích xác suất có điều kiện theo từng token |
| **Chuỗi thời gian** | Dự báo số đơn hàng mỗi giờ | Poisson/Negative Binomial, có thể thêm thời lượng quan sát; mô hình phụ thuộc theo thời gian |
| **Chuỗi thời gian** | Dự báo giá trị cảm biến | Gaussian có phương sai phụ thuộc đầu vào; Student-t nếu nhiều ngoại lệ |
| **Đồ thị** | Dự đoán sự tồn tại của cạnh | Bernoulli cho từng cạnh theo đặc trưng của cặp nút; các cạnh không nhất thiết độc lập thực sự |
| **Mô hình sinh** | Biểu diễn tiềm ẩn trong VAE | Normal cho tiên nghiệm tiềm ẩn và/hoặc hậu nghiệm xấp xỉ; likelihood của dữ liệu phải phù hợp từng loại quan sát |

Với mô hình có biến tiềm ẩn như VAE, người học còn gặp **phân phối tiên nghiệm** \(p(z)\), **hậu nghiệm xấp xỉ** \(q_\phi(z\mid x)\) và độ lệch KL. Các phân phối này mô tả **biến tiềm ẩn** khác với phân phối quan sát \(p_\theta(x\mid z)\); không nên dùng một phân phối cho tất cả chỉ vì cách tính thuận tiện.

## 10. Quy trình lựa chọn và kiểm tra mô hình nhiễu

**Bước 1 – Xác định đơn vị và miền giá trị.** Nhãn hay số đo? Rời rạc hay liên tục? Có thể âm, bằng 0, lớn hơn 1? Có sự kiện bị kiểm duyệt hoặc độ dài khoảng quan sát khác nhau không?

**Bước 2 – Đề xuất ít nhất một phân phối cơ sở.** Chọn Bernoulli/Categorical cho nhãn; Gaussian cho hồi quy thực; Poisson cho đếm; thử Laplace/Student-t khi có ngoại lệ; dùng Gamma/Log-normal cho biến dương lệch phải. Ghi rõ tham số hóa *rate/scale*.

**Bước 3 – Huấn luyện và lựa chọn trên tập train/validation.** Các phép chuẩn hóa dữ liệu phải fit trên tập train. Nếu mô hình dự đoán phương sai, kiểm tra độ ổn định của tham số tỷ lệ; khi tối ưu các mô hình khác nhau, cố định giao thức chia dữ liệu và ngân sách huấn luyện hợp lý.

**Bước 4 – Kiểm tra giả định và độ phù hợp.**

- Xem phân phối **phần dư** theo nhóm đầu vào, mức dự đoán và thời gian. Phần dư chuẩn hóa \((y-\mu_\theta(x))/\sigma_\theta(x)\) chỉ nên giống Normal chuẩn khi giả định Normal đúng và tham số được ước lượng phù hợp.
- Kiểm tra **độ lệch và đuôi**: dữ liệu có ngoại lệ hoặc nhiều đỉnh không? Một Gaussian đơn có che khuất nhiều chế độ phát sinh?
- Với dữ liệu đếm, so sánh **trung bình với phương sai**, tỷ lệ số 0 và tác động của thời gian phơi nhiễm.
- Với phân loại, kiểm tra **calibration**: những dự đoán gần 80% có đúng khoảng 80% trong các nhóm đủ lớn không?
- Với hồi quy xác suất, kiểm tra tỷ lệ bao phủ của **khoảng dự đoán** (*prediction interval*) và độ sắc của khoảng; tránh chọn chỉ theo MSE.

**Bước 5 – Đánh giá cuối trên tập test chưa dùng để lựa chọn.** Báo cáo metric ứng với nhiệm vụ như accuracy/F1, MAE/RMSE, NLL hoặc *proper scoring rule* phù hợp. Một loss tối ưu thấp không bảo đảm sai số ứng dụng thấp hoặc xác suất được hiệu chuẩn tốt.

### 10.1. Những lỗi dễ gặp

1. **Dùng Gaussian cho mọi đầu ra:** dự đoán số đếm âm, tỷ lệ lớn hơn 1 hoặc biến dương có đuôi lệch.
2. **Nhầm phân phối trên quan sát với phân phối trên tham số:** Bernoulli khác Beta; Categorical khác Dirichlet.
3. **Nhầm scale với variance:** Laplace có phương sai \(2b^2\), Normal có phương sai \(\sigma^2\), Student-t có quy tắc phụ thuộc \(\nu\).
4. **Dùng sai activation/loss:** áp dụng sigmoid trước `BCEWithLogitsLoss` hoặc softmax trước `CrossEntropyLoss`; bỏ hạng tử log-phương-sai khi học độ bất định.
5. **Bỏ qua sự phụ thuộc:** coi chuỗi thời gian, pixel hoặc cạnh đồ thị là các mẫu độc lập khi cấu trúc phụ thuộc có thể quyết định chất lượng ước lượng.
6. **Cho NLL thấp đồng nghĩa dự đoán tốt:** mô hình có thể tận dụng tỷ lệ chưa đúng hoặc cho xác suất sắc nhưng kém hiệu chuẩn; cần xem metric ứng dụng và chẩn đoán phân phối.
7. **Đánh giá độ phù hợp trên dữ liệu train:** quá khớp làm giả định nhiễu trông hợp lý hơn thực tế; nên kiểm tra trên validation/test đúng vai trò của từng tập.

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Một mạng dự đoán xác suất email là thư rác. Nên dùng phân phối nào cho nhãn 0/1, và loss nào thường tương ứng?

**Câu 2.** Một cảm biến phát sinh số sự kiện theo phút với trung bình 4 nhưng phương sai thực nghiệm 15. Poisson thuần có giả định nào bị nghi ngờ? Nên kiểm tra mô hình thay thế nào?

**Câu 3.** Vì sao mạng dự đoán cả \(\mu(x)\) và \(\sigma^2(x)\) không thể chỉ tối thiểu hóa \((y-\mu(x))^2/\sigma^2(x)\)?

**Câu 4.** Một hệ thống dự đoán thời gian chờ luôn dương, lệch phải. Hãy nêu hai phân phối ứng viên và một đặc điểm phải kiểm tra.

**Câu 5.** Tại sao dự báo token tiếp theo trong mô hình ngôn ngữ thường dùng Categorical, còn dự báo một véc-tơ xác suất lớp tiềm ẩn có thể dùng Dirichlet?

**Câu 6.** Nếu dữ liệu kiểm tra có nhiều ngoại lệ lớn, MAE thấp hơn của một mô hình có chứng minh nhiễu phải là Laplace không?

### Gợi ý tự đối chiếu

1. **Bernoulli**, dùng **binary cross-entropy** trên logit.
2. Poisson cơ sở yêu cầu **trung bình bằng phương sai**; dữ liệu có dấu hiệu *overdispersion*. Có thể xem xét **Negative Binomial** và nguyên nhân sai khác độ phơi nhiễm, chế độ phát sinh.
3. Mô hình có thể tăng phương sai không giới hạn để giảm hạng tử sai số được chia; **Gaussian NLL đầy đủ** có hạng tử \(\tfrac12\log\sigma^2(x)\) để cân bằng.
4. **Gamma**, **Log-normal** là hai ứng viên; kiểm tra hình dạng đuôi, mức lệch phải, giá trị đúng 0 và việc kiểm duyệt.
5. Token là **một nhãn trong từ vựng**; Dirichlet biểu diễn **phân phối trên véc-tơ xác suất** các nhãn.
6. **Không.** MAE có thể hợp về tiêu chí dự đoán nhưng không chứng minh hình dạng phân phối. Cần phân tích phần dư, NLL, kiểm định hiệu chuẩn trên tập độc lập.

## 12. Ghi nhớ

- **Dữ liệu rời rạc:** Bernoulli/Binomial cho hai kết quả và số thành công, Categorical/Multinomial cho các lớp, Poisson cho số lần phát sinh sự kiện.
- **Dữ liệu liên tục:** Normal cho nhiễu cộng đối xứng, Laplace hoặc Student-t cho đuôi dày, Gamma/Log-normal cho đại lượng dương lệch phải, Exponential cho một số thời gian chờ.
- **Phân phối trên xác suất:** Beta cho một xác suất, Dirichlet cho véc-tơ xác suất.
- **Likelihood nối xác suất với tối ưu:** lựa chọn phân phối chi phối hàm mất mát, ý nghĩa tham số và cách đánh giá mô hình.

Khi thiết kế mạng nơ-ron cho một bài toán mới, hãy hỏi: **đầu ra có miền giá trị gì, nhiễu được tạo ra bằng cơ chế nào, tham số nào cần học, và dữ liệu validation có ủng hộ giả định phân phối không?** Đây là nền tảng để đánh giá mạng sâu bằng kết quả thực nghiệm thay vì chỉ bằng kiến trúc hoặc một chỉ số sai số.
