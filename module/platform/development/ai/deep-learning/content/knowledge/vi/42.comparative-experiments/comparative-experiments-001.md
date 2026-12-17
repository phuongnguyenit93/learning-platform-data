# Xây dựng bảng so sánh kiến trúc với dữ liệu và ngân sách được kiểm soát

> **Chương:** So sánh thực nghiệm  
> **Mô-đun:** AI_DEEP_LEARNING

So sánh kiến trúc mạng nơ-ron chỉ có ý nghĩa khi các mô hình được đánh giá trong một protocol có thể đối chiếu. Nếu một mô hình dùng nhiều dữ liệu hơn, được tuning lâu hơn, dùng checkpoint pretrained tốt hơn hoặc được chạy trên phần cứng khác, chênh lệch kết quả không thể quy hoàn toàn cho kiến trúc.

Một bảng so sánh tốt phải trả lời được ba câu hỏi:

1. **Chất lượng:** mô hình nào giải quyết task tốt hơn trên cùng dữ liệu đánh giá?
2. **Chi phí:** mô hình nào cần ít tham số, compute, bộ nhớ, thời gian huấn luyện hoặc latency hơn?
3. **Độ tin cậy:** kết quả có ổn định qua nhiều seed và có đủ bằng chứng để kết luận khác biệt hay không?

Bài học này hướng dẫn xây dựng thí nghiệm so sánh CNN, Transformer, RNN, TCN và GNN trên dữ liệu ảnh, văn bản, âm thanh, chuỗi thời gian hoặc đồ thị. Trọng tâm là khóa dữ liệu và cách chia tập, kiểm soát ngân sách huấn luyện/tuning, đo đồng thời chất lượng và tài nguyên, lưu kết quả có thể tái lập, rồi trình bày bằng bảng và phân tích Pareto.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định câu hỏi nghiên cứu, giả thuyết và tiêu chí thành công trước khi chạy thí nghiệm.
2. Kiểm soát dataset version, preprocessing, split và tránh data leakage.
3. Phân biệt ngân sách theo epochs, optimizer steps, số mẫu, FLOPs và GPU-hours.
4. Thiết kế protocol công bằng cho pretrained và training from scratch.
5. Cấp ngân sách tuning tương đương cho các kiến trúc.
6. Chọn metric chính và metric phụ phù hợp với từng task.
7. Đo parameter count, MACs/FLOPs, peak memory, training cost và inference latency.
8. Tổng hợp kết quả qua nhiều random seeds và ước lượng độ bất định.
9. Xây dựng bảng so sánh có thể kiểm tra lại từ raw experiment records.
10. Diễn giải trade-off và xác định Pareto frontier thay vì xếp hạng chỉ theo một metric duy nhất.

## 1. Bắt đầu từ câu hỏi nghiên cứu

### 1.1. Xác định đúng đối tượng cần so sánh

Một thí nghiệm nên có một câu hỏi chính, ví dụ:

- Với cùng dữ liệu và ngân sách huấn luyện, ResNet hay Vision Transformer đạt macro-F1 tốt hơn?
- Với cùng giới hạn latency, TCN hay Transformer dự báo chuỗi thời gian chính xác hơn?
- GraphSAGE có giữ chất lượng tốt hơn GAT khi suy luận trên nodes chưa xuất hiện trong training graph?
- Mô hình nào đạt chất lượng mục tiêu với ít GPU-hours nhất?
- Pretraining cải thiện bao nhiêu khi dữ liệu gán nhãn bị giới hạn?

Câu hỏi quyết định protocol. Nếu muốn so sánh **khả năng học từ đầu**, các mô hình phải có điều kiện khởi tạo tương đương. Nếu muốn so sánh **chất lượng triển khai tốt nhất**, có thể cho phép pretrained checkpoint và tuning riêng, nhưng cần ghi rõ nguồn dữ liệu và ngân sách tìm kiếm.

Không nên gộp hai câu hỏi thành một bảng duy nhất mà không phân biệt track.

### 1.2. Viết giả thuyết trước khi chạy

Một giả thuyết tốt có thể bị bác bỏ bằng kết quả đo. Ví dụ:

> Với cùng split, preprocessing và ngân sách 20 GPU-hours mỗi kiến trúc, kiến trúc A sẽ cải thiện macro-F1 ít nhất 1 điểm phần trăm so với baseline B, trong khi p95 inference latency không vượt quá 15 ms trên GPU mục tiêu.

Giả thuyết nên chỉ rõ:
- Đối tượng/kiến trúc.
- Dataset và split.
- Metric chính.
- Mức cải thiện có ý nghĩa thực tế.
- Giới hạn tài nguyên hoặc latency.
- Ngân sách huấn luyện và tuning.

Nếu chỉ nói “Transformer tốt hơn CNN”, giả thuyết quá rộng vì kết quả còn phụ thuộc task, dữ liệu, kích thước model, pretraining và ngân sách.

### 1.3. Phân biệt biến độc lập, biến kiểm soát và biến kết quả

| Loại biến | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Biến độc lập | Kiến trúc CNN, Transformer, TCN, GNN | Thay đổi có chủ đích |
| Biến kiểm soát | Dataset, split, preprocessing, hardware, precision | Giữ giống nhau trong một protocol |
| Biến kết quả | F1, MAE, latency, peak memory, GPU-hours | Đo theo cùng định nghĩa |
| Biến gây nhiễu | Pretraining data, số lần tuning, batch size, augmentation | Khóa hoặc ghi rõ và phân tích riêng |

Không phải mọi hyperparameter phải giống tuyệt đối giữa các kiến trúc. Một protocol hợp lý có thể cho phép từng model dùng learning rate hoặc optimizer phù hợp, miễn là **ngân sách tìm kiếm và quy tắc chọn cấu hình** tương đương. Điều cần kiểm soát là lợi thế về cơ hội tuning, không phải ép các kiến trúc có cơ chế tối ưu khác nhau dùng cùng một giá trị bất hợp lý.

## 2. Kiểm soát dữ liệu và cách chia tập

### 2.1. Khóa dataset version

