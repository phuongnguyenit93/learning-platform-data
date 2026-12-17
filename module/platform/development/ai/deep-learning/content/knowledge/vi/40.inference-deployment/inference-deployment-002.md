# Xuất mô hình sang định dạng thực thi phù hợp như ONNX

Một mô hình đã huấn luyện trong PyTorch thường gắn với Python, kiến trúc code, phiên bản thư viện và môi trường training. Khi triển khai, hệ thống có thể cần chạy bằng một runtime nhẹ hơn, dùng accelerator khác, tích hợp vào service viết bằng ngôn ngữ khác hoặc thực thi trên thiết bị biên. Xuất mô hình sang một định dạng trao đổi như **ONNX (Open Neural Network Exchange)** giúp tách biểu diễn tính toán khỏi phần lớn code huấn luyện và mở ra nhiều lựa chọn runtime.

Tuy nhiên, export không đơn giản là lưu weights thành một file. Quá trình này cần chuyển forward computation thành graph mà định dạng và runtime đích hiểu được; xác định input/output contract; xử lý shape động, opset và operator compatibility; sau đó xác minh rằng kết quả thực thi vẫn tương đương mô hình gốc. Một file ONNX hợp lệ về cấu trúc vẫn có thể cho kết quả sai, thiếu operator mà execution provider không hỗ trợ hoặc chạy chậm hơn PyTorch.

Bài học này xây dựng quy trình từ checkpoint PyTorch đến artifact triển khai: chuẩn bị model ở inference mode, export bằng ONNX exporter hiện đại, kiểm tra graph, chạy bằng ONNX Runtime, đo numerical parity và benchmark trên phần cứng đích. Bài cũng trình bày dynamic shapes, external data, custom operators, graph optimization, quantization và cách đóng gói preprocessing/postprocessing để artifact có thể vận hành và tái lập.

Bài học thuộc chương **Triển khai suy luận** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Export chỉ là một bước trong deployment pipeline. Artifact chỉ sẵn sàng khi graph được kiểm tra, runtime đích nạp được, output đạt parity trong tolerance đã định, quality được đánh giá trên tập đại diện và latency/memory đáp ứng yêu cầu triển khai.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của định dạng trao đổi mô hình và ONNX.
2. Phân biệt checkpoint, model graph, runtime và execution provider.
3. Chuẩn bị model PyTorch ở chế độ inference trước khi export.
4. Dùng torch.onnx.export với exporter dựa trên torch.export (dynamo=True).
5. Chọn opset phù hợp với PyTorch exporter và runtime đích.
6. Khai báo dynamic batch/sequence dimensions và hiểu shape constraints.
7. Kiểm tra graph bằng ONNX checker và shape inference.
8. Chạy model bằng ONNX Runtime CPU/CUDA execution providers.
9. Đánh giá numerical parity và task-level quality sau export.
10. Xử lý unsupported operators, control flow và custom operators.
11. Quản lý external tensor data cho model lớn.
12. Phân biệt export với graph optimization, quantization và compilation.
13. Benchmark latency, throughput và memory trên runtime đích.
14. Đóng gói model cùng preprocessing, tokenizer, labels và metadata.
15. Thiết kế versioning, validation và rollback cho model artifacts.

## 2. Vì sao cần xuất mô hình?

Một model PyTorch có thể chạy tốt trong notebook nhưng không phù hợp trực tiếp với production. Những lý do thường gặp:

- Production service không muốn phụ thuộc toàn bộ Python training stack;
- Runtime đích hỗ trợ CPU, GPU, NPU hoặc accelerator khác;
- Cần triển khai trong C++, Java, C#, mobile hoặc edge application;
- Muốn tối ưu graph và kernel bằng runtime chuyên dụng;
- Cần chuẩn hóa artifact giữa nhiều framework;
- Muốn tách vòng đời training khỏi vòng đời serving;
- Cần lưu trữ và kiểm thử model độc lập với source code training.

ONNX cung cấp một biểu diễn graph và schema operator chung. Các runtime khác nhau có thể nạp graph đó và ánh xạ operators sang kernels phù hợp. Tính di động không tuyệt đối: runtime vẫn phải hỗ trợ opset, operators, data types, layouts và custom operations mà graph sử dụng.

## 3. Các thành phần của một inference artifact

Một deployment package thường gồm nhiều thành phần hơn file model:

| Thành phần | Nội dung |
|---|---|
| Model graph | Cấu trúc tính toán, input/output, weights |
| Runtime | ONNX Runtime hoặc engine khác thực thi graph |
| Execution provider | Backend CPU, CUDA, TensorRT, OpenVINO... |
| Preprocessing | Resize, normalization, tokenization, resampling |
| Postprocessing | Softmax, decoding, NMS, thresholding, inverse transform |
| Labels/schema | Class names, feature order, units, output semantics |
| Metadata | Version, opset, input shapes, training provenance |
| Validation assets | Golden inputs/outputs, parity tolerances, test cases |

Nếu chỉ export graph mà quên tokenizer, normalization hoặc thứ tự feature, model có thể chạy nhưng dự đoán sai. Artifact phải mô tả đầy đủ hợp đồng input/output của hệ thống.

## 4. Checkpoint, graph và runtime khác nhau thế nào?

### 4.1. Checkpoint

Checkpoint thường lưu state_dict, optimizer state, epoch, scheduler và metadata training. Nó cần code kiến trúc tương thích để tái tạo model.

### 4.2. Inference graph

ONNX graph mô tả các operations và edges của forward computation, thường kèm trained weights. Nó không nhất thiết chứa training loop, optimizer hay toàn bộ logic Python xung quanh model.

### 4.3. Runtime

