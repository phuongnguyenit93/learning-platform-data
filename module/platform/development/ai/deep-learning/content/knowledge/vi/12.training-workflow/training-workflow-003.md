# Tổ chức validation loop đúng chế độ và không cập nhật tham số

Một mô hình có thể được huấn luyện đúng công thức, nhưng kết quả validation vẫn sai lệch nếu vòng lặp đánh giá sử dụng nhầm chế độ huấn luyện, thay đổi trạng thái Batch Normalization, tích lũy loss không đúng hoặc vô tình gọi bước cập nhật optimizer. **Validation loop** không chỉ là “chạy model trên một tập dữ liệu khác”; nó phải là một phép đo nhất quán, không làm thay đổi mô hình đang được đánh giá.

Trong module **AI_DEEP_LEARNING**, quy tắc này áp dụng khi xây dựng, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Một vòng lặp validation đáng tin cậy là cơ sở để so sánh kiến trúc, lựa chọn phương pháp tối ưu, điều chỉnh learning rate, dừng sớm và chọn checkpoint tốt nhất bằng kết quả thực nghiệm.

Sau bài học, người học có thể:

- Phân biệt **chế độ module**, **chế độ autograd** và **bước cập nhật optimizer** trong PyTorch.
- Viết validation loop sử dụng `model.eval()` và `torch.inference_mode()` hoặc `torch.no_grad()` đúng mục đích.
- Giải thích vai trò của Dropout, BatchNorm, tham số học và bộ đệm (*buffer*) khi đánh giá.
- Tính đúng loss/metric ở cấp **toàn tập**, kể cả batch cuối nhỏ hơn và dữ liệu có mask.
- Tích hợp validation vào quy trình train, early stopping, scheduler và checkpoint mà không sử dụng tập test để chọn mô hình.
- Tự kiểm tra rằng trọng số, running statistics và trạng thái optimizer không thay đổi sau validation.

## 1. Validation là gì, khác train và test ở đâu?

Giả sử mô hình \(f_{\boldsymbol{\theta}}\) được huấn luyện trên tập \(\mathcal{D}_{\mathrm{train}}\). Mỗi bước train tìm cách giảm loss bằng cách cập nhật tham số:

\[
\boldsymbol{\theta}_{t+1}
=\operatorname{OptimizerStep}
\left(\boldsymbol{\theta}_t,\,
\nabla_{\boldsymbol{\theta}}
\mathcal{L}_{\mathrm{train}}(\boldsymbol{\theta}_t)\right).
\]

**Validation** sử dụng một tập dữ liệu tách biệt \(\mathcal{D}_{\mathrm{val}}\) để *đo lường* mô hình tại tham số hiện tại, chẳng hạn:

\[
\mathcal{L}_{\mathrm{val}}(\boldsymbol{\theta})
=\frac{1}{N_{\mathrm{val}}}
\sum_{i=1}^{N_{\mathrm{val}}}
\ell\bigl(f_{\boldsymbol{\theta}}(\boldsymbol{x}_i),y_i\bigr).
\]

Trong lần đánh giá bình thường, vòng lặp validation **không cập nhật** \(\boldsymbol{\theta}\). Kết quả validation có thể được dùng *sau đó* để điều chỉnh lịch learning rate, lựa chọn siêu tham số, dừng sớm hoặc chọn checkpoint. Việc đó khác với cập nhật trọng số bằng gradient trên chính dữ liệu validation.

| Vai trò | Train | Validation | Test |
| --- | --- | --- | --- |
| Mục tiêu | Học tham số từ dữ liệu | Đo chất lượng và chọn cấu hình/epoch | Đánh giá cuối cùng sau khi đã chốt mô hình |
| Chạy forward | Có | Có | Có |
| Tính gradient cho optimizer | Có | Không, trong quy trình đánh giá thông thường | Không |
| Gọi `optimizer.step()` | Có, theo chu kỳ cập nhật | Không | Không |
| Dropout | Thường bật | Tắt | Tắt |
| BatchNorm với running stats | Thường cập nhật thống kê trong train | Dùng thống kê đã học; không cập nhật | Tương tự validation |
| Chọn siêu tham số theo metric | Không trực tiếp | Có | Không |

Ba tập cần được chia theo đơn vị độc lập phù hợp với bài toán. Ví dụ, cùng một bệnh nhân, người nói, thiết bị hoặc chuỗi nguồn không nên xuất hiện ở cả train và validation nếu mục tiêu là tổng quát hóa sang bệnh nhân, người nói, thiết bị hoặc chuỗi mới. Với dự báo chuỗi thời gian, validation phải nằm sau giai đoạn train và không nhận thông tin tương lai chưa có tại thời điểm dự đoán.

**Không fit preprocessing trên validation.** Imputer, bộ chuẩn hóa, vocabulary học từ corpus hiện tại, feature selector hoặc encoder học có giám sát phải được fit trong phạm vi train theo giao thức đánh giá. Validation chỉ đi qua phép `transform`/suy luận của các đối tượng đã fit. Một validation loop “không optimizer step” vẫn có thể cho kết quả sai nếu pipeline dữ liệu bị rò rỉ.

## 2. Ba cơ chế độc lập trong PyTorch

Để đánh giá đúng, cần tách ba câu hỏi:

1. **Module đang dùng hành vi train hay eval?**
2. **Autograd có ghi lại đồ thị đạo hàm hay không?**
3. **Có thao tác nào thay đổi tham số hoặc trạng thái mô hình hay không?**

Ba câu hỏi liên quan nhưng không đồng nghĩa.

### 2.1. `model.train()` và `model.eval()` điều khiển hành vi của module

- `model.train()` bật chế độ train cho module và các module con.
- `model.eval()` tương đương `model.train(False)`, đặt module và module con ở chế độ đánh giá.
- Thuộc tính `model.training` cho biết trạng thái train/eval của module.

Hai lệnh này **không** tự động bật/tắt autograd; chúng chủ yếu ảnh hưởng những lớp có hành vi khác theo chế độ, ví dụ Dropout và BatchNorm.

Với Dropout có xác suất \(p\), hành vi thường gặp:

\[
\operatorname{Dropout}_{\mathrm{train}}(x)
=\frac{m}{1-p}x,\quad
m\sim\operatorname{Bernoulli}(1-p),
\qquad
\operatorname{Dropout}_{\mathrm{eval}}(x)=x.
\]

Trong train, Dropout làm ngẫu nhiên các phần tử và điều chỉnh tỉ lệ để duy trì kỳ vọng. Trong eval, Dropout hoạt động như identity. Nếu validation chạy trong train mode, metric có thể biến động do mask Dropout dù trọng số không đổi.

Với BatchNorm có `track_running_stats=True`, trong train nó sử dụng thống kê của mini-batch và cập nhật `running_mean`, `running_var` và `num_batches_tracked`. Trong eval, nó sử dụng running statistics đã lưu. **Những thống kê này là buffer, không phải tham số học qua gradient**, nhưng thay đổi của chúng vẫn có thể ảnh hưởng đến dự đoán sau đó.

**Ngoại lệ cần biết:** BatchNorm được cấu hình `track_running_stats=False` không lưu running statistics thông thường, nên có thể tiếp tục dựa trên batch statistics ngay cả khi eval. Vì vậy `model.eval()` không bảo đảm mọi kiến trúc đều cho dự đoán độc lập với cách chia batch.

### 2.2. `torch.no_grad()` và `torch.inference_mode()` điều khiển autograd

Hai context thường dùng để không tạo đồ thị đạo hàm trong validation:

~~~python
model.eval()
with torch.no_grad():
    outputs = model(inputs)
~~~

hoặc:

~~~python
model.eval()
with torch.inference_mode():
    outputs = model(inputs)
~~~

`torch.no_grad()` tắt ghi đồ thị reverse-mode autograd cho hầu hết phép toán trong context; tensor đầu ra thường không có lịch sử gradient. `torch.inference_mode()` còn bỏ một số cơ chế theo dõi phiên bản/view liên quan đến autograd và thường giảm overhead khi chỉ suy luận, nhưng có hạn chế hơn khi tái sử dụng tensor được tạo trong context ở phép toán cần autograd.

