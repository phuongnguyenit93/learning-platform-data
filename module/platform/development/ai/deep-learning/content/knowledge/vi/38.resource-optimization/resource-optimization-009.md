# Phân biệt tối ưu throughput huấn luyện với latency suy luận

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt throughput huấn luyện, throughput phục vụ suy luận và latency của một request.
2. Chọn metric phù hợp cho training jobs, batch inference và online serving.
3. Đo training step time, samples/second, tokens/second và distributed scaling efficiency.
4. Đo inference latency theo p50, p95, p99, time-to-first-token và inter-token latency khi phù hợp.
5. Giải thích trade-off giữa batch size, throughput, latency, memory và queueing.
6. Chẩn đoán bottleneck compute, memory bandwidth, data pipeline, communication và request scheduling.
7. Áp dụng các kỹ thuật tối ưu riêng cho training và inference bằng PyTorch.
8. Thiết kế benchmark công bằng, có warm-up, synchronization, workload và hardware metadata.
9. Báo cáo hiệu năng cùng chất lượng mô hình, chi phí, năng lượng và giới hạn SLA.

Bài thuộc chương **Tối ưu tài nguyên** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Khi huấn luyện, mục tiêu thường là xử lý nhiều samples hoặc tokens nhất trong một đơn vị thời gian để giảm thời gian đạt chất lượng mong muốn. Khi suy luận trực tuyến, mục tiêu thường là trả lời từng request trong giới hạn latency và SLA, đồng thời phục vụ đủ lưu lượng với chi phí hợp lý. Hai bài toán dùng chung GPU và nhiều kỹ thuật tối ưu, nhưng cần metric và cách benchmark khác nhau.

> **Ý chính:** Throughput đo lượng công việc hoàn thành trong một đơn vị thời gian; latency đo thời gian một request hoặc một đơn vị công việc phải chờ. Tăng batch size thường cải thiện throughput nhưng có thể làm latency và memory tăng. Không thể kết luận hệ thống tốt chỉ từ một con số samples/second hoặc requests/second: phải đo đúng workload, concurrency, tail latency và chất lượng đầu ra.

## 1. Throughput và latency đo hai điều khác nhau

**Throughput** là tốc độ xử lý công việc:

\[
\operatorname{Throughput}=
\frac{\text{work units completed}}{\text{elapsed time}}.
\]

Đơn vị phụ thuộc workload:

- Training ảnh: samples/second hoặc optimizer steps/second.
- Training ngôn ngữ: tokens/second, thường phân biệt input tokens và non-padding tokens.
- Batch inference: images/second, sequences/second hoặc tokens/second.
- Online serving: requests/second (QPS) và output tokens/second.

**Latency** là thời gian từ điểm bắt đầu đến khi hoàn tất một request hoặc một phần công việc:

\[
L=t_{\mathrm{completion}}-t_{\mathrm{arrival}}.
\]

Với online serving, end-to-end latency có thể gồm:

\[
L_{\mathrm{E2E}}=
L_{\mathrm{queue}}+
L_{\mathrm{preprocess}}+
L_{\mathrm{model}}+
L_{\mathrm{postprocess}}+
L_{\mathrm{network}}.
\]

Nếu chỉ đo model forward, bạn mới đo một thành phần của latency, không phải trải nghiệm hoàn chỉnh của client.

### 1.1. So sánh theo workload

| Bài toán | Metric chính | Metric bổ sung |
|---|---|---|
| Offline training | samples/s, tokens/s, step time | time-to-quality, GPU utilization, cost |
| Distributed training | global samples/s, tokens/s | scaling efficiency, communication time |
| Offline batch inference | items/s, tokens/s | batch latency, memory per worker |
| Online inference | p50/p95/p99 latency, SLA success | QPS, queue time, error rate |
| Streaming generation | TTFT, inter-token latency | output tokens/s, completion latency |

Một training job có thể chấp nhận batch lớn và latency của từng sample không quan trọng. Một API inference có thể cần phản hồi nhanh cho từng request, kể cả khi GPU chưa được lấp đầy hoàn toàn.

## 2. Throughput trong huấn luyện

Giả sử mỗi optimizer step xử lý global batch size \(B_g\) trong thời gian trung bình \(T_{\mathrm{step}}\):

\[
\boxed{
\operatorname{Samples/s}=
\frac{B_g}{T_{\mathrm{step}}}.
}
\]

Với language model, nếu một step xử lý \(N_{\mathrm{tokens}}\) non-padding tokens:

\[
\operatorname{Tokens/s}=
\frac{N_{\mathrm{tokens}}}{T_{\mathrm{step}}}.
\]

