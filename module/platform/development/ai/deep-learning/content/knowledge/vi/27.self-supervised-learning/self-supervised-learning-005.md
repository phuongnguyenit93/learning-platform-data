# Contrastive loss, temperature và ảnh hưởng của kích thước batch

Trong module **AI_DEEP_LEARNING**, học tự giám sát (self-supervised learning) khai thác cấu trúc của dữ liệu chưa gán nhãn để học biểu diễn có thể tái sử dụng cho phân loại, tìm kiếm, phân cụm hoặc các tác vụ downstream. Một hướng phổ biến là **contrastive learning**: tạo các view khác nhau từ cùng một mẫu để hình thành cặp dương (positive pair), đồng thời dùng các mẫu khác làm cặp âm (negative pairs). Mô hình học cách đưa biểu diễn của positive pair lại gần nhau và tách chúng khỏi negative examples.

**Contrastive loss** xác định cách so sánh positive với negatives trong một không gian embedding. **Temperature** điều chỉnh độ sắc của phân phối softmax trên similarity scores. **Batch size** ảnh hưởng trực tiếp số negative examples có sẵn trong mỗi bước tối ưu, đồng thời tác động tới memory, compute, false negatives và độ nhiễu gradient. Ba yếu tố này tương tác với nhau: tăng batch có thể cung cấp nhiều negative hơn, nhưng cũng tăng nguy cơ hai mẫu cùng ngữ nghĩa bị xem là âm; giảm temperature làm phân phối sắc hơn, nhưng có thể khiến một vài hard negatives chi phối gradient.

Bài học thuộc chương **Học tự giám sát** trình bày InfoNCE, NT-Xent, positive/negative construction, cosine similarity, temperature scaling, ảnh hưởng của batch size, false negatives, augmentation và projection head. Các ví dụ PyTorch xây dựng similarity matrix, mask self-similarity và tính symmetric contrastive loss. Phần đánh giá hướng dẫn đo retrieval, linear probe, k-NN, robustness và collapse; đồng thời phân biệt global batch với microbatch/gradient accumulation và cách mở rộng negative pool trong distributed training.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mục tiêu của contrastive representation learning.
2. Phân biệt positive pair, negative pair, anchor và candidate set.
3. Mô tả cách tạo hai views từ cùng một sample bằng augmentation.
4. Viết công thức InfoNCE và NT-Xent loss.
5. Giải thích vì sao cosine similarity thường được dùng cùng L2 normalization.
6. Phân tích vai trò của temperature trong softmax và gradient.
7. Tính số negatives trong một batch SimCLR-style.
8. Phân tích lợi ích và chi phí của batch size lớn.
9. Nhận diện false negatives và ảnh hưởng tới representation.
10. Hiểu vì sao gradient accumulation không tự tạo global negative pool lớn hơn.
11. Phân biệt in-batch negatives, memory bank và queue-based negatives.
12. Xây dựng contrastive loss ổn định bằng PyTorch.
13. So sánh InfoNCE với supervised contrastive và cross-modal contrastive objectives.
14. Đánh giá embedding bằng retrieval, linear probe, k-NN và robustness.
15. Thiết kế thí nghiệm temperature/batch size có kiểm soát.
16. Phát hiện collapse, augmentation mismatch và các lỗi trong similarity matrix.

## 2. Contrastive learning là gì?

Contrastive learning học một hàm encoder:

\[
h=f_{\theta}(x),
\]

biến sample x thành embedding h. Trong nhiều kiến trúc, embedding tiếp tục qua projection head:

\[
z=g_{\phi}(h).
\]

Loss contrastive thường tính trên z trong lúc pretraining. Sau pretraining, downstream task có thể sử dụng h, z hoặc một representation khác theo protocol. Cần ghi rõ embedding nào được đánh giá.

Mục tiêu cơ bản là:
- Positive pairs: hai views có chung nguồn gốc hoặc được định nghĩa là cùng semantic instance.
- Negative pairs: các candidates không được ghép làm positive cho anchor hiện tại.
- Anchor: view đang được dùng làm điểm truy vấn.
- Candidate set: positive và các negatives được so sánh với anchor.

Một embedding space tốt giúp positive pairs có similarity cao hơn negative candidates, đồng thời giữ cấu trúc đủ hữu ích cho tác vụ mới.

### 2.1. Ví dụ

Lấy một ảnh gốc và tạo hai crop khác nhau. Hai crop là positive pair vì cùng bắt nguồn từ một ảnh. Các crop từ ảnh khác trong batch thường được dùng làm negatives.

Trong audio, có thể tạo hai views bằng crop thời gian hoặc augmentation âm thanh. Trong văn bản, hai views có thể là hai cách augment vẫn giữ nội dung. Trong graph, views có thể được tạo bằng feature masking hoặc edge perturbation có kiểm soát. Augmentation phải bảo toàn thông tin mà tác vụ cần học.

### 2.2. Similarity

Một hàm similarity phổ biến là cosine similarity:

\[
s(z_i,z_j)=
\frac{z_i^\top z_j}{\|z_i\|_2\|z_j\|_2}.
\]

Nếu L2-normalize embeddings trước, cosine similarity bằng tích vô hướng và thường nằm trong [-1,1]. Normalization giúp scale embedding không trực tiếp quyết định logit magnitude.

## 3. Positive pairs và cách tạo views

Positive pair là nền tảng của contrastive objective. Nếu hai views không còn giữ cùng thông tin quan trọng, mô hình bị yêu cầu học một invariance sai.

### 3.1. Instance discrimination

Trong instance discrimination, hai views của cùng một instance được xem là positive; views từ instance khác được xem là negatives. Cách này không cần class labels.

Tuy nhiên, hai instance khác nhau có thể cùng class hoặc cùng semantic content. Vì vậy, negative construction có thể tạo false negatives.

### 3.2. Augmentation cho ảnh

Các phép biến đổi thường gặp:
- Random resized crop.
- Horizontal flip khi không làm đổi nhãn/ngữ nghĩa.
- Color jitter.
- Blur.
- Grayscale hoặc solarization trong một số recipe.

