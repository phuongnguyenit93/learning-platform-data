# Đo latency, throughput, bộ nhớ và kích thước mô hình khi suy luận

> **Học phần:** **AI_DEEP_LEARNING** — chương **Đánh giá mô hình**. Đánh giá một mạng nơ-ron không dừng ở accuracy, F1 hay loss. Khi đưa mô hình vào ứng dụng, hệ thống còn phải trả lời nhanh, xử lý đủ yêu cầu, nằm trong giới hạn RAM/VRAM và có kích thước artifact phù hợp để lưu trữ hoặc triển khai trên thiết bị. Bài học hướng dẫn đo **latency, throughput, bộ nhớ và kích thước mô hình khi inference**, phân biệt các chế độ đo, thiết kế benchmark công bằng và diễn giải kết quả theo điều kiện triển khai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **latency**, **throughput**, thời gian xử lý một batch, thời gian đầu-cuối và thời gian chờ của yêu cầu.
2. Đo latency theo các thống kê phù hợp như median, p90, p95, p99; giải thích vì sao chỉ báo cáo trung bình có thể che khuất đuôi phân phối.
3. Tính throughput theo requests/sec, samples/sec, tokens/sec, frames/sec hoặc đơn vị chuyên biệt của nhiệm vụ.
4. Thiết kế benchmark với warmup, synchronization, số lần lặp, batch size, input shape, concurrency và tải hệ thống được kiểm soát.
5. Phân biệt **model parameter memory**, bộ nhớ artifact trên đĩa, CPU RAM, GPU allocated/reserved/peak và memory của toàn tiến trình.
6. Tính kích thước trọng số từ số tham số và dtype; đo dung lượng checkpoint, đồng thời hiểu các thành phần phụ như optimizer state, metadata và serialization.
7. Dùng PyTorch để đo inference latency, throughput, CUDA memory và số tham số theo một protocol có thể lặp lại.
8. Đọc kết quả theo ràng buộc ứng dụng, không so sánh các con số được đo trong điều kiện khác nhau như thể chúng tương đương.

## 2. Bốn câu hỏi khác nhau khi đánh giá inference

Một mô hình có thể chính xác nhưng chậm, hoặc nhanh nhưng chiếm quá nhiều bộ nhớ. Bốn nhóm đại lượng sau bổ sung cho nhau:

| Đại lượng | Câu hỏi | Đơn vị thường gặp |
| --- | --- | --- |
| **Latency** | Một yêu cầu mất bao lâu để có kết quả? | ms/request, ms/sample, ms/batch |
| **Throughput** | Trong một đơn vị thời gian hệ thống xử lý được bao nhiêu công việc? | requests/s, samples/s, tokens/s, images/s |
| **Memory** | Khi nạp và chạy mô hình cần bao nhiêu bộ nhớ? | MiB, GiB, peak RAM/VRAM |
| **Model size** | Tham số/checkpoint/artifact chiếm bao nhiêu dung lượng? | parameters, MB, MiB, GB, GiB |

Không thể suy ra throughput chỉ từ latency đơn lẻ nếu không biết batch size và concurrency. Cũng không thể suy ra GPU peak memory chỉ từ số tham số: inference còn cần activation, workspace của kernel, input/output, cache và bộ nhớ runtime.

### 2.1. Latency có nhiều ranh giới đo

Một yêu cầu inference có thể đi qua:

~~~text
Client
  -> network / API gateway
  -> queue / scheduler
  -> decode + preprocessing
  -> host-to-device transfer
  -> model forward
  -> postprocessing
  -> serialization + response
Client nhận kết quả
~~~

Các loại latency:

- **Model latency:** thời gian thực hiện forward của mô hình trong điều kiện benchmark cụ thể.
- **Device execution time:** thời gian kernel/compute trên accelerator, thường đo bằng CUDA events hoặc profiler.
- **Service latency:** thời gian từ lúc request tới service đến lúc service trả kết quả.
- **End-to-end latency:** thời gian từ góc nhìn client, có thể gồm network, queue, preprocessing và serialization.
- **Queueing latency:** thời gian request chờ trước khi được xử lý.

Khi báo cáo phải ghi rõ ranh giới đo. Nếu chỉ đo forward trong Python rồi gọi đó là end-to-end latency, kết quả sẽ lạc quan hơn trải nghiệm thật của người dùng.

### 2.2. Throughput không phải nghịch đảo latency trong mọi trường hợp

Nếu một request được xử lý tuần tự, không batching và không concurrency, throughput có thể gần:

\[
\mathrm{throughput}\approx\frac{1}{\mathrm{latency}}.
\]

Nhưng khi batch hoặc nhiều request chạy đồng thời, một lượt xử lý có thể hoàn tất nhiều mẫu. Nếu batch \(B\) mất \(t_B\) giây:

\[
\mathrm{throughput}_{\mathrm{samples/s}}=\frac{B}{t_B}.
\]

Ví dụ batch 32 mất 20 ms:

\[
\frac{32}{0{,}020}=1600\ \mathrm{samples/s}.
\]

Latency batch là 20 ms; không có nghĩa mỗi sample có latency 0,625 ms trong ứng dụng online. Một request phải chờ đủ batch, và latency đầu-cuối còn có queueing delay. Batching có thể tăng throughput nhưng làm latency p95 của từng request tăng.

## 3. Định nghĩa metric và đơn vị trước khi đo

### 3.1. Latency

Với \(N\) lần đo, thời gian \(t_i\) của mỗi lần được ghi bằng giây hoặc mili giây. Các thống kê phổ biến:

\[
\mathrm{mean}=\frac1N\sum_{i=1}^{N}t_i,
\]

\[
\mathrm{p50}=\operatorname{percentile}_{50}(t),\quad
\mathrm{p95}=\operatorname{percentile}_{95}(t),\quad
\mathrm{p99}=\operatorname{percentile}_{99}(t).
\]

- **p50/median** mô tả request điển hình.
- **p95** là ngưỡng mà khoảng 95% quan sát không vượt quá trong mẫu đo.
- **p99** phản ánh phần đuôi chậm hơn; cần nhiều mẫu đủ để ước lượng có ý nghĩa.
- **max** nhạy với outlier và thời lượng benchmark; không nên dùng một mình.
- **mean** hữu ích cho tổng công việc, nhưng có thể bị kéo bởi outlier.

