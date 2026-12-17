# Ghi nhận loss, metric, learning rate và tài nguyên theo thời gian

> **Học phần:** **AI_DEEP_LEARNING** — chương **Quy trình huấn luyện**. Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị đòi hỏi phải theo dõi đồng thời chất lượng học, hành vi tối ưu và chi phí tính toán. Một con số loss cuối cùng không cho biết mô hình đã học ổn định hay chưa, learning rate có bị scheduler hạ ngoài dự kiến hay GPU đang chờ dữ liệu. Bài này hướng dẫn xây dựng hệ thống ghi nhận **loss, metric, learning rate và tài nguyên theo thời gian**, đọc các đường cong và dùng chúng để ra quyết định có căn cứ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **global step, optimizer step, micro-batch, epoch, sample/token seen** và chọn trục thời gian phù hợp để log.
2. Tính loss epoch từ các batch đúng trọng số; phân biệt batch loss, train-eval loss, validation loss và metric của nhiệm vụ.
3. Ghi lại **learning rate thực dùng** cho từng param group, lịch scheduler, warmup và thời điểm cập nhật.
4. Đo thời gian, throughput, độ trễ, CPU/GPU memory và mức sử dụng tài nguyên với các giới hạn của từng phép đo.
5. Thiết kế log theo step/epoch, lưu CSV/JSONL/TensorBoard, cấu hình và checkpoint để kiểm tra lại hoặc tiếp tục run.
6. Diễn giải các mẫu hình thường gặp: loss giảm nhưng metric đứng yên, validation xấu dần, GPU utilization thấp, memory tăng, learning rate sai lịch.
7. Tổ chức thí nghiệm có thể lặp lại, so sánh nhiều run và báo cáo kết quả không gây hiểu nhầm.

## 2. Vì sao phải ghi nhận quá trình, không chỉ kết quả cuối?

Huấn luyện mạng nơ-ron là một chuỗi cập nhật tham số. Một mô hình đạt validation accuracy 90% ở epoch cuối có thể đã:

- hội tụ ổn định và đạt 90% sau 10 epoch;
- đạt 95% ở epoch 6 rồi overfit xuống 90%;
- dao động mạnh, có nhiều lần gradient overflow nhưng cuối cùng vẫn có một checkpoint tốt;
- chạy rất chậm do DataLoader hoặc GPU memory paging;
- dùng learning rate bằng 0 trong một khoảng dài do scheduler được gọi sai;
- đạt điểm cao nhờ leakage giữa train và validation.

Nếu chỉ lưu metric cuối, ta không thể phân biệt các trường hợp này. Theo dõi theo thời gian giúp trả lời bốn câu hỏi:

| Câu hỏi | Dữ liệu cần xem |
| --- | --- |
| Mô hình có học và tổng quát hóa không? | Train loss, train-eval loss, validation loss, metric theo epoch |
| Optimizer đang cập nhật như dự định không? | Learning rate từng param group, global step, gradient/update norm |
| Run có hiệu quả tài nguyên không? | Thời gian, throughput, CPU/GPU memory, GPU utilization |
| Kết quả có thể lặp lại và kiểm tra không? | Cấu hình, seed, phiên bản dữ liệu/code, checkpoint và log có timestamp |

Một hệ thống log tốt phải **đủ để chẩn đoán**, nhưng không nên ghi toàn bộ tensor hoặc nội dung nhạy cảm ở mỗi bước. Hãy chọn đại lượng có ý nghĩa, đơn vị rõ ràng và tần suất phù hợp.

## 3. Định nghĩa trục thời gian trong huấn luyện

Các khái niệm sau thường bị dùng lẫn lộn:

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Epoch** | Một lượt đi qua tập train theo quy ước sampler | 100.000 mẫu với batch 100 thường có khoảng 1.000 batch/epoch |
| **Batch / micro-batch** | Một nhóm mẫu được đưa qua forward/backward | 16 ảnh hoặc 2.048 token |
| **Optimizer step** | Một lần gọi cập nhật optimizer thực sự | Sau một batch hoặc sau nhiều micro-batch tích lũy gradient |
| **Global step** | Bộ đếm bước cập nhật toàn cục theo quy ước run | Tăng 1 sau mỗi optimizer update |
| **Micro-step** | Lần xử lý batch nhỏ trước khi cập nhật tham số | 4 micro-step cho một optimizer step |
| **Samples/tokens seen** | Tổng số đơn vị dữ liệu đã xử lý | 1,2 triệu ảnh hoặc 80 triệu token |
| **Wall-clock time** | Thời gian thực đã trôi qua | 35 phút từ lúc bắt đầu run |

Nếu dùng gradient accumulation với 4 micro-batch rồi mới optimizer.step(), cần phân biệt **micro-step tăng 4** nhưng **optimizer step chỉ tăng 1**. Scheduler theo optimizer step thường phải cập nhật một lần sau mỗi lần optimizer update, không phải sau mỗi micro-batch.

Với dữ liệu có padding, số token trong tensor không bằng số token hợp lệ. Nên log cả **padded tokens** và **non-padding tokens** nếu throughput được báo theo token. Với distributed training, cần xác định global step là bước đồng bộ cập nhật trên toàn bộ worker, không cộng nhầm số lần gọi local.

### 3.1. Chọn tần suất ghi log

| Cấp ghi nhận | Trường hợp sử dụng | Đánh đổi |
| --- | --- | --- |
| Mỗi optimizer step | LR, loss ngắn hạn, grad norm, scale AMP | Chi tiết cao nhưng nhiều I/O và có thể làm chậm train |
| Mỗi N optimizer steps | Theo dõi xu hướng, throughput, memory | Giảm overhead; có thể bỏ qua spike ngắn |
| Mỗi epoch | Train/validation metric, thời gian, checkpoint | Dễ so sánh run; không thấy rõ dao động trong epoch |
| Khi có sự kiện | LR thay đổi, checkpoint mới, overflow, lỗi | Cần schema event rõ ràng |
| Cuối run | Best metric, thời gian tổng, cấu hình và artifact | Không đủ nếu chỉ lưu cấp này |

Một quy tắc thực tế: log loss trung bình theo một cửa sổ vài chục/hàng trăm optimizer step, ghi LR ở mỗi lần LR thay đổi hoặc theo tần suất định trước, ghi validation ở mỗi epoch, và ghi tài nguyên theo chu kỳ đủ dài để không tạo overhead đáng kể.

