# Đánh giá embedding bằng truy hồi, phân cụm và độ bền theo biến đổi

> **Chương:** Học tự giám sát  
> **Mô-đun:** AI_DEEP_LEARNING

Một mô hình học biểu diễn thường tạo ra embedding: vector số tóm tắt thông tin của ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị. Sau pretraining, ta cần biết embedding có hữu ích hay không. Loss trong lúc học chỉ cho biết mô hình tối ưu objective đã chọn; nó không tự chứng minh rằng các mẫu liên quan nằm gần nhau, truy hồi đúng kết quả, tạo cụm có ý nghĩa hoặc giữ được hành vi khi đầu vào thay đổi.

Bài học này tập trung vào ba góc đánh giá bổ sung cho nhau:

- **Truy hồi (retrieval):** từ một query, tìm các mẫu liên quan trong gallery.
- **Phân cụm (clustering):** nhóm embedding mà không dùng nhãn trong quá trình tạo cụm.
- **Độ bền theo biến đổi (robustness):** kiểm tra embedding và kết quả downstream thay đổi ra sao khi đầu vào chịu các biến đổi hợp lệ.

Một embedding có thể đạt Recall@K tốt nhưng tạo cụm chưa rõ ràng; hoặc có silhouette cao nhưng truy hồi không đúng mục tiêu nghiệp vụ. Vì vậy cần định nghĩa relevance, đơn vị dữ liệu độc lập, phép biến đổi được phép và protocol đánh giá trước khi nhìn vào metric.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chuẩn hóa và kiểm tra embedding trước khi đánh giá.
2. Thiết kế query/gallery split và định nghĩa relevance cho retrieval.
3. Tính Recall@K, Precision@K, MRR và mean Average Precision.
4. Phân biệt internal clustering metrics với external metrics có dùng nhãn để đánh giá.
5. Dùng silhouette, Davies–Bouldin, Calinski–Harabasz, ARI và NMI đúng ngữ cảnh.
6. Đo độ ổn định embedding và thứ hạng lân cận dưới các biến đổi đầu vào.
7. Phân biệt robustness có ích với invariance làm mất thông tin cần thiết.
8. Phát hiện leakage từ duplicate, cùng nguồn dữ liệu, augmentation và pretraining.
9. So sánh các embedding bằng nhiều seed, nhiều nhóm dữ liệu và nhiều mức biến đổi.
10. Báo cáo chất lượng, độ bền, độ bất định và chi phí một cách có thể tái lập.

## 1. Embedding và không gian đo lường

### 1.1. Từ encoder tới vector biểu diễn

Encoder ánh xạ mẫu đầu vào $x$ thành embedding:

$$
z=f_\theta(x)\in\mathbb R^d,
$$

trong đó $d$ là số chiều. Embedding có thể được lấy từ:
- Output của backbone trước projection head.
- Projection head dùng trong contrastive pretraining.
- Một lớp pooling trên token/frame/node embeddings.
- Vector graph-level sau khi tổng hợp node representations.

Cần ghi rõ vector nào được đánh giá. Trong nhiều pipeline contrastive, projection head phục vụ pretraining còn backbone representation được dùng downstream. Không nên âm thầm đổi vị trí trích xuất embedding giữa các model.

### 1.2. Chuẩn hóa L2 và cosine similarity

Cosine similarity giữa hai vector:

$$
\operatorname{cos}(z_i,z_j)
=
\frac{z_i^\top z_j}
{\|z_i\|_2\|z_j\|_2}.
$$

Nếu chuẩn hóa L2:

$$
\bar z_i=\frac{z_i}{\max(\|z_i\|_2,\epsilon)},
$$

thì cosine similarity bằng tích vô hướng $\bar z_i^\top\bar z_j$. Giá trị lớn hơn biểu thị hai vector cùng hướng hơn.

Chuẩn hóa L2 thường hữu ích khi magnitude không phải tín hiệu mong muốn. Tuy nhiên, nếu độ lớn embedding có ý nghĩa (ví dụ confidence hoặc intensity đã được thiết kế), cần đánh giá riêng thay vì tự động bỏ magnitude.

### 1.3. Chọn metric khoảng cách

| Metric | Cách hiểu | Lưu ý |
| --- | --- | --- |
| Cosine similarity | Góc giữa hai vector | Phổ biến với embedding đã chuẩn hóa |
| Euclidean distance (L2) | Độ dài đoạn thẳng giữa vector | Với vector L2-normalized, thứ tự theo L2 tương đương cosine |
| Dot product | Tích vô hướng | Phụ thuộc cả góc lẫn norm |
| Manhattan (L1) | Tổng trị tuyệt đối sai khác | Có thể phù hợp với một số biểu diễn thưa |

Với vector đã L2-normalize:

$$
\|\bar z_i-\bar z_j\|_2^2
=
2-2\bar z_i^\top\bar z_j.
$$

Do đó cosine similarity lớn nhất và Euclidean distance nhỏ nhất tạo cùng thứ tự lân cận trong trường hợp này. Nếu vector chưa chuẩn hóa, điều đó không còn đúng.

### 1.4. Kiểm tra embedding trước khi tính metric

Trước đánh giá, hãy kiểm tra:
- Shape có đúng [số mẫu, số chiều] không.
- Có NaN hoặc Inf không.
- Norm có bằng 0 hoặc quá nhỏ không.
- Embedding có bị lặp nguyên vẹn ngoài dự kiến không.
- Model có dùng đúng checkpoint và đúng preprocessing không.
- Thứ tự embedding có còn khớp sample ID, label và group ID không.

Ví dụ:

```python
import numpy as np


def validate_embeddings(embeddings):
    z = np.asarray(embeddings)

    if z.ndim != 2:
        raise ValueError("Embedding phải là ma trận 2 chiều")
    if not np.isfinite(z).all():
        raise ValueError("Embedding chứa NaN hoặc Inf")

    norms = np.linalg.norm(z, axis=1)
    if np.any(norms < 1e-12):
        raise ValueError("Có embedding có norm gần bằng 0")

    return {
        "n_samples": int(z.shape[0]),
        "dimension": int(z.shape[1]),
        "norm_min": float(norms.min()),
        "norm_mean": float(norms.mean()),
        "norm_max": float(norms.max()),
    }
```

