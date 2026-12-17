# Phân loại node hoặc dự đoán liên kết bằng message passing

Trong **AI_DEEP_LEARNING**, đồ thị biểu diễn các thực thể và quan hệ giữa chúng. Một node có thể là người dùng, bài báo, phân tử hoặc thiết bị; một edge biểu diễn quan hệ như tương tác, trích dẫn, liên kết hóa học hoặc kết nối mạng. Graph Neural Network (GNN) dùng **message passing** để cập nhật biểu diễn của node từ đặc trưng của chính nó và thông tin nhận được từ các node lân cận.

Dự án này xây dựng GNN trên đồ thị trích dẫn Cora bằng PyTorch Geometric. Người học chọn một trong hai mục tiêu:

- **Node classification:** dự đoán nhãn chủ đề của một bài báo từ đặc trưng node và cấu trúc liên kết.
- **Link prediction:** dự đoán liệu hai node có liên kết trong đồ thị hay không, dựa trên embedding học được từ message passing.

Hai nhánh dùng chung dữ liệu và encoder GCN cơ bản, nhưng có cách chia dữ liệu, decoder và metric khác nhau. Cần chọn đúng protocol cho từng mục tiêu để tránh rò rỉ nhãn hoặc cạnh cần dự đoán vào quá trình message passing.

## Mục tiêu dự án

Sau khi hoàn thành, người học có thể:

1. Biểu diễn bài toán thực tế dưới dạng \(G=(V,E,X,Y)\).
2. Giải thích message passing qua các bước message, aggregation và update.
3. Nạp và kiểm tra graph dataset bằng PyTorch Geometric.
4. Huấn luyện GCN cho node classification bằng train/validation/test masks.
5. Tách cạnh để huấn luyện link prediction mà không đưa cạnh mục tiêu vào message passing.
6. Dùng negative sampling và dot-product decoder.
7. Đánh giá node classification bằng accuracy và macro F1.
8. Đánh giá link prediction bằng ROC-AUC và Average Precision.
9. Thực hiện ablation, phân tích lỗi và kiểm tra độ ổn định theo seed.
10. Lưu cấu hình, checkpoint, metric và báo cáo có thể tái lập.

## 1. Bài toán và dữ liệu đồ thị

### 1.1. Biểu diễn đồ thị

Một graph có thể được mô tả bởi:

\[
G=(V,E,X,Y),
\]

trong đó:

- \(V\): tập node.
- \(E\): tập edge giữa các node.
- \(X\in\mathbb{R}^{|V|\times F}\): ma trận node features với \(F\) đặc trưng.
- \(Y\): nhãn node hoặc nhãn edge tùy bài toán.

Trong PyTorch Geometric, một đối tượng `Data` thường lưu `x`, `edge_index`, `y` và các thuộc tính mask hoặc edge labels. `edge_index` có shape `[2, num_edges]`; mỗi cột biểu diễn một cặp node nguồn và đích.

### 1.2. Dataset Cora

Dự án dùng Cora từ `Planetoid` trong PyTorch Geometric. Đây là bộ dữ liệu bài báo khoa học và quan hệ trích dẫn, thường dùng để minh họa node classification.

Cấu hình phổ biến của Cora:

- 2.708 nodes (bài báo).
- 1.433 node features dạng bag-of-words.
- 7 lớp chủ đề.
- Cạnh biểu diễn quan hệ trích dẫn; graph trong benchmark thường được dùng theo dạng phù hợp với message passing.

Cora nhỏ nên phù hợp để chạy trên máy cá nhân và kiểm tra pipeline. Kết quả trên Cora không đại diện cho mọi graph thực tế; graph lớn, dynamic hoặc có phân phối khác cần protocol và mô hình khác.

### 1.3. Cài đặt môi trường

Cài PyTorch theo phiên bản CPU/CUDA phù hợp với máy, sau đó cài PyTorch Geometric theo hướng dẫn tương ứng phiên bản tại tài liệu chính thức. Với các bản PyG hiện đại, cài đặt cơ bản thường là:

```bash
pip install torch
pip install torch-geometric
pip install scikit-learn
```

Nếu môi trường yêu cầu wheel phụ thuộc theo phiên bản CUDA/PyTorch, cần chọn đúng wheel theo hướng dẫn cài đặt của PyG. Ghi lại phiên bản thư viện sau khi cài để có thể tái lập.

### 1.4. Nạp và kiểm tra dữ liệu