**Không thay thế raw log bằng đường EMA/smoothing.** Có thể hiển thị đường làm mượt để nhìn xu hướng, nhưng phải giữ số liệu gốc và ghi rõ hệ số làm mượt.

## 4. Loss: định nghĩa, cách tổng hợp và cách đọc

### 4.1. Batch loss và epoch loss

Với batch \(b\) có \(n_b\) mẫu và criterion trả **mean loss theo mẫu**, ký hiệu \(L_b\), loss trung bình epoch là:

\[
L_{\mathrm{epoch}}
=\frac{\sum_b n_bL_b}{\sum_b n_b}.
\]

Không nên lấy trung bình không trọng số các batch losses nếu batch cuối nhỏ hơn. Ví dụ: batch đầu 100 mẫu loss 0,2; batch cuối 20 mẫu loss 0,8:

\[
L_{\mathrm{epoch}}
=\frac{100(0{,}2)+20(0{,}8)}{120}
=\frac{36}{120}=0{,}3.
\]

Trung bình hai batch bằng 0,5 là sai vì đã cho batch 20 mẫu trọng số ngang batch 100 mẫu.

**Cảnh báo:** công thức trên giả định criterion trả mean trên mỗi mẫu và mỗi mẫu có trọng số bằng nhau. Với token-level loss có padding, segmentation có ignore_index, class weights, sample weights hoặc reduction='sum', mẫu số phải là **số đơn vị hợp lệ/tổng trọng số thực sự** theo đúng định nghĩa loss. Không thể dùng số ảnh để tổng hợp một loss được tính trên các token có độ dài khác nhau.

### 4.2. Các đường loss nên phân biệt

- **Train batch loss:** loss của batch hiện tại trong train mode, có thể chịu ảnh hưởng augmentation, dropout và độ khó batch.
- **Train epoch loss:** tổng hợp loss của các batch trong epoch; trọng số và trạng thái model thay đổi trong suốt epoch.
- **Train-eval loss:** đo trên một tập train cố định trong eval mode và preprocessing xác định; thuận tiện để so sánh giữa các run.
- **Validation loss:** đo trên dữ liệu không dùng cập nhật tham số; dùng chọn checkpoint/siêu tham số.
- **Test loss:** chỉ đo theo giao thức đánh giá cuối sau khi lựa chọn đã chốt; không dùng lặp lại để tuning.

Nếu train dùng augmentation và validation không dùng augmentation, train loss và validation loss đo trên **hai phân phối đầu vào khác nhau**. Khoảng cách giữa chúng không tự động là generalization gap. Hãy ghi rõ cách tính và có thể bổ sung train-eval loss trên dữ liệu gốc để đối chiếu.

### 4.3. Loss nhiều thành phần

Một mục tiêu có thể gồm:

\[
L_{\mathrm{total}}
=L_{\mathrm{task}}
+\lambda_1L_{\mathrm{regularization}}
+\lambda_2L_{\mathrm{auxiliary}}.
\]

Nên log **từng thành phần** và tổng loss. Nếu chỉ log tổng, ta không biết loss chính giảm nhưng auxiliary loss tăng, hay regularization đang chi phối. Ghi cả hệ số \(\lambda_i\) theo thời gian nếu scheduler hoặc curriculum làm chúng thay đổi.

Ví dụ:

| Metric log | Ý nghĩa |
| --- | --- |
| loss/task | Mức sai lệch của nhiệm vụ chính |
| loss/aux | Loss phụ, ví dụ reconstruction hoặc contrastive |
| loss/reg | Hạng phạt tham số/regularization |
| loss/total | Giá trị thực dùng backward |
| loss/val | Loss validation với protocol cố định |

## 5. Metric: chọn đúng thước đo cho nhiệm vụ

Loss thường là mục tiêu tối ưu liên tục, metric là thước đo chất lượng theo mục tiêu sử dụng. Chúng có thể thay đổi khác hướng.

| Miền/nhiệm vụ | Metric thường dùng | Lưu ý khi log |
| --- | --- | --- |
| Phân loại ảnh/văn bản | Accuracy, precision, recall, macro/micro-F1, AUROC, AUPRC | Lớp mất cân bằng; threshold; averaging |
| Segmentation | Dice, IoU/mIoU, per-class recall | Ignore pixels, lớp hiếm, cách gộp theo ảnh hay pixel |
| Detection | mAP, AP theo lớp, recall tại ngưỡng | IoU threshold, max detections, matching protocol |
| ASR | WER, CER | Chuẩn hóa văn bản, dấu câu, tokenization |
| Âm thanh phân loại | Macro-F1, balanced accuracy, AUROC | Nhóm thiết bị/người nói và split theo speaker |
| Chuỗi thời gian | MAE, RMSE, MAPE/SMAPE, pinball loss | Horizon, đơn vị, giá trị gần 0 và metric theo bước dự báo |
| Retrieval/ranking | Recall@K, MRR, NDCG@K | Candidate pool, query averaging, nhãn nhiều mức |
| Đồ thị | Accuracy/F1 node/graph, ROC-AUC link prediction | Split transductive/inductive, leakage cạnh/nút |

### 5.1. Không trung bình metric theo batch một cách tùy tiện

Accuracy có thể tổng hợp bằng số mẫu đúng chia tổng số mẫu. Nhưng **macro-F1** không bằng trung bình macro-F1 của các batch; cần tích lũy confusion matrix hoặc dự đoán/nhãn của toàn tập rồi tính metric. AUROC, AUPRC, mAP và NDCG cũng cần dữ liệu ở cấp phù hợp.

Ví dụ với classification:

\[
\mathrm{Accuracy}
=\frac{\sum_b \mathrm{correct}_b}{\sum_b n_b}.
\]

Với macro-F1, tính F1 từng lớp trên toàn bộ validation rồi lấy trung bình theo định nghĩa. Nếu lớp hiếm vắng trong một batch, macro-F1 batch đó có thể không ổn định hoặc không xác định.

### 5.2. Ghi metric theo nhóm

Một con số trung bình có thể che khuất lỗi trên nhóm quan trọng. Nên log theo các phân nhóm hợp lệ:

- ảnh theo điều kiện sáng, kích thước đối tượng, thiết bị;
- âm thanh theo người nói, ngôn ngữ, SNR;
- văn bản theo độ dài, ngôn ngữ, loại intent;
- chuỗi thời gian theo horizon, mùa vụ, nguồn cảm biến;
- đồ thị theo bậc nút, kích thước graph, loại cạnh.

Các nhóm phải được xác định theo mục tiêu và có đủ số mẫu. Không công bố nhóm nhỏ có thể nhận diện cá nhân hoặc chứa dữ liệu nhạy cảm nếu không được phép.

## 6. Learning rate và lịch scheduler

### 6.1. Ghi learning rate đang dùng, không chỉ giá trị ban đầu

Optimizer có thể có nhiều **parameter groups**, mỗi nhóm có LR riêng. Một run có thể bắt đầu LR=0,001 nhưng scheduler hạ còn 0,0001 sau vài epoch; nếu chỉ ghi config lúc đầu, ta không thể giải thích đường loss.

Ở mỗi log step/epoch, lưu:

- LR của từng parameter group;
- global step và epoch;
- scheduler name, config và đơn vị gọi (per optimizer step hay per epoch);
- thời điểm LR thay đổi và lý do (warmup kết thúc, plateau, milestone, cosine schedule);
- nếu dùng adaptive optimizer, có thể log thêm weight decay và các tham số liên quan.

Ví dụ lấy LR hiện tại:

~~~python
def current_lrs(optimizer):
    return [float(group["lr"]) for group in optimizer.param_groups]

print(current_lrs(optimizer))
~~~

Nếu scheduler được gọi sau validation theo epoch, log rõ **lr_used** (LR đã dùng trong epoch vừa qua) và **lr_next** (LR cho epoch tiếp theo). Với OneCycleLR hoặc scheduler theo optimizer step, ghi LR tại đúng step tương ứng; đừng gộp tất cả vào một cột không có quy ước.

### 6.2. Thứ tự gọi scheduler phụ thuộc loại scheduler

Một lịch điển hình:

- **StepLR/CosineAnnealingLR** theo epoch: gọi scheduler.step() ở cuối epoch theo hướng dẫn API; log LR trước và sau.
- **ReduceLROnPlateau:** gọi với validation metric sau khi đo xong validation.
- **OneCycleLR** theo optimizer step: gọi sau mỗi optimizer.step() theo contract của scheduler.
- **Warmup + decay:** ghi rõ số warmup steps, tổng steps và đơn vị tính; thay đổi số bước/epoch có thể làm lịch khác.

Không có một vị trí gọi scheduler áp dụng cho mọi loại. Gọi sai tần suất có thể làm LR giảm quá nhanh, tăng không đúng hoặc lệch một bước.

### 6.3. Đường LR và loss nên đọc cùng nhau

| Mẫu hình | Giả thuyết cần kiểm tra |
| --- | --- |
| Loss spike đúng lúc LR tăng | Warmup/schedule hoặc LR quá lớn |
| Loss chậm lại sau LR giảm mạnh | Có thể schedule đã hạ quá sớm |
| LR bằng 0 trong nhiều bước | Scheduler/config hoặc optimizer group bị cập nhật sai |
| Các group LR khác nhau ngoài dự kiến | Param group bị gán sai hoặc scheduler xử lý nhóm khác nhau |
| LR bình thường nhưng loss phân kỳ | Kiểm tra gradient, dữ liệu, loss, precision và optimizer |

Không suy ra nguyên nhân chỉ từ hai đường cong. Hãy ghép với gradient norm, update norm và thời điểm batch bất thường.

## 7. Tài nguyên: thời gian, throughput, memory và utilization

### 7.1. Thời gian và throughput

Các đại lượng cơ bản:

\[
\text{samples/sec}
=\frac{\text{số mẫu xử lý}}{\text{thời gian thực}},
\qquad
\text{tokens/sec}
=\frac{\text{số token hợp lệ}}{\text{thời gian thực}}.
\]

Có thể log:

- thời gian mỗi epoch và thời gian validation;
- optimizer steps/second;
- images/sec, audio seconds/sec, tokens/sec hoặc graphs/sec;
- thời gian DataLoader chờ batch;
- thời gian forward, backward, optimizer step và checkpoint I/O nếu cần profiling;
- tổng wall-clock tới checkpoint tốt nhất.

Khi batch size hoặc gradient accumulation khác nhau, so sánh cùng số epoch có thể không công bằng. Cần báo cả **optimizer steps, samples/tokens seen và wall-clock budget**.

### 7.2. CUDA thực thi bất đồng bộ

CUDA kernel thường được enqueue bất đồng bộ; đo thời gian Python bằng đồng hồ ngay trước và sau forward có thể chỉ đo thời gian enqueue, không phải thời gian GPU hoàn thành.

Để đo epoch GPU chính xác hơn, đồng bộ ở ranh giới đo:

~~~python
import time
import torch

if device.type == "cuda":
    torch.cuda.synchronize(device)

start = time.perf_counter()

# Chạy một khoảng huấn luyện hoặc validation cần đo.

if device.type == "cuda":
    torch.cuda.synchronize(device)

elapsed_seconds = time.perf_counter() - start
~~~

Không nên gọi synchronize ở **mọi batch** chỉ để log throughput vì nó có thể làm mất overlap giữa CPU và GPU và thay đổi hiệu năng thực tế. Để đo từng đoạn GPU chi tiết, dùng CUDA events hoặc profiler trong khoảng đo có kiểm soát.

### 7.3. Memory: allocated khác reserved

PyTorch CUDA caching allocator có hai khái niệm:

- **memory_allocated:** bộ nhớ GPU đang được tensor/operation giữ.
- **memory_reserved:** vùng bộ nhớ allocator đã giữ từ CUDA để tái sử dụng, có thể lớn hơn allocated.
- **max_memory_allocated:** mức allocated đỉnh kể từ lần reset peak gần nhất.
- **max_memory_reserved:** mức reserved đỉnh.

Ví dụ lấy số liệu:

~~~python
def cuda_memory_stats(device):
    if device.type != "cuda":
        return {
            "allocated_mib": None,
            "reserved_mib": None,
            "peak_allocated_mib": None,
            "peak_reserved_mib": None,
        }

    mib = 1024 ** 2
    return {
        "allocated_mib": torch.cuda.memory_allocated(device) / mib,
        "reserved_mib": torch.cuda.memory_reserved(device) / mib,
        "peak_allocated_mib": torch.cuda.max_memory_allocated(device) / mib,
        "peak_reserved_mib": torch.cuda.max_memory_reserved(device) / mib,
    }
