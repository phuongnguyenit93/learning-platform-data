# Variational autoencoder và suy luận biến ẩn xác suất

Autoencoder truyền thống học cách nén dữ liệu vào một vector latent rồi tái tạo lại đầu vào. Tuy nhiên, một encoder xác định thường chỉ ánh xạ mỗi mẫu sang một điểm duy nhất; nó không mô tả trực tiếp mức độ bất định của biểu diễn, cũng không tự cung cấp một phân phối sinh có thể lấy mẫu có kiểm soát.

**Variational autoencoder (VAE)** xây dựng autoencoder dưới góc nhìn mô hình sinh xác suất. Thay vì mã hóa mẫu \(x\) thành một vector latent cố định, encoder ước lượng một phân phối hậu nghiệm xấp xỉ \(q_\phi(z\mid x)\). Ta lấy mẫu biến ẩn \(z\) từ phân phối đó, rồi decoder mô hình hóa phân phối dữ liệu \(p_\theta(x\mid z)\). Một prior \(p(z)\) định hình không gian latent và cho phép sinh mẫu mới.

VAE học bằng cách tối đa hóa **Evidence Lower Bound (ELBO)**, gồm hai thành phần: khả năng tái tạo dữ liệu và mức độ gần của posterior xấp xỉ với prior. Mục tiêu này kết hợp học biểu diễn với suy luận xác suất, đồng thời tạo ra một mô hình có thể sinh dữ liệu bằng cách lấy mẫu từ prior.

Bài học thuộc chương **Autoencoder** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Ý chính:** VAE không chỉ học cách tái tạo đầu vào. Nó học một phân phối latent có điều kiện theo dữ liệu và một phân phối sinh dữ liệu từ latent. Chất lượng VAE phụ thuộc vào prior, posterior approximation, likelihood decoder, ELBO và cách đánh giá cả reconstruction lẫn generation.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt autoencoder xác định và variational autoencoder.
2. Mô tả mô hình biến ẩn sinh dữ liệu \(p_\theta(x,z)\).
3. Phân biệt prior, likelihood, posterior thật và posterior xấp xỉ.
4. Diễn giải quy tắc Bayes trong suy luận biến ẩn.
5. Dẫn xuất ELBO từ log marginal likelihood bằng Jensen's inequality.
6. Tách ELBO thành reconstruction term và KL regularization.
7. Tính KL divergence giữa hai phân phối Gaussian đường chéo.
8. Giải thích reparameterization trick và gradient pathwise.
9. Chọn likelihood decoder phù hợp với dữ liệu nhị phân, liên tục hoặc phân loại.
10. Xây dựng VAE cơ bản bằng PyTorch và huấn luyện bằng negative ELBO.
11. Lấy mẫu từ prior, tái tạo từ posterior và nội suy trong latent space.
12. So sánh β-VAE, conditional VAE, hierarchical VAE và posterior flows.
13. Nhận diện posterior collapse, over-regularization và latent space không được sử dụng.
14. Đánh giá VAE bằng ELBO, importance-weighted bounds và kiểm tra mẫu sinh.
15. Thiết kế thí nghiệm có kiểm soát, tránh leakage và ghi lại cấu hình tái lập.

## 2. Từ autoencoder xác định đến mô hình xác suất

### 2.1. Autoencoder truyền thống

Một autoencoder thường gồm:

\[
z=f_\phi(x),\qquad \hat x=g_\theta(z).
\]

Encoder ánh xạ đầu vào \(x\) thành latent vector \(z\). Decoder biến \(z\) thành reconstruction \(\hat x\). Mô hình được huấn luyện để giảm reconstruction loss, chẳng hạn:

\[
\mathcal L_{\mathrm{rec}}=\|x-\hat x\|_2^2.
\]

Biểu diễn xác định có thể hữu ích cho nén, khử nhiễu và học đặc trưng. Nhưng nếu không có regularization thích hợp, latent codes có thể nằm ở những vùng rời rạc, không có cấu trúc phân phối thuận tiện để lấy mẫu.

### 2.2. Vấn đề khi sinh mẫu từ latent space

Giả sử ta huấn luyện autoencoder trên ảnh và thu được latent vector cho từng ảnh. Nếu lấy ngẫu nhiên một vector từ Gaussian chuẩn rồi đưa qua decoder, vector đó có thể nằm ở vùng latent chưa từng được encoder sử dụng. Decoder không có lý do gì phải sinh ảnh hợp lệ tại vùng này.

Một cách thử là lấy trung bình hoặc nội suy giữa latent codes, nhưng điều đó không bảo đảm mọi vùng đều có ý nghĩa. VAE giải quyết vấn đề bằng cách ràng buộc các posterior theo một prior đã định nghĩa.

### 2.3. Biểu diễn xác suất

VAE thay ánh xạ xác định bằng phân phối:

\[
q_\phi(z\mid x).
\]

Với mỗi đầu vào x, encoder dự đoán tham số phân phối latent, thường là mean \(\mu_\phi(x)\) và variance \(\sigma_\phi^2(x)\). Decoder mô hình hóa:

\[
p_\theta(x\mid z).
\]

Do đó, cùng một x có thể tạo ra nhiều latent samples z gần nhau nhưng khác nhau, thể hiện bất định của biểu diễn.

## 3. Mô hình sinh với biến ẩn

### 3.1. Các thành phần

Mô hình latent-variable generative thường định nghĩa:

- **Prior:** \(p(z)\), phân phối trước trên latent variables;
- **Likelihood/decoder:** \(p_\theta(x\mid z)\), xác suất dữ liệu x khi biết z;
- **Joint distribution:** \(p_\theta(x,z)=p(z)p_\theta(x\mid z)\);
- **Marginal likelihood/evidence:** \(p_\theta(x)=\int p_\theta(x\mid z)p(z)\,dz\);
- **Posterior:** \(p_\theta(z\mid x)\), phân phối latent sau khi quan sát x.

Sơ đồ sinh:

\[
z\sim p(z),\qquad x\sim p_\theta(x\mid z).
\]

Quá trình sinh mẫu bắt đầu từ prior, rồi decoder lấy z để tạo một phân phối trên x.

### 3.2. Prior

Prior thường là Gaussian chuẩn:

\[
p(z)=\mathcal N(z;0,I).
\]

Lựa chọn này đơn giản, dễ lấy mẫu và có KL divergence dạng đóng với posterior Gaussian đường chéo. Tuy nhiên, prior Gaussian chuẩn không phải lúc nào cũng phản ánh đúng cấu trúc dữ liệu; có thể dùng mixture prior, learned prior hoặc prior có điều kiện.

### 3.3. Likelihood

Decoder không nhất thiết trả về một điểm tái tạo. Nó trả tham số của phân phối \(p_\theta(x\mid z)\). Ví dụ:

- Bernoulli cho từng chiều dữ liệu nhị phân;
- Gaussian cho dữ liệu liên tục;
- Laplace cho likelihood có đuôi dày hơn;
- Categorical cho token/nhãn rời rạc;
- Likelihood chuyên biệt cho ảnh rời rạc, chuỗi hoặc dữ liệu có cấu trúc.

Chọn likelihood là giả định về cách dữ liệu được sinh ra. Reconstruction loss phải tương ứng với negative log-likelihood của phân phối đó.

## 4. Posterior và bài toán suy luận biến ẩn

### 4.1. Quy tắc Bayes

Sau khi quan sát x, posterior của latent variable là:

\[
p_\theta(z\mid x)
=
\frac{p_\theta(x\mid z)p(z)}{p_\theta(x)}.
\]

Mẫu số:

\[
p_\theta(x)=\int p_\theta(x\mid z)p(z)\,dz
\]

là marginal likelihood. Với decoder phi tuyến và latent dimension nhiều chiều, tích phân này thường không có nghiệm đóng hoặc khó tính chính xác.

### 4.2. Vì sao cần approximate inference?

Muốn tìm posterior chính xác, cần biết \(p_\theta(x)\), tức tích phân qua mọi z. Chi phí tính toán có thể rất lớn. VAE dùng một neural network để xấp xỉ posterior:

\[
q_\phi(z\mid x)\approx p_\theta(z\mid x).
\]

Encoder trong VAE chính là **inference network** hoặc **recognition model**. Nó nhận x và dự đoán tham số của \(q_\phi(z\mid x)\).

### 4.3. Amortized inference

Nếu giải bài toán tối ưu posterior riêng cho từng x, ta phải lặp tối ưu latent parameters mỗi lần gặp mẫu mới. Amortized inference học một mạng encoder dùng chung tham số \(\phi\), dự đoán posterior cho mọi mẫu.

Ưu điểm là inference nhanh sau khi huấn luyện. Hạn chế là encoder có thể xấp xỉ chưa đủ chính xác vì một bộ tham số dùng chung phải xử lý nhiều loại dữ liệu.

### 4.4. Posterior thật và posterior xấp xỉ

Không nên gọi \(q_\phi(z\mid x)\) là posterior chính xác. Nó là phân phối biến phân được chọn trong một họ phân phối có thể tính toán. Nếu họ xấp xỉ quá đơn giản (ví dụ Gaussian đường chéo), posterior đa đỉnh hoặc có tương quan phức tạp có thể không được mô tả tốt.

## 5. Dẫn xuất Evidence Lower Bound (ELBO)

Mục tiêu sinh dữ liệu là tối đa hóa log marginal likelihood:

\[
\log p_\theta(x)
=
\log\int p_\theta(x,z)\,dz.
\]

Ta nhân và chia integrand với \(q_\phi(z\mid x)\):

\[
\log p_\theta(x)
=
\log
\mathbb E_{q_\phi(z\mid x)}
\left[
\frac{p_\theta(x,z)}{q_\phi(z\mid x)}
\right].
\]

Áp dụng Jensen's inequality vì log là hàm concave:

\[
\log p_\theta(x)
\ge
\mathbb E_{q_\phi(z\mid x)}
\left[
\log\frac{p_\theta(x,z)}{q_\phi(z\mid x)}
\right].
\]

Vế phải là ELBO:

\[
\mathcal L_{\mathrm{ELBO}}(x)
=
\mathbb E_{q_\phi(z\mid x)}
[\log p_\theta(x,z)-\log q_\phi(z\mid x)].
\]

Dùng \(p_\theta(x,z)=p_\theta(x\mid z)p(z)\):

\[
\boxed{
\mathcal L_{\mathrm{ELBO}}(x)
=
\mathbb E_{q_\phi(z\mid x)}
[\log p_\theta(x\mid z)]
-
D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z))
}
\]

ELBO là cận dưới của log evidence. Tối đa hóa ELBO tương đương tối thiểu hóa negative ELBO.

### 5.1. Ý nghĩa hai thành phần

**Reconstruction / expected log-likelihood:**

\[
\mathbb E_{q_\phi(z\mid x)}[\log p_\theta(x\mid z)].
\]

Thành phần này khuyến khích latent z giữ thông tin cần thiết để decoder giải thích x.

**KL regularization:**

\[
D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z)).
\]

Thành phần này khuyến khích posterior xấp xỉ gần prior, giúp latent space có cấu trúc và hỗ trợ lấy mẫu từ prior.

Hai thành phần có mục tiêu cạnh tranh: giữ nhiều thông tin trong z thường cải thiện reconstruction nhưng có thể làm posterior khác prior; ép KL quá mạnh có thể khiến latent bỏ thông tin.

### 5.2. Negative ELBO

Trong training, thường tối thiểu hóa:

\[
\mathcal L_{\mathrm{VAE}}
=
-\mathbb E_{q_\phi(z\mid x)}
[\log p_\theta(x\mid z)]
+
D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z)).
\]

Tên gọi trong code có thể là reconstruction loss cộng KL loss. Phải xác định reduction (sum/mean) và đơn vị trước khi so sánh các giá trị loss.

### 5.3. ELBO gap

Có thể viết:

\[
\log p_\theta(x)
=
\mathcal L_{\mathrm{ELBO}}(x)
+
D_{\mathrm{KL}}(q_\phi(z\mid x)\|p_\theta(z\mid x)).
\]

Khoảng cách giữa log evidence và ELBO chính là KL từ approximate posterior tới true posterior. ELBO càng gần log evidence thì posterior approximation càng tốt, nhưng ta thường không biết log evidence chính xác để đo gap trực tiếp.

## 6. KL divergence và Gaussian latent variables

### 6.1. Diagonal Gaussian posterior

Một lựa chọn phổ biến:

\[
q_\phi(z\mid x)
=
\mathcal N(
z;\mu_\phi(x),
\operatorname{diag}(\sigma_\phi^2(x))
).
\]

Encoder có hai head:

- **mu:** vector mean;
- **logvar:** log variance.

Dùng log variance thay variance vì giá trị log có thể là số thực bất kỳ, còn variance phải dương. Ta lấy:

\[
\sigma^2=\exp(\log\sigma^2),\qquad
\sigma=\exp(\tfrac12\log\sigma^2).
\]

### 6.2. KL với prior Gaussian chuẩn

Với prior \(p(z)=\mathcal N(0,I)\), KL có công thức đóng:

\[
D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z))
=
\frac12\sum_{j=1}^{D}
\left(
\mu_j^2+\sigma_j^2-1-\log\sigma_j^2
\right).
\]

Dạng tương đương:

\[
-\frac12\sum_j
(1+\log\sigma_j^2-\mu_j^2-\exp(\log\sigma_j^2)).
\]

KL không âm và bằng 0 khi posterior trùng prior: mean bằng 0 và variance bằng 1 ở mọi chiều.

### 6.3. KL theo từng latent dimension

Có thể tính KL từng chiều:

\[
KL_j=
\frac12(\mu_j^2+\sigma_j^2-1-\log\sigma_j^2).
\]

Theo dõi KL từng chiều giúp nhận diện latent units không hoạt động. Nếu KL của một chiều gần 0 trong nhiều mẫu, posterior của chiều đó gần prior và chiều này có thể không mang nhiều thông tin về x.

### 6.4. KL giữa hai Gaussian tổng quát

Với \(q=\mathcal N(\mu_q,\Sigma_q)\) và \(p=\mathcal N(\mu_p,\Sigma_p)\), nếu covariance khả nghịch:

\[
D_{\mathrm{KL}}(q\|p)=
\frac12\left[
\operatorname{tr}(\Sigma_p^{-1}\Sigma_q)
+(\mu_p-\mu_q)^\top\Sigma_p^{-1}(\mu_p-\mu_q)
-k+\log\frac{\det\Sigma_p}{\det\Sigma_q}
\right].
\]

VAE cơ bản thường dùng diagonal Gaussian để tính KL đơn giản và hiệu quả.

## 7. Reparameterization trick

### 7.1. Vấn đề gradient qua phép lấy mẫu

Encoder tạo \(\mu_\phi(x)\) và \(\sigma_\phi(x)\), rồi lấy:

\[
z\sim\mathcal N(\mu_\phi,\operatorname{diag}(\sigma_\phi^2)).
\]

