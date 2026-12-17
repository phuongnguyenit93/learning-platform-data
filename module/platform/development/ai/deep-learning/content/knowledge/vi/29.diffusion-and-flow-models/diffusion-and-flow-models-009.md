# Ứng dụng inpainting, phục hồi và biến đổi dữ liệu có điều kiện

Mô hình sinh có điều kiện học cách tạo hoặc khôi phục dữ liệu khi đã biết một phần thông tin về kết quả mong muốn. Trong **inpainting**, mô hình điền phần bị khuyết nhưng giữ nguyên vùng quan sát. Trong **phục hồi dữ liệu**, mô hình suy ra tín hiệu sạch từ quan sát bị nhiễu, mờ, giảm độ phân giải hoặc biến dạng. Trong **biến đổi có điều kiện**, mô hình tạo một đầu ra mới dựa trên ảnh nguồn, văn bản, nhãn, tín hiệu phụ hoặc ràng buộc vật lý.

Diffusion models giải quyết các tác vụ này bằng cách học quá trình khử nhiễu có điều kiện qua nhiều bước. Flow models có thể thực hiện biến đổi khả nghịch với likelihood tường minh, hoặc học một trường vận tốc để vận chuyển phân phối noise thành phân phối dữ liệu. Các họ mô hình có cách biểu diễn xác suất, chi phí lấy mẫu và đặc tính ràng buộc khác nhau.

Bài học tập trung vào việc mô hình hóa bài toán phục hồi, đưa điều kiện vào mạng, bảo toàn dữ liệu đã quan sát, kiểm soát hallucination, đánh giá chất lượng và chọn kiến trúc phù hợp. Một đầu ra trông tự nhiên chưa chắc là khôi phục đúng tín hiệu gốc; đặc biệt với bài toán thiếu thông tin, mô hình sinh có thể tạo chi tiết hợp lý nhưng không được dữ liệu quan sát xác định.

Bài học thuộc chương **Mô hình khuếch tán** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc cốt lõi:** Mô hình sinh cung cấp prior về dữ liệu có khả năng xảy ra; phép đo và điều kiện cung cấp bằng chứng về mẫu cụ thể cần khôi phục. Hệ thống tốt phải cân bằng tính hợp lý của mẫu sinh với độ nhất quán của quan sát.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả inpainting, denoising, super-resolution, deblurring và conditional transformation.
2. Viết bài toán inverse problem dưới dạng \(y=A(x)+n\).
3. Phân biệt prior sinh dữ liệu, likelihood quan sát và posterior cần suy luận.
4. Giải thích forward/reverse process của DDPM và vai trò của DDIM sampling.
5. Đưa điều kiện vào diffusion U-Net bằng concatenation, cross-attention và modulation.
6. Phân biệt classifier guidance, classifier-free guidance và likelihood/data-consistency guidance.
7. Xây dựng mask convention rõ ràng cho inpainting và bảo toàn vùng đã biết.
8. Huấn luyện noise predictor có điều kiện trên vùng khuyết.
9. Viết sampler DDIM inpainting minh họa với hard data consistency.
10. Mô hình hóa các tác vụ phục hồi bằng degradation operator và paired/unpaired data.
11. Phân biệt conditional normalizing flows với flow matching/rectified flows.
12. Xây dựng objective flow matching và tích phân ODE để sinh dữ liệu.
13. Đánh giá bằng PSNR, SSIM, LPIPS, FID và measurement consistency đúng ngữ cảnh.
14. Nhận diện hallucination, over-smoothing, mask leakage và guidance quá mạnh.
15. Thiết kế thí nghiệm tránh leakage, kiểm tra uncertainty và khả năng tổng quát hóa.

## 2. Các tác vụ có điều kiện

### 2.1. Inpainting

Inpainting khôi phục vùng thiếu trong một dữ liệu có phần quan sát được. Với ảnh, vùng thiếu có thể là một mask bất quy tắc, một vật thể cần xóa hoặc vùng bị che. Với âm thanh, có thể là đoạn tín hiệu bị mất; với chuỗi thời gian, đó là khoảng thời gian cảm biến ngừng ghi.

Đầu vào thường gồm dữ liệu quan sát được, mask cho biết vị trí đã biết/chưa biết và điều kiện phụ như prompt, class, metadata hoặc context lân cận. Đầu ra phải nhất quán với phần đã biết và hợp lý ở phần bị khuyết.

### 2.2. Denoising

Denoising khôi phục tín hiệu sạch \(x\) từ quan sát:

\[
y=x+n,
\]

trong đó n là noise. Noise có thể là Gaussian, Poisson, impulse, sensor noise hoặc hỗn hợp. Mô hình cần biết hoặc học đặc tính noise; nếu noise ở inference khác xa training corruption, chất lượng có thể giảm mạnh.

### 2.3. Super-resolution

Super-resolution suy ra ảnh độ phân giải cao x từ ảnh độ phân giải thấp y:

\[
y=\mathcal D(x)+n,
\]

trong đó \(\mathcal D\) là phép downsample/blur. Bài toán thiếu thông tin tần số cao, nên có nhiều ảnh high-resolution khác nhau có thể tạo ra cùng một quan sát low-resolution.

Mô hình sinh có thể tạo texture sắc nét, nhưng texture đó có thể là chi tiết suy đoán. Cần phân biệt perceptual realism với pixel-level fidelity.

### 2.4. Deblurring và deconvolution

Một ảnh bị mờ thường có dạng:

\[
y=k*x+n,
\]

với k là blur kernel và * là convolution. Deblurring cần khôi phục biên và chi tiết đã bị suy giảm. Nếu kernel không biết, đây là blind deblurring; mô hình phải ước lượng cả ảnh sạch và một phần thông tin về degradation.

### 2.5. Colorization

Colorization tạo thông tin màu từ ảnh grayscale. Nhiều cách tô màu có thể phù hợp với cùng ảnh xám. Mô hình nên thể hiện tính đa dạng hoặc uncertainty khi dữ liệu không xác định màu gốc.

### 2.6. Conditional transformation

Một mô hình có thể biến đổi dữ liệu theo điều kiện:

- Ảnh ban ngày thành ban đêm;
- Ảnh nguồn sang phong cách/miền khác;
- Chuyển tư thế hoặc thuộc tính có điều kiện;
- Chuyển lời nói giữa điều kiện giọng/miền;
- Sinh chuỗi thời gian theo lịch, trạng thái hoặc biến ngoại sinh;
- Sinh dữ liệu đồ thị theo thuộc tính hoặc ràng buộc.

Với paired data, mô hình học ánh xạ có giám sát. Với unpaired data, cần objective bổ sung như cycle consistency, domain alignment hoặc condition supervision; không thể mặc định hai miền có correspondence một-một.

## 3. Inverse problem và posterior có điều kiện

### 3.1. Mô hình quan sát

Một cách viết tổng quát:

\[
y=A(x)+n,
\]

trong đó x là dữ liệu sạch cần khôi phục, A là forward/degradation operator, y là quan sát và n là noise.

