# Ước lượng bộ nhớ cho tham số, optimizer state và activation

> **Chương:** Tối ưu tài nguyên  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân rã bộ nhớ GPU thành tham số, gradient, optimizer state, activation, temporary workspace và overhead.
2. Ước lượng bộ nhớ tham số từ số lượng parameter và số byte mỗi phần tử.
3. Tính bộ nhớ thường gặp của SGD, Momentum và Adam/AdamW, đồng thời nhận ra khác biệt giữa FP32, AMP, BF16 và master weights.
4. Ước lượng activation memory theo batch size, sequence length, hidden dimension và kiến trúc.
5. Giải thích vì sao attention memory có thể tăng theo bình phương sequence length trong cách triển khai materialize attention matrix.
6. Ước lượng KV cache khi suy luận autoregressive.
7. Phân biệt bộ nhớ thường trú với peak memory trong một bước forward/backward.
8. Tính tác động của gradient accumulation, mixed precision, activation checkpointing, FSDP và ZeRO.
9. Thiết kế memory budget cho CNN, Transformer, audio, time series và GNN.
10. Đo allocated/reserved/peak memory trong PyTorch và so sánh dự báo với số đo thực tế.

## 1. Vì sao phải ước lượng bộ nhớ trước khi huấn luyện?

Một mô hình có thể có số lượng tham số vừa phải nhưng vẫn hết bộ nhớ GPU khi huấn luyện. Nguyên nhân là GPU không chỉ lưu weights. Trong training, hệ thống còn phải lưu gradient, optimizer states, activation cần cho backward và các tensor tạm thời của kernel.

Một phép ước lượng sơ bộ giúp trả lời:
- Model có thể chạy trên một GPU không?
- Batch size tối đa khoảng bao nhiêu?
- Cần gradient accumulation hay mixed precision không?
- Có cần sharding hoặc model parallelism không?
- Activation checkpointing có đáng dùng không?
- Inference có đủ chỗ cho KV cache và batch đồng thời không?

Ước lượng là bước lập kế hoạch, không thay thế profiling. Peak memory còn phụ thuộc framework, kernel, allocator, shape thực tế, sequence length, optimizer implementation và phần cứng.

### 1.1. Bộ nhớ không chỉ là số parameter

Ví dụ, một mô hình có 1 tỷ tham số FP32 cần khoảng 4 GB để lưu weights. Nhưng nếu huấn luyện bằng Adam, còn cần gradient và hai moment estimates. Chỉ ba nhóm này đã cần khoảng 12 GB ngoài weights? Cần tính đầy đủ: weights 4 GB, gradients 4 GB, hai moments 8 GB, tổng khoảng 16 GB, chưa gồm activations và overhead.

Vì vậy, nhìn vào số GB của checkpoint không đủ để kết luận mô hình có thể train trên GPU cùng dung lượng.

### 1.2. Training và inference có cấu trúc bộ nhớ khác nhau

Training thường cần:
- Model parameters.
- Gradients.
- Optimizer states.
- Saved activations.
- Temporary workspaces.

Inference thường không cần gradients hay optimizer states, nhưng có thể cần:
- Model parameters.
- Activations tạm thời.
- KV cache cho autoregressive Transformer.
- Buffers phục vụ batching, decoding và runtime.
- Memory cho input/output và serving concurrency.

Một mô hình có thể vừa bộ nhớ khi inference nhưng không vừa khi training.

## 2. Phân rã memory budget

Một cách lập ngân sách tổng quát:

\[
M_{\mathrm{peak}}\approx
M_{\mathrm{params}}+
M_{\mathrm{grads}}+
M_{\mathrm{optim}}+
M_{\mathrm{activations}}+
M_{\mathrm{workspace}}+
M_{\mathrm{communication}}+
M_{\mathrm{runtime}}.
\]

Các thành phần có ý nghĩa:

| Thành phần | Nội dung | Phụ thuộc chính |
|---|---|---|
| Parameters | Weights và biases | Số parameter, dtype |
| Gradients | Gradient của tham số | Số parameter, gradient dtype |
| Optimizer states | Momentum, moments, master weights | Optimizer và precision |
| Activations | Tensor trung gian cần cho backward | Batch, shape, sequence, kiến trúc |
| Workspace | Buffer tạm của kernel/cuDNN/cuBLAS | Operation, shape, algorithm |
| Communication | Buckets, all-gather/reduce buffers | Distributed strategy |
| Runtime | CUDA context, allocator, graph/runtime buffers | Framework, process, GPU |

Đây là phép cộng gần đúng. Một số buffer có thể dùng chung vùng nhớ hoặc được giải phóng theo từng thời điểm; các tensor tạm có thể chồng lấp về lifetime. Vì vậy không phải mọi giá trị cực đại riêng lẻ đều đồng thời xuất hiện. Để ước lượng bảo thủ, cộng các nhóm có khả năng cùng tồn tại; để xác nhận, đo peak trong workload thật.

### 2.1. Đơn vị dung lượng

Trong ước lượng phần cứng, cần phân biệt:
- 1 byte = 8 bit.
- 1 KiB = 1024 bytes.
- 1 MiB = 1024 KiB.
- 1 GiB = 1024 MiB.

Nhà cung cấp phần cứng có thể quảng bá dung lượng theo GB thập phân, trong khi công cụ phần mềm thường hiển thị GiB. Khi so sánh số liệu, ghi rõ đơn vị.

### 2.2. Công thức cơ bản

Với N phần tử, mỗi phần tử chiếm b bytes:

\[
M=N\times b.
\]

Đổi sang GiB:

\[
M_{\mathrm{GiB}}=
\frac{N\times b}{1024^3}.
\]

Với tensor có shape \((d_1,\ldots,d_k)\):

\[
N=\prod_{i=1}^{k}d_i.
\]

Không được nhầm số phần tử với số byte. Một tensor 100 triệu phần tử FP16 cần khoảng 200 MB thập phân, còn FP32 cần khoảng 400 MB.

## 3. Ước lượng bộ nhớ tham số

Mỗi parameter được lưu theo dtype cụ thể. Một ước lượng cơ bản:

\[
M_{\mathrm{params}}=N_{\mathrm{params}}\times b_{\mathrm{param}}.
\]

| Dtype | Số bit | Số byte/phần tử |
|---|---:|---:|
| FP32 | 32 | 4 |
| FP16 | 16 | 2 |
| BF16 | 16 | 2 |
| FP8 | 8 | 1 |
| INT8 | 8 | 1 |
| INT4 | 4 | 0,5 về lý thuyết |

