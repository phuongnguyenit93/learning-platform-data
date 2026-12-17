# Reparameterization trick và tối ưu evidence lower bound

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả autoencoder xác suất và Variational Autoencoder (VAE) như mô hình biến ẩn sinh dữ liệu.
2. Phân biệt posterior thật \(p_\theta(z\mid x)\) với approximate posterior \(q_\phi(z\mid x)\).
3. Dẫn xuất Evidence Lower Bound (ELBO) từ log marginal likelihood bằng bất đẳng thức Jensen.
4. Giải thích vì sao ELBO gồm reconstruction term và KL divergence regularizer.
5. Tính KL divergence dạng đóng giữa Gaussian chéo và prior chuẩn tắc.
6. Giải thích reparameterization trick và cách gradient truyền qua phép lấy mẫu latent.
7. Triển khai VAE bằng PyTorch, tính reconstruction loss, KL loss và cập nhật encoder/decoder.
8. Chọn observation likelihood phù hợp, theo dõi posterior collapse và đánh giá cả reconstruction lẫn khả năng sinh mẫu.

Bài thuộc chương **Autoencoder** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Autoencoder học biểu diễn nén của dữ liệu bằng encoder và tái tạo dữ liệu qua decoder. VAE mở rộng ý tưởng này bằng cách mô hình hóa latent representation như một phân phối xác suất, cho phép tối ưu mô hình sinh dữ liệu bằng ELBO.

> **Ý chính:** VAE không mã hóa mỗi mẫu thành một vector latent cố định. Encoder dự đoán phân phối \(q_\phi(z\mid x)\), lấy mẫu latent bằng \(z=\mu+\sigma\odot\epsilon\), rồi decoder mô hình hóa \(p_\theta(x\mid z)\). ELBO cân bằng khả năng tái tạo dữ liệu với mức độ gần của posterior xấp xỉ so với prior.

## 1. Từ autoencoder đến mô hình biến ẩn

Autoencoder thông thường gồm hai thành phần:

\[
z=f_\phi(x),\qquad \hat x=g_\theta(z).
\]

- Encoder \(f_\phi\) ánh xạ dữ liệu đầu vào \(x\) sang latent representation \(z\).
- Decoder \(g_\theta\) dùng \(z\) để tái tạo \(\hat x\).

Mô hình được huấn luyện để giảm reconstruction error, chẳng hạn MSE hoặc binary cross entropy. Tuy nhiên, một autoencoder xác định không tự động tạo ra một latent space có phân phối dễ lấy mẫu. Nếu lấy ngẫu nhiên một vector \(z\) bất kỳ rồi đưa vào decoder, kết quả có thể nằm ngoài vùng latent mà encoder từng tạo ra.

VAE giải quyết vấn đề này bằng cách đặt prior lên latent variable và buộc phân phối latent được encoder tạo ra gần prior đó.

### 1.1. Mô hình sinh với latent variable

Giả sử dữ liệu \(x\) được sinh từ latent variable \(z\):

\[
\boxed{p_\theta(x,z)=p(z)p_\theta(x\mid z).}
\]

Trong đó:

- \(p(z)\): prior trên latent space, thường chọn \(\mathcal N(0,I)\).
- \(p_\theta(x\mid z)\): observation likelihood do decoder tham số hóa.
- \(p_\theta(x,z)\): joint distribution của dữ liệu và latent variable.

Quá trình sinh:

1. Lấy \(z\sim p(z)\).
2. Lấy \(x\sim p_\theta(x\mid z)\).

Với ảnh, decoder có thể trả logits của Bernoulli distribution cho từng pixel hoặc mean/variance của Gaussian. Với dữ liệu liên tục, likelihood Gaussian là một lựa chọn phổ biến.

### 1.2. Marginal likelihood

Xác suất của một quan sát \(x\) được tính bằng cách tích phân latent variable:

\[
\boxed{
p_\theta(x)=\int p_\theta(x\mid z)p(z)\,dz.
}
\]

Log marginal likelihood:

\[
\log p_\theta(x)=
\log\int p_\theta(x\mid z)p(z)\,dz.
\]

Tích phân này thường khó tính chính xác vì latent space có nhiều chiều và decoder là mạng phi tuyến. Posterior:

\[
p_\theta(z\mid x)=
\frac{p_\theta(x\mid z)p(z)}{p_\theta(x)}
\]

cũng khó tính vì mẫu số chính là marginal likelihood khó tính ở trên.

VAE dùng một phân phối xấp xỉ có thể tính và lấy mẫu:

\[
\boxed{q_\phi(z\mid x).}
\]

Encoder dự đoán tham số của phân phối này, thường là mean và log variance của Gaussian chéo.

## 2. Dẫn xuất Evidence Lower Bound (ELBO)

Ta bắt đầu từ marginal likelihood:

