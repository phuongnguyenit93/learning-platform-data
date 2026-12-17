# Gradient accumulation, đồng bộ và giới hạn của mô phỏng batch lớn

## 1. Vì sao cần gradient accumulation?

Batch size ảnh hưởng đến độ nhiễu của gradient, tốc độ cập nhật và mức sử dụng phần cứng. Batch lớn có thể tận dụng GPU hiệu quả và giảm số lần cập nhật cho cùng số mẫu, nhưng forward/backward trên batch lớn cần nhiều bộ nhớ cho activations. Khi mô hình lớn hoặc input có độ phân giải/độ dài cao, một GPU có thể không chứa được batch mong muốn.

**Gradient accumulation (tích lũy gradient)** chia một batch logic lớn thành nhiều micro-batches nhỏ. Mô hình tính gradient trên từng micro-batch, cộng dồn vào parameter gradients, rồi chỉ gọi optimizer update sau khi đã xử lý đủ số micro-batches.

Ví dụ, nếu mỗi GPU xử lý 8 mẫu một lần và tích lũy 4 micro-batches, gradient được cập nhật sau khi đã xử lý 32 mẫu trên GPU đó. Nếu có 4 GPU data-parallel, global effective batch là 128 mẫu, với điều kiện mỗi rank có cùng local batch size và các giả định về loss được thỏa mãn.

Gradient accumulation giúp giảm peak activation memory và cho phép chọn effective batch lớn hơn giới hạn micro-batch. Tuy nhiên, nó chỉ mô phỏng batch lớn chính xác trong những điều kiện nhất định. Các phép tính phụ thuộc toàn batch như BatchNorm, contrastive negatives hoặc batch-level mining có thể cho kết quả khác.

Trong chương **Huấn luyện phân tán** của module **AI_DEEP_LEARNING**, bài học này giải thích gradient accumulation, đồng bộ gradient và giới hạn của mô phỏng batch lớn. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Chỉ cập nhật optimizer một lần sau khi đã tích lũy đủ gradient của effective batch. Chia loss đúng theo số mẫu, đồng bộ đúng thời điểm và nhớ rằng batch-dependent layers/losses có thể làm gradient accumulation khác với một forward trên batch lớn.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt global batch, local batch, micro-batch và accumulation steps.
- Tính effective batch size trên một hoặc nhiều GPU.
- Dẫn xuất cách scale loss để tích lũy gradient đúng.
- Xử lý micro-batches có kích thước không đều và cửa sổ tích lũy cuối epoch.
- Giải thích đồng bộ gradient trong DistributedDataParallel (DDP).
- Dùng no_sync() để tránh all-reduce ở các micro-batches chưa phải bước cuối.
- Kết hợp gradient accumulation với automatic mixed precision (AMP).
- Đặt đúng thời điểm cho optimizer step, gradient clipping và scheduler step.
- Nhận diện khác biệt do BatchNorm, contrastive losses, batch mining và stochastic layers.
- Đánh giá trade-off giữa memory, throughput, communication và generalization.

## 2. Thuật ngữ và effective batch size

### 2.1. Các kích thước batch

- **Micro-batch size \(b\):** số mẫu trong một forward/backward pass trên một process/GPU.
- **Accumulation steps \(K\):** số micro-batches được tích lũy trước một optimizer update.
- **World size \(W\):** số process/GPU tham gia data-parallel training.
- **Local effective batch:** số mẫu một rank đóng góp trong một optimizer update, thường là \(bK\).
- **Global effective batch:** tổng số mẫu trên mọi ranks trong một optimizer update.

Nếu các micro-batches có kích thước bằng nhau:

\[
\boxed{B_{\mathrm{global}}=b\times K\times W.}
\]

Ví dụ: \(b=8\), \(K=4\), \(W=4\) thì:

\[
B_{\mathrm{global}}=8\times4\times4=128.
\]

Nếu chỉ có một GPU, \(W=1\), effective batch là \(bK\). Nếu batch cuối hoặc các ranks có số mẫu không đều, phải dùng số mẫu thực tế thay vì chỉ nhân các con số danh nghĩa.

### 2.2. Batch lớn vật lý và batch lớn logic

Batch lớn vật lý đưa tất cả mẫu vào một forward/backward pass. Batch lớn logic dùng nhiều micro-batches nhưng chỉ thực hiện một optimizer update sau khi tích lũy gradient.

Hai cách có thể cho cùng gradient trong trường hợp loss tách được theo từng sample, parameters không thay đổi giữa các micro-batches và không có phép toán phụ thuộc thống kê toàn batch. Trong các trường hợp khác, chúng có thể khác nhau.

### 2.3. Tích lũy gradient khác với tích lũy loss

