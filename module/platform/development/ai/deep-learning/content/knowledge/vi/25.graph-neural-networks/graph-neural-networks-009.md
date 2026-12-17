# Batching nhiều đồ thị và xử lý đồ thị quy mô lớn

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho nhiều dạng dữ liệu, trong đó có đồ thị. Một bài toán graph learning có thể chứa hàng nghìn đồ thị nhỏ, mỗi đồ thị có số node và edge khác nhau; hoặc chỉ một đồ thị khổng lồ với hàng triệu node và hàng tỷ quan hệ. Hai trường hợp này đòi hỏi chiến lược tổ chức dữ liệu và huấn luyện khác nhau.

Với nhiều đồ thị nhỏ, cách phổ biến là **ghép thành hợp rời rạc** (*disjoint union batching*): nối feature của các node, dịch chỉ số edge của từng đồ thị và giữ thông tin graph ID. Mạng message passing có thể xử lý toàn bộ batch như một đồ thị gồm nhiều thành phần liên thông độc lập. Không cần padding mọi đồ thị về cùng số node.

Với một đồ thị lớn, ghép batch theo kiểu trên không giải quyết được vấn đề vì chỉ có một graph. Ta thường lấy mini-batch từ node, edge, neighborhood hoặc subgraph; dùng neighbor sampling, graph partitioning hay các phương pháp lấy mẫu khác để giới hạn bộ nhớ và phép tính.

**Nguyên tắc:** Phân biệt *batching nhiều graph độc lập* với *sampling một graph lớn*. Batching giải quyết số lượng graph trong batch; sampling giải quyết kích thước vùng lân cận cần tính toán từ một graph lớn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Biểu diễn hợp rời rạc của nhiều đồ thị và giải thích vì sao không có message passing giữa các graph trong batch.
2. Hiểu cách ghép `node features`, `edge_index`, `edge attributes` và `graph labels`.
3. Dùng PyTorch Geometric hoặc DGL để batch và tách nhiều đồ thị.
4. Chọn sparse representation phù hợp với cấu trúc graph.
5. Ước lượng chi phí bộ nhớ của dense adjacency, edge list và node features.
6. Phân biệt graph-level batching, node mini-batching, edge mini-batching và subgraph mini-batching.
7. Giải thích neighbor sampling, GraphSAINT và Cluster-GCN ở mức triển khai.
8. Nhận biết trade-off giữa fanout, receptive field, sampling bias và chi phí tính toán.
9. Tránh leakage khi huấn luyện node classification và link prediction.
10. Thiết kế pipeline xử lý đồ thị lớn có thể mở rộng và đánh giá công bằng.

## 1. Ôn lại cách biểu diễn đồ thị

Một đồ thị có thể viết:

\[
G=(V,E),
\]

trong đó \(V\) là tập node và \(E\) là tập edge. Gọi \(N=|V|\) và \(M=|E|\). Mỗi node có thể có feature:

\[
X\in\mathbb{R}^{N\times F},
\]

với \(F\) là số chiều feature. Edge có thể có thuộc tính, trọng số, loại quan hệ hoặc timestamp.

### 1.1. Edge list / COO

Với đồ thị có hướng, `edge_index` thường có shape \(2\times M\):

\[
\text{edge\_index}=
\begin{bmatrix}
u_1 & u_2 & \cdots & u_M\\
v_1 & v_2 & \cdots & v_M
\end{bmatrix},
\]

trong đó mỗi cột biểu diễn edge \(u_i\rightarrow v_i\). Trong PyTorch Geometric, đây là cách biểu diễn COO phổ biến. Chỉ số node thường bắt đầu từ 0.

Đồ thị vô hướng thường được biểu diễn bằng hai hướng edge \((u,v)\) và \((v,u)\) để message passing có thể truyền theo cả hai chiều. Vì vậy, số edge được lưu có thể gấp đôi số quan hệ vô hướng, chưa kể self-loop.

### 1.2. Sparse adjacency

Ma trận kề \(A\in\mathbb{R}^{N\times N}\) có:

\[
A_{uv}\ne0
\]

khi có edge từ \(u\) đến \(v\), tùy quy ước hàng/cột. Với graph thưa, phần lớn phần tử bằng 0; lưu ma trận dense sẽ lãng phí bộ nhớ.

Các sparse formats thường gặp:

- **COO:** lưu tọa độ hàng, cột và giá trị; thuận tiện tạo graph và ghép edge.
- **CSR:** lưu con trỏ đầu hàng, chỉ số cột và giá trị; hữu ích khi duyệt các neighbor theo hàng.
- **CSC:** dạng nén theo cột; hữu ích cho một số kiểu truy cập theo cột.
- **Block sparse:** tận dụng cấu trúc block khi graph hoặc feature có nhóm cấu trúc.

Lựa chọn format phụ thuộc kernel, thư viện, hướng message passing và thao tác cần tối ưu. Không phải mọi sparse format đều hỗ trợ cùng tập phép toán hoặc có hiệu năng giống nhau trên CPU/GPU.

## 2. Batching nhiều đồ thị bằng hợp rời rạc

Giả sử có \(B\) đồ thị độc lập:

\[
G_1,G_2,\ldots,G_B,
\]

với \(N_i\) node và \(M_i\) edge. Hợp rời rạc của chúng có:

\[
N_{\text{batch}}=\sum_{i=1}^{B}N_i,
\qquad
M_{\text{batch}}=\sum_{i=1}^{B}M_i.
\]

Ta nối các node features theo chiều node và nối edge lists sau khi cộng offset cho node IDs của mỗi graph. Graph thứ \(i\) bắt đầu tại offset:

\[
o_i=\sum_{j=1}^{i-1}N_j.
\]

Với edge \((u,v)\) thuộc graph \(G_i\), chỉ số trong batch trở thành:

\[
(u+o_i,\;v+o_i).
\]

Như vậy, node IDs của các graph không đè lên nhau. Không có edge nối hai graph khác nhau, nên batch adjacency có dạng block diagonal:

\[
A_{\text{batch}}=
\begin{bmatrix}
A_1&0&\cdots&0\\
0&A_2&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&A_B
\end{bmatrix}.
\]

### 2.1. Vì sao message passing không trộn graph?