FP8/INT8/INT4 có thể cần scale, zero-point, metadata hoặc padding. Vì vậy memory thực tế của mô hình quantized thường lớn hơn tích số parameter với số byte lý tưởng.

### 3.1. Ví dụ với mô hình 100 triệu tham số

- FP32: \(100\,000\,000\times4=400\,000\,000\) bytes, khoảng 0,373 GiB.
- FP16/BF16: khoảng 0,186 GiB.
- INT8 lý tưởng: khoảng 0,093 GiB.
- INT4 lý tưởng: khoảng 0,047 GiB, chưa tính scale và metadata.

### 3.2. Đếm parameter đúng cách

Cần lấy số parameter thực từ model, không suy ra chỉ từ số layer. Lưu ý:
- Embedding matrices có thể rất lớn.
- Tied weights chỉ nên đếm một lần nếu thực sự dùng chung storage.
- Buffer không phải parameter, ví dụ running statistics của BatchNorm, thường không nằm trong số parameter trainable.
- Một số module có parameter frozen; chúng vẫn chiếm memory dù không có gradient.
- Với Mixture-of-Experts, tổng số expert parameters có thể lớn dù mỗi token chỉ kích hoạt một số expert.

### 3.3. Parameter count và checkpoint size

Checkpoint có thể chứa thêm:
- Optimizer states.
- Scheduler state.
- EMA weights.
- Master weights.
- RNG state.
- Metadata và configuration.

Do đó, kích thước checkpoint không nhất thiết bằng memory weights đang resident trên GPU.

## 4. Gradient memory

Trong training, mỗi parameter trainable thường có gradient tương ứng.

\[
M_{\mathrm{grads}}=
N_{\mathrm{trainable}}\times b_{\mathrm{grad}}.
\]

Nếu parameters và gradients đều FP32, mỗi trainable parameter cần:
- 4 bytes cho parameter.
- 4 bytes cho gradient.

Với 1 tỷ trainable parameters, hai nhóm này cần khoảng 8 GB theo đơn vị thập phân, chưa có optimizer states.

### 4.1. Frozen parameters

Parameter có requires_grad=False thường không cần gradient tensor. Điều này có thể giảm gradient memory khi fine-tuning một phần mô hình.

Tuy nhiên:
- Frozen weights vẫn chiếm bộ nhớ.
- Activations vẫn có thể cần cho gradient của các tầng phía trước hoặc adapter.
- Nếu không có trainable module ở phía trước, một số activation graph có thể không cần giữ.

### 4.2. None gradient và zero gradient

Optimizer có thể xử lý parameter không có gradient khác với parameter có gradient bằng zero. Dùng set_to_none=True có thể giảm một số thao tác và tránh giữ tensor gradient không cần thiết giữa các bước, nhưng hành vi cụ thể phụ thuộc optimizer.

## 5. Optimizer state memory

Optimizer state là phần dễ bị bỏ sót khi ước lượng.

### 5.1. SGD không momentum

SGD cơ bản thường cần parameter và gradient, không cần moment state riêng:

\[
M_{\mathrm{SGD}}\approx
M_{\mathrm{params}}+M_{\mathrm{grads}}.
\]

Với FP32 parameters và FP32 gradients, xấp xỉ 8 bytes cho mỗi trainable parameter.

### 5.2. SGD với momentum

Momentum lưu thêm một buffer cho mỗi parameter:

\[
v_t=\mu v_{t-1}+g_t.
\]

Nếu buffer FP32, cần thêm khoảng 4 bytes/parameter. Tổng ví dụ FP32 parameters + gradients + momentum là khoảng 12 bytes/parameter.

### 5.3. Adam và AdamW

Adam lưu hai moment estimates:

\[
m_t=\beta_1m_{t-1}+(1-\beta_1)g_t,
\]

\[
v_t=\beta_2v_{t-1}+(1-\beta_2)g_t^2.
\]

Nếu parameters, gradients và hai moment states đều FP32:
- Parameters: 4 bytes.
- Gradients: 4 bytes.
- First moment: 4 bytes.
- Second moment: 4 bytes.

Tổng thường dùng để ước lượng ban đầu là khoảng 16 bytes cho mỗi trainable parameter.

AdamW có cơ chế weight decay tách khỏi moment update, nhưng hai moment states vẫn cần bộ nhớ tương tự Adam.

### 5.4. Bảng ước lượng optimizer

Giả sử các state đều lưu FP32 và không có master copy riêng:

| Cấu hình | Parameter | Gradient | Optimizer state | Tổng gần đúng |
|---|---:|---:|---:|---:|
| SGD | 4 B | 4 B | 0 B | 8 B/param |
| SGD + Momentum | 4 B | 4 B | 4 B | 12 B/param |
| Adam/AdamW | 4 B | 4 B | 8 B | 16 B/param |

Đây là baseline accounting, không phải cam kết cho mọi implementation.

### 5.5. Mixed precision và master weights

Có nhiều cách triển khai mixed precision:
- Autocast tính một số operation bằng FP16/BF16 nhưng parameters vẫn FP32.
- Một số framework giữ low-precision model weights cùng FP32 master weights.
- Gradient có thể được lưu FP16/BF16 hoặc FP32.
- Optimizer states thường được giữ FP32 để ổn định.

Ví dụ một cấu hình low-precision model copy + FP32 master + FP32 moments có thể cần:
- Model copy: 2 bytes.
- Gradient: 2 hoặc 4 bytes.
- Master parameter: 4 bytes.
- Adam moments: 8 bytes.

Tổng có thể là 16 hoặc 18 bytes/parameter tùy gradient representation, chưa kể buffer khác. Trong AMP autocast với parameters FP32, weights/gradients/moments có thể vẫn gần 16 bytes/parameter; lợi ích lớn thường đến từ activation và temporary tensors dùng low precision.

Vì vậy không nên mặc định mọi BF16 training chỉ cần 8 bytes/parameter. Hãy kiểm tra implementation, optimizer và parameter dtype thực tế.

## 6. Ước lượng activations

Activation là tensor trung gian sinh ra trong forward pass. Backpropagation cần một phần activation để tính gradient, vì vậy framework thường giữ chúng cho tới khi backward tương ứng hoàn tất.

Activation memory phụ thuộc:
- Batch size B.
- Input shape.
- Số layer L.
- Hidden/channel dimension.
- Sequence length S.
- Number of heads.
- Kernel implementation.
- Có checkpoint/recomputation hay không.
- Những activation nào được autograd lưu.

Với một tensor activation có shape \((B,S,H)\) và dtype chiếm b bytes:

\[
M_{\mathrm{act}}=B\times S\times H\times b.
\]

