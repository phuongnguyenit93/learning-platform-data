# Vẽ learning curve và đường đánh đổi chất lượng với chi phí

> **Chương:** So sánh thực nghiệm  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích learning curve và chọn trục x phù hợp với câu hỏi thực nghiệm.
2. Phân biệt đường cong theo epoch, số mẫu đã thấy, số bước tối ưu và compute budget.
3. Vẽ riêng train curve, validation curve và generalization gap.
4. Tổng hợp nhiều random seeds bằng mean, standard deviation hoặc confidence interval.
5. So sánh data efficiency và convergence speed mà không nhầm hai khái niệm.
6. Xây dựng scaling curve theo dữ liệu, compute hoặc kích thước mô hình.
7. Định nghĩa quality metrics và cost metrics phù hợp với deployment.
8. Hiểu Pareto dominance và xây dựng Pareto frontier giữa chất lượng với chi phí.
9. Chọn điểm vận hành bằng constraints, knee point hoặc hypervolume.
10. Tránh các sai lệch do test-set reuse, tuning budget không công bằng và khác biệt phần cứng.
11. Dùng Python/Matplotlib để vẽ learning curves, uncertainty bands và Pareto frontier.
12. Viết báo cáo thực nghiệm có thể tái lập, giải thích trade-off và giới hạn của kết luận.

## 1. Hai loại biểu đồ trả lời hai câu hỏi khác nhau

Trong deep learning, một mô hình có thể đạt chất lượng cao hơn khi được huấn luyện lâu hơn, dùng nhiều dữ liệu hơn hoặc dùng compute lớn hơn. Nhưng cải thiện đó có đáng với chi phí bổ sung hay không là một câu hỏi khác.

Hai dạng biểu đồ thường được dùng cùng nhau:

- **Learning curve:** mô tả chất lượng hoặc loss thay đổi khi lượng kinh nghiệm huấn luyện tăng, chẳng hạn epoch, số mẫu đã thấy, số bước tối ưu hoặc compute.
- **Quality-cost trade-off / Pareto curve:** mô tả chất lượng đạt được so với chi phí để đạt hoặc duy trì chất lượng đó, chẳng hạn GPU-hours, latency, memory, energy hoặc cost/request.

Learning curve giúp hiểu quá trình học. Pareto curve giúp lựa chọn phương án triển khai hoặc ngân sách thí nghiệm.

### 1.1. Ví dụ trực quan

Giả sử mô hình A đạt validation F1 0,88 sau 4 GPU-hours, còn mô hình B đạt 0,89 sau 20 GPU-hours. B có quality cao hơn, nhưng chênh lệch có thể không đáng nếu ứng dụng không cần mức tăng đó.

Ngược lại, nếu mô hình B giảm false negative ở nhóm quan trọng hoặc đáp ứng một quality threshold bắt buộc, chi phí cao hơn có thể hợp lý. Không thể quyết định chỉ từ một điểm accuracy.

### 1.2. Không gộp hai biểu đồ thành một

Một learning curve không tự cho biết cost/request trong production. Một Pareto curve cũng không giải thích mô hình học nhanh hay chậm, overfit ở thời điểm nào hoặc cần bao nhiêu dữ liệu.

Nên dùng:
- Learning curves để kiểm tra optimization, generalization và data efficiency.
- Pareto curves để kiểm tra hiệu quả sử dụng tài nguyên.
- Bảng metrics để lưu số liệu chính xác, điều kiện đo và uncertainty.

## 2. Learning curve là gì?

Learning curve là biểu diễn metric của mô hình theo một biến phản ánh lượng huấn luyện đã thực hiện hoặc lượng tài nguyên đã dùng.

Ví dụ:
- Training/validation loss theo epoch.
- Validation F1 theo số training examples đã thấy.
- Validation accuracy theo optimizer steps.
- Perplexity theo training FLOPs.
- Error theo GPU-hours.

Một learning curve cần ghi rõ:
- Metric và chiều tốt hơn (cao hơn hay thấp hơn).
- Trục x và đơn vị.
- Dataset/split.
- Model version.
- Training protocol.
- Evaluation cadence.
- Số random seeds.
- Cách tổng hợp và khoảng bất định.

Nếu không ghi rõ trục x, hai đường cong có thể trông tương tự nhưng trả lời hai câu hỏi khác nhau.

## 3. Chọn trục x theo câu hỏi thực nghiệm

### 3.1. Epoch

Epoch là một lượt mô hình đi qua toàn bộ training dataset theo cách định nghĩa của pipeline.

Vẽ metric theo epoch phù hợp khi:
- Dataset cố định.
- Batch size và sampling policy tương tự.
- Muốn quan sát tiến trình tối ưu qua các lượt dữ liệu.

Hạn chế:
- Một epoch của dataset nhỏ không tương đương một epoch của dataset lớn.
- Với distributed training, batch size và số bước/epoch có thể khác.
- Streaming hoặc sampling không lặp toàn bộ dataset có thể không có epoch rõ ràng.

### 3.2. Optimizer steps

Trục optimizer steps đếm số lần cập nhật tham số. Nó hữu ích khi:
- So sánh schedule learning rate.
- So sánh gradient accumulation.
- Dataset được sampling liên tục.
- Epoch không có ý nghĩa ổn định.

Cần phân biệt optimizer steps với micro-batches. Nếu accumulation steps khác nhau, số forward/backward micro-batches có thể khác dù optimizer steps bằng nhau.

### 3.3. Số mẫu đã thấy

Có thể dùng cumulative examples hoặc tokens processed. Trục này hữu ích để đo data efficiency: mô hình đạt chất lượng nào sau khi tiếp xúc với bao nhiêu dữ liệu?

Cần nêu:
- Số mẫu duy nhất hay số lần mẫu được lặp.
- Tokens có padding được tính hay không.
- Có dùng augmentation làm thay đổi số lượt quan sát không.
- Dữ liệu có được sampling theo lớp hoặc theo trọng số không.

Với language models, tokens processed thường có ý nghĩa hơn số sequence, vì sequence length có thể khác nhau.

### 3.4. Compute budget

Có thể dùng:
- Training FLOPs ước lượng.
- GPU/accelerator-hours.
- Joules hoặc kWh.
- Chi phí tiền tệ theo cấu hình cloud.
- Wall-clock time.

