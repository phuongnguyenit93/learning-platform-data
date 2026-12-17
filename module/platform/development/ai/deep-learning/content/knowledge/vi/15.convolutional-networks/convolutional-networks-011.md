# Trực quan hóa filter, activation và lỗi của mạng CNN

Một mạng tích chập (CNN) biến đổi ảnh hoặc tensor đầu vào qua nhiều lớp convolution, activation, pooling và normalization. Sau khi huấn luyện, các trọng số bên trong mạng không còn là những con số trừu tượng: ta có thể quan sát **filter đã học**, **activation map tại từng tầng** và **vùng đầu vào liên quan đến một dự đoán**. Khi đặt những hình ảnh này cạnh các ví dụ dự đoán sai, chúng trở thành công cụ hữu ích để hiểu mô hình đang phản ứng với tín hiệu nào và mắc lỗi trong điều kiện nào.

Tuy nhiên, ba loại trực quan hóa trả lời ba câu hỏi khác nhau:

- **Filter visualization:** các kernel tích chập có trọng số như thế nào?
- **Activation visualization:** một đầu vào cụ thể kích hoạt những kênh và vị trí nào ở một tầng?
- **Prediction explanation / error visualization:** bằng chứng nào trong đầu vào có liên quan đến điểm số dự đoán, và mẫu FP/FN có đặc điểm gì?

Không nên xem một filter giống cạnh hoặc một heatmap sáng là bằng chứng mô hình đã hiểu đúng khái niệm. Trực quan hóa là công cụ kiểm tra và hình thành giả thuyết; cần kết hợp với metric, dữ liệu đối chứng, phân tích lỗi và thí nghiệm xác nhận.

Bài học thuộc chương **Mạng tích chập** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua thực nghiệm. Trọng tâm ở đây là CNN và cách đọc các tensor nội bộ, đồng thời mở rộng nguyên tắc sang spectrogram, chuỗi thời gian và các đầu vào có cấu trúc dạng lưới.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Đọc shape của kernel convolution và giải thích ý nghĩa các chiều đầu vào/đầu ra.
2. Trực quan hóa filter ở lớp đầu và nhận biết giới hạn khi filter có nhiều kênh.
3. Thu thập, chọn và hiển thị activation map của một mẫu qua các tầng CNN.
4. Liên hệ kích thước feature map với stride, padding, pooling và receptive field.
5. Tính và trực quan hóa Grad-CAM cho một lớp mục tiêu.
6. Phân biệt activation map, saliency map, Grad-CAM và occlusion map.
7. Hiển thị FP, FN, nhầm lẫn đa lớp và lỗi của object detection/segmentation.
8. Phân tích lỗi theo slice, tránh các bẫy diễn giải và xác nhận giả thuyết bằng thực nghiệm.

## 1. Ba cấp độ quan sát một CNN

Một CNN thường có dạng tổng quát:

\[
\mathbf x
\rightarrow \operatorname{Conv}_1
\rightarrow \operatorname{Activation}
\rightarrow \operatorname{Pool}
\rightarrow \cdots
\rightarrow \operatorname{Head}
\rightarrow \mathbf z.
\]

Trong đó \(\mathbf x\) là ảnh/tensor đầu vào, \(\mathbf z\) là logits hoặc đầu ra dự đoán. Mỗi tầng convolution tạo ra nhiều kênh đặc trưng; mỗi kênh có thể được xem như một bản đồ phản hồi theo không gian.

| Đối tượng | Tensor/đại lượng | Câu hỏi có thể trả lời | Điều không thể kết luận trực tiếp |
|---|---|---|---|
| Filter/kernel | Trọng số học được của Conv2d | Tầng đầu có trọng số phản ứng với cấu trúc không gian nào? | Filter trông giống cạnh không chứng minh mô hình dùng cạnh đó cho mọi dự đoán. |
| Activation map | Đầu ra của một tầng với một input | Kênh nào phản hồi ở vị trí nào trong mẫu này? | Activation cao không tự chứng minh đó là bằng chứng quan trọng cho lớp mục tiêu. |
| Saliency/Grad-CAM | Gradient hoặc bản đồ quy kết liên quan đến score | Vùng nào có liên hệ với score theo phương pháp giải thích đã chọn? | Không phải lời giải thích nhân quả tuyệt đối. |
| Error gallery | Mẫu FP/FN, nhãn, score và metadata | Lỗi lặp lại ở nhóm/điều kiện nào? | Một vài ảnh ví dụ không đủ đại diện cho toàn bộ phân phối. |

Nên bắt đầu từ câu hỏi cụ thể. Nếu muốn biết tầng đầu học filter ra sao, xem kernel. Nếu muốn biết một ảnh cụ thể kích hoạt tầng nào, xem activation. Nếu muốn biết vùng nào có liên quan đến score của lớp dự đoán, dùng Grad-CAM hoặc phương pháp attribution phù hợp. Nếu muốn biết mô hình thất bại ở đâu, tạo error gallery và thống kê theo nhóm.

## 2. Đọc cấu trúc filter của convolution

Với convolution thông thường trong PyTorch, tensor trọng số có shape:

\[
\boxed{
W\in\mathbb R^{C_{\mathrm{out}}\times C_{\mathrm{in}}\times K_H\times K_W}.
}
\]

- \(C_{\mathrm{in}}\): số kênh đầu vào.
- \(C_{\mathrm{out}}\): số filter/kênh đầu ra.
- \(K_H,K_W\): chiều cao và chiều rộng kernel.

