# Đánh giá mức cải thiện theo số lượng dữ liệu gán nhãn

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế thí nghiệm đo hiệu quả học chuyển giao ở nhiều ngân sách dữ liệu gán nhãn.
2. Phân biệt frozen feature extraction, linear probing, partial fine-tuning và full fine-tuning.
3. Xây dựng learning curves từ các tập con dữ liệu có cùng quy tắc lấy mẫu.
4. So sánh mô hình pretrained với baseline huấn luyện từ đầu trong điều kiện công bằng.
5. Kiểm soát data leakage từ pretraining data, validation/test, duplicate samples và group/time structure.
6. Định lượng lợi ích bằng absolute improvement, relative improvement, area under learning curve và label efficiency.
7. Báo cáo độ bất định qua nhiều seeds, stratified/group splits và confidence intervals.
8. Triển khai pipeline PyTorch để tạo label budgets, huấn luyện và tổng hợp kết quả.

Bài thuộc chương **Học chuyển giao** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Học chuyển giao tận dụng biểu diễn đã học từ một nguồn dữ liệu hoặc tác vụ để cải thiện một tác vụ đích. Khi nhãn đích khan hiếm, câu hỏi quan trọng là pretraining giúp tăng chất lượng bao nhiêu ở từng mức ngân sách nhãn, cần bao nhiêu nhãn để đạt một mức hiệu năng và lợi ích đó có ổn định hay không.

> **Ý chính:** Không thể kết luận transfer learning tốt hơn chỉ từ một tỷ lệ train/test hoặc một lần chạy. Cần vẽ learning curve theo số lượng nhãn, dùng cùng các tập con và điều kiện huấn luyện cho mọi phương pháp, có baseline scratch, giữ test set độc lập và báo độ bất định. Đánh giá đồng thời chất lượng, số nhãn cần thiết và chi phí thích nghi.

## 1. Câu hỏi thực nghiệm cần trả lời

Giả sử một mô hình pretrained được chuyển sang tác vụ đích. Ta muốn biết:

- Với 1%, 5%, 10%, 25%, 50% hoặc 100% nhãn train, mô hình đạt metric nào?
- Frozen encoder có đủ tốt hay cần fine-tune một phần/toàn bộ?
- Pretrained model cần ít nhãn hơn scratch baseline bao nhiêu để đạt cùng chất lượng?
- Lợi ích có tồn tại ở mọi class, group, domain và random seed không?
- Chi phí tính toán và bộ nhớ để thích nghi có phù hợp triển khai không?

Đây là bài toán **label efficiency**. Đơn vị ngân sách nên được xác định rõ:

- Số ví dụ có nhãn.
- Số ví dụ trên mỗi class hoặc mỗi group.
- Phần trăm nhãn được phép dùng.
- Với segmentation/detection, số ảnh có annotation hoặc số instance/box/mask.
- Với dữ liệu có chi phí annotation khác nhau, tổng thời gian/cost gán nhãn.

Phần trăm nhãn đơn thuần có thể gây hiểu nhầm khi dataset thay đổi kích thước hoặc phân bố class không cân bằng. Nên báo cả tỷ lệ và số lượng mẫu thực tế.

## 2. Các chiến lược transfer learning cần so sánh

### 2.1. Frozen feature extraction

Đóng băng encoder pretrained và chỉ huấn luyện một head nhỏ trên biểu diễn:

\[
h=f_{\theta_0}(x),\qquad \hat y=g_\phi(h).
\]

Chỉ tham số \(\phi\) được cập nhật. Phương pháp này nhanh, ít tham số cần học và thường là baseline tốt khi nhãn rất ít.

### 2.2. Linear probing

Linear probing là trường hợp đặc biệt của frozen feature extraction, trong đó head là một lớp tuyến tính:

\[
\hat y=W h+b.
\]

Nó kiểm tra mức độ thông tin của representation có thể được khai thác bằng một phép biến đổi tuyến tính. Linear probe tốt không đồng nghĩa full fine-tuning sẽ tốt hơn ở mọi mức nhãn.

### 2.3. Partial fine-tuning

Đóng băng phần lớn encoder, chỉ mở một số block cuối hoặc adapter/LoRA parameters:

\[
\theta=(\theta_{\mathrm{frozen}},\theta_{\mathrm{trainable}}).
\]

Phương pháp này cho phép representation thích nghi ở mức giới hạn, giảm compute và nguy cơ overfit so với mở toàn bộ backbone. Cần ghi rõ layer nào được mở và số tham số trainable.

### 2.4. Full fine-tuning