Phép lấy mẫu ngẫu nhiên trực tiếp khiến việc truyền gradient qua tham số phân phối trở nên khó khăn nếu coi sampling là một phép toán không khả vi.

### 7.2. Viết lại bằng noise độc lập

Ta lấy:

\[
\epsilon\sim\mathcal N(0,I)
\]

và định nghĩa:

\[
\boxed{z=\mu_\phi(x)+\sigma_\phi(x)\odot\epsilon.}
\]

Noise \(\epsilon\) không phụ thuộc vào tham số \(\phi\); phép biến đổi từ \(\mu,\sigma\) sang z là khả vi. Nhờ đó gradient có thể truyền từ decoder qua z tới encoder.

### 7.3. Pathwise gradient

Với hàm mục tiêu \(f(z)\):

\[
\mathbb E_{q_\phi(z\mid x)}[f(z)]
=
\mathbb E_{\epsilon\sim\mathcal N(0,I)}
[f(\mu_\phi(x)+\sigma_\phi(x)\odot\epsilon)].
\]

Ta lấy Monte Carlo samples của \(\epsilon\) để ước lượng expectation, rồi backpropagate qua biểu thức có tham số \(\phi\). Đây thường được gọi là pathwise gradient estimator.

### 7.4. Reparameterization trong PyTorch

~~~python
import torch

def reparameterize(mu, logvar):
    std = torch.exp(0.5 * logvar)
    eps = torch.randn_like(std)
    return mu + std * eps
~~~

Hàm randn_like tạo noise Gaussian chuẩn có cùng shape/device/dtype với std. Trong evaluation, có thể dùng posterior mean để tạo reconstruction xác định; nếu muốn ước lượng kỳ vọng reconstruction, lấy nhiều latent samples thay vì chỉ dùng mean.

### 7.5. Latent variables rời rạc

Reparameterization trên áp dụng trực tiếp cho các phân phối liên tục có phép biến đổi khả vi như Gaussian. Với latent variable rời rạc, phép lấy mẫu categorical không có đường gradient pathwise đơn giản như vậy. Một số lựa chọn là score-function estimator (REINFORCE), Gumbel-Softmax/Concrete relaxation hoặc các estimator chuyên biệt. Relaxation có thể tạo biến liên tục gần one-hot nhưng đưa thêm sai lệch do xấp xỉ; cần đánh giá chất lượng suy luận và gradient variance.

## 8. Likelihood decoder và reconstruction loss

### 8.1. Bernoulli likelihood cho dữ liệu nhị phân

Với \(x_j\in\{0,1\}\), decoder dự đoán xác suất:

\[
p_\theta(x_j=1\mid z)=\pi_j(z).
\]

Log-likelihood:

\[
\log p_\theta(x\mid z)=
\sum_j[x_j\log\pi_j+(1-x_j)\log(1-\pi_j)].
\]

Negative log-likelihood chính là binary cross-entropy. Nếu decoder xuất logits \(a_j\), dùng BCEWithLogitsLoss ổn định số học hơn sigmoid rồi BCE.

Với dữ liệu liên tục trong [0,1], Bernoulli likelihood có thể được dùng như một objective thực nghiệm trong một số bài toán ảnh, nhưng nó không phải mô hình xác suất liên tục đúng nghĩa cho mọi dữ liệu. Cần nêu rõ giả định và tiền xử lý.

### 8.2. Gaussian likelihood cho dữ liệu liên tục

Giả sử:

\[
p_\theta(x\mid z)=
\mathcal N(x;\mu_\theta(z),\sigma_x^2 I).
\]

Negative log-likelihood (bỏ các hằng số nếu variance cố định) tỷ lệ với:

\[
\frac{1}{2\sigma_x^2}\|x-\mu_\theta(z)\|_2^2.
\]

Vì vậy MSE tương ứng với Gaussian likelihood có variance cố định, khác nhau ở hệ số và hằng số. Nếu variance học được, decoder có thể dự đoán cả mean và log variance, nhưng cần regularize để tránh variance quá lớn.

### 8.3. Laplace likelihood

Nếu giả định noise có phân phối Laplace với scale b:

\[
p(x\mid z)=\operatorname{Laplace}(\mu_\theta(z),b),
\]

negative log-likelihood chứa thành phần:

\[
\frac{|x-\mu_\theta(z)|}{b}+\log(2b).
\]

Khi scale cố định, mục tiêu gần với MAE. Laplace có đuôi dày hơn Gaussian và có thể phù hợp hơn khi residual có outlier.

### 8.4. Categorical likelihood

Với dữ liệu rời rạc như token, decoder có thể dự đoán categorical distribution. Negative log-likelihood là cross-entropy. Với chuỗi token, likelihood thường phân rã autoregressive theo vị trí; nếu dùng VAE cho text, cần xem xét posterior collapse do decoder ngôn ngữ quá mạnh.

### 8.5. Chọn reconstruction reduction

Với một mẫu có D chiều dữ liệu, thường tính log-likelihood bằng tổng trên các chiều:

\[
\log p_\theta(x\mid z)=\sum_{j=1}^{D}\log p_\theta(x_j\mid z).
\]

Sau đó cộng KL cho từng mẫu và lấy mean trên batch. Nếu reconstruction loss dùng mean theo chiều dữ liệu còn KL dùng sum theo latent dimension, hai thành phần bị thay đổi tỷ lệ. Có thể huấn luyện được nhưng objective không còn cùng quy ước ELBO ban đầu. Phải nhất quán reduction.

## 9. Kiến trúc VAE cơ bản

### 9.1. Encoder

Encoder nhận x và tạo:

\[
\mu_\phi(x),\qquad \log\sigma_\phi^2(x).
\]

Với MLP, ta có hidden layers rồi tách thành hai head. Với ảnh có thể dùng CNN; với chuỗi có thể dùng GRU/LSTM/Transformer; với đồ thị có thể dùng graph neural network.

### 9.2. Sampling layer

Sampling layer dùng reparameterization để lấy z. Trong training, thường lấy mẫu để tối ưu expectation. Trong reconstruction evaluation, có thể dùng posterior mean hoặc Monte Carlo samples tùy mục tiêu.

### 9.3. Decoder

Decoder nhận z và tạo tham số của likelihood \(p_\theta(x\mid z)\). Với Bernoulli decoder, đầu ra là logits; với Gaussian decoder, đầu ra có thể là mean và log variance.

### 9.4. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart LR
    X["Input x"] --> ENC["Encoder q_phi(z|x)"]
    ENC --> MU["Mean mu(x)"]
    ENC --> LV["Log variance logvar(x)"]
    MU --> REP["Reparameterization"]
    LV --> REP
    EPS["epsilon ~ N(0,I)"] --> REP
    REP --> Z["Latent sample z"]
    Z --> DEC["Decoder p_theta(x|z)"]
    DEC --> OUT["Likelihood parameters"]
    OUT --> REC["Reconstruction likelihood"]
    MU --> KL["KL(q(z|x) || p(z))"]
    LV --> KL
    REC --> ELBO["Negative ELBO"]
    KL --> ELBO
~~~

Loss nối reconstruction likelihood với KL regularization. Sampling noise là nguồn ngẫu nhiên trong forward pass; encoder và decoder parameters vẫn được tối ưu bằng gradient.

## 10. PyTorch — xây dựng VAE với Bernoulli decoder

Ví dụ dùng vector quan sát nhị phân (hoặc ảnh đã binarize), phù hợp với Bernoulli observation model. Decoder trả logits; không áp sigmoid trong forward vì loss dùng binary_cross_entropy_with_logits.

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F