Compute budget giúp so sánh hiệu quả tài nguyên, nhưng mỗi đơn vị có giới hạn. GPU-hours trên hai GPU khác thế hệ không nhất thiết tương đương về compute hoặc energy.

### 3.5. Chọn trục x theo giả thuyết

| Câu hỏi | Trục x phù hợp |
|---|---|
| Optimizer hội tụ nhanh đến đâu? | Steps hoặc epochs |
| Mô hình cần bao nhiêu dữ liệu? | Unique examples/tokens |
| Mô hình dùng compute hiệu quả ra sao? | Training FLOPs hoặc accelerator-hours |
| Người dùng phải chờ bao lâu? | Wall-clock time hoặc latency |
| Serving scale thế nào? | Throughput/concurrency hoặc cost/request |
| Mô hình có mở rộng theo kích thước không? | Parameter count cùng compute/data budget |

Không chọn trục x chỉ vì log hiện có sẵn. Chọn theo câu hỏi, rồi thu thập dữ liệu phù hợp.

## 4. Training curve và validation curve

Hai đường cơ bản nên được theo dõi là training metric và validation metric.

### 4.1. Training curve

Training loss/metric phản ánh hiệu năng trên dữ liệu mà optimizer dùng để cập nhật model.

Nó giúp quan sát:
- Loss có giảm hay không.
- Optimization có ổn định không.
- Learning rate có quá lớn hoặc quá nhỏ không.
- Model có fit được training data không.

Training performance tốt không chứng minh model generalize tốt.

### 4.2. Validation curve

Validation metric được tính trên dữ liệu không dùng trực tiếp để cập nhật weights. Nó giúp:
- Chọn checkpoint.
- Early stopping.
- Chọn hyperparameters.
- Phát hiện overfitting.
- So sánh phương án trong quá trình phát triển.

Validation set vẫn tham gia model selection. Vì vậy không nên tiếp tục điều chỉnh dựa trên test set cuối cùng.

### 4.3. Generalization gap

Với metric dạng loss, có thể định nghĩa:

\[
\mathrm{Gap}_{\mathrm{loss}}=
L_{\mathrm{validation}}-L_{\mathrm{train}}.
\]

Gap tăng trong khi training loss tiếp tục giảm có thể là dấu hiệu overfitting. Với metric càng cao càng tốt, cần đổi dấu hoặc định nghĩa gap nhất quán:

\[
\mathrm{Gap}_{\mathrm{score}}=
S_{\mathrm{train}}-S_{\mathrm{validation}}.
\]

Không so trực tiếp gap giữa hai metric khác nhau hoặc hai split có phân phối khác nhau mà không giải thích.

### 4.4. Những pattern thường gặp

| Training curve | Validation curve | Diễn giải có thể có |
|---|---|---|
| Loss giảm | Loss giảm | Đang học và generalize tốt trong khoảng đo |
| Loss giảm | Loss đứng yên | Có thể đạt plateau hoặc bắt đầu overfit |
| Loss giảm | Loss tăng | Dấu hiệu overfitting hoặc split mismatch |
| Loss không giảm | Loss không giảm | Optimization/data/model issue |
| Dao động mạnh | Dao động mạnh | Learning rate, batch noise hoặc validation quá nhỏ |
| Train tốt ngay từ đầu | Validation thấp | Data leakage, split mismatch hoặc shortcut |

Đây là gợi ý chẩn đoán, không phải kết luận tự động. Cần kiểm tra data pipeline, metric và distribution.

## 5. Data-efficiency curve

Data-efficiency curve mô tả chất lượng khi tăng số lượng dữ liệu huấn luyện.

Ví dụ, train cùng một kiến trúc với:
- 5% training data.
- 10%.
- 25%.
- 50%.
- 100%.

Sau đó vẽ validation metric theo số mẫu hoặc tỷ lệ dữ liệu.

### 5.1. Cách thiết kế

1. Khóa validation/test split.
2. Tạo các training subsets lồng nhau hoặc có sampling protocol rõ ràng.
3. Giữ preprocessing và label policy nhất quán.
4. Train mỗi subset với cùng quy tắc tuning/budget.
5. Chạy nhiều seeds nếu có thể.
6. Đánh giá trên cùng validation set.
7. Vẽ metric theo số mẫu thực tế.

Nếu các subset không lồng nhau, khác biệt có thể đến từ độ khó của sample composition chứ không chỉ kích thước dataset.

### 5.2. Subset lồng nhau

Một cách kiểm soát là tạo một thứ tự mẫu cố định rồi lấy prefix:
- 10% đầu.
- 25% đầu.
- 50% đầu.
- 100%.

Cách này tạo nested subsets, nhưng thứ tự phải được randomize/stratify theo protocol để tránh prefix chứa riêng một nhóm dễ hoặc một lớp.

### 5.3. Data efficiency và quality ceiling

Một model có thể học nhanh hơn khi ít dữ liệu nhưng đạt ceiling thấp hơn khi có nhiều dữ liệu. Một model khác khởi đầu chậm nhưng tiếp tục cải thiện ở quy mô lớn.

Vì vậy, không kết luận mô hình A tốt hơn B chỉ từ điểm ở 10% data. Xem toàn bộ curve và vùng dữ liệu phù hợp deployment.

## 6. Compute-efficiency và scaling curves

Scaling curve mô tả quality/loss theo một nguồn lực được tăng dần, thường là:
- Dataset size.
- Parameter count.
- Training compute.
- Number of tokens.
- Model width/depth.

### 6.1. Compute scaling

Vẽ validation loss theo training compute có thể cho biết mỗi đơn vị compute đem lại cải thiện bao nhiêu.

Cần định nghĩa compute:
- FLOPs lý thuyết hay measured operations?
- Có tính forward, backward và optimizer không?
- Có tính preprocessing và evaluation không?
- Hardware nào được dùng?
- Có tính failed runs hoặc hyperparameter search không?

So sánh compute chỉ tính một training run với tổng compute gồm nhiều tuning trials là không công bằng nếu mục tiêu là tổng chi phí phát triển.

### 6.2. Parameter scaling

Vẽ quality theo parameter count giúp xem tăng model size có cải thiện task hay không. Nhưng cần nêu training tokens/data và compute, vì model lớn hơn thường cần ngân sách huấn luyện khác.

### 6.3. Log scale

Scaling relationships đôi khi được quan sát trên log-log axes. Một quan hệ power-law đơn giản có dạng:

\[
E(C)=aC^{-\alpha}+b,
\]

trong đó E là error/loss, C là compute, a và alpha là tham số fit, b là floor/asymptote giả định.

Đây là mô hình mô tả thực nghiệm trong một miền dữ liệu, không phải định luật áp dụng cho mọi kiến trúc hoặc vô hạn compute. Không ngoại suy xa khỏi vùng đã đo nếu không có bằng chứng.

### 6.4. Không nhầm wall-clock với compute

Hai thí nghiệm có thể dùng cùng FLOPs nhưng thời gian khác nhau vì hardware, utilization, communication và kernel efficiency. Nếu câu hỏi là thời gian dự án, wall-clock quan trọng. Nếu câu hỏi là algorithmic compute efficiency, cần báo FLOPs hoặc đơn vị compute đã chuẩn hóa.

## 7. Evaluation cadence và điểm lấy mẫu

Không nhất thiết phải đánh giá validation sau mọi optimizer step. Evaluation tốn thời gian và có thể làm training chậm.

Chọn cadence dựa trên:
- Thời lượng run.
- Tốc độ thay đổi metric.
- Chi phí validation.
- Khả năng phát hiện divergence sớm.
- Cần bao nhiêu điểm để vẽ curve.

Nếu cadence quá thưa, có thể bỏ lỡ điểm tốt nhất hoặc thời điểm overfit. Nếu quá dày, compute bị tiêu tốn cho evaluation và làm so sánh wall-clock thiếu công bằng.

### 7.1. So sánh theo cùng ngân sách

Khi so sánh hai model, có thể:
- Đánh giá cùng số optimizer steps.
- Đánh giá cùng số tokens/examples.
- Đánh giá tại cùng compute checkpoints.
- Đánh giá tại cùng wall-clock checkpoints.

Chọn một protocol chính theo câu hỏi và có thể báo thêm protocol bổ sung. Không chọn checkpoint khác nhau một cách tùy tiện chỉ để mỗi model có kết quả đẹp nhất.

### 7.2. Early stopping

Early stopping thường chọn checkpoint theo validation metric. Cần công bố:
- Metric monitor.
- Min delta.
- Patience.
- Evaluation cadence.
- Checkpoint selection rule.

Nếu so sánh training efficiency, tính cả thời gian và compute đã tiêu tốn cho evaluation và tuning nếu chúng nằm trong phạm vi chi phí đang báo cáo.

## 8. Nhiều random seeds và uncertainty bands

Training có randomness từ initialization, data order, dropout, augmentation và sampling. Một curve đơn lẻ không thể hiện mức biến thiên giữa các lần chạy.

### 8.1. Chạy nhiều seeds

Với mỗi cấu hình:
1. Chọn danh sách seeds trước.
2. Dùng cùng protocol cho từng model.
3. Lưu metric tại cùng checkpoints.
4. Tổng hợp mean/median và dispersion.
5. Vẽ uncertainty band.

### 8.2. Mean và standard deviation

Tại checkpoint t, với K runs:

\[
\bar y_t=\frac1K\sum_{k=1}^{K}y_{k,t}.
\]

Sample standard deviation:

\[
s_t=
\sqrt{\frac{1}{K-1}
\sum_{k=1}^{K}(y_{k,t}-\bar y_t)^2}.
\]

Có thể vẽ \(\bar y_t\pm s_t\) như mô tả độ phân tán giữa runs. Đây không phải confidence interval của mean.

### 8.3. Confidence interval

Nếu mục tiêu là uncertainty của mean, có thể dùng confidence interval dựa trên standard error hoặc bootstrap phù hợp. Với ít seeds, giả định phân phối và độ rộng interval cần được diễn giải thận trọng.

Không ghi nhãn “95% CI” nếu chỉ vẽ mean ± standard deviation.

### 8.4. Alignment giữa runs

Các runs phải được căn theo cùng trục x:
- Cùng optimizer step.
- Cùng cumulative tokens.
- Cùng compute checkpoints.

Nếu mỗi run có số step khác nhau do early stopping, cần quy định cách xử lý: chỉ vẽ vùng chung, giữ missing values hoặc dùng interpolation đã công bố. Không extrapolate kết quả run đã dừng.

### 8.5. Paired seeds

Khi so sánh model A/B, dùng cùng split và seed set nếu phù hợp. Phân tích chênh lệch theo cặp có thể giảm variance do data split hoặc initialization, nhưng không loại bỏ mọi khác biệt giữa kiến trúc.

## 9. Chọn metric để vẽ learning curve

Metric cần phù hợp mục tiêu.

| Task | Metric thường dùng | Lưu ý |
|---|---|---|
| Classification | Loss, accuracy, macro-F1, PR-AUC | Class imbalance và threshold |
| Detection | mAP, recall, precision | IoU thresholds và class slices |
| Segmentation | mIoU, Dice, boundary metrics | Class size và image resolution |
| Language modeling | Cross-entropy, perplexity | Tokenization và context length |
| Speech | WER, CER, latency | Normalization và language mix |
| Time series | MAE, RMSE, MAPE, pinball loss | Horizon và scale |
| Graph learning | Macro-F1, PR-AUC, MRR, Hits@K | Split, negatives và graph leakage |

### 9.1. Loss và task metric

Loss thường liên tục và thuận tiện để theo dõi optimization. Task metric phản ánh mục tiêu cuối nhưng có thể không trơn hoặc phụ thuộc threshold.

Có thể vẽ cả hai:
- Train/validation loss để chẩn đoán học.
- Validation task metric để chọn model theo mục tiêu.

### 9.2. Metric càng cao hay càng thấp càng tốt

Trên biểu đồ, phải ghi rõ:
- Higher is better hoặc lower is better.
- Có đảo dấu/đổi thành error không.
- Metric được macro hay micro average.
- Threshold được chọn trên validation hay cố định.
- Aggregation unit là sample, user, graph hay sequence.

### 9.3. Không trộn metrics không cùng scale

Không đặt accuracy, latency và GPU memory trên cùng một trục y rồi so trực tiếp. Dùng subplot hoặc Pareto plots với từng metric có đơn vị riêng.

## 10. Quality-cost trade-off là gì?

Một hệ thống có thể tăng quality bằng cách:
- Dùng model lớn hơn.
- Huấn luyện lâu hơn.
- Thu thập thêm dữ liệu.
- Dùng ensemble.
- Tăng test-time augmentation.
- Tăng context length hoặc số candidates.
- Dùng hardware mạnh hơn.