Đây là kích thước của một tensor, không phải tổng activation memory của cả model. Nếu nhiều layer giữ nhiều tensor trung gian, tổng có thể lớn hơn nhiều lần.

### 6.1. Batch size

Nếu shape và kiến trúc không đổi, activation memory thường tăng gần tuyến tính theo batch size:

\[
M_{\mathrm{act}}\propto B.
\]

Tăng batch từ 8 lên 16 thường làm phần activation theo batch gần gấp đôi. Parameter và optimizer state không tăng theo batch size.

### 6.2. Sequence length

Với Transformer, hidden-state activations thường tăng tuyến tính theo sequence length S. Tuy nhiên, attention implementation materialize ma trận attention có thể cần memory tỷ lệ với \(S^2\).

Vì thế tăng sequence length gấp đôi có thể:
- Gấp đôi một số hidden-state tensors.
- Tăng khoảng bốn lần attention score/probability tensors trong implementation lưu ma trận đầy đủ.

### 6.3. Layer count

Nhiều layer thường có nhiều activation cần giữ cho backward. Nếu mọi layer có shape gần giống nhau, activation memory tăng gần tuyến tính theo số layer, nhưng chi tiết phụ thuộc autograd, fusion, checkpointing và lịch backward.

## 7. Activation trong CNN

Với feature map có shape:

\[
(B,C,H,W),
\]

memory một feature map là:

\[
M=B\times C\times H\times W\times b.
\]

Ví dụ B=16, C=128, H=W=56, dtype FP16:
- Số phần tử: \(16\times128\times56\times56\).
- Memory tensor xấp xỉ 12,25 MiB.

Một CNN có nhiều feature maps, residual branches và skip connections. Không thể chỉ tính activation của layer cuối.

### 7.1. Resolution có tác động mạnh

Nếu chiều cao và chiều rộng cùng tăng gấp đôi, số pixel tăng bốn lần. Activation ở các tầng độ phân giải cao có thể trở thành bottleneck.

### 7.2. Skip connections và U-Net

U-Net giữ feature maps ở encoder để nối với decoder. Các feature maps độ phân giải cao có thể cần lưu lâu, làm activation memory lớn.

Với segmentation, batch size có thể bị giới hạn bởi feature maps ở các tầng đầu dù số parameter không lớn.

### 7.3. Convolution workspace

cuDNN có thể chọn thuật toán convolution cần workspace tạm. Workspace phụ thuộc kernel, shape, precision và thuật toán. Nó không phải parameter hoặc activation lâu dài, nhưng có thể làm peak memory tăng.

## 8. Activation trong Transformer

Với Transformer encoder, hidden states thường có shape:

\[
X\in\mathbb R^{B\times S\times H}.
\]

Một block có thể sinh:
- Input/output hidden states.
- Query, key, value projections.
- Attention scores/probabilities.
- Context tensors.
- MLP intermediate activations.
- Normalization và residual intermediates.

### 8.1. Attention score memory

Với số attention heads h, attention scores thường có shape gần:

\[
(B,h,S,S).
\]

Nếu lưu một tensor FP16:

\[
M_{\mathrm{attn}}=B\times h\times S^2\times2.
\]

Ví dụ B=2, h=32, S=8192:
- Số phần tử: \(2\times32\times8192^2\).
- FP16 memory cho một tensor score khoảng 8 GiB.

Đây chỉ là một tensor attention score; probability tensor hoặc buffer khác có thể làm memory cao hơn. Ví dụ cho thấy vì sao attention matrix đầy đủ trở nên đắt ở sequence dài.

### 8.2. MLP intermediate

Nếu MLP mở rộng hidden size H lên I, thường I có thể lớn hơn H nhiều lần. Một activation có shape:

\[
(B,S,I).
\]

Với I=4H, tensor intermediate có số phần tử gấp bốn hidden-state tensor cùng shape. Gated MLP có thể giữ nhiều nhánh intermediate.

### 8.3. FlashAttention và memory-efficient attention

Các implementation memory-efficient không nhất thiết materialize toàn bộ ma trận \(S\times S\) trong HBM. Chúng chia attention thành tiles và tính theo cách giảm nhu cầu lưu score/probability matrix đầy đủ.

Điều này có thể giảm memory footprint attention đáng kể, nhưng:
- Không làm mọi activation memory biến mất.
- Không xóa chi phí compute của attention.
- Có giới hạn theo dtype, head dimension và kernel.
- Peak memory còn phụ thuộc các operation khác.

Không nên dùng công thức full attention matrix để dự báo chính xác cho mọi FlashAttention implementation; hãy coi đó là upper-bound intuition cho cách materialize attention.

## 9. Activation trong audio và time series

### 9.1. Audio

Audio waveform có thể được biểu diễn thành:
- Sample sequence.
- Spectrogram.
- Mel features.
- Latent frames.
- Chunked tokens.

Nếu sample rate là r và duration là T giây, số sample một channel là \(rT\). Với B samples và C channels, waveform input chứa \(B C r T\) phần tử.

Sau frontend, spectrogram có số frame phụ thuộc window/hop length. Sequence dài trong audio Transformer có thể làm attention memory tăng nhanh.

### 9.2. Chunking

Chia recording thành chunks giảm peak activation theo chunk, nhưng cần xác định:
- Context overlap.
- State giữa các chunks.
- Chunk boundary behavior.
- Cách ghép output.
- Có giữ gradient xuyên chunk hay không.

Nếu huấn luyện truncated sequences, gradient qua chunk boundary có thể bị cắt và ảnh hưởng objective.

### 9.3. Time series

Với tensor \((B,S,C)\), activation đầu vào tỷ lệ với BSC. Patch-based hoặc temporal Transformer tạo token count theo window/stride. Giảm stride làm tăng token count và có thể tăng attention memory theo bình phương số token.

### 9.4. Multi-scale và multi-channel

Nhiều sensor channels, frequency bins hoặc scales có thể tăng hidden dimensions và số tensor trung gian. Cần tính theo shape thực sau preprocessing, không chỉ số feature thô.

## 10. Activation trong GNN

GNN có memory phụ thuộc:
- Số node N.
- Số edge E.
- Hidden dimension H.
- Số message-passing layers L.
- Batch graph size.
- Neighbor sampling fanout.

Một số tensor thường gặp:
- Node embeddings: \(N\times H\).
- Edge messages: có thể tỷ lệ với \(E\times H\).
- Aggregation buffers.
- Sampled neighborhood indices.
- Graph structure tensors.

Với graph lớn, edge message tensors và neighborhood expansion có thể vượt memory node embeddings.

### 10.1. Neighbor explosion