class VAE(nn.Module):
    def __init__(self, input_dim, hidden_dim=256, latent_dim=32):
        super().__init__()

        self.encoder_body = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )
        self.fc_mu = nn.Linear(hidden_dim, latent_dim)
        self.fc_logvar = nn.Linear(hidden_dim, latent_dim)

        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, input_dim),
        )

    def encode(self, x):
        h = self.encoder_body(x)
        mu = self.fc_mu(h)
        logvar = self.fc_logvar(h)
        # Giới hạn log-variance để giảm nguy cơ overflow/underflow.
        logvar = torch.clamp(logvar, min=-20.0, max=10.0)
        return mu, logvar

    @staticmethod
    def reparameterize(mu, logvar):
        std = torch.exp(0.5 * logvar)
        eps = torch.randn_like(std)
        return mu + std * eps

    def decode_logits(self, z):
        return self.decoder(z)

    def forward(self, x):
        mu, logvar = self.encode(x)
        z = self.reparameterize(mu, logvar)
        logits = self.decode_logits(z)
        return logits, mu, logvar


model = VAE(input_dim=784, hidden_dim=256, latent_dim=20)
x = torch.randint(0, 2, (16, 784)).float()
logits, mu, logvar = model(x)
print(logits.shape, mu.shape, logvar.shape)
~~~

Giới hạn logvar là biện pháp ổn định số học trong ví dụ, không phải một phần bắt buộc của định nghĩa VAE. Giá trị min/max cần kiểm tra nếu dùng dữ liệu, latent dimension hoặc kiến trúc khác.

## 11. PyTorch — tính negative ELBO đúng quy ước

Với Bernoulli likelihood và prior Gaussian chuẩn, ta tính reconstruction negative log-likelihood bằng BCE sum theo feature, KL sum theo latent dimension, rồi mean theo batch.

~~~python
def vae_loss(x, logits, mu, logvar, beta=1.0):
    # x, logits: (B, input_dim)
    # mu, logvar: (B, latent_dim)

    reconstruction_per_sample = F.binary_cross_entropy_with_logits(
        logits,
        x,
        reduction="none",
    ).sum(dim=1)

    kl_per_sample = -0.5 * torch.sum(
        1.0 + logvar - mu.pow(2) - logvar.exp(),
        dim=1,
    )

    total_per_sample = reconstruction_per_sample + beta * kl_per_sample

    return {
        "loss": total_per_sample.mean(),
        "reconstruction": reconstruction_per_sample.mean(),
        "kl": kl_per_sample.mean(),
    }


loss_parts = vae_loss(x, logits, mu, logvar)
print({
    name: value.item()
    for name, value in loss_parts.items()
})
~~~

Khi \(\beta=1\), đây là negative ELBO Monte Carlo với một latent sample cho reconstruction term và KL analytic. Khi \(\beta\ne1\), objective đã thay đổi thành β-weighted objective, không còn là ELBO chuẩn của cùng mô hình với hệ số KL bằng 1.

### 11.1. Vì sao reconstruction dùng sum theo feature?

Log-likelihood của vector dữ liệu giả định các chiều độc lập có điều kiện theo z là tổng log-likelihood từng chiều. KL cũng là tổng theo latent dimensions. Nếu dùng mean ở một thành phần nhưng sum ở thành phần kia, relative weighting sẽ phụ thuộc input dimension.

### 11.2. Kiểm tra KL

Với posterior gần prior (\(\mu\approx0\), logvar \(\approx0\)), KL nên gần 0. Nếu KL âm đáng kể, kiểm tra công thức, sign hoặc reduction. Sai số rất nhỏ do floating point có thể xuất hiện nhưng KL lý thuyết không âm.

## 12. Training loop

~~~python
from torch.utils.data import DataLoader, TensorDataset

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = model.to(device)

train_loader = DataLoader(
    TensorDataset(train_tensor),
    batch_size=128,
    shuffle=True,
)

optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-3,
    weight_decay=1e-5,
)

for epoch in range(30):
    model.train()
    total = 0.0
    total_rec = 0.0
    total_kl = 0.0
    n_samples = 0

    for (xb,) in train_loader:
        xb = xb.to(device).reshape(xb.size(0), -1)

        optimizer.zero_grad(set_to_none=True)
        logits, mu, logvar = model(xb)
        parts = vae_loss(xb, logits, mu, logvar, beta=1.0)

        parts["loss"].backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=5.0)
        optimizer.step()

        batch_size = xb.size(0)
        total += parts["loss"].item() * batch_size
        total_rec += parts["reconstruction"].item() * batch_size
        total_kl += parts["kl"].item() * batch_size
        n_samples += batch_size

    print(
        epoch,
        total / n_samples,
        total_rec / n_samples,
        total_kl / n_samples,
    )
~~~

train_tensor ở đây là dữ liệu train đã được chuyển sang float và tiền xử lý đúng với likelihood. Với Bernoulli example, quan sát nên là nhị phân 0/1 (ví dụ ảnh đã binarize). Với pixel grayscale liên tục, cần nêu rõ cách binarization hoặc chọn likelihood liên tục/discretized phù hợp; không mặc định BCE soft targets là mô hình Bernoulli chính xác cho mọi dữ liệu.

## 13. Reconstruction và generation

### 13.1. Reconstruction từ posterior mean

Với mẫu x, encoder tạo \(\mu,\logvar\). Có thể dùng \(z=\mu\) để tạo reconstruction ổn định:

~~~python
@torch.no_grad()
def reconstruct_from_mean(model, x):
    model.eval()
    mu, logvar = model.encode(x)
    logits = model.decode_logits(mu)
    return torch.sigmoid(logits)
~~~

Với Bernoulli decoder, sigmoid(logits) là xác suất kỳ vọng cho từng chiều nhị phân. Đây không phải một sample nhị phân; nếu cần sample quan sát, lấy Bernoulli sample từ xác suất đó.

### 13.2. Reconstruction bằng latent sampling

Nếu lấy z từ \(q_\phi(z\mid x)\), các reconstruction có thể thay đổi giữa lần chạy. Lấy nhiều samples để đo uncertainty của decoder đối với x. Với một mẫu cụ thể, posterior mean thường là baseline ổn định.

### 13.3. Sinh mẫu mới từ prior

Không cần input x để sinh dữ liệu:

\[
z\sim p(z)=\mathcal N(0,I),\qquad
x\sim p_\theta(x\mid z).
\]

~~~python
@torch.no_grad()
def generate(model, n_samples, latent_dim, device):
    model.eval()
    z = torch.randn(n_samples, latent_dim, device=device)
    logits = model.decode_logits(z)
    probabilities = torch.sigmoid(logits)
    return probabilities
~~~

Đầu ra trên là xác suất/mean của Bernoulli likelihood. Nếu muốn sample binary observations, dùng torch.bernoulli(probabilities). Khi đánh giá chất lượng sinh, lấy mẫu z từ prior thay vì chỉ decode posterior means của train samples.

## 14. Nội suy và khảo sát latent space

### 14.1. Linear interpolation

Với hai latent vectors \(z_a,z_b\), nội suy:

\[
z(\alpha)=(1-\alpha)z_a+\alpha z_b,\quad \alpha\in[0,1].
\]

Decoder tạo chuỗi mẫu theo đường đi. Nội suy mượt có thể gợi ý latent space liên tục, nhưng không chứng minh mọi vùng latent đều có xác suất cao theo prior.

### 14.2. Spherical interpolation

