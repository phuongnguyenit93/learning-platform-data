# Xây dựng baseline MLP cho dữ liệu bảng và dữ liệu đã trích đặc trưng

**MLP (Multilayer Perceptron)** là mạng nơ-ron truyền thẳng gồm các lớp tuyến tính và hàm kích hoạt phi tuyến. Với dữ liệu bảng hoặc vector đặc trưng đã được trích xuất, MLP là một **baseline có thể huấn luyện, đo lường và tái lập** trước khi thử các kiến trúc phức tạp hơn. Baseline giúp trả lời câu hỏi thực nghiệm: *Một mạng truyền thẳng nhỏ có học được quan hệ hữu ích từ bộ đặc trưng này và có tốt hơn một mô hình đơn giản hay không?*

Trong phạm vi module **AI_DEEP_LEARNING**, cùng một quy trình baseline có thể áp dụng cho dữ liệu bảng trực tiếp, embedding văn bản, đặc trưng ảnh/âm thanh, vector biểu diễn chuỗi thời gian và biểu diễn cấp đồ thị. Điều thay đổi là **cách tạo đặc trưng và cách chia dữ liệu**; các bước thiết kế mô hình, tối ưu và đánh giá đều cần tuân thủ một thí nghiệm công bằng.

Sau bài học, người học có thể:

- Xác định đầu vào, đầu ra, kiến trúc và số tham số của một MLP baseline.
- Chuẩn bị đặc trưng số, đặc trưng phân loại và vector trích sẵn mà không làm rò rỉ dữ liệu validation/test.
- Huấn luyện MLP phân loại nhị phân với PyTorch bằng một ví dụ độc lập, có cả train/validation/test.
- So sánh MLP với baseline đoán lớp phổ biến và mô hình tuyến tính, dùng metric phù hợp với mất cân bằng lớp.
- Nhận diện overfitting, underfitting, sai lệch do chia dữ liệu và giới hạn của MLP khi dùng embedding hoặc đặc trưng có cấu trúc.

## 1. Baseline MLP là gì và dùng khi nào?

### 1.1. Từ vector đầu vào đến dự đoán

Với mỗi mẫu, giả sử ta có vector đặc trưng \(\boldsymbol{x}\in\mathbb{R}^d\). Một MLP có hai lớp ẩn có thể viết:

\[
\begin{aligned}
\boldsymbol{h}_1 &= \operatorname{ReLU}(W_1\boldsymbol{x}+\boldsymbol{b}_1),\\
\boldsymbol{h}_2 &= \operatorname{ReLU}(W_2\boldsymbol{h}_1+\boldsymbol{b}_2),\\
z &= W_3\boldsymbol{h}_2+b_3.
\end{aligned}
\]

Với phân loại nhị phân, đầu ra \(z\in\mathbb{R}\) là một **logit**. Xác suất dự đoán lớp dương là \(p=\sigma(z)=1/(1+e^{-z})\). Trong lúc huấn luyện bằng `BCEWithLogitsLoss`, ta truyền **logit** trực tiếp cho hàm mất mát, không tự thêm sigmoid ở lớp cuối.

~~~mermaid
flowchart LR
    A["Vector đặc trưng d chiều"] --> B["Linear(d, 64)"]
    B --> C["ReLU + Dropout"]
    C --> D["Linear(64, 32)"]
    D --> E["ReLU + Dropout"]
    E --> F["Linear(32, 1)"]
    F --> G["Logit"]
    G --> H["Sigmoid khi suy luận"]
~~~

Với lớp tuyến tính \(d_{\mathrm{in}}\to d_{\mathrm{out}}\), số tham số là \(P=(d_{\mathrm{in}}+1)d_{\mathrm{out}}\), gồm ma trận trọng số và bias. Chẳng hạn mạng \(20\to64\to32\to1\) có:

\[
(20+1)\cdot64+(64+1)\cdot32+(32+1)\cdot1
=1344+2080+33=\boxed{3457\text{ tham số}}.
\]

Số tham số tăng khi tăng chiều embedding hoặc kích thước các lớp ẩn. Với tập dữ liệu nhỏ, một MLP quá lớn có thể ghi nhớ tập huấn luyện và dự đoán kém trên dữ liệu mới.

### 1.2. Hai kiểu đầu vào phù hợp

| Kiểu đầu vào | Ví dụ | Hình dạng cho MLP | Lưu ý |
| --- | --- | --- | --- |
| Dữ liệu bảng | Doanh số, thông số cảm biến, thuộc tính giao dịch, chỉ số máy móc | Một hàng sau tiền xử lý = một vector \(d\) chiều | Xử lý thiếu dữ liệu, thang đo, phân loại và dữ liệu theo nhóm/thời gian. |
| Đặc trưng trích sẵn | Embedding ảnh từ encoder cố định, vector âm thanh, embedding câu, đặc trưng cửa sổ thời gian, graph embedding | Một mẫu = một vector \(d\) chiều có kích thước cố định | Kiểm soát phiên bản encoder, chiến lược pooling và cách trích đặc trưng giữa các tập. |

MLP nhận **vector có kích thước cố định**. Nếu đầu vào là ảnh thô, chuỗi token, sóng âm thanh hoặc đồ thị có cấu trúc, cần chuyển sang vector bằng phép biến đổi đã định nghĩa hoặc dùng kiến trúc phù hợp hơn như CNN, Transformer hay GNN. Đưa trực tiếp ID token hoặc ID danh mục vào MLP dưới dạng số liên tục thường tạo quan hệ thứ tự không có ý nghĩa.

### 1.3. Baseline cần có đối chứng

Gọi một mô hình là baseline không có nghĩa nó phải là mô hình kém nhất. Một thí nghiệm hữu ích thường bắt đầu với:

1. **Dummy baseline:** đoán theo tần suất lớp trong train, để biết mức nền.
2. **Baseline tuyến tính:** Logistic Regression cho phân loại, hoặc Linear/Ridge Regression cho hồi quy.
3. **MLP nhỏ:** một hoặc hai lớp ẩn, có chuẩn hóa đặc trưng và regularization đơn giản.
4. **Mô hình bổ sung phù hợp:** chẳng hạn Random Forest hoặc gradient boosting cho dữ liệu bảng nếu cần mở rộng so sánh.