Augmentation quá yếu có thể khiến task quá dễ, model học shortcut. Augmentation quá mạnh có thể phá hủy object hoặc đặc điểm cần nhận diện.

### 3.3. Augmentation cho audio, text và graph

- Audio: random crop, additive background noise, gain, time/frequency masking hoặc reverberation tùy task.
- Text: dropout/token masking hoặc biến đổi giữ nghĩa được kiểm chứng; paraphrase có thể đổi sắc thái và thực thể.
- Graph: node/edge dropout, subgraph sampling hoặc feature masking; cần giữ các quan hệ cấu trúc quan trọng.

Không có augmentation phổ quát. Mỗi loại dữ liệu cần xác định rõ yếu tố nào nên bất biến và yếu tố nào cần được giữ lại.

### 3.4. Positive pair quality

Nếu hai views quá giống nhau, contrastive task có thể trở nên tầm thường. Nếu quá khác nhau, positive pair không còn nhất quán. Cần đánh giá augmentation bằng:
- Visual/audio/text inspection trên samples.
- Preservation của task-relevant content.
- Performance trên validation downstream task.
- Robustness theo mức độ augmentation.

## 4. Negative pairs và candidate set

Với mỗi anchor, loss so sánh một positive với một tập negatives. Trong in-batch contrastive learning, các views từ samples khác trong cùng batch thường tạo negative candidates.

### 4.1. Vì sao cần negatives?

Nếu chỉ kéo positive pair lại gần nhau mà không có lực phân tách, tất cả embeddings có thể cùng hội tụ về một vector. Negative terms tạo áp lực phân biệt các instance trong candidate set.

### 4.2. In-batch negatives

Giả sử batch có B original samples và mỗi sample tạo hai views. Có 2B embeddings. Với mỗi anchor, có:
- 1 positive counterpart.
- 2B-2 negatives.
- 1 self entry bị loại khỏi candidate set.

Vì vậy, số negatives cho mỗi anchor là:

\[
K=2B-2.
\]

Ở đây B là số original samples, không phải số views. Nếu nói batch size theo số views, cần ghi rõ quy ước.

### 4.3. Candidate set không đồng nghĩa tất cả negatives đều đúng

In-batch negatives chỉ là negatives theo quy ước huấn luyện. Một số có thể cùng class, cùng chủ đề hoặc cùng semantic identity với anchor. Đây là nguồn false negatives cần xem xét ở mục sau.

## 5. InfoNCE loss

Với anchor i, một positive j+ và tập negative indices N(i), InfoNCE có dạng:

\[
\mathcal{L}_i
=
-\log
\frac{\exp(s_{i,j^+}/\tau)}
{\exp(s_{i,j^+}/\tau)+
\sum_{k\in N(i)}\exp(s_{i,k}/\tau)}.
\]

Trong đó:
- s là similarity score.
- tau > 0 là temperature.
- j+ là positive index.
- N(i) là negative candidate set.

Tử số là score của positive sau temperature scaling. Mẫu số chứa positive cùng toàn bộ negatives. Loss nhỏ khi positive chiếm xác suất softmax lớn trong candidate set.

### 5.1. Dạng xác suất

Định nghĩa:

\[
p(j\mid i)=
\frac{\exp(s_{ij}/\tau)}
{\sum_{a\in C(i)}\exp(s_{ia}/\tau)},
\]

trong đó C(i) gồm positive và negatives. Khi đó:

\[
\mathcal{L}_i=-\log p(j^+\mid i).
\]

Loss chính là cross-entropy giữa phân phối mục tiêu one-hot và phân phối softmax trên candidates.

### 5.2. Nhiều positives

Một số phương pháp có nhiều positive candidates cho một anchor. Khi đó cần định nghĩa rõ target distribution và cách tổng hợp positive log probabilities. Không nên áp công thức one-positive nguyên bản nếu batch có nhiều mẫu cùng nhãn hoặc nhiều views từ cùng semantic group.

### 5.3. Similarity và logits

Trong implementation, similarity score sau temperature scaling được gọi là logits:

\[
\ell_{ij}=\frac{s_{ij}}{\tau}.
\]

Các logits được đưa vào cross-entropy. Không áp thêm softmax trước khi gọi PyTorch cross-entropy vì hàm này tự thực hiện log-softmax ổn định số học.

## 6. NT-Xent loss và SimCLR-style objective

NT-Xent là dạng normalized temperature-scaled cross-entropy thường dùng trong SimCLR. Với B samples, tạo hai views mỗi sample và ghép thành 2B embeddings.

Đánh số:
- View 1 của sample i ở vị trí i.
- View 2 của sample i ở vị trí i+B.
- Positive của i là i+B.
- Positive của i+B là i.

Self-similarity bị loại khỏi denominator. Mỗi embedding lần lượt đóng vai anchor, nên loss được tính theo cả hai hướng.

### 6.1. Công thức

Với 2B embeddings đã normalize, gọi z_i là anchor và p(i) là index positive:

\[
\mathcal{L}_{NT-Xent}
=
\frac{1}{2B}
\sum_{i=1}^{2B}
-\log
\frac{\exp(z_i^\top z_{p(i)}/\tau)}
{\sum_{a=1}^{2B}\mathbb{1}_{[a\ne i]}
\exp(z_i^\top z_a/\tau)}.
\]

Denominator bỏ self entry nhưng gồm positive và 2B-2 negatives.

### 6.2. Vì sao tính symmetric?

Nếu chỉ tính view 1 làm anchor, view 2 chỉ đóng vai candidates. Tính cả hai hướng sử dụng đầy đủ embeddings và tạo objective đối xứng giữa hai views.

### 6.3. Batch size tối thiểu

Với B=1, mỗi anchor chỉ có positive counterpart và không có negative. Softmax trên một candidate có xác suất 1, loss bằng 0 và không tạo tín hiệu contrastive hữu ích. SimCLR-style in-batch objective cần B ít nhất bằng 2.