**Chọn lựa thực tế:** validation tiêu chuẩn chỉ đo loss/metric thì `torch.inference_mode()` là lựa chọn tốt. Nếu workflow cần tạo tensor rồi dùng lại trong tính toán có gradient, hoặc có một cơ chế autograd đặc biệt, hãy xem xét `torch.no_grad()` và kiểm chứng luồng dữ liệu. Đừng dùng `inference_mode()` cho phần train cần gọi `backward()`.

### 2.3. Không gọi update mới bảo đảm tham số không thay đổi theo optimizer

`model.eval()` **không khóa tham số**. `torch.no_grad()` và `torch.inference_mode()` **không vô hiệu hóa optimizer**. Nếu vẫn gọi `optimizer.step()`, optimizer có thể cập nhật tham số dựa trên gradient cũ còn lưu; các context trên không bảo vệ khỏi thao tác update ngoài ý muốn.

Ngược lại, chỉ bỏ `optimizer.step()` mà không gọi `model.eval()` vẫn có nguy cơ **cập nhật buffer BatchNorm** trong forward. Và nếu không tắt autograd, forward validation có thể tạo đồ thị không cần thiết, tăng sử dụng bộ nhớ.

| Thao tác | Tắt Dropout / dùng running stats BN? | Không tạo đồ thị gradient? | Tự cấm cập nhật tham số? |
| --- | --- | --- | --- |
| `model.eval()` | Có, với lớp hỗ trợ chế độ | Không | Không |
| `torch.no_grad()` | Không | Có, trong phạm vi context | Không |
| `torch.inference_mode()` | Không | Có, với hạn chế dành cho suy luận | Không |
| Không gọi `optimizer.step()` | Không | Không | Tránh update **do optimizer step**; custom code vẫn có thể đổi state |
| `requires_grad_(False)` | Không | Ngăn gradient cho những tham số đã khóa | Không phải cơ chế thay thế eval hoặc kiểm soát update |

**Bộ ba nên dùng cho validation PyTorch:** gọi `model.eval()`, thực hiện forward/loss/metric trong `torch.inference_mode()` (hoặc `torch.no_grad()`), và **không gọi** `backward()` hay `optimizer.step()`.

### 2.4. Khi nào cần khôi phục chế độ trước đó?

Nếu validation nằm xen giữa các bước train trong cùng epoch, nên ghi nhớ trạng thái trước khi gọi `eval()`:

~~~python
was_training = model.training
model.eval()
try:
    with torch.inference_mode():
        # Chạy validation; không backward, không optimizer.step().
        ...
finally:
    model.train(was_training)
~~~

Nếu validation luôn diễn ra **sau khi kết thúc epoch**, cách đơn giản hơn là đặt `model.train()` ở đầu **mỗi** epoch tiếp theo. Cần tránh quên bước này: nếu giữ eval mode cho các epoch train sau, Dropout bị tắt và BatchNorm không còn cập nhật running statistics theo chế độ mong muốn.

## 3. Hình dung vòng lặp chuẩn

~~~mermaid
flowchart TD
    A["Bắt đầu epoch"] --> B["model.train()"]
    B --> C["Train batches: forward → loss → backward → optimizer.step"]
    C --> D["model.eval()"]
    D --> E["torch.inference_mode()"]
    E --> F["Validation batches: forward → loss/metrics"]
    F --> G["Tổng hợp trên toàn bộ validation"]
    G --> H["scheduler / early stopping / best checkpoint"]
    H --> I{"Còn huấn luyện?"}
    I -->|Có| A
    I -->|Không| J["Nạp best model → test một lần"]
~~~

Trong sơ đồ, scheduler dùng validation metric như `ReduceLROnPlateau` có thể đổi **learning rate trong optimizer** sau khi nhận loss validation. Điều đó không có nghĩa vòng lặp validation cập nhật trọng số. Lịch learning rate, bộ đếm early stopping và file checkpoint là **trạng thái điều phối huấn luyện**, khác với các tham số của mô hình đang được đo.

Một quy trình chặt chẽ xác định rõ **thời điểm đo**: validation được chạy sau khi hoàn thành những optimizer step nào, lấy kết quả trên phiên bản trọng số nào, và checkpoint `best` được lưu khi metric vừa cải thiện.

## 4. Tính loss và metric đúng ở cấp toàn bộ tập validation

### 4.1. Vì sao không lấy trung bình của các batch mean một cách mù quáng?

Giả sử validation có \(N\) mẫu và được chia thành \(K\) batch; batch thứ \(k\) chứa \(n_k\) mẫu và có loss trung bình \(\overline{\ell}_k\). Nếu mỗi mẫu đóng góp ngang nhau, loss trung bình của **toàn tập** là:

\[
\boxed{
\overline{\mathcal{L}}_{\mathrm{val}}
=\frac{\sum_{k=1}^{K} n_k\overline{\ell}_k}
{\sum_{k=1}^{K} n_k}
}.
\]

Không nên dùng \(\tfrac{1}{K}\sum_k\overline{\ell}_k\) khi kích thước batch khác nhau. Batch cuối thường nhỏ hơn; lấy trung bình các batch mean sẽ cho batch nhỏ trọng số quá lớn.

**Ví dụ tính tay:** ba batch chứa lần lượt \(64\), \(64\) và \(10\) mẫu, loss mean lần lượt là \(0.20\), \(0.40\) và \(0.90\).

\[
\begin{aligned}
\mathcal{L}_{\mathrm{weighted}}
&=\frac{64(0.20)+64(0.40)+10(0.90)}{64+64+10}\\
&=\frac{47.4}{138}\approx\boxed{0.3435},
\end{aligned}
\]

trong khi trung bình các batch mean là \((0.20+0.40+0.90)/3=\boxed{0.50}\), chênh lệch đáng kể.

Cách chắc chắn nhất là sử dụng loss có `reduction="sum"` và cộng tổng, sau đó chia cho **đơn vị đánh giá đúng**:

~~~python
total_loss = 0.0
total_examples = 0

# criterion = nn.BCEWithLogitsLoss(reduction="sum")
# logits, targets tương ứng cùng shape [B].
with torch.inference_mode():
    for features, targets in validation_loader:
        logits = model(features)
        total_loss += criterion(logits, targets).item()
        total_examples += targets.numel()

mean_loss = total_loss / total_examples
~~~

Đoạn minh họa giả định mục tiêu nhị phân **một giá trị mỗi mẫu**, không có mask hoặc trọng số phức tạp; trong một validation loop thực tế vẫn cần `model.eval()` và chuyển dữ liệu sang đúng device.

Nếu dùng loss reduction `mean` cho từng batch và các mẫu có trọng số như nhau, có thể cộng `loss.item() * batch_size` rồi chia tổng mẫu. **Ngoại lệ:** với `CrossEntropyLoss` có `weight` cho các lớp, reduction `mean` có thể dùng mẫu số là tổng trọng số mục tiêu chứ không đơn thuần là số mẫu; không nhân số mẫu rồi coi đó là trung bình có trọng số chuẩn. Với `ignore_index` hoặc mask, cần xác định **số vị trí hợp lệ** và quy tắc chuẩn hóa thực sự trước khi cộng gộp.

### 4.2. Đếm metric theo đơn vị phù hợp

Với phân loại một nhãn/mẫu, accuracy toàn tập là:

\[
\operatorname{Accuracy}
=\frac{\sum_k c_k}{\sum_k n_k},
\]

trong đó \(c_k\) là số dự đoán đúng ở batch \(k\). Nếu tính mean accuracy từng batch rồi lấy trung bình không trọng số, vấn đề batch cuối nhỏ xuất hiện tương tự loss.

Với bài toán nhị phân, có thể tích lũy số đếm confusion matrix:

| | Nhãn thực dương | Nhãn thực âm |
| --- | --- | --- |
| Dự đoán dương | TP | FP |
| Dự đoán âm | FN | TN |

Từ số đếm trên **toàn bộ validation**:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},\qquad
\operatorname{Recall}=\frac{TP}{TP+FN},
\]

