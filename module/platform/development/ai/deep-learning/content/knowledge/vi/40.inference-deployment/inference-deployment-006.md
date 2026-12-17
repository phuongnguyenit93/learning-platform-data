# Triển khai trên CPU, GPU hoặc thiết bị biên theo yêu cầu

Trong module **AI_DEEP_LEARNING**, một mô hình chỉ có giá trị trong sản phẩm khi có thể chạy ổn định trên hạ tầng thực tế và đáp ứng yêu cầu về độ trễ, thông lượng, bộ nhớ, năng lượng, chi phí và chất lượng dự đoán. Mô hình có accuracy cao trên GPU workstation chưa chắc phù hợp với một dịch vụ CPU nhiều request nhỏ; mô hình chạy nhanh trên server GPU cũng chưa chắc có thể triển khai trên camera hoặc thiết bị biên có RAM và công suất hạn chế.

**Triển khai suy luận (inference deployment)** là quá trình đưa model đã huấn luyện vào môi trường thực thi để nhận input, tiền xử lý, chạy forward pass, hậu xử lý và trả kết quả. CPU, GPU và thiết bị biên có đặc tính khác nhau về compute, memory hierarchy, parallelism, power, connectivity và runtime support. Lựa chọn đúng phải bắt đầu từ workload và service-level objectives (SLOs), sau đó mới chọn phần cứng, định dạng model và kỹ thuật tối ưu.

Bài học thuộc chương **Triển khai suy luận** trình bày cách xác định yêu cầu triển khai; so sánh CPU, GPU và edge devices; chọn runtime và định dạng model; chuẩn bị preprocessing/postprocessing; tối ưu batch, concurrency, precision và quantization; quản lý memory, latency và throughput; đóng gói ứng dụng, theo dõi vận hành và cập nhật model an toàn. Các ví dụ PyTorch minh họa inference trên CPU/GPU, warmup và benchmark latency, dynamic batching, export ONNX, quantization và kiểm tra output. Bài cũng nhấn mạnh phải benchmark trên phần cứng đích và giữ preprocessing, labels, threshold cùng model version nhất quán.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt training và inference deployment.
2. Chuyển yêu cầu sản phẩm thành SLO có thể đo.
3. So sánh CPU, GPU và edge devices theo workload.
4. Chọn batch size, concurrency và serving topology.
5. Phân biệt latency, throughput, tail latency và time-to-first-result.
6. Ước lượng model memory, activation memory và runtime overhead.
7. Chọn precision FP32, FP16, BF16, INT8 hoặc quantization phù hợp.
8. Phân biệt dynamic, static và quantization-aware approaches.
9. Chọn PyTorch runtime hoặc runtime đã tối ưu theo phần cứng.
10. Chuẩn bị model export và kiểm tra operator compatibility.
11. Giữ preprocessing/postprocessing nhất quán giữa train và deployment.
12. Tối ưu CPU threads, GPU utilization và data pipeline.
13. Thiết kế dynamic batching và request concurrency.
14. Đánh giá power, thermal throttling và energy per inference.
15. Triển khai trên thiết bị biên có giới hạn RAM/storage/connectivity.
16. Đóng gói model, config và dependencies có thể tái lập.
17. Thiết lập health checks, logging, monitoring và model versioning.
18. Xây dựng rollback, canary và update strategy.
19. Đo accuracy/quality sau optimization và export.
20. Thiết kế benchmark trên hardware đích với latency percentiles và resource metrics.

## 2. Training và inference có mục tiêu khác nhau

Training thường thực hiện forward, backward, optimizer updates và lưu checkpoints. Inference chỉ cần tính output từ model đã cố định, thường không cần gradients hay optimizer states.

Vì vậy, inference có thể:
- Dùng inference mode để giảm autograd overhead.
- Chọn batch size theo latency/throughput.
- Tối ưu memory footprint và model loading.
- Dùng precision/quantization phù hợp hardware.
- Gộp request hoặc chạy concurrent workers.
- Chọn runtime được tối ưu cho CPU, GPU hoặc accelerator.

### 2.1. Inference pipeline đầy đủ

Một request thường đi qua:

```mermaid
flowchart LR
    A["Input / Request"] --> B["Decode and validate"]
    B --> C["Preprocessing"]
    C --> D["Model runtime"]
    D --> E["Postprocessing"]
    E --> F["Response / Action"]
    D --> G["Metrics and traces"]
    B --> G
    E --> G
```

Model forward chỉ là một phần của end-to-end latency. Decode ảnh, tokenize văn bản, resample audio, queueing và postprocessing có thể chiếm phần lớn thời gian.

### 2.2. Training/inference parity

Preprocessing, normalization, vocabulary/tokenizer, feature extraction, label mapping và output threshold phải nhất quán với pipeline đã dùng khi đánh giá model. Một model tốt có thể suy giảm mạnh nếu inference pipeline đổi resize interpolation hoặc sample rate.

## 3. Xác định yêu cầu triển khai và SLO

Service-level objective (SLO) là mục tiêu đo được mà dịch vụ cần đáp ứng. Trước khi chọn thiết bị, xác định:

| Yêu cầu | Câu hỏi |
|---|---|
| Latency | Request phải trả kết quả trong bao lâu? |
| Throughput | Hệ thống cần xử lý bao nhiêu requests/s? |
| Tail latency | p95/p99 tối đa là bao nhiêu? |
| Quality | Accuracy, recall, WER, mAP hoặc metric nào phải giữ? |
| Memory | RAM/VRAM tối đa? |
| Power | Công suất hoặc energy budget? |
| Connectivity | Có cần hoạt động offline? |
| Privacy | Dữ liệu có được rời khỏi thiết bị? |
| Availability | Mất một node có ảnh hưởng dịch vụ không? |
| Cost | Chi phí mỗi request hoặc mỗi thiết bị? |

### 3.1. Latency target

Một SLO có thể quy định p95 latency dưới 100 ms cho request đã được decode, hoặc end-to-end p99 dưới 500 ms tính cả network và preprocessing. Phải ghi rõ điểm bắt đầu/kết thúc đo.

