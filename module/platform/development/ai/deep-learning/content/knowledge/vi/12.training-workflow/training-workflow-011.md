# Thực hiện kiểm tra nhanh trước khi chạy thực nghiệm dài

## 1. Vì sao cần kiểm tra nhanh trước thực nghiệm dài?

Một lần huấn luyện mạng nơ-ron có thể tiêu tốn nhiều giờ GPU, bộ nhớ, thời gian xử lý dữ liệu và chi phí lưu trữ. Nếu cấu hình sai shape, nhãn bị lệch, loss không hữu hạn, gradient không đi qua mô hình hoặc checkpoint không thể nạp lại, toàn bộ ngân sách đó có thể bị lãng phí trước khi phát hiện lỗi.

**Kiểm tra nhanh trước thực nghiệm dài** (*preflight checks* hoặc *smoke tests*) là một chuỗi phép thử ngắn nhằm xác nhận pipeline có thể chạy đúng về mặt kỹ thuật, dữ liệu và quy trình đánh giá. Mục tiêu là phát hiện lỗi nghiêm trọng với chi phí thấp trước khi chạy toàn bộ lịch huấn luyện.

Trong module **AI_DEEP_LEARNING**, công việc bao gồm thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm. Vì vậy, một vòng preflight đáng tin cậy phải kiểm tra cả tính đúng đắn của mã, tính hợp lệ của dữ liệu, cách đo metric và khả năng tái lập.

> **Nguyên tắc:** Chỉ tăng ngân sách huấn luyện khi những cổng kiểm tra rẻ hơn đã đạt yêu cầu. Một smoke test thành công chứng minh pipeline có thể chạy trong điều kiện đã thử; nó **không chứng minh** mô hình đã học tốt, tổng quát hóa tốt hoặc sẵn sàng triển khai.

### 1.1. Phân biệt các cấp kiểm tra

| Cấp | Phạm vi | Chi phí tương đối | Câu hỏi cần trả lời |
| --- | --- | --- | --- |
| Kiểm tra cấu hình | File cấu hình, seed, device, batch, LR, scheduler | Rất thấp | Cấu hình có hợp lệ và nhất quán không? |
| Kiểm tra dữ liệu | Schema, shape, dtype, nhãn, split, missing values | Thấp | Mẫu và nhãn có đúng như mô hình mong đợi không? |
| Single-batch smoke test | Một batch forward, loss, backward, optimizer step | Thấp | Một bước huấn luyện có chạy hết không? |
| Tiny-batch overfit | Lặp trên một batch nhỏ cố định | Thấp–vừa | Mô hình có thể ghi nhớ một số mẫu khi mục tiêu đơn giản không? |
| Short run | Một số chục/hàng trăm optimizer updates hoặc một epoch | Vừa | Pipeline nhiều batch có ổn định, metric và checkpoint có hoạt động không? |
| Benchmark tài nguyên | Đo thời gian, throughput, peak memory | Vừa | Cấu hình có nằm trong ngân sách tính toán không? |
| Full experiment | Lịch huấn luyện đã định, nhiều seed và đánh giá cuối | Cao | Phương pháp có đạt mục tiêu khoa học/nghiệp vụ không? |

Không phải dự án nào cũng cần cùng thời lượng cho từng cấp. Mô hình nhỏ có thể chạy toàn bộ kiểm tra trong vài phút; mô hình ảnh độ phân giải cao hoặc Transformer dài có thể cần một short run lớn hơn để đo bộ nhớ thực tế. **Ngưỡng đạt phải gắn với rủi ro và ngân sách của bài toán**, không áp dụng một số bước cố định cho mọi kiến trúc.

### 1.2. Luồng go/no-go

```mermaid
flowchart TD
    A["Đọc cấu hình và xác nhận môi trường"] --> B["Kiểm tra dữ liệu, nhãn và split"]
    B --> C{"Schema / split hợp lệ?"}
    C -- "Không" --> X["DỪNG: sửa dữ liệu hoặc cấu hình"]
    C -- "Có" --> D["Một batch: forward + loss + backward"]
    D --> E{"Tensor, loss, gradient hữu hạn?"}
    E -- "Không" --> X
    E -- "Có" --> F["Optimizer update và tiny-batch overfit"]
    F --> G{"Tham số cập nhật, loss có xu hướng giảm?"}
    G -- "Không" --> X
    G -- "Có" --> H["Short run + validation + checkpoint"]
    H --> I{"Metric, bộ nhớ, thời gian trong ngưỡng?"}
    I -- "Không" --> X
    I -- "Có" --> J["GO: chạy thực nghiệm dài"]
```

Một lỗi ở giai đoạn sớm thường dễ khoanh vùng hơn lỗi xuất hiện sau hàng nghìn bước cập nhật. Ghi lại **cổng nào thất bại, đầu vào nào gây lỗi và cấu hình đang dùng** để lần chạy tiếp theo có thể tái lập.

## 2. Kiểm tra cấu hình và môi trường

### 2.1. Xác nhận cấu hình thực tế

Trước khi tạo mô hình, kiểm tra những giá trị sẽ điều khiển lần chạy:

| Nhóm | Trường cần kiểm tra | Ví dụ lỗi |
| --- | --- | --- |
| Dữ liệu | Đường dẫn, phiên bản, split, số mẫu, schema | Đọc nhầm thư mục test thành train |
| Mô hình | Tên kiến trúc, input shape, số lớp, số tham số | Head có 10 logits nhưng nhãn chứa 12 lớp |
| Tối ưu | Optimizer, learning rate, weight decay, gradient accumulation | LR bằng 0, âm hoặc khác giữa các param groups ngoài dự kiến |
| Lịch học | Warmup steps, tổng optimizer updates, milestones, scheduler unit | Scheduler tính theo batch nhưng lại gọi theo epoch |
| Tài nguyên | Device, batch size, num_workers, precision | Yêu cầu CUDA không khả dụng |
| Đánh giá | Primary metric, mode min/max, tần suất validation | Giảm LR theo accuracy nhưng đặt mode min |
| Lưu trữ | Checkpoint path, log path, dung lượng trống | Không có quyền ghi hoặc checkpoint ghi đè nhầm |
| Tái lập | Seed, phiên bản thư viện, commit/config ID | Không biết run nào sinh ra checkpoint |

**In cấu hình đã resolve** ngay trước khi bắt đầu. Nếu có nhiều nguồn cấu hình (file, biến môi trường, command-line flags), ghi giá trị cuối cùng mà chương trình thực sự sử dụng, không chỉ lưu file mặc định.

### 2.2. Xác nhận device và precision

