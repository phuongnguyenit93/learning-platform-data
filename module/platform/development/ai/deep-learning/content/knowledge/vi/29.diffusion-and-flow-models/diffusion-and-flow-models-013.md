# Huấn luyện mô hình bằng flow matching để học trường vận tốc và sinh mẫu bằng cách giải phương trình vi phân (ODE)

Trong module **AI_DEEP_LEARNING**, các mô hình sinh học cách biến một phân phối đơn giản thành phân phối dữ liệu thật. Một cách tiếp cận là mô tả quá trình này như sự chuyển động liên tục của các điểm trong không gian dữ liệu. Mỗi điểm đi theo một quỹ đạo theo thời gian liên tục, được điều khiển bởi một **trường vận tốc** (velocity field). Nếu biết trường vận tốc, ta có thể lấy mẫu ban đầu từ một phân phối dễ lấy mẫu, sau đó giải một phương trình vi phân thường (ODE) để đưa mẫu tới phân phối đích.

**Flow matching** huấn luyện mạng nơ-ron dự đoán trường vận tốc tại một vị trí và thời điểm. Thay vì phải mô phỏng toàn bộ ODE trong mỗi bước huấn luyện, ta chọn thời điểm t, lấy một điểm trên probability path đã định nghĩa và hồi quy vận tốc mục tiêu tại điểm đó. Khi sinh mẫu, ta mới tích phân ODE từ thời điểm đầu đến cuối bằng Euler, Heun, Runge–Kutta hoặc solver thích nghi.

Bài học thuộc chương **Mô hình khuếch tán** trình bày probability path, continuity equation, conditional flow matching, nội suy tuyến tính từ Gaussian prior tới dữ liệu, optimal transport coupling, time conditioning, velocity regression và ODE sampling. Các ví dụ PyTorch minh họa trường vận tốc cho dữ liệu vector/2D, training loop và sampler Euler/Heun. Phần đánh giá giải thích số lần đánh giá mạng (NFE), sai số solver, chất lượng mẫu, likelihood qua divergence và các lỗi thường gặp khi triển khai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích flow matching như bài toán học trường vận tốc phụ thuộc vị trí và thời gian.
2. Mô tả probability path và continuity equation.
3. Phân biệt trường vận tốc có điều kiện với trường vận tốc biên/marginal.
4. Viết conditional flow matching objective.
5. Suy ra target velocity cho nội suy tuyến tính giữa noise và data.
6. Giải thích vai trò của coupling giữa mẫu nguồn và mẫu đích.
7. Mô tả optimal transport interpolation và trade-off của minibatch OT.
8. Thiết kế time embedding và velocity network.
9. Huấn luyện trường vận tốc bằng PyTorch mà không tích phân ODE trong training step.
10. Sinh mẫu bằng cách giải ODE từ prior tới data distribution.
11. So sánh Euler, Heun, Runge–Kutta và adaptive solvers.
12. Giải thích NFE, solver error và ảnh hưởng của step size.
13. Phân biệt flow matching với score matching và diffusion objectives.
14. Hiểu điều kiện để tính likelihood qua divergence của trường vận tốc.
15. Đánh giá chất lượng sinh mẫu, độ đa dạng và chi phí lấy mẫu.
16. Thiết kế ablation cho probability path, coupling, solver và số bước tích phân.

## 2. Từ phân phối nguồn tới phân phối dữ liệu

Giả sử ta muốn sinh mẫu từ phân phối dữ liệu p_data(x), nhưng lấy mẫu trực tiếp từ phân phối này là điều ta đang cần mô hình học. Ta bắt đầu từ một phân phối đơn giản p_0, thường là Gaussian chuẩn:

\[
x_0\sim p_0=\mathcal{N}(0,I).
\]

Mục tiêu là xây dựng một quá trình liên tục sao cho tại thời điểm cuối:

\[
x_1\sim p_1=p_{data}.
\]

Ở đây t nằm trong [0,1]. p_t là phân phối của trạng thái x_t tại thời điểm t. p_0 là phân phối nguồn dễ lấy mẫu, còn p_1 là phân phối đích.

### 2.1. Ý tưởng vận chuyển liên tục

Có thể hình dung mỗi điểm x_t di chuyển theo một vector vận tốc v_t(x_t). Các vector tại mọi vị trí tạo thành một trường vận tốc. Trường này thay đổi theo thời gian, vì cùng một vị trí không gian ở hai thời điểm khác nhau có thể cần chuyển động theo hướng khác nhau.

Nếu trường vận tốc được xác định, quỹ đạo của một điểm thỏa:

\[
\frac{dx_t}{dt}=v_t(x_t).
\]

Đây là ODE mô tả quá trình sinh mẫu.

### 2.2. Tại sao cần học trường vận tốc?

Nếu chỉ học một phép biến đổi tĩnh, ta không mô tả được đường đi liên tục từ prior tới data. Trường vận tốc cho phép:
- Định nghĩa đường đi giữa hai phân phối.
- Điều khiển chuyển động theo thời gian.
- Dùng solver với số bước khác nhau khi sampling.
- Phân tích trade-off giữa chất lượng và chi phí tính toán.

Một trường vận tốc tốt phải tạo ra các quỹ đạo đưa phân phối ban đầu tới gần phân phối dữ liệu khi tích phân đủ chính xác.

## 3. ODE và continuity equation

Một hệ ODE theo thời gian có dạng:

\[
\frac{dx_t}{dt}=v_\theta(x_t,t),
\]

trong đó v_theta là neural network dự đoán vận tốc tại vị trí x_t và thời điểm t.

Khi các điểm trong phân phối di chuyển theo trường v, mật độ xác suất p_t(x) thay đổi theo continuity equation:

\[
\frac{\partial p_t(x)}{\partial t}
+\nabla\cdot(p_t(x)v_t(x))=0.
\]

Phương trình này diễn tả bảo toàn khối lượng xác suất: xác suất không tự sinh hoặc biến mất dọc theo quá trình vận chuyển, mà thay đổi do dòng xác suất đi vào hoặc đi ra một vùng.

