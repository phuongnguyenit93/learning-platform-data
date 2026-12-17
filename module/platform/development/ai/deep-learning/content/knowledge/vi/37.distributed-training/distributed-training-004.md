# Thiết lập global batch size và điều chỉnh lịch tối ưu

Huấn luyện phân tán giúp mở rộng deep learning trên nhiều GPU hoặc nhiều máy. Với Distributed Data Parallel (DDP), mỗi process giữ một bản sao mô hình, xử lý một phần minibatch và đồng bộ gradient trước optimizer update. Khi tăng số GPU, cách chia dữ liệu, số mẫu trong một update và số lần cập nhật trong một epoch đều có thể thay đổi.

Cần phân biệt ba khái niệm:

- **Per-device batch size**: số mẫu trên mỗi GPU trong một forward/backward pass.
- **Gradient accumulation steps**: số micro-batches được cộng gradient trước khi optimizer update.
- **Global batch size**: tổng số mẫu đóng góp vào một optimizer update trên tất cả GPU.

Khi các rank có batch bằng nhau:

\[
\boxed{
B_{\mathrm{global}}
=
B_{\mathrm{device}}\times W\times A
}
\]

trong đó \(W\) là world size (số process tham gia) và \(A\) là số micro-batch tích lũy. Global batch size ảnh hưởng gradient noise, số optimizer updates trên mỗi epoch, learning-rate schedule, warmup và cách so sánh thí nghiệm.

Bài học trình bày cách tính và kiểm soát global batch size, dùng gradient accumulation trong DDP, điều chỉnh learning rate khi thay đổi batch, thiết kế warmup/decay schedule và xử lý local batch không đều. Các ví dụ dùng PyTorch DDP; nguyên tắc cũng áp dụng cho hệ thống huấn luyện phân tán khác.

Bài học thuộc chương **Huấn luyện phân tán** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt per-device, local, micro, effective và global batch size.
2. Tính global batch size từ world size và gradient accumulation.
3. Giải thích cách DDP đồng bộ gradient và tác động lên effective batch.
4. Cài đặt gradient accumulation với no_sync để tránh all-reduce ở mọi micro-batch.
5. Chuẩn hóa loss đúng khi local batch hoặc số token hợp lệ không đều.
6. Phân biệt số epoch, data steps và optimizer updates.
7. Lựa chọn cách điều chỉnh learning rate khi tăng global batch.
8. Thiết kế linear warmup, cosine/linear decay và scheduler theo optimizer step.
9. Xử lý DistributedSampler, set_epoch và drop_last.
10. Kết hợp AMP, gradient clipping và DDP đúng thứ tự.
11. Lưu và khôi phục scheduler/optimizer state khi resume training.
12. Thiết kế benchmark so sánh batch size, throughput, convergence và chất lượng cuối.

## 1. Các khái niệm về batch size

### 1.1. Per-device batch size

Per-device batch size \(B_d\) là số mẫu một process xử lý trên GPU của nó trong một lần forward/backward. Trong DDP một process/GPU, mỗi GPU có local micro-batch riêng.

### 1.2. Local batch size

Local batch size là số mẫu một rank xử lý trong một lần backward. Khi không accumulation:

\[
B_{\mathrm{local}}=B_d.
\]

Nếu một rank gom A micro-batches trước optimizer update:

\[
B_{\mathrm{local,eff}}=B_d A.
\]

Đây là số mẫu trên một rank đóng góp vào một optimizer update.

### 1.3. World size

World size \(W\) là tổng số process tham gia cùng một distributed process group. Trong cấu hình một process trên mỗi GPU, world size thường bằng tổng số GPU.

Ví dụ:
- 1 node × 4 GPU: \(W=4\).
- 2 node × 8 GPU/node: \(W=16\).

World size phải lấy từ process group đang chạy, không hard-code theo cấu hình dự kiến.

### 1.4. Gradient accumulation steps

Gradient accumulation cộng gradient từ nhiều micro-batches trước khi gọi optimizer step. Với accumulation factor A, mỗi rank xử lý A micro-batches, sau đó mới cập nhật weights một lần.

Accumulation giúp mô phỏng global batch lớn hơn khi GPU không đủ memory để chứa toàn bộ batch trong một forward pass. Tuy nhiên, nó không hoàn toàn tương đương tăng physical batch size:
- BatchNorm statistics được tính theo micro-batch, không phải effective batch.
- Contrastive loss hoặc batch-level mining có thể thay đổi khi batch vật lý thay đổi.
- Stochastic layers và augmentation được lấy mẫu theo từng micro-batch.
- Optimizer chỉ cập nhật một lần sau A micro-batches.

### 1.5. Global batch size

Khi mọi rank có cùng local micro-batch size và cùng accumulation steps:

\[
\boxed{
B_{\mathrm{global}}=B_d W A.
}
\]

Ví dụ:

| GPU/process \(W\) | Batch mỗi GPU \(B_d\) | Accumulation \(A\) | Global batch |
|---:|---:|---:|---:|
| 1 | 32 | 1 | 32 |
| 4 | 32 | 1 | 128 |
| 8 | 16 | 1 | 128 |
| 8 | 8 | 2 | 128 |
| 16 | 8 | 2 | 256 |

Global batch size được tính theo số mẫu thực sự đóng góp vào một optimizer update. Với sequence có độ dài biến đổi, số token hợp lệ có thể là thước đo phù hợp hơn số sequence.

## 2. DDP đồng bộ gradient như thế nào?

