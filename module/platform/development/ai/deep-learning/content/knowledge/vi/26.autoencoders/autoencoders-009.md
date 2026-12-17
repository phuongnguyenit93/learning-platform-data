# Cân bằng reconstruction loss với KL divergence trong VAE

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron để học biểu diễn từ ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Autoencoder là một họ mô hình học biểu diễn bằng cách nén dữ liệu vào latent space rồi tái tạo lại dữ liệu đầu vào. **Variational Autoencoder (VAE)** mở rộng ý tưởng này bằng cách học một phân phối xác suất trên latent variables, từ đó vừa tái tạo dữ liệu vừa tạo mẫu mới.

Khi huấn luyện VAE, objective thường gồm hai thành phần: **reconstruction loss** đo mức độ tái tạo dữ liệu và **KL divergence** đo mức độ posterior latent lệch khỏi prior. Hai thành phần này tạo ra một trade-off: mô hình cần giữ đủ thông tin trong latent code để tái tạo tốt, đồng thời giữ latent distribution có cấu trúc để lấy mẫu và nội suy có ý nghĩa.

Nếu reconstruction term quá yếu so với KL, latent code có thể mất thông tin cần thiết và mô hình tái tạo kém. Nếu KL quá yếu, encoder có thể mã hóa dữ liệu vào những vùng latent rời rạc hoặc phân phối phức tạp, khiến prior sampling tạo ra latent points mà decoder chưa học cách giải mã. Việc cân bằng hai thành phần vì thế ảnh hưởng trực tiếp đến chất lượng tái tạo, cấu trúc latent space và khả năng sinh mẫu.

**Nguyên tắc:** Trước khi điều chỉnh hệ số \(\beta\), hãy xác định reconstruction loss và KL đang được cộng theo cùng quy ước reduction và đơn vị. Một con số \(\beta\) chỉ có ý nghĩa khi cách tính hai thành phần đã được xác định rõ.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích ELBO và nguồn gốc hai thành phần reconstruction và KL trong VAE.
2. Viết công thức KL giữa posterior Gaussian và prior chuẩn tắc.
3. Chọn reconstruction likelihood phù hợp với kiểu dữ liệu.
4. Phân biệt sum/mean reduction theo batch và theo feature dimensions.
5. Giải thích tác động của \(\beta\) trong beta-VAE.
6. Nhận biết trade-off giữa distortion và rate trong latent representation.
7. Thiết kế KL warm-up, cyclical annealing hoặc capacity schedule.
8. Nhận biết posterior collapse và các dấu hiệu KL gần 0.
9. Dùng free bits, decoder capacity hoặc kiến trúc phù hợp để xử lý collapse.
10. Cài đặt và theo dõi objective VAE bằng PyTorch.

## 1. VAE: encoder xác suất và decoder sinh dữ liệu

VAE giả định dữ liệu \(x\) được tạo ra từ latent variable \(z\):

\[
p_\theta(x,z)=p(z)p_\theta(x\mid z),
\]

trong đó:

- \(p(z)\) là prior, thường chọn Gaussian chuẩn \(\mathcal{N}(0,I)\).
- \(p_\theta(x\mid z)\) là decoder/generative model.
- \(q_\phi(z\mid x)\) là encoder/approximate posterior dùng để xấp xỉ posterior thật \(p_\theta(z\mid x)\).

Với encoder Gaussian diagonal:

\[
q_\phi(z\mid x)
=\mathcal{N}\left(
z;\mu_\phi(x),
\operatorname{diag}(\sigma_\phi^2(x))
\right).
\]

Encoder thường xuất hai vector \(\mu\) và \(\log\sigma^2\). Dùng log-variance giúp biểu diễn variance dương bằng một output không bị ràng buộc.

### 1.1. Reparameterization trick

Ta muốn lấy mẫu \(z\sim q_\phi(z\mid x)\) nhưng vẫn lan truyền gradient qua encoder. Reparameterization viết:

\[
z=\mu_\phi(x)+\sigma_\phi(x)\odot\epsilon,
\qquad
\epsilon\sim\mathcal{N}(0,I).
\]

Với log-variance:

\[
\sigma_\phi(x)=\exp\left(\frac{1}{2}\log\sigma_\phi^2(x)\right).
\]

Ngẫu nhiên được chuyển sang \(\epsilon\), còn \(z\) là phép biến đổi khả vi theo \(\mu\) và \(\sigma\). Nhờ vậy, gradient của reconstruction term có thể cập nhật encoder.

### 1.2. Decoder và reconstruction distribution

Decoder nhận \(z\) và tham số hóa phân phối \(p_\theta(x\mid z)\). Output decoder có thể là:

- Bernoulli probabilities/logits cho dữ liệu nhị phân hoặc pixel được mô hình hóa theo Bernoulli.
- Gaussian mean, có thể kèm variance, cho dữ liệu liên tục.
- Categorical logits cho token hoặc biến phân loại.
- Một likelihood chuyên biệt như discretized logistic cho pixel ảnh, tùy bài toán.

Decoder không nhất thiết dự đoán một bản tái tạo xác định. Nó dự đoán tham số của phân phối dữ liệu có điều kiện theo latent variable.

## 2. ELBO: nguồn gốc reconstruction loss và KL divergence

Mục tiêu lý tưởng là tối đa hóa log-likelihood của dữ liệu:

\[
\log p_\theta(x)=\log\int p_\theta(x,z)\,dz.
\]

Tích phân thường khó tính trực tiếp. Dùng approximate posterior \(q_\phi(z\mid x)\), ta có Evidence Lower Bound (ELBO):

\[
\begin{aligned}
\log p_\theta(x)
&\ge
\mathbb{E}_{q_\phi(z\mid x)}
[\log p_\theta(x\mid z)]\\
&\quad-
D_{\mathrm{KL}}\left(
q_\phi(z\mid x)\,\|\,p(z)
\right)\\
&=\operatorname{ELBO}(x).
\end{aligned}
\]

ELBO gồm:

1. **Expected log-likelihood:** khuyến khích decoder gán xác suất cao cho dữ liệu quan sát, tương ứng với reconstruction tốt.
2. **KL regularization:** khuyến khích posterior latent gần prior.