Khởi tạo từ pretrained weights nhưng cập nhật toàn bộ backbone và task head. Full fine-tuning có khả năng thích nghi mạnh hơn, nhưng dễ overfit khi ngân sách nhãn thấp và tốn compute hơn.

### 2.5. Huấn luyện từ đầu

Scratch baseline khởi tạo backbone ngẫu nhiên và huấn luyện trên dữ liệu đích. Đây là đối chứng cần thiết để định lượng lợi ích từ pretraining. Cần cho scratch baseline ngân sách tuning và compute hợp lý; nếu chỉ chạy một cấu hình yếu, so sánh sẽ thiên vị transfer learning.

## 3. Thiết kế label budgets

Một learning curve dùng các ngân sách tăng dần:

\[
\mathcal B=\{n_1,n_2,\ldots,n_K\},\qquad
n_1<n_2<\cdots<n_K.
\]

Ví dụ với 10.000 mẫu train có nhãn:

| Budget | Số mẫu được dùng |
|---:|---:|
| 1% | 100 |
| 5% | 500 |
| 10% | 1.000 |
| 25% | 2.500 |
| 50% | 5.000 |
| 100% | 10.000 |

Đây chỉ là ví dụ. Chọn ngân sách theo quy mô dataset và mục tiêu annotation thực tế. Nếu tác vụ có nhiều class, cần bảo đảm mỗi budget có đủ mẫu/class để metric không bị chi phối bởi class biến mất khỏi subset.

### 3.1. Dùng số lượng tuyệt đối và tỷ lệ

Khi so sánh các dataset khác kích thước, 10% có thể tương ứng 100 mẫu ở dataset nhỏ nhưng 100.000 mẫu ở dataset lớn. Nên ghi:

- Tỷ lệ dữ liệu gán nhãn.
- Tổng số mẫu train có nhãn.
- Số mẫu mỗi class hoặc group.
- Số mẫu validation/test.

### 3.2. Nested subsets

Các budget nên dùng tập con lồng nhau:

\[
\mathcal D_{n_1}\subset\mathcal D_{n_2}
\subset\cdots\subset\mathcal D_{n_K}.
\]

Như vậy, khác biệt giữa budget chủ yếu đến từ lượng dữ liệu tăng thêm, không phải do mỗi budget vô tình nhận một tập mẫu hoàn toàn khác.

Tạo thứ tự ngẫu nhiên có kiểm soát trong từng class/group rồi lấy prefix tăng dần. Dùng cùng nested subsets cho mọi phương pháp ở một seed. Lặp lại với nhiều subset seeds để đo độ nhạy với cách chọn mẫu.

### 3.3. Stratified sampling

Với classification, stratify theo class để giữ tỷ lệ lớp gần với train distribution. Với class hiếm, cần đặt quy tắc số mẫu tối thiểu hoặc báo rõ budget không thể chứa đủ class.

Không ép stratification nếu deployment có distribution shift cần đo; khi đó nên có thêm một protocol phản ánh phân phối triển khai.

### 3.4. Group và temporal sampling

Nếu nhiều mẫu đến từ cùng một người, thiết bị, bệnh viện, video, phiên giao dịch hoặc chuỗi thời gian:

- Chia group trước để không đưa cùng group vào train và test nếu mục tiêu là generalize sang group mới.
- Với forecasting/temporal tasks, dùng split theo thời gian và chỉ lấy nhãn train trước cutoff.
- Không tạo random subset từ toàn bộ timeline rồi vô tình đưa tương lai vào train.

Nested subset phải được tạo bên trong tập train hợp lệ sau khi xác định split theo group/time.

## 4. Cố định validation và test

Ở mọi label budget:

- Validation set giữ nguyên để chọn hyperparameters/checkpoint.
- Test set giữ nguyên và chỉ dùng đánh giá cuối.
- Không giảm validation/test theo tỷ lệ label budget.
- Không dùng test labels để chọn số epochs, learning rate, augmentation hoặc checkpoint.

Khi budget rất nhỏ, validation vẫn có thể có nhiễu; cần đủ lớn và đại diện cho mục tiêu. Nếu dữ liệu hiếm, dùng cross-validation hoặc repeated group/time splits theo protocol đã định nghĩa, nhưng không được trộn test folds vào quá trình tune cuối.

## 5. Kiểm soát data leakage từ pretraining

Transfer learning có thể trông tốt bất thường nếu pretraining đã nhìn thấy dữ liệu đích hoặc bản sao gần trùng của nó.

Kiểm tra:

- Pretraining corpus có chứa ảnh/văn bản/audio của validation/test không.
- Có duplicate hoặc near-duplicate giữa pretraining corpus và test không.
- Có dùng nhãn downstream trong pretraining, filtering hoặc model selection không.
- Có normalization/statistics fit trên toàn bộ dữ liệu trước khi split không.
- Với dữ liệu temporal, pretrained checkpoint hoặc feature cache có dùng tương lai so với forecast origin không.

Nếu không thể xác minh pretraining corpus đầy đủ, phải nêu giới hạn này. Không khẳng định không leakage khi nguồn pretraining không được kiểm tra.

### 5.1. Leakage trong preprocessing

Scaler, vocabulary learned from target labels, feature selection, imputation statistics và threshold calibration phải fit trên train tương ứng. Validation có thể được dùng để chọn hyperparameters; test không tham gia fit preprocessing hoặc chọn mô hình.

Với mỗi label budget, preprocessing có học từ dữ liệu train phải được fit theo đúng tập con budget đó nếu mục tiêu đo hiệu quả ở ngân sách dữ liệu tương ứng. Các biến đổi không học tham số từ dữ liệu (ví dụ resize cố định) có thể dùng chung.

## 6. Giữ công bằng giữa các phương pháp

Một benchmark cần quy định:

| Thành phần | Quy tắc công bằng |
|---|---|
| Train subset | Cùng sample IDs tại mỗi budget/seed |
| Validation/test | Cùng split và không thay đổi theo method |
| Preprocessing | Cùng pipeline hợp lệ; normalization theo checkpoint phải được ghi rõ |
| Backbone | Cùng kiến trúc khi so pretrained và scratch nếu mục tiêu cô lập lợi ích pretraining |
| Initialization | Pretrained weights cho transfer; random initialization cho scratch |
| Optimization | Tuning budget tương đương và search space được công bố |
| Training budget | Báo epochs, optimizer steps và early stopping |
| Seeds | Nhiều seeds cho subset sampling và model initialization khi phù hợp |
| Checkpoint selection | Cùng validation metric và quy tắc chọn |

Không nhất thiết mọi method có số tham số trainable bằng nhau, vì frozen/partial/full fine-tuning chính là các chiến lược khác nhau. Nhưng cần báo số tham số trainable, optimizer state/memory và thời gian thích nghi.

## 7. Learning curves

Với method \(m\), budget \(n\), seed \(s\), metric trên test:

\[
M_{m,n,s}.
\]

Vẽ metric theo số mẫu có nhãn hoặc log-scale của số mẫu. Với metric càng cao càng tốt (accuracy, macro-F1), đường cong đi lên là cải thiện. Với metric càng thấp càng tốt (error, loss), đường cong đi xuống là cải thiện.

### 7.1. Không chỉ báo một điểm

Một điểm ở 100% labels không cho biết lợi ích khi nhãn khan hiếm. Cần báo toàn bộ đường cong, đặc biệt vùng ngân sách thấp nơi transfer learning thường có giá trị.

### 7.2. Error bars

Mỗi budget nên chạy nhiều subset/model seeds. Báo mean và standard deviation hoặc confidence interval. Ghi rõ error bars biểu diễn độ lệch giữa seeds, standard error hay bootstrap CI.

Không xem các runs dùng cùng test samples là quan sát độc lập hoàn toàn; kết quả giữa seeds có thể tương quan. Khi so sánh paired, dùng cùng subset seeds và cùng test examples cho hai phương pháp.

### 7.3. Trục ngân sách

Có thể dùng:

- Số mẫu có nhãn trên trục tuyến tính để đọc số lượng thực.
- Log scale khi budget trải dài nhiều bậc độ lớn.
- Phần trăm nhãn nếu các dataset có tổng kích thước tương đồng.

Luôn chú thích số mẫu tuyệt đối ở bảng hoặc caption.

## 8. Định lượng mức cải thiện

Giả sử metric \(M\) càng cao càng tốt. Chênh lệch tuyệt đối:

\[
\boxed{\Delta M(n)=M_{\mathrm{transfer}}(n)-M_{\mathrm{scratch}}(n).}
\]

Relative improvement:

\[
\boxed{
R(n)=100\%\times
\frac{M_{\mathrm{transfer}}(n)-M_{\mathrm{scratch}}(n)}
{|M_{\mathrm{scratch}}(n)|+\epsilon}.
}
\]

Với metric càng thấp càng tốt như error rate, đổi dấu hoặc định nghĩa improvement theo hướng giảm lỗi:

\[
\Delta E(n)=E_{\mathrm{scratch}}(n)-E_{\mathrm{transfer}}(n).
\]

Phải ghi quy ước dấu và không dùng relative percentage khi mẫu số gần 0 mà không giải thích.

