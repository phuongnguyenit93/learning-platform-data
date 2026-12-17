# Kiểm tra tương đương đầu ra sau xuất và thay đổi runtime

Trong **AI_DEEP_LEARNING**, mô hình thường được huấn luyện bằng một framework, sau đó được xuất sang một định dạng hoặc graph khác để triển khai trên runtime tối ưu. Ví dụ, mô hình PyTorch có thể được export sang ONNX rồi chạy bằng ONNX Runtime hoặc TensorRT. Quá trình này có thể thay đổi cách biểu diễn graph, thứ tự phép toán, precision, kernel và cách xử lý input/output.

Vì vậy, việc mô hình chạy được sau export chưa chứng minh đầu ra tương đương với mô hình gốc. Một sai khác nhỏ ở logits có thể đổi thứ hạng lớp khi hai lớp có score gần nhau; thay đổi preprocessing, dynamic shapes hoặc operator semantics có thể làm prediction sai rõ rệt. Cần có quy trình kiểm tra đầu ra theo nhiều mức: hợp đồng input/output, sai số số học, quyết định của mô hình và metric trên tập dữ liệu đại diện.

Bài học này trình bày cách xác định chuẩn tham chiếu, kiểm tra parity sau export và khi đổi runtime/hardware/precision, chọn tolerance phù hợp, tìm nguyên nhân sai khác và ghi lại bằng chứng trước khi triển khai.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt model export, runtime execution và output equivalence.
2. Xác định input/output contract cần giữ nguyên qua các bước triển khai.
3. Phân biệt bitwise equality, numerical parity và task-level equivalence.
4. Dùng absolute tolerance và relative tolerance để so sánh tensor.
5. Chọn metrics phù hợp như max absolute error, RMSE, cosine similarity và prediction agreement.
6. Kiểm tra model ở evaluation mode với cùng checkpoint và preprocessing.
7. Viết harness so sánh PyTorch với ONNX Runtime.
8. Kiểm tra dynamic shapes, precision, quantization và operator compatibility.
9. Khoanh vùng sai khác giữa preprocessing, exported graph, runtime và postprocessing.
10. Thiết kế regression tests và báo cáo parity có thể tái lập.

## 1. Output equivalence là gì?

### 1.1. Ba hàm cần so sánh

Có thể xem pipeline triển khai gồm ba hàm:

- `f_ref(x)`: mô hình tham chiếu trong framework huấn luyện.
- `f_export(x)`: graph hoặc artifact sau khi export.
- `f_runtime(x)`: đầu ra khi artifact chạy trên runtime đích.

Mục tiêu là kiểm tra:

\[
f_{\mathrm{ref}}(x)\approx f_{\mathrm{export}}(x)
\approx f_{\mathrm{runtime}}(x)
\]

với cùng input semantics, cùng weights và cùng target output.

Nếu preprocessing hoặc postprocessing nằm ngoài model graph, hàm thực tế cần so sánh là toàn bộ pipeline:

\[
F(x)=P_{\mathrm{post}}\left(
f(P_{\mathrm{pre}}(x))
\right).
\]

So sánh riêng model tensor mà bỏ qua preprocessing/postprocessing có thể bỏ sót lỗi thực tế của endpoint.

### 1.2. Các mức tương đương

- **Bitwise equality:** mọi phần tử output có cùng bit pattern. Mức này hữu ích trong môi trường deterministic và cùng execution path, nhưng thường quá chặt khi đổi hardware hoặc kernel.
- **Numerical equivalence:** output nằm trong tolerance đã định nghĩa. Đây là mục tiêu phổ biến khi thay exporter, runtime hoặc precision.
- **Decision equivalence:** mô hình đưa ra cùng quyết định, ví dụ cùng top-1 class hoặc cùng token greedy tiếp theo.
- **Task-level equivalence:** metric trên tập đánh giá vẫn nằm trong giới hạn suy giảm cho phép, ví dụ accuracy, F1, mAP, WER hoặc IoU.
- **Operational equivalence:** ngoài chất lượng, service vẫn đáp ứng latency, throughput, memory và error-rate requirements.

Các mức này không thay thế lẫn nhau. Hai mô hình có cùng top-1 prediction vẫn có thể có logits sai khác lớn; hai mô hình có logits gần nhau vẫn có thể đổi top-1 khi margin giữa hai lớp rất nhỏ.