\[
\log p_\theta(x)=
\log\int p_\theta(x,z)\,dz.
\]

Nhân và chia tích phân cho \(q_\phi(z\mid x)\):

\[
\log p_\theta(x)=
\log\int q_\phi(z\mid x)
\frac{p_\theta(x,z)}{q_\phi(z\mid x)}\,dz.
\]

Viết dưới dạng kỳ vọng:

\[
\log p_\theta(x)=
\log\mathbb E_{q_\phi(z\mid x)}
\left[
\frac{p_\theta(x,z)}{q_\phi(z\mid x)}
\right].
\]

Do log là hàm lõm, áp dụng bất đẳng thức Jensen:

\[
\log\mathbb E_q[A]\ge\mathbb E_q[\log A].
\]

Suy ra:

\[
\log p_\theta(x)\ge
\mathbb E_{q_\phi(z\mid x)}
\left[
\log\frac{p_\theta(x,z)}{q_\phi(z\mid x)}
\right].
\]

Vế phải được gọi là Evidence Lower Bound:

\[
\boxed{
\mathcal L_{\mathrm{ELBO}}(x)=
\mathbb E_{q_\phi(z\mid x)}
[\log p_\theta(x,z)-\log q_\phi(z\mid x)].
}
\]

Vì \(\mathcal L_{\mathrm{ELBO}}(x)\le\log p_\theta(x)\), tối đa hóa ELBO giúp tăng một cận dưới của log likelihood dữ liệu.

### 2.1. Tách ELBO thành reconstruction và KL

Từ factorization:

\[
\log p_\theta(x,z)=
\log p_\theta(x\mid z)+\log p(z).
\]

Thay vào ELBO:

\[
\begin{aligned}
\mathcal L_{\mathrm{ELBO}}(x)
&=\mathbb E_q[\log p_\theta(x\mid z)]\\
&\quad+\mathbb E_q[\log p(z)-\log q_\phi(z\mid x)].
\end{aligned}
\]

Nhận ra định nghĩa KL divergence:

\[
D_{\mathrm{KL}}(q\|p)=
\mathbb E_q\left[\log\frac{q(z)}{p(z)}\right].
\]

Do đó:

\[
\boxed{
\mathcal L_{\mathrm{ELBO}}(x)=
\underbrace{\mathbb E_{q_\phi(z\mid x)}
[\log p_\theta(x\mid z)]}_{\text{reconstruction term}}
-
\underbrace{D_{\mathrm{KL}}
(q_\phi(z\mid x)\|p(z))}_{\text{regularization term}}.
}
\]

**Reconstruction term** khuyến khích decoder giải thích tốt dữ liệu quan sát. Giá trị log likelihood càng cao càng tốt.

**KL term** đo mức khác biệt giữa approximate posterior và prior. KL luôn không âm; trừ KL trong ELBO nên mô hình bị phạt khi posterior lệch xa prior.

### 2.2. Khoảng cách giữa log likelihood và ELBO

ELBO không phải log likelihood chính xác. Khoảng cách giữa chúng bằng KL divergence từ approximate posterior đến true posterior:

\[
\boxed{
\log p_\theta(x)-\mathcal L_{\mathrm{ELBO}}(x)
=D_{\mathrm{KL}}\left(
q_\phi(z\mid x)\|p_\theta(z\mid x)
\right).
}
\]

Nếu \(q_\phi(z\mid x)\) khớp posterior thật, khoảng cách bằng 0 và ELBO đạt log likelihood. Trong thực tế, encoder chỉ học một họ phân phối xấp xỉ nên ELBO thường thấp hơn log likelihood.

## 3. Mục tiêu tối ưu của VAE

Huấn luyện trên tập dữ liệu gồm \(N\) mẫu \(x_1,\ldots,x_N\) bằng cách tối đa hóa tổng ELBO:

\[
\boxed{
\max_{\theta,\phi}
\sum_{i=1}^{N}\mathcal L_{\mathrm{ELBO}}(x_i).
}
\]

Tương đương tối thiểu hóa negative ELBO:

\[
\boxed{
\mathcal J_{\mathrm{VAE}}=
-\mathbb E_{q_\phi(z\mid x)}
[\log p_\theta(x\mid z)]
+D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z)).
}
\]

Trong minibatch, lấy trung bình loss theo số mẫu trong batch. Cần thống nhất cách cộng/mean trên chiều feature và chiều batch; thay đổi reduction có thể làm thay đổi tương quan giữa reconstruction và KL.

### 3.1. Vì sao phải có cả hai thành phần?

Nếu chỉ tối ưu reconstruction:

- Encoder có thể tạo latent codes tùy ý.
- Latent space không nhất thiết gần prior chuẩn.
- Lấy mẫu từ prior có thể tạo vector nằm ngoài vùng decoder đã học.