| Tác vụ | \(A(x)\) |
|---|---|
| Inpainting | Giữ các vị trí không bị mask |
| Denoising | Identity operator |
| Super-resolution | Blur/downsample |
| Deblurring | Convolution với blur kernel |
| Colorization | Chuyển RGB sang grayscale/luminance |
| Compressed sensing | Chiếu lên một tập phép đo tuyến tính |

### 3.2. Likelihood quan sát

Nếu noise Gaussian:

\[
p(y\mid x)
\propto
\exp\left(
-\frac{1}{2\sigma_n^2}\|A(x)-y\|_2^2
\right).
\]

Nếu noise Poisson hoặc noise khác, likelihood phải thay đổi tương ứng. Giả định noise quyết định mức độ mà mô hình tin vào phép đo.

### 3.3. Prior sinh dữ liệu

Diffusion/flow model học một prior \(p_\theta(x)\) hoặc một phân phối có điều kiện. Posterior cần suy luận là:

\[
p(x\mid y)
\propto p(y\mid x)p_\theta(x).
\]

Likelihood khuyến khích khớp quan sát; prior khuyến khích kết quả nằm trong vùng dữ liệu tự nhiên. Khi inverse problem không xác định duy nhất, posterior có thể đa đỉnh: nhiều kết quả khác nhau cùng phù hợp phép đo.

### 3.4. Vì sao chỉ tối ưu sai số đo là chưa đủ?

Với super-resolution, nhiều ảnh sắc nét khác nhau có thể downsample thành cùng ảnh low-resolution. Chỉ giảm \(\|A(x)-y\|\) có thể tạo nghiệm không tự nhiên. Prior học được bổ sung cấu trúc dữ liệu, nhưng prior quá mạnh có thể tạo chi tiết đẹp mà không có bằng chứng trong quan sát.

Do đó, cần đo cả data consistency lẫn perceptual plausibility.

## 4. Diffusion model: forward và reverse process

### 4.1. Forward noising

DDPM thêm Gaussian noise dần vào dữ liệu sạch:

\[
q(x_t\mid x_{t-1})
=
\mathcal N(\sqrt{\alpha_t}x_{t-1},\beta_t I),
\qquad \alpha_t=1-\beta_t.
\]

Đặt:

\[
\bar\alpha_t=\prod_{s=1}^{t}\alpha_s.
\]

Có thể lấy trực tiếp một noisy sample từ x0:

\[
x_t=\sqrt{\bar\alpha_t}x_0+
\sqrt{1-\bar\alpha_t}\epsilon,
\quad \epsilon\sim\mathcal N(0,I).
\]

Khi t lớn, x_t tiến gần Gaussian noise nếu schedule đủ dài và được thiết kế phù hợp.

### 4.2. Reverse denoising

Mạng học dự đoán noise:

\[
\epsilon_\theta(x_t,t,c),
\]

trong đó c là điều kiện. Objective noise prediction cơ bản:

\[
\mathcal L_{\mathrm{diff}}=
\mathbb E_{x_0,t,\epsilon,c}
\left[
\|\epsilon-\epsilon_\theta(x_t,t,c)\|_2^2
\right].
\]

Từ noise prediction, sampler ước lượng x0 hoặc mean của reverse transition để đi từ noise về dữ liệu.

### 4.3. DDPM và DDIM

- **DDPM:** reverse process thường là stochastic Markov chain; mỗi bước có thể thêm noise.
- **DDIM:** tạo một họ sampler có thể deterministic khi \(\eta=0\), cho phép giảm số bước lấy mẫu và giữ một đường đi nhất quán từ noise tới sample.

DDIM ít bước thường nhanh hơn nhưng chất lượng phụ thuộc số bước, schedule và model. Không phải mọi sampler ít bước đều giữ chất lượng như sampling đầy đủ.

### 4.4. Điều kiện trong reverse process

Với bài toán có điều kiện, reverse model xấp xỉ:

\[
p_\theta(x_{t-1}\mid x_t,c)
\]

hoặc score:

\[
\nabla_{x_t}\log p_t(x_t\mid c).
\]

Điều kiện c có thể là ảnh quan sát, mask, văn bản, class label, low-resolution input hoặc các phép đo khác.

## 5. Cách đưa điều kiện vào diffusion network

### 5.1. Concatenation

Với inpainting, ghép các tensor theo channel:

\[
u_t=[x_t;\;M\odot x_{\mathrm{known}};\;M].
\]

Mạng nhận noisy image, phần ảnh đã biết và mask. Đây là cách trực tiếp và dễ triển khai. Mask cần được đưa rõ ràng vì giá trị zero trong ảnh có thể là pixel hợp lệ.

### 5.2. Cross-attention

Nếu condition là văn bản, feature sequence hoặc embedding có độ dài khác, cross-attention cho phép U-Net/Transformer query các condition tokens. Cách này phổ biến trong text-conditioned image generation.

### 5.3. FiLM/adaptive normalization

Condition embedding điều chỉnh feature map qua scale/shift:

\[
h'=\gamma(c)\odot h+\beta(c).
\]

Cách này đưa condition vào nhiều tầng mạng mà không nhất thiết nối trực tiếp tensor condition vào input.

### 5.4. Class/attribute embedding

Với nhãn rời rạc, embedding của class có thể cộng hoặc nối với timestep embedding. Với nhiều thuộc tính, có thể kết hợp các embedding hoặc dùng condition encoder.

### 5.5. Multi-condition

Một mô hình có thể nhận đồng thời noisy sample và timestep, masked observation, text prompt, class/attribute, metadata hoặc physical measurements. Cần xác định thứ tự, shape, normalization và cách dropout từng condition trong training.

## 6. Classifier guidance và classifier-free guidance

### 6.1. Classifier guidance

Một classifier học \(p_\psi(c\mid x_t)\) tại nhiều noise levels. Score có điều kiện được điều chỉnh theo gradient:

\[
s_{\mathrm{guided}}(x_t,t)
=
s_\theta(x_t,t)
+
w\nabla_{x_t}\log p_\psi(c\mid x_t).
\]

Hệ số w kiểm soát mức độ ưu tiên condition. Guidance quá mạnh có thể làm giảm diversity hoặc tạo artifact.

### 6.2. Classifier-free guidance (CFG)

CFG huấn luyện một diffusion model đôi khi nhận condition và đôi khi nhận null condition. Khi sampling:

\[
\epsilon_{\mathrm{CFG}}
=
\epsilon_\theta(x_t,t,\varnothing)
+
w\left[
\epsilon_\theta(x_t,t,c)
-\epsilon_\theta(x_t,t,\varnothing)
\right].
\]

- w=0: dùng dự đoán unconditional;
- w=1: dùng dự đoán conditional thông thường;
- w lớn hơn 1: khuếch đại khác biệt conditional-unconditional.

CFG dễ tích hợp vì không cần classifier riêng. Đổi lại, thường cần hai forward predictions hoặc một batch ghép, và guidance mạnh có thể đánh đổi diversity/faithfulness với độ bám điều kiện.

### 6.3. Guidance không thay thế data consistency

CFG làm mẫu bám condition đã học nhưng không đảm bảo thỏa phép đo tuyến tính hay giữ pixel quan sát chính xác. Với inverse problem, cần thêm likelihood guidance, projection hoặc hard overwrite phù hợp.