```python
import random
import numpy as np
import torch
from torch_geometric.datasets import Planetoid

def set_seed(seed: int = 42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

set_seed(42)

dataset = Planetoid(root="data/Planetoid", name="Cora")
data = dataset[0]
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

print(dataset)
print("num_nodes:", data.num_nodes)
print("num_edges:", data.edge_index.size(1))
print("num_features:", dataset.num_features)
print("num_classes:", dataset.num_classes)
print("train/val/test:",
      int(data.train_mask.sum()),
      int(data.val_mask.sum()),
      int(data.test_mask.sum()))
```

Kiểm tra shape và dữ liệu:

```python
assert data.x.ndim == 2
assert data.edge_index.ndim == 2
assert data.edge_index.size(0) == 2
assert data.x.size(0) == data.num_nodes
assert data.y.size(0) == data.num_nodes
assert data.edge_index.min() >= 0
assert data.edge_index.max() < data.num_nodes

print("x:", tuple(data.x.shape), data.x.dtype)
print("edge_index:", tuple(data.edge_index.shape), data.edge_index.dtype)
print("y:", tuple(data.y.shape), data.y.dtype)
print("feature NaN:", bool(torch.isnan(data.x).any()))
```

Kiểm tra thêm node degree, số node cô lập và phân phối nhãn. Nếu graph có self-loops hoặc duplicate edges, ghi nhận cách xử lý. Không tự loại bỏ edge trước khi xác định preprocessing của dataset và yêu cầu bài toán.

## 2. Message passing hoạt động như thế nào?

### 2.1. Ba bước cơ bản

Ở layer \(k\), node \(v\) nhận thông tin từ các node lân cận \(u\in\mathcal{N}(v)\):

1. **Message:** tạo message từ embedding của node nguồn.
2. **Aggregation:** gộp các message từ neighborhood bằng sum, mean, max hoặc phép tổng hợp có trọng số.
3. **Update:** kết hợp kết quả aggregation với embedding hiện tại của node để tạo biểu diễn mới.

Một dạng tổng quát:

\[
m_v^{(k)}=
\operatorname{AGG}_{u\in\mathcal{N}(v)}
\phi\left(h_v^{(k)},h_u^{(k)},e_{uv}\right),
\]

\[
h_v^{(k+1)}=
\psi\left(h_v^{(k)},m_v^{(k)}\right).
\]

Trong đó \(h_v^{(k)}\) là embedding node ở layer \(k\), \(e_{uv}\) là edge features nếu có, còn \(\phi\) và \(\psi\) là các hàm học được.

### 2.2. GCN convolution

Graph Convolutional Network (GCN) dùng adjacency đã chuẩn hóa để kết hợp đặc trưng của node và neighborhood:

\[
H^{(k+1)}=
\sigma\left(
\tilde D^{-1/2}\tilde A\tilde D^{-1/2}
H^{(k)}W^{(k)}
\right),
\]

với \(\tilde A=A+I\) là adjacency có self-loops và \(\tilde D\) là degree matrix tương ứng.

Trong PyTorch Geometric, `GCNConv` thực hiện việc chuẩn hóa neighborhood trong layer. Vì vậy, người học truyền `x` và `edge_index` vào layer thay vì tự tạo dense adjacency cho graph thưa.

### 2.3. Số layer và receptive field

Một GCN layer truyền thông tin qua một hop. Hai layer cho phép node nhận thông tin gián tiếp từ các node cách hai hops. Tăng số layer mở rộng receptive field nhưng không luôn cải thiện kết quả:

- **Oversmoothing:** embedding của các node trở nên quá giống nhau.
- **Oversquashing:** thông tin từ neighborhood lớn bị nén vào vector có kích thước hữu hạn.
- **Noise propagation:** node hoặc edge nhiễu ảnh hưởng đến nhiều node khác.

Với Cora, bắt đầu bằng hai GCN layers là baseline dễ kiểm tra. Sau đó mới thử một hoặc ba layer trong ablation.

## 3. Chọn một trong hai nhánh dự án

**Nhánh A — Node classification**

Dự đoán chủ đề của node dựa trên node features và graph structure. Dùng `train_mask`, `val_mask`, `test_mask` có sẵn trong Cora.

**Nhánh B — Link prediction**

Dự đoán một cặp node có liên kết hay không. Phải tách các cạnh supervision ra khỏi graph dùng để message passing và tạo negative examples.