Nếu chỉ tối ưu KL:

- Posterior bị kéo về prior.
- Decoder có thể bỏ qua latent variable.
- Mô hình không học cách tái tạo thông tin của dữ liệu.

ELBO cân bằng hai mục tiêu: giữ thông tin cần thiết để tái tạo và tổ chức latent space theo prior để có thể lấy mẫu.

## 4. Gaussian encoder và KL divergence dạng đóng

Một lựa chọn phổ biến là approximate posterior Gaussian chéo:

\[
\boxed{
q_\phi(z\mid x)=
\mathcal N\left(
z;\mu_\phi(x),
\operatorname{diag}(\sigma_\phi^2(x))
\right).
}
\]

Encoder xuất hai vector cùng chiều latent:

- \(\mu_\phi(x)\): mean.
- \(\log\sigma_\phi^2(x)\): log variance, thường ký hiệu logvar.

Dùng log variance giúp mạng dự đoán giá trị thực không bị ràng buộc dương trực tiếp. Khi cần standard deviation:

\[
\boxed{\sigma=\exp\left(\frac12\log\sigma^2\right).}
\]

### 4.1. Prior chuẩn tắc

Thường chọn:

\[
p(z)=\mathcal N(0,I).
\]

Với posterior Gaussian chéo và prior chuẩn tắc, KL có công thức dạng đóng:

\[
\boxed{
D_{\mathrm{KL}}(q_\phi(z\mid x)\|\mathcal N(0,I))
=-\frac12\sum_{j=1}^{d_z}
\left(1+\log\sigma_j^2-\mu_j^2-\sigma_j^2\right).
}
\]

Vì \(\sigma_j^2=\exp(\log\sigma_j^2)\), khi code:

\[
\mathrm{KL}=
-\frac12\sum_j
\left(1+\mathrm{logvar}_j-\mu_j^2-\exp(\mathrm{logvar}_j)\right).
\]

KL được tính trên từng chiều latent rồi cộng lại để có một giá trị cho mỗi mẫu. Sau đó thường lấy mean theo batch.

### 4.2. Ví dụ tính KL một chiều

Giả sử posterior một chiều có \(\mu=1\), \(\sigma^2=0,5\), tức \(\log\sigma^2=\log(0,5)\approx-0,6931\):

\[
\begin{aligned}
D_{\mathrm{KL}}
&=-\frac12[1-0,6931-1-0,5]\\
&\approx0,5966.
\end{aligned}
\]

KL không âm. Nếu \(\mu=0\) và \(\sigma^2=1\), posterior trùng prior ở chiều đó và KL bằng 0.

## 5. Reparameterization trick

Nếu lấy mẫu trực tiếp:

\[
z\sim\mathcal N(\mu_\phi(x),\sigma_\phi^2(x)),
\]

thao tác sampling tạo một nút ngẫu nhiên trong computational graph. Gradient theo \(\phi\) không thể được truyền qua thao tác lấy mẫu thông thường bằng phép đạo hàm trực tiếp.

Reparameterization trick viết lại biến ngẫu nhiên dưới dạng một phép biến đổi khả vi của tham số và noise độc lập:

\[
\epsilon\sim\mathcal N(0,I),
\]

\[
\boxed{
z=\mu_\phi(x)+\sigma_\phi(x)\odot\epsilon.
}
\]

Ở đây \(\epsilon\) không phụ thuộc \(\phi\). Với một lần lấy mẫu, gradient truyền qua \(\mu_\phi(x)\) và \(\sigma_\phi(x)\) theo đường đi khả vi.

### 5.1. Vì sao phép biến đổi này đúng phân phối?

Nếu \(\epsilon\sim\mathcal N(0,I)\), thì:

\[
\mathbb E[z]=\mu+\sigma\odot\mathbb E[\epsilon]=\mu,
\]

và với Gaussian chéo:

\[
\operatorname{Var}(z)=
\operatorname{diag}(\sigma^2).
\]

Do đó \(z\) có đúng phân phối Gaussian mà encoder định nghĩa.

### 5.2. Gradient pathwise

Với một hàm \(f(z)\):

\[
\mathbb E_{q_\phi(z\mid x)}[f(z)]
=\mathbb E_{\epsilon\sim\mathcal N(0,I)}
[f(\mu_\phi(x)+\sigma_\phi(x)\odot\epsilon)].
\]

Vế phải lấy kỳ vọng theo noise có phân phối không phụ thuộc \(\phi\). Ta có thể lấy gradient bên trong kỳ vọng:

\[
\nabla_\phi\mathbb E_\epsilon[f(z)]
=\mathbb E_\epsilon[
\nabla_\phi f(\mu_\phi+\sigma_\phi\odot\epsilon)].
\]