Phải nói rõ token count là số token đầu vào, số token được dự đoán hay tổng input + target tokens. Nếu sequence được padding, dùng số non-padding tokens để tránh báo throughput cao giả tạo do tính cả padding.

### 2.1. Step time và time-to-quality

Training throughput cao không đảm bảo mô hình đạt chất lượng nhanh hơn. Ví dụ, một cấu hình có samples/s cao nhưng cần nhiều optimizer steps hơn hoặc làm giảm chất lượng cuối cùng.

Vì vậy nên báo:

- Throughput steady-state.
- Thời gian một epoch hoặc một số optimizer steps cố định.
- Tổng thời gian đạt validation target (time-to-quality).
- Tổng samples/tokens đã tiêu thụ để đạt target.
- Chất lượng cuối cùng tại cùng compute/data budget.

So sánh hai cấu hình bằng time-to-quality thường phản ánh giá trị thực tế tốt hơn chỉ so samples/s.

### 2.2. Global batch trong distributed training

Với data parallelism:

\[
B_g=B_{\mathrm{local}}\times W\times A,
\]

trong đó \(W\) là world size và \(A\) là số micro-batches tích lũy cho một optimizer update. Công thức giả định mọi rank có local batch bằng nhau và mỗi micro-batch có cùng số samples.

Khi tăng world size, global batch có thể tăng. Nếu muốn giữ global batch cố định, cần điều chỉnh local batch hoặc accumulation. Hai cách này có thể cho throughput và optimization dynamics khác nhau.

### 2.3. Scaling efficiency

Speedup khi dùng \(W\) workers:

\[
S(W)=\frac{T(1)}{T(W)},
\]

trong đó \(T(W)\) là thời gian hoàn thành cùng workload khi dùng W workers.

Scaling efficiency:

\[
\boxed{
E(W)=\frac{S(W)}{W}.
}
\]

Strong scaling giữ tổng workload cố định và tăng workers; weak scaling giữ workload mỗi worker cố định. Cần ghi rõ đang đo kiểu nào. Efficiency giảm khi communication, synchronization, input pipeline hoặc memory contention chiếm tỷ lệ lớn hơn.

## 3. Latency trong suy luận

Với một request, latency có thể đo theo nhiều ranh giới:

- **Queueing latency:** thời gian request chờ được xử lý.
- **Preprocessing latency:** decode, resize, tokenization, feature extraction.
- **Model latency:** thời gian thực thi forward hoặc generation.
- **Postprocessing latency:** decoding, thresholding, formatting, ranking.
- **End-to-end latency:** từ client gửi đến khi nhận kết quả.

Đối với online service, nên báo end-to-end latency cùng các thành phần để tìm bottleneck. Nếu chỉ báo model latency, queue hoặc preprocessing có thể làm SLA thất bại dù GPU kernel rất nhanh.

### 3.1. Percentiles và tail latency

Latency distribution thường lệch phải: đa số request nhanh nhưng một số request rất chậm. Do đó, báo:

- p50: median latency.
- p90/p95: latency mà 90%/95% requests không vượt quá.
- p99: tail latency nghiêm ngặt hơn.
- Max latency và timeout/error rate nếu cần vận hành.

Mean latency có thể che giấu những request chậm bất thường. p99 cũng cần đủ sample size; nếu chỉ có vài chục requests, ước lượng tail không ổn định.

### 3.2. TTFT và inter-token latency

Với autoregressive language models hoặc streaming generation:

- **Time to First Token (TTFT):** từ lúc request đến hệ thống đến khi token đầu tiên được gửi.
- **Time Per Output Token (TPOT):** thời gian trung bình giữa các token được tạo tiếp theo, theo convention của benchmark.
- **Inter-token latency:** khoảng thời gian giữa các token liên tiếp; nên báo distribution nếu trải nghiệm streaming quan trọng.
- **End-to-end completion latency:** thời gian đến khi toàn bộ output hoàn tất.

Prefill xử lý prompt và decode tạo output có đặc tính tính toán khác nhau. Một model có TTFT thấp nhưng TPOT cao vẫn tạo trải nghiệm chậm với output dài.

## 4. Batch size tạo trade-off throughput–latency

Batching cho phép GPU xử lý nhiều samples/requests trong một lần launch, tăng mức song song và giảm overhead trên mỗi item. Tuy nhiên:

- Batch lớn cần nhiều memory hơn.
- Request đến sớm có thể phải chờ gom batch.
- Batch lớn có thể làm latency của request đầu tiên tăng.
- Sequence lengths khác nhau gây padding và compute lãng phí.
- Batch quá lớn có thể giảm throughput do memory pressure hoặc kernel behavior.

