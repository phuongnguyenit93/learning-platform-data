# Nén, xuất và đo hiệu năng mô hình trên thiết bị đích

## Mục tiêu dự án

Trong dự án này, người học bắt đầu từ một model đã huấn luyện, tạo các phiên bản gọn hơn, xuất model sang định dạng mà runtime triển khai hỗ trợ và đo chất lượng cũng như hiệu năng trên phần cứng đích. Dự án tập trung vào quy trình có thể tái lập: mỗi artifact phải gắn với cấu hình, dữ liệu calibration, runtime, device và kết quả đánh giá tương ứng.

Sau khi hoàn thành, người học có thể:

1. Xác định deployment contract, target hardware và ngân sách về quality, latency, memory, storage và power.
2. Tạo baseline FP32 và ghi lại model size, task metrics, preprocessing cost và inference latency.
3. Phân biệt dynamic/static quantization, weight-only quantization, quantization-aware training, pruning và knowledge distillation.
4. Chọn phương pháp compression dựa trên operator support và đặc điểm của model.
5. Export model sang ONNX hoặc định dạng được runtime đích hỗ trợ.
6. Kiểm tra numerical parity và task-level quality giữa model gốc và model đã export/nén.
7. Benchmark warm-up, cold start, p50/p95/p99 latency, throughput, peak memory và end-to-end time.
8. Phân tích trade-off giữa kích thước artifact, chất lượng, tốc độ và độ ổn định.
9. Lập báo cáo triển khai và manifest để có thể tái lập hoặc rollback.

Bài thuộc chương **Dự án thực hành** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Dự án nối giai đoạn huấn luyện với inference deployment: một model có metric validation tốt vẫn có thể không đáp ứng yêu cầu nếu runtime không hỗ trợ operator, bộ nhớ vượt giới hạn hoặc latency end-to-end quá cao.

> **Nguyên tắc thực hiện:** Đo trên thiết bị và runtime mục tiêu. Kích thước file nhỏ hơn không đồng nghĩa inference nhanh hơn; số tham số ít hơn không bảo đảm peak memory thấp hơn; model export thành công cũng chưa chứng minh output tương đương. Mọi kết luận cần có cả task quality và phép đo deployment.

## 1. Xác định deployment contract

Trước khi chọn compression method, mô tả hệ thống sẽ chạy:

| Thành phần | Cần xác định |
|---|---|
| Model/task | Classification, detection, segmentation, speech, forecasting hoặc graph inference |
| Input contract | Shape, dtype, color/channel order, normalization, sequence length |
| Output contract | Tensor names, labels, boxes, masks, units, decoding/postprocessing |
| Target device | CPU, GPU, mobile/edge accelerator hoặc thiết bị chuyên dụng |
| Runtime | PyTorch, ONNX Runtime, TensorRT, Core ML, TFLite hoặc runtime khác |
| Workload | Batch size, concurrency, request rate, streaming hay offline |
| Latency target | p50/p95/p99 và giới hạn cold-start nếu có |
| Memory/storage | RAM/VRAM peak, model package size và temporary buffers |
| Quality target | Metric chính, giới hạn degradation và các subgroup cần giữ chất lượng |
| Operational constraints | Power, thermal envelope, offline mode, update/rollback |

Không tự giả định CPU/GPU hoặc một model family cụ thể. Ghi target device thực tế trong experiment config; nếu chưa có thiết bị cuối, chọn một proxy device và ghi rõ giới hạn của phép đo.

### 1.1. Quality và resource budgets

Đặt ngưỡng trước khi chạy thử nghiệm. Ví dụ minh họa:

- Macro-F1 không giảm quá 1 điểm phần trăm so với baseline.
- p95 end-to-end latency nhỏ hơn giới hạn ứng dụng.
- Peak memory nằm dưới RAM/VRAM budget.
- Artifact package vừa storage và download budget.

Các con số trên chỉ là ví dụ. Ngưỡng thật phải xuất phát từ yêu cầu ứng dụng và cost của từng loại lỗi.

### 1.2. Chia phần mềm thành các stage

Đo riêng:

1. Decode/load input.
2. Resize, tokenize, feature extraction hoặc normalization.
3. Model inference.
4. Decode output, NMS, thresholding hoặc postprocessing.
5. Serialization và response.

Nếu chỉ đo forward pass, bạn mới đo một phần của request path. Một model nhanh hơn nhưng preprocessing hoặc postprocessing đắt hơn vẫn có thể làm end-to-end latency tăng.

## 2. Tạo baseline FP32

Chọn checkpoint tốt nhất theo validation rule đã xác định. Khóa checkpoint hash và model architecture/config; dataset snapshot và split manifest; input preprocessing và output postprocessing; evaluation code/version và metric definitions; runtime/framework version; hardware, driver, thread count và power mode.

Chạy baseline trên validation và test theo protocol. Validation dùng để chọn compression settings; test chỉ dùng để xác nhận cấu hình cuối.