Không loại mẫu lỗi một cách âm thầm. Ghi số lượng và nguyên nhân; nếu cần bỏ mẫu, áp dụng cùng quy tắc cho mọi model được so sánh.

## 2. Thiết kế protocol đánh giá

### 2.1. Tách nguồn dữ liệu trước khi tạo embedding

Nếu nhiều mẫu là các biến thể của cùng một nguồn, random split theo từng vector có thể làm metric lạc quan:
- Nhiều crop của cùng ảnh xuất hiện trong query và gallery.
- Các segment từ cùng recording xuất hiện ở hai phía.
- Các câu gần trùng hoặc paraphrase được sinh từ cùng tài liệu nằm ở nhiều tập.
- Các cửa sổ chuỗi thời gian chồng lấn.
- Các graph/subgraph được trích từ cùng thực thể nằm ở cả train và test.

Hãy split theo source ID, recording, speaker/session, document, entity, graph gốc hoặc thời gian tùy mục tiêu deployment; sau đó mới tạo augmentation và trích embedding.

### 2.2. Query và gallery

Trong retrieval:
- **Query set:** các mẫu cần tìm kết quả liên quan.
- **Gallery set:** tập ứng viên được tìm kiếm.
- **Relevance rule:** quy tắc xác định một gallery item có liên quan với query.

Ví dụ:
- Tìm ảnh cùng lớp đối tượng: relevance có thể là cùng class.
- Tìm người nói: relevance có thể là cùng speaker identity, nhưng query và gallery phải đến từ recording khác nhau.
- Tìm văn bản trùng chủ đề: relevance có thể dựa vào nhãn nhiều mức hoặc đánh giá của con người.
- Tìm sự kiện âm thanh: relevance có thể yêu cầu cùng event type và khoảng thời gian phù hợp.

Không phải lúc nào query và gallery cũng phải disjoint theo semantic identity. Với speaker retrieval, cùng speaker cần xuất hiện ở cả hai phía để có positive match, nhưng recording gốc phải tách biệt. Nếu mục tiêu là unseen identity, cần thiết kế protocol khác và mô tả rõ.

### 2.3. Transductive và inductive evaluation

- **Transductive:** có thể biết trước gallery/query features hoặc cấu trúc dữ liệu không nhãn theo protocol, nhưng không dùng query labels để fit encoder hay chọn hyperparameter.
- **Inductive:** encoder được fit trên nguồn train; query/gallery test đến từ các nguồn held-out phù hợp với mục tiêu.
- **Temporal:** chỉ dùng dữ liệu và quan hệ có availability time không muộn hơn thời điểm dự báo/truy hồi.

Một báo cáo phải ghi rõ protocol. Không thể so kết quả transductive với inductive rồi kết luận model nào tốt hơn nếu điều kiện thông tin khác nhau.

### 2.4. Nhãn dùng để đánh giá, không dùng để tạo kết quả unsupervised

Trong đánh giá self-supervised:
- Có thể dùng nhãn test để tính relevance, ARI hoặc NMI sau khi embedding/clusters đã được tạo.
- Không dùng nhãn test để tạo augmentation, chọn nearest neighbors, fit encoder hoặc chọn hyperparameter.
- Không tinh chỉnh số cụm trên test labels rồi báo đó là unsupervised result.
- Nếu dùng validation labels để chọn hyperparameter downstream, phải ghi rõ đó là model selection có giám sát ở bước đánh giá.

Tách riêng **pretraining data**, **downstream train/validation/test**, **query/gallery** và **label usage** trong mô tả protocol.

## 3. Đánh giá bằng truy hồi (retrieval)

### 3.1. Nearest-neighbor retrieval

Với query embedding $q$ và gallery embeddings $G=\{g_1,\ldots,g_M\}$, tính similarity:

$$
s_j=\operatorname{cos}(q,g_j).
$$

Sắp xếp gallery theo similarity giảm dần và lấy top-$K$. Relevance được kiểm tra trên danh sách xếp hạng đó.

Kết quả phụ thuộc vào:
- Kích thước gallery.
- Số positive candidates cho mỗi query.
- Quy tắc loại self-match và duplicate.
- Mức độ cân bằng của các class/identity.
- Metric similarity và cách chuẩn hóa embedding.

Khi so sánh hai model, giữ nguyên query IDs, gallery IDs, relevance judgments, K và metric.

### 3.2. Precision@K và Recall@K

Với một query, gọi $R_q$ là tập gallery items liên quan và $T_K(q)$ là top-K kết quả:

$$
\operatorname{Precision@K}(q)
=
\frac{|T_K(q)\cap R_q|}{K},
$$

$$
\operatorname{Recall@K}(q)
=
\frac{|T_K(q)\cap R_q|}{|R_q|}.
$$

Precision@K trả lời “trong K kết quả đầu có bao nhiêu kết quả liên quan?”. Recall@K trả lời “ta tìm được bao nhiêu phần của toàn bộ kết quả liên quan?”.

Nếu một query có ít hơn K candidates, quy ước mẫu số và cách xử lý phải được nêu rõ. Thực tế thường chọn K không lớn hơn gallery size.

### 3.3. Mean Reciprocal Rank (MRR)

Reciprocal rank của query là nghịch đảo thứ hạng của kết quả liên quan đầu tiên:

$$
RR(q)=\frac{1}{\operatorname{rank}_q},
$$

trong đó rank là vị trí của positive đầu tiên. Nếu không có positive trong gallery, RR bằng 0.

MRR là trung bình RR trên các query. Metric này chú trọng việc tìm được ít nhất một positive sớm, phù hợp khi kết quả đầu tiên có giá trị lớn.

### 3.4. Average Precision và mAP

Average Precision (AP) tính trung bình precision tại các vị trí mà một relevant item xuất hiện:

$$
AP(q)
=
\frac{1}{|R_q|}
\sum_{k=1}^{M}
P@k(q)\,\mathbf 1[\text{item ở rank }k\text{ relevant}].
$$

Mean Average Precision (mAP) là trung bình AP trên các query có ít nhất một relevant gallery item. Nếu bỏ qua query không có positive, cần báo thêm tỷ lệ query có thể đánh giá (coverage).

mAP xét cả vị trí của nhiều positive; MRR chỉ xét positive đầu tiên. Hai metric trả lời các câu hỏi khác nhau.

