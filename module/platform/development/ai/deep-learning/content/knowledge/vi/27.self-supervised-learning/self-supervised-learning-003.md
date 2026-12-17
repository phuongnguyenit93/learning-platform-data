# Nguyên lý contrastive learning với cặp positive và negative

> **Chương:** Học tự giám sát  
> **Mô-đun:** AI_DEEP_LEARNING

Contrastive learning (học tương phản) là một cách học biểu diễn bằng cách kéo các ví dụ được xem là có liên quan lại gần nhau trong không gian embedding, đồng thời đẩy các ví dụ ít liên quan ra xa. Trong thiết lập tự giám sát (self-supervised learning), ta thường không cần nhãn thủ công: từ một mẫu dữ liệu, tạo hai góc nhìn (views) khác nhau để hình thành **positive pair**; các mẫu khác trong batch hoặc bộ nhớ được dùng làm **negative examples**.

Ví dụ, từ một ảnh con mèo, ta tạo hai phiên bản bằng crop, thay đổi màu và blur nhẹ. Hai ảnh biến đổi này là positive pair vì chúng đến từ cùng ảnh gốc. Ảnh của những mẫu khác trong batch thường được dùng làm negatives. Mô hình học embedding sao cho hai view của cùng ảnh có độ tương đồng cao hơn các view của ảnh khác.

Ý tưởng nghe đơn giản nhưng thiết kế cặp rất quan trọng. Nếu augmentation làm mất thông tin cần dự đoán, positive pair trở nên sai. Nếu hai mẫu khác nhau nhưng cùng ngữ nghĩa bị coi là negative, ta tạo false negative. Nếu cách tính loss hoặc lấy mẫu không đúng, mô hình có thể học shortcut hoặc biểu diễn kém. Bài học này trình bày nguyên lý, hàm mục tiêu InfoNCE/NT-Xent, cách tạo cặp, ảnh hưởng của temperature và negative sampling, các biến thể phổ biến, ví dụ PyTorch và cách đánh giá embedding.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích embedding space và mục tiêu kéo positive gần, đẩy negative xa.
2. Phân biệt positive pair, negative pair, anchor và false negative.
3. Tạo positive views bằng augmentation phù hợp với dữ liệu và mục tiêu.
4. Diễn giải hàm contrastive loss dạng InfoNCE/NT-Xent.
5. Giải thích vai trò của temperature, batch size và negative sampling.
6. Triển khai NT-Xent cho hai view bằng PyTorch.
7. So sánh cách tạo negatives trong SimCLR, MoCo và contrastive đa phương thức.
8. Nhận biết representation collapse, shortcut learning và augmentation sai.
9. Đánh giá biểu diễn bằng linear probe, kNN và tác vụ downstream.
10. Thiết kế thí nghiệm tránh leakage và false negatives.

## 1. Ý tưởng cốt lõi: học biểu diễn bằng quan hệ

### 1.1. Embedding space

Encoder ánh xạ dữ liệu đầu vào $x$ thành vector biểu diễn:

$$
z=f_\theta(x)\in\mathbb{R}^{d}.
$$

Vector $z$ được gọi là embedding. Mục tiêu là để khoảng cách hoặc độ tương đồng giữa các embedding phản ánh quan hệ mà tác vụ mong muốn giữ lại.

Trong contrastive learning, thường dùng cosine similarity:

$$
s(z_i,z_j)
=
\frac{z_i^\top z_j}
{\|z_i\|_2\|z_j\|_2}.
$$

Nếu chuẩn hóa L2 để $\|z_i\|_2=1$, cosine similarity trở thành tích vô hướng $z_i^\top z_j$. Giá trị càng lớn thì hai vector càng cùng hướng.

Một không gian embedding tốt không nhất thiết phải gom mọi mẫu cùng lớp thành một điểm. Mục tiêu phụ thuộc vào cách tạo positive pairs và downstream task. Contrastive pretraining thường cố học những đặc trưng bất biến trước một số biến đổi đã chọn.

### 1.2. Anchor, positive và negative

Với một mẫu anchor $x_i$:

- **Anchor:** mẫu đang dùng làm điểm tham chiếu.
- **Positive:** một hoặc nhiều mẫu/góc nhìn được định nghĩa là có liên quan với anchor.
- **Negative:** mẫu được xem là không liên quan theo protocol contrastive.

```text
             Positive view
                  ▲
                  │  kéo gần
                  │
Negative  ◄──── Anchor ────►  Negative
 đẩy xa                         đẩy xa

Mục tiêu: tăng similarity(anchor, positive)
          và giảm similarity(anchor, negative).
```

Trong self-supervised image contrastive learning:
- Anchor: view thứ nhất của ảnh gốc A.
- Positive: view thứ hai của chính ảnh A.
- Negatives: các view đến từ ảnh gốc B, C, D... trong batch.

Một cặp không được xác định chỉ vì hai mẫu có cùng nhãn. Trong self-supervised setting, nhãn có thể hoàn toàn không được dùng. Ta định nghĩa positive thông qua nguồn gốc chung, quan hệ thời gian, cặp modality hoặc quy tắc cấu trúc khác.

### 1.3. Vì sao cần cả positive và negative?

Nếu chỉ tối đa hóa similarity giữa positive pairs mà không có cơ chế phân biệt các mẫu khác, nghiệm tầm thường có thể xuất hiện: encoder ánh xạ mọi đầu vào về cùng một vector. Khi đó mọi positive đều giống nhau, nhưng embedding không còn thông tin.