Nếu mỗi node sample k neighbors qua L hops, số node tiềm năng tăng nhanh theo fanout. Với fanout cố định k mỗi hop, số node trong neighborhood có thể tăng theo cấp số nhân gần đúng \(1+k+k^2+\cdots+k^L\), trước khi xét trùng lặp và graph structure.

### 10.2. Graph sampling

Neighbor sampling, cluster sampling hoặc subgraph mini-batches giảm số node/edge mỗi bước. Tuy nhiên cần cân nhắc:
- Sampling variance.
- Duplicate nodes.
- Communication giữa partitions.
- Bias do cắt neighborhood.
- Peak memory của batch graph lớn nhất.

### 10.3. Graph size skew

Một batch chứa một graph rất lớn có thể làm OOM dù batch trung bình nhỏ. Nên theo dõi distribution của node/edge counts và bucket hoặc batch theo size.

## 11. Training memory và inference memory

### 11.1. Training

Một mô hình train thường giữ:
- Parameters.
- Gradients.
- Optimizer states.
- Activations cho backward.
- Temporary workspaces.

### 11.2. Inference

Inference thường không giữ gradients và optimizer states. Dùng inference mode/no_grad giúp tránh xây autograd graph, giảm memory.

Tuy vậy, inference memory còn tăng theo:
- Batch size.
- Input resolution/sequence length.
- Number of concurrent requests.
- KV cache.
- Beam width hoặc số candidate khi decoding.
- Temporary buffers.

### 11.3. KV cache cho autoregressive Transformer

Trong autoregressive decoding, model lưu key và value của các token trước để không tính lại toàn bộ prefix.

Ước lượng đơn giản:

\[
M_{\mathrm{KV}}\approx
2\times L\times B\times S\times n_{\mathrm{kv}}\times d_{\mathrm{head}}\times b,
\]

trong đó:
- 2 là key và value.
- L là số layer.
- B là batch/concurrent sequences.
- S là số token đã cache.
- \(n_{\mathrm{kv}}\) là số KV heads.
- \(d_{\mathrm{head}}\) là head dimension.
- b là bytes mỗi phần tử.

Với multi-head attention thông thường, số KV heads có thể bằng số query heads. Grouped-query attention hoặc multi-query attention giảm số KV heads và do đó giảm cache.

### 11.4. Beam search và concurrency

Beam search có thể nhân số sequence state/cache theo beam width. Serving nhiều request cùng lúc làm KV cache tăng theo tổng token đang hoạt động, không chỉ một request.

Cần lập budget theo p95/p99 context length và concurrency mục tiêu, không chỉ context length trung bình.

## 12. Ví dụ tính bộ nhớ cho AdamW

Giả sử mô hình có 1 tỷ trainable parameters, FP32 parameter/gradient và hai Adam moments FP32. Bỏ qua activations và overhead:

- Parameters: \(1B\times4\) bytes = 4 GB.
- Gradients: \(1B\times4\) bytes = 4 GB.
- First moment: \(1B\times4\) bytes = 4 GB.
- Second moment: \(1B\times4\) bytes = 4 GB.

Tổng:

\[
M\approx16\text{ GB}
\]

theo GB thập phân, tương đương khoảng 14,90 GiB.

Đây là phần model states của một bản sao đầy đủ. Activation memory và workspace còn phải cộng thêm.

### 12.1. Mô hình 7 tỷ tham số

Với cùng giả định:

\[
7\times10^9\times16
=112\times10^9\text{ bytes}.
\]

Tức khoảng 112 GB thập phân, hay khoảng 104,3 GiB, chỉ cho parameters, gradients và Adam moments. Một GPU 80 GiB không thể chứa đầy đủ các state này theo cấu hình giả định, ngay cả trước khi tính activations.

Có thể cần sharding, optimizer khác, parameter-efficient tuning hoặc model parallelism.

### 12.2. BF16 không tự động giảm toàn bộ model-state memory một nửa

Nếu dùng autocast BF16 nhưng model parameters và optimizer states vẫn FP32, model-state memory có thể vẫn gần 16 bytes/parameter. Activations và một số temporary tensors giảm đáng kể, nhưng weights/gradients/states phụ thuộc implementation.

Nếu framework giữ BF16 model copy cùng FP32 master parameters và FP32 moments, cần cộng tất cả các bản sao đó. Hãy kiểm tra dtype thực tế của parameter, gradient và optimizer state sau vài bước train.

## 13. Ví dụ tính Transformer attention memory

Giả sử:
- Batch B=4.
- Attention heads h=16.
- Sequence length S=4096.
- Attention score dtype FP16, 2 bytes.

Một tensor attention score cần:

\[
4\times16\times4096^2\times2
\]

bytes, khoảng 2 GiB.

Nếu implementation còn lưu attention probabilities hoặc intermediate tensors khác, memory tăng thêm. Nếu dùng memory-efficient attention, full score matrix có thể không được materialize trong HBM.

### 13.1. Tăng sequence length

Nếu tăng S từ 4096 lên 8192:
- Hidden-state memory tăng khoảng 2 lần.
- Full attention matrix memory tăng khoảng 4 lần.

Đây là lý do context length là một trong các yếu tố quyết định memory của Transformer.

## 14. Gradient accumulation và micro-batch

Gradient accumulation chia batch lớn thành nhiều micro-batches và cộng dồn gradient trước optimizer step.

Nếu local micro-batch size là b và accumulation steps A:

\[
B_{\mathrm{effective}}=b\times A
\]

trên một process; với data-parallel degree D:

\[
B_{\mathrm{global}}=b\times A\times D.
\]

### 14.1. Thành phần nào giảm?

Giảm micro-batch size thường giảm:
- Activation memory.
- Một số temporary tensors theo batch.
- Per-step input/output buffers.

Không giảm trực tiếp:
- Parameter memory.
- Optimizer states.
- Gradient tensor memory, nếu vẫn giữ gradient của toàn bộ parameters.

Gradient accumulation có thể giúp vừa bộ nhớ, nhưng không làm mô hình có optimizer states nhỏ hơn.

### 14.2. Trade-off

- Nhiều micro-steps hơn.
- Có thể tăng thời gian wall-clock.
- Có thể giảm communication nếu dùng no_sync đúng cách trong DDP.
- BatchNorm nhìn thấy local micro-batch nhỏ hơn.
- Scheduler cần tính theo optimizer steps.
- Gradient scaling phải đúng, nhất là micro-batch cuối không đều.

### 14.3. Ví dụ

Muốn effective batch 256 trên một GPU nhưng chỉ vừa 16 mẫu mỗi micro-batch:

\[
A=256/16=16.
\]

