# Neighbor sampling và học quy nạp với GraphSAGE

Trong đồ thị lớn, một nút có thể kết nối với hàng nghìn hoặc hàng triệu nút khác. Nếu mỗi lớp Graph Neural Network (GNN) tổng hợp toàn bộ hàng xóm, một mini-batch nhỏ vẫn có thể kéo theo một vùng đồ thị khổng lồ. **Neighbor sampling** giới hạn số hàng xóm được lấy ở mỗi hop để tạo computation graph nhỏ, giúp huấn luyện theo mini-batch.

**GraphSAGE** (Graph Sample and Aggregate) kết hợp neighbor sampling với hàm tổng hợp có tham số dùng chung. Thay vì học một embedding riêng cho từng nút, mô hình học cách tổng hợp đặc trưng của nút và lân cận. Vì vậy, khi có nút mới, GraphSAGE có thể tính embedding từ feature và neighborhood của nút đó mà không cần huấn luyện lại một embedding table cho toàn bộ graph. Đây là điểm cốt lõi của **inductive learning**.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài thuộc chương **Mạng đồ thị**, tập trung vào neighbor sampling, kiến trúc GraphSAGE, huấn luyện mini-batch và đánh giá khả năng tổng quát hóa sang nút hoặc đồ thị chưa thấy.

Sau bài học, người học có thể:

- Phân biệt transductive learning và inductive learning trong GNN.
- Giải thích phép aggregate của GraphSAGE và các lựa chọn mean, pooling, LSTM.
- Thiết kế fanout theo từng hop và ước lượng kích thước computation graph.
- Huấn luyện GraphSAGE theo mini-batch bằng PyTorch Geometric.
- Chỉ tính loss trên seed/target nodes, không tính trên các nút hàng xóm được lấy thêm.
- Tách dữ liệu và đồ thị để tránh leakage, tùy mục tiêu transductive hoặc inductive.
- Dùng GraphSAGE cho node classification, link prediction và embedding retrieval.
- Đánh giá quality, scalability, sampling variance và chi phí inference.

## 1. Vì sao cần neighbor sampling?

### 1.1. Message passing trên đồ thị

Đồ thị được biểu diễn:

\[
G=(V,E),
\]

trong đó \(V\) là tập nút, \(E\) là tập cạnh. Mỗi nút \(v\) có feature ban đầu \(\boldsymbol{x}_v\). Ở một lớp message passing, nút nhận thông tin từ các hàng xóm:

\[
\boldsymbol{h}_v^{(k)}
=\operatorname{UPDATE}^{(k)}
\left(
\boldsymbol{h}_v^{(k-1)},
\operatorname{AGG}^{(k)}
\left(\{\boldsymbol{h}_u^{(k-1)}:u\in\mathcal N(v)\}\right)
\right).
\]

Ở đây \(\mathcal N(v)\) là tập hàng xóm của \(v\), còn \(k\) là layer. Sau \(K\) lớp, embedding của \(v\) có thể phụ thuộc vào các nút cách \(v\) tối đa \(K\) hops.

### 1.2. Neighbor explosion

Giả sử mỗi nút có trung bình \(d\) hàng xóm. Khi mở rộng neighborhood theo nhiều hop, số nút có thể tăng gần theo cấp số nhân:

\[
1+d+d^2+\cdots+d^K.
\]

Với \(d=20\), \(K=3\), số lần xuất hiện nút theo cây mở rộng tối đa là:

\[
1+20+400+8000=8421.
\]

Đây là số lần xuất hiện trong cây neighborhood trước khi gộp các nút trùng lặp; số nút duy nhất có thể nhỏ hơn do các đường đi hội tụ. Dù vậy, full-neighborhood expansion rất tốn memory và compute.

### 1.3. Mini-batch vẫn có thể tạo subgraph quá lớn

Nếu batch có \(B\) seed nodes và mỗi seed lấy toàn bộ hàng xóm ở từng hop, các neighborhood chồng lấn có thể tạo một subgraph lớn. Batch size theo số seed vì vậy không phản ánh đầy đủ memory cần thiết. Cần kiểm soát cả fanout, số hop, degree distribution và số nút duy nhất sau sampling.

### 1.4. Neighbor sampling giải quyết điều gì?

Thay vì lấy toàn bộ \(\mathcal N(v)\), sampler chọn tối đa \(f_k\) hàng xóm ở hop \(k\). Với mỗi seed node:

1. Lấy hàng xóm ở hop gần nhất.
2. Mở rộng neighborhood của các nút vừa lấy theo fanout của hop kế tiếp.
3. Lặp đến số hop bằng số GNN layers.
4. Xây computation graph từ các nút/cạnh đã chọn.

Mô hình chỉ chạy message passing trên subgraph này trong mini-batch. Sampling có thể ngẫu nhiên, theo trọng số hoặc theo quy tắc có chủ đích.

### 1.5. Sơ đồ lấy neighborhood

~~~mermaid
flowchart TD
    S["Seed node v"] --> H1["Sample f1 neighbors"]
    H1 --> H2["For each sampled node, sample f2 neighbors"]
    H2 --> C["Build sampled computation graph"]
    C --> G1["GNN layer 1"]
    G1 --> G2["GNN layer 2"]
    G2 --> O["Embedding / prediction for seed v"]
~~~

Sampling chỉ xác định phần graph được đưa vào một lượt tính toán. Nó không thay thế aggregator hoặc objective huấn luyện.

## 2. Transductive và inductive learning

### 2.1. Transductive learning

Trong thiết lập transductive, toàn bộ graph có thể đã biết trong lúc huấn luyện, bao gồm topology của các nút train/validation/test. Mô hình học để dự đoán nhãn hoặc thuộc tính trên các nút đã có trong graph. Nhãn test không được dùng để tối ưu, nhưng feature và cạnh test có thể được phép sử dụng theo benchmark protocol.

Ví dụ: phân loại nút trong một citation network đã biết. Tập test gồm các nút trong cùng graph; mô hình có thể dùng cấu trúc kết nối của chúng trong message passing.

### 2.2. Inductive learning

Trong inductive learning, mô hình cần tổng quát hóa sang nút mới hoặc graph mới chưa tham gia quá trình huấn luyện. Thay vì học một vector riêng cho từng node ID, GraphSAGE học các hàm tổng hợp có tham số dùng chung:

\[
\boldsymbol{h}_v^{(k)}
=f_{\theta_k}\left(
\boldsymbol{h}_v^{(k-1)},
\operatorname{AGG}_{\theta_k}
\{\boldsymbol{h}_u^{(k-1)}:u\in\mathcal N(v)\}
\right).
\]

Khi một nút mới xuất hiện với feature và neighborhood, cùng các hàm \(f_{\theta_k}\) có thể tạo embedding cho nó. Không cần thêm một embedding parameter riêng cho node ID mới.

### 2.3. Điều kiện để inductive inference có ý nghĩa

Inductive không có nghĩa mô hình có thể dự đoán một nút hoàn toàn không có thông tin. Nút mới cần:

- Feature tương thích với schema dùng lúc train.
- Neighborhood hoặc tín hiệu đầu vào khác đủ để tạo representation.
- Graph inference không dùng nhãn test hoặc thông tin tương lai bị cấm.
- Phân phối feature/structure không lệch quá xa so với dữ liệu huấn luyện.

Nếu nút mới không có feature và không có cạnh, GraphSAGE không thể tự suy ra embedding có ý nghĩa chỉ từ node ID. Cần một fallback như default feature, content encoder hoặc mô hình khác.

### 2.4. Bảng so sánh

| Khía cạnh | Transductive | Inductive |
| --- | --- | --- |
| Graph test | Có thể đã biết topology khi train | Nút/graph mục tiêu chưa được dùng trong train theo protocol |
| Embedding theo node ID | Có thể dùng embedding table | Thường tính từ feature và neighborhood |
| Nút mới | Có thể cần retrain/thêm embedding | Có thể inference bằng aggregator đã học |
| Generalization target | Nút trong graph đã biết | Nút hoặc graph chưa thấy |
| Split thường gặp | Node split trong một graph | Temporal, node-disjoint hoặc graph-disjoint split |
| Leakage risk | Dùng nhãn test hoặc edge tương lai sai protocol | Lộ feature/edge/label của held-out entities |

