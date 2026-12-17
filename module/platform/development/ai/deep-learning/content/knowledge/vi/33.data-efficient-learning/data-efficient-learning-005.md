# Metric learning cho nhận dạng lớp mới từ ít mẫu

Trong **AI_DEEP_LEARNING**, học ít dữ liệu (*data-efficient learning*) tìm cách xây dựng mô hình hữu ích khi số lượng nhãn hoặc ví dụ huấn luyện bị hạn chế. Một bài toán điển hình là nhận dạng một lớp mới chỉ từ vài ảnh mẫu: hệ thống cần nhận ra những ảnh tiếp theo thuộc lớp đó dù chưa có đủ dữ liệu để fine-tune một classifier truyền thống.

**Metric learning** học một không gian biểu diễn (*embedding space*) trong đó các mẫu cùng lớp nằm gần nhau, còn các mẫu khác lớp nằm xa nhau. Khi gặp lớp mới, mô hình có thể so sánh embedding của ảnh cần nhận dạng với một vài mẫu hỗ trợ (*support examples*) hoặc prototype của lớp. Nhờ vậy, việc thêm lớp mới chủ yếu cần tính embedding và cập nhật đại diện lớp, không nhất thiết phải huấn luyện lại toàn bộ mạng.

Bài học trình bày few-shot recognition, episodic training, các metric phổ biến, Prototypical/Siamese/Triplet/Relation Networks, triển khai PyTorch và cách đánh giá khả năng tổng quát sang lớp chưa thấy.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích metric learning và few-shot recognition.
2. Phân biệt support set, query set, base classes và novel classes.
3. Diễn giải thiết lập N-way K-shot và episodic training.
4. Tính prototype và phân loại query bằng Euclidean distance hoặc cosine similarity.
5. So sánh Prototypical Networks, Siamese Networks, Triplet Networks và Relation Networks.
6. Viết contrastive loss, triplet loss và prototypical loss.
7. Xây dựng prototype classifier bằng PyTorch.
8. Thiết kế class-disjoint splits để đánh giá lớp mới.
9. Đọc accuracy theo episode và confidence interval.
10. Chẩn đoán lỗi do embedding, sampling, augmentation hoặc data leakage.

## 1. Bài toán nhận dạng lớp mới từ ít mẫu

Giả sử hệ thống đã học biểu diễn từ nhiều lớp ảnh quen thuộc như chó, mèo, xe đạp và ô tô. Sau khi triển khai, người dùng muốn thêm một lớp mới, chẳng hạn một mẫu sản phẩm hoặc một loài chim hiếm, nhưng chỉ cung cấp 1–5 ảnh có nhãn. Fine-tune classifier head từ vài ví dụ có thể dễ overfit và làm thay đổi các lớp cũ.

Metric learning học một hàm ánh xạ ảnh sang vector sao cho quan hệ hình học giữa các vector phản ánh mức độ giống nhau về ngữ nghĩa.

### 1.1. Embedding function

Gọi ảnh đầu vào là \(x\). Encoder tham số \(\theta\) tạo embedding:

\[
z=f_\theta(x)\in\mathbb{R}^{d}.
\]

Vector \(z\) là biểu diễn compact của ảnh. Nếu embedding được học tốt:

- Hai ảnh cùng lớp có khoảng cách nhỏ.
- Hai ảnh khác lớp có khoảng cách lớn.
- Những biến đổi không làm đổi nhãn như ánh sáng hoặc crop hợp lý không làm embedding thay đổi quá nhiều.
- Những đặc trưng phân biệt lớp vẫn được giữ lại.

### 1.2. Quy trình tổng quát

```mermaid
flowchart TD
    A["Ảnh đầu vào"] --> B["Encoder fθ"]
    B --> C["Embedding vector z"]
    C --> D["So sánh với support/prototypes"]
    D --> E["Khoảng cách hoặc similarity"]
    E --> F["Dự đoán lớp mới"]
```

Không gian hai chiều thường được dùng để trực quan hóa embedding, nhưng mô hình thực tế có thể dùng hàng chục hoặc hàng trăm chiều. Hình chiếu 2D có thể làm méo khoảng cách; không nên kết luận chất lượng metric chỉ từ t-SNE hoặc UMAP.

### 1.3. Vì sao classifier thông thường khó học từ vài mẫu?

Classifier softmax truyền thống có một output logit cho mỗi lớp đã biết. Khi thêm lớp mới, cần thay đổi output head và cập nhật tham số để học ranh giới quyết định. Một vài mẫu có thể không đủ bao phủ biến thiên của lớp mới.

Metric learning chuyển phần lớn năng lực phân biệt sang encoder đã học trên base classes. Với lớp mới, hệ thống chỉ cần đưa support examples qua encoder và tạo prototype hoặc lưu embedding để so sánh. Cách này giảm nhu cầu fine-tune, dù vẫn phụ thuộc việc lớp mới có đặc trưng tương thích với những gì encoder đã học.