```python
import torch

print("PyTorch:", torch.__version__)
print("CUDA available:", torch.cuda.is_available())

if torch.cuda.is_available():
    print("CUDA runtime:", torch.version.cuda)
    print("GPU:", torch.cuda.get_device_name(0))
    print("GPU count:", torch.cuda.device_count())

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)
print("Selected device:", device)
```

Nếu dự án yêu cầu GPU, không âm thầm chuyển sang CPU rồi coi lần chạy là hợp lệ: ghi rõ **fallback** hoặc dừng với thông báo dễ hiểu. Với Apple MPS hoặc backend khác, kiểm tra khả năng hỗ trợ của phiên bản PyTorch và các toán tử cụ thể.

Đối với mixed precision, xác nhận dtype thực tế của model/input, chế độ autocast, GradScaler nếu dùng float16 và những phép toán cần float32. Không suy luận rằng tất cả tensor sẽ có dtype giống nhau chỉ vì bật AMP.

### 2.3. Seed và trạng thái ngẫu nhiên

```python
import random
import numpy as np
import torch

def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

seed_everything(2026)
```

Seed giúp kiểm soát một số nguồn ngẫu nhiên, nhưng **không bảo đảm mọi phép tính hoàn toàn deterministic** trên mọi thiết bị/backend. Còn cần seed cho sampler/worker, kiểm soát augmentation và cân nhắc các tùy chọn deterministic phù hợp phiên bản. Deterministic mode có thể làm chậm hoặc từ chối một số phép toán; chỉ bật khi cần và ghi rõ.

Đối với so sánh kiến trúc hoặc optimizer, nên chạy nhiều seed. Preflight chỉ xác nhận một cấu hình seed có thể chạy; nó không thay thế ước lượng độ biến thiên giữa các run.

## 3. Kiểm tra dữ liệu và cách chia tập

### 3.1. Kiểm tra schema, shape và dtype

Một batch cần đáp ứng hợp đồng dữ liệu của mô hình:

- Kích thước batch đúng và không rỗng.
- Shape của từng đầu vào khớp thứ tự chiều đã định.
- Dtype phù hợp: đặc trưng thường là float, nhãn lớp thường là integer/long, mask có kiểu theo API.
- Giá trị số thực hữu hạn; không có NaN/Inf ngoài chính sách đã định.
- Giá trị nằm trong miền dự kiến: pixel, âm thanh, token ID, đặc trưng chuẩn hóa, chỉ số cạnh.
- Các thành phần đầu vào và nhãn có cùng số mẫu, cùng thứ tự và đúng quan hệ.

Với dữ liệu dạng bảng, kiểm tra tên cột, đơn vị, kiểu dữ liệu và giá trị thiếu. Với dữ liệu đa phương thức, kiểm tra ảnh/âm thanh/văn bản thuộc cùng một đối tượng hoặc thời điểm; không chỉ xác nhận từng tensor riêng lẻ.

### 3.2. Kiểm tra nhãn và phân bố lớp

Với phân loại \(K\) lớp dùng CrossEntropyLoss, logits thường có shape \([B,K]\), nhãn có shape \([B]\), dtype long và giá trị trong \([0,K-1]\). Kiểm tra:

- Số lớp thực tế so với số logits.
- Lớp thiếu trong train hoặc validation.
- Lớp hiếm và tỷ lệ mất cân bằng.
- Nhãn ngoài miền, nhãn null hoặc mapping class bị đảo.
- Độ dài chuỗi/mask và nhãn token có cùng cách padding/ignore index.

Nếu lớp lỗi hiếm, một batch không có mẫu lỗi không nhất thiết là lỗi pipeline, nhưng **một tập validation không có lớp cần đo** khiến metric như recall/F1 cho lớp đó không thể được diễn giải. Cần kiểm tra trước khi chạy.

### 3.3. Chia train/validation/test trước khi học thống kê

Xác định đơn vị độc lập theo mục tiêu triển khai:

| Miền | Đơn vị chia thường cần cân nhắc | Lỗi rò rỉ thường gặp |
| --- | --- | --- |
| Ảnh | Người/bệnh nhân, sản phẩm, camera, phiên chụp | Crop hoặc ảnh tăng cường từ cùng ảnh gốc nằm ở nhiều tập |
| Âm thanh | Người nói, bản ghi, micro, môi trường | Các đoạn cắt của cùng bản ghi xuất hiện ở train và test |
| Văn bản | Tài liệu gốc, hội thoại, khách hàng, thời gian | Đoạn trùng hoặc paraphrase gần trùng nằm ở nhiều tập |
| Chuỗi thời gian | Mốc thời gian, thiết bị, chân trời dự báo | Cửa sổ chồng lặp hoặc đặc trưng dùng giá trị tương lai |
| Đồ thị | Nút/đồ thị mới, thời điểm cạnh, giao thức inductive/transductive | Dùng cạnh hoặc nhãn tương lai để xây đặc trưng train |

Mọi tham số tiền xử lý học từ dữ liệu (mean/std, median, vocabulary, IDF, PCA, ngưỡng) phải được **fit trên train**. Validation/test chỉ transform bằng các tham số đã học. Augmentation huấn luyện chỉ chạy trên train, trừ khi có giao thức test-time augmentation được định nghĩa và báo cáo riêng.

### 3.4. Kiểm tra DataLoader trước khi khởi chạy nhiều worker

Đầu tiên thử với num_workers bằng 0 để lỗi đọc tệp, decode, transform hoặc collate dễ hiện ở tiến trình chính. Sau khi pipeline hoạt động, mới tăng số worker và bật pinned memory nếu phù hợp.

Kiểm tra:

- len(dataset) và len(loader) có hợp lý.
- Có đọc được batch đầu và batch cuối.
- Không có mẫu hỏng làm worker treo.
- collate_fn xử lý đúng độ dài biến thiên/padding.
- Không nạp nhầm toàn bộ dữ liệu vào RAM hoặc VRAM.
- drop_last có làm mất lớp hiếm hoặc thay đổi số update ngoài dự kiến.
- Worker có seed riêng cho augmentation ngẫu nhiên nếu cần.

Với persistent_workers=True, cần num_workers lớn hơn 0. Tránh dùng số worker quá lớn trước khi đo throughput; nhiều worker có thể làm tăng RAM, tranh chấp CPU hoặc I/O.

## 4. Single-batch smoke test: forward, loss, backward và optimizer

Đây là cổng có chi phí thấp nhưng phát hiện được nhiều lỗi quan trọng. Chạy một batch qua **đầy đủ đường huấn luyện**, không chỉ gọi model(x).

### 4.1. Kiểm tra batch và đầu ra