Trong DistributedDataParallel, mỗi rank có một bản sao model. Mỗi rank tính loss trên dữ liệu local, rồi DDP all-reduce gradient để đồng bộ. Theo mặc định, DDP lấy trung bình gradient giữa các rank.

Nếu mọi rank dùng cùng số mẫu và loss được reduction mean trên local batch, gradient sau all-reduce tương đương gradient của global batch mean, bỏ qua khác biệt do stochastic layers và thứ tự tính toán dấu phẩy động.

~~~mermaid
flowchart TD
    A[Global dataset] --> B[DistributedSampler]
    B --> C1[Rank 0 local batch]
    B --> C2[Rank 1 local batch]
    B --> C3[Rank ... local batch]
    C1 --> D1[Forward và local loss]
    C2 --> D2[Forward và local loss]
    C3 --> D3[Forward và local loss]
    D1 --> E[Gradient all-reduce]
    D2 --> E
    D3 --> E
    E --> F[Optimizer update đồng bộ]
~~~

### 2.1. Không chia learning rate cho world size một cách máy móc

Vì DDP average gradients, nếu global batch được giữ cố định và dữ liệu được phân chia tương đương, không cần chia learning rate cho số GPU. Learning rate được quyết định theo effective global batch, optimizer, architecture và training protocol.

Nếu giữ nguyên batch mỗi GPU rồi tăng số GPU, global batch tăng. Khi đó có thể cần điều chỉnh learning rate và schedule, nhưng quy tắc phụ thuộc optimizer và regime huấn luyện.

### 2.2. Mọi rank phải đi qua cùng số bước đồng bộ

Các rank cần thực hiện collective operations theo thứ tự tương thích. Nếu một rank kết thúc epoch sớm hoặc bỏ qua backward trong khi rank khác tiếp tục all-reduce, job có thể treo hoặc lỗi.

DistributedSampler và cấu hình DataLoader nhất quán giúp các rank có số batch giống nhau. Với filtering động, lỗi dữ liệu hoặc số batch không đều, cần thiết kế rõ cơ chế join/skip; không để rank tự ý bỏ qua collective.

## 3. Ví dụ tính global batch size

Giả sử có 8 GPU, mỗi GPU xử lý 12 ảnh mỗi micro-batch và accumulation steps bằng 4:

\[
B_{\mathrm{global}}=8\times12\times4=384.
\]

Mỗi optimizer update được tính từ 4 micro-batches trên mỗi GPU, tức 48 ảnh mỗi rank và 384 ảnh trên toàn process group.

Nếu tăng lên 16 GPU, giữ batch mỗi GPU 12 và accumulation 4:

\[
B_{\mathrm{global}}=16\times12\times4=768.
\]

Global batch đã tăng gấp đôi. Nếu muốn giữ global batch 384, có thể giảm batch mỗi GPU từ 12 xuống 6 và giữ accumulation 4; hoặc giữ batch 12 và giảm accumulation từ 4 xuống 2.

## 4. Gradient accumulation trong DDP

### 4.1. Vì sao accumulation giúp tiết kiệm memory?

Forward/backward chỉ cần giữ activation của một micro-batch tại một thời điểm. Sau backward, gradient được cộng vào parameter gradients; activation của micro-batch có thể được giải phóng trước micro-batch kế tiếp.

Nếu accumulation A lần, effective batch tăng A lần mà không cần giữ activation của toàn bộ A micro-batches đồng thời.

### 4.2. Chuẩn hóa loss

Nếu criterion trả mean loss trên mỗi micro-batch và mọi micro-batch có cùng số mẫu, cần chia loss cho A trước backward:

\[
L_{\mathrm{micro}}=\frac{L_{\mathrm{mean}}}{A}.
\]

Sau A backward passes, gradient được cộng lại và có scale tương đương gradient mean trên effective batch. Nếu không chia cho A, gradient norm có thể tăng xấp xỉ A lần, làm thay đổi effective learning rate ngoài ý muốn.

### 4.3. Dùng no_sync

DDP thường all-reduce gradients ở mỗi backward. Khi accumulation, có thể tránh đồng bộ ở các micro-batches đầu và chỉ đồng bộ ở micro-batch cuối bằng:

~~~python
with model.no_sync():
    loss.backward()
~~~

Phải đặt cả forward và backward của micro-batch bên trong no_sync context. Micro-batch cuối của accumulation window chạy bình thường để kích hoạt gradient synchronization.

### 4.4. Batch cuối không đủ accumulation steps

Nếu số micro-batches trong epoch không chia hết cho A, accumulation window cuối có thể ngắn hơn. Có hai lựa chọn:
- Bỏ phần dư bằng cách chỉ chạy số micro-batches là bội số của A.
- Cho phép window cuối ngắn hơn và chia loss cho số micro-batches thực tế trong window đó.

Không chia loss cho A cố định ở window cuối ngắn hơn, nếu không gradient cuối bị giảm scale không đúng. Khi mọi micro-batch có cùng local batch size, chia cho số micro-batches thực tế tạo mean đúng trong window đó.

### 4.5. BatchNorm và accumulation

Gradient accumulation không làm BatchNorm nhìn thấy effective batch lớn. BatchNorm tính batch statistics riêng trên mỗi micro-batch. Khi local micro-batch nhỏ, có thể cân nhắc SyncBatchNorm nếu phù hợp, GroupNorm/LayerNorm, tăng batch trên mỗi GPU hoặc freeze running statistics theo protocol.

Đây là khác biệt quan trọng giữa accumulation và tăng physical batch size.