### 2.1. Baseline report

| Nhóm | Số liệu |
|---|---|
| Quality | Metric chính/phụ, per-class hoặc subgroup metrics |
| Artifact | File size, parameter count, serialized format |
| Latency | Cold start, warm p50/p95/p99, model-only và end-to-end |
| Throughput | Samples/requests mỗi giây tại batch/concurrency mục tiêu |
| Memory | Peak RAM/VRAM, runtime buffers và memory sau warm-up |
| Environment | Device, runtime, driver, thread count, power/thermal mode |

Lưu raw measurements, không chỉ lưu giá trị trung bình. Ghi số lần warm-up, số repetitions, batch size và cách tính percentile.

## 3. Chọn phương pháp nén

Compression không phải một kỹ thuật duy nhất. Các phương pháp thay đổi model theo những cách khác nhau và có yêu cầu runtime khác nhau.

### 3.1. Quantization

Quantization biểu diễn weights và/hoặc activations bằng số bit thấp hơn, ví dụ FP32 xuống FP16, BF16, INT8 hoặc định dạng low-bit khác. Mục tiêu là giảm storage, memory bandwidth và có thể tăng tốc nếu phần cứng/runtime có kernel phù hợp.

Một phép affine quantization có dạng:

\[
q=\operatorname{clip}\left(
\operatorname{round}\left(\frac{x}{s}\right)+z,
q_{\min},q_{\max}
\right),
\]

trong đó \(s\) là scale, \(z\) là zero-point và \(q\) là giá trị integer. Dequantization gần đúng:

\[
\hat{x}=s(q-z).
\]

Sai số lượng tử hóa phụ thuộc scale, zero-point, clipping và phân phối giá trị.

**Các dạng thường gặp:**

- **Dynamic quantization:** weights được lượng tử hóa trước; activation scale được xác định động khi inference. Thường hữu ích cho Linear/LSTM trên CPU.
- **Static post-training quantization (PTQ):** dùng calibration data đại diện để ước lượng activation ranges, sau đó quantize weights và activations.
- **Weight-only quantization:** chỉ nén weights; activation vẫn floating point. Có thể giảm storage nhưng speedup phụ thuộc kernel.
- **Quantization-aware training (QAT):** mô phỏng quantization effects trong training để model thích nghi trước khi convert.
- **FP16/BF16:** giảm độ rộng floating-point; hiệu quả phụ thuộc hỗ trợ của accelerator và numerical behavior.

Không phải layer nào cũng nên quantize. Các output head nhạy cảm, normalization, softmax hoặc một số operator có thể cần giữ precision cao hơn.

### 3.2. Calibration data

Static PTQ cần representative calibration samples:

- Bao phủ input range và các tình huống thường gặp.
- Bao gồm class, domain và sequence lengths quan trọng.
- Dùng đúng preprocessing của serving.
- Không lấy test labels để điều chỉnh model hoặc calibration settings.
- Tuân thủ quyền sử dụng và chính sách bảo vệ dữ liệu.

Calibration set không nhất thiết phải có labels nếu chỉ ước lượng activation statistics, nhưng cần đại diện cho input distribution. Calibration lệch có thể khiến clipping hoặc scale không phù hợp.

### 3.3. Pruning

Pruning loại bỏ weights hoặc cấu trúc ít quan trọng:

- **Unstructured pruning:** đặt các weights riêng lẻ thành zero.
- **Structured pruning:** loại channel, filter, attention head hoặc block để thay đổi kích thước tensor.
- **Semi-structured sparsity:** pattern thưa theo cấu trúc mà một số accelerator hỗ trợ.

Unstructured pruning có thể tăng sparsity nhưng dense kernels vẫn xử lý ma trận kích thước cũ; vì vậy nhiều zero weights không tự động làm inference nhanh hơn. Structured pruning có khả năng giảm compute thực tế hơn, nhưng cần cập nhật architecture và kiểm tra lại checkpoint/export.

### 3.4. Knowledge distillation

Distillation huấn luyện student model nhỏ hơn để bắt chước output hoặc intermediate representations của teacher:

\[
\mathcal{L}=
\alpha\mathcal{L}_{task}
+\beta T^2 D_{\mathrm{KL}}(
p_T^{(teacher)}\Vert p_T^{(student)}
),
\]

trong đó \(T\) là temperature và \(\alpha,\beta\) điều khiển hai thành phần loss. Student có thể có ít parameters và latency thấp hơn, nhưng cần training lại và lựa chọn teacher/student hợp lý.

### 3.5. Graph optimization và operator fusion

Export/runtime có thể tối ưu graph bằng constant folding, operator fusion, layout optimization, kernel selection và memory planning. Đây không nhất thiết làm file nhỏ hơn, nhưng có thể giảm overhead hoặc memory traffic.