### 3.1. Diễn giải divergence

Divergence của trường vận tốc tại một điểm cho biết xu hướng dòng vector tỏa ra hay hội tụ tại đó:
- Divergence dương: dòng có xu hướng tỏa ra.
- Divergence âm: dòng có xu hướng hội tụ.
- Divergence gần 0: cục bộ ít thay đổi thể tích theo trường vận tốc.

Trong flow matching, ta thường huấn luyện trực tiếp v_theta. Không cần tính divergence trong loss huấn luyện cơ bản.

### 3.2. Dòng xác suất và quỹ đạo

Mỗi sample ban đầu x_0 được ODE đưa thành một quỹ đạo x_t. Khi lấy nhiều x_0 từ p_0, tập các quỹ đạo tạo ra các phân phối p_t theo thời gian.

Một neural velocity field phải vừa mô tả chuyển động hợp lý của từng điểm, vừa tạo ra sự biến đổi phân phối phù hợp ở mức tập hợp.

## 4. Probability path

Probability path là họ phân phối p_t nối p_0 với p_1. Có nhiều cách chọn path; mỗi lựa chọn tạo ra một bài toán hồi quy vận tốc khác nhau.

Một path có thể được xây dựng từ:
- Nội suy giữa noise và data.
- Gaussian conditional distributions.
- Coupling giữa source samples và target samples.
- Optimal transport paths.
- Các noise schedules liên quan tới diffusion.

### 4.1. Path và endpoint

Cần bảo đảm:
- Khi t=0, phân phối trạng thái tương ứng prior p_0.
- Khi t=1, phân phối trạng thái tương ứng data p_1.
- Với t ở giữa, trạng thái có phân phối p_t được định nghĩa rõ.
- Vận tốc mục tiêu là đạo hàm theo thời gian của path ở cùng điều kiện.

Không phải mọi đường nội suy đều tạo ra trường vận tốc dễ học như nhau. Một số path có thể tạo vận tốc lớn, biến thiên nhanh hoặc có vùng khó gần endpoint.

### 4.2. Path không phải solver trajectory

Probability path mô tả phân phối mục tiêu tại từng t. Solver trajectory là kết quả số khi tích phân trường vận tốc đã học. Nếu model chưa học chính xác hoặc solver step quá lớn, trajectory sinh ra có thể lệch khỏi path dự kiến.

## 5. Flow matching objective

Ý tưởng cơ bản là chọn thời điểm t, lấy trạng thái x_t từ probability path, rồi huấn luyện neural network dự đoán vận tốc mục tiêu u_t:

\[
\mathcal{L}_{FM}(\theta)
=
\mathbb{E}_{t,x_t}
\left[
\|v_\theta(x_t,t)-u_t(x_t)\|_2^2
\right].
\]

Trong nhiều cách xây dựng path, vận tốc mục tiêu có thể được định nghĩa theo biến phụ như source/target endpoints. Khi đó ta dùng conditional flow matching để có một objective tính được bằng samples.

### 5.1. Regression trên vector

Vận tốc là vector cùng số chiều với trạng thái x_t. Nếu dữ liệu có D chiều, v_theta(x_t,t) cũng có D chiều.

Loss MSE tính sai số giữa vector vận tốc dự đoán và vector vận tốc mục tiêu. Có thể dùng weighted loss hoặc các norm khác, nhưng cần ghi rõ nếu thay objective cơ bản.

### 5.2. Training không cần ODE solver

Ở training, ta lấy mẫu t và tạo x_t theo path đã định nghĩa. Sau đó tính target velocity và cập nhật mạng. Không cần tích phân ODE từ 0 tới 1 cho mỗi sample.

Điều này làm flow matching khác với cách huấn luyện trực tiếp bằng cách unroll một solver qua toàn bộ thời gian. ODE solver chủ yếu được dùng ở giai đoạn sampling/inference.

## 6. Conditional flow matching

Một probability path có thể được điều kiện hóa theo cặp endpoints (x_0,x_1). Gọi:

\[
p_t(x\mid x_0,x_1)
\]

là phân phối trạng thái tại thời điểm t với cặp endpoints đã chọn, và u_t(x|x_0,x_1) là conditional velocity tương ứng.

Conditional flow matching (CFM) huấn luyện:

\[
\mathcal{L}_{CFM}(\theta)
=
\mathbb{E}_{t,x_0,x_1,x_t}
\left[
\|v_\theta(x_t,t)
-u_t(x_t\mid x_0,x_1)\|_2^2
\right].
\]

Ta lấy samples từ path có điều kiện, nên target velocity thường dễ tính hơn marginal velocity của p_t.

### 6.1. Vì sao dùng conditional target?

Marginal velocity là trường vận tốc cần điều khiển phân phối p_t, nhưng biểu thức trực tiếp có thể khó tính vì phải lấy trung bình có điều kiện trên nhiều latent endpoints.

CFM sử dụng conditional path và conditional velocity có thể tính từ endpoints. Với các giả định path/coupling phù hợp, gradient của conditional objective tương ứng với gradient của marginal flow matching objective, bỏ qua các hạng không phụ thuộc tham số. Điều này cho phép huấn luyện trường vận tốc mà không phải tính marginal velocity tường minh.

### 6.2. Conditional velocity và marginal velocity

Không nên nhầm:
- Conditional velocity: vận tốc của path khi biết cặp endpoints hoặc biến điều kiện.
- Marginal velocity: trường vận tốc mô tả chuyển động của toàn bộ phân phối p_t.

Neural network được huấn luyện từ các conditional targets nhưng mục tiêu sampling là học marginal vector field.

## 7. Nội suy tuyến tính giữa noise và data

Một ví dụ đơn giản và quan trọng là lấy:

\[
x_0\sim\mathcal{N}(0,I),
\qquad
x_1\sim p_{data}.
\]

Chọn đường nội suy:

\[
x_t=(1-t)x_0+t x_1,
\qquad t\in[0,1].
\]

Tại t=0, x_t=x_0 là noise. Tại t=1, x_t=x_1 là data. Đạo hàm theo thời gian:

\[
u_t=\frac{dx_t}{dt}=x_1-x_0.
\]

Target velocity không phụ thuộc t trong path tuyến tính có điều kiện này, nhưng trạng thái x_t phụ thuộc t.

### 7.1. Ví dụ một chiều

Giả sử x_0=-2 và x_1=4. Khi đó:

\[
x_t=(1-t)(-2)+4t=-2+6t,
\qquad
u_t=6.
\]

Điểm di chuyển đều từ -2 tới 4. Với dữ liệu nhiều chiều, phép nội suy và vận tốc được áp dụng theo từng tọa độ.

### 7.2. Diễn giải trong không gian dữ liệu

Trong image generation, x_0 có thể là tensor Gaussian noise cùng shape ảnh, x_1 là ảnh thật đã chuẩn hóa. x_t là một tensor nội suy giữa hai tensor đó; target velocity là hiệu x_1-x_0.

Với ảnh, velocity network thường là U-Net hoặc kiến trúc convolutional/Transformer phù hợp. MLP trong ví dụ sau chỉ thích hợp với vector hoặc dữ liệu đồ chơi có số chiều nhỏ.

### 7.3. Independent coupling

Trong ví dụ trên, x_0 và x_1 thường được lấy độc lập. Đây là independent coupling. Nó dễ triển khai nhưng có thể tạo các đường nội suy giao cắt hoặc đường đi dài trong không gian dữ liệu.

Một coupling khác có thể ghép noise với data theo cách tối ưu hơn, ví dụ dựa trên khoảng cách vận chuyển tối ưu.

## 8. Optimal transport coupling

Coupling pi(x_0,x_1) mô tả cách ghép mẫu từ phân phối nguồn và phân phối đích. Independent coupling ghép ngẫu nhiên, còn optimal transport (OT) coupling tìm cách ghép sao cho chi phí kỳ vọng thấp theo cost đã chọn.

Với cost bình phương khoảng cách, bài toán OT rời rạc có thể tìm assignment giữa source samples và target samples để giảm tổng squared distance.

### 8.1. Vì sao OT coupling có thể hữu ích?

Một coupling tốt có thể:
- Tạo các đường nội suy ngắn hơn.
- Giảm độ phức tạp của trường vận tốc cần học.
- Giảm các đường đi giao cắt trong một số phân phối.
- Cải thiện hiệu quả training trong một số setup.

Đây là khả năng phụ thuộc dữ liệu và cách ghép, không phải bảo đảm rằng OT luôn tạo sample quality tốt hơn.

### 8.2. Minibatch OT

Trong thực hành, có thể giải assignment giữa noise batch và data batch. Việc này chỉ tối ưu coupling trong minibatch, không nhất thiết bằng global OT coupling của toàn bộ phân phối.

Chi phí giải assignment có thể đáng kể; batch composition và random seed cũng ảnh hưởng kết quả.

### 8.3. Khi nào dùng independent coupling?

Independent coupling là baseline đơn giản, dễ tái lập và không cần solver OT. Nên bắt đầu từ baseline này, sau đó thử minibatch OT nếu có giả thuyết rõ rằng coupling đang làm đường đi khó học.

## 9. Gaussian probability paths

Một cách viết tổng quát hơn là tạo trạng thái từ data sample x_1 và Gaussian noise epsilon:

\[
x_t=\alpha_t x_1+\sigma_t\epsilon,
\qquad
\epsilon\sim\mathcal{N}(0,I).
\]

Trong đó alpha_t và sigma_t là các hàm thời gian. Đạo hàm conditional path:

\[
u_t=\dot{\alpha}_t x_1+\dot{\sigma}_t\epsilon.
\]

Nếu chọn alpha_0=0, sigma_0=1, alpha_1=1 và sigma_1=0, path đi từ Gaussian noise tới data. Nội suy tuyến tính ở mục trước tương ứng alpha_t=t, sigma_t=1-t khi epsilon chính là x_0.

### 9.1. Chọn schedule

Schedule alpha_t và sigma_t ảnh hưởng:
- Mức nhiễu tại từng thời điểm.
- Scale của target velocity.
- Độ khó của denoising/transport ở từng vùng thời gian.
- Điều kiện số gần endpoint.

Schedule cần được thiết kế sao cho endpoint đúng và target velocity hữu hạn/ổn định theo setup.

### 9.2. Endpoint behavior

Nếu sigma_t giảm về 0 quá nhanh, derivative sigma_dot có thể lớn gần endpoint. Nếu alpha_t hoặc sigma_t có đạo hàm không ổn định, target velocity có thể khó hồi quy. Hãy kiểm tra đồ thị schedule và phân phối norm của target velocity theo t.

## 10. Time conditioning và velocity network

Trường vận tốc phụ thuộc cả vị trí x và thời gian t. Nếu network chỉ nhận x, nó không biết trạng thái đó thuộc giai đoạn nào của quá trình vận chuyển.

Một kiến trúc thường dùng:
- Time embedding biến scalar t thành vector đặc trưng.
- Encoder/MLP/UNet xử lý trạng thái x.
- Kết hợp time embedding vào hidden features.
- Output head dự đoán vector vận tốc cùng shape với x.

### 10.1. Sinusoidal time embedding

Có thể mã hóa thời gian bằng các hàm sin/cos ở nhiều tần số:

\[
e(t)=
[\sin(\omega_1t),\ldots,\sin(\omega_kt),
\cos(\omega_1t),\ldots,\cos(\omega_kt)].
\]

Embedding cho phép network biểu diễn sự phụ thuộc thời gian ở nhiều scale.

### 10.2. FiLM và adaptive normalization

Với CNN/UNet, time embedding có thể điều khiển hidden features qua scale/shift (FiLM) hoặc adaptive normalization. Cách này giúp time information ảnh hưởng nhiều tầng, không chỉ ghép một lần ở input.