### 1.3. Chọn đầu ra cần so sánh

Với classifier, nên so sánh logits trước softmax nếu mục tiêu là kiểm tra model computation. Softmax có thể làm thay đổi cách nhìn sai số do normalization. Sau đó mới kiểm tra probabilities, top-k và class decisions.

Với regression, so sánh tensor dự đoán theo từng output dimension. Với detection, cần ghép các bounding boxes tương ứng trước khi so score/coordinate; thứ tự output có thể thay đổi do NMS. Với segmentation, so logits hoặc mask sau cùng một quy tắc threshold. Với LLM, so logits trên cùng prefix và cùng vị trí token; sampling có thể tạo khác biệt dù logits gần nhau.

## 2. Input/output contract phải được khóa

### 2.1. Input contract

Ghi rõ các thuộc tính sau:

- Tên input và thứ tự input.
- Shape, batch dimension và dynamic dimensions.
- Dtype: FP32, FP16, BF16, INT8 hoặc kiểu khác.
- Layout: NCHW, NHWC, sequence-first hay batch-first.
- Giá trị đầu vào, range, normalization và đơn vị.
- Quy tắc padding, truncation, attention mask và position IDs.
- Tokenizer, vocabulary, special tokens và preprocessing version.
- Quy tắc xử lý missing values, NaN, infinity và input rỗng.

Cùng một ảnh nhưng một pipeline dùng RGB còn pipeline kia dùng BGR có thể tạo prediction khác dù model weights không đổi. Tương tự, khác normalization mean/std hoặc thứ tự token sẽ phá vỡ phép so sánh.

### 2.2. Output contract

Ghi rõ:

- Tên và số lượng output tensors.
- Shape và dtype của từng output.
- Output là logits, probabilities, embeddings, boxes hay decoded labels.
- Thứ tự class labels và mapping index-to-label.
- Quy tắc threshold, top-k, NMS và postprocessing.
- Cách biểu diễn output rỗng hoặc lỗi.

Không so sánh một bên là logits với bên kia là probabilities. Cũng không so sánh class index nếu hai artifact dùng mapping label khác nhau.

### 2.3. Dynamic shapes

Export có thể cố định shape theo example input nếu không khai báo dynamic dimensions. Kiểm tra ít nhất:

- Batch size nhỏ nhất, thường là 1.
- Batch size thường gặp.
- Batch size lớn nhất được hỗ trợ.
- Image resolutions hoặc sequence lengths biên.
- Trường hợp padding và mask khác nhau.

Với ONNX hoặc TensorRT, dynamic shapes có thể cần symbolic dimensions hoặc optimization profiles. Runtime có thể chấp nhận shape trong profile nhưng lỗi hoặc chọn kernel khác ở shape ngoài profile.

## 3. Chuẩn tham chiếu trước khi export

### 3.1. Cố định checkpoint

Dùng một checkpoint cụ thể và ghi hash/version. Không tiếp tục huấn luyện hoặc cập nhật weights giữa lúc tạo reference output và lúc kiểm tra artifact. Nếu model có buffers như BatchNorm running statistics, cần giữ nguyên chúng.

### 3.2. Evaluation mode

Trước khi tạo reference output:

```python
model.eval()

with torch.inference_mode():
    reference_output = model(inputs)
```

`model.eval()` chuyển các layer như Dropout và BatchNorm sang hành vi inference. `torch.inference_mode()` tắt autograd bookkeeping trong vùng thực thi. Hai thao tác có mục đích khác nhau.

Nếu một lần chạy dùng training mode còn lần kia dùng evaluation mode, Dropout hoặc BatchNorm có thể tạo sai khác lớn. Không dùng output trong training mode làm chuẩn parity cho inference.

### 3.3. Cố định dữ liệu kiểm tra

Tạo một bộ input cố định gồm:

- Input ngẫu nhiên với seed được lưu.
- Một số sample đại diện từ validation/test set.
- Input ở biên hợp lệ: giá trị nhỏ/lớn, sequence ngắn/dài.
- Input có padding, mask hoặc optional fields.
- Input có cấu trúc dễ phát hiện lỗi preprocessing.

