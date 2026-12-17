# Quá trình thêm nhiễu và học khử nhiễu trong diffusion model

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Mô hình khuếch tán  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào forward diffusion, reverse diffusion và cách huấn luyện DDPM.

Diffusion model tạo dữ liệu bằng cách học đảo ngược một quá trình làm nhiễu có kiểm soát. Trong quá trình tiến (*forward diffusion*), ta liên tục thêm Gaussian noise vào dữ liệu cho đến khi tín hiệu ban đầu gần như biến thành nhiễu chuẩn. Trong quá trình ngược (*reverse diffusion*), một mạng nơ-ron học dự đoán thành phần nhiễu ở từng mức thời gian để từng bước khôi phục mẫu có cấu trúc.

Với DDPM (*Denoising Diffusion Probabilistic Models*), forward process được xác định bởi một lịch noise schedule. Reverse process được mô hình hóa thành các phân phối Gaussian mà mean phụ thuộc vào đầu vào nhiễu và timestep. Khi sinh mẫu, ta lấy một tensor từ Gaussian chuẩn rồi lần lượt khử nhiễu qua các timestep.

Bài học đi từ công thức thêm nhiễu từng bước đến công thức lấy mẫu trực tiếp \(x_t\) từ \(x_0\), suy ra posterior, mục tiêu dự đoán noise, vòng lặp huấn luyện và sampling. Các ví dụ PyTorch minh họa DDPM không điều kiện cho ảnh liên tục.

Sau bài này, người học có thể:

1. Giải thích forward diffusion và reverse diffusion.
2. Định nghĩa \(\beta_t\), \(\alpha_t\) và cumulative product \(\bar\alpha_t\).
3. Suy ra công thức lấy mẫu \(x_t\) trực tiếp từ \(x_0\).
4. Giải thích posterior \(q(x_{t-1}\mid x_t,x_0)\).
5. Hiểu vì sao mạng thường dự đoán noise \(\epsilon_\theta(x_t,t)\).
6. Xây dựng noise schedule và timestep embedding bằng PyTorch.
7. Huấn luyện denoiser với noise prediction loss.
8. Thực hiện reverse sampling và chẩn đoán lỗi.

## 1. Ý tưởng của diffusion model

### 1.1. Hai quá trình ngược chiều

Giả sử \(x_0\) là một mẫu dữ liệu thật, chẳng hạn ảnh đã được chuẩn hóa. Forward process tạo chuỗi:

\[
x_0\rightarrow x_1\rightarrow x_2\rightarrow\cdots\rightarrow x_T,
\]

trong đó mỗi bước thêm một lượng Gaussian noise nhỏ. Khi \(T\) đủ lớn và lịch noise phù hợp:

\[
x_T\approx\mathcal N(0,I).
\]

Mô hình học quá trình ngược:

\[
x_T\rightarrow x_{T-1}\rightarrow\cdots
\rightarrow x_1\rightarrow x_0.
\]

Khi sinh mẫu mới, ta lấy \(x_T\) từ Gaussian chuẩn rồi dùng mạng khử nhiễu nhiều lần để tạo mẫu cuối.

### 1.2. Vì sao thêm nhiễu từng bước?

Thay vì yêu cầu mạng biến noise trắng thành một mẫu phức tạp trong một lần, diffusion chia bài toán thành các bước nhỏ. Ở mỗi timestep, mạng dự đoán lượng nhiễu hiện có dựa trên trạng thái hiện tại và mức nhiễu. Cùng một denoiser có thể xử lý nhiều mức noise vì timestep được đưa vào như một điều kiện.

| Quá trình | Hướng | Tham số được học? | Vai trò |
|---|---|---|---|
| Forward diffusion | Dữ liệu sang noise | Thường không trong DDPM cơ bản | Tạo các mức nhiễu có kiểm soát |
| Reverse diffusion | Noise sang dữ liệu | Có | Học cách sinh mẫu |

### 1.3. Gaussian noise và miền dữ liệu

Gaussian chuẩn nhiều chiều được ký hiệu:

\[
\epsilon\sim\mathcal N(0,I).
\]

Noise có cùng shape với mẫu dữ liệu. Với ảnh, input thường được chuẩn hóa về [-1,1] trước khi thêm noise. Nếu dữ liệu nằm trong [0,255] hoặc [0,1] nhưng model được thiết kế cho [-1,1], tỷ lệ tín hiệu/noise sẽ sai.

## 2. Ký hiệu và forward diffusion

### 2.1. Ký hiệu

| Ký hiệu | Ý nghĩa |
|---|---|
| \(x_0\) | Mẫu dữ liệu sạch |
| \(x_t\) | Mẫu tại timestep \(t\) sau khi thêm nhiễu |
| \(T\) | Tổng số timestep |
| \(\beta_t\) | Noise variance được thêm ở bước \(t\) |
| \(\alpha_t=1-\beta_t\) | Tỷ lệ tín hiệu giữ lại ở bước \(t\) |
| \(\bar\alpha_t=\prod_{s=1}^{t}\alpha_s\) | Tích lũy tỷ lệ tín hiệu giữ lại |
| \(\epsilon\) | Gaussian noise được lấy mẫu |
| \(\epsilon_\theta(x_t,t)\) | Noise do mạng dự đoán |