### 10.3. Kiến trúc theo modality

- Vector/tabular nhỏ: MLP.
- Ảnh: U-Net, residual CNN hoặc Transformer với positional/time conditioning.
- Audio spectrogram: U-Net/Conformer hoặc kiến trúc theo time-frequency.
- Chuỗi thời gian: temporal convolution hoặc Transformer.
- Graph: message-passing network có time conditioning.

Kiến trúc phải nhận và trả trạng thái đúng shape, đồng thời giữ cấu trúc không gian/thời gian của dữ liệu.

## 11. Quy trình huấn luyện flow matching

Với linear interpolation và independent coupling, một training step gồm:

1. Lấy batch dữ liệu thật x_1.
2. Lấy x_0 từ Gaussian prior cùng shape.
3. Lấy t ngẫu nhiên trong [0,1] cho từng sample.
4. Tạo x_t=(1-t)x_0+t x_1.
5. Tạo target velocity u_t=x_1-x_0.
6. Dự đoán v_theta(x_t,t).
7. Tối ưu MSE giữa predicted và target velocity.

### 11.1. Tại sao lấy t ngẫu nhiên?

Lấy t ngẫu nhiên giúp model học trường vận tốc trên toàn khoảng thời gian thay vì chỉ một vài mốc. Có thể lấy t theo phân phối không đều nếu muốn tập trung vào vùng khó, nhưng khi đó cần hiểu weighting của objective và đảm bảo không bỏ sót vùng quan trọng.

### 11.2. Uniform time sampling

Một baseline là:

\[
t\sim\mathcal{U}(0,1).
\]

Nếu sampling t không đều, có thể cần importance weighting để objective vẫn phản ánh integral theo thời gian mong muốn.

### 11.3. Loss weighting

Có thể thêm weight w(t):

\[
\mathcal{L}
=
\mathbb{E}[w(t)\|v_\theta-u_t\|^2].
\]

Weighting thay đổi mức ưu tiên các vùng thời gian. Cần chọn dựa trên path và validation, không dùng để che giấu target velocity quá lớn ở một endpoint.

## 12. PyTorch: time embedding và velocity MLP

Ví dụ sau dành cho dữ liệu vector có input dimension nhỏ, chẳng hạn toy 2D distributions. Network nhận x_t và t, trả velocity cùng dimension với x.

```python
import math
import torch
import torch.nn as nn
import torch.nn.functional as F

class SinusoidalTimeEmbedding(nn.Module):
    def __init__(self, dim=64):
        super().__init__()
        if dim % 2 != 0:
            raise ValueError("time embedding dim phải là số chẵn")
        self.dim = dim

    def forward(self, t):
        half = self.dim // 2
        frequencies = torch.exp(
            torch.linspace(
                0.0,
                math.log(1000.0),
                half,
                device=t.device,
            )
        )
        angles = 2.0 * math.pi * t * frequencies.unsqueeze(0)
        return torch.cat(
            [torch.sin(angles), torch.cos(angles)],
            dim=-1,
        )


class VelocityMLP(nn.Module):
    def __init__(self, data_dim, time_dim=64, hidden_dim=256):
        super().__init__()
        self.time_embedding = SinusoidalTimeEmbedding(time_dim)
        self.network = nn.Sequential(
            nn.Linear(data_dim + time_dim, hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, data_dim),
        )

    def forward(self, x, t):
        if t.ndim == 1:
            t = t.unsqueeze(1)
        time_features = self.time_embedding(t)
        inputs = torch.cat([x, time_features], dim=1)
        return self.network(inputs)
```

Time embedding ở đây dùng t có shape (B,1). Mỗi sample có thể có một thời điểm khác nhau. Với image model, time embedding thường được đưa vào nhiều tầng của U-Net thay vì chỉ concatenate với vector đã flatten.

## 13. PyTorch: conditional flow matching training step

Ví dụ dùng independent coupling và linear interpolation. Batch x1 là data samples, x0 là Gaussian samples cùng shape.

```python
def flow_matching_loss(model, x1):
    batch_size = x1.shape[0]
    x0 = torch.randn_like(x1)

    t = torch.rand(
        batch_size,
        1,
        device=x1.device,
        dtype=x1.dtype,
    )

    t_broadcast = t
    while t_broadcast.ndim < x1.ndim:
        t_broadcast = t_broadcast.unsqueeze(-1)

    x_t = (1.0 - t_broadcast) * x0 + t_broadcast * x1
    target_velocity = x1 - x0

    predicted_velocity = model(x_t, t)
    loss = F.mse_loss(predicted_velocity, target_velocity)

    return loss, {
        "x_t": x_t.detach(),
        "target_velocity": target_velocity.detach(),
        "predicted_velocity": predicted_velocity.detach(),
    }
```

Hàm này giả định model hỗ trợ cùng shape với x1. MLP ở mục trước dùng vector 2D/flat; với ảnh tensor (B,C,H,W), phải thay bằng velocity network phù hợp và đảm bảo broadcast thời gian đúng.

### 13.1. Training loop

```python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
data_dim = 2

model = VelocityMLP(data_dim=data_dim).to(device)
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-3,
    weight_decay=1e-5,
)

for epoch in range(num_epochs):
    model.train()
    running_loss = 0.0

    for x1 in train_loader:
        # Với toy dataset, loader có thể trả tensor trực tiếp.
        if isinstance(x1, (tuple, list)):
            x1 = x1[0]
        x1 = x1.to(device).float()

        loss, parts = flow_matching_loss(model, x1)

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

        running_loss += loss.item()

    mean_loss = running_loss / max(len(train_loader), 1)
    print(f"epoch={epoch} loss={mean_loss:.6f}")
```

Đây là loop minh họa. Cần định nghĩa num_epochs, train_loader và data preprocessing trước khi chạy. Validation phải dùng data split độc lập; lưu checkpoint tốt nhất theo metric đã chọn. Không chọn checkpoint bằng test samples.

