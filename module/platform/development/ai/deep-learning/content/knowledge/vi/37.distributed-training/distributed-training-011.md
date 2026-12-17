# Kiểm soát sai khác kết quả giữa một thiết bị với nhiều thiết bị

Trong **AI_DEEP_LEARNING**, huấn luyện phân tán (*distributed training*) cho phép chia công việc huấn luyện mạng nơ-ron lên nhiều GPU hoặc nhiều máy. Cách phổ biến là **Distributed Data Parallel (DDP)**: mỗi thiết bị giữ một bản sao mô hình, xử lý một phần minibatch, tính gradient cục bộ rồi đồng bộ gradient để cập nhật cùng một bộ tham số.

Về lý thuyết, nếu một GPU và nhiều GPU xử lý cùng một global batch, dùng cùng tham số, cùng loss và cùng phép cập nhật, gradient trung bình có thể tương đương. Trong thực tế, kết quả thường sai khác do cách chia batch, loss reduction, BatchNorm, random number generator, thứ tự phép cộng floating-point, mixed precision, gradient accumulation và lịch cập nhật optimizer.

Mục tiêu của bài học là xác định điều kiện tương đương, nhận diện nguồn sai khác có thể dự đoán, thiết kế phép so sánh công bằng và phân biệt sai khác số học nhỏ với lỗi làm thay đổi semantics của quá trình huấn luyện.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích data parallelism và cách DDP đồng bộ gradient.
2. Phân biệt global batch size, per-device batch size và effective batch size.
3. Suy ra khi nào gradient DDP tương đương gradient trên một thiết bị.
4. Điều chỉnh loss khi các rank có số lượng mẫu khác nhau.
5. Giải thích tác động của gradient accumulation và số lần optimizer step.
6. Phân tích sai khác do BatchNorm, dropout, augmentation và distributed sampler.
7. Nhận diện sai khác do floating-point, TF32, FP16/BF16 và thứ tự all-reduce.
8. Tổng hợp loss/accuracy đúng theo số mẫu trên nhiều rank.
9. Thiết kế phép kiểm tra gradient, parameter update và checkpoint.
10. Xây dựng quy trình tái lập và debug sai khác giữa một GPU với nhiều GPU.

## 1. Data parallelism và DDP

### 1.1. Một thiết bị

Với một thiết bị, mô hình xử lý minibatch gồm \(B\) mẫu:

\[
\mathcal{B}=\{(x_i,y_i)\}_{i=1}^{B}.
\]

Nếu loss là trung bình theo mẫu:

\[
L(\theta;\mathcal{B})
=\frac{1}{B}\sum_{i=1}^{B}\ell_i(\theta),
\]

gradient dùng để cập nhật tham số là:

\[
g(\theta)=\nabla_\theta L
=\frac{1}{B}\sum_{i=1}^{B}\nabla_\theta\ell_i(\theta).
\]

### 1.2. Nhiều thiết bị với DDP

Giả sử có \(W\) rank, thường mỗi rank tương ứng một GPU. Mỗi rank giữ bản sao tham số \(\theta\), nhận một phần dữ liệu và tính gradient cục bộ. DDP mặc định đồng bộ gradient bằng all-reduce và lấy trung bình qua các rank trước khi optimizer cập nhật tham số.

```mermaid
flowchart TD
    A["Global batch B"] --> B["Chia dữ liệu cho W rank"]
    B --> C1["Rank 0 / GPU 0"]
    B --> C2["Rank 1 / GPU 1"]
    B --> C3["..."]
    B --> C4["Rank W-1"]
    C1 --> D["Forward + local loss + backward"]
    C2 --> D
    C3 --> D
    C4 --> D
    D --> E["All-reduce gradient"]
    E --> F["Gradient trung bình trên W rank"]
    F --> G["Mỗi rank cập nhật optimizer"]
    G --> H["Các bản sao mô hình tiếp tục đồng bộ"]
```

Trong DDP chuẩn, mỗi rank phải có cùng cấu trúc mô hình và thứ tự đăng ký tham số tương ứng. Mỗi rank thực hiện optimizer step trên gradient đã đồng bộ, do đó các bản sao tham số tiếp tục giống nhau nếu trạng thái optimizer và lịch cập nhật cũng giống nhau.

### 1.3. Data parallelism khác model parallelism

Data parallelism nhân bản mô hình và chia dữ liệu. Model parallelism chia các phần của mô hình lên nhiều thiết bị. Bài này tập trung vào data parallelism kiểu DDP, vì đây là thiết lập thường được dùng để so sánh huấn luyện một GPU với nhiều GPU.

## 2. Global batch và per-device batch

### 2.1. Các khái niệm

- **Per-device batch size** \(b\): số mẫu mỗi rank xử lý trong một forward/backward.
- **World size** \(W\): số rank tham gia.
- **Global batch size** \(B\): tổng số mẫu đóng góp vào một optimizer update.
- **Gradient accumulation steps** \(K\): số microbatch được tích lũy trước một optimizer update.