## 7. Temperature là gì?

Temperature tau điều chỉnh độ sắc của softmax:

\[
p_j=
\frac{\exp(s_j/\tau)}
{\sum_k\exp(s_k/\tau)}.
\]

- Tau nhỏ: logits được phóng đại, phân phối sắc hơn.
- Tau lớn: logits bị co lại, phân phối mềm hơn.

Temperature không thay đổi thứ tự similarity nếu tau dương, nhưng thay đổi độ tập trung xác suất và gradient.

### 7.1. Temperature thấp

Khi tau nhỏ, chênh lệch similarity nhỏ cũng tạo chênh lệch logit lớn. Những candidates có similarity cao sẽ nhận phần lớn xác suất. Điều này khiến model tập trung mạnh vào positive và hard negatives.

Rủi ro:
- Gradient có thể tập trung vào một số candidates.
- False negatives có similarity cao có thể gây tín hiệu đẩy sai.
- Optimization nhạy hơn với noise và batch composition.
- Logits có thể có scale lớn, cần theo dõi numerical stability.

### 7.2. Temperature cao

Khi tau lớn, phân phối mềm hơn và xác suất trải đều hơn trên candidates. Gradient ít tập trung vào hard negatives nhất thời.

Rủi ro:
- Positive và negatives khó phân biệt trong softmax.
- Tín hiệu contrastive có thể yếu.
- Model có thể học separation chậm hơn.

### 7.3. Temperature không phải learning rate

Learning rate điều khiển bước cập nhật tham số. Temperature điều khiển cách similarity scores chuyển thành phân phối xác suất trong loss. Hai tham số có thể tương tác trong optimization nhưng không thay thế nhau.

## 8. Temperature ảnh hưởng tới gradient

Với một anchor và cross-entropy trên logits s_j/tau, gradient theo similarity score là:

\[
\frac{\partial \mathcal{L}}{\partial s_j}
=
\frac{p_j-y_j}{\tau},
\]

trong đó y_j=1 nếu j là positive target và bằng 0 cho các candidates khác.

Công thức cho thấy tau ảnh hưởng cả softmax probabilities p_j lẫn hệ số 1/tau. Vì vậy giảm tau không đơn giản chỉ “tăng trọng số hard negatives”; nó thay đổi toàn bộ phân phối và gradient.

### 8.1. Diễn giải gradient

- Positive có xác suất thấp thường nhận gradient kéo similarity tăng.
- Negative có xác suất cao nhận gradient đẩy similarity giảm.
- Negative rất dễ có xác suất gần 0 nên gradient trực tiếp nhỏ.
- Hard negatives có similarity cao thường nhận gradient lớn hơn các negatives dễ.

Nếu một hard negative thực ra cùng semantic class, gradient có thể đẩy hai biểu diễn đáng lẽ nên gần nhau ra xa.

### 8.2. Chọn temperature bằng validation

Thử một dải tau phù hợp với kiến trúc và embedding normalization, ví dụ 0.03, 0.05, 0.1, 0.2. Đây chỉ là điểm khởi đầu minh họa, không phải giá trị mặc định cho mọi dataset.

Giữ các yếu tố khác cố định và so sánh:
- Contrastive validation loss.
- Retrieval Recall@K.
- Linear probe hoặc k-NN.
- Embedding uniformity/variance.
- Stability giữa seeds.

Không chọn tau chỉ vì training loss thấp nhất.

## 9. Batch size và số lượng negatives

Với B original samples và hai views/sample, số negatives mỗi anchor trong NT-Xent là:

\[
K=2B-2.
\]

Ví dụ:

| Original batch B | Total views 2B | Negatives/anchor |
|---:|---:|---:|
| 16 | 32 | 30 |
| 32 | 64 | 62 |
| 64 | 128 | 126 |
| 128 | 256 | 254 |
| 256 | 512 | 510 |

Tăng B mở rộng candidate set. Mỗi anchor phải phân biệt positive với nhiều alternatives hơn. Điều này có thể cung cấp tín hiệu phong phú, đặc biệt khi negative pool đa dạng.

### 9.1. Lợi ích của batch lớn

- Nhiều in-batch negatives hơn.
- Xác suất có hard negatives đa dạng tăng.
- Gradient có thể phản ánh rộng hơn phân phối samples.
- Có thể cải thiện representation trong một số contrastive recipes.

Lợi ích phụ thuộc dataset, augmentation, temperature, architecture và training budget. Batch lớn không bảo đảm representation tốt hơn.

### 9.2. Chi phí của batch lớn

- Tốn memory cho activations và similarity matrix.
- Tăng compute cho pairwise similarities.
- Có thể cần nhiều GPU và communication.
- Có thể tăng false negatives.
- Thay đổi gradient noise và batch normalization statistics.
- Cần tune learning rate/warmup theo recipe.

Với 2B embeddings, dense similarity matrix có kích thước 2B × 2B, nên chi phí ma trận tăng bậc hai theo B.

### 9.3. Negative diversity

Số lượng negatives không đồng nghĩa diversity. Nếu batch chứa nhiều near-duplicates, candidates có thể trùng lặp thông tin. Nếu batch bị lệch domain hoặc class, negative pool không đại diện dữ liệu deployment.

Cần theo dõi cách sampler tạo batch và mức độ đa dạng của samples.

## 10. Tương tác giữa temperature và batch size

Temperature và batch size phải được xem cùng nhau. Khi B tăng, số negatives tăng. Softmax denominator có thêm terms; xác suất positive và phân bố gradient có thể thay đổi ngay cả khi tau giữ nguyên.

### 10.1. Batch lớn với temperature thấp

Nhiều candidates cùng với phân phối sắc có thể làm loss tập trung mạnh vào top-scoring negatives. Điều này tạo hard-negative pressure cao nhưng cũng nhạy với false negatives và noisy similarities.

### 10.2. Batch nhỏ với temperature cao

Candidate set nhỏ và softmax mềm có thể tạo tín hiệu phân biệt yếu. Model có thể chưa học separation đủ rõ, nhưng optimization đôi khi ổn định hơn tùy setup.

