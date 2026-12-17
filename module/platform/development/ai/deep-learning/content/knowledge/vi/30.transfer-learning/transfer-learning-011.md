# So sánh huấn luyện từ đầu với chuyển giao trên cùng nhiệm vụ

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Học chuyển giao  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào so sánh thực nghiệm giữa khởi tạo ngẫu nhiên và khởi tạo từ checkpoint tiền huấn luyện khi giải cùng một tác vụ downstream.

Khi xây dựng một mô hình cho tác vụ mới, nhóm có hai lựa chọn cơ bản. **Huấn luyện từ đầu** (*training from scratch*) khởi tạo các tham số ngẫu nhiên và học toàn bộ biểu diễn từ dữ liệu downstream. **Học chuyển giao** (*transfer learning*) bắt đầu từ một mô hình đã học trên dữ liệu hoặc tác vụ nguồn, sau đó thay head và thích nghi với dữ liệu downstream.

Không thể kết luận cách nào tốt hơn chỉ bằng một lần chạy hoặc một con số benchmark. Kết quả phụ thuộc vào lượng nhãn, độ gần nhau giữa miền nguồn và miền đích, kiến trúc, pretraining objective, chất lượng checkpoint, chiến lược fine-tuning và ngân sách tính toán. Một phép so sánh có ý nghĩa phải giữ cùng downstream task, split, metric và quy tắc tuning; đồng thời công bố chi phí pretraining để người đọc hiểu đầy đủ lợi thế của checkpoint có sẵn.

Bài học xây dựng protocol so sánh công bằng, giải thích các chiến lược frozen/partial/full fine-tuning, hướng dẫn triển khai PyTorch trên cùng backbone và phân tích các tình huống transfer có lợi, không có lợi hoặc gây negative transfer. Cuối bài có cách đọc learning curves, tính chi phí vòng đời và lập báo cáo thực nghiệm.

Sau bài này, người học có thể:

1. Phân biệt training from scratch và transfer learning.
2. Thiết kế phép so sánh trên cùng downstream task.
3. Kiểm soát kiến trúc, split, label budget, augmentation và tuning budget.
4. Phân tích ảnh hưởng của source-target domain gap và pretraining objective.
5. So sánh frozen encoder, partial fine-tuning và full fine-tuning.
6. Triển khai hai cách khởi tạo bằng PyTorch.
7. Đánh giá chất lượng, label efficiency, compute và độ bất định.
8. Nhận diện negative transfer, leakage và các kết luận không hợp lệ.

## 1. Hai cách bắt đầu một mô hình

### 1.1. Huấn luyện từ đầu

Với training from scratch, tham số mô hình được khởi tạo ngẫu nhiên:

\[
\theta_0\sim\operatorname{Init}(\cdot).
\]

Mô hình học trực tiếp từ tập downstream:

\[
\theta^*=
\arg\min_\theta
\mathbb E_{(x,y)\sim D_{\mathrm{target}}}
\left[
\mathcal L(f_\theta(x),y)
\right].
\]

Toàn bộ feature extractor và task head cần học từ dữ liệu đích. Phương pháp này cho phép mô hình thích nghi tự do với phân phối downstream, nhưng thường cần đủ dữ liệu, compute và thời gian tối ưu.

### 1.2. Học chuyển giao

Với transfer learning, ta bắt đầu từ tham số pretrained:

\[
\theta_0=\theta_{\mathrm{source}}.
\]

Sau đó thay hoặc điều chỉnh task head và tối ưu trên dữ liệu downstream:

\[
(\theta^*,\phi^*)=
\arg\min_{\theta,\phi}
\mathbb E_{(x,y)\sim D_{\mathrm{target}}}
\left[
\mathcal L(g_\phi(f_\theta(x)),y)
\right].
\]

Ở đây \(\theta_{\mathrm{source}}\) là backbone đã pretrained, còn \(\phi\) là head mới cho tác vụ đích. Có thể đóng băng toàn bộ backbone, chỉ mở một số tầng hoặc fine-tune toàn bộ.

### 1.3. Khác biệt cốt lõi

| Thành phần | Training from scratch | Transfer learning |
|---|---|---|
| Khởi tạo backbone | Ngẫu nhiên | Weights pretrained |
| Task head | Khởi tạo mới | Thường thay hoặc khởi tạo mới |
| Feature learning | Học từ dữ liệu downstream | Kế thừa rồi thích nghi |
| Nhu cầu nhãn | Có thể cao | Có thể thấp hơn nếu source phù hợp |
| Compute downstream | Thường cao hơn để học feature | Có thể thấp hơn hoặc cần tuning thêm |
| Rủi ro đặc thù | Chưa học đủ biểu diễn | Domain mismatch, negative transfer, checkpoint constraints |
| Phụ thuộc bên ngoài | Ít phụ thuộc checkpoint | Phụ thuộc provenance, license và preprocessing |

Transfer learning không có nghĩa luôn đóng băng backbone. Fine-tuning toàn bộ vẫn là transfer learning vì tham số bắt đầu từ checkpoint pretrained.

## 2. Cùng một tác vụ downstream nghĩa là gì?

### 2.1. Giữ cố định bài toán

Hai phương pháp phải giải cùng:

- Input schema và output definition.
- Train, validation và test split.
- Label mapping và quy tắc loại mẫu.
- Metric chính và cách tính metric.
- Ngưỡng chất lượng cần đạt.
- Điều kiện inference và phần cứng đích.

Ví dụ, nếu tác vụ là phân loại 12 lớp ảnh sản phẩm, cả hai mô hình phải nhận cùng ảnh, dự đoán cùng 12 lớp và được đánh giá trên cùng test examples.

### 2.2. Cùng dữ liệu downstream

Ở mỗi lần chạy, hai phương pháp cần dùng cùng sample IDs trong train subset. Nếu transfer model được huấn luyện trên mẫu dễ hơn hoặc có nhiều nhãn hơn, phép so sánh không còn cô lập được ảnh hưởng của pretrained initialization.

Giữ nguyên validation và test qua tất cả phương pháp. Không thay test split theo seed hoặc theo checkpoint.

### 2.3. Cùng metric

Metric phải phản ánh mục tiêu của tác vụ:

| Tác vụ | Metric gợi ý |
|---|---|
| Single-label classification | Accuracy, Macro F1, AUROC |
| Imbalanced classification | Macro F1, AUPRC, per-class recall |
| Detection | mAP, AP theo lớp |
| Segmentation | mIoU, Dice |
| Retrieval | Recall@k, MRR, nDCG |
| Regression | MAE, RMSE, \(R^2\) |
| Forecasting | MAE, RMSE, MASE theo horizon |
| Graph prediction | Metric theo node, edge hoặc graph task |

Không chọn metric sau khi đã nhìn test results. Metric chính và cách xử lý class imbalance cần được xác định trước.

## 3. Hai cấp độ so sánh: kiểm soát và triển khai

### 3.1. Controlled comparison

Mục tiêu là cô lập ảnh hưởng của pretrained initialization. Khi có thể, dùng cùng kiến trúc backbone:

- Scratch: cùng backbone nhưng khởi tạo ngẫu nhiên.
- Transfer: cùng backbone, nạp pretrained weights.
- Cùng task head structure.
- Cùng downstream data, split, augmentation và metric.
- Cùng số lần tuning hoặc một quy tắc tuning được định trước.

Đây là phép so sánh phù hợp để hỏi: với cùng kiến trúc và dữ liệu đích, pretrained weights có giúp ích không?

### 3.2. Practical system comparison

Trong triển khai thật, hai phương án có thể khác kiến trúc, kích thước hoặc pretraining corpus. Khi đó câu hỏi là: hệ thống nào đáp ứng yêu cầu tốt hơn trong điều kiện thực tế?

Phải báo rõ:

- Khác biệt về số tham số và FLOPs.
- Dữ liệu và compute pretraining.
- Thời gian fine-tuning.
- Latency và memory khi inference.
- License, dependency và chi phí vận hành.

Kết quả practical comparison hữu ích cho quyết định sản phẩm nhưng không chứng minh rằng chênh lệch chỉ đến từ transfer learning.

### 3.3. Không đánh đồng hai kết luận

Nếu một pretrained ViT lớn thắng một CNN nhỏ train from scratch, ta chỉ có thể nói hệ thống ViT pretrained đạt kết quả cao hơn trong protocol đó. Không thể kết luận pretrained initialization tự nó tạo ra toàn bộ chênh lệch, vì kiến trúc và capacity cũng khác.

## 4. Các yếu tố ảnh hưởng kết quả

### 4.1. Số lượng nhãn downstream

Khi nhãn ít, pretrained representation có thể cung cấp prior hữu ích. Khi nhãn tăng, mô hình scratch có thêm tín hiệu để tự học feature. Tuy nhiên, đây là xu hướng cần kiểm tra, không phải quy luật bảo đảm.

Nên đánh giá nhiều label budgets, ví dụ 1%, 5%, 10%, 25%, 50% và 100%, hoặc fixed examples per class. Dùng nested subsets và cùng sample IDs giữa các phương pháp.

### 4.2. Source-target domain gap

Transfer có thể thuận lợi khi source và target chia sẻ cấu trúc hữu ích:

- Ảnh tự nhiên sang ảnh sản phẩm có thể giữ một số feature hình dạng và texture.
- Audio speech sang tác vụ nhận diện giọng nói khác có thể giữ đặc trưng âm học.
- Language model đa ngôn ngữ sang tiếng Việt có thể cung cấp biểu diễn ngôn ngữ, tùy mức độ phủ dữ liệu.
- Time-series model từ cảm biến tương tự có thể học dynamics có ích.
- Graph encoder từ cùng loại quan hệ có thể chuyển giao cách tổng hợp neighborhood.

Domain gap lớn có thể làm giảm lợi ích hoặc gây negative transfer.

### 4.3. Pretraining objective

Checkpoint supervised classification, contrastive learning, masked prediction, reconstruction hoặc causal prediction khuyến khích các biểu diễn khác nhau. Hãy kiểm tra objective có liên hệ với downstream task không.

Ví dụ, embedding được tối ưu cho retrieval có thể mạnh với similarity search nhưng không nhất thiết là lựa chọn tốt nhất cho mọi regression task.

### 4.4. Chất lượng checkpoint

Các yếu tố gồm:

- Chất lượng và độ phủ pretraining data.
- Training recipe và số bước tối ưu.
- Kiến trúc và kích thước.
- Dữ liệu trùng lặp hoặc contamination.
- Checkpoint có phải bản tốt nhất theo validation nguồn không.
- Model card, provenance và điều khoản sử dụng.

Không thể suy ra chất lượng chỉ từ tên model hoặc số lượng tham số.

### 4.5. Optimization và regularization

Scratch và transfer có thể cần hyperparameters khác nhau. Pretrained backbone thường cần learning rate nhỏ hơn head mới. Scratch model có thể cần lịch warmup, regularization và số epoch khác.

Để so sánh công bằng, không nhất thiết buộc hai mô hình dùng một learning rate duy nhất; thay vào đó, cho mỗi phương pháp ngân sách tuning tương đương và công bố protocol.

## 5. Các chiến lược transfer learning

### 5.1. Frozen feature extractor

Đóng băng backbone:

\[
\theta=\theta_{\mathrm{source}},
\]

và chỉ học head:

\[
\phi^*=\arg\min_\phi
\mathcal L(g_\phi(f_\theta(x)),y).
\]

Ưu điểm:

- Ít tham số cần cập nhật.
- Nhanh và ít tốn GPU memory.
- Hạn chế overfitting khi nhãn rất ít.
- Đo được mức hữu ích của representation pretrained.

Hạn chế:

- Không thích nghi feature extractor với domain đích.
- Nếu domain gap lớn, performance có thể thấp.
- Chỉ một head tuyến tính có thể không khai thác hết thông tin.

### 5.2. Partial fine-tuning

Đóng băng phần lớn backbone, mở một số block cuối:

- CNN: mở stage cuối.
- Transformer: mở một số blocks cuối và final normalization.
- Audio encoder: mở các tầng gần task head.
- Graph encoder: mở các message-passing layers cuối hoặc relation modules.

Cách này tạo cân bằng giữa giữ kiến thức pretrained và thích nghi với target domain.

### 5.3. Full fine-tuning

Cập nhật toàn bộ backbone và head:

\[
\min_{\theta,\phi}
\mathcal L(g_\phi(f_\theta(x)),y).
\]

Full fine-tuning có thể đạt hiệu năng cao khi có đủ nhãn và domain target cần thay đổi feature. Với ít nhãn, mô hình có thể overfit hoặc làm mất feature pretrained hữu ích.

### 5.4. Parameter-efficient fine-tuning

Adapter, LoRA hoặc prompt tuning chỉ thêm/cập nhật một phần nhỏ tham số. Những cách này giảm bộ nhớ và giữ phần lớn backbone cố định. Cần báo rõ tham số nào được train và checkpoint base nào được dùng.

### 5.5. Scratch không có frozen phase

Với scratch, không có pretrained representation để đóng băng. Toàn bộ backbone thường được train từ đầu. Nếu chỉ train một head trên backbone random và frozen, đó là baseline kiểm tra tính hữu ích của random features, không phải baseline scratch đầy đủ.

## 6. Thiết kế learning-rate và optimizer

### 6.1. Learning rate cho transfer

Một recipe thường dùng:

\[
\eta_{\mathrm{backbone}}<
\eta_{\mathrm{head}}.
\]

Backbone đã có weights pretrained nên cập nhật nhẹ để tránh phá hủy biểu diễn. Head mới cần học decision boundary từ đầu nên có thể dùng learning rate lớn hơn.

Đây là điểm khởi đầu, không phải quy tắc cố định. Cần chọn bằng validation.

### 6.2. Learning rate cho scratch

Scratch model có thể cần:

- Learning rate phù hợp với initialization.
- Warmup.
- Weight decay.
- Data augmentation.
- Scheduler và đủ optimizer steps.
- Regularization hoặc normalization phù hợp.

Không nên cố tình dùng hyperparameters của transfer cho scratch nếu chúng khiến scratch không hội tụ. So sánh công bằng là cho ngân sách tuning tương đương, không phải ép hai cách khởi tạo dùng cùng mọi tham số.

### 6.3. Số epoch và số optimizer updates

Dataset nhỏ khiến cùng số epoch tạo ra ít updates hơn dataset lớn. Khi so sánh, ghi:

- Epochs.
- Optimizer updates.
- Batch size.
- Số mẫu đã xử lý.
- Wall-clock time.
- Compute/hardware.

Nếu một phương pháp được dừng sớm hơn, cần giải thích quy tắc early stopping và dùng validation giống nhau.

### 6.4. BatchNorm và normalization state

Khi freeze backbone có BatchNorm, việc gọi model.train() có thể vẫn cập nhật running statistics dù weights của layer không có gradient. Nếu muốn frozen feature extractor thực sự cố định, cần giữ backbone ở eval mode trong lúc train head. Với full fine-tuning, BatchNorm policy phải được xác định nhất quán.

## 7. Protocol thực nghiệm đề xuất

### 7.1. Chuẩn bị dữ liệu

1. Chia train/validation/test theo đơn vị độc lập phù hợp.
2. Loại duplicate và near-duplicate giữa các split.
3. Xác định label mapping và class distribution.
4. Tạo label subsets nếu cần đánh giá label efficiency.
5. Khóa preprocessing và augmentation theo từng phương pháp.