### 4.1. Training batch và inference batch không cùng mục tiêu

Trong training, batch size ảnh hưởng cả optimization: gradient noise, learning-rate scaling, convergence và generalization. Không thể tăng batch vô hạn chỉ để đạt samples/s cao.

Trong inference, batching không cập nhật weights nên chủ yếu là quyết định scheduling/resource utilization. Với online serving, dynamic batching có thể gom requests trong một khoảng chờ tối đa để tăng throughput, nhưng phải giới hạn queue delay theo SLA.

### 4.2. Minh họa trade-off

| Cấu hình | Batch size | Throughput | Latency/request |
|---|---:|---|---|
| A | 1 | Thường thấp | Có thể thấp khi không queue |
| B | 8 | Thường cao hơn | Có thể tăng do batch execution/queue |
| C | 32 | Có thể cao hơn nữa | Có thể vượt SLA hoặc thiếu memory |

Đây là xu hướng cần đo, không phải quy luật luôn đúng. Kernel, model, sequence length, accelerator và request arrival pattern có thể đảo chiều kết quả.

## 5. Queueing và tải thực tế

Một server có thể có model latency thấp nhưng end-to-end latency cao khi arrival rate gần hoặc vượt service capacity.

Little's Law mô tả quan hệ trong hệ thống ổn định:

\[
L_q=\lambda W_q,
\]

trong đó \(L_q\) là số requests trung bình trong queue, \(\lambda\) là arrival rate trung bình và \(W_q\) là thời gian chờ trung bình. Khi hệ thống gần saturation, queue có thể tăng nhanh và tail latency phình to.

Vì vậy, benchmark online cần mô phỏng arrival pattern và concurrency phù hợp. Chạy tuần tự một request tại một thời điểm chỉ đo latency khi không có contention, không phản ánh hệ thống có nhiều client.

### 5.1. Closed-loop và open-loop load

- **Closed-loop:** client gửi request mới sau khi request trước hoàn tất. Tốc độ phát sinh request phụ thuộc latency.
- **Open-loop:** request đến theo lịch/arrival rate định trước, bất kể request trước đã hoàn tất hay chưa.

Closed-loop có thể che giấu quá tải vì latency tăng khiến client tự gửi ít request hơn. Open-loop phù hợp để kiểm tra overload và queue growth, nhưng cần giới hạn tải để tránh tạo tình trạng không thực tế.

## 6. Bottlenecks trong training

Training step thường gồm:

1. Đọc và decode dữ liệu.
2. Augmentation/preprocessing.
3. Copy batch lên accelerator.
4. Forward pass.
5. Loss calculation.
6. Backward pass.
7. Gradient synchronization nếu distributed.
8. Optimizer update.

Nếu GPU chờ CPU/DataLoader, tăng FLOPs của GPU không cải thiện throughput. Nếu communication chiếm nhiều thời gian, thêm GPU có thể làm hiệu năng tệ hơn.

### 6.1. Compute-bound

Compute-bound xảy ra khi thời gian chủ yếu dành cho arithmetic kernels. Có thể xem xét:

- Mixed precision BF16/FP16 khi phần cứng và model hỗ trợ.
- Fused kernels hoặc fused optimizer.
- torch.compile để giảm Python/kernel-launch overhead và tối ưu graph.
- Batch shape hợp lý để tận dụng accelerator.
- Kernel implementation phù hợp với tensor layout.

Luôn kiểm tra numerical stability và validation quality sau khi thay đổi precision hoặc kernel.

### 6.2. Memory-bandwidth-bound

Một số workload bị giới hạn bởi tốc độ di chuyển dữ liệu hơn là số phép toán. Ví dụ embedding lookup, normalization, attention với sequence dài hoặc nhiều tensor nhỏ. Có thể tối ưu layout, fusion, memory access pattern, reuse activations và giảm tensor copies.

### 6.3. Input-pipeline-bound

Dấu hiệu: GPU utilization thấp, CPU decode/augmentation bận hoặc data wait time cao. Các cách cải thiện:

- Điều chỉnh DataLoader workers và prefetch.
- Pin host memory khi phù hợp.
- Dùng non-blocking copies và pipeline transfer/compute.
- Pre-decode/cache dữ liệu nếu memory/storage cho phép.
- Tối ưu file format, shard size và sequential reads.
- Đo thời gian chờ batch riêng với compute time.

Tăng workers không phải lúc nào cũng tốt: contention CPU, RAM và storage có thể làm throughput giảm.

### 6.4. Communication-bound