Trong công thức, timestep chạy từ 1 đến \(T\). Trong code PyTorch, ta thường đánh chỉ số từ 0 đến \(T-1\). Index 0 trong code tương ứng timestep toán học 1.

### 2.2. Một bước thêm nhiễu

DDPM định nghĩa phân phối chuyển tiếp:

\[
q(x_t\mid x_{t-1})
=\mathcal N\left(
\sqrt{\alpha_t}x_{t-1},
\beta_t I
\right),
\]

với:

\[
\alpha_t=1-\beta_t,\qquad 0<\beta_t<1.
\]

Có thể viết dưới dạng lấy mẫu:

\[
x_t=\sqrt{\alpha_t}x_{t-1}
+\sqrt{\beta_t}\epsilon_t,
\qquad \epsilon_t\sim\mathcal N(0,I).
\]

Hệ số \(\sqrt{\alpha_t}\) làm giảm biên độ tín hiệu trước đó; thành phần \(\sqrt{\beta_t}\epsilon_t\) thêm noise mới.

### 2.3. Markov chain và noise schedule

Vì mỗi bước chỉ phụ thuộc trạng thái ngay trước đó:

\[
q(x_{1:T}\mid x_0)
=\prod_{t=1}^{T}q(x_t\mid x_{t-1}).
\]

Dãy \(\beta_1,\ldots,\beta_T\) được gọi là noise schedule. Nếu beta quá nhỏ, tín hiệu giảm chậm và cần nhiều bước. Nếu beta quá lớn, một bước có thể phá hủy quá nhiều thông tin, khiến reverse transition khó học.

Một lịch tuyến tính:

\[
\beta_t=\beta_{\min}
+\frac{t-1}{T-1}(\beta_{\max}-\beta_{\min}).
\]

Một cấu hình minh họa cho \(T=1000\) là \(\beta_{\min}=10^{-4}\), \(\beta_{\max}=0.02\). Cosine schedule là một lựa chọn khác, điều khiển trực tiếp cumulative signal retention. Không có schedule tối ưu cho mọi dữ liệu và sampler.

### 2.4. Tích lũy tỷ lệ tín hiệu

Đặt:

\[
\bar\alpha_t=\prod_{s=1}^{t}\alpha_s,
\qquad \bar\alpha_0=1.
\]

Khi nhiều bước noise được áp dụng, tỷ lệ tín hiệu ban đầu còn lại giảm theo \(\bar\alpha_t\). Với lịch phù hợp, \(\bar\alpha_t\) tiến gần 0 ở cuối quá trình.

## 3. Lấy mẫu trực tiếp từ \(x_0\)

### 3.1. Phân phối đóng

Để huấn luyện, ta cần tạo một \(x_t\) ở timestep ngẫu nhiên. Không cần mô phỏng tuần tự tất cả các bước từ \(x_0\). Từ tính chất tổng của Gaussian độc lập, ta có:

\[
q(x_t\mid x_0)
=\mathcal N\left(
\sqrt{\bar\alpha_t}x_0,
(1-\bar\alpha_t)I
\right).
\]

Do đó, với \(\epsilon\sim\mathcal N(0,I)\):

\[
\boxed{
x_t=\sqrt{\bar\alpha_t}x_0
+\sqrt{1-\bar\alpha_t}\epsilon
}
\]

Đây là công thức quan trọng nhất để tạo dữ liệu noisy trong training.

### 3.2. Diễn giải

\[
x_t=
\underbrace{\sqrt{\bar\alpha_t}x_0}_{\text{tín hiệu còn lại}}
+
\underbrace{\sqrt{1-\bar\alpha_t}\epsilon}_{\text{nhiễu đã thêm}}.
\]

- Khi \(t\) nhỏ, \(\bar\alpha_t\) thường gần 1: mẫu còn nhiều thông tin gốc.
- Khi \(t\) tăng, \(\bar\alpha_t\) giảm: noise chiếm tỷ trọng lớn hơn.
- Ở cuối lịch, \(x_t\) gần Gaussian noise.

### 3.3. Ví dụ số

Giả sử \(\bar\alpha_t=0.64\), \(x_0=2\), \(\epsilon=-1\). Khi đó:

\[
x_t=\sqrt{0.64}\times2+\sqrt{0.36}\times(-1)
=0.8\times2-0.6=1.0.
\]

Tín hiệu ban đầu đóng góp 1,6; noise đóng góp -0,6; tổng là 1,0.

### 3.4. Signal-to-noise ratio

SNR của forward process:

\[
\operatorname{SNR}(t)=
\frac{\bar\alpha_t}{1-\bar\alpha_t}.
\]

SNR cao nghĩa là tín hiệu gốc chiếm ưu thế; SNR thấp nghĩa là noise chiếm ưu thế. SNR giúp diễn giải độ khó của từng timestep và là cơ sở cho một số biến thể weighting loss.

## 4. Reverse diffusion và posterior

### 4.1. Mô hình hóa phân phối ngược

Ta muốn mô hình hóa:

\[
p_\theta(x_{0:T})
=p(x_T)\prod_{t=1}^{T}
p_\theta(x_{t-1}\mid x_t),
\]

với prior cuối:

\[
p(x_T)=\mathcal N(0,I).
\]

Mỗi reverse transition thường được tham số hóa thành Gaussian:

\[
p_\theta(x_{t-1}\mid x_t)
=\mathcal N(
\mu_\theta(x_t,t),
\Sigma_\theta(x_t,t)
).
\]

Mạng nơ-ron dự đoán mean hoặc một đại lượng tương đương để xác định reverse transition. Trong DDPM cơ bản, variance có thể cố định theo schedule; một số biến thể học variance.

### 4.2. Posterior khi biết mẫu gốc

Trong forward process, nếu biết cả \(x_t\) và \(x_0\), posterior có dạng:

\[
q(x_{t-1}\mid x_t,x_0)
=\mathcal N(
\tilde\mu_t(x_t,x_0),
\tilde\beta_t I
),
\]

với:

\[
\tilde\beta_t
=\frac{1-\bar\alpha_{t-1}}
{1-\bar\alpha_t}\beta_t,
\]

\[
\tilde\mu_t(x_t,x_0)
=
\frac{\sqrt{\bar\alpha_{t-1}}\beta_t}
{1-\bar\alpha_t}x_0
+
\frac{\sqrt{\alpha_t}(1-\bar\alpha_{t-1})}
{1-\bar\alpha_t}x_t.
\]

Đây là posterior chính xác của forward process. Khi sampling, ta không biết \(x_0\), vì vậy mạng cần dự đoán thông tin cho phép xây dựng reverse mean.

### 4.3. Dự đoán noise

Từ công thức lấy mẫu trực tiếp:

\[
x_t=\sqrt{\bar\alpha_t}x_0
+\sqrt{1-\bar\alpha_t}\epsilon,
\]

ta có:

\[
\hat x_0=
\frac{x_t-\sqrt{1-\bar\alpha_t}
\epsilon_\theta(x_t,t)}
{\sqrt{\bar\alpha_t}}.
\]

Nếu mạng dự đoán noise chính xác, \(\hat x_0\) là ước lượng mẫu sạch. Thay biểu thức này vào posterior mean cho công thức DDPM noise-prediction:

\[
\boxed{
\mu_\theta(x_t,t)=
\frac{1}{\sqrt{\alpha_t}}
\left(
x_t-
\frac{\beta_t}{\sqrt{1-\bar\alpha_t}}
\epsilon_\theta(x_t,t)
\right)
}
\]

Mạng học regression noise có target biết chính xác vì noise đã được lấy mẫu trong forward process.

### 4.4. Reverse variance và bước lấy mẫu

Posterior variance:

\[
\tilde\beta_t
=\beta_t\frac{1-\bar\alpha_{t-1}}
{1-\bar\alpha_t}.
\]

Hai lựa chọn variance cố định thường gặp:

- Fixed-small: \(\sigma_t^2=\tilde\beta_t\), dùng posterior variance.
- Fixed-large: dùng variance gần \(\beta_t\) theo recipe cụ thể.

Ancestral sampling:

\[
x_{t-1}=\mu_\theta(x_t,t)+\sigma_t z,
\qquad z\sim\mathcal N(0,I).
\]

Ở bước cuối \(t=1\), không thêm noise mới. Một số sampler như DDIM dùng đường lấy mẫu ít ngẫu nhiên hơn hoặc deterministic theo cấu hình; đó là sampler khác với ancestral DDPM sampling.

## 5. Mục tiêu huấn luyện noise prediction

### 5.1. Quy trình một batch

1. Lấy mẫu dữ liệu sạch \(x_0\).
2. Lấy timestep \(t\) ngẫu nhiên.
3. Lấy noise \(\epsilon\sim\mathcal N(0,I)\).
4. Tạo \(x_t\) bằng công thức đóng.
5. Dự đoán noise từ \((x_t,t)\).
6. Tính loss giữa noise thật và noise dự đoán.

### 5.2. Simplified objective

\[
\boxed{
\mathcal L_{\mathrm{simple}}
=
\mathbb E_{x_0,\epsilon,t}
\left[
\|\epsilon-
\epsilon_\theta(
\sqrt{\bar\alpha_t}x_0+
\sqrt{1-\bar\alpha_t}\epsilon,t
)\|_2^2
\right]
}
\]

