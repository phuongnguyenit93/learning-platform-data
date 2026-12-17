# Theo dõi khoảng cách train-validation để nhận diện overfitting

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, sau đó so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng thực nghiệm. Một mô hình có thể đạt loss rất thấp trên dữ liệu huấn luyện nhưng hoạt động không tốt khi nhận dữ liệu chưa từng thấy. Hiện tượng ấy được gọi là **overfitting** (*quá khớp*): model học cả nhiễu, trường hợp riêng hoặc quan hệ không bền vững của tập train.

Một cách giám sát phổ biến là theo dõi **khoảng cách train–validation** (*generalization gap*) theo epoch. Nhưng **gap lớn không tự động chứng minh overfitting**, và **gap nhỏ không tự động chứng minh mô hình tổng quát tốt**. Khoảng cách quan sát còn phụ thuộc việc tính loss, dropout, augmentation, BatchNorm, chia dữ liệu, số đơn vị độc lập, sự dịch chuyển phân phối và mức độ tuning trên validation.

**Nguyên tắc:** Chỉ so các chỉ số có **cùng định nghĩa metric, cùng checkpoint, cùng chế độ đánh giá, cùng đơn vị tổng hợp**; sau đó kết hợp đường cong, kiểm tra dữ liệu và các thử nghiệm đối chứng để xác định nguyên nhân.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **overfitting**, **underfitting**, **data leakage**, **distribution shift** và vấn đề đo lường metric.
2. Tính đúng generalization gap cho loss và metric tăng-càng-tốt như accuracy, macro-F1.
3. Hiểu tại sao **training step loss** không luôn so trực tiếp được với **validation evaluation loss**.
4. Viết PyTorch để theo dõi train/validation qua epoch, lưu **best checkpoint** và triển khai **early stopping**.
5. Thiết kế các thí nghiệm regularization, learning curves và ablation với điều kiện so sánh công bằng.
6. Diễn giải gap đúng cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, kể cả dữ liệu có nhóm hoặc thời gian.

## 1. Vai trò của train, validation và test

| Tập | Chức năng | Tác động đến việc chọn mô hình? |
|---|---|---|
| **Train** | Tính gradient và cập nhật trọng số, fit thống kê tiền xử lý hợp lệ | Có, qua quá trình fit |
| **Validation** | Chọn hyperparameter, checkpoint, early stopping, threshold, kiến trúc | Có, qua các quyết định lựa chọn |
| **Test** | Đánh giá cuối **sau khi đã khóa** quy trình chọn mô hình | Không nên tác động đến tuning trong cùng thí nghiệm |

Nếu quan sát test sau mỗi epoch và dừng ở epoch có test tốt nhất, ta đã dùng test như validation. Nếu thử hàng trăm kiến trúc theo cùng validation, mô hình được chọn có thể **overfit cả vào validation thông qua quá trình lựa chọn**. Vì vậy, validation và test cần giữ vai trò riêng.

### 1.1. Đơn vị độc lập quan trọng hơn số dòng

Với ảnh y tế, nhiều ảnh cùng bệnh nhân không phải quan sát độc lập để đo năng lực trên bệnh nhân mới. Với âm thanh, clip từ cùng một bản ghi hoặc cùng speaker có thể gần giống. Với chuỗi thời gian, cửa sổ chồng lấn có quan hệ nhân quả và thời gian; với graph, node/edge nằm trong cùng cấu trúc liên quan nhau.

**Chia random theo từng dòng có thể tạo ra validation quá dễ**, khiến gap trông nhỏ một cách giả tạo. Hãy quy định trước: mô hình cần dự đoán **mẫu mới từ cùng phân phối**, **người/thiết bị mới**, **tương lai**, **vùng mới** hay **graph mới**. Cách split phải phản ánh đúng mục tiêu đó.

## 2. Định nghĩa và dấu của khoảng cách train–validation

Giả sử tại cuối epoch \(e\), mô hình có tham số \(\theta_e\). Đánh giá cùng một loss \(\ell\) trên hai tập:

\[
L_{\mathrm{train}}^{(e)}
=\frac{1}{N_{\mathrm{tr}}}\sum_{i\in\mathrm{train}}\ell_i(\theta_e),
\qquad
L_{\mathrm{val}}^{(e)}
=\frac{1}{N_{\mathrm{val}}}\sum_{i\in\mathrm{val}}\ell_i(\theta_e).
\]

Với **loss càng thấp càng tốt**, định nghĩa gap có dấu:

\[
\boxed{\Delta_L^{(e)}
=L_{\mathrm{val}}^{(e)}-L_{\mathrm{train}}^{(e)}.}
\]

- \(\Delta_L>0\): loss trên validation cao hơn loss train.
- \(\Delta_L\approx0\): hai loss gần nhau trên phép đo hiện tại.
- \(\Delta_L<0\): validation loss thấp hơn train loss — **không tự động là lỗi**.

Với **metric càng cao càng tốt** như accuracy hoặc F1:

\[
\boxed{\Delta_M^{(e)}
=M_{\mathrm{train}}^{(e)}-M_{\mathrm{val}}^{(e)}.}
\]

Nên ghi luôn **hai giá trị gốc** bên cạnh gap, vì gap bằng 0 có thể là cả hai tập cùng đạt 99% accuracy, hoặc cùng chỉ đạt 50%.

### 2.1. Ví dụ về đường cong

| Epoch | Train CE loss (eval) | Val CE loss (eval) | Gap loss | Train accuracy | Val accuracy | Gap accuracy |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0,69 | 0,71 | 0,02 | 57% | 55% | 2 điểm % |
| 10 | 0,36 | 0,40 | 0,04 | 84% | 82% | 2 điểm % |
| 20 | 0,18 | 0,45 | 0,27 | 95% | 80% | 15 điểm % |
| 40 | 0,04 | 0,64 | 0,60 | 99% | 77% | 22 điểm % |

*Số liệu giả định để minh họa, không phải kết quả từ một mô hình đã chạy.*