So sánh trên **cùng cách chia dữ liệu, cùng nhãn và cùng metric**. MLP không mặc nhiên vượt mô hình cây trên dữ liệu bảng; MLP đáng thử khi có đủ dữ liệu và quan hệ phi tuyến, hoặc khi đầu vào đã là embedding do một encoder tốt tạo ra.

## 2. Định nghĩa bài toán và giao thức đánh giá

### 2.1. Xác định đầu ra trước khi chọn loss

| Bài toán | Đầu ra MLP | Loss thường dùng | Metric ví dụ |
| --- | --- | --- | --- |
| Phân loại nhị phân | Một logit/mẫu, shape `[B]` hoặc `[B, 1]` | `BCEWithLogitsLoss` | ROC-AUC, PR-AUC, F1, balanced accuracy, log loss |
| Phân loại \(C\) lớp loại trừ nhau | \(C\) logits/mẫu, shape `[B, C]` | `CrossEntropyLoss`; nhãn là chỉ số lớp | Macro-F1, accuracy, log loss |
| Phân loại đa nhãn | \(C\) logits độc lập/mẫu | `BCEWithLogitsLoss` cho từng nhãn | Micro/macro-F1, PR-AUC từng nhãn |
| Hồi quy | Một hoặc nhiều giá trị thực | MSE, MAE hoặc Huber | MAE, RMSE, \(R^2\) khi có ý nghĩa |

Không dùng softmax ở đầu ra khi huấn luyện với `CrossEntropyLoss` của PyTorch: loss đã xử lý logits. Với nhị phân, sigmoid chỉ được dùng để đổi logit sang xác suất lúc báo cáo hoặc suy luận.

### 2.2. Chia train, validation và test

Ba tập có vai trò khác nhau:

- **Train:** fit bộ điền giá trị thiếu, scaler, encoder, MLP và các baseline đối chứng.
- **Validation:** chọn learning rate, độ lớn mạng, số epoch bằng early stopping hoặc chọn ngưỡng dự đoán.
- **Test:** ước lượng kết quả cuối cùng một lần sau khi đã chốt cấu hình.

Với dữ liệu phân loại độc lập và cùng phân phối (*i.i.d.*), có thể chia ngẫu nhiên có giữ tỉ lệ lớp (*stratified split*) theo tỷ lệ **60%/20%/20%**. Nhưng quy tắc chia phải phản ánh cách mô hình sẽ được dùng:

| Dữ liệu có cấu trúc | Cách chia đúng hơn chia ngẫu nhiên từng hàng |
| --- | --- |
| Nhiều giao dịch của cùng khách hàng hoặc nhiều ảnh của cùng vật thể | Chia theo `group_id` để cùng nhóm không xuất hiện ở cả train và test. |
| Dự đoán nhu cầu hoặc tín hiệu theo thời gian | Chia theo thứ tự thời gian; tập đánh giá nằm sau tập huấn luyện. |
| Dữ liệu âm thanh có nhiều đoạn của cùng bản ghi/diễn giả | Chia theo bản ghi/diễn giả phù hợp với mục tiêu tổng quát hóa. |
| Cửa sổ trượt chồng lấp | Chia theo chuỗi nguồn hoặc theo khoảng thời gian trước khi tạo cửa sổ. |
| Nhiều node trong cùng đồ thị | Xác định rõ bài toán transductive/inductive và quy tắc cho phép dùng cấu trúc đồ thị. |

**Rò rỉ dữ liệu** (*data leakage*) thường xảy ra khi fit bộ chuẩn hóa trên toàn bộ dữ liệu, tạo đặc trưng từ thông tin tương lai, mã hóa target qua một cột đầu vào, hoặc cho các bản sao gần giống của cùng mẫu vào train và test. Rò rỉ có thể làm metric tăng rất đẹp trong thí nghiệm nhưng giảm mạnh khi triển khai.

### 2.3. Tiền xử lý chỉ được fit trên train

Với cột số \(x_j\), chuẩn hóa z-score sử dụng:

\[
\widetilde{x}_j=\frac{x_j-\mu_j^{(\mathrm{train})}}
{\sigma_j^{(\mathrm{train})}},
\]

trong đó trung bình và độ lệch chuẩn được tính **chỉ trên tập train**. Khi có giá trị thiếu, thường điền bằng median từ train trước khi chuẩn hóa. Với cột phân loại có số mức vừa phải, có thể điền mode của train rồi one-hot encode, cho phép mức mới trong validation/test được xử lý theo quy ước đã chọn.

Khi one-hot có hàng nghìn hoặc hàng triệu mức, đầu vào trở nên thưa và nhiều chiều. Có thể thử embedding học được cho từng danh mục, hashing hoặc mô hình cây; cần chọn cách mã hóa theo kích thước dữ liệu, độ hiếm và rủi ro các danh mục mới.

## 3. Ví dụ tự chạy: phân loại nhị phân trên dữ liệu bảng

Ta tạo **dữ liệu tổng hợp** với 3.000 mẫu, 12 cột số và một cột phân loại. Nhãn nhị phân có tỉ lệ lớp gần 70/30; một phần ô bị thiếu để thực hành imputation. Dữ liệu chỉ phục vụ minh họa, không phải số liệu từ một hệ thống nghiệp vụ.

Ví dụ sử dụng Python, NumPy, pandas, scikit-learn và PyTorch. Mã dùng API `sparse_output` của `OneHotEncoder` trong scikit-learn 1.2 trở lên. Để dễ kiểm chứng, mô hình chạy trên CPU; có thể chuyển sang GPU sau khi hoàn tất baseline.

### 3.1. Tạo dữ liệu, chia tập và fit bộ tiền xử lý

~~~python
from copy import deepcopy
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch
from sklearn.compose import ColumnTransformer
from sklearn.datasets import make_classification
from sklearn.dummy import DummyClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    f1_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