### 2.5. Inductive không tự động đồng nghĩa với split graph-disjoint

Có nhiều mức đánh giá:

- **Unseen nodes in a shared graph:** node test mới nhưng có thể kết nối tới node train. Phải quy định cạnh test có được đưa vào inference graph không.
- **Unseen subgraphs:** giữ một số vùng graph hoàn toàn ngoài train.
- **Unseen graphs:** train trên một tập graph, test trên graph khác.
- **Temporal inductive:** dự đoán nút/cạnh mới ở thời điểm tương lai, chỉ dùng thông tin đã tồn tại tại thời điểm đó.

Tên gọi inductive chỉ có ý nghĩa khi mô tả rõ cái gì chưa thấy: node IDs, node features, edges, labels, graph instances hay timestamp.

## 3. Kiến trúc GraphSAGE

### 3.1. Ý tưởng Sample and Aggregate

GraphSAGE lấy một tập hàng xóm được sampling, tổng hợp representation của họ rồi kết hợp với representation của nút trung tâm. Các aggregator dùng chung tham số trên mọi nút:

\[
\boldsymbol{h}_{\mathcal N(v)}^{(k)}
=\operatorname{AGGREGATE}_k
\left(\{\boldsymbol{h}_u^{(k-1)}:u\in\mathcal N(v)\}\right),
\]

\[
\boldsymbol{h}_v^{(k)}
=\sigma\left(
W^{(k)}
\operatorname{CONCAT}
\left(\boldsymbol{h}_v^{(k-1)},
\boldsymbol{h}_{\mathcal N(v)}^{(k)}\right)
\right).
\]

Sau mỗi layer có thể áp dụng L2 normalization:

\[
\boldsymbol{h}_v^{(k)}
\leftarrow
\frac{\boldsymbol{h}_v^{(k)}}{\|\boldsymbol{h}_v^{(k)}\|_2}.
\]

L2 normalization là lựa chọn kiến trúc/triển khai, không phải bắt buộc trong mọi GraphSAGE model.

### 3.2. Mean aggregator

Mean aggregator lấy trung bình feature của các hàng xóm:

\[
\boldsymbol{h}_{\mathcal N(v)}^{(k)}
=\frac{1}{|\mathcal N(v)|}
\sum_{u\in\mathcal N(v)}
\boldsymbol{h}_u^{(k-1)}.
\]

Ưu điểm:

- Đơn giản, permutation-invariant.
- Chi phí thấp.
- Hoạt động tốt với neighborhood có kích thước thay đổi.

Giới hạn:

- Trung bình có thể làm mờ một neighbor quan trọng.
- Không giữ trực tiếp thứ tự hoặc cấu trúc chi tiết giữa các neighbors.
- Feature outlier có thể kéo lệch mean.

Nếu không có hàng xóm, cần quy định empty-neighborhood behavior (zero vector, learned vector hoặc chỉ dùng self representation).

### 3.3. Pooling aggregator

Pooling aggregator áp dụng một neural network dùng chung lên từng neighbor rồi lấy max theo từng chiều:

\[
\boldsymbol{h}_{\mathcal N(v)}^{(k)}
=\max_{u\in\mathcal N(v)}
\sigma\left(W_{\mathrm{pool}}^{(k)}
\boldsymbol{h}_u^{(k-1)}+\boldsymbol b\right).
\]

Max pooling giữ lại tín hiệu mạnh ở từng feature dimension. Nó có thể học các pattern phi tuyến trước khi aggregate và không phụ thuộc thứ tự hàng xóm.

### 3.4. LSTM aggregator

LSTM aggregator đưa các vector hàng xóm vào LSTM rồi dùng hidden state để tổng hợp. LSTM vốn phụ thuộc thứ tự, trong khi neighborhood của graph không có thứ tự tự nhiên. Một cách là shuffle hàng xóm trước khi đưa vào LSTM, nhưng điều đó làm kết quả có thể phụ thuộc sampling/order. Cần ghi rõ cách sắp xếp, shuffle và seed.

### 3.5. So sánh aggregator

| Aggregator | Permutation invariant? | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Mean | Có | Rẻ, ổn định, dễ mở rộng | Làm mờ neighbor quan trọng |
| Pooling + max | Có | Học pattern phi tuyến | Thêm MLP và có thể nhạy với outlier |
| LSTM | Không tự nhiên | Mô hình hóa chuỗi vector | Cần quy ước thứ tự/shuffle |

Không có aggregator tốt nhất cho mọi graph. Nên chọn bằng validation theo cấu trúc graph, feature quality, task và compute budget.

### 3.6. Hai cách kết hợp self và neighbor

GraphSAGE concat self representation với aggregated neighborhood, sau đó chiếu qua ma trận \(W\). Một số implementation (ví dụ `SAGEConv`) dùng riêng phép biến đổi cho root và neighbor:

\[
\boldsymbol h'_v=
W_{\mathrm{root}}\boldsymbol h_v+
W_{\mathrm{nbr}}\operatorname{AGG}(\{\boldsymbol h_u\}).
\]

Hai công thức có liên hệ nhưng parameterization khác nhau. Khi tái lập paper hoặc so framework, cần ghi aggregator và cách root transform.

## 4. Neighbor sampling theo nhiều hop

### 4.1. Fanout

Fanout \(f_k\) là số hàng xóm tối đa được lấy cho mỗi nút ở hop \(k\). Ví dụ fanout `[15, 10]` cho GNN hai lớp nghĩa là:

- Hop gần seed: lấy tối đa 15 hàng xóm.
- Hop xa hơn: với mỗi nút ở hop trước, lấy tối đa 10 hàng xóm.

Số thứ tự fanout cần theo convention của thư viện. Trong PyTorch Geometric `NeighborLoader`, phần tử đầu tiên ứng với hop gần seed nhất.

### 4.2. Ước lượng số nút trong computation tree

Với batch \(B\), fanout \([f_1,\ldots,f_K]\), số lần xuất hiện nút tối đa trong cây mở rộng:

\[
N_{\mathrm{tree}}
\leq B\left(
1+f_1+f_1f_2+\cdots+\prod_{k=1}^{K}f_k
\right).
\]

Ví dụ \(B=512\), fanout `[15, 10]`:

\[
N_{\mathrm{tree}}\leq512(1+15+150)=84\,992.
\]

Đây là upper bound theo số lần xuất hiện trước khi gộp nút trùng lặp; số node/edge thực tế có thể thấp hơn. Nhưng batch 512 seed vẫn có thể tạo computation graph gần 85 nghìn node appearances, do đó phải đo memory thực tế.

### 4.3. Fanout đồng đều và fanout giảm dần

Fanout lớn ở hop gần seed giữ nhiều ngữ cảnh trực tiếp; fanout lớn ở hop xa mở rộng receptive field nhưng làm graph phình nhanh. Một chiến lược thường dùng là fanout giảm dần theo hop, ví dụ `[15, 10]` hoặc `[10, 5]`. Đây là điểm khởi đầu cần benchmark, không phải quy tắc tối ưu.

### 4.4. Sampling không hoàn lại và degree thấp

Nếu node có degree nhỏ hơn fanout, sampler thường lấy toàn bộ neighbors có sẵn. Nếu degree lớn hơn fanout, lấy một subset theo policy. Cần biết sampler:

- Lấy có hoàn lại hay không.
- Có loại self-loop không.
- Có xét hướng cạnh không.
- Có dùng edge weights hay sampling probabilities không.
- Xử lý duplicate edges và multi-edges thế nào.

Các chi tiết này ảnh hưởng phân phối neighborhood và reproducibility.

### 4.5. Sampling có hoàn lại và không hoàn lại

Sampling không hoàn lại tránh lặp cùng neighbor trong một lần lấy, nhưng nếu fanout vượt degree thì chỉ có thể lấy toàn bộ neighbors. Sampling có hoàn lại có thể tạo duplicate neighbor appearances; khi aggregate, duplicate có thể làm neighbor đó có trọng số lớn hơn. Không nên giả định hai policy tương đương.