Train tiếp tục tốt lên, trong khi validation xấu đi sau epoch 10. Đây là **mẫu hình nghi ngờ overfitting mạnh**. Nếu chọn theo validation CE trong bốn mốc đã ghi, epoch 10 tốt nhất. Không nên lấy epoch 40 chỉ vì train loss thấp nhất.

### 2.2. Không nhầm điểm phần trăm với tỷ lệ tương đối

Train accuracy 95%, validation accuracy 82% cho **gap 13 điểm phần trăm**, không phải “giảm 13% tương đối”. Tỷ lệ giảm tương đối so với train là \((95-82)/95\approx13{,}7\%\); hai cách mô tả khác nhau.

Tương tự, tỷ lệ \((L_{\mathrm{val}}-L_{\mathrm{train}})/L_{\mathrm{train}}\) có thể tăng đột biến khi train loss tiến gần 0; không nên mặc định dùng tỷ lệ này làm chỉ số chung cho các bài toán với các loss khác nhau. MSE có đơn vị bình phương của target, trong khi MAE có đơn vị gốc.

## 3. Các mẫu hình learning curve

```mermaid
flowchart TD
  A["Theo dõi train & validation theo epoch"] --> B{"Train loss có giảm?"}
  B -- "Không rõ" --> C["Xem underfitting, LR, dữ liệu, gradient, nhãn"]
  B -- "Có" --> D{"Validation có cải thiện?"}
  D -- "Có, ổn định" --> E["Tiếp tục theo dõi; kiểm tra metric nghiệp vụ"]
  D -- "Đi ngang" --> F["Bão hòa; kiểm tra gap và khả năng học thêm"]
  D -- "Xấu đi" --> G["Nghi overfitting; kiểm tra split, dữ liệu và độ nhiễu"]
  F --> H["Thử early stopping và ablation có kiểm soát"]
  G --> H
```

### 3.1. Cả train và validation đều kém

Nếu cả hai loss cao và gần nhau, mô hình có thể **underfit**: chưa học tốt ngay trên train. Cần kiểm tra learning rate, số update, kiến trúc thiếu năng lực, loss sai, nhãn lỗi, feature thiếu thông tin, augmentation quá mạnh. **Không nên lập tức tăng dropout/weight decay**: điều chuẩn mạnh hơn có thể làm underfitting tệ hơn.

### 3.2. Cả hai cùng cải thiện

Đây thường là tín hiệu tốt, nhất là khi validation metric nghiệp vụ cải thiện tương ứng. Nhưng vẫn cần kiểm tra giao thức chia dữ liệu: gap nhỏ trên split bị leakage không phải bằng chứng tổng quát hóa.

### 3.3. Train tốt lên, validation chững rồi xấu đi

Đây là dấu hiệu quen thuộc của overfitting, đặc biệt nếu xuất hiện liên tục qua nhiều epoch và nhiều lần chạy. Thử early stopping, augmentation hợp lệ, weight decay, dropout, giảm độ phức tạp hoặc bổ sung **đơn vị dữ liệu độc lập**.

### 3.4. Validation tốt hơn train

Có thể xảy ra hoàn toàn hợp lệ:

- **Dropout** bật khi `model.train()` nhưng tắt khi `model.eval()`.
- **Augmentation** ở train làm mẫu khó hơn so với ảnh/âm thanh gốc ở validation.
- Training loss cộng một **regularization penalty**, trong khi validation loss chỉ đo loss dự đoán.
- **BatchNorm** dùng thống kê batch trong train nhưng running statistics ở eval.
- Train loss được lấy ở **nhiều thời điểm trọng số đang cập nhật** trong epoch, còn validation được đo ở checkpoint cuối epoch.
- Validation dễ hơn train, có phân phối lớp/nguồn/độ khó khác; hoặc tập validation quá nhỏ, gây dao động.

Để chẩn đoán, hãy đo **train eval loss và validation eval loss cùng checkpoint** với `model.eval()`, cùng preprocessing và cùng công thức loss. Sau đó mới diễn giải chênh lệch.

## 4. Ba loại loss nên tách trong log

| Log | Thời điểm và điều kiện | Có so trực tiếp với val eval loss không? |
|---|---|---|
| `train_step_loss` | Đo khi training, thường có dropout/augmentation, trọng số thay đổi liên tục | **Không luôn** |
| `train_eval_loss` | Cuối epoch, `model.eval()` trên train, không update trọng số | **Có**, khi cùng metric và cách tổng hợp |
| `val_eval_loss` | Cùng checkpoint, `model.eval()` trên validation | **Có** |

**Ví dụ:** nếu training objective là cross-entropy + \(\lambda\lVert W\rVert^2\) còn validation loss chỉ là cross-entropy, hiệu hai con số không phải generalization gap của cùng loss. Với label smoothing áp dụng một bên nhưng không áp dụng bên kia cũng tương tự.

### 4.1. Weighted mean phải dùng đúng mẫu số

Một batch 64 mẫu có mean loss 0,2; batch cuối 4 mẫu có mean loss 1,0. Trung bình theo batch cho \((0{,}2+1{,}0)/2=0{,}6\), **khác** trung bình theo mẫu:

\[
\frac{64(0{,}2)+4(1{,}0)}{68}
=\frac{16{,}8}{68}\approx0{,}2471.
\]

Trong PyTorch, với phân loại một nhãn mỗi mẫu, có thể dùng `F.cross_entropy(..., reduction="sum")` rồi chia cho **tổng số mẫu**. Với language modeling có padding, đơn vị thường là **token hợp lệ**; với segmentation là pixel hợp lệ; với GNN là nút/graph tùy nhiệm vụ. Không ép cùng một mẫu số vào mọi loss.

### 4.2. Chuyển model sang evaluation mode

`model.eval()` thay hành vi dropout/BatchNorm nhưng **không tự tắt autograd**. Nếu không cần gradient:

```python
model.eval()
with torch.inference_mode():
    logits = model(inputs)
    loss = criterion(logits, targets)

# Trước epoch tiếp theo:
model.train()
```

Trong ví dụ, `inputs` và `targets` phải đã được đưa về đúng device và dtype. Không gọi backward trên tensor được tính trong `inference_mode()`.