### 10.3. Không có quy tắc scale temperature phổ quát

Không nên tự động nhân hoặc chia temperature theo batch size nếu chưa có cơ sở thực nghiệm. Cần sweep cặp (B, tau), giữ các yếu tố khác cố định và báo cả chất lượng, latency, memory.

### 10.4. Ma trận thí nghiệm

| Thí nghiệm | Batch size | Temperature | Mục đích |
|---|---:|---:|---|
| A | Nhỏ | Thấp | Kiểm tra separation mạnh với ít negatives |
| B | Nhỏ | Cao | Kiểm tra phân phối mềm |
| C | Lớn | Thấp | Kiểm tra hard-negative pressure và false negatives |
| D | Lớn | Cao | Kiểm tra nhiều candidates với softmax mềm |

Đây là thiết kế so sánh định tính. Chọn các giá trị cụ thể theo memory budget và validation protocol.

## 11. False negatives

False negative xảy ra khi hai samples được xem là negatives theo instance identity nhưng thực tế có cùng class hoặc semantic content liên quan.

Ví dụ:
- Hai ảnh khác nhau cùng mô tả một loại xe.
- Hai câu diễn đạt cùng ý nghĩa.
- Hai bản ghi audio từ cùng speaker hoặc cùng loại âm thanh.
- Hai subgraphs cùng thể hiện một motif.

Contrastive loss có thể đẩy các embeddings này xa nhau dù downstream task mong muốn chúng gần nhau.

### 11.1. Vì sao batch lớn có thể tăng false negatives?

Batch lớn đưa nhiều samples vào candidate set hơn. Nếu dataset có nhiều samples cùng semantic class, xác suất một anchor gặp false negative trong batch có thể tăng.

Điều này không có nghĩa batch lớn luôn xấu: nhiều negatives hữu ích vẫn có thể giúp representation. Cần cân bằng negative diversity với semantic collision.

### 11.2. Cách giảm tác động

- Dùng metadata/labels nếu được phép để phát hiện positives bổ sung.
- Dùng multi-positive hoặc supervised contrastive objective khi có nhãn.
- Lọc các near-duplicates hoặc known same-entity samples.
- Dùng debiased contrastive objectives phù hợp.
- Giảm weight của ambiguous negatives nếu protocol có căn cứ.
- Thiết kế sampler giảm collisions khi dữ liệu có cấu trúc nhóm rõ.

Không nên loại mọi hard negative một cách máy móc; một số hard negatives là cần thiết để học ranh giới representation.

### 11.3. False negative và hard negative

Hard negative có similarity cao với anchor. Nó có thể là:
- Một negative thực sự khó và hữu ích.
- Một false negative cùng semantic class.
- Một duplicate hoặc near-duplicate do dữ liệu.

Similarity cao tự nó không cho biết candidate thuộc trường hợp nào. Cần kiểm tra metadata hoặc sample inspection.

## 12. Augmentation và invariance

Contrastive objective học invariance đối với các biến đổi tạo positive pairs. Nếu augmentation thay đổi thuộc tính quan trọng, model có thể học bỏ qua tín hiệu cần thiết.

### 12.1. Invariance có chủ đích

Ví dụ, horizontal flip có thể phù hợp với một số ảnh tự nhiên nhưng không phù hợp với chữ, ký hiệu hoặc ảnh y khoa có định hướng. Time masking có thể hữu ích cho audio nhưng nếu che mất keyword ngắn thì phá task. Edge dropout có thể tăng robustness cho graph nhưng có thể xóa bridge edge mang thông tin quan trọng.

### 12.2. Augmentation strength

Nên thử các mức augmentation:
- Weak: views gần nhau.
- Moderate: thay đổi vừa phải nhưng giữ semantic content.
- Strong: tạo invariance khó hơn.

Đánh giá trên downstream tasks và các slices. Training loss thấp với augmentation yếu không chứng minh model học biểu diễn tổng quát.

### 12.3. Positive pair mismatch

Nếu hai views không còn cùng semantic identity, loss sẽ buộc model học một quan hệ sai. Đây là vấn đề dữ liệu/objective, không thể luôn sửa bằng temperature hoặc batch size.

## 13. Projection head và representation được sử dụng

Nhiều contrastive frameworks thêm projection head g_phi sau encoder f_theta:

\[
h=f_{\theta}(x),\qquad z=g_{\phi}(h).
\]

Loss được tính trên z. Downstream tasks thường có thể dùng h, nhưng cần xác minh bằng evaluation.

### 13.1. Vì sao có projection head?

Projection head tạo không gian chuyên biệt để contrastive objective áp đặt invariance. Encoder representation h có thể giữ thêm thông tin hữu ích cho downstream task trong khi z được tối ưu cho contrastive separation.

Đây là một lựa chọn kiến trúc thực nghiệm, không phải định luật. Cần so sánh linear probe trên h và z.

### 13.2. L2 normalization

Trước similarity, thường normalize z:

\[
\bar z=\frac{z}{\max(\|z\|_2,\epsilon)}.
\]

Điều này giới hạn similarity vào cosine-like scale và giảm việc model chỉ tăng norm để làm logits lớn.

### 13.3. Projection dimension

Projection dimension quá nhỏ có thể làm mất thông tin cần cho contrastive task; quá lớn tăng parameters và compute. Nên báo dimension và kiểm tra downstream representations.

## 14. PyTorch: xây dựng NT-Xent loss

Ví dụ dưới đây nhận hai batches embedding z1 và z2, mỗi tensor có shape (B,D). Hai tensors phải được ghép cặp theo cùng thứ tự sample.