## 2. Thiết lập few-shot: base classes, support và query

### 2.1. Base classes và novel classes

- **Base classes:** các lớp dùng để học encoder và metric.
- **Validation classes:** các lớp riêng dùng để chọn hyperparameters, distance metric và temperature.
- **Novel/test classes:** các lớp chưa xuất hiện trong quá trình huấn luyện; chỉ cung cấp một số support examples tại thời điểm đánh giá.

Class identities của các split phải tách biệt. Nếu cùng một class xuất hiện ở cả base và novel splits, kết quả không còn đo đúng khả năng chuyển sang lớp mới.

### 2.2. Support set và query set

Trong một episode, hệ thống nhận:

- **Support set** \(\mathcal{S}\): các ví dụ có nhãn dùng làm tham chiếu cho những lớp trong episode.
- **Query set** \(\mathcal{Q}\): các ví dụ cần phân loại; nhãn chỉ dùng để tính loss hoặc metric.

Ví dụ 5-way 1-shot:

- 5 lớp được chọn trong episode.
- Mỗi lớp có 1 support example.
- Mỗi lớp có thể có nhiều query examples.

5-way 5-shot dùng 5 support examples cho mỗi lớp. N-way K-shot có \(N\) lớp và \(K\) support examples mỗi lớp.

| Thành phần | 5-way 1-shot | 5-way 5-shot |
|---|---:|---:|
| Số lớp trong episode | 5 | 5 |
| Support mỗi lớp | 1 | 5 |
| Tổng support | 5 | 25 |
| Query mỗi lớp (ví dụ) | 10 | 10 |
| Tổng query | 50 | 50 |

Trong 1-shot, một support example phải đại diện cho toàn bộ biến thiên của lớp. Trong 5-shot, prototype có thể ổn định hơn nhờ trung bình nhiều embedding, miễn là support samples đủ đa dạng và đúng nhãn.

### 2.3. Episodic training

Thay vì huấn luyện ngẫu nhiên trên batches thông thường rồi chỉ thử few-shot ở cuối, episodic training mô phỏng đúng quy trình inference:

1. Chọn ngẫu nhiên \(N\) base classes.
2. Lấy \(K\) support examples cho mỗi lớp.
3. Lấy query examples khác support nhưng thuộc các lớp đã chọn.
4. Tính embedding của support và query.
5. Tạo prototype hoặc similarity scores.
6. Tối ưu loss dựa trên dự đoán query.
7. Lặp lại với nhiều episode có tổ hợp lớp và mẫu khác nhau.

Episodic training giúp encoder học cách tạo embedding hữu ích cho tác vụ phân loại từ support set nhỏ. Nó không bảo đảm tự động tổng quát sang mọi domain; cách chọn episode phải phản ánh điều kiện triển khai.

## 3. Học khoảng cách và similarity

### 3.1. Euclidean distance

Với hai embedding \(z_i,z_j\in\mathbb{R}^d\):

\[
d_E(z_i,z_j)=\|z_i-z_j\|_2
=\sqrt{\sum_{m=1}^{d}(z_{i,m}-z_{j,m})^2}.
\]

Squared Euclidean distance:

\[
d_E^2(z_i,z_j)=\|z_i-z_j\|_2^2.
\]

Squared distance thường tiện hơn trong loss và logits vì không cần căn bậc hai. Nó giữ thứ tự gần/xa như Euclidean distance.

### 3.2. Cosine similarity

\[
\operatorname{cos}(z_i,z_j)
=\frac{z_i^\top z_j}
{\|z_i\|_2\|z_j\|_2+\varepsilon}.
\]

Cosine similarity tập trung vào góc giữa vector. Nếu chuẩn hóa L2:

\[
\bar z=\frac{z}{\|z\|_2+\varepsilon},
\]

thì cosine similarity bằng tích vô hướng của hai normalized embeddings.

Cosine phù hợp khi độ lớn vector không nên chi phối similarity. Euclidean distance có thể tận dụng cả hướng lẫn độ lớn nếu norm mang thông tin. Cần chọn theo validation episodes.

### 3.3. Learned linear metric

Có thể học phép biến đổi tuyến tính \(A\):

\[
d_A^2(z_i,z_j)
=(z_i-z_j)^\top A^\top A(z_i-z_j)
=\|A(z_i-z_j)\|_2^2.
\]

Ma trận \(A\) biến đổi embedding sang không gian trong đó Euclidean distance tương ứng với một Mahalanobis-style metric. Nếu dimension sau projection nhỏ hơn, phép biến đổi cũng có thể giảm số chiều.

### 3.4. Temperature và softmax trên khoảng cách

Với prototype \(c_k\), có thể chuyển khoảng cách thành logits:

\[
\ell_k=-\frac{d(z,c_k)^2}{\tau},
\]

trong đó \(\tau>0\) là temperature. Xác suất lớp:

\[
P(y=k\mid z,\mathcal{S})
=\frac{\exp(\ell_k)}
{\sum_j\exp(\ell_j)}.
\]

Temperature nhỏ làm phân phối sắc nét hơn; temperature lớn làm phân phối mềm hơn. Cần tune trên validation classes và kiểm tra calibration nếu xác suất được dùng cho quyết định.

## 4. Prototypical Networks

Prototypical Networks là phương pháp metric-based few-shot learning. Mỗi lớp được biểu diễn bằng prototype, thường là trung bình embedding của các support examples trong lớp.

### 4.1. Tính prototype

Với support set của lớp \(k\), ký hiệu \(\mathcal{S}_k\), prototype:

\[
c_k=\frac{1}{|\mathcal{S}_k|}
\sum_{(x_i,y_i)\in\mathcal{S}_k}
f_\theta(x_i).
\]

Trong K-shot, prototype là trung bình K embeddings. Khi K=1, prototype chính là embedding của support example.

### 4.2. Phân loại query

Với query \(x_q\), tính \(z_q=f_\theta(x_q)\). Chọn lớp có prototype gần nhất:

\[
\hat y_q=\arg\min_k d(z_q,c_k)^2.
\]

Hoặc dùng softmax trên negative distances để có phân phối xác suất.

### 4.3. Prototypical loss

Với query set \(\mathcal{Q}\), loss:

\[
\mathcal{L}_{proto}
=-\sum_{(x_q,y_q)\in\mathcal{Q}}
\log
\frac{\exp(-d(f_\theta(x_q),c_{y_q})^2/\tau)}
{\sum_k\exp(-d(f_\theta(x_q),c_k)^2/\tau)}.
\]

Gradient đi qua query embeddings và prototypes, vì vậy encoder học cách tạo cụm có thể phân loại từ ít support examples.

### 4.4. Ví dụ tính prototype

Giả sử lớp A có hai support embeddings:

\[
z_{A,1}=(1,1),\qquad z_{A,2}=(3,1).
\]

Prototype:

\[
c_A=\left(\frac{1+3}{2},\frac{1+1}{2}\right)=(2,1).
\]

Lớp B có:

\[
z_{B,1}=(5,4),\qquad z_{B,2}=(5,6),
\]

nên \(c_B=(5,5)\). Với query \(z_q=(2,2)\):

\[
d_E^2(z_q,c_A)=1,\qquad
d_E^2(z_q,c_B)=18.
\]

Query gần prototype A hơn và được dự đoán là lớp A. Đây là ví dụ hình học đơn giản; trong ứng dụng thực tế, encoder quyết định các tọa độ embedding có ý nghĩa hay không.

### 4.5. Ưu điểm và giới hạn

**Ưu điểm**

- Inference đơn giản, chỉ cần embedding support và query.
- Prototype trung bình giảm nhiễu khi có nhiều support examples.
- Có thể thêm lớp mới bằng cách tính prototype mà không thay đổi classifier head cố định.
- Episodic loss phù hợp trực tiếp với few-shot classification.

**Giới hạn**

- Một prototype có thể không đại diện được lớp đa mode.
- Nhạy với support mislabeled hoặc outliers.
- Giả định khoảng cách trong embedding space phản ánh cấu trúc lớp đủ tốt.
- Nếu novel classes khác domain so với base classes, prototype distance có thể kém tin cậy.

Với lớp có nhiều mode, có thể dùng nhiều prototypes cho mỗi lớp, clustering support embeddings hoặc dùng một classifier/rule giàu năng lực hơn.

## 5. Siamese Networks và contrastive learning

Siamese Network dùng hai nhánh encoder có cùng weights để biến hai mẫu thành embeddings rồi học quan hệ giống/khác.

```mermaid
flowchart LR
    A["Ảnh 1"] --> E1["Encoder fθ"]
    B["Ảnh 2"] --> E2["Encoder fθ"]
    E1 --> Z1["Embedding z1"]
    E2 --> Z2["Embedding z2"]
    Z1 --> D["Distance / Similarity"]
    Z2 --> D
    D --> O["Same class?"]
```

Hai nhánh dùng chung tham số. Mô hình có thể học từ cặp positive (cùng lớp) và negative (khác lớp).

### 5.1. Contrastive loss

Gọi \(y=1\) nếu cặp cùng lớp, \(y=0\) nếu khác lớp; \(d=\|z_i-z_j\|_2\). Một dạng contrastive loss:

\[
\mathcal{L}_{con}
=y\,d^2+(1-y)\max(0,m-d)^2,
\]

trong đó \(m>0\) là margin cho negative pairs.