## 5. PyTorch: đo gap và lưu checkpoint tốt nhất

Ví dụ tạo dữ liệu phân loại hai lớp **giả lập** có 12 đặc trưng. Tập train cố ý khá nhỏ so với năng lực của mạng để có thể quan sát sự chênh lệch khi học lâu. Dù vậy, **không khẳng định epoch nào sẽ overfit** trước khi chạy mã: kết quả tùy seed, bộ dữ liệu và môi trường. Mọi dữ liệu ở đây chỉ phục vụ minh họa, không đại diện một bộ dữ liệu công nghiệp thực.

### 5.1. Khởi tạo ba tập độc lập và mô hình

```python
import copy
import random
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader, TensorDataset

seed = 2026
random.seed(seed)
torch.manual_seed(seed)
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

def generate_split(n):
    x = torch.randn(n, 12)
    score = (
        1.3 * x[:, 0] - 1.1 * x[:, 1]
        + 0.8 * torch.sin(2 * x[:, 2])
        + 0.4 * x[:, 3] * x[:, 4]
        + 0.5 * torch.randn(n)
    )
    y = (score > 0).long()
    flip = torch.rand(n) < 0.12
    y[flip] = 1 - y[flip]
    return TensorDataset(x, y)

train_ds = generate_split(240)
val_ds = generate_split(360)
test_ds = generate_split(360)  # Chỉ dùng sau khi khóa mô hình.

train_eval_loader = DataLoader(train_ds, batch_size=128, shuffle=False)
val_loader = DataLoader(val_ds, batch_size=128, shuffle=False)
test_loader = DataLoader(test_ds, batch_size=128, shuffle=False)

class SmallMLP(nn.Module):
    def __init__(self, dropout=0.0):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(12, 128),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(128, 128),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(128, 2),
        )

    def forward(self, x):
        return self.layers(x)
```

Vì các tập được sinh độc lập và dùng cùng quy tắc trong ví dụ giả lập, random i.i.d. là một giả định có chủ ý. Với bệnh nhân, máy, speaker, thời gian hoặc graph trong thực tế phải tạo **split theo đúng cấu trúc bài toán** trước khi dùng DataLoader.

### 5.2. Hàm evaluate thống nhất train và validation

```python
@torch.inference_mode()
def evaluate(model, loader, device):
    model.eval()
    total_loss = 0.0
    correct = 0
    count = 0

    for x, y in loader:
        x = x.to(device)
        y = y.to(device, dtype=torch.long)
        logits = model(x)  # (B, 2)
        total_loss += F.cross_entropy(
            logits, y, reduction="sum"
        ).item()
        correct += (logits.argmax(dim=-1) == y).sum().item()
        count += y.numel()

    if count == 0:
        raise ValueError("Không có dữ liệu đánh giá")

    return {
        "loss": total_loss / count,
        "accuracy": correct / count,
        "samples": count,
    }
```

Hàm trên tính một loss mỗi mẫu. Nếu triển khai trên ảnh segmentation, token, nhiều horizon hoặc graph, cần thay `count` bằng **số phần tử loss hợp lệ** theo mục tiêu, đồng thời tính metric thích hợp với tác vụ.

### 5.3. Training loop, history và early stopping

Trong ví dụ, `min_delta` điều khiển **khi nào reset patience**, còn checkpoint được lưu theo **val loss nhỏ nhất thực sự**. Điều đó tránh đánh mất một checkpoint tốt hơn một chút nhưng chưa vượt ngưỡng `min_delta`.

```python
def fit_with_monitoring(
    *, dropout=0.0, weight_decay=0.0,
    epochs=100, patience=15, min_delta=1e-4, lr=1e-3
):
    torch.manual_seed(seed)
    model = SmallMLP(dropout=dropout).to(device)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=lr, weight_decay=weight_decay
    )
    # Generator mới mỗi lần: cùng thứ tự minibatch giữa ứng viên.
    loader = DataLoader(
        train_ds, batch_size=32, shuffle=True,
        generator=torch.Generator().manual_seed(seed)
    )

    history = []
    best_val_loss = float("inf")
    patience_reference = float("inf")
    best_state = None
    best_epoch = None
    no_significant_improvement = 0

    for epoch in range(1, epochs + 1):
        model.train()
        train_step_loss_sum = 0.0
        n_step = 0

        for x, y in loader:
            x = x.to(device)
            y = y.to(device)
            optimizer.zero_grad(set_to_none=True)
            logits = model(x)
            loss = F.cross_entropy(logits, y)
            loss.backward()
            optimizer.step()

            train_step_loss_sum += loss.detach().item() * y.numel()
            n_step += y.numel()

        train_eval = evaluate(model, train_eval_loader, device)
        val_eval = evaluate(model, val_loader, device)
        val_loss = val_eval["loss"]

        row = {
            "epoch": epoch,
            "train_step_loss": train_step_loss_sum / n_step,
            "train_loss": train_eval["loss"],
            "val_loss": val_loss,
            "train_accuracy": train_eval["accuracy"],
            "val_accuracy": val_eval["accuracy"],
            "loss_gap": val_loss - train_eval["loss"],
            "accuracy_gap": (
                train_eval["accuracy"] - val_eval["accuracy"]
            ),
        }
        history.append(row)

        if epoch == 1 or epoch % 10 == 0:
            print(
                f"epoch {epoch:3d}  "
                f"train={row['train_loss']:.4f}  "
                f"val={row['val_loss']:.4f}  "
                f"gap={row['loss_gap']:+.4f}"
            )

        if val_loss < best_val_loss:
            best_val_loss = val_loss
            best_state = copy.deepcopy(model.state_dict())
            best_epoch = epoch

        if val_loss < patience_reference - min_delta:
            patience_reference = val_loss
            no_significant_improvement = 0
        else:
            no_significant_improvement += 1

        if no_significant_improvement >= patience:
            break

    if best_state is None:
        raise RuntimeError("Không lưu được checkpoint tốt nhất")
    model.load_state_dict(best_state)
    model.eval()
    return model, history, best_epoch

model, history, best_epoch = fit_with_monitoring(
    dropout=0.0, weight_decay=0.0,
    epochs=100, patience=15
)
print("Best epoch theo validation loss:", best_epoch)
```

