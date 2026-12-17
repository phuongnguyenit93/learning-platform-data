# So sánh trích đặc trưng cố định với fine-tuning toàn mạng

> **Chương:** Học chuyển giao  
> **Mô-đun:** AI_DEEP_LEARNING

Học chuyển giao (transfer learning) tận dụng biểu diễn đã được học từ một nguồn dữ liệu hoặc tác vụ trước đó để giải quyết một tác vụ mới. Thay vì khởi tạo toàn bộ mạng từ đầu, ta bắt đầu bằng một encoder đã pretrain, sau đó thích nghi với dữ liệu đích.

Có hai chiến lược phổ biến. Với **trích đặc trưng cố định (fixed feature extraction)**, ta đóng băng encoder đã pretrain, trích embedding và chỉ huấn luyện một head mới cho tác vụ đích. Với **fine-tuning toàn mạng (full-network fine-tuning)**, ta tiếp tục cập nhật cả encoder lẫn head bằng dữ liệu đích. Chiến lược thứ nhất tiết kiệm compute và thường ổn định khi dữ liệu đích ít; chiến lược thứ hai có khả năng thích nghi sâu hơn khi miền dữ liệu đích khác nguồn pretraining, nhưng dễ overfit và tốn tài nguyên hơn.

Không có lựa chọn luôn tốt hơn. Quyết định phụ thuộc vào độ tương đồng giữa miền nguồn và miền đích, lượng dữ liệu có nhãn, ngân sách huấn luyện, yêu cầu triển khai và mức độ biểu diễn hiện có phù hợp với tác vụ mới. Bài học này xây dựng cách so sánh công bằng hai chiến lược, triển khai cả hai bằng PyTorch và phân tích khi nào nên giữ encoder cố định hoặc cập nhật toàn mạng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích transfer learning và vai trò của pretrained encoder.
2. Phân biệt fixed feature extraction với full-network fine-tuning.
3. Mô tả cách đóng băng tham số, trích embedding và huấn luyện task head.
4. Thiết kế fine-tuning với learning rate riêng cho backbone và head.
5. Xử lý Batch Normalization, Dropout và running statistics khi đóng băng encoder.
6. Chọn chiến lược dựa trên kích thước dữ liệu, domain gap và chi phí.
7. Triển khai hai quy trình bằng PyTorch.
8. Kiểm soát leakage, preprocessing, checkpoint và validation.
9. So sánh chất lượng, độ ổn định, compute và latency.
10. Giải thích khi nào cần thử partial fine-tuning hoặc gradual unfreezing.

## 1. Transfer learning và pretrained encoder

### 1.1. Từ miền nguồn sang miền đích

Giả sử ta có:
- **Source domain:** dữ liệu dùng để pretrain encoder, có thể là tập ảnh lớn, kho văn bản, tập âm thanh hoặc dữ liệu đa phương thức.
- **Target domain:** dữ liệu của tác vụ mới, thường nhỏ hơn và có nhãn riêng.
- **Pretrained encoder:** mạng đã học biểu diễn từ source data.
- **Task head:** lớp hoặc mạng nhỏ ánh xạ embedding sang output cần dự đoán.

Ký hiệu encoder:

$$
z=f_{\theta}(x),
$$

trong đó $\theta$ là tham số đã học từ pretraining. Head của tác vụ đích:

$$
\hat y=g_{\phi}(z),
$$

với $\phi$ là tham số mới được huấn luyện.

Trong fixed feature extraction, $\theta$ được giữ nguyên và chỉ cập nhật $\phi$. Trong full fine-tuning, cả $\theta$ và $\phi$ đều được tối ưu trên target training data.

### 1.2. Ví dụ thực tế

Một encoder ảnh được pretrain trên tập ảnh tự nhiên có thể đã học cạnh, texture, hình dạng và cấu trúc đối tượng. Ta muốn phân loại ảnh sản phẩm của một cửa hàng:
- Fixed feature extraction: giữ encoder, lấy vector biểu diễn mỗi ảnh, huấn luyện classifier phân biệt các nhóm sản phẩm.
- Full fine-tuning: cho phép các tầng của encoder điều chỉnh để nhận ra texture, góc chụp, nền và đặc điểm riêng của ảnh sản phẩm.

Tương tự:
- Audio encoder pretrain trên speech có thể chuyển sang speaker classification hoặc audio event recognition.
- Language encoder pretrain trên văn bản tổng quát có thể chuyển sang phân loại ý kiến hoặc trích xuất thông tin.
- Time-series encoder pretrain trên nhiều cảm biến có thể chuyển sang dự báo hoặc phát hiện bất thường.
- Graph encoder pretrain trên một tập graph có thể chuyển sang node/graph classification ở miền khác nếu cấu trúc và feature schema tương thích.

### 1.3. Khi nào transfer có cơ sở?

Transfer learning hữu ích khi source pretraining đã học đặc trưng có liên quan đến target task. Nhưng “đã pretrain” không đảm bảo encoder phù hợp:
- Input modality và cách biểu diễn phải tương thích.
- Feature schema, tokenizer, sampling rate hoặc graph schema cần đúng.
- Source và target có thể khác phân phối.
- Pretraining có thể chứa bias hoặc shortcut không hữu ích cho target.
- Một số thông tin cần cho target có thể chưa được encoder giữ lại.