### 4.6. Hàng xóm có trọng số hoặc có thứ tự thời gian

Nếu cạnh có trọng số, có thể sampling theo xác suất tỉ lệ trọng số hoặc dùng trọng số trong aggregator. Nếu graph temporal, chỉ được lấy neighbors có timestamp hợp lệ tại thời điểm dự đoán. Uniform sampling từ toàn bộ graph có thể vô tình đưa cạnh tương lai vào computation graph.

### 4.7. Sampling nhiều tầng và computation graph

Ở layer đầu, cần representation của các node ở hop gần seed; để tính representation của chúng, cần neighbor ở hop kế tiếp. Vì vậy sampler thường mở rộng từ seed ra ngoài, trong khi forward message passing truyền thông tin từ hop xa vào gần seed. Hai hướng duyệt này ngược nhau; hiểu đúng sẽ tránh nhầm fanout order.

~~~mermaid
flowchart BT
    N2["Hop 2: sampled context"] --> N1["Hop 1: neighbors"]
    N1 --> S["Seed nodes"]
    S --> P["Prediction / loss"]
~~~

## 5. Sampling strategy và sai lệch

### 5.1. Uniform neighbor sampling

Uniform sampling chọn ngẫu nhiên tối đa \(f\) neighbors từ tập kề của mỗi nút. Nếu tập kề lớn và fanout đủ, mean của mẫu có thể ước lượng mean của toàn neighborhood:

\[
\widehat{\boldsymbol\mu}_v
=\frac{1}{f}\sum_{u\in S_f(v)}\boldsymbol h_u.
\]

Với sampling không hoàn lại, đây là sample mean; kỳ vọng bằng population mean nếu mọi neighbor có cơ hội được chọn như nhau. Phương sai giảm khi fanout tăng, nhưng chi phí cũng tăng.

### 5.2. Importance sampling

Nếu một số neighbors quan trọng hơn, có thể lấy mẫu theo xác suất \(q(u\mid v)\). Khi muốn ước lượng tổng không chệch, có thể dùng importance weights:

\[
\widehat{\sum_{u\in\mathcal N(v)}\boldsymbol h_u}
=\frac{1}{f}\sum_{u\in S_f(v)}
\frac{\boldsymbol h_u}{q(u\mid v)}
\]

với cách lấy mẫu có hoàn lại từ \(q\) và xác suất được chuẩn hóa. Với mean, còn phải chia theo degree phù hợp. Trong thực tế, nhiều sampler dùng weighted sampling như heuristic và không áp dụng correction đầy đủ; khi đó estimator có thể bị bias.

### 5.3. Sampling theo degree

Degree-based sampling có thể ưu tiên hubs hoặc giảm xác suất lấy hubs, tùy mục tiêu. Hubs thường có nhiều thông tin nhưng cũng có thể chi phối aggregation. Nếu ưu tiên node degree cao, embedding dễ bị thiên về các node phổ biến; nếu downweight quá mạnh, có thể bỏ mất context quan trọng.

### 5.4. Neighbor sampling và graph sampling

Neighbor sampling chọn neighbors quanh seed nodes để tính node representation. Graph sampling (ví dụ lấy một số subgraphs hoặc clusters) chọn các vùng graph làm mini-batch. Hai chiến lược khác nhau về cách hình thành batch:

- Neighbor sampling linh hoạt cho node-level prediction và graph lớn.
- Cluster/subgraph sampling có thể giữ được nhiều cạnh nội bộ, phù hợp khi muốn batch có cấu trúc liền mạch.

Không nên gọi mọi phương pháp lấy mini-batch trên graph là neighbor sampling.

### 5.5. Variance theo seed và fanout

Vì mỗi lần sampling có thể tạo subgraph khác, prediction có thể dao động. Đo:

- Validation metric qua nhiều sampling seeds.
- Mean/std số neighbors thực lấy.
- Số node/edge duy nhất mỗi batch.
- Variance embedding của cùng seed node qua nhiều lần sampling.
- Metric theo degree buckets.

Nếu variance lớn, tăng fanout, dùng deterministic sampling cho evaluation, hoặc lấy trung bình nhiều samples nếu latency cho phép.

### 5.6. Sampling và degree distribution lệch

Graph thường có heavy-tailed degree distribution. Cùng fanout \(f\), nút degree 5 sẽ lấy đủ 5 neighbors, còn nút degree 50.000 chỉ lấy một phần rất nhỏ. Do đó:

- Low-degree nodes có neighborhood gần đầy đủ.
- High-degree nodes có sampling variance cao hơn.
- Hubs có thể bị underrepresented hoặc oversampled tùy policy.

Nên báo metric theo degree quantiles để xác định model yếu ở nhóm nào.

## 6. Huấn luyện GraphSAGE theo mini-batch

### 6.1. Seed nodes và sampled context nodes

Một batch neighbor sampling có hai loại node:

- **Seed/input nodes:** các nút cần dự đoán và tính loss trong batch.
- **Context/neighbor nodes:** các nút được lấy thêm để cung cấp message passing.

Context nodes không tự động trở thành training examples của batch. Với node classification, loss thường chỉ tính trên seed nodes; nếu tính trên mọi sampled nodes, một node có thể bị lặp ở nhiều batch và nhãn validation/test có thể vô tình tham gia loss.

### 6.2. PyTorch Geometric NeighborLoader

PyTorch Geometric cung cấp `NeighborLoader` để lấy sampled computation graph. Một batch thường có:

- `batch.x`: features của các sampled nodes.
- `batch.edge_index`: cạnh trong sampled subgraph, dùng local node indices.
- `batch.n_id`: ánh xạ local node index về global node ID.
- `batch.batch_size`: số seed nodes ở đầu `batch.x`.
- `batch.y`: labels theo local node order nếu có.

Trong node classification, các seed nodes thường được đặt ở đầu batch; vì vậy có thể lấy `out[:batch.batch_size]` để tính loss/prediction. Cần xác minh semantics của loader/version đang dùng.

### 6.3. Ví dụ model GraphSAGE

~~~python
import torch
import torch.nn.functional as F
from torch_geometric.nn import SAGEConv


class GraphSAGE(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes,
                 num_layers=2, dropout=0.5):
        super().__init__()
        if num_layers < 1:
            raise ValueError("num_layers phải >= 1")

        self.dropout = dropout
        self.convs = torch.nn.ModuleList()
        if num_layers == 1:
            self.convs.append(SAGEConv(in_channels, num_classes))
        else:
            self.convs.append(SAGEConv(in_channels, hidden_channels))
            for _ in range(num_layers - 2):
                self.convs.append(
                    SAGEConv(hidden_channels, hidden_channels)
                )
            self.convs.append(SAGEConv(hidden_channels, num_classes))

    def forward(self, x, edge_index):
        for layer_index, conv in enumerate(self.convs):
            x = conv(x, edge_index)
            if layer_index < len(self.convs) - 1:
                x = F.relu(x)
                x = F.dropout(
                    x, p=self.dropout, training=self.training
                )
        return x
~~~

`SAGEConv` mặc định dùng mean aggregation trong PyG, nhưng aggregator có thể được cấu hình. Kiến trúc trên dùng logits ở layer cuối, nên không đặt softmax trong `forward`; `cross_entropy` nhận raw logits.

### 6.4. Tạo NeighborLoader

~~~python
from torch_geometric.loader import NeighborLoader

# data.x: [num_nodes, num_features]
# data.edge_index: [2, num_edges]
# data.y: [num_nodes]
# train_idx/val_idx: global node indices.
train_loader = NeighborLoader(
    data,
    input_nodes=train_idx,
    num_neighbors=[15, 10],
    batch_size=1024,
    shuffle=True,
)

val_loader = NeighborLoader(
    data,
    input_nodes=val_idx,
    num_neighbors=[15, 10],
    batch_size=1024,
    shuffle=False,
)
~~~