Nếu latent prior gần Gaussian chuẩn và vector nằm ở các hướng khác nhau, spherical interpolation (slerp) có thể giữ độ lớn gần ổn định hơn linear interpolation. Tuy nhiên, với latent dimension lớn và vector có norm khác nhau, cần kiểm tra cụ thể; không bắt buộc dùng slerp.

### 14.3. Latent traversal

Thay đổi một latent coordinate trong khi giữ các chiều khác cố định để xem decoder output thay đổi thế nào. Nếu một chiều thay đổi có hệ thống một thuộc tính, đó là dấu hiệu chiều có cấu trúc liên quan đến thuộc tính ấy, nhưng không đủ để kết luận latent đã disentangle.

### 14.4. Prior samples và aggregate posterior

Prior là \(p(z)\), còn aggregate posterior:

\[
q_\phi(z)=\int q_\phi(z\mid x)p_{\mathrm{data}}(x)\,dx.
\]

VAE regularize từng posterior so với prior nhưng aggregate posterior vẫn có thể khác prior. Khi lấy z từ prior, decoder có thể nhận nhiều điểm không giống latent codes thường thấy. Kiểm tra prior samples là bước quan trọng để đánh giá generation.

## 15. β-VAE và trade-off giữa reconstruction với regularization

β-VAE thay ELBO bằng objective:

\[
\mathcal L_\beta=
-\mathbb E_q[\log p_\theta(x\mid z)]
+\beta D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z)).
\]

- \(\beta=1\): negative ELBO chuẩn;
- \(\beta>1\): KL penalty mạnh hơn, thường nén thông tin latent nhiều hơn;
- \(\beta<1\): ưu tiên reconstruction hơn, có thể làm posterior lệch prior nhiều hơn.

β lớn đôi khi tạo latent factors có tính phân tách tốt hơn trên một số dataset/metric, nhưng có thể làm reconstruction kém và không bảo đảm disentanglement tổng quát. Không có một beta tối ưu cho mọi dữ liệu.

### 15.1. KL warm-up

Có thể tăng beta dần từ 0 lên 1 trong các epoch đầu để decoder/encoder học reconstruction trước khi KL penalty mạnh:

\[
\beta_t=\min(1,t/T_{\mathrm{warmup}}).
\]

Đây là chiến lược optimization, không thay đổi mục tiêu cuối khi beta đạt 1. Có thể giúp giảm posterior collapse trong một số mô hình.

### 15.2. Cyclical annealing

Beta tăng theo chu kỳ để encoder có những giai đoạn truyền thông tin latent rõ hơn. Cần so sánh với warm-up đơn điệu bằng ablation, vì kết quả phụ thuộc decoder capacity, dữ liệu và training schedule.

### 15.3. Free bits

Free bits cho phép mỗi latent group/dimension có một lượng KL nhỏ trước khi bị phạt đầy đủ. Mục tiêu là tránh ép latent information về zero quá sớm. Cách tính theo group và ngưỡng cần được mô tả rõ; đây là biến thể objective/optimization.

## 16. Conditional VAE

Conditional VAE (CVAE) mô hình hóa dữ liệu có điều kiện c, ví dụ class label, speaker ID, trạng thái máy hoặc metadata.

Mô hình sinh:

\[
p_\theta(x,z\mid c)=p(z\mid c)p_\theta(x\mid z,c).
\]

Posterior xấp xỉ:

\[
q_\phi(z\mid x,c).
\]

ELBO có dạng:

\[
\mathbb E_{q_\phi(z\mid x,c)}
[\log p_\theta(x\mid z,c)]
-
D_{\mathrm{KL}}(q_\phi(z\mid x,c)\|p(z\mid c)).
\]

Một cách đơn giản là nối embedding của condition c vào encoder input và decoder input. Khi generation, cung cấp c mong muốn và lấy z từ prior có điều kiện.

CVAE hữu ích khi cần sinh dữ liệu theo class/condition. Tuy nhiên, nếu condition leakage hoặc condition không được biểu diễn đầy đủ, decoder có thể bỏ qua z hoặc bỏ qua c.

## 17. Hierarchical VAE và expressive posterior

### 17.1. Hierarchical latent variables

Một VAE có nhiều tầng latent có thể định nghĩa:

\[
p(z_2)p(z_1\mid z_2)p_\theta(x\mid z_1,z_2).
\]

Posterior xấp xỉ có thể phân rã:

\[
q_\phi(z_1,z_2\mid x)
=q_\phi(z_2\mid x)q_\phi(z_1\mid z_2,x).
\]

Latent tầng cao có thể biểu diễn cấu trúc toàn cục; tầng thấp mô tả chi tiết. Mô hình sâu hơn tăng khả năng biểu diễn nhưng cũng làm suy luận và tối ưu phức tạp.

### 17.2. Normalizing flows trong posterior

Nếu Gaussian diagonal quá hạn chế, có thể biến đổi một base sample:

\[
z_0\sim q_0(z_0\mid x),\qquad
z_K=f_K\circ\cdots\circ f_1(z_0).
\]

Posterior sau flow có log-density:

\[
\log q_K(z_K\mid x)
=
\log q_0(z_0\mid x)
-
\sum_{k=1}^{K}
\log\left|\det\frac{\partial f_k}{\partial z_{k-1}}\right|.
\]

Flows làm posterior linh hoạt hơn nhưng yêu cầu Jacobian determinant tính được hiệu quả và tăng chi phí. Chỉ dùng khi Gaussian approximation là nút thắt có bằng chứng.

### 17.3. Learned priors

Thay prior Gaussian chuẩn bằng mixture prior hoặc prior học được có thể mô tả aggregate posterior tốt hơn. Nhưng prior phức tạp cần được regularize và đánh giá; prior quá khớp có thể làm latent space khó lấy mẫu hoặc khó diễn giải.

## 18. Posterior collapse

### 18.1. Hiện tượng

Posterior collapse xảy ra khi:

\[
q_\phi(z\mid x)\approx p(z)
\]

với nhiều mẫu x, nên z mang rất ít thông tin về x. KL có thể gần 0; decoder vẫn tái tạo tương đối tốt nếu decoder đủ mạnh hoặc có đường truyền thông tin khác.

Hiện tượng thường gặp ở VAE cho văn bản với autoregressive decoder mạnh, nhưng cũng có thể xảy ra trong các miền khác.

### 18.2. Nguyên nhân

- Decoder giải thích x tốt mà không cần z;
- KL penalty quá mạnh từ đầu;
- Encoder/decoder optimization mất cân bằng;
- Learning rate hoặc architecture khiến encoder không học kịp;
- Teacher forcing cung cấp prefix quá giàu thông tin trong text VAE;
- Latent dimension hoặc prior không phù hợp.

### 18.3. Cách chẩn đoán

Theo dõi:

- KL tổng và KL từng latent dimension;
- Mean/variance posterior;
- Reconstruction khi dùng posterior mean so với prior sample;
- Thay đổi output khi perturb z;
- Mutual information proxy hoặc active units;
- Gradient norm của encoder.

Nếu thay đổi z không làm output đổi đáng kể và KL gần 0, latent có thể không được decoder sử dụng.

### 18.4. Biện pháp thử nghiệm

- KL warm-up hoặc cyclical annealing;
- Free bits;
- Giảm decoder capacity hoặc hạn chế skip connections;
- Tăng năng lực/learning rate encoder phù hợp;
- Dùng word dropout/input dropout trong text VAE;
- Thử prior/likelihood khác nếu giả định không phù hợp.

Không áp dụng mọi kỹ thuật cùng lúc. Dùng ablation để xác định nguyên nhân và kiểm tra trade-off reconstruction, KL, generation quality.

## 19. Disentanglement và giới hạn diễn giải latent