Ví dụ dưới đây dành cho mô hình phân loại có một tensor đầu vào x, nhãn lớp y và đầu ra logits \([B,K]\):

```python
import torch
import torch.nn.functional as F

batch = next(iter(train_loader))
x, y = batch[0], batch[1]

assert x.shape[0] > 0
assert y.shape[0] == x.shape[0]
assert torch.is_floating_point(x)
assert torch.isfinite(x).all(), "Input chứa NaN/Inf"
assert y.dtype == torch.long

x = x.to(device)
y = y.to(device)
model = model.to(device)
model.train()

logits = model(x)
assert logits.ndim == 2
assert logits.shape[0] == y.shape[0]
assert torch.isfinite(logits).all(), "Logits chứa NaN/Inf"
assert y.min() >= 0
assert y.max() < logits.shape[1]

loss = F.cross_entropy(logits, y)
assert loss.ndim == 0
assert torch.isfinite(loss), "Loss không hữu hạn"
print("Input:", tuple(x.shape), x.dtype, x.device)
print("Logits:", tuple(logits.shape), logits.dtype, logits.device)
print("Loss:", loss.item())
```

Nếu mô hình có nhiều đầu vào, thay giải nén batch bằng schema đúng; kiểm tra số mẫu và device của **từng đầu vào**. Với segmentation, detection, sequence labeling hoặc multi-label classification, shape và loss khác ví dụ trên; phải kiểm tra theo hợp đồng riêng thay vì ép mọi tác vụ vào CrossEntropyLoss.

### 4.2. Kiểm tra gradient và cập nhật tham số

```python
optimizer.zero_grad(set_to_none=True)

logits = model(x)
loss = F.cross_entropy(logits, y)
assert torch.isfinite(loss)
loss.backward()

trainable = [p for p in model.parameters() if p.requires_grad]
with_grad = [p for p in trainable if p.grad is not None]
assert len(trainable) > 0
assert len(with_grad) > 0, "Không có tham số nào nhận gradient"

for parameter in with_grad:
    assert torch.isfinite(parameter.grad).all(), "Gradient NaN/Inf"

grad_norm = torch.sqrt(sum(
    p.grad.detach().float().square().sum()
    for p in with_grad
))
assert torch.isfinite(grad_norm)

before = [p.detach().clone() for p in trainable]
optimizer.step()
changed = any(
    not torch.equal(old, new.detach())
    for old, new in zip(before, trainable)
)
assert changed, "Optimizer step không thay đổi tham số nào"
print("Gradient norm:", grad_norm.item())
print("At least one parameter updated:", changed)
```

Đoạn mã giả định loss được tính từ logits ở trên và optimizer đã được tạo cho đúng các tham số của model. Nên khởi tạo model, chuyển model đến device đích rồi mới tạo optimizer để tránh optimizer giữ tham chiếu không đúng trong những cấu hình chuyển đổi đặc biệt. Với mô hình có nhánh đóng băng, không phải mọi tham số đều cần gradient; chỉ cần bảo đảm **những nhánh được kỳ vọng học** có gradient. Một bước update có thể không đổi giá trị do gradient rất nhỏ, LR bằng 0 hoặc độ chính xác số; đó là lý do phải kiểm tra cấu hình và log gradient chứ không chỉ dựa vào assertion.

Với AMP/GradScaler, thêm autocast và scaler.scale(loss).backward(), sau đó scaler.step(optimizer) và scaler.update(). Nếu phát hiện gradient Inf/NaN, scaler có thể bỏ qua cập nhật; phải ghi nhận trường hợp này thay vì coi batch đã cập nhật thành công. Khi dùng gradient clipping, gọi scaler.unscale_(optimizer) trước clip_grad_norm_.

### 4.3. Những điều single-batch test chưa kiểm tra

Một batch thành công **không đảm bảo**:

- Batch tiếp theo không chứa mẫu hỏng hoặc sequence dài vượt bộ nhớ.
- Loss giảm qua nhiều bước hoặc metric validation tốt.
- Scheduler, checkpoint, early stopping và logging hoạt động.
- Toàn bộ dataset có thể đọc đúng hoặc split không rò rỉ.
- Throughput đáp ứng ngân sách.

Vì vậy, hãy tiếp tục qua tiny-batch overfit và short run.

## 5. Tiny-batch overfit: kiểm tra mô hình có thể học một số mẫu không

### 5.1. Ý tưởng

Chọn một batch nhỏ cố định (ví dụ 16–64 mẫu tùy bài toán), tắt augmentation ngẫu nhiên và huấn luyện lặp lại chính batch đó trong một số bước. Nếu mô hình, loss, nhãn và đường gradient hoạt động đúng, **training loss thường phải giảm rõ rệt** trong một số tác vụ đủ đơn giản.

Tiny-batch overfit là phép thử chẩn đoán:

- Nếu loss không thể giảm trên một batch cố định, hãy kiểm tra nhãn, loss, optimizer, LR, gradient, model mode và preprocessing.
- Nếu loss giảm nhưng full run không tốt, lỗi có thể nằm ở generalization, data split, sampling, lịch LR hoặc độ đa dạng dữ liệu.
- Không yêu cầu mọi mô hình đều đạt loss gần 0: augmentation, label noise, regularization, kiến trúc hoặc mục tiêu bất khả phân có thể ngăn điều đó.

### 5.2. Mã kiểm tra trên một batch phân loại

```python
import torch
import torch.nn.functional as F

# Lấy một batch một lần; tái sử dụng chính tensor này.
batch = next(iter(train_loader))
small_x = batch[0].to(device)
small_y = batch[1].to(device)

# Dùng một model/optimizer mới cho phép thử này.
probe_model = build_model().to(device)
probe_optimizer = torch.optim.AdamW(
    probe_model.parameters(), lr=1e-3, weight_decay=0.0
)

loss_history = []
probe_model.train()

for step in range(50):
    probe_optimizer.zero_grad(set_to_none=True)
    logits = probe_model(small_x)
    loss = F.cross_entropy(logits, small_y)
    if not torch.isfinite(loss):
        raise RuntimeError(f"Non-finite loss at step {step}")
    loss.backward()
    probe_optimizer.step()
    loss_history.append(loss.item())

print("Initial loss:", loss_history[0])
print("Final loss:", loss_history[-1])
print("Loss decreased:", loss_history[-1] < loss_history[0])
```

build_model() phải tạo một mô hình mới đúng kiến trúc. Ví dụ dùng cùng một batch đã materialize, vì vậy mỗi vòng lặp thấy cùng dữ liệu. Nếu Dataset tạo augmentation ngẫu nhiên mỗi lần truy cập, không gọi lại Dataset trong vòng lặp tiny-batch; hãy giữ batch cố định như trên.