### 3.6. Bảng chọn phương pháp

| Phương pháp | Cần retrain? | Có thể giảm size? | Có thể tăng tốc? | Điều kiện chính |
|---|---|---|---|---|
| FP16/BF16 | Thường không | Có | Có | Runtime/device hỗ trợ tốt |
| Dynamic INT8 | Thường không | Có | Có, tùy operator | Hỗ trợ quantized kernels |
| Static INT8 PTQ | Calibration | Có | Có | Calibration đại diện và operator coverage |
| QAT | Có | Có sau convert | Có sau convert | Training/convert pipeline tương thích |
| Unstructured pruning | Có thể fine-tune | Có nếu serialize sparse | Không bảo đảm | Sparse storage/kernel support |
| Structured pruning | Thường fine-tune | Có | Có thể | Architecture/export cập nhật đúng |
| Distillation | Có | Student nhỏ hơn | Có thể | Teacher/student và training data phù hợp |
| Graph fusion | Không nhất thiết | Không bảo đảm | Có thể | Runtime compiler/operator support |

## 4. Chọn export format và runtime

Export format phải phù hợp runtime trên thiết bị:

| Format/runtime | Trường hợp thường dùng | Cần kiểm tra |
|---|---|---|
| PyTorch eager | Prototype hoặc server đã dùng PyTorch | Startup, package size, dependency footprint |
| TorchScript | Một số deployment pipeline PyTorch hiện hữu | API/version compatibility và operator support |
| ONNX | Runtime đa nền tảng, CPU/GPU/accelerator | Opset, dynamic shapes, custom operators |
| TensorRT engine | NVIDIA GPU | GPU architecture, precision mode, engine build compatibility |
| Core ML | Apple platforms | Supported layers, compute units và input/output types |
| TFLite | Mobile/edge deployments | Delegate/operator support và quantization path |
| ExecuTorch | PyTorch edge deployments | Backend/operator coverage và target build |

Không chọn format chỉ vì file export nhỏ hoặc vì format phổ biến. Chọn theo runtime thực sự được cài trên target device.

### 4.1. Export contract

Trước export, cố định input names, shapes, dtypes và layout; dynamic dimensions hay fixed dimensions; output names, shapes và semantics; preprocessing/postprocessing nằm trong graph hay ở host application; supported batch/sequence lengths; opset/runtime version và custom operators.

Nếu preprocessing nằm ngoài graph, đóng gói đúng code/config và kiểm thử cùng model. Nếu đưa preprocessing vào graph, cần kiểm tra operator support và đo cả graph execution.

## 5. Export PyTorch model sang ONNX

Ví dụ dưới đây giả định model classification nhận tensor float32 cố định shape [B,3,224,224] và trả logits [B,num_classes]. Đây là export với batch dimension cố định theo sample input; muốn hỗ trợ batch/shape động cần khai báo dynamic dimensions theo API exporter của phiên bản PyTorch đang dùng.

~~~python
import torch


def export_onnx(model, example_input, output_path):
    model = model.eval().cpu()
    example_input = example_input.cpu()
    with torch.inference_mode():
        torch.onnx.export(
            model,
            (example_input,),
            output_path,
            input_names=["images"],
            output_names=["logits"],
            opset_version=18,
            dynamo=True,
        )
    return output_path
~~~

Exporter và opset cần tương thích với PyTorch/ONNX Runtime version đã chọn. Với detection/segmentation, output có thể là dictionary, list hoặc tensors có kích thước động; nên viết wrapper module trả về một tuple tensor có contract ổn định trước khi export.

### 5.1. Kiểm tra ONNX graph

~~~python
import onnx


def validate_onnx(path):
    model_proto = onnx.load(path)
    onnx.checker.check_model(model_proto)
    return {
        "graph_inputs": [value.name for value in model_proto.graph.input],
        "graph_outputs": [value.name for value in model_proto.graph.output],
        "opset_imports": [
            item.version for item in model_proto.opset_import
        ],
    }
~~~

Checker xác minh graph hợp lệ theo schema ONNX; không chứng minh mọi operator có kernel trên target runtime hoặc output khớp PyTorch. Cần load bằng runtime đích và chạy parity tests.

## 6. Chạy ONNX Runtime và kiểm tra parity

Ví dụ chạy CPU Execution Provider. Nếu target là GPU/accelerator, chỉ định provider phù hợp và xác minh provider thực sự được sử dụng:

~~~python
import numpy as np
import onnxruntime as ort


def create_session(model_path, intra_threads=1):
    options = ort.SessionOptions()
    options.intra_op_num_threads = intra_threads
    options.graph_optimization_level = (
        ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    )
    return ort.InferenceSession(
        model_path,
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )


def run_onnx(session, input_array):
    input_name = session.get_inputs()[0].name
    output_names = [item.name for item in session.get_outputs()]
    return session.run(
        output_names,
        {input_name: np.ascontiguousarray(input_array)},
    )
