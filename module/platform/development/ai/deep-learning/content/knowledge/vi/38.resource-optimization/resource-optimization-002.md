# Sử dụng profiler để xác định nút thắt CPU, GPU và bộ nhớ

Một mô hình học sâu chạy chậm không nhất thiết vì mạng nơ-ron có quá nhiều phép tính. Thời gian mỗi bước có thể bị chi phối bởi đọc dữ liệu, giải mã ảnh, tokenization, chờ DataLoader, truyền dữ liệu CPU sang GPU, kernel launch, đồng bộ CUDA, tính toán forward/backward hoặc cập nhật optimizer. Bộ nhớ cũng có thể trở thành nút thắt do activation, gradient, optimizer state, batch quá lớn, tensor bị giữ lại ngoài ý muốn hoặc allocator phân mảnh.

**Profiler** giúp quan sát những gì diễn ra trong một khoảng chạy cụ thể: operation nào tốn thời gian, CPU đang làm gì khi GPU rảnh, kernel nào chiếm GPU, tensor nào làm tăng bộ nhớ và các giai đoạn có bị serialize hay không. Kết quả profiler là bằng chứng để đặt giả thuyết tối ưu; nó không tự quyết định cách sửa và cũng có overhead nên cần thiết kế phép đo cẩn thận.

Bài học này trình bày quy trình đo và phân tích hiệu năng cho pipeline huấn luyện/inference bằng PyTorch. Bạn sẽ học cách phân biệt CPU-bound, GPU-compute-bound, memory-bound và input-bound; dùng PyTorch Profiler, CUDA events và bộ đếm bộ nhớ; đọc timeline; sau đó chọn biện pháp tối ưu tương ứng. Trọng tâm là đo trước, thay đổi từng yếu tố và xác nhận lại trên workload đại diện.

Bài học thuộc chương **Tối ưu tài nguyên** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Đo end-to-end trước, profile một đoạn đại diện sau, xác định bottleneck bằng timeline và counters, thay đổi một yếu tố, rồi benchmark lại cùng workload. Không tối ưu một operator đơn lẻ nếu nó không chiếm phần đáng kể trong thời gian thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả các giai đoạn chi phí của một training step và inference request.
2. Phân biệt CPU-bound, GPU-bound, memory-bound và input-bound.
3. Giải thích profiler event, operator, kernel, trace và timeline.
4. Dùng PyTorch Profiler để thu thập CPU/CUDA activities.
5. Dùng record_function đặt nhãn cho các vùng code.
6. Dùng CUDA events và wall-clock timing đúng cách.
7. Phân tích thời gian DataLoader, preprocessing và host-to-device transfer.
8. Phân biệt allocated memory, reserved memory và memory hiển thị trên hệ điều hành.
9. Đo peak GPU memory và nhận diện activation/optimizer-state costs.
10. Phân biệt memory leak, high memory footprint và allocator fragmentation.
11. Đọc CPU/GPU operator tables và Chrome/TensorBoard trace.
12. Xác định overhead do Python, kernel launch, synchronization và thread oversubscription.
13. Áp dụng mixed precision, gradient accumulation, activation checkpointing và pinned memory đúng trường hợp.
14. Thiết kế benchmark có warm-up, nhiều lần chạy và điều kiện tái lập.
15. Viết PyTorch profiling harness và báo cáo kết quả trước/sau tối ưu.

## 2. Các giai đoạn tạo nên thời gian một bước

Một training step thường gồm:

1. Lấy batch từ Dataset/DataLoader;
2. Decode, augment, tokenize hoặc transform;
3. Chuyển batch từ host memory sang device;
4. Forward pass;
5. Tính loss;
6. Backward pass;
7. Optimizer step;
8. Logging, checkpointing hoặc validation phụ trợ.

Tổng thời gian quan sát được:

\[
T_{\mathrm{step}}
=
T_{\mathrm{input}}
+T_{\mathrm{transfer}}
+T_{\mathrm{forward}}
+T_{\mathrm{backward}}
+T_{\mathrm{optimizer}}
+T_{\mathrm{sync/logging}},
\]

nhưng đây chỉ là cách phân rã khái niệm. Trong pipeline bất đồng bộ, các giai đoạn có thể overlap; tổng thời gian wall-clock không nhất thiết bằng tổng thời gian của mọi operator.

### 2.1. Training throughput

Với batch size B và thời gian trung bình mỗi step \(T\):

\[
Throughput=\frac{B}{T}
\]

đo bằng samples/second. Với sequence, ảnh có kích thước khác nhau hoặc graph có số node khác nhau, nên bổ sung tokens/second, pixels/second, frames/second hoặc graphs/second.

### 2.2. Inference latency

Latency là thời gian xử lý một request hoặc batch. Báo p50, p90, p95, p99 khi workload có biến thiên; mean latency có thể che tail latency.

### 2.3. End-to-end và device time

- **End-to-end time:** bao gồm input pipeline, transfer, compute và các overhead thực tế.
- **Device time:** thời gian thực thi trên GPU/CPU device theo cách công cụ đo.
- **Operator time:** thời gian gắn với operation cụ thể, có thể gồm hoặc không gồm child operations tùy cột self/total.

Không thay thế end-to-end bằng tổng operator time nếu các operation chạy song song hoặc overlap.

## 3. Profiler là gì và khi nào cần dùng?

Profiler thu thập sự kiện thực thi để cho biết chương trình dành thời gian và tài nguyên ở đâu. Tùy công cụ, dữ liệu có thể gồm:

- Python/C++ operator calls;
- CPU thread activity;
- CUDA runtime calls và GPU kernels;
- Tensor shapes và operator inputs;
- Memory allocation/deallocation events;
- Stack traces;
- Timeline và quan hệ giữa các events.

### 3.1. Khi nào nên profile?

- Throughput thấp hơn kỳ vọng;
- GPU utilization thường xuyên thấp;
- CPU sử dụng cao nhưng GPU chờ;
- GPU memory gần giới hạn hoặc OOM;
- Tăng batch size không cải thiện throughput;
- Inference latency tăng ở batch/concurrency cụ thể;
- Sau khi thay model, preprocessing hoặc framework version;
- Trước và sau một tối ưu quan trọng.

### 3.2. Khi nào chưa cần profiler?

Nếu câu hỏi chỉ là “phiên bản A có nhanh hơn B không?”, benchmark end-to-end đơn giản có thể đủ. Profiler hữu ích khi cần giải thích vì sao. Không nên chạy profiler liên tục trong production mà không đánh giá overhead và tác động quan sát.

### 3.3. Profiler không phải benchmark tuyệt đối