Các bước quan trọng: **chỉ optimizer step trong train**, chạy `model.eval()` trên cả train/val khi ghi gap, copy `state_dict` để checkpoint không bị ghi đè bởi epoch kế tiếp, và **khôi phục** checkpoint đã chọn trước đánh giá cuối. Đoạn mã chọn bằng validation loss, không theo test.

### 5.4. Vẽ hai đường loss và đường gap

```python
import matplotlib.pyplot as plt

ep = [r["epoch"] for r in history]
train_loss = [r["train_loss"] for r in history]
val_loss = [r["val_loss"] for r in history]
gap = [r["loss_gap"] for r in history]

plt.figure(figsize=(9, 5))
plt.plot(ep, train_loss, label="Train loss (eval)")
plt.plot(ep, val_loss, label="Validation loss")
plt.axvline(best_epoch, linestyle="--", label="Best checkpoint")
plt.xlabel("Epoch")
plt.ylabel("Cross-entropy")
plt.title("Learning curves")
plt.legend()
plt.grid(alpha=0.3)
plt.show()

plt.figure(figsize=(9, 4))
plt.plot(ep, gap, label="Val loss - train loss")
plt.axhline(0, linestyle="--")
plt.xlabel("Epoch")
plt.ylabel("Loss gap")
plt.legend()
plt.grid(alpha=0.3)
plt.show()
```

Khi đọc đồ thị, phân biệt **gap tăng do validation xấu đi** với **gap tăng vì train cải thiện nhanh hơn trong khi validation vẫn cải thiện**. Hai tình huống không có cùng mức cảnh báo. Không mặc định chọn checkpoint có gap nhỏ nhất; model có thể chưa học được gì và gap vẫn gần 0.

### 5.5. Chỉ xem test sau khi khóa mô hình

```python
# Chỉ chạy SAU khi mọi hyperparameter/checkpoint đã được chọn.
test_metrics = evaluate(model, test_loader, device)
print("Final independent test:", test_metrics)
```

Đừng đưa test vào bảng theo dõi từng epoch rồi dùng kết quả đó để sửa patience, LR hoặc dropout: như thế test đã tham gia lựa chọn và không còn độc lập.

## 6. Early stopping là một phương pháp điều chuẩn

**Early stopping** cố gắng chọn thời điểm huấn luyện mà mô hình đã học đủ tín hiệu có khả năng tổng quát, trước khi tiếp tục tối ưu chi tiết riêng của train. Quy trình:

1. Quy định **metric quyết định** từ trước, ví dụ validation CE thấp nhất, validation macro-F1 cao nhất hoặc validation MAE thấp nhất.
2. Đánh giá định kỳ, với chế độ `model.eval()` nhất quán.
3. Lưu checkpoint tốt nhất theo metric đã chọn, bằng cách **copy trạng thái** hoặc ghi file checkpoint có kiểm soát.
4. Nếu không cải thiện đủ mức quy định sau `patience` lần đánh giá, dừng.
5. **Khôi phục checkpoint tốt nhất**, thay vì mặc định sử dụng trọng số của epoch cuối.

| Cài đặt | Vai trò | Lưu ý |
|---|---|---|
| `patience` | Số lần validation được phép chưa cải thiện đáng kể | Quá nhỏ sẽ dừng do nhiễu; quá lớn có thể tốn compute |
| `min_delta` | Mức cải thiện tối thiểu để reset patience | Không nhất thiết là ngưỡng quyết định có lưu *global best* hay không |
| Tần suất đánh giá | Mức độ chi tiết trên trục huấn luyện | Đánh giá quá thưa bỏ lỡ checkpoint; quá dày làm tốn thời gian |
| Metric lựa chọn | Xác định thế nào là “tốt hơn” | Chọn theo metric nghiệp vụ, không theo gap nhỏ nhất |
| Scheduler | Có thể giảm LR khi plateau | Cần cho model cơ hội cải thiện sau khi LR giảm |

Nếu validation loss nhiễu nhiều, một lần tăng loss không đủ kết luận overfit. **Patience** là cách giảm phản ứng quá sớm với những dao động ngẫu nhiên. Tuy nhiên, quá nhiều lần tuning `patience` trên cùng validation cũng có thể khiến quy trình **overfit validation**.

**Một sai lầm:** gán `best_state = model.state_dict()` mà không copy; các tensor có thể vẫn tham chiếu đến trạng thái tiếp tục bị cập nhật. Trong ví dụ phần 5, `copy.deepcopy(model.state_dict())` giữ lại trọng số tại epoch được chọn.

## 7. Phân biệt overfitting với lỗi dữ liệu và domain shift

| Quan sát | Giả thuyết | Kiểm tra tiếp |
|---|---|---|
| Train loss giảm, val loss tăng trong nhiều epoch | Overfitting | So đúng eval/eval, xem nhiều seed và nhóm dữ liệu |
| Train và val loss đều cao | Underfitting, LR sai, dữ liệu/loss sai | Thử overfit một batch nhỏ, kiểm tra gradient, nhãn |
| Val tốt hơn train khi so với training loss | Augmentation, dropout, normalization, loss khác | Chạy train eval & val eval tại cùng checkpoint |
| Val xấu ngay từ đầu dù train học nhanh | Domain shift, split không đại diện | So nguồn dữ liệu, đặc trưng, thời gian, tỉ lệ lớp |
| Val metric dao động mạnh | Validation nhỏ hoặc độ phụ thuộc cao | Xem số nhóm độc lập, class count, nhiều fold |
| Val rất tốt nhưng external test kém | Leakage, tuning validation, phân phối mới | Kiểm tra near-duplicate, domain, nguồn pretrained |
| Loss tốt hơn nhưng macro-F1 không đổi | Loss khác metric, lớp hiếm, threshold | Confusion matrix, PR/recall theo lớp |

### 7.1. Distribution shift có thể làm gap lớn ngay từ đầu

