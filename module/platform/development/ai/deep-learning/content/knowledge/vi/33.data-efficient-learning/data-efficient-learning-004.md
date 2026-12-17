# Few-shot learning, episodic training và prototypical network

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích few-shot learning và phân biệt N-way K-shot với supervised learning thông thường.
2. Mô tả episode gồm support set và query set, cùng vai trò của meta-train, meta-validation và meta-test classes.
3. Giải thích episodic training như cách mô phỏng tác vụ few-shot trong quá trình học biểu diễn.
4. Dẫn xuất prototypical network từ embedding space, class prototype và khoảng cách đến prototype.
5. Tính prototype, logits, xác suất lớp và query loss bằng squared Euclidean distance.
6. Triển khai episode sampler, prototypical loss và training/evaluation loop bằng PyTorch.
7. Thiết kế benchmark công bằng với class-disjoint splits, cùng support/query episodes và nhiều random seeds.
8. Đánh giá accuracy, macro-F1, confidence intervals, calibration và độ nhạy theo N-way/K-shot.

Bài thuộc chương **Học ít dữ liệu** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Few-shot learning hướng tới khả năng nhận diện hoặc thích nghi với lớp/tác vụ mới khi chỉ có rất ít ví dụ gán nhãn. Thay vì chỉ học một bộ phân loại cố định trên các lớp đã biết, mô hình được huấn luyện để giải các episode có cấu trúc giống bài toán few-shot lúc triển khai.

> **Ý chính:** Trong một episode N-way K-shot, support set có K ví dụ gán nhãn cho mỗi trong N lớp; query set chứa các ví dụ cần phân loại từ chính N lớp đó. Prototypical network mã hóa support samples thành embeddings, lấy trung bình embedding mỗi lớp làm prototype rồi phân loại query theo khoảng cách đến các prototype. Episodic training giúp mô hình học representation phù hợp với quy trình này.

## 1. Few-shot learning là gì?

Few-shot learning (FSL) là thiết lập học máy trong đó mô hình phải thực hiện một tác vụ mới với rất ít ví dụ có nhãn. Trong classification, các lớp ở test thường là những lớp chưa xuất hiện trong meta-training.

Các thuật ngữ:

- **N-way:** số lớp xuất hiện trong một task/episode.
- **K-shot:** số ví dụ có nhãn cho mỗi lớp trong support set.
- **Support set:** các ví dụ có nhãn được phép dùng để thích nghi hoặc xây dựng classifier trong episode.
- **Query set:** các ví dụ dùng để đánh giá khả năng phân loại của episode.
- **Episode:** một tác vụ few-shot được lấy mẫu, gồm support set và query set.

Ví dụ 5-way 1-shot có 5 lớp, mỗi lớp chỉ có một ví dụ support. 5-way 5-shot có 5 lớp và 5 support examples mỗi lớp.

### 1.1. Khác nhau giữa few-shot, one-shot và zero-shot

- **Zero-shot:** không có ví dụ gán nhãn của lớp mới; mô hình cần metadata, mô tả ngữ nghĩa hoặc prior đã học để dự đoán.
- **One-shot:** một ví dụ support cho mỗi lớp.
- **Few-shot:** một số ít ví dụ support cho mỗi lớp.
- **Low-data supervised learning:** có ít dữ liệu nhưng các lớp có thể đã xuất hiện trong train; không nhất thiết là class-disjoint few-shot setting.

Khi báo kết quả, cần nói rõ đây là few-shot trên lớp mới, domain mới hay chỉ là giảm tỷ lệ dữ liệu train của các lớp quen thuộc. Ba thiết lập này đo các năng lực khác nhau.

## 2. Episode: support set và query set

Một episode \(T\) có thể viết:

\[
T=(S,Q),
\]

trong đó support set:

\[
S=\{(x_i,y_i)\}_{i=1}^{N K}
\]

và query set:

\[
Q=\{(x_j^q,y_j^q)\}_{j=1}^{N Q}.
\]

Ở đây \(N\) là số lớp, \(K\) là số support samples mỗi lớp và \(Q\) là số query samples mỗi lớp. Nhãn trong một episode thường được remap về \(0,\ldots,N-1\), không phụ thuộc ID lớp toàn cục trong dataset.

### 2.1. Ví dụ 3-way 2-shot

Giả sử episode chọn ba lớp A, B và C:

| Lớp | Support examples | Query examples |
|---|---:|---:|
| A | 2 | 4 |
| B | 2 | 4 |
| C | 2 | 4 |
| **Tổng** | **6** | **12** |