Trong DDP, gradients cần đồng bộ giữa ranks. Khi model nhỏ hoặc số ranks lớn, communication có thể chiếm tỷ lệ đáng kể. Các cách xem xét:

- Overlap communication với backward computation.
- Bucket sizing và gradient bucketing.
- Chọn topology/network phù hợp.
- Giảm số collective operations nếu thuật toán cho phép.
- Dùng mixed precision hoặc compression có kiểm soát.

Đo communication time và scaling efficiency trước khi thay đổi. Không giảm đồng bộ tùy tiện nếu làm sai gradient semantics.

## 7. Bottlenecks trong inference

Inference bottleneck thay đổi theo model và request:

- Compute-bound: forward/generation kernels chiếm thời gian.
- Memory-bandwidth-bound: model weights hoặc KV cache cần đọc/ghi nhiều.
- Launch-bound: nhiều kernels nhỏ hoặc Python overhead.
- Preprocessing-bound: decode ảnh, tokenization, audio transforms.
- Queue-bound: requests chờ batch/worker.
- Network-bound: serialization, RPC hoặc truyền output.

Với language model, prefill thường xử lý nhiều prompt tokens song song; decode thường sinh từng token tuần tự cho mỗi sequence. KV cache giảm việc tính lại key/value của token cũ nhưng tiêu thụ memory, đặc biệt khi concurrency và context length tăng.

### 7.1. Serving nhiều sequence lengths

Batch các sequences có độ dài khác nhau có thể gây padding waste hoặc làm sequence ngắn phải chờ sequence dài. Có thể dùng length bucketing, continuous batching hoặc scheduler aware of token budget. Tuy nhiên, scheduler phải giữ fairness và giới hạn thời gian chờ.

### 7.2. CPU/GPU boundary

Tokenization, image decoding, JSON parsing và postprocessing có thể nằm trên CPU. Nếu các bước này tuần tự hoặc copy dữ liệu nhiều lần, model forward nhanh vẫn không làm giảm E2E latency tương ứng. Đo từng stage và tránh synchronize/copy không cần thiết.

## 8. Kỹ thuật tối ưu throughput training

| Kỹ thuật | Tác động mong đợi | Trade-off/cần kiểm tra |
|---|---|---|
| BF16/FP16 autocast | Tăng compute throughput, giảm memory | Numerical stability; scaler với FP16 |
| Fused optimizer | Giảm kernel launches | Hỗ trợ theo optimizer/device |
| torch.compile | Fusion và giảm overhead | Compile warm-up, graph breaks |
| DataLoader tuning | Giảm thời gian chờ data | CPU/RAM/storage contention |
| Pinned memory + non-blocking transfer | Pipeline copy tốt hơn | Host memory pressure |
| Gradient accumulation | Tăng effective batch khi thiếu memory | Nhiều micro-steps, communication schedule |
| DDP | Tăng tổng compute capacity | Communication và scaling efficiency |
| Activation checkpointing | Giảm activation memory | Recompute làm step chậm hơn |
| Sequence packing/bucketing | Giảm padding waste | Complexity và data ordering |

### 8.1. Mixed precision

BF16 có exponent range rộng hơn FP16 nên thường ít cần loss scaling hơn trên hardware hỗ trợ. FP16 thường cần GradScaler để tránh gradient underflow. Không mặc định mọi layer đều an toàn với reduced precision; kiểm tra loss, gradients, NaN/Inf và validation metrics.

### 8.2. Gradient accumulation

Gradient accumulation tăng effective batch mà không cần giữ toàn bộ batch trên GPU cùng lúc. Nó có thể giảm peak activation memory nhưng không nhất thiết tăng throughput; nhiều micro-steps làm tăng kernel launch overhead và có thể thay đổi communication behavior.

### 8.3. Activation checkpointing

Activation checkpointing bỏ lưu một số intermediate activations rồi tính lại trong backward. Đây là trade-off memory lấy compute. Nó hữu ích khi model không vừa memory, nhưng nếu mục tiêu là throughput tối đa và memory còn dư, có thể làm step time tăng không cần thiết.

## 9. Kỹ thuật tối ưu inference latency và throughput

| Kỹ thuật | Tác động | Trade-off |
|---|---|---|
| model.eval() và inference_mode() | Tắt training behavior/autograd overhead | Phải bảo đảm không cần gradients |
| Dynamic batching | Tăng throughput | Queue delay và batch latency |
| torch.compile | Giảm launch overhead/fuse ops | Compile cost và graph constraints |
| Quantization | Giảm memory/bandwidth, có thể tăng tốc | Accuracy/quality degradation |
| Distillation | Model nhỏ hơn, inference nhẹ hơn | Chi phí huấn luyện teacher/student |
| Pruning/sparsity | Giảm compute nếu runtime hỗ trợ | Sparse kernels có thể không nhanh hơn |
| KV cache | Tránh tính lại context trong decode | Memory tăng theo context/concurrency |
| Length bucketing | Giảm padding waste | Có thể tăng queue delay |
| Continuous batching | Duy trì GPU utilization khi requests đến/rời | Scheduler phức tạp |
| Speculative decoding | Có thể tăng tốc token generation | Chi phí draft model và acceptance rate |