Huấn luyện thường tối thiểu hóa negative ELBO:

\[
\mathcal{L}_{\mathrm{VAE}}
=
\underbrace{
-\mathbb{E}_{q_\phi(z\mid x)}
[\log p_\theta(x\mid z)]
}_{\mathcal{L}_{\mathrm{recon}}}
+
\underbrace{
D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z))
}_{\mathcal{L}_{\mathrm{KL}}}.
\]

Trong triển khai Monte Carlo phổ biến, ta lấy một hoặc vài mẫu \(z\) để ước lượng kỳ vọng reconstruction. KL giữa hai Gaussian có công thức đóng nên không cần Monte Carlo cho phần này.

### 2.1. Vì sao KL xuất hiện?

KL không phải một penalty được thêm tùy ý vào VAE. Nó xuất hiện trực tiếp trong ELBO khi ta dùng approximate posterior để tạo một lower bound cho log-likelihood.

KL cũng có ý nghĩa thông tin: nó đo lượng thông tin mà posterior \(q(z\mid x)\) mang về \(x\) so với prior \(p(z)\), tính theo nats khi dùng log tự nhiên. KL nhỏ khuyến khích latent code tuân theo prior; KL lớn cho phép posterior chuyên biệt hơn theo từng input nhưng tiêu tốn nhiều latent information hơn.

### 2.2. ELBO và log-likelihood

Tối đa hóa ELBO làm tăng một lower bound của log-likelihood, nhưng không đồng nghĩa mọi mô hình có ELBO cao hơn sẽ có chất lượng cảm nhận tốt hơn trên mọi metric. Với VAE, cần theo dõi cả likelihood objective, reconstruction metrics và chất lượng mẫu sinh từ prior.

## 3. KL divergence giữa hai Gaussian

Giả sử prior chuẩn:

\[
p(z)=\mathcal{N}(0,I)
\]

và posterior diagonal Gaussian:

\[
q_\phi(z\mid x)
=\mathcal{N}(\mu,\operatorname{diag}(\sigma^2)).
\]

KL có công thức:

\[
D_{\mathrm{KL}}(q\|p)
=\frac{1}{2}\sum_{j=1}^{d}
\left(
\mu_j^2+\sigma_j^2-1-\log\sigma_j^2
\right).
\]

Nếu encoder xuất \(\log\sigma_j^2\), công thức tương đương:

\[
\boxed{
D_{\mathrm{KL}}(q\|p)
=-\frac{1}{2}\sum_{j=1}^{d}
\left(
1+\log\sigma_j^2-\mu_j^2-\exp(\log\sigma_j^2)
\right)
}
\]

### 3.1. Diễn giải từng thành phần

- \(\mu_j^2\): phạt posterior mean lệch khỏi prior mean 0.
- \(\sigma_j^2\): phạt variance khác prior variance 1.
- \(-\log\sigma_j^2\): giữ biểu thức KL không âm và phạt variance quá nhỏ.
- Tổng theo latent dimensions: mỗi chiều đóng góp vào tổng KL.

KL bằng 0 khi \(\mu_j=0\) và \(\sigma_j^2=1\) ở mọi chiều, tức posterior bằng prior. KL không âm theo lý thuyết; nếu code cho giá trị âm đáng kể, cần kiểm tra dấu, logvar, dtype và phép reduction.

### 3.2. KL theo từng mẫu và theo batch

Với batch size \(B\), KL mỗi mẫu thường được tính bằng cách sum theo latent dimensions:

\[
K_i=\frac{1}{2}\sum_{j=1}^{d}
\left(\mu_{ij}^2+\sigma_{ij}^2-1-\log\sigma_{ij}^2\right).
\]

Sau đó lấy mean theo batch:

\[
\mathcal{L}_{\mathrm{KL}}
=\frac{1}{B}\sum_{i=1}^{B}K_i.
\]

Nếu lấy mean theo latent dimensions thay vì sum, KL sẽ bị chia cho \(d\), làm thay đổi tương quan giữa KL và reconstruction term. Điều đó tương đương thay đổi scale objective và có thể làm hệ số \(\beta\) cần dùng khác đi.

## 4. Reconstruction loss phụ thuộc likelihood

Reconstruction loss đúng về nguyên tắc là negative log-likelihood:

\[
\mathcal{L}_{\mathrm{recon}}(x,z)
=-\log p_\theta(x\mid z).
\]

Do đó, không có một reconstruction loss duy nhất phù hợp với mọi loại dữ liệu. Cần chọn likelihood phản ánh miền giá trị và giả định nhiễu.

### 4.1. Bernoulli likelihood và binary cross-entropy

Với dữ liệu nhị phân \(x_j\in\{0,1\}\), decoder có thể xuất logits \(a_j\), với xác suất:

\[
\pi_j=\operatorname{sigmoid}(a_j).
\]

Negative log-likelihood là binary cross-entropy:

\[
\ell_j
=-\left[
x_j\log\pi_j+(1-x_j)\log(1-\pi_j)
\right].
\]

Tổng reconstruction loss trên một mẫu:

\[
\mathcal{L}_{\mathrm{recon}}(x,z)
=\sum_{j=1}^{D}\ell_j.
\]

Với ảnh grayscale đã scale về \([0,1]\), BCE đôi khi được dùng như một likelihood Bernoulli approximation. Đây là giả định mô hình hóa; pixel liên tục không thực sự là biến Bernoulli. Với dữ liệu ảnh liên tục, có thể cân nhắc likelihood Gaussian hoặc discretized likelihood phù hợp hơn.

### 4.2. Gaussian likelihood và MSE

Với dữ liệu liên tục:

\[
p_\theta(x\mid z)
=\mathcal{N}(x;\hat x_\theta(z),\sigma_x^2 I).
\]

Negative log-likelihood:

\[
-\log p_\theta(x\mid z)
=\frac{1}{2\sigma_x^2}
\sum_{j=1}^{D}(x_j-\hat x_j)^2
+\frac{D}{2}\log(2\pi\sigma_x^2).
\]

