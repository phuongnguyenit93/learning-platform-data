# Thay head, đóng băng layer và mở dần các khối

Khi giải quyết một bài toán mới, ta thường không cần huấn luyện toàn bộ mạng nơ-ron từ đầu. Một backbone đã được huấn luyện trên tập dữ liệu lớn có thể chứa các biểu diễn hữu ích như cạnh, texture, hình dạng, cấu trúc ngữ nghĩa hoặc quan hệ giữa token. **Transfer learning (học chuyển giao)** tận dụng những biểu diễn này cho một tác vụ hoặc miền dữ liệu mới bằng cách thay phần đầu ra, đóng băng một phần tham số hoặc fine-tune dần các khối của mạng.

Một quy trình phổ biến là thay **prediction head** để khớp số lớp/tác vụ mới, sau đó đóng băng backbone và chỉ huấn luyện head. Khi head đã học được ánh xạ ban đầu, ta có thể mở dần các block sâu hơn, dùng learning rate nhỏ hơn cho các layer gần input và lớn hơn cho head. Cách làm này thường được gọi là **gradual unfreezing** kết hợp **discriminative learning rates**.

Đóng băng tham số giúp giảm số gradient cần tính và hạn chế làm biến dạng biểu diễn pretrained. Tuy nhiên, đóng băng `requires_grad` không đồng nghĩa mọi trạng thái của module đều đứng yên: BatchNorm có thể tiếp tục cập nhật running statistics khi model ở train mode; dropout cũng có thể tiếp tục hoạt động. Vì vậy, cần quản lý cả gradient, train/eval mode, optimizer parameter groups và lịch mở layer.

Bài học thuộc chương **Học chuyển giao** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này trình bày cách thay head, freeze backbone và mở dần các khối trong transfer learning, kèm quy trình triển khai và ví dụ PyTorch.

Sau bài học, người học có thể:

1. Phân biệt feature extraction, partial fine-tuning và full fine-tuning.
2. Thay prediction head theo số lớp hoặc loại tác vụ mới.
3. Đóng băng backbone đúng cách và kiểm soát train/eval modes.
4. Mở dần các block theo lịch huấn luyện có kiểm soát.
5. Thiết lập learning rate khác nhau cho head và từng tầng backbone.
6. Xử lý BatchNorm, optimizer state và scheduler khi thay đổi trainable parameters.
7. Thiết kế thí nghiệm so sánh frozen, partial và full fine-tuning mà không leakage.

## 1. Transfer learning là gì?

Giả sử có một mô hình pretrained:

\[
f_{\theta_s}(x),
\]

được huấn luyện trên source task/domain. Ta muốn giải quyết target task/domain mới. Thay vì khởi tạo toàn bộ tham số ngẫu nhiên, ta khởi tạo từ \(\theta_s\), rồi thích nghi một phần hoặc toàn bộ mô hình với dữ liệu target.

Ví dụ:

| Source pretraining | Target task |
|---|---|
| ImageNet classification | Phân loại ảnh sản phẩm |
| Large-scale text pretraining | Phân loại ý kiến tiếng Việt |
| Audio event/speech pretraining | Nhận diện âm thanh máy móc |
| Forecasting trên dữ liệu tổng quát | Dự báo chuỗi cảm biến của một nhà máy |
| Graph pretraining | Dự đoán thuộc tính node/graph trong miền mới |

Transfer learning hữu ích khi target dataset nhỏ, chi phí gán nhãn cao, hoặc target task có liên quan đến kiến thức đã học ở source. Mức độ chuyển giao phụ thuộc sự tương đồng giữa source và target, chất lượng pretrained checkpoint, lượng dữ liệu target và cách fine-tune.

## 2. Backbone, head và prediction output

Một mô hình thường được chia khái niệm thành:

\[
\hat y=h_\psi(g_\theta(x)),
\]

trong đó:

- \(g_\theta\): backbone/encoder trích xuất feature.
- \(h_\psi\): task head ánh xạ feature thành logits, probability parameters hoặc giá trị dự đoán.
- \(\theta\): backbone parameters.
- \(\psi\): head parameters.

Với image classification, backbone có thể là ResNet/ConvNeXt/ViT; head thường là một linear layer hoặc MLP. Với text classification, backbone là Transformer encoder và head dùng pooled/CLS representation. Với audio, backbone có thể là CNN, conformer hoặc transformer encoder.

~~~mermaid
flowchart LR
    A["Input x"] --> B["Pretrained backbone g_theta"]
    B --> C["Feature representation"]
    C --> D["New task head h_psi"]
    D --> E["Logits / prediction"]
    E --> F["Task loss"]
~~~

Head thường phụ thuộc trực tiếp vào tác vụ. Backbone có thể giữ lại khi target task gần với source representation.

## 3. Vì sao cần thay prediction head?

Head pretrained thường được thiết kế cho nhãn hoặc output space của source task. Ví dụ ResNet pretrained ImageNet có classifier output 1.000 lớp. Nếu target task có 12 lớp sản phẩm, output dimension 1.000 không còn đúng.

Thay head tạo ánh xạ mới:

\[
h_{\psi_{\mathrm{new}}}:
\mathbb R^d\rightarrow\mathbb R^K,
\]

với \(d\) là feature dimension và \(K\) là số output target.

Khi thay head:

- Giữ backbone weights pretrained.
- Khởi tạo head mới.
- Đảm bảo output dimension khớp target labels.
- Huấn luyện head trước khi hoặc đồng thời mở backbone.

Không thay backbone chỉ vì số lớp target khác số lớp source; trong nhiều trường hợp, chỉ cần thay classifier head.

## 4. Các chiến lược fine-tuning

Ba chiến lược cơ bản:

| Chiến lược | Tham số được cập nhật | Khi nên thử |
|---|---|---|
| Feature extraction | Chỉ head | Target nhỏ, source gần target, baseline nhanh |
| Partial fine-tuning | Head và một số block trên | Domain shift vừa phải hoặc dữ liệu target hạn chế |
| Full fine-tuning | Toàn bộ backbone và head | Dữ liệu target đủ, domain shift lớn hơn hoặc cần thích nghi sâu |

### 4.1. Feature extraction

Đóng băng toàn bộ backbone:

\[
\theta=\theta_s,\qquad
\min_\psi\mathcal L(h_\psi(g_{\theta_s}(x)),y).
\]

Backbone chỉ tạo feature; gradient không cập nhật \(\theta_s\). Ưu điểm là nhanh, ít tham số trainable và giảm nguy cơ phá hỏng representation. Hạn chế là backbone không thể thích nghi với đặc trưng riêng của target domain.

### 4.2. Partial fine-tuning

Giữ các tầng sớm frozen và mở một số block cuối:

\[
\theta=(\theta_{\mathrm{frozen}},
\theta_{\mathrm{trainable}}).
\]

Các tầng gần input thường học feature tổng quát hơn; các tầng sâu thường gắn với semantics của source task hơn. Đây là xu hướng phổ biến, không phải quy luật tuyệt đối cho mọi kiến trúc/domain.

### 4.3. Full fine-tuning

Mở tất cả backbone parameters:

\[
\min_{\theta,\psi}
\mathcal L(h_\psi(g_\theta(x)),y).
\]

Full fine-tuning có khả năng thích nghi cao nhất nhưng tốn compute, cần dữ liệu/regularization tốt và có nguy cơ catastrophic forgetting hoặc overfitting.

## 5. Freeze tham số có nghĩa gì?

Trong PyTorch, cách thông dụng:

~~~python
for parameter in model.backbone.parameters():
    parameter.requires_grad = False
~~~

`requires_grad=False` ngăn autograd tính gradient cho các tham số đó. Khi input cũng không yêu cầu gradient, các phép tính bên trong frozen backbone thường không cần lưu activation để backpropagation, giúp tiết kiệm memory.

Khi mở lại:

~~~python
for parameter in model.backbone.layer4.parameters():
    parameter.requires_grad = True
~~~

Autograd sẽ tính gradient cho các tham số vừa mở trong các forward pass tiếp theo.

### 5.1. Freeze parameters khác với eval mode

Hai cơ chế giải quyết hai việc khác nhau:

| Cơ chế | Tác động |
|---|---|
| `requires_grad=False` | Không cập nhật parameter bằng gradient |
| `module.eval()` | Thay đổi hành vi của một số layer như Dropout/BatchNorm |
| `torch.no_grad()` | Không xây autograd graph trong phạm vi block |

Một backbone có `requires_grad=False` vẫn có thể cập nhật BatchNorm running mean/variance nếu ở train mode. Dropout vẫn có thể ngẫu nhiên bỏ activation. Cần chọn mode phù hợp với chiến lược fine-tuning.

### 5.2. Khi nào dùng `torch.no_grad()`?

Trong giai đoạn chỉ huấn luyện head, có thể bọc forward backbone trong `torch.no_grad()` để tránh xây graph:

~~~python
with torch.no_grad():
    features = model.backbone(images)
logits = model.head(features)
~~~

Khi bắt đầu unfreeze backbone, bỏ `no_grad()` cho phần được fine-tune. Nếu vẫn bọc toàn bộ backbone trong `no_grad()`, gradient sẽ không truyền tới các layer đã mở.

## 6. Thay head đúng cách

Head cần khớp loại bài toán:

| Target task | Output head | Loss thường dùng |
|---|---|---|
| Single-label classification | `Linear(d, K)` logits | CrossEntropyLoss |
| Multi-label classification | `Linear(d, K)` logits | BCEWithLogitsLoss |
| Regression | `Linear(d, 1)` hoặc nhiều output | MSE/Huber/MAE |
| Multi-task | Nhiều output heads | Loss riêng cho từng task |
| Segmentation | Conv/upsampling decoder | CrossEntropy/Dice variants |

Không áp softmax trước `CrossEntropyLoss` trong PyTorch; loss này nhận logits. Với multi-label, mỗi lớp là một binary target nên dùng BCEWithLogitsLoss và sigmoid chỉ khi cần xác suất inference.

### 6.1. Feature dimension

Trước khi thay head, xác định feature dimension \(d\) của backbone. Với torchvision ResNet, thường lấy:

~~~python
in_features = model.fc.in_features
model.fc = torch.nn.Linear(in_features, num_classes)
~~~

Với kiến trúc khác, classifier có thể tên `classifier`, `head`, `heads` hoặc một module riêng. Không giả định mọi model đều có thuộc tính `fc`.

### 6.2. Khởi tạo head mới

Linear layer của PyTorch có initialization mặc định phù hợp cho nhiều baseline. Có thể dùng Kaiming/ Xavier khi head sâu hơn hoặc có activation tương ứng. Không cần khởi tạo lại pretrained backbone khi chỉ thay head.

### 6.3. Label mapping

Lưu mapping từ class name sang integer ID và giữ nguyên mapping giữa train/validation/test/inference. Nếu mapping thay đổi giữa các lần train, output index có thể gắn sai tên lớp dù tensor shape vẫn đúng.

## 7. Đóng băng backbone và huấn luyện head trước

Quy trình đầu tiên thường là:

1. Nạp pretrained backbone.
2. Thay classifier head.
3. Đặt `requires_grad=False` cho backbone.
4. Đặt `requires_grad=True` cho head.
5. Huấn luyện head với learning rate tương đối cao hơn backbone (vì backbone đang frozen).
6. Theo dõi validation metric và overfitting.

Head mới khởi tạo ngẫu nhiên nên ban đầu prediction chưa tốt. Huấn luyện head giúp nó học cách đọc representation pretrained trước khi thay đổi chính representation đó.

### 7.1. Feature extractor cố định

Nếu backbone hoàn toàn frozen và không có stochastic layers cần train, có thể đặt backbone ở eval mode:

~~~python
model.backbone.eval()
model.head.train()
~~~

Trong mỗi epoch, gọi `model.train()` có thể bật lại train mode cho toàn bộ cây module; do đó cần thiết lập lại mode của backbone sau lệnh này. Nếu head nằm bên trong backbone (ví dụ `model.fc`), có thể đặt backbone eval và gọi riêng `model.fc.train()` nếu head có Dropout/BatchNorm.

### 7.2. Precompute features

Khi backbone frozen hoàn toàn và preprocessing cố định, có thể chạy backbone một lần để cache features rồi huấn luyện head nhiều epoch trên features đó. Cách này tăng tốc nhưng:

- Không dùng được augmentation ngẫu nhiên ở input sau khi features đã cache.
- Cache phải gắn với đúng backbone checkpoint và preprocessing version.
- Không được dùng validation/test features để fit preprocessing hoặc chọn model dựa trên labels.
- Khi mở backbone để fine-tune, cached features không còn đại diện cho forward pass mới.

## 8. Mở dần các khối (gradual unfreezing)

Thay vì mở toàn bộ backbone ngay lập tức, ta mở dần các block từ gần output về phía input. Ví dụ ResNet:

~~~text
Input
  -> Stem (conv1, bn1, activation, pooling)
  -> layer1
  -> layer2
  -> layer3
  -> layer4
  -> New task head
~~~

Một lịch minh họa:

| Giai đoạn | Trainable | Mục tiêu |
|---|---|---|
| 1 | Head | Học ánh xạ từ feature sang target labels |
| 2 | Head + `layer4` | Thích nghi feature cấp cao |
| 3 | Head + `layer4` + `layer3` | Thích nghi thêm biểu diễn trung/cao |
| 4 | Toàn backbone (nếu cần) | Thích nghi sâu với domain shift |

Không bắt buộc phải mở hết các giai đoạn. Nếu validation không cải thiện hoặc target dataset rất nhỏ, giữ frozen/partial model có thể tốt hơn.

### 8.1. Vì sao mở từ trên xuống?

Các block gần head thường gắn với task-specific semantics nhiều hơn. Mở các block này trước cho phép mô hình thích nghi nhanh trong khi giữ các feature sớm ổn định. Khi có thêm bằng chứng target domain khác source đáng kể, có thể mở thêm các block thấp hơn.

Đây là heuristic. Với domain shift mạnh ở low-level statistics (ví dụ ảnh y tế khác xa ảnh tự nhiên), các tầng sớm cũng có thể cần thích nghi; cần kiểm tra bằng validation và ablation.

### 8.2. Mở một block theo validation plateau

Có thể mở block tiếp theo khi validation metric không cải thiện trong một số epoch, hoặc khi head/last block đã hội tụ tương đối. Tránh mở block chỉ dựa vào training loss; training loss giảm không bảo đảm generalization tăng.

## 9. Discriminative learning rates

Các tầng khác nhau không nhất thiết cần cùng learning rate. Head mới thường cần cập nhật nhanh hơn; các tầng pretrained gần input nên thay đổi chậm để giữ representation đã học.

Một cách đặt:

\[
\eta_{\mathrm{head}}>
\eta_{\mathrm{last}}>
\eta_{\mathrm{middle}}>
\eta_{\mathrm{early}}.
\]

Ví dụ:

| Parameter group | Learning rate minh họa |
|---|---:|
| New head | \(1\times10^{-3}\) |
| `layer4` | \(1\times10^{-4}\) |
| `layer3` | \(5\times10^{-5}\) |
| `layer1`–`layer2` | \(1\times10^{-5}\) |

Các giá trị này chỉ để minh họa thứ tự độ lớn; learning rate thực tế phụ thuộc optimizer, batch size, dataset và pretrained checkpoint.

### 9.1. Layer-wise learning-rate decay

Với block index \(l\), có thể đặt:

\[
\eta_l=\eta_{\mathrm{top}}\gamma^{L-l},
\qquad 0<\gamma<1,
\]

trong đó \(L\) là block cuối và \(\gamma\) là layer-wise decay factor. Layer càng gần input thì learning rate càng nhỏ.

### 9.2. Vì sao không dùng một learning rate?

Nếu learning rate quá lớn cho backbone, pretrained features có thể bị phá vỡ nhanh (catastrophic forgetting). Nếu quá nhỏ cho head, head mới có thể học rất chậm. Differential learning rates cân bằng hai nhu cầu này.

### 9.3. Weight decay và parameter groups

Có thể đặt weight decay khác nhau cho head/backbone. Một số thực hành loại bias và normalization weights khỏi weight decay. Cần kiểm tra optimizer groups không chứa cùng một parameter hai lần và không vô tình bỏ sót tham số cần train.

## 10. Optimizer khi unfreeze thêm layer

Optimizer chỉ quản lý các parameters được truyền vào lúc khởi tạo hoặc được thêm sau đó. Nếu ban đầu optimizer chỉ chứa head parameters, khi mở `layer4`, gradient của `layer4` có thể được tính nhưng optimizer sẽ không cập nhật chúng nếu chưa thêm vào optimizer.

Có hai cách phổ biến:

1. `optimizer.add_param_group(...)` để thêm block mới và learning rate tương ứng.
2. Tạo lại optimizer với toàn bộ trainable parameter groups khi chuyển giai đoạn.

Nếu tạo lại optimizer, momentum/Adam moments của head bị reset trừ khi chủ động chuyển state. Điều này có thể chấp nhận ở ranh giới phase; cần ghi rõ khi so sánh thí nghiệm.

### 10.1. Ví dụ thêm param group

~~~python
for parameter in model.backbone.layer4.parameters():
    parameter.requires_grad = True

optimizer.add_param_group({
    "params": [
        p for p in model.backbone.layer4.parameters()
        if p.requires_grad
    ],
    "lr": 1e-4,
    "weight_decay": 1e-4,
})
~~~

Đoạn mã giả định `layer4` chưa nằm trong optimizer. Nếu scheduler đã được tạo trước khi thêm group, cần kiểm tra scheduler có xử lý group mới đúng không; cách an toàn là cập nhật/rebuild scheduler theo optimizer mới hoặc thiết kế phase boundary rõ ràng.

### 10.2. Rebuild optimizer theo phase

Khi chuyển phase, có thể dựng lại optimizer:

~~~python
optimizer = torch.optim.AdamW([
    {"params": model.head.parameters(), "lr": 1e-3},
    {"params": model.backbone.layer4.parameters(), "lr": 1e-4},
    {"params": model.backbone.layer3.parameters(), "lr": 5e-5},
], weight_decay=1e-4)
~~~

Chỉ thêm những nhóm đã unfreeze. Nếu muốn giữ optimizer state, cần lưu và khôi phục state tương ứng; việc ánh xạ state phải khớp đúng parameter identities và group structure.

## 11. BatchNorm và các trạng thái không phải gradient

BatchNorm có learnable parameters \(\gamma,\beta\) và running statistics (running mean/variance). Đặt `requires_grad=False` cho \(\gamma,\beta\) không tự động đóng băng running statistics.

Khi `model.train()`, BatchNorm mặc định dùng batch statistics và cập nhật running stats. Nếu backbone frozen và target batch nhỏ, việc cập nhật running stats không ổn định có thể làm feature distribution thay đổi dù weights không đổi.

### 11.1. Freeze BatchNorm statistics

Có thể đặt các BatchNorm modules ở eval mode:

~~~python
import torch.nn as nn

def set_batchnorm_eval(module):
    if isinstance(module, nn.modules.batchnorm._BatchNorm):
        module.eval()
~~~

Sau mỗi `model.train()`, gọi:

~~~python
model.apply(set_batchnorm_eval)
~~~

Điều này giữ running statistics không cập nhật. Learnable affine parameters của BatchNorm vẫn có thể nhận gradient nếu `requires_grad=True`; eval mode không tự freeze chúng.

### 11.2. Khi nào cập nhật BatchNorm?

- Target dataset lớn và gần deployment distribution: có thể thử cập nhật running stats.
- Target dataset nhỏ hoặc batch size rất nhỏ: thường thử freeze stats trước.
- Target domain shift mạnh: có thể cần recalibration bằng dữ liệu train target (không dùng test), hoặc fine-tune normalization cẩn thận.
- BatchNorm không có running stats (`track_running_stats=False`) có hành vi khác; cần kiểm tra config.