Tracing có thể làm chậm chương trình, thay đổi scheduling và tăng memory use. Dùng profiler để tìm nguyên nhân, sau đó đo lại bằng benchmark ít overhead hơn.

## 4. Chuẩn bị phép đo đáng tin cậy

### 4.1. Dùng workload đại diện

Giữ cố định model, batch size, input shapes, dtype, sequence length, preprocessing, optimizer, số worker và device. Nếu workload thực tế có phân phối kích thước, lấy mẫu đại diện thay vì chỉ đo một input dễ.

### 4.2. Warm-up

Các iteration đầu có thể bao gồm CUDA context initialization, memory allocation, kernel selection, autotuning, compilation hoặc cache cold-start. Warm-up trước khi đo steady-state. Nếu mục tiêu là cold-start latency, đo riêng cold-start và không trộn với steady-state.

### 4.3. Đo nhiều lần

Chạy nhiều repetitions, báo mean/median và phân tán. Nếu workload có noise do OS, storage hoặc GPU sharing, ghi nhận điều kiện chạy và lặp lại đủ số lần.

### 4.4. Không thay nhiều yếu tố cùng lúc

Nếu đổi batch size, precision, DataLoader workers và model architecture trong cùng lần chạy, không biết yếu tố nào tạo cải thiện hoặc regression. Mỗi thử nghiệm nên có giả thuyết và một thay đổi chính.

### 4.5. Ghi cấu hình

Lưu GPU/CPU model, RAM, driver, CUDA/PyTorch versions, device count, batch size, dtype, input shape, worker count, compile mode, seeds và commit/checkpoint ID.

## 5. Đo thời gian CPU và wall-clock

### 5.1. Wall-clock timing

Với CPU code hoặc end-to-end region, dùng đồng hồ monotonic như perf_counter. Nếu CUDA đang chạy bất đồng bộ, chỉ đo perf_counter quanh lời gọi model có thể chỉ đo thời gian enqueue, không phải thời gian GPU hoàn thành.

### 5.2. Đồng bộ CUDA

CUDA operations thường được enqueue bất đồng bộ. Để đo một đoạn GPU bằng wall-clock, cần synchronize trước và sau đoạn đo. Đồng bộ mỗi step trong training loop có thể làm mất overlap và thay đổi workload; chỉ dùng cho microbenchmark có chủ đích.

~~~python
import time
import torch

def benchmark_wall_clock(run_step, warmup=10, iterations=50, device="cuda"):
    for _ in range(warmup):
        run_step()

    if str(device).startswith("cuda"):
        torch.cuda.synchronize(device)

    start = time.perf_counter()
    for _ in range(iterations):
        run_step()

    if str(device).startswith("cuda"):
        torch.cuda.synchronize(device)

    elapsed = time.perf_counter() - start
    return {
        "seconds": elapsed,
        "seconds_per_step": elapsed / iterations,
        "steps_per_second": iterations / elapsed,
    }
~~~

### 5.3. Tránh synchronization ẩn

Các thao tác như lấy scalar từ CUDA tensor bằng item(), copy tensor về CPU hoặc in tensor có thể buộc host chờ GPU. Nếu thực hiện trong mỗi step, chúng có thể trở thành bottleneck và làm sai phép đo compute thuần.

### 5.4. Đo CUDA bằng events

CUDA events đo thời gian trên stream GPU. Ghi event trước và sau vùng cần đo, đồng bộ event cuối rồi đọc elapsed time. Dùng cùng stream hoặc hiểu rõ quan hệ stream nếu workload dùng nhiều stream.

~~~python
def benchmark_cuda_events(run_step, warmup=10, iterations=50):
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available")

    for _ in range(warmup):
        run_step()

    torch.cuda.synchronize()
    start = torch.cuda.Event(enable_timing=True)
    end = torch.cuda.Event(enable_timing=True)

    start.record()
    for _ in range(iterations):
        run_step()
    end.record()

    end.synchronize()
    milliseconds = start.elapsed_time(end)

    return {
        "milliseconds": milliseconds,
        "milliseconds_per_step": milliseconds / iterations,
        "steps_per_second": iterations * 1000.0 / milliseconds,
    }
~~~

CUDA event time không bao gồm toàn bộ CPU preprocessing hoặc thời gian DataLoader chờ batch. Hãy đo cả end-to-end để biết device speedup có cải thiện throughput thực hay không.

## 6. Nhận diện CPU-bound, GPU-bound, memory-bound và input-bound

### 6.1. CPU-bound

Dấu hiệu thường gặp:

- CPU threads bận trong khi GPU có khoảng trống;
- Python dispatch/operator overhead đáng kể;
- Tokenization, decoding, augmentation hoặc collation tốn thời gian;
- Nhiều small kernels bị enqueue chậm;
- CPU thread contention hoặc oversubscription.

Cần xem CPU timeline, DataLoader wait, Python/C++ operator table và số threads.

### 6.2. GPU-compute-bound

Dấu hiệu:

- GPU kernels chiếm phần lớn timeline;
- GPU có việc liên tục trong steady-state;
- Forward/backward compute chiếm tỷ lệ lớn;
- Tăng tốc GPU hoặc giảm số phép tính có thể cải thiện throughput.

Xem kernel duration, shapes, arithmetic patterns và mức scaling theo batch size.

### 6.3. Memory-bandwidth-bound

Dấu hiệu:

- GPU kernel chạy lâu nhưng FLOPs không cao;
- Nhiều tensor reads/writes hoặc layout conversions;
- Operation như embedding/gather/scatter, normalization hoặc memory copies chiếm đáng kể;
- Tăng compute capability không giúp nhiều.

Profiler cấp cao không luôn cho biết bandwidth utilization chính xác; cần công cụ phần cứng chuyên sâu như Nsight Compute khi cần phân tích memory throughput/occupancy.

### 6.4. Input-bound

Dấu hiệu:

- GPU idle giữa các batches;
- DataLoader next() hoặc preprocessing chiếm nhiều wall-clock;
- Tăng model compute không cải thiện end-to-end throughput;
- CPU/storage/decode không cấp dữ liệu đủ nhanh.

Tối ưu model trong tình huống này thường ít tác động; cần profile input pipeline trước.

### 6.5. GPU utilization thấp không đủ kết luận

Một con số utilization trung bình từ hệ điều hành có thể bỏ lỡ burst ngắn hoặc không phân biệt kernel compute với copy. Kết hợp timeline, throughput và CPU-side waits để chẩn đoán.

## 7. Profiling CPU

### 7.1. Python overhead