Mỗi lựa chọn làm tăng một hoặc nhiều loại chi phí. Quality-cost trade-off mô tả quan hệ giữa chất lượng và chi phí đó.

### 10.1. Chọn cost dimension

Có thể xét:

**Training cost**
- GPU/accelerator-hours.
- Training FLOPs.
- Energy.
- Chi phí tiền tệ.
- Wall-clock.
- Hyperparameter search budget.

**Inference cost**
- Latency p50/p95/p99.
- Throughput.
- Peak memory.
- Model storage.
- Energy/request.
- Cost per 1,000 requests hoặc per million tokens.

**Operational cost**
- Preprocessing.
- Graph retrieval.
- Data transfer.
- Storage.
- Replicas cần thiết.
- Monitoring và human review khi có.

Không có một cost duy nhất. Chọn chiều liên quan đến quyết định triển khai và báo các chiều khác có thể ảnh hưởng.

### 10.2. Cost phải gắn với workload

Latency batch 1 và throughput batch 64 là hai điều kiện khác nhau. Cost/request cũng phụ thuộc utilization, batching, concurrency và hardware pricing.

Mọi điểm trên trade-off plot cần kèm:
- Input shape/distribution.
- Batch size/concurrency.
- Hardware.
- Precision.
- Runtime/compiler.
- Warm-up và measurement protocol.

## 11. Pareto dominance và Pareto frontier

Giả sử mỗi mô hình có quality Q và cost C. Ta muốn quality cao hơn và cost thấp hơn.

Model A Pareto-dominates model B nếu:
- A có quality không thấp hơn B.
- A có cost không cao hơn B.
- Và A tốt hơn B ở ít nhất một chiều.

Các model không bị model nào khác dominate tạo thành Pareto frontier.

### 11.1. Ví dụ giả định

Bảng sau chỉ là dữ liệu minh họa:

| Model | Macro-F1 (cao hơn tốt) | Latency p95 (ms, thấp hơn tốt) | Peak memory (GiB, thấp hơn tốt) |
|---|---:|---:|---:|
| A | 0,85 | 18 | 3,2 |
| B | 0,87 | 25 | 4,0 |
| C | 0,86 | 17 | 3,0 |
| D | 0,82 | 30 | 4,5 |
| E | 0,88 | 40 | 6,0 |

D bị A dominate vì A có F1 cao hơn, latency thấp hơn và memory thấp hơn. A bị C dominate vì C có F1 cao hơn, latency thấp hơn và memory thấp hơn. B và C có trade-off; E có F1 cao nhất nhưng chi phí cao hơn. Trong ví dụ này, B, C và E nằm trên frontier đa mục tiêu.

### 11.2. Một cost dimension và nhiều cost dimensions

Có thể vẽ:
- Quality vs latency.
- Quality vs model size.
- Quality vs training compute.
- Quality vs energy.
- Quality vs cost/request.

Nếu có nhiều cost dimensions, cần định nghĩa dominance trên tất cả chiều. Một model tốt về latency nhưng xấu về memory có thể vẫn Pareto-optimal.

### 11.3. Frontier không chọn thay người ra quyết định

Pareto frontier loại bỏ phương án bị dominate, nhưng không nói phương án nào phù hợp nhất. Lựa chọn cuối phụ thuộc constraints và giá trị của từng metric.

## 12. Chọn operating point

Sau khi xác định frontier, cần chọn một cấu hình đáp ứng yêu cầu thực tế.

### 12.1. Constraint-based selection

Ví dụ:
- Macro-F1 phải ≥ 0,86.
- p95 latency phải ≤ 25 ms.
- Peak memory phải ≤ 4 GiB.
- Cost/request phải dưới ngân sách.

Loại các model không đáp ứng constraints rồi chọn phương án phù hợp trong phần còn lại.

### 12.2. Knee point

Knee point là vùng mà cải thiện thêm quality bắt đầu cần tăng cost tương đối lớn. Nó có thể hữu ích để tìm điểm cân bằng, nhưng phụ thuộc cách scale trục và metric.

Không tồn tại một thuật toán knee point duy nhất đúng cho mọi frontier. Nên báo phương pháp xác định và kiểm tra sensitivity.

### 12.3. Weighted objective

Có thể tạo scalar score:

\[
J=Q-\lambda C
\]

nếu Q được maximize và C minimize. Hoặc với error E:

\[
J=E+\lambda C.
\]

Lambda biểu diễn mức đánh đổi. Cần chuẩn hóa đơn vị hoặc giải thích ý nghĩa lambda; cộng F1 trực tiếp với milliseconds mà không scale là không có nghĩa rõ ràng.

Weighted objective có thể bỏ qua phương án Pareto tốt nếu lựa chọn lambda không phù hợp. Nên báo frontier trước khi đưa ra scalar ranking.

### 12.4. Hypervolume

Hypervolume đo thể tích vùng được các phương án Pareto bao phủ so với một reference point. Nó có thể dùng để so sánh các frontier khi tối ưu nhiều mục tiêu.

Cần:
- Chọn reference point rõ.
- Chuẩn hóa chiều.
- Dùng cùng reference point cho các phương án so sánh.
- Xác định maximize/minimize nhất quán.

Hypervolume không thay thế constraints của sản phẩm và có thể nhạy với reference point.

## 13. Chuẩn hóa cost để so sánh

### 13.1. Wall-clock time

Wall-clock là thời gian thực tế từ lúc bắt đầu đến lúc hoàn thành. Nó bao gồm hiệu quả phần cứng, utilization, data loading và scheduling nếu đo end-to-end.

Phù hợp khi deadline dự án hoặc time-to-result là mục tiêu.

### 13.2. Accelerator-hours

Có thể tính:

\[
\mathrm{AcceleratorHours}=
N_{\mathrm{devices}}\times T_{\mathrm{hours}}.
\]

Chỉ số này không chuẩn hóa thế hệ thiết bị. Nên ghi loại GPU/accelerator, memory và utilization.

### 13.3. Energy

Energy có thể tính bằng joules hoặc kWh:

\[
E_{\mathrm{kWh}}=
\frac{P_{\mathrm{avg}}(\mathrm{W})\times T(\mathrm{h})}{1000}.
\]

