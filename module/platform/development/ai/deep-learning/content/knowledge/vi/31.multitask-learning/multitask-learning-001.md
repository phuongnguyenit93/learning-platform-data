# Thiết kế nhiều đầu ra dùng chung một backbone

> **Chương:** Học đa nhiệm  
> **Mô-đun:** AI_DEEP_LEARNING

Học đa nhiệm (multi-task learning, MTL) huấn luyện một mô hình giải quyết nhiều tác vụ có liên quan trong cùng một hệ thống. Một thiết kế phổ biến là **dùng chung backbone để trích xuất biểu diễn**, sau đó nối nhiều task-specific heads, mỗi head tạo đầu ra cho một tác vụ. Ví dụ, từ cùng một ảnh, mô hình có thể dự đoán loại vật thể, hộp giới hạn và độ sâu; từ cùng một chuỗi cảm biến, mô hình có thể dự báo tải và đồng thời phát hiện trạng thái bất thường.

Backbone học các đặc trưng dùng chung; mỗi head học cách chuyển đặc trưng đó thành kết quả riêng. Khi tối ưu, loss của các tác vụ cùng cập nhật backbone. Điều này có thể giúp các tác vụ hỗ trợ lẫn nhau và tận dụng dữ liệu tốt hơn, nhưng cũng có thể gây xung đột gradient, negative transfer hoặc khiến tác vụ có loss lớn chi phối quá trình học.

Bài học này trình bày kiến trúc shared-backbone/multi-head, cách định nghĩa output và loss riêng, xử lý nhãn thiếu, cân bằng loss, thiết kế batch và đánh giá từng tác vụ. Ví dụ PyTorch xây dựng một backbone MLP với một head phân loại và một head hồi quy, có thể huấn luyện ngay cả khi một số mẫu chỉ có nhãn cho một tác vụ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích shared backbone và task-specific heads trong multi-task learning.
2. Phân biệt hard parameter sharing với các cách chia sẻ tham số mềm.
3. Thiết kế nhiều output heads có shape, activation và loss phù hợp từng tác vụ.
4. Tính tổng loss đa nhiệm và giải thích vai trò của trọng số từng task.
5. Xử lý batch có nhãn thiếu hoặc mỗi tác vụ có tập dữ liệu riêng.
6. Nhận biết gradient conflict, negative transfer và task dominance.
7. Thử fixed weighting, uncertainty weighting, GradNorm và gradient projection ở mức khái niệm.
8. Triển khai mô hình multi-head, training loop và evaluation bằng PyTorch.
9. Thiết kế split, metric và ablation để đánh giá đóng góp của chia sẻ backbone.
10. Quyết định khi nào nên chia sẻ, tách nhánh hoặc dùng adapter/task-specific layers.

## 1. Kiến trúc shared backbone và nhiều output heads

### 1.1. Mô hình tổng quát

Cho đầu vào $x$, backbone dùng chung tạo biểu diễn:

$$
h=f_\theta(x),
$$

trong đó $\theta$ là tham số backbone và $h$ là shared representation. Mỗi tác vụ $k$ có một head riêng:

$$
\hat y_k=g_{\phi_k}(h),
$$

với $\phi_k$ là tham số của head thứ $k$.

```text
                       ┌── Head 1 ──> Output task 1
                       │
Input x ──> Shared ──> h ├── Head 2 ──> Output task 2
             backbone  │
                       ├── Head 3 ──> Output task 3
                       │
                       └── Head K ──> Output task K

Backbone học đặc trưng dùng chung.
Mỗi head học phép ánh xạ phù hợp với một mục tiêu riêng.
```

Ví dụ:
- Input là ảnh.
- Backbone CNN/ViT tạo feature map hoặc vector embedding.
- Head classification dự đoán class probabilities.
- Head bounding-box regression dự đoán tọa độ hộp.
- Head depth estimation dự đoán bản đồ độ sâu.

Hoặc với dữ liệu cảm biến:
- Backbone temporal encoder tạo biểu diễn cửa sổ.
- Head A dự báo giá trị tải trong tương lai.
- Head B phân loại trạng thái thiết bị.
- Head C ước lượng xác suất sự cố.

### 1.2. Hard parameter sharing

Trong hard parameter sharing, các tác vụ dùng chung phần lớn hoặc toàn bộ backbone, sau đó tách thành các head riêng. Loss của từng tác vụ truyền gradient qua head tương ứng và cùng cập nhật backbone.

Ưu điểm:
- Giảm số tham số so với huấn luyện một mô hình độc lập cho từng tác vụ.
- Có thể học đặc trưng tổng quát hữu ích cho nhiều mục tiêu.
- Tác vụ có nhiều dữ liệu có thể giúp backbone học biểu diễn tốt hơn cho tác vụ ít dữ liệu.
- Một số tầng chung giúp regularize, giảm xu hướng mỗi task overfit riêng.

Nhược điểm:
- Các tác vụ phải dùng được một phần biểu diễn chung.
- Gradient có thể xung đột.
- Tác vụ dễ học hoặc có loss/gradient lớn có thể chi phối backbone.
- Lỗi hoặc thay đổi ở backbone ảnh hưởng tất cả heads.
- Khó tối ưu nếu các tác vụ cần đặc trưng rất khác nhau.

### 1.3. Backbone và head có thể khác loại

