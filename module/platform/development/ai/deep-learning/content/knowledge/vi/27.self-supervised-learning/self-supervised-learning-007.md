# Nguyên lý SimCLR, MoCo và hàng đợi biểu diễn

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích self-supervised contrastive learning và mục tiêu học biểu diễn từ các view không cần nhãn thủ công.
2. Mô tả pipeline SimCLR: tạo hai augmentation views, encoder, projection head và NT-Xent loss.
3. Tính số positive/negative candidates trong một batch SimCLR và giải thích vai trò của temperature.
4. Trình bày cơ chế momentum encoder, stop-gradient và hàng đợi FIFO trong MoCo.
5. Dẫn xuất InfoNCE loss và giải thích vì sao MoCo có thể dùng nhiều negatives hơn kích thước mini-batch.
6. So sánh SimCLR và MoCo về batch size, bộ nhớ, độ mới của negative embeddings và chi phí tính toán.
7. Triển khai loss SimCLR, MoCo queue và momentum update bằng PyTorch.
8. Đánh giá representation bằng linear probing, k-NN, fine-tuning và các kiểm tra robustness phù hợp.

Bài thuộc chương **Học tự giám sát** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Self-supervised learning khai thác cấu trúc sẵn có trong dữ liệu chưa gán nhãn để tạo tín hiệu học. SimCLR và MoCo là hai phương pháp contrastive learning tiêu biểu: cả hai học cách đưa hai view của cùng một mẫu gần nhau trong embedding space và phân biệt chúng với các mẫu khác.

> **Ý chính:** SimCLR tạo hai view cho mỗi mẫu và dùng các view còn lại trong batch làm negatives. MoCo duy trì một dictionary các embeddings bằng momentum encoder và FIFO queue, nhờ đó số negatives không bị giới hạn trực tiếp bởi batch hiện tại. Chất lượng representation phụ thuộc mạnh vào augmentation, temperature, cách tạo negatives và protocol đánh giá downstream.

## 1. Self-supervised contrastive learning

Trong supervised learning, mô hình học từ cặp input-label. Trong self-supervised learning, tín hiệu giám sát được tạo từ chính dữ liệu. Contrastive learning xây dựng các cặp:

- **Positive pair:** hai view được tạo từ cùng một mẫu gốc.
- **Negative pair:** hai view thuộc các mẫu gốc khác nhau theo quy ước của bài toán.

Mục tiêu là tăng similarity của positive pairs và giảm similarity của negative pairs.

### 1.1. Tạo hai view từ một mẫu

Cho mẫu chưa gán nhãn \(x\), lấy hai phép biến đổi ngẫu nhiên:

\[
\tilde x_i^{(1)}=t_1(x_i),\qquad
\tilde x_i^{(2)}=t_2(x_i),
\]

trong đó \(t_1,t_2\) được lấy độc lập từ augmentation family \(\mathcal T\).

Hai view khác nhau về hình thức nhưng cần giữ thông tin ngữ nghĩa mà mô hình cần học. Với ảnh, augmentation thường gồm random crop/resize, color jitter, grayscale, blur hoặc horizontal flip tùy domain.

### 1.2. Encoder và embedding

Encoder \(f_\theta\) ánh xạ view thành representation:

\[
h=f_\theta(\tilde x).
\]

Một projection head \(g_\psi\) biến representation thành vector dùng cho contrastive loss:

\[
z=g_\psi(h).
\]

Thường chuẩn hóa L2:

\[
\boxed{\bar z=\frac{z}{\|z\|_2}.}
\]

Similarity cosine giữa hai embeddings đã chuẩn hóa bằng tích vô hướng:

\[
\operatorname{sim}(z_i,z_j)=\bar z_i^\top\bar z_j.
\]

Sau pretraining, nhiều pipeline dùng \(h\) từ encoder làm representation downstream và bỏ projection head. Projection head giúp mô hình dành một không gian riêng cho contrastive objective mà không buộc representation trước projector phải tối ưu trực tiếp cùng hình học.

## 2. Augmentation quyết định bài toán học

Augmentation không chỉ tăng số lượng dữ liệu. Nó định nghĩa những thay đổi nào được xem là không làm thay đổi identity/ngữ nghĩa của mẫu.

### 2.1. Ví dụ với ảnh

