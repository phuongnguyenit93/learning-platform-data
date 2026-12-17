# Sampling nhiều bước, DDIM và đánh đổi tốc độ với chất lượng

Mô hình khuếch tán (diffusion model) tạo dữ liệu bằng cách bắt đầu từ nhiễu rồi dần khử nhiễu qua nhiều bước. Trong quá trình huấn luyện, mạng học dự đoán thành phần nhiễu hoặc một đại lượng tương đương ở các mức nhiễu khác nhau. Khi sinh mẫu, sampler dùng dự đoán đó để cập nhật trạng thái hiện tại về một trạng thái ít nhiễu hơn.

Sampling nhiều bước thường tạo ra mẫu chất lượng tốt nhưng cần gọi mạng khử nhiễu nhiều lần. Mỗi lần gọi có thể chạy một U-Net hoặc backbone lớn trên toàn bộ tensor ảnh/latent, nên inference tốn thời gian và tài nguyên. **DDIM (Denoising Diffusion Implicit Models)** cho phép chọn một tập con timestep và xây dựng quỹ đạo lấy mẫu có thể xác định, nhờ đó giảm số lần gọi mạng mà vẫn giữ chất lượng tốt trong nhiều thiết lập.

Giảm số bước không miễn phí: nếu bỏ quá nhiều bước, mẫu có thể mất chi tiết, xuất hiện artifact hoặc lệch phân phối. Chất lượng còn phụ thuộc noise schedule, cách chọn timestep, prediction parameterization, guidance, độ phân giải và checkpoint. Vì vậy, cần đánh giá đồng thời chất lượng, độ đa dạng, số lần gọi mạng và latency trên cùng một protocol.

Bài học thuộc chương **Mô hình khuếch tán** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào sampling nhiều bước, DDIM và cách đánh đổi tốc độ với chất lượng sinh.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích forward diffusion và reverse sampling.
2. Phân biệt số timestep huấn luyện với số bước inference thực tế.
3. Mô tả ancestral sampling của DDPM và cách DDIM bỏ qua timestep.
4. Viết công thức DDIM update với timestep hiện tại, timestep trước đó và tham số eta.
5. Giải thích DDIM deterministic sampling khi eta bằng 0.
6. Chọn timestep subsequence và hiểu ảnh hưởng của spacing.
7. Phân biệt epsilon, x0 và v prediction khi triển khai sampler.
8. Viết sampler DDIM bằng PyTorch và kiểm tra các điều kiện số học.
9. Đo số lần gọi mạng, latency, throughput, memory và chất lượng đầu ra.
10. Thiết kế benchmark công bằng giữa DDPM và DDIM.

## 1. Tổng quan quá trình khuếch tán

Diffusion model định nghĩa một forward process thêm nhiễu dần vào dữ liệu thật x0, rồi học reverse process để khôi phục dữ liệu.

Gọi:

\[
\alpha_t=1-\beta_t,\qquad
\bar\alpha_t=\prod_{s=1}^{t}\alpha_s,
\]

trong đó beta_t là noise variance schedule ở bước t, còn alpha_bar_t là tích lũy signal coefficient.

Forward process có thể viết:

\[
q(x_t\mid x_{t-1})
=
\mathcal N(\sqrt{\alpha_t}x_{t-1},\beta_t I).
\]

Nhờ tính chất cộng nhiễu Gaussian, có thể lấy trực tiếp trạng thái ở timestep t từ x0:

\[
\boxed{
q(x_t\mid x_0)
=
\mathcal N(
\sqrt{\bar\alpha_t}x_0,
(1-\bar\alpha_t)I
).
}
\]

Tương đương:

\[
x_t
=
\sqrt{\bar\alpha_t}x_0
+
\sqrt{1-\bar\alpha_t}\epsilon,
\qquad
\epsilon\sim\mathcal N(0,I).
\]

Khi t tăng, thành phần tín hiệu giảm và thành phần nhiễu tăng. Ở timestep cuối, xT thường gần phân phối Gaussian chuẩn nếu schedule được thiết kế phù hợp.

### 1.1. Noise schedule

Noise schedule xác định beta_t hoặc alpha_bar_t theo timestep. Một số lựa chọn:

- Linear schedule: beta_t tăng tuyến tính trong một khoảng đã chọn.
- Cosine schedule: thiết kế đường cong alpha_bar_t gần cosine.
- Các schedule theo log-SNR hoặc được thiết kế riêng cho domain/model.

Schedule ảnh hưởng lượng tín hiệu còn lại ở từng timestep, độ khó của denoising objective và quỹ đạo sampling. Không thể thay schedule tùy ý ở inference mà không điều chỉnh cách diễn giải timestep/alpha của model.

Cần lưu cùng checkpoint:
- Betas hoặc alphas/alphas_cumprod.
- Số timestep huấn luyện T.
- Schedule type và tham số.
- Prediction type: epsilon, x0 hoặc v.
- Quy ước timestep index và scaling timestep đầu vào model.

### 1.2. Dự đoán nhiễu

Một cách huấn luyện phổ biến là cho mạng dự đoán nhiễu đã thêm:

\[
\epsilon_\theta(x_t,t)\approx\epsilon.
\]

Loss đơn giản:

\[
L_{\mathrm{simple}}
=
\mathbb E_{x_0,t,\epsilon}
\left[
\|\epsilon-\epsilon_\theta(x_t,t)\|_2^2
\right].
\]

Khi sampling, mạng nhận xt và timestep t, rồi dự đoán nhiễu. Sampler dùng dự đoán đó để ước lượng x0 và tính trạng thái ít nhiễu hơn.

### 1.3. Ước lượng dữ liệu sạch x0

Từ phương trình forward:

\[
x_t=
\sqrt{\bar\alpha_t}x_0+
\sqrt{1-\bar\alpha_t}\epsilon,
\]

nếu model dự đoán epsilon_theta, ta suy ra:

\[
\boxed{
\hat x_0
=
\frac{x_t-\sqrt{1-\bar\alpha_t}\,
\epsilon_\theta(x_t,t)}
{\sqrt{\bar\alpha_t}}.
}
\]

x0_hat là ước lượng ảnh/latent sạch tại timestep hiện tại. Chất lượng của nó phụ thuộc prediction error, đặc biệt ở timestep có signal coefficient nhỏ.

## 2. Reverse sampling của DDPM

Forward process dễ lấy mẫu vì chỉ thêm Gaussian noise. Reverse process cần mô hình học để dự đoán phân phối trạng thái trước đó.

Với forward Gaussian diffusion, posterior khi biết x0 có dạng:

\[
q(x_{t-1}\mid x_t,x_0)
=
\mathcal N(\tilde\mu_t(x_t,x_0),
\tilde\beta_t I),
\]

trong đó:

\[
\tilde\beta_t
=
\beta_t
\frac{1-\bar\alpha_{t-1}}
{1-\bar\alpha_t}.
\]

Posterior mean:

\[
\tilde\mu_t(x_t,x_0)
=
\frac{\sqrt{\bar\alpha_{t-1}}\beta_t}
{1-\bar\alpha_t}x_0
+
\frac{\sqrt{\alpha_t}(1-\bar\alpha_{t-1})}
{1-\bar\alpha_t}x_t.
\]

DDPM thay x0 chưa biết bằng ước lượng từ neural network, tạo reverse transition:

\[
p_\theta(x_{t-1}\mid x_t)
=
\mathcal N(\mu_\theta(x_t,t),\sigma_t^2 I).
\]

### 2.1. Công thức ancestral update

Với epsilon prediction, một dạng update thường dùng:

\[
\boxed{
x_{t-1}
=
\frac{1}{\sqrt{\alpha_t}}
\left(
x_t-
\frac{\beta_t}{\sqrt{1-\bar\alpha_t}}
\epsilon_\theta(x_t,t)
\right)
+
\sigma_t z,
}
\]

trong đó z là Gaussian noise khi cần lấy mẫu ngẫu nhiên; ở bước cuối không thêm noise. Một lựa chọn variance phổ biến là sigma_t^2 bằng tilde_beta_t, nhưng một số sampler/implementation có lựa chọn variance khác.

### 2.2. Vì sao DDPM sampling cần nhiều bước?

Trong ancestral sampling tiêu chuẩn, ta đi lần lượt:

\[
T\rightarrow T-1\rightarrow\cdots\rightarrow 1\rightarrow 0.
\]

Nếu T=1000, một ảnh cần khoảng 1000 lần gọi denoising network. Với batch B, độ phân giải cao hoặc U-Net lớn, chi phí này đáng kể.

Mỗi bước chỉ thay đổi trạng thái một lượng tương đối nhỏ theo noise schedule. Việc gọi mạng nhiều lần giúp reverse chain bám sát phân phối đã học, nhưng không phải lúc nào cũng cần chạy toàn bộ timestep để tạo mẫu có chất lượng chấp nhận được.

### 2.3. Ancestral sampling là ngẫu nhiên

Ở mỗi reverse step, DDPM thường thêm noise mới. Vì vậy, ngay cả khi trạng thái đầu vào cố định, các lần chạy có thể tạo trajectory khác nhau nếu random noise mỗi bước thay đổi.

Tính ngẫu nhiên này là một phần của transition distribution. Nó không đồng nghĩa mọi mẫu sẽ đa dạng tốt; mode collapse hoặc thiếu coverage vẫn có thể xuất hiện do model/training.

## 3. DDIM: ý tưởng và khác biệt với DDPM

DDIM xây dựng một family of sampling processes có cùng marginal forward distributions q(xt|x0) nhưng có thể dùng reverse trajectory khác với ancestral DDPM. Nhờ vậy, inference có thể nhảy qua các timestep thay vì cập nhật mọi bước liên tiếp.

Điểm quan trọng:
- DDIM không yêu cầu huấn luyện một denoiser hoàn toàn mới nếu dùng cùng prediction objective/schedule tương thích.
- DDIM là một lựa chọn sampler ở inference.
- Số timestep inference có thể nhỏ hơn nhiều so với số timestep huấn luyện.
- eta điều khiển lượng noise ngẫu nhiên được thêm vào update.
- Khi eta bằng 0, DDIM sampling trở thành deterministic với initial latent/noise cố định.

### 3.1. Chọn hai timestep bất kỳ

Giả sử đang ở timestep t, muốn nhảy về timestep s, với:

\[
s<t.
\]

Ký hiệu:

\[
a_t=\bar\alpha_t,\qquad a_s=\bar\alpha_s.
\]

Vì s<t, a_s lớn hơn hoặc bằng a_t: trạng thái tại s ít nhiễu hơn trạng thái tại t.

Trước tiên model dự đoán epsilon_theta(xt,t), rồi ước lượng:

\[
\hat x_0=
\frac{x_t-\sqrt{1-a_t}\epsilon_\theta(x_t,t)}
{\sqrt{a_t}}.
\]

DDIM update tổng quát:

\[
\boxed{
x_s=
\sqrt{a_s}\hat x_0
+
\sqrt{1-a_s-\sigma_t^2}\,
\epsilon_\theta(x_t,t)
+
\sigma_t z,
}
\]

với:

\[
\boxed{
\sigma_t
=
\eta
\sqrt{\frac{1-a_s}{1-a_t}}
\sqrt{1-\frac{a_t}{a_s}},
\qquad z\sim\mathcal N(0,I).
}
\]