Runtime đọc graph, tối ưu và thực thi operations. ONNX Runtime là một lựa chọn phổ biến; các runtime khác có thể hỗ trợ ONNX với phạm vi operator và backend riêng.

### 4.4. Execution provider

Execution provider ánh xạ một phần hoặc toàn bộ graph sang backend cụ thể. Ví dụ, ONNX Runtime có thể dùng CPUExecutionProvider hoặc CUDAExecutionProvider. Một số nodes có thể chạy trên provider khác nếu provider ưu tiên không hỗ trợ operator tương ứng.

### 4.5. Export không phải compile cho mọi phần cứng

ONNX là định dạng trao đổi. Một runtime có thể tiếp tục tối ưu/compile graph cho thiết bị. TensorRT engine, OpenVINO IR hoặc các artifact chuyên biệt có thể là bước sau ONNX, tùy deployment stack.

## 5. ONNX graph và opset

### 5.1. Graph representation

ONNX graph biểu diễn computation dưới dạng nodes, tensors và edges. Mỗi node tham chiếu một operator thuộc domain/opset tương ứng.

### 5.2. Opset

Opset version xác định schema và semantics của các operators. Exporter có thể cần một opset nhất định cho operator đang dùng; runtime đích cũng phải hỗ trợ opset đó.

### 5.3. Opset không phải IR version

ONNX model có IR version và imported operator-set versions. Hai thông tin này khác nhau. Runtime compatibility cần xem cả model format và opset domains.

### 5.4. Chọn opset

Chọn opset được exporter hỗ trợ và target runtime đã xác nhận. Không chọn số lớn nhất một cách máy móc: opset mới có thể bổ sung operators/semantics mà runtime cũ chưa hỗ trợ. Ngược lại, opset quá cũ có thể không biểu diễn được graph mong muốn.

### 5.5. Pin version

Ghi lại PyTorch version, ONNX package version, exporter mode, opset version và ONNX Runtime version. Khi nâng một trong các thành phần này, chạy lại export/parity suite.

## 6. Chuẩn bị PyTorch model trước khi export

### 6.1. Chọn inference model

Tạo model đúng architecture, load trained weights và chuyển sang evaluation mode:

~~~python
import torch

model = MyModel(...)
checkpoint = torch.load(
    "checkpoint.pt",
    map_location="cpu",
    weights_only=True,
)
model.load_state_dict(checkpoint["model_state_dict"])
model.eval()
~~~

Cấu trúc checkpoint thực tế có thể khác. Nếu file chỉ chứa state_dict, truyền trực tiếp vào load_state_dict. Chỉ load checkpoint từ nguồn tin cậy và dùng đúng kiến trúc/config đã huấn luyện.

### 6.2. eval() và inference mode

model.eval() đổi behavior của modules như Dropout và BatchNorm sang inference behavior. torch.inference_mode() tắt autograd trong lúc chạy kiểm tra; nó không thay thế model.eval().

### 6.3. Loại bỏ training-only behavior

Không export optimizer, loss, gradient hooks hoặc logging. Nếu forward phụ thuộc self.training, kiểm tra cả nhánh inference được chọn.

### 6.4. Input example đại diện

Example inputs dùng để capture/trace graph và kiểm tra shape. Chọn shape thực tế, dtype đúng, device phù hợp và giá trị hợp lệ. Example input không phải tập kiểm thử đầy đủ.

### 6.5. Tách preprocessing/postprocessing

Nếu preprocessing nằm ngoài model, ghi rõ và kiểm thử độc lập. Nếu muốn đóng gói preprocessing vào graph, chỉ làm khi các operations được exporter/runtime hỗ trợ và có lý do vận hành rõ ràng.

## 7. Export bằng ONNX exporter hiện đại của PyTorch

PyTorch có exporter dựa trên torch.export. Trong các phiên bản hiện đại, có thể yêu cầu exporter này bằng dynamo=True. Nó cố gắng capture computation thành graph với shape constraints, sau đó chuyển graph sang ONNX.

Ví dụ dưới đây giả định model nhận tham số images có shape (B, 3, H, W) và trả về logits. Opset 18 chỉ là giá trị ví dụ; chọn theo compatibility matrix của runtime mục tiêu.

~~~python
from pathlib import Path
import torch

def export_classifier_to_onnx(model, example_images, output_path):
    model.eval()

    # Dynamic batch dimension; height/width remain fixed in this example.
    dynamic_shapes = {
        "images": {
            0: torch.export.Dim("batch", min=1, max=32),
        }
    }

    onnx_program = torch.onnx.export(
        model,
        (example_images,),
        f=str(output_path),
        input_names=["images"],
        output_names=["logits"],
        opset_version=18,
        dynamo=True,
        dynamic_shapes=dynamic_shapes,
    )

    return onnx_program
~~~

dynamic_shapes dùng tên tham số trong chữ ký forward của model. input_names đặt tên tensor trong ONNX graph. Với model có nhiều inputs, khai báo shape cho từng input và đảm bảo dimensions dùng chung có cùng symbolic dimension khi cần ràng buộc bằng nhau.

### 7.1. Lưu qua ONNXProgram

Ở một số phiên bản API, exporter trả về ONNXProgram. Có thể lưu artifact từ object này bằng onnx_program.save(path) nếu không truyền trực tiếp f. Hãy theo tài liệu của phiên bản PyTorch đã pin vì chữ ký và behavior exporter có thể thay đổi.

### 7.2. Diagnostic report

Exporter hiện đại có thể tạo report/diagnostics để giải thích capture hoặc conversion failures. Khi export thất bại, đọc report và xác định node/operator gây lỗi; không nên chuyển sang legacy exporter ngay mà chưa hiểu nguyên nhân.