Nếu cố định \(\sigma_x^2\), tối thiểu hóa NLL tương đương tối thiểu hóa MSE có trọng số \(1/(2\sigma_x^2)\), bỏ qua hằng số không phụ thuộc tham số.

Vì vậy, MSE không chỉ là một metric tái tạo; khi dùng như reconstruction term, nó hàm ý một Gaussian likelihood với variance cố định (hoặc một hệ số scale tương ứng).

### 4.3. Categorical likelihood

Với dữ liệu phân loại hoặc token, decoder có thể xuất categorical logits. Reconstruction loss là negative log-probability của class/token đúng, thường tính bằng cross-entropy và sum qua các vị trí cần dự đoán.

Với chuỗi có padding, chỉ tính loss trên token hợp lệ. Nếu mean trên token thay vì sum, phải xác định rõ mẫu số vì chuỗi dài/ngắn khác nhau sẽ có trọng số khác.

### 4.4. Chọn likelihood

| Dữ liệu | Likelihood/loss thường dùng | Điều cần chú ý |
|---|---|---|
| Binary vector | Bernoulli / BCE | Dùng logits ổn định số học |
| Pixel nhị phân | Bernoulli / BCE | Giả định độc lập pixel có thể hạn chế |
| Ảnh liên tục | Gaussian, logistic mixture hoặc likelihood khác | Scale và variance ảnh hưởng reconstruction weight |
| Feature liên tục | Gaussian / MSE có scale | Chuẩn hóa input và xác định noise variance |
| Token/category | Categorical / cross-entropy | Mask padding và sum/mean theo token |
| Count | Poisson hoặc Negative Binomial | Dữ liệu count thường overdispersed |

Không chọn BCE chỉ vì dữ liệu nằm trong khoảng \([0,1]\). Hãy xem ý nghĩa biến và likelihood cần mô hình hóa.

## 5. Quy ước reduction: nguồn gốc của nhiều lỗi cân bằng

Reconstruction loss thường có nhiều chiều dữ liệu: pixel, channel, feature, timestep hoặc token. KL có latent dimensions. Cần quyết định sum/mean trên từng trục trước khi cộng hai term.

### 5.1. Quy ước thường dùng

Với batch gồm \(B\) mẫu, mỗi mẫu có \(D\) giá trị quan sát và latent dimension \(d\):

1. Tính negative log-likelihood cho từng giá trị quan sát.
2. **Sum reconstruction loss theo \(D\)** để có một số cho mỗi mẫu.
3. **Sum KL theo latent dimensions \(d\)** để có một số cho mỗi mẫu.
4. **Mean cả hai term theo batch \(B\)**.

Khi đó:

\[
\mathcal{L}_{\mathrm{recon}}
=\frac{1}{B}\sum_{i=1}^{B}
\sum_{j=1}^{D}\ell_{ij},
\]

\[
\mathcal{L}_{\mathrm{KL}}
=\frac{1}{B}\sum_{i=1}^{B}
\sum_{k=1}^{d}K_{ik}.
\]

Hai term đều là tổng theo mỗi mẫu trước khi lấy batch mean. Với likelihood dùng log tự nhiên, chúng thường được biểu diễn theo nats/sample.

### 5.2. Vì sao không nên trộn sum và mean tùy tiện?

Giả sử ảnh có \(28\times28=784\) pixel. Nếu BCE được lấy mean trên toàn bộ 784 pixel nhưng KL được sum trên 20 latent dimensions, reconstruction có thể nhỏ hơn KL hàng trăm lần chỉ do cách reduction. Khi chuyển sang ảnh \(64\times64\), scale reconstruction lại thay đổi mạnh, dù mô hình và chất lượng tương đối có thể tương tự.

Ngược lại, nếu KL bị mean trên latent dimensions nhưng reconstruction đã sum trên pixels, KL có thể bị giảm theo hệ số latent dimension. Khi thay đổi latent size, trade-off lại đổi mà không phải do một lựa chọn \(\beta\) có chủ đích.

### 5.3. Ví dụ số về scale

Giả sử một mẫu ảnh có 784 pixel và BCE trung bình mỗi pixel là 0,12. Reconstruction NLL theo tổng pixel là:

\[
D=784\times0.12=94.08\text{ nats}.
\]

Giả sử tổng KL trên latent dimensions là:

\[
R=12\text{ nats}.
\]

Với \(\beta=1\), objective theo quy ước sum-pixel/sum-latent là:

\[
\mathcal{L}=94.08+12=106.08.
\]

Nếu dùng BCE mean per pixel nhưng vẫn giữ KL sum, ta nhận \(0.12+12=12.12\). Đây là objective có scale khác và ưu tiên KL mạnh hơn rất nhiều. Nếu muốn dùng reconstruction mean, phải định nghĩa lại hệ số KL tương ứng và giữ quy ước đó nhất quán trong mọi thí nghiệm.

### 5.4. Chuỗi và dữ liệu có mask

Với dữ liệu chuỗi, reconstruction có thể sum theo feature và timestep hợp lệ. Cần mask padding trước khi sum. Nếu lấy mean theo số token hợp lệ, hãy ghi rõ mẫu số và cân nhắc mỗi chuỗi dài/ngắn đóng góp như thế nào.

Nếu mục tiêu là negative log-likelihood của toàn bộ sequence, thường sum log-likelihood qua các vị trí hợp lệ rồi mean theo sequence trong batch. Nếu mục tiêu là average NLL per token, chia thêm cho số token hợp lệ; đây là một objective scale khác và \(\beta\) cần được hiểu tương ứng.

## 6. Cân bằng bằng hệ số \(\beta\)

Một objective tổng quát:

\[
\boxed{
\mathcal{L}_{\beta\text{-VAE}}
=\mathcal{L}_{\mathrm{recon}}
+\beta\mathcal{L}_{\mathrm{KL}}
}
\]

Trong đó \(\beta\ge0\) điều chỉnh mức phạt KL tương đối với reconstruction.

### 6.1. Khi \(\beta=1\)

Với reconstruction loss đúng là negative log-likelihood và quy ước reduction nhất quán, \(\beta=1\) tương ứng negative ELBO. Đây là objective variational inference cơ bản.

### 6.2. Khi \(\beta>1\)