Cần 16 micro-steps trước một optimizer update. Nếu dùng 8 GPU với local batch 4 và accumulation 8:

\[
B_{\mathrm{global}}=4\times8\times8=256.
\]

## 15. Mixed precision và quantization

### 15.1. FP16 và BF16

FP16 và BF16 đều chiếm 2 bytes/element. BF16 có exponent range gần FP32 hơn, trong khi FP16 có mantissa precision cao hơn. Chọn dtype phụ thuộc phần cứng, operation và độ ổn định số học.

Mixed precision thường:
- Dùng low precision cho matrix multiplications.
- Giữ một số accumulation hoặc state ở FP32.
- Có thể dùng GradScaler cho FP16.
- Thường không cần loss scaling dynamic giống FP16 khi dùng BF16, nhưng vẫn cần kiểm tra numerical stability.

### 15.2. Quantization

INT8/INT4 giảm weight storage, đặc biệt cho inference. Cần cộng:
- Scale/zero-point.
- Quantization metadata.
- Padding/alignment.
- Dequantization buffers.
- KV cache dtype.
- Runtime workspace.

Một model quantized 4-bit không có nghĩa toàn bộ inference chỉ cần đúng 0,5 byte trên mỗi parameter.

### 15.3. Quantized training

Quantization-aware training hoặc low-bit optimizer có thể có state khác với inference quantization. Không lấy kích thước checkpoint quantized để suy ra training memory.

## 16. Activation checkpointing và recomputation

Activation checkpointing chỉ lưu một số activation tại các ranh giới, rồi tính lại các activation bên trong khi backward.

Ưu điểm:
- Giảm activation memory.
- Có thể cho phép batch/sequence lớn hơn.
- Hữu ích với deep networks và Transformer.

Chi phí:
- Tính lại forward một phần.
- Tăng compute time.
- Có thể ảnh hưởng RNG/dropout nếu không quản lý đúng.
- Granularity checkpoint ảnh hưởng memory và runtime.

### 16.1. Checkpoint toàn block hay từng layer?

Checkpoint block lớn giảm memory mạnh nhưng tính lại nhiều. Checkpoint quá nhỏ giảm ít hơn hoặc thêm overhead. Cần profile theo kiến trúc và sequence length.

### 16.2. Khi nào không giúp nhiều?

Checkpointing không giảm parameter hoặc optimizer state. Nếu model-state memory đã chiếm gần hết GPU, checkpointing một mình có thể không đủ.

## 17. FSDP và ZeRO: sharding model states

Data parallelism kiểu DDP giữ một bản sao đầy đủ của parameters, gradients và optimizer states trên mỗi rank. Khi model states quá lớn, sharding có thể giảm memory mỗi GPU.

### 17.1. ZeRO stages

- Stage 1: shard optimizer states.
- Stage 2: shard optimizer states và gradients.
- Stage 3: shard optimizer states, gradients và parameters.

Sharding giảm redundancy nhưng cần communication để lấy các state cần thiết cho computation.

### 17.2. FSDP

Fully Sharded Data Parallel phân phối model states qua ranks. Khi forward/backward cần tham số của một module, framework có thể all-gather tham số rồi reshard sau đó theo cấu hình.

Peak memory vẫn có thể xuất hiện khi tham số được materialize cho một module hoặc khi có prefetch. Cần đo peak, không chỉ chia model-state bytes cho world size.

### 17.3. Communication và buffer

Sharding có thể thêm:
- All-gather buffers.
- Reduce-scatter buffers.
- Prefetch buffers.
- Flat parameter buffers.
- Communication overlap memory.

Vì vậy memory không giảm chính xác theo world size trong mọi cấu hình.

### 17.4. DDP, FSDP và model parallelism

| Chiến lược | Model states trên mỗi GPU | Activation | Communication chính |
|---|---|---|---|
| DDP | Bản sao đầy đủ | Local batch | Gradient all-reduce |
| ZeRO-1 | Parameters/gradients đầy đủ, optimizer states shard | Local batch | Optimizer-state related collectives |
| ZeRO-2 | Parameters đầy đủ, gradients/optimizer states shard | Local batch | Reduce-scatter/all-gather tùy flow |
| ZeRO-3/FSDP full shard | Parameters, gradients, optimizer states shard | Local batch | Parameter all-gather và gradient reduce-scatter |
| Pipeline parallel | Một phần layer/stage | Activations của stage | Activation transfer |
| Tensor parallel | Một phần tensor/layer | Partial/intermediate tensors | Collectives trong layer |

Bảng là khái quát; chi tiết phụ thuộc framework/version và cấu hình.

## 18. Workspace, allocator và memory fragmentation

Memory mà framework báo có thể khác memory process chiếm trên GPU.

### 18.1. Allocated và reserved

Trong PyTorch CUDA:
- Allocated: memory đang được tensor sử dụng.
- Reserved: memory caching allocator đã giữ từ CUDA để cấp phát tensor.
- Peak allocated/reserved: mức cao nhất kể từ lần reset peak counter.

Reserved có thể lớn hơn allocated vì allocator giữ block để tái sử dụng.

### 18.2. Fragmentation

Nếu memory bị chia thành nhiều block không phù hợp, một allocation lớn có thể thất bại dù tổng free memory nhìn có vẻ đủ. Shape biến thiên mạnh và allocation/free liên tục có thể làm fragmentation nặng hơn.

Các cách giảm:
- Giữ batch/sequence shapes ổn định khi phù hợp.
- Bucket sequence lengths.
- Tránh tạo nhiều tensor tạm không cần thiết.
- Kiểm tra allocator settings theo phiên bản PyTorch.
- Không gọi empty_cache mỗi iteration như giải pháp mặc định; thao tác đó không giải quyết gốc rễ và có thể giảm hiệu năng.

### 18.3. CUDA context và kernel workspace

Process cần memory cho CUDA context, library handles, kernel workspaces và các buffer runtime. Một số workspace chỉ xuất hiện ở operation cụ thể hoặc shape lớn.

Không lấy tổng memory GPU trừ checkpoint size rồi coi phần còn lại là activation memory.

## 19. Lập memory budget có dự phòng

Một quy trình ước lượng:

1. Đếm parameters và dtype thực.
2. Tính gradient memory cho trainable parameters.
3. Tính optimizer states theo implementation.
4. Ước lượng activation cho batch/sequence/image size dự kiến.
5. Cộng workspace và communication buffers có khả năng đồng thời tồn tại.
6. Cộng runtime overhead.
7. Dành headroom cho peak, fragmentation và biến thiên workload.
8. Đo bằng profiling ở batch/shape đại diện và worst-case.
9. Điều chỉnh micro-batch, precision hoặc sharding.