| Augmentation | Mục tiêu | Rủi ro nếu quá mạnh |
|---|---|---|
| Random resized crop | Học đặc trưng ít phụ thuộc vị trí/kích thước | Cắt mất vật thể chính |
| Color jitter | Giảm phụ thuộc màu sắc/ánh sáng | Xóa tín hiệu màu quan trọng |
| Random grayscale | Tập trung thêm vào hình dạng/kết cấu | Mất thông tin màu cần cho tác vụ |
| Gaussian blur | Tăng bất biến với độ nét | Mất chi tiết nhỏ |
| Horizontal flip | Học bất biến trái-phải khi phù hợp | Đổi nghĩa với chữ, ký hiệu hoặc vật thể bất đối xứng |

Không có một bộ augmentation đúng cho mọi domain. Với ảnh y tế, ảnh vệ tinh, chữ viết, âm thanh hoặc dữ liệu công nghiệp, cần xem phép biến đổi nào thực sự bảo toàn nhãn/ngữ nghĩa downstream.

### 2.2. Positive pair quá dễ hoặc quá khó

- Nếu hai view gần như giống hệt, nhiệm vụ contrastive quá dễ; mô hình có thể học shortcut.
- Nếu hai view khác nhau quá mạnh, chúng có thể không còn cùng nội dung; positive supervision trở nên nhiễu.
- Nếu augmentation xóa đặc trưng quan trọng của tác vụ, representation có thể bất biến với cả thông tin cần giữ.

Do đó, cần nghe/xem/kiểm tra các view sau augmentation, không chỉ dựa vào tên phép biến đổi.

## 3. Similarity, logits và temperature

Contrastive objective thường chuyển cosine similarity thành logits:

\[
\boxed{\ell_{ij}=\frac{\operatorname{sim}(z_i,z_j)}{\tau},}
\]

trong đó \(\tau>0\) là temperature.

- Temperature nhỏ làm phân phối softmax sắc hơn, nhấn mạnh khác biệt giữa các similarity.
- Temperature lớn làm phân phối phẳng hơn.
- Temperature ảnh hưởng gradient và mức phạt đối với hard negatives.

Temperature không thay đổi thứ tự similarity khi dương, nhưng thay đổi độ tập trung của xác suất sau softmax. Giá trị phù hợp phụ thuộc batch, augmentation, encoder và cách lấy negatives; cần tune trên validation protocol.

## 4. SimCLR: pipeline và NT-Xent

SimCLR tạo hai augmented views cho mỗi mẫu trong minibatch gồm \(N\) mẫu gốc. Sau encoder và projection head, có \(2N\) embeddings:

\[
\{z_1,\ldots,z_N,z_{N+1},\ldots,z_{2N}\}.
\]

Với mỗi view làm anchor:

- Positive là view còn lại của cùng mẫu gốc.
- Các \(2N-2\) view từ những mẫu gốc khác là negatives.
- Tổng denominator có \(2N-1\) candidates, gồm một positive và \(2N-2\) negatives; anchor không so với chính nó.

### 4.1. NT-Xent loss

Với anchor \(i\) và positive index \(j(i)\):

\[
\boxed{
\ell_{i,j(i)}=
-\log
\frac{
\exp(\operatorname{sim}(z_i,z_{j(i)})/\tau)
}{
\sum_{k=1}^{2N}\mathbf 1_{[k\ne i]}
\exp(\operatorname{sim}(z_i,z_k)/\tau)
}.
}
\]

Loss đối xứng lấy trung bình trên tất cả \(2N\) anchors:

\[
\boxed{
\mathcal L_{\mathrm{NT-Xent}}=
\frac{1}{2N}\sum_{i=1}^{2N}\ell_{i,j(i)}.
}
\]

Mỗi view lần lượt đóng vai trò anchor, vì vậy positive pair được tối ưu theo cả hai hướng.

### 4.2. Ví dụ số lượng candidates

Nếu batch có \(N=4\) ảnh gốc:

- Số views: \(2N=8\).
- Mỗi anchor có 1 positive.
- Mỗi anchor có \(2N-2=6\) negatives.
- Denominator có 7 candidates ngoài chính anchor.

Khi \(N\) tăng, số negatives trong batch tăng. Đây là một lý do SimCLR thường hưởng lợi từ batch size lớn.

### 4.3. Vai trò projection head

SimCLR dùng projection head thường là MLP:

\[
z=g_\psi(h).
\]

Contrastive loss áp dụng trên \(z\). Khi chuyển sang downstream tasks, thường lấy \(h\) trước projection head. Cần ghi rõ layer nào được dùng làm feature khi đánh giá.

## 5. SimCLR phụ thuộc batch size

Trong SimCLR chuẩn, negatives đến từ các view khác trong cùng global batch. Batch lớn cung cấp nhiều negatives và thường làm bài toán instance discrimination giàu tín hiệu hơn.

Tuy nhiên:

- Batch lớn tốn activation memory và compute.
- Batch nhỏ có ít negatives, có thể làm thay đổi chất lượng contrastive signal.
- Distributed training cần gather embeddings giữa các workers nếu muốn global batch negatives.
- Batch composition ảnh hưởng độ đa dạng và độ khó của negatives.

Tăng batch size không bảo đảm representation luôn tốt hơn. Nếu nhiều mẫu trong batch có cùng semantic class, chúng có thể bị xem là negatives dù ngữ nghĩa gần nhau; đây là false-negative issue.

## 6. MoCo: momentum contrast

MoCo (Momentum Contrast) cũng tạo query và key từ hai view của cùng mẫu, nhưng dùng hai encoder:

- **Query encoder** \(f_{\theta_q}\): được cập nhật bằng backpropagation.
- **Key encoder** \(f_{\theta_k}\): cập nhật bằng momentum/EMA từ query encoder, không nhận gradient trực tiếp.

Với hai view:

\[
q=f_{\theta_q}(x^{(1)}),\qquad
k^+=f_{\theta_k}(x^{(2)}).
\]

Query \(q\) phải gần positive key \(k^+\) và xa các negative keys lưu trong queue.

### 6.1. Momentum update

Sau mỗi bước cập nhật query encoder, key encoder được cập nhật:

\[
\boxed{
\theta_k\leftarrow m\theta_k+(1-m)\theta_q,
}
\]

với \(m\in[0,1)\) là momentum coefficient, thường chọn gần 1.

Momentum lớn khiến key encoder thay đổi chậm, giúp keys được tạo ở các bước khác nhau có embedding space tương đối nhất quán dù query encoder đang được tối ưu.

### 6.2. FIFO queue

MoCo lưu \(K\) key embeddings gần nhất trong queue:

\[
Q=[k_1^-,k_2^-,\ldots,k_K^-].
\]

Ở mỗi iteration:

1. Tạo query \(q\) và positive key \(k^+\).
2. Tính score với positive và toàn bộ keys trong queue.
3. Tính contrastive loss.
4. Enqueue các key mới vào queue.
5. Dequeue/ghi đè các key cũ nhất theo thứ tự FIFO.

Queue hoạt động như một dictionary negatives có kích thước \(K\), độc lập trực tiếp với batch size hiện tại.

### 6.3. Vì sao cần momentum encoder?

Nếu keys cũ trong queue được tạo bởi encoder thay đổi quá nhanh, embeddings trong queue có thể nằm ở các representation spaces khác nhau. Momentum encoder thay đổi chậm hơn, giảm độ không nhất quán giữa keys được tạo ở các iteration khác nhau.

Queue vẫn chứa embeddings cũ, nên không hoàn toàn đồng bộ với encoder hiện tại. Đây là trade-off: có nhiều negatives với chi phí batch thấp hơn, đổi lại keys có độ trễ.

## 7. InfoNCE loss trong MoCo

Với query \(q_i\), positive key \(k_i^+\) và \(K\) negative keys trong queue, InfoNCE:

\[
\boxed{
\mathcal L_i=
-\log
\frac{
\exp(q_i^\top k_i^+/\tau)
}{
\exp(q_i^\top k_i^+/\tau)
+\sum_{j=1}^{K}\exp(q_i^\top k_j^-/\tau)
}.
}
\]

Embeddings thường được L2-normalize trước khi tính dot product để score tương ứng cosine similarity.

Trong minibatch, loss là trung bình theo query samples. Label cho cross entropy thường là index 0 vì positive logit được đặt ở cột đầu tiên, còn các negative logits nằm ở các cột sau.

### 7.1. Số negatives

Nếu queue có \(K=65.536\) keys, mỗi query được so sánh với một positive và 65.536 negatives. Đây là ví dụ về dung lượng queue, không phải giá trị bắt buộc.

Queue lớn:

- Tăng độ phủ negatives.
- Tăng bộ nhớ lưu embedding xấp xỉ \(K\times d\) phần tử.
- Tăng compute nhân query với queue.
- Tăng độ tuổi trung bình của keys và khả năng stale representation.

## 8. So sánh SimCLR và MoCo

| Tiêu chí | SimCLR | MoCo |
|---|---|---|
| Positive pair | Hai views cùng mẫu trong batch | Query view và key view cùng mẫu |
| Negative source | Các views khác trong global batch | Keys lưu trong queue |
| Encoder | Một encoder dùng chung cho hai views | Query encoder và momentum key encoder |
| Update | Backpropagation qua encoder | Query bằng gradient; key bằng EMA |
| Batch size | Thường cần batch lớn để có nhiều negatives | Có thể dùng batch nhỏ hơn với queue lớn |
| Dictionary | Không có queue riêng | FIFO queue |
| Negative freshness | Cùng iteration | Có thể cũ hơn nhiều iteration |
| Bộ nhớ | Activation của global batch | Activation batch và queue embeddings |
| Thành phần đặc trưng | NT-Xent và projection head | InfoNCE, momentum update và queue |

