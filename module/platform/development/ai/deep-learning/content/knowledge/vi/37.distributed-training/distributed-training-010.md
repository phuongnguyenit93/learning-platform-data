# Đánh giá strong scaling, weak scaling và hiệu quả tài nguyên

Trong module **AI_DEEP_LEARNING**, huấn luyện phân tán cho phép chia công việc học sâu trên nhiều GPU hoặc nhiều máy để rút ngắn thời gian huấn luyện, tăng thông lượng và xử lý mô hình/dữ liệu lớn hơn. Tuy nhiên, tăng số thiết bị không đồng nghĩa thời gian sẽ giảm theo tỷ lệ tương ứng. Mỗi worker cần đồng bộ gradient, trao đổi dữ liệu, chờ worker chậm nhất và chia sẻ tài nguyên mạng, CPU, storage. Khi quy mô tăng, các chi phí này có thể chiếm phần lớn thời gian chạy.

**Strong scaling** đo khả năng giải quyết cùng một bài toán nhanh hơn khi tăng số tài nguyên tính toán. **Weak scaling** đo khả năng giữ thời gian xử lý gần ổn định khi cả quy mô bài toán và tài nguyên tăng cùng tỷ lệ. **Resource efficiency** xem xét mức sử dụng GPU, bộ nhớ, mạng, năng lượng và chi phí để đạt một mức thông lượng hoặc chất lượng mô hình. Ba góc nhìn này bổ sung cho nhau: benchmark chỉ báo samples/second có thể che giấu việc mô hình hội tụ chậm hơn hoặc tiêu thụ nhiều GPU-hours hơn.

Bài học thuộc chương **Huấn luyện phân tán** trình bày định nghĩa và công thức speedup/efficiency; liên hệ với định luật Amdahl và Gustafson; cách thiết kế strong/weak scaling cho data-parallel training; các nút thắt compute, communication, input pipeline và synchronization; cách đo throughput, memory, utilization, MFU, energy và cost; cùng quy trình benchmark có thể tái lập. Các ví dụ PyTorch minh họa đo thời gian đồng bộ trên nhiều rank, tạo DataLoader với DistributedSampler và thu thập bộ nhớ GPU. Bài học cũng nhấn mạnh rằng hiệu năng hệ thống phải được báo cáo song song với thời gian đạt chất lượng mục tiêu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mục đích của distributed training và các loại parallelism phổ biến.
2. Định nghĩa strong scaling và weak scaling.
3. Tính speedup, parallel efficiency và weak-scaling efficiency.
4. Phân biệt global batch size với per-device batch size.
5. Thiết kế phép đo strong scaling cho workload cố định.
6. Thiết kế phép đo weak scaling khi workload tăng theo số worker.
7. Giải thích giới hạn tăng tốc bằng định luật Amdahl và Gustafson.
8. Phân tích compute time, communication time, input wait và synchronization.
9. Đo global throughput, per-device throughput và step latency.
10. Phân biệt step time với time-to-train và time-to-accuracy.
11. Đánh giá tác động của gradient all-reduce và network topology.
12. Phân tích input pipeline, storage và data sharding.
13. Đo peak GPU memory, utilization, bandwidth và Model FLOPs Utilization.
14. Ước lượng năng lượng, chi phí và hiệu quả tài nguyên.
15. Sử dụng warmup, synchronization, repeated runs và rank-level timing đúng cách.
16. Triển khai benchmark distributed bằng PyTorch DDP.
17. Nhận diện các lỗi như đo thiếu CUDA synchronization hoặc chỉ đo rank 0.
18. So sánh DDP, FSDP và các chiến lược parallelism theo workload.
19. Thiết kế bảng kết quả strong/weak scaling có thể tái lập.
20. Đưa ra quyết định mở rộng hạ tầng dựa trên quality, throughput và cost.

## 2. Vì sao phải đánh giá scaling?

Một mô hình có thể huấn luyện trên một GPU trong vài ngày. Thêm GPU có thể rút ngắn thời gian, nhưng cần trả lời ba câu hỏi:

- Thời gian chạy giảm được bao nhiêu khi tăng thiết bị?
- Khi số thiết bị tăng, mỗi thiết bị có được sử dụng hiệu quả không?
- Mức tăng tốc có làm thay đổi batch size, convergence, accuracy hoặc tổng chi phí không?

Ví dụ, một job chạy trên 8 GPU có thể đạt throughput cao gấp 6 lần một GPU. Đây là tăng tốc hữu ích, nhưng efficiency theo số GPU là 75%. Nếu learning rate hoặc global batch thay đổi khiến số bước cần hội tụ tăng gấp đôi, thời gian tới chất lượng mục tiêu có thể không giảm như throughput gợi ý.

### 2.1. Ba cấp độ kết quả

| Cấp độ | Câu hỏi | Ví dụ chỉ số |
|---|---|---|
| Kernel/step | Một bước tính toán mất bao lâu? | Step latency, kernel time |
| Training system | Hệ thống xử lý bao nhiêu dữ liệu? | Samples/s, tokens/s, GPU-hours |
| Learning outcome | Bao lâu đạt chất lượng yêu cầu? | Time-to-accuracy, steps-to-target |

Không thay thế một cấp độ bằng cấp độ khác. Step time thấp không đảm bảo convergence nhanh.

### 2.2. Định nghĩa workload trước khi đo

Cần ghi rõ model, input shape, precision, optimizer, global/local batch, sequence length, số bước, gradient accumulation, data pipeline và tiêu chí dừng. Nếu các cấu hình khác nhau, so sánh scaling có thể không còn công bằng.

## 3. Các hình thức parallelism trong deep learning

### 3.1. Data parallelism

Mỗi worker giữ một bản sao mô hình và xử lý một phần mini-batch. Sau backward pass, gradients được đồng bộ để các replicas cập nhật cùng parameters. PyTorch DistributedDataParallel (DDP) là một cách triển khai phổ biến.

### 3.2. Model parallelism

Mô hình được chia thành các phần trên nhiều thiết bị vì một thiết bị không đủ bộ nhớ hoặc muốn tăng compute song song. Có thể chia theo layers, tensors hoặc pipeline stages.

### 3.3. Tensor parallelism

Một số phép toán lớn, chẳng hạn matrix multiplication, được chia theo chiều tensor giữa nhiều GPU. Các phép toán cần collective communication để kết hợp kết quả.

### 3.4. Pipeline parallelism

Các layers được chia thành stages. Micro-batches đi qua các stages để tăng mức độ chồng lấp tính toán; pipeline bubbles và stage imbalance làm giảm hiệu quả.