Mỗi thí nghiệm cần ghi:
- Tên dataset và phiên bản.
- Ngày snapshot hoặc mã phiên bản.
- Số mẫu và số lớp/nhãn.
- Quy tắc lọc mẫu, xử lý nhãn thiếu.
- Mã băm hoặc ID của manifest nếu có.
- Nguồn dữ liệu bổ sung và điều kiện license/quyền sử dụng.

Nếu dataset thay đổi giữa các runs, bảng kết quả không còn là so sánh trên cùng dữ liệu. Một manifest nên liệt kê sample IDs và split membership để các runs sử dụng đúng cùng tập.

### 2.2. Train, validation và test

Vai trò các tập:

- **Train:** dùng cập nhật weights.
- **Validation:** dùng chọn checkpoint, tuning hyperparameters, early stopping và quyết định mô hình.
- **Test:** dùng đánh giá cuối cùng sau khi protocol và cấu hình đã được khóa.

Không dùng test để chọn learning rate, threshold, architecture hoặc epoch. Nếu xem test nhiều lần rồi thay cấu hình, test đã trở thành một phần của quá trình tuning.

Tỷ lệ split phụ thuộc dataset; không có một tỷ lệ 70/15/15 hay 80/10/10 đúng cho mọi bài toán. Điều quan trọng là split phù hợp đơn vị độc lập và deployment setting.

### 2.3. Chọn split theo cấu trúc dữ liệu

| Loại dữ liệu | Nguy cơ leakage | Cách chia phù hợp |
| --- | --- | --- |
| Ảnh cùng bệnh nhân/người chụp | Ảnh gần trùng của cùng người ở nhiều tập | Group split theo patient, subject hoặc source |
| Văn bản theo người dùng/tổ chức | Câu hoặc tài liệu của cùng tác giả xuất hiện nhiều tập | Group split theo author/account/document source |
| Âm thanh nhiều đoạn từ cùng người/phiên | Speaker hoặc recording leakage | Speaker/session split |
| Chuỗi thời gian | Dùng tương lai để dự báo quá khứ | Chronological split hoặc rolling-origin evaluation |
| Đồ thị | Neighbor/edge leakage hoặc transductive information | Chọn node/edge split theo đúng inductive/transductive task |
| Dữ liệu nhiều site | Domain/site leakage | Site-held-out hoặc group split theo site |

Ví dụ time series: nếu mục tiêu là dự báo tương lai, không shuffle ngẫu nhiên các cửa sổ chồng lấn vào train và test. Một cửa sổ train có thể chứa gần như cùng timestamps với cửa sổ test, khiến metric quá lạc quan.

### 2.4. Giữ preprocessing nhất quán

Các bước cần khóa hoặc ghi rõ:
- Resize, crop, normalization và color space cho ảnh.
- Tokenizer, vocabulary, casing, max sequence length cho văn bản.
- Sample rate, channel policy, STFT/log-mel parameters cho âm thanh.
- Window length, sampling interval, normalization và forecast horizon cho chuỗi thời gian.
- Node features, edge construction, graph normalization và neighbor sampling cho đồ thị.

Nếu một kiến trúc bắt buộc input representation riêng, cần tạo một protocol hợp lệ cho từng kiến trúc nhưng bảo đảm cùng thông tin gốc, cùng split và không sử dụng thông tin ngoài. Ghi rõ mọi khác biệt trong bảng.

### 2.5. Augmentation và data leakage

Augmentation chỉ được áp dụng theo policy đã định cho training set. Validation/test thường dùng preprocessing xác định, trừ khi protocol đánh giá test-time augmentation được khai báo riêng.

Các thống kê như mean/std normalization, vocabulary, imputation values hoặc feature selection phải được fit từ train set rồi áp dụng cho validation/test. Không fit preprocessing trên toàn bộ dữ liệu trước khi split nếu việc đó làm lộ thông tin từ held-out data.

## 3. Kiểm soát ngân sách huấn luyện

### 3.1. Vì sao “cùng số epochs” chưa chắc công bằng?

Một epoch chỉ là một lượt đi qua dữ liệu training. Hai mô hình có thể có:
- Số optimizer steps khác nhau do batch size khác.
- FLOPs mỗi step rất khác.
- Thời gian mỗi step khác.
- Activation memory khác.
- Khả năng hội tụ khác nhau.

Nếu CNN chạy một epoch trong 2 phút còn Transformer chạy một epoch trong 15 phút, so sánh sau 20 epochs không phải so sánh cùng compute budget.

Ngược lại, nếu dừng cả hai sau 2 GPU-hours, số mẫu và số optimizer updates có thể khác nhau. Đây không phải protocol sai; nó trả lời câu hỏi “mô hình nào tận dụng cùng ngân sách compute tốt hơn?”. Cần nói rõ câu hỏi đang được trả lời.

### 3.2. Các cách định nghĩa budget

| Budget | Giữ cố định | Trả lời câu hỏi | Hạn chế |
| --- | --- | --- | --- |
| Epoch/data exposure | Số lượt đọc training set | So sánh chất lượng sau cùng lượng dữ liệu | Compute có thể rất khác |
| Optimizer steps | Số lần cập nhật weights | So sánh theo số update | Số mẫu mỗi update có thể khác |
| Number of samples/tokens | Tổng dữ liệu đã xử lý | So sánh theo data exposure | Compute/sample khác nhau |
| FLOPs/MACs budget | Tổng phép tính ước lượng | So sánh hiệu quả theo compute | FLOPs không phản ánh hết memory/IO/runtime |
| Accelerator wall-clock | Thời gian GPU/accelerator sử dụng | So sánh hiệu quả thực tế theo thời gian | Phụ thuộc phần cứng, tải và scheduler |
| GPU-hours | Số giờ GPU được cấp | So sánh chi phí huấn luyện ở cấp dự án | Cần ghi GPU type và số GPU |

Nên chọn một budget chính cho câu hỏi nghiên cứu và báo thêm ít nhất một góc nhìn bổ sung nếu có thể.

### 3.3. Dùng hai track để trả lời hai câu hỏi khác nhau

**Track A — Fixed data/training updates**

Giữ số training examples hoặc optimizer steps gần tương đương. Có thể cố định global batch size, số epochs và schedule theo optimizer steps. Track này cho thấy chất lượng khi các mô hình có cơ hội nhìn dữ liệu tương tự nhau.