SEED = 42
torch.manual_seed(SEED)
rng = np.random.default_rng(SEED)

# Tập dữ liệu giả lập, không cần tải từ Internet.
raw, y = make_classification(
    n_samples=3000,
    n_features=12,
    n_informative=8,
    n_redundant=2,
    weights=[0.70, 0.30],
    class_sep=1.0,
    random_state=SEED,
)
num_cols = [f"feature_{i}" for i in range(raw.shape[1])]
cat_cols = ["segment"]
df = pd.DataFrame(raw, columns=num_cols)

# Danh mục minh họa chỉ phụ thuộc đặc trưng có sẵn khi suy luận.
df["segment"] = np.where(
    raw[:, 0] > 0.5,
    "A",
    np.where(raw[:, 1] < -0.5, "B", "C"),
)

# Tạo các ô bị thiếu để luyện xử lý missing values.
missing_numeric = rng.random(raw.shape) < 0.05
df.loc[:, num_cols] = df[num_cols].mask(missing_numeric)
missing_category_rows = rng.choice(len(df), size=120, replace=False)
df.loc[missing_category_rows, "segment"] = np.nan

# 60% train, 20% validation và 20% test; giữ tỷ lệ nhãn.
idx = np.arange(len(df))
train_val_idx, test_idx = train_test_split(
    idx, test_size=0.20, stratify=y, random_state=SEED
)
train_idx, val_idx = train_test_split(
    train_val_idx,
    test_size=0.25,  # 25% của 80% = 20% tổng dữ liệu.
    stratify=y[train_val_idx],
    random_state=SEED,
)

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])
categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(
        handle_unknown="ignore",
        sparse_output=False,
    )),
])
preprocessor = ColumnTransformer(
    transformers=[
        ("num", numeric_pipeline, num_cols),
        ("cat", categorical_pipeline, cat_cols),
    ],
    remainder="drop",
    sparse_threshold=0.0,
)

# Chỉ fit trên train; không fit_transform ở validation/test.
X_train = np.asarray(
    preprocessor.fit_transform(df.iloc[train_idx]),
    dtype=np.float32,
)
X_val = np.asarray(
    preprocessor.transform(df.iloc[val_idx]), dtype=np.float32
)
X_test = np.asarray(
    preprocessor.transform(df.iloc[test_idx]), dtype=np.float32
)
y_train, y_val, y_test = y[train_idx], y[val_idx], y[test_idx]

assert len(X_train) == 1800
assert len(X_val) == len(X_test) == 600
assert X_train.shape[1] == X_val.shape[1] == X_test.shape[1]
assert np.isfinite(X_train).all()
assert np.isfinite(X_val).all()
assert np.isfinite(X_test).all()
print("Số đặc trưng sau mã hóa:", X_train.shape[1])
print("Kích thước train/val/test:", len(y_train), len(y_val), len(y_test))
~~~

Điểm quan trọng nhất của đoạn mã là **thứ tự xử lý**: chia chỉ số trước, sau đó gọi `fit_transform` trên train và chỉ gọi `transform` trên validation/test. Nếu fit imputer/scaler/one-hot trên toàn bộ bảng trước khi chia, kết quả đánh giá không còn phản ánh đúng pipeline triển khai.

### 3.2. Định nghĩa MLP nhỏ với logits

Ta dùng hai lớp ẩn 64 và 32 đơn vị, kích hoạt ReLU, Dropout và một logit đầu ra. Mô hình nhỏ đủ để huấn luyện nhanh và vẫn có khả năng học quan hệ phi tuyến.

~~~python
class MLP(nn.Module):
    def __init__(self, input_dim):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 64),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(32, 1),
        )

    def forward(self, x):
        # Output shape [B], chưa qua sigmoid.
        return self.net(x).squeeze(-1)


model_example = MLP(X_train.shape[1])
n_parameters = sum(p.numel() for p in model_example.parameters())
print("Số tham số học được:", n_parameters)
~~~

Với `BCEWithLogitsLoss`, nhãn được chuyển thành số thực `float32` trong khoảng 0–1 và có cùng shape `[B]` với logit. Kích thước batch \(B\) thay đổi tùy batch cuối nhưng chiều đặc trưng phải cố định.

### 3.3. Huấn luyện với validation và early stopping

Hàm dưới đây dùng AdamW, mini-batch, early stopping theo validation loss và **khôi phục trọng số tốt nhất**. Không dùng test trong vòng lặp chọn epoch.

~~~python
def train_mlp(X_tr, y_tr, X_va, y_va, seed=42):
    torch.manual_seed(seed)
    model = MLP(input_dim=X_tr.shape[1])
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=1e-3, weight_decay=1e-3
    )
    criterion = nn.BCEWithLogitsLoss()

    train_data = TensorDataset(
        torch.from_numpy(np.asarray(X_tr, dtype=np.float32)),
        torch.from_numpy(np.asarray(y_tr, dtype=np.float32)),
    )
    train_loader = DataLoader(
        train_data,
        batch_size=64,
        shuffle=True,
        generator=torch.Generator().manual_seed(seed),
    )
    val_features = torch.from_numpy(
        np.asarray(X_va, dtype=np.float32)
    )
    val_targets = torch.from_numpy(
        np.asarray(y_va, dtype=np.float32)
    )

    best_loss = float("inf")
    best_epoch = -1
    best_state = deepcopy(model.state_dict())
    epochs_without_improvement = 0
    patience = 15

    for epoch in range(1, 151):
        model.train()   # Bật Dropout trong huấn luyện.
        train_loss_sum = 0.0

        for features, targets in train_loader:
            optimizer.zero_grad(set_to_none=True)
            logits = model(features)
            loss = criterion(logits, targets)
            loss.backward()
            optimizer.step()
            train_loss_sum += loss.item() * len(targets)

        train_loss = train_loss_sum / len(train_data)

        model.eval()    # Tắt Dropout khi đánh giá.
        with torch.inference_mode():
            val_logits = model(val_features)
            val_loss = criterion(val_logits, val_targets).item()

        if not np.isfinite(val_loss):
            raise ValueError("Validation loss không hữu hạn.")

        if val_loss < best_loss - 1e-5:
            best_loss = val_loss
            best_epoch = epoch
            best_state = deepcopy(model.state_dict())
            epochs_without_improvement = 0
        else:
            epochs_without_improvement += 1

        if epoch == 1 or epoch % 20 == 0:
            print(
                f"Epoch {epoch:3d} | train={train_loss:.4f}"
                f" | val={val_loss:.4f}"
            )
        if epochs_without_improvement >= patience:
            print("Dừng sớm tại epoch:", epoch)
            break

    model.load_state_dict(best_state)
    model.eval()
    return model, best_epoch, best_loss