Nếu encoder không giữ được tín hiệu thiết yếu, một head tuyến tính không thể tự tạo lại thông tin đã bị mất. Fine-tuning có thể điều chỉnh biểu diễn, nhưng cũng không bảo đảm khắc phục được dữ liệu thiếu hoặc kiến trúc không phù hợp.

## 2. Fixed feature extraction

### 2.1. Cơ chế

Đóng băng encoder bằng cách không tính gradient cho các tham số của nó:

$$
\theta=\theta_{\mathrm{pretrained}},
\qquad
\frac{\partial\mathcal L}{\partial\theta}=0.
$$

Embedding được trích từ encoder:

$$
z_i=f_{\theta_{\mathrm{pretrained}}}(x_i).
$$

Sau đó chỉ huấn luyện head:

$$
\phi^*
=
\arg\min_{\phi}
\frac{1}{N}
\sum_{i=1}^{N}
\mathcal L(g_\phi(z_i),y_i).
$$

Head có thể là:
- Linear classifier.
- Logistic Regression.
- MLP nhỏ.
- Regression head.
- Một decoder/task-specific module.

### 2.2. Vì sao gọi là fixed feature extraction?

Encoder hoạt động như một bộ trích đặc trưng cố định. Với cùng một input và preprocessing xác định, embedding được giữ ổn định trong suốt quá trình huấn luyện head.

Nếu dữ liệu không dùng augmentation ngẫu nhiên, có thể trích embedding một lần rồi lưu lại. Sau đó thử nhiều classifier hoặc hyperparameter trên feature matrix mà không cần chạy encoder lại.

Lợi ích:
- Ít tham số cần cập nhật.
- Huấn luyện head nhanh.
- Dùng ít GPU memory hơn vì không cần lưu activation để backpropagate qua encoder.
- Có thể precompute embeddings và thử nhiều head.
- Giảm nguy cơ làm hỏng biểu diễn pretrain khi target dataset nhỏ.

Giới hạn:
- Không thích nghi được các tầng biểu diễn với domain gap.
- Nếu feature chưa phân tách target classes, head đơn giản có thể underfit.
- Embedding cố định có thể giữ bias hoặc nuisance features từ source domain.
- Precompute feature không phù hợp nếu mỗi epoch cần augmentation ngẫu nhiên mới, trừ khi chấp nhận lưu nhiều view.

### 2.3. Đóng băng tham số chưa đủ

Trong PyTorch, có hai cơ chế khác nhau:

- Đặt requires_grad=False: ngăn gradient cập nhật tham số.
- Đặt module.eval(): thay đổi hành vi của các lớp phụ thuộc chế độ train/eval như Dropout và BatchNorm.

Nếu encoder chứa BatchNorm, chỉ đặt requires_grad=False nhưng vẫn gọi encoder.train() có thể khiến running mean và running variance tiếp tục thay đổi. Khi muốn fixed feature extractor đúng nghĩa, thường đặt encoder ở eval mode trong suốt quá trình huấn luyện head.

Dropout trong encoder cũng được tắt ở eval mode, giúp embedding ổn định. Nếu có lý do đặc biệt để giữ Dropout hoạt động, cần mô tả đó là một biến thể và đánh giá riêng.

## 3. Full-network fine-tuning

### 3.1. Cơ chế

Trong full fine-tuning, encoder vẫn khởi tạo từ pretrained weights nhưng tham số được phép cập nhật:

$$
(\theta^*,\phi^*)
=
\arg\min_{\theta,\phi}
\frac{1}{N}
\sum_{i=1}^{N}
\mathcal L
\left(
g_\phi(f_\theta(x_i)),y_i
\right).
$$

Gradient từ task loss truyền qua head và encoder. Mô hình có thể điều chỉnh:
- Feature detectors ở tầng sớm.
- Semantic representations ở tầng sâu.
- Attention weights hoặc token representations.
- Cách tổng hợp frame, channel, node hoặc graph.
- Các đặc trưng đặc thù target domain.

### 3.2. Lợi ích

- Thích nghi biểu diễn với target distribution.
- Học được đặc trưng domain-specific mà fixed embeddings chưa tách tốt.
- Có thể cải thiện khi target task khác source task nhưng vẫn chia sẻ cấu trúc hữu ích.
- Head và backbone cùng điều chỉnh để tối ưu target objective.

### 3.3. Rủi ro

- Nhiều tham số được cập nhật, tăng compute và memory.
- Dễ overfit nếu target dataset nhỏ.
- Learning rate quá lớn có thể phá hủy biểu diễn pretrain.
- Có thể xảy ra catastrophic forgetting: mô hình mất một phần khả năng đã học ở source.
- Batch nhỏ có thể làm BatchNorm statistics không ổn định.
- Validation có thể dao động mạnh do seed hoặc lịch học.

Full fine-tuning không đồng nghĩa “đặt learning rate lớn cho mọi tầng”. Thực tế thường dùng learning rate nhỏ cho backbone và lớn hơn cho task head vì head được khởi tạo mới còn backbone đã có biểu diễn hữu ích.

### 3.4. Differential learning rates

Một optimizer có thể nhận nhiều parameter groups:

$$
\eta_{\mathrm{backbone}}<
\eta_{\mathrm{head}}.
$$

Ví dụ:
- Backbone: $10^{-5}$.
- Head: $10^{-3}$.

Đây chỉ là điểm bắt đầu minh họa. Learning rate phù hợp phụ thuộc model, batch size, optimizer, dataset và số bước cập nhật. Có thể dùng layer-wise learning-rate decay để các tầng gần input cập nhật chậm hơn tầng sâu, nhưng phải chọn bằng validation.