Phải nêu percentile được tính trên **request**, **batch**, hay **một lượt gọi model**. Không lấy percentile của batch latency rồi gọi đó là per-request latency nếu batch chứa nhiều yêu cầu.

### 3.2. Throughput

Các công thức cơ bản:

\[
\mathrm{requests/s}=\frac{\text{số request hoàn tất}}{\text{wall-clock seconds}},
\]

\[
\mathrm{samples/s}=\frac{\text{số sample hoàn tất}}{\text{wall-clock seconds}},
\]

\[
\mathrm{tokens/s}=\frac{\text{số token được xử lý hoặc sinh ra}}{\text{wall-clock seconds}}.
\]

Với language model, phải phân biệt:

- **Prompt/prefill tokens/sec:** token đầu vào được xử lý.
- **Decode tokens/sec:** token đầu ra được sinh theo bước tự hồi quy.
- **Total tokens/sec:** tổng token đầu vào và đầu ra, chỉ dùng khi định nghĩa rõ.
- **Per-request output tokens/sec:** hữu ích cho từng request, nhưng có thể khác aggregate throughput của hệ thống.

Với audio, có thể báo audio-seconds/sec hoặc frames/sec; với video báo frames/sec; với graph báo nodes/sec và edges/sec nếu kích thước graph khác nhau. Chọn đơn vị phản ánh lượng công việc hữu ích, đồng thời ghi shape/độ dài đầu vào.

### 3.3. Batch latency và per-sample latency

Nếu một batch gồm \(B\) mẫu chạy trong \(t_B\), một con số tham khảo là:

\[
\mathrm{amortized\ time/sample}=\frac{t_B}{B}.
\]

Đây là chi phí thời gian được phân bổ bình quân trên batch, **không phải latency mà một request riêng lẻ quan sát được**. Với online service, request có thể đợi batch được lấp đầy hoặc hết thời gian chờ batching. Phải đo queueing và response time theo request để đánh giá SLA.

### 3.4. MiB, MB, GiB và GB

Các đơn vị bộ nhớ thường bị trộn lẫn:

- 1 byte = 8 bit.
- 1 MB = 1.000.000 bytes; 1 MiB = \(2^{20}=1.048.576\) bytes.
- 1 GB = \(10^9\) bytes; 1 GiB = \(2^{30}\) bytes.

Khi lấy bộ nhớ từ PyTorch, nên đổi và ghi đơn vị rõ ràng. Khi xem file size từ hệ điều hành, cần ghi file size theo byte hoặc nêu rõ hệ thống hiển thị MB/MiB. Không so sánh 500 MB với 500 MiB mà bỏ qua chênh lệch đơn vị.

## 4. Thiết kế benchmark latency có thể tin cậy

### 4.1. Warmup trước khi đo

Lần gọi đầu tiên có thể chậm do:

- CUDA context initialization;
- kernel/library autotuning hoặc compilation;
- cấp phát bộ nhớ và caching;
- nạp weights, tokenizer hoặc runtime;
- JIT/graph compilation;
- cache CPU/GPU chưa nóng.

Vì vậy cần **warmup** trước vùng đo. Warmup không được đưa vào latency steady-state nếu mục tiêu là đo steady-state, nhưng phải báo riêng **cold-start latency** nếu hệ thống cần khởi động từ trạng thái lạnh.

Một benchmark tốt thường báo ít nhất hai chế độ khi phù hợp:

1. **Cold start:** từ lúc process/service khởi động hoặc nạp model đến request đầu tiên.
2. **Warm steady-state:** sau khi model và runtime đã khởi tạo, đo các request tiếp theo.

Nếu mô hình được tải từ ổ đĩa hoặc phải compile engine, đó là chi phí triển khai thực tế; không nên xóa khỏi báo cáo nếu ứng dụng thường xuyên cold start.

### 4.2. CUDA bất đồng bộ và synchronization

Các lệnh CUDA thường được enqueue bất đồng bộ. Đo bằng **time.perf_counter()** ngay trước và sau model forward có thể chỉ đo thời gian CPU gửi lệnh, chưa chắc GPU đã hoàn tất.

Cách đo đồng bộ ở ranh giới:

~~~python
import time
import torch

if device.type == "cuda":
    torch.cuda.synchronize(device)

start = time.perf_counter()
with torch.inference_mode():
    output = model(inputs)

if device.type == "cuda":
    torch.cuda.synchronize(device)

elapsed_seconds = time.perf_counter() - start
print("latency_ms:", elapsed_seconds * 1000)
~~~

Đồng bộ trước vùng đo để chờ công việc trước đó, và sau vùng đo để bảo đảm forward hoàn tất. Không nhất thiết synchronize sau **mọi operator**; làm vậy phá overlap và làm benchmark khác điều kiện vận hành.

### 4.3. CUDA events để đo device time

CUDA events đo khoảng thời gian trên stream GPU:

~~~python
start_event = torch.cuda.Event(enable_timing=True)
end_event = torch.cuda.Event(enable_timing=True)

with torch.inference_mode():
    # Warmup đã thực hiện trước đó.
    start_event.record()
    output = model(inputs)
    end_event.record()

torch.cuda.synchronize(device)
device_ms = start_event.elapsed_time(end_event)
print("device_time_ms:", device_ms)
~~~

Đây là thời gian giữa hai event trên stream liên quan, không tự bao gồm network, queue, preprocessing trên CPU hoặc serialization. Nếu cần đo nhiều stream, phải đồng bộ event theo quan hệ stream đúng; nếu không, khoảng đo có thể không bao phủ mọi công việc.

### 4.4. Số lần lặp và phân phối

Đo quá ít lần sẽ cho kết quả nhạy với outlier. Một protocol ban đầu có thể:

- 20–100 warmup iterations tùy model/runtime;
- ít nhất vài trăm lần đo cho latency steady-state trong một benchmark nhỏ;
- lặp toàn bộ benchmark qua vài process/run độc lập khi cần so sánh nghiêm túc;
- báo p50/p95/p99 cùng mean và số lượng quan sát;
- giữ input shape, dtype, batch, device và trạng thái model giống nhau.

