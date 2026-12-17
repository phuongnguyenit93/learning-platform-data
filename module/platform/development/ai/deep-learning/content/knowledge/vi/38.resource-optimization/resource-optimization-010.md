# Đánh giá hiệu quả theo chất lượng đạt được trên thời gian và chi phí

Một mô hình có accuracy cao nhất chưa chắc là lựa chọn tốt nhất để triển khai. Mô hình đó có thể cần nhiều ngày huấn luyện, chi phí GPU lớn, độ trễ inference vượt SLA hoặc tiêu thụ bộ nhớ quá cao. Ngược lại, mô hình nhỏ và rẻ hơn có thể đạt chất lượng đủ tốt, học nhanh hơn và phục vụ nhiều yêu cầu hơn trong cùng ngân sách.

Đánh giá hiệu quả vì vậy cần xem xét đồng thời ba trục: **chất lượng (quality), thời gian (time) và chi phí (cost)**. Chất lượng mô tả mức độ hoàn thành nhiệm vụ; thời gian phản ánh tốc độ đạt chất lượng và tốc độ phản hồi khi vận hành; chi phí bao gồm tài nguyên tính toán, lưu trữ, truyền dữ liệu và chi phí phục vụ trong vòng đời hệ thống.

Không nên gộp ba trục thành một con số duy nhất ngay từ đầu. Trước hết cần xác định ngưỡng chất lượng tối thiểu, giới hạn latency/memory, ngân sách và workload triển khai. Sau đó so sánh các mô hình trên cùng protocol, dựng đường cong chất lượng theo thời gian/chi phí, xác định Pareto frontier và chọn phương án đáp ứng mục tiêu vận hành.

Bài học này trình bày cách đo time-to-quality, training cost, inference cost, throughput, latency và memory; cách tính chi phí trên mỗi dự đoán; cách phân bổ ngân sách cho hyperparameter search; và cách xây benchmark PyTorch có thể tái lập. Các ví dụ áp dụng cho thiết kế, huấn luyện và đánh giá mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị trong module **AI_DEEP_LEARNING**.

> **Nguyên tắc:** So sánh mô hình bằng chất lượng đạt được trên cùng dữ liệu và điều kiện, đồng thời ghi rõ thời gian, chi phí và giới hạn triển khai. Chọn mô hình theo yêu cầu thực tế và Pareto trade-off, không chỉ theo điểm số cao nhất.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao quality, time và cost cần được đánh giá đồng thời.
2. Chọn task metrics và quality thresholds phù hợp với ứng dụng.
3. Phân biệt training time, time-to-quality, inference latency và throughput.
4. Đo samples/tokens/frames per second và p50/p95/p99 latency.
5. Ước lượng compute cost, training cost và inference cost.
6. Tính cost per prediction và total cost of ownership (TCO).
7. Phân biệt chi phí cố định, chi phí biến đổi và chi phí một lần.
8. So sánh mô hình bằng quality-time và quality-cost curves.
9. Xác định Pareto frontier trong bài toán nhiều mục tiêu.
10. Thiết kế benchmark công bằng giữa các kiến trúc và phần cứng.
11. Phân bổ ngân sách cho hyperparameter optimization và early stopping.
12. Đánh giá tác động của batch size, precision, model size và parallelism.
13. Tính năng lượng/CO₂e khi có dữ liệu đo phù hợp.
14. Viết PyTorch benchmark cho latency, throughput, memory và training cost.
15. Báo cáo hiệu quả kèm uncertainty, giả định và giới hạn vận hành.

## 2. Vì sao không chỉ tối đa hóa chất lượng?

Một hệ thống học sâu thường chịu nhiều ràng buộc cùng lúc:

- Chất lượng dự đoán phải đạt ngưỡng chuyên môn;
- Training phải hoàn thành trong thời gian dự án;
- Inference phải đáp ứng latency và throughput;
- Model phải vừa bộ nhớ GPU/CPU hoặc thiết bị biên;
- Chi phí cloud/hardware phải nằm trong ngân sách;
- Hệ thống phải duy trì được khi số request tăng;
- Kết quả phải ổn định qua nhiều seeds và dữ liệu triển khai.

Ví dụ, một model có macro-F1 cao hơn 0,5 điểm phần trăm nhưng cần GPU đắt gấp đôi có thể không đáng triển khai nếu lợi ích không bù được chi phí. Ngược lại, trong ứng dụng có hậu quả sai dự đoán nghiêm trọng, chất lượng tăng nhỏ vẫn có thể đáng giá.

Do đó, quyết định cần bắt đầu từ yêu cầu ứng dụng: lỗi nào quan trọng, latency tối đa bao nhiêu, workload bao nhiêu request, ngân sách và thời hạn là gì.

## 3. Ba trục đánh giá: quality, time và cost

### 3.1. Quality

Quality là mức độ mô hình hoàn thành task. Metric phải phù hợp với mục tiêu:

- Classification: accuracy, macro-F1, precision/recall, AUROC;
- Detection: mAP, AP50/AP75, recall theo object size;
- Segmentation: mIoU, Dice;
- Regression/forecasting: MAE, RMSE, MASE;
- Speech: WER, CER;
- Retrieval: Recall@k, MRR, nDCG;
- Graph tasks: node/edge/graph classification metrics phù hợp.

Không chọn metric chỉ vì dễ đo. Ví dụ, accuracy có thể che class hiếm; RMSE nhấn mạnh lỗi lớn; WER phản ánh số lỗi từ nhưng không đo đầy đủ mức độ quan trọng của nội dung.

### 3.2. Time

Time có nhiều ý nghĩa:

- **Time-to-quality:** thời gian để đạt ngưỡng validation quality;
- **Training wall-clock:** thời gian huấn luyện hoàn tất;
- **Step time:** thời gian mỗi optimizer step;
- **Inference latency:** thời gian xử lý một request;
- **Throughput:** số mẫu/tokens/requests xử lý mỗi giây;
- **Queueing delay:** thời gian request chờ được xử lý;
- **Cold-start time:** thời gian khởi động, load weights và compile.