Mô hình chỉ được dùng sáu support labels để tạo classifier cho episode. Query labels được giữ lại để tính loss khi meta-training hoặc đo metric khi meta-test; chúng không được dùng để xây prototype.

### 2.2. Vì sao query set cần tách riêng?

Nếu dùng query labels để tạo prototype, chọn threshold hoặc điều chỉnh classifier trong chính episode đang đánh giá, kết quả sẽ bị leakage. Support là dữ liệu thích nghi; query là dữ liệu đánh giá.

Trong meta-training, query labels được dùng tính episodic loss để cập nhật encoder qua nhiều episode. Trong meta-test, query labels chỉ dùng sau khi dự đoán để tính metric.

## 3. Episodic training

Episodic training mô phỏng quy trình triển khai ngay trong training:

1. Lấy mẫu N lớp từ meta-training classes.
2. Lấy K support examples và Q query examples cho mỗi lớp.
3. Dùng support set để xây dựng classifier/representation cho episode.
4. Dự đoán nhãn query samples.
5. Tính query loss và cập nhật tham số meta-model.
6. Lặp lại với các episode khác nhau.

Mục tiêu tổng quát:

\[
\boxed{
\min_\theta
\mathbb E_{T\sim p_{\mathrm{meta-train}}(T)}
[\mathcal L_T(\theta)].
}
\]

Mô hình học một representation hoặc quy tắc thích nghi hoạt động tốt trên phân phối episode, thay vì chỉ tối ưu một classifier cố định cho toàn bộ base classes.

### 3.1. Meta-train, meta-validation và meta-test

Trong class-disjoint few-shot classification, chia lớp thành ba nhóm không giao nhau:

- **Meta-train/base classes:** dùng tạo episodes và cập nhật mô hình.
- **Meta-validation/validation classes:** dùng chọn kiến trúc, hyperparameters, checkpoint và episode protocol.
- **Meta-test/novel classes:** chỉ dùng đánh giá cuối cùng.

Các ảnh hoặc bản ghi từ cùng một đối tượng/group cũng cần được tách phù hợp. Ví dụ, nhiều ảnh của cùng một bệnh nhân hoặc nhiều frame của cùng video không nên rơi vào các split khác nhau nếu mục tiêu là generalize sang bệnh nhân/video mới.

### 3.2. Distribution shift giữa các nhóm lớp

Nếu meta-train classes và meta-test classes rất khác nhau về domain hoặc độ khó, kết quả phản ánh cả class generalization lẫn distribution shift. Cần mô tả cách chọn class splits và có thể lặp nhiều class splits nếu dataset cho phép.

## 4. Prototypical network

Prototypical network (ProtoNet) học một embedding function:

\[
f_\theta:\mathcal X\rightarrow\mathbb R^d.
\]

Mỗi input được ánh xạ thành vector biểu diễn:

\[
z=f_\theta(x).
\]

Trong mỗi episode, prototype của lớp \(k\) là trung bình embeddings của support examples thuộc lớp đó:

\[
\boxed{
c_k=\frac{1}{|S_k|}
\sum_{(x_i,y_i)\in S_k}f_\theta(x_i).
}
\]

Trong thiết lập N-way K-shot cân bằng, \(|S_k|=K\).

### 4.1. Vì sao dùng trung bình?

Prototype là tâm (centroid) của support embeddings trong metric space. Với squared Euclidean distance, mean là điểm tối thiểu hóa tổng bình phương khoảng cách đến các embeddings trong lớp:

\[
c_k=\arg\min_c\sum_{i:y_i=k}\|f_\theta(x_i)-c\|_2^2.
\]

Giả định trực giác là embeddings của cùng lớp tạo thành cụm tương đối gọn, và query có thể được gán vào prototype gần nhất.

### 4.2. Khoảng cách query đến prototype

Với query \(x\), embedding \(z=f_\theta(x)\). Khoảng cách squared Euclidean tới prototype \(k\):

\[
d(z,c_k)=\|z-c_k\|_2^2.
\]

Logits và xác suất:

\[
\boxed{
p_\theta(y=k\mid x,S)=
\frac{\exp(-d(f_\theta(x),c_k))}
{\sum_{k'=1}^{N}\exp(-d(f_\theta(x),c_{k'}))}.
}
\]

Có thể thêm temperature \(\tau>0\):

\[
p_\theta(y=k\mid x,S)=
\operatorname{softmax}_k\left(-\frac{d(z,c_k)}{\tau}\right).
\]

Temperature điều chỉnh độ sắc của phân phối. \(\tau\) nhỏ làm logits chênh lệch có ảnh hưởng mạnh hơn; cần chọn trên meta-validation.