Mỗi filter đầu ra kết hợp thông tin từ các kênh đầu vào để tạo một feature map. Với ảnh RGB, lớp convolution đầu tiên thường có \(C_{\mathrm{in}}=3\); một filter có ba mặt phẳng trọng số tương ứng ba kênh màu. **Không phải** mỗi filter chỉ là một ma trận 2D duy nhất nếu đầu vào có nhiều kênh.

Với grouped convolution, mỗi filter chỉ kết nối với một nhóm kênh đầu vào. Với depthwise convolution, mỗi kênh đầu vào có filter riêng theo cấu hình groups; vì vậy cách diễn giải kết nối khác convolution đầy đủ.

### 2.1. Vì sao filter lớp đầu đôi khi giống cạnh hoặc texture?

Ở lớp đầu, receptive field còn nhỏ và đầu vào gần với pixel. Một số filter được học có thể phản hồi mạnh với:

- Chuyển tiếp sáng/tối theo một hướng.
- Cạnh ngang, dọc hoặc chéo.
- Màu sắc hoặc tương phản giữa các kênh.
- Texture cục bộ, góc hoặc mẫu tần số thấp/cao.

Đây là quan sát thường gặp, không phải luật bắt buộc. Filter phụ thuộc dữ liệu, kiến trúc, khởi tạo, augmentation, regularization và quá trình tối ưu. Một kernel có hình dáng khó đọc vẫn có thể hữu ích trong tổ hợp nhiều kênh.

### 2.2. Hiển thị trọng số đúng thang giá trị

Trọng số convolution thường có cả giá trị âm và dương. Khi hiển thị, một cách đơn giản là dùng thang màu phân kỳ với tâm ở 0 và giới hạn đối xứng:

\[
v_{\max}=\max_{i,j}|W_{i,j}|,
\qquad
v_{\min}=-v_{\max}.
\]

Điều này giúp phân biệt trọng số dương và âm. Nếu chuẩn hóa min-max riêng cho từng filter, hình ảnh dễ nhìn hơn nhưng **mất khả năng so sánh độ lớn tuyệt đối giữa các filter**. Nên ghi rõ cách scale được dùng.

Với RGB, có thể hiển thị từng kênh trọng số bằng các heatmap riêng. Ghép ba mặt phẳng thành một ảnh RGB đôi khi hữu ích để quan sát, nhưng trọng số âm/dương không phải màu sắc mà camera sẽ nhìn thấy; không nên đọc ảnh ghép như một patch màu thông thường.

### 2.3. Code PyTorch: xem filter của lớp Conv2d đầu tiên

~~~python
import torch
import matplotlib.pyplot as plt

# model đã được khởi tạo và nạp checkpoint đã huấn luyện.
conv = next(
    module for module in model.modules()
    if isinstance(module, torch.nn.Conv2d)
)

weights = conv.weight.detach().cpu()
out_channels, in_channels, kernel_h, kernel_w = weights.shape

n_filters = min(out_channels, 8)
fig, axes = plt.subplots(
    n_filters, in_channels,
    figsize=(2.2 * in_channels, 2.0 * n_filters),
    squeeze=False,
)

for filter_id in range(n_filters):
    for channel_id in range(in_channels):
        kernel = weights[filter_id, channel_id]
        scale = kernel.abs().max().item()
        if scale == 0:
            scale = 1.0

        axes[filter_id, channel_id].imshow(
            kernel,
            cmap="RdBu_r",
            vmin=-scale,
            vmax=scale,
        )
        axes[filter_id, channel_id].set_title(
            f"filter {filter_id}, input ch {channel_id}"
        )
        axes[filter_id, channel_id].axis("off")

plt.tight_layout()
plt.show()
~~~

Đoạn mã lấy convolution đầu tiên theo thứ tự duyệt module. Với mô hình có stem phức tạp, cần chọn đúng module thay vì giả định module đầu tiên luôn là tầng cần xem. Nếu convolution dùng groups, hãy diễn giải các kênh theo cấu trúc kết nối thực tế.

**Lưu ý:** cần nạp đúng checkpoint và đặt model ở chế độ eval nếu tiếp tục tạo các activation để đối chiếu. Việc đọc trọng số không cần forward pass.

## 3. Activation map: một input kích hoạt tầng như thế nào?

Với đầu vào ảnh theo định dạng PyTorch \([B,C,H,W]\), đầu ra convolution thường có dạng:

\[
A\in\mathbb R^{B\times C_{\mathrm{out}}\times H'\times W'}.
\]

Với một mẫu \(b\) và kênh \(k\), activation map là:

\[
A_{b,k,:,:}\in\mathbb R^{H'\times W'}.
\]

Mỗi bản đồ cho biết phản hồi của kênh đó tại các vị trí không gian của feature map. Activation sau ReLU thường không âm; activation trước ReLU có thể có giá trị âm và dương.

Một activation map có thể:

- Tập trung ở vùng có cạnh, texture hoặc cấu trúc nhất định.
- Phản hồi rộng trên nhiều vùng.
- Gần như bằng 0 với mẫu hiện tại.
- Có pattern thay đổi qua các tầng do pooling và receptive field tăng.

**Activation cao không đồng nghĩa feature đó quyết định dự đoán.** Một kênh có thể phản hồi mạnh nhưng không ảnh hưởng nhiều đến logit mục tiêu; ngược lại, tín hiệu yếu nhưng kết hợp với các kênh khác có thể quan trọng.

### 3.1. Chọn layer và channel

Khi xem activation, cần ghi rõ:

- Tên layer/module và vị trí trong mạng.
- Mẫu input và sample ID.
- Channel index.
- Tensor được lấy trước hay sau activation (ReLU/GELU).
- Model ở train hay eval.
- Preprocessing và kích thước ảnh đầu vào.