Gradient accumulation cộng các parameter gradients đã được tính từ từng micro-batch. Không cần giữ tất cả computation graphs cùng lúc; sau mỗi backward, graph của micro-batch đó có thể được giải phóng.

Chỉ cộng các scalar losses để log không làm gradient được tích lũy. Ngược lại, gọi backward() trên loss chưa scale ở từng micro-batch có thể làm gradient lớn gấp \(K\) lần so với mean loss của effective batch.

## 3. Dẫn xuất cách scale loss

### 3.1. Các micro-batches có kích thước bằng nhau

Giả sử một effective batch gồm \(K\) micro-batches, mỗi micro-batch có \(b\) samples. Loss của micro-batch \(k\) là mean loss:

\[
L_k=\frac1b\sum_{i=1}^{b}\ell_{k,i}.
\]

Mean loss của batch logic:

\[
\begin{aligned}
L_{\mathrm{eff}}
&=\frac{1}{Kb}\sum_{k=1}^{K}\sum_{i=1}^{b}\ell_{k,i}\\
&=\frac1K\sum_{k=1}^{K}L_k.
\end{aligned}
\]

Vì gradient là toán tử tuyến tính:

\[
\nabla_\theta L_{\mathrm{eff}}
=\frac1K\sum_{k=1}^{K}\nabla_\theta L_k.
\]

Do đó, với mean loss và micro-batches bằng nhau, có thể gọi backward() trên loss chia cho \(K\) ở mỗi micro-batch rồi gọi optimizer step sau micro-batch thứ \(K\).

### 3.2. Các micro-batches có kích thước không đều

Nếu micro-batch \(k\) có \(n_k\) samples và mean loss \(L_k\), tổng số mẫu:

\[
N=\sum_{k=1}^{K}n_k.
\]

Mean loss chính xác của effective batch:

\[
\boxed{
L_{\mathrm{eff}}
=\sum_{k=1}^{K}\frac{n_k}{N}L_k.
}
\]

Không thể luôn chia mỗi micro-batch loss cho cùng \(K\) nếu kích thước khác nhau. Cách an toàn là dùng loss dạng sum rồi chia cho tổng số samples của toàn cửa sổ tích lũy:

\[
L_{\mathrm{eff}}
=\frac{1}{N}\sum_{k=1}^{K}
\sum_{i=1}^{n_k}\ell_{k,i}.
\]

Điều này cũng xử lý đúng cửa sổ tích lũy cuối epoch có ít hơn \(K\) micro-batches.

### 3.3. Khi loss có trọng số hoặc ignore index

Mẫu số cần khớp với reduction mà loss mong muốn. Ví dụ, CrossEntropyLoss có class weights và reduction mean chuẩn hóa theo tổng class weights của target hợp lệ; token loss có ignore_index cần đếm số tokens không bị bỏ qua. Nếu dùng custom per-sample weights, phải chia cho tổng trọng số tương ứng.

Không nên mặc định số phần tử trong tensor labels luôn là mẫu số đúng. Với segmentation, token prediction hoặc multi-label tasks, đơn vị loss có thể là pixel, token hoặc label entry thay vì sample.

## 4. Khi nào gradient accumulation tương đương batch lớn?

### 4.1. Các điều kiện cần

Accumulation cho gradient tương đương một mean loss trên batch hợp nhất nếu:

1. Cùng một parameter state được dùng trong toàn bộ \(K\) forward/backward passes.
2. Loss là tổng/trung bình của các per-example losses độc lập, hoặc có thể phân rã theo đúng cách đã scale.
3. Không có phép toán làm thay đổi output của một sample theo các samples khác trong batch.
4. Cùng tập samples, cùng labels và cùng sample weights.
5. Optimizer chỉ cập nhật một lần sau toàn bộ accumulation window.
6. Loss normalization được tính theo đúng tổng số samples/elements hợp lệ.

Trong các điều kiện đó, tổng gradient từ micro-batches bằng gradient của batch hợp nhất về mặt toán học, sai khác số học nhỏ có thể đến từ thứ tự phép cộng và floating-point precision.

### 4.2. Cùng gradient không có nghĩa cùng toàn bộ quá trình

Nếu cùng effective batch, optimizer, learning rate và một optimizer update cho mỗi cửa sổ, phần cập nhật parameters có thể tương đương. Nhưng training loop vẫn có thể khác do random number generation, data augmentation, normalization state, scheduler được gọi sai số lần hoặc loss có batch interactions.

Phải so sánh cả quy trình huấn luyện, không chỉ effective batch size được ghi trong config.

## 5. Giới hạn của mô phỏng batch lớn

### 5.1. BatchNorm