**Track B — Fixed compute/time**

Giữ GPU-hours, accelerator-seconds hoặc FLOPs budget tương đương. Cho phép số optimizer steps khác nhau vì tốc độ học và compute mỗi step khác nhau. Track này cho thấy mô hình nào tận dụng ngân sách tài nguyên tốt hơn.

Không nên lấy model tốt nhất của Track A rồi so với model được tuning theo Track B mà không ghi rõ. Hai track phải có bảng và kết luận riêng.

### 3.4. Ghi rõ global batch size

Với distributed training:

$$
B_{\mathrm{global}}
=
B_{\mathrm{per\ device}}
\times N_{\mathrm{devices}}
\times N_{\mathrm{accumulation}}.
$$

Global batch size ảnh hưởng gradient noise, số optimizer steps và learning-rate schedule. Khi so kiến trúc, ghi local batch, số devices, gradient accumulation và global batch. Nếu model có memory footprint khác nhau khiến batch size khác nhau, giải thích cách chọn và cân nhắc một fixed-global-batch track.

### 3.5. Cùng phần cứng và môi trường

Ghi:
- GPU/CPU/NPU model và số lượng.
- RAM/VRAM.
- Driver, CUDA, framework và compiler versions.
- Precision FP32/TF32/FP16/BF16/INT8.
- Distributed strategy và interconnect nếu có.
- Batch size và dataloader workers.
- Runtime inference dùng để benchmark.

Không chạy một model trên GPU mới và model khác trên GPU cũ rồi so latency trực tiếp. Nếu phải dùng phần cứng khác, cần benchmark lại trong một môi trường chung hoặc trình bày kết quả như các nhóm môi trường riêng.

## 4. Kiểm soát pretrained weights và hyperparameter tuning

### 4.1. Pretrained và training from scratch

Pretrained checkpoint có thể chứa kiến thức từ dữ liệu ngoài dataset đang so sánh. Để không tạo lợi thế không minh bạch:

- **Scratch track:** mọi kiến trúc khởi tạo theo quy tắc tương ứng và train từ đầu.
- **Pretrained track:** chỉ dùng checkpoint được khai báo, ghi nguồn, phiên bản và dữ liệu pretraining đã biết.
- Nếu một kiến trúc không có checkpoint tương đương, không nên giả vờ đây là so sánh pretraining công bằng; ghi rõ limitation hoặc xây scratch track riêng.

Cần kiểm tra pretraining data có overlap với test set hay không. Với benchmark công khai, contamination có thể làm metric cao hơn thực tế deployment.

### 4.2. Tuning budget

Tuning là một phần của chi phí thực nghiệm. Một mô hình được thử 100 cấu hình có cơ hội tìm được kết quả tốt hơn mô hình chỉ được thử 5 cấu hình.

Có thể kiểm soát bằng:
- Cùng số trials.
- Cùng tổng tuning GPU-hours.
- Cùng số validation evaluations.
- Cùng quy tắc search (random, Bayesian, grid).
- Cùng giới hạn search wall-clock.

Search space không nhất thiết giống từng giá trị giữa các kiến trúc, nhưng cần có lý do và ngân sách tìm kiếm tương đương. Ví dụ learning rate range của CNN và Transformer có thể khác; hãy khai báo range trước, không mở rộng riêng cho model đang thua sau khi xem test.

### 4.3. Early stopping và checkpoint selection

Khóa:
- Metric dùng early stopping.
- Patience.
- Evaluation frequency.
- Checkpoint selection rule.
- Max steps/epochs/time.

Nếu mỗi model được đánh giá validation với tần suất khác nhau, model có nhiều checkpoint opportunities hơn. Có thể chọn cùng evaluation interval theo optimizer steps hoặc wall-clock, tùy protocol.

### 4.4. Optimizer và scheduler

Có hai kiểu thiết kế:

1. **Strict-control:** dùng cùng optimizer family, scheduler và quy tắc regularization để cô lập ảnh hưởng kiến trúc.
2. **Equal-search-budget:** cho phép optimizer/scheduler phù hợp với kiến trúc, nhưng giới hạn số trials và tổng tuning budget.

Strict-control dễ diễn giải nhưng có thể bất lợi cho một số architecture. Equal-search-budget gần với “best achievable under a fixed engineering budget” hơn. Nên chọn trước, hoặc báo cả hai track nếu nguồn lực cho phép.

## 5. Chọn kiến trúc đại diện cho từng modality

Bảng dưới đây là ví dụ về các nhóm có thể so sánh; không phải khẳng định một kiến trúc luôn tốt hơn kiến trúc khác.

| Modality | Các họ kiến trúc có thể so sánh | Điều kiện cần khóa |
| --- | --- | --- |
| Ảnh | CNN/ResNet, ConvNeXt, Vision Transformer | Resolution, augmentation, pretraining, input channels |
| Văn bản | CNN/RNN/BiLSTM, Transformer encoder | Tokenizer, vocabulary, max length, pretrained corpus |
| Âm thanh | 2D CNN trên spectrogram, CRNN, Conformer | Sample rate, window/hop, mel bins, duration |
| Chuỗi thời gian | LSTM/GRU, TCN, Transformer | Forecast horizon, window, temporal split, covariates |
| Đồ thị | GCN, GraphSAGE, GAT | Inductive/transductive setup, graph split, neighbor sampling |

### 5.1. So sánh kiến trúc ảnh

Ví dụ so ResNet với Vision Transformer:
- Cùng train/validation/test image IDs.
- Cùng resolution hoặc cùng lượng thông tin sau resize/crop.
- Cùng normalization và augmentation policy.
- Ghi rõ pretraining.
- So sánh parameter count, MACs, peak VRAM, throughput và latency.
- Nếu input resolution khác nhau vì giới hạn model, tách protocol hoặc ghi rõ.

Không chỉ so accuracy; một ViT lớn có thể tăng accuracy nhưng cần compute và memory lớn hơn.

### 5.2. So sánh kiến trúc văn bản

Ví dụ so BiLSTM với Transformer encoder:
- Cùng tokenizer/vocabulary và max sequence length nếu kiến trúc đều hỗ trợ.
- Cùng train examples và label mapping.
- Cùng rule truncation/padding.
- Cùng pretrained/scratch track.
- Đo latency theo batch 1 và batch production.
- Ghi memory theo sequence length vì self-attention có chi phí phụ thuộc chiều dài.