### 8.1. Sample efficiency

Chọn một target performance \(M^\star\), rồi xác định số nhãn nhỏ nhất để đạt:

\[
n^\star_m=\min\{n:M_m(n)\ge M^\star\}.
\]

Label saving của transfer so với scratch:

\[
\boxed{
\operatorname{Saving}=1-\frac{n^\star_{\mathrm{transfer}}}
{n^\star_{\mathrm{scratch}}}.
}
\]

Ví dụ, nếu transfer cần 1.000 labels và scratch cần 4.000 labels để đạt cùng target, label saving là 75%. Nếu một phương pháp không đạt target trong budget tối đa, không ngoại suy tùy tiện; báo là chưa đạt trong phạm vi đo.

### 8.2. Area under learning curve

Một chỉ số tổng hợp là diện tích dưới learning curve theo log số lượng nhãn:

\[
\operatorname{AULC}_m=
\frac{1}{\log n_K-\log n_1}
\int_{\log n_1}^{\log n_K}M_m(e^u)\,du.
\]

Tính gần đúng bằng trapezoidal rule trên log-budget points. AULC lớn hơn tốt hơn nếu metric được định nghĩa theo hướng cao hơn là tốt. Với error metric, có thể đổi hướng hoặc báo area under error curve và diễn giải nhỏ hơn là tốt hơn.

AULC phụ thuộc khoảng budget được chọn và cách nội suy; phải công bố budget endpoints và phương pháp tính. Không thay thế việc báo từng điểm.

## 9. Metric theo bài toán

Chọn metric phản ánh tác vụ và phân phối class:

| Tác vụ | Metric gợi ý | Lưu ý |
|---|---|---|
| Classification cân bằng | Accuracy, macro-F1 | Accuracy không phản ánh class hiếm |
| Classification lệch lớp | Macro-F1, balanced accuracy, per-class recall, PR-AUC | Chọn threshold trên validation |
| Regression | MAE, RMSE, R² | Báo scale và phân phối target |
| Retrieval | Recall@K, mAP, MRR | Candidate pool phải cố định |
| Segmentation | Dice, IoU/mIoU | Quy tắc tính theo class/image phải rõ |
| Detection | mAP theo IoU thresholds | Cùng evaluator và class mapping |

Không chọn metric sau khi xem test results để làm một method trông tốt hơn. Đặt primary metric trước và dùng secondary metrics để giải thích.

### 9.1. Calibration và robustness

Khi mô hình dự đoán xác suất, có thể báo calibration (ECE, Brier score, reliability diagrams) nếu xác suất có ý nghĩa vận hành. Khi deployment có domain shift, đánh giá thêm trên domain/group held-out hoặc corruption protocol đã xác định trước.

## 10. Phân tích theo class và group

Một điểm trung bình có thể che khuất lợi ích không đồng đều:

- Pretrained representation có thể cải thiện class phổ biến nhưng không cải thiện class hiếm.
- Một số domain có thể lệch xa pretraining distribution.
- Nhóm thiết bị/người dùng/bệnh viện có thể có hiệu năng khác nhau.

Báo per-class metrics, confusion matrix và subgroup metrics khi sample size đủ. Với subgroup nhỏ, khoảng tin cậy rộng; tránh kết luận mạnh từ vài mẫu.

## 11. Tuning hyperparameters theo label budget

Có hai câu hỏi khác nhau:

1. **Best achievable performance:** mỗi budget được tune hyperparameters trên validation với search budget tương đương.
2. **Fixed recipe performance:** một recipe được chọn trước rồi giữ cố định trên mọi budget.

Nên phân biệt rõ. Tuning riêng từng budget có thể cho kết quả tốt nhất nhưng tốn compute và tạo thêm variance từ model selection. Fixed recipe phản ánh cách triển khai đơn giản hơn nhưng có thể không tối ưu ở mọi budget.

Đối với transfer learning, learning rate cho backbone và head thường khác nhau. Ví dụ, backbone dùng learning rate nhỏ hơn head. Phải ghi layer-wise learning rates, weight decay, warmup, scheduler, batch size, epochs và early stopping.

### 11.1. Tuning budget công bằng

Cho mỗi phương pháp cùng số trial hoặc cùng compute budget tuning. Không tune pretrained model hàng trăm cấu hình nhưng chỉ chạy một cấu hình scratch. Ghi rõ search space, số trials và validation metric.

## 12. PyTorch: tạo nested stratified label budgets

Ví dụ sau dùng nhãn classification một chiều và tạo một thứ tự lấy mẫu theo class. Các budget nhỏ là prefix của budget lớn, do đó tập con lồng nhau. Hàm nhận chỉ số train đã được tách khỏi validation/test.