Disentangled representation thường kỳ vọng các latent dimensions mã hóa các yếu tố biến thiên độc lập hoặc dễ diễn giải. β-VAE và một số objective khác cố gắng khuyến khích cấu trúc này.

Tuy nhiên, chỉ từ dữ liệu quan sát không có nhãn, disentanglement không luôn được xác định duy nhất. Một phép biến đổi latent có thể tạo representation khác nhưng vẫn giải thích dữ liệu tương đương. Kết quả phụ thuộc inductive bias, prior, architecture, objective và dữ liệu.

Vì vậy:

- Không gán ý nghĩa nhân quả cho một latent dimension chỉ vì latent traversal trông hợp lý;
- Dùng metric disentanglement với giả định/ground-truth factors được công bố;
- Đánh giá robustness qua seed và architecture;
- Kiểm tra latent intervention có tác động nhất quán không;
- Phân biệt visualization thuyết phục với bằng chứng định lượng.

## 20. Đánh giá VAE

### 20.1. Reconstruction quality

Đo reconstruction bằng negative log-likelihood hoặc metric phù hợp dữ liệu. Với ảnh có thể kiểm tra cả metric pixel và perceptual; với chuỗi có thể dùng sai số theo thời gian/tần số; với dữ liệu tabular cần kiểm tra từng feature type.

Reconstruction đẹp không chứng minh mô hình sinh tốt từ prior. Một VAE có thể tái tạo posterior samples tốt nhưng prior samples kém.

### 20.2. ELBO

ELBO là objective tối ưu và cận dưới log evidence. Báo rõ:

- Reconstruction log-likelihood estimator;
- KL term;
- Tổng ELBO hoặc negative ELBO;
- Số latent samples dùng để ước lượng;
- Reduction theo feature và batch;
- Preprocessing và likelihood assumptions.

Không so sánh ELBO giữa các dataset hoặc preprocessing khác nhau nếu số chiều, lượng tử hóa hoặc likelihood thay đổi mà không giải thích.

### 20.3. Importance Weighted Autoencoder (IWAE) bound

Với K samples \(z_k\sim q_\phi(z\mid x)\), importance weights:

\[
w_k=\frac{p_\theta(x,z_k)}{q_\phi(z_k\mid x)}.
\]

Importance-weighted bound:

\[
\mathcal L_K(x)=
\mathbb E_{z_{1:K}\sim q}
\left[
\log\frac1K\sum_{k=1}^{K}w_k
\right].
\]

Với K=1, bound trở về ELBO. Tăng K cho bound chặt hơn theo lý thuyết dưới các điều kiện chuẩn, nhưng chi phí đánh giá tăng. Đây là lower bound/ước lượng importance-weighted, không phải log likelihood chính xác.

Với Bernoulli decoder và prior Gaussian chuẩn, có thể ước lượng IWAE bound bằng log-sum-exp trên K importance weights:

~~~python
import math
import torch
import torch.nn.functional as F

@torch.no_grad()
def estimate_iwae_bound(model, x, num_samples=100):
    model.eval()
    device = next(model.parameters()).device
    x = x.to(device)
    batch_size = x.size(0)
    mu, logvar = model.encode(x)
    std = torch.exp(0.5 * logvar)

    eps = torch.randn(
        num_samples, *mu.shape, device=device, dtype=mu.dtype
    )
    z = mu.unsqueeze(0) + std.unsqueeze(0) * eps

    flat_z = z.reshape(num_samples * batch_size, -1)
    logits = model.decode_logits(flat_z)
    expanded_x = x.unsqueeze(0).expand(num_samples, *x.shape)
    expanded_x = expanded_x.reshape(num_samples * batch_size, -1)

    log_px_z = -F.binary_cross_entropy_with_logits(
        logits, expanded_x, reduction="none"
    ).sum(dim=1).reshape(num_samples, batch_size)

    log_pz = -0.5 * (
        math.log(2.0 * math.pi) + z.pow(2)
    ).sum(dim=-1)

    log_qz_x = -0.5 * (
        math.log(2.0 * math.pi)
        + logvar.unsqueeze(0)
        + (z - mu.unsqueeze(0)).pow(2) / logvar.exp().unsqueeze(0)
    ).sum(dim=-1)

    log_weights = log_px_z + log_pz - log_qz_x
    per_sample_bound = torch.logsumexp(log_weights, dim=0) - math.log(num_samples)
    return per_sample_bound.mean()
~~~

Hàm trên giả định x là vector nhị phân đã flatten, q là diagonal Gaussian và p(z) là standard normal. Nó trả trung bình bound trên batch; khi so sánh model, dùng cùng K và cùng preprocessing. K lớn hơn tốn memory hơn vì tạo nhiều latent samples đồng thời.

### 20.4. Generation quality

Đánh giá prior samples bằng:

- Kiểm tra trực quan hoặc nghe/xem mẫu;
- Precision/recall của generative distribution khi có metric phù hợp;
- FID/KID cho ảnh trong điều kiện protocol đúng;
- Phân phối thống kê/coverage cho dữ liệu tabular/time series;
- Diversity và mode coverage;
- Tính hợp lệ theo ràng buộc miền.

Không dựa vào một metric duy nhất. Mẫu sắc nét nhưng ít đa dạng hoặc đa dạng nhưng không hợp lệ đều là vấn đề.

### 20.5. Latent diagnostics

Có thể báo:

- KL tổng và KL theo chiều;
- Active units;
- Norm của latent samples;
- Khoảng cách aggregate posterior tới prior;
- Interpolation continuity;
- Sensitivity của decoder với từng chiều;
- Reconstruction consistency qua nhiều samples.

## 21. PyTorch — Gaussian likelihood cho dữ liệu liên tục

Với dữ liệu liên tục, decoder có thể dự đoán mean và log variance. Ví dụ này minh họa Gaussian diagonal observation model.

~~~python
import math

class GaussianDecoder(nn.Module):
    def __init__(self, latent_dim, hidden_dim, output_dim):
        super().__init__()
        self.body = nn.Sequential(
            nn.Linear(latent_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )
        self.mean_head = nn.Linear(hidden_dim, output_dim)
        self.logvar_head = nn.Linear(hidden_dim, output_dim)

    def forward(self, z):
        h = self.body(z)
        mean = self.mean_head(h)
        logvar = torch.clamp(
            self.logvar_head(h),
            min=-10.0,
            max=8.0,
        )
        return mean, logvar


def gaussian_nll_per_sample(x, mean, logvar):
    # Gaussian diagonal, sum over data dimensions.
    elementwise = 0.5 * (
        math.log(2.0 * math.pi)
        + logvar
        + (x - mean).pow(2) * torch.exp(-logvar)
    )
    return elementwise.sum(dim=1)
~~~

Với Gaussian likelihood, decoder variance có thể học uncertainty theo từng feature. Nếu variance dự đoán quá lớn, log variance term phạt nhưng mô hình vẫn có thể dùng variance để giảm residual penalty. Theo dõi cả mean error lẫn predicted variance.

### 21.1. Gaussian VAE loss

~~~python
def gaussian_vae_loss(x, mean, logvar_x, mu_z, logvar_z, beta=1.0):
    reconstruction = gaussian_nll_per_sample(x, mean, logvar_x)

    kl = -0.5 * torch.sum(
        1.0 + logvar_z - mu_z.pow(2) - logvar_z.exp(),
        dim=1,
    )

    return (reconstruction + beta * kl).mean()
~~~

Ở đây logvar_x là log variance của likelihood decoder, còn logvar_z là log variance của posterior latent. Không tráo hai biến vì chúng thuộc hai phân phối khác nhau.

## 22. Conditional VAE — khung PyTorch minh họa

Một cách đơn giản là nối condition embedding vào encoder input và decoder latent input. Ví dụ dưới đây giả định condition đã được biểu diễn thành vector one-hot hoặc embedding.

~~~python
class ConditionalVAE(nn.Module):
    def __init__(
        self,
        input_dim,
        condition_dim,
        hidden_dim=256,
        latent_dim=32,
    ):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim + condition_dim, hidden_dim),
            nn.ReLU(),
        )
        self.mu = nn.Linear(hidden_dim, latent_dim)
        self.logvar = nn.Linear(hidden_dim, latent_dim)

        self.decoder = nn.Sequential(
            nn.Linear(latent_dim + condition_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, input_dim),
        )

    def encode(self, x, condition):
        h = self.encoder(torch.cat([x, condition], dim=-1))
        return self.mu(h), torch.clamp(self.logvar(h), -20, 10)

    def decode_logits(self, z, condition):
        return self.decoder(torch.cat([z, condition], dim=-1))

    def forward(self, x, condition):
        mu, logvar = self.encode(x, condition)
        z = VAE.reparameterize(mu, logvar)
        logits = self.decode_logits(z, condition)
        return logits, mu, logvar
