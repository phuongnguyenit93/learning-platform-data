# Trực quan hóa vùng ảnh với saliency map và Grad-CAM

Mô hình học sâu cho ảnh có thể đạt độ chính xác cao nhưng khó giải thích vì sao nó đưa ra một dự đoán cụ thể. Với mạng tích chập (CNN), các tầng sâu biến ảnh thành những feature maps ngày càng trừu tượng; classifier sau đó dùng các đặc trưng này để tính điểm cho từng lớp. Saliency map và Grad-CAM là hai kỹ thuật phổ biến giúp trực quan hóa phần ảnh có liên quan đến điểm dự đoán.

**Saliency map** thường dùng gradient của điểm lớp theo từng pixel đầu vào. Nó cho biết dự đoán nhạy với những pixel nào quanh ảnh đang xét. **Grad-CAM** dùng gradient của điểm lớp theo activation maps tại một tầng tích chập để tạo heatmap không gian, cho biết vùng nào trong feature representation hỗ trợ lớp được chọn.

Hai phương pháp trả lời những câu hỏi gần nhau nhưng không giống nhau. Saliency map có thể có độ phân giải đến từng pixel nhưng thường nhiễu và nhạy với gradient cục bộ. Grad-CAM tạo vùng nổi bật dễ diễn giải hơn nhưng độ phân giải bị giới hạn bởi feature map của tầng được chọn. Cả hai đều là công cụ giải thích hậu nghiệm (post-hoc): chúng giúp kiểm tra hành vi của mô hình, không tự chứng minh mô hình đã học đúng quy luật hoặc heatmap là lời giải thích nhân quả.

Bài học trình bày nền tảng gradient attribution, công thức Grad-CAM, cách chọn target layer, cách triển khai bằng PyTorch, cách tạo overlay và các phép đánh giá sanity, faithfulness, localization, stability. Các ví dụ dùng classifier ảnh có đầu ra logits và CNN có tầng tích chập; khi áp dụng cho kiến trúc khác cần điều chỉnh theo cấu trúc thực tế.

Bài học thuộc chương **Giải thích mô hình** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích saliency map và gradient-based attribution.
2. Tính gradient của class score theo input pixels.
3. Phân biệt vanilla saliency, input-times-gradient, SmoothGrad và Integrated Gradients.
4. Giải thích CAM và công thức Grad-CAM.
5. Chọn convolutional target layer phù hợp để tạo Grad-CAM.
6. Cài đặt Grad-CAM bằng forward hook và activation gradients trong PyTorch.
7. Chuẩn hóa heatmap và overlay lên ảnh gốc đúng preprocessing.
8. Nhận diện các giới hạn của gradient maps và Grad-CAM.
9. Đánh giá explanation bằng parameter randomization, deletion/insertion, localization và stability tests.
10. Tránh diễn giải heatmap như bằng chứng nhân quả độc lập.
11. Thiết kế benchmark so sánh explanation methods theo lớp và nhóm dữ liệu.
12. Báo cáo đầy đủ model, layer, target class, preprocessing và protocol.

## 1. Từ dự đoán đến giải thích vùng ảnh

Một classifier ảnh nhận đầu vào:

\[
x\in\mathbb R^{C\times H\times W}
\]

và trả về logits:

\[
f(x)=[s_1(x),s_2(x),\ldots,s_K(x)].
\]

Trong đó:
- \(C\): số kênh ảnh, thường là 3 với RGB.
- \(H,W\): chiều cao và chiều rộng.
- \(K\): số lớp.
- \(s_c(x)\): logit của lớp c trước softmax.

Dự đoán thường là:

\[
\hat c=\arg\max_c s_c(x).
\]

Khi tạo explanation, cần xác định rõ **target class**. Có thể chọn predicted class \(\hat c\), hoặc một class khác mà người phân tích muốn kiểm tra. Nếu chỉ giải thích predicted class, ta biết vùng hỗ trợ quyết định hiện tại; nếu chọn class đối chứng, ta có thể so sánh vùng ảnh ủng hộ hai giả thuyết khác nhau.

### 1.1. Class score nên dùng là gì?

Với gradient-based explanations, thường dùng logit \(s_c(x)\) làm scalar target thay vì xác suất softmax \(p_c(x)\).

Softmax probability phụ thuộc tất cả logits và có thể bão hòa khi xác suất gần 0 hoặc 1. Khi bão hòa, gradient theo input/activation có thể rất nhỏ dù đặc trưng vẫn có vai trò trong quyết định. Logit trực tiếp thường giữ tín hiệu gradient rõ hơn.

Điều này không có nghĩa mọi bài toán đều phải dùng logit. Có thể giải thích margin giữa hai lớp, log probability, loss hoặc scalar score khác; nhưng phải ghi rõ scalar target được dùng.

### 1.2. Explanation là một phép đo phụ thuộc mô hình

Heatmap được tính từ model, input, target class, layer và phương pháp. Thay đổi một trong các yếu tố này có thể làm heatmap khác.

Vì vậy, một hình heatmap không đầy đủ nếu thiếu:
- Model/checkpoint.
- Ảnh đầu vào và preprocessing.
- Target class hoặc scalar score.
- Tên target layer đối với Grad-CAM.
- Attribution method và tham số.
- Cách chuẩn hóa và hiển thị heatmap.

## 2. Saliency map: gradient theo pixel đầu vào

Saliency map cổ điển lấy gradient của class score theo input:

\[
S_{i,j,k}^{(c)}
=
\frac{\partial s_c(x)}
{\partial x_{i,j,k}}.
\]

Gradient cho biết một thay đổi rất nhỏ tại pixel/kênh tương ứng làm score lớp c thay đổi theo hướng nào, trong vùng lân cận của input hiện tại.