Một lớp message passing tổng quát có dạng:

\[
h_v^{(l+1)}
=\operatorname{UPDATE}\left(
h_v^{(l)},
\operatorname{AGGREGATE}
\{h_u^{(l)}:u\in\mathcal{N}(v)\}
\right).
\]

Vì edge list không có kết nối xuyên graph, neighborhood của node \(v\) chỉ chứa node trong cùng graph ban đầu. Do đó, các phép aggregate theo cạnh không truyền thông tin giữa graph độc lập.

Một lưu ý: các phép chuẩn hóa hoặc pooling toàn batch có thể làm thống kê giữa graph tương tác. Ví dụ, BatchNorm tính mean/variance trên nhiều node của batch; điều này không tạo edge mới nhưng có thể khiến output của một graph phụ thuộc thống kê từ graph khác. Với graph-level tasks, GraphNorm hoặc normalization theo graph có thể phù hợp trong một số kiến trúc.

### 2.2. Graph ID và node pointer

Sau khi ghép, cần biết node nào thuộc graph nào:

- `batch` hoặc `graph_id`: vector độ dài tổng số node, chứa graph index của từng node.
- `ptr`: mảng offset bắt đầu/kết thúc node range của mỗi graph.
- `num_graphs`: số graph trong batch.

Graph ID hỗ trợ graph-level pooling, chẳng hạn global mean/sum/max pooling. `ptr` giúp khôi phục ranh giới các graph khi cần tách batch.

## 3. PyTorch Geometric: batch graph có kích thước khác nhau

Trong PyTorch Geometric (PyG), mỗi graph thường được lưu bằng `Data`. Các graph có thể có số node/edge khác nhau. `DataLoader` tự động ghép chúng thành một `Batch`.

### 3.1. Tạo graph và DataLoader

```python
import torch
from torch_geometric.data import Data
from torch_geometric.loader import DataLoader

graphs = [
    Data(
        x=torch.randn(4, 8),                 # 4 nodes, 8 features
        edge_index=torch.tensor([
            [0, 1, 2, 3],
            [1, 2, 3, 0],
        ]),
        y=torch.tensor([0]),                 # graph label
    ),
    Data(
        x=torch.randn(7, 8),                 # 7 nodes
        edge_index=torch.tensor([
            [0, 1, 2, 3, 4, 5],
            [1, 2, 3, 4, 5, 6],
        ]),
        y=torch.tensor([1]),
    ),
]

loader = DataLoader(
    graphs,
    batch_size=2,
    shuffle=True,
)

for batch in loader:
    print(batch.x.shape)
    print(batch.edge_index.shape)
    print(batch.batch)       # graph ID của từng node
    print(batch.ptr)         # ranh giới node của từng graph
    print(batch.num_graphs)
```

Trong batch ví dụ:

- `batch.x` có tổng \(4+7=11\) node.
- `batch.edge_index` có tổng \(4+6=10\) edge.
- Edge của graph thứ hai được tự động cộng offset 4.
- `batch.batch` cho biết mỗi node thuộc graph nào.
- `batch.ptr` thường là `[0, 4, 11]`, đánh dấu hai khoảng node.

Không cần pad graph 4 node thành 7 node. Cách ghép này tiết kiệm bộ nhớ và phù hợp với graph có kích thước biến thiên.

### 3.2. Graph classification và pooling

Với graph classification, GNN tạo embedding cho từng node rồi cần gộp embedding node thành embedding graph. Ví dụ:

\[
z_i=\operatorname{POOL}\{h_v:v\in V_i\}.
\]

Global mean pooling:

\[
z_i=\frac{1}{N_i}\sum_{v\in V_i}h_v.
\]

Ví dụ PyG:

```python
import torch
import torch.nn.functional as F
from torch_geometric.nn import GCNConv, global_mean_pool

class GraphClassifier(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes):
        super().__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, hidden_channels)
        self.head = torch.nn.Linear(hidden_channels, num_classes)

    def forward(self, x, edge_index, batch_index):
        x = F.relu(self.conv1(x, edge_index))
        x = F.relu(self.conv2(x, edge_index))
        graph_embedding = global_mean_pool(x, batch_index)
        return self.head(graph_embedding)

model = GraphClassifier(8, 32, 2)
for batch in loader:
    logits = model(batch.x, batch.edge_index, batch.batch)
    loss = F.cross_entropy(logits, batch.y.view(-1))
```

Pooling phải khớp với bài toán:

- **Sum pooling:** nhạy với số node, có thể giữ thông tin quy mô graph.
- **Mean pooling:** chuẩn hóa theo số node, thường ổn định hơn khi graph khác kích thước.
- **Max pooling:** giữ activation mạnh nhất theo từng chiều.
- **Attention/set pooling:** học trọng số hoặc phép tổng hợp phức tạp hơn.

Không dùng `batch.batch` như graph label. Đây là mapping từ node sang graph; label graph nằm trong `batch.y` nếu dataset được tạo đúng quy ước.

### 3.3. Edge attributes và custom attributes

Nếu graph có edge features, mỗi graph có `edge_attr` căn chỉnh theo cột của `edge_index`. DataLoader ghép các edge attributes theo cùng thứ tự edge. Cần kiểm tra các custom tensor có được concatenate theo đúng dimension hay không; một số thuộc tính index cần quy tắc tăng offset riêng.

Với custom field chứa node indices hoặc edge indices, PyG có cơ chế `__inc__` và `__cat_dim__` để điều chỉnh cách tăng offset và concatenate. Không nên mặc định mọi tensor trong `Data` đều là feature thông thường.

## 4. DGL: batch và unbatch

Deep Graph Library (DGL) cung cấp `dgl.batch` để ghép nhiều graph có cùng schema quan hệ thành một batched graph.

### 4.1. Ví dụ DGL

```python
import dgl
import torch

g1 = dgl.graph(
    (torch.tensor([0, 1, 2]), torch.tensor([1, 2, 0])),
    num_nodes=3,
)
g1.ndata["feat"] = torch.randn(3, 5)

g2 = dgl.graph(
    (torch.tensor([0, 2]), torch.tensor([2, 1])),
    num_nodes=4,
)
g2.ndata["feat"] = torch.randn(4, 5)

bg = dgl.batch([g1, g2])
print(bg.batch_size)
print(bg.batch_num_nodes())
print(bg.batch_num_edges())

parts = dgl.unbatch(bg)
```