### 3.5. nDCG cho relevance nhiều mức

Nếu relevance có nhiều mức (ví dụ 0 = không liên quan, 1 = liên quan một phần, 2 = rất liên quan), dùng Discounted Cumulative Gain:

$$
DCG@K
=
\sum_{i=1}^{K}
\frac{2^{rel_i}-1}{\log_2(i+1)},
$$

$$
nDCG@K=\frac{DCG@K}{IDCG@K}.
$$

nDCG chuẩn hóa DCG theo thứ hạng lý tưởng, phù hợp khi chất lượng kết quả không chỉ là relevant/irrelevant.

### 3.6. Ví dụ tính retrieval metrics

Giả sử một query có 4 gallery items liên quan và thứ tự top-5 có relevance:

```text
Rank:       1  2  3  4  5
Relevant:   1  0  1  0  1
```

Khi đó:
- Precision@3 = 2/3.
- Recall@3 = 2/4 = 0.5.
- RR = 1 vì positive đầu tiên ở rank 1.
- AP@5 theo danh sách đầy đủ cần chia tổng precision tại các rank relevant cho tổng số positive trong gallery; nếu gallery còn positive ở ngoài top-5, chúng vẫn nằm trong mẫu số AP.

Không nên tính AP chỉ trên top-K rồi gọi là AP đầy đủ nếu protocol định nghĩa AP trên toàn gallery. Nếu cần giới hạn, báo rõ truncated AP@K.

### 3.7. Code retrieval với cosine similarity

Ví dụ dưới đây dùng nhãn để tạo relevance matrix chỉ ở bước đánh giá. Trong nghiên cứu thực tế, có thể dùng relevance judgments nhiều mức hoặc metadata theo tác vụ.

```python
import numpy as np
from sklearn.preprocessing import normalize


def retrieval_metrics(
    query_embeddings,
    gallery_embeddings,
    query_labels,
    gallery_labels,
    ks=(1, 5, 10),
    query_source_ids=None,
    gallery_source_ids=None,
):
    q = normalize(np.asarray(query_embeddings), norm="l2")
    g = normalize(np.asarray(gallery_embeddings), norm="l2")

    q_labels = np.asarray(query_labels)
    g_labels = np.asarray(gallery_labels)

    if q.ndim != 2 or g.ndim != 2 or len(q) == 0 or len(g) == 0:
        raise ValueError("Query và gallery phải là ma trận embedding không rỗng")
    if q.shape[1] != g.shape[1]:
        raise ValueError("Embedding dimensions không khớp")
    if len(q) != len(q_labels) or len(g) != len(g_labels):
        raise ValueError("Số embedding và label không khớp")
    if q_labels.ndim != 1 or g_labels.ndim != 1:
        raise ValueError("Labels phải là vector một chiều")
    if not ks or min(ks) < 1 or max(ks) > len(g):
        raise ValueError("K phải nằm trong [1, gallery_size]")

    similarities = q @ g.T
    relevance = q_labels[:, None] == g_labels[None, :]

    if (query_source_ids is None) != (gallery_source_ids is None):
        raise ValueError("Phải cung cấp cả query_source_ids và gallery_source_ids")
    if query_source_ids is not None:
        q_source = np.asarray(query_source_ids)
        g_source = np.asarray(gallery_source_ids)
        if (
            q_source.ndim != 1
            or g_source.ndim != 1
            or len(q_source) != len(q)
            or len(g_source) != len(g)
        ):
            raise ValueError("Số source IDs không khớp số embeddings")
        same_source = q_source[:, None] == g_source[None, :]
        if np.any((~same_source).sum(axis=1) < max(ks)):
            raise ValueError("Gallery còn lại sau loại source không đủ lớn cho K")
        similarities[same_source] = -np.inf
        relevance[same_source] = False

    valid_queries = relevance.any(axis=1)
    if not valid_queries.any():
        raise ValueError("Không có query nào có positive trong gallery")

    rows = []
    for query_idx in np.flatnonzero(valid_queries):
        order = np.argsort(-similarities[query_idx])
        ranked_relevance = relevance[query_idx, order].astype(np.int32)
        total_relevant = int(relevance[query_idx].sum())

        relevant_ranks = np.flatnonzero(ranked_relevance) + 1
        precision_at_relevant = np.arange(1, len(relevant_ranks) + 1) / relevant_ranks
        average_precision = precision_at_relevant.sum() / total_relevant
        reciprocal_rank = 1.0 / relevant_ranks[0]

        row = {
            "average_precision": float(average_precision),
            "reciprocal_rank": float(reciprocal_rank),
        }

        for k in ks:
            hits = int(ranked_relevance[:k].sum())
            row[f"precision_at_{k}"] = hits / k
            row[f"recall_at_{k}"] = hits / total_relevant

        rows.append(row)

    keys = rows[0].keys()
    report = {
        key: float(np.mean([row[key] for row in rows]))
        for key in keys
    }
    report.update({
        "query_coverage": float(valid_queries.mean()),
        "evaluated_queries": int(valid_queries.sum()),
        "total_queries": int(len(q)),
    })
    return report
```

Đoạn code dùng class equality làm relevance đơn giản. Nếu query và gallery có nhiều positive từ cùng identity, metric xử lý nhiều positive. Với bài toán retrieval không có nhãn lớp rõ ràng, thay relevance matrix bằng qrels (query relevance judgments) được xác định theo protocol. Nếu cần loại self-match/duplicate, truyền source IDs ở cấp item/recording; không truyền speaker ID nếu cùng speaker khác recording vẫn là positive hợp lệ.

### 3.8. Đọc kết quả retrieval

| Quan sát | Cách diễn giải có thể |
| --- | --- |
| Recall@1 tăng, Recall@10 không đổi | Positive quan trọng được đẩy lên đầu, nhưng tổng positives trong top-10 không đổi |
| Recall@10 cao, Precision@10 thấp | Tìm được nhiều positives nhưng top-10 còn nhiều kết quả không liên quan |
| MRR cao, mAP thấp | Positive đầu thường xuất hiện sớm, nhưng các positives còn lại xếp hạng chưa tốt |
| Metric giảm khi gallery lớn hơn | Nhiều distractors hơn hoặc độ khó truy hồi tăng |
| Micro metric cao, macro theo identity thấp | Một số identity nhiều mẫu đang chi phối kết quả |
| Model tốt trên random split nhưng kém trên source-held-out | Có thể embedding tận dụng source-specific cues hoặc split bị leakage |

