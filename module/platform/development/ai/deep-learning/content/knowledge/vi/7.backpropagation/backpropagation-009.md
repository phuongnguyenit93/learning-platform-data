# Gradient accumulation và quan hệ với kích thước batch hiệu dụng

Trong module **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron trên **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua thực nghiệm. Một trở ngại thực tế là không phải mô hình và dữ liệu nào cũng vừa bộ nhớ GPU ở **batch size** mong muốn. **Gradient accumulation** (tích lũy gradient) cho phép xử lý nhiều **micro-batch** liên tiếp, cộng gradient từ các micro-batch đó và **chỉ cập nhật tham số một lần** sau khi đã xử lý đủ nhóm.

Kỹ thuật này giúp mô phỏng gradient của một batch lớn hơn mà không phải giữ tất cả activation của batch đó trong bộ nhớ cùng lúc. Nhưng “batch hiệu dụng bằng nhau” **không bảo đảm kết quả huấn luyện y hệt**: cách tính loss, các mẫu cuối epoch, normalization theo batch, phép ngẫu nhiên, số lần cập nhật optimizer và học phân tán đều có thể tạo ra khác biệt.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **micro-batch size**, **accumulation steps**, **batch size hiệu dụng** và **optimizer step**.
2. Suy ra và thực hiện đúng phép chuẩn hóa loss/gradient theo số mẫu hoặc số token hợp lệ.
3. Viết vòng huấn luyện PyTorch dùng gradient accumulation, kể cả khi micro-batch cuối không đầy.
4. Biết **khi nào gradient accumulation tương đương** một batch lớn, và khi nào các cơ chế như BatchNorm, dropout, AMP, clipping hoặc distributed training làm chúng khác nhau.
5. Điều chỉnh lịch learning rate, warmup, weight decay, logging và gradient clipping theo **số lần cập nhật thực tế**.
6. Thiết kế thí nghiệm công bằng để so sánh chất lượng, bộ nhớ và tốc độ giữa các cấu hình batch.

## 1. Từ batch trong forward đến gradient của một lần cập nhật

Một vòng huấn luyện cơ bản có ba pha:

1. **Forward pass:** đưa batch vào mô hình và tính loss.
2. **Backward pass:** dùng autograd tính đạo hàm của loss theo các tham số. PyTorch **cộng dồn** đạo hàm vào thuộc tính `parameter.grad` của từng tham số, nếu gradient đã tồn tại.
3. **Optimizer step:** dùng gradient hiện tại để cập nhật trọng số; sau đó bắt đầu chu kỳ gradient mới.

Vòng thông thường:

```python
optimizer.zero_grad(set_to_none=True)
logits = model(inputs)
loss = criterion(logits, targets)
loss.backward()
optimizer.step()
```

Nếu gọi `loss.backward()` nhiều lần **mà chưa zero gradient**, các gradient được **cộng vào nhau**. Gradient accumulation tận dụng chính hành vi này, với một quy tắc chuẩn hóa để tổng gradient phản ánh đúng mục tiêu tối ưu.

```mermaid
flowchart TB
    Z["optimizer.zero_grad()"] --> M1["Micro-batch 1: forward → loss → backward"]
    M1 --> M2["Micro-batch 2: forward → loss → backward"]
    M2 --> MK["... Micro-batch K: forward → loss → backward"]
    MK --> U["Optimizer step: cập nhật tham số một lần"]
    U --> R["Bắt đầu nhóm accumulation tiếp theo"]
    R --> Z
```

**Điểm quan trọng:** Trong một nhóm accumulation, các micro-batch được xử lý bằng **cùng một bộ tham số hiện hành**; optimizer chưa được gọi giữa các micro-batch. Kỹ thuật này khác với gọi optimizer sau từng micro-batch, vì việc cập nhật tham số giữa chừng sẽ làm gradient của các micro-batch sau được tính trên trọng số mới.

## 2. Batch size hiệu dụng được tính thế nào?

Đặt:

| Ký hiệu | Ý nghĩa |
|---|---|
| \(b\) | Số mẫu trong một **micro-batch trên mỗi thiết bị/tiến trình** |
| \(K\) | Số micro-batch được tích lũy trước mỗi optimizer step (**gradient accumulation steps**) |
| \(W\) | Số tiến trình/thiết bị huấn luyện **data parallel** cùng góp gradient (world size) |
| \(B_{\mathrm{eff}}\) | Số mẫu đóng góp cho **một lần cập nhật tham số** |

Khi **mọi micro-batch có đúng \(b\) mẫu trên mỗi trong \(W\) tiến trình**, và mọi tiến trình phối hợp đồng bộ:

\[
\boxed{B_{\mathrm{eff}}=b\times K\times W.}
\]

Đây là số mẫu **được sử dụng cho một optimizer step**. Nó không phải lượng dữ liệu được nạp đồng thời vào một GPU.

**Ví dụ:** Mỗi GPU nhận 8 ảnh/lần forward; accumulation 4 lần; huấn luyện data parallel trên 2 GPU:

\[
B_{\mathrm{eff}}=8\times4\times2=64\text{ ảnh/cập nhật}.
\]

Mỗi GPU chỉ cần xử lý 8 ảnh một lượt forward/backward; sau 4 lượt, gradient từ 2 GPU góp vào **một** bước cập nhật đồng bộ.

### 2.1. Khi các micro-batch không cùng kích thước