Đây là ví dụ **transductive node classification**: cả graph `data` được đưa vào loader, còn `input_nodes` chỉ xác định seed nodes dùng để tính loss/evaluation. Feature và edges của validation/test nodes có thể xuất hiện như context theo protocol này; labels của chúng không được dùng để tối ưu.

### 6.5. Training loop chỉ tính loss trên seed nodes

~~~python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = GraphSAGE(
    in_channels=data.num_features,
    hidden_channels=256,
    num_classes=num_classes,
    num_layers=2,
).to(device)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=5e-4)


def train_one_epoch(model, loader, optimizer, device):
    model.train()
    total_loss = 0.0
    total_seeds = 0

    for batch in loader:
        batch = batch.to(device)
        optimizer.zero_grad(set_to_none=True)
        logits = model(batch.x, batch.edge_index)

        seed_count = batch.batch_size
        seed_logits = logits[:seed_count]
        seed_labels = batch.y[:seed_count]
        loss = F.cross_entropy(seed_logits, seed_labels)
        loss.backward()
        optimizer.step()

        total_loss += float(loss.detach()) * seed_count
        total_seeds += seed_count

    return total_loss / max(total_seeds, 1)
~~~

Nếu task là multilabel classification, thay `cross_entropy` bằng loss phù hợp (ví dụ `BCEWithLogitsLoss`) và định nghĩa metric/threshold trên validation. Nếu có node mask hoặc label availability khác nhau, seed loss phải chỉ lấy các seed có label hợp lệ.

### 6.6. Validation loop

~~~python
@torch.no_grad()
def evaluate_seed_nodes(model, loader, device):
    model.eval()
    correct = 0
    total = 0
    for batch in loader:
        batch = batch.to(device)
        logits = model(batch.x, batch.edge_index)
        seed_count = batch.batch_size
        pred = logits[:seed_count].argmax(dim=-1)
        target = batch.y[:seed_count]
        correct += int((pred == target).sum())
        total += seed_count
    return correct / max(total, 1)
~~~

Loader validation phải dùng cùng protocol sampling có thể tái lập. Với metric nhạy với sampling, nên đánh giá nhiều seeds hoặc dùng fanout lớn hơn/đầy đủ neighborhood nếu feasible. Với imbalanced labels, accuracy không đủ; bổ sung macro-F1, per-class recall và confusion matrix.

### 6.7. Local indices và global node IDs

`batch.edge_index` tham chiếu các vị trí trong `batch.x`, không phải global node IDs. `batch.n_id[local_id]` cho biết local node tương ứng với node nào trong graph gốc. Khi lưu embedding hoặc ghép dự đoán về graph gốc, phải ánh xạ bằng `n_id`; không dùng local index như ID toàn cục.

### 6.8. Empty neighborhoods và self loops

Nút có degree bằng 0 vẫn có thể tạo embedding từ self/root transformation nếu layer hỗ trợ root weight. Không nhất thiết phải thêm self-loop thủ công; một số convolution đã kết hợp self representation riêng. Thêm self-loop trong khi layer cũng tự dùng root representation có thể đếm self information hai lần. Kiểm tra semantics của operator.

### 6.9. Cấu hình batch và fanout

Batch size, fanout và số layers tạo trade-off:

- Batch lớn giảm overhead optimizer nhưng tăng memory.
- Fanout lớn giảm sampling variance nhưng tăng compute.
- Nhiều layers tăng receptive field và neighbor explosion.
- Hidden dimension lớn tăng chi phí message passing.

Tune trên validation với peak memory, nodes/second, edges/second và quality. Không so sánh batch size đơn thuần khi fanout khác nhau.

## 7. Thiết kế split và tránh leakage

### 7.1. Split theo mục tiêu tổng quát hóa

Trước khi chia dữ liệu, hãy xác định câu hỏi đánh giá:

- Dự đoán nhãn nút chưa biết trong graph đã biết?
- Dự đoán nút mới kết nối vào graph hiện có?
- Tổng quát hóa sang graph hoàn toàn mới?
- Dự đoán sự kiện/cạnh trong tương lai?

Một split ngẫu nhiên theo node ID không tự động trả lời cả bốn câu hỏi. Cấu trúc graph và feature của các nút lân cận có thể tạo đường rò rỉ thông tin.

### 7.2. Transductive node split

Với transductive node classification, có thể giữ toàn bộ graph structure và feature trong graph, rồi chia node labels thành train/validation/test masks. Chỉ nhãn train được dùng để tính loss. Validation/test labels chỉ dùng đánh giá.

Protocol này cho phép message passing đi qua node validation/test vì topology được xem là đã biết. Đây không phải đánh giá inductive trên node/graph chưa thấy; cần ghi rõ khi báo cáo.

### 7.3. Inductive node split

Nếu mục tiêu là node mới, cần xác định thông tin nào của node test được phép biết tại thời điểm inference. Một protocol nghiêm ngặt có thể:

1. Tạo train graph từ các node/cạnh được phép quan sát trong training.
2. Huấn luyện model chỉ trên train graph và train labels.
3. Giữ held-out nodes cùng labels ngoài training.
4. Khi inference, thêm node mới và các cạnh hợp lệ của nó vào graph context.
5. Tính representation/prediction cho seed nodes mới bằng aggregator đã học.

Nếu test node được phép kết nối tới train nodes, các train nodes có thể làm context. Nếu bài toán cấm biết cạnh đó trước inference, không được thêm chúng vào test graph. Quy tắc phải phản ánh hệ thống thực.

### 7.4. Graph-disjoint split

Với graph classification hoặc transfer sang graph mới, chia theo graph instances: toàn bộ node/edge của một graph chỉ nằm trong một split. Không để cùng một graph bị tách thành nhiều subgraph ở train và test nếu mục tiêu là generalize sang graph mới.

Nếu nhiều graph đến từ cùng người dùng, tổ chức, bệnh nhân hoặc nguồn dữ liệu, có thể cần group split ở cấp cao hơn graph ID.

### 7.5. Temporal split

Trong temporal graph, mọi feature, edge và label phải có timestamp. Khi dự đoán tại thời điểm \(t\), chỉ dùng thông tin có timestamp không muộn hơn \(t\) (theo quy ước của task). Cạnh tương lai, aggregate degree tính trên toàn bộ timeline hoặc node feature cập nhật sau \(t\) đều có thể gây leakage.

### 7.6. Link prediction split

Với link prediction, cạnh positive dùng làm target không được còn trong message-passing graph của split tương ứng. Với graph vô hướng, nếu giữ cạnh \((u,v)\) dưới dạng reverse edge \((v,u)\), model vẫn nhìn thấy target. Phải loại cả hai hướng và các duplicate edges tương ứng.

Negative edges cần được sample theo protocol rõ ràng. Nếu negative sample vô tình là cạnh thật bị ẩn hoặc cạnh sẽ xuất hiện trong tương lai, cần định nghĩa xem đó là negative hợp lệ hay unknown.

### 7.7. Feature preprocessing và label leakage

Các bước sau chỉ được fit trên train (hoặc train context theo protocol đã định):

- Standardization/normalization có học mean và variance.
- Imputation giá trị thiếu.
- Feature selection và dimensionality reduction.
- Target encoding hoặc thống kê theo nhãn.
- Threshold và hyperparameter.

Không dùng nhãn validation/test để tạo node features. Nếu feature là aggregate từ labels của neighbors, cần out-of-fold hoặc temporal-safe construction để không tự đưa target label vào input.

### 7.8. Checklist leakage cho graph

- Cạnh test có được phép tồn tại trong train-time graph không?
- Có duplicate/reverse edges của target edges không?
- Node features có được tạo từ tương lai hoặc từ nhãn không?
- Các node thuộc cùng entity/session có bị chia qua nhiều split không?
- Sampling có vượt qua boundary của graph split không?
- Normalization/statistics có fit trên test nodes không?
- Negative sampling có phân biệt unknown và true negative không?

## 8. Inference trên node mới

### 8.1. Reuse aggregator đã học

