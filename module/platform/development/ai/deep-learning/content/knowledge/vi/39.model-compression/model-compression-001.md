# Phân biệt giảm số tham số, giảm FLOPs và giảm thời gian thực thi

> **Chương:** Nén mô hình  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt số lượng tham số, dung lượng lưu trữ, FLOPs/MACs và thời gian thực thi.
2. Giải thích vì sao giảm số tham số không nhất thiết giảm phép tính hoặc latency.
3. Giải thích vì sao giảm FLOPs lý thuyết không đảm bảo tăng tốc trên phần cứng đích.
4. Tính số tham số và MACs gần đúng cho Linear, Convolution và Transformer.
5. Phân biệt unstructured pruning, structured pruning, quantization, low-rank factorization và knowledge distillation.
6. Đánh giá tác động của sparse format, kernel support, memory bandwidth và launch overhead.
7. Thiết kế benchmark latency, throughput, peak memory và end-to-end runtime có thể tái lập.
8. So sánh batch size, input shape, precision và concurrency khi đánh giá mô hình.
9. Chọn mục tiêu nén theo ràng buộc thiết bị và yêu cầu chất lượng.
10. Xây dựng báo cáo Pareto giữa accuracy, model size, FLOPs và runtime.

## 1. Ba câu hỏi khác nhau khi tối ưu mô hình

Khi nói một mô hình đã được nén hoặc tối ưu, cần làm rõ ta đã giảm đại lượng nào. Ba đại lượng thường bị đánh đồng là:

- **Số tham số (parameter count):** có bao nhiêu giá trị học được trong mô hình.
- **Số phép tính (FLOPs hoặc MACs):** mô hình cần bao nhiêu phép toán để xử lý một input theo cách đếm đã định nghĩa.
- **Thời gian thực thi (runtime/latency):** hệ thống thực sự mất bao lâu để tạo output trên phần cứng và phần mềm cụ thể.

Chúng liên quan nhưng không tương đương. Một mô hình ít tham số hơn có thể vẫn thực hiện số phép tính tương tự. Một mô hình có FLOPs thấp hơn có thể chạy chậm hơn vì memory access, kernel launch hoặc phép toán không được phần cứng tối ưu. Ngược lại, compiler fusion có thể giảm latency mà không đổi parameter count hay FLOPs theo cách đếm lý thuyết.

### 1.1. Ví dụ trực quan

Xét một phép nhân ma trận lớn:
- Nếu loại bỏ một nửa trọng số bằng unstructured pruning nhưng vẫn lưu và chạy tensor dense, kernel dense có thể vẫn thực hiện gần như số phép nhân-cộng cũ.
- Nếu chuyển sang INT8, số tham số không đổi nhưng dung lượng weights giảm và phần cứng hỗ trợ integer matrix multiplication có thể chạy nhanh hơn.
- Nếu fuse nhiều phép toán thành một kernel, số tham số và FLOPs gần như giữ nguyên nhưng giảm overhead gọi kernel và ghi/đọc tensor trung gian.
- Nếu thay một layer rộng bằng hai layer low-rank, số tham số và MACs có thể giảm, nhưng hai kernel nhỏ đôi khi chạy chậm hơn một kernel lớn.

Vì vậy, cần đo cả ba đại lượng và chất lượng dự đoán.

## 2. Parameter count là gì?

Parameter count là tổng số phần tử học được trong các tensor parameter của mô hình. Với các layer phổ biến:

### 2.1. Linear layer

Một Linear layer nhận input dimension \(I\), output dimension \(O\), có bias:

\[
N_{\mathrm{param}}=I\times O+O.
\]

Nếu không có bias:

\[
N_{\mathrm{param}}=I\times O.
\]

Ví dụ Linear 1024 → 1024 có:

\[
1024^2+1024=1{,}049{,}600
\]

tham số nếu có bias.

### 2.2. Convolution layer

Với Conv2D có:
- Input channels \(C_{\mathrm{in}}\).
- Output channels \(C_{\mathrm{out}}\).
- Kernel \(K_h\times K_w\).
- Groups \(G\).
- Bias tùy chọn.

Số tham số:

\[
N_{\mathrm{param}}=
C_{\mathrm{out}}\times
\frac{C_{\mathrm{in}}}{G}\times K_h\times K_w
+
\mathbb{1}_{\mathrm{bias}}C_{\mathrm{out}}.
\]

Stride, padding và input resolution không làm đổi số tham số của layer, nhưng ảnh hưởng số phép tính.

### 2.3. Embedding layer

Embedding với vocabulary size V và dimension D có:

\[
N_{\mathrm{param}}=V\times D.
\]

Bảng embedding có thể chiếm phần lớn parameter count dù mỗi lần inference chỉ truy cập một số hàng. Đây là ví dụ rõ ràng cho thấy số tham số và số phép tính trên một input không luôn tỷ lệ trực tiếp.

### 2.4. Parameter count trong toàn mô hình

Có thể tính tổng bằng cách cộng số phần tử của các parameter tensors. Cần lưu ý:
- Tied weights có thể dùng chung storage.
- Frozen parameters vẫn là parameters và vẫn chiếm memory.
- Buffer như running mean/variance của BatchNorm thường không phải trainable parameters.
- Một số kiến trúc có parameter sharing hoặc conditional experts.
- Parameter count không cho biết dtype hay dung lượng file.

## 3. Từ parameter count đến model size

Dung lượng weights thô phụ thuộc số tham số và số bytes mỗi tham số:

\[
M_{\mathrm{weights}}=
N_{\mathrm{param}}\times b_{\mathrm{element}}.
\]

Ví dụ 100 triệu tham số:
- FP32: khoảng 400 MB thập phân.
- FP16/BF16: khoảng 200 MB.
- INT8 lý tưởng: khoảng 100 MB.
- INT4 lý tưởng: khoảng 50 MB.