\[
\operatorname{F1}=\frac{2TP}{2TP+FP+FN}.
\]

Khi mẫu số bằng 0, cần quy ước rõ cách xử lý (ví dụ trả 0 hoặc báo undefined), không để phép chia gây NaN âm thầm. **F1 toàn tập không bằng trung bình F1 của từng batch** vì đây là hàm phi tuyến của tổng TP/FP/FN.

Trong phân loại nhị phân bằng **một logit**, ngưỡng xác suất \(0.5\) tương đương ngưỡng logit \(0\):

~~~python
predicted_class = (logits >= 0.0).long()
# Tương đương: (torch.sigmoid(logits) >= 0.5).long()
~~~

Ngưỡng phải được chọn theo quy ước từ trước hoặc điều chỉnh **trên validation**, không chọn theo test. Khi lựa chọn ngưỡng dựa trên chính validation dùng báo cáo, metric validation mang tính phục vụ chọn mô hình; muốn ước lượng khách quan hơn, cần test hoặc một bộ đánh giá độc lập chưa dùng để điều chỉnh.

### 4.3. AUC, PR-AUC và metric cần dữ liệu toàn tập

ROC-AUC và PR-AUC phụ thuộc **thứ tự xếp hạng xác suất hoặc score giữa các mẫu ở nhiều batch**. Không thể tính đúng AUC toàn tập bằng cách lấy trung bình AUC theo batch. Có hai hướng:

- Lưu score và nhãn của từng mẫu (thường chuyển về CPU), sau vòng lặp tính metric trên toàn tập.
- Sử dụng metric streaming hoặc xấp xỉ được thiết kế đúng cho thống kê cần đo, và ghi rõ sai số/xấp xỉ nếu có.

Với tập rất lớn, lưu tất cả dự đoán có thể tốn bộ nhớ. Có thể ghi score/nãn thành từng phần có quản lý bộ nhớ hoặc dùng metric hỗ trợ cập nhật theo từng batch. Không giả định metric nào cũng có cách cộng dồn giống accuracy hoặc loss.

### 4.4. Token, pixel, frame và mask

Đơn vị “một mẫu” không phải lúc nào cũng trùng đơn vị của loss:

- **Phân loại ảnh:** thường một nhãn cho mỗi ảnh, mẫu số là số ảnh.
- **Phân đoạn ảnh:** loss có thể tính trên từng pixel; cần quy định cách trọng số giữa ảnh nhỏ/lớn, pixel bị ignore và lớp hiếm.
- **Dự đoán ngôn ngữ:** cross-entropy có thể tính trên từng token hợp lệ; token padding và vị trí không cần dự đoán phải bị mask.
- **Âm thanh:** một đoạn có thể có nhiều frame, độ dài khác nhau; cần mask các frame padding.
- **Chuỗi thời gian:** mỗi cửa sổ có thể chứa nhiều mốc dự đoán; phải xác định trung bình theo mốc hay theo chuỗi.
- **Đồ thị:** metric cấp node, edge hoặc graph có mẫu số khác nhau; tránh cân bằng ngầm sai giữa các graph kích thước rất khác.

Ví dụ cross-entropy trên token với nhãn `-100` cho các vị trí bị bỏ qua:

~~~python
import torch.nn.functional as F

# token_logits: [B, T, vocab_size]
# token_targets: [B, T], vị trí padding dùng -100
valid_positions = (token_targets != -100).sum().item()
loss_sum = F.cross_entropy(
    token_logits.transpose(1, 2),
    token_targets,
    ignore_index=-100,
    reduction="sum",
).item()

# Cộng loss_sum và valid_positions qua mọi batch rồi mới chia.
~~~

Ví dụ dùng cross-entropy **không có trọng số lớp**. Nếu `valid_positions == 0`, không chia và cần xác minh nguyên nhân của batch toàn padding. Với metric phân đoạn, cần phân biệt **micro IoU** từ tổng giao/hợp theo toàn tập với **mean IoU** tính trung bình trên từng lớp hoặc từng ảnh theo quy ước cụ thể.

## 5. Thực hành: PyTorch validation loop hoàn chỉnh

Ví dụ dưới đây có thể chạy với **PyTorch** mà không tải dữ liệu từ Internet. Ta tạo dữ liệu tổng hợp phân loại nhị phân, chia train/validation/test, chuẩn hóa chỉ từ train, rồi dùng một mạng chứa cả **Dropout lẫn BatchNorm** để thấy rõ vì sao chế độ đánh giá quan trọng.

### 5.1. Tạo dữ liệu và DataLoader

~~~python
from copy import deepcopy

import torch
import torch.nn.functional as F
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

SEED = 2026
torch.manual_seed(SEED)
generator = torch.Generator().manual_seed(SEED)

# Dữ liệu tổng hợp i.i.d.; không phải dữ liệu thực tế.
features = torch.randn(2400, 12, generator=generator)
noise = 0.12 * torch.randn(2400, generator=generator)
score = (
    1.2 * features[:, 0] * features[:, 1]
    + 0.7 * torch.sin(features[:, 2])
    - 0.4 * features[:, 3]
    + noise
)
labels = (score > 0).long()

indices = torch.randperm(2400, generator=generator)
train_ids = indices[:1500]
val_ids = indices[1500:1950]
test_ids = indices[1950:]

# Mean/std chỉ từ train, để val/test không tác động preprocessing.
train_mean = features[train_ids].mean(dim=0, keepdim=True)
train_std = features[train_ids].std(
    dim=0, keepdim=True, unbiased=False
).clamp_min(1e-6)
normalized = (features - train_mean) / train_std

train_data = TensorDataset(normalized[train_ids], labels[train_ids])
val_data = TensorDataset(normalized[val_ids], labels[val_ids])
test_data = TensorDataset(normalized[test_ids], labels[test_ids])

train_loader = DataLoader(
    train_data,
    batch_size=64,
    shuffle=True,
    generator=torch.Generator().manual_seed(SEED + 1),
)
val_loader = DataLoader(
    val_data, batch_size=128, shuffle=False
)
test_loader = DataLoader(
    test_data, batch_size=128, shuffle=False
)

assert len(train_data) == 1500
assert len(val_data) == len(test_data) == 450
assert torch.isfinite(normalized).all()
print("Số mẫu train/val/test:",
      len(train_data), len(val_data), len(test_data))
~~~

Với ứng dụng thật, hãy chia dữ liệu theo **nhóm hoặc thời gian** khi yêu cầu tổng quát hóa đòi hỏi; ví dụ này chỉ dùng chia ngẫu nhiên vì dữ liệu là i.i.d. tổng hợp. Cách chuẩn hóa trên toàn bộ tensor `features` sau khi tính mean/std từ train là hợp lệ về mặt thống kê (không fit lại trên val/test), nhưng với dữ liệu thực lớn hơn bộ nhớ, nên gọi phép biến đổi đó khi nạp từng tập.

### 5.2. Mô hình có BatchNorm và Dropout

~~~python
class BinaryMLP(nn.Module):
    def __init__(self):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(12, 32),
            nn.BatchNorm1d(32),
            nn.ReLU(),
            nn.Dropout(p=0.25),
            nn.Linear(32, 1),
        )

    def forward(self, x):
        # Mỗi mẫu xuất 1 logit, shape [B].
        return self.layers(x).squeeze(-1)


device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)
model = BinaryMLP().to(device)
optimizer = torch.optim.AdamW(
    model.parameters(), lr=1e-3, weight_decay=1e-3
)
~~~

Đầu ra chưa qua sigmoid vì ta dùng `binary_cross_entropy_with_logits`. Nhãn trong dataset là `torch.long` để tiện đếm accuracy, nhưng phải chuyển thành `float32`/floating point khi đưa vào binary cross-entropy. Mô hình dùng BatchNorm với batch train có ít nhất hai mẫu; nếu batch size quá nhỏ, cần xem xét GroupNorm/LayerNorm hoặc một kiến trúc không dựa trên thống kê batch.

### 5.3. Training loop riêng biệt