Cần nêu đo ở device hay toàn server, có tính CPU/host/network/cooling hay không, và cách lấy average power. Không so số energy có boundary khác nhau.

### 13.4. Monetary cost

Cost tiền tệ có thể lấy từ:
- Giá thuê accelerator.
- Số giờ sử dụng.
- Storage/network.
- Serving replicas.
- Request volume.

Nêu region, pricing date hoặc giả định giá nếu số liệu có thể thay đổi. Với so sánh thuật toán, accelerator-hours có thể ổn định hơn giá tiền; với deployment decision, monetary cost thường trực tiếp hơn.

### 13.5. Cost amortization

Training cost thường trả một lần hoặc theo chu kỳ, inference cost lặp lại theo traffic. Tổng lifecycle cost có thể mô hình hóa:

\[
C_{\mathrm{total}}=
C_{\mathrm{training}}+
N_{\mathrm{requests}}C_{\mathrm{inference/request}}+
C_{\mathrm{storage}}+
C_{\mathrm{operations}}.
\]

Nếu model được dùng rất nhiều, inference cost có thể vượt training cost. Nếu model chỉ chạy một lần, training cost có thể chi phối.

## 14. Đo latency, throughput và memory

### 14.1. Latency

Báo p50/p95/p99 thay vì chỉ mean. Tail latency có thể quan trọng với dịch vụ online.

Cần đo:
- Model-only latency.
- End-to-end latency.
- Queue delay.
- Preprocessing/postprocessing.
- Data transfer.
- Warm-up/cold-start nếu thuộc workload.

### 14.2. Throughput

Báo samples/s, tokens/s, graphs/s hoặc requests/s cùng batch/concurrency. Throughput cao không đảm bảo latency/request thấp.

### 14.3. Memory

Báo peak allocated/reserved hoặc memory theo framework, kèm device memory nếu cần. Nêu batch size, input shape và concurrency.

### 14.4. Energy và power

Nếu energy là mục tiêu, đo trên workload thực và ghi:
- Idle baseline.
- Average/peak power.
- Measurement interval.
- Device/server boundary.
- Number of samples/tokens processed.

Energy per sample có thể tính:

\[
E_{\mathrm{per\ sample}}=
\frac{E_{\mathrm{total}}}{N_{\mathrm{samples}}}.
\]

## 15. Thiết kế thí nghiệm công bằng

### 15.1. Giữ cố định những gì cần so sánh

Tùy câu hỏi, cần kiểm soát:
- Dataset và split.
- Preprocessing.
- Input shape.
- Training data budget.
- Compute budget.
- Evaluation cadence.
- Hyperparameter search budget.
- Hardware/software.
- Precision.
- Batch/concurrency.
- Model selection rule.

Không phải lúc nào mọi biến đều phải giống nhau. Ví dụ, khi so best deployment configuration, mỗi model có thể dùng batch size riêng; nhưng phải báo đây là so sánh theo cấu hình tốt nhất, không phải controlled comparison.

### 15.2. Hai protocol bổ sung

**Controlled comparison:** giữ điều kiện quan trọng giống nhau để cô lập tác động của một thay đổi.

**Best feasible deployment:** tune từng model theo phần cứng/constraint thực tế rồi so kết quả tốt nhất đạt được.

Hai protocol trả lời hai câu hỏi khác nhau. Có thể báo cả hai nếu nguồn lực cho phép.

### 15.3. Test set chỉ dùng cuối

Validation được dùng để:
- Chọn checkpoint.
- Chọn hyperparameters.
- Chọn operating point.
- Chọn rank hoặc threshold.

Test set chỉ nên dùng sau khi protocol đã khóa. Nếu nhiều lần xem test curve rồi điều chỉnh, test set đã trở thành validation.

### 15.4. Không giấu chi phí tuning

Nếu model A cần 5 trials còn model B cần 100 trials, báo training cost của best run riêng và tổng development/tuning cost riêng. Nếu mục tiêu là time-to-best-model, bỏ chi phí tuning sẽ làm so sánh sai.

## 16. Cách đọc các dạng learning curve

### 16.1. Curve hội tụ nhanh rồi plateau

Model đạt chất lượng tốt sớm nhưng cải thiện ít sau đó. Có thể dừng sớm hoặc phân bổ compute sang dữ liệu/kiến trúc khác.

### 16.2. Curve cải thiện chậm nhưng bền

Model có thể cần nhiều compute hơn nhưng tiếp tục cải thiện. Cần xem deployment có cần phần quality tăng thêm không.

### 16.3. Curve dao động

Có thể do:
- Learning rate cao.
- Batch nhỏ.
- Evaluation set nhỏ.
- Random sampling.
- Metric nhạy threshold.
- Data pipeline không ổn định.

Dùng nhiều seeds và smoothing chỉ để hiển thị xu hướng; giữ raw points để phân tích.

### 16.4. Curve train tốt, validation xấu đi

Có thể là overfitting. Cần kiểm tra regularization, data augmentation, early stopping, split mismatch và leakage.

### 16.5. Curve validation tăng rồi giảm

Chọn checkpoint dựa trên validation theo protocol đã khóa. Không chọn checkpoint bằng test set.

## 17. Smoothing và interpolation

Learning curves đôi khi nhiễu. Có thể dùng moving average hoặc exponential smoothing để làm rõ xu hướng.

Tuy nhiên:
- Smoothing làm thay đổi hình dạng.
- Có thể che divergence ngắn.
- Không dùng smoothed curve để thay số liệu gốc.
- Không so model bằng smoothing window khác nhau mà không nêu.

Interpolation có thể dùng để align runs tại các checkpoint chung, nhưng cần ghi phương pháp. Không extrapolate beyond observed range.

## 18. Python: vẽ learning curve với nhiều seeds

Ví dụ sau giả định values có shape (num_seeds, num_checkpoints) và các runs được đánh giá tại cùng x coordinates.

~~~python
import numpy as np
import matplotlib.pyplot as plt