Đây là dung lượng weights thuần. File checkpoint có thể chứa thêm:
- Optimizer states.
- Master weights.
- Quantization scales/zero-points.
- Sparse indices.
- Metadata.
- EMA weights.
- Configuration và tokenizer.

Do đó, phải phân biệt model weights size, checkpoint file size và resident memory khi inference.

### 3.1. Giảm tham số và giảm file size

Giảm parameter count thường giúp giảm storage, nhưng có ngoại lệ:
- Sparse weights cần lưu cả giá trị khác 0 và vị trí/index.
- Một mô hình nhỏ hơn nhưng dùng dtype rộng hơn có thể có file lớn hơn.
- Quantization metadata làm tăng dung lượng.
- Nhiều tensor nhỏ có thể có serialization overhead.
- Shared parameters có thể được lưu theo cách phụ thuộc định dạng checkpoint.

### 3.2. Model size và memory footprint

Khi load model, runtime có thể tạo:
- Tensor weights trên device.
- Quantized packed weights.
- Dequantization buffers.
- Workspace.
- Runtime metadata.

Một checkpoint 2 GB không đồng nghĩa inference chỉ cần đúng 2 GB GPU memory. Cần đo memory sau load và trong workload thật.

## 4. FLOPs và MACs

FLOPs là số floating-point operations theo một quy ước đếm. MAC (multiply-accumulate) là một phép nhân cộng dồn:

\[
y\leftarrow y+xw.
\]

Một MAC thường được tính là 2 FLOPs: một phép nhân và một phép cộng. Tuy nhiên, một số công cụ hoặc tài liệu gọi một MAC là một operation. Vì vậy khi báo cáo, phải ghi rõ quy ước.

### 4.1. Linear layer

Với input shape \((B,I)\), output dimension O:

\[
\mathrm{MACs}=B\times I\times O.
\]

Theo quy ước 2 FLOPs/MAC:

\[
\mathrm{FLOPs}\approx2BIO.
\]

Bias addition và activation thường được bỏ qua trong phép ước lượng sơ bộ; với workload rất nhỏ, các operation phụ có thể ảnh hưởng runtime đáng kể.

### 4.2. Convolution layer

Với output spatial size \(H_o\times W_o\):

\[
\mathrm{MACs}=
B H_o W_o C_{\mathrm{out}}
\left(\frac{C_{\mathrm{in}}}{G}\right)
K_hK_w.
\]

Theo quy ước 2 FLOPs/MAC:

\[
\mathrm{FLOPs}\approx2\times\mathrm{MACs}.
\]

Parameter count của convolution không phụ thuộc \(H_o,W_o\), nhưng FLOPs tăng theo kích thước feature map.

### 4.3. FLOPs phụ thuộc input shape

Cùng một checkpoint có thể có FLOPs khác nhau khi:
- Ảnh có độ phân giải khác.
- Sequence length khác.
- Audio duration khác.
- Graph có số node/edge khác.
- Batch size khác.

Vì vậy, FLOPs phải đi kèm input shape và batch size.

### 4.4. FLOPs không phải runtime

FLOPs chỉ đếm lượng phép toán theo quy ước. Runtime còn phụ thuộc:
- FLOPs/second thực tế của thiết bị.
- Memory bandwidth.
- Cache locality.
- Parallelism và occupancy.
- Kernel implementation.
- Precision.
- Tensor layout.
- Kernel launch overhead.
- Data transfer và preprocessing.

Một mô hình ít FLOPs hơn không nhất thiết có latency thấp hơn.

## 5. Runtime: latency và throughput

**Latency** là thời gian cần để xử lý một input hoặc request. **Throughput** là lượng công việc hoàn thành trên một đơn vị thời gian.

Ví dụ:
- Latency: 12 ms/request.
- Throughput: 800 requests/second trong một cấu hình batching/concurrency cụ thể.

Hai chỉ số này có thể đánh đổi. Tăng batch size có thể tăng throughput tổng nhưng làm mỗi request phải chờ batch đầy và tăng latency.

### 5.1. Các loại latency

- **Model latency:** chỉ đo forward của model.
- **Device latency:** đo thời gian thực thi trên GPU/accelerator.
- **End-to-end latency:** gồm decode, preprocessing, host-to-device transfer, model, post-processing và response.
- **Queueing latency:** thời gian request chờ trước khi được xử lý.

Ứng dụng real-time thường cần p95/p99 latency, không chỉ mean.

### 5.2. Throughput

Throughput thường được đo bằng:
- Images/second.
- Tokens/second.
- Audio seconds processed per second.
- Graphs/nodes/edges per second.
- Requests/second.

Cần báo batch size, concurrency, input shape và thời gian warm-up. Throughput không thể so sánh công bằng nếu workload khác nhau.

### 5.3. Runtime phụ thuộc phần cứng và phần mềm

Một phép toán có thể rất nhanh trên GPU hỗ trợ tensor cores nhưng chậm trên CPU. Một sparse kernel có thể tốt trên phần cứng hỗ trợ sparsity nhưng chậm hơn dense kernel trên GPU khác.

Cùng model và FLOPs nhưng runtime thay đổi theo:
- CPU/GPU/NPU.
- Compute capability.
- Driver và runtime.
- PyTorch/CUDA/cuDNN version.
- Compiler và graph capture.
- Kernel library.
- Memory layout.

Không có một runtime phổ quát chỉ suy ra từ parameter count hoặc FLOPs.

## 6. Ví dụ cùng layer, ba chỉ số

Xét Linear 1024 → 1024, có bias, một mẫu input:

- Parameter count: 1.049.600.
- MACs: \(1024\times1024=1.048.576\).
- FLOPs theo quy ước 2 FLOPs/MAC: khoảng 2.097.152, chưa kể bias/activation.

Nếu batch size tăng từ 1 lên 32:
- Parameter count không đổi.
- MACs/FLOPs của mỗi batch tăng 32 lần.
- Runtime không nhất thiết tăng đúng 32 lần vì GPU tận dụng parallelism và batch lớn hiệu quả hơn, nhưng latency/request có thể tăng.