~~~python
def train_one_epoch(model, loader, optimizer, device):
    model.train()
    sum_loss = 0.0
    correct = 0
    count = 0

    for x, y in loader:
        x = x.to(device)
        y = y.to(device)

        optimizer.zero_grad(set_to_none=True)
        logits = model(x)
        # Loss trung bình batch để gradient không tỷ lệ với batch size.
        loss = F.binary_cross_entropy_with_logits(
            logits, y.float(), reduction="mean"
        )
        loss.backward()
        optimizer.step()

        n = y.numel()
        sum_loss += loss.item() * n
        correct += (logits.detach() >= 0).eq(y.bool()).sum().item()
        count += n

    if count == 0:
        raise ValueError("Train loader rỗng.")
    return {
        "loss": sum_loss / count,
        "accuracy": correct / count,
        "samples": count,
    }
~~~

`optimizer.zero_grad`, `loss.backward` và `optimizer.step` chỉ xuất hiện trong **train loop**. Ở đây ta dùng loss reduction mean và nhân với số mẫu để cộng gộp. Công thức hợp lệ vì mỗi mẫu có một logit/một nhãn và không dùng class weights hoặc mask.

### 5.4. Validation loop: chỉ suy luận và tích lũy thống kê

~~~python
def validate(model, loader, device):
    model.eval()  # Tắt Dropout, dùng BatchNorm running stats.
    sum_loss = 0.0
    correct = 0
    count = 0

    with torch.inference_mode():
        for x, y in loader:
            x = x.to(device)
            y = y.to(device)

            logits = model(x)
            # Dùng SUM để dễ tính loss của toàn tập.
            batch_loss_sum = F.binary_cross_entropy_with_logits(
                logits, y.float(), reduction="sum"
            )

            sum_loss += batch_loss_sum.item()
            correct += (logits >= 0).eq(y.bool()).sum().item()
            count += y.numel()

    if count == 0:
        raise ValueError("Validation loader rỗng.")

    return {
        "loss": sum_loss / count,
        "accuracy": correct / count,
        "samples": count,
    }
~~~

Điểm cần quan sát trong hàm `validate`:

1. Gọi `model.eval()` **trước** vòng forward.
2. Bao toàn bộ forward/loss/metric trong `torch.inference_mode()`.
3. **Không** gọi `optimizer.zero_grad()`, `loss.backward()` hay `optimizer.step()`.
4. Cộng **tổng loss** và số mẫu, cuối cùng mới chia.
5. Cộng số dự đoán đúng trên toàn tập, không lấy trung bình batch accuracy.
6. Không giữ tensor dự đoán trên GPU nếu chỉ cần thống kê cộng dồn.

Đoạn mã cố ý không nhận tham số `optimizer` trong hàm validation, qua đó giảm nguy cơ gọi update nhầm. Nếu cần lưu score để tính ROC-AUC, có thể tích lũy `torch.sigmoid(logits).cpu()` và nhãn CPU rồi tính metric một lần sau vòng lặp, với giới hạn bộ nhớ được cân nhắc trước.

### 5.5. Gắn validation vào vòng lặp epoch

Sau khi có hàm `train_one_epoch` và `validate`, ta dùng validation loss để điều khiển scheduler, early stopping và chọn bản trọng số tốt nhất. Mọi phiên bản model được đo **sau khi train xong epoch**, trước khi bắt đầu epoch tiếp theo.

~~~python
scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
    optimizer,
    mode="min",
    factor=0.5,
    patience=4,
)

best_val_loss = float("inf")
best_epoch = 0
best_state = deepcopy(model.state_dict())
bad_epochs = 0
early_stop_patience = 12
min_delta = 1e-4
history = []

for epoch in range(1, 81):
    train_stats = train_one_epoch(
        model, train_loader, optimizer, device
    )
    val_stats = validate(model, val_loader, device)

    # Plateau scheduler đọc validation loss nhưng không sửa trọng số.
    scheduler.step(val_stats["loss"])

    improved = val_stats["loss"] < best_val_loss - min_delta
    if improved:
        best_val_loss = val_stats["loss"]
        best_epoch = epoch
        best_state = deepcopy(model.state_dict())
        bad_epochs = 0
    else:
        bad_epochs += 1

    current_lr = optimizer.param_groups[0]["lr"]
    history.append({
        "epoch": epoch,
        "train_loss": train_stats["loss"],
        "val_loss": val_stats["loss"],
        "val_accuracy": val_stats["accuracy"],
        "lr": current_lr,
    })
    if epoch == 1 or epoch % 10 == 0 or improved:
        print(
            f"Epoch {epoch:02d} | "
            f"train_loss={train_stats['loss']:.4f} "
            f"val_loss={val_stats['loss']:.4f} "
            f"val_acc={val_stats['accuracy']:.3f} "
            f"lr={current_lr:.2e}"
        )

    if bad_epochs >= early_stop_patience:
        print("Early stopping tại epoch:", epoch)
        break

# Nạp bản mô hình có validation loss tốt nhất rồi mới đo test.
model.load_state_dict(best_state)
test_stats = validate(model, test_loader, device)
print("Best epoch:", best_epoch)
print("Best validation loss:", round(best_val_loss, 4))
print("Test của checkpoint đã chọn:", test_stats)
~~~

Lưu ý:

- `deepcopy(model.state_dict())` sao chép cả tham số và persistent buffers, bao gồm running statistics của BatchNorm. Nếu chỉ giữ tham chiếu đến các tensor trong `state_dict()`, các epoch tiếp theo có thể thay đổi dữ liệu mà bạn nghĩ là “best”.
- `ReduceLROnPlateau` khác scheduler chỉ đếm epoch: nó cần metric `val_stats["loss"]`. Những scheduler khác có thể cần `step()` sau mỗi optimizer update hoặc cuối epoch; hãy ghi rõ thứ tự.
- `min_delta` xác định mức cải thiện tối thiểu được công nhận cho early stopping. Ở ví dụ này, tiêu chí best và số epoch không cải thiện đều dựa trên **validation loss**.
- Tập **test** chỉ được đánh giá sau khi chọn xong bản best. Không nên thay `early_stop_patience` hoặc độ rộng mạng nhiều lần bằng cách nhìn test result.
- Ví dụ lưu best trong bộ nhớ cho ngắn gọn. Với huấn luyện dài, nên lưu checkpoint ra đĩa gồm `model.state_dict()`, optimizer/scheduler state, epoch, best metric, seed và cấu hình để có thể phục hồi sau sự cố.

### 5.6. Lưu checkpoint tốt nhất trên đĩa

Một phiên bản lưu đơn giản ở thời điểm **validation loss cải thiện**:

~~~python
from pathlib import Path

checkpoint_path = Path("checkpoints/best_validation.pt")
checkpoint_path.parent.mkdir(parents=True, exist_ok=True)

torch.save(
    {
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "scheduler_state_dict": scheduler.state_dict(),
        "best_val_loss": best_val_loss,
        "best_epoch": best_epoch,
        "input_features": 12,
        "seed": SEED,
    },
    checkpoint_path,
)
~~~

Đây là **mẫu lệnh lưu**, hãy đặt nó **bên trong nhánh `if improved:` của vòng lặp** để file thực sự tương ứng với best epoch. Nếu chạy mẫu lệnh riêng *sau* khối 5.5, model đang chứa best weights do đã gọi `load_state_dict(best_state)`, nhưng optimizer/scheduler state có thể vẫn là của epoch dừng, không cùng thời điểm với trọng số best. Do đó, **không dùng một file lắp ghép từ các thời điểm khác nhau để resume huấn luyện**.

Để phục hồi chính xác từ best epoch, hãy lưu cả optimizer/scheduler state ngay **tại epoch best**, cùng mọi trạng thái liên quan như GradScaler, RNG và global step. Nếu chỉ cần suy luận, lưu best model weights cùng tiền xử lý và metadata là đủ. Khi ghi file đang dùng, nên lưu tạm rồi thay thế theo cách an toàn của filesystem; không coi thao tác `torch.save` ghi đè trực tiếp là bảo đảm nguyên tử.