**Đây là diagnostic chứ không phải tiêu chí khoa học duy nhất.** Có thể tạm tắt dropout hoặc stochastic augmentation trong phép thử để kiểm tra đường học cơ bản. Nếu giữ BatchNorm ở train mode, batch phải đủ phù hợp với cách chuẩn hóa; nếu đặt eval mode để tắt dropout, cần nhớ running statistics của BatchNorm có thể chưa được cập nhật. Ghi rõ chế độ được dùng và không lấy kết quả tiny-batch làm kết quả mô hình cuối.

### 5.3. Cách đọc kết quả

| Quan sát | Khả năng | Kiểm tra tiếp |
| --- | --- | --- |
| Loss giảm đều | Đường forward/backward và cập nhật cơ bản có vẻ hoạt động | Tiếp tục short run |
| Loss đứng yên | LR bằng 0/quá nhỏ, gradient mất, tham số không được optimizer quản lý, nhãn/loss sai | In LR, grad norm, tham số có thay đổi |
| Loss tăng nhanh hoặc NaN | LR quá cao, input scale, overflow, lỗi loss | Giảm LR có kiểm soát, kiểm tra finite và dtype |
| Loss dao động mạnh | BatchNorm/dropout/ngẫu nhiên, LR lớn, batch nhỏ | Tắt stochastic component trong diagnostic, xem gradient |
| Một lớp luôn được dự đoán | Mất cân bằng, mapping nhãn, bias/initialization hoặc dữ liệu lỗi | Phân phối nhãn và confusion matrix |

Không có ngưỡng “giảm 50% trong 50 bước” phù hợp với mọi mô hình. Mục đích là tìm lỗi bất thường sớm và xác nhận mô hình có khả năng giảm mục tiêu trên một batch khi điều kiện đơn giản.

## 6. Short run: chạy đủ lâu để kiểm tra toàn pipeline

Sau khi single-batch và tiny-batch đạt yêu cầu, chạy một short run với **một phần nhỏ ngân sách dự kiến**. Ví dụ có thể dùng một epoch hoặc 50–500 optimizer updates tùy kích thước dữ liệu và tốc độ mô hình; đây là khoảng gợi ý để lập kế hoạch, không phải chuẩn chung.

### 6.1. Các thành phần phải hoạt động

- Đọc nhiều batch liên tiếp, gồm batch cuối nếu có.
- optimizer.zero_grad, backward, optimizer step và scheduler đúng đơn vị.
- Training metric được tích lũy đúng theo số mẫu/token/đơn vị đánh giá.
- Validation chạy ở chế độ eval(), không cập nhật tham số hay running stats.
- Early stopping/ReduceLROnPlateau chỉ nhận metric validation.
- Checkpoint được lưu tại đường dẫn dự kiến.
- Log ghi step, epoch, LR thực tế, loss, metric, seed, thời gian và cấu hình.
- Không giữ computation graph hoặc tensor GPU không cần thiết qua nhiều batch.

### 6.2. Tính số optimizer updates trước khi cấu hình scheduler

Với \(N\) mẫu, batch size \(B\), số batch mỗi epoch \(M\) phụ thuộc drop_last:

\[
M=
\begin{cases}
\lfloor N/B\rfloor,&\text{nếu drop\_last=True},\\
\lceil N/B\rceil,&\text{nếu drop\_last=False}.
\end{cases}
\]

Nếu tích lũy gradient mỗi \(A\) minibatch và cập nhật cả phần dư, số optimizer updates mỗi epoch xấp xỉ:

\[
\boxed{U_{\mathrm{epoch}}=\left\lceil M/A\right\rceil.}
\]

Nếu bỏ phần dư accumulation, có thể là \(\lfloor M/A\rfloor\). Với \(E\) epoch, tổng update \(T\approx E\,U_{\mathrm{epoch}}\), nhưng phải kiểm tra sampler, distributed training, batch bị bỏ và các optimizer steps bị AMP skip.

**Scheduler theo update** phải được cấu hình theo optimizer updates thực, còn **scheduler theo epoch** phải gọi đúng một lần sau epoch (hoặc đúng vị trí được định nghĩa). Một scheduler đặt T_max theo số batch nhưng lại chỉ gọi mỗi epoch sẽ không đạt lịch dự kiến.

### 6.3. Đánh giá validation đúng chế độ

Mẫu cấu trúc:

```python
model.eval()
total_loss = 0.0
total_correct = 0
total_count = 0

with torch.inference_mode():
    for x_val, y_val in val_loader:
        x_val = x_val.to(device)
        y_val = y_val.to(device)
        logits = model(x_val)
        loss = F.cross_entropy(logits, y_val, reduction="sum")
        total_loss += loss.item()
        total_correct += (
            logits.argmax(dim=1) == y_val
        ).sum().item()
        total_count += y_val.numel()

assert total_count > 0
val_loss = total_loss / total_count
val_accuracy = total_correct / total_count
assert torch.isfinite(torch.tensor(val_loss))
print("Validation loss:", val_loss)
print("Validation accuracy:", val_accuracy)
```

Ví dụ tính trung bình theo **số mẫu**. Với sequence labeling, segmentation hoặc loss có mask/ignore index, mẫu số phải là số token/pixel hợp lệ hoặc đúng định nghĩa metric. Không lấy trung bình đều các batch nếu batch cuối nhỏ và mục tiêu là trung bình theo mẫu.

Khi dùng scheduler theo validation loss:

```python
val_loss = evaluate_loss(model, val_loader)
scheduler.step(val_loss)  # Sau khi hoàn tất validation.
```

Không gọi scheduler.step() trước khi có metric nếu scheduler yêu cầu validation metric. Không dùng test loss để giảm LR.

### 6.4. Kiểm tra metric có ý nghĩa

Trong short run, metric có thể chưa ổn định nhưng vẫn cần xác nhận:

- Tính được và hữu hạn.
- Đúng chiều tốt hơn/xấu hơn.
- Không bị tính trên dữ liệu train khi nhầm sang validation.
- Không tự tính trên nhãn hoặc mẫu bị mask.
- Confusion matrix/metric theo lớp không bị sai mapping.
- Metric retrieval loại self-match và dùng query/gallery đúng.
- Metric theo thời gian không dùng thông tin tương lai.

Đặt một baseline đơn giản (ví dụ dự đoán lớp đa số, mô hình tuyến tính hoặc encoder pretrained) để phát hiện metric bất thường. Nếu mô hình phức tạp đạt thấp hơn baseline, đó là tín hiệu cần phân tích; không nhất thiết là lỗi code nhưng không nên bắt đầu run dài mà chưa hiểu.

