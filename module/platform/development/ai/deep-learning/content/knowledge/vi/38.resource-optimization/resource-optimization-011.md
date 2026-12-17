# Theo dõi mức tiêu thụ tài nguyên và giới hạn thực nghiệm phù hợp

Trong **AI_DEEP_LEARNING**, huấn luyện và đánh giá mạng nơ-ron tiêu thụ nhiều loại tài nguyên: thời gian CPU, năng lực tính toán GPU, bộ nhớ RAM/VRAM, lưu trữ, băng thông mạng và điện năng. Một thí nghiệm có thể hết VRAM dù GPU chưa dùng hết năng lực tính toán; cũng có thể GPU utilization thấp vì DataLoader không cung cấp dữ liệu kịp thời.

Theo dõi tài nguyên giúp xác định bottleneck, dự báo chi phí, đặt giới hạn an toàn và so sánh hiệu quả giữa các cấu hình. Mục tiêu không phải chỉ làm GPU chạy ở mức utilization cao nhất, mà là hoàn thành workload với chất lượng mô hình, thời gian, chi phí và độ ổn định phù hợp.

Bài học này trình bày các chỉ số cần theo dõi, cách đo bằng PyTorch và công cụ hệ thống, cách thiết kế benchmark công bằng, đặt resource budget và lựa chọn biện pháp tối ưu khi chạm giới hạn thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt CPU utilization, GPU utilization, memory usage, throughput và latency.
2. Theo dõi RAM, VRAM, CPU, GPU, storage và network trong quá trình huấn luyện.
3. Phân biệt PyTorch allocated memory với reserved memory và memory do tiến trình khác sử dụng.
4. Dùng torch.cuda và torch.profiler để đo bộ nhớ, thời gian và operator bottlenecks.
5. Nhận diện compute-bound, memory-bound, data-bound và communication-bound workloads.
6. Ước lượng bộ nhớ mô hình, optimizer, gradient, activation và DataLoader.
7. Đặt giới hạn VRAM, RAM, thời gian chạy, lưu trữ và số lần thử nghiệm.
8. Thiết kế benchmark có warmup, synchronization, lặp lại và báo cáo thống kê.
9. Chọn biện pháp tối ưu tài nguyên mà vẫn theo dõi chất lượng mô hình.
10. Viết báo cáo thực nghiệm có đủ cấu hình, số đo và giới hạn tái lập.

## 1. Các nhóm tài nguyên trong một thí nghiệm deep learning

### 1.1. CPU và hệ thống RAM

CPU thực hiện tiền xử lý, giải mã dữ liệu, tạo batch, điều phối kernel, augmentation và nhiều thao tác phụ trợ. RAM chứa dataset cache, batch đang chờ, object Python, worker processes và các buffer.

Các chỉ số thường theo dõi:

- CPU utilization tổng và theo core.
- RAM đang dùng, RAM khả dụng và peak resident set size (RSS) của tiến trình.
- Số worker DataLoader và mức tiêu thụ RAM của từng worker.
- Thời gian chờ dữ liệu và thời gian CPU chuẩn bị batch.

CPU utilization tổng thấp không nhất thiết có nghĩa CPU còn dư: một luồng đơn có thể đã bão hòa một core trong khi các core khác rảnh.

### 1.2. GPU compute và VRAM

GPU thực hiện các phép toán tensor như convolution, matrix multiplication, attention và gradient computation. VRAM lưu model parameters, gradients, optimizer states, activations, input batches, temporary workspaces và CUDA context.

Các chỉ số:

- **GPU utilization:** tỷ lệ thời gian GPU bận thực hiện công việc trong khoảng lấy mẫu của công cụ giám sát.
- **Memory used:** VRAM đang được hệ thống/tiến trình sử dụng.
- **Power draw:** công suất tức thời, thường tính bằng watt.
- **Temperature và clock:** trạng thái nhiệt và xung nhịp có thể ảnh hưởng throughput.
- **Peak memory:** mức bộ nhớ cao nhất trong một khoảng chạy.

GPU utilization cao không chứng minh workload hiệu quả; một kernel có thể bận nhưng throughput thấp do memory access kém, tensor shape không phù hợp hoặc đồng bộ thường xuyên. Ngược lại, utilization thấp có thể do CPU hoặc storage không cấp dữ liệu kịp.

### 1.3. Storage và network

Storage cung cấp dữ liệu, checkpoint, cache và log. Network có thể truyền dữ liệu từ remote storage hoặc đồng bộ gradient giữa các GPU/máy.

Theo dõi:

- Read/write throughput và IOPS.
- Thời gian chờ đọc file hoặc giải nén.
- Dung lượng dataset, cache, checkpoint và log.
- Network throughput, latency và lỗi truyền dữ liệu.
- Thời gian all-reduce/communication trong distributed training.

