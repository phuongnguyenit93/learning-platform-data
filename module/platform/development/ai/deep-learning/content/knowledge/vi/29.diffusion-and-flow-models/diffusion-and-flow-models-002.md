# DDPM và mục tiêu dự đoán nhiễu

> **Chương:** Mô hình khuếch tán  
> **Mô-đun:** AI_DEEP_LEARNING

Denoising Diffusion Probabilistic Models (DDPM) là một họ mô hình sinh dữ liệu bằng cách học đảo ngược một quá trình thêm nhiễu dần dần. Ở chiều thuận (forward process), dữ liệu thật được làm nhiễu qua nhiều bước cho đến khi gần với Gaussian noise. Ở chiều ngược (reverse process), mạng nơ-ron học cách khử nhiễu từng bước để biến một mẫu nhiễu ngẫu nhiên thành dữ liệu có cấu trúc.

Điểm cốt lõi của DDPM là ta không cần huấn luyện mạng dự đoán trực tiếp toàn bộ ảnh sạch từ nhiễu ngay lập tức. Thay vào đó, tại một timestep được lấy ngẫu nhiên, ta tạo phiên bản nhiễu của dữ liệu bằng công thức Gaussian có dạng đóng (closed form), rồi huấn luyện mạng dự đoán chính nhiễu đã thêm vào. Mục tiêu này thường được gọi là **epsilon-prediction** hay **noise prediction**.

Bài học này đi từ forward diffusion, phân phối nhiễu tại một timestep bất kỳ, posterior Gaussian của quá trình đảo, tới ELBO và simplified noise-prediction loss. Sau đó ta triển khai schedule, training step và sampling loop bằng PyTorch, đồng thời phân tích variance, timestep conditioning, các lỗi thường gặp và cách đánh giá mẫu sinh.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả forward process và reverse process của DDPM.
2. Giải thích vai trò của beta, alpha và cumulative alpha-bar.
3. Suy ra công thức lấy mẫu trực tiếp từ dữ liệu sạch đến timestep bất kỳ.
4. Viết posterior của một bước khử nhiễu khi biết dữ liệu gốc.
5. Giải thích vì sao DDPM có thể huấn luyện mạng dự đoán nhiễu thay vì dự đoán ảnh sạch.
6. Liên hệ epsilon-prediction với reverse mean và ước lượng x0.
7. Phân biệt variational lower bound với simplified training objective.
8. Triển khai noise schedule, training step và sampling loop.
9. Nhận biết lỗi timestep, scaling dữ liệu, variance và conditioning.
10. Thiết kế đánh giá chất lượng sinh và kiểm tra tính đa dạng của mẫu.

## 1. Ý tưởng của mô hình khuếch tán

### 1.1. Hai quá trình ngược chiều

DDPM định nghĩa hai Markov chains:

- **Forward diffusion:** thêm một lượng Gaussian noise nhỏ vào dữ liệu ở mỗi bước. Sau đủ nhiều bước, tín hiệu gốc bị làm mờ và phân phối cuối gần Gaussian chuẩn.
- **Reverse diffusion:** học một chuỗi phân phối có điều kiện để khôi phục dữ liệu, bắt đầu từ một mẫu Gaussian noise.

```text
Dữ liệu sạch x₀
     │
     ▼  thêm noise ở bước 1
    x₁
     │
     ▼  thêm noise ở bước 2
    x₂
     │
     ▼
    ...
     │
     ▼  thêm noise ở bước T
    xT ≈ N(0, I)

Sinh mẫu:
Gaussian noise xT
     │
     ▼  khử noise bằng pθ(xT-1 | xT)
    xT-1
     │
     ▼
    ...
     │
     ▼  khử noise bằng pθ(x₀ | x₁)
    x₀ được sinh
```

Forward process được định nghĩa trước bằng một noise schedule; nó không cần học tham số từ dữ liệu. Mạng nơ-ron chỉ học reverse process.

### 1.2. Ký hiệu

| Ký hiệu | Ý nghĩa |
| --- | --- |
| $x_0$ | Mẫu dữ liệu sạch từ phân phối dữ liệu |
| $x_t$ | Mẫu sau khi thêm nhiễu đến timestep $t$ |
| $T$ | Tổng số diffusion steps |
| $\beta_t$ | Noise variance được thêm ở bước $t$ |
| $\alpha_t=1-\beta_t$ | Hệ số giữ lại tín hiệu tại bước $t$ |
| $\bar\alpha_t=\prod_{s=1}^{t}\alpha_s$ | Tích lũy hệ số giữ tín hiệu từ bước 1 đến $t$ |
| $\epsilon$ | Gaussian noise chuẩn, thường lấy từ $\mathcal N(0,I)$ |
| $\epsilon_\theta(x_t,t)$ | Mạng dự đoán noise đã tạo ra $x_t$ |
| $p_\theta(x_{t-1}\mid x_t)$ | Phân phối reverse process do mô hình học |

Ở đây $x_t$ có cùng shape với $x_0$. Với ảnh, shape thường là batch × channels × height × width; với audio hoặc chuỗi thời gian, shape phụ thuộc cách biểu diễn tín hiệu.

## 2. Forward process: thêm Gaussian noise

### 2.1. Một bước khuếch tán

Forward transition được định nghĩa:

$$
q(x_t\mid x_{t-1})
=
\mathcal N\left(
x_t;
\sqrt{\alpha_t}x_{t-1},
\beta_t I
\right),
$$

với:

$$
\alpha_t=1-\beta_t.
$$

Có thể viết dưới dạng lấy mẫu:

$$
x_t
=
\sqrt{\alpha_t}x_{t-1}
+
\sqrt{\beta_t}\epsilon_t,
\qquad
\epsilon_t\sim\mathcal N(0,I).
$$

Ở mỗi bước:
- Tín hiệu cũ được nhân với $\sqrt{\alpha_t}$.
- Một lượng noise Gaussian mới có variance $\beta_t$ được cộng vào.
- Các bước noise độc lập theo giả định forward process.

Nếu $\beta_t$ nhỏ, một bước chỉ làm thay đổi mẫu một ít. Qua nhiều bước, tín hiệu gốc giảm dần.

### 2.2. Noise schedule

Noise schedule là dãy $\beta_1,\ldots,\beta_T$. Nó quyết định tốc độ phá hủy thông tin:
- Beta nhỏ ở đầu giúp quá trình bắt đầu nhẹ nhàng.
- Beta tăng dần làm tín hiệu suy giảm qua thời gian.
- Ở cuối chuỗi, $x_T$ cần gần với Gaussian noise chuẩn để dễ lấy mẫu ban đầu.

Một schedule tuyến tính thường dùng trong ví dụ DDPM:

$$
\beta_t
=
\beta_{\min}
+
\frac{t-1}{T-1}
(\beta_{\max}-\beta_{\min}),
$$

với giá trị minh họa $\beta_{\min}=10^{-4}$ và $\beta_{\max}=0.02$ khi $T=1000$.

Đây không phải schedule tối ưu cho mọi độ phân giải hoặc modality. Cosine schedule và các schedule được thiết kế theo signal-to-noise ratio (SNR) cũng thường được dùng. Khi so sánh mô hình, phải ghi schedule và số timesteps vì chúng ảnh hưởng cả training lẫn sampling.

### 2.3. Tích lũy tín hiệu

Đặt:

$$
\bar\alpha_t
=
\prod_{s=1}^{t}\alpha_s,
\qquad
\bar\alpha_0=1.
$$

Sau nhiều bước, phần tín hiệu ban đầu còn lại phụ thuộc vào $\bar\alpha_t$. Khi $\bar\alpha_t$ giảm:
- Thành phần từ $x_0$ yếu đi.
- Thành phần noise chiếm ưu thế hơn.
- Ở timestep lớn, mẫu gần với noise hơn và khó khôi phục hơn.

Signal-to-noise ratio tại timestep $t$ thường được biểu diễn:

$$
\operatorname{SNR}(t)
=
\frac{\bar\alpha_t}{1-\bar\alpha_t}.
$$

SNR cao nghĩa là còn nhiều tín hiệu gốc; SNR thấp nghĩa là noise chiếm ưu thế.

## 3. Lấy mẫu trực tiếp tại timestep bất kỳ

### 3.1. Vì sao cần công thức closed form?

Nếu muốn huấn luyện mạng tại một timestep ngẫu nhiên $t$, ta không cần chạy tuần tự từ $x_0$ qua $x_1,\ldots,x_t$. Nhờ tính chất Gaussian và Markov, có thể suy ra phân phối trực tiếp $q(x_t\mid x_0)$.

Từ một bước:

$$
x_t=\sqrt{\alpha_t}x_{t-1}+\sqrt{\beta_t}\epsilon_t,
$$

thay lần lượt các bước trước đó, ta thu được:

$$
q(x_t\mid x_0)
=
\mathcal N\left(
x_t;
\sqrt{\bar\alpha_t}x_0,
(1-\bar\alpha_t)I
\right).
$$

Do đó có thể lấy mẫu trực tiếp:

$$
\boxed{
x_t
=
\sqrt{\bar\alpha_t}x_0
+
\sqrt{1-\bar\alpha_t}\epsilon,
\quad
\epsilon\sim\mathcal N(0,I)
}
$$

Đây là công thức quan trọng nhất của forward noising trong DDPM.

### 3.2. Diễn giải hai thành phần

$$
x_t
=
\underbrace{\sqrt{\bar\alpha_t}x_0}_{\text{tín hiệu còn lại}}
+
\underbrace{\sqrt{1-\bar\alpha_t}\epsilon}_{\text{noise được thêm}}.
$$

- Nếu $t$ nhỏ, $\bar\alpha_t$ gần 1: mẫu vẫn giống dữ liệu gốc.
- Nếu $t$ lớn, $\bar\alpha_t$ nhỏ: noise chiếm phần lớn.
- Nếu $\bar\alpha_T$ đủ nhỏ, $x_T$ gần $\mathcal N(0,I)$.

Công thức này cho phép tạo nhiều mức nhiễu từ cùng một mẫu gốc mà không chạy vòng lặp forward.

### 3.3. Ví dụ trực giác

Giả sử một pixel có giá trị sạch $x_0=0.6$. Ở timestep đang xét, $\bar\alpha_t=0.64$ và noise được lấy là $\epsilon=-0.5$:

$$
x_t
=
\sqrt{0.64}\cdot0.6
+
\sqrt{0.36}\cdot(-0.5)
$$

$$
=0.8\cdot0.6+0.6\cdot(-0.5)
=0.18.
$$

Giá trị nhiễu $0.18$ là tổng của tín hiệu bị giảm biên độ và noise. Mạng nhận $x_t$ cùng timestep $t$ và học dự đoán noise đã được dùng.

### 3.4. Lấy mẫu nhiều timestep

Trong một training batch, mỗi mẫu có thể được gán timestep khác nhau. Điều này giúp cùng một batch chứa:
- Mẫu ít nhiễu.
- Mẫu nhiễu trung bình.
- Mẫu gần noise.

