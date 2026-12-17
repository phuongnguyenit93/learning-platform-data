# Phân tích embedding, nearest neighbor và không gian biểu diễn

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích embedding và vai trò của không gian biểu diễn trong mạng nơ-ron.
2. Phân tích hình học embedding: norm, cosine similarity, Euclidean distance, intra-class và inter-class distances.
3. Dùng nearest-neighbor search để kiểm tra các ví dụ gần nhau và đánh giá chất lượng representation.
4. Phân biệt nearest-neighbor inspection, kNN classification và nearest-neighbor retrieval.
5. Đánh giá embedding bằng Recall@K, mAP, kNN accuracy, silhouette score và các thống kê khoảng cách.
6. Dùng PCA, t-SNE hoặc UMAP để trực quan hóa embedding và hiểu giới hạn của từng phép chiếu.
7. Trích xuất embeddings, tìm láng giềng gần và tính retrieval metrics bằng PyTorch.
8. Phát hiện embedding collapse, anisotropy, hubness, shortcut learning, duplicate leakage và các failure modes.
9. Viết báo cáo phân tích representation có thể tái lập, kèm model checkpoint, split, preprocessing và metric configuration.

Bài thuộc chương **Giải thích mô hình** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Một mạng nơ-ron thường biến input có cấu trúc phức tạp thành vector hoặc tensor đặc trưng. Phân tích embedding giúp quan sát những quan hệ mà encoder đã học: mẫu nào gần nhau, nhóm nào tách biệt, trường hợp nào bị đặt sai vị trí và representation thay đổi ra sao giữa các tầng hoặc checkpoint.

> **Ý chính:** Embedding là biểu diễn do encoder tạo ra; nearest neighbors cho biết những mẫu gần một query theo metric đã chọn. Đây là công cụ hữu ích để dò lỗi và hiểu cấu trúc cục bộ, nhưng kết quả phụ thuộc vào dữ liệu tham chiếu, preprocessing, normalization và distance metric. Một biểu đồ embedding đẹp hoặc một láng giềng gần không tự chứng minh mô hình hiểu đúng ngữ nghĩa hay quan hệ nhân quả.

## 1. Embedding và không gian biểu diễn

Cho encoder:

\[
f_\theta:\mathcal X\rightarrow\mathbb R^d.
\]

Với input \(x\), embedding là:

\[
z=f_\theta(x)=[z_1,z_2,\ldots,z_d].
\]

Mỗi mẫu trở thành một điểm trong không gian \(d\) chiều. Các chiều thường không có ý nghĩa riêng biệt dễ diễn giải; ý nghĩa nằm trong cấu trúc tương đối giữa các vector và trong tác vụ mà representation được học để phục vụ.

Ví dụ:

- CNN/ViT ánh xạ ảnh thành vector mô tả đặc trưng hình ảnh.
- Speech encoder ánh xạ đoạn audio thành vector chứa thông tin âm học hoặc ngôn ngữ.
- Language model tạo token embeddings hoặc sentence embeddings.
- Temporal encoder ánh xạ cửa sổ chuỗi thời gian thành vector trạng thái.
- Graph neural network tạo node embeddings hoặc graph-level embeddings.

### 1.1. Embedding theo tầng

Các tầng khác nhau có thể giữ thông tin khác nhau:

- Tầng đầu thường phản ánh đặc trưng cục bộ hoặc mức thấp.
- Tầng giữa kết hợp các pattern phức tạp hơn.
- Tầng cuối thường được điều chỉnh theo objective và label space của tác vụ huấn luyện.

Không nên mặc định tầng cuối luôn là embedding tốt nhất cho mọi mục tiêu. Ví dụ, representation cuối của classifier có thể phân biệt tốt các lớp train nhưng kém cho retrieval trên những lớp mới. Cần so sánh layer-wise bằng cùng protocol downstream.

### 1.2. Embedding không đồng nghĩa với latent variable có ý nghĩa sẵn

Một vector 512 chiều không tự động có 512 thuộc tính ngữ nghĩa có thể đặt tên. Trục embedding có thể xoay hoặc biến đổi mà không thay đổi quan hệ cần thiết cho tác vụ. Vì vậy, nên diễn giải qua neighborhoods, distances, probes, controlled perturbations và các ví dụ thực tế thay vì gán ý nghĩa cho từng chiều khi chưa có bằng chứng.

## 2. Hình học của embedding

Ba đại lượng cơ bản:

**L2 norm**

\[
\|z\|_2=\sqrt{\sum_{j=1}^{d}z_j^2}.
\]

Norm thể hiện độ lớn vector. Nếu mô hình hoặc metric sử dụng vector chưa chuẩn hóa, norm có thể ảnh hưởng trực tiếp đến khoảng cách và similarity.

**Dot product**

\[
z_i^\top z_j=\sum_{k=1}^{d}z_{ik}z_{jk}.
\]

Dot product phụ thuộc cả hướng và norm.

**Cosine similarity**

\[
\boxed{
\operatorname{cos}(z_i,z_j)=
\frac{z_i^\top z_j}{\|z_i\|_2\|z_j\|_2+\epsilon}.
}
\]