### 4.3. Episodic query loss

Với query set \(Q\), loss cross entropy:

\[
\boxed{
\mathcal L_T(\theta)=
-\frac{1}{|Q|}
\sum_{(x,y)\in Q}
\log p_\theta(y\mid x,S).
}
\]

Gradient đi qua query embeddings và prototypes, vì prototypes được tính từ support embeddings. Do đó encoder học cách tổ chức không gian sao cho các query cùng lớp gần prototype và khác lớp xa prototype.

## 5. Ví dụ tính prototype và dự đoán

Giả sử embeddings trong một episode 2-way:

\[
S_A=\{(1,1),(1,3)\},\qquad
S_B=\{(5,1),(5,3)\}.
\]

Prototype:

\[
c_A=(1,2),\qquad c_B=(5,2).
\]

Với query embedding \(z_q=(2,2)\):

\[
d(z_q,c_A)=(2-1)^2+(2-2)^2=1,
\]

\[
d(z_q,c_B)=(2-5)^2+(2-2)^2=9.
\]

Query gần prototype A hơn nên dự đoán lớp A. Với temperature bằng 1:

\[
p(A\mid z_q)=\frac{e^{-1}}{e^{-1}+e^{-9}}
\approx0,9997.
\]

Đây là ví dụ hình học trong embedding space; chất lượng thực tế phụ thuộc encoder học được và cách phân phối lớp trong episode.

## 6. Khoảng cách và hình học embedding

Squared Euclidean distance là lựa chọn chuẩn trong ProtoNet gốc. Một số lựa chọn khác:

- **Euclidean distance:** căn bậc hai squared distance; monotonic với squared distance nên thứ tự nearest prototype giống nhau, nhưng softmax probabilities có thể khác.
- **Cosine distance/similarity:** phù hợp khi hướng vector quan trọng hơn norm; thường cần L2-normalization.
- **Learned Mahalanobis metric:** học ma trận/biến đổi tuyến tính để định hình metric space.

Thay distance metric làm thay đổi objective và hình học mà encoder cần học. Phải ghi rõ metric, normalization và temperature khi báo kết quả.

### 6.1. Vì sao squared Euclidean hữu ích?

Nó tính nhanh, khả vi và prototype mean có diễn giải rõ. Với embedding được học episodically, encoder có thể điều chỉnh scale và orientation để làm các lớp dễ phân tách bằng centroid.

### 6.2. Giới hạn của một prototype mỗi lớp

Nếu một lớp có nhiều sub-modes, mean prototype có thể nằm giữa các cụm và không đại diện tốt cho ví dụ nào. Outlier trong support set cũng kéo centroid lệch. Có thể cân nhắc multiple prototypes, clustering, robust aggregation hoặc phương pháp metric/meta-learning khác; cần so sánh bằng validation.

## 7. PyTorch: lấy mẫu N-way K-shot episode

Hàm sau nhận vector labels toàn cục và danh sách indices thuộc split đang lấy episode. Chỉ các indices trong danh sách đó mới được lấy mẫu. Mỗi lớp phải có ít nhất \(K+Q\) examples trong split. Nhãn trả về được remap về local labels từ 0 đến N-1.

~~~python
import torch


def sample_episode_indices(
    labels,
    split_indices,
    n_way,
    k_shot,
    q_query,
    generator=None,
):
    labels = torch.as_tensor(labels).detach().cpu()
    split_indices = torch.as_tensor(
        split_indices, dtype=torch.long
    ).detach().cpu()
    if labels.ndim != 1:
        raise ValueError("labels phải là vector một chiều")
    if split_indices.ndim != 1 or split_indices.numel() == 0:
        raise ValueError("split_indices phải là vector không rỗng")
    if split_indices.min() < 0 or split_indices.max() >= labels.numel():
        raise ValueError("split_indices nằm ngoài miền labels")
    if torch.unique(split_indices).numel() != split_indices.numel():
        raise ValueError("split_indices có phần tử trùng")
    if n_way < 2 or k_shot < 1 or q_query < 1:
        raise ValueError("cần n_way >= 2, k_shot và q_query >= 1")

    split_labels = labels[split_indices]
    classes, counts = torch.unique(split_labels, return_counts=True)
    eligible = classes[counts >= k_shot + q_query]
    if eligible.numel() < n_way:
        raise ValueError("không đủ lớp có K+Q examples cho episode")

    class_order = torch.randperm(
        eligible.numel(), generator=generator
    )[:n_way]
    selected_classes = eligible[class_order]

    support_indices = []
    query_indices = []
    support_targets = []
    query_targets = []

    for local_label, class_id in enumerate(selected_classes):
        candidates = split_indices[split_labels == class_id]
        order = torch.randperm(candidates.numel(), generator=generator)
        chosen = candidates[order[:k_shot + q_query]]

        support_indices.append(chosen[:k_shot])
        query_indices.append(chosen[k_shot:])
        support_targets.append(
            torch.full((k_shot,), local_label, dtype=torch.long)
        )
        query_targets.append(
            torch.full((q_query,), local_label, dtype=torch.long)
        )

    return (
        torch.cat(support_indices),
        torch.cat(support_targets),
        torch.cat(query_indices),
        torch.cat(query_targets),
        selected_classes,
    )