### 3.2. Throughput target

Một hệ thống batch inference có thể ưu tiên images/s hoặc tokens/s hơn latency của từng request. Một API tương tác thường quan tâm latency và tail latency nhiều hơn throughput cực đại.

### 3.3. Quality constraints

Không tối ưu latency bằng cách thay đổi precision hoặc resolution nếu chưa đánh giá ảnh hưởng tới model quality. Xác định tolerance cho output differences và metric validation trước khi tối ưu.

### 3.4. Workload profile

Ghi modality, input shapes, sequence lengths, request size distribution, burstiness, batchability và tần suất model update. Workload thực tế quyết định lựa chọn phần cứng.

## 4. Chọn CPU, GPU hay edge device

| Tiêu chí | CPU | GPU | Thiết bị biên |
|---|---|---|---|
| Workload phù hợp | Batch nhỏ, logic đa dạng, preprocessing | Tensor parallelism, batch lớn, model nặng | Inference gần nguồn dữ liệu, model gọn |
| Latency | Tốt với model nhỏ và request ít | Tốt khi compute đủ lớn, có overhead transfer | Thấp end-to-end nếu tránh gửi dữ liệu lên cloud |
| Throughput | Phụ thuộc core/vectorization | Cao với parallel workloads | Giới hạn bởi accelerator và power |
| Memory | RAM hệ thống | VRAM riêng hoặc unified theo nền tảng | RAM/flash hạn chế |
| Power | Từ thấp tới cao tùy CPU | Thường cao hơn accelerator nhỏ | Có budget nhiệt/năng lượng chặt |
| Connectivity | Thường server/network | Thường server/network | Có thể offline hoặc mạng không ổn định |
| Vận hành | Dễ triển khai phổ biến | Cần driver/runtime phù hợp | Cần quản lý nhiều hardware variants |

Không có lựa chọn tốt nhất cho mọi model. Hãy benchmark workload và runtime cụ thể trên target hardware.

## 5. Khi nào chọn CPU inference?

CPU inference phù hợp khi:
- Model nhỏ hoặc có ít phép toán song song.
- Batch size thấp và latency cần ổn định.
- Server không có GPU hoặc GPU utilization thấp.
- Model chủ yếu xử lý logic/feature operations.
- Chi phí và độ đơn giản vận hành quan trọng.

### 5.1. Tối ưu CPU

- Chọn số intra-op/inter-op threads phù hợp.
- Dùng vectorized kernels và optimized BLAS/oneDNN khi runtime hỗ trợ.
- Giữ tensor layout phù hợp.
- Tránh oversubscription giữa serving workers và library threads.
- Dùng quantized kernels nếu hardware/runtime hỗ trợ.
- Pin CPU affinity/NUMA nếu cần và có thể đo lợi ích.

### 5.2. Thread oversubscription

Nếu mỗi process tạo nhiều serving threads và mỗi inference operator lại tạo nhiều intra-op threads, tổng runnable threads có thể vượt số cores. Điều này làm context switching và tail latency tăng. Benchmark số threads thay vì đặt tối đa theo số core.

### 5.3. CPU batch size

Batching có thể tăng throughput nhờ vectorization nhưng cũng tăng queueing delay và memory use. Với request latency-sensitive, batch nhỏ hoặc batch timeout ngắn có thể phù hợp hơn.

## 6. Khi nào chọn GPU inference?

GPU phù hợp khi:
- Model có nhiều matrix multiplications/convolutions.
- Batch hoặc concurrency đủ để khai thác parallelism.
- Model cần VRAM lớn.
- Runtime/hardware hỗ trợ optimized kernels.
- Throughput hoặc latency ở workload lớn quan trọng.

### 6.1. GPU overhead

GPU inference có thể tốn:
- Model loading và context initialization.
- CPU-to-GPU transfer.
- Kernel launch overhead.
- Synchronization.
- Queueing và batching.
- D2H output transfer.

Với model nhỏ và batch 1, overhead có thể lớn hơn compute. CPU có thể nhanh hơn trong trường hợp đó.

### 6.2. Giữ dữ liệu trên GPU

Nếu preprocessing, model và postprocessing đều chạy trên GPU, có thể tránh các lần transfer trung gian. Chỉ chuyển dữ liệu cần thiết về host.

### 6.3. GPU concurrency

Nhiều requests có thể được xử lý qua streams hoặc batching. Tuy nhiên, concurrent execution không bảo đảm latency thấp hơn nếu requests tranh chấp compute, memory bandwidth hoặc VRAM.

## 7. Khi nào chọn thiết bị biên?

Edge deployment chạy inference trên thiết bị gần nơi dữ liệu được tạo: camera, gateway, robot, điện thoại, thiết bị công nghiệp hoặc board nhúng.

Ưu điểm:
- Giảm network round-trip.
- Có thể hoạt động offline.
- Giảm việc gửi dữ liệu nhạy cảm lên cloud.
- Phản hồi gần thời gian thực.
- Giảm băng thông uplink.

Thách thức:
- RAM, storage và power hạn chế.
- Thermal throttling.
- Hardware heterogeneity.
- Runtime/operator support không đồng đều.
- Update và monitoring phân tán.
- Debugging khó khi thiết bị offline.

### 7.1. Edge không đồng nghĩa luôn nhanh hơn

Edge giảm network latency nhưng compute có thể chậm hơn server. Hãy so end-to-end latency: local preprocessing + local inference + response so với capture + upload + cloud queue + inference + download.

### 7.2. Edge-cloud split

Một hệ thống có thể chạy model nhẹ trên edge để lọc/triage và gửi các trường hợp khó lên cloud. Cần định nghĩa rõ điều kiện escalation, privacy policy và behavior khi mất kết nối.

## 8. Chọn runtime và execution backend

Một model có thể chạy qua nhiều execution paths:
- PyTorch eager mode.
- PyTorch inference/compiled execution.
- ONNX Runtime.
- TensorRT trên GPU NVIDIA phù hợp.
- OpenVINO trên nền tảng CPU/accelerator được hỗ trợ.
- Core ML trên thiết bị Apple.
- LiteRT/TFLite hoặc runtime nhúng tùy target.
- Vendor SDK cho NPU/DSP/edge accelerator.

