# Thiết kế negative sampling và split cạnh tránh rò rỉ thông tin

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả bài toán dự đoán liên kết (link prediction) và phân biệt cạnh dương với cạnh âm.
2. Thiết kế edge split cho đồ thị có hướng, vô hướng, đa quan hệ và đồ thị theo thời gian.
3. Phân biệt cạnh dùng làm message-passing context với cạnh dùng làm nhãn giám sát.
4. Phát hiện leakage do giữ cạnh mục tiêu trong adjacency, reverse edge, duplicate edge, feature thống kê hoặc thông tin tương lai.
5. So sánh uniform, degree-based và hard negative sampling; nhận biết false negatives trong đồ thị open-world.
6. Chọn candidate universe và negative ratio phù hợp với bài toán, kiểu node và relation.
7. Triển khai split cạnh, sampler và loss dự đoán cạnh bằng PyTorch.
8. Đánh giá bằng ROC-AUC, Average Precision, MRR, Hits@K và protocol cố định có thể tái lập.

Bài thuộc chương **Mạng đồ thị** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Trong GNN, link prediction dùng biểu diễn node và cấu trúc đồ thị để ước lượng khả năng tồn tại của một cạnh. Kết quả có thể rất lạc quan nếu cạnh cần dự đoán vô tình xuất hiện trong graph encoder, hoặc nếu negative sampler tạo ra các cạnh thực sự có quan hệ nhưng chưa được ghi nhận.

> **Ý chính:** Trước khi huấn luyện, phải xác định rõ cạnh nào là dữ liệu đầu vào cho message passing và cạnh nào là nhãn cần dự đoán. Split phải được thực hiện trên các cạnh duy nhất theo đúng ngữ nghĩa đồ thị; với đồ thị vô hướng, hai hướng của cùng một cạnh luôn thuộc cùng một split. Negative sampling phải tôn trọng candidate universe, loại self-loop/positive edges phù hợp và kiểm soát false negatives.

## 1. Bài toán link prediction

Cho đồ thị:

\[
G=(V,E,X),
\]

trong đó \(V\) là tập node, \(E\) là tập cạnh và \(X\) là node features. Với một cặp node \((u,v)\), mô hình dự đoán score:

\[
\boxed{s_\theta(u,v\mid G_{\mathrm{context}},X)}
\]

hoặc xác suất:

\[
P((u,v)\in E\mid G_{\mathrm{context}},X)
=\sigma(s_\theta(u,v)).
\]

\(G_{\mathrm{context}}\) là phần cấu trúc được phép quan sát tại thời điểm dự đoán. Nó không được chứa cạnh mục tiêu đang được đánh giá.

Ví dụ:

- Mạng xã hội: dự đoán hai người có khả năng kết nối hay không.
- Hệ thống gợi ý: dự đoán user có tương tác với item hay không.
- Đồ thị tri thức: dự đoán quan hệ giữa hai thực thể.
- Mạng sinh học: dự đoán tương tác giữa protein hoặc gene.
- Hạ tầng: dự đoán kết nối hoặc phụ thuộc giữa các thành phần.

### 1.1. Positive edges và negative edges

- **Positive edge:** cặp node có quan hệ đã được ghi nhận trong dữ liệu.
- **Negative edge:** cặp node được xem là không có quan hệ theo định nghĩa và thời điểm của bài toán.

Với dữ liệu đồ thị thực tế, “không có cạnh trong file” không nhất thiết có nghĩa là “không có quan hệ”. Một cạnh có thể chưa được quan sát, chưa được nhập hoặc chỉ xuất hiện trong tương lai. Đây là khác biệt giữa closed-world assumption và open-world assumption.

### 1.2. Edge score và decoder

Một decoder đơn giản dùng tích vô hướng của hai node embeddings:

\[
s(u,v)=\mathbf z_u^\top\mathbf z_v.
\]

Các lựa chọn khác:

- Bilinear decoder: \(s(u,v)=\mathbf z_u^\top W\mathbf z_v\).
- MLP trên \([\mathbf z_u,\mathbf z_v]\), tích Hadamard hoặc các feature cặp.
- Relation-specific decoder cho knowledge graph hoặc heterogeneous graph.

Negative sampling và edge split độc lập với loại decoder; chúng xác định dữ liệu nào được dùng để học và đánh giá.

## 2. Candidate universe phải được định nghĩa trước

Negative sampler cần biết node nào có thể tạo thành một cạnh hợp lệ. Tập candidate không nhất thiết là mọi cặp node trong graph.

| Bài toán | Candidate universe thường gặp |
|---|---|
| Đồ thị vô hướng đồng nhất | Các cặp node khác nhau, không phân biệt thứ tự |
| Đồ thị có hướng | Các cặp có thứ tự \((u,v)\), có thể loại self-loop |
| User-item | User ở phía nguồn, item ở phía đích |
| Knowledge graph | Head, relation, tail theo type constraint |
| Heterogeneous graph | Node types và relation types hợp lệ |
| Temporal interaction | Node đã tồn tại và đủ điều kiện tại forecast time |

Nếu đồ thị user-item chỉ cho phép user nối với item, không được lấy user-user hoặc item-item làm negative. Nếu relation có domain/range constraint, negative phải tuân thủ cùng constraint.