Không có một số iteration tối thiểu đúng cho mọi hệ thống. Với p99, cần đủ nhiều request để phần đuôi được đại diện; 100 mẫu chỉ có khoảng một quan sát ở 1% đuôi, nên ước lượng p99 rất không ổn định. Với benchmark production, thu thập request trace trong khoảng đủ dài và tải đại diện.

### 4.5. Model mode và autograd

Inference thường cần:

~~~python
model.eval()
with torch.inference_mode():
    output = model(inputs)
~~~

- **model.eval()** thay đổi hành vi của Dropout, BatchNorm và các module phụ thuộc training/eval mode.
- **torch.inference_mode()** tắt theo dõi autograd và thêm một số tối ưu so với no_grad() cho tensor inference.
- Nếu ứng dụng cần gradient (ví dụ test-time optimization hoặc attribution), đó là workload khác và không được dùng benchmark inference không-grad để đại diện.

Không dùng **model.train()** để đo inference thông thường. Với một số module tùy chỉnh, eval mode có thể thay đổi logic; hãy kiểm tra contract của model.

## 5. Đo latency và throughput bằng PyTorch

### 5.1. Benchmark một batch trên CPU hoặc CUDA

Hàm dưới đây thực hiện warmup, đồng bộ CUDA ở ranh giới đo và trả các percentile. Nó đo **model forward latency của một batch**, không bao gồm DataLoader hay API service.

~~~python
import time
import numpy as np
import torch


def synchronize_if_cuda(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)


def benchmark_batch_latency(
    model,
    inputs,
    device,
    warmup=50,
    iterations=300,
):
    model.eval()
    inputs = inputs.to(device)

    with torch.inference_mode():
        for _ in range(warmup):
            _ = model(inputs)

        synchronize_if_cuda(device)
        durations_ms = []

        for _ in range(iterations):
            synchronize_if_cuda(device)
            start = time.perf_counter()

            _ = model(inputs)

            synchronize_if_cuda(device)
            durations_ms.append(
                (time.perf_counter() - start) * 1000
            )

    values = np.asarray(durations_ms, dtype=np.float64)
    return {
        "batch_size": int(inputs.shape[0]),
        "iterations": int(iterations),
        "mean_ms": float(values.mean()),
        "p50_ms": float(np.percentile(values, 50)),
        "p95_ms": float(np.percentile(values, 95)),
        "p99_ms": float(np.percentile(values, 99)),
        "min_ms": float(values.min()),
        "max_ms": float(values.max()),
    }
~~~

Hàm trên cố ý synchronize mỗi lần để đo thời gian hoàn tất của từng forward, nên có overhead đồng bộ và có thể không đại diện throughput tối đa. Để benchmark throughput, nên chạy nhiều batch liên tục trong một vùng đo, chỉ đồng bộ trước và sau vùng đó.

### 5.2. Đo throughput bằng nhiều batch

~~~python
import time
import torch


def benchmark_throughput(
    model,
    inputs,
    device,
    warmup=20,
    iterations=200,
):
    model.eval()
    inputs = inputs.to(device)
    batch_size = int(inputs.shape[0])

    with torch.inference_mode():
        for _ in range(warmup):
            _ = model(inputs)

        if device.type == "cuda":
            torch.cuda.synchronize(device)

        start = time.perf_counter()
        for _ in range(iterations):
            _ = model(inputs)

        if device.type == "cuda":
            torch.cuda.synchronize(device)

    elapsed = time.perf_counter() - start
    total_samples = batch_size * iterations

    return {
        "elapsed_seconds": elapsed,
        "batches": iterations,
        "samples": total_samples,
        "samples_per_second": total_samples / elapsed,
        "batch_latency_amortized_ms":
            elapsed * 1000 / iterations,
    }
~~~

Throughput này đo một vòng forward lặp lại với cùng batch đã nằm trên device. Nó **không bao gồm DataLoader, copy input mỗi lần, preprocessing, queueing hoặc network**. Đây là phép đo compute throughput tương đối; nếu ứng dụng thực nhận từng request, cần benchmark theo request trace và batching policy thật.

### 5.3. So sánh nhiều batch size

Để thấy throughput/latency tradeoff, chạy cùng model trên các batch size như 1, 2, 4, 8, 16, 32... nhưng cần lưu ý:

- input shape và tổng số mẫu đo;
- warmup riêng cho từng shape;
- batch cuối có padding hay không;
- peak memory theo batch;
- model có dynamic shape hay compile theo shape;
- batch lớn có vượt giới hạn SLA hoặc bộ nhớ không.

Một bảng kết quả có thể:

| Batch size | Batch latency p50 (ms) | Samples/sec | Peak VRAM (MiB) |
| ---: | ---: | ---: | ---: |
| 1 | 4,0 | 250 | 820 |
| 8 | 7,0 | 1.143 | 1.050 |
| 32 | 18,0 | 1.778 | 1.780 |
| 64 | 34,0 | 1.882 | 2.900 |

Các số trong bảng **hoàn toàn giả định**, chỉ minh họa tradeoff: batch lớn hơn có thể tăng throughput nhưng latency batch và memory tăng. Không được coi bảng là benchmark đã đo của một GPU cụ thể.

## 6. Benchmark online: concurrency, queueing và tail latency

### 6.1. Closed-loop và open-loop load

Trong **closed-loop benchmark**, mỗi client gửi request mới sau khi request trước hoàn tất. Khi latency tăng, tốc độ gửi request cũng tự giảm; benchmark có thể che khuất tình trạng quá tải.

Trong **open-loop benchmark**, request được gửi theo tốc độ định trước, độc lập với thời gian phản hồi. Cách này giúp thấy queueing và tail latency khi arrival rate tăng, nhưng cần tránh tạo tải không thực tế.