### 8.1. Runtime compatibility

Kiểm tra:
- Operator coverage.
- Dynamic shapes.
- Precision support.
- Quantization format.
- Custom operators.
- Device memory behavior.
- Batch/concurrency support.
- Version compatibility.

### 8.2. Không chỉ so model file size

Hai runtime dùng cùng model weights có thể khác latency, memory, accuracy do graph optimization, kernel selection, precision và operator implementation.

### 8.3. Runtime selection matrix

| Câu hỏi | Hướng kiểm tra |
|---|---|
| CPU target? | oneDNN/OpenVINO/ONNX Runtime CPU execution |
| NVIDIA GPU? | CUDA execution, TensorRT hoặc ONNX Runtime GPU |
| Apple device? | Core ML support và conversion coverage |
| Embedded NPU? | Vendor compiler/runtime, supported ops và quantization |
| Cross-platform? | ONNX export/operator compatibility và runtime availability |

Các lựa chọn phụ thuộc phiên bản software và hardware; cần kiểm tra support matrix của target trước khi khóa deployment.

## 9. Export model và kiểm tra graph

Export chuyển model từ training framework sang một representation/runtime khác. Quá trình này có thể gặp:
- Unsupported operators.
- Dynamic control flow.
- Dynamic shapes.
- Custom layers.
- Different padding/interpolation semantics.
- Dtype conversions.
- Different numerical behavior.

### 9.1. Export contract

Ghi:
- Input names, shapes, dtypes và layout.
- Output names/shapes và semantics.
- Dynamic dimensions.
- Opset/runtime version.
- Preprocessing/postprocessing.
- Model weights hash/version.
- Precision và quantization metadata.

### 9.2. Numerical parity

Chạy cùng inputs qua source model và exported model. So:
- Maximum absolute error.
- Relative error khi phù hợp.
- Top-k agreement hoặc task metric.
- Edge cases và dynamic shapes.
- End-to-end output sau postprocessing.

### 9.3. Export không phải validation cuối

Một file export hợp lệ về cú pháp vẫn có thể chạy sai output hoặc chậm trên runtime đích. Cần test runtime thực tế.

## 10. PyTorch: inference trên CPU và GPU

Ví dụ dùng cùng model và input, chọn device rõ ràng. Inference mode tắt autograd tracking và giảm overhead.

```python
import torch

def run_inference(model, inputs, device):
    device = torch.device(device)
    inputs = inputs.to(device)

    with torch.inference_mode():
        outputs = model(inputs)

    return outputs

# Move/load the model once during service startup:
# model = model.to(torch.device("cuda")).eval()
# CPU
# cpu_outputs = run_inference(model, cpu_inputs, "cpu")

# GPU
# gpu_outputs = run_inference(model, gpu_inputs, "cuda")
```

### 10.1. Device placement

Đảm bảo parameters, buffers và inputs ở device phù hợp. Một tensor CPU trong phép toán với tensor CUDA có thể gây device mismatch hoặc buộc copy không mong muốn.

### 10.2. Không chuyển model mỗi request

Model nên được load/move tới device một lần khi service khởi động. Chuyển model liên tục trong request path tạo latency và memory churn.

### 10.3. Model.eval và inference_mode

eval thay đổi behavior của modules như Dropout/BatchNorm. inference_mode tắt autograd bookkeeping cho inference. Chúng giải quyết hai vấn đề khác nhau và thường dùng cùng nhau.

## 11. Benchmark latency đúng cách

Latency cần được đo sau warmup, với đồng bộ phù hợp cho device asynchronous. Báo median, p90, p95 và p99 thay vì chỉ mean.

### 11.1. Warmup

Warmup giúp loại bỏ ảnh hưởng ban đầu của allocator, kernel initialization, runtime compilation và cache cold start. Nếu startup latency quan trọng, đo riêng cold-start.

### 11.2. CUDA synchronization

CUDA calls thường asynchronous với CPU. Nếu đo bằng wall clock quanh forward pass mà không synchronize, số đo có thể chỉ phản ánh thời gian enqueue. Đồng bộ trước và sau vùng đo hoặc dùng CUDA events đúng stream.

### 11.3. Batch size và input shape

Báo batch size, input shape, sequence length, precision và concurrency. Latency batch 32 không thể so trực tiếp với batch 1 mà không nêu mục tiêu.

### 11.4. PyTorch benchmark

```python
import time
import torch

def benchmark_latency(model, inputs, device="cpu", warmup=20, repeats=100):
    device = torch.device(device)
    model = model.to(device).eval()
    inputs = inputs.to(device)

    with torch.inference_mode():
        for _ in range(warmup):
            _ = model(inputs)

        if device.type == "cuda":
            torch.cuda.synchronize(device)

        samples_ms = []
        for _ in range(repeats):
            if device.type == "cuda":
                torch.cuda.synchronize(device)

            start = time.perf_counter()
            _ = model(inputs)

            if device.type == "cuda":
                torch.cuda.synchronize(device)

            samples_ms.append((time.perf_counter() - start) * 1000)

    values = torch.tensor(samples_ms)
    return {
        "median_ms": values.median().item(),
        "p90_ms": torch.quantile(values, 0.90).item(),
        "p95_ms": torch.quantile(values, 0.95).item(),
        "p99_ms": torch.quantile(values, 0.99).item(),
    }
```

Đây là single-process microbenchmark cho một input shape cố định. Synchronize mỗi iteration đo latency request riêng nhưng ngăn overlap; để đo throughput/concurrency, cần benchmark riêng theo serving workload.

## 12. Throughput và concurrency

Throughput là số requests/s hoặc samples/s xử lý trong một khoảng thời gian. Nó phụ thuộc:
- Batch size.
- Số concurrent requests.
- Model compute.
- CPU preprocessing.
- Memory bandwidth.
- Runtime scheduling.
- Queueing và batching policy.