Trong baseline, \(t\) thường được lấy đều từ \(\{1,\ldots,T\}\) và loss là MSE không trọng số. Các biến thể có thể thay đổi phân phối timestep hoặc weighting theo SNR.

### 5.3. Liên hệ với ELBO

DDPM có thể được xây dựng từ việc tối ưu variational lower bound của log-likelihood dữ liệu. Các KL terms giữa forward posterior và reverse model dẫn đến những mục tiêu liên quan đến dự đoán noise. Simplified noise MSE là objective thực dụng với weighting đơn giản hóa; nó không đồng nhất với mọi cách weighting của variational bound.

## 6. Timestep conditioning và kiến trúc denoiser

### 6.1. Vì sao mạng cần biết timestep?

Một mẫu có mức nhiễu thấp thường cần chỉnh sửa nhẹ; một mẫu có mức nhiễu cao cần khôi phục cấu trúc lớn hơn. Nếu không cung cấp timestep, mạng phải suy đoán mức nhiễu chỉ từ input. Timestep conditioning cho mạng biết trạng thái đang ở đâu trong noise schedule.

### 6.2. Sinusoidal timestep embedding

Timestep nguyên được biến thành vector:

\[
e_t=\operatorname{TimeEmbedding}(t).
\]

Một lựa chọn phổ biến:

\[
e_{t,2i}=\sin(t\omega_i),\qquad
e_{t,2i+1}=\cos(t\omega_i).
\]

Embedding thường đi qua MLP rồi được cộng vào feature maps hoặc dùng trong adaptive normalization.

### 6.3. Denoiser cho ảnh

U-Net là kiến trúc phổ biến:

- Downsampling path gom ngữ cảnh ở nhiều độ phân giải.
- Residual blocks xử lý feature maps.
- Timestep embedding được chiếu vào các block.
- Upsampling path khôi phục độ phân giải.
- Skip connections giữ thông tin không gian.

Ví dụ bên dưới dùng CNN residual nhỏ để minh họa luồng conditioning. Nó không phải U-Net chất lượng cao cho ảnh độ phân giải lớn.

## 7. PyTorch: noise schedule và forward noising

### 7.1. Tạo schedule

~~~python
import torch

def make_linear_schedule(
    num_steps,
    beta_start=1e-4,
    beta_end=0.02,
    device="cpu",
):
    betas = torch.linspace(
        beta_start, beta_end, num_steps, device=device
    )
    alphas = 1.0 - betas
    alpha_bar = torch.cumprod(alphas, dim=0)
    alpha_bar_prev = torch.cat([
        torch.ones(1, device=device),
        alpha_bar[:-1],
    ])
    posterior_variance = (
        betas * (1.0 - alpha_bar_prev)
        / (1.0 - alpha_bar)
    )
    return {
        "betas": betas,
        "alphas": alphas,
        "alpha_bar": alpha_bar,
        "alpha_bar_prev": alpha_bar_prev,
        "posterior_variance": posterior_variance,
        "num_steps": num_steps,
    }

schedule = make_linear_schedule(1000)
~~~

Index 0 tương ứng timestep toán học 1. Phần tử đầu của alpha_bar_prev được đặt bằng 1, đúng với \(\bar\alpha_0=1\); posterior variance ở index đầu bằng 0.

### 7.2. Lấy hệ số theo batch timestep

Hệ số schedule có shape [T], trong khi ảnh có shape [B,C,H,W]. Hàm sau reshape hệ số thành [B,1,1,1] để broadcasting:

~~~python
def extract(values, timesteps, x_shape):
    batch_size = timesteps.shape[0]
    out = values.gather(0, timesteps)
    return out.reshape(
        batch_size,
        *([1] * (len(x_shape) - 1)),
    )
~~~

Timestep phải là tensor integer trên cùng device với schedule values. Nếu schedule nằm trên GPU nhưng timesteps ở CPU, phép gather sẽ lỗi.

### 7.3. Hàm q_sample

~~~python
def q_sample(x0, timesteps, noise, schedule):
    sqrt_alpha_bar = extract(
        torch.sqrt(schedule["alpha_bar"]),
        timesteps,
        x0.shape,
    )
    sqrt_one_minus_alpha_bar = extract(
        torch.sqrt(1.0 - schedule["alpha_bar"]),
        timesteps,
        x0.shape,
    )
    return (
        sqrt_alpha_bar * x0
        + sqrt_one_minus_alpha_bar * noise
    )
~~~

Hàm tạo trực tiếp \(x_t\) từ \(x_0\), không chạy vòng lặp qua các timestep trung gian.

## 8. PyTorch: mạng dự đoán noise

### 8.1. Time embedding

~~~python
import math
import torch
from torch import nn
import torch.nn.functional as F