Không phải kỹ thuật nào cũng cải thiện cả throughput và latency. Ví dụ dynamic batching có thể tăng tổng requests/s nhưng làm request phải chờ lâu hơn. Quantization có thể giảm memory nhưng nếu kernel không hỗ trợ hiệu quả, latency không giảm.

## 10. Đo training throughput bằng PyTorch

CUDA operations thường được enqueue bất đồng bộ. Nếu chỉ dùng perf_counter quanh forward/backward mà không synchronize, thời gian đo có thể chỉ là thời gian enqueue CPU. Ví dụ dưới đây warm-up trước, đồng bộ trước/sau vùng đo và lấy thời gian chậm nhất giữa ranks để phản ánh distributed step wall time.

~~~python
import time
import torch
import torch.distributed as dist


def benchmark_training_throughput(
    step_fn,
    device,
    measured_steps,
    samples_per_rank_per_step,
    warmup_steps=10,
    tokens_per_rank_per_step=None,
):
    if measured_steps < 1 or warmup_steps < 0:
        raise ValueError("số measured_steps/warmup_steps không hợp lệ")
    device = torch.device(device)

    for _ in range(warmup_steps):
        step_fn()

    if device.type == "cuda":
        torch.cuda.synchronize(device)
    distributed = dist.is_available() and dist.is_initialized()
    if distributed:
        dist.barrier()

    start = time.perf_counter()
    for _ in range(measured_steps):
        step_fn()
    if device.type == "cuda":
        torch.cuda.synchronize(device)
    elapsed = time.perf_counter() - start

    local_samples = (
        samples_per_rank_per_step * measured_steps
    )
    sample_count = torch.tensor(
        float(local_samples), dtype=torch.float64, device=device
    )
    elapsed_tensor = torch.tensor(
        elapsed, dtype=torch.float64, device=device
    )

    if distributed:
        dist.all_reduce(sample_count, op=dist.ReduceOp.SUM)
        dist.all_reduce(elapsed_tensor, op=dist.ReduceOp.MAX)

    total_elapsed = float(elapsed_tensor.item())
    total_samples = float(sample_count.item())
    result = {
        "elapsed_seconds": total_elapsed,
        "steps_per_second": measured_steps / total_elapsed,
        "samples_per_second": total_samples / total_elapsed,
    }

    if tokens_per_rank_per_step is not None:
        local_tokens = (
            tokens_per_rank_per_step * measured_steps
        )
        token_count = torch.tensor(
            float(local_tokens), dtype=torch.float64, device=device
        )
        if distributed:
            dist.all_reduce(token_count, op=dist.ReduceOp.SUM)
        result["tokens_per_second"] = (
            float(token_count.item()) / total_elapsed
        )
    return result
~~~

step_fn cần thực hiện đúng một đơn vị công việc đo trên mỗi rank; nếu muốn đo end-to-end input pipeline, hãy để step_fn lấy batch từ iterator bên trong. Nếu chỉ đo model compute, truyền batch đã có sẵn để loại data loading. Hai benchmark trả lời hai câu hỏi khác nhau. Trong DDP, tất cả ranks phải gọi hàm cùng số lần và cùng thứ tự collective. Với gradient accumulation, chỉ tăng samples/tokens count theo số micro-batches thực sự được xử lý trong mỗi đơn vị đo.

Ví dụ dùng tensor reduction trên device được truyền vào: với NCCL, chọn CUDA device hiện tại của rank; với Gloo, dùng CPU tensor. Tất cả ranks phải dùng backend/device combination được process group hỗ trợ.

## 11. Đo inference latency và batch throughput

Đo một request tuần tự bằng wall clock và synchronize quanh mỗi lần gọi để bao gồm CPU dispatch và GPU execution. Cách này phù hợp đo latency đơn lẻ nhưng tạo workload closed-loop, không mô phỏng queueing/concurrency của production.

~~~python
import time
import numpy as np
import torch