~~~

### 6.1. Numerical parity

So sánh model PyTorch và exported model trên cùng inputs:

~~~python
import numpy as np
import torch


def compare_logits(torch_model, ort_session, input_array):
    torch_model.eval()
    tensor = torch.from_numpy(input_array)
    with torch.inference_mode():
        reference = torch_model(tensor).cpu().numpy()
    exported = run_onnx(ort_session, input_array)[0]
    difference = np.abs(reference - exported)
    cosine = np.sum(reference * exported) / (
        np.linalg.norm(reference) * np.linalg.norm(exported) + 1e-12
    )
    return {
        "max_abs_error": float(difference.max()),
        "mean_abs_error": float(difference.mean()),
        "cosine_similarity": float(cosine),
    }
~~~

Tolerance phụ thuộc precision, model và task. FP32 export thường kỳ vọng sai số nhỏ; INT8/FP16 có thể khác nhiều hơn. Không đặt tolerance chỉ để test pass: so cả task metrics, prediction agreement, calibration và các trường hợp biên.

### 6.2. Task-level validation

Numerical parity chỉ là bước kỹ thuật. Chạy cùng validation evaluator cho baseline eager FP32, exported FP32 và quantized/compiled artifact.

Với classification, so accuracy, macro-F1, calibration và top-k agreement. Với detection, so AP và per-class recall sau cùng postprocessing. Với segmentation, so mIoU/Dice và per-class masks. Với forecasting/speech, dùng metric chuyên biệt của task. Kiểm tra cả output shapes, label mapping và units.

## 7. Dynamic quantization với ONNX Runtime

Ví dụ dynamic weight quantization cho ONNX graph. Hiệu quả phụ thuộc graph có MatMul/Gemm phù hợp và runtime có kernel INT8:

~~~python
from onnxruntime.quantization import (
    quantize_dynamic,
    QuantType,
)


def make_dynamic_int8(source_path, output_path):
    quantize_dynamic(
        model_input=source_path,
        model_output=output_path,
        weight_type=QuantType.QInt8,
        op_types_to_quantize=["MatMul", "Gemm"],
    )
    return output_path
~~~

Dynamic quantization thường phù hợp hơn với các layers Linear/MatMul; không phải convolutional graph nào cũng được tăng tốc bằng lệnh này. Kiểm tra quantized nodes, runtime provider và benchmark trên thiết bị.

### 7.1. Static quantization và calibration

Static quantization cần calibration reader cung cấp nhiều input samples đại diện theo input contract. ONNX Runtime có API quantize_static và calibration methods như MinMax, Entropy hoặc Percentile. Quy trình:

1. Chọn calibration subset chỉ từ training data hoặc calibration pool được phép.
2. Áp dụng đúng decode/preprocessing như production.
3. Thu thập activation statistics qua calibration reader.
4. Quantize model và ghi calibration method/settings.
5. Kiểm tra graph và operator coverage.
6. Đánh giá quality trên validation, theo class/slice và boundary cases.

Không dùng test set để chọn calibration parameters. Nếu INT8 gây degradation lớn, thử giữ một số layers ở FP16/FP32, đổi calibration method, dùng QAT hoặc chọn weight-only quantization.

## 8. Pruning và structured sparsity

Ví dụ minh họa unstructured pruning cho một Linear layer trong PyTorch:

~~~python
import torch.nn.utils.prune as prune


def prune_linear_layer(layer, amount=0.3):
    prune.l1_unstructured(
        layer,
        name="weight",
        amount=amount,
    )
    prune.remove(layer, "weight")
    return layer
~~~

Sau prune.remove, weights bằng zero được lưu như tensor dense thông thường. Điều này không tự giảm shape hoặc bảo đảm latency giảm. Để tăng tốc, cần sparse kernels/format được runtime hỗ trợ hoặc structured pruning làm giảm số channels/hidden dimensions thực sự.

Với structured pruning, sau khi bỏ channels cần cập nhật các layer downstream, BatchNorm parameters, residual connections và export graph. Fine-tune sau pruning rồi đo lại cả accuracy lẫn latency. Báo sparsity ratio cùng model size và measured speedup; không dùng sparsity ratio thay cho speedup.

## 9. Distillation như một nhánh compression

Nếu quantization/pruning không đạt quality budget, có thể huấn luyện student:

1. Chọn teacher có quality tốt và artifact đã được xác minh.
2. Thiết kế student nhỏ hơn hoặc dùng backbone nhẹ.
3. Chọn distillation target: softened logits, intermediate features hoặc task-specific outputs.
4. Kết hợp task loss với distillation loss.
5. Đánh giá student trên cùng validation/test protocol.
6. Export và benchmark student theo cùng pipeline.

Distillation là training project riêng, không phải thao tác chuyển đổi artifact tức thời. Ghi teacher version, student architecture, temperature, loss weights, training data và compute.