Đây là pathwise gradient estimator. Trong thực hành, một hoặc vài sample \(\epsilon\) được dùng để ước lượng kỳ vọng trong minibatch.

### 5.3. Reparameterization không loại bỏ tính ngẫu nhiên

Mỗi lần lấy \(\epsilon\) mới có thể tạo \(z\) khác nhau. Trick này chỉ tách noise ngẫu nhiên ra khỏi tham số để gradient có thể truyền qua phép biến đổi. Nó không biến VAE thành mô hình xác định.

Với phân phối rời rạc, không thể áp dụng trực tiếp công thức Gaussian này. Một số phương pháp dùng continuous relaxation như Gumbel-Softmax hoặc estimator gradient khác.

## 6. Kiến trúc VAE

Một VAE cơ bản có ba bước:

1. **Encoder:** nhận \(x\), xuất \(\mu_\phi(x)\) và \(\log\sigma_\phi^2(x)\).
2. **Sampling:** lấy \(\epsilon\sim\mathcal N(0,I)\), tạo \(z=\mu+\sigma\odot\epsilon\).
3. **Decoder:** nhận \(z\), xuất tham số của likelihood \(p_\theta(x\mid z)\).

Sơ đồ:

~~~text
Input x
  |
  v
Encoder q_phi(z|x)
  |                 |
  v                 v
mean mu           logvar
  |                 |
  +---- reparameterize <--- epsilon ~ N(0,I)
                 |
                 v
           latent sample z
                 |
                 v
          Decoder p_theta(x|z)
                 |
                 v
      likelihood parameters for x
~~~

Encoder và decoder được tối ưu đồng thời. Encoder học phân phối latent phù hợp với từng input; decoder học sinh dữ liệu từ latent.

## 7. Chọn observation likelihood

Reconstruction term là log likelihood của dữ liệu dưới decoder, không phải một loss tùy ý. Lựa chọn likelihood xác định cách tính reconstruction loss.

### 7.1. Bernoulli likelihood

Với dữ liệu nhị phân hoặc pixel được mô hình hóa bằng Bernoulli:

\[
p_\theta(x\mid z)=
\prod_{j=1}^{D}
\operatorname{Bernoulli}(x_j;\pi_j(z)).
\]

Decoder xuất logits \(a_j\), xác suất là \(\pi_j=\sigma(a_j)\). Negative log likelihood tương đương binary cross entropy:

\[
-\log p_\theta(x\mid z)=
-\sum_j[x_j\log\pi_j+(1-x_j)\log(1-\pi_j)].
\]

Với ảnh grayscale được scale về [0,1], Bernoulli likelihood thường được dùng như một mô hình quan sát thực dụng, dù pixel không nhất thiết là biến nhị phân thật.

### 7.2. Gaussian likelihood

Với dữ liệu liên tục:

\[
p_\theta(x\mid z)=
\mathcal N(x;\mu_\theta(z),\sigma_x^2 I).
\]

Nếu \(\sigma_x^2\) cố định, negative log likelihood gồm MSE được scale theo variance và một hằng số:

\[
-\log p_\theta(x\mid z)
=\frac{1}{2\sigma_x^2}\|x-\mu_\theta(z)\|_2^2+\text{constant}.
\]

Vì vậy MSE tương ứng với Gaussian observation model có variance cố định, bỏ qua các hệ số/hằng số không phụ thuộc tham số.

### 7.3. Likelihood khác

- Categorical: dữ liệu rời rạc nhiều lớp, dùng softmax và cross entropy.
- Poisson hoặc Negative Binomial: dữ liệu đếm, nếu giả định phân phối phù hợp.
- Likelihood chuyên biệt: âm thanh, ảnh độ phân giải cao hoặc dữ liệu có cấu trúc có thể cần mô hình quan sát phức tạp hơn.

Không nên mặc định BCE cho mọi dữ liệu. Cần chọn likelihood theo miền giá trị, kiểu dữ liệu và giả định nhiễu.

## 8. PyTorch: xây dựng VAE cho ảnh 28×28

Ví dụ dùng fully connected VAE cho ảnh grayscale 28×28. Encoder tạo posterior Gaussian chéo; decoder tạo Bernoulli logits. Giả định input pixel nằm trong [0,1].

~~~python
import torch
from torch import nn
import torch.nn.functional as F


class VAE(nn.Module):
    def __init__(self, input_dim=784, hidden_dim=400, latent_dim=20):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
        )
        self.mu_layer = nn.Linear(hidden_dim, latent_dim)
        self.logvar_layer = nn.Linear(hidden_dim, latent_dim)

        self.decoder_hidden = nn.Sequential(
            nn.Linear(latent_dim, hidden_dim),
            nn.ReLU(),
        )
        # Output là logits, chưa qua sigmoid.
        self.decoder_output = nn.Linear(hidden_dim, input_dim)

    def encode(self, x):
        h = self.encoder(x)
        mu = self.mu_layer(h)
        logvar = self.logvar_layer(h)
        return mu, logvar

    def reparameterize(self, mu, logvar):
        std = torch.exp(0.5 * logvar)
        eps = torch.randn_like(std)
        return mu + std * eps

    def decode(self, z):
        h = self.decoder_hidden(z)
        return self.decoder_output(h)

    def forward(self, x):
        mu, logvar = self.encode(x)
        z = self.reparameterize(mu, logvar)
        logits = self.decode(z)
        return logits, mu, logvar