Các tầng nông thường có feature map lớn, chi tiết không gian rõ hơn. Các tầng sâu thường có feature map nhỏ hơn, receptive field lớn hơn và phản ánh đặc trưng trừu tượng hơn. Tuy nhiên, “trừu tượng hơn” không có nghĩa mỗi channel tương ứng một đối tượng/khái niệm dễ gọi tên.

### 3.2. Receptive field và kích thước feature map

Kích thước đầu ra của convolution một chiều (áp dụng riêng cho chiều cao và chiều rộng) là:

\[
\boxed{
H_{\mathrm{out}}
=
\left\lfloor
\frac{H_{\mathrm{in}}+2P-D(K-1)-1}{S}+1
\right\rfloor,
}
\]

trong đó \(K\) là kernel size, \(S\) là stride, \(P\) là padding và \(D\) là dilation.

Ví dụ \(H_{\mathrm{in}}=32,K=3,S=1,P=1,D=1\):

\[
H_{\mathrm{out}}
=\left\lfloor\frac{32+2-2-1}{1}+1\right\rfloor
=32.
\]

Nếu tiếp theo dùng pooling \(2\times2\), stride 2, feature map có thể giảm từ \(32\times32\) xuống \(16\times16\).

Receptive field là vùng đầu vào có thể ảnh hưởng đến một activation tại tầng hiện tại. Khi đi sâu qua convolution/pooling, receptive field thường tăng; một điểm activation ở tầng sâu có thể phụ thuộc vào vùng lớn của ảnh gốc. Vì thế, khi phóng to activation map về kích thước ảnh, ta đang nội suy bản đồ ở độ phân giải thấp, không khôi phục được chi tiết pixel đã mất.

### 3.3. Thu activation bằng forward hook

Forward hook cho phép quan sát đầu ra của một module mà không phải viết lại forward của toàn model. Hook cần được gỡ sau khi dùng để tránh giữ tham chiếu tensor hoặc thu thập nhầm ở lần chạy sau.

~~~python
import torch
import torch.nn as nn

# Chọn module cụ thể theo kiến trúc, ví dụ model.layer2[1].conv2.
target_layer = model.layer2[1].conv2
captured = {}

def save_activation(module, inputs, output):
    captured["activation"] = output.detach().cpu()

handle = target_layer.register_forward_hook(save_activation)

model.eval()
with torch.no_grad():
    logits = model(input_tensor)  # input_tensor: [B, 3, H, W]

handle.remove()

activation = captured["activation"]
print("activation shape:", tuple(activation.shape))
~~~

Trong ví dụ, model.layer2[1].conv2 chỉ là tên module minh họa; cần thay bằng layer có thật trong kiến trúc. Nếu module trả tuple/dict thay vì tensor, hook phải trích đúng phần tensor cần quan sát. Nên dùng try/finally trong notebook hoặc script dài để chắc chắn hook luôn được gỡ kể cả khi forward lỗi.

### 3.4. Vẽ một nhóm activation map

~~~python
import matplotlib.pyplot as plt

# activation có shape [B, C, H, W], đã detach khỏi autograd.
sample_index = 0
channel_ids = list(range(min(12, activation.shape[1])))

fig, axes = plt.subplots(3, 4, figsize=(10, 7))
for ax, channel_id in zip(axes.flat, channel_ids):
    feature = activation[sample_index, channel_id].numpy()

    # Min-max chỉ để tăng tương phản khi hiển thị từng map.
    lo, hi = feature.min(), feature.max()
    if hi > lo:
        display_map = (feature - lo) / (hi - lo)
    else:
        display_map = feature

    ax.imshow(display_map, cmap="viridis")
    ax.set_title(f"channel {channel_id}")
    ax.axis("off")

for index, ax in enumerate(axes.flat):
    if index >= len(channel_ids):
        ax.axis("off")

plt.tight_layout()
plt.show()
~~~

Min-max từng map làm nổi pattern, nhưng không còn giữ thang activation chung giữa các channel. Nếu muốn so sánh độ mạnh tương đối, hãy hiển thị thêm thống kê min/max/mean hoặc dùng chung một giới hạn màu cho tất cả map trong cùng phép so sánh.

### 3.5. So sánh activation giữa các tầng

Khi so sánh nhiều tầng, không nên chỉ resize mọi feature map rồi kết luận tầng nào “nhìn vùng lớn hơn”. Cần ghi:

- Stride tích lũy.
- Receptive field lý thuyết.
- Kích thước feature map.
- Vị trí lấy activation (trước/sau normalization và activation).
- Cách nội suy khi đưa map về kích thước ảnh.

Bản đồ của tầng sâu thường thô hơn. Interpolation chỉ tạo pixel hiển thị mới; nó không tăng độ phân giải thực của thông tin.

## 4. Từ activation đến bằng chứng cho một dự đoán

Activation map trả lời “kênh này phản hồi ở đâu?”. Để hỏi “vùng nào có liên quan đến score của lớp c?”, ta cần một phương pháp attribution. Một kỹ thuật phổ biến cho CNN là **Grad-CAM**.

### 4.1. Ý tưởng Grad-CAM

Chọn một tầng convolution có activation:

\[
A^k\in\mathbb R^{H'\times W'}
\]

với \(k\) là channel, và score \(y^c\) của lớp mục tiêu \(c\), thường dùng logit trước softmax.

Tính gradient:

\[
\frac{\partial y^c}{\partial A^k_{ij}}.
\]

Trọng số của channel \(k\) là trung bình gradient theo không gian:

\[
\boxed{
\alpha_k^c
=\frac{1}{Z}\sum_i\sum_j
\frac{\partial y^c}{\partial A^k_{ij}},
}
\]

với \(Z=H'W'\). Bản đồ Grad-CAM:

\[
\boxed{
L_{\mathrm{GradCAM}}^c
=
\operatorname{ReLU}
\left(
\sum_k \alpha_k^c A^k
\right).
}
\]

ReLU giữ các vùng đóng góp dương theo cách tổng hợp Grad-CAM. Bản đồ sau đó được nội suy lên kích thước ảnh để overlay.

Grad-CAM phụ thuộc layer được chọn, target class, score và cách tính gradient. Tầng gần cuối thường cho vùng thô nhưng có ngữ nghĩa cao hơn; tầng nông có độ phân giải cao hơn nhưng bản đồ có thể ít đặc trưng cho lớp.

### 4.2. Code Grad-CAM cho CNN phân loại ảnh

Ví dụ dưới đây giả định:

- Model trả logits có shape \([B,C]\).
- Batch chứa một ảnh.
- target_layer là một module convolution tạo tensor \([B,K,H',W']\).
- Đường forward đi qua target layer đúng một lần.

~~~python
import torch
import torch.nn.functional as F

target_layer = model.layer4[-1]
cache = {}

def capture_for_gradcam(module, inputs, output):
    if not isinstance(output, torch.Tensor):
        raise TypeError("Target layer phải trả tensor")
    cache["activation"] = output
    output.retain_grad()

handle = target_layer.register_forward_hook(capture_for_gradcam)

model.eval()
model.zero_grad(set_to_none=True)

try:
    # Không dùng torch.no_grad() hoặc inference_mode() ở đây.
    logits = model(input_tensor)  # batch size = 1
    target_class = int(logits[0].argmax().item())

    # Dùng logit của lớp mục tiêu, không cần softmax trước.
    score = logits[0, target_class]
    score.backward()

    features = cache["activation"].detach()
    gradients = cache["activation"].grad.detach()

    channel_weights = gradients.mean(dim=(2, 3), keepdim=True)
    cam = torch.relu((channel_weights * features).sum(dim=1, keepdim=True))

    cam = F.interpolate(
        cam,
        size=input_tensor.shape[-2:],
        mode="bilinear",
        align_corners=False,
    )

    cam = cam[0, 0]
    cam = cam - cam.min()
    cam = cam / cam.max().clamp_min(1e-8)

finally:
    handle.remove()

print("target class:", target_class)
print("Grad-CAM shape:", tuple(cam.shape))
~~~

Nếu muốn giải thích lớp đúng theo nhãn thật, đặt target_class bằng chỉ số nhãn thật thay vì lớp argmax. Nếu muốn giải thích một lớp bị nhầm, đặt target class là lớp dự đoán sai để xem score của lớp đó liên quan đến vùng nào.

Không bọc forward trong torch.no_grad() vì Grad-CAM cần gradient. Cờ model.eval() vẫn nên được dùng để tắt Dropout và cố định hành vi BatchNorm trong quá trình giải thích.

### 4.3. Overlay Grad-CAM lên ảnh

~~~python
import matplotlib.pyplot as plt
import torch

# Hàm denormalize phải khớp mean/std đã dùng khi preprocess.
mean = torch.tensor([0.485, 0.456, 0.406]).view(3, 1, 1)
std = torch.tensor([0.229, 0.224, 0.225]).view(3, 1, 1)

image = input_tensor[0].detach().cpu() * std + mean
image = image.clamp(0, 1).permute(1, 2, 0).numpy()

fig, axes = plt.subplots(1, 2, figsize=(9, 4))
axes[0].imshow(image)
axes[0].set_title("Input")
axes[0].axis("off")

axes[1].imshow(image)
axes[1].imshow(cam.detach().cpu().numpy(), cmap="jet", alpha=0.4)
axes[1].set_title("Grad-CAM")
axes[1].axis("off")

plt.tight_layout()
plt.show()
~~~

Mean/std ở đây là ví dụ thường gặp cho ảnh RGB được chuẩn hóa theo một recipe phổ biến; phải thay bằng đúng giá trị đã dùng khi huấn luyện. Nếu input không phải RGB hoặc đã được biến đổi khác, cách denormalize cần tương ứng. Không overlay heatmap lên ảnh có crop/resize khác tọa độ mà không ánh xạ lại.

### 4.4. Cách đọc Grad-CAM thận trọng

Grad-CAM có thể giúp phát hiện:

- Mô hình tập trung vào vật thể mục tiêu.
- Mô hình dựa vào nền hoặc watermark.
- Mô hình nhìn vùng không liên quan.
- Một lớp bị nhầm có vùng phản hồi khác lớp đúng.

Nhưng Grad-CAM không chứng minh mô hình đã dùng đúng nguyên nhân. Bản đồ có độ phân giải thấp, phụ thuộc layer và có thể thay đổi theo cách chuẩn hóa. Một heatmap “đẹp” không chứng minh dự đoán đúng; một heatmap không khớp trực giác cũng chưa đủ chứng minh mô hình sai.

Nên kết hợp với perturbation/occlusion, ví dụ đối chứng, sanity checks và metric trên tập dữ liệu.

## 5. Saliency map và occlusion map

### 5.1. Gradient saliency

Với score lớp \(y^c\) và input pixel/channel \(x_{i,j,d}\), saliency đơn giản là:

\[
S_{i,j,d}
=\left|
\frac{\partial y^c}{\partial x_{i,j,d}}
\right|.
\]

Có thể gộp channel bằng max hoặc tổng trị tuyệt đối:

\[
S_{i,j}=\max_d S_{i,j,d}.
\]

Saliency cho biết score nhạy với thay đổi nhỏ ở pixel theo gradient cục bộ. Nó có thể nhiễu, nhạy với scale đầu vào và không trực tiếp phản ánh tác động của thay đổi lớn hoặc phi tuyến.

~~~python
import torch

model.eval()
model.zero_grad(set_to_none=True)

x = input_tensor.detach().clone().requires_grad_(True)
logits = model(x)
target_class = int(logits[0].argmax().item())
score = logits[0, target_class]
score.backward()

saliency = x.grad.detach().abs().amax(dim=1)[0]
saliency = saliency / saliency.max().clamp_min(1e-8)
~~~

Gradient được tính theo tensor đầu vào đã chuẩn hóa. Nếu muốn diễn giải theo pixel ảnh gốc, cần hiểu phép chuẩn hóa ảnh hưởng scale gradient như thế nào. Saliency map là độ nhạy vi phân cục bộ, không phải xác suất một pixel “quan trọng”.

### 5.2. Occlusion sensitivity

Occlusion thay một vùng đầu vào bằng giá trị baseline (ví dụ patch trung bình hoặc vùng blur), rồi đo score thay đổi:

\[
\Delta_{i,j}
=y^c(\mathbf x)-y^c(\mathbf x_{\mathrm{occlude}(i,j)}).
\]

Nếu score giảm nhiều khi che một vùng, vùng đó có ảnh hưởng theo phép perturbation đã chọn. Nếu score tăng, vùng bị che có thể đang làm giảm score. Kết quả phụ thuộc kích thước patch, stride, giá trị thay thế và tính tự nhiên của ảnh sau che.

Occlusion thường tốn nhiều forward pass. Nó có thể hữu ích để kiểm tra Grad-CAM, nhưng không phải kiểm định nhân quả hoàn hảo vì patch bị che có thể tạo ảnh ngoài phân phối.

### 5.3. So sánh các phương pháp

| Phương pháp | Dựa trên | Độ phân giải | Ưu điểm | Giới hạn |
|---|---|---|---|---|
| Activation map | Giá trị feature ở một layer | Theo feature map | Dễ lấy, hữu ích để xem phản hồi từng kênh | Không gắn trực tiếp với lớp mục tiêu. |
| Gradient saliency | Gradient theo input | Pixel | Nhanh, trực tiếp theo score | Có thể nhiễu và nhạy với gradient bão hòa. |
| Grad-CAM | Gradient theo feature map | Thường thấp hơn ảnh | Gắn với lớp mục tiêu, dễ overlay | Phụ thuộc layer và cách tổng hợp gradient. |
| Occlusion | Thay vùng input và đo score | Theo patch | Kiểm tra độ nhạy bằng perturbation | Tốn tính toán, baseline che có thể phi tự nhiên. |

Không nên chọn phương pháp chỉ vì bản đồ dễ nhìn. Hãy chọn theo câu hỏi và kiểm tra tính ổn định của kết luận khi thay layer, target class hoặc perturbation.

## 6. Trực quan hóa lỗi FP và FN

Filter/activation cho biết mô hình xử lý tensor như thế nào; error gallery cho biết **mẫu nào bị phân loại sai**. Kết hợp hai loại quan sát giúp nối biểu hiện bên trong với lỗi ngoài thực tế.

### 6.1. Tạo confusion matrix và danh sách lỗi

Với phân loại nhị phân, chọn positive class và threshold trước. Mỗi mẫu cần lưu:

- sample ID ổn định.
- nhãn thật.
- score/probability.
- nhãn dự đoán.
- model/checkpoint version.
- threshold.
- metadata dùng để phân tích slice.

Các nhóm lỗi:

- FP: nhãn thật 0, dự đoán 1.
- FN: nhãn thật 1, dự đoán 0.
- TP/TN: mẫu đúng để làm nhóm đối chứng.

Nên xem cả FP/FN score gần threshold và score rất tự tin. FP có score dương rất cao có thể gợi ý shortcut, nhãn sai hoặc dữ liệu ngoài phân phối; FN có score dương rất thấp có thể cho thấy mô hình bỏ qua tín hiệu hoặc preprocessing làm mất chi tiết. Đây là giả thuyết cần kiểm tra, không phải kết luận tự động.

### 6.2. Gallery nên có cả lỗi và mẫu đối chứng

Một bố cục thực tế cho mỗi mẫu:

| Trường | Nội dung |
|---|---|
| Input | Ảnh gốc sau preprocessing hoặc ảnh gốc có tọa độ rõ |
| Ground truth | Nhãn thật |
| Prediction | Nhãn dự đoán |
| Score | Xác suất/logit và threshold |
| Error type | FP/FN hoặc lớp bị nhầm |
| Activation | Một vài activation map tầng chọn |
| Explanation | Grad-CAM theo lớp đúng và/hoặc lớp dự đoán |
| Metadata | Thiết bị, điều kiện, nhóm, độ sáng, kích thước vật thể |
| Review | Nhãn đã được xác minh hay còn nghi vấn |

Đối chiếu FP với TN tương tự và FN với TP tương tự giúp tìm yếu tố phân biệt. Chỉ hiển thị lỗi mà không có ví dụ đúng có thể khiến ta gán nguyên nhân cho đặc điểm vốn xuất hiện ở cả hai nhóm.

### 6.3. Phân tích lỗi theo slice

Các slice hữu ích cho CNN ảnh:

- Kích thước vật thể: nhỏ, vừa, lớn.
- Độ sáng, tương phản, blur, occlusion.
- Camera, thiết bị, nguồn dữ liệu.
- Nền, môi trường và thời gian chụp.
- Lớp phổ biến/hiếm.
- Độ phân giải hoặc mức nén.
- Score và khoảng cách đến threshold.

Báo cả support, số FP/FN và tỷ lệ lỗi. Một slice có 2 mẫu không đủ để kết luận lỗi hệ thống chỉ vì cả hai đều sai.

### 6.4. Lỗi đa lớp

Với \(C\) lớp, confusion matrix có shape \([C,C]\), hàng là nhãn thật và cột là dự đoán theo quy ước cần công bố. Xem các ô ngoài đường chéo để biết cặp lớp hay nhầm. Theo one-vs-rest cho lớp \(c\):

\[
TP_c=M_{cc},\quad
FN_c=\sum_{j\ne c}M_{cj},\quad
FP_c=\sum_{i\ne c}M_{ic}.
\]

Ví dụ lớp chó bị nhầm thành sói (FN của chó), đồng thời lớp sói nhận nhầm ảnh chó (FP của sói). Xem cặp lỗi cùng các activation/Grad-CAM của lớp đúng và lớp dự đoán có thể gợi ý mô hình đang dựa vào nền, texture hoặc chi tiết hình dạng nào.

## 7. Lỗi trong object detection và segmentation

### 7.1. Object detection

Trong detection, dự đoán là tập bounding box kèm class và confidence. Để xác định FP/FN, evaluator ghép prediction với ground truth theo:

- class label.
- Intersection over Union (IoU) threshold.
- confidence threshold.
- thuật toán matching và quy tắc mỗi ground truth chỉ ghép một prediction.
- Non-maximum suppression (NMS) và các cấu hình hậu xử lý.

Một box không được ghép có thể là FP; một object thật không có box phù hợp là FN. Gallery nên overlay ground-truth box và predicted box, kèm confidence, IoU/matching status và loại lỗi.

Các nhóm lỗi nên tách:

- **Localization:** box gần đúng nhưng IoU không đạt.
- **Classification:** box đúng vùng nhưng sai class.
- **Duplicate:** nhiều prediction cho cùng object.
- **Missed object:** object không có prediction phù hợp.
- **Background false alarm:** prediction xuất hiện ở nền.

Nếu thay IoU threshold hoặc confidence threshold, số FP/FN thay đổi. Ghi rõ evaluator và các threshold khi trình bày.

### 7.2. Segmentation

Với segmentation, hiển thị:

1. ảnh đầu vào;
2. ground-truth mask;
3. predicted mask;
4. overlay TP/FP/FN theo pixel;
5. vùng biên hoặc vùng có xác suất gần threshold.

Đối với một lớp mục tiêu:

- TP pixel: thật và dự đoán đều thuộc lớp.
- FP pixel: dự đoán lớp nhưng ground truth là lớp khác/nền.
- FN pixel: ground truth thuộc lớp nhưng dự đoán lớp khác/nền.

Dice và IoU:

\[
\operatorname{Dice}=\frac{2TP}{2TP+FP+FN},
\qquad
\operatorname{IoU}=\frac{TP}{TP+FP+FN}.
\]

Cần ghi cách xử lý background, ignore pixels, ảnh không có lớp mục tiêu và cách average theo ảnh hay theo pixel. Khi trực quan hóa mask, phải giữ đúng mapping tọa độ giữa ảnh và mask; resize bằng nội suy liên tục cho nhãn rời rạc có thể tạo ra class ID không hợp lệ, nên mask nhãn thường cần nearest-neighbor interpolation.

## 8. CNN không chỉ xử lý ảnh RGB

CNN có thể áp dụng cho dữ liệu có cấu trúc dạng lưới:

- **Âm thanh:** spectrogram hoặc log-Mel feature có thể được đưa vào 2D CNN. Filter phản ứng với pattern thời gian-tần số; trục ngang/dọc mang ý nghĩa khác pixel ảnh.
- **Chuỗi thời gian:** 1D CNN trượt kernel theo thời gian và có thể học pattern cục bộ. Activation map thường có shape \([B,C,T]\).
- **Video:** 2D CNN theo frame hoặc 3D convolution trên \([B,C,T,H,W]\). Mask/activation cần xác định trục thời gian.
- **Văn bản:** 1D convolution trên embedding token có thể học n-gram cục bộ; cần giữ mapping token và padding.
- **Đồ thị:** convolution trên graph không phải convolution lưới chuẩn; cần dùng định nghĩa graph convolution/message passing và công cụ giải thích phù hợp. Không diễn giải kernel 2D như filter ảnh nếu cấu trúc không phải lưới.

Khi xem activation của spectrogram, cần giữ trục thời gian và tần số, sample rate, window/hop và cách chuẩn hóa. Khi xem activation 1D, không resize thành ảnh rồi bỏ mất đơn vị thời gian.

## 9. Các bẫy khi trực quan hóa và diễn giải