model, best_epoch, best_val_loss = train_mlp(
    X_train, y_train, X_val, y_val, seed=SEED
)
print("Epoch tốt nhất:", best_epoch)
print("Validation loss tốt nhất:", round(best_val_loss, 4))
~~~

**Vì sao cần các bước này?** `model.train()` bật những lớp có hành vi huấn luyện như Dropout; `model.eval()` chuyển sang hành vi đánh giá. `optimizer.zero_grad()` ngăn gradient tích lũy ngoài ý muốn. `loss.backward()` tính đạo hàm nhờ quy tắc dây chuyền; `optimizer.step()` cập nhật trọng số. `deepcopy(model.state_dict())` giữ bản chụp tensor tốt nhất để không bị các epoch tiếp theo thay đổi. Nếu chỉ gán `best_state = model.state_dict()` mà không sao chép sâu, các tensor tham chiếu có thể tiếp tục biến đổi theo mô hình.

**Early stopping** là một cách regularization. Tăng số epoch có thể tiếp tục giảm train loss nhưng làm validation loss tăng. Mốc cuối cùng được chọn bằng validation, còn test chưa được dùng.

### 3.4. So sánh với baseline đơn giản trên cùng test

Vì nhãn có phân phối gần 70/30, accuracy có thể gây hiểu lầm: chỉ đoán lớp phổ biến đã có thể đạt độ đúng cao mà bỏ lỡ nhiều mẫu lớp thiểu số. Ta báo cáo balanced accuracy, F1, ROC-AUC và average precision (diện tích dưới đường precision–recall theo cách tính trung bình).

~~~python
def mlp_predict_proba(model, X):
    model.eval()
    tensor = torch.from_numpy(
        np.asarray(X, dtype=np.float32)
    )
    with torch.inference_mode():
        logits = model(tensor)
        return torch.sigmoid(logits).cpu().numpy()


def evaluate_binary(name, y_true, probabilities, threshold=0.50):
    predictions = (probabilities >= threshold).astype(int)
    return {
        "model": name,
        "balanced_accuracy": balanced_accuracy_score(
            y_true, predictions
        ),
        "f1": f1_score(y_true, predictions, zero_division=0),
        "roc_auc": roc_auc_score(y_true, probabilities),
        "average_precision": average_precision_score(
            y_true, probabilities
        ),
    }


dummy = DummyClassifier(strategy="prior")
dummy.fit(X_train, y_train)

linear = LogisticRegression(max_iter=1000, random_state=SEED)
linear.fit(X_train, y_train)

rows = [
    evaluate_binary(
        "Dummy", y_test, dummy.predict_proba(X_test)[:, 1]
    ),
    evaluate_binary(
        "LogisticRegression", y_test,
        linear.predict_proba(X_test)[:, 1]
    ),
    evaluate_binary(
        "MLP", y_test, mlp_predict_proba(model, X_test)
    ),
]
print(pd.DataFrame(rows).round(3).to_string(index=False))
~~~

**Không có điểm số cố định** được hứa hẹn cho ví dụ này: kết quả phải lấy từ lần chạy thực tế. Mọi mô hình cùng nhìn thấy train đã tiền xử lý và cùng được đo trên test. Để so sánh sâu hơn, có thể chọn siêu tham số của Logistic Regression và MLP qua validation hoặc cross-validation rồi mới dùng test một lần. Không chỉnh learning rate, ngưỡng xác suất hoặc số lớp sau khi nhìn vào test.

### 3.5. Lưu baseline để suy luận và kiểm chứng nạp lại

Khi đã chọn xong mô hình, lưu **cả MLP lẫn bộ tiền xử lý đã fit**. MLP chỉ thấy vector số sau mã hóa; nếu mất quy trình tạo vector, không thể tái sử dụng đúng trọng số.

~~~python
artifact_dir = Path("mlp_baseline_artifacts")
artifact_dir.mkdir(parents=True, exist_ok=True)

torch.save(
    {
        "model_state_dict": model.state_dict(),
        "input_dim": X_train.shape[1],
        "threshold": 0.50,
        "seed": SEED,
        "best_epoch": best_epoch,
    },
    artifact_dir / "mlp_weights.pt",
)
joblib.dump(preprocessor, artifact_dir / "preprocessor.joblib")

# Mô phỏng một lần nạp lại từ file.
saved = torch.load(
    artifact_dir / "mlp_weights.pt",
    map_location="cpu",
    weights_only=True,
)
restored_model = MLP(saved["input_dim"])
restored_model.load_state_dict(saved["model_state_dict"])
restored_model.eval()

restored_preprocessor = joblib.load(
    artifact_dir / "preprocessor.joblib"
)
probe_table = df.iloc[test_idx[:5]]
probe = np.asarray(
    restored_preprocessor.transform(probe_table),
    dtype=np.float32,
)
original_prob = mlp_predict_proba(model, X_test[:5])
restored_prob = mlp_predict_proba(restored_model, probe)
np.testing.assert_allclose(
    original_prob, restored_prob, rtol=1e-6, atol=1e-7
)
print("Nạp lại và so khớp 5 mẫu: PASS")
~~~