Cosine similarity đo độ tương đồng về hướng, thường nằm trong [-1,1]. Với embeddings đã L2-normalize, dot product chính là cosine similarity.

### 2.1. Euclidean distance và cosine similarity

Euclidean distance:

\[
d_2(z_i,z_j)=\sqrt{\sum_k(z_{ik}-z_{jk})^2}.
\]

Squared Euclidean distance:

\[
d_2^2(z_i,z_j)=\|z_i-z_j\|_2^2.
\]

Nếu cả hai vector đã L2-normalize:

\[
\boxed{\|z_i-z_j\|_2^2=2-2\operatorname{cos}(z_i,z_j).}
\]

Do đó, trên unit sphere, xếp hạng theo cosine similarity tương đương xếp hạng theo Euclidean distance. Nếu vector chưa normalize, hai metric có thể cho kết quả khác rõ rệt.

### 2.2. Chọn metric theo objective

| Metric | Khi phù hợp | Điểm cần kiểm tra |
|---|---|---|
| Cosine similarity | Hướng embedding quan trọng; text/image retrieval | L2 normalization và vector gần zero |
| Euclidean distance | Norm có ý nghĩa hoặc objective được huấn luyện theo L2 | Scale và feature dimensions |
| Squared Euclidean | Tính nhanh, dùng trong contrastive/prototype objectives | Không có căn bậc hai; scale khác distance |
| Dot product | Model được train với inner-product retrieval | Norm có thể chi phối ranking |
| Mahalanobis distance | Cần metric học được hoặc feature covariance không đồng nhất | Fit metric chỉ trên train/validation |

Không có metric tối ưu cho mọi representation. Nên chọn theo cách mô hình được train và mục tiêu downstream, sau đó cố định metric trong benchmark.

## 3. Nearest neighbor là gì?

Với query embedding \(z_q\) và gallery embeddings \(\{z_i\}_{i=1}^{M}\), nearest neighbor là mẫu có khoảng cách nhỏ nhất:

\[
i^\star=\arg\min_i d(z_q,z_i).
\]

Top-K nearest neighbors:

\[
\mathcal N_K(z_q)=
\operatorname{arg\,topK}_{i}\operatorname{sim}(z_q,z_i).
\]

Gallery là tập mẫu tham chiếu để tìm kiếm. Query là mẫu cần phân tích hoặc truy hồi. Hai tập có thể trùng nhau khi làm exploratory analysis, nhưng phải loại self-match nếu mục tiêu là tìm mẫu tương tự khác. Trong evaluation retrieval, query và gallery nên được định nghĩa rõ theo split.

### 3.1. Ba cách dùng nearest neighbors

1. **Inspection:** mở các mẫu gần query để xem encoder nhóm dữ liệu như thế nào.
2. **kNN classification:** dự đoán nhãn query từ nhãn của K láng giềng gần nhất.
3. **Retrieval:** xếp hạng gallery theo similarity và đo xem các mẫu liên quan có xuất hiện ở đầu danh sách hay không.

Ba mục tiêu có liên quan nhưng không thay thế nhau. Một embedding có thể hữu ích cho retrieval nhưng decision boundary kNN chưa chắc tối ưu cho classification; inspection chỉ là bằng chứng định tính.

### 3.2. Ví dụ

Với truy vấn ảnh một chiếc xe đạp, top neighbors có thể gồm các ảnh xe đạp cùng góc chụp, ảnh xe máy có hình dáng tương tự, hoặc ảnh cùng nền/cửa hàng. Kết quả này cho biết encoder đang ưu tiên pattern nào theo metric đã chọn. Nếu top neighbors chủ yếu cùng nền ảnh thay vì cùng vật thể, có thể mô hình đã học shortcut từ background.

## 4. Quy trình phân tích embedding

Một protocol có thể tái lập nên đi theo trình tự:

1. Chọn checkpoint và layer cần phân tích.
2. Cố định preprocessing, image/audio/text transforms và pooling.
3. Tạo train/validation/test splits theo sample, group, subject, session hoặc thời gian phù hợp.
4. Trích xuất embeddings trong eval mode, không cập nhật model.
5. Ghi sample IDs, labels và metadata cần thiết cùng vector.
6. Chọn normalization và distance metric trước khi xem kết quả test.
7. Tạo nearest-neighbor examples và quantitative metrics.
8. Kiểm tra theo class, domain, group và các failure cases.
9. Lưu cấu hình, checkpoint hash, seed và gallery definition.

### 4.1. Gallery và query phải phù hợp câu hỏi

- Retrieval trong production: gallery là corpus có thể truy cập lúc inference; query là mẫu mới.
- kNN test accuracy: gallery thường là train/reference embeddings; query là test embeddings.
- Debug train data: có thể tìm neighbors trong cùng split nhưng cần loại self-match và duplicate.
- Generalization sang domain mới: giữ gallery/domain reference theo protocol, query lấy từ held-out domain.

Nếu test labels được dùng để chọn gallery, metric hoặc threshold, kết quả không còn là đánh giá độc lập.

## 5. Định lượng chất lượng không gian biểu diễn

