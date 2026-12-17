# So sánh GNN với baseline không dùng cấu trúc đồ thị

> **Chương:** Mạng đồ thị  
> **Mô-đun:** AI_DEEP_LEARNING

Graph Neural Network (GNN) khai thác quan hệ giữa các thực thể bằng cách truyền và tổng hợp thông tin qua cạnh của đồ thị. Tuy nhiên, việc dùng GNN không tự động làm mô hình tốt hơn. Nếu node features đã chứa đủ tín hiệu dự báo, cấu trúc cạnh yếu hoặc nhiễu, hay cách chia dữ liệu làm rò rỉ thông tin, một mô hình không dùng graph như Logistic Regression, MLP, Random Forest hoặc Gradient Boosting có thể đạt kết quả tương đương hoặc tốt hơn.

Vì vậy, khi đánh giá một GNN, câu hỏi quan trọng không chỉ là “GNN đạt accuracy bao nhiêu?” mà còn là **“cấu trúc đồ thị đóng góp thêm bao nhiêu so với một baseline nhận đúng cùng thông tin thuộc tính?”**. Muốn trả lời, ta phải so sánh trên cùng bài toán, cùng dữ liệu đầu vào hợp lệ, cùng split, cùng metric và ngân sách lựa chọn mô hình tương đương.

Bài học này xây dựng quy trình so sánh GNN với baseline không dùng adjacency/edge structure. Trọng tâm là node classification, đồng thời mở rộng sang graph classification và link prediction. Ta phân biệt đánh giá transductive với inductive, kiểm tra leakage từ graph construction, thực hiện ablation và đọc kết quả theo chất lượng, chi phí lẫn độ ổn định.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích GNN khai thác cấu trúc cạnh khác baseline feature-only như thế nào.
2. Chọn baseline phù hợp: Logistic Regression, MLP, Random Forest, Gradient Boosting hoặc mô hình tabular khác.
3. Thiết kế phép so sánh công bằng với cùng node features, label, split và ngân sách tuning.
4. Phân biệt node-level transductive evaluation, inductive evaluation và graph-level split.
5. Nhận biết leakage do graph construction, target-derived edges, duplicate nodes và edge split sai.
6. Triển khai baseline MLP và GCN trên cùng split bằng PyTorch/PyTorch Geometric.
7. Dùng ablation để đo phần đóng góp của topology, node attributes và edge features.
8. Đánh giá theo metric, seed, nhóm dữ liệu, chi phí huấn luyện và inference.
9. Giải thích trường hợp GNN không vượt baseline và đề xuất bước kiểm tra tiếp theo.

## 1. GNN và baseline không dùng graph khác nhau ở đâu?

### 1.1. Dữ liệu đồ thị

Một đồ thị có thể biểu diễn bằng:

$$
G=(V,E,X),
$$

trong đó:
- $V$: tập node (người dùng, giao dịch, phân tử, thiết bị, tài khoản...).
- $E$: tập cạnh mô tả quan hệ giữa các node.
- $X\in\mathbb{R}^{|V|\times d}$: ma trận node features.
- Có thể có edge features, node/edge types hoặc thời gian.

Ví dụ mạng xã hội:
- Node là tài khoản.
- Cạnh là quan hệ theo dõi hoặc tương tác.
- Node features gồm thời gian hoạt động, thống kê bài đăng, embedding hồ sơ.
- Nhãn có thể là loại tài khoản hoặc trạng thái cần dự đoán.

### 1.2. Baseline không dùng cấu trúc đồ thị

Baseline feature-only nhận thuộc tính của từng mẫu, nhưng không đọc danh sách cạnh hoặc ma trận adjacency:

$$
\hat y_v=f_\theta(x_v).
$$

Các lựa chọn thường gặp:

| Baseline | Đặc điểm | Khi nên thử |
| --- | --- | --- |
| Majority/most frequent | Dự đoán lớp phổ biến nhất | Mốc tối thiểu để kiểm tra metric |
| Logistic Regression | Tuyến tính, dễ giải thích | Dữ liệu ít, cần baseline đơn giản |
| MLP | Học quan hệ phi tuyến giữa features | Node có vector thuộc tính tương đối đầy đủ |
| Random Forest | Ensemble cây, ít yêu cầu chuẩn hóa | Feature tabular, quan hệ phi tuyến |
| Gradient Boosting (XGBoost/LightGBM/CatBoost) | Mạnh trên dữ liệu tabular trong nhiều bài toán | Dữ liệu bảng với feature engineered |
| Feature-only model theo từng node | Không truyền thông tin từ neighbor | Đo mức dự báo từ thuộc tính riêng |

Một baseline tốt không nhất thiết là mô hình đơn giản nhất. Nên có ít nhất một baseline tuyến tính và một baseline phi tuyến đủ mạnh, đặc biệt khi GNN được so sánh để chứng minh giá trị của topology.

### 1.3. GNN khai thác thông tin từ neighbor

Một lớp message passing tổng quát:

$$
h_v^{(k+1)}
=
\operatorname{UPDATE}^{(k)}
\left(
h_v^{(k)},
\operatorname{AGG}^{(k)}
\{\,\operatorname{MSG}^{(k)}(h_v^{(k)},h_u^{(k)},e_{uv}):u\in\mathcal N(v)\,\}
\right).
$$

Trong đó:
- $h_v^{(0)}=x_v$ là biểu diễn ban đầu của node.
- $\mathcal N(v)$ là tập neighbor của node $v$.
- Message truyền thông tin từ neighbor.
- Aggregation tổng hợp thông tin, ví dụ sum, mean hoặc max.
- Update kết hợp thông tin neighbor với trạng thái hiện tại.