### 2.1. Self-loop và duplicate

Trước khi split cần xác định self-loop có ý nghĩa hay không. Với link prediction thông thường, cặp \((u,u)\) thường bị loại khỏi candidate negatives.

Duplicate edges cần được gộp theo semantics:

- Đồ thị đơn: một cặp node chỉ có một cạnh.
- Đa đồ thị: có thể có nhiều cạnh song song với loại/thời điểm/weight khác nhau.
- Interaction logs: nhiều lần tương tác là các event riêng, không được tùy tiện gộp nếu bài toán dự đoán event.

Không dùng quy tắc deduplicate đồ thị đơn cho dữ liệu event mà không xem xét thời gian và loại quan hệ.

## 3. Thiết kế edge split

Với một tập cạnh duy nhất \(E\), cách chia ngẫu nhiên cơ bản:

\[
E=E_{\mathrm{train}}\cup E_{\mathrm{val}}\cup E_{\mathrm{test}},
\]

và ba tập đôi một không giao nhau. Ví dụ tỉ lệ 80/10/10 chỉ là điểm khởi đầu, không phải quy tắc bắt buộc.

### 3.1. Random edge split

Random edge split phù hợp với benchmark transductive tĩnh khi giả định các cạnh được lấy từ cùng một phân phối và không có yêu cầu dự báo tương lai. Node set thường giống nhau giữa các split; một số node có thể không còn cạnh train sau khi split.

Rủi ro:

- Các cạnh gần trùng hoặc reverse edge lọt vào nhiều split.
- Cấu trúc graph thay đổi quá mạnh khi bỏ cạnh.
- Với dữ liệu có thời gian, random split có thể cho phép train dùng cạnh xảy ra sau test.

### 3.2. Temporal edge split

Nếu mục tiêu là dự đoán tương tác tương lai, cần split theo timestamp:

\[
E_{\mathrm{train}}=\{e:t_e\le t_1\},
\]

\[
E_{\mathrm{val}}=\{e:t_1<t_e\le t_2\},
\qquad
E_{\mathrm{test}}=\{e:t_e>t_2\}.
\]

Tại forecast origin, graph context chỉ gồm cạnh đã quan sát trước hoặc tại thời điểm đó. Không được dùng cạnh tương lai để tính degree, node statistics, neighborhood sampling hoặc feature engineering cho thời điểm quá khứ.

### 3.3. Transductive và inductive

- **Transductive:** node của validation/test có thể đã xuất hiện trong graph train, nhưng các cạnh mục tiêu bị giữ lại.
- **Inductive:** cần đánh giá trên node chưa xuất hiện trong train hoặc trên graph mới; phải chia node/graph phù hợp, không chỉ chia cạnh.

Một edge split ngẫu nhiên không chứng minh khả năng generalize sang node mới. Nếu deployment gặp node mới, cần thiết kế inductive split và kiểm tra node features/neighbor availability.

## 4. Đồ thị vô hướng: canonicalize trước khi split

Với đồ thị vô hướng, \((u,v)\) và \((v,u)\) là cùng một cạnh. Nhiều thư viện lưu cạnh vô hướng dưới dạng hai directed arcs:

\[
(u,v),\quad(v,u).
\]

Nếu split từng arc độc lập, có thể xảy ra:

- \((u,v)\) nằm trong train.
- \((v,u)\) nằm trong test.

Khi đó test edge đã bị lộ qua chiều ngược trong graph context. Cần chuẩn hóa cặp thành:

\[
\boxed{(\min(u,v),\max(u,v))}
\]

trước khi split, rồi chỉ tạo hai chiều sau khi xác định context graph của từng split.

### 4.1. Đồ thị có hướng

Với đồ thị có hướng, \((u,v)\) và \((v,u)\) có thể là hai quan hệ khác nhau. Không canonicalize bằng min/max nếu hướng có ý nghĩa. Tuy nhiên, nếu dữ liệu có reverse relation được tạo tự động hoặc inverse edge trong knowledge graph, phải giữ cặp inverse trong cùng quy tắc split để tránh leak.

## 5. Message-passing edges và supervision edges

Đây là điểm quan trọng nhất khi huấn luyện GNN cho link prediction.

- **Message-passing/context edges:** cạnh encoder được phép nhìn thấy khi tổng hợp neighborhood.
- **Supervision edges:** cạnh dùng làm positive labels để tính loss hoặc đánh giá.

Nếu cạnh positive đang được dự đoán vẫn nằm trong adjacency của encoder, GNN có thể trực tiếp nhìn thấy liên kết đó. Decoder khi ấy không cần học suy luận từ node/context mà chỉ khai thác cạnh đã lộ.

### 5.1. Disjoint training edges

Một protocol an toàn là chia train positives thành:

\[
E_{\mathrm{train}}=
E_{\mathrm{mp}}\cup E_{\mathrm{sup}},
\quad E_{\mathrm{mp}}\cap E_{\mathrm{sup}}=\emptyset.
\]

Trong đó:

- \(E_{\mathrm{mp}}\) tạo graph cho message passing.
- \(E_{\mathrm{sup}}\) là positive edges dùng tính loss.
- Negative edges được lấy từ candidate universe và không trùng các positive edges đã biết theo giả định dataset.