~~~

Decoder trả logits để dùng trực tiếp với binary_cross_entropy_with_logits, ổn định số hơn việc sigmoid trước rồi dùng BCE. Khi cần hiển thị ảnh tái tạo, mới áp dụng sigmoid lên logits.

## 9. Tính negative ELBO trong PyTorch

Với Bernoulli observation model và Gaussian posterior:

\[
\mathcal J=
\mathcal L_{\mathrm{recon}}+\mathcal L_{\mathrm{KL}}.
\]

Code:

~~~python
def vae_loss(logits, x, mu, logvar):
    # Mỗi mẫu: cộng negative log likelihood trên mọi pixel.
    x_flat = x.view(x.size(0), -1)
    recon_per_example = F.binary_cross_entropy_with_logits(
        logits,
        x_flat,
        reduction="none",
    ).sum(dim=1)

    # KL(q(z|x) || N(0, I)), cộng trên các latent dimensions.
    kl_per_example = -0.5 * torch.sum(
        1.0 + logvar - mu.pow(2) - logvar.exp(),
        dim=1,
    )

    loss = (recon_per_example + kl_per_example).mean()
    recon = recon_per_example.mean()
    kl = kl_per_example.mean()
    return loss, recon, kl
~~~

Reconstruction và KL đều được cộng trên chiều feature/latent cho từng mẫu rồi lấy mean trên batch. Cách reduction này giữ ý nghĩa negative ELBO theo mẫu. Nếu dùng mean trên pixel cho reconstruction nhưng sum trên latent cho KL, cần điều chỉnh hệ số tương ứng; nếu không, cân bằng hai thành phần sẽ thay đổi theo input dimension.

### 9.1. Training loop

~~~python
def train_vae_epoch(model, loader, optimizer, device):
    model.train()
    totals = {"loss": 0.0, "recon": 0.0, "kl": 0.0}
    num_samples = 0

    for images, _ in loader:
        images = images.to(device)
        x = images.view(images.size(0), -1)

        optimizer.zero_grad(set_to_none=True)
        logits, mu, logvar = model(x)
        loss, recon, kl = vae_loss(logits, x, mu, logvar)
        loss.backward()
        optimizer.step()

        batch_size = x.size(0)
        totals["loss"] += loss.detach().item() * batch_size
        totals["recon"] += recon.detach().item() * batch_size
        totals["kl"] += kl.detach().item() * batch_size
        num_samples += batch_size

    return {key: value / max(num_samples, 1)
            for key, value in totals.items()}


device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = VAE(input_dim=784, hidden_dim=400, latent_dim=20).to(device)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

# train_loader cung cấp ảnh float trong [0, 1].
# for epoch in range(num_epochs):
#     metrics = train_vae_epoch(model, train_loader, optimizer, device)
~~~

Code là baseline minh họa. Với ảnh màu hoặc độ phân giải cao, có thể dùng convolutional encoder/decoder; nguyên tắc posterior, reparameterization và ELBO vẫn giữ nguyên.

## 10. Sinh dữ liệu và tái tạo dữ liệu

### 10.1. Reconstruction

Để tái tạo một input \(x\):

1. Tính \(\mu,\log\sigma^2=q_\phi(z\mid x)\).
2. Lấy \(z\) bằng reparameterization hoặc dùng mean \(\mu\) để tái tạo xác định.
3. Decoder xuất likelihood parameters.
4. Dùng mean/probability của likelihood làm reconstruction hoặc sample từ likelihood.

Khi báo reconstruction, cần nêu có sample latent hay dùng posterior mean. Hai cách có độ biến thiên khác nhau.

### 10.2. Sinh mẫu mới

Để sinh dữ liệu mới:

1. Lấy \(z\sim p(z)=\mathcal N(0,I)\).
2. Tính \(p_\theta(x\mid z)\) qua decoder.
3. Lấy sample từ observation likelihood hoặc dùng tham số trung bình.

Không cần encoder ở bước sinh mẫu mới. Đây là khác biệt quan trọng giữa tái tạo một input và sinh một quan sát chưa từng thấy.

~~~python
@torch.no_grad()
def sample_vae(model, num_samples, latent_dim, device):
    model.eval()
    z = torch.randn(num_samples, latent_dim, device=device)
    logits = model.decode(z)
    probabilities = torch.sigmoid(logits)
    return probabilities.view(num_samples, 1, 28, 28)