DGL lưu thông tin số node/edge của từng graph trong batch. `dgl.unbatch` khôi phục danh sách graph thành phần. Feature node/edge được ghép theo thứ tự graph.

### 4.2. Điều kiện schema

Các graph đem batch cần có cấu trúc node/edge types tương thích. Với heterograph, metagraph (các canonical edge types) phải tương thích để batch có thể ghép các feature tương ứng. Nếu graph thiếu một loại node/edge hoặc feature schema không đồng nhất, cần chuẩn hóa schema trước.

## 5. Batching theo ngân sách node/edge

Nếu đặt `batch_size=32` graph, chi phí thực tế vẫn có thể dao động mạnh. Một batch gồm 32 graph nhỏ có thể rất nhẹ; 32 graph lớn có thể vượt bộ nhớ GPU.

Các lựa chọn:

- Batch theo số graph khi kích thước tương đối đồng đều.
- Giới hạn tổng node trong batch.
- Giới hạn tổng edge hoặc tổng node-edge budget.
- Bucket graph theo kích thước rồi shuffle trong bucket.
- Dùng gradient accumulation để đạt effective batch lớn mà không giữ tất cả graph trên GPU cùng lúc.

### 5.1. Vì sao node và edge budget quan trọng?

Với message passing sparse, chi phí thường phụ thuộc cả node, edge, feature dimension và số layer. Hai batch cùng 16 graph có thể có chi phí khác xa nếu một batch có số edge gấp 20 lần batch kia.

### 5.2. Kích thước batch và gradient

Nếu batch có số node/edge khác nhau, loss reduction ảnh hưởng cách mỗi graph đóng góp gradient:

- Mean trên mọi graph: mỗi graph có trọng số như nhau.
- Mean trên mọi node: graph lớn có trọng số lớn hơn.
- Weighted loss: có thể điều chỉnh theo mục tiêu hoặc class imbalance.

Hãy xác định đơn vị mẫu của task là graph, node hay edge. Với graph classification, thường tính loss trên mỗi graph rồi mean theo số graph; với node classification, loss tính trên seed/supervised nodes.

## 6. Bộ nhớ và độ phức tạp khi graph lớn

### 6.1. Dense adjacency và sparse edge list

Ma trận adjacency dense có \(N^2\) phần tử. Nếu mỗi phần tử dùng 4 byte (float32), bộ nhớ xấp xỉ:

\[
\text{Memory}_{\text{dense}}=4N^2\text{ bytes}.
\]

Trong khi đó, edge list COO lưu hai chỉ số cho mỗi edge. Nếu mỗi chỉ số là int64, phần index chiếm xấp xỉ:

\[
\text{Memory}_{\text{COO}}\approx 2M\times8=16M\text{ bytes},
\]

chưa tính edge weights/attributes, node features và metadata. Với graph thưa \(M\ll N^2\), sparse representation tiết kiệm đáng kể bộ nhớ.

### 6.2. Ví dụ ước lượng

Giả sử graph có một triệu node, mười triệu directed edges và mỗi node có 128 feature float32:

| Thành phần | Ước lượng |
|---|---:|
| Dense adjacency float32 | \(10^{12}\times4\) bytes, khoảng 4 TB |
| COO edge indices int64 | \(2\times10^7\times8\) bytes, khoảng 160 MB |
| Node features float32 | \(10^6\times128\times4\) bytes, khoảng 512 MB |

Con số này chưa gồm gradient, optimizer states, hidden activations, edge features và workspace của kernel. Vì vậy, chỉ nhìn kích thước file graph chưa đủ để dự đoán training có vừa GPU hay không.

### 6.3. Chi phí message passing

Với một layer sparse message passing đơn giản, chi phí thường phụ thuộc số node/edge và chiều feature. Một ước lượng phổ biến là:

\[
O(MF+NF^2),
\]

tùy kiến trúc, phép biến đổi feature và cách thực thi. Nếu layer thực hiện linear transform trên node trước rồi aggregate theo edge, hai phần chi phí có thể xuất hiện với hệ số và thứ tự khác nhau. GNN nhiều layer còn phải giữ activation để backpropagation.

Dense attention trên toàn bộ node có thể cần \(O(N^2)\) tương tác, trong khi neighborhood message passing sparse chỉ xét các edge đã có. Một số graph Transformer dùng sparse/approximate attention hoặc positional encodings để tránh ma trận tương tác dense toàn graph.

### 6.4. Những thứ thường chiếm bộ nhớ

- Node features gốc và embedding trung gian.
- Edge indices, edge weights và edge features.
- Activations qua từng layer để tính gradient.
- Gradient của parameters.
- Optimizer states, chẳng hạn hai moment buffers của Adam.
- Các neighborhood/subgraph được sampler tạo ra.
- Cache, pinned memory và dữ liệu truyền giữa CPU/GPU.

Khi OOM, hãy đo từng phần và giảm bottleneck tương ứng. Giảm batch size có thể giúp activation memory, nhưng không giải quyết được adjacency dense hoặc một node có degree cực lớn nếu sampler vẫn mở rộng toàn bộ neighborhood.

## 7. Khi nào batching, khi nào sampling?

| Dữ liệu và mục tiêu | Chiến lược thường dùng | Đơn vị loss |
|---|---|---|
| Nhiều molecule/protein graph nhỏ | Disjoint-union graph batching | Mỗi graph |
| Nhiều social network độc lập | Graph batching nếu từng graph vừa bộ nhớ | Mỗi graph hoặc node |
| Một social graph lớn, node classification | Neighbor sampling hoặc cluster/subgraph sampling | Seed nodes |
| Một graph lớn, link prediction | Edge mini-batches + neighborhood sampling | Positive/negative edges |
| Một knowledge graph lớn | Edge/triple mini-batches, partitioning và negative sampling | Triple/edge |
| Graph lớn cần embedding toàn bộ node | Layer-wise inference hoặc partitioned inference | Tùy task |