Không bắt buộc mọi head đều là một Linear layer. Head nên phù hợp với cấu trúc output:
- Classification: Linear + logits, dùng Cross Entropy.
- Multi-label classification: logits độc lập cho từng nhãn, dùng BCEWithLogits.
- Regression: Linear output, dùng MSE, MAE hoặc Huber/Smooth L1.
- Segmentation: convolutional decoder tạo bản đồ class theo pixel.
- Sequence labeling: projection trên từng token/time step.
- Detection: nhiều nhánh cho class, box và objectness.
- Graph tasks: node-level hoặc graph-level head tùy mục tiêu.

Backbone có thể là CNN, Transformer, RNN, temporal convolution, GNN hoặc encoder đa phương thức. Head nhận đúng representation cần thiết; nếu backbone tạo feature map nhưng head cần vector, phải dùng pooling phù hợp thay vì flatten tùy tiện.

### 1.4. Shared representation không có nghĩa mọi task dùng cùng output

Các head nhận cùng hoặc một phần biểu diễn backbone, nhưng output space và loss có thể khác nhau. Không nên ép mọi task về cùng số chiều hoặc cùng activation:
- Classification thường trả logits chưa qua softmax khi dùng Cross Entropy.
- Regression thường trả giá trị thực không qua softmax.
- Multi-label classification dùng sigmoid theo từng class khi suy luận.
- Segmentation tạo logits cho từng pixel.

Khi train, CrossEntropyLoss nhận logits; không áp dụng softmax trước loss. Với BCEWithLogitsLoss, không áp dụng sigmoid trước loss vì hàm đã kết hợp sigmoid và binary cross entropy ổn định về số.

## 2. Thiết kế các tác vụ có thể chia sẻ backbone

### 2.1. Task relatedness

MTL có lợi khi các tác vụ chia sẻ thông tin hữu ích. Có thể có ba dạng quan hệ:

- **Tương hỗ trợ:** đặc trưng cho task A cũng giúp task B. Ví dụ object classification và localization cùng cần nhận diện cấu trúc đối tượng.
- **Bổ sung:** mỗi task học một khía cạnh khác nhau của cùng dữ liệu. Ví dụ dự báo nhu cầu và phân loại chế độ vận hành.
- **Xung đột:** một task ưu tiên đặc trưng làm giảm chất lượng task khác. Ví dụ một task cần bất biến với màu, task khác lại dựa vào màu để phân loại.

Không nên chỉ dựa vào tên tác vụ để kết luận chúng liên quan. Cần đo trên validation và kiểm tra gradient/ablation.

### 2.2. Cùng đầu vào hay nhiều nguồn đầu vào?

Hai trường hợp thường gặp:

**Một đầu vào, nhiều nhãn:** mỗi sample có thể có nhiều target, ví dụ ảnh có class và bounding box. Đây là trường hợp thuận lợi cho shared backbone.

**Nhiều dataset hoặc nguồn đầu vào:** task A và task B có thể dùng input khác nhau hoặc có nhãn trên các tập con khác nhau. Khi đó cần:
- Input adapters nếu modality khác.
- Batch/task sampler để chọn nguồn dữ liệu.
- Backbone chung ở phần representation thực sự tương thích.
- Mask loss để chỉ tính task có nhãn trong batch.
- Split theo entity/source để tránh dữ liệu trùng giữa train và test.

Nếu input schemas khác hẳn, một backbone duy nhất có thể không phù hợp; có thể dùng modality-specific stems rồi hợp nhất ở tầng sâu.

### 2.3. Độ phủ nhãn

Không phải sample nào cũng có nhãn cho mọi task. Ví dụ:
- Ảnh có class label nhưng thiếu bounding box.
- Một số phiên cảm biến có nhãn trạng thái nhưng không có target dự báo.
- Văn bản có sentiment label nhưng không có entity annotation.

Không nên gán nhãn giả hoặc thay missing label bằng 0 nếu 0 là giá trị hợp lệ. Hãy dùng mask để loss chỉ tính trên các mẫu có target hợp lệ.

### 2.4. Tần suất và độ tin cậy của nhãn

Task labels có thể khác nhau về:
- Số lượng mẫu được gán nhãn.
- Độ trễ thu thập.
- Mức độ nhiễu hoặc bất đồng giữa người gán nhãn.
- Tần suất xuất hiện class hiếm.
- Độ khó và mức độ ổn định theo thời gian.

Một task có nhiều nhãn chưa chắc nên có trọng số cao nhất. Cần phân biệt số lượng dữ liệu, độ tin cậy nhãn, độ khó và giá trị nghiệp vụ.

## 3. Hàm mục tiêu đa nhiệm

### 3.1. Tổng có trọng số của task losses

Với $K$ tác vụ, mỗi task có loss riêng $\mathcal L_k$:

$$
\boxed{
\mathcal L_{\mathrm{total}}
=
\sum_{k=1}^{K}
\lambda_k\mathcal L_k
}
$$

trong đó $\lambda_k\ge 0$ là trọng số task. Tổng loss được backpropagate qua các heads và backbone.

Gradient đối với backbone:

$$
\nabla_\theta\mathcal L_{\mathrm{total}}
=
\sum_{k=1}^{K}
\lambda_k\nabla_\theta\mathcal L_k.
$$

Do đó, backbone nhận tổng hợp gradient từ tất cả các tác vụ đang có loss trong batch.