Khi có node mới \(v^*\), GraphSAGE lấy feature \(\boldsymbol{x}_{v^*}\) và neighborhood hợp lệ của nó. Ở layer đầu, aggregate feature của neighbors; ở layer tiếp theo, aggregate representation của neighbors đã được cập nhật. Cùng weights đã học được dùng để tính:

\[
\boldsymbol h_{v^*}^{(K)}
=\operatorname{GraphSAGE}_{\theta}
\left(\boldsymbol{x}_{v^*},\mathcal N(v^*)\right).
\]

Không cần tối ưu một embedding parameter riêng cho ID của \(v^*\). Tuy nhiên, nếu model dùng node-ID embeddings như feature bổ sung, phần đó không tự tổng quát hóa sang ID chưa thấy.

### 8.2. Node mới kết nối tới train graph

Nếu node mới kết nối tới các node đã biết, những node này cung cấp context. Tùy inference protocol, có thể:

- Giữ representation của train nodes đã tính trước nếu graph và weights không đổi.
- Tính lại representation trên graph đã mở rộng nếu các node mới ảnh hưởng tới neighborhood của node cũ.
- Chỉ tính representation cho seed nodes mới bằng sampled subgraph để giảm chi phí.

Với GNN nhiều lớp, cache embeddings cần được invalidated khi features, edges, weights hoặc model parameters của neighborhood thay đổi.

### 8.3. Nút mới không có hàng xóm

Nếu \(\mathcal N(v^*)=\emptyset\), model chỉ có self feature/root transform nếu kiến trúc hỗ trợ. Nếu node cũng không có feature hữu ích, cần fallback: learned default feature, content encoder, metadata hoặc quy tắc nghiệp vụ. Không thể kỳ vọng neighbor aggregation tạo thông tin khi không có input.

### 8.4. Schema feature thay đổi

GraphSAGE yêu cầu chiều và ý nghĩa feature tương thích với lúc train. Nếu hệ thống mới thêm cột, đổi cách mã hóa category hoặc scale khác, cần version schema và áp dụng cùng preprocessing. Thay đổi feature schema có thể cần adapter hoặc retraining.

### 8.5. Inference trên graph mới hoàn toàn

Với graph instance mới, node features và topology của graph đó được đưa vào cùng aggregator. Vì weights dùng chung, model có thể xử lý node IDs chưa từng thấy. Tuy nhiên, graph mới có thể có degree distribution, feature distribution hoặc loại quan hệ khác; cần đo domain shift và calibration.

### 8.6. Inductive evaluation đúng cách

Để kiểm tra inductive capability:

- Train trên một graph hoặc tập node/graph đã định.
- Chọn validation/test nodes hoặc graphs chưa được dùng trong training theo protocol.
- Không đưa held-out labels vào message passing hoặc feature construction.
- Cho phép đúng loại context mà inference thật sẽ có.
- Báo metric theo node/graph mới và so với baseline không dùng graph.

Baseline feature-only (MLP) giúp xác định lợi ích thực sự đến từ graph neighborhood. Nếu GraphSAGE không vượt MLP, topology có thể ít thông tin hoặc sampling/aggregation chưa phù hợp.

## 9. Node classification và các tác vụ downstream

### 9.1. Node classification

Với node classification, GraphSAGE tạo embedding \(\boldsymbol h_v\) rồi dự đoán nhãn:

\[
\hat{\boldsymbol y}_v
=\operatorname{softmax}(W_c\boldsymbol h_v+\boldsymbol b_c).
\]

Loss thường là cross-entropy trên seed nodes có nhãn. Nếu graph có nhiều loại node, có thể cần task-specific heads hoặc heterogeneous GNN.

### 9.2. Link prediction

Với link prediction, GraphSAGE tạo embedding cho hai node \(u,v\), rồi dùng decoder dự đoán khả năng có cạnh:

\[
s(u,v)=\boldsymbol h_u^\top\boldsymbol h_v
\]

hoặc dùng MLP trên \([\boldsymbol h_u\Vert\boldsymbol h_v]\), Hadamard product hay các feature kết hợp khác. Loss binary classification có thể dùng positive edges và negative edges được sample.

### 9.3. Negative sampling

Một positive edge \((u,v)\) có thể ghép với negative pair \((u,v^-)\), trong đó \(v^-\) được sample theo policy. Negative sampling uniform, degree-based hoặc type-constrained tạo task khác nhau. Với graph chưa hoàn chỉnh, cặp không có cạnh quan sát được không nhất thiết là negative thật.

Train/validation/test edge splits phải tách target edges khỏi message-passing graph để tránh leakage. Với temporal link prediction, negative candidates cần hợp lệ tại thời điểm dự đoán.

### 9.4. GraphSAGE embeddings cho retrieval

Sau khi học embedding, có thể dùng cosine/dot product để tìm node tương tự, gợi ý sản phẩm, tìm tài khoản liên quan hoặc truy vấn entity. Cần xác định similarity có ý nghĩa gì và đo Recall@K/MRR/nDCG hoặc task metric phù hợp. Embedding gần nhau không nhất thiết là quan hệ cạnh trực tiếp.

### 9.5. Graph-level prediction

GraphSAGE ban đầu tập trung node representation; để dự đoán graph-level, cần readout/pooling trên các node:

\[
\boldsymbol h_G=\operatorname{READOUT}
\{\boldsymbol h_v:v\in V_G\}.
\]

Readout có thể là mean, sum, max hoặc attention pooling. Khi so sánh graph-level model, phải giữ quy tắc batching và readout nhất quán.

### 9.6. Baseline cần có

- Feature-only MLP: không dùng cạnh.
- Logistic regression/linear model trên node features.
- Simple neighborhood features (degree, mean neighbor features).
- GCN/GAT hoặc GNN khác cùng budget.
- Với link prediction: common neighbors, preferential attachment hoặc heuristic phù hợp.

Baseline feature-only đặc biệt quan trọng để chứng minh graph structure có đóng góp.

## 10. Scalability và vận hành trên graph lớn

### 10.1. Chi phí theo fanout và số layer

Với fanout cố định, số node appearances tăng theo tích fanout:

\[
O\left(B\sum_{k=0}^{K}\prod_{j=1}^{k}f_j\right),
\]

với tích rỗng ở \(k=0\) bằng 1. Chi phí message passing còn phụ thuộc hidden dimension, số cạnh sampled, số layers và operator. Fanout gấp đôi ở mọi hop có thể làm computation graph tăng nhanh hơn gấp đôi.

### 10.2. Memory

Memory gồm:

- Node features và hidden activations của sampled nodes.
- Sampled edge indices và edge features.
- Parameters, gradients và optimizer states.
- Temporary buffers của scatter/aggregate.
- Cached embeddings hoặc graph partitions nếu có.

Để giảm memory, có thể giảm batch size/fanout/hidden dimension, dùng mixed precision phù hợp, checkpoint activations hoặc sampling theo subgraph. Phải đo peak memory, không chỉ ước lượng số nodes.

### 10.3. Neighbor sampling CPU và GPU

Sampling có thể là bottleneck CPU nếu graph adjacency lớn, random access nhiều và batch cần mở rộng nhiều hop. GPU sampling có thể giảm thời gian chuyển dữ liệu nhưng phụ thuộc graph representation và backend. Cần profiling riêng:

- Sampling latency.
- Data transfer CPU–GPU.
- Forward/backward time.
- Optimizer step.
- GPU utilization và memory.

Nếu GPU chờ sampler, tăng model size không giải quyết throughput; cần tối ưu input pipeline, cache adjacency hoặc sampler.

### 10.4. Cache và prefetch

Có thể cache:

- Node features thường dùng.
- Adjacency lists hoặc compressed sparse representation.
- Sampled subgraphs lặp lại.
- Embeddings của các node context ít thay đổi.

Cache phải được invalidated khi graph/features/model thay đổi. Với random sampling, cache embedding của context node chỉ hợp lệ nếu neighborhood và sampling semantics tương ứng được giữ cố định.

### 10.5. Distributed training