### 7.3. Legacy exporter

dynamo=False chọn exporter cũ dựa trên tracing/script behavior. Nó vẫn có thể hữu ích cho một số model hoặc môi trường legacy, nhưng không nên trộn dynamic_shapes với dynamic_axes một cách tùy tiện. dynamic_axes thuộc workflow legacy; dynamic_shapes là cách khai báo shapes cho dynamo exporter.

## 8. Dynamic shapes và shape constraints

### 8.1. Static shape

Static shape cố định dimensions như batch=1, height=224, width=224. Static shapes có thể giúp backend tối ưu tốt hơn và đơn giản hóa graph, nhưng giới hạn workload.

### 8.2. Dynamic batch

Dynamic batch cho phép runtime nhận nhiều batch sizes mà không cần export một file cho mỗi batch. Đây là lựa chọn phổ biến khi serving cần batch 1 đến N.

### 8.3. Dynamic sequence length

Transformer/NLP thường cần batch và sequence length thay đổi. Ví dụ, input_ids và attention_mask có shape (B, L). Hai inputs phải có cùng B và L; khai báo symbolic dimensions nhất quán.

### 8.4. Dynamic image dimensions

Có thể khai báo height/width động nếu architecture, preprocessing và operators hỗ trợ. Một số model yêu cầu resolution cố định, divisibility constraints hoặc feature dimensions tương thích; không tự động đánh dấu mọi dimension dynamic.

### 8.5. Shape constraints

torch.export có thể suy ra hoặc yêu cầu ràng buộc dimensions. Ví dụ, một dimension phải chia hết cho patch size hoặc sequence length nằm trong khoảng. Nếu runtime nhận shape ngoài constraints, model có thể fail hoặc cho behavior không được hỗ trợ.

### 8.6. Shape bucketing

Nếu dynamic shapes làm backend khó tối ưu hoặc tạo nhiều execution profiles, có thể bucket input thành một số kích thước chuẩn (ví dụ sequence lengths 128/256/512). Bucketing tăng padding/compute nhưng giảm shape variability.

## 9. Ví dụ export model có hai inputs động

Một text model có thể nhận input_ids và attention_mask. Giả sử forward có chữ ký forward(input_ids, attention_mask):

~~~python
import torch

batch_dim = torch.export.Dim("batch", min=1, max=64)
sequence_dim = torch.export.Dim("sequence", min=8, max=512)

dynamic_shapes = {
    "input_ids": {
        0: batch_dim,
        1: sequence_dim,
    },
    "attention_mask": {
        0: batch_dim,
        1: sequence_dim,
    },
}

torch.onnx.export(
    text_model.eval(),
    (example_input_ids, example_attention_mask),
    f="text_model.onnx",
    input_names=["input_ids", "attention_mask"],
    output_names=["logits"],
    opset_version=18,
    dynamo=True,
    dynamic_shapes=dynamic_shapes,
)
~~~

Đây là minh họa cho model forward positional inputs. Nếu model dùng kwargs hoặc nested structures, biểu diễn args/kwargs và dynamic_shapes cần khớp chữ ký thực tế. Test ít nhất sequence ngắn, sequence dài, batch 1 và batch lớn trong giới hạn đã khai báo.

## 10. Unsupported operators và Python control flow

### 10.1. Operator không được hỗ trợ

Một PyTorch operator có thể không có mapping trực tiếp sang ONNX opset hoặc chưa được runtime backend hỗ trợ. Exporter thường báo lỗi hoặc chỉ ra node không chuyển đổi được.

### 10.2. Refactor model

Có thể thay operation bằng các tensor operations tương đương đã được hỗ trợ, tách preprocessing ra ngoài graph hoặc dùng một operator chuẩn khác. Sau refactor phải kiểm tra parity với model gốc.

### 10.3. Data-dependent Python branches

Nhánh Python phụ thuộc vào giá trị tensor, .item() hoặc vòng lặp có số lần lặp phụ thuộc dữ liệu có thể khó capture thành graph tổng quát. Có thể cần viết lại bằng tensor operations hoặc control-flow operators được exporter hỗ trợ.

### 10.4. Dynamic control flow

torch.export có cơ chế biểu diễn một số control-flow constructs, nhưng không phải mọi Python control flow đều tự động trở thành graph động. Kiểm tra operator support và shape constraints cho từng model.

### 10.5. Custom operators

Nếu không thể biểu diễn bằng ONNX standard operators, có thể cần custom operator/domain và implementation tương ứng trong runtime. Khi đó artifact không còn portable chỉ bằng một file ONNX: phải phân phối custom kernel/library, version và execution provider tương thích.

## 11. Kiểm tra ONNX graph

Sau export, kiểm tra graph độc lập với việc runtime có chạy được hay không.

~~~python
import onnx

def validate_onnx_graph(model_path):
    model_proto = onnx.load(str(model_path))
    onnx.checker.check_model(model_proto)

    inferred = onnx.shape_inference.infer_shapes(model_proto)
    onnx.checker.check_model(inferred)

    return {
        "ir_version": model_proto.ir_version,
        "opsets": [
            {
                "domain": item.domain,
                "version": item.version,
            }
            for item in model_proto.opset_import
        ],
        "inputs": [value.name for value in model_proto.graph.input],
        "outputs": [value.name for value in model_proto.graph.output],
        "node_count": len(model_proto.graph.node),
    }
~~~

### 11.1. Checker làm gì?

onnx.checker.check_model kiểm tra cấu trúc và một số quy tắc schema/graph. Nó không chứng minh graph tương đương PyTorch, không chứng minh runtime đích hỗ trợ mọi node và không đánh giá accuracy.