Hai nhánh trả lời hai câu hỏi khác nhau. Không dùng accuracy node classification để đánh giá link prediction hoặc dùng edge AUC để kết luận chất lượng node labels. Có thể hoàn thành một nhánh bắt buộc và làm nhánh còn lại như phần mở rộng.

## 4. Nhánh A: Node classification bằng GCN

### 4.1. Thiết lập dữ liệu

Cora trong `Planetoid` cung cấp các boolean masks:

- `train_mask`: node được dùng để tính loss huấn luyện.
- `val_mask`: node dùng để chọn hyperparameters/checkpoint.
- `test_mask`: node dành cho đánh giá cuối.

Đây là **transductive node classification**: trong benchmark chuẩn, graph topology và node features của các node thuộc validation/test có thể hiện diện trong graph message passing; nhãn của chúng không được dùng để tính training loss. Điều này khác inductive learning, nơi node hoặc graph mới không xuất hiện trong training graph.

Chuyển dữ liệu lên thiết bị:

```python
data = data.to(device)
```

### 4.2. Xây dựng GCN classifier

```python
import torch
import torch.nn.functional as F
from torch_geometric.nn import GCNConv

class GCNNodeClassifier(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes,
                 dropout=0.5):
        super().__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, num_classes)
        self.dropout = dropout

    def forward(self, x, edge_index):
        x = self.conv1(x, edge_index)
        x = F.relu(x)
        x = F.dropout(x, p=self.dropout, training=self.training)
        x = self.conv2(x, edge_index)
        return x  # logits, shape [num_nodes, num_classes]

model = GCNNodeClassifier(
    in_channels=dataset.num_features,
    hidden_channels=64,
    num_classes=dataset.num_classes,
    dropout=0.5,
).to(device)

optimizer = torch.optim.Adam(
    model.parameters(), lr=0.01, weight_decay=5e-4
)
```

Output là logits cho tất cả nodes. `CrossEntropyLoss` nhận logits trực tiếp; không áp softmax trước loss.

### 4.3. Huấn luyện

```python
import copy

def train_node_epoch(model, data, optimizer):
    model.train()
    optimizer.zero_grad(set_to_none=True)

    logits = model(data.x, data.edge_index)
    loss = F.cross_entropy(
        logits[data.train_mask],
        data.y[data.train_mask],
    )
    loss.backward()
    optimizer.step()
    return float(loss.detach())

@torch.no_grad()
def predict_nodes(model, data):
    model.eval()
    return model(data.x, data.edge_index)

best_val_acc = -1.0
best_state = None
patience = 30
stale_epochs = 0

for epoch in range(1, 201):
    loss = train_node_epoch(model, data, optimizer)
    logits = predict_nodes(model, data)
    val_pred = logits[data.val_mask].argmax(dim=-1)
    val_acc = (
        val_pred == data.y[data.val_mask]
    ).float().mean().item()

    if val_acc > best_val_acc:
        best_val_acc = val_acc
        best_state = copy.deepcopy(model.state_dict())
        stale_epochs = 0
    else:
        stale_epochs += 1

    if epoch % 20 == 0:
        print(f"epoch={epoch:03d} loss={loss:.4f} val_acc={val_acc:.4f}")
    if stale_epochs >= patience:
        break

if best_state is None:
    raise RuntimeError("Training did not produce a validation checkpoint")
model.load_state_dict(best_state)
```

Đây là loop tối giản để minh họa. Trong thực nghiệm hoàn chỉnh, lưu checkpoint có validation score tốt nhất, dùng early stopping và tránh chọn model theo test score. Để so sánh nhiều seeds, khởi tạo lại model và optimizer cho mỗi seed.

### 4.4. Đánh giá accuracy và macro F1

```python
from sklearn.metrics import accuracy_score, f1_score

@torch.no_grad()
def evaluate_nodes(model, data, mask):
    model.eval()
    logits = model(data.x, data.edge_index)
    y_true = data.y[mask].cpu().numpy()
    y_pred = logits[mask].argmax(dim=-1).cpu().numpy()

    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "macro_f1": f1_score(
            y_true, y_pred, average="macro", zero_division=0
        ),
    }

val_metrics = evaluate_nodes(model, data, data.val_mask)
print("validation:", val_metrics)

# Chỉ chạy sau khi đã chốt cấu hình/checkpoint bằng validation.
test_metrics = evaluate_nodes(model, data, data.test_mask)
print("test:", test_metrics)
```