Graph lớn có thể phân vùng node/edge qua nhiều workers. Khi một batch lấy neighbors ở partition khác, cần remote feature/embedding fetch và communication. Hiệu năng phụ thuộc:

- Partition quality và số cross-partition edges.
- Remote sampling/fetch latency.
- Replication/caching policy.
- Synchronization và load imbalance.

Một partition graph có số node cân bằng chưa chắc có chi phí cân bằng nếu degree distribution hoặc cross-partition traffic khác nhau. Nên đo bytes/worker, remote neighbor ratio và tail latency.

### 10.6. Fanout tuning theo latency budget

Một quy trình thực tế:

1. Chọn baseline fanout nhỏ để xác nhận pipeline.
2. Tăng fanout ở hop gần seed, đo quality và latency.
3. Tăng/giảm fanout hop xa, đo thêm marginal gain.
4. Giữ cấu hình nằm trong memory/latency budget.
5. Lặp evaluation với nhiều sampling seeds.

Có thể dùng fanout khác nhau theo layer hoặc node degree, nhưng policy adaptive cần được ghi lại và kiểm tra fairness/variance.

### 10.7. Full-neighbor inference và sampled inference

Nếu graph đủ nhỏ, inference có thể dùng toàn bộ neighborhood để giảm variance. Với graph lớn, inference tiếp tục dùng neighbor sampling. Nếu train dùng fanout nhỏ còn inference dùng full neighbors, phân phối aggregate có thể khác; cần kiểm tra quality và calibration. Có thể train với fanout lớn hơn hoặc đánh giá nhiều sampling passes.

## 11. Đánh giá mô hình GraphSAGE

### 11.1. Node classification metrics

Chọn metric theo nhãn và mục tiêu:

- Accuracy cho lớp tương đối cân bằng.
- Macro-F1 khi các lớp có support khác nhau.
- Micro-F1/weighted-F1 theo quy ước multi-class/multi-label.
- ROC-AUC/PR-AUC khi đánh giá score nhị phân hoặc multi-label.
- Per-class precision/recall và confusion matrix để phân tích lỗi.

Với imbalanced node labels, chỉ báo accuracy có thể che giấu việc model bỏ qua lớp hiếm. Nếu node thuộc nhiều nhãn, dùng multilabel metrics và threshold được chọn trên validation.

### 11.2. Link prediction metrics

Các metric thường dùng:

- ROC-AUC: khả năng xếp positive cao hơn negative.
- Average Precision (AP): tổng hợp precision–recall theo thứ hạng.
- Hits@K: tỷ lệ positive edge được xếp trong top-K candidates.
- MRR: reciprocal rank của positive target trong candidate set.

Kết quả phụ thuộc negative sampling distribution và candidate set. Phải ghi số negatives/positive, sampling policy, edge split và liệu evaluation dùng filtered setting hay không.

### 11.3. Inductive generalization metrics

Không chỉ báo một điểm số gộp. Nên tách:

- Node/graph IDs chưa thấy.
- Degree buckets của node mới.
- Feature missingness và feature quality.
- Domain/source/time.
- Nodes có/không có kết nối tới train graph.
- Graph size và density.

Điều này cho biết model tổng quát hóa nhờ feature, neighbor context hay chỉ hoạt động tốt ở một nhóm graph.

### 11.4. So sánh với feature-only baseline

Để đo lợi ích của graph structure, so GraphSAGE với MLP dùng cùng node features và split. Nếu GraphSAGE tốt hơn, topology/neighborhood có tín hiệu bổ sung. Nếu không, có thể:

- Feature đã đủ mạnh.
- Cạnh nhiễu hoặc không liên quan task.
- Sampling fanout chưa phù hợp.
- Aggregator làm mất tín hiệu quan trọng.
- Split inductive quá khác phân phối train.

### 11.5. Đánh giá nhiều sampling seeds

Với stochastic neighbor sampling, một lần evaluate có thể không đại diện. Chạy \(R\) sampling seeds và báo:

\[
\bar m=\frac{1}{R}\sum_{r=1}^{R}m_r,
\qquad
s=\sqrt{\frac{1}{R-1}\sum_{r=1}^{R}(m_r-\bar m)^2}.
\]

Nếu sampler deterministic trong validation, vẫn nên kiểm tra độ nhạy bằng nhiều seed hoặc fanout khác nhau ở giai đoạn development. Không chọn seed tốt nhất rồi báo như kết quả đại diện.

### 11.6. Calibration và threshold

Với classification/link prediction, threshold 0.5 không phải lúc nào cũng phù hợp. Chọn threshold trên validation theo precision/recall hoặc chi phí false positive/false negative. Nếu graph mới có class prior khác, calibration có thể lệch; báo reliability hoặc per-group metrics khi quyết định có tác động lớn.

### 11.7. Runtime metrics

Đo cả:

- Training time/epoch và total wall-clock.
- Seed nodes/second, sampled nodes/second, edges/second.
- Sampling/feature-fetch latency.
- Inference latency p50/p95/p99.
- Peak CPU/GPU memory.
- Graph storage/index size.

So sánh quality cùng compute budget; một model có accuracy cao hơn nhưng latency vượt giới hạn có thể không dùng được.

## 12. Heterogeneous graph, edge features và temporal graph

### 12.1. Heterogeneous graph

Trong heterogeneous graph, có nhiều node types và edge/relation types, ví dụ user–item, author–paper, drug–target. Neighborhood có thể được tách theo relation:

\[
\mathcal N_r(v)=\{u:(u,v)\in E_r\}.
\]

Có thể sampling fanout riêng cho từng relation và dùng aggregator riêng hoặc relation-aware transformation. Không nên gộp mọi loại neighbor vào cùng mean nếu semantics khác nhau rõ rệt.

### 12.2. Heterogeneous sampling

Khi có nhiều edge types, cấu hình sampler cần quy định:

- Fanout theo relation và hop.
- Hướng cạnh (incoming/outgoing).
- Node type có được phép xuất hiện ở hop nào.
- Cách xử lý relation không có neighbor.
- Cách normalize khi số neighbor mỗi relation khác nhau.

Nếu một relation rất phổ biến, nó có thể chi phối representation. Báo load/số neighbor và metric theo relation.

### 12.3. Edge features

GraphSAGE cơ bản aggregate node embeddings. Nếu cạnh có thông tin như thời gian, trọng số, loại quan hệ hoặc khoảng cách, cần mở rộng message function:

\[
\boldsymbol m_{u\to v}
=\phi(\boldsymbol h_u,\boldsymbol e_{uv}),
\qquad
\boldsymbol h_v'=
\psi(\boldsymbol h_v,\operatorname{AGG}\{\boldsymbol m_{u\to v}\}).
\]

Không phải mọi implementation `SAGEConv` đều dùng edge attributes. Nếu task phụ thuộc edge features, cần chọn operator hỗ trợ hoặc tự định nghĩa message passing.

### 12.4. Temporal neighbor sampling

Trong temporal graph, một edge có timestamp \(t_{uv}\). Khi dự đoán tại \(t\), sampler chỉ được lấy events hợp lệ trước hoặc tại thời điểm đó, theo quy tắc task:

\[
\mathcal N_t(v)=\{u:(u,v,t_{uv})\in E,\ t_{uv}<t\}.
\]

Dùng neighbors tương lai làm context gây temporal leakage ngay cả khi không dùng future labels. Với temporal prediction, cần event-based split và time-aware sampler.

### 12.5. Heterophily

GraphSAGE mean aggregation thường hữu ích khi neighbors mang thông tin liên quan, nhưng graph heterophilous có thể nối các node khác nhãn. Khi đó mean neighbor features có thể làm representation của các lớp trộn lẫn. Nên đo label homophily, so feature-only baseline và thử relation/edge-aware hoặc heterophily-aware GNN.

### 12.6. Dynamic graph

Nếu graph thay đổi liên tục, embeddings có thể stale sau khi thêm/xóa node hoặc edge. Cần xác định:

- Khi nào recompute embedding của node bị ảnh hưởng.
- Có cache theo neighborhood version không.
- Cách xử lý node/edge deletion và quyền riêng tư.
- Sampling chỉ dùng graph snapshot phù hợp thời điểm.