## 5. Loss normalization khi local batch không đều

DDP mặc định average gradients giữa W ranks. Nếu rank r có \(n_r\) mẫu và dùng mean loss local:

\[
L_r=\frac{1}{n_r}\sum_{i=1}^{n_r}\ell_{r,i},
\]

gradient DDP nhận được là trung bình các local means:

\[
g_{\mathrm{DDP}}
=
\frac{1}{W}\sum_{r=1}^{W}\nabla L_r.
\]

Nếu \(n_r\) khác nhau, đây không phải global sample mean. Global sample mean đúng là:

\[
L_{\mathrm{global}}
=
\frac{1}{N}\sum_r\sum_{i=1}^{n_r}\ell_{r,i},
\qquad N=\sum_r n_r.
\]

Để DDP average gradient tạo ra global mean, mỗi rank có thể dùng local summed loss nhân hệ số \(W/N\):

\[
\boxed{
L_r^{\mathrm{scaled}}
=
\frac{W}{N}
\sum_{i=1}^{n_r}\ell_{r,i}.
}
\]

Khi DDP average các gradient này, kết quả bằng gradient global sum chia N.

### 5.1. Variable-length sequences và token loss

Trong NLP hoặc speech, số token hợp lệ mỗi rank có thể khác nhau vì padding và masking. Nếu mỗi rank tính mean trên số token hợp lệ local, DDP sẽ average các rank means, khiến rank có ít token có trọng số ngang rank có nhiều token.

Nếu muốn mean trên tất cả valid tokens toàn process group:
1. Tính local loss sum trên valid tokens.
2. All-reduce số valid tokens để có global count N.
3. Nhân local loss sum với \(W/N\).
4. Backward; DDP sẽ average gradients qua W ranks.

Phải bảo đảm denominator và mask được tính nhất quán. Nếu loss function đã reduction mean, chuyển sang reduction sum hoặc nhân lại theo số phần tử hợp lệ local.

### 5.2. Loss có regularization

Weight decay và các regularization terms không nhất thiết phải nhân theo số mẫu giống data loss. Khi tách loss thành data term và regularization term, cần xác định objective toàn cục mong muốn rồi scale từng thành phần đúng. Không áp dụng hệ số \(W/N\) cho toàn bộ loss máy móc nếu regularizer được định nghĩa độc lập với batch size.

## 6. Thay đổi world size ảnh hưởng gì?

### 6.1. Giữ per-device batch cố định

Nếu \(B_d\) và A giữ nguyên, global batch tăng tỷ lệ thuận với W.

Hệ quả:
- Nhiều mẫu hơn trong mỗi optimizer update.
- Ít optimizer updates hơn trên cùng số training examples.
- Gradient estimate thường ít nhiễu hơn.
- Có thể cần learning rate lớn hơn hoặc warmup dài hơn.
- Communication và compute throughput thay đổi.

### 6.2. Giữ global batch cố định

Khi tăng W, giảm \(B_d\), A hoặc cả hai để giữ:

\[
B_d W A=B_{\mathrm{target}}.
\]

Lợi ích:
- Giữ quy mô batch và số optimizer updates gần tương đương trên cùng số mẫu.
- Dễ so sánh optimization behavior giữa world sizes.
- Có thể tận dụng thêm GPU để tăng throughput, tùy communication overhead.

Giới hạn:
- Per-device batch nhỏ hơn có thể làm GPU utilization kém.
- BatchNorm statistics thay đổi.
- Accumulation lớn làm tăng số micro-batch forward/backward.
- Communication synchronization vẫn cần ở cuối accumulation window.

### 6.3. Fixed epochs không đồng nghĩa fixed optimizer steps

Với dataset có N samples và global batch B, số optimizer updates mỗi epoch xấp xỉ:

\[
U_{\mathrm{epoch}}=
\left\lceil\frac{N}{B}\right\rceil
\]

hoặc floor tùy drop_last và sampler policy.

Nếu tăng global batch gấp đôi, số updates mỗi epoch gần giảm một nửa. Vì vậy, cùng số epochs không có nghĩa cùng số optimizer updates hoặc cùng số lần scheduler.step().

## 7. Learning-rate scaling khi tăng global batch

Learning rate không thể điều chỉnh chỉ bằng world size; cần nhìn global batch size, optimizer, model, data regime và training duration.

### 7.1. Linear scaling rule

Một heuristic thường dùng cho SGD trong một số large-batch training regimes:

\[
\boxed{
\eta_{\mathrm{new}}
=
\eta_{\mathrm{ref}}
\frac{B_{\mathrm{new}}}{B_{\mathrm{ref}}}.
}
\]

Nếu global batch tăng gấp đôi, learning rate ban đầu có thể tăng gấp đôi theo linear scaling rule.

Quy tắc này không phải định luật. Nó phụ thuộc kiến trúc, optimizer, data augmentation, normalization, training length và khả năng tổng quát hóa. Tăng batch quá lớn có thể làm giảm chất lượng cuối hoặc cần thay đổi training protocol.

### 7.2. Square-root scaling

Một heuristic khác:

\[
\eta_{\mathrm{new}}
=
\eta_{\mathrm{ref}}
\sqrt{\frac{B_{\mathrm{new}}}{B_{\mathrm{ref}}}}.
\]

Nó tăng learning rate chậm hơn linear scaling. Có thể được thử trong một số optimizer/regime, nhưng cũng không có bảo đảm phổ quát.

### 7.3. Adam và AdamW

