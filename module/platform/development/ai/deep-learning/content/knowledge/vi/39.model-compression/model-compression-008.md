# Thiết kế mô hình nhỏ phù hợp kiến trúc thiết bị đích

Một mô hình có ít tham số hoặc FLOPs chưa chắc chạy nhanh trên thiết bị triển khai. CPU, GPU, NPU và vi điều khiển có bộ nhớ, băng thông, instruction set, kernel library và khả năng hỗ trợ toán tử khác nhau. Một kiến trúc tốt cho GPU máy chủ có thể chạy chậm trên CPU di động nếu chứa nhiều phép toán nhỏ, truy cập bộ nhớ kém liên tục hoặc dùng operator chưa được accelerator hỗ trợ.

Thiết kế mô hình nhỏ vì vậy phải bắt đầu từ **thiết bị và yêu cầu triển khai**. Trước khi chọn kiến trúc, cần định lượng ngân sách latency, peak RAM, kích thước model, năng lượng, batch size và chất lượng tối thiểu. Sau đó mới chọn block, số tầng, độ rộng channel, độ phân giải hoặc chiều dài chuỗi phù hợp với phần cứng.

Các kỹ thuật như depthwise separable convolution, inverted residual, bottleneck, token reduction, local attention, weight sharing và knowledge distillation có thể giảm chi phí. Nhưng lợi ích thực tế phụ thuộc kernel implementation. Một depthwise convolution có FLOPs thấp hơn convolution thường vẫn có thể chậm hơn nếu thiết bị không tối ưu cho toán tử đó.

Bài học trình bày cách phân tích thiết bị đích, ước lượng chi phí mô hình, lựa chọn kiến trúc theo modality, thiết kế thân thiện với compiler/accelerator và benchmark trên runtime triển khai. Trọng tâm là tìm điểm cân bằng giữa chất lượng, latency, memory và năng lượng thay vì tối ưu một con số duy nhất.

Bài học thuộc chương **Nén mô hình** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển yêu cầu triển khai thành ngân sách latency, memory, model size và energy.
2. Phân tích CPU, GPU, NPU và MCU để chọn operator phù hợp.
3. Phân biệt parameter count, MACs/FLOPs, activation memory và runtime latency.
4. Giải thích vì sao mô hình ít FLOPs chưa chắc nhanh trên thiết bị đích.
5. Thiết kế CNN gọn bằng depthwise separable convolution và inverted residual blocks.
6. Chọn width multiplier, input resolution, depth và channel alignment.
7. Thiết kế Transformer nhỏ bằng cách kiểm soát token count, sequence length và attention cost.
8. Điều chỉnh kiến trúc cho audio, time series và graph workloads.
9. Thiết kế mô hình thân thiện với quantization, operator fusion và static-shape execution.
10. Đo latency p50/p95, throughput, peak memory và energy trên thiết bị thật.
11. So sánh các phương án bằng quality-cost Pareto frontier.
12. Lập quy trình lặp thiết kế, huấn luyện, chuyển đổi, profiling và kiểm thử.

## 1. Bắt đầu từ thiết bị đích

Không nên bắt đầu bằng câu hỏi “mô hình nào nhỏ nhất?”. Trước hết hãy xác định mô hình sẽ chạy ở đâu, nhận dữ liệu như thế nào và phải trả kết quả trong bao lâu.

### 1.1. Các loại thiết bị

| Thiết bị | Điểm mạnh thường gặp | Giới hạn cần kiểm tra |
|---|---|---|
| CPU desktop/server | Linh hoạt, nhiều operator, dễ triển khai | Băng thông, cache, số core, vector ISA |
| CPU mobile | Có sẵn trên thiết bị, tiết kiệm điện khi tải nhẹ | Thermal throttling, memory bandwidth, big/little cores |
| GPU | Parallel compute, throughput cao | Kernel launch, memory transfer, điện năng |
| NPU/DSP | Hiệu quả với graph/operator được hỗ trợ | Operator coverage, dtype/layout, compiler constraints |
| MCU | Công suất thấp, có thể chạy offline | RAM/flash rất nhỏ, static memory, operator hạn chế |
| Edge accelerator | Tăng tốc inference tại biên | Runtime, batch/shape constraints, data transfer |

Các đặc tính cụ thể thay đổi theo chip, driver, compiler và runtime. Tên gọi CPU/GPU/NPU không đủ để suy ra tốc độ.

### 1.2. Lập target specification

Trước khi thiết kế, ghi rõ:

- Thiết bị, SoC, accelerator và phiên bản runtime.
- Số core, memory capacity và memory bandwidth nếu biết.
- Dtype được tăng tốc: FP32, FP16, BF16, INT8 hoặc định dạng khác.
- Các operator được compiler/runtime hỗ trợ.
- Input shape, resolution, sequence length và batch size.
- Tần suất inference và số request đồng thời.
- Latency budget, thường cần cả p50 và p95.
- RAM tối đa cho weights, activations và workspace.
- Kích thước file model được phép lưu trong flash/storage.
- Power/energy budget và giới hạn nhiệt.
- Chất lượng tối thiểu theo task metric và subgroup quan trọng.

Một target specification cụ thể giúp loại bỏ các kiến trúc không khả thi trước khi tốn thời gian training.

### 1.3. Phân biệt model size với runtime memory

Model file size chỉ là một phần của memory footprint.

Runtime memory còn gồm:
- Parameters sau khi load.
- Activations đang sống giữa các operator.
- Temporary workspace của convolution/attention.
- Input/output buffers.
- Runtime/compiler buffers.
- Allocator fragmentation và memory dành cho ứng dụng khác.

Một model có weights 8 MB vẫn có thể cần hàng chục MB RAM khi inference nếu feature maps lớn hoặc runtime tạo workspace lớn.