@torch.inference_mode()
def benchmark_inference(
    model,
    inputs,
    device,
    warmup=20,
    iterations=200,
):
    if iterations < 1 or warmup < 0:
        raise ValueError("iterations/warmup không hợp lệ")
    device = torch.device(device)
    model.eval()
    inputs = inputs.to(device)

    for _ in range(warmup):
        model(inputs)
    if device.type == "cuda":
        torch.cuda.synchronize(device)

    latencies_ms = []
    for _ in range(iterations):
        if device.type == "cuda":
            torch.cuda.synchronize(device)
        start = time.perf_counter()
        model(inputs)
        if device.type == "cuda":
            torch.cuda.synchronize(device)
        latencies_ms.append(
            (time.perf_counter() - start) * 1000.0
        )

    values = np.asarray(latencies_ms)
    batch_size = int(inputs.shape[0])
    mean_batch_latency_s = float(values.mean() / 1000.0)
    return {
        "batch_size": batch_size,
        "p50_batch_latency_ms": float(np.percentile(values, 50)),
        "p95_batch_latency_ms": float(np.percentile(values, 95)),
        "p99_batch_latency_ms": float(np.percentile(values, 99)),
        "mean_batch_latency_ms": float(values.mean()),
        "serial_items_per_second": (
            batch_size / mean_batch_latency_s
        ),
    }
~~~

Kết quả serial_items_per_second là throughput của vòng benchmark tuần tự với batch cố định, không phải capacity của online server dưới concurrent load. Để đo service QPS, gửi requests theo arrival rate/concurrency đã định và đo từ client hoặc gateway, gồm queue và network.

### 11.1. TTFT và TPOT cho generation

Với streaming model, ghi timestamp khi request được nhận, khi token đầu tiên được gửi và khi từng token tiếp theo được gửi. Tính:

\[
\operatorname{TTFT}=t_{\mathrm{first}}-t_{\mathrm{arrival}},
\]

\[
\operatorname{TPOT}=
\frac{t_{\mathrm{last}}-t_{\mathrm{first}}}{N_{\mathrm{output}}-1}.
\]

Nếu chỉ có một output token, TPOT không xác định theo công thức trên. Với batching/streaming, nên báo TPOT theo request và phân phối inter-token latency; không lấy trung bình toàn bộ token của mọi request rồi bỏ qua độ dài output.

## 12. Benchmark công bằng và có thể tái lập

Để so sánh cấu hình, giữ cố định hoặc ghi rõ:

- Model architecture/checkpoint và precision.
- Input shapes, image resolution, sequence length và padding policy.
- Batch size, concurrency, request arrival pattern.
- Hardware, GPU count, CPU, RAM, storage, interconnect.
- PyTorch/CUDA/cuDNN/driver versions và compiler settings.
- Warm-up steps, measured duration/iterations và synchronization method.
- DataLoader settings, cache state và preprocessing.
- Training optimizer, accumulation và distributed configuration.

### 12.1. Warm-up và compilation

CUDA context initialization, kernel selection và torch.compile có thể tạo chi phí ban đầu. Tách compile/warm-up time khỏi steady-state latency nếu mục tiêu là đo throughput ổn định. Nếu production thường xuyên cold-start, báo cold-start latency riêng thay vì bỏ qua.

### 12.2. Synchronization

CUDA execution bất đồng bộ. Dùng torch.cuda.synchronize() tại ranh giới đo wall-clock hoặc CUDA events khi muốn đo thời gian GPU stream. Không synchronize sau từng operation trong training throughput benchmark nếu production không làm vậy, vì sẽ phá pipeline overlap và làm sai workload.

### 12.3. Đủ số mẫu cho percentiles

p99 cần nhiều requests để có ước lượng ổn định. Báo số requests, duration, concurrency và load generator. Nếu workload ngắn, ghi rõ percentile chỉ mang tính tham khảo.

## 13. Tối ưu theo mục tiêu vận hành

### 13.1. Training job ưu tiên time-to-quality

1. Đo baseline samples/s hoặc tokens/s và time-to-quality.
2. Xác định bottleneck bằng profiler và data-wait metrics.
3. Thay một nhóm kỹ thuật mỗi lần: precision, input pipeline, compile, batch/accumulation hoặc distributed setup.
4. Kiểm tra validation quality và convergence steps.
5. So sánh wall-clock đến target, không chỉ throughput tức thời.

### 13.2. Online inference ưu tiên SLA

1. Định nghĩa p95/p99 target và timeout/error budget.
2. Đo end-to-end latency theo request size và concurrency.
3. Tách queue, preprocessing, model và postprocessing.
4. Thử batch window, max batch size, worker count và precision.
5. Chọn cấu hình đạt SLA ở tải dự kiến và có headroom cho spikes.

### 13.3. Offline inference ưu tiên throughput/cost