Không có một metric duy nhất mô tả toàn bộ embedding quality. Nên kết hợp các metric phù hợp:

| Metric | Đo lường | Diễn giải |
|---|---|---|
| kNN accuracy | Nhãn dự đoán từ K neighbors | Khả năng phân loại cục bộ |
| Recall@K | Tỷ lệ query có ít nhất một positive trong top K | Khả năng tìm mẫu liên quan |
| Precision@K | Tỷ lệ top K được xem là relevant | Độ chính xác của kết quả đầu |
| mAP | Trung bình average precision theo query | Chất lượng toàn bộ ranking |
| Silhouette score | Mức gần trong cluster so với cluster khác | Mức tách cụm khi có labels |
| Davies–Bouldin index | Tỷ lệ scatter nội cụm so với khoảng cách cụm | Thấp hơn thường là cụm gọn và tách |
| Intra/inter-class distances | Khoảng cách cùng lớp và khác lớp | Cấu trúc hình học theo nhãn |
| Trustworthiness | Mức bảo toàn neighborhoods sau projection | Chất lượng visualization cục bộ |

Metric clustering dựa trên labels chỉ có ý nghĩa khi labels phản ánh cấu trúc mong muốn. Nếu mục tiêu là semantic retrieval, relevance judgments có thể khác class labels cứng.

### 5.1. kNN accuracy

Với query \(q\), lấy K gallery neighbors rồi dự đoán theo majority vote hoặc weighted vote. Weighted vote có thể gán trọng số lớn hơn cho neighbors similarity cao:

\[
\hat y_q=
\arg\max_c\sum_{i\in\mathcal N_K(q)}
w(q,i)\mathbf 1[y_i=c].
\]

Nên báo K, metric, normalization, gallery size và cách xử lý ties. kNN accuracy thay đổi theo K và class imbalance.

### 5.2. Recall@K và Precision@K

Định nghĩa relevant set \(R_q\) cho mỗi query:

\[
\operatorname{Recall@K}(q)=
\frac{|\mathcal N_K(q)\cap R_q|}{|R_q|},
\]

\[
\operatorname{Precision@K}(q)=
\frac{|\mathcal N_K(q)\cap R_q|}{K}.
\]

Recall@K hỏi có tìm được các mẫu liên quan không; Precision@K hỏi trong các kết quả đầu có bao nhiêu mẫu liên quan. Cần định nghĩa relevance trước khi tính.

### 5.3. Mean Average Precision

Average precision (AP) của một query tổng hợp precision tại các vị trí có relevant items. mAP là trung bình AP trên query set. mAP xem xét ranking sâu hơn Recall@K tại một cutoff đơn; cách tính cần ghi rõ khi query có số relevant items khác nhau hoặc có graded relevance.

### 5.4. Intra-class và inter-class distance

Với class \(c\), centroid:

\[
\mu_c=\frac{1}{N_c}\sum_{i:y_i=c}z_i.
\]

Intra-class scatter có thể tính:

\[
S_{\mathrm{intra}}=
\frac{1}{N}\sum_i\|z_i-\mu_{y_i}\|_2^2.
\]

Inter-class separation có thể khảo sát qua khoảng cách giữa các centroid:

\[
S_{\mathrm{inter}}=
\frac{1}{C(C-1)}
\sum_{c\ne c'}\|\mu_c-\mu_{c'}\|_2^2.
\]

Đây là thống kê mô tả; nếu class có nhiều modes hoặc imbalance mạnh, centroid distance có thể che khuất cấu trúc nội lớp. Nên xem thêm distributions và per-class values.

## 6. Trực quan hóa embedding

Embedding dimension thường lớn hơn 2 hoặc 3, vì vậy visualization dùng phép chiếu xuống không gian thấp chiều.

### 6.1. PCA

Principal Component Analysis tìm các hướng tuyến tính giải thích phương sai lớn. PCA:

- Nhanh và có phép biến đổi tuyến tính xác định.
- Hữu ích để xem các hướng biến thiên lớn và outliers.
- Có thể bỏ mất cấu trúc discriminative nằm trong các chiều phương sai nhỏ.

### 6.2. t-SNE

t-SNE ưu tiên bảo toàn local neighborhoods trong phép chiếu:

- Hữu ích để quan sát các nhóm cục bộ.
- Kết quả phụ thuộc perplexity, initialization, learning rate và random seed.
- Khoảng cách giữa các cluster hoặc kích thước cluster trên hình không nhất thiết phản ánh khoảng cách/kích thước thật trong embedding space.
- Không nên dùng khoảng cách trên bản đồ t-SNE làm metric retrieval.

### 6.3. UMAP

UMAP xây dựng cấu trúc lân cận và tối ưu phép chiếu thấp chiều. Kết quả phụ thuộc n_neighbors, min_dist, metric và seed. UMAP thường hữu ích để khám phá cấu trúc nhưng cũng không thay thế quantitative metrics trên embedding gốc.

### 6.4. Quy tắc đọc biểu đồ