```python
import torch
import torch.nn.functional as F

def nt_xent_loss(z1, z2, temperature=0.1):
    if z1.ndim != 2 or z2.ndim != 2:
        raise ValueError("z1 và z2 phải có shape (B, D)")
    if z1.shape != z2.shape:
        raise ValueError("Hai views phải có cùng shape")
    if temperature <= 0:
        raise ValueError("temperature phải dương")

    batch_size = z1.shape[0]
    if batch_size < 2:
        raise ValueError("Cần ít nhất hai samples để có negatives")

    z = torch.cat([z1, z2], dim=0).float()
    z = F.normalize(z, p=2, dim=1)

    logits = torch.matmul(z, z.T) / temperature

    total_views = 2 * batch_size
    self_mask = torch.eye(
        total_views,
        dtype=torch.bool,
        device=z.device,
    )
    logits = logits.masked_fill(self_mask, float("-inf"))

    indices = torch.arange(batch_size, device=z.device)
    targets = torch.cat([
        indices + batch_size,
        indices,
    ])

    return F.cross_entropy(logits, targets)
```

### 14.1. Giải thích target indices

Tensor z được nối theo thứ tự [z1_0,...,z1_B-1,z2_0,...,z2_B-1]. Vì vậy:
- Anchor i thuộc z1 có positive index i+B.
- Anchor i+B thuộc z2 có positive index i.

Targets có đúng 2B phần tử, mỗi phần tử chỉ ra cột positive tương ứng trong một hàng logits.

### 14.2. Vì sao mask diagonal?

Mỗi embedding có similarity với chính nó bằng 1 sau normalization. Nếu không mask diagonal, self-match thường có logit cao nhất và loss có thể trở nên sai mục tiêu. Diagonal phải bị loại, còn positive counterpart vẫn giữ lại.

### 14.3. Không softmax thủ công

PyTorch cross_entropy nhận logits thô và thực hiện log-softmax ổn định số học. Không gọi softmax trước rồi mới đưa probabilities vào cross_entropy.

## 15. PyTorch: encoder và projection head

Một ví dụ MLP đơn giản cho vector input:

```python
import torch.nn as nn

class EncoderWithProjector(nn.Module):
    def __init__(self, input_dim, hidden_dim=512, rep_dim=256, proj_dim=128):
        super().__init__()

        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, rep_dim),
        )

        self.projector = nn.Sequential(
            nn.Linear(rep_dim, rep_dim),
            nn.ReLU(),
            nn.Linear(rep_dim, proj_dim),
        )

    def forward(self, x):
        h = self.encoder(x)
        z = self.projector(h)
        return h, z
```

Với ảnh, encoder thường là CNN/ViT; với audio, có thể là convolutional encoder hoặc Transformer; với graph, là GNN. Projection head có thể được thay đổi nhưng phải dùng cùng objective và protocol khi so sánh.

### 15.1. Training step

```python
model = EncoderWithProjector(input_dim=128)
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)
temperature = 0.1

for view1, view2 in train_loader:
    h1, z1 = model(view1)
    h2, z2 = model(view2)

    loss = nt_xent_loss(
        z1,
        z2,
        temperature=0.1,
    )

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
```

Các hàm augment_view_1 và augment_view_2 là augmentation pipeline theo domain. Ví dụ này minh họa training step; hệ thống đầy đủ cần validation, checkpoint, scheduler, seed và logging.

## 16. Numerical stability và mixed precision

Contrastive loss tạo similarity matrix và softmax logits. Một số thực hành giúp ổn định:
- L2 normalize embeddings với epsilon.
- Tính similarity/logits ở float32 khi encoder chạy mixed precision.
- Dùng cross_entropy trên logits thay vì tự tính exp và chia.
- Kiểm tra NaN/Inf ở embeddings, logits và loss.
- Chọn temperature dương và theo dõi logit range.
- Dùng gradient clipping nếu optimization có spikes, theo validation.

### 16.1. AMP

Có thể dùng autocast cho encoder/projector, sau đó chuyển embeddings sang float32 trước normalization và similarity. Cần kiểm tra scaler/optimizer theo phiên bản PyTorch.

```python
temperature = 0.1
with torch.autocast(device_type="cuda", dtype=torch.float16):
    h1, z1 = model(view1)
    h2, z2 = model(view2)

loss = nt_xent_loss(
    z1.float(),
    z2.float(),
    temperature=temperature,
)
```

Đoạn này giả định CUDA và model/inputs đã ở device phù hợp. Nếu dùng CPU hoặc dtype khác, cần thay autocast configuration.

## 17. Batch size và memory complexity

Similarity matrix của 2B views có shape (2B,2B). Số phần tử:

\[
(2B)^2=4B^2.
\]

Vì vậy, memory cho logits tăng bậc hai theo original batch size. Embedding matrix chỉ có 2B × D phần tử, nhưng pairwise similarity tạo ma trận lớn hơn khi B tăng.

### 17.1. Ví dụ quy mô

- B=64: 128 × 128 = 16.384 logits.
- B=256: 512 × 512 = 262.144 logits.
- B=1.024: 2.048 × 2.048 = 4.194.304 logits.

Đây chỉ là số phần tử logits; training còn cần encoder activations, gradients, optimizer states và intermediate buffers.

### 17.2. Compute

Tính similarity dense giữa 2B vectors chiều D có chi phí xấp xỉ O(B²D). Với batch lớn, matrix multiplication có thể hiệu quả trên GPU, nhưng memory và communication vẫn là giới hạn.

### 17.3. Batch size và optimization

Tăng batch size có thể thay đổi gradient variance, number of negatives và số optimizer updates trên mỗi epoch nếu dataset/budget cố định. Khi so sánh, cần nói rõ giữ cố định:
- Số epochs.
- Số optimizer steps.
- Số examples đã thấy.
- Tổng compute hoặc wall-clock budget.

Nếu chỉ giữ số epochs, batch lớn có ít steps hơn; đây là một thay đổi confounder.

## 18. Gradient accumulation có tương đương batch lớn không?

Gradient accumulation chia một effective update thành nhiều microbatches. Nó giúp tăng effective batch cho gradient của supervised losses thông thường, nhưng với in-batch contrastive loss, mỗi microbatch chỉ nhìn negatives có trong chính microbatch đó.