Luôn báo kích thước gallery, số positives trung bình/query, tỷ lệ query không có positive và cách xử lý duplicate.

## 4. Đánh giá bằng phân cụm (clustering)

### 4.1. Phân cụm không cần nhãn

Clustering nhận embeddings và gán cluster IDs mà không dùng ground-truth labels trong quá trình fit. Một số thuật toán:
- **K-Means:** chia dữ liệu thành K cụm theo tâm cụm.
- **Agglomerative clustering:** gộp cụm theo quy tắc linkage.
- **DBSCAN:** tìm vùng mật độ cao, có thể đánh dấu noise.
- **HDBSCAN:** mở rộng phân cụm mật độ với cấu trúc mật độ thay đổi.

K-Means cần chọn K; DBSCAN/HDBSCAN cần tham số về mật độ/kích thước cụm. Không có thuật toán nào tốt nhất cho mọi hình dạng phân bố.

### 4.2. Internal metrics: không cần nhãn thật

Internal metrics đánh giá cấu trúc hình học của clusters dựa trên embeddings và cluster assignments.

**Silhouette coefficient** cho điểm $i$:

$$
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))},
$$

trong đó $a(i)$ là khoảng cách trung bình tới các điểm cùng cụm, $b(i)$ là khoảng cách trung bình nhỏ nhất tới một cụm khác. Giá trị gần 1 thường biểu thị cụm tách biệt; gần 0 là nằm gần ranh giới; âm có thể cho thấy gán cụm không phù hợp.

**Davies–Bouldin Index (DBI):** so sánh độ phân tán trong cụm với khoảng cách giữa các tâm cụm; thấp hơn thường tốt hơn.

**Calinski–Harabasz Index (CH):** tỷ lệ độ phân tán giữa cụm và trong cụm; cao hơn thường tốt hơn.

Các internal metrics phụ thuộc metric khoảng cách, hình dạng cụm và thuật toán. Silhouette có thể ưu ái cụm lồi/gần hình cầu; DBI/CH không phải thước đo semantic relevance.

### 4.3. External metrics: dùng nhãn sau khi clustering

Nếu có nhãn ground truth, có thể so cluster assignments với labels sau khi mô hình đã tạo cụm:
- **Adjusted Rand Index (ARI):** đo độ tương đồng giữa hai phép phân hoạch và điều chỉnh theo mức trùng hợp ngẫu nhiên. Gần 1 là phù hợp cao; quanh 0 gần mức ngẫu nhiên theo mô hình điều chỉnh.
- **Normalized Mutual Information (NMI):** đo lượng thông tin chung giữa cluster IDs và labels, chuẩn hóa về khoảng thường là [0,1].
- **Homogeneity:** mỗi cluster chủ yếu chứa một class.
- **Completeness:** các mẫu cùng class chủ yếu nằm trong một cluster.
- **V-measure:** trung bình điều hòa của homogeneity và completeness.

External metrics dùng nhãn **chỉ để đánh giá**. Không đưa nhãn test vào K-Means, chọn tâm cụm hoặc điều chỉnh embedding rồi gọi kết quả là unsupervised.

### 4.4. Vì sao không nên chỉ dùng một clustering metric?

Một thuật toán có thể tạo cụm rất gọn nhưng chia một class thành nhiều cụm nhỏ. Silhouette cao không đảm bảo clusters khớp labels. Ngược lại, ARI có thể cao nhưng silhouette thấp nếu các class chồng lấn trong không gian hình học.

Nên báo:
- Internal metric (ví dụ silhouette).
- External metric (ARI/NMI) nếu có labels đánh giá.
- Số cụm được tạo, tỷ lệ noise và phân bố kích thước cụm.
- Độ ổn định qua seeds và mẫu bootstrap.
- Kết quả theo group/domain khi cần.

### 4.5. Code clustering với scikit-learn

```python
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import (
    silhouette_score,
    davies_bouldin_score,
    calinski_harabasz_score,
    adjusted_rand_score,
    normalized_mutual_info_score,
)
from sklearn.preprocessing import normalize


def evaluate_kmeans(embeddings, n_clusters, labels_for_eval=None):
    z = normalize(np.asarray(embeddings), norm="l2")

    if n_clusters < 2 or len(z) <= n_clusters:
        raise ValueError("Cần số mẫu lớn hơn số cụm")

    cluster_ids = KMeans(
        n_clusters=n_clusters,
        n_init=10,
        random_state=42,
    ).fit_predict(z)
    n_found = len(np.unique(cluster_ids))
    if n_found < 2 or n_found >= len(z):
        raise ValueError(
            "K-Means phải tạo từ 2 đến n_samples - 1 cụm để tính metric"
        )

    result = {
        "n_clusters": int(len(np.unique(cluster_ids))),
        "silhouette_cosine": float(
            silhouette_score(z, cluster_ids, metric="cosine")
        ),
        "davies_bouldin": float(
            davies_bouldin_score(z, cluster_ids)
        ),
        "calinski_harabasz": float(
            calinski_harabasz_score(z, cluster_ids)
        ),
    }

    if labels_for_eval is not None:
        labels = np.asarray(labels_for_eval)
        if len(labels) != len(cluster_ids):
            raise ValueError("Số labels không khớp số embeddings")

        result["ari"] = float(
            adjusted_rand_score(labels, cluster_ids)
        )
        result["nmi"] = float(
            normalized_mutual_info_score(labels, cluster_ids)
        )

    return result, cluster_ids
```

Silhouette ở đây dùng cosine distance; DBI và CH trong scikit-learn dùng Euclidean geometry. Vì vậy không nên xem ba con số là cùng một thước đo. Nếu cần nhất quán tuyệt đối về metric hình học, chọn metric/algorithm phù hợp hoặc giải thích rõ từng metric được tính như thế nào.

### 4.6. Chọn số cụm và tránh dùng test labels

Với K-Means, K phải được chỉ định. Có thể:
- Dựa vào số nhóm dự kiến từ bài toán.
- Chọn K bằng internal metrics trên validation embeddings.
- Dùng elbow/silhouette curve như công cụ gợi ý, không phải bằng chứng duy nhất.
- Thử density-based clustering nếu số cụm không biết trước.