Nếu một model dùng tokenizer pretrained khác, đó là một biến độc lập khác và cần được báo cáo.

### 5.3. So sánh kiến trúc âm thanh

Ví dụ CNN spectrogram, CRNN và Conformer:
- Khóa sample rate, channel mixing, resampling.
- Khóa STFT window/hop và mel filterbank.
- Cùng segmentation/chunk duration.
- Cùng augmentation policy như noise/time masking.
- Tách speaker/session theo protocol.
- Báo latency real-time factor nếu ứng dụng streaming.

### 5.4. So sánh kiến trúc chuỗi thời gian

Ví dụ LSTM, TCN và Transformer:
- Cùng forecast horizon.
- Cùng lookback window và covariates.
- Dùng chronological/rolling split.
- Fit normalization chỉ trên train.
- Không dùng future features ngoài thời điểm dự báo.
- Đánh giá theo horizon và series/subgroup, không chỉ một MAE tổng.

### 5.5. So sánh kiến trúc đồ thị

Ví dụ GCN, GraphSAGE và GAT:
- Xác định rõ inductive hay transductive.
- Khóa graph snapshot và feature schema.
- Tách node/edge theo đúng task.
- Kiểm soát neighbor sampling và fanout.
- Ghi số nodes/edges xử lý và peak memory.
- Đo inference cho node mới nếu mục tiêu là inductive generalization.

Graph models có chi phí phụ thuộc cấu trúc graph; parameter count đơn thuần không phản ánh đầy đủ compute.

## 6. Xây dựng experiment protocol

### 6.1. Protocol sheet

Trước khi chạy, lập một bảng protocol:

| Thành phần | Giá trị cần ghi |
| --- | --- |
| Research question | Câu hỏi so sánh chính |
| Dataset/version | Tên, phiên bản, manifest ID |
| Split | Train/validation/test IDs và phương pháp chia |
| Preprocessing | Toàn bộ bước transform và fit statistics |
| Architectures | Tên model, depth/width, parameterization |
| Initialization | Scratch hoặc checkpoint và nguồn |
| Optimizer | Family, LR, weight decay, scheduler |
| Batch | Per-device, devices, accumulation, global batch |
| Training budget | Epochs/steps/samples/FLOPs/GPU-hours |
| Tuning budget | Trials, search space, validation calls, GPU-hours |
| Early stopping | Metric, patience, checkpoint rule |
| Hardware/runtime | Device, framework, precision, versions |
| Seeds | Danh sách seed và cách cố định |
| Primary metric | Metric chính và hướng tốt hơn |
| Secondary metrics | Metrics phụ và resource metrics |
| Test policy | Khi nào mở test và ai được quyền thay protocol |

### 6.2. Run manifest

Mỗi run cần một manifest độc lập, ví dụ:

```yaml
experiment_id: image_arch_compare_v1
architecture: resnet_variant
dataset:
  name: image_dataset
  version: snapshot_2026_01
  split_manifest: splits_v1.json
training:
  seed: 42
  initialization: scratch
  budget_mode: gpu_hours
  optimizer: adamw
  learning_rate: 0.0003
  weight_decay: 0.0001
  per_device_batch_size: 64
  devices: 1
  gradient_accumulation: 1
  max_epochs: 50  # Giới hạn dự phòng; budget_mode xác định điều kiện dừng chính.
  max_gpu_hours: 4
tuning:
  trial_id: 3
  max_trials: 20
  budget_gpu_hours: 8
evaluation:
  primary_metric: macro_f1
  test_split_locked: true
```

Đây là ví dụ schema minh họa, không phải giá trị khuyến nghị cho mọi dataset. budget_mode xác định budget chính; các giới hạn khác là guardrail phụ và phải ghi rõ điều kiện dừng thực tế. Cần ghi budget huấn luyện áp dụng cho mỗi seed hay tổng tất cả seeds; tuning GPU-hours là khoản riêng hay đã nằm trong tổng compute budget. Mỗi model cần có manifest tương ứng và không được thay đổi config sau khi chạy mà không tạo experiment ID/version mới.

### 6.3. Seed và tính tái lập

Đặt seed cho:
- Python random.
- NumPy.
- Framework CPU/GPU RNG.
- DataLoader workers.
- Sampler/shuffle.
- Augmentation randomness.

Deterministic kernels có thể giảm hiệu năng hoặc không được hỗ trợ cho mọi operation. Ghi rõ deterministic setting và phiên bản framework. Seed cố định không bảo đảm kết quả giống tuyệt đối giữa phần cứng hoặc phiên bản khác nhau.

### 6.4. Lưu raw records

Không chỉ lưu bảng tổng hợp. Mỗi run nên ghi:
- Config/manifest.
- Training logs theo step/epoch.
- Validation metrics và checkpoint ID.
- Test prediction hoặc per-example scores khi được phép.
- Resource measurements.
- Start/end timestamps.
- Exit status, exception và retry metadata.

Raw records cho phép tái tính metric và audit vì sao một run bị loại.

## 7. Chọn metrics: chất lượng và tài nguyên

### 7.1. Primary metric

Chọn một metric chính trước khi xem kết quả. Metric phải phù hợp với task và deployment objective.

| Task | Metric thường dùng | Lưu ý |
| --- | --- | --- |
| Classification cân bằng | Accuracy, macro-F1 | Accuracy có thể đủ nếu class balance phù hợp |
| Classification mất cân bằng | Macro-F1, PR-AUC, balanced accuracy | Báo per-class metrics |
| Detection | mAP theo IoU thresholds | Khóa evaluation protocol |
| Segmentation | mIoU, Dice | Báo theo class nếu class imbalance |
| Regression | MAE, RMSE | RMSE nhạy với outliers |
| Forecasting | MAE/RMSE theo horizon | Báo từng horizon và aggregate |
| Language modeling | Perplexity | Tokenizer/vocabulary phải được ghi rõ |
| Graph node classification | Accuracy/F1 và subgroup | Tách inductive/transductive protocol |

Không chọn metric sau khi thấy model nào có kết quả đẹp nhất. Nếu có nhiều metric quan trọng, khai báo primary và secondary metrics trước.