### 11.2. Shape inference

Shape inference bổ sung thông tin shape/type cho những node có thể suy ra. Một số custom/dynamic operations có thể không được suy luận đầy đủ. Không coi thiếu inferred shape là tự động sai graph.

### 11.3. Inspect inputs/outputs

Xác nhận input/output names, dtype, ranks, dimensions, symbolic names và output semantics. Đừng dựa vào tên mặc định do exporter sinh ra nếu serving code phụ thuộc tên cụ thể.

### 11.4. External tensor data

Model có weights lớn có thể được lưu với external data thay vì nhúng toàn bộ tensor vào protobuf chính. Khi phân phối, phải giữ file data phụ cùng vị trí tương đối hoặc cấu hình path chính xác. Không chỉ copy file .onnx rồi bỏ quên weights bên ngoài.

## 12. Chạy ONNX bằng ONNX Runtime

ONNX Runtime (ORT) nạp graph, áp dụng graph optimizations và phân phối nodes đến execution providers có sẵn.

~~~python
import numpy as np
import onnxruntime as ort

def create_ort_session(model_path, prefer_cuda=True):
    available = ort.get_available_providers()

    providers = []
    if prefer_cuda and "CUDAExecutionProvider" in available:
        providers.append("CUDAExecutionProvider")
    providers.append("CPUExecutionProvider")

    options = ort.SessionOptions()
    options.graph_optimization_level = (
        ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    )

    session = ort.InferenceSession(
        str(model_path),
        sess_options=options,
        providers=providers,
    )
    return session
~~~

### 12.1. Provider availability

Cài package ONNX Runtime phù hợp (CPU hoặc GPU) và kiểm tra get_available_providers(). Có CUDAExecutionProvider trong danh sách không đồng nghĩa mọi node sẽ chạy trên CUDA; unsupported nodes có thể được đặt trên CPU.

### 12.2. Provider order

Danh sách providers biểu thị thứ tự ưu tiên. Đưa CUDA lên trước CPU khi muốn GPU ưu tiên, nhưng cần kiểm tra provider assignment/performance để phát hiện fallback không mong muốn.

### 12.3. Session reuse

Tạo session thường có chi phí load/optimization. Production service nên tái sử dụng session thay vì tạo mới cho mỗi request, đồng thời quản lý lifecycle và concurrency phù hợp.

### 12.4. Input/output metadata

Dùng session.get_inputs() và session.get_outputs() để xem names, types và shapes. Serving code cần chuyển đúng dtype và tên input.

## 13. Numerical parity: so sánh PyTorch với ONNX Runtime

### 13.1. So sánh cùng input

Dùng cùng tensor values, cùng preprocessing, cùng model weights và cùng target output. Chạy PyTorch inference và ORT inference trên cùng batch.

~~~python
import numpy as np
import torch

@torch.inference_mode()
def compare_pytorch_and_onnx(
    model,
    example_inputs,
    ort_session,
    input_name="images",
    output_name="logits",
    rtol=1e-3,
    atol=1e-4,
):
    model.eval()

    pytorch_output = model(example_inputs)
    if isinstance(pytorch_output, (tuple, list)):
        pytorch_output = pytorch_output[0]

    input_array = example_inputs.detach().cpu().numpy()
    onnx_outputs = ort_session.run(
        [output_name],
        {input_name: input_array},
    )
    onnx_output = onnx_outputs[0]

    reference = pytorch_output.detach().cpu().numpy()

    np.testing.assert_allclose(
        reference,
        onnx_output,
        rtol=rtol,
        atol=atol,
    )

    difference = np.abs(reference - onnx_output)
    return {
        "max_absolute_error": float(difference.max()),
        "mean_absolute_error": float(difference.mean()),
        "pytorch_shape": list(reference.shape),
        "onnx_shape": list(onnx_output.shape),
    }
~~~

Tolerance trên chỉ là giá trị khởi đầu cho FP32 trong một số model; phải xác định theo dtype, operations, hardware và task. FP16/INT8 thường cần tolerance khác và đánh giá task-level metrics, không chỉ tensor allclose.

### 13.2. Absolute và relative error

Absolute error hữu ích khi output gần zero; relative error có thể rất lớn khi denominator gần zero. Có thể báo cả hai, dùng epsilon hợp lý và xem phân phối lỗi thay vì chỉ max.

### 13.3. Task-level parity

Với classification, kiểm tra top-1 agreement, accuracy, macro-F1 và calibration trên tập đại diện. Với detection, so boxes/scores sau matching; với segmentation, so masks/IoU; với regression, so MAE/RMSE. Numerical parity của logits không thay thế kiểm tra toàn pipeline.

### 13.4. Tập kiểm tra đa dạng

Dùng nhiều samples, class, input shapes, edge cases và giá trị gần decision boundaries. Một example input duy nhất chỉ chứng minh một trường hợp.

## 14. Kiểm thử dynamic shapes và edge cases

Nếu export batch dimension động, kiểm tra batch 1, batch trung bình và batch tối đa đã khai báo. Nếu sequence length động, kiểm tra min/max và nhiều bucket. Nếu spatial dimensions động, kiểm tra divisibility, padding và resolution boundaries.

Các edge cases thường cần kiểm tra:

- Batch size 1;
- Input ngắn/dài trong supported range;
- All-padding hoặc empty-like inputs nếu task cho phép;
- Mask chứa toàn zero hoặc boundary values;
- NaN/Inf policy nếu dữ liệu có thể chứa;
- Shape ngoài constraints phải fail rõ ràng;
- Batch cuối nhỏ hơn batch chuẩn.

Không ép model hỗ trợ input shape không hợp lệ chỉ để benchmark; contract cần ghi supported shapes.