Negative examples tạo áp lực phân biệt:
- Positive pair cần gần nhau.
- Negative samples cần có điểm tương đồng thấp hơn positive.
- Mô hình phải giữ lại thông tin giúp phân biệt các instance theo định nghĩa của bài toán.

Một số phương pháp self-supervised hiện đại tránh explicit negatives bằng cách dùng target network, stop-gradient hoặc regularization khác. Bài học này tập trung vào contrastive learning có positive và negative pairs.

## 2. Tạo positive pairs

### 2.1. Hai view từ cùng một mẫu

Cách phổ biến là lấy một mẫu gốc $x$ và áp dụng hai phép biến đổi ngẫu nhiên độc lập:

$$
\tilde x^{(1)}=t_1(x),\qquad
\tilde x^{(2)}=t_2(x).
$$

Hai view tạo thành positive pair. Encoder và projection head tạo embedding:

$$
z^{(1)}=g_\phi(f_\theta(\tilde x^{(1)})),
\qquad
z^{(2)}=g_\phi(f_\theta(\tilde x^{(2)})).
$$

Trong đó:
- $f_\theta$ là encoder/backbone.
- $g_\phi$ là projection head.
- Loss thường tính trên $z$, còn embedding dùng cho downstream có thể lấy từ $f_\theta(x)$.

Projection head giúp mô hình tối ưu objective tương phản trong không gian riêng, trong khi backbone có thể giữ biểu diễn hữu ích hơn cho các tác vụ downstream.

### 2.2. Augmentation xác định điều gì là bất biến?

Augmentation không chỉ làm dữ liệu đa dạng. Nó mã hóa giả định rằng một số thay đổi không làm thay đổi thông tin cần học.

| Dữ liệu | Augmentation có thể dùng | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Ảnh | Random crop, flip, color jitter, blur | Crop mất vật thể; flip làm đổi ý nghĩa hướng |
| Âm thanh | Crop thời gian, noise, reverberation, gain | Biến đổi làm mất phoneme, speaker cue hoặc sự kiện |
| Văn bản | Dropout, span masking, paraphrase có kiểm soát | Thay từ làm đổi phủ định, số liệu hoặc ý nghĩa |
| Chuỗi thời gian | Jitter, scaling, crop, time masking | Làm mất đỉnh sự kiện, thứ tự hoặc biên thời gian |
| Đồ thị | Feature masking, edge dropout, subgraph sampling | Xóa cạnh quan trọng hoặc phá cấu trúc quan hệ |

Chọn augmentation theo mục tiêu:
- Nếu muốn embedding bất biến với ánh sáng, color jitter có thể hợp lý.
- Nếu phân loại loài cây dựa vào màu lá, color jitter quá mạnh có thể xóa tín hiệu.
- Nếu nhận diện người nói, thay đổi tốc độ hoặc pitch quá mạnh có thể làm biến dạng đặc trưng cần giữ.
- Nếu dự báo chuỗi thời gian, đảo ngược thứ tự thời gian thường không hợp lệ.

**Nguyên tắc:** hai view phải khác nhau đủ để buộc mô hình học đặc trưng ổn định, nhưng vẫn giữ quan hệ mà downstream task cần.

### 2.3. Positive pairs không nhất thiết là hai augmentation

Một số cách tạo positive khác:
- Hai đoạn âm thanh thuộc cùng một phiên hoặc cùng một utterance.
- Ảnh và caption mô tả chính ảnh đó.
- Hai modality đồng bộ cùng một sự kiện, ví dụ video frame và audio segment.
- Hai crop/subgraph chứa cùng node hoặc cùng vùng cấu trúc.
- Hai cửa sổ thời gian gần nhau khi giả định chúng mô tả cùng trạng thái.

Cần định nghĩa positive bằng metadata và quy tắc có thể kiểm tra. Nếu ghép nhầm ảnh với caption, hoặc ghép hai đoạn thời gian không cùng sự kiện, mô hình sẽ học quan hệ sai.

## 3. Negative pairs và cách lấy mẫu

### 3.1. In-batch negatives

Một cách đơn giản là dùng các mẫu khác trong cùng batch làm negatives. Với batch có $N$ ảnh gốc, tạo hai view cho mỗi ảnh, ta có $2N$ embeddings:
- Mỗi embedding có một positive là view còn lại của cùng ảnh.
- Các embedding còn lại (ngoại trừ chính nó và positive) là negatives.

Với mỗi anchor, có $2N-2$ negatives. Cách này hiệu quả vì có thể tính similarity bằng một phép nhân ma trận.

### 3.2. Memory bank và queue

Nếu batch nhỏ, số in-batch negatives có thể ít. Một số phương pháp duy trì tập embedding từ các batch trước:
- **Memory bank:** lưu embedding của nhiều mẫu và cập nhật theo thời gian.
- **Queue:** giữ một hàng đợi embeddings gần đây.
- **Momentum encoder:** tạo key embeddings bằng một encoder cập nhật chậm để các key trong queue ổn định hơn.

Các cách này tăng số negatives mà không cần một batch khổng lồ, nhưng phải quản lý độ mới (staleness), đồng bộ và danh tính mẫu.

### 3.3. Hard negatives

Hard negative là mẫu có vẻ gần anchor trong embedding space hoặc có nhiều đặc điểm giống anchor. Chúng tạo tín hiệu phân biệt mạnh hơn easy negatives.