Sau $K$ lớp, biểu diễn node có thể phụ thuộc vào các node cách tối đa $K$ hops trong graph, tùy kiến trúc và sampling.

Với GCN, một dạng propagation thường gặp:

$$
H^{(k+1)}
=
\sigma\left(
\tilde D^{-\frac12}
\tilde A
\tilde D^{-\frac12}
H^{(k)}W^{(k)}
\right),
$$

trong đó $\tilde A=A+I$ thêm self-loop và $\tilde D$ là ma trận bậc tương ứng. GCN kết hợp thuộc tính node với thông tin từ neighborhood.

### 1.4. So sánh thông tin đầu vào

| Thành phần | Feature-only baseline | GNN |
| --- | --- | --- |
| Node features $x_v$ | Có | Có |
| Adjacency/edge_index | Không | Có |
| Neighbor features | Không trực tiếp | Qua message passing |
| Edge attributes/types | Không, trừ khi được chuyển thành feature hợp lệ của node | Có thể dùng |
| Graph topology | Không | Có |
| Phụ thuộc node lân cận | Không | Có |
| Chi phí inference | Thường theo số mẫu và feature dimension | Thêm chi phí duyệt/đọc neighborhood |

Nếu baseline được bổ sung degree, centrality hoặc neighbor aggregates, nó không còn là feature-only thuần túy; đó là baseline có graph-derived features nhưng không dùng message passing. Đây vẫn là đối chứng hữu ích, song cần ghi rõ để tránh gọi nhầm.

## 2. Vì sao phải có baseline không dùng graph?

Một GNN có thể đạt điểm cao vì node features đã rất mạnh, chứ không phải vì cạnh mang thêm tín hiệu. Nếu không có baseline feature-only, ta không biết phần cải thiện đến từ đâu.

Baseline giúp trả lời bốn câu hỏi:

1. **Topology có thêm tín hiệu không?** GNN có vượt mô hình chỉ dùng node attributes không?
2. **Độ phức tạp có đáng giá không?** Mức cải thiện có bù chi phí xây graph, lưu adjacency và inference không?
3. **Mô hình có đang học shortcut không?** GNN có thể tận dụng một cạnh hoặc cụm node tương quan với nhãn theo cách không tồn tại khi triển khai.
4. **Có cần GNN không?** Nếu baseline đạt kết quả tương đương, mô hình đơn giản hơn có thể dễ triển khai, debug và giải thích hơn.

Không vượt baseline không đồng nghĩa GNN vô dụng. Có thể graph chưa được xây đúng, feature chưa đủ, tác vụ không phụ thuộc quan hệ, kiến trúc không phù hợp với homophily/heterophily hoặc split đang đo một mục tiêu khác.

## 3. Chọn protocol đánh giá trước khi chọn mô hình

Đánh giá công bằng bắt đầu từ câu hỏi triển khai. Cùng một graph có thể có nhiều protocol hợp lệ nhưng trả lời các câu hỏi khác nhau.

### 3.1. Node classification: transductive

Trong **transductive node classification**, graph có thể chứa cả node train, validation và test ngay trong quá trình huấn luyện:
- Topology và node features của các node test có thể được biết trước.
- Chỉ label của node train được dùng để tính loss.
- Label validation dùng chọn checkpoint/hyperparameter.
- Label test chỉ dùng đánh giá cuối.

GNN có thể message-pass qua cạnh nối tới node test nếu thông tin đó thực sự có sẵn trong deployment protocol. MLP feature-only cũng được dự đoán trên đúng các node test bằng node features tương ứng.

Đây là protocol thường gặp trên một số benchmark node classification cổ điển. Nó không chứng minh mô hình sẽ xử lý tốt node mới xuất hiện sau khi huấn luyện.

### 3.2. Node classification: inductive

Trong **inductive evaluation**, mô hình phải tổng quát hóa sang node hoặc graph chưa xuất hiện trong quá trình fit:
- Không dùng node test để cập nhật tham số.
- Nếu node/edge test chưa tồn tại tại thời điểm train, không đưa chúng vào graph train.
- Khi inference, node mới có thể được kết nối vào graph theo thông tin thực sự có tại thời điểm đó.
- Cần xác định liệu neighbor của node mới có thể gồm node train đã biết hay chỉ node mới.

Với inductive node classification, baseline feature-only nhận features của node mới; GNN nhận features và neighborhood hợp lệ của node mới. Cả hai dùng cùng tập test và nhãn đánh giá.

### 3.3. Graph classification

Với graph classification, mỗi mẫu là một graph riêng (ví dụ phân tử, mạng con hoặc cấu trúc protein). Cần chia theo **graph/sample ID**:
- Không để các bản sao, biến thể augment hoặc graph con từ cùng một nguồn nằm ở cả train và test.
- Nếu nhiều graph được trích từ cùng một molecule, bệnh nhân, thiết bị hoặc phiên, cần group split theo source entity.
- Fit preprocessing và chọn checkpoint chỉ trên vùng phát triển.

Baseline không dùng topology có thể tổng hợp node features thành vector graph, ví dụ mean/max/std, số node hoặc histogram thuộc tính; sau đó dùng MLP/Gradient Boosting. GNN có thể dùng message passing rồi pooling node embeddings thành graph embedding.

### 3.4. Link prediction