- Positive pair: giảm khoảng cách.
- Negative pair: chỉ bị phạt khi khoảng cách nhỏ hơn margin.

Một số tài liệu dùng quy ước nhãn ngược; khi triển khai phải kiểm tra ý nghĩa của y.

### 5.2. Chọn cặp

- Positive pairs có thể lấy từ cùng class, khác ảnh hoặc khác augmentation.
- Negative pairs lấy từ hai class khác nhau.
- Random negatives dễ trở thành quá dễ khi embedding đã tách lớp.
- Hard negatives giúp học ranh giới khó nhưng có thể đưa label noise vào training.

Siamese phù hợp khi tác vụ tự nhiên là so sánh hai mẫu: xác minh danh tính, kiểm tra hai sản phẩm có cùng loại hay tìm ảnh trùng/na ná. Với N-way K-shot classification, có thể tính similarity của query tới từng support hoặc tổng hợp thành prototype.

## 6. Triplet Networks và triplet loss

Triplet learning dùng ba mẫu:

- **Anchor** \(a\): mẫu tham chiếu.
- **Positive** \(p\): mẫu cùng lớp với anchor.
- **Negative** \(n\): mẫu khác lớp.

Mục tiêu là làm anchor gần positive hơn negative ít nhất một margin:

\[
d(f(a),f(p))^2
+m
\leq
d(f(a),f(n))^2.
\]

Triplet loss:

\[
\mathcal{L}_{tri}
=\max\left(
0,
d(a,p)^2-d(a,n)^2+m
\right).
\]

### 6.1. Mining triplets

- **Easy triplets:** negative đã ở xa hơn positive một khoảng margin; loss bằng 0.
- **Hard triplets:** negative gần anchor hơn positive; tạo gradient mạnh nhưng có thể là outlier hoặc mislabeled.
- **Semi-hard triplets:** negative xa hơn positive nhưng vẫn nằm trong margin; thường là lựa chọn cân bằng.

### 6.2. Ví dụ PyTorch

```python
import torch.nn.functional as F

anchor_z = F.normalize(encoder(anchor_x), dim=-1)
positive_z = F.normalize(encoder(positive_x), dim=-1)
negative_z = F.normalize(encoder(negative_x), dim=-1)

loss = F.triplet_margin_loss(
    anchor_z,
    positive_z,
    negative_z,
    margin=0.2,
    p=2,
)
```

Đoạn code dùng Euclidean triplet margin loss trên normalized embeddings. Nếu dùng squared-distance triplet loss, cần tính distances và áp dụng hinge formula tương ứng; hai implementation không hoàn toàn giống nhau về scale.

Triplet loss trực tiếp tạo thứ tự tương đối giữa positive và negative, hữu ích cho retrieval và metric learning. Tuy nhiên, số lượng triplets rất lớn, kết quả phụ thuộc mining strategy và nhiều triplets có thể cho loss bằng 0. Batch construction vì vậy rất quan trọng.

## 7. Relation Networks và các biến thể metric-based

Relation Network không nhất thiết dùng một metric cố định như Euclidean distance. Mạng học một relation module để chấm điểm mức độ phù hợp giữa query embedding và class representation.

Một pipeline điển hình:

1. Encoder tạo feature maps hoặc embeddings.
2. Tổng hợp support features thành class representation.
3. Kết hợp query representation với class representation.
4. Relation module dự đoán relation score.
5. Chọn lớp có score cao nhất.

Relation module có thể học similarity phi tuyến, nhưng cần nhiều tham số và dữ liệu episode hơn so với khoảng cách đơn giản.

| Phương pháp | Đơn vị huấn luyện | Cách so sánh | Đặc điểm |
|---|---|---|---|
| Prototypical Networks | Episode support/query | Query tới class prototype | Đơn giản, hiệu quả với prototype |
| Siamese/Contrastive | Cặp mẫu | Same/different distance | Hợp với verification và pair matching |
| Triplet Networks | Bộ ba anchor/positive/negative | Relative distance với margin | Cần mining triplets |
| Relation Networks | Episode support/query | Learned relation score | Metric phi tuyến, model phức tạp hơn |

Các phương pháp có thể dùng cùng một backbone. Khác biệt chính nằm ở objective, cách tạo training samples và cách tổng hợp support set khi inference.

## 8. Xây dựng episode và sampler

### 8.1. Quy tắc episode

Với N-way K-shot và Q query mỗi lớp:

- Chọn N class khác nhau.
- Với mỗi class, lấy K support samples.
- Lấy Q query samples khác support samples của class đó.
- Không để cùng một ảnh xuất hiện ở cả support và query.
- Map class IDs gốc sang local labels từ 0 đến N-1 trong episode.

Nếu một class không đủ K+Q ảnh độc lập, cần giảm số query, loại class khỏi episode hoặc thiết kế protocol phù hợp. Không được lặp cùng ảnh để giả tạo số support/query độc lập.