Tuy nhiên, hard negative mining có rủi ro:
- Mẫu gần nhau có thể thực ra là positive về ngữ nghĩa.
- Mô hình có thể tập trung quá mức vào khác biệt nhỏ hoặc nhiễu.
- Chọn hard negatives bằng một encoder chưa ổn định có thể khuếch đại lỗi.

Nên bắt đầu bằng in-batch negatives, sau đó thử hard-negative mining có kiểm soát và kiểm tra false negatives.

### 3.4. False negatives

**False negative** xảy ra khi hai mẫu được coi là negative nhưng thực tế có quan hệ ngữ nghĩa mà ta muốn embedding giữ lại.

Ví dụ:
- Hai ảnh khác nhau đều chứa cùng một loại chim.
- Hai đoạn âm thanh khác nhau do cùng người nói tạo ra, trong bài toán speaker representation.
- Hai câu khác nhau nhưng diễn đạt cùng ý.
- Hai node thuộc cùng một vai trò hoặc cộng đồng.

Contrastive loss có thể đẩy các mẫu này ra xa dù downstream task mong muốn chúng gần nhau. Đây là một hạn chế quan trọng của instance discrimination: phân biệt instance không đồng nghĩa với học đúng mọi quan hệ semantic.

Các cách giảm rủi ro:
- Dùng metadata hoặc nhãn phụ chỉ khi protocol cho phép.
- Loại các negatives có quan hệ đã biết với anchor.
- Dùng multi-positive objective.
- Giảm trọng số hoặc điều chỉnh xác suất lấy mẫu negatives đáng ngờ.
- Thử supervised contrastive learning nếu nhãn có sẵn và mục tiêu là gom cùng lớp.
- Đánh giá embedding trên tác vụ thực tế, không chỉ contrastive loss.

## 4. InfoNCE và NT-Xent loss

### 4.1. Xác suất chọn positive giữa các candidates

Với anchor $i$, positive $p(i)$ và tập candidates gồm positive cùng negatives, định nghĩa:

$$
q_{i,j}
=
\frac{
\exp(s(z_i,z_j)/\tau)
}{
\sum_{k\in C(i)}
\exp(s(z_i,z_k)/\tau)
},
$$

trong đó:
- $s(z_i,z_j)$ là similarity, thường là cosine similarity.
- $\tau>0$ là temperature.
- $C(i)$ là tập candidates không chứa chính anchor.

Loss cho anchor:

$$
\mathcal L_i
=
-\log q_{i,p(i)}.
$$

Mô hình được huấn luyện để positive có xác suất cao nhất trong tập candidates. Loss giảm khi similarity positive tăng tương đối so với similarities của negatives.

### 4.2. NT-Xent với hai view

Trong SimCLR-style contrastive learning, mỗi mẫu tạo hai view. Với batch gồm $N$ mẫu gốc, có $2N$ embeddings. Đặt $z_i$ là embedding của một view và $z_{p(i)}$ là view còn lại của cùng mẫu.

NT-Xent (Normalized Temperature-scaled Cross Entropy) dùng:

$$
\ell_{i,p(i)}
=
-\log
\frac{
\exp(\operatorname{sim}(z_i,z_{p(i)})/\tau)
}{
\sum_{k=1}^{2N}
\mathbf 1_{[k\ne i]}
\exp(\operatorname{sim}(z_i,z_k)/\tau)
}.
$$

Tổng loss lấy trung bình trên cả $2N$ anchors:

$$
\mathcal L_{\mathrm{NT-Xent}}
=
\frac{1}{2N}
\sum_{i=1}^{2N}\ell_{i,p(i)}.
$$

Mỗi view lần lượt làm anchor, vì thế loss có hướng đối xứng:
- View 1 dự đoán view 2 là positive.
- View 2 dự đoán view 1 là positive.

Trong mỗi anchor, denominator gồm một positive và $2N-2$ negatives. Chính anchor bị loại khỏi denominator.

### 4.3. Ví dụ trực giác

Giả sử một anchor có similarity:
- Positive: 0.8.
- Negative A: 0.4.
- Negative B: 0.1.

Với temperature $\tau=0.2$, logits sau chia temperature lần lượt là 4, 2 và 0.5. Xác suất dành cho positive là:

$$
q_{\mathrm{pos}}
=
\frac{e^4}{e^4+e^2+e^{0.5}}
\approx 0.858.
$$

Loss tương ứng khoảng $-\log(0.858)\approx0.153$. Nếu similarity của negatives tăng gần bằng positive, xác suất positive giảm và loss tăng.

Điểm quan trọng là objective mang tính **tương đối**: mô hình phải xếp positive cao hơn candidates. Chỉ tăng similarity của positive mà đồng thời tăng mọi similarity khác như nhau không nhất thiết làm loss giảm.

### 4.4. Temperature điều chỉnh độ sắc của phân phối

Temperature $\tau$ điều chỉnh mức độ nhạy của softmax với chênh lệch similarity:
- Temperature thấp: logits được khuếch đại, phân phối sắc hơn; mô hình tập trung mạnh vào những negatives có similarity cao.
- Temperature cao: phân phối phẳng hơn; chênh lệch giữa positive và negative ít bị khuếch đại.

Temperature quá thấp có thể làm gradient tập trung vào một vài hard negatives hoặc trở nên nhạy với nhiễu. Temperature quá cao có thể làm tín hiệu phân biệt yếu. Không có một giá trị tối ưu cho mọi dataset; cần chọn trên validation/downstream protocol.