~~~

Hàm này dành cho single-label classification và trả về indices toàn cục để index tensor inputs. Với group-aware data, cần tạo split indices theo group trước khi gọi sampler; nếu có nhiều ảnh từ cùng identity, nên lấy mẫu theo identity để tránh support/query leakage. Generator truyền vào cần là CPU generator vì sampler thao tác trên CPU. Với multilabel tasks, cần sampler chuyên biệt.

## 8. PyTorch: prototypical network và loss

Encoder bên dưới là MLP minh họa cho vector inputs. Với ảnh có thể thay bằng CNN/ViT; với audio, text hoặc time series có thể thay bằng encoder tương ứng.

~~~python
import torch
from torch import nn
import torch.nn.functional as F


class ProtoNet(nn.Module):
    def __init__(self, input_dim, hidden_dim=256, embedding_dim=64):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, embedding_dim),
        )

    def forward(self, x):
        return self.encoder(x)


def compute_prototypes(support_embeddings, support_labels, n_way):
    prototypes = []
    for class_id in range(n_way):
        class_embeddings = support_embeddings[
            support_labels == class_id
        ]
        if class_embeddings.size(0) == 0:
            raise ValueError("support set thiếu ít nhất một lớp")
        prototypes.append(class_embeddings.mean(dim=0))
    return torch.stack(prototypes, dim=0)


def prototypical_logits(
    query_embeddings,
    prototypes,
    temperature=1.0,
):
    if temperature <= 0:
        raise ValueError("temperature phải lớn hơn 0")
    distances = torch.sum(
        (query_embeddings[:, None, :] - prototypes[None, :, :]) ** 2,
        dim=-1,
    )
    return -distances / temperature


def prototypical_loss(
    model,
    support_x,
    support_y,
    query_x,
    query_y,
    n_way,
    temperature=1.0,
):
    support_embeddings = model(support_x)
    query_embeddings = model(query_x)
    prototypes = compute_prototypes(
        support_embeddings, support_y, n_way
    )
    logits = prototypical_logits(
        query_embeddings, prototypes, temperature
    )
    loss = F.cross_entropy(logits, query_y)
    accuracy = (logits.argmax(dim=1) == query_y).float().mean()
    return loss, accuracy
~~~

Prototype được tính từ support embeddings trong mỗi episode; query labels chỉ đi vào cross entropy. Không dùng query embeddings để cập nhật prototype trong inductive evaluation.

## 9. PyTorch: episodic training step

Giả sử all_inputs là tensor chứa các mẫu được đánh index theo cùng thứ tự với all_labels; train_indices là danh sách indices toàn cục thuộc meta-training split. Nhờ vậy sampler chỉ chọn trong split được phép nhưng vẫn trả indices dùng trực tiếp để lấy hàng từ all_inputs. Nếu đã tạo tensor chỉ chứa train subset, hãy dùng labels tương ứng của subset và train_indices là dãy từ 0 đến số mẫu trừ 1.

~~~python
def train_episode(
    model,
    all_inputs,
    all_labels,
    train_indices,
    optimizer,
    n_way,
    k_shot,
    q_query,
    device,
    generator=None,
    temperature=1.0,
):
    model.train()
    s_idx, s_y, q_idx, q_y, _ = sample_episode_indices(
        all_labels, train_indices, n_way, k_shot, q_query, generator
    )

    support_x = all_inputs[s_idx.to(all_inputs.device)].to(device)
    query_x = all_inputs[q_idx.to(all_inputs.device)].to(device)
    support_y = s_y.to(device)
    query_y = q_y.to(device)

    optimizer.zero_grad(set_to_none=True)
    loss, accuracy = prototypical_loss(
        model,
        support_x,
        support_y,
        query_x,
        query_y,
        n_way,
        temperature,
    )
    loss.backward()
    optimizer.step()
    return {
        "loss": float(loss.detach().cpu()),
        "query_accuracy": float(accuracy.detach().cpu()),
    }
~~~