Không dùng một loại time để thay thế các loại khác. Training nhanh không bảo đảm inference nhanh; throughput cao không bảo đảm latency thấp.

### 3.3. Cost

Cost có thể gồm:

- GPU/CPU accelerator hours;
- Cloud instance hoặc chi phí khấu hao phần cứng;
- Storage, checkpoint và dataset;
- Network/data transfer;
- Inference serving;
- Monitoring, logging và redundancy;
- Nhân lực vận hành, annotation và bảo trì.

Cần ghi rõ chi phí nào được tính và khoảng thời gian phân bổ. Chi phí cloud thay đổi theo region, instance, discount, commitment và utilization; không có một mức giá chung cho mọi môi trường.

## 4. Xác định ngưỡng chất lượng trước khi benchmark

### 4.1. Minimum acceptable quality

Đặt ngưỡng chất lượng Q_min dựa trên yêu cầu ứng dụng, ví dụ macro-F1 tối thiểu, recall tối thiểu cho class quan trọng hoặc MAE tối đa.

### 4.2. Quality constraints theo class/group

Một model đạt macro metric tốt vẫn có thể thất bại trên một class hoặc domain quan trọng. Đặt thêm constraints như:

\[
Recall_k\ge r_{\min},
\qquad
Error_g\le e_{\max}.
\]

Chỉ dùng constraints thực sự có ý nghĩa và đủ dữ liệu để đánh giá.

### 4.3. Statistical confidence

Không chọn model chỉ vì điểm validation cao hơn rất nhỏ. Báo mean và uncertainty qua training seeds, đồng thời dùng test set độc lập sau khi đã chốt lựa chọn.

### 4.4. Chất lượng và calibration

Nếu hệ thống dựa trên confidence, cần đo ECE, Brier score, NLL, risk-coverage hoặc selective accuracy. Hai model có cùng accuracy có thể có chất lượng xác suất và khả năng abstain rất khác.

## 5. Đo thời gian đạt chất lượng (time-to-quality)

### 5.1. Định nghĩa

Với quality metric Q(t) theo wall-clock time t và ngưỡng Q_min:

\[
T_Q=\inf\{t:Q_{\mathrm{val}}(t)\ge Q_{\min}\}.
\]

Nếu model không đạt ngưỡng trong budget, ghi nhận không đạt thay vì ngoại suy tùy tiện.

### 5.2. Validation cadence

Nếu validation chạy mỗi 30 phút, time-to-quality chỉ được quan sát trong khoảng giữa hai lần validation. Ghi rõ cadence và có thể báo interval [t_last_fail, t_first_pass].

### 5.3. Stable time-to-quality

Một checkpoint có thể vượt ngưỡng do dao động ngẫu nhiên. Có thể định nghĩa ngưỡng phải được duy trì trong K lần validation liên tiếp hoặc qua một validation window. Nêu rõ quy tắc trước khi chạy.

### 5.4. Quality-time curve

Vẽ validation quality theo elapsed wall-clock, không chỉ theo epoch. Nếu hai model có epoch time khác nhau, so sánh theo epoch sẽ gây hiểu lầm.

### 5.5. Quality-time area

Có thể tính area under quality-time curve trong một budget cố định để đánh giá chất lượng tích lũy theo thời gian. Chuẩn hóa trục và quy tắc xử lý model chưa đạt ngưỡng phải được công bố; metric này bổ sung chứ không thay thế final quality/time-to-quality.

## 6. Training time và compute budget

### 6.1. Wall-clock training time

Đo từ thời điểm bắt đầu training workload đến khi checkpoint cuối được lưu, nhưng ghi riêng thời gian chuẩn bị dữ liệu, compile, validation, checkpoint và hyperparameter search nếu cần.

### 6.2. Accelerator-hours

Nếu một job dùng G accelerator trong H giờ:

\[
GPUHours=G\times H.
\]

Đây là lượng tài nguyên đã sử dụng, không phải số FLOPs. Với heterogeneous accelerators, nên báo loại phần cứng và giờ theo từng loại.

### 6.3. Effective utilization

GPU-hours không cho biết GPU có bận hay không. Báo thêm utilization, input pipeline wait, memory use hoặc achieved throughput để hiểu chi phí có được dùng hiệu quả không.

### 6.4. FLOPs và theoretical compute

FLOPs estimate giúp so sánh độ phức tạp tính toán nhưng không thay thế wall-clock. Kernel efficiency, memory bandwidth, batch shape, compiler và phần cứng có thể khiến hai model có FLOPs tương tự chạy khác tốc độ.

### 6.5. Training budget công bằng

Khi so thuật toán, xác định budget theo một tiêu chí nhất quán: cùng accelerator-hours, cùng wall-clock, cùng số examples/tokens hoặc cùng số optimization steps. Không phải mọi tiêu chí đều công bằng cho mọi câu hỏi; phải nói rõ mục tiêu benchmark.

## 7. Inference latency và throughput

### 7.1. Latency

Latency là thời gian từ lúc request được nhận đến khi có kết quả theo ranh giới đo đã định nghĩa. Tách:

- Preprocessing;
- Queueing;
- Host-to-device transfer;
- Model forward;
- Postprocessing;
- Network/serialization nếu đo service end-to-end.

### 7.2. Percentile latency

Báo p50, p90, p95 và p99. p99 quan trọng với SLA; mean có thể che các request rất chậm.

### 7.3. Throughput

\[
Throughput=\frac{\text{number of processed samples}}{\text{elapsed seconds}}.
\]

Với NLP có sequence length khác nhau, báo tokens/second; với video/audio có thể báo frames/second hoặc audio seconds/second. Nêu batch size và concurrency.

### 7.4. Batch size trade-off

Batch lớn thường tăng throughput nhưng tăng latency chờ gom batch và memory. Batch nhỏ giảm queue delay nhưng có thể lãng phí accelerator. Đo theo request pattern thực tế.

### 7.5. Cold start và steady state

Tách thời gian load model, initialize runtime, compile và warm-up khỏi latency steady-state. Nếu ứng dụng scale-to-zero, cold-start có thể là metric quan trọng.

## 8. Cost model: từ tài nguyên đến tiền

Một cost model đơn giản:

\[
C_{\mathrm{total}}
=
C_{\mathrm{training}}
+C_{\mathrm{search}}
+C_{\mathrm{storage}}
+C_{\mathrm{serving}}
+C_{\mathrm{network}}
+C_{\mathrm{operations}}.
\]

### 8.1. Training cost

\[
C_{\mathrm{training}}
=
\sum_j h_j r_j,
\]

trong đó h_j là giờ sử dụng loại tài nguyên j và r_j là giá theo giờ tương ứng.

### 8.2. Search cost

Hyperparameter tuning có thể tốn nhiều compute hơn final training. Cần tính cả failed trials, repeated seeds, validation jobs và profiling experiments.

### 8.3. Storage và transfer

Tính dataset, checkpoints, logs, artifacts, backup, egress và cross-region transfer nếu có. Lưu checkpoint thường xuyên có thể tăng storage và I/O overhead.

### 8.4. Serving cost

Serving cost phụ thuộc instance size, replicas, uptime, utilization, autoscaling, batching và redundancy. Instance rẻ mỗi giờ có thể đắt trên mỗi request nếu utilization thấp.

### 8.5. Operations cost

Monitoring, logging, model refresh, deployment, incident response và human review có thể đáng kể. Nếu không có số liệu, nêu rõ chưa bao gồm thay vì ngầm xem là zero.

## 9. Cost per prediction và amortization

### 9.1. Cost per request

\[
Cost_{\mathrm{request}}
=
\frac{C_{\mathrm{total\ over\ period}}}
{N_{\mathrm{requests\ in\ period}}}.
\]

### 9.2. Amortize training cost

Training thường là chi phí một lần hoặc theo chu kỳ retraining. Nếu phân bổ training cost C_train cho N requests trong vòng đời:

\[
C_{\mathrm{train/request}}
=
\frac{C_{\mathrm{train}}}{N}.
\]

Phải nêu horizon, request volume và lịch retraining. Nếu model được thay mỗi tháng, không nên amortize training cost trong nhiều năm.

### 9.3. Cost per 1,000 predictions

\[
C_{1000}=1000\times
\frac{C_{\mathrm{serving}}+C_{\mathrm{amortized\ training}}}
{N_{\mathrm{predictions}}}.
\]

Đây là metric dễ so sánh khi workload và quality target giống nhau. Nếu requests có độ dài khác nhau, cost per 1,000 request có thể gây hiểu lầm; bổ sung cost per 1,000 tokens hoặc per unit of work.

### 9.4. Utilization ảnh hưởng cost

Một accelerator chạy 10% utilization nhưng phải giữ instance 24/7 vẫn có thể tạo cost lớn. Batching, autoscaling và request routing có thể cải thiện cost/request mà không thay đổi model.

## 10. Total Cost of Ownership (TCO)

TCO đánh giá tổng chi phí trong một khoảng thời gian vận hành:

\[
TCO(H)=C_{\mathrm{build}}+
C_{\mathrm{train}}+
C_{\mathrm{deploy}}(H)+
C_{\mathrm{operate}}(H),
\]

trong đó H là horizon phân tích.

### 10.1. Chi phí build

Bao gồm data preparation, annotation, engineering, integration và validation. Nếu chỉ so compute cost, ghi rõ phạm vi này chưa được tính.

### 10.2. Chi phí vận hành

Gồm serving, monitoring, storage, backup, networking, model updates và on-call.

### 10.3. Chi phí phần cứng sở hữu

Với hardware tự mua, phân bổ capital expenditure theo tuổi thọ/khấu hao và tính điện, cooling, maintenance, utilization. Không so trực tiếp giá mua GPU với cloud hourly price mà bỏ qua thời gian sử dụng và chi phí hạ tầng.

### 10.4. Chi phí cơ hội

Time-to-quality dài có thể trì hoãn launch hoặc giảm số thí nghiệm có thể thực hiện. Có thể báo riêng thời gian dự án/engineering thay vì quy đổi thành tiền nếu không có rate đáng tin.

## 11. Pareto frontier: chất lượng, thời gian và chi phí

### 11.1. Dominance

Giả sử muốn maximize quality Q và minimize time T, cost C. Model A dominates model B nếu:

\[
Q_A\ge Q_B,\quad T_A\le T_B,\quad C_A\le C_B
\]

và ít nhất một bất đẳng thức là nghiêm ngặt.

### 11.2. Pareto-optimal models

Một model Pareto-optimal nếu không có model khác cải thiện ít nhất một mục tiêu mà không làm xấu mục tiêu còn lại. Tập các model như vậy tạo Pareto frontier.

### 11.3. Không có một winner duy nhất

Model nằm trên frontier có thể phù hợp với các ứng dụng khác nhau. Model A chất lượng cao hơn nhưng đắt; model B nhanh hơn nhưng quality thấp hơn. Chọn theo constraints và utility của hệ thống.

### 11.4. Ràng buộc trước, ranking sau

Có thể loại model không đạt Q_min, không đáp ứng latency SLA hoặc vượt memory budget trước. Sau đó so các phương án còn lại theo cost/time.

### 11.5. Pareto với uncertainty

Nếu quality estimates có confidence intervals chồng lấn, dominance không chắc chắn. Có thể dùng conservative bounds hoặc báo frontier qua nhiều seeds; tránh coi khác biệt nhỏ là ưu thế chắc chắn.

## 12. Các tỷ lệ hiệu quả và giới hạn của chúng

### 12.1. Quality per dollar

\[
Efficiency_C=\frac{Q}{C}.
\]

Tỷ lệ này chỉ có ý nghĩa khi Q có thang đo ratio phù hợp và các model đáp ứng cùng task/constraints. F1 tăng từ 0,8 lên 0,9 không nhất thiết là “nhiều hơn 12,5% giá trị” theo nghĩa kinh doanh.

### 12.2. Quality per hour

\[
Efficiency_T=\frac{Q}{T}.
\]

Có thể gây hiểu lầm nếu Q có offset hoặc nếu model chưa đạt ngưỡng chất lượng tối thiểu. Nên báo time-to-quality và quality curve thay vì chỉ Q/T.