GraphSAGE có thể inference node mới, nhưng không tự giải quyết bài toán cập nhật graph và cache invalidation.

## 13. Lỗi thường gặp và cách chẩn đoán

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Dùng full neighbors cho graph degree rất lớn | Neighbor explosion, OOM | Bắt đầu bằng fanout nhỏ và đo sampled graph size |
| Fanout order bị đảo | Receptive field khác dự kiến | Ghi rõ hop order theo loader/version |
| Tính loss trên mọi sampled nodes | Context nodes bị tính lặp, có thể dùng nhãn ngoài train | Chỉ lấy seed outputs theo `batch_size` |
| Dùng local IDs như global IDs | Ghép nhầm dự đoán/embedding | Ánh xạ qua `n_id` |
| Nhầm transductive với inductive | Kết quả tổng quát hóa bị diễn giải quá mức | Công bố node/edge/graph nào đã thấy lúc train |
| Để target edge trong message-passing graph | Link prediction leakage | Loại cả edge và reverse/duplicate edges |
| Temporal sampler lấy cạnh tương lai | Metric lạc quan giả | Dùng timestamp-aware sampling |
| Thêm self-loop trong khi operator đã dùng root transform | Self information bị đếm hai lần | Kiểm tra operator semantics |
| Bỏ qua node degree 0 | Empty aggregation/NaN | Quy định root-only hoặc fallback behavior |
| Chỉ dùng accuracy với class imbalance | Lớp hiếm bị bỏ qua | Macro-F1, per-class recall, PR-AUC |
| Fanout quá nhỏ | Sampling variance cao | Tăng fanout hoặc đánh giá nhiều seeds |
| Fanout quá lớn | Memory/latency tăng mạnh | Tune marginal quality gain theo hop |
| Không mask padding/features thiếu | Representation bị nhiễu | Kiểm tra preprocessing và mask |
| Fit scaler trên toàn graph có held-out nodes | Test distribution leakage | Fit preprocessing trên train context |
| Cache embedding không invalidated | Dùng representation stale | Version graph, features và model weights |
| Chỉ so GNN với GNN | Không biết graph structure có ích không | Thêm feature-only MLP và heuristic baseline |

### 13.1. Khi training loss giảm nhưng validation kém

Kiểm tra theo thứ tự:

1. Split có phù hợp mục tiêu transductive/inductive không?
2. Có leakage qua duplicate nodes, edges hoặc features không?
3. Label distribution train/validation có khác nhau không?
4. Feature schema, missing values và normalization có thống nhất không?
5. Fanout có đủ để giữ tín hiệu neighborhood không?
6. Aggregator có phù hợp homophily/heterophily không?
7. Model có overfit do hidden size, layers hoặc weight decay không?
8. Validation sampling có variance cao hoặc khác train policy không?

### 13.2. Khi memory tăng đột biến

Kiểm tra:

- Batch có seed nodes degree cao bất thường không?
- Fanout list có vượt số layers hoặc bị hiểu sai order không?
- Có duplicate edges hoặc duplicate sampled nodes không?
- Batch có bị nhân lên do distributed workers/prefetch không?
- Hidden dimension và số layers có vượt budget không?
- Có giữ computation graph/activations giữa các iteration không?

Log số seed nodes, sampled nodes, sampled edges và peak memory theo batch; trung bình epoch có thể che một batch cực đại.

### 13.3. Khi inductive performance suy giảm

So sánh train và held-out nodes theo feature distribution, degree, component membership, relation types và missingness. Chạy MLP feature-only baseline, neighbor-only baseline nếu hợp lý và ablation bỏ từng relation. Nếu GraphSAGE suy giảm mạnh chỉ trên isolated/low-degree nodes, cần xem root pathway và fallback.

## 14. Thiết kế thí nghiệm GraphSAGE

### 14.1. Baseline và protocol

Ghi:

- Graph snapshot/version, node/edge counts và directedness.
- Node feature schema, preprocessing và missing-value policy.
- Split protocol: transductive, node-inductive, graph-inductive hoặc temporal.
- Neighbor sampler, fanout theo hop, sampling replacement và direction.
- Aggregator, số layers, hidden dimension và normalization.
- Loss, optimizer, learning rate, weight decay và batch size.
- Evaluation sampling policy và random seeds.

### 14.2. Ablation theo giả thuyết

| Run | Thay đổi | Câu hỏi |
| --- | --- | --- |
| R0 | Feature-only MLP | Node features tự thân đạt mức nào? |
| R1 | GraphSAGE mean | Neighborhood có cải thiện kết quả không? |
| R2 | GraphSAGE pooling | Aggregator phi tuyến có giúp không? |
| R3 | Fanout thấp/cao | Quality tăng bao nhiêu theo compute? |
| R4 | 1/2/3 layers | Receptive field lớn hơn có hữu ích? |
| R5 | Transductive/inductive split | Khả năng generalize sang node mới ra sao? |
| R6 | Uniform/weighted sampling | Sampling policy ảnh hưởng thế nào? |

Chỉ thay một yếu tố chính trong mỗi ablation. Giữ split, feature preprocessing, seed protocol, optimizer budget và evaluation candidates cố định. Với R5, hai protocol trả lời hai câu hỏi khác nhau; không diễn giải như một ablation duy nhất nếu graph context cũng thay đổi.

### 14.3. Đo quality–cost trade-off

Với mỗi cấu hình, ghi:

- Accuracy/macro-F1 hoặc ROC-AUC/AP tùy task.
- Mean/std qua sampling seeds.
- Sampled nodes/edges mỗi batch.
- Training time/epoch và convergence steps.
- Peak memory và inference latency.
- Metric theo degree, domain và node freshness.

Có thể vẽ quality theo fanout hoặc latency để tìm điểm diminishing returns. Không chọn fanout chỉ theo validation score nếu latency/memory là ràng buộc triển khai.

### 14.4. Reproducibility

Lưu random seeds cho model initialization, data split và neighbor sampler. Ghi PyTorch/PyG versions, graph preprocessing, edge direction, fanout order, hardware và deterministic settings. Một seed model nhưng sampler ngẫu nhiên không được cố định vẫn có thể cho kết quả khác.

### 14.5. Statistical uncertainty

Với node-level metrics, nodes trong graph không độc lập vì neighborhood overlap. Bootstrap từng node độc lập có thể đánh giá thấp độ bất định. Khi có nhiều graphs hoặc groups, bootstrap theo graph/source/user group có thể phù hợp hơn. Báo số groups và cách tính confidence interval.

## 15. Bài tập thực hành và tự đối chiếu

Các graph và số liệu trong bài tập là giả định để luyện tư duy, không phải benchmark thực tế.

### Bài 1 — Neighbor explosion

Một batch có 128 seed nodes, GNN 3 lớp và fanout `[10, 5, 3]`.

1. Tính upper bound số node appearances trong computation tree trước khi gộp duplicates.
2. Vì sao số node duy nhất thực tế có thể nhỏ hơn?
3. Nêu hai cách giảm memory mà vẫn giữ receptive field nhiều hop.

### Bài 2 — Mean aggregator

Nút \(v\) có feature \([2,0]\). Hai neighbors có features \([0,2]\) và \([4,2]\).

1. Tính mean neighbor feature.
2. Nếu GraphSAGE concat self và mean neighbor, vector trước linear projection là gì?
3. Vì sao aggregator mean không giữ được danh tính/thứ tự neighbor?

### Bài 3 — Fanout

Với batch 256 và fanout `[15, 10]`, tính upper bound node appearances. Nếu giảm fanout thành `[10, 5]`, upper bound thay đổi bao nhiêu phần trăm?

### Bài 4 — Seed nodes và context nodes

Một sampled batch có 1.200 nodes, trong đó 128 nodes là seed nodes. Vì sao loss node classification thường chỉ tính trên 128 nodes? Điều gì có thể sai nếu tính loss trên cả 1.200 nodes?

### Bài 5 — Transductive hay inductive?