Training loop có thể lấy nhiều episodes cho mỗi epoch:

~~~python
def train_meta_epoch(
    model,
    inputs,
    labels,
    train_indices,
    optimizer,
    episodes_per_epoch,
    n_way,
    k_shot,
    q_query,
    device,
    generator=None,
):
    if episodes_per_epoch < 1:
        raise ValueError("episodes_per_epoch phải >= 1")
    totals = {"loss": 0.0, "query_accuracy": 0.0}
    for _ in range(episodes_per_epoch):
        metrics = train_episode(
            model, inputs, labels, train_indices, optimizer,
            n_way, k_shot, q_query, device, generator
        )
        for key in totals:
            totals[key] += metrics[key]
    return {
        key: value / episodes_per_epoch
        for key, value in totals.items()
    }
~~~

Đây là baseline in-memory cho tensor inputs. Dataset lớn có thể dùng Dataset/DataLoader hoặc cache embeddings; nếu cache embeddings, phải bảo đảm encoder đang frozen và cache được tạo bằng checkpoint/preprocessing đúng. Với fine-tuning, cache embeddings cũ không còn hợp lệ sau khi encoder cập nhật.

## 10. Đánh giá trên novel classes

Ở meta-test, tạo episodes bằng cùng sampler nhưng truyền indices của meta-test split. Không truyền toàn bộ dataset indices:

1. Chọn N novel classes từ meta-test split.
2. Lấy K support examples/class và Q query examples/class.
3. Tính prototypes chỉ từ support set.
4. Dự đoán query labels.
5. Lặp qua nhiều episodes và class combinations.
6. Tổng hợp metric cùng độ bất định.

Không cập nhật encoder bằng meta-test query labels. Nếu cho phép fine-tune từ support labels, phải định nghĩa rõ adaptation procedure và áp dụng nhất quán cho mọi method.

### 10.1. Inductive và transductive evaluation

- **Inductive:** dự đoán từng query chỉ dựa trên support set và chính query đó; không dùng phân bố các query khác để điều chỉnh classifier.
- **Transductive:** có thể dùng toàn bộ unlabeled query set để suy luận cấu trúc, normalize hoặc refine predictions.

Transductive methods có thể cải thiện kết quả, nhưng phải báo rõ và không so trực tiếp với inductive methods như thể cùng protocol.

## 11. Các baseline cần có

ProtoNet nên được so sánh với baseline phù hợp:

- **Nearest neighbor:** dùng embedding và gán nhãn theo support sample gần nhất.
- **Nearest centroid:** dùng trung bình support embeddings, có thể với encoder pretrained cố định.
- **Linear classifier/ridge regression:** fit classifier từ support set.
- **Fine-tuning:** cập nhật một phần hoặc toàn bộ backbone từ support labels.
- **Scratch episodic model:** học episodically từ random initialization nếu compute cho phép.
- **Pretrained frozen encoder:** dùng representation pretrained rồi đánh giá bằng một classifier đơn giản.

Đảm bảo các phương pháp dùng cùng support/query episodes, cùng backbone khi câu hỏi nghiên cứu yêu cầu cô lập tác động của algorithm, cùng preprocessing và cùng tuning budget.

## 12. N-way K-shot ảnh hưởng kết quả

Hiệu năng thường thay đổi theo N và K:

- K tăng cung cấp nhiều support examples hơn, prototype thường ổn định hơn.
- N tăng làm số lớp cạnh tranh nhiều hơn, classification khó hơn.
- Q tăng làm query loss/accuracy của episode ít phụ thuộc một vài query points hơn, nhưng không làm tăng số support labels.

Không so sánh hai bài báo chỉ qua accuracy nếu N-way, K-shot, query count hoặc class split khác nhau. Ghi rõ cấu hình episode và số episodes test.

### 12.1. Query count

Query examples dùng để đo hiệu năng trong episode. Trong meta-training, nhiều query examples cung cấp tín hiệu gradient phong phú hơn; trong meta-test, số query lớn hơn có thể làm ước lượng episode accuracy ổn định hơn nhưng không làm support set giàu thông tin hơn.

## 13. Chọn metric đánh giá

Với balanced N-way episodes, accuracy trung bình là metric phổ biến:

\[
\operatorname{Accuracy}_T=
\frac{1}{|Q|}
\sum_{(x,y)\in Q}\mathbf 1[\hat y(x)=y].
\]

Nên bổ sung khi phù hợp:

- Macro-F1/per-class recall nếu query distribution mất cân bằng.
- Confusion matrix qua episode-local labels.
- Calibration/ECE hoặc Brier score nếu xác suất được dùng trong quyết định.
- Accuracy theo N-way, K-shot và class split.
- Adaptation time và inference latency.