Có thể dùng một phần train edges làm supervision disjoint, hoặc trong mini-batch loại các target edges của batch khỏi adjacency trước khi message passing. Tỉ lệ disjoint là hyperparameter cần ghi lại.

### 5.2. Context khi validation và test

Một protocol transductive phổ biến:

- Train: encoder dùng \(E_{\mathrm{mp}}\), supervision dùng \(E_{\mathrm{sup}}\).
- Validation: context có thể dùng toàn bộ train positives \(E_{\mathrm{train}}\), còn validation positives bị giữ ngoài graph.
- Test: dùng context theo protocol đã công bố; thường là train positives, hoặc train+validation positives nếu các cạnh validation được xem là đã quan sát trước giai đoạn test.

Không có một lựa chọn đúng cho mọi benchmark. Điều bắt buộc là test positives không xuất hiện trong context, và protocol phải giống điều kiện triển khai. Nếu đánh giá theo temporal prediction, context tại mỗi origin chỉ được chứa edges đã biết tới origin đó.

### 5.3. Reverse edges và graph transforms

Với graph vô hướng, khi tạo bidirectional adjacency từ context, chỉ đảo chiều các context edges. Không tạo reverse arcs từ validation/test positives.

Kiểm tra thêm:

- Edge normalization hoặc degree features chỉ tính trên context hợp lệ.
- Random walk, neighbor sampling và subgraph extraction không truy cập held-out edges.
- Self-loop được thêm có chủ đích, không dùng để tái tạo cạnh mục tiêu.
- Cache adjacency/embeddings phải được xây lại sau khi thay graph split.

## 6. Negative sampling: mục đích và tỉ lệ

Negative sampling tạo các cặp node không được gán positive label để mô hình học phân biệt:

\[
\mathcal P=\{(u_i,v_i)\}_{i=1}^{N_+},
\qquad
\mathcal N=\{(u_j',v_j')\}_{j=1}^{N_-}.
\]

Tỉ lệ negative-to-positive:

\[
\boxed{r=\frac{N_-}{N_+}.}
\]

Ví dụ \(r=1\) nghĩa là một negative cho mỗi positive; \(r=5\) nghĩa là năm negatives cho mỗi positive. Tỉ lệ lớn tăng độ khó/độ phủ candidate nhưng cũng tăng chi phí và có thể thay đổi class prior.

### 6.1. Binary classification loss

Với score \(s_\theta(u,v)\), có thể dùng binary cross entropy with logits:

\[
\mathcal L_+=-\frac{1}{N_+}\sum_{(u,v)\in\mathcal P}
\log\sigma(s_\theta(u,v)),
\]

\[
\mathcal L_-=-\frac{1}{N_-}\sum_{(u,v)\in\mathcal N}
\log(1-\sigma(s_\theta(u,v))),
\]

\[
\boxed{\mathcal L=\mathcal L_++\mathcal L_-.}
\]

Tính trung bình riêng hai lớp như trên cân bằng trọng số lớp, dù số lượng negative khác positive. Nếu muốn tối ưu theo class prevalence thực tế, cần chọn trọng số khác và hiệu chỉnh xác suất trên validation với candidate distribution phù hợp.

### 6.2. Pairwise ranking loss

Một lựa chọn là Bayesian Personalized Ranking (BPR):

\[
\boxed{
\mathcal L_{\mathrm{BPR}}
=-\frac{1}{N}\sum_i
\log\sigma(s(u_i,v_i^+)-s(u_i,v_i^-)).
}
\]

Loss này khuyến khích positive score cao hơn negative score của cùng nguồn node. Nó thường phù hợp recommendation/ranking, nhưng vẫn phụ thuộc chất lượng negative samples.

## 7. Các chiến lược negative sampling

### 7.1. Uniform sampling

Chọn ngẫu nhiên cặp node trong candidate universe, loại self-loop và positive edges đã biết.

Ưu điểm:

- Đơn giản, rẻ và dễ tái lập.
- Tạo baseline rõ ràng.
- Phủ rộng candidate space.

Hạn chế:

- Có thể tạo negative quá dễ, đặc biệt trong graph thưa.
- Phân phối không giống candidate thực tế khi truy vấn.
- Trong open-world graph, nhiều cặp “không có cạnh” có thể là positive chưa quan sát.

### 7.2. Degree-based sampling

Chọn node theo phân phối phụ thuộc degree, ví dụ ưu tiên node phổ biến:

\[
P(v)\propto(\deg(v)+\epsilon)^\alpha.
\]

Với \(\alpha=0\), gần uniform; \(\alpha>0\) ưu tiên high-degree nodes. Một cách khác dùng \(\alpha<0\) để tăng cơ hội node ít kết nối.

Degree-based negatives có thể mô phỏng candidate thực tế hơn trong mạng có phân phối degree lệch, nhưng phải tính degree từ graph context hợp lệ. Dùng degree tính trên toàn bộ graph có thể làm lộ held-out/future edges.

### 7.3. Hard negative sampling

Hard negatives là các cặp không positive nhưng có vẻ dễ bị mô hình nhầm:

- Node có embedding gần nhau.
- Node cùng neighborhood hoặc cùng loại.
- Candidate có score cao từ một model hiện tại.
- Negative được chọn từ cùng nhóm/category.

Hard negatives tạo tín hiệu học mạnh hơn nhưng có nguy cơ false negative cao. Một cạnh chưa quan sát có thể thực sự tồn tại; hard negative gần với positive càng cần kiểm tra nhãn.

### 7.4. In-batch negatives

Trong mini-batch các positive pairs, có thể dùng node đích của mẫu khác làm negative cho một source node. Cách này tiết kiệm chi phí tạo candidate riêng.

Nhưng phải kiểm tra:

- Cặp in-batch có trùng positive đã biết không.
- Candidate có cùng type/relation constraint không.
- Batch có nhiều node đích trùng lặp hay không.
- Cặp được xem là negative có thể là positive trong graph hay không.

Không mặc định mọi cặp lệch hàng trong batch đều là negative hợp lệ.

## 8. False negatives và open-world assumption

Một false negative là cặp được sampler gán nhãn âm nhưng thực tế có quan hệ positive. Đây là vấn đề lớn trong knowledge graph, social graph và recommendation vì dữ liệu thường không đầy đủ.

Nguyên nhân:

- Quan hệ tồn tại nhưng chưa được ghi nhận.
- Tương tác chưa xảy ra tại thời điểm snapshot nhưng xảy ra về sau.
- Dữ liệu bị thiếu do sampling, privacy hoặc pipeline ingestion.
- Một cặp hợp lệ bị gán âm chỉ vì không nằm trong edge list.

### 8.1. Closed-world và open-world

- **Closed-world:** các positive edges trong phạm vi benchmark được xem là đầy đủ; cặp không xuất hiện có thể dùng làm negative theo định nghĩa.
- **Open-world:** absence không chứng minh non-existence; negative labels cần nguồn xác nhận hoặc quy tắc lấy mẫu thận trọng.

Với open-world, nên gọi chúng là sampled negatives/unobserved pairs thay vì khẳng định chắc chắn không có quan hệ.

### 8.2. Loại positive edges đã biết

Trong benchmark tĩnh có danh sách positive edges đầy đủ, sampler có thể loại toàn bộ known positives ở mọi split khỏi negative pool để tránh một validation/test positive bị lấy nhầm làm training negative.

Đây là quy tắc lọc nhãn cho benchmark closed-world. Với temporal forecasting, không được dùng future positive edges để xây feature hoặc candidate sampler tại thời điểm quá khứ. Chỉ dùng thông tin đã có ở forecast origin; nếu protocol dùng filtered ranking với future positives, phải ghi rõ đây là metric filtering khi đánh giá chứ không phải thông tin đầu vào của mô hình.

### 8.3. Confidence-aware negatives

Nếu có nhãn âm đáng tin cậy (ví dụ thử nghiệm đã xác nhận không tương tác, hoặc candidate bị từ chối theo quy trình), có thể ưu tiên các negative đó. Nếu chỉ có unlabeled pairs, có thể:

- Giảm trọng số loss cho unlabeled negatives.
- Dùng positive-unlabeled learning.
- Bỏ các candidate nghi ngờ false negative.
- Báo sensitivity theo chiến lược negative sampling.

## 9. Sampling cho đồ thị có hướng, hai phía và nhiều relation

### 9.1. Directed graph

Với cạnh có hướng, negative candidate là cặp có thứ tự. Nếu \((u,v)\) là positive, không tự động coi \((v,u)\) là positive hoặc negative; phụ thuộc semantics. Loại self-loop nếu không hợp lệ.

### 9.2. Bipartite graph

Với user-item graph:

\[
u\in U,\qquad v\in I.
\]

Negative chỉ lấy từ \(U\times I\). Có thể sample item negatives cho mỗi user, hoặc user negatives cho mỗi item nếu bài toán yêu cầu. Cần loại item đã tương tác dương với user theo phạm vi thông tin hợp lệ.

### 9.3. Knowledge graph

Với triple \((h,r,t)\), negative sampling thường corrupt head hoặc tail:

\[
(h',r,t)\quad\text{hoặc}\quad(h,r,t').
\]

Candidate thay thế phải thỏa type/domain/range của relation. Uniform corruption có thể tạo negative quá dễ hoặc sai type; self-adversarial/hard negatives có thể cải thiện ranking nhưng tăng false negative risk.

### 9.4. Heterogeneous graph

Sampler phải tôn trọng node type và edge type. Một cạnh author-writes-paper không thể thay bằng author-author nếu schema không cho phép. Với relation-specific decoder, positive và negative phải cùng relation khi đánh giá một relation.

## 10. Leakage trong link prediction

Leakage xảy ra khi mô hình hoặc pipeline sử dụng thông tin mà lẽ ra chưa được biết tại thời điểm dự đoán.

### 10.1. Target edge còn trong message-passing graph

Đây là lỗi phổ biến nhất. Nếu đang dự đoán \((u,v)\) nhưng adjacency vẫn có cạnh đó, GNN có thể truyền thông tin trực tiếp giữa u và v. Decoder có thể học dấu hiệu gần như đáp án.