### 3.2. Vì sao không nên cộng loss một cách máy móc?

Loss của các tác vụ có thể có scale rất khác:
- Cross entropy thường ở một thang giá trị nhất định.
- MSE có thể lớn tùy đơn vị của target.
- Box regression cộng nhiều tọa độ và có thể khác scale với classification.
- Segmentation loss phụ thuộc số pixel và cách reduction.
- Contrastive loss có scale phụ thuộc batch và temperature.

Nếu một loss lớn hơn nhiều, task đó có thể chi phối tổng gradient ngay cả khi nó không quan trọng hơn. Ngược lại, loss nhỏ không đồng nghĩa task đã học tốt; scale còn phụ thuộc định nghĩa loss.

Cần chuẩn hóa target, chọn reduction phù hợp và theo dõi gradient contribution, không chỉ nhìn scalar loss.

### 3.3. Fixed task weights

Cách đơn giản nhất là chọn trọng số cố định:

$$
\mathcal L
=
\lambda_1\mathcal L_1+
\lambda_2\mathcal L_2+\cdots+
\lambda_K\mathcal L_K.
$$

Bắt đầu với $\lambda_k=1$ sau khi kiểm tra scale loss. Sau đó tune trên validation theo một phạm vi hợp lý.

Ưu điểm:
- Dễ giải thích và tái lập.
- Dễ xác định task nào đang được ưu tiên.
- Là baseline cần có trước khi dùng thuật toán cân bằng phức tạp.

Nhược điểm:
- Cần điều chỉnh thủ công.
- Trọng số tối ưu có thể thay đổi trong training.
- Không trực tiếp giải quyết gradient conflict.

### 3.4. Uncertainty-based weighting

Một cách học trọng số là dùng uncertainty của từng task. Ý tưởng là task có nhiễu quan sát lớn hơn có thể cần được cân bằng khác. Với homoscedastic uncertainty, đặt $s_k=\log\sigma_k^2$ là tham số học được.

Một dạng objective thường dùng:

$$
\mathcal L_{\mathrm{unc}}
=
\sum_k
\left(
e^{-s_k}\mathcal L_k+c_k s_k
\right),
$$

trong đó hệ số $c_k$ phụ thuộc loại likelihood/task và cách parameterize. Với một số thiết lập regression Gaussian, hạng log-variance xuất hiện với hệ số khác so với classification. Không nên sao chép cùng một hệ số cho mọi loại loss mà không xét suy dẫn.

Ưu điểm:
- Có thể tự điều chỉnh scale loss.
- Giảm nhu cầu tune toàn bộ trọng số bằng tay.

Giới hạn:
- Phụ thuộc giả định likelihood và cách xây loss.
- Không đảm bảo giải quyết xung đột gradient.
- Cần theo dõi giá trị uncertainty và hiệu năng từng task.

### 3.5. GradNorm

GradNorm điều chỉnh task weights dựa trên độ lớn gradient và tốc độ học tương đối của từng task. Mục tiêu là tránh một task chi phối do gradient quá lớn hoặc một task bị học chậm kéo dài.

Ở mức khái niệm, phương pháp:
1. Tính loss từng task.
2. Đo norm gradient của từng task trên phần tham số chia sẻ.
3. So sánh tốc độ giảm loss tương đối của các task.
4. Cập nhật task weights để cân bằng gradient theo mục tiêu đã định.

GradNorm cần tính gradient theo task riêng, phức tạp và tốn compute hơn fixed weights. Nó điều chỉnh độ lớn gradient; không tự động sửa hướng gradient đối nghịch.

### 3.6. Gradient conflict và PCGrad

Hai task có gradient $g_i$ và $g_j$ trên backbone. Nếu:

$$
g_i^\top g_j<0,
$$

hai gradient có thành phần đối nghịch: cập nhật theo task này có thể làm tăng loss của task kia tại điểm hiện tại.

PCGrad là một cách chiếu bỏ thành phần gây xung đột của gradient một task lên gradient task khác khi tích vô hướng âm. Một phép chiếu minh họa:

$$
g_i
\leftarrow
g_i-
\frac{g_i^\top g_j}{\|g_j\|_2^2}g_j,
\qquad
\text{khi }g_i^\top g_j<0.
$$

Sau đó tổng hợp gradient đã hiệu chỉnh. Cách này chỉ là một chiến lược xử lý xung đột; nó có thể tăng chi phí và cần lựa chọn thứ tự/biến thể triển khai phù hợp.

### 3.7. Cân bằng loss không thay thế thiết kế task tốt

Nếu hai task thật sự cần đặc trưng trái ngược, đổi $\lambda_k$ có thể chỉ chuyển sự suy giảm từ task này sang task khác. Khi đó nên:
- Kiểm tra task definition và label quality.
- Tách một phần backbone.
- Dùng task-specific adapters hoặc branches.
- Dùng mixture-of-experts (MoE/MMoE).
- Huấn luyện các task riêng nếu chia sẻ không tạo lợi ích.

## 4. Thiết kế kiến trúc nhiều heads

### 4.1. Shared-bottom

Shared-bottom là kiến trúc cơ bản: một backbone chung và một head cho mỗi task. Đây là baseline đơn giản, phù hợp khi các task có đầu vào và đặc trưng nền tương đồng.