### 2.1. Độ lớn gradient

Một heatmap thường được tạo bằng độ lớn gradient và gộp theo channel:

\[
S_{i,j}^{(c)}
=
\max_k
\left|
\frac{\partial s_c(x)}
{\partial x_{i,j,k}}
\right|.
\]

Có thể dùng tổng hoặc chuẩn L2 qua channel thay cho max. Mỗi cách gộp tạo một bản đồ hơi khác; cần cố định cách dùng khi so sánh.

- Giá trị lớn: class score nhạy với thay đổi nhỏ ở pixel đó.
- Giá trị nhỏ: gradient cục bộ nhỏ tại pixel đó.
- Gradient có dấu dương: tăng input theo hướng tọa độ đó có xu hướng tăng score.
- Gradient có dấu âm: tăng input theo hướng tọa độ đó có xu hướng giảm score.

Với ảnh đã normalize theo mean/std, tọa độ input là tọa độ đã chuẩn hóa. Vì thế, dấu và độ lớn cần được diễn giải theo preprocessing đang dùng.

### 2.2. Saliency không phải vùng đối tượng một cách tự động

Gradient lớn có thể xuất hiện ở:
- Biên vật thể.
- Texture.
- Nền có tương quan với nhãn.
- Noise hoặc artifact.
- Pixel mà model rất nhạy nhưng không có ý nghĩa ngữ nghĩa.

Saliency map mô tả local sensitivity, không trực tiếp chỉ ra toàn bộ object hoặc nguyên nhân duy nhất của dự đoán.

### 2.3. Positive và negative saliency

Có thể giữ riêng:
- Positive attribution: gradient dương.
- Negative attribution: gradient âm.
- Absolute saliency: độ lớn, bỏ dấu.

Absolute map dễ tạo heatmap nổi bật nhưng làm mất hướng tác động. Khi mục tiêu là phân tích bằng chứng ủng hộ và phản đối một lớp, nên xem positive/negative maps riêng hoặc dùng một attribution method có quy ước dấu rõ ràng.

## 3. Các biến thể gradient attribution

### 3.1. Vanilla saliency

Vanilla saliency dùng trực tiếp gradient:

\[
S(x)=\left|\nabla_x s_c(x)\right|.
\]

Ưu điểm:
- Đơn giản.
- Tính toán nhanh, chỉ cần một backward pass.
- Có độ phân giải theo input.

Hạn chế:
- Dễ nhiễu.
- Có thể nhạy với các thay đổi nhỏ của input.
- Gradient có thể bão hòa hoặc không phản ánh đóng góp tích lũy.
- Khó diễn giải khi nhiều pixel tương tác phi tuyến.

### 3.2. Input × Gradient

Input-times-gradient nhân giá trị input với gradient:

\[
A(x)=x\odot\nabla_x s_c(x).
\]

Trực giác là kết hợp mức hiện diện của feature đầu vào với độ nhạy cục bộ của score. Với ảnh, có thể lấy absolute value và gộp theo channel để hiển thị.

Hạn chế:
- Phụ thuộc baseline/zero point của input representation.
- Nếu ảnh đã normalize, zero có thể không tương ứng ảnh đen.
- Không giải quyết hoàn toàn gradient saturation.
- Không nên gọi mọi pixel có attribution lớn là feature nhân quả.

### 3.3. SmoothGrad

SmoothGrad thêm noise nhỏ vào input nhiều lần rồi trung bình gradient:

\[
S_{\mathrm{smooth}}(x)
=
\frac{1}{N}
\sum_{n=1}^{N}
\left|
\nabla_x s_c(x+\epsilon_n)
\right|,
\qquad
\epsilon_n\sim\mathcal N(0,\sigma^2 I).
\]

Ý tưởng là giảm nhiễu cục bộ bằng cách lấy trung bình qua các input lân cận.

Tham số cần ghi:
- Số samples N.
- Noise standard deviation \(\sigma\).
- Đơn vị của input trước/sau normalization.
- Cách gộp channel và chuẩn hóa map.

Noise quá lớn có thể làm thay đổi nội dung ảnh hoặc nhãn; noise quá nhỏ có thể không làm mượt đáng kể.

### 3.4. Integrated Gradients