## 14. ODE sampling: từ Gaussian noise tới mẫu dữ liệu

Sau khi huấn luyện, lấy:

\[
x(0)\sim\mathcal{N}(0,I)
\]

và giải:

\[
\frac{dx(t)}{dt}=v_\theta(x(t),t),
\qquad t:0\rightarrow1.
\]

Nghiệm x(1) là mẫu sinh ra. Trong thực tế, ta không có nghiệm giải tích nên dùng numerical ODE solver.

### 14.1. Euler method

Với step size h:

\[
x_{k+1}=x_k+h\,v_\theta(x_k,t_k).
\]

Euler chỉ đánh giá velocity một lần mỗi step, dễ triển khai nhưng có sai số rời rạc. Giảm h thường cải thiện độ chính xác nhưng tăng số lần gọi model.

### 14.2. Heun method

Heun là phương pháp predictor-corrector bậc hai:
1. Dự đoán bước kế tiếp bằng Euler.
2. Tính velocity ở điểm dự đoán.
3. Lấy trung bình hai velocity để cập nhật.

\[
k_1=v_\theta(x_k,t_k),
\]

\[
\tilde x_{k+1}=x_k+h k_1,
\qquad
k_2=v_\theta(\tilde x_{k+1},t_{k+1}),
\]

\[
x_{k+1}=x_k+\frac{h}{2}(k_1+k_2).
\]

Heun thường chính xác hơn Euler ở cùng step size với trường đủ trơn, nhưng dùng hai function evaluations mỗi step.

### 14.3. Runge–Kutta bậc bốn

RK4 dùng bốn evaluations tại các điểm trung gian để đạt bậc hội tụ cao hơn trong điều kiện trơn. Chi phí mỗi step cao hơn, nhưng có thể cần ít steps hơn để đạt sai số tương đương.

## 15. PyTorch: Euler sampler

```python
@torch.no_grad()
def sample_euler(model, num_samples, data_dim, steps, device):
    model.eval()
    x = torch.randn(num_samples, data_dim, device=device)
    dt = 1.0 / steps

    for step in range(steps):
        t_value = step * dt
        t = torch.full(
            (num_samples, 1),
            t_value,
            device=device,
            dtype=x.dtype,
        )
        velocity = model(x, t)
        x = x + dt * velocity

    return x
```

Sampler khởi tạo từ cùng prior mà model đã dùng khi training. Nếu training dùng prior khác hoặc dữ liệu đã được scale theo cách riêng, sampling phải khớp cấu hình đó.

### 15.1. PyTorch: Heun sampler

```python
@torch.no_grad()
def sample_heun(model, num_samples, data_dim, steps, device):
    model.eval()
    x = torch.randn(num_samples, data_dim, device=device)
    dt = 1.0 / steps

    for step in range(steps):
        t0 = step * dt
        t1 = (step + 1) * dt

        time0 = torch.full(
            (num_samples, 1), t0,
            device=device, dtype=x.dtype,
        )
        time1 = torch.full(
            (num_samples, 1), t1,
            device=device, dtype=x.dtype,
        )

        v0 = model(x, time0)
        x_predict = x + dt * v0
        v1 = model(x_predict, time1)

        x = x + 0.5 * dt * (v0 + v1)

    return x
```

Heun dùng hai evaluations cho mỗi step. Với steps=N, NFE xấp xỉ 2N. So sánh solver phải dùng cùng định nghĩa NFE hoặc báo rõ số steps và số evaluations.

## 16. Solver, step size và numerical error

ODE solver chỉ xấp xỉ nghiệm liên tục. Sai số phụ thuộc:
- Step size.
- Bậc solver.
- Độ trơn và độ lớn của trường vận tốc.
- Độ cong của quỹ đạo.
- Numerical precision.
- Độ chính xác của velocity network.

### 16.1. Fixed-step solvers

Fixed-step solver dùng lịch thời gian đã định trước. Ví dụ Euler/Heun với N bước đều nhau. Ưu điểm là dễ tái lập và kiểm soát NFE. Nhược điểm là có thể dùng quá nhiều bước ở vùng dễ hoặc quá ít ở vùng khó.

### 16.2. Adaptive solvers

Adaptive solver điều chỉnh step size theo estimated local error. Nó có thể dùng ít evaluations ở vùng dễ và nhiều hơn ở vùng biến thiên nhanh.

Kết quả phụ thuộc tolerance, solver implementation và error norm. Cần báo relative tolerance, absolute tolerance, số evaluations và thời gian chạy.

### 16.3. Solver error và model error

Hai nguồn sai số khác nhau:
- Model error: v_theta không khớp trường vận tốc mục tiêu.
- Solver error: numerical integration không khớp nghiệm của ODE với trường v_theta đã học.

Tăng số steps có thể giảm solver error nhưng không sửa được model error. Nếu mẫu xấu do network học sai, solver chính xác hơn vẫn có thể cho kết quả xấu.

### 16.4. Endpoint handling

Solver cần bao phủ đúng khoảng [0,1]. Sai lệch endpoint hoặc bỏ qua bước cuối có thể làm output chưa tới phân phối đích. Với adaptive solver, kiểm tra trạng thái trả về tại t=1 và các event/step clipping.

## 17. NFE và chi phí sinh mẫu

NFE (number of function evaluations) là số lần gọi velocity network trong quá trình giải ODE. Đây là thước đo gần với chi phí inference của neural field.

| Solver | Evaluations mỗi step | NFE với N steps |
|---|---:|---:|
| Euler | 1 | N |
| Heun | 2 | 2N |
| RK4 | 4 | 4N |
| Adaptive solver | Thay đổi | Báo số thực tế |

NFE không phải latency tuyệt đối. Thời gian còn phụ thuộc batch size, model architecture, hardware, memory transfer và kernel efficiency.

### 17.1. Chất lượng theo NFE