Ví dụ mô hình nhận diện ảnh sản phẩm được huấn luyện từ camera A, nhưng validation là camera B ở nhà máy khác với nền, góc và ánh sáng khác. Gap lớn không nhất thiết xuất phát từ model ghi nhớ nhiễu train. Có thể đây là **dịch chuyển phân phối** (*distribution shift*); giải pháp thường liên quan đến dữ liệu đa miền, augmentation phù hợp hoặc thay đổi phạm vi mô hình.

Với chuỗi thời gian, validation trong mùa mưa có thể khác đáng kể train trong mùa khô. Đây có thể là **temporal drift** — một thách thức thật của nhiệm vụ dự báo tương lai. Không được giải quyết bằng cách đưa dữ liệu tương lai vào train rồi báo gap nhỏ.

### 7.2. Rò rỉ thông tin có thể làm gap nhỏ giả tạo

Một số ví dụ:

- **Ảnh:** cùng bệnh nhân/sản phẩm/video gốc có crop ở train và validation.
- **Âm thanh:** nhiều clip từ cùng speaker, cùng bản thu hoặc cùng điều kiện micro ở hai tập trong khi mục tiêu là tổng quát speaker mới.
- **Văn bản:** đoạn trích gần trùng hoặc bản paraphrase của cùng tài liệu/câu hỏi bị chia sang hai tập.
- **Thời gian:** cửa sổ chồng lấn, feature tổng hợp có sử dụng tương lai hoặc nhãn của train kéo dài qua ranh giới validation.
- **Đồ thị:** nhãn test hoặc cạnh cần dự đoán xuất hiện trái phép trong input graph; nhầm giao thức transductive với inductive.
- **Tiền xử lý:** fit imputer, scaler, vocabulary, PCA hoặc feature selection trên cả validation/test trong giao thức không cho phép.

Khi kiểm tra gap, bước **kiểm toán split, nguồn dữ liệu và quyền truy cập thông tin** quan trọng không kém đồ thị learning curve. **Gap bằng 0** trên dữ liệu rò rỉ không cho ta một ước lượng tổng quát hóa đáng tin cậy.

## 8. Điều chuẩn để giảm overfitting

Khi đã có bằng chứng mô hình quá khớp, hãy thử biện pháp có cơ sở và đo trên validation. Tránh thay đổi quá nhiều biến đồng thời khiến kết quả không giải thích được.

| Biện pháp | Cơ chế / mục đích | Rủi ro và điều kiện |
|---|---|---|
| **Early stopping** | Tránh train tiếp khi validation không còn cải thiện | Cần patience và checkpoint đúng |
| **Weight decay** | Hạn chế độ lớn trọng số qua quy tắc optimizer | Quá lớn có thể underfit; AdamW khác L2 cộng vào loss với Adam |
| **Dropout** | Thêm tính ngẫu nhiên vào activation khi train | Thay đổi hành vi train/eval; quá mạnh làm học kém |
| **Augmentation** | Tạo biến thể train giữ đúng nhãn/ngữ nghĩa | Không phải mọi phép biến đổi đều phù hợp dữ liệu |
| **Giảm kiến trúc** | Giảm width, depth hoặc độ phức tạp head | Mô hình quá nhỏ có thể underfit |
| **Bổ sung dữ liệu độc lập** | Tăng độ bao phủ người/máy/thời gian/graph | Tăng số crop không đồng nghĩa tăng đơn vị độc lập |
| **Cải thiện nhãn** | Giảm học thuộc nhãn sai và thiên lệch | Cần kiểm tra lỗi có hệ thống, nguồn gốc nhãn |
| **Label smoothing** | Giảm cực đoan target phân loại | Có thể ảnh hưởng calibration và tác vụ khác |
| **Pretraining hợp lệ** | Dùng biểu diễn học từ nguồn phù hợp | Cần kiểm soát contamination của validation/test |

### 8.1. PyTorch: dropout và AdamW weight decay

```python
# Ví dụ hai hyperparameter đưa vào thử nghiệm đối chứng.
regularized_model = SmallMLP(dropout=0.25).to(device)
regularized_optimizer = torch.optim.AdamW(
    regularized_model.parameters(),
    lr=1e-3,
    weight_decay=1e-2,
)
```

Đây chỉ là **cấu hình minh họa**, không phải giá trị tốt nhất phổ quát. Với model có BatchNorm, dropout và normalization tương tác theo vị trí trong kiến trúc. Với Transformer, có thể có dropout ở embedding, attention và feedforward; với GNN, dropout trên feature và edge có tác dụng khác nhau. **Dropout 0,25 không tương đương xóa 25% mẫu train.**

Trong AdamW, weight decay được **tách khỏi gradient loss**; nó không hoàn toàn tương đương với việc cộng \(\lambda\lVert W\rVert^2\) vào loss rồi dùng Adam. Khi so sánh, ghi rõ optimizer và có đặt weight decay cho bias/normalization hay không.

### 8.2. Thêm số dòng không nhất thiết thêm thông tin độc lập

Nếu có 100 bệnh nhân và 1.000 crop mỗi bệnh nhân, tạo thêm 10 biến thể mỗi crop làm số dòng tăng rất lớn, nhưng **số bệnh nhân vẫn là 100**. Khi mục tiêu là bệnh nhân mới, thu thập thêm bệnh nhân đa dạng thường đem lại thông tin mới phù hợp hơn chỉ nhân bản crop. Tương tự, hàng nghìn cửa sổ rung của một máy không bằng hàng nghìn máy độc lập.

Augmentation vẫn có thể giúp model học bất biến hữu ích, nhưng phải **giữ nguyên nhãn** và áp dụng chỉ trong train. Lật ngang ảnh chữ số hoặc đảo thời gian trong bài toán dự báo có thể làm thay đổi ý nghĩa và gây hại.

### 8.3. Không tăng regularization nếu dấu hiệu chính là underfitting