~~~python
import numpy as np


def nested_stratified_indices(
    train_indices,
    labels,
    budgets,
    seed=42,
    min_per_class=1,
):
    train_indices = np.asarray(train_indices, dtype=np.int64)
    labels = np.asarray(labels)
    budgets = sorted(set(int(n) for n in budgets))

    if labels.ndim != 1:
        raise ValueError("labels phải là vector một chiều")
    if train_indices.size == 0:
        raise ValueError("train_indices không được rỗng")
    if train_indices.min() < 0 or train_indices.max() >= len(labels):
        raise ValueError("train_indices nằm ngoài miền labels")
    if not budgets or budgets[0] < 1:
        raise ValueError("budgets phải là các số nguyên dương")
    if budgets[-1] > len(train_indices):
        raise ValueError("budget vượt quá số mẫu train")
    if len(np.unique(train_indices)) != len(train_indices):
        raise ValueError("train_indices có phần tử trùng")
    if min_per_class < 0:
        raise ValueError("min_per_class không được âm")

    rng = np.random.default_rng(seed)
    classes = np.unique(labels[train_indices])
    per_class = {}
    for class_id in classes:
        members = train_indices[labels[train_indices] == class_id].copy()
        rng.shuffle(members)
        per_class[class_id] = members

    # Interleave theo class proportions để các prefix gần giữ tỷ lệ gốc.
    ordered = []
    positions = {class_id: 0 for class_id in classes}
    total = len(train_indices)
    for step in range(total):
        deficits = []
        for class_id in classes:
            pos = positions[class_id]
            members = per_class[class_id]
            if pos < len(members):
                desired = (step + 1) * len(members) / total
                deficits.append((desired - pos, class_id))
        _, selected_class = max(deficits, key=lambda item: item[0])
        pos = positions[selected_class]
        ordered.append(int(per_class[selected_class][pos]))
        positions[selected_class] += 1

    result = {}
    for budget in budgets:
        selected = np.asarray(ordered[:budget], dtype=np.int64)
        selected_labels = labels[selected]
        counts = {
            class_id: int(np.sum(selected_labels == class_id))
            for class_id in classes
        }
        if any(count < min_per_class for count in counts.values()):
            raise ValueError(
                "budget quá nhỏ để có min_per_class cho mọi class; "
                "hãy giảm min_per_class hoặc điều chỉnh budget"
            )
        result[budget] = selected
    return result
~~~

Interleaving theo quota tỷ lệ giúp các prefix gần giữ class proportions của train split; sai khác do làm tròn vẫn có thể xảy ra ở budget nhỏ. Nếu cần số mẫu tối thiểu/class, dùng min_per_class và chỉ chọn budgets đủ lớn. Hàm này dành cho single-label classification; multilabel cần stratification chuyên biệt.

## 13. PyTorch: tạo DataLoader và huấn luyện head

Giả sử dataset hỗ trợ index toàn cục và trả về cặp input/label. DataLoader cho từng budget có thể dùng Subset:

~~~python
from torch.utils.data import DataLoader, Subset


def make_budget_loader(dataset, selected_indices, batch_size, shuffle=True):
    subset = Subset(dataset, selected_indices.tolist())
    return DataLoader(
        subset,
        batch_size=batch_size,
        shuffle=shuffle,
        drop_last=False,
        num_workers=4,
        pin_memory=True,
    )
~~~

Frozen feature extraction: đặt encoder ở eval mode và tắt gradient:

~~~python
import torch


def extract_frozen_features(encoder, images):
    encoder.eval()
    with torch.no_grad():
        features = encoder(images)
    return features
~~~

Nếu backbone có BatchNorm/Dropout, eval mode giữ running statistics và tắt stochastic dropout. Khi partial/full fine-tuning, cần quyết định rõ BatchNorm statistics có được cập nhật hay không; quyết định này là một phần của recipe và phải giữ nhất quán.

### 13.1. Training step tổng quát

~~~python
import torch
import torch.nn.functional as F


def classification_train_step(model, batch, optimizer, device):
    model.train()
    images, labels = batch
    images = images.to(device, non_blocking=True)
    labels = labels.to(device, non_blocking=True)

    optimizer.zero_grad(set_to_none=True)
    logits = model(images)
    loss = F.cross_entropy(logits, labels)
    loss.backward()
    optimizer.step()
    return loss.detach()
~~~

