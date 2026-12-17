# So sánh kích thước, bộ nhớ, latency và chi phí triển khai thực tế

Một mô hình nhỏ hơn trên đĩa chưa chắc chạy nhanh hơn hoặc rẻ hơn khi triển khai. Quantization có thể giảm bytes của weights nhưng cần kernel hỗ trợ; pruning có thể tạo nhiều số 0 nhưng không làm tensor dense nhỏ đi; một model có latency thấp ở batch 1 có thể đạt throughput kém khi phục vụ nhiều requests đồng thời. Vì vậy, đánh giá model compression phải nhìn đồng thời **kích thước artifact, bộ nhớ runtime, latency/throughput, chất lượng dự đoán và chi phí triển khai**.

Bài học này xây dựng khung so sánh cho image, audio, text, time-series và graph models. Ta phân biệt số parameters với kích thước file, tính gần đúng bộ nhớ weights/activations/KV cache, đọc latency và throughput, so sánh quantization/pruning/distillation/architecture changes, rồi quy đổi benchmark thành chi phí phục vụ. Số liệu ví dụ chỉ nhằm giải thích phương pháp, không đại diện cho phần cứng hay mô hình cụ thể.

Bài học thuộc chương **Nén mô hình** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Nén mô hình là quyết định triển khai: mô hình cần đạt chất lượng nhiệm vụ trong giới hạn bộ nhớ, độ trễ, throughput, năng lượng và ngân sách vận hành.

Sau bài học, người học có thể:
1. Phân biệt parameter count, raw weight size, serialized artifact size và runtime memory.
2. Ước lượng kích thước weights theo số parameters và bit-width.
3. Giải thích vì sao sparsity hoặc compression ratio không tự động chuyển thành tốc độ.
4. So sánh quantization, pruning, distillation và thay đổi kiến trúc.
5. Phân biệt latency, throughput, TTFT, inter-token latency và tail latency.
6. Đo memory peak và latency trên đúng runtime/hardware mục tiêu.
7. Tính chi phí inference theo throughput, utilization và giá tài nguyên.
8. So sánh các phương án trên Pareto frontier giữa quality, memory, latency và cost.
9. Thiết kế benchmark công bằng, lặp lại được và có kiểm soát chất lượng.

## 1. Bài toán triển khai: không có một chỉ số nén duy nhất

Một model compression experiment thường bắt đầu từ model gốc (baseline) và tạo ra một hoặc nhiều biến thể. Mỗi biến thể có thể thay đổi số parameters hoặc số bits dùng để biểu diễn weights, cấu trúc tensor, số channels/heads/layers, số phép toán, kernel/runtime, activation shapes, memory workspace và chất lượng dự đoán.

Một phương án chỉ được xem là tốt khi cải thiện mục tiêu thực tế mà không vi phạm giới hạn chất lượng và SLA. Ví dụ, giảm file từ 400 MB xuống 100 MB có thể hữu ích cho tải xuống edge device, nhưng nếu runtime vẫn cần 1.5 GB RAM và latency không đổi thì nó không giải quyết được giới hạn RAM hoặc tốc độ.

### 1.1. Bốn câu hỏi cần trả lời

| Góc nhìn | Câu hỏi | Chỉ số thường dùng |
|---|---|---|
| Kích thước | Cần lưu/truyền bao nhiêu dữ liệu? | File size, parameter count, bits/parameter |
| Bộ nhớ | Cần bao nhiêu RAM/VRAM khi chạy? | Peak allocated/reserved, resident memory |
| Tốc độ | Mỗi request mất bao lâu, xử lý được bao nhiêu? | p50/p95 latency, throughput, tokens/s |
| Chi phí | Phục vụ một request hoặc một tháng tốn bao nhiêu? | Cost/request, cost/1K samples, GPU-hours, energy |

Chất lượng dự đoán là ràng buộc đi kèm tất cả câu hỏi trên. Một model có chi phí thấp nhưng accuracy/recall hoặc task quality không đạt ngưỡng thì không phải phương án thay thế hợp lệ.

## 2. Phân biệt parameter count và kích thước weights

Parameter count \(P\) là số scalar parameters của model. Nếu mỗi parameter được lưu bằng \(b\) bits, raw weight storage gần đúng:
\[
S_{\mathrm{weights}}=\frac{P b}{8}\quad\text{bytes}.
\]

Ví dụ model có 100 triệu parameters:
- FP32 (32 bits): \(100\times10^6\times4=400\) MB.
- FP16/BF16 (16 bits): khoảng 200 MB.
- INT8 (8 bits): khoảng 100 MB.
- 4-bit: khoảng 50 MB.

Các số trên dùng MB thập phân (\(10^6\) bytes), chưa tính metadata, scale/zero-point, alignment, embeddings phụ, buffers, code và container/runtime.

### 2.1. MB và MiB

\[
1\text{ MB}=10^6\text{ bytes},\qquad
1\text{ MiB}=2^{20}\text{ bytes}.
\]

Khi so sánh benchmark, luôn ghi rõ đơn vị. Công cụ hệ điều hành và framework có thể hiển thị MB/MiB hoặc GB/GiB theo quy ước khác nhau.

### 2.2. Parameter count không đủ để biết file size

Hai models cùng số parameters có thể có artifact size khác nhau vì dtype của weights, quantization scales/zero-points/codebooks, lookup tables, tokenizer/vocabulary, preprocessing assets, buffers, optimizer states hoặc serialization format khác nhau.

Ngược lại, một file model nhỏ không có nghĩa runtime chỉ cần đúng lượng RAM bằng file size. Khi load, weights có thể được giải nén, chuyển dtype, copy sang device và tạo workspace.

## 3. Serialized artifact size