### 8.2. Pseudocode sampler

```python
def sample_episode(class_to_indices, n_way, k_shot, q_query, rng):
    eligible = [
        cls for cls, indices in class_to_indices.items()
        if len(indices) >= k_shot + q_query
    ]
    if len(eligible) < n_way:
        raise ValueError("Not enough classes with K+Q distinct examples")
    selected_classes = rng.sample(eligible, n_way)

    support_indices = []
    query_indices = []
    local_query_labels = []

    for local_label, cls in enumerate(selected_classes):
        chosen = rng.sample(class_to_indices[cls], k_shot + q_query)
        support_indices.extend(chosen[:k_shot])
        query_indices.extend(chosen[k_shot:])
        local_query_labels.extend([local_label] * q_query)

    return support_indices, query_indices, local_query_labels
```

Pseudocode giả định class-to-indices đã được tạo từ đúng training split. Với evaluation, sampler phải dùng novel split và cố định seed/protocol để kết quả có thể tái lập.

Episode thường chọn cùng số query cho mỗi lớp để loss không bị lớp nhiều query chi phối. Nếu production có class imbalance, cần đánh giá thêm trên phân phối thực tế hoặc điều chỉnh prior ở decision layer. Episode-balanced accuracy và deployment accuracy đo hai điều kiện khác nhau.

## 9. PyTorch: Prototypical Network từ đầu

Ví dụ dưới đây minh họa encoder convolutional, prototype calculation và episodic loss. Input episode được giả định có shape:

- Support tensor: [N, K, C, H, W]
- Query tensor: [N, Q, C, H, W]

N là số lớp, K là số support mỗi lớp, Q là số query mỗi lớp. Thứ tự query được xếp theo lớp, do đó local query labels là các số từ 0 đến N-1, lặp lại Q lần cho từng lớp.

### 9.1. Encoder

```python
import torch
import torch.nn as nn
import torch.nn.functional as F

class ConvEmbedding(nn.Module):
    def __init__(self, embedding_dim=128, in_channels=3):
        super().__init__()
        channels = [64, 64, 64, 64]
        blocks = []
        current = in_channels
        for out_channels in channels:
            blocks.extend([
                nn.Conv2d(current, out_channels, kernel_size=3, padding=1),
                nn.GroupNorm(8, out_channels),
                nn.ReLU(inplace=True),
                nn.MaxPool2d(2),
            ])
            current = out_channels
        self.features = nn.Sequential(*blocks)
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.projection = nn.Linear(channels[-1], embedding_dim)

    def forward(self, x):
        h = self.features(x)
        h = self.pool(h).flatten(1)
        z = self.projection(h)
        return F.normalize(z, p=2, dim=-1)
```

GroupNorm không phụ thuộc running statistics của batch như BatchNorm, có thể thuận tiện khi episodic batches nhỏ. Đây là lựa chọn kiến trúc minh họa; encoder pretrained có thể phù hợp hơn khi dữ liệu ít.

### 9.2. Prototype và logits

```python
def prototypical_logits(model, support_x, query_x, temperature=1.0):
    n_way, k_shot = support_x.shape[:2]
    n_query = query_x.shape[1]

    support_flat = support_x.reshape(
        n_way * k_shot, *support_x.shape[2:]
    )
    query_flat = query_x.reshape(
        n_way * n_query, *query_x.shape[2:]
    )

    support_z = model(support_flat)
    query_z = model(query_flat)

    support_z = support_z.reshape(n_way, k_shot, -1)
    prototypes = support_z.mean(dim=1)

    # Squared Euclidean distance to mean prototypes.
    distances = torch.cdist(query_z, prototypes, p=2).pow(2)
    logits = -distances / temperature

    query_targets = torch.arange(
        n_way, device=query_x.device
    ).repeat_interleave(n_query)
    return logits, query_targets, prototypes
```

Vì embeddings được L2-normalize, prototype trung bình có thể không còn norm bằng 1. Nếu muốn cosine classifier, cần normalize prototypes sau khi lấy trung bình rồi dùng dot product. Code hiện tại dùng squared Euclidean distance tới mean prototype.

### 9.3. Một bước training

```python
def train_episode(model, optimizer, support_x, query_x, temperature=1.0):
    model.train()
    logits, targets, _ = prototypical_logits(
        model, support_x, query_x, temperature
    )
    loss = F.cross_entropy(logits, targets)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
    accuracy = (logits.argmax(dim=1) == targets).float().mean()
    return loss.detach(), accuracy.detach()
```

Training loop bên ngoài cần tạo nhiều episodes từ base classes. Mỗi episode lấy một tập support/query mới; không reuse query label làm input feature. Validation episodes phải lấy từ validation classes chưa dùng để cập nhật weights.