Lưu sample IDs hoặc tensor inputs đã chuẩn hóa để hai runtime nhận đúng cùng dữ liệu. Nếu augmentation ngẫu nhiên còn hoạt động, hai pipeline có thể nhận input khác nhau dù cùng sample ID.

## 4. Những thay đổi có thể xảy ra khi export

### 4.1. Graph transformation

Exporter có thể thực hiện:

- Trace hoặc capture graph từ example inputs.
- Decompose module thành các primitive operators.
- Constant folding và loại bỏ nhánh không dùng.
- Fuse operators hoặc thay đổi thứ tự phép toán.
- Chuyển layout hoặc chèn transpose/cast.
- Thay một operator bằng implementation tương đương trong target format.

Các transformation này có thể giữ nguyên semantics toán học nhưng tạo rounding khác do thứ tự tính toán.

### 4.2. Dynamic control flow và shape assumptions

Nếu model có nhánh phụ thuộc dữ liệu, vòng lặp, shape-dependent logic hoặc custom Python code, exporter có thể không giữ nguyên hành vi cho mọi input. Một graph export thành công trên một example không chứng minh graph hoạt động đúng trên mọi shape.

Kiểm tra các nhánh, sequence lengths và batch sizes được hỗ trợ. Với dynamic shapes, kiểm tra cả shape boundary và profile của runtime.

### 4.3. Operator và opset compatibility

Một operator có thể có semantics hoặc giới hạn khác giữa framework và target runtime. Kiểm tra:

- Operator có được runtime hỗ trợ không?
- Opset/version có tương thích không?
- Padding, rounding, broadcasting và reduction semantics có giống nhau không?
- Custom operators/plugins có được nạp đúng không?
- Có operator nào âm thầm fallback về CPU không?

Nếu runtime không hỗ trợ operator, exporter có thể phân rã graph hoặc yêu cầu custom plugin. Cần xác minh output và vị trí thực thi sau conversion.

### 4.4. Ví dụ export sang ONNX

Ví dụ minh họa với PyTorch exporter có hỗ trợ dynamo:

```python
import torch

model.eval()
example_input = torch.randn(1, 3, 224, 224)

torch.onnx.export(
    model,
    (example_input,),
    "model.onnx",
    input_names=["images"],
    output_names=["logits"],
    opset_version=18,
    dynamo=True,
)
```

API và opset cần tương thích với phiên bản PyTorch, ONNX và runtime đang dùng. Với dynamic shapes, cần khai báo shape constraints/dynamic dimensions theo API exporter của phiên bản cụ thể; example trên chỉ minh họa export cho shape đầu vào cố định.

Có thể dùng `torch.export.export(model, (example_input,))` để tạo ExportedProgram trong hệ sinh thái PyTorch. Artifact này và ONNX là các định dạng khác nhau, có công cụ runtime và quy trình validation riêng.

## 5. Runtime và phần cứng có thể làm thay đổi số học

### 5.1. Floating-point arithmetic

Floating-point có độ chính xác hữu hạn. Thứ tự cộng, reduction, fusion và accumulator precision có thể làm kết quả khác nhau ở những chữ số cuối. Hai graph tương đương về mặt đại số không nhất thiết tạo output bitwise giống nhau.

### 5.2. Precision modes

Các cấu hình thường gặp:

- FP32: baseline so sánh phổ biến.
- TF32: có thể tăng tốc một số phép toán trên GPU hỗ trợ, với mantissa precision thấp hơn FP32 đầy đủ.
- FP16: giảm memory và tăng throughput trên phần cứng phù hợp, nhưng exponent range hẹp hơn.
- BF16: exponent range rộng hơn FP16 nhưng mantissa ngắn hơn.
- INT8/INT4: quantization tạo sai khác có chủ đích so với floating-point reference.

Khi đổi runtime và precision cùng lúc, khó xác định nguyên nhân sai khác. Trước tiên so cùng precision, sau đó bật TF32/AMP/quantization từng bước.

### 5.3. Kernel fusion và hardware-specific kernels

TensorRT, ONNX Runtime Execution Providers hoặc compiler có thể chọn kernel khác theo GPU, shape và version. Fusion có thể thay đổi rounding; kernel fallback có thể tạo performance regression hoặc khác biệt số học.