def plot_learning_curve(
    x,
    values,
    xlabel,
    ylabel,
    title,
    band="std",
):
    x = np.asarray(x)
    values = np.asarray(values, dtype=float)

    if values.ndim != 2:
        raise ValueError("values must have shape (seeds, checkpoints)")
    if values.shape[1] != len(x):
        raise ValueError("x length must match number of checkpoints")

    mean = np.nanmean(values, axis=0)
    std = np.nanstd(values, axis=0, ddof=1)

    plt.figure()
    plt.plot(x, mean, label="Mean")

    if band == "std":
        lower, upper = mean - std, mean + std
        band_label = "Mean ± 1 SD"
    elif band == "sem":
        sem = std / np.sqrt(values.shape[0])
        lower, upper = mean - sem, mean + sem
        band_label = "Mean ± 1 SEM"
    else:
        raise ValueError("band must be 'std' or 'sem'")

    plt.fill_between(x, lower, upper, alpha=0.2, label=band_label)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.title(title)
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()
~~~

Mean ± 1 SD mô tả dispersion giữa seeds; Mean ± 1 SEM mô tả standard error của mean. SEM không phải 95% confidence interval. Nếu cần CI, hãy tính theo phương pháp thống kê được xác định trước.

### 18.1. Vẽ train và validation curves

~~~python
def plot_train_validation(x, train_loss, val_loss):
    plt.figure()
    plt.plot(x, train_loss, label="Train loss")
    plt.plot(x, val_loss, label="Validation loss")
    plt.xlabel("Optimizer steps")
    plt.ylabel("Cross-entropy loss")
    plt.title("Training and validation learning curves")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()
~~~

Đảm bảo hai arrays được tính theo cùng checkpoint schedule. Nếu validation được đánh giá ít thường xuyên hơn training, không giả vờ rằng hai đường có cùng độ phân giải thời gian.

## 19. Python: tính Pareto frontier

Ví dụ dưới đây giả định:
- Quality cần maximize.
- Cost cần minimize.
- Mỗi hàng là một cấu hình model.

~~~python
import numpy as np


def pareto_mask(quality, cost):
    quality = np.asarray(quality, dtype=float)
    cost = np.asarray(cost, dtype=float)

    if quality.shape != cost.shape:
        raise ValueError("quality and cost must have the same shape")

    keep = np.ones(len(quality), dtype=bool)

    for i in range(len(quality)):
        dominated = (
            (quality >= quality[i])
            & (cost <= cost[i])
            & ((quality > quality[i]) | (cost < cost[i]))
        )
        if np.any(dominated):
            keep[i] = False

    return keep


quality = np.array([0.84, 0.87, 0.86, 0.82, 0.88])
latency_ms = np.array([18, 25, 17, 30, 40])

frontier = pareto_mask(quality, latency_ms)
print("Pareto models:", np.where(frontier)[0])
~~~

Hàm này xử lý một quality objective và một cost objective. Với nhiều cost dimensions, cần mở rộng dominance rule và đảm bảo tất cả chiều được chuyển về cùng quy ước maximize/minimize.

### 19.1. Vẽ Pareto curve

~~~python
def plot_quality_cost(quality, cost, labels=None):
    quality = np.asarray(quality)
    cost = np.asarray(cost)
    frontier = pareto_mask(quality, cost)

    plt.figure()
    plt.scatter(cost, quality, label="All models")
    plt.scatter(
        cost[frontier],
        quality[frontier],
        marker="x",
        s=100,
        label="Pareto frontier",
    )

    if labels is not None:
        for x_value, y_value, label in zip(cost, quality, labels):
            plt.annotate(label, (x_value, y_value))

    plt.xlabel("Cost (lower is better)")
    plt.ylabel("Quality (higher is better)")
    plt.title("Quality-cost trade-off")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()
~~~

Nếu cost có dải nhiều bậc độ lớn, có thể dùng log scale và ghi rõ. Không dùng log scale cho giá trị bằng zero hoặc âm nếu chưa có biến đổi phù hợp.

## 20. Python: bảng tổng hợp cost và quality

~~~python
def summarize_operating_point(
    quality,
    latency_p95_ms,
    peak_memory_gib,
    accelerator_hours,
    cost_per_1000_requests=None,
):
    result = {
        "quality": float(quality),
        "latency_p95_ms": float(latency_p95_ms),
        "peak_memory_gib": float(peak_memory_gib),
        "accelerator_hours": float(accelerator_hours),
    }

    if cost_per_1000_requests is not None:
        result["cost_per_1000_requests"] = float(
            cost_per_1000_requests
        )

    return result


candidate = summarize_operating_point(
    quality=0.87,
    latency_p95_ms=25.0,
    peak_memory_gib=4.0,
    accelerator_hours=12.5,
    cost_per_1000_requests=0.08,
)
print(candidate)
~~~

Các con số trong ví dụ là giá trị minh họa, không phải benchmark của một model cụ thể. Trong báo cáo, cần lưu raw measurements và điều kiện đo cùng summary.

## 21. Ví dụ đọc Pareto frontier

Dùng bảng giả định ở mục 11:
- Model D bị A dominate và có thể loại khỏi shortlist.
- Model A bị C dominate.
- Model B và C có trade-off: B có F1 cao hơn, C có latency và memory thấp hơn.
- Model E có F1 cao nhất nhưng chi phí cao hơn.

Nếu yêu cầu là F1 ≥ 0,86, p95 ≤ 25 ms và memory ≤ 4 GiB, B và C thỏa các constraints trong ví dụ. Nếu latency ≤ 20 ms, C là candidate duy nhất trong hai model đó.

Đây là cách ra quyết định có điều kiện. Thay đổi constraints có thể làm lựa chọn thay đổi.

## 22. Báo cáo kết quả và tái lập

Một báo cáo nên có:

### 22.1. Experimental metadata

- Model architecture/version.
- Dataset version và split IDs.
- Preprocessing.
- Random seeds.
- Optimizer, scheduler và batch size.
- Training examples/tokens/steps.
- Hardware/software.
- Precision.
- Evaluation cadence.
- Checkpoint selection rule.

### 22.2. Learning curve data

Lưu raw data dạng bảng:
- run_id/seed.
- checkpoint step.
- epochs.
- examples/tokens seen.
- training compute.
- train loss.
- validation loss.
- validation task metrics.
- timestamp/wall-clock.

Không chỉ lưu ảnh PNG; raw data giúp vẽ lại và audit.

### 22.3. Cost data

Lưu:
- Training wall-clock.
- Accelerator count/type.
- GPU-hours.
- Energy nếu đo.
- Total tuning budget.
- Model size.
- Inference latency distribution.
- Throughput.
- Peak memory.
- Cost/request hoặc cost/sample.

### 22.4. Model selection