### 9.4. Inference trên lớp mới

Khi có một tập support cho các novel classes:

1. Chạy support images qua encoder.
2. Tính prototype riêng cho từng lớp.
3. Chạy query image qua cùng encoder.
4. Tính distances tới tất cả prototypes.
5. Chọn prototype gần nhất hoặc trả về probability từ softmax.

Không cần tạo output neuron cố định cho mọi novel class. Khi thêm lớp, tính thêm prototype; khi xóa lớp, loại prototype tương ứng khỏi gallery.

## 10. Chuẩn hóa embedding và lựa chọn metric

### 10.1. L2 normalization

Chuẩn hóa embedding giúp giới hạn norm và làm cosine similarity ổn định:

\[
\bar z=\frac{z}{\max(\|z\|_2,\varepsilon)}.
\]

Với normalized vectors:

\[
\|\bar z_i-\bar z_j\|_2^2
=2-2\operatorname{cos}(\bar z_i,\bar z_j).
\]

Do đó, xếp hạng theo cosine similarity tương đương xếp theo squared Euclidean distance giữa normalized vectors, với chiều ưu tiên đảo ngược.

### 10.2. Prototype normalization

Mean prototype:

\[
c_k=\frac{1}{K}\sum_{i=1}^{K}\bar z_i.
\]

Norm của \(c_k\) phụ thuộc độ đồng nhất của support embeddings. Nếu dùng cosine, có thể chuẩn hóa:

\[
\bar c_k=\frac{c_k}{\|c_k\|_2+\varepsilon}.
\]

Nếu dùng Euclidean distance tới mean prototype, không bắt buộc chuẩn hóa prototype. Hai lựa chọn có thể cho ranking khác nhau; validation quyết định.

### 10.3. Temperature

Temperature \(\tau\) điều chỉnh độ sắc nét của probability:

\[
P(y=k\mid z)=
\operatorname{softmax}\left(-d(z,c_k)^2/\tau\right).
\]

Không nên dùng temperature rất nhỏ chỉ để tăng confidence; nó có thể làm calibration kém và tăng nhạy với support outliers.

## 11. Dữ liệu ít: augmentation, pretraining và regularization

Metric learning không loại bỏ nhu cầu có dữ liệu đa dạng. Khi base dataset nhỏ, cần tận dụng augmentation và biểu diễn pretrained một cách có kiểm soát.

### 11.1. Augmentation

Các phép augmentation thường dùng cho ảnh:

- Random crop/resize và horizontal flip nếu không làm đổi semantics.
- Color jitter hoặc thay đổi brightness/contrast phù hợp điều kiện ảnh.
- Blur/noise nhẹ nếu phản ánh biến thiên camera thực tế.
- Random erasing/cutout để giảm phụ thuộc vào một vùng duy nhất.

Không áp dụng máy móc mọi augmentation. Ví dụ, flip có thể làm đổi nhãn với chữ, hướng sản phẩm hoặc loài có đặc điểm bất đối xứng. Augmentation phải giữ nhãn và mô phỏng biến thiên thực tế.

### 11.2. Pretrained encoder

Có thể khởi tạo encoder từ:

- Supervised pretraining trên base classes lớn hơn.
- Self-supervised learning như contrastive pretraining.
- Foundation/vision encoder đã huấn luyện trên dữ liệu rộng.

Sau đó fine-tune episodically hoặc freeze một phần backbone. Khi novel domain khác xa pretraining domain, cần kiểm tra domain gap và so sánh frozen encoder với fine-tuning nhẹ.

### 11.3. Regularization

- Weight decay.
- Dropout trong projection head nếu phù hợp.
- Early stopping trên validation classes.
- Label smoothing hoặc temperature tuning cho classifier probabilities.
- Balanced class sampling và episode sampling đa dạng.

Regularization không thay thế việc tách class splits đúng cách. Một mô hình có regularization mạnh nhưng bị leakage vẫn cho kết quả đánh giá không đáng tin.

## 12. Đánh giá few-shot recognition

### 12.1. Class-disjoint evaluation

Một protocol cơ bản:

1. Chia class thành base, validation và novel/test groups.
2. Chỉ dùng base classes để huấn luyện encoder.
3. Chọn hyperparameters bằng episodes trên validation classes.
4. Tại test, chọn N novel classes, K support samples mỗi lớp và query samples riêng.
5. Tính accuracy theo episode rồi tổng hợp qua nhiều episodes.

Không dùng ảnh của novel test classes để fine-tune encoder nếu mục tiêu là đo khả năng few-shot transfer. Support examples được dùng ở inference theo đúng protocol, còn query labels chỉ dùng để đánh giá.

### 12.2. Accuracy theo episode

Với episode \(e\):