File `joblib` dùng cơ chế pickle; chỉ nạp artifact do mình tạo hoặc từ nguồn tin cậy. Trong dự án thực, lưu thêm schema cột, tên và thứ tự đặc trưng, phiên bản framework, phiên bản dữ liệu, mã commit, metric validation, nhãn lớp và quy ước tiền xử lý. Việc kiểm tra trên vài mẫu chỉ xác nhận kết quả nạp lại nhất quán; nó không thay thế đánh giá tổng quát hóa trên test.

## 4. Baseline MLP cho vector đặc trưng trích sẵn

### 4.1. Một encoder biến dữ liệu có cấu trúc thành vector

Đầu vào cho MLP có thể là vector \( \boldsymbol{e}=g(\boldsymbol{s})\in\mathbb{R}^d \), được tạo từ dữ liệu gốc \(\boldsymbol{s}\) qua encoder \(g\). Ví dụ:

| Nguồn | Phương pháp trích đặc trưng | Vector đầu vào MLP | Điều cần nhất quán |
| --- | --- | --- | --- |
| Ảnh | Encoder CNN/ViT đã huấn luyện, sau global pooling | Embedding \(d\) chiều/ảnh | Kích thước ảnh, RGB/BGR, resize, normalization, phiên bản encoder. |
| Âm thanh | Thống kê MFCC hoặc encoder âm thanh | Embedding \(d\) chiều/đoạn âm thanh | Sample rate, độ dài/cửa sổ, chuẩn hóa tín hiệu, cách pooling. |
| Văn bản | Embedding câu từ mô hình ngôn ngữ đã đóng băng | Vector \(d\) chiều/văn bản | Tokenizer, max tokens, pooling, phiên bản encoder. |
| Chuỗi thời gian | Đặc trưng thống kê hoặc encoder chuỗi | Vector \(d\) chiều/cửa sổ | Độ dài cửa sổ, tần suất, thông tin tương lai, quy tắc xử lý missing. |
| Đồ thị | Pooling từ node embedding hoặc graph encoder | Vector \(d\) chiều/đồ thị | Node/edge features, cách pooling, phân chia đồ thị và tránh lộ nhãn. |

Khi dùng encoder cố định, MLP học **bộ phân loại trên biểu diễn đã có**, không điều chỉnh encoder. Đây còn gọi là *linear probing* nếu tầng dự đoán chỉ là một lớp tuyến tính; với một MLP nhiều lớp, đó là *MLP probing/head*. Chỉ công bằng khi phân biệt rõ encoder **đóng băng** với encoder được fine-tune, vì fine-tuning cần thêm tham số, tài nguyên và giao thức tối ưu.

Một pipeline chuẩn gồm:

~~~mermaid
flowchart LR
    A["Dữ liệu gốc"] --> B["Chia train/validation/test"]
    B --> C["Encoder cố định cùng phiên bản"]
    C --> D["Vector đặc trưng"]
    D --> E["Fit scaler trên train"]
    E --> F["MLP nhỏ"]
    F --> G["Đánh giá validation/test"]
~~~

Nếu sử dụng encoder đã được huấn luyện sẵn bằng tập dữ liệu công khai, cần kiểm tra liệu dữ liệu đánh giá của bài toán hiện tại đã nằm trong dữ liệu huấn luyện encoder hay chưa. Nếu encoder hoặc một bước chọn đặc trưng được **fit bằng nhãn hay thống kê của toàn bộ dataset hiện tại**, phải coi đó là rò rỉ. Việc cache vector từ một encoder hoàn toàn cố định không yêu cầu fit lại encoder trên train, nhưng phải bảo đảm không dùng nhãn, thông tin tương lai hoặc dữ liệu từ nhóm bị giữ lại theo cách vi phạm bài toán.

### 4.2. Ví dụ vector \(128\) chiều mô phỏng

Để luyện kỹ thuật mà không cần tải encoder lớn, ta tạo vector 128 chiều bằng phép chiếu ngẫu nhiên **cố định**, không học từ nhãn. Phép chiếu này chỉ minh họa giao diện của một feature extractor và **không đại diện cho chất lượng embedding đã tiền huấn luyện**.

Tận dụng các biến `raw`, `y`, `train_idx`, `val_idx`, `test_idx` và hàm `train_mlp` đã định nghĩa ở mục 3:

~~~python
# Phép chiếu cố định, độc lập với nhãn và cách chia tập.
fixed_rng = np.random.default_rng(SEED + 1)
projection = fixed_rng.normal(
    loc=0.0,
    scale=1.0 / np.sqrt(raw.shape[1]),
    size=(raw.shape[1], 128),
)
embeddings = np.asarray(raw @ projection, dtype=np.float32)
assert embeddings.shape == (3000, 128)

embedding_preprocessor = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])
E_train = np.asarray(
    embedding_preprocessor.fit_transform(embeddings[train_idx]),
    dtype=np.float32,
)
E_val = np.asarray(
    embedding_preprocessor.transform(embeddings[val_idx]),
    dtype=np.float32,
)
E_test = np.asarray(
    embedding_preprocessor.transform(embeddings[test_idx]),
    dtype=np.float32,
)

embedding_model, embedding_epoch, embedding_val_loss = train_mlp(
    E_train, y_train, E_val, y_val, seed=SEED
)
embedding_scores = evaluate_binary(
    "MLP trên vector 128 chiều",
    y_test,
    mlp_predict_proba(embedding_model, E_test),
)
print(pd.Series(embedding_scores))
~~~

Đoạn mã này dùng lại cùng nhãn, cùng chỉ số chia và cùng kiến trúc huấn luyện. Có thể so sánh **ảnh hưởng của biểu diễn đầu vào**, nhưng cần diễn giải rằng phép chiếu ngẫu nhiên chứa ít thông tin học ngữ nghĩa hơn một encoder tốt. Khi dùng embedding thật, thay ma trận `embeddings` bằng kết quả trích từ encoder, giữ shape `[N, d]` và đối chiếu thứ tự mẫu với nhãn.