### 1.4. Thời gian, throughput và latency

- **Step time:** thời gian cho một optimizer step hoặc một training iteration theo định nghĩa được nêu rõ.
- **Throughput:** số đơn vị dữ liệu xử lý mỗi giây, ví dụ images/s, samples/s hoặc tokens/s.
- **Latency:** thời gian xử lý một request hoặc một batch; cần nêu batch size và percentile.
- **Time-to-quality:** thời gian đạt một mức chất lượng đã xác định.
- **Energy per sample:** năng lượng tiêu thụ chia cho số mẫu xử lý, nếu có phép đo điện năng đủ tin cậy.

Đối với mô hình ngôn ngữ, tokens/s thường có ý nghĩa hơn samples/s vì số token mỗi sample có thể khác nhau. Với inference, nên báo latency p50/p95/p99 cùng batch size thay vì chỉ nêu throughput trung bình.

## 2. Đọc và diễn giải các chỉ số bộ nhớ

### 2.1. RAM: used, available và RSS

- **System used memory:** bộ nhớ RAM hệ thống đang sử dụng; cách tính cache/buffer có thể khác giữa công cụ và hệ điều hành.
- **Available memory:** lượng RAM hệ thống còn có thể cấp cho tiến trình mà không cần swap mạnh.
- **RSS (resident set size):** số trang bộ nhớ vật lý hiện đang resident cho một tiến trình; tổng RSS của tiến trình cha và worker cần được xem xét khi DataLoader tạo nhiều process.

Một tiến trình có RSS tăng đều qua từng step có thể đang giữ tham chiếu tới tensor, batch hoặc object không cần thiết. Tuy nhiên, RSS không phải phép đo chính xác riêng cho tensor model vì nó còn bao gồm runtime và các thư viện.

### 2.2. VRAM: allocated và reserved trong PyTorch

PyTorch CUDA caching allocator phân biệt:

- torch.cuda.memory_allocated(): bộ nhớ tensor đang được allocator cấp phát và còn được sử dụng.
- torch.cuda.memory_reserved(): tổng vùng bộ nhớ allocator đã giữ từ CUDA, bao gồm phần đang dùng và phần cache để tái sử dụng.
- torch.cuda.max_memory_allocated(): peak bộ nhớ tensor được cấp phát kể từ lần reset peak gần nhất.
- torch.cuda.max_memory_reserved(): peak vùng allocator đã giữ.

Do caching allocator, reserved có thể lớn hơn allocated mà không đồng nghĩa có memory leak. nvidia-smi hiển thị mức bộ nhớ GPU của tiến trình theo góc nhìn hệ thống, có thể gồm CUDA context và allocation ngoài PyTorch allocator.

### 2.3. Memory fragmentation

Tổng reserved memory còn trống không bảo đảm có một block liên tục đủ lớn cho allocation kế tiếp. Thay đổi tensor shapes liên tục, sequence lengths khác nhau hoặc workload có allocation pattern không ổn định có thể làm tăng fragmentation.

Khi gặp CUDA out of memory (OOM), hãy xem cả:

- Requested allocation size.
- Allocated và reserved memory.
- Tổng VRAM và tiến trình khác.
- Tensor shapes/sequence lengths ở batch lỗi.
- Peak memory theo từng giai đoạn forward, backward và optimizer step.

Không nên gọi empty_cache() sau mọi iteration để «sửa» OOM. Nó chỉ trả lại các block cache chưa dùng cho CUDA; không giải phóng tensor còn được tham chiếu và có thể làm giảm hiệu năng vì phải cấp phát lại.

## 3. Ước lượng ngân sách bộ nhớ

### 3.1. Những thành phần chiếm VRAM

Một mô hình huấn luyện thường cần bộ nhớ cho:

1. Model parameters.
2. Gradients.
3. Optimizer states, ví dụ hai moving averages của Adam.
4. Activations cần lưu cho backward.
5. Temporary tensors và kernel workspaces.
6. Input batches, labels và buffers.
7. CUDA context, communication buffers và allocator overhead.

Với \(P\) tham số FP32 và Adam lưu hai moment FP32, một ước lượng thô cho weights, gradients và hai optimizer moments là:

\[
M_{\mathrm{core}}\approx
P(4+4+4+4)=16P\text{ bytes}.
\]

Đây chỉ là ước lượng phần trạng thái cốt lõi. Nó chưa gồm activations, temporary buffers, CUDA context, master weights hoặc các bản sao bổ sung. Optimizer khác, precision khác và sharding có thể làm con số thay đổi đáng kể.

### 3.2. Activation memory

Activation memory phụ thuộc vào:

- Per-device batch size.
- Input resolution hoặc sequence length.
- Hidden dimensions và số layer.
- Attention implementation.
- Số activation cần giữ để backward.
- Các nhánh hoặc skip connections.

Với Transformer attention chuẩn, một số intermediate có thể tăng theo bình phương sequence length trong từng layer. Vì vậy, tăng sequence length gấp đôi có thể làm một số tensor attention tăng gần bốn lần, tùy kiến trúc và kernel.

### 3.3. RAM của DataLoader

RAM có thể tăng theo số worker, số batch prefetch và kích thước batch sau decode/augmentation. Một ước lượng lập kế hoạch đơn giản:

\[
M_{\mathrm{loader}}\approx
N_{\mathrm{workers}}\times
N_{\mathrm{prefetch}}\times
M_{\mathrm{batch}}.
\]

Đây chỉ là ước lượng cho các batch đang được chuẩn bị; thực tế còn có process overhead, dataset replicas, decoded buffers và pinned-memory copies. Dataset object lớn có thể bị nhân bản hoặc làm tăng memory footprint theo cách phụ thuộc nền tảng và cách worker truy cập dữ liệu.

### 3.4. Headroom

Không đặt budget bằng đúng tổng VRAM/RAM danh nghĩa. Cần để lại headroom cho:

- CUDA context và runtime.
- Kernel workspaces và allocation đột biến.
- Validation hoặc checkpointing.
- Các tiến trình dùng chung thiết bị.
- Batch/sequence length cực đại hợp lệ.

Mức headroom phù hợp phụ thuộc workload và môi trường dùng chung; cần xác định từ peak measurements và stress tests thay vì áp một tỷ lệ cố định cho mọi dự án.

## 4. Công cụ giám sát hệ thống

### 4.1. NVIDIA System Management Interface

nvidia-smi cung cấp thông tin GPU, memory, utilization, temperature, power, clock và tiến trình đang dùng GPU. Có thể xem trạng thái tức thời hoặc lấy mẫu định kỳ trong lúc training.

Ví dụ lệnh:

```powershell
nvidia-smi
nvidia-smi --query-gpu=name,utilization.gpu,utilization.memory,memory.used,memory.total,power.draw,temperature.gpu --format=csv
nvidia-smi -l 1
```

Các trường có thể khác nhau theo GPU, driver và phiên bản công cụ. Một số metric chỉ được hỗ trợ trên một số thiết bị. nvidia-smi hữu ích cho giám sát hệ thống nhưng không thay thế profiler theo operator hoặc bộ đo trong ứng dụng.

### 4.2. CPU và RAM

Có thể dùng Task Manager/Resource Monitor trên Windows, top/htop trên Linux hoặc thư viện psutil trong Python để theo dõi process CPU và RSS. Khi dùng DataLoader nhiều worker, nên quan sát cả process con chứ không chỉ tiến trình training chính.

### 4.3. Log theo thời gian

Ghi các metric theo timestamp và global step giúp đối chiếu:

- Khi nào VRAM tăng đột biến?
- GPU utilization giảm trước hay sau khi DataLoader chậm?
- Throughput giảm khi temperature hoặc power thay đổi?
- RAM có tăng theo số step hay tăng theo số worker?
- Thời gian all-reduce tăng khi số GPU hoặc kích thước model thay đổi?

Chỉ một snapshot đầu hoặc cuối thí nghiệm thường không đủ để tìm bottleneck.

## 5. Theo dõi bộ nhớ bằng PyTorch

### 5.1. Snapshot CUDA memory

```python
import torch

def cuda_memory_snapshot(device=None):
    if not torch.cuda.is_available():
        return {"cuda_available": False}

    if device is None:
        device = torch.cuda.current_device()

    torch.cuda.synchronize(device)
    free_bytes, total_bytes = torch.cuda.mem_get_info(device)

    return {
        "cuda_available": True,
        "allocated_mb": torch.cuda.memory_allocated(device) / 2**20,
        "reserved_mb": torch.cuda.memory_reserved(device) / 2**20,
        "peak_allocated_mb": torch.cuda.max_memory_allocated(device) / 2**20,
        "peak_reserved_mb": torch.cuda.max_memory_reserved(device) / 2**20,
        "device_free_mb": free_bytes / 2**20,
        "device_total_mb": total_bytes / 2**20,
    }
```

torch.cuda.synchronize() chờ các CUDA operations đã xếp hàng hoàn tất để snapshot phản ánh trạng thái tại thời điểm đo. Synchronization có chi phí; không nên gọi ở mọi iteration trong benchmark throughput nếu không cần.

### 5.2. Đo peak memory cho một đoạn training