## 7. Inpainting: mask, điều kiện và bảo toàn vùng đã biết

### 7.1. Quy ước mask

Trong bài này, dùng:

\[
M_i=1 \text{ nếu vị trí đã biết},\qquad
M_i=0 \text{ nếu vị trí cần điền}.
\]

Ảnh quan sát được:

\[
x_{\mathrm{obs}}=M\odot x_0.
\]

Mask được broadcast qua channel. Nếu codebase dùng quy ước ngược (1 là vùng thiếu), phải chuyển đổi rõ ràng; nhầm convention làm mô hình điền sai vùng.

### 7.2. Training với random masks

Một batch training:

1. Lấy ảnh sạch x0;
2. Sinh mask M;
3. Tạo masked image \(M\odot x_0\);
4. Lấy timestep t và noise epsilon;
5. Tạo \(x_t\);
6. Dự đoán epsilon với điều kiện masked image và mask;
7. Tính loss, có thể tập trung vào vùng thiếu.

Một objective vùng thiếu:

\[
\mathcal L_{\mathrm{unknown}}=
\frac{
\|(1-M)\odot(\epsilon-\epsilon_\theta)\|_2^2
}{
\|(1-M)\|_1\cdot C+\varepsilon
}.
\]

Cũng có thể thêm loss ở vùng đã biết hoặc boundary để tăng tính liên tục. Nếu chỉ train mask hình chữ nhật nhưng inference dùng mask tùy ý, domain shift của mask có thể làm giảm chất lượng.

### 7.3. Các loại mask

- Rectangle masks;
- Brush/free-form masks;
- Random block masks;
- Object-shaped masks;
- Text/semantic masks;
- Missing spans trong chuỗi thời gian hoặc âm thanh.

Mask training nên đại diện cho loại vùng thiếu ở inference. Cần cân bằng kích thước, vị trí và hình dạng; mask quá nhỏ hoặc quá đơn giản không dạy được mô hình phục hồi lỗ lớn.

### 7.4. Boundary consistency

Vùng điền có thể có màu, texture hoặc cấu trúc lệch khỏi biên quan sát. Có thể đánh giá riêng boundary ring, dùng loss gradient/edge hoặc multi-scale conditioning. Nhưng không ép pixel boundary quá mạnh nếu ground truth có chuyển tiếp tự nhiên.

## 8. Inpainting sampling với hard data consistency

Một cách trực quan là ở mỗi noise level, thay vùng đã biết bằng phiên bản đã được forward-noise của dữ liệu gốc tại đúng mức nhiễu. Phần thiếu được cập nhật bởi reverse model.

Tại timestep t:

\[
x_t^{\mathrm{known}}
=
\sqrt{\bar\alpha_t}x_{\mathrm{known}}
+
\sqrt{1-\bar\alpha_t}\epsilon_{\mathrm{known}}.
\]

Ghép:

\[
x_t\leftarrow
M\odot x_t^{\mathrm{known}}
+(1-M)\odot x_t^{\mathrm{generated}}.
\]

Ở cuối quá trình, vùng đã biết được thay bằng giá trị quan sát chính xác.

### 8.1. Vì sao phải match noise level?

Nếu chèn pixel sạch trực tiếp vào vùng đã biết trong khi vùng còn lại đang ở mức noise cao, mạng thấy một trạng thái không giống phân phối training. Forward-noise vùng đã biết giúp các vùng có cùng noise level trong reverse trajectory.

### 8.2. RePaint và resampling

RePaint là một hướng inpainting diffusion dùng quá trình resampling/jump để cải thiện tương tác giữa vùng biết và vùng cần điền. Ý tưởng là không chỉ chạy một chiều từ noise tới clean mà có thể thêm noise trở lại ở một số bước để các vùng hòa hợp hơn. Cơ chế này tăng compute và cần chọn jump schedule.

### 8.3. Hard overwrite, soft guidance và projection

- **Hard overwrite:** ép vùng biết khớp quan sát theo từng bước.
- **Soft guidance:** thêm gradient từ likelihood/measurement consistency.
- **Projection:** sau bước sinh, chiếu kết quả về tập thỏa ràng buộc.

Hard overwrite phù hợp khi quan sát được tin cậy tuyệt đối, như pixel không bị che. Nếu quan sát cũng nhiễu, cần likelihood mềm thay vì giữ nguyên từng pixel.

## 9. PyTorch — diffusion training loss cho inpainting

Ví dụ giả định ảnh x0 có shape (B, C, H, W), mask có shape (B, 1, H, W) và mask bằng 1 ở vùng đã biết. Model nhận concatenation của noisy image, masked image và mask.

~~~python
import torch
import torch.nn.functional as F

def extract_schedule(values, timesteps, x):
    # values: (T,), timesteps: (B,), x: (B, C, H, W)
    selected = values.to(x.device).gather(0, timesteps)
    return selected.view(x.size(0), *([1] * (x.ndim - 1)))


def q_sample(x0, timesteps, noise, alpha_bar):
    a_bar = extract_schedule(alpha_bar, timesteps, x0)
    return a_bar.sqrt() * x0 + (1.0 - a_bar).sqrt() * noise


def inpainting_diffusion_loss(
    model,
    x0,
    mask,
    alpha_bar,
    condition=None,
):
    batch_size = x0.size(0)
    device = x0.device
    total_steps = alpha_bar.numel()

    # Mask convention: 1 = known, 0 = missing.
    mask = mask.to(device=device, dtype=x0.dtype)
    noise = torch.randn_like(x0)
    timesteps = torch.randint(
        0, total_steps, (batch_size,), device=device
    )
    x_t = q_sample(x0, timesteps, noise, alpha_bar)

    masked_observation = x0 * mask
    model_input = torch.cat(
        [x_t, masked_observation, mask],
        dim=1,
    )
    predicted_noise = model(model_input, timesteps, condition)

    unknown_mask = (1.0 - mask).expand_as(predicted_noise)
    squared_error = (predicted_noise - noise).pow(2) * unknown_mask
    denominator = unknown_mask.sum().clamp_min(1.0)

    return squared_error.sum() / denominator
~~~

alpha_bar là cumulative product \(\bar\alpha_t\) được tạo từ beta schedule. Model signature trong ví dụ là model(model_input, timesteps, condition); nếu không dùng condition phụ, có thể bỏ tham số đó. Loss được chuẩn hóa theo số phần tử chưa biết, giúp ít phụ thuộc kích thước mask hơn.

### 9.1. Vì sao không tính loss chỉ trên masked image?

Model cần biết cả noisy full context, masked observation và vị trí thiếu. Nếu chỉ đưa masked image mà không có mask, pixel zero có thể bị hiểu nhầm là giá trị thật. Mask tường minh cho biết nơi nào cần suy luận.

## 10. PyTorch — DDIM inpainting với vùng đã biết được giữ nhất quán

Đoạn code dưới đây minh họa sampler DDIM deterministic (\(\eta=0\)) với hard data consistency. Cùng một known_noise tạo đường forward-noise nhất quán cho vùng đã biết. predict_eps là callback gọi model đã huấn luyện; sampler dùng lịch timestep giảm dần.