```text
Input → Shared Backbone → Shared Feature
                              ├── Head A
                              ├── Head B
                              └── Head C
```

### 4.2. Shared stem, task-specific branches

Có thể chia sẻ một số tầng đầu, sau đó mỗi task có branch riêng:

```text
Input → Shared Stem
             ├── Branch A → Head A
             ├── Branch B → Head B
             └── Branch C → Head C
```

Cách này cho phép các task chia sẻ đặc trưng cấp thấp nhưng thích nghi biểu diễn sâu theo mục tiêu. Chi phí cao hơn shared-bottom nhưng giảm mức phụ thuộc lẫn nhau.

### 4.3. Soft parameter sharing

Thay vì buộc các task dùng cùng một tham số backbone, mỗi task có network riêng và thêm regularization để các tham số hoặc biểu diễn gần nhau:

$$
\mathcal L_{\mathrm{total}}
=
\sum_k\mathcal L_k
+
\lambda_{\mathrm{share}}
\sum_{i<j}
\|\theta_i-\theta_j\|_2^2.
$$

Cách này linh hoạt nhưng tốn nhiều tham số hơn. Có thể regularize một số layers hoặc representation thay vì toàn bộ weights.

### 4.4. Adapters và task-specific normalization

Một backbone có thể được giữ gần như chung, nhưng mỗi task có adapter nhỏ hoặc normalization riêng. Đây là cách thêm năng lực thích nghi với chi phí thấp hơn việc nhân bản toàn bộ backbone.

Cần ghi rõ:
- Tầng nào được chia sẻ.
- Tầng nào task-specific.
- Tham số nào được cập nhật.
- Inference cần chọn adapter/head nào.
- Có thể batch nhiều task chung trong một forward pass hay không.

### 4.5. Mixture-of-Experts và MMoE

Multi-gate Mixture-of-Experts (MMoE) có nhiều expert networks dùng chung, nhưng mỗi task có gate riêng để học cách kết hợp expert outputs. Một task có thể ưu tiên một nhóm expert khác task còn lại.

Kiến trúc này hữu ích khi task liên quan một phần nhưng không hoàn toàn đồng nhất. Đổi lại, cần thêm compute, routing/gating và theo dõi expert collapse hoặc gate imbalance.

## 5. Ví dụ thiết kế: phân loại và hồi quy cùng backbone

Giả sử mỗi mẫu có vector feature $x$ và có thể có hai nhãn:
- Task A: phân loại trạng thái thành $C$ lớp.
- Task B: hồi quy một giá trị liên tục.

Một backbone MLP tạo vector $h$. Head phân loại trả về $C$ logits; head hồi quy trả về một scalar.

### 5.1. Mô hình PyTorch

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


class SharedBackboneMultiTask(nn.Module):
    def __init__(
        self,
        input_dim,
        hidden_dim,
        num_classes,
    ):
        super().__init__()

        self.backbone = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )

        self.classification_head = nn.Linear(
            hidden_dim,
            num_classes,
        )
        self.regression_head = nn.Linear(
            hidden_dim,
            1,
        )

    def forward(self, x):
        shared_features = self.backbone(x)

        class_logits = self.classification_head(shared_features)
        regression_value = self.regression_head(
            shared_features
        ).squeeze(-1)

        return {
            "class_logits": class_logits,
            "regression_value": regression_value,
            "shared_features": shared_features,
        }
```

Classification head không dùng softmax trong forward vì CrossEntropyLoss nhận logits. Regression head không có activation cuối, phù hợp khi target có miền liên tục không bị ràng buộc. Nếu target phải nằm trong khoảng cố định, có thể thiết kế activation hoặc biến đổi target tương ứng.

### 5.2. Batch có nhãn thiếu

Giả sử batch có:
- class_target: nhãn lớp dạng integer; dùng -1 để biểu diễn thiếu.
- regression_target: giá trị thực; dùng NaN để biểu diễn thiếu.

Đây chỉ là quy ước dữ liệu của ví dụ. Nếu -1 là class hợp lệ hoặc NaN không thể được đưa qua DataLoader, hãy dùng explicit boolean masks hoặc sentinel khác.

Loss chỉ tính trên hàng có nhãn hợp lệ:

```python
def compute_multitask_loss(
    outputs,
    batch,
    task_weights=None,
):
    if task_weights is None:
        task_weights = {
            "classification": 1.0,
            "regression": 1.0,
        }

    class_target = batch["class_target"]
    regression_target = batch["regression_target"].float()

    class_mask = class_target >= 0
    regression_mask = torch.isfinite(regression_target)

    task_losses = {}

    if class_mask.any():
        task_losses["classification"] = F.cross_entropy(
            outputs["class_logits"][class_mask],
            class_target[class_mask],
        )

    if regression_mask.any():
        task_losses["regression"] = F.smooth_l1_loss(
            outputs["regression_value"][regression_mask],
            regression_target[regression_mask],
        )

    if not task_losses:
        return None, task_losses

    active_weights = [task_weights[name] for name in task_losses]
    if any(weight < 0 for weight in active_weights):
        raise ValueError("Task weights không được âm")
    if sum(active_weights) <= 0:
        raise ValueError("Ít nhất một task weight đang hoạt động phải dương")

    # Dùng weighted sum để task weight vẫn có tác dụng
    # ngay cả khi batch chỉ có nhãn của một task.
    total_loss = sum(
        task_weights[name] * loss
        for name, loss in task_losses.items()
    )

    return total_loss, task_losses