Đối với frozen encoder, wrapper model nên bảo đảm chỉ head có requires_grad=True. Vì model.train() chuyển mọi module sang train mode, nếu encoder có BatchNorm/Dropout thì cần đặt encoder.eval() sau model.train() cho mỗi epoch/step hoặc quản lý mode bằng wrapper chuyên biệt. Đối với partial/full fine-tuning, optimizer chỉ nhận đúng các tham số trainable. Không dùng test set trong training loop hoặc early stopping.

## 14. Tổng hợp metrics và learning curve

Sau mỗi run, lưu một record gồm:

- method: linear probe, partial fine-tune, full fine-tune hoặc scratch.
- label_budget: số mẫu và tỷ lệ.
- subset_seed, model_seed và split_id.
- primary_metric và secondary_metrics.
- best_epoch/checkpoint selection rule.
- trainable_parameters, optimizer_steps và training_time.
- peak_memory và inference_latency nếu cần.

Ví dụ bảng kết quả:

| Method | 1% labels | 5% labels | 10% labels | 25% labels | 100% labels |
|---|---:|---:|---:|---:|---:|
| Frozen linear probe | … | … | … | … | … |
| Partial fine-tune | … | … | … | … | … |
| Full fine-tune | … | … | … | … | … |
| Scratch | … | … | … | … | … |

Không điền số liệu minh họa thành kết quả thực nghiệm. Chỉ đưa kết quả đã chạy với protocol đã công bố.

### 14.1. AULC bằng trapezoidal rule

~~~python
import numpy as np


def normalized_aulc(label_budgets, metric_values):
    budgets = np.asarray(label_budgets, dtype=np.float64)
    values = np.asarray(metric_values, dtype=np.float64)

    if budgets.ndim != 1 or values.ndim != 1:
        raise ValueError("inputs phải là vector một chiều")
    if len(budgets) != len(values) or len(budgets) < 2:
        raise ValueError("cần ít nhất hai điểm budget tương ứng")
    if np.any(budgets <= 0) or np.any(np.diff(budgets) <= 0):
        raise ValueError("budgets phải dương và tăng nghiêm ngặt")
    if not np.isfinite(values).all():
        raise ValueError("metric values chứa NaN hoặc Inf")

    x = np.log(budgets)
    area = np.trapz(values, x)
    return float(area / (x[-1] - x[0]))
~~~

Hàm trả trung bình diện tích theo log-budget interval. Chỉ so sánh AULC nếu cùng endpoints, cùng metric direction và cùng quy tắc nội suy. Với metric thấp hơn là tốt hơn, có thể đổi thành negative error trước khi tính hoặc báo AULC error riêng.

## 15. Phân tích độ bất định

Nguồn biến thiên gồm:

- Subset seed: mẫu nào được gán nhãn trong budget.
- Initialization/model seed: tham số khởi tạo và stochastic training.
- Data split/group split: phân vùng train/validation/test.
- Evaluation sampling: nếu metric dùng sampled candidates hoặc generated examples.

Để phân tích lợi ích transfer:

1. Dùng cùng subset seeds cho transfer và scratch.
2. Nếu có thể, dùng cùng test examples và paired evaluation.
3. Lặp đủ số seeds để quan sát biến thiên; số lần chạy phụ thuộc compute và độ biến động.
4. Báo mean, standard deviation và confidence interval với phương pháp tính được nêu.
5. Với so sánh nhiều budgets/methods, tránh diễn giải một khác biệt nhỏ đơn lẻ như bằng chứng chắc chắn.

Bootstrap trên test examples đo sampling uncertainty của test set; chạy nhiều training seeds đo thêm training variability. Hai loại uncertainty khác nhau và không nên đánh đồng.

## 16. Đọc kết quả và ra quyết định

### 16.1. Transfer tốt ở ít nhãn nhưng không ở nhiều nhãn

Điều này có thể xảy ra khi pretrained representation cung cấp prior hữu ích, nhưng scratch/full fine-tuning bắt kịp khi có đủ nhãn. Đây vẫn là lợi ích thực tế nếu ứng dụng bị giới hạn annotation.

### 16.2. Frozen tốt hơn full fine-tuning ở budget thấp

Full fine-tuning có nhiều tham số tự do và dễ overfit. Có thể thử partial fine-tuning, regularization mạnh hơn, backbone learning rate nhỏ hơn hoặc augmentation phù hợp. Không tự động kết luận checkpoint pretrained kém.

### 16.3. Scratch bắt kịp ở budget cao

Đây là kết quả có thể mong đợi: lợi ích transfer thường giảm khi nhãn đích đủ lớn. Cần báo cả vùng low-label và high-label thay vì chỉ một mức.

### 16.4. Negative transfer