Ví dụ 4 microbatches, mỗi microbatch có B=32:
- Gradient accumulation có thể cập nhật weights sau khi cộng gradient từ 4 losses.
- Mỗi anchor vẫn chỉ so sánh với 2×32−2=62 negatives trong loss của microbatch.
- Một batch thật B=128 có 254 negatives cho mỗi anchor.

Do đó hai cách không tương đương về candidate set và objective.

### 18.1. Khi nào accumulation hữu ích?

Accumulation hữu ích nếu mục tiêu là tăng số examples đóng góp vào một optimizer update mà không yêu cầu cross-microbatch negatives. Nhưng không nên báo nó như global contrastive batch size 128 nếu negatives chỉ ở microbatch size 32.

### 18.2. Cách tạo negative pool lớn hơn

Có thể dùng:
- Cross-device all-gather embeddings.
- Memory bank.
- Momentum encoder và queue.
- Gradient-preserving gather hoặc custom autograd.
- Chunked similarity computation nếu muốn giảm memory mà vẫn giữ candidate set.

Mỗi phương pháp có trade-off về gradient, staleness, communication và implementation complexity.

## 19. Distributed training và global negatives

Khi training trên W devices, mỗi device giữ b local original samples. Nếu gather embeddings của hai views từ tất cả devices, global batch có:

\[
B_{global}=Wb,
\qquad
K=2Wb-2.
\]

Điều này mở rộng negative pool mà không cần một GPU đơn lẻ giữ toàn bộ encoder activations.

### 19.1. Local loss và global loss

Nếu mỗi device chỉ tính loss với local candidates, số negatives vẫn dựa trên local batch. Nếu dùng all-gather, candidate set có thể gồm embeddings từ các devices khác.

Cần xác định all-gather có truyền gradient hay không. Gather không gradient có thể khiến embeddings từ các rank khác đóng vai constants trong một phần objective; điều này khác với gradient-preserving global contrastive training.

### 19.2. Positive index và rank offsets

Khi gather nhiều ranks, phải tính global ordering và positive indices chính xác. Lỗi offset có thể ghép anchor với positive của sample khác mà không gây shape error.

### 19.3. Communication cost

All-gather cần truyền embeddings giữa devices. Khi D hoặc global batch lớn, communication có thể trở thành bottleneck. Đo step time và scaling efficiency, không chỉ GPU utilization.

## 20. Memory bank và queue-based negatives

Một cách tăng negative pool mà không phải đưa toàn bộ samples vào cùng batch là lưu embeddings từ các bước trước trong memory bank hoặc queue.

### 20.1. Memory bank

Memory bank giữ embedding cho nhiều instances. Anchor hiện tại được so sánh với stored embeddings. Ưu điểm là negative pool lớn; nhược điểm là embeddings có thể stale vì encoder đã thay đổi sau khi chúng được tạo.

### 20.2. Momentum encoder và queue

Một số phương pháp dùng momentum encoder để tạo keys ổn định hơn và đưa chúng vào queue. Query encoder được cập nhật bằng gradient; key encoder cập nhật bằng moving average.

Cách này cho phép nhiều negatives mà không cần backprop qua toàn bộ queue. Tuy nhiên, queue entries có tuổi khác nhau và có thể không khớp hoàn toàn với encoder hiện tại.

### 20.3. Queue size

Queue lớn tăng số candidates nhưng cũng tăng compute và nguy cơ false negatives. Cần tune queue size cùng momentum coefficient, temperature và data diversity.

### 20.4. Không trộn các cách đếm batch

Khi báo batch size, nên ghi riêng:
- Per-device original batch.
- Number of devices.
- Global original batch.
- Number of views.
- Queue/memory-bank size.
- Total negatives per anchor.

Những con số này giúp tái lập đúng candidate set.

## 21. Các biến thể contrastive objective

### 21.1. InfoNCE

InfoNCE thường dùng một positive cho mỗi anchor cùng nhiều negatives. Đây là objective nền tảng của nhiều contrastive methods.

### 21.2. NT-Xent

NT-Xent thường được dùng trong SimCLR-style training với normalized embeddings, temperature scaling và symmetric two-view pairs.

### 21.3. Supervised contrastive loss

Khi có labels, một anchor có thể có nhiều positives cùng class. Supervised contrastive loss kéo các samples cùng class gần nhau và tách khỏi samples khác class. Đây không còn là hoàn toàn self-supervised vì dùng label supervision.

### 21.4. Cross-modal contrastive loss

Trong image-text hoặc audio-text matching, positive pair gồm hai modalities tương ứng. Similarity matrix giữa hai batches có thể được tối ưu theo hai hướng: image-to-text và text-to-image. Temperature/logit scale điều khiển độ sắc của matching distribution.

### 21.5. Non-contrastive methods

Một số self-supervised methods tránh explicit negative pairs bằng architectural asymmetry, stop-gradient, predictor hoặc variance/covariance regularization. Chúng không phải InfoNCE với negative pool bằng 0; cơ chế chống collapse khác nhau.

## 22. Collapse và chẩn đoán representation

Representation collapse xảy ra khi embeddings mất variation, ví dụ mọi input được ánh xạ gần như cùng một vector. Khi đó pairwise similarities gần như giống nhau và downstream utility kém.

### 22.1. Dấu hiệu

- Embedding variance theo dimension gần 0.
- Pairwise cosine similarity giữa nhiều samples đều gần 1.
- Linear probe/k-NN kém.
- Retrieval không phân biệt được samples.
- Norms hoặc logits có phân phối bất thường.
- Training loss giảm nhưng validation representation không cải thiện.

### 22.2. Nguyên nhân có thể

- Negative mask sai hoặc self-similarity không bị loại.
- Positive indices sai.
- Augmentation phá nội dung hoặc quá yếu.
- Temperature không phù hợp.
- Learning rate/optimization bất ổn.
- Embedding normalization hoặc projector lỗi.
- Batch có quá ít negatives.
- Dữ liệu duplicate hoặc sampler tạo candidate set bất thường.

### 22.3. Kiểm tra nhanh