### 3.5. Hybrid parallelism

Mô hình lớn có thể kết hợp data, tensor và pipeline parallelism. Khi đó cần phân biệt:
- Data-parallel degree.
- Tensor-parallel degree.
- Pipeline-parallel degree.
- Tổng số devices và cách nhóm devices.

Công thức scaling vẫn dùng tổng số tài nguyên trong một phép đo, nhưng phân tích bottleneck cần xét topology và nhóm communication cụ thể.

## 4. Strong scaling

Strong scaling giữ **tổng kích thước bài toán cố định** rồi tăng số tài nguyên tính toán. Mục tiêu là hoàn thành cùng một lượng công việc trong thời gian ngắn hơn.

Trong huấn luyện học sâu, một thiết kế thường gặp là giữ global batch size, số optimizer steps và tổng số samples cố định. Khi tăng số GPU, per-device batch giảm tương ứng nếu không thay gradient accumulation.

Thời gian chạy trên p workers là \(T_p\), thời gian trên một worker là \(T_1\). Strong-scaling speedup:

\[
S(p)=\frac{T_1}{T_p}.
\]

Parallel efficiency:

\[
E(p)=\frac{S(p)}{p}
=\frac{T_1}{pT_p}.
\]

Lý tưởng, S(p)=p và E(p)=1. Thực tế, communication, synchronization và phần việc tuần tự làm efficiency giảm.

### 4.1. Ví dụ

Giả sử cùng một training workload có thời gian đo như sau:

| GPU | Thời gian | Speedup | Efficiency |
|---:|---:|---:|---:|
| 1 | 240 ms/step | 1.00x | 100% |
| 2 | 130 ms/step | 1.85x | 92.3% |
| 4 | 78 ms/step | 3.08x | 76.9% |
| 8 | 58 ms/step | 4.14x | 51.7% |

Ở 8 GPU, thời gian mỗi step giảm khoảng 4.14 lần, nhưng hiệu quả trung bình trên mỗi GPU còn khoảng 51.7%. Tăng từ 4 lên 8 GPU vẫn cải thiện latency, nhưng lợi ích biên thấp hơn.

### 4.2. Khi nào strong scaling hữu ích?

- Một tập dữ liệu cố định cần huấn luyện nhanh hơn.
- Cần rút ngắn thời gian thử nghiệm hoặc time-to-result.
- Mô hình đã vừa bộ nhớ trên một GPU nhưng muốn giảm thời gian epoch.
- Cần so sánh mức tăng tốc của cùng một cấu hình training.

### 4.3. Giới hạn trong deep learning

Khi global batch cố định, local batch giảm khi tăng worker. Một số GPU có thể không đạt hiệu suất tốt ở batch nhỏ; phần compute trên mỗi worker giảm trong khi communication gradient không giảm tương ứng. Khi local batch quá nhỏ, overhead kernel và collective communication có thể chiếm tỷ trọng lớn.

## 5. Weak scaling

Weak scaling tăng kích thước bài toán cùng tỷ lệ với số tài nguyên, thường giữ **workload trên mỗi worker** gần như cố định. Mục tiêu là xem hệ thống có thể xử lý bài toán lớn hơn mà thời gian xử lý không tăng nhiều hay không.

Nếu một worker xử lý workload W trong thời gian \(T_1(W)\), p workers xử lý workload xấp xỉ pW trong thời gian \(T_p(pW)\), weak-scaling efficiency có thể định nghĩa:

\[
E_{weak}(p)=\frac{T_1(W)}{T_p(pW)}.
\]

Lý tưởng, \(T_p(pW)\approx T_1(W)\), nên efficiency gần 1. Nếu thời gian tăng do communication hoặc contention, efficiency giảm.

### 5.1. Weak scaling trong data parallel training

Cách triển khai phổ biến là giữ per-device batch size B_local cố định. Khi tăng p GPU:

\[
B_{global}=pB_{local}.
\]

Ví dụ mỗi GPU xử lý 64 samples:
- 1 GPU: global batch 64.
- 2 GPU: global batch 128.
- 4 GPU: global batch 256.
- 8 GPU: global batch 512.

Nếu step time gần như không tăng, weak scaling tốt. Throughput tổng sẽ tăng gần tỷ lệ p.

### 5.2. Thay đổi global batch làm thay đổi optimization

Weak-scaling benchmark không mặc định giữ nguyên quá trình học. Global batch tăng có thể:
- Thay đổi gradient noise.
- Cần learning-rate scaling hoặc warmup.
- Thay đổi số optimizer steps trên mỗi epoch.
- Ảnh hưởng generalization và convergence.
- Cần điều chỉnh weight decay, scheduler hoặc gradient accumulation.

Do đó cần báo riêng **system weak scaling** và **training-quality scaling**. Phép đo step time chỉ trả lời hệ thống xử lý workload lớn hơn ra sao.

### 5.3. Khi nào weak scaling hữu ích?

- Dữ liệu hoặc model workload tăng theo số GPU.
- Cần mở rộng số samples, tokens hoặc sequence length được xử lý đồng thời.
- Cần kiểm tra cluster có giữ throughput trên mỗi GPU khi mở rộng hay không.
- Muốn biết network/storage có chịu được tải tăng tuyến tính không.

## 6. Strong scaling và weak scaling: so sánh

| Thuộc tính | Strong scaling | Weak scaling |
|---|---|---|
| Tổng workload | Cố định | Tăng theo số worker |
| Workload mỗi worker | Giảm khi thêm worker | Gần cố định |
| Global batch trong data parallel | Thường cố định | Thường tăng theo worker |
| Mục tiêu | Giảm thời gian cùng bài toán | Giữ thời gian khi bài toán lớn hơn |
| Chỉ số chính | Speedup, parallel efficiency | Weak-scaling efficiency, throughput |
| Rủi ro so sánh | Local batch quá nhỏ | Optimization thay đổi do global batch |

### 6.1. Không trộn hai protocol

Nếu tăng số GPU và đồng thời tăng global batch, đó thường là weak-scaling-style experiment. Không nên gọi kết quả đó là strong scaling cho cùng một workload.

### 6.2. Có thể dùng cả hai

Một hệ thống production thường cần cả:
- Strong scaling để rút ngắn thời gian hoàn thành một run.
- Weak scaling để dự báo khả năng mở rộng workload hoặc dataset.

## 7. Global batch, local batch và gradient accumulation

Với p workers, mỗi worker xử lý local batch \(B_l\), và gradient accumulation factor A:

\[
B_{global}=pB_lA
\]

trong điều kiện các micro-batches có kích thước bằng nhau và optimizer step chỉ diễn ra sau A micro-batches.

### 7.1. Strong scaling với global batch cố định

Nếu giữ \(B_{global}\) và A cố định, local batch phải giảm khi p tăng. Đây là một phép thử scaling rõ ràng nhưng có thể làm GPU kém bận ở local batch nhỏ.

### 7.2. Weak scaling với local batch cố định

Giữ \(B_l\) và A cố định thì global batch tăng theo p. Điều này giữ workload compute gần cố định trên mỗi GPU nhưng thay đổi optimizer batch.

### 7.3. Gradient accumulation không miễn phí

Accumulation có thể mô phỏng global batch lớn hơn khi memory hạn chế, nhưng nhiều micro-steps làm tăng launch overhead và có thể giảm overlap. Với DDP, có thể dùng cơ chế trì hoãn gradient synchronization ở các micro-steps trung gian; nếu đồng bộ mọi micro-step, communication cost tăng.

### 7.4. BatchNorm và batch semantics

BatchNorm trong DDP thường tính statistics theo local batch, trừ khi dùng SyncBatchNorm. Khi local batch thay đổi trong strong scaling, behavior có thể khác dù global batch giữ nguyên. Đây là yếu tố cần kiểm soát trong benchmark.

## 8. Tính throughput và speedup từ số đo

Nếu global batch là B và step time là t giây:

\[
Throughput=\frac{B}{t}
\quad\text{samples/second}.
\]

Với sequence models, có thể báo tokens/second; với video, clips/second hoặc frames/second.

### 8.1. Ví dụ strong scaling

Với global batch 256 và step times trong bảng ở mục 4:
- 1 GPU: 256 / 0.240 ≈ 1,067 samples/s.
- 2 GPU: 256 / 0.130 ≈ 1,969 samples/s.
- 4 GPU: 256 / 0.078 ≈ 3,282 samples/s.
- 8 GPU: 256 / 0.058 ≈ 4,414 samples/s.

Throughput tăng nhưng không tuyến tính theo số GPU.

### 8.2. Ví dụ weak scaling

Giữ local batch 64 và step time đo được:

| GPU | Global batch | Step time | Global throughput | Weak efficiency |
|---:|---:|---:|---:|---:|
| 1 | 64 | 70 ms | 914 samples/s | 100% |
| 2 | 128 | 73 ms | 1,753 samples/s | 95.9% |
| 4 | 256 | 79 ms | 3,241 samples/s | 88.6% |
| 8 | 512 | 91 ms | 5,626 samples/s | 76.9% |

Thời gian step tăng từ 70 lên 91 ms, nhưng throughput tổng vẫn tăng. Weak-scaling efficiency ở 8 GPU là 70/91 ≈ 76.9%.

### 8.3. Per-device throughput

\[
Throughput_{perGPU}
=
\frac{Throughput_{global}}{p}.
\]

Chỉ số này giúp nhận ra một GPU bổ sung có làm tăng throughput tương xứng hay không. Cần ghi rõ batch size và workload.

## 9. Định luật Amdahl

Amdahl's law mô tả giới hạn speedup khi một phần công việc không thể song song hóa. Nếu s là tỷ lệ tuần tự và phần còn lại có thể chia đều cho p workers:

\[
S(p)=\frac{1}{s+\frac{1-s}{p}}.
\]

Parallel efficiency tương ứng:

\[
E(p)=\frac{1}{ps+(1-s)}.
\]

Khi p tiến tới vô hạn:

\[
S_{max}=\frac{1}{s}.
\]

### 9.1. Ví dụ

Nếu 10% workload là tuần tự (s=0.1), speedup tối đa theo mô hình Amdahl là 10 lần, dù có thêm bao nhiêu GPU. Trong distributed training, phần tuần tự có thể gồm preprocessing, optimizer step, checkpoint coordination hoặc các đoạn không được parallelize.

### 9.2. Amdahl mở rộng cho communication

Một mô hình gần thực tế hơn:

\[
T_p=
T_{serial}
+\frac{T_{compute}}{p}
+T_{comm}(p)
+T_{input}(p)
+T_{sync}(p).
\]

Communication và synchronization có thể tăng theo p hoặc theo topology, nên speedup thực tế thấp hơn công thức Amdahl cơ bản.

## 10. Định luật Gustafson

Gustafson's law xem xét trường hợp workload tăng cùng số processors. Nếu s là tỷ lệ tuần tự của thời gian chạy trên hệ thống p workers:

\[
S_G(p)=p-s(p-1).
\]

Góc nhìn này phù hợp với weak scaling: khi có thêm tài nguyên, ta giải bài toán lớn hơn trong khoảng thời gian tương tự.

### 10.1. Diễn giải

Nếu phần lớn workload có thể parallelize và phần tuần tự nhỏ, hệ thống có thể xử lý quy mô lớn hơn gần tuyến tính. Tuy nhiên, giả định này không tự bảo đảm communication, memory hoặc data input tăng hiệu quả.

### 10.2. Amdahl và Gustafson không mâu thuẫn

Amdahl hỏi “cùng một bài toán nhanh hơn bao nhiêu?”. Gustafson hỏi “với nhiều processors hơn, có thể giải bài toán lớn hơn trong thời gian tương tự đến đâu?”. Chọn định luật theo câu hỏi benchmark.

## 11. Communication overhead và gradient synchronization

Trong DDP, mỗi rank tính gradients trên local batch rồi đồng bộ gradients bằng collective communication, thường là all-reduce. Mọi rank cần có gradients nhất quán trước optimizer update.

### 11.1. Chi phí all-reduce

Thời gian communication phụ thuộc:
- Kích thước gradient tensors.
- Số ranks.
- Network bandwidth và latency.
- Topology trong node và giữa nodes.
- Collective algorithm.
- Bucket size và overlap với backward computation.

Một ước lượng đơn giản cho ring all-reduce với gradient payload G là lượng dữ liệu gửi/nhận trên mỗi rank cùng bậc \(2\frac{p-1}{p}G\), tùy cách tính send/receive và thuật toán thực tế. Đây chỉ là mô hình gần đúng, không thay thế profiling.

### 11.2. Compute–communication overlap

DDP có thể chia gradients thành buckets và bắt đầu all-reduce khi bucket sẵn sàng trong backward pass. Nếu communication được overlap tốt, phần communication ẩn dưới compute; nếu gradient bucket đến muộn hoặc mạng chậm, rank phải chờ.