~~~python
import torch

@torch.no_grad()
def ddim_inpaint(
    predict_eps,
    known,
    mask,
    alpha_bar,
    condition=None,
    num_steps=None,
    clip_denoised=True,
):
    """
    known: (B, C, H, W), clean observed image.
    mask:  1 at known pixels, 0 at missing pixels.
    alpha_bar: cumulative alpha schedule, shape (T,).
    predict_eps(model_input, t_batch, condition) -> predicted noise.
    """
    device = known.device
    dtype = known.dtype
    batch_size = known.size(0)
    alpha_bar = alpha_bar.to(device=device, dtype=dtype)
    mask = mask.to(device=device, dtype=dtype)

    total_steps = alpha_bar.numel()
    if num_steps is None:
        num_steps = total_steps
    num_steps = min(num_steps, total_steps)

    times = torch.linspace(
        total_steps - 1, 0, steps=num_steps, device=device
    ).round().long()

    x = torch.randn_like(known)
    known_noise = torch.randn_like(known)

    for index, t_value in enumerate(times):
        t = int(t_value.item())
        prev_t = int(times[index + 1].item()) if index + 1 < len(times) else -1

        a_t = alpha_bar[t]
        known_t = (
            a_t.sqrt() * known
            + (1.0 - a_t).sqrt() * known_noise
        )
        x = mask * known_t + (1.0 - mask) * x

        t_batch = torch.full(
            (batch_size,), t, device=device, dtype=torch.long
        )
        model_input = torch.cat(
            [x, known * mask, mask],
            dim=1,
        )
        eps = predict_eps(model_input, t_batch, condition)

        x0_pred = (
            x - (1.0 - a_t).sqrt() * eps
        ) / a_t.sqrt().clamp_min(1e-8)

        if clip_denoised:
            x0_pred = x0_pred.clamp(-1.0, 1.0)

        a_prev = (
            alpha_bar[prev_t]
            if prev_t >= 0
            else torch.ones((), device=device, dtype=dtype)
        )
        x_prev = (
            a_prev.sqrt() * x0_pred
            + (1.0 - a_prev).sqrt() * eps
        )

        if prev_t >= 0:
            known_prev = (
                a_prev.sqrt() * known
                + (1.0 - a_prev).sqrt() * known_noise
            )
        else:
            known_prev = known

        x = mask * known_prev + (1.0 - mask) * x_prev

    # Exact preservation of observed pixels at final output.
    return mask * known + (1.0 - mask) * x
~~~

Sampler này là một minh họa DDIM hard-clamping, không phải triển khai đầy đủ mọi biến thể RePaint hay posterior sampling. Nó giả định known và model output cùng normalization, alpha schedule hợp lệ, mask nhị phân/broadcast được và predict_eps tương ứng với kiến trúc đã train. Nếu quan sát bị nhiễu, hard overwrite có thể giữ luôn noise; khi đó nên dùng soft likelihood guidance hoặc mô hình hóa noise của phép đo.

## 11. Phục hồi dữ liệu bằng diffusion posterior guidance

### 11.1. Posterior sampling

Với observation y, mục tiêu là lấy mẫu từ:

\[
p(x\mid y)\propto p(y\mid x)p_\theta(x).
\]

Score posterior có trực giác:

\[
\nabla_x\log p(x\mid y)
=
\nabla_x\log p_\theta(x)
+
\nabla_x\log p(y\mid x).
\]

Thành phần đầu là prior score từ diffusion; thành phần sau là likelihood gradient từ phép đo. Trong thực tế, diffusion state là noisy x_t, nên tính likelihood gradient đúng theo noise level đòi hỏi xấp xỉ hoặc phương pháp suy luận chuyên biệt.

### 11.2. Diffusion Posterior Sampling

DPS là một họ phương pháp sử dụng ước lượng clean sample từ noisy state rồi đánh giá data likelihood để tạo guidance. Nó cho phép dùng diffusion prior với nhiều degradation operators, kể cả khi không huấn luyện một conditional model riêng cho từng operator.

Chất lượng phụ thuộc likelihood approximation, noise level, step size và độ chính xác của clean estimate. Không được hiểu gradient likelihood đơn giản trên x_t là posterior gradient chính xác trong mọi trường hợp.

### 11.3. Data consistency projection

Nếu A tuyến tính và observation noise Gaussian, có thể sau một bước sinh tìm nghiệm gần proposal \(\tilde x\) nhưng khớp phép đo:

\[
x^*=
\arg\min_x
\frac12\|x-\tilde x\|_2^2
+
\frac{\lambda}{2}\|Ax-y\|_2^2.
\]

Nghiệm thỏa:

\[
(I+\lambda A^\top A)x^*
=
\tilde x+\lambda A^\top y.
\]

Với mask operator, phép chiếu có thể đơn giản là thay các pixel đã biết. Với super-resolution hoặc deblurring, projection có thể cần giải hệ tuyến tính hoặc dùng bước gradient.

### 11.4. Plug-and-play và unrolled methods

Một hướng khác xen kẽ data-consistency step với denoiser/prior network. Unrolled networks biến các bước tối ưu thành layer có thể học; plug-and-play dùng denoiser đã huấn luyện như một prior operator. Các phương pháp này cần kiểm tra tính ổn định và sự phù hợp giữa denoiser với noise level.

## 12. Các tác vụ phục hồi và cách thiết kế điều kiện

| Tác vụ | Điều kiện đầu vào | Ràng buộc chính | Rủi ro |
|---|---|---|---|
| Inpainting | Masked sample + mask | Giữ vùng quan sát | Nội dung điền không đúng lịch sử |
| Denoising | Noisy observation | Khớp observation trong noise model | Over-smoothing hoặc giữ noise |
| Super-resolution | Low-resolution image | Downsample output khớp input | Hallucinated texture |
| Deblurring | Blurred image/kernel | Blur lại output phải gần observation | Sai kernel, ringing |
| Colorization | Grayscale/luminance | Giữ cấu trúc luminance | Màu hợp lý nhưng sai màu gốc |
| Image-to-image | Source image + condition | Bảo toàn thuộc tính cần giữ | Thay đổi cấu trúc không mong muốn |
| Audio restoration | Noisy/masked spectrogram hoặc waveform | Khớp timing/phase/measurement | Artifact âm thanh |
| Time-series imputation | Observed values + missing mask | Giữ giá trị đã đo | Tạo xu hướng giả |

### 12.1. Denoising

Có thể train conditional diffusion trên cặp clean/noisy. Mô hình nhận noisy observation và noisy diffusion state; objective dự đoán noise của diffusion corruption. Cần tách noise corruption dùng trong diffusion với noise degradation của dữ liệu đầu vào.

### 12.2. Super-resolution

Condition low-resolution có thể được encode bằng CNN và đưa qua cross-attention hoặc concatenation sau upsampling. Thêm data consistency bằng downsample ảnh sinh và so với ảnh low-resolution. Nếu downsampling operator không khớp camera/degradation thật, ràng buộc có thể gây artifact.

### 12.3. Deblurring