```python
torch.cuda.reset_peak_memory_stats()

optimizer.zero_grad(set_to_none=True)
logits = model(inputs)
loss = criterion(logits, targets)
loss.backward()
optimizer.step()

torch.cuda.synchronize()
peak_mb = torch.cuda.max_memory_allocated() / 2**20
print(f"Peak allocated memory: {peak_mb:.1f} MiB")
```

Đặt reset_peak_memory_stats() trước vùng muốn đo. Nếu muốn đo toàn bộ training step, cần đặt nó trước forward và đọc peak sau optimizer step; nếu muốn so sánh các giai đoạn, reset và snapshot theo từng giai đoạn với cùng protocol.

### 5.3. RAM tiến trình bằng psutil

Ví dụ này cần package `psutil` trong môi trường Python:

```python
import os
import psutil

def process_memory_mb():
    process = psutil.Process(os.getpid())
    return process.memory_info().rss / 2**20

print(f"Process RSS: {process_memory_mb():.1f} MiB")
```

Để đánh giá DataLoader, có thể kiểm tra thêm child processes qua process.children(recursive=True) và cộng RSS theo cách phù hợp. Cần thận trọng vì shared pages có thể bị tính lặp trong tổng RSS.

## 6. Profiling thời gian và operator bottlenecks

### 6.1. Vì sao cần profiler?

Step time tổng hợp không cho biết thời gian nằm ở đâu. Một iteration có thể gồm:

- Data loading và preprocessing.
- Host-to-device transfer.
- Forward.
- Loss computation.
- Backward.
- Optimizer update.
- Communication/all-reduce.
- Synchronization và logging.

Profiler giúp xem CPU operators, CUDA kernels, memory allocation, tensor shapes và các khoảng chờ.

### 6.2. PyTorch Profiler

```python
import torch
from torch.profiler import (
    profile,
    ProfilerActivity,
    schedule,
    tensorboard_trace_handler,
)

activities = [ProfilerActivity.CPU]
if torch.cuda.is_available():
    activities.append(ProfilerActivity.CUDA)

with profile(
    activities=activities,
    schedule=schedule(wait=1, warmup=1, active=3, repeat=1),
    on_trace_ready=tensorboard_trace_handler("runs/resource_profile"),
    record_shapes=True,
    profile_memory=True,
) as prof:
    for step, batch in enumerate(train_loader):
        train_step(batch)
        prof.step()
        if step >= 4:
            break

sort_key = (
    "self_cuda_time_total"
    if torch.cuda.is_available()
    else "self_cpu_time_total"
)
print(prof.key_averages().table(sort_by=sort_key, row_limit=20))
```

Profiler có overhead và trace có thể lớn; chỉ profile một đoạn đại diện sau warmup. Không dùng thời gian đo trong profiler như benchmark throughput cuối cùng nếu chưa đánh giá overhead.

### 6.3. Phân biệt các bottleneck

| Loại bottleneck | Dấu hiệu thường gặp | Hướng kiểm tra |
|---|---|---|
| Compute-bound | GPU bận ổn định, kernel compute chiếm nhiều thời gian | Kernel efficiency, batch size, mixed precision, compiler |
| Memory-bound | Thời gian chờ memory access cao, throughput thấp dù compute chưa bão hòa | Tensor layout, access pattern, fusion, operator profile |
| Data-bound | GPU thường xuyên idle giữa các batch | DataLoader, storage, decode, augmentation, worker count |
| Communication-bound | Thời gian collective/all-reduce chiếm tỷ trọng lớn | Network, bucket size, overlap communication, world size |
| Host-bound | CPU điều phối hoặc Python overhead chiếm nhiều thời gian | Vectorization, batching, worker/process design |

Đây là dấu hiệu định hướng chứ không phải quy tắc tuyệt đối. Một workload có thể đồng thời bị giới hạn bởi nhiều thành phần.

## 7. Đo throughput và latency đúng cách

### 7.1. Warmup

Các iteration đầu có thể bao gồm CUDA context initialization, memory allocation, kernel selection, compilation hoặc cache warmup. Không nên dùng chúng làm đại diện cho steady-state throughput.

### 7.2. CUDA asynchronous execution

CUDA operations thường được enqueue bất đồng bộ. Đo time.perf_counter() quanh lời gọi model mà không synchronize có thể chỉ đo thời gian enqueue trên CPU.

### 7.3. Benchmark training step

```python
import time
import torch

def benchmark_steps(
    train_step, make_batch, warmup=10, measured=50, device=None
):
    if warmup < 0 or measured < 1:
        raise ValueError("warmup must be >= 0 and measured must be >= 1")

    def synchronize():
        if device is not None and torch.device(device).type == "cuda":
            torch.cuda.synchronize(device)

    for _ in range(warmup):
        train_step(make_batch())

    synchronize()

    start = time.perf_counter()
    for _ in range(measured):
        train_step(make_batch())

    synchronize()

    elapsed = time.perf_counter() - start
    return {
        "steps_per_second": measured / elapsed,
        "seconds_per_step": elapsed / measured,
        "elapsed_seconds": elapsed,
    }
```