Đây là ví dụ đơn giản cho thấy ba chỉ số cần được ghi riêng.

## 7. Giảm số tham số bằng pruning

Pruning loại bỏ hoặc làm bằng zero một phần weights, channels, heads hoặc structures.

### 7.1. Unstructured pruning

Unstructured pruning đặt các trọng số riêng lẻ về zero dựa trên tiêu chí như magnitude:

\[
w_i=0\quad \text{nếu } |w_i| \text{ nhỏ theo ngưỡng/chọn lọc}.
\]

Ưu điểm:
- Linh hoạt.
- Có thể đạt sparsity cao.
- Có thể giữ accuracy tốt sau fine-tuning.

Hạn chế:
- Shape tensor thường không đổi.
- Dense GEMM/Conv kernel vẫn xử lý tensor dense nếu không dùng sparse representation/kernel.
- Sparse index storage có overhead.
- Pattern truy cập không đều có thể kém cache-friendly.

Vì vậy unstructured pruning có thể giảm số nonzero parameters mà không giảm dense FLOPs hoặc runtime.

### 7.2. Structured pruning

Structured pruning loại bỏ cấu trúc hoàn chỉnh:
- Channels.
- Filters.
- Attention heads.
- Neurons.
- Blocks.
- Layers.

Khi xóa channel và sửa shape các layer kế tiếp, dense kernels có thể thực sự nhỏ hơn, từ đó giảm parameters và FLOPs.

Ví dụ giảm output channels của convolution từ 128 xuống 96 làm giảm kích thước output và thường giảm phép tính ở layer đó cùng các layer phụ thuộc.

### 7.3. Sparsity không đồng nghĩa speedup

Sparsity ratio:

\[
s=1-\frac{N_{\mathrm{nonzero}}}{N_{\mathrm{total}}}.
\]

Sparsity 80% chỉ nói 80% entries bằng zero theo định nghĩa. Muốn tăng tốc cần:
- Sparse format phù hợp.
- Kernel hỗ trợ pattern đó.
- Kích thước đủ lớn để bù overhead.
- Phần cứng có khả năng khai thác sparsity.
- Pattern không làm mất locality quá nhiều.

Một sparse tensor có thể chiếm ít storage hơn nhưng chạy chậm hơn dense tensor.

### 7.4. Structured sparsity như N:M

Một số accelerator hỗ trợ pattern sparsity có cấu trúc, ví dụ N:M, trong đó mỗi nhóm M phần tử chỉ giữ N phần tử khác zero. Cần tuân thủ pattern và datatype/kernel được hỗ trợ. Không thể giả định mọi tỷ lệ sparsity đều được phần cứng tăng tốc.

## 8. Giảm số tham số bằng low-rank factorization

Một ma trận trọng số \(W\in\mathbb R^{m\times n}\) có thể được xấp xỉ:

\[
W\approx AB,
\]

với \(A\in\mathbb R^{m\times r}\), \(B\in\mathbb R^{r\times n}\), rank r nhỏ hơn min(m,n).

Số tham số:
- Ma trận gốc: \(mn\).
- Hai ma trận factor: \(mr+rn=r(m+n)\).

Giảm parameter khi:

\[
r(m+n)<mn.
\]

### 8.1. Tác động đến phép tính

Một phép nhân với W ban đầu cần khoảng \(mn\) MACs cho mỗi vector input. Dùng hai factor cần khoảng \(r(m+n)\) MACs. Nếu r đủ nhỏ, cả parameters và MACs có thể giảm.

Tuy nhiên, hai phép nhân nhỏ có thể tạo thêm kernel launch và memory traffic. Runtime thực tế phải benchmark.

### 8.2. Convolution factorization

Convolution có thể được factor thành spatial và channel operations hoặc dùng depthwise separable convolution. Những kiến trúc này giảm MACs đáng kể trong một số workload, nhưng hiệu năng tùy kernel và layout.

### 8.3. Trade-off approximation

Rank càng thấp, compression càng mạnh nhưng approximation error có thể tăng. Cần fine-tune hoặc distill lại và đo quality trên task đích.

## 9. Giảm model size bằng quantization

Quantization biểu diễn weights/activations bằng precision thấp hơn.

Ví dụ:
- FP32 → FP16/BF16.
- FP32 → INT8.
- FP16/FP32 → INT4 cho weights trong một số kỹ thuật.

### 9.1. Parameter count không đổi

Quantization thường giữ nguyên số phần tử trọng số. Nó giảm bytes/parameter chứ không nhất thiết giảm parameter count.

Ví dụ 1 tỷ weights:
- FP32: khoảng 4 GB.
- INT8 lý tưởng: khoảng 1 GB.
- INT4 lý tưởng: khoảng 0,5 GB.

Cần cộng scales, zero-points, group metadata và alignment.

### 9.2. FLOPs và phép toán integer

FLOPs truyền thống đếm floating-point operations. Khi dùng INT8, model có thể thực hiện integer MACs thay vì floating-point MACs. So sánh FLOPs giữa FP32 và INT8 có thể không phản ánh đúng chi phí phần cứng.

Nên báo:
- Operation type (FP32, BF16, INT8, INT4).
- MACs/ops theo từng loại nếu công cụ hỗ trợ.
- Precision và quantization scheme.
- Latency/throughput đo thực tế.

### 9.3. Quantization có thể nhanh hoặc chậm

Quantization có thể tăng tốc khi:
- Accelerator có integer kernels hiệu quả.
- Tensor shape phù hợp.
- Quantization không thêm quá nhiều conversion overhead.
- Operator được hỗ trợ end-to-end.

Nó có thể không nhanh hơn khi:
- Phần cứng không có integer acceleration.
- Model nhỏ, kernel launch chiếm phần lớn latency.
- Frequent dequantization.
- Một số layer phải fallback về floating point.
- Batch/shape không phù hợp kernel.

### 9.4. PTQ và QAT