Nếu blur kernel đã biết, có thể cung cấp kernel hoặc embedding kernel cho model. Nếu chưa biết, mô hình hóa kernel như latent/condition hoặc dùng blind restoration architecture. Đánh giá trên nhiều kernel, motion blur và out-of-distribution blur.

### 12.4. Colorization

Mô hình học phân phối màu có điều kiện theo grayscale. Với vùng màu không xác định, nhiều kết quả có thể đều hợp lý. Có thể sinh nhiều candidates và đánh giá diversity/semantic consistency, thay vì giả định một output duy nhất là ground truth.

## 13. Conditional transformation: paired và unpaired data

### 13.1. Paired supervision

Paired dataset có cặp (x_source, x_target). Conditional diffusion có thể forward-noise target và train noise predictor nhận source/condition:

\[
\epsilon_\theta(x_t,t,c_{\mathrm{source}}).
\]

Ưu điểm là objective rõ và correspondence trực tiếp. Hạn chế là cần cặp dữ liệu đồng bộ, căn chỉnh tốt và đa dạng đủ.

### 13.2. Unpaired supervision

Unpaired data chỉ có samples ở hai miền, không có cặp tương ứng. Cần thêm mục tiêu như cycle consistency, domain classifier, contrastive alignment hoặc weak condition. Những mục tiêu này đưa thêm giả định và có thể không xác định duy nhất ánh xạ.

### 13.3. Instruction/text-conditioned editing

Condition có thể là mô tả ngôn ngữ về thay đổi cần thực hiện. Cross-attention liên kết text tokens với feature maps. Cần bảo toàn nội dung không được yêu cầu thay đổi; đánh giá semantic adherence cùng source preservation.

### 13.4. Identity/source preservation

Có thể dùng loss hoặc metric trên vùng/thuộc tính phải giữ, ví dụ structure, edge, identity embedding hoặc measurement consistency. Cần xác định trước thuộc tính nào bất biến và thuộc tính nào được phép thay đổi; nếu không, mô hình có thể thay đổi identity, hình dạng hoặc cấu trúc không mong muốn.

## 14. Latent diffusion cho phục hồi và editing

Latent diffusion mã hóa dữ liệu x thành latent representation \(z=E(x)\), thực hiện diffusion trong latent space, rồi decode bằng \(D(z)\).

Ưu điểm:

- Giảm spatial/temporal dimension và compute;
- Có thể dùng U-Net/Transformer hiệu quả hơn;
- Dễ tích hợp cross-attention condition.

Hạn chế:

- Autoencoder latent có thể mất chi tiết nhỏ;
- Reconstruction decoder có thể làm sai vùng quan sát;
- Hard pixel consistency trong latent space không tương đương hard pixel consistency trong image space.

Với inpainting, một số hệ thống kết hợp masked latent, mask embedding và image-space compositing cuối. Nếu cần giữ pixel chính xác, nên kiểm tra sau decode và thay lại vùng quan sát ở image space.

## 15. Flow models: hai cách dùng thuật ngữ

Trong học sâu, “flow model” thường chỉ hai họ liên quan nhưng khác nhau:

1. **Normalizing flows:** chuỗi biến đổi khả nghịch, cho phép tính likelihood tường minh qua Jacobian determinant.
2. **Flow matching/rectified flows:** học trường vận tốc liên tục để vận chuyển phân phối nguồn (thường là noise) sang phân phối dữ liệu bằng ODE.

Cả hai có thể hỗ trợ generation có điều kiện, nhưng objective, kiến trúc và cách lấy mẫu khác nhau.

## 16. Conditional normalizing flows

### 16.1. Biến đổi khả nghịch

Normalizing flow định nghĩa:

\[
z=f_\theta(x),\qquad x=f_\theta^{-1}(z).
\]

Nếu f khả nghịch và hai phía có cùng số chiều:

\[
\log p_X(x)
=
\log p_Z(f_\theta(x))
+
\log\left|\det J_{f_\theta}(x)\right|.
\]

Jacobian determinant điều chỉnh mật độ khi đổi biến. Đây là điểm khác biệt quan trọng so với GAN và diffusion thông thường: normalizing flow có likelihood chính xác theo mô hình.

### 16.2. Conditional flow

Với condition c:

\[
z=f_\theta(x;c),\qquad
x=f_\theta^{-1}(z;c).
\]

Có thể dùng condition để tạo posterior-like distribution cho missing values hoặc biến đổi từ source domain sang target domain. Khi inpainting, flow có thể mô hình hóa phân phối vùng thiếu có điều kiện theo vùng quan sát.

### 16.3. Invertible architecture

Các flow layer thường dùng coupling layers, autoregressive transforms, invertible 1x1 convolutions hoặc spline transforms. Thiết kế phải bảo đảm inverse và log-determinant tính được hiệu quả.

### 16.4. Ưu điểm và giới hạn

Ưu điểm: likelihood chính xác theo mô hình; mapping hai chiều giữa x và z; sampling/inference có thể hiệu quả với architecture thích hợp; conditional density modeling rõ ràng.

Giới hạn: biến đổi khả nghịch thường cần cùng số chiều hoặc augmentation phù hợp; Jacobian/log-determinant có thể tốn compute; kiến trúc invertible đặt ràng buộc lên cách thay đổi thông tin; likelihood cao không luôn đồng nghĩa perceptual quality hoặc downstream utility cao.

## 17. Flow matching và rectified flow

### 17.1. Trường vận tốc liên tục

Flow matching học một vector field:

\[
\frac{dx_t}{dt}=v_\theta(x_t,t,c),
\]

để biến đổi sample từ phân phối nguồn \(p_0\) sang phân phối đích \(p_1\). Thường chọn \(p_0\) là Gaussian noise và \(p_1\) là data distribution.

### 17.2. Đường nội suy thẳng

Một construction đơn giản lấy \(z\sim p_0\), \(x\sim p_{\mathrm{data}}\) và:

\[
x_t=(1-t)z+tx,\qquad t\in[0,1].
\]

Vận tốc mục tiêu của đường thẳng:

\[
u_t=x-z.
\]

Huấn luyện:

\[
\mathcal L_{\mathrm{FM}}
=
\mathbb E_{x,z,t,c}
\|v_\theta(x_t,t,c)-(x-z)\|_2^2.
\]

Trong conditional generation, x được lấy từ phân phối dữ liệu phù hợp condition c; mạng nhận c để học trường vận tốc có điều kiện.

### 17.3. Sampling bằng ODE

Bắt đầu \(x_0\sim p_0\), tích phân ODE từ t=0 đến t=1:

\[
x_1=x_0+\int_0^1v_\theta(x_t,t,c)\,dt.
\]

Có thể dùng Euler, Heun hoặc solver bậc cao. Số bước ít giúp tăng tốc nhưng có thể tăng sai số tích phân và giảm chất lượng.

### 17.4. Rectified flow

Rectified flow cố gắng học/điều chỉnh các đường vận chuyển đơn giản hơn, thường gần thẳng, để sampling bằng ODE hiệu quả. Chất lượng phụ thuộc cách ghép cặp source-target và quá trình rectification; không phải mọi flow matching model đều có đường đi hoàn toàn thẳng sau huấn luyện.