| Chế độ | Đặc điểm | Khi hữu ích |
| --- | --- | --- |
| Single request, batch=1 | Đo latency cơ bản | Tương tác một người dùng hoặc thiết bị đơn |
| Fixed batch | Gửi nhóm mẫu cùng lúc | Offline scoring, batch inference |
| Concurrent clients | Nhiều yêu cầu đồng thời | API/service nhiều người dùng |
| Open-loop arrival rate | Request đến theo lịch/tốc độ định trước | Capacity planning và kiểm tra queue |
| Saturation test | Tăng tải đến khi throughput không tăng hoặc SLA hỏng | Xác định giới hạn hệ thống |

### 6.2. Queueing ảnh hưởng latency

Service có thể tăng throughput bằng dynamic batching: chờ một khoảng ngắn để gom request rồi chạy chung. Nhưng request đầu tiên trong batch sẽ chờ lâu hơn request đến sau. Nếu arrival rate thấp, batch có thể không đầy; nếu arrival rate cao, queue có thể tích lũy.

Khi báo latency service, nên tách:

\[
T_{\mathrm{total}}
=T_{\mathrm{queue}}+T_{\mathrm{preprocess}}
+T_{\mathrm{inference}}+T_{\mathrm{postprocess}}+T_{\mathrm{network}}.
\]

Không phải mọi hệ thống đều có thể đo chính xác từng thành phần; cần thống nhất timestamp và ranh giới instrumentation. Tổng end-to-end latency phải đo từ phía client hoặc ở một điểm bao phủ toàn bộ đường request.

### 6.3. SLA/SLO và p95/p99

Một hệ thống có mean latency 20 ms nhưng p99 500 ms có thể vẫn gây trải nghiệm tệ cho một phần người dùng. Khi yêu cầu SLA như “p95 dưới 100 ms”, cần benchmark với:

- payload size và phân phối input đại diện;
- request arrival rate, concurrency và batching policy thực tế;
- warm/cold state được xác định;
- đủ số request và thời lượng;
- lỗi, timeout, queue overflow và request bị drop cũng được ghi lại.

Không chỉ báo latency của các request thành công rồi bỏ request timeout; việc loại bỏ chúng sẽ làm tail latency trông tốt giả tạo.

## 7. Đo bộ nhớ inference

### 7.1. Các thành phần bộ nhớ

Bộ nhớ khi inference có thể gồm:

1. **Weights/parameters:** trọng số và bias của mô hình.
2. **Activations:** tensor trung gian giữa các layer.
3. **Input/output buffers:** dữ liệu đầu vào, logits, cache và kết quả.
4. **Workspace:** vùng tạm cho GEMM, convolution, attention và kernel libraries.
5. **Runtime/context:** CUDA context, allocator, framework, tokenizer hoặc runtime engine.
6. **KV cache:** với autoregressive transformer, lưu key/value của token trước đó.
7. **Memory fragmentation/reserved blocks:** vùng allocator giữ để tái sử dụng.

Vì vậy, số tham số × bytes/parameter chỉ ước lượng **kích thước raw weights**, không phải peak VRAM/RAM của inference.

### 7.2. PyTorch CUDA allocated, reserved và peak

- **memory_allocated:** bytes đang được tensor sử dụng theo allocator của PyTorch.
- **memory_reserved:** bytes allocator đã lấy từ CUDA để tái sử dụng.
- **max_memory_allocated:** peak allocated từ lần reset peak gần nhất.
- **max_memory_reserved:** peak reserved từ lần reset gần nhất.

Ví dụ:

~~~python
import torch


def cuda_memory_report(device):
    if device.type != "cuda":
        return {"device": str(device), "cuda_memory": False}

    mib = 1024 ** 2
    torch.cuda.synchronize(device)

    return {
        "device": str(device),
        "cuda_memory": True,
        "allocated_mib":
            torch.cuda.memory_allocated(device) / mib,
        "reserved_mib":
            torch.cuda.memory_reserved(device) / mib,
        "peak_allocated_mib":
            torch.cuda.max_memory_allocated(device) / mib,
        "peak_reserved_mib":
            torch.cuda.max_memory_reserved(device) / mib,
    }
~~~

Để đo peak riêng cho inference:

1. Nạp model và input theo trạng thái bạn muốn tính vào baseline.
2. Chạy warmup.
3. Đồng bộ CUDA.
4. Gọi **torch.cuda.reset_peak_memory_stats(device)**.
5. Chạy workload đại diện (một batch hoặc nhiều request).
6. Đồng bộ và đọc peak allocated/reserved.

Ghi rõ peak được đo **sau khi đã nạp model** hay tính cả thời gian load. Khi gọi reset_peak_memory_stats, bộ đếm peak được đặt lại theo mức memory hiện tại; vì vậy nếu model đã ở GPU trước reset, peak sau reset vẫn bao gồm mức allocated baseline của model cộng với phần tăng thêm trong workload. Nếu muốn ước lượng phần tăng thêm, ghi current allocated ngay trước workload rồi tính peak sau workload trừ baseline; đồng thời báo peak tuyệt đối để người đọc biết tổng mức PyTorch allocator đã dùng theo protocol.

Các API trên không bao gồm toàn bộ GPU memory của process khác hoặc mọi allocation ngoài PyTorch allocator. Đối chiếu thêm với công cụ hệ thống/NVML nếu cần tổng VRAM tiến trình.

### 7.3. CPU RAM và process memory

Có thể dùng psutil để lấy RSS:

~~~python
import os
import psutil


def process_memory_mib():
    process = psutil.Process(os.getpid())
    info = process.memory_info()
    mib = 1024 ** 2
    return {
        "rss_mib": info.rss / mib,
        "vms_mib": info.vms / mib,
    }
~~~

- **RSS (Resident Set Size):** lượng trang bộ nhớ tiến trình hiện đang cư trú trong RAM.
- **VMS (Virtual Memory Size):** không gian địa chỉ ảo tiến trình; không đồng nghĩa RAM thực đang dùng.

RSS có thể bao gồm runtime, thư viện và các vùng chia sẻ; cách tính shared pages tùy hệ điều hành. Nếu cần memory của container hoặc host, đo thêm cgroup/OS metrics; đừng gọi RSS là “memory model” thuần túy.

### 7.4. Đo chênh lệch memory do batch

Để so batch size, nạp model một lần, warmup từng shape, reset peak trước workload, rồi đo peak. Cần tách:

- **Model baseline memory:** model và runtime đã nạp.
- **Incremental peak:** mức tăng khi chạy batch.
- **Total process/device footprint:** lượng memory tổng thể tại thời điểm đo.

Batch lớn thường tăng activation/buffer; tuy nhiên dynamic shape, caching và kernel workspace khiến mức tăng không nhất thiết tuyến tính với batch size.

## 8. Kích thước mô hình và artifact

### 8.1. Đếm số tham số

Với tensor tham số \(W\) có \(n\) phần tử, tổng số tham số:

\[
P=\sum_{k} \operatorname{numel}(\theta_k).
\]

Trong PyTorch:

~~~python
def parameter_counts(model):
    total = sum(p.numel() for p in model.parameters())
    trainable = sum(
        p.numel() for p in model.parameters()
        if p.requires_grad
    )
    non_trainable = total - trainable

    return {
        "total_parameters": total,
        "trainable_parameters": trainable,
        "non_trainable_parameters": non_trainable,
    }
~~~

numel() đếm phần tử tham số, không phải số byte. Buffer như running mean/variance của BatchNorm có thể không xuất hiện trong model.parameters() nhưng vẫn được lưu trong state_dict() và chiếm artifact/memory. Embedding/tied weights cũng cần tránh đếm trùng khi báo cáo theo tensor so với storage dùng chung; tổng numel() theo tham số có thể đếm một tham số dùng chung nhiều lần tùy cấu trúc đăng ký.

### 8.2. Ước lượng raw weight size

Nếu có \(P\) tham số và mỗi tham số chiếm \(b\) byte:

\[
S_{\mathrm{weights}}\approx P\cdot b.
\]

Một số dtype thường gặp:

| Dtype | Kích thước danh nghĩa mỗi phần tử |
| --- | ---: |
| float32 / FP32 | 4 bytes |
| float16 / FP16 | 2 bytes |
| bfloat16 / BF16 | 2 bytes |
| float64 / FP64 | 8 bytes |
| int8 | 1 byte |
| 4-bit packed | Trung bình lý thuyết 0,5 byte, chưa tính scale/zero-point/metadata |

Ví dụ 100 triệu tham số FP32:

\[
100\,000\,000\times4=400\,000\,000\ \text{bytes}
\approx400\ \text{MB}\approx381{,}5\ \text{MiB}.
\]

Nếu lưu FP16, raw weights xấp xỉ 200 MB (khoảng 190,7 MiB). File checkpoint thực tế có thể lớn hơn do metadata, buffers, serialization và các tensor khác; quantization còn cần scale/zero-point/group metadata.

### 8.3. Đo file artifact thật

~~~python
from pathlib import Path


def file_size_report(path):
    p = Path(path)
    size_bytes = p.stat().st_size
    return {
        "path": str(p),
        "bytes": size_bytes,
        "decimal_mb": size_bytes / 1_000_000,
        "binary_mib": size_bytes / (1024 ** 2),
    }
~~~

Đo đúng file sẽ triển khai: state dict, TorchScript, ONNX, TensorRT engine hoặc package khác. Một training checkpoint có optimizer state thường lớn hơn model-only artifact. Không so sánh file last checkpoint có optimizer với file export inference chỉ chứa weights mà không nêu khác biệt.

### 8.4. Parameter count không bằng model file size hoặc runtime memory

| Đại lượng | Bao gồm | Không bao gồm hoặc chưa chắc bao gồm |
| --- | --- | --- |
| Parameter count | Số phần tử tham số | Buffers, runtime, activation |
| Raw weight size | Số tham số × byte/dtype | Metadata, buffers, alignment |
| Checkpoint size | Các tensor và metadata được serialize | Bộ nhớ runtime khi load |
| Inference memory | Weights, activation, workspace, cache, runtime | Không nhất thiết bằng file size |
| Process RSS/VRAM | Footprint theo hệ thống/allocator | Không tách riêng model nếu không profiling |

Một model 100 MB trên đĩa có thể cần hơn 1 GB VRAM khi chạy batch lớn, hoặc có thể chạy trên CPU RAM với memory footprint khác. Một model quantized nhỏ hơn trên đĩa nhưng runtime có thể giải nén một phần hoặc dùng workspace riêng tùy engine.

## 9. KV cache và mô hình sinh tự hồi quy

Với Transformer decoder, ngoài weights còn có **key/value cache** để không tính lại attention keys/values của toàn bộ token trước ở mỗi bước sinh.

Với một decoder tiêu chuẩn, ước lượng KV cache theo batch:

\[
M_{\mathrm{KV}}\approx
2\cdot L\cdot B\cdot T\cdot H_{\mathrm{kv}}\cdot D_h\cdot b,
\]

trong đó:

- \(L\): số layer;
- \(B\): batch/concurrent sequences;
- \(T\): số token đã lưu;
- \(H_{\mathrm{kv}}\): số KV heads;
- \(D_h\): chiều mỗi head;
- \(b\): bytes mỗi phần tử cache;
- hệ số 2 biểu thị key và value.

Công thức giả định mỗi layer lưu K và V cho mọi token, không xét sliding window, cache compression, paged allocator, tensor parallel hoặc các biến thể kiến trúc. Với MQA/GQA, số KV heads có thể nhỏ hơn số query heads.

Ví dụ \(L=32\), \(B=1\), \(T=2048\), \(H_{\mathrm{kv}}=8\), \(D_h=128\), BF16 (2 bytes):

\[
M_{\mathrm{KV}}\approx
2\cdot32\cdot1\cdot2048\cdot8\cdot128\cdot2
=268{,}435{,}456\ \text{bytes}=256\ \text{MiB}.
\]

Nếu batch tăng gấp đôi hoặc context length tăng gấp đôi, cache theo công thức này cũng tăng gấp đôi. Vì vậy benchmark LLM phải báo context length, output length, batch/concurrency, KV dtype và chiến lược cache.

## 10. Benchmark một pipeline inference thực tế

### 10.1. Tách model-only và end-to-end

Một benchmark phục vụ quyết định triển khai nên có ít nhất hai tầng:

1. **Model-only:** input tensor đã sẵn trên device, đo forward. Hữu ích so kiến trúc, precision và batch.
2. **Pipeline/service:** gồm decode/tokenize/feature extraction, batching, transfer, forward, postprocess và response. Hữu ích đo trải nghiệm thật.