Với link prediction, đơn vị đánh giá là cặp node/cạnh:
- Tách positive edges thành train/validation/test theo protocol.
- Cạnh test không được còn hiện diện trong message-passing adjacency nếu mục tiêu là dự đoán cạnh chưa biết.
- Với graph vô hướng, phải loại cả hai hướng $(u,v)$ và $(v,u)$.
- Negative samples phải được tạo theo quy tắc không lấy nhầm cạnh thật; với temporal graph, cạnh tương lai không được coi là negative ở quá khứ nếu nó xuất hiện sau đó.
- Nếu cần dự đoán cạnh tương lai, chia cạnh theo thời gian và chỉ dùng topology đã tồn tại tại origin.

Baseline không dùng topology có thể dùng cặp feature từ hai endpoint, ví dụ $[x_u,x_v,|x_u-x_v|,x_u\odot x_v]$, rồi dự đoán xác suất có liên kết. Baseline này không dùng adjacency, nhưng vẫn dùng thuộc tính của hai node.

### 3.5. Bảng chọn split theo tác vụ

| Tác vụ | Đơn vị split | Cần kiểm tra |
| --- | --- | --- |
| Node classification transductive | Node labels | Topology/features test có thật sự biết lúc inference; không dùng test labels |
| Node classification inductive | Node hoặc group node mới | Không đưa node test vào train graph nếu protocol yêu cầu unseen graph |
| Graph classification | Graph/source entity | Không chia bản sao hoặc graph con cùng nguồn qua split |
| Link prediction | Edge/cặp node hoặc thời điểm | Loại target edge khỏi message-passing graph, kể cả reverse edge |
| Temporal graph prediction | Timestamp/edge availability | Chỉ dùng node/edge đã tồn tại tại forecast origin |

## 4. Thiết kế phép so sánh công bằng

### 4.1. Giữ cố định dữ liệu và split

GNN và baseline phải dùng:
- Cùng danh sách sample/node/graph trong train, validation và test.
- Cùng nhãn và quy tắc xử lý missing labels.
- Cùng node features đã được phép dùng.
- Cùng preprocessing protocol.
- Cùng metric và cách tổng hợp.
- Cùng random seeds hoặc các seed tương ứng.

Không được để baseline nhận ít feature hơn GNN nếu mục tiêu là đo lợi ích topology. Ngược lại, không được đưa graph-derived features vào baseline rồi mô tả nó như feature-only.

### 4.2. Chỉ fit preprocessing trên train

Ví dụ chuẩn hóa node features:
- Fit mean/std trên node train (hoặc tập huấn luyện hợp lệ theo protocol).
- Áp dụng cùng phép biến đổi lên validation/test.
- Không fit scaler trên toàn bộ node nếu mục tiêu là inductive holdout và phân phối test không được biết trước.

Với transductive protocol, việc dùng feature không nhãn của toàn graph có thể được cho phép, nhưng phải ghi rõ. Để so sánh chặt chẽ, nên báo cả protocol và nguồn thống kê được dùng.

### 4.3. Ngân sách tuning tương đương

Không nhất thiết hai họ mô hình có cùng số hyperparameter, nhưng cần ngân sách lựa chọn hợp lý:
- Cùng số trial hoặc thời gian tuning gần tương đương.
- Cùng validation folds.
- Cùng nguyên tắc early stopping.
- Không xem test để chọn hidden dimension, depth, dropout hoặc learning rate.
- Báo cấu hình tốt nhất và số lần thử.

Nếu GNN được tune 100 cấu hình còn baseline chỉ chạy một cấu hình mặc định, kết quả không thể được xem là so sánh công bằng.

### 4.4. Kiểm soát khác biệt do seed

GNN thường nhạy với random initialization, split, neighbor sampling và thứ tự batch. Hãy chạy nhiều seed (ví dụ 5–10 nếu ngân sách cho phép), báo:
- Mean và standard deviation.
- Median và khoảng phân vị nếu phân phối lệch.
- Confidence interval khi có đủ đơn vị độc lập.
- Số lần chạy và cách chọn checkpoint.

Nếu có nhiều node tương quan mạnh trong cùng graph, không nên bootstrap node độc lập để tạo CI như thể chúng độc lập. Cân nhắc bootstrap theo graph, component, source entity hoặc group phù hợp với mục tiêu tổng quát hóa.

## 5. Baseline thực hành cho node classification

Ta minh họa bài toán node classification với:
- Ma trận node features X.
- Nhãn node y.
- Danh sách cạnh edge_index.
- Các mask train/validation/test được tạo trước.

Baseline MLP chỉ dùng X. GCN dùng cả X và edge_index. Cả hai tính cross-entropy trên đúng train nodes và chọn checkpoint bằng validation macro-F1.

### 5.1. Mô hình MLP feature-only

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


class FeatureMLP(nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes, dropout=0.5):
        super().__init__()
        self.fc1 = nn.Linear(in_channels, hidden_channels)
        self.fc2 = nn.Linear(hidden_channels, num_classes)
        self.dropout = dropout

    def forward(self, x, edge_index=None):
        # edge_index được bỏ qua: mô hình không dùng graph structure.
        x = self.fc1(x)
        x = F.relu(x)
        x = F.dropout(x, p=self.dropout, training=self.training)
        return self.fc2(x)
```

### 5.2. GCN dùng message passing

```python
from torch_geometric.nn import GCNConv


