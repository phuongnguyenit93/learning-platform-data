# Thiết kế batch khi bộ dữ liệu thiếu nhãn cho một số nhiệm vụ

Trong module **AI_DEEP_LEARNING**, học đa nhiệm (multi-task learning — MTL) huấn luyện một mô hình dùng chung biểu diễn để giải quyết nhiều nhiệm vụ liên quan. Một mẫu dữ liệu có thể mang nhãn cho phân loại, hồi quy, phát hiện vật thể, phân đoạn ảnh hoặc dự đoán thuộc tính; tuy nhiên, trong dữ liệu thực tế, không phải mẫu nào cũng được gán nhãn cho mọi nhiệm vụ. Ví dụ, một ảnh có thể có nhãn lớp nhưng không có bounding boxes; một hồ sơ khách hàng có thể có nhãn churn nhưng thiếu nhãn giá trị vòng đời; một bản ghi âm có transcript nhưng không có nhãn người nói.

Khi tạo batch, ta phải biểu diễn rõ nhiệm vụ nào có nhãn ở từng mẫu. **Label mask** cho biết quan sát nào hợp lệ; **task-aware sampling** giúp batch có đủ dữ liệu cho các nhiệm vụ; **masked loss** chỉ tính sai số trên nhãn thực sự có sẵn. Nếu một nhiệm vụ không có nhãn trong batch, loss của nhiệm vụ đó phải được bỏ qua trong bước cập nhật tương ứng. Gán loss bằng 0 rồi đưa nó vào phép trung bình chung có thể vô tình làm giảm trọng số của những nhiệm vụ đang có nhãn.

Bài học thuộc chương **Học đa nhiệm** trình bày schema dữ liệu thiếu nhãn, mask ở cấp sample/task/element, cách tổ chức batch, chiến lược lấy mẫu, chuẩn hóa loss theo số quan sát, xử lý batch thiếu một nhiệm vụ, gradient accumulation và distributed training. Các ví dụ PyTorch minh họa dataset/collate function, masked classification/regression losses, segmentation masks và training loop. Phần đánh giá tập trung vào coverage theo nhiệm vụ, missingness mechanism, sampling bias, calibration và benchmark có kiểm soát.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao dữ liệu multi-task thường thiếu nhãn không đồng đều giữa các nhiệm vụ.
2. Phân biệt nhãn âm hợp lệ với nhãn bị thiếu.
3. Thiết kế schema lưu nhãn và mask theo từng nhiệm vụ.
4. Phân biệt mask ở cấp sample, task, element và pixel.
5. Tạo batch chứa các mẫu có tập nhãn khác nhau.
6. Viết collate function để biểu diễn missing labels an toàn.
7. Tính masked loss chỉ trên quan sát hợp lệ.
8. Chuẩn hóa loss theo số sample hoặc số element có nhãn.
9. Xử lý batch không có nhãn cho một hoặc nhiều nhiệm vụ.
10. So sánh random batching, task-aware sampling và stratified batching.
11. Giảm nguy cơ một nhiệm vụ hiếm bị bỏ đói trong quá trình huấn luyện.
12. Hiểu tác động của oversampling và sampling weights lên objective.
13. Phân biệt MCAR, MAR và MNAR trong missing-label patterns.
14. Xử lý gradient accumulation và distributed training khi số nhãn hợp lệ khác nhau.
15. Kết hợp task weighting với missing-label masks đúng cách.
16. Đánh giá riêng từng nhiệm vụ, coverage và độ ổn định.
17. Tránh leakage khi chia dữ liệu và lấy mẫu.
18. Thiết kế benchmark cho các chiến lược batch trên dữ liệu thiếu nhãn.

## 2. Bài toán học đa nhiệm với nhãn không đầy đủ

Giả sử mỗi sample x_i có thể có nhãn cho T nhiệm vụ:

\[
y_i=(y_i^{(1)},y_i^{(2)},\ldots,y_i^{(T)}).
\]

Trong dữ liệu đầy đủ, mọi thành phần y_i^(t) đều có giá trị. Trong dữ liệu thiếu nhãn, một số thành phần không tồn tại hoặc chưa được gán. Ta biểu diễn trạng thái có/không có nhãn bằng mask:

\[
m_i^{(t)}=
\begin{cases}
1,&\text{nếu sample }i\text{ có nhãn hợp lệ cho task }t,\\
0,&\text{nếu nhãn task }t\text{ bị thiếu.}
\end{cases}
\]

Mask cho biết có thể tính loss hay không. Nó không phải target của nhiệm vụ và không được nhầm với nhãn âm.

### 2.1. Ví dụ bảng dữ liệu

Một bộ dữ liệu ảnh có ba nhiệm vụ: phân loại loại phương tiện, dự đoán góc nhìn và phân đoạn vùng xe.

| Sample | Class label | Angle label | Segmentation mask |
|---|---|---|---|
| A | Có | Có | Có |
| B | Có | Thiếu | Thiếu |
| C | Thiếu | Có | Có |
| D | Có | Thiếu | Có |
| E | Thiếu | Thiếu | Có |

Mỗi sample vẫn có thể dùng để huấn luyện những task có nhãn. Không cần loại bỏ sample B chỉ vì nó thiếu góc nhìn và segmentation.

### 2.2. Vì sao nhãn thiếu là phổ biến?

- Các nhiệm vụ cần quy trình gán nhãn khác nhau.
- Một loại nhãn đắt hơn hoặc cần chuyên gia.
- Nhãn được thu thập ở các thời điểm khác nhau.
- Một số nguồn dữ liệu chỉ hỗ trợ một vài nhiệm vụ.
- Nhãn có thể bị thiếu do lỗi cảm biến hoặc quy trình ingestion.
- Một số nhãn chỉ được xác minh khi có điều kiện đặc biệt.

Thiết kế batch cần tận dụng các nhãn có sẵn mà không tạo ra target giả.

## 3. Nhãn thiếu khác nhãn âm

Đây là phân biệt bắt buộc. Với bài toán binary classification:
- Nhãn 0 có nghĩa là đã quan sát và xác nhận mẫu thuộc lớp âm.
- Nhãn thiếu có nghĩa là không biết mẫu thuộc lớp nào.

Không được thay nhãn thiếu bằng 0 nếu 0 là một target hợp lệ.

Tương tự:
- Regression target bằng 0 có thể là giá trị thực.
- Segmentation pixel có class 0 có thể là background hợp lệ.
- Multi-label target bằng 0 nghĩa là nhãn đã xác nhận không có thuộc tính.
- Giá trị null/unknown nghĩa là không có thông tin nhãn.