Vòng lặp Python quá nhiều thao tác nhỏ, object creation hoặc dispatch có thể giới hạn tốc độ. PyTorch eager mode gọi nhiều operators; với model nhỏ, launch/dispatch overhead có thể lớn so với compute.

### 7.2. DataLoader

Kiểm tra thời gian lấy batch, worker utilization, decode, transforms, collation và storage. Tăng num_workers không phải lúc nào cũng nhanh hơn; quá nhiều worker có thể gây contention, RAM pressure và context switching.

### 7.3. Thread oversubscription

PyTorch, OpenMP, MKL, OpenBLAS và DataLoader workers có thể cùng tạo threads. Tổng thread count vượt số CPU cores hữu dụng sẽ gây contention. Có thể thử torch.set_num_threads và cấu hình thread environment, nhưng đo trên máy mục tiêu.

### 7.4. CPU operator table

Dùng profiler để xếp hạng self CPU time. Self time loại trừ child operations; total time bao gồm chúng. Đọc cả hai để tránh đổ lỗi cho parent operation chỉ vì child operation bên trong tốn thời gian.

### 7.5. CPU profiling ngoài PyTorch

OS-level profilers có thể cho biết thread scheduling, context switches, page faults và native library activity. Dùng chúng khi PyTorch trace chưa giải thích được CPU bottleneck.

## 8. Profiling GPU và CUDA timeline

### 8.1. Operator và kernel

Một PyTorch operator có thể gọi một hoặc nhiều CUDA kernels, hoặc không tạo kernel nếu operation được gộp/được thực hiện trên CPU. Một kernel có thể được gọi nhiều lần theo batch/shape.

### 8.2. Kernel launch overhead

Nhiều kernel nhỏ có thể khiến launch overhead đáng kể, đặc biệt với batch nhỏ hoặc model nhiều operations nhỏ. Các cách xử lý có thể gồm batching, fusion, torch.compile hoặc CUDA Graphs khi phù hợp.

### 8.3. Copy và synchronization

Timeline có thể hiển thị H2D/D2H copies, stream waits và synchronization. Nếu copy và compute không overlap, xem pinned memory, non_blocking transfer, stream dependencies và DataLoader timing.

### 8.4. Multi-stream

Nhiều streams có thể chạy song song hoặc chờ nhau. Không cộng thời gian các kernel song song như thể chúng nối tiếp. Dùng timeline để hiểu concurrency và critical path.

### 8.5. Công cụ sâu hơn

PyTorch Profiler phù hợp với operator-level tracing. Nsight Systems hữu ích cho CPU/GPU timeline, CUDA API và overlap; Nsight Compute phân tích từng kernel như occupancy, memory throughput và warp behavior. Chỉ chuyển sang công cụ sâu hơn khi câu hỏi cần dữ liệu cấp phần cứng.

## 9. Phân tích bộ nhớ: allocated và reserved

PyTorch CUDA caching allocator quản lý các vùng memory đã xin từ CUDA để tái sử dụng.

- **memory_allocated:** lượng GPU memory hiện đang được tensor PyTorch sử dụng;
- **memory_reserved:** lượng memory allocator đang giữ từ CUDA, gồm cả phần chưa được tensor sử dụng ngay;
- **max_memory_allocated:** peak memory allocated kể từ lần reset peak;
- **max_memory_reserved:** peak memory reserved.

Vì allocator giữ cache, reserved thường lớn hơn allocated. Điều này không tự động là leak.

### 9.1. Hệ điều hành hiển thị gì?

nvidia-smi thường hiển thị memory process đã xin từ driver, bao gồm context và các vùng allocator giữ. Con số này không bằng live tensor memory. Đối chiếu PyTorch counters với OS-level monitoring.

### 9.2. Memory summary

torch.cuda.memory_summary() cung cấp thông tin allocator, block sizes và một số dấu hiệu fragmentation. Đây là diagnostic hữu ích khi OOM dù allocated hiện tại thấp hơn tổng capacity.

### 9.3. Memory snapshot

Một số phiên bản PyTorch hỗ trợ memory snapshot/visualization để xem allocation history và stack traces. API chi tiết phụ thuộc phiên bản; kiểm tra docs/runtime đang dùng trước khi đưa vào automation.

## 10. Những thành phần tiêu thụ GPU memory

### 10.1. Parameters

Nếu có P parameters và mỗi parameter dùng b bytes:

\[
M_{\mathrm{params}}\approx P\cdot b.
\]

Ví dụ, FP32 thường dùng 4 bytes/parameter; BF16/FP16 thường dùng 2 bytes/parameter.

### 10.2. Gradients

Gradient thường có kích thước cùng bậc với parameters. Mixed precision không nhất thiết làm mọi gradient/optimizer state giảm đúng một nửa; phụ thuộc optimizer và implementation.

### 10.3. Optimizer states

Adam thường lưu hai moving averages cho mỗi parameter. Nếu parameters, gradients và states đều FP32, riêng ba nhóm này có thể vào khoảng bốn bytes cho parameter, bốn bytes gradient và tám bytes cho hai states, chưa tính master weights, buffers hay temporary tensors. Con số thực tế phụ thuộc precision policy.

### 10.4. Activations

Activation cần giữ cho backward thường phụ thuộc batch size, layer widths, sequence length, feature maps và dtype. CNN có thể tiêu thụ nhiều memory ở feature maps độ phân giải cao; Transformer thường chịu ảnh hưởng lớn từ sequence length và attention implementation.

### 10.5. Temporary/workspace tensors

Convolution algorithms, attention kernels, optimizer updates và tensor copies có thể tạo temporary buffers. Peak memory thường xuất hiện giữa forward/backward, không nhất thiết tại cuối step.

### 10.6. Memory budget

Tổng memory không chỉ là parameters:

\[
M_{\mathrm{peak}}
\approx
M_{\mathrm{params}}
+M_{\mathrm{grad}}
+M_{\mathrm{optimizer}}
+M_{\mathrm{activations}}
+M_{\mathrm{temporary}}
+M_{\mathrm{allocator\ overhead}}.
\]

Đây là mô hình định hướng, không phải công thức chính xác cho mọi runtime.

## 11. Phân biệt OOM, memory leak và fragmentation

### 11.1. High memory footprint

Model có thể cần nhiều memory một cách hợp lệ. Peak memory ổn định qua iterations và thay đổi theo batch/sequence size thường là footprint cao, không nhất thiết leak.

### 11.2. Memory leak do giữ tensor

Ví dụ phổ biến:

- Lưu loss tensor có graph vào list qua nhiều steps;
- Giữ output/activation mà không detach;
- Dùng retain_graph=True không cần thiết;
- Closure hoặc callback giữ references;
- Cache tensors theo input mà không giới hạn.

Khi chỉ cần scalar logging, dùng loss.item() có chủ đích hoặc loss.detach() rồi chuyển CPU theo nhịp phù hợp; tránh đồng bộ mỗi step nếu performance nhạy cảm.

### 11.3. Fragmentation

Allocator có thể giữ các blocks khó tái sử dụng do kích thước allocation thay đổi. OOM có thể xảy ra dù tổng free/reserved memory nhìn có vẻ đủ, vì không có block phù hợp. Kiểm tra memory summary/snapshot và shape variability.

### 11.4. empty_cache không phải thuốc chữa leak

torch.cuda.empty_cache() trả các cached blocks chưa dùng về CUDA allocator/driver để ứng dụng khác có thể dùng. Nó không giải phóng tensor còn được tham chiếu và không giảm live memory. Gọi mỗi iteration thường gây thêm allocation overhead.

### 11.5. Chẩn đoán theo thời gian

Đo allocated/reserved ở cùng điểm mỗi iteration sau warm-up. Nếu allocated tăng đều mà không có lý do shape/batch change, tìm references giữ graph/tensor. Nếu allocated ổn định nhưng reserved tăng theo shape diversity, xem allocator behavior và memory fragmentation.

## 12. PyTorch Profiler: cấu hình cơ bản

PyTorch Profiler có thể thu thập CPU và CUDA activities, operator shapes, memory events và stack traces.

### 12.1. Chọn activities

- CPU activity để đo operator/host-side work;
- CUDA activity khi chạy trên NVIDIA GPU;
- Có thể chỉ profile CPU nếu không có CUDA hoặc câu hỏi chỉ liên quan CPU.

### 12.2. Schedule

Profiler schedule thường gồm:

- wait: số steps bỏ qua;
- warmup: số steps khởi động profiler;
- active: số steps ghi trace;
- repeat: số chu kỳ lặp.

Schedule giúp tránh ghi trace quá dài và tập trung vào steady-state.

### 12.3. record_shapes và profile_memory

record_shapes lưu input shapes, hữu ích để liên hệ operator với batch/sequence dimensions nhưng tăng overhead và metadata. profile_memory thu thập memory events; cũng làm tăng overhead.

### 12.4. with_stack

with_stack ghi stack trace để truy nguồn operator. Hữu ích khi cần tìm call site nhưng tốn tài nguyên và có thể làm trace lớn.

### 12.5. Không profile toàn bộ epoch ngay từ đầu

Bắt đầu bằng vài active steps đại diện. Sau khi tìm được bottleneck, tạo targeted profile nhỏ hơn để xác nhận.

## 13. Đặt nhãn vùng code với record_function

record_function cho phép đặt tên cho các vùng logic trong timeline, ví dụ:

- data_wait;
- host_to_device;
- forward;
- loss;
- backward;
- optimizer;
- validation;
- checkpoint.

Các nhãn giúp nối operator-level events với cấu trúc chương trình. Không đặt quá nhiều range nhỏ nếu overhead và trace noise làm khó đọc.

## 14. PyTorch — profiling một training loop

Ví dụ dưới đây minh họa cách profile một số steps sau warm-up. DataLoader và model phải được tạo trước; code giả định batch là cặp input, label và model đã đặt trên device.

~~~python
import torch
from torch.profiler import (
    profile,
    ProfilerActivity,
    schedule,
    tensorboard_trace_handler,
    record_function,
)

def profile_training(
    model,
    dataloader,
    optimizer,
    loss_fn,
    device,
    log_dir="./profiler_logs",
):
    device = torch.device(device)
    activities = [ProfilerActivity.CPU]

    if device.type == "cuda":
        activities.append(ProfilerActivity.CUDA)

    model.train()
    iterator = iter(dataloader)

    with profile(
        activities=activities,
        schedule=schedule(wait=1, warmup=1, active=4, repeat=1),
        on_trace_ready=tensorboard_trace_handler(log_dir),
        record_shapes=True,
        profile_memory=True,
        with_stack=True,
    ) as prof:
        for _ in range(6):
            with record_function("data_wait"):
                try:
                    inputs, labels = next(iterator)
                except StopIteration:
                    iterator = iter(dataloader)
                    inputs, labels = next(iterator)

            with record_function("host_to_device"):
                inputs = inputs.to(device, non_blocking=True)
                labels = labels.to(device, non_blocking=True)

            optimizer.zero_grad(set_to_none=True)

            with record_function("forward"):
                outputs = model(inputs)

            with record_function("loss"):
                loss = loss_fn(outputs, labels)

            with record_function("backward"):
                loss.backward()

            with record_function("optimizer"):
                optimizer.step()

            prof.step()

    return prof
~~~

Trong ví dụ, DataLoader cần trả CPU tensors; non_blocking transfer có lợi nhất khi nguồn host memory được pin và điều kiện copy cho phép. Với workload thật, cần warm-up riêng trước đoạn active nếu muốn loại cold-start khỏi trace. Profiler schedule ở đây bỏ một step, warm-up một step và ghi bốn steps.

## 15. Đọc operator table và trace

### 15.1. CPU table

~~~python
print(
    prof.key_averages().table(
        sort_by="self_cpu_time_total",
        row_limit=25,
    )
)
~~~

Xem self CPU time để tìm operators tiêu tốn host time. Kiểm tra số calls; một operator rất nhanh nhưng gọi hàng triệu lần có thể đáng chú ý.

### 15.2. CUDA table

~~~python
print(
    prof.key_averages().table(
        sort_by="self_cuda_time_total",
        row_limit=25,
    )
)
~~~

Tên cột có thể thay đổi theo phiên bản PyTorch. Dùng bảng do phiên bản đang cài hỗ trợ và kiểm tra documentation nếu key không tồn tại.

### 15.3. Group by input shape

~~~python
print(
    prof.key_averages(group_by_input_shape=True).table(
        sort_by="self_cuda_time_total",
        row_limit=30,
    )
)
~~~

Group theo shape giúp thấy cùng operator có chi phí khác nhau ở các input dimensions. Điều này hữu ích khi sequence lengths hoặc image sizes thay đổi.

### 15.4. TensorBoard trace

Profiler trace handler ghi trace theo thư mục. Có thể mở bằng TensorBoard profiler plugin nếu phiên bản đã cài hỗ trợ. Timeline cho biết CPU thread, CUDA streams, kernel launches, copies và gaps.

### 15.5. Đọc critical path