Không nên lập kế hoạch sử dụng 100% dung lượng danh nghĩa. Cần dự phòng đủ cho peak và shape variation; mức headroom phải dựa trên workload và môi trường triển khai.

### 19.1. Memory budget table

| Hạng mục | Ước lượng | Nguồn số liệu |
|---|---:|---|
| Parameters | N × bytes | Model parameter count/dtype |
| Gradients | Trainable N × bytes | Gradient dtype |
| Optimizer states | Theo optimizer | Optimizer state tensors |
| Activations | Theo shape/workload | Công thức và profiler |
| Workspace | Theo kernel | Profiler |
| Communication | Theo strategy | DDP/FSDP/pipeline profile |
| Runtime/allocator | Đo thực tế | CUDA/PyTorch metrics |
| Headroom | Phần dự phòng | Peak variation |

### 19.2. Chọn workload worst-case

Đo:
- Batch size tối đa dự kiến.
- Sequence length tối đa được hỗ trợ.
- Ảnh độ phân giải lớn nhất.
- Graph có node/edge nhiều nhất.
- Audio recording dài nhất.
- Serving concurrency mục tiêu.

Average workload không đủ để đảm bảo không OOM ở request lớn.

## 20. Python: công cụ ước lượng model-state memory

Đoạn code sau tính các thành phần lý thuyết từ số parameter và byte/parameter. Các giá trị optimizer states phải được chọn theo implementation đang dùng.

~~~python
def gibibytes(num_bytes):
    return num_bytes / (1024 ** 3)


def estimate_model_state_memory(
    num_parameters,
    parameter_bytes=4,
    gradient_bytes=4,
    optimizer_state_bytes_per_parameter=8,
    master_parameter_bytes_per_parameter=0,
):
    parameter_memory = num_parameters * parameter_bytes
    gradient_memory = num_parameters * gradient_bytes
    optimizer_memory = (
        num_parameters * optimizer_state_bytes_per_parameter
    )
    master_memory = (
        num_parameters * master_parameter_bytes_per_parameter
    )

    total = (
        parameter_memory
        + gradient_memory
        + optimizer_memory
        + master_memory
    )

    return {
        "parameters_GiB": gibibytes(parameter_memory),
        "gradients_GiB": gibibytes(gradient_memory),
        "optimizer_GiB": gibibytes(optimizer_memory),
        "master_parameters_GiB": gibibytes(master_memory),
        "total_model_state_GiB": gibibytes(total),
    }


estimate = estimate_model_state_memory(
    num_parameters=1_000_000_000,
    parameter_bytes=4,
    gradient_bytes=4,
    optimizer_state_bytes_per_parameter=8,
)

for name, value in estimate.items():
    print(f"{name}: {value:.2f} GiB")
~~~

Hàm trên không tính activation, workspace, CUDA context, allocator hoặc communication buffers. Với frozen parameters, nên tính riêng số trainable parameters cho gradients/optimizer states thay vì dùng tổng parameter count cho mọi thành phần.

### 20.1. Ước lượng một tensor activation

~~~python
from math import prod

def tensor_memory_bytes(shape, bytes_per_element):
    return prod(shape) * bytes_per_element


batch = 8
sequence = 4096
hidden = 2048
bytes_per_element = 2  # ví dụ BF16/FP16

activation_bytes = tensor_memory_bytes(
    (batch, sequence, hidden),
    bytes_per_element,
)

print("One hidden-state tensor GiB:", activation_bytes / (1024 ** 3))
~~~

Đây là memory của một tensor hidden state. Tổng saved activations của model cần tính theo các operation và autograd graph thực tế.

### 20.2. Ước lượng attention score và KV cache

~~~python
def attention_score_bytes(batch, heads, sequence, bytes_per_element):
    return (
        batch * heads * sequence * sequence * bytes_per_element
    )


def kv_cache_bytes(
    layers,
    batch,
    sequence,
    kv_heads,
    head_dim,
    bytes_per_element,
):
    return (
        2
        * layers
        * batch
        * sequence
        * kv_heads
        * head_dim
        * bytes_per_element
    )


score_bytes = attention_score_bytes(
    batch=2,
    heads=16,
    sequence=4096,
    bytes_per_element=2,
)

cache_bytes = kv_cache_bytes(
    layers=32,
    batch=4,
    sequence=8192,
    kv_heads=8,
    head_dim=128,
    bytes_per_element=2,
)

print("Full attention score GiB:", score_bytes / (1024 ** 3))
print("KV cache GiB:", cache_bytes / (1024 ** 3))
~~~

Attention score formula giả định tensor đầy đủ được materialize. KV cache formula cần điều chỉnh theo architecture, number of KV heads, layer count, cache dtype và implementation.

## 21. PyTorch: đo memory thực tế

Đo memory cần đồng bộ CUDA trước khi đọc peak counters. Ví dụ:

~~~python
import torch

def reset_cuda_peak_stats():
    if torch.cuda.is_available():
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()


def read_cuda_memory():
    if not torch.cuda.is_available():
        return {}

    torch.cuda.synchronize()

    return {
        "allocated_GiB": (
            torch.cuda.memory_allocated() / (1024 ** 3)
        ),
        "reserved_GiB": (
            torch.cuda.memory_reserved() / (1024 ** 3)
        ),
        "peak_allocated_GiB": (
            torch.cuda.max_memory_allocated() / (1024 ** 3)
        ),
        "peak_reserved_GiB": (
            torch.cuda.max_memory_reserved() / (1024 ** 3)
        ),
    }


reset_cuda_peak_stats()

# Chạy một iteration forward, loss, backward và optimizer.step ở đây.

memory_report = read_cuda_memory()
print(memory_report)
~~~

Đo cả forward và backward vì peak training memory thường xuất hiện trong backward hoặc optimizer step, tùy workload. Warm-up trước khi đo để loại ảnh hưởng của lazy initialization và autotuning nếu muốn benchmark ổn định.

### 21.1. So sánh theo từng pha

Có thể ghi memory sau:
- Model load.
- Forward.
- Loss computation.
- Backward.
- Optimizer step.
- Validation.
- Checkpoint save.

Đặt synchronize trước khi đo để tránh đọc số liệu khi GPU work chưa hoàn tất.

### 21.2. allocated và reserved

Nếu allocated thấp nhưng reserved cao, allocator có thể đang giữ cache. Nếu cả hai cao, tensors/workspaces đang chiếm nhiều memory. Dùng memory summary hoặc profiler khi cần truy tìm allocation lớn; đừng suy luận chỉ từ một con số nvidia-smi.