### 3.1. Sentinel values

Có thể dùng một sentinel như -1 hoặc -100 trong tensor target để biểu diễn thiếu nhãn, nhưng chỉ an toàn nếu loss function biết bỏ qua sentinel đó. Một cách rõ ràng hơn là lưu target và boolean mask riêng.

Với regression, dùng NaN làm sentinel có thể thuận tiện khi lưu dữ liệu, nhưng không nên tính loss rồi nhân NaN với mask 0 vì NaN vẫn có thể lan truyền. Hãy chọn các phần tử hợp lệ trước khi gọi loss.

### 3.2. Không suy ra nhãn thiếu từ nhãn khác

Nếu sample có class label nhưng thiếu attribute label, không tự suy ra attribute từ class trừ khi có quy tắc dữ liệu được xác minh và được xem là nhãn hợp lệ. Suy diễn không kiểm chứng có thể tạo noisy supervision.

## 4. Schema cho multi-task labels

Một schema dễ kiểm tra lưu input, targets và masks tách biệt. Ví dụ với T nhiệm vụ:

\[
Y=\{Y^{(1)},Y^{(2)},\ldots,Y^{(T)}\},
\qquad
M=\{M^{(1)},M^{(2)},\ldots,M^{(T)}\}.
\]

Mỗi target có thể có dtype và shape riêng. Mỗi mask xác định phần tử nào có target.

Ví dụ:
- Classification: target shape (N,), mask shape (N,).
- Regression với D outputs: target shape (N,D), mask có thể (N,) nếu cả vector có/không, hoặc (N,D) nếu từng chiều thiếu độc lập.
- Segmentation: target shape (N,H,W), mask pixel shape (N,H,W) hoặc ignore_index.
- Multi-label classification: target shape (N,C), mask shape (N,C).

### 4.1. Task-level availability

Một sample có thể có hoặc không có toàn bộ target của một task. Khi đó một boolean cho mỗi sample/task là đủ.

### 4.2. Element-level availability

Nếu một task có nhiều chiều target nhưng chỉ một số chiều được quan sát, mask cần có cùng shape với target. Ví dụ sensor ghi được nhiệt độ nhưng không ghi độ ẩm.

### 4.3. Pixel-level availability

Trong segmentation, một ảnh có thể chỉ được annotate một vùng hoặc có vùng ignore. Mask cần áp dụng ở cấp pixel, không chỉ cấp ảnh. Nếu dùng ignore_index, phải bảo đảm class ID đó không trùng một lớp thật.

## 5. Ma trận availability và coverage

Có thể hình dung label mask dưới dạng ma trận M kích thước N×T:

\[
M_{it}\in\{0,1\}.
\]

Tổng số nhãn quan sát của task t:

\[
n_t=\sum_{i=1}^{N}M_{it}.
\]

Coverage của task t:

\[
c_t=\frac{n_t}{N}.
\]

Coverage cho biết tỷ lệ sample có nhãn cho từng task. Nó không cho biết nhãn phân bố đều theo class, domain hoặc subgroup hay không.

### 5.1. Co-occurrence giữa tasks

Hai nhiệm vụ có thể thường xuất hiện cùng nhau hoặc hiếm khi cùng có nhãn. Ma trận co-occurrence:

\[
C_{ab}=\sum_i M_{ia}M_{ib}
\]

cho biết số sample có nhãn đồng thời cho task a và b.

Ma trận này hữu ích để nhận biết các task gần như không có sample chung. Nếu hai task không bao giờ cùng có nhãn, shared representation vẫn có thể học từ từng task nhưng gradient interaction chỉ xảy ra qua shared parameters ở các batch khác nhau.

### 5.2. Coverage theo subgroup

Coverage toàn cục có thể che giấu việc một subgroup gần như không có nhãn. Cần phân tích theo:
- Class.
- Site hoặc nguồn thu thập.
- Thiết bị/cảm biến.
- Khoảng thời gian.
- Nhóm người dùng hoặc điều kiện đo lường phù hợp với chính sách dữ liệu.

Nếu task chỉ được gán nhãn cho một domain, model có thể học shortcut domain thay vì đặc trưng tổng quát.

## 6. Thiết kế batch: nguyên tắc cốt lõi

Một batch multi-task không yêu cầu mọi sample có đủ mọi labels. Nó cần:
1. Input tensors có thể được ghép thành batch.
2. Targets được lưu theo task.
3. Masks phản ánh chính xác nhãn có sẵn.
4. Loss chỉ tính trên phần tử hợp lệ.
5. Task không có quan sát trong batch không đóng góp gradient.
6. Batch sampler không vô tình loại bỏ task hiếm trong cả epoch.

Sơ đồ xử lý:

```mermaid
flowchart TD
    A["Dataset samples with partial labels"] --> B["Collate inputs, targets and masks"]
    B --> C["Shared encoder"]
    C --> D["Task-specific heads"]
    D --> E["Apply each task mask"]
    E --> F["Compute loss over observed labels"]
    F --> G["Combine active task losses"]
    G --> H["Backpropagate and update"]
```

### 6.1. Batch không cần đồng nhất về label pattern

Nếu sample A có task 1 và 2, sample B chỉ có task 2, sample C có task 1 và 3, cả ba vẫn có thể cùng batch. Mask cho biết mỗi head được giám sát bởi những sample nào.

### 6.2. Khi nào cần task-aware batching?

Nếu task hiếm có rất ít nhãn, random batching có thể tạo nhiều batch không có nhãn cho task đó. Task-aware sampling có thể tăng xác suất xuất hiện các sample mang nhãn hiếm, nhưng phải kiểm soát việc lặp lại sample và sampling bias.

## 7. Random batching

Random batching xáo trộn samples rồi chia thành minibatches. Đây là baseline đơn giản và thường giữ phân phối sample gần với train dataset.

Ưu điểm:
- Dễ triển khai.
- Ít thay đổi phân phối sample.
- Không cần xây sampler phức tạp.
- Phù hợp khi coverage của các task đủ cao.

Hạn chế:
- Task hiếm có thể vắng trong nhiều batch.
- Một batch có thể không có quan sát cho task cụ thể.
- Gradient theo task xuất hiện không đều.
- Các batch liên tiếp có thể có task composition khác nhau lớn.

### 7.1. Xác suất batch không có nhãn