### 12.1. Latency-throughput trade-off

Batch lớn thường tăng throughput nhờ amortize overhead, nhưng request phải chờ batch đầy hoặc timeout. Concurrency cao có thể tăng utilization nhưng làm p99 latency xấu đi.

### 12.2. Dynamic batching

Serving layer gom requests đến trong một cửa sổ thời gian ngắn rồi chạy chung batch. Cần giới hạn:
- Max batch size.
- Max queue delay.
- Max queue length.
- Per-model/device concurrency.
- Fairness giữa tenants.

### 12.3. Batch compatibility

Requests chỉ có thể batch nếu input shapes, model version, preprocessing và execution path tương thích. Với variable-length sequences, dùng padding/bucketing hoặc batching theo length.

### 12.4. Đo queueing delay

End-to-end latency cần tách queue time, preprocessing, model execution và postprocessing. Nếu queue time lớn, tăng GPU compute có thể không giải quyết được vấn đề.

## 13. PyTorch: minh họa batch inference

Một service có thể gom requests thành batch trước khi gọi model:

```python
import torch

def infer_batch(model, request_tensors, device="cuda"):
    device = torch.device(device)
    model.eval()

    batch = torch.stack(request_tensors).to(
        device,
        non_blocking=(device.type == "cuda"),
    )

    with torch.inference_mode():
        outputs = model(batch)

    return outputs

# request_tensors must have compatible shapes and dtypes.
```

Đoạn code giả định các inputs có cùng shape và dtype. Production batching cần timeout, cancellation, backpressure và xử lý request lỗi; không để một request chậm giữ cả batch vô thời hạn.
Hàm này minh họa batch assembly. Nếu cần asynchronous H2D và overlap, batch host phải được chuẩn bị trong pinned memory và được quản lý lifetime theo stream/event; chỉ truyền non_blocking với pageable tensor không bảo đảm overlap.

## 14. CPU inference optimization

### 14.1. Thread configuration

PyTorch có intra-op và inter-op thread pools. Cấu hình phụ thuộc CPU cores, model operators, process count và serving concurrency. Đặt số threads quá cao có thể gây oversubscription.

### 14.2. Quantized CPU kernels

INT8 hoặc quantized operators có thể tăng throughput và giảm memory footprint trên CPU hỗ trợ instructions phù hợp. Cần kiểm tra backend có kernel cho operator/shape đang dùng.

### 14.3. Memory layout

Channels-last hoặc layout tối ưu cho backend có thể cải thiện convolution workloads. Tránh convert layout mỗi request; chuẩn hóa layout ở boundary của pipeline.

### 14.4. NUMA và affinity

Server nhiều sockets có thể cần process/thread affinity và memory locality. Benchmark với deployment placement thực tế.

### 14.5. CPU serving workers

Nhiều worker processes tăng concurrency nhưng mỗi process có thể giữ model copy riêng, làm tăng RAM. Cân bằng process count, thread count và model sharing.

## 15. GPU inference optimization

### 15.1. Mixed precision

FP16/BF16 có thể tận dụng Tensor Cores và giảm memory bandwidth/footprint trên GPU hỗ trợ. Kiểm tra operator coverage, numerical stability và output quality.

### 15.2. Kernel fusion và graph optimization

Runtime có thể fuse operations hoặc chọn kernels tối ưu. Giảm kernel launches hữu ích với model nhỏ; fusion cần giữ numerical semantics trong tolerance.

### 15.3. CUDA Graphs

CUDA Graphs có thể giảm CPU launch overhead trong workloads có execution pattern và shapes tương đối ổn định. Dynamic allocations/shapes và request variability có thể làm capture khó hơn.

### 15.4. Keep data resident

Tránh H2D/D2H copies không cần thiết. Với video/audio streams, giữ buffers trên GPU khi các stage tiếp theo cũng chạy GPU.

### 15.5. VRAM planning

Tính model weights, activations, workspace, batch buffers, KV cache (nếu autoregressive) và runtime overhead. Cần headroom cho peak requests và fragmentation.

## 16. Quantization và precision selection

Quantization ánh xạ weights/activations sang representation có ít bits hơn để giảm memory, bandwidth và có thể tăng tốc.

Các dạng phổ biến:
- FP32: baseline phổ biến, tương thích rộng.
- FP16/BF16: floating point 16-bit, thường dùng trên GPU/accelerator.
- INT8: integer quantization được nhiều CPU/GPU/edge runtimes hỗ trợ.
- INT4 hoặc thấp hơn: tiết kiệm memory cho một số model/runtime, nhưng support và quality trade-off phức tạp hơn.

### 16.1. Dynamic quantization

Weights được quantize trước; activation quantization/range handling diễn ra khi inference theo backend. Thường áp dụng cho một số layer như Linear/RNN trên CPU, nhưng operator support phụ thuộc runtime.

### 16.2. Static post-training quantization

Calibration data được dùng để ước lượng activation ranges; model được convert sang quantized graph. Calibration data phải đại diện deployment inputs.

### 16.3. Quantization-aware training (QAT)

Training mô phỏng quantization effects để model thích nghi trước khi convert. QAT tốn thêm quy trình training nhưng có thể giữ quality tốt hơn trong một số bài toán.

### 16.4. Kiểm tra quality

So sánh task metric trên validation/test đã cố định, phân tích subgroup và edge cases. Không chỉ so mean accuracy; detection/segmentation có thể cần mAP, IoU, recall theo threshold, calibration hoặc task-specific metrics.

## 17. PyTorch: dynamic quantization minh họa

Ví dụ áp dụng dynamic quantization cho các Linear modules trên CPU. Backend và PyTorch version cần hỗ trợ các quantized operators tương ứng.

```python
import torch
import torch.nn as nn

model_cpu = model.cpu().eval()

quantized_model = torch.ao.quantization.quantize_dynamic(
    model_cpu,
    {nn.Linear},
    dtype=torch.qint8,
)

with torch.inference_mode():
    outputs = quantized_model(cpu_inputs)
```