Nếu pretrained model kém hơn scratch ở một số budgets, có thể do source-target domain mismatch, pretraining objective không phù hợp, normalization sai hoặc fine-tuning recipe chưa phù hợp. Kiểm tra feature quality, per-class results và frozen probe trước khi kết luận.

### 16.5. Chất lượng so với chi phí

Một phương pháp có thể đạt metric cao hơn nhưng cần nhiều GPU hours, memory hoặc thời gian tuning. Báo:

- Chất lượng tại từng label budget.
- Training/adaptation time.
- Số tham số trainable và optimizer state.
- Inference latency/throughput.
- Chi phí annotation đã tiết kiệm nếu có thể ước lượng.

## 17. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ đánh giá 100% labels | Không thấy label efficiency | Tạo learning curve nhiều budgets |
| Mỗi budget dùng tập con ngẫu nhiên khác hẳn | Khác biệt do sample composition | Dùng nested subsets và lặp seeds |
| Budget nhỏ bỏ mất class hiếm | Metric không đại diện | Stratify hoặc báo class coverage |
| Chia ngẫu nhiên theo sample khi có group | Leakage giữa cùng subject/device | Group split trước khi sampling |
| Random split dữ liệu temporal | Dùng thông tin tương lai | Time-based split |
| Pretraining corpus trùng test | Kết quả transfer quá lạc quan | Kiểm tra overlap/near-duplicates và công bố giới hạn |
| Scratch baseline không được tune | So sánh thiên lệch | Tuning budget và compute tương đương |
| Validation/test thay đổi theo budget | Metric không so sánh trực tiếp | Giữ nguyên held-out sets |
| Dùng test để early stop | Leakage | Chọn checkpoint bằng validation |
| Chỉ báo mean không có uncertainty | Che khuất độ biến động | Nhiều seeds và CI |
| So AULC trên endpoints khác nhau | Chỉ số tổng hợp không công bằng | Cố định budget range |
| Không báo trainable parameters | Không hiểu trade-off fine-tuning | Báo số tham số và compute |
| Gọi relative improvement khi baseline gần 0 | Phần trăm mất ý nghĩa | Báo absolute delta và giải thích denominator |

## 18. Bài tập tự kiểm tra

### Bài 1 — Tạo label budgets

Một dataset có 20.000 mẫu train có nhãn. Bạn muốn đo hiệu quả ở 1%, 5%, 10%, 25% và 100%.

1. Tính số mẫu ở mỗi budget.
2. Vì sao nên dùng nested subsets?
3. Với 20 classes cân bằng, budget 1% có trung bình bao nhiêu mẫu/class?

### Bài 2 — Chọn chiến lược transfer

Bạn có pretrained encoder và chỉ 300 nhãn đích.

1. Nêu ưu/nhược điểm của linear probe.
2. Khi nào partial fine-tuning có thể hữu ích?
3. Vì sao cần so với full fine-tuning và scratch?

### Bài 3 — Paired comparison

Transfer và scratch được chạy trên cùng ba subset seeds, cùng test set. Chênh lệch macro-F1 theo từng seed là +0,04, +0,01 và +0,03.

1. Tính mean improvement.
2. Vì sao paired seeds hữu ích?
3. Ba runs có đủ để kết luận chắc chắn không? Cần báo thêm gì?

### Bài 4 — Label saving

Transfer cần 500 labels để đạt target macro-F1 0,85; scratch cần 2.000 labels.

1. Tính label saving.
2. Diễn giải kết quả.
3. Nếu scratch không đạt target trong budget tối đa, nên báo thế nào?

### Bài 5 — AULC

Một method đạt metric 0,60 ở 100 labels, 0,72 ở 1.000 labels và 0,80 ở 10.000 labels.

1. Trục x nào phù hợp nếu budgets trải dài hai bậc độ lớn?
2. Vì sao phải chuẩn hóa AULC theo khoảng log-budget?
3. Có thể so AULC của hai method nếu endpoints khác nhau không?

### Bài 6 — Leakage

Ảnh test không có trong downstream train nhưng có thể đã xuất hiện trong pretraining web corpus.

1. Đây có phải rủi ro cần xem xét không?
2. Cần kiểm tra những loại overlap nào?
3. Nếu không thể xác minh corpus đầy đủ, cần ghi gì?

### Bài 7 — Negative transfer

Ở 5% labels, frozen probe của pretrained model thấp hơn scratch; ở 50%, full fine-tuning cao hơn scratch.

1. Nêu ba giả thuyết giải thích kết quả.
2. Những ablation nào nên thử?
3. Vì sao cần xem per-class/domain metrics?