Nếu một task có xác suất q để một sample mang nhãn và batch có B samples, dưới giả định độc lập, xác suất batch không có nhãn cho task đó là:

\[
P(n_t^{batch}=0)=(1-q)^B.
\]

Ví dụ q=0.05 và B=16 thì xác suất batch không có nhãn vẫn đáng kể. Công thức chỉ là xấp xỉ nếu samples được lấy không hoàn lại hoặc có cấu trúc phụ thuộc.

### 7.2. Không coi batch thiếu task là lỗi

Batch không có nhãn cho task t không phải dữ liệu lỗi nếu mask đúng. Ta bỏ qua loss task đó trong batch. Vấn đề chỉ xuất hiện nếu task bị thiếu trong quá nhiều bước hoặc toàn bộ training schedule.

## 8. Task-aware batch composition

Task-aware batching thiết kế batch dựa trên label availability để đảm bảo nhiều task có đủ quan sát.

Các cách thường dùng:
- Stratify theo pattern nhãn.
- Lấy mẫu từ từng task-specific pool.
- Tạo batch bằng hợp của các sample pools.
- Duy trì quota tối thiểu cho task hiếm.
- Luân phiên task focus giữa các batches.
- Dùng weighted sampling theo availability.

### 8.1. Stratify theo label pattern

Mỗi sample có một availability vector, ví dụ [1,0,1]. Có thể nhóm samples theo pattern này rồi lấy mẫu từ các nhóm để batch có coverage đa dạng.

Hạn chế là số pattern tối đa là 2^T. Với nhiều task, số pattern có thể rất lớn và nhiều pattern có ít samples. Có thể gom nhóm theo task hiếm hoặc dùng sampler heuristic.

### 8.2. Task-specific pools

Tạo pool cho từng task gồm các indices có nhãn task đó. Khi tạo batch, chọn một số samples từ mỗi pool rồi lấy hợp các indices, loại duplicates và bổ sung samples ngẫu nhiên tới batch size.

Nếu một sample xuất hiện trong nhiều task pools, cần tránh đếm trùng trong batch hoặc xác định rõ cách cho phép sample đó có trọng số lớn hơn.

### 8.3. Task quota

Đặt quota tối thiểu q_t cho số sample có nhãn task t trong batch. Bài toán có thể khó nếu quota của nhiều task xung đột hoặc sample pools nhỏ. Khi không thể thỏa mọi quota, ưu tiên theo lịch hoặc tối ưu coverage tổng thể.

### 8.4. Không tạo batch bằng cách nhân bản quá mức

Oversampling task hiếm có thể làm model nhìn lặp lại một vài samples. Cần theo dõi unique sample count, số lần xuất hiện mỗi epoch và overfitting theo task.

## 9. Task-specific samplers và lịch lấy mẫu

Một chiến lược khác là mỗi bước chọn task focus rồi lấy batch từ pool của task đó. Shared encoder được cập nhật từ một task tại một thời điểm hoặc từ một số task cùng lúc.

Ưu điểm:
- Task hiếm có cơ hội được tối ưu thường xuyên.
- Dễ kiểm soát số optimizer updates theo task.
- Có thể dùng batch lớn hơn cho task cụ thể.

Hạn chế:
- Gradient giữa tasks ít được kết hợp trong cùng step.
- Task schedule ảnh hưởng thứ tự cập nhật shared representation.
- Task-specific batches có thể làm BatchNorm/optimizer statistics thay đổi theo task.
- Task sampling có thể thay đổi objective nếu không hiệu chỉnh.

### 9.1. Round-robin

Round-robin luân phiên task theo lịch cố định. Ví dụ task A, B, C rồi lặp lại. Cách này đơn giản nhưng có thể lãng phí nếu một task có ít samples hoặc thời gian gán nhãn khác nhau.

### 9.2. Proportional sampling

Chọn task với xác suất tỷ lệ số samples có nhãn. Cách này phản ánh abundance nhưng có thể khiến task hiếm ít được học.

### 9.3. Temperature-based task sampling

Có thể điều chỉnh phân phối lấy task bằng temperature để tăng xác suất task hiếm. Phải ghi rõ sampling distribution và kiểm tra hiệu năng từng task; không tự động xem đây là weighting tối ưu.

## 10. Masked loss: công thức tổng quát

Với task t, per-sample loss là ell_i^(t), mask là m_i^(t). Masked mean loss:

\[
\mathcal{L}_t
=
\frac{
\sum_{i=1}^{B}m_i^{(t)}\ell_i^{(t)}
}{
\max(1,\sum_{i=1}^{B}m_i^{(t)})
}.
\]

Nếu task không có nhãn trong batch, mẫu số dùng max(1,0) để tránh chia cho 0, nhưng trong code nên đánh dấu task inactive và bỏ nó khỏi tổng loss.

Tổng objective có thể viết:

\[
\mathcal{L}
=
\sum_{t=1}^{T}\lambda_t\mathcal{L}_t,
\]

chỉ cộng các task có ít nhất một quan sát hợp lệ. Lambda_t là task weight được chọn theo mục tiêu.

### 10.1. Per-task mean khác global labeled mean

Per-task mean cho mỗi task một loss trung bình trên nhãn quan sát của task đó. Global labeled mean có thể gộp tất cả labels rồi chia theo tổng số labels. Hai objective khác nhau khi task có coverage khác nhau.

### 10.2. Per-sample hay per-element normalization?

Với regression vector, có thể:
- Tính mean trên tất cả observed elements.
- Tính loss trung bình trong từng sample rồi trung bình trên samples có ít nhất một target.

Hai cách khác nhau nếu số chiều quan sát thay đổi theo sample. Hãy chọn cách phù hợp đơn vị đánh giá và báo rõ.

### 10.3. Loss weight không thay thế mask

Task weight lambda_t cân bằng độ quan trọng hoặc scale loss. Mask xác định nhãn có tồn tại hay không. Không dùng lambda_t=0 để biểu diễn missing label vì việc thiếu nhãn có thể thay đổi theo sample và batch.

## 11. Classification task với missing labels

Với classification, target y có shape (B,) và mask m có shape (B,). Chỉ các sample có mask=True được đưa vào cross-entropy.

```python
import torch
import torch.nn.functional as F

def masked_cross_entropy(logits, targets, mask):
    mask = mask.bool()

    if not mask.any():
        return None

    valid_logits = logits[mask]
    valid_targets = targets[mask].long()

    return F.cross_entropy(
        valid_logits,
        valid_targets,
        reduction="mean",
    )
```