Với dữ liệu theo người dùng, bệnh nhân, speaker, thiết bị, chuỗi thời gian hoặc graph family, split theo group/time khi cần. Không random split các window chồng lấn.

### 7.2. Xác định backbone

Controlled comparison nên dùng cùng backbone architecture và input schema. Scratch model khởi tạo ngẫu nhiên; transfer model nạp pretrained weights của đúng kiến trúc. Thay task head giống nhau.

Nếu checkpoint không tương thích chính xác, ghi lại những layer được nạp, bỏ qua hoặc chuyển đổi. Không gọi một mô hình nạp thiếu phần lớn weights là cùng cấu hình transfer mà không giải thích.

### 7.3. Xác định các phương pháp

Một ma trận baseline có thể gồm:

1. Scratch full training.
2. Transfer frozen backbone + linear head.
3. Transfer partial fine-tuning.
4. Transfer full fine-tuning.
5. Nếu phù hợp, parameter-efficient fine-tuning.

Tập hợp này giúp phân biệt lợi ích của representation có sẵn với lợi ích của khả năng thích nghi.

### 7.4. Tuning budget

Cho mỗi phương pháp:

- Cùng số trial hyperparameter hoặc cùng quy tắc tìm kiếm.
- Cùng validation data.
- Cùng tiêu chí chọn checkpoint.
- Cùng chính sách early stopping.
- Cùng ngân sách downstream updates hoặc compute được báo rõ.

Có thể cần learning-rate range khác nhau cho scratch và transfer. Điều quan trọng là không để một phương pháp được tuning kỹ hơn nhiều mà không công bố.

### 7.5. Lặp nhiều seed

Biến thiên đến từ:

- Random initialization.
- Label subset selection.
- Data shuffling và augmentation.
- Dropout và các thành phần stochastic.

Chạy nhiều seed, dùng cùng subset IDs giữa các phương pháp và báo mean/std hoặc confidence interval. Một seed duy nhất không đủ để kết luận chênh lệch nhỏ.

## 8. PyTorch: cùng kiến trúc, hai cách khởi tạo

Ví dụ dùng ResNet-18 cho single-label image classification. Cả hai phương pháp dùng cùng backbone architecture và head shape. Scratch khởi tạo ngẫu nhiên; transfer nạp weights ImageNet do torchvision cung cấp. Khi dùng checkpoint thực tế, cần xác minh đúng phiên bản, preprocessing và license của weights.

### 8.1. Tạo mô hình

~~~python
import torch
from torch import nn
from torchvision.models import (
    resnet18,
    ResNet18_Weights,
)

def build_classifier(num_classes, use_pretrained):
    weights = (
        ResNet18_Weights.DEFAULT
        if use_pretrained
        else None
    )
    backbone = resnet18(weights=weights)
    feature_dim = backbone.fc.in_features
    backbone.fc = nn.Identity()
    head = nn.Linear(feature_dim, num_classes)

    return nn.ModuleDict({
        "backbone": backbone,
        "head": head,
    })

scratch_model = build_classifier(
    num_classes=12,
    use_pretrained=False,
)
transfer_model = build_classifier(
    num_classes=12,
    use_pretrained=True,
)
~~~

Hai model có cùng kiến trúc và số lớp đầu ra. Khác biệt khởi tạo nằm ở backbone; head được khởi tạo mới trong cả hai trường hợp.

### 8.2. Forward function

~~~python
def forward_classifier(model, images):
    features = model["backbone"](images)
    logits = model["head"](features)
    return logits
~~~

### 8.3. Freeze hoặc unfreeze backbone

~~~python
def set_backbone_trainable(model, trainable):
    for parameter in model["backbone"].parameters():
        parameter.requires_grad = trainable

def set_frozen_backbone_eval(model):
    # Gọi sau model.train() khi đang huấn luyện head-only.
    model["backbone"].eval()
~~~

Khi backbone bị đóng băng, gọi eval() giúp BatchNorm không cập nhật running statistics và dropout không hoạt động. Với partial fine-tuning, cần mở đúng layer và quyết định rõ normalization state của từng block.

### 8.4. Optimizer cho scratch và transfer

~~~python
def make_optimizer(model, transfer, lr=1e-3):
    if transfer:
        parameter_groups = [
            {
                "params": model["backbone"].parameters(),
                "lr": lr * 0.1,
            },
            {
                "params": model["head"].parameters(),
                "lr": lr,
            },
        ]
    else:
        parameter_groups = [
            {
                "params": model.parameters(),
                "lr": lr,
            }
        ]

    return torch.optim.AdamW(
        parameter_groups,
        weight_decay=1e-4,
    )
~~~

Ví dụ dùng learning rate backbone thấp hơn head trong transfer. Đây chỉ là cấu hình khởi đầu; scratch và transfer đều cần được tuning trên validation với ngân sách tương đương. Nếu backbone frozen, loại parameters không train khỏi optimizer để tránh cấu hình dư thừa.

### 8.5. Một training epoch

~~~python
import torch.nn.functional as F