LayerNorm/GroupNorm không dùng running mean/variance như BatchNorm, nên vấn đề này khác. Dropout cũng thay đổi theo train/eval mode.

## 12. Chọn block theo kiến trúc

Tên block khác nhau giữa các backbone:

| Kiến trúc | Các phần thường gặp | Cách mở dần minh họa |
|---|---|---|
| ResNet | stem, layer1–layer4, fc | layer4 → layer3 → layer2/layer1 |
| EfficientNet | stem, MBConv stages, head | stages cuối → stages trước |
| ConvNeXt | stem, stages, downsample layers, head | stage cuối → stage trước |
| Vision Transformer | patch embedding, transformer blocks, norm, head | blocks cuối → blocks trước |
| BERT-like encoder | embeddings, encoder layers, pooler/head | encoder layers cuối → layers trước |
| Audio Transformer/Conformer | frontend, encoder blocks, task head | blocks cuối → blocks trước |

Không nên hard-code tên `layer4` cho mọi kiến trúc. Hãy xác định module hierarchy của model cụ thể và viết hàm chọn block theo tên/đối tượng module.

### 12.1. ViT và Transformer encoders

Với ViT, có thể freeze patch embedding và các transformer blocks đầu, mở các blocks cuối. LayerNorm không cần freeze running stats như BatchNorm. Positional embeddings có thể được giữ nguyên hoặc nội suy khi resolution/token count thay đổi, tùy kiến trúc và pretrained implementation.

Với text encoder, có thể mở dần các encoder layers cuối và giữ embedding/lower layers frozen. Cần kiểm tra tokenizer/vocabulary và sequence length có tương thích với pretrained checkpoint.

### 12.2. Audio, time series và graph

Với audio, có thể thay classifier head sau acoustic encoder; frontend (mel spectrogram, normalization, sample rate) phải khớp pretraining. Với time series, thay forecasting/classification head và xem xét sampling interval, channel schema. Với GNN, head có thể thay cho node/edge/graph task; graph construction và feature schema là một phần của input contract.

## 13. Ví dụ PyTorch: ResNet18 pretrained

Ta minh họa image classification với torchvision ResNet18. Backbone pretrained ImageNet được giữ lại; classifier `fc` được thay bằng `Identity`, sau đó gắn head mới.

~~~python
import torch
from torch import nn
from torchvision.models import resnet18, ResNet18_Weights

weights = ResNet18_Weights.DEFAULT
backbone = resnet18(weights=weights)

feature_dim = backbone.fc.in_features
backbone.fc = nn.Identity()

class TransferResNet(nn.Module):
    def __init__(self, backbone, feature_dim, num_classes):
        super().__init__()
        self.backbone = backbone
        self.head = nn.Linear(feature_dim, num_classes)

    def forward(self, images):
        features = self.backbone(images)
        return self.head(features)

model = TransferResNet(
    backbone=backbone,
    feature_dim=feature_dim,
    num_classes=8,
)
device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)
model = model.to(device)
~~~

Trong ví dụ, `backbone` trả feature vector sau global average pooling. `head` mới tạo 8 logits cho mỗi ảnh. `num_classes` phải bằng số class IDs trong label mapping.

### 13.1. Preprocessing phải khớp pretrained weights

Weights object cung cấp transform inference tương ứng:

~~~python
eval_transform = weights.transforms()
print(eval_transform)
~~~

Khi train, có thể thêm augmentation hình học/photometric phù hợp, nhưng vẫn dùng normalization mean/std của pretrained weights. Ví dụ ImageNet:

~~~python
from torchvision import transforms

train_transform = transforms.Compose([
    transforms.RandomResizedCrop(224),
    transforms.RandomHorizontalFlip(),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225],
    ),
])
~~~

Các transform chính xác phụ thuộc checkpoint và dữ liệu. Nếu target ảnh y tế, ảnh vệ tinh hoặc ảnh grayscale, không áp dụng augmentation/normalization một cách máy móc; cần thiết kế input adapter hoặc chuyển đổi channels phù hợp với pretraining.

## 14. Phase 1: freeze backbone, train head

Đóng băng backbone và chỉ mở head:

~~~python
for parameter in model.backbone.parameters():
    parameter.requires_grad = False

for parameter in model.head.parameters():
    parameter.requires_grad = True

optimizer = torch.optim.AdamW(
    model.head.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)
criterion = nn.CrossEntropyLoss()
~~~

Training loop:

~~~python
for epoch in range(head_epochs):
    model.train()
    model.backbone.eval()
    model.head.train()

    for images, labels in train_loader:
        images = images.to(device)
        labels = labels.to(device, dtype=torch.long)

        optimizer.zero_grad(set_to_none=True)
        with torch.no_grad():
            features = model.backbone(images)
        logits = model.head(features)
        loss = criterion(logits, labels)
        loss.backward()
        optimizer.step()
~~~

Vì backbone hoàn toàn frozen, `torch.no_grad()` tiết kiệm bộ nhớ trong forward. Khi mở backbone ở phase sau, không được tiếp tục bọc forward backbone trong `no_grad()`.

## 15. Phase 2: mở block cuối

Với ResNet18, mở `layer4`:

~~~python
for parameter in model.backbone.layer4.parameters():
    parameter.requires_grad = True

optimizer.add_param_group({
    "params": model.backbone.layer4.parameters(),
    "lr": 1e-4,
    "weight_decay": 1e-4,
})
~~~

Optimizer hiện có head group ở learning rate \(10^{-3}\) và `layer4` ở \(10^{-4}\). Không khởi tạo lại optimizer nếu muốn giữ Adam moments của head. Nếu dùng scheduler đã tạo trước đó, phải kiểm tra cách scheduler xử lý group mới.

### 15.1. Thiết lập train/eval mode theo stage

Khi fine-tune `layer4`, các block trước giữ eval mode; `layer4` ở train mode. Có thể giữ BatchNorm running statistics cố định trong giai đoạn này:

~~~python
import torch.nn as nn

def set_batchnorm_eval(module):
    if isinstance(module, nn.modules.batchnorm._BatchNorm):
        module.eval()

def configure_resnet_phase(model, trainable_stages):
    model.train()
    stage_names = {
        "conv1", "bn1", "relu", "maxpool",
        "layer1", "layer2", "layer3", "layer4", "avgpool",
    }
    for name, module in model.backbone.named_children():
        if name in stage_names:
            module.train(name in trainable_stages)

    # Tùy chọn: giữ running stats của mọi BatchNorm cố định.
    model.backbone.apply(set_batchnorm_eval)
    model.head.train()