## 6. Kiểm chứng rằng validation không thay đổi mô hình

### 6.1. Kiểm tra cả parameter lẫn buffer

Một assertion so sánh duy nhất các tham số học `model.parameters()` **chưa đủ**: BatchNorm có thể thay đổi running statistics ngay cả khi không dùng optimizer. Đối tượng cần so sánh là toàn bộ `model.state_dict()`.

~~~python
def snapshot_model_state(model):
    return {
        name: value.detach().clone()
        for name, value in model.state_dict().items()
    }


def assert_model_state_identical(before, model):
    after = model.state_dict()
    if before.keys() != after.keys():
        raise AssertionError("Danh sách state_dict keys bị thay đổi.")
    for name, original in before.items():
        current = after[name]
        if not torch.equal(original, current):
            raise AssertionError(
                f"State thay đổi sau validation: {name}"
            )


before_val = snapshot_model_state(model)
result = validate(model, val_loader, device)
assert_model_state_identical(before_val, model)
print("Model state giữ nguyên sau validation: PASS", result)
~~~

Với phép đánh giá tiêu chuẩn không có module tùy chỉnh thay đổi state trong eval mode, mọi tensor trong model state phải giữ nguyên. `torch.equal` kiểm tra đúng từng phần tử, gồm cả những buffer kiểu integer như `num_batches_tracked`. Nếu model chứa tensor NaN, so sánh chính xác có thể không đạt vì NaN không bằng NaN; đây cũng là dấu hiệu cần điều tra thay vì bỏ qua.

**Bản kiểm thử chặt hơn** có thể lưu snapshot của optimizer và scheduler state trước/sau validation và xác nhận chúng không bị thay đổi trong bản thân hàm `validate`. Ở ví dụ trên, hàm này không nhận optimizer/scheduler nên khả năng vô tình gọi update thấp. Nhưng có thể tồn tại hook/callback ngoài hàm hoặc module tùy chỉnh có tác dụng phụ; cần kiểm tra khi tích hợp vào hệ thống thực.

### 6.2. Thử tái lập dự đoán khi không có yếu tố ngẫu nhiên

Trong eval mode, Dropout thường tắt, nên cùng input, trọng số và môi trường tính toán có thể cho đầu ra nhất quán:

~~~python
model.eval()
probe, _ = next(iter(val_loader))
probe = probe.to(device)

with torch.inference_mode():
    first = model(probe)
    second = model(probe)

torch.testing.assert_close(
    first, second, rtol=1e-6, atol=1e-7
)
print("Dự đoán lặp lại trong eval mode: PASS")
~~~

Việc hai lần dự đoán khớp **không chứng minh** rằng cả pipeline hoàn toàn tái lập trên mọi GPU hoặc mọi phiên bản framework. Một số toán tử và hệ thống tăng tốc có tính không xác định; ngoài ra custom module vẫn có thể dùng nguồn ngẫu nhiên ngay trong eval mode. Nếu metric dao động, hãy kiểm tra tất cả nguồn ngẫu nhiên, pipeline dữ liệu và trạng thái mô hình.

### 6.3. Vì sao “không gradient” vẫn có thể làm thay đổi BatchNorm?

Ví dụ dưới đây **dùng bản sao** của model để tránh làm hỏng mô hình tốt nhất:

~~~python
bn_probe_model = deepcopy(model)
bn_layer = bn_probe_model.layers[1]  # nn.BatchNorm1d
running_mean_before = bn_layer.running_mean.detach().clone()

bn_probe_model.train()
with torch.inference_mode():
    bn_probe_model(probe)

running_mean_after = bn_layer.running_mean.detach().clone()
print("Running mean đổi trong train mode dù không có autograd:",
      not torch.equal(running_mean_before, running_mean_after))
~~~

Trong train mode, BatchNorm thường vẫn cập nhật running statistics khi forward, bất kể `inference_mode` hay `no_grad`. Đây là lý do thiết yếu để không bỏ qua `eval()`. Trường hợp model có BatchNorm được cấu hình đặc biệt hoặc custom layer có hành vi khác thì cần xem logic của lớp đó.

### 6.4. Khi nào các chỉ số state được phép thay đổi?

Validation thông thường yêu cầu mô hình bất biến, nhưng tồn tại những quy trình khác có chủ đích:

- **BatchNorm recalibration:** sau huấn luyện, một số phương pháp chạy dữ liệu qua model để tính lại running stats. Đây là **bước hiệu chỉnh trạng thái riêng**, không phải validation read-only.
- **Test-time adaptation:** thay đổi tham số hoặc thống kê trên dữ liệu test theo một thuật toán đã xác định. Đây là **bài toán thích nghi**, không nên âm thầm gọi là validation thông thường.
- **Monte Carlo Dropout:** bật Dropout có chủ đích khi suy luận nhiều lần để ước lượng độ bất định. Kết quả có tính ngẫu nhiên và cần báo cáo giao thức riêng; tránh bật toàn bộ train mode nếu không muốn BatchNorm thay đổi.
- **Exponential Moving Average (EMA):** đánh giá trên bộ trọng số EMA có thể hữu ích, nhưng cần quản lý việc swap/restore trọng số và lưu đúng EMA checkpoint.

Không trộn các quy trình này với validation chuẩn rồi so sánh metric như thể điều kiện đánh giá giống hệt nhau.

## 7. Giữ dữ liệu validation đúng và nhất quán

### 7.1. Validation transform phải phản ánh điều kiện suy luận

Một bộ dữ liệu ảnh thường dùng random crop, color jitter, flip và những phép augmentation ngẫu nhiên trong train. Trong validation, trừ khi đang làm một thí nghiệm test-time augmentation có chủ đích, nên dùng pipeline **ổn định**, ví dụ resize/center crop, chuẩn hóa bằng thống kê đã xác định và không thay đổi ảnh ngẫu nhiên giữa các epoch.

~~~python
# Mô tả thiết kế (ví dụ torchvision, tùy phiên bản API):
# train_transform = Compose([
#     RandomResizedCrop(...), RandomHorizontalFlip(),
#     ToTensor(), Normalize(train_mean, train_std)
# ])
# val_transform = Compose([
#     Resize(...), CenterCrop(...),
#     ToTensor(), Normalize(train_mean, train_std)
# ])
~~~

Hai pipeline có thể khác nhau ở augmentation, nhưng **cùng quy ước số kênh, thứ tự kênh, miền giá trị và chuẩn hóa** mà mô hình yêu cầu. Không dùng toàn bộ validation để ước lượng `train_mean`/`train_std`.

Với âm thanh, cần cố định sample rate, cách chia đoạn, window/hop của phổ và xử lý silence; với văn bản, cố định tokenizer, vocabulary và quy ước padding/truncation; với chuỗi thời gian, cố định cửa sổ và không dùng điểm tương lai; với đồ thị, giữ đúng quy tắc node/edge/graph split và chiều đặc trưng. Như vậy, so sánh các lần validation mới có cùng ý nghĩa.

### 7.2. Shuffle, DropLast và độ bao phủ mẫu

Validation DataLoader thường dùng:

~~~python
val_loader = DataLoader(
    val_data,
    batch_size=128,
    shuffle=False,
    drop_last=False,
)
~~~

`shuffle=False` giúp dễ đối chiếu dự đoán với ID mẫu và khôi phục thứ tự khi cần ghi kết quả. Về mặt toán học, nếu các mẫu độc lập và metric được cộng gộp đúng, đổi thứ tự mẫu không làm thay đổi metric lý tưởng; tuy nhiên, thứ tự cố định giúp debug và giảm biến thiên từ các thành phần có phụ thuộc thứ tự.

`drop_last=False` bảo đảm **không bỏ batch cuối**; nếu đặt `drop_last=True`, một số mẫu validation sẽ không được đánh giá và mẫu số bị thay đổi. Trường hợp custom batch sampler cố ý chia dữ liệu theo nhóm cần ghi rõ những mẫu nào được tính và không bị đếm trùng.

### 7.3. DataLoader với kích thước mẫu biến thiên

