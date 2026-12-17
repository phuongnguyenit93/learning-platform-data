# Kiến trúc U-Net hoặc Transformer cho mạng khử nhiễu

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Với bài toán sinh dữ liệu, mô hình khuếch tán học cách biến dữ liệu nhiễu thành dữ liệu có cấu trúc qua một quá trình khử nhiễu nhiều bước. Mạng khử nhiễu là thành phần học được cốt lõi: ở mỗi bước, nó nhận trạng thái nhiễu \(x_t\), thời điểm \(t\) và có thể cả điều kiện \(c\), rồi dự đoán nhiễu, mẫu sạch hoặc một tham số hóa tương đương để sampler tiến gần dữ liệu thật.

Hai họ kiến trúc thường gặp là **U-Net** và **Transformer**. U-Net xử lý dữ liệu theo nhiều độ phân giải, kết hợp convolution, residual blocks và skip connections để giữ chi tiết cục bộ lẫn ngữ cảnh rộng. Transformer chia dữ liệu thành tokens và dùng self-attention để trao đổi thông tin giữa các vị trí; kiến trúc DiT (*Diffusion Transformer*) là một ví dụ quan trọng cho ảnh.

Không có kiến trúc thắng trong mọi trường hợp. U-Net thường là lựa chọn hiệu quả cho ảnh có cấu trúc không gian và ngân sách tính toán vừa phải. Transformer có lợi thế khi cần mô hình hóa quan hệ xa, mở rộng theo dữ liệu/model scale hoặc kết hợp với các pipeline token-based. Nhiều hệ thống hiện đại còn kết hợp hai hướng.

**Nguyên tắc:** Dù dùng U-Net hay Transformer, mạng khử nhiễu phải nhận được thông tin về timestep và điều kiện, giữ đúng shape của mục tiêu dự đoán, đồng thời tương thích với noise schedule và parameterization mà quá trình huấn luyện/sampling sử dụng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định đầu vào và đầu ra của một diffusion denoiser.
2. Giải thích vai trò của timestep embedding và conditioning.
3. Mô tả encoder-decoder, multi-scale features và skip connections trong U-Net.
4. Hiểu residual blocks, GroupNorm, FiLM và attention trong U-Net.
5. Mô tả patch embedding, positional information và Transformer blocks trong DiT.
6. Giải thích adaptive LayerNorm (adaLN-Zero) và cách đưa timestep/class condition vào Transformer.
7. So sánh chi phí attention, convolution, độ phân giải và token count.
8. Chọn output channels theo epsilon, \(x_0\), velocity \(v\) hoặc learned variance.
9. Nhận biết lỗi tensor shape, conditioning và skip connections.
10. Thiết kế thí nghiệm so sánh U-Net và Transformer công bằng trên cùng diffusion objective.

## 1. Mạng khử nhiễu nằm ở đâu trong diffusion model?

Trong một diffusion process kiểu DDPM, forward process dần thêm Gaussian noise vào dữ liệu sạch \(x_0\):

\[
q(x_t\mid x_0)
=\mathcal{N}\left(
x_t;\sqrt{\bar{\alpha}_t}x_0,
(1-\bar{\alpha}_t)I
\right),
\]

với:

\[
\bar{\alpha}_t=\prod_{s=1}^{t}\alpha_s,
\qquad
\alpha_t=1-\beta_t.
\]

Có thể lấy trực tiếp một noisy sample tại timestep \(t\):

\[
x_t=\sqrt{\bar{\alpha}_t}x_0
+\sqrt{1-\bar{\alpha}_t}\epsilon,
\qquad \epsilon\sim\mathcal{N}(0,I).
\]

Mạng khử nhiễu nhận \(x_t\) và \(t\), rồi dự đoán đại lượng mục tiêu. Với noise prediction:

\[
\hat{\epsilon}=\epsilon_\theta(x_t,t,c),
\]

trong đó \(c\) là điều kiện tùy chọn, chẳng hạn class label, text embedding, ảnh đầu vào hoặc metadata. Loss đơn giản:

\[
\mathcal{L}_{\epsilon}
=\mathbb{E}_{x_0,t,\epsilon,c}
\left[
\|\epsilon-\epsilon_\theta(x_t,t,c)\|_2^2
\right].
\]

Ở đây, U-Net hoặc Transformer là cách thiết kế hàm \(\epsilon_\theta\). Noise schedule, sampler và prediction target quyết định ý nghĩa của input/output; kiến trúc cần tuân theo những quy ước đó.

### 1.1. Tensor shape cơ bản cho ảnh

Với ảnh RGB có batch size \(B\), chiều cao \(H\), chiều rộng \(W\):

| Tensor | Shape thường gặp | Ý nghĩa |
|---|---|---|
| \(x_0\) | \([B,3,H,W]\) | Ảnh sạch |
| \(x_t\) | \([B,3,H,W]\) | Ảnh tại timestep \(t\) |
| \(t\) | \([B]\) | Timestep riêng cho từng mẫu |
| \(c\) | Tùy loại condition | Class, text hoặc input condition |
| \(\hat{\epsilon}\) | \([B,3,H,W]\) | Dự đoán noise |

Nếu dự đoán \(x_0\) hoặc velocity \(v\), output vẫn thường có cùng shape với ảnh latent/noisy input. Nếu mô hình học thêm variance, output có thể có nhiều channels hơn; cần dùng đúng cách diễn giải trong sampler.

### 1.2. Latent diffusion

Trong latent diffusion, diffusion chạy trên latent tensor do một autoencoder/encoder tạo ra thay vì pixel ảnh:

\[
z_0=E(x_0),\qquad
z_t=\sqrt{\bar{\alpha}_t}z_0
+\sqrt{1-\bar{\alpha}_t}\epsilon.
\]

Khi đó denoiser nhận \(z_t\), không phải ảnh RGB. Shape có thể là \([B,C_z,H_z,W_z]\), thường nhỏ hơn nhiều so với ảnh gốc. Kiến trúc U-Net hoặc Transformer phải được cấu hình theo số latent channels và spatial resolution này.

## 2. Các yêu cầu chung đối với mọi denoiser

### 2.1. Timestep conditioning

Mạng phải biết mức nhiễu hiện tại. Cùng một cấu trúc \(x_t\) có thể cần xử lý khác nhau tùy \(t\): ở timestep nhiễu thấp, mạng tinh chỉnh chi tiết; ở timestep nhiễu cao, mạng cần tái tạo cấu trúc lớn.

Timestep thường được mã hóa thành vector:

\[
e_t=\operatorname{MLP}(\operatorname{SinusoidalEmbedding}(t)).
\]

Sinusoidal embedding dùng các tần số khác nhau để biểu diễn timestep, sau đó MLP biến đổi thành embedding phù hợp với hidden dimension của mạng.

### 2.2. Conditioning theo dữ liệu hoặc nhiệm vụ

Điều kiện \(c\) có thể gồm:

- Class embedding cho class-conditional generation.
- Text tokens/embeddings cho text-to-image.
- Ảnh nguồn, mask hoặc depth map cho image-to-image generation.
- Audio/text context cho sinh âm thanh có điều kiện.
- Metadata, biến ngoại sinh hoặc lịch sử quan sát cho time-series generation.

Condition có thể được cộng vào timestep embedding, dùng để điều chỉnh normalization, hoặc đưa vào qua cross-attention. Cách chọn phụ thuộc loại condition và kiến trúc.

### 2.3. Output parameterization

Một số parameterization phổ biến:

- **Noise prediction:** dự đoán \(\epsilon\).
- **Data prediction:** dự đoán \(x_0\).
- **Velocity prediction:** dự đoán \(v\), là tổ hợp tuyến tính của dữ liệu và noise theo quy ước noise schedule.
- **Learned variance:** dự đoán thêm variance/variance interpolation cho reverse transition trong một số DDPM variants.

Ví dụ với velocity parameterization thường dùng:

\[
v_t=\sqrt{\bar{\alpha}_t}\epsilon
-\sqrt{1-\bar{\alpha}_t}x_0.
\]

Từ \(x_t\) và \(v_t\), có thể khôi phục \(x_0\) và \(\epsilon\) bằng các phép biến đổi tương ứng. Không được tự đổi target trong training mà giữ nguyên sampler cũ; sampler cần biết model dự đoán đại lượng nào.

### 2.4. Kích thước output

Nếu input là latent có \(C_z\) channels và model dự đoán noise, output thường có \(C_z\) channels. Một số model xuất \(2C_z\) channels để chứa cả prediction và variance-related values. Với pixel-space RGB noise prediction, output thường có 3 channels.

## 3. U-Net: kiến trúc encoder-decoder nhiều độ phân giải

U-Net có đường đi xuống (*down path*) để giảm spatial resolution và tăng số channels, một bottleneck ở độ phân giải thấp, rồi đường đi lên (*up path*) để phục hồi resolution. Skip connections nối feature maps cùng mức resolution từ encoder sang decoder.

Luồng xử lý khái quát:

```mermaid
flowchart TD
    A["Noisy input x_t"] --> B["Input convolution"]
    B --> C["Encoder level 1"]
    C --> D["Downsample"]
    D --> E["Encoder level 2"]
    E --> F["Downsample"]
    F --> G["Bottleneck + attention"]
    G --> H["Upsample"]
    H --> I["Decoder level 2 + skip"]
    I --> J["Upsample"]
    J --> K["Decoder level 1 + skip"]
    K --> L["Output norm + activation + convolution"]
    T["Timestep / condition embedding"] --> C
    T --> E
    T --> G
    T --> I
    T --> K
```

### 3.1. Down path

Ở mỗi level, U-Net thường:

1. Nhận feature map từ level trước.
2. Áp dụng một hoặc nhiều residual blocks.
3. Tiêm timestep/condition embedding vào block.
4. Có thể áp dụng self-attention ở resolution được chọn.
5. Lưu feature map để dùng làm skip connection.
6. Downsample spatial dimensions, đồng thời tăng channel width.

Ví dụ với ảnh \(256\times256\), một cấu hình minh họa có thể đi qua resolutions:

\[
256^2\rightarrow128^2\rightarrow64^2
\rightarrow32^2\rightarrow16^2.
\]

Số channels có thể tăng theo từng level, ví dụ 128, 256, 512, 512, 512. Đây chỉ là một cấu hình minh họa; width và số level cần được chọn theo kích thước dữ liệu, latent channels và ngân sách phần cứng.

### 3.2. Bottleneck

Bottleneck nằm ở spatial resolution nhỏ nhất. Feature map tại đây có receptive field rộng, tổng hợp thông tin từ vùng lớn của input. Một hoặc nhiều residual blocks và attention blocks thường được đặt ở đây để kết hợp ngữ cảnh toàn cục trước khi decoder phục hồi chi tiết.

### 3.3. Up path

Up path tăng spatial resolution và kết hợp feature map từ encoder:

- Upsample bằng interpolation + convolution hoặc transposed convolution.
- Ghép skip feature ở cùng resolution.
- Dùng residual blocks để hòa trộn thông tin encoder và decoder.
- Tiêm lại timestep/condition embedding.
- Có thể đặt attention ở một số resolution.

Skip connections giúp decoder truy cập trực tiếp chi tiết không gian đã được mã hóa ở down path, thay vì phải tái tạo mọi chi tiết chỉ từ bottleneck.

### 3.4. Concatenate hay add skip?

Hai cách thường gặp:

- **Concatenate:** nối channels của decoder và encoder features. Decoder có thể học cách chọn/pha trộn hai nguồn, nhưng số channels và memory tăng.
- **Add:** cộng hai feature maps có cùng shape. Cách này gọn hơn, nhưng cần projections/width tương thích và trộn thông tin trực tiếp.

U-Net kiểu cổ điển thường dùng concatenate; nhiều residual U-Net dùng các biến thể skip/add hoặc kết hợp cả hai. Cần kiểm tra shape chính xác ở mỗi level.

## 4. Các thành phần quan trọng trong diffusion U-Net

### 4.1. Residual block

Residual block thường gồm normalization, activation, convolution và shortcut:

\[
h=F(x,e_t),\qquad y=W_sx+h,
\]

trong đó \(W_s\) là identity hoặc projection \(1\times1\) để khớp số channels. Shortcut giúp gradient đi qua mạng sâu và cho phép block học phần hiệu chỉnh thay vì phải học toàn bộ phép biến đổi.

Một block có thể dùng timestep embedding theo hai cách:

- **Additive conditioning:** chiếu \(e_t\) thành vector channels rồi cộng vào feature map sau khi reshape thành \([B,C,1,1]\).
- **Scale-shift/FiLM:** chiếu \(e_t\) thành hai vector scale và shift, rồi điều chỉnh normalized features:

\[
\operatorname{FiLM}(h,e_t)
=(1+\gamma(e_t))\odot\operatorname{Norm}(h)+\beta(e_t).
\]