Nếu train accuracy 55% và validation accuracy 54% cho bài toán phân loại nhị phân gần cân bằng, khoảng cách nhỏ nhưng model chưa học tốt. Hãy kiểm tra loss, dữ liệu, LR, gradient và sức biểu diễn trước khi tăng dropout. **Giảm gap bằng cách làm train kém đi không phải cải thiện tổng quát hóa.**

## 9. Ablation: thay một yếu tố và so sánh có kiểm soát

Một bảng thí nghiệm bốn cấu hình:

| Cấu hình | Dropout | AdamW weight decay | Mục tiêu |
|---|---:|---:|---|
| A — Baseline | 0 | 0 | Điểm tham chiếu |
| B — Dropout | 0,25 | 0 | Đo tác động riêng của dropout |
| C — Weight decay | 0 | 0,01 | Đo tác động riêng của weight decay |
| D — Kết hợp | 0,25 | 0,01 | Kiểm tra tương tác giữa hai cách điều chuẩn |

Để so sánh đáng tin:

1. Giữ cố định train/validation/test, preprocessing, kiến trúc nền, budget, định nghĩa metric và quy tắc chọn checkpoint.
2. Dùng seed và DataLoader generator **được khởi tạo lại** cho mỗi cấu hình; khi có thể, dùng nhiều seed để ước lượng độ biến động.
3. Chọn cấu hình bằng **validation metric chính**, không bằng gap nhỏ nhất.
4. Báo cả train eval loss, val eval loss, generalization gap, epoch tốt nhất, chi phí và metric nghiệp vụ.
5. Chỉ đánh giá test **một lần theo giao thức cuối**, sau khi đã quyết định cấu hình.

### 9.1. Ví dụ xây bảng kết quả từ hàm fit

```python
configs = [
    {"dropout": 0.0, "weight_decay": 0.0},
    {"dropout": 0.25, "weight_decay": 0.0},
    {"dropout": 0.0, "weight_decay": 1e-2},
    {"dropout": 0.25, "weight_decay": 1e-2},
]

ablation = []
for cfg in configs:
    candidate, hist, chosen_epoch = fit_with_monitoring(
        **cfg, epochs=100, patience=15
    )
    # Chọn hàng ở epoch thực sự có validation loss tốt nhất.
    record = hist[chosen_epoch - 1]
    ablation.append({
        **cfg,
        "best_epoch": chosen_epoch,
        "train_eval_loss": record["train_loss"],
        "val_eval_loss": record["val_loss"],
        "gap": record["loss_gap"],
        "val_accuracy": record["val_accuracy"],
    })

for result in ablation:
    print(result)
```

Ví dụ phần 5 đặt lại seed và DataLoader generator, nên các cấu hình bắt đầu từ điều kiện ngẫu nhiên dễ đối chiếu. Nhưng chỉ **một seed** chưa đủ chứng minh cải thiện ổn định. Không tính metric test của từng cấu hình để quyết định chọn cấu hình.

**Ví dụ phản trực giác:** một model dự đoán toàn bộ mẫu thuộc lớp đa số có train accuracy 65% và validation accuracy 65%, gap bằng 0. Model khác có train accuracy 93%, validation accuracy 88%, gap 5 điểm %. Với cùng cách chia hợp lệ, model thứ hai có **validation accuracy cao hơn đáng kể**, mặc dù gap lớn hơn. Không nên chọn model thứ nhất chỉ vì gap nhỏ.

## 10. Learning curves theo kích thước tập train

Ngoài đường theo epoch, ta có thể vẽ hiệu năng khi tăng **số đơn vị train độc lập**, giữ nguyên validation:

```text
Số đơn vị train độc lập →  10%    25%    50%    75%   100%
Train metric                  ...    ...    ...    ...    ...
Validation metric             ...    ...    ...    ...    ...
Gap                          ...    ...    ...    ...    ...
```

| Xu hướng quan sát | Gợi ý |
|---|---|
| Val tốt dần và gap thu hẹp khi tăng số nhóm train | Thêm dữ liệu độc lập có thể rất hữu ích |
| Train/val cùng thấp dù tăng dữ liệu | Cân nhắc model, feature, loss hoặc tối ưu |
| Val ít thay đổi dù train tăng | Kiểm tra domain shift, nhãn nhiễu và giới hạn kiến trúc |
| Hiệu năng dao động mạnh giữa các tập con | Cỡ mẫu độc lập thấp hoặc phân phối nhóm không ổn định |

**Cách lấy tập con phải phù hợp mục tiêu.** Nếu cần dự đoán bệnh nhân mới, lấy mẫu 10%, 25%, ... ở mức **bệnh nhân** (cùng toàn bộ dữ liệu con của mỗi bệnh nhân), không lấy ngẫu nhiên từng patch. Với dự báo tương lai, mở rộng khoảng train **về quá khứ** hoặc thêm chuỗi độc lập, không đưa tương lai vào train.

Learning curve giúp dự đoán **xu hướng lợi ích** của bổ sung dữ liệu, nhưng không bảo đảm giá trị metric khi dữ liệu tương lai thực sự được thu thập.

## 11. Validation nhỏ, độ bất định và nhiều lần tuning

Accuracy 90% trên 20 mẫu tương ứng 18/20 dự đoán đúng; chỉ thêm một lỗi đã làm giảm **5 điểm phần trăm**. Nếu có 2.000 mẫu độc lập, một lỗi thêm làm thay đổi 0,05 điểm phần trăm. Vì vậy, validation nhỏ có thể làm đường cong metric rất nhiễu.

Đối với accuracy với các phép thử Bernoulli độc lập, một xấp xỉ sai số chuẩn:

\[
\mathrm{SE}(\widehat p)
\approx\sqrt{\frac{\widehat p(1-\widehat p)}{N}}.
\]

Công thức chỉ có ý nghĩa theo **giả định mẫu độc lập, cùng xác suất thành công**; không nên áp dụng nguyên xi cho 1.000 ảnh từ 10 bệnh nhân hoặc các bước chuỗi thời gian có tương quan mạnh. Đơn vị resampling và khoảng tin cậy cần theo **nhóm độc lập, block thời gian hoặc cấu trúc đồ thị**.

### 11.1. Tránh overfit vào validation