Trong quy trình chuẩn, chỉ gọi test evaluation sau khi đã chốt checkpoint và cấu hình dựa trên validation. Macro F1 cho trọng số ngang nhau giữa các lớp; nếu class distribution hoặc chi phí lỗi có đặc thù, bổ sung per-class precision/recall và confusion matrix.

### 4.5. Kiểm tra lỗi

Phân tích:

- Lớp nào có recall thấp?
- Node degree thấp có dễ bị phân loại sai hơn không?
- Node có feature rất thưa hoặc thiếu thông tin có bị ảnh hưởng không?
- Các node có neighborhood khác nhãn có tạo nhiễu không?
- Mô hình có dự đoán theo graph structure quá mạnh mà bỏ qua node features không?

Khi phân nhóm theo degree hoặc class, chỉ dùng kết quả test cho phân tích cuối sau khi protocol đã khóa. Tránh chọn subgroup sau đó trình bày như giả thuyết định trước.

## 5. Nhánh B: Link prediction bằng GCN encoder

### 5.1. Định nghĩa positive và negative edges

Link prediction học hàm điểm số:

\[
s(u,v)=g(z_u,z_v),
\]

trong đó \(z_u,z_v\) là embeddings được tạo bởi GNN encoder. Positive edge là cặp node có liên kết trong supervision set. Negative edge là cặp node được lấy mẫu mà không có liên kết theo định nghĩa dataset.

Negative sampling rất quan trọng: nếu negative examples quá dễ, metric có thể cao nhưng không phản ánh khả năng phân biệt các candidate links thực tế.

### 5.2. Chia cạnh không rò rỉ

Không được đưa cạnh đang cần dự đoán vào `edge_index` dùng để message passing. Nếu encoder nhìn thấy target edge trong graph, nó có thể học từ chính quan hệ cần dự đoán.

Dùng `RandomLinkSplit` để tạo train/validation/test edge splits:

```python
from torch_geometric.transforms import RandomLinkSplit
from torch_geometric.utils import to_undirected

link_data = Planetoid(
    root="data/Planetoid", name="Cora"
)[0]

# Tạo graph vô hướng nhất quán trước khi split.
link_data.edge_index = to_undirected(
    link_data.edge_index, num_nodes=link_data.num_nodes
)

splitter = RandomLinkSplit(
    num_val=0.1,
    num_test=0.2,
    is_undirected=True,
    add_negative_train_samples=True,
    neg_sampling_ratio=1.0,
    disjoint_train_ratio=0.3,
)

train_data, val_data, test_data = splitter(link_data)

for split_name, split_data in [
    ("train", train_data), ("validation", val_data), ("test", test_data)
]:
    assert split_data.edge_label_index.size(1) == split_data.edge_label.numel()
    positive_count = int((split_data.edge_label == 1).sum())
    negative_count = int((split_data.edge_label == 0).sum())
    print(split_name, "positive:", positive_count, "negative:", negative_count)
```

Ý nghĩa cấu hình:

- `num_val` và `num_test` là tỷ lệ cạnh dành cho validation/test.
- `is_undirected=True` giữ hai chiều của một quan hệ vô hướng trong cùng split.
- `neg_sampling_ratio=1.0` tạo số negative examples xấp xỉ bằng số positive examples ở mỗi split.
- `disjoint_train_ratio=0.3` dành một phần cạnh train làm supervision labels và loại chúng khỏi `train_data.edge_index` dùng message passing.

Với split chuẩn của transform, `val_data.edge_index` chứa graph train dùng để tạo embedding validation; `test_data.edge_index` có thể chứa cả các cạnh train và validation làm graph quan sát khi đánh giá test. Cạnh test supervision không được đưa vào graph message passing. Ghi rõ chính sách này trong báo cáo vì nó xác định thông tin nào được xem là đã biết tại thời điểm dự đoán.

Nếu bài toán thực tế là dự đoán cạnh tương lai, dùng temporal split: chỉ cho phép message passing trên cạnh xuất hiện trước thời điểm dự đoán. Random split không mô phỏng được yêu cầu thời gian đó.

### 5.3. GCN encoder và dot-product decoder

Encoder biến node features thành embeddings:

\[
Z=f_\theta(X,E_{\mathrm{message}}).
\]

Decoder dot product tính score cho cặp node:

\[
s(u,v)=z_u^\top z_v.
\]

Score càng lớn thì mô hình càng thiên về dự đoán có cạnh. Dùng `BCEWithLogitsLoss` trực tiếp trên logits, không áp sigmoid trước loss.