| Bẫy | Vì sao nguy hiểm | Cách tránh |
|---|---|---|
| Chọn ảnh sau khi đã biết heatmap đẹp | Selection bias, chỉ trình bày ví dụ thuận lợi | Chọn sample theo quy tắc định trước và báo cả lỗi lẫn mẫu đúng. |
| Min-max từng activation map rồi so cường độ | Mỗi map có scale riêng, mất so sánh độ lớn | Ghi scale, xem raw statistics và dùng giới hạn chung khi so sánh. |
| Xem filter như ảnh RGB thật | Trọng số có âm/dương và nhiều kênh không phải màu camera | Hiển thị từng kênh hoặc mô tả phép chiếu/chuẩn hóa. |
| Nội suy heatmap rồi xem như chi tiết pixel | Upsampling không tạo thêm thông tin không gian | Ghi độ phân giải gốc của feature map và layer. |
| Dùng Grad-CAM trên lớp dự đoán nhưng kết luận về lớp thật | Target class quyết định gradient và bản đồ | Tạo riêng bản đồ cho ground-truth class và predicted class. |
| Dùng softmax confidence mà không xem calibration | Score có thể tự tin quá mức | Đánh giá calibration và phân phối score. |
| Bỏ qua preprocessing khi overlay | Heatmap lệch tọa độ so với ảnh gốc | Lưu crop/resize transform và ánh xạ ngược chính xác. |
| Thu activation ở train mode | Dropout/BatchNorm làm kết quả thay đổi hoặc cập nhật state | Dùng eval mode cho phân tích cố định, trừ khi nghiên cứu hành vi train. |
| Không gỡ forward hook | Giữ tensor, memory leak hoặc ghi đè capture | Luôn remove hook trong finally. |
| Dùng no_grad cho Grad-CAM | Không có gradient cần thiết | Eval mode nhưng vẫn bật autograd. |
| Diễn giải Grad-CAM là nhân quả | Attribution phụ thuộc phương pháp và layer | Kiểm tra perturbation, sanity checks và ablation. |
| Chỉ xem TP/FN mà bỏ FP | Bỏ qua lỗi báo nhầm và trade-off threshold | Phân tích cả bốn nhóm và chi phí. |
| Không xác minh nhãn | Lỗi nhãn bị quy thành lỗi mô hình | Rà soát annotation bằng guideline độc lập. |

### 9.1. Sanity checks cho explanation

Một số kiểm tra hữu ích:

- **Model randomization:** làm ngẫu nhiên trọng số một phần/toàn model; explanation có thay đổi theo không?
- **Label randomization:** huấn luyện/đánh giá trên nhãn ngẫu nhiên trong kiểm tra kiểm soát; explanation có còn giống hình cũ một cách đáng ngờ?
- **Parameter sensitivity:** thay layer Grad-CAM hoặc target class, bản đồ có thay đổi hợp lý không?
- **Perturbation:** che vùng được cho là quan trọng có làm score đổi theo dự đoán không?
- **Counterexample:** xem mẫu đúng tương tự để biết vùng heatmap có đặc trưng riêng của lỗi không.

Không có một sanity check đơn lẻ chứng minh explanation hoàn hảo. Chúng giúp phát hiện một số bản đồ gần như không phụ thuộc mô hình hoặc không phản ánh score mục tiêu.

## 10. Quy trình trực quan hóa có thể tái lập

1. **Khóa checkpoint và dữ liệu:** ghi model ID, code revision, dataset version và sample ID.
2. **Khóa preprocessing:** lưu resize, crop, normalization và mapping ngược về ảnh gốc.
3. **Chọn câu hỏi:** xem filter, activation, Grad-CAM hay error gallery; ghi layer và target class.
4. **Chạy eval mode:** tắt Dropout và cố định BatchNorm running statistics khi phân tích inference.
5. **Thu tensor:** dùng hook và gỡ hook sau khi capture; detach tensor khi chỉ cần hiển thị.
6. **Chọn scale:** ghi rõ min-max, symmetric range, percentile clipping hoặc normalization đã dùng.
7. **Tạo nhóm đối chứng:** FP/FN cùng với TP/TN, các lớp nhầm lẫn và slice có support đủ.
8. **Đặt giả thuyết:** ví dụ mô hình dựa vào nền, bỏ sót vật thể nhỏ hoặc phản ứng với nhiễu.
9. **Xác nhận:** kiểm tra nhãn/pipeline, dùng perturbation hoặc ablation và đo lại metric trên validation/test đã khóa.
10. **Báo cáo:** lưu hình, metadata, cấu hình và giới hạn diễn giải.

### 10.1. Cấu trúc artifact nên lưu

| Artifact | Metadata đi kèm |
|---|---|
| Filter grid | model version, layer name, weight shape, scale/cmap |
| Activation grid | sample ID, layer, channel IDs, pre/post activation, raw range |
| Grad-CAM | target class, score/logit, layer, interpolation, normalization |
| Saliency | target class, input normalization, channel aggregation |
| Error gallery | y_true, y_pred, score, threshold, FP/FN type, slice metadata |
| Detection overlay | IoU threshold, confidence threshold, NMS, matching rule |
| Segmentation overlay | class ID, ignore rule, resize/interpolation, averaging rule |

Đặt tên file hình theo sample ID và layer để truy xuất. Không chỉ lưu PNG đã hiển thị; nếu cần kiểm toán hoặc vẽ lại, lưu thêm tensor/metadata ở định dạng có thể tái lập và theo chính sách dữ liệu của dự án.

## 11. Bài tập tự luyện

**Bài 1 — Đọc shape filter.** Một Conv2d có trọng số shape \([32,3,5,5]\), stride 1, padding 2, dilation 1, đầu vào \([B,3,64,64]\). Có bao nhiêu filter đầu ra? Kích thước feature map không gian là bao nhiêu? Mỗi filter có bao nhiêu mặt phẳng kernel đầu vào?

**Bài 2 — Grouped convolution.** Một Conv2d có \(C_{\mathrm{in}}=16\), \(C_{\mathrm{out}}=32\), groups=4. Tensor trọng số có shape gì? Mỗi filter kết nối với bao nhiêu kênh đầu vào? Vì sao không thể đọc filter như kernel RGB?