KL được nhấn mạnh hơn:

- Posterior bị kéo gần prior mạnh hơn.
- Latent space thường có cấu trúc và regularization rõ hơn.
- Các chiều latent có thể ít mang thông tin hơn.
- Reconstruction có thể kém chi tiết hoặc mất đặc trưng nhỏ.
- Trong một số thiết lập, biểu diễn có thể disentangle hơn, nhưng không có bảo đảm disentanglement chỉ từ việc tăng \(\beta\).

Beta-VAE thường dùng \(\beta>1\) để nghiên cứu trade-off giữa reconstruction và latent factorization. Objective này không còn là negative ELBO chuẩn với hệ số KL bằng 1.

### 6.3. Khi \(0\le\beta<1\)

Reconstruction được ưu tiên hơn:

- Encoder có thể giữ nhiều thông tin input hơn.
- Reconstruction thường tốt hơn.
- Posterior có thể lệch prior nhiều hơn.
- Lấy \(z\sim p(z)\) có thể tạo latent points nằm ở vùng decoder ít được huấn luyện.
- Chất lượng prior samples có thể giảm dù reconstruction từ posterior tốt.

Khi \(\beta=0\), KL không còn được tối ưu; mô hình gần với autoencoder xác định/xác suất không regularize theo prior, tùy cách lấy latent.

### 6.4. Bảng trade-off

| Lựa chọn \(\beta\) | Reconstruction | KL/prior matching | Rủi ro thường gặp |
|---|---|---|---|
| Rất nhỏ | Được ưu tiên | Yếu | Prior samples kém, latent space không đều |
| Dưới 1 | Ưu tiên hơn ELBO chuẩn | Nhẹ | Posterior lệch prior |
| Bằng 1 | Cân bằng theo ELBO | Chuẩn variational objective | Có thể posterior collapse |
| Lớn hơn 1 | Có thể giảm chất lượng | Mạnh | Underfitting latent, mất chi tiết |

Đây là xu hướng, không phải định luật cho mọi dataset/kiến trúc. Kết quả còn phụ thuộc likelihood, input dimension, latent size, decoder capacity và optimization.

## 7. Rate-distortion: cách nhìn thống nhất về trade-off

Có thể viết:

\[
D=\mathbb{E}_{p_{\mathrm{data}}(x)}
\mathbb{E}_{q_\phi(z\mid x)}
[-\log p_\theta(x\mid z)]
\]

cho **distortion** (mức lỗi tái tạo theo likelihood), và:

\[
R=\mathbb{E}_{p_{\mathrm{data}}(x)}
\left[
D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z))
\right]
\]

cho **rate** (lượng thông tin latent trung bình so với prior, tính theo nats).

Lưu ý: rate trung bình này không luôn bằng mutual information \(I_q(X;Z)\). Có phân rã:

\[
R=I_q(X;Z)+D_{\mathrm{KL}}(q_\phi(z)\|p(z)),
\]

trong đó \(q_\phi(z)=\int q_\phi(z\mid x)p_{\mathrm{data}}(x)\,dx\) là aggregated posterior. Vì KL giữa aggregated posterior và prior không âm, rate là cận trên của mutual information; hai đại lượng bằng nhau khi aggregated posterior khớp prior.

Objective:

\[
\mathcal{L}=D+\beta R.
\]

### 7.1. Diễn giải

- \(D\) thấp: decoder tái tạo dữ liệu tốt.
- \(R\) thấp: posterior ít lệch prior, latent code dùng ít thông tin hơn.
- \(\beta\) cao: chấp nhận distortion lớn hơn để giảm rate.
- \(\beta\) thấp: chấp nhận rate cao hơn để giảm distortion.

Rate-distortion giúp hiểu vì sao không thể luôn tối thiểu cả hai term cùng lúc. Với latent capacity hữu hạn, muốn giữ nhiều chi tiết trong reconstruction thường cần truyền nhiều thông tin qua \(z\).

### 7.2. Đồ thị trade-off

Khi thử nhiều \(\beta\), có thể vẽ mỗi run thành một điểm \((R,D)\). Các điểm tạo thành một đường trade-off thực nghiệm. Một mô hình có thể được ưu tiên nếu đạt distortion thấp hơn ở cùng rate, hoặc rate thấp hơn ở cùng distortion.

Không nên chỉ so tổng loss giữa các \(\beta\) khác nhau vì mỗi run đang tối ưu một trọng số khác nhau. Hãy báo riêng reconstruction, KL/rate và tổng objective.

## 8. Chiến lược điều chỉnh \(\beta\) trong huấn luyện

Giữ \(\beta=1\) từ đầu là lựa chọn cơ bản, nhưng một số VAE khó tối ưu khi KL tăng quá sớm hoặc posterior collapse xuất hiện. Có thể dùng schedule để thay đổi mức regularization theo training progress.

### 8.1. KL warm-up / linear annealing

Bắt đầu với \(\beta\) nhỏ rồi tăng dần đến giá trị đích:

\[
\beta(t)=
\min\left(1,\frac{t}{T_{\mathrm{warmup}}}\right).
\]

Trong giai đoạn đầu, encoder/decoder học tái tạo và latent có cơ hội mang thông tin trước khi KL được tăng lên. Sau warm-up, objective tiến về negative ELBO chuẩn nếu \(\beta_{\mathrm{target}}=1\).

Với beta-VAE, có thể warm-up đến \(\beta_{\mathrm{target}}>1\), nhưng cần phân biệt đây là mục tiêu regularized cuối cùng.

### 8.2. Cyclical annealing

Thay vì tăng KL một lần rồi giữ cố định, cyclical annealing lặp lại các chu kỳ:

1. Khởi đầu chu kỳ với \(\beta\) thấp.
2. Tăng dần \(\beta\) trong một phần chu kỳ.
3. Giữ \(\beta\) ở mức đích.
4. Lặp lại chu kỳ tiếp theo.

Cách này có thể giúp decoder tiếp tục sử dụng latent code sau khi KL đã tăng. Nó hữu ích trong một số sequence VAEs nhưng không bảo đảm loại bỏ collapse trong mọi kiến trúc.

### 8.3. Capacity schedule