~~~

Trước vùng đo một epoch hoặc một đoạn thử, có thể gọi **torch.cuda.reset_peak_memory_stats(device)**; sau đó đồng bộ và đọc peak. Các số này không đại diện toàn bộ VRAM của tiến trình khác hoặc mức utilization GPU. Muốn đo RAM tiến trình CPU, có thể dùng psutil; muốn xem GPU utilization, power, temperature, cần công cụ hệ thống/NVML phù hợp và ghi rõ tần suất lấy mẫu.

### 7.4. Utilization và bottleneck

GPU utilization thấp không tự động là GPU yếu. Có thể GPU đang chờ:

- DataLoader đọc ảnh/âm thanh hoặc decode;
- CPU augmentation;
- copy dữ liệu host-to-device;
- đồng bộ Python;
- batch quá nhỏ hoặc model quá nhẹ;
- I/O lưu checkpoint/log;
- kernel không phù hợp hoặc phân mảnh bộ nhớ.

Đo **data wait time**, throughput, GPU utilization và CPU usage cùng nhau để khoanh vùng. Không nên tăng num_workers vô hạn: worker quá nhiều có thể tranh CPU/RAM và làm tốc độ giảm.

### 7.5. Chuẩn hóa phép đo hiệu năng

Khi so sánh hai cấu hình, ghi phần cứng, loại GPU/CPU, driver, CUDA, PyTorch, batch size, precision, số worker, input shape/sequence length và warmup. Thực hiện một số bước warmup trước khi đo, dùng cùng khoảng đo, tránh chạy đồng thời workload khác nếu mục tiêu là so hiệu năng.

Đối với distributed training, báo throughput **toàn hệ thống** và từng rank khi cần; memory per GPU không bằng tổng memory. Với dynamic batching hoặc sequence length thay đổi, token throughput có thể hữu ích hơn samples/sec.

## 8. Schema log: giữ số liệu máy đọc được và người đọc được

Một run nên có thư mục riêng, ví dụ:

~~~text
runs/
└── experiment_20261215_seed17/
    ├── config.json
    ├── metrics.csv
    ├── events.jsonl
    ├── best.pt
    ├── last.pt
    └── summary.json
~~~

| Tệp | Nội dung | Mục đích |
| --- | --- | --- |
| config.json | Cấu hình, seed, dữ liệu/split, phiên bản framework và phần cứng | Xác định điều kiện run |
| metrics.csv | Một dòng mỗi epoch hoặc mỗi log interval | Vẽ đường loss, metric, LR và tài nguyên |
| events.jsonl | Sự kiện step, LR change, checkpoint, warning/error | Chẩn đoán thời điểm cụ thể |
| best.pt | Checkpoint được chọn bằng validation | Đánh giá/suy luận |
| last.pt | Trạng thái mới nhất để resume | Tiếp tục run |
| summary.json | Best epoch, metric cuối, thời gian, trạng thái run | Tổng hợp và so sánh |

**CSV** thuận tiện cho bảng và plotting; **JSONL** phù hợp event có schema linh hoạt; TensorBoard hỗ trợ biểu đồ theo scalar/histogram. Có thể dùng nhiều định dạng đồng thời nhưng phải có một nguồn dữ liệu chuẩn và tên trường nhất quán.

Ví dụ một dòng metrics:

~~~json
{
  "epoch": 4,
  "global_step": 1200,
  "samples_seen": 76800,
  "train_loss": 0.284,
  "val_loss": 0.331,
  "val_macro_f1": 0.872,
  "lr_used": [0.0005],
  "lr_next": [0.00025],
  "epoch_seconds": 48.2,
  "samples_per_second": 1593.4,
  "peak_allocated_mib": 4210.0
}
~~~

Các con số trong JSON trên **chỉ minh họa schema**, không phải kết quả của một lần chạy thật. Trường list LR cho phép ghi nhiều parameter groups. Nên bổ sung timestamp UTC, run ID, code/data version và metric definition vào metadata.

## 9. Ví dụ PyTorch: ghi loss, metric, LR và tài nguyên theo epoch

Ví dụ dưới đây là một vòng huấn luyện phân loại đơn nhãn để minh họa cách thu thập số liệu. Model, train_loader, val_loader, optimizer, criterion và device được giả định đã được khởi tạo; phần code không sinh dataset hoặc tải dữ liệu.

### 9.1. Hàm train và evaluate

~~~python
import time
import torch


def current_lrs(optimizer):
    return [float(group["lr"]) for group in optimizer.param_groups]


def train_one_epoch(model, loader, optimizer, criterion, device):
    model.train()
    loss_sum = 0.0
    correct = 0
    sample_count = 0
    start = time.perf_counter()

    for x, y in loader:
        x = x.to(device, non_blocking=True)
        y = y.to(device, non_blocking=True)

        optimizer.zero_grad(set_to_none=True)
        logits = model(x)
        loss = criterion(logits, y)

        if not bool(torch.isfinite(loss)):
            raise FloatingPointError("Non-finite training loss")

        loss.backward()
        optimizer.step()

        batch_size = y.size(0)
        loss_sum += loss.detach().item() * batch_size
        correct += (logits.detach().argmax(dim=1) == y).sum().item()
        sample_count += batch_size

    if device.type == "cuda":
        torch.cuda.synchronize(device)

    elapsed = time.perf_counter() - start
    return {
        "loss": loss_sum / sample_count,
        "accuracy": correct / sample_count,
        "samples": sample_count,
        "seconds": elapsed,
        "samples_per_second": sample_count / max(elapsed, 1e-12),
    }


@torch.no_grad()
def evaluate(model, loader, criterion, device):
    model.eval()
    loss_sum = 0.0
    correct = 0
    sample_count = 0
    start = time.perf_counter()

    for x, y in loader:
        x = x.to(device, non_blocking=True)
        y = y.to(device, non_blocking=True)

        logits = model(x)
        loss = criterion(logits, y)

        if not bool(torch.isfinite(loss)):
            raise FloatingPointError("Non-finite evaluation loss")

        batch_size = y.size(0)
        loss_sum += loss.item() * batch_size
        correct += (logits.argmax(dim=1) == y).sum().item()
        sample_count += batch_size

    if device.type == "cuda":
        torch.cuda.synchronize(device)

    elapsed = time.perf_counter() - start
    return {
        "loss": loss_sum / sample_count,
        "accuracy": correct / sample_count,
        "samples": sample_count,
        "seconds": elapsed,
    }