```

Khi task không có nhãn hợp lệ trong batch, task đó không đóng góp loss. Nếu cả hai task đều không có nhãn, hàm trả về None để training loop bỏ qua batch. Ví dụ dùng weighted sum không chia cho tổng trọng số đang hoạt động, nên task weight vẫn có tác dụng khi batch chỉ có nhãn của một task. Nếu tự chuẩn hóa theo tổng trọng số active, trọng số của task duy nhất trong batch sẽ bị triệt tiêu; điều đó có thể không phù hợp khi dùng task-specific batches. Trong hệ thống thực tế, nên log số lượng mẫu hợp lệ của từng task để biết task nào đang thiếu supervision.

### 5.3. Training loop

```python
def train_multitask_epoch(
    model,
    loader,
    optimizer,
    device,
    task_weights=None,
):
    model.train()

    total_loss_sum = 0.0
    trained_batches = 0
    task_loss_sums = {}
    task_sample_counts = {}

    for batch in loader:
        inputs = batch["x"].to(device)
        class_target = batch["class_target"].to(
            device=device,
            dtype=torch.long,
        )
        regression_target = batch["regression_target"].to(
            device=device,
            dtype=torch.float32,
        )

        moved_batch = {
            "class_target": class_target,
            "regression_target": regression_target,
        }

        outputs = model(inputs)
        total_loss, task_losses = compute_multitask_loss(
            outputs,
            moved_batch,
            task_weights=task_weights,
        )

        if total_loss is None:
            continue

        optimizer.zero_grad(set_to_none=True)
        total_loss.backward()
        optimizer.step()

        total_loss_sum += total_loss.detach().item()
        trained_batches += 1

        for task_name, task_loss in task_losses.items():
            if task_name == "classification":
                valid_count = int((class_target >= 0).sum().item())
            else:
                valid_count = int(
                    torch.isfinite(regression_target).sum().item()
                )
            task_loss_sums[task_name] = (
                task_loss_sums.get(task_name, 0.0)
                + task_loss.detach().item() * valid_count
            )
            task_sample_counts[task_name] = (
                task_sample_counts.get(task_name, 0) + valid_count
            )

    if trained_batches == 0:
        raise RuntimeError("Epoch không có batch nào chứa nhãn hợp lệ")

    mean_task_losses = {
        name: task_loss_sums[name] / task_sample_counts[name]
        for name in task_loss_sums
    }

    return {
        "total_loss": total_loss_sum / trained_batches,
        "task_losses": mean_task_losses,
        "trained_batches": trained_batches,
    }
```

Ví dụ khởi tạo:

```python
device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

model = SharedBackboneMultiTask(
    input_dim=32,
    hidden_dim=128,
    num_classes=4,
).to(device)

optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)

for epoch in range(num_epochs):
    train_metrics = train_multitask_epoch(
        model,
        train_loader,
        optimizer,
        device,
        task_weights={
            "classification": 1.0,
            "regression": 0.5,
        },
    )
    print(epoch + 1, train_metrics)
```

Task weights trong ví dụ chỉ minh họa cách truyền tham số. Cần chọn bằng validation và theo dõi từng task; không lấy con số 0.5 làm mặc định cho mọi bài toán.

### 5.4. Đánh giá từng head

Không nên chỉ báo một total loss. Mỗi task cần metric riêng:
- Classification: accuracy, macro-F1, balanced accuracy, AUROC tùy bài toán.
- Regression: MAE, RMSE, R² hoặc metric theo đơn vị nghiệp vụ.

Ví dụ:

```python
@torch.no_grad()
def evaluate_multitask(model, loader, device):
    model.eval()

    class_correct = 0
    class_total = 0
    regression_abs_error = 0.0
    regression_sq_error = 0.0
    regression_total = 0

    for batch in loader:
        inputs = batch["x"].to(device)
        class_target = batch["class_target"].to(
            device=device,
            dtype=torch.long,
        )
        regression_target = batch["regression_target"].to(
            device=device,
            dtype=torch.float32,
        )

        outputs = model(inputs)

        class_mask = class_target >= 0
        if class_mask.any():
            predictions = outputs["class_logits"][class_mask].argmax(dim=1)
            targets = class_target[class_mask]
            class_correct += (predictions == targets).sum().item()
            class_total += len(targets)

        regression_mask = torch.isfinite(regression_target)
        if regression_mask.any():
            predictions = outputs["regression_value"][regression_mask]
            targets = regression_target[regression_mask]
            errors = predictions - targets

            regression_abs_error += errors.abs().sum().item()
            regression_sq_error += errors.square().sum().item()
            regression_total += len(targets)

    result = {}

    if class_total:
        result["classification_accuracy"] = class_correct / class_total

    if regression_total:
        result["regression_mae"] = (
            regression_abs_error / regression_total
        )
        result["regression_rmse"] = (
            regression_sq_error / regression_total
        ) ** 0.5

    return result
