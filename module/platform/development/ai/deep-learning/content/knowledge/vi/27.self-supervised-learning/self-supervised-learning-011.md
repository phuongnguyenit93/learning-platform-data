# So sánh chất lượng biểu diễn theo số lượng nhãn downstream

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Học tự giám sát  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào cách đo mức hữu ích của biểu diễn khi ngân sách nhãn cho tác vụ đích thay đổi.

Một encoder được pretrain bằng self-supervised learning có thể học từ lượng dữ liệu chưa gán nhãn lớn. Nhưng biểu diễn đó có thực sự hữu ích khi chỉ có ít nhãn cho tác vụ downstream? Và khi tăng số nhãn, lợi thế của self-supervised learning có còn tồn tại hay mô hình supervised train from scratch sẽ bắt kịp?

Để trả lời, không thể chỉ huấn luyện một classifier trên toàn bộ tập train rồi báo một con số accuracy. Cần đo chất lượng biểu diễn ở nhiều ngân sách nhãn, từ vài ví dụ mỗi lớp đến toàn bộ tập train. Kết quả thường được trình bày bằng **label-efficiency curve**: trục ngang là số lượng nhãn downstream, trục dọc là chất lượng dự đoán. Đường cong cho biết mô hình học hiệu quả đến đâu khi nhãn khan hiếm và mức hiệu năng đạt được khi có nhiều nhãn.

Một encoder có thể được đánh giá khi đóng băng bằng linear probe, bằng k-NN trên embedding, hoặc bằng fine-tuning một phần/toàn bộ tham số. Các phép đo này trả lời những câu hỏi khác nhau. Bài học sẽ xây dựng protocol so sánh công bằng, cách lấy tập con nhãn lồng nhau, cách tính chỉ số tổng hợp và cách tránh leakage trong quá trình đánh giá.

Sau bài này, người học có thể:

1. Giải thích label efficiency và learning curve theo số lượng nhãn downstream.
2. Phân biệt frozen linear probe, k-NN evaluation, partial fine-tuning và full fine-tuning.
3. Thiết kế các ngân sách nhãn theo tỷ lệ hoặc số mẫu mỗi lớp.
4. Tạo các tập con nhãn lồng nhau và kiểm soát seed lấy mẫu.
5. So sánh SSL encoder với supervised pretraining và random initialization.
6. Đánh giá bằng metric phù hợp, khoảng tin cậy và area under the label-efficiency curve.
7. Kiểm soát leakage, data contamination, validation budget và chênh lệch compute.
8. Triển khai pipeline linear probe và fine-tuning cơ bản bằng PyTorch.

## 1. Chất lượng biểu diễn và label efficiency

### 1.1. Biểu diễn là đầu vào cho tác vụ downstream

Một encoder ánh xạ dữ liệu đầu vào \(x\) thành vector đặc trưng:

\[
z=f_\theta(x)\in\mathbb R^d.
\]

Ví dụ:

- Ảnh được ánh xạ thành vector mô tả hình dạng, texture hoặc đối tượng.
- Âm thanh được ánh xạ thành embedding phản ánh nguồn âm hoặc sự kiện.
- Văn bản được ánh xạ thành embedding mang thông tin ngữ nghĩa.
- Chuỗi thời gian được ánh xạ thành đặc trưng về xu hướng, mùa vụ hoặc trạng thái.
- Nút đồ thị được ánh xạ thành embedding kết hợp node features và neighborhood.

Downstream model dùng \(z\) để dự đoán nhãn hoặc giá trị mục tiêu. Nếu các mẫu thuộc các lớp khác nhau được sắp xếp thuận lợi trong embedding space, một classifier đơn giản có thể phân biệt chúng với ít nhãn.

### 1.2. Chất lượng biểu diễn không phải một con số duy nhất

Một biểu diễn có thể:

- Có cấu trúc lân cận tốt nhưng không tuyến tính phân tách được các lớp.
- Tuyến tính phân tách tốt cho một tác vụ nhưng không giữ thông tin cần cho tác vụ khác.
- Hữu ích khi fine-tune nhưng không tốt khi encoder bị đóng băng.
- Hoạt động tốt trên miền pretraining nhưng giảm mạnh ở miền mới.

Vì vậy, cần nêu rõ phép đo. Linear probe đo khả năng phân loại tuyến tính của embedding; fine-tuning đo khả năng thích nghi khi được cập nhật tham số; k-NN đo cấu trúc lân cận cục bộ. Không nên gọi một phép đo riêng lẻ là chất lượng biểu diễn tổng quát trong mọi trường hợp.

### 1.3. Label efficiency

Một phương pháp có label efficiency cao nếu đạt chất lượng tốt với ít nhãn downstream. Giả sử \(n\) là số nhãn train và \(S(n)\) là điểm đánh giá tương ứng:

\[
S(n)=\operatorname{Metric}
\left(f_{\theta,\phi_n},D_{\mathrm{test}}\right),
\]

trong đó \(\theta\) là encoder và \(\phi_n\) là classifier hoặc các tham số downstream được học từ \(n\) nhãn.

Ta quan tâm cả:

- **Low-label regime:** số nhãn rất ít; khả năng tận dụng biểu diễn có sẵn đặc biệt quan trọng.
- **Medium-label regime:** có một phần nhãn; fine-tuning có thể thích nghi mạnh hơn.
- **High-label regime:** gần hoặc bằng toàn bộ nhãn train; khoảng cách giữa các phương pháp có thể thu hẹp.

Không có quy luật rằng SSL luôn thắng ở mọi ngân sách. Kết quả phụ thuộc miền dữ liệu, pretraining corpus, objective, encoder, tác vụ và protocol.

### 1.4. Label-efficiency curve

Đường cong thường vẽ:

- Trục \(x\): số nhãn train \(n\), hoặc tỷ lệ nhãn \(p=n/N_{\mathrm{train}}\).
- Trục \(y\): Accuracy, Macro F1, AUROC, MAE hoặc metric phù hợp.

Ví dụ các ngân sách có thể dùng là 1%, 5%, 10%, 25%, 50% và 100%. Với dataset nhỏ hoặc nhiều lớp, nên báo số mẫu thực tế mỗi lớp vì tỷ lệ phần trăm có thể tạo ra tập con quá nhỏ hoặc thiếu lớp.

## 2. Các cách đánh giá encoder

### 2.1. Frozen encoder + linear probe

Giữ encoder cố định, tính embedding cho từng mẫu rồi huấn luyện một linear classifier:

\[
z_i=f_\theta(x_i),\qquad
\hat y_i=Wz_i+b.
\]

Chỉ \(W,b\) được cập nhật. Linear probe trả lời câu hỏi: thông tin cần cho tác vụ đã được mã hóa theo cách mà một phép biến đổi tuyến tính có thể khai thác hay chưa?

Ưu điểm:

- Chi phí huấn luyện thấp vì không cập nhật encoder.
- So sánh được mức độ tuyến tính phân tách của embedding.
- Dễ cache embedding để thử nhiều ngân sách nhãn.
- Ít nguy cơ classifier downstream che lấp chất lượng biểu diễn ban đầu.

Hạn chế:

- Có thể đánh giá thấp biểu diễn cần biến đổi phi tuyến hoặc thích nghi.
- Nhạy với normalization, regularization và learning rate của probe.
- Không phản ánh khả năng fine-tuning encoder.

### 2.2. k-NN trên embedding

Với mỗi embedding test, tìm \(k\) embedding train gần nhất theo cosine similarity hoặc Euclidean distance. Nhãn dự đoán được tổng hợp từ neighbor:

\[
\hat y=
\operatorname{Vote}
\left(\{y_i:i\in\mathcal N_k(z)\}\right).
\]

k-NN không huấn luyện classifier có tham số lớn. Nó kiểm tra xem các mẫu cùng lớp có nằm gần nhau trong embedding space hay không.

Ưu điểm là đơn giản và ít phụ thuộc vào tối ưu classifier. Hạn chế là nhạy với metric khoảng cách, \(k\), mật độ lớp và số lượng mẫu tham chiếu. Phải chọn \(k\) trên validation, không trên test.

### 2.3. Partial fine-tuning

Đóng băng phần lớn encoder và chỉ mở một số tầng cuối hoặc adapter. Cách này đo khả năng thích nghi có giới hạn, đồng thời giảm chi phí và nguy cơ overfit khi nhãn ít.

Ví dụ:

- Đóng băng backbone, train classification head.
- Mở block cuối của CNN.
- Mở một số Transformer blocks cuối.
- Thêm LoRA/adapters rồi chỉ cập nhật adapter và head.

### 2.4. Full fine-tuning

Cho phép cập nhật encoder cùng classifier head:

\[
\min_{\theta,\phi}
\mathcal L\left(g_\phi(f_\theta(x)),y\right).
\]

Full fine-tuning đo mức hữu ích của checkpoint khi có thể thích nghi toàn bộ tham số với tác vụ đích. Nó có thể đạt điểm cao hơn linear probe, nhưng cần nhiều compute và có nguy cơ overfit khi nhãn ít.

### 2.5. Few-shot evaluation

Trong few-shot evaluation, mỗi lớp chỉ có \(K\) ví dụ support để xây dựng classifier hoặc prototype; các mẫu query được dùng để đánh giá. Một episode thường lấy support/query mới qua nhiều lần lấy mẫu.

Few-shot và label-efficiency curve liên quan nhưng không hoàn toàn giống nhau:

- Few-shot thường kiểm tra số ví dụ mỗi lớp trong các episode.
- Label-efficiency curve có thể dùng một tập train con cố định/lồng nhau và đánh giá trên test cố định.

Khi báo few-shot, cần nêu số way, số shot, số query, số episode và cách lấy lớp.

### 2.6. Tóm tắt phép đo

| Phương pháp | Encoder có cập nhật? | Đo điều gì? | Chi phí tương đối |
|---|---|---|---|
| Linear probe | Không | Tuyến tính phân tách của embedding | Thấp |
| k-NN | Không | Cấu trúc lân cận embedding | Thấp khi embedding đã cache |
| Partial fine-tuning | Một phần | Khả năng thích nghi có giới hạn | Trung bình |
| Full fine-tuning | Có | Hiệu năng sau thích nghi toàn bộ | Cao |
| Few-shot/prototype | Thường không hoặc rất ít | Khả năng học từ vài mẫu/lớp | Thấp đến trung bình |

Một báo cáo tốt nên dùng nhiều phép đo bổ sung cho nhau thay vì chỉ chọn phép đo thuận lợi nhất.

## 3. Thiết kế ngân sách nhãn downstream

### 3.1. Dùng tỷ lệ nhãn

Với tập train có \(N\) mẫu, tỷ lệ \(p\) tạo ngân sách:

\[
n_p=\lfloor pN\rfloor.
\]

Ví dụ \(N=20.000\), ngân sách 5% tương ứng 1.000 mẫu. Nhưng nếu có 100 lớp, trung bình chỉ khoảng 10 mẫu/lớp; cần kiểm tra phân bố thực tế.

### 3.2. Dùng số mẫu mỗi lớp

Trong low-label regime, số mẫu mỗi lớp thường dễ diễn giải hơn:

- 1-shot: một mẫu mỗi lớp.
- 5-shot: năm mẫu mỗi lớp.
- 10-shot: mười mẫu mỗi lớp.
- 25-shot: hai mươi lăm mẫu mỗi lớp.

Đây là lựa chọn phù hợp khi muốn so sánh few-shot hoặc dữ liệu có class imbalance. Nếu mỗi lớp có số lượng khác nhau, cần định nghĩa rõ dùng cùng số mẫu mỗi lớp hay lấy theo phân phối tự nhiên.

### 3.3. Stratified sampling

Với single-label classification, stratified sampling giữ tỷ lệ lớp gần với phân phối train hoặc bảo đảm mỗi lớp có tối thiểu một số mẫu. Nếu dataset mất cân bằng mạnh, có thể báo hai protocol:

- Natural-distribution subset: giữ gần phân phối thật.
- Balanced subset: lấy số mẫu bằng nhau mỗi lớp.

Hai protocol trả lời câu hỏi khác nhau. Không nên trộn kết quả của chúng trong cùng một đường cong mà không ghi rõ.

### 3.4. Tập con lồng nhau

Để đường cong ít bị nhiễu do thay đổi thành phần mẫu, nên tạo các tập con lồng nhau:

\[
D_{n_1}\subseteq D_{n_2}\subseteq\cdots
\subseteq D_{n_K}.
\]

Ví dụ tập 5% chứa toàn bộ mẫu của tập 1%, tập 10% chứa toàn bộ mẫu của tập 5%. Cách này giúp so sánh mức tăng hiệu năng khi thêm nhãn, thay vì mỗi ngân sách lại dùng một tập con hoàn toàn khác.

### 3.5. Lặp nhiều seed lấy mẫu