def train_one_epoch(
    model,
    loader,
    optimizer,
    device,
    frozen_backbone=False,
):
    model.train()
    if frozen_backbone:
        set_frozen_backbone_eval(model)

    total_loss = 0.0
    total_correct = 0
    total_examples = 0

    for images, labels in loader:
        images = images.to(device)
        labels = labels.to(device).long()

        logits = forward_classifier(model, images)
        loss = F.cross_entropy(logits, labels)

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()

        total_loss += loss.item() * labels.size(0)
        total_correct += (
            logits.argmax(dim=1) == labels
        ).sum().item()
        total_examples += labels.size(0)

    return {
        "loss": total_loss / max(total_examples, 1),
        "accuracy": total_correct / max(total_examples, 1),
    }
~~~

Ví dụ giả định DataLoader trả ảnh đã preprocessing và class IDs liên tục từ 0 đến số lớp trừ 1. Dùng cùng augmentation policy cho hai phương pháp trong controlled comparison, trừ khi nghiên cứu chủ đích kiểm tra một recipe khác.

### 8.6. Validation

~~~python
@torch.no_grad()
def evaluate(model, loader, device):
    model.eval()
    total_loss = 0.0
    total_correct = 0
    total_examples = 0

    for images, labels in loader:
        images = images.to(device)
        labels = labels.to(device).long()
        logits = forward_classifier(model, images)
        loss = F.cross_entropy(logits, labels)

        total_loss += loss.item() * labels.size(0)
        total_correct += (
            logits.argmax(dim=1) == labels
        ).sum().item()
        total_examples += labels.size(0)

    return {
        "loss": total_loss / max(total_examples, 1),
        "accuracy": total_correct / max(total_examples, 1),
    }
~~~

Chọn checkpoint theo validation metric. Không dùng test để chọn epoch, learning rate hoặc mô hình.

## 9. Đánh giá theo nhiều ngân sách nhãn

### 9.1. Vì sao cần learning curve?

Một transfer model có thể thắng scratch ở 5% labels nhưng gần bằng ở 100%. Chỉ báo kết quả 100% sẽ bỏ qua lợi thế tiết kiệm nhãn. Ngược lại, chỉ báo low-label result có thể che khuất khả năng scratch bắt kịp khi dữ liệu đầy đủ.

Vẽ score theo số nhãn:

\[
(n_1,S(n_1)),\ldots,(n_K,S(n_K)).
\]

Nên dùng trục x log scale nếu ngân sách trải nhiều bậc độ lớn.

### 9.2. Nested subsets

Tạo tập con lồng nhau:

\[
D_{n_1}\subseteq D_{n_2}\subseteq\cdots\subseteq D_{n_K}.
\]

Mỗi phương pháp dùng cùng sample IDs tại từng budget. Lặp nhiều seed để đo ảnh hưởng của cách chọn mẫu.

### 9.3. Fixed examples per class

Với classification, có thể dùng 1, 5, 10, 25 hoặc 50 examples per class. Cách này dễ diễn giải trong low-label regime, nhất là khi dataset mất cân bằng. Cần báo per-class support và quy tắc xử lý lớp quá hiếm.

### 9.4. AULC

Có thể tóm tắt label-efficiency curve bằng area under the curve theo log budget:

\[
\mathrm{AULC}=
\frac{1}{\log n_K-\log n_1}
\int_{\log n_1}^{\log n_K}S(e^u)\,du.
\]

AULC cho một số tóm tắt, nhưng không thay thế các điểm riêng lẻ. Khi so sánh, dùng cùng dải label budgets và metric.

### 9.5. Khi không có lợi thế ở low-label

Nếu transfer không thắng ở ít nhãn, kiểm tra:

- Source domain khác target quá xa.
- Pretraining objective không phù hợp.
- Checkpoint hoặc preprocessing sai.
- Frozen backbone quá cứng.
- Learning rate fine-tuning không phù hợp.
- Label subset không đại diện.

Không tự động kết luận transfer learning vô ích; có thể chiến lược thích nghi hoặc checkpoint chưa phù hợp.

## 10. Negative transfer

### 10.1. Định nghĩa

Negative transfer xảy ra khi sử dụng kiến thức từ source làm kết quả downstream kém hơn một baseline phù hợp, chẳng hạn cùng kiến trúc train từ đầu, trong protocol được kiểm soát.

### 10.2. Nguyên nhân

- Source-target domain gap lớn.
- Source labels hoặc objective khuyến khích feature không liên quan.
- Pretraining data lệch hoặc có bias.
- Checkpoint quá chuyên biệt cho tác vụ nguồn.
- Fine-tuning learning rate quá cao làm mất feature hữu ích.
- Backbone quá cứng nên không thích nghi được.
- Preprocessing mismatch.

### 10.3. Dấu hiệu

- Transfer model thấp hơn scratch trên validation qua nhiều seed.
- Frozen probe thấp và fine-tuning cũng không cải thiện.
- Một số nhóm dữ liệu suy giảm rõ rệt.
- Model nhanh overfit hoặc loss không ổn định.

### 10.4. Cách xử lý

- Thử checkpoint khác gần domain hơn.
- Mở nhiều layer hơn hoặc dùng adapter.
- Điều chỉnh learning rate backbone/head.
- Dùng domain-adaptive pretraining nếu có dữ liệu phù hợp.
- Kiểm tra normalization và feature schema.
- So sánh theo subgroup và nhiều seed.

Không che giấu negative transfer bằng cách chỉ báo checkpoint hoặc seed tốt nhất.

## 11. Đo compute và chi phí vòng đời