BatchNorm tính batch mean và variance trên micro-batch hiện tại (và spatial dimensions tùy layer); running_mean/running_var của layer được cập nhật sau mỗi forward theo statistics đó. Gradient accumulation không tạo ra statistics từ \(Kb\) samples như một batch vật lý lớn.

SyncBatchNorm có thể đồng bộ statistics giữa các ranks trong một micro-step, nhưng không tự tích lũy statistics qua nhiều micro-steps. Khi batch nhỏ, có thể cân nhắc GroupNorm, LayerNorm, freeze BatchNorm statistics hoặc cấu hình normalization phù hợp kiến trúc.

### 5.2. Dropout và stochastic operations

Dropout, stochastic depth và random augmentation tạo khác biệt giữa các lần chạy. Mỗi sample vẫn có thể nhận mask/augmentation ngẫu nhiên riêng, nhưng kết quả không nhất thiết bitwise giống một lần chạy batch lớn do thứ tự random draws và kernel execution khác nhau.

Đây thường là sai khác về stochastic realization; cần dùng nhiều seeds để so sánh thay vì kỳ vọng logits/gradients giống tuyệt đối.

### 5.3. Contrastive learning và in-batch negatives

Với contrastive loss, mỗi sample có thể dùng các samples khác trong batch làm negatives. Nếu chia batch thành nhiều micro-batches, một anchor chỉ nhìn thấy negatives trong micro-batch của nó, trừ khi triển khai cơ chế gather embeddings hoặc memory bank.

Vì vậy, accumulation của gradient không tự tạo ra candidate set lớn hơn cho contrastive objective. Cần phân biệt effective batch để cập nhật optimizer với batch mà loss thực sự dùng để so sánh.

### 5.4. Batch-dependent losses và mining

Các objective dùng pairwise ranking, batch-hard mining, covariance/correlation statistics hoặc batch-level normalization phụ thuộc thành phần của toàn batch. Tính riêng từng micro-batch sẽ thay đổi objective và gradient.

Muốn tái tạo batch lớn, cần tính phần thống kê/embedding liên batch tương ứng hoặc thiết kế loss có thể phân rã. Chỉ chia loss cho \(K\) là chưa đủ.

### 5.5. Optimizer step và learning-rate schedule

Optimizer như SGD momentum hoặc Adam cập nhật state mỗi lần step(). Nếu gọi optimizer step sau từng micro-batch, momentum, Adam moments và weight decay được cập nhật nhiều lần; đó không còn là cùng một effective-batch update.

Scheduler cũng cần đếm optimizer updates thay vì micro-batches nếu mục tiêu là giữ cùng schedule theo số lần cập nhật. Warmup 1.000 optimizer steps không phải 1.000 micro-batches khi accumulation factor lớn hơn 1.

### 5.6. Gradient clipping

Nếu clipping từng micro-batch gradient trước khi cộng, hướng và độ lớn gradient cuối khác với clipping một lần sau khi đã tích lũy. Với global norm clipping, quy trình thông thường là tích lũy toàn bộ gradients, unscale nếu dùng AMP, sau đó clip một lần ngay trước optimizer step.

### 5.7. Batch size và generalization

Gradient accumulation có thể tạo mean gradient của batch logic lớn, nhưng không bảo đảm generalization giống mọi cấu hình batch lớn. Batch size ảnh hưởng gradient noise, learning-rate choices và số updates trên một epoch. Cần tune learning rate, warmup và regularization theo effective batch thực tế.

## 6. Chu kỳ optimizer đúng

Với mỗi accumulation window:

1. Gọi optimizer.zero_grad() một lần trước micro-batch đầu.
2. Tính loss đã scale theo số samples/elements của effective batch.
3. Gọi backward() cho từng micro-batch để cộng gradient.
4. Sau micro-batch cuối, unscale gradients nếu dùng AMP.
5. Clip gradient một lần nếu cần.
6. Gọi optimizer.step() một lần.
7. Gọi scaler.update() nếu dùng GradScaler.
8. Gọi scheduler một lần theo optimizer-update schedule.

Nếu cửa sổ cuối chỉ có \(J<K\) micro-batches, scale loss theo tổng số mẫu thực tế trong cửa sổ; không chia mặc định cho \(K\).

## 7. PyTorch: gradient accumulation trên một GPU

### 7.1. Gom micro-batches thành cửa sổ

Đoạn helper sau giữ tối đa accumulation_steps batches trong bộ nhớ, kể cả cửa sổ cuối không đủ số bước:

```python
from itertools import islice


def batch_windows(loader, accumulation_steps):
    if accumulation_steps < 1:
        raise ValueError("accumulation_steps phải >= 1")

    iterator = iter(loader)
    while True:
        window = list(islice(iterator, accumulation_steps))
        if not window:
            break
        yield window
```

### 7.2. Accumulation với mean loss chính xác

Ví dụ cho multiclass classification, mỗi sample có một class label. Dùng reduction="sum" rồi chia cho tổng số samples trong cả window để xử lý batch size không đều:

```python
import torch
import torch.nn.functional as F


def train_epoch_accumulation(
    model, loader, optimizer, device,
    accumulation_steps, max_grad_norm=None, scheduler=None
):
    model.train()
    total_loss_sum = 0.0
    total_examples = 0

    for window in batch_windows(loader, accumulation_steps):
        window_examples = sum(
            targets.shape[0] for _, targets in window
        )
        optimizer.zero_grad(set_to_none=True)

        for inputs, targets in window:
            inputs = inputs.to(device, non_blocking=True)
            targets = targets.to(device, dtype=torch.long)

            logits = model(inputs)
            loss_sum = F.cross_entropy(
                logits, targets, reduction="sum"
            )
            (loss_sum / window_examples).backward()

            total_loss_sum += float(loss_sum.detach().item())
            total_examples += targets.shape[0]

        if max_grad_norm is not None:
            torch.nn.utils.clip_grad_norm_(
                model.parameters(), max_grad_norm
            )

        optimizer.step()
        if scheduler is not None:
            scheduler.step()

    return total_loss_sum / max(total_examples, 1)
```

Hàm này giả định CrossEntropyLoss không có class weights hoặc ignore index và mỗi sample đóng góp một loss scalar. Nếu objective có weights/ignored labels, thay window_examples bằng đúng tổng mẫu số của objective. Scheduler trong ví dụ được gọi một lần mỗi optimizer update.

### 7.3. Ví dụ cấu hình

```python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = model.to(device)
optimizer = torch.optim.AdamW(
    model.parameters(), lr=3e-4, weight_decay=0.01
)

effective_local_batch = 8 * 4
print("local effective batch:", effective_local_batch)

epoch_loss = train_epoch_accumulation(
    model=model,
    loader=train_loader,
    optimizer=optimizer,
    device=device,
    accumulation_steps=4,
    max_grad_norm=1.0,
)
```

Nếu micro-batch size là 8 và accumulation steps là 4, local effective batch là 32. Khi dùng một GPU, global effective batch cũng là 32.

## 8. Gradient accumulation với automatic mixed precision

### 8.1. Vì sao cần AMP?

Automatic mixed precision (AMP) dùng một số phép tính ở precision thấp hơn để giảm memory và tăng throughput trên phần cứng hỗ trợ. Với float16, gradient scaling giúp hạn chế underflow của gradients nhỏ. bfloat16 thường có exponent range rộng hơn và thường không cần loss scaling, nhưng hỗ trợ tùy thiết bị.

### 8.2. Thứ tự thao tác

Với GradScaler, scale loss trước backward; sau khi đã tích lũy xong toàn bộ micro-batches, gọi unscale_() một lần, clip gradient nếu cần, rồi step() và update().

```python
import torch
import torch.nn.functional as F


scaler = torch.cuda.amp.GradScaler()


def train_window_amp(model, window, optimizer, device, max_grad_norm=1.0):
    total_examples = sum(targets.shape[0] for _, targets in window)
    optimizer.zero_grad(set_to_none=True)

    for inputs, targets in window:
        inputs = inputs.to(device, non_blocking=True)
        targets = targets.to(device, dtype=torch.long)

        with torch.cuda.amp.autocast():
            logits = model(inputs)
            loss_sum = F.cross_entropy(
                logits, targets, reduction="sum"
            )
            loss = loss_sum / total_examples

        scaler.scale(loss).backward()

    scaler.unscale_(optimizer)
    torch.nn.utils.clip_grad_norm_(
        model.parameters(), max_grad_norm
    )
    scaler.step(optimizer)
    scaler.update()
```

Ví dụ trên dành cho CUDA float16 autocast. Khi dùng bfloat16 hoặc CPU, chọn autocast/scaler phù hợp thiết bị và phiên bản PyTorch. Không gọi unscale_() hoặc clip từng micro-batch nếu mục tiêu là clip gradient tổng của effective batch.

## 9. Đồng bộ gradient trong DistributedDataParallel

### 9.1. DDP data parallel hoạt động thế nào?

Trong DistributedDataParallel (DDP), mỗi process thường giữ một bản sao model và xử lý một phần dữ liệu. Khi backward, DDP đồng bộ gradients giữa các ranks bằng all-reduce. Mặc định, gradient được average theo world size để mỗi replica nhận cùng gradient trung bình.