Nếu preprocessing chiếm 70% tổng latency, tăng tốc model forward gấp đôi chỉ giảm tổng latency theo tỷ lệ nhỏ. Theo định luật Amdahl, nếu phần được tăng tốc chiếm tỷ lệ \(p\) và được tăng tốc \(s\) lần, speedup tổng:

\[
S=\frac{1}{(1-p)+p/s}.
\]

Ví dụ model forward chiếm 60% tổng thời gian, tăng tốc 2 lần:

\[
S=\frac{1}{0{,}4+0{,}6/2}
=\frac1{0{,}7}\approx1{,}43.
\]

Tổng latency chỉ giảm khoảng 30%, không phải 50%, vì preprocessing/postprocessing vẫn giữ nguyên.

### 10.2. Benchmark với input đại diện

Không dùng duy nhất một tensor ngẫu nhiên shape nhỏ nếu production có nhiều loại request. Xác định phân phối:

- ảnh theo resolution/channels;
- audio theo duration/sample rate;
- văn bản theo prompt length/output length;
- chuỗi theo window length/horizon;
- graph theo nodes/edges/degree.

Có thể benchmark các phân vị input size (p50, p90, p99) hoặc các nhóm đại diện. Nếu dùng dynamic batching, cần mô phỏng arrival pattern và timeout batching tương tự production.

### 10.3. CPU và GPU không thể so bằng một cấu hình tùy tiện

Để so CPU/GPU, ghi rõ:

- model dtype và backend;
- số CPU threads, affinity, NUMA nếu có;
- GPU model, memory, driver, power mode;
- batch size, input shape, concurrency;
- warmup, synchronization và số lần đo;
- preprocessing có chạy trên CPU hay GPU.

GPU thường cần batch đủ lớn để khai thác song song; batch=1 latency có thể không nhanh hơn CPU với model nhỏ. Không suy rộng từ một shape hoặc một batch sang mọi tải.

## 11. Ví dụ benchmark đầy đủ với một MLP nhỏ

Ví dụ dưới đây minh họa cách đo batch=1 và batch lớn, số tham số, peak CUDA memory và file checkpoint. Dữ liệu đầu vào được tạo tổng hợp; không phải benchmark đại diện cho model production.

~~~python
import time
import numpy as np
from pathlib import Path
import torch
from torch import nn


class SmallMLP(nn.Module):
    def __init__(self, input_dim=256, hidden=512, classes=10):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden),
            nn.ReLU(),
            nn.Linear(hidden, hidden),
            nn.ReLU(),
            nn.Linear(hidden, classes),
        )

    def forward(self, x):
        return self.net(x)


def count_parameters(model):
    return sum(p.numel() for p in model.parameters())


def benchmark_forward(model, batch, device, warmup=30, repeats=200):
    model.eval()
    batch = batch.to(device)

    with torch.inference_mode():
        for _ in range(warmup):
            _ = model(batch)

        if device.type == "cuda":
            torch.cuda.synchronize(device)

        durations = []
        for _ in range(repeats):
            if device.type == "cuda":
                torch.cuda.synchronize(device)

            start = time.perf_counter()
            _ = model(batch)

            if device.type == "cuda":
                torch.cuda.synchronize(device)

            durations.append((time.perf_counter() - start) * 1000)

    values = np.asarray(durations)
    return {
        "batch_size": int(batch.shape[0]),
        "p50_ms": float(np.percentile(values, 50)),
        "p95_ms": float(np.percentile(values, 95)),
        "p99_ms": float(np.percentile(values, 99)),
        "mean_ms": float(values.mean()),
        "samples_per_second":
            int(batch.shape[0]) * 1000 / float(values.mean()),
    }


device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = SmallMLP().to(device).eval()

print("parameters:", count_parameters(model))
print("parameter_bytes_fp32_estimate:", count_parameters(model) * 4)

for batch_size in (1, 8, 32, 64):
    x = torch.randn(batch_size, 256)
    print(benchmark_forward(model, x, device))

if device.type == "cuda":
    torch.cuda.synchronize(device)
    torch.cuda.reset_peak_memory_stats(device)

    with torch.inference_mode():
        _ = model(torch.randn(64, 256, device=device))

    torch.cuda.synchronize(device)
    print("cuda_memory:", cuda_memory_report(device))

artifact_path = Path("small_mlp_state.pt")
torch.save(model.state_dict(), artifact_path)
print("artifact:", file_size_report(artifact_path))
~~~

Hàm benchmark đo latency của từng batch với synchronize trước/sau mỗi lần trên CUDA, do đó có overhead đồng bộ. samples_per_second trong hàm được suy ra từ **batch size chia mean batch latency**; đây là throughput quy đổi của vòng đo tuần tự, không phải throughput service khi concurrency/batching policy khác.

Memory report ở đây được gọi sau khi reset peak và chạy một batch 64; nó phản ánh peak tăng thêm theo protocol sau reset, còn model đã được nạp trước đó. Artifact lưu model weights ở định dạng state_dict, không bao gồm optimizer.

## 12. Đọc bảng benchmark và tránh kết luận sai

### 12.1. Bảng giả định để luyện phân tích

Các con số sau **hoàn toàn giả định**, không phải kết quả chạy code trên phần cứng cụ thể:

| Cấu hình | Batch | p50 batch latency | p95 batch latency | Throughput | Peak VRAM |
| --- | ---: | ---: | ---: | ---: | ---: |
| FP32 | 1 | 5 ms | 8 ms | 200 samples/s | 1,2 GiB |
| FP32 | 32 | 28 ms | 35 ms | 1.143 samples/s | 2,8 GiB |
| FP16 | 1 | 4 ms | 6 ms | 250 samples/s | 0,9 GiB |
| FP16 | 32 | 17 ms | 23 ms | 1.882 samples/s | 1,7 GiB |

Diễn giải:

- FP16 trong bảng có batch=32 throughput cao hơn FP32 khoảng \(1882/1143\approx1{,}65\) lần.
- Batch=32 tăng throughput nhưng batch latency cao hơn batch=1. Không được nói request đơn lẻ chỉ mất \(17/32\) ms trong service; đó chỉ là thời gian trung bình phân bổ.
- FP16 giảm peak VRAM trong ví dụ, nhưng phải kiểm tra **độ chính xác đầu ra** và các phép toán nhạy số học.
- Nếu SLA yêu cầu p95 dưới 10 ms cho request batch=1, bảng giả định cho thấy cả hai batch=1 đều dưới 10 ms; nhưng service latency thực tế còn queue, preprocessing và network.
- Không có thông tin concurrency hoặc arrival rate, nên không thể kết luận capacity tối đa của service từ bảng này.

### 12.2. Những câu hỏi trước khi chọn model

1. Metric task có đạt yêu cầu không? Tăng tốc nhưng giảm accuracy/F1/Dice có chấp nhận được không?
2. SLA áp dụng cho p50, p95 hay p99? Đo ở model hay end-to-end?
3. Tải thực tế là batch=1, dynamic batch hay offline batch lớn?
4. Bộ nhớ tính cả runtime, KV cache, preprocessing và các model cùng tiến trình chưa?
5. Model artifact có phù hợp giới hạn tải xuống, flash storage hoặc cold-start không?
6. Precision/quantization đã được đánh giá trên dữ liệu đại diện và nhóm khó chưa?
7. Kết quả có ổn định qua nhiều lần đo, process restart và tải hệ thống không?

## 13. Các lỗi benchmark thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Không warmup | Lần đo đầu làm latency trung bình cao giả | Warmup và báo cold-start riêng |
| Không synchronize CUDA | Đo thời gian enqueue CPU, đánh giá thấp device work | Synchronize ở ranh giới hoặc dùng CUDA events |
| Synchronize mỗi operator | Làm mất overlap, tạo workload không tự nhiên | Chỉ đồng bộ tại ranh giới đo |
| Đo với model.train() | Dropout/BatchNorm làm sai chế độ inference | model.eval() |
| Không dùng inference_mode/no_grad | Tốn memory/compute do autograd | Dùng inference_mode khi phù hợp |
| So batch size khác nhưng chỉ báo latency | Che mất tradeoff throughput | Báo latency và throughput cùng lúc |
| Báo mean mà không có p95/p99 | Che tail latency | Báo percentile và số quan sát |
| Đo tensor đã ở GPU nhưng gọi là end-to-end | Bỏ preprocessing/transfer/network | Đo thêm pipeline/service |
| Đo memory sau khi reset peak sai thời điểm | Không tính baseline model hoặc không bao gồm workload | Nêu rõ model/input được nạp trước reset |
| Nhầm reserved với allocated | Đọc sai footprint tensor | Báo cả hai và phân biệt |
| Nhân tham số × bytes rồi gọi là VRAM | Bỏ qua activation/workspace/cache | Đo peak workload thật |
| So file checkpoint training với inference export | Khác nội dung artifact | So cùng loại artifact |
| Không cố định shape/dtype/concurrency | Benchmark không tái lập | Ghi đầy đủ protocol |
| Chỉ đo request thành công | Bỏ timeout/drop, làm p99 đẹp giả | Báo lỗi, timeout và request rate |
| Chạy benchmark khi GPU có workload khác | Kết quả nhiễu | Kiểm soát thiết bị/tải nền, lặp lại |
| Không kiểm tra chất lượng sau quantization | Tăng tốc nhưng sai nhiệm vụ | Báo task metrics cùng latency/memory |

## 14. Thiết kế báo cáo benchmark cho ứng dụng thật

Một báo cáo nên có các trường sau:

| Nhóm | Thông tin bắt buộc hoặc nên có |
| --- | --- |
| Model | Tên/phiên bản, số tham số, artifact format, dtype/quantization |
| Task quality | Accuracy/F1/WER/MAE/Recall@K... và protocol |
| Hardware | CPU, GPU, RAM/VRAM, driver, power mode nếu biết |
| Software | OS, Python, PyTorch, CUDA/cuDNN, inference runtime |
| Input | Shape, resolution, sequence length, batch, dtype, phân phối kích thước |
| Runtime | model.eval, inference_mode, compile/engine, warmup |
| Latency | Ranh giới đo, N, mean, p50, p95, p99, cold-start |
| Throughput | Requests/s, samples/s, tokens/s... và concurrency/arrival rate |
| Memory | CPU RSS, GPU allocated/reserved/peak, thời điểm reset peak |
| Model size | Parameter count, raw weight estimate, file size thực |
| Service | Queueing, preprocessing, postprocessing, network, errors/timeouts |
| Reproducibility | Seed khi có ngẫu nhiên, script, commit/config, số lần lặp |

### 14.1. Mẫu bảng kết quả

| Model | Quality metric | p50/p95 (ms) | Throughput | Peak memory | Artifact |
| --- | --- | --- | --- | --- | --- |
| Model A FP32 | 0,91 macro-F1 | 5 / 9 | 180 req/s | 1,8 GiB | 420 MiB |
| Model A FP16 | 0,909 macro-F1 | 3,8 / 7 | 260 req/s | 1,2 GiB | 210 MiB |
| Model B INT8 | 0,895 macro-F1 | 3,2 / 6 | 300 req/s | 0,9 GiB | 115 MiB |

Đây là **bảng giả định để luyện cách báo cáo**, không phải kết quả đo thực. Nó nhấn mạnh phải đặt quality cạnh latency, throughput, memory và artifact size; model nhanh nhất không tự động là model phù hợp nếu metric nhiệm vụ giảm vượt mức chấp nhận.

## 15. Bài tập và tự đối chiếu

### 15.1. Đề bài