Không chọn K bằng cách tối đa ARI trên test labels rồi báo ARI đó là kết quả unsupervised độc lập. Nếu có bước chọn K bằng validation labels, mô tả rõ bước đó là supervised model selection.

### 4.7. Cluster label không có thứ tự cố định

Cluster ID 0, 1, 2 chỉ là nhãn định danh tùy ý. Cluster 0 của lần chạy này không nhất thiết tương ứng cluster 0 của lần chạy khác. Vì vậy không so sánh trực tiếp cluster IDs bằng accuracy thô.

ARI/NMI xử lý hoán vị nhãn cụm. Nếu cần cluster accuracy, phải tìm ánh xạ tối ưu giữa cluster IDs và class labels trên tập phù hợp, và ghi rõ cách học ánh xạ. Không fit mapping trên test labels rồi dùng nó để tuyên bố mô hình unsupervised đã dự đoán class.

## 5. Đánh giá độ bền theo biến đổi (robustness)

### 5.1. Robustness nghĩa là gì?

Một embedding robust khi các biến đổi đầu vào hợp lệ không làm representation hoặc kết quả downstream suy giảm quá mức. Không có yêu cầu embedding phải bất biến với mọi thay đổi. Ví dụ:
- Với tìm ảnh cùng vật thể, thay đổi ánh sáng hoặc crop nhỏ có thể nên giữ embedding gần nhau.
- Với speaker recognition, noise/reverb vừa phải có thể không nên làm thay đổi identity embedding nhiều.
- Với speech content retrieval, thay đổi speaker nhưng giữ nội dung có thể cần giữ semantic similarity.
- Với chuỗi thời gian, scaling có thể là biến đổi hợp lệ trong một tác vụ nhưng phá hỏng ý nghĩa ở tác vụ khác.

Do đó cần xác định transformation set theo mục tiêu, không chọn augmentation chỉ vì phổ biến.

### 5.2. Transformation families và mức độ nghiêm trọng

| Modality | Biến đổi có thể kiểm tra | Mức độ/giới hạn cần kiểm soát |
| --- | --- | --- |
| Ảnh | Blur, brightness, contrast, crop, compression, noise | Crop có thể cắt mất đối tượng; blur mạnh xóa chi tiết |
| Âm thanh | Noise, reverberation, gain, codec, channel, speed | Speed/pitch có thể đổi nội dung hoặc speaker cues |
| Văn bản | Typo, casing, paraphrase, token deletion | Xóa phủ định, số liệu hoặc tên riêng làm đổi nghĩa |
| Chuỗi thời gian | Jitter, scaling, missing values, resampling, time shift | Có thể đổi biên sự kiện, thứ tự hoặc đơn vị |
| Đồ thị | Edge dropout, node feature noise, missing nodes, edge delay | Xóa cạnh quan trọng hoặc làm đổi quan hệ |

Nên tạo severity ladder (nhẹ, vừa, mạnh) có định nghĩa định lượng, ví dụ noise SNR, blur radius, phần trăm edge dropout hoặc tỷ lệ token perturbation.

### 5.3. Embedding consistency

Với mẫu gốc $x$ và biến đổi $t(x)$:

$$
z=f_\theta(x),\qquad z'=f_\theta(t(x)).
$$

Một chỉ số consistency đơn giản là cosine similarity:

$$
C_{\mathrm{emb}}
=
\frac{1}{N}\sum_{i=1}^{N}
\operatorname{cos}(z_i,z_i').
$$

Giá trị cao cho thấy embedding ít đổi hướng dưới transformation. Nhưng consistency cao không đủ chứng minh robustness: mô hình có thể giữ embedding gần nhau nhưng cả hai đều sai cho tác vụ downstream.

### 5.4. Retrieval robustness

Đánh giá retrieval dưới biến đổi:
1. Giữ gallery ở dạng clean.
2. Biến đổi query theo severity đã định.
3. Tính lại Recall@K, mAP hoặc MRR.
4. So với kết quả clean.
5. Có thể đảo chiều: gallery bị biến đổi, query clean; hoặc cả hai bị biến đổi nếu mô phỏng deployment.

Đo thêm overlap giữa top-K neighbors của clean và transformed query:

$$
J@K
=
\frac{|N_K(x)\cap N_K(t(x))|}
{|N_K(x)\cup N_K(t(x))|}.
$$

Jaccard overlap đo độ ổn định của neighbor set; nó không thay thế relevance metric vì neighbor set ổn định vẫn có thể sai.

### 5.5. Clustering robustness

Có thể so sánh:
- Clusters trên embedding clean.
- Clusters trên embedding đã biến đổi.
- Semantic external metrics so với labels đánh giá.
- Tỷ lệ mẫu chuyển cluster.
- Tỷ lệ noise/không được gán cluster với DBSCAN/HDBSCAN.

ARI giữa cluster assignments clean và transformed đo độ ổn định của phân hoạch trên cùng các mẫu. ARI so cluster assignments với ground-truth labels đo semantic agreement. Hai phép tính khác nhau và cần đặt tên rõ.

### 5.6. Robustness curve và degradation

Với severity $s$, tính metric $M(s)$. Degradation so với clean:

$$
\Delta M(s)=M(0)-M(s)
$$

đối với metric càng cao càng tốt. Với metric càng thấp càng tốt như DBI, định nghĩa chiều thay đổi tương ứng. Có thể báo:
- Metric ở clean.
- Metric tại từng severity.
- Worst-case trong transformation set hợp lệ.
- Diện tích dưới robustness curve nếu cách lấy mẫu severity được cố định.
- Chênh lệch theo domain/group.

Không gộp mọi phép biến đổi vào một con số nếu một số phép biến đổi làm thay đổi ngữ nghĩa.

## 6. Code đo embedding consistency và neighbor stability

Ví dụ dưới đây giả sử cùng N mẫu có embeddings clean và transformed theo đúng thứ tự sample ID.

```python
import numpy as np
from sklearn.preprocessing import normalize


def embedding_robustness(clean_embeddings, transformed_embeddings, k=10):
    clean = normalize(np.asarray(clean_embeddings), norm="l2")
    transformed = normalize(
        np.asarray(transformed_embeddings),
        norm="l2",
    )

    if clean.shape != transformed.shape:
        raise ValueError("Hai ma trận embedding phải cùng shape")
    if k < 1 or len(clean) <= k:
        raise ValueError("Cần số mẫu lớn hơn k")

    consistency = np.sum(clean * transformed, axis=1)

    clean_similarity = clean @ clean.T
    transformed_similarity = transformed @ transformed.T

    # Loại chính mẫu khỏi nearest-neighbor candidates.
    np.fill_diagonal(clean_similarity, -np.inf)
    np.fill_diagonal(transformed_similarity, -np.inf)

    clean_neighbors = np.argsort(-clean_similarity, axis=1)[:, :k]
    transformed_neighbors = np.argsort(
        -transformed_similarity,
        axis=1,
    )[:, :k]

    overlaps = []
    for left, right in zip(clean_neighbors, transformed_neighbors):
        left_set = set(left.tolist())
        right_set = set(right.tolist())
        overlaps.append(
            len(left_set & right_set) / len(left_set | right_set)
        )

    return {
        "mean_cosine_consistency": float(consistency.mean()),
        "median_cosine_consistency": float(np.median(consistency)),
        "mean_neighbor_jaccard_at_k": float(np.mean(overlaps)),
    }
```

Hàm trên đo consistency và neighbor overlap trong cùng tập mẫu. Trong retrieval production, query và gallery có thể là hai tập riêng; khi đó hãy tính neighbor sets từ query sang gallery, không dùng ma trận self-similarity của một tập duy nhất.

## 7. Robustness không đồng nghĩa invariance tuyệt đối

### 7.1. Phân biệt biến đổi bảo toàn nghĩa và biến đổi làm đổi target

Một phép biến đổi chỉ nên được xem là robustness test nếu target cần dự đoán vẫn giữ nguyên theo định nghĩa bài toán.

Ví dụ:
- Với ảnh nhận dạng đối tượng, thay đổi brightness thường giữ nhãn; crop mất đối tượng có thể không.
- Với speaker identification, noise nhẹ giữ identity; thay đổi speaker làm target đổi.
- Với ASR, noise có thể giữ transcript; time stretch quá mức có thể làm mất hoặc biến đổi phoneme.
- Với dự báo chuỗi thời gian, jitter nhỏ có thể chấp nhận; đảo thứ tự thời gian thường làm thay đổi bài toán.

Nếu phép biến đổi làm đổi target, giảm metric không nhất thiết là thiếu robustness. Có thể cần đánh giá adaptation hoặc equivariance thay vì invariance.

### 7.2. Invariance và equivariance

- **Invariance:** representation hoặc prediction không đổi dưới một transformation hợp lệ.
- **Equivariance:** output thay đổi theo một quy tắc tương ứng với transformation đầu vào.

Ví dụ, embedding của cùng một vật thể có thể nên invariant với thay đổi góc nhìn vừa phải. Nhưng trong pose estimation, output pose phải thay đổi tương ứng với phép xoay ảnh; yêu cầu invariant hoàn toàn sẽ xóa thông tin cần dự đoán.

Hãy viết rõ biến nào cần invariant, biến nào cần equivariant, và kiểm tra bằng metric phù hợp.

### 7.3. Trade-off giữa consistency và discriminability

Nếu mọi embedding đều rất giống nhau, cosine consistency có thể cao nhưng retrieval/clustering kém. Nếu embedding phân biệt quá nhạy với nuisance variations, retrieval dưới biến đổi suy giảm.

Do đó luôn đọc consistency cùng với:
- Recall@K/mAP.
- ARI/NMI hoặc clustering metrics.
- Linear probe/downstream metric khi cần.
- Embedding variance và phân phối similarity.
- Worst-group performance.

## 8. Phát hiện collapse, anisotropy và hubness

### 8.1. Representation collapse

Collapse xảy ra khi nhiều input được ánh xạ về vector gần như giống nhau. Dấu hiệu:
- Pairwise cosine similarity rất cao ngay cả với các mẫu khác nguồn.
- Variance theo nhiều chiều embedding gần bằng 0.
- Retrieval trả về gần như cùng một nhóm hàng xóm cho mọi query.
- Clustering tạo một cụm lớn hoặc không có phân tách có ý nghĩa.

Theo dõi variance theo chiều, effective rank hoặc phổ eigenvalue của covariance để phát hiện embedding mất đa dạng.

### 8.2. Anisotropy

Embedding có thể tập trung vào một vài hướng ưu thế thay vì phân bố đều trong không gian. Khi đó cosine similarity giữa nhiều cặp không liên quan có thể cao, làm nearest-neighbor ranking kém phân biệt.

Có thể kiểm tra:
- Mean và quantiles của cosine similarity giữa các cặp ngẫu nhiên.
- Norm distribution.
- Covariance eigenvalues/effective rank.
- Tỷ lệ variance được giải thích bởi vài principal components.

Không nên tự động whitening hoặc loại principal components trên test mà không có protocol. Nếu dùng post-processing, fit tham số trên train/validation hợp lệ và đánh giá lại trên test độc lập.

### 8.3. Hubness

Trong không gian nhiều chiều, một số embedding có thể xuất hiện trong top-K neighbors của rất nhiều query, trở thành hubs. Điều này có thể làm retrieval thiên lệch:
- Đếm tần suất mỗi gallery item xuất hiện trong top-K.
- Kiểm tra phân phối in-degree của kNN graph.
- So sánh kết quả giữa các class/identity.
- Kiểm tra xem một số mẫu có chi phối top-K hay không.

Hubness không luôn là lỗi; nhưng nếu một vài item xuất hiện quá thường xuyên mà không có lý do semantic, cần kiểm tra anisotropy, normalization và sampling.

## 9. So sánh nhiều model và nhiều nhóm dữ liệu

### 9.1. Giữ cố định điều kiện đánh giá

Khi so sánh embedding models, cố định:
- Query/gallery IDs và relevance judgments.
- Data split và source groups.
- Preprocessing, normalization và distance metric.
- K values, clustering algorithm và hyperparameters.
- Transformation set và severity levels.
- Quy tắc xử lý missing/duplicate.
- Random seeds cho clustering nếu thuật toán ngẫu nhiên.

Nếu mỗi model dùng một gallery khác nhau, Recall@K không còn so sánh trực tiếp được.

### 9.2. Báo cáo theo nhóm

Metric trung bình có thể che nhóm thất bại. Hãy phân tích theo:
- Class/identity.
- Speaker/session hoặc recording condition.
- Domain/site/device.
- Thời gian hoặc season.
- Nhóm độ khó, độ dài hoặc chất lượng mẫu.
- Mức độ phổ biến của item trong gallery.

Báo micro average trên tất cả query và macro average theo group nếu số query mỗi group chênh lệch lớn.

### 9.3. Độ bất định và significance

Query results có thể tương quan vì cùng source group hoặc cùng identity. Không mặc định mọi query độc lập khi bootstrap.

Có thể:
- Bootstrap theo source entity, speaker, document hoặc graph.
- Bootstrap theo query group khi phù hợp với mục tiêu.
- Chạy nhiều seeds cho encoder và clustering.
- Báo mean/std, median và confidence interval.
- So sánh paired differences trên cùng query IDs.

Nếu muốn kiểm định chênh lệch giữa hai model, dùng paired evaluation trên cùng query set và chọn phương pháp thống kê phù hợp với cấu trúc phụ thuộc. Đừng chỉ tuyên bố model A tốt hơn vì mean cao hơn một chút.

## 10. Thiết kế thí nghiệm tổng hợp

Một protocol thực hành có thể gồm các bước:

1. Xác định downstream use case: retrieval, clustering hay robustness.
2. Tạo source-level split trước augmentation.
3. Pretrain encoder trên dữ liệu được phép.
4. Trích embedding từ checkpoint đã chọn bằng validation.
5. Chuẩn hóa embedding theo cùng quy tắc.
6. Chạy retrieval trên query/gallery.
7. Chạy clustering trên embeddings không dùng labels để fit clusters.
8. Dùng labels held-out chỉ để tính external clustering metrics.
9. Tạo transformation suite và đo consistency, neighbor stability, retrieval/clustering degradation.
10. Lặp nhiều seed và báo theo group, compute và confidence intervals.

Bảng kết quả mẫu:

| Model | Recall@1 | Recall@10 | mAP | ARI | Silhouette | Robust Recall@10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Encoder A | ... | ... | ... | ... | ... | ... |
| Encoder B | ... | ... | ... | ... | ... | ... |
| Encoder C | ... | ... | ... | ... | ... | ... |

Đây là khung báo cáo, không phải kết quả thực nghiệm. ARI/Silhouette là metric clustering; Recall/mAP là retrieval; Robust Recall@10 phải ghi rõ transformation set và severity.

## 11. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Recall@1 cao bất thường | Query và gallery chứa duplicate hoặc cùng source | Split theo source, loại self-match/near-duplicate |
| Recall@1 cao nhưng mAP thấp | Positive đầu tiên tốt, các positives còn lại xếp hạng kém | Báo cả MRR, mAP và Recall@K |
| Query không có positive | Gallery thiếu relevant items | Báo coverage, điều chỉnh protocol hoặc relevance pool |
| Silhouette cao nhưng ARI thấp | Cụm gọn về hình học nhưng không khớp semantic labels | Xem internal và external metrics cùng nhau |
| ARI thay đổi theo K | Chọn số cụm chưa phù hợp | Chọn K trên validation hoặc báo curve theo K |
| Cluster accuracy thấp dù ARI cao | Cluster IDs tùy ý, không ánh xạ class | Dùng ARI/NMI hoặc mapping được fit trên tập phù hợp |
| Embedding consistency cao nhưng retrieval giảm | Vector gần nhau nhưng ranking/relevance thay đổi | Đo task metric và neighbor overlap cùng consistency |
| Robustness giảm mạnh ở severity cao | Transformation vượt giả định semantics-preserving | Kiểm tra target có còn giữ nguyên không |
| Một gallery item xuất hiện trong top-K quá nhiều | Hubness hoặc dữ liệu phổ biến | Kiểm tra kNN in-degree, anisotropy và relevance |
| Kết quả khác nhiều giữa seed | Encoder/clustering nhạy initialization hoặc sample | Chạy nhiều seeds, báo phân bố và CI theo group |
| Test metric tăng sau post-processing | Post-processing fit hoặc tune trên test | Fit transform trên train/validation, giữ test cuối |
| Robustness test tốt nhưng production kém | Transformation suite không phản ánh domain shift thật | Thu thập dữ liệu deployment và cập nhật stress tests |

## 12. Checklist đánh giá embedding

### Protocol và dữ liệu
- [ ] Định nghĩa retrieval relevance hoặc mục tiêu clustering.
- [ ] Split theo source/entity trước augmentation.
- [ ] Query/gallery IDs được lưu và kiểm tra duplicate.
- [ ] Nêu rõ transductive, inductive hoặc temporal protocol.
- [ ] Không dùng test labels để fit encoder, clustering hoặc hyperparameter.

### Embedding
- [ ] Ghi rõ checkpoint và layer dùng để trích xuất.
- [ ] Kiểm tra NaN/Inf, shape và norm.
- [ ] Nêu rõ L2 normalization và distance metric.
- [ ] Kiểm tra collapse, anisotropy và hubness khi phù hợp.

### Retrieval
- [ ] Báo Recall@K, Precision@K và mAP/MRR phù hợp.
- [ ] Báo gallery size và query coverage.
- [ ] Định nghĩa self-match, duplicate và multiple positives.
- [ ] Dùng cùng query/gallery/relevance cho mọi model.

### Clustering
- [ ] Ghi thuật toán, tham số và số cụm.
- [ ] Báo internal metrics và external metrics riêng.
- [ ] Nhãn chỉ dùng sau clustering để đánh giá.
- [ ] Báo cluster sizes, noise ratio và stability.

### Robustness
- [ ] Transformation suite giữ target theo đúng mục tiêu.
- [ ] Có nhiều severity levels.
- [ ] Đo embedding consistency và task-level metrics.
- [ ] Báo worst-case/group degradation.
- [ ] Phân biệt invariance và equivariance.

### Báo cáo
- [ ] Chạy nhiều seeds và paired comparisons.
- [ ] Tính uncertainty theo source/group phù hợp.
- [ ] Báo compute, latency và gallery search cost.
- [ ] Lưu embeddings, IDs, split, config và evaluation code version.

## 13. Bài tập tự kiểm tra

### Bài 1 — Chọn retrieval metric

Một query có 10 gallery items liên quan. Trong top-5, hệ thống tìm được 3 positives. Tính Precision@5 và Recall@5. Giải thích vì sao hai metric khác nhau.

### Bài 2 — MRR và mAP

Một query có positive ở rank 2, 4 và 7. Tính reciprocal rank. Tính AP nếu gallery có đúng ba positives này. Vì sao MRR không phản ánh vị trí của cả ba positives?

### Bài 3 — Query/gallery split

Một dataset speaker có 100 recording của 20 người. Bạn muốn tìm recording khác của cùng người nói. Có nên tách speaker IDs hoàn toàn giữa query và gallery không? Cần giữ yếu tố nào disjoint để tránh leakage?

### Bài 4 — Internal và external clustering metrics

Một embedding có silhouette 0.62 nhưng ARI 0.18. Diễn giải kết quả. Nêu hai kiểm tra tiếp theo.

### Bài 5 — Chọn K

K-Means đạt ARI cao nhất khi K được chọn bằng cách thử mọi K trên test labels. Vì sao đây không còn là đánh giá unsupervised độc lập? Đề xuất cách chọn K.

### Bài 6 — Robustness consistency

Cosine similarity giữa embedding clean và transformed là 0.98, nhưng Recall@10 giảm từ 0.85 xuống 0.55. Điều gì có thể xảy ra? Vì sao consistency không đủ?

### Bài 7 — Invariance hay equivariance

Một hệ thống pose estimation nhận ảnh đã xoay. Nếu embedding/prediction hoàn toàn bất biến với phép xoay, vì sao có thể sai mục tiêu? Nêu khác biệt giữa invariance và equivariance.

### Bài 8 — Phát hiện hubness và leakage

Một gallery item xuất hiện trong top-10 của 70% query; đồng thời Recall@1 cao bất thường trên random split nhưng giảm mạnh trên source-held-out split. Nêu hai giả thuyết và cách kiểm tra.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Precision@5 = 3/5 = 0.6. Recall@5 = 3/10 = 0.3. Precision đo tỷ lệ kết quả đầu là relevant; recall đo phần tổng số positives được tìm thấy.

**Bài 2:** RR = 1/2 = 0.5. AP = (1/2 + 2/4 + 3/7)/3 ≈ 0.476. MRR chỉ xét positive đầu tiên, còn AP xét thứ hạng của mọi positive.

**Bài 3:** Không tách speaker IDs nếu mục tiêu là tìm recording khác của cùng speaker; cần cùng identity ở query và gallery để tồn tại positives. Tuy nhiên, recording gốc/session phải disjoint và không có đoạn trùng/chồng lấn giữa hai phía. Nếu mục tiêu là unseen-speaker retrieval, protocol cần được định nghĩa khác.

**Bài 4:** Silhouette cao cho thấy các cụm tương đối tách biệt theo metric hình học đã chọn, nhưng ARI thấp cho thấy phân hoạch không khớp labels. Kiểm tra số cụm K, label noise, class overlap, metric distance và nearest neighbors.

**Bài 5:** Test labels đã được dùng để chọn K, nên test bị dùng cho model selection. Chọn K bằng kiến thức domain hoặc internal metrics/validation trong vùng phát triển, sau đó báo test external metric một lần.

**Bài 6:** Embedding vector vẫn gần hướng cũ nhưng thứ hạng giữa các gallery candidates thay đổi; nhiều candidate có similarity gần nhau nên một thay đổi nhỏ làm top-K đảo lộn. Cần đo retrieval metrics, rank overlap và robustness theo severity, không chỉ cosine consistency.

**Bài 7:** Pose là đại lượng phải thay đổi theo góc xoay. Invariance loại bỏ thông tin góc; equivariance yêu cầu output pose biến đổi tương ứng với phép xoay đầu vào.

**Bài 8:** Hubness có thể khiến một mẫu phổ biến/embedding anisotropic xuất hiện ở nhiều top-K; kiểm tra neighbor in-degree, similarity distribution và sample quality. Random split có thể để duplicate hoặc cùng source ở hai phía; kiểm tra source IDs, hashes, group split và near-duplicate audit.

</details>

## 14. Tài liệu tham khảo

- [scikit-learn — Nearest Neighbors](https://scikit-learn.org/stable/modules/neighbors.html): nearest-neighbor search và các metric khoảng cách.
- [scikit-learn — Clustering performance evaluation](https://scikit-learn.org/stable/modules/clustering.html#clustering-performance-evaluation): silhouette, ARI, homogeneity, completeness và các metric clustering.
- [Faiss](https://github.com/facebookresearch/faiss): thư viện tìm kiếm similarity và nearest neighbors hiệu quả trên vector embeddings.
- [Deep Metric Learning: A Survey](https://arxiv.org/abs/2009.05251): tổng quan metric learning và đánh giá embedding.
- [A Tutorial on Information Retrieval Evaluation](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-in-information-retrieval-1.html): precision, recall và đánh giá xếp hạng truy hồi.
- [On the Dimensionality of Word Embedding](https://arxiv.org/abs/1812.04224): thảo luận về cấu trúc hình học và tính đẳng hướng của embedding.

Thư viện cung cấp cách tính metric, nhưng không quyết định được relevance, split unit hoặc transformation có bảo toàn target hay không. Những quy tắc đó phải được định nghĩa theo bài toán triển khai.

## Tổng kết

Đánh giá embedding cần nhìn đồng thời vào khả năng truy hồi, cấu trúc phân cụm và độ bền trước các biến đổi hợp lệ. Retrieval dùng query/gallery và relevance judgments để đo chất lượng xếp hạng; clustering đo cấu trúc nhóm bằng internal metrics và mức khớp nhãn bằng external metrics; robustness đo cả embedding consistency lẫn kết quả downstream dưới severity đã định.

Không có một metric đơn lẻ đủ chứng minh embedding tốt. Hãy split theo source trước augmentation, định nghĩa rõ information available và relevance, giữ query/gallery giống nhau giữa các model, dùng nhãn chỉ ở bước đánh giá unsupervised, và báo kết quả theo group cùng độ bất định. Embedding có giá trị khi vừa giữ được quan hệ cần thiết, vừa hỗ trợ tác vụ thực tế trong những điều kiện dữ liệu sẽ gặp.