```

Đoạn code trả metric trên những mẫu có nhãn hợp lệ. Trong báo cáo, phải kèm số lượng mẫu được đánh giá của từng task; accuracy trên 20 mẫu không có cùng độ tin cậy với accuracy trên 20.000 mẫu.

## 6. Khi mỗi task có một dataset riêng

Không phải lúc nào cũng có một bảng dữ liệu chung với nhiều cột target. Có thể task A và task B đến từ hai dataset khác nhau:
- Dataset A có input và label classification.
- Dataset B có input và label regression.
- Một backbone có thể nhận cùng schema input và được cập nhật xen kẽ.

### 6.1. Interleaved task batches

Một cách đơn giản:
1. Lấy batch từ task A, tính loss A và cập nhật.
2. Lấy batch từ task B, tính loss B và cập nhật.
3. Lặp lại theo lịch lấy mẫu đã định.

Cách này dễ triển khai nhưng mỗi optimizer step chỉ tối ưu một task. Tác vụ được lấy batch thường xuyên hơn sẽ có nhiều bước cập nhật hơn.

### 6.2. Joint batch

Nếu có thể ghép mẫu từ nhiều dataset vào một batch thống nhất, tính các task losses có nhãn và cộng có trọng số trong một optimizer step. Đây là cách minh họa ở phần trước.

Cần chú ý:
- BatchNorm statistics có thể lệch nếu domain của các task khác nhau.
- Một task có nhiều mẫu hơn có thể xuất hiện thường xuyên hơn.
- Input preprocessing phải thống nhất hoặc dùng modality-specific stems.
- Cần ghi tỷ lệ lấy mẫu của từng task.

### 6.3. Task sampling

Có thể lấy task theo xác suất $p_k$ thay vì lấy mẫu tỷ lệ đúng kích thước dataset. Ví dụ, nếu dataset A rất lớn còn B nhỏ, lấy batch B thường xuyên hơn để tránh task B bị bỏ đói. Tuy nhiên oversampling task nhỏ có thể overfit nhãn ít.

Nên báo:
- Số optimizer steps cho mỗi task.
- Số sample/epoch theo task.
- Số lần lặp lại mẫu.
- Tỷ lệ nhãn hợp lệ.
- Loss và metric validation theo task.

## 7. Negative transfer và gradient conflict

### 7.1. Negative transfer

Negative transfer xảy ra khi chia sẻ thông tin giữa các tác vụ làm kết quả của một hoặc nhiều task tệ hơn so với mô hình được huấn luyện riêng hoặc một baseline phù hợp.

Dấu hiệu:
- Một task cải thiện trong khi task khác giảm mạnh.
- Shared model kém hơn single-task model trên validation.
- Thêm task phụ làm task chính suy giảm.
- Hiệu năng thay đổi mạnh theo task weights.
- Gradient giữa task thường xuyên đối nghịch.

Không phải mọi giảm nhẹ đều là negative transfer thực sự; cần so sánh trên cùng split, compute budget và nhiều seeds.

### 7.2. Cosine similarity giữa gradients

Với gradient $g_i$ và $g_j$:

$$
\operatorname{cos}(g_i,g_j)
=
\frac{g_i^\top g_j}
{\|g_i\|_2\|g_j\|_2}.
$$

Diễn giải:
- Gần +1: hai task có hướng gradient tương đồng.
- Gần 0: ít tương quan tuyến tính tại điểm đang xét.
- Âm: hai task có thành phần gradient đối nghịch.

Gradient similarity có thể thay đổi theo layer, batch và training stage. Một con số trung bình toàn mạng có thể che xung đột ở một số tầng.

### 7.3. Task dominance

Một task có thể chi phối backbone vì:
- Loss scale lớn.
- Gradient norm lớn.
- Có nhiều batch hơn.
- Có nhiều nhãn hợp lệ hơn.
- Được lấy mẫu thường xuyên hơn.
- Learning objective dễ giảm nhanh hơn.

Cần phân biệt các nguyên nhân này. Chỉ tăng weight cho task yếu có thể làm mất ổn định nếu nguyên nhân thật sự là gradient conflict.

### 7.4. Cách xử lý

Các lựa chọn gồm:
- Chuẩn hóa target và loss.
- Điều chỉnh fixed task weights.
- Uncertainty weighting hoặc GradNorm.
- PCGrad hoặc phương pháp gradient surgery khác.
- Tách một phần backbone hoặc thêm task-specific adapters.
- Điều chỉnh task sampling.
- Bỏ task phụ nếu không tạo lợi ích.
- Dùng single-task model cho task có yêu cầu khác biệt lớn.

Không có thuật toán cân bằng nào đảm bảo mọi task cùng cải thiện. Cần kiểm tra từng task và so với baseline độc lập.

## 8. Thiết kế thực nghiệm để chứng minh lợi ích chia sẻ

### 8.1. Các baseline cần có

Một thí nghiệm nên so sánh:
- Single-task model cho task A.
- Single-task model cho task B.
- Multi-task shared backbone với equal weights.
- Multi-task với task weights được chọn trên validation.
- Biến thể partial sharing hoặc task-specific branches nếu có dấu hiệu xung đột.

Các mô hình nên có điểm xuất phát, dữ liệu, split và ngân sách hợp lý. Khi so compute, báo cả số optimizer steps và tổng số sample được xử lý.

### 8.2. Ablation

Thay đổi có chủ đích:
- Chỉ dùng task A.
- Chỉ dùng task B.
- Dùng cả hai task.
- Bỏ một task phụ.
- Thay fixed weights.
- Đóng băng backbone hoặc chỉ mở một phần.
- Thay shared-bottom bằng shared stem/task-specific branches.

Ablation giúp xác định task phụ có thật sự cải thiện backbone hay chỉ tăng chi phí.

### 8.3. Đánh giá từng task và nhóm dữ liệu

Báo:
- Metric chính của từng task.
- Macro/micro metrics khi mất cân bằng.
- Số mẫu có nhãn cho từng task.
- Hiệu năng theo domain/site/entity/time.
- Mean/std qua nhiều seeds.
- Latency, memory và số tham số.

Không nên cộng accuracy, MAE và AUROC thành một số tổng hợp tùy ý. Nếu cần một mục tiêu kinh doanh tổng hợp, định nghĩa utility function rõ ràng và vẫn báo metric gốc từng task.

## 9. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Một task tốt, task khác rất kém | Task dominance hoặc negative transfer | Báo metric riêng, kiểm tra gradient và task weights |
| Total loss giảm nhưng một metric task giảm | Tổng loss che sự suy giảm task | Theo dõi validation metric từng head |
| Regression chi phối classification | Target scale hoặc loss scale lớn | Chuẩn hóa target bằng train statistics, cân bằng loss |
| Một task không học | Ít nhãn, sampler thiếu batch hoặc label noise | Kiểm tra label coverage và số optimizer steps |
| Batch không có nhãn hợp lệ | Mask rỗng | Bỏ batch hoặc lấy mẫu lại; log tỷ lệ batch rỗng |
| Classification loss NaN | Nhãn ngoài range hoặc dtype sai | Kiểm tra class IDs và chuyển sang long |
| Regression loss NaN | Target thiếu không được mask | Dùng isfinite mask trước khi tính loss |
| Validation task dao động mạnh | Tập validation nhỏ hoặc domain shift | Repeated splits/seed và group metrics |
| Thêm task làm backbone giảm hiệu năng | Task không tương thích | Thử partial sharing, adapter hoặc single-task |
| Train metric tốt, test kém | Leakage hoặc overfitting | Split theo source/entity/time và khóa test |
| Một head output sai shape | Kiến trúc head không khớp target | Kiểm tra output dimension và reduction |
| Task weights tăng/giảm cực đoan | Objective weighting không ổn định | Theo dõi learned weights, LR và loss scales |

## 10. Checklist thiết kế multi-head model

### Kiến trúc
- [ ] Xác định shared backbone và output representation.
- [ ] Mỗi task có head đúng shape và activation.
- [ ] Xác định tầng nào shared, tầng nào task-specific.
- [ ] Kiểm tra output của từng head độc lập.

### Dữ liệu và labels
- [ ] Xác định sample có thể thiếu task labels.
- [ ] Dùng mask/sentinel rõ ràng cho nhãn thiếu.
- [ ] Không thay missing labels bằng giá trị target hợp lệ.
- [ ] Split theo entity/source/time trước augmentation.
- [ ] Kiểm tra label leakage giữa các task.

### Loss và tối ưu
- [ ] Chọn loss phù hợp từng task.
- [ ] Kiểm tra loss reduction và target scaling.
- [ ] Bắt đầu bằng fixed weights làm baseline.
- [ ] Theo dõi loss và metric riêng từng task.
- [ ] Kiểm tra task sampling và gradient conflict.
- [ ] Chọn checkpoint bằng validation, không bằng test.

### Đánh giá
- [ ] So sánh với single-task baselines.
- [ ] Báo số mẫu có nhãn của từng task.
- [ ] Báo metric theo task và theo group.
- [ ] Chạy nhiều seeds khi phù hợp.
- [ ] Báo compute, memory và latency.
- [ ] Có ablation khi cần chứng minh lợi ích chia sẻ.

## 11. Bài tập tự kiểm tra

### Bài 1 — Vẽ kiến trúc

Một mô hình nhận ảnh và cần dự đoán loại vật thể, độ sâu và hộp giới hạn. Hãy mô tả shared backbone và ba heads. Nêu output shape và loại loss phù hợp.

### Bài 2 — Tính tổng loss

Hai task có loss lần lượt là $\mathcal L_1=0.4$ và $\mathcal L_2=2.0$. Nếu $\lambda_1=1$ và $\lambda_2=0.2$, hãy tính total loss theo weighted sum. Nếu cả hai task có trọng số bằng 1, task nào có thể chi phối scalar loss?

### Bài 3 — Nhãn thiếu

Một batch có 32 mẫu, 20 mẫu có classification labels và 11 mẫu có regression targets; một số mẫu có cả hai. Vì sao không nên tính loss trên toàn bộ 32 mẫu bằng cách thay nhãn thiếu bằng 0? Hãy mô tả cách dùng masks.

### Bài 4 — Gradient conflict

Hai task có gradient cosine similarity bằng -0.6 trên backbone. Diễn giải ý nghĩa và nêu hai cách xử lý có thể thử.

### Bài 5 — Negative transfer

Shared model cải thiện classification macro-F1 từ 0.78 lên 0.82 nhưng regression MAE tăng từ 1.4 lên 1.9. Có thể kết luận multi-task learning thành công không? Cần xem xét những gì?

### Bài 6 — Dataset riêng

Task A có 100.000 mẫu, task B có 5.000 mẫu. Nếu lấy batch tỷ lệ theo kích thước dataset, task B có thể gặp vấn đề gì? Nêu một cách điều chỉnh và rủi ro của nó.

### Bài 7 — Chọn kiến trúc

Hai tác vụ dùng chung input nhưng cần đặc trưng sâu khá khác nhau. So sánh shared-bottom với shared stem + task-specific branches hoặc adapters.

### Bài 8 — Đọc kết quả thực nghiệm

Single-task model có macro-F1 0.80 cho task A và MAE 1.5 cho task B. Multi-task model đạt macro-F1 0.83 và MAE 1.52. Hãy nhận xét lợi ích/đánh đổi và đề xuất các phép kiểm tra trước khi triển khai.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Backbone CNN/ViT tạo feature map. Classification head trả về logits kích thước số lớp và dùng Cross Entropy; depth head tạo bản đồ độ sâu và dùng L1/Smooth L1 hoặc loss có cấu trúc; box head dự đoán 4 tọa độ (có thể thêm objectness/class-specific outputs) và dùng regression loss phù hợp. Cần định nghĩa rõ đơn vị và cách chuẩn hóa tọa độ/độ sâu.

**Bài 2:** Total loss = $1(0.4)+0.2(2.0)=0.8$. Nếu trọng số bằng 1, loss 2.0 lớn hơn về scalar và có thể chi phối, nhưng gradient norm mới cho biết mức ảnh hưởng thực tế lên backbone.

**Bài 3:** Giá trị 0 có thể là nhãn hoặc target hợp lệ, nên thay missing bằng 0 tạo supervision sai. Tạo mask riêng cho mỗi task, tính loss chỉ trên hàng có nhãn và bỏ qua task nếu mask rỗng.

**Bài 4:** Gradient có thành phần đối nghịch tại batch/layer đang xét. Có thể thử cân bằng task weights và PCGrad; cũng nên kiểm tra task definitions, data labels và thử tách branch.

**Bài 5:** Chưa thể kết luận thành công chung. Classification tăng nhưng regression giảm chất lượng; cần xét ưu tiên nghiệp vụ, metric regression theo đơn vị, nhiều seeds, uncertainty và single-task baselines. Nếu regression quan trọng, đây có thể là negative transfer.

**Bài 6:** Task B có thể ít optimizer updates và bị under-trained. Có thể oversample task B hoặc dùng task-balanced sampling; rủi ro là lặp lại ít mẫu, overfit và lệch phân phối task.

**Bài 7:** Shared-bottom buộc mọi tầng biểu diễn chung nên có thể xung đột. Shared stem + branches chia sẻ đặc trưng cấp thấp rồi cho phép biểu diễn sâu khác nhau; adapters tăng linh hoạt với ít tham số hơn nhân bản toàn backbone.

**Bài 8:** Classification tăng 0.03 nhưng regression MAE xấu đi 0.02. Cần xem mức thay đổi có ý nghĩa thực tế không, kiểm tra nhiều seeds/CI, metric theo nhóm, task weights, gradient conflict, latency và compute. Quyết định dựa trên utility của cả hai task, không chỉ tổng quan một chiều.

</details>

## 12. Tài liệu tham khảo

- [Multi-Task Learning Using Uncertainty to Weigh Losses for Scene Geometry and Semantics](https://arxiv.org/abs/1705.07115): uncertainty-based loss weighting cho nhiều tác vụ.
- [GradNorm: Gradient Normalization for Adaptive Loss Balancing in Deep Multitask Networks](https://arxiv.org/abs/1711.02257): cân bằng gradient và tốc độ học giữa các task.
- [Gradient Surgery for Multi-Task Learning (PCGrad)](https://arxiv.org/abs/2001.06782): xử lý gradient conflict trong multi-task optimization.
- [Modeling Task Relationships in Multi-task Learning with Multi-gate Mixture-of-Experts](https://www.kdd.org/kdd2018/accepted-papers/view/modeling-task-relationships-in-multi-task-learning-with-multi-gate-mixture): MMoE và task-specific gating.
- [An Overview of Multi-Task Learning in Deep Neural Networks](https://arxiv.org/abs/1706.05098): tổng quan các chiến lược multi-task learning.
- [PyTorch — Automatic differentiation package](https://pytorch.org/docs/stable/autograd.html): autograd, gradient và tối ưu tham số.

Các thuật toán weighting và gradient surgery có nhiều biến thể. Khi tái lập kết quả, cần ghi rõ implementation, tham số, phần backbone dùng để đo gradient và cách lấy mẫu task batches.

## Tổng kết

Thiết kế nhiều đầu ra dùng chung một backbone gồm một shared representation và các task-specific heads. Mỗi head có output, loss và metric phù hợp riêng; tổng loss kết hợp các task objectives để cập nhật backbone chung. Cách chia sẻ này có thể tăng hiệu quả dữ liệu và giảm số tham số, nhưng cũng tạo nguy cơ task dominance, gradient conflict và negative transfer.

Hãy bắt đầu bằng shared-bottom với fixed task weights, xử lý nhãn thiếu bằng masks và theo dõi từng task riêng. Sau đó so với single-task baselines, kiểm tra gradient và thử partial sharing hoặc adaptive weighting khi có bằng chứng cần thiết. Một mô hình multi-task tốt phải cải thiện mục tiêu tổng thể theo yêu cầu nghiệp vụ mà vẫn giữ chất lượng chấp nhận được cho từng đầu ra.