### 12.3. Marginal gain

\[
\frac{\Delta Q}{\Delta C}
\quad\text{hoặc}\quad
\frac{\Delta Q}{\Delta T}
\]

cho biết chất lượng tăng thêm trên chi phí/thời gian tăng thêm. Đây là cách so sánh hữu ích khi chọn giữa hai checkpoint hoặc cấu hình gần nhau.

### 12.4. Constraint-based selection

Nếu quality threshold là điều kiện bắt buộc, chọn phương án có cost/time thấp nhất trong các phương án đạt ngưỡng. Nếu chất lượng tăng thêm có giá trị cao, dùng utility function đã được stakeholder xác định trước.

## 13. So sánh training efficiency và inference efficiency

Một model có thể huấn luyện đắt nhưng inference rẻ, hoặc training nhanh nhưng inference đắt.

| Đặc điểm | Training efficiency | Inference efficiency |
|---|---|---|
| Time metric | Time-to-quality, total training time | Latency, throughput |
| Memory | Activations, gradients, optimizer states | Weights, activations, KV/cache |
| Compute | Forward + backward + optimizer | Chủ yếu forward |
| Cost driver | Tuning, training runs, hardware-hours | Requests, uptime, replicas |
| Tối ưu thường gặp | AMP, checkpointing, data pipeline | Quantization, batching, compilation |
| Quality risk | Convergence, generalization | Numerical drift, calibration, task quality |

Không dùng inference latency để suy ra training cost hoặc ngược lại.

## 14. Model size, memory và deployment constraints

### 14.1. Parameter count

Nếu model có P parameters và mỗi parameter dùng b bytes:

\[
M_{\mathrm{weights}}\approx P\times b.
\]

Đây chỉ là ước lượng weight storage; peak memory còn gồm activations, buffers, workspace và runtime overhead.

### 14.2. Peak memory

Model phải vừa device memory ở batch/concurrency mục tiêu. Báo peak allocated/reserved trong PyTorch và memory theo hệ thống khi triển khai.

### 14.3. Model size và transfer

Model lớn có thể tăng cold-start, download time, storage và replication cost. Với edge deployment, weight size và RAM thường là constraints cứng.

### 14.4. Batch/concurrency

Một model vừa memory ở batch 1 có thể OOM khi phục vụ nhiều requests đồng thời. Đo peak memory dưới concurrency thực tế.

### 14.5. Latency budget

Phân bổ end-to-end latency cho preprocessing, model, postprocessing và network. Nếu model chiếm chỉ 20% latency, tối ưu model 2 lần chỉ giảm end-to-end tối đa khoảng 10% trong trường hợp các phần nối tiếp.

## 15. Scaling và phần cứng

### 15.1. Batch scaling

Tăng batch có thể tăng throughput nhưng giảm hoặc tăng time-to-quality tùy optimization dynamics. Giữ learning-rate schedule phù hợp và so validation quality.

### 15.2. Multi-GPU scaling

\[
Speedup(N)=\frac{T_1}{T_N},
\qquad
Efficiency(N)=\frac{Speedup(N)}{N}.
\]

Scaling sublinear do communication, synchronization, load imbalance và input pipeline. Báo global batch/per-GPU batch.

### 15.3. Accelerator differences

GPU/accelerator khác nhau về memory capacity, bandwidth, compute, precision support và software stack. So sánh cost/quality trên phần cứng mục tiêu triển khai hoặc báo riêng các cấu hình.

### 15.4. CPU và edge inference

CPU/edge có thể rẻ hơn về serving infrastructure nhưng latency và throughput khác. Benchmark trên thiết bị đích; không ngoại suy từ GPU.

### 15.5. Utilization và scheduling

Chia sẻ accelerator, queueing và autoscaling có thể làm latency/cost biến động. Ghi concurrency, utilization và cách phân bổ tài nguyên trong benchmark.

## 16. Precision, quantization và compression trade-offs

### 16.1. Mixed precision

FP16/BF16 có thể tăng throughput và giảm memory trên phần cứng hỗ trợ. Đo quality, numerical stability, time-to-quality và memory.

### 16.2. Quantization

INT8/INT4 có thể giảm weight/activation footprint và tăng throughput trên runtime/hardware phù hợp. Chất lượng có thể giảm; cần calibration data và task-specific evaluation.

### 16.3. Pruning

Pruning giảm parameters hoặc operations theo cấu trúc. Unstructured sparsity không tự động tăng tốc nếu hardware/kernel không hỗ trợ sparse execution.

### 16.4. Knowledge distillation

Student nhỏ học từ teacher để giảm inference cost. Cần tính cả teacher training/inference trong quá trình tạo targets và đánh giá student quality.

### 16.5. Compression không miễn phí

Một model compressed có thể cần calibration, fine-tuning hoặc specialized runtime. Báo cả preprocessing/conversion cost, memory và latency thực tế.

## 17. Data pipeline và chi phí tạo dữ liệu

### 17.1. Data preparation

Decode, tokenization, feature extraction, resampling và graph construction có thể chiếm đáng kể thời gian. Tính chúng vào end-to-end pipeline nếu cần chạy lặp lại.

### 17.2. Caching

Cache embeddings/features có thể giảm compute lặp lại nhưng tăng storage và invalidation complexity. Khi model/preprocessing thay đổi, cache có thể phải tạo lại.

### 17.3. Annotation cost

Với bài toán ít dữ liệu, annotation có thể đắt hơn training. Báo số samples được gán nhãn, thời gian review và quality control.

### 17.4. Data reuse

Pretrained weights hoặc reusable representations giảm chi phí training nhưng có thể mang license, data governance hoặc domain mismatch constraints. Tính chi phí và giới hạn của nguồn pretrained.

## 18. Hyperparameter search và ngân sách thí nghiệm

### 18.1. Search cost

Tổng compute search:

\[
C_{\mathrm{search}}=\sum_{j=1}^{N_{\mathrm{trials}}}C_j.
\]

Không chỉ tính best trial; failed/early-stopped trials cũng tiêu thụ tài nguyên.

### 18.2. Random/grid/Bayesian search