Một lựa chọn khác là đặt mục tiêu KL capacity \(C(t)\), rồi tối ưu:

\[
\mathcal{L}
=D+\gamma|R-C(t)|.
\]

Capacity bắt đầu nhỏ rồi tăng dần đến mức thông tin mong muốn. \(\gamma\) điều chỉnh mức phạt khi rate lệch capacity. Đây là một objective khác với fixed-\(\beta\) ELBO; cần ghi rõ khi báo cáo.

### 8.4. Free bits

Free bits đặt một ngưỡng KL cho mỗi latent dimension hoặc nhóm dimension. Một dạng thường gặp:

\[
\mathcal{L}_{\mathrm{FB}}
=D+\beta\sum_{j=1}^{d}
\max(K_j,\lambda),
\]

trong đó \(K_j\) là KL của chiều/nhóm \(j\), còn \(\lambda\) là mức nats được cho phép trước khi áp thêm gradient penalty. Với \(K_j<\lambda\), penalty không tăng khi KL giảm thêm, nên mô hình có không gian sử dụng một lượng thông tin tối thiểu.

Các implementation có thể đặt free bits theo từng dimension hoặc theo nhóm; phải ghi rõ cách group và reduction. Free bits không có nghĩa ép mọi chiều luôn mang thông tin hữu ích, và không thay thế việc theo dõi latent usage.

## 9. Posterior collapse

**Posterior collapse** xảy ra khi approximate posterior gần như bằng prior:

\[
q_\phi(z\mid x)\approx p(z),
\]

và decoder gần như không cần \(z\) để dự đoán \(x\). Khi đó, KL thường tiến gần 0 và latent representation chứa rất ít thông tin về input.

### 9.1. Vì sao collapse xảy ra?

Một nguyên nhân phổ biến là decoder quá mạnh. Ví dụ, trong sequence VAE có autoregressive decoder, decoder có thể dự đoán token tiếp theo từ các token trước đó mà không cần latent code. Khi bỏ qua \(z\), decoder vẫn tối ưu reconstruction tốt; KL regularization lại khuyến khích posterior trở về prior.

Các yếu tố khác:

- KL được tăng quá sớm hoặc quá mạnh.
- Inference network học chậm hơn generative network.
- Decoder có đường thông tin bypass latent.
- Latent dimension/capacity hoặc kiến trúc không phù hợp.
- Dataset có cấu trúc đơn giản, không cần nhiều latent information.

### 9.2. Dấu hiệu nhận biết

- Tổng KL gần 0 trong nhiều epoch.
- KL từng latent dimension gần 0.
- Thay đổi \(z\) ít làm thay đổi output decoder.
- Posterior means gần 0 và variances gần 1 trên nhiều input.
- Reconstruction từ posterior samples không tốt hơn đáng kể so với prior-driven output trong các kiểm tra phù hợp.
- Mutual information ước lượng giữa \(x\) và \(z\) thấp.

KL thấp không tự động là lỗi. Nếu dữ liệu thực sự không cần latent information hoặc decoder đủ tốt theo prior, posterior gần prior có thể là nghiệm phù hợp với objective. Cần kiểm tra reconstruction, prior samples và latent sensitivity trước khi kết luận collapse là vấn đề.

### 9.3. Cách xử lý

| Biện pháp | Ý tưởng | Đánh đổi |
|---|---|---|
| KL warm-up | Cho decoder/encoder học latent usage trước khi regularize mạnh | Phụ thuộc lịch tăng và training duration |
| Cyclical annealing | Lặp giai đoạn KL thấp/cao để tái khuyến khích dùng latent | Objective thay đổi theo thời gian |
| Free bits | Không phạt thêm KL dưới ngưỡng cho phép | Có thể dùng latent capacity quá mức nếu đặt ngưỡng cao |
| Giảm decoder capacity | Làm decoder cần latent information hơn | Có thể giảm khả năng mô hình hóa dữ liệu |
| Tăng cập nhật inference network | Giúp \(q_\phi(z\mid x)\) theo kịp generative model | Tăng compute và cần tuning |
| Bỏ/giảm bypass | Đảm bảo thông tin từ \(z\) ảnh hưởng decoder | Có thể thay đổi inductive bias |
| Posterior linh hoạt hơn | Dùng richer posterior, ví dụ normalizing flows | Tăng độ phức tạp và chi phí |

Không áp dụng đồng thời mọi kỹ thuật ngay từ đầu. Hãy xác định dấu hiệu collapse, thay đổi một yếu tố, rồi so sánh trên cùng protocol.

## 10. Cài đặt objective VAE bằng PyTorch

Ví dụ sau dùng Bernoulli likelihood cho ảnh đã scale về \([0,1]\). Decoder trả về logits, encoder trả về \(\mu\) và \(\log\sigma^2\). Reconstruction được sum trên mọi pixel/channel rồi mean theo batch; KL được sum trên latent dimensions rồi mean theo batch.

### 10.1. Hàm loss tách riêng hai thành phần

```python
import torch
import torch.nn.functional as F

def vae_loss(x, recon_logits, mu, logvar, beta=1.0):
    # Bernoulli negative log-likelihood, giữ nguyên mọi dimensions.
    elementwise_bce = F.binary_cross_entropy_with_logits(
        recon_logits,
        x,
        reduction="none",
    )

    # Sum pixel/channel dimensions -> one reconstruction loss per sample.
    recon_per_sample = elementwise_bce.flatten(start_dim=1).sum(dim=1)

    # KL[q(z|x) || N(0, I)], sum latent dimensions per sample.
    kl_per_sample = -0.5 * (
        1 + logvar - mu.pow(2) - logvar.exp()
    ).sum(dim=1)

    # Mean over samples, with the same batch reduction for both terms.
    recon = recon_per_sample.mean()
    kl = kl_per_sample.mean()
    total = recon + beta * kl

    return total, recon, kl
```

Hàm trả cả ba giá trị để theo dõi. Nếu chỉ trả tổng loss, ta khó biết objective giảm vì reconstruction tốt hơn hay KL bị collapse.

### 10.2. Reparameterization trong model

Một encoder có thể xuất \(\mu\) và `logvar`, rồi lấy mẫu:

```python
def reparameterize(mu, logvar):
    std = torch.exp(0.5 * logvar)
    eps = torch.randn_like(std)
    return mu + eps * std
```

Decoder nhận \(z\) và trả `recon_logits` cùng shape với input. Với `binary_cross_entropy_with_logits`, không áp dụng sigmoid trước loss vì hàm đã kết hợp sigmoid và BCE theo cách ổn định số học. Khi hiển thị ảnh tái tạo hoặc tính xác suất pixel, mới dùng sigmoid trên logits.

### 10.3. Training loop với KL warm-up

```python
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
beta_target = 1.0
warmup_epochs = 20

for epoch in range(num_epochs):
    model.train()
    beta = beta_target * min(1.0, (epoch + 1) / warmup_epochs)

    total_loss = 0.0
    total_recon = 0.0
    total_kl = 0.0
    num_samples = 0

    for x, _ in train_loader:
        x = x.to(device)
        optimizer.zero_grad(set_to_none=True)

        recon_logits, mu, logvar = model(x)
        loss, recon, kl = vae_loss(
            x, recon_logits, mu, logvar, beta=beta
        )

        loss.backward()
        optimizer.step()

        batch_size = x.size(0)
        total_loss += loss.item() * batch_size
        total_recon += recon.item() * batch_size
        total_kl += kl.item() * batch_size
        num_samples += batch_size

    print(
        epoch,
        beta,
        total_loss / num_samples,
        total_recon / num_samples,
        total_kl / num_samples,
    )
```

Đây là khung training loop; `model`, `train_loader`, `device` và `num_epochs` cần được định nghĩa theo dataset. Ví dụ giả định batch trả `(x, label)` và label không dùng cho VAE không điều kiện.

### 10.4. Lưu ý về shape và dtype

- `x` và `recon_logits` phải có cùng shape.
- `mu` và `logvar` phải có cùng shape `[batch_size, latent_dim]`.
- `x` dùng BCE cần là floating point trong \([0,1]\).
- `logvar` là log variance, không phải standard deviation hay log standard deviation.
- Nếu decoder trả probability đã sigmoid, dùng `binary_cross_entropy` thay cho `binary_cross_entropy_with_logits`.
- Với Gaussian likelihood, thay BCE bằng Gaussian NLL hoặc MSE có hệ số đúng với variance đã giả định.

Nếu `logvar.exp()` overflow, hãy kiểm tra learning rate, initialization và độ lớn output encoder. Có thể giới hạn miền log-variance như một biện pháp ổn định có chủ đích, nhưng cần ghi rõ clamp range và kiểm tra ảnh hưởng đến posterior.

## 11. Ví dụ định lượng: thay đổi \(\beta\)

Quay lại ví dụ ảnh 784 pixel:

\[
D=94.08,\qquad R=12.
\]

Với các \(\beta\) khác nhau, objective trên cùng một cặp giá trị \(D,R\) là:

| \(\beta\) | \(D+\beta R\) | Cách đọc |
|---:|---:|---|
| 0,25 | \(94.08+0.25(12)=97.08\) | KL bị phạt nhẹ |
| 1 | \(94.08+12=106.08\) | Negative ELBO chuẩn |
| 4 | \(94.08+4(12)=142.08\) | KL bị phạt mạnh |

Các con số trên chỉ minh họa cách tính objective tại cùng một điểm \((D,R)\). Khi huấn luyện thực tế, mô hình sẽ thay đổi \(D\) và \(R\) theo \(\beta\); không thể lấy bảng này để dự đoán trực tiếp metric cuối cùng.

### 11.1. Chọn \(\beta\) bằng thực nghiệm

Một quy trình có thể dùng:

1. Bắt đầu với \(\beta=1\) và kiểm tra loss/reconstruction/KL có scale hợp lý.
2. Thử một dải \(\beta\) theo log-scale, ví dụ \(0.25,0.5,1,2,4\), nếu phù hợp với objective đã chuẩn hóa.
3. Giữ nguyên architecture, latent size, data split, optimizer và training budget.
4. Theo dõi reconstruction NLL, KL tổng, KL theo dimension và validation metrics.
5. Đánh giá prior samples và latent interpolation, không chỉ reconstruction từ posterior.
6. Chọn điểm theo mục tiêu ứng dụng và báo rõ trade-off.

Không chọn \(\beta\) chỉ bằng cách so tổng training loss giữa các run. Với mỗi \(\beta\), trọng số objective khác nhau; cần so các thành phần và kết quả độc lập.

## 12. Chẩn đoán latent usage và posterior collapse

### 12.1. Theo dõi KL theo latent dimension

Tổng KL có thể che khuất việc chỉ một vài chiều latent được sử dụng. Nên tính:

\[
K_j=\frac{1}{B}\sum_{i=1}^{B}
D_{\mathrm{KL}}(q_\phi(z_j\mid x_i)\|p(z_j)).
\]

Vẽ \(K_j\) theo latent dimension qua các epoch. Nếu phần lớn chiều luôn gần 0, latent capacity thực tế có thể thấp hơn latent dimension được khai báo.

### 12.2. Active units

Một cách chẩn đoán là đo variance của posterior means theo dữ liệu:

\[
\operatorname{Var}_{x\sim p_{\mathrm{data}}}
[\mu_j(x)].
\]

Nếu variance rất nhỏ ở nhiều chiều, posterior mean gần như không đổi theo input. Ngưỡng active-unit phụ thuộc scale và dataset; không có một ngưỡng phổ quát cho mọi mô hình.

### 12.3. Kiểm tra decoder có dùng \(z\) không

- Giữ input cố định và thay đổi latent \(z\) theo một chiều; quan sát output có thay đổi có cấu trúc không.
- So reconstruction khi dùng posterior samples với output khi dùng prior samples.
- Với conditional decoder, kiểm tra latent ablation hoặc thay \(z\) bằng prior mean.
- Theo dõi KL và reconstruction qua từng epoch, đặc biệt khi KL warm-up kết thúc.