## 4. So sánh hai chiến lược

| Tiêu chí | Fixed feature extraction | Full-network fine-tuning |
| --- | --- | --- |
| Encoder weights | Đóng băng | Cập nhật |
| Task head | Huấn luyện | Huấn luyện |
| Gradient qua encoder | Không | Có |
| Khả năng thích nghi domain | Hạn chế | Cao hơn |
| Số tham số cập nhật | Ít | Nhiều |
| GPU memory | Thường thấp hơn | Thường cao hơn |
| Thời gian huấn luyện | Thường nhanh hơn | Thường lâu hơn |
| Rủi ro overfit | Thấp hơn ở backbone | Cao hơn khi dữ liệu ít |
| Rủi ro catastrophic forgetting | Thấp với encoder đóng băng | Có |
| Precompute embeddings | Có thể | Không dùng được sau khi encoder thay đổi |
| Augmentation ngẫu nhiên | Có thể phải trích lại feature mỗi view | Có thể áp dụng online mỗi epoch |
| Khi phù hợp | Target nhỏ, source gần target, ngân sách hạn chế | Có dữ liệu/regularization đủ và domain gap đáng kể |

Bảng này mô tả xu hướng, không phải định luật. Một backbone rất lớn có thể vẫn tốn nhiều chi phí inference dù đã đóng băng; fixed extraction chủ yếu giảm chi phí huấn luyện và cho phép precompute.

### 4.1. Hai chiến lược trả lời hai câu hỏi khác nhau

Fixed extraction hỏi: “Biểu diễn hiện có đã đủ để giải quyết target task chưa?”

Full fine-tuning hỏi: “Có thể điều chỉnh biểu diễn hiện có để phù hợp hơn với target task không?”

Nếu fixed extraction đã đạt chất lượng tốt, việc cập nhật toàn mạng có thể không đáng với chi phí và rủi ro tăng thêm. Nếu fixed extraction thấp nhưng fine-tuning cải thiện ổn định, đó là dấu hiệu target task cần biểu diễn thích nghi hơn.

### 4.2. Không chỉ so sánh accuracy

Một quyết định triển khai nên cân nhắc:
- Macro-F1, balanced accuracy, AUROC hoặc metric đúng với task.
- Hiệu năng trên nhóm dữ liệu hiếm.
- Độ ổn định qua nhiều seeds.
- Training time, peak memory và số tham số cập nhật.
- Inference latency và kích thước artifact.
- Khả năng cập nhật khi target data thay đổi.
- Khả năng giải thích và debug.

## 5. Chọn chiến lược theo dữ liệu và domain gap

### 5.1. Target dataset nhỏ và gần source

Nếu target dataset nhỏ nhưng khá giống source:
- Fixed feature extraction là baseline rất đáng thử.
- Head tuyến tính hoặc MLP nhỏ có thể đủ.
- Full fine-tuning có thể overfit và phá biểu diễn đã học.
- Nếu fine-tune, dùng learning rate nhỏ, regularization và early stopping.

### 5.2. Target dataset lớn và khác source

Khi có nhiều dữ liệu đích và domain gap rõ:
- Full fine-tuning có cơ hội cải thiện biểu diễn.
- Có thể cần thay đổi normalization, head hoặc input adapter.
- Nên theo dõi hiệu năng theo nhóm/domain.
- Cân nhắc catastrophic forgetting nếu vẫn cần giữ khả năng source task.

Domain gap không chỉ là khác hình ảnh hay văn bản. Nó có thể đến từ:
- Thiết bị/cảm biến khác.
- Sampling rate hoặc độ phân giải khác.
- Ngôn ngữ hoặc thuật ngữ chuyên ngành.
- Phân bố nhãn và class priors khác.
- Graph topology hoặc node feature schema khác.

### 5.3. Target dataset nhỏ và khác source

Đây là trường hợp khó:
- Fixed features có thể không đủ phù hợp.
- Full fine-tuning có thể overfit nhanh.
- Nên thử head mạnh hơn, regularization, augmentation hợp lệ và cross-validation theo group.
- Partial fine-tuning hoặc gradual unfreezing có thể là bước trung gian.
- Nếu không có dữ liệu target đủ đa dạng, thu thập thêm dữ liệu hoặc domain-specific pretraining có thể quan trọng hơn đổi optimizer.

### 5.4. Bảng định hướng

| Kích thước target data | Domain gap | Chiến lược nên thử đầu tiên | Điều cần theo dõi |
| --- | --- | --- | --- |
| Nhỏ | Thấp | Fixed extraction | Head có underfit không |
| Lớn | Thấp | So fixed với fine-tuning | Fine-tuning có cải thiện ổn định không |
| Lớn | Cao | Full fine-tuning | Overfit, forgetting và group performance |
| Nhỏ | Cao | Fixed baseline rồi partial/full fine-tuning có kiểm soát | Validation variance, augmentation và regularization |

Đây là định hướng thí nghiệm, không phải quy tắc cứng. Domain gap có thể đo bằng metadata, embedding distributions, feature statistics hoặc hiệu năng trên validation target.

## 6. Ví dụ PyTorch: cùng encoder, hai chiến lược

Ta dùng một encoder đã pretrain và một task head phân loại. Giả sử encoder trả về vector embedding có shape [batch_size, embedding_dim]. Phần tải checkpoint và preprocessing phụ thuộc model cụ thể; điều quan trọng là hai chiến lược dùng cùng pretrained weights và cùng target split.