Vẽ histogram cosine similarities cho positive pairs và negative pairs. Positive distribution thường nên dịch về similarity cao hơn negative distribution, nhưng hai distributions có thể overlap. Theo dõi per-dimension variance và embedding norm qua training.

## 23. Đánh giá representation sau pretraining

Contrastive training loss là metric tối ưu objective, không phải thước đo duy nhất của representation quality.

### 23.1. Linear probe

Freeze encoder và huấn luyện linear classifier trên labeled training subset. Đánh giá trên held-out split. Linear probe kiểm tra thông tin task có thể đọc ra bằng phép biến đổi tuyến tính đơn giản hay không.

### 23.2. k-NN evaluation

Lưu embeddings của labeled reference samples và dự đoán nhãn test dựa trên nearest neighbors trong embedding space. Cần cố định distance metric, k, normalization và protocol.

### 23.3. Retrieval

Với query embedding, xếp hạng candidates theo cosine similarity hoặc distance. Báo Recall@K, Precision@K, mean reciprocal rank hoặc metric phù hợp. Retrieval đánh giá trực tiếp khả năng tìm sample liên quan.

### 23.4. Transfer learning

Fine-tune encoder trên downstream task với nhiều mức labeled data. So sánh frozen linear probe và full fine-tuning để hiểu mức độ transferable của representation.

### 23.5. Robustness và invariance

Đánh giá embedding trên biến đổi hợp lệ, domain shift, noise và missingness. Một model có invariance quá mạnh có thể bỏ qua thông tin cần thiết; cần đánh giá theo task.

## 24. Thiết kế benchmark temperature và batch size

Mục tiêu benchmark là xác định cặp batch size/temperature tạo representation tốt trong giới hạn memory và compute.

### 24.1. Các biến cần kiểm soát

- Encoder architecture và projection head.
- Augmentation pipeline và random seed.
- Optimizer, learning rate và scheduler.
- Số optimizer steps hoặc total examples seen.
- Data split và data order.
- Embedding dimension và normalization.
- Precision, hardware và distributed configuration.
- Negative construction và false-negative policy.

### 24.2. Thí nghiệm factorial

Thử nhiều batch sizes và temperatures theo ma trận. Ví dụ batch sizes nhỏ/vừa/lớn và temperature thấp/vừa/cao. Không thay đồng thời augmentation hoặc model capacity trong cùng một ablation nếu mục tiêu là cô lập tác động của B và tau.

### 24.3. Metric cần báo

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Training | Contrastive loss | Objective optimization |
| Retrieval | Recall@1, Recall@5, Recall@10 | Khả năng truy hồi positives |
| Representation | Linear probe, k-NN accuracy | Thông tin downstream |
| Geometry | Positive/negative similarity, embedding variance | Separation và collapse |
| Efficiency | Step time, examples/sec, peak memory | Chi phí huấn luyện |
| Stability | Mean/std qua seeds, loss spikes | Độ tái lập |
| Data quality | False-negative rate estimate | Chất lượng negative pool |

### 24.4. Công bằng khi so batch sizes

Có ít nhất hai góc nhìn:
- Cùng số epochs/examples seen: số optimizer steps thay đổi theo B.
- Cùng số optimizer steps: tổng số examples seen thay đổi theo B.

Hai protocol trả lời câu hỏi khác nhau. Có thể báo cả hai nếu compute cho phép; tối thiểu phải nêu rõ budget được giữ cố định là gì.

### 24.5. Chọn cấu hình

Chọn hyperparameters bằng validation. Sau khi chốt batch size, temperature, augmentation và checkpoint selection, chỉ chạy test theo protocol đã định. Không chọn model theo test Recall@K rồi báo cùng test score như kết quả unbiased.

## 25. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Loss gần 0 ngay từ đầu | Positive indices sai hoặc self-match còn trong denominator | Kiểm tra target mapping và diagonal mask |
| Loss rất cao, không giảm | Augmentation mismatch, temperature hoặc target sai | Xem positive/negative similarity distributions |
| Batch lớn nhưng quality giảm | False negatives, optimization budget hoặc LR chưa phù hợp | Audit batch composition và steps/examples seen |
| Gradient accumulation không cải thiện như global batch | Negatives vẫn chỉ ở microbatch | Kiểm tra candidate set thực tế |
| Temperature thấp gây loss spikes | Softmax quá sắc hoặc hard false negatives | Theo dõi logit range và gradient norms |
| Temperature cao học chậm | Phân phối softmax quá mềm | Sweep tau và xem positive probability |
| Embeddings collapse | Mask/positive mapping sai hoặc optimization lỗi | Đo variance và pairwise similarities |
| GPU memory tăng bậc hai | Similarity matrix lớn | Giảm B, dùng chunked similarity hoặc queue |
| Distributed loss không đúng | All-gather ordering/gradient semantics sai | Kiểm tra rank offsets và positive indices |
| Retrieval kém dù loss giảm | Objective/augmentations không khớp downstream | Linear probe, k-NN và sample inspection |
| False negatives nhiều | Candidate pool có nhiều cùng semantic class | Audit near-neighbor pairs và metadata |
| Validation dao động | Seed, sampler hoặc batch composition khác nhau | Chạy nhiều seeds và cố định protocol |

## 26. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Số negatives trong batch

SimCLR-style batch có B=64 original samples và hai views mỗi sample. Mỗi anchor có bao nhiêu negatives?

<details>
<summary>Đáp án bài 1</summary>

Có 2B = 128 views. Bỏ chính anchor và giữ một positive counterpart, số negatives là 128 − 2 = 126, tương đương 2B − 2.

</details>

### Bài 2 — InfoNCE interpretation

Nếu positive similarity tăng trong khi negative similarities giữ nguyên, xác suất softmax của positive thay đổi thế nào và loss thay đổi ra sao?

<details>
<summary>Đáp án bài 2</summary>

Logit positive tăng khi tau dương, nên softmax probability của positive tăng. Negative log probability giảm, do đó InfoNCE loss giảm.

</details>

### Bài 3 — Temperature