Một subset duy nhất có thể tình cờ chứa các ví dụ dễ hoặc khó. Nên tạo nhiều seed độc lập cho label subset. Với mỗi seed, mọi phương pháp cần dùng cùng danh sách mẫu train để phép so sánh có tính cặp.

Hãy phân biệt:

- Seed chọn subset nhãn.
- Seed khởi tạo classifier.
- Seed huấn luyện encoder hoặc fine-tuning.
- Seed data augmentation và sampling.

Ghi lại các seed này để có thể tái lập kết quả.

### 3.6. Số lớp ít mẫu

Nếu ngân sách quá nhỏ khiến một số lớp không có mẫu train:

- Không nên âm thầm bỏ lớp khỏi metric.
- Có thể chuyển sang protocol số mẫu mỗi lớp.
- Có thể đặt minimum examples per class.
- Nếu bài toán thực sự cho phép class-unseen, cần định nghĩa rõ open-set hoặc zero-shot setting.

Macro F1 trên tập con thiếu lớp có thể khó diễn giải; báo support theo lớp và protocol lấy mẫu.

### 3.7. Multi-label, regression và dữ liệu có nhóm

Với multi-label, stratification cần xét đồng thời các nhãn; có thể dùng iterative stratification hoặc quy tắc lấy mẫu riêng. Với regression, có thể chia target thành bins chỉ để stratify, nhưng cần đảm bảo bins không dùng test information. Với dữ liệu có nhóm như speaker, patient, user, device hoặc graph family, phải lấy mẫu theo group để tránh các mẫu cùng nhóm xuất hiện ở các split khác nhau.

## 4. Tạo tập con lồng nhau bằng Python

### 4.1. Stratified nested subsets cho single-label

Hàm sau tạo tập con lồng nhau bằng cách xáo trộn mẫu trong từng lớp một lần, rồi lấy prefix tăng dần. Nó giả định labels là mảng một chiều chứa class IDs:

~~~python
import numpy as np

def nested_stratified_subsets(
    labels,
    fractions=(0.01, 0.05, 0.10, 0.25, 0.50, 1.0),
    seed=7,
    min_per_class=1,
):
    labels = np.asarray(labels)
    rng = np.random.default_rng(seed)
    classes = np.unique(labels)

    class_orders = {}
    for cls in classes:
        indices = np.flatnonzero(labels == cls)
        class_orders[cls] = rng.permutation(indices)

    subsets = {}
    for fraction in sorted(fractions):
        if not 0 < fraction <= 1:
            raise ValueError("fractions must be in (0, 1]")

        selected = []
        for cls in classes:
            order = class_orders[cls]
            if fraction == 1:
                count = len(order)
            else:
                count = int(np.floor(fraction * len(order)))
                if len(order) > 0:
                    count = max(min_per_class, count)
                count = min(count, len(order))
            selected.extend(order[:count].tolist())

        subsets[fraction] = np.array(
            sorted(selected), dtype=np.int64
        )

    return subsets

labels = np.array([0] * 100 + [1] * 60 + [2] * 40)
subsets = nested_stratified_subsets(labels, seed=21)
for fraction, indices in subsets.items():
    print(fraction, len(indices))
~~~

Do số lượng được làm tròn riêng từng lớp và có minimum per class, tỷ lệ thực tế có thể lớn hơn tỷ lệ yêu cầu. Vì vậy, báo cả fraction mục tiêu lẫn số mẫu thực tế và số mẫu mỗi lớp.

### 4.2. Kiểm tra tính lồng nhau

~~~python
fractions = sorted(subsets)
for smaller, larger in zip(fractions[:-1], fractions[1:]):
    assert set(subsets[smaller]).issubset(
        set(subsets[larger])
    )
~~~

Nếu dùng group sampling hoặc multi-label iterative stratification, cần kiểm tra lại tính lồng nhau theo đúng quy tắc của sampler.

### 4.3. Lưu manifest

Nên lưu danh sách sample IDs cho mỗi fraction và seed:

~~~python
import json

manifest = {
    str(fraction): indices.tolist()
    for fraction, indices in subsets.items()
}

with open("label_subset_seed_21.json", "w", encoding="utf-8") as f:
    json.dump(manifest, f)
~~~

Trong dự án thật, manifest nên lưu sample IDs ổn định thay vì chỉ lưu vị trí trong một file đã có thể thay đổi thứ tự. Không lưu nội dung nhạy cảm vào manifest nếu không cần thiết.

## 5. Protocol so sánh công bằng

### 5.1. Giữ cố định các split

Tất cả encoder cần dùng chung:

- Train pool downstream.
- Validation set.
- Test set.
- Danh sách subset nhãn tại từng ngân sách.
- Metric và quy tắc xử lý missing labels.

Chỉ thay đổi phương pháp biểu diễn hoặc phương pháp downstream được kiểm tra. Nếu mỗi encoder dùng một split khác nhau, chênh lệch điểm có thể do độ khó của dữ liệu chứ không phải chất lượng biểu diễn.

### 5.2. So sánh các nguồn khởi tạo

Một ma trận baseline hữu ích:

| Encoder | Nguồn khởi tạo | Câu hỏi |
|---|---|---|
| Random init | Trọng số ngẫu nhiên | Mốc train downstream từ đầu |
| Supervised pretrained | Pretraining có nhãn ở miền nguồn | Giá trị của transfer supervised |
| Self-supervised pretrained | Pretraining không dùng nhãn downstream | Giá trị của SSL representation |
| Domain-specific SSL | SSL trên dữ liệu gần miền đích | Lợi ích của domain adaptation |

Nếu có nhiều SSL objectives hoặc checkpoint, giữ protocol downstream giống nhau để so sánh.

### 5.3. Cùng kiến trúc và khác kiến trúc

Để tách ảnh hưởng của objective:

- Tốt nhất so sánh encoder có kiến trúc tương đương nhưng pretraining objective khác nhau.
- Nếu kiến trúc khác, ghi rõ số tham số, embedding dimension và compute.
- Có thể bổ sung so sánh theo ngân sách inference hoặc FLOPs.

Một encoder lớn hơn có thể thắng nhờ capacity chứ không chỉ nhờ objective. Nên tránh kết luận quá rộng từ một phép so sánh không kiểm soát capacity.

### 5.4. Cùng dữ liệu pretraining và quy tắc tiếp cận dữ liệu

Ghi rõ:

- Số lượng mẫu chưa gán nhãn.
- Nguồn và miền dữ liệu.
- Thời điểm thu thập.
- Có trùng downstream train/validation/test hay không.
- Có dùng downstream labels trong bất kỳ bước chọn checkpoint nào không.