Hàm này đo đúng phạm vi mà train_step và make_batch bao gồm. Nếu make_batch() chỉ trả tensor đã nằm trên GPU, phép đo không phản ánh thời gian đọc dữ liệu hoặc transfer. Để đo end-to-end, hãy bao gồm iterator/DataLoader và host-to-device copy; để đo model-only, cố định batch đã nằm trên thiết bị.

Khi train_step chạy trên CUDA, truyền device tương ứng, ví dụ `device="cuda:0"`. Nếu để device là None, helper không gọi CUDA synchronization; thời gian có thể chỉ phản ánh việc enqueue công việc thay vì GPU hoàn tất công việc.

### 7.4. Throughput và percentile latency

Nếu đo từng request, lưu phân phối latency và báo p50/p95/p99. Với training, có thể báo:

\[
\operatorname{Throughput}
=\frac{\text{number of samples or tokens}}
{\text{elapsed seconds}}.
\]

Nêu rõ có tính data loading, validation, checkpoint và communication hay không. So sánh images/s giữa hai mô hình có input resolution khác nhau có thể gây hiểu lầm; hãy báo cả workload units và cấu hình input.

## 8. Thiết kế benchmark công bằng

### 8.1. Xác định câu hỏi benchmark

Trước khi đo, quyết định đang so sánh:

- Thời gian một training step.
- End-to-end throughput.
- Time-to-quality.
- Peak VRAM/RAM.
- Inference latency.
- Energy hoặc chi phí trên mỗi đơn vị dữ liệu.

Một cấu hình nhanh hơn mỗi step chưa chắc đạt chất lượng mục tiêu nhanh hơn nếu cần nhiều steps hơn hoặc accuracy giảm.

### 8.2. Khóa workload

Để so sánh công bằng, giữ hoặc ghi rõ:

- Cùng dataset/split và sample sequence.
- Cùng model, input shapes và preprocessing.
- Cùng batch size hoặc nêu rõ batch size thay đổi.
- Cùng precision và optimizer settings nếu mục tiêu là cô lập một biến.
- Cùng số warmup và measured iterations.
- Cùng thiết bị hoặc mô tả khác biệt phần cứng.
- Cùng phạm vi thời gian đo.

### 8.3. Lặp lại và thống kê

Thực hiện nhiều lần đo độc lập sau warmup. Báo mean và standard deviation hoặc median cùng percentile phù hợp. Với hệ thống nhiều người dùng hoặc shared GPU, ghi tải nền và thời điểm đo vì contention có thể ảnh hưởng kết quả.

### 8.4. Time-to-quality

Đặt trước quality target, ví dụ validation accuracy hoặc validation loss. Đo thời gian và tài nguyên cần để đạt target. Nếu một cấu hình có throughput cao nhưng hội tụ chậm hơn, time-to-quality phản ánh trade-off tốt hơn step time.

## 9. Đặt giới hạn thực nghiệm và resource budgets

### 9.1. Budget là một vector

Không nên chỉ đặt giới hạn VRAM. Một experiment budget có thể gồm:

\[
\mathcal{B}=
(T_{\max},M_{\mathrm{GPU}},M_{\mathrm{RAM}},
D_{\max},N_{\mathrm{trials}},E_{\max}),
\]

trong đó:

- \(T_{\max}\): wall-clock time tối đa.
- \(M_{\mathrm{GPU}}\): VRAM budget.
- \(M_{\mathrm{RAM}}\): host RAM budget.
- \(D_{\max}\): dung lượng storage/cache tối đa.
- \(N_{\mathrm{trials}}\): số lần thử hoặc số cấu hình.
- \(E_{\max}\): giới hạn năng lượng/chi phí nếu có đo.

Các giới hạn phải phù hợp tài nguyên được cấp và mức rủi ro của workload.

### 9.2. Hard limits và soft limits

- **Hard limit:** vượt ngưỡng thì dừng job hoặc từ chối workload, ví dụ wall-clock deadline hoặc quota storage.
- **Soft limit:** ngưỡng cảnh báo để điều chỉnh trước khi chạm hard limit, ví dụ VRAM peak tiến sát budget.

Soft limit cần đủ sớm để có thời gian lưu checkpoint, giảm batch hoặc dừng an toàn. Không nên chỉ dựa vào OOM làm cơ chế kiểm soát tài nguyên.

### 9.3. Đặt giới hạn VRAM

- Đo peak memory trên batch/sequence dài nhất hợp lệ.
- Đo trong cả forward, backward, optimizer và validation.
- Chừa headroom cho CUDA context, fragmentation và tiến trình khác.
- Kiểm tra đồng thời nhiều job nếu GPU được chia sẻ.
- Đặt batch size/sequence length tối đa trong cấu hình experiment.