Nếu mỗi episode có số query bằng nhau trên mỗi lớp, accuracy trong episode tương đương macro recall của các lớp episode đó. Nếu số query không cân bằng, báo cả accuracy và macro-F1.

## 14. Confidence intervals và độ ổn định

Kết quả few-shot phụ thuộc mạnh vào lớp được chọn và support examples:

- Episode seed: chọn class combination và examples.
- Support seed: ví dụ nào được đưa vào support.
- Model seed: khởi tạo và stochastic training.
- Class split: cách chia base/validation/novel classes.

Chạy nhiều episodes và nếu có thể nhiều class splits/model seeds. Báo mean và confidence interval, đồng thời mô tả đơn vị resampling.

Ước lượng đơn giản nếu episodes gần độc lập:

\[
\bar a\pm1.96\frac{s_a}{\sqrt{E}},
\]

trong đó \(E\) là số episodes, \(\bar a\) là accuracy trung bình và \(s_a\) là độ lệch chuẩn giữa episodes. Nhưng episodes thường tái sử dụng cùng classes/examples nên không độc lập hoàn toàn; bootstrap theo class split hoặc repeated independent runs có thể phù hợp hơn. Ghi rõ phương pháp CI thay vì chỉ ghi “95% CI”.

## 15. Rủi ro leakage và lỗi protocol

Các lỗi phổ biến:

- Cùng identity/object/session xuất hiện ở meta-train và meta-test.
- Query examples được dùng tạo prototype.
- Dùng meta-test labels để chọn checkpoint, temperature hoặc distance metric.
- Chọn class splits sau khi xem kết quả.
- Cache embeddings được tạo từ model đã nhìn thấy test data.
- Few-shot test episodes lấy từ lớp đã xuất hiện trong meta-training nhưng vẫn báo là novel-class evaluation.
- Transductive inference được so với inductive baseline mà không nêu khác biệt.

Với dữ liệu video/audio/time series, split theo entity/session/time trước khi tạo windows và episodes. Với ảnh, kiểm tra duplicate/near-duplicate và identity overlap.

## 16. Các biến thể và mở rộng

### 16.1. Multiple prototypes

Nếu một lớp có nhiều mode, có thể dùng nhiều prototypes cho mỗi lớp. Query được so với prototype gần nhất hoặc tổng hợp xác suất qua các prototypes. Số prototypes cần chọn bằng validation.

### 16.2. Learned distance

Thay squared Euclidean bằng cosine hoặc learned metric. Cần giữ cùng validation protocol và không tune trên novel test classes.

### 16.3. Semi-supervised few-shot

Có thể bổ sung unlabeled examples trong episode. Khi đó cần phân biệt rõ support labels, unlabeled query/pool và evaluation queries. Nếu dùng query pool transductively, phải công bố.

### 16.4. Augmentation

Augmentation giúp tăng robustness khi support set nhỏ, nhưng phải phù hợp modality và không làm đổi nhãn. Với ảnh có thể crop/color jitter; với audio có thể time masking/noise; với time series có thể jitter/scale/warp nếu bất biến đó hợp lý.

## 17. PyTorch: đánh giá nhiều episodes

Ví dụ sau tính accuracy trung bình và độ lệch chuẩn trên danh sách episodes đã tạo từ meta-test classes. Mỗi episode là tuple (support_idx, support_y, query_idx, query_y). Model ở eval mode và query labels chỉ dùng tính metric.

~~~python
import numpy as np
import torch


@torch.inference_mode()
def evaluate_episodes(
    model,
    inputs,
    episodes,
    n_way,
    device,
    temperature=1.0,
):
    model.eval()
    accuracies = []
    for support_idx, support_y, query_idx, query_y in episodes:
        support_x = inputs[support_idx.to(inputs.device)].to(device)
        query_x = inputs[query_idx.to(inputs.device)].to(device)
        support_y = support_y.to(device)
        query_y = query_y.to(device)

        support_embeddings = model(support_x)
        query_embeddings = model(query_x)
        prototypes = compute_prototypes(
            support_embeddings, support_y, n_way
        )
        logits = prototypical_logits(
            query_embeddings, prototypes, temperature
        )
        accuracy = (logits.argmax(dim=1) == query_y).float().mean()
        accuracies.append(float(accuracy.cpu()))

    if not accuracies:
        raise ValueError("cần ít nhất một episode để đánh giá")
    values = np.asarray(accuracies, dtype=np.float64)
    mean = float(values.mean())
    std = float(values.std(ddof=1)) if len(values) > 1 else 0.0
    ci95_normal = (
        1.96 * std / np.sqrt(len(values))
        if len(values) > 1 else float("nan")
    )
    return {
        "mean_accuracy": mean,
        "episode_std": std,
        "ci95_normal_approx": ci95_normal,
        "num_episodes": len(values),
    }