## 10. Benchmark latency và throughput

### 10.1. Warm-up và repeated measurements

Không lấy một lần gọi đầu tiên làm latency đại diện. Lần đầu có thể bao gồm session initialization, memory allocation, kernel selection, graph compilation hoặc cache warm-up.

Một phép đo nên tạo runtime session ngoài vùng timed loop; chuẩn bị input đúng shape/dtype/layout; chạy warm-up đủ để ổn định; đo nhiều repetitions bằng monotonic clock; báo p50, p95, p99 và mean/std; lặp lại trong điều kiện tải và power mode được ghi.

### 10.2. Benchmark ONNX Runtime

Ví dụ đo sequential inference cho một batch cố định:

~~~python
import time
import numpy as np


def benchmark_session(session, input_array, warmup=50, repeats=1000):
    input_name = session.get_inputs()[0].name
    output_names = [item.name for item in session.get_outputs()]
    feed = {input_name: np.ascontiguousarray(input_array)}
    for _ in range(warmup):
        session.run(output_names, feed)

    durations_ms = []
    for _ in range(repeats):
        start = time.perf_counter()
        session.run(output_names, feed)
        durations_ms.append((time.perf_counter() - start) * 1000)

    values = np.asarray(durations_ms)
    batch_size = input_array.shape[0]
    mean_ms = float(values.mean())
    return {
        "mean_ms": mean_ms,
        "std_ms": float(values.std()),
        "p50_ms": float(np.percentile(values, 50)),
        "p95_ms": float(np.percentile(values, 95)),
        "p99_ms": float(np.percentile(values, 99)),
        "throughput_samples_per_sec": batch_size * 1000.0 / mean_ms,
        "warmup_runs": warmup,
        "measured_runs": repeats,
        "batch_size": batch_size,
    }
~~~

Đoạn code đo thời gian session.run trong process hiện tại, không bao gồm image decode hoặc network transport. Nếu benchmark GPU, kiểm tra execution provider và synchronization semantics của runtime; không trộn kết quả CPU/GPU. Để đo end-to-end, đặt timer quanh toàn bộ request path riêng.

### 10.3. PyTorch CUDA benchmark

Khi đo PyTorch CUDA, synchronize trước và sau timed region vì kernel execution bất đồng bộ:

~~~python
import time
import torch
import numpy as np


@torch.inference_mode()
def benchmark_torch_cuda(model, inputs, warmup=50, repeats=1000):
    model.eval()
    device = inputs.device
    for _ in range(warmup):
        model(inputs)
    torch.cuda.synchronize(device)

    durations_ms = []
    for _ in range(repeats):
        torch.cuda.synchronize(device)
        start = time.perf_counter()
        model(inputs)
        torch.cuda.synchronize(device)
        durations_ms.append((time.perf_counter() - start) * 1000)

    values = np.asarray(durations_ms)
    return {
        "mean_ms": float(values.mean()),
        "p50_ms": float(np.percentile(values, 50)),
        "p95_ms": float(np.percentile(values, 95)),
        "p99_ms": float(np.percentile(values, 99)),
    }
~~~

Synchronization mỗi repetition có overhead; cách đo này phù hợp latency từng inference, không phải maximum throughput. Để ước lượng p99 ổn định, cần đủ nhiều observations và lặp lại benchmark qua nhiều lượt. Để đo throughput, chạy nhiều requests/batches liên tục, synchronize ở ranh giới đo và ghi concurrency/batch size. Không so sánh số liệu benchmark từ hai phương pháp timing khác nhau mà không giải thích.

## 11. Đo model size, memory và power

### 11.1. Artifact size

Đo kích thước file và toàn bộ package gồm weights/engine/graph; tokenizer, labels, config và preprocessing assets; runtime libraries nếu package tự chứa dependencies; calibration tables hoặc auxiliary files.

Không chỉ đo file weights nếu deployment phải tải thêm runtime và data assets.

### 11.2. Memory

Phân biệt:

- **Model memory:** storage cho parameters/buffers.
- **Runtime memory:** graph/session, kernels, allocator và caches.
- **Peak activation memory:** intermediate tensors trong forward pass.
- **Application memory:** input/output buffers, preprocessing và concurrent requests.

Đo peak RAM/VRAM trên target OS/runtime bằng công cụ phù hợp với thiết bị. Ghi baseline process memory, peak trong warm-up và peak khi chạy workload/concurrency thực tế. File INT8 nhỏ hơn không có nghĩa activation buffers cũng giảm tương ứng.

### 11.3. Power và thermal behavior

Trên mobile/edge, sustained performance có thể giảm do thermal throttling. Nếu ứng dụng nhạy power, đo energy/request hoặc average power trong workload cố định; ghi ambient conditions, device power mode và thời lượng chạy. Một benchmark ngắn có thể bỏ qua thermal limits sau vài phút.