### 9.4. Đặt giới hạn RAM và DataLoader

- Giới hạn số workers và prefetch factor.
- Theo dõi RSS của tiến trình cha và worker.
- Tránh cache toàn bộ dataset nếu không đủ RAM.
- Giới hạn pinned memory và số batch chờ.
- Dừng hoặc giảm worker nếu RSS tăng liên tục mà không ổn định.

### 9.5. Giới hạn thời gian và số lần thử

Một experiment plan nên quy định:

- Deadline hoặc maximum wall-clock time.
- Số epochs/steps tối đa.
- Số cấu hình hyperparameter và số seeds.
- Điều kiện early stopping.
- Tần suất checkpoint.
- Quy tắc dừng khi không cải thiện hoặc vượt budget.

Không tăng số lần thử chỉ vì còn GPU rảnh nếu điều đó làm mất khả năng hoàn tất và phân tích thí nghiệm đã lên kế hoạch.

## 10. Phản ứng khi chạm giới hạn tài nguyên

### 10.1. Khi VRAM gần đầy hoặc OOM

Theo thứ tự:

1. Xác định batch/sequence shape gây peak.
2. Kiểm tra tensor còn tham chiếu, graph bị giữ lại hoặc memory leak.
3. Giảm per-device batch size.
4. Dùng gradient accumulation nếu cần giữ effective batch.
5. Dùng mixed precision nếu mô hình và thiết bị hỗ trợ.
6. Dùng activation checkpointing để tính lại một phần activations khi backward.
7. Giảm resolution/sequence length hoặc chọn architecture/kernel tiết kiệm bộ nhớ.
8. Kiểm tra tiến trình khác và memory fragmentation.

Mỗi thay đổi có thể tác động đến throughput, số optimizer updates hoặc chất lượng; cần ghi lại và đánh giá lại.

### 10.2. Khi GPU utilization thấp

- Kiểm tra thời gian next(data_iter) và data preprocessing.
- Tăng/giảm DataLoader workers có kiểm soát.
- Cân nhắc pin_memory=True và non_blocking transfer khi phù hợp.
- Đo storage throughput và giải mã dữ liệu.
- Tìm các synchronization hoặc .item() gây chờ CPU-GPU.
- Kiểm tra batch size và kernel launch overhead.

Tăng num_workers không phải lúc nào cũng tăng throughput; worker quá nhiều có thể làm RAM, context switching và storage contention tăng.

### 10.3. Khi RAM tăng dần

- Kiểm tra có lưu tensor còn gắn autograd graph vào list/log không.
- Dùng loss.item() hoặc detached scalar khi chỉ cần lưu số liệu.
- Không giữ toàn bộ outputs/activations nếu không cần.
- Kiểm tra worker processes, dataset caching và prefetch queues.
- Kiểm tra file handles và object references được tạo lặp.

### 10.4. Khi distributed communication chậm

- Profile tỷ trọng all-reduce và compute.
- Kiểm tra network bandwidth/latency và topology.
- Giảm communication frequency khi semantics cho phép, ví dụ gradient accumulation.
- Xem xét overlap communication với compute và bucket configuration.
- So sánh scaling efficiency thay vì chỉ nhìn tổng throughput.

## 11. Các kỹ thuật tối ưu tài nguyên và trade-off

| Kỹ thuật | Tài nguyên có thể giảm/cải thiện | Trade-off cần đo |
|---|---|---|
| Mixed precision (FP16/BF16) | VRAM, compute time | Numerical stability, loss scaling, quality |
| Gradient accumulation | Peak activation memory theo microbatch | Nhiều forward/backward, BatchNorm/in-batch semantics |
| Activation checkpointing | Activation memory | Tính lại forward, tăng compute time |
| Smaller batch | Peak VRAM | Gradient noise và throughput |
| Efficient attention/kernel | Memory và compute | Phụ thuộc hardware/shape, numerical differences |
| torch.compile | Có thể giảm Python/kernel overhead | Compile warmup, graph breaks, compile memory |
| DataLoader tuning | Giảm GPU idle | RAM và CPU overhead |
| Dataset caching | Giảm storage latency | RAM hoặc local disk usage |
| Distributed training | Tăng throughput khi scaling tốt | Communication, replicated optimizer/model state |
| Gradient/optimizer sharding | Giảm trạng thái nhân bản | Communication và complexity |

Không có kỹ thuật nào luôn tốt nhất. Cần đo trên workload thực và giữ validation metrics để phát hiện chất lượng suy giảm.

## 12. Ví dụ lập kế hoạch và báo cáo một thí nghiệm