## 15. Preprocessing và postprocessing contract

### 15.1. Image

Ghi color channel order (RGB/BGR), resize/interpolation, crop, pixel range, normalization mean/std và layout NCHW/NHWC.

### 15.2. Text

Ghi tokenizer name/version, vocabulary, special tokens, truncation, padding side, attention mask semantics và maximum sequence length.

### 15.3. Audio

Ghi sample rate, channel count, resampling, normalization, window/hop length, spectrogram parameters và feature layout.

### 15.4. Time series

Ghi thứ tự sensors/features, units, time zone, resampling, imputation, scaling statistics và forecast horizon.

### 15.5. Graph

Ghi node/edge ordering, feature schema, adjacency representation, self-loop policy, batching format và graph-level pooling.

### 15.6. Postprocessing

Ghi softmax/sigmoid, threshold, decoding, NMS, inverse resize/crop, label mapping và output units. Nếu postprocessing ở ngoài ONNX graph, version hóa code đó cùng model.

## 16. Graph optimization trong ONNX Runtime

### 16.1. Optimization levels

ORT có các mức graph optimization như basic, extended và layout/transform optimizations tùy phiên bản. Chọn mức phù hợp và đo lại trên target provider.

### 16.2. Constant folding

Các biểu thức chỉ phụ thuộc constants có thể được tính trước, giảm runtime work. Không phải mọi graph đều có thể fold mọi node.

### 16.3. Operator fusion

Một số pattern có thể được hợp nhất thành kernels hiệu quả hơn. Fusion phụ thuộc graph, opset, provider và runtime version.

### 16.4. Layout transformations

Runtime có thể chuyển layouts để phù hợp backend. Các conversions không cần thiết có thể tăng memory traffic; xem profiling nếu latency bất thường.

### 16.5. Offline optimization

Có thể tạo optimized model artifact khi cần startup nhanh hoặc tái sử dụng graph transformations. Ghi ORT version, provider, optimization settings và hardware assumptions; optimized artifact có thể phụ thuộc runtime/provider cụ thể.

## 17. Quantization và precision cho inference

### 17.1. FP32, FP16 và BF16

FP16/BF16 có thể giảm memory và tăng throughput trên phần cứng hỗ trợ. Một số operations vẫn chạy FP32 hoặc cần cast; kiểm tra numerical parity và latency thực tế.

### 17.2. Dynamic quantization

Dynamic quantization thường quantize weights trước và xử lý activation scale tại runtime cho các operator được hỗ trợ. Có thể phù hợp với một số linear-heavy models.

### 17.3. Static quantization

Static quantization dùng calibration data để ước lượng activation ranges. Calibration set cần đại diện deployment distribution và không được dùng test labels để điều chỉnh model.

### 17.4. Quantization-aware training

QAT mô phỏng quantization effects trong training/fine-tuning để model thích nghi. Đây là thay đổi training recipe; cần lưu checkpoint và validation protocol riêng.

### 17.5. Đánh giá quantized model

So sánh size, latency, throughput, memory, task metrics, class-wise errors và calibration. Quantization có thể làm thay đổi ranking gần ngưỡng quyết định dù mean error nhỏ.

### 17.6. Dynamic vs static choice

Chọn theo operator coverage, hardware support, model architecture và calibration data. Không giả định INT8 luôn nhanh hơn FP16/FP32 trên mọi thiết bị.

## 18. Custom operators và backend-specific compilation

### 18.1. Khi cần custom operator

Một model có fused operation, domain-specific kernel hoặc operation chưa có ONNX equivalent có thể cần custom operator. Đổi lại, deployment package phải chứa implementation và runtime registration.

### 18.2. Custom domain

Custom operators thường nằm trong domain riêng, có schema/version và kernel implementation. Phải version hóa domain và bảo đảm runtime đăng ký đúng operator.

### 18.3. Portability trade-off

Custom operator có thể tăng hiệu năng nhưng giảm khả năng chạy trên runtime khác. Nếu portability quan trọng, ưu tiên standard ONNX operators khi hiệu năng đáp ứng.

### 18.4. Backend compilation

Một số deployment stacks chuyển ONNX sang engine riêng như TensorRT hoặc OpenVINO. Engine có thể gắn với hardware, driver, precision profile và optimization settings cụ thể. Giữ ONNX làm interchange artifact nếu pipeline cần portability.

## 19. Benchmark ONNX Runtime

Đo sau warm-up, dùng cùng input shapes, batch sizes, providers, thread settings và hardware như baseline PyTorch. Tách session creation/load time khỏi steady-state inference.

~~~python
import time
import numpy as np

def benchmark_ort(
    session,
    input_name,
    input_array,
    output_name=None,
    warmup=20,
    iterations=100,
):
    for _ in range(warmup):
        session.run(
            None if output_name is None else [output_name],
            {input_name: input_array},
        )

    latencies_ms = []
    for _ in range(iterations):
        start = time.perf_counter()
        session.run(
            None if output_name is None else [output_name],
            {input_name: input_array},
        )
        latencies_ms.append((time.perf_counter() - start) * 1000.0)

    values = np.asarray(latencies_ms)
    return {
        "latency_p50_ms": float(np.percentile(values, 50)),
        "latency_p95_ms": float(np.percentile(values, 95)),
        "latency_p99_ms": float(np.percentile(values, 99)),
        "mean_latency_ms": float(values.mean()),
        "iterations": iterations,
        "batch_size": int(input_array.shape[0]),
    }
~~~