## 12. So sánh và tính các chỉ số compression

Với baseline size \(S_b\) và compressed size \(S_c\):

\[
\text{Size reduction}=1-\frac{S_c}{S_b}.
\]

Compression ratio:

\[
\text{Compression ratio}=\frac{S_b}{S_c}.
\]

Với baseline latency \(L_b\) và compressed latency \(L_c\):

\[
\text{Speedup}=\frac{L_b}{L_c}.
\]

Với metric quality \(Q\) càng cao càng tốt:

\[
\Delta Q=Q_c-Q_b.
\]

Với error metric càng thấp càng tốt, báo degradation theo chiều tăng của error. Luôn ghi đơn vị và baseline. Ví dụ size reduction 50% không có nghĩa latency giảm 50%.

### 12.1. Bảng kết quả

| Variant | Format/precision | Quality | Size | p50 | p95 | Throughput | Peak memory |
|---|---|---:|---:|---:|---:|---:|---:|
| Eager baseline | FP32 | ... | ... | ... | ... | ... | ... |
| Exported | ONNX FP32 | ... | ... | ... | ... | ... | ... |
| Quantized | ONNX INT8 | ... | ... | ... | ... | ... | ... |
| Optimized | Target engine | ... | ... | ... | ... | ... | ... |

Điền bằng số đo thật trên target device. Nếu mỗi variant dùng runtime hoặc thread settings khác nhau, ghi rõ để người đọc hiểu điều kiện so sánh.

## 13. Kiểm tra regression và numerical stability

Kiểm tra typical inputs từ validation; giá trị biên và input gần giới hạn; batch size nhỏ/lớn và sequence lengths khác nhau; missing/empty inputs nếu contract cho phép; out-of-distribution samples trong phạm vi đánh giá; rare classes và các subgroup quan trọng.

Theo dõi NaN/Inf hoặc overflow/underflow, output shape/type sai, prediction flips và confidence changes, task metric degradation tổng thể và per-class, calibration drift, detection/segmentation postprocessing changes.

Nếu quantized model giảm chất lượng ở một class hiếm, metric tổng thể có thể che giấu lỗi. Phải đặt per-class/subgroup guardrails trước khi chấp nhận artifact.

## 14. Tối ưu runtime theo target device

- CPU: intra-op/inter-op threads, affinity, NUMA và thread oversubscription.
- GPU: provider selection, precision mode, memory pool, batch/concurrency.
- Accelerator: supported ops, layout, delegate partitioning và fallback operators.
- Mobile: startup time, package size, delegate initialization, sustained power.
- Streaming: batch/chunk size, state cache và latency budget.

Không đặt thread count quá cao mặc định. Nhiều threads có thể làm latency tệ hơn do contention, nhất là khi application đã chạy nhiều request song song.

### 14.1. Operator fallback

Runtime có thể chạy phần lớn graph trên accelerator nhưng fallback một số operators về CPU. Điều này gây memory copies và synchronization. Kiểm tra runtime logs/profiling để biết operator placement; provider được liệt kê không bảo đảm mọi node chạy trên provider đó.

### 14.2. Batch size và concurrency

Batch lớn thường tăng throughput nhưng có thể tăng latency và memory. Batch 1 phù hợp một số real-time requests; batch lớn phù hợp offline processing. Benchmark đúng workload dự kiến, không chọn batch size chỉ vì tạo throughput cao nhất.

## 15. Tiêu chí chấp nhận và rollback

Một variant chỉ được chấp nhận nếu:

1. Load thành công trên target runtime.
2. Input/output contract khớp.
3. Numerical parity nằm trong tolerance đã định hoặc task-level quality đạt guardrails.
4. Per-class/subgroup metrics không vi phạm ngưỡng.
5. p95/p99 latency đáp ứng workload.
6. Peak RAM/VRAM và artifact package nằm trong budget.
7. Runtime không có operator fallback ngoài dự kiến hoặc failure không được giải thích.
8. Có artifact hash, config và benchmark report.

Nếu không đạt, giữ baseline active và ghi rõ lý do reject. Rollback cần giữ model artifact, runtime/engine version, preprocessing và routing config tương thích; không chỉ thay file weights.

## 16. Báo cáo dự án và manifest

Mỗi artifact phát hành nên có manifest:

~~~yaml
model:
  name: vision-model
  source_checkpoint: registry://vision/baseline
  source_sha256: "<checkpoint-hash>"
  exported_artifact: artifacts/vision-model-int8.onnx
  artifact_sha256: "<artifact-hash>"

input_contract:
  name: image-tensor
  shape: [1, 3, 224, 224]
  dtype: float32
  layout: NCHW
  preprocessing: image-pipeline-3.0

export:
  format: onnx
  opset: 18
  exporter_version: "<pytorch-version>"

optimization:
  method: dynamic-int8
  calibration_dataset: null
  excluded_operators: []