\[
\operatorname{Acc}_e
=\frac{1}{|\mathcal{Q}_e|}
\sum_{(x,y)\in\mathcal{Q}_e}
\mathbb{1}[\hat y(x)=y].
\]

Mean episode accuracy:

\[
\overline{\operatorname{Acc}}
=\frac{1}{E}\sum_{e=1}^{E}\operatorname{Acc}_e.
\]

Nên báo mean cùng confidence interval trên nhiều episodes. Một xấp xỉ thường dùng khi các episode scores đủ độc lập là:

\[
\overline{\operatorname{Acc}}
\pm 1.96\frac{s_{\mathrm{episode}}}{\sqrt{E}},
\]

trong đó \(s_{\mathrm{episode}}\) là độ lệch chuẩn accuracy giữa các episodes. Nếu nhiều episodes dùng lại cùng novel classes hoặc cùng ảnh, các scores có thể tương quan; khi đó nên bootstrap theo class hoặc group độc lập thay vì giả định mọi episode độc lập. Cần báo số episodes và protocol cụ thể.

### 12.3. Các setting cần báo cáo

- 5-way 1-shot.
- 5-way 5-shot.
- 5-way 10-shot nếu dữ liệu hỗ trợ.
- Có thể thêm 10-way để kiểm tra khi số lớp ứng viên tăng.
- Accuracy theo class/domain/condition khi dữ liệu có phân nhóm.

K-shot càng lớn thường cung cấp prototype ổn định hơn, nhưng không bảo đảm accuracy luôn tăng nếu support samples nhiễu, lệch domain hoặc có mislabeled examples.

### 12.4. Baselines

- Random classifier: mức tham chiếu \(1/N\) trong N-way balanced episode.
- Nearest neighbor trên pretrained embeddings.
- Linear probe với số support samples tương ứng.
- Fine-tuning classifier head.
- Prototypical Networks.
- Siamese/contrastive hoặc triplet metric learner.

So sánh cần dùng cùng base/validation/novel class splits và cùng support/query episodes khi có thể.

### 12.5. Open-set recognition và class-incremental learning

Few-shot closed-set classification giả định query thuộc một trong N lớp của episode. Trong production, query có thể thuộc lớp chưa đăng ký. Khi đó cần thêm cơ chế **unknown rejection**, chẳng hạn:

- Reject nếu khoảng cách tới prototype gần nhất vượt threshold.
- Reject nếu maximum class probability thấp.
- Dùng energy score hoặc một unknown detector được huấn luyện/hiệu chỉnh riêng.

Threshold phải được chọn trên validation data đại diện. Softmax probability cao không tự động chứng minh query thuộc một lớp đã biết.

Class-incremental learning là bài toán khác: mô hình phải thêm lớp mới theo thời gian và có thể cần giữ hiệu năng trên lớp cũ. Metric learning hỗ trợ lưu prototype, nhưng vẫn phải kiểm soát prototype drift, memory và forgetting.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Base và novel classes bị trùng | Đánh giá few-shot transfer quá lạc quan | Tách class identities trước khi huấn luyện |
| Support và query chứa cùng ảnh | Query được nhận dạng bằng cách ghi nhớ mẫu | Lấy mẫu ảnh độc lập, kiểm tra duplicate IDs |
| Chọn hyperparameters trên novel test classes | Test set bị dùng gián tiếp để tối ưu | Dùng validation classes riêng |
| Random negatives quá dễ | Nhiều pair/triplet có loss bằng 0 | Dùng semi-hard mining có kiểm soát |
| Hard mining quá mạnh | Label noise/outliers tạo gradient không ổn định | Kiểm tra nhãn và theo dõi semi-hard examples |
| Prototype bị chi phối bởi outlier | Đại diện lớp lệch khỏi cụm | Kiểm tra support quality, robust mean hoặc nhiều prototypes |
| Dùng cosine mà không chuẩn hóa nhất quán | Similarity thay đổi theo vector norm | Chuẩn hóa embeddings/prototypes theo cùng protocol |
| Dùng một prototype cho lớp đa mode | Các biến thể hợp lệ bị xem là xa nhau | Multi-prototype hoặc relation-based classifier |
| Augmentation làm đổi nhãn | Encoder học invariance sai | Chỉ dùng biến đổi giữ semantics |
| BatchNorm không ổn định với episode nhỏ | Embedding phụ thuộc batch composition | Cân nhắc GroupNorm/LayerNorm hoặc frozen BN |
| Chỉ báo một episode | Kết quả phụ thuộc class/sample draw | Đánh giá nhiều episodes và confidence interval |
| Chỉ báo overall accuracy | Lớp hiếm/domain khó bị che khuất | Báo macro/per-class và segment metrics |
| Softmax confidence dùng làm unknown score mà không hiệu chỉnh | Unknown query có thể nhận confidence cao | Validation threshold hoặc open-set method |

## 14. Bài tập tự luyện