Đoạn benchmark này là latency của session.run trên input đã chuẩn bị trong host memory; nó chưa bao gồm network, request queue hoặc toàn bộ preprocessing. Với GPU provider, session API thường đồng bộ để trả outputs về host; benchmark service thực tế cần đo cả I/O binding/transfer policy nếu dùng. Throughput cần được đo riêng bằng workload/concurrency phù hợp.

## 20. Input/output binding và serving

### 20.1. I/O binding

Với GPU, mặc định ORT có thể copy input từ CPU sang GPU và output ngược về CPU. I/O binding cho phép bind buffers trên device để giảm copy khi pipeline đã giữ tensors trên GPU.

### 20.2. Buffer lifetime

Buffer phải còn sống trong suốt thời gian runtime sử dụng. Đồng bộ streams đúng cách; nếu tái sử dụng buffer quá sớm có thể tạo race hoặc dữ liệu sai.

### 20.3. Threading

ORT có intra-op và inter-op thread settings. Tăng threads có thể cải thiện CPU inference nhưng cũng có thể gây oversubscription khi nhiều sessions/processes chạy đồng thời.

### 20.4. Concurrency

Một session có thể được dùng đồng thời trong nhiều workloads theo khả năng runtime, nhưng cần kiểm tra memory, provider và serving design. Benchmark concurrency thực tế và tránh tạo session mới cho từng request.

### 20.5. Dynamic batching

Gom requests giúp tăng throughput nhưng tạo queue delay. Đo latency p95/p99 cùng throughput và đặt batching timeout theo SLA.

## 21. Đóng gói và version hóa model artifact

Một package có thể có cấu trúc:

~~~text
model-package/
  model.onnx
  model.onnx.data
  manifest.json
  labels.json
  preprocessing.json
  tokenizer/
  validation/
    golden_inputs/
    expected_outputs/
~~~

model.onnx.data chỉ cần khi exporter lưu weights ở external data. File manifest nên ghi:

- Model ID/version và task;
- Input/output names, dtype, shape constraints;
- ONNX IR/opset versions;
- PyTorch/exporter/ORT versions;
- Preprocessing/postprocessing version;
- Supported execution providers;
- Precision/quantization mode;
- Checkpoint/source commit hash;
- Validation metrics và tolerances;
- Build date và artifact hashes.

Không đưa secrets, private training data hoặc thông tin không cần thiết vào package.

## 22. Deployment validation và release gate

### 22.1. Structural gate

ONNX checker pass, external data paths đầy đủ, graph inputs/outputs đúng contract.

### 22.2. Runtime gate

Target runtime tạo session thành công trên đúng OS, architecture, provider và driver. Kiểm tra unsupported ops và provider fallback.

### 22.3. Numerical gate

PyTorch-vs-ORT parity trong tolerance đã định. Chạy nhiều shapes, batches và samples.

### 22.4. Quality gate

Đánh giá task metrics trên validation/test protocol phù hợp. Với quantization hoặc graph optimization, kiểm tra per-class/group degradation.

### 22.5. Performance gate

Latency percentiles, throughput, memory, startup time và concurrency phải đáp ứng SLA/budget.

### 22.6. Rollback

Giữ artifact version trước, manifest, runtime config và golden test set. Nếu release mới vi phạm quality/performance gate, rollback về version đã được kiểm chứng.

## 23. Troubleshooting lỗi export và runtime

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Export báo unsupported operator | Chưa có ONNX mapping hoặc exporter limitation | Đọc diagnostics, refactor hoặc custom op |
| Dynamic shape constraint error | Example shapes không đủ/không nhất quán | Khai báo Dim, kiểm tra constraints và examples |
| Runtime không load model | Opset/IR/operator không tương thích | Kiểm tra ORT version và supported opsets |
| CUDA provider không xuất hiện | Cài package/runtime/driver không phù hợp | Kiểm tra available providers và CUDA stack |
| CUDA provider vẫn chạy CPU nodes | Provider không hỗ trợ một số nodes | Xem assignment/logs, tối ưu graph hoặc backend |
| PyTorch và ORT outputs khác nhau | Dtype, preprocessing, ops semantics hoặc unsupported behavior | So từng node/shape, tolerance và input contract |
| Chỉ sai ở batch/sequence lớn | Dynamic shape hoặc padding/mask issue | Test shape boundaries và symbolic constraints |
| Model file nhỏ bất thường | Weights external hoặc export thiếu parameters | Kiểm tra external data và graph initializers |
| Latency ORT chậm hơn PyTorch | Threading, provider fallback, copies, graph pattern | Profile runtime và đo cùng điều kiện |
| Quantized quality giảm | Calibration mismatch hoặc sensitive layers | Kiểm tra calibration, mixed precision/QAT |

## 24. Ví dụ pipeline export và kiểm chứng hoàn chỉnh

Đoạn sau ghép các bước chính cho một classifier ảnh. Nó giả định model và example input đã được tạo với shape/dtype đúng.

~~~python
from pathlib import Path
import torch
import onnx
import onnxruntime as ort
import numpy as np

artifact_dir = Path("artifacts/image_classifier")
artifact_dir.mkdir(parents=True, exist_ok=True)
onnx_path = artifact_dir / "model.onnx"

model.eval()

# 1. Export with a dynamic batch dimension.
torch.onnx.export(
    model,
    (example_images,),
    f=str(onnx_path),
    input_names=["images"],
    output_names=["logits"],
    opset_version=18,
    dynamo=True,
    dynamic_shapes={
        "images": {
            0: torch.export.Dim("batch", min=1, max=32),
        }
    },
)

# 2. Validate ONNX graph.
onnx_model = onnx.load(str(onnx_path))
onnx.checker.check_model(onnx_model)