**Khắc phục:** tách supervision edges khỏi message-passing edges hoặc loại target edges của mini-batch khỏi adjacency trước khi tính embeddings.

### 10.2. Reverse-edge leakage

Với graph vô hướng lưu hai hướng, giữ \((v,u)\) trong context trong khi đánh giá \((u,v)\) là leakage. Split theo canonical undirected pair trước khi tạo reverse arcs.

### 10.3. Duplicate hoặc derived-edge leakage

Một cạnh có thể xuất hiện nhiều lần hoặc được biểu diễn qua:

- Duplicate records.
- Inverse relation.
- Edge feature được tạo từ target.
- Meta-path hoặc derived adjacency chứa lại target.

Cần kiểm tra tất cả bản sao/biểu diễn suy ra của cạnh, không chỉ một dòng edge list.

### 10.4. Feature leakage

Các feature như degree, common neighbors, PageRank, community ID hoặc node embeddings precomputed có thể chứa thông tin từ held-out edges. Phải tính chúng trên graph context hợp lệ cho từng split/forecast origin.

### 10.5. Temporal leakage

Không dùng:

- Cạnh xảy ra sau forecast origin.
- Node degree tính từ tương lai.
- Timestamp hoặc event count tổng hợp qua cả train/test.
- Node features được cập nhật sau thời điểm cần dự đoán.

Temporal leakage có thể tồn tại dù edge labels đã được split đúng.

## 11. PyTorch: chuẩn hóa và split cạnh vô hướng

Ví dụ sau giả định graph vô hướng, không có self-loop và mỗi cặp chỉ đại diện một quan hệ đơn. Nếu edge_index đang chứa cả hai chiều, hàm canonicalize sẽ gộp chúng trước khi chia.

~~~python
import torch


def canonicalize_undirected(edge_index):
    pairs = set()
    for u, v in edge_index.t().tolist():
        if u == v:
            continue
        pairs.add((min(u, v), max(u, v)))

    if not pairs:
        return torch.empty((2, 0), dtype=torch.long)

    ordered = sorted(pairs)
    return torch.tensor(ordered, dtype=torch.long).t().contiguous()


def split_undirected_edges(
    edge_index,
    val_ratio=0.1,
    test_ratio=0.1,
    seed=42,
):
    if val_ratio < 0 or test_ratio < 0:
        raise ValueError("split ratios không được âm")
    if val_ratio + test_ratio >= 1:
        raise ValueError("val_ratio + test_ratio phải nhỏ hơn 1")

    edges = canonicalize_undirected(edge_index)
    num_edges = edges.size(1)
    if num_edges < 3:
        raise ValueError("cần ít nhất 3 cạnh để tạo ba split")

    generator = torch.Generator().manual_seed(seed)
    permutation = torch.randperm(num_edges, generator=generator)
    num_test = round(num_edges * test_ratio)
    num_val = round(num_edges * val_ratio)
    num_train = num_edges - num_val - num_test

    if min(num_train, num_val, num_test) < 1:
        raise ValueError("mỗi split cần ít nhất một cạnh")

    shuffled = edges[:, permutation]
    train_pos = shuffled[:, :num_train]
    val_pos = shuffled[:, num_train:num_train + num_val]
    test_pos = shuffled[:, num_train + num_val:]
    return train_pos, val_pos, test_pos


def make_bidirectional(edge_pairs):
    # Chỉ gọi với edges đã được phép xuất hiện trong graph context.
    return torch.cat([edge_pairs, edge_pairs.flip(0)], dim=1)
~~~

Đây là random split tĩnh. Nó không bảo đảm graph còn liên thông, node nào cũng có train degree hoặc phù hợp với temporal/inductive benchmark. Với đồ thị lớn, có thể dùng split implementation của thư viện GNN nhưng phải kiểm tra semantics và tham số reverse-edge/disjoint-train tương ứng.

## 12. PyTorch: negative sampler có lọc positive edges

Hàm minh họa dưới đây dùng rejection sampling trên CPU, loại self-loop, duplicate negatives và các positive edges đã biết. Nó hỗ trợ cặp vô hướng hoặc có hướng.

~~~python
import torch


def sample_negative_edges(
    num_nodes,
    num_samples,
    forbidden_edges,
    undirected=True,
    seed=123,
    max_trials=None,
):
    if num_nodes < 2:
        raise ValueError("cần ít nhất hai node")
    if num_samples < 0:
        raise ValueError("num_samples không được âm")
    if forbidden_edges.ndim != 2 or forbidden_edges.size(0) != 2:
        raise ValueError("forbidden_edges phải có shape [2, E]")

    forbidden = set()
    for u, v in forbidden_edges.t().tolist():
        if not (0 <= u < num_nodes and 0 <= v < num_nodes):
            raise ValueError("forbidden edge chứa node ID ngoài miền")
        if u == v:
            continue
        key = (min(u, v), max(u, v)) if undirected else (u, v)
        forbidden.add(key)

    total_candidates = (
        num_nodes * (num_nodes - 1) // 2
        if undirected
        else num_nodes * (num_nodes - 1)
    )
    available = total_candidates - len(forbidden)
    if num_samples > available:
        raise ValueError("yêu cầu nhiều negatives hơn candidate hợp lệ")
    if num_samples == 0:
        return torch.empty((2, 0), dtype=torch.long)

    generator = torch.Generator().manual_seed(seed)
    negatives = set()
    trials = 0
    limit = max_trials or max(1000, num_samples * 100)

    while len(negatives) < num_samples and trials < limit:
        uv = torch.randint(
            0, num_nodes, (2,), generator=generator
        ).tolist()
        u, v = uv
        trials += 1

        if u == v:
            continue
        key = (min(u, v), max(u, v)) if undirected else (u, v)
        if key in forbidden or key in negatives:
            continue
        negatives.add(key)

    if len(negatives) < num_samples:
        raise RuntimeError(
            "không lấy đủ negatives; graph có thể quá dày hoặc max_trials quá nhỏ"
        )

    result = sorted(negatives)
    return torch.tensor(result, dtype=torch.long).t().contiguous()