### 11.1. Downstream compute

Đo:

- Thời gian huấn luyện đến checkpoint được chọn.
- Số optimizer updates.
- GPU/CPU hours.
- Peak memory.
- Số mẫu xử lý.
- Latency và throughput khi inference.

Transfer có thể giảm downstream training compute nhưng không nhất thiết giảm tổng compute của toàn bộ vòng đời.

### 11.2. Pretraining compute

Checkpoint pretrained đã tiêu tốn tài nguyên trong giai đoạn source training. Khi đánh giá lợi ích thực tế, cần công bố thông tin có sẵn:

- Có dùng checkpoint công khai hay nội bộ?
- Chi phí pretraining có được tính vào quyết định không?
- Có phải pretrain riêng cho dự án không?
- Chi phí lưu trữ, tải và cập nhật checkpoint?

Không thể so sánh công bằng tổng compute nếu một phương án bỏ qua toàn bộ chi phí pretraining còn phương án kia tính cả chi phí scratch.

### 11.3. Hai cách báo compute

**Downstream adaptation cost:** chỉ tính fine-tuning/training trên dữ liệu đích. Chỉ số này phù hợp khi checkpoint đã có sẵn và chi phí pretraining là chi phí chìm đối với nhóm sử dụng.

**Lifecycle cost:** tính pretraining, fine-tuning, lưu trữ, inference và bảo trì. Chỉ số này phù hợp khi tổ chức phải tự xây hoặc duy trì toàn bộ hệ thống.

Hãy báo rõ đang dùng cách nào.

### 11.4. Chi phí inference

Một pretrained model lớn có thể giảm thời gian huấn luyện nhưng tăng latency và memory. Đo trên phần cứng đích, cùng batch size, precision và preprocessing. Báo p50/p95 latency nếu hệ thống nhạy với thời gian phản hồi.

## 12. Độ bất định và phân tích thống kê

### 12.1. Lặp nhiều seed

Với \(R\) lần chạy:

\[
\bar S=\frac1R\sum_{r=1}^{R}S_r,
\]

\[
s=\sqrt{\frac1{R-1}
\sum_{r=1}^{R}(S_r-\bar S)^2}.
\]

Báo mean ± standard deviation và số lần lặp. Khi nhãn ít, variation giữa subset seeds có thể lớn hơn variation do optimizer seed.

### 12.2. Paired comparison

Scratch và transfer nên dùng cùng subset seed, validation/test examples. Tính chênh lệch theo từng seed:

\[
\delta_r=S_r^{\mathrm{transfer}}-
S_r^{\mathrm{scratch}}.
\]

Phân tích paired differences giúp giảm nhiễu do độ khó subset khác nhau.

### 12.3. Confidence interval

Có thể bootstrap trên test examples hoặc group độc lập. Nếu nhiều mẫu đến từ cùng người dùng, bệnh nhân, speaker, thiết bị hoặc graph family, bootstrap theo group có thể phù hợp hơn bootstrap từng record.

### 12.4. Không chỉ nhìn p-value

Báo cả:

- Độ lớn chênh lệch.
- Khoảng tin cậy.
- Variance giữa seeds.
- Số nhãn cần để đạt một ngưỡng chất lượng.
- Compute và latency đổi lại cho mức cải thiện.

Chênh lệch nhỏ nhưng ổn định có thể có ý nghĩa vận hành; chênh lệch lớn chỉ xuất hiện ở một seed cần được kiểm tra thêm.

## 13. Mở rộng sang các modality

### 13.1. Ảnh

Scratch cần học feature từ pixel; transfer có thể bắt đầu từ CNN/ViT pretrained. Kiểm tra resolution, color channels, normalization, patch size và domain. Với detection/segmentation, so sánh cả backbone và task-specific neck/head.

### 13.2. Văn bản

Scratch language model cần học tokenizer embedding và các tầng ngôn ngữ từ đầu; transfer có thể dùng pretrained encoder/decoder. Tokenizer phải khớp weights. So sánh max sequence length, vocabulary, language coverage, objective và domain corpus.

### 13.3. Âm thanh

Kiểm tra sample rate, channel policy, waveform/spectrogram representation, window/hop và duration. Transfer từ speech sang environmental audio có thể hữu ích nhưng cần kiểm chứng domain gap. Không thay metadata sample rate mà không resample waveform thật.

### 13.4. Chuỗi thời gian

Kiểm tra tần suất, lookback, biến, đơn vị, missing policy và normalization. Với forecasting, split theo thời gian và bảo đảm không dùng thông tin sau forecast origin. Transfer giữa các sensor/domain cần mapping feature rõ ràng.

### 13.5. Đồ thị

Kiểm tra node/edge schema, directedness, relation types, feature dimensions, self-loop policy và neighborhood sampling. Graph checkpoint phụ thuộc node IDs của graph nguồn có thể không chuyển được sang graph mới. Phân biệt transductive và inductive evaluation.

## 14. Những lỗi khiến phép so sánh sai lệch