Đây là dạng DDIM update cho một cặp timestep t đến s. Với bước cuối, có thể đặt s=-1 và quy ước a_s=1, khi đó x_s=x0_hat.

### 3.2. Vai trò của eta

eta điều khiển stochasticity của DDIM:

- eta=0: sigma_t=0, không thêm noise mới ở các bước reverse. Với initial noise cố định và phép tính deterministic, output được xác định.
- 0<eta<1: thêm một phần noise, tạo sampling stochastic ở mức trung gian.
- eta=1: với các bước liên tiếp, variance tương ứng với posterior variance thường dùng của DDPM; khi nhảy timestep, update vẫn dùng công thức DDIM cho khoảng nhảy đó.

Không nên hiểu eta là quality knob đơn điệu. Tăng eta không luôn làm ảnh đẹp hơn hoặc đa dạng hơn; kết quả phụ thuộc model, schedule, step count và domain.

### 3.3. DDIM với eta bằng 0

Khi eta=0:

\[
x_s=
\sqrt{a_s}\hat x_0
+
\sqrt{1-a_s}\epsilon_\theta(x_t,t).
\]

Không có hạng sigma_t z. Mỗi bước được xác định từ trạng thái hiện tại và model prediction.

Điều này giúp:
- Tái lập output với cùng initial latent/noise.
- Giảm số random draws trong reverse chain.
- Dễ so sánh sampling trajectory.
- Hỗ trợ các phương pháp DDIM inversion/interpolation trong một số workflow.

Tính deterministic không có nghĩa output luôn giống nhau giữa các lần gọi nếu initial noise khác nhau, condition khác nhau hoặc các kernel GPU không deterministic.

### 3.4. DDIM không làm inference miễn phí

DDIM giảm số lần gọi denoiser bằng cách chọn ít timestep hơn. Mỗi lần gọi vẫn chạy phần lớn computation của model. Nếu dùng 50 steps thay vì 1000, số network evaluations giảm khoảng 20 lần, nhưng wall-clock speedup thực tế có thể khác do overhead, batching, memory, guidance và phần cứng.

DDIM không tự làm backbone nhỏ hơn và không tự giảm chi phí của một lần forward pass.

## 4. Chọn timestep subset

Model có thể được huấn luyện với T=1000 timestep nhưng chỉ dùng K=50 hoặc K=20 bước khi inference. Ta chọn dãy timestep giảm dần:

\[
t_0>t_1>\cdots>t_{K-1}\ge0.
\]

Sampler bắt đầu từ t0 gần cuối noise schedule và cập nhật qua các mốc đã chọn.

### 4.1. Uniform spacing

Chọn các mốc cách đều theo chỉ số timestep. Đây là baseline dễ triển khai và thường có sẵn trong scheduler libraries.

Ví dụ với T=1000, K=5, một dãy minh họa:

\[
[999,749,500,250,0].
\]

Mỗi cặp timestep cách nhau khoảng 250 chỉ số. Các giá trị thực tế phụ thuộc cách rounding và scheduler implementation.

### 4.2. Non-uniform spacing

Có thể phân bố dày hơn ở vùng mà reverse trajectory nhạy hơn. Các chiến lược gồm:

- Quadratic spacing.
- Log-SNR spacing.
- Spacing dựa trên noise level hoặc sigma.
- Scheduler-specific timestep sequence.

Uniform timestep index không nhất thiết tương đương uniform change in SNR. Vì vậy, hai schedule có cùng số bước nhưng phân bố timestep khác nhau có thể cho chất lượng khác nhau.

### 4.3. Không đánh số lại timestep cho model

Đây là lỗi triển khai quan trọng. Nếu model được huấn luyện với timestep gốc từ 0 đến T-1, khi inference chọn subset, hãy truyền đúng các chỉ số gốc đó cho timestep embedding.

Ví dụ, dãy inference [999, 799, 599, 399, 199, 0] phải được truyền vào model đúng như vậy. Không thay bằng [5,4,3,2,1,0]; model chưa được huấn luyện để hiểu các nhãn timestep mới này.

Một số model dùng timestep liên tục hoặc rescale timestep về một miền khác; khi đó phải theo đúng convention trong training config.

### 4.4. Số bước và độ phủ noise range

Nếu chỉ chọn timestep gần vùng ít nhiễu mà bỏ qua vùng nhiễu cao, sampler có thể bắt đầu từ trạng thái không tương thích với initial Gaussian noise. Ngược lại, nếu dãy timestep bỏ qua quá nhiều đoạn ở vùng quan trọng, denoising update có thể sai số lớn.

Timestep sequence phải:
- Đi từ noise level cao đến thấp.
- Phù hợp schedule đã dùng khi train.
- Có endpoint đúng theo convention của model.
- Không trùng lặp ngoài chủ đích.
- Được lưu cùng benchmark.

## 5. Prediction parameterization: epsilon, x0 và v

Sampler phải biết output của model đại diện cho đại lượng nào. Không thể lấy mọi output và diễn giải như epsilon.

### 5.1. Epsilon prediction

Model dự đoán noise:

\[
\hat\epsilon=\epsilon_\theta(x_t,t).
\]

Suy ra:

\[
\hat x_0=
\frac{x_t-\sqrt{1-a_t}\hat\epsilon}{\sqrt{a_t}}.
\]

Đây là parameterization được dùng trong công thức DDIM ở các phần trên.

### 5.2. x0 prediction

Nếu model dự đoán trực tiếp dữ liệu sạch:

\[
\hat x_0=f_\theta(x_t,t),
\]

thì có thể suy ra epsilon tương ứng:

\[
\hat\epsilon=
\frac{x_t-\sqrt{a_t}\hat x_0}
{\sqrt{1-a_t}}.
\]