### 7.2. Resource metrics

Bảng so sánh kiến trúc nên gồm:
- Total parameters và trainable parameters.
- Model artifact size.
- MACs/FLOPs theo input shape cố định.
- Peak accelerator memory khi train và inference.
- Training wall-clock/GPU-hours.
- Inference latency p50/p95/p99.
- Throughput ở batch size mục tiêu.
- Energy/power nếu có công cụ đo đáng tin cậy.

Parameter count thấp không đồng nghĩa latency thấp; kernel, memory access và batch size cũng ảnh hưởng.

### 7.3. Định nghĩa latency nhất quán

Ghi rõ latency là:
- Model forward thuần hay end-to-end request.
- Batch size 1 hay batch production.
- Có preprocessing/postprocessing hay không.
- Warmup bao nhiêu iterations.
- Device synchronization như thế nào.
- Precision/runtime/compiler nào.
- Đo median, p95 hay p99.

Với GPU, operations bất đồng bộ; phép đo wall-clock phải synchronize trước khi đọc thời gian kết thúc. Không trộn latency từ CPU runtime với GPU runtime trong cùng cột nếu không phân nhóm.

### 7.4. Normalize metric chỉ khi có lý do

Một số báo cáo tạo normalized score để so nhiều metric. Nếu dùng, cần:
- Nêu công thức và baseline/reference.
- Nêu hướng tốt hơn của metric.
- Giải thích trọng số khi gộp.
- Giữ các raw metrics trong bảng.
- Không dùng normalized score để che trade-off.

Một điểm tổng hợp duy nhất có thể che việc model A tốt accuracy nhưng rất chậm, còn model B nhanh nhưng accuracy thấp.

## 8. Thống kê qua nhiều lần chạy

### 8.1. Vì sao cần nhiều seeds?

Training neural networks có randomness từ initialization, data order, augmentation, dropout và kernel behavior. Một run duy nhất có thể là kết quả may mắn hoặc không may.

Nên chạy nhiều seeds độc lập cho mỗi architecture. Số seeds phụ thuộc chi phí và mức độ biến động; thường 3–5 là điểm bắt đầu thực dụng cho thí nghiệm nhỏ, nhưng nghiên cứu có độ biến động lớn có thể cần nhiều hơn. Không nên xem 3 seeds là bảo đảm thống kê.

### 8.2. Mean và standard deviation

Với kết quả metric $m_1,\ldots,m_n$ qua $n$ seeds:

$$
\bar m=\frac{1}{n}\sum_{i=1}^{n}m_i.
$$

Sample standard deviation:

$$
s=\sqrt{\frac{1}{n-1}\sum_{i=1}^{n}(m_i-\bar m)^2}.
$$

Báo cáo thường có dạng:

**macro-F1 = mean ± std (n = số seeds).**

Đây là mô tả biến động giữa các runs, không phải confidence interval của metric trên population. Nếu cần CI, phải chọn phương pháp phù hợp với thiết kế lấy mẫu.

### 8.3. Paired comparison

Nếu các architectures dùng cùng seed set và cùng test examples, có thể tính chênh lệch theo seed:

$$
d_i=m_{A,i}-m_{B,i}.
$$

Phân tích các $d_i$ giúp loại bớt một phần biến thiên chung do seed. Với dữ liệu có nhóm (patient, speaker, user, site), bootstrap nên lấy mẫu theo group thay vì từng row độc lập.

### 8.4. Bootstrap confidence interval

Với metric tính trên test examples, có thể bootstrap các examples hoặc independent groups để ước lượng khoảng bất định. Với classification, có thể stratify theo class nếu thiết kế cần giữ tỷ lệ lớp. Với time series, resample theo blocks/series thay vì xáo trộn timestamps độc lập.

Một ví dụ bootstrap đơn giản cho vector metric per-seed:

```python
import numpy as np


def bootstrap_mean_ci(values, n_boot=10_000, seed=42):
    values = np.asarray(values, dtype=float)
    if values.size < 2:
        raise ValueError("Cần ít nhất hai runs")

    rng = np.random.default_rng(seed)
    indices = rng.integers(
        0,
        values.size,
        size=(n_boot, values.size),
    )
    sampled_means = values[indices].mean(axis=1)

    lower, upper = np.quantile(
        sampled_means,
        [0.025, 0.975],
    )
    return float(values.mean()), float(lower), float(upper)
```

Đoạn code trên tạo percentile bootstrap CI cho mean qua các run-level values. Nó không thay thế bootstrap trên test examples/groups khi câu hỏi là uncertainty do sampling test data. Cần nêu rõ đơn vị resampling.

### 8.5. Statistical significance và practical significance

Một p-value nhỏ không có nghĩa cải thiện đủ lớn để triển khai. Hãy xem:
- Effect size tuyệt đối và tương đối.
- Confidence interval.
- Mức cải thiện có ý nghĩa nghiệp vụ.
- Chi phí thêm để đạt cải thiện.
- Độ ổn định trên subgroup và distribution shifts.

Không tuyên bố model A “tốt hơn” chỉ vì mean cao hơn một chút khi khoảng bất định chồng lấn mạnh và số runs quá ít. Cũng không tuyên bố hai model tương đương chỉ vì kiểm định không có ý nghĩa; muốn kết luận tương đương cần equivalence/non-inferiority margin được định nghĩa trước.

## 9. Bảng so sánh kết quả

### 9.1. Bảng protocol

Đặt protocol cạnh kết quả để người đọc kiểm tra fairness:

| Hạng mục | Model A | Model B | Có kiểm soát? |
| --- | --- | --- | --- |
| Dataset version | Cùng snapshot | Cùng snapshot | Có |
| Split manifest | splits_v1 | splits_v1 | Có |
| Preprocessing | protocol_v1 | protocol_v1 | Có |
| Initialization | Scratch | Scratch | Có |
| Training budget | 20 GPU-hours | 20 GPU-hours | Có |
| Tuning budget | 8 GPU-hours | 8 GPU-hours | Có |
| Hardware | GPU cùng loại | GPU cùng loại | Có |
| Seeds | 11, 22, 33, 44, 55 | 11, 22, 33, 44, 55 | Có |