# 3. Create target runtime session.
available = ort.get_available_providers()
providers = (
    ["CUDAExecutionProvider", "CPUExecutionProvider"]
    if "CUDAExecutionProvider" in available
    else ["CPUExecutionProvider"]
)
session = ort.InferenceSession(
    str(onnx_path),
    providers=providers,
)

# 4. Compare outputs on the same input.
with torch.inference_mode():
    pytorch_logits = model(example_images).cpu().numpy()

ort_logits = session.run(
    ["logits"],
    {"images": example_images.detach().cpu().numpy()},
)[0]

np.testing.assert_allclose(
    pytorch_logits,
    ort_logits,
    rtol=1e-3,
    atol=1e-4,
)

print("Export and parity validation passed.")
~~~

Trong project thực tế, nên tách code thành export script, graph validation, runtime smoke test và dataset-level evaluation. Không để export script tự động publish artifact chỉ vì một example input chạy thành công.

## 25. Chọn định dạng thực thi ngoài ONNX

ONNX phù hợp khi cần interchange giữa frameworks và runtime. Tuy nhiên, lựa chọn cuối cùng phụ thuộc thiết bị và hệ sinh thái:

| Định dạng/runtime | Trường hợp thường gặp | Điểm cần xác minh |
|---|---|---|
| ONNX + ONNX Runtime | Cross-framework CPU/GPU serving | Opset, execution provider, operator coverage |
| TorchScript / PyTorch runtime workflows | Hệ thống vẫn dùng PyTorch stack | Tình trạng hỗ trợ theo phiên bản PyTorch và deployment target |
| TensorRT engine | NVIDIA GPU inference | Hardware/driver/profile compatibility |
| OpenVINO IR | Intel CPU/iGPU/accelerator stack | Supported operators và precision |
| TFLite | Mobile/edge deployment | Operator resolver, quantization, device delegates |
| Core ML | Apple platforms | Conversion support, compute units, precision |
| Framework-native compiled graph | Vendor-specific accelerator | Toolchain, runtime version, portability |

TorchScript từng là định dạng triển khai quan trọng, nhưng các workflow deployment hiện đại của PyTorch đang chuyển trọng tâm sang torch.export và các backend tương ứng. Kiểm tra trạng thái hỗ trợ của phiên bản cụ thể trước khi chọn định dạng.

## 26. Các lỗi thường gặp

1. **Xem export thành công là đủ:** chưa chứng minh runtime load/parity.
2. **Quên model.eval():** Dropout/BatchNorm có behavior khác training.
3. **Example input không đại diện:** capture constraints sai hoặc thiếu shape cases.
4. **Đánh dấu mọi dimensions dynamic:** model/backend có thể không hỗ trợ.
5. **Nhầm dynamic_axes với dynamic_shapes:** hai exporter paths có API khác nhau.
6. **Chọn opset không tương thích:** runtime không load hoặc operator semantics không phù hợp.
7. **Chỉ chạy ONNX checker:** checker không đánh giá numerical equivalence.
8. **Không test target execution provider:** graph có thể fallback CPU hoặc không hỗ trợ.
9. **Bỏ qua preprocessing/tokenizer:** input contract sai dù graph chạy.
10. **Không kiểm tra output names/dtypes:** serving code nhận nhầm tensor.
11. **Không giữ external data:** artifact thiếu weights khi deploy.
12. **Dùng .item()/Python control flow theo tensor data:** graph capture có thể thất bại.
13. **Thêm custom op nhưng quên runtime kernel:** artifact không portable hoặc không chạy.
14. **So sánh outputs với tolerance tùy tiện:** tolerance quá rộng che lỗi, quá chặt tạo false failure.
15. **Chỉ kiểm tra một sample:** bỏ sót shape/edge cases.
16. **Không đánh giá task-level quality:** numerical drift có thể ảnh hưởng class/ranking.
17. **Bật quantization mà không calibration:** activation ranges không đại diện.
18. **Đo latency khi session chưa warm-up:** số liệu bị chi phối startup.
19. **Tạo ORT session mỗi request:** lặp load/optimization overhead.
20. **Không version hóa runtime/opset/preprocessing:** khó tái lập và rollback.

## 27. Bài tập thực hành

### Bài 1 — Checkpoint và ONNX

1. Phân biệt state_dict với ONNX graph.
2. ONNX có tự chứa tokenizer và image normalization không?
3. Nêu những thành phần cần đóng gói ngoài file .onnx.

### Bài 2 — Opset compatibility

Một model export thành công với opset 18 nhưng runtime production chỉ hỗ trợ đến opset 17.

1. Vì sao graph có thể không load?
2. Có nên chỉ sửa metadata opset trong file không?
3. Đề xuất quy trình xử lý.

### Bài 3 — Dynamic shapes

Một text model nhận input_ids và attention_mask, cả hai shape (B,L).

1. Khai báo dynamic dimensions nào?
2. Vì sao hai inputs cần dùng cùng symbolic dimensions?
3. Nêu bộ test tối thiểu cho batch/sequence boundaries.

### Bài 4 — Numerical parity

PyTorch logits và ORT logits có max absolute error 0,0002 nhưng top-1 agreement trên 20.000 samples chỉ đạt 98,7%.

1. Vì sao sai khác nhỏ vẫn có thể đổi top-1?
2. Cần kiểm tra thêm metric nào?
3. Có nên chỉ nới tolerance để pass không?

### Bài 5 — Runtime provider

ORT session được tạo với CUDAExecutionProvider nhưng GPU utilization gần zero.

1. Nêu các nguyên nhân có thể.
2. Làm thế nào kiểm tra node placement/fallback?
3. Vì sao cần đo transfer và end-to-end latency?

### Bài 6 — Quantization

Một CNN INT8 giảm model size 4 lần nhưng macro-F1 giảm 2,5 điểm phần trăm.