class NodeGCN(nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes, dropout=0.5):
        super().__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, num_classes)
        self.dropout = dropout

    def forward(self, x, edge_index):
        x = self.conv1(x, edge_index)
        x = F.relu(x)
        x = F.dropout(x, p=self.dropout, training=self.training)
        return self.conv2(x, edge_index)
```

GCN ở ví dụ này dùng adjacency trong mỗi lớp. Với graph có edge weights, edge types, hướng hoặc thời gian, cần chọn kiến trúc/layer hỗ trợ đúng các thuộc tính đó; không tự ý bỏ các đặc tính quan hệ quan trọng khi chuyển thành edge_index không trọng số.

### 5.3. Một vòng train và validation chung

Giả sử data là PyG Data object có:
- data.x: node feature tensor.
- data.edge_index: graph edges.
- data.y: class IDs.
- data.train_mask, data.val_mask, data.test_mask: Boolean masks cùng chiều node.

Cần bảo đảm masks không chồng lấn về label supervision. Trong transductive setting, GCN được phép nhìn graph theo protocol, nhưng loss chỉ tính trên train labels.

```python
from sklearn.metrics import f1_score, balanced_accuracy_score


def forward_model(model, data):
    return model(data.x, data.edge_index)


def train_one_epoch(model, data, optimizer):
    model.train()
    optimizer.zero_grad(set_to_none=True)

    logits = forward_model(model, data)
    loss = F.cross_entropy(
        logits[data.train_mask],
        data.y[data.train_mask],
    )

    loss.backward()
    optimizer.step()
    return float(loss.detach())


@torch.no_grad()
def evaluate_split(model, data, mask):
    model.eval()
    logits = forward_model(model, data)
    predictions = logits[mask].argmax(dim=-1)
    targets = data.y[mask]

    return {
        "macro_f1": f1_score(
            targets.cpu().numpy(),
            predictions.cpu().numpy(),
            average="macro",
            zero_division=0,
        ),
        "balanced_accuracy": balanced_accuracy_score(
            targets.cpu().numpy(),
            predictions.cpu().numpy(),
        ),
    }
```

Để chạy MLP, ta có thể giữ cùng hàm train/evaluate vì FeatureMLP.forward chấp nhận edge_index nhưng không dùng nó. Như vậy hai mô hình dùng cùng masks và loss code.

### 5.4. Huấn luyện và chọn checkpoint bằng validation

```python
def fit_with_validation(model, data, epochs=200, lr=1e-2, weight_decay=5e-4):
    optimizer = torch.optim.Adam(
        model.parameters(),
        lr=lr,
        weight_decay=weight_decay,
    )

    best_val_f1 = float("-inf")
    best_state = None
    best_epoch = None

    for epoch in range(1, epochs + 1):
        train_loss = train_one_epoch(model, data, optimizer)
        val_metrics = evaluate_split(model, data, data.val_mask)

        if val_metrics["macro_f1"] > best_val_f1:
            best_val_f1 = val_metrics["macro_f1"]
            best_epoch = epoch
            best_state = {
                key: value.detach().cpu().clone()
                for key, value in model.state_dict().items()
            }

    if best_state is None:
        raise RuntimeError("Không tạo được checkpoint validation")

    model.load_state_dict(best_state)
    test_metrics = evaluate_split(model, data, data.test_mask)

    return {
        "best_epoch": best_epoch,
        "best_val_macro_f1": best_val_f1,
        "test": test_metrics,
    }
```

Ví dụ khởi tạo hai mô hình với cùng hidden size và dropout:

```python
num_features = data.x.size(-1)
# num_classes lấy từ schema bài toán, không suy ra từ test labels.
num_classes = NUM_CLASSES
hidden_channels = 64

mlp = FeatureMLP(
    num_features, hidden_channels, num_classes
).to(data.x.device)

gcn = NodeGCN(
    num_features, hidden_channels, num_classes
).to(data.x.device)

mlp_result = fit_with_validation(mlp, data)
gcn_result = fit_with_validation(gcn, data)

print("MLP:", mlp_result)
print("GCN:", gcn_result)
```

Đây là skeleton minh họa cho một graph và một split. Cần tạo lại model/optimizer cho từng seed; nếu dùng nhiều graph, batch hoặc neighbor sampling, vòng lặp phải thích ứng với loader tương ứng. Không dùng test metric để chọn seed tốt nhất.

### 5.5. Chuẩn hóa feature đúng cách

Nếu feature có scale khác nhau, có thể fit scaler trên train nodes:

```python
from sklearn.preprocessing import StandardScaler

train_idx = data.train_mask.cpu().numpy()
scaler = StandardScaler()

x_np = data.x.detach().cpu().numpy()
scaler.fit(x_np[train_idx])

x_scaled = scaler.transform(x_np)
data.x = torch.tensor(
    x_scaled,
    dtype=torch.float32,
    device=data.x.device,
)
```

Trong ví dụ transductive, scaler fit trên train nodes rồi áp dụng lên toàn graph. Nếu protocol cho phép dùng feature distribution không nhãn của toàn graph, có thể thiết kế một biến thể riêng và báo rõ; không trộn hai protocol trong cùng bảng kết quả.

## 6. Baseline mạnh hơn MLP

Một kết quả GNN chỉ vượt MLP không có nghĩa nó vượt mọi phương pháp không dùng graph. Với dữ liệu tabular, nên cân nhắc:
- Logistic Regression với regularization.
- Random Forest.
- Gradient Boosting (XGBoost, LightGBM hoặc CatBoost).
- MLP có tuning phù hợp.
- Một baseline đơn giản theo domain.

Nếu dùng cây tăng cường, cần đảm bảo các node có cùng feature columns và cùng train/validation/test nodes. Tuning cũng phải dùng validation giống GNN.

### 6.1. Feature-only với scikit-learn

Ví dụ Logistic Regression và Random Forest:

```python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score