## 2. Chuyển yêu cầu sản phẩm thành ngân sách đo được

### 2.1. Latency và throughput

Latency là thời gian xử lý một request. Throughput là số request hoặc sample xử lý trong một đơn vị thời gian.

Hai chỉ số này không thể thay thế nhau:
- Batch lớn có thể tăng throughput nhưng làm latency một request tăng.
- Batch 1 thường quan trọng với camera, microphone hoặc tương tác thời gian thực.
- Queueing và concurrency có thể làm p95 latency cao hơn nhiều so với thời gian forward thuần.

Cần ghi rõ latency được đo từ đâu đến đâu: preprocessing, transfer, model inference, postprocessing và serialization có được tính hay không.

### 2.2. Peak memory

Với thiết bị hạn chế RAM, peak memory thường quan trọng hơn model size. Cần đo trong đúng điều kiện:
- Batch size triển khai.
- Input resolution/sequence length lớn nhất.
- Concurrency mục tiêu.
- Runtime và backend thực tế.
- Các buffer được giữ lại giữa các request.

### 2.3. Energy và thermal behavior

Energy per inference có thể ước lượng từ công suất theo thời gian:

\[
E_{\mathrm{inference}}
=
\int_{t_0}^{t_1}P(t)\,dt.
\]

Nếu công suất trung bình được đo trong khoảng ổn định:

\[
E\approx P_{\mathrm{avg}}\times T.
\]

Nên báo rõ đơn vị (J/inference hoặc mJ/inference), phương pháp đo và idle power có được trừ hay không. Thiết bị di động có thể giảm xung khi nóng; benchmark ngắn không phản ánh hiệu năng sau nhiều phút chạy liên tục.

### 2.4. Đặt ràng buộc trước khi tối ưu

Ví dụ target cho camera edge:

| Chỉ tiêu | Ràng buộc minh họa |
|---|---:|
| Input | 224 × 224 RGB |
| Batch | 1 |
| p95 end-to-end latency | dưới 35 ms |
| Peak RAM cho model/runtime | dưới 80 MB |
| Model artifact | dưới 12 MB |
| Accuracy validation | không thấp hơn baseline quá 1,5 điểm phần trăm |
| Nhiệt | không throttling trong bài kiểm tra liên tục |

Đây chỉ là ví dụ cách viết yêu cầu, không phải khuyến nghị chung cho mọi thiết bị. Ngưỡng thực tế phải lấy từ sản phẩm và phần cứng triển khai.

## 3. Đo chi phí mô hình trước khi chạy trên thiết bị

### 3.1. Parameter count

Parameter count là số tham số học được. Với P parameters, dung lượng weights xấp xỉ:

\[
M_{\mathrm{weights}}=P\times b,
\]

trong đó b là số byte mỗi parameter.

Ví dụ, 2 triệu parameters:
- FP32: khoảng 8 MB.
- FP16/BF16: khoảng 4 MB.
- INT8: khoảng 2 MB.

Đây là dung lượng tensor weights lý thuyết, chưa tính metadata, alignment, quantization scales, lookup tables và runtime packaging.

### 3.2. MACs và FLOPs

Một MAC (multiply-accumulate) gồm phép nhân và cộng tích lũy. Một số tài liệu tính 1 MAC = 2 FLOPs, một số công cụ báo MACs riêng. Khi so sánh phải ghi rõ convention.

MACs giúp ước lượng công việc tính toán nhưng không mô tả đầy đủ latency vì bỏ qua:
- Memory access và data movement.
- Kernel launch overhead.
- Parallelization efficiency.
- Operator fusion.
- Tensor layout và channel alignment.
- Unsupported operations hoặc fallback.
- Runtime scheduling.

Trong công thức convolution ở phần sau, H và W là kích thước không gian của output feature map; với stride/padding khác nhau, cần dùng đúng output shape. Các phép tính MAC cũng cần nêu rõ có tính bias, activation, normalization và residual operations hay không.

### 3.3. Activation memory

Với feature map kích thước \(B\times C\times H\times W\), dung lượng tensor là:

\[
M_{\mathrm{activation}}=BCHWb.
\]

Một tầng có nhiều channel và spatial resolution lớn có thể chiếm memory đáng kể, ngay cả khi parameter count thấp.

Inference thường không cần giữ mọi activation đến cuối như training, nhưng runtime vẫn có thể cần giữ một số tensors đồng thời hoặc workspace. Cần profiling graph thực tế để xác định peak.

### 3.4. Arithmetic intensity và memory-bound workloads

Arithmetic intensity là tỷ lệ phép toán trên lượng dữ liệu di chuyển. Workload có arithmetic intensity thấp thường bị giới hạn bởi memory bandwidth; workload cao hơn có thể bị giới hạn bởi compute.

Điều này giải thích vì sao:
- Depthwise convolution có MACs thấp nhưng có thể không tận dụng compute unit hiệu quả.
- Nhiều operator nhỏ có thể chịu kernel launch overhead.
- Tensor layout không phù hợp có thể tạo copy/transpose.
- Một block lớn hơn đôi khi chạy nhanh hơn nhiều block nhỏ dù FLOPs cao hơn.

## 4. Operator và kiến trúc phần cứng

### 4.1. Kiểm tra operator coverage

Trước khi chọn block, kiểm tra runtime/accelerator có kernel tối ưu cho:
- Convolution 1×1 và 3×3.
- Depthwise convolution.
- Grouped convolution.
- Matrix multiplication.
- Attention/softmax.
- Normalization.
- Resize/interpolation.
- Activation functions.
- Quantize/dequantize.
- Gather/scatter và sparse operators.