~~~

Khoảng trên là normal approximation trên episode scores và có thể lạc quan nếu episodes dùng lại classes/examples. Với benchmark quan trọng, bổ sung bootstrap theo class splits hoặc lặp độc lập nhiều lần. Episodes phải được tạo từ meta-test classes tách biệt, không lấy từ meta-training sampler.

## 18. Thiết kế benchmark few-shot công bằng

Khi so sánh ProtoNet với baseline:

1. Công bố dataset, class split và group/identity split.
2. Công bố N-way, K-shot, query count và số test episodes.
3. Dùng cùng episode definitions/support/query IDs cho các phương pháp.
4. Cùng backbone/pretraining data khi muốn so sánh thuật toán.
5. Ghi rõ pretrained weights có từng nhìn thấy novel classes/images hay không.
6. Tune temperature, distance metric và hyperparameters trên meta-validation classes.
7. Báo inductive hay transductive inference.
8. Báo mean, CI, model seeds và class split repetitions.
9. Báo parameter count, adaptation time, inference latency và memory.

Không nên chỉ báo một con số accuracy 5-way 1-shot mà thiếu số episodes, split protocol và nguồn pretrained checkpoint.

## 19. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nhầm N-way với K-shot | Mô tả sai độ khó episode | N là số lớp, K là support/class |
| Query labels dùng tạo prototype | Leakage | Prototype chỉ dùng support embeddings |
| Meta-test classes xuất hiện trong meta-train | Không còn novel-class evaluation | Class-disjoint split |
| Support/query trùng identity | Đánh giá quá lạc quan | Group/identity split trước episode sampling |
| Không remap global labels | Cross entropy target sai range | Remap episode labels về 0..N-1 |
| Một class không có đủ K+Q samples | Episode không hợp lệ | Kiểm tra eligibility trước sampling |
| Chỉ train một episode pattern | Overfit episode configuration | Randomize classes và examples |
| Temperature tune trên test | Leakage | Tune trên meta-validation |
| So sánh khác N-way/K-shot | Accuracy không cùng protocol | Giữ episode settings giống nhau |
| Báo CI theo episodes độc lập dù reuse classes | Underestimate uncertainty | Bootstrap theo class split/repeated runs |
| Không ghi pretrained data | Không đánh giá được overlap | Công bố checkpoint/corpus nếu biết |
| Dùng query pool transductive mà không báo | So sánh không công bằng | Nêu rõ inductive/transductive |

## 20. Bài tập tự kiểm tra

### Bài 1 — Diễn giải episode

Một episode 4-way 3-shot có 5 query examples mỗi lớp.

1. Có bao nhiêu support examples?
2. Có bao nhiêu query examples?
3. Query labels được dùng ở đâu trong meta-training và meta-test?

### Bài 2 — Tính prototype

Support embeddings của lớp A là (1,2), (3,2), (2,5).

1. Tính prototype \(c_A\).
2. Nếu query embedding là (2,3), tính squared Euclidean distance đến prototype.
3. Nêu giả định hình học đằng sau cách phân loại này.

### Bài 3 — Phân loại bằng hai prototypes

Cho \(c_A=(1,1)\), \(c_B=(4,1)\) và query \(z=(2,1)\).

1. Tính hai squared distances.
2. Query được gán lớp nào?
3. Nếu tăng temperature, phân phối softmax thay đổi thế nào?

### Bài 4 — Class-disjoint split

Dataset có 100 classes. Bạn dùng 64 classes meta-train, 16 meta-validation và 20 meta-test.

1. Vì sao các class sets cần rời nhau?
2. Nếu cùng một identity xuất hiện trong nhiều class/split thì cần kiểm tra gì?
3. Meta-validation được phép dùng để chọn những tham số nào?

### Bài 5 — Episodic training

1. Vì sao mỗi training iteration lấy một episode thay vì batch classification thông thường?
2. Loss được tính trên support hay query?
3. Gradient có truyền qua prototype không? Giải thích.

### Bài 6 — Inductive và transductive

Một phương pháp dùng toàn bộ unlabeled query embeddings để điều chỉnh prototypes trước khi phân loại.

1. Đây là inductive hay transductive?
2. Vì sao phải báo riêng protocol?
3. Có thể so trực tiếp accuracy với ProtoNet inductive không?