Batching nhiều graph độc lập không làm một graph lớn nhỏ đi. Nếu một graph có 100 triệu node, đóng gói nó thành một đối tượng graph duy nhất rồi đưa vào graph-level DataLoader vẫn cần xử lý gần như toàn bộ graph đó.

## 8. Neighbor sampling cho một graph lớn

Với node classification trên một graph lớn, full-batch GNN có thể cần tính embedding cho mọi node ở mỗi bước tối ưu. Neighbor sampling chỉ lấy một vùng lân cận giới hạn quanh các node đang được giám sát.

### 8.1. Seed nodes và sampled neighborhood

Mỗi mini-batch bắt đầu từ tập **seed nodes** (các node cần tính loss). Sampler mở rộng neighborhood theo số hop và fanout đã chọn. Với GNN \(L\) lớp, cần lấy đủ neighborhood để seed nodes nhận thông tin qua \(L\) bước message passing.

Ví dụ, fanout `[15, 10]` có thể lấy tối đa 15 neighbor ở hop thứ nhất và 10 neighbor ở hop thứ hai theo quy ước sampler của thư viện. Số node thực tế phụ thuộc số neighbor có sẵn và việc các node bị trùng giữa các neighborhood.

Nếu fanout cố định \(f\) cho mỗi hop và \(B\) seed nodes, số node có thể mở rộng theo cấp số nhân:

\[
B(1+f+f^2+\cdots+f^L).
\]

Đây là upper-bound thô khi không có overlap và degree đủ lớn. Trên graph thực, neighborhood overlap làm số node duy nhất nhỏ hơn; hub nodes có thể làm số edge vẫn rất lớn.

### 8.2. Fanout và receptive field

- Fanout lớn: nhiều neighbor hơn, tín hiệu neighborhood đầy đủ hơn nhưng tốn memory/compute.
- Fanout nhỏ: batch nhẹ hơn nhưng có thể bỏ sót neighbor quan trọng.
- Số hop lớn: receptive field rộng hơn nhưng neighborhood có thể bùng nổ và thông tin xa có thể bị nhiễu.
- Sampling theo trọng số/quan hệ: có thể ưu tiên edge có ý nghĩa, nhưng cần kiểm tra bias do sampling policy.

Không nên mặc định tăng fanout luôn cải thiện chất lượng. Với graph có hub, neighbor sampling ngẫu nhiên có thể lấy nhiều neighbor ít liên quan; có thể cần sampling theo edge weight, relation type, time window hoặc importance.

### 8.3. Ví dụ PyG NeighborLoader

```python
import torch
from torch_geometric.loader import NeighborLoader

# data là một graph lớn kiểu PyG Data.
# train_mask đánh dấu các node có label dùng để huấn luyện.
train_loader = NeighborLoader(
    data,
    input_nodes=data.train_mask,
    num_neighbors=[15, 10],  # fanout cho từng hop
    batch_size=1024,
    shuffle=True,
)

for batch in train_loader:
    batch = batch.to(device)
    optimizer.zero_grad()

    logits = model(batch.x, batch.edge_index)

    # Seed nodes được đặt ở đầu batch.
    seed_count = batch.batch_size
    loss = criterion(
        logits[:seed_count],
        batch.y[:seed_count],
    )
    loss.backward()
    optimizer.step()
```

Trong ví dụ:

- `input_nodes` chọn node train làm seed nodes.
- `num_neighbors` đặt fanout cho từng hop.
- `batch.batch_size` là số seed nodes trong mini-batch.
- `batch.n_id` ánh xạ node cục bộ trong sampled subgraph về node ID toàn graph.
- Chỉ tính loss trên seed nodes; neighbor nodes cung cấp context để message passing.

Tên field và chi tiết API có thể khác theo phiên bản PyG. Hãy kiểm tra version đang dùng và xác nhận thứ tự seed nodes trước khi cắt logits/labels. Với graph có hướng, cần chọn flow/subgraph semantics phù hợp để sampler lấy đúng incoming hoặc outgoing neighbors mà mô hình cần.

### 8.4. Sampling nhiều layer và layer order

Sampler thường mở rộng từ seed nodes theo hướng ngược với luồng message passing của model để đảm bảo các node nguồn cần thiết được lấy. Đừng suy luận chỉ từ thứ tự danh sách fanout; hãy đọc semantics của loader và kiểm tra một batch nhỏ bằng node IDs, edge directions và số node mỗi hop.

Với mô hình dùng cả incoming và outgoing edges, có edge types hoặc temporal edges, cần sampler hỗ trợ đúng loại neighborhood. Sampling sai hướng có thể khiến batch có đủ node nhưng thiếu các message mà layer cần.

### 8.5. Sampling bias và normalization

Neighbor sampling thay đổi phân phối neighborhood được quan sát. Một số phương pháp dùng importance weights hoặc correction để giảm bias của aggregate; một số mô hình được thiết kế để hoạt động tốt với sampled neighborhoods.

BatchNorm trên sampled nodes có thể có thống kê khác full graph. Với graph-level hoặc node-level training, cần cân nhắc GraphNorm, LayerNorm, normalization theo subgraph hoặc cách giữ thống kê phù hợp. Kết quả trên sampled training graph cần được đánh giá bằng protocol inference nhất quán.

## 9. Subgraph sampling và graph partitioning

Thay vì mở rộng neighborhood độc lập cho từng seed node, có thể lấy một subgraph lớn hơn làm mini-batch. Các phương pháp thường gặp có mục tiêu và cách lấy mẫu khác nhau.

### 9.1. GraphSAINT

GraphSAINT lấy mẫu subgraph từ graph gốc, chẳng hạn bằng random walk, node sampling hoặc edge sampling. GNN chạy trên subgraph được lấy mẫu và tính loss cho các node/edge có liên quan.

Ưu điểm:

- Tạo mini-batch có nhiều node và edge liên kết với nhau.
- Có thể tận dụng subgraph connectivity thay vì neighborhood rời rạc quanh từng seed.
- Có các normalization/correction terms để điều chỉnh sampling bias trong thiết kế phương pháp.

Hạn chế:

- Chất lượng và chi phí phụ thuộc sampling strategy.
- Subgraph size có thể dao động.
- Cần hiểu cách normalization weights được tính và áp dụng đúng cho loss/aggregate.