### 4.5. Batch size và số negatives

Với NT-Xent hai view, mỗi anchor có $2N-2$ negatives. Batch lớn hơn:
- Cung cấp nhiều negatives hơn.
- Tăng khả năng gặp các trường hợp đa dạng.
- Tăng chi phí bộ nhớ và tính toán similarity.
- Có thể tăng số false negatives.

Vì vậy batch lớn không phải lúc nào cũng tốt hơn. Cần xét chất lượng negatives, cách phân phối dữ liệu và hiệu quả sử dụng compute. Gradient accumulation không tự động tương đương batch lớn cho contrastive loss nếu mỗi microbatch chỉ có negatives trong chính microbatch đó; muốn có cross-microbatch negatives cần cơ chế gather embeddings hoặc queue.

### 4.6. Pairwise contrastive loss và triplet loss

InfoNCE không phải hàm loss duy nhất trong họ contrastive learning. Một dạng pairwise contrastive loss cổ điển dùng khoảng cách $d(z_i,z_j)$ và nhãn quan hệ $r$:

$$
\mathcal L_{\mathrm{pair}}
=
r\,d(z_i,z_j)^2
+
(1-r)\max(0,m-d(z_i,z_j))^2,
$$

trong đó $r=1$ cho positive pair, $r=0$ cho negative pair và $m$ là margin. Positive bị kéo gần; negative chỉ bị đẩy ra khi khoảng cách nhỏ hơn margin. Khi negative đã đủ xa, loss của cặp đó bằng 0.

Triplet loss dùng anchor $a$, positive $p$ và negative $n$:

$$
\mathcal L_{\mathrm{triplet}}
=
\max\left(
0,\,
d(a,p)-d(a,n)+m
\right).
$$

Mục tiêu là khoảng cách anchor-positive nhỏ hơn anchor-negative ít nhất một margin. Pairwise loss xử lý từng cặp; triplet loss ràng buộc thứ tự tương đối trong bộ ba; InfoNCE/NT-Xent so sánh positive với một tập candidates bằng softmax. Các objective khác nhau về sampling và gradient, nên không thể so sánh loss value trực tiếp giữa chúng.

## 5. Triển khai NT-Xent bằng PyTorch

### 5.1. Hàm loss cho hai view

Đầu vào là hai tensor embeddings cùng shape [N, D]. Hàm chuẩn hóa vector, ghép hai view, tính similarity matrix, loại self-similarity khỏi candidates và đặt target là index của view còn lại.

```python
import torch
import torch.nn.functional as F


def nt_xent_loss(z1, z2, temperature=0.2):
    """
    z1, z2: tensors có shape [batch_size, embedding_dim].
    Mỗi hàng i của z1 và z2 là hai view của cùng một mẫu.
    """
    if z1.ndim != 2 or z2.ndim != 2:
        raise ValueError("z1 và z2 phải là tensor 2 chiều")
    if z1.shape != z2.shape:
        raise ValueError("Hai view phải có cùng shape")
    if z1.size(0) < 2:
        raise ValueError("Cần batch_size >= 2 để có negatives")
    if temperature <= 0:
        raise ValueError("temperature phải dương")

    batch_size = z1.size(0)

    z = torch.cat([z1, z2], dim=0)
    z = F.normalize(z, p=2, dim=1)

    # Cosine similarities vì embeddings đã được L2-normalize.
    logits = torch.matmul(z, z.T) / temperature

    # Không cho anchor tự chọn chính nó.
    self_mask = torch.eye(
        2 * batch_size,
        dtype=torch.bool,
        device=z.device,
    )
    logits = logits.masked_fill(
        self_mask,
        torch.finfo(logits.dtype).min,
    )

    # z1[i] có positive là z2[i], và ngược lại.
    targets = torch.cat([
        torch.arange(batch_size, 2 * batch_size, device=z.device),
        torch.arange(0, batch_size, device=z.device),
    ])

    return F.cross_entropy(logits, targets)
```

Các điểm cần kiểm tra:
- z1[i] và z2[i] phải đến từ cùng một source sample.
- Không để hai view bị lệch thứ tự khi ghép batch.
- Đường chéo similarity phải bị loại khỏi denominator.
- Target phải trỏ đúng positive index.
- Batch size ít nhất là 2 để mỗi anchor có negative.
- Embedding nên được chuẩn hóa nếu dùng cosine similarity.

### 5.2. Projection head

Một projector đơn giản:

```python
import torch.nn as nn


class ProjectionHead(nn.Module):
    def __init__(self, in_dim, hidden_dim=512, out_dim=128):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, hidden_dim, bias=False),
            nn.BatchNorm1d(hidden_dim),
            nn.ReLU(inplace=True),
            nn.Linear(hidden_dim, out_dim),
        )

    def forward(self, features):
        return self.net(features)
```

Encoder có thể là CNN, Vision Transformer, audio encoder hoặc Transformer cho chuỗi. Projector thường chỉ được dùng trong pretraining; sau đó downstream task thường lấy features từ encoder trước projector. Đây là lựa chọn phổ biến, cần xác nhận bằng đánh giá downstream.

### 5.3. Một training step khái niệm

Giả sử dataset trả về hai augmentation độc lập của cùng một mẫu. Encoder trả về vector features; projector chuyển thành contrastive embeddings.