Cần cẩn thận ở timestep có 1-a_t rất nhỏ; implementation thường dùng scheduler đã xử lý numerical stability.

### 5.3. v prediction

Một parameterization thường dùng là:

\[
v=
\sqrt{a_t}\epsilon-\sqrt{1-a_t}x_0.
\]

Từ xt và v, có thể khôi phục:

\[
\hat x_0=
\sqrt{a_t}x_t-\sqrt{1-a_t}\hat v,
\]

\[
\hat\epsilon=
\sqrt{1-a_t}x_t+\sqrt{a_t}\hat v.
\]

Sampler cần chuyển model output về x0_hat và/hoặc epsilon_hat theo đúng prediction type trước khi cập nhật.

### 5.4. Kiểm tra config trước sampling

Trước khi chạy inference, xác nhận:
- Model prediction type.
- Noise schedule và alphas_cumprod.
- Timestep convention.
- Input normalization và latent scaling.
- Model EMA hay raw weights.
- Classifier-free guidance config nếu dùng.
- Clip/sample thresholding policy.

Một model dự đoán v nhưng được sampler hiểu là epsilon có thể vẫn chạy mà không báo lỗi shape, nhưng kết quả sinh sẽ sai đáng kể.

## 6. Clipping và dynamic thresholding của x0_hat

Ước lượng x0_hat đôi khi vượt miền pixel/latent hợp lý. Với ảnh đã chuẩn hóa [-1,1], một số pipeline clip x0_hat vào [-1,1]. Dynamic thresholding điều chỉnh ngưỡng theo percentile của magnitude prediction.

Clipping có thể ổn định sampling trong một số setup, nhưng thay đổi prediction. Nếu đã clip x0_hat, có implementation sẽ tính lại epsilon nhất quán:

\[
\hat\epsilon=
\frac{x_t-\sqrt{a_t}\hat x_0^{\mathrm{clipped}}}
{\sqrt{1-a_t}}.
\]

Không áp dụng clipping một cách tùy tiện:
- Với latent diffusion, latent không nhất thiết nằm trong [-1,1].
- Với data normalization khác, miền hợp lệ khác.
- Clipping mạnh có thể làm mất chi tiết hoặc giảm diversity.

Hãy theo model/scheduler config đã dùng khi train và báo rõ thresholding policy.

## 7. PyTorch: tạo timestep subset

Ví dụ dưới đây tạo dãy timestep giảm dần với uniform spacing. Dãy trả về giữ chỉ số gốc trong training schedule.

~~~python
import numpy as np

def make_uniform_timesteps(num_train_steps, num_inference_steps):
    if not 2 <= num_inference_steps <= num_train_steps:
        raise ValueError("inference steps must be between 2 and train steps")

    values = np.linspace(
        num_train_steps - 1,
        0,
        num=num_inference_steps,
    )
    timesteps = np.rint(values).astype(np.int64)

    # Loại trùng nếu rounding tạo ra duplicate.
    timesteps = np.unique(timesteps)[::-1]

    if timesteps[0] != num_train_steps - 1 or timesteps[-1] != 0:
        raise RuntimeError("timestep endpoints are not preserved")

    return timesteps.tolist()

print(make_uniform_timesteps(1000, 5))
# Ví dụ: [999, 749, 500, 250, 0]
~~~

Với số bước ít hơn, các khoảng nhảy lớn hơn. Dãy timestep phải được truyền cho scheduler theo thứ tự giảm dần; không đảo thứ tự khi sampling.

### 7.1. Tạo dãy quadratic minh họa

~~~python
def make_quadratic_timesteps(num_train_steps, num_inference_steps):
    if not 2 <= num_inference_steps <= num_train_steps:
        raise ValueError("invalid inference step count")

    u = np.linspace(0.0, 1.0, num_inference_steps)
    values = (num_train_steps - 1) * (1.0 - u) ** 2
    timesteps = np.rint(values).astype(np.int64)
    timesteps = np.unique(timesteps)[::-1]

    if timesteps[0] != num_train_steps - 1 or timesteps[-1] != 0:
        raise RuntimeError("timestep endpoints are not preserved")

    return timesteps.tolist()
~~~

Quadratic spacing là ví dụ để thấy timestep có thể không cách đều. Nó không phải lựa chọn tối ưu mặc định cho mọi model; cần benchmark trên checkpoint và domain cụ thể.

## 8. PyTorch: DDIM sampler với epsilon prediction

Đoạn code sau minh họa sampler DDIM cho model dự đoán epsilon. Giả định:
- alphas_cumprod là tensor 1D theo training timestep, nằm trên cùng device hoặc được chuyển sang device.
- timesteps là list chỉ số gốc theo thứ tự giảm dần.
- Model nhận xt và batch timestep, trả epsilon prediction cùng shape.
- Input/output nằm trong cùng không gian (pixel hoặc latent) mà model được huấn luyện.

~~~python
import torch