Latent traversal hữu ích để quan sát nhưng không phải metric đầy đủ cho disentanglement. Một chiều thay đổi output rõ không đồng nghĩa chiều đó biểu diễn một yếu tố độc lập, có ý nghĩa ngữ nghĩa.

### 12.4. Posterior collapse khác với over-regularization

Posterior collapse là trường hợp decoder gần như bỏ qua latent variables và posterior tiến về prior. Over-regularization là KL bị đặt quá nặng khiến latent information bị giảm và reconstruction xấu. Hai hiện tượng có thể cùng biểu hiện KL thấp, nhưng cần xem thêm decoder sensitivity, reconstruction và prior samples để phân biệt.

## 13. Thiết kế thí nghiệm cân bằng reconstruction và KL

Mục tiêu không phải làm hai số loss bằng nhau. Hai term có ý nghĩa và scale khác nhau; tỷ lệ tốt phụ thuộc dữ liệu, likelihood, latent dimension và ứng dụng.

### 13.1. Giữ protocol cố định

Khi so sánh \(\beta\) hoặc schedule:

- Dùng cùng train/validation/test split.
- Giữ architecture, latent dimension và decoder likelihood.
- Giữ optimizer, learning rate, batch size và training budget.
- Giữ preprocessing và reconstruction reduction.
- Dùng nhiều random seeds nếu kết quả nhạy với initialization.
- Chọn cấu hình bằng validation; chỉ báo test sau khi đã khóa lựa chọn.

Nếu thay đổi cùng lúc \(\beta\), latent size và decoder capacity, khó xác định yếu tố nào tạo ra khác biệt.

### 13.2. Theo dõi metric nào?

| Nhóm | Chỉ số | Câu hỏi cần trả lời |
|---|---|---|
| Objective | Total loss, reconstruction, KL, beta | Thành phần nào đang chi phối training? |
| Reconstruction | NLL, BCE/MSE theo đúng reduction, MAE/PSNR khi phù hợp | Dữ liệu được tái tạo tốt đến đâu? |
| Latent usage | KL tổng, KL từng chiều, active units | Encoder có sử dụng latent space không? |
| Prior generation | Chất lượng mẫu từ \(z\sim p(z)\) | Prior có tạo latent points decoder giải mã tốt không? |
| Interpolation | Output giữa hai latent codes | Latent space có chuyển tiếp hợp lý không? |
| Stability | Variance qua seeds/epochs | Kết quả có ổn định không? |

Metric tái tạo nên được báo theo đơn vị dễ diễn giải và kèm quy ước reduction. Nếu dùng BCE sum theo pixel, không so trực tiếp con số đó với BCE mean theo pixel của mô hình khác.

### 13.3. So sánh posterior reconstruction và prior generation

Hai quy trình đánh giá trả lời hai câu hỏi khác nhau:

- **Posterior reconstruction:** lấy \(z\sim q_\phi(z\mid x)\), rồi giải mã. Câu hỏi: latent posterior giữ đủ thông tin để tái tạo input không?
- **Prior generation:** lấy \(z\sim p(z)\), rồi giải mã. Câu hỏi: decoder có tạo dữ liệu hợp lý từ prior mà mô hình đã regularize posterior về gần đó không?

Một mô hình có thể reconstruction tốt khi dùng posterior nhưng sinh mẫu kém khi lấy từ prior nếu \(q(z\mid x)\) chỉ chiếm một số vùng latent hẹp và prior mass nằm nhiều ở vùng decoder chưa được huấn luyện tốt.

### 13.4. Pareto frontier

Khi có nhiều run, vẽ distortion \(D\) theo rate \(R\). Một run bị **dominated** nếu tồn tại run khác có cả \(D\) và \(R\) không lớn hơn, đồng thời ít nhất một đại lượng nhỏ hơn. Những run không bị dominated tạo thành Pareto frontier thực nghiệm.

Chọn một điểm trên frontier theo yêu cầu ứng dụng: tái tạo chi tiết, nén latent, khả năng sinh mẫu hoặc tính disentangled. Không có điểm tối ưu duy nhất nếu chưa xác định ưu tiên.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng MSE mà không nêu Gaussian variance | Scale reconstruction không rõ | Ghi likelihood và variance/hệ số tương ứng |
| BCE mean pixel cộng với KL sum latent mà không hiệu chỉnh | KL có thể lấn át chỉ vì reduction | Sum hai term theo mỗi mẫu rồi mean batch, hoặc định nghĩa lại objective rõ ràng |
| Mean KL theo latent dimension nhưng sum reconstruction | KL bị giảm theo latent size | Giữ quy ước sum latent dims hoặc hiệu chỉnh beta có chủ đích |
| Dùng cùng beta cho input dimensions rất khác nhau | Trade-off thay đổi theo scale dữ liệu | Tái xác định reduction và tune beta trên validation |
| Chỉ nhìn total loss | Không biết reconstruction hay KL đang thay đổi | Log riêng từng thành phần và beta |
| KL gần 0 bị xem là luôn tốt | Có thể bỏ sót posterior collapse | Kiểm tra per-dimension KL, active units và decoder sensitivity |
| KL lớn bị xem là luôn xấu | Có thể mô hình đang dùng latent information hữu ích | Đánh giá reconstruction và prior samples cùng lúc |
| Chọn beta bằng total loss thấp nhất | Objective khác trọng số không thể so trực tiếp | So D, R, prior samples và task metric |
| Warm-up kết thúc quá sớm/quá muộn | KL có thể tăng quá nhanh hoặc chưa đạt mục tiêu | Theo dõi curve và thử schedule có kiểm soát |
| Dùng sigmoid rồi BCEWithLogitsLoss | Áp sigmoid hai lần, gradient và loss sai | Đưa logits thô vào BCEWithLogitsLoss |
| Gọi logvar là standard deviation | Sai công thức reparameterization/KL | Phân biệt log variance với std |
| Đánh giá chỉ bằng posterior reconstruction | Không biết prior sampling có hoạt động không | Đánh giá cả prior generation |
| Free bits đặt quá cao | Cho phép rate quá lớn, làm yếu regularization | Tune ngưỡng và báo KL thực tế |

## 15. Bài tập tự luyện