Tìm khoảng GPU idle, host enqueue gaps, synchronization waits và copy/compute overlap. Tối ưu operation có tổng thời gian lớn nhưng nằm ngoài critical path có thể không cải thiện step latency.

## 16. Phân tích DataLoader và input pipeline

### 16.1. Đo thời gian chờ batch

Dùng record_function quanh next(iterator) hoặc đo riêng thời gian DataLoader trả batch. Nếu thời gian chờ lớn, kiểm tra storage, decode, transforms, collation và worker startup.

### 16.2. num_workers

Thử một dải worker count phù hợp số CPU cores và chi phí transform. Quá ít worker khiến GPU chờ; quá nhiều worker có thể gây contention, tăng RAM và làm throughput giảm.

### 16.3. pin_memory

pin_memory=True tạo host tensors trong page-locked memory, có thể hỗ trợ H2D transfer bất đồng bộ. Nó tiêu thụ tài nguyên host và không phải lúc nào cũng nhanh hơn, nhất là batch nhỏ hoặc CPU-only.

### 16.4. persistent_workers

Giữ worker sống giữa các epochs để tránh startup overhead. Hữu ích khi nhiều epochs và worker initialization tốn thời gian; cần kiểm soát state/random seeds trong worker.

### 16.5. prefetch_factor

Điều chỉnh số batches worker chuẩn bị trước. Prefetch quá thấp có thể làm pipeline đói dữ liệu; quá cao tăng RAM và queueing. Đo theo batch size và transform cost.

### 16.6. Vectorized transforms

Ưu tiên xử lý theo batch hoặc thư viện transform tối ưu nếu phù hợp. Nhưng cần kiểm tra output equivalence, dtype, interpolation và label mapping.

## 17. Host-to-device transfer và overlap

### 17.1. non_blocking transfer

inputs.to(device, non_blocking=True) có thể enqueue copy bất đồng bộ khi điều kiện phù hợp, thường cần pinned host memory. Nó không tự động bảo đảm overlap; phải xem stream dependencies và timeline.

### 17.2. Double buffering

Có thể chuẩn bị batch tiếp theo trong khi GPU xử lý batch hiện tại. Thiết kế này cần quản lý stream/event và lifetime tensors đúng; sai dependency có thể gây race hoặc dùng dữ liệu chưa copy xong.

### 17.3. Giảm copy không cần thiết

Giữ batch trên GPU nếu dataset nhỏ và memory đủ; tránh chuyển CPU/GPU qua lại trong inner loop; gom nhiều tensors nhỏ nếu overhead copy cao.

### 17.4. Kiểm tra thực tế

Đo end-to-end throughput trước và sau thay đổi. Nếu CUDA event time không đổi nhưng wall-clock cải thiện, lợi ích có thể đến từ overlap/input pipeline; nếu device time cải thiện nhưng end-to-end không đổi, bottleneck có thể nằm ở CPU/I/O.

## 18. Kernel launch, operator fusion và torch.compile

### 18.1. Nhiều operations nhỏ

Một model có nhiều elementwise operations, normalization và reshape có thể bị Python dispatch/kernel launch overhead. Với batch nhỏ, overhead này có thể chiếm tỷ lệ lớn.

### 18.2. Operator fusion

Fusion kết hợp operations để giảm launches và intermediate memory traffic. torch.compile có thể giúp một số model/workload nhưng cần warm-up/compile time và có thể graph break hoặc tăng memory.

### 18.3. Đo compile đúng cách

Tách compile time khỏi steady-state execution. Chạy warm-up đủ để compiler cache/kernel specialization ổn định. Báo cả startup latency nếu ứng dụng thực tế nhạy với cold-start.

### 18.4. Dynamic shapes

Nhiều shapes có thể làm compilation specialization tăng hoặc làm giảm khả năng reuse. Bucket sequence lengths hoặc pad theo nhóm có thể cải thiện hiệu năng, nhưng padding tăng compute; benchmark trade-off.

### 18.5. CUDA Graphs

CUDA Graphs có thể giảm CPU launch overhead trong workload lặp lại, shape/static memory phù hợp. Chúng yêu cầu quản lý static input/output buffers và có ràng buộc capture; không phải giải pháp tổng quát cho dynamic control flow.

## 19. GPU compute và memory bandwidth

### 19.1. Batch size

Tăng batch size có thể cải thiện GPU occupancy và amortize launch overhead, nhưng tăng activation memory và có thể đổi optimization behavior. Đo throughput, latency, convergence và peak memory cùng nhau.

### 19.2. Precision

FP16/BF16 có thể tăng throughput và giảm memory trên GPU hỗ trợ tensor cores. BF16 có exponent range rộng hơn FP16 nhưng precision mantissa thấp hơn; FP16 thường cần loss scaling trong training. Không mặc định mọi operator đều chạy ở low precision.

### 19.3. Channels-last

Với một số CNN/GPU, memory format channels_last có thể cải thiện convolution performance. Đo end-to-end và đảm bảo input/model tensors cùng format; một số operations có thể gây format conversion.

### 19.4. Kernel efficiency

Nếu một kernel chiếm phần lớn GPU time, kiểm tra input dimensions, dtype, memory layout và algorithm selection. Nsight Compute có thể giúp đo occupancy, memory throughput và instruction mix.

### 19.5. Roofline intuition

Arithmetic intensity là số phép tính trên mỗi byte dữ liệu di chuyển. Kernel có intensity thấp dễ bị giới hạn bởi memory bandwidth; kernel có intensity cao có thể bị giới hạn bởi compute. Đây là mô hình định hướng, không phải kết luận chỉ từ operator duration.

## 20. Đo và phân tích GPU memory bằng PyTorch

~~~python
def cuda_memory_report(device=None):
    if not torch.cuda.is_available():
        return {"cuda_available": False}

    device = torch.cuda.current_device() if device is None else device

    return {
        "allocated_mb": torch.cuda.memory_allocated(device) / (1024 ** 2),
        "reserved_mb": torch.cuda.memory_reserved(device) / (1024 ** 2),
        "max_allocated_mb": torch.cuda.max_memory_allocated(device) / (1024 ** 2),
        "max_reserved_mb": torch.cuda.max_memory_reserved(device) / (1024 ** 2),
    }


def measure_peak_memory(run_workload, device=None):
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available")

    device = torch.cuda.current_device() if device is None else device
    torch.cuda.synchronize(device)
    torch.cuda.reset_peak_memory_stats(device)

    result = run_workload()

    torch.cuda.synchronize(device)
    memory = cuda_memory_report(device)
    return result, memory
~~~