## 18. PyTorch — objective flow matching có điều kiện

Ví dụ dưới đây dùng ảnh/vector cùng shape. Condition là input phụ của model; với bài toán không điều kiện có thể bỏ nó.

~~~python
import torch
import torch.nn.functional as F

def flow_matching_loss(model, x_data, condition=None):
    batch_size = x_data.size(0)
    z = torch.randn_like(x_data)

    t = torch.rand(batch_size, device=x_data.device)
    t_view = t.view(
        batch_size, *([1] * (x_data.ndim - 1))
    )

    x_t = (1.0 - t_view) * z + t_view * x_data
    target_velocity = x_data - z

    predicted_velocity = model(x_t, t, condition)
    return F.mse_loss(predicted_velocity, target_velocity)
~~~

Objective này dùng đường nội suy thẳng và target velocity x-z. Model cần được huấn luyện trên condition đúng với tác vụ; nếu source-target pairing không phù hợp, field học được không biểu diễn phép biến đổi mong muốn.

### 18.1. Euler sampling

~~~python
@torch.no_grad()
def sample_flow(model, shape, device, condition=None, steps=50):
    x = torch.randn(shape, device=device)
    dt = 1.0 / steps

    model.eval()
    for index in range(steps):
        t_value = index / steps
        t = torch.full(
            (shape[0],), t_value, device=device
        )
        velocity = model(x, t, condition)
        x = x + dt * velocity

    return x
~~~

Euler là solver đơn giản bậc một. Có thể dùng Heun hoặc solver khác để giảm sai số với cùng số bước, nhưng cần đo compute và chất lượng trên validation. Với conditional inpainting, condition cần gồm masked observation và mask; nếu cần bảo toàn pixel tuyệt đối, thêm data-consistency projection theo thời gian hoặc compositing cuối.

## 19. So sánh diffusion, normalizing flow và flow matching

| Tiêu chí | Diffusion | Normalizing flow | Flow matching/rectified flow |
|---|---|---|---|
| Biểu diễn | Reverse denoising process/score | Invertible transformations | Continuous velocity field |
| Training objective | Noise/score/variational objectives | Exact log-likelihood | Velocity regression |
| Sampling | Nhiều reverse steps hoặc solver | Inverse flow | ODE integration |
| Likelihood | Thường bound/ODE estimate tùy formulation | Exact model likelihood | Không mặc định có exact likelihood |
| Conditional generation | Concatenation, cross-attention, guidance | Conditional invertible map | Conditional vector field |
| Điểm mạnh | Prior linh hoạt, chất lượng mẫu tốt | Density rõ, mapping hai chiều | Sampling có thể ít bước, objective trực tiếp |
| Hạn chế | Sampling có thể chậm; guidance cần tuning | Ràng buộc invertibility/Jacobian | Chất lượng phụ thuộc ODE solver và path design |

Không nên so sánh chỉ bằng số sampling steps. Một bước flow có thể tốn compute khác một bước diffusion; báo latency, FLOPs/memory và chất lượng trên cùng phần cứng.

## 20. Guidance, data consistency và bảo toàn nội dung

Một mô hình phục hồi có thể dùng nhiều loại tín hiệu:

- **Learned conditional prior:** condition đưa vào network;
- **Classifier/CFG:** tăng mức bám condition;
- **Likelihood guidance:** gradient của phép đo;
- **Projection:** ép kết quả về tập thỏa ràng buộc;
- **Pixel/feature preservation loss:** bảo toàn thuộc tính nguồn;
- **Post-compositing:** thay lại vùng được xác nhận chính xác.

### 20.1. Chọn mức cứng/mềm

Nếu pixel đã biết là chính xác, hard overwrite hợp lý. Nếu pixel có noise, hard overwrite sẽ giữ noise; soft likelihood phù hợp hơn. Nếu degradation operator không chính xác, data consistency quá mạnh có thể tạo artifact.

### 20.2. Trade-off guidance scale

Guidance thấp có thể tạo mẫu đa dạng nhưng chưa bám điều kiện. Guidance cao tăng độ bám nhưng có thể làm mất diversity, tạo texture quá sắc hoặc artifact. Tune trên validation bằng cả metric condition và perceptual quality.

### 20.3. Giữ source trong image editing

Với image-to-image, có thể dùng source preservation loss ở vùng không được phép thay đổi, mask-aware compositing hoặc feature consistency. Định nghĩa rõ vùng editable và vùng invariant; nếu không, mô hình có thể thay đổi identity, hình dạng hoặc cấu trúc không mong muốn.

## 21. Đánh giá chất lượng phục hồi

### 21.1. PSNR

Với ảnh reference x và output x_hat:

\[
MSE=\frac1N\|x-\hat x\|_2^2,
\qquad
PSNR=10\log_{10}\frac{MAX^2}{MSE}.
\]

PSNR cao hơn nghĩa là pixel error thấp hơn theo dynamic range MAX. Nó nhạy với alignment và không luôn phản ánh perceptual realism.

### 21.2. SSIM

SSIM so sánh luminance, contrast và structure giữa hai ảnh. SSIM cao hơn thường biểu thị cấu trúc tương đồng hơn, nhưng cũng phụ thuộc window size, channel handling và implementation.

### 21.3. LPIPS

LPIPS so sánh feature activations từ mạng perceptual. Nó phản ánh similarity trong feature space, có thể gần cảm nhận hơn pixel metrics trong một số trường hợp. Kết quả phụ thuộc backbone/preprocessing và không thay thế đánh giá domain-specific.

### 21.4. FID/KID

FID/KID đánh giá khoảng cách giữa phân phối feature của tập real và generated. Chúng hữu ích cho chất lượng phân phối, nhưng không đo trực tiếp việc một ảnh phục hồi cụ thể có khớp reference hay không.

### 21.5. Measurement consistency

Với inverse problem, tính:

\[
E_{\mathrm{data}}=\|A(\hat x)-y\|.
\]

Với inpainting hard mask, kiểm tra sai số trên vùng đã biết:

\[
E_{\mathrm{known}}=
\|M\odot(\hat x-x_{\mathrm{obs}})\|.
\]

Báo riêng sai số vùng thiếu và vùng đã biết. Metric toàn ảnh có thể che việc mô hình làm sai đúng vùng cần phục hồi.

### 21.6. Diversity và uncertainty

Khi posterior có nhiều nghiệm, sinh nhiều samples \(\hat x^{(1)},\ldots,\hat x^{(K)}\). Đo diversity trong vùng không xác định và kiểm tra các samples đều thỏa data consistency. Nếu cần một point estimate, chọn posterior mean/median hoặc decision rule theo chi phí ứng dụng, nhưng lưu uncertainty.

## 22. Đánh giá theo từng tác vụ