@torch.no_grad()
def ddim_sample(
    model,
    shape,
    alphas_cumprod,
    timesteps,
    eta=0.0,
    device="cuda",
):
    if not 0.0 <= eta <= 1.0:
        raise ValueError("eta must be between 0 and 1 for this sampler")
    if len(timesteps) == 0:
        raise ValueError("timesteps must not be empty")

    if any(timesteps[i] <= timesteps[i + 1]
           for i in range(len(timesteps) - 1)):
        raise ValueError("timesteps must be strictly descending")
    if any(t < 0 or t >= len(alphas_cumprod) for t in timesteps):
        raise ValueError("timestep index is outside the training schedule")

    x = torch.randn(shape, device=device)

    def alpha_broadcast(index):
        if index < 0:
            value = torch.ones((), device=device, dtype=x.dtype)
        else:
            value = alphas_cumprod[index].to(device=device, dtype=x.dtype)

        while value.ndim < x.ndim:
            value = value.unsqueeze(-1)
        return value

    model.eval()

    for i, t in enumerate(timesteps):
        prev_t = timesteps[i + 1] if i + 1 < len(timesteps) else -1

        a_t = alpha_broadcast(int(t))
        a_prev = alpha_broadcast(int(prev_t))

        t_batch = torch.full(
            (shape[0],),
            int(t),
            device=device,
            dtype=torch.long,
        )

        eps_pred = model(x, t_batch)

        x0_pred = (
            x - torch.sqrt(1.0 - a_t) * eps_pred
        ) / torch.sqrt(a_t)

        sigma = (
            eta
            * torch.sqrt((1.0 - a_prev) / (1.0 - a_t))
            * torch.sqrt(1.0 - a_t / a_prev)
        )

        direction_scale = torch.sqrt(
            torch.clamp(1.0 - a_prev - sigma.square(), min=0.0)
        )

        if prev_t >= 0 and eta > 0.0:
            noise = torch.randn_like(x)
        else:
            noise = torch.zeros_like(x)

        x = (
            torch.sqrt(a_prev) * x0_pred
            + direction_scale * eps_pred
            + sigma * noise
        )

    return x
~~~

Đây là sampler minh họa cho epsilon prediction và quy ước alpha cumulative phổ biến. Scheduler production có thể cần xử lý thêm timestep offset, clipping, dynamic thresholding, variance convention, dtype và model-specific scaling. Không thay thế scheduler đã được kiểm chứng nếu checkpoint phụ thuộc convention riêng.

### 8.1. Kiểm tra điều kiện số học

Trong DDIM update, các biểu thức dưới căn phải không âm về mặt lý thuyết. Sai số floating point có thể tạo giá trị âm rất nhỏ, do đó code clamp phần direction variance về tối thiểu 0.

Ngoài ra, cần xác nhận:
- 0 < a_t <= a_s <= 1 với cặp t đến s.
- Timesteps giảm nghiêm ngặt.
- alphas_cumprod đúng schedule và index.
- eps_pred cùng shape với x.
- shape[0] là batch size.
- Dtype và device của scalar coefficients tương thích với latent/image tensor.

Nếu eta quá lớn hoặc schedule/index sai, phần dưới căn có thể không hợp lệ về mặt lý thuyết; clamp không thể sửa một cấu hình sai.

## 9. So sánh DDPM và DDIM

| Thuộc tính | DDPM ancestral sampling | DDIM sampling |
|---|---|---|
| Quỹ đạo | Thường đi từng timestep liên tiếp | Có thể nhảy qua timestep |
| Số lần gọi denoiser | Thường gần T | Có thể chọn K nhỏ hơn nhiều |
| Stochasticity | Thêm noise ở reverse transitions | Điều khiển bằng eta |
| Deterministic mode | Không phải mặc định của ancestral chain | eta=0 |
| Tốc độ | Chậm khi T lớn | Có thể nhanh hơn nhờ ít network evaluations |
| Chất lượng | Baseline ancestral đầy đủ bước | Phụ thuộc step count, spacing, eta |
| Dùng lại model | Có | Thường có nếu prediction/schedule tương thích |

DDIM không nhất thiết tốt hơn DDPM về chất lượng ở cùng số bước. Ưu điểm chính là linh hoạt trong sampling trajectory và khả năng dùng ít bước hơn.

## 10. Đánh đổi số bước với chất lượng

Số bước inference K ảnh hưởng trực tiếp đến số lần gọi denoiser:

\[
\mathrm{NFE}=K,
\]

trong đó NFE là number of function evaluations; với classifier-free guidance, một timestep có thể cần một hoặc hai nhánh model evaluation tùy implementation.

### 10.1. Ít bước hơn

Lợi ích:
- Giảm số lần gọi U-Net/backbone.
- Giảm latency và chi phí inference.
- Tăng throughput khi bottleneck là denoiser compute.
- Phù hợp ứng dụng tương tác hoặc ngân sách compute hạn chế.

Rủi ro:
- Bỏ qua quá nhiều biến đổi trong reverse trajectory.
- Artifact hoặc cấu trúc không ổn định.
- Giảm fidelity và chi tiết nhỏ.
- Điều kiện được tuân thủ kém hơn.
- Một số class/domain suy giảm mạnh hơn trung bình.

### 10.2. Nhiều bước hơn

Lợi ích có thể có:
- Update nhỏ hơn, gần với trajectory sampling chi tiết.
- Cải thiện fidelity hoặc consistency trong một số model.
- Có thêm cơ hội hiệu chỉnh noise qua nhiều lần denoising.

Chi phí:
- Nhiều network evaluations.
- Latency tăng.
- Throughput giảm khi batch/compute cố định.
- Năng lượng và chi phí phục vụ tăng.

Tăng số bước không bảo đảm chất lượng tăng đơn điệu. Nếu schedule, eta hoặc model prediction không tương thích, thêm bước có thể không cải thiện và đôi khi làm kết quả kém hơn.

### 10.3. Đường cong speed-quality

Nên benchmark nhiều mức, ví dụ:

| Inference steps | NFE tương đối | Mục đích so sánh |
|---:|---:|---|
| 10 | 1x baseline | Rất nhanh, kiểm tra giới hạn chất lượng |
| 20 | 2x | Chế độ latency thấp |
| 50 | 5x | Điểm cân bằng có thể hữu ích |
| 100 | 10x | Chất lượng cao hơn với chi phí tăng |
| 250 | 25x | Mốc sampling dày |
| 1000 | 100x | Mốc tham chiếu nếu model train với 1000 steps |