Ghi rõ:
- Validation metric chính.
- Constraints.
- Checkpoint/rank/threshold được chọn.
- Cách xử lý ties.
- Test evaluation sau khi khóa lựa chọn.

## 23. Những lỗi thường gặp khi vẽ và diễn giải

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Không ghi trục x | Không biết curve đo epoch, steps hay compute | Ghi tên và đơn vị |
| So sánh theo epoch khi dataset/batch khác | Công bằng giả | Dùng samples/tokens/compute phù hợp |
| Chỉ vẽ một seed | Che giấu variance | Nhiều seeds và uncertainty band |
| Gọi mean ± SD là 95% CI | Diễn giải sai uncertainty | Ghi đúng loại band |
| Smoothing quá mạnh | Che divergence/instability | Giữ raw points |
| Chọn checkpoint theo test | Test leakage | Chọn bằng validation |
| Bỏ chi phí tuning | Đánh giá thấp development cost | Báo best-run và total-search cost |
| So GPU-hours khác thế hệ mà không ghi GPU | Compute không tương đương | Ghi device và utilization |
| Chỉ dùng accuracy | Bỏ qua class imbalance | Thêm metric phù hợp task |
| Pareto chỉ vẽ một cost nhưng kết luận nhiều cost | Bỏ sót memory/energy | Dùng multi-objective dominance |
| Không chuẩn hóa đơn vị trong weighted score | Scalar objective vô nghĩa | Chuẩn hóa và giải thích weights |
| Chỉ báo mean latency | Che tail latency | Báo p50/p95/p99 |
| Không ghi workload | Cost không tái lập | Ghi shape, batch, concurrency |
| Ngoại suy scaling law quá xa | Dự báo thiếu cơ sở | Giới hạn miền áp dụng |

## 24. Áp dụng theo modality

### 24.1. Ảnh

Learning curves có thể vẽ:
- mAP/mIoU/accuracy theo epochs.
- Validation metric theo số ảnh đã thấy.
- Quality theo training compute.

Quality-cost plot có thể dùng:
- mAP vs latency.
- Accuracy vs model size.
- mIoU vs peak memory.
- Quality vs energy/image.

Ghi resolution, augmentation, batch size và preprocessing. Một model có thể có curve khác khi resolution thay đổi.

### 24.2. Âm thanh

Có thể vẽ WER/CER theo:
- Audio hours đã thấy.
- Training steps.
- Compute.

Cost dimensions:
- RTF.
- Latency mỗi chunk.
- Memory theo số stream.
- Energy/audio-hour.

Ghi sample rate, duration, language mix, normalization và chunk size. WER/CER thấp hơn là tốt hơn.

### 24.3. Văn bản và language models

Learning curves thường dùng validation cross-entropy hoặc perplexity theo tokens/compute. Cost plots có thể dùng:
- Perplexity vs training FLOPs.
- Quality vs parameter count.
- Quality vs prefill/decode latency.
- Tokens/s vs memory.
- Quality vs cost per million tokens.

Ghi tokenizer, context length, tokens processed, batch packing và evaluation protocol. Không so perplexity giữa tokenizer hoặc dataset normalization khác nhau mà không giải thích.

### 24.4. Chuỗi thời gian

Vẽ MAE/RMSE theo training windows, steps hoặc data coverage. Có thể tách theo forecast horizon và series group.

Cost plot:
- Forecast error vs latency.
- Error vs memory.
- Error vs energy per forecast.

Ghi sampling frequency, context length, horizon, missing-value policy và temporal split.

### 24.5. Đồ thị

Vẽ node/edge/graph metrics theo training steps hoặc graph coverage. Cost:
- PR-AUC vs neighbor retrieval latency.
- Quality vs sampled nodes/edges.
- Quality vs peak memory.
- Quality vs graph preprocessing time.

Ghi transductive/inductive split, graph snapshot, neighbor fanout, sampling policy và graph size. GNN có thể bị giới hạn bởi graph retrieval thay vì compute của neural layers.

## 25. Bài tập tự kiểm tra

### Bài 1 — Chọn trục x

Bạn so sánh hai model trên dataset khác kích thước và batch size.

1. Vì sao epoch có thể không phải trục công bằng?
2. Nêu hai trục thay thế.
3. Cần ghi thêm metadata nào?

### Bài 2 — Đọc train/validation curves

Training loss tiếp tục giảm, validation loss bắt đầu tăng sau epoch 12.

1. Hiện tượng có thể là gì?
2. Dùng dữ liệu nào để chọn checkpoint?
3. Vì sao không chọn bằng test loss?

### Bài 3 — Nhiều seeds

Tại một checkpoint, ba runs có F1 là 0,81; 0,84; 0,83.

1. Tính mean.
2. Tính sample standard deviation xấp xỉ.
3. Mean ± SD có phải 95% CI không?

### Bài 4 — Data efficiency

Model A đạt F1 0,80 với 20.000 samples; model B đạt 0,82 với 50.000 samples. Ở 100.000 samples, A đạt 0,84 và B đạt 0,85.

1. Model nào data-efficient hơn ở quy mô nhỏ theo các điểm đã cho?
2. Có thể kết luận A tốt hơn tổng thể không?
3. Cần thêm thí nghiệm gì?

### Bài 5 — Pareto dominance

Các model có (quality, latency):
- A: (0,86; 20 ms)
- B: (0,88; 30 ms)
- C: (0,84; 25 ms)
- D: (0,87; 18 ms)

1. Model nào bị dominate?
2. Model nào nằm trên Pareto frontier?
3. Nếu yêu cầu quality ≥ 0,86 và latency ≤ 22 ms, chọn model nào?

### Bài 6 — Nhiều cost dimensions

Model X có quality cao hơn nhưng latency và memory đều cao hơn model Y.

1. Có thể nói model X dominate Y không?
2. Vì sao frontier đa mục tiêu có thể giữ cả hai?
3. Cần đặt constraints nào để chọn operating point?

### Bài 7 — Compute và wall-clock

Hai runs có training FLOPs gần bằng nhau nhưng wall-clock khác nhau đáng kể.

1. Nêu ít nhất bốn nguyên nhân.
2. Nếu mục tiêu là algorithmic efficiency, báo metric nào?
3. Nếu mục tiêu là deadline dự án, báo metric nào?

### Bài 8 — Thiết kế báo cáo