~~~

Với benchmark tĩnh closed-world, forbidden_edges có thể chứa tất cả known positive edges ở mọi split để không lấy nhầm positive làm negative. Với bài toán temporal, chỉ truyền các cạnh được phép biết tại thời điểm sampling; không truy cập future positives. Rejection sampling bằng Python set phù hợp minh họa/graph nhỏ, không phải sampler tối ưu cho graph rất lớn hoặc graph gần đầy.

## 13. PyTorch Geometric: tách context và supervision

Ví dụ sau dùng GraphSAGE encoder và dot-product decoder. Phần quan trọng là encoder nhận context edges riêng, còn decoder chấm điểm positive/negative supervision pairs.

~~~python
import torch
import torch.nn.functional as F
from torch import nn
from torch_geometric.nn import SAGEConv


class GraphEncoder(nn.Module):
    def __init__(self, input_dim, hidden_dim, embedding_dim):
        super().__init__()
        self.conv1 = SAGEConv(input_dim, hidden_dim)
        self.conv2 = SAGEConv(hidden_dim, embedding_dim)

    def forward(self, x, context_edge_index):
        x = self.conv1(x, context_edge_index).relu()
        return self.conv2(x, context_edge_index)


def dot_edge_score(node_embeddings, edge_pairs):
    source, target = edge_pairs
    return (node_embeddings[source] * node_embeddings[target]).sum(dim=-1)


def link_prediction_loss(
    node_embeddings,
    positive_edges,
    negative_edges,
):
    positive_scores = dot_edge_score(node_embeddings, positive_edges)
    negative_scores = dot_edge_score(node_embeddings, negative_edges)

    positive_loss = F.binary_cross_entropy_with_logits(
        positive_scores, torch.ones_like(positive_scores)
    )
    negative_loss = F.binary_cross_entropy_with_logits(
        negative_scores, torch.zeros_like(negative_scores)
    )
    return positive_loss + negative_loss


# E_mp: message-passing edges; E_sup: disjoint positive supervision edges.
# E_known_positive: known positives dùng để lọc negative theo protocol.
context_edge_index = make_bidirectional(E_mp).to(x.device)
negative_edges = sample_negative_edges(
    num_nodes=x.size(0),
    num_samples=E_sup.size(1),
    forbidden_edges=E_known_positive,
    undirected=True,
).to(x.device)
positive_edges = E_sup.to(x.device)

encoder = GraphEncoder(
    input_dim=x.size(1),
    hidden_dim=128,
    embedding_dim=64,
)
optimizer = torch.optim.Adam(encoder.parameters(), lr=1e-3)

encoder.train()
optimizer.zero_grad(set_to_none=True)
z = encoder(x, context_edge_index)
loss = link_prediction_loss(z, positive_edges, negative_edges)
loss.backward()
optimizer.step()
~~~

Các biến E_mp, E_sup, E_known_positive và x là dữ liệu do pipeline chuẩn bị, không phải biến toàn cục của PyTorch. E_sup phải disjoint với context_edge_index. Với đồ thị có hướng, không gọi make_bidirectional và dùng sampler có hướng. Nếu dùng edge attributes, relation types hoặc heterogeneous graph, encoder/decoder và negative sampler cần mở rộng theo schema tương ứng.

## 14. Negative sampling trong evaluation

Có hai cách đánh giá phổ biến:

### 14.1. Binary classification với sampled negatives

Ghép positive edges và một tập negative edges cố định, sau đó đo:

- ROC-AUC: xác suất một positive được xếp score cao hơn một negative ngẫu nhiên.
- Average Precision (AP): chất lượng xếp hạng positive ở các ngưỡng.
- Precision, Recall, F1 tại threshold được chọn trên validation.

Kết quả phụ thuộc negative distribution và negative-to-positive ratio. Hai benchmark dùng sampler khác nhau có thể không so sánh trực tiếp được.

Accuracy dễ gây hiểu nhầm nếu số negative áp đảo hoặc threshold tùy tiện. Cần báo class ratio, candidate construction và cách chọn threshold.

### 14.2. Ranking evaluation

Với mỗi positive target, tạo candidate set gồm target và các corruptions/negative candidates rồi xếp hạng:

- MRR: trung bình reciprocal rank.
- Hits@K: tỷ lệ target nằm trong top K.
- NDCG@K: chất lượng thứ hạng có xét vị trí.