~~~

Ví dụ này dùng prior Gaussian chuẩn không phụ thuộc c. Nếu muốn \(p(z\mid c)\) học được, thêm prior network dự đoán mean/logvar theo condition và tính KL giữa hai Gaussian, thay vì dùng công thức KL tới \(\mathcal N(0,I)\) mặc định.

## 23. Các lỗi thường gặp

1. **Coi VAE là autoencoder có thêm noise:** bỏ qua prior, likelihood và posterior inference.
2. **Nhầm \(q_\phi(z\mid x)\) với posterior thật:** đây chỉ là approximation.
3. **Sai dấu ELBO:** tối thiểu hóa reconstruction log-likelihood thay vì negative log-likelihood.
4. **Sai KL formula:** quên dấu, log variance hoặc sum theo latent dimension.
5. **Lấy mẫu trực tiếp không reparameterize:** gradient không truyền đúng tới encoder.
6. **Dùng variance thay log variance trong công thức:** dễ tạo âm hoặc mất ổn định số.
7. **Dùng sigmoid trước BCEWithLogitsLoss:** sigmoid bị áp dụng hai lần.
8. **Mean reconstruction theo feature nhưng sum KL:** objective bị scale khác với ELBO dự kiến.
9. **Chọn Bernoulli cho mọi dữ liệu liên tục:** likelihood không phù hợp giả định dữ liệu.
10. **So sánh MSE và BCE mà không xem likelihood:** metric/loss không cùng ý nghĩa.
11. **KL quá mạnh ngay từ đầu:** posterior collapse hoặc reconstruction kém.
12. **KL gần 0 mà không kiểm tra latent usage:** encoder có thể bị bỏ qua.
13. **Decoder quá mạnh:** tái tạo tốt nhưng latent không mang thông tin.
14. **Chỉ xem posterior reconstructions:** bỏ qua chất lượng prior samples.
15. **Lấy latent random không theo prior đã train:** sinh dữ liệu ngoài vùng latent hợp lệ.
16. **Cho rằng latent dimensions tự động disentangle:** không có bảo đảm tổng quát.
17. **Dùng posterior mean như sample generative:** mean là đại diện xác định, không phải latent draw.
18. **Không kiểm soát logvar:** variance quá lớn/nhỏ gây overflow hoặc gradient bất ổn.
19. **Đánh giá ELBO không công bố reduction/preprocessing:** kết quả không thể so sánh.
20. **Dùng test để chọn beta, latent dimension hoặc threshold:** leakage vào đánh giá cuối.
21. **Không cố định seed hoặc số Monte Carlo samples:** metric likelihood dao động không kiểm soát.
22. **Bỏ qua missing values trong reconstruction loss:** model học tái tạo giá trị được điền giả.

## 24. Thiết kế thí nghiệm VAE

Một thí nghiệm so sánh nên xác định rõ:

- Dataset và preprocessing;
- Observation likelihood;
- Prior family;
- Posterior family;
- Latent dimension;
- Encoder/decoder architecture;
- KL weight/schedule;
- Optimizer, learning rate và training budget;
- Số latent samples trong training/evaluation;
- Reconstruction metric và generation metric;
- Seed và checkpoint selection.

### 24.1. Ablation cần thiết

Có thể so sánh:

1. Deterministic autoencoder baseline;
2. VAE với \(\beta=1\);
3. β-VAE với vài mức beta;
4. KL warm-up so với không warm-up;
5. Latent dimensions khác nhau;
6. Gaussian decoder fixed variance so với learned variance;
7. Prior sample quality so với posterior reconstruction.

Chỉ thay một nhóm yếu tố trong mỗi phép so sánh nếu muốn diễn giải nguyên nhân. Dùng validation để chọn cấu hình và giữ test cho đánh giá cuối.

### 24.2. Theo dõi training

Ghi theo epoch/step:

- Total negative ELBO;
- Reconstruction NLL;
- KL divergence;
- KL theo latent dimension;
- Gradient norm;
- Reconstruction quality;
- Prior sample quality;
- Posterior mean/variance statistics.

Nếu reconstruction loss giảm nhưng KL sụp về zero và prior samples kém, cần kiểm tra posterior collapse hoặc decoder bỏ qua latent.

## 25. Dữ liệu, preprocessing và tránh leakage

- Chia train/validation/test trước khi fit scaler hoặc thống kê dữ liệu.
- Chỉ fit normalization trên train; áp dụng nguyên trạng cho validation/test.
- Với dữ liệu ảnh, ghi rõ pixel scaling, binarization/dequantization và likelihood.
- Với âm thanh, ghi sample rate, channel, feature extraction và likelihood trên waveform/features.
- Với văn bản, ghi tokenizer, vocabulary, padding và autoregressive factorization.
- Với chuỗi thời gian, chia theo thời gian và tạo windows riêng trong từng split.
- Với dữ liệu theo người dùng/thiết bị, group split nếu mục tiêu là tổng quát hóa sang thực thể mới.
- Không để các bản sao hoặc windows overlap của cùng nguồn đi vào nhiều split.
- Nếu prior/reference statistics được fit từ embeddings, chỉ dùng train hoặc calibration split theo đúng protocol.

VAE không miễn nhiễm với data leakage. Một mô hình generative có thể ghi nhớ dữ liệu train; cần kiểm tra duplicate, nearest neighbors và khả năng tái tạo mẫu train quá sát nếu dữ liệu nhạy cảm.

## 26. Bài tập thực hành

### Bài 1 — Phân rã ELBO

Viết ELBO của VAE với prior \(p(z)=\mathcal N(0,I)\). Giải thích ý nghĩa reconstruction term và KL term. Nếu KL tăng mạnh trong khi reconstruction NLL giảm, trade-off đang thay đổi như thế nào?

### Bài 2 — KL Gaussian

Một latent dimension có posterior \(q(z\mid x)=\mathcal N(2, 4)\), prior \(p(z)=\mathcal N(0,1)\).

1. Tính KL divergence.
2. Nếu mean bằng 0 và variance bằng 1 thì KL bằng bao nhiêu?
3. Với nhiều chiều độc lập, KL tổng được tính thế nào?

### Bài 3 — Reparameterization

Cho \(\mu=[1,-1]\), \(\sigma=[0.5,2]\) và \(\epsilon=[2,-0.5]\).