### 9.2. Cluster-GCN

Cluster-GCN phân hoạch graph thành các cluster, rồi lấy một hoặc nhiều cluster làm mini-batch. Vì các node trong cluster có nhiều edge nội bộ, message passing có thể tập trung vào một vùng tương đối liên kết.

Ưu điểm:

- Có thể giảm số edge phải xử lý mỗi bước.
- Dễ tái sử dụng partition qua nhiều epoch.
- Tận dụng locality khi graph có cộng đồng hoặc cluster rõ.

Hạn chế:

- Edge nối giữa các cluster có thể bị bỏ hoặc xử lý riêng, làm giảm context.
- Chất lượng phụ thuộc partition và cách ghép cluster.
- Nếu graph không có cấu trúc cluster phù hợp, lợi ích có thể nhỏ.

### 9.3. So sánh các cách lấy mini-batch

| Phương pháp | Đơn vị lấy mẫu | Điểm mạnh | Rủi ro/cần lưu ý |
|---|---|---|---|
| Neighbor sampling | Neighbor theo hop quanh seed | Kiểm soát fanout, phù hợp node tasks | Bias, receptive field và hub explosion |
| GraphSAINT | Subgraph ngẫu nhiên | Batch có cấu trúc kết nối nội bộ | Cần normalization/correction |
| Cluster-GCN | Cluster/partition | Tận dụng locality, tái dùng partition | Mất edge xuyên cluster |
| Random node batch | Node seed rồi lấy induced subgraph | Đơn giản | Subgraph có thể rời rạc, thiếu context |
| Edge batch | Edge được giám sát và context liên quan | Phù hợp link prediction | Phải kiểm soát edge leakage |

Không có phương pháp tốt nhất cho mọi graph. Hãy đo memory, throughput, convergence và task metric trên cùng split và cùng điều kiện inference.

## 10. Edge mini-batching và link prediction

Trong link prediction, đơn vị giám sát thường là edge hoặc triple. Một batch có thể chứa positive edges và negative edges; encoder GNN tạo node embeddings, sau đó decoder dự đoán khả năng tồn tại của từng quan hệ.

### 10.1. Positive và negative edges

Với positive edge \((u,v)\), negative sampling tạo cặp node không có edge quan sát được theo định nghĩa dataset. Negative edge không nhất thiết là quan hệ âm thật; có thể chỉ là cặp chưa được quan sát.

Các cách lấy negative:

- Uniform node-pair sampling.
- Corrupt một đầu của positive edge.
- Degree-aware hoặc type-constrained sampling.
- Hard negative sampling từ node có embedding gần nhau.

Với knowledge graph, negative phải tôn trọng relation types và entity types. Với graph vô hướng, cần xử lý cả hai hướng để tránh cặp reverse bị xem nhầm là negative.

### 10.2. Tránh edge leakage

Nếu một edge đang được dùng làm target để dự đoán vẫn nằm trong graph encoder, GNN có thể nhìn thấy chính quan hệ cần dự đoán. Khi đó metric bị lạc quan.

Protocol cần:

1. Chia positive edges thành train/validation/test theo quy tắc đã chọn.
2. Xây message-passing graph từ các edge được phép nhìn thấy ở giai đoạn đó.
3. Loại target edges khỏi encoder graph khi protocol yêu cầu dự đoán edge chưa quan sát.
4. Với graph vô hướng, loại cả reverse edge tương ứng.
5. Sinh negative edges không trùng positive edges và theo đúng ràng buộc loại node/relation.

Với temporal link prediction, chỉ dùng edge xuất hiện trước forecast/evaluation time. Không dùng quan hệ tương lai làm neighborhood context.

### 10.3. Edge batch không đồng nghĩa node batch

Trong edge mini-batching, batch chứa các cặp edge được chấm điểm; encoder vẫn cần neighborhood của các endpoint. Do đó thường kết hợp edge batch với neighbor/subgraph sampling để tạo context. Loss được tính trên positive/negative edges, không phải trên mọi node xuất hiện trong sampled subgraph.

## 11. Heterogeneous graphs và nhiều loại quan hệ

Một heterogeneous graph có nhiều node types và edge types. Ví dụ mạng tri thức có Person, Paper, Institution và các quan hệ authorship, citation, affiliation.

### 11.1. Batching nhiều heterographs

Khi ghép nhiều heterographs độc lập, cần thống nhất:

- Tập node types và feature schema.
- Canonical edge types và chiều quan hệ.
- Kiểu dữ liệu và số chiều feature tương ứng.
- Quy tắc offset node IDs riêng cho từng node type.

Nếu schema không đồng nhất, cần chuẩn hóa hoặc dùng loader hỗ trợ heterograph với quy ước rõ ràng. Không thể cộng một offset chung cho mọi node type nếu mỗi type có không gian ID riêng.

### 11.2. Sampling theo relation type

Với graph lớn nhiều quan hệ, fanout có thể được đặt riêng cho từng edge type. Một batch có thể bị lệch nếu một relation type có degree cao hơn nhiều. Cần theo dõi số node/edge mỗi type, cân nhắc sampling quotas và giữ đủ quan hệ quan trọng cho task.

## 12. Distributed graph training

Khi graph hoặc model vượt khả năng một máy, có thể phân hoạch dữ liệu và huấn luyện trên nhiều GPU/máy.

### 12.1. Graph partitioning

Partitioner chia node thành các partition để giảm số edge cắt ngang. Edge nối hai partition khác nhau là **cut edge**. Để message passing ở biên partition, hệ thống có thể cần:

- Ghost/halo nodes: bản sao node láng giềng ở partition khác.
- Exchange node embeddings giữa workers ở mỗi layer hoặc theo lịch.
- Partition-aware sampling để giảm remote neighbor access.
- Cache node features/embeddings thường dùng.

Partition tốt có thể giảm communication nhưng không nhất thiết cân bằng node/edge count. Cần cân bằng cả compute, memory và network traffic.

### 12.2. Data parallel và graph parallel