Đây là mẫu cấu trúc. Nếu một mục khác nhau, ghi rõ lý do và xem đó là biến gây nhiễu hoặc một track thí nghiệm riêng.

### 9.2. Bảng kết quả tổng hợp

| Architecture | Params | MACs | Train GPU-h | Primary metric (mean ± std) | Latency p50/p95 | Peak VRAM | Artifact size |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Model A | ... | ... | ... | ... | ... | ... | ... |
| Model B | ... | ... | ... | ... | ... | ... | ... |
| Model C | ... | ... | ... | ... | ... | ... | ... |

Bảng trên dùng dấu ba chấm làm chỗ điền kết quả thực đo; không được thay bằng số giả định rồi trình bày như benchmark thật.

### 9.3. Bảng raw runs

Một hàng nên đại diện cho một run/seed:

| Run ID | Architecture | Seed | Config ID | Best epoch/step | Validation metric | Test metric | Train time | Status |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| A-11 | Model A | 11 | cfg_A1 | ... | ... | ... | ... | ... |
| A-22 | Model A | 22 | cfg_A1 | ... | ... | ... | ... | ... |
| B-11 | Model B | 11 | cfg_B1 | ... | ... | ... | ... | ... |

Giữ raw run table riêng với aggregate table. Bảng final comparison này có một hàng cho mỗi cặp architecture/seed sau khi cấu hình đã được chọn bằng validation; tuning trials được lưu trong bảng trial riêng. Nếu run thất bại hoặc bị loại, giữ record và ghi reason; không âm thầm bỏ những lần chạy có kết quả xấu.

### 9.4. Bảng trade-off theo deployment constraint

| Ràng buộc | Cách chọn |
| --- | --- |
| Accuracy tối thiểu và latency tối đa | Lọc các model thỏa cả hai rồi so chi phí |
| VRAM tối đa | Loại model vượt peak memory budget |
| GPU-hours giới hạn | So chất lượng đạt được trong cùng compute budget |
| Artifact size giới hạn | So checkpoint/exported engine size |
| Throughput tối thiểu | So samples/sec tại batch/concurrency mục tiêu |

Không có “best architecture” độc lập với constraint. Model tốt nhất là model đáp ứng mục tiêu trong điều kiện triển khai đã định.

## 10. Phân tích Pareto frontier

### 10.1. Dominance

Giả sử cần tối đa hóa quality và tối thiểu hóa latency. Model A **dominates** model B nếu:
- A có quality không thấp hơn B.
- A có latency không cao hơn B.
- Ít nhất một tiêu chí tốt hơn nghiêm ngặt.

Model bị dominate thường không nằm trên Pareto frontier nếu không có constraint khác chưa được tính.

### 10.2. Minh họa

Giả sử có ba model với số liệu giả lập chỉ để minh họa cách đọc:

| Model | Macro-F1 (cao tốt) | Latency (ms, thấp tốt) |
| --- | ---: | ---: |
| A | 0.91 | 12 |
| B | 0.90 | 8 |
| C | 0.88 | 15 |

Model A có F1 cao nhất nhưng chậm hơn B. A và B là hai trade-off khác nhau; không model nào dominates model kia. B dominates C vì F1 cao hơn và latency thấp hơn. Trong ví dụ này, A và B nằm trên Pareto frontier.

Các con số trong bảng chỉ là dữ liệu giả lập để minh họa phép phân tích, không phải kết quả benchmark của một dataset thực.

### 10.3. Pareto với nhiều mục tiêu

Có thể xét thêm:
- Peak memory.
- Training GPU-hours.
- Artifact size.
- Energy per inference.
- Throughput.

Càng nhiều mục tiêu, frontier càng khó đọc. Nên chọn 2–3 trục quan trọng cho biểu đồ chính và giữ bảng đầy đủ cho phụ lục.

## 11. Tự động tổng hợp kết quả bằng Python

### 11.1. Raw result schema

Giả sử mỗi final evaluation run được lưu thành một row với các cột:
- architecture
- seed
- primary_metric
- train_gpu_hours
- params
- macs
- latency_p50_ms
- latency_p95_ms
- peak_vram_mb
- artifact_mb

Giữ cùng đơn vị và kiểu dữ liệu. Không trộn latency milliseconds với seconds hoặc MACs với FLOPs trong cùng cột.

### 11.2. Aggregate mean/std

```python
import pandas as pd


def summarize_architectures(results):
    required = {
        "architecture",
        "seed",
        "primary_metric",
        "train_gpu_hours",
        "params",
        "macs",
        "latency_p50_ms",
        "latency_p95_ms",
        "peak_vram_mb",
        "artifact_mb",
    }
    missing = required - set(results.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    summary = (
        results
        .groupby("architecture")
        .agg(
            runs=("seed", "nunique"),
            metric_mean=("primary_metric", "mean"),
            metric_std=("primary_metric", "std"),
            train_gpu_hours_mean=("train_gpu_hours", "mean"),
            params=("params", "mean"),
            macs=("macs", "mean"),
            latency_p50_mean=("latency_p50_ms", "mean"),
            latency_p95_mean=("latency_p95_ms", "mean"),
            peak_vram_mean=("peak_vram_mb", "mean"),
            artifact_mb_mean=("artifact_mb", "mean"),
        )
        .reset_index()
    )
    return summary
```

Nếu resource metrics không đổi giữa seeds, mean vẫn giữ nguyên nhưng cần xác định chúng là giá trị per-run hay model-level. Nếu latency được đo nhiều repetitions trong một run, nên tổng hợp repetitions trong run trước, rồi tổng hợp run-level values để tránh một run có nhiều lần đo được trọng số lớn hơn.

### 11.3. Kiểm tra missing/duplicate runs

```python
def validate_run_table(results):
    key = ["architecture", "seed"]

    if results.duplicated(key).any():
        duplicates = results.loc[
            results.duplicated(key, keep=False),
            key,
        ]
        raise ValueError(
            f"Duplicate architecture/seed rows:\n{duplicates}"
        )

    seed_counts = results.groupby("architecture")["seed"].nunique()
    if (seed_counts < 2).any():
        raise ValueError(
            f"At least two final seeds are required:\n{seed_counts}"
        )

    required_metrics = [
        "primary_metric",
        "train_gpu_hours",
        "latency_p50_ms",
        "latency_p95_ms",
    ]
    missing_counts = results[required_metrics].isna().sum()
    if missing_counts.any():
        raise ValueError(
            f"Missing metric values:\n{missing_counts}"
        )

    return True
```