@torch.no_grad()
def reconstruct_vae(model, images, device):
    model.eval()
    x = images.to(device).view(images.size(0), -1)
    mu, logvar = model.encode(x)
    # Dùng posterior mean để có reconstruction xác định.
    logits = model.decode(mu)
    return torch.sigmoid(logits).view(-1, 1, 28, 28)
~~~

Với Bernoulli likelihood, sigmoid(logits) là xác suất pixel bằng 1. Dùng xác suất này như ảnh xám hiển thị là một lựa chọn; sampling Bernoulli sẽ tạo ảnh nhị phân ngẫu nhiên hơn.

## 11. Theo dõi KL và posterior collapse

Posterior collapse xảy ra khi approximate posterior gần prior và decoder gần như không dùng latent variable:

\[
q_\phi(z\mid x)\approx p(z),\qquad
D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z))\approx0.
\]

KL rất thấp không tự động chứng minh mô hình lỗi; một số latent dimensions có thể không cần thiết. Nhưng nếu KL gần 0 trên hầu hết chiều trong khi decoder vẫn tái tạo tốt nhờ năng lực quá mạnh, latent representation có thể mang rất ít thông tin về input.

### 11.1. Dấu hiệu cần kiểm tra

- KL trung bình tiến về 0 rất sớm.
- KL theo từng latent dimension gần 0.
- Thay latent \(z\) không làm reconstruction thay đổi đáng kể.
- Prior samples có chất lượng kém dù reconstruction tốt.
- Decoder có thể tái tạo chủ yếu từ bias/autoregressive context mà không cần latent.

### 11.2. Một số cách giảm nguy cơ

- KL annealing: tăng dần trọng số KL từ nhỏ lên 1 trong giai đoạn đầu.
- Cyclical annealing: lặp chu kỳ tăng/giảm KL weight trong một số thiết lập.
- Free bits: cho mỗi latent dimension một ngưỡng KL trước khi phạt thêm, theo đúng biến thể triển khai.
- Giảm năng lực decoder hoặc thay đổi kiến trúc để latent có vai trò hữu ích.
- Kiểm tra learning rate, likelihood và scale của reconstruction term.

Đây là các lựa chọn cần thử nghiệm. Không nên giảm KL vô hạn để có reconstruction đẹp vì mục tiêu VAE còn cần latent prior phù hợp để sinh mẫu.

## 12. Beta-VAE và biến thể mục tiêu

Beta-VAE thay đổi trọng số KL:

\[
\boxed{
\mathcal J_\beta=
-\mathbb E_q[\log p_\theta(x\mid z)]
+\beta D_{\mathrm{KL}}(q_\phi(z\mid x)\|p(z)).
}
\]

- \(\beta=1\): negative ELBO chuẩn.
- \(\beta>1\): regularize latent mạnh hơn, có thể thúc đẩy biểu diễn có cấu trúc/disentangled trong một số dữ liệu.
- \(\beta<1\): giảm áp lực KL, thường ưu tiên reconstruction hơn nhưng latent có thể lệch prior hơn.

Với \(\beta\ne1\), đây là mục tiêu có trọng số thay đổi so với ELBO chuẩn; không nên diễn giải trực tiếp như cùng một cận dưới log likelihood. Tăng \(\beta\) thường tạo trade-off giữa reconstruction fidelity và regularization.

### 12.1. KL warm-up

Một lịch đơn giản:

\[
\beta_t=\min\left(1,\frac{t}{T_{\mathrm{warmup}}}\right).
\]

Trong giai đoạn đầu, mô hình học tái tạo trước với KL weight nhỏ; sau đó tăng dần về 1. Phải ghi lịch beta và tổng số bước warm-up khi báo cáo.

## 13. Đánh giá VAE

Không nên đánh giá VAE chỉ bằng ảnh reconstruction. Có ít nhất bốn góc nhìn:

### 13.1. Reconstruction quality

- Negative ELBO hoặc reconstruction NLL.
- MSE/MAE nếu dữ liệu và mục tiêu phù hợp.
- BCE/NLL với Bernoulli observation model.
- Human inspection hoặc metric perceptual cho ảnh khi cần.

Reconstruction tốt không đồng nghĩa prior samples tốt.

### 13.2. Generative quality

Đánh giá mẫu sinh từ \(z\sim p(z)\), không chỉ từ posterior \(q(z\mid x)\). Với ảnh có thể xem diversity, fidelity và dùng metric phù hợp dataset/task. FID là một metric thường gặp cho ảnh nhưng phụ thuộc feature extractor và protocol; không nên dùng đơn độc.

### 13.3. Latent space