- **Post-training quantization (PTQ):** quantize model sau khi train, có thể dùng calibration data.
- **Quantization-aware training (QAT):** mô phỏng quantization effects trong quá trình fine-tuning/training.

Cả hai cần kiểm tra accuracy, calibration và runtime trên backend đích.

## 10. Knowledge distillation và kiến trúc nhỏ

Knowledge distillation huấn luyện student model bắt chước teacher model, thường dùng logits hoặc intermediate representations.

Một objective đơn giản:

\[
\mathcal L=
\alpha\mathcal L_{\mathrm{task}}
+(1-\alpha)T^2
D_{\mathrm{KL}}(
p_T^{\mathrm{teacher}}\|
p_T^{\mathrm{student}}
).
\]

T là temperature; hệ số và cách viết KL phụ thuộc convention của implementation.

### 10.1. Distillation không tự bảo đảm model nhỏ

Student cần được thiết kế nhỏ hơn:
- Ít layer hơn.
- Hidden dimension nhỏ hơn.
- Ít channels/heads hơn.
- Kiến trúc efficient hơn.

Nếu student có cùng size, distillation có thể cải thiện quality nhưng không nhất thiết nén model.

### 10.2. Distillation tác động các chỉ số

Nếu student có ít parameters hơn, model size có thể giảm. Nếu kiến trúc student có ít phép tính hơn, FLOPs có thể giảm. Runtime vẫn phụ thuộc hardware và kernel; một student quá nhỏ hoặc nhiều operator nhỏ có thể không nhanh như kỳ vọng.

## 11. Kiến trúc hiệu quả: giảm compute ngay từ thiết kế

Một số kiến trúc được thiết kế để giảm phép tính:
- Depthwise separable convolution.
- Bottleneck blocks.
- Grouped convolution.
- Efficient attention.
- Linear attention trong các giả định phù hợp.
- Smaller hidden dimensions.
- Token/patch reduction.
- Conditional computation hoặc early exit.

### 11.1. Depthwise separable convolution

Convolution chuẩn với kernel K×K, Cin input channels, Cout output channels có MACs tỷ lệ:

\[
K^2 C_{\mathrm{in}}C_{\mathrm{out}}H_oW_o.
\]

Depthwise + pointwise có MACs tỷ lệ:

\[
K^2 C_{\mathrm{in}}H_oW_o+
C_{\mathrm{in}}C_{\mathrm{out}}H_oW_o.
\]

Có thể giảm compute đáng kể khi K lớn và Cout lớn. Nhưng runtime còn phụ thuộc tối ưu kernel depthwise trên phần cứng.

### 11.2. Conditional computation

Mixture-of-Experts hoặc early exit có thể chỉ kích hoạt một phần mô hình cho mỗi input. Cần phân biệt:
- Total parameters: toàn bộ experts/branches.
- Active parameters: phần được dùng cho một input.
- Average FLOPs: trung bình theo routing/exit.
- Worst-case FLOPs: mức tối đa.
- Runtime: phụ thuộc load balancing, dispatch và batching.

Một mô hình có total parameter count lớn vẫn có thể có active compute thấp, nhưng serving có thể bị tắc do expert routing và communication.

## 12. Vì sao FLOPs thấp hơn chưa chắc nhanh hơn?

FLOPs là một thành phần của runtime, không phải toàn bộ runtime.

### 12.1. Memory-bound operations

Một operation có ít phép tính nhưng phải đọc/ghi nhiều dữ liệu có thể bị giới hạn bởi memory bandwidth. Ví dụ:
- LayerNorm.
- Elementwise activation.
- Tensor transpose/copy.
- Một số embedding lookups.
- Sparse gather/scatter.

### 12.2. Kernel launch overhead

Mô hình nhỏ hoặc nhiều operation nhỏ có thể chịu overhead launch đáng kể. Thay một operation lớn bằng nhiều operation nhỏ làm FLOPs giảm nhưng số lần launch tăng.

### 12.3. Parallelism và occupancy

GPU cần đủ công việc song song để tận dụng compute units. Một tensor quá nhỏ hoặc shape không thuận lợi có thể không lấp đầy GPU.

### 12.4. Kernel availability

Một phép toán ít FLOPs nhưng không có kernel tối ưu có thể chạy chậm hơn phép toán nhiều FLOPs được thư viện tối ưu sâu.

### 12.5. Data movement

Chuyển dữ liệu CPU↔GPU, giữa GPU hoặc giữa các memory levels có thể chiếm nhiều thời gian. FLOPs của model không bao gồm toàn bộ data transfer.

### 12.6. Roofline intuition

Hiệu năng bị giới hạn bởi compute throughput hoặc memory bandwidth. Arithmetic intensity:

\[
I=\frac{\mathrm{FLOPs}}{\mathrm{Bytes\ moved}}.
\]

Operation có I thấp thường dễ memory-bound; operation có I cao có thể compute-bound nếu tận dụng được phần cứng. Đây là mô hình phân tích gần đúng; cache, fusion và reuse làm thay đổi bytes thực tế.

## 13. Đo runtime đúng cách

Benchmark phải phản ánh workload deployment.

### 13.1. Warm-up

Các lần chạy đầu có thể bao gồm:
- CUDA context initialization.
- Kernel loading.
- cuDNN autotuning.
- Compilation.
- Cache cold start.

Cần warm-up trước khi đo steady-state latency.

### 13.2. Đồng bộ GPU

CUDA execution thường asynchronous. Đo wall-clock quanh lời gọi model mà không synchronize có thể chỉ đo thời gian enqueue kernels, không phải thời gian hoàn tất computation.

Dùng CUDA events hoặc synchronize đúng cách.

### 13.3. Batch size và concurrency

Đo ít nhất:
- Batch 1 nếu cần single-request latency.
- Batch triển khai phổ biến.
- Batch lớn nếu throughput là mục tiêu.
- Concurrency dự kiến trong serving.

Báo rõ latency/request và throughput tổng.