## 22. Tình huống tính toán tổng hợp

Một Transformer giả định có:
- 2 tỷ parameters.
- FP32 parameters và gradients.
- AdamW với hai FP32 moments.
- Batch 2.
- Sequence length 4096.
- 16 attention heads.
- Attention score materialize FP16.

Model-state estimate:

\[
2\times10^9\times16=32\times10^9\text{ bytes}.
\]

Tức khoảng 32 GB thập phân, chưa gồm activation và overhead.

Một attention score tensor:

\[
2\times16\times4096^2\times2
\]

bytes, xấp xỉ 1 GiB. Một block có thể có nhiều tensor attention/MLP khác. Nếu nhiều layer giữ saved activations, tổng activation có thể lớn hơn đáng kể.

Kết luận: chỉ biết model-state estimate 32 GB không đủ để quyết định GPU 48 GB có chạy được hay không. Phải tính activation/temporary buffers và đo peak.

## 23. Cách giảm memory theo đúng bottleneck

| Bottleneck | Biện pháp | Thành phần giảm chính | Trade-off |
|---|---|---|---|
| Parameters | Quantization, FSDP/ZeRO, model parallel | Weights/model states | Communication, complexity, accuracy |
| Gradients | ZeRO stage 2/3, freeze layers | Gradient storage | Communication hoặc ít trainable capacity |
| Optimizer states | Sharding, optimizer memory-efficient | Optimizer state | Complexity/communication |
| Activations | Micro-batch nhỏ, checkpointing, efficient attention | Saved activations | Runtime tăng hoặc schedule phức tạp |
| Attention matrix | FlashAttention/memory-efficient attention | Attention intermediates | Hardware/kernel constraints |
| Input tensors | Resize, chunking, bucketing | Input/activation | Có thể mất context/detail |
| Workspace | Kernel/shape tuning | Temporary buffers | Có thể giảm tốc hoặc thay implementation |
| Fragmentation | Shape stability, allocator profiling | Wasted/reserved blocks | Ít linh hoạt về shape |

### 23.1. Không dùng một kỹ thuật cho mọi bottleneck

- Nếu optimizer states chiếm phần lớn, giảm image resolution không giải quyết đúng vấn đề.
- Nếu activation memory chiếm phần lớn, sharding optimizer states có thể không đủ.
- Nếu KV cache gây OOM ở serving, giảm optimizer state không liên quan.
- Nếu communication buffers làm peak tăng, cần xem distributed topology và overlap.

### 23.2. Thứ tự xử lý thực dụng

1. Đo peak memory và xác định pha gây peak.
2. Giảm micro-batch hoặc sequence length để xác nhận activation pressure.
3. Bật mixed precision hoặc efficient kernels nếu phù hợp.
4. Dùng activation checkpointing khi saved activations là bottleneck.
5. Dùng FSDP/ZeRO khi model states không vừa.
6. Chuyển sang tensor/pipeline parallel khi một GPU không thể chứa/tính mô hình.
7. Lặp lại profiling sau mỗi thay đổi.

## 24. Những lỗi thường gặp khi ước lượng

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Chỉ tính checkpoint weights | Bỏ gradient, optimizer, activations | Tách đủ memory components |
| Coi BF16 luôn giảm mọi state một nửa | Optimizer/master states có thể FP32 | Kiểm tra dtype từng tensor |
| Dùng một activation tensor làm tổng activation | Autograd lưu nhiều intermediates | Profile forward/backward |
| Bỏ qua sequence length | Attention có thể tăng theo S² | Tính theo context tối đa |
| Bỏ qua KV cache | Serving autoregressive giữ K/V | Tính theo concurrency và context |
| Chia memory cho số GPU trong mọi trường hợp | DDP replicate model; sharding có overhead | Phân biệt DDP/FSDP/model parallel |
| Cộng mọi peak riêng lẻ | Peak có thể không đồng thời | Xem lifetime và đo peak tổng |
| Bỏ qua workspace | Kernel có temporary buffers | Profile shape thực |
| Dùng average batch để lập budget | Batch/graph/sequence lớn gây peak | Test worst-case |
| Gọi empty_cache liên tục | Không giải quyết live tensors | Tìm allocation và fragmentation |
| Không tính frozen/EMA copies | Vẫn chiếm memory | Kiểm kê mọi model copy |
| Chỉ nhìn nvidia-smi | Không phân biệt allocated/reserved | Dùng framework memory metrics |

## 25. Bài tập tự kiểm tra

### Bài 1 — Parameter và AdamW states

Một model có 750 triệu trainable parameters. Giả sử parameters, gradients và hai Adam moments đều FP32, không có master copy riêng.

1. Tính memory của parameters.
2. Tính tổng memory của parameters, gradients và optimizer states theo GB thập phân.
3. Nêu ít nhất ba thành phần chưa được tính.

### Bài 2 — Mixed precision

Một hệ thống dùng BF16 autocast nhưng model parameters vẫn FP32 và Adam states FP32.

1. Vì sao không thể mặc định model-state memory giảm một nửa?
2. Thành phần nào thường giảm rõ nhất?
3. Cần kiểm tra dtype của những tensor nào để ước lượng chính xác?

### Bài 3 — Activation tensor

Một hidden-state tensor có shape (B=8, S=2048, H=1024), dtype BF16.

1. Tính số phần tử.
2. Tính memory một tensor theo MiB.
3. Nếu tăng batch lên 16, phần memory tensor thay đổi thế nào?

### Bài 4 — Attention score

Một attention layer có B=2, h=32, S=4096 và score dtype FP16.

1. Tính memory một full attention score tensor theo GiB.
2. Nếu tăng sequence length gấp đôi, memory tensor này tăng bao nhiêu lần?
3. Vì sao FlashAttention có thể giảm memory mà không làm attention trở thành phép tính tuyến tính theo sequence length?

### Bài 5 — KV cache

Một decoder có 24 layers, batch/concurrency 4, sequence length 4096, 8 KV heads, head dimension 128, BF16 cache.

1. Viết công thức memory KV cache.
2. Tính số bytes và đổi sang GiB.
3. Nếu concurrency tăng gấp đôi, KV cache thay đổi thế nào?

### Bài 6 — Gradient accumulation

GPU chỉ vừa local micro-batch 4. Cần effective global batch 128 trên 4 GPU.

1. Tính accumulation steps cần thiết.
2. Gradient accumulation giảm thành phần memory nào?
3. Thành phần nào vẫn gần như không đổi?

### Bài 7 — Chọn kỹ thuật