Mạng phải học khử nhiễu ở nhiều mức khác nhau. Timestep được đưa vào mạng để mô hình biết độ nhiễu hiện tại và chọn cách xử lý phù hợp.

## 4. Reverse process: học cách khử nhiễu

### 4.1. Mô hình hóa reverse transition

Ta muốn mô hình học:

$$
p_\theta(x_{t-1}\mid x_t)
=
\mathcal N\left(
x_{t-1};
\mu_\theta(x_t,t),
\Sigma_\theta(x_t,t)
\right).
$$

Trong DDPM cơ bản, reverse transition được giả định là Gaussian. Mạng dự đoán mean hoặc một tham số tương đương, còn variance có thể được cố định theo schedule hoặc được học.

Khi sampling, bắt đầu từ:

$$
x_T\sim\mathcal N(0,I),
$$

rồi lặp từ $t=T$ về 1 để lấy $x_{t-1}$.

### 4.2. Posterior khi biết dữ liệu sạch

Forward process là Gaussian nên posterior:

$$
q(x_{t-1}\mid x_t,x_0)
$$

cũng là Gaussian. Ta có:

$$
q(x_{t-1}\mid x_t,x_0)
=
\mathcal N\left(
x_{t-1};
\tilde\mu_t(x_t,x_0),
\tilde\beta_t I
\right),
$$

trong đó:

$$
\tilde\beta_t
=
\frac{1-\bar\alpha_{t-1}}
{1-\bar\alpha_t}\beta_t,
$$

và:

$$
\tilde\mu_t(x_t,x_0)
=
\frac{\sqrt{\bar\alpha_{t-1}}\beta_t}
{1-\bar\alpha_t}x_0
+
\frac{\sqrt{\alpha_t}(1-\bar\alpha_{t-1})}
{1-\bar\alpha_t}x_t.
$$

Posterior này là phân phối mục tiêu mà reverse model cần xấp xỉ trong quá trình học. Nhưng khi sinh dữ liệu, $x_0$ không biết; mô hình phải dự đoán các đại lượng cần thiết từ $x_t$ và $t$.

### 4.3. Tại sao dự đoán noise giúp suy ra reverse mean?

Từ công thức forward closed form:

$$
x_t
=
\sqrt{\bar\alpha_t}x_0
+
\sqrt{1-\bar\alpha_t}\epsilon,
$$

ta có thể biểu diễn dữ liệu sạch theo noise:

$$
x_0
=
\frac{x_t-\sqrt{1-\bar\alpha_t}\epsilon}
{\sqrt{\bar\alpha_t}}.
$$

Thay $\epsilon$ bằng dự đoán $\epsilon_\theta(x_t,t)$:

$$
\hat x_0
=
\frac{x_t-\sqrt{1-\bar\alpha_t}\epsilon_\theta(x_t,t)}
{\sqrt{\bar\alpha_t}}.
$$

Khi thay $\hat x_0$ vào posterior mean, ta thu được biểu thức reverse mean quen thuộc:

$$
\boxed{
\mu_\theta(x_t,t)
=
\frac{1}{\sqrt{\alpha_t}}
\left(
x_t
-
\frac{\beta_t}{\sqrt{1-\bar\alpha_t}}
\epsilon_\theta(x_t,t)
\right)
}
$$

Như vậy, dự đoán noise đủ để xác định reverse mean trong parameterization phổ biến. Mạng không trực tiếp sinh một ảnh sạch trong một lần; nó dự đoán noise ở timestep hiện tại, từ đó tính một bước khử nhiễu.

### 4.4. Ước lượng x0 và clipping

Có thể dùng công thức $\hat x_0$ để ước lượng mẫu sạch tại mỗi bước. Với ảnh đã chuẩn hóa về khoảng $[-1,1]$, một số sampler clip $\hat x_0$ vào khoảng này trước khi tính posterior mean. Clipping có thể cải thiện ổn định trong một số thiết lập, nhưng cũng làm thay đổi sampler; cần ghi rõ khi dùng.

Không nên clip tùy tiện với dữ liệu âm thanh, chuỗi thời gian hoặc modality có miền giá trị khác. Range và preprocessing phải phù hợp dữ liệu.

## 5. ELBO và simplified noise-prediction objective

### 5.1. Mục tiêu xác suất

DDPM định nghĩa mô hình sinh với phân phối:

$$
p_\theta(x_{0:T})
=
p(x_T)
\prod_{t=1}^{T}
p_\theta(x_{t-1}\mid x_t),
$$

trong đó $p(x_T)=\mathcal N(0,I)$. Log-likelihood của dữ liệu thường khó tính trực tiếp, vì vậy ta tối ưu một variational lower bound (ELBO).

Một cách viết loss dạng tổng các thành phần:

$$
\mathcal L_{\mathrm{VLB}}
=
\mathbb E_q
\left[
D_{\mathrm{KL}}(q(x_T\mid x_0)\|p(x_T))
+
\sum_{t=2}^{T}
D_{\mathrm{KL}}
\left(
q(x_{t-1}\mid x_t,x_0)
\|p_\theta(x_{t-1}\mid x_t)
\right)
-
\log p_\theta(x_0\mid x_1)
\right].
$$

Các hạng tử gồm:
- KL ở bước cuối, so phân phối forward cuối với prior Gaussian.
- KL tại các bước reverse, đo sai khác giữa posterior forward và reverse model.
- Negative log-likelihood của bước giải mã cuối.

Khi schedule cố định, một số hạng không phụ thuộc tham số mạng. Các hạng KL còn lại có thể quy về các sai số dự đoán với trọng số phụ thuộc timestep và parameterization.

### 5.2. Từ mean prediction sang epsilon prediction