~~~

Hàm trên giả định criterion trả **mean loss theo sample**. Nếu criterion có ignore_index, pixel/token-level reduction hoặc sample weights, cần thay công thức cộng loss và mẫu số theo số đơn vị hợp lệ. Đoạn accuracy chỉ dành cho classification single-label; các nhiệm vụ khác phải thay bằng metric đúng contract.

### 9.2. Ghi CSV và JSON config

~~~python
import csv
import json
from pathlib import Path


run_dir = Path("runs/example_seed17")
run_dir.mkdir(parents=True, exist_ok=False)

config = {
    "seed": 17,
    "optimizer": "AdamW",
    "criterion": "CrossEntropyLoss",
    "batch_size": 64,
    "device": str(device),
    "torch_version": torch.__version__,
    "metric": {
        "primary": "accuracy",
        "averaging": "micro",
    },
}
(run_dir / "config.json").write_text(
    json.dumps(config, indent=2),
    encoding="utf-8",
)

columns = [
    "epoch", "global_step", "samples_seen",
    "train_loss", "train_accuracy",
    "val_loss", "val_accuracy",
    "lr_used", "lr_next",
    "train_seconds", "val_seconds",
    "samples_per_second",
    "peak_allocated_mib", "peak_reserved_mib",
]

metrics_path = run_dir / "metrics.csv"
with metrics_path.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=columns)
    writer.writeheader()
~~~

Tạo thư mục mới với **exist_ok=False** để tránh vô tình ghi đè một run cũ. Nếu muốn resume, cần mở đúng run và xác minh checkpoint/config; không tái sử dụng thư mục cũ như một run mới.

### 9.3. Vòng lặp epoch và log learning rate

~~~python
import torch


global_step = 0
samples_seen = 0
best_val_loss = float("inf")

for epoch in range(1, num_epochs + 1):
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats(device)

    # LR này đã được dùng trong epoch hiện tại.
    lr_used = current_lrs(optimizer)

    train_metrics = train_one_epoch(
        model, train_loader, optimizer, criterion, device
    )
    val_metrics = evaluate(
        model, val_loader, criterion, device
    )

    global_step += len(train_loader)
    samples_seen += train_metrics["samples"]

    # Ví dụ scheduler theo epoch, nhận validation loss.
    scheduler.step(val_metrics["loss"])
    lr_next = current_lrs(optimizer)

    if device.type == "cuda":
        torch.cuda.synchronize(device)
        mib = 1024 ** 2
        memory = {
            "peak_allocated_mib":
                torch.cuda.max_memory_allocated(device) / mib,
            "peak_reserved_mib":
                torch.cuda.max_memory_reserved(device) / mib,
        }
    else:
        memory = {
            "peak_allocated_mib": None,
            "peak_reserved_mib": None,
        }

    row = {
        "epoch": epoch,
        "global_step": global_step,
        "samples_seen": samples_seen,
        "train_loss": train_metrics["loss"],
        "train_accuracy": train_metrics["accuracy"],
        "val_loss": val_metrics["loss"],
        "val_accuracy": val_metrics["accuracy"],
        "lr_used": json.dumps(lr_used),
        "lr_next": json.dumps(lr_next),
        "train_seconds": train_metrics["seconds"],
        "val_seconds": val_metrics["seconds"],
        "samples_per_second": train_metrics["samples_per_second"],
        **memory,
    }

    with metrics_path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writerow(row)

    if val_metrics["loss"] < best_val_loss:
        best_val_loss = val_metrics["loss"]
        torch.save(
            {
                "epoch": epoch,
                "global_step": global_step,
                "model": model.state_dict(),
                "optimizer": optimizer.state_dict(),
                "scheduler": scheduler.state_dict(),
                "best_val_loss": best_val_loss,
            },
            run_dir / "best.pt",
        )
~~~

**Các giả định cần điều chỉnh trước khi dùng trong dự án:**

- Đoạn này giả định scheduler nhận validation loss và được gọi **mỗi epoch**, ví dụ ReduceLROnPlateau. Với scheduler theo optimizer step, phải chuyển lời gọi vào vị trí tương ứng.
- global_step ở đây bằng tổng số batch của mỗi epoch; nó đúng khi **mỗi batch có đúng một optimizer update**, không có gradient accumulation hoặc batch bị skip. Nếu có accumulation/AMP overflow, tăng global_step theo số lần optimizer thực sự cập nhật.
- samples_seen cộng số mẫu của loader; với distributed sampler, cần quy ước tránh đếm lặp hoặc bỏ sót padding samples.
- peak memory được reset đầu epoch và đọc sau train+validation; nếu muốn đo riêng train, đọc peak trước validation hoặc dùng vùng đo riêng.
- Checkpoint ví dụ lưu model/optimizer/scheduler ở cuối epoch; để resume đầy đủ còn cần seed/RNG, sampler và các trạng thái khác theo yêu cầu.

### 9.4. Ghi step-level event và TensorBoard

Nếu cần xem loss/LR theo optimizer step, log theo chu kỳ:

~~~python
from torch.utils.tensorboard import SummaryWriter

writer = SummaryWriter(log_dir=str(run_dir / "tensorboard"))

# Trong train loop, sau optimizer.step() thành công:
writer.add_scalar("train/batch_loss", float(loss.detach()), global_step)
for group_index, group in enumerate(optimizer.param_groups):
    writer.add_scalar(
        f"optimizer/lr_group_{group_index}",
        group["lr"],
        global_step,
    )

# Cuối epoch:
writer.add_scalar("train/epoch_loss", train_metrics["loss"], epoch)
writer.add_scalar("validation/loss", val_metrics["loss"], epoch)
writer.add_scalar("validation/accuracy", val_metrics["accuracy"], epoch)
writer.flush()

# Khi run kết thúc:
writer.close()
~~~

Ở code trên, **global_step phải được cập nhật theo optimizer update thực tế**. Nếu log batch loss trước step, ghi rõ giá trị loss tương ứng với tham số trước cập nhật. Với mixed precision, nếu scaler bỏ qua một optimizer step do overflow, cần có chính sách step counter nhất quán và có thể log số lần step bị skip.