Integrated Gradients (IG) tích phân gradient dọc đường từ baseline \(x'\) đến input \(x\):

\[
IG_i(x)
=
(x_i-x'_i)
\int_0^1
\frac{\partial s_c(x'+\alpha(x-x'))}
{\partial x_i}
\,d\alpha.
\]

Có thể xấp xỉ bằng Riemann sum với M bước:

\[
IG_i(x)\approx
(x_i-x'_i)\frac{1}{M}
\sum_{m=1}^{M}
\frac{\partial s_c(x'+\frac{m}{M}(x-x'))}
{\partial x_i}.
\]

Baseline có thể là ảnh đen, ảnh mờ, ảnh trung tính hoặc một reference phù hợp với task. Baseline là lựa chọn quan trọng: các baseline khác nhau có thể tạo attribution khác nhau.

IG có thuộc tính completeness trong điều kiện lý thuyết phù hợp: tổng attribution xấp xỉ chênh lệch score giữa input và baseline. Đây là một kiểm tra hữu ích, nhưng không chứng minh attribution phản ánh causal importance.

### 3.5. So sánh nhanh

| Phương pháp | Dữ liệu cần | Đặc điểm | Giới hạn chính |
|---|---|---|---|
| Vanilla saliency | Input gradient | Nhanh, pixel-level | Nhiễu, local sensitivity |
| Input × Gradient | Input và gradient | Kết hợp giá trị input với gradient | Phụ thuộc tọa độ/baseline |
| SmoothGrad | Nhiều input có noise | Làm mượt gradient map | Nhiều forward/backward, phụ thuộc noise |
| Integrated Gradients | Input và baseline | Tích phân dọc đường | Baseline và số bước ảnh hưởng |
| Grad-CAM | Activation và gradient tại conv layer | Heatmap vùng, class-specific | Độ phân giải không gian thấp hơn |

## 4. Class Activation Mapping và Grad-CAM

### 4.1. CAM cổ điển

Class Activation Mapping (CAM) cổ điển áp dụng cho một số kiến trúc CNN có global average pooling (GAP) trước linear classifier.

Gọi \(A^k_{i,j}\) là activation của channel k tại vị trí (i,j), và \(w_k^c\) là trọng số classifier cho lớp c. CAM:

\[
M_{\mathrm{CAM}}^c(i,j)
=
\sum_k w_k^c A^k_{i,j}.
\]

CAM tạo bản đồ vị trí đóng góp cho class c. Tuy nhiên, nó yêu cầu kiến trúc classifier có cấu trúc phù hợp; không thể áp dụng nguyên công thức cho mọi CNN tùy ý.

### 4.2. Grad-CAM tổng quát hóa CAM

Grad-CAM (Gradient-weighted Class Activation Mapping) dùng gradient của class score theo activation maps để tính trọng số cho mỗi channel. Nhờ đó, có thể áp dụng cho nhiều kiến trúc CNN mà không cần thay classifier head theo cấu trúc CAM cổ điển.

Giả sử target convolutional layer có K activation maps:

\[
A^k\in\mathbb R^{H'\times W'}.
\]

Với class score \(s_c\), tính gradient:

\[
\frac{\partial s_c}{\partial A^k_{i,j}}.
\]

### 4.3. Trọng số channel của Grad-CAM

Grad-CAM lấy trung bình gradient theo không gian để tạo trọng số channel:

\[
\boxed{
\alpha_k^c
=
\frac{1}{Z}
\sum_{i=1}^{H'}
\sum_{j=1}^{W'}
\frac{\partial s_c}{\partial A^k_{i,j}},
}
\]

với \(Z=H'W'\).

\(\alpha_k^c\) biểu diễn mức độ channel k ảnh hưởng đến score lớp c theo gradient trung bình trên spatial locations.

### 4.4. Grad-CAM heatmap

Kết hợp activation maps với channel weights:

\[
\boxed{
L_{\mathrm{Grad-CAM}}^c
=
\operatorname{ReLU}
\left(
\sum_k \alpha_k^c A^k
\right).
}
\]

ReLU giữ các vùng có đóng góp dương theo công thức Grad-CAM, thường được diễn giải là vùng hỗ trợ class c.

Heatmap sau đó được:
1. Chuẩn hóa về khoảng phù hợp để hiển thị.
2. Upsample về kích thước ảnh đầu vào.
3. Overlay lên ảnh gốc bằng colormap có alpha.

Grad-CAM thường có độ phân giải \(H'\times W'\), nhỏ hơn ảnh gốc. Upsampling chỉ phóng to heatmap, không tạo thêm thông tin không gian mới.

### 4.5. Vì sao dùng gradient trung bình theo channel?

Gradient tại mỗi vị trí cho biết activation ở vị trí đó ảnh hưởng cục bộ đến class score. Grad-CAM gom các gradient theo spatial dimension để tạo một trọng số cho mỗi feature channel, sau đó kết hợp với activation map của channel đó.

Đây là một phép xấp xỉ tuyến tính cục bộ. Nó tạo heatmap gọn và dễ xem, nhưng có thể làm mất các tương tác phức tạp giữa channel và vị trí.

## 5. Chọn target layer cho Grad-CAM

Target layer ảnh hưởng mạnh đến heatmap.

### 5.1. Tầng convolution cuối

Một lựa chọn thường gặp là convolutional block cuối trước pooling/classifier:
- Có receptive field lớn và biểu diễn ngữ nghĩa cao.
- Có thông tin class-discriminative tương đối rõ.
- Thường cho localization map phù hợp để giải thích dự đoán cấp ảnh.

Ví dụ trong ResNet của torchvision, có thể thử block cuối như layer4[-1].conv2 hoặc output của layer4, tùy mục tiêu và module thực tế.

### 5.2. Tầng sâu và tầng nông

| Tầng | Đặc điểm activation | Heatmap thường thấy |
|---|---|---|
| Early conv | Cạnh, màu, texture cục bộ | Chi tiết hơn nhưng ít ngữ nghĩa |
| Middle block | Bộ phận và pattern trung gian | Cân bằng giữa chi tiết và ngữ nghĩa |
| Late block | Feature cấp cao, receptive field lớn | Class-specific hơn nhưng thô hơn |

Không có tầng tối ưu chung. Nên thử một số tầng và đánh giá bằng localization/faithfulness phù hợp.

### 5.3. Layer output hay layer input?

Hook có thể lấy output của convolution, residual block hoặc một module khác. Phải ghi rõ target layer và tensor được sử dụng. Nếu chọn output của block có nhiều nhánh hoặc tuple, cần viết adapter lấy đúng activation tensor.

### 5.4. Target class

Grad-CAM phụ thuộc class score. Có thể tạo:
- Heatmap cho predicted class.
- Heatmap cho ground-truth class.
- Heatmap cho một lớp đối chứng.

Nếu predicted class sai, Grad-CAM của predicted class giải thích vùng hỗ trợ dự đoán sai đó. Grad-CAM của ground-truth class giúp xem vùng nào có thể hỗ trợ lớp đúng nhưng model chưa sử dụng đủ.

## 6. Saliency map và Grad-CAM khác nhau thế nào?

| Tiêu chí | Saliency map | Grad-CAM |
|---|---|---|
| Gradient theo | Input pixels | Activation maps của target layer |
| Độ phân giải | Gần input resolution | Spatial resolution của layer, sau đó upsample |
| Output | Pixel sensitivity | Class-specific region map |
| Cần target layer | Không | Có |
| Chi phí | Thường một backward pass | Một forward và backward pass |
| Nhạy với | Input scaling, gradient noise | Layer selection, feature map resolution |
| Phù hợp | Phân tích pixel-level sensitivity | Xác định vùng ảnh hỗ trợ class score |

Hai phương pháp có thể bổ sung nhau. Nếu cả saliency và Grad-CAM đều nhấn mạnh vùng tương tự, đó là một dấu hiệu nhất quán giữa hai phép đo, nhưng không phải bằng chứng độc lập vì cả hai cùng phụ thuộc model và class score.

## 7. PyTorch: tạo vanilla saliency map

Ví dụ giả định model nhận batch ảnh và trả logits shape [B, num_classes]. Input đã được normalize giống preprocessing khi huấn luyện.

~~~python
import torch

def normalize_per_sample(heatmap, eps=1e-8):
    flat = heatmap.flatten(start_dim=1)
    minimum = flat.min(dim=1).values[:, None, None, None]
    maximum = flat.max(dim=1).values[:, None, None, None]
    return (heatmap - minimum) / (maximum - minimum).clamp_min(eps)

def vanilla_saliency(model, images, target_classes=None):
    model.eval()
    model.zero_grad(set_to_none=True)

    inputs = images.detach().clone().requires_grad_(True)
    logits = model(inputs)

    if target_classes is None:
        target_classes = logits.argmax(dim=1)

    scores = logits.gather(
        1, target_classes.view(-1, 1)
    ).sum()

    scores.backward()

    gradients = inputs.grad
    saliency = gradients.abs().amax(dim=1, keepdim=True)
    saliency = normalize_per_sample(saliency)

    return saliency.detach(), target_classes.detach(), logits.detach()
~~~

Hàm trả saliency shape [B,1,H,W] đã chuẩn hóa riêng từng ảnh. Việc chuẩn hóa theo từng sample giúp hiển thị nhưng làm mất khả năng so sánh độ lớn attribution tuyệt đối giữa các ảnh. Nếu cần so sánh scale, hãy giữ raw maps và dùng một normalization chung được định nghĩa trước.

### 7.1. Input × Gradient

~~~python
def input_times_gradient(model, images, target_classes=None):
    model.eval()
    model.zero_grad(set_to_none=True)

    inputs = images.detach().clone().requires_grad_(True)
    logits = model(inputs)

    if target_classes is None:
        target_classes = logits.argmax(dim=1)

    score = logits.gather(
        1, target_classes.view(-1, 1)
    ).sum()
    score.backward()

    attribution = inputs * inputs.grad
    heatmap = attribution.abs().sum(dim=1, keepdim=True)
    heatmap = normalize_per_sample(heatmap)

    return heatmap.detach(), target_classes.detach()
~~~

Nếu muốn giữ dấu, hãy lưu positive và negative contributions riêng trước khi lấy absolute value. Khi input được normalize, cần ghi rõ attribution đang tính trên normalized tensor.

## 8. PyTorch: Grad-CAM bằng forward hook

Grad-CAM cần activation của target layer và gradient của class score theo activation đó. Một forward hook có thể lưu activation; gọi retain_grad() trên activation cho phép đọc gradient sau backward.

~~~python
import torch
import torch.nn.functional as F

def grad_cam(model, target_layer, images, target_classes=None, eps=1e-8):
    model.eval()
    model.zero_grad(set_to_none=True)

    captured = {}

    def forward_hook(module, module_inputs, module_output):
        if not isinstance(module_output, torch.Tensor):
            raise TypeError("target_layer must return a Tensor")
        captured["activation"] = module_output
        module_output.retain_grad()

    handle = target_layer.register_forward_hook(forward_hook)

    try:
        grad_inputs = images.detach().requires_grad_(True)
        logits = model(grad_inputs)

        if target_classes is None:
            target_classes = logits.argmax(dim=1)
        else:
            target_classes = target_classes.to(logits.device, dtype=torch.long)

        class_scores = logits.gather(
            1, target_classes.view(-1, 1)
        ).sum()

        class_scores.backward()

        activations = captured["activation"]
        gradients = activations.grad

        if gradients is None:
            raise RuntimeError("No gradient captured for target activation")

        channel_weights = gradients.mean(
            dim=(2, 3), keepdim=True
        )

        cam = (channel_weights * activations).sum(
            dim=1, keepdim=True
        )
        cam = F.relu(cam)

        cam = F.interpolate(
            cam,
            size=grad_inputs.shape[-2:],
            mode="bilinear",
            align_corners=False,
        )

        cam = normalize_per_sample(cam, eps=eps)

        return cam.detach(), target_classes.detach(), logits.detach()

    finally:
        handle.remove()
~~~

Các giả định của ví dụ:
- Target layer trả một Tensor shape [B,K,H',W'].
    - Model trả logits Tensor shape [B,num_classes].
    - Input được bật requires_grad để activation vẫn có gradient kể cả khi backbone đã freeze.
- Target layer được gọi đúng một lần trong forward.
- Model ở eval mode để BatchNorm/Dropout không làm thay đổi hành vi giữa các lần chạy.
- Không bọc forward/backward trong torch.no_grad() hoặc inference_mode().

Với kiến trúc có nhiều output hoặc target layer trả tuple, cần sửa hook để lấy đúng tensor. Với model có gradient checkpointing hoặc custom autograd, cần kiểm tra activation gradient có được giữ đúng hay không.

### 8.1. Chọn target layer trong ResNet

Ví dụ minh họa với model ResNet của torchvision:

~~~python
# Ví dụ: target_layer = model.layer4[-1]
target_layer = model.layer4[-1]

cam, target_classes, logits = grad_cam(
    model=model,
    target_layer=target_layer,
    images=images,
)
~~~

Có thể chọn một convolution bên trong block, chẳng hạn convolution cuối, nếu muốn giải thích activation cụ thể. Khi dùng output của residual block, heatmap phản ánh feature sau khi các nhánh đã được kết hợp.

## 9. Tạo overlay trên ảnh gốc

Heatmap Grad-CAM thường được overlay lên ảnh RGB để xem vùng nổi bật. Cần dùng ảnh đã denormalize theo đúng mean/std khi model được train.

Ví dụ minh họa một ảnh trong batch:

~~~python
import numpy as np
import matplotlib.pyplot as plt

def denormalize_image(image_tensor, mean, std):
    mean = image_tensor.new_tensor(mean).view(-1, 1, 1)
    std = image_tensor.new_tensor(std).view(-1, 1, 1)
    image = image_tensor * std + mean
    return image.clamp(0.0, 1.0)

def show_cam_overlay(image_tensor, cam_tensor, mean, std, alpha=0.4):
    image = denormalize_image(image_tensor.detach().cpu(), mean, std)
    image = image.permute(1, 2, 0).numpy()

    heatmap = cam_tensor.detach().cpu().squeeze().numpy()

    plt.figure(figsize=(7, 7))
    plt.imshow(image)
    plt.imshow(heatmap, cmap="jet", alpha=alpha, vmin=0.0, vmax=1.0)
    plt.axis("off")
    plt.tight_layout()
    plt.show()
~~~

Colormap chỉ là cách mã hóa giá trị, không làm attribution chính xác hơn. Jet có thể tạo cảm giác tương phản mạnh; khi chuẩn bị hình cho báo cáo, có thể chọn colormap perceptually uniform và luôn kèm colorbar hoặc chú giải.

### 9.1. Hiển thị ba panel

Một hình so sánh nên có:
1. Ảnh gốc.
2. Heatmap độc lập.
3. Overlay.

Không nên chỉ hiển thị overlay vì màu ảnh và alpha có thể che mất cấu trúc của heatmap. Giữ cùng color scale khi so sánh nhiều ảnh hoặc nhiều model.

## 10. SmoothGrad bằng PyTorch

SmoothGrad lặp nhiều lần với noise và trung bình absolute gradients. Ví dụ dưới đây minh họa cho một batch; noise standard deviation tính theo scale của tensor đầu vào.

~~~python
def smoothgrad(model, images, target_classes=None,
               num_samples=30, noise_std=0.1):
    model.eval()

    if target_classes is None:
        with torch.no_grad():
            target_classes = model(images).argmax(dim=1)

    accumulated = torch.zeros_like(images)

    for _ in range(num_samples):
        noise = torch.randn_like(images) * noise_std
        noisy_images = (images + noise).detach().requires_grad_(True)

        model.zero_grad(set_to_none=True)
        logits = model(noisy_images)
        scores = logits.gather(
            1, target_classes.view(-1, 1)
        ).sum()
        scores.backward()

        accumulated += noisy_images.grad.detach().abs()

    saliency = accumulated / num_samples
    saliency = saliency.amax(dim=1, keepdim=True)
    saliency = normalize_per_sample(saliency)

    return saliency.detach(), target_classes.detach()
~~~

Nếu input đã chuẩn hóa theo channel, noise có cùng std cho mọi channel có thể không phù hợp. Có thể đặt noise scale theo channel hoặc theo độ lệch chuẩn của input distribution. Nên thử vài mức nhỏ và kiểm tra ảnh noisy có còn giữ semantics/nhãn hay không.

## 11. Integrated Gradients bằng PyTorch

Ví dụ dùng baseline và số bước nội suy M. Mô hình cần khả vi theo input và trả logits.

~~~python
def integrated_gradients(model, images, target_classes=None,
                         baseline=None, steps=64):
    model.eval()

    if baseline is None:
        baseline = torch.zeros_like(images)
    else:
        baseline = baseline.to(images.device)

    if target_classes is None:
        with torch.no_grad():
            target_classes = model(images).argmax(dim=1)

    delta = images - baseline
    accumulated_gradients = torch.zeros_like(images)

    for step in range(1, steps + 1):
        alpha = step / steps
        interpolated = (
            baseline + alpha * delta
        ).detach().requires_grad_(True)

        model.zero_grad(set_to_none=True)
        logits = model(interpolated)
        scores = logits.gather(
            1, target_classes.view(-1, 1)
        ).sum()
        scores.backward()

        accumulated_gradients += interpolated.grad.detach()

    average_gradients = accumulated_gradients / steps
    attributions = delta * average_gradients

    return attributions.detach(), target_classes.detach()
~~~

Baseline zero trong ví dụ là zero trên tọa độ tensor đầu vào. Nếu ảnh đã normalize, zero có thể tương ứng ảnh có pixel gần mean training, không phải ảnh đen. Chọn baseline theo ý nghĩa bài toán và báo rõ lựa chọn đó.

## 12. Đọc và diễn giải heatmap đúng cách

Khi xem heatmap, hãy trả lời những câu hỏi cụ thể:

- Model đang giải thích class nào?
- Heatmap nằm trên vùng đối tượng hay trên nền?
- Có tập trung vào watermark, chữ, viền ảnh hoặc artifact không?
- Các vùng nổi bật có hợp lý với kiến thức domain không?
- Heatmap có thay đổi khi đổi target class?
- Heatmap có ổn định qua các phép biến đổi giữ nhãn?
- Một model khác hoặc checkpoint khác có tạo vùng tương tự không?

### 12.1. Heatmap không phải segmentation mask

Grad-CAM thường làm nổi bật vùng hỗ trợ class score, không phải ranh giới pixel chính xác của vật thể. Một object có thể được nhận diện từ một phần nhỏ có tính phân biệt cao; heatmap không nhất thiết phủ toàn bộ object.

Không nên đánh giá Grad-CAM bằng pixel IoU mà không nêu rõ cách threshold, ground-truth mask và mục tiêu localization.

### 12.2. Heatmap không chứng minh quan hệ nhân quả

Một vùng nổi bật có thể tương quan với score, nhưng chưa chắc việc loại bỏ vùng đó sẽ làm quyết định thay đổi theo cách dự đoán. Feature interactions, redundancy và out-of-distribution masking có thể làm phép thử perturbation khó diễn giải.

Muốn đánh giá faithfulness, cần thêm deletion/insertion hoặc intervention tests có kiểm soát.

## 13. Sanity checks cho explanation methods

Một explanation method có thể tạo heatmap đẹp ngay cả khi ít phụ thuộc vào model đã học. Vì vậy, cần kiểm tra explanation có phản ánh model hay không.

### 13.1. Parameter randomization test

Ngẫu nhiên hóa weights của model theo từng tầng hoặc toàn bộ model, sau đó tạo lại saliency/Grad-CAM.

Nếu explanation gần như không đổi sau khi weights bị randomize, heatmap có thể chủ yếu phản ánh image structure hoặc prior của phương pháp, thay vì learned parameters.

Có thể thực hiện:
- Randomize classifier head.
- Randomize các tầng sâu trước.
- Randomize dần từ cuối về đầu.
- Randomize toàn bộ weights.

Khi randomize từng tầng, cần giữ rõ thứ tự và cùng input/target class để so sánh.

### 13.2. Label randomization test

Huấn luyện model trên labels được xáo trộn. Nếu model không học được quan hệ có ý nghĩa, explanation của nó không nên giống hệt explanation từ model huấn luyện trên labels thật một cách có hệ thống.

Đây là kiểm tra tốn kém hơn nhưng giúp đánh giá explanation có nhạy với learned task hay không.

### 13.3. Class sensitivity

Tạo Grad-CAM cho nhiều target classes trên cùng ảnh. Nếu mọi lớp đều có heatmap gần như giống hệt nhau, cần kiểm tra:
- Target score có được truyền đúng không?
- Hook có lấy đúng layer không?
- Gradient có thực sự thay đổi theo class không?
- Method có bị chi phối bởi cấu trúc input hơn model không?

### 13.4. Sanity check không phải chứng minh đầy đủ

Một method vượt qua randomization test vẫn có thể không faithful trong mọi trường hợp. Cần kết hợp nhiều phép đánh giá và kiểm tra theo task.

## 14. Faithfulness: deletion và insertion tests

Faithfulness hỏi liệu vùng được attribution đánh giá cao có thật sự ảnh hưởng đến model output theo phép can thiệp đã định nghĩa hay không.

### 14.1. Deletion test

Quy trình:
1. Xếp hạng pixel/patch theo attribution từ cao xuống thấp.
2. Lần lượt xóa hoặc thay các pixel/patch quan trọng nhất bằng baseline.
3. Đo class score sau mỗi bước.
4. Vẽ score theo tỷ lệ pixel/patch đã thay đổi.

Nếu score giảm nhanh khi xóa vùng được attribution đánh giá cao, điều đó hỗ trợ giả thuyết attribution có liên hệ với score trong phép can thiệp này.

### 14.2. Insertion test

Bắt đầu từ baseline image, lần lượt đưa các pixel/patch có attribution cao trở lại. Theo dõi class score tăng nhanh đến đâu.

Deletion và insertion có thể cho góc nhìn bổ sung, nhưng kết quả phụ thuộc baseline và cách perturb.

### 14.3. Pitfalls của perturbation tests

- Zeroing pixel có thể tạo ảnh bất thường.
- Blur có thể làm thay đổi cả vùng lân cận.
- Inpainting model có thể tự tạo nội dung mới.
- Patch size và thứ tự xóa ảnh hưởng đường cong.
- Score có thể giảm vì perturbation gây OOD, không phải vì vùng đó là bằng chứng mục tiêu.

Nên so nhiều baseline/perturbation operators và có control random-order hoặc least-important-first.

## 15. Localization và đối chiếu vùng ảnh

Nếu có bounding boxes hoặc segmentation masks, có thể kiểm tra heatmap có trùng với vùng đối tượng không.

### 15.1. Pointing game

Lấy vị trí heatmap có giá trị lớn nhất. Một hit được tính nếu điểm đó nằm trong bounding box ground truth.

Pointing game đơn giản, nhưng chỉ kiểm tra điểm cực đại; không đánh giá toàn bộ heatmap.

### 15.2. Thresholded IoU

Chuẩn hóa heatmap, threshold thành binary mask rồi so với ground-truth segmentation mask:

\[
IoU=
\frac{|M_{\mathrm{pred}}\cap M_{\mathrm{gt}}|}
{|M_{\mathrm{pred}}\cup M_{\mathrm{gt}}|}.
\]

Kết quả phụ thuộc threshold. Cần chọn threshold trên validation hoặc báo curve theo nhiều threshold, không chọn threshold tối ưu trên test.

### 15.3. Localization không đồng nghĩa faithfulness

Một heatmap có thể nằm đúng object nhưng không phản ánh những feature model thật sự dùng; ngược lại, model có thể dùng một bộ phận nhỏ của object và heatmap không phủ toàn bộ segmentation mask.

Nên báo localization và faithfulness như hai khía cạnh riêng.

## 16. Stability và robustness của heatmap

Một explanation đáng tin nên có mức ổn định hợp lý khi input thay đổi nhẹ nhưng semantics được giữ.

Có thể thử:
- Resize/crop nhỏ.
- Thay đổi brightness/contrast nhẹ.
- Nhiễu nhỏ.
- JPEG compression.
- Color perturbations phù hợp task.
- Các checkpoint có performance gần nhau.
- Thay target layer hoặc attribution method.

### 16.1. Similarity giữa heatmaps

Có thể đo:
- Pearson/Spearman correlation.
- Structural Similarity (SSIM).
- Rank correlation của pixel/patch attribution.
- IoU sau threshold.
- Cosine similarity của vectorized heatmaps.

Cần căn chỉnh spatial coordinates trước khi so sánh. Hai ảnh sau crop/resize phải được ánh xạ về cùng frame nếu muốn so heatmap.

### 16.2. Stability không có nghĩa explanation phải bất biến tuyệt đối

Nếu biến đổi làm thay đổi bằng chứng thị giác hoặc target score, heatmap có thể thay đổi hợp lý. Stability test phải dùng transformations giữ nhãn và mục tiêu được định nghĩa trước.

## 17. Những lỗi thường gặp khi tạo saliency và Grad-CAM

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng softmax probability bão hòa làm target | Gradient có thể rất nhỏ | Thử class logit hoặc score phù hợp |
| Không chỉ định target class | Khó tái lập hoặc giải thích nhầm lớp | Truyền class index rõ ràng |
| Gọi model trong no-grad/inference mode | Không lấy được gradients | Bật autograd cho explanation pass |
| Dùng model.train() toàn mạng | Dropout/BatchNorm làm output thay đổi | Dùng eval mode khi tạo explanation chuẩn |
| Hook sai layer | Heatmap không phù hợp hoặc không có gradient | Kiểm tra activation shape và layer name |
| Hook output là tuple nhưng xử lý như Tensor | Lỗi runtime hoặc attribution sai | Viết adapter lấy đúng tensor |
| Không remove hook | Hook cũ tích lũy qua nhiều lần gọi | Remove handle trong finally |
| Không retain gradient trên activation | activation.grad không có giá trị | Gọi retain_grad() trong forward hook |
| Upsample rồi xem như pixel-accurate | Tạo cảm giác độ phân giải giả | Ghi rõ native feature-map resolution |
| Normalize từng ảnh rồi so màu trực tiếp | Mất thông tin scale giữa mẫu | Giữ raw maps và dùng scale chung khi cần |
| Overlay trên ảnh normalized | Màu ảnh sai | Denormalize theo preprocessing |
| Chỉ nhìn heatmap đẹp | Bỏ qua faithfulness | Randomization, deletion/insertion, localization |
| Gọi heatmap là causal explanation | Diễn giải quá mức | Mô tả là attribution/sensitivity visualization |
| Threshold trên test | Selection bias | Chọn threshold trên validation |

## 18. Quy trình thực nghiệm đề xuất

1. Xác định model, checkpoint, input preprocessing và class label mapping.
2. Chọn target class: predicted, ground truth hoặc class đối chứng.
3. Tạo vanilla saliency baseline.
4. Tạo Grad-CAM từ một hoặc nhiều target layers.
5. So sánh với input × gradient, SmoothGrad hoặc Integrated Gradients khi phù hợp.
6. Denormalize ảnh và tạo panel original/heatmap/overlay.
7. Kiểm tra class sensitivity và activation/gradient shapes.
8. Chạy parameter randomization và label randomization sanity checks.
9. Đánh giá deletion/insertion với nhiều perturbation baselines.
10. Đánh giá localization nếu có bounding boxes/masks.
11. Đánh giá stability trên transformations giữ nhãn.
12. Phân tích theo class, domain, subgroup và lỗi dự đoán.
13. Lưu method settings, target layer, target class và visualization parameters.
14. Báo giới hạn và không suy diễn quan hệ nhân quả từ heatmap đơn lẻ.

### 18.1. Bảng kết quả gợi ý

| Model/method | Target layer | Target class | Sanity | Faithfulness | Localization | Stability |
|---|---|---|---|---|---|---|
| Vanilla saliency | Input | ... | ... | ... | ... | ... |
| SmoothGrad | Input | ... | ... | ... | ... | ... |
| Integrated Gradients | Input | ... | ... | ... | ... | ... |
| Grad-CAM | Last conv block | ... | ... | ... | ... | ... |
| Grad-CAM | Middle block | ... | ... | ... | ... | ... |

Không có một metric tổng hợp duy nhất đại diện đầy đủ chất lượng explanation. Nên báo từng chiều và mô tả protocol đo.

## 19. Ví dụ ứng dụng theo modality và lĩnh vực

### 19.1. Phân loại ảnh sản phẩm

Grad-CAM có thể cho biết model dựa vào logo, nhãn, hình dáng hay nền. Nếu heatmap tập trung vào watermark hoặc phông nền, cần kiểm tra source split và counterfactual như thay nền/che watermark có giữ nhãn.

### 19.2. Ảnh y tế

Saliency/Grad-CAM có thể hỗ trợ chuyên gia xem vùng ảnh liên quan đến dự đoán. Cần đánh giá theo thiết bị, bệnh viện, chất lượng ảnh và subgroup. Heatmap không thay thế đọc ảnh chuyên môn hoặc xác nhận lâm sàng.

### 19.3. Ảnh vệ tinh

Heatmap có thể làm nổi bật vùng địa hình, cấu trúc công trình hoặc vùng nền. Kiểm tra theo mùa, cảm biến, độ phân giải và địa lý để phát hiện shortcut theo nguồn ảnh.

### 19.4. Video

Có thể áp dụng Grad-CAM cho từng frame hoặc feature maps không gian-thời gian. Khi dùng video model, cần xác định target layer có trục thời gian và cách tổng hợp heatmap theo frame. Một frame nổi bật không giải thích toàn bộ temporal evidence.

### 19.5. Audio và chuỗi thời gian

Ý tưởng gradient attribution có thể áp dụng trên spectrogram hoặc tensor thời gian. Với audio, heatmap có thể là time-frequency saliency; với time series, attribution theo timestep/feature. Cần giữ preprocessing và semantics modality; Grad-CAM ảnh không thể áp dụng nguyên xi nếu không có spatial feature maps phù hợp.

## 20. Bài tập tự luyện

**Bài 1 — Vanilla saliency.** Một classifier có logit lớp mèo là \(s_c(x)\). Hãy viết công thức saliency theo pixel và giải thích dấu dương/âm của gradient.

**Bài 2 — Target score.** Vì sao nhiều implementation dùng class logit thay vì softmax probability để tạo gradient map? Nêu một trường hợp có thể chọn scalar target khác.

**Bài 3 — Grad-CAM.** Với activation tensor có K channels và kích thước \(H'\times W'\), hãy viết công thức channel weight \(\alpha_k^c\) và Grad-CAM heatmap.

**Bài 4 — Chọn layer.** Heatmap từ tầng đầu rất chi tiết nhưng không tập trung vào đối tượng; tầng cuối tập trung đúng đối tượng nhưng thô. Hãy giải thích trade-off và đề xuất cách báo cáo.

**Bài 5 — Hook và gradient.** Vì sao forward hook cần gọi retain_grad() trên activation? Vì sao phải remove hook sau khi tính Grad-CAM?

**Bài 6 — Sanity checks.** Một saliency map gần như không đổi khi randomize toàn bộ model weights. Điều này gợi ý vấn đề gì? Hãy đề xuất thêm một phép sanity test.

**Bài 7 — Faithfulness và localization.** Một Grad-CAM có IoU thấp với segmentation mask nhưng deletion test cho thấy score giảm mạnh khi xóa vùng nổi bật. Hai kết quả này có mâu thuẫn không? Giải thích.

**Bài 8 — Thiết kế benchmark.** Bạn đánh giá CNN phân loại lỗi bề mặt. Hãy thiết kế so sánh vanilla saliency, SmoothGrad và Grad-CAM; chọn target layers/classes, sanity tests, deletion/insertion, localization, stability, subgroup analysis và cách lưu protocol.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. \(S_{i,j,k}^{(c)}=\partial s_c(x)/\partial x_{i,j,k}\). Gradient dương nghĩa tăng tọa độ pixel theo hướng đó làm score tăng cục bộ; gradient âm nghĩa score giảm cục bộ.
2. Softmax có thể bão hòa và phụ thuộc các logits khác; class logit thường giữ gradient trực tiếp hơn. Có thể dùng margin giữa hai class hoặc một scalar score nghiệp vụ để so sánh hai lớp.
3. \(\alpha_k^c=(1/Z)\sum_{i,j}\partial s_c/\partial A^k_{i,j}\); \(L^c=\operatorname{ReLU}(\sum_k\alpha_k^c A^k)\).
4. Tầng đầu giữ chi tiết không gian nhưng ít ngữ nghĩa; tầng cuối có ngữ nghĩa cao hơn nhưng feature map thô. Báo cả hai, nêu target layer và đánh giá localization/faithfulness phù hợp.
5. Activation là non-leaf tensor nên gradient không được lưu mặc định; retain_grad() yêu cầu autograd giữ gradient của nó. Remove hook tránh hook tích lũy và làm thay đổi các lần forward sau.
6. Method có thể không nhạy với learned parameters và chủ yếu phản ánh image prior. Thử randomize từng layer theo thứ tự hoặc train model với labels bị shuffle.
7. Không nhất thiết mâu thuẫn. Grad-CAM có thể đánh dấu một phần nhỏ thật sự ảnh hưởng score, không phủ toàn object; IoU đo overlap với mask còn deletion đo score sensitivity theo perturbation. Kiểm tra baseline/perturbation và threshold.
8. Dùng cùng checkpoint/input/preprocessing; predicted và ground-truth target classes; Grad-CAM trên middle/last conv layers; parameter/label randomization; deletion/insertion với blur/mean baseline và random-order control; pointing game/IoU nếu có masks; stability với biến đổi giữ nhãn; báo theo loại lỗi, camera, nền và nhiều seeds/checkpoints; lưu layer, target, noise, baseline, thresholds và code version.

</details>

## Ghi nhớ khi áp dụng

- Saliency map dùng gradient class score theo input pixels; nó đo local sensitivity chứ không tự động là segmentation mask.
- Grad-CAM dùng gradient theo activation maps của convolutional target layer để tạo heatmap class-specific.
- Grad-CAM channel weight là spatial average của gradient; heatmap là ReLU của tổng activation có trọng số.
- Target class, scalar score, target layer, preprocessing và cách normalize đều ảnh hưởng kết quả.
- Tầng sâu thường giàu ngữ nghĩa nhưng heatmap thô; tầng nông chi tiết hơn nhưng ít class-specific hơn.
- Giữ model ở eval mode nhưng không tắt autograd; Grad-CAM cần activation gradients.
- Denormalize ảnh trước overlay và ghi rõ native resolution của feature map.
- Kiểm tra explanation bằng parameter/label randomization, deletion/insertion, localization và stability.
- Localization, faithfulness và visual plausibility là các khía cạnh khác nhau; không dùng một metric thay thế tất cả.
- Heatmap là công cụ kiểm tra hành vi mô hình, không phải bằng chứng nhân quả độc lập.