Bạn cần so sánh ba mô hình ảnh theo learning curve và quality-cost frontier.

Hãy lập protocol gồm:
- Cùng train/validation/test splits.
- Learning curve theo examples hoặc compute.
- Nhiều seeds và uncertainty bands.
- Metric quality chính/phụ.
- Training/tuning cost.
- Latency p50/p95/p99.
- Peak memory và energy nếu đo.
- Input resolution/batch/hardware.
- Pareto dominance và constraints chọn model.
- Raw data và model selection rule.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Epoch có thể chứa số optimizer steps và số mẫu khác nhau khi dataset/batch size khác. Có thể dùng cumulative examples/tokens hoặc training compute. Ghi dataset size, batch size, accumulation, steps, sampling và hardware.

**Bài 2.** Có thể là overfitting. Chọn checkpoint theo validation metric đã định trước, chẳng hạn validation loss thấp nhất hoặc task score cao nhất. Test set chỉ dùng đánh giá cuối; chọn bằng test sẽ biến test thành validation và gây optimistic bias.

**Bài 3.** Mean \(=(0,81+0,84+0,83)/3\approx0,8267\). Sample SD xấp xỉ 0,0153. Mean ± SD mô tả dispersion giữa runs, không phải 95% CI.

**Bài 4.** A đạt F1 0,80 với ít samples hơn, nên data efficiency ở điểm 20.000 có vẻ tốt hơn. Không thể kết luận A tốt hơn tổng thể vì B có score cao hơn ở cả hai quy mô được nêu và curve có thể giao nhau ở vùng khác. Cần nhiều data fractions, nested subsets, seeds và compute-matched runs.

**Bài 5.** C bị A dominate vì A có quality cao hơn và latency thấp hơn. A bị D dominate vì D có quality cao hơn và latency thấp hơn. B và D nằm trên Pareto frontier. Với quality ≥ 0,86 và latency ≤ 22 ms, D là model thỏa điều kiện; A cũng thỏa hai ngưỡng nhưng bị D dominate.

**Bài 6.** X không dominate Y vì X có cost cao hơn; Y không dominate X vì quality thấp hơn. Cả hai có thể nằm trên frontier. Cần đặt quality minimum, latency maximum, memory limit, energy/cost budget và workload.

**Bài 7.** Khác biệt có thể do GPU generation, utilization, data loading, communication, kernel efficiency, precision, compile/autotuning hoặc contention. Algorithmic efficiency nên báo FLOPs/compute theo quy ước và quality per compute; deadline dự án cần wall-clock/time-to-result cùng hardware/configuration.

**Bài 8.** Khóa split và preprocessing. Train nhiều seeds, log validation metric theo cumulative examples hoặc compute checkpoints. Báo mean và SD/CI đúng định nghĩa. Ghi parameter count, training FLOPs/GPU-hours, tuning budget, latency distribution, throughput, peak memory và energy nếu đo. Cố định resolution, batch, precision, hardware và warm-up. Tạo frontier theo quality-cost dimensions, áp constraints để chọn. Lưu raw run logs và chỉ chọn trên validation trước test.

## 26. Checklist trước khi công bố learning curve và Pareto trade-off

- [ ] Câu hỏi thực nghiệm và giả thuyết được viết trước.
- [ ] Trục x phù hợp câu hỏi và có đơn vị.
- [ ] Metric y, chiều tốt hơn và aggregation được mô tả.
- [ ] Train và validation curves được phân biệt.
- [ ] Generalization gap được định nghĩa đúng theo metric.
- [ ] Evaluation cadence nhất quán và được ghi.
- [ ] Data subsets có protocol nested/stratified rõ ràng.
- [ ] Nhiều random seeds được chạy khi nguồn lực cho phép.
- [ ] Uncertainty band được ghi đúng là SD, SEM hay CI.
- [ ] Runs được align theo cùng steps/examples/compute.
- [ ] Raw points được giữ, smoothing chỉ phục vụ hiển thị.
- [ ] Validation được dùng cho model selection.
- [ ] Test set không bị dùng lặp để tune.
- [ ] Training cost và total tuning cost được phân biệt.
- [ ] Hardware/software/precision và workload được ghi.
- [ ] Cost dimensions có định nghĩa và boundary đo rõ.
- [ ] Latency p50/p95/p99, throughput và peak memory được báo khi phù hợp.
- [ ] Energy và monetary cost có đơn vị/giả định.
- [ ] Pareto dominance được tính với hướng maximize/minimize đúng.
- [ ] Nhiều cost dimensions được giữ hoặc chuyển thành constraints rõ ràng.
- [ ] Operating point được chọn theo constraints/knee/utility có giải thích.
- [ ] Scaling curve không bị ngoại suy quá miền dữ liệu.
- [ ] Raw metrics, run metadata và plotting code được lưu.
- [ ] Kết luận nêu rõ trade-off và giới hạn tổng quát hóa.

## Kết luận

Learning curve cho biết mô hình cải thiện ra sao khi tăng epoch, optimizer steps, dữ liệu hoặc compute. Việc chọn trục x quyết định câu hỏi mà biểu đồ trả lời; epoch, examples/tokens, steps, FLOPs và wall-clock không thể thay thế lẫn nhau trong mọi thí nghiệm. Cần vẽ train và validation riêng, theo dõi generalization gap, đánh giá theo cadence nhất quán và tổng hợp nhiều random seeds với uncertainty band được ghi đúng.

Quality-cost trade-off cho biết chất lượng đạt được phải trả bằng bao nhiêu tài nguyên. Pareto frontier loại bỏ những cấu hình bị dominate nhưng không tự chọn operating point. Quyết định cuối cần dựa trên constraints thực tế như quality minimum, latency SLO, memory, energy hoặc cost/request; knee point và hypervolume chỉ là công cụ hỗ trợ với giả định được công bố.

Một báo cáo đáng tin phải lưu raw curves, run metadata, data split, model selection rule và điều kiện đo. Cần tách training cost khỏi tuning cost, model-only latency khỏi end-to-end latency, và measured hardware time khỏi theoretical compute. Khi so sánh ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị, hãy ghi input shape và đặc thù workload. Mục tiêu không phải tìm một mô hình tốt nhất trên một trục đơn lẻ, mà là xác định mô hình đáp ứng chất lượng cần thiết với chi phí phù hợp trong điều kiện triển khai đã nêu.