Nếu SSL pretraining được phép nhìn thấy input test chưa gán nhãn, đó là thiết lập transductive. Nếu test inputs bị giữ hoàn toàn khỏi pretraining, đó là thiết lập inductive nghiêm ngặt hơn. Cả hai có thể hữu ích nhưng phải được báo cáo tách biệt.

### 5.5. Cùng ngân sách tối ưu

Với mỗi ngân sách nhãn, các phương pháp nên có quy tắc tuning tương đương:

- Số lần thử hyperparameter.
- Số epoch hoặc số optimizer updates.
- Learning-rate schedule.
- Data augmentation.
- Regularization và early stopping.
- Validation protocol.

Không nên cho một phương pháp nhiều lần tuning hơn mà không ghi nhận. Đồng thời, so sánh cả số epoch và số optimizer steps khi dataset nhỏ vì cùng số epoch có thể tương ứng số update rất khác nhau.

### 5.6. Validation labels là một ngân sách riêng

Tập validation có nhãn thường được dùng để chọn learning rate, regularization và checkpoint. Những nhãn này không nhất thiết nằm trong train-label budget, nhưng vẫn là giám sát có sẵn trong quá trình phát triển.

Hãy báo rõ:

- Số nhãn train tại từng budget.
- Số nhãn validation.
- Số lần tuning.
- Test labels chỉ được dùng cho báo cáo cuối.

Nếu muốn nghiên cứu tình huống cực kỳ ít nhãn tổng thể, cần giới hạn cả validation labels hoặc dùng nested validation/cross-validation phù hợp.

## 6. Frozen linear probe trong PyTorch

### 6.1. Trích xuất embedding

Encoder ở chế độ eval để tắt dropout và cập nhật running statistics của BatchNorm. Không tính gradient qua encoder:

~~~python
import torch

@torch.no_grad()
def extract_embeddings(encoder, loader, device):
    encoder.eval()
    all_features = []
    all_labels = []

    for inputs, labels in loader:
        inputs = inputs.to(device)
        features = encoder(inputs)

        # Ví dụ encoder trả vector [B, D].
        # Nếu trả feature map, cần pooling theo kiến trúc.
        if features.ndim > 2:
            features = torch.flatten(features, start_dim=1)

        all_features.append(features.cpu())
        all_labels.append(labels.cpu())

    return (
        torch.cat(all_features, dim=0),
        torch.cat(all_labels, dim=0),
    )
~~~

Với encoder trả tuple/dictionary, cần chọn đúng embedding layer. Nếu model có projection head chỉ dùng cho pretraining, hãy định nghĩa rõ downstream dùng backbone representation hay projection output. Hai lựa chọn có thể cho kết quả khác nhau.

### 6.2. Chuẩn hóa feature

Nếu dùng standardization, mean và standard deviation chỉ được fit trên embedding train subset của budget hiện tại:

\[
\mu_n=\frac1n\sum_{i=1}^{n}z_i,\qquad
\sigma_n^2=\frac1n\sum_{i=1}^{n}(z_i-\mu_n)^2.
\]

Sau đó áp dụng cùng \(\mu_n,\sigma_n\) lên validation và test. Không fit scaler trên validation/test. Với cosine-based probe hoặc encoder đã có normalization, có thể dùng quy tắc khác nhưng phải giữ nhất quán.

### 6.3. Huấn luyện linear head

Ví dụ dưới đây dùng cross-entropy và một tập train embedding đã chọn theo budget. Validation embeddings được dùng để chọn epoch; test chỉ đánh giá sau cùng:

~~~python
import copy
import torch
from torch import nn
import torch.nn.functional as F

def fit_linear_probe(
    train_x,
    train_y,
    val_x,
    val_y,
    num_classes,
    epochs=200,
    lr=1e-2,
    weight_decay=1e-4,
    device="cpu",
):
    train_x = train_x.to(device)
    train_y = train_y.to(device).long()
    val_x = val_x.to(device)
    val_y = val_y.to(device).long()

    mean = train_x.mean(dim=0, keepdim=True)
    std = train_x.std(dim=0, keepdim=True).clamp_min(1e-6)
    train_x = (train_x - mean) / std
    val_x = (val_x - mean) / std

    head = nn.Linear(train_x.shape[-1], num_classes).to(device)
    optimizer = torch.optim.AdamW(
        head.parameters(),
        lr=lr,
        weight_decay=weight_decay,
    )

    best_state = None
    best_val = float("-inf")

    for _ in range(epochs):
        head.train()
        logits = head(train_x)
        loss = F.cross_entropy(logits, train_y)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()

        head.eval()
        with torch.no_grad():
            val_pred = head(val_x).argmax(dim=-1)
            val_score = (
                val_pred == val_y
            ).float().mean().item()

        if val_score > best_val:
            best_val = val_score
            best_state = copy.deepcopy(head.state_dict())

    head.load_state_dict(best_state)
    return head, mean.cpu(), std.cpu(), best_val
~~~

Đây là ví dụ cho single-label classification. Với class imbalance, có thể dùng class weights tính từ train subset hoặc macro F1 để chọn checkpoint. Không được dùng test score để chọn epoch, learning rate hay weight decay.

### 6.4. Đánh giá test

~~~python
@torch.no_grad()
def evaluate_linear_probe(
    head, test_x, mean, std, test_y, device="cpu"
):
    head.eval()
    test_x = test_x.to(device)
    test_y = test_y.to(device).long()
    mean = mean.to(device)
    std = std.to(device)
    test_x = (test_x - mean) / std
    prediction = head(test_x).argmax(dim=-1)
    accuracy = (prediction == test_y).float().mean().item()
    return accuracy
~~~

Chỉ gọi hàm đánh giá sau khi đã chọn hyperparameters và checkpoint bằng validation. Nếu cần báo macro F1, precision/recall hoặc AUROC, tính thêm từ predictions/scores theo quy tắc đã định.

## 7. Fine-tuning theo ngân sách nhãn

### 7.1. Vì sao fine-tuning có thể thay đổi kết luận?

Frozen linear probe chỉ dùng thông tin đã có trong embedding. Fine-tuning cho phép encoder điều chỉnh representation theo nhãn downstream. Một encoder có linear separability thấp vẫn có thể fine-tune tốt nếu các feature ban đầu chứa thông tin cần thiết nhưng cần biến đổi phi tuyến hoặc thích nghi.

Ngược lại, khi nhãn rất ít, full fine-tuning có thể overfit và phá vỡ biểu diễn pretraining. Khi đó frozen probe hoặc partial fine-tuning có thể ổn định hơn.