- Màu theo class, domain hoặc group nhưng ghi rõ label được dùng để tô màu.
- So sánh các checkpoint bằng cùng preprocessing và projection protocol.
- Không kết luận model tốt hơn chỉ vì các cluster trên hình trông tách biệt hơn.
- Xem lại neighbors trong không gian gốc, không chỉ trong 2D.
- Báo seed và tham số projection; có thể chạy nhiều seeds để xem độ ổn định.

## 7. PyTorch: trích xuất embeddings

Hàm dưới đây giả định DataLoader trả về ít nhất cặp (inputs, labels), và model trả trực tiếp embedding tensor. Nếu model trả logits, hãy cung cấp hàm encode_fn để lấy đúng hidden representation trước classifier. Hàm chạy eval mode và inference mode để tắt dropout/update gradient.

~~~python
import torch
import torch.nn.functional as F


@torch.inference_mode()
def extract_embeddings(
    model,
    loader,
    device,
    normalize=False,
    encode_fn=None,
):
    model.eval()
    all_embeddings = []
    all_labels = []

    for batch in loader:
        inputs, labels = batch[0], batch[1]
        inputs = inputs.to(device, non_blocking=True)

        embeddings = (
            encode_fn(model, inputs)
            if encode_fn is not None
            else model(inputs)
        )
        if not isinstance(embeddings, torch.Tensor):
            raise TypeError("encoder phải trả về một Tensor")
        if embeddings.ndim > 2:
            embeddings = embeddings.flatten(start_dim=1)
        if embeddings.ndim != 2:
            raise ValueError("embeddings phải có shape [B, D]")
        if not torch.isfinite(embeddings).all():
            raise ValueError("embedding có NaN hoặc Inf")
        if normalize:
            embeddings = F.normalize(embeddings, p=2, dim=1)

        all_embeddings.append(embeddings.detach().cpu())
        all_labels.append(torch.as_tensor(labels).detach().cpu())

    if not all_embeddings:
        raise ValueError("DataLoader không có batches")
    return torch.cat(all_embeddings), torch.cat(all_labels)
~~~

Khi model có BatchNorm hoặc Dropout, eval mode giữ running statistics và tắt dropout. Phải dùng đúng transform của checkpoint. Nếu embedding là token-level hoặc spatial feature map, flatten chỉ là một lựa chọn; thường cần pooling phù hợp với tác vụ và ghi rõ cách pooling.

## 8. PyTorch: tìm top-K nearest neighbors

Hàm sau dùng cosine similarity. Nếu query và gallery chứa cùng các mẫu, truyền query_ids và gallery_ids để loại self-match và các bản ghi có cùng ID. Nếu gallery là tập tham chiếu riêng biệt, có thể bỏ hai tham số ID.

Các ID trong ví dụ cần chuyển thành giá trị số tương thích với Tensor; nếu ID gốc là chuỗi, hãy ánh xạ chúng sang integer IDs nhất quán trước khi gọi hàm.

~~~python
import torch
import torch.nn.functional as F


def cosine_topk(
    query_embeddings,
    gallery_embeddings,
    k,
    query_ids=None,
    gallery_ids=None,
):
    if query_embeddings.ndim != 2 or gallery_embeddings.ndim != 2:
        raise ValueError("embeddings phải có shape [N, D]")
    if query_embeddings.size(1) != gallery_embeddings.size(1):
        raise ValueError("query và gallery embedding dimensions không khớp")
    if query_embeddings.device != gallery_embeddings.device:
        raise ValueError("query và gallery embeddings phải cùng device")
    if k < 1 or k > gallery_embeddings.size(0):
        raise ValueError("k phải nằm trong [1, gallery_size]")
    if (
        not torch.isfinite(query_embeddings).all()
        or not torch.isfinite(gallery_embeddings).all()
    ):
        raise ValueError("embeddings có NaN hoặc Inf")

    query = F.normalize(query_embeddings, p=2, dim=1)
    gallery = F.normalize(gallery_embeddings, p=2, dim=1)
    similarities = query @ gallery.T

    if (query_ids is None) != (gallery_ids is None):
        raise ValueError("cần truyền cả query_ids và gallery_ids")
    if query_ids is not None:
        query_ids = torch.as_tensor(
            query_ids, device=similarities.device
        ).reshape(-1)
        gallery_ids = torch.as_tensor(
            gallery_ids, device=similarities.device
        ).reshape(-1)
        if query_ids.numel() != query.size(0):
            raise ValueError("query_ids không khớp query count")
        if gallery_ids.numel() != gallery.size(0):
            raise ValueError("gallery_ids không khớp gallery count")
        same_id = query_ids[:, None] == gallery_ids[None, :]
        similarities = similarities.masked_fill(same_id, float("-inf"))

    valid_counts = torch.isfinite(similarities).sum(dim=1)
    if torch.any(valid_counts < k):
        raise ValueError("không đủ gallery candidates sau khi loại self-match")

    scores, indices = torch.topk(
        similarities, k=k, dim=1, largest=True, sorted=True
    )
    return scores, indices
~~~