Với variance cố định, KL giữa hai Gaussian có thể quy về sai số bình phương giữa mean mục tiêu và mean dự đoán. Do reverse mean phụ thuộc tuyến tính vào noise prediction, hạng loss có thể viết thành weighted squared error của noise:

$$
\mathcal L_{\mathrm{weighted}}
=
\mathbb E_{x_0,\epsilon,t}
\left[
w_t
\left\|
\epsilon-
\epsilon_\theta(x_t,t)
\right\|_2^2
\right],
$$

trong đó $w_t$ phụ thuộc noise schedule và lựa chọn variance/parameterization.

### 5.3. Simplified loss

Trong thực tế, DDPM thường dùng mục tiêu đơn giản hơn, bỏ trọng số timestep phức tạp:

$$
\boxed{
\mathcal L_{\mathrm{simple}}
=
\mathbb E_{
x_0,\epsilon,t
}
\left[
\left\|
\epsilon-
\epsilon_\theta
\left(
\sqrt{\bar\alpha_t}x_0
+
\sqrt{1-\bar\alpha_t}\epsilon,\,
t
\right)
\right\|_2^2
\right]
}
$$

Trong đó:
- $x_0$ lấy từ dữ liệu huấn luyện.
- $t$ thường lấy đều từ $\{1,\ldots,T\}$.
- $\epsilon\sim\mathcal N(0,I)$.
- $x_t$ được tạo từ công thức closed form.
- Mạng dự đoán noise có cùng shape với $\epsilon$.

Simplified loss không phải biểu thức đầy đủ của ELBO với mọi trọng số được giữ nguyên. Nó là một objective huấn luyện đơn giản hóa/reweight các timestep, thường cho chất lượng mẫu tốt trong thực nghiệm.

### 5.4. Vì sao dùng MSE?

Noise được lấy từ Gaussian chuẩn, và mô hình được huấn luyện dự đoán giá trị noise đó. Mean squared error:

$$
\operatorname{MSE}(\epsilon,\epsilon_\theta)
=
\frac{1}{D}
\sum_{j=1}^{D}
(\epsilon_j-\epsilon_{\theta,j})^2
$$

đo sai số dự đoán trên các chiều dữ liệu. Với batch, framework thường lấy trung bình trên batch và các chiều còn lại.

MSE đơn giản, dễ tối ưu và phù hợp với parameterization Gaussian. Có thể dùng các biến thể weighting theo timestep hoặc SNR, nhưng cần ghi rõ vì chúng làm thay đổi đóng góp của từng mức nhiễu.

## 6. Mạng dự đoán noise cần nhận gì?

### 6.1. Input và output

Noise prediction network nhận:
- Mẫu nhiễu $x_t$.
- Timestep $t$.

Output $\epsilon_\theta(x_t,t)$ là tensor có cùng shape với $x_t$ và noise target. Nếu mạng chỉ nhận $x_t$ mà không biết $t$, nó phải suy đoán mức nhiễu từ dữ liệu; điều đó làm nhiệm vụ khó hơn vì cùng cấu trúc quan sát có thể xuất hiện ở các mức noise khác nhau.

### 6.2. Timestep embedding

Timestep thường được biến thành vector embedding, chẳng hạn sinusoidal embedding:

$$
e_t=
[
\sin(\omega_1 t),\ldots,\sin(\omega_k t),
\cos(\omega_1 t),\ldots,\cos(\omega_k t)
].
$$

Vector này được đưa qua MLP rồi tích hợp vào các residual blocks. Một số kiến trúc dùng scale-shift modulation (FiLM/AdaGN) để điều kiện hóa feature maps theo timestep.

Ví dụ tạo sinusoidal timestep embedding:

```python
import math
import torch
import torch.nn as nn
import torch.nn.functional as F


def sinusoidal_timestep_embedding(timesteps, dim, max_period=10000):
    half = dim // 2
    frequencies = torch.exp(
        -math.log(max_period)
        * torch.arange(half, device=timesteps.device, dtype=torch.float32)
        / max(half, 1)
    )

    angles = timesteps.float()[:, None] * frequencies[None, :]
    embedding = torch.cat(
        [torch.sin(angles), torch.cos(angles)],
        dim=-1,
    )

    if dim % 2:
        embedding = F.pad(embedding, (0, 1))

    return embedding
```

Một mạng tích chập nhỏ có thể minh họa cách đưa timestep embedding vào feature map. Mạng dưới đây chỉ là ví dụ để kiểm tra pipeline trên tensor ảnh nhỏ; mô hình sinh ảnh chất lượng cao thường cần U-Net nhiều scale, residual blocks và attention.

```python
class TinyNoisePredictor(nn.Module):
    def __init__(self, in_channels=3, hidden_channels=64, time_dim=128):
        super().__init__()
        self.time_dim = time_dim
        self.time_mlp = nn.Sequential(
            nn.Linear(time_dim, time_dim),
            nn.SiLU(),
            nn.Linear(time_dim, hidden_channels),
        )
        self.conv_in = nn.Conv2d(
            in_channels, hidden_channels, kernel_size=3, padding=1
        )
        self.conv_mid = nn.Conv2d(
            hidden_channels, hidden_channels, kernel_size=3, padding=1
        )
        self.conv_out = nn.Conv2d(
            hidden_channels, in_channels, kernel_size=3, padding=1
        )

    def forward(self, x_t, timesteps):
        time_embedding = sinusoidal_timestep_embedding(
            timesteps,
            self.time_dim,
        )
        time_embedding = self.time_mlp(time_embedding)
        time_embedding = time_embedding[:, :, None, None]

        hidden = self.conv_in(x_t) + time_embedding
        hidden = F.silu(hidden)
        hidden = F.silu(self.conv_mid(hidden))
        return self.conv_out(hidden)
```