runtime:
  name: onnxruntime
  version: "<runtime-version>"
  provider: CPUExecutionProvider
  target_device: "<device-model>"

evaluation:
  dataset_snapshot: "<validation-snapshot>"
  primary_metric: macro_f1
  quality_report: reports/quality.json
  benchmark_report: reports/benchmark.json
~~~

Các giá trị trong manifest là placeholder cần thay bằng thông tin thật. Nếu dùng static quantization, ghi calibration dataset/method; nếu dùng GPU engine, ghi GPU architecture, driver và precision flags. Không đưa secrets hoặc dữ liệu cá nhân vào manifest.

### 16.1. Báo cáo cuối

1. **Objective:** use case, target device và deployment budgets.
2. **Baseline:** checkpoint, quality, size, latency, memory.
3. **Compression variants:** phương pháp, settings, calibration/training data.
4. **Export/runtime:** format, opset, runtime/provider và compatibility findings.
5. **Correctness:** parity, task metrics và regression slices.
6. **Performance:** cold/warm latency, p50/p95/p99, throughput, memory, power.
7. **Trade-offs:** size reduction, speedup và quality degradation.
8. **Decision:** accepted/rejected variant, rationale và rollback plan.
9. **Limitations:** device coverage, workload và uncertainty.

## 17. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ đo file weights | Đánh giá thiếu package/runtime footprint | Đo toàn bộ deployment package |
| Cho rằng INT8 luôn nhanh hơn FP32 | Runtime không có kernel phù hợp | Benchmark đúng device/provider |
| Dùng calibration data không đại diện | Activation clipping và quality drop | Calibration theo input distribution |
| Chỉ so numerical logits | Bỏ sót task-level regression | Chạy evaluator và per-class metrics |
| Export thành công được coi là đúng | Runtime output có thể lệch hoặc operator fallback | Checker, parity và target runtime tests |
| Đo ngay lần inference đầu | Startup/warm-up làm lệch latency | Báo cold-start riêng, warm-up trước steady-state |
| Chỉ báo mean latency | Che giấu tail latency | Báo p50/p95/p99 |
| Không synchronize GPU | Đo thời gian enqueue thay vì execution | Synchronize đúng vùng đo |
| Chỉ đo model forward | Bỏ qua decode/preprocess/postprocess | Đo end-to-end path |
| Unstructured sparsity được coi là speedup | Dense kernels vẫn xử lý tensor cũ | Kiểm tra sparse kernel hoặc structured pruning |
| Benchmark một batch size | Không phản ánh production workload | Đo batch/concurrency dự kiến |
| Không đo thermal throttling | Performance dài hạn thấp hơn benchmark | Chạy sustained workload |
| Dùng test set để chọn compression settings | Test leakage | Chọn trên validation, test cuối một lần |

## 18. Bài tập tự kiểm tra

### Bài 1 — Đặt deployment budget

Một model classification chạy trên thiết bị edge có RAM giới hạn và yêu cầu phản hồi nhanh.

1. Liệt kê input/output contract cần khóa.
2. Nêu ít nhất bốn phép đo baseline.
3. Vì sao phải đo end-to-end latency?

### Bài 2 — Quantization

Một model FP32 có artifact 80 MB. Sau INT8, artifact còn 22 MB nhưng macro-F1 giảm từ 0,91 xuống 0,89.

1. Tính size reduction và compression ratio.
2. Tính quality change theo điểm tuyệt đối.
3. Cần thêm dữ liệu nào để quyết định chấp nhận?

### Bài 3 — Calibration

Calibration set chỉ chứa ảnh ban ngày, nhưng model chạy cả ban đêm.

1. Rủi ro nào có thể xảy ra với activation ranges?
2. Thiết kế calibration set đại diện hơn.
3. Đánh giá slice nào sau quantization?

### Bài 4 — Pruning

Một model có 70% weights bằng zero sau unstructured pruning nhưng latency không thay đổi.

1. Vì sao điều này có thể xảy ra?
2. Phân biệt unstructured và structured pruning.
3. Runtime/hardware cần hỗ trợ gì để sparse weights tăng tốc?

### Bài 5 — Export parity

PyTorch model và ONNX model có logits gần nhau nhưng class prediction khác ở một số input.

1. Những nguyên nhân nào cần kiểm tra?
2. Nên so sánh những đại lượng nào ngoài max absolute error?
3. Khi nào phải đánh giá lại task metrics?

### Bài 6 — Latency

Một benchmark có p50 = 8 ms, p95 = 20 ms và p99 = 65 ms.

1. Vì sao mean hoặc p50 không đủ để mô tả hệ thống?
2. Những yếu tố nào có thể làm p99 cao?
3. Đề xuất cách benchmark và profiling tiếp theo.

### Bài 7 — Throughput

Runtime xử lý batch 8 trong trung bình 24 ms.