Nếu encoder đầu ra gồm nhiều token/frame/node, phải định nghĩa quy tắc đưa về một vector: chẳng hạn masked mean pooling trên các token hợp lệ hoặc global pooling trên node. Không lấy trung bình qua các vị trí padding như thể chúng là dữ liệu thật. Cùng một phép pooling phải dùng cho train, validation, test và lúc triển khai.

### 4.3. Khi nào cần chuẩn hóa embedding?

Một số embedding đã được chuẩn hóa bởi encoder, số khác có phân phối lệch giữa các chiều. `StandardScaler` fit trên train là mặc định hợp lý để thử, nhưng **không phải lúc nào cũng là lựa chọn tối ưu**. Có thể so sánh thêm:

- Không chuẩn hóa sau encoder, nếu encoder đã định nghĩa thang đo ổn định.
- Chuẩn hóa từng chiều bằng thống kê train.
- Chuẩn hóa L2 từng mẫu khi hướng vector quan trọng hơn độ lớn vector.
- Giảm chiều bằng PCA **chỉ fit trên train**, khi số chiều quá lớn so với số mẫu; số chiều PCA phải được chọn trên validation.

Nếu vector có hàng nghìn chiều nhưng chỉ vài trăm mẫu, mô hình đầu vào lớn có thể overfit. Khi đó nên thử một head tuyến tính trước MLP, giảm số neuron, thêm weight decay hoặc dùng regularization phù hợp. Không sử dụng t-SNE hoặc UMAP đã fit toàn bộ tập dữ liệu như một bước tạo đặc trưng để đánh giá supervised test mà không kiểm soát rò rỉ.

## 5. Điều chỉnh baseline một cách có kiểm soát

### 5.1. Chọn siêu tham số vừa đủ

Điều chỉnh theo **validation**, thay từng yếu tố hoặc dùng một tìm kiếm nhỏ có ngân sách rõ ràng:

| Siêu tham số | Điểm bắt đầu | Dấu hiệu cần thay đổi |
| --- | --- | --- |
| Chiều rộng và số lớp ẩn | `[64, 32]`; thử thêm `[32]` | Underfit: thử mạng lớn hơn. Overfit: giảm độ rộng. |
| Learning rate | \(10^{-3}\) với AdamW; có thể thử \(3\cdot10^{-4}\) | Loss dao động/tăng: giảm learning rate. |
| Batch size | 32–128 | Dao động nhiều hoặc thiếu bộ nhớ: thử thay batch phù hợp. |
| Dropout | 0.0–0.3 | Train tốt nhưng validation kém: thử tăng vừa phải. |
| Weight decay | 0, \(10^{-4}\), \(10^{-3}\) | Mô hình overfit: thử tăng regularization. |
| Early stopping patience | 10–20 epoch | Dừng quá sớm hoặc quá muộn: xem đường loss. |

Không so sánh hai cấu hình chỉ bằng train loss. Nên ghi riêng thời gian huấn luyện, số tham số, bộ nhớ, metric validation và metric test cuối cùng. Với tập nhỏ, có thể dùng cross-validation có chia nhóm/thời gian phù hợp thay vì tin vào một lần split ngẫu nhiên.

### 5.2. Mất cân bằng lớp và quyết định ngưỡng

Nếu lớp dương hiếm, dùng F1 hoặc average precision kết hợp các metric liên quan tới chi phí nghiệp vụ. Có thể thử tham số `pos_weight` của `BCEWithLogitsLoss`, class balancing khi lấy mẫu hoặc ngưỡng dự đoán khác 0.5. Nhưng những lựa chọn đó phải dựa trên **train/validation**, không dựa trên test.

Giả sử dự đoán xác suất \(p_i\), ta gán nhãn dương khi \(p_i\ge\tau\). Ngưỡng \(\tau=0.5\) là điểm khởi đầu, nhưng nếu bỏ sót lớp dương tốn kém hơn báo động nhầm, có thể chọn \(\tau\) thấp hơn dựa trên đường precision–recall ở validation. Việc đổi ngưỡng chỉ thay đổi quyết định nhị phân; nó không làm ROC-AUC của các xác suất dự đoán thay đổi. Nếu cần xác suất có ý nghĩa định lượng, phải xem thêm **calibration** và log loss/Brier score.

### 5.3. Mô hình đa lớp và hồi quy

Ví dụ trong mục 3 là **phân loại nhị phân**. Để chuyển sang bài toán khác, phải đổi đầu ra, loss, dtype nhãn và metric đồng thời:

~~~python
# Phân loại C lớp loại trừ nhau:
multiclass_head = nn.Linear(32, num_classes)  # Logits [B, C]
multiclass_loss = nn.CrossEntropyLoss()
# targets: torch.long, shape [B], giá trị 0..C-1.

# Hồi quy một biến:
regression_head = nn.Linear(32, 1)
regression_loss = nn.MSELoss()
# prediction và targets: float32, cùng shape [B] hoặc [B, 1].
~~~

Trong hồi quy, không dùng sigmoid cho đầu ra thực không bị chặn; so sánh MLP với mô hình dự đoán trung bình và hồi quy tuyến tính/Ridge. Nếu nhãn hồi quy được chuẩn hóa, chỉ fit bộ chuẩn hóa nhãn trên train và **đảo chuẩn hóa** khi báo cáo MAE/RMSE theo đơn vị gốc. Với chuỗi thời gian, tuyệt đối không dùng giá trị tương lai ngoài thời điểm dự đoán để tính feature hoặc normalization cho một mẫu.

## 6. Chẩn đoán kết quả và kiểm tra pipeline

### 6.1. Đọc đường loss

Train loss và validation loss phải được theo dõi cùng lúc. Một vài mẫu hình thường gặp:

| Quan sát | Khả năng xảy ra | Hướng kiểm tra |
| --- | --- | --- |
| Cả train loss và validation loss đều cao | Underfitting, feature yếu, learning rate chưa phù hợp | Kiểm tra nhãn/feature, tăng mức biểu diễn, thử kích thước mạng vừa phải. |
| Train loss giảm nhưng validation loss tăng | Overfitting hoặc train/validation khác phân phối | Dùng early stopping, giảm độ rộng, thêm regularization, kiểm tra cách chia dữ liệu. |
| Loss dao động mạnh hoặc thành NaN | Learning rate lớn, giá trị đầu vào không hữu hạn, gradient bất ổn | Kiểm tra NaN/Inf, dtype, chuẩn hóa, loss và learning rate. |
| Train, validation, test quá tốt một cách bất thường | Có thể có rò rỉ hoặc dữ liệu bị trùng | Kiểm tra ID, ngày tháng, trùng lặp và mọi phép fit tiền xử lý. |
| MLP thua Logistic Regression | Quan hệ có thể gần tuyến tính hoặc MLP quá phức tạp | Kiểm tra điểm số trên nhiều split, giảm kiến trúc và phân tích đặc trưng. |
| ROC-AUC khá nhưng F1 thấp | Ngưỡng 0.5 chưa phù hợp hoặc nhãn mất cân bằng | Xem precision–recall và chọn ngưỡng trên validation. |

Không kết luận nguyên nhân chỉ từ một dấu hiệu. Ví dụ, validation loss cao có thể do rò rỉ nhãn không nhất quán, thay đổi phân phối theo thời gian hoặc quy trình feature extraction khác nhau giữa hai tập. Cần đối chiếu thêm dữ liệu và cách triển khai.

### 6.2. Các kiểm tra tối thiểu trước khi tin metric

1. **Shape, dtype, missing:** kiểm tra số mẫu, số cột sau biến đổi, kiểu `float32`, NaN/Inf và nhãn.
2. **Tính độc lập:** so trùng ID và nhóm nguồn giữa train/validation/test theo đúng đơn vị đánh giá.
3. **Tiền xử lý:** xác nhận mọi phép `fit` hoặc học thống kê chỉ dùng train.
4. **Kích thước mô hình:** đếm tham số, kiểm tra input dimension sau one-hot hay encoder.
5. **Sanity check trên tập nhỏ:** thử fit một tập rất nhỏ để xem mạng có giảm loss rõ rệt không; nếu không, kiểm tra loss, shape, gradient và vòng lặp.
6. **Thử xáo trộn nhãn train:** với bài toán không có rò rỉ, kết quả tổng quát hóa trên validation thường giảm rõ; nếu vẫn quá tốt, phải kiểm tra pipeline và các quan hệ dữ liệu bất thường.
7. **Tính ổn định:** huấn luyện với vài seed và báo trung bình/độ phân tán thay vì kết luận từ một lần chạy thuận lợi.
8. **Tái lập:** lưu cấu hình chia dữ liệu, encoder, tiền xử lý, mô hình và phiên bản thư viện.

Khi xáo trộn nhãn, chỉ xáo trộn trong train để làm kiểm tra sanity, không làm thay đổi nhãn validation/test rồi so sánh trực tiếp với kết quả sản xuất. Nếu có group hoặc dữ liệu thời gian, cần giữ nguyên nguyên tắc chia. Một lần chạy trên CPU với seed cố định giúp giảm biến thiên, nhưng không bảo đảm bit-for-bit trên mọi phiên bản framework hoặc thiết bị.

### 6.3. Bảng kết quả nên ghi gì?

Sau mỗi lần chạy, tạo bảng thực nghiệm theo cấu trúc:

| Run | Input | Model | Tham số | Val metric | Test metric | Thời gian | Ghi chú |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| R01 | Dữ liệu bảng đã xử lý | Dummy | — | Ghi sau khi chạy | Ghi sau khi chạy | Ghi sau khi chạy | Không học quan hệ đặc trưng. |
| R02 | Dữ liệu bảng đã xử lý | Logistic Regression | Theo số chiều input | Ghi sau khi chạy | Ghi sau khi chạy | Ghi sau khi chạy | Baseline tuyến tính. |
| R03 | Dữ liệu bảng đã xử lý | MLP 64–32 | Đếm bằng mã | Ghi sau khi chạy | Ghi sau khi chạy | Ghi sau khi chạy | ReLU, Dropout, AdamW. |
| R04 | Vector trích sẵn | MLP 64–32 | Đếm bằng mã | Ghi sau khi chạy | Ghi sau khi chạy | Ghi sau khi chạy | Encoder cố định và có version. |

Các ô trong bảng là **chỗ điền kết quả thực nghiệm**, không phải điểm số đã được đo. Nếu thử nhiều cấu hình, chỉ báo test cho cấu hình được chốt theo validation; không sử dụng test để xếp hạng và lựa chọn mô hình nhiều lần.

## 7. Những giới hạn cần nhận biết

MLP nhìn các cột đầu vào như các tọa độ của một vector. Nó không tự biết rằng hai cột là hai thời điểm liên tiếp, hai pixel ở cạnh nhau, hai từ trong một câu hay hai node có cạnh nối. Nếu cấu trúc không gian, thời gian hoặc quan hệ là yếu tố quyết định, một mô hình sử dụng cấu trúc đó có thể học tốt hơn hoặc dùng ít dữ liệu hơn.

MLP baseline vẫn có giá trị vì:

- **Nhanh để dựng và kiểm tra:** ít thành phần, dễ xác định số tham số và tài nguyên.
- **Cô lập chất lượng biểu diễn:** giữ nguyên encoder, chỉ thay head để kiểm tra embedding có thông tin về nhãn không.
- **Làm mốc cho kiến trúc phức tạp:** một CNN, Transformer hoặc GNN mới phải được so với quy trình đơn giản tương ứng, dưới giao thức đánh giá công bằng.

Nhưng đừng kết luận MLP thất bại chỉ vì một lần chạy chưa tốt. Kết quả chịu tác động từ chất lượng feature, quy mô dữ liệu, chia dữ liệu, tiêu chí mất mát, regularization và ngân sách huấn luyện. Ngược lại, MLP thắng baseline không chứng minh mạng đã học một quy luật có thể áp dụng ngoài phân phối dữ liệu đã khảo sát.

## 8. Bài tập thực hành