Nếu mỗi rank dùng batch \(b\), có \(W\) rank và tích lũy \(K\) microbatch:

\[
B_{\mathrm{effective}}=W\times b\times K.
\]

### 2.2. Hai cách so sánh thường bị nhầm

| Thiết lập | Một GPU | Bốn GPU | Ý nghĩa |
|---|---:|---:|---|
| Giữ global batch | 128 mẫu/update | 32 mẫu/GPU, tổng 128 | So sánh gần tương đương về batch |
| Giữ per-device batch | 128 mẫu/update | 128 mẫu/GPU, tổng 512 | Global batch tăng gấp bốn |

Nếu tăng số GPU nhưng vẫn giữ batch trên mỗi GPU, global batch tăng. Số optimizer updates trong một epoch giảm, gradient noise thay đổi và có thể cần điều chỉnh learning rate hoặc warmup. Kết quả khác nhau trong trường hợp này không chứng minh DDP làm sai gradient; hai thí nghiệm đang tối ưu với batch semantics khác nhau.

### 2.3. So sánh công bằng

Muốn kiểm tra sai khác do triển khai phân tán, trước hết hãy giữ cố định:

- Global batch size.
- Tập mẫu trong từng optimizer update.
- Thứ tự optimizer updates.
- Model initialization và optimizer state.
- Loss definition và reduction.
- Số optimizer steps.
- Precision và các thành phần stochastic nếu cần so sánh chặt.

Sau khi xác nhận phép so sánh tương đương, mới thử nghiệm tăng global batch để đo lợi ích throughput và tác động lên hội tụ.

## 3. Khi nào gradient DDP tương đương gradient một thiết bị?

### 3.1. Trường hợp các rank có batch bằng nhau

Chia global batch thành \(W\) local batches, mỗi rank có \(b=B/W\) mẫu. Loss trung bình trên rank \(r\):

\[
L_r(\theta)=\frac{1}{b}
\sum_{i\in\mathcal{B}_r}\ell_i(\theta).
\]

DDP lấy trung bình gradient cục bộ:

\[
g_{\mathrm{DDP}}
=\frac{1}{W}\sum_{r=1}^{W}\nabla_\theta L_r.
\]

Thay định nghĩa \(L_r\):

\[
\begin{aligned}
g_{\mathrm{DDP}}
&=\frac{1}{W}\sum_{r=1}^{W}
\frac{1}{b}\sum_{i\in\mathcal{B}_r}
\nabla_\theta\ell_i\\
&=\frac{1}{Wb}\sum_{i=1}^{B}\nabla_\theta\ell_i\\
&=\frac{1}{B}\sum_{i=1}^{B}\nabla_\theta\ell_i\\
&=g_{\mathrm{single}}.
\end{aligned}
\]

Vì \(B=Wb\), gradient trung bình lý tưởng của DDP bằng gradient trung bình trên global batch một thiết bị.

### 3.2. Các giả định của phép tương đương

Kết quả trên dựa vào những giả định quan trọng:

1. Mỗi rank bắt đầu từ cùng tham số.
2. Các rank xử lý đúng các phần của cùng một global batch.
3. Loss là trung bình theo mẫu và mỗi mẫu có trọng số như nhau.
4. Mỗi rank có cùng số mẫu.
5. Forward của một mẫu không phụ thuộc những mẫu khác trong batch.
6. Gradient được đồng bộ bằng phép trung bình mặc định của DDP; custom communication hook có thể thay đổi semantics hoặc scale reduction.
7. Chưa có khác biệt do stochastic layers, data augmentation hoặc precision.

Trong thực tế, phép cộng floating-point không kết hợp hoàn toàn, vì vậy kết quả có thể gần tương đương nhưng không giống từng bit.

## 4. Loss reduction và local batch không bằng nhau

### 4.1. Vì sao local mean có thể sai?

Nếu local batch size khác nhau, DDP vẫn trung bình gradient của các rank theo trọng số bằng nhau. Khi mỗi rank tính local mean, rank có ít mẫu sẽ có trọng số ngang rank có nhiều mẫu.

Ví dụ, rank 0 có 8 mẫu và rank 1 có 4 mẫu. Trung bình của hai local means:

\[
\frac{1}{2}\left(
\frac{1}{8}\sum_{i\in\mathcal{B}_0}\ell_i
+
\frac{1}{4}\sum_{i\in\mathcal{B}_1}\ell_i
\right)
\]

không bằng global mean trên 12 mẫu, vì mỗi rank được cho trọng số bằng nhau thay vì mỗi mẫu có trọng số bằng nhau.

### 4.2. Trọng số đúng cho local mean

Với local batch size \(b_r\), global batch size \(B=\sum_r b_r\), gradient mong muốn là:

\[
g=\frac{1}{B}\sum_r\sum_{i\in\mathcal{B}_r}
\nabla_\theta\ell_i.
\]

DDP mặc định chia tổng gradient giữa các rank cho \(W\). Vì vậy, nếu mỗi rank tính local mean \(L_r\), hãy scale loss rank đó:

\[
\boxed{
L'_r=\frac{Wb_r}{B}L_r.
}
\]

Khi DDP lấy trung bình gradient của các \(L'_r\), ta thu được global mean gradient. Một cách khác là dùng local loss dạng sum rồi nhân với \(W/B\).

### 4.3. Ví dụ PyTorch với local batch khác nhau

Đoạn code minh họa loss dạng sum và scale theo tổng số mẫu trên toàn bộ rank:

```python
import torch
import torch.distributed as dist
import torch.nn.functional as F

logits = ddp_model(inputs)
local_loss_sum = F.cross_entropy(
    logits, targets, reduction="sum"
)

local_count = torch.tensor(
    [targets.shape[0]], device=targets.device, dtype=torch.float64
)
global_count = local_count.clone()
dist.all_reduce(global_count, op=dist.ReduceOp.SUM)

world_size = dist.get_world_size()
loss = local_loss_sum * (world_size / global_count.item())
loss.backward()
```

Đoạn code giả định DDP dùng gradient averaging mặc định. Mỗi rank dùng số mẫu local của mình trong tử số loss sum, còn mẫu số là tổng số mẫu của toàn group. Không all-reduce loss tensor này thêm lần nữa để tính gradient; DDP đã đồng bộ gradient ở backward.

### 4.4. Các reduction khác

Với segmentation, detection hoặc multi-task learning, số phần tử đóng góp loss có thể khác số ảnh. Cần xác định rõ objective đang lấy trung bình theo ảnh, pixel, token, anchor hay task. Nếu mỗi rank có số pixel/token hợp lệ khác nhau, scale theo số ảnh có thể không tạo global objective mong muốn.

## 5. Gradient accumulation và effective batch

### 5.1. Vì sao cần accumulation?

Khi một global batch lớn không vừa bộ nhớ, có thể chia thành nhiều microbatches rồi cộng gradient trước khi optimizer step. Với \(K\) microbatches có kích thước bằng nhau, loss mean thường được chia cho \(K\):

\[
L_{\mathrm{micro},k}^{scaled}
=\frac{1}{K}L_{\mathrm{micro},k}.
\]

Sau khi backward đủ \(K\) microbatches, gradient tích lũy tương đương gradient mean trên hợp của chúng, theo các giả định về batch-independent forward.

### 5.2. DDP với no_sync

DDP có thể bỏ đồng bộ gradient ở các microbatches đầu, chỉ all-reduce ở microbatch cuối:

```python
from contextlib import nullcontext

optimizer.zero_grad(set_to_none=True)

for micro_step, (inputs, targets) in enumerate(microbatches):
    should_sync = micro_step == len(microbatches) - 1
    sync_context = (
        nullcontext() if should_sync else ddp_model.no_sync()
    )
    with sync_context:
        logits = ddp_model(inputs)
        loss = criterion(logits, targets) / len(microbatches)
        loss.backward()

optimizer.step()
```

Ví dụ giả định các microbatches có cùng số mẫu và loss criterion trả mean. Forward phải nằm bên trong context no_sync như trong đoạn code. Nếu microbatch cuối nhỏ hơn, hoặc accumulation window cuối chỉ có một phần số bước, cần scale theo tổng số mẫu thực tế thay vì luôn chia theo số microbatches dự kiến.

### 5.3. Tương đương không phải lúc nào cũng tuyệt đối

Accumulation tương đương batch lớn khi loss phân tách theo mẫu và forward của mỗi mẫu không phụ thuộc thành phần khác trong batch. BatchNorm local, contrastive loss giữa các mẫu, in-batch negatives, batch-level mining hoặc các phép chuẩn hóa theo batch có thể làm hai cách khác nhau.

### 5.4. Optimizer step là đơn vị cập nhật

Optimizer thường cập nhật momentum, moving averages và weight decay ở mỗi lần step. Nếu một thí nghiệm cập nhật sau mỗi microbatch còn thí nghiệm kia cập nhật sau K microbatches, hai quá trình không tương đương, kể cả khi tổng số mẫu đã đọc giống nhau.

## 6. Optimizer, learning rate và scheduler

### 6.1. Số optimizer updates

Khi giữ dataset và global batch cố định, số updates mỗi epoch có thể được giữ gần như nhau giữa một và nhiều GPU. Khi giữ per-device batch và tăng số GPU, global batch tăng nên updates mỗi epoch giảm.

### 6.2. Learning-rate schedule

Scheduler có thể được định nghĩa theo:

- Optimizer steps.
- Epochs.
- Số mẫu đã xử lý.
- Số token hoặc số đơn vị dữ liệu hợp lệ.

Nếu warmup là 1.000 optimizer steps, hãy giữ nguyên ý nghĩa step khi so sánh. Nếu muốn warmup theo số mẫu, cần quy đổi theo global batch thực tế.

### 6.3. Adam và AdamW

Adam/AdamW duy trì moving averages của gradient và gradient bình phương. Thay đổi batch size làm thay đổi phân phối gradient; thay đổi số updates làm thay đổi số lần các moving averages được cập nhật. Weight decay kiểu decoupled cũng được áp dụng mỗi optimizer step, do đó số bước khác nhau có thể làm tổng mức decay khác nhau.

### 6.4. Gradient clipping

Với DDP, gradient sau backward đã được đồng bộ. Nếu muốn clip global gradient norm tương đương phép huấn luyện một thiết bị, thực hiện clipping sau khi gradient đã all-reduce:

\[
\|\mathbf{g}\|_2=
\sqrt{\sum_p\|\mathbf{g}_p\|_2^2}.
\]

Clip gradient riêng trên từng rank trước all-reduce nói chung không tương đương clip một global gradient sau khi gộp. Nếu dùng gradient accumulation, chỉ clip một lần ngay trước optimizer step, sau khi tích lũy và đồng bộ hoàn tất.

## 7. BatchNorm và các phép toán phụ thuộc batch

### 7.1. BatchNorm cục bộ trong DDP

BatchNorm tính mean và variance theo batch. Trong DDP thông thường, mỗi rank tính batch statistics từ local batch của mình. Điều này khác với một GPU xử lý toàn bộ global batch.

DDP có thể broadcast buffers từ rank 0, gồm running statistics, ở đầu forward theo cấu hình mặc định; điều này không làm local batch statistics trong forward trở thành global batch statistics.

### 7.2. SyncBatchNorm

SyncBatchNorm đồng bộ batch statistics qua các rank trong process group. Nó giúp thống kê gần với việc tính trên global batch hơn, nhưng vẫn có thể có sai khác nhỏ do reduction order, precision và implementation. Cần chuyển model sang SyncBatchNorm trước khi bọc DDP và dùng cùng quy trình trong phép so sánh.

### 7.3. GroupNorm và LayerNorm

GroupNorm và LayerNorm không dùng batch statistics theo cách BatchNorm làm, nên ít phụ thuộc kích thước local batch hơn. Tuy nhiên, đổi normalization layer là đổi kiến trúc/hành vi mô hình; không nên âm thầm thay layer chỉ để làm hai thí nghiệm giống nhau.

### 7.4. Các phép toán phụ thuộc batch khác

Những thành phần sau có thể làm gradient khác giữa microbatch và global batch:

- Contrastive learning dùng in-batch negatives.
- Batch-hard mining hoặc batch-level sampling.
- Loss chuẩn hóa theo tổng số positive/negative trong batch.
- MixUp/CutMix nếu pairing thay đổi theo local batch.
- Các layer hoặc custom operation tính statistics trên batch dimension.

Khi có những thành phần này, cần định nghĩa rõ objective toàn cục và cách phân phối thông tin giữa các rank.

## 8. Randomness: seed, dropout và data augmentation

### 8.1. Nhiều nguồn ngẫu nhiên

Sai khác giữa một và nhiều GPU có thể đến từ:

- Tham số khởi tạo.
- Thứ tự shuffle dữ liệu.
- Random crop, flip, color jitter và các augmentation.
- Dropout và stochastic depth.
- Sampling negatives hoặc replay buffer.
- Random operations trong model và optimizer.

### 8.2. Seed không đủ để bảo đảm cùng trajectory

Đặt cùng một seed trên một GPU và nhiều GPU không tự bảo đảm mỗi mẫu nhận cùng augmentation hoặc dropout mask. Việc chia dữ liệu, thứ tự gọi random generator và số lần gọi random khác nhau theo world size.

Để so sánh chặt:

- Dùng cùng checkpoint khởi tạo.
- Lưu danh sách sample IDs cho từng optimizer update.
- Có thể tiền sinh augmentation parameters theo sample ID.
- Ghi seed riêng theo rank và worker.
- Nếu cần so sánh từng bước, kiểm soát cả dropout/stochastic masks hoặc tắt stochastic layers trong phép kiểm tra gradient ban đầu.

### 8.3. DistributedSampler

Với PyTorch DistributedSampler, mỗi rank nhận một phần chỉ số dữ liệu. Khi shuffle theo epoch, phải gọi sampler.set_epoch(epoch) trên mọi rank để thứ tự shuffle thay đổi có kiểm soát và nhất quán giữa các rank.

```python
from torch.utils.data.distributed import DistributedSampler

sampler = DistributedSampler(
    train_dataset,
    num_replicas=world_size,
    rank=rank,
    shuffle=True,
    drop_last=True,
)

for epoch in range(num_epochs):
    sampler.set_epoch(epoch)
    for batch in DataLoader(
        train_dataset,
        batch_size=per_device_batch,
        sampler=sampler,
        drop_last=True,
    ):
        train_step(batch)
```

Có hai tham số drop_last ở hai tầng khác nhau:

- DistributedSampler.drop_last quyết định xử lý phần chỉ số dữ liệu không chia đều được cho các rank.
- DataLoader.drop_last quyết định xử lý batch cuối không đủ per-device batch size.

Nếu không làm rõ hai tầng này, số mẫu thực sự được dùng mỗi epoch có thể khác giữa thí nghiệm.

## 9. Floating-point và thứ tự reduction

### 9.1. Phép cộng floating-point không kết hợp hoàn toàn

Trong số học thực, \((a+b)+c=a+(b+c)\). Với floating-point, phép làm tròn sau mỗi phép cộng có thể khiến:

\[
\operatorname{fl}(\operatorname{fl}(a+b)+c)
\ne
\operatorname{fl}(a+\operatorname{fl}(b+c)).
\]

Một GPU cộng gradient theo thứ tự này; all-reduce trên nhiều GPU có thể dùng cây reduction hoặc thứ tự khác. Vì vậy, gradient có thể sai khác vài chữ số cuối dù objective toán học giống nhau.

### 9.2. Precision modes

- FP32 là baseline thường dùng để so sánh số học.
- TF32 có thể tăng tốc một số phép toán trên GPU tương thích, với độ chính xác khác FP32 đầy đủ.
- FP16 có dynamic loss scaling để giảm underflow.
- BF16 có exponent range rộng hơn FP16 nhưng mantissa ngắn hơn.

Nếu một thí nghiệm dùng FP32 còn thí nghiệm kia dùng AMP, sai khác không chỉ đến từ số GPU. Hãy so sánh cùng precision trước, sau đó mới đo riêng tác động của AMP.

### 9.3. Fused kernels và optimizer implementations

Fused optimizer, fused attention, kernel khác nhau hoặc compiler flags có thể thay đổi thứ tự phép toán và rounding. Một thay đổi nhỏ ở gradient có thể tích lũy qua nhiều bước huấn luyện.

### 9.4. Sai khác nhỏ có thể tăng dần

Deep networks có dynamics phi tuyến. Hai lần chạy có gradient gần nhau ở bước đầu có thể dần tách xa sau nhiều optimizer updates, nhất là khi có momentum, adaptive optimizers, stochastic augmentation hoặc batch statistics. Không nên chỉ so sánh loss cuối; hãy kiểm tra gradient và parameter delta ở những bước đầu.

## 10. Mixed precision và loss scaling

### 10.1. FP16 autocast và GradScaler

Trong FP16 training, loss scaling nhân loss trước backward để tránh gradient quá nhỏ bị underflow. Trước optimizer step, gradient được unscale rồi mới clipping và cập nhật.

### 10.2. Quy tắc khi so sánh

- Dùng cùng autocast dtype trên mọi rank.
- Dùng scaler được khởi tạo và cập nhật nhất quán.
- Unscale trước khi clip gradient.
- Theo dõi overflow/underflow và số lần optimizer step bị skip.
- Ghi lại scaler state trong checkpoint.

Nếu scaler hoặc số bước bị skip khác nhau giữa các rank, trạng thái optimizer có thể lệch. Trong DDP, mọi rank phải đi theo cùng nhánh cập nhật và giữ trạng thái scaler nhất quán; cần kiểm tra khi có overflow.

### 10.3. Thứ tự unscale và clipping

Với GradScaler:

```python
with torch.autocast(device_type="cuda", dtype=torch.float16):
    logits = ddp_model(inputs)
    loss = criterion(logits, targets)

scaler.scale(loss).backward()
scaler.unscale_(optimizer)
torch.nn.utils.clip_grad_norm_(ddp_model.parameters(), max_norm=1.0)
scaler.step(optimizer)
scaler.update()
```

Đoạn code giả định gradient đã được đồng bộ qua DDP ở backward. Không clip scaled gradients vì ngưỡng clipping khi đó không còn ở cùng scale với gradient thật.

## 11. Tổng hợp loss và metrics trên nhiều rank

### 11.1. Không lấy trung bình các rank means một cách mù quáng

Nếu mỗi rank có số mẫu khác nhau, trung bình các local accuracies không bằng accuracy toàn tập. Cần cộng số dự đoán đúng và tổng số mẫu:

\[
\operatorname{Accuracy}
=\frac{\sum_r correct_r}{\sum_r count_r}.
\]

### 11.2. Ví dụ all-reduce metric

```python
import torch
import torch.distributed as dist

local_correct = (predictions == targets).sum().to(torch.float64)
local_count = torch.tensor(
    [targets.numel()], device=targets.device, dtype=torch.float64
)
stats = torch.stack([local_correct, local_count.squeeze(0)])
dist.all_reduce(stats, op=dist.ReduceOp.SUM)

global_accuracy = (stats[0] / stats[1]).item()
```

Với loss mean theo mẫu, tương tự hãy all-reduce tổng loss và số mẫu rồi chia sau cùng. Nếu loss có weighting, mask hoặc số token hợp lệ, mẫu số phải là đúng quantity được dùng trong objective.

### 11.3. Validation sampler và mẫu trùng

DistributedSampler có thể pad index để mọi rank có cùng số mẫu. Trong validation, điều này có thể làm một số sample được đánh giá lặp lại. Để tính metric chính xác, dùng sampler không pad, hoặc lưu sample IDs và loại duplicate khi tổng hợp. Chỉ rank 0 ghi kết quả sau khi đã tổng hợp global statistics.

## 12. Checkpoint và tái lập quá trình huấn luyện

### 12.1. Những trạng thái cần lưu

Một checkpoint có thể cần:

- Model state dict.
- Optimizer state dict.
- Scheduler state dict.
- GradScaler state dict nếu dùng AMP.
- Epoch và global optimizer step.
- RNG states của Python, NumPy, CPU và từng CUDA device.
- Sampler epoch hoặc trạng thái sampler cần thiết.
- Cấu hình world size, global batch, per-device batch và accumulation.
- Phiên bản code, dữ liệu, preprocessing và precision mode.

### 12.2. Lưu checkpoint trong DDP

Thông thường rank 0 ghi checkpoint để tránh nhiều rank ghi đè cùng file. Trước khi tiếp tục, các rank cần khôi phục model/optimizer state nhất quán. Nếu cần resume chính xác trajectory, phải lưu và khôi phục RNG/sampler state phù hợp cho từng rank; chỉ lưu model weights không đủ.

### 12.3. Thay đổi world size khi resume

Resume với world size khác có thể thay đổi cách chia dữ liệu, effective batch, số updates và RNG streams. Đây là một lần tiếp tục huấn luyện với điều kiện mới; không nên kỳ vọng trajectory giống bitwise với lần chạy trước.

## 13. Quy trình debug sai khác một GPU và nhiều GPU

Nên kiểm tra theo thứ tự từ semantics đến số học để khoanh vùng nguyên nhân:

1. **Khóa cấu hình:** cùng model, dataset version, preprocessing, initialization, loss và optimizer.
2. **Khóa global batch:** xác nhận cùng sample IDs trong một optimizer update.
3. **Dùng FP32:** tạm tắt AMP, TF32 và fused optimizer nếu cần.
4. **Tắt stochasticity:** tạm tắt dropout và augmentation ngẫu nhiên để kiểm tra phép tính.
5. **Kiểm tra forward:** so sánh logits của cùng sample trên một thiết bị và từng rank.
6. **Kiểm tra loss:** so sánh loss sum, loss mean và reduction.
7. **Kiểm tra gradient:** so sánh gradient một thiết bị với gradient DDP sau all-reduce.
8. **Kiểm tra update:** dùng cùng optimizer state, thực hiện một step rồi so parameter deltas.
9. **Kiểm tra normalization:** so local BatchNorm với SyncBatchNorm hoặc các normalization không phụ thuộc batch.
10. **Kiểm tra sampler:** xác nhận không trùng/mất mẫu ngoài ý muốn và gọi set_epoch đúng.
11. **Kiểm tra scheduler và accumulation:** cùng số optimizer steps, warmup và clipping.
12. **Bật lại từng yếu tố:** lần lượt AMP, augmentation, dropout, fused kernels và tăng số rank.

### 13.1. Các chỉ số so sánh gradient

Với gradient tham chiếu \(g_s\) và gradient DDP \(g_d\):

\[
E_{\mathrm{rel}}=
\frac{\|g_d-g_s\|_2}
{\|g_s\|_2+\varepsilon}.
\]

Có thể ghi thêm:

- Maximum absolute difference.
- Cosine similarity giữa hai gradient vector.
- Norm của từng gradient.
- Parameter delta sau optimizer step.
- Loss trước và sau update.

Có thể dùng helper sau để so sánh hai model đã backward trên cùng global batch. Model tham chiếu chạy trên một thiết bị; model DDP được đọc gradient sau all-reduce:

```python
import torch
import torch.nn.functional as F

def flatten_gradients(model):
    parts = [
        parameter.grad.detach().float().reshape(-1).cpu()
        for parameter in model.parameters()
        if parameter.requires_grad and parameter.grad is not None
    ]
    if not parts:
        raise RuntimeError("No parameter gradients found")
    return torch.cat(parts)

def compare_gradients(single_model, ddp_model):
    reference = flatten_gradients(single_model)
    distributed = flatten_gradients(ddp_model)
    if reference.shape != distributed.shape:
        raise ValueError("Gradient vectors have different shapes")

    relative_error = (
        torch.linalg.vector_norm(distributed - reference)
        / (torch.linalg.vector_norm(reference) + 1e-12)
    )
    cosine = F.cosine_similarity(
        distributed.unsqueeze(0), reference.unsqueeze(0), dim=1
    ).item()
    max_abs_error = (distributed - reference).abs().max().item()
    return {
        "relative_error": relative_error.item(),
        "cosine_similarity": cosine,
        "max_abs_error": max_abs_error,
    }
```

Trước khi gọi helper, cần zero gradients cũ, dùng cùng initialization và cùng sample IDs, rồi backward đúng một lần trên mỗi model. Không gọi all-reduce thêm cho gradient DDP vì DDP đã đồng bộ chúng. Nếu có tham số unused, hãy bảo đảm hai model có cùng tập gradient được so sánh.

Không dùng một ngưỡng duy nhất cho mọi model và precision. Chọn tolerance dựa trên dtype, scale, thiết bị và yêu cầu của bài toán; so sánh FP32 trước để cô lập sai khác semantics.

### 13.2. Bảng chẩn đoán nhanh

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| Gradient lệch lớn ngay bước đầu | Loss reduction hoặc batch không giống | Sample IDs, local batch sizes, loss scaling |
| Forward output đã khác | BatchNorm, dropout hoặc input preprocessing | Eval mode, normalization, tensor inputs |
| Gradient gần nhau nhưng parameter update khác | Optimizer state, clipping hoặc weight decay | Optimizer state và thứ tự step |
| Loss/accuracy báo cáo lệch nhưng weights gần nhau | Metric aggregation sai hoặc sample bị pad | Sum/count và sample IDs |
| Sai khác tăng dần theo epoch | RNG, scheduler, batch size hoặc precision | Optimizer steps, RNG, AMP, global batch |
| Chỉ sai khác khi accumulation | Chia loss hoặc no_sync sai | Số microbatches, scaling và sync boundary |

## 14. Reproducibility và deterministic training

### 14.1. Seed và deterministic algorithms

Có thể đặt seed và yêu cầu PyTorch dùng deterministic algorithms khi có hỗ trợ:

```python
import random
import numpy as np
import torch

def set_reproducible_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.use_deterministic_algorithms(True)
```

Đoạn code là điểm khởi đầu cho một tiến trình. Trong DDP, cần quy định seed cho từng rank/worker và đảm bảo sampler chia dữ liệu đúng. Một số CUDA operations yêu cầu cấu hình môi trường trước khi khởi tạo CUDA; deterministic mode cũng có thể làm chậm hoặc báo lỗi nếu operation không có implementation deterministic.

### 14.2. Tái lập không đồng nghĩa giống bitwise giữa mọi cấu hình

Determinism thường chỉ có ý nghĩa trong cùng môi trường phần mềm/phần cứng và cùng execution path. Đổi GPU model, CUDA/cuDNN/PyTorch version, world size, collective algorithm hoặc precision có thể làm kết quả khác. Mục tiêu thực tế thường là tái lập trong tolerance xác định và báo cáo đầy đủ cấu hình.

### 14.3. Báo cáo thí nghiệm

Khi công bố so sánh một GPU và nhiều GPU, nên ghi:

- Số GPU, loại GPU và world size.
- Global/per-device batch và accumulation steps.
- Precision, TF32 và GradScaler.
- Normalization layers.
- Optimizer, learning-rate schedule và số updates.
- Sampler, drop_last và seed policy.
- Determinism settings và phiên bản framework.
- Metric aggregation và số mẫu đánh giá.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Giữ per-device batch khi tăng GPU nhưng tưởng global batch không đổi | Objective và số optimizer updates thay đổi | Tính lại effective batch |
| Mỗi rank dùng local mean khi batch size không đều | Rank ít mẫu bị cho trọng số quá lớn | Scale theo \(Wb_r/B\) hoặc local sum × \(W/B\) |
| Chia loss sai khi accumulation | Gradient lớn/nhỏ hơn mong muốn | Scale theo số mẫu thực tế trong accumulation window |
| Optimizer step mỗi microbatch | Momentum/Adam state khác với batch lớn | Chỉ step sau khi tích lũy đủ |
| BatchNorm local bị coi như global BatchNorm | Forward statistics và running stats khác | Dùng SyncBatchNorm hoặc kiểm soát normalization |
| Quên sampler.set_epoch | Thứ tự shuffle lặp hoặc không đúng dự kiến | Gọi trên mọi rank mỗi epoch |
| Không phân biệt hai drop_last | Mất mẫu hoặc số bước khác dự kiến | Kiểm tra sampler và DataLoader riêng |
| Clip gradient trước all-reduce | Kết quả không tương đương global norm clipping | Clip sau backward/all-reduce |
| Lấy mean của local metric | Rank có ít mẫu được tính trọng số ngang rank nhiều mẫu | All-reduce sum và count |
| Validation sampler pad làm trùng mẫu | Metric validation bị lệch | Deduplicate theo sample ID hoặc sampler không pad |
| Cùng seed nhưng kỳ vọng cùng dropout/augmentation | RNG streams thay đổi theo rank và execution | Kiểm soát randomness theo sample/rank |
| So FP32 với AMP rồi quy sai cho DDP | Không cô lập được nguồn sai khác | So cùng precision trước |
| Chỉ lưu model weights | Resume không tái lập optimizer/RNG/sampler | Lưu đầy đủ training state |
| Đòi kết quả bitwise giống nhau giữa phần cứng khác | Kỳ vọng không thực tế do floating-point và kernels | Đặt tolerance và báo cấu hình |

## 16. Bài tập tự luyện

**Câu 1 — Batch size.** Có 8 GPU, mỗi GPU dùng batch 16 và accumulation 2. Effective global batch là bao nhiêu?

**Câu 2 — Gradient DDP.** Vì sao trung bình gradient local mean trên các rank bằng gradient global mean khi mọi rank có cùng số mẫu?

**Câu 3 — Batch không đều.** Có hai rank với batch size lần lượt 8 và 4. Vì sao trung bình hai local means không bằng global mean? Hệ số scale local mean trên mỗi rank là bao nhiêu?

**Câu 4 — Accumulation.** Với 4 microbatches cùng kích thước và loss mean, mỗi microbatch loss cần scale thế nào nếu chỉ optimizer step một lần?

**Câu 5 — BatchNorm.** Vì sao DDP BatchNorm thông thường có thể cho kết quả khác một GPU dù global batch bằng nhau?

**Câu 6 — Sampler.** DistributedSampler.set_epoch(epoch) có vai trò gì? Hai tham số drop_last ở sampler và DataLoader khác nhau thế nào?

**Câu 7 — Floating-point.** Vì sao all-reduce có thể cho gradient khác một GPU vài chữ số cuối dù công thức toán học giống nhau?

**Câu 8 — Clipping.** Nên clip gradient trước hay sau khi DDP đồng bộ? Giải thích.

**Câu 9 — Metrics.** Rank 0 có 90/100 dự đoán đúng, rank 1 có 45/50 đúng. Global accuracy là bao nhiêu? Vì sao phải dùng sum/count?

**Câu 10 — Debug.** Gradient lệch mạnh ngay optimizer step đầu. Hãy nêu thứ tự ba kiểm tra đầu tiên.

### Đáp án tự đối chiếu

1. \(8\times16\times2=256\) mẫu mỗi optimizer update.
2. Vì mỗi local mean có cùng mẫu số \(b\); DDP lấy trung bình qua \(W\) rank, nên tổng gradient được chia cho \(Wb=B\).
3. Local means cho mỗi rank trọng số bằng nhau dù số mẫu khác nhau. Với \(W=2\), hệ số scale local mean là \(Wb_r/B\): rank 0 là \(16/12=4/3\), rank 1 là \(8/12=2/3\).
4. Chia mỗi microbatch mean loss cho 4, rồi cộng gradient trước một optimizer step.
5. Mỗi rank tính batch statistics từ local batch; một GPU tính statistics trên toàn batch. Cần SyncBatchNorm nếu muốn đồng bộ statistics giữa rank.
6. Nó tạo shuffle nhất quán nhưng thay đổi theo epoch. Sampler drop_last xử lý số indices không chia đều cho rank; DataLoader drop_last xử lý batch cuối không đủ kích thước.
7. Floating-point có rounding và phép cộng không kết hợp hoàn toàn; thứ tự reduction khác có thể tạo sai khác nhỏ.
8. Sau khi gradient đã được all-reduce, để clip norm của global gradient; clipping local gradients trước đó không tương đương.
9. \((90+45)/(100+50)=135/150=90\%\). Cần sum/count vì mỗi rank có số mẫu khác nhau.
10. Kiểm tra cùng sample IDs/global batch; kiểm tra loss reduction và scaling; kiểm tra model initialization/forward và normalization trước khi xem optimizer hoặc precision.

## Ghi nhớ

- DDP nhân bản mô hình trên các rank, tính gradient local rồi all-reduce trung bình gradient.
- Với batch bằng nhau và loss mean theo mẫu, gradient DDP lý tưởng bằng gradient global mean trên một thiết bị.
- Effective batch bằng world size × per-device batch × accumulation steps.
- Khi local batch không đều, scale local mean loss theo \(Wb_r/B\) để giữ global sample weighting.
- Gradient accumulation chỉ tương đương batch lớn khi loss và forward phù hợp với việc chia microbatch; BatchNorm và in-batch losses có thể phá vỡ tương đương.
- Optimizer step, scheduler, warmup, weight decay và gradient clipping phải có semantics nhất quán.
- BatchNorm local, RNG streams, sampler, augmentation và dropout là các nguồn sai khác thường gặp.
- All-reduce và kernels khác nhau có thể tạo sai khác floating-point nhỏ; AMP/TF32 cần được so sánh riêng.
- Tổng hợp metric bằng global sum/count, kiểm soát sample trùng trong validation và lưu đủ checkpoint state.
- Debug từ global batch/loss/gradient/parameter update trước, sau đó mới bật lại stochasticity và mixed precision.

Kiểm soát sai khác giữa một thiết bị và nhiều thiết bị bắt đầu bằng việc xác định hai thí nghiệm có thực sự tối ưu cùng một objective trên cùng global batch hay không. Khi semantics đã khớp, sai khác nhỏ do floating-point là điều có thể dự đoán; sai khác lớn thường chỉ ra vấn đề ở loss reduction, normalization, sampler, optimizer state hoặc precision. Trong **AI_DEEP_LEARNING**, quy trình so sánh theo từng tầng giúp tăng tốc huấn luyện mà vẫn giữ được khả năng giải thích và tái lập kết quả.