Văn bản, âm thanh và đồ thị thường có dữ liệu kích thước biến thiên. `collate_fn` có thể tạo padding và mask; trong validation cần:

1. Tính model output với padding/mask đúng như kiến trúc.
2. Chỉ tính loss ở nhãn/vị trí hợp lệ theo bài toán.
3. Cộng tổng loss hoặc numerator và denominator phù hợp của metric.
4. Loại bỏ ảnh hưởng padding khi tính số token/frame/pixel thực.
5. Gắn kết quả với ID nếu cần đối chiếu lỗi theo mẫu nguồn.

Ví dụ, nếu hai câu có độ dài 4 và 12 token hợp lệ, **token-level mean cross-entropy** không nên mặc định lấy trung bình mean loss của hai câu theo trọng số bằng nhau, trừ khi mục tiêu của thí nghiệm được định nghĩa rõ là *sequence-level mean*. Không có một cách cộng gộp đúng cho mọi bài toán; cần chọn đơn vị đánh giá dựa trên mục tiêu.

## 8. Validation khi có GPU, mixed precision và huấn luyện phân tán

### 8.1. Device và memory

Trong PyTorch, input và model phải trên device tương thích. Một validation loop an toàn thường chuyển từng batch:

~~~python
model.eval()
with torch.inference_mode():
    for batch_x, batch_y in val_loader:
        batch_x = batch_x.to(device, non_blocking=True)
        batch_y = batch_y.to(device, non_blocking=True)
        outputs = model(batch_x)
        # Chỉ cộng thống kê cần thiết.
~~~

`non_blocking=True` có thể giúp truyền dữ liệu không đồng bộ khi các điều kiện bộ nhớ/thiết bị phù hợp (ví dụ pinned host memory), nhưng không tự bảo đảm tăng tốc. Với nhiều dự đoán cần lưu, tránh giữ danh sách tensor trên GPU đến hết validation; có thể chuyển sang CPU sau khi detach (hoặc ngay trong inference mode) và ghép sau khi hoàn tất.

Đừng tính loss theo cách khiến toàn bộ đồ thị được giữ lại qua các batch. `inference_mode` hạn chế việc này; với `no_grad`, cách xử lý cũng tương tự. Tránh lưu trực tiếp những tensor lớn không cần thiết trong `history`.

### 8.2. Mixed precision

Validation có thể sử dụng autocast để giảm chi phí trong môi trường hỗ trợ:

~~~python
# Minh họa cho thiết bị CUDA có hỗ trợ autocast.
model.eval()
with torch.inference_mode():
    with torch.autocast(device_type="cuda", dtype=torch.float16):
        logits = model(batch_x.to("cuda"))
~~~

Autocast chọn độ chính xác của các phép toán theo quy tắc của framework. **Không cần GradScaler trong validation**, vì không gọi backward hoặc optimizer step. Với metric nhạy với sai số số học, có thể chuyển logits sang `float32` trước khi tính loss/metric:

~~~python
with torch.inference_mode():
    with torch.autocast(device_type="cuda", dtype=torch.float16):
        logits = model(batch_x.to("cuda"))
    loss = F.binary_cross_entropy_with_logits(
        logits.float(), batch_y.float().to("cuda"),
        reduction="sum",
    )
~~~

Đoạn mã sử dụng `"cuda"` để minh họa, chỉ chạy khi có GPU CUDA phù hợp. Có thể dùng BF16 thay FP16 nếu phần cứng hỗ trợ và cần dải giá trị số rộng hơn. Để so sánh công bằng hai thực nghiệm, phải ghi rõ precision train/validation và đảm bảo phương pháp đo metric nhất quán. Khác biệt số học nhỏ có thể làm đảo thứ hạng những mô hình có điểm số sát nhau.

### 8.3. Distributed validation: tính tổng rồi mới chia

Khi dùng Distributed Data Parallel (DDP), mỗi rank thường đánh giá một phần dữ liệu. Muốn tính loss/accuracy toàn tập theo số mẫu, mỗi rank tích lũy:

\[
\boldsymbol{s}_r=
\begin{bmatrix}
\text{loss sum}_r\\
\text{correct}_r\\
\text{count}_r
\end{bmatrix}.
\]

Sau đó dùng phép **all-reduce SUM** giữa các rank:

\[
\boldsymbol{s}
=\sum_{r=1}^{R}\boldsymbol{s}_r,
\qquad
\mathcal{L}=\frac{s_1}{s_3},\quad
\mathrm{accuracy}=\frac{s_2}{s_3}.
\]

Ví dụ mẫu khi process group đã được khởi tạo:

~~~python
import torch.distributed as dist

stats = torch.tensor(
    [local_loss_sum, local_correct, local_count],
    dtype=torch.float64,
    device=device,
)
dist.all_reduce(stats, op=dist.ReduceOp.SUM)
global_loss = (stats[0] / stats[2]).item()
global_accuracy = (stats[1] / stats[2]).item()
~~~

**Không lấy trung bình loss mean của các rank nếu số mẫu khác nhau.** Cần đặc biệt chú ý `DistributedSampler` có thể *padding/nhân đôi* vài mẫu để chia đều giữa các rank khi kích thước validation không chia hết. Nếu đếm cả các mẫu nhân đôi, metric không còn đúng trên tập gốc; hãy dùng sampler phân phối không trùng mẫu, hoặc biết ID/mask để loại bản sao và kiểm soát mẫu số. Với AUC/F1 macro, cần tổng hợp đúng thống kê toàn tập hoặc tập score/nhãn, chứ không tự động mean metric từng rank.

Ở DDP, đồng bộ BatchNorm, các buffer được broadcast hoặc các module có hành vi đồng bộ có thể ảnh hưởng tới trạng thái/running statistics. Mục tiêu thông thường vẫn là **không cập nhật trainable parameters và không cập nhật state có tác động đến dự đoán trong validation**; cần kiểm chứng theo cơ chế phân tán cụ thể.

### 8.4. Validation trên checkpoint EMA hoặc trọng số khác

Một số quy trình lưu hai bộ trọng số: trọng số train thông thường và Exponential Moving Average (EMA). Nếu đánh giá EMA:

1. Chọn hoặc tạo một model/bản sao chứa EMA weights.
2. Gọi `eval()` trên bản đang được đo.
3. Chạy validation no-grad và tích lũy metric.
4. Nếu tạm thay trọng số trên model train, **khôi phục đúng** cả tham số và buffer sau khi đo.
5. Ghi rõ metric thuộc phiên bản EMA hay phiên bản trọng số thông thường.

Không được so sánh val EMA với val non-EMA mà không gắn nhãn; cũng không nên ghi checkpoint được gọi là “best model” nhưng thực tế chứa bộ trọng số khác với bộ vừa tạo metric.

## 9. Khái niệm tương ứng trong Keras/TensorFlow

Trong Keras, `model.fit(..., validation_data=...)` và `model.evaluate(...)` cung cấp vòng đánh giá tích hợp. Khi dùng API tiêu chuẩn, validation/test không phải là bước huấn luyện gradient. Nếu viết custom loop, cần chủ động dùng **chế độ suy luận** và không gọi cập nhật optimizer.

~~~python
import tensorflow as tf

# model: một tf.keras.Model đã được định nghĩa trước.
# val_dataset: các batch (inputs, labels) nhị phân.
val_loss_sum = 0.0
val_correct = 0
val_count = 0

for inputs, labels in val_dataset:
    logits = tf.squeeze(model(inputs, training=False), axis=-1)
    labels_f = tf.cast(labels, tf.float32)
    per_item_loss = tf.nn.sigmoid_cross_entropy_with_logits(
        labels=labels_f, logits=logits
    )
    val_loss_sum += float(tf.reduce_sum(per_item_loss).numpy())
    val_correct += int(tf.reduce_sum(
        tf.cast(
            tf.equal(logits >= 0, tf.cast(labels, tf.bool)),
            tf.int32,
        )
    ).numpy())
    val_count += int(tf.size(labels).numpy())

if val_count == 0:
    raise ValueError("Validation dataset rỗng.")