Với Adam/AdamW, linear scaling không luôn hoạt động tốt như trong một số SGD large-batch settings. Adaptive moments làm quan hệ giữa batch size và learning rate phức tạp hơn. Nên giữ baseline learning rate làm mốc, thử một dải learning rates quanh baseline, kiểm tra warmup/total update count và theo dõi validation quality.

Không tự động nhân learning rate theo world size nếu global batch không thay đổi.

### 7.4. Tách batch scaling khỏi training duration

Nếu tăng global batch nhưng giữ số epochs, số optimizer updates giảm. Nếu muốn giữ số updates, cần tăng số epochs hoặc thay training duration. Hai lựa chọn này tiêu thụ lượng dữ liệu/compute khác nhau và có thể ảnh hưởng generalization.

Một benchmark cần quyết định mục tiêu so sánh:
- Cùng số training examples đã nhìn thấy.
- Cùng số optimizer updates.
- Cùng wall-clock time.
- Cùng compute budget.

Không thể đồng thời giữ tất cả các đại lượng này cố định khi thay batch size và world size.

## 8. Warmup cho large-batch training

Warmup tăng learning rate từ mức thấp lên mức mục tiêu trong một số optimizer updates đầu.

Linear warmup:

\[
\eta_t=
\eta_{\max}
\min\left(1,\frac{t}{T_w}\right),
\]

trong đó t là số optimizer updates, \(T_w\) là số warmup updates và \(\eta_{\max}\) là learning rate sau warmup.

### 8.1. Vì sao warmup hữu ích?

Ở đầu training, weights còn chưa ổn định, activation/gradient distributions có thể thay đổi mạnh, large batch và learning rate lớn có thể tạo update đầu quá mạnh. Với pretrained models, các layer cũng có thể cần giai đoạn thích nghi nhẹ.

Warmup có thể giảm rủi ro loss spike và divergence ở đầu training. Nó không thay thế việc chọn learning rate hợp lý.

### 8.2. Warmup theo updates hay epochs?

Warmup theo optimizer updates dễ tái lập khi biết global step. Warmup theo epochs có thể thay đổi số updates khi global batch thay đổi.

Nếu so sánh nhiều global batch sizes, cần nêu warmup được tính theo optimizer updates, số samples đã xử lý, số tokens đã xử lý hay epoch fraction. Với language models, token-based schedule thường có ý nghĩa hơn epoch-based schedule nếu sequence lengths thay đổi.

## 9. Learning-rate schedules và đơn vị step

### 9.1. Step-based scheduler

Scheduler step-based cập nhật learning rate sau mỗi optimizer update. Ví dụ: linear decay, cosine decay, polynomial decay, warmup + cosine hoặc warmup + constant.

Với gradient accumulation, scheduler phải step sau optimizer update, không phải sau từng micro-batch.

### 9.2. Epoch-based scheduler

Một số scheduler được thiết kế để gọi một lần sau mỗi epoch. Khi dùng loại này, gọi sau khi hoàn tất epoch và validation theo đúng API.

Khi global batch thay đổi, số optimizer updates mỗi epoch thay đổi; do đó lịch theo epoch và lịch theo update không còn tương đương.

### 9.3. Cosine decay

Một lịch cosine đơn giản sau warmup:

\[
\eta_t=
\eta_{\min}
+
\frac{1}{2}(\eta_{\max}-\eta_{\min})
\left[
1+\cos\left(
\pi\frac{t-T_w}{T_{\mathrm{total}}-T_w}
\right)
\right],
\]

với \(T_w\le t\le T_{\mathrm{total}}\).

Cần xác định rõ \(T_{\mathrm{total}}\) là optimizer updates, không phải số micro-batches. Nếu batch size thay đổi, tính lại tổng updates theo protocol.

### 9.4. Scheduler step ở đâu trong DDP?

Mỗi rank có optimizer và scheduler riêng nhưng chúng phải nhận cùng lịch:
- Tất cả rank dùng cùng global step.
- Mỗi optimizer update được đồng bộ.
- scheduler.step() được gọi đúng một lần sau optimizer.step() trên mọi rank.

Không gọi scheduler chỉ trên rank 0 nếu optimizer trên các rank khác cũng cần learning rate đồng bộ, trừ khi có cơ chế broadcast/centralized scheduler riêng.

## 10. DistributedSampler, shuffle và drop_last

### 10.1. DistributedSampler

DistributedSampler chia dataset thành các phần cho từng rank. Khi shuffle, mỗi epoch cần gọi:

~~~python
for epoch in range(num_epochs):
    sampler.set_epoch(epoch)
    train_one_epoch(...)
~~~

Nếu không gọi, sampler có thể lặp lại cùng thứ tự shuffle qua các epoch.

### 10.2. Hai loại drop_last

Cần phân biệt:
- DistributedSampler với drop_last=True: bỏ bớt indices để dataset chia đều cho các replicas.
- DataLoader với drop_last=True: bỏ batch cuối không đủ local batch size trên từng rank.

Nếu sampler dùng drop_last=False, nó có thể thêm indices lặp để mọi rank có số mẫu bằng nhau. Đây là padding để đồng bộ số bước, không phải dữ liệu mới.

Nếu DataLoader drop_last, số mẫu còn lại mỗi epoch có thể giảm thêm. Cần báo effective samples/epoch khi so benchmark.

### 10.3. Reproducibility