## 10. Checkpoint và khả năng resume

Có hai mục tiêu khác nhau:

- **Best checkpoint:** trọng số ở epoch/bước có validation metric tốt nhất theo tiêu chí đã chọn. Dùng để đánh giá cuối hoặc suy luận.
- **Last checkpoint:** trạng thái gần nhất để tiếp tục huấn luyện khi job bị dừng hoặc cần nối run.

Nếu chỉ lưu model weights, ta có thể nạp mô hình để inference nhưng **không tiếp tục chính xác quỹ đạo optimizer**. Để resume ở ranh giới epoch, thường lưu:

| Trạng thái | Lý do |
| --- | --- |
| Model state_dict | Trọng số hiện tại |
| Optimizer state_dict | Moment/step của Adam, momentum của SGD |
| Scheduler state_dict | Vị trí hiện tại của lịch LR |
| Epoch/global step/samples seen | Khôi phục bộ đếm và vị trí quy trình |
| AMP GradScaler state | Tiếp tục dynamic loss scaling |
| RNG Python/NumPy/PyTorch/CUDA | Tái hiện các quyết định ngẫu nhiên |
| Sampler/DataLoader state (khi cần) | Tiếp tục đúng thứ tự mẫu, đặc biệt giữa epoch |
| Best metric và checkpoint selection | Tiếp tục chọn checkpoint theo cùng tiêu chí |

Ví dụ lưu thêm RNG:

~~~python
import random
import numpy as np
import torch

checkpoint = {
    "model": model.state_dict(),
    "optimizer": optimizer.state_dict(),
    "scheduler": scheduler.state_dict(),
    "epoch": epoch,
    "global_step": global_step,
    "python_rng": random.getstate(),
    "numpy_rng": np.random.get_state(),
    "torch_rng": torch.get_rng_state(),
}

if torch.cuda.is_available():
    checkpoint["cuda_rng"] = torch.cuda.get_rng_state_all()

torch.save(checkpoint, run_dir / "last.pt")
~~~

Đoạn trên minh họa trạng thái cơ bản. Nếu dùng GradScaler, sampler tùy chỉnh, augmentation có generator riêng, distributed training hoặc mid-epoch checkpoint, phải lưu thêm state tương ứng. Tái lập bit-for-bit còn phụ thuộc phiên bản phần mềm, kernel và phần cứng; có checkpoint đầy đủ không tự bảo đảm mọi môi trường sẽ cho kết quả giống hệt.

## 11. Trực quan hóa và diễn giải đường cong

### 11.1. Loss và metric theo epoch

Một dashboard tối thiểu nên có:

1. Train loss và validation loss trên cùng biểu đồ, kèm ghi chú định nghĩa.
2. Metric chính theo epoch và metric theo lớp/nhóm khi cần.
3. Learning rate của từng parameter group theo global step hoặc epoch.
4. Gradient norm/update ratio nếu cần chẩn đoán.
5. Thời gian/epoch, throughput và memory peak.

Không làm mượt đến mức che spike. Nếu dùng moving average hoặc EMA, hiển thị cả raw curve hoặc cho phép xem giá trị gốc. Trục y log có thể hữu ích khi loss giảm nhiều bậc độ lớn, nhưng phải ghi rõ.

### 11.2. Các mẫu hình thường gặp

| Hình dạng đường cong | Diễn giải có thể có | Phép kiểm tra tiếp |
| --- | --- | --- |
| Train loss giảm, val loss giảm | Học và tổng quát hóa đang tiến triển | Theo dõi metric và điểm dừng |
| Train loss giảm, val loss tăng | Overfitting hoặc shift/eval mismatch | Kiểm tra split, preprocessing, model.eval, early stopping |
| Cả train và val loss đứng yên | LR, gradient, nhãn, loss hoặc capacity | Overfit một batch, log grad/update norm |
| Batch loss nhiễu, epoch loss giảm | Nhiễu minibatch bình thường | Xem moving window và eval trên tập cố định |
| Loss spike theo chu kỳ | LR schedule, sampler, augmentation hoặc batch đặc biệt | Ghép timestamp với LR, batch stats, scaler |
| Loss NaN/Inf | Dữ liệu hoặc phép toán số học hỏng | Tìm tensor đầu tiên non-finite |
| LR giảm nhưng loss không đổi | LR có thể quá nhỏ hoặc gradient bị chặn | Log LR thật, update norm, requires_grad |
| GPU utilization thấp, epoch chậm | DataLoader/CPU/I/O hoặc đồng bộ | Đo data wait, CPU, transfer và profiler |
| GPU memory tăng dần qua step | Có thể giữ graph/tensor hoặc cache có chủ đích | Kiểm tra retain_graph, list chứa tensor có grad, memory allocated/reserved |
| Train metric tốt, test xấu | Leakage, test shift hoặc tuning quá mức validation | Kiểm tra split, corpus version và giao thức |

Không kết luận nguyên nhân chỉ từ biểu đồ. Một dấu hiệu thường có nhiều giả thuyết; hãy ghi **một giả thuyết, một phép đo, một thay đổi có kiểm soát**.

### 11.3. Ví dụ chẩn đoán kết hợp nhiều đường

Giả sử ở epoch 8, validation loss bắt đầu tăng, train loss vẫn giảm, LR không đổi, memory ổn định. Đây là mẫu hình phù hợp với **overfitting** hơn là memory leak. Kiểm tra thêm metric theo nhóm, train-eval loss, checkpoint epoch tốt nhất và split. Nếu validation loss tăng cùng lúc một nhóm dữ liệu mới xuất hiện, có thể là **distribution shift** hoặc lỗi pipeline.

Ngược lại, nếu loss spike đúng lúc LR tăng, gradient norm tăng gấp 100 lần và nhiều run thất bại cùng bước, ưu tiên kiểm tra schedule/LR và gradient thay vì lập tức thêm augmentation.

## 12. Logging theo từng miền dữ liệu