Hai phương pháp cùng thuộc contrastive instance discrimination, nhưng khác cách xây dựng dictionary negatives và cập nhật encoder.

## 9. Chọn queue size và momentum

### 9.1. Queue size

- Queue quá nhỏ: ít negatives, gần với batch contrastive.
- Queue lớn: nhiều negatives hơn nhưng tăng memory/compute và tuổi của keys.
- Queue cần đủ đa dạng để đại diện nhiều mẫu/cấu trúc dữ liệu.

Chọn queue size bằng validation và kiểm tra hiệu năng theo memory/latency. Không chỉ chọn queue lớn nhất có thể.

### 9.2. Momentum coefficient

Với \(m\) gần 1, key encoder thay đổi chậm và queue keys nhất quán hơn, nhưng thích nghi chậm với thay đổi query encoder. Nếu \(m\) nhỏ hơn, key encoder cập nhật nhanh hơn nhưng keys trong queue có thể kém nhất quán hơn.

Momentum là hyperparameter gắn với learning rate, batch size và thời lượng huấn luyện. Cần ghi lại lịch momentum nếu có thay đổi theo training steps.

## 10. False negatives và semantic neighbors

Contrastive learning thường coi các mẫu gốc khác nhau là negatives. Nhưng hai mẫu khác nhau có thể cùng lớp hoặc cùng ngữ nghĩa:

- Hai ảnh khác nhau của cùng một loài vật.
- Hai câu diễn đạt cùng ý nghĩa.
- Hai bản ghi âm cùng một từ hoặc cùng người nói.
- Hai node cùng chức năng trong một graph.

Khi đó, đẩy embeddings của chúng ra xa có thể làm representation mất cấu trúc semantic hữu ích.

Một số hướng xử lý:

- Multi-positive contrastive learning nếu có cách nhận diện nhóm tương đương.
- Debiased contrastive objective hoặc false-negative filtering.
- Dùng metadata/temporal/semantic constraints khi hợp lệ.
- Chọn augmentation và batch composition phù hợp.

Không nên dùng nhãn downstream test để lọc negatives trong pretraining; điều đó làm rò rỉ thông tin đánh giá.

## 11. PyTorch: encoder và projection head dùng chung

Ví dụ sau dùng vector input để tập trung vào logic contrastive loss. Với ảnh, có thể thay encoder bằng CNN/ViT và giữ nguyên projector/loss. Hai views đã được augmentation trước khi đưa vào model.

~~~python
import torch
from torch import nn
import torch.nn.functional as F


class ContrastiveEncoder(nn.Module):
    def __init__(self, input_dim, hidden_dim=512, projection_dim=128):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )
        self.projector = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, projection_dim),
        )

    def forward(self, x):
        h = self.encoder(x)
        z = self.projector(h)
        return h, F.normalize(z, dim=1)
~~~

Encoder trả cả \(h\) và normalized \(z\). Contrastive loss dùng \(z\); downstream linear probing thường dùng \(h\).

## 12. PyTorch: SimCLR NT-Xent loss

Hàm dưới đây nhận hai batch embeddings cùng thứ tự mẫu. Mỗi view là positive của view còn lại ở cùng index.

~~~python
import torch
import torch.nn.functional as F


def simclr_nt_xent(z1, z2, temperature=0.2):
    if z1.ndim != 2 or z2.ndim != 2 or z1.shape != z2.shape:
        raise ValueError("z1 và z2 phải cùng shape [N, D]")
    if z1.size(0) < 2:
        raise ValueError("SimCLR cần batch có ít nhất 2 mẫu gốc")
    if temperature <= 0:
        raise ValueError("temperature phải lớn hơn 0")

    batch_size = z1.size(0)
    z = F.normalize(torch.cat([z1, z2], dim=0), dim=1)
    logits = torch.matmul(z, z.T) / temperature

    # Không cho anchor so sánh với chính nó.
    diagonal = torch.eye(
        2 * batch_size, dtype=torch.bool, device=z.device
    )
    logits = logits.masked_fill(diagonal, float("-inf"))

    # View thứ nhất ghép với view thứ hai cùng sample, và ngược lại.
    targets = torch.cat([
        torch.arange(batch_size, 2 * batch_size, device=z.device),
        torch.arange(0, batch_size, device=z.device),
    ])
    return F.cross_entropy(logits, targets)