Nếu operator không được hỗ trợ, runtime có thể fallback về CPU hoặc tạo nhiều lần chuyển dữ liệu. Một model nhỏ nhưng có nhiều fallback có thể chậm hơn model lớn hơn chỉ dùng operator tối ưu.

### 4.2. Channel alignment

Một số accelerator đạt hiệu suất tốt hơn khi channel dimensions là bội số của 8, 16 hoặc kích thước tile riêng. Đây không phải quy luật chung; cần kiểm tra kernel và compiler của thiết bị.

Khi chọn width multiplier, có thể làm tròn số channel về divisor phù hợp. Tuy nhiên, không làm tròn mù quáng nếu việc đó làm model vượt memory budget.

### 4.3. Layout và data movement

NCHW và NHWC có performance khác nhau tùy backend. Một model có thể chạy nhanh hơn khi sử dụng channels-last nếu kernel hỗ trợ, nhưng chuyển layout nhiều lần có thể xóa mất lợi ích.

Tối ưu nên xem cả graph:
- Số lần transpose/contiguous.
- Copy giữa CPU/GPU/NPU.
- Operator fusion.
- Preprocessing placement.
- Input/output buffer reuse.

### 4.4. Static shape và dynamic shape

Static shapes thường giúp compiler tối ưu tốt hơn và cấp phát memory trước. Dynamic shapes linh hoạt nhưng có thể:
- Tạo nhiều compiled variants.
- Tăng overhead.
- Gây memory fragmentation.
- Không được accelerator hỗ trợ đầy đủ.

Nếu ứng dụng có input length biến đổi, cân nhắc bucketing/padding theo một số shape phổ biến và đo trade-off.

## 5. Thiết kế CNN nhỏ cho ảnh

### 5.1. Giảm chi phí bằng depthwise separable convolution

Convolution chuẩn với kernel \(K\times K\), input channels \(C_{\mathrm{in}}\), output channels \(C_{\mathrm{out}}\) có MACs xấp xỉ:

\[
MAC_{\mathrm{standard}}
=
H W K^2 C_{\mathrm{in}}C_{\mathrm{out}}.
\]

Depthwise separable convolution tách thành:
1. Depthwise convolution: mỗi input channel có một kernel riêng.
2. Pointwise convolution 1×1: trộn channels.

Chi phí xấp xỉ:

\[
MAC_{\mathrm{depthwise}}
=
HWK^2C_{\mathrm{in}}
+
HWC_{\mathrm{in}}C_{\mathrm{out}}.
\]

Tỷ lệ so với standard convolution:

\[
\frac{MAC_{\mathrm{depthwise}}}{MAC_{\mathrm{standard}}}
=
\frac{1}{C_{\mathrm{out}}}
+
\frac{1}{K^2}.
\]

Với channel đủ lớn, số MACs có thể giảm đáng kể. Nhưng tốc độ thực tế phụ thuộc depthwise kernel có được tối ưu trên thiết bị hay không.

### 5.2. Inverted residual và bottleneck

MobileNetV2 dùng inverted residual block:
- Mở rộng channels bằng 1×1 convolution.
- Depthwise convolution xử lý không gian.
- Projection 1×1 đưa về số channels nhỏ.
- Residual connection khi shape tương thích.

Ý tưởng là thực hiện spatial filtering trong không gian channel mở rộng, sau đó project về bottleneck. Linear projection cuối tránh áp activation phi tuyến ngay tại bottleneck trong thiết kế gốc.

### 5.3. MobileNetV3 và squeeze-and-excitation

Một số block MobileNetV3 kết hợp:
- Inverted residual.
- Depthwise convolution.
- Squeeze-and-Excitation (SE).
- Hard-swish hoặc activation phù hợp.
- Channel widths được chọn theo hardware-aware search.

SE có thể cải thiện chất lượng nhưng thêm pooling, fully connected operations và memory traffic. Trên thiết bị không tối ưu cho các phép toán này, lợi ích accuracy có thể không bù latency.

### 5.4. Giảm resolution hay giảm width?

Hai cách giảm chi phí khác nhau:

- Giảm input resolution: giảm spatial computation ở nhiều tầng, nhưng có thể làm mất chi tiết nhỏ.
- Giảm width multiplier: giảm channel count và compute/memory, nhưng có thể làm giảm capacity biểu diễn.

Với convolution, MACs thường tỷ lệ gần bình phương theo resolution và gần bình phương theo width khi cả input/output channels cùng scale. Vì vậy, giảm resolution một ít có thể tạo tác động lớn; nhưng cần kiểm tra task có phụ thuộc chi tiết nhỏ hay không.

### 5.5. Downsampling sớm

Downsampling sớm giảm kích thước feature maps và activation memory. Tuy nhiên:
- Có thể làm mất vật thể nhỏ.
- Làm giảm localization accuracy.
- Ảnh hưởng task cần biên/texture.
- Có thể khiến receptive field tăng quá nhanh.

Chọn stride và pooling dựa trên kích thước đối tượng, không chỉ để giảm FLOPs.

## 6. Thiết kế Transformer nhỏ

Transformer có chi phí phụ thuộc cả embedding dimension d và sequence length L.

Một self-attention layer dense có thành phần attention score/value xấp xỉ:

\[
O(L^2d),
\]

trong khi projection và MLP thường có thành phần gần:

\[
O(Ld^2).
\]

Với L dài, attention quadratic có thể trở thành bottleneck. Với d lớn, projection/MLP có thể chiếm phần lớn compute.

### 6.1. Các cách giảm chi phí