- **Data parallel:** mỗi worker xử lý mini-batch khác nhau, đồng bộ gradients của model parameters.
- **Graph/partition parallel:** graph được chia trên nhiều worker; workers trao đổi feature/embedding ở các biên để message passing đúng.
- **Hybrid:** kết hợp partitioning và data parallel khi dữ liệu đủ lớn.

All-reduce gradient không giải quyết mọi chi phí graph. Với graph partitioned, trao đổi node embeddings và remote neighbor features có thể là bottleneck chính.

### 12.3. Bottlenecks trong hệ phân tán

- Random neighbor access làm giảm locality.
- Network communication ở cut edges.
- Feature store/embedding cache bị truy cập ngẫu nhiên.
- Partition imbalance khiến một worker chậm hơn.
- Sampling và preprocessing CPU không theo kịp GPU.

Đo thời gian riêng cho sampling, host-to-device transfer, forward/backward, synchronization và checkpointing. Tối ưu phần chiếm nhiều thời gian nhất thay vì chỉ tăng số GPU.

## 13. Inference trên đồ thị lớn

Training và inference có yêu cầu bộ nhớ khác nhau. Khi inference không cần gradient, có thể xử lý từng layer hoặc từng partition để không giữ toàn bộ activation của mọi layer cùng lúc.

### 13.1. Layer-wise inference

Với một GNN nhiều lớp, có thể tính embedding cho toàn bộ node ở layer thứ nhất, lưu kết quả, rồi dùng embedding đó để tính layer tiếp theo. Cách này tránh phải giữ computational graph và activation của tất cả layer trong bộ nhớ GPU.

Một quy trình khái quát:

1. Đọc node features và adjacency theo batch/partition.
2. Tính output layer 1 cho từng node block, truy cập neighbor embeddings cần thiết.
3. Lưu embedding layer 1 vào CPU memory hoặc feature store.
4. Lặp lại cho các layer tiếp theo.
5. Tính prediction head và lưu kết quả.

Layer-wise inference có thể đọc nhiều node features/embeddings từ CPU hoặc storage; throughput phụ thuộc locality, caching và khả năng batch sparse operations.

### 13.2. Partitioned inference

Nếu graph được chia partition, mỗi worker có thể tính embedding cho node trong partition và đọc halo/ghost node embeddings từ partition lân cận. Cần đảm bảo embedding của layer trước đã sẵn sàng trước khi layer sau sử dụng.

Với graph thay đổi theo thời gian, inference có thể cần cập nhật một phần node/edge thay vì tính lại toàn graph. Incremental inference chỉ an toàn nếu xác định được vùng ảnh hưởng qua số lớp và cập nhật đúng mọi neighbor bị tác động.

### 13.3. Training sampler và inference graph

Không nhất thiết phải dùng cùng sampler ở training và inference:

- Training có thể dùng sampled neighborhoods để tiết kiệm memory.
- Inference có thể dùng toàn bộ neighborhood hoặc layer-wise full-neighbor aggregation nếu khả thi.
- Nếu inference cũng sample, cần đánh giá metric và độ ổn định theo sampling seeds.

Chênh lệch giữa sampled training và full-neighbor inference có thể làm thay đổi phân phối aggregate. Hãy kiểm tra validation bằng đúng inference protocol dự kiến triển khai.

## 14. Đánh giá và kiểm soát leakage

### 14.1. Transductive và inductive settings

**Transductive learning:** graph structure và feature của cả node train/validation/test có thể đã được biết trong quá trình huấn luyện; nhãn test bị giữ lại. Cần mô tả chính xác edge nào được dùng để message passing.

**Inductive learning:** mô hình cần tổng quát hóa sang graph hoặc node mới chưa xuất hiện trong training. Split nên tách theo graph, node cohort, thời gian hoặc nguồn dữ liệu tùy mục tiêu.

Không so sánh trực tiếp kết quả transductive với inductive nếu protocol khác nhau.

### 14.2. Node classification

Với node classification, cần ghi rõ:

- Train/validation/test masks hoặc cách chia node.
- Graph structure nào được phép dùng ở từng split.
- Neighbor sampler lấy node từ tập nào.
- Loss tính trên seed nodes nào.
- Có dùng feature hoặc relation được tạo sau thời điểm dự báo hay không.

Trong transductive benchmark, dùng cấu trúc graph của test nodes có thể được cho phép; nhưng label test không được đi vào loss, feature engineering hoặc sampling policy theo cách làm lộ đáp án.

### 14.3. Link prediction

Với link prediction, cần loại positive test edges khỏi message-passing graph theo protocol. Với graph vô hướng, phải loại cả hai chiều. Negative sampling phải tránh positive edges thật và giữ đúng ràng buộc domain.

### 14.4. Temporal graphs

Với temporal graph, edge/node events có timestamp. Tại thời điểm \(t\), sampler chỉ được lấy neighborhood đã tồn tại trước hoặc tại \(t\), tùy định nghĩa forecast. Nếu một cạnh xuất hiện sau thời điểm dự báo bị đưa vào neighborhood, đó là future leakage.

### 14.5. Metric theo task

| Task | Metric thường dùng | Lưu ý |
|---|---|---|
| Graph classification | Accuracy, macro-F1, AUROC | Cân nhắc class imbalance và graph size |
| Node classification | Accuracy, macro/micro-F1, AUROC | Báo theo split và nhóm degree |
| Link prediction | ROC-AUC, Average Precision, MRR, Hits@K | Negative sampling và candidate set ảnh hưởng mạnh |
| Node ranking/recommendation | Recall@K, nDCG, MRR | Candidate pool và temporal split phải rõ |
| Graph regression | MAE, RMSE, \(R^2\) | Chọn theo scale và chi phí sai số |

Với node tasks, nên phân tích metric theo degree, component, node type và mức độ phổ biến. Một mô hình có thể tốt trên hub nodes nhưng yếu trên node ít kết nối.

## 15. Tối ưu pipeline thực thi

### 15.1. Đo sampling và compute riêng

Một training loop có thể chậm vì sampler CPU, không phải vì GNN. Đo riêng:

- Thời gian lấy batch/subgraph.
- Thời gian đọc feature và edge indices.
- Thời gian copy CPU-to-GPU.
- Forward, backward và optimizer step.
- Synchronization và checkpoint.