## 7. Kiểm tra checkpoint và khả năng khôi phục

Một run có thể huấn luyện tốt nhưng thất bại khi ghi checkpoint, resume hoặc suy luận. Trước thực nghiệm dài, hãy thử **save → load → so sánh đầu ra**.

### 7.1. Lưu và nạp state

```python
import torch

model.eval()
example_x = next(iter(val_loader))[0].to(device)
with torch.inference_mode():
    expected = model(example_x).detach().cpu()

checkpoint_path = "preflight_checkpoint.pt"
torch.save({
    "model_state": model.state_dict(),
    "epoch": 0,
    "global_step": 0,
    "config_id": "preflight-v1",
}, checkpoint_path)

# Khởi tạo lại đúng kiến trúc trước khi load.
restored_model = build_model().to(device)
checkpoint = torch.load(
    checkpoint_path, map_location=device, weights_only=True
)
restored_model.load_state_dict(checkpoint["model_state"])
restored_model.eval()

with torch.inference_mode():
    actual = restored_model(example_x).detach().cpu()

torch.testing.assert_close(expected, actual, rtol=1e-5, atol=1e-6)
assert checkpoint["config_id"] == "preflight-v1"
```

build_model() phải tạo đúng kiến trúc và cấu hình. weights_only=True có trong các phiên bản PyTorch hỗ trợ tùy chọn này; nếu phiên bản dự án khác, điều chỉnh API theo phiên bản đã khóa và **chỉ nạp checkpoint từ nguồn tin cậy**. Với mô hình có buffer, embedding, nhiều output hoặc custom state, kiểm tra toàn bộ state_dict.

### 7.2. Resume khác với inference load

Để **suy luận**, thường cần model state và artifact tiền xử lý. Để **resume huấn luyện**, thường còn cần:

- Optimizer state (momentum/moments).
- Scheduler state và LR hiện tại.
- Epoch, global optimizer update, sampler state nếu cần.
- GradScaler state khi dùng AMP.
- RNG state và trạng thái data sampler nếu muốn tái lập gần sát.
- Cấu hình, phiên bản dữ liệu, code/config ID.

Ví dụ cấu trúc checkpoint:

```python
checkpoint = {
    "model": model.state_dict(),
    "optimizer": optimizer.state_dict(),
    "scheduler": scheduler.state_dict(),
    "epoch_completed": epoch + 1,
    "global_step": global_step,
    "config": resolved_config,
}
torch.save(checkpoint, "resume_checkpoint.pt")
```

Khi resume, phải khởi tạo đúng model/optimizer/scheduler rồi nạp state theo thứ tự phù hợp với phiên bản PyTorch; sau đó kiểm tra LR của từng param group và global step. Chỉ nạp model weights mà bỏ optimizer/scheduler sẽ làm quá trình tiếp tục khác run ban đầu.

### 7.3. Kiểm tra lưu trữ

Trước run dài:

- Tạo thư mục checkpoint/log nếu chưa có và xác nhận ghi được.
- Kiểm tra dung lượng đĩa còn trống.
- Thử lưu checkpoint nhỏ và nạp lại.
- Kiểm tra tên tệp có run ID/seed/step để tránh ghi đè.
- Nếu ghi checkpoint định kỳ, kiểm tra quy tắc giữ lại bản tốt nhất và bản mới nhất.
- Nếu dùng remote/object storage, kiểm tra upload, quyền truy cập và khả năng tải lại.

Không coi log in ra terminal là phương án lưu duy nhất. Một run kéo dài cần log bền vững và checkpoint có thể phục hồi.

## 8. Đo tốc độ, bộ nhớ và độ ổn định trước khi scale

### 8.1. Warm-up trước khi đo

Lần chạy đầu có thể bao gồm khởi tạo kernel, cache, allocator và compile. Không dùng duy nhất batch đầu để ước lượng throughput. Chạy một số bước warm-up, sau đó đo nhiều batch và đồng bộ CUDA đúng vị trí.

```python
import time
import torch

if device.type == "cuda":
    torch.cuda.synchronize(device)

model.eval()
with torch.inference_mode():
    # Warm-up một số lần; dùng cùng shape với workload thực.
    for _ in range(5):
        _ = model(x)

if device.type == "cuda":
    torch.cuda.synchronize(device)

start = time.perf_counter()
num_batches = 20
with torch.inference_mode():
    for _ in range(num_batches):
        _ = model(x)

if device.type == "cuda":
    torch.cuda.synchronize(device)

elapsed = time.perf_counter() - start
samples_per_second = num_batches * x.shape[0] / elapsed
print("Elapsed seconds:", elapsed)
print("Forward samples/second:", samples_per_second)
```

Đoạn mã chỉ đo **forward trên tensor đã có sẵn**, không tính DataLoader, backward, optimizer hoặc transfer CPU→GPU. Khi cần throughput training end-to-end, đo vòng lặp hoàn chỉnh với dữ liệu thực. Với tác vụ có độ dài biến thiên, báo thêm token/s, frame/s, node/s hoặc đơn vị nghiệp vụ phù hợp.

### 8.2. Đo peak memory CUDA

```python
if device.type == "cuda":
    torch.cuda.synchronize(device)
    torch.cuda.reset_peak_memory_stats(device)

    # Thực hiện workload đại diện: forward, loss, backward,
    # optimizer step hoặc inference tùy mục tiêu đo.
    model.train()
    optimizer.zero_grad(set_to_none=True)
    logits = model(x)
    loss = F.cross_entropy(logits, y)
    loss.backward()
    optimizer.step()
    torch.cuda.synchronize(device)

    peak_allocated = torch.cuda.max_memory_allocated(device)
    reserved = torch.cuda.memory_reserved(device)
    print("Peak allocated MiB:", peak_allocated / (1024 ** 2))
    print("Reserved MiB:", reserved / (1024 ** 2))
```

max_memory_allocated là peak bộ nhớ tensor do allocator PyTorch theo dõi; memory_reserved bao gồm vùng allocator giữ lại. Cả hai không nhất thiết bằng tổng VRAM hiển thị trong công cụ hệ điều hành/driver. Để so sánh công bằng, dùng cùng điểm reset, workload, batch size, precision, trạng thái optimizer và warm-up.

### 8.3. Đo training step chứ không chỉ forward

Một mô hình có forward nhanh nhưng backward hoặc optimizer step chậm vẫn có thể không đáp ứng ngân sách. Short benchmark cần tính:

\[
T_{\mathrm{step}}
=T_{\mathrm{data}}+T_{\mathrm{transfer}}
+T_{\mathrm{forward}}+T_{\mathrm{loss}}
+T_{\mathrm{backward}}+T_{\mathrm{optimizer}}
+T_{\mathrm{sync/overhead}}.
\]

Đây là cách phân rã khái niệm; một số thành phần có thể chồng lấp khi dùng prefetch/asynchronous transfer. Cần nói rõ số đo là **device-only**, **training loop** hay **end-to-end**.

Từ thời gian đo, ước lượng thời gian dự kiến:

\[
\boxed{T_{\mathrm{run}}\approx
U_{\mathrm{total}}\cdot\bar T_{\mathrm{update}}
+T_{\mathrm{validation}}+T_{\mathrm{checkpoint}}+T_{\mathrm{startup}}.}
\]

Ước lượng này chưa bao gồm mọi biến động I/O, job scheduling, lỗi thiết bị hoặc thời gian chờ tài nguyên. Nên thêm **biên dự phòng** và đo lại sau khi tăng batch, sequence length, resolution, số worker hoặc số GPU.

### 8.4. Kiểm tra memory leak và tăng bộ nhớ theo thời gian

Theo dõi allocated/reserved qua nhiều batch. Nếu allocated tăng đều dù shape và workload không đổi, kiểm tra:

- Lưu tensor có graph vào list (ví dụ losses.append(loss) thay vì loss.item()).
- Giữ output/activation không cần thiết.
- Quên zero_grad hoặc giữ gradient cũ ngoài ý muốn.
- Cache dữ liệu hoặc embedding không có giới hạn.
- Mỗi batch tạo một object/module/optimizer mới.
- Validation không dùng inference_mode() hoặc no_grad().

empty_cache() không giải phóng tensor vẫn còn tham chiếu; nó chỉ trả một phần cache không được sử dụng cho allocator/driver. Không dùng lệnh này như cách chữa memory leak.

## 9. Kiểm tra theo loại dữ liệu

Một smoke test chung không thể kiểm tra hết hợp đồng dữ liệu chuyên biệt. Bổ sung các xác nhận sau trước khi chạy dài:

| Miền | Kiểm tra nhanh cần có | Cảnh báo đặc thù |
| --- | --- | --- |
| **Ảnh** | Shape \([B,C,H,W]\), channel order, range pixel, dtype, label mapping, decode mẫu đầu/cuối | Crop từ cùng ảnh gốc không lọt nhiều split; augmentation không xóa vật thể/đổi nhãn |
| **Âm thanh** | Sample rate, số kênh, độ dài, waveform range, spectrogram shape, padding/mask | Không trộn sample rate; đoạn cùng bản ghi/người nói chia đúng; augmentation bảo toàn sự kiện/giọng nói |
| **Văn bản** | Tokenizer version, vocab size, token ID range, attention mask, padding/truncation, nhãn token | Không đổi tokenizer giữa train và inference; không có tài liệu trùng hoặc câu trả lời leakage |
| **Chuỗi thời gian** | Thứ tự timestamp, tần suất lấy mẫu, missing values, feature window, target horizon | Không dùng tương lai; split theo thời gian; cửa sổ chồng lặp không làm rò rỉ |
| **Đồ thị** | Node/edge index trong miền, dtype index, số nút/cạnh, self-loop, feature shape | Không dùng cạnh/nhãn tương lai; phân biệt inductive và transductive; negative sampling đúng |

### 9.1. Ảnh

Với ảnh, xác nhận:

- Tensor đầu vào đúng thứ tự kênh \([B,C,H,W]\) hay \([B,H,W,C]\) theo mô hình.
- Pixel ở miền \([0,1]\), \([0,255]\) hoặc chuẩn hóa theo encoder đã chọn.
- RGB/BGR, resize, crop và interpolation nhất quán giữa train/validation/inference.
- Batch cuối, ảnh grayscale và ảnh có kích thước bất thường được xử lý đúng.
- Nếu dùng pretrained model, preprocessing đúng với trọng số nguồn.

Một batch có shape hợp lệ vẫn có thể chứa ảnh đen, ảnh lỗi hoặc nhãn không tương ứng. Hiển thị một số mẫu đã transform và đối chiếu nhãn là phép kiểm tra rẻ nhưng có giá trị.

### 9.2. Âm thanh

Kiểm tra sample rate thực tế có đúng với cấu hình resampling, số kênh mono/stereo, độ dài tối thiểu/tối đa, vùng im lặng và clipping. Nếu mô hình nhận log-mel, xác nhận n_fft, hop_length, số mel bins và cách chuẩn hóa. Với batch có độ dài khác nhau, attention mask/padding phải được áp dụng đúng; loss không được tính trên padding ngoài ý muốn.

### 9.3. Văn bản

Kiểm tra tokenizer đúng phiên bản, token đặc biệt, vocab size, token ID không vượt embedding table, attention mask và nhãn ignore index. Xác nhận truncation không cắt mất phần thông tin mục tiêu. Nếu huấn luyện causal language model, kiểm tra shift giữa input và target token; nếu sequence classification, kiểm tra vị trí pooling/CLS và nhãn.

### 9.4. Chuỗi thời gian

Kiểm tra timestamp tăng dần, timezone, tần suất, missing interval, lag/rolling features và chân trời dự báo. Mỗi đặc trưng phải thực sự có sẵn tại thời điểm dự đoán. Chia tập theo thời gian trước khi tạo các cửa sổ có chồng lặp; fit scaler trên train, không dùng thống kê của tương lai.

### 9.5. Đồ thị

Kiểm tra edge_index có dtype và shape theo thư viện, mọi index nằm trong miền node, edge attributes khớp số cạnh và batch graph có batch vector hợp lệ. Với link prediction, xác nhận negative sampling không tạo cạnh đã biết là positive và tuân theo thời điểm quan sát. Với node classification, ghi rõ thông tin graph test có được phép dùng trong giao thức transductive hay không.

## 10. Các lỗi thường gặp và cách xử lý

