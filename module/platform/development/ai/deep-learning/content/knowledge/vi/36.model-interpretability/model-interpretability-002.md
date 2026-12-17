# Feature attribution bằng gradient và integrated gradients

Trong **AI_DEEP_LEARNING**, giải thích mô hình (*model interpretability*) giúp người phát triển hiểu những tín hiệu đầu vào nào ảnh hưởng đến dự đoán của mạng nơ-ron. Với mô hình ảnh, văn bản hoặc chuỗi thời gian, một câu hỏi thường gặp là: đặc trưng nào đã góp phần làm mô hình đưa ra điểm số hoặc dự đoán hiện tại?

**Feature attribution** gán một giá trị cho từng đặc trưng đầu vào để mô tả mức độ và chiều ảnh hưởng của đặc trưng đó lên một đầu ra được chọn. Các phương pháp dựa trên gradient dùng đạo hàm của đầu ra theo đầu vào. Vanilla gradients đo độ nhạy cục bộ tại điểm đang xét; **Integrated Gradients (IG)** tích lũy gradient dọc theo một đường từ baseline đến input để ước lượng đóng góp tương đối so với baseline.

Các bản đồ attribution có thể hỗ trợ debug, kiểm tra shortcut learning, so sánh hành vi mô hình giữa các nhóm dữ liệu và tạo giả thuyết cho việc cải thiện dữ liệu. Chúng không tự chứng minh quan hệ nhân quả, cũng không thay thế đánh giá độ chính xác hoặc kiểm thử độ an toàn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt feature attribution, gradient saliency và giải thích nhân quả.
2. Tính gradient của một scalar model output theo input features.
3. Diễn giải dấu và độ lớn của vanilla gradients.
4. Giải thích gradient × input và giới hạn của phương pháp.
5. Trình bày công thức Integrated Gradients, baseline và đường tích phân.
6. Giải thích completeness và implementation invariance.
7. Cài đặt Integrated Gradients bằng PyTorch với quy tắc tích phân hình thang.
8. Kiểm tra completeness residual và độ nhạy với baseline.
9. Áp dụng attribution cho ảnh, văn bản và chuỗi thời gian.
10. Nhận diện các giới hạn, lỗi thường gặp và cách kiểm tra độ tin cậy của lời giải thích.

## 1. Feature attribution là gì?

### 1.1. Từ input đến một scalar output

Gọi mô hình là \(F\), input là \(x=(x_1,\ldots,x_n)\), và đầu ra cần giải thích là một scalar:

\[
F(x)\in\mathbb{R}.
\]

Với classifier, scalar có thể là logit của một lớp, xác suất lớp hoặc margin giữa hai lớp. Với regression, scalar có thể là giá trị dự đoán. Việc chọn scalar rất quan trọng: cùng một input nhưng giải thích logit lớp A khác với giải thích margin giữa lớp A và lớp B.

### 1.2. Attribution score

Feature attribution tạo vector:

\[
\mathbf{a}(x)=(a_1,\ldots,a_n),
\]

trong đó \(a_i\) biểu diễn đóng góp được quy ước cho feature \(x_i\) đối với scalar output đã chọn.

- \(a_i>0\): feature được gán đóng góp theo chiều làm tăng output so với baseline/định nghĩa attribution.
- \(a_i<0\): feature được gán đóng góp theo chiều làm giảm output.
- \(|a_i|\) lớn: feature có attribution magnitude lớn theo phương pháp và scale đang dùng.

Dấu và magnitude phải được diễn giải theo đúng phương pháp. Vanilla gradient là độ nhạy cục bộ; Integrated Gradients là đóng góp tích lũy từ baseline. Hai giá trị không có cùng ý nghĩa.

### 1.3. Attribution không phải causal effect

Attribution mô tả cách một mô hình đã tính toán với input được cung cấp. Nó không tự trả lời câu hỏi «nếu can thiệp vào feature này trong thế giới thực thì kết quả sẽ thay đổi bao nhiêu?».

Các feature có thể tương quan, phụ thuộc lẫn nhau hoặc có những tổ hợp không hợp lệ. Thay một pixel, token hay sensor value có thể tạo input ngoài phân phối. Vì vậy, attribution nên được xem là công cụ phân tích hành vi mô hình, kết hợp với perturbation tests, dữ liệu và kiến thức miền.

## 2. Vanilla gradients: độ nhạy cục bộ

### 2.1. Định nghĩa

Với scalar output \(F(x)\), vanilla gradient attribution là:

\[
a_i^{grad}(x)=\frac{\partial F(x)}{\partial x_i}.
\]

Gradient cho biết output thay đổi xấp xỉ bao nhiêu khi feature thay đổi một lượng rất nhỏ quanh input hiện tại:

\[
F(x+\Delta x)\approx
F(x)+\nabla_xF(x)^\top\Delta x.
\]

Đây là xấp xỉ tuyến tính cục bộ. Nếu mô hình phi tuyến mạnh hoặc perturbation lớn, xấp xỉ này có thể không còn chính xác.

### 2.2. Dấu và độ lớn

- Gradient dương nghĩa là tăng feature một lượng nhỏ làm scalar output có xu hướng tăng tại điểm hiện tại.
- Gradient âm nghĩa là tăng feature một lượng nhỏ làm output có xu hướng giảm tại điểm hiện tại.
- Gradient gần 0 nghĩa là output ít nhạy với thay đổi vi phân tại điểm đó; không có nghĩa feature không quan trọng trong mọi vùng input.

Độ lớn gradient phụ thuộc đơn vị đo feature. Ví dụ, một feature đo bằng mét và cùng feature đo bằng milimét có gradient scale khác nhau. Cần lưu ý preprocessing, normalization và đơn vị khi so sánh attribution.

### 2.3. Ví dụ một chiều

Giả sử:

\[
F(x)=x^2,\qquad
\frac{dF}{dx}=2x.
\]

Tại \(x=3\), gradient bằng 6. Điều này nói rằng quanh \(x=3\), tăng \(x\) một lượng nhỏ \(\Delta x\) làm output thay đổi xấp xỉ \(6\Delta x\). Nó không nói rằng toàn bộ giá trị output \(F(3)=9\) được tạo bởi feature theo một cách phân bổ duy nhất.

### 2.4. Saturation và gradient bằng 0

Mạng có activation bão hòa hoặc output phi tuyến có thể cho gradient rất nhỏ ở vùng input nhất định. Một feature có thể đã ảnh hưởng mạnh đến việc đưa mô hình vào vùng đó, nhưng gradient tại điểm cuối lại gần 0. Đây là một lý do vanilla gradients đôi khi tạo saliency map khó diễn giải.

Integrated Gradients giảm phụ thuộc vào gradient tại duy nhất một điểm bằng cách tích lũy gradient dọc đường từ baseline tới input.

## 3. Gradient × input

### 3.1. Công thức

Một biến thể đơn giản là nhân gradient với giá trị input:

\[
a_i^{G\times I}(x)
=x_i\frac{\partial F(x)}{\partial x_i}.
\]