~~~

Gọi trong mỗi epoch:

~~~python
for epoch in range(finetune_epochs):
    configure_resnet_phase(model, {"layer4"})
    for images, labels in train_loader:
        images = images.to(device)
        labels = labels.to(device, dtype=torch.long)
        optimizer.zero_grad(set_to_none=True)
        logits = model(images)
        loss = criterion(logits, labels)
        loss.backward()
        optimizer.step()
~~~

`configure_resnet_phase` dùng tên module của ResNet; không áp dụng trực tiếp cho ViT/ConvNeXt. `model.backbone.apply(set_batchnorm_eval)` giữ BatchNorm statistics cố định, kể cả trong `layer4`, nhưng các convolution weights của `layer4` vẫn được cập nhật qua gradient.

## 16. Phase 3: mở thêm layer3

Nếu validation cho thấy cần thích nghi thêm:

~~~python
for parameter in model.backbone.layer3.parameters():
    parameter.requires_grad = True

optimizer.add_param_group({
    "params": model.backbone.layer3.parameters(),
    "lr": 5e-5,
    "weight_decay": 1e-4,
})
~~~

Training mode:

~~~python
for epoch in range(next_phase_epochs):
    configure_resnet_phase(
        model, {"layer3", "layer4"}
    )
    for images, labels in train_loader:
        images = images.to(device)
        labels = labels.to(device, dtype=torch.long)
        optimizer.zero_grad(set_to_none=True)
        logits = model(images)
        loss = criterion(logits, labels)
        loss.backward()
        optimizer.step()
~~~

Ở phase này `layer1`, `layer2` và stem vẫn frozen/eval; `layer3`, `layer4` trainable; BatchNorm statistics vẫn được giữ cố định theo helper. Nếu target data đủ lớn và có lý do domain shift, có thể thử mở running statistics trong một thí nghiệm riêng.

### 16.1. Full fine-tuning

Nếu validation cho thấy cần thích nghi toàn backbone, có thể mở tất cả tham số và tạo optimizer mới:

~~~python
for parameter in model.backbone.parameters():
    parameter.requires_grad = True

optimizer = torch.optim.AdamW([
    {"params": model.head.parameters(), "lr": 1e-3},
    {"params": model.backbone.parameters(), "lr": 1e-5},
], weight_decay=1e-4)
~~~

Đây là cấu hình mới, không chạy nối tiếp trên optimizer đã chứa các group `layer3`/`layer4`, nếu không sẽ thêm trùng parameters. Khi train, có thể gọi `model.train()` cho toàn bộ backbone; nếu muốn giữ BatchNorm running statistics cố định, tiếp tục áp dụng `set_batchnorm_eval`. Nếu muốn cập nhật stats, cần đánh giá riêng với batch size và target distribution phù hợp.

## 17. Hàm tạo optimizer groups theo phase

Khi có nhiều block, việc thêm từng group thủ công dễ bỏ sót. Có thể tạo optimizer mới ở mỗi phase từ danh sách trainable stages:

~~~python
def make_resnet_optimizer(
    model,
    trainable_stages,
    head_lr=1e-3,
    stage_lrs=None,
    weight_decay=1e-4,
):
    stage_lrs = stage_lrs or {}
    groups = [{
        "params": list(model.head.parameters()),
        "lr": head_lr,
    }]

    for stage_name in trainable_stages:
        stage = getattr(model.backbone, stage_name)
        parameters = [
            p for p in stage.parameters() if p.requires_grad
        ]
        if parameters:
            groups.append({
                "params": parameters,
                "lr": stage_lrs.get(stage_name, 1e-4),
            })

    return torch.optim.AdamW(
        groups, weight_decay=weight_decay
    )
~~~

Trước khi gọi hàm, đặt `requires_grad=True` cho head và các stages cần train; các stages còn lại `False`. Hàm tạo optimizer mới, vì vậy Adam moments bị reset. Nếu muốn giữ state, dùng `add_param_group` và quản lý scheduler tương ứng.

### 17.1. Kiểm tra trainable parameters

Sau mỗi lần đổi phase, kiểm tra số lượng tham số được mở và bảo đảm optimizer quản lý tất cả:

~~~python
trainable = [
    parameter
    for parameter in model.parameters()
    if parameter.requires_grad
]
optimizer_parameters = [
    parameter
    for group in optimizer.param_groups
    for parameter in group["params"]
]

trainable_ids = {id(parameter) for parameter in trainable}
optimizer_ids = [id(parameter) for parameter in optimizer_parameters]

assert trainable_ids.issubset(set(optimizer_ids))
assert len(optimizer_ids) == len(set(optimizer_ids))

trainable_count = sum(
    parameter.numel() for parameter in trainable
)
total_count = sum(
    parameter.numel() for parameter in model.parameters()
)
print(trainable_count, total_count)
~~~

Assertion đầu phát hiện trainable parameters bị bỏ khỏi optimizer; assertion sau phát hiện parameter bị thêm trùng giữa các groups. Nếu intentionally có trainable parameters không được optimizer cập nhật (ví dụ một auxiliary branch), hãy điều chỉnh kiểm tra theo thiết kế đó.

## 18. Validation và checkpoint

Không quyết định mở thêm layer chỉ dựa trên train loss. Theo dõi validation loss, task metrics, khoảng cách train-validation và mức ổn định qua nhiều epoch.

~~~python
import copy
import torch

@torch.no_grad()
def evaluate(model, data_loader, device, criterion):
    model.eval()
    total_loss = 0.0
    total_correct = 0
    total_examples = 0

    for images, labels in data_loader:
        images = images.to(device)
        labels = labels.to(device, dtype=torch.long)
        logits = model(images)
        loss = criterion(logits, labels)

        batch_size = labels.size(0)
        total_loss += loss.item() * batch_size
        total_correct += (
            logits.argmax(dim=1) == labels
        ).sum().item()
        total_examples += batch_size

    return {
        "loss": total_loss / max(total_examples, 1),
        "accuracy": total_correct / max(total_examples, 1),
    }

best_metric = float("-inf")
best_state = None

metrics = evaluate(model, val_loader, device, criterion)
if metrics["accuracy"] > best_metric:
    best_metric = metrics["accuracy"]
    best_state = copy.deepcopy(model.state_dict())
~~~

Đoạn mã minh họa một lần validation và checkpoint. Trong huấn luyện thực tế, đặt phần này sau mỗi epoch hoặc mỗi validation interval. Với dữ liệu mất cân bằng, thay accuracy bằng macro-F1, balanced accuracy, AUROC/AUPRC hoặc metric theo yêu cầu tác vụ.