Grid search có thể tốn kém theo số chiều; random search thường hiệu quả hơn khi chỉ một số hyperparameters quan trọng; Bayesian optimization có thể tiết kiệm trials nhưng overhead và assumptions cần xem xét.

### 18.3. Multi-fidelity optimization

Có thể chạy trials với epochs/data subset nhỏ trước rồi cấp thêm budget cho candidates tốt. Cần cẩn thận vì ranking ở budget nhỏ có thể khác ranking khi train lâu.

### 18.4. Successive halving/Hyperband

Phân bổ budget tăng dần cho trials còn tốt. Ghi resource axis (epochs, steps, tokens hoặc wall-clock) và rule promotion.

### 18.5. Search fairness

Dùng cùng search budget hoặc công bố budget khác nhau. Không so một model đã tune 100 trials với baseline chưa tune mà chỉ báo final score.

## 19. Early stopping và checkpoint selection

### 19.1. Early stopping

Dừng khi validation metric không cải thiện theo patience đã định. Điều này giảm compute nhưng có thể dừng sớm khi learning curve nhiễu hoặc task cần schedule dài.

### 19.2. Checkpoint selection

Chọn checkpoint theo validation metric/constraint, không chọn theo test. Nếu chọn quality threshold, ghi rõ validation cadence và tie-breaking rule.

### 19.3. Training instability

Nếu model đạt quality cao rồi suy giảm, lưu checkpoint tốt nhất theo validation. Ghi time/cost tới checkpoint tốt nhất, không chỉ thời gian đến cuối run.

### 19.4. Budget exhaustion

Nếu hết budget trước khi đạt threshold, ghi rõ censored/not reached. Không báo time-to-quality giả định dựa trên đường cong chưa quan sát.

## 20. Energy và carbon-aware efficiency

### 20.1. Energy

Nếu đo được công suất trung bình P watt trong H giờ:

\[
Energy_{\mathrm{kWh}}=\frac{P\times H}{1000}.
\]

Với nhiều thiết bị, cộng energy từng device và ghi cách lấy power (on-device telemetry, meter hay estimate).

### 20.2. Carbon estimate

\[
CO_2e=Energy_{\mathrm{kWh}}\times I_{\mathrm{grid}},
\]

trong đó I_grid là carbon intensity của điện năng theo khu vực/thời điểm. Nêu nguồn, thời gian và phạm vi intensity; đây là estimate, không phải phép đo phát thải đầy đủ.

### 20.3. PUE và datacenter overhead

Nếu cần ước lượng facility energy, có thể nhân IT energy với PUE của datacenter. PUE thay đổi theo cơ sở và thời gian; không dùng một giá trị chung nếu không có căn cứ.

### 20.4. Quality per kWh

Có thể báo quality đạt được trên kWh hoặc energy tới target quality. Đây là chỉ số bổ sung; không bỏ qua latency, reliability và quality constraints.

## 21. Benchmark công bằng và tái lập

### 21.1. Cùng data protocol

Giữ train/validation/test split, preprocessing, label mapping và evaluation metric nhất quán. Với temporal/graph tasks, split phải tuân thủ deployment assumptions.

### 21.2. Cùng ngân sách

Nêu rõ cùng GPU-hours, wall-clock, number of trials, tokens/frames hoặc training steps. Nếu khác, phải báo và giải thích.

### 21.3. Cùng điều kiện inference

So batch size, concurrency, precision, runtime, compilation, warm-up và preprocessing. Một model được benchmark bằng TensorRT còn model kia bằng eager PyTorch không phải so sánh kiến trúc thuần túy.

### 21.4. Nhiều seeds

Chạy nhiều training seeds khi ngân sách cho phép. Báo mean/std hoặc confidence intervals cho quality, time-to-quality và cost.

### 21.5. Paired measurement

Chạy xen kẽ các candidates trên cùng máy/workload nếu hardware load hoặc nhiệt độ có thể drift. Dùng cùng input requests khi so latency/quality.

### 21.6. Traceability

Lưu model config, code commit, checkpoint hash, hardware, driver, library versions, dataset version, seed và benchmark script.

## 22. Thống kê và uncertainty trong quality-time-cost

### 22.1. Quality uncertainty

Dùng bootstrap theo sample/group hoặc nhiều training seeds để ước lượng uncertainty. Chọn phương pháp phù hợp cấu trúc dữ liệu.

### 22.2. Time uncertainty

Latency phụ thuộc OS scheduling, accelerator sharing, warm-up và input shape. Báo median/percentiles và repeated runs.

### 22.3. Cost uncertainty

Giá tài nguyên, utilization, request volume và retraining frequency có thể thay đổi. Phân tích sensitivity với nhiều kịch bản thay vì đưa một con số giả chính xác.

### 22.4. Confidence-aware Pareto

Nếu quality intervals chồng lấn, có thể không có cơ sở kết luận model A chất lượng tốt hơn model B. So thêm latency/cost intervals và xem dominance có vững qua seeds không.


## 23. PyTorch — benchmark inference latency và throughput

Ví dụ sau đo latency tuần tự cho một batch cố định và throughput trên cùng batch. Latency có synchronize sau mỗi lần gọi nên phản ánh thời gian hoàn tất của từng lần chạy trong điều kiện tuần tự, đồng thời có overhead đồng bộ; throughput đo một đoạn dài để amortize overhead.

~~~python
import math
import time
import torch

def _sync_if_cuda(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)