Ghi rõ runtime version, provider, GPU model, driver, CUDA/cuDNN version và precision policy. Một kết quả parity trên CPU provider không tự bảo đảm parity trên GPU provider.

## 6. Tolerance: absolute và relative error

### 6.1. Công thức so sánh phần tử

Một phần tử output được coi là nằm trong tolerance nếu:

\[
|y_{\mathrm{candidate}}-y_{\mathrm{reference}}|
\le
\mathrm{atol}+
\mathrm{rtol}|y_{\mathrm{reference}}|.
\]

Trong đó:

- `atol`: absolute tolerance, hữu ích khi reference gần 0.
- `rtol`: relative tolerance, cho phép sai số tỷ lệ theo độ lớn reference.

Không có một cặp tolerance phù hợp cho mọi model. Cần chọn dựa trên dtype, operator, output scale và yêu cầu của tác vụ.

### 6.2. Metrics bổ sung

Có thể báo:

\[
E_{\max}=\max_i|y_i-\hat y_i|
\]

\[
\mathrm{MAE}=\frac{1}{N}\sum_i|y_i-\hat y_i|
\]

\[
\mathrm{RMSE}=
\sqrt{\frac{1}{N}\sum_i(y_i-\hat y_i)^2}.
\]

Cosine similarity đo hướng của hai vector output:

\[
\mathrm{cos}(y,\hat y)=
\frac{y^\top\hat y}{\|y\|_2\|\hat y\|_2}.
\]

Relative error cần cẩn thận khi reference gần zero; mẫu số quá nhỏ có thể làm metric tăng rất lớn dù absolute error nhỏ. Có thể báo max absolute error, RMSE, cosine similarity và tolerance pass rate cùng nhau.

### 6.3. Chọn tolerance theo mục tiêu

- Với cùng graph, cùng hardware và FP32, tolerance có thể chặt hơn.
- Khi đổi kernel hoặc execution provider, cần đo sai số thực tế trước khi đặt ngưỡng.
- Với FP16/BF16, tolerance thường rộng hơn FP32.
- Với quantization, ngoài tensor error phải đánh giá task metrics trên validation set.
- Với output có ngưỡng quyết định, cần kiểm tra các sample có score gần threshold hoặc class margin nhỏ.

Không tăng tolerance chỉ để làm test pass. Ngưỡng phải được đặt trước, gắn với rủi ro tác vụ và được giải thích.

## 7. Harness so sánh PyTorch với ONNX Runtime

### 7.1. Chạy cùng input và so sánh logits

Ví dụ dưới đây dùng CPU Execution Provider để minh họa parity cơ bản:

```python
import onnxruntime as ort
import torch

model = model.cpu()
model.eval()
inputs = torch.randn(4, 3, 224, 224)

with torch.inference_mode():
    reference = model(inputs).detach().cpu()

session = ort.InferenceSession(
    "model.onnx",
    providers=["CPUExecutionProvider"],
)
input_name = session.get_inputs()[0].name
candidate_array = session.run(
    None,
    {input_name: inputs.cpu().numpy()},
)[0]
candidate = torch.from_numpy(candidate_array)

torch.testing.assert_close(
    candidate,
    reference,
    rtol=1e-3,
    atol=1e-4,
)
```

Đoạn code giả định model trả một tensor logits và ONNX graph có một output tensor tương ứng. Với model nhiều outputs, cần so từng output theo tên/ý nghĩa. Tolerance trong ví dụ chỉ là giá trị khởi đầu để minh họa, không phải ngưỡng chuẩn cho mọi mô hình.

### 7.2. Báo cáo sai số thay vì chỉ pass/fail

```python
import torch

def compare_tensors(reference, candidate, eps=1e-12):
    if reference.shape != candidate.shape:
        raise ValueError("Output shapes do not match")

    reference = reference.detach().to(torch.float64).reshape(-1)
    candidate = candidate.detach().to(torch.float64).reshape(-1)

    difference = candidate - reference
    absolute = difference.abs()
    denominator = reference.abs().clamp_min(eps)
    relative = absolute / denominator

    cosine = torch.nn.functional.cosine_similarity(
        reference.unsqueeze(0),
        candidate.unsqueeze(0),
        dim=1,
        eps=eps,
    ).item()

    return {
        "max_abs_error": absolute.max().item(),
        "mean_abs_error": absolute.mean().item(),
        "rmse": difference.square().mean().sqrt().item(),
        "max_relative_error": relative.max().item(),
        "cosine_similarity": cosine,
    }
```