| Miền | Đơn vị throughput hữu ích | Metric bổ sung nên theo dõi | Tài nguyên/đặc thù |
| --- | --- | --- | --- |
| Ảnh | images/sec, megapixels/sec | Accuracy/F1, mAP, Dice, IoU | GPU memory theo resolution, CPU decode/augmentation |
| Âm thanh | audio seconds/sec, frames/sec | WER/CER, event F1, latency theo clip | Resampling, feature extraction, sequence length |
| Văn bản | non-padding tokens/sec | Token CE, perplexity, task F1/EM | Padding ratio, attention memory, context length |
| Chuỗi thời gian | windows/sec, forecast steps/sec | MAE/RMSE theo horizon | Data leakage theo thời gian, số feature và cửa sổ |
| Đồ thị | graphs/sec, nodes/sec, edges/sec | Node/graph F1, link AUC/AP | Bậc nút, graph size, sparse memory, sampling |

**Văn bản:** token throughput nên dùng số token không padding nếu mục tiêu đo lượng công việc hữu ích; ghi padding ratio vì attention cost phụ thuộc sequence length. Với batch có độ dài biến thiên, cùng số sequences không đồng nghĩa cùng FLOPs.

**Đồ thị:** graphs/sec không đủ nếu graph size chênh lệch lớn; nên ghi nodes/sec, edges/sec và phân bố kích thước. Với neighbor sampling, ghi fanout, số nút/cạnh sampled và chi phí tạo subgraph.

**Chuỗi thời gian:** metric theo forecast horizon có thể cho thấy mô hình tốt ở bước gần nhưng kém ở bước xa; không chỉ ghi MAE trung bình toàn horizon.

## 13. So sánh run và báo cáo kết quả

### 13.1. Mỗi run phải có danh tính

Các trường tối thiểu:

- run_id, timestamp bắt đầu/kết thúc, trạng thái completed/failed/interrupted;
- commit/code version và config;
- dataset version, split ID hoặc checksum phù hợp;
- seed dữ liệu, seed model, seed sampler/augmentation;
- framework, Python, driver/CUDA, thiết bị, precision;
- optimizer, scheduler, batch/effective batch, số epoch/steps;
- metric chọn checkpoint, best epoch/step, metric cuối;
- thời gian, throughput, memory peak và log lỗi.

Không ghi API key, token, dữ liệu cá nhân hoặc nội dung mẫu nhạy cảm vào log. Với dữ liệu hạn chế truy cập, dùng ID/hash được phép và lưu tham chiếu tới kho dữ liệu có quyền kiểm soát.

### 13.2. So sánh công bằng

Khi so optimizer, batch size hoặc kiến trúc:

- Cùng split và preprocessing; metric tính cùng quy tắc.
- Báo cùng **số samples/tokens seen**, số optimizer steps và/hoặc wall-clock budget; không chỉ cùng epoch.
- Ghi LR schedule thực tế, effective batch và gradient accumulation.
- So nhiều seed và báo mean ± SD hoặc khoảng bất định phù hợp.
- Đo latency trên cùng phần cứng, warmup và batch protocol.
- Nếu một run dùng early stopping, ghi tiêu chí validation và best step.

Một mô hình có metric cao hơn sau 100 epoch nhưng tiêu tốn gấp 5 lần thời gian không tự động là lựa chọn tốt hơn. Nên báo **metric theo ngân sách** và chi phí triển khai.

### 13.3. Bảng báo cáo giả định

Các con số sau chỉ minh họa cách trình bày, **không phải kết quả thực nghiệm**:

| Run | Best val macro-F1 ↑ | Best epoch | Train time ↓ | Peak GPU allocated ↓ |
| --- | ---: | ---: | ---: | ---: |
| baseline_seed1 | 0,842 | 18 | 12,4 phút | 4,1 GiB |
| baseline_seed2 | 0,836 | 21 | 12,1 phút | 4,0 GiB |
| baseline_seed3 | 0,849 | 17 | 12,6 phút | 4,1 GiB |

Mean macro-F1 là:

\[
\bar m=\frac{0{,}842+0{,}836+0{,}849}{3}
\approx0{,}8423.
\]

Độ lệch chuẩn mẫu có thể tính từ ba giá trị trên; **3 seed là ít** để khẳng định độ ổn định mạnh. Không diễn giải mean ± SD thành CI 95% nếu chưa tính khoảng tin cậy theo phương pháp phù hợp.

## 14. Ví dụ TensorBoard và cảnh báo

Ngoài CSV, TensorBoard có thể hiển thị scalar theo step:

~~~python
from torch.utils.tensorboard import SummaryWriter

writer = SummaryWriter("runs/experiment_seed17/tensorboard")

# Sau một optimizer update:
writer.add_scalar("train/loss_step", float(loss.detach()), global_step)

# Cuối epoch:
writer.add_scalar("train/loss_epoch", train_metrics["loss"], epoch)
writer.add_scalar("validation/loss", val_metrics["loss"], epoch)
writer.add_scalar("validation/accuracy", val_metrics["accuracy"], epoch)

for i, group in enumerate(optimizer.param_groups):
    writer.add_scalar(f"optimizer/lr_group_{i}", group["lr"], global_step)

writer.flush()
writer.close()
~~~

Có thể tạo cảnh báo khi:

- loss/metric không hữu hạn;
- learning rate bằng 0 ngoài dự kiến;
- throughput giảm mạnh so với baseline;
- memory allocated tăng liên tục;
- validation metric không cải thiện trong số epoch định trước;
- checkpoint không được ghi hoặc dung lượng đĩa gần đầy.

Ngưỡng cảnh báo cần dựa trên baseline của dự án. Không nên đặt cảnh báo “GPU utilization dưới 90% là lỗi” vì workload nhỏ hoặc DataLoader pipeline có thể khiến GPU không cần luôn chạy tối đa.

## 15. Bài thực hành và tự đối chiếu

### 15.1. Đề bài