| Tác vụ | Metric quan trọng | Kiểm tra bổ sung |
|---|---|---|
| Inpainting | LPIPS/SSIM trên vùng thiếu | Boundary seam, known-region error |
| Denoising | PSNR/SSIM, perceptual metric | Residual noise, edge preservation |
| Super-resolution | PSNR/SSIM và perceptual metric | Downsample consistency, texture hallucination |
| Deblurring | PSNR/SSIM/LPIPS | Kernel consistency, ringing |
| Colorization | Perceptual/semantic metric | Luminance preservation, color diversity |
| Audio restoration | SI-SDR, PESQ/STOI tùy tác vụ | Listening test, phase/artifact |
| Time-series imputation | MAE/RMSE trên held-out values | Temporal coherence, interval coverage |

Metric phải khớp mục tiêu. Với colorization, pixel MSE có thể phạt một màu hợp lý nhưng khác màu ground truth; với super-resolution, perceptual metric có thể tốt dù pixel error cao hơn.

## 23. Hallucination và failure modes

### 23.1. Hallucinated details

Mô hình có thể tạo chi tiết hợp lý nhưng không có trong quan sát gốc. Đây là đặc tính của inverse problem không xác định duy nhất, không nhất thiết là lỗi code.

Trong ứng dụng cần độ trung thực cao, không trình bày chi tiết do mô hình sinh như bằng chứng quan sát được. Giữ original, restored output và uncertainty/metadata riêng.

### 23.2. Over-smoothing

Model có thể tạo output trung bình của nhiều khả năng, làm mất texture và biên. Nguyên nhân có thể do likelihood/objective thiên về pixel average, model capacity hoặc guidance/data mismatch.

### 23.3. Mask leakage

Mô hình có thể vô tình nhìn thấy target trong vùng mask do preprocessing, augmentation hoặc mask construction sai. Điều này tạo validation score lạc quan nhưng inference thực tế kém.

### 23.4. Boundary artifacts

Vùng điền có thể lệch màu/texture với vùng xung quanh. Cần đánh giá boundary ring và dùng context receptive field đủ lớn.

### 23.5. Over-conditioning

Condition quá mạnh có thể làm output ít đa dạng hoặc tạo artifact để bám prompt/measurement. Guidance scale, condition dropout và likelihood weight cần tune.

### 23.6. Under-conditioning

Mạng bỏ qua condition và sinh output trung bình theo prior. Kiểm tra bằng thay đổi condition trong khi giữ seed cố định; nếu output gần như không đổi, condition path có thể không được dùng.

### 23.7. Degradation mismatch

Nếu training chỉ dùng Gaussian noise nhưng deployment có Poisson, compression hoặc camera noise, model có thể phục hồi sai. Xây dựng degradation distribution đại diện và đánh giá out-of-distribution corruption.

### 23.8. Uncertainty không được calibration

Nhiều samples khác nhau cho thấy diversity nhưng không tự đảm bảo uncertainty calibrated. Nếu output có uncertainty map, kiểm tra coverage trên held-out reference và các mức noise/degradation.

## 24. Thiết kế dữ liệu và thí nghiệm

### 24.1. Paired data

Với restoration supervised, tạo cặp clean/degraded bằng operator đã biết hoặc thu thập đồng bộ. Đảm bảo alignment chính xác, cùng crop, scale, color space và timestamp.

### 24.2. Synthetic degradation

Synthetic noise/blur/downsampling cho phép kiểm soát và tạo nhiều cặp. Tuy nhiên, nếu degradation tổng hợp không khớp thực tế, model có thể học inverse operator sai. Dùng validation với corruption thực hoặc degradation holdout.

### 24.3. Split và leakage

- Chia train/validation/test theo nguồn ảnh, video, speaker, thiết bị hoặc phiên ghi;
- Không để crop từ cùng ảnh/video gốc xuất hiện ở nhiều split;
- Fit normalization và degradation parameters chỉ từ train nếu chúng được học;
- Giữ test cho đánh giá cuối;
- Với temporal data, chia theo thời gian trước khi tạo windows.

### 24.4. Mask distribution

Đánh giá trên nhiều loại mask, kích thước và vị trí. Không chọn mask test dựa vào kết quả mô hình. Báo metric theo diện tích mask và loại mask vì lỗ lớn thường khó hơn lỗ nhỏ.

### 24.5. Ablation

Có thể ablate:

1. Concatenation condition so với cross-attention;
2. Có/không có mask channel;
3. Hard data consistency so với soft guidance;
4. CFG scale;
5. Số diffusion/ODE steps;
6. Training mask distributions;
7. Latent diffusion so với pixel-space diffusion;
8. Degradation noise level;
9. Paired supervision so với weak/unpaired objectives;
10. Flow matching solver/order.

Giữ compute, seed, data split và metric protocol tương đương khi so sánh.

## 25. Triển khai và vận hành

Một pipeline thực tế cần ghi:

- Model/checkpoint version;
- Diffusion schedule hoặc flow solver;
- Sampling steps và guidance scale;
- Condition preprocessing;
- Mask convention và mask metadata;
- Degradation operator/measurement parameters;
- Normalization/dynamic range;
- Seed và số samples sinh;
- Data consistency residual;
- Latency, memory và throughput;
- Cách lưu original và restored output.

Với tác vụ cần kiểm toán, lưu cả observation, mask, condition, restored result và thông số sinh. Nếu người dùng có thể chỉnh mask/prompt, version hóa điều kiện để tái tạo kết quả.

## 26. Bài tập thực hành

### Bài 1 — Mô hình inverse problem

Một ảnh sạch x được blur bằng kernel k rồi thêm Gaussian noise:

\[
y=k*x+n.
\]

1. Xác định A, y và n.
2. Viết posterior \(p(x\mid y)\).
3. Giải thích vai trò của likelihood và diffusion prior.
4. Vì sao output perceptually sharp chưa chắc đúng ảnh gốc?

### Bài 2 — Masked inpainting

Mask M có giá trị 1 ở pixel đã biết và 0 ở pixel thiếu.

1. Viết masked observation.
2. Viết công thức forward-noise cho vùng đã biết ở timestep t.
3. Vì sao phải match noise level giữa vùng known và unknown?
4. Khi nào hard overwrite là lựa chọn không phù hợp?

### Bài 3 — DDPM và DDIM

1. Viết công thức x_t từ x_0 và noise.
2. Phân biệt stochastic DDPM với deterministic DDIM khi eta=0.
3. Vì sao giảm sampling steps có thể làm chất lượng giảm?
4. Nêu một lợi ích và một hạn chế của DDIM inpainting.

### Bài 4 — Classifier-free guidance

Cho epsilon_u là unconditional prediction, epsilon_c là conditional prediction.

1. Viết công thức CFG.
2. Ý nghĩa của w=0 và w=1?
3. Vì sao w quá cao có thể làm giảm diversity?
4. CFG có đảm bảo measurement consistency không?

### Bài 5 — Chọn phương pháp phục hồi

Chọn hướng phù hợp và giải thích:

1. Ảnh có vùng chữ nhật bị che, pixel còn lại chính xác.
2. Ảnh low-resolution cần tạo texture high-resolution hợp lý.
3. Ảnh mờ với blur kernel đã biết.
4. Chuỗi cảm biến có một khoảng thời gian missing, các timestamp khác quan sát chính xác.

### Bài 6 — Flow matching

Cho \(z\sim\mathcal N(0,I)\), data sample x và:

\[
x_t=(1-t)z+tx.
\]