Nếu micro-batch cuối có ít mẫu hơn, công thức tích \(bK W\) chỉ là **mức mục tiêu** của nhóm đầy, không còn là số lượng chính xác. Với nhóm gồm \(K'\) micro-batch ở một tiến trình, số mẫu đóng góp thực là:

\[
N_{\mathrm{window}}=\sum_{j=1}^{K'}n_j,
\]

trong đó \(n_j\) là số mẫu của micro-batch thứ \(j\). Với nhiều tiến trình, tổng số mẫu toàn cục là \(\sum_{r=1}^{W}\sum_j n_{r,j}\), nếu mỗi mẫu được tính đúng một lần.

Ví dụ `batch_size=8`, `gradient_accumulation_steps=4`, còn **10 mẫu cuối epoch**: chúng có thể thành một micro-batch 8 mẫu và một micro-batch 2 mẫu, tạo **một nhóm 10 mẫu**, không phải 32 mẫu. Nếu `drop_last=True`, một số mẫu có thể bị loại; phải phân biệt đây là chính sách DataLoader với cơ chế accumulation.

### 2.2. Batch theo mẫu, theo token hay theo nút?

Trong một bài phân loại ảnh, mỗi mẫu có thể đóng góp một loss. Trong language modeling, các chuỗi có độ dài khác nhau có số **token hợp lệ** khác nhau. Với phân loại nút đồ thị, mỗi graph có thể chứa số nút được gắn nhãn khác nhau. Vì vậy, cần nêu rõ gradient đang lấy trung bình **theo mẫu, theo token, theo nút hay theo graph**.

Nếu mục tiêu huấn luyện lấy trung bình theo token hợp lệ, “batch hiệu dụng 32 chuỗi” **không đủ** để suy ra có bao nhiêu token tham gia gradient. Trong báo cáo thí nghiệm văn bản/âm thanh/chuỗi/đồ thị, nên ghi cả **số mẫu hoặc số graph** và **số phần tử loss hợp lệ mỗi lần cập nhật**, khi chúng khác nhau nhiều.

## 3. Toán học của việc cộng gradient

Giả sử một batch logic gồm \(N\) mẫu độc lập, loss của từng mẫu là \(\ell_i(\theta)\). Mục tiêu lấy trung bình theo mẫu:

\[
L(\theta)=\frac{1}{N}\sum_{i=1}^{N}\ell_i(\theta).
\]

Vì phép lấy đạo hàm có tính tuyến tính:

\[
\nabla_\theta L
=\frac{1}{N}\sum_{i=1}^{N}\nabla_\theta\ell_i.
\]

Chia \(N\) mẫu thành các micro-batch \(M_1,\ldots,M_K\), mỗi nhóm có \(n_j\) mẫu và \(\sum_j n_j=N\). Đặt loss trung bình trong micro-batch là:

\[
\bar L_j=\frac{1}{n_j}\sum_{i\in M_j}\ell_i.
\]

Khi đó:

\[
\boxed{
\nabla_\theta L
=\sum_{j=1}^{K}\frac{n_j}{N}\nabla_\theta\bar L_j.
}
\]

**Hệ quả:** Nếu mọi \(n_j=b\) bằng nhau thì \(N=Kb\), mỗi micro-batch cần gọi backward trên `loss / K`, **với điều kiện loss ban đầu thực sự là trung bình theo mẫu**. Nếu \(n_j\) không đều, dùng `loss_mean * (n_j / N)` hoặc `loss_sum / N`. Chỉ chia cho \(K\) ở micro-batch cuối có ít mẫu sẽ làm trọng số mẫu cuối sai.

### 3.1. Ví dụ số: cộng gradient từng bước

Giả sử mô hình một tham số \(w=2\), dự đoán \(\hat y=wx\) và loss mỗi mẫu là:

\[
\ell_i(w)=\frac{1}{2}(wx_i-y_i)^2.
\]

Với bốn mẫu \((x,y)=(1,0),(2,0),(3,0),(4,0)\):

\[
\frac{\partial\ell_i}{\partial w}=(wx_i-y_i)x_i=2x_i^2.
\]

| Mẫu | Gradient khi \(w=2\) |
|---|---:|
| \(x=1\) | 2 |
| \(x=2\) | 8 |
| \(x=3\) | 18 |
| \(x=4\) | 32 |

Gradient của batch bốn mẫu:

\[
g_{\mathrm{full}}=\frac{2+8+18+32}{4}=15.
\]

Nếu chia thành hai micro-batch (mỗi micro-batch 2 mẫu), gradient trung bình lần lượt là \(g_1=5\) và \(g_2=25\). Khi accumulation, ta cộng:

\[
g_{\mathrm{acc}}=\frac{g_1}{2}+\frac{g_2}{2}=2{,}5+12{,}5=15.
\]

Ngược lại, **quên chia loss cho 2** sẽ thu được \(5+25=30\), làm bước SGD lớn gấp đôi trong ví dụ này nếu learning rate giữ nguyên.

### 3.2. Không phải loss nào cũng có cùng mẫu số

| Loss / bài toán | Reduction thường gặp | Cách chuẩn hóa phù hợp |
|---|---|---|
| Cross-entropy phân loại mỗi ảnh | Trung bình theo số ảnh | Lấy tổng cross-entropy của từng ảnh, chia cho tổng số ảnh của nhóm accumulation |
| MSE hồi quy nhiều giá trị/mẫu | `reduction="mean"` thường trung bình **toàn bộ phần tử** | Xác định mục tiêu trung bình theo **phần tử** hay trung bình từng mẫu trước |
| Language modeling có padding | Trung bình trên các token **không bị ignore** | Cộng loss token hợp lệ rồi chia tổng token hợp lệ toàn nhóm |
| Phân loại nút của đồ thị | Trung bình trên số nút có nhãn | Cộng loss trên nút có nhãn rồi chia tổng nút có nhãn |
| Một loss mỗi graph | Trung bình theo số graph | Chia tổng loss graph cho tổng số graph |
| Loss đa nhiệm có trọng số | Tổng nhiều thành phần đã gán hệ số | Giữ nguyên hệ số và chuẩn hóa mỗi thành phần theo đúng đơn vị đã thiết kế |

**Không nhân đôi phần regularization:** nếu loss chứa một thành phần phụ thuộc trọng số mô hình như \(\lambda R(\theta)\) **chỉ được tính một lần trên batch lớn**, thì khi backward nhiều micro-batch phải chia thành phần này cho phù hợp hoặc cộng **một lần** cho cả nhóm. Nếu thêm nguyên \(\lambda R(\theta)\) vào **mỗi** micro-batch rồi backward, hệ số phạt hiệu dụng có thể tăng \(K\) lần. Weight decay của optimizer là một cơ chế khác; xem phần 8.

## 4. PyTorch: accumulation chuẩn cho micro-batch đều

Ví dụ dưới đây dành cho phân loại nhiều lớp với các micro-batch **cùng kích thước** và **số micro-batch trong mỗi nhóm bằng \(K\)**. `nn.CrossEntropyLoss` mặc định lấy trung bình theo số mẫu khi mỗi mẫu chỉ có một nhãn lớp.

```python
import torch
from torch import nn

model = nn.Sequential(nn.Linear(32, 64), nn.ReLU(), nn.Linear(64, 4))
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
criterion = nn.CrossEntropyLoss()
accum_steps = 4

model.train()
optimizer.zero_grad(set_to_none=True)

for micro_idx, (inputs, targets) in enumerate(train_loader):
    logits = model(inputs)           # (b, 4), targets: (b,) long
    loss = criterion(logits, targets)
    (loss / accum_steps).backward()

    if (micro_idx + 1) % accum_steps == 0:
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)
```

Đoạn mã thể hiện **quy tắc lõi** nhưng chỉ đúng hoàn toàn khi tất cả nhóm đủ `accum_steps` micro-batch cùng số mẫu. Nếu DataLoader kết thúc giữa một nhóm, gradient đang tích lũy sẽ **không được cập nhật**; phải xử lý phần dư. Nếu micro-batch cuối nhỏ, chia mọi mean loss cho \(K\) sẽ không bảo đảm mỗi mẫu có trọng số ngang nhau.

Một thay đổi quan trọng so với vòng thông thường: **không gọi `zero_grad` bên trong từng micro-batch**. Nếu làm vậy, gradient của các micro-batch trước bị xóa, dẫn đến tối ưu gần như chỉ theo micro-batch cuối.

## 5. Cách triển khai vững hơn: nhóm cuối không đều

Để mỗi mẫu có trọng số ngang nhau, có thể lấy **cross-entropy tổng** của từng micro-batch rồi chia cho **tổng số mẫu của cả nhóm**. Vì phải biết mẫu số trước khi backward, ví dụ sau gom tối đa \(K\) micro-batch của một nhóm từ DataLoader rồi mới xử lý. Việc giữ một vài batch trong danh sách chỉ phục vụ xác định mẫu số; không có nghĩa giữ các activation của các forward cùng lúc.

```python
from itertools import islice
import torch
from torch import nn
from torch.nn import functional as F

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = nn.Sequential(
    nn.Linear(32, 64),
    nn.ReLU(),
    nn.Linear(64, 4),
).to(device)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
accum_steps = 4

# train_loader trả về (inputs, targets)
# inputs: (b, 32) float32; targets: (b,) long, giá trị 0..3.
model.train()
iterator = iter(train_loader)
optimizer_steps = 0

while True:
    # Lấy tối đa 4 micro-batch, kể cả nhóm cuối không đủ 4.
    window = list(islice(iterator, accum_steps))
    if not window:
        break

    total_examples = sum(targets.shape[0] for _, targets in window)
    if total_examples == 0:
        continue

    optimizer.zero_grad(set_to_none=True)

    for inputs, targets in window:
        inputs = inputs.to(device)
        targets = targets.to(device, dtype=torch.long)
        logits = model(inputs)
        # Tổng loss các mẫu trong micro-batch, rồi chuẩn hóa
        # bằng tổng số mẫu của CẢ NHÓM.
        loss = F.cross_entropy(logits, targets, reduction="sum")
        (loss / total_examples).backward()

    # Nếu có gradient clipping, thực hiện Ở ĐÂY, trước step.
    optimizer.step()
    optimizer_steps += 1

print("Số lần cập nhật:", optimizer_steps)
```

Các đặc điểm cần nhận ra:

1. Mỗi nhóm có thể chứa ít hơn \(K\) micro-batch ở cuối epoch, nhưng vẫn nhận **một** optimizer step.
2. Số mẫu có thể khác nhau ở từng micro-batch; mỗi mẫu vẫn có trọng số \(1/N_{\mathrm{window}}\).
3. Các forward/backward được xử lý **tuần tự**, nên activation của một micro-batch không cần tồn tại cùng activation của micro-batch kế tiếp sau khi backward hoàn tất.
4. Trong ví dụ này, model không có BatchNorm/Dropout, nên dễ đối chiếu toán học với batch lớn; phần sau giải thích giới hạn.
5. Dùng `reduction="sum"` ở đây phù hợp khi **mỗi mẫu có một nhãn**; không dùng lại máy móc cho loss theo token/nút hoặc hồi quy nhiều phần tử.

Trong hệ thống huấn luyện lớn, có thể dùng cách **streaming** với số mẫu đã biết, hoặc thiết kế accumulator để không cần giữ danh sách micro-batch trong RAM. Tuy vậy, quy tắc toán học không đổi: **tổng loss có đơn vị đúng / tổng số đơn vị loss hợp lệ trong một optimizer step**.

### 5.1. Ví dụ riêng cho token có padding

Với mô hình ngôn ngữ dự đoán token, giả sử logits có shape `(B,T,V)`; nhãn `(B,T)`, giá trị `-100` đánh dấu token **không tham gia loss**. Mỗi micro-batch có thể có số token hợp lệ khác nhau dù số chuỗi bằng nhau. Cần tính tổng token hợp lệ **trên toàn nhóm accumulation**:

```python
# Mỗi phần tử window là (input_ids, labels).
# labels.shape == (B, T); -100 là ignore_index.
valid_total = sum(int((labels != -100).sum()) for _, labels in window)
if valid_total == 0:
    # Không có mục tiêu hợp lệ trong nhóm: bỏ bước cập nhật.
    pass
else:
    optimizer.zero_grad(set_to_none=True)
    for input_ids, labels in window:
        input_ids = input_ids.to(device)
        labels = labels.to(device)
        logits = language_model(input_ids)  # (B, T, V), logits chưa softmax
        vocab_size = logits.shape[-1]
        loss_sum = F.cross_entropy(
            logits.reshape(-1, vocab_size),
            labels.reshape(-1),
            ignore_index=-100,
            reduction="sum",
        )
        (loss_sum / valid_total).backward()
    optimizer.step()
```

Đoạn mã token giả định `language_model` và `window` đã được chuẩn bị đúng trên cùng thiết bị; nó minh họa **cách chuẩn hóa**, không phải vòng huấn luyện độc lập hoàn chỉnh. Nếu mục tiêu học muốn **mỗi chuỗi có trọng số bằng nhau** thay vì mỗi token, phải xây một loss khác có bước trung bình **trong từng chuỗi**, rồi trung bình theo số chuỗi. Với dữ liệu đồ thị, chọn chuẩn hóa theo nút có nhãn hoặc theo graph theo đúng mục tiêu tương tự.

## 6. Kiểm chứng bằng đối chiếu gradient với batch lớn

Một cách xác minh kỹ thuật accumulation là khởi tạo hai model với **trọng số giống nhau**:

- Model A xử lý cả batch và tính một lần backward.
- Model B xử lý cùng batch theo nhiều micro-batch và cộng backward trên `loss_sum / N`.

Nếu model không có phép toán phụ thuộc các mẫu khác trong batch, không dùng ngẫu nhiên và giữ cùng dtype/chế độ tính toán, gradient sẽ gần nhau trong giới hạn sai số dấu phẩy động.

```python
import copy
import torch
from torch import nn
from torch.nn import functional as F

torch.manual_seed(7)
base = nn.Linear(3, 1)
full = copy.deepcopy(base)
accum = copy.deepcopy(base)

# 7 mẫu -> chia thành micro-batch kích thước 3, 3, 1.
x = torch.arange(21, dtype=torch.float32).reshape(7, 3) / 10
y = torch.arange(7, dtype=torch.float32).reshape(7, 1) / 5

full.zero_grad(set_to_none=True)
full_loss = F.mse_loss(full(x), y, reduction="mean")
full_loss.backward()

accum.zero_grad(set_to_none=True)
for start in range(0, len(x), 3):
    xb = x[start:start + 3]
    yb = y[start:start + 3]
    # Đây là hồi quy 1 giá trị/mẫu, nên tổng phần tử = số mẫu.
    loss_sum = F.mse_loss(accum(xb), yb, reduction="sum")
    (loss_sum / len(x)).backward()

for p_full, p_accum in zip(full.parameters(), accum.parameters()):
    torch.testing.assert_close(
        p_full.grad, p_accum.grad, rtol=1e-5, atol=1e-6
    )
print("Gradient gần bằng nhau trên batch 7 mẫu.")
```

Đây là một **minh họa có thể tự chạy**, chưa phải kiểm định cho mọi mô hình. Với MSE có nhiều output/mẫu, `reduction="mean"` chia cho **số phần tử** toàn batch, không phải số mẫu; phải đổi mẫu số cho phù hợp. Sau khi gradient khớp, có thể tiến hành một bước `SGD` với cùng learning rate để kiểm tra trọng số cập nhật gần bằng nhau.

## 7. Điều kiện tương đương và lý do khác biệt trong thực tế

Nếu chỉ xem công thức gradient của loss trung bình trên các **mẫu độc lập**, tích lũy micro-batch và xử lý toàn batch là tương đương về mặt toán học khi:

1. **Tham số không đổi** trong toàn nhóm (optimizer chỉ step một lần).
2. **Cùng tập mẫu** và cùng thứ tự xử lý mục tiêu loss; mọi mẫu được chuẩn hóa đúng.
3. **Forward của mỗi mẫu không phụ thuộc thành phần batch**, hoặc cơ chế phụ thuộc được xử lý để phù hợp với batch lớn.
4. Không có khác biệt do phép ngẫu nhiên, trạng thái chạy hoặc regularization/phép biến đổi theo batch.
5. Không xét sai số tích lũy do thứ tự phép toán và độ chính xác số hữu hạn.

Các nguồn khác biệt thường gặp:

| Thành phần | Vì sao accumulation có thể khác batch lớn? | Hướng xử lý khi so sánh |
|---|---|---|
| **BatchNorm** | Thống kê mean/variance và running buffers được cập nhật **theo từng micro-batch**, khác với một lần trên full batch | Cân nhắc LayerNorm/GroupNorm hoặc chiến lược BN phù hợp; ghi rõ kiến trúc |
| **Dropout** | Mask ngẫu nhiên sinh ra ở từng forward, cách sử dụng RNG khác giữa các kích thước batch | Cố định seed để tái lập, so sánh theo nhiều seed; không đòi bitwise identical |
| **Augmentation, mixup, contrastive loss** | Tập mẫu trong một forward ảnh hưởng các cặp, negatives hoặc phép trộn | Phân biệt batch vật lý với batch logic; chọn cơ chế chia sẻ mẫu/negative phù hợp |
| **Gradient clipping** | Clip từng micro-batch trước khi cộng không bằng clip gradient **tổng** | Clip một lần sau toàn bộ backward của nhóm |
| **Loss/regularization** | Loss reduction, loss đa nhiệm, regularizer có thể được nhân/chia sai | Viết rõ mẫu số và kiểm tra gradient bằng ví dụ nhỏ |
| **Precision và thứ tự phép toán** | Cộng float32/float16, kernel và phép giảm có sai số làm tròn khác nhau | Kiểm tra `torch.testing.assert_close` với tolerance phù hợp |
| **Optimizer/scheduler** | Adam, momentum, weight decay, warmup phụ thuộc số lần `step` | Chỉ step một lần/nhóm và định nghĩa lịch trên số update thật |
| **Distributed synchronization** | DDP trung bình gradient giữa các rank, đôi khi số mẫu mỗi rank khác nhau | Xác nhận quy tắc reduction và số mẫu toàn cục; xem phần 9 |

### 7.1. BatchNorm là trường hợp cần chú ý

Với `BatchNorm` ở chế độ train, mỗi forward ước lượng thống kê dựa trên micro-batch đang có. Nếu dùng batch 64 trong một forward, thống kê lấy từ 64 mẫu; nếu tích lũy 8 lần, mỗi lần 8 mẫu, BatchNorm nhìn thấy **8 mẫu mỗi lần**, dù batch hiệu dụng cũng là 64. Các running statistics còn được cập nhật nhiều lần. Vì vậy, gradient từ accumulation có thể khác một batch 64 thực sự ngay cả khi chia loss chính xác.

Một số mô hình dùng **LayerNorm**, **GroupNorm** hoặc normalization theo từng mẫu có thể ít chịu ảnh hưởng loại này hơn, nhưng vẫn cần xem cụ thể layer có phụ thuộc batch/token/graph hay không. `SyncBatchNorm` đồng bộ thống kê **giữa các rank của từng micro-step**, không tự biến \(K\) micro-step thành một batch BN duy nhất.

### 7.2. Loss học tương phản có negatives trong batch

Nhiều mục tiêu học tương phản dùng các mẫu **trong cùng batch** làm negative examples. Nếu batch 256 được chia thành 16 micro-batch 16 mẫu, loss của từng micro-batch chỉ nhìn thấy các negative trong 16 mẫu đó. Cộng gradient **không khôi phục** loss dùng 256 mẫu làm negatives, trừ khi phương pháp bổ sung cơ chế thu thập embedding/negative trên phạm vi lớn và giải quyết đúng vấn đề gradient.

Tương tự, các phép augment kiểu mixup/cutmix thực hiện theo batch có thể tạo quan hệ khác khi đổi micro-batch. Cần mô tả rõ **batch phụ thuộc vào định nghĩa loss**, thay vì chỉ nêu \(B_{\mathrm{eff}}\).

## 8. Optimizer step, learning-rate schedule và số cập nhật

**Micro-step** là một lượt forward/backward trên micro-batch. **Optimizer step** là một lần cập nhật trọng số sau khi đã tích lũy đủ nhóm. Với \(M\) micro-batch trong một epoch, mỗi nhóm tối đa \(K\) micro-batch, số optimizer step xấp xỉ:

\[
S_{\mathrm{epoch}}=\left\lceil \frac{M}{K}\right\rceil,
\]

khi mọi nhóm cuối vẫn được cập nhật; bỏ nhóm cuối sẽ làm số step giảm. Với huấn luyện data parallel, \(M\) là số **micro-batch trên một rank trong epoch**, không phải tổng số micro-batch trên tất cả rank.

**Ví dụ:** 1.000 mẫu, huấn luyện một GPU, micro-batch 8, không bỏ mẫu, accumulation 4:

- DataLoader có \(\lceil1000/8\rceil=125\) micro-batch.
- Có \(31\) nhóm đầy, mỗi nhóm 4 micro-batch = 32 mẫu.
- Nhóm cuối còn **1 micro-batch 8 mẫu**.
- Tổng **32 optimizer step**, trong đó bước cuối dùng 8 mẫu.

Vì Adam hoặc SGD có momentum cập nhật trạng thái **mỗi lần gọi `optimizer.step()`**, xử lý bốn micro-batch với bốn optimizer step **khác** việc tích lũy chúng rồi cập nhật một lần. AdamW còn áp dụng **decoupled weight decay theo số lần optimizer step**, nên điều chỉnh accumulation có thể làm thay đổi mức weight decay tích lũy trên mỗi epoch nếu không giữ nhất quán giao thức.

### 8.1. Scheduler và warmup đếm theo gì?

Nếu scheduler được định nghĩa **theo optimizer step**, gọi `scheduler.step()` **sau mỗi `optimizer.step()`**, không gọi sau mỗi backward micro-batch. Một số scheduler lại được định nghĩa theo **epoch**; khi đó giữ đúng thời điểm riêng của nó.

```python
# Bên trong vòng training, sau tất cả backward của một accumulation window:
optimizer.step()
scheduler.step()  # Chỉ với scheduler thiết kế theo mỗi optimizer update
optimizer.zero_grad(set_to_none=True)
```

Khi thay \(K\) mà giữ số epoch không đổi, số optimizer update mỗi epoch thay đổi, nên **lịch learning rate theo step cũng thay đổi** nếu không tính lại. Muốn so sánh công bằng:

- Ghi chính xác **số optimizer update**, số mẫu/token đã đi qua mô hình và số epoch.
- Nêu warmup theo **optimizer updates** hay theo **token/số mẫu**.
- Không tự động nhân learning rate theo \(B_{\mathrm{eff}}\) rồi khẳng định tối ưu tương đương; quy tắc tăng learning rate theo batch là **heuristic**, phụ thuộc optimizer, warmup và bài toán.
- Nếu thử các batch hiệu dụng khác nhau, kiểm soát learning rate và scheduler bằng các thử nghiệm validation hợp lệ; so sánh cùng ngân sách tính toán.

## 9. Gradient accumulation trong huấn luyện phân tán

Trong **DistributedDataParallel (DDP)**, mỗi rank xử lý một phần dữ liệu và mặc định đồng bộ/trung bình gradient giữa các rank tại backward. Với \(W\) rank, mỗi rank có micro-batch \(b\) và tích lũy \(K\) lần, batch hiệu dụng thường được báo là \(bKW\), **khi các rank có số mẫu tương đương và tham gia đồng bộ đầy đủ**.

Để giảm số lần truyền gradient không cần thiết, DDP cung cấp `no_sync()`. Trong một nhóm accumulation, có thể trì hoãn đồng bộ cho \(K-1\) backward đầu và để **backward cuối** đồng bộ. **Context `no_sync` phải bao cả forward lẫn backward**, vì chỉ đặt nó quanh backward không đáp ứng đúng cơ chế.

```python
from contextlib import nullcontext

# Giả sử model đã được bọc DistributedDataParallel,
# mỗi rank có K micro-batch cùng kích thước trong 'window'.
# Các rank phải thực hiện lịch forward/backward đồng bộ tương thích.
optimizer.zero_grad(set_to_none=True)
actual_steps = len(window)

for j, (inputs, targets) in enumerate(window):
    context = model.no_sync() if j < actual_steps - 1 else nullcontext()
    with context:
        logits = model(inputs)
        loss = criterion(logits, targets)  # reduction mean theo mẫu
        (loss / actual_steps).backward()

optimizer.step()
```

Ví dụ giả định các micro-batch ở mỗi rank có **cùng số mẫu** và mô hình dùng loss mean theo mẫu. Nếu rank/micro-batch có số mẫu khác nhau, không thể cứ chia local mean cho \(K\) rồi mong thu được **trung bình toàn cục theo mẫu**. Cần xác định tổng số mẫu/token hợp lệ trên các rank và hiệu chỉnh scale phù hợp với quy tắc DDP **trung bình gradient theo rank**.

Trong trường hợp DDP bình thường thực hiện **all-reduce rồi chia cho \(W\)**, nếu cần mục tiêu **tổng loss của tất cả mẫu chia cho \(N_{\mathrm{global}}\)**, mỗi rank có thể backward với **tổng loss cục bộ nhân \(W/N_{\mathrm{global}}\)** trên toàn nhóm, với điều kiện các rank phối hợp và \(N_{\mathrm{global}}\) được xác định chính xác. Phương pháp này giải thích sự khác biệt giữa **trung bình theo rank** và **trung bình theo mẫu toàn cục**.

**Cảnh báo thực hành:** các rank phải có số lượt đồng bộ tương thích; rank hết dữ liệu sớm có thể làm quy trình treo nếu không xử lý đúng giao thức uneven inputs. `DistributedSampler`, `drop_last`, cấu trúc batch cuối, AMP và normalization cần thiết kế đồng bộ. Không áp dụng trực tiếp một vòng DDP ngắn vào môi trường nhiều GPU mà không xác nhận các điều kiện trên.

## 10. Mixed precision, GradScaler và clipping

Tích lũy gradient thường đi cùng **automatic mixed precision (AMP)** để giảm chi phí huấn luyện trên GPU. Nếu dùng `float16` và `GradScaler`, cần giữ **hệ số scale nhất quán trong toàn nhóm**; **chỉ unscale, clip, step optimizer và update scaler sau khi đã hoàn tất mọi backward của nhóm**.

Ví dụ dưới đây minh họa quy trình AMP trên CUDA với PyTorch cung cấp `torch.amp.GradScaler`:

```python
import torch
from torch.nn.utils import clip_grad_norm_

use_amp = device.type == "cuda"
scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

model.train()
optimizer.zero_grad(set_to_none=True)

# 'window' là nhóm micro-batch được chuẩn bị như phần 5.
total_examples = sum(targets.shape[0] for _, targets in window)

if total_examples > 0:
    for inputs, targets in window:
        inputs = inputs.to(device)
        targets = targets.to(device)
        with torch.autocast(
            device_type=device.type,
            dtype=torch.float16,
            enabled=use_amp,
        ):
            logits = model(inputs)
            loss_sum = torch.nn.functional.cross_entropy(
                logits, targets, reduction="sum"
            )
            loss = loss_sum / total_examples
        scaler.scale(loss).backward()

    # Chỉ làm một lần sau toàn bộ micro-batch của nhóm.
    scaler.unscale_(optimizer)
    clip_grad_norm_(model.parameters(), max_norm=1.0)
    scaler.step(optimizer)
    scaler.update()
    optimizer.zero_grad(set_to_none=True)
```

Với AMP, `scaler.step(optimizer)` **có thể bỏ qua optimizer step** khi gradient không hữu hạn. Vì thế, nếu scheduler đếm theo optimizer update, phải bảo đảm **không tăng scheduler cho một update bị bỏ qua** theo cách phù hợp phiên bản PyTorch và scheduler đang dùng. Một số thiết lập `bfloat16` không cần GradScaler, nhưng vẫn cần xác nhận với backend thực tế.

**Không clip trước khi cộng đủ gradient:** thông thường cần clip **gradient tổng đã chuẩn hóa**, sau `scaler.unscale_(optimizer)` nếu đang dùng AMP. Clip từng micro-batch làm mất tính cộng tuyến tính, và clipping các gradient còn đang scale có thể cho ngưỡng sai.

## 11. Bộ nhớ và tốc độ: accumulation giải quyết điều gì?

Chi phí memory của một bước huấn luyện thường gồm:

\[
M_{\mathrm{train}}\approx
M_{\mathrm{parameters}}+
M_{\mathrm{gradients}}+
M_{\mathrm{optimizer}}+
M_{\mathrm{activations}}+
M_{\mathrm{temporary}}.
\]

Gradient accumulation giúp giảm **activation đồng thời** vì chỉ forward/backward một micro-batch tại một thời điểm. Tuy nhiên:

- **Tham số, gradient và trạng thái optimizer** vẫn cần thiết theo kiến trúc/optimizer. Gradient phải được giữ để tích lũy qua các micro-batch.
- Nếu mô hình/optimizer quá lớn, giảm micro-batch có thể vẫn không đủ; khi đó còn những giải pháp khác như activation checkpointing, sharding optimizer/parameters hoặc thay đổi kiến trúc.
- Một optimizer step phải xử lý \(K\) micro-batch nên có **nhiều lượt forward/backward hơn so với một batch lớn chạy được trong một lần**, và có thể chậm hơn do mất hiệu quả xử lý song song. Với dữ liệu nhiều token/ảnh, một số cấu hình tích lũy giúp tận dụng GPU tốt hơn việc ép batch quá nhỏ, nhưng phải **đo thực tế**.
- AMP, pinned memory, số worker của DataLoader, shape thay đổi và communication giữa GPU đều có thể ảnh hưởng throughput.

### 11.1. So sánh hai cấu hình trên cùng lượng dữ liệu

| Thuộc tính | Batch vật lý 64, \(K=1\), \(W=1\) | Micro-batch 8, \(K=8\), \(W=1\) |
|---|---:|---:|
| Mẫu/cập nhật khi đầy | 64 | 64 |
| Số forward/backward trên một update | 1 | 8 |
| Activation cần giữ đồng thời | Có thể tương ứng 64 mẫu | Chủ yếu theo 8 mẫu mỗi lượt |
| Gradient tham số | Một bộ gradient | Một bộ gradient được tích lũy |
| Số optimizer step cho 6.400 mẫu nếu không bỏ mẫu | 100 | 100 |
| Tính tương đương gradient | Mốc tham chiếu | Gần tương đương nếu thỏa các điều kiện phần 7 |
| Thông lượng/tốc độ | Phụ thuộc hardware và kernels | Phụ thuộc hardware; có thể thêm overhead |

Một thí nghiệm tốt cần đo ít nhất **peak VRAM**, **mẫu/giây hoặc token/giây**, **optimizer update/giây**, metric trên validation/test và độ ổn định theo seed. Không so tốc độ chỉ bằng “seconds/step” nếu “step” ở hai cấu hình có nghĩa khác nhau.

## 12. Tình huống trên năm loại dữ liệu

| Dữ liệu | Vì sao dùng accumulation? | Đơn vị loss cần để ý | Rủi ro đặc biệt |
|---|---|---|---|
| **Ảnh** | Ảnh độ phân giải cao hoặc CNN/ViT lớn không vừa batch mong muốn | Ảnh, pixel hoặc region tùy tác vụ | BatchNorm, mixup/cutmix, pixel loss có mẫu số khác số ảnh |
| **Âm thanh** | Waveform/spectrogram dài tiêu tốn activation | Clip, frame hoặc token CTC theo cách định nghĩa loss | Độ dài khác nhau, padding/masking, CTC reduction |
| **Văn bản** | Transformer với chuỗi dài chiếm nhiều VRAM | Token hợp lệ hoặc chuỗi | Padding, số token thay đổi, batch-dependent contrastive loss |
| **Chuỗi thời gian** | Cửa sổ dài hoặc mô hình dự báo nhiều horizon | Cửa sổ, bước dự báo hợp lệ | Mask missing values, window độ dài khác nhau |
| **Đồ thị** | Graph nhiều nút/cạnh và message passing tốn bộ nhớ | Nút có nhãn, cạnh hoặc toàn graph | Batch graph khác nhau số nút, graph loss, negative sampling |

Đặc biệt, trong đồ thị nếu một micro-batch có 2 graph tổng 20 nút, micro-batch khác có 2 graph tổng 2.000 nút thì **trung bình loss theo nút** của hai micro-batch không được gán trọng số ngang nhau chỉ vì chúng đều có 2 graph. Ngược lại, nếu metric nghiệp vụ là **trung bình theo graph**, mỗi graph có thể cần trọng số ngang nhau. Phải tuyên bố rõ mục tiêu trước khi viết loss.

## 13. Quy trình thực nghiệm và logging có thể tái lập

Để so sánh một cấu hình batch thật với accumulation hoặc so nhiều giá trị \(K\), cần giữ nhất quán:

1. **Dữ liệu:** dùng cùng split train/validation/test, cùng nguồn pretraining, cùng quy tắc lọc/padding và cùng metric. Không chọn \(K\) theo test.
2. **Kiến trúc:** giữ cùng số tham số, normalization và phương pháp tính loss; ghi rõ nếu đổi BatchNorm/LayerNorm.
3. **Batch logic:** công bố `per_device_batch_size`, `gradient_accumulation_steps`, `world_size`, \(B_{\mathrm{eff}}\) và thực tế batch cuối.
4. **Tối ưu:** optimizer, learning rate, weight decay, gradient clipping, warmup và scheduler theo số **optimizer updates** hoặc số mẫu/token đã xử lý.
5. **Precision:** dtype/AMP/GradScaler và cách xử lý overflow; ghi số lần optimizer update thực, không chỉ số micro-step.
6. **Hiệu năng:** đo peak memory, tốc độ mẫu/token, tổng số update và thời gian tính toán thực tế.
7. **Kết quả:** báo cáo metric theo nhiệm vụ, nhiều seed khi phù hợp, độ phân tán, độ chênh hiệu năng và giới hạn do batch-dependent operations.

### 13.1. Lỗi triển khai thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách sửa |
|---|---|---|
| Dùng \(K>1\) mà gradient lớn gấp \(K\) | Quên chia loss trung bình hoặc chuẩn hóa sai | Dùng `loss / K` khi các micro-batch đều và loss đúng kiểu mean; nếu không đều dùng tổng loss/mẫu số toàn nhóm |
| Model chỉ học từ micro-batch cuối | `zero_grad` được gọi trước **mỗi** backward | Zero một lần trước accumulation window |
| Epoch cuối không có update cho phần dư | Chỉ step khi `(i+1) % K == 0` | Flush nhóm cuối; chuẩn hóa theo số mẫu/token thực |
| Validation loss bất thường | Đang giữ gradient/trạng thái train hoặc tính sai số mẫu | `model.eval()`, `torch.no_grad()` hoặc `inference_mode()`, metric đúng mẫu số |
| Kết quả lệch full batch dù loss chia đúng | BatchNorm, dropout, augmentation, negatives | Kiểm tra các phép phụ thuộc batch và stochasticity |
| Gradient sau clipping sai | Clip từng micro-batch hoặc trước unscale AMP | Clip một lần sau khi tích lũy và unscale |
| Scheduler chạy nhanh hơn dự kiến | Gọi scheduler mỗi micro-step | Với scheduler theo update, step sau optimizer update |
| DDP chậm vì quá nhiều communication | Đồng bộ mọi micro-step không cần thiết | Dùng `no_sync()` đúng phạm vi, đo lợi ích |
| Batch hiệu dụng được báo sai | Tính theo \(bK\) mà bỏ world size hoặc batch cuối | Ghi \(b,K,W\) và số đơn vị loss hợp lệ thực |
| Hết VRAM dù giảm micro-batch | Mô hình, optimizer, cache hoặc graph vẫn giữ nhiều bộ nhớ | Xem tensor giữ graph, checkpointing/sharding và memory profiling |

### 13.2. Theo dõi đúng ba bộ đếm

Trong huấn luyện, nên phân biệt:

- `micro_step`: một lần forward/backward.
- `optimizer_step`: một lần **cập nhật trọng số thực sự** (có thể bị bỏ qua khi AMP overflow).
- `samples_seen` hoặc `tokens_seen`: số mẫu/token hợp lệ đã đi qua mô hình.

Nếu log “loss mỗi step”, hãy nêu step là **micro-step** hay **optimizer-step**. Khi gom loss để báo cáo, cần lấy **tổng loss chia tổng số đơn vị hợp lệ**, không lấy trung bình không trọng số của các micro-batch có kích thước khác nhau. Đây là lỗi đo lường phổ biến ngay cả khi gradient đã tính đúng.

## 14. Tự kiểm tra

**Câu 1.** Huấn luyện 4 GPU bằng DDP, mỗi GPU xử lý micro-batch 6 mẫu, tích lũy 5 micro-batch trước mỗi optimizer step. Batch hiệu dụng của nhóm đầy là bao nhiêu? Một GPU có phải giữ activation của cả batch đó cùng lúc không?

**Câu 2.** Một accumulation window có hai micro-batch: nhóm thứ nhất 8 mẫu có mean loss 0,4; nhóm thứ hai 2 mẫu có mean loss 1,0. Hãy tính mean loss đúng trên 10 mẫu. Trung bình hai mean loss có đúng không?

**Câu 3.** Sau khi chuyển từ `batch_size=32, accumulation=1` sang `batch_size=8, accumulation=4`, nhóm nghiên cứu gọi `optimizer.step()` sau **mỗi** micro-batch nhưng vẫn chia loss cho 4. Vì sao đây không còn là accumulation đúng?

**Câu 4.** Hai cấu hình có cùng \(B_{\mathrm{eff}}=64\). Cấu hình A xử lý batch thật 64 mẫu với BatchNorm; B dùng 8 micro-batch 8 mẫu. Vì sao gradient vẫn có thể khác nhau?

**Câu 5.** Micro-batch A của bài toán language modeling có 100 token không padding; B có 900 token không padding. Cần làm gì nếu mục tiêu là **mean cross-entropy theo token**?

**Câu 6.** Cấu hình có 1.000 mẫu, micro-batch size 8, accumulation 4, không `drop_last`. Có bao nhiêu micro-batch và bao nhiêu optimizer step một epoch nếu xử lý cả nhóm cuối?

**Câu 7.** Với AMP float16 và clipping, thứ tự nào đúng: `backward` cho từng micro-batch, `unscale_`, `clip_grad_norm_`, `step`, `update`? Cần gọi `unscale_` và clipping mấy lần trong một nhóm?

**Câu 8.** Một bài học tương phản sử dụng các negative samples trong batch. Thay batch 128 bằng 8 micro-batch 16 mẫu rồi accumulation có tự giữ nguyên cùng một loss không? Vì sao?

### Gợi ý tự đối chiếu

1. \(B_{\mathrm{eff}}=6\times5\times4=120\) mẫu/cập nhật khi mọi micro-batch đầy. Mỗi GPU chỉ xử lý 6 mẫu một forward/backward; activation của 120 mẫu không cần nằm đồng thời trên một GPU.
2. Mean đúng là \((8\times0{,}4+2\times1{,}0)/10=0{,}52\). Trung bình hai mean loss bằng \(0{,}7\), **sai** vì gán trọng số bằng nhau cho hai nhóm có số mẫu khác nhau.
3. Trọng số thay đổi giữa các micro-batch; optimizer có bốn lần cập nhật trạng thái, còn loss bị chia 4 làm gradient của từng lần giảm. Phải chỉ optimizer step **một lần sau cả nhóm**.
4. BatchNorm dùng thống kê theo từng micro-batch 8 mẫu và cập nhật running buffers nhiều lần; batch thật 64 dùng thống kê của 64 mẫu. Sự khác biệt không được khử bằng phép chia loss.
5. Cộng tổng loss của hai micro-batch rồi chia cho \(100+900=1000\) token hợp lệ. Nếu bắt đầu từ mean loss, dùng trọng số \(100/1000\) và \(900/1000\).
6. \(\lceil1000/8\rceil=125\) micro-batch; \(\lceil125/4\rceil=32\) optimizer step. Nhóm cuối có một micro-batch gồm 8 mẫu.
7. Gọi `scaler.scale(loss).backward()` cho từng micro-batch; sau khi xong **toàn bộ nhóm**, gọi `scaler.unscale_(optimizer)` **một lần**, clip **một lần**, rồi `scaler.step(optimizer)` và `scaler.update()`. Scheduler theo optimizer update cần xử lý trường hợp step bị skip.
8. **Không** nếu mỗi micro-batch chỉ có 16 mẫu làm negatives; hàm loss phụ thuộc thành phần batch, nên gradient của batch 128 khác phép tổng các loss từ batch 16. Cần thiết kế lại cơ chế negatives/embedding nếu muốn mô phỏng loss trên batch lớn.

## Ghi nhớ

- Gradient accumulation = **nhiều backward**, **một optimizer step** cho mỗi nhóm; không xóa gradient giữa các micro-batch của cùng nhóm.
- Khi các micro-batch đều và loss lấy mean theo mẫu, dùng **`loss / K`** trước backward; khi không đều, dùng **tổng loss chia tổng số đơn vị hợp lệ**.
- Batch hiệu dụng của nhóm đầy trong DDP là \(b\times K\times W\), nhưng hãy ghi rõ **đơn vị loss** và xử lý riêng nhóm cuối.
- Tương đương gradient với batch lớn chỉ đúng trong điều kiện thích hợp; BatchNorm, loss phụ thuộc batch, augmentation, precision và thay đổi trạng thái có thể làm kết quả khác.
- **Clip gradient, optimizer step, GradScaler update và scheduler theo update** sau khi hoàn tất accumulation window, theo thứ tự đúng của quy trình.
- Khi đánh giá công bằng, báo cáo cả **batch vật lý, accumulation, số update, số mẫu/token, peak memory, throughput và metric**, thay vì chỉ một giá trị batch size.

Nắm vững gradient accumulation giúp huấn luyện mô hình lớn trên GPU có bộ nhớ giới hạn, đồng thời giúp phân biệt cải thiện thực sự của kiến trúc hoặc optimizer với khác biệt đến từ **cách gom gradient, chuẩn hóa loss và lịch cập nhật tham số** trong các thí nghiệm **AI_DEEP_LEARNING**.