Hàm trả về similarity scores và indices trong gallery. Khi gallery lớn, ma trận Q×G có thể tốn bộ nhớ; có thể chia query thành batches hoặc dùng approximate nearest-neighbor index. ANN nhanh hơn trên corpus lớn nhưng cần đo recall của index so với exact search.

## 9. PyTorch: kNN classification

Ví dụ weighted kNN sử dụng softmax của cosine similarities làm trọng số vote. Gallery labels phải là tensor số nguyên và cùng thứ tự với gallery embeddings.

~~~python
import torch


def weighted_knn_predict(
    query_embeddings,
    gallery_embeddings,
    gallery_labels,
    k=5,
    temperature=0.07,
):
    if temperature <= 0:
        raise ValueError("temperature phải lớn hơn 0")
    scores, indices = cosine_topk(
        query_embeddings, gallery_embeddings, k
    )
    gallery_labels = torch.as_tensor(
        gallery_labels, device=indices.device, dtype=torch.long
    )
    if gallery_labels.numel() != gallery_embeddings.size(0):
        raise ValueError("gallery_labels không khớp gallery size")

    neighbor_labels = gallery_labels[indices]
    classes = torch.unique(gallery_labels, sorted=True)
    class_positions = torch.searchsorted(classes, neighbor_labels)
    weights = torch.softmax(scores / temperature, dim=1)

    class_votes = torch.zeros(
        query_embeddings.size(0),
        classes.numel(),
        device=scores.device,
        dtype=scores.dtype,
    )
    class_votes.scatter_add_(1, class_positions, weights)
    predictions = classes[class_votes.argmax(dim=1)]
    return predictions, class_votes
~~~

Đây là baseline kNN, không phải classifier được tối ưu end-to-end. Cần chọn K và temperature trên validation. Với class imbalance, majority/weighted vote có thể thiên về lớp phổ biến; báo per-class recall hoặc dùng weighting được xác định trước. Khi đánh giá test query, gallery nên thuộc train/reference split, không dùng test labels làm gallery trừ khi protocol retrieval cho phép rõ ràng.

## 10. PyTorch: Recall@K cho retrieval

Ví dụ dưới đây coi các mẫu cùng label là relevant. Trong ứng dụng thực tế, relevance có thể cần đánh giá theo metadata, identity, semantic judgments hoặc graded relevance.

~~~python
import torch


def recall_at_k(
    query_embeddings,
    gallery_embeddings,
    query_labels,
    gallery_labels,
    k=10,
    query_ids=None,
    gallery_ids=None,
):
    _, indices = cosine_topk(
        query_embeddings,
        gallery_embeddings,
        k,
        query_ids=query_ids,
        gallery_ids=gallery_ids,
    )
    query_labels = torch.as_tensor(
        query_labels, device=indices.device
    )
    gallery_labels = torch.as_tensor(
        gallery_labels, device=indices.device
    )
    if query_labels.numel() != query_embeddings.size(0):
        raise ValueError("query_labels không khớp query count")
    if gallery_labels.numel() != gallery_embeddings.size(0):
        raise ValueError("gallery_labels không khớp gallery size")

    retrieved_labels = gallery_labels[indices]
    hits = retrieved_labels == query_labels[:, None]
    per_query_recall = hits.any(dim=1).to(torch.float32)
    return float(per_query_recall.mean().cpu())
~~~

Hàm trên tính Recall@K theo định nghĩa có ít nhất một relevant item xuất hiện trong top K; đây là hit-rate form thường dùng trong single-label retrieval. Nếu mỗi query có nhiều positive items, dùng định nghĩa recall đầy đủ là số positive được tìm thấy chia tổng positive trong gallery. Nên báo rõ biến thể.

## 11. Kiểm tra lớp, cụm và khoảng cách

Sau khi trích xuất embeddings, có thể kiểm tra:

- Phân phối norm theo class/domain.
- Cosine similarity giữa cặp cùng lớp và khác lớp.
- Intra-class scatter và inter-class centroid distances.
- kNN label purity theo từng query.
- Silhouette score hoặc Davies–Bouldin index.
- Recall@K/mAP trên held-out queries.

Nếu cùng lớp có nhiều subgroups, hãy xem phân phối khoảng cách theo subgroup. Một lớp có thể có centroid tốt nhưng vẫn chứa nhiều cụm rời rạc. Ngược lại, clusters tách biệt trên một dataset nhỏ có thể chỉ phản ánh sampling bias.

### 11.1. Silhouette score

Với mỗi điểm, silhouette so sánh khoảng cách trung bình tới các điểm cùng cluster với khoảng cách trung bình tới cluster gần nhất khác:

\[
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))},
\]

trong đó \(a(i)\) là intra-cluster distance trung bình và \(b(i)\) là nearest-cluster distance trung bình. Score gần 1 cho thấy điểm nằm gần cluster của nó và xa cluster khác; gần 0 là ở vùng ranh giới; âm có thể chỉ ra gán cluster chưa phù hợp.

Silhouette phụ thuộc metric, sample size và clustering labels. Không dùng nó như thước đo duy nhất cho representation semantic.

## 12. PCA, t-SNE và UMAP bằng Python