### 6.1. Wrapper chung

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


class TransferClassifier(nn.Module):
    def __init__(self, encoder, embedding_dim, num_classes):
        super().__init__()
        self.encoder = encoder
        self.head = nn.Linear(embedding_dim, num_classes)

    def forward(self, x):
        features = self.encoder(x)
        if features.ndim > 2:
            features = torch.flatten(features, start_dim=1)
        return self.head(features)
```

Nếu encoder trả về tuple, dictionary hoặc token sequence, cần chọn đúng output (ví dụ pooled output hoặc CLS token) trước khi đưa vào head. Không flatten tùy tiện nếu điều đó làm mất cấu trúc hoặc tạo vector quá lớn.

### 6.2. Fixed feature extraction

Đóng băng tham số encoder:

```python
def freeze_encoder(encoder):
    for parameter in encoder.parameters():
        parameter.requires_grad = False

    encoder.eval()


def set_frozen_training_mode(encoder, head):
    # Head ở train mode; encoder giữ eval để cố định Dropout/BatchNorm.
    head.train()
    encoder.eval()
```

Có thể trích embedding một lần để huấn luyện head:

```python
@torch.no_grad()
def extract_features(encoder, loader, device):
    encoder.eval()
    all_features = []
    all_labels = []

    for inputs, labels in loader:
        inputs = inputs.to(device)
        features = encoder(inputs)

        if features.ndim > 2:
            features = torch.flatten(features, start_dim=1)

        all_features.append(features.cpu())
        all_labels.append(labels.cpu())

    return torch.cat(all_features), torch.cat(all_labels)
```

Huấn luyện classifier trên feature matrix:

```python
class LinearHead(nn.Module):
    def __init__(self, embedding_dim, num_classes):
        super().__init__()
        self.linear = nn.Linear(embedding_dim, num_classes)

    def forward(self, features):
        return self.linear(features)


def train_head_one_epoch(head, features, labels, optimizer, batch_size=256):
    head.train()
    permutation = torch.randperm(len(features))
    total_loss = 0.0

    for indices in permutation.split(batch_size):
        batch_features = features[indices].to(next(head.parameters()).device)
        batch_labels = labels[indices].to(batch_features.device)

        logits = head(batch_features)
        loss = F.cross_entropy(logits, batch_labels)

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()

        total_loss += loss.item() * len(indices)

    return total_loss / len(features)
```

Khi precompute embeddings, cần giữ sample IDs cùng feature rows để bảo đảm labels và metadata không bị lệch. Nếu target training dùng random crop/noise augmentation mỗi epoch, precompute một lần sẽ cố định view; khi đó có thể trích nhiều views hoặc chạy frozen encoder online trong mỗi batch.

### 6.3. Huấn luyện head và validation

```python
def train_frozen_head(
    encoder,
    head,
    train_loader,
    val_loader,
    device,
    epochs=30,
    learning_rate=1e-3,
):
    freeze_encoder(encoder)

    optimizer = torch.optim.AdamW(
        head.parameters(),
        lr=learning_rate,
        weight_decay=1e-4,
    )

    best_state = None
    best_val_accuracy = float("-inf")

    for epoch in range(epochs):
        set_frozen_training_mode(encoder, head)

        for inputs, labels in train_loader:
            inputs = inputs.to(device)
            labels = labels.to(device)

            with torch.no_grad():
                features = encoder(inputs)
                if features.ndim > 2:
                    features = torch.flatten(features, start_dim=1)

            logits = head(features)
            loss = F.cross_entropy(logits, labels)

            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()

        val_accuracy = evaluate_classifier(
            encoder,
            head,
            val_loader,
            device,
        )

        if val_accuracy > best_val_accuracy:
            best_val_accuracy = val_accuracy
            best_state = {
                key: value.detach().cpu().clone()
                for key, value in head.state_dict().items()
            }

    if best_state is None:
        raise RuntimeError("Không tạo được checkpoint validation")

    head.load_state_dict(best_state)
    return best_val_accuracy
```

Hàm evaluate_classifier được định nghĩa ở phần tiếp theo. Trong code minh họa, encoder được gọi trong no_grad và eval mode; chỉ head nhận gradient. Nếu đã precompute features, dùng train_head_one_epoch thay cho việc chạy encoder mỗi epoch.

### 6.4. Full-network fine-tuning

Với fine-tuning toàn mạng, mở gradient cho encoder và dùng learning rate riêng:

```python
def configure_full_finetuning(model, backbone_lr=1e-5, head_lr=1e-3):
    for parameter in model.encoder.parameters():
        parameter.requires_grad = True

    optimizer = torch.optim.AdamW(
        [
            {
                "params": model.encoder.parameters(),
                "lr": backbone_lr,
            },
            {
                "params": model.head.parameters(),
                "lr": head_lr,
            },
        ],
        weight_decay=1e-4,
    )
    return optimizer
```

Training epoch:

```python
def finetune_one_epoch(
    model,
    loader,
    optimizer,
    device,
    freeze_bn_stats=False,
):
    model.train()
    if freeze_bn_stats:
        freeze_batchnorm_statistics(model.encoder)
    total_loss = 0.0
    total_samples = 0

    for inputs, labels in loader:
        inputs = inputs.to(device)
        labels = labels.to(device)

        logits = model(inputs)
        loss = F.cross_entropy(logits, labels)

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()

        total_loss += loss.item() * len(labels)
        total_samples += len(labels)

    return total_loss / max(total_samples, 1)