FiLM giúp timestep điều chỉnh biên độ và độ lệch của từng channel. Một số kiến trúc đưa conditioning vào nhiều residual blocks để mọi resolution đều nhận biết mức nhiễu.

### 4.2. Normalization và activation

- **GroupNorm:** chia channels thành groups và chuẩn hóa trong từng mẫu; thường phù hợp hơn BatchNorm khi batch size nhỏ hoặc thay đổi.
- **LayerNorm:** thường xuất hiện trong Transformer hoặc spatial attention blocks.
- **SiLU/Swish:** activation thường dùng trong residual U-Net.
- **Zero initialization:** một số convolution cuối của residual block được khởi tạo gần 0 để block ban đầu gần identity, giúp ổn định quá trình tối ưu.

Không nên thay normalization một cách tùy tiện mà không xét batch size, channel width, mixed precision và cách tính thống kê.

### 4.3. Self-attention trong U-Net

Convolution có receptive field tăng dần qua nhiều layers, còn self-attention cho phép vị trí này trao đổi thông tin trực tiếp với vị trí khác trong cùng feature map.

Với feature map \(H'\times W'\), flatten thành \(N=H'W'\) tokens. Self-attention có chi phí tương tác xấp xỉ:

\[
O(N^2d),
\]

với \(d\) là hidden dimension (bỏ qua các phép chiếu tuyến tính). Vì \(N\) tăng theo diện tích, attention toàn cục ở độ phân giải cao rất tốn bộ nhớ và compute.

Do đó, diffusion U-Net thường đặt attention ở bottleneck hoặc các resolution thấp/trung bình. Các lựa chọn khác gồm window attention, linear attention hoặc attention theo trục. Convolution vẫn xử lý hiệu quả các pattern cục bộ.

### 4.4. Cross-attention cho text hoặc condition tokens

Khi condition là một chuỗi tokens, chẳng hạn text embeddings, U-Net có thể dùng cross-attention:

\[
\operatorname{CrossAttn}(Q,K,V)
=\operatorname{softmax}
\left(\frac{QK^\top}{\sqrt{d_k}}\right)V.
\]

Query \(Q\) được tạo từ image/latent feature map; key \(K\) và value \(V\) được tạo từ condition tokens. Mỗi vị trí không gian có thể truy xuất thông tin liên quan trong văn bản.

Cross-attention thường được đặt trong các spatial transformer blocks tại một số resolutions. Với class condition đơn giản, embedding cộng hoặc FiLM có thể đủ; không phải điều kiện nào cũng cần cross-attention.

### 4.5. Upsampling và downsampling

Downsampling thường dùng convolution stride 2 hoặc pooling; upsampling có thể dùng nearest/bilinear interpolation theo sau bởi convolution, hoặc transposed convolution. Cần chú ý:

- Kích thước \(H,W\) có thể không chia hết cho \(2^L\), gây lệch shape khi nối skip.
- Transposed convolution có thể tạo checkerboard artifacts nếu cấu hình không phù hợp.
- Interpolation + convolution thường dễ kiểm soát kích thước nhưng thêm một bước tính toán.
- Padding và alignment phải nhất quán giữa encoder và decoder.

### 4.6. Một residual block có timestep conditioning

Đây là skeleton minh họa cho feature map ảnh 2D. `in_channels` và `out_channels` cần chia hết cho `groups`.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F

class TimeResBlock(nn.Module):
    def __init__(self, in_channels, out_channels, time_dim, groups=32):
        super().__init__()
        assert in_channels % groups == 0
        assert out_channels % groups == 0

        self.norm1 = nn.GroupNorm(groups, in_channels)
        self.conv1 = nn.Conv2d(in_channels, out_channels, 3, padding=1)
        self.time_proj = nn.Linear(time_dim, 2 * out_channels)
        self.norm2 = nn.GroupNorm(groups, out_channels)
        self.conv2 = nn.Conv2d(out_channels, out_channels, 3, padding=1)
        self.skip = (
            nn.Identity()
            if in_channels == out_channels
            else nn.Conv2d(in_channels, out_channels, 1)
        )

    def forward(self, x, time_emb):
        h = self.conv1(F.silu(self.norm1(x)))

        scale, shift = self.time_proj(F.silu(time_emb)).chunk(2, dim=1)
        scale = scale[:, :, None, None]
        shift = shift[:, :, None, None]

        h = self.norm2(h)
        h = h * (1 + scale) + shift
        h = self.conv2(F.silu(h))
        return self.skip(x) + h