class SinusoidalTimeEmbedding(nn.Module):
    def __init__(self, embedding_dim):
        super().__init__()
        self.embedding_dim = embedding_dim

    def forward(self, timesteps):
        half_dim = self.embedding_dim // 2
        frequencies = torch.exp(
            -math.log(10_000.0)
            * torch.arange(
                half_dim, device=timesteps.device
            ).float()
            / max(half_dim - 1, 1)
        )
        angles = (
            timesteps.float().unsqueeze(1)
            * frequencies.unsqueeze(0)
        )
        embedding = torch.cat(
            [torch.sin(angles), torch.cos(angles)],
            dim=1,
        )
        if self.embedding_dim % 2:
            embedding = F.pad(embedding, (0, 1))
        return embedding
~~~

### 8.2. Residual block có time conditioning

~~~python
class TimeResidualBlock(nn.Module):
    def __init__(self, channels, time_dim):
        super().__init__()
        self.norm1 = nn.GroupNorm(8, channels)
        self.conv1 = nn.Conv2d(
            channels, channels, kernel_size=3, padding=1
        )
        self.time_proj = nn.Linear(time_dim, channels)
        self.norm2 = nn.GroupNorm(8, channels)
        self.conv2 = nn.Conv2d(
            channels, channels, kernel_size=3, padding=1
        )

    def forward(self, x, time_embedding):
        h = self.conv1(F.silu(self.norm1(x)))
        time_bias = self.time_proj(
            F.silu(time_embedding)
        )[:, :, None, None]
        h = h + time_bias
        h = self.conv2(F.silu(self.norm2(h)))
        return x + h
~~~

### 8.3. Tiny denoiser

~~~python
class TinyDenoiser(nn.Module):
    def __init__(self, image_channels=3, hidden_channels=64):
        super().__init__()
        time_dim = hidden_channels * 4
        self.time_embedding = SinusoidalTimeEmbedding(128)
        self.time_mlp = nn.Sequential(
            nn.Linear(128, time_dim),
            nn.SiLU(),
            nn.Linear(time_dim, time_dim),
        )
        self.input_conv = nn.Conv2d(
            image_channels, hidden_channels,
            kernel_size=3, padding=1,
        )
        self.block1 = TimeResidualBlock(hidden_channels, time_dim)
        self.block2 = TimeResidualBlock(hidden_channels, time_dim)
        self.output_norm = nn.GroupNorm(8, hidden_channels)
        self.output_conv = nn.Conv2d(
            hidden_channels, image_channels,
            kernel_size=3, padding=1,
        )

    def forward(self, x_t, timesteps):
        time = self.time_mlp(
            self.time_embedding(timesteps)
        )
        h = self.input_conv(x_t)
        h = self.block1(h, time)
        h = self.block2(h, time)
        return self.output_conv(F.silu(self.output_norm(h)))
~~~

Đây là mạng nhỏ để minh họa luồng tensor. Với ảnh lớn, U-Net nhiều độ phân giải, attention và nhiều residual blocks thường phù hợp hơn.

## 9. Huấn luyện DDPM

### 9.1. Training step

Mỗi batch lấy timestep độc lập cho từng mẫu, tạo noisy sample rồi dự đoán noise:

~~~python
import torch
import torch.nn.functional as F

def diffusion_training_step(
    model,
    clean_images,
    schedule,
    optimizer,
):
    device = clean_images.device
    batch_size = clean_images.shape[0]
    num_steps = schedule["num_steps"]

    timesteps = torch.randint(
        low=0,
        high=num_steps,
        size=(batch_size,),
        device=device,
        dtype=torch.long,
    )
    noise = torch.randn_like(clean_images)
    noisy_images = q_sample(
        clean_images, timesteps, noise, schedule
    )

    predicted_noise = model(noisy_images, timesteps)
    loss = F.mse_loss(predicted_noise, noise)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
    return loss.detach()
~~~

### 9.2. Vòng lặp huấn luyện

~~~python
device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)
num_steps = 1000
schedule = make_linear_schedule(num_steps, device=device)
model = TinyDenoiser().to(device)
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=2e-4,
    weight_decay=1e-4,
)

for epoch in range(num_epochs):
    model.train()
    total_loss = 0.0
    num_batches = 0
    for images, _ in train_loader:
        images = images.to(device)
        # Giả sử dataset trả ảnh trong [0, 1].
        clean_images = images * 2.0 - 1.0
        loss = diffusion_training_step(
            model, clean_images, schedule, optimizer
        )
        total_loss += loss.item()
        num_batches += 1
    print(
        f"epoch={epoch} "
        f"loss={total_loss / max(num_batches, 1):.5f}"
    )
~~~

Nếu transform của dataset đã chuẩn hóa ảnh về [-1,1], không nhân 2 rồi trừ 1 lần nữa. Training và sampling phải dùng cùng normalization.

### 9.3. Vì sao không cần nhãn lớp?