print("Validation loss:", val_loss_sum / val_count)
print("Validation accuracy:", val_correct / val_count)
~~~

Đoạn Keras này giả định model xuất **một logit/mẫu**, được squeeze từ shape `[B,1]`, và không có sample weights/mask. Không mở `tf.GradientTape` để tính gradient cho optimizer và **không gọi `optimizer.apply_gradients`** trong vòng validation. Trong Keras, `training=False` giúp những lớp như Dropout và BatchNormalization chạy theo chế độ đánh giá; cần kiểm tra custom layers có tôn trọng tham số này không.

Nếu dùng metric stateful của `tf.keras.metrics`, hãy gọi `reset_state()` ở đầu mỗi lượt đánh giá, cập nhật bằng `update_state(...)` trên từng batch, sau đó lấy `result()`. Đừng để bộ đếm metric từ train hoặc epoch validation trước tích lũy sang epoch hiện tại. Với sample weights và mask, cần truyền chúng theo đúng định nghĩa metric.

TensorFlow có một số cơ chế tối ưu và quản lý biến khác PyTorch; không nên sao chép nguyên si lệnh `model.eval()` hoặc `torch.inference_mode()` sang Keras. Nguyên tắc chung vẫn là **đúng chế độ forward, không cập nhật mô hình, cộng gộp metric đúng và giữ validation độc lập với dữ liệu train**.

## 10. Những lỗi thường gặp và cách phát hiện

| Lỗi | Biểu hiện có thể xảy ra | Cách sửa hoặc kiểm tra |
| --- | --- | --- |
| Chỉ dùng `torch.no_grad()`, không gọi `model.eval()` | Dropout vẫn ngẫu nhiên; BatchNorm cập nhật running stats | Gọi `model.eval()` trước forward và so sánh cả buffer. |
| Chỉ gọi `model.eval()`, không tắt autograd | Vẫn tạo đồ thị gradient nếu input/params yêu cầu gradient; tốn bộ nhớ | Dùng `torch.inference_mode()` hoặc `torch.no_grad()`. |
| Gọi `optimizer.step()` trong validation | Trọng số có thể thay đổi ngay cả khi không vừa gọi backward | Tách hẳn optimizer khỏi hàm validation; kiểm thử state bất biến. |
| Quên trở về `model.train()` cho epoch sau | Dropout không hoạt động và BatchNorm không cập nhật trong train | Gọi `model.train()` ở đầu mỗi train epoch. |
| Gọi `loss.backward()` khi tính validation | Tích lũy gradient trên nhãn validation hoặc lỗi do inference mode | Không dùng backward trong validation tiêu chuẩn. |
| Lấy trung bình các batch mean không trọng số | Batch cuối nhỏ bị tính quá nặng | Cộng loss sum rồi chia theo số mẫu/token hợp lệ. |
| Lấy trung bình F1/AUC từ các batch | Metric toàn tập bị sai do phi tuyến/xếp hạng | Cộng confusion counts hoặc lưu score/nhãn để tính sau. |
| Bỏ batch cuối với `drop_last=True` | Mất một phần validation và giảm tính đại diện | Dùng `drop_last=False` khi đánh giá toàn tập. |
| Validation transform vẫn dùng augmentation ngẫu nhiên không chủ đích | Metric dao động giữa các lần đánh giá | Định nghĩa pipeline validation ổn định, tách pipeline train. |
| Fit scaler, tokenizer hoặc feature selector trên toàn bộ dữ liệu | Validation bị rò rỉ dữ liệu | Fit trong phạm vi train; chỉ transform trên validation/test. |
| Nhiều bản ghi của một thực thể nằm ở cả train/validation | Metric cao giả tạo do trùng thông tin | Chia theo group/nguồn hoặc thời gian thích hợp. |
| Tính loss token nhưng không loại padding | Loss phụ thuộc chiều dài padding | Dùng mask/`ignore_index` và đếm đúng token hợp lệ. |
| Dùng bộ nhớ metric từ epoch trước | Metric tăng hoặc giảm không đúng | Reset bộ đếm/statistics ở đầu từng lượt validation. |
| Trong DDP tính trung bình metric từng rank | Sai khi số mẫu mỗi rank khác nhau | All-reduce tổng loss/correct/count, sau đó chia. |
| Sampler DDP padding bằng mẫu lặp | Mẫu bị đếm hai lần | Dùng phân phối không trùng mẫu hoặc khử bản sao theo ID. |
| Chọn cấu hình bằng test metric | Lộ test vào quá trình tối ưu gián tiếp | Chọn bằng validation; giữ test độc lập tới cuối. |
| Lưu best weights nhưng optimizer state ở epoch cuối | Resume từ checkpoint không nhất quán | Lưu mọi state cùng thời điểm nếu cần resume. |
| Custom layer tự thay state ngay trong eval mode | Model có thể đổi sau forward dù tắt autograd | Kiểm tra implementation và so `state_dict` trước/sau. |

### 10.1. Checklist debug theo thứ tự

Khi validation loss bất thường, nên kiểm tra theo trình tự:

1. **Input và target:** shape, dtype, giá trị hợp lệ, thứ tự nhãn, ID mẫu, nhãn có bị lệch so với batch không.
2. **Forward mode:** `model.training` của model và các module con; Dropout, BatchNorm và custom layers.
3. **Gradient/update:** khối `inference_mode`/`no_grad`, không backward, không optimizer step, không cập nhật buffer trái ý.
4. **Loss:** logits hay probabilities, `reduction`, class weights, ignore index, mask và mẫu số.
5. **Metric:** cộng đúng toàn tập, threshold, thứ tự score và nhãn, trường hợp không đủ hai lớp khi tính AUC.
6. **Dữ liệu:** preprocessing fit trên train, augmentation validation ổn định, không có duplicate/group leak.
7. **Điều phối:** scheduler, early stopping, checkpoint best và thời điểm test được gọi.
8. **Môi trường:** precision, số worker, sampler phân tán, version framework và thay đổi ngẫu nhiên.

Để kiểm tra mức độ ổn định, có thể chạy validation **hai lần liên tiếp** trên cùng checkpoint và dataset, sau đó so metric và snapshot model state. Chênh lệch không mong muốn cần được giải thích bằng randomness, lớp đặc thù, thay đổi dữ liệu hoặc thứ tự/numerics trước khi dùng metric để chọn mô hình.

## 11. Bài tập thực hành và tự đối chiếu

Hãy giải từng bài trước khi mở đáp án. Các tình huống độc lập, không cộng số liệu giữa các bài.

### Bài 1 — Phân biệt chế độ module và autograd

Một mô hình PyTorch có Dropout và BatchNorm đang ở train mode. Người viết dùng:

~~~python
with torch.no_grad():
    output = model(validation_batch)
~~~

Hỏi: (a) có tạo đồ thị gradient phục vụ backward không? (b) Dropout và BatchNorm đang chạy theo chế độ nào? (c) running statistics có thể bị thay đổi không? (d) sửa đoạn mã như thế nào cho validation tiêu chuẩn?

### Bài 2 — Trung bình loss toàn tập

Validation có ba batch kích thước \(64\), \(64\), \(10\). Mean loss lần lượt \(0.20\), \(0.40\), \(0.90\), mỗi mẫu có trọng số bằng nhau. Tính loss toàn tập đúng và loss thu được nếu lấy trung bình ba batch mean. Vì sao hai cách khác nhau?

### Bài 3 — Metric từ confusion matrix

Một mô hình phân loại nhị phân cho \(TP=18\), \(FP=6\), \(FN=12\), \(TN=64\) trên validation. Tính accuracy, precision, recall và F1 lớp dương. Một đồng nghiệp đề nghị lấy trung bình F1 từng batch; cách đó có cho kết quả F1 toàn tập chắc chắn không?

### Bài 4 — Loss có mask theo token

Ba batch dự đoán chuỗi có số token hợp lệ lần lượt \(3\), \(5\), \(2\); tổng cross-entropy của mỗi batch lần lượt là \(6\), \(7\), \(4\). Các vị trí padding được ignore, không có class weights. Tính token-level mean cross-entropy. Nếu lấy trung bình mean token loss từng batch, kết quả là bao nhiêu?