- Giảm số layers.
- Giảm embedding dimension và hidden dimension.
- Giảm số attention heads phù hợp với d.
- Giảm sequence length bằng tokenization/patching hợp lý.
- Dùng local/window attention khi task cho phép.
- Chia sẻ weights giữa các layers.
- Dùng distillation từ teacher lớn.
- Giảm vocabulary/output head khi có thể.
- Dùng efficient attention kernels được thiết bị hỗ trợ.

Không nên giảm token count tùy tiện nếu làm mất thông tin cần cho task.

### 6.2. NLP và KV cache

Với autoregressive inference, KV cache lưu key/value của các token trước để tránh tính lại toàn bộ sequence. Cache có thể chiếm nhiều memory khi context dài hoặc nhiều layers/heads.

Ước lượng cache phụ thuộc:
- Số layers.
- Batch/concurrent sequences.
- Số key/value heads.
- Head dimension.
- Context length.
- Cache dtype.

Một model có weights nhỏ vẫn có thể vượt RAM do KV cache. Khi thiết kế tiny language model cho edge, cần đặt giới hạn context và đo peak cache memory theo concurrency.

### 6.3. Vision Transformer trên thiết bị nhỏ

Các lựa chọn thường gặp:
- Giảm input resolution.
- Tăng patch size để giảm token count.
- Dùng hierarchical/window attention.
- Thay một số attention blocks bằng convolutional blocks.
- Distill từ model vision lớn.

Patch size lớn làm token count giảm mạnh nhưng có thể mất cấu trúc nhỏ; cần đánh giá theo object size và localization.

## 7. Thiết kế mô hình cho audio, time series và graph

### 7.1. Audio

Audio models có thể dùng waveform, spectrogram hoặc learned filterbank. Thiết kế nhỏ cần xem:
- Sample rate và số samples trong cửa sổ.
- Hop length và số frame.
- Số mel bins/features.
- Độ trễ tích lũy khi chờ đủ cửa sổ.
- Streaming hay batch inference.

Một CNN nhỏ trên spectrogram có thể tận dụng convolution kernels; temporal CNN hoặc depthwise temporal convolution có thể giảm compute. Nhưng tổng latency phải tính cả feature extraction và buffering audio.

### 7.2. Time series

Với chuỗi dài, chi phí thường tăng theo sequence length. Có thể:
- Giảm sampling rate nếu không mất tín hiệu quan trọng.
- Dùng temporal convolution với receptive field phù hợp.
- Dùng downsampling/patching.
- Giảm hidden dimensions.
- Chỉ giữ features hữu ích.
- Dùng streaming state thay vì lưu toàn bộ history.

Cần kiểm tra độ trễ phát hiện sự kiện, vì downsampling quá mạnh có thể làm sự kiện ngắn biến mất.

### 7.3. Graph neural networks

GNN workloads có thể bị giới hạn bởi irregular memory access và scatter/gather hơn là FLOPs. Thiết kế nhỏ có thể:
- Giảm hidden dimensions.
- Giảm số message-passing layers.
- Giới hạn neighborhood sampling.
- Dùng graph pooling hoặc sampling phù hợp.
- Tránh materialize adjacency/message tensors quá lớn.
- Tận dụng sparse kernels nếu accelerator hỗ trợ.

Số node/edge và degree distribution có thể thay đổi; benchmark phải dùng graph có kích thước và sparsity đại diện cho production.

## 8. Chọn kích thước kiến trúc có hệ thống

### 8.1. Width multiplier

Với CNN mobile, width multiplier \(\alpha\) thay đổi số channels:

\[
C'=\operatorname{round\_to\_divisor}(\alpha C).
\]

Giảm width thường làm parameter count và MACs giảm nhanh. Nhưng khi channels quá nhỏ:
- Kernel utilization có thể kém.
- Representation capacity giảm.
- Một số layers bị chi phối bởi overhead cố định.
- Accuracy có thể giảm không tuyến tính.

Nên thử một dải width multiplier và benchmark trên thiết bị.

### 8.2. Depth multiplier

Giảm số blocks/layers giúp giảm sequential operations và memory. Tuy nhiên, giảm depth có thể làm receptive field hoặc khả năng biểu diễn không đủ. Với residual networks, bỏ block cần đảm bảo shape và skip connections hợp lệ.

### 8.3. Kernel size

Kernel lớn tăng receptive field nhưng tăng MACs. Có thể thay bằng:
- Nhiều 3×3 layers.
- Depthwise large kernel.
- Dilated convolution.
- Separable convolution.

Mỗi lựa chọn có memory access và kernel support khác nhau. Một depthwise 7×7 có MACs thấp hơn một số phương án nhưng có thể không nhanh trên runtime cụ thể.

### 8.4. Resolution, crop và preprocessing

Preprocessing có thể tạo chi phí đáng kể. Ví dụ resize, color conversion, normalization, mel spectrogram hoặc tokenization. Cân nhắc:
- Thực hiện preprocessing trên CPU hay accelerator.
- Fuse preprocessing nếu runtime hỗ trợ.
- Chọn input size cố định.
- Giảm copies và layout conversions.
- Dùng crop/ROI nếu ứng dụng có thể cung cấp vùng quan tâm đáng tin.

Không chuyển chi phí ra ngoài model rồi bỏ khỏi benchmark end-to-end.

## 9. Thiết kế thân thiện với quantization và compiler

Dù bài học tập trung kiến trúc, dtype và operator compatibility nên được cân nhắc từ đầu.

### 9.1. INT8-friendly design

Các đặc tính thường giúp quantization:
- Operator phổ biến có quantized kernels.
- Shape tĩnh hoặc số lượng shape ít.
- Activation range dễ calibration.
- Ít custom operations.
- Tránh các phép toán nhạy với quantization nếu không có hỗ trợ.
- Per-channel weight quantization cho convolution khi backend hỗ trợ.