Để tái lập:
- Đặt seed theo protocol.
- Dùng DistributedSampler với seed chung và set_epoch.
- Ghi world size, per-device batch và accumulation.
- Ghi drop_last của sampler và loader.
- Ghi worker seeds và augmentation randomness.
- Lưu sampler epoch/global step khi resume nếu cần exact continuation.

## 11. AMP và gradient clipping trong DDP

Automatic Mixed Precision (AMP) có thể giảm memory và tăng throughput bằng cách dùng lower-precision operations ở những phần phù hợp.

Với FP16, GradScaler scale loss trước backward để tránh gradient underflow. Trước khi clipping, phải unscale gradients:

1. Forward dưới autocast.
2. Tính loss đã normalize theo accumulation.
3. scaler.scale(loss).backward().
4. Sau micro-batch cuối, scaler.unscale_(optimizer).
5. Clip gradient norm trên gradients đã unscale.
6. scaler.step(optimizer).
7. scaler.update().

Nếu clip trước unscale, ngưỡng clipping áp dụng trên scaled gradients và không còn ý nghĩa như mong muốn.

BF16 thường không cần GradScaler vì exponent range rộng hơn FP16, nhưng vẫn cần kiểm tra numerical stability và hỗ trợ phần cứng.

## 12. PyTorch DDP: tính global batch và khởi tạo

Ví dụ sau dùng một process trên mỗi GPU và NCCL backend. Lệnh khởi chạy thường dùng torchrun để tạo process tương ứng.

~~~python
import os
import torch
import torch.distributed as dist
from torch.nn.parallel import DistributedDataParallel as DDP

def setup_distributed():
    dist.init_process_group(backend="nccl")

    local_rank = int(os.environ["LOCAL_RANK"])
    torch.cuda.set_device(local_rank)

    rank = dist.get_rank()
    world_size = dist.get_world_size()
    device = torch.device("cuda", local_rank)

    return rank, world_size, local_rank, device

rank, world_size, local_rank, device = setup_distributed()

per_device_batch = 16
accumulation_steps = 2

global_batch_size = (
    per_device_batch * world_size * accumulation_steps
)

model = build_model().to(device)
model = DDP(model, device_ids=[local_rank])

if rank == 0:
    print("world_size:", world_size)
    print("global_batch_size:", global_batch_size)
~~~

Mọi rank phải khởi tạo process group và tạo model tương thích. Trong code production, cần xử lý cleanup process group khi kết thúc và lỗi; ví dụ chỉ minh họa setup cốt lõi.

## 13. PyTorch DDP: sampler và DataLoader

~~~python
from torch.utils.data import DataLoader
from torch.utils.data.distributed import DistributedSampler

sampler = DistributedSampler(
    train_dataset,
    num_replicas=world_size,
    rank=rank,
    shuffle=True,
    drop_last=True,
)

train_loader = DataLoader(
    train_dataset,
    batch_size=per_device_batch,
    sampler=sampler,
    num_workers=4,
    pin_memory=True,
    drop_last=True,
)
~~~

Trong mỗi epoch, gọi sampler.set_epoch(epoch) trước khi lặp qua train_loader. Nếu sampler và DataLoader cùng dùng drop_last=True, dataset có thể bỏ mẫu để chia đều replicas rồi tiếp tục bỏ local batch không đầy đủ. Ghi lại số mẫu thực tế được dùng mỗi epoch.

## 14. PyTorch DDP: gradient accumulation với no_sync và AMP

Ví dụ giả định:
- Mọi rank có cùng số batches.
- DataLoader dùng drop_last=True nên local micro-batch có cùng kích thước.
- Criterion trả mean loss trên local micro-batch.
- Accumulation window cuối có thể ít hơn accumulation_steps; code tự chia theo số micro-batches thực tế.
- Model là DDP wrapper.
- Scheduler là step-based và được gọi sau optimizer update.

~~~python
from contextlib import nullcontext
import torch

def train_one_epoch(
    model,
    train_loader,
    criterion,
    optimizer,
    scheduler,
    scaler,
    device,
    accumulation_steps,
    max_grad_norm=1.0,
):
    model.train()
    num_batches = len(train_loader)
    optimizer.zero_grad(set_to_none=True)

    for batch_index, (inputs, targets) in enumerate(train_loader):
        window_start = (
            batch_index // accumulation_steps
        ) * accumulation_steps

        window_size = min(
            accumulation_steps,
            num_batches - window_start,
        )
        position_in_window = batch_index - window_start
        is_update_step = position_in_window == window_size - 1

        if position_in_window == 0:
            optimizer.zero_grad(set_to_none=True)

        sync_context = (
            nullcontext()
            if is_update_step
            else model.no_sync()
        )

        inputs = inputs.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)

        with sync_context:
            with torch.autocast(
                device_type="cuda",
                dtype=torch.float16,
            ):
                logits = model(inputs)
                loss = criterion(logits, targets)
                loss = loss / window_size

            scaler.scale(loss).backward()

        if is_update_step:
            scaler.unscale_(optimizer)

            torch.nn.utils.clip_grad_norm_(
                model.parameters(),
                max_grad_norm,
            )

            old_scale = scaler.get_scale()
            scaler.step(optimizer)
            scaler.update()
            new_scale = scaler.get_scale()
            # GradScaler giảm scale khi bỏ qua optimizer step vì Inf/NaN.
            if new_scale >= old_scale:
                scheduler.step()

    optimizer.zero_grad(set_to_none=True)
~~~