### Bài 5 — Kiểm tra không cập nhật state

Sau validation, bạn thấy tất cả tensor từ `model.parameters()` giống hệt trước đó, nhưng dự đoán trên một batch cố định đã thay đổi. Nêu ít nhất ba nguyên nhân đáng kiểm tra. Giải thích tại sao so sánh parameters chưa đủ và đề xuất assertion có thể bắt lỗi BatchNorm.

### Bài 6 — Dữ liệu chuỗi thời gian và cửa sổ trượt

Một mạng dự báo nhu cầu ngày mai dùng đặc trưng lấy từ 14 ngày quá khứ. Người xây dựng dữ liệu chia ngẫu nhiên toàn bộ cửa sổ trượt chồng lấp vào train và validation; scaler lại fit từ cả hai tập. Chỉ ra ít nhất hai loại rò rỉ hoặc sai lệch đánh giá. Đề xuất cách chia và fit scaler đúng.

### Bài 7 — DDP và các mẫu không đều

Hai rank lần lượt xử lý \(10\) và \(50\) mẫu validation. Rank 0 có loss sum \(10\), số dự đoán đúng \(7\); rank 1 có loss sum \(45\), số dự đoán đúng \(42\). Tính loss trung bình và accuracy toàn tập. So sánh với cách lấy trung bình metric từng rank không trọng số.

### Bài 8 — Lỗi checkpoint theo best epoch

Huấn luyện 30 epoch; validation loss tốt nhất ở epoch 18 nhưng sau đó tiếp tục đến epoch 30. Ở epoch 30, người viết nạp lại **model weights** của epoch 18 rồi lưu cùng **optimizer state** và **scheduler state** đang ở epoch 30, đặt tên file là `best_resume.pt`. Có thể dùng file này để tiếp tục huấn luyện một cách nhất quán từ epoch 18 không? Làm thế nào để lưu đúng?

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** (a) Với phép tính thông thường trong `torch.no_grad()`, không tạo đồ thị reverse-mode autograd. (b) Dropout và BatchNorm vẫn ở **train mode** vì chưa gọi `eval()`. (c) Running stats của BatchNorm có thể thay đổi. (d) Gọi `model.eval()` rồi forward trong `torch.inference_mode()` hoặc `torch.no_grad()`, không backward/optimizer step. Khôi phục train mode ở đúng thời điểm nếu cần huấn luyện tiếp.

**Bài 2.** Tổng loss = \(64(0.20)+64(0.40)+10(0.90)=47.4\); số mẫu \(138\); mean đúng \(47.4/138\approx\boxed{0.3435}\). Mean của ba batch mean là \((0.20+0.40+0.90)/3=\boxed{0.50}\). Cách sai cho batch 10 mẫu trọng số ngang hai batch 64 mẫu.

**Bài 3.** Tổng số mẫu \(18+6+12+64=100\). Accuracy \(=(TP+TN)/100=\boxed{0.82}\). Precision \(=18/(18+6)=\boxed{0.75}\). Recall \(=18/(18+12)=\boxed{0.60}\). F1 \(=2(18)/(2(18)+6+12)=36/54\approx\boxed{0.6667}\). Trung bình F1 của các batch không bảo đảm bằng F1 toàn tập; cần cộng TP/FP/FN trước.

**Bài 4.** Tổng cross-entropy \(=6+7+4=17\); tổng token hợp lệ \(=3+5+2=10\). Token-level mean \(=\boxed{1.70}\). Mean từng batch là \(6/3=2\), \(7/5=1.4\), \(4/2=2\); lấy trung bình ba giá trị cho \((2+1.4+2)/3=\boxed{1.80}\), không đúng token-level mean toàn tập.

**Bài 5.** Có thể BatchNorm running_mean/running_var bị thay đổi do vẫn ở train mode; Dropout còn ngẫu nhiên; pipeline preprocessing hoặc augmentation khác; custom layer thay state trong forward; model nhận đầu vào hoặc mask khác; phép toán GPU không xác định. So sánh `model.state_dict()` trước/sau để kiểm tra **parameters và persistent buffers** bằng `torch.equal`, đặc biệt những key chứa `running_mean`, `running_var` và `num_batches_tracked`.

**Bài 6.** Cửa sổ chồng lấp có nhiều thông tin gần như trùng nhau giữa train và validation; chia ngẫu nhiên còn có thể đưa dữ liệu tương lai vào train khi mục tiêu triển khai dự báo theo thời gian. Scaler fit trên cả hai tập cũng đã dùng thống kê validation. Cần chia dữ liệu theo mốc thời gian/chuỗi nguồn **trước khi tạo cửa sổ**, xác định cẩn thận khoảng cách giữa tập nếu cửa sổ lấn nhau, fit scaler trên train rồi chỉ transform validation.

**Bài 7.** Loss toàn tập \(=(10+45)/(10+50)=55/60\approx\boxed{0.9167}\). Accuracy \(=(7+42)/60=49/60\approx\boxed{0.8167}\). Mean loss từng rank không trọng số \(=(10/10+45/50)/2=(1+0.9)/2=\boxed{0.95}\); mean accuracy từng rank \(=(7/10+42/50)/2=(0.70+0.84)/2=\boxed{0.77}\). Kết quả khác vì hai rank không có cùng số mẫu.

**Bài 8.** Không. Trọng số ở epoch 18 nhưng trạng thái momentum/moment, learning rate, lịch scheduler và bộ đếm ở epoch 30 không phản ánh cùng một điểm thời gian. Muốn resume từ best epoch 18, cần lưu **model, optimizer, scheduler và các trạng thái cần thiết khác ngay tại epoch 18**. Nếu chỉ muốn suy luận, có thể lưu model weights tốt nhất riêng mà không gắn nhãn là checkpoint resume đầy đủ.

</details>

## 12. Checklist trước khi tin vào một kết quả validation

- [ ] Có tập validation tách biệt theo đúng đơn vị độc lập: mẫu, group, thời gian, người nói, chuỗi nguồn hoặc graph.
- [ ] Preprocessing không fit trên validation/test; augmentation validation nhất quán và có thể tái lập theo giao thức.
- [ ] `model.eval()` được gọi trước validation, `model.train()` được gọi lại khi train tiếp.
- [ ] Forward/loss/metric chạy trong `torch.inference_mode()` hoặc `torch.no_grad()`.
- [ ] Validation không chứa `loss.backward()`, `optimizer.step()` hay update model có chủ đích ngoài quy trình đã khai báo.
- [ ] Dropout, BatchNorm và custom layers có hành vi đúng khi đánh giá.
- [ ] Loss/metric được cộng gộp theo **mẫu, token, pixel, frame hoặc graph** đúng định nghĩa; không quên mask/batch cuối.
- [ ] Với DDP, tổng hợp toàn tập và tránh đếm trùng các mẫu được sampler padding.
- [ ] Chỉ dùng validation để chọn epoch, learning rate, threshold hoặc checkpoint; test giữ độc lập cho lần đánh giá cuối.
- [ ] Checkpoint best chứa đúng phiên bản mô hình vừa đạt metric best; nếu cần resume, optimizer/scheduler state cùng thời điểm.
- [ ] Thực hiện thử nghiệm snapshot `model.state_dict()` trước/sau validation và xác nhận không bị thay đổi ngoài ý muốn.
- [ ] Ghi seed, cấu hình chia dữ liệu, phiên bản preprocessing, precision, metric và thời điểm đánh giá.

**Kết luận:** Một validation loop đúng phải bảo đảm **forward ở chế độ đánh giá**, **không xây đồ thị gradient không cần thiết**, **không cập nhật tham số hoặc buffer ngoài ý muốn**, đồng thời **tính loss và metric ở đúng cấp toàn bộ tập đánh giá**. Phân biệt rõ việc đo mô hình và việc sử dụng metric sau đó để điều phối huấn luyện sẽ giúp kết quả so sánh kiến trúc, phương pháp tối ưu và checkpoint có ý nghĩa, có thể kiểm chứng và có thể tái lập.