Bạn chia train/test labels trên cùng một citation graph. Trong lúc train, sampler vẫn có thể lấy feature và edges của test nodes, nhưng không lấy test labels. Đây là thiết lập nào? Nêu một protocol cần thay đổi nếu muốn đánh giá inductive trên node mới.

### Bài 6 — Link prediction leakage

Bạn giữ positive edge `(u, v)` trong `edge_index` để message passing, đồng thời dùng nó làm positive target trong link prediction. Vì sao metric có thể cao giả? Nếu graph vô hướng được lưu hai chiều, cần loại những cạnh nào?

### Bài 7 — Temporal leakage

Bạn dự đoán một edge tại thời điểm \(t\), nhưng tính degree feature bằng toàn bộ edge events tới thời điểm \(t+30\) ngày. Vì sao đây là leakage? Đề xuất cách tính feature đúng.

### Bài 8 — Inductive node không có neighbors

Một node mới có feature nhưng degree bằng 0. GraphSAGE có thể tạo embedding không? Nếu node không có feature hữu ích, đề xuất fallback.

### Bài 9 — Sampling variance

Validation macro-F1 của cùng một checkpoint qua 5 sampling seeds là `[0.78, 0.74, 0.77, 0.71, 0.75]`. Tính mean và nêu cách báo cáo kết quả. Có nên chỉ lấy 0.78 làm kết quả không?

### Bài 10 — Baseline

GraphSAGE đạt macro-F1 0.82, MLP feature-only đạt 0.81. Nêu ít nhất ba kiểm tra trước khi kết luận graph structure đem lại cải thiện có ý nghĩa.

### Bài 11 — Fanout và trade-off

Fanout `[5, 5]` đạt macro-F1 0.79 với p95 latency 12 ms; fanout `[20, 10]` đạt 0.81 với p95 latency 48 ms. Hệ thống có budget p95 tối đa 20 ms. Bạn chọn cấu hình nào và đề xuất bước thử tiếp theo?

### Bài 12 — Thiết kế inductive benchmark

Bạn có nhiều graph từ các tổ chức khác nhau và muốn đánh giá model trên tổ chức chưa thấy. Hãy thiết kế split, baseline và metrics; nêu cách ngăn leakage giữa các graph cùng nguồn.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** Upper bound \(=128(1+10+10\cdot5+10\cdot5\cdot3)=128(211)=\boxed{27\,008}\) node appearances. Số unique nodes nhỏ hơn do nhiều seed/neighborhood có thể cùng trỏ tới một node. Có thể giảm fanout ở hop xa, giảm batch size, dùng subgraph/cluster sampling hoặc cache context.

**Bài 2.** Mean neighbor \(=([0,2]+[4,2])/2=\boxed{[2,2]}\). Concatenate self và mean neighbor là \(\boxed{[2,0,2,2]}\). Mean là permutation-invariant và nén tập neighbors thành một vector, nên không giữ thứ tự hay danh tính riêng của từng neighbor.

**Bài 3.** `[15,10]`: \(256(1+15+150)=\boxed{42\,496}\). `[10,5]`: \(256(1+10+50)=\boxed{15\,616}\). Giảm \(26\,880/42\,496\approx\boxed{63.25\%}\) theo upper bound.

**Bài 4.** Seed nodes là các examples được chọn để tính objective trong batch. Context nodes chỉ cung cấp message passing; tính loss trên toàn bộ có thể lặp cùng node nhiều lần, làm thay đổi trọng số mẫu, hoặc vô tình đưa labels validation/test vào training nếu chúng xuất hiện như context.

**Bài 5.** Đây là transductive node classification vì test topology/features có thể được dùng trong train-time message passing, dù test labels không được dùng. Muốn inductive, phải giữ held-out nodes/graph ngoài training graph theo protocol và chỉ đưa các feature/edges được phép vào lúc inference.

**Bài 6.** Model có thể nhìn thấy target edge khi tạo embedding nên dự đoán cạnh trở nên tầm thường, metric bị leakage. Với graph vô hướng lưu hai hướng, loại cả `(u, v)` và `(v, u)` cùng duplicate copies trước message passing.

**Bài 7.** Degree feature dùng edge tương lai so với thời điểm dự đoán, nên mô hình được cung cấp thông tin chưa tồn tại tại \(t\). Tính degree từ snapshot chỉ chứa edges có timestamp hợp lệ trước hoặc tại \(t\), theo quy tắc task.

**Bài 8.** Có. Nếu layer có root/self transformation, representation có thể được tạo từ node feature dù neighborhood rỗng. Nếu feature cũng không có thông tin, dùng content encoder, metadata/default feature đã huấn luyện hoặc fallback nghiệp vụ; không thể suy ra embedding có nghĩa chỉ từ ID.

**Bài 9.** Mean \(=(0.78+0.74+0.77+0.71+0.75)/5=\boxed{0.75}\). Báo mean và standard deviation hoặc range cùng số seeds; không chọn riêng 0.78 vì đó là seed thuận lợi nhất.

**Bài 10.** Kiểm tra cùng split/preprocessing; nhiều random seeds và sampling seeds; confidence interval/paired comparison; kiểm tra metric theo degree/domain; đảm bảo không leakage; đo runtime và baseline mạnh hơn. Chênh 0.01 có thể nằm trong sampling variance.

**Bài 11.** Chọn `[5,5]` vì cấu hình kia vượt budget p95 20 ms. Thử fanout trung gian như `[10,5]`, đo thêm seeds và quality/latency; cũng có thể tối ưu sampler/cache trước khi tăng fanout.

**Bài 12.** Group split theo tổ chức: train/validation/test gồm các tổ chức khác nhau; nếu có nhiều graph từ một tổ chức, giữ cùng tổ chức trong một split. Baseline feature-only MLP và GraphSAGE; metrics macro-F1/ROC-AUC tùy task, mean/std qua seeds, per-organization metrics, latency/memory. Loại duplicate entities/edges và preprocessing fit chỉ trên train organizations.

</details>

## 16. Checklist triển khai GraphSAGE

- [ ] Đã định nghĩa mục tiêu transductive, node-inductive, graph-inductive hay temporal.
- [ ] Đã xác định feature schema và preprocessing chỉ fit trên train context.
- [ ] Đã kiểm tra hướng cạnh, self-loops, duplicate edges và node IDs.
- [ ] Fanout được ghi rõ theo hop và khớp số GNN layers.
- [ ] Đã ước lượng sampled nodes/edges và đo peak memory.
- [ ] Đã phân biệt seed nodes với context nodes.
- [ ] Node classification loss chỉ tính trên seed nodes có label train hợp lệ.
- [ ] Local node IDs được ánh xạ qua global IDs khi lưu kết quả.
- [ ] Đã kiểm tra empty neighborhoods và degree-zero nodes.
- [ ] Link prediction loại target edges và reverse/duplicate edges khỏi message-passing graph.
- [ ] Temporal sampling chỉ dùng feature/edges hợp lệ tại prediction time.
- [ ] Có feature-only baseline và baseline phù hợp với task.
- [ ] Đánh giá theo degree/domain/time và nhiều sampling seeds.
- [ ] Đã đo quality, latency, throughput, CPU/GPU memory.
- [ ] Cache được version và invalidated khi graph/features/model thay đổi.
- [ ] Lưu split, sampler config, seeds, library versions và checkpoint để tái lập.

**Kết luận:** GraphSAGE học hàm tổng hợp dùng chung thay vì lưu một embedding riêng cho từng node ID. Neighbor sampling giới hạn computation graph để huấn luyện mini-batch trên graph lớn; fanout quyết định trade-off giữa receptive field, sampling variance, memory và latency. Khả năng inductive đến từ việc tái sử dụng aggregator đã học trên node/graph mới có feature và neighborhood hợp lệ. Để đánh giá đúng, cần phân biệt transductive với inductive, tách seed và context nodes, ngăn leakage qua edges/features/time, và so sánh với feature-only baseline. GraphSAGE hiệu quả khi topology mang tín hiệu bổ sung và sampling policy phản ánh đúng cấu trúc cũng như điều kiện inference của hệ thống.