```

Với BatchNorm, cần quyết định có cập nhật running statistics hay không:
- Nếu target batch đủ lớn và phân phối ổn định, có thể cho BatchNorm cập nhật.
- Nếu batch nhỏ hoặc target set rất nhỏ, running statistics có thể nhiễu; cân nhắc giữ BatchNorm ở eval mode.
- Giữ BatchNorm statistics ở eval không đồng nghĩa đóng băng affine parameters; gamma/beta vẫn có thể nhận gradient nếu requires_grad=True.

Ví dụ giữ running statistics của BatchNorm nhưng vẫn fine-tune các tham số khác:

```python
def freeze_batchnorm_statistics(module):
    for layer in module.modules():
        if isinstance(
            layer,
            (nn.BatchNorm1d, nn.BatchNorm2d, nn.BatchNorm3d),
        ):
            layer.eval()
```

Trong training loop, gọi model.train() trước, sau đó gọi freeze_batchnorm_statistics(model.encoder) nếu chọn chính sách này. Không gọi model.train() lần nữa sau đó, vì thao tác đó sẽ chuyển BatchNorm trở lại train mode.

### 6.5. Hàm đánh giá dùng chung

```python
@torch.no_grad()
def evaluate_classifier(
    encoder,
    head,
    loader,
    device,
):
    encoder.eval()
    head.eval()

    correct = 0
    total = 0

    for inputs, labels in loader:
        inputs = inputs.to(device)
        labels = labels.to(device)

        features = encoder(inputs)
        if features.ndim > 2:
            features = torch.flatten(features, start_dim=1)

        logits = head(features)
        predictions = logits.argmax(dim=1)

        correct += (predictions == labels).sum().item()
        total += len(labels)

    return correct / max(total, 1)
```

Với model fine-tuned, encoder.eval() chỉ chuyển hành vi Dropout/BatchNorm sang evaluation mode; nó không tắt gradient trong training vì hàm đánh giá đã dùng no_grad. Với bài toán không phải classification, thay accuracy bằng metric đúng với task.

Có thể ghép các hàm trên thành vòng fine-tuning có chọn checkpoint bằng validation:

```python
def fit_full_finetuning(
    model,
    train_loader,
    val_loader,
    device,
    epochs=20,
    backbone_lr=1e-5,
    head_lr=1e-3,
    freeze_bn_stats=False,
):
    optimizer = configure_full_finetuning(
        model,
        backbone_lr=backbone_lr,
        head_lr=head_lr,
    )
    best_state = None
    best_val_accuracy = float("-inf")

    for epoch in range(epochs):
        finetune_one_epoch(
            model,
            train_loader,
            optimizer,
            device,
            freeze_bn_stats=freeze_bn_stats,
        )
        val_accuracy = evaluate_classifier(
            model.encoder,
            model.head,
            val_loader,
            device,
        )

        if val_accuracy > best_val_accuracy:
            best_val_accuracy = val_accuracy
            best_state = {
                key: value.detach().cpu().clone()
                for key, value in model.state_dict().items()
            }

    if best_state is None:
        raise RuntimeError("Không tạo được checkpoint validation")

    model.load_state_dict(best_state)
    return best_val_accuracy