Artifact là gói thực sự được chuyển đến môi trường triển khai. Cần phân biệt:
- **Raw parameter bytes:** kích thước lý thuyết của tensors.
- **Serialized model file:** kích thước file weights sau khi save.
- **Deployment package:** model file cộng tokenizer, config, vocab, preprocessing, runtime libraries và metadata.
- **Training checkpoint:** có thể chứa optimizer/scheduler/RNG states, thường lớn hơn inference artifact.

Với quantization theo groups, kích thước gần đúng:
\[
S\approx\frac{P b}{8}
+N_g(S_{\mathrm{scale}}+S_{\mathrm{zero}})
+S_{\mathrm{metadata}},
\]
trong đó \(N_g\) là số groups, \(S_{\mathrm{scale}}\) và \(S_{\mathrm{zero}}\) là bytes metadata cho mỗi group. Cách lưu thực tế phụ thuộc quantization format.

### 3.1. Đo file size thật

Không chỉ suy ra từ parameter count. Hãy lưu artifact đúng định dạng dùng trong deployment, rồi đo byte size trên đĩa. Cũng cần đo thời gian tải artifact từ registry/object storage và thời gian load vào process/device vì chúng ảnh hưởng cold start.

## 4. Runtime memory khác file size

Khi inference, bộ nhớ có thể gồm:
\[
M_{\mathrm{runtime}}\approx
M_{\mathrm{weights}}+
M_{\mathrm{activations}}+
M_{\mathrm{workspace}}+
M_{\mathrm{cache}}+
M_{\mathrm{runtime\ overhead}}.
\]

Tùy workload, một số thành phần có thể được chia sẻ, tái sử dụng hoặc cấp phát theo thời gian. Công thức là khung phân tích, không phải phép cộng chính xác trong mọi runtime.

- **Weights:** parameters đã load, có thể khác dtype/format trên đĩa.
- **Activations:** tensors trung gian trong forward.
- **Workspace:** temporary buffers của kernels, libraries và graph execution.
- **Cache:** ví dụ KV cache của autoregressive Transformer.
- **Runtime overhead:** framework, allocator, CUDA context, graph/compiler state, tokenizer và serving stack.

Peak memory quan trọng hơn memory trung bình nếu request burst hoặc batch lớn có thể gây OOM.

## 5. Memory cho inference theo batch

Với activation có shape \([B,L,D]\), dtype có \(s\) bytes mỗi phần tử:
\[
M_{\mathrm{activation}}=BLDs.
\]

Kích thước tăng gần tuyến tính theo batch \(B\), sequence length \(L\) và hidden dimension \(D\) cho tensor này. Tuy nhiên, một forward graph thường giữ nhiều tensors và workspace; số lượng và lifetime phụ thuộc kiến trúc/kernel.

Với CNN, feature maps có dạng gần \([B,C,H,W]\). Tăng image resolution làm \(H,W\) tăng; số phần tử tăng theo diện tích ảnh. Với audio/time-series, sequence frames/window length và số channels ảnh hưởng tương tự.

## 6. KV cache trong autoregressive Transformer

Khi sinh token từng bước, Transformer decoder có thể lưu keys và values của các token trước để tránh tính lại toàn bộ prefix. Với cache đầy đủ, memory gần đúng:
\[
M_{\mathrm{KV}}=
2BTN_{\mathrm{layers}}N_{\mathrm{KVheads}}d_{\mathrm{head}}s,
\]
trong đó \(B\) là số sequences đang hoạt động, \(T\) là số tokens được cache, \(N_{\mathrm{layers}}\) là số decoder layers, \(N_{\mathrm{KVheads}}\) là số key/value heads, \(d_{\mathrm{head}}\) là dimension mỗi head, \(s\) là bytes mỗi phần tử. Hệ số 2 biểu thị key và value.

Ví dụ \(B=4\), \(T=2048\), 32 layers, 8 KV heads, head dimension 128, BF16 (2 bytes):
\[
M_{\mathrm{KV}}=
2(4)(2048)(32)(8)(128)(2)
=1{,}073{,}741{,}824\text{ bytes}
\approx1\text{ GiB}.
\]

Đây là cache cho một cấu hình batch/sequence cụ thể, chưa gồm weights, activations và workspace. Grouped-query attention với ít KV heads hơn có thể giảm cache so với multi-head attention có số KV heads bằng số query heads. Quantization KV cache cũng có thể giảm memory nhưng cần kiểm tra chất lượng và kernel support.

## 7. Latency: thời gian xử lý một request

Latency là thời gian từ một mốc bắt đầu đến khi có kết quả theo định nghĩa đã chọn. Cần xác định đo:
- End-to-end từ lúc request đến server đến lúc trả response.
- Model-only forward latency.
- Preprocessing/tokenization latency.
- Queueing và batching delay.
- Serialization/network latency.

Model-only latency thấp chưa chắc end-to-end latency thấp nếu preprocessing hoặc queueing chiếm phần lớn.

### 7.1. Percentile latency

Không chỉ báo mean latency. Các chỉ số thường dùng:
- p50: median latency.
- p90/p95: latency mà 90%/95% requests không vượt quá.
- p99: tail latency của 99% requests.
- Max latency: nhạy với outlier và số lần đo.

Một model có mean 20 ms nhưng p99 250 ms có thể vi phạm SLA trong hệ thống tương tác. Cần báo phân phối latency và số requests trong benchmark.

### 7.2. Token generation latency

Với autoregressive language model:
- **TTFT (time to first token):** thời gian từ request đến token đầu tiên.
- **Inter-token latency / TPOT:** thời gian trung bình giữa các token hoặc time per output token.
- **End-to-end generation latency:** thời gian đến khi hoàn tất output.
- **Tokens per second:** tốc độ sinh token.

Prefill xử lý prompt và decode sinh token có đặc điểm compute/memory khác nhau. Một kỹ thuật có thể cải thiện prefill nhưng không cải thiện decode, hoặc ngược lại.