Nếu mỗi rank có local batch size \(b\), tích lũy \(K\) micro-batches và có \(W\) ranks, global effective batch là:

\[
B_{\mathrm{global}}=bKW.
\]

Với local mean loss, micro-batch bằng nhau và DDP mặc định average gradients, scale loss mỗi micro-batch bằng \(1/K\) sẽ cho global mean gradient tương ứng với batch logic.

### 9.2. Đồng bộ ở mọi micro-batch

Nếu để DDP đồng bộ sau mỗi backward, mỗi micro-batch sẽ kích hoạt gradient communication. Điều này đúng về kết quả với cách scale phù hợp nhưng có thể tạo nhiều communication rounds và giảm throughput.

### 9.3. Dùng no_sync()

DDP cung cấp model.no_sync() để tạm hoãn gradient synchronization. Bọc cả forward và backward của các micro-batches chưa phải bước cuối trong context này. Micro-batch cuối thực hiện backward bình thường; DDP đồng bộ gradients đã tích lũy.

```python
from contextlib import nullcontext
import torch
import torch.distributed as dist
import torch.nn.functional as F


def train_ddp_window(
    model, window, optimizer, scaler, device, max_grad_norm=1.0
):
    # This example assumes one integer class label per sample
    # and the default DDP gradient averaging behavior.
    local_count = sum(
        targets.shape[0] for _, targets in window
    )
    global_count = torch.tensor(
        float(local_count), device=device
    )
    dist.all_reduce(global_count, op=dist.ReduceOp.SUM)
    world_size = dist.get_world_size()

    optimizer.zero_grad(set_to_none=True)

    for micro_index, (inputs, targets) in enumerate(window):
        is_last_micro_batch = micro_index == len(window) - 1
        sync_context = (
            nullcontext() if is_last_micro_batch else model.no_sync()
        )

        with sync_context:
            inputs = inputs.to(device, non_blocking=True)
            targets = targets.to(device, dtype=torch.long)

            with torch.cuda.amp.autocast():
                logits = model(inputs)
                local_loss_sum = F.cross_entropy(
                    logits, targets, reduction="sum"
                )
                # DDP averages gradients across ranks.
                loss = local_loss_sum * (world_size / global_count)

            scaler.scale(loss).backward()

    scaler.unscale_(optimizer)
    torch.nn.utils.clip_grad_norm_(
        model.parameters(), max_grad_norm
    )
    scaler.step(optimizer)
    scaler.update()
```

### 9.4. Vì sao có hệ số world_size/global_count?

Với rank \(r\), gọi \(S_r\) là tổng loss của tất cả samples trên rank đó trong accumulation window. DDP mặc định average gradients qua \(W\) ranks. Nếu mỗi rank backward trên:

\[
L_r=S_r\frac{W}{N_{\mathrm{global}}},
\]

thì gradient sau all-reduce:

\[
\frac1W\sum_{r=1}^{W}
\nabla_\theta\left(
S_r\frac{W}{N_{\mathrm{global}}}
\right)
=\frac1{N_{\mathrm{global}}}
\sum_{r=1}^{W}\nabla_\theta S_r.
\]

Đó là gradient của mean loss trên toàn bộ global samples. Khi mọi local micro-batches có cùng kích thước và cùng số bước, công thức rút gọn thành chia local mean loss cho \(K\).

### 9.5. Điều kiện khi dùng DDP accumulation

- Mọi rank phải thực hiện cùng số micro-batches và đồng bộ ở cùng micro-batch cuối.
- Distributed sampler cần tạo partitions phù hợp; chú ý padding/duplicate samples nếu sampler làm tròn số mẫu giữa ranks.
- Nếu sampler padding bằng cách lặp sample, các bản lặp đó vẫn được tính trong global_count và objective của window. Dùng drop_last hoặc sampler tùy chỉnh nếu mục tiêu yêu cầu mỗi sample duy nhất xuất hiện đúng một lần.
- no_sync() phải bao cả forward và backward.
- Hệ số scale phải phù hợp với DDP communication hook. Công thức trên giả định DDP mặc định average gradients.
- Với token/pixel losses, đếm đúng số phần tử hợp lệ toàn cục, không mặc định targets.shape[0].
- Khi dùng custom weighted losses, mẫu số phải phản ánh đúng tổng trọng số.
- Ví dụ code DDP dùng CUDA autocast/GradScaler; chọn precision/scaler phù hợp với thiết bị và phiên bản PyTorch.

Nếu các ranks có số micro-batches khác nhau, một số rank có thể chờ ở collective hoặc các bước sync không khớp. Cần thiết kế sampler/window để tất cả ranks đi qua cùng số lượt backward.