~~~

Vì positive index nằm trong denominator sau khi bỏ self-similarity, cross entropy trên logits masked thực hiện đúng NT-Xent. Khi train phân tán, nếu muốn negatives từ global batch, cần gather embeddings giữa các workers và xử lý gradient theo đúng distributed contrastive protocol.

### 12.1. Training step SimCLR

~~~python
def simclr_train_step(model, images, optimizer, augment):
    model.train()
    view1 = augment(images)
    view2 = augment(images)

    _, z1 = model(view1)
    _, z2 = model(view2)
    loss = simclr_nt_xent(z1, z2)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
    return loss.detach()
~~~

Hàm augment cần tạo hai biến đổi ngẫu nhiên độc lập cho mỗi mẫu. Nếu dùng một transform deterministic giống nhau cho cả hai view, positive pair có thể quá dễ.

## 13. PyTorch: MoCo encoder, momentum update và queue

Ví dụ sau giả định query/key encoders có cùng kiến trúc, trả embedding vector cùng chiều và không có running-stat buffers cần đồng bộ. Encoder minh họa ở trên dùng Linear/ReLU, không có BatchNorm.

~~~python
import copy
import torch
from torch import nn
import torch.nn.functional as F


class MoCo(nn.Module):
    def __init__(self, encoder_q, embedding_dim, queue_size=4096,
                 momentum=0.999, temperature=0.07):
        super().__init__()
        if queue_size < 1:
            raise ValueError("queue_size phải >= 1")
        if not 0.0 <= momentum < 1.0:
            raise ValueError("momentum phải thuộc [0, 1)")
        if temperature <= 0:
            raise ValueError("temperature phải lớn hơn 0")

        self.encoder_q = encoder_q
        self.encoder_k = copy.deepcopy(encoder_q)
        self.momentum = momentum
        self.temperature = temperature
        self.queue_size = queue_size

        for parameter in self.encoder_k.parameters():
            parameter.requires_grad = False

        queue = F.normalize(
            torch.randn(embedding_dim, queue_size), dim=0
        )
        self.register_buffer("queue", queue)
        self.register_buffer("queue_ptr", torch.zeros(1, dtype=torch.long))

    @torch.no_grad()
    def momentum_update_key_encoder(self):
        for param_q, param_k in zip(
            self.encoder_q.parameters(), self.encoder_k.parameters()
        ):
            param_k.data.mul_(self.momentum).add_(
                param_q.data, alpha=1.0 - self.momentum
            )

    @torch.no_grad()
    def enqueue_and_dequeue(self, keys):
        batch_size = keys.size(0)
        if batch_size > self.queue_size:
            raise ValueError("batch size không được lớn hơn queue size")

        pointer = int(self.queue_ptr.item())
        positions = (
            torch.arange(batch_size, device=keys.device) + pointer
        ) % self.queue_size
        self.queue[:, positions] = keys.detach().T
        self.queue_ptr[0] = (pointer + batch_size) % self.queue_size

    def forward(self, view_q, view_k):
        query = F.normalize(self.encoder_q(view_q), dim=1)

        with torch.no_grad():
            if self.training:
                self.momentum_update_key_encoder()
            key = F.normalize(self.encoder_k(view_k), dim=1)

        positive_logits = torch.sum(
            query * key, dim=1, keepdim=True
        )
        negative_logits = torch.matmul(
            query, self.queue.clone().detach()
        )
        logits = torch.cat(
            [positive_logits, negative_logits], dim=1
        ) / self.temperature
        labels = torch.zeros(
            query.size(0), dtype=torch.long, device=query.device
        )

        # Chỉ cập nhật dictionary khi train; key hiện tại không thành negative.
        if self.training:
            self.enqueue_and_dequeue(key)
        return logits, labels
~~~

Trong training loop, optimizer chỉ nhận tham số của query encoder:

~~~python
encoder_q = nn.Sequential(
    nn.Linear(128, 256),
    nn.ReLU(),
    nn.Linear(256, 64),
)
moco = MoCo(encoder_q, embedding_dim=64, queue_size=4096).to(device)
optimizer = torch.optim.Adam(moco.encoder_q.parameters(), lr=1e-3)

def moco_train_step(moco, view_q, view_k, optimizer):
    moco.train()
    logits, labels = moco(view_q, view_k)
    loss = F.cross_entropy(logits, labels)
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
    return loss.detach()
~~~