## 8. Throughput không giống latency

Throughput là số đơn vị công việc xử lý trong một đơn vị thời gian:
\[
\text{Throughput}=
\frac{\text{completed requests, samples hoặc tokens}}
{\text{elapsed time}}.
\]

Batching có thể tăng throughput bằng cách xử lý nhiều samples cùng lúc, nhưng latency mỗi request có thể tăng do chờ đủ batch hoặc chia sẻ compute. Vì vậy cần đo cả latency và throughput ở cùng concurrency/load.

Với batch size \(B\) và thời gian batch \(t\):
\[
\text{sample throughput}=\frac{B}{t}.
\]
Đây là throughput của batch benchmark, không tự động bằng throughput của serving system dưới tải thực.

## 9. FLOPs không đồng nghĩa latency

FLOPs ước lượng lượng phép toán số học, nhưng latency còn phụ thuộc compute throughput, memory bandwidth/cache behavior, kernel launch overhead, operator fusion, tensor shapes/alignment, data movement CPU/GPU, runtime scheduling và concurrent workloads.

Một model có ít FLOPs hơn vẫn có thể chậm hơn nếu tạo nhiều small kernels, truy cập memory kém liên tục hoặc không có optimized kernel cho dtype/shape của nó.

### 9.1. Compute-bound và memory-bound

- **Compute-bound:** thời gian bị giới hạn chủ yếu bởi năng lực tính toán.
- **Memory-bound:** thời gian bị giới hạn bởi việc đọc/ghi dữ liệu hoặc memory bandwidth.

Quantization giảm bytes weights có thể giúp memory-bound workload rõ rệt. Nếu workload compute-bound và INT8 kernel không hiệu quả trên hardware, speedup có thể nhỏ hoặc âm.

## 10. Hardware quyết định hiệu quả thực tế

Cùng một model có thể có latency khác nhau trên CPU server với SIMD/vector instructions, GPU datacenter, GPU edge/mobile, NPU/accelerator chuyên dụng hoặc embedded devices có RAM và bandwidth hạn chế.

Quantized INT8/INT4 chỉ đạt tốc độ tốt khi runtime và hardware có kernel phù hợp. Một định dạng low-bit có thể nhỏ trên đĩa nhưng bị dequantize về FP16 trong runtime, làm giảm lợi ích memory hoặc latency.

Khi so sánh, phải dùng đúng device, driver, runtime, thread count, power mode và software version dự kiến ở production.

## 11. Các kỹ thuật nén và tác động dự kiến

| Kỹ thuật | Kích thước weights | Runtime memory | Latency/throughput | Chất lượng |
|---|---|---|---|---|
| FP32 → FP16/BF16 | Thường giảm gần 2 lần | Weights/activations có thể giảm | Có thể nhanh hơn nếu hardware hỗ trợ | Có thể gần baseline; cần kiểm tra |
| INT8 quantization | Thường giảm gần 4 lần so FP32 trước metadata | Giảm nếu runtime giữ weights INT8 | Có thể tăng tốc với INT8 kernels | Có thể giảm nhẹ hoặc rõ tùy model |
| 4-bit quantization | Thường giảm gần 8 lần so FP32 trước metadata | Giảm đáng kể nếu kernel hỗ trợ | Phụ thuộc kernel, packing và workload | Nhạy với calibration/quantization method |
| Unstructured pruning | Có thể không giảm file dense | Có thể không giảm runtime memory dense | Thường không nhanh hơn nếu kernel dense | Phụ thuộc sparsity pattern |
| Structured pruning | Giảm dimensions/parameters thực | Có thể giảm activations và weights | Có cơ hội tăng tốc trên dense kernels | Cần fine-tune/đánh giá |
| Knowledge distillation | Model student có thể nhỏ hơn | Giảm theo student architecture | Có thể nhanh hơn | Phụ thuộc student và distillation |
| Weight sharing/factorization | Giảm unique parameters hoặc rank | Có thể giảm storage | Có thể thêm lookup/matmul overhead | Có thể giảm chất lượng |
| Entropy coding | Giảm file truyền/lưu | Runtime có thể cần giải mã | Không chắc giảm inference latency | Thường giữ giá trị nếu lossless |

Các ô trong bảng là xu hướng, không phải bảo đảm. Đánh giá phải gắn với model, task, runtime và hardware cụ thể.

## 12. Quantization: giảm bit-width của weights/activations

Quantization biểu diễn floating-point values bằng số bits ít hơn, thường thông qua scale và zero-point hoặc một quantization scheme khác. Với affine quantization:
\[
q=\operatorname{clip}\left(
\operatorname{round}\left(\frac{x}{s}\right)+z
\right),
\qquad
\hat x=s(q-z),
\]
trong đó \(s\) là scale, \(z\) là zero-point, \(q\) là integer representation và \(\hat x\) là giá trị được khôi phục gần đúng.

### 12.1. PTQ và QAT

- **Post-training quantization (PTQ):** quantize model đã train, có thể dùng calibration data để ước lượng activation ranges.
- **Quantization-aware training (QAT):** mô phỏng quantization effects trong training để model thích nghi.

PTQ dễ triển khai hơn nhưng có thể giảm chất lượng ở layers nhạy. QAT tốn thêm training nhưng có thể khôi phục một phần chất lượng.

### 12.2. Per-tensor, per-channel và group-wise

Một scale duy nhất cho tensor đơn giản nhưng có thể không biểu diễn tốt channels có range khác nhau. Per-channel hoặc group-wise scales tăng metadata nhưng thường cải thiện độ chính xác lượng tử. Cần đưa scale/zero-point vào artifact size thực tế.

### 12.3. Weight-only và weight-activation quantization