Hàm trả về None khi batch không có nhãn hợp lệ cho task. Training loop sẽ bỏ qua task đó. Không trả về scalar zero rồi đưa vào phép trung bình trên tất cả tasks.

### 11.1. Sentinel labels

Nếu targets dùng -1 cho missing, mask vẫn nên được lưu rõ. Không cần dựa vào sentinel nếu pipeline đã có boolean mask. Khi dùng ignore_index của cross_entropy, kiểm tra denominator và reduction semantics phù hợp với mục tiêu.

### 11.2. Class weights

Nếu dùng class weights cho imbalance, chỉ tính trên observed labels. Class weights phải được ước lượng từ training labels của task tương ứng, không từ validation/test. Nếu class không xuất hiện trong train, xử lý riêng thay vì tạo weight vô hạn.

## 12. Regression task với missing elements

Với regression output có D dimensions, prediction và target thường có shape (B,D). Mask có thể cùng shape để biểu diễn missingness từng chiều.

```python
def masked_mse(prediction, target, mask):
    mask = mask.bool()

    if mask.ndim == 1 and prediction.ndim > 1:
        mask = mask.view(
            mask.shape[0],
            *([1] * (prediction.ndim - 1)),
        ).expand_as(prediction)

    if not mask.any():
        return None

    valid_prediction = prediction[mask]
    valid_target = target[mask]

    return F.mse_loss(
        valid_prediction,
        valid_target,
        reduction="mean",
    )
```

Boolean indexing chọn các elements có target hợp lệ. Cách này tránh vấn đề NaN nhân với 0 vẫn cho NaN.

### 12.1. Sample-level regression mask

Nếu cả vector target luôn cùng có hoặc cùng thiếu, mask có shape (B,) có thể mở rộng sang các dimensions. Cần xác định rõ mask semantics để không broadcast nhầm.

### 12.2. Feature-wise scaling

Regression targets có scale khác nhau. Fit scaler riêng theo task/target dimensions trên observed training labels. Không tính mean/std bằng cách điền missing values thành 0.

### 12.3. Heterogeneous missingness

Nếu một sample có 2/5 regression targets, loss mean trên observed dimensions của sample có thể hợp lý. Nếu mỗi dimension có ý nghĩa và trọng số riêng, có thể tính mean theo từng dimension rồi tổng hợp với weights. Cần báo cách chuẩn hóa.

## 13. Multi-label classification và segmentation

### 13.1. Multi-label classification

Một sample có thể có một số labels được xác nhận, một số labels chưa biết. Target shape (B,C), mask cùng shape. BCE chỉ tính trên các class labels quan sát.

```python
def masked_bce_with_logits(logits, targets, mask):
    mask = mask.bool()

    if not mask.any():
        return None

    valid_logits = logits[mask]
    valid_targets = targets[mask].float()
    return F.binary_cross_entropy_with_logits(
        valid_logits,
        valid_targets,
        reduction="mean",
    )
```

Không coi class chưa được annotate là negative. Đây là lỗi phổ biến trong multi-label datasets.

### 13.2. Segmentation

Với segmentation, mỗi pixel có thể có label hoặc ignore. Có thể dùng ignore_index trong cross entropy:

```python
def masked_segmentation_loss(logits, target, ignore_index=255):
    # logits: (B, C, H, W), target: (B, H, W)
    valid = target != ignore_index
    if not valid.any():
        return None

    return F.cross_entropy(
        logits,
        target.long(),
        ignore_index=ignore_index,
    )
```

Nếu toàn bộ pixels trong batch đều ignore, kiểm tra reduction và xử lý inactive task rõ ràng. Không để NaN từ phép chia cho số pixel hợp lệ bằng 0.

### 13.3. Region-level labels

Với detection hoặc keypoint tasks, mask có thể xác định sample có annotation hay không; ngoài ra còn có valid flags cho từng object/keypoint. Cần dùng matching/assignment và loss masks phù hợp với task-specific implementation.

## 14. PyTorch: dataset với labels thiếu

Một dataset có thể trả targets và masks trong dictionary. Dưới đây là ví dụ với hai classification tasks và một regression task.

```python
from torch.utils.data import Dataset

class MultiTaskDataset(Dataset):
    def __init__(self, records):
        self.records = records

    def __len__(self):
        return len(self.records)

    def __getitem__(self, index):
        row = self.records[index]

        image = row["image"]

        targets = {
            "species": row.get("species"),
            "age": row.get("age"),
            "condition": row.get("condition"),
        }

        masks = {
            name: value is not None
            for name, value in targets.items()
        }

        return {
            "image": image,
            "targets": targets,
            "masks": masks,
        }
```

Ví dụ giả định None biểu diễn missing. Trong hệ thống thật, cần xác thực target dtype, range, units và nguồn nhãn trước khi đưa vào Dataset.

### 14.1. Collate function

Các targets có thể được chuyển thành tensors với sentinel values, đồng thời tạo boolean masks riêng.

```python
def multitask_collate(samples):
    images = torch.stack([sample["image"] for sample in samples])

    species = torch.tensor([
        sample["targets"]["species"]
        if sample["masks"]["species"] else -1
        for sample in samples
    ], dtype=torch.long)

    age = torch.tensor([
        sample["targets"]["age"]
        if sample["masks"]["age"] else 0.0
        for sample in samples
    ], dtype=torch.float32)

    condition = torch.tensor([
        sample["targets"]["condition"]
        if sample["masks"]["condition"] else -1
        for sample in samples
    ], dtype=torch.long)

    masks = {
        "species": torch.tensor([
            sample["masks"]["species"] for sample in samples
        ], dtype=torch.bool),
        "age": torch.tensor([
            sample["masks"]["age"] for sample in samples
        ], dtype=torch.bool),
        "condition": torch.tensor([
            sample["masks"]["condition"] for sample in samples
        ], dtype=torch.bool),
    }

    targets = {
        "species": species,
        "age": age,
        "condition": condition,
    }

    return images, targets, masks
```

Giá trị điền cho missing targets chỉ là placeholder và không được tính loss. Với regression, 0.0 không mang ý nghĩa missing; mask mới là nguồn chân lý. Nếu target có NaN, nên làm sạch/chuẩn hóa ở bước ingestion và không đưa NaN vào tensor loss.

## 15. PyTorch: shared encoder và task-specific heads

Một kiến trúc multi-task thường dùng shared encoder và nhiều task heads. Mỗi head tạo output cho một nhiệm vụ.