### Bài 7 — Confidence interval

Một benchmark có 100 episodes, mean accuracy 0,72 và episode standard deviation 0,10.

1. Tính normal-approximation 95% CI half-width.
2. Vì sao CI này có thể đánh giá thấp uncertainty?
3. Nêu một cách resampling phù hợp hơn khi episodes dùng lại classes.

### Bài 8 — Thiết kế benchmark

Bạn muốn đánh giá ProtoNet cho nhận dạng 10 loài mới, mỗi loài chỉ có 1, 5 hoặc 10 ảnh support.

1. Thiết kế meta-train/validation/test class splits.
2. Định nghĩa episode N-way K-shot và query set.
3. Chọn baseline và metric.
4. Kiểm soát identity/near-duplicate leakage thế nào?
5. Báo uncertainty và compute ra sao?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Support \(=4\times3=12\). Query \(=4\times5=20\). Meta-training dùng query labels để tính episodic loss; meta-test chỉ dùng sau dự đoán để tính metric.

**Bài 2.** Prototype \(c_A=((1+3+2)/3,(2+2+5)/3)=(2,3)\). Query trùng prototype nên squared distance bằng 0. Giả định mỗi lớp có thể được đại diện bởi một centroid trong embedding space.

**Bài 3.** \(d_A=1\), \(d_B=4\), nên dự đoán A. Temperature lớn làm softmax phẳng hơn, xác suất ít cực đoan hơn.

**Bài 4.** Class-disjoint split đo khả năng generalize sang novel classes. Kiểm tra identity, source, session và duplicate/near-duplicate overlap. Meta-validation dùng chọn checkpoint, temperature, distance metric, architecture và hyperparameters; không dùng meta-test labels.

**Bài 5.** Episode mô phỏng tác vụ test-time few-shot. Loss tính trên query samples vì support dùng xây classifier/prototypes. Gradient truyền qua prototype vì prototype là mean của support embeddings và phụ thuộc encoder parameters.

**Bài 6.** Đây là transductive inference vì dùng tập query không nhãn cùng lúc. Phải báo vì nó khai thác phân phối query pool. Không nên so như cùng protocol với inductive ProtoNet; cần chạy baseline transductive hoặc trình bày riêng.

**Bài 7.** Half-width \(=1,96\times0,10/\sqrt{100}=0,0196\). Episodes có thể dùng lại classes/examples nên không độc lập. Bootstrap theo class splits hoặc lặp independent class splits/model seeds.

**Bài 8.** Giữ 10 novel classes ngoài meta-train; dùng class-disjoint validation để chọn hyperparameters. Test episodes có thể là 10-way 1/5/10-shot với query examples độc lập support. So với nearest neighbor, nearest centroid, frozen pretrained encoder và fine-tuning baseline. Group/identity split và near-duplicate checks ngăn leakage. Báo accuracy/macro-F1, CI qua class/episode/model seeds, N-way/K-shot, latency, adaptation time và memory.

</details>

## 21. Checklist trước khi kết luận few-shot model hiệu quả

- [ ] N-way, K-shot, query count và số episodes được công bố.
- [ ] Support và query samples không trùng lặp hoặc rò rỉ theo identity/group.
- [ ] Meta-train, meta-validation và meta-test classes được tách riêng.
- [ ] Query labels không tham gia xây prototypes hoặc chọn hyperparameters.
- [ ] Episode labels được remap nhất quán.
- [ ] Mỗi lớp có đủ K+Q samples trong episode.
- [ ] Episodic training mô phỏng đúng test-time procedure.
- [ ] Distance metric, embedding normalization và temperature được ghi rõ.
- [ ] Có nearest-neighbor/centroid, frozen encoder và fine-tuning baselines phù hợp.
- [ ] Các phương pháp dùng cùng support/query episodes.
- [ ] Inductive/transductive inference được phân biệt.
- [ ] Báo mean, uncertainty và cách tính confidence interval.
- [ ] Có phân tích theo N-way, K-shot và class splits.
- [ ] Báo pretrained checkpoint/data, adaptation time và inference cost.

**Kết luận:** Few-shot learning đánh giá khả năng học từ một số ít nhãn thông qua các episode N-way K-shot. Episodic training giúp mô hình luyện tập trên những tác vụ có cấu trúc giống lúc triển khai. Prototypical network tạo centroid của support embeddings cho từng lớp và phân loại query bằng khoảng cách trong embedding space. Để kết quả đáng tin cậy, cần class-disjoint splits, support/query separation, cùng episode protocol cho các baseline và báo uncertainty cùng chi phí thích nghi.