Nếu sampler chậm, có thể thử caching, tăng worker, prefetch, partitioning hoặc tối ưu feature store. Tăng GPU count khi input pipeline không theo kịp có thể làm GPU idle nhiều hơn.

### 15.2. Cache node features và embeddings

Node features tĩnh có thể được cache ở CPU/GPU hoặc distributed feature store. Với graph có hub nodes thường xuyên xuất hiện, cache có thể giảm random reads. Tuy nhiên:

- Cần invalidation nếu feature thay đổi.
- Cần giới hạn dung lượng và đo cache hit rate.
- Phải đảm bảo cache không chứa feature tương lai trong temporal tasks.
- Embeddings phụ thuộc model parameters; sau optimizer update, embedding cache cũ có thể không còn hợp lệ.

### 15.3. Mixed precision và activation memory

BF16/FP16 có thể giảm memory và tăng throughput trên phần cứng hỗ trợ. Cần kiểm tra numerical stability của aggregation, normalization, loss và sparse kernels. Không phải mọi graph operation đều có hỗ trợ mixed precision tối ưu.

Gradient checkpointing có thể giảm activation memory bằng cách tính lại một số activation trong backward, đổi compute lấy memory. Kỹ thuật này hữu ích khi graph mini-batch vẫn quá lớn nhưng không giải quyết được graph structure hoặc feature tensors vượt bộ nhớ.

### 15.4. Reproducibility

Sampling ngẫu nhiên khiến mỗi epoch có thể nhìn thấy neighborhood khác nhau. Để tái lập:

- Ghi seed của Python, NumPy, PyTorch và sampler.
- Ghi version thư viện, graph preprocessing và partition.
- Ghi fanout, batch size, negative sampling policy và number of workers.
- Lưu split IDs hoặc cách tạo split.
- Báo số lần chạy và độ lệch giữa seeds.

Một số GPU sparse operations hoặc parallel sampling có thể không deterministic hoàn toàn. Nếu cần tái lập nghiêm ngặt, cần kiểm tra giới hạn deterministic của phiên bản thư viện và kernel.

## 16. Quy trình lựa chọn chiến lược batching và sampling

1. **Xác định đơn vị dữ liệu:** nhiều graph độc lập hay một graph lớn? Task ở graph, node hay edge level?
2. **Đo kích thước:** số graph, node, edge, degree distribution, feature dimensions, node/edge types.
3. **Chọn representation:** edge list COO, CSR/CSC hoặc sparse format được kernel hỗ trợ.
4. **Chọn batch strategy:** disjoint-union batching cho nhiều graph; neighbor/subgraph/edge sampling cho graph lớn.
5. **Đặt ngân sách:** node/edge budget, fanout, batch size, số hop và giới hạn memory.
6. **Xác định loss scope:** graph labels, seed nodes hay positive/negative edges.
7. **Kiểm tra leakage:** split graph/node/edge/time và loại target edges khỏi encoder graph khi cần.
8. **Chạy baseline:** full-batch trên graph nhỏ, naïve/simple model hoặc sampler baseline để có mốc so sánh.
9. **Profile pipeline:** sampler, feature loading, transfer, forward/backward và synchronization.
10. **Đánh giá:** metric đúng task, phân tích theo degree/graph size/node type và nhiều random seeds.
11. **Kiểm tra inference:** dùng đúng protocol dự kiến triển khai, gồm sampled hay full-neighbor inference.
12. **Ghi cấu hình:** thư viện/version, preprocessing, split, sampler, partition, hardware và memory peak.

### 16.1. Checklist trước khi chạy training

| Kiểm tra | Câu hỏi |
|---|---|
| Graph batch | Edge indices đã offset đúng chưa? Có edge nối nhầm graph không? |
| Graph labels | Số label có khớp số graph không? |
| Node tasks | Loss có chỉ tính trên seed/supervised nodes không? |
| Neighbor sampling | Số hop/fanout có khớp số layer và hướng edge không? |
| Link prediction | Target edges và reverse edges đã được loại khỏi encoder graph chưa? |
| Memory | Có đo peak memory của activations, sampler và features chưa? |
| Split | Có tách theo graph/node/time đúng mục tiêu không? |
| Evaluation | Train-time sampling và inference-time graph có khác nhau không? |

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Ghép edge indices mà không cộng offset | Edge của graph sau trỏ nhầm node graph trước | Dùng loader chuẩn hoặc cộng offset theo số node tích lũy |
| Tạo edge nối xuyên graph | Message passing trộn dữ liệu của graph độc lập | Kiểm tra graph ID ở hai đầu mọi edge |
| Dùng padding dày cho graph biến kích thước | Tốn memory và compute trên node giả | Dùng disjoint union và graph ID |
| Coi batch size là ngân sách compute cố định | Batch có graph lớn dễ OOM | Giới hạn node/edge budget và bucket theo size |
| Tính graph pooling mà quên graph ID | Gộp node của nhiều graph thành một embedding | Dùng batch vector/graph pointer đúng |
| Dùng full-batch cho graph quá lớn | OOM hoặc training không khả thi | Neighbor, subgraph, edge sampling hoặc partitioning |
| Fanout quá lớn | Neighborhood bùng nổ theo hop | Đặt fanout theo ngân sách và đo chất lượng |
| Fanout quá nhỏ | Bỏ sót neighbor quan trọng, tăng sampling bias | Thử fanout/importance sampling và kiểm tra validation |
| Chỉ tính loss trên mọi sampled nodes | Neighbor context bị coi nhầm là supervision | Chỉ tính loss trên seed/supervised nodes |
| Sampling sai hướng edge | Thiếu neighborhood mà layer cần | Kiểm tra flow và edge direction |
| Target edge vẫn nằm trong encoder graph | Link prediction leakage | Loại target và reverse edges theo protocol |
| Dùng edge tương lai trong temporal graph | Future leakage | Lọc neighborhood theo timestamp tại forecast origin |
| Dùng BatchNorm như thể thống kê độc lập từng graph | Graph trong batch có thể ảnh hưởng thống kê lẫn nhau | Cân nhắc GraphNorm/LayerNorm hoặc normalization theo graph |
| Chỉ đo GPU utilization | Bỏ qua bottleneck sampler/feature store | Profile toàn bộ input pipeline |
| So sánh kết quả sampler khác nhau mà không ghi config | Không tái lập và khó giải thích chênh lệch | Ghi fanout, seed, partition, version và inference protocol |