Quantization không phải lúc nào cũng giữ nguyên accuracy. Cần calibration dataset đại diện hoặc quantization-aware training (QAT) khi post-training quantization gây suy giảm quá lớn.

### 9.2. Operator fusion

Một số runtime có thể fuse Conv+BatchNorm+Activation hoặc Linear+Activation để giảm memory traffic và kernel launches. Fusion phụ thuộc graph, inference mode và backend.

Thiết kế model dùng pattern phổ biến có thể giúp compiler tối ưu dễ hơn. Tuy nhiên, không nên giả định fusion xảy ra; kiểm tra optimized graph hoặc profiler.

### 9.3. Tránh graph quá động

Các nhánh Python, dynamic loops, data-dependent shapes hoặc custom operators có thể gây khó cho graph capture/compilation. Nếu target accelerator yêu cầu static graph, thiết kế input/output shapes và control flow tương thích từ đầu.

### 9.4. Quantization-aware training

QAT mô phỏng quantization effects trong training để model thích nghi với rounding/clipping. Các fake-quant modules không nhất thiết là operators chạy ở inference; sau training phải convert/export sang graph quantized thực tế và benchmark.

## 10. PyTorch: depthwise separable convolution

Ví dụ block gồm depthwise convolution và pointwise projection. Tham số groups bằng in_channels tạo một filter group cho mỗi input channel.

~~~python
import torch
import torch.nn as nn

class ConvBNAct(nn.Sequential):
    def __init__(self, in_channels, out_channels, kernel_size,
                 stride=1, groups=1, activation=True):
        padding = kernel_size // 2
        layers = [
            nn.Conv2d(
                in_channels,
                out_channels,
                kernel_size,
                stride=stride,
                padding=padding,
                groups=groups,
                bias=False,
            ),
            nn.BatchNorm2d(out_channels),
        ]
        if activation:
            layers.append(nn.ReLU6(inplace=True))
        super().__init__(*layers)

class DepthwiseSeparableConv(nn.Module):
    def __init__(self, in_channels, out_channels, stride=1):
        super().__init__()
        self.depthwise = ConvBNAct(
            in_channels,
            in_channels,
            kernel_size=3,
            stride=stride,
            groups=in_channels,
        )
        self.pointwise = ConvBNAct(
            in_channels,
            out_channels,
            kernel_size=1,
        )

    def forward(self, x):
        return self.pointwise(self.depthwise(x))
~~~

Block này dễ hiểu và dùng operator phổ biến. Với target device không tối ưu depthwise convolution, cần so với regular convolution hoặc group convolution thay thế.

## 11. PyTorch: inverted residual block

Ví dụ MBConv đơn giản dùng expansion 1×1, depthwise 3×3 và projection 1×1. Residual chỉ được dùng khi stride bằng 1 và input/output channels bằng nhau.

~~~python
class InvertedResidual(nn.Module):
    def __init__(self, in_channels, out_channels,
                 stride=1, expansion=4):
        super().__init__()
        hidden = in_channels * expansion
        layers = []

        if expansion != 1:
            layers.append(
                ConvBNAct(in_channels, hidden, kernel_size=1)
            )

        layers.extend([
            ConvBNAct(
                hidden,
                hidden,
                kernel_size=3,
                stride=stride,
                groups=hidden,
            ),
            ConvBNAct(
                hidden,
                out_channels,
                kernel_size=1,
                activation=False,
            ),
        ])

        self.block = nn.Sequential(*layers)
        self.use_residual = (
            stride == 1 and in_channels == out_channels
        )

    def forward(self, x):
        output = self.block(x)
        if self.use_residual:
            return x + output
        return output
~~~

Đây là block minh họa, không phải bản sao đầy đủ của MobileNetV2/V3 hoặc EfficientNet. Các kiến trúc chuẩn còn có lựa chọn activation, expansion, SE, channel rounding và training recipe cụ thể.

## 12. PyTorch: tạo CNN nhỏ với width multiplier

Hàm dưới đây làm tròn channels về divisor để có thể thử alignment theo target accelerator. Divisor 8 chỉ là giá trị ví dụ; cần thay theo backend và đo.

~~~python
def make_divisible(value, divisor=8):
    rounded = max(
        divisor,
        int(value + divisor / 2) // divisor * divisor,
    )
    if rounded < 0.9 * value:
        rounded += divisor
    return rounded

class SmallImageNet(nn.Module):
    def __init__(self, num_classes, width_mult=1.0,
                 channel_divisor=8):
        super().__init__()

        def channels(base):
            return make_divisible(
                base * width_mult,
                channel_divisor,
            )

        c1 = channels(24)
        c2 = channels(40)
        c3 = channels(80)
        c4 = channels(112)

        self.features = nn.Sequential(
            ConvBNAct(3, c1, kernel_size=3, stride=2),
            DepthwiseSeparableConv(c1, c2, stride=2),
            InvertedResidual(c2, c3, stride=2, expansion=3),
            InvertedResidual(c3, c4, stride=1, expansion=3),
        )
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Linear(c4, num_classes)

    def forward(self, x):
        x = self.features(x)
        x = self.pool(x).flatten(1)
        return self.classifier(x)
~~~

Thử width multiplier như 0.5, 0.75 và 1.0 để tạo các điểm chất lượng/chi phí khác nhau. Cần train từng cấu hình hoặc fine-tune có kiểm soát; không thể kết luận accuracy chỉ từ số channels.

## 13. PyTorch: đếm parameters và ước lượng weight size

~~~python
def count_parameters(model):
    return sum(
        parameter.numel()
        for parameter in model.parameters()
    )

def estimate_parameter_bytes(model):
    total = 0
    for parameter in model.parameters():
        total += parameter.numel() * parameter.element_size()
    for buffer in model.buffers():
        total += buffer.numel() * buffer.element_size()
    return total