X_np = data.x.detach().cpu().numpy()
y_np = data.y.detach().cpu().numpy()

train_idx = data.train_mask.cpu().numpy()
val_idx = data.val_mask.cpu().numpy()
test_idx = data.test_mask.cpu().numpy()

linear_model = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        max_iter=2000,
        class_weight="balanced",
    ),
)
linear_model.fit(X_np[train_idx], y_np[train_idx])

val_pred = linear_model.predict(X_np[val_idx])
print(
    "Logistic validation macro-F1:",
    f1_score(y_np[val_idx], val_pred, average="macro"),
)

forest = RandomForestClassifier(
    n_estimators=500,
    min_samples_leaf=2,
    class_weight="balanced_subsample",
    random_state=42,
    n_jobs=-1,
)
forest.fit(X_np[train_idx], y_np[train_idx])

forest_val_pred = forest.predict(X_np[val_idx])
print(
    "Random Forest validation macro-F1:",
    f1_score(y_np[val_idx], forest_val_pred, average="macro"),
)
```

Trong một nghiên cứu đầy đủ, chọn hyperparameter bằng validation hoặc inner CV, sau đó đánh giá test đúng một lần. Không chọn mô hình bằng test score.

## 7. Ablation: đo phần đóng góp của cấu trúc graph

Một bảng so sánh cơ bản nên có nhiều hàng hơn “MLP vs GCN”.

| Biến thể | Node features | Graph topology | Mục đích |
| --- | --- | --- | --- |
| Majority baseline | Không | Không | Mốc tối thiểu |
| Logistic Regression | Có | Không | Tín hiệu tuyến tính từ node attributes |
| MLP | Có | Không | Tín hiệu phi tuyến từ node attributes |
| Tree/Boosting | Có | Không | Baseline tabular mạnh |
| Graph-feature MLP | Có + graph statistics | Không dùng adjacency khi inference | Đo lợi ích feature graph đã trích xuất |
| GNN | Có | Có | Đo lợi ích message passing |
| GNN no-edge/self-only | Có | Không có neighbor edges | Ablation topology trong cùng kiến trúc |
| GNN rewired graph | Có | Có nhưng topology bị xáo trộn có kiểm soát | Kiểm tra topology thật có ý nghĩa hay không |

### 7.1. Graph statistics baseline

Có thể bổ sung degree, clustering coefficient, PageRank hoặc centrality thành node features rồi dùng MLP/Boosting. Cần phân biệt:
- **Feature-only thuần:** chỉ dùng thuộc tính node gốc.
- **Graph-derived tabular baseline:** dùng thống kê graph được tính trước, nhưng mô hình dự đoán không message-pass.
- **GNN:** học biểu diễn bằng cách truyền thông tin qua adjacency.

Graph statistics cũng phải được tính từ graph hợp lệ tại thời điểm inference. Nếu tính centrality trên graph tương lai hoặc graph có test edges không được phép biết, baseline này cũng bị leakage.

### 7.2. No-edge ablation

Cho GNN chạy mà không có cạnh neighbor (hoặc chỉ còn self-loop) để kiểm tra hiệu quả đến từ topology. Nếu no-edge GNN gần bằng GNN đầy đủ, message passing có thể không đóng góp nhiều; tuy nhiên cần bảo đảm kiến trúc no-edge vẫn có đường biến đổi node features tương đương.

### 7.3. Shuffled/rewired edges

Một phép thử mạnh hơn là thay topology bằng graph ngẫu nhiên có kiểm soát:
- Giữ số node.
- Có thể giữ degree sequence gần như nguyên vẹn bằng degree-preserving rewiring.
- Giữ self-loop policy nhất quán.
- Giữ cùng node features, labels và split.
- Chạy nhiều graph rewiring seeds.

Nếu GNN trên graph thật tốt hơn rõ rệt so với graph rewired, đó là bằng chứng topology cụ thể có ích. Nếu điểm số tương tự, GNN có thể chủ yếu dựa vào node features hoặc chỉ cần một dạng neighborhood mixing chung. Không nên kết luận nhân quả chỉ từ một phép thử rewiring; topology có thể gắn với feature/label theo nhiều cách.

## 8. Homophily, heterophily và khi nào GNN có thể không thắng

### 8.1. Homophily

Homophily là xu hướng node nối với node có nhãn hoặc thuộc tính tương tự. Một chỉ số đơn giản cho node classification có nhãn:

$$
h=
\frac{|\{(u,v)\in E:y_u=y_v\}|}{|E|}.
$$

Chỉ số này cần tính trên tập cạnh và nhãn được phép dùng theo protocol; không dùng test labels để chọn mô hình. Với graph vô hướng, cần tránh đếm hai hướng không nhất quán.

Khi graph có homophily cao, aggregation từ neighbor có thể giúp làm mượt biểu diễn và tăng hiệu quả dự đoán.

### 8.2. Heterophily

Trong graph heterophilous, node thường kết nối tới node có nhãn khác. Một GCN đơn giản lấy trung bình thông tin neighbor có thể làm mất tín hiệu phân biệt.

Ví dụ:
- Giao dịch gian lận thường kết nối với tài khoản bình thường.
- Một protein tương tác với protein có chức năng khác.
- Trong mạng vai trò, node kết nối với vai trò bổ trợ.

GNN vẫn có thể học trong heterophily, nhưng cần kiến trúc, relation features hoặc aggregation phù hợp. Hãy so với baseline feature-only và thử kiến trúc xử lý heterophily thay vì giả định mọi neighbor đều giống node trung tâm.

### 8.3. Các lý do khác khiến GNN kém hơn

- Graph thiếu cạnh hoặc cạnh sai.
- Cạnh có hướng nhưng bị biến thành vô hướng.
- Quan hệ có nhiều loại nhưng bị gộp chung.
- Neighbor quá nhiều khiến sampling nhiễu.
- Số layer quá sâu gây over-smoothing hoặc over-squashing.
- Node features đã chứa gần hết thông tin nhãn.
- Dữ liệu train quá ít để học message passing ổn định.
- Graph thay đổi nhanh hơn lịch cập nhật model.
- Baseline tabular được tuning tốt hơn hoặc phù hợp hơn với dữ liệu.

## 9. Leakage đặc thù trong graph learning

Graph có nhiều đường rò rỉ không xuất hiện trong bảng dữ liệu độc lập.

### 9.1. Target leakage qua edge construction

Nếu cạnh được tạo từ nhãn hoặc thông tin hậu nghiệm, mô hình có thể đọc gián tiếp đáp án. Ví dụ:
- Nối hai tài khoản nếu sau này cùng bị điều tra.
- Tạo edge giữa các node có cùng label được gán sau sự kiện.
- Dùng similarity từ embedding đã huấn luyện trên test labels.

Graph construction phải dựa trên dữ liệu có sẵn tại thời điểm dự báo và không dùng target tương lai.

### 9.2. Link leakage qua reverse edges

Với graph vô hướng, một cạnh thường được lưu thành hai cột trong edge_index: $(u,v)$ và $(v,u)$. Khi holdout cạnh $(u,v)$ cho test, phải loại cả hai hướng khỏi message-passing graph. Nếu giữ reverse edge, GNN đã nhìn thấy cạnh cần dự đoán.

### 9.3. Duplicate node và entity resolution

Cùng một thực thể có thể xuất hiện dưới nhiều node ID do:
- Ghép nhiều nguồn dữ liệu.
- Alias hoặc tài khoản phụ.
- Bản ghi trùng.
- Node được snapshot ở nhiều thời điểm.

Nếu các node đại diện cùng entity nằm ở train và test, kết quả inductive có thể lạc quan. Cần group split theo entity gốc nếu deployment cần thực thể mới.

### 9.4. Temporal leakage trong dynamic graph

Với graph thay đổi theo thời gian, cạnh có timestamp chỉ được dùng nếu đã tồn tại tại forecast origin. Không dùng neighbor hoặc edge features được tạo sau origin. Khi đánh giá link prediction tương lai, train adjacency chỉ gồm cạnh đã xuất hiện trước cutoff.

### 9.5. Test features có được dùng không?

Câu trả lời phụ thuộc protocol:
- Transductive: test node features và topology có thể được dùng nếu thực tế biết trước, nhưng test labels không được dùng.
- Inductive: node test chưa được đưa vào fit graph/model nếu mục tiêu là node mới; inference chỉ dùng thông tin sẵn có khi node xuất hiện.
- Temporal: chỉ dùng features/edges có availability time không muộn hơn origin.

Không nên gắn nhãn mọi việc dùng test features là leakage; phải định nghĩa information available at deployment. Ngược lại, không được gọi protocol là inductive nếu graph test đã được đưa vào quá trình học representation.

## 10. Đánh giá theo tác vụ

### 10.1. Node classification

Metric thường dùng:
- Accuracy: hữu ích khi lớp cân bằng.
- Macro-F1: mỗi lớp có trọng số ngang nhau.
- Balanced accuracy: trung bình recall theo lớp.
- AUROC/PR-AUC: cho bài toán nhị phân hoặc đa nhãn theo protocol phù hợp.

Báo thêm per-class recall, confusion matrix và metric theo nhóm node (component, source, time, degree bucket) khi có ý nghĩa. Không chỉ báo micro accuracy nếu graph có lớp hiếm.

### 10.2. Graph classification

Có thể dùng:
- Accuracy/macro-F1 cho phân loại.
- ROC-AUC/PR-AUC cho nhị phân/multilabel.
- MAE/RMSE cho hồi quy thuộc tính graph.

Baseline graph-level có thể aggregate node features thành mean/max/sum, histogram hoặc thống kê số node/cạnh rồi dùng MLP/Boosting. Cần chú ý graph lớn có nhiều node hơn; pooling sum có thể mã hóa kích thước graph, trong khi mean pooling chuẩn hóa theo số node.

### 10.3. Link prediction

Metric thường dùng:
- ROC-AUC.
- Average Precision (AP).
- Hits@K, MRR hoặc ranking metrics.
- Precision@K/Recall@K nếu quyết định vận hành phụ thuộc top candidates.

Kết quả phụ thuộc negative sampling protocol. Negative samples dễ có thể làm AUC cao nhưng không phản ánh bài toán thật. Hãy định nghĩa cách chọn negative, loại self-loop, xử lý cạnh tồn tại và đánh giá temporal nếu cần.

### 10.4. So sánh theo nhóm và độ bất định

Nếu node trong cùng connected component tương quan mạnh, metric theo từng node không phải mẫu độc lập. Có thể báo:
- Mean/std qua nhiều seeds/splits.
- Macro metric theo graph/component/source entity.
- Bootstrap theo graph hoặc component.
- Kết quả theo degree hoặc nhóm node mới/cũ.

Đơn vị lấy mẫu cho confidence interval phải phù hợp với mục tiêu tổng quát hóa, không tự động là từng node.

## 11. Chi phí và khả năng triển khai

GNN có thể tăng chất lượng nhưng cũng tăng yêu cầu hệ thống.

| Khía cạnh | Feature-only baseline | GNN |
| --- | --- | --- |
| Input | Feature vector | Feature + topology/edge data |
| Tiền xử lý | Feature extraction, scaling | Thêm graph construction, ID mapping, adjacency |
| Train memory | Theo batch/features/model | Thêm graph/neighbor memory và activations |
| Inference | Có thể dự đoán độc lập từng mẫu | Có thể cần neighborhood và graph lookup |
| Node mới | Dự đoán trực tiếp từ features | Cần chính sách kết nối node mới và cập nhật graph |
| Debug | Thường dễ trace feature | Cần trace cả neighbor/message path |
| Serving | Dễ batch/tabular serving | Có thể cần graph store/cache/neighbor sampling |
| Failure mode | Feature drift/missing values | Thêm topology drift, edge quality và missing neighbors |

Báo cáo nên có:
- Số tham số.
- Thời gian train và số epoch/step.
- Peak CPU/GPU memory.
- Latency inference theo batch hoặc node.
- Chi phí xây dựng/cập nhật graph.
- Kích thước graph và số neighbor trung bình.
- Throughput khi graph lớn.
- Chi phí lưu trữ và truy vấn adjacency.

Một cải thiện nhỏ về macro-F1 có thể không đáng nếu GNN tăng nhiều lần độ trễ và chi phí vận hành. Ngược lại, trong fraud detection hoặc recommendation, một cải thiện nhỏ ở top-K có thể tạo giá trị lớn; metric phải gắn với quyết định nghiệp vụ.

## 12. Cách đọc kết quả so sánh

Giả sử có bảng kết quả:

| Model | Macro-F1 | Balanced accuracy | Train time | Inference latency |
| --- | ---: | ---: | ---: | ---: |
| Logistic Regression | 0.71 | 0.70 | 8 s | 1 ms |
| MLP | 0.76 | 0.75 | 22 s | 2 ms |
| Random Forest | 0.77 | 0.76 | 40 s | 4 ms |
| GCN | 0.81 | 0.80 | 65 s | 9 ms |

Đây chỉ là số liệu minh họa, không phải kết quả benchmark thực tế. Có thể diễn giải:
- GCN có macro-F1 cao nhất trong bảng.
- GCN tăng 0.04 so với Random Forest, nhưng latency cao hơn.
- Cần lặp nhiều seeds để biết chênh lệch có ổn định không.
- Cần kiểm tra shuffled-edge/no-edge ablation để xác định topology có đóng góp.
- Nếu deployment cần latency rất thấp, Random Forest hoặc MLP có thể là lựa chọn phù hợp hơn tùy ngưỡng chất lượng.

Không nên nói GNN “tốt hơn” chỉ từ một con số. Hãy báo protocol, split, seed, metric, độ bất định và chi phí.

## 13. Checklist so sánh GNN với baseline

### Bài toán và split
- [ ] Định nghĩa node/edge/graph và target.
- [ ] Xác định transductive, inductive hay temporal.
- [ ] Split theo đúng đơn vị deployment.
- [ ] Loại duplicate entity hoặc graph cùng nguồn qua split.
- [ ] Với link prediction, loại target edge và reverse edge khỏi message-passing graph.

### Baseline và GNN
- [ ] Có majority baseline.
- [ ] Có baseline tuyến tính như Logistic Regression.
- [ ] Có baseline phi tuyến như MLP hoặc Gradient Boosting.
- [ ] GNN dùng cùng node features và label split.
- [ ] Ghi rõ graph-derived features nếu baseline có dùng.
- [ ] Kiểm tra edge direction/type/weight và graph construction.

### Tuning và đánh giá
- [ ] Ngân sách tuning tương đương.
- [ ] Early stopping dựa trên validation.
- [ ] Test chỉ dùng đánh giá cuối.
- [ ] Chạy nhiều seed/split.
- [ ] Báo macro/micro metrics và per-class results.
- [ ] Làm no-edge/shuffled-edge ablation khi cần xác nhận lợi ích topology.
- [ ] Báo chi phí train, memory, inference và graph preprocessing.

## 14. Bài tập tự kiểm tra

### Bài 1 — Xác định baseline

Một graph có 50.000 node, mỗi node có 40 numeric features và nhãn nhị phân. Hãy chọn ít nhất ba baseline không dùng graph structure và giải thích mỗi baseline giúp trả lời câu hỏi gì.

### Bài 2 — Transductive hay inductive?

Một benchmark đưa toàn bộ node features và edge_index vào model ngay từ đầu, nhưng chỉ cung cấp train labels. Test labels được giữ kín. Đây là protocol nào? Điều gì được phép và không được phép dùng?

### Bài 3 — Công bằng đầu vào

GNN dùng node features và adjacency. MLP chỉ dùng 10 trong 40 feature vì người viết code bỏ sót cột. Nếu GNN đạt điểm cao hơn, có thể kết luận topology hữu ích không? Cần sửa thí nghiệm thế nào?

### Bài 4 — Link leakage

Một cạnh vô hướng giữa node A và B được holdout làm test edge. edge_index vẫn chứa cạnh B→A. Vì sao đây là leakage? Cần loại những phần tử nào?

### Bài 5 — Ablation topology

GCN đạt macro-F1 0.82, MLP đạt 0.79, GCN trên graph rewired đạt 0.81. Nêu hai giả thuyết có thể giải thích kết quả và hai phép kiểm tra tiếp theo.

### Bài 6 — Homophily và heterophily

Một graph gian lận có nhiều tài khoản gian lận kết nối với tài khoản bình thường. Vì sao GCN dùng mean aggregation có thể không phù hợp? Đề xuất hướng thử nghiệm.

### Bài 7 — Graph classification split

Bạn có 5.000 graph phân tử, trong đó nhiều graph là conformer/augmentation từ cùng một molecule. Vì sao random split theo graph ID có thể lạc quan? Nên group theo đơn vị nào?

### Bài 8 — Chọn mô hình triển khai

MLP đạt macro-F1 0.78 với latency 2 ms; GNN đạt 0.80 với latency 18 ms và cần truy vấn graph store. Hãy nêu các yếu tố cần cân nhắc trước khi chọn mô hình cho production.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Majority baseline tạo mốc tối thiểu; Logistic Regression kiểm tra tín hiệu tuyến tính; MLP kiểm tra quan hệ phi tuyến từ 40 features; Random Forest/Gradient Boosting là baseline tabular mạnh. Tất cả phải dùng cùng split và feature columns.

**Bài 2:** Đây là transductive node classification nếu topology và features của test node thực sự được biết tại thời điểm inference. Có thể dùng cấu trúc/feature không nhãn theo protocol, nhưng không dùng test labels để train, chọn checkpoint hoặc xây feature target-derived.

**Bài 3:** Không thể quy kết lợi ích cho topology vì thông tin đầu vào không ngang nhau. Cho MLP dùng cùng 40 node features, giữ cùng split, preprocessing và ngân sách tuning rồi chạy lại.

**Bài 4:** Cạnh B→A chính là biểu diễn ngược của cạnh A→B. Phải loại cả hai hướng khỏi adjacency dùng message passing ở train/validation/test edge prediction theo protocol holdout.

**Bài 5:** Có thể GCN chủ yếu học node features; hoặc rewiring vẫn giữ degree/neighbor mixing đủ để giữ phần lớn tín hiệu. Tiếp theo chạy no-edge/self-only, nhiều rewiring seeds, degree-preserving rewiring và kiểm tra chất lượng edge/feature leakage.

**Bài 6:** Neighbor có thể mang nhãn khác, mean aggregation làm trộn tín hiệu phân biệt. Kiểm tra homophily theo protocol; thử relation-aware/heterophily-capable GNN, edge features, hoặc feature-only baseline mạnh.

**Bài 7:** Các conformer/augmentation từ cùng molecule tương quan và có thể gần trùng. Group split theo molecule/source compound ID, giữ mọi conformer/biến thể cùng một split.

**Bài 8:** Cân nhắc giá trị của mức cải thiện 0.02, độ ổn định qua seeds, latency SLA, graph store availability, chi phí cập nhật topology, memory, throughput, độ tin cậy và khả năng giải thích. Chọn theo mục tiêu vận hành và ngưỡng chất lượng, không chỉ metric đơn lẻ.

</details>

## 15. Tài liệu tham khảo

- [Semi-Supervised Classification with Graph Convolutional Networks](https://arxiv.org/abs/1609.02907): GCN và semi-supervised node classification.
- [Inductive Representation Learning on Large Graphs (GraphSAGE)](https://arxiv.org/abs/1706.02216): học biểu diễn inductive bằng neighborhood aggregation.
- [How Powerful are Graph Neural Networks?](https://arxiv.org/abs/1810.00826): phân tích khả năng biểu diễn của GNN.
- [A Survey on Graph Neural Networks](https://arxiv.org/abs/1901.00596): tổng quan kiến trúc và ứng dụng GNN.
- [PyTorch Geometric](https://pytorch-geometric.readthedocs.io/): thư viện xây dựng và huấn luyện GNN.
- [OGB: Open Graph Benchmark](https://ogb.stanford.edu/): benchmark và protocol đánh giá cho graph machine learning.

Benchmark và thư viện có thể định nghĩa split khác nhau. Luôn đọc protocol của dataset, xác định thông tin có sẵn lúc triển khai và kiểm tra edge/label leakage trước khi so sánh.

## Tổng kết

GNN bổ sung khả năng khai thác quan hệ bằng message passing, còn baseline feature-only dự đoán từ thuộc tính riêng của từng mẫu. So sánh hai loại mô hình giúp đo phần giá trị tăng thêm do topology mang lại. Để kết luận đáng tin cậy, cần giữ cùng task, node features, split, metric và ngân sách tuning; phân biệt transductive, inductive, graph-level và link prediction; đồng thời kiểm tra leakage từ graph construction, reverse edges, duplicate entities và thời gian.

Một nghiên cứu tốt không chỉ báo GNN đạt điểm cao hơn. Nó còn cho thấy topology thật sự đóng góp qua ablation, kết quả ổn định qua nhiều seed, chi phí triển khai chấp nhận được và protocol phản ánh đúng dữ liệu sẽ có trong production. Nếu baseline đơn giản đạt tương đương, đó cũng là một kết quả có giá trị: nó cho biết cấu trúc graph chưa tạo thêm lợi ích đủ lớn trong điều kiện đang xét.