Ví dụ PCA và t-SNE dùng cùng embedding matrix. Mỗi phương pháp tạo projection 2D để quan sát, không thay đổi embedding gốc dùng cho retrieval metrics.

~~~python
import numpy as np
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE


def project_embeddings(embeddings, random_state=42):
    x = np.asarray(embeddings, dtype=np.float32)
    if x.ndim != 2 or x.shape[0] < 4:
        raise ValueError("cần ít nhất 4 embeddings dạng [N, D]")
    if x.shape[1] < 2:
        raise ValueError("cần embedding dimension ít nhất bằng 2 cho PCA 2D")
    if not np.isfinite(x).all():
        raise ValueError("embeddings có NaN hoặc Inf")

    pca_2d = PCA(n_components=2).fit_transform(x)
    perplexity = min(30.0, max(2.0, (len(x) - 1) / 3.0))
    tsne_2d = TSNE(
        n_components=2,
        perplexity=perplexity,
        init="pca",
        learning_rate="auto",
        random_state=random_state,
    ).fit_transform(x)
    return pca_2d, tsne_2d
~~~

Nếu cần UMAP, có thể dùng UMAP implementation với n_neighbors, min_dist, metric và random_state được ghi rõ. Không so trực tiếp khoảng cách 2D giữa PCA/t-SNE/UMAP như thể cùng một metric space. Khi cần định lượng local structure, có thể tính trustworthiness trên original embeddings và projection. Những visualization này không thay thế quantitative metrics trên embedding gốc.

## 13. Chẩn đoán các hiện tượng trong embedding space

### 13.1. Class overlap

Các lớp có nhiều neighbors khác class có thể bị overlap. Kiểm tra confusion matrix kNN, nearest examples và khoảng cách giữa class centroids. Nguyên nhân có thể là labels mơ hồ, thiếu dữ liệu, domain shift hoặc objective chưa khuyến khích phân tách.

### 13.2. Embedding collapse

Nếu embeddings gần như giống nhau, variance theo dimensions thấp và pairwise cosine similarities tập trung sát 1. Model có thể đã collapse hoặc encoder/head được trích xuất sai. Kiểm tra norm, covariance eigenvalues, unique values và checkpoint.

### 13.3. Anisotropy

Embedding distribution có thể tập trung mạnh theo một vài hướng; cosine similarities giữa nhiều cặp không liên quan đều cao. Kiểm tra mean vector, covariance spectrum và histogram pairwise similarities. Centering/whitening có thể thay đổi retrieval, nhưng phải fit transform trên train/reference data và đánh giá trên validation/test độc lập.

### 13.4. Hubness

Một số vectors xuất hiện trong top-K neighbors của rất nhiều queries. Chúng trở thành hubs, có thể do high-dimensional geometry, anisotropy hoặc data density. Đếm tần suất mỗi gallery item được truy hồi và kiểm tra hubs theo class/domain. Không xóa hubs tùy tiện nếu chưa hiểu nguồn gốc.

### 13.5. Shortcut và nuisance features

Nearest neighbors có thể nhóm theo background, watermark, camera, compression, speaker channel hoặc recording site thay vì nội dung mong muốn. Kiểm tra có kiểm soát bằng:

- Giữ nội dung tương tự nhưng thay background/domain.
- Giữ background nhưng thay nội dung.
- Mask/crop vùng nghi ngờ.
- So sánh embeddings trước/sau perturbation hợp lệ.

Nếu neighborhoods thay đổi mạnh khi nuisance feature đổi, representation có thể phụ thuộc shortcut.

### 13.6. Outliers và mislabeled samples

Một query có neighbors xa hoặc neighbors cùng nhãn rất ít có thể là outlier, sample lỗi hoặc mislabeled. Đây là tín hiệu để review, không phải bằng chứng tự động rằng nhãn sai. Cần xem raw input, metadata và quy tắc gán nhãn.

## 14. Nearest-neighbor analysis như công cụ giải thích

Để phân tích một dự đoán cụ thể:

1. Lấy embedding của query từ đúng layer/checkpoint.
2. Tìm top-K neighbors trong gallery hợp lệ.
3. Hiển thị input gốc, label, metadata và similarity.
4. So sánh neighbors đúng/sai, cùng class/khác class và theo domain.
5. Thử perturbation có kiểm soát hoặc thay layer để xem neighborhood thay đổi.
6. Ghi lại trường hợp policy/model dự đoán sai nhưng neighbors có vẻ hợp lý, và ngược lại.

Nearest neighbors cung cấp ví dụ tương tự trong representation space. Chúng không chỉ ra trực tiếp feature nào gây ra dự đoán, không chứng minh causal mechanism và không thay thế saliency, attribution, counterfactual hoặc intervention tests.

### 14.1. Local explanations cần context

Một neighbor có similarity 0,92 chỉ có ý nghĩa trong bối cảnh metric, normalization, checkpoint và gallery. Không thể so trực tiếp 0,92 giữa hai model nếu embedding scale/temperature khác nhau. So sánh ranking, retrieval metrics và cùng query/gallery protocol đáng tin cậy hơn.

## 15. Approximate nearest-neighbor search