| Lỗi | Hệ quả | Cách kiểm soát |
|---|---|---|
| Khác train/test split | Độ khó dữ liệu khác nhau | Dùng cùng split IDs |
| Khác label subset | Một phương pháp nhận mẫu dễ hơn | Dùng cùng nested subsets |
| Khác kiến trúc nhưng kết luận về initialization | Không cô lập được nguyên nhân | Controlled comparison cùng backbone |
| Scratch không đủ updates | Baseline chưa hội tụ | Báo updates và kiểm tra learning curve |
| Transfer dùng learning rate quá cao | Phá hủy pretrained features | Tune backbone/head riêng |
| Chỉ so frozen probe | Bỏ qua khả năng thích nghi | Thêm partial/full fine-tuning |
| BatchNorm cập nhật khi backbone frozen | Feature extractor không thực sự frozen | Giữ backbone eval mode |
| Preprocessing khác | Input distribution không tương thích | Kiểm tra transform cho từng model |
| Dùng test để chọn checkpoint | Test leakage | Chọn bằng validation |
| Không tính pretraining compute | Báo cáo cost không đầy đủ | Tách downstream và lifecycle cost |
| Chỉ báo seed tốt nhất | Che giấu variance | Báo mean/std và số seed |
| Không kiểm tra license/provenance | Rủi ro quyền sử dụng | Xác minh checkpoint trước tích hợp |
| Không kiểm tra duplicate | Điểm test tăng giả tạo | Deduplicate/group split |

## 15. Ví dụ thiết kế thí nghiệm

Giả sử nhóm có 12.000 ảnh train, 2.400 ảnh validation và 3.000 ảnh test thuộc 12 lớp. Mục tiêu là so sánh ResNet-18 khởi tạo ngẫu nhiên với ResNet-18 có ImageNet pretrained weights.

### 15.1. Các ngân sách nhãn

| Budget | Số ảnh train mục tiêu | Trung bình mỗi lớp nếu cân bằng |
|---|---:|---:|
| 1% | 120 | 10 |
| 5% | 600 | 50 |
| 10% | 1.200 | 100 |
| 25% | 3.000 | 250 |
| 50% | 6.000 | 500 |
| 100% | 12.000 | 1.000 |

Đây là quy mô minh họa để lập protocol, không phải kết quả thực nghiệm. Cần kiểm tra class counts thực tế trước khi tạo subset.

### 15.2. Các phương pháp

1. ResNet-18 scratch, full training.
2. ResNet-18 pretrained, frozen backbone + linear head.
3. ResNet-18 pretrained, partial fine-tuning.
4. ResNet-18 pretrained, full fine-tuning.

Tất cả dùng cùng split, sample IDs, task head và metric. Mỗi phương pháp lặp nhiều seeds.

### 15.3. Bảng kết quả cần điền từ thực nghiệm

| Phương pháp | 1% | 5% | 10% | 25% | 50% | 100% |
|---|---:|---:|---:|---:|---:|---:|
| Scratch full training | Đo | Đo | Đo | Đo | Đo | Đo |
| Transfer frozen | Đo | Đo | Đo | Đo | Đo | Đo |
| Transfer partial | Đo | Đo | Đo | Đo | Đo | Đo |
| Transfer full | Đo | Đo | Đo | Đo | Đo | Đo |

Mỗi ô nên chứa mean ± std hoặc mean cùng confidence interval và số seed. Không điền số liệu giả định vào báo cáo.

### 15.4. Cách diễn giải

- Nếu frozen transfer thắng ở low-label, representation pretrained có thể tuyến tính phân tách tốt hơn.
- Nếu full fine-tuning thắng frozen, khả năng thích nghi feature đóng góp đáng kể.
- Nếu scratch bắt kịp ở high-label, dữ liệu đích có thể đủ để học feature riêng.
- Nếu transfer thấp hơn scratch qua nhiều seed, cần điều tra negative transfer, domain gap và preprocessing.
- Nếu transfer nhanh hơn nhưng inference đắt hơn, cần cân nhắc latency và lifecycle cost.

## 16. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Nhận diện cách khởi tạo

Hai ResNet-18 có cùng kiến trúc và cùng head. Model A khởi tạo ngẫu nhiên; model B nạp ImageNet pretrained weights. Cả hai được train trên cùng dataset sản phẩm. Phương pháp nào là scratch và phương pháp nào là transfer?

### Bài 2 — Kiểm soát biến

Model A dùng ResNet-18 scratch trên 100% train labels. Model B dùng ViT pretrained trên 10% labels. Nếu B đạt accuracy cao hơn, có thể kết luận pretrained initialization tốt hơn không? Vì sao?

### Bài 3 — Frozen backbone

Một pretrained encoder được đóng băng, chỉ linear head được train. Protocol này đo điều gì? Nêu một hạn chế.

### Bài 4 — Learning rate

Vì sao trong một recipe transfer, backbone có thể dùng learning rate \(10^{-5}\) còn head dùng \(10^{-3}\)? Đây có phải quy tắc bắt buộc không?

### Bài 5 — Negative transfer

Một checkpoint pretrained trên ảnh vệ tinh cho kết quả thấp hơn ResNet scratch khi phân loại ảnh sản phẩm. Nêu ba nguyên nhân có thể và hai thí nghiệm để kiểm tra.

### Bài 6 — Label efficiency

Transfer đạt Macro F1 0,78 ở 10% labels; scratch đạt 0,70. Ở 100% labels, transfer đạt 0,88 và scratch đạt 0,87. Kết luận hợp lý là gì?