**Câu 1 — ELBO.** Viết ELBO của VAE và giải thích vì sao negative ELBO gồm reconstruction NLL cộng KL divergence.

**Câu 2 — Gaussian KL.** Với một chiều latent, \(\mu=0\), \(\sigma^2=1\). KL so với prior chuẩn bằng bao nhiêu? Khi \(\mu\ne0\) hoặc variance khác 1, KL thay đổi thế nào?

**Câu 3 — Reduction.** Ảnh có 784 pixel, BCE mean mỗi pixel là 0,12. Tính reconstruction loss nếu sum trên pixel. Vì sao không nên cộng trực tiếp BCE mean với KL sum mà không định nghĩa lại scale?

**Câu 4 — Beta.** Với distortion \(D=94.08\) và rate \(R=12\), tính objective khi \(\beta=0.25,1,4\). Ý nghĩa của từng trường hợp là gì?

**Câu 5 — Likelihood.** Khi nào BCE/Bernoulli phù hợp? Khi nào Gaussian likelihood hoặc MSE có thể phù hợp hơn?

**Câu 6 — Warm-up.** Với linear warm-up từ 0 đến 1 trong 20 epochs, beta ở epoch thứ 10 theo công thức dùng \((epoch+1)/20\) là bao nhiêu?

**Câu 7 — Posterior collapse.** Nêu ba dấu hiệu có thể gợi ý posterior collapse và hai nguyên nhân thường gặp.

**Câu 8 — Free bits.** Free bits thay đổi KL penalty như thế nào khi KL của một latent dimension thấp hơn ngưỡng \(\lambda\)?

**Câu 9 — Evaluation.** Vì sao cần đánh giá cả posterior reconstruction và prior generation?

**Câu 10 — Thí nghiệm.** Đề xuất một protocol so sánh \(\beta=0.5,1,2\) sao cho kết luận có thể diễn giải được.

### Đáp án tự đối chiếu

1. \(\operatorname{ELBO}=\mathbb{E}_{q(z\mid x)}[\log p_\theta(x\mid z)]-D_{\mathrm{KL}}(q(z\mid x)\|p(z))\). Đổi dấu để tối thiểu hóa tạo negative expected log-likelihood (reconstruction NLL) cộng KL.
2. KL bằng 0 vì posterior đúng bằng prior. Lệch mean hoặc variance làm KL dương và tăng theo độ lệch.
3. \(784\times0.12=94.08\) nats/sample. BCE mean per pixel có scale nhỏ hơn BCE sum theo pixel 784 lần; cộng với KL sum làm thay đổi tương quan hai term.
4. Với \(\beta=0.25\): \(97.08\); \(\beta=1\): \(106.08\); \(\beta=4\): \(142.08\). Beta nhỏ phạt rate nhẹ, beta bằng 1 là negative ELBO chuẩn, beta lớn nhấn mạnh prior matching hơn.
5. Bernoulli/BCE phù hợp với biến nhị phân hoặc một số mô hình pixel chuẩn hóa dùng Bernoulli approximation. Gaussian phù hợp với dữ liệu liên tục khi giả định noise Gaussian; MSE tương ứng Gaussian likelihood với variance cố định và hệ số scale phù hợp.
6. Nếu epoch được đánh số từ 0, epoch thứ 10 có index 9; beta \(=(9+1)/20=0.5\).
7. KL gần 0 qua nhiều epoch, per-dimension KL gần 0, latent traversal ít ảnh hưởng output hoặc posterior gần prior. Nguyên nhân: decoder quá mạnh, KL tăng quá sớm/quá mạnh, inference network học chậm hoặc đường bypass.
8. Với \(K_j<\lambda\), penalty dùng ngưỡng \(\lambda\) nên gradient theo KL của chiều đó bằng 0 trong vùng dưới ngưỡng; khi KL vượt ngưỡng, penalty tăng theo KL.
9. Posterior reconstruction kiểm tra encoder có giữ thông tin input; prior generation kiểm tra decoder có giải mã được latent points lấy từ prior. Hai phép đo đánh giá hai khả năng khác nhau.
10. Giữ nguyên data split, architecture, likelihood, latent size, optimizer, reduction và training budget; dùng cùng seeds nếu có thể. Báo reconstruction NLL, KL/rate, total objective, per-dimension KL, prior samples và validation metrics; chọn bằng validation rồi báo test độc lập.

## Ghi nhớ

- VAE tối đa hóa ELBO; negative ELBO là expected reconstruction NLL cộng KL divergence.
- Reconstruction term phải xuất phát từ likelihood phù hợp: Bernoulli/BCE, Gaussian/NLL hoặc categorical/cross-entropy.
- Với Gaussian posterior diagonal và prior chuẩn, KL có công thức đóng; sum theo latent dimensions cho từng mẫu.
- Quy ước phổ biến là sum reconstruction theo feature, sum KL theo latent dimensions, rồi mean cả hai theo batch.
- \(\beta=1\) cho negative ELBO chuẩn; \(\beta>1\) regularize mạnh hơn; \(\beta<1\) ưu tiên reconstruction hơn.
- Rate-distortion diễn giải KL là rate và reconstruction NLL là distortion; không có một \(\beta\) tối ưu cho mọi ứng dụng.
- KL warm-up, cyclical annealing, capacity schedule và free bits là các cách điều chỉnh regularization theo training.
- Posterior collapse xảy ra khi posterior gần prior và decoder bỏ qua latent; cần kiểm tra KL theo chiều, active units và decoder sensitivity.
- Theo dõi riêng reconstruction, KL, beta, prior generation và latent interpolation; không chỉ nhìn total loss.
- So sánh \(\beta\) bằng protocol cố định và validation, không so trực tiếp total loss giữa các objective có trọng số khác nhau.

Cân bằng reconstruction loss với KL divergence là quyết định về lượng thông tin mà VAE được phép giữ trong latent space để tái tạo dữ liệu. Khi likelihood, reduction và đơn vị được định nghĩa rõ, \(\beta\) trở thành một tham số có thể diễn giải và kiểm nghiệm. Theo dõi riêng distortion, rate và prior generation giúp đánh giá mô hình VAE toàn diện hơn trong **AI_DEEP_LEARNING**.