### 6.3. Kiến trúc thường dùng

Với ảnh, DDPM thường sử dụng U-Net:
- Encoder/downsampling path thu nhận ngữ cảnh nhiều scale.
- Residual blocks xử lý feature maps.
- Timestep embeddings điều kiện hóa các block.
- Attention ở một số độ phân giải giúp trao đổi thông tin không gian xa.
- Decoder/upsampling path khôi phục kích thước và dự đoán noise.

Với audio, chuỗi thời gian hoặc dữ liệu đa chiều khác, có thể dùng 1D U-Net, Transformer hoặc kiến trúc phù hợp cấu trúc modality. Kiến trúc cần giữ đúng kích thước và quan hệ của tín hiệu.

## 7. Noise schedule và variance trong reverse process

### 7.1. Fixed variance

DDPM cơ bản có thể cố định reverse variance theo một trong các lựa chọn:
- Fixed small: dùng posterior variance $\tilde\beta_t$.
- Fixed large: dùng $\beta_t$.

Hai lựa chọn ảnh hưởng stochasticity của mỗi bước sampling. Không thay variance trong sampler mà không đồng bộ với cách mô hình được huấn luyện.

### 7.2. Learned variance

Một số mô hình dự đoán thêm variance hoặc log-variance, thay vì cố định hoàn toàn. Cách này có thể cải thiện chất lượng hoặc hiệu quả lấy mẫu trong một số thiết lập, nhưng loss và output head phức tạp hơn. Bài học này dùng fixed posterior variance để làm rõ mục tiêu epsilon prediction.

### 7.3. Lựa chọn schedule

Khi chọn schedule, cần quan sát:
- $\bar\alpha_t$ theo timestep.
- SNR theo timestep.
- Mức độ còn tín hiệu ở đầu/cuối chuỗi.
- Khả năng mẫu cuối gần prior Gaussian.
- Chất lượng sinh và số bước sampling.

Linear schedule là ví dụ dễ triển khai; cosine hoặc SNR-based schedule có thể phân bổ noise khác. Nên so sánh trên cùng compute budget và protocol đánh giá.

## 8. Triển khai DDPM bằng PyTorch

### 8.1. Lớp quản lý noise schedule

Lớp dưới đây lưu các hệ số theo timestep. Hàm extract lấy hệ số tương ứng với từng mẫu trong batch và reshape để broadcast với tensor ảnh/tín hiệu.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


class DDPMSchedule(nn.Module):
    def __init__(
        self,
        num_timesteps=1000,
        beta_start=1e-4,
        beta_end=2e-2,
    ):
        super().__init__()

        betas = torch.linspace(
            beta_start,
            beta_end,
            num_timesteps,
            dtype=torch.float32,
        )
        alphas = 1.0 - betas
        alpha_bars = torch.cumprod(alphas, dim=0)
        alpha_bars_prev = F.pad(
            alpha_bars[:-1],
            (1, 0),
            value=1.0,
        )

        posterior_variance = (
            betas
            * (1.0 - alpha_bars_prev)
            / (1.0 - alpha_bars)
        )

        self.num_timesteps = num_timesteps

        self.register_buffer("betas", betas)
        self.register_buffer("alphas", alphas)
        self.register_buffer("alpha_bars", alpha_bars)
        self.register_buffer("sqrt_alpha_bars", torch.sqrt(alpha_bars))
        self.register_buffer(
            "sqrt_one_minus_alpha_bars",
            torch.sqrt(1.0 - alpha_bars),
        )
        self.register_buffer(
            "sqrt_recip_alphas",
            torch.sqrt(1.0 / alphas),
        )
        self.register_buffer(
            "posterior_variance",
            posterior_variance,
        )

    @staticmethod
    def extract(values, timesteps, reference):
        selected = values.gather(0, timesteps)
        shape = [timesteps.shape[0]] + [1] * (reference.ndim - 1)
        return selected.reshape(shape)

    def q_sample(self, x0, timesteps, noise=None):
        if noise is None:
            noise = torch.randn_like(x0)

        signal = self.extract(
            self.sqrt_alpha_bars,
            timesteps,
            x0,
        )
        noise_scale = self.extract(
            self.sqrt_one_minus_alpha_bars,
            timesteps,
            x0,
        )

        xt = signal * x0 + noise_scale * noise
        return xt, noise
```

Các hệ số được lưu bằng register_buffer nên đi cùng device khi chuyển schedule sang CPU/GPU và không được tối ưu như tham số mạng.

### 8.2. Một training step

Giả sử model nhận tensor nhiễu và vector timestep, trả về tensor noise prediction cùng shape. Training step:
1. Lấy timestep ngẫu nhiên cho mỗi mẫu.
2. Lấy noise Gaussian.
3. Tạo $x_t$ bằng closed form.
4. Dự đoán noise.
5. Tính MSE giữa noise thật và noise dự đoán.
6. Backpropagation và cập nhật tham số.

```python
def ddpm_train_step(model, schedule, x0, optimizer):
    model.train()

    batch_size = x0.shape[0]
    timesteps = torch.randint(
        low=0,
        high=schedule.num_timesteps,
        size=(batch_size,),
        device=x0.device,
        dtype=torch.long,
    )

    xt, noise = schedule.q_sample(x0, timesteps)
    predicted_noise = model(xt, timesteps)

    if predicted_noise.shape != noise.shape:
        raise ValueError("Noise prediction phải cùng shape với noise target")

    loss = F.mse_loss(predicted_noise, noise)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()

    return float(loss.detach())