Đoạn code tập trung vào logic accumulation. Trong project thực tế, kiểm tra AMP dtype và GradScaler theo phiên bản PyTorch đang dùng; đồng bộ metric logging giữa các rank khi cần. no_sync bao quanh cả forward và backward của micro-batch chưa đồng bộ.

### 14.1. Vì sao chia loss cho window_size?

Mỗi micro-batch criterion trả mean loss. Chia cho số micro-batches trong window rồi cộng gradients tương đương trung bình các micro-batch means. Điều này đúng với global sample mean khi các micro-batches có cùng số mẫu hợp lệ. Nếu số mẫu/token hợp lệ khác nhau, dùng sum loss và global count như phần loss normalization.

### 14.2. Vì sao scheduler.step sau optimizer.step?

Scheduler step-based điều khiển learning rate theo số optimizer updates. Gradient accumulation có nhiều backward nhưng chỉ một optimizer step. Nếu scheduler step sau mỗi micro-batch, learning rate sẽ giảm nhanh hơn dự kiến A lần.

## 15. PyTorch: chuẩn hóa loss theo global valid count

Ví dụ minh họa loss dạng per-item, trong đó mỗi rank có thể có số valid items khác nhau. DDP average gradients giữa W ranks; nhân local summed loss với W/N để có global mean.

~~~python
import torch
import torch.distributed as dist

def ddp_global_mean_loss(per_item_losses, valid_mask):
    local_loss_sum = (
        per_item_losses * valid_mask.to(per_item_losses.dtype)
    ).sum()

    local_count = valid_mask.sum().to(
        device=per_item_losses.device,
        dtype=torch.float32,
    )

    global_count = local_count.detach().clone()
    dist.all_reduce(global_count, op=dist.ReduceOp.SUM)

    if global_count.item() == 0:
        return local_loss_sum * 0.0

    world_size = dist.get_world_size()
    return local_loss_sum * (world_size / global_count)
~~~

Hàm giả định DDP sẽ average gradients qua world size. Nếu dùng custom communication hook thay đổi reduction semantics, hệ số cần được xem xét lại. Với token-level loss, valid_mask phải loại bỏ padding và token không có target. Nếu mỗi sample có nhiều output dimensions, định nghĩa valid count theo đúng đơn vị objective.

## 16. Điều chỉnh learning rate và warmup bằng PyTorch

Có thể tạo lịch warmup + cosine theo optimizer updates bằng LambdaLR. Tổng số updates phải tính sau khi đã xác định per-device batch, world size, accumulation và drop_last.

~~~python
import math
from torch.optim.lr_scheduler import LambdaLR

def build_warmup_cosine_scheduler(
    optimizer,
    warmup_updates,
    total_updates,
    min_lr_ratio=0.05,
):
    def lr_multiplier(step):
        if step < warmup_updates:
            return max(
                1e-8,
                (step + 1) / max(1, warmup_updates),
            )

        progress = (
            (step - warmup_updates)
            / max(1, total_updates - warmup_updates)
        )
        progress = min(max(progress, 0.0), 1.0)

        cosine = 0.5 * (1.0 + math.cos(math.pi * progress))
        return min_lr_ratio + (1.0 - min_lr_ratio) * cosine

    return LambdaLR(optimizer, lr_lambda=lr_multiplier)
~~~

Scheduler này điều chỉnh multiplier của base learning rate. Cần xác minh quy ước step đầu của scheduler theo phiên bản PyTorch đang dùng và ghi LR thực tế ở global steps đầu/cuối. Nếu thay global batch hoặc training duration, tính lại total_updates và warmup_updates.

## 17. Điều chỉnh lịch khi thay đổi global batch

Giả sử dataset có 1.200.000 mẫu, global batch 256 và training 100 epochs. Số optimizer updates mỗi epoch xấp xỉ:

\[
U_{\mathrm{epoch}}
=
\frac{1.200.000}{256}
\approx 4.688.
\]

Tổng số updates xấp xỉ 468.800 nếu bỏ qua phần batch cuối.

Nếu tăng global batch lên 512 và vẫn giữ 100 epochs, updates giảm còn khoảng 2.344 mỗi epoch, tổng khoảng 234.400 updates. Scheduler cosine vẫn kết thúc sau 100 epochs nếu epoch-based, nhưng số optimizer updates chỉ còn một nửa.

### 17.1. Ba cách so sánh thường gặp

**Cùng epochs / cùng số lần dữ liệu đi qua**
- Mỗi cấu hình nhìn cùng số samples.
- Số optimizer updates khác nhau khi global batch khác.
- Thích hợp khi muốn so hiệu quả trên cùng data exposure.

**Cùng optimizer updates**
- Mỗi cấu hình có cùng số parameter updates.
- Global batch lớn sẽ tiêu thụ nhiều samples hơn.
- Không còn cùng data exposure.

**Cùng wall-clock hoặc compute budget**
- Phản ánh hiệu suất vận hành.
- Số updates và số samples có thể khác.
- Cần báo throughput, hardware và communication overhead.

Chọn mục tiêu benchmark trước khi tuning; không dùng một cách so sánh để trả lời mọi câu hỏi.

## 18. Resume training và scheduler state

Checkpoint phân tán nên lưu:
- Model state.
- Optimizer state.
- Scheduler state.
- GradScaler state nếu dùng AMP.
- Global optimizer step.
- Epoch và sampler epoch.
- Random states nếu cần tái lập.
- World size, per-device batch, accumulation và global batch.
- Scheduler configuration và total updates.
- Data/split/config identifiers.