```

## 7. Một protocol so sánh công bằng

### 7.1. Dùng cùng điểm xuất phát

Cả hai nhánh cần:
- Cùng pretrained checkpoint.
- Cùng cách chọn output embedding.
- Cùng target train/validation/test split.
- Cùng preprocessing theo yêu cầu của pretrained model.
- Cùng class mapping và label filtering.
- Cùng metric và quy tắc chọn checkpoint.

Không khởi tạo fixed extractor từ checkpoint tốt hơn rồi fine-tune từ checkpoint khác.

### 7.2. Split trước augmentation

Nếu một thực thể có nhiều bản ghi:
- Ảnh nhiều crop hoặc nhiều frame từ cùng video.
- Audio nhiều segment từ cùng recording/speaker session.
- Văn bản nhiều chunk từ cùng document.
- Time-series nhiều cửa sổ chồng lấn từ cùng thiết bị.
- Graph nhiều subgraph từ cùng graph nguồn.

Hãy split theo source entity trước khi tạo augmentation/crop/window. Nếu target deployment là dự đoán cho thực thể mới, không để cùng entity xuất hiện ở cả train và test.

### 7.3. Preprocessing và pretrained weights

Mỗi pretrained encoder có preprocessing riêng:
- Image resize/crop, channel order, mean/std.
- Audio sampling rate, normalization, spectrogram configuration.
- Text tokenizer, vocabulary, special tokens, truncation length.
- Time-series windowing, units, missing-value policy.
- Graph node/edge schema, feature normalization, direction/type.

Dùng sai preprocessing có thể làm fixed feature extraction trông kém dù checkpoint tốt. Fine-tuning cũng không nhất thiết tự sửa được input pipeline sai.

### 7.4. Validation và test

Quy trình:
1. Fit head hoặc fine-tune trên train.
2. Dùng validation để chọn hyperparameters, learning rates, epoch và checkpoint.
3. Khóa cấu hình.
4. Đánh giá test một lần.
5. Báo mean/std qua nhiều seeds hoặc splits khi phù hợp.

Không chọn seed tốt nhất bằng test score. Nếu dùng early stopping, cả hai nhánh phải có quy tắc validation tương đương.

### 7.5. Ngân sách tuning

Full fine-tuning có nhiều lựa chọn hơn: backbone LR, head LR, weight decay, scheduler, augmentation, layer freezing. Fixed extraction có ít lựa chọn hơn. Để so sánh công bằng:
- Cho cả hai một ngân sách validation search hợp lý.
- Báo số trial và compute.
- Không cố tình để một nhánh chỉ dùng default còn nhánh kia được tune kỹ.
- Báo cả chất lượng cuối và chi phí để đạt chất lượng đó.

Công bằng không có nghĩa buộc hai phương pháp có cùng số tham số cập nhật hoặc cùng thời gian train; đó chính là khác biệt cần đo.

## 8. Các yếu tố ảnh hưởng đến quyết định

### 8.1. Kích thước target dataset

Khi target data ít:
- Frozen encoder giúp giảm số tham số cần học.
- Linear head có ít bậc tự do.
- Fine-tuning có thể nhanh chóng ghi nhớ train data.
- Cần group cross-validation hoặc repeated splits để đánh giá độ ổn định.

Khi target data nhiều:
- Có đủ tín hiệu để điều chỉnh backbone.
- Fine-tuning có cơ hội học domain-specific features.
- Cần theo dõi compute, drift và forgetting.

Không có ngưỡng số mẫu chung cho mọi mô hình. Một dataset 10.000 ảnh đa dạng có thể hữu ích hơn 100.000 ảnh gần trùng.

### 8.2. Domain gap

Có thể đánh giá domain gap bằng:
- Metadata về thiết bị, nguồn, ngôn ngữ hoặc môi trường.
- Thống kê feature/input distribution.
- Chất lượng linear probe trên target validation.
- Retrieval hoặc nearest-neighbor inspection trong embedding space.
- Hiệu năng theo từng domain/site.

Nếu source và target khác mạnh, frozen features có thể không đủ. Nhưng fine-tuning chỉ có ích nếu target data đại diện và có chất lượng; dữ liệu ít hoặc noisy có thể làm vấn đề nặng hơn.

### 8.3. Catastrophic forgetting

Fine-tuning trên target task có thể làm mô hình mất khả năng biểu diễn một số đặc trưng của source task. Điều này đặc biệt quan trọng nếu:
- Một model phục vụ nhiều task.
- Cần giữ hiệu năng trên source distribution.
- Target dataset mất cân bằng hoặc chỉ bao phủ một phần domain.

Có thể đánh giá bằng cách giữ một source validation set hợp lệ và đo lại sau fine-tuning. Nếu cần giữ nhiều năng lực, cân nhắc regularization, rehearsal data được phép, multi-task learning hoặc parameter-efficient adaptation. Không chỉ nhìn target accuracy.

### 8.4. BatchNorm và batch size

BatchNorm lưu running statistics trong quá trình train. Với batch nhỏ:
- Statistics có thể dao động.
- Một vài batch không đại diện target distribution.
- Fine-tuning có thể làm inference behavior khác đáng kể.

Các lựa chọn:
- Giữ toàn bộ BatchNorm ở eval mode.
- Cập nhật running stats nếu batch đủ lớn.
- Chỉ fine-tune affine parameters.
- Dùng normalization khác nếu kiến trúc cho phép.

Ghi rõ chính sách; chỉ nói “đóng băng backbone” mà không đề cập BN có thể chưa đủ để tái lập.

### 8.5. Learning rate và số epoch

Backbone đã pretrain nên thường cần learning rate thấp hơn head mới. Nếu LR quá cao:
- Loss có thể tăng hoặc dao động.
- Feature quality suy giảm.
- Catastrophic forgetting tăng.
- Validation tốt ở đầu rồi giảm nhanh.

Dùng scheduler và early stopping dựa trên validation. Theo dõi train/validation curves, không chọn epoch chỉ theo train loss.

## 9. Partial fine-tuning như bước trung gian

Dù bài học so sánh hai chiến lược chính, thực tế có các lựa chọn nằm giữa:
- **Last-block fine-tuning:** chỉ mở một vài tầng cuối.
- **Gradual unfreezing:** mở dần các tầng trong quá trình huấn luyện.
- **Layer-wise learning-rate decay:** tầng gần input có LR nhỏ hơn.
- **Adapters/LoRA:** thêm tham số nhỏ để thích nghi mà giữ phần lớn backbone.
- **Bias/normalization tuning:** chỉ cập nhật một tập con tham số.

Các cách này có thể giảm chi phí và rủi ro so với full fine-tuning, đồng thời thích nghi tốt hơn fixed features. Chúng cần được báo thành các cấu hình riêng, không gộp chung với fixed extraction hoặc full fine-tuning.

## 10. Transfer learning trên nhiều modality

| Modality | Fixed feature extraction | Full fine-tuning | Kiểm tra đặc thù |
| --- | --- | --- | --- |
| Ảnh | CNN/ViT tạo vector ảnh; train classifier | Cập nhật backbone ảnh theo target | Resolution, crop, color normalization |
| Âm thanh | Audio encoder tạo embedding utterance/event | Cập nhật encoder theo sampling rate/domain | Sample rate, channel, noise, segmentation |
| Văn bản | Transformer tạo pooled/CLS embedding; train head | Cập nhật encoder và task head | Tokenizer, truncation, language/domain gap |
| Chuỗi thời gian | Encoder tạo vector cửa sổ/cảm biến | Cập nhật temporal encoder | Window length, sampling interval, leakage thời gian |
| Đồ thị | Graph encoder tạo node/graph embeddings | Cập nhật GNN theo graph/task đích | Feature schema, topology, transductive/inductive split |

Với graph, “đóng băng encoder” không có nghĩa graph input cố định nếu topology thay đổi; cần phân biệt tham số encoder với dữ liệu adjacency/neighborhood. Với chuỗi thời gian, không được trộn cửa sổ tương lai vào pretraining hoặc target evaluation nếu deployment là dự báo quá khứ sang tương lai.

## 11. Phân tích kết quả và chọn phương pháp

Giả sử một thí nghiệm cho kết quả minh họa:

| Phương pháp | Macro-F1 | Std qua 5 seeds | Train time | Peak GPU memory |
| --- | ---: | ---: | ---: | ---: |
| Fixed feature extraction | 0.82 | 0.01 | 4 phút | 2 GB |
| Full fine-tuning | 0.86 | 0.03 | 28 phút | 8 GB |

Có thể diễn giải:
- Fine-tuning có macro-F1 cao hơn 0.04.
- Độ biến thiên giữa seeds cũng lớn hơn.
- Chi phí train và memory tăng đáng kể.
- Cần kiểm tra chênh lệch theo nhóm, overfit và source retention.
- Nếu SLA hoặc compute budget chặt, fixed extraction có thể vẫn phù hợp.

Đây là số liệu giả định để minh họa cách đọc bảng, không phải benchmark thực tế.

### 11.1. Một số mẫu kết quả thường gặp

| Kết quả | Diễn giải có thể | Bước tiếp theo |
| --- | --- | --- |
| Fixed và fine-tuning gần bằng nhau | Pretrained representation đã đủ | Ưu tiên phương pháp đơn giản nếu chi phí thấp hơn |
| Fine-tuning tốt hơn rõ rệt | Target cần biểu diễn thích nghi | Kiểm tra nhiều seeds và group performance |
| Fine-tuning train tốt, validation kém | Overfitting hoặc LR quá cao | Giảm LR, regularize, early stop, thử partial tuning |
| Fixed tốt hơn fine-tuning | Dữ liệu ít/noisy hoặc update phá representation | Giảm backbone LR, freeze BN, thử mở tầng cuối |
| Cả hai đều kém | Pretrained encoder hoặc input pipeline không phù hợp | Kiểm tra preprocessing, label quality và domain gap |
| Fine-tuning target tốt nhưng source giảm | Catastrophic forgetting | Đo source retention và cân nhắc multi-task/regularization |

## 12. Checklist thực nghiệm

### Chuẩn bị
- [ ] Chọn pretrained checkpoint và ghi nguồn/phiên bản.
- [ ] Xác định input preprocessing đúng với checkpoint.
- [ ] Thay task head phù hợp số lớp/output.
- [ ] Split theo source entity trước augmentation.
- [ ] Kiểm tra source/target overlap và pretrained data leakage.

### Fixed feature extraction
- [ ] Đặt requires_grad=False cho encoder.
- [ ] Đặt encoder.eval() nếu muốn cố định Dropout/BatchNorm.
- [ ] Trích embedding với no_grad.
- [ ] Giữ sample IDs khớp features và labels.
- [ ] Chỉ train task head.
- [ ] Nếu precompute, ghi rõ augmentation policy.

### Full fine-tuning
- [ ] Mở gradient cho backbone và head.
- [ ] Dùng learning rate phù hợp, thường nhỏ hơn cho backbone.
- [ ] Xác định chính sách BatchNorm.
- [ ] Dùng validation/early stopping.
- [ ] Theo dõi overfit và catastrophic forgetting.
- [ ] Lưu best checkpoint theo validation.

### So sánh
- [ ] Cùng checkpoint khởi tạo, split, preprocessing và metric.
- [ ] Cùng quy tắc model selection.
- [ ] Tuning budget được báo rõ.
- [ ] Nhiều seeds hoặc splits khi phù hợp.
- [ ] Báo quality, compute, memory và inference latency.
- [ ] Đánh giá theo group/domain, không chỉ metric trung bình.

## 13. Bài tập tự kiểm tra

### Bài 1 — Chọn chiến lược

Bạn có 800 ảnh sản phẩm có nhãn, pretrained encoder ảnh được học trên tập ảnh tự nhiên tổng quát. Nên bắt đầu bằng fixed extraction hay full fine-tuning? Nêu giả định và cách kiểm tra lựa chọn.

### Bài 2 — Phân biệt gradient và eval mode

Một encoder có BatchNorm. Bạn đặt requires_grad=False cho mọi tham số nhưng vẫn gọi encoder.train() mỗi epoch. Điều gì vẫn có thể thay đổi? Cần làm gì để fixed features ổn định?

### Bài 3 — Differential learning rates

Vì sao thường đặt backbone LR nhỏ hơn head LR trong full fine-tuning? Điều gì có thể xảy ra nếu dùng cùng một LR quá lớn cho cả hai?

### Bài 4 — Đọc dấu hiệu overfitting

Train accuracy tăng liên tục, validation macro-F1 tăng trong 3 epoch đầu rồi giảm. Hãy nêu ba biện pháp cho full fine-tuning và cách dùng validation để chọn checkpoint.

### Bài 5 — Domain gap

Một audio encoder pretrain trên speech sạch được chuyển sang audio ngoài trời có tiếng ồn lớn. Vì sao fixed extraction có thể kém? Đề xuất một protocol so sánh có kiểm soát.

### Bài 6 — Catastrophic forgetting

Sau fine-tuning cho target task, target accuracy tăng nhưng source validation accuracy giảm mạnh. Điều này gợi ý gì? Nêu hai hướng xử lý nếu cần duy trì cả hai năng lực.

### Bài 7 — Precompute embeddings

Khi nào có thể trích embeddings một lần rồi huấn luyện nhiều head? Khi nào cách này không còn tương đương với pipeline huấn luyện có augmentation ngẫu nhiên mỗi epoch?

### Bài 8 — So sánh công bằng

Một nhóm dùng fixed extraction với pretrained checkpoint A và full fine-tuning với checkpoint B, đồng thời test trên hai split khác nhau. Vì sao không thể kết luận chiến lược nào tốt hơn? Hãy liệt kê các yếu tố cần kiểm soát.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Bắt đầu bằng fixed extraction vì dữ liệu có nhãn khá ít và encoder tổng quát có thể đã chứa đặc trưng hữu ích. Sau đó thử fine-tuning có kiểm soát với LR backbone nhỏ, validation split theo nguồn sản phẩm/phiên chụp và nhiều seeds. Nếu domain gap lớn, fine-tuning có thể cải thiện.

**Bài 2:** BatchNorm running mean/variance vẫn có thể cập nhật dù tham số không nhận gradient; Dropout vẫn hoạt động trong train mode. Đặt encoder.eval() trong lúc huấn luyện head và dùng no_grad khi forward encoder.

**Bài 3:** Head mới khởi tạo ngẫu nhiên cần học nhanh; backbone đã có representation nên cần cập nhật nhẹ để tránh phá weights. LR quá lớn có thể làm loss dao động, validation giảm và catastrophic forgetting.

**Bài 4:** Giảm backbone LR, tăng weight decay hoặc augmentation hợp lệ, dùng early stopping và thử freeze một số tầng. Chọn checkpoint có validation macro-F1 tốt nhất; chỉ đánh giá test sau khi khóa cấu hình.

**Bài 5:** Encoder có thể đã học đặc trưng phụ thuộc môi trường sạch và chưa đủ bất biến với noise/reverberation ngoài trời. So fixed extraction với fine-tuning trên cùng split theo recording/speaker, cùng preprocessing, noise augmentation hợp lệ và nhiều seeds; đánh giá thêm theo mức SNR.

**Bài 6:** Đây là dấu hiệu có thể xảy ra catastrophic forgetting hoặc source-target trade-off. Có thể dùng regularization để giữ weights gần pretrained, rehearsal/source examples được phép, multi-task objective hoặc adapter/partial fine-tuning.

**Bài 7:** Có thể precompute khi encoder cố định, preprocessing xác định và không cần augmentation ngẫu nhiên mới mỗi epoch. Nếu augmentation thay đổi input, mỗi view tạo embedding khác; cần trích lại online hoặc lưu nhiều views đại diện.

**Bài 8:** Checkpoint, split và điều kiện dữ liệu đều là biến gây nhiễu nên không thể quy chênh lệch cho chiến lược. Cần cùng pretrained checkpoint, target train/validation/test IDs, preprocessing, label mapping, metric, model-selection rule, tuning budget và seeds tương ứng.

</details>

## 14. Tài liệu tham khảo

- [How transferable are features in deep neural networks?](https://arxiv.org/abs/1411.1792): phân tích tính chuyển giao của đặc trưng qua các tầng mạng.
- [A Survey on Transfer Learning](https://ieeexplore.ieee.org/document/5288526): nền tảng về domain, task và các thiết lập transfer learning.
- [Decoupled Weight Decay Regularization](https://arxiv.org/abs/1711.05101): AdamW và weight decay tách rời.
- [Revisiting Batch Normalization for Practical Domain Adaptation](https://arxiv.org/abs/1603.04779): vai trò BatchNorm trong thích nghi miền.
- [BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding](https://arxiv.org/abs/1810.04805): ví dụ pretraining rồi fine-tuning cho tác vụ ngôn ngữ.
- [PyTorch — Autograd mechanics](https://pytorch.org/docs/stable/notes/autograd.html): gradient, requires_grad và no_grad.

Các kết quả transfer phụ thuộc mạnh vào checkpoint, preprocessing, split và target domain. Luôn ghi rõ các yếu tố này để người khác có thể tái lập phép so sánh.

## Tổng kết

Fixed feature extraction đóng băng pretrained encoder và chỉ học task head; full-network fine-tuning cập nhật cả encoder để thích nghi với dữ liệu đích. Fixed extraction thường tiết kiệm compute, dễ precompute và ít rủi ro overfit backbone. Fine-tuning có khả năng cải thiện khi domain gap đáng kể và target data đủ đa dạng, nhưng cần kiểm soát learning rate, BatchNorm, overfitting và catastrophic forgetting.

Hãy bắt đầu bằng một baseline fixed extraction, sau đó thử fine-tuning trên cùng checkpoint và cùng split. Dùng validation để chọn chiến lược, chạy nhiều seeds khi phù hợp và báo cả metric chất lượng lẫn chi phí. Chiến lược phù hợp là chiến lược đáp ứng mục tiêu target task trong giới hạn dữ liệu và vận hành thực tế.