Một benchmark nên đo quality ở nhiều mức NFE, ví dụ low/medium/high budget. Nếu quality gần bão hòa ở NFE thấp, sampler đó hiệu quả hơn cho triển khai cần latency thấp.

### 17.2. NFE và batch size

Batch lớn tăng throughput trên GPU trong một số trường hợp nhưng tăng memory. NFE thường được tính theo số lần network evaluation cho một batch; khi báo latency per sample, cần ghi batch size và throughput riêng.

### 17.3. Solver không thay thế model distillation

Giảm steps bằng solver có thể làm giảm numerical accuracy. Nếu cần rất ít evaluations, có thể nghiên cứu distillation hoặc consistency-style training để model học mapping hiệu quả hơn; đó là thay đổi phương pháp huấn luyện, không chỉ đổi solver.

## 18. Flow matching và diffusion models

Flow matching và diffusion models có liên hệ thông qua cách chọn probability path và phương trình mô tả sự tiến hóa của phân phối, nhưng objective huấn luyện khác nhau.

### 18.1. Score-based diffusion

Diffusion models thường định nghĩa forward noising process và học score hoặc noise prediction. Sampling dùng reverse-time SDE hoặc probability flow ODE tùy formulation.

### 18.2. Flow matching

Flow matching trực tiếp học vector field/vận tốc của một probability path. Với conditional flow matching, target velocity được tính từ path có điều kiện.

### 18.3. Điểm tương đồng

Cả hai:
- Dùng thời gian liên tục hoặc rời rạc.
- Có thể dùng neural network phụ thuộc thời gian.
- Sinh mẫu bằng cách giải dynamics từ noise tới data hoặc theo chiều ngược lại.
- Có thể sử dụng ODE solver trong sampling.

### 18.4. Khác biệt cần nhớ

Score là gradient theo không gian của log-density, còn velocity là vector field điều khiển chuyển động của sample. Chúng có quan hệ trong một số diffusion formulations nhưng không đồng nhất. Không thay score target bằng velocity target nếu chưa suy ra phép biến đổi tương ứng.

## 19. Conditional generation và guidance

Flow matching có thể điều kiện hóa theo class label, text embedding, source image hoặc metadata:

\[
\frac{dx_t}{dt}=v_\theta(x_t,t,c),
\]

trong đó c là điều kiện.

### 19.1. Class-conditional flow

Encoder/embedding của class được đưa vào velocity network. Khi sampling, chọn class c và tích phân ODE từ prior.

### 19.2. Classifier-free guidance

Có thể huấn luyện model với một tỷ lệ condition dropout để học cả conditional và unconditional velocity. Một dạng guidance:

\[
v_{guided}
=
v_{uncond}
+s(v_{cond}-v_{uncond}),
\]

trong đó s điều khiển cường độ điều kiện. Scale lớn có thể làm output bám condition mạnh hơn nhưng giảm diversity hoặc gây artifacts. Cần tune theo validation.

### 19.3. Conditional path

Với image-to-image generation, source image có thể làm điều kiện c. Model cần học thay đổi thuộc tính đích trong khi giữ nội dung cần thiết. Điều kiện đầu vào không tự bảo đảm preservation; cần objective và metrics phù hợp.

## 20. Likelihood và divergence

Nếu ODE flow xác định một phép biến đổi khả nghịch đủ điều kiện, có thể tính log-density bằng instantaneous change of variables:

\[
\frac{d}{dt}\log p_t(x_t)
=
-\nabla\cdot v_\theta(x_t,t).
\]

Từ prior tới data:

\[
\log p_1(x_1)
=
\log p_0(x_0)
-\int_0^1
\nabla\cdot v_\theta(x_t,t)\,dt.
\]

Công thức yêu cầu tích phân divergence dọc trajectory và biết log-density của prior.

### 20.1. Trace của Jacobian

Divergence là trace của Jacobian theo x:

\[
\nabla\cdot v(x,t)
=
\operatorname{tr}
\left(
\frac{\partial v(x,t)}{\partial x}
\right).
\]

Trong chiều dữ liệu cao, tính trace chính xác có thể tốn kém. Có thể dùng stochastic trace estimators như Hutchinson estimator, nhưng sẽ thêm variance và chi phí.

### 20.2. Flow matching loss không tự động là likelihood

MSE velocity regression huấn luyện trường vận tốc. Nó không trực tiếp trả về log-likelihood. Muốn báo likelihood, phải giải ODE, tính divergence/trace và xử lý numerical integration đúng cách.

### 20.3. Likelihood không đồng nghĩa perceptual quality

Một model có likelihood tốt không nhất thiết tạo samples đẹp nhất theo perceptual metrics. Cần chọn metric theo mục tiêu và báo riêng likelihood với sample quality.

## 21. Đánh giá chất lượng mẫu

Flow matching model có thể đánh giá ở nhiều mức:

### 21.1. Sample quality

Với ảnh, có thể dùng FID/KID, precision/recall for generative models và human review. Cần giữ cố định feature extractor, preprocessing, resolution và sample count.

### 21.2. Diversity và mode coverage

Đo mức độ bao phủ các mode của data distribution. Model có thể sinh ảnh đẹp nhưng thiếu nhiều nhóm mẫu. Precision/recall hoặc phân tích feature-space coverage giúp tách fidelity và diversity.

### 21.3. Conditional fidelity

Với conditional generation, đánh giá output có tuân theo condition hay không:
- Class accuracy.
- Text-image alignment.
- Source-content preservation.
- Task-specific consistency.
- Human evaluation theo rubric.

### 21.4. Efficiency

Báo:
- NFE.
- Wall-clock latency.
- Samples/second.
- Peak memory.
- Solver type và tolerance.
- Batch size/hardware.

### 21.5. Robustness

Kiểm tra điều kiện ngoài phân phối, noise, domain shift và điều kiện hiếm. Đánh giá riêng các subgroup quan trọng thay vì chỉ báo metric trung bình.

## 22. Thiết kế benchmark flow matching