```python
import copy
import torch
import torch.nn.functional as F
from torch_geometric.nn import GCNConv

class GCNLinkPredictor(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels, out_channels,
                 dropout=0.3):
        super().__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, out_channels)
        self.dropout = dropout

    def encode(self, x, edge_index):
        x = self.conv1(x, edge_index)
        x = F.relu(x)
        x = F.dropout(x, p=self.dropout, training=self.training)
        return self.conv2(x, edge_index)

    def decode(self, z, edge_label_index):
        src, dst = edge_label_index
        return (z[src] * z[dst]).sum(dim=-1)

model = GCNLinkPredictor(
    in_channels=link_data.num_features,
    hidden_channels=64,
    out_channels=64,
).to(device)

optimizer = torch.optim.Adam(
    model.parameters(), lr=0.01, weight_decay=1e-4
)
```

`edge_label_index` có shape `[2, num_supervision_edges]`. `edge_label` có một nhãn cho mỗi cặp, thường là 1 cho positive và 0 cho negative.

### 5.4. Huấn luyện link predictor

```python
def train_link_epoch(model, train_data, optimizer, device):
    model.train()
    optimizer.zero_grad(set_to_none=True)

    z = model.encode(
        train_data.x.to(device),
        train_data.edge_index.to(device),
    )
    edge_label_index = train_data.edge_label_index.to(device)
    edge_label = train_data.edge_label.float().to(device)

    logits = model.decode(z, edge_label_index)
    loss = F.binary_cross_entropy_with_logits(logits, edge_label)
    loss.backward()
    optimizer.step()
    return float(loss.detach())
```

Không dùng `val_data.edge_label` hoặc `test_data.edge_label` để tính training loss. Validation chỉ dùng để chọn checkpoint/hyperparameters.

### 5.5. Đánh giá ROC-AUC và Average Precision

```python
from sklearn.metrics import roc_auc_score, average_precision_score

@torch.no_grad()
def evaluate_links(model, split_data, device):
    model.eval()
    x = split_data.x.to(device)
    edge_index = split_data.edge_index.to(device)
    edge_label_index = split_data.edge_label_index.to(device)
    labels = split_data.edge_label.cpu().numpy()

    z = model.encode(x, edge_index)
    logits = model.decode(z, edge_label_index)
    scores = torch.sigmoid(logits).cpu().numpy()

    return {
        "roc_auc": roc_auc_score(labels, scores),
        "average_precision": average_precision_score(labels, scores),
    }

best_val_auc = -float("inf")
best_state = None
patience = 30
stale_epochs = 0

for epoch in range(1, 201):
    loss = train_link_epoch(model, train_data, optimizer, device)
    val_metrics = evaluate_links(model, val_data, device)
    val_auc = val_metrics["roc_auc"]

    if val_auc > best_val_auc:
        best_val_auc = val_auc
        best_state = copy.deepcopy(model.state_dict())
        stale_epochs = 0
    else:
        stale_epochs += 1

    if epoch % 20 == 0:
        print(
            f"epoch={epoch:03d} loss={loss:.4f} "
            f"val_auc={val_auc:.4f} val_ap={val_metrics['average_precision']:.4f}"
        )
    if stale_epochs >= patience:
        break

if best_state is None:
    raise RuntimeError("Training did not produce a validation checkpoint")
model.load_state_dict(best_state)
val_metrics = evaluate_links(model, val_data, device)
print("best validation:", val_metrics)

# Chỉ chạy sau khi đã chốt cấu hình/checkpoint bằng validation.
test_metrics = evaluate_links(model, test_data, device)
print("test:", test_metrics)
```

ROC-AUC đo khả năng xếp hạng positive cao hơn negative trên các cặp đánh giá. Average Precision nhạy với tỷ lệ positive/negative và hữu ích khi link prediction mất cân bằng. Cần ghi negative sampling ratio và candidate universe vì chúng ảnh hưởng trực tiếp đến các metric này.

### 5.6. Các giới hạn của dot-product decoder

Dot product đơn giản, đối xứng và rẻ, phù hợp baseline cho graph vô hướng. Nó có thể hạn chế khi quan hệ có hướng hoặc nhiều loại edge. Có thể thử:

- Bilinear decoder: \(s(u,v)=z_u^\top Wz_v\).
- MLP decoder: \(s(u,v)=\operatorname{MLP}([z_u\Vert z_v])\).
- Decoder có edge type hoặc relation embedding cho knowledge graphs.