```

Block trên minh họa FiLM scale-shift. Một U-Net hoàn chỉnh còn cần timestep embedding, down/up-sampling, skip stack, attention, output head và quy ước prediction target.

## 5. Transformer denoiser và Diffusion Transformer (DiT)

Transformer denoiser thường chuyển noisy input thành một chuỗi tokens, xử lý chuỗi bằng các Transformer blocks rồi chuyển output tokens về tensor có cùng cấu trúc với target.

Với ảnh/latent 2D, DiT phổ biến dùng patch embedding:

1. Chia tensor \([B,C,H,W]\) thành patches kích thước \(p\times p\).
2. Flatten mỗi patch thành vector \(p^2C\).
3. Chiếu vector sang hidden dimension \(D\).
4. Thêm positional embeddings để giữ thông tin vị trí.
5. Chạy qua nhiều Transformer blocks có timestep/condition modulation.
6. Chiếu token output thành patch pixels/latent values và unpatchify thành \([B,C_{\mathrm{out}},H,W]\).

### 5.1. Patch embedding và số tokens

Với \(H,W\) chia hết cho patch size \(p\), số tokens là:

\[
N=\frac{H}{p}\frac{W}{p}=\frac{HW}{p^2}.
\]

Patch embedding có thể thực hiện bằng convolution với kernel size và stride bằng \(p\):

\[
X_{\mathrm{tokens}}
=\operatorname{FlattenSpatial}(\operatorname{Conv}_{p\times p,\ stride=p}(x_t)).
\]

Ví dụ, tensor \(64\times64\) với patch size 2 tạo \(32\times32=1024\) tokens. Patch size 4 tạo \(16\times16=256\) tokens.

Patch nhỏ giữ nhiều chi tiết không gian hơn nhưng tăng token count. Patch lớn giảm chi phí attention nhưng có thể làm mất thông tin cục bộ hoặc khiến output khó tái tạo chi tiết.

### 5.2. Positional information

Self-attention không tự biết thứ tự/vị trí tokens. Cần đưa positional information vào:

- Learned positional embeddings.
- Sinusoidal 2D embeddings.
- Relative position bias hoặc rotary positional embeddings.
- Positional encoding phù hợp cấu trúc không gian/chuỗi.

Với ảnh, vị trí 2D (row, column) có ý nghĩa. Với video, có thể cần cả spatial và temporal positions. Với chuỗi thời gian, encoding phải giữ đúng thứ tự và khoảng cách thời gian nếu dữ liệu có cadence không đều.

### 5.3. Transformer block

Một block điển hình gồm:

- LayerNorm hoặc adaptive normalization.
- Multi-head self-attention.
- Residual connection.
- LayerNorm/adaptive normalization.
- MLP/feed-forward network.
- Residual connection.

Self-attention cho phép tokens trao đổi thông tin toàn cục trong một block. MLP biến đổi từng token theo chiều feature. Attention và MLP bổ sung cho nhau: attention trộn thông tin giữa vị trí, MLP xử lý biểu diễn tại từng vị trí.

## 6. Đưa timestep và condition vào Transformer

Transformer denoiser phải được điều kiện hóa theo timestep giống U-Net. Một thiết kế phổ biến trong DiT là **adaptive LayerNorm (adaLN)**.

### 6.1. Timestep embedding

Timestep \(t\) được sinusoidal-encode rồi qua MLP:

\[
e_t=\operatorname{MLP}(\operatorname{SinusoidalEmbedding}(t)).
\]

Nếu có class label \(y\), embedding có thể cộng với timestep embedding:

\[
c=e_t+e_y.
\]

Condition dạng text tokens thường cần cross-attention hoặc một cơ chế conditioning sequence khác; một vector class embedding không thay thế được toàn bộ thông tin của text sequence.

### 6.2. Adaptive LayerNorm

Condition vector \(c\) được chiếu thành scale và shift:

\[
\operatorname{adaLN}(h,c)
=(1+\gamma(c))\odot\operatorname{LN}(h)+\beta(c).
\]

Nhờ vậy, timestep/condition điều chỉnh cách chuẩn hóa token features trong từng Transformer block.

### 6.3. adaLN-Zero

DiT thường dùng một biến thể adaLN-Zero: condition tạo sáu vector modulation cho hai sublayers (attention và MLP), gồm shift, scale và residual gate:

\[
(\beta_a,\gamma_a,g_a,\beta_m,\gamma_m,g_m)=f(c).
\]

Sau đó:

\[
h\leftarrow h+g_a\odot
\operatorname{Attention}(\operatorname{adaLN}(h;\beta_a,\gamma_a)),
\]

\[
h\leftarrow h+g_m\odot
\operatorname{MLP}(\operatorname{adaLN}(h;\beta_m,\gamma_m)).
\]

Các modulation/gates thường được khởi tạo bằng 0 để block ban đầu gần identity. Điều này giúp mô hình bắt đầu từ phép biến đổi nhẹ rồi học cách mở cổng attention/MLP theo condition.

### 6.4. Cross-attention với text

Với text-conditioned generation, hidden image tokens có thể làm query; text tokens làm key/value. Cross-attention có thể đặt xen giữa self-attention và MLP, hoặc trong các block được chọn.

Điểm cần phân biệt:

- Self-attention: trao đổi thông tin giữa noisy image/latent tokens.
- Cross-attention: noisy image/latent tokens truy xuất thông tin từ condition tokens.
- adaLN: điều chỉnh feature channels/tokens bằng condition vector.

Ba cơ chế có thể kết hợp; chúng không phải các tên gọi khác nhau của cùng một thao tác.

### 6.5. Skeleton của một DiT block

Đoạn code dưới đây minh họa adaLN-Zero cho class/timestep condition vector. `Attention` và `MLP` được giả định là các module nhận tensor `[B, N, D]`.

```python
class DiTBlock(nn.Module):
    def __init__(self, hidden_dim, condition_dim, num_heads, mlp_ratio=4):
        super().__init__()
        self.norm1 = nn.LayerNorm(hidden_dim, elementwise_affine=False)
        self.norm2 = nn.LayerNorm(hidden_dim, elementwise_affine=False)
        self.attn = Attention(hidden_dim, num_heads)
        self.mlp = MLP(hidden_dim, int(hidden_dim * mlp_ratio))
        self.modulation = nn.Sequential(
            nn.SiLU(),
            nn.Linear(condition_dim, 6 * hidden_dim),
        )

        # AdaLN-Zero: initially close to identity.
        nn.init.zeros_(self.modulation[-1].weight)
        nn.init.zeros_(self.modulation[-1].bias)

    def forward(self, x, condition):
        shift_a, scale_a, gate_a, shift_m, scale_m, gate_m = (
            self.modulation(condition).chunk(6, dim=-1)
        )

        h = self.norm1(x) * (1 + scale_a[:, None, :]) + shift_a[:, None, :]
        x = x + gate_a[:, None, :] * self.attn(h)

        h = self.norm2(x) * (1 + scale_m[:, None, :]) + shift_m[:, None, :]
        x = x + gate_m[:, None, :] * self.mlp(h)
        return x