1. Tính target velocity.
2. Viết flow matching loss.
3. Mô tả cách Euler solver tạo sample.
4. Vì sao số ODE steps ảnh hưởng chất lượng và latency?

### Bài 7 — Đánh giá restoration

Một mô hình có PSNR cao nhưng LPIPS kém hơn, output trông mượt và thiếu texture.

1. Vì sao hai metric có thể bất đồng?
2. Nêu hai metric hoặc kiểm tra bổ sung.
3. Nếu tác vụ yêu cầu giữ pixel gốc chính xác, cần báo thêm gì?

### Bài 8 — Thiết kế ablation

Thiết kế thí nghiệm so sánh conditional diffusion với conditional flow matching cho inpainting. Nêu dữ liệu/mask split, điều kiện đầu vào, sampling budget, metric, uncertainty, data consistency và cách tránh leakage.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** A là convolution với kernel k; y là ảnh quan sát bị blur/noise; n là Gaussian noise. Posterior:
\[
p(x\mid y)\propto p(y\mid x)p_\theta(x).
\]
Likelihood đo mức khớp phép blur/noise; diffusion prior khuyến khích ảnh có cấu trúc tự nhiên. Output sắc nét có thể là một chi tiết hợp lý do prior sinh ra nhưng không được phép đo xác định.

**Bài 2.** \(x_{\mathrm{obs}}=M\odot x_0\). Vùng known ở timestep t:
\[
x_t^{known}=\sqrt{\bar\alpha_t}x_{\mathrm{known}}+\sqrt{1-\bar\alpha_t}\epsilon.
\]
Match noise level để trạng thái known/unknown cùng phù hợp reverse process. Hard overwrite không phù hợp khi vùng quan sát có noise hoặc measurement uncertainty đáng kể.

**Bài 3.** \(x_t=\sqrt{\bar\alpha_t}x_0+\sqrt{1-\bar\alpha_t}\epsilon\). DDPM thường lấy mẫu stochastic qua reverse transitions; DDIM với eta=0 dùng đường đi deterministic theo noise prediction. Ít steps tăng sai số xấp xỉ trajectory. DDIM inpainting có thể nhanh và giữ known region; hạn chế là hard-clamping không phải posterior sampler chính xác cho mọi degradation.

**Bài 4.**
\[
\epsilon_{\mathrm{CFG}}=\epsilon_u+w(\epsilon_c-\epsilon_u).
\]
w=0 là unconditional; w=1 là conditional prediction thường. w quá cao có thể làm mô hình quá bám condition, giảm diversity và tạo artifact. CFG không đảm bảo phép đo được thỏa; cần data consistency riêng.

**Bài 5.** (1) Mask-conditioned diffusion với hard data consistency; (2) conditional super-resolution diffusion hoặc flow matching có low-res condition và kiểm tra downsample consistency; (3) posterior-guided diffusion với known blur operator hoặc conditional restoration model; (4) masked conditional diffusion/flow cho sequence imputation, giữ observed timestamps.

**Bài 6.** Target velocity \(u_t=x-z\). Loss:
\[
E\|v_\theta(x_t,t,c)-(x-z)\|_2^2.
\]
Euler bắt đầu từ noise, lặp \(x\leftarrow x+\Delta t\,v_\theta(x,t,c)\) tới t=1. Nhiều bước tăng latency nhưng giảm discretization error; quá ít bước có thể làm ODE trajectory không chính xác.

**Bài 7.** PSNR đo pixel error, LPIPS đo feature/perceptual distance; output mượt có thể gần pixel average nhưng thiếu texture perceptual. Có thể báo SSIM, LPIPS, FID/KID, edge/texture metrics hoặc human evaluation. Với pixel-preservation, báo known-region error/data consistency như \(\|M\odot(\hat x-x_{\mathrm{obs}})\|\).

**Bài 8.** Chia theo nguồn ảnh/scene trước khi tạo mask; cùng train/validation/test sources và mask distribution. Hai model nhận masked image + mask, cùng condition. So sánh số steps/ODE evaluations, latency, peak memory và compute. Báo PSNR/SSIM/LPIPS trên missing region, boundary error, FID hoặc perceptual distribution metric, known-region consistency và diversity/uncertainty qua nhiều samples. Tune guidance/solver trên validation; không chọn cấu hình bằng test. Kiểm tra crop/source duplicates giữa split.

</details>

## 27. Checklist triển khai inpainting và phục hồi có điều kiện

**Bài toán và dữ liệu**

- [ ] Định nghĩa rõ x, y, degradation operator A và noise model.
- [ ] Xác định condition: source, mask, text, class, metadata hoặc measurement.
- [ ] Paired data được căn chỉnh và version hóa.
- [ ] Train/validation/test split theo nguồn trước khi tạo crop/mask.
- [ ] Mask distribution train đại diện cho inference.
- [ ] Normalization và dynamic range của real/condition thống nhất.

**Diffusion/flow model**

- [ ] Noise schedule hoặc flow path được ghi rõ.
- [ ] Condition được đưa vào model bằng cơ chế có chủ đích.
- [ ] Mask convention (1=known hay 1=missing) không mơ hồ.
- [ ] Training loss xử lý đúng vùng missing và padding.
- [ ] CFG/guidance scale được tune trên validation.
- [ ] DDIM/ODE sampler ghi số bước và solver.
- [ ] Hard overwrite chỉ dùng khi quan sát đủ tin cậy.

**Data consistency và chất lượng**

- [ ] Đo \(\|A(\hat x)-y\|\) hoặc metric tương ứng.
- [ ] Báo riêng known-region và missing-region errors.
- [ ] Đánh giá PSNR/SSIM/LPIPS/FID theo đúng mục tiêu.
- [ ] Kiểm tra boundary artifacts và hallucinated details.
- [ ] Sinh nhiều samples khi posterior đa nghiệm và đánh giá uncertainty.
- [ ] Kiểm tra output sau decode nếu dùng latent diffusion.

**Tái lập và vận hành**

- [ ] Lưu checkpoint, schedule, sampler, condition và seed.
- [ ] Báo latency, memory, sampling steps và guidance.
- [ ] Giữ test độc lập với tuning.
- [ ] Kiểm tra degradation mismatch và out-of-distribution inputs.
- [ ] Lưu original observation cùng restored output để kiểm toán.
- [ ] Không diễn giải chi tiết do prior sinh ra như dữ kiện quan sát được.

Inpainting, phục hồi và biến đổi có điều kiện đều là các bài toán suy luận từ thông tin chưa đầy đủ hoặc có kiểm soát. Diffusion cung cấp prior linh hoạt qua reverse denoising; normalizing flows cung cấp biến đổi khả nghịch và likelihood tường minh; flow matching học trường vận tốc để vận chuyển noise tới dữ liệu. Dù chọn họ mô hình nào, hệ thống cần tôn trọng điều kiện, đo data consistency, đánh giá cả vùng cần phục hồi lẫn vùng phải giữ, và kiểm tra khả năng sinh chi tiết không được quan sát xác nhận. Đây là cơ sở để so sánh và triển khai mô hình diffusion/flow trong **AI_DEEP_LEARNING**.