Trong filtered ranking, các known positive khác có thể bị loại khỏi candidate set để không phạt mô hình vì xếp một positive khác lên trên target. Phải định nghĩa rõ positive nào được filter và dùng cùng protocol giữa các mô hình.

### 14.3. Cố định evaluation negatives

Nếu mỗi epoch hoặc mỗi mô hình lấy negative khác nhau, độ khó đánh giá thay đổi và metric dao động. Nên:

1. Tạo validation/test candidate sets một lần bằng seed cố định.
2. Dùng cùng candidates cho mọi checkpoint/mô hình.
3. Lưu negative sampling distribution và candidate IDs.
4. Báo số candidates trên mỗi positive.

Nếu benchmark dùng full ranking trên toàn candidate universe, ghi rõ universe và filtering rules thay vì sampled negatives.

## 15. Temporal link prediction

Với interaction graph, mục tiêu thường là dự đoán cạnh xuất hiện trong khoảng tương lai:

\[
E_{\mathrm{future}}=
\{(u,v,t):t_0<t\le t_0+\Delta\}.
\]

Tại thời điểm \(t_0\):

- Graph context chỉ gồm edges có timestamp không muộn hơn \(t_0\).
- Node features chỉ chứa thông tin đã biết tại \(t_0\).
- Negative candidates phải hợp lệ tại \(t_0\).
- Các tương tác sau \(t_0\) không được dùng để tạo degree hoặc embedding đầu vào.

### 15.1. Temporal negatives

Negative sampling cần phản ánh câu hỏi dự báo:

- Dự đoán user có tương tác item trong 7 ngày tới?
- Dự đoán hai node có kết nối lần đầu?
- Dự đoán quan hệ có còn hoạt động hay không?

Nếu item chưa tồn tại ở \(t_0\), nó không nên là candidate. Nếu một user đã tương tác với item trước \(t_0\), có thể loại cặp đó khỏi candidate cho tác vụ “first interaction”, nhưng không nhất thiết loại nếu tác vụ dự đoán repeat purchase.

### 15.2. Repeated interactions

Với event graph, cùng một cặp node có thể tương tác nhiều lần. Cần xác định label là:

- Cạnh đã từng tồn tại.
- Event mới trong horizon.
- Số lần tương tác.
- Thời điểm tương tác kế tiếp.

Split theo cặp node có thể làm lộ cùng cặp ở train và test nếu mục tiêu là dự đoán event tương lai. Split theo thời gian và định nghĩa label theo horizon thường phù hợp hơn.

## 16. Checklist kiểm soát leakage

Trước khi train/evaluate, kiểm tra:

- Cạnh validation/test không có trong message-passing adjacency.
- Reverse arcs của cạnh held-out cũng đã bị loại.
- Duplicate và inverse relations được split nhất quán.
- Target supervision edges không xuất hiện trong encoder context ở bước train tương ứng.
- Degree/common-neighbor/PageRank và graph features chỉ tính trên context hợp lệ.
- Neighbor sampling và subgraph extraction dùng đúng graph split.
- Negative sampler loại self-loop và known positives theo protocol.
- Candidate universe tuân thủ node/relation types.
- Temporal features, node states và edge attributes không chứa thông tin sau forecast origin.
- Validation/test negatives cố định và có mô tả sampling distribution.
- Train/validation/test không bị trùng cặp theo semantics của bài toán.
- Inductive evaluation không vô tình dùng node labels/edges từ held-out nodes.

## 17. Bài tập tự kiểm tra

### Bài 1 — Canonicalize cạnh vô hướng

Một graph lưu các cạnh:

\[
(1,4),(4,1),(2,3),(3,2),(1,2).
\]

1. Sau canonicalization, còn bao nhiêu cạnh duy nhất?
2. Vì sao không được random split từng directed arc?
3. Sau khi split, khi nào mới tạo lại hai chiều cho message passing?

### Bài 2 — Message passing và supervision

Bạn dự đoán cạnh (u,v), nhưng cạnh này vẫn nằm trong adjacency đưa vào GraphSAGE.

1. Vì sao đây là leakage?
2. Phân biệt E_mp và E_sup.
3. Nêu một cách loại cạnh mục tiêu trong mini-batch training.

### Bài 3 — Negative ratio

Một batch có 200 positive edges và dùng negative ratio r=4.

1. Cần lấy bao nhiêu negative edges?
2. Nếu dùng BCE trung bình riêng positive và negative, hai nhóm đóng góp loss thế nào?
3. Vì sao ratio khác nhau có thể làm thay đổi class prior và kết quả AP?

### Bài 4 — False negatives

Một cặp user-item không có trong log tương tác hiện tại, nhưng user thực sự đã mua item ở một kênh chưa được đồng bộ.

1. Đây là loại lỗi gì?
2. Vì sao open-world graph dễ gặp trường hợp này?
3. Đề xuất hai cách giảm tác động của false negatives.

### Bài 5 — Temporal leakage

Bạn dự đoán tương tác ngày 10. Mô hình dùng degree của node được tính từ toàn bộ tháng, bao gồm các cạnh từ ngày 11 đến ngày 30.