```python
def train_step(encoder, projector, optimizer, view1, view2, temperature=0.2):
    encoder.train()
    projector.train()

    optimizer.zero_grad(set_to_none=True)

    h1 = encoder(view1)
    h2 = encoder(view2)

    z1 = projector(h1)
    z2 = projector(h2)

    loss = nt_xent_loss(
        z1,
        z2,
        temperature=temperature,
    )

    loss.backward()
    optimizer.step()

    return float(loss.detach())
```

Đây là skeleton: phần đọc dữ liệu, tạo hai view và đưa batch lên device tùy framework/dataset. Khi dùng BatchNorm trong projector, batch quá nhỏ có thể gây bất ổn; có thể chọn projector khác hoặc normalization phù hợp.

### 5.4. Cách tạo hai view trong Dataset

Ví dụ khái niệm cho ảnh với hai lần gọi augmentation độc lập:

```python
class TwoViewDataset(torch.utils.data.Dataset):
    def __init__(self, base_dataset, transform):
        self.base_dataset = base_dataset
        self.transform = transform

    def __len__(self):
        return len(self.base_dataset)

    def __getitem__(self, index):
        image, _ = self.base_dataset[index]

        view1 = self.transform(image)
        view2 = self.transform(image)

        return view1, view2
```

Trong self-supervised pretraining, nhãn của dataset không được đưa vào contrastive loss. Ví dụ trên bỏ qua label trả về từ base dataset; nếu dataset không có label, phần lấy mẫu cần điều chỉnh tương ứng. Với DataLoader, thường đặt batch size lớn hơn 1 và cân nhắc drop_last=True để tránh batch cuối chỉ có một mẫu, vì hàm NT-Xent minh họa yêu cầu có ít nhất một negative cho mỗi anchor.

## 6. SimCLR, MoCo và contrastive đa phương thức

### 6.1. SimCLR

SimCLR là một framework nổi bật dùng:
1. Hai augmentation ngẫu nhiên cho mỗi ảnh.
2. Một encoder dùng chung cho hai view.
3. Projection head.
4. NT-Xent loss với in-batch negatives.

Đặc điểm thực nghiệm:
- Batch size lớn giúp có nhiều negatives.
- Augmentation composition có ảnh hưởng mạnh.
- Projection head có thể cải thiện chất lượng biểu diễn downstream.
- Linear evaluation thường dùng để đo chất lượng encoder sau pretraining.

SimCLR dễ hiểu và triển khai, nhưng batch lớn có thể tốn bộ nhớ.

### 6.2. MoCo

Momentum Contrast (MoCo) dùng:
- Query encoder được cập nhật bằng gradient.
- Key encoder là bản momentum update của query encoder.
- Queue chứa embeddings từ các batch trước làm dictionary negatives.

Momentum update:

$$
\theta_k
\leftarrow
m\theta_k+(1-m)\theta_q,
$$

với $m$ gần 1 để key encoder thay đổi chậm hơn. Queue giúp có nhiều negatives mà không cần batch cực lớn.

Đổi lại, cần quản lý queue, đồng bộ key embeddings và đảm bảo dictionary đủ ổn định. Một queue quá cũ có thể chứa embeddings không còn tương thích với encoder hiện tại.

### 6.3. Contrastive đa phương thức

Trong CLIP-style image-text learning:
- Positive pair là ảnh và caption đúng của ảnh đó.
- Negative là caption của ảnh khác hoặc ảnh không khớp với caption.
- Encoder ảnh và encoder văn bản ánh xạ hai modality vào không gian embedding chung.
- Loss thường tính theo cả hai chiều: image-to-text và text-to-image.

Đây là ví dụ cho thấy positive pair không cần là hai augmentation của cùng modality. Chúng có thể là hai nguồn dữ liệu đồng bộ hoặc có liên hệ ngữ nghĩa.

### 6.4. Chọn phương pháp theo ngân sách

| Cách tiếp cận | Nguồn negatives | Ưu điểm | Điểm cần chú ý |
| --- | --- | --- | --- |
| SimCLR-style | In-batch | Đơn giản, dễ kiểm tra | Batch lớn tốn memory |
| MoCo-style | Queue/momentum dictionary | Nhiều negatives với batch nhỏ hơn | Queue staleness và đồng bộ |
| Multi-modal contrastive | Các mẫu trong batch ở modality khác | Học không gian chung | Cặp ghép sai và false negatives |
| Multi-positive contrastive | Nhiều positives cho một anchor | Phù hợp khi có nhiều view/cùng nhóm | Cần định nghĩa nhóm chính xác |

## 7. Contrastive learning trong các modality

### 7.1. Ảnh

Một pipeline ảnh phổ biến:
- Lấy ảnh gốc.
- Tạo random resized crops, flip, color jitter và blur.
- Encode hai view.
- Tính NT-Xent.
- Sau pretraining, đánh giá bằng linear probe hoặc fine-tuning.

Cần tránh crop cắt mất đối tượng hoặc augmentation làm thay đổi nhãn. Với dữ liệu y tế, crop hoặc color transform có thể loại bỏ dấu hiệu bệnh; augmentation cần được kiểm tra bởi chuyên gia domain.

### 7.2. Âm thanh

Positive pairs có thể là hai view của cùng utterance:
- Hai crop thời gian có phần nội dung liên quan.
- Hai bản biến đổi noise/reverberation.
- Hai spectrogram được mask theo thời gian/tần số.

Mục tiêu có thể là học speaker-invariant, speaker-specific hoặc content representation; augmentation phải khớp mục tiêu. Nếu cần nhận diện người nói, không nên dùng biến đổi xóa mất identity cues. Nếu cần ASR, positive views phải giữ nội dung ngôn ngữ.