### 11.3. Communication-bound training

Dấu hiệu:
- GPU utilization thấp trong khi network bận.
- Step time tăng mạnh khi tăng nodes.
- Communication chiếm phần lớn critical path.
- Tăng compute per rank cải thiện efficiency.

Có thể cải thiện bằng cách tăng local work, điều chỉnh bucket size, overlap, topology, precision hoặc chọn parallelism phù hợp. Mọi thay đổi cần benchmark lại.

## 12. Synchronization và stragglers

Distributed synchronous training tiến theo nhịp chậm nhất: một rank chậm có thể khiến các rank còn lại chờ collective hoặc barrier.

Nguyên nhân straggler:
- GPU khác thế hệ hoặc đang chia sẻ tài nguyên.
- CPU data loading chậm.
- Storage/network không đồng đều.
- Batch shapes khác nhau.
- Augmentation có thời gian biến thiên.
- Thermal throttling hoặc background jobs.

### 12.1. Đo per-rank latency

Ghi step time của từng rank, sau đó xem max, median và spread. Thời gian wall-clock của synchronous step gần với rank chậm nhất, không phải trung bình rank.

### 12.2. Tránh barrier thừa

Barrier giúp đồng bộ mốc đo, nhưng nếu đặt trong mỗi training step ngoài thiết kế thuật toán, nó có thể thêm overhead. Chỉ dùng ở ranh giới benchmark hoặc khi thật sự cần đồng bộ.

### 12.3. Load balancing

Đảm bảo mỗi rank có số lượng và shape công việc phù hợp. Với variable-length sequences, bucketing hoặc dynamic batching có thể giảm stragglers nhưng phải giữ đúng semantics dữ liệu.

## 13. Input pipeline và data scaling

GPU có thể chờ dữ liệu ngay cả khi compute kernel nhanh. Distributed training làm tăng số samples cần đọc đồng thời và có thể tạo storage contention.

Các thành phần:
- Storage throughput và metadata operations.
- Dataset sharding.
- DataLoader workers.
- CPU decode/augmentation.
- Host-to-device transfer.
- Pinned memory và prefetch.
- Cache locality.

### 13.1. DistributedSampler

Trong DDP, mỗi rank cần xử lý shard riêng để tránh lặp toàn bộ dataset. Khi shuffle theo epoch, gọi sampler.set_epoch(epoch) để các ranks tạo thứ tự shuffle nhất quán nhưng thay đổi giữa epochs.

### 13.2. DataLoader workers

Tăng num_workers có thể tăng input throughput đến một điểm, sau đó CPU contention và context switching làm hiệu quả giảm. Số workers tối ưu phụ thuộc storage, preprocessing và số ranks trên node.

### 13.3. Đo input wait

Theo dõi thời gian lấy batch và thời gian GPU step riêng. Nếu GPU idle giữa batches, cần profiling data pipeline thay vì chỉ tăng GPU count.

## 14. Compute efficiency và kernel performance

Không phải mọi workload đều tận dụng hết GPU. Hiệu năng phụ thuộc:
- Batch size và tensor shapes.
- Precision (FP32, TF32, FP16, BF16).
- Kernel fusion.
- Memory access patterns.
- Tensor Core usage.
- Model architecture.
- Compiler/graph capture.
- Kernel launch overhead.

### 14.1. Small workloads

Khi batch nhỏ hoặc model nhỏ, kernel launch và Python overhead có thể chiếm tỷ trọng lớn. Thêm GPU làm mỗi rank có ít việc hơn và scaling giảm.

### 14.2. Large workloads

Workload lớn hơn có thể tăng arithmetic intensity và sử dụng GPU tốt hơn. Tuy nhiên, activation memory, network communication và input pipeline cũng tăng.

### 14.3. Precision phải được ghi rõ

Không so sánh throughput FP32 với BF16 rồi kết luận scaling tốt hơn nếu chưa tách ảnh hưởng precision. Mixed precision có thể giảm compute/memory cost nhưng phải kiểm tra numerical stability và model quality.

## 15. Memory efficiency

Bộ nhớ GPU gồm:
- Model parameters.
- Gradients.
- Optimizer states.
- Activations.
- Temporary buffers và communication buckets.
- CUDA context/workspace.

### 15.1. DDP

DDP thường giữ bản sao model, gradients và optimizer states trên mỗi rank. Tăng số GPU không tự chia nhỏ memory footprint của mỗi model replica; nó chủ yếu tăng aggregate compute và batch capacity.

### 15.2. FSDP và optimizer-state sharding

FSDP/ZeRO có thể shard parameters, gradients và optimizer states để giảm memory trên mỗi device. Đổi lại, cần communication để gather/scatter tensors trong forward/backward. Memory efficiency và throughput phải được đo cùng nhau.

### 15.3. Activation checkpointing

Checkpointing giữ ít activations hơn và tính lại một số forward operations trong backward. Nó giảm memory nhưng tăng compute time. Khi benchmark, ghi rõ checkpointing policy.

### 15.4. Peak memory

Đo peak allocated và reserved memory. Allocated là memory tensors đang dùng bởi PyTorch allocator; reserved gồm vùng allocator giữ lại. Hai số khác nhau và không nên cộng lại.

## 16. GPU utilization, bandwidth và MFU

### 16.1. GPU utilization

GPU utilization thường phản ánh tỷ lệ thời gian GPU có hoạt động kernel. Nó không trực tiếp cho biết GPU có đạt throughput tối đa hay không. GPU có thể bận nhưng chạy kernel kém hiệu quả.

### 16.2. Memory bandwidth utilization

Đo lượng dữ liệu đọc/ghi so với băng thông HBM khả dụng. Một workload memory-bound có thể không đạt FLOPs peak dù GPU đang bận.

### 16.3. Model FLOPs Utilization (MFU)

MFU thường được định nghĩa:

\[
MFU=
\frac{\text{achieved model FLOPs/s}}
{\text{theoretical peak FLOPs/s for chosen precision}}.
\]

Cần ước lượng model FLOPs đúng và dùng peak phù hợp precision/hardware. MFU hữu ích cho training workloads lớn nhưng không phải metric duy nhất cho mọi kiến trúc.

### 16.4. MFU khác GPU utilization

GPU utilization cao không đồng nghĩa MFU cao. Ngược lại, một số workload nhỏ có MFU thấp nhưng vẫn đạt mục tiêu latency hoặc cost. Hãy báo cả context và metric.

## 17. Resource efficiency và cost efficiency