Giả sử nhóm huấn luyện một CNN phân loại ảnh. Trước khi chạy, ghi rõ:

| Hạng mục | Giới hạn/kế hoạch ví dụ |
|---|---|
| Input | Ảnh RGB 224 × 224 |
| Per-device batch | 64 |
| Precision | BF16 nếu GPU hỗ trợ, có baseline FP32 |
| VRAM | Peak dưới budget được cấp, có headroom |
| RAM | Theo dõi RSS của parent và workers |
| DataLoader | Bắt đầu 4 workers, đo trước khi tăng |
| Runtime | Giới hạn 2 giờ cho pilot |
| Checkpoint | Mỗi epoch và trước khi dừng theo budget |
| Benchmark | 10 warmup steps, 50 measured steps, lặp nhiều lần |
| Quality target | Validation metric định trước |

Các con số trên chỉ là ví dụ cho một pilot; cần điều chỉnh theo GPU, dataset, model và môi trường thực tế.

### 12.1. Mẫu bảng kết quả

| Cấu hình | Batch | Precision | Peak VRAM | Throughput | Step time | Validation metric |
|---|---:|---|---:|---:|---:|---:|
| Baseline | 64 | FP32 | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo |
| Mixed precision | 64 | BF16 | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo |
| Accumulation | 16 × 4 | FP32 | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo |

Khi điền bảng, ghi thêm loại GPU, global batch, số optimizer updates, warmup, số lần lặp, phạm vi đo end-to-end hay model-only và seed. Không kết luận cấu hình tốt hơn chỉ từ một cột throughput.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ nhìn GPU utilization | Không thấy bottleneck RAM, storage hoặc network | Theo dõi nhiều nhóm tài nguyên |
| Nhầm reserved với allocated | Kết luận sai là memory leak | Đọc đúng các bộ đếm PyTorch allocator |
| Chỉ chụp memory đầu/cuối | Bỏ lỡ peak trong backward/optimizer | Reset và đo peak theo vùng |
| Đo CUDA mà không synchronize | Step time bị thấp giả tạo | Synchronize hoặc dùng CUDA events phù hợp |
| Không warmup | Kết quả bị chi phối bởi khởi tạo/compile | Tách warmup và measured runs |
| Benchmark chỉ model forward | Không phản ánh training end-to-end | Nêu rõ phạm vi đo và đo cả pipeline nếu cần |
| Tăng DataLoader workers tùy tiện | RAM/CPU contention tăng | Tune theo throughput và RSS |
| Gọi empty_cache() mỗi step | Tốn thời gian cấp phát lại | Chỉ dùng khi có lý do chẩn đoán cụ thể |
| Bỏ qua batch/sequence dài nhất | OOM ở dữ liệu biên | Stress test input lớn nhất hợp lệ |
| Chỉ báo mean throughput | Che giấu latency tail và biến thiên | Báo median/percentiles và nhiều lần lặp |
| So cấu hình khác precision mà không ghi | Không xác định được nguyên nhân sai khác | Khóa precision hoặc báo tách biệt |
| Không đặt runtime/storage budget | Job kéo dài hoặc log/checkpoint đầy ổ | Đặt quota, deadline và retention policy |
| Tối ưu tốc độ mà bỏ validation | Nhanh hơn nhưng chất lượng giảm | Theo dõi time-to-quality và validation |

## 14. Quy trình thực hành

1. **Mô tả workload:** model, dataset, input shape, batch, sequence length và mục tiêu chất lượng.
2. **Liệt kê tài nguyên:** GPU, VRAM, CPU, RAM, storage, network và thời gian.
3. **Đặt budget:** hard limits, soft warnings, headroom, số trials và checkpoint policy.
4. **Chạy pilot:** warmup, đo throughput, step time và peak memory.
5. **Thu telemetry:** log theo step và timestamp, quan sát cả worker processes.
6. **Profile đoạn đại diện:** xác định operator, data loading và communication bottlenecks.
7. **Xác định bottleneck chính:** compute, memory, data, host hay communication.
8. **Thử một thay đổi mỗi lần:** batch, precision, checkpointing, workers hoặc kernel.
9. **Đánh giá trade-off:** throughput, latency, peak resources, validation quality và time-to-quality.
10. **Stress test giới hạn:** batch/sequence cực đại, validation, checkpoint và concurrent load.
11. **Lưu cấu hình và kết quả:** code/version, hardware, seeds, precision, budget và metric definitions.
12. **Dừng theo tiêu chí định trước:** không vượt budget và bảo đảm có checkpoint/kết quả cần thiết.

## 15. Bài tập tự luyện

**Câu 1 — GPU utilization.** GPU utilization thấp có thể do những nguyên nhân nào ngoài việc GPU yếu?