Gọi reset_peak_memory_stats ngay trước vùng workload cần đo và synchronize ở ranh giới phép đo. Không đặt synchronize ở mọi operator vì nó làm thay đổi scheduling. Để so sánh hai cấu hình, dùng cùng workload và reset peak theo cùng cách.

## 21. Các biện pháp giảm memory footprint

### 21.1. Mixed precision

~~~python
def train_step_amp(model, optimizer, loss_fn, inputs, labels, scaler):
    optimizer.zero_grad(set_to_none=True)

    with torch.autocast(
        device_type="cuda",
        dtype=torch.float16,
    ):
        outputs = model(inputs)
        loss = loss_fn(outputs, labels)

    scaler.scale(loss).backward()
    scaler.step(optimizer)
    scaler.update()
    return loss.detach()
~~~

Tạo một GradScaler cho training run rồi truyền vào từng step; không khởi tạo scaler lại ở mỗi batch. Ví dụ dùng FP16 trên CUDA. BF16 thường không cần loss scaling trên thiết bị hỗ trợ; khi đó có thể dùng autocast với dtype=torch.bfloat16 và backward/optimizer step thông thường. Kiểm tra API theo phiên bản PyTorch và giữ một số reductions/loss calculations ở precision phù hợp nếu cần.

### 21.2. Gradient accumulation

Chia effective batch thành nhiều micro-batches để giảm activation peak. Nếu loss reduction là mean, scale loss theo số accumulation steps hoặc theo số samples thực tế trong micro-batch cuối để giữ gradient tương đương batch lớn.

~~~python
def train_with_gradient_accumulation(
    model,
    optimizer,
    loss_fn,
    micro_batches,
    accumulation_steps,
):
    optimizer.zero_grad(set_to_none=True)

    for inputs, labels in micro_batches:
        outputs = model(inputs)
        loss = loss_fn(outputs, labels) / accumulation_steps
        loss.backward()

    optimizer.step()
~~~

Ví dụ giả định mỗi micro-batch có cùng số samples và micro_batches có đúng accumulation_steps phần tử. Nếu kích thước micro-batch khác nhau, cần scale theo tổng số samples thay vì chia đều đơn giản. BatchNorm và các layer phụ thuộc batch có thể khiến accumulation không tương đương một batch lớn.

### 21.3. Activation checkpointing

Checkpointing chỉ lưu một phần activations và recompute các vùng trong backward. Nó đổi compute lấy memory. Chọn block có activation footprint lớn và đo cả step time lẫn peak memory.

### 21.4. Gradient set_to_none

optimizer.zero_grad(set_to_none=True) có thể giảm memory writes và phân biệt gradient chưa được tạo với gradient zero. Kiểm tra optimizer/model code nếu logic phụ thuộc vào zero tensors.

### 21.5. Giảm batch/sequence length

Giảm batch size, bucket sequence, crop resolution hoặc dùng patching có thể giảm peak activation. Nhưng cần đánh giá ảnh hưởng tới model quality và throughput.

### 21.6. Optimizer states

Optimizer state có thể chiếm nhiều memory. Cân nhắc optimizer phù hợp, state sharding hoặc optimizer implementations tiết kiệm memory khi model lớn. Không đổi optimizer chỉ dựa trên memory nếu chưa đo ảnh hưởng convergence.

## 22. Các lỗi phổ biến trong memory management

### 22.1. Giữ computation graph

Lưu loss hoặc outputs có graph qua nhiều iterations có thể giữ activations. Khi log, lưu detached scalar hoặc Python number theo tần suất hợp lý.

### 22.2. retain_graph=True

Chỉ dùng khi cần backward nhiều lần trên cùng graph. Bật mặc định có thể giữ graph lâu hơn và tăng memory.

### 22.3. Validation thiếu no_grad/inference_mode

Inference/evaluation không cần gradient nên dùng torch.no_grad() hoặc torch.inference_mode() khi phù hợp. Điều này giảm graph memory và overhead.

### 22.4. Cache không giới hạn

Lưu embeddings/predictions cho mọi sample trên GPU có thể làm memory tăng theo dataset size. Chuyển sang CPU/disk hoặc dùng bounded cache.

### 22.5. Dynamic shapes và fragmentation

Kích thước tensor thay đổi liên tục có thể tạo allocation patterns khó tái sử dụng. Bucketing/padding có thể giảm variability nhưng phải đo padding waste.

## 23. Inference profiling và latency optimization

### 23.1. Batch latency và throughput

Batch lớn thường tăng throughput nhưng có thể tăng latency per request và memory. Đo ở batch/concurrency thực tế, không chỉ batch tối đa vừa GPU.

### 23.2. Warm/cold latency

Báo cold-start (load weights, compile, context init) riêng với steady-state. Với server, tính cả queueing, preprocessing, network và postprocessing.

### 23.3. Percentiles

Đo p50/p95/p99 qua nhiều requests. Tail latency có thể tăng do variable input lengths, memory allocation, CPU contention hoặc batching policy.

### 23.4. Dynamic batching

Gom requests có thể tăng GPU utilization nhưng tạo queue delay. Tối ưu theo latency SLO và throughput, không chỉ GPU utilization.

### 23.5. Inference mode

model.eval() đổi behavior của dropout/batchnorm; torch.inference_mode() tắt autograd overhead. Đảm bảo benchmark dùng đúng execution mode của production.

## 24. Distributed training và profiler

### 24.1. Data parallelism

DDP có thể overlap gradient communication với backward computation. Nếu bucket synchronization chờ nhau hoặc network bandwidth thấp, communication trở thành bottleneck.

### 24.2. Compute/communication overlap

Timeline giúp phát hiện all-reduce bắt đầu muộn, GPU chờ communication hoặc imbalance giữa ranks. So sánh rank timelines và batch processing times.

### 24.3. Load imbalance

Nếu mỗi rank nhận sequence lengths/graph sizes khác nhau, rank chậm nhất quyết định step time. Bucket/group samples và kiểm tra distributed sampler.

### 24.4. Profile từng rank

Ghi rank ID, local batch shape, communication events và GPU mapping. Không chỉ profile rank 0 nếu bottleneck nằm ở rank khác.

### 24.5. Scaling efficiency

\[
Speedup(N)=\frac{T_1}{T_N},
\qquad
Efficiency(N)=\frac{Speedup(N)}{N}.
\]

So sánh cùng global batch hoặc cùng per-GPU batch và ghi rõ protocol. Communication overhead, input pipeline và synchronization có thể làm scaling sublinear.

## 25. Quy trình chẩn đoán bottleneck

Một workflow thực tế:

1. Đo baseline end-to-end: throughput, latency, peak memory;
2. Chạy workload đủ warm-up và chọn vài steps đại diện;
3. Profile CPU + CUDA, có nhãn các vùng logic;
4. Xem timeline và operator tables;
5. Xác định critical path và bottleneck chính;
6. Đặt giả thuyết cụ thể, ví dụ DataLoader wait chiếm 35% wall time;
7. Thay một yếu tố, ví dụ tăng workers hoặc bật pinned memory;
8. Benchmark lại không profiler trên cùng workload;
9. Kiểm tra quality/convergence và memory;
10. Ghi kết quả và quyết định giữ hay rollback.

### 25.1. Cây quyết định nhanh

| Quan sát | Kiểm tra tiếp | Hướng thử nghiệm |
|---|---|---|
| GPU idle giữa batches | DataLoader wait, CPU trace | Workers, decode, prefetch |
| H2D copy dài | Batch size, pinned memory, copies | Pin memory, non-blocking, reduce copies |
| Nhiều kernels rất nhỏ | Launch gaps, Python overhead | Fusion, compile, batching |
| Một kernel chiếm phần lớn GPU time | Shape, dtype, layout | AMP, channels-last, kernel tuning |
| Peak memory tăng theo step | Tensor references, graph retention | Detach, no_grad, remove retained graph |
| OOM dù allocated không sát capacity | Reserved, memory summary | Shape bucketing, inspect fragmentation |
| DDP ranks chờ nhau | All-reduce, rank imbalance | Bucket tuning, balanced batches |
| GPU event nhanh nhưng wall-clock chậm | CPU/I/O/postprocessing | Profile end-to-end pipeline |

## 26. Thiết kế thí nghiệm tối ưu

### 26.1. Baseline cố định

Ghi throughput, latency, peak allocated/reserved, CPU utilization, GPU timeline, model quality và compute cost.

### 26.2. Một giả thuyết mỗi lần

Ví dụ: “DataLoader đang cấp batch chậm vì decode CPU” hoặc “activation memory làm batch size bị giới hạn”. Mỗi thay đổi cần liên hệ trực tiếp với giả thuyết.

### 26.3. Paired benchmark

Chạy cấu hình A và B trên cùng samples, seeds và environment khi có thể. Xen kẽ thứ tự A/B nếu nhiệt độ, GPU clock hoặc shared load có thể drift theo thời gian.

### 26.4. Đánh giá nhiều metric

Tối ưu throughput nhưng không kiểm tra validation quality có thể thay đổi convergence. Tối ưu memory nhưng làm latency tăng có thể không phù hợp inference. Báo speed, memory, quality và operational constraints cùng nhau.

### 26.5. Amdahl's law

Nếu phần được tối ưu chiếm tỷ lệ p của tổng thời gian và tăng tốc phần đó lên s lần, speedup tổng:

\[
Speedup=\frac{1}{(1-p)+p/s}.
\]

Nếu DataLoader chiếm 10% thời gian, làm nó nhanh gấp đôi chỉ cải thiện tổng khoảng 5%. Công thức giả định các phần không overlap; dùng như ước lượng trực giác, không thay timeline.

## 27. Ví dụ báo cáo trước và sau tối ưu

Bảng sau chỉ là số minh họa cho cách ghi kết quả, không phải benchmark thực tế.

| Chỉ số | Baseline | Sau tối ưu | Thay đổi |
|---|---:|---:|---:|
| Throughput | 420 samples/s | 560 samples/s | +33,3% |
| Median step time | 238 ms | 179 ms | -24,8% |
| Peak allocated memory | 13,2 GB | 9,1 GB | -31,1% |
| Peak reserved memory | 14,8 GB | 10,6 GB | -28,4% |
| Validation metric | 0,914 | 0,913 | Gần như giữ nguyên |

Một báo cáo tốt còn ghi GPU/CPU, batch size, dtype, worker count, warm-up, số repetitions, confidence intervals, PyTorch/CUDA versions và thay đổi cấu hình. Không so sánh các con số nếu workload hoặc điều kiện đo khác nhau.

## 28. Các lỗi thường gặp

1. **Chỉ nhìn GPU utilization:** không biết GPU chờ vì input, synchronization hay kernel ngắn.
2. **Đo CUDA bằng perf_counter mà không synchronize:** chỉ đo thời gian enqueue.
3. **Synchronize mọi iteration:** làm mất overlap và thay đổi workload.
4. **Profile từ step đầu:** cold-start làm méo steady-state.
5. **Profile cả epoch không cần thiết:** trace lớn, overhead cao và khó đọc.
6. **Nhầm self time với total time:** quy sai chi phí cho parent/child operators.
7. **Cộng thời gian kernel song song:** vượt quá wall-clock critical path.
8. **Tăng num_workers vô hạn:** gây CPU/RAM contention.
9. **Cho rằng non_blocking luôn overlap:** cần pinned memory và stream dependency phù hợp.
10. **Nhầm reserved với allocated:** cache allocator không đồng nghĩa memory leak.
11. **Gọi empty_cache mỗi step:** tạo overhead và không giải phóng live tensors.
12. **Lưu loss/output còn graph:** memory tăng qua iterations.
13. **Bật retain_graph không cần thiết:** giữ computation graph.
14. **So peak memory ở ranh giới khác nhau:** kết quả không công bằng.
15. **Đổi nhiều hyperparameters cùng lúc:** không xác định được nguyên nhân.
16. **Chỉ tối ưu microbenchmark:** không cải thiện end-to-end.
17. **Bỏ qua compile/warm-up time:** báo steady-state như cold-start.
18. **Không kiểm tra model quality:** speedup có thể đổi convergence/accuracy.
19. **Chỉ profile một rank trong DDP:** bỏ qua straggler.
20. **Không lưu môi trường đo:** kết quả không tái lập.

## 29. Bài tập thực hành

### Bài 1 — Phân loại bottleneck

Một training run có GPU utilization thấp, CPU usage cao, và profiler cho thấy khoảng 40% wall time nằm trong DataLoader wait.

1. Bottleneck có khả năng là gì?
2. Nêu bốn yếu tố cần kiểm tra.
3. Vì sao tăng GPU batch compute có thể không giải quyết được vấn đề?

### Bài 2 — CUDA timing

Một đoạn code dùng perf_counter quanh model(x) trên CUDA và báo 3 ms. Sau khi synchronize trước/sau, thời gian là 18 ms.

1. Vì sao có chênh lệch?
2. Khi nào nên dùng CUDA events?
3. Vì sao không nên synchronize mọi training step trong benchmark throughput?

### Bài 3 — Allocated và reserved