Bảng chỉ thể hiện tỷ lệ số lần gọi so với 10 steps, không phải speedup wall-clock tuyệt đối hoặc dự báo chất lượng. Chất lượng cần đo thực nghiệm cho từng checkpoint.

## 11. Sampling speed không chỉ phụ thuộc số bước

### 11.1. Latency và throughput

- **Latency:** thời gian hoàn thành một yêu cầu hoặc một batch.
- **Throughput:** số mẫu xử lý mỗi giây.
- **NFE:** số lần gọi denoiser cho mỗi mẫu/trajectory.
- **Peak memory:** bộ nhớ tối đa trong sampling.
- **Cost per sample:** chi phí compute hoặc năng lượng cho một mẫu.

Khi benchmark, cần cố định batch size, resolution, precision, hardware, warm-up và số lần lặp. Báo cả latency batch và latency trên mỗi ảnh nếu cần.

### 11.2. Batch size

Tăng batch size có thể tăng throughput nhờ tận dụng GPU, nhưng có thể làm latency cho một batch tăng và tiêu thụ nhiều memory hơn. Không nên so throughput của model A ở batch 1 với model B ở batch 16 rồi kết luận sampler nào nhanh hơn.

### 11.3. Resolution và latent diffusion

Với pixel-space diffusion, denoiser xử lý tensor có kích thước theo độ phân giải ảnh. Khi tăng chiều cao/rộng, compute và memory thường tăng đáng kể.

Latent diffusion chạy denoising trên latent có spatial resolution nhỏ hơn, sau đó dùng decoder/VAE để chuyển latent thành ảnh. Điều này có thể giảm cost mỗi denoising step, nhưng benchmark end-to-end cần tính thêm encode/decode nếu pipeline có bước đó.

### 11.4. Precision và kernel optimization

Mixed precision, fused kernels, attention optimization và memory-efficient operations có thể giảm thời gian mỗi step. Nhưng chúng là tối ưu implementation/model execution, khác với giảm số sampling steps.

Khi so sampler, nên tách:
- Speedup do giảm NFE.
- Speedup do kernel/precision.
- Speedup do architecture/backbone.
- Overhead của scheduler, guidance và decoder.

## 12. Classifier-free guidance và ảnh hưởng đến sampling

Với conditional generation, classifier-free guidance (CFG) kết hợp dự đoán có condition và không condition:

\[
\hat\epsilon_{\mathrm{cfg}}
=
\hat\epsilon_{\mathrm{uncond}}
+
w(
\hat\epsilon_{\mathrm{cond}}
-
\hat\epsilon_{\mathrm{uncond}}
),
\]

với w là guidance scale theo convention phổ biến.

Guidance mạnh có thể cải thiện condition adherence hoặc độ rõ class, nhưng cũng có thể:
- Giảm diversity.
- Làm màu/độ tương phản quá mức.
- Tạo artifact.
- Làm lệch fidelity.
- Tăng compute nếu phải chạy hai nhánh riêng.

Một số implementation ghép conditional/unconditional thành batch để dùng một forward call ở cấp API, nhưng compute vẫn tương ứng xử lý hai nhánh mẫu. Khi báo NFE và latency, phải nói rõ cách tính.

Khi benchmark DDPM/DDIM, giữ guidance scale và conditioning protocol cố định; nếu thay cả step count lẫn guidance, không thể quy kết thay đổi quality cho sampler.

## 13. Cách chọn cấu hình sampling

Không có một cấu hình tối ưu cho mọi ứng dụng. Có thể bắt đầu theo quy trình:

1. Dùng sampler và schedule tham chiếu của checkpoint.
2. Chạy baseline với số bước đầy đủ hoặc cấu hình gốc.
3. Giảm dần số bước inference.
4. So uniform và một vài non-uniform timestep schedules.
5. Thử eta=0 và một số giá trị stochastic phù hợp.
6. Giữ guidance, resolution và seed policy cố định khi so sánh.
7. Đánh giá fidelity, diversity, coverage và condition fidelity.
8. Đo latency/throughput trên phần cứng triển khai.
9. Chọn cấu hình đáp ứng quality threshold và latency budget.
10. Kiểm tra lại trên nhiều seed và domain quan trọng.

### 13.1. Ví dụ ma trận thí nghiệm

| Run | Sampler | Steps | Eta | Guidance | Ghi chú |
|---|---|---:|---:|---:|---|
| A | DDPM | 1000 | Theo posterior | 7.5 | Mốc tham chiếu |
| B | DDIM | 100 | 0.0 | 7.5 | Deterministic, nhiều bước |
| C | DDIM | 50 | 0.0 | 7.5 | Giảm NFE |
| D | DDIM | 20 | 0.0 | 7.5 | Latency thấp |
| E | DDIM | 20 | 0.5 | 7.5 | Thêm stochasticity |
| F | DDIM | 50 | 0.0 | 5.0 | Thử guidance khác riêng biệt |

Các giá trị trong bảng là ví dụ bố trí thí nghiệm, không phải khuyến nghị mặc định. Cần xác định DDPM variance convention và checkpoint support trước khi dùng.

## 14. Đánh giá chất lượng và độ đa dạng

Không chỉ nhìn ảnh mẫu hoặc training loss. Đánh giá cần phù hợp domain và task.

### 14.1. Fidelity metrics

Với ảnh tự nhiên, có thể dùng:
- FID.
- KID.
- Precision/recall cho generative models.
- Perceptual metrics hoặc domain-specific feature distances.

Với conditional generation, thêm condition accuracy hoặc task-specific adherence.

### 14.2. Diversity và coverage

Có thể dùng:
- Generative recall/coverage.
- PRDC.
- LPIPS hoặc pairwise perceptual distance.
- Per-class sample counts.
- Attribute distribution.
- Visual grids và nearest-neighbor analysis.