**Câu 2 — Memory.** Phân biệt memory_allocated() và memory_reserved() trong PyTorch.

**Câu 3 — Ước lượng.** Mô hình có 100 triệu tham số FP32, gradients FP32 và Adam lưu hai moment FP32. Ước lượng bộ nhớ cốt lõi cho bốn thành phần này, chưa tính activations và overhead.

**Câu 4 — DataLoader.** Vì sao tăng worker count có thể làm RAM tăng mạnh mà throughput không tăng?

**Câu 5 — Benchmark.** Vì sao cần warmup và CUDA synchronization khi đo step time?

**Câu 6 — Bottleneck.** GPU thường xuyên idle trong khi CPU đọc và giải mã ảnh chậm. Đây là bottleneck nào? Nêu hai cách kiểm tra/cải thiện.

**Câu 7 — Budget.** Nêu ít nhất bốn giới hạn nên đặt cho một experiment chạy nhiều giờ.

**Câu 8 — OOM.** Kể thứ tự ba bước đầu tiên nên kiểm tra khi training OOM.

**Câu 9 — Time-to-quality.** Vì sao cấu hình có samples/s cao hơn chưa chắc đạt mục tiêu nhanh hơn?

**Câu 10 — Báo cáo.** Nêu các thông tin tối thiểu cần ghi để người khác so sánh benchmark tài nguyên.

### Đáp án tự đối chiếu

1. DataLoader chậm, storage/network chậm, CPU preprocessing, synchronization, batch quá nhỏ hoặc kernel launch overhead.
2. Allocated là memory tensor đang dùng; reserved là vùng caching allocator giữ từ CUDA để tái sử dụng, thường lớn hơn allocated.
3. Mỗi tham số có khoảng 4 byte weight + 4 byte gradient + 4 byte moment 1 + 4 byte moment 2 = 16 byte. Với 100 triệu tham số: khoảng 1,6 GB theo đơn vị thập phân (xấp xỉ 1,49 GiB), chưa tính activations và overhead.
4. Worker có process overhead, dataset replicas, prefetch queues và decoded batches; storage hoặc CPU có thể đã bão hòa nên thêm workers không tăng tốc.
5. Warmup loại ảnh hưởng khởi tạo/compile; synchronization chờ GPU hoàn thành công việc bất đồng bộ trước khi dừng đồng hồ.
6. Data-bound. Profile thời gian DataLoader/next() và storage; thử tối ưu decode/augmentation hoặc tune worker/prefetch có theo dõi RAM.
7. Ví dụ: wall-clock time, VRAM, RAM, storage quota, số trials, số steps/epochs và energy/cost.
8. Xem tensor shapes và peak allocation; kiểm tra allocated/reserved cùng tiến trình khác; xác định batch/activation hoặc tensor graph bị giữ lại.
9. Cấu hình đó có thể cần nhiều steps hơn, hội tụ chậm hơn hoặc đạt validation quality thấp hơn.
10. Hardware, software versions, model/input, batch/global batch, precision, warmup, measured runs, phạm vi đo, peak memory, throughput/latency và validation metric.

## Ghi nhớ

- Theo dõi đồng thời CPU, RAM, GPU, VRAM, storage, network, power, temperature và thời gian.
- GPU utilization chỉ là một tín hiệu; cần đọc cùng throughput, latency và profiler.
- memory_allocated() đo tensor memory đang dùng; memory_reserved() đo vùng caching allocator giữ.
- Ước lượng bộ nhớ phải tính parameters, gradients, optimizer states, activations, workspaces và DataLoader.
- Đặt resource budget có headroom, hard limits và soft warnings cho VRAM, RAM, storage, runtime và số trials.
- Dùng synchronization đúng cách, warmup và nhiều lần lặp khi benchmark.
- Phân biệt compute-bound, memory-bound, data-bound, host-bound và communication-bound trước khi tối ưu.
- Mỗi kỹ thuật tối ưu có trade-off; cần đo cả throughput, peak memory và validation quality.
- Stress test input lớn nhất hợp lệ và checkpoint trước khi chạm giới hạn.
- Báo cáo benchmark phải ghi cấu hình phần cứng/phần mềm, workload, precision, phạm vi đo và định nghĩa metric.

Theo dõi tài nguyên là một phần của thiết kế thực nghiệm, không chỉ là thao tác xử lý sự cố. Khi đo đúng, đặt giới hạn rõ và so sánh cùng workload, nhóm phát triển có thể xác định bottleneck, sử dụng phần cứng hiệu quả và tránh kết luận sai từ một chỉ số đơn lẻ. Trong **AI_DEEP_LEARNING**, resource budget và quality metrics cần được xem cùng nhau để mỗi thí nghiệm vừa khả thi vừa tạo ra kết quả có thể kiểm chứng.