Relative error gần zero có thể không ổn định; hãy đọc nó cùng absolute error và không dùng max relative error đơn lẻ để kết luận.

### 7.3. Kiểm tra prediction agreement

Với classifier:

```python
reference_top1 = reference.argmax(dim=-1)
candidate_top1 = candidate.argmax(dim=-1)

top1_agreement = (
    reference_top1 == candidate_top1
).float().mean().item()

print("Top-1 agreement:", top1_agreement)
```

Top-1 agreement bổ sung thông tin về quyết định cuối cùng. Nó không thay thế so sánh logits vì score có thể lệch đáng kể mà top-1 vẫn trùng.

## 8. Kiểm tra nhiều loại input và shape

### 8.1. Smoke tests

Bắt đầu với một batch nhỏ để xác nhận artifact load được, input names/shapes đúng và runtime trả output đúng cấu trúc. Smoke test chỉ kiểm tra đường chạy cơ bản.

### 8.2. Representative tests

Dùng sample thật từ validation/test set để kiểm tra phân phối dữ liệu đại diện. So sánh cả output tensor và task predictions.

### 8.3. Boundary tests

Kiểm tra:

- Batch size nhỏ nhất và lớn nhất.
- Image resolution hoặc sequence length nhỏ/lớn hợp lệ.
- Padding, masks và empty inputs nếu API cho phép.
- Giá trị gần min/max của input domain.
- NaN/Inf nếu cần xác định policy xử lý.
- Request có optional fields và các nhánh logic khác nhau.

### 8.4. Dynamic shape tests

Nếu runtime hỗ trợ dynamic shapes, tạo test cho từng profile/constraint. Không chỉ test example shape dùng khi export. Kiểm tra shape ở sát biên và xác nhận runtime không silently pad, truncate hoặc chuyển sang nhánh xử lý khác.

## 9. Kiểm tra preprocessing và postprocessing

### 9.1. Preprocessing parity

Đưa cùng raw input qua hai preprocessing pipelines và so sánh tensor sau tiền xử lý. Đây thường là cách nhanh nhất để phát hiện:

- RGB/BGR hoặc channel order.
- Resize/crop/interpolation.
- Mean/std normalization.
- Tokenizer version, vocabulary và special tokens.
- Padding/truncation và attention masks.
- Audio sample rate, resampling, windowing và normalization.

### 9.2. Postprocessing parity

So sánh output model trước postprocessing, sau đó mới so kết quả cuối. Kiểm tra class mapping, threshold, top-k, NMS, coordinate transforms, decoding và rounding.

Một output tensor có thể gần như giống nhau nhưng postprocessing threshold làm số detection khác. Vì vậy, cần test cả raw outputs và final API responses.

## 10. Quantization và calibration

Quantization cố ý thay đổi representation số học để giảm memory hoặc tăng tốc. Không nên yêu cầu bitwise equality với FP32 reference.

Quy trình cơ bản:

1. Chọn calibration dataset đại diện cho production distribution.
2. Tạo quantized artifact bằng cấu hình đã ghi.
3. So sánh output tensor với floating-point reference.
4. Đánh giá task metrics trên validation set.
5. Phân tích riêng các nhóm input và trường hợp có sai số lớn.
6. Đặt degradation budget được chấp nhận trước khi triển khai.

Với INT8/INT4, một số layer có thể nhạy hơn các layer khác. Nếu task metric giảm mạnh, kiểm tra calibration coverage, activation ranges, quantization granularity và operator/kernel support. Không chỉ nhìn average error vì một số outliers có thể gây lỗi nghiêm trọng.

## 11. Tìm layer đầu tiên có sai khác

Nếu final output lệch, so sánh theo từng giai đoạn:

1. Raw input.
2. Preprocessed input.
3. Output của embedding/stem layer.
4. Intermediate blocks.
5. Final logits/embeddings.
6. Postprocessed response.