Với job chấm điểm hàng triệu mẫu, latency của từng request có thể ít quan trọng. Có thể dùng batch lớn, prefetch, shard parallelism và quantization nếu quality không giảm quá mức. Metric quan trọng là items/tokens per second, total wall time và cost per million items/tokens.

## 14. Chi phí và năng lượng

Hiệu năng cần được xem cùng chi phí:

\[
\operatorname{Cost\ per\ unit}=
\frac{\text{compute + storage + serving cost}}
{\text{completed samples/tokens/requests}}.
\]

Có thể báo:

- GPU-hours hoặc accelerator-hours.
- Cost per million input/output tokens.
- Energy per sample/token nếu đo được.
- Utilization và idle time.
- Throughput tại SLA target.

Một cấu hình đạt throughput cao hơn nhưng dùng nhiều GPU hơn có thể đắt hơn trên mỗi request. Ngược lại, một model nhỏ hơn có latency thấp và cost thấp nhưng giảm quality có thể không phù hợp. Cần đặt quality threshold trước khi tối ưu cost.

## 15. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng throughput để đại diện latency | Không thấy request chậm | Đo per-request percentiles |
| Dùng mean latency duy nhất | Che giấu tail latency | Báo p50/p95/p99 và sample count |
| Đo CUDA không synchronize | Thời gian thấp giả tạo | Synchronize đúng ranh giới |
| Đo cả compile vào steady-state | So sánh không công bằng | Báo cold-start và steady-state riêng |
| Benchmark batch 1 rồi suy ra QPS production | Bỏ qua concurrency/queue | Load test theo arrival pattern |
| Tăng batch vô hạn | OOM hoặc SLA latency tăng | Sweep batch/queue window |
| Chỉ đo model forward | Bỏ qua preprocessing/network | Đo end-to-end và stage timings |
| Tối ưu samples/s nhưng không đo quality | Có thể hội tụ chậm hoặc quality giảm | Báo time-to-quality |
| Bỏ padding khỏi workload report | Tokens/s không so sánh được | Báo non-padding và padded tokens |
| Thêm DataLoader workers tùy tiện | CPU/storage contention | Profile data wait và tune từng bước |
| Dùng activation checkpointing khi memory dư | Recompute làm chậm training | Dùng khi memory là bottleneck |
| Bỏ qua queueing | p99 tăng khi tải cao | Đo open-loop/concurrent load |
| So sánh trên hardware khác nhau mà không chuẩn hóa | Kết luận sai | Ghi hardware/software và workload |

## 16. Bài tập tự kiểm tra

### Bài 1 — Training throughput

Một training step xử lý global batch 512 trong 0,8 giây.

1. Tính samples/second.
2. Nếu throughput tăng 25% nhưng số steps để đạt target tăng 20%, time-to-quality thay đổi ra sao khi bỏ qua overhead khác?
3. Vì sao cần báo cả hai đại lượng?

### Bài 2 — Distributed scaling

Một workload cố định mất 100 giây trên 1 GPU và 30 giây trên 4 GPU.

1. Tính speedup.
2. Tính scaling efficiency.
3. Nêu hai nguyên nhân efficiency nhỏ hơn 100%.

### Bài 3 — Latency percentiles

Latency của 9 requests đã sắp xếp là 10, 11, 11, 12, 13, 14, 15, 40, 100 ms.

1. Median latency là bao nhiêu?
2. Vì sao mean bị ảnh hưởng mạnh?
3. Cần thêm bao nhiêu dữ liệu trước khi tin cậy p99?

### Bài 4 — Batch trade-off

Batch size 1 đạt 100 requests/s và p50 8 ms. Batch size 16 đạt 600 requests/s nhưng p50 25 ms.

1. Cấu hình nào có throughput cao hơn?
2. Cấu hình nào phù hợp hơn với interactive SLA 15 ms nếu p50 là tiêu chí duy nhất?
3. Vì sao vẫn cần kiểm tra p95/p99 và queue time?

### Bài 5 — LLM serving

Một model có TTFT 300 ms, TPOT 40 ms và tạo 50 output tokens.

1. Ước lượng thời gian từ token đầu đến token cuối theo convention TPOT.
2. Ước lượng completion latency nếu bỏ qua queue/network.
3. Vì sao không thể dùng một con số tokens/s để thay cả TTFT và TPOT?

### Bài 6 — Chẩn đoán bottleneck

GPU utilization thấp, CPU usage cao và profiler cho thấy thời gian chờ DataLoader lớn.

1. Bottleneck có khả năng nằm ở đâu?
2. Nêu ba thay đổi nên thử.
3. Vì sao tăng batch size có thể không giải quyết nguyên nhân gốc?