Nếu một architecture có ít runs hơn do lỗi, không được âm thầm so mean của 5 runs với mean của 2 runs. Ghi failure rate, nguyên nhân và xem xét chạy bù theo quy tắc định trước.

### 11.4. Tạo bảng Markdown

```python
def export_comparison_table(summary, output_path):
    display = summary.copy()

    display["metric"] = display.apply(
        lambda row: (
            f"{row['metric_mean']:.4f} "
            f"+/- {row['metric_std']:.4f}"
        ),
        axis=1,
    )

    columns = [
        "architecture",
        "runs",
        "metric",
        "train_gpu_hours_mean",
        "params",
        "macs",
        "latency_p50_mean",
        "latency_p95_mean",
        "peak_vram_mean",
        "artifact_mb_mean",
    ]

    display[columns].to_markdown(
        output_path,
        index=False,
    )
```

Đoạn code xuất bảng từ summary đã tính; cần ghi đơn vị trong header hoặc caption của báo cáo. Bảng Markdown không thay thế raw CSV/Parquet và experiment manifests.

## 12. Các lỗi thường gặp và cách khắc phục

| Lỗi | Vì sao gây sai lệch | Cách xử lý |
| --- | --- | --- |
| So sánh khác train/test split | Độ khó mẫu khác nhau | Dùng cùng split manifest |
| Random split cho time series | Leakage từ tương lai hoặc cửa sổ chồng lấn | Chronological/rolling split |
| Một model pretrained, model khác scratch | Khác nguồn kiến thức | Tách track và ghi nguồn pretraining |
| Một model tuning nhiều hơn | Cơ hội tìm config tốt hơn | Giới hạn trials/GPU-hours |
| Chỉ cố định epochs | Compute mỗi epoch khác | Báo data exposure và compute budget |
| Chỉ báo accuracy | Bỏ qua imbalance và chi phí | Thêm task metrics và resource metrics |
| Chỉ báo best seed | Kết quả phụ thuộc randomness | Báo mean/std và số runs |
| Dùng test để chọn checkpoint | Test leakage | Chọn bằng validation, test cuối cùng |
| Benchmark latency khác batch size | Điều kiện tải khác | Cố định batch/concurrency và runtime |
| Đếm parameters thay MACs | Không phản ánh compute | Báo cả params và MACs/FLOPs |
| Bỏ run lỗi | Bias do chỉ giữ kết quả thành công | Lưu status và failure reason |
| Không ghi precision/hardware | Khó tái lập và so sánh | Ghi device, dtype và runtime |
| Gộp metric không cùng hướng | Score tổng hợp khó diễn giải | Chuẩn hóa và giải thích công thức |
| Kết luận từ chênh lệch rất nhỏ | Có thể chỉ là noise | CI, effect size và practical threshold |

## 13. Quy trình thực hiện một comparative experiment

### Bước 1 — Khóa câu hỏi và protocol

Viết research question, giả thuyết, primary metric, secondary metrics, data split, training budget, tuning budget và test policy.

### Bước 2 — Tạo dataset manifest

Tạo manifest chứa sample IDs và split membership. Xác nhận không leakage theo patient/user/speaker/time/graph entity. Version hóa preprocessing.

### Bước 3 — Chọn baseline và architecture set

Chọn baseline đơn giản, các kiến trúc đại diện và quy mô model phù hợp. Ghi depth, width, parameter count và initialization.

### Bước 4 — Cấp budget tuning

Xác định search space và số trials hoặc GPU-hours cho mỗi kiến trúc. Dùng validation để chọn config. Lưu cả trial thất bại.

### Bước 5 — Chạy nhiều seeds

Chạy seed set đã định trước. Theo dõi cùng metric, checkpoint rule và budget. Không dừng riêng model đang thua trừ khi có stopping rule đã khai báo.

### Bước 6 — Khóa model và đánh giá test

Chọn checkpoint/config chỉ bằng validation. Sau đó chạy test theo protocol cố định. Nếu thay đổi model sau khi xem test, cần version experiment mới và test set độc lập khác nếu có thể.

### Bước 7 — Benchmark resource

Đo latency, throughput, memory và artifact size trong môi trường chung. Warmup trước latency measurement và ghi rõ batch size/dtype/runtime.

### Bước 8 — Tổng hợp và phân tích

Tạo raw run table, aggregate table, confidence intervals, paired differences và Pareto frontier. Kiểm tra missing runs, duplicates và unit consistency.

### Bước 9 — Viết kết luận có điều kiện

Nêu:
- Model nào tốt nhất theo primary metric.
- Model nào tốt nhất theo latency/compute constraint.
- Mức độ bất định.
- Trade-off và giới hạn.
- Điều kiện mà kết luận có thể thay đổi.
- Experiment tiếp theo cần thực hiện.

## 14. Checklist trước khi công bố bảng so sánh

### Data protocol
- [ ] Dataset version và manifest đã khóa.
- [ ] Split phù hợp cấu trúc dữ liệu.
- [ ] Không có leakage giữa train/validation/test.
- [ ] Preprocessing và augmentation được ghi rõ.
- [ ] Pretraining data được khai báo.

### Training/tuning budget
- [ ] Chọn rõ fixed-data hay fixed-compute protocol.
- [ ] Ghi epochs, steps, samples, batch size và GPU-hours.
- [ ] Tuning trials/budget tương đương.
- [ ] Early stopping/checkpoint rule giống protocol.
- [ ] Hardware/software/precision được ghi rõ.

### Metrics/statistics
- [ ] Primary metric được định nghĩa trước.
- [ ] Có task metrics phù hợp và subgroup metrics cần thiết.
- [ ] Có params, MACs/FLOPs, memory và latency.
- [ ] Có nhiều seeds hoặc nêu limitation.
- [ ] Báo mean/std và CI phù hợp.
- [ ] Giữ raw run records và failure reasons.