### 7.2. Learning rate cho backbone và head

Một recipe thường dùng learning rate nhỏ hơn cho backbone:

\[
\eta_{\mathrm{backbone}}<
\eta_{\mathrm{head}}.
\]

Classifier head được khởi tạo mới nên có thể cần bước cập nhật lớn hơn. Backbone đã pretrained thường cần điều chỉnh nhẹ hơn để tránh phá hủy feature hữu ích.

### 7.3. PyTorch fine-tuning tối giản

~~~python
import torch
from torch import nn
import torch.nn.functional as F

class DownstreamClassifier(nn.Module):
    def __init__(self, encoder, feature_dim, num_classes):
        super().__init__()
        self.encoder = encoder
        self.head = nn.Linear(feature_dim, num_classes)

    def forward(self, x):
        z = self.encoder(x)
        if z.ndim > 2:
            z = torch.flatten(z, start_dim=1)
        return self.head(z)

model = DownstreamClassifier(
    encoder=pretrained_encoder,
    feature_dim=embedding_dim,
    num_classes=num_classes,
).to(device)

optimizer = torch.optim.AdamW(
    [
        {"params": model.encoder.parameters(), "lr": 1e-5},
        {"params": model.head.parameters(), "lr": 1e-3},
    ],
    weight_decay=1e-4,
)

for inputs, labels in train_loader:
    model.train()
    inputs = inputs.to(device)
    labels = labels.to(device)
    logits = model(inputs)
    loss = F.cross_entropy(logits, labels)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
~~~

Đoạn mã minh họa full fine-tuning. Với frozen encoder, đặt requires_grad=False cho encoder và có thể trích xuất features trước. Với partial fine-tuning, chỉ bật gradient cho các tầng được chọn. Trong thực tế cần thêm validation, scheduler, checkpointing và early stopping.

### 7.4. Cùng subset, nhiều phương pháp

Tại mỗi ngân sách nhãn, dùng đúng cùng sample IDs cho:

- Linear probe.
- Partial fine-tuning.
- Full fine-tuning.
- Random-init baseline.

Nếu các phương pháp dùng subset khác nhau, chênh lệch có thể phản ánh độ khó của mẫu được chọn. Có thể lặp nhiều subset seeds và tính chênh lệch theo cặp.

## 8. Đường cong label efficiency và chỉ số tổng hợp

### 8.1. Vẽ đường cong

Với ngân sách \(n_1<n_2<\cdots<n_K\), mỗi phương pháp có điểm:

\[
(n_1,S(n_1)),\ldots,(n_K,S(n_K)).
\]

Trục x thường dùng log scale vì ngân sách có thể trải từ vài mẫu đến hàng chục nghìn mẫu. Ghi số nhãn thực tế cạnh tỷ lệ phần trăm.

### 8.2. Area under the label-efficiency curve

Có thể tóm tắt đường cong bằng diện tích dưới đường cong theo log ngân sách:

\[
\mathrm{AULC}
=
\frac{1}{\log n_K-\log n_1}
\int_{\log n_1}^{\log n_K}
S(e^u)\,du.
\]

Trong thực nghiệm, tính gần đúng bằng trapezoidal rule trên các điểm \((\log n_i,S(n_i))\):

\[
\mathrm{AULC}\approx
\frac{\operatorname{Trapz}
(\log n_i,S(n_i))}
{\log n_K-\log n_1}.
\]

Chuẩn hóa theo khoảng log giúp chỉ số có thang gần với metric \(S\), dễ so sánh hơn diện tích thô khi các nghiên cứu dùng dải ngân sách khác nhau.

### 8.3. Cẩn trọng khi dùng AULC

- Phải dùng cùng các ngân sách hoặc cùng miền log-budget khi so sánh.
- Nếu một phương pháp thiếu điểm ở một ngân sách, không tự nội suy tùy tiện.
- AULC che mất hình dạng đường cong; vẫn cần báo từng điểm.
- Nếu metric là error cần tối thiểu hóa, phải xác định cách đổi chiều hoặc báo area của score nhất quán.
- Không so sánh AULC giữa các benchmark có metric, class distribution hoặc label budget khác nhau mà không chuẩn hóa protocol.

### 8.4. Label budget để đạt một ngưỡng chất lượng

Một chỉ số trực quan khác là số nhãn nhỏ nhất để đạt score mục tiêu \(S^*\):

\[
n^*=\min\{n:S(n)\ge S^*\}.
\]

Ví dụ có thể hỏi cần bao nhiêu nhãn để đạt Macro F1 0,80. Nếu đường cong không đạt ngưỡng, báo “không đạt trong ngân sách đã thử”, không ngoại suy như thể đã đo được.

### 8.5. Slope và diminishing returns

Độ tăng:

\[
\Delta S_i=S(n_{i+1})-S(n_i)
\]

cho biết lợi ích quan sát được khi tăng ngân sách giữa hai mức. Khi đường cong dần phẳng, thêm nhãn mang lại lợi ích biên thấp hơn. Đây là hiện tượng diminishing returns, nhưng mức độ có thể khác theo encoder và task.

## 9. Metric theo loại downstream task

### 9.1. Single-label classification

Có thể báo:

- Accuracy.
- Macro F1 và weighted F1.
- Per-class precision/recall.
- Confusion matrix.
- AUROC nếu score/probability và protocol phù hợp.

Accuracy phù hợp khi các lớp cân bằng và chi phí lỗi tương đương. Macro F1 hữu ích khi lớp hiếm quan trọng.

### 9.2. Multi-label classification

Các metric thường dùng:

- Macro/micro F1.
- Mean Average Precision (mAP).
- Per-class Average Precision.
- AUROC hoặc AUPRC theo lớp.

Threshold có thể ảnh hưởng mạnh đến F1. Chọn threshold trên validation, và báo rõ dùng threshold chung hay riêng từng lớp.

### 9.3. Regression

Có thể dùng MAE, RMSE, \(R^2\), hoặc metric theo miền. Khi target có scale khác nhau, cân nhắc normalization và báo kết quả theo đơn vị gốc. Với dự báo chuỗi thời gian, đánh giá thêm theo horizon.

### 9.4. Retrieval và representation matching

Nếu downstream là tìm kiếm hoặc ghép cặp:

- Recall@k.
- Mean Reciprocal Rank (MRR).
- nDCG.
- Average Precision.

Phải xác định positive set, candidate pool, query/gallery split và cách loại duplicate.

### 9.5. Đồ thị