Nếu thử hàng trăm tổ hợp learning rate, dropout, weight decay, augmentation, architecture rồi chỉ giữ cấu hình có validation tốt nhất, bản thân quá trình lựa chọn có thể khai thác nhiễu trong validation. Một số biện pháp:

- Xác định trước metric chính, ngân sách tuning và tiêu chí dừng.
- Xem khoảng tin cậy hoặc độ biến động qua seed/fold hợp lệ.
- Với ít nhóm độc lập, cân nhắc **grouped cross-validation**, hoặc **rolling-origin validation** cho chuỗi thời gian.
- Giữ test cuối **ngoài mọi bước điều chỉnh**.
- Nếu kết quả test đã dẫn đến thay đổi đáng kể quy trình, cần test mới để có phép đo cuối thực sự độc lập.

**Overfitting của trọng số trên train** và **overfitting của quy trình tuning trên validation** là hai cơ chế khác nhau; cả hai đều có thể khiến ước lượng hiệu năng bị lạc quan.

## 12. Cách diễn giải trên các dạng dữ liệu học sâu

| Dạng dữ liệu | Metric/gap hữu ích | Cấu trúc đánh giá phải lưu ý |
|---|---|---|
| **Ảnh** | CE, macro-F1, accuracy; IoU/Dice cho segmentation | Ảnh gốc, bệnh nhân/sản phẩm, camera/bệnh viện; tránh crop trùng giữa tập |
| **Âm thanh** | Loss, WER/CER hoặc F1 sự kiện | Speaker, recording, session, microphone, tiếng ồn |
| **Văn bản** | Token loss, perplexity khi phù hợp, F1/accuracy downstream | Near duplicates, tài liệu gốc, hội thoại, thời gian xuất bản |
| **Chuỗi thời gian** | MAE/RMSE theo horizon, sự kiện/cảnh báo | Chronological split, lookback, nhãn tương lai và concept drift |
| **Đồ thị** | Node/edge/graph loss; ROC-AUC, MRR, F1 tùy tác vụ | Transductive vs inductive, graph ID, message passing và target edges |

### 12.1. Masking trên chuỗi và ảnh phân đoạn

Nếu chuỗi văn bản/audio có padding, train loss cần được tổng hợp theo **token/frame hợp lệ**; so với val loss theo **cùng đơn vị**. Nếu ảnh segmentation có pixel ignore-index, loss theo toàn bộ pixel khác loss trên pixel có nhãn. Khi mật độ mask khác nhau giữa hai tập, một cách tổng hợp thiếu nhất quán có thể tạo gap giả.

### 12.2. Dự đoán graph mới khác dự đoán node trong graph đã biết

Với graph classification, mỗi graph có thể chứa hàng chục hoặc hàng triệu nút nhưng chỉ một label graph. Loss có thể cần **trung bình theo graph**, không theo node. Trong node classification, loss thường lấy trên các node có nhãn. Với giao thức transductive trên một graph cố định, đặc trưng node test có thể xuất hiện trong đồ thị đầu vào theo giao thức, nhưng **nhãn test không được tham gia loss**; đây không đo tổng quát sang graph mới. Muốn đánh giá graph mới, phải thiết kế split tương ứng.

### 12.3. Mô hình tiền huấn luyện

Với pretrained encoder, cần biết corpus/ảnh/graph tiền huấn luyện có thể chứa dữ liệu benchmark chưa. Nếu đã học trên mẫu trùng hoặc gần trùng validation/test, đánh giá có nguy cơ contamination. Khi fine-tune theo giai đoạn, thay đổi freeze/unfreeze backbone, learning rate từng parameter group và normalization cũng có thể ảnh hưởng gap; không quy hết cho dropout.

## 13. Tình huống thực tế giả lập: phát hiện lỗi sản phẩm

Giả sử một mạng phân loại ảnh nhận diện sản phẩm lỗi từ nhiều camera và ca sản xuất. Mục tiêu triển khai là **sản phẩm/ca sản xuất mới**. Mỗi sản phẩm có nhiều ảnh từ các góc, vì vậy random split từng ảnh có thể đặt các ảnh rất giống nhau vào cả train và validation.

*Bảng số liệu giả định phục vụ thảo luận:*

| Giao thức | Train macro-F1 | Val macro-F1 | Gap | Diễn giải |
|---|---:|---:|---:|---|
| A — Random từng ảnh | 0,98 | 0,97 | 0,01 | Gap rất nhỏ, nhưng có thể chung sản phẩm/camera |
| B — Split theo ca/sản phẩm, khác camera | 0,97 | 0,71 | 0,26 | Phản ánh thực thể/domain mới; có thể shift |
| C — Cùng split B, augment hợp lệ | 0,91 | 0,79 | 0,12 | Validation tốt hơn B, nhưng cần thêm kiểm chứng |

Không thể kết luận A tốt hơn C chỉ bằng gap. Nếu hệ thống cần hoạt động trên ca/sản phẩm mới, **giao thức B/C gần yêu cầu triển khai hơn**. Nếu metric của C tiếp tục vượt B qua nhiều seed và external test, augmentation là ứng viên có bằng chứng; chưa thể kết luận chỉ từ một bảng giả định.

**Quy trình thực nghiệm đề xuất:**

1. Chốt nhóm và thời gian split, loại near-duplicate/ảnh chung nguồn giữa tập.
2. Xác định metric chính: macro-F1, recall lỗi nghiêm trọng và chi phí false negative, bên cạnh CE.
3. Đo cả `train_step_loss`, `train_eval_loss`, `val_eval_loss` và F1; ghi số mẫu/sản phẩm/camera từng tập.
4. Quan sát xu hướng gap qua epoch, dùng early stopping trên metric đã chọn trước.
5. Chạy ablation dropout, weight decay, augmentation và mức độ phức tạp model.
6. Phân tích khó khăn theo camera/ca/lớp hiếm, độ biến động theo seed và kết quả test cuối.

## 14. Bài tập tự kiểm tra

**Câu 1.** Tại epoch 12, train eval CE = 0,24, val CE = 0,49; train accuracy = 94%, val accuracy = 85%. Tính hai gap. Đủ kết luận overfitting chưa?