Khi chuyển từ phase này sang phase khác, checkpoint cần lưu cả model state, phase/stages đã mở, optimizer/scheduler states và preprocessing config nếu muốn resume chính xác.

## 19. Learning-rate schedule qua các phase

Khi mở thêm layer, có thể warm up learning rate của block mới trong một số bước/epoch để tránh cập nhật quá mạnh ngay khi vừa unfreeze. Head đã được huấn luyện có thể tiếp tục dùng learning rate cao hơn backbone, hoặc giảm dần theo schedule.

Các lựa chọn thường gặp:

- Constant LR ngắn cho head warm-up.
- Cosine decay cho từng parameter group.
- ReduceLROnPlateau theo validation metric.
- Linear warmup rồi cosine decay.
- Layer-wise LR decay kết hợp warmup.

Nếu dùng scheduler theo epoch, gọi `scheduler.step()` theo đúng API. Với `ReduceLROnPlateau`, truyền metric validation; với scheduler theo step, gọi theo optimizer step. Không dùng cùng một lịch gọi cho mọi scheduler.

### 19.1. Thay đổi số parameter groups

Nếu thêm group sau khi scheduler đã khởi tạo, một số scheduler giữ `base_lrs` theo danh sách group tại thời điểm khởi tạo. Group mới có thể không được schedule như mong đợi. Hai cách dễ kiểm soát:

1. Tạo optimizer và scheduler mới ở mỗi phase, chấp nhận reset optimizer state.
2. Thêm group và cập nhật scheduler state/base learning rates một cách tường minh, sau đó kiểm tra `optimizer.param_groups` ở mỗi epoch.

Không giả định scheduler tự động hiểu lịch mở layer.

## 20. Chọn thời điểm mở block

Một lịch mở layer có thể dựa trên:

- Số epoch cố định cho mỗi phase.
- Validation metric plateau.
- Khoảng cách giữa train và validation loss.
- Domain gap ước lượng giữa source và target.
- Gradient/feature drift ở các tầng.

Ví dụ quy tắc:

1. Train head đến khi validation metric ngừng cải thiện trong \(P\) epoch.
2. Mở block cuối với learning rate nhỏ.
3. Nếu validation tiếp tục cải thiện, giữ phase hiện tại.
4. Nếu plateau lần nữa và target data đủ, mở block tiếp theo.
5. Dừng khi validation không còn cải thiện hoặc overfit tăng.

Không có số epoch \(P\) chung cho mọi dataset. Cần dùng validation split phù hợp và không mở thêm layer chỉ để giảm train loss.

## 21. Domain shift và chọn mức fine-tuning

Transfer learning hiệu quả khi pretrained representation có liên quan với target. Có thể xem xét domain shift theo nhiều khía cạnh:

- **Covariate shift:** phân phối input khác nhau.
- **Label shift:** tỷ lệ class khác nhau.
- **Concept shift:** quan hệ giữa input và target thay đổi.
- **Task shift:** target task khác source task.

Ví dụ, ImageNet sang ảnh sản phẩm có thể tương đối gần về cấu trúc hình ảnh; ImageNet sang ảnh X-quang có thể khác về texture, contrast và semantics. Trong trường hợp sau, chỉ train head có thể không đủ.

### 21.1. Dấu hiệu nên mở thêm layer

- Feature extractor frozen cho validation performance thấp.
- Target domain có pattern không được backbone pretrained biểu diễn tốt.
- Training head plateau sớm dù regularization hợp lý.
- Fine-tuning block cuối cải thiện validation ổn định.

### 21.2. Dấu hiệu nên giữ frozen

- Target dataset rất nhỏ.
- Frozen backbone đã đạt validation tốt.
- Mở thêm layer làm validation giảm hoặc variance giữa seed tăng.
- Full fine-tuning gây overfit/catastrophic forgetting.

So sánh frozen và fine-tuned trên cùng data split, preprocessing, training budget và seed policy.

## 22. Catastrophic forgetting và giữ tri thức pretrained

Catastrophic forgetting xảy ra khi fine-tuning làm mô hình mất các biểu diễn hữu ích đã học ở source. Nguyên nhân thường gặp:

- Learning rate quá cao.
- Target dataset nhỏ hoặc lệch.
- Training quá lâu.
- Mở nhiều layer cùng lúc.
- BatchNorm statistics thay đổi mạnh.

Biện pháp:

- Dùng learning rate thấp cho backbone.
- Gradual unfreezing.
- Weight decay và early stopping.
- Mix dữ liệu source/target nếu được phép và phù hợp.
- L2-SP/regularization quanh pretrained weights.
- Adapter/LoRA thay vì cập nhật toàn bộ backbone.

Một penalty có thể viết:

\[
\mathcal L_{\mathrm{total}}=
\mathcal L_{\mathrm{target}}+
\lambda\|\theta-\theta_s\|_2^2.
\]

Penalty giữ tham số gần pretrained initialization. \(\lambda\) quá lớn cản trở thích nghi; quá nhỏ gần như không có tác dụng. Cần tune bằng validation.

## 23. Regularization và augmentation

Head mới có thể overfit nhanh khi target dataset nhỏ. Một số biện pháp:

- Weight decay.
- Dropout trong head.
- Data augmentation đúng semantics.
- Label smoothing cho single-label classification khi phù hợp.
- Mixup/CutMix cho ảnh, nếu không làm hỏng target semantics.
- Early stopping.
- K-fold hoặc repeated splits khi dataset nhỏ.

Augmentation phải phù hợp domain. Horizontal flip không hợp với ảnh có hướng trái/phải mang ý nghĩa; color jitter có thể làm mất tín hiệu trong ảnh y tế; time warping có thể làm sai tốc độ sự kiện. Không dùng augmentation chỉ vì nó phổ biến ở benchmark khác.

## 24. Chuẩn bị target dataset

Trước khi fine-tune, kiểm tra:

1. Label mapping có ổn định và không trùng ID?
2. Train/validation/test có tách theo người dùng, thiết bị, phiên hoặc thời gian khi cần?
3. Có duplicate/near-duplicate samples giữa các split?
4. Preprocessing có khớp pretrained weights?
5. Class imbalance và số lượng mẫu mỗi lớp?
6. Missing/corrupt samples?
7. Domain metadata có bị rò rỉ vào target labels?

### 24.1. Split trước augmentation

Chia dữ liệu gốc trước khi augmentation. Không tạo nhiều biến thể từ cùng một ảnh/đối tượng rồi chia ngẫu nhiên sang train và test. Với video/audio/time series, cần split theo clip/session/source hoặc theo thời gian tùy mục tiêu generalization.

### 24.2. Preprocessing consistency