### Bài 7 — Benchmark inference

Bạn đo model forward bằng perf_counter nhưng không synchronize CUDA.

1. Vì sao kết quả có thể thấp giả tạo?
2. Cần đặt synchronization ở đâu?
3. Khi nào dùng CUDA events và khi nào dùng wall-clock?

### Bài 8 — Chọn objective

Bạn triển khai hai workload: offline embedding cho 100 triệu ảnh và API chat streaming.

1. Chọn primary metrics cho từng workload.
2. Những metric phụ nào cần báo?
3. Vì sao một cấu hình batching tối ưu cho offline job có thể không phù hợp API chat?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** \(512/0,8=640\) samples/s. Thời gian tương đối đến target là \(1,20/1,25=0,96\), tức giảm khoảng 4% nếu throughput và steps-to-target thay đổi như giả định. Cần cả throughput và convergence để đánh giá hiệu quả thực.

**Bài 2.** Speedup \(=100/30\approx3,33\). Efficiency \(=3,33/4\approx83,3\%\). Communication, synchronization, input pipeline, load imbalance và fixed overhead làm efficiency giảm.

**Bài 3.** Median là 13 ms. Hai giá trị 40 và 100 ms kéo mean lên. Chín requests không đủ để ước lượng p99 đáng tin cậy; cần workload lớn hơn nhiều và báo sample count.

**Bài 4.** Batch 16 có throughput cao hơn. Batch 1 có p50 dưới 15 ms; batch 16 không đạt nếu SLA áp dụng p50. Cần p95/p99 và queue delay vì median không giới hạn tail.

**Bài 5.** Có 49 khoảng token sau token đầu: xấp xỉ \(49\times40=1960\) ms. Completion khoảng 300+1960=2260 ms, bỏ qua queue/network. TTFT mô tả thời gian chờ token đầu; TPOT mô tả tốc độ streaming sau đó.

**Bài 6.** Input pipeline/CPU preprocessing có khả năng là bottleneck. Thử tune workers/prefetch, pin memory/non-blocking transfer, cache hoặc decode/shard data hiệu quả hơn. Batch lớn không giúp nếu GPU vẫn chờ dữ liệu.

**Bài 7.** CUDA operations được enqueue bất đồng bộ nên perf_counter có thể chỉ đo thời gian enqueue. Đồng bộ trước vùng đo và sau workload; CUDA events đo GPU stream time, wall-clock đo CPU dispatch + GPU execution và có thể bao gồm preprocessing/queue tùy ranh giới.

**Bài 8.** Offline embedding: images/s, total wall time, cost per million images và quality/retrieval checks. Chat streaming: TTFT, TPOT/inter-token p95, completion latency, p99, QPS và error rate. Batch lớn giúp offline throughput nhưng có thể tăng queue delay và TTFT cho request tương tác.

</details>

## 17. Checklist trước khi kết luận đã tối ưu

- [ ] Mục tiêu được xác định: training throughput, time-to-quality, offline inference throughput hay online latency.
- [ ] Đơn vị throughput và ranh giới latency được định nghĩa rõ.
- [ ] Workload shapes, batch size, sequence lengths và padding được ghi lại.
- [ ] Hardware/software versions và concurrency được ghi lại.
- [ ] Có warm-up và xử lý CUDA synchronization đúng.
- [ ] Training benchmark phân biệt model compute với end-to-end data pipeline.
- [ ] Distributed benchmark đo global throughput và scaling efficiency.
- [ ] Online inference báo p50/p95/p99, QPS, queue và error/timeout rate.
- [ ] Streaming generation báo TTFT và TPOT/inter-token latency.
- [ ] Có validation quality/time-to-quality sau tối ưu training.
- [ ] Batch size và dynamic batching được kiểm tra theo SLA và memory.
- [ ] Bottleneck được xác định bằng profiler/stage timings.
- [ ] Cost, GPU-hours và energy được báo nếu có dữ liệu.
- [ ] So sánh dùng cùng workload, seeds và điều kiện tải.

**Kết luận:** Throughput và latency là hai góc nhìn khác nhau của hiệu năng. Training thường tối ưu lượng samples/tokens xử lý được và thời gian đạt chất lượng; online inference cần đáp ứng latency distribution và SLA dưới tải thực. Batch size, precision, compilation, data pipeline, communication và scheduling đều có thể tác động khác nhau lên hai metric. Benchmark có warm-up, synchronization, workload rõ ràng, tail percentiles và quality checks là điều kiện cần để chọn tối ưu đúng mục tiêu.