- Nội suy giữa hai latent codes và xem decoder tạo chuyển tiếp có hợp lý không.
- So sánh prior samples với reconstructions.
- Theo dõi KL tổng và KL theo từng chiều.
- Kiểm tra mức độ nhạy của output với từng latent dimension.

### 13.4. Likelihood evaluation

Log likelihood chính xác thường không tính trực tiếp được. ELBO cung cấp cận dưới có thể ước lượng bằng Monte Carlo. Importance Weighted Autoencoder (IWAE) dùng nhiều importance samples để tạo một lower bound chặt hơn trong thiết lập tương ứng, nhưng tốn compute hơn.

Khi báo cáo, ghi rõ đang đo negative ELBO, importance-weighted bound, reconstruction error hay metric chất lượng mẫu; chúng không phải các đại lượng thay thế trực tiếp cho nhau.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Lấy mẫu z trực tiếp từ Normal mà không reparameterize | Gradient không truyền đúng qua sampling tới encoder parameters | Dùng z = mu + std * eps |
| Dùng std = exp(logvar) | Phương sai/scale sai | std = exp(0.5 * logvar) |
| Quên dấu âm trong KL formula | KL có thể mang dấu sai | Dùng công thức chuẩn và kiểm tra KL không âm |
| Dùng log variance nhầm thành variance | Tính KL sai | Phân biệt logvar với exp(logvar) |
| Dùng sigmoid trước BCEWithLogitsLoss | Áp sigmoid hai lần | Truyền logits trực tiếp |
| Dùng BCE cho dữ liệu không phù hợp | Observation model sai | Chọn likelihood theo kiểu dữ liệu |
| Mean reconstruction theo pixel nhưng sum KL | Thay đổi scale giữa hai loss | Thống nhất reduction hoặc điều chỉnh hệ số có chủ đích |
| Coi beta-VAE với beta khác 1 là ELBO chuẩn | Diễn giải sai mục tiêu tối ưu | Ghi rõ weighted objective |
| Chỉ xem reconstruction | Bỏ qua chất lượng prior samples | Đánh giá cả generation và latent space |
| KL gần 0 nhưng không kiểm tra latent usage | Không phát hiện posterior collapse | Theo dõi KL từng chiều và thay đổi z |
| Sample z từ posterior khi đánh giá generation | Đánh giá reconstruction thay vì prior generation | Lấy z từ prior p(z) |
| Chuẩn hóa input ngoài miền likelihood | Loss không còn khớp observation model | Kiểm tra range và preprocessing |

## 15. Bài tập tự kiểm tra

### Bài 1 — Joint distribution và marginal likelihood

Một VAE định nghĩa prior \(p(z)\) và decoder likelihood \(p_\theta(x\mid z)\).

1. Viết joint distribution \(p_\theta(x,z)\).
2. Viết marginal likelihood \(p_\theta(x)\).
3. Vì sao marginal likelihood thường khó tính trực tiếp?

### Bài 2 — Tách ELBO

Cho:

\[
\mathcal L_{\mathrm{ELBO}}=
\mathbb E_q[\log p_\theta(x,z)-\log q_\phi(z\mid x)].
\]

1. Thay factorization \(p_\theta(x,z)=p(z)p_\theta(x\mid z)\).
2. Biến đổi thành reconstruction term trừ KL divergence.
3. Giải thích ý nghĩa hai thành phần.

### Bài 3 — KL Gaussian

Posterior một chiều có \(\mu=0\), \(\sigma^2=1\).

1. Tính KL với prior \(\mathcal N(0,1)\).
2. Nếu \(\mu=1\), \(\sigma^2=1\), KL tăng hay giảm?
3. Nếu \(\mu=0\), \(\sigma^2=0,25\), posterior có còn trùng prior không?

### Bài 4 — Reparameterization

Cho \(\mu=2\), \(\sigma=0,5\), noise sample \(\epsilon=-1\).

1. Tính z.
2. Nếu dùng logvar, biểu thức tính std là gì?
3. Vì sao epsilon được lấy từ phân phối không phụ thuộc encoder parameters?

### Bài 5 — Chọn likelihood

Bạn xây dựng VAE cho:

1. Ảnh nhị phân.
2. Giá trị cảm biến liên tục.
3. Nhãn category rời rạc.

Chọn observation likelihood phù hợp và nêu dạng reconstruction loss tương ứng.

### Bài 6 — Reduction của loss

Một batch có 32 ảnh, mỗi ảnh 784 pixel và latent dimension 20.

1. Vì sao reconstruction BCE thường cộng trên 784 pixel cho mỗi mẫu?
2. KL cộng trên bao nhiêu chiều?
3. Nếu reconstruction mean trên pixel nhưng KL sum trên latent, điều gì có thể thay đổi?

### Bài 7 — Posterior collapse và beta

Sau vài epoch, KL gần 0 và prior samples thiếu đa dạng.