```

Đây là skeleton, không phải implementation độc lập: `Attention` và `MLP` cần được định nghĩa; model đầy đủ còn có patch embedding, positional encoding, timestep/class embedding, final modulation và unpatchify head.

## 7. So sánh U-Net và Transformer

### 7.1. Khác biệt về inductive bias

U-Net tận dụng cấu trúc lưới không gian: convolution giả định các pattern cục bộ có ý nghĩa và có thể được phát hiện ở nhiều vị trí; down/up-sampling xây dựng biểu diễn nhiều scale. Skip connections giữ chi tiết không gian giữa encoder và decoder.

Transformer ít áp đặt locality hơn. Self-attention cho phép mọi token tương tác trực tiếp trong một block, còn positional encoding cung cấp thông tin về vị trí. Mô hình có thể học quan hệ dài hạn linh hoạt, nhưng attention toàn cục có chi phí lớn khi token count cao.

### 7.2. Bảng so sánh thực dụng

| Tiêu chí | U-Net | Transformer/DiT |
|---|---|---|
| Biểu diễn | Feature maps nhiều resolution | Chuỗi tokens |
| Thành phần chính | Convolution, residual blocks, skip connections | Self-attention, MLP, normalization |
| Ngữ cảnh cục bộ | Tự nhiên qua convolution | Học qua attention/patch tokens |
| Ngữ cảnh toàn cục | Bottleneck và attention tại một số scales | Self-attention trực tiếp giữa tokens |
| Timestep injection | Cộng embedding hoặc FiLM trong residual blocks | adaLN/adaLN-Zero, modulation hoặc cross-attention |
| Condition dạng text | Cross-attention trong spatial transformer blocks | Cross-attention hoặc token conditioning |
| Độ phân giải cao | Convolution ở high-resolution, attention ở scales thấp hơn | Token count và attention memory có thể lớn |
| Chi tiết không gian | Skip connections giữ chi tiết encoder | Phụ thuộc patch size, positional encoding và decoder head |
| Mở rộng model | Tăng width, depth, levels và attention | Tăng depth, hidden size, heads, token count |
| Dữ liệu phù hợp | Ảnh/latent lưới, tác vụ cần locality | Ảnh, video, tokenized modalities và quan hệ xa |

### 7.3. Chi phí attention theo patch size

Với ảnh \(H\times W\), patch size \(p\), số tokens:

\[
N=\frac{HW}{p^2}.
\]

Chi phí attention bậc hai theo \(N\):

\[
O(N^2D)
=O\left(\frac{H^2W^2}{p^4}D\right),
\]

trong đó \(D\) là hidden dimension. Tăng patch size gấp đôi làm token count giảm bốn lần và số cặp attention giảm xấp xỉ mười sáu lần, nếu các yếu tố khác giữ nguyên.

Ví dụ \(64\times64\):

| Patch size | Token grid | Số tokens | Tương tác \(N^2\) |
|---:|---:|---:|---:|
| 2 | \(32\times32\) | 1.024 | 1.048.576 |
| 4 | \(16\times16\) | 256 | 65.536 |
| 8 | \(8\times8\) | 64 | 4.096 |

Đây là số cặp token trước khi xét multi-head và hidden dimension. Attention memory thực tế còn phụ thuộc batch size, số heads, dtype, implementation (ví dụ FlashAttention) và activation checkpointing.

### 7.4. U-Net cũng có thể dùng attention

So sánh không có nghĩa U-Net chỉ dùng convolution còn Transformer chỉ dùng attention. Diffusion U-Net thường có self-attention/cross-attention ở một số scales. Ngược lại, Transformer denoiser có thể dùng convolutional stem, hierarchical tokens, window attention hoặc multi-scale feature pathways.

Khác biệt chính nằm ở cách tổ chức biểu diễn và nơi đặt phép trộn thông tin, chứ không phải một bên tuyệt đối không dùng thành phần của bên kia.

## 8. Kiến trúc lai: kết hợp multi-scale U-Net và Transformer

Một kiến trúc lai có thể tận dụng convolution cho chi tiết cục bộ và attention cho quan hệ xa:

- Convolutional stem tạo feature maps ban đầu.
- Down path giảm resolution để kiểm soát token count.
- Bottleneck chuyển feature map thành tokens và chạy Transformer blocks.
- Up path phục hồi spatial resolution với skip connections.
- Cross-attention đưa text/condition vào ở bottleneck hoặc nhiều scales.

### 8.1. Khi nào kiến trúc lai hữu ích?

- Dữ liệu có chi tiết cục bộ nhưng cũng cần quan hệ toàn cục.
- Full-resolution attention quá tốn kém.
- Cần tận dụng pretrained Transformer nhưng vẫn muốn giữ decoder multi-scale.
- Nhiều modality có cấu trúc khác nhau và cần một backbone kết hợp.

### 8.2. Trade-off

Kiến trúc lai có thể tăng độ phức tạp triển khai, số tensor cần lưu và chi phí truyền dữ liệu giữa feature maps/tokens. Nếu ngân sách tính toán hạn chế, một U-Net thuần hoặc DiT thuần có thể dễ tối ưu và đánh giá hơn.

## 9. Điều chỉnh kiến trúc theo modality

U-Net/Transformer không chỉ dành cho ảnh 2D. Cần thay đổi cách biểu diễn và attention theo cấu trúc dữ liệu.

| Modality | U-Net-style denoiser | Transformer-style denoiser | Lưu ý |
|---|---|---|---|
| Ảnh | 2D convolution, multi-scale skip | 2D patches, spatial attention | Giữ alignment và chi tiết không gian |
| Âm thanh/waveform | 1D convolution, temporal down/up path | Audio tokens hoặc spectrogram patches | Chọn representation và sample rate nhất quán |
| Spectrogram | 2D U-Net trên time-frequency map | 2D/axial attention | Tần số và thời gian có ý nghĩa khác nhau |
| Video | 3D/2D+temporal U-Net | Spatial-temporal tokens | Attention theo thời gian rất tốn kém |
| Chuỗi thời gian | 1D U-Net với receptive field đa scale | Temporal Transformer | Mask tương lai nếu bài toán causal |
| Đồ thị | Message passing + pooling/graph U-Net | Graph Transformer hoặc tokenized nodes | Bảo toàn graph structure và node/edge types |

Với graph diffusion, tensor không còn là một lưới đều. Cần định nghĩa rõ biến được khuếch tán (node features, adjacency, edge attributes hoặc latent representation) và dùng graph-aware layers; không thể áp trực tiếp 2D convolution mà bỏ qua topology.

## 10. Output head và prediction target

### 10.1. U-Net output head

Sau up path, U-Net thường áp normalization, activation và convolution cuối để tạo output tensor. Nếu dự đoán noise trên latent \(C_z\) channels, head xuất \(C_z\) channels. Nếu dự đoán thêm variance, head có thể xuất \(2C_z\) channels theo quy ước của model/sampler.

Không nên áp sigmoid/tanh lên noise prediction nếu objective yêu cầu output không bị giới hạn. Output activation phải phù hợp với target và parameterization.

### 10.2. DiT output head và unpatchify

DiT chiếu mỗi token cuối thành vector có \(p^2C_{\mathrm{out}}\) phần tử, rồi sắp xếp lại thành tensor ảnh/latent:

\[
\text{tokens}\in\mathbb{R}^{B\times N\times p^2C_{\mathrm{out}}}
\longrightarrow
\hat{y}\in\mathbb{R}^{B\times C_{\mathrm{out}}\times H\times W}.
\]

Trong đó \(C_{\mathrm{out}}\) bằng số channels của prediction target, hoặc lớn hơn nếu model dự đoán thêm variance.

### 10.3. Patchify/unpatchify bằng PyTorch

```python
import torch

def patchify(x, patch_size):
    # x: [B, C, H, W], H and W divisible by patch_size.
    batch, channels, height, width = x.shape
    p = patch_size
    assert height % p == 0 and width % p == 0

    grid_h, grid_w = height // p, width // p
    patches = (
        x.reshape(batch, channels, grid_h, p, grid_w, p)
         .permute(0, 2, 4, 3, 5, 1)
         .reshape(batch, grid_h * grid_w, p * p * channels)
    )
    return patches