### 13.4. Percentiles

Báo:
- p50.
- p90/p95.
- p99.
- Mean.
- Standard deviation hoặc interval phù hợp.

Tail latency quan trọng trong ứng dụng real-time hoặc service có SLA.

### 13.5. End-to-end

Nếu ứng dụng nhận ảnh/audio/text thô, benchmark cần bao gồm:
- Decode.
- Preprocessing.
- Transfer.
- Inference.
- Post-processing.
- Serialization/response.

Tối ưu model forward không nhất thiết tối ưu end-to-end latency.

## 14. Ví dụ: cùng một mô hình, runtime khác nhau

Giả sử ba phiên bản classifier:

| Phiên bản | Parameters | FLOPs/batch | Latency đo được |
|---|---:|---:|---:|
| A: Dense FP32 | 20 M | 4.0 G | 8.0 ms |
| B: Unstructured sparse, chạy dense kernel | 10 M nonzero | 4.0 G dense path | 8.4 ms |
| C: Structured smaller model | 12 M | 2.2 G | 5.1 ms |

Các số chỉ là ví dụ giả định. Chúng minh họa:
- B giảm nonzero parameters nhưng dense kernel vẫn chạy gần như cùng FLOPs, thậm chí chậm hơn do overhead.
- C giảm shape thực của layer nên FLOPs và latency cùng giảm trong cấu hình đo.

Không được lấy các số ví dụ này làm kỳ vọng phổ quát cho mọi phần cứng.

## 15. Pareto trade-off giữa quality, size, FLOPs và latency

Nén mô hình thường là bài toán đa mục tiêu:

\[
\min
\left(
M_{\mathrm{model}},
F_{\mathrm{inference}},
T_{\mathrm{latency}}
\right)
\]

với ràng buộc chất lượng:

\[
Q(\theta)\ge Q_{\min}.
\]

Một mô hình Pareto-optimal là mô hình mà không thể cải thiện một mục tiêu mà không làm xấu ít nhất một mục tiêu khác trong tập lựa chọn.

### 15.1. Vì sao cần Pareto frontier?

- Mô hình nhỏ nhất có thể quá chậm.
- Mô hình FLOPs thấp nhất có thể kém accuracy.
- Mô hình latency thấp nhất có thể dùng nhiều memory hơn.
- Mô hình có accuracy cao nhất có thể vượt power budget.

Chọn mô hình cần dựa vào ràng buộc thật: latency SLA, memory, energy, throughput, quality và thiết bị.

### 15.2. Báo cáo nhiều chỉ số

Một bảng model comparison tối thiểu:

| Model | Params | Weight size | MACs/FLOPs | Latency p50/p95 | Throughput | Quality |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | ... | ... | ... | ... | ... | ... |
| Pruned | ... | ... | ... | ... | ... | ... |
| Quantized | ... | ... | ... | ... | ... | ... |
| Student | ... | ... | ... | ... | ... | ... |

Nêu batch, input shape, precision, device và software version cùng bảng.

## 16. Ví dụ PyTorch: đếm parameters và model tensor bytes

~~~python
import torch

def count_parameters(model):
    total = sum(parameter.numel() for parameter in model.parameters())
    trainable = sum(
        parameter.numel()
        for parameter in model.parameters()
        if parameter.requires_grad
    )
    return {
        "total_parameters": total,
        "trainable_parameters": trainable,
    }


def model_tensor_bytes(model):
    parameter_bytes = sum(
        parameter.numel() * parameter.element_size()
        for parameter in model.parameters()
    )
    buffer_bytes = sum(
        buffer.numel() * buffer.element_size()
        for buffer in model.buffers()
    )
    return {
        "parameter_bytes": parameter_bytes,
        "buffer_bytes": buffer_bytes,
        "total_tensor_bytes": parameter_bytes + buffer_bytes,
    }


# model = ...
# print(count_parameters(model))
# print(model_tensor_bytes(model))
~~~

Các hàm trên đếm tensor parameters và buffers của model object. Chúng không đo optimizer state, activation, allocator overhead hoặc checkpoint serialization. Parameter sharing/tied weights có thể cần kiểm tra storage alias nếu muốn ước lượng dung lượng resident duy nhất thật chính xác.

## 17. Ví dụ tính MACs cho Linear và Conv2D

~~~python
def linear_macs(batch, input_dim, output_dim):
    return batch * input_dim * output_dim