Weight-only quantization giảm storage weights, nhưng activations có thể vẫn ở FP16/BF16. Weight-activation quantization giảm cả hai loại tensor nếu runtime hỗ trợ. Trong decode LLM, weights có thể bị đọc liên tục nên weight quantization thường hữu ích; trong workload khác, activation/workspace có thể là bottleneck lớn hơn.

## 13. Pruning: loại bỏ kết nối hoặc cấu trúc

Pruning loại bỏ weights hoặc structures ít quan trọng theo tiêu chí nào đó.

- **Unstructured pruning:** đặt các weights riêng lẻ về zero.
- **Structured pruning:** loại channels, filters, attention heads, neurons hoặc blocks.
- **N:M sparsity:** trong mỗi nhóm M weights, chỉ giữ N nonzero theo pattern được kernel hỗ trợ.

### 13.1. Vì sao nhiều số 0 chưa chắc nhanh hơn?

Nếu tensor vẫn được lưu và nhân như dense matrix, zeros vẫn chiếm storage và phép nhân vẫn có thể được thực hiện. Unstructured sparsity chỉ đem lại lợi ích khi format lưu trữ và sparse kernels thực sự khai thác pattern đó.

Structured pruning thay đổi tensor dimensions nên thường dễ tận dụng dense kernels hiện có hơn. Tuy nhiên, sau pruning cần fine-tune, export lại graph và benchmark; shape mới có thể không tối ưu trên mọi accelerator.

## 14. Knowledge distillation: thay model bằng student

Distillation huấn luyện student model nhỏ hơn để bắt chước teacher:
\[
\mathcal L=
\alpha\mathcal L_{\mathrm{task}}+
(1-\alpha)T^2
D_{\mathrm{KL}}(p_T^{(T)}\|p_S^{(T)}),
\]
trong đó \(T\) là temperature, \(p_T^{(T)}\) và \(p_S^{(T)}\) là phân phối teacher/student sau temperature scaling, \(\alpha\) cân bằng task loss và distillation loss.

Teacher có thể lớn và chậm trong training nhưng không cần được ship trong inference package nếu chỉ dùng student. Distillation có thể giữ chất lượng tốt hơn một student train độc lập, nhưng không bảo đảm student sẽ đạt teacher. Phải benchmark student như một model độc lập.

## 15. Thay đổi kiến trúc, factorization và weight sharing

Các cách khác để giảm model footprint:
- Dùng depth/width nhỏ hơn.
- Factorize matrix lớn thành tích của các matrices hạng thấp.
- Chia sẻ embeddings hoặc weights giữa layers.
- Dùng grouped-query attention để giảm KV heads.
- Thay backbone bằng architecture phù hợp edge/mobile.
- Dùng low-rank adapters khi chỉ cần fine-tune một phần model.

Factorization có thể giảm số parameters nhưng tăng số operations hoặc memory access. Weight sharing giảm số weights duy nhất nhưng có thể thêm index/lookup overhead. Cần đánh giá latency trên implementation thực tế thay vì chỉ đếm tham số.

## 16. Compression ratio và mức tiết kiệm

Compression ratio có thể định nghĩa:
\[
CR=\frac{S_{\mathrm{baseline}}}{S_{\mathrm{compressed}}}.
\]

Tỷ lệ tiết kiệm:
\[
\text{Saving}=
1-\frac{S_{\mathrm{compressed}}}{S_{\mathrm{baseline}}}.
\]

Nếu file baseline 800 MB và compressed artifact 200 MB:
- \(CR=4\).
- Saving \(=75\%\).

Luôn ghi rõ đại lượng đang so sánh: raw weights, serialized model file hay toàn bộ deployment package. Không dùng compression ratio của file để tuyên bố runtime memory cũng giảm cùng tỷ lệ.

## 17. Chất lượng phải được giữ trong so sánh

Model nén cần được đánh giá trên cùng test set và cùng preprocessing:
- Classification: accuracy, macro-F1, precision/recall theo class.
- Detection: mAP, recall ở operating point cần thiết.
- Segmentation: mIoU/Dice và per-class scores.
- Speech/audio: WER, CER, event metrics hoặc task-specific scores.
- Regression/forecasting: MAE, RMSE, MAPE và metrics theo horizon.
- Retrieval/embedding: Recall@K, NDCG, ranking metrics.
- LLM: task accuracy, exact match, perplexity hoặc human/benchmark evaluation phù hợp.

Chọn metric theo mục tiêu sản phẩm. Một model có accuracy tổng thể tương tự vẫn có thể giảm recall ở class hiếm hoặc subgroup quan trọng.

### 17.1. Quality drop

Với metric càng cao càng tốt:
\[
\Delta Q=Q_{\mathrm{baseline}}-Q_{\mathrm{compressed}}.
\]

Với metric càng thấp càng tốt (ví dụ WER hoặc RMSE), cần định nghĩa chiều chênh lệch riêng để tránh diễn giải ngược. Báo cả absolute difference và relative change khi phù hợp.

## 18. Latency theo workload

Latency cần được đo ở các workload đại diện:
- Batch size 1 cho interactive requests.
- Batch size lớn cho offline inference.
- Sequence ngắn và dài.
- Image resolution khác nhau.
- Audio duration khác nhau.
- Concurrency thấp và cao.
- Cold start và warm steady state.

Không so sánh model A ở batch 1 với model B ở batch 16 rồi kết luận B nhanh hơn. Giữ workload giống nhau và đo nhiều operating points để thấy trade-off.

## 19. Batching và dynamic batching

Batching amortize overhead và tăng hardware utilization. Tuy nhiên, request phải chờ batch đủ lớn hoặc đến timeout:
- Throughput có thể tăng.
- Queueing delay có thể tăng.
- Memory activation tăng theo batch.
- Batch có shapes khác nhau có thể gây padding waste.
- Dynamic batching cần giới hạn wait time và batch size.