Node classification có thể dùng Accuracy/Macro F1 theo node split. Link prediction dùng ROC-AUC, Average Precision hoặc ranking metrics với negative sampling được định nghĩa. Graph classification dùng metric phân loại theo graph. Không so sánh điểm nếu transductive/inductive protocol khác nhau.

## 10. Độ bất định và ý nghĩa thống kê

### 10.1. Vì sao một lần chạy chưa đủ?

Kết quả có thể thay đổi do:

- Seed lấy subset nhãn.
- Khởi tạo head.
- Seed fine-tuning.
- Data augmentation.
- Sampling và thứ tự batch.
- Tính ngẫu nhiên của GPU kernels.

Một chênh lệch nhỏ trong một lần chạy có thể chỉ là nhiễu.

### 10.2. Báo mean và standard deviation

Với \(R\) lần chạy:

\[
\bar S=\frac1R\sum_{r=1}^{R}S_r,
\]

\[
s=\sqrt{\frac1{R-1}
\sum_{r=1}^{R}(S_r-\bar S)^2}.
\]

Báo mean ± standard deviation cùng số lần lặp. Nếu có đủ ngân sách, dùng nhiều seed subset và training seeds; ghi rõ mỗi điểm tổng hợp từ bao nhiêu lần chạy.

### 10.3. Confidence interval

Có thể bootstrap trên test examples hoặc trên group độc lập, tùy đơn vị lấy mẫu của dữ liệu. Nếu nhiều mẫu đến từ cùng speaker/patient/device, bootstrap từng record có thể đánh giá thấp độ bất định; nên bootstrap theo group khi group là đơn vị độc lập phù hợp.

### 10.4. Paired comparison

Khi các phương pháp dùng cùng subset seed và cùng test examples, tính chênh lệch:

\[
\delta_r=S_r^{(A)}-S_r^{(B)}.
\]

Phân tích chênh lệch theo cặp thường giảm nhiễu do độ khó subset khác nhau. Vẫn cần lặp đủ và tránh chỉ chọn seed có lợi.

### 10.5. Không chỉ dựa vào p-value

Báo:

- Độ lớn chênh lệch.
- Khoảng tin cậy.
- Mức biến thiên giữa seed.
- Số nhãn tiết kiệm để đạt cùng ngưỡng.
- Chi phí tính toán và độ phức tạp triển khai.

Một cải thiện nhỏ nhưng ổn định có thể có ý nghĩa vận hành; một cải thiện lớn nhưng chỉ xuất hiện ở một seed cần được kiểm tra thêm.

## 11. Kiểm soát leakage và contamination

### 11.1. Downstream split

Chia train/validation/test trước khi tạo label subsets. Tất cả subset chỉ lấy từ train pool. Validation và test giữ cố định qua mọi ngân sách.

### 11.2. Pretraining data overlap

Nếu dữ liệu SSL pretraining có chứa downstream validation/test inputs:

- Ghi rõ đây là transductive unlabeled exposure.
- Không dùng downstream labels trong pretraining.
- Phân biệt protocol transductive và inductive.
- Nếu có thể, chạy thêm protocol loại test inputs khỏi pretraining.

Việc dùng test inputs chưa gán nhãn có thể được chấp nhận trong một số thiết lập nghiên cứu, nhưng không tương đương đánh giá inductive nghiêm ngặt.

### 11.3. Label leakage qua checkpoint selection

Không dùng downstream test labels để:

- Chọn SSL checkpoint.
- Chọn layer embedding.
- Chọn projection head hay backbone output.
- Chọn normalization hoặc metric.
- Chọn label subset hoặc seed.
- Chọn threshold hay epoch.

Các quyết định này phải dựa trên train/validation hoặc protocol được định nghĩa trước.

### 11.4. Duplicate và near-duplicate

Nếu cùng ảnh, đoạn audio, tài liệu, người dùng hoặc graph family xuất hiện ở train và test, điểm downstream có thể tăng giả tạo. Deduplicate hoặc group split trước khi lấy subset nhãn.

### 11.5. Leakage từ preprocessing

Scaler, feature selection, PCA, imputation và class weights phải được fit trên dữ liệu train của budget tương ứng. Không fit trên toàn bộ train+validation+test nếu protocol yêu cầu tách biệt. Với feature cache từ encoder đóng băng, embedding test có thể được tính để đánh giá nhưng không được dùng để chọn hyperparameters.

## 12. Các yếu tố làm kết quả so sánh thiếu công bằng

| Yếu tố | Vì sao gây sai lệch | Cách kiểm soát |
|---|---|---|
| Khác subset labels | Một phương pháp nhận mẫu dễ hơn | Dùng cùng sample IDs |
| Khác validation/test | Độ khó benchmark khác nhau | Giữ split cố định |
| Khác backbone size | Capacity khác nhau | So sánh cùng kiến trúc hoặc báo tham số |
| Khác pretraining data | Lượng/thành phần dữ liệu khác nhau | Báo nguồn và số mẫu |
| Khác tuning budget | Một phương pháp được tối ưu kỹ hơn | Giữ số trial và protocol tương đương |
| Khác augmentation | Tạo lợi thế không do representation | Chuẩn hóa hoặc báo rõ |
| Khác số optimizer steps | Mức tối ưu khác nhau | Báo epoch, updates và compute |
| Khác label distribution | Lớp hiếm có thể biến mất | Stratify và báo per-class support |
| Chọn checkpoint bằng test | Test bị biến thành validation | Khóa test trước khi thử |
| Chỉ báo seed tốt nhất | Che giấu variance | Báo mean, std và số seed |

## 13. Diễn giải các hình dạng learning curve

### 13.1. SSL tốt hơn rõ ở low-label, gần nhau ở high-label

Điều này có thể cho thấy SSL encoder cung cấp prior/feature hữu ích, giúp classifier học nhanh khi nhãn ít. Khi có nhiều nhãn, supervised fine-tuning hoặc train from scratch có đủ tín hiệu để học feature riêng cho tác vụ và khoảng cách thu hẹp.

### 13.2. SSL tốt ở mọi ngân sách

Có thể encoder đã học được feature phù hợp, pretraining data gần domain đích hoặc downstream task cần nhiều dữ liệu hơn mức hiện có. Cần kiểm tra thêm các nguồn khởi tạo và độ lớn backbone để tách ảnh hưởng.

### 13.3. Linear probe thấp nhưng fine-tuning cao