```python
import torch.nn as nn

class MultiTaskModel(nn.Module):
    def __init__(self, input_dim, hidden_dim, num_species, num_conditions):
        super().__init__()

        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )

        self.heads = nn.ModuleDict({
            "species": nn.Linear(hidden_dim, num_species),
            "age": nn.Linear(hidden_dim, 1),
            "condition": nn.Linear(hidden_dim, num_conditions),
        })

    def forward(self, x):
        features = self.encoder(x)
        return {
            "species": self.heads["species"](features),
            "age": self.heads["age"](features).squeeze(-1),
            "condition": self.heads["condition"](features),
        }
```

Ví dụ dùng vector input đã flatten. Với ảnh có thể thay encoder bằng CNN/ViT; với audio dùng temporal encoder; với graph dùng GNN. Task heads có output dimensions và loss riêng.

## 16. PyTorch: kết hợp masked task losses

Hàm sau tính từng task loss và chỉ cộng những task có observed labels.

```python
def multitask_loss(outputs, targets, masks, task_weights):
    task_losses = {}
    total_loss = None

    species_loss = masked_cross_entropy(
        outputs["species"],
        targets["species"],
        masks["species"],
    )
    if species_loss is not None:
        task_losses["species"] = species_loss
        weighted = task_weights["species"] * species_loss
        total_loss = weighted if total_loss is None else total_loss + weighted

    age_loss = masked_mse(
        outputs["age"],
        targets["age"],
        masks["age"],
    )
    if age_loss is not None:
        task_losses["age"] = age_loss
        weighted = task_weights["age"] * age_loss
        total_loss = weighted if total_loss is None else total_loss + weighted

    condition_loss = masked_cross_entropy(
        outputs["condition"],
        targets["condition"],
        masks["condition"],
    )
    if condition_loss is not None:
        task_losses["condition"] = condition_loss
        weighted = task_weights["condition"] * condition_loss
        total_loss = weighted if total_loss is None else total_loss + weighted

    return total_loss, task_losses
```

Nếu mọi task đều không có nhãn trong batch, total_loss là None và optimizer step phải được bỏ qua. Không gọi backward trên None.

### 16.1. Vì sao không average cả tasks vắng nhãn?

Nếu task A có loss 0.4, task B có loss 0.8, task C không có nhãn và được đặt zero, phép average trên ba tasks cho 0.4. Nếu chỉ average hai tasks active, kết quả là 0.6. Việc đưa zero vào denominator làm thay đổi objective dù không có quan sát mới cho task C.

### 16.2. Sum weights hay normalize active weights?

Hai lựa chọn:
- Weighted sum: tổng lambda_t L_t trên tasks active. Đây là cách giữ mỗi task loss theo trọng số cố định; task vắng mặt đơn giản không có gradient ở batch đó.
- Active-weight normalized mean: chia tổng weighted losses cho tổng lambda của tasks active. Cách này giữ scale tổng loss gần ổn định theo số tasks hiện diện nhưng làm trọng số tương đối thay đổi theo batch composition.

Chọn theo mục tiêu tối ưu và dùng nhất quán trong benchmark. Không gọi hai objective này là tương đương.

## 17. Training loop xử lý batch thiếu nhãn

```python
task_weights = {
    "species": 1.0,
    "age": 0.5,
    "condition": 1.0,
}

for images, targets, masks in train_loader:
    images = images.to(device)
    targets = {
        name: value.to(device)
        for name, value in targets.items()
    }
    masks = {
        name: value.to(device)
        for name, value in masks.items()
    }

    outputs = model(images)
    loss, task_losses = multitask_loss(
        outputs,
        targets,
        masks,
        task_weights,
    )

    if loss is None:
        continue

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
```

Training loop này bỏ qua optimizer step nếu batch không có bất kỳ task label nào. Có thể log số batches bị bỏ qua và tỷ lệ active samples theo task. Nếu quá nhiều batches bị bỏ, cần xem lại sampler hoặc dữ liệu.

### 17.1. Log theo task

Ghi riêng:
- Loss của từng task khi active.
- Số samples có nhãn.
- Số elements có nhãn.
- Task weights.
- Số batch bị bỏ qua.
- Gradient norms theo task nếu cần.

Không log task loss vắng mặt như 0 vì dễ bị hiểu nhầm là model đã dự đoán hoàn hảo.

### 17.2. Head không có nhãn

Nếu task t không có labels trong batch, head t không đóng góp gradient qua loss. Shared encoder vẫn được cập nhật bởi các tasks khác. Điều này là hành vi mong đợi.

## 18. Thiết kế sampler theo availability

Có thể xây dựng availability matrix trước khi training. Từ đó, tạo các task-specific index pools và theo dõi coverage.

### 18.1. WeightedRandomSampler

Một cách đơn giản là gán sample weight cao hơn cho samples có nhãn task hiếm. Tuy nhiên, nếu một sample có nhiều task labels, weight cần được thiết kế rõ để không vô tình ưu tiên một tổ hợp task quá mức.

Một heuristic có thể cộng đóng góp nghịch đảo coverage của các tasks mà sample có nhãn. Cách này cần clip weights để tránh một số samples cực hiếm bị lặp quá nhiều.

### 18.2. BatchSampler tùy chỉnh

Custom BatchSampler có thể:
1. Chọn task focus hoặc task set.
2. Lấy indices từ các pools tương ứng.
3. Hợp indices và loại duplicates.
4. Bổ sung random samples.
5. Kiểm tra quota và trả batch.

Khi có nhiều tasks, việc tối ưu batch composition có thể thành bài toán set cover/constraint satisfaction; heuristic là đủ cho nhiều dự án nhưng cần đo kết quả.

### 18.3. Epoch definition

Với oversampling hoặc task-specific sampler, một epoch không nhất thiết là một lần đi qua mỗi sample đúng một lần. Hãy định nghĩa epoch theo số steps hoặc số sample draws và báo rõ.

## 19. Sampling bias và missingness mechanism

Cách nhãn bị thiếu có thể ảnh hưởng tính đại diện của training data.

### 19.1. MCAR

Missing Completely At Random: xác suất thiếu nhãn không phụ thuộc observed hoặc unobserved variables. Đây là giả định mạnh và hiếm khi hoàn toàn đúng trong dữ liệu thực.

### 19.2. MAR