## 10. BatchNorm, contrastive learning và các trường hợp đặc biệt

### 10.1. BatchNorm và SyncBatchNorm

BatchNorm trên mỗi micro-batch tính statistics từ micro-batch đó. DDP SyncBatchNorm đồng bộ statistics giữa ranks trong một forward, nhưng vẫn chỉ dùng các samples của micro-step hiện tại. Nó không gom statistics của các accumulation steps.

Nếu micro-batch rất nhỏ, hãy kiểm tra running means/variances và thử GroupNorm/LayerNorm hoặc freeze statistics. Đừng giả định effective batch lớn làm BatchNorm nhìn thấy toàn bộ effective batch.

### 10.2. Contrastive objectives

Nếu loss cần negative examples từ toàn batch, gradient accumulation không làm các embeddings ở micro-batch trước xuất hiện như negatives cho micro-batch sau. Cần all-gather embeddings, queue/memory bank hoặc một thiết kế objective khác. Khi gather embeddings, xác định gradient propagation và positive indices chính xác.

### 10.3. Gradient clipping và regularization

Gradient clipping phải thực hiện sau khi cộng gradients. Decoupled weight decay trong AdamW được áp dụng tại optimizer step; gọi step nhiều lần trong accumulation window sẽ thay đổi mức regularization và optimizer trajectory.

### 10.4. Batch-level operations

Các loss/operations dựa trên mean, variance, covariance, ranking pairs hoặc hard negatives của batch có thể đổi khi chia micro-batches. Cần xem xét toán học của objective thay vì mặc định chỉ chia scalar loss cho \(K\).

## 11. Chi phí bộ nhớ, communication và throughput

### 11.1. Phần bộ nhớ được giảm

Gradient accumulation giảm số samples cần giữ activations trong một forward/backward, nên thường giảm peak activation memory. Nó không làm giảm:

- Số parameters của model.
- Bộ nhớ gradients của parameters.
- Optimizer states như momentum hoặc Adam moments.
- Bộ nhớ model replicas trên mỗi DDP rank.
- Các buffers cố định khác.

Vì vậy, accumulation giúp khi activations là phần chiếm nhiều memory; nó không giải quyết mọi trường hợp OOM.

### 11.2. Throughput

Micro-batches quá nhỏ có thể không tận dụng GPU tốt, tăng kernel launch overhead và số lần Python loop. Accumulation cũng không giảm chi phí forward/backward; nó chỉ gom nhiều micro-batches trước một optimizer update.

Trong DDP, no_sync() giảm số lần all-reduce trong accumulation window, nhưng micro-batches vẫn phải chạy tuần tự trên mỗi rank. Communication sẽ diễn ra ở micro-batch cuối và có thể trở thành bottleneck.

### 11.3. So sánh các cấu hình

Khi benchmark, ghi:

- Micro-batch size trên mỗi rank.
- Accumulation steps và global effective batch.
- Số optimizer updates mỗi epoch.
- Samples/second và time/step.
- Peak GPU memory.
- Communication time và compute utilization.
- Validation metrics và training stability.

So sánh throughput theo samples/second, không chỉ theo optimizer steps/second vì mỗi step có thể chứa số samples khác nhau.

## 12. Chọn accumulation steps và batch size

### 12.1. Bắt đầu từ micro-batch lớn nhất ổn định

Chọn micro-batch lớn nhất vừa GPU memory với margin cho optimizer, activations và biến thiên input shapes. Sau đó chọn accumulation steps để đạt global effective batch mong muốn.

### 12.2. Không tăng batch vô hạn

Batch lớn hơn có thể giảm gradient noise nhưng cũng làm số optimizer updates trên một lượng dữ liệu cố định giảm. Learning rate, warmup, weight decay và training duration có thể cần điều chỉnh. Linear learning-rate scaling là một heuristic trong một số setup, không phải quy tắc phổ quát.

### 12.3. Theo dõi gradient và loss

Theo dõi:

- Gradient norm trước/sau clipping.
- Loss trung bình trên effective batch.
- Optimizer updates và learning rate.
- AMP overflow/skipped steps.
- GPU memory và throughput.
- BatchNorm statistics nếu dùng.
- Validation metrics theo cùng global batch/config.

Nếu loss tăng đột ngột, kiểm tra scale factor, zero_grad placement, optimizer step frequency và DDP averaging trước khi thay hyperparameters.

### 12.4. Cửa sổ tích lũy cuối epoch

Nếu số batches không chia hết cho \(K\), cửa sổ cuối có thể có ít micro-batches. Với loss mean theo từng micro-batch, chia cho số bước thực tế chỉ đúng khi micro-batch sizes bằng nhau. Code dùng loss sum chia tổng số samples xử lý được cả trường hợp không đều.