Biểu diễn có thể chứa thông tin hữu ích nhưng chưa tuyến tính phân tách. Fine-tuning đã điều chỉnh feature để phù hợp task. Điều này không có nghĩa linear probe vô dụng; hai phép đo phản ánh khả năng khác nhau.

### 13.4. Low-label score dao động mạnh

Khi mỗi lớp chỉ có ít mẫu, một ví dụ có thể ảnh hưởng lớn đến decision boundary. Cần tăng số seed subset, dùng group-aware sampling, báo khoảng tin cậy và kiểm tra per-class support.

### 13.5. Đường cong giảm khi thêm nhãn

Hiện tượng này có thể do tập con không lồng nhau, label noise, distribution shift, hyperparameter không phù hợp hoặc optimizer chưa hội tụ. Với nested subsets đúng, nhiều nhãn hơn không bảo đảm điểm tăng trong từng lần chạy do tối ưu và sampling, nhưng xu hướng giảm lớn cần được điều tra.

## 14. Ví dụ thiết kế thí nghiệm

Giả sử có 12.000 ảnh train thuộc 12 lớp, 2.400 ảnh validation và 3.000 ảnh test. Mục tiêu là so sánh một encoder SSL với một encoder supervised pretrained.

### 14.1. Ngân sách nhãn

| Budget | Số ảnh train mục tiêu | Trung bình mỗi lớp nếu cân bằng |
|---|---:|---:|
| 1% | 120 | 10 |
| 5% | 600 | 50 |
| 10% | 1.200 | 100 |
| 25% | 3.000 | 250 |
| 50% | 6.000 | 500 |
| 100% | 12.000 | 1.000 |

Đây là quy mô minh họa để lập protocol, không phải kết quả thực nghiệm. Cần kiểm tra class counts thực tế trước khi tạo subset.

### 14.2. Các phương pháp

1. Random initialization + train classifier/backbone.
2. Supervised pretrained encoder + frozen linear probe.
3. SSL encoder + frozen linear probe.
4. Supervised pretrained encoder + full fine-tuning.
5. SSL encoder + full fine-tuning.

Có thể thêm partial fine-tuning hoặc k-NN nếu muốn tách sâu hơn khả năng của representation.

### 14.3. Quy trình

1. Khóa train/validation/test split theo image ID hoặc subject/source group.
2. Tạo nested stratified subsets với nhiều seeds.
3. Dùng cùng sample IDs cho mọi phương pháp ở mỗi seed/budget.
4. Fit linear probe và fine-tuning riêng cho từng budget.
5. Chọn hyperparameters/checkpoint bằng validation.
6. Đánh giá test sau khi khóa cấu hình.
7. Tổng hợp mean/std theo seed và vẽ label-efficiency curve.

### 14.4. Bảng kết quả cần điền từ thực nghiệm

| Phương pháp | 1% | 5% | 10% | 25% | 50% | 100% |
|---|---:|---:|---:|---:|---:|---:|
| Random init | Đo | Đo | Đo | Đo | Đo | Đo |
| Supervised linear probe | Đo | Đo | Đo | Đo | Đo | Đo |
| SSL linear probe | Đo | Đo | Đo | Đo | Đo | Đo |
| Supervised fine-tuning | Đo | Đo | Đo | Đo | Đo | Đo |
| SSL fine-tuning | Đo | Đo | Đo | Đo | Đo | Đo |

Không điền số liệu giả định vào bảng báo cáo. Mỗi ô nên là mean ± std hoặc mean kèm confidence interval và số seed.

## 15. Mở rộng protocol sang các modality

### 15.1. Ảnh

Giữ preprocessing, resolution, crop policy và augmentation nhất quán. Nếu ảnh cùng đối tượng có nhiều góc hoặc nhiều crop, group split theo object/subject để tránh near-duplicate leakage.

### 15.2. Văn bản

Kiểm tra duplicate và near-duplicate theo tài liệu hoặc nguồn. Giữ tokenizer cố định giữa các encoder nếu có thể; nếu tokenizer khác, ghi rõ ảnh hưởng của vocabulary và sequence length. Với retrieval, cố định query/gallery pool và positive relevance labels.

### 15.3. Âm thanh

Giữ sample rate, channel policy, crop duration và feature extraction thống nhất. Split theo recording session, speaker hoặc thiết bị khi cần tổng quát hóa sang nguồn thu mới. Các crop chồng lấn từ cùng file phải ở cùng split.

### 15.4. Chuỗi thời gian

Tạo label budgets theo entity/time groups phù hợp. Không random split windows chồng lấn. Với forecasting, mỗi sample phải tuân thủ information set tại forecast origin; normalization và feature selection chỉ fit trên train period.

### 15.5. Đồ thị

Node-level tasks cần định nghĩa transductive hay inductive split. Link prediction phải giữ cạnh validation/test khỏi message-passing graph theo protocol. Graph-level tasks nên split theo graph ID hoặc source family; node/edge labels không được rò rỉ vào pretraining hoặc feature construction ngoài quy định.

## 16. Báo cáo và tái lập

Một báo cáo label-efficiency nên ghi:

- Tên encoder, kiến trúc, embedding dimension và checkpoint.
- Objective SSL hoặc supervised pretraining.
- Nguồn, quy mô và thời điểm dữ liệu pretraining.
- Downstream task và label definition.
- Train/validation/test split IDs hoặc quy tắc tạo split.
- Label budgets, số mẫu thực tế và per-class counts.
- Subset seeds, training seeds và số lần lặp.
- Linear probe/k-NN/partial/full fine-tuning protocol.
- Hyperparameters và tuning budget.
- Metric, averaging rule và threshold policy.
- Mean/std hoặc confidence intervals.
- Compute, latency, memory và số tham số.
- Quy tắc xử lý pretraining overlap và contamination.

Nên lưu subset manifest, config, checkpoint và predictions để tái tạo đường cong. Khi cập nhật dataset hoặc split, tăng version thay vì ghi đè manifest cũ.

## 17. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng số liệu giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Tính label budget

Một tập downstream train có 8.000 mẫu. Tính số mẫu tương ứng với các budget 1%, 5%, 10% và 25%. Nếu có 40 lớp cân bằng, trung bình mỗi lớp ở budget 1% có bao nhiêu mẫu?

### Bài 2 — Phân biệt linear probe và fine-tuning

Một encoder được đóng băng và chỉ huấn luyện linear head. Một thí nghiệm khác cập nhật cả encoder và head. Tên hai protocol là gì và chúng đo những khả năng nào?

### Bài 3 — Tập con lồng nhau