Pairwise distance cao không tự động là tốt vì artifact cũng làm ảnh khác nhau. Cần đọc cùng fidelity.

### 14.3. So sánh cùng latent seeds

Để hiểu tác động của sampler, có thể dùng cùng initial latent/noise seeds cho các cấu hình. Cách paired comparison giảm biến thiên do đầu vào ngẫu nhiên.

Tuy nhiên, với DDPM ancestral stochasticity và DDIM eta>0, cần cố định cả random seed/noise draws nếu muốn so trajectory. Nếu chỉ cố định initial noise nhưng random draws từng bước khác nhau, output vẫn khác.

### 14.4. Đánh giá theo condition và domain

Báo metric theo:
- Class/condition.
- Resolution.
- Domain/camera/source.
- Rare modes.
- Guidance range.
- Sampling step count.

Một sampler có thể giữ điểm trung bình nhưng làm class hiếm suy giảm mạnh. Cần kiểm tra slice thay vì chỉ báo một số tổng hợp.

## 15. Python: benchmark sampler

Ví dụ dưới đây đo thời gian trung bình của một hàm sampling đã được chuẩn bị. Cần warm-up và đồng bộ CUDA để phép đo không chỉ phản ánh thời gian enqueue kernel.

~~~python
import time
import torch

@torch.no_grad()
def benchmark_sampling(sample_fn, repeats=20, warmup=5, device="cuda"):
    for _ in range(warmup):
        _ = sample_fn()

    if device.startswith("cuda") and torch.cuda.is_available():
        torch.cuda.synchronize()

    start = time.perf_counter()

    for _ in range(repeats):
        _ = sample_fn()

    if device.startswith("cuda") and torch.cuda.is_available():
        torch.cuda.synchronize()

    elapsed = time.perf_counter() - start
    return {
        "seconds_per_run": elapsed / repeats,
        "runs_per_second": repeats / elapsed,
    }
~~~

Để so DDPM và DDIM, tạo sample_fn tương ứng với cùng:
- Batch size.
- Image/latent resolution.
- Model checkpoint.
- Precision.
- Guidance scale.
- Hardware.
- Warm-up/repeats.

Không đo riêng denoiser forward nếu mục tiêu là latency end-to-end; cần tính cả scheduler và decoder khi pipeline triển khai có các bước đó.

### 15.1. Đếm NFE

Một cách đơn giản là tăng counter mỗi lần gọi denoiser. Nếu CFG có conditional và unconditional passes, xác định NFE theo:
- Số lần gọi Python/module forward.
- Số nhánh mẫu thực sự xử lý.
- Số model evaluations quy đổi.

Nêu rõ convention để benchmark có thể so sánh.

## 16. Debugging sampler

### 16.1. Ảnh nhiễu hoặc không hội tụ

Kiểm tra:
- Timestep order có giảm dần không?
- Model nhận đúng original timestep index không?
- alphas_cumprod có đúng checkpoint không?
- Prediction type có khớp sampler không?
- Input normalization/latent scaling có đúng không?
- Initial noise có đúng shape và distribution không?
- Có nhầm alpha với alpha_bar không?

### 16.2. NaN hoặc giá trị ngoài miền

Kiểm tra:
- a_t có gần 0 quá mức không?
- Có chia cho sqrt(a_t) khi giá trị quá nhỏ không?
- Sigma variance có âm do timestep order sai không?
- Dtype half precision có gây underflow/overflow không?
- Model output có NaN/Inf không?
- Clipping/thresholding có phù hợp không?

Có thể dùng float32 cho scheduler coefficients ngay cả khi denoiser dùng mixed precision, tùy implementation.

### 16.3. Ít bước làm artifact

Thử:
- Tăng inference steps.
- Thay timestep spacing.
- Kiểm tra eta.
- Kiểm tra x0 clipping/dynamic thresholding.
- So sánh với sampler gốc.
- Kiểm tra chất lượng theo class/domain.
- Xác minh checkpoint có được huấn luyện với schedule tương thích.

Không kết luận DDIM không phù hợp chỉ từ một timestep schedule hoặc một giá trị eta.

## 17. Những phương pháp tăng tốc liên quan

DDIM là sampler có thể giảm số bước mà không nhất thiết huấn luyện lại denoiser. Một số hướng tăng tốc khác thay đổi numerical solver hoặc mô hình:

- Higher-order ODE/SDE solvers: dùng thông tin bậc cao để giảm số function evaluations trong một số setup.
- DPM-Solver family: thiết kế solver cho diffusion ODE để sampling với ít evaluations hơn.
- Progressive distillation: huấn luyện student bắt chước nhiều bước teacher bằng ít bước hơn.
- Consistency models: học ánh xạ nhất quán giữa các điểm trên trajectory để sampling ít bước hơn.
- Latent diffusion: giảm chi phí mỗi denoising step bằng cách chạy trong latent space.