**Câu 2.** Model dùng dropout 0,5 và augmentation chỉ train. Có `train_step_loss=0.72`, `train_eval_loss=0.40`, `val_eval_loss=0.46`. Gap nào được ưu tiên để so trên cùng điều kiện?

**Câu 3.** Val loss tại epoch 5, 10, 15, 20 là 0,41; 0,33; 0,37; 0,45. Train loss giảm đều. Nếu chọn checkpoint theo val loss, giữ epoch nào?

**Câu 4.** Validation batch A có 100 mẫu, mean CE 0,2; batch B có 10 mẫu, mean CE 0,8. Mean CE trên 110 mẫu là bao nhiêu? Trung bình hai batch có đúng không?

**Câu 5.** Model A luôn đoán lớp đa số, đạt 65% train accuracy và 65% val accuracy. Model B đạt 92% train và 88% val accuracy. Với cùng split hợp lệ, có nên chọn A vì gap bằng 0 không?

**Câu 6.** Nêu ba lý do hợp lệ khiến val loss thấp hơn training step loss và mô tả một phép đo giúp phân biệt với lỗi dữ liệu.

**Câu 7.** Model phân loại âm thanh có train WER thấp nhưng WER trên speaker mới cao ngay từ đầu; split theo speaker là hợp lệ. Nên kiểm tra gì trước khi quy toàn bộ vấn đề cho overfitting?

**Câu 8.** Tại sao cần **khôi phục best checkpoint** sau early stopping? Tại sao đôi khi nên tách `min_delta` kiểm soát patience khỏi việc lưu `global_best`?

**Câu 9.** Có 12.000 ảnh từ 40 bệnh nhân. Vì sao không thể coi khoảng tin cậy accuracy như 12.000 quan sát độc lập? Nên split và resample ở mức nào khi cần bệnh nhân mới?

**Câu 10.** Một GNN đo train loss trung bình theo **node**, val loss trung bình theo **graph**. Có nên tính chênh lệch hai giá trị này để kết luận overfitting không?

### Đáp án tự đối chiếu

1. \(\Delta_L=0{,}49-0{,}24=0{,}25\), gap accuracy \(94\%-85\%=9\) **điểm phần trăm**. Đây là tín hiệu cần theo dõi, chưa đủ xác định nguyên nhân chỉ qua một epoch.
2. Nên so `val_eval_loss - train_eval_loss = 0.46 - 0.40 = 0.06`. Training step loss chịu dropout, augmentation và đo trên trọng số thay đổi trong epoch.
3. **Epoch 10**, vì val loss 0,33 là nhỏ nhất trong bốn mốc, dù train có thể tiếp tục giảm ở epoch sau.
4. \((100\times0{,}2+10\times0{,}8)/110=28/110\approx0{,}2545\), không phải trung bình đơn giản \((0{,}2+0{,}8)/2=0{,}5\).
5. **Không.** Model B có validation accuracy cao hơn, dù gap lớn hơn. Mục tiêu là chất lượng tổng quát hóa phù hợp ứng dụng, không phải gap thấp nhất.
6. Dropout bật trong train, augmentation làm train khó hơn, training objective có regularization penalty không có ở validation; cũng có thể do thời điểm đo khác. Hãy chạy cùng `model.eval()` trên cả train và val bằng cùng criterion.
7. Kiểm tra khác biệt speaker/microphone/session/độ ồn/độ dài clip, chất lượng nhãn, WER theo nhóm, số nhóm độc lập và nguồn dữ liệu. Cân nhắc domain shift, không chỉ tăng weight decay.
8. Epoch cuối có thể kém checkpoint val tốt nhất. Nên lưu `global_best_state` khi val loss thực sự giảm, còn `min_delta` chỉ quyết định khi nào reset bộ đếm chờ, để không bỏ sót cải thiện nhỏ.
9. Ảnh cùng bệnh nhân có tương quan, số đơn vị độc lập phù hợp thấp hơn 12.000. Chia theo `patient_id` và cân nhắc resampling theo bệnh nhân khi mục tiêu là bệnh nhân mới.
10. **Không.** Hai loss trung bình theo hai đơn vị khác nhau. Trước hết phải thống nhất đơn vị loss, reduction và điều kiện đánh giá phù hợp với nhiệm vụ.

## Ghi nhớ

- Overfitting thường biểu hiện khi **train tiếp tục cải thiện còn validation không cải thiện hoặc xấu đi**, nhưng gap lớn đơn lẻ chưa xác định nguyên nhân.
- Với loss, dùng \(\Delta_L=L_{\mathrm{val}}-L_{\mathrm{train}}\); với metric tăng-càng-tốt, dùng \(\Delta_M=M_{\mathrm{train}}-M_{\mathrm{val}}\); **luôn báo cả hai giá trị gốc**.
- So **train eval loss và validation eval loss trên cùng checkpoint**, cùng hàm loss, chế độ và cách tổng hợp; không nhầm với training step loss.
- **Early stopping** chọn và khôi phục checkpoint theo validation; test độc lập chỉ dùng sau khi khóa quy trình.
- **Gap bằng 0 không đồng nghĩa mô hình tốt**: một model kém trên cả hai tập cũng có thể có gap bằng 0.
- Luôn kiểm tra **leakage, domain shift, nhóm độc lập, nhãn nhiễu, masking và độ bất định** trước khi quy mọi vấn đề cho regularization.
- Đánh giá hiệu quả của dropout, weight decay, augmentation và độ phức tạp mô hình bằng **ablation**, nhiều seed khi thích hợp và metric nghiệp vụ trên dữ liệu đại diện.

Theo dõi khoảng cách train–validation là quy trình **đo nhất quán → kiểm tra giả định dữ liệu → chẩn đoán → thử thay đổi có kiểm soát → xác minh bằng validation và test độc lập**. Khi làm đúng, nó giúp so sánh kiến trúc, biểu diễn và phương pháp tối ưu trong **AI_DEEP_LEARNING** một cách tái lập và đáng tin cậy.