Với PyTorch, có thể dùng forward hooks để lưu intermediate outputs ở reference model. Với exported graph, có thể tạo debug artifact expose intermediate tensors nếu exporter/runtime hỗ trợ. Tìm layer đầu tiên có sai khác lớn giúp thu hẹp operator hoặc transformation gây lỗi.

Không nên lưu toàn bộ activation của model lớn trong production; bật debug trên một batch nhỏ và tắt sau khi điều tra.

## 12. Phân biệt output parity với performance parity

Một artifact có thể cho output tương đương nhưng latency hoặc memory khác đáng kể. Sau khi parity đạt, benchmark riêng:

- Model load/cold-start time.
- Warmup và steady-state latency.
- p50/p95/p99 dưới tải đại diện.
- Throughput theo batch/concurrency.
- Peak RAM/VRAM.
- CPU/GPU utilization và fallback operators.

Không tối ưu performance trước khi có baseline correctness. Nếu một optimization thay đổi precision hoặc graph, chạy lại parity suite.

## 13. Quản lý phiên bản và regression tests

Mỗi lần thay exporter, runtime, provider, driver, CUDA/cuDNN, opset hoặc precision policy đều có thể làm output thay đổi. Lưu:

- Source checkpoint hash.
- Exporter/framework version và export arguments.
- Artifact hash và opset/version.
- Runtime version, execution provider và hardware.
- Precision/quantization configuration.
- Input contract và preprocessing version.
- Tolerance, metrics và validation dataset version.
- Output comparison report và các failing sample IDs.

Đưa parity tests vào CI hoặc release gate. Khi nâng runtime, chạy lại cùng test corpus và so sánh report với baseline đã duyệt. Không thay tolerance tự động để che regression.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra artifact load được | Graph chạy nhưng output có thể sai | So sánh outputs trên bộ input cố định |
| So sánh input khác preprocessing | Không cô lập được export/runtime | Khóa raw inputs và kiểm tra preprocessed tensors |
| Dùng training mode làm reference | Dropout/BatchNorm tạo sai khác | Dùng cùng checkpoint và eval mode |
| Chỉ so top-1 | Bỏ sót logits drift | So raw outputs, error metrics và decisions |
| Chọn tolerance tùy tiện | Test quá lỏng hoặc fail giả | Đặt tolerance theo dtype, task và risk |
| So FP32 với INT8 rồi yêu cầu bitwise match | Kỳ vọng không phù hợp | Dùng numerical và task-level degradation budgets |
| Chỉ test example shape | Lỗi ở dynamic shapes | Test min/typical/max shapes và profiles |
| Không kiểm tra output names/order | Gán nhầm output | So contract theo tên, shape và semantics |
| Bỏ qua postprocessing | API response khác dù logits gần nhau | Test cả raw tensor và final response |
| Runtime âm thầm fallback CPU | Latency tăng bất thường | Kiểm tra provider/kernel placement |
| Không ghi runtime/hardware version | Không tái lập được kết quả | Lưu đầy đủ environment metadata |
| Nới tolerance sau khi test fail | Che giấu regression | Điều tra first divergence và phê duyệt ngưỡng có căn cứ |

## 15. Quy trình kiểm tra tương đương đầu ra

1. **Khóa reference:** checkpoint, model mode, preprocessing và output contract.
2. **Tạo test corpus:** random, representative, boundary và dynamic-shape inputs.
3. **Tạo reference outputs:** chạy framework gốc trong eval/inference mode.
4. **Export artifact:** ghi exporter version, opset, dynamic shapes và cấu hình precision.
5. **Kiểm tra artifact:** load model, input/output names, shapes, dtypes và provider.
6. **Chạy parity harness:** feed cùng tensor và thu candidate outputs.
7. **Tính numerical metrics:** max absolute, MAE/RMSE, relative error và cosine similarity.
8. **Kiểm tra decisions:** top-k, threshold, decoded output và task metrics.
9. **Tìm sai khác:** so preprocessing và intermediate outputs để xác định first divergence.
10. **Kiểm tra shape/edge cases:** batch, resolution, sequence length và input boundaries.
11. **Benchmark riêng:** latency, throughput, memory và cold start sau khi correctness đạt.
12. **Lưu release evidence:** hashes, versions, tolerance, report và failing samples.

## 16. Bài tập tự luyện