model = SmallImageNet(num_classes=100, width_mult=0.75)
parameter_count = count_parameters(model)
weight_bytes = estimate_parameter_bytes(model)

print({
    "parameters": parameter_count,
    "parameter_and_buffer_mb": weight_bytes / (1024 ** 2),
})
~~~

Ước lượng này tính parameters và buffers hiện có trong PyTorch model, không bao gồm runtime workspace, allocator overhead, compiled kernels hoặc input/output buffers. File artifact sau export/quantization có thể có size khác.

## 14. Profiling latency trên thiết bị đích

Benchmark cần chạy trên đúng runtime, device, input shape và concurrency triển khai. Đo PyTorch trên GPU workstation không dự đoán chính xác latency của model đã export sang NPU/mobile runtime.

### 14.1. Warmup và đồng bộ

~~~python
import time
import numpy as np
import torch

def benchmark_latency(model, example_input,
                      device, warmup=30, iterations=200):
    model.eval()
    example_input = example_input.to(device)

    with torch.inference_mode():
        for _ in range(warmup):
            _ = model(example_input)

        if device.type == "cuda":
            torch.cuda.synchronize()

        timings_ms = []
        for _ in range(iterations):
            if device.type == "cuda":
                torch.cuda.synchronize()

            start = time.perf_counter()
            _ = model(example_input)

            if device.type == "cuda":
                torch.cuda.synchronize()

            timings_ms.append(
                (time.perf_counter() - start) * 1000
            )

    values = np.asarray(timings_ms)
    return {
        "mean_ms": float(values.mean()),
        "p50_ms": float(np.percentile(values, 50)),
        "p95_ms": float(np.percentile(values, 95)),
        "p99_ms": float(np.percentile(values, 99)),
    }
~~~

Ví dụ trên đo forward trong process PyTorch. Với NPU hoặc mobile runtime, dùng profiler/benchmark tool của runtime đó. Nếu preprocessing và postprocessing thuộc latency budget, phải đo end-to-end bên ngoài hàm model.

### 14.2. Benchmark batch 1 và concurrency thực tế

Không chỉ benchmark batch 32 nếu sản phẩm nhận từng request. Nên đo:
- Batch 1.
- Batch/concurrency dự kiến.
- Input shape phổ biến và shape lớn nhất.
- Cold start và warm steady-state.
- p50/p95/p99.
- Nhiệt độ và hiệu năng sau thời gian chạy liên tục.

### 14.3. Peak memory

PyTorch CUDA có thể đo peak allocated/reserved memory; CPU/mobile/NPU cần công cụ tương ứng. Runtime memory nên đo sau khi model đã load, warmup và thực hiện workload lớn nhất. Ghi rõ memory thuộc riêng model process hay toàn ứng dụng.

## 15. PyTorch: kiểm tra FLOPs/MACs và operator time

Công cụ profiler giúp xác định operator chiếm thời gian thực tế:

~~~python
import torch
from torch.profiler import profile, ProfilerActivity

def profile_model(model, example_input):
    model.eval()
    activities = [ProfilerActivity.CPU]
    if example_input.is_cuda:
        activities.append(ProfilerActivity.CUDA)

    with profile(
        activities=activities,
        record_shapes=True,
        profile_memory=True,
    ) as prof:
        with torch.inference_mode():
            _ = model(example_input)

    sort_key = (
        "self_cuda_time_total"
        if example_input.is_cuda
        else "self_cpu_time_total"
    )
    print(prof.key_averages().table(
        sort_by=sort_key,
        row_limit=20,
    ))
~~~

Profiler có overhead và kết quả không nên dùng làm latency benchmark cuối. Dùng nó để tìm bottleneck, sau đó đo lại bằng benchmark ổn định. MAC/FLOPs có thể được lấy từ công cụ chuyên biệt nhưng phải kiểm tra operator coverage và quy ước đếm.

## 16. So sánh các kiến trúc nhỏ theo thiết bị

| Họ kiến trúc | Cơ chế tiết kiệm | Điểm cần cân nhắc |
|---|---|---|
| SqueezeNet | Fire modules, giảm parameters | Có thể có nhiều activation và operator nhỏ |
| MobileNetV2 | Depthwise + inverted residual | Depthwise kernel phải được tối ưu |
| MobileNetV3 | Hardware-aware block, SE/activation | SE và activation support tùy backend |
| EfficientNet-Lite | Compound scaling, mobile-oriented ops | Cần kiểm tra resize/activation và compiler |
| ShuffleNet | Group conv và channel shuffle | Channel shuffle có thể tốn memory movement |
| Tiny/Small ViT | Giảm depth/width/token count | Attention và token layout phụ thuộc runtime |
| ConvNeXt-Tiny variants | Conv blocks gọn hơn so baseline lớn | Có thể vẫn nặng với MCU/mobile thấp cấp |
| Temporal CNN | Causal/dilated convolution | Receptive field và streaming state |
| Small GNN | Hidden dimension/layer count nhỏ | Sparse/irregular memory access |

Không có kiến trúc thắng trên mọi phần cứng. Chọn một vài baseline có operator coverage tốt rồi đo trên target.

## 17. Distillation và huấn luyện mô hình nhỏ

Một model nhỏ có capacity thấp hơn teacher. Knowledge distillation có thể truyền thông tin từ teacher lớn sang student:

\[
L_{\mathrm{student}}
=
\lambda L_{\mathrm{task}}
+
(1-\lambda)T^2
D_{\mathrm{KL}}
\left(
p_{\mathrm{teacher}}^{(T)}
\parallel
p_{\mathrm{student}}^{(T)}
\right),
\]