Đây là bản single-process để minh họa. Khi dùng BatchNorm trong distributed MoCo, cần xử lý running statistics và batch shuffling của key encoder theo protocol phù hợp. Với multi-GPU, keys thường cần được gather giữa workers trước khi enqueue để mọi replica có queue nhất quán. Queue ở đây được cập nhật bằng vòng chỉ số modulo, nên batch size không cần chia hết queue size.

## 14. Đánh giá representation sau pretraining

Contrastive loss thấp không đồng nghĩa representation chắc chắn tốt cho mọi tác vụ. Cần đánh giá downstream:

### 14.1. Linear probing

1. Đóng băng encoder pretrained.
2. Trích xuất \(h=f_\theta(x)\).
3. Huấn luyện một linear classifier/regressor trên nhãn train downstream.
4. Đánh giá trên validation/test downstream chưa dùng trong pretraining.

Linear probing đo mức độ thông tin của representation có thể khai thác bằng một head tuyến tính.

### 14.2. k-NN evaluation

Trích xuất embeddings của train/reference samples, tìm neighbors gần nhất theo cosine similarity và dự đoán nhãn từ neighbors. k-NN giúp kiểm tra cấu trúc lân cận mà không cập nhật encoder.

### 14.3. Fine-tuning

Khởi tạo encoder bằng pretrained weights rồi huấn luyện tiếp trên downstream labels. Fine-tuning đo hiệu quả khi representation có thể thích nghi với tác vụ cụ thể.

### 14.4. Các chỉ số cần báo cáo

- Accuracy, macro-F1 hoặc metric phù hợp tác vụ downstream.
- Retrieval Recall@K/MRR nếu bài toán là tìm kiếm.
- Data efficiency: hiệu năng khi chỉ dùng một phần nhãn.
- Robustness khi thay đổi domain hoặc điều kiện thu.
- Pretraining compute, số epochs, batch size, queue size và thời gian huấn luyện.

Phải tách dữ liệu downstream test khỏi mọi quyết định tune pretraining/augmentation. Nếu dùng dữ liệu chưa nhãn của test distribution trong pretraining, cần công bố rõ protocol transductive/unsupervised exposure.

## 15. Các vấn đề thực nghiệm quan trọng

### 15.1. Representation collapse

Nếu mọi input được ánh xạ về cùng một vector, similarity giữa mọi cặp gần như giống nhau và representation không còn phân biệt mẫu. Contrastive loss với negatives tạo áp lực tránh nghiệm hằng trong cấu hình chuẩn, nhưng không bảo đảm representation luôn hữu ích hoặc tránh mọi dạng collapse.

Theo dõi:

- Phân phối pairwise cosine similarity.
- Variance của từng embedding dimension.
- Effective rank hoặc singular values của embedding matrix.
- Downstream linear probe/k-NN.

### 15.2. False negatives

Batch/queue có thể chứa mẫu cùng semantic class. SimCLR và MoCo chuẩn vẫn coi chúng là negatives nếu không có metadata/positive grouping. Đây là một hạn chế cần xem xét khi dữ liệu có nhiều lớp gần nhau hoặc duplicate samples.

### 15.3. Queue staleness trong MoCo

Key cũ được tạo bởi momentum encoder ở iteration trước. Queue càng lớn thì có thể chứa keys càng cũ. Momentum update chậm giúp giảm thay đổi biểu diễn, nhưng không xóa hoàn toàn độ trễ.

Có thể ablate queue size và momentum cùng nhau, theo dõi downstream quality, loss và throughput.

### 15.4. Batch normalization và distributed training

BatchNorm dùng thống kê batch, có thể tạo khác biệt giữa query và key views hoặc giữa workers. MoCo implementations thường cần xử lý key encoder BN state và batch shuffle. Ví dụ code ở trên bỏ BatchNorm để tập trung vào cơ chế queue; khi thay bằng CNN có BN, phải bổ sung xử lý tương ứng.

## 16. Thiết kế benchmark SimCLR và MoCo

Một protocol so sánh công bằng nên giữ:

1. Cùng dữ liệu pretraining và preprocessing.
2. Cùng backbone hoặc báo rõ số tham số/kiến trúc.
3. Cùng augmentation family và cường độ, trừ khi đang ablate augmentation.
4. Cùng số epochs hoặc ngân sách compute được công bố.
5. Cùng downstream split, label budget và evaluation head.
6. Cùng cách chọn checkpoint và random seeds.

Các tham số cần ghi:

| Nhóm | SimCLR | MoCo |
|---|---|---|
| Encoder | Backbone, output dimension | Query/key backbone, output dimension |
| Projection | MLP depth/hidden/projection dim | Projection/key dimension |
| Contrastive | Temperature, global batch size | Temperature, queue size |
| Optimization | Optimizer, LR, weight decay, scheduler | Optimizer, LR, weight decay, scheduler |
| MoCo-specific | — | Momentum coefficient, queue update policy |
| Augmentation | Crop/color/blur/etc. | Crop/color/blur/etc. |

### 16.1. Ablation gợi ý

- Temperature thấp/vừa/cao.
- Batch size SimCLR hoặc queue size MoCo.
- Momentum coefficient của key encoder.
- Có/không projection head hoặc thay đổi chiều projection.
- Mức độ crop, color jitter, blur.
- Linear probe so với fine-tuning.

Không thay đồng thời nhiều yếu tố nếu mục tiêu là xác định nguyên nhân cải thiện.

## 17. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách kiểm tra |
|---|---|---|
| Hai views dùng cùng một augmentation deterministic | Positive pair quá dễ | Lấy hai transform độc lập |
| Augmentation làm đổi ngữ nghĩa | Positive label sai | Kiểm tra mẫu sau transform |
| SimCLR không mask self-similarity | Anchor tự trở thành candidate | Đặt diagonal logits thành âm vô cực |
| Sai positive index trong 2N embeddings | Ghép nhầm cặp | Kiểm tra mapping i với i+N |
| Không normalize embeddings | Similarity phụ thuộc norm | L2-normalize trước dot product |
| Temperature bằng 0 | Chia cho 0 | Bảo đảm temperature dương |
| Dùng projector output downstream mà không ghi rõ | So sánh representation không nhất quán | Chỉ rõ dùng h hay z |
| MoCo key encoder nhận gradient | Momentum encoder không còn đúng vai trò | requires_grad=False và no_grad |
| Không EMA update key encoder | Keys thay đổi không theo momentum protocol | Kiểm tra công thức update |
| Enqueue trước khi tính negative logits | Positive key có thể nằm trong negative queue | Tính logits rồi mới enqueue |
| Queue pointer không wrap đúng | Ghi đè sai hoặc lỗi index | Cập nhật pointer modulo K |
| Batch lớn hơn queue | Ghi queue không hợp lệ | Kiểm tra batch size và queue size |
| Không đồng bộ queue giữa workers | Các replica có dictionary khác nhau | Gather keys và đồng bộ update |
| Dùng downstream test labels để lọc negatives | Leakage | Tách pretraining và evaluation protocol |

## 18. Bài tập tự kiểm tra

### Bài 1 — Positive và negative pairs

Một minibatch có \(N=6\) ảnh gốc, mỗi ảnh tạo hai views.

1. Có bao nhiêu embeddings sau encoder?
2. Với một anchor trong SimCLR, có bao nhiêu positive và negatives?
3. Có bao nhiêu anchors được tính loss đối xứng?

### Bài 2 — NT-Xent denominator

Với batch gồm \(N=3\) mẫu gốc:

1. Mỗi anchor có bao nhiêu candidates trong denominator?
2. Vì sao không đưa chính anchor vào denominator?
3. Nếu hai views của cùng mẫu bị ghép nhầm index, loss học điều gì sai?

### Bài 3 — Temperature

Hai anchors có positive similarity 0,8 và negative similarity 0,5.

1. Logit chênh lệch bằng bao nhiêu nếu temperature là 0,1?
2. Logit chênh lệch bằng bao nhiêu nếu temperature là 0,5?
3. Temperature nhỏ làm softmax nhạy hơn hay ít nhạy hơn với chênh lệch similarity?

### Bài 4 — Momentum update

Một tham số key encoder hiện tại là 2, query encoder là 4 và momentum \(m=0,9\).

1. Tính tham số key encoder sau EMA update.
2. Nếu m tiến gần 1, key encoder thay đổi nhanh hay chậm?
3. Vì sao MoCo không cập nhật key encoder bằng gradient trực tiếp?

### Bài 5 — FIFO queue

Queue có kích thước 5 và pointer hiện tại là 3. Một batch gồm 2 keys mới được enqueue.

1. Hai vị trí queue nào bị ghi đè?
2. Pointer mới là bao nhiêu?
3. Nếu batch size là 6 trong queue size 5, implementation cần xử lý thế nào?

### Bài 6 — So sánh SimCLR và MoCo

Một GPU không đủ memory cho batch SimCLR lớn.

1. MoCo giải quyết giới hạn số negatives bằng thành phần nào?
2. Trade-off khi queue rất lớn là gì?
3. Vai trò momentum encoder đối với queue consistency?

### Bài 7 — False negatives

Hai ảnh khác nhau trong batch cùng chứa một loại đối tượng hiếm, nhưng không có nhãn trong pretraining.