Noise target được tạo từ mẫu sạch và noise đã lấy mẫu. Training loop không cần class label. Nếu muốn conditional diffusion, có thể thêm class/text condition vào mạng; đó là phần mở rộng so với mô hình không điều kiện trong ví dụ này.

### 9.4. Theo dõi quá trình học

Ngoài scalar loss, nên lưu ảnh sạch, ảnh forward-noised ở nhiều timestep, noise thật và noise dự đoán, reverse samples, checkpoint và noise schedule. Training loss giảm nhưng reverse samples vô nghĩa có thể báo hiệu lỗi normalization, sampler, timestep indexing hoặc model capacity.

## 10. Reverse sampling

### 10.1. Công thức cập nhật

Với noise prediction:

\[
\mu_\theta(x_t,t)=
\frac{1}{\sqrt{\alpha_t}}
\left(
x_t-
\frac{\beta_t}{\sqrt{1-\bar\alpha_t}}
\epsilon_\theta(x_t,t)
\right).
\]

Ancestral sampling:

\[
x_{t-1}=
\mu_\theta(x_t,t)
+\sqrt{\tilde\beta_t}z,
\qquad z\sim\mathcal N(0,I),
\]

với \(t>1\). Ở bước cuối \(t=1\), không thêm noise mới.

### 10.2. Code sampling

~~~python
@torch.no_grad()
def sample_ddpm(model, schedule, image_shape, device):
    model.eval()
    num_steps = schedule["num_steps"]
    x = torch.randn(image_shape, device=device)

    for index in reversed(range(num_steps)):
        timesteps = torch.full(
            (image_shape[0],),
            index,
            device=device,
            dtype=torch.long,
        )
        beta_t = schedule["betas"][index]
        alpha_t = schedule["alphas"][index]
        alpha_bar_t = schedule["alpha_bar"][index]

        predicted_noise = model(x, timesteps)
        mean = (
            x
            - beta_t
            / torch.sqrt(1.0 - alpha_bar_t)
            * predicted_noise
        ) / torch.sqrt(alpha_t)

        if index > 0:
            variance = schedule["posterior_variance"][index]
            x = mean + torch.sqrt(variance) * torch.randn_like(x)
        else:
            x = mean

    return x.clamp(-1.0, 1.0)
~~~

Index 0 trong code tương ứng timestep toán học 1, vì vậy nhánh index lớn hơn 0 bỏ noise ở bước cuối. Code dùng posterior variance \(\tilde\beta_t\), tương ứng fixed-small variance.

### 10.3. Đổi miền dữ liệu để hiển thị

Nếu model sinh ảnh trong [-1,1], đổi về [0,1] trước khi hiển thị:

~~~python
display_samples = (
    samples.clamp(-1.0, 1.0) + 1.0
) / 2.0
~~~

Không dùng ảnh đã đổi về [0,1] làm input sampler ở giữa quá trình. Clamp quá sớm trong reverse loop có thể làm thay đổi phân phối lấy mẫu.

### 10.4. Chi phí sampling

Ancestral DDPM thường gọi denoiser một lần cho mỗi timestep. Với \(T=1000\), một mẫu cần khoảng 1000 lần forward của mạng. Sampler nhanh hơn có thể giảm số bước, nhưng thay đổi đường lấy mẫu và cần cấu hình tương thích với mô hình.

## 11. Tham số hóa đầu ra và điều kiện hóa

### 11.1. Noise, x0 và velocity prediction

DDPM cơ bản trong bài dự đoán noise:

\[
\epsilon_\theta(x_t,t).
\]

Một lựa chọn khác là dự đoán trực tiếp dữ liệu sạch:

\[
\hat x_0=f_\theta(x_t,t).
\]

Một số mô hình dùng velocity:

\[
v_t=\sqrt{\bar\alpha_t}\epsilon
-\sqrt{1-\bar\alpha_t}x_0.
\]

Từ \(x_t\) và \(v_t\), có thể suy ra \(x_0\) và \(\epsilon\). Các tham số hóa có đặc tính tối ưu hóa khác nhau. Checkpoint phải lưu prediction type; sampler không được diễn giải output noise thành \(x_0\) hoặc velocity.

### 11.2. Conditional diffusion

Muốn tạo mẫu theo nhãn hoặc văn bản, mạng nhận thêm condition \(c\):

\[
\epsilon_\theta(x_t,t,c).
\]

Condition có thể là class embedding, text embedding, image condition, mask, layout hoặc metadata. Có thể kết hợp condition bằng concatenation, cross-attention hoặc adaptive normalization.

### 11.3. Classifier-free guidance

Classifier-free guidance huấn luyện mô hình có lúc nhận condition, có lúc condition bị bỏ:

\[
\epsilon_{\mathrm{guided}}
=\epsilon_\theta(x_t,t,\varnothing)
+w\left[
\epsilon_\theta(x_t,t,c)
-\epsilon_\theta(x_t,t,\varnothing)
\right].
\]