Exact search tính similarity giữa mọi query và gallery vectors, có chi phí xấp xỉ \(O(QGD)\) với Q queries, G gallery items và D dimensions. Khi gallery lớn, có thể dùng ANN index:

- HNSW: graph-based approximate search.
- IVF: chia vector thành clusters và tìm trong một số partitions.
- Product quantization: nén vectors để giảm memory và tăng tốc.

ANN có trade-off giữa latency, memory và retrieval recall. Luôn đo ANN Recall@K so với exact search trên một tập query đại diện; một index nhanh nhưng bỏ lỡ nhiều neighbors có thể làm thay đổi kết luận phân tích.

## 16. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Không ghi metric/normalization | Nearest neighbors không tái lập | Cố định cosine/L2/dot product và normalization |
| Query tự là neighbor đầu tiên | Inspection bị vô nghĩa | Loại self-match bằng sample IDs |
| Gallery chứa test leakage | Retrieval score quá lạc quan | Tách gallery/query theo protocol |
| Trích xuất ở train mode | Dropout/BatchNorm làm embedding dao động | Dùng eval và inference mode |
| Dùng logits thay embedding | Phân tích nhầm representation | Chọn đúng layer/encode function |
| So sánh 2D plots như metric gốc | Kết luận sai về distances | Định lượng trên embedding gốc |
| Diễn giải t-SNE cluster spacing quá mức | Phóng đại cấu trúc toàn cục | Chỉ dùng để khám phá local neighborhoods |
| Chọn K/temperature trên test | Metric bị overfit | Tune trên validation |
| Bỏ qua class imbalance | kNN bị lớp phổ biến chi phối | Báo macro/per-class metrics |
| Không kiểm tra duplicate/near-duplicate | Neighbor retrieval giả tạo | Deduplicate hoặc group split |
| Coi neighbors là causal explanation | Kết luận vượt quá bằng chứng | Dùng perturbation/intervention bổ sung |
| Chỉ xem ví dụ thành công | Selection bias | Lưu và review cả query failures |

## 17. Thiết kế báo cáo phân tích embedding

Một báo cáo có thể gồm:

| Thành phần | Nội dung cần ghi |
|---|---|
| Model | Architecture, checkpoint/hash, layer |
| Data | Dataset version, split, gallery/query sizes |
| Preprocessing | Resize/tokenization/audio transforms, pooling |
| Embedding | Dimension, dtype, normalization, norm statistics |
| Similarity | Cosine, Euclidean, dot product hoặc learned metric |
| Retrieval | K, Recall@K, Precision@K, mAP, kNN accuracy |
| Visualization | PCA/t-SNE/UMAP, seed và hyperparameters |
| Diagnostics | Intra/inter distances, hubness, outliers, subgroup results |
| Examples | Query IDs, neighbors, labels, scores và failure notes |
| Limitations | Leakage checks, sampling bias, relevance definition |

Khi so sánh checkpoints, dùng cùng held-out queries/gallery, preprocessing, metric và retrieval protocol. Nếu một thành phần thay đổi, ghi rõ để người đọc biết thay đổi nào có thể giải thích chênh lệch.

## 18. Bài tập tự kiểm tra

### Bài 1 — Cosine và Euclidean

Hai embeddings đã L2-normalize có cosine similarity 0,8.

1. Tính squared Euclidean distance.
2. Vì sao xếp hạng cosine tương đương xếp hạng Euclidean trên unit sphere?
3. Điều gì thay đổi nếu vectors không được normalize?

### Bài 2 — Nearest neighbors

Một query có top-5 neighbors với labels A, A, B, A, C.

1. Dự đoán theo majority vote là lớp nào?
2. Nếu similarity của neighbor B cao nhất, weighted vote có thể cho kết quả khác không?
3. Cần lưu thông tin nào để tái lập kết quả?

### Bài 3 — Recall@K

Một query có 4 relevant gallery items. Top-10 retrieved có 3 relevant items.

1. Tính Recall@10.
2. Tính Precision@10.
3. Nếu top-10 chỉ có 1 relevant item nhưng nó đứng hạng 1, Recall@10 và Precision@10 là bao nhiêu?

### Bài 4 — Embedding diagnostics

Một model có pairwise cosine similarities giữa các mẫu khác class đều rất cao, khoảng 0,9.

1. Nêu hai nguyên nhân có thể.
2. Kiểm tra anisotropy và collapse như thế nào?
3. Vì sao chỉ xem t-SNE plot chưa đủ?

### Bài 5 — Layer-wise analysis

Bạn trích xuất embeddings từ tầng giữa và tầng cuối. Tầng cuối có kNN accuracy cao hơn trên train classes nhưng Recall@K thấp hơn trên novel classes.

1. Kết quả gợi ý điều gì về representation?
2. Nên so sánh thêm metric hoặc split nào?
3. Có thể kết luận tầng giữa luôn tốt hơn không?

### Bài 6 — Hubness

Một gallery item xuất hiện trong top-10 neighbors của 70% queries.

1. Hiện tượng này được gọi là gì?
2. Những yếu tố nào có thể gây ra?
3. Nên kiểm tra item đó và embedding distribution ra sao?