Trong serving, throughput tốt nhất thường không đồng nghĩa latency tốt nhất. Cần tìm operating point đáp ứng SLA p95/p99 và vẫn đạt chi phí hợp lý.

## 20. CPU, GPU và edge deployment

Một model nhỏ có thể chạy tốt trên CPU nếu model fits cache/RAM, operators dùng SIMD/vectorization, batch và thread count phù hợp, runtime có kernel tối ưu.

GPU có throughput cao nhưng cần tính cả device memory, transfer overhead, GPU reservation và utilization. Với edge/mobile, cần đo RAM peak, startup time, thermal throttling, battery/energy và kích thước app/package.

Đừng chỉ benchmark trên workstation rồi suy rộng sang edge device. CPU architecture, NPU delegate, memory bandwidth và runtime version có thể làm thứ tự model thay đổi.

## 21. Chi phí triển khai gồm những gì?

Chi phí phục vụ có thể bao gồm:
- Compute instance/GPU-hours/CPU-hours.
- Bộ nhớ RAM/VRAM và dung lượng instance.
- Storage artifact và registry.
- Network egress hoặc data transfer.
- Container/runtime và orchestration overhead.
- Replicas dự phòng, autoscaling và idle capacity.
- Monitoring, logging và operations.
- Energy/cooling đối với hạ tầng tự quản lý.

Một model nén giúp dùng instance nhỏ hơn hoặc phục vụ nhiều requests hơn trên cùng instance có thể giảm cost. Nếu vẫn cần cùng loại GPU và số replicas, file nhỏ hơn có thể chỉ tiết kiệm storage/transfer.

## 22. Cost per request từ throughput

Giả sử một replica có giá \(R_h\) tiền mỗi giờ và throughput hữu ích dưới workload mục tiêu là \(q\) requests/second. Chi phí compute lý thuyết mỗi request:
\[
C_{\mathrm{req}}=
\frac{R_h}{3600q}.
\]

Nếu throughput đo ở utilization \(u\) và capacity hiệu dụng thấp hơn benchmark peak, dùng:
\[
q_{\mathrm{effective}}=u q_{\mathrm{measured}},
\qquad
C_{\mathrm{req}}=
\frac{R_h}{3600q_{\mathrm{effective}}}.
\]

Công thức giả định replica chạy liên tục và requests được phục vụ đều. Cost thực tế còn có idle time, replicas dự phòng, autoscaling, retries, failed requests và shared overhead. Với batch jobs, có thể tính cost trên sample/token thay vì request.

### 22.1. Cost theo tháng

Nếu có \(n\) replicas, mỗi replica có giá \(R_h\)/giờ và chạy \(H\) giờ/tháng:
\[
C_{\mathrm{compute,month}}=nR_hH.
\]

Tổng chi phí tháng:
\[
C_{\mathrm{month}}=
C_{\mathrm{compute}}+
C_{\mathrm{storage}}+
C_{\mathrm{network}}+
C_{\mathrm{operations}}+\cdots
\]

Cost per successful request:
\[
C_{\mathrm{success}}=
\frac{C_{\mathrm{month}}}
{N_{\mathrm{successful\ requests}}}.
\]

Đưa failed requests và retry cost vào mẫu số/chi phí đúng cách; không chia cho tổng requests nếu nhiều requests không tạo kết quả hữu ích mà không nêu rõ.

## 23. Năng lượng và chi phí điện

Với thiết bị tiêu thụ công suất trung bình \(P_{\mathrm{W}}\) watts trong \(t\) giờ:
\[
E_{\mathrm{kWh}}=\frac{P_{\mathrm{W}}t}{1000}.
\]

Chi phí điện:
\[
C_{\mathrm{energy}}=E_{\mathrm{kWh}}\times r_{\mathrm{kWh}},
\]
trong đó \(r_{\mathrm{kWh}}\) là đơn giá điện. Với data center, cần cân nhắc PUE/cooling và phân bổ phần năng lượng dùng chung nếu mục tiêu là tổng energy footprint.

Latency/throughput cao hơn có thể giảm energy per request nếu thiết bị hoàn tất nhiều công việc hơn trên mỗi watt-second; nhưng power draw có thể tăng. Cần đo joules/request hoặc energy per token/sample khi năng lượng là tiêu chí.

## 24. Ví dụ so sánh ba phương án

Giả sử một classifier có baseline FP32 và hai biến thể nén. Số liệu sau chỉ là ví dụ giả định trên cùng workload/hardware:

| Metric | A: FP32 baseline | B: INT8 PTQ | C: Student distilled |
|---|---:|---:|---:|
| Artifact size | 400 MB | 110 MB | 120 MB |
| Peak runtime memory | 1.8 GiB | 0.9 GiB | 0.7 GiB |
| p50 latency | 24 ms | 15 ms | 12 ms |
| p95 latency | 38 ms | 23 ms | 19 ms |
| Throughput | 420 req/s | 650 req/s | 720 req/s |
| Accuracy | 94.0% | 93.5% | 93.2% |

Diễn giải:
- B giảm artifact khoảng 72.5% so với A, peak memory giảm 50%, latency và throughput tốt hơn trong ví dụ.
- C có artifact lớn hơn B một chút nhưng runtime memory thấp hơn và throughput cao hơn.
- A giữ accuracy cao nhất.
- Nếu yêu cầu accuracy tối thiểu 93.5%, C không đạt; B và A đạt.
- Nếu yêu cầu p95 dưới 25 ms và accuracy ít nhất 93.5%, B là phương án phù hợp trong bảng.

Không thể kết luận INT8 luôn nhanh hơn student hoặc distilled model luôn nhỏ hơn quantized model. Kết quả phụ thuộc kernel, kiến trúc và hardware.

## 25. Ví dụ tính cost per request

Giả sử giá một replica là 2.40 USD/giờ. Các throughput dưới đây là kết quả benchmark ở tải bão hòa; utilization hữu ích trong production được giả định là 70%.