\(w\) là guidance scale. Giá trị lớn thường làm mẫu bám condition mạnh hơn nhưng có thể giảm đa dạng hoặc tạo artifact. Code bài học là mô hình không điều kiện; guidance cần sửa dataset, model forward và training objective để hỗ trợ condition dropout.

## 12. Chất lượng, lỗi thường gặp và chẩn đoán

### 12.1. Các yếu tố ảnh hưởng

- **Noise schedule:** quyết định SNR theo timestep.
- **Denoiser capacity:** U-Net nhỏ có thể không đủ mô hình hóa dữ liệu phức tạp.
- **Timestep sampling/loss weighting:** thay đổi cách các mức noise đóng góp vào gradient.
- **Normalization:** sai scale làm thay đổi tỷ lệ tín hiệu/noise.
- **Optimizer, batch size và EMA:** ảnh hưởng độ ổn định và chất lượng checkpoint.

EMA (*Exponential Moving Average*) làm mượt trọng số:

\[
\theta_{\mathrm{EMA}}
\leftarrow
\gamma\theta_{\mathrm{EMA}}
+(1-\gamma)\theta.
\]

Nếu dùng EMA để sampling, phải lưu và đánh giá đúng checkpoint EMA.

### 12.2. Đánh giá mẫu

Với ảnh, có thể dùng FID để so sánh phân phối feature của ảnh sinh và ảnh thật; Inception Score trong benchmark phù hợp; precision/recall cho generative models để phân tích fidelity và coverage; hoặc đánh giá con người/tác vụ miền cụ thể. FID phụ thuộc feature extractor, preprocessing và số lượng mẫu, vì vậy phải cố định protocol khi so sánh.

Một mô hình có thể tạo ảnh sắc nét nhưng lặp lại ít kiểu mẫu. Cần xem xét diversity và coverage, không chỉ chất lượng từng ảnh. Lưu các trạng thái ở một số timestep ngược để quan sát noise có giảm và cấu trúc có xuất hiện hợp lý hay không.

### 12.3. Bảng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Forward noising gần như không đổi ảnh | Beta quá nhỏ hoặc timestep indexing sai | Vẽ ảnh ở nhiều timestep và kiểm tra \(\bar\alpha_t\) |
| Ảnh thành noise ngay ở bước đầu | Beta quá lớn hoặc normalization sai | Kiểm tra beta schedule và miền pixel |
| Loss không giảm | Thiếu timestep conditioning, learning rate sai hoặc target mismatch | Kiểm tra noise target và tensor shape |
| Loss giảm nhưng samples vô nghĩa | Sampler formula/indexing sai hoặc model capacity thấp | Kiểm tra từng reverse step |
| Mẫu quá tối/sáng | Sai data range hoặc display conversion | Kiểm tra normalization và mapping |
| NaN trong loss | Schedule invalid hoặc phép chia không ổn định | Kiểm tra beta, alpha_bar và dtype |
| Artifact mạnh khi sampling | Reverse variance hoặc prediction type không khớp | Kiểm tra sampler và checkpoint config |
| Model không phản ứng với timestep | Embedding không được truyền vào blocks | Kiểm tra time conditioning |
| Sampling chậm | Quá nhiều denoising steps | Thử sampler ít bước đã được kiểm chứng |
| Mẫu đa dạng kém | Overfitting, guidance quá mạnh hoặc sampling issue | So sánh nhiều seed và guidance scale |

## 13. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Tính alpha

Ở một timestep có \(\beta_t=0.02\). Tính \(\alpha_t\). Phương sai noise được thêm ở bước này là bao nhiêu?

### Bài 2 — Forward sampling

Cho \(\bar\alpha_t=0.64\), \(x_0=2\), \(\epsilon=-1\). Tính \(x_t\) theo công thức đóng.

### Bài 3 — Tín hiệu và noise

Khi \(\bar\alpha_t\) giảm từ 0.9 xuống 0.1, thành phần nào trong công thức \(x_t\) tăng tương đối? SNR thay đổi theo hướng nào?

### Bài 4 — Timestep conditioning

Vì sao cùng một mạng denoiser cần nhận timestep \(t\) thay vì chỉ nhận \(x_t\)?

### Bài 5 — Noise prediction loss

Noise target là \(\epsilon=[1,-1]\), mạng dự đoán \(\hat\epsilon=[0.5,-0.5]\). Tính MSE trung bình trên hai phần tử.

### Bài 6 — Posterior variance

Vì sao posterior variance \(\tilde\beta_1\) bằng 0 theo quy ước \(\bar\alpha_0=1\)? Điều này liên hệ thế nào với bước sampling cuối?

### Bài 7 — Sampling direction

Khi sinh ảnh, mô hình khởi tạo từ \(x_T\sim\mathcal N(0,I)\) rồi đi theo chiều nào? Vì sao không bắt đầu bằng ảnh sạch \(x_0\)?

### Bài 8 — Prediction parameterization