def unpatchify(tokens, patch_size, height, width, out_channels):
    # tokens: [B, N, patch_size * patch_size * out_channels]
    batch, num_tokens, patch_dim = tokens.shape
    p = patch_size
    grid_h, grid_w = height // p, width // p
    assert num_tokens == grid_h * grid_w
    assert patch_dim == p * p * out_channels

    x = (
        tokens.reshape(batch, grid_h, grid_w, p, p, out_channels)
              .permute(0, 5, 1, 3, 2, 4)
              .reshape(batch, out_channels, height, width)
    )
    return x
```

Có thể kiểm tra hai hàm bằng cách patchify rồi unpatchify một tensor ngẫu nhiên và xác nhận kết quả bằng input ban đầu trong sai số số học. Lỗi thường xuất hiện khi đảo sai thứ tự `permute` giữa hai thao tác.

## 11. Timestep embedding và diffusion training step

Phần embedding timestep có thể dùng chung cho U-Net và Transformer. Khác biệt nằm ở cách đưa embedding vào residual blocks hoặc Transformer blocks.

### 11.1. Sinusoidal timestep embedding

Một dạng embedding dùng nhiều tần số:

\[
\omega_i=\exp\left(
-\log(P)\frac{i}{d/2}
\right),
\]

\[
e_t=
[\cos(t\omega_1),\ldots,\cos(t\omega_{d/2}),
\sin(t\omega_1),\ldots,\sin(t\omega_{d/2})].
\]

Trong đó \(P\) là maximum period và \(d\) là embedding dimension. Sau sinusoidal encoding, một MLP thường ánh xạ embedding sang dimension mà các blocks cần.

Ví dụ:

```python
import math
import torch
import torch.nn as nn

def sinusoidal_timestep_embedding(t, dim, max_period=10000):
    # t: [B], dim >= 2
    half = dim // 2
    frequencies = torch.exp(
        -math.log(max_period)
        * torch.arange(half, device=t.device, dtype=torch.float32)
        / half
    )
    angles = t.float()[:, None] * frequencies[None, :]
    embedding = torch.cat(
        [torch.cos(angles), torch.sin(angles)], dim=-1
    )
    if dim % 2:
        embedding = torch.nn.functional.pad(embedding, (0, 1))
    return embedding

class TimeEmbedding(nn.Module):
    def __init__(self, dim):
        super().__init__()
        self.mlp = nn.Sequential(
            nn.Linear(dim, 4 * dim),
            nn.SiLU(),
            nn.Linear(4 * dim, dim),
        )

    def forward(self, t):
        return self.mlp(sinusoidal_timestep_embedding(t, self.mlp[0].in_features))
```

Đoạn code giả định timestep là một scalar cho mỗi mẫu. Nếu dùng continuous-time diffusion hoặc flow matching, \(t\) có thể là số thực trong một khoảng liên tục; embedding vẫn có thể nhận giá trị thực thay vì chỉ integer index.

### 11.2. Training step với noise prediction

Đoạn code sau minh họa cách tạo \(x_t\) và tính loss cho epsilon prediction. `alpha_bar_schedule` là tensor chứa \(\bar{\alpha}_t\) đã được chuẩn bị theo noise schedule:

```python
import torch
import torch.nn.functional as F

def diffusion_train_step(model, x0, alpha_bar_schedule, num_steps, device):
    batch_size = x0.size(0)
    t = torch.randint(0, num_steps, (batch_size,), device=device)
    noise = torch.randn_like(x0)

    # Keep the precomputed schedule on the same device as t.
    alpha_bar = alpha_bar_schedule.to(device=device)[t].to(x0.dtype)
    alpha_bar = alpha_bar.view(
        batch_size, *([1] * (x0.ndim - 1))
    )

    x_t = alpha_bar.sqrt() * x0 + (1 - alpha_bar).sqrt() * noise
    predicted_noise = model(x_t, t)
    loss = F.mse_loss(predicted_noise, noise)
    return loss