| Triệu chứng preflight | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Batch đầu không đọc được | Path, permission, decode, collate hoặc worker | Thử num_workers=0, đọc trực tiếp một mẫu |
| Shape logits không khớp nhãn | Sai số lớp, pooling, sequence dimension | In shape từng tầng và hợp đồng output |
| Loss NaN/Inf | Input/loss không hữu hạn, overflow, LR quá cao | Kiểm tra finite trước loss, dtype, logit range, giảm LR có kiểm soát |
| Không có gradient | Graph bị detach, dùng no_grad, loss không phụ thuộc tham số | Kiểm tra requires_grad, grad_fn, context manager |
| Gradient chỉ có ở một nhánh | Nhánh không được dùng hoặc bị detach | Kiểm tra forward path, loss và tham số optimizer |
| Tham số không đổi | LR=0, optimizer không chứa tham số, AMP skip | In param groups, LR, grad norm, scaler |
| Tiny-batch loss không giảm | Nhãn/loss sai, LR không phù hợp, model không đủ khả năng | Kiểm tra từng mẫu, logits, optimizer và chế độ model |
| Validation tốt bất thường | Leakage, duplicate, đánh giá nhầm train | Kiểm tra split, ID nhóm và nguồn dữ liệu |
| Scheduler không đổi LR | Sai unit, sai vị trí gọi, metric không đúng mode | Log LR trước mỗi update và trạng thái scheduler |
| CUDA OOM ở short run | Batch/sequence/resolution quá lớn, graph bị giữ | Giảm workload để chẩn đoán, xem peak allocated |
| Throughput thấp | DataLoader/I/O, transfer, kernel nhỏ, đồng bộ | Profile từng phần, đo end-to-end |
| Resume cho kết quả khác | Thiếu optimizer/scheduler/RNG/sampler state | Kiểm tra checkpoint và LR sau load |
| Test metric thay đổi qua mỗi lần thử | Test bị dùng để tuning hoặc metric không cố định | Khóa test; mọi lựa chọn dùng validation |

Khi thất bại, không nên tăng batch hoặc chạy dài để “xem có tự ổn không”. Trước tiên tái hiện lỗi bằng **batch nhỏ nhất có thể**, lưu input/config gây lỗi và sửa đúng nguyên nhân.

## 11. Thiết kế go/no-go trước thực nghiệm dài

### 11.1. Cổng chấp nhận đề xuất

| Cổng | Điều kiện GO tối thiểu | Khi nào phải NO-GO |
| --- | --- | --- |
| Cấu hình | Device, batch, LR, optimizer, scheduler và số update hợp lệ | Giá trị thiếu/mâu thuẫn hoặc scheduler sai đơn vị |
| Dữ liệu | Schema, nhãn, split, preprocessing và sample audit đạt | Leakage, mapping sai, mẫu hỏng chưa xử lý |
| Single batch | Forward/loss/backward chạy; tensor và gradient hữu hạn | NaN/Inf, không có gradient ở nhánh cần học |
| Optimizer | Tham số kỳ vọng cập nhật và LR đúng | Optimizer không quản lý tham số, LR bằng 0 ngoài ý muốn |
| Tiny-batch | Có xu hướng giảm loss trong cấu hình diagnostic phù hợp | Loss không thay đổi/tăng bất thường chưa giải thích |
| Short run | Nhiều batch chạy liên tục, validation và logging đúng | Treo, OOM, metric sai, scheduler/checkpoint lỗi |
| Checkpoint | Save/load và output tương đương trong tolerance | Không ghi/nạp lại được hoặc thiếu state cần resume |
| Tài nguyên | Peak memory, throughput và thời gian dự kiến trong ngân sách | OOM, dung lượng đĩa thiếu, thời gian vượt giới hạn |
| Đánh giá | Metric chính, checkpoint rule và test protocol đã khóa | Dùng test để chọn cấu hình hoặc split không hợp lệ |

Không phải mọi cổng đều cần một ngưỡng số giống nhau. Ví dụ, tiny-batch overfit là kiểm tra chẩn đoán cho nhiều mô hình supervised, nhưng có thể không phù hợp nguyên trạng với self-supervised, contrastive, reinforcement learning hoặc mô hình sinh. Khi không áp dụng, ghi **N/A cùng lý do**, thay vì bỏ qua không giải thích.

### 11.2. Mẫu biên bản preflight

| Mục | Kết quả | Bằng chứng cần lưu |
| --- | --- | --- |
| Run ID / config ID | PASS / FAIL | Config đã resolve, commit/version |
| Data/schema/split | PASS / FAIL | Số mẫu, shape, class distribution, split summary |
| Forward/loss/backward | PASS / FAIL | Loss đầu, logits shape, finite checks |
| Gradient/update | PASS / FAIL | Grad norm, param update, optimizer groups |
| Tiny-batch overfit | PASS / FAIL / N/A | Loss đầu/cuối, số bước, chế độ diagnostic |
| Short run | PASS / FAIL | Steps, train/val metrics, lỗi runtime |
| Checkpoint round-trip | PASS / FAIL | Đường dẫn, kích thước, output comparison |
| Resource budget | PASS / FAIL | Samples/s hoặc token/s, peak VRAM, wall time |
| GO decision | GO / NO-GO | Người chịu trách nhiệm, lý do và hành động tiếp |

### 11.3. Quy tắc dừng

**NO-GO** khi có lỗi có thể làm sai kết quả hoặc không thể hoàn tất trong ngân sách, ví dụ:

- Dữ liệu/nhãn/split không hợp lệ hoặc có rò rỉ chưa giải quyết.
- Loss/gradient không hữu hạn hoặc nhánh cần học không nhận gradient.
- Scheduler, optimizer, checkpoint hoặc metric không hoạt động như cấu hình.
- Peak memory vượt giới hạn hoặc throughput không đủ cho tổng ngân sách.
- Test đã bị sử dụng để chọn cấu hình mà chưa có tập đánh giá độc lập mới.

**GO có điều kiện** khi một kiểm tra không áp dụng cho kiến trúc nhưng đã có phương án thay thế được ghi rõ, hoặc short run cho thấy rủi ro còn lại có thể kiểm soát. Ghi các giới hạn đó trong biên bản; không biến GO kỹ thuật thành tuyên bố mô hình đã đạt chất lượng khoa học.

## 12. Bài tập thực hành

### Bài 1 — Phát hiện lỗi shape và nhãn

Một mô hình phân loại trả logits shape \([32,8]\), nhưng nhãn có shape \([32,1]\) và dtype float32, giá trị nằm trong \([0,7]\). Bạn định dùng CrossEntropyLoss. Cần kiểm tra và chuyển đổi gì trước khi huấn luyện?

### Bài 2 — Kiểm tra optimizer update

Một single-batch test cho thấy loss hữu hạn, backward chạy không lỗi nhưng mọi tham số đều giữ nguyên. Nêu ít nhất bốn nguyên nhân cần kiểm tra và một cách xác minh cho mỗi nguyên nhân.

### Bài 3 — Tính optimizer updates

Dataset có \(N=1.030\) mẫu, batch size \(B=64\), drop_last=False, gradient accumulation \(A=4\), cập nhật cả nhóm batch dư và huấn luyện 5 epoch. Hãy tính số minibatch mỗi epoch, optimizer updates mỗi epoch và tổng optimizer updates dự kiến.