Nếu graph có hướng, không tự chuyển sang vô hướng. Giữ source/destination semantics và chọn split, encoder, decoder phù hợp với quan hệ có hướng.

## 6. So sánh hai nhánh

| Thành phần | Node classification | Link prediction |
|---|---|---|
| Đơn vị dự đoán | Một node | Một cặp node |
| Nhãn | `data.y` | `edge_label` |
| Input graph | Graph dùng message passing theo protocol transductive | Graph train/message edges tách khỏi target edges |
| Supervision index | Node masks | `edge_label_index` |
| Output head | Class logits | Link score/logit |
| Loss | Cross entropy | Binary cross entropy with logits |
| Metric chính | Accuracy, macro F1 | ROC-AUC, Average Precision |
| Leakage cần tránh | Dùng validation/test labels khi train | Target edges xuất hiện trong message-passing graph |
| Câu hỏi | Node thuộc lớp nào? | Hai node có liên kết không? |

Chọn nhánh theo sản phẩm: phân loại node hữu ích khi mỗi thực thể cần nhãn; link prediction hữu ích khi cần gợi ý quan hệ hoặc tìm candidate edges. Nếu hệ thống cần cả hai, có thể xây shared encoder và hai prediction heads, nhưng đó là phần mở rộng đa nhiệm.

## 7. Đánh giá chất lượng và thiết kế thí nghiệm

### 7.1. Baselines cần có

Không chỉ so GCN với chính nó. Baseline tối thiểu:

**Node classification**
- Majority-class predictor.
- MLP chỉ dùng node features, không dùng graph edges.
- GCN message passing.

**Link prediction**
- Heuristic dựa trên graph topology như Common Neighbors hoặc Adamic-Adar.
- Dot-product embeddings từ node features/MLP không message passing.
- GCN encoder + dot-product decoder.

So sánh với baseline không dùng graph giúp trả lời liệu cấu trúc graph có mang lại giá trị bổ sung hay không.

### 7.2. Kiểm soát thực nghiệm

Cố định hoặc ghi rõ:

- Dataset version, split và random seed.
- Feature preprocessing và edge directionality.
- Hidden dimension, số GNN layers và dropout.
- Optimizer, learning rate, weight decay và epochs.
- Checkpoint selection rule.
- Negative sampling strategy/ratio đối với link prediction.
- Hardware, PyTorch/PyG versions và runtime.
- Số lần chạy độc lập và cách tổng hợp kết quả.

Dùng validation để chọn model. Chỉ báo test metric sau khi protocol đã khóa; không thay hyperparameters dựa trên test results.

### 7.3. Ablation studies

Các ablation phù hợp:

1. **Features only vs message passing:** bỏ edges hoặc dùng MLP encoder.
2. **Số layers:** so sánh 1, 2 và 3 layers.
3. **Hidden dimension:** thử 32, 64, 128.
4. **Dropout:** kiểm tra mức regularization.
5. **Edge information:** so graph gốc với graph đã loại một nhóm edge theo protocol.
6. **Negative sampling:** thay tỷ lệ hoặc phân phối negative candidates.
7. **Decoder:** dot product so với bilinear/MLP cho link prediction.
8. **Node degree groups:** phân tích hiệu năng theo degree.
9. **Feature ablation:** loại một nhóm node features.
10. **Seeds:** đo độ ổn định giữa nhiều lần khởi tạo.

Mỗi ablation nên thay một yếu tố chính và giữ các điều kiện khác cố định. Nếu thay nhiều yếu tố cùng lúc, khó xác định nguyên nhân của thay đổi.

### 7.4. Phân tích failure cases

Với node classification, xem confusion matrix, per-class F1 và hiệu năng theo degree. Với link prediction, xem positive edges có score thấp, negative pairs có score cao, và metric theo degree hoặc nhóm candidate. Kiểm tra liệu model chỉ ưu tiên node degree cao hoặc các cặp có common neighbors lớn.

Không chọn ví dụ lỗi chỉ để minh họa một kết luận đã định trước. Lưu sample/node/edge IDs và tiêu chí chọn case.

## 8. Lưu checkpoint và kết quả

### 8.1. Lưu model

Ví dụ lưu checkpoint node classification:

```python
torch.save(
    {
        "model_state_dict": model.state_dict(),
        "seed": 42,
        "hidden_channels": 64,
        "num_layers": 2,
        "dataset": "Cora",
        "task": "node_classification",
    },
    "gcn_cora_node.pt",
)
```