Hiệu quả tài nguyên xem xét kết quả đạt được trên mỗi đơn vị tài nguyên tiêu thụ.

Các chỉ số có thể báo:
- Samples/s/GPU hoặc tokens/s/GPU.
- GPU-hours cho một training run.
- GPU-hours để đạt target validation metric.
- Joules hoặc kWh trên một triệu samples/tokens.
- Cost trên một training run hoặc một đơn vị dữ liệu.
- Peak memory trên mỗi GPU.
- Throughput trên mỗi node.
- Tỷ lệ thời gian GPU bận hữu ích.

### 17.1. Throughput cao chưa chắc cost thấp

Nếu 8 GPU xử lý nhanh hơn 4 GPU 1.5 lần nhưng dùng gấp đôi chi phí theo giờ, chi phí tổng có thể tăng. Cần tính cost-to-target thay vì chỉ throughput.

### 17.2. Energy efficiency

\[
EnergyPerSample=
\frac{\text{total energy}}
{\text{number of processed samples}}.
\]

Đo năng lượng ở ranh giới phần cứng phù hợp và ghi rõ có tính CPU, host, network và cooling hay không. Không so số liệu lấy từ các phạm vi đo khác nhau.

### 17.3. Quality per resource

Một model nhanh hơn nhưng accuracy thấp hơn có thể không phải lựa chọn tốt. Có thể báo Pareto frontier giữa quality, time, GPU-hours và energy.

## 18. End-to-end time-to-train và time-to-accuracy

Step time chỉ là một phần của training run. End-to-end time gồm:
- Startup và distributed initialization.
- Data loading/cache warmup.
- Forward/backward/optimizer.
- Evaluation.
- Checkpoint save/load.
- Validation và logging.
- Recovery/restart nếu có.

### 18.1. Time-to-train

Thời gian từ lúc bắt đầu job đến khi hoàn thành số epochs/steps đã định, bao gồm các overhead được thống nhất trong protocol.

### 18.2. Time-to-accuracy

Thời gian cần để validation metric đạt ngưỡng mục tiêu. Chỉ số này phản ánh cả tốc độ hệ thống lẫn convergence.

### 18.3. Fixed epochs hay fixed steps?

Với dataset cố định, fixed epochs giữ số lần dữ liệu được duyệt gần như nhau. Với global batch thay đổi, số optimizer steps mỗi epoch thay đổi. Vì vậy cần ghi cả epochs, optimizer steps và total samples/tokens seen.

### 18.4. Learning-rate schedule

Warmup và decay theo steps hay theo samples/epochs có thể tạo kết quả khác khi global batch thay đổi. Cần xác định schedule unit và giữ protocol phù hợp với câu hỏi so sánh.

## 19. Thiết kế strong-scaling benchmark

Một strong-scaling experiment nên cố định:
- Model architecture và parameter count.
- Dataset/split và tổng samples.
- Global batch size.
- Optimizer và hyperparameters.
- Precision.
- Số optimizer steps hoặc tổng samples processed.
- Evaluation protocol.

Sau đó tăng số GPUs/nodes theo các mức đã chọn.

### 19.1. Quy trình

1. Chạy baseline trên một GPU hoặc reference configuration.
2. Warm up model, kernels và data pipeline.
3. Đo nhiều lần với workload giống nhau.
4. Tăng số GPU, giữ workload cố định.
5. Ghi step time và end-to-end time.
6. Tính speedup và efficiency.
7. Đo communication, GPU utilization và memory.
8. So sánh validation quality để phát hiện thay đổi semantics.

### 19.2. Nếu một GPU không đủ memory

Chọn một reference configuration p0 có thể chạy được. Khi đó:

\[
S(p;p_0)=\frac{T_{p_0}}{T_p},
\qquad
E(p;p_0)=
\frac{S(p;p_0)}{p/p_0}.
\]

Ghi rõ p0 và không gọi đó là speedup so với một GPU.

## 20. Thiết kế weak-scaling benchmark

Một weak-scaling experiment nên giữ workload trên mỗi worker gần như cố định:
- Local batch.
- Sequence length hoặc input shape.
- Model replica/partition policy.
- Precision.
- Số micro-steps trên mỗi optimizer update nếu có.
- Data pipeline throughput per worker.

Khi tăng p, tăng global workload theo tỷ lệ tương ứng.

### 20.1. Quy trình

1. Chọn local workload W cho một worker.
2. Đo runtime baseline.
3. Tăng số workers và tổng workload lên pW.
4. Đo runtime per step hoặc fixed local-work window.
5. Tính weak-scaling efficiency.
6. Ghi global/per-device throughput.
7. Kiểm tra network, storage và memory contention.
8. Báo thay đổi global batch và validation quality.

### 20.2. Đừng chỉ đo một bước

Một step có thể giữ latency ổn định trong khi data loading, checkpointing hoặc validation trở thành bottleneck ở quy mô lớn. Bổ sung end-to-end run hoặc workload window đại diện.

## 21. Quy tắc đo thời gian đúng

GPU execution thường asynchronous với CPU. Nếu chỉ dùng đồng hồ CPU quanh lời gọi model mà không synchronize, kết quả có thể chỉ đo thời gian enqueue kernels.

Một phép đo đúng cần:
1. Warmup trước khi đo.
2. Synchronize CUDA trước mốc bắt đầu.
3. Barrier giữa ranks nếu benchmark distributed.
4. Đo một đoạn đủ dài, tránh chỉ đo một step.
5. Synchronize CUDA sau đoạn đo.
6. Lấy thời gian lớn nhất giữa ranks cho synchronous workload.
7. Lặp nhiều runs và báo median/percentiles.

### 21.1. Rank chậm nhất quyết định wall time

Nếu mỗi rank đo elapsed riêng, thời gian toàn job của synchronous step được chi phối bởi rank chậm. Dùng max reduction để lấy critical-path timing.

### 21.2. Warmup và compilation

Bỏ warmup iterations khỏi steady-state timing. Nếu benchmark bao gồm compilation/JIT startup thì báo riêng startup time và steady-state time.

### 21.3. Logging và checkpoint

Logging dày hoặc checkpoint đồng thời có thể gây I/O stalls. Ghi rõ benchmark có bao gồm các hoạt động này không.

## 22. PyTorch: đo step latency và global throughput

Ví dụ dưới đây đo phần model-step với batch đã nằm trên GPU, bỏ warmup, đồng bộ CUDA và lấy elapsed time lớn nhất giữa ranks. Mọi rank phải gọi hàm này theo cùng trình tự. Ví dụ giả định local batch size bằng nhau.