1. Tính throughput samples/second theo phép đo batch này.
2. Vì sao throughput này không thể thay cho batch-1 latency?
3. Cần báo thêm thông tin workload nào?

### Bài 8 — Chọn variant triển khai

Ba variants có kết quả giả định:

| Variant | Macro-F1 | p95 latency | Artifact size | Peak RAM |
|---|---:|---:|---:|---:|
| FP32 | 0,91 | 42 ms | 80 MB | 620 MB |
| FP16 | 0,905 | 28 ms | 42 MB | 590 MB |
| INT8 | 0,89 | 24 ms | 22 MB | 470 MB |

Ứng dụng yêu cầu macro-F1 ít nhất 0,90, p95 dưới 35 ms, artifact dưới 50 MB và peak RAM dưới 600 MB.

1. Variant nào đáp ứng toàn bộ constraints?
2. Vì sao INT8 không phải lựa chọn hợp lệ dù nhanh và nhỏ nhất?
3. Nếu muốn cải thiện INT8, hãy đề xuất hai hướng và cách xác minh.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Khóa shape/dtype/layout/normalization và output semantics. Đo quality, artifact/package size, cold/warm latency, throughput và peak memory. End-to-end latency gồm preprocessing/postprocessing và là thời gian người dùng thực sự chờ.

**Bài 2.** Size reduction = 1 - 22/80 = 72,5%; compression ratio = 80/22, xấp xỉ 3,64 lần. Quality change = 0,89 - 0,91 = -0,02 (giảm 2 điểm phần trăm). Cần per-class/subgroup quality, latency, memory và quality guardrails.

**Bài 3.** Activation ranges ban ngày có thể không bao phủ low-light distribution, gây clipping hoặc quantization error ban đêm. Lấy calibration samples từ nhiều điều kiện deployment, không dùng test để tune. Báo low-light slice, class metrics, calibration và failure cases.

**Bài 4.** Dense kernels vẫn xử lý tensor cùng shape dù nhiều entries bằng zero. Unstructured loại weights riêng lẻ; structured loại channels/filters/blocks làm thay đổi dimensions. Cần sparse format/kernel và hardware acceleration tương ứng, hoặc structured graph đã được export lại.

**Bài 5.** Kiểm tra preprocessing, input layout, operator semantics, precision, opset, output ordering và postprocessing. So max/mean absolute error, relative error, cosine similarity, top-k agreement và distribution. Chạy task evaluator khi output changes có thể đổi decision, class, box hoặc mask.

**Bài 6.** p50 mô tả median nhưng p99 cho thấy tail ảnh hưởng một phần requests. Queueing, thread contention, memory allocation, page faults, thermal throttling hoặc provider fallback có thể làm p99 cao. Lặp benchmark dưới concurrency thực tế và profile stage-by-stage.

**Bài 7.** Throughput = 8 / 0,024 = khoảng 333,3 samples/second. Batch 8 có latency 24 ms; batch 1 có thể có latency khác và là workload khác. Báo batch size, concurrency, p50/p95/p99, device, runtime và preprocessing.

**Bài 8.** FP16 đáp ứng F1 >= 0,90, p95 < 35 ms, size < 50 MB và RAM < 600 MB. INT8 không đạt quality threshold dù đạt các budget còn lại. Có thể cải thiện calibration/quantization-aware training hoặc giữ một số layers ở precision cao; xác minh bằng per-class metrics và benchmark lại trên cùng device.

</details>

## 19. Checklist nghiệm thu

- [ ] Target device, runtime, workload và deployment contract được ghi.
- [ ] Baseline FP32 có quality, latency, throughput, memory và artifact size.
- [ ] Compression method và settings được ghi rõ.
- [ ] Calibration data hoặc distillation data có provenance và coverage.
- [ ] Export graph pass checker và load được trên target runtime.
- [ ] Input/output names, shapes, dtypes và preprocessing khớp contract.
- [ ] Numerical parity và task-level quality được kiểm tra.
- [ ] Per-class/subgroup regression không vượt guardrails.
- [ ] Warm-up, cold-start và repeated measurements được tách riêng.
- [ ] Có p50/p95/p99, throughput và batch/concurrency metadata.
- [ ] Peak RAM/VRAM, package size và power/thermal behavior được đo khi phù hợp.
- [ ] End-to-end path được benchmark.
- [ ] Accepted variant có manifest, hashes và rollback artifact.
- [ ] Báo cáo nêu limitations và điều kiện tái lập.

**Kết luận:** Dự án hoàn thành khi có một artifact được export và chạy trên runtime mục tiêu, đạt quality guardrails, đáp ứng resource budgets và có benchmark tái lập. Quantization, pruning, distillation và graph optimization có trade-off khác nhau; chỉ số compression hoặc một lần inference không đủ để chọn model. Quyết định triển khai cần dựa trên task quality, tail latency, throughput, peak memory, package size và hành vi thực tế của thiết bị.