Dynamic quantization không áp dụng tự động hiệu quả cho mọi CNN/Transformer/operator. Đo latency, model size và task quality trên CPU đích trước khi chọn.

## 18. PyTorch: export ONNX và kiểm tra parity

ONNX là một định dạng graph interchange thường dùng để chạy model trên nhiều runtimes. Export thành công không bảo đảm mọi runtime hỗ trợ đầy đủ graph.

```python
import torch

model = model.eval()
example_inputs = torch.randn(1, 3, 224, 224)

torch.onnx.export(
    model,
    (example_inputs,),
    "model.onnx",
    input_names=["images"],
    output_names=["logits"],
    dynamic_axes={
        "images": {0: "batch"},
        "logits": {0: "batch"},
    },
    opset_version=17,
)
```

Đây là ví dụ export cơ bản; API/exporter options có thể khác theo PyTorch version. Ghi rõ opset, exporter version và dynamic shape policy.

### 18.1. Parity test

```python
import numpy as np
import onnxruntime as ort
import torch

session = ort.InferenceSession(
    "model.onnx",
    providers=["CPUExecutionProvider"],
)

with torch.inference_mode():
    torch_output = model(example_inputs).cpu().numpy()

onnx_output = session.run(
    ["logits"],
    {"images": example_inputs.cpu().numpy()},
)[0]

max_abs_error = np.max(np.abs(torch_output - onnx_output))
print("max_abs_error:", float(max_abs_error))
```

Sau numerical parity, cần chạy task-level evaluation và benchmark trên runtime/device đích. Một sai khác nhỏ về logits có thể làm thay đổi class/threshold trong một số samples sát decision boundary.

## 19. Edge deployment và model footprint

Thiết bị biên có giới hạn RAM, flash, CPU/GPU/NPU, nhiệt và nguồn điện.

### 19.1. Model size

Model file size chỉ là một phần footprint. Runtime còn cần:
- Weights.
- Activations/workspaces.
- Input/output buffers.
- Runtime libraries.
- Preprocessing assets.
- Temporary memory.
- Logs/cache.

### 19.2. Power và thermal throttling

Thiết bị có thể đạt tốc độ cao trong vài giây rồi giảm clock khi nhiệt tăng. Benchmark phải chạy đủ lâu để đo steady-state thermal behavior.

### 19.3. Offline behavior

Nếu thiết bị mất mạng, cần xác định inference có tiếp tục không, logs được lưu ở đâu, model update chờ thế nào và request nào phải defer.

### 19.4. Heterogeneous fleet

Nhiều device revisions có thể khác CPU ISA, accelerator, RAM và runtime. Cần hardware capability detection và build artifacts tương thích.

## 20. Edge optimization strategy

### 20.1. Chọn model phù hợp

Có thể dùng kiến trúc nhỏ hơn, pruning, distillation hoặc resolution/sequence length hợp lý. Kiểm tra quality sau từng thay đổi.

### 20.2. Quantized runtime

INT8 hoặc low-precision execution có thể giảm memory/power nếu accelerator có optimized kernels. Nếu runtime fallback về CPU hoặc dequantize nhiều lần, hiệu năng có thể kém hơn.

### 20.3. Operator coverage

Một operator không được hỗ trợ có thể khiến một phần graph chạy trên CPU, tạo device transfers hoặc synchronization. Kiểm tra execution provider assignment và fallback logs.

### 20.4. Batch size

Edge interactive inference thường dùng batch 1 để giảm latency. Sensor/video pipelines có thể batch frames nếu deadline cho phép.

### 20.5. Energy per inference

Đo power/energy ở workload đại diện. Giảm latency không nhất thiết giảm energy nếu thiết bị dùng công suất cao hơn hoặc giữ accelerator active lâu hơn.

## 21. Preprocessing và postprocessing trong production

Một model deployment cần đóng gói cả pipeline, không chỉ weights.

### 21.1. Input contract

Ghi:
- Shape/layout.
- Dtype/range.
- Color channel order.
- Resize/crop/interpolation.
- Normalization constants.
- Tokenizer/vocabulary version.
- Audio sample rate/channel count.
- Timezone/windowing cho time series.
- Graph schema và feature ordering.

### 21.2. Output contract

Ghi:
- Output tensor names/shapes.
- Label mapping.
- Activation/decoding.
- Thresholds.
- Non-maximum suppression hoặc postprocessing rules.
- Units và semantics.

### 21.3. Versioning

Preprocessing version và model version phải được deploy đồng bộ. Nếu model được cập nhật mà tokenizer/normalization không đổi tương ứng, output có thể sai dù model file load thành công.

### 21.4. Input validation

Reject hoặc xử lý rõ input rỗng, shape sai, sample rate không hợp lệ, sequence quá dài, NaN/Inf và unsupported modality. Không để lỗi input tạo crash hoặc output âm thầm sai.

## 22. Serving architecture

Các mô hình triển khai phổ biến:

- **In-process:** model chạy bên trong ứng dụng. Độ trễ thấp và ít network overhead, nhưng scale/restart gắn với app process.
- **Model server:** inference tách thành service riêng. Dễ quản lý batching, versioning và autoscaling.
- **Batch job:** xử lý dữ liệu offline theo queue hoặc file shards.
- **Edge agent:** process local trên thiết bị, có thể đồng bộ metadata/results lên server.

### 22.1. Request queue

Đặt giới hạn queue length và timeout. Queue vô hạn có thể biến overload thành tail latency cực lớn.

### 22.2. Backpressure

Khi quá tải, hệ thống cần reject, shed load, defer hoặc route sang fallback. Không để memory tăng không giới hạn.

### 22.3. Model replicas

Nhiều replicas có thể tăng concurrency nhưng mỗi replica tiêu thụ memory. Chọn replica count theo memory budget và throughput thực đo.

### 22.4. Health checks

Tách liveness (process còn hoạt động) và readiness (model đã load, runtime sẵn sàng, device usable). Một process sống nhưng model chưa warmup không nên nhận traffic production.

## 23. Memory management và model lifecycle

### 23.1. Load once