@torch.inference_mode()
def benchmark_inference(
    model,
    inputs,
    device,
    warmup=20,
    iterations=100,
):
    if iterations <= 0:
        raise ValueError("iterations must be positive")

    device = torch.device(device)
    model = model.to(device).eval()
    inputs = inputs.to(device)

    for _ in range(warmup):
        model(inputs)
    _sync_if_cuda(device)

    # Serialized batch latency: synchronize each request/batch.
    latencies_ms = []
    for _ in range(iterations):
        _sync_if_cuda(device)
        start = time.perf_counter()
        model(inputs)
        _sync_if_cuda(device)
        latencies_ms.append((time.perf_counter() - start) * 1000.0)

    # Throughput: synchronize only at measurement boundaries.
    _sync_if_cuda(device)
    start = time.perf_counter()
    for _ in range(iterations):
        model(inputs)
    _sync_if_cuda(device)
    elapsed = time.perf_counter() - start

    ordered = sorted(latencies_ms)

    def percentile(values, q):
        index = min(
            len(values) - 1,
            max(0, math.ceil(q * len(values)) - 1),
        )
        return values[index]

    batch_size = inputs.shape[0]
    return {
        "latency_p50_ms": percentile(ordered, 0.50),
        "latency_p95_ms": percentile(ordered, 0.95),
        "latency_p99_ms": percentile(ordered, 0.99),
        "throughput_samples_per_sec": (
            iterations * batch_size / max(elapsed, 1e-12)
        ),
        "batch_size": batch_size,
        "warmup_iterations": warmup,
        "measured_iterations": iterations,
    }
~~~

Đây là microbenchmark model forward với inputs đã ở device; nó không bao gồm DataLoader, network, preprocessing hoặc queueing. Với production service, cần benchmark end-to-end ở concurrency và request distribution thực tế. Percentile trong ví dụ dùng nearest-rank; benchmark lớn có thể dùng thống kê percentile chuẩn hơn.

## 24. PyTorch — đo training time và peak memory

~~~python
def benchmark_training_steps(
    run_step,
    device,
    warmup=10,
    iterations=50,
):
    if iterations <= 0:
        raise ValueError("iterations must be positive")

    device = torch.device(device)

    for _ in range(warmup):
        run_step()
    _sync_if_cuda(device)

    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats(device)

    start = time.perf_counter()
    for _ in range(iterations):
        run_step()
    _sync_if_cuda(device)
    elapsed = time.perf_counter() - start

    result = {
        "elapsed_seconds": elapsed,
        "seconds_per_step": elapsed / iterations,
        "steps_per_second": iterations / max(elapsed, 1e-12),
    }

    if device.type == "cuda":
        result.update({
            "peak_allocated_mb": (
                torch.cuda.max_memory_allocated(device) / (1024 ** 2)
            ),
            "peak_reserved_mb": (
                torch.cuda.max_memory_reserved(device) / (1024 ** 2)
            ),
        })

    return result
~~~

run_step phải thực hiện cùng một workload và optimizer behavior ở mọi candidate. Nếu benchmark training quality, cần chạy training loop đầy đủ và validation theo cadence đã định; hàm trên chỉ đo tốc độ step và memory, không đo time-to-quality. Đảm bảo reset optimizer/model state phù hợp giữa các lần benchmark.

## 25. Python — ước lượng compute cost và cost per 1,000 predictions

Các đơn giá bên dưới là input do người dùng cung cấp từ billing hoặc kế toán nội bộ; không hard-code một giá cloud cố định.

~~~python
def estimate_resource_cost(resource_hours, hourly_rates):
    """
    resource_hours and hourly_rates use matching resource keys.
    Example keys: gpu_a, cpu_instance, accelerator_b.
    """
    missing = set(resource_hours) - set(hourly_rates)
    if missing:
        raise ValueError(f"Missing hourly rates for: {sorted(missing)}")

    breakdown = {
        name: hours * hourly_rates[name]
        for name, hours in resource_hours.items()
    }
    return {
        "breakdown": breakdown,
        "total_cost": sum(breakdown.values()),
    }


def estimate_cost_per_1000_predictions(
    serving_cost,
    training_cost,
    predictions_in_period,
    amortization_horizon_predictions=None,
):
    if predictions_in_period <= 0:
        raise ValueError("predictions_in_period must be positive")

    if amortization_horizon_predictions is None:
        amortized_training = training_cost
    else:
        if amortization_horizon_predictions <= 0:
            raise ValueError("amortization horizon must be positive")
        amortized_training = (
            training_cost
            * predictions_in_period
            / amortization_horizon_predictions
        )

    total = serving_cost + amortized_training
    return {
        "serving_cost": serving_cost,
        "amortized_training_cost": amortized_training,
        "total_cost": total,
        "cost_per_1000_predictions": (
            total / predictions_in_period * 1000.0
        ),
    }
~~~

Trong hàm thứ hai, amortization_horizon_predictions là tổng số predictions mà training cost được phân bổ. Nếu bằng số predictions trong kỳ, toàn bộ training cost được tính vào kỳ đó; nếu horizon lớn hơn, chỉ phân bổ tỷ lệ tương ứng. Nêu rõ retraining cadence và không tính trùng training/search costs.

## 26. Python — ước lượng energy và carbon

~~~python
def estimate_energy_and_carbon(
    average_power_watts,
    runtime_hours,
    carbon_intensity_kg_per_kwh,
    pue=1.0,
):
    if average_power_watts < 0 or runtime_hours < 0:
        raise ValueError("Power and runtime must be non-negative")
    if carbon_intensity_kg_per_kwh < 0:
        raise ValueError("Carbon intensity must be non-negative")
    if pue < 1.0:
        raise ValueError("PUE must be at least 1.0")

    device_energy_kwh = (
        average_power_watts * runtime_hours / 1000.0
    )
    facility_energy_kwh = device_energy_kwh * pue

    return {
        "device_energy_kwh": device_energy_kwh,
        "estimated_facility_energy_kwh": facility_energy_kwh,
        "estimated_co2e_kg": (
            facility_energy_kwh * carbon_intensity_kg_per_kwh
        ),
    }
~~~

Đây là ước lượng từ công suất trung bình và runtime. PUE chỉ áp dụng khi muốn ước lượng facility energy; carbon intensity cần đúng khu vực và thời điểm. Nếu công suất chỉ là TDP/nameplate thay vì đo telemetry, ghi rõ đây là estimate.

## 27. Ví dụ so sánh hai phương án

Giả sử hai classifier được đánh giá trên cùng test split và cùng validation protocol. Các số dưới đây chỉ minh họa cách tính, không phải kết quả benchmark thực tế.

| Chỉ số | Model A | Model B |
|---|---:|---:|
| Validation macro-F1 | 0,91 | 0,90 |
| Time-to-quality | 12 giờ | 6 giờ |
| Training cost | $24 | $8 |
| Serving cost/tháng | $400 | $250 |
| Predictions/tháng | 1.000.000 | 1.000.000 |
| Latency p95 | 18 ms | 11 ms |