```

Trong code, timestep được đánh chỉ số từ 0 đến $T-1$; công thức toán thường ký hiệu từ 1 đến $T$. Phần tử index 0 tương ứng bước toán học đầu tiên. Phải dùng cùng quy ước này trong schedule, training và sampler.

### 8.3. Vòng lặp huấn luyện

```python
schedule = DDPMSchedule(num_timesteps=1000).to(device)
model = TinyNoisePredictor(in_channels=3).to(device)
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-4,
)

for epoch in range(num_epochs):
    running_loss = 0.0
    num_batches = 0

    for batch in train_loader:
        x0 = batch.to(device)

        # Ví dụ ảnh được chuẩn hóa về [-1, 1] trước khi vào đây.
        loss = ddpm_train_step(
            model,
            schedule,
            x0,
            optimizer,
        )

        running_loss += loss
        num_batches += 1

    mean_loss = running_loss / max(num_batches, 1)
    print(f"epoch={epoch + 1}, noise_mse={mean_loss:.6f}")
```

TinyNoisePredictor là mạng minh họa cho tensor ảnh nhỏ, không phải U-Net đầy đủ để tạo ảnh chất lượng cao. Với ảnh thực tế, model thường là U-Net có timestep conditioning. Dữ liệu đầu vào phải được chuẩn hóa nhất quán với miền dữ liệu mà model được huấn luyện.

## 9. Sampling: sinh dữ liệu từ Gaussian noise

### 9.1. Một bước reverse

Từ epsilon prediction, reverse mean:

$$
\mu_\theta(x_t,t)
=
\frac{1}{\sqrt{\alpha_t}}
\left(
x_t
-
\frac{\beta_t}{\sqrt{1-\bar\alpha_t}}
\epsilon_\theta(x_t,t)
\right).
$$

Với fixed posterior variance, lấy mẫu:

$$
x_{t-1}
=
\mu_\theta(x_t,t)
+
\sqrt{\tilde\beta_t}z,
\qquad z\sim\mathcal N(0,I).
$$

Ở bước cuối cùng về $x_0$, posterior variance bằng 0; không thêm noise nữa.

### 9.2. Sampling loop

```python
@torch.no_grad()
def ddpm_sample(model, schedule, shape, device):
    model.eval()

    x = torch.randn(shape, device=device)

    for step in reversed(range(schedule.num_timesteps)):
        timesteps = torch.full(
            (shape[0],),
            step,
            device=device,
            dtype=torch.long,
        )

        predicted_noise = model(x, timesteps)

        beta_t = schedule.extract(schedule.betas, timesteps, x)
        alpha_t = schedule.extract(schedule.alphas, timesteps, x)
        alpha_bar_t = schedule.extract(schedule.alpha_bars, timesteps, x)
        sqrt_recip_alpha_t = schedule.extract(
            schedule.sqrt_recip_alphas,
            timesteps,
            x,
        )

        mean = sqrt_recip_alpha_t * (
            x
            - beta_t
            / torch.sqrt(1.0 - alpha_bar_t)
            * predicted_noise
        )

        if step > 0:
            variance = schedule.extract(
                schedule.posterior_variance,
                timesteps,
                x,
            )
            x = mean + torch.sqrt(variance) * torch.randn_like(x)
        else:
            x = mean

    return x
```

Ví dụ gọi sampler:

```python
samples = ddpm_sample(
    model=model,
    schedule=schedule,
    shape=(16, 3, 64, 64),
    device=device,
)