### 7.3. Văn bản

Với văn bản, positive pairs có thể được tạo bằng:
- Hai dropout views của cùng câu.
- Span masking hoặc token deletion có kiểm soát.
- Hai câu/paraphrase được xác nhận tương đương.
- Hai đoạn văn bản cùng mô tả một đối tượng/sự kiện.

Không phải phép biến đổi nào cũng giữ nghĩa. Xóa từ phủ định, số lượng, đơn vị hoặc tên riêng có thể biến một positive thành cặp sai ngữ nghĩa.

### 7.4. Chuỗi thời gian

Một mẫu chuỗi có thể tạo hai view bằng crop, jitter, scaling hoặc masking. Cần giữ:
- Thứ tự thời gian nếu tác vụ phụ thuộc nhân quả.
- Ranh giới sự kiện quan trọng.
- Tần suất và biên độ có ý nghĩa.
- Mối quan hệ giữa các kênh cảm biến.

Không dùng future window hoặc dữ liệu tương lai để tạo view cho bài toán forecasting tại origin quá khứ. Temporal contrastive learning có thể dùng hai đoạn gần nhau làm positive, nhưng cần xem chúng có thật sự mô tả cùng trạng thái hay không.

### 7.5. Đồ thị

Với graph contrastive learning, hai view có thể được tạo bằng:
- Drop một phần node/edge.
- Mask node features.
- Lấy hai subgraph bao quanh cùng node.
- Tạo hai graph augmentation từ cùng graph nguồn.

Positive pair có thể là hai view của cùng graph hoặc hai representation của cùng node trong hai graph views. Nếu edge quan trọng với nhãn bị xóa, augmentation có thể phá tín hiệu cần học. Với graph có hướng/quan hệ nhiều loại, cần bảo toàn các ràng buộc cấu trúc phù hợp.

## 8. Các vấn đề thường gặp

### 8.1. False negatives

Nếu hai mẫu thuộc cùng lớp hoặc cùng semantic cluster nhưng bị lấy làm negatives, loss đẩy chúng ra xa. Hãy kiểm tra:
- Mức độ trùng lặp/ngữ nghĩa trong dataset.
- Số lượng mẫu cùng lớp hoặc cùng source trong batch.
- Embedding neighbors sau pretraining.
- Tác động khi loại negatives đáng ngờ hoặc dùng multi-positive objective.

### 8.2. Representation collapse

Collapse xảy ra khi embeddings của nhiều đầu vào trở nên giống nhau, làm mất thông tin phân biệt. Explicit negatives trong InfoNCE tạo áp lực chống collapse, nhưng lỗi triển khai vẫn có thể làm mất tác dụng:
- Target index bị sai, positive không khớp.
- Self-similarity không bị mask.
- Batch không có negatives.
- Loss không được tính trên embeddings đã ghép đúng.
- Augmentation làm mọi input trở nên quá giống hoặc encoder có bug.

Nên theo dõi:
- Norm embedding trước/sau normalization.
- Phân phối cosine similarity giữa positive và negative.
- Variance theo từng chiều embedding.
- Số unique samples và positive identities trong batch.
- Linear probe/kNN performance.

### 8.3. Shortcut learning

Mô hình có thể học dấu vết của augmentation thay vì nội dung:
- Một view luôn có màu hoặc blur khác view kia.
- Positive pair có chung compression artifacts, trong khi negatives thì không.
- Metadata hoặc source ID vô tình mã hóa quan hệ positive.
- Batch được sắp theo source và có pattern dễ đoán.

Để phát hiện, đổi augmentation pipeline, xáo trộn batch, kiểm tra metadata leakage và đánh giá trên nguồn độc lập.

### 8.4. Augmentation quá mạnh hoặc quá yếu

- Quá yếu: hai view gần như giống hệt, mô hình học ít bất biến mới.
- Quá mạnh: hai view không còn giữ cùng ngữ nghĩa, positive pair bị nhiễu.
- Không phù hợp domain: biến đổi hợp lệ với ảnh tự nhiên có thể sai với ảnh y khoa, ảnh vệ tinh hoặc chuỗi cảm biến.

Nên thử một augmentation baseline đơn giản rồi tăng độ khó từng bước, đo cả pretraining loss và downstream performance.

### 8.5. Negative sampling thiên lệch

Nếu negatives quá dễ, mô hình có thể phân biệt bằng đặc trưng bề mặt. Nếu negatives quá khó hoặc có nhiều false negatives, training có thể bất ổn. Báo cách lấy mẫu, số negatives, nguồn queue và tỷ lệ false negatives ước lượng được.

## 9. Đánh giá representation sau pretraining

Contrastive loss giảm không đảm bảo embedding hữu ích cho tác vụ cần triển khai. Cần đánh giá downstream.

### 9.1. Linear probe

Quy trình:
1. Đóng băng encoder đã pretrain.
2. Trích xuất embedding cho train/validation/test downstream.
3. Huấn luyện một classifier tuyến tính trên train labels.
4. Chọn regularization bằng validation.
5. Đánh giá test một lần.

Linear probe kiểm tra thông tin downstream có dễ đọc ra từ embedding không, mà không cập nhật encoder.

### 9.2. kNN evaluation

Lấy embedding của các mẫu train đã gắn nhãn; với mỗi test embedding, tìm k nearest neighbors và tổng hợp nhãn. kNN đánh giá cấu trúc lân cận embedding, không cần train classifier phức tạp.