Nếu throughput đo được:
- A: 420 req/s.
- B: 650 req/s.
- C: 720 req/s.

Throughput hiệu dụng:
\[
q_A=294,\quad q_B=455,\quad q_C=504\text{ req/s}.
\]

Cost compute/request:
\[
C_A=\frac{2.40}{3600(294)}
\approx2.27\times10^{-6}\text{ USD},
\]
\[
C_B=\frac{2.40}{3600(455)}
\approx1.47\times10^{-6}\text{ USD},
\]
\[
C_C=\frac{2.40}{3600(504)}
\approx1.32\times10^{-6}\text{ USD}.
\]

Đây là cost compute lý thuyết trên mỗi request ở throughput hiệu dụng, chưa cộng storage, network, replicas dự phòng và operations. Nếu A cần hai replicas để đạt cùng SLA p95 hoặc C cần thêm CPU preprocessing, cần đưa các chi phí đó vào so sánh.

## 26. Pareto frontier: không có model thắng mọi mặt

Một phương án bị dominated nếu có một phương án khác:
- Chất lượng không thấp hơn.
- Artifact không lớn hơn.
- Peak memory không cao hơn.
- Latency không chậm hơn.
- Cost không cao hơn.
và ít nhất một tiêu chí tốt hơn.

Các phương án không bị dominated tạo thành Pareto frontier. Người triển khai chọn trong frontier theo ràng buộc sản phẩm: quality floor, memory budget, SLA, throughput demand và cost ceiling.

### 26.1. Chọn theo constraints

Ví dụ:
\[
\min C_{\mathrm{req}}
\]
subject to:
\[
Q\ge Q_{\min},\quad
M_{\mathrm{peak}}\le M_{\max},\quad
L_{p95}\le L_{\max}.
\]

Hoặc tối đa throughput khi có cost ceiling và quality floor. Nêu rõ objective và constraints trước khi benchmark để tránh chọn model chỉ vì một metric đẹp.

## 27. Benchmark công bằng và có thể lặp lại

Một protocol tốt cần:
1. Cố định model version, weights và preprocessing.
2. Cố định test data và metric quality.
3. Chạy cùng hardware, driver, runtime và precision policy.
4. Chạy warm-up để ổn định kernels/cache/compilation.
5. Đo cold start riêng với steady-state.
6. Dùng workload đại diện về batch, sequence/image sizes và concurrency.
7. Đo đủ iterations và báo số requests.
8. Báo p50/p95/p99, throughput và peak memory.
9. Lặp nhiều lần hoặc nhiều runs để kiểm tra biến thiên.
10. Ghi cấu hình và commit/version để tái lập.

Không dùng test set để chọn threshold hoặc tune model nhiều lần rồi báo cùng test score như một estimate độc lập. Tách validation cho tuning và test cho đánh giá cuối.

## 28. Đo latency và throughput đúng cách

Với GPU, kernel execution bất đồng bộ; timer CPU không synchronize có thể chỉ đo thời gian enqueue. Cần synchronize hoặc dùng CUDA events đúng cách. Tuy nhiên, synchronize sau mỗi request tạo benchmark micro-latency và có thể không đại diện cho throughput serving dưới concurrency.

Nên có hai phép đo:
- **Microbenchmark:** đo latency một lần gọi hoặc một batch với synchronization rõ ràng.
- **Load test:** tạo requests đồng thời theo arrival pattern thực, đo queueing, throughput và tail latency.

Đừng so số liệu từ hai loại benchmark như thể cùng điều kiện.

## 29. PyTorch: ước lượng parameter bytes

~~~python
def parameter_report(model):
    parameter_count = sum(
        p.numel() for p in model.parameters()
    )
    parameter_bytes = sum(
        p.numel() * p.element_size()
        for p in model.parameters()
    )
    buffer_bytes = sum(
        b.numel() * b.element_size()
        for b in model.buffers()
    )

    return {
        "parameter_count": parameter_count,
        "parameter_bytes": parameter_bytes,
        "buffer_bytes": buffer_bytes,
        "raw_tensor_mib": (
            parameter_bytes + buffer_bytes
        ) / (1024 ** 2),
    }
~~~

Báo cáo này đo raw tensor storage theo các tensors được liệt kê, không phải serialized artifact size chính xác. Với tied/shared parameters hoặc views có chung underlying storage, phép cộng numel nhân element_size có thể đếm trùng storage. Hãy đo file artifact thực và kiểm tra weight tying khi cần độ chính xác cao.

## 30. PyTorch: benchmark latency và peak memory trên CUDA

~~~python
import time
import torch

@torch.inference_mode()
def benchmark_cuda(model, inputs, warmup=30, iterations=100):
    model.eval()

    for _ in range(warmup):
        _ = model(inputs)

    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()

    latencies_ms = []
    for _ in range(iterations):
        start = time.perf_counter()
        _ = model(inputs)
        torch.cuda.synchronize()
        latencies_ms.append(
            (time.perf_counter() - start) * 1000
        )

    values = torch.tensor(latencies_ms)
    return {
        "p50_ms": torch.quantile(values, 0.50).item(),
        "p95_ms": torch.quantile(values, 0.95).item(),
        "mean_ms": values.mean().item(),
        "throughput_samples_s": (
            inputs.shape[0] / (values.mean().item() / 1000)
        ),
        "peak_allocated_gib": (
            torch.cuda.max_memory_allocated() / (1024 ** 3)
        ),
        "peak_reserved_gib": (
            torch.cuda.max_memory_reserved() / (1024 ** 3)
        ),
    }
~~~