Một model có model states chiếm 70% peak memory và activations chiếm 20%; 10% còn lại là workspace/runtime.

1. Vì sao giảm resolution có thể không giải quyết được OOM?
2. So sánh FSDP/ZeRO với activation checkpointing trong tình huống này.
3. Đề xuất thứ tự thử nghiệm và metric cần đo.

### Bài 8 — Lập memory budget

Một nhóm muốn train Transformer với sequence length tối đa 8192 và batch size lớn hơn hiện tại.

Hãy lập checklist gồm:
- Parameter/gradient/optimizer state accounting.
- Hidden/MLP/attention activation estimates.
- Precision và optimizer implementation.
- Micro-batch/accumulation.
- Efficient attention/checkpointing.
- Workspace/allocator headroom.
- Peak memory profiling.
- Validation quality và throughput sau tối ưu.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Parameters: \(750M\times4=3\) GB. Gradients: 3 GB. Hai moments: 6 GB. Tổng: 12 GB thập phân. Chưa tính activations, workspace, CUDA context, communication buffers, allocator overhead và input pipeline.

**Bài 2.** Autocast có thể giữ parameters và optimizer states ở FP32; chỉ một số operation/intermediate dùng BF16. Activation và temporary tensors thường giảm rõ. Kiểm tra parameter dtype, gradient dtype, optimizer state dtype, master weights và activation dtype.

**Bài 3.** Số phần tử \(8\times2048\times1024=16.777.216\). BF16 dùng 2 bytes, tức 33.554.432 bytes = 32 MiB. Batch 16 làm tensor tăng gấp đôi lên 64 MiB.

**Bài 4.** Memory là \(2\times32\times4096^2\times2\) bytes = 2 GiB. Tăng sequence length gấp đôi làm tensor tăng 4 lần lên 8 GiB. FlashAttention chia phép tính theo tiles và không cần lưu toàn bộ ma trận score/probability trong HBM, nhưng compute attention vẫn phụ thuộc số cặp token và không trở thành tuyến tính về tổng phép tính chuẩn.

**Bài 5.** Công thức: \(2\times24\times4\times4096\times8\times128\times2\) bytes = 12.884.901.888 bytes, khoảng 12 GiB. Concurrency tăng gấp đôi làm KV cache tăng gấp đôi nếu các yếu tố khác giữ nguyên.

**Bài 6.** Global batch \(=b\times D\times A\). \(128=4\times4\times A\), do đó A=8. Accumulation giảm activation/temporary memory theo micro-batch. Parameters, optimizer states và gradient storage vẫn gần như không đổi; gradient được giữ tích lũy cho tới optimizer step.

**Bài 7.** Model states chiếm phần lớn nên giảm resolution chủ yếu giảm activations, không giải quyết nguồn chính. FSDP/ZeRO shard model states; activation checkpointing giảm saved activations và tăng compute. Thử FSDP/ZeRO trước theo memory profile, sau đó checkpointing nếu activation peak vẫn đáng kể; đo peak allocated/reserved, throughput, communication và validation quality.

**Bài 8.** Đếm chính xác parameters và trainable parameters; xác định dtype của weights, gradients, optimizer states/master copy. Ước lượng hidden, MLP và attention tensors tại S=8192. Chọn micro-batch và accumulation để giữ effective global batch; thử efficient attention và checkpointing. Cộng workspace/runtime/communication và headroom. Profile peak trên worst-case batch/sequence, rồi so throughput, time-to-quality và validation metrics để xác nhận tối ưu không làm giảm chất lượng ngoài tolerance.

## 26. Checklist trước khi chọn GPU và cấu hình huấn luyện

- [ ] Đã đếm parameter thực từ model, xử lý tied weights và frozen layers.
- [ ] Đã ghi dtype của parameters, gradients và optimizer states.
- [ ] Đã tính master weights hoặc EMA copies nếu có.
- [ ] Đã ước lượng parameters + gradients + optimizer states.
- [ ] Đã tính activation theo batch, resolution, sequence length và layer.
- [ ] Đã xem attention matrix hoặc memory-efficient attention path.
- [ ] Đã tính KV cache cho autoregressive inference.
- [ ] Đã tính node/edge/message tensors cho GNN workload.
- [ ] Đã kiểm tra temporary workspace và communication buffers.
- [ ] Đã phân biệt allocated, reserved và peak memory.
- [ ] Đã dành headroom cho fragmentation và worst-case shapes.
- [ ] Đã chọn micro-batch và accumulation theo effective global batch.
- [ ] Đã xác định bottleneck là model state, activation, workspace hay input pipeline.
- [ ] Đã cân nhắc mixed precision và kiểm tra numerical stability.
- [ ] Đã cân nhắc activation checkpointing khi activation là bottleneck.
- [ ] Đã cân nhắc FSDP/ZeRO khi model states không vừa GPU.
- [ ] Đã chọn tensor/pipeline parallelism nếu model/layer vượt giới hạn một thiết bị.
- [ ] Đã profile forward, backward, optimizer step và worst-case workload.
- [ ] Đã đo throughput, peak memory và time-to-quality sau tối ưu.
- [ ] Đã kiểm tra validation quality và regression sau thay đổi precision/parallelism.

## Kết luận

Ước lượng bộ nhớ phải bắt đầu bằng việc phân rã parameters, gradients, optimizer states, activations, workspace, communication và runtime overhead. Với FP32 Adam/AdamW, một baseline thường dùng là khoảng 16 bytes cho mỗi trainable parameter khi tính weights, gradients và hai moment states; mixed precision có thể có cách lưu khác nhau nên phải kiểm tra dtype và master weights thực tế.

Activation memory phụ thuộc mạnh vào batch, input resolution, số layer và sequence length. Trong Transformer, một full attention matrix có thể tăng theo bình phương sequence length; FlashAttention giảm nhu cầu materialize ma trận này, còn KV cache là thành phần quan trọng khi inference autoregressive. CNN, audio, time series và GNN có các tensor trung gian riêng cần tính theo shape và cấu trúc dữ liệu.

Không một công thức đơn giản nào thay thế được peak-memory profiling. Hãy lập budget từ model states và worst-case activations, cộng workspace/communication/runtime cùng headroom, sau đó đo allocated, reserved và peak trên workload thật. Chọn kỹ thuật theo bottleneck: accumulation/checkpointing cho activations, mixed precision cho tensor footprint, FSDP/ZeRO cho model states và tensor/pipeline parallelism khi mô hình vượt giới hạn một GPU. Cuối cùng, xác nhận mọi tối ưu bằng throughput, time-to-quality và validation metrics để tránh đổi bộ nhớ lấy chất lượng không chấp nhận được.