Cần chọn k và similarity trên validation. Chuẩn hóa embedding và khoảng cách phải nhất quán giữa các tập.

### 9.3. Fine-tuning

Fine-tune encoder cùng head trên downstream train labels. Kết quả đo khả năng thích nghi của representation khi được cập nhật. Nên báo riêng:
- Linear probe (encoder frozen).
- Fine-tuning (encoder trainable).
- Baseline train from scratch nếu cần so lợi ích pretraining.

### 9.4. Chia dữ liệu để tránh leakage

Dù pretraining không dùng labels, dữ liệu vẫn có thể rò rỉ qua source overlap:
- Hai crop từ cùng ảnh gốc nằm ở hai split.
- Các đoạn âm thanh cùng recording/session nằm ở train và test.
- Cùng người dùng hoặc thiết bị xuất hiện ở cả hai tập khi mục tiêu là entity mới.
- Chuỗi thời gian bị chia ngẫu nhiên qua các mốc tương lai.
- Hai graph là augmentation hoặc subgraph từ cùng graph gốc.

Hãy split theo source entity, speaker/session, thời gian hoặc graph gốc tùy deployment target **trước khi tạo augmentation**. Nếu protocol cho phép unlabeled test data trong transductive pretraining, phải báo rõ; không được âm thầm trộn vào rồi gọi là inductive evaluation.

## 10. Thí nghiệm kiểm tra tác động của positive và negative pairs

Một thí nghiệm cơ bản nên thay đổi từng yếu tố có chủ đích.

| Run | Positive views | Negatives | Câu hỏi |
| --- | --- | --- | --- |
| A | Hai augmentation nhẹ | In-batch | Baseline contrastive |
| B | Hai augmentation mạnh hơn | In-batch | Augmentation có giữ semantic không? |
| C | Như A | Ít negatives | Tác động của số negatives |
| D | Như A | Queue/memory bank | Nhiều negatives có cải thiện không? |
| E | Như A | Loại false negatives đã biết | False negatives ảnh hưởng ra sao? |
| F | Một view/không contrastive objective | Không dùng | Mốc đối chứng pretraining |

Giữ cùng encoder capacity, dữ liệu nguồn, số epoch hoặc số mẫu đã xử lý, downstream split và ngân sách tuning. Nếu batch size thay đổi, compute và số negatives cũng đổi; cần báo cả hai.

Đánh giá:
- Contrastive validation loss.
- Positive/negative similarity distributions.
- Linear probe accuracy/macro-F1.
- kNN accuracy.
- Fine-tuning performance.
- Train time, memory và throughput.
- Mean/std qua nhiều seeds.

Không chọn cấu hình chỉ vì contrastive loss thấp nhất. Mục tiêu cuối là representation có ích cho downstream task.

## 11. Checklist thực hành

### Positive pairs
- [ ] Mỗi positive pair có source identity/quan hệ rõ ràng.
- [ ] Hai view được tạo độc lập theo augmentation policy.
- [ ] Augmentation giữ ngữ nghĩa mà downstream cần.
- [ ] Không ghép nhầm mẫu hoặc lệch thứ tự trong batch.
- [ ] Có kiểm tra bằng cách xem/nghe một số view.

### Negative pairs
- [ ] Biết chính xác negatives đến từ batch, queue hay memory bank.
- [ ] Loại anchor khỏi denominator.
- [ ] Kiểm tra false negatives có thể xảy ra.
- [ ] Không dùng negative sampling vô tình chứa target leakage.
- [ ] Báo số negatives cho mỗi anchor.

### Loss và training
- [ ] Positive index trỏ đúng view của cùng mẫu.
- [ ] Embedding normalization và similarity được định nghĩa nhất quán.
- [ ] Temperature được chọn trên validation.
- [ ] Batch size đủ để có negatives.
- [ ] Theo dõi embedding variance và similarity distributions.
- [ ] Lưu encoder, projector, optimizer và config cần thiết.

### Đánh giá
- [ ] Split theo source trước augmentation.
- [ ] Không dùng downstream test labels trong pretraining/tuning.
- [ ] Báo linear probe và/hoặc kNN.
- [ ] So sánh fine-tuning và baseline khi cần.
- [ ] Chạy nhiều seeds và báo chi phí.
- [ ] Kiểm tra representation trên dữ liệu ngoài nguồn pretraining khi phù hợp.

## 12. Bài tập tự kiểm tra

### Bài 1 — Xác định cặp

Một batch có 4 ảnh gốc A, B, C, D; mỗi ảnh tạo hai view. Với anchor là view 1 của ảnh B, hãy xác định positive và số negative trong NT-Xent. Vì sao view 2 của B không được xem là negative?

### Bài 2 — Tính InfoNCE

Một anchor có similarity với positive là 0.8 và hai negatives là 0.4, 0.1. Với temperature 0.2, hãy tính xác suất positive gần đúng và loss âm log. Giải thích nếu similarity của negative đầu tăng lên 0.75 thì loss thay đổi theo hướng nào.

### Bài 3 — Temperature

Giải thích khác biệt giữa temperature 0.05 và 0.5. Vì sao temperature quá thấp có thể làm training nhạy với hard negatives?

### Bài 4 — False negatives

Hai ảnh khác nhau cùng chụp một loại xe; trong batch, chúng bị coi là negatives. Khi nào đây là false negative? Nêu hai cách giảm ảnh hưởng.