Vì sao temperature nhỏ làm softmax distribution sắc hơn?

<details>
<summary>Đáp án bài 3</summary>

Logits là similarity chia cho tau. Khi tau giảm, chênh lệch giữa các logits được phóng đại, khiến candidate có similarity cao nhận phần lớn xác suất hơn.

</details>

### Bài 4 — Batch size

Nếu tăng original batch từ 32 lên 128 trong NT-Xent, số negatives mỗi anchor thay đổi từ bao nhiêu lên bao nhiêu?

<details>
<summary>Đáp án bài 4</summary>

B=32 có 2×32−2=62 negatives. B=128 có 2×128−2=254 negatives.

</details>

### Bài 5 — False negative

Hai ảnh khác nhau cùng chứa một loài chim nhưng được xem là negatives theo instance discrimination. Vì sao điều này có thể gây vấn đề?

<details>
<summary>Đáp án bài 5</summary>

Loss đẩy embeddings của hai ảnh ra xa dù downstream task có thể muốn chúng gần nhau vì cùng class/semantic content. Đây là false negative. Có thể cân nhắc multi-positive objectives hoặc lọc theo metadata nếu có căn cứ.

</details>

### Bài 6 — Gradient accumulation

Bốn microbatches, mỗi microbatch B=16, dùng gradient accumulation có tạo đúng candidate set như một batch B=64 không?

<details>
<summary>Đáp án bài 6</summary>

Không. Mỗi loss microbatch chỉ thấy 2×16−2=30 negatives/anchor. Batch thật B=64 có 126 negatives/anchor. Accumulation cộng gradients nhưng không tự thêm embeddings từ microbatches khác vào denominator.

</details>

### Bài 7 — Memory complexity

Similarity matrix của 2B views có shape nào và số phần tử tăng theo bậc nào khi B tăng gấp đôi?

<details>
<summary>Đáp án bài 7</summary>

Shape là (2B,2B), có 4B² phần tử. Khi B tăng gấp đôi, số phần tử tăng gấp bốn.

</details>

### Bài 8 — Projection head

Vì sao nên đánh giá riêng encoder representation h và projection output z?

<details>
<summary>Đáp án bài 8</summary>

Contrastive loss được tối ưu trên z, còn downstream tasks có thể sử dụng h. Projection head tạo không gian chuyên biệt cho objective; hai representations không nhất thiết có cùng utility. Linear probe/retrieval giúp xác định representation nào phù hợp.

</details>

### Bài 9 — Collapse diagnosis

Nêu hai dấu hiệu có thể cho thấy embeddings bị collapse.

<details>
<summary>Đáp án bài 9</summary>

Embedding variance theo dimension gần 0 và pairwise cosine similarities giữa nhiều samples đều gần 1 là hai dấu hiệu. Retrieval/k-NN kém cũng hỗ trợ chẩn đoán.

</details>

### Bài 10 — Thiết kế benchmark

Thiết kế protocol so sánh hai batch sizes và ba temperatures. Nêu yếu tố cần giữ cố định và metric cần báo.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Giữ encoder/projector, augmentation, optimizer, embedding dimension, normalization, data split, precision và hardware cố định. Chạy ma trận 2×3, chọn protocol budget rõ ràng (cùng examples seen hoặc cùng optimizer steps), dùng validation chọn cấu hình. Báo contrastive loss, Recall@K, linear probe/k-NN, positive/negative similarities, embedding variance, step time, peak memory và nhiều seeds nếu có ngân sách. Audit false negatives trong batch composition.

</details>

## 27. Checklist trước khi huấn luyện contrastive model

- [ ] Đã định nghĩa anchor, positive pair và negative candidate set.
- [ ] Đã xác định batch size là original samples, views hay per-device samples.
- [ ] Đã kiểm tra hai views thực sự cùng semantic identity.
- [ ] Đã xác định augmentation giữ lại thông tin task-relevant.
- [ ] Đã thống nhất cosine/dot-product similarity và L2 normalization.
- [ ] Đã định nghĩa positive indices và mask self-similarity.
- [ ] Đã chọn temperature và ghi rõ cách tune.
- [ ] Đã tính số negatives mỗi anchor.
- [ ] Đã đánh giá nguy cơ false negatives.
- [ ] Đã xác định global batch, local batch, queue size và number of devices.
- [ ] Đã phân biệt gradient accumulation với global negative pool.
- [ ] Đã kiểm tra distributed all-gather ordering và gradient behavior.
- [ ] Đã theo dõi logits, gradients, embedding variance và collapse.
- [ ] Đã đánh giá retrieval, linear probe hoặc k-NN trên validation/test độc lập.
- [ ] Đã kiểm soát optimizer steps/examples seen khi so batch sizes.
- [ ] Đã lưu augmentation, temperature, batch and negative construction configs.

## 28. Ghi nhớ cốt lõi

Contrastive learning tạo positive pairs từ các views có chung identity hoặc semantic relation, rồi phân biệt chúng với negative candidates. InfoNCE/NT-Xent đưa similarity scores qua softmax có temperature; loss nhỏ khi positive chiếm xác suất cao trong candidate set. L2 normalization giúp similarity phản ánh góc giữa embeddings thay vì chỉ scale vector.

Temperature điều khiển độ sắc của phân phối và gradient. Batch size điều khiển số in-batch negatives: với B original samples và hai views, mỗi anchor có 2B−2 negatives. Batch lớn có thể tăng diversity nhưng cũng tăng memory theo similarity matrix O(B²), communication và false-negative risk. Gradient accumulation không tự tạo candidate set lớn như một batch thật; cần cross-device gather, queue hoặc memory bank nếu muốn mở rộng negative pool.

Với **AI_DEEP_LEARNING**, hãy đánh giá contrastive model bằng downstream representation quality, retrieval và robustness bên cạnh training loss. Temperature, batch size, augmentation và negative construction phải được tune cùng protocol có kiểm soát; ghi rõ local/global batch, số views, số negatives và compute budget để kết quả có thể tái lập.