1. Nêu các nguyên nhân có thể.
2. Calibration data nên được chọn thế nào?
3. Đề xuất cách so static quantization, mixed precision và QAT.

### Bài 7 — External data và packaging

Một file ONNX load được trên máy export nhưng deploy trên máy khác báo thiếu initializer data.

1. External tensor data là gì?
2. Package cần giữ những files nào?
3. Nêu cách version/hash artifact để tránh thiếu file hoặc ghép nhầm version.

### Bài 8 — Thiết kế release gate

Thiết kế release gate cho PyTorch-to-ONNX image classifier. Nêu graph checker, provider test, numerical parity, dataset-level quality, dynamic shapes, latency, memory, manifest, golden samples và rollback.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** state_dict lưu tensors của parameters/buffers và cần kiến trúc code để tái tạo model; ONNX graph mô tả forward computation cùng weights dưới schema operator. ONNX không tự biết tokenizer/normalization bên ngoài graph. Package cần preprocessing, labels, metadata, runtime requirements, postprocessing và validation assets.

**Bài 2.** Runtime cũ có thể không hiểu opset/schema semantics mới. Không được sửa metadata version đơn thuần vì operator semantics/attributes có thể khác. Thử export với opset 17 nếu exporter hỗ trợ, kiểm tra operators, chạy checker và runtime parity; nếu không thể, refactor graph hoặc nâng runtime có kiểm soát.

**Bài 3.** Dynamic batch B và sequence L cho cả hai inputs. Dùng cùng symbolic dimensions đảm bảo shapes tương thích và attention mask align với token IDs. Test batch 1/max, sequence min/max, nhiều bucket và padding/mask edge cases.

**Bài 4.** Nếu hai logits gần nhau, các class đứng sát nhau có thể đổi thứ hạng. Kiểm tra margin distribution, top-k agreement, accuracy/F1, per-class recall, calibration và samples gần decision boundary. Không nới tolerance tùy tiện; xác định tolerance theo precision/hardware và task-level acceptance.

**Bài 5.** Provider không khả dụng/không đúng package, model nhỏ khiến overhead chi phối, graph nodes fallback CPU, copy overhead hoặc session configuration. Kiểm tra get_providers, ORT profiling/logs và node assignment. Đo transfer và end-to-end để biết GPU execution có giảm latency thực hay không.

**Bài 6.** Calibration mismatch, activation outliers, quantization-sensitive layers, unsupported/fallback kernels hoặc preprocessing khác. Calibration data cần đại diện input distribution, không dùng test labels để chọn. So static INT8, FP16/BF16 và QAT trên cùng validation/test protocol; báo size, latency, memory, macro-F1 và class-wise degradation.

**Bài 7.** External data lưu tensor weights ở file ngoài protobuf graph. Giữ .onnx cùng tất cả external data files và relative paths cần thiết. Version hóa manifest và hash từng file, kiểm tra package sau khi copy vào môi trường sạch.

**Bài 8.** Gate gồm ONNX checker/shape inference; session creation trên đúng provider; parity nhiều samples/shapes; task metrics và subgroup checks; latency p50/p95/p99, throughput, memory/cold-start; input/output contract và manifest; golden inputs/outputs. Chỉ promote khi mọi thresholds đạt; giữ artifact cũ và runtime config để rollback.

</details>

## 28. Checklist xuất và triển khai mô hình

**Chuẩn bị**

- [ ] Load đúng architecture/checkpoint và xác minh weights.
- [ ] Gọi model.eval() và cố định preprocessing.
- [ ] Xác định input/output names, dtype, layout và semantics.
- [ ] Chọn example inputs đại diện.
- [ ] Chọn opset theo exporter và runtime đích.

**Export và graph validation**

- [ ] Dùng exporter path đã pin (dynamo=True hoặc legacy có lý do).
- [ ] Khai báo dynamic shapes/constraints đúng với forward signature.
- [ ] Kiểm tra ONNX graph bằng checker.
- [ ] Chạy shape inference và inspect graph I/O.
- [ ] Đóng gói external tensor data nếu có.
- [ ] Xử lý unsupported/custom operators có version.

**Runtime và parity**

- [ ] Tạo session trên runtime/provider mục tiêu.
- [ ] Kiểm tra provider availability và node fallback.
- [ ] So PyTorch/ORT outputs trên nhiều samples.
- [ ] Xác định rtol/atol theo dtype và task.
- [ ] Đánh giá task-level quality, calibration và subgroup metrics.
- [ ] Test dynamic shape boundaries và edge cases.

**Performance và release**

- [ ] Warm-up và benchmark latency/throughput trên hardware đích.
- [ ] Đo peak memory, startup và concurrency.
- [ ] Đánh giá graph optimization/quantization sau export.
- [ ] Ghi manifest, versions, hashes và preprocessing contract.
- [ ] Giữ golden tests và rollback artifact.
- [ ] Chỉ phát hành khi quality, runtime và performance gates đều đạt.

Xuất mô hình sang ONNX giúp tách forward computation khỏi training framework và mở rộng lựa chọn runtime, nhưng tính đúng đắn phải được chứng minh qua toàn bộ pipeline. Cần pin opset/runtime, khai báo dynamic shapes có kiểm soát, kiểm tra graph, xác minh numerical parity, đánh giá task quality và benchmark trên thiết bị đích. Preprocessing, tokenizer, postprocessing, external data và metadata là một phần của artifact triển khai. Với quy trình có release gates, golden tests và rollback, mô hình từ **AI_DEEP_LEARNING** có thể chuyển từ môi trường huấn luyện sang hệ thống suy luận một cách có kiểm soát và tái lập.