Missing At Random: xác suất thiếu có thể phụ thuộc vào biến đã quan sát. Ví dụ nhãn đắt tiền chỉ được thu thập ở một số site hoặc nhóm thiết bị mà metadata đã ghi nhận.

### 19.3. MNAR

Missing Not At Random: xác suất thiếu phụ thuộc vào giá trị chưa quan sát hoặc chính kết quả cần dự đoán. Ví dụ ca khó có khả năng bị bỏ nhãn cao hơn; các trường hợp nghiêm trọng được chọn để gán nhãn thường xuyên hơn.

### 19.4. Hệ quả

Masked loss tránh dùng target giả, nhưng không tự sửa sampling bias. Nếu labels chỉ có ở một subgroup, model có thể học tốt trên subgroup đó và kém ở phần còn lại.

Cần phân tích coverage theo subgroup, cân nhắc reweighting/selection modeling khi có giả định phù hợp và thu thập thêm labels có chủ đích.

## 20. Oversampling và importance weighting

Oversampling task hiếm thay đổi phân phối samples được nhìn thấy trong training. Điều đó có thể hữu ích để tăng số updates cho task, nhưng cũng thay đổi phân phối input và co-occurrence giữa tasks.

### 20.1. Khi nào reweighting cần thiết?

Nếu mục tiêu là tối ưu kỳ vọng trên phân phối dữ liệu gốc nhưng sampler lấy mẫu theo phân phối q(i) khác p(i), có thể cần importance weights tỷ lệ p(i)/q(i) trong điều kiện sampling support phù hợp.

Trong thực tế, weights lớn có thể tăng variance. Có thể clip hoặc dùng sampling/weighting kết hợp, nhưng phải nêu rõ objective cuối cùng.

### 20.2. Không double-correct

Nếu sampler đã oversample task hiếm và loss còn nhân thêm inverse-frequency weight, task đó có thể bị tăng trọng số hai lần. Hãy xác định một mục tiêu thống kê rõ ràng rồi chọn sampling và loss weighting tương thích.

### 20.3. Theo dõi exposure

Báo:
- Số lần mỗi sample được lấy.
- Số lần mỗi task active.
- Số nhãn unique mỗi task.
- Effective sample size nếu dùng importance weights.
- Train/validation distribution mismatch.

## 21. Gradient accumulation và batch normalization

Khi dùng gradient accumulation, một optimizer update có thể nhận gradients từ nhiều microbatches. Tuy nhiên, loss normalization cần tính đến số observed labels.

### 21.1. Microbatch mean có thể lệch

Nếu microbatch 1 có 2 labels cho task A và microbatch 2 có 20 labels, lấy mean loss từng microbatch rồi cộng hai mean sẽ cho mỗi microbatch trọng số như nhau. Nếu mục tiêu là mean trên tất cả observed labels, cần cộng loss sums rồi chia tổng valid count qua toàn accumulation window.

### 21.2. Accumulation theo task

Có thể lưu numerator và denominator cho từng task trong accumulation window. Với model cần backward từng microbatch để tiết kiệm memory, cần scale loss theo tổng counts đã biết trước hoặc dùng strategy hai lượt/ước lượng counts từ batch metadata trước forward.

### 21.3. BatchNorm

Gradient accumulation không gộp activation statistics của các microbatches thành một batch lớn cho BatchNorm. Nếu batch nhỏ làm BN bất ổn, cần cân nhắc freeze BN stats, recalibration, SyncBatchNorm hoặc normalization khác theo kiến trúc.

## 22. Distributed training: global observed counts

Trong DistributedDataParallel, mỗi rank có thể nhận số labels hợp lệ khác nhau. Nếu mỗi rank tính local mean rồi DDP average gradients, rank có ít labels có thể có trọng số ngang rank có nhiều labels.

### 22.1. Ví dụ

Rank 0 có 2 labels cho task A; rank 1 có 18 labels. Trung bình hai local means cho mỗi rank trọng số bằng nhau, trong khi global observed-label mean nên dựa trên tổng 20 labels.

### 22.2. Global numerator và denominator

Để tối ưu mean trên toàn bộ observed labels, cần tổng hợp loss numerator và valid count qua ranks. Với DDP mặc định average gradients qua world size, scaling cần tính đến cơ chế average đó; một công thức phổ biến là nhân local numerator đã chia global count với world size trước backward để gradient sau DDP average tương ứng global sum/global count.

Chi tiết phải được kiểm chứng theo cách reduce, autograd và framework wrapper đang dùng. Không all-reduce tensor loss tùy tiện nếu không rõ gradient semantics.

### 22.3. Task vắng ở một rank

Nếu task A không có labels ở rank 0 nhưng có ở rank 1, task head vẫn cần tham gia computation graph đúng cách để DDP không gặp unused-parameter behavior ngoài dự kiến. Có thể dùng find_unused_parameters hoặc thiết kế forward/loss đồng bộ; lựa chọn phụ thuộc model và DDP configuration.

### 22.4. Logging

All-reduce numerator và denominator để báo global task loss. Không average các local means nếu local counts khác nhau.

## 23. Task weighting khi label availability khác nhau

Task weighting điều chỉnh đóng góp của các losses, nhưng missingness và weighting là hai vấn đề khác nhau.

Các cách weighting:
- Fixed weights theo mục tiêu nghiệp vụ.
- Normalize loss scale theo validation/train statistics.
- Uncertainty weighting.
- GradNorm.
- Dynamic task scheduling.
- Pareto/multi-objective optimization.

### 23.1. Fixed task weights

Dễ diễn giải và tái lập. Cần chọn theo metric, units và mục tiêu. Không dùng số lượng labels đơn thuần làm trọng số nếu mục tiêu là cân bằng task performance.

### 23.2. Uncertainty weighting

Các phương pháp uncertainty weighting học tham số liên quan độ bất định/scale của task loss. Khi một task vắng nhãn trong batch, không nên cập nhật uncertainty parameter của task đó như thể loss quan sát bằng 0. Chỉ cập nhật khi task có dữ liệu hợp lệ và theo đúng formulation.

### 23.3. GradNorm

GradNorm cân bằng gradient magnitudes giữa tasks. Nếu task không có labels ở batch hiện tại, gradient norm của task đó không đại diện cho task loss bằng 0. Bỏ qua task inactive khỏi bước cân bằng hoặc cập nhật thống kê theo task khi task xuất hiện.

### 23.4. Label count và task importance