Khi resume:
1. Khôi phục model.
2. Khôi phục optimizer.
3. Khôi phục scheduler sau khi optimizer đã tạo.
4. Khôi phục GradScaler.
5. Khôi phục global step/epoch và sampler state theo protocol.
6. Kiểm tra learning rate hiện tại trước khi tiếp tục.

Nếu đổi world size hoặc global batch khi resume, schedule cũ có thể không còn khớp số samples/updates còn lại. Cần quyết định tiếp tục theo global step, theo samples/tokens seen hay khởi tạo lại schedule. Ghi rõ quyết định trong checkpoint/config.

## 19. Chẩn đoán khi tăng batch hoặc thay scheduler

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Loss spike đầu training | LR lớn, warmup ngắn, effective batch thay đổi | LR theo global step, gradient norm |
| Convergence chậm theo epoch | Updates/epoch giảm do global batch tăng | Optimizer updates và samples seen |
| Throughput không tăng khi thêm GPU | Communication hoặc input pipeline bottleneck | GPU utilization, data loading, all-reduce time |
| Gradient norm tăng gần accumulation factor | Loss chưa chia đúng accumulation steps | Kiểm tra loss scaling |
| Rank loss khác nhau | Data split, augmentation hoặc normalization khác | Sampler, seeds, local batch stats |
| DDP bị treo | Số collective calls không khớp | Số batches/rank và nhánh điều kiện |
| Validation giảm khi batch lớn | LR/schedule hoặc optimization noise thay đổi | LR scaling, warmup, total updates |
| BatchNorm behavior khác | Local micro-batch nhỏ | SyncBatchNorm hoặc normalization khác |
| Scheduler kết thúc quá sớm | Step theo micro-batch thay vì optimizer update | Log global optimizer step |
| Resume lệch learning rate | Scheduler state/step count không khớp | Checkpoint scheduler và global step |
| Token loss lệch giữa rank | Average local means với token counts khác nhau | Global valid-token normalization |
| Epoch dùng số mẫu khác dự kiến | Sampler/loader drop_last hoặc padding | Samples seen và duplicate indices |

### 19.1. Những đại lượng cần log

- World size và rank.
- Per-device micro-batch size.
- Accumulation steps.
- Global batch size.
- Samples/tokens seen.
- Optimizer updates và updates per epoch.
- Learning rate thực tế.
- Warmup progress và scheduler progress.
- Loss, gradient norm và clipping frequency.
- Throughput theo samples/s hoặc tokens/s.
- Step time và all-reduce time.
- GPU memory/utilization.
- Validation metrics và wall-clock time.

## 20. Thiết kế benchmark global batch và LR schedule

Một benchmark có thể so sánh:

| Run | World size | Batch/GPU | Accumulation | Global batch | LR policy |
|---|---:|---:|---:|---:|---|
| A | 4 | 32 | 1 | 128 | Baseline LR |
| B | 8 | 16 | 1 | 128 | Giữ LR |
| C | 8 | 32 | 1 | 256 | Linear scaling + warmup |
| D | 8 | 32 | 1 | 256 | Square-root scaling + warmup |
| E | 8 | 16 | 2 | 256 | LR policy như C |

Run A/B giữ global batch để kiểm tra tác động world size và communication. C/D thay global batch và scaling rule. C/E giữ global batch 256 nhưng thay cách thực hiện physical batch/accumulation.

### 20.1. Kiểm soát công bằng

- Cùng model architecture và initialization protocol.
- Cùng dataset split và preprocessing.
- Cùng số random seeds hoặc paired seeds.
- Ghi rõ samples seen, optimizer updates và wall-clock.
- Tách ablation batch size khỏi ablation optimizer.
- Fit schedule/hyperparameters trên validation.
- Chỉ dùng test cho đánh giá cuối.
- Báo mean/std hoặc confidence intervals.

### 20.2. Metrics nên báo cáo

- Final validation/test quality.
- Quality theo samples seen.
- Quality theo optimizer updates.
- Quality theo wall-clock.
- Samples/s hoặc tokens/s.
- GPU-hours và peak memory.
- LR curve và warmup duration.
- Gradient norm và clipping frequency.
- Effective samples/tokens per update.
- Số mẫu bị drop/pad mỗi epoch.

## 21. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Gọi batch mỗi GPU là global batch | Tính sai effective batch | Nhân world size và accumulation |
| Nhân learning rate với số GPU bất kể global batch | LR không đúng mục tiêu | Scale theo global batch và optimizer |
| Không chia loss khi accumulation | Gradient bị phóng đại | Chia theo micro-batches hoặc valid count |
| Dùng no_sync nhưng forward nằm ngoài context | Vẫn có thể sync ở mỗi backward | Đặt forward và backward trong no_sync |
| Scheduler step mỗi micro-batch | LR decay nhanh hơn dự kiến | Step sau optimizer update |
| Không gọi sampler.set_epoch | Shuffle có thể lặp thứ tự | Gọi đầu mỗi epoch |
| Nhầm sampler drop_last với loader drop_last | Sai số mẫu/epoch | Báo cả hai cấu hình |
| Average local mean khi local counts khác nhau | Không phải global sample mean | Scale local summed loss theo global count |
| Clip gradient trước AMP unscale | Ngưỡng clipping sai scale | Unscale trước rồi clip |
| Quên BatchNorm khi accumulation | Statistics dựa micro-batch nhỏ | Chọn normalization phù hợp |
| Giữ epochs và nghĩ updates không đổi | Scheduler/training duration lệch | Tính updates/epoch từ global batch |
| Resume mà không restore scheduler | LR nhảy hoặc schedule lặp | Lưu/khôi phục scheduler và global step |
| So sánh chỉ theo epochs | Bỏ qua compute và optimizer updates | Báo samples, updates và wall-clock |
| Để các rank có số bước khác nhau | DDP hang hoặc lỗi collective | Đồng bộ sampler/loop và xử lý uneven inputs |