1. Một batch 16 mẫu hoàn tất trong 8 ms. Tính throughput samples/sec và thời gian trung bình quy đổi trên một mẫu. Giải thích vì sao không được gọi thời gian quy đổi này là request latency.
2. Một service nhận 100 requests/s. Trong 10 giây hoàn tất 920 request, 40 timeout và 40 còn trong queue. Nếu chỉ tính request thành công, throughput là bao nhiêu? Cần báo thêm gì để không gây hiểu nhầm?
3. Latency đo được có p50=12 ms, p95=30 ms, p99=180 ms. Trung bình 15 ms có đủ mô tả SLA không? Vì sao?
4. Một benchmark CUDA dùng perf_counter trước/sau forward nhưng không synchronize. Vì sao latency có thể thấp giả?
5. Model có 80 triệu tham số FP32. Tính raw weight bytes, MB và MiB xấp xỉ. Có thể kết luận VRAM peak bằng số đó không?
6. PyTorch báo allocated 2 GiB, reserved 3,5 GiB. Diễn giải khác biệt và nêu thêm một phép đo cần có.
7. Một Transformer có 24 layer, batch 2, context 1024, 8 KV heads, head dimension 64, BF16. Ước lượng KV cache theo công thức ở mục 9.
8. Batch=1 latency 4 ms, batch=32 latency 20 ms. Throughput quy đổi của batch=1 và batch=32 là bao nhiêu? Batch nào có throughput cao hơn?
9. Model-only latency 10 ms, end-to-end latency 45 ms. Nêu các thành phần có thể chiếm phần chênh 35 ms.
10. Một nhóm báo model file 200 MiB và tuyên bố inference chỉ cần 200 MiB RAM. Sai ở đâu? Liệt kê các thành phần chưa được tính.
11. Sau quantization INT8, throughput tăng 1,4 lần nhưng macro-F1 giảm 3 điểm phần trăm. Cần thông tin nào để quyết định có chấp nhận?
12. Vì sao cần đo cold-start và warm steady-state riêng cho ứng dụng serverless hoặc mobile app mở thường xuyên?

### 15.2. Tự đối chiếu

1. \(16/0,008=2000\) samples/s. Thời gian quy đổi \(8/16=0,5\) ms/sample. Đây là phân bổ thời gian batch, không phải latency của một request riêng vì các mẫu được xử lý song song trong cùng batch.
2. Throughput hoàn tất thành công \(920/10=92\) requests/s. Cần báo 40 timeout, 40 pending, arrival rate 100 requests/s, latency percentile và error rate; chỉ báo success throughput sẽ che tải không được phục vụ.
3. Không. p99=180 ms cho thấy đuôi rất chậm; nếu SLA liên quan p95/p99 thì mean 15 ms không phản ánh vi phạm. Cần số request, thời lượng, tải và định nghĩa latency.
4. CUDA bất đồng bộ; Python có thể dừng đồng hồ sau khi enqueue kernel, trước khi GPU thực thi xong. Đồng bộ trước/sau vùng đo hoặc dùng CUDA events.
5. \(80.000.000\times4=320.000.000\) bytes = 320 MB = khoảng 305,2 MiB. Không; còn activation, input/output, workspace, runtime, allocator, cache và các buffer khác.
6. Allocated là bộ nhớ tensor đang giữ; reserved là vùng caching allocator đã lấy để tái sử dụng. Nên đo peak allocated/reserved trong workload đại diện và xem tổng VRAM qua hệ thống.
7. \(2\cdot24\cdot2\cdot1024\cdot8\cdot64\cdot2=100.663.296\) bytes = 96 MiB, theo giả định cache lưu K/V cho mọi token.
8. Batch 1: \(1/0,004=250\) samples/s. Batch 32: \(32/0,020=1600\) samples/s. Batch 32 có throughput quy đổi cao hơn nhưng latency batch lớn hơn; service cần tính queue/batching delay.
9. Queueing, decode/tokenize, preprocessing/feature extraction, host-to-device transfer, postprocessing, serialization, network và logging.
10. File size không bằng process memory. Cần tính runtime/framework, model load buffers, activations, workspace, input/output, CPU/GPU allocator, KV cache và các model/service khác.
11. Cần xem ngưỡng chất lượng tối thiểu, nhóm/lớp nào giảm, confidence interval/seed, latency p95/p99, throughput trong tải thực, memory, artifact size, thiết bị triển khai và tradeoff ứng dụng.
12. Cold-start bao gồm khởi tạo process/runtime, load weights, compile/cache; warm steady-state đo trạng thái đã sẵn sàng. Với ứng dụng mở thường xuyên, cold-start ảnh hưởng trực tiếp thời gian người dùng chờ và chi phí khởi động.

## 16. Checklist trước khi công bố kết quả inference

- [ ] Định nghĩa rõ latency là model, device, service hay end-to-end; xác định đơn vị request/batch.
- [ ] Ghi batch size, input shape/length, dtype, concurrency, arrival rate và batching policy.
- [ ] Tách cold-start và warm steady-state; warmup không lẫn vào vùng đo steady-state.
- [ ] Dùng model.eval() và inference_mode/no_grad đúng workload.
- [ ] Đồng bộ CUDA đúng ranh giới hoặc dùng CUDA events; không đo enqueue time như GPU completion time.
- [ ] Có đủ lần lặp; báo mean, p50, p95, p99 và số quan sát.
- [ ] Báo throughput theo đơn vị có ý nghĩa, cùng lỗi/timeouts và số request chưa hoàn tất.
- [ ] Đo CPU RSS, GPU allocated/reserved/peak và nêu thời điểm reset/baseline.
- [ ] Đếm parameter, ước lượng raw weights và đo file artifact thật; không đồng nhất với runtime memory.
- [ ] Với LLM, ghi prompt/output tokens, context length, concurrency, KV cache và token throughput.
- [ ] Đặt task quality cạnh latency/throughput/memory/model size, nhất là sau quantization hoặc compile.
- [ ] Ghi phần cứng, phần mềm, version, script, input distribution và protocol để tái lập.
- [ ] Benchmark model-only và end-to-end riêng nếu quyết định triển khai phụ thuộc trải nghiệm người dùng.

**Kết luận:** Latency, throughput, memory và model size mô tả bốn khía cạnh khác nhau của inference. Một benchmark đáng tin phải nêu **ranh giới đo, workload, warmup, synchronization, batch/concurrency, percentile và cách tính memory**. Khi đặt các số đo đó cạnh chất lượng nhiệm vụ và điều kiện phần cứng, ta mới có thể chọn mô hình phù hợp với giới hạn thực tế của sản phẩm thay vì chỉ chọn con số nhanh nhất trong một phép thử nhỏ.