Với link prediction, lưu cấu hình task, split protocol, negative sampling và encoder/decoder dimensions cùng checkpoint. Không chỉ lưu weights mà thiếu thông tin cần để diễn giải kết quả.

Ví dụ metadata cho link prediction:

```python
torch.save(
    {
        "model_state_dict": model.state_dict(),
        "seed": 42,
        "hidden_channels": 64,
        "out_channels": 64,
        "dataset": "Cora",
        "task": "link_prediction",
        "split": "RandomLinkSplit",
        "is_undirected": True,
        "disjoint_train_ratio": 0.3,
        "neg_sampling_ratio": 1.0,
    },
    "gcn_cora_link.pt",
)
```

### 8.2. Bảng kết quả

**Node classification**

| Model | Seed | Accuracy | Macro F1 | Best epoch |
|---|---:|---:|---:|---:|
| Majority | — | Ghi số đo | Ghi số đo | — |
| MLP features-only | 42 | Ghi số đo | Ghi số đo | Ghi số đo |
| GCN | 42 | Ghi số đo | Ghi số đo | Ghi số đo |

**Link prediction**

| Model | Seed | ROC-AUC | Average Precision | Best epoch |
|---|---:|---:|---:|---:|
| Common Neighbors | — | Ghi số đo | Ghi số đo | — |
| MLP/no message passing | 42 | Ghi số đo | Ghi số đo | Ghi số đo |
| GCN + dot product | 42 | Ghi số đo | Ghi số đo | Ghi số đo |

Các ô “Ghi số đo” là chỗ điền kết quả thực nghiệm. Không tự tạo số liệu để hoàn thành báo cáo. Với nhiều seeds, báo mean ± standard deviation và giữ lại từng run result.

### 8.3. Cấu trúc thư mục kết quả gợi ý

```text
project/
  configs/
    node_gcn.yaml
    link_gcn.yaml
  artifacts/
    checkpoints/
    metrics/
    predictions/
    plots/
  reports/
    experiment-report.md
  src/
    data.py
    models.py
    train_node.py
    train_link.py
    evaluate.py
```

Đây là cấu trúc gợi ý cho dự án của người học; chỉ lưu artifact cần thiết và tránh commit dataset hoặc dữ liệu nhạy cảm vào repository nếu không được phép.

## 9. Lỗi thường gặp và cách xử lý

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng node test labels trong training loss | Rò rỉ nhãn | Chỉ tính loss trên `train_mask` |
| Chọn checkpoint theo test score | Test leakage | Dùng validation |
| Đưa target edges vào message passing | Link prediction bị leakage | Tách cạnh bằng `RandomLinkSplit` |
| Chỉ tạo negative pairs quá dễ | Metric cao nhưng ít ý nghĩa | Định nghĩa candidate universe và negative sampling sát task |
| Dùng accuracy cho link prediction mất cân bằng | Có thể che giấu chất lượng ranking | Báo ROC-AUC, AP và sampling ratio |
| Quên `model.eval()` khi đánh giá | Dropout vẫn hoạt động | Chuyển sang eval mode và dùng no-grad |
| Dùng softmax trước `CrossEntropyLoss` | Sai cách dùng loss | Truyền logits |
| Dùng sigmoid trước `BCEWithLogitsLoss` | Tính sigmoid hai lần | Truyền raw logits |
| Tăng quá nhiều GNN layers | Oversmoothing/oversquashing | Ablation depth và kiểm tra node-level errors |
| Chuyển graph có hướng thành vô hướng tùy tiện | Thay đổi semantics | Giữ directionality theo bài toán |
| Không cố định seed/split | Kết quả khó so sánh | Lưu seed và split manifest |
| Chỉ báo một lần chạy | Không biết độ ổn định | Chạy nhiều seeds và báo độ phân tán |

## 10. Tiêu chí hoàn thành dự án

- [ ] Mô tả graph, node features, edge semantics và target rõ ràng.
- [ ] Chọn node classification hoặc link prediction và nêu lý do.
- [ ] Kiểm tra dữ liệu, shape, masks và graph structure.
- [ ] Có baseline không dùng message passing.
- [ ] GNN encoder chạy forward và huấn luyện được.
- [ ] Split/negative sampling phù hợp, không đưa target labels/edges vào training graph.
- [ ] Validation được dùng để chọn cấu hình/checkpoint.
- [ ] Báo metric đúng với task.
- [ ] Có ít nhất hai ablations hoặc phân tích lỗi có kiểm soát.
- [ ] Lưu config, seed, checkpoint và evaluation outputs.
- [ ] Báo limitations và hướng thử nghiệm tiếp theo.