Task có nhiều labels không nhất thiết quan trọng hơn. Task hiếm có thể có giá trị nghiệp vụ cao, nhưng cũng có thể chứa nhãn noisy hoặc lệch subgroup. Cần kết hợp importance, label quality, uncertainty và coverage.

## 24. Evaluation khi mỗi task có số nhãn khác nhau

Đánh giá phải báo metric riêng theo task trên các samples có nhãn hợp lệ cho task đó.

### 24.1. Per-task metrics

Ví dụ:
- Classification: accuracy, macro-F1, AUROC, AUPRC.
- Regression: MAE, RMSE, R² khi phù hợp.
- Segmentation: Dice, IoU, pixel accuracy.
- Detection: mAP và các metrics theo class.

Không gộp metric khác units thành một score duy nhất nếu không có quy tắc tổng hợp rõ ràng.

### 24.2. Coverage cùng metric

Báo số lượng labels và coverage cùng metric. Một task có AUROC cao trên 30 samples không có độ chắc chắn như task có 10.000 samples.

### 24.3. Confidence intervals

Với task hiếm, metric có thể dao động mạnh. Dùng bootstrap hoặc confidence intervals phù hợp với đơn vị độc lập (subject/site/session), tránh bootstrap từng patch nếu các patch phụ thuộc cùng một subject.

### 24.4. Validation/test masks

Dùng mask của từng split để chỉ đánh giá observed labels. Không điền nhãn thiếu bằng negative khi tính metric. Nếu coverage khác nhau giữa splits, báo rõ.

### 24.5. Calibration và subgroup analysis

Đo calibration theo task khi confidence được sử dụng. Phân tích theo subgroup có đủ sample size; không kết luận từ nhóm quá nhỏ. Missingness có thể khiến metric chỉ phản ánh một phần population.

## 25. Thiết kế benchmark cho batch strategies

Một benchmark nên so sánh ít nhất:
1. Random batching.
2. Stratified/task-aware batching.
3. Weighted sampling hoặc task-focused schedule.
4. Một baseline có masked loss nhưng không thay sampler.

### 25.1. Giữ cố định

- Model architecture và task heads.
- Pretrained checkpoint nếu có.
- Train/validation/test split.
- Input preprocessing và augmentation.
- Optimizer, learning rate và scheduler.
- Task weights.
- Số optimizer updates hoặc số sample exposures.
- Random seeds.
- Loss normalization semantics.

### 25.2. Metric cần báo

| Nhóm | Metric |
|---|---|
| Task quality | Per-task accuracy/F1/AUROC, MAE/RMSE, Dice/IoU |
| Coverage | Observed labels/task, active batches/task |
| Efficiency | Steps/sec, samples/sec, peak memory |
| Sampling | Unique samples, repeat counts, task co-occurrence |
| Stability | Mean/std qua seeds, gradient norms |
| Calibration | ECE/Brier hoặc metric phù hợp theo task |
| Fairness/generalization | Performance theo subgroup/domain |

### 25.3. Công bằng khi so sampler

Nếu sampler A oversample task hiếm và do đó có nhiều sample draws hơn, hãy so sánh theo cùng optimizer steps và/hoặc cùng số unique samples seen. Báo cả số exposures để người đọc hiểu ngân sách dữ liệu.

### 25.4. Ablation

Có thể ablate:
- Batch size.
- Task quota.
- Sampling temperature.
- Loss denominator: per-task mean hay global observed mean.
- Fixed weights và dynamic weights.
- Per-sample và per-element masks.
- Gradient accumulation strategy.
- Distributed global count normalization.

## 26. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Task loss bằng 0 ở nhiều batch | Missing labels bị đưa vào như zero target hoặc task inactive | Kiểm tra masks và task active counts |
| Một task học rất chậm | Task hiếm không xuất hiện đủ thường xuyên | Đo active batches và observed labels |
| Loss tổng giảm khi task biến mất | Loss zero của task thiếu bị đưa vào average | Chỉ aggregate active task losses |
| NaN trong regression loss | Missing target là NaN rồi nhân mask | Boolean-index valid elements trước loss |
| Metric quá lạc quan | Missing labels bị coi là negative | Audit target sentinel và evaluation masks |
| Task hiếm overfit | Oversampling lặp ít samples | Theo dõi unique exposures và train/val gap |
| Sampler làm task khác giảm mạnh | Thay đổi phân phối input/co-occurrence | So task metrics và sampling weights |
| Gradient scale thay đổi theo batch | Denominator dùng batch size thay valid count | Kiểm tra loss numerator/denominator |
| DDP metric khác single GPU | Average local means với counts không đều | All-reduce numerator và denominator |
| Accumulation lệch weighting | Cộng microbatch means không theo valid counts | Tổng numerator/count qua window |
| Dynamic task weights dao động | Cập nhật khi task không có labels | Chỉ cập nhật active tasks |
| Task chỉ tốt ở một subgroup | Missingness/domain selection bias | Coverage và metrics theo subgroup |
| Batch không thỏa quota | Pools nhỏ hoặc quota xung đột | Kiểm tra feasibility và sampler fallback |
| DDP báo unused parameters | Task head không có gradient trên một rank | Kiểm tra forward graph và DDP settings |

## 27. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Mask semantics

Một sample có binary label 0 cho task A và thiếu nhãn task B. Hãy viết mask của hai task và giải thích vì sao không thể coi B là nhãn 0.

<details>
<summary>Đáp án bài 1</summary>

Mask A bằng 1 vì nhãn 0 là quan sát hợp lệ. Mask B bằng 0 vì chưa có nhãn. Nhãn 0 của B sẽ khẳng định sample thuộc lớp âm, còn missing chỉ có nghĩa là chưa biết.

</details>

### Bài 2 — Xác suất batch thiếu task

Một task có coverage q=0.1. Batch có B=16 samples, giả định độc lập. Xác suất batch không có nhãn task này là bao nhiêu?

<details>
<summary>Đáp án bài 2</summary>

P(no label)=(1−q)^B=0.9^16, xấp xỉ 0.185. Tức khoảng 18,5% batches không có nhãn cho task này theo giả định đơn giản.

</details>

### Bài 3 — Masked mean

Task có per-sample losses [0.2, 0.4, 0.8, 1.0] và mask [1,0,1,0]. Tính masked mean loss.

<details>
<summary>Đáp án bài 3</summary>

Chỉ lấy loss ở vị trí hợp lệ: 0.2 và 0.8. Masked mean=(0.2+0.8)/2=0.5.

</details>

### Bài 4 — Missing regression value