### Bài 8 — Thiết kế benchmark

Thiết kế thí nghiệm so sánh frozen, partial, full fine-tuning và scratch trên dataset mất cân bằng có nhiều mẫu từ cùng bệnh nhân.

1. Định nghĩa group split và nested label budgets.
2. Chọn primary metric và ít nhất hai secondary metrics.
3. Nêu cách giữ công bằng tuning/training.
4. Nêu cách báo uncertainty, label efficiency và compute.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Các budgets: 200, 1.000, 2.000, 5.000 và 20.000 mẫu. Nested subsets giúp các mức budget tăng thêm dữ liệu từ cùng một thứ tự đã chọn. Với 20 classes cân bằng, 1% tương đương khoảng 10 mẫu/class.

**Bài 2.** Linear probe rẻ, ít overfit nhưng không thích nghi backbone. Partial fine-tuning hữu ích khi representation gần domain đích nhưng cần điều chỉnh một phần. Full fine-tuning và scratch giúp đo mức thích nghi tối đa và lợi ích thật từ pretraining.

**Bài 3.** Mean improvement là \((0,04+0,01+0,03)/3\approx0,0267\). Paired seeds giảm nhiễu do khác subset. Ba runs còn ít; báo SD/CI, thêm seeds và kiểm tra per-class.

**Bài 4.** Saving \(=1-500/2000=0,75=75\%\). Transfer dùng ít hơn 75% labels để đạt cùng target. Nếu scratch chưa đạt, báo chưa đạt trong budget đã thử, không ngoại suy một con số chính xác.

**Bài 5.** Dùng log số lượng labels để thể hiện các bậc độ lớn. Chuẩn hóa giúp diện tích không phụ thuộc đơn vị/khoảng log trục x. Không so AULC nếu endpoints hoặc quy tắc nội suy khác nhau.

**Bài 6.** Có, pretraining overlap/near-duplicate có thể khiến representation đã ghi nhớ test. Kiểm tra exact/near duplicates, metadata, source URL/time và corpus filtering. Nếu corpus không thể audit đầy đủ, nêu rõ giới hạn thay vì khẳng định không overlap.

**Bài 7.** Có thể do domain mismatch, frozen features chưa phù hợp, normalization sai, hoặc full fine-tuning cần nhãn để thích nghi. Thử partial fine-tuning, learning rate/normalization/augmentation, linear probe theo layer. Per-class/domain metrics giúp thấy lợi ích chỉ xuất hiện ở một nhóm.

**Bài 8.** Chia patient groups trước, giữ toàn bộ bệnh nhân ở một split; nested budgets lấy mẫu trong train groups và giữ class coverage. Primary metric có thể macro-F1 hoặc AUCPR tùy mục tiêu; secondary balanced accuracy/per-class recall/calibration. Dùng cùng subset IDs, validation/test, tuning budget và checkpoint rule; lặp seeds, báo CI, AULC/label saving, trainable params, GPU time và latency.

</details>

## 19. Checklist trước khi kết luận transfer learning hiệu quả

- [ ] Đã xác định đơn vị label budget và báo cả tỷ lệ lẫn số mẫu tuyệt đối.
- [ ] Có nhiều budgets từ low-label đến full-label.
- [ ] Các budgets dùng nested subsets và nhiều subset seeds.
- [ ] Stratification/group/time split phù hợp cấu trúc dữ liệu.
- [ ] Validation/test cố định và test không tham gia model selection.
- [ ] Đã kiểm tra hoặc nêu giới hạn về overlap với pretraining corpus.
- [ ] Có frozen/linear probe, partial/full fine-tuning và scratch baseline phù hợp.
- [ ] Tuning budget, compute và checkpoint selection được công bố.
- [ ] Primary metric và metric direction được xác định trước.
- [ ] Learning curves có uncertainty/error bars.
- [ ] Báo absolute improvement, label saving hoặc AULC với định nghĩa rõ.
- [ ] Phân tích per-class/group/domain khi cần.
- [ ] Báo trainable parameters, adaptation time, memory và inference cost.
- [ ] Không ngoại suy target performance ngoài label budgets đã quan sát.

**Kết luận:** Lợi ích của transfer learning cần được đo trên toàn bộ đường cong số lượng nhãn, không chỉ ở full-data setting. Nested label budgets, held-out splits, scratch baselines, tuning công bằng và nhiều seeds giúp tách tác động của pretraining khỏi biến thiên do lấy mẫu. Báo cả quality gain, số nhãn tiết kiệm, uncertainty và chi phí thích nghi để xác định transfer learning có thực sự phù hợp với điều kiện triển khai hay không.