```python
import time
import torch
import torch.distributed as dist

def benchmark_model_steps(
    model,
    optimizer,
    inputs,
    targets,
    loss_fn,
    warmup_steps=10,
    measured_steps=50,
):
    model.train()

    def one_step():
        optimizer.zero_grad(set_to_none=True)
        predictions = model(inputs)
        loss = loss_fn(predictions, targets)
        loss.backward()
        optimizer.step()

    for _ in range(warmup_steps):
        one_step()

    torch.cuda.synchronize(inputs.device)
    if dist.is_initialized():
        dist.barrier()

    start = time.perf_counter()
    for _ in range(measured_steps):
        one_step()

    torch.cuda.synchronize(inputs.device)
    elapsed = time.perf_counter() - start

    world_size = dist.get_world_size() if dist.is_initialized() else 1
    elapsed_tensor = torch.tensor(
        elapsed,
        device=inputs.device,
        dtype=torch.float64,
    )

    if dist.is_initialized():
        dist.all_reduce(elapsed_tensor, op=dist.ReduceOp.MAX)

    critical_elapsed = elapsed_tensor.item()
    global_samples = inputs.shape[0] * world_size * measured_steps

    return {
        "critical_elapsed_seconds": critical_elapsed,
        "step_time_seconds": critical_elapsed / measured_steps,
        "global_samples_per_second": global_samples / critical_elapsed,
        "per_device_samples_per_second": (
            inputs.shape[0] * measured_steps / critical_elapsed
        ),
    }
```

Hàm này không đo DataLoader, host-to-device transfer, evaluation hoặc checkpointing vì inputs đã ở GPU. Đây là model-step microbenchmark. Muốn đo end-to-end throughput, cần đưa thời gian lấy batch và transfer vào vùng đo, đồng thời giữ data pipeline thực tế.

## 23. PyTorch: DDP DataLoader và sharding đúng

DistributedSampler phân chia indices giữa các ranks. Mỗi epoch cần gọi set_epoch để thay đổi shuffle order nhất quán.

```python
from torch.utils.data import DataLoader
from torch.utils.data.distributed import DistributedSampler

def make_distributed_loader(
    dataset,
    rank,
    world_size,
    batch_size_per_gpu,
    num_workers=4,
):
    sampler = DistributedSampler(
        dataset,
        num_replicas=world_size,
        rank=rank,
        shuffle=True,
        drop_last=True,
    )

    loader = DataLoader(
        dataset,
        batch_size=batch_size_per_gpu,
        sampler=sampler,
        num_workers=num_workers,
        pin_memory=True,
        persistent_workers=(num_workers > 0),
        drop_last=True,
    )
    return loader, sampler


# At the beginning of each epoch:
# sampler.set_epoch(epoch)
```

Với dataset có kích thước không chia hết cho world size hoặc batch size, drop_last/padding policy ảnh hưởng số samples thực sự được xử lý. Ghi rõ policy để không so sánh throughput trên các lượng dữ liệu khác nhau mà không biết.

## 24. PyTorch: thu thập peak GPU memory

Reset peak counters trước workload được đo. Sau đoạn training đại diện, synchronize rồi đọc allocated và reserved peaks.

```python
import torch

def measure_peak_cuda_memory(run_workload, device):
    torch.cuda.synchronize(device)
    torch.cuda.reset_peak_memory_stats(device)

    run_workload()

    torch.cuda.synchronize(device)
    allocated = torch.cuda.max_memory_allocated(device)
    reserved = torch.cuda.max_memory_reserved(device)

    gib = 1024 ** 3
    return {
        "peak_allocated_gib": allocated / gib,
        "peak_reserved_gib": reserved / gib,
    }
```

Với distributed run, thu thập trên từng rank và báo max/median/min. Peak của rank lớn nhất thường quyết định liệu toàn job có vừa memory hay không.

Ví dụ benchmark step ở mục trước đặt tensor thời gian trên CUDA, phù hợp với process group dùng NCCL. Nếu benchmark dùng backend Gloo, hãy chuyển tensor reduction về CPU hoặc chọn device phù hợp backend; mọi rank vẫn phải tham gia collective theo cùng thứ tự.

## 25. Phân tích profile và bottleneck

Đo tổng thời gian cho biết có vấn đề nhưng không chỉ ra nguyên nhân. Profiling nên phân tách:
- Forward compute.
- Backward compute.
- Optimizer.
- All-reduce/collectives.
- Data loading.
- Host-to-device transfer.
- Synchronization.
- Checkpoint/evaluation.

### 25.1. Compute-bound

Nếu compute chiếm phần lớn critical path, có thể tối ưu kernels, precision, model implementation hoặc tăng compute per worker.

### 25.2. Communication-bound

Nếu collective operations chiếm nhiều thời gian, xem gradient volume, topology, bucket size, overlap và số ranks. Có thể cần tăng local batch hoặc đổi parallelism.

### 25.3. Input-bound

Nếu GPU chờ batches, tăng DataLoader workers chưa chắc giải quyết nếu storage là bottleneck. Profile decode, augmentation, remote storage, caching và data sharding.

### 25.4. Synchronization-bound

Nếu ranks có thời gian step khác nhau, tìm straggler và load imbalance. Average step time có thể che giấu rank chậm.

## 26. So sánh DDP, FSDP và các chiến lược song song

| Chiến lược | Memory mỗi GPU | Communication | Phù hợp khi |
|---|---|---|---|
| DDP | Replicated model/optimizer | Gradient all-reduce | Model vừa memory một GPU |
| FSDP | Shard parameters/gradients/states theo cấu hình | All-gather/reduce-scatter | Model/optimizer state quá lớn |
| Tensor parallel | Chia tensor/model layers | Collectives trong forward/backward | Layer lớn cần chia compute |
| Pipeline parallel | Chia stages | Activation/gradient transfer giữa stages | Model sâu hoặc lớn |
| Hybrid | Phụ thuộc tổ hợp | Nhiều loại communication | Quy mô rất lớn |

Không có chiến lược tốt nhất cho mọi workload. DDP thường đơn giản và hiệu quả khi model replica vừa memory; FSDP giúp mở rộng model size nhưng có thể tăng communication. Cần đo peak memory, step time, throughput và time-to-target trên đúng cấu hình.

## 27. Tính hiệu quả tài nguyên và điểm hòa vốn

Giả sử GPU-hour cost là c mỗi GPU mỗi giờ, p GPUs chạy trong T giờ:

\[
Cost_{run}=pTc.
\]