Vì sao không an toàn khi tính (prediction-target)^2 rồi nhân với mask nếu target missing được lưu là NaN?

<details>
<summary>Đáp án bài 4</summary>

NaN nhân với 0 vẫn là NaN, nên masked result có thể tiếp tục chứa NaN. Cần chọn valid entries bằng boolean mask trước khi tính loss hoặc thay sentinel hữu hạn và bảo đảm mask được áp dụng đúng.

</details>

### Bài 5 — Task absent in batch

Batch có nhãn cho task A và B nhưng không có nhãn task C. Khi tổng hợp loss, nên xử lý task C thế nào?

<details>
<summary>Đáp án bài 5</summary>

Bỏ qua task C trong tổng loss và không cập nhật head/uncertainty weight của nó từ batch đó. Không thêm zero-loss của C vào mẫu số khi average các task active.

</details>

### Bài 6 — Oversampling

Một task chỉ có 2% labels. Oversampling samples mang nhãn task đó có lợi ích và rủi ro gì?

<details>
<summary>Đáp án bài 6</summary>

Lợi ích là task xuất hiện thường xuyên hơn và nhận nhiều gradient updates hơn. Rủi ro là lặp lại ít samples, overfit và thay đổi phân phối co-occurrence của các task. Cần theo dõi unique exposures, validation và sampling bias.

</details>

### Bài 7 — Gradient accumulation

Microbatch thứ nhất có 2 labels cho task A, microbatch thứ hai có 18 labels. Vì sao cộng hai microbatch mean losses không tương đương mean trên 20 labels?

<details>
<summary>Đáp án bài 7</summary>

Mỗi microbatch mean được cho trọng số ngang nhau, dù số labels khác nhau. Global observed-label mean phải cộng loss numerators rồi chia tổng valid count 20.

</details>

### Bài 8 — Distributed training

Hai ranks có lần lượt 3 và 27 observed labels. Vì sao average hai local mean losses có thể sai so với global mean?

<details>
<summary>Đáp án bài 8</summary>

Average local means cho mỗi rank trọng số bằng nhau, trong khi rank 1 có 9 lần số labels. Global mean cần tổng numerator chia tổng count, có tính đến cách DDP average gradients.

</details>

### Bài 9 — Missingness mechanism

Nhãn chuyên gia chỉ được thu thập cho những mẫu mà hệ thống tự động đánh dấu là khó. Đây có thể là missingness mechanism nào và có rủi ro gì?

<details>
<summary>Đáp án bài 9</summary>

Có thể là MAR nếu độ khó được quan sát và ghi nhận; có thể là MNAR nếu việc chọn phụ thuộc vào mức độ khó chưa quan sát được. Training labels có thể không đại diện population, nên cần coverage analysis và sampling/labeling audit.

</details>

### Bài 10 — Thiết kế benchmark

Thiết kế so sánh random batching với task-aware batching trên ba nhiệm vụ có coverage lần lượt 80%, 30% và 5%. Nêu ít nhất bốn metric và bốn yếu tố cần giữ cố định.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Giữ architecture, split, preprocessing, augmentation, optimizer, task weights, loss normalization và training budget cố định. Báo per-task metric, observed-label count/coverage, active batches/task, unique sample exposures, throughput/memory, gradient norms và seed variance. Dùng validation chọn quota/sampling temperature; test chỉ đánh giá cuối cùng. Kiểm tra task 5% có được tăng exposure mà không overfit hoặc làm lệch các task khác.

</details>

## 28. Checklist trước khi huấn luyện

- [ ] Đã xác định rõ từng task target và kiểu dữ liệu của target.
- [ ] Đã phân biệt nhãn âm hợp lệ với nhãn bị thiếu.
- [ ] Đã định nghĩa mask ở đúng cấp sample/task/element/pixel.
- [ ] Đã kiểm tra label coverage và co-occurrence giữa tasks.
- [ ] Đã phân tích coverage theo class, domain và subgroup phù hợp.
- [ ] Đã chọn random batching hoặc task-aware strategy có lý do.
- [ ] Đã xác định task quotas và fallback khi pool không đủ.
- [ ] Đã tránh duplicate/oversampling quá mức.
- [ ] Đã định nghĩa loss numerator và denominator cho từng task.
- [ ] Đã bỏ qua task inactive thay vì đưa zero-loss vào task average.
- [ ] Đã xử lý NaN/missing targets trước khi tính loss.
- [ ] Đã tách task weights khỏi label masks.
- [ ] Đã kiểm tra gradient accumulation theo tổng valid counts.
- [ ] Đã kiểm tra DDP global counts và task heads không có labels.
- [ ] Đã chỉ cập nhật dynamic task weights khi task active.
- [ ] Đã fit class weights/scalers trên observed training labels.
- [ ] Đã đánh giá từng task trên validation/test masks độc lập.
- [ ] Đã báo coverage, sample counts và uncertainty cùng metric.
- [ ] Đã audit MCAR/MAR/MNAR assumptions và sampling bias.
- [ ] Đã lưu sampler config, mask schema, loss weights và split protocol.

## 29. Ghi nhớ cốt lõi

Trong multi-task learning, một sample có thể có nhãn cho một số nhiệm vụ và thiếu nhãn cho những nhiệm vụ khác. Hãy lưu targets và masks tách biệt, phân biệt missing với negative, và dùng mask ở đúng cấp sample, target element hoặc pixel. Batch không cần có đầy đủ mọi task labels; điều quan trọng là loss chỉ dùng các quan sát hợp lệ.

Với task t, masked loss nên được chuẩn hóa theo số observed labels hoặc elements theo objective đã chọn. Nếu task không có quan sát trong batch, bỏ qua task đó; không đưa zero-loss vào phép average trên tasks vì sẽ làm thay đổi trọng số các task đang hoạt động. Random batching là baseline; task-aware sampling có thể giúp task hiếm xuất hiện thường xuyên hơn nhưng làm thay đổi sample exposure và có nguy cơ overfit/bias.

Gradient accumulation không tự gộp valid counts hoặc BatchNorm statistics qua microbatches; distributed training cần chuẩn hóa theo global observed counts thay vì average local means khi counts khác nhau. Với **AI_DEEP_LEARNING**, hãy đánh giá riêng từng task cùng coverage, subgroup và uncertainty. Masked loss xử lý nhãn thiếu trong objective, nhưng không tự sửa missingness bias; thiết kế batch tốt cần đi cùng kiểm toán nguồn nhãn, sampling policy và validation độc lập.