PyTorch báo allocated 8 GB, reserved 15 GB, còn nvidia-smi hiển thị 16 GB.

1. Giải thích sự khác biệt.
2. Có đủ bằng chứng kết luận memory leak không?
3. Cần xem diagnostic nào tiếp theo?

### Bài 4 — Memory tăng dần

Allocated memory tăng khoảng 100 MB mỗi iteration dù batch shape cố định.

1. Nêu ba nguyên nhân có thể.
2. Vì sao lưu loss tensor vào list có thể giữ computation graph?
3. Cách sửa khi chỉ cần log scalar?

### Bài 5 — Profiler schedule

Một profiler dùng wait=2, warmup=1, active=4, repeat=1.

1. Những steps nào được ghi trace?
2. Vì sao cần warm-up?
3. Vì sao nên giới hạn active steps?

### Bài 6 — Input pipeline

GPU timeline có khoảng trống dài trước mỗi forward. CPU trace cho thấy decode ảnh chiếm nhiều thời gian.

1. Nêu ba hướng tối ưu.
2. Khi nào pin_memory có ích?
3. Vì sao phải benchmark lại end-to-end?

### Bài 7 — Memory optimization

Model OOM ở batch size 64 nhưng chạy được ở batch 16. Hãy đề xuất thứ tự thử mixed precision, gradient accumulation, activation checkpointing và giảm sequence length; nêu trade-off.

### Bài 8 — Thiết kế profiling protocol

Thiết kế benchmark so sánh hai phiên bản training pipeline. Nêu warm-up, measured steps, profiler activities, trace labels, CPU/GPU timing, memory counters, repetitions, model quality và cách báo cáo.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Nhiều khả năng input-bound/CPU-bound. Kiểm tra storage/decode, transforms, worker count, collation, CPU thread contention, pinned memory và batch transfer. GPU compute tăng không giúp nếu GPU vẫn phải chờ batch.

**Bài 2.** CUDA enqueue bất đồng bộ nên perf_counter có thể kết thúc trước khi GPU hoàn tất. CUDA events đo elapsed time trên stream; synchronize ở ranh giới đo. Synchronize từng step ngăn overlap giữa CPU, transfer và GPU, làm thay đổi throughput thực.

**Bài 3.** Allocated là memory của live tensors; reserved là memory allocator giữ để tái sử dụng; nvidia-smi còn phản ánh context/driver allocations. Chưa đủ bằng chứng leak. Theo dõi allocated/reserved qua cùng ranh giới step, memory_summary/snapshot và references giữ tensor.

**Bài 4.** Có thể giữ outputs/loss graph trong list, retain_graph không cần, cache tensors không giới hạn hoặc shape/allocation pattern thay đổi. Loss giữ reference đến graph và activations. Dùng loss.detach() hoặc scalar .item() theo tần suất hợp lý; tránh item() nếu synchronization mỗi step ảnh hưởng throughput.

**Bài 5.** Hai steps đầu wait/warmup không ghi active trace; bốn active steps kế tiếp được ghi. Warm-up loại initialization/kernel selection/cache effects. Active window ngắn giảm overhead và trace size nhưng phải đủ đại diện steady-state.

**Bài 6.** Tăng/điều chỉnh DataLoader workers, tối ưu decode/vectorized transforms, cache/preprocess dữ liệu, persistent workers/prefetch, pinned memory và non-blocking copy. pin_memory có thể giúp H2D async transfer với CUDA khi source host memory pinned. Benchmark end-to-end để xác nhận GPU idle gap thực sự giảm.

**Bài 7.** Bắt đầu mixed precision nếu hardware/model hỗ trợ; sau đó gradient accumulation để giảm micro-batch activation peak mà giữ effective batch; activation checkpointing đổi compute lấy memory; giảm sequence length nếu task cho phép vì attention/activation cost tăng theo length. Đo quality, throughput, peak memory và convergence sau mỗi thay đổi.

**Bài 8.** Cố định model/data/config; warm-up đủ; profile CPU và CUDA trên một số steps đại diện với labels cho data wait, transfer, forward, loss, backward, optimizer; đo end-to-end wall-clock và CUDA events riêng; reset peak memory trước vùng đo; chạy nhiều repetitions, cùng samples/seeds; báo throughput, latency, allocated/reserved, CPU/GPU traces, validation quality và environment versions. Dùng profiler để chẩn đoán, benchmark không profiler để kết luận speedup.

</details>

## 30. Checklist sử dụng profiler

**Trước khi đo**

- [ ] Xác định workload và metric chính: throughput, latency hay peak memory.
- [ ] Dùng input shapes/batch sizes đại diện.
- [ ] Ghi phần cứng, software versions, dtype và configuration.
- [ ] Có warm-up và tách cold-start khỏi steady-state.
- [ ] Cố định samples, seeds và preprocessing.

**Khi profile**

- [ ] Thu CPU activity và CUDA activity khi phù hợp.
- [ ] Dùng schedule giới hạn active steps.
- [ ] Đặt record_function cho data wait, transfer, forward, loss, backward và optimizer.
- [ ] Bật record_shapes/profile_memory/with_stack khi cần, hiểu overhead.
- [ ] Đọc CPU/GPU tables cùng timeline.
- [ ] Xem critical path, gaps, copies và synchronization.

**Bộ nhớ**

- [ ] Đo allocated, reserved và peak counters.
- [ ] Reset peak ở cùng ranh giới.
- [ ] Kiểm tra tensor references và computation graph.
- [ ] Phân biệt live memory với allocator cache.
- [ ] Dùng memory summary/snapshot khi OOM khó giải thích.

**Sau tối ưu**

- [ ] Thay một yếu tố theo giả thuyết rõ.
- [ ] Benchmark lại không profiler.
- [ ] Đo end-to-end cùng device time.
- [ ] Kiểm tra model quality, convergence và latency.
- [ ] Báo repetitions, variability và environment.
- [ ] Lưu trace, config, code version và kết quả.

Profiler biến cảm giác “mô hình chạy chậm” thành các giả thuyết có thể kiểm chứng: CPU đang chuẩn bị dữ liệu, GPU đang tính toán, copy đang chờ, kernel launch quá nhỏ hay memory footprint đang giới hạn batch. PyTorch Profiler giúp nối các operators với timeline; CUDA events đo thời gian device; memory counters phân biệt tensor đang dùng với allocator cache. Kết quả tối ưu chỉ đáng tin khi được xác nhận bằng benchmark end-to-end trên workload đại diện và vẫn giữ chất lượng mô hình trong **AI_DEEP_LEARNING**.