```

Đây là khung cho unconditional epsilon-prediction model. Với conditional model, truyền thêm \(c\) vào `model`; với latent diffusion, `x0` ở đây là latent tensor. Nếu target là \(v\), dùng:

\[
v_t=\sqrt{\bar{\alpha}_t}\epsilon
-\sqrt{1-\bar{\alpha}_t}x_0
\]

và tính loss giữa prediction với \(v_t\). Không dùng epsilon làm target khi model được cấu hình cho velocity prediction.

### 11.3. Classifier-free guidance

Với conditional diffusion, có thể huấn luyện model đôi lúc bỏ condition (condition dropout) để model học cả dự đoán conditional và unconditional. Khi sampling, kết hợp hai prediction:

\[
\hat{\epsilon}_{\mathrm{CFG}}
=\hat{\epsilon}_{\mathrm{uncond}}
+s\left(
\hat{\epsilon}_{\mathrm{cond}}
-\hat{\epsilon}_{\mathrm{uncond}}
\right),
\]

trong đó \(s\) là guidance scale theo quy ước phổ biến. Guidance mạnh hơn có thể tăng độ bám condition nhưng cũng có thể giảm diversity hoặc tạo artifacts. Cả U-Net và Transformer đều có thể dùng classifier-free guidance; đây là cách lấy mẫu/conditioning, không phải một loại backbone.

## 12. Chọn kiến trúc theo dữ liệu và ngân sách

### 12.1. Khi nên bắt đầu bằng U-Net?

- Dữ liệu là ảnh hoặc latent image tensor có cấu trúc lưới rõ.
- Cần giữ chi tiết cục bộ và alignment không gian.
- Dataset và compute chưa đủ lớn để khai thác Transformer rất sâu.
- Muốn một baseline diffusion mạnh, dễ kiểm tra shape và multi-scale behavior.
- Cần dùng cross-attention ở một vài resolutions thay vì toàn bộ tokens.

### 12.2. Khi nên cân nhắc Transformer/DiT?

- Có nhiều dữ liệu và compute để huấn luyện Transformer quy mô lớn.
- Cần mô hình hóa quan hệ dài hạn giữa các vùng/patches.
- Pipeline dữ liệu đã tokenized hoặc có thể biểu diễn thành chuỗi tokens tự nhiên.
- Muốn mở rộng depth/hidden size và nghiên cứu scaling behavior.
- Có thể kiểm soát token count bằng latent compression, patch size hoặc hierarchical attention.

### 12.3. Khi nên chọn hybrid?

- Cần multi-scale spatial structure cùng global token interactions.
- U-Net thuần thiếu khả năng kết hợp quan hệ xa trong bài toán cụ thể.
- Transformer thuần quá tốn attention ở high-resolution.
- Có kiến trúc pretrained hoặc encoder phù hợp để kết hợp.

### 12.4. Quyết định theo ràng buộc

| Ràng buộc | Câu hỏi thiết kế |
|---|---|
| Resolution | Có thể giảm spatial size qua latent encoder hoặc patching không? |
| Memory | Attention ở scale nào mới vừa GPU? |
| Data volume | Có đủ dữ liệu để huấn luyện Transformer lớn không? |
| Detail fidelity | Có cần skip connections hoặc patch size nhỏ không? |
| Conditioning | Condition là vector, tokens hay spatial map? |
| Modality | Dữ liệu là lưới 2D, chuỗi 1D, video hay graph? |
| Inference budget | Số parameters và latency mỗi denoising step là bao nhiêu? |

Không chọn model chỉ dựa trên số parameters. Denoiser thường được gọi nhiều lần trong sampling; latency trên mỗi lần forward và số sampling steps cùng quyết định chi phí tạo một mẫu.

## 13. Thiết kế thí nghiệm so sánh U-Net và Transformer

Muốn kết luận kiến trúc nào phù hợp hơn, cần giữ các yếu tố khác càng giống nhau càng tốt.

### 13.1. Kiểm soát biến thí nghiệm

- Dùng cùng dataset, preprocessing và train/validation/test split.
- Dùng cùng noise schedule và prediction parameterization.
- Dùng cùng timestep sampling distribution.
- Dùng cùng loss weighting và condition dropout.
- Cố gắng so sánh theo compute budget hoặc training FLOPs, không chỉ epochs.
- Báo batch size, number of updates, hardware và peak memory.
- Dùng cùng sampler, số inference steps và guidance scale khi đánh giá.

### 13.2. Metric và diagnostics

| Nhóm | Chỉ số/quan sát | Ý nghĩa |
|---|---|---|
| Training | Noise/velocity prediction loss theo timestep | Model học target ở các mức nhiễu ra sao |
| Generation | FID/precision-recall với ảnh, domain metrics với modality khác | Chất lượng và coverage mẫu |
| Efficiency | Parameters, FLOPs, peak memory, latency/sample | Chi phí huấn luyện và inference |
| Stability | Loss curves, gradient norms, divergence/NaN | Khả năng tối ưu ổn định |
| Structure | Sample grids, reconstructions, condition adherence | Chi tiết, coherence và mức bám điều kiện |

### 13.3. Phân tích theo timestep

Một scalar loss trung bình có thể che khuất việc model học tốt ở một số timestep nhưng kém ở vùng khác. Có thể log loss theo bins của \(t\) hoặc noise level. Nếu model có lỗi ở high-noise timesteps, kiến trúc có thể thiếu global context; nếu lỗi chủ yếu ở low-noise timesteps, có thể cần khả năng giữ chi tiết và local refinement tốt hơn. Đây là giả thuyết chẩn đoán cần kiểm tra bằng ablation.

### 13.4. Ablation có mục tiêu

Với U-Net, có thể thử:

- Bỏ/thêm attention tại một resolution.
- Thay additive timestep conditioning bằng FiLM.
- Thay concatenate skip bằng add/projection.
- Thay upsampling method.

Với DiT, có thể thử:

- Thay patch size.
- Thay depth, hidden dimension hoặc number of heads.
- So adaLN với cross-attention cho condition.
- Thử positional encoding khác nhau.

Mỗi ablation nên thay một yếu tố chính và giữ protocol đánh giá ổn định.

## 14. Những lỗi thường gặp khi xây dựng denoiser

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Bỏ timestep embedding | Mạng không biết noise level cần khử | Đưa \(t\) vào các residual/Transformer blocks |
| Dùng sai prediction target | Loss không khớp sampler | Ghi rõ epsilon, \(x_0\), velocity hay learned variance |
| Output channels sai | Tensor không khớp target hoặc variance head | Tính channels theo latent/data channels và parameterization |
| Skip connection sai resolution | Lỗi concatenate/add hoặc lệch spatial alignment | Lưu shape từng level và kiểm tra trước khi ghép |
| Concatenate nhưng không cập nhật channel width | Conv tiếp theo nhận sai số channels | Khai báo input channels bằng tổng hai nhánh |
| Attention ở full resolution không kiểm soát token count | OOM và latency cao | Đặt attention ở scales thấp, dùng window/hierarchical attention hoặc tăng patch size |
| Patch size quá lớn | Mất chi tiết và khó khôi phục cấu trúc nhỏ | Thử patch nhỏ hơn hoặc thêm multi-scale pathway |
| Thiếu positional encoding | Transformer khó biết vị trí token | Thêm positional information phù hợp modality |
| Dùng BatchNorm với batch nhỏ không ổn định | Thống kê phụ thuộc batch | Cân nhắc GroupNorm/LayerNorm |
| Condition chỉ được đưa vào một vị trí | Mạng có thể không sử dụng condition hiệu quả ở các scales | Thử FiLM, adaLN hoặc cross-attention ở nhiều blocks |
| Dùng cross-attention cho mọi condition | Tăng chi phí không cần thiết | Class vector có thể dùng embedding/FiLM; sequence condition dùng cross-attention khi cần |
| Unpatchify đảo sai thứ tự axes | Output bị xáo vị trí patch/pixel | Kiểm tra patchify/unpatchify round-trip |
| Alpha schedule ở CPU, input ở GPU | Lỗi device khi index/multiply | Đưa schedule lên cùng device hoặc lấy tensor đúng device |
| So U-Net và DiT theo số epochs | Compute và số token/update không tương đương | Báo FLOPs, updates, latency và memory |
| Thay backbone nhưng đổi cả sampler/loss | Không biết cải thiện đến từ đâu | Giữ noise schedule, target và evaluation protocol cố định |

## 15. Checklist trước khi huấn luyện

### 15.1. Kiểm tra input và output

- [ ] Input noisy tensor có shape đúng với data/latent representation.
- [ ] Timestep có một giá trị cho mỗi mẫu trong batch.
- [ ] Timestep embedding có đúng hidden dimension.
- [ ] Condition batch được căn chỉnh với mẫu tương ứng.
- [ ] Output shape khớp epsilon/\(x_0\)/velocity target.
- [ ] Learned variance head, nếu có, được tách theo đúng convention.

### 15.2. Kiểm tra U-Net

- [ ] Mỗi downsample có level tương ứng trong upsample path.
- [ ] Skip tensors cùng spatial resolution trước concatenate/add.
- [ ] Channel dimensions khớp sau khi ghép skip.
- [ ] GroupNorm groups chia hết channel dimensions.
- [ ] Attention chỉ đặt ở resolutions phù hợp ngân sách.

### 15.3. Kiểm tra Transformer/DiT

- [ ] Height/width chia hết patch size hoặc có padding/cropping rõ ràng.
- [ ] Positional encoding khớp số tokens.
- [ ] Attention mask (nếu có) đúng với modality/causal constraints.
- [ ] Condition modulation có đúng shape theo batch và hidden dimension.
- [ ] Final projection xuất đúng \(p^2C_{\mathrm{out}}\) mỗi token.
- [ ] Patchify/unpatchify round-trip bảo toàn tensor.

## 16. Bài tập tự luyện

**Câu 1 — Vai trò denoiser.** Một diffusion denoiser nhận những đầu vào nào? Vì sao timestep là thông tin cần thiết?

**Câu 2 — U-Net.** Mô tả down path, bottleneck, up path và vai trò của skip connections.

**Câu 3 — FiLM.** Với \(h\) là normalized feature và condition embedding \(e_t\), viết công thức scale-shift conditioning và giải thích hai tham số scale/shift.

**Câu 4 — Attention cost.** Một latent tensor có kích thước \(64\times64\). Tính số tokens và số cặp attention \(N^2\) khi patch size lần lượt là 2 và 4.

**Câu 5 — DiT.** Patch embedding biến ảnh/latent thành tokens như thế nào? Vì sao cần positional encoding?

**Câu 6 — adaLN-Zero.** Condition vector tạo những modulation nào trong một DiT block? Vì sao zero initialization của gates hữu ích?

**Câu 7 — Output target.** Nếu latent có 4 channels và model dự đoán epsilon, output head thường có bao nhiêu channels? Điều gì thay đổi nếu model dự đoán thêm variance theo head có 2 phần bằng nhau?

**Câu 8 — Kiến trúc.** Với ảnh độ phân giải cao, batch nhỏ và compute hạn chế, hãy nêu lý do có thể bắt đầu từ U-Net và đặt attention ở bottleneck.

**Câu 9 — Modality.** Nêu một thay đổi cần thiết khi chuyển U-Net từ ảnh 2D sang chuỗi thời gian 1D hoặc video.

**Câu 10 — So sánh thực nghiệm.** Để so U-Net với DiT công bằng, hãy nêu ít nhất năm yếu tố cần giữ cố định hoặc báo cáo.

### Đáp án tự đối chiếu

1. Denoiser nhận noisy state \(x_t\), timestep \(t\), và condition \(c\) nếu có. Cùng một noisy representation ở noise level khác nhau cần phép khử nhiễu khác nhau, nên mạng phải biết \(t\).
2. Down path giảm resolution và tăng channels; bottleneck tổng hợp ngữ cảnh rộng; up path phục hồi resolution; skip connections chuyển chi tiết encoder sang decoder để giữ thông tin không gian.
3. \(\operatorname{FiLM}(h,e_t)=(1+\gamma(e_t))\odot h+\beta(e_t)\). Scale điều chỉnh biên độ từng channel, shift điều chỉnh độ lệch.
4. Patch 2: \(N=(64/2)^2=1024\), \(N^2=1.048.576\). Patch 4: \(N=(64/4)^2=256\), \(N^2=65.536\).
5. Chia thành patch, flatten và linear-project mỗi patch thành token embedding. Positional encoding cho biết vị trí/quan hệ không gian vì self-attention không tự mã hóa thứ tự vị trí.
6. Shift, scale và gate cho attention; shift, scale và gate cho MLP. Zero gates làm nhánh residual ban đầu gần identity, giúp block khởi đầu ổn định.
7. Epsilon prediction trên latent 4 channels thường xuất 4 channels. Nếu head dự đoán thêm variance với hai phần bằng nhau, tổng output thường là 8 channels; cách tách và diễn giải phụ thuộc sampler/model convention.
8. U-Net tận dụng convolution/locality, multi-scale processing và skip connections; attention tại bottleneck có token count thấp hơn nên kiểm soát memory tốt hơn so với full-resolution attention.
9. Chuỗi thời gian dùng Conv1D và down/up-sampling theo trục thời gian, đồng thời dùng mask causal nếu dự đoán tương lai. Video có thể cần 3D convolution hoặc spatial-temporal attention và positional encoding theo thời gian.
10. Giữ dataset/split, preprocessing, noise schedule, prediction target, timestep sampling, optimizer/training budget và sampler/evaluation steps; đồng thời báo FLOPs, parameter count, peak memory và latency.

## Ghi nhớ

- Denoiser nhận noisy state, timestep và condition; output phải khớp prediction parameterization.
- U-Net dùng down path, bottleneck, up path và skip connections để kết hợp multi-scale context với chi tiết không gian.
- Residual blocks thường đưa timestep qua additive embedding hoặc FiLM scale-shift; GroupNorm và SiLU là lựa chọn phổ biến.
- Self-attention/cross-attention có thể được đặt tại một số U-Net resolutions để kết hợp thông tin toàn cục và condition tokens.
- DiT patchify input thành tokens, thêm positional information, chạy Transformer blocks và unpatchify output.
- adaLN/adaLN-Zero điều kiện hóa Transformer bằng timestep/class embedding; cross-attention phù hợp với sequence conditions như text.
- Attention toàn cục có chi phí bậc hai theo token count; patch size và latent resolution ảnh hưởng lớn đến memory/compute.
- U-Net, DiT và hybrid architectures có trade-off khác nhau; lựa chọn phụ thuộc modality, data scale, detail fidelity và inference budget.
- Output channels phụ thuộc target epsilon/\(x_0\)/velocity và learned variance convention; training target phải khớp sampler.
- So sánh kiến trúc cần giữ diffusion objective và evaluation protocol nhất quán, đồng thời báo compute, memory và latency.

U-Net và Transformer là hai cách tổ chức biểu diễn cho cùng nhiệm vụ khử nhiễu. U-Net khai thác cấu trúc nhiều độ phân giải và chi tiết cục bộ; DiT khai thác token interactions và attention toàn cục. Khi thiết kế denoiser trong **AI_DEEP_LEARNING**, hãy bắt đầu từ modality, noise parameterization, timestep/condition pathway và ngân sách thực thi, rồi chọn backbone phù hợp và xác minh bằng thí nghiệm có kiểm soát.