Đây là microbenchmark tuần tự, có synchronize sau mỗi inference để đo latency quan sát được từ CPU. Nó không mô phỏng concurrent serving hoặc pipeline overlap. Peak allocated/reserved còn phụ thuộc tensors/model đã được load trong process; để so sánh memory delta của inference, có thể ghi baseline allocation trước workload rồi báo cả baseline và peak.

Với CPU, không gọi CUDA APIs; dùng cùng warm-up/iteration methodology, cố định thread count và đo đúng runtime/CPU target. Với production serving, bổ sung load test độc lập.

## 31. Đo cold start và load time

Cold start có thể gồm:
- Tải artifact từ registry/object storage.
- Giải nén hoặc dequantize.
- Khởi tạo framework/device context.
- Compile kernels hoặc load engine.
- Load tokenizer/preprocessing.
- Warm-up model.

Đo riêng artifact download time, process startup time, model load-to-ready time, first-request latency và warm steady-state latency.

Model nhỏ hơn có thể giảm transfer/load time nhưng nếu compile/initialization chiếm phần lớn, end-to-end cold start vẫn có thể không giảm tương ứng.

## 32. Phân tích memory peak theo workload

Peak memory nên được đo trên các trường hợp có khả năng gây tải lớn:
- Batch size tối đa.
- Sequence/context length tối đa.
- Output generation dài.
- Image resolution cao nhất.
- Audio window dài.
- Concurrent requests tối đa.
- Dynamic batch sau khi padding/packing.

Dành headroom cho fragmentation, allocator reserve, concurrent requests và biến thiên input. Chạy vừa khít giới hạn VRAM trong một microbenchmark không đủ an toàn cho production.

## 33. Đọc kết quả theo failure modes

Khi model nén không cải thiện như kỳ vọng, kiểm tra:
- File giảm nhưng runtime load lại thành FP16/FP32?
- Kernel low-bit có thật sự được dùng?
- Sparse tensors có được xử lý bằng sparse kernels?
- CPU/GPU transfer có trở thành bottleneck?
- Preprocessing hoặc tokenizer chiếm latency?
- Batch/concurrency có làm peak memory tăng?
- Quantization làm quality giảm ở class/horizon/domain nào?
- Có graph fallback hoặc unsupported operators không?

Profiler/runtime logs giúp xác nhận execution path thay vì suy đoán từ tên format.

## 34. Các lỗi thường gặp khi so sánh

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Dùng parameter count thay file size | Bỏ qua dtype/metadata/assets | Đo artifact thực |
| Dùng file size thay runtime memory | Bỏ qua activations/workspace/cache | Đo peak RAM/VRAM |
| Cho rằng pruning zeros tự tăng tốc | Dense kernel vẫn xử lý tensor dense | Dùng structured/supported sparsity |
| Cho rằng INT8 luôn nhanh hơn FP16 | Phụ thuộc kernel và hardware | Benchmark runtime mục tiêu |
| Chỉ báo mean latency | Che giấu tail latency | Báo p50/p95/p99 |
| So throughput khác batch/concurrency | Không cùng workload | Cố định load conditions |
| Đo GPU bằng timer CPU không sync | Kernel bất đồng bộ | CUDA events hoặc synchronize |
| Trộn cold start và steady state | Không biết bottleneck startup | Báo riêng từng giai đoạn |
| Bỏ qua quality drop | Model nhanh nhưng không đạt task | Đặt quality floor |
| Tính cost từ peak benchmark throughput | Overestimate capacity production | Dùng effective throughput/utilization |
| Bỏ replicas dự phòng/idle time | Underestimate cost | Tính toàn bộ serving footprint |
| Không kiểm tra subgroup | Average che giấu regression | Báo per-class/per-domain metrics |

## 35. Quy trình lựa chọn model cho deployment

1. **Chốt yêu cầu:** task quality floor, SLA p95/p99, memory budget, throughput và cost ceiling.
2. **Tạo baseline:** lưu model/runtime/hardware versions và quality metrics.
3. **Tạo candidates:** quantization, structured pruning, distillation hoặc architecture variants.
4. **Đo artifact:** serialized file và deployment package.
5. **Đo runtime memory:** weights, peak activations, workspace/cache ở workload cực đại.
6. **Đo latency:** cold start, p50/p95/p99, TTFT/TPOT nếu có generation.
7. **Đo throughput:** batch/concurrency và arrival pattern đại diện.
8. **Đo quality:** cùng test set, per-class/subgroup và task-specific metrics.
9. **Tính cost:** effective throughput, utilization, replicas, storage/network/operations.
10. **Loại candidates vi phạm constraints:** quality, memory, SLA hoặc capacity.
11. **So Pareto frontier:** chọn phương án phù hợp mục tiêu sản phẩm.
12. **Pilot:** chạy traffic thực có giám sát và kiểm tra drift/regressions.
13. **Version hóa:** model artifact, quantization config, runtime, benchmark scripts và kết quả.

## 36. Bài tập thực hành

### Bài A — Raw weight size

Một model có 250 triệu parameters.

1. Tính raw weight size theo FP32, FP16 và INT8 theo MB thập phân.
2. Tính compression ratio của FP16 và INT8 so với FP32.
3. Nêu hai lý do artifact thực tế có thể lớn hơn raw weight size.

### Bài B — File size và runtime memory

Một model file có kích thước 300 MB. Khi inference, process sử dụng 1.2 GiB GPU memory.

1. Vì sao runtime memory lớn hơn file?
2. Nêu bốn thành phần có thể góp vào 1.2 GiB.
3. Cần đo thêm gì để biết peak memory dưới production load?

### Bài C — KV cache

Một decoder có batch \(B=2\), context \(T=1024\), 24 layers, 8 KV heads, head dimension 128 và BF16 (2 bytes).

1. Tính KV cache theo bytes.
2. Đổi sang MiB.
3. Nếu batch tăng gấp đôi, cache thay đổi thế nào?

### Bài D — Compression ratio