trong đó T là temperature và \(\lambda\) cân bằng task loss với distillation loss.

Distillation có thể cải thiện chất lượng student, nhưng cần:
- Teacher đủ tốt và không tạo nhãn mềm sai có hệ thống.
- Training data đại diện cho target distribution.
- Chọn temperature và loss weights trên validation.
- Đánh giá student sau quantization/export, không chỉ trước deploy.

Có thể dùng feature distillation hoặc intermediate representation matching nếu phù hợp, nhưng thêm loss/teacher computation chỉ ở training; inference student vẫn phải giữ kiến trúc nhỏ.

## 18. Quantization và pruning trong thiết kế nhỏ

### 18.1. Post-training quantization

PTQ chuyển weights/activations sang INT8 hoặc dtype khác sau khi train, dùng calibration samples để ước lượng ranges. Nó ít tốn chi phí hơn QAT nhưng có thể làm giảm chất lượng, nhất là với model nhỏ hoặc activation outliers.

### 18.2. Quantization-aware training

QAT mô phỏng quantization trong training để model thích nghi. Cần export và benchmark graph quantized cuối cùng vì fake-quant training graph không phải deployment artifact.

### 18.3. Structured pruning

Structured pruning loại bỏ channel, head, block hoặc neuron theo cấu trúc để giảm kích thước tensor và có cơ hội tăng tốc thực tế. Unstructured pruning tạo nhiều zero weights nhưng có thể không tăng tốc nếu runtime không hỗ trợ sparse kernels hiệu quả.

Sau pruning cần fine-tune, kiểm tra channel alignment và đo lại trên thiết bị.

### 18.4. Thiết kế ngay từ đầu để dễ nén

Model dễ quantize/compile thường:
- Dùng operator phổ biến.
- Có shape rõ ràng.
- Hạn chế custom ops.
- Tránh nhiều nhánh nhỏ không cần thiết.
- Dùng normalization/activation được backend hỗ trợ.
- Có calibration data đại diện.
- Có test sau export để phát hiện operator fallback.

## 19. Quality-cost Pareto frontier

Một model candidate được mô tả bằng vector:

\[
(q,\; t,\; m,\; e,\; s),
\]

trong đó:
- q: task quality (accuracy, F1, mAP, MAE...).
- t: latency.
- m: peak memory.
- e: energy per inference.
- s: artifact size.

Một candidate bị **dominated** nếu có candidate khác đạt quality không thấp hơn và chi phí không cao hơn trên mọi chiều, đồng thời tốt hơn ít nhất một chiều.

Pareto frontier giữ các candidate không bị dominated. Từ frontier, nhóm sản phẩm chọn model thỏa constraints và phù hợp ưu tiên:
- Latency quan trọng nhất.
- RAM/flash là ràng buộc cứng.
- Energy quan trọng với pin.
- Quality tối thiểu không được vi phạm.

Không gộp tất cả thành một score tùy tiện nếu chưa xác định trọng số và business cost.

## 20. Quy trình thiết kế mô hình nhỏ

1. Xác định target device, runtime và workload.
2. Đặt latency, RAM, artifact size, energy và quality budgets.
3. Xây baseline quality và baseline latency trên thiết bị.
4. Kiểm tra operator coverage và dtype acceleration.
5. Chọn họ kiến trúc phù hợp với modality.
6. Tạo các biến thể depth/width/resolution/token length.
7. Train hoặc distill từng candidate với protocol cố định.
8. Đánh giá task quality và subgroup metrics.
9. Export/quantize/compile sang runtime đích.
10. Kiểm tra output parity và unsupported operators.
11. Đo latency, memory, energy, throughput trên target.
12. Phân tích bottleneck bằng profiler.
13. Loại candidate vi phạm hard constraints.
14. Chọn từ Pareto frontier và chạy soak/thermal test.
15. Lưu model, config, preprocessing, runtime và benchmark results.

### 20.1. Bảng benchmark gợi ý

| Candidate | Params | MACs | Artifact MB | p50 ms | p95 ms | Peak RAM MB | Quality |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | ... | ... | ... | ... | ... | ... | ... |
| Width 0.75 | ... | ... | ... | ... | ... | ... | ... |
| Width 0.5 | ... | ... | ... | ... | ... | ... | ... |
| Lower resolution | ... | ... | ... | ... | ... | ... | ... |
| INT8 candidate | ... | ... | ... | ... | ... | ... | ... |

Các giá trị cần được đo. MACs không thay thế latency; artifact size không thay thế peak RAM.

## 21. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chọn model chỉ theo parameter count | Bỏ qua activation và runtime workspace | Đo peak memory trên target |
| Chọn model chỉ theo FLOPs | Latency thực tế có thể cao | Benchmark kernel/runtime thật |
| Giả định depthwise luôn nhanh | Backend có thể tối ưu depthwise kém | So với standard/group convolution |
| Giảm width quá mạnh | Capacity và accuracy suy giảm | Sweep width và distillation |
| Giảm resolution không đánh giá object nhỏ | Mất chi tiết cần thiết | Phân tích theo object size |
| Tăng patch size quá lớn | Token giảm nhưng mất cấu trúc | Đo quality theo patch size |
| Bỏ qua preprocessing | End-to-end latency bị đánh giá thấp | Đo toàn pipeline |
| Không kiểm tra operator coverage | Fallback CPU hoặc copy dữ liệu | Inspect compiled graph/profiler |
| Chỉ benchmark batch lớn | Batch 1 latency không đạt | Đo đúng serving batch/concurrency |
| Chỉ đo cold-start hoặc benchmark ngắn | Bỏ qua thermal throttling | Soak test trong thời gian đại diện |
| Quantize mà không calibration | Accuracy giảm | Dùng calibration set hoặc QAT |
| Prune unstructured rồi kỳ vọng tăng tốc | Zero weights không được khai thác | Structured pruning hoặc sparse runtime |
| Chỉ kiểm tra model trước export | Runtime output khác | Test parity sau export/compile |
| So sánh trên thiết bị khác nhau | Kết quả không công bằng | Cùng target device/runtime/version |