1. SimCLR chuẩn coi chúng là gì?
2. Vì sao đây có thể gây hại?
3. Nêu hai hướng xử lý mà không sử dụng downstream test labels.

### Bài 8 — Đánh giá downstream

Bạn pretrain một encoder bằng SimCLR và một encoder bằng MoCo.

1. Thiết kế linear probing để so sánh representation.
2. Những yếu tố nào phải giữ cố định?
3. Vì sao cần báo cả linear probing và fine-tuning?
4. Nêu các thông tin pretraining cần công bố để benchmark tái lập.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Có \(2N=12\) embeddings. Mỗi anchor có 1 positive và \(2N-2=10\) negatives. Có 12 anchors được tính loss.

**Bài 2.** Denominator có \(2N-1=5\) candidates: một positive và bốn negatives. Loại self để anchor không đạt loss thấp bằng cách so với chính nó. Ghép nhầm index khiến mô hình kéo hai mẫu khác nhau lại gần và đẩy positive thật ra xa.

**Bài 3.** Chênh lệch similarity là 0,3. Với \(\tau=0,1\), logit difference là 3; với \(\tau=0,5\), là 0,6. Temperature nhỏ làm softmax sắc và nhạy hơn với chênh lệch logits.

**Bài 4.** \(0,9\times2+0,1\times4=2,2\). Momentum gần 1 làm key encoder thay đổi chậm. Điều này giúp embeddings cũ trong queue tương đối nhất quán với embedding space hiện tại.

**Bài 5.** Ghi vào vị trí 3 và 4 theo index zero-based; pointer mới là \((3+2)\bmod5=0\). Batch lớn hơn queue cần chia nhỏ/thiết kế quy tắc enqueue phù hợp; ví dụ code ở bài giới hạn batch size không vượt queue size.

**Bài 6.** FIFO queue lưu keys từ nhiều iteration, cho số negatives lớn mà không cần batch tương ứng lớn. Queue lớn tăng memory/compute và độ cũ của keys. Momentum encoder làm key representation thay đổi chậm, giảm inconsistency.

**Bài 7.** SimCLR chuẩn coi chúng là negatives vì khác instance. Đẩy hai mẫu cùng ngữ nghĩa ra xa có thể làm representation kém semantic. Có thể dùng multi-positive grouping nếu có metadata hợp lệ, hoặc debiased contrastive/filtering không dùng test labels.

**Bài 8.** Đóng băng encoder, trích xuất cùng layer representation, huấn luyện linear head với cùng train labels/split và tuning budget. Giữ downstream data, preprocessing, feature dimension protocol, optimizer/head, seeds và checkpoint selection. Linear probe đo chất lượng feature cố định; fine-tuning đo khả năng thích nghi. Công bố backbone, augmentation, epochs, batch size, temperature, optimizer, queue size/momentum với MoCo và compute.

</details>

## 19. Checklist trước khi kết luận representation tốt

- [ ] Positive views được tạo từ cùng mẫu gốc và augmentation bảo toàn ngữ nghĩa.
- [ ] Negative candidates tuân theo protocol, có xem xét false negatives.
- [ ] Embeddings được normalize và temperature dương.
- [ ] SimCLR loại self-similarity và ghép đúng positive index.
- [ ] SimCLR dùng global batch size đã công bố.
- [ ] MoCo key encoder được khởi tạo từ query encoder và không nhận gradient.
- [ ] Momentum update dùng đúng EMA coefficient.
- [ ] Queue cập nhật FIFO đúng pointer và enqueue sau khi tính logits.
- [ ] Distributed training đồng bộ keys/queue theo cùng protocol.
- [ ] Đã theo dõi collapse, similarity distribution và embedding variance.
- [ ] Đánh giá bằng linear probing, k-NN và/hoặc fine-tuning.
- [ ] Downstream test labels không tham gia pretraining hoặc tune augmentation.
- [ ] Báo đầy đủ batch size, temperature, queue size, momentum, epochs và compute.

**Kết luận:** SimCLR học representation bằng NT-Xent trên hai views của mỗi mẫu và negatives trong batch. MoCo dùng query encoder, momentum key encoder và FIFO queue để duy trì dictionary negatives lớn qua nhiều iteration. SimCLR đơn giản về kiến trúc nhưng phụ thuộc global batch; MoCo giảm phụ thuộc batch size bằng queue nhưng phải quản lý key staleness và consistency. Chất lượng representation cần được xác nhận bằng downstream evaluation có kiểm soát, đồng thời theo dõi augmentation semantics, false negatives và chi phí pretraining.