Load model, initialize runtime và allocate reusable buffers khi service start. Tránh reload model mỗi request.

### 23.2. Reuse buffers

Buffer reuse giảm allocation overhead nhưng phải quản lý concurrency và lifetime. Không chia sẻ mutable input/output buffers giữa requests đang chạy đồng thời nếu không có isolation.

### 23.3. Memory headroom

Theo dõi peak memory dưới tải đồng thời, không chỉ một request. Để headroom cho runtime workspace, fragmentation và burst traffic.

### 23.4. Cleanup

Kết thúc request cần giải phóng references và file handles. Không gọi global cache cleanup mỗi request nếu điều đó làm giảm hiệu năng; chỉ dùng khi lifecycle cần thiết và đã đo.

## 24. Observability và monitoring

Theo dõi:
- Request rate.
- Queue length và queue wait.
- End-to-end latency p50/p95/p99.
- Model execution latency.
- Error/timeout rate.
- Input shape/length distribution.
- CPU/GPU utilization.
- RAM/VRAM peak.
- Temperature, power và throttling.
- Quality proxy, drift và reject rate.
- Model/runtime version.

### 24.1. Structured logs

Ghi request ID, model version, preprocessing version, runtime/device và timing breakdown. Tránh log raw sensitive inputs hoặc outputs nếu không cần và không được phép.

### 24.2. Drift monitoring

Input distribution hoặc prediction distribution có thể thay đổi sau deploy. Theo dõi feature statistics, missingness, confidence/uncertainty và delayed ground-truth metrics khi có.

### 24.3. Alert thresholds

Alert phải dựa trên SLO và baseline thực tế. Ví dụ p99 vượt ngưỡng liên tục, error rate tăng, GPU memory sát giới hạn hoặc edge device thermal throttle kéo dài.

## 25. Reliability, fallback và rollout

### 25.1. Fallback

Nếu GPU runtime lỗi, có thể chuyển sang CPU nếu latency/cost phù hợp; nếu edge mất model hoặc gặp unsupported input, có thể defer hoặc yêu cầu human review. Fallback phải được kiểm thử, không chỉ tồn tại trên sơ đồ.

### 25.2. Canary deployment

Phát hành model mới cho một phần traffic/device trước. So latency, error, quality và resource metrics với version hiện tại.

### 25.3. Rollback

Giữ artifact/model config cũ và biết cách khôi phục nhanh. Rollback cần đồng bộ model weights, tokenizer/preprocessing, runtime engine và threshold.

### 25.4. Model update trên edge

Dùng signed artifacts, version compatibility, checksum và atomic update strategy. Nếu update bị gián đoạn, thiết bị phải có thể tiếp tục chạy version ổn định trước đó.

## 26. Security và privacy

- Xác thực model artifacts và packages.
- Giới hạn quyền truy cập model files và endpoints.
- Mã hóa dữ liệu khi truyền/lưu nếu phù hợp.
- Không log dữ liệu cá nhân không cần thiết.
- Validate inputs để giảm nguy cơ malformed payload.
- Quản lý secrets ngoài model package.
- Cập nhật runtime/OS dependencies.
- Kiểm soát quyền thực thi custom operators/plugins.

Edge deployment có thể giữ raw data local, nhưng logs và telemetry vẫn có thể chứa thông tin nhạy cảm. Privacy phải áp dụng cho toàn pipeline.

## 27. Benchmark protocol trên target hardware

Một benchmark đáng tin cần ghi:

1. Hardware model, CPU/GPU/NPU, RAM và power mode.
2. OS, driver, runtime và library versions.
3. Model artifact, precision và quantization.
4. Input shapes và representative workload distribution.
5. Batch size, concurrency và queue policy.
6. Warmup/cold-start protocol.
7. Latency percentiles và throughput.
8. Peak RAM/VRAM và model load time.
9. Power/temperature khi đo được.
10. Task quality và numerical parity.
11. Error/timeout behavior.
12. Repeated runs và measurement variability.

### 27.1. Microbenchmark và service benchmark

Microbenchmark đo model execution trên input đã sẵn sàng. Service benchmark gồm queue, preprocessing, transfer, model và postprocessing. Báo cả hai nếu cần chẩn đoán bottleneck.

### 27.2. Representative inputs

Dùng input shape/length distribution gần production. Chỉ dùng một shape cố định có thể bỏ qua dynamic padding, decode cost và memory peaks.

### 27.3. Repeated runs

Chạy nhiều lượt, báo median và tail percentiles. Với edge, chạy đủ lâu để nhiệt độ ổn định. Ghi power mode và background load.

## 28. PyTorch: CPU thread tuning

Ví dụ cấu hình số threads phải chạy trước khi workload bắt đầu. Số tối ưu phụ thuộc CPU, process count và serving concurrency.

```python
import torch

def configure_cpu_threads(intra_op=4, inter_op=1):
    torch.set_num_threads(intra_op)
    torch.set_num_interop_threads(inter_op)

# Call once during process startup, before parallel work begins.
```

Không đặt thread counts theo một công thức cố định cho mọi máy. Benchmark kết hợp số serving workers và intra-op threads để tránh oversubscription.

## 29. PyTorch: batch-1 và batch throughput benchmark

Một benchmark đơn giản có thể đo latency batch 1 và throughput batch lớn riêng:

```python
import time
import torch

def measure_model(model, inputs, device, warmup=20, repeats=100):
    device = torch.device(device)
    model = model.to(device).eval()
    inputs = inputs.to(device)

    with torch.inference_mode():
        for _ in range(warmup):
            model(inputs)

        if device.type == "cuda":
            torch.cuda.synchronize(device)

        start = time.perf_counter()
        for _ in range(repeats):
            model(inputs)

        if device.type == "cuda":
            torch.cuda.synchronize(device)

    elapsed = time.perf_counter() - start
    batch_size = inputs.shape[0]

    return {
        "batch_size": batch_size,
        "average_batch_latency_ms": elapsed * 1000 / repeats,
        "samples_per_second": batch_size * repeats / elapsed,
    }
```