## 18. Bài tập tự luyện

**Câu 1 — Disjoint union.** Có ba graph lần lượt có 4, 7 và 2 node. Hãy tính node offset của từng graph và giải thích cách cập nhật edge index của graph thứ hai.

**Câu 2 — Block diagonal.** Vì sao adjacency của batch nhiều graph độc lập có dạng block diagonal? Điều gì xảy ra nếu vô tình thêm một edge nối node ở hai graph khác nhau?

**Câu 3 — Graph ID.** Sau khi ghép graph, vector graph ID dùng để làm gì? Vì sao global mean pooling cần vector này?

**Câu 4 — Dense và sparse memory.** Một graph có \(N=10^6\) node, \(M=10^7\) directed edges. Ước lượng memory của dense adjacency float32 và COO edge indices int64.

**Câu 5 — Fanout.** Có \(B=100\) seed nodes, fanout cố định \(f=10\) và \(L=2\) hops. Upper-bound thô số node được mở rộng là bao nhiêu nếu không có neighborhood overlap?

**Câu 6 — Seed nodes.** Trong node classification với NeighborLoader, vì sao thường chỉ tính loss trên seed nodes dù sampled subgraph có nhiều node hơn?

**Câu 7 — GraphSAINT và Cluster-GCN.** Nêu điểm khác nhau chính giữa hai cách tạo mini-batch này.

**Câu 8 — Link prediction leakage.** Nếu positive edge cần dự đoán vẫn có trong message-passing graph, vì sao kết quả có thể quá lạc quan? Với graph vô hướng cần xử lý thêm điều gì?

**Câu 9 — Distributed graph.** Cut edges và ghost/halo nodes có vai trò gì khi graph được phân hoạch trên nhiều worker?

**Câu 10 — Chọn chiến lược.** Bạn có 50.000 molecule graph nhỏ và một social graph có 20 triệu node. Nêu chiến lược batching/sampling phù hợp cho graph classification và node classification.

### Đáp án tự đối chiếu

1. Offset graph 1 là 0, graph 2 là 4, graph 3 là 11. Mỗi endpoint của edge graph 2 được cộng 4; ví dụ edge cục bộ \((0,1)\) thành \((4,5)\).
2. Vì không có edge nối graph khác nhau, adjacency có từng block riêng và các block ngoài đường chéo bằng 0. Nếu thêm edge xuyên graph, message passing sẽ truyền thông tin giữa hai mẫu độc lập và làm sai giả định batch.
3. Graph ID ánh xạ mỗi node về graph gốc. Global mean pooling nhóm node embeddings theo graph để tạo một vector cho từng graph; nếu thiếu graph ID, node embeddings của các graph có thể bị gộp chung.
4. Dense adjacency có \(10^{12}\) float32, khoảng 4 TB theo hệ thập phân gần đúng. COO indices có \(2\times10^7\) int64, khoảng 160 MB, chưa gồm weights/features.
5. \(100(1+10+10^2)=11.100\) node theo upper-bound thô, gồm seed nodes. Overlap thực tế thường làm số node duy nhất nhỏ hơn.
6. Neighbor nodes chỉ cung cấp context để aggregate message; nếu tính loss trên mọi node sampled, các node context có thể bị coi nhầm là mẫu được giám sát và làm sai đơn vị loss hoặc split.
7. GraphSAINT lấy subgraph theo chiến lược node/edge/random walk và dùng normalization/correction phù hợp; Cluster-GCN phân hoạch graph thành cluster rồi lấy một hoặc nhiều cluster làm batch, tận dụng edge nội bộ và có thể bỏ bớt edge xuyên cluster.
8. Encoder đã nhìn thấy quan hệ cần dự đoán nên model có thể khai thác trực tiếp target edge. Với graph vô hướng, cần loại cả reverse edge của target.
9. Cut edges là cạnh nối hai partition; ghost/halo nodes là bản sao neighbor từ partition khác để worker có đủ context và trao đổi embedding ở biên khi message passing.
10. Với 50.000 molecule graph nhỏ, dùng PyG/DGL disjoint-union DataLoader, batch theo node/edge budget nếu kích thước lệch. Với social graph 20 triệu node, dùng neighbor sampling, GraphSAINT hoặc Cluster-GCN; node classification tính loss trên seed nodes và đánh giá theo split transductive/inductive rõ ràng.

## Ghi nhớ

- Nhiều graph độc lập được batch bằng disjoint union: concatenate features, offset edge indices và giữ graph ID.
- Adjacency của disjoint union là block diagonal; message passing không đi xuyên graph nếu edge indices đúng.
- Graph ID/ptr cần cho graph pooling và tách batch; batch size nên cân nhắc node/edge budget.
- Dense adjacency tốn \(O(N^2)\) bộ nhớ; sparse edge list thường tỷ lệ với số edge \(O(M)\).
- Một graph lớn cần mini-batching theo node, neighborhood, edge hoặc subgraph; graph-level DataLoader không tự làm graph đó nhỏ đi.
- Neighbor sampling giới hạn fanout theo hop; chỉ tính loss trên seed/supervised nodes trong node tasks.
- GraphSAINT lấy subgraph theo sampling; Cluster-GCN dùng partition/cluster để tạo batch.
- Link prediction phải loại target edges khỏi message-passing graph theo protocol, kể cả reverse edges nếu graph vô hướng.
- Distributed GNN cần quản lý cut edges, halo nodes, communication và partition imbalance.
- Đánh giá phải kiểm soát transductive/inductive split, temporal leakage, sampler configuration và inference protocol.

Batching và xử lý graph quy mô lớn là bài toán tổ chức dữ liệu, bộ nhớ và phép tính đồng thời. Chọn đúng disjoint-union batching cho nhiều graph nhỏ, hoặc sampling/partitioning cho một graph lớn, giúp GNN huấn luyện hiệu quả hơn mà vẫn giữ đúng ngữ nghĩa của graph và protocol đánh giá trong **AI_DEEP_LEARNING**.