**Câu 1 — Equivalence.** Phân biệt bitwise equality, numerical equivalence và task-level equivalence.

**Câu 2 — Input contract.** Nêu ít nhất năm thuộc tính input cần khóa khi so sánh framework gốc với runtime.

**Câu 3 — Tolerance.** Viết điều kiện absolute/relative tolerance và giải thích vai trò của atol, rtol.

**Câu 4 — Metrics.** Vì sao cần so sánh logits ngoài top-1 agreement?

**Câu 5 — Export.** Kể ba transformation hoặc giả định khi export có thể làm output thay đổi.

**Câu 6 — Dynamic shapes.** Vì sao chỉ test example input dùng khi export là chưa đủ?

**Câu 7 — Quantization.** Vì sao không yêu cầu INT8 output giống bitwise với FP32 reference? Cần kiểm tra thêm điều gì?

**Câu 8 — Debugging.** Nếu final outputs lệch, hãy nêu thứ tự các tensor/giai đoạn nên so sánh để tìm first divergence.

**Câu 9 — Runtime.** Kể bốn thông tin môi trường cần lưu để tái lập parity test.

**Câu 10 — Release gate.** Đề xuất các điều kiện tối thiểu trước khi chấp nhận một artifact export mới.

### Đáp án tự đối chiếu

1. Bitwise equality yêu cầu cùng bit pattern; numerical equivalence cho phép sai số trong tolerance; task-level equivalence yêu cầu chất lượng tác vụ nằm trong degradation budget.
2. Tên/thứ tự input, shape/dynamic dimensions, dtype, layout, value range, normalization, tokenizer/padding/mask và preprocessing version.
3. \(|y-\hat y|\le atol+rtol|y|\). atol kiểm soát sai số tuyệt đối gần zero; rtol cho phép sai số theo tỷ lệ độ lớn reference.
4. Top-1 có thể giống dù logits drift lớn; logits giúp đo numerical parity và phát hiện class margin bị thu hẹp.
5. Operator decomposition/fusion, constant folding, dynamic shape assumptions, layout conversion, precision changes hoặc unsupported-op fallback.
6. Runtime có thể xử lý sai batch/sequence/resolution khác, hoặc dynamic profile không bao phủ shape production.
7. Quantization thay đổi precision có chủ đích. Cần kiểm tra numerical error, task metrics, calibration coverage và outlier samples.
8. Raw input, preprocessed input, intermediate layer outputs, final logits/embeddings và postprocessed response.
9. Framework/exporter version, opset/artifact hash, runtime/provider version, hardware/driver/CUDA và precision configuration.
10. Input/output contract pass, numerical tolerance pass, task metrics trong degradation budget, dynamic/edge tests pass, không có lỗi provider/fallback ngoài dự kiến và có benchmark/resource report.

## Ghi nhớ

- Export thành công không đồng nghĩa output tương đương.
- Khóa checkpoint, model eval mode, input/output contract và preprocessing trước khi so sánh.
- Phân biệt bitwise, numerical, decision, task-level và operational equivalence.
- Dùng absolute/relative tolerance cùng max error, RMSE, cosine similarity và prediction agreement.
- So logits hoặc raw outputs trước postprocessing; kiểm tra final API response sau đó.
- Runtime, hardware, precision, kernel fusion, opset và dynamic shapes đều có thể tạo sai khác.
- Quantization cần numerical checks và task-level degradation budget, không yêu cầu bitwise equality.
- Tìm first divergence theo từng stage/layer để khoanh vùng lỗi.
- Chạy parity tests trước performance benchmark và chạy lại khi thay runtime/exporter.
- Lưu checkpoint/artifact hashes, versions, inputs, tolerance và report làm release evidence.

Kiểm tra tương đương đầu ra là bước bắt buộc khi đưa mô hình từ môi trường phát triển sang runtime triển khai hoặc khi nâng cấp backend. Một quy trình tốt khóa input/output semantics, so sánh numerical outputs với tolerance có căn cứ, kiểm tra task metrics và lưu lại cấu hình thực nghiệm. Trong **AI_DEEP_LEARNING**, chỉ chấp nhận artifact mới khi cả tính đúng đắn của prediction và các giới hạn vận hành đều được xác minh trên workload đại diện.