**Bài 3 — Activation map.** Activation của một layer có shape \([8,64,16,16]\). Nếu muốn xem mẫu thứ 3, channel 7, tensor 2D cần lấy có shape nào? Vì sao min-max normalize từng channel có thể gây hiểu nhầm khi so cường độ giữa các channel?

**Bài 4 — Receptive field.** Đầu vào có kích thước 32, Conv2d kernel 3, stride 1, padding 1, dilation 1. Tính kích thước đầu ra. Nếu sau đó max-pooling kernel 2, stride 2, kích thước không gian còn bao nhiêu? Nội suy map tầng sau về 32×32 có tạo lại chi tiết đã mất không?

**Bài 5 — Grad-CAM.** Nêu công thức \(\alpha_k^c\) và \(L_{\mathrm{GradCAM}}^c\). Vì sao không nên bọc forward trong no_grad khi tính Grad-CAM? Nếu muốn giải thích lớp đúng nhưng model dự đoán lớp khác, target class nên đặt thế nào?

**Bài 6 — FP/FN gallery.** Một CNN phân loại lỗi sản phẩm có nhiều FN ở vật thể nhỏ. Hãy đề xuất metadata, nhóm slice, activation/Grad-CAM cần xem và ít nhất hai giả thuyết nguyên nhân. Nêu một thí nghiệm để xác nhận.

**Bài 7 — Detection.** Một ảnh có một ground-truth object và hai predicted boxes cùng class, cả hai vượt confidence threshold nhưng chỉ một box được matching theo IoU. Các box được tính TP/FP ra sao? Nêu thêm hai nguyên nhân có thể tạo FN.

**Bài 8 — Diễn giải thận trọng.** Grad-CAM của một ảnh dự đoán đúng tập trung vào watermark ở góc ảnh. Có thể kết luận watermark gây ra dự đoán không? Hãy nêu ít nhất ba kiểm tra hoặc thí nghiệm để xác minh shortcut learning.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Có 32 filter đầu ra. \(H_{\mathrm{out}}=\lfloor(64+2\cdot2-1\cdot(5-1)-1)/1+1\rfloor=64\), nên feature map \([B,32,64,64]\). Mỗi filter có 3 mặt phẳng kernel \(5\times5\).
2. Shape là \([32,16/4,K_H,K_W]=[32,4,K_H,K_W]\). Mỗi filter kết nối 4 kênh trong nhóm. Đây không phải RGB vì mỗi filter chỉ thấy nhóm 4 kênh trong 16 kênh đầu vào.
3. Lấy activation[2, 7], shape \([16,16]\). Min-max từng map làm mỗi channel có range hiển thị 0–1, nên channel có biên độ nhỏ có thể trông mạnh ngang channel có biên độ lớn.
4. Conv giữ kích thước 32×32; pooling 2×2 stride 2 giảm còn 16×16. Nội suy lên 32×32 chỉ làm mịn hình hiển thị, không phục hồi chi tiết đã mất.
5. \(\alpha_k^c=(1/Z)\sum_{i,j}\partial y^c/\partial A^k_{ij}\); \(L^c=\operatorname{ReLU}(\sum_k\alpha_k^c A^k)\). Grad-CAM cần gradient theo activation nên no_grad làm mất gradient. Đặt target class bằng chỉ số lớp đúng.
6. Lưu sample ID, nhãn, score, kích thước vật thể, camera, độ sáng, độ phân giải, crop và model version. Slice theo object size, class, occlusion, device. So Grad-CAM/activation của FN với TP tương tự. Giả thuyết: resize làm mất vật thể nhỏ; receptive field/feature stride quá thô; coverage thiếu. Thử tăng resolution hoặc multi-scale trong ablation, đo recall theo size, precision, mAP và latency.
7. Box được matching với ground truth theo quy tắc evaluator là TP; box thứ hai trùng object nhưng không được ghép thường là FP duplicate. FN có thể do confidence dưới threshold, IoU thấp, class sai, NMS loại nhầm hoặc object không có box dự đoán.
8. Chưa thể kết luận nhân quả. Kiểm tra ảnh không có watermark hoặc watermark được che; occlusion/perturbation watermark và đo score; so Grad-CAM trên nhiều mẫu/nhóm; kiểm tra train/validation có tương quan watermark với nhãn; huấn luyện ablation bỏ watermark hoặc đánh giá trên nguồn không watermark.

</details>

## Ghi nhớ khi áp dụng

- **Filter** là trọng số học được; shape Conv2d thường là \([C_{\mathrm{out}},C_{\mathrm{in}}/groups,K_H,K_W]\). Filter lớp đầu có thể gợi ý cạnh/texture nhưng không tự chứng minh ý nghĩa ngữ nghĩa.
- **Activation map** là phản hồi của một kênh với một input cụ thể. Ghi layer, channel, pre/post activation và cách scale khi hiển thị.
- **Grad-CAM** liên hệ gradient của score lớp với activation feature map; target class và layer quyết định cách giải thích. Nó không phải bằng chứng nhân quả.
- **Saliency** đo độ nhạy gradient cục bộ; **occlusion** đo thay đổi score sau perturbation. Mỗi phương pháp có giới hạn riêng.
- **FP/FN gallery** cần mẫu đối chứng, sample ID, score, threshold, metadata và phân tích slice; xem cả lỗi lẫn ví dụ đúng.
- Với **detection và segmentation**, FP/FN phụ thuộc matching, IoU, confidence, NMS, pixel mask và quy tắc aggregation.
- Trực quan hóa chỉ tạo giả thuyết. Hãy xác minh nhãn/pipeline, làm thí nghiệm đối chứng và đo lại metric trước khi kết luận mô hình đã học đúng tín hiệu.