## 22. Bài tập tự luyện

**Bài 1 — Tính global batch.** Có 8 GPU, mỗi GPU xử lý 24 mẫu/micro-batch và accumulation steps bằng 3. Tính global batch size. Nếu tăng lên 16 GPU và muốn giữ global batch cũ, nêu hai cách điều chỉnh.

**Bài 2 — Accumulation scaling.** Criterion trả mean loss. Bạn tích lũy 4 micro-batches có kích thước bằng nhau. Nếu quên chia loss cho 4, gradient tổng hợp thay đổi scale thế nào?

**Bài 3 — Scheduler step.** Một epoch có 1.000 micro-batches/rank và accumulation bằng 5. Scheduler là step-based. Mỗi epoch cần gọi scheduler.step() bao nhiêu lần?

**Bài 4 — Loss normalization.** DDP có 4 ranks với số valid tokens lần lượt 100, 200, 300, 400. Vì sao average bốn local mean losses khác global token mean? Viết hệ số nhân cho local summed loss của mỗi rank.

**Bài 5 — Learning-rate scaling.** Global batch tăng từ 256 lên 1.024. Tính hệ số LR theo linear scaling và square-root scaling. Vì sao cả hai chỉ là heuristic?

**Bài 6 — Warmup.** Bạn tăng global batch gấp bốn lần và thấy loss spike trong những updates đầu. Nêu các biến cần kiểm tra và cách thiết kế warmup ablation.

**Bài 7 — DistributedSampler.** Vì sao phải gọi sampler.set_epoch(epoch)? Phân biệt drop_last của DistributedSampler với drop_last của DataLoader.

**Bài 8 — Thiết kế benchmark.** Bạn chuyển training CNN từ 4 GPU sang 16 GPU. Hãy thiết kế các run để tách tác động world size, global batch, accumulation và LR schedule. Nêu cách báo samples seen, optimizer updates, throughput, validation quality và wall-clock.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. \(8\times24\times3=576\). Với 16 GPU, có thể giảm batch/GPU còn 12 và giữ accumulation 3; hoặc giữ batch 24 và giảm accumulation còn 1,5 là không nguyên, nên chọn cấu hình nguyên phù hợp, ví dụ batch 18 và accumulation 2.
2. Gradient tổng hợp lớn xấp xỉ 4 lần so với gradient mean mong muốn, nếu các micro-batches bằng kích thước và criterion trả mean.
3. \(1000/5=200\) optimizer updates, nên scheduler.step() được gọi 200 lần.
4. DDP average local means cho mỗi rank trọng số bằng nhau, trong khi global mean phải weight theo token count. Tổng valid tokens là 1.000, world size 4, nên local summed loss nhân \(4/1000=0,004\) trước DDP gradient averaging.
5. Batch ratio là 4. Linear scaling: LR nhân 4. Square-root scaling: LR nhân 2. Chúng phụ thuộc optimizer, model, normalization, schedule và training regime; phải kiểm tra thực nghiệm.
6. Kiểm tra LR, warmup duration, gradient norm, loss normalization, BatchNorm, optimizer và số optimizer updates. So baseline LR, linear/sqrt-scaled LR với warmup theo updates hoặc samples; giữ các yếu tố khác cố định.
7. set_epoch thay đổi seed/order shuffle mỗi epoch. DistributedSampler drop_last bỏ indices để chia đều replicas; DataLoader drop_last bỏ batch cuối không đủ local batch size.
8. Chạy cấu hình giữ global batch cố định giữa 4/16 GPU; cấu hình giữ per-device batch cố định để thấy global batch tăng; dùng accumulation để tạo global batch tương đương; thử LR scaling và warmup có kiểm soát. Báo samples/tokens, updates, LR, quality theo samples/updates/wall-clock, throughput, GPU-hours, memory và nhiều seeds.

</details>

## Ghi nhớ khi áp dụng

- Global batch size bằng per-device micro-batch × world size × accumulation steps khi các rank và micro-batches có kích thước bằng nhau.
- DDP average gradients giữa ranks; không chia learning rate cho world size một cách máy móc.
- Gradient accumulation tăng effective batch nhưng không làm BatchNorm nhìn thấy toàn bộ effective batch.
- Chia mean loss cho số micro-batches trong accumulation window; nếu valid counts không đều, chuẩn hóa bằng global sample/token count.
- no_sync phải bao quanh cả forward và backward của các micro-batches chưa đến bước đồng bộ.
- Scheduler step-based chạy sau optimizer update, không phải sau mỗi micro-batch.
- Khi global batch thay đổi, số optimizer updates mỗi epoch cũng thay đổi; cần tính lại warmup và total schedule steps.
- Linear và square-root LR scaling là heuristic; kiểm tra theo optimizer và validation.
- Gọi DistributedSampler.set_epoch mỗi epoch và ghi rõ cả sampler/DataLoader drop_last.
- Với AMP, unscale gradients trước khi clipping; lưu optimizer, scheduler, scaler và global step để resume đúng.
- Benchmark cần báo samples seen, optimizer updates, wall-clock, throughput và chất lượng cuối để so sánh công bằng.