### Bài 7 — Visualization

PCA cho thấy hai lớp overlap, trong khi t-SNE tạo hai cụm tách biệt.

1. Vì sao hai visualization có thể khác nhau?
2. Có thể dùng khoảng cách giữa hai cụm t-SNE làm kết luận định lượng không?
3. Những metric gốc nào nên kiểm tra?

### Bài 8 — Thiết kế phân tích

Bạn cần kiểm tra sentence embeddings cho retrieval tài liệu:

1. Định nghĩa query, gallery và relevance judgments.
2. Chọn cosine hay Euclidean và giải thích normalization.
3. Chọn Recall@K, mAP và kNN diagnostics.
4. Kiểm soát duplicate documents và train/test leakage.
5. Lưu các nearest-neighbor failure cases thế nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Squared Euclidean \(=2-2(0,8)=0,4\). Với vectors unit norm, \(d^2=2-2\cos\), nên hai metric có ranking giống nhau. Không normalize thì norm ảnh hưởng Euclidean và dot product, ranking có thể khác.

**Bài 2.** Majority vote chọn A. Weighted vote có thể chọn B nếu similarity của B đủ cao và weighting đủ mạnh. Cần model checkpoint, layer, query/gallery IDs, preprocessing, normalization, metric, K và scores.

**Bài 3.** Recall@10 \(=3/4=0,75\). Precision@10 \(=3/10=0,3\). Nếu chỉ có 1 relevant trong top-10 và tổng relevant vẫn là 4, Recall@10 \(=1/4=0,25\), Precision@10 \(=1/10=0,1\).

**Bài 4.** Có thể do anisotropy/mean direction lớn hoặc embedding collapse; cũng có thể metric/normalization sai. Kiểm tra norms, per-dimension variance, covariance eigenvalues và pairwise similarity histograms. t-SNE làm biến dạng cấu trúc toàn cục nên không thay thế metrics.

**Bài 5.** Tầng cuối có thể chuyên biệt hóa cho base classes, còn tầng giữa giữ thông tin tổng quát hữu ích cho novel classes. So sánh held-out class/domain splits, mAP, Recall@K và nhiều seeds. Không thể kết luận tầng giữa luôn tốt hơn; kết quả phụ thuộc tác vụ.

**Bài 6.** Đây là hubness. Nguyên nhân có thể là high-dimensional geometry, anisotropy, density hoặc một mẫu quá phổ biến. Kiểm tra metadata, norm, pairwise similarities, class/domain và tần suất truy hồi theo query groups.

**Bài 7.** PCA giữ biến thiên tuyến tính toàn cục; t-SNE ưu tiên local neighborhoods và phụ thuộc hyperparameters/seed. Không dùng cluster spacing t-SNE làm metric. Kiểm tra kNN accuracy, silhouette trên embedding gốc, Recall@K, intra/inter distances và trustworthiness.

**Bài 8.** Query là tài liệu cần tìm; gallery là corpus được phép truy cập; relevance có thể dựa trên query-document judgments. Cosine thường phù hợp với sentence embeddings L2-normalized. Báo Recall@K và mAP, kNN diagnostics và per-query examples. Deduplicate theo document/version/group trước split; lưu query IDs, ranked neighbors, scores, relevance và failure category.

</details>

## 19. Checklist trước khi kết luận về embedding space

- [ ] Checkpoint, layer và embedding extraction method được ghi rõ.
- [ ] Model ở eval/inference mode khi trích xuất embeddings.
- [ ] Preprocessing và pooling phù hợp với checkpoint.
- [ ] Gallery/query splits và sample IDs được xác định rõ.
- [ ] Self-match và duplicate/near-duplicate leakage được xử lý.
- [ ] Normalization và distance/similarity metric được công bố.
- [ ] Có quantitative metrics phù hợp: kNN, Recall@K, mAP hoặc clustering scores.
- [ ] Có per-class/domain/group diagnostics.
- [ ] PCA/t-SNE/UMAP chỉ dùng visualization; kết luận metric dựa trên embedding gốc.
- [ ] Đã kiểm tra collapse, anisotropy, hubness, outliers và shortcut features.
- [ ] Nearest-neighbor examples gồm cả thành công lẫn failure cases.
- [ ] Không diễn giải nearest neighbors như bằng chứng nhân quả.
- [ ] Hyperparameters được chọn trên validation, không trên test.
- [ ] Có manifest đủ để tái lập query, gallery và ranking.

**Kết luận:** Embedding là biểu diễn mà encoder tạo ra để đặt dữ liệu vào một không gian có cấu trúc. Nearest-neighbor analysis giúp quan sát neighborhoods, xây dựng kNN baseline và đánh giá retrieval. Để hiểu representation đáng tin cậy, cần kết hợp quantitative metrics trên embedding gốc, visualization có kiểm soát, kiểm tra theo subgroup và review failure cases. Mọi kết luận phải gắn với checkpoint, preprocessing, metric, gallery và split cụ thể; láng giềng gần là bằng chứng cục bộ hữu ích, không phải lời giải thích nhân quả đầy đủ.