Normalization, resize/crop, tokenization, audio sample rate, spectrogram settings hoặc graph construction phải nhất quán giữa train và inference. Nếu thay preprocessing sau khi pretrained weights đã được chọn, cần đánh giá lại vì input distribution đã thay đổi.

### 24.3. Class imbalance

Nếu target classes mất cân bằng, chỉ nhìn accuracy có thể gây hiểu nhầm. Có thể dùng class weights, weighted sampler, focal loss hoặc threshold calibration tùy tác vụ. Các lựa chọn phải dựa trên validation và metric mục tiêu.

## 25. Đánh giá transfer learning

Nên đánh giá cả chất lượng dự đoán lẫn chi phí thích nghi:

| Khía cạnh | Chỉ số/kiểm tra |
|---|---|
| Classification | Accuracy, macro-F1, per-class recall, confusion matrix |
| Imbalanced classification | Balanced accuracy, PR-AUC/AUPRC, calibration |
| Regression | MAE, RMSE, \(R^2\) theo domain |
| Segmentation | mIoU, Dice, per-class IoU |
| Retrieval/embedding | Recall@K, mAP, NDCG@K |
| Generalization | Metric theo domain/entity/time subgroup |
| Efficiency | Trainable parameter count, GPU memory, training time |
| Stability | Mean ± std qua nhiều seeds |

Ngoài metric tổng, nên so sánh:

- Frozen backbone + head.
- Chỉ mở block cuối.
- Mở hai/ba block cuối.
- Full fine-tuning.
- Nếu có thể, train-from-scratch baseline.

Không phải lúc nào train-from-scratch cũng cần thiết, nhưng nó giúp xác định pretrained weights có thực sự mang lại lợi ích khi dữ liệu target đủ lớn.

## 26. Thiết kế ablation

Một thí nghiệm kiểm soát có thể dùng bảng:

| Experiment | Backbone | Head | Learning rate |
|---|---|---|---|
| A | Frozen | Train | Head LR |
| B | Last block trainable | Train | Head LR > block LR |
| C | Last two blocks trainable | Train | Layer-wise LR |
| D | Fully trainable | Train | Discriminative LR |
| E | LoRA/adapters | Train | Adapter/head LR |

Giữ cùng:

- Data split và label mapping.
- Preprocessing/augmentation.
- Training budget hoặc tiêu chí early stopping.
- Validation policy.
- Random seeds hoặc số lần lặp.
- Evaluation metric.

Khi so sánh, báo cả số trainable parameters và thời gian. Một model tăng 0.2 điểm metric nhưng cần gấp nhiều lần compute có thể không phù hợp deployment.

## 27. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Quên thay head | Output dimension sai hoặc label mapping không khớp | Thay head theo target task |
| Freeze backbone nhưng optimizer vẫn chứa nhầm parameters | Cấu hình khó kiểm soát, cập nhật ngoài ý muốn khi unfreeze | Kiểm tra parameter groups |
| Unfreeze nhưng không thêm vào optimizer | Layer có gradient nhưng không được optimizer cập nhật | `add_param_group` hoặc rebuild optimizer |
| Dùng `no_grad()` sau khi unfreeze | Không có gradient đi vào backbone | Bỏ `no_grad()` cho phần fine-tune |
| Chỉ dùng `requires_grad=False` để freeze BatchNorm | Running stats vẫn thay đổi trong train mode | Quản lý BatchNorm eval/freeze stats |
| Gọi `model.train()` rồi quên đặt lại frozen modules eval | Dropout/BatchNorm của frozen blocks hoạt động không mong muốn | Thiết lập mode theo phase mỗi epoch |
| Một LR quá cao cho mọi layer | Catastrophic forgetting | Differential/layer-wise LR |
| Một LR quá thấp cho head mới | Head học chậm | Head LR cao hơn backbone |
| Unfreeze quá sớm/toàn bộ ngay | Overfit và training instability | Head warm-up, mở dần |
| Giữ toàn bộ frozen quá lâu dù domain shift lớn | Under-adaptation | Thử partial/full fine-tuning |
| Rebuild optimizer mà không ghi nhận state reset | Training phase không tái lập | Lưu optimizer state hoặc ghi phase reset |
| Scheduler không quản lý group mới | LR mới không giảm/warmup như dự kiến | Rebuild/cập nhật scheduler |
| Preprocessing không khớp checkpoint | Feature distribution sai | Dùng đúng weights transforms |
| Label mapping thay đổi | Dự đoán gắn nhãn sai | Lưu mapping version |
| Split sau augmentation | Leakage từ bản sao cùng sample | Split dữ liệu gốc trước augmentation |
| Chỉ báo accuracy | Che khuất class hiếm | Macro-F1, per-class recall, AUPRC |
| Mở block theo train loss | Overfit | Quyết định bằng validation |

## 28. Quy trình thực hiện

1. **Chọn pretrained checkpoint:** xác minh kiến trúc, source data, license và input preprocessing.
2. **Kiểm tra target task:** loại output, số lớp/chiều output, label mapping và metric.
3. **Thay head:** xác định feature dimension và khởi tạo task-specific head.
4. **Chia dữ liệu:** tách theo group/time khi cần; loại duplicate leakage.
5. **Chuẩn hóa dữ liệu:** khớp preprocessing với pretrained checkpoint.
6. **Baseline frozen:** freeze backbone, train head, theo dõi validation.
7. **Đánh giá domain gap:** xác định frozen representation có đủ tốt không.
8. **Unfreeze block cuối:** thêm optimizer group với LR thấp hơn head.
9. **Mở dần thêm block:** chỉ khi validation/ablation cho thấy lợi ích.
10. **Quản lý modes:** frozen modules eval, trainable modules train, BatchNorm policy rõ ràng.
11. **Checkpoint theo phase:** lưu model/optimizer/scheduler/stages và preprocessing.
12. **Chọn cấu hình:** so sánh frozen, partial, full fine-tuning trên cùng protocol.
13. **Test cuối:** đánh giá checkpoint đã chọn một lần trên test set.
14. **Đóng gói inference:** model weights, preprocessing, label mapping và version.

## 29. Bài tập thực hành

### Bài A — Thay head

Một ResNet pretrained có feature dimension 512 và classifier 1.000 output. Target task có 7 lớp.

1. Head mới cần có shape trọng số nào?
2. Vì sao giữ nguyên classifier 1.000 output có thể không phù hợp?
3. Với single-label classification, dùng loss nào trong PyTorch?

### Bài B — Freeze và eval mode

Một backbone có BatchNorm. Nhóm đặt tất cả parameters `requires_grad=False`, nhưng vẫn gọi `model.train()` mỗi epoch.