### Reporting
- [ ] Có protocol table và result table.
- [ ] Đơn vị của từng cột rõ ràng.
- [ ] Không trộn số liệu giả lập với kết quả đo.
- [ ] Test chỉ được dùng sau khi khóa model.
- [ ] Kết luận nêu trade-off và deployment constraints.
- [ ] Manifest, code/config và môi trường đủ để tái lập.

## 15. Bài tập tự kiểm tra

### Bài 1 — Chọn budget

CNN hoàn thành 50 epochs trong 2 GPU-hours; Transformer hoàn thành 50 epochs trong 10 GPU-hours. Nếu mục tiêu là so hiệu quả trong ngân sách 4 GPU-hours, nên thiết kế protocol nào? Vì sao không thể chỉ so metric sau 50 epochs?

### Bài 2 — Data leakage

Một dataset ảnh có 5 ảnh từ mỗi bệnh nhân. Nếu random split theo ảnh, điều gì có thể xảy ra? Chọn cách split phù hợp và giải thích.

### Bài 3 — Time-series split

Một chuỗi có timestamps từ tháng 1 đến tháng 12. Mục tiêu là dự báo tháng 10–12. Vì sao random split cửa sổ có thể gây leakage? Đề xuất split đúng.

### Bài 4 — Pretrained fairness

ResNet dùng pretrained ImageNet, ViT train từ scratch. Bảng kết quả cho thấy ResNet tốt hơn. Có thể kết luận ResNet architecture tốt hơn không? Cần tạo các track nào?

### Bài 5 — Tuning budget

Model A có 50 trials, Model B có 5 trials. Cả hai đều báo best validation score. Vì sao so sánh này có bias? Nêu cách kiểm soát.

### Bài 6 — Thống kê qua seeds

Ba runs của Model A có F1 là 0.82, 0.84, 0.83; Model B có 0.84, 0.85, 0.80. Tính mean của mỗi model và nhận xét vì sao chỉ nhìn best seed dễ dẫn tới kết luận sai.

### Bài 7 — Pareto frontier

Model A có F1 0.91, latency 12 ms; Model B có F1 0.90, latency 8 ms; Model C có F1 0.88, latency 15 ms. Model nào bị dominate? Model nào nằm trên frontier?

### Bài 8 — Đọc bảng kết quả

Một báo cáo chỉ có accuracy, parameter count và best seed; không có split manifest, GPU-hours, latency hoặc số lần chạy. Liệt kê ít nhất năm thông tin cần bổ sung trước khi dùng bảng đó để chọn model production.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Dùng fixed-compute track với tối đa 4 GPU-hours cho mỗi kiến trúc, cùng hardware và điều kiện tuning. CNN/Transformer có compute mỗi epoch khác nhau nên 50 epochs không tương ứng cùng chi phí. Có thể bổ sung fixed-data track để trả lời câu hỏi về chất lượng sau cùng lượng dữ liệu.

**Bài 2:** Ảnh của cùng bệnh nhân có thể xuất hiện cả train và test, khiến model nhận diện đặc điểm bệnh nhân thay vì khái quát. Dùng group split theo patient ID.

**Bài 3:** Cửa sổ train có thể chứa timestamps gần hoặc trùng với cửa sổ test; mô hình gián tiếp thấy tương lai. Dùng chronological split, chỉ train trên thời điểm trước validation/test và đánh giá rolling-origin nếu phù hợp.

**Bài 4:** Chưa thể quy khác biệt cho architecture vì initialization và pretraining data khác nhau. Tạo scratch-vs-scratch track và pretrained-vs-pretrained track với nguồn dữ liệu/budget được khai báo.

**Bài 5:** Model A có nhiều cơ hội chọn cấu hình tốt hơn. Giới hạn số trials hoặc tổng tuning GPU-hours, search policy và validation calls tương đương.

**Bài 6:** Model A mean = 0.83; Model B mean = 0.83. Best seed của B cao hơn nhưng độ biến động cũng lớn hơn. Cần báo std/CI và thêm runs nếu quyết định quan trọng.

**Bài 7:** B dominate C vì F1 cao hơn và latency thấp hơn. A và B là hai trade-off; cả hai nằm trên frontier.

**Bài 8:** Có thể bổ sung dataset/split manifest, preprocessing, số seeds, mean/std/CI, training/tuning budget, hardware/precision, latency p50/p95, throughput, peak memory, MACs/FLOPs và checkpoint-selection policy.

</details>

## 16. Tài liệu tham khảo

- [Papers with Code](https://paperswithcode.com/): tham khảo benchmark/task metrics và cách mô tả experimental setup; cần kiểm tra protocol gốc của từng paper.
- [NeurIPS Paper Checklist](https://neurips.cc/public/guides/PaperChecklist): checklist về reproducibility, statistical significance, compute và dataset.
- [PyTorch Reproducibility Notes](https://pytorch.org/docs/stable/notes/randomness.html): randomness và giới hạn reproducibility.
- [scikit-learn Cross-validation](https://scikit-learn.org/stable/modules/cross_validation.html): nguyên tắc split và cross-validation.
- [scikit-learn Model Evaluation](https://scikit-learn.org/stable/modules/model_evaluation.html): metric và evaluation protocol.
- [MLflow Tracking](https://mlflow.org/docs/latest/ml/tracking/): lưu experiment parameters, metrics và artifacts.

## Tổng kết

Một bảng so sánh kiến trúc đáng tin cậy bắt đầu từ protocol, không bắt đầu từ kết quả. Cần khóa dataset/split/preprocessing, định nghĩa rõ training và tuning budgets, tách scratch với pretrained, dùng validation để chọn model và giữ test cho đánh giá cuối.

Không có một budget duy nhất trả lời mọi câu hỏi: fixed data exposure giúp so chất lượng sau cùng lượng dữ liệu, còn fixed compute/time giúp so hiệu quả sử dụng tài nguyên. Bảng kết quả nên báo cả task quality, parameter count, MACs/FLOPs, training cost, memory, latency và throughput, kèm nhiều seeds cùng độ bất định. Khi có nhiều mục tiêu, Pareto frontier giúp nhìn rõ trade-off và chọn kiến trúc phù hợp với deployment constraints thay vì tuyên bố một model tốt nhất trong mọi hoàn cảnh.