Giả sử training cost được phân bổ trong 6 tháng và request volume giữ ổn định:

- Model A: training allocation mỗi tháng \(24/6=\$4\). Tổng tháng \(400+4=\$404\). Cost/1.000 predictions \(404/1.000.000\times1000=\$0,404\).
- Model B: training allocation mỗi tháng \(8/6\approx\$1,333\). Tổng tháng khoảng \(\$251,333\). Cost/1.000 predictions khoảng \(\$0,251\).

Model A đạt macro-F1 cao hơn 0,01 nhưng time-to-quality gấp đôi, serving cost cao hơn và p95 latency chậm hơn. Nếu yêu cầu ứng dụng chỉ cần macro-F1 tối thiểu 0,89 và latency p95 dưới 15 ms, Model B đáp ứng các ngưỡng với cost thấp hơn. Nếu 0,01 macro-F1 bổ sung của A làm giảm đáng kể lỗi có chi phí cao, A vẫn có thể đáng chọn; cần lượng hóa lợi ích đó.

## 28. Các lỗi thường gặp

1. **Chỉ chọn model có quality cao nhất:** bỏ qua time, cost và deployment constraints.
2. **Chỉ báo epoch count:** epoch time khác nhau nên không phản ánh time-to-quality.
3. **Bỏ qua hyperparameter search cost:** final run không phải toàn bộ compute.
4. **Dùng throughput thay latency:** batch throughput cao không bảo đảm p95 thấp.
5. **Dùng latency model-only cho production:** bỏ qua queueing, preprocessing và network.
6. **Không tách cold-start và steady-state:** benchmark không phản ánh deployment mode.
7. **So model trên hardware/runtime khác nhau mà không ghi:** không biết lợi ích đến từ kiến trúc hay hệ thống.
8. **Không cố định quality metric:** chọn metric có lợi cho một candidate.
9. **Không báo per-class/group constraints:** aggregate score che failure.
10. **Dùng quality/cost ratio như kết luận duy nhất:** tỷ lệ có thể không có ý nghĩa utility.
11. **Bỏ qua retraining cadence khi amortize:** cost per prediction sai.
12. **Không tính utilization:** instance rẻ nhưng idle lâu vẫn tốn tiền.
13. **Quên storage, transfer và operations:** TCO bị đánh giá thấp.
14. **Bỏ qua memory và concurrency:** model vừa batch 1 nhưng OOM ở production load.
15. **So FLOPs thay cho wall-clock:** theoretical compute không phản ánh kernel efficiency.
16. **Tính cost bằng giá không đúng region/discount:** kết quả không tái lập.
17. **Không chạy nhiều seeds:** quality/time estimates thiếu uncertainty.
18. **Chọn threshold/checkpoint trên test:** data leakage.
19. **Tính energy từ TDP như số đo:** estimate bị trình bày thành measurement.
20. **Không tính adaptation/quantization overhead:** bỏ sót chi phí chuyển đổi.

## 29. Bài tập thực hành

### Bài 1 — Time-to-quality

Model A đạt validation macro-F1 0,88 sau 4 giờ và 0,90 sau 10 giờ. Model B đạt 0,89 sau 3 giờ và 0,90 sau 6 giờ. Ngưỡng yêu cầu là 0,89.

1. Tính time-to-quality cho mỗi model theo các lần validation đã cho.
2. Model nào đạt ngưỡng nhanh hơn?
3. Nếu cần macro-F1 0,90, cần báo thêm điều gì về validation cadence và stability?

### Bài 2 — Cost per prediction

Một model có training cost $120, serving cost $300/tháng và phục vụ 2 triệu predictions/tháng. Training cost được amortize trong 12 triệu predictions.

1. Tính training cost phân bổ trong tháng.
2. Tính tổng cost tháng.
3. Tính cost trên 1.000 predictions.

### Bài 3 — Pareto dominance

Ba model có các chỉ số:

| Model | Quality | Time (giờ) | Cost ($) |
|---|---:|---:|---:|
| A | 0,92 | 10 | 120 |
| B | 0,90 | 7 | 80 |
| C | 0,91 | 12 | 150 |

1. Model nào bị dominate?
2. Model nào nằm trên Pareto frontier?
3. Vì sao frontier không tự chọn được một winner duy nhất?

### Bài 4 — Latency và throughput

Model A đạt 1.000 samples/s ở batch 128 nhưng p95 latency 180 ms. Model B đạt 650 samples/s ở batch 32 nhưng p95 latency 45 ms.

1. Model nào có throughput cao hơn?
2. Model nào có p95 thấp hơn?
3. Với interactive API có SLA p95 60 ms, lựa chọn nào phù hợp hơn nếu quality đạt ngưỡng?

### Bài 5 — Training budget

Một nhóm chạy 30 hyperparameter trials, mỗi trial dùng 2 GPU trong 3 giờ; final training dùng 4 GPU trong 5 giờ.

1. Tính GPU-hours cho search.
2. Tính GPU-hours cho final training.
3. Tính tổng GPU-hours và giải thích vì sao chỉ báo final training cost là thiếu.

### Bài 6 — Energy estimate

Một accelerator tiêu thụ trung bình 280 W trong 10 giờ. Giả sử PUE = 1,2 và carbon intensity = 0,45 kg CO₂e/kWh.

1. Tính device energy.
2. Tính estimated facility energy.
3. Tính estimated CO₂e.
4. Nêu hai giả định/giới hạn của phép tính.

### Bài 7 — TCO và amortization

Một model cần retrain mỗi quý với cost $500/lần. Serving cost là $900/tháng; storage/monitoring là $100/tháng; volume là 5 triệu predictions/tháng.

1. Phân bổ training cost theo tháng.
2. Tính monthly TCO trong giả định ổn định.
3. Tính cost/1.000 predictions.
4. Nếu volume tăng gấp đôi mà serving cost tăng 30%, cost/1.000 thay đổi ra sao?

### Bài 8 — Thiết kế benchmark