Các phương pháp này không đồng nghĩa với DDIM. Khi so sánh, phải phân biệt:
- Sampler thay đổi nhưng giữ model weights.
- Solver thay đổi numerical integration.
- Model được distill/retrain.
- Representation space thay đổi từ pixel sang latent.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Nhầm số timestep train với số bước inference | Không hiểu đúng NFE | Ghi riêng T và K. |
| Đánh số lại timestep sau khi subsample | Timestep embedding sai | Truyền original training indices. |
| Nhầm alpha với alpha_bar | Công thức update sai | Dùng đúng cumulative product alpha_bar_t. |
| Dùng v prediction như epsilon | Output bị diễn giải sai | Chuyển prediction theo config. |
| Dùng DDIM eta=0 nhưng đổi initial noise | Tưởng sampler không deterministic | Cố định initial latent và condition. |
| Cho rằng DDIM luôn tốt hơn DDPM | Bỏ qua step count/schedule | Benchmark trên cùng checkpoint. |
| Giảm bước mà không đo quality | Có thể tạo artifact/mode loss | Đo fidelity, diversity, coverage. |
| Dùng timestep spacing tùy ý | Bỏ qua vùng noise quan trọng | So sánh schedule có kiểm soát. |
| Clamp mọi x0 về [-1,1] | Làm hỏng latent hoặc data domain khác | Theo đúng normalization và model config. |
| So latency khác batch/resolution | Kết luận tốc độ không công bằng | Cố định workload và phần cứng. |
| Chỉ đo denoiser, bỏ decoder/guidance | Ước lượng sai end-to-end latency | Benchmark toàn pipeline. |
| Tăng CFG cùng lúc giảm steps | Không tách được nguyên nhân thay đổi | Ablation từng yếu tố. |
| Dùng test set chọn sampler/eta | Test leakage | Chọn bằng validation, khóa test. |

## 19. Bài tập tự luyện

**Bài 1 — Forward process.** Viết công thức xt theo x0, alpha_bar_t và Gaussian noise. Khi timestep tăng, signal/noise thay đổi thế nào?

**Bài 2 — Ước lượng x0.** Cho xt, alpha_bar_t=0.64 và dự đoán nhiễu epsilon_hat. Viết công thức tính x0_hat. Các hệ số căn bậc hai là bao nhiêu?

**Bài 3 — DDIM update.** Với a_t=0.25, a_s=0.64, eta=0, sigma bằng bao nhiêu? Hạng stochastic trong update còn không?

**Bài 4 — Vai trò eta.** So sánh eta=0 và eta=1. Vì sao không thể kết luận eta lớn hơn luôn tạo ảnh tốt hơn?

**Bài 5 — Timestep subset.** Model train với 1000 timesteps nhưng inference chỉ dùng 20. Vì sao không được truyền chỉ số 19,18,...,0 thay cho các original timestep indices được chọn?

**Bài 6 — Prediction type.** Model dự đoán v. Viết công thức chuyển từ xt,v sang x0_hat và epsilon_hat.

**Bài 7 — Speed benchmark.** Một cấu hình dùng 25 denoiser evaluations, cấu hình khác dùng 100. NFE giảm bao nhiêu lần? Vì sao wall-clock speedup có thể không đúng bằng 4 lần?

**Bài 8 — Thiết kế benchmark.** Bạn cần chọn sampler cho ứng dụng sinh ảnh tương tác. Hãy thiết kế bảng thử nghiệm với DDPM, DDIM ở nhiều step counts và eta; xác định metric quality/diversity, latency, hardware, seeds, guidance và cách chọn cấu hình cuối mà không dùng test để tuning.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. \(x_t=\sqrt{\bar\alpha_t}x_0+\sqrt{1-\bar\alpha_t}\epsilon\), với epsilon là Gaussian noise. Khi t tăng, signal coefficient giảm và noise coefficient tăng theo schedule.
2. x0_hat=(xt-sqrt(1-0.64)epsilon_hat)/sqrt(0.64)=(xt-0.6epsilon_hat)/0.8.
3. Eta=0 nên sigma=0; không có hạng noise mới sigma*z. Update vẫn có hạng direction theo epsilon.
4. Eta=0 deterministic với initial noise cố định; eta=1 thêm stochasticity theo công thức DDIM. Stochasticity có thể ảnh hưởng fidelity/diversity theo model và schedule, không có hướng cải thiện đơn điệu.
5. Model timestep embedding được huấn luyện trên original noise levels. Renumber làm model hiểu sai noise level tương ứng với trạng thái xt.
6. x0_hat=sqrt(a_t)*xt-sqrt(1-a_t)*v; epsilon_hat=sqrt(1-a_t)*xt+sqrt(a_t)*v.
7. NFE giảm 100/25=4 lần. Wall-clock còn phụ thuộc overhead, batch, GPU utilization, guidance, decoder và memory.
8. Cố định checkpoint, resolution, batch, guidance, preprocessing và hardware; thử DDPM reference cùng DDIM 100/50/25/10 steps, eta 0 và một giá trị stochastic; đánh giá FID/KID, precision/recall, per-condition metrics và visual grids; đo latency/throughput sau warm-up với nhiều seeds; chọn bằng validation theo latency budget và quality threshold, test chỉ đánh giá cuối.

</details>

## Ghi nhớ khi áp dụng

- Diffusion sampling bắt đầu từ nhiễu và cập nhật dần về dữ liệu sạch theo noise schedule.
- T là số timestep của training schedule; K là số lần cập nhật/sampling steps được chọn khi inference.
- DDPM ancestral sampling thường đi từng bước và thêm noise ở reverse transition.
- DDIM có thể nhảy từ timestep t đến s<t; eta=0 tạo trajectory deterministic khi initial noise/condition cố định.
- Khi subsample, giữ original timestep indices và cumulative alphas từ training schedule.
- Sampler phải biết model prediction type là epsilon, x0 hay v; chuyển đổi đúng trước update.
- Ít bước hơn giảm NFE nhưng có thể làm giảm fidelity, coverage hoặc condition adherence; cần benchmark thay vì giả định.
- Đo cả latency, throughput, memory và chất lượng; cố định batch, resolution, guidance, hardware và sampling seeds.
- Đánh giá fidelity cùng diversity/coverage; kiểm tra theo class/condition để phát hiện suy giảm ở mode hiếm.
- Chọn sampler và hyperparameters trên validation; khóa test và lưu schedule, timesteps, eta, checkpoint cùng preprocessing để tái lập.