1. Có leakage không?
2. Degree hợp lệ phải được tính trên phần dữ liệu nào?
3. Nếu dùng negative candidates, cần kiểm tra điều kiện tồn tại node vào ngày nào?

### Bài 6 — Candidate universe

Một graph user-item có 1.000 users và 5.000 items.

1. Candidate universe có bao nhiêu cặp nếu mọi user có thể ghép với mọi item?
2. Vì sao không sample user-user làm negative?
3. Nếu một item chưa được phát hành tại thời điểm dự báo, có nên đưa vào candidate không?

### Bài 7 — Ranking metrics

Một positive target có rank 1, positive khác rank 4 và một target rank 10.

1. Reciprocal rank của ba target lần lượt là bao nhiêu?
2. Hits@5 có giá trị nào trên ba target?
3. Vì sao cần cố định candidate negatives khi so sánh hai decoder?

### Bài 8 — Thiết kế benchmark

Thiết kế benchmark link prediction cho mạng citation vô hướng tĩnh.

1. Cách canonicalize và split cạnh?
2. Cách tạo message-passing graph và train supervision edges?
3. Negative sampler cần loại những cặp nào?
4. Chọn ít nhất ba metric và nêu các yếu tố cần giữ cố định.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Có 3 cạnh duy nhất: (1,4), (2,3), (1,2). Split từng arc có thể đưa (1,4) vào train và (4,1) vào test. Chỉ tạo reverse arcs sau khi đã split và chỉ từ context edges.

**Bài 2.** Encoder có thể nhìn trực tiếp liên kết cần dự đoán, khiến score không phản ánh khả năng suy luận. E_mp là graph encoder được phép nhìn; E_sup là positive labels dùng tính loss. Có thể tách một phần train positives thành disjoint supervision edges hoặc loại target edges của batch khỏi adjacency trước forward.

**Bài 3.** Có 800 negatives. Nếu BCE được mean riêng hai nhóm rồi cộng, positive và negative mỗi nhóm có trọng số trung bình tương đương. Ratio làm thay đổi phân phối candidate và class prior; AP phụ thuộc tập negative nên phải báo ratio/distribution.

**Bài 4.** Đây là false negative do dữ liệu thiếu. Open-world graph không đảm bảo absence là non-existence. Có thể đồng bộ thêm nguồn dữ liệu, dùng confirmed negatives, giảm trọng số unlabeled pairs hoặc dùng positive-unlabeled learning.

**Bài 5.** Có leakage vì degree chứa cạnh tương lai. Degree phải tính từ graph context có timestamp không muộn hơn ngày 10. Candidate chỉ gồm node đã tồn tại và đủ điều kiện tại forecast origin.

**Bài 6.** Có \(1.000\times5.000=5.000.000\) cặp. User-user sai schema user-item. Item chưa phát hành tại forecast time không phải candidate hợp lệ.

**Bài 7.** Reciprocal ranks: 1, 1/4, 1/10. Hits@5 trên ba target là 2/3. Candidate khác nhau làm độ khó ranking thay đổi, nên phải dùng cùng candidate sets.

**Bài 8.** Gộp hai hướng thành cặp canonical trước random split; tạo E_mp và E_sup disjoint; context chỉ chứa train message edges, held-out positives không xuất hiện kể cả reverse arc. Negative phải loại self-loop, duplicate và known positive theo closed-world protocol. Có thể báo ROC-AUC, AP, MRR, Hits@K; giữ cố định seed, split, candidate universe, negative ratio/distribution, encoder, feature preprocessing và evaluator.

</details>

## 18. Checklist trước khi báo cáo link prediction

- [ ] Đã xác định directed/undirected, simple/multigraph và semantics của repeated events.
- [ ] Candidate universe và relation/type constraints được định nghĩa.
- [ ] Undirected edges được canonicalize trước khi split.
- [ ] Temporal task dùng timestamp split thay vì random edge split.
- [ ] Message-passing context tách biệt với supervision edges.
- [ ] Held-out positives và reverse/duplicate/inverse edges không lọt vào context.
- [ ] Graph-derived features chỉ tính từ thông tin hợp lệ.
- [ ] Negative sampler loại self-loop, known positives và duplicates theo đúng protocol.
- [ ] Đã xem xét false negatives và open-world assumption.
- [ ] Validation/test candidate sets cố định và tái lập được.
- [ ] Đã ghi negative ratio, sampling distribution và candidate universe.
- [ ] Đã báo ROC-AUC/AP hoặc ranking metrics phù hợp, không chỉ accuracy.
- [ ] Temporal/inductive evaluation không dùng future node/edge information.
- [ ] Đã đo latency, memory và chi phí sampling trên workload thực tế.

**Kết luận:** Link prediction đáng tin cậy bắt đầu từ protocol dữ liệu đúng. Split cạnh phải giữ nguyên semantics của directed/undirected graph; message-passing edges phải tách khỏi supervision targets; negative sampling phải tuân thủ candidate universe và giảm false negatives. Kiểm tra reverse edges, duplicate, graph-derived features và timestamp là điều kiện cần trước khi tin vào ROC-AUC, AP hay ranking metrics. Một benchmark tốt phải công bố rõ split, context graph, negative distribution và cách đánh giá để kết quả có thể tái lập.