1. Tính z theo reparameterization trick.
2. Vì sao \(\epsilon\) được lấy độc lập với encoder parameters?
3. Gradient đi qua những thành phần nào?

### Bài 4 — Chọn likelihood

Chọn likelihood phù hợp và giải thích:

1. Vector nhị phân;
2. Feature cảm biến liên tục, residual gần Gaussian;
3. Feature liên tục có outlier và đuôi dày;
4. Token văn bản rời rạc.

Nêu reconstruction loss tương ứng.

### Bài 5 — Posterior collapse

Một VAE có reconstruction NLL giảm nhưng KL gần 0 ở mọi latent dimensions; thay đổi z gần như không ảnh hưởng decoder output.

1. Hiện tượng có khả năng xảy ra là gì?
2. Nêu ba nguyên nhân có thể.
3. Đề xuất hai biện pháp và cách kiểm chứng bằng ablation.

### Bài 6 — β-VAE

Với \(\beta=4\), KL penalty mạnh hơn VAE chuẩn.

1. Dự đoán xu hướng reconstruction và latent regularization.
2. Vì sao không thể kết luận beta lớn luôn tạo representation tốt hơn?
3. Nêu metric cần theo dõi ngoài total loss.

### Bài 7 — Reconstruction và generation

Một mô hình tái tạo ảnh validation tốt khi dùng posterior mean nhưng prior samples phần lớn không hợp lệ.

1. Hai phép đánh giá này kiểm tra điều gì khác nhau?
2. Nêu hai nguyên nhân có thể khiến prior samples kém.
3. Đề xuất latent diagnostics.

### Bài 8 — Thiết kế thí nghiệm

Thiết kế so sánh deterministic autoencoder, VAE \(\beta=1\) và β-VAE. Nêu biến kiểm soát, ablation, cách chọn checkpoint, cách đánh giá reconstruction/generation và quy tắc giữ test độc lập.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.**
\[
\mathcal L_{\mathrm{ELBO}}=
\mathbb E_{q_\phi(z\mid x)}[\log p_\theta(x\mid z)]
-D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z)).
\]
Reconstruction term khuyến khích z giữ thông tin để giải thích x; KL regularize posterior gần prior. KL tăng trong khi reconstruction NLL giảm thường cho thấy mô hình đang dùng nhiều thông tin latent hơn, nhưng mức đánh đổi phải xem total ELBO và generation quality.

**Bài 2.** Với \(q=\mathcal N(\mu,\sigma^2)\), \(p=\mathcal N(0,1)\):
\[
KL=\frac12(\mu^2+\sigma^2-1-\log\sigma^2)
=\frac12(4+4-1-\log4)
\approx2,807.
\]
Khi mean 0, variance 1, KL = 0. Với diagonal Gaussian nhiều chiều, cộng KL của từng dimension.

**Bài 3.** \(z=\mu+\sigma\odot\epsilon=[1,-1]+[0.5,2]\odot[2,-0.5]=[2,-2]\). Epsilon độc lập với encoder parameters để sampling noise không mang gradient phụ thuộc tham số; gradient đi từ decoder/loss qua z, mu và sigma tới encoder.

**Bài 4.** Bernoulli + BCE cho vector nhị phân; Gaussian + Gaussian NLL (MSE là trường hợp variance cố định, bỏ hằng số) cho feature liên tục gần Gaussian; Laplace + L1-like NLL cho residual có đuôi dày; Categorical + cross-entropy cho token rời rạc.

**Bài 5.** Có thể là posterior collapse. Nguyên nhân gồm decoder quá mạnh, KL penalty quá sớm/quá lớn, encoder optimization yếu hoặc autoregressive decoder dùng prefix thay latent. Có thể thử KL warm-up/free bits và giảm decoder capacity/input dropout; theo dõi KL từng chiều, active units, latent perturbation và prior samples. So sánh từng thay đổi trên validation.

**Bài 6.** KL penalty mạnh hơn thường làm posterior gần prior hơn và nén thông tin; reconstruction có thể kém hơn. Beta lớn không bảo đảm disentanglement vì phụ thuộc dữ liệu, architecture và objective, đồng thời có thể hy sinh thông tin cần thiết. Theo dõi reconstruction NLL, KL, active units, prior sample quality, diversity và metric disentanglement nếu có ground-truth factors.

**Bài 7.** Posterior reconstruction kiểm tra decoder tại latent được encoder suy ra từ x; prior generation kiểm tra decoder trên z lấy từ prior. Prior samples kém có thể do aggregate posterior khác prior hoặc decoder chỉ hoạt động tốt trên vùng posterior codes; cũng có thể do likelihood/decoder capacity không phù hợp. Kiểm tra KL, latent norms, aggregate posterior, interpolation, prior-vs-posterior samples và latent traversal.

**Bài 8.** Giữ cùng split, preprocessing, architecture capacity gần tương đương, optimizer, training budget, seeds và likelihood assumptions. So sánh AE, VAE beta=1 và một số beta; thêm ablation warm-up nếu cần. Chọn checkpoint bằng validation ELBO hoặc metric đã định; báo reconstruction NLL/metric, KL, prior sample quality/diversity và latent diagnostics. Không chọn beta hay checkpoint bằng test.

</details>

## 27. Checklist triển khai VAE

**Mô hình xác suất**

- [ ] Đã xác định latent prior \(p(z)\).
- [ ] Encoder trả posterior parameters và nêu rõ họ phân phối.
- [ ] Decoder trả likelihood parameters phù hợp dữ liệu.
- [ ] Posterior approximation không bị gọi nhầm là posterior thật.
- [ ] ELBO và negative ELBO có dấu nhất quán.

**Sampling và loss**

- [ ] Reparameterization dùng noise độc lập.
- [ ] KL formula đúng prior/posterior và sum theo latent dimensions.
- [ ] Reconstruction NLL sum theo data dimensions theo quy ước đã chọn.
- [ ] PAD/missing values được mask đúng nếu có.
- [ ] Log variance được kiểm soát để ổn định số.
- [ ] Beta/schedule được ghi rõ; beta khác 1 được xem là objective biến thể.

**Đánh giá**

- [ ] Tách posterior reconstruction khỏi prior generation.
- [ ] Báo reconstruction NLL, KL và ELBO với reduction rõ.
- [ ] Kiểm tra prior samples, diversity và validity.
- [ ] Theo dõi KL từng chiều, active units và posterior collapse.
- [ ] Không diễn giải latent dimensions thành yếu tố nhân quả khi chưa có bằng chứng.
- [ ] Nếu báo IWAE, nêu K và xem đây là importance-weighted lower bound.

**Tái lập và dữ liệu**

- [ ] Split dữ liệu trước khi fit preprocessing.
- [ ] Ghi likelihood, prior, posterior family, latent dimension và architecture.
- [ ] Lưu tokenizer/feature config, optimizer, scheduler và seed.
- [ ] Chọn checkpoint/threshold bằng validation.
- [ ] Giữ test độc lập và kiểm tra duplicate/leakage.

Variational autoencoder kết hợp mô hình sinh \(p_\theta(x\mid z)p(z)\) với inference network \(q_\phi(z\mid x)\). ELBO cân bằng khả năng giải thích dữ liệu với độ gần posterior-prior; reparameterization cho phép tối ưu bằng gradient; likelihood xác định cách decoder mô tả quan sát. Khi đánh giá cả reconstruction, prior generation, latent usage và độ ổn định, VAE trở thành một nền tảng xác suất hữu ích để học biểu diễn và sinh dữ liệu trong **AI_DEEP_LEARNING**.