## 11. Bài tập tự luyện

**Câu 1 — Graph representation.** Trong Cora, node, edge, node features và node labels tương ứng với đối tượng nào?

**Câu 2 — Message passing.** Nêu ba bước của message passing và giải thích vai trò aggregation.

**Câu 3 — GCN depth.** Một GCN có hai layers có thể nhận thông tin từ neighborhood bao nhiêu hops, xét theo đường đi message passing?

**Câu 4 — Transductive.** Vì sao node classification trên Planetoid Cora được xem là transductive dù loss chỉ tính trên train nodes?

**Câu 5 — Link leakage.** Điều gì xảy ra nếu target edge vẫn nằm trong `edge_index` khi encoder tạo node embeddings?

**Câu 6 — Negative sampling.** Vì sao cần ghi tỷ lệ và cách lấy negative edges khi báo ROC-AUC/AP?

**Câu 7 — Metric.** Chọn metric chính cho node classification và link prediction; giải thích ngắn gọn.

**Câu 8 — Baseline.** Vì sao cần MLP features-only hoặc heuristic topology baseline?

**Câu 9 — Temporal graph.** Nếu dự đoán liên kết sẽ xuất hiện trong tháng tới, vì sao random edge split có thể không phù hợp?

**Câu 10 — Ablation.** Đề xuất một thí nghiệm để kiểm tra GCN có thực sự tận dụng graph structure.

### Đáp án tự đối chiếu

1. Node là bài báo; edge là quan hệ trích dẫn; features là vector bag-of-words; labels là chủ đề bài báo.
2. Message tạo thông tin từ node lân cận; aggregation gộp các message; update kết hợp thông tin mới với embedding hiện tại.
3. Hai layers cho phép thông tin truyền qua tối đa hai hops trong graph message passing.
4. Vì features và topology của validation/test nodes vẫn có thể hiện diện trong graph, chỉ labels của chúng không được dùng để tính training loss.
5. Encoder có thể nhìn thấy chính quan hệ cần dự đoán, khiến đánh giá link prediction bị leakage và lạc quan giả.
6. Negative candidate distribution ảnh hưởng độ khó và tỷ lệ lớp; ROC-AUC/AP chỉ có ý nghĩa khi biết positive/negative pairs được tạo thế nào.
7. Node classification: accuracy và macro F1; link prediction: ROC-AUC và Average Precision.
8. Chúng cho biết lợi ích đến từ node attributes hay graph topology/message passing, và liệu GNN có vượt được phương pháp đơn giản không.
9. Random split có thể cho phép dùng cạnh tương lai hoặc quan hệ xuất hiện sau thời điểm dự đoán làm context. Temporal split phải chỉ dùng thông tin đã có trước thời điểm đó.
10. So sánh GCN với MLP dùng cùng node features, split, optimizer và tuning budget; nếu GCN cải thiện ổn định thì có bằng chứng graph structure hữu ích trong protocol đó.

## Ghi nhớ

- GNN học node representations bằng cách trao đổi và tổng hợp thông tin từ neighborhood.
- GCN là baseline message-passing phù hợp cho graph nhỏ/vừa và node features.
- Node classification dự đoán nhãn node; link prediction dự đoán quan hệ giữa cặp node.
- Với node classification transductive, chỉ train labels được dùng để tính loss.
- Với link prediction, target edges phải được loại khỏi graph message passing tương ứng.
- Negative sampling và candidate universe ảnh hưởng trực tiếp kết quả link prediction.
- Dùng accuracy/macro F1 cho node labels; dùng ROC-AUC/AP cho edge scores.
- Validation chọn model; test chỉ đánh giá cuối sau khi protocol đã khóa.
- Baselines, ablations, nhiều seeds và failure analysis giúp giải thích giá trị của message passing.
- Ghi dataset, split, config, checkpoint và metric để kết quả có thể tái lập.

Dự án hoàn thành khi người học có thể giải thích graph được biến thành input của GNN như thế nào, huấn luyện một mô hình message passing cho task đã chọn, chứng minh cách chia dữ liệu không gây leakage và trình bày kết quả cùng giới hạn. Trong **AI_DEEP_LEARNING**, điều quan trọng là xác định đúng thông tin nào mô hình được phép quan sát tại thời điểm dự đoán; điều đó quyết định cả cách xây graph, cách split và ý nghĩa của metric.