**Câu 1 — Embedding.** Metric learning học điều gì trong không gian embedding? Vì sao điều đó hữu ích khi gặp lớp mới?

**Câu 2 — Few-shot.** Giải thích N-way K-shot. Một episode 5-way 3-shot có bao nhiêu support examples?

**Câu 3 — Prototype.** Hai support embeddings của lớp A là \((2,1)\) và \((4,3)\). Tính prototype của lớp A.

**Câu 4 — Distance.** Prototype A là \((3,2)\), prototype B là \((6,5)\), query là \((3,3)\). Tính squared Euclidean distance tới A và B; query thuộc lớp nào theo nearest prototype?

**Câu 5 — Cosine.** Vì sao L2 normalization làm cosine similarity tương đương dot product? Quan hệ giữa cosine và squared Euclidean distance của hai unit vectors là gì?

**Câu 6 — Contrastive loss.** Với positive pair và negative pair, contrastive loss tác động lên khoảng cách như thế nào?

**Câu 7 — Triplet.** Nêu vai trò anchor, positive, negative và margin trong triplet loss.

**Câu 8 — Episodic training.** Vì sao support và query phải là các ví dụ độc lập trong episode?

**Câu 9 — Evaluation.** Vì sao novel test classes cần tách khỏi base classes? Nêu một ví dụ leakage.

**Câu 10 — Open set.** Vì sao nearest prototype luôn trả về một lớp ngay cả khi query không thuộc lớp nào? Nêu một cách reject unknown.

### Đáp án tự đối chiếu

1. Học encoder và metric sao cho cùng lớp gần nhau, khác lớp xa nhau. Với lớp mới, chỉ cần embed support examples rồi so query với support/prototypes.
2. N-way là số lớp trong episode; K-shot là số support mỗi lớp. 5-way 3-shot có \(5\times3=15\) support examples.
3. \(c_A=((2+4)/2,(1+3)/2)=(3,2)\).
4. \(d_A^2=(3-3)^2+(3-2)^2=1\). \(d_B^2=(3-6)^2+(3-5)^2=13\). Query gần A hơn.
5. Khi norm bằng 1, cosine là \(z_i^\top z_j\). Đồng thời \(\|z_i-z_j\|_2^2=2-2\operatorname{cos}(z_i,z_j)\).
6. Positive pair bị kéo gần nhau; negative pair chỉ bị phạt khi khoảng cách nhỏ hơn margin.
7. Anchor là mẫu gốc; positive cùng lớp; negative khác lớp. Margin yêu cầu negative xa anchor hơn positive ít nhất một khoảng xác định.
8. Nếu cùng ảnh nằm trong support và query, mô hình có thể ghi nhớ mẫu thay vì tổng quát hóa quan hệ giữa các ảnh độc lập.
9. Nếu class identities trùng, encoder đã học trực tiếp lớp test. Ví dụ cùng một sản phẩm hoặc cá thể xuất hiện ở base và novel split.
10. Nearest prototype luôn chọn lớp có distance nhỏ nhất dù tất cả đều xa. Có thể reject khi minimum distance vượt threshold được chọn trên validation.

## Ghi nhớ

- Metric learning học embedding space để mẫu cùng lớp gần nhau và mẫu khác lớp xa nhau.
- Few-shot recognition dùng N-way K-shot episodes với support examples và query examples.
- Base, validation và novel classes cần tách biệt để đo khả năng chuyển sang lớp chưa thấy.
- Episodic training mô phỏng đúng quy trình inference: tạo support, query, prototype và tối ưu query loss.
- Prototypical Networks phân loại bằng khoảng cách từ query embedding tới mean prototype của từng lớp.
- Siamese/contrastive học từ positive và negative pairs; Triplet Networks học thứ tự khoảng cách anchor-positive so với anchor-negative.
- Euclidean, squared Euclidean, cosine và learned metrics có hành vi khác nhau; normalization và temperature phải nhất quán.
- PyTorch prototype classifier có thể thêm lớp mới bằng cách embed support và tính prototype mà không cần output head cố định.
- Đánh giá cần nhiều episodes, mean accuracy, confidence interval và baseline tương ứng.
- Closed-set few-shot không tự giải quyết unknown rejection hoặc class-incremental forgetting.

Metric learning giúp hệ thống nhận dạng lớp mới từ ít mẫu bằng cách chuyển trọng tâm từ học một classifier cố định sang học một không gian biểu diễn có khả năng so sánh. Chất lượng thực tế phụ thuộc vào episode design, class-disjoint evaluation, support quality, metric choice và khả năng phát hiện query ngoài tập lớp đã biết. Trong **AI_DEEP_LEARNING**, đây là một hướng quan trọng để xây dựng mô hình nhận dạng linh hoạt khi nhãn mới xuất hiện nhưng dữ liệu còn hạn chế.