Subset 5% được lấy độc lập với subset 10%, nên có một số mẫu của 5% không nằm trong 10%. Vì sao điều này làm learning curve khó diễn giải? Nên thay bằng cách lấy mẫu nào?

### Bài 4 — Lớp hiếm

Dataset có 10 lớp nhưng budget 1% chỉ tạo ra 2 mẫu tổng cộng. Vì sao accuracy ở budget này không phản ánh đầy đủ chất lượng theo lớp? Đề xuất một protocol thay thế.

### Bài 5 — Chọn checkpoint

Bạn thử 20 learning rates và chọn learning rate có test accuracy cao nhất. Vì sao kết quả test không còn là đánh giá độc lập? Nên chọn bằng tập nào?

### Bài 6 — Đọc learning curve

SSL linear probe đạt điểm cao hơn random init ở 5% và 10%, nhưng hai phương pháp gần bằng nhau ở 100%. Có thể rút ra kết luận gì và điều gì chưa thể kết luận?

### Bài 7 — AULC

Một phương pháp có điểm 0,60 ở \(n=100\) và 0,80 ở \(n=1.000\). Khi tính AULC theo log budget, vì sao khoảng cách 100→1.000 có trọng số theo log chứ không chỉ theo chênh lệch số mẫu 900?

### Bài 8 — Pretraining overlap

Encoder SSL được pretrain trên ảnh chưa gán nhãn, trong đó có cả ảnh test downstream. Nhãn test không được dùng. Đây là protocol nào? Cần báo cáo điều gì và nên có thêm đánh giá nào?

### Bài 9 — Biến thiên giữa seed

Hai encoder có mean Macro F1 lần lượt 0,81 và 0,82, nhưng standard deviation đều là 0,04 trên ba seed. Có đủ cơ sở khẳng định encoder thứ hai tốt hơn không? Nên bổ sung gì?

### Lời giải tự đối chiếu

**Bài 1.** 1% = 80 mẫu; 5% = 400; 10% = 800; 25% = 2.000. Với 40 lớp cân bằng, budget 1% chỉ có trung bình 2 mẫu mỗi lớp.

**Bài 2.** Protocol đầu là frozen linear probe, đo khả năng tuyến tính phân tách của embedding. Protocol sau là full fine-tuning, đo khả năng thích nghi khi cập nhật cả encoder và classifier.

**Bài 3.** Độ khó của các subset thay đổi không chỉ do số nhãn mà còn do thành phần mẫu. Dùng nested subsets: xáo trộn một lần trong mỗi lớp rồi lấy prefix tăng dần để tập nhỏ nằm trong tập lớn.

**Bài 4.** Hai mẫu không thể đại diện cho 10 lớp; một số lớp không có support và accuracy có variance rất lớn. Có thể dùng fixed-shot per class, tăng budget tối thiểu hoặc thiết kế few-shot episodes với số support/query rõ ràng.

**Bài 5.** Test đã tham gia chọn hyperparameter nên bị biến thành validation. Chọn learning rate bằng validation; chỉ chạy test sau khi khóa cấu hình.

**Bài 6.** Kết quả gợi ý SSL có label efficiency tốt hơn trong low-label regime; khi đủ nhãn, random-init có thể bắt kịp trong thí nghiệm này. Chưa thể kết luận SSL luôn tốt hơn ở ít nhãn hoặc tương đương ở mọi dataset nếu chưa có nhiều seed, split và benchmark.

**Bài 7.** Trục log budget xem tăng gấp 10 lần là một khoảng tương đương. Điều này phù hợp khi label budgets trải nhiều bậc độ lớn và phản ánh mức tăng tương đối về số nhãn.

**Bài 8.** Đây là transductive unlabeled exposure vì encoder đã nhìn thấy input test nhưng không dùng labels. Cần công bố overlap và protocol; nên chạy thêm inductive evaluation loại test inputs khỏi pretraining để đo tổng quát hóa nghiêm ngặt hơn.

**Bài 9.** Chưa đủ cơ sở từ ba seed và độ lệch chuẩn lớn so với chênh lệch mean. Cần thêm seed/subset repeats, so sánh paired trên cùng subsets và báo confidence interval của chênh lệch.

## 18. Checklist đánh giá chất lượng biểu diễn theo số nhãn

- [ ] Đã định nghĩa downstream task và metric chính.
- [ ] Train/validation/test split được khóa trước khi tạo label subsets.
- [ ] Label budgets có cả tỷ lệ và số mẫu thực tế.
- [ ] Đã kiểm tra per-class counts và class imbalance.
- [ ] Các subset là nested hoặc có protocol lấy mẫu rõ ràng.
- [ ] Có nhiều subset seeds và training seeds.
- [ ] Mọi phương pháp dùng cùng sample IDs tại từng budget.
- [ ] Đã phân biệt linear probe, k-NN và fine-tuning.
- [ ] Encoder và projection output được định nghĩa rõ.
- [ ] Normalization/scaler chỉ fit trên train subset hiện tại.
- [ ] Validation được dùng để chọn hyperparameters/checkpoint.
- [ ] Test chỉ dùng cho báo cáo cuối.
- [ ] Random-init và baseline pretrained phù hợp được đưa vào so sánh.
- [ ] Kiến trúc, pretraining data và compute được báo cáo.
- [ ] Đã kiểm tra overlap/contamination của pretraining corpus.
- [ ] Có label-efficiency curve và từng điểm budget.
- [ ] AULC dùng cùng miền log-budget khi so sánh.
- [ ] Có mean/std hoặc confidence interval và số lần lặp.
- [ ] Metric phù hợp single-label, multi-label, regression, retrieval hoặc graph task.
- [ ] Đã đánh giá robustness và domain shift nếu mục tiêu yêu cầu.
- [ ] Lưu subset manifests, seeds, configs và checkpoint để tái lập.

**Ghi nhớ:** Chất lượng biểu diễn cần được đánh giá ở nhiều ngân sách nhãn downstream. Frozen linear probe đo linear separability; k-NN đo cấu trúc lân cận; fine-tuning đo khả năng thích nghi. Tạo các subset nhãn lồng nhau, giữ cùng sample IDs giữa phương pháp và lặp nhiều seed. Vẽ label-efficiency curve, báo từng budget cùng độ bất định; AULC theo log-budget chỉ là chỉ số tóm tắt và không thay thế đường cong. Giữ validation riêng để tuning, khóa test, công bố pretraining overlap và kiểm soát compute. Kết luận tốt phải cho biết **mô hình cần bao nhiêu nhãn để đạt chất lượng mục tiêu, ổn định đến đâu và trong protocol nào**.