def conv2d_macs(
    batch,
    out_height,
    out_width,
    in_channels,
    out_channels,
    kernel_height,
    kernel_width,
    groups=1,
):
    return (
        batch
        * out_height
        * out_width
        * out_channels
        * (in_channels // groups)
        * kernel_height
        * kernel_width
    )


macs = linear_macs(
    batch=8,
    input_dim=1024,
    output_dim=512,
)

approx_flops = 2 * macs
print("MACs:", macs)
print("Approx FLOPs:", approx_flops)
~~~

Đây là công thức cho dense Linear/Conv operations. Bỏ qua bias, activation, normalization và các phép toán phụ. Cần kiểm tra output shape thực và groups đúng với layer.

## 18. PyTorch: benchmark latency và throughput

Ví dụ dưới đây đo inference CUDA ở một batch cố định. Warm-up trước, dùng CUDA events để đo thời gian device, đồng bộ để lấy kết quả.

~~~python
import torch

@torch.inference_mode()
def benchmark_cuda(model, inputs, warmup=30, iterations=100):
    model.eval()
    device = inputs.device

    if device.type != "cuda":
        raise ValueError("This benchmark expects CUDA inputs")

    for _ in range(warmup):
        _ = model(inputs)

    torch.cuda.synchronize(device)

    start = torch.cuda.Event(enable_timing=True)
    end = torch.cuda.Event(enable_timing=True)

    start.record()
    for _ in range(iterations):
        _ = model(inputs)
    end.record()

    torch.cuda.synchronize(device)

    total_ms = start.elapsed_time(end)
    latency_ms = total_ms / iterations
    batch_size = inputs.shape[0]
    throughput = batch_size * iterations / (total_ms / 1000.0)

    return {
        "average_device_ms_per_batch": latency_ms,
        "samples_per_second": throughput,
    }
~~~

Đoạn code trả average device time cho một batch shape cố định. Nó không tạo phân phối p95/p99 và không bao gồm decode/preprocessing/queueing. Nếu cần single-request latency, hãy benchmark batch size 1; nếu cần tail latency, thu nhiều lần đo riêng với quy trình đồng bộ đã mô tả.

### 18.1. Đo peak memory

~~~python
@torch.inference_mode()
def benchmark_peak_memory(model, inputs):
    model.eval()
    device = inputs.device

    if device.type != "cuda":
        raise ValueError("This benchmark expects CUDA inputs")

    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats(device)
    torch.cuda.synchronize(device)

    _ = model(inputs)
    torch.cuda.synchronize(device)

    return {
        "allocated_bytes": torch.cuda.memory_allocated(device),
        "reserved_bytes": torch.cuda.memory_reserved(device),
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(device),
        "peak_reserved_bytes": torch.cuda.max_memory_reserved(device),
    }
~~~

Empty cache ở đây chỉ dùng trước phép đo độc lập để kiểm soát trạng thái allocator; không nên gọi mỗi inference iteration trong production. Peak memory cần đo trên input shape và concurrency đại diện.

## 19. Công cụ profiling FLOPs

Có nhiều công cụ ước lượng operation count, ví dụ profiler hoặc thư viện phân tích graph. Cần kiểm tra:
- Operator nào được hỗ trợ.
- FLOPs hay MACs đang được đếm.
- Bias/activation có tính không.
- Dynamic control flow có được tính đúng không.
- Custom CUDA kernels có được nhận diện không.
- Batch size và input shape có khớp không.

Một số profiler chỉ ước lượng FLOPs cho một tập operator phổ biến. FLOPs không được ghi nhận không có nghĩa operation không tốn compute.

### 19.1. PyTorch profiler

PyTorch profiler có thể thu trace CPU/CUDA và một số FLOPs estimate cho operator được hỗ trợ. Kết quả nên được xem là profile theo implementation và phiên bản, không phải con số tuyệt đối cho mọi operator.

Dùng profiler để xác định:
- Operator nào chiếm thời gian.
- CPU/GPU idle.
- Kernel launch count.
- Memory allocations.
- Communication.
- Input pipeline stalls.

### 19.2. Không benchmark bằng một công cụ duy nhất

Kết hợp:
- Công thức analytic cho layer.
- Graph/operator profiler.
- Device benchmark.
- End-to-end benchmark.
- Memory profile.
- Quality evaluation.

Các nguồn số liệu trả lời những câu hỏi khác nhau.

## 20. Đánh giá nén theo modality

### 20.1. Ảnh

Cần báo:
- Parameters.
- MACs/FLOPs ở resolution xác định.
- Latency theo batch/resolution.
- Throughput.
- Peak memory.
- Accuracy/AP/IoU theo task.

Structured channel pruning có thể giảm convolution dimensions. Unstructured pruning chỉ tăng tốc nếu sparse kernels và hardware support phù hợp.

### 20.2. Âm thanh

Input duration, sample rate, chunk length và streaming context ảnh hưởng FLOPs/runtime. Cần đo:
- Real-time factor.
- Latency mỗi chunk.
- Throughput theo audio seconds/second.
- WER/CER hoặc event metrics.
- Peak memory theo duration.

Model size nhỏ nhưng chunk processing hoặc overlap quá lớn có thể làm end-to-end latency cao.

### 20.3. Văn bản và language models

Cần báo:
- Parameters và weight bytes.
- FLOPs theo sequence length.
- KV cache bytes.
- Prefill latency.
- Decode latency/token.
- Tokens/second.
- Context length và concurrency.

Quantization giảm weight bytes; GQA/MQA có thể giảm KV cache; speculative decoding có thể cải thiện throughput/latency trong một số điều kiện nhưng thêm compute cho draft model.

### 20.4. Chuỗi thời gian

Số channel, context length, forecast horizon và patching strategy ảnh hưởng compute. Cần báo:
- MACs theo input length.
- Latency theo horizon.
- Throughput theo series.
- Memory theo batch và channel count.
- MAE/RMSE hoặc metric forecast phù hợp.

### 20.5. Đồ thị

GNN runtime phụ thuộc node count, edge count, degree distribution và sampling. Parameter count có thể nhỏ nhưng graph aggregation tốn nhiều memory movement và scatter/gather. Cần báo:
- Nodes/edges mỗi batch.
- Neighbor fanout.
- MACs ước lượng.
- Sampling time.
- Model forward time.
- End-to-end graph pipeline latency.

## 21. Thiết kế benchmark công bằng

Khi so sánh baseline và compressed model, cần cố định hoặc công bố:
- Dataset và split.
- Input shape/resolution/context.
- Batch size và concurrency.
- Hardware.
- Driver/runtime/framework versions.
- Precision và kernel backend.
- Warm-up.
- Number of repetitions.
- Model eval mode.
- Preprocessing/post-processing.
- Compilation/autotuning state.
- Quality metric và acceptance threshold.

### 21.1. So sánh same-workload

Đo tất cả model trên cùng input fixtures và cùng hardware. Nếu một model dùng batch 1 và model khác batch 32, latency/throughput không thể so trực tiếp.

### 21.2. So sánh best-deployment configuration

Có thể tối ưu mỗi model theo cấu hình triển khai riêng, nhưng phải công bố rõ. Khi đó so sánh phản ánh best achievable deployment, không cô lập riêng tác động của phương pháp nén.

Nên có hai bảng:
- Controlled comparison: cùng cấu hình.
- Best deployment: cấu hình tốt nhất đã tuning cho từng model.

### 21.3. Chất lượng sau nén

Báo:
- Absolute metric.
- Relative degradation.
- Confidence interval.
- Per-class/per-domain slices.
- Calibration nếu confidence được dùng.
- Failure modes mới sau nén.

Một model nhanh hơn nhưng làm tăng lỗi ở nhóm quan trọng có thể không chấp nhận được.

## 22. Chọn phương pháp theo mục tiêu

| Mục tiêu chính | Phương pháp nên khảo sát | Điều cần xác minh |
|---|---|---|
| Giảm file/weight memory | Quantization, pruning, weight sharing | Metadata, runtime memory |
| Giảm dense FLOPs | Structured pruning, low-rank, efficient architecture | Shapes và operation count thực |
| Giảm nonzero weights | Unstructured pruning | Sparse format/kernel support |
| Giảm latency | Quantization backend, fusion, compilation, structured pruning | Device benchmark |
| Giảm KV cache | GQA/MQA, cache quantization | Decode quality và cache implementation |
| Giảm student size | Knowledge distillation | Quality và actual runtime |
| Giảm peak activation memory | Chunking, efficient attention, activation checkpointing | Training/inference memory |
| Tăng throughput | Batching, kernels, parallelism | Latency SLA và concurrency |

### 22.1. Chọn theo thiết bị

- Mobile/edge: model size, memory bandwidth, NPU operators, energy và cold-start quan trọng.
- GPU server: tensor core utilization, batching, kernel fusion và throughput quan trọng.
- CPU: vectorization, cache locality, thread scheduling và operator support quan trọng.
- Browser/runtime hạn chế: download size, startup latency và supported operators quan trọng.

Không có một phương pháp nén tốt nhất cho mọi thiết bị.

## 23. Những lỗi thường gặp khi báo cáo model compression

| Nhận định sai | Vì sao không đúng | Cách báo chính xác |
|---|---|---|
| Params giảm 50% nghĩa là latency giảm 50% | Runtime không tỷ lệ tuyến tính với params | Đo latency trên target hardware |
| Sparsity 90% nghĩa là FLOPs giảm 90% | Dense kernel vẫn tính zero entries | Báo effective sparse ops và kernel |
| FLOPs thấp hơn luôn nhanh hơn | Memory/launch/parallelism có thể bottleneck | Profile device và end-to-end |
| INT8 giảm parameter count | Số tensor elements không đổi | Báo params và bytes riêng |
| Checkpoint nhỏ nghĩa GPU memory nhỏ | Workspace, buffers và activations còn lại | Đo resident/peak memory |
| Batch lớn tăng throughput nên latency tốt hơn | Per-request latency/queueing có thể tăng | Báo cả latency và throughput |
| FLOPs profiler là ground truth | Operator support và convention khác nhau | Nêu tool/version/convention |
| Model nhỏ hơn luôn ít năng lượng hơn | Runtime, memory traffic và utilization ảnh hưởng energy | Đo energy/power nếu là mục tiêu |

## 24. Bài tập tự kiểm tra

### Bài 1 — Ba chỉ số của Linear layer

Một Linear layer có input dimension 2048, output dimension 1024 và bias.

1. Tính parameter count.
2. Tính MACs cho batch size 8.
3. Tính FLOPs theo quy ước 2 FLOPs/MAC.
4. Nếu chuyển weights từ FP32 sang INT8, chỉ số nào chắc chắn không đổi?

### Bài 2 — Pruning và latency

Một model có 100 triệu weights. Unstructured pruning đặt 80% weights về zero nhưng giữ dense tensor và dùng dense GEMM.

1. Nonzero parameter count còn bao nhiêu?
2. Dense kernel FLOPs có nhất thiết giảm không?
3. Vì sao latency có thể không giảm hoặc tăng?
4. Cần thay đổi gì để sparse execution có cơ hội tăng tốc?

### Bài 3 — Low-rank factorization

Một ma trận W có shape 2048×2048 được xấp xỉ bởi hai ma trận rank r=256.

1. Tính số tham số ma trận gốc.
2. Tính số tham số của hai factor.
3. Tính tỷ lệ parameter reduction.
4. Vì sao vẫn cần benchmark runtime?

### Bài 4 — Quantization

Một model có 500 triệu weights.

1. Tính weight storage lý tưởng ở FP32, INT8 và INT4.
2. Parameter count có đổi không?
3. Nêu ba lý do INT8/INT4 có thể không tăng tốc trên backend cụ thể.

### Bài 5 — FLOPs và runtime

Model A có 2 GFLOPs và latency 4 ms; Model B có 1 GFLOP nhưng latency 6 ms trên cùng thiết bị.

1. Nêu ít nhất bốn nguyên nhân khả dĩ.
2. Cần profile những thành phần nào?
3. Kết luận nào có thể rút ra mà không suy đoán quá mức?

### Bài 6 — Batch size

Một model có latency 5 ms ở batch 1 và throughput 400 samples/s ở batch 16.

1. Vì sao không thể suy ra latency batch 16 bằng 16×5 ms?
2. Vì sao throughput cao hơn có thể đi kèm latency/request cao hơn?
3. Cần báo những chỉ số nào cho deployment?

### Bài 7 — Chọn compression strategy

Ứng dụng mobile bị giới hạn download size và peak memory, nhưng latency hiện tại đã đạt yêu cầu.

1. Ưu tiên phương pháp nào để thử?
2. Có cần tối ưu FLOPs trước không?
3. Cần đo những chỉ số nào sau nén?

### Bài 8 — Thiết kế benchmark

Bạn cần so sánh baseline FP32, INT8 quantized, structured-pruned và distilled student.

Hãy lập protocol gồm:
- Cùng dataset/split và input shape.
- Parameters, weight bytes và checkpoint size.
- MACs/FLOPs với convention rõ.
- Batch 1 latency và batch throughput.
- p50/p95/p99.
- Peak memory và end-to-end timing.
- Device/software/kernel versions.
- Quality degradation và slice metrics.
- Nhiều lần chạy, warm-up và confidence intervals.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Parameter count \(=2048\times1024+1024=2.098.176\). MACs batch 8 \(=8\times2048\times1024=16.777.216\). FLOPs xấp xỉ 33.554.432 theo quy ước 2 FLOPs/MAC. Quantization không đổi số phần tử parameter; bytes mỗi phần tử và operation type thay đổi.

**Bài 2.** Nonzero weights còn 20 triệu. Dense GEMM vẫn xử lý tensor dense nên dense FLOPs không nhất thiết giảm. Index overhead, irregular memory access và sparse kernel kém tối ưu có thể làm chậm. Cần sparse representation và kernel/hardware hỗ trợ pattern đó, hoặc chuyển sang structured pruning để đổi tensor shapes.

**Bài 3.** Ma trận gốc có \(2048^2=4.194.304\) parameters. Hai factor có \(2048\times256+256\times2048=1.048.576\) parameters. Giảm 75%. Runtime vẫn cần đo vì hai phép nhân factor, memory movement và kernel launch có thể khác một phép nhân lớn.

**Bài 4.** FP32: 2 GB; INT8: 0,5 GB; INT4: 0,25 GB theo GB thập phân lý tưởng. Parameter count vẫn 500 triệu. Backend có thể thiếu integer acceleration, phải dequantize nhiều, fallback operator, hoặc tensor shape không phù hợp kernel. Cộng metadata thực tế.

**Bài 5.** Model B có thể memory-bound, nhiều kernel nhỏ, layout không thuận lợi, launch overhead cao hoặc operator không được tối ưu. Profile operator time, memory transfer, kernel launch, CPU preprocessing và synchronization. Chỉ có thể kết luận Model A nhanh hơn trong workload/hardware/configuration đã đo dù FLOPs cao hơn.

**Bài 6.** GPU tận dụng song song tốt hơn với batch lớn nên thời gian batch không tăng tuyến tính theo số mẫu. Tuy nhiên request có thể chờ gom batch hoặc chịu queueing. Báo latency p50/p95/p99 theo request, throughput tổng, batch size, concurrency và end-to-end latency.

**Bài 7.** Ưu tiên quantization, weight sharing hoặc pruning/compact architecture nếu chúng giảm artifact size và resident memory. Không cần tối ưu FLOPs trước nếu latency đã đạt SLA, trừ khi FLOPs ảnh hưởng năng lượng hoặc khả năng mở rộng. Đo download/checkpoint size, load time, peak memory, quality, energy nếu yêu cầu và xác nhận latency không regression.

**Bài 8.** Dùng cùng test fixtures, shape, batch và device; ghi rõ controlled comparison và best deployment config nếu có. Đếm params, bytes, MACs/FLOPs convention, checkpoint size, latency distribution, throughput, peak memory và end-to-end time. Warm-up, lặp nhiều runs, cố định software/kernel versions, báo quality và per-slice degradation. Giữ threshold/selection trên validation và chỉ dùng test cho đánh giá cuối.

## 25. Checklist trước khi công bố kết quả nén mô hình

- [ ] Parameter count được đo trên đúng checkpoint.
- [ ] Trainable và total parameters được phân biệt khi cần.
- [ ] Model weight bytes và checkpoint file size được báo riêng.
- [ ] Dtype/quantization scheme và metadata được ghi rõ.
- [ ] MACs hay FLOPs được định nghĩa nhất quán.
- [ ] Input shape, batch size và sequence length đi kèm operation count.
- [ ] Unstructured sparsity không bị nhầm với sparse execution speedup.
- [ ] Structured pruning đã cập nhật các layer phụ thuộc và tensor shapes.
- [ ] Kernel/backend thực sự hỗ trợ sparse hoặc quantized path.
- [ ] Runtime đo trên đúng hardware/software target.
- [ ] Có warm-up và GPU synchronization đúng.
- [ ] Báo latency p50/p95/p99 và throughput.
- [ ] Phân biệt model latency với end-to-end latency.
- [ ] Peak memory được đo trong workload đại diện/worst-case.
- [ ] Có batch 1 và batch/concurrency triển khai nếu phù hợp.
- [ ] Có accuracy/task quality và slice metrics.
- [ ] Có nhiều lần chạy và phương pháp tổng hợp.
- [ ] Có profiler để xác định compute/memory/launch bottleneck.
- [ ] Có baseline và cùng điều kiện so sánh.
- [ ] Kết luận nêu rõ mục tiêu tối ưu là size, FLOPs, latency, throughput hay energy.
- [ ] Các giới hạn phần cứng và operator support được công bố.

## Kết luận

Giảm số tham số, giảm FLOPs và giảm thời gian thực thi là ba mục tiêu liên quan nhưng khác nhau. Parameter count mô tả số giá trị học được; model size phụ thuộc dtype và cách lưu. FLOPs/MACs mô tả lượng phép tính theo quy ước và input shape. Runtime là kết quả thực tế của model, kernel, phần cứng, memory movement, batching và toàn bộ pipeline.

Unstructured pruning có thể giảm số weights khác zero nhưng không tăng tốc dense kernels. Quantization thường giảm bytes mỗi parameter mà không đổi parameter count; speedup phụ thuộc integer kernels và backend. Structured pruning, low-rank factorization và student distillation có thể giảm cả parameters lẫn compute, nhưng runtime vẫn phải đo. Fusion, compilation và kernel optimization có thể giảm latency mà không thay đổi số parameters hoặc FLOPs lý thuyết.

Một báo cáo compression đáng tin phải nêu riêng parameters, weight/checkpoint size, MACs/FLOPs, latency distribution, throughput, peak memory và quality. Benchmark cần cố định input shape, batch, hardware, precision, software, warm-up và synchronization; đo cả model-only lẫn end-to-end khi ứng dụng yêu cầu. Chỉ sau khi kiểm chứng trên thiết bị đích mới có thể kết luận phương pháp nén thực sự cải thiện mục tiêu triển khai.