1. Đây có thể là hiện tượng gì?
2. Nêu ba phép kiểm tra hoặc biện pháp có thể thử.
3. Nếu đặt \(\beta=4\), mục tiêu thay đổi ra sao so với ELBO chuẩn?

### Bài 8 — Thiết kế thí nghiệm VAE

Bạn cần so sánh latent dimensions 8, 20 và 64.

1. Những yếu tố nào cần giữ cố định?
2. Cần báo cáo những thành phần loss nào?
3. Đánh giá reconstruction và prior samples bằng cách nào?
4. Vì sao không nên chỉ chọn mô hình có reconstruction BCE thấp nhất?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Joint: \(p_\theta(x,z)=p(z)p_\theta(x\mid z)\). Marginal: \(p_\theta(x)=\int p(z)p_\theta(x\mid z)dz\). Tích phân qua latent space nhiều chiều và decoder phi tuyến khiến việc tính chính xác thường khó.

**Bài 2.** Thay joint rồi tách: \(\mathbb E_q[\log p_\theta(x\mid z)]+\mathbb E_q[\log p(z)-\log q(z\mid x)]\). Thành phần thứ hai bằng \(-D_{KL}(q\|p)\). Reconstruction đo khả năng giải thích dữ liệu; KL regularize posterior gần prior.

**Bài 3.** Khi \(\mu=0,\sigma^2=1\), posterior trùng prior nên KL=0. Khi \(\mu=1,\sigma^2=1\), KL tăng. Khi \(\mu=0,\sigma^2=0,25\), variance khác prior nên KL dương.

**Bài 4.** \(z=2+0,5(-1)=1,5\). Nếu logvar là log variance thì std \(=\exp(0,5\,logvar)\). Epsilon độc lập tham số giúp chuyển kỳ vọng theo posterior thành kỳ vọng theo noise cố định phân phối, để gradient truyền qua mu và std.

**Bài 5.** Ảnh nhị phân: Bernoulli/BCE. Cảm biến liên tục: Gaussian/NLL, thường tương đương MSE có scale nếu variance cố định. Category: Categorical/softmax cross entropy.

**Bài 6.** Cộng BCE theo pixel tạo NLL của vector quan sát giả định các pixel độc lập có điều kiện. KL cộng trên 20 latent dimensions. Mean pixel làm reconstruction nhỏ đi theo hệ số gần 784, thay đổi cân bằng với KL và tương đương thay đổi regularization strength.

**Bài 7.** Có thể là posterior collapse. Theo dõi KL theo latent dimension, kiểm tra thay z có làm output đổi không, xem prior samples; thử KL warm-up, giảm năng lực decoder hoặc điều chỉnh kiến trúc/learning rate. Beta=4 tăng trọng số KL, tạo regularization mạnh hơn và trade-off reconstruction.

**Bài 8.** Giữ dataset/split, preprocessing, likelihood, optimizer, training budget, seed và protocol. Báo reconstruction NLL/BCE, KL tổng/theo chiều và negative ELBO. Xem reconstructions, prior samples, latent interpolation và metric phù hợp. BCE thấp có thể đi kèm prior samples kém hoặc latent không hữu ích.

</details>

## 16. Checklist trước khi kết luận VAE đã học tốt

- [ ] Prior \(p(z)\) và observation likelihood \(p_\theta(x\mid z)\) được định nghĩa rõ.
- [ ] Encoder xuất đúng \(\mu\) và log variance.
- [ ] Reparameterization dùng \(\sigma=\exp(0,5\,logvar)\).
- [ ] KL formula đúng dấu và không âm trong kiểm tra số.
- [ ] Reconstruction loss khớp miền dữ liệu và likelihood.
- [ ] Reduction trên feature, latent và batch được thống nhất.
- [ ] Theo dõi riêng reconstruction, KL và negative ELBO.
- [ ] Kiểm tra KL theo latent dimension và nguy cơ posterior collapse.
- [ ] Đánh giá reconstruction và samples từ prior riêng biệt.
- [ ] Khi báo cáo beta-VAE, ghi beta và lịch annealing.
- [ ] Cố định preprocessing, split, seed và evaluation protocol.
- [ ] Không gọi reconstruction error là log likelihood nếu chưa xác định likelihood/reduction.

**Kết luận:** VAE học một mô hình sinh với latent variable bằng cách tối đa hóa ELBO, gồm expected log likelihood của dữ liệu và KL regularization giữa approximate posterior với prior. Reparameterization trick viết latent sample thành phép biến đổi khả vi của mean, standard deviation và noise độc lập, giúp gradient truyền qua encoder. Triển khai đúng cần chọn observation likelihood phù hợp, tính KL chính xác, thống nhất loss reduction và theo dõi cả reconstruction lẫn chất lượng sinh mẫu từ prior.