Nếu baseline là \(x'\), phiên bản tương đối với baseline thường dùng:

\[
a_i^{G\times (I-I')}(x)
=(x_i-x'_i)\frac{\partial F(x)}{\partial x_i}.
\]

Phương pháp này kết hợp độ nhạy tại input với độ lệch của feature so với mốc tham chiếu.

### 3.2. Ưu điểm và giới hạn

Gradient × input dễ tính và có thể hữu ích khi input zero có ý nghĩa là không có feature. Tuy nhiên:

- Kết quả phụ thuộc điểm gradient được tính.
- Input scale và baseline ảnh hưởng trực tiếp đến attribution.
- Gradient bão hòa vẫn có thể làm attribution nhỏ.
- Với feature có thể âm hoặc đã chuẩn hóa, diễn giải «input lớn đóng góp lớn» không còn đơn giản.

Gradient × input không nói chung thỏa completeness. Không nên coi tổng các attribution của phương pháp này là chênh lệch chính xác giữa output của input và baseline.

## 4. Integrated Gradients

Integrated Gradients được thiết kế để gán attribution cho input so với một baseline, đồng thời tích lũy gradient trên toàn bộ đường nối hai điểm.

### 4.1. Baseline và input

Gọi:

- \(x\): input cần giải thích.
- \(x'\): baseline đại diện cho một input tham chiếu hoặc trạng thái «thiếu» feature theo bài toán.
- \(F\): scalar function cần giải thích.

Baseline không nhất thiết là vector zero. Nó phải có ý nghĩa trong domain và cùng không gian biểu diễn với input.

### 4.2. Đường nội suy

Dùng đường thẳng từ baseline tới input:

\[
x(\alpha)=x'+\alpha(x-x'),
\qquad \alpha\in[0,1].
\]

Khi \(\alpha=0\), ta ở baseline; khi \(\alpha=1\), ta ở input cần giải thích.

### 4.3. Công thức Integrated Gradients

Attribution của feature \(i\):

\[
\boxed{
IG_i(x)=
(x_i-x'_i)
\int_0^1
\frac{\partial F(x'+\alpha(x-x'))}
{\partial x_i}\,d\alpha
}
\]

Ta lấy gradient ở nhiều điểm trên đường nội suy, tích phân theo \(\alpha\), rồi nhân với độ chênh giữa input và baseline.

### 4.4. Ý nghĩa

- Feature có gradient lớn trên nhiều đoạn của path có thể nhận attribution lớn.
- Nếu gradient chỉ lớn ở một điểm rất hẹp, đóng góp tích phân có thể nhỏ hơn so với việc chỉ đọc gradient tại điểm đó.
- Feature không đổi giữa input và baseline có \(x_i-x'_i=0\), do đó attribution bằng 0 theo công thức IG.
- Tổng attribution liên hệ với chênh lệch scalar output giữa input và baseline thông qua completeness.

## 5. Các thuộc tính quan trọng của Integrated Gradients

### 5.1. Completeness (summation-to-delta)

Với hàm đủ khả vi và tích phân được tính chính xác:

\[
\boxed{
\sum_{i=1}^{n}IG_i(x)=F(x)-F(x').
}
\]

Tổng attribution giải thích chênh lệch output giữa input và baseline. Đây là kiểm tra quan trọng để phát hiện lỗi triển khai hoặc số bước tích phân chưa đủ.

Có thể thấy thuộc tính này từ chain rule trên đường nội suy:

\[
\frac{dF(x(\alpha))}{d\alpha}
=\sum_i
\frac{\partial F(x(\alpha))}{\partial x_i}
(x_i-x'_i).
\]

Tích phân hai vế từ 0 đến 1 cho:

\[
\begin{aligned}
F(x)-F(x')
&=\int_0^1\frac{dF(x(\alpha))}{d\alpha}\,d\alpha\\
&=\sum_i (x_i-x'_i)
\int_0^1\frac{\partial F(x(\alpha))}{\partial x_i}\,d\alpha\\
&=\sum_i IG_i(x).
\end{aligned}
\]

Trong thực tế, IG được xấp xỉ bằng tổng hữu hạn nên thường có residual khác 0. Residual nhỏ cho biết phép tích phân số gần thỏa completeness; nó không chứng minh bản thân lời giải thích có ý nghĩa nhân quả hay baseline phù hợp.

### 5.2. Implementation invariance

Hai mạng có cùng hàm đầu vào-đầu ra về mặt toán học nên cho cùng Integrated Gradients, với cùng input, baseline và scalar target, nếu các gradient dọc path được xác định tương ứng.

Thuộc tính này quan trọng vì attribution nên phụ thuộc vào hàm mà mô hình tính toán, không phụ thuộc cách viết chương trình tương đương của cùng hàm.

### 5.3. Sensitivity

Nếu một feature thay đổi từ baseline và làm scalar output thay đổi trong trường hợp feature đó là yếu tố duy nhất thay đổi, phương pháp cần có khả năng gán attribution khác 0 cho feature ấy. Completeness giúp thể hiện sự thay đổi output được phân bổ cho các feature.

### 5.4. Completeness không đồng nghĩa giải thích hoàn hảo

Một attribution có tổng đúng vẫn có thể phân bổ đóng góp theo cách khó diễn giải nếu baseline không phù hợp, path đi qua vùng ngoài phân phối hoặc nhiều feature phụ thuộc nhau. Completeness là một thuộc tính toán học hữu ích, không phải chứng nhận rằng mô hình đã học đúng hay giải thích đã phản ánh cơ chế nhân quả.

## 6. Xấp xỉ tích phân bằng tổng hữu hạn

### 6.1. Riemann sum

Chọn \(m\) khoảng trên \([0,1]\), với các điểm \(\alpha_k\). Xấp xỉ:

\[
IG_i(x)\approx
(x_i-x'_i)\frac{1}{m}
\sum_{k=1}^{m}
\frac{\partial F(x'+\alpha_k(x-x'))}
{\partial x_i}.
\]

Các điểm có thể là right endpoints, left endpoints hoặc midpoints. Số bước càng lớn thường làm xấp xỉ tốt hơn nhưng tăng chi phí tính gradient.

### 6.2. Quy tắc hình thang

Quy tắc hình thang lấy trung bình gradient ở hai đầu mỗi đoạn:

\[
\begin{aligned}
\overline g_i\approx\frac{1}{m}\bigg[
&\frac{1}{2}g_i(0)
+\sum_{k=1}^{m-1}g_i(k/m)\\
&+\frac{1}{2}g_i(1)
\bigg],
\end{aligned}
\]

với \(g_i(\alpha)=\partial F(x'+\alpha(x-x'))/\partial x_i\). Khi đó:

\[
IG_i(x)\approx(x_i-x'_i)\overline g_i.
\]

Trapezoidal rule thường cho xấp xỉ tốt với cùng số điểm hơn một số tổng Riemann đơn giản, nhưng không loại bỏ sai số số học hoặc vấn đề do path.

### 6.3. Chọn số bước

Không có một số bước đúng cho mọi mô hình. Có thể bắt đầu với 32, 64 hoặc 128 steps rồi tăng dần và quan sát:

- Completeness residual.
- Thứ hạng và hình dạng attribution map.
- Thời gian và bộ nhớ.
- Sự ổn định qua các input tương tự.

Nếu tăng số bước nhưng attribution vẫn thay đổi mạnh, hãy xem lại baseline, path, precision và độ bất thường của model function dọc path.

## 7. Ví dụ tính Integrated Gradients bằng tay

Xét hàm:

\[
F(x_1,x_2)=x_1^2+3x_2.
\]

Chọn baseline \(x'=(0,0)\) và input \(x=(2,1)\). Khi đó:

\[
F(x')=0,\qquad F(x)=4+3=7.
\]

Gradient:

\[
\nabla F(x_1,x_2)=(2x_1,3).
\]

Đường nội suy:

\[
x(\alpha)=(2\alpha,\alpha).
\]

Gradient dọc đường:

\[
\nabla F(x(\alpha))=(4\alpha,3).
\]

Tích phân từng thành phần:

\[
\int_0^1(4\alpha,3)\,d\alpha=(2,3).
\]

Nhân với input-baseline:

\[
IG(x)=(2,1)\odot(2,3)=(4,3).
\]

Kiểm tra completeness:

\[
IG_1+IG_2=4+3=7=F(x)-F(x').
\]

Trong ví dụ này, IG phân bổ 4 đơn vị chênh lệch output cho feature \(x_1\) và 3 đơn vị cho feature \(x_2\). Đây là kết quả theo hàm và baseline đã chọn.

## 8. PyTorch: triển khai Integrated Gradients

Ví dụ dưới đây giả định:

- inputs là floating tensor có batch dimension đầu tiên, shape [B, ...].
- model nhận inputs và trả logits shape [B, C].
- target_indices là class index cho từng sample, hoặc một số nguyên dùng chung cho cả batch.
- baselines có thể broadcast thành shape của inputs.
- Model không có phép toán ghép các sample trong batch với nhau khi ở evaluation mode.

### 8.1. Hàm Integrated Gradients

```python
import torch

def integrated_gradients(
    model,
    inputs,
    target_indices,
    baselines=None,
    n_steps=128,
):
    if n_steps < 1:
        raise ValueError("n_steps must be at least 1")
    if not inputs.is_floating_point():
        raise TypeError("inputs must be floating-point tensors")

    if baselines is None:
        baselines = torch.zeros_like(inputs)
    elif not torch.is_tensor(baselines):
        baselines = torch.full_like(inputs, float(baselines))
    else:
        baselines = baselines.to(
            device=inputs.device, dtype=inputs.dtype
        ).expand_as(inputs)

    targets = torch.as_tensor(
        target_indices, device=inputs.device, dtype=torch.long
    )
    if targets.ndim == 0:
        targets = targets.expand(inputs.shape[0])
    if targets.shape != (inputs.shape[0],):
        raise ValueError("target_indices must have shape [B] or be scalar")

    delta = inputs - baselines
    grad_sum = torch.zeros_like(inputs)
    module_modes = [(module, module.training) for module in model.modules()]
    model.eval()

    try:
        # Trapezoidal integration over alpha in [0, 1].
        alphas = torch.linspace(
            0.0, 1.0, n_steps + 1,
            device=inputs.device, dtype=inputs.dtype
        )
        for step, alpha in enumerate(alphas):
            interpolated = (
                baselines + alpha * delta
            ).detach().requires_grad_(True)

            logits = model(interpolated)
            if logits.ndim != 2:
                raise ValueError("model must return logits with shape [B, C]")

            selected_scores = logits.gather(
                1, targets[:, None]
            ).sum()
            gradients = torch.autograd.grad(
                selected_scores, interpolated
            )[0]

            weight = 0.5 if step in (0, n_steps) else 1.0
            grad_sum += weight * gradients
    finally:
        for module, was_training in module_modes:
            module.training = was_training

    average_gradients = grad_sum / n_steps
    attributions = delta * average_gradients
    return attributions
```

Hàm dùng torch.autograd.grad để lấy gradient theo input, không cần gọi backward() và không tích lũy gradient vào các tham số model. model.eval() giúp các layer như Dropout và BatchNorm dùng hành vi inference; trạng thái train/eval ban đầu được khôi phục sau khi tính.

Nếu model trả một scalar cho mỗi sample, ví dụ regression output shape [B, 1], có thể dùng index 0 cho từng sample hoặc sửa phần chọn output thành scalar phù hợp. Với output nhiều nhánh, cần chọn đúng scalar target trước khi lấy gradient.

### 8.2. Kiểm tra completeness residual

Residual theo từng sample:

\[
\epsilon(x)=
F(x)-F(x')
-\sum_i IG_i(x).
\]

Giá trị tuyệt đối nhỏ cho thấy xấp xỉ tích phân gần completeness hơn. Đoạn kiểm tra sau dùng cùng class target:

```python
@torch.no_grad()
def selected_logits(model, inputs, target_indices):
    logits = model(inputs)
    targets = torch.as_tensor(
        target_indices, device=inputs.device, dtype=torch.long
    )
    if targets.ndim == 0:
        targets = targets.expand(inputs.shape[0])
    return logits.gather(1, targets[:, None]).squeeze(1)

def completeness_residual(
    model, inputs, attributions, target_indices, baselines=None
):
    if baselines is None:
        baselines = torch.zeros_like(inputs)
    elif not torch.is_tensor(baselines):
        baselines = torch.full_like(inputs, float(baselines))
    else:
        baselines = baselines.to(
            device=inputs.device, dtype=inputs.dtype
        ).expand_as(inputs)

    module_modes = [(module, module.training) for module in model.modules()]
    model.eval()
    try:
        input_scores = selected_logits(model, inputs, target_indices)
        baseline_scores = selected_logits(model, baselines, target_indices)
    finally:
        for module, was_training in module_modes:
            module.training = was_training

    attribution_sum = attributions.flatten(start_dim=1).sum(dim=1)
    return input_scores - baseline_scores - attribution_sum
```

Residual cần được đọc cùng với output scale. Residual 0,01 có thể nhỏ với logit scale hàng chục nhưng đáng kể với score scale 0,02. Khi residual lớn, tăng n_steps, kiểm tra baseline broadcasting, target selection, model state và độ ổn định số học.

### 8.3. Batch semantics

Trong hàm trên, tổng scalar scores của batch được lấy gradient. Cách này cho gradient đúng theo từng sample khi output của mỗi sample không phụ thuộc các sample khác trong batch. Nếu model có cross-sample operations, batch-coupled normalization hoặc logic phụ thuộc thứ tự batch ngay cả ở eval mode, cần tính từng sample độc lập hoặc điều chỉnh cách lấy gradient.

### 8.4. Chọn scalar target

Với classifier, ví dụ:

- Logit lớp dự đoán: giải thích bằng chứng làm tăng score của lớp đó.
- Logit lớp đúng: kiểm tra feature liên quan đến nhãn mục tiêu.
- Margin \(z_c-z_k\): giải thích vì sao lớp \(c\) được ưu tiên hơn lớp cạnh tranh \(k\).
- Probability sau softmax: giải thích xác suất, nhưng gradient chịu ảnh hưởng tương tác giữa các lớp qua softmax.

Nên nêu rõ scalar nào được giải thích trong báo cáo. «Attribution của dự đoán» là chưa đủ cụ thể.

## 9. Áp dụng cho ảnh, văn bản và chuỗi thời gian

### 9.1. Ảnh

Với ảnh RGB có shape [B, C, H, W], IG trả attribution cùng shape. Có thể tổng hợp theo channel:

\[
A_{h,w}=\sum_c |IG_{c,h,w}|
\]

để tạo heatmap độ lớn attribution. Nếu muốn giữ dấu, có thể cộng theo channel hoặc hiển thị positive/negative maps riêng. Không nên bỏ dấu trong mọi phân tích vì positive và negative contributions mang ý nghĩa khác nhau.

**Baseline ảnh:**

- Ảnh đen hoặc ảnh trung bình.
- Một ảnh tham chiếu cùng domain.
- Nhiều baseline để kiểm tra độ nhạy.

Baseline phải ở cùng không gian tensor với input. Nếu ảnh đã normalize theo mean/std, tensor zero thường tương ứng pixel trung bình trước normalization, không nhất thiết là ảnh đen. Muốn baseline là pixel đen, cần normalize giá trị pixel đen bằng đúng mean/std của pipeline.

### 9.2. Văn bản

Token ID là số nguyên rời rạc; không thể lấy đạo hàm thông thường theo token ID để diễn giải việc thay token. Một cách phổ biến là tính gradient theo embedding vector sau embedding layer, rồi tổng hợp attribution theo từng token.

Ví dụ, với token embedding \(e_i\), có thể tính:

\[
IG(e_i)=
(e_i-e'_i)\odot
\int_0^1
\frac{\partial F(e'+\alpha(e-e'))}{\partial e_i}
d\alpha.
\]

Baseline có thể là embedding của PAD, MASK hoặc embedding tham chiếu khác; lựa chọn này phụ thuộc câu hỏi cần giải thích. Cần xử lý attention mask, special tokens và padding nhất quán.

### 9.3. Chuỗi thời gian

Với input [B, T, D], attribution có cùng shape. Có thể tổng hợp theo feature dimension để xem timestep nào có ảnh hưởng lớn:

\[
A_t=\sum_{d=1}^{D}|IG_{t,d}|.
\]

Nên kiểm tra attribution theo cửa sổ thời gian, độ trễ và feature. Baseline cần phản ánh trạng thái tham chiếu hợp lý, ví dụ chuỗi nền hoặc giá trị bình thường theo domain; zero có thể là trạng thái bất khả thi với cảm biến.

## 10. So sánh các phương pháp attribution dựa trên gradient

| Phương pháp | Cách tính | Điểm mạnh | Giới hạn chính |
|---|---|---|---|
| Vanilla gradients | \(\partial F/\partial x_i\) tại input | Rẻ, đo sensitivity cục bộ | Có thể bão hòa, không có baseline |
| Gradient × input | \(x_i\,\partial F/\partial x_i\) | Kết hợp giá trị input và sensitivity | Phụ thuộc scale, không có completeness tổng quát |
| Integrated Gradients | Tích phân gradient từ baseline tới input | Có baseline và completeness | Tốn nhiều lần forward/backward; phụ thuộc baseline/path |
| SmoothGrad | Trung bình gradients trên input có nhiễu nhỏ | Có thể làm map bớt nhiễu | Tốn compute, không tự bảo đảm completeness |

Không có phương pháp nào luôn tạo lời giải thích đúng cho mọi model và domain. Chọn phương pháp theo câu hỏi, kiểm tra baseline và đối chiếu bằng các phép đánh giá độc lập.

## 11. Baseline và đường tích phân

### 11.1. Baseline không phải chi tiết phụ

IG trả lời câu hỏi: «Những feature nào giải thích chênh lệch output giữa input này và baseline này?». Thay baseline có thể thay đổi attribution dù input và model không đổi.

Baseline cần phản ánh trạng thái tham chiếu hợp lý:

- Với ảnh: nền trống, ảnh trung bình hoặc ảnh tham chiếu.
- Với văn bản: embedding tham chiếu của token mask/pad hoặc một chuỗi tham chiếu phù hợp.
- Với chuỗi thời gian: trạng thái nền, giá trị bình thường hoặc một cửa sổ tham chiếu.

Baseline zero dễ tính nhưng không mặc nhiên có nghĩa là «không có thông tin».

### 11.2. Nhiều baseline

Nếu không có baseline duy nhất hợp lý, có thể tính IG với nhiều baseline \(x'^{(j)}\) rồi lấy trung bình:

\[
\overline{IG}(x)=\frac{1}{M}\sum_{j=1}^{M}IG(x;x'^{(j)}).
\]

Khi đó, tổng attribution bằng \(F(x)\) trừ trung bình output của các baselines, nếu mỗi IG được tính chính xác. Cần mô tả tập baseline đã dùng; trung bình attribution không xóa được sự phụ thuộc vào lựa chọn tham chiếu.

### 11.3. Đường path

Công thức IG chuẩn dùng đường thẳng trong input space. Với dữ liệu có cấu trúc, đường thẳng có thể đi qua các trạng thái không hợp lệ, ví dụ ảnh bị pha trộn không tự nhiên hoặc chuỗi thời gian không tuân theo động lực hệ thống. Đây là giới hạn của cách diễn giải path integral.

Các path khác có thể được nghiên cứu, nhưng khi thay path, attribution và các tính chất cần được đánh giá theo định nghĩa phương pháp tương ứng; không mặc nhiên kế thừa mọi kết luận của IG đường thẳng.

## 12. Kiểm tra độ tin cậy của attribution

### 12.1. Completeness

Theo dõi residual \(F(x)-F(x')-\sum_i IG_i(x)\) cho từng sample, không chỉ average. Xem cả worst cases và xu hướng theo số integration steps.

### 12.2. Baseline sensitivity

Tính attribution với một số baseline hợp lý. Nếu kết luận thay đổi mạnh, báo cáo cần nêu sự phụ thuộc đó thay vì chọn một bản đồ thuận mắt.

### 12.3. Sanity checks

- **Model randomization:** attribution nên thay đổi khi trọng số model được randomize theo protocol kiểm tra.
- **Label randomization:** nếu model được huấn luyện trên nhãn ngẫu nhiên, attribution không nên trông giống một lời giải thích có ý nghĩa cho tác vụ thật.
- **Input perturbation:** thay đổi có kiểm soát một feature/region và quan sát output thực tế.
- **Stability:** so sánh attribution giữa các input gần nhau và các lần chạy.

Một saliency map trông hợp lý không đủ chứng minh phương pháp nhạy với model đã học; sanity checks giúp phát hiện trường hợp attribution chủ yếu phản ánh prior của input hoặc cấu trúc phương pháp.

### 12.4. Deletion và insertion tests

Có thể xếp hạng feature theo attribution rồi lần lượt xóa/thay thế hoặc thêm lại các feature:

- **Deletion:** loại dần feature được xếp quan trọng và theo dõi target score.
- **Insertion:** bắt đầu từ baseline rồi thêm feature theo thứ tự attribution.

Các metric này phụ thuộc cách xóa/thay thế feature. Với ảnh, xóa pixel bằng zero có thể tạo artifact; với văn bản, xóa token có thể làm thay đổi ngữ pháp. Nên thử nhiều perturbation hợp lệ và không coi một metric perturbation là ground truth duy nhất.

### 12.5. Kiểm tra theo nhóm và theo domain

So sánh attribution giữa các nhóm dữ liệu, thiết bị, môi trường hoặc thời gian có thể phát hiện mô hình dựa vào shortcut. Tuy nhiên, khác biệt attribution không tự chứng minh thiên lệch; cần kiểm tra dữ liệu, target, phân phối và hiệu năng từng nhóm.

## 13. Giới hạn và lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Không nêu scalar target | Attribution không rõ đang giải thích output nào | Ghi rõ logit, probability, regression score hoặc margin |
| Dùng gradient tại input như đóng góp toàn cục | Diễn giải quá mức độ nhạy cục bộ | Phân biệt sensitivity với attribution; cân nhắc IG |
| Chọn baseline zero theo thói quen | Chênh lệch output không có ý nghĩa domain | Chọn và giải thích baseline có ý nghĩa |
| Quên normalize baseline theo preprocessing | Baseline đại diện trạng thái sai | Biến đổi baseline qua cùng input pipeline |
| Quá ít integration steps | Completeness residual lớn hoặc map chưa ổn định | Tăng steps và kiểm tra residual |
| Chỉ xem attribution magnitude | Mất chiều tăng/giảm output | Kiểm tra signed attribution và magnitude riêng |
| Diễn giải attribution như causal effect | Kết luận sai về tác động thực tế | Dùng intervention/causal analysis phù hợp nếu câu hỏi là nhân quả |
| Tính gradient theo token ID | Không có gradient có ý nghĩa trên biến rời rạc | Tính theo embedding vectors |
| Gộp channel/token/time tùy tiện | Mất cấu trúc và dấu attribution | Nêu rõ quy tắc aggregation |
| Không kiểm tra model randomization | Bản đồ có thể không phụ thuộc model đã học | Thực hiện sanity checks |
| Dùng một baseline cho mọi domain | Kết quả tham chiếu không phù hợp | Chọn baseline theo domain và báo sensitivity |
| Chỉ báo một ảnh hoặc một episode | Không thấy biến thiên giữa samples | Báo phân phối, ví dụ đại diện và trường hợp thất bại |
| Dùng deletion với perturbation phi thực tế | Metric đánh giá attribution bị nhiễu | Dùng perturbation hợp lệ và nhiều cách kiểm tra |

## 14. Quy trình áp dụng feature attribution

1. **Xác định câu hỏi:** muốn giải thích lớp dự đoán, margin, xác suất hay regression score.
2. **Chọn input representation:** pixel, embedding, sensor features hoặc feature tensor phù hợp.
3. **Xác định baseline:** mô tả ý nghĩa domain và cách áp dụng preprocessing.
4. **Chạy vanilla gradients:** dùng như phép kiểm tra sensitivity ban đầu.
5. **Tính Integrated Gradients:** chọn số steps và quy tắc tích phân.
6. **Kiểm tra completeness:** tính residual theo từng sample và tăng steps khi cần.
7. **Kiểm tra baseline sensitivity:** so sánh nhiều baseline có ý nghĩa.
8. **Trực quan hóa attribution:** giữ signed map và magnitude map khi phù hợp.
9. **Chạy sanity/perturbation tests:** randomization, deletion/insertion và stability.
10. **Đối chiếu task metrics và domain knowledge:** không suy ra causal claim chỉ từ heatmap.
11. **Ghi lại protocol:** model checkpoint, target, baseline, preprocessing, steps và cách aggregation.
12. **Báo cáo giới hạn:** nêu trường hợp attribution không ổn định hoặc khó diễn giải.

## 15. Bài tập tự luyện

**Câu 1 — Gradient.** Vanilla gradient \(\partial F/\partial x_i\) mô tả điều gì? Vì sao không thể luôn xem nó là đóng góp toàn cục của feature?

**Câu 2 — Gradient × input.** Viết công thức gradient × input và nêu hai giới hạn.

**Câu 3 — Integrated Gradients.** Viết công thức IG với input \(x\), baseline \(x'\) và giải thích đường nội suy.

**Câu 4 — Completeness.** Nếu \(F(x)=8\), \(F(x')=3\), tổng IG lý tưởng bằng bao nhiêu?

**Câu 5 — Tính IG.** Cho \(F(x_1,x_2)=x_1^2+3x_2\), baseline \((0,0)\), input \((2,1)\). Tính hai attribution.

**Câu 6 — Baseline.** Vì sao tensor zero không nhất thiết là baseline «không có thông tin» với ảnh đã normalize?

**Câu 7 — Scalar target.** Nêu sự khác nhau giữa giải thích logit của lớp A và margin giữa lớp A với lớp B.

**Câu 8 — Văn bản.** Vì sao không lấy gradient trực tiếp theo token IDs? Nêu một representation có thể dùng.

**Câu 9 — Kiểm tra.** Completeness residual lớn có thể do những nguyên nhân nào?

**Câu 10 — Giới hạn.** Nêu hai lý do attribution không tự chứng minh quan hệ nhân quả.

### Đáp án tự đối chiếu

1. Gradient là độ nhạy vi phân của scalar output với feature tại input hiện tại. Nó chỉ là xấp xỉ cục bộ và có thể nhỏ do saturation.
2. \(a_i=x_i\,\partial F/\partial x_i\), hoặc baseline-relative \((x_i-x'_i)\partial F/\partial x_i\). Nó phụ thuộc scale/baseline và không có completeness tổng quát.
3. \(IG_i=(x_i-x'_i)\int_0^1\partial F(x'+\alpha(x-x'))/\partial x_i\,d\alpha\). Đường nội suy nối baseline tới input.
4. \(8-3=5\).
5. Gradient trên path là \((4\alpha,3)\); tích phân là \((2,3)\); nhân với \((2,1)\) cho IG là \((4,3)\), tổng bằng 7.
6. Zero sau normalization thường tương ứng pixel bằng mean của preprocessing, không phải pixel đen; baseline cần ở đúng input space.
7. Logit A giải thích score tuyệt đối của A; margin \(z_A-z_B\) giải thích điều làm A tăng tương đối so với B.
8. Token IDs là biến rời rạc nên đạo hàm thông thường không có ý nghĩa. Có thể tính attribution theo embedding vectors sau embedding layer.
9. Số integration steps ít, baseline broadcasting sai, scalar target sai, model state không nhất quán, precision hoặc lỗi triển khai gradient.
10. Attribution mô tả hàm dự đoán chứ không phải can thiệp vào thế giới; feature tương quan và phụ thuộc khiến thay đổi một feature có thể tạo input ngoài phân phối.

## Ghi nhớ

- Feature attribution gán điểm cho input features đối với một scalar output được chọn.
- Vanilla gradients đo sensitivity cục bộ tại input; dấu gradient chỉ chiều thay đổi vi phân.
- Gradient × input kết hợp giá trị input và gradient nhưng phụ thuộc scale và không có completeness tổng quát.
- Integrated Gradients tích phân gradient dọc path từ baseline đến input.
- Completeness: tổng IG xấp xỉ \(F(x)-F(x')\); residual là kiểm tra quan trọng cho phép tích phân số.
- Implementation invariance yêu cầu cùng hàm model, cùng input/baseline/target phải cho cùng attribution theo điều kiện toán học.
- Baseline và scalar target quyết định câu hỏi mà attribution trả lời; phải nêu rõ trong báo cáo.
- Với ảnh đã normalize, baseline zero không nhất thiết là ảnh đen; với văn bản, attribution nên tính trên embedding thay vì token IDs.
- Cần kiểm tra completeness, baseline sensitivity, randomization, perturbation và stability.
- Attribution là công cụ giải thích hành vi model, không phải bằng chứng causal hoặc chứng nhận mô hình đáng tin cậy.

Feature attribution bằng gradient giúp quan sát độ nhạy và đóng góp của đầu vào đối với một đầu ra cụ thể. Integrated Gradients mở rộng gradient cục bộ bằng cách tích lũy thông tin từ baseline tới input, đồng thời cung cấp completeness để kiểm tra phép phân bổ. Trong **AI_DEEP_LEARNING**, sử dụng attribution có trách nhiệm đòi hỏi lựa chọn target và baseline rõ ràng, xác minh bằng các kiểm tra độc lập và diễn giải kết quả trong bối cảnh dữ liệu cũng như giới hạn của mô hình.