Đây là throughput trong một process, không gồm request queue hoặc network. Với batch 1, average batch latency gần model execution latency trong protocol này; vẫn cần đo percentiles ở service level.

## 30. PyTorch: kiểm tra model output và numerical parity

Sau khi thay runtime hoặc precision, so sánh outputs trên cùng input:

```python
import torch

def compare_outputs(reference, candidate, atol=1e-4, rtol=1e-3):
    if reference.shape != candidate.shape:
        return {
            "shape_match": False,
            "allclose": False,
        }

    reference = reference.detach().float().cpu()
    candidate = candidate.detach().float().cpu()

    difference = (reference - candidate).abs()

    return {
        "shape_match": True,
        "allclose": torch.allclose(
            reference,
            candidate,
            atol=atol,
            rtol=rtol,
        ),
        "max_absolute_error": difference.max().item(),
        "mean_absolute_error": difference.mean().item(),
    }
```

Tolerance cần được chọn theo task và precision. Output allclose không thay thế evaluation trên full validation set, đặc biệt với decision thresholds và samples gần decision boundary.

## 31. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| GPU chậm hơn CPU với batch 1 | Kernel launch/transfer overhead lớn | Benchmark CPU, giữ data trên GPU hoặc batch phù hợp |
| p99 cao dù median tốt | Queueing, contention, cold starts | Đo queue time, concurrency và warmup |
| Exported model output khác | Operator/preprocessing mismatch | Parity test và task-level evaluation |
| INT8 giảm quality | Calibration data không đại diện hoặc quantization nhạy | Phân tích layer/subgroup, thử QAT |
| CPU throughput thấp | Thread oversubscription | Tuning intra/inter-op và worker counts |
| Edge chậm sau vài phút | Thermal throttling | Đo sustained load và power/thermal state |
| Model load lâu | Artifact lớn hoặc initialization | Preload, cache và đo cold-start riêng |
| VRAM OOM dưới burst | Concurrency/replicas quá cao | Giới hạn queue/batch và memory headroom |
| CPU fallback tăng latency | Unsupported operators hoặc device placement | Kiểm tra runtime provider/fallback logs |
| Accuracy production giảm | Input drift hoặc preprocessing mismatch | Kiểm tra input contract và drift |
| Edge update lỗi | Artifact/runtime mismatch hoặc update không atomic | Version checks, checksum và rollback |
| Logs chứa dữ liệu nhạy cảm | Logging quá chi tiết | Redaction, access control và retention policy |

## 32. Quy trình triển khai thực tế

1. Xác định use case, SLO và workload distribution.
2. Chọn target hardware candidates: CPU, GPU, edge.
3. Thiết lập baseline source model và task quality.
4. Chọn runtime/export path tương thích.
5. Đóng gói preprocessing, model và postprocessing thành một contract.
6. Benchmark latency/throughput/memory trên target.
7. Thử precision/quantization và graph optimization.
8. Chạy numerical parity và full task evaluation.
9. Tuning threads, batching, concurrency và buffers.
10. Đóng gói artifact/config/runtime versions.
11. Thử canary, health checks và rollback.
12. Theo dõi SLO, quality, drift, resource và power sau deploy.

### 32.1. Decision gate

Không phát hành chỉ vì benchmark nhanh hơn. Cần đạt đồng thời quality floor, latency SLO, memory/power budget, reliability và security requirements.

### 32.2. Tối ưu theo bottleneck

- CPU-bound: xem threads, vectorization, quantized kernels và preprocessing.
- GPU-bound: xem batch/concurrency, precision, fusion và runtime.
- Transfer-bound: giữ data resident, giảm copies và overlap transfer.
- Queue-bound: batching policy, backpressure và replica count.
- Edge thermal-bound: sustained power mode, model size và duty cycle.

## 33. Ví dụ thực tế: triển khai model phát hiện lỗi trên camera

Một model phân loại ảnh sản phẩm được triển khai trên camera/gateway. Hệ thống cần phản hồi nhanh, hoạt động khi mạng chập chờn và không gửi mọi ảnh thô lên cloud.

### 33.1. Các phương án

- CPU gateway: dễ quản lý, phù hợp model nhỏ và batch thấp.
- GPU gateway: phù hợp model nặng hoặc nhiều camera streams.
- Edge accelerator: giảm network dependency và có thể tối ưu power, nhưng cần kiểm tra operator support.

### 33.2. Đánh giá

Đo capture/decode, resize/normalize, inference, postprocess và alert latency. Báo p50/p95/p99, images/s, RAM/VRAM, power và temperature. Test cả sustained streams lẫn burst.

### 33.3. Quality và reliability

Đánh giá recall lỗi quan trọng, false reject, false accept và subgroup camera/lighting. Khi confidence thấp hoặc input ngoài scope, route tới human review hoặc cloud fallback theo policy.

### 33.4. Rollout

Bắt đầu với một nhóm thiết bị canary, so sánh model version, theo dõi thermal/quality/drift và giữ rollback artifact. Khi thiết bị offline, lưu update manifest để đồng bộ sau.

## 34. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Chọn CPU hay GPU

Một model nhỏ xử lý 5 requests/s, batch 1, input nhỏ và latency target 20 ms. Vì sao CPU có thể phù hợp hơn GPU?

<details>
<summary>Đáp án bài 1</summary>

CPU có thể tránh GPU launch, transfer và initialization overhead. Với batch nhỏ và throughput thấp, CPU inference có thể đạt latency/cost tốt hơn. Cần benchmark trên hardware thật.

</details>

### Bài 2 — Tail latency

Median latency là 25 ms nhưng p99 là 400 ms. Nêu ba nguyên nhân cần điều tra.

<details>
<summary>Đáp án bài 2</summary>

Queueing/burst traffic, CPU/GPU contention, cold start/model loading, dynamic shapes, memory allocation/GC hoặc thermal throttling. Tách queue, preprocessing, model và postprocessing timing.

</details>

### Bài 3 — Quantization

Một model INT8 nhanh hơn 30% nhưng recall lớp lỗi quan trọng giảm 8 điểm phần trăm. Có nên phát hành ngay không?