Nếu dùng nhiều GPU làm giảm T nhưng tăng p, chi phí tổng có thể tăng hoặc giảm tùy speedup.

### 27.1. Ví dụ

Một run trên 4 GPU mất 10 giờ, dùng 40 GPU-hours. Trên 8 GPU mất 6 giờ, dùng 48 GPU-hours. Thời gian giảm 40%, nhưng GPU-hours tăng 20%. Nếu deadline quan trọng, lựa chọn 8 GPU có thể hợp lý; nếu tối ưu chi phí, cấu hình 4 GPU hiệu quả hơn.

### 27.2. Cost-to-target

So sánh chi phí để đạt cùng validation metric, không chỉ chi phí cho cùng số epochs. Một cấu hình có throughput cao nhưng convergence kém có thể tốn nhiều GPU-hours hơn.

### 27.3. Pareto frontier

Một cấu hình Pareto-efficient nếu không có cấu hình khác vừa nhanh hơn, rẻ hơn và đạt chất lượng ít nhất tương đương. Báo nhiều điểm để người vận hành chọn theo deadline và ngân sách.

## 28. Những yếu tố làm benchmark sai lệch

- So sánh batch sizes khác nhau mà không nói rõ.
- Không giữ precision và sequence length nhất quán.
- Đo CPU enqueue time thay vì GPU execution time.
- Chỉ lấy timing rank 0.
- Không warmup hoặc không synchronize.
- Đo quá ít steps.
- DataLoader cache warm ở một cấu hình nhưng cold ở cấu hình khác.
- Dataset shards bị lặp hoặc số samples khác nhau.
- Có logging/checkpoint ở một run nhưng không có ở run khác.
- GPU bị chia sẻ với jobs khác.
- So sánh các hardware generations mà không chuẩn hóa peak/precision.
- Bỏ qua validation quality và time-to-accuracy.
- Dùng mean che giấu stragglers hoặc outliers.

## 29. Thiết kế bảng báo cáo scaling

Một báo cáo strong scaling nên có:

| GPUs | Global batch | Local batch | Step time | Throughput | Speedup | Efficiency | Peak memory |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | cố định | B | đo | đo | 1.00x | 100% | đo |
| 2 | cố định | B/2 | đo | đo | tính | tính | đo |
| 4 | cố định | B/4 | đo | đo | tính | tính | đo |
| 8 | cố định | B/8 | đo | đo | tính | tính | đo |

Một báo cáo weak scaling nên có:

| GPUs | Local batch | Global batch | Step time | Global throughput | Per-GPU throughput | Weak efficiency |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | B | B | đo | đo | đo | 100% |
| 2 | B | 2B | đo | đo | đo | tính |
| 4 | B | 4B | đo | đo | đo | tính |
| 8 | B | 8B | đo | đo | đo | tính |

Bổ sung các cột/biểu đồ cho:
- Validation quality.
- Time-to-target.
- GPU-hours.
- Network/communication fraction.
- Input wait.
- MFU và peak memory.
- Energy/cost nếu đo được.

## 30. Phân tích kết quả và quyết định mở rộng

### 30.1. Strong efficiency giảm nhưng throughput vẫn tăng

Điều này thường xảy ra khi thêm GPU vẫn tăng global throughput nhưng communication/overhead tăng nhanh. Quyết định phụ thuộc deadline và chi phí.

### 30.2. Weak efficiency giảm mạnh

Kiểm tra network contention, storage throughput, per-node data loading, rank imbalance và checkpoint traffic. Workload mỗi worker có thể không còn cố định thực tế nếu sequence lengths hoặc augmentation thay đổi.

### 30.3. GPU utilization cao nhưng MFU thấp

Có thể kernel đang bận nhưng không tận dụng FLOPs peak, hoặc workload memory-bound. Xem profiler, tensor shapes, precision và memory bandwidth.

### 30.4. Throughput cao nhưng time-to-accuracy xấu

Global batch tăng có thể làm convergence thay đổi. Kiểm tra learning-rate schedule, number of samples/tokens seen, optimizer updates, generalization và validation metric.

### 30.5. Chọn cấu hình theo mục tiêu

- Deadline: ưu tiên time-to-target.
- Budget: ưu tiên cost-to-target/GPU-hours.
- Năng lực cluster: ưu tiên weak-scaling efficiency.
- Một dataset cố định: ưu tiên strong-scaling speedup.
- Model quá lớn: cân nhắc FSDP/tensor/pipeline parallelism và memory headroom.

## 31. Ví dụ thực tế: huấn luyện mô hình thị giác trên nhiều GPU

Giả sử một CNN/ViT được huấn luyện trên tập ảnh cố định với global batch 256. Benchmark strong scaling trên 1, 2, 4 và 8 GPU. Đo step time, throughput, peak memory và validation accuracy sau cùng số samples đã xử lý.

Sau đó chạy weak scaling với local batch 64 trên mỗi GPU. Khi tăng số GPU, global batch tăng 64, 128, 256, 512. Đo step time và throughput, nhưng cũng chạy các training experiments riêng để đánh giá ảnh hưởng global batch lên convergence.

### 31.1. Diễn giải

Nếu strong scaling giảm latency nhưng efficiency giảm ở 8 GPU, hệ thống có thể gần điểm mà communication overhead lớn. Nếu weak scaling giữ step time gần ổn định, cluster xử lý workload lớn hơn hiệu quả. Tuy nhiên, nếu global batch 512 làm validation accuracy giảm hoặc cần thêm epochs, time-to-target phải được so riêng.

### 31.2. Kết luận vận hành

Không chọn 8 GPU chỉ vì throughput cao nhất. Hãy chọn cấu hình đáp ứng deadline và quality với GPU-hours, energy và memory phù hợp. Benchmark nên được lặp lại khi model, data shape, network topology hoặc software stack thay đổi.

## 32. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Strong speedup

Một workload mất 300 giây trên 1 GPU và 90 giây trên 4 GPU. Tính speedup và efficiency.

<details>
<summary>Đáp án bài 1</summary>

S(4)=300/90≈3.33. Efficiency=3.33/4≈0.833, tức 83.3%.

</details>

### Bài 2 — Weak-scaling efficiency

Một worker xử lý workload W trong 50 giây. Tám workers xử lý workload 8W trong 62.5 giây. Tính weak-scaling efficiency.

<details>
<summary>Đáp án bài 2</summary>

E_weak=50/62.5=0.8, tức 80%. Thời gian tăng 25% khi workload và workers tăng tám lần.