1. Trọng số convolution có được optimizer cập nhật không?
2. BatchNorm running statistics có thể thay đổi không?
3. Cần làm gì nếu muốn giữ running stats cố định?

### Bài C — Gradual unfreezing

Một ResNet có stem và `layer1` đến `layer4`. Hãy đề xuất ba phase từ frozen backbone đến partial fine-tuning.

1. Mỗi phase mở những phần nào?
2. Vì sao thường mở `layer4` trước `layer3`?
3. Khi nào nên dừng mà không mở hết backbone?

### Bài D — Differential learning rate

Một cấu hình dùng:

\[
\eta_{\mathrm{head}}=10^{-3},\quad
\eta_{\mathrm{layer4}}=10^{-4},\quad
\eta_{\mathrm{layer3}}=5\times10^{-5}.
\]

1. Tỷ lệ LR head/layer4 là bao nhiêu?
2. Vì sao layer3 có LR thấp hơn layer4?
3. Điều gì có thể xảy ra nếu backbone dùng LR \(10^{-2}\)?

### Bài E — Optimizer groups

Ban đầu optimizer chỉ chứa head parameters. Sau 5 epoch, nhóm đặt `layer4.requires_grad=True` nhưng không sửa optimizer.

1. Gradient của layer4 có thể được tính không?
2. Optimizer có cập nhật layer4 không?
3. Nêu hai cách sửa và trade-off của chúng.

### Bài F — BatchNorm policy

Target dataset có 120 ảnh và batch size 4. Backbone pretrained dùng BatchNorm.

1. Vì sao cập nhật running stats có thể không ổn định?
2. Một baseline an toàn để thử là gì?
3. Khi nào có thể thử recalibrate/update stats?

### Bài G — Data leakage

Một ảnh gốc được augment thành 5 ảnh. Nhóm chia ngẫu nhiên 5 biến thể này vào cả train và test.

1. Vấn đề gì xảy ra?
2. Thứ tự split/augmentation đúng là gì?
3. Nêu một cách phát hiện duplicate leakage.

### Bài H — Chọn chiến lược

Hai target tasks:

- Task 1: 500 ảnh sản phẩm, rất gần ảnh tự nhiên.
- Task 2: 30.000 ảnh X-quang, domain khác rõ so với ImageNet.

1. Đề xuất baseline cho mỗi task.
2. Vì sao không thể kết luận trước rằng Task 2 chắc chắn cần full fine-tuning?
3. Thiết kế ablation để chọn số block mở.

## 30. Tự đối chiếu

**Bài A:** Head mới là `Linear(512, 7)`, trọng số có shape `[7, 512]` và bias `[7]`. Classifier 1.000 output không khớp target labels nếu không có mapping/định nghĩa tương ứng. Single-label classification dùng `CrossEntropyLoss` nhận logits và class indices.

**Bài B:** Convolution weights không được optimizer cập nhật nếu `requires_grad=False` và optimizer không có cơ chế cập nhật khác. BatchNorm running stats vẫn có thể thay đổi khi module ở train mode. Đặt BatchNorm modules ở eval mode sau mỗi lần gọi `model.train()`, hoặc giữ frozen backbone ở eval.

**Bài C:** Phase 1 chỉ train head; phase 2 train head + `layer4`; phase 3 train head + `layer4` + `layer3`. `layer4` gần head và thường chứa semantics cấp cao hơn nên mở trước là heuristic hợp lý. Dừng nếu validation không cải thiện, dataset nhỏ hoặc partial model đã đạt mục tiêu.

**Bài D:** Head LR gấp 10 lần layer4. Layer3 gần input hơn và giữ feature tổng quát nên thường dùng LR nhỏ hơn. LR \(10^{-2}\) cho backbone có thể làm pretrained representation thay đổi quá nhanh, gây mất tri thức/unstable training.

**Bài E:** Gradient layer4 có thể được tính nếu forward không nằm trong `no_grad()` và `requires_grad=True`; nhưng optimizer không cập nhật nếu parameters chưa nằm trong optimizer. Có thể `add_param_group` để giữ state của head, hoặc rebuild optimizer với tất cả groups nhưng Adam moments có thể bị reset.

**Bài F:** Batch size 4 tạo batch statistics nhiễu, 120 ảnh ít nên running estimates có thể lệch. Baseline: freeze BatchNorm running stats, train head và/hoặc block cuối. Có thể thử recalibration/update stats khi có tập train target đủ đại diện cho deployment, tuyệt đối không dùng test để fit stats.

**Bài G:** Các biến thể gần như cùng ảnh khiến test chứa thông tin rất giống train, làm metric lạc quan. Chia ảnh gốc theo group trước, rồi chỉ augment train (validation/test dùng preprocessing đánh giá). Có thể dùng perceptual hash, file hash hoặc image embeddings để tìm duplicate/near-duplicate.

**Bài H:** Task 1 nên bắt đầu với frozen backbone + head, sau đó thử mở layer4 nếu validation cần. Task 2 có nhiều dữ liệu hơn và domain shift lớn nên thử head-only, partial và full fine-tuning với LR nhỏ; nhưng label quality, class balance, image preprocessing và số ảnh độc lập cũng ảnh hưởng. Ablation giữ cùng split/augmentation/compute budget, so sánh head-only, layer4, layer4+layer3 và full model qua nhiều seed.

## 31. Ghi nhớ

- Transfer learning khởi tạo mô hình từ pretrained weights và thích nghi với target task/domain.
- Prediction head cần được thay để khớp output space của target task.
- Feature extraction chỉ train head; partial fine-tuning mở một số block; full fine-tuning mở toàn backbone.
- `requires_grad=False`, `module.eval()` và `torch.no_grad()` có vai trò khác nhau.
- Gradual unfreezing thường mở block gần head trước, nhưng phải quyết định theo validation và domain shift.
- Discriminative learning rates thường đặt head LR cao hơn, các layer gần input thấp hơn.
- Khi mở thêm layer, phải thêm parameters vào optimizer hoặc rebuild optimizer; scheduler cần đồng bộ.
- BatchNorm running stats không tự freeze khi parameters bị đóng băng; cần quản lý train/eval mode.
- Preprocessing, label mapping và split protocol phải nhất quán; split dữ liệu gốc trước augmentation.
- Đánh giá frozen, partial và full fine-tuning bằng cùng protocol, nhiều seed và metric phù hợp.

Thay head, đóng băng backbone và mở dần các khối là một quy trình có kiểm soát để chuyển tri thức pretrained sang tác vụ mới. Chìa khóa không nằm ở việc mở càng nhiều layer càng tốt, mà ở việc chọn đúng phần cần thích nghi, đặt learning rate phù hợp và kiểm chứng bằng validation/test protocol đáng tin cậy.