# Nếu dữ liệu ảnh đã được chuẩn hóa [-1, 1],
# chuyển về [0, 1] để hiển thị.
display_samples = (samples.clamp(-1, 1) + 1) / 2
```

Sampler cơ bản cần chạy đủ T bước và có chi phí đáng kể. Các sampler nhanh hơn có thể dùng ít bước hoặc một phương trình lấy mẫu khác; khi đó phải phân biệt rõ sampler và training objective. Không được lấy một sampler rút gọn rồi giả định nó tương đương chính xác với chuỗi reverse DDPM đầy đủ.

## 10. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Loss không giảm | Sai noise target, timestep indexing hoặc schedule | Kiểm tra closed-form q sample và shape |
| Mẫu sinh chỉ có noise | Reverse mean sai dấu/hệ số hoặc model chưa học | Kiểm tra công thức epsilon-to-mean và checkpoint |
| Mẫu bị bão hòa/clip mạnh | Data range không khớp hoặc x0 estimate sai | Kiểm tra normalization và clipping |
| Training loss tốt nhưng sample kém | Mạng chưa đủ năng lực, schedule hoặc sampler không khớp | Kiểm tra U-Net, timestep conditioning và sampling variance |
| Tất cả mẫu gần giống nhau | Collapse, sampling seed/initial noise bị tái sử dụng hoặc model underfit | Kiểm tra noise độc lập và diversity |
| Sampling lỗi ở bước cuối | Thêm noise ở t=1 hoặc index 0 | Không thêm Gaussian noise ở bước cuối |
| Output shape không khớp | Model dự đoán x0/velocity nhưng loss giả định epsilon | Đồng bộ parameterization |
| Train ổn nhưng GPU memory cao | Resolution/batch/attention lớn | Giảm batch, dùng mixed precision hoặc attention hiệu quả |
| Mô hình học kém ở timestep cao | SNR thấp, weighting hoặc capacity chưa phù hợp | Theo dõi loss theo timestep/SNR |
| Kết quả không tái lập | Seed, schedule, preprocessing hoặc EMA khác nhau | Lưu config và checkpoint đầy đủ |

### 10.1. Kiểm tra timestep indexing

Trong toán học thường dùng $t\in\{1,\ldots,T\}$ với $\bar\alpha_0=1$. Trong code, tensor schedule thường dùng index 0 đến $T-1$. Do đó:
- code index 0 tương ứng bước toán học 1;
- code index $T-1$ tương ứng bước toán học $T$;
- alpha-bar previous ở index 0 phải là 1;
- sampling kết thúc tại code index 0 và không thêm noise.

Một lỗi lệch index có thể khiến model học một noise level nhưng sampler áp dụng hệ số của timestep khác.

### 10.2. Kiểm tra data range

Với ảnh, nhiều DDPM implementations chuẩn hóa pixel về $[-1,1]$. Nếu model train trên [0,1] nhưng sampler/evaluation giả định [-1,1], mẫu có thể sai phân phối. Với audio hoặc time series, chuẩn hóa theo đơn vị và thống kê phù hợp; không áp dụng quy tắc ảnh một cách máy móc.

### 10.3. EMA weights

Exponential Moving Average (EMA) của model parameters thường được dùng để lấy mẫu ổn định hơn. EMA cập nhật chậm:

$$
\theta_{\mathrm{EMA}}
\leftarrow
\lambda\theta_{\mathrm{EMA}}
+
(1-\lambda)\theta.
$$

Nếu báo sample tạo từ EMA checkpoint, phải ghi rõ. Không đánh giá model EMA rồi công bố như checkpoint raw mà không nói.

## 11. Đánh giá DDPM

### 11.1. Training loss không đủ

Noise MSE thấp cho thấy model dự đoán noise tốt theo objective đã chọn, nhưng không trực tiếp đo chất lượng perceptual hoặc semantic của mẫu sinh. Cần đánh giá trên mẫu được sinh từ reverse process.

### 11.2. Chất lượng mẫu

Với ảnh:
- **FID:** so sánh phân phối feature giữa ảnh thật và ảnh sinh; thấp hơn thường tốt hơn trong cùng protocol.
- **KID:** kernel-based distance giữa các phân phối feature.
- **Precision/Recall for generative models:** phân tích fidelity và coverage/diversity theo một định nghĩa feature space.
- Đánh giá con người hoặc task-specific metrics khi phù hợp.

Với audio:
- Chất lượng cảm nhận, intelligibility, speaker/content consistency tùy mục tiêu.
- Spectral distance hoặc task-specific metrics có thể bổ sung nhưng không thay thế đánh giá nghe.

Với chuỗi thời gian:
- Sai số thống kê/phân phối, autocorrelation, seasonality, event frequency và downstream utility.
- Kiểm tra ràng buộc vật lý/nghiệp vụ nếu có.

### 11.3. Diversity và memorization

Một mô hình sinh tốt cần tạo mẫu đa dạng và hợp lệ:
- Sinh nhiều mẫu từ noise độc lập.
- Đo độ đa dạng trong feature space.
- Kiểm tra nearest neighbors với training data để phát hiện memorization.
- Đánh giá mode coverage, không chỉ độ sắc nét.
- Kiểm tra các nhóm hiếm và trường hợp ngoại lệ.

FID thấp không đảm bảo không memorization hoặc không thiên lệch. Cần đánh giá nhiều khía cạnh và giữ sample count, preprocessing, feature extractor và dataset split giống nhau khi so sánh.

### 11.4. Ablation cần thiết

Có thể thay đổi:
- Noise schedule (linear/cosine).
- Số timesteps T.
- Epsilon prediction so với x0/v prediction.
- Fixed-small so với fixed-large/learned variance.
- Timestep weighting.
- U-Net depth, attention và channel width.
- EMA và sampling procedure.

Mỗi thí nghiệm chỉ nên thay đổi một số yếu tố có chủ đích và dùng cùng dữ liệu, compute budget, số mẫu sinh và evaluation protocol.

## 12. Checklist triển khai

### Forward process
- [ ] Beta schedule dương và nhỏ hơn 1.
- [ ] Alpha bằng 1 trừ beta.
- [ ] Alpha-bar là cumulative product đúng thứ tự.
- [ ] Closed-form q sample dùng cùng timestep convention.
- [ ] Noise lấy từ Gaussian chuẩn và cùng shape với x0.

### Noise prediction
- [ ] Mạng nhận x_t và timestep.
- [ ] Output cùng shape với noise target.
- [ ] Dấu và hệ số của noise prediction được kiểm tra bằng công thức.
- [ ] Loss reduction và timestep sampling được ghi rõ.
- [ ] Data normalization được cố định.

### Reverse process
- [ ] Reverse mean khớp parameterization.
- [ ] Variance trong sampler khớp training setup.
- [ ] Sampling bắt đầu từ Gaussian noise.
- [ ] Duyệt timestep giảm dần.
- [ ] Không thêm noise ở bước cuối.
- [ ] Checkpoint/EMA được xác định rõ.

### Đánh giá
- [ ] Không dùng training loss làm metric chất lượng sinh duy nhất.
- [ ] Dùng cùng sample count và preprocessing khi so model.
- [ ] Báo fidelity và diversity.
- [ ] Kiểm tra memorization và nhóm hiếm.
- [ ] Lưu schedule, seed, sampler, checkpoint và config.

## 13. Bài tập tự kiểm tra

### Bài 1 — Diễn giải noise schedule

Nếu $\beta_t$ tăng dần theo thời gian, điều gì xảy ra với $\alpha_t$ và $\bar\alpha_t$? Vì sao $x_T$ có thể gần Gaussian noise?

### Bài 2 — Tính closed-form noising

Cho $x_0=0.6$, $\bar\alpha_t=0.64$ và $\epsilon=-0.5$. Tính $x_t$ theo công thức forward closed form.

### Bài 3 — Suy ra x0 từ noise prediction

Cho $x_t$, $\bar\alpha_t$ và $\epsilon_\theta(x_t,t)$. Viết công thức ước lượng $\hat x_0$. Nêu vì sao mạng phải biết timestep.

### Bài 4 — Noise prediction loss

Một batch có ảnh sạch $x_0$, timestep $t$ và Gaussian noise $\epsilon$. Hãy mô tả thứ tự tạo $x_t$, chạy model và tính simplified loss.

### Bài 5 — Reverse mean

Viết công thức $\mu_\theta(x_t,t)$ từ epsilon prediction. Thành phần nào phụ thuộc beta schedule? Vì sao không thể dùng công thức này nếu model output là x0 mà không đổi cách tính?

### Bài 6 — Bước cuối của sampler

Trong code, timestep được đánh chỉ số từ 0 đến T-1. Vì sao sampler không thêm noise khi step bằng 0?

### Bài 7 — Fixed variance

So sánh fixed-small dùng posterior variance với fixed-large dùng beta. Vì sao sampler phải khớp variance convention đã chọn?

### Bài 8 — Đọc kết quả

Hai DDPM có noise MSE validation gần bằng nhau, nhưng FID của model A tốt hơn và diversity thấp hơn model B. Hãy nêu cách diễn giải và các kiểm tra tiếp theo.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Khi beta tăng, alpha = 1 - beta giảm; tích alpha-bar thường giảm theo timestep. Thành phần tín hiệu $\sqrt{\bar\alpha_t}x_0$ yếu dần, noise chiếm ưu thế. Nếu schedule đủ dài và chọn phù hợp, phân phối cuối gần Gaussian chuẩn.

**Bài 2:** $x_t=0.8(0.6)+0.6(-0.5)=0.18$.

**Bài 3:** $\hat x_0=(x_t-\sqrt{1-\bar\alpha_t}\epsilon_\theta)/\sqrt{\bar\alpha_t}$. Timestep cho biết mức SNR/noise để mạng chọn phép khử nhiễu phù hợp.

**Bài 4:** Lấy t ngẫu nhiên; lấy epsilon Gaussian; tạo $x_t=\sqrt{\bar\alpha_t}x_0+\sqrt{1-\bar\alpha_t}\epsilon$; dự đoán epsilon bằng model; tối ưu MSE giữa epsilon thật và dự đoán.

**Bài 5:** $\mu_\theta=\frac{1}{\sqrt{\alpha_t}}\left(x_t-\frac{\beta_t}{\sqrt{1-\bar\alpha_t}}\epsilon_\theta(x_t,t)\right)$. Các hệ số alpha, beta và alpha-bar đến từ schedule. Nếu model dự đoán x0, phải chuyển x0 prediction sang mean theo posterior coefficients hoặc suy ra epsilon tương ứng trước khi dùng công thức epsilon parameterization.

**Bài 6:** Code index 0 là bước toán học đầu tiên, chuyển từ x1 về x0. Posterior variance tại bước này bằng 0 vì $x_0$ là biến cuối của chuỗi và không còn bước reverse tiếp theo cần thêm stochastic noise.

**Bài 7:** Fixed-small dùng posterior variance $\tilde\beta_t$, fixed-large dùng $\beta_t$. Chúng tạo độ ngẫu nhiên reverse khác nhau; dùng sai variance có thể làm sampler lệch so với mô hình đã huấn luyện.

**Bài 8:** FID thấp hơn có thể biểu thị fidelity tốt hơn theo feature extractor, còn diversity thấp cảnh báo mode coverage kém hoặc mẫu lặp. Kiểm tra Precision/Recall generative, số lượng mẫu, nearest-neighbor với train, các nhóm hiếm, nhiều seeds và cùng sampler/preprocessing.

</details>

## 14. Tài liệu tham khảo

- [Denoising Diffusion Probabilistic Models](https://arxiv.org/abs/2006.11239): công trình DDPM nền tảng, forward/reverse process và simplified noise-prediction objective.
- [Improved Denoising Diffusion Probabilistic Models](https://arxiv.org/abs/2102.09672): learned variance, cosine schedule và cải thiện sampling.
- [Diffusion Models Beat GANs on Image Synthesis](https://arxiv.org/abs/2105.05233): U-Net, classifier guidance và đánh giá chất lượng sinh.
- [Score-Based Generative Modeling through Stochastic Differential Equations](https://arxiv.org/abs/2011.13456): liên hệ score-based models với stochastic differential equations.
- [PyTorch](https://pytorch.org/docs/stable/index.html): tensor operations, autograd và training utilities.

## Tổng kết

DDPM xây dựng một forward process Gaussian có schedule xác định để biến dữ liệu thành noise, rồi học reverse process để khôi phục mẫu. Nhờ công thức closed form của $q(x_t\mid x_0)$, mỗi training step chỉ cần lấy một timestep, tạo noise trực tiếp và huấn luyện mạng dự đoán noise đó.

Simplified epsilon-prediction loss là MSE giữa noise thật và noise dự đoán, được lấy trung bình trên dữ liệu, noise và timestep. Từ noise prediction, ta suy ra ước lượng dữ liệu sạch và reverse mean để sampling từng bước từ Gaussian noise. Chất lượng DDPM phụ thuộc vào schedule, timestep conditioning, kiến trúc, variance convention và sampler; vì vậy cần kiểm tra đồng bộ training/sampling và đánh giá cả fidelity lẫn diversity.