### Bài 5 — Augmentation

Bạn học representation âm thanh để nhận dạng người nói. Vì sao pitch shift quá mạnh có thể làm positive pair không còn giữ thông tin cần học? Đề xuất augmentation thay thế hoặc mức kiểm soát.

### Bài 6 — Batch size và queue

SimCLR dùng batch lớn để tạo in-batch negatives; MoCo dùng queue và momentum encoder. Nêu ưu điểm và một đánh đổi của mỗi cách.

### Bài 7 — Đánh giá embedding

Contrastive loss của model A thấp hơn model B, nhưng linear probe accuracy của A thấp hơn. Nêu hai nguyên nhân có thể xảy ra và các kiểm tra tiếp theo.

### Bài 8 — Chống leakage

Một bộ ảnh được tạo thành nhiều crop. Nhóm nghiên cứu tạo crop trước rồi random split các crop vào train/test, sau đó pretrain contrastive. Vì sao test score có thể lạc quan? Hãy mô tả thứ tự pipeline phù hợp.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Positive là view 2 của B. Có tổng cộng 8 embeddings; loại anchor và positive thì còn 6 negatives. View 2 của B là positive vì cùng ảnh nguồn, không phải mẫu độc lập.

**Bài 2:** Với logits 4, 2 và 0.5, xác suất positive xấp xỉ $e^4/(e^4+e^2+e^{0.5})\approx0.858$, loss khoảng 0.153. Nếu negative đầu tăng similarity lên 0.75, logit của nó tăng, denominator lớn hơn, xác suất positive giảm và loss tăng.

**Bài 3:** Temperature 0.05 làm softmax sắc hơn và tập trung vào candidates có similarity cao; 0.5 làm phân phối phẳng hơn. Temperature thấp khiến một số hard negatives chi phối gradient, kể cả khi chúng là false negatives hoặc similarity bị nhiễu.

**Bài 4:** Đây là false negative nếu downstream muốn hai ảnh cùng loại xe có embedding gần nhau. Có thể dùng multi-positive/semantic grouping khi metadata hợp lệ, hoặc giảm xác suất lấy mẫu các mẫu cùng nhóm làm negatives.

**Bài 5:** Pitch là một tín hiệu quan trọng cho speaker identity. Pitch shift quá mạnh có thể làm hai view của cùng speaker khác nhau về đặc trưng cần giữ. Dùng noise/reverb/gain hoặc crop phù hợp, và giới hạn pitch perturbation sau khi kiểm tra trên tác vụ speaker.

**Bài 6:** SimCLR đơn giản, negatives đồng bộ với batch hiện tại nhưng tốn memory khi batch lớn. MoCo có nhiều negatives với batch nhỏ hơn nhưng queue có thể cũ và cần momentum encoder/đồng bộ.

**Bài 7:** Loss thấp có thể phản ánh objective/augmentation tốt nhưng không giữ đặc trưng downstream; hoặc negatives tạo false-negative pressure, hay downstream split khác phân phối pretraining. Kiểm tra linear probe theo seed, kNN, positive/negative similarity, augmentation và source overlap.

**Bài 8:** Crop từ cùng ảnh gốc có thể nằm ở cả train và test, khiến representation đã thấy nguồn ảnh của test trong pretraining. Split theo ảnh gốc hoặc source entity trước, sau đó chỉ tạo crop/augmentation trong từng split và giữ test nguồn độc lập.

</details>

## 13. Tài liệu tham khảo

- [Dimensionality Reduction by Learning an Invariant Mapping](https://www.cs.toronto.edu/~rsalakhu/papers/Dimensionality_Reduction_by_Learning_an_Invariant_Mapping.pdf): một công trình nền tảng về contrastive/pairwise representation learning.
- [Representation Learning with Contrastive Predictive Coding](https://arxiv.org/abs/1807.03748): contrastive prediction và InfoNCE.
- [A Simple Framework for Contrastive Learning of Visual Representations (SimCLR)](https://arxiv.org/abs/2002.05709): two-view augmentation, projection head và NT-Xent.
- [Momentum Contrast for Unsupervised Visual Representation Learning (MoCo)](https://arxiv.org/abs/1911.05722): momentum encoder và queue of negatives.
- [Supervised Contrastive Learning](https://arxiv.org/abs/2004.11362): mở rộng contrastive objective với nhiều positives dựa trên nhãn.
- [Learning Transferable Visual Models From Natural Language Supervision (CLIP)](https://arxiv.org/abs/2103.00020): contrastive learning giữa ảnh và văn bản.

## Tổng kết

Contrastive learning học embedding bằng cách xác định quan hệ giữa các mẫu. Positive pairs biểu diễn những góc nhìn hoặc modality cần gần nhau; negative samples tạo áp lực phân biệt chúng với những mẫu khác. InfoNCE/NT-Xent biến mục tiêu này thành bài toán chọn positive trong một tập candidates bằng softmax có temperature.

Chất lượng phụ thuộc mạnh vào cách tạo cặp và protocol lấy mẫu. Augmentation phải giữ ngữ nghĩa, false negatives cần được kiểm soát, temperature và số negatives phải được thử nghiệm, còn loss thấp không thay thế đánh giá downstream. Hãy split theo source trước augmentation, kiểm tra embedding bằng linear probe/kNN và báo cả chất lượng, độ ổn định lẫn chi phí. Một contrastive objective tốt là objective học được những bất biến có ích cho nhiệm vụ thực tế.