1. Một epoch có 3 batch: 100 mẫu loss 0,2; 100 mẫu loss 0,4; 20 mẫu loss 0,8. Tính epoch loss đúng trọng số. So với trung bình đơn giản của ba batch.
2. Một run dùng gradient accumulation 4 micro-batch rồi mới optimizer.step(). Sau 100 micro-batch, có bao nhiêu optimizer steps nếu không batch nào bị skip? Vì sao global step không nên tăng 100?
3. Scheduler ReduceLROnPlateau được gọi sau validation mỗi epoch. Cần log những giá trị LR nào để biết LR đã dùng và LR sắp dùng?
4. Validation macro-F1 của mỗi batch được tính rồi lấy trung bình số học. Vì sao cách này có thể sai? Nên làm gì?
5. Một epoch đo bằng perf_counter mất 30 giây, nhưng khi bỏ torch.cuda.synchronize thì chỉ còn 8 giây. Vì sao? Có nên bỏ synchronize để báo tốc độ GPU không?
6. PyTorch báo memory_allocated 6 GiB và memory_reserved 9 GiB. Có thể kết luận model đang dùng tensor 9 GiB không? Giải thích.
7. Train loss giảm, validation loss tăng từ epoch 10; LR không đổi, memory ổn định. Những giả thuyết nào nên kiểm tra trước khi đổi optimizer?
8. GPU utilization thấp và samples/sec thấp. Nêu ba đại lượng cần đo để phân biệt GPU bottleneck với DataLoader bottleneck.
9. Với mô hình ngôn ngữ có padding, batch có 4.096 token trong tensor nhưng chỉ 2.700 token hợp lệ. Khi báo tokens/sec, nên dùng con số nào và cần ghi thêm gì?
10. Một nhóm so run A và B cùng 20 epoch nhưng batch size lần lượt 32 và 256. Vì sao chưa chắc so sánh công bằng? Nên báo thêm đại lượng nào?
11. Best checkpoint theo validation loss ở epoch 12, nhưng last checkpoint ở epoch 20. Khác biệt giữa hai tệp và trường hợp dùng mỗi tệp?
12. Một log chỉ có accuracy cuối và learning rate ban đầu. Hãy liệt kê ít nhất sáu trường còn thiếu để chẩn đoán run.

### 15.2. Tự đối chiếu

1. Tổng loss có trọng số = \(100(0,2)+100(0,4)+20(0,8)=76\); tổng mẫu 220; epoch loss = \(76/220\approx0,3455\). Trung bình batch đơn giản = \((0,2+0,4+0,8)/3\approx0,4667\), sai vì batch cuối nhỏ hơn.
2. Có \(100/4=25\) optimizer steps (giả sử không có accumulation remainder). Global step đếm cập nhật tham số; micro-step đếm lần forward/backward.
3. Ghi **lr_used** trước epoch hoặc tại các optimizer steps đã dùng, và **lr_next** sau scheduler.step(validation_loss). Ghi scheduler name, config và epoch/global step.
4. Macro-F1 phi tuyến theo confusion counts; batch thiếu lớp có thể làm F1 không ổn định. Tích lũy dự đoán/nhãn hoặc confusion matrix toàn validation rồi tính macro-F1 một lần.
5. CUDA thực thi bất đồng bộ; đồng hồ Python có thể dừng trước khi kernel GPU hoàn tất. Bỏ synchronize không cho thời gian GPU hoàn thành; đo có warmup và đồng bộ ở ranh giới vùng đo, không đồng bộ mỗi batch trong run thông thường.
6. Không. allocated là bộ nhớ đang được tensor sử dụng; reserved là vùng caching allocator giữ để tái sử dụng và thường lớn hơn allocated. Cần phân biệt thêm peak và bộ nhớ toàn thiết bị.
7. Overfitting, distribution shift, eval mode/preprocessing không nhất quán, leakage hoặc metric/loss khác định nghĩa. Xem train-eval loss, split, model.eval, metric theo nhóm và checkpoint tốt nhất.
8. DataLoader wait time/CPU usage, GPU utilization/SM activity và thời gian transfer/step; có thể dùng profiler để phân tách decode, forward, backward, optimizer.
9. Dùng **2.700 non-padding tokens** để báo useful tokens/sec, đồng thời ghi padded tokens và padding ratio. Với FLOPs/attention, độ dài tensor padded vẫn có thể ảnh hưởng chi phí.
10. Cùng epoch không có cùng optimizer steps hoặc số mẫu/token đã xử lý. Báo global optimizer steps, samples/tokens seen, wall-clock budget, effective batch, LR schedule và throughput.
11. best.pt là checkpoint được chọn theo tiêu chí validation tại epoch 12; last.pt là trạng thái gần nhất epoch 20 để resume. Dùng best để đánh giá/inference theo protocol; dùng last để tiếp tục huấn luyện.
12. Ví dụ: train/validation loss theo epoch, metric chính và định nghĩa, LR từng param group theo thời gian, global step, seed, split/dataset version, optimizer/scheduler, batch/effective batch, thời gian/throughput, memory, framework/device, checkpoint và lỗi/nonfinite count.

## 16. Checklist xây dựng hệ thống theo dõi training

- [ ] Có run ID và lưu cấu hình, seed, phiên bản code/dữ liệu, framework và phần cứng.
- [ ] Định nghĩa rõ epoch, micro-step, optimizer step, global step và samples/tokens seen.
- [ ] Tổng hợp loss theo đúng số mẫu/token hợp lệ hoặc tổng trọng số.
- [ ] Log train batch/epoch, train-eval, validation và task metrics theo đúng protocol.
- [ ] Metric như macro-F1/AUROC/NDCG được tính trên đơn vị phù hợp, không trung bình batch sai cách.
- [ ] Log LR thực dùng của từng param group và LR kế tiếp sau scheduler; ghi tần suất scheduler.
- [ ] Đo thời gian, throughput, GPU memory allocated/reserved/peak và tài nguyên hệ thống liên quan.
- [ ] Biết CUDA bất đồng bộ; đo bằng đồng bộ/event có kiểm soát và không làm chậm run không cần thiết.
- [ ] Có best và last checkpoint; resume lưu optimizer/scheduler/RNG/sampler khi cần.
- [ ] Dashboard giữ raw values; smoothing chỉ phục vụ quan sát và có chú thích.
- [ ] So sánh run theo split, budget, metric, seed và thiết bị công bằng.
- [ ] Không ghi dữ liệu nhạy cảm hoặc secret vào event/log; kết luận không vượt quá bằng chứng.

**Kết luận:** Ghi nhận training không chỉ để vẽ loss curve. Một quy trình tốt liên kết **chất lượng dự đoán**, **động lực cập nhật** và **chi phí tài nguyên** trên cùng trục thời gian. Khi loss, metric, learning rate, step count, throughput và memory được định nghĩa rõ, người huấn luyện có thể phát hiện lỗi sớm, so sánh kiến trúc/optimizer công bằng, khôi phục run và giải thích kết quả bằng bằng chứng thay vì chỉ nhìn một con số cuối.