## 22. Bài tập tự luyện

**Bài 1 — Target specification.** Bạn cần triển khai classifier ảnh trên camera edge. Hãy liệt kê tối thiểu tám ràng buộc phải thu thập trước khi chọn kiến trúc và giải thích vì sao batch size triển khai quan trọng.

**Bài 2 — MACs.** Một convolution có \(C_{in}=32\), \(C_{out}=64\), kernel 3×3 và feature map 56×56. Viết công thức MACs cho convolution chuẩn và depthwise separable convolution; giải thích vì sao MACs thấp hơn chưa bảo đảm latency thấp hơn.

**Bài 3 — Memory.** Một activation tensor có shape [1, 128, 56, 56]. Tính dung lượng xấp xỉ trong FP32 và FP16, chưa tính overhead. Nêu vì sao peak runtime memory có thể lớn hơn nhiều.

**Bài 4 — CNN mobile.** Khi giảm width multiplier từ 1.0 xuống 0.5, những thành phần nào của model thay đổi? Vì sao cần làm tròn channel theo divisor phù hợp phần cứng?

**Bài 5 — Tiny Transformer.** Với sequence length tăng gấp đôi, thành phần attention score/value dense thay đổi xấp xỉ bao nhiêu lần nếu giữ d không đổi? Nêu hai cách giảm chi phí và trade-off.

**Bài 6 — Audio streaming.** Một model audio chạy nhanh nhưng hệ thống phát hiện sự kiện trễ vì phải đợi cửa sổ tín hiệu dài. Bạn sẽ tối ưu những thành phần nào ngoài neural network?

**Bài 7 — Quantization.** PTQ làm accuracy giảm mạnh trên lớp hiếm. Hãy đề xuất cách kiểm tra calibration data, per-channel quantization và QAT; nêu metric cần theo dõi.

**Bài 8 — Pareto benchmark.** Bạn có bốn candidate với accuracy, p95 latency, peak RAM và energy khác nhau. Hãy định nghĩa cách loại candidate vi phạm constraints, xác định candidate bị dominated và chọn model cuối theo yêu cầu sản phẩm.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Thiết bị/SoC, CPU/GPU/NPU, runtime/compiler, operator/dtype support, input shape, batch/concurrency, p95 latency, peak RAM, artifact size, energy/thermal budget và quality floor. Batch 1 quan trọng vì batching có thể tăng throughput nhưng không đại diện latency request đơn.
2. Standard: \(56\cdot56\cdot9\cdot32\cdot64\) MACs. Depthwise separable: \(56\cdot56\cdot(9\cdot32+32\cdot64)\) MACs. Latency còn phụ thuộc kernel efficiency, memory traffic, channel alignment và launch overhead.
3. Có \(128\cdot56\cdot56=401.408\) phần tử. FP32 khoảng 1.605.632 bytes (xấp xỉ 1,53 MiB); FP16 khoảng 802.816 bytes (xấp xỉ 0,77 MiB). Peak còn gồm các activation sống đồng thời, workspace, buffers và runtime overhead.
4. Số channels ở các stage giảm, kéo theo parameters, MACs và activation size thay đổi. Channel divisor có thể khớp tile/kernel của accelerator, nhưng phải benchmark và giữ capacity đủ.
5. Thành phần \(L^2d\) tăng xấp xỉ 4 lần. Có thể dùng local/window attention hoặc giảm token count bằng patching/downsampling; trade-off là mất global context hoặc chi tiết.
6. Giảm cửa sổ/hop latency, dùng streaming model/state, temporal convolution causal, overlap processing và tối ưu feature extraction/buffering; đo end-to-end detection delay.
7. Kiểm tra calibration set có đại diện lớp hiếm và activation ranges không; thử per-channel weight quantization, tăng calibration samples, QAT và so macro-F1/per-class recall/NLL cùng accuracy tổng.
8. Trước tiên loại candidate vượt bất kỳ hard constraint nào. Trong số còn lại, candidate bị dominated nếu có candidate khác quality không thấp hơn và latency/RAM/energy không cao hơn, tốt hơn ít nhất một chiều. Chọn trên Pareto frontier theo ưu tiên sản phẩm và xác nhận bằng soak test.

</details>

## Ghi nhớ khi áp dụng

- Thiết kế mô hình nhỏ phải bắt đầu từ target device, runtime và workload.
- Parameter count, MACs, artifact size và peak runtime memory là các đại lượng khác nhau.
- FLOPs thấp không bảo đảm latency thấp; operator coverage, memory traffic, layout và kernel efficiency rất quan trọng.
- Depthwise separable convolution và inverted residual có thể giảm compute, nhưng phải benchmark trên thiết bị.
- Với Transformer, kiểm soát cả embedding dimension và sequence/token length; KV cache có thể chiếm nhiều RAM.
- Với audio/time series, tính cả feature extraction, buffering và streaming delay; với GNN, chú ý irregular memory access.
- Chọn channel alignment, static shapes và operator phổ biến theo compiler/runtime đích.
- Thiết kế INT8-friendly từ đầu, nhưng vẫn cần calibration hoặc QAT và kiểm tra sau export.
- Đo batch 1, p50/p95 latency, peak RAM, energy và thermal behavior trên thiết bị thật.
- Chọn model từ quality-cost Pareto frontier sau khi loại candidate vi phạm constraints.