Hãy tự giải trước khi mở phần đối chiếu. Mỗi câu dùng dữ kiện độc lập; không cộng dữ kiện giữa các câu.

### Bài 1 — Đếm tham số và kiểm tra shape

Một MLP có 40 chiều đầu vào, hai lớp ẩn lần lượt 32 và 16 neuron, cuối cùng một logit để phân loại nhị phân. Mỗi lớp tuyến tính có bias. Hãy tính tổng số tham số và shape logits với batch 64 mẫu. Có nên thêm sigmoid vào `forward` nếu dùng `BCEWithLogitsLoss` không?

### Bài 2 — Chia tập và chuẩn hóa

Một bộ dữ liệu gồm 3.000 mẫu phân loại nhị phân độc lập. Chia 60% train, 20% validation và 20% test. Hỏi số mẫu mỗi tập? Một người đề xuất tính mean và standard deviation trên cả 3.000 mẫu rồi mới chia tập. Vì sao cách làm đó sai trong giao thức đánh giá?

### Bài 3 — Dữ liệu theo thời gian

Bạn xây dựng MLP dự đoán nhu cầu ngày mai từ số liệu 14 ngày gần nhất. Một đặc trưng được tính bằng trung bình 7 ngày **trước và sau** ngày cần dự đoán. Hãy tìm lỗi và thiết kế lại feature cùng cách chia tập.

### Bài 4 — Vector trích sẵn

Một encoder âm thanh xuất ra embedding 768 chiều cho mỗi đoạn ghi âm. Dữ liệu có nhiều đoạn của cùng một người nói; mục tiêu là dự đoán trên người nói **chưa gặp**. Bạn đề xuất cách chia tập, cách fit scaler và hai baseline cần so sánh. Trình bày vì sao chia ngẫu nhiên từng đoạn có thể cho điểm đánh giá quá lạc quan.

### Bài 5 — Mất cân bằng lớp

Một tập gồm 1.000 mẫu, trong đó 80 mẫu có nhãn dương. Một bộ phân loại luôn đoán âm. Tính accuracy, recall lớp dương, F1 lớp dương và balanced accuracy của mô hình này. Vì sao không nên chỉ dùng accuracy để so sánh MLP?

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** Số tham số \( (40+1)\cdot32+(32+1)\cdot16+(16+1)\cdot1=1312+528+17=\boxed{1857}\). Với `forward` trả vector đã squeeze, logits có shape `[64]`; nếu giữ chiều cuối thì `[64, 1]`. Không thêm sigmoid trước `BCEWithLogitsLoss` vì hàm này đã tính sigmoid và binary cross-entropy một cách ổn định số học.

**Bài 2.** Train: 1.800; validation: 600; test: 600. Mean/std tính trên toàn bộ dữ liệu đã dùng thông tin phân phối của validation/test trong lúc xây dựng pipeline. Hãy chia trước, fit scaler trên 1.800 mẫu train rồi transform hai tập còn lại.

**Bài 3.** Trung bình dùng bảy ngày sau ngày cần dự đoán chứa **thông tin tương lai**, không có tại thời điểm suy luận. Chỉ tạo đặc trưng từ các ngày đã quan sát đến hiện tại (ví dụ lag, rolling mean chỉ tính về quá khứ). Chia train trước, validation/test sau theo thời gian, cân nhắc khoảng cách loại trừ các cửa sổ chồng lấp nếu cần.

**Bài 4.** Chia theo người nói, để mọi đoạn của một người chỉ thuộc một tập. Trích embedding bằng cùng encoder đóng băng, fit scaler trên embedding train và transform validation/test. So sánh `DummyClassifier`, Logistic Regression (linear probe) và MLP head. Chia ngẫu nhiên từng đoạn có thể khiến giọng, điều kiện ghi hoặc mẫu âm gần giống của cùng người xuất hiện ở cả train và test, làm sai lệch khả năng tổng quát hóa sang người mới.

**Bài 5.** Accuracy là \(920/1000=92\%\); recall lớp dương bằng \(0\); F1 lớp dương bằng \(0\); balanced accuracy bằng \((1+0)/2=0{,}5\). Mô hình này bỏ sót tất cả mẫu dương dù accuracy cao. Cần đánh giá thêm F1, recall, precision, PR-AUC hoặc chi phí bỏ sót theo yêu cầu bài toán.

</details>

## 9. Checklist hoàn thành baseline

- [ ] Đã xác định nhãn, loại đầu ra, loss và metric phản ánh mục tiêu thật.
- [ ] Đã chia train/validation/test theo mẫu, nhóm hoặc thời gian phù hợp.
- [ ] Mọi bộ imputation, scaling, encoding và chọn đặc trưng được fit đúng phạm vi train.
- [ ] Đã so sánh với ít nhất một dummy và một baseline tuyến tính trên cùng giao thức.
- [ ] MLP có kiến trúc nhỏ, số tham số rõ ràng; xử lý đúng logits, shape và dtype.
- [ ] Đã dùng validation để chọn epoch và siêu tham số; test chỉ để đánh giá cuối.
- [ ] Đã kiểm tra mất cân bằng lớp, overfitting, NaN/Inf và khả năng rò rỉ dữ liệu.
- [ ] Đã ghi seed, phiên bản dữ liệu/encoder, schema, tiền xử lý và metric thực tế.
- [ ] Đã lưu và thử nạp lại mô hình cùng pipeline tạo đặc trưng.

Một baseline đáng tin cậy là một **quy trình thực nghiệm có thể tái tạo**, chứ không chỉ là vài lớp `Linear` và `ReLU`. Với dữ liệu bảng, hãy chuẩn hóa và mã hóa đúng cách trước khi đánh giá MLP. Với dữ liệu đã trích đặc trưng, hãy giữ nhất quán encoder, pooling và phiên bản biểu diễn. Chỉ khi đã có baseline và số liệu đối chứng rõ ràng mới có đủ cơ sở để kết luận rằng một kiến trúc hoặc cách học biểu diễn phức tạp hơn mang lại cải thiện thực chất.