### Bài 7 — Compute accounting

Một checkpoint công khai đã được pretrain trước khi dự án bắt đầu. Khi báo thời gian huấn luyện downstream, có cần cộng toàn bộ compute pretraining không? Nên báo các con số theo cách nào?

### Bài 8 — BatchNorm

Bạn đặt requires_grad=False cho backbone ResNet nhưng gọi model.train() mỗi epoch. Vì sao running statistics của BatchNorm vẫn có thể thay đổi? Cách giữ frozen behavior là gì?

### Bài 9 — Paired seeds

Scratch và transfer dùng các label subsets khác nhau ở mỗi seed. Vì sao paired comparison bị yếu đi? Cần tổ chức seed/subset ra sao?

### Lời giải tự đối chiếu

**Bài 1.** A là training from scratch; B là transfer learning. Cùng kiến trúc giúp kiểm soát một biến quan trọng là backbone structure.

**Bài 2.** Không. Cả kiến trúc và label budget đều khác, nên không thể cô lập ảnh hưởng của pretrained initialization. Cần cùng kiến trúc, split và label budgets trong controlled comparison.

**Bài 3.** Frozen linear probe đo khả năng tuyến tính phân tách của pretrained representation. Hạn chế là encoder không thể thích nghi với domain/task đích.

**Bài 4.** Backbone đã pretrained nên cập nhật nhẹ để hạn chế phá hủy feature; head mới cần học decision boundary nên có thể dùng learning rate lớn hơn. Đây là recipe khởi đầu, phải tune bằng validation.

**Bài 5.** Có thể do domain gap, objective không phù hợp, preprocessing mismatch hoặc checkpoint có bias. Thử checkpoint gần domain hơn; kiểm tra preprocessing; mở nhiều layer và so sánh qua nhiều seed.

**Bài 6.** Transfer có lợi thế trong low-label regime; khi có đủ nhãn, hai phương pháp gần tương đương trong thí nghiệm này. Cần nhiều seed và confidence interval trước khi kết luận chênh lệch nhỏ ở 100% có ý nghĩa.

**Bài 7.** Nếu báo downstream adaptation cost, không cộng pretraining đã có sẵn nhưng phải nêu rõ đó là chi phí chìm. Nếu báo lifecycle cost, cần tính hoặc ước lượng compute pretraining cùng lưu trữ, fine-tuning và inference. Nêu rõ ranh giới kế toán.

**Bài 8.** requires_grad=False chỉ chặn gradient, không tự chuyển BatchNorm sang eval mode. Sau model.train(), running mean/variance vẫn cập nhật. Gọi backbone.eval() trong mỗi epoch khi đang train head-only.

**Bài 9.** Mẫu khác nhau làm chênh lệch score lẫn độ khó subset; paired difference không còn kiểm soát tốt yếu tố này. Tạo cùng nested subset IDs cho hai phương pháp ở mỗi subset seed, rồi lặp training seeds độc lập.

## 17. Checklist so sánh scratch và transfer

- [ ] Downstream task, input/output schema và metric được xác định trước.
- [ ] Train/validation/test splits giống nhau giữa các phương pháp.
- [ ] Duplicate/group/time leakage được kiểm soát.
- [ ] Controlled comparison dùng cùng backbone khi có thể.
- [ ] Scratch và transfer dùng cùng task head structure.
- [ ] Transfer checkpoint, revision, provenance và license đã xác minh.
- [ ] Preprocessing khớp với từng checkpoint.
- [ ] Label subsets lồng nhau và cùng sample IDs giữa phương pháp.
- [ ] Có scratch full-training baseline.
- [ ] Có frozen, partial và full fine-tuning nếu phù hợp.
- [ ] BatchNorm/dropout behavior khi freeze được kiểm soát.
- [ ] Learning-rate và tuning budget được định nghĩa công bằng.
- [ ] Epochs, optimizer updates và số mẫu xử lý được báo cáo.
- [ ] Validation được dùng để chọn hyperparameters/checkpoints.
- [ ] Test chỉ dùng cho báo cáo cuối.
- [ ] Có nhiều seeds và mean/std hoặc confidence intervals.
- [ ] Label-efficiency curves được báo theo nhiều budgets.
- [ ] Negative transfer và domain gap được phân tích.
- [ ] Downstream compute được tách khỏi lifecycle compute.
- [ ] Latency, memory và throughput được đo trên hardware đích.
- [ ] Kết luận không quy chênh lệch cho initialization nếu kiến trúc/data budget còn khác.

**Ghi nhớ:** Training from scratch học cả backbone từ khởi tạo ngẫu nhiên; transfer learning bắt đầu từ pretrained weights rồi thay head và thích nghi. Để so sánh trên cùng tác vụ, giữ cố định downstream split, label budget, metric và tuning protocol; dùng cùng backbone khi muốn cô lập ảnh hưởng của initialization. Đánh giá frozen, partial và full fine-tuning cùng learning curves theo nhãn. Phân tích domain gap, negative transfer, BatchNorm và preprocessing. Báo cả downstream compute lẫn lifecycle cost, cùng độ bất định giữa seeds. Kết luận phải cho biết **transfer giúp ở ngân sách nhãn nào, cần mức thích nghi nào và đổi lại chi phí gì**.