<details>
<summary>Đáp án bài 3</summary>

Không nếu recall floor không đạt. Phân tích calibration data, per-class errors, sensitive layers và thử QAT hoặc mixed precision. Performance không bù được quality requirement bị vi phạm.

</details>

### Bài 4 — Edge thermal

Thiết bị đạt 30 FPS trong phút đầu nhưng giảm còn 18 FPS sau 15 phút. Cần kiểm tra gì?

<details>
<summary>Đáp án bài 4</summary>

Thermal throttling, power mode, ambient temperature, cooling, sustained accelerator utilization và memory bandwidth. Benchmark phải chạy đủ lâu và ghi temperature/clock/power.

</details>

### Bài 5 — Export parity

PyTorch và ONNX outputs có max absolute error nhỏ nhưng prediction class thay đổi ở một số samples. Vì sao?

<details>
<summary>Đáp án bài 5</summary>

Các samples có thể nằm gần decision boundary. Sai khác nhỏ về logits vẫn đổi argmax hoặc threshold result. Cần đánh giá task metrics, margins và cases gần ngưỡng.

</details>

### Bài 6 — CPU threads

Tăng intra-op threads từ 4 lên 32 làm p95 latency tăng. Nêu nguyên nhân.

<details>
<summary>Đáp án bài 6</summary>

Oversubscription, context switching, cache contention, memory bandwidth saturation hoặc nhiều serving workers cùng tạo thread pools. Tune tổng concurrency chứ không chỉ threads của một request.

</details>

### Bài 7 — Dynamic batching

Dynamic batching tăng throughput 2 lần nhưng p99 latency tăng vượt SLO. Điều chỉnh nào có thể thử?

<details>
<summary>Đáp án bài 7</summary>

Giảm max queue delay, giảm max batch size, giới hạn queue length, tách traffic theo latency class hoặc tăng replicas. Đo lại throughput và p99.

</details>

### Bài 8 — Model footprint

Model file chỉ 200 MB nhưng process dùng 1.8 GB RAM. Những thành phần nào có thể tạo chênh lệch?

<details>
<summary>Đáp án bài 8</summary>

Runtime libraries, parameters được load/convert, activation/workspace buffers, input/output buffers, allocator cache, tokenizer/preprocessing assets và concurrent requests.

</details>

### Bài 9 — Edge-cloud fallback

Thiết bị edge mất mạng nhưng vẫn chạy local model. Nên thiết kế fallback và logging thế nào?

<details>
<summary>Đáp án bài 9</summary>

Giữ local inference hoạt động trong scope hỗ trợ, lưu metadata/results an toàn vào queue giới hạn, defer cloud-only tasks, không làm mất thứ tự/timestamp. Đồng bộ khi mạng trở lại; không lưu raw sensitive inputs nếu policy không cho phép.

</details>

### Bài 10 — Thiết kế deployment benchmark

Thiết kế benchmark so sánh CPU server, GPU server và edge device cho cùng một model. Nêu ít nhất năm metrics và các biến phải giữ/ghi lại.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Đo p50/p95/p99 latency, throughput, peak RAM/VRAM, model load/cold-start, power/energy, temperature và task quality. Ghi hardware/OS/driver/runtime, precision, input shapes, batch/concurrency, preprocessing, warmup, power mode và model version. Chạy workload đại diện, repeated runs và sustained test trên edge.

</details>

## 35. Checklist trước khi phát hành inference deployment

- [ ] Đã định nghĩa SLO latency, throughput, quality, memory và power.
- [ ] Đã xác định workload/input distribution đại diện.
- [ ] Đã benchmark CPU, GPU hoặc edge trên hardware đích.
- [ ] Đã chọn runtime và xác minh operator coverage.
- [ ] Đã ghi model/export/runtime versions.
- [ ] Đã đóng gói preprocessing và postprocessing contract.
- [ ] Đã kiểm tra input/output shapes, dtypes và layout.
- [ ] Đã chạy numerical parity và task-level evaluation.
- [ ] Đã đánh giá precision/quantization theo class/subgroup.
- [ ] Đã đo p50/p95/p99 và throughput.
- [ ] Đã đo cold-start và sustained performance.
- [ ] Đã đo RAM/VRAM, power và thermal behavior.
- [ ] Đã tuning CPU threads/concurrency.
- [ ] Đã thiết kế batching, queue limit và backpressure.
- [ ] Đã kiểm tra dynamic shapes và burst traffic.
- [ ] Đã kiểm tra offline/fallback behavior nếu cần.
- [ ] Đã thiết lập health/readiness checks.
- [ ] Đã thiết lập monitoring, structured logs và drift checks.
- [ ] Đã chuẩn bị canary và rollback.
- [ ] Đã kiểm tra security, privacy và artifact integrity.

## 36. Ghi nhớ cốt lõi

Triển khai inference là tối ưu toàn bộ pipeline trên môi trường đích, không chỉ làm cho model forward chạy nhanh. CPU phù hợp với nhiều workload nhỏ, concurrency vừa phải hoặc cần vận hành đơn giản; GPU phù hợp với tensor workloads đủ lớn và cần throughput; edge phù hợp khi cần xử lý gần nguồn dữ liệu, offline, privacy hoặc phản hồi local nhưng phải quản lý memory, power, nhiệt và hardware heterogeneity.

Bắt đầu bằng SLO và workload distribution. Chọn runtime theo operator coverage, precision và target hardware. Giữ preprocessing/postprocessing nhất quán; kiểm tra parity sau export, quantization và graph optimization. Đo p50/p95/p99, throughput, cold-start, peak memory, power và task quality. Dynamic batching có thể tăng throughput nhưng tăng queueing delay; low precision có thể giảm latency nhưng làm suy giảm quality.

Với **AI_DEEP_LEARNING**, một deployment tốt phải đạt quality floor và SLO trong ngân sách tài nguyên, có observability, health checks, fallback, canary và rollback. Benchmark trên workstation chỉ là bước phát triển; quyết định phát hành phải dựa trên thiết bị và workload thực tế.