Artifact baseline là 640 MB, artifact nén là 160 MB.

1. Tính compression ratio.
2. Tính phần trăm saving.
3. Vì sao không thể suy ra latency cũng giảm 4 lần?

### Bài E — Latency và throughput

Một batch 16 samples chạy trong 40 ms.

1. Tính throughput samples/second.
2. Nếu chuyển sang batch 1 mất 5 ms/sample, throughput là bao nhiêu?
3. Vì sao latency của một request và throughput hệ thống có thể dẫn đến lựa chọn khác nhau?

### Bài F — Cost per request

Một replica giá 3 USD/giờ, throughput benchmark là 500 requests/s và utilization hữu ích là 60%.

1. Tính effective throughput.
2. Tính compute cost/request theo USD.
3. Nêu ba thành phần cost chưa được tính.

### Bài G — Chọn phương án theo constraints

Một ứng dụng yêu cầu accuracy ít nhất 92%, p95 latency không quá 25 ms và peak memory không quá 1 GiB.

| Candidate | Accuracy | p95 | Peak memory |
|---|---:|---:|---:|
| A | 94.0% | 32 ms | 1.4 GiB |
| B | 92.8% | 22 ms | 0.9 GiB |
| C | 91.5% | 15 ms | 0.7 GiB |

1. Candidate nào thỏa cả ba constraints?
2. Vì sao C không được chọn dù nhanh và nhỏ nhất?
3. Nếu quality floor giảm còn 91%, có cần so cost nữa không?

### Bài H — Thiết kế benchmark

Bạn cần so sánh FP16 và INT8 trên GPU production.

1. Nêu ít nhất sáu điều kiện phải cố định.
2. Cần báo những quality, memory, latency và throughput metrics nào?
3. Vì sao phải kiểm tra runtime/kernel thực tế?

## 37. Tự đối chiếu

**Bài A:** FP32 \(=250\times10^6\times4=1.000\) MB; FP16 \(=500\) MB; INT8 \(=250\) MB. Compression ratio lần lượt là 2 lần và 4 lần so với FP32. Artifact còn có thể chứa scales/zero-points, buffers, tokenizer/config và metadata.

**Bài B:** Runtime cần weights đã load, activations, workspace, framework/allocator overhead và có thể có KV cache. Để đánh giá production, đo peak memory ở batch/context/concurrency tối đa và các input shapes đại diện.

**Bài C:** \(M=2\times2\times1024\times24\times8\times128\times2=201.326.592\) bytes, tương đương 192 MiB. Nếu batch tăng gấp đôi, KV cache tăng gấp đôi khi các yếu tố khác giữ nguyên.

**Bài D:** Compression ratio \(=640/160=4\). Saving \(=1-160/640=75\%\). Latency còn phụ thuộc kernels, compute, memory bandwidth, shapes và runtime; file nhỏ không bảo đảm execution nhanh hơn.

**Bài E:** Batch throughput \(=16/0.040=400\) samples/s. Batch 1 throughput \(=1/0.005=200\) samples/s. Batch lớn amortize overhead nên throughput cao hơn, nhưng từng request có thể phải chờ batching và có latency khác.

**Bài F:** Effective throughput \(=500\times0.60=300\) req/s. Cost/request \(=3/[3600(300)]\approx2.78\times10^{-6}\) USD. Chưa tính storage, network, replicas dự phòng, idle time, operations và retries.

**Bài G:** Chỉ B thỏa cả ba constraints: accuracy 92.8%, p95 22 ms và peak 0.9 GiB. C vi phạm accuracy floor dù nhanh và nhỏ. Nếu floor giảm còn 91%, A vẫn vi phạm latency/memory, B và C có thể khả thi; cần so thêm cost/throughput và chất lượng theo class trước khi chọn.

**Bài H:** Cố định model/task weights hoặc checkpoint, test data/preprocessing, batch/sequence shapes, hardware, driver/runtime, thread/concurrency, warm-up và precision policy ngoài biến đang thử. Báo task metrics/per-class quality, artifact size, peak allocated/reserved memory, p50/p95/p99, throughput và cold-start. Kiểm tra kernel/runtime vì format INT8 có thể fallback hoặc dequantize, khiến lợi ích dự kiến không xuất hiện.

## 38. Ghi nhớ

- Parameter count, raw weight bytes, serialized artifact size và runtime memory là các đại lượng khác nhau.
- Raw weight size gần bằng \(P\times b/8\), nhưng artifact còn có metadata, buffers và assets.
- Runtime memory gồm weights, activations, workspace, cache và runtime overhead.
- Với autoregressive Transformer, KV cache có thể tăng theo batch, context length, layers và KV heads.
- Latency mô tả thời gian mỗi request; throughput mô tả lượng công việc hoàn thành mỗi giây.
- p50/p95/p99, TTFT và inter-token latency cần được chọn theo loại sản phẩm.
- FLOPs, sparsity và compression ratio không tự động dự báo latency.
- Quantization cần kernel/hardware support; pruning chỉ tăng tốc khi runtime khai thác sparsity hoặc cấu trúc tensor đã giảm.
- Distillation và architecture changes tạo một model khác; cần đo quality và runtime như một candidate độc lập.
- Cost/request phải dùng effective throughput và tính utilization, replicas, idle time cùng chi phí phụ trợ.
- Chọn model trên Pareto frontier dưới quality, memory, SLA và cost constraints.
- Benchmark phải cùng workload/hardware/runtime, đo cold start riêng, lặp lại và ghi version để tái lập.

Một model nén tốt là model đáp ứng chất lượng nhiệm vụ và giới hạn triển khai trong workload thực. Đánh giá đúng cần đo artifact, peak memory, latency, throughput và cost trên cùng runtime/hardware, sau đó chọn phương án theo constraints và Pareto trade-off thay vì dựa vào một con số compression ratio.