</details>

### Bài 3 — Global batch

Có 8 GPUs, local batch 32 và gradient accumulation 2. Tính global batch effective.

<details>
<summary>Đáp án bài 3</summary>

B_global=8×32×2=512 samples mỗi optimizer update, giả định mọi micro-batches đủ kích thước.

</details>

### Bài 4 — Amdahl

Phần tuần tự của chương trình là 5%. Tính speedup tối đa theo Amdahl khi số processors tiến tới vô hạn.

<details>
<summary>Đáp án bài 4</summary>

S_max=1/0.05=20 lần. Phần tuần tự giới hạn speedup dù tăng tài nguyên.

</details>

### Bài 5 — Throughput

Global batch là 512 và step time là 0.08 giây. Tính throughput.

<details>
<summary>Đáp án bài 5</summary>

Throughput=512/0.08=6,400 samples/second.

</details>

### Bài 6 — GPU-hours

Một run dùng 4 GPUs trong 12 giờ. Một cấu hình khác dùng 8 GPUs trong 7 giờ. So sánh GPU-hours.

<details>
<summary>Đáp án bài 6</summary>

Cấu hình 4 GPU: 48 GPU-hours. Cấu hình 8 GPU: 56 GPU-hours. Cấu hình thứ hai nhanh hơn về wall-clock nhưng tốn nhiều GPU-hours hơn.

</details>

### Bài 7 — Bottleneck

Tăng từ 4 lên 8 GPU làm throughput chỉ tăng 10%, trong khi network utilization cao và GPU utilization giảm. Nên điều tra những yếu tố nào?

<details>
<summary>Đáp án bài 7</summary>

Kiểm tra gradient all-reduce, network bandwidth/latency, topology, bucket sizes, communication overlap, local batch size và rank stragglers. Đồng thời xem profiler để xác nhận communication nằm trên critical path.

</details>

### Bài 8 — Benchmark fairness

Một benchmark strong scaling giữ global batch cố định nhưng thay precision từ FP32 sang BF16 khi tăng GPU. Có thể kết luận speedup là do scaling không?

<details>
<summary>Đáp án bài 8</summary>

Không. Precision là biến gây nhiễu. Cần giữ precision cố định cho phép đo scaling hoặc tách thành thí nghiệm riêng, đồng thời kiểm tra numerical stability và model quality.

</details>

### Bài 9 — Time-to-accuracy

Cấu hình A có throughput 10,000 samples/s nhưng cần 20 tỷ samples để đạt target. Cấu hình B có 8,000 samples/s nhưng chỉ cần 15 tỷ samples. Tính thời gian lý tưởng để đạt target và so sánh.

<details>
<summary>Đáp án bài 9</summary>

A: 20,000,000,000 / 10,000 = 2,000,000 giây. B: 15,000,000,000 / 8,000 = 1,875,000 giây. B có throughput thấp hơn nhưng đạt target nhanh hơn do cần ít samples hơn. Bỏ qua evaluation/checkpoint overhead.

</details>

### Bài 10 — Thiết kế benchmark

Thiết kế strong- và weak-scaling benchmark cho một Transformer. Nêu workload cố định/tăng theo worker, metrics, cách đo và yếu tố cần kiểm soát.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Strong scaling: giữ model, sequence length, precision, global batch, optimizer, số samples/steps và evaluation protocol cố định; tăng số GPU, đo step/end-to-end time, speedup, efficiency, throughput, communication và memory. Weak scaling: giữ local batch/sequence length cố định, tăng global batch và tổng workload theo số GPU; đo step time, global/per-GPU tokens/s và weak efficiency. Cả hai cần warmup, CUDA synchronization, max-rank timing, repeated runs, cùng software/hardware configuration và validation quality. Báo thêm time-to-target, GPU-hours và cost.

</details>

## 33. Checklist trước khi công bố kết quả scaling

- [ ] Đã định nghĩa strong hay weak scaling.
- [ ] Đã ghi rõ tổng workload và workload mỗi worker.
- [ ] Đã ghi global batch, local batch và gradient accumulation.
- [ ] Đã giữ model, input shape và precision nhất quán.
- [ ] Đã xác định baseline worker count/reference configuration.
- [ ] Đã warmup và synchronize CUDA đúng cách.
- [ ] Đã đo thời gian đủ dài và lặp nhiều runs.
- [ ] Đã lấy critical-path/max rank time.
- [ ] Đã đo global và per-device throughput.
- [ ] Đã tính speedup và efficiency theo đúng protocol.
- [ ] Đã đo communication, input wait và synchronization.
- [ ] Đã ghi peak allocated/reserved memory.
- [ ] Đã ghi GPU utilization, bandwidth và MFU nếu có.
- [ ] Đã ghi energy/cost hoặc nói rõ chưa đo.
- [ ] Đã báo validation quality và time-to-target.
- [ ] Đã kiểm tra global batch effects lên convergence.
- [ ] Đã kiểm tra data sharding và sampler epoch behavior.
- [ ] Đã kiểm tra stragglers và resource contention.
- [ ] Đã lưu hardware/software versions và configs.
- [ ] Đã công bố giới hạn benchmark và raw measurements.

## 34. Ghi nhớ cốt lõi

Strong scaling giữ nguyên bài toán và đo thời gian giảm được bao nhiêu khi tăng tài nguyên. Weak scaling tăng workload cùng số worker và đo liệu runtime có giữ ổn định hay không. Strong speedup là \(T_1/T_p\), strong efficiency là \(S(p)/p\); weak efficiency có thể định nghĩa là \(T_1(W)/T_p(pW)\) khi workload mỗi worker được giữ cố định.

Trong distributed deep learning, global batch và local batch quyết định semantics của benchmark. Strong scaling thường giữ global batch cố định, còn weak scaling thường giữ local batch cố định và làm global batch tăng. Điều đó có thể thay đổi gradient noise, learning-rate schedule và convergence; vì vậy throughput cần được báo song song với time-to-accuracy.

Communication, input pipeline, synchronization, stragglers, memory và kernel efficiency quyết định khả năng mở rộng. Hãy đo bằng CUDA synchronization, warmup, repeated runs và critical-path timing trên tất cả ranks. Báo throughput, speedup, efficiency, memory, utilization/MFU, GPU-hours, energy/cost và validation quality. Với **AI_DEEP_LEARNING**, cấu hình tốt là cấu hình đạt chất lượng mục tiêu trong thời gian và ngân sách phù hợp, không nhất thiết là cấu hình có nhiều GPU hoặc throughput cực đại.