Checkpoint được huấn luyện dự đoán \(\epsilon\), nhưng sampler diễn giải output như \(x_0\). Điều gì có thể xảy ra? Cần lưu metadata nào?

### Bài 9 — Normalization

Dataset trả ảnh trong [0,1], nhưng mô hình được huấn luyện với ảnh [-1,1]. Nếu sampling không khớp miền dữ liệu, biểu hiện nào có thể xuất hiện? Nêu cách sửa.

### Lời giải tự đối chiếu

**Bài 1.** \(\alpha_t=1-\beta_t=0.98\). Phương sai noise được thêm là \(\beta_t=0.02\).

**Bài 2.** \(x_t=\sqrt{0.64}\times2+\sqrt{0.36}\times(-1)=1.6-0.6=1.0\).

**Bài 3.** Khi \(\bar\alpha_t\) giảm, hệ số tín hiệu \(\sqrt{\bar\alpha_t}\) giảm và hệ số noise \(\sqrt{1-\bar\alpha_t}\) tăng. SNR giảm.

**Bài 4.** Timestep cho biết mức nhiễu hiện tại. Cùng một cấu trúc \(x_t\) có thể cần mức khử nhiễu khác nhau tùy noise level; conditioning giúp mạng chọn phép biến đổi phù hợp.

**Bài 5.** MSE \(=((1-0.5)^2+(-1+0.5)^2)/2=(0.25+0.25)/2=0.25\).

**Bài 6.** \(\tilde\beta_1=\beta_1(1-\bar\alpha_0)/(1-\bar\alpha_1)=0\), vì \(\bar\alpha_0=1\). Ở bước cuối, không thêm noise mới.

**Bài 7.** Bắt đầu từ Gaussian noise rồi chạy reverse process \(T,T-1,\ldots,1\). Sinh mẫu mới không có ảnh sạch ban đầu; mạng học biến noise thành dữ liệu.

**Bài 8.** Reverse update sai vì output bị diễn giải sai tham số hóa, dẫn đến mẫu hỏng hoặc không hội tụ. Cần lưu prediction type, noise schedule và sampler configuration.

**Bài 9.** Scale tín hiệu/noise sai có thể làm ảnh sinh quá tối, sáng, bão hòa hoặc reverse process không ổn định. Dùng cùng normalization ở training và sampling; nếu train trên [-1,1], đổi ảnh [0,1] bằng \(2x-1\) và chỉ đổi về [0,1] khi hiển thị.

## 14. Checklist triển khai DDPM

- [ ] Dữ liệu có miền giá trị và normalization được xác định rõ.
- [ ] Noise schedule có \(\beta_t\) hợp lệ.
- [ ] \(\alpha_t\) và \(\bar\alpha_t\) được tính đúng thứ tự.
- [ ] Code indexing 0-based khớp công thức 1-based.
- [ ] Forward sampling dùng đúng \(\sqrt{\bar\alpha_t}\) và \(\sqrt{1-\bar\alpha_t}\).
- [ ] Timestep được lấy mẫu và truyền vào denoiser.
- [ ] Noise target chính là noise đã dùng để tạo \(x_t\).
- [ ] Loss so sánh predicted noise với noise target.
- [ ] Reverse mean dùng đúng prediction parameterization.
- [ ] Reverse variance khớp sampler và checkpoint.
- [ ] Bước sampling cuối không thêm Gaussian noise.
- [ ] Model output giữ đúng shape và channel count.
- [ ] Training và sampling dùng cùng data normalization.
- [ ] Đã kiểm tra forward noising ở nhiều timestep.
- [ ] Đã lưu noise schedule, prediction type và model config.
- [ ] Đã lưu EMA weights nếu sử dụng.
- [ ] Sampling được đánh giá trên nhiều seed.
- [ ] Chất lượng và diversity được xem xét cùng nhau.
- [ ] FID hoặc metric khác dùng cùng preprocessing và sample count.
- [ ] Checkpoint được tái lập với đúng sampler configuration.

**Ghi nhớ:** Forward diffusion thêm Gaussian noise theo lịch \(\beta_t\); \(\alpha_t=1-\beta_t\) và \(\bar\alpha_t=\prod_{s=1}^{t}\alpha_s\) cho phép lấy mẫu trực tiếp \(x_t=\sqrt{\bar\alpha_t}x_0+\sqrt{1-\bar\alpha_t}\epsilon\). Denoiser nhận cả \(x_t\) và timestep, thường dự đoán noise \(\epsilon\) bằng MSE. Reverse process dùng dự đoán này để tính Gaussian mean và từng bước đi từ \(x_T\sim\mathcal N(0,I)\) về dữ liệu. Cài đặt phải nhất quán giữa noise schedule, indexing, prediction type, reverse variance và normalization. Hãy kiểm tra cả forward noising lẫn từng bước sampling để bảo đảm **mạng đang học đúng phép khử nhiễu mà sampler kỳ vọng**.