Thiết kế benchmark so sánh ba kiến trúc cho bài toán phân loại ảnh. Nêu quality constraints, time-to-quality, training/search GPU-hours, inference p50/p95/p99, throughput, memory, cost per 1.000 predictions, seeds, confidence intervals, hardware/runtime và cách chọn Pareto-optimal candidate.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Theo các mốc đã cho, A đạt 0,89 sau 10 giờ; B đạt 0,89 sau 3 giờ. B đạt ngưỡng nhanh hơn. Nếu yêu cầu 0,90, A đạt ở 10 giờ và B ở 6 giờ theo quan sát; cần thêm validation cadence, số seeds và quy tắc stable threshold để biết thời điểm thực nằm trong khoảng nào.

**Bài 2.** Training allocation tháng \(120\times2/12=20\) USD vì tháng chiếm 2 triệu trên horizon 12 triệu predictions. Tổng cost tháng \(300+20=320\) USD. Cost/1.000 \(=320/2.000.000\times1000=\$0,16\).

**Bài 3.** C bị dominate bởi A: A quality 0,92 cao hơn C 0,91, time 10 thấp hơn C 12 và cost 120 thấp hơn C 150. A và B không dominate nhau: A quality cao hơn, B nhanh/rẻ hơn. Frontier gồm A và B.

**Bài 4.** A throughput cao hơn; B p95 thấp hơn. Với SLA p95 60 ms, B phù hợp hơn nếu đạt quality constraints và throughput đủ phục vụ demand. Cần benchmark concurrency/request mix thực tế.

**Bài 5.** Search: \(30\times2\times3=180\) GPU-hours. Final: \(4\times5=20\) GPU-hours. Tổng 200 GPU-hours. Chỉ báo final training bỏ qua 90% compute trong ví dụ dành cho search.

**Bài 6.** Device energy \(280\times10/1000=2,8\) kWh. Facility estimate \(2,8\times1,2=3,36\) kWh. CO₂e \(3,36\times0,45=1,512\) kg. Giới hạn: power average có thể không phản ánh telemetry theo thời gian; PUE và carbon intensity phụ thuộc facility, location và thời điểm.

**Bài 7.** Training allocation mỗi tháng \(500/3\approx166,67\) USD. Monthly TCO \(166,67+900+100=\$1.166,67\). Cost/1.000 \(=1166,67/5.000.000\times1000\approx\$0,2333\). Nếu volume tăng gấp đôi và serving cost tăng 30% thành $1.170, TCO mới khoảng \(166,67+1170+100=1436,67\); cost/1.000 \(\approx\$0,1437\). Giả định storage/monitoring và training allocation giữ nguyên.

**Bài 8.** Dùng cùng split, preprocessing, metric và quality thresholds; chạy nhiều training seeds. Ghi time-to-quality theo wall-clock và validation cadence; tính search + final GPU-hours. Benchmark inference trên cùng hardware/runtime, batch/concurrency, warm-up và input distribution; báo p50/p95/p99, throughput và peak memory. Tính serving/training amortization theo request horizon. Báo mean/CI và Pareto frontier; loại candidates không đạt quality/SLA/memory constraints trước khi chọn theo cost/time. Giữ test set độc lập đến khi chốt candidate.

</details>

## 30. Checklist đánh giá hiệu quả theo chất lượng, thời gian và chi phí

**Yêu cầu ứng dụng**

- [ ] Xác định task quality metric và minimum acceptable quality.
- [ ] Ghi constraints theo class/group nếu có.
- [ ] Xác định latency SLA, throughput demand và memory budget.
- [ ] Xác định ngân sách, retraining cadence và deployment horizon.

**Time và compute**

- [ ] Đo time-to-quality theo wall-clock.
- [ ] Tách warm-up, compile, validation, search và final training.
- [ ] Báo accelerator-hours theo loại phần cứng.
- [ ] Đo p50/p95/p99 latency và throughput.
- [ ] Benchmark cold-start riêng nếu liên quan.

**Cost và TCO**

- [ ] Tính training, search, storage, transfer và serving costs.
- [ ] Ghi giá tài nguyên, region, discount và billing assumptions.
- [ ] Amortize training cost theo request volume/horizon rõ ràng.
- [ ] Tính cost per 1.000 predictions hoặc unit phù hợp.
- [ ] Tính energy/CO₂e khi có dữ liệu và giả định đáng tin.
- [ ] Ghi rõ thành phần TCO chưa được tính.

**Benchmark và quyết định**

- [ ] So sánh cùng data split, preprocessing và quality metric.
- [ ] Dùng cùng hardware/runtime hoặc báo khác biệt.
- [ ] Chạy nhiều seeds và báo confidence intervals.
- [ ] Đánh giá quality-time và quality-cost curves.
- [ ] Xác định Pareto frontier và dominance.
- [ ] Loại candidates không đạt constraints.
- [ ] Chọn theo lợi ích vận hành, không theo một tỷ lệ duy nhất.
- [ ] Giữ test độc lập đến khi chốt phương án.

**Tái lập**

- [ ] Lưu code/config, checkpoint hash, hardware và software versions.
- [ ] Lưu benchmark scripts, warm-up và repetitions.
- [ ] Ghi request volume, concurrency và input distribution.
- [ ] Ghi cost rates, amortization horizon và retraining schedule.
- [ ] Báo uncertainty, giả định và giới hạn.

Đánh giá hiệu quả mô hình cần cho biết mô hình đạt chất lượng nào, mất bao lâu để đạt chất lượng đó và tiêu tốn bao nhiêu tài nguyên trong cả training lẫn deployment. Quality-time curves cho thấy tốc độ học; latency/throughput phản ánh trải nghiệm phục vụ; cost per prediction và TCO phản ánh khả năng vận hành lâu dài. Pareto frontier giúp loại các phương án bị một lựa chọn khác vượt trội, còn quality constraints và uncertainty giúp tránh chọn model rẻ nhưng không đạt yêu cầu. Khi áp dụng cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị trong **AI_DEEP_LEARNING**, mọi kết luận phải gắn với workload, hardware, protocol và giả định chi phí đã được công bố.