## 13. Những lỗi triển khai thường gặp

### 13.1. Quên chia loss

Gọi backward() cho từng micro-batch mà không scale làm gradient tổng tăng theo số accumulation steps. Điều này tương tự thay đổi learning rate ngoài ý muốn.

### 13.2. Chia loss hai lần

Một số training loop đã dùng loss reduction hoặc scaling tùy chỉnh. Nếu vừa chuẩn hóa theo total samples vừa chia thêm cho \(K\), gradient sẽ bị giảm quá mức.

### 13.3. optimizer.step() quá sớm

Gọi optimizer step mỗi micro-batch làm parameters thay đổi giữa accumulation window. Khi đó các gradients không còn được tính tại cùng một parameter state.

### 13.4. zero_grad() sai vị trí

Nếu zero gradients trong từng micro-batch, gradients không được tích lũy. Nếu quên zero trước window mới, gradients từ effective batch trước bị cộng tiếp.

### 13.5. Scheduler đếm micro-batches

Scheduler step mỗi micro-batch làm learning rate chạy nhanh hơn dự kiến. Nếu schedule được định nghĩa theo optimizer updates, chỉ step scheduler sau optimizer update.

### 13.6. Clip từng micro-batch

Clipping trước khi cộng không tương đương clipping gradient tổng. Unscale và clip sau micro-batch cuối.

### 13.7. DDP đồng bộ mọi micro-batch

Không dùng no_sync() có thể tạo communication rounds không cần thiết. Tuy nhiên, phải giữ backward ở micro-batch cuối có sync để các ranks cập nhật cùng gradients.

### 13.8. Dùng effective batch để suy ra BatchNorm batch

BatchNorm vẫn quan sát micro-batch (hoặc micro-batch trên mọi ranks nếu SyncBatchNorm). Chọn normalization theo batch thực tế mà layer nhìn thấy.

## 14. Ví dụ ứng dụng

### 14.1. Vision model độ phân giải cao

Một CNN/ViT cần 24 GB memory khi chạy batch 32 nhưng GPU chỉ đủ cho micro-batch 8. Có thể chạy \(K=4\) accumulation steps để tạo local effective batch 32. Kiểm tra BatchNorm/augmentation và throughput; nếu dùng ViT với LayerNorm thì khác biệt batch-statistics không giống CNN BatchNorm.

### 14.2. Audio sequence dài

Audio chunks dài làm activations lớn. Dùng micro-batch nhỏ và accumulation để giữ số samples hiệu dụng. Tuy nhiên, nếu chunking cắt mất event context hoặc contrastive loss cần negatives từ nhiều recordings, accumulation không giải quyết trực tiếp các vấn đề đó.

### 14.3. Language model với token batches

Sequence lengths khác nhau khiến số tokens hợp lệ mỗi micro-batch khác nhau. Nếu mục tiêu là mean loss trên tất cả non-padding tokens, scale theo tổng số valid tokens trong accumulation window, không chỉ số sequences.

### 14.4. Graph mini-batches

Số nodes/edges mỗi graph batch có thể rất khác nhau. Cần xác định objective được mean theo graph, node hay edge; accumulation phải dùng đúng denominator. Graphs lớn/nhỏ có thể cần weighted sampling riêng.

### 14.5. Multi-GPU DDP

Với 4 GPUs, local micro-batch 4 và accumulation 8, global effective batch là \(4\times8\times4=128\) nếu mỗi rank có cùng số mẫu. Dùng no_sync() cho 7 micro-batches đầu và đồng bộ ở micro-batch cuối. Theo dõi all-reduce time và đảm bảo sampler không gây lệch số bước giữa ranks.

## 15. Bài tập tự kiểm tra

Các con số dưới đây là tình huống luyện tập, không phải kết quả benchmark.

### Bài 1 — Effective batch

Một job DDP có 8 GPUs, mỗi rank dùng micro-batch 6 và accumulation steps 4. Tính local effective batch và global effective batch.

### Bài 2 — Scale loss

Một GPU dùng 5 micro-batches bằng nhau và loss reduction mean. Cần nhân mỗi micro-batch loss với hệ số nào trước backward để thu được mean gradient của batch hợp nhất?

### Bài 3 — Batch size không đều

Một accumulation window có hai micro-batches lần lượt 4 và 12 samples, mean losses là \(L_1\) và \(L_2\). Viết mean loss của toàn window theo \(L_1,L_2\).

### Bài 4 — Optimizer step

Vì sao gọi AdamW step() sau từng micro-batch không tương đương gọi một lần sau khi tích lũy 4 micro-batches?