Một benchmark nên tách chất lượng model và chất lượng numerical solver.

### 22.1. Giữ cố định khi so path

- Dataset và preprocessing.
- Velocity architecture và parameter count.
- Optimizer, schedule và training steps.
- Time sampling distribution.
- Prior distribution.
- Batch size và seed.
- Evaluation protocol.

Chỉ thay probability path hoặc coupling nếu mục tiêu là đo tác động của chúng.

### 22.2. Giữ cố định khi so solver

Dùng cùng checkpoint, prior samples và condition. So sánh Euler, Heun, RK4 hoặc adaptive solver ở các mức NFE/tolerance. Cố định seed noise để giảm biến thiên khi so sample-level.

### 22.3. Metric cần báo

| Nhóm | Metric | Mục đích |
|---|---|---|
| Training | Velocity MSE | Độ khớp target velocity |
| Generation | FID/KID hoặc task metric | Sample distribution quality |
| Diversity | Precision/recall, coverage | Mode coverage |
| Conditional | Condition accuracy/alignment | Mức tuân thủ condition |
| Solver | NFE, tolerance, trajectory error trên toy task | Chi phí và sai số tích phân |
| Runtime | Latency, samples/sec, peak memory | Hiệu quả triển khai |
| Likelihood | NLL/bits per dimension nếu tính đúng | Density modeling |

### 22.4. Toy ODE validation

Trước khi chạy ảnh lớn, dùng một trường vận tốc có nghiệm đã biết hoặc một toy distribution hai chiều để kiểm tra:
- Chiều tích phân.
- Endpoint.
- Positive/negative time direction.
- Solver convergence theo step size.
- NFE counting.
- Sample distribution.

Toy test giúp phát hiện lỗi solver hoặc time conditioning trước khi tốn compute lớn.

## 23. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Samples không rời prior | ODE direction hoặc time schedule sai | Kiểm tra tích phân từ 0 tới 1 |
| Samples lệch scale dữ liệu | Preprocessing/prior mismatch | So phân phối x0 và x1 |
| Training loss giảm nhưng samples xấu | Model error, path khó hoặc solver error | Kiểm tra trajectory và tăng solver accuracy |
| Euler cần quá nhiều bước | Trường vận tốc cong/biến thiên nhanh | So Heun/RK4 và error theo NFE |
| Heun không cải thiện | Model field noisy hoặc code predictor sai | Kiểm tra v0/v1 và step time |
| Loss có NaN/Inf | Target velocity lớn hoặc dữ liệu không finite | Log velocity norms theo t |
| Output shape sai | Network không bảo toàn shape input | Unit test forward với batch nhỏ |
| Model không học thời gian | Time embedding thiếu hoặc bị broadcast sai | So prediction tại cùng x với các t khác nhau |
| Endpoint artifacts | Schedule/solver không xử lý đúng t=1 | Kiểm tra endpoint và target path |
| OT batch cho kết quả dao động | Assignment phụ thuộc minibatch | So nhiều seeds và independent coupling |
| Conditional output bỏ qua condition | Condition injection yếu hoặc dropout quá mạnh | Đo condition alignment và ablate |
| Likelihood không đáng tin | Divergence/trace estimate sai | Kiểm tra trên toy flow có nghiệm đã biết |
| NFE báo sai | Đếm step thay vì số model evaluations | Instrument forward calls |
| Quality giảm khi giảm steps | Solver discretization error tăng | Sweep NFE với cùng checkpoint/noise |

## 24. Thực hành: kiểm tra linear path và velocity target

```python
import torch

batch_size = 4
data_dim = 2

x0 = torch.randn(batch_size, data_dim)
x1 = torch.randn(batch_size, data_dim)
t = torch.rand(batch_size, 1)

x_t = (1.0 - t) * x0 + t * x1
target_velocity = x1 - x0

# Kiểm tra đạo hàm hữu hạn theo thời gian:
delta = 1e-4
t_next = (t + delta).clamp(max=1.0)
x_next = (1.0 - t_next) * x0 + t_next * x1

finite_difference = (x_next - x_t) / (t_next - t).clamp_min(1e-8)
print("target:", target_velocity)
print("finite difference:", finite_difference)
```

Sai số hữu hạn có thể xuất hiện do clamp tại endpoint và floating-point precision. Với t không sát 1 và delta nhỏ, finite difference phải gần x1-x0.

## 25. Thực hành: kiểm tra solver trên trường vận tốc đơn giản

Trường vận tốc v(x,t)=a là hằng số có nghiệm x(1)=x(0)+a. Euler và Heun phải tái tạo đúng nghiệm tới sai số floating-point vì trường không đổi.

```python
@torch.no_grad()
def integrate_constant_velocity(x0, velocity, steps):
    x = x0.clone()
    dt = 1.0 / steps
    for _ in range(steps):
        x = x + dt * velocity
    return x


x0 = torch.tensor([[0.0, 1.0]])
velocity = torch.tensor([[2.0, -3.0]])

result = integrate_constant_velocity(x0, velocity, steps=20)
expected = x0 + velocity

print("result:", result)
print("expected:", expected)
```

Test này xác nhận hướng tích phân và tổng thời gian step bằng 1. Nó chưa kiểm tra sai số trên trường phi tuyến; cần thêm toy ODE có nghiệm đã biết nếu muốn kiểm tra bậc hội tụ của solver.

## 26. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Linear interpolation

Cho x0=−1, x1=5. Tính x_t tại t=0.4 và target velocity.

<details>
<summary>Đáp án bài 1</summary>

x_t=(1−0.4)(−1)+0.4(5)=−0.6+2=1.4. Target velocity x1−x0=6.

</details>

### Bài 2 — Conditional flow matching

Với path x_t=(1−t)x0+t x1, vì sao target velocity không phụ thuộc t?

<details>
<summary>Đáp án bài 2</summary>

Đạo hàm theo t của path là dx_t/dt=−x0+x1=x1−x0. Hai endpoints cố định theo sample pair, nên đạo hàm không đổi theo t.