### Bài 4 — Nhận biết leakage

Một bài toán phân loại ảnh có 100 ảnh gốc, mỗi ảnh sinh 10 crop. Nhóm sinh crop trước rồi chia ngẫu nhiên các crop thành train/test. Vì sao test score có thể quá lạc quan? Nên thay đổi thứ tự xử lý thế nào?

### Bài 5 — Phân biệt eval và inference mode

Khi validation, nhóm dùng torch.no_grad() nhưng quên gọi model.eval(). Với mô hình có Dropout và BatchNorm, có vấn đề gì? Cách sửa đúng là gì?

### Bài 6 — Đọc số đo tài nguyên

Một lần đo forward-only có throughput 1.000 mẫu/s, nhưng training loop đầy đủ chỉ đạt 120 mẫu/s. Có thể kết luận DataLoader chậm không? Hãy nêu các thành phần cần đo riêng.

### Bài 7 — Quyết định GO/NO-GO

Một short run có train loss giảm, nhưng validation metric luôn bằng 0; checkpoint ghi được nhưng nạp lại cho output khác đáng kể. Có nên chạy thực nghiệm dài không? Những bước điều tra tiếp theo là gì?

### Đáp án và hướng tự đối chiếu

**Bài 1.** Với phân loại đa lớp, logits \([32,8]\) phù hợp 8 lớp. Nhãn cần shape \([32]\), dtype long và giá trị trong \([0,7]\). Nếu \([32,1]\) thực sự là chỉ số lớp, có thể squeeze chiều cuối rồi chuyển long; phải kiểm tra mapping nhãn trước, không chuyển dtype một cách máy móc nếu giá trị thực ra là multi-hot/soft labels.

**Bài 2.** Các nguyên nhân có thể gồm: (1) LR bằng 0 hoặc quá nhỏ — in LR từng param group; (2) optimizer được tạo trước khi thay model/parameter — kiểm tra tham số trong optimizer có cùng object với model; (3) tất cả tham số bị requires_grad=False — kiểm tra trainable parameter count; (4) graph bị detach hoặc loss không phụ thuộc tham số — kiểm tra grad_fn, requires_grad; (5) AMP bỏ qua bước do gradient không hữu hạn — kiểm tra GradScaler và gradient; (6) gradient bằng 0 — in norm và activation. So sánh clone tham số trước/sau một bước.

**Bài 3.** Số minibatch \(M=\lceil1030/64\rceil=\lceil16{,}09375\rceil=17\). Với accumulation 4 và cập nhật cả dư, optimizer updates mỗi epoch \(=\lceil17/4\rceil=5\). Trong 5 epoch có \(5\times5=\boxed{25}\) optimizer updates, giả sử mọi bước đều được thực hiện và không bị AMP skip.

**Bài 4.** Crop từ cùng ảnh gốc có nội dung gần trùng lọt vào cả train/test, khiến mô hình thấy gần như cùng đối tượng khi đánh giá. Cần chia theo **ảnh gốc/đối tượng/sản phẩm** trước, rồi chỉ sinh crop/augmentation cho phần train; test giữ ảnh độc lập theo giao thức triển khai.

**Bài 5.** no_grad() chỉ tắt ghi graph gradient; nó không chuyển module sang eval. Dropout vẫn lấy mask ngẫu nhiên, BatchNorm vẫn dùng batch statistics và có thể cập nhật running statistics từ validation. Cần gọi model.eval() trước validation và dùng torch.inference_mode() hoặc torch.no_grad() trong vòng lặp.

**Bài 6.** Không thể kết luận DataLoader chậm vì forward-only bỏ qua backward, loss, optimizer, transfer và đồng bộ. Cần đo riêng data wait/decode, host-to-device transfer, forward, loss, backward, optimizer, synchronization và tổng end-to-end; giữ shape, batch, precision, warm-up và thiết bị nhất quán.

**Bài 7.** **NO-GO.** Validation metric bằng 0 cần kiểm tra mapping nhãn, metric implementation, split và dự đoán. Checkpoint load cho output khác cần kiểm tra kiến trúc, state_dict/buffers, chế độ train/eval, preprocessing, dtype/device và tolerance. Chạy lại round-trip trên cùng input cố định; chỉ khi metric và checkpoint được xác minh mới xem xét short run tiếp.

## 13. Checklist cuối trước khi chạy thực nghiệm dài

### Cấu hình và dữ liệu

- [ ] Cấu hình đã resolve, run ID/seed/phiên bản code và dữ liệu được ghi lại.
- [ ] Device, precision, batch size, gradient accumulation và optimizer groups đúng.
- [ ] Input/target shape, dtype, miền giá trị và nhãn được xác minh.
- [ ] Train/validation/test chia theo đơn vị độc lập; không có leakage đã biết.
- [ ] Thống kê preprocessing chỉ fit trên train; augmentation chỉ áp dụng đúng tập.

### Huấn luyện và đánh giá

- [ ] Một batch chạy được forward, loss, backward và optimizer step.
- [ ] Loss, logits và gradient hữu hạn; tham số kỳ vọng nhận cập nhật.
- [ ] Tiny-batch diagnostic đạt yêu cầu hoặc được ghi N/A có lý do.
- [ ] Short run nhiều batch hoạt động, metric được tính đúng và validation ở eval mode.
- [ ] Scheduler chạy đúng đơn vị; số optimizer updates khớp cấu hình.
- [ ] Checkpoint save/load round-trip cho đầu ra tương đương.

### Tài nguyên và quyết định

- [ ] Throughput đo bằng workload đại diện, có warm-up và đồng bộ phù hợp.
- [ ] Peak memory, thời gian dự kiến và dung lượng lưu trữ nằm trong ngân sách.
- [ ] Logging và resume đủ thông tin để tiếp tục run.
- [ ] Primary metric, checkpoint selection và quy tắc test đã được khóa.
- [ ] Quyết định GO/NO-GO và các rủi ro còn lại được ghi lại.

**Ghi nhớ:** Một vòng kiểm tra nhanh hiệu quả đi từ **cấu hình → dữ liệu → một batch → tiny-batch → short run → checkpoint → tài nguyên → quyết định GO/NO-GO**. Mỗi bước xác nhận một loại rủi ro khác nhau. Chỉ khi pipeline chạy đúng, kết quả đo đáng tin và ngân sách khả thi mới nên đầu tư vào thực nghiệm dài, nhiều seed và so sánh kiến trúc/phương pháp trên dữ liệu đánh giá độc lập.