### Bài 5 — BatchNorm

Vì sao accumulation 8 micro-batches không làm BatchNorm với micro-batch 2 nhìn thấy batch 16?

### Bài 6 — DDP no_sync

Với 4 accumulation steps, nên dùng no_sync() ở những micro-batches nào? Context cần bao gồm phần nào của forward/backward?

### Bài 7 — Contrastive loss

Vì sao accumulation không tự tăng số in-batch negatives của một contrastive anchor?

### Bài 8 — AMP và clipping

Trong AMP, nên gọi unscale_() và gradient clipping ở thời điểm nào trong accumulation window? Vì sao?

### Đáp án và hướng tự đối chiếu

**Bài 1.** Local effective batch mỗi rank là \(6\times4=24\). Global effective batch là \(24\times8=192\) samples.

**Bài 2.** Chia mỗi mean micro-batch loss cho 5, tức nhân với \(1/5\), rồi chỉ optimizer step sau backward thứ năm.

**Bài 3.** Tổng số samples là 16:

\[
L_{\mathrm{window}}
=\frac4{16}L_1+\frac{12}{16}L_2
=\frac14L_1+\frac34L_2.
\]

**Bài 4.** AdamW cập nhật parameters, first/second moments và weight decay mỗi lần step. Bốn lần step dùng bốn gradient khác nhau tại các parameter states khác nhau; một lần step dùng gradient tổng tại cùng parameter state.

**Bài 5.** BatchNorm tính mean/variance từ micro-batch hiện tại. Mỗi forward chỉ có 2 samples trên rank, nên tám micro-batches tạo tám lần cập nhật statistics riêng, không tạo một thống kê chung từ 16 samples.

**Bài 6.** Dùng no_sync() ở ba micro-batches đầu; micro-batch thứ tư chạy bình thường để đồng bộ. Context phải bao cả forward và backward của các bước chưa sync.

**Bài 7.** Embeddings từ micro-batch trước không nằm trong candidate set của micro-batch sau. Accumulation chỉ cộng gradients; nó không giữ/gather embeddings để tạo negatives chung.

**Bài 8.** Gọi unscale_() sau backward của micro-batch cuối, khi toàn bộ scaled gradients đã được tích lũy; sau đó clip một lần rồi optimizer step. Clip trước unscale sẽ dùng norm bị nhân bởi loss scale, và clip từng micro-batch không bằng clip gradient tổng.

## 16. Checklist gradient accumulation và đồng bộ

### Cấu hình batch

- [ ] Ghi micro-batch size, accumulation steps, world size và global effective batch.
- [ ] Xác định objective mean theo sample, token, pixel, graph hay weight.
- [ ] Xử lý đúng cửa sổ cuối và batch sizes không đều.

### Optimizer và AMP

- [ ] zero gradients một lần đầu mỗi accumulation window.
- [ ] Scale loss theo đúng tổng số samples/elements.
- [ ] Backward cho từng micro-batch nhưng optimizer step một lần.
- [ ] Với AMP, unscale sau accumulation, clip sau unscale, rồi step/update.
- [ ] Scheduler đếm optimizer updates theo protocol.

### Distributed synchronization

- [ ] DDP ranks có số micro-batches và sync points tương ứng.
- [ ] Dùng no_sync() cho các micro-batches chưa phải bước cuối.
- [ ] Context no_sync() bao cả forward và backward.
- [ ] Scale loss phù hợp DDP gradient averaging và global sample count.
- [ ] Kiểm tra sampler padding/duplicates và custom communication hooks.

### Giới hạn và đánh giá

- [ ] Kiểm tra BatchNorm/SyncBatchNorm theo micro-batch thực tế.
- [ ] Kiểm tra contrastive/batch-dependent objectives có cần cross-microbatch data không.
- [ ] Đo peak memory, throughput, communication và optimizer updates.
- [ ] So sánh validation metrics, learning rate và generalization.
- [ ] Không giả định accumulation luôn tương đương batch vật lý lớn.

**Ghi nhớ:** Effective global batch bằng micro-batch size nhân accumulation steps và world size khi các batches/ranks bằng nhau. Với mean loss, chia loss cho accumulation steps; với kích thước không đều, cân theo số samples/elements thực tế. Trong DDP, mặc định gradients được average giữa ranks; no_sync() giúp hoãn all-reduce đến micro-batch cuối. Tích lũy gradient không mô phỏng đầy đủ BatchNorm statistics, in-batch negatives hay các phép toán phụ thuộc toàn batch. Hãy đặt đúng optimizer/scheduler/clipping steps và đo cả memory, throughput, communication lẫn validation performance.