</details>

### Bài 3 — Training hay sampling?

Trong flow matching cơ bản, bước nào cần ODE solver: training step hay generation step? Giải thích.

<details>
<summary>Đáp án bài 3</summary>

Generation cần ODE solver để đưa prior sample từ t=0 tới t=1. Training lấy t, tạo x_t theo probability path và hồi quy target velocity nên không cần tích phân ODE trong từng training step.

</details>

### Bài 4 — Euler update

Một bước Euler có x_k=2, h=0.1 và v(x_k,t_k)=3. Tính x_{k+1}.

<details>
<summary>Đáp án bài 4</summary>

x_{k+1}=2+0.1×3=2.3.

</details>

### Bài 5 — Heun update

Một bước Heun có x_k=1, h=0.2, k1=2 và k2=4. Tính x_{k+1}.

<details>
<summary>Đáp án bài 5</summary>

x_{k+1}=1+(0.2/2)(2+4)=1+0.6=1.6.

</details>

### Bài 6 — NFE

Heun dùng 40 steps. Nếu mỗi step gọi velocity network hai lần, NFE là bao nhiêu?

<details>
<summary>Đáp án bài 6</summary>

NFE=2×40=80 evaluations.

</details>

### Bài 7 — Model error và solver error

Tăng số steps từ 20 lên 200 nhưng sample quality không cải thiện. Có thể cần kiểm tra loại lỗi nào?

<details>
<summary>Đáp án bài 7</summary>

Có thể model error đang chi phối: velocity network chưa học đúng trường. Tăng steps chỉ giảm solver discretization error, không sửa trường vận tốc sai. Cần kiểm tra velocity loss, target construction và path.

</details>

### Bài 8 — Optimal transport coupling

Independent coupling và OT coupling khác nhau ở điểm nào khi ghép noise với data?

<details>
<summary>Đáp án bài 8</summary>

Independent coupling ghép source/target độc lập. OT coupling tìm cách ghép theo cost để giảm tổng chi phí vận chuyển. OT có thể tạo đường đi dễ học hơn trong một số trường hợp nhưng tốn thêm chi phí và phụ thuộc minibatch.

</details>

### Bài 9 — Flow matching và score

Vì sao không thể xem score và velocity là cùng một đại lượng?

<details>
<summary>Đáp án bài 9</summary>

Score là gradient theo x của log-density, còn velocity là vector field điều khiển chuyển động của samples. Chúng có thể liên hệ qua phương trình của một số diffusion processes, nhưng không đồng nhất và cần suy ra quan hệ theo formulation cụ thể.

</details>

### Bài 10 — Thiết kế benchmark solver

Đề xuất cách so Euler và Heun công bằng cho cùng một flow model. Nêu ít nhất bốn metric hoặc thông tin cần ghi.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Dùng cùng checkpoint, prior noise samples, conditions, batch size và precision. So sánh ở cùng NFE hoặc báo rõ số steps và evaluations. Ghi FID/KID hoặc task quality, NFE, wall-clock latency, samples/sec, peak memory và solver error trên toy ODE có nghiệm biết trước. Có thể sweep step sizes để xem quality–cost frontier.

</details>

## 27. Checklist trước khi huấn luyện và sampling

- [ ] Đã định nghĩa prior p0 và data distribution p1.
- [ ] Đã xác định probability path và endpoint conditions.
- [ ] Đã ghi rõ coupling giữa source noise và data samples.
- [ ] Đã suy ra conditional target velocity đúng từ path.
- [ ] Đã xác định phân phối lấy mẫu thời gian t.
- [ ] Đã kiểm tra time embedding và broadcast shape.
- [ ] Đã xác nhận velocity network output cùng shape với state.
- [ ] Đã chuẩn hóa dữ liệu và prior theo cùng preprocessing contract.
- [ ] Đã theo dõi velocity loss và target velocity norms theo thời gian.
- [ ] Đã dùng validation để chọn checkpoint và path hyperparameters.
- [ ] Đã tích phân ODE theo đúng chiều từ t=0 tới t=1.
- [ ] Đã kiểm tra Euler/Heun/RK4 trên toy ODE.
- [ ] Đã báo steps, NFE, solver và tolerance.
- [ ] Đã tách model error khỏi solver error.
- [ ] Đã đánh giá sample quality, diversity và conditional fidelity.
- [ ] Đã ghi latency, throughput và peak memory.
- [ ] Đã kiểm tra likelihood riêng nếu tính divergence/trace.
- [ ] Đã lưu checkpoint, prior, path, solver và preprocessing configs.

## 28. Ghi nhớ cốt lõi

Flow matching học trường vận tốc v_theta(x,t) để mô tả cách samples di chuyển từ prior p0 tới data distribution p1. Probability path xác định phân phối ở các thời điểm trung gian; conditional flow matching tạo target vận tốc dễ tính từ endpoints và huấn luyện bằng vector regression. Với linear interpolation x_t=(1−t)x0+t x1, target velocity là x1−x0.

Training cơ bản chỉ cần lấy t, tạo x_t và hồi quy vận tốc, không cần chạy ODE solver trong mỗi batch. Generation bắt đầu từ prior rồi tích phân dx/dt=v_theta(x,t) tới t=1. Euler đơn giản với một NFE mỗi step; Heun dùng hai evaluations và thường giảm sai số ở cùng step size; RK4 hoặc adaptive solvers có trade-off riêng về accuracy, NFE và latency.

Với **AI_DEEP_LEARNING**, hãy đánh giá riêng chất lượng trường vận tốc, sai số solver và chất lượng mẫu. Ghi rõ probability path, coupling, time sampling, solver, NFE, tolerance và preprocessing. Flow matching loss không tự động là likelihood; muốn tính density cần divergence của trường vận tốc và tích phân dọc trajectory. Một mô hình tốt cần vừa học đúng dynamics, vừa sinh được mẫu đa dạng và đáp ứng ngân sách tính toán của ứng dụng.
