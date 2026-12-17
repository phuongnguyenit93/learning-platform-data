# Viết báo cáo có cấu hình, bằng chứng, giới hạn và hướng thử nghiệm tiếp theo

Trong **AI_DEEP_LEARNING**, một thí nghiệm chỉ có giá trị khi người đọc hiểu câu hỏi được kiểm tra, biết chính xác cấu hình đã chạy, có thể truy ngược bằng chứng và đánh giá được giới hạn của kết luận. Một bảng accuracy hoặc một biểu đồ loss riêng lẻ chưa đủ để giải thích vì sao mô hình đạt kết quả, liệu khác biệt có đáng tin cậy hay không, và bước tiếp theo nên kiểm tra điều gì.

Báo cáo thực nghiệm tốt kết nối bốn lớp thông tin: **cấu hình** mô tả điều đã chạy; **bằng chứng** cho thấy điều gì đã xảy ra; **giới hạn** xác định điều gì chưa thể kết luận; **hướng thử nghiệm tiếp theo** chuyển phát hiện thành câu hỏi có thể kiểm chứng. Cách viết này áp dụng cho so sánh MLP, CNN, Transformer và các mô hình ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị.

Bài học hướng dẫn xây dựng báo cáo có thể tái lập, chọn bằng chứng phù hợp, diễn giải kết quả thận trọng, nêu threats to validity và lập kế hoạch thí nghiệm tiếp theo theo mức ưu tiên.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển mục tiêu nghiên cứu thành câu hỏi, giả thuyết và tiêu chí đánh giá rõ ràng.
2. Ghi lại cấu hình dữ liệu, model, training, runtime, hardware và random seeds.
3. Phân biệt cấu hình dự kiến với cấu hình thực tế đã chạy.
4. Lưu bằng chứng có nguồn gốc và liên kết được với từng kết quả.
5. Trình bày metric, uncertainty, baseline và so sánh theo cặp.
6. Phân biệt observation, interpretation và claim.
7. Nêu giới hạn và threats to validity theo đúng phạm vi ảnh hưởng.
8. Viết kết luận không vượt quá bằng chứng.
9. Đề xuất thử nghiệm tiếp theo có giả thuyết, biến kiểm soát và tiêu chí quyết định.
10. Dùng một template thống nhất để tạo báo cáo dễ review và tái lập.

## 1. Vai trò của báo cáo thực nghiệm

### 1.1. Báo cáo trả lời những câu hỏi nào?

Một báo cáo hoàn chỉnh cần giúp người đọc trả lời:

- **Why:** Vì sao thực hiện thí nghiệm? Vấn đề hoặc quyết định nào cần bằng chứng?
- **What:** Giả thuyết, model, dataset, metric và biến độc lập là gì?
- **How:** Cấu hình thực tế, protocol, môi trường và quy trình chạy ra sao?
- **What happened:** Kết quả quan sát được là gì, bao gồm cả lỗi và run thất bại?
- **How certain:** Mức biến thiên, sai số đo và độ bất định ra sao?
- **So what:** Kết quả có ý nghĩa khoa học hoặc thực tiễn gì?
- **What next:** Điều gì chưa được giải đáp và thử nghiệm nào nên chạy tiếp?

Báo cáo không chỉ là nhật ký chạy lệnh. Nó là một lập luận có bằng chứng, từ câu hỏi ban đầu đến quyết định hoặc kết luận.

### 1.2. Bốn lớp thông tin cốt lõi

| Lớp | Nội dung | Câu hỏi kiểm tra |
|---|---|---|
| Cấu hình | Data, split, model, hyperparameters, code, runtime, hardware, seed | Có thể tái tạo đúng điều kiện chạy không? |
| Bằng chứng | Logs, metrics, predictions, checkpoints, plots, artifacts | Kết quả được hỗ trợ bởi dữ liệu nào? |
| Giới hạn | Sampling, leakage risks, compute budget, external validity, measurement error | Điều gì chưa thể kết luận? |
| Thử nghiệm tiếp theo | Hypothesis, intervention, controls, metrics, decision rule | Thử nghiệm nào giúp giảm bất định quan trọng nhất? |

Nếu thiếu một lớp, báo cáo dễ dẫn đến quyết định sai: thiếu cấu hình thì không tái lập được; thiếu bằng chứng thì không kiểm chứng được; thiếu giới hạn thì kết luận quá mức; thiếu next steps thì khó chuyển kết quả thành tiến bộ tiếp theo.

### 1.3. Đối tượng đọc

Xác định ai sẽ dùng báo cáo:

- **Researcher:** cần protocol, uncertainty, ablation và threats to validity.
- **Engineer:** cần artifact, environment, resource usage, runtime behavior và deployment constraints.
- **Reviewer/lead:** cần câu hỏi, kết quả chính, mức tin cậy, rủi ro và quyết định đề xuất.
- **Người tái lập:** cần dataset version, code/config hashes, exact commands, seeds và artifact locations.

Một báo cáo có thể phục vụ nhiều nhóm, nhưng phần mở đầu nên nêu rõ quyết định mà báo cáo hỗ trợ.

## 2. Xác định câu hỏi và giả thuyết

### 2.1. Câu hỏi có thể kiểm chứng

Câu hỏi cần chỉ ra:

- Đối tượng so sánh hoặc can thiệp.
- Dataset/workload và phạm vi.
- Metric chính.
- Điều kiện thành công hoặc mức khác biệt đáng quan tâm.

Ví dụ chưa đủ cụ thể: “Transformer có tốt hơn CNN không?”

Ví dụ có thể kiểm chứng: “Trên split validation đã khóa của bộ ảnh X ở resolution 224×224, ViT fine-tuning có cải thiện macro F1 so với CNN baseline ít nhất 1 điểm phần trăm, trong khi p95 inference latency không vượt ngưỡng triển khai đã đặt hay không?”

Câu hỏi thứ hai xác định task, data scope, baseline, metric và điều kiện vận hành. Ngưỡng cụ thể phải được xác định từ yêu cầu ứng dụng, không chọn sau khi xem kết quả.

### 2.2. Viết giả thuyết

Một giả thuyết nên có:

- **Mechanism:** vì sao dự kiến có thay đổi?
- **Direction:** metric nào dự kiến tăng/giảm?
- **Scope:** trên nhóm dữ liệu hoặc điều kiện nào?
- **Falsification:** kết quả nào sẽ khiến giả thuyết không được ủng hộ?

Ví dụ:

> Với tập ảnh có đủ dữ liệu huấn luyện và nhiều quan hệ giữa các vùng ảnh, ViT được kỳ vọng cải thiện macro F1 so với CNN baseline nhờ self-attention. Giả thuyết không được ủng hộ nếu chênh lệch nằm trong vùng tương đương đã định nghĩa hoặc ViT chỉ cải thiện chất lượng bằng cách vượt quá latency budget.

Không viết giả thuyết theo kiểu mọi kết quả đều có thể giải thích là thành công. Cần nêu điều kiện có thể bác bỏ.

### 2.3. Primary và secondary outcomes

Chọn một hoặc một số ít **primary metrics** để trả lời câu hỏi chính. Các metric còn lại là secondary hoặc diagnostic.

Ví dụ cho image classification:

- Primary: macro F1 hoặc accuracy tùy class distribution và yêu cầu sản phẩm.
- Secondary: per-class recall, calibration error, robustness.
- Operational: p50/p95 latency, throughput, peak VRAM, model size.
- Diagnostic: training loss, validation loss, confusion matrix, activation statistics.

Nếu báo cáo hàng chục metric mà không xác định metric chính, người đọc khó phân biệt phát hiện chính với kết quả được chọn sau khi quan sát dữ liệu.

## 3. Ghi cấu hình dữ liệu và protocol

### 3.1. Dataset identity

Ghi đầy đủ:

- Tên dataset, version/release hoặc snapshot date.
- Nguồn dữ liệu và quyền sử dụng nếu có liên quan.
- Số sample theo train/validation/test.
- Label schema, class mapping và quy tắc xử lý nhãn thiếu.
- Đơn vị quan sát: ảnh, người, phiên, video, thiết bị, bệnh nhân, tài liệu hoặc sequence.
- Data inclusion/exclusion criteria.
- Hash/manifest của file hoặc danh sách sample IDs nếu phù hợp.

Không chỉ ghi “dùng dataset X”. Một dataset có thể thay đổi theo lần tải, cách lọc, phiên bản nhãn hoặc quy trình làm sạch.

### 3.2. Split và chống leakage

Mô tả:

- Cách tạo split: random, stratified, group, temporal hoặc site-based.
- Seed tạo split.
- Tỷ lệ và số sample thực tế ở mỗi split.
- Quy tắc xử lý duplicate/near-duplicate.
- Những preprocessing statistics được fit từ train set.
- Ràng buộc giữ test set độc lập.

Với dữ liệu có nhóm liên quan, random split có thể đưa các sample từ cùng người, video, bệnh nhân, thiết bị hoặc nguồn vào cả train và test. Group split hoặc temporal split có thể phù hợp hơn tùy mục tiêu dự đoán.

### 3.3. Preprocessing và augmentation

Ghi rõ:

- Input shape, resolution, channel order và dtype.
- Normalization mean/std hoặc vocabulary/tokenizer version.
- Resize, crop, padding, truncation và resampling.
- Missing-value handling.
- Augmentation áp dụng khi train và không áp dụng khi validation/test.
- Thứ tự các bước preprocessing.

Nếu pipeline có nhiều bước, biểu diễn thành bảng hoặc sơ đồ. Không dùng cụm “standard preprocessing” mà không định nghĩa nó trong báo cáo.

### 3.4. Protocol và điều kiện dừng

Ghi:

- Batch size và effective batch size.
- Số epochs/optimizer steps và số sample đã thấy.
- Validation frequency.
- Checkpoint selection rule.
- Early stopping criterion và patience.
- Maximum wall-clock/compute budget.
- Cách xử lý OOM, crash, timeout và failed runs.

Phân biệt **planned protocol** với **actual protocol**. Nếu run thực tế lệch kế hoạch, ghi rõ điều gì đã thay đổi, lý do và thời điểm thay đổi.

## 4. Ghi cấu hình mô hình và huấn luyện

### 4.1. Model specification

Tối thiểu cần có:

- Model family và architecture name.
- Depth, width, hidden dimensions, heads, patch/kernel size nếu áp dụng.
- Số tham số và cách đếm.
- Initialization/pretrained checkpoint.
- Source và version của pretrained weights.
- Output head, loss và label mapping.
- Freeze/unfreeze policy.
- Precision và quantization configuration.

Với model tự thiết kế, ghi đủ thông tin để người khác hiểu topology. Một tên model đơn lẻ không thay thế cấu hình kiến trúc.

### 4.2. Training hyperparameters

| Nhóm | Thông tin cần ghi |
|---|---|
| Optimizer | Tên, momentum/betas, epsilon |
| Learning rate | Initial LR, per-group LR, schedule, warmup |
| Regularization | Weight decay, dropout, label smoothing |
| Gradient | Clipping, accumulation, scaler/AMP |
| Batch | Per-device batch, number of devices, effective batch |
| Loss | Tên loss, reduction, class weights |
| Sampling | Shuffle, sampler, class balancing |
| Checkpoint | Save interval, selection metric, best/last checkpoint |

Nếu hyperparameter khác nhau giữa các kiến trúc, giải thích protocol cho phép điều đó và ngân sách tuning có cân bằng không.

### 4.3. Randomness và reproducibility

Ghi riêng các seed cho:

- Dataset split.
- Model initialization.
- DataLoader/sampler.
- Augmentation.
- Framework random generators nếu có.

Một seed duy nhất không luôn kiểm soát toàn bộ randomness. Ghi thêm deterministic settings và các nguồn nondeterminism đã biết. Nếu chỉ chạy một seed, nói rõ kết quả là một lần chạy, không khái quát thành hiệu năng trung bình.

### 4.4. Code và environment

Ghi:

- Git commit hoặc source revision.
- Config file path/version và hash.
- Python/framework/library versions.
- CUDA/cuDNN/driver versions nếu dùng GPU.
- OS/container image.
- Hardware: CPU, GPU model/count, RAM/VRAM.
- Distributed strategy, world size và communication backend.
- Exact command hoặc entrypoint đã chạy.

Không ghi secret, access token hoặc credential vào report/log. Nếu cần tham chiếu artifact nội bộ, dùng đường dẫn hoặc ID có quyền truy cập phù hợp.

## 5. Bằng chứng và provenance

### 5.1. Bằng chứng nào hỗ trợ một kết quả?

| Claim trong báo cáo | Bằng chứng nên lưu |
|---|---|
| Model đạt metric cụ thể | Evaluation output, prediction file, metric script/version |
| Model được huấn luyện với config xác định | Resolved config, command, training log |
| Checkpoint là model được đánh giá | Checkpoint hash, run ID, checkpoint-selection record |
| Dataset split không đổi | Split manifest, sample IDs, dataset version/hash |
| Latency đạt ngưỡng | Raw timing samples, benchmark protocol, hardware/runtime metadata |
| Model không vượt memory budget | Peak memory logs, monitoring snapshot, batch/input conditions |
| Một thay đổi gây cải thiện | Controlled comparison, baseline/candidate configs, paired results |

Mỗi kết quả chính nên có thể truy ngược đến run ID, config, dataset snapshot, code revision và artifact tương ứng.

### 5.2. Provenance chain

Một chuỗi provenance điển hình:

\[
\text{Dataset snapshot}
\rightarrow
\text{Split manifest}
\rightarrow
\text{Run config}
\rightarrow
\text{Code revision}
\rightarrow
\text{Checkpoint}
\rightarrow
\text{Evaluation}
\rightarrow
\text{Report}.
\]

Nếu một mắt xích không rõ, người review khó xác định kết quả đến từ dữ liệu hoặc model nào. Dùng stable IDs và hashes để liên kết các artifact, tránh chỉ dựa vào tên file dễ bị ghi đè.

### 5.3. Raw data và derived results

Phân biệt:

- **Raw evidence:** logs, raw predictions, timing samples, hardware counters.
- **Derived evidence:** aggregate metrics, confidence intervals, plots, tables.
- **Interpretation:** giải thích ý nghĩa của kết quả.
- **Decision:** hành động được đề xuất dựa trên bằng chứng.

Giữ script tạo derived results và version của metric implementation. Nếu thay metric script, ghi version mới và chạy lại các artifact cần thiết.

### 5.4. Manifest ví dụ

Một manifest có thể lưu metadata liên kết các thành phần:

```yaml
run_id: exp-vision-2026-014
task: image-classification
dataset:
  name: image-set-x
  version: snapshot-2026-05
  split_manifest: artifacts/splits/split-v3.json
model:
  name: cnn-baseline
  checkpoint: artifacts/checkpoints/best.pt
  checkpoint_sha256: "<sha256>"
code:
  revision: "<git-commit>"
  config: configs/cnn-baseline.yaml
  config_sha256: "<sha256>"
environment:
  python: "<version>"
  framework: "<version>"
  accelerator: "<hardware-and-driver>"
evaluation:
  script: tools/evaluate.py
  script_revision: "<git-commit>"
  predictions: artifacts/eval/predictions.parquet
  metrics: artifacts/eval/metrics.json
```

Các giá trị trong ngoặc nhọn là placeholder cần thay bằng dữ liệu thực. Không điền hash hoặc version phỏng đoán. Manifest cần phản ánh artifact thực tế đã được tạo.

## 6. Thiết kế bằng chứng định lượng

### 6.1. Metrics phải có định nghĩa

Với mỗi metric, ghi:

- Tên và định nghĩa toán học/implementation.
- Đơn vị và chiều tối ưu (cao hơn hay thấp hơn tốt hơn).
- Aggregation: micro, macro, weighted, per-sample hoặc per-class.
- Threshold, averaging và tie-breaking nếu liên quan.
- Split dùng để tính metric.
- Version của evaluation code.

Ví dụ “F1 = 0,91” chưa đủ nếu không rõ macro hay micro, class nào được tính và threshold nào được dùng.

### 6.2. Baseline và delta

Báo cả baseline và candidate, không chỉ candidate. Chênh lệch tuyệt đối và tương đối là hai cách nhìn khác nhau:

\[
\Delta_{\mathrm{abs}}=M_{\mathrm{candidate}}-M_{\mathrm{baseline}}.
\]

\[
\Delta_{\mathrm{rel}}=
\frac{M_{\mathrm{candidate}}-M_{\mathrm{baseline}}}
{|M_{\mathrm{baseline}}|}\times100\%.
\]

Cần chú ý metric càng thấp càng tốt như error rate hoặc latency: dấu dương có thể biểu thị xấu đi. Luôn ghi hướng cải thiện hoặc dùng cột delta có định nghĩa rõ.

Nếu baseline bằng 0 hoặc rất gần 0, relative delta không xác định hoặc trở nên thiếu ổn định; khi đó báo absolute delta và chọn cách chuẩn hóa khác có ý nghĩa với metric, thay vì chia cho một mẫu số gần 0.

### 6.3. Uncertainty và nhiều seeds

Nếu có nhiều run độc lập, báo mean và standard deviation:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i,
\qquad
s=\sqrt{\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2}.
\]

Mean ± standard deviation mô tả trung tâm và độ phân tán giữa các runs; nó không tự động là confidence interval của mean.

Khi cần interval cho metric trên test samples, có thể dùng bootstrap phù hợp với đơn vị lấy mẫu. Nếu dữ liệu có group structure, bootstrap theo group thay vì coi mọi sample độc lập. Với so sánh hai model trên cùng sample, paired bootstrap trên cặp prediction thường giữ được tương quan tốt hơn bootstrap độc lập.

### 6.4. Statistical significance và practical significance

Một p-value nhỏ không cho biết cải thiện có đủ lớn để quan trọng trong thực tế. Ngược lại, p-value lớn không chứng minh hai model tương đương.

Báo cáo nên kết hợp:

- Effect size hoặc chênh lệch metric.
- Confidence interval/uncertainty.
- Ngưỡng practical significance đã định nghĩa trước.
- Chi phí compute, latency, memory và operational constraints.
- Tác động theo subgroup hoặc class nếu phù hợp.

Nếu mục tiêu là chứng minh tương đương, cần thiết kế equivalence/non-inferiority analysis với margin được xác định trước; không thể suy ra tương đương chỉ vì không tìm thấy khác biệt có ý nghĩa thống kê.

### 6.5. Nhiều phép so sánh

Khi thử nhiều architectures, datasets, seeds, metrics hoặc hyperparameters, xác suất tìm thấy một kết quả tốt tình cờ tăng lên. Ghi số lượng thử nghiệm, phân biệt exploratory với confirmatory analyses và cân nhắc multiple-comparison correction khi cần.

Không chọn metric hoặc subgroup sau khi xem kết quả rồi trình bày như giả thuyết đã xác định từ đầu.

## 7. Trình bày bảng, biểu đồ và ví dụ kết quả

### 7.1. Bảng kết quả chính

Một bảng nên cho phép đọc nhanh baseline, candidate, chênh lệch và uncertainty:

| Model | Regime | Primary metric | Delta vs baseline | p95 latency | Peak memory | Seeds |
|---|---|---:|---:|---:|---:|---:|
| Baseline | From scratch | Giá trị đo | — | Giá trị đo | Giá trị đo | n |
| Candidate A | From scratch | Giá trị đo | Giá trị đo | Giá trị đo | Giá trị đo | n |
| Candidate B | Pretrained | Giá trị đo | Giá trị đo | Giá trị đo | Giá trị đo | n |

Đây là schema minh họa; thay mọi ô bằng số đo thực và ghi đơn vị, split, precision, batch size cùng hardware. Nếu training regimes khác nhau, không gộp chúng mà không nêu rõ.

### 7.2. Biểu đồ phù hợp với câu hỏi

| Câu hỏi | Hình phù hợp |
|---|---|
| Loss/metric thay đổi theo training | Learning curves |
| Model nào trade-off quality/latency tốt | Pareto scatter plot |
| Lỗi tập trung ở class nào | Confusion matrix |
| Metric biến thiên theo seed | Dot/box plot kèm summary |
| Sai số thay đổi theo input size | Line plot theo shape/sequence length |
| Calibration có tốt không | Reliability diagram |
| Model sai ở đâu | Qualitative examples có sample IDs và prediction |

Mỗi hình cần title, axes, units, split, legend và chú thích về aggregation. Không cắt trục hoặc chọn scale khiến khác biệt nhỏ trông như khác biệt rất lớn mà không giải thích.

### 7.3. Ví dụ diễn giải với số liệu giả định

Giả sử một báo cáo minh họa có bảng:

| Model | Macro F1 | p95 latency |
|---|---:|---:|
| Baseline CNN | 0,880 | 18 ms |
| Candidate ViT | 0,892 | 27 ms |

**Đây là số liệu giả định để minh họa cách viết, không phải kết quả đo của một dự án.**

Một diễn giải đúng mức có thể là:

> Trong cấu hình và validation split được mô tả, Candidate ViT có macro F1 cao hơn baseline 0,012 điểm tuyệt đối. p95 latency cũng cao hơn 9 ms. Kết quả gợi ý một trade-off giữa chất lượng phân loại và độ trễ; chưa đủ để kết luận candidate phù hợp production nếu chưa đối chiếu latency SLO, uncertainty qua seeds và hiệu năng trên test set độc lập.

Cách diễn giải này nêu observation, delta và trade-off, đồng thời không biến một kết quả validation giả định thành tuyên bố tổng quát.

### 7.4. Qualitative evidence

Với ảnh, audio, text hoặc graph, một số ví dụ prediction giúp hiểu lỗi nhưng không đại diện toàn bộ dataset. Mỗi ví dụ nên có:

- Sample ID hoặc nguồn truy xuất.
- Ground truth.
- Prediction và confidence/score.
- Model/checkpoint version.
- Lý do chọn ví dụ: random sample, failure case, boundary case hay subgroup.
- Chính sách ẩn thông tin nhạy cảm nếu dữ liệu có yếu tố nhận dạng.

Không chỉ chọn các ví dụ thành công. Báo cáo nên có cả trường hợp lỗi điển hình và trường hợp model mới cải thiện hoặc suy giảm.

## 8. Phân biệt observation, interpretation và claim

Đây là một trong những kỹ năng quan trọng nhất khi viết báo cáo.

### 8.1. Observation — điều quan sát được

Observation là mô tả dữ liệu trực tiếp:

- “Candidate có macro F1 0,892 trên validation split.”
- “p95 latency tăng từ 18 ms lên 27 ms trong benchmark batch 1.”
- “Ba trong năm seeds của candidate có metric thấp hơn median baseline.”

Observation không nên chứa giải thích nguyên nhân nếu nguyên nhân chưa được kiểm tra.

### 8.2. Interpretation — cách giải thích

Interpretation đưa ra cơ chế có thể giải thích observation:

- “Tăng patch resolution có thể làm self-attention tốn bộ nhớ hơn.”
- “Chênh lệch giữa seeds gợi ý training variance đáng kể.”
- “Latency tăng có thể liên quan đến số token hoặc kernel/runtime configuration.”

Dùng từ “có thể”, “phù hợp với”, “gợi ý” khi chưa có thí nghiệm cô lập nguyên nhân.

### 8.3. Claim — kết luận được hỗ trợ

Claim phải nằm trong phạm vi thiết kế và bằng chứng:

- Claim hợp lý: “Trên validation split và cấu hình đã nêu, candidate đạt macro F1 cao hơn baseline trong lần đánh giá này.”
- Claim quá mức: “ViT luôn tốt hơn CNN cho mọi bài toán ảnh.”

Muốn claim rộng hơn cần nhiều dataset, domain, protocol và external validation. Một thí nghiệm đơn lẻ thường chỉ hỗ trợ kết luận có điều kiện.

### 8.4. Bảng kiểm tra mức độ khẳng định

| Cách viết | Mức bằng chứng cần có |
|---|---|
| “Quan sát thấy…” | Raw result và metric definition |
| “Kết quả gợi ý…” | Observation cộng lập luận hợp lý |
| “Can thiệp X làm thay đổi Y trong điều kiện Z” | Controlled comparison, controls và uncertainty |
| “X tốt hơn Y nói chung” | Nhiều bối cảnh đại diện, replication và external validity |
| “X tương đương Y” | Equivalence design và predefined margin |

Không dùng từ “chứng minh” cho một kết quả chỉ mang tính tương quan hoặc một lần chạy không có đối chứng.

## 9. Viết phần giới hạn và threats to validity

### 9.1. Internal validity

Internal validity hỏi liệu thay đổi được quan sát có thực sự do biến đang nghiên cứu hay bị nhiễu bởi yếu tố khác.

Các nguy cơ:

- Learning rate hoặc tuning budget không cân bằng.
- Dataset split khác nhau.
- Preprocessing hoặc augmentation khác.
- Checkpoint selection không thống nhất.
- Hardware contention hoặc runtime versions khác.
- Thay nhiều yếu tố trong cùng một ablation.

Cách báo cáo: nêu nguy cơ cụ thể, mức ảnh hưởng có thể có và kiểm soát đã thực hiện.

### 9.2. External validity

External validity hỏi liệu kết quả có áp dụng được ngoài điều kiện thí nghiệm không.

Ví dụ giới hạn:

- Chỉ dùng một dataset hoặc một domain.
- Dữ liệu thu thập từ một camera/site.
- Chỉ thử một resolution hoặc sequence length.
- Chỉ đánh giá trên một GPU/runtime.
- Không có dữ liệu ngoài phân phối hoặc thời gian thực.

Không cần tuyên bố kết quả vô giá trị vì phạm vi hẹp. Chỉ cần xác định phạm vi mà kết luận có thể áp dụng và phạm vi cần kiểm tra thêm.

### 9.3. Construct validity

Construct validity hỏi metric có đo đúng khái niệm mà nghiên cứu quan tâm không.

Ví dụ:

- Accuracy có thể che giấu recall thấp ở lớp hiếm.
- Offline F1 có thể không phản ánh chi phí sai dự đoán trong sản phẩm.
- FLOPs không phải latency thực tế.
- Average latency không thể hiện tail latency.
- Similarity score không luôn phản ánh chất lượng semantic.

Chọn metric phù hợp với quyết định thực tế và bổ sung metric chẩn đoán.

### 9.4. Statistical conclusion validity

Các nguy cơ thường gặp:

- Sample size nhỏ.
- Quá ít seeds.
- Biến thiên lớn giữa runs.
- Nhiều phép so sánh mà không điều chỉnh.
- Pseudoreplication: coi các sample phụ thuộc là quan sát độc lập.
- Chỉ báo best run hoặc chỉ báo kết quả thuận lợi.

Nêu rõ đơn vị thống kê, số runs, cách tính interval và giới hạn power. Không gọi standard deviation qua seeds là confidence interval của test metric.

### 9.5. Operational validity

Với hệ thống triển khai, kiểm tra thêm:

- Cold start và model loading.
- Throughput khi concurrency tăng.
- p95/p99 latency.
- Peak RAM/VRAM và memory fragmentation.
- Error/timeout/OOM rate.
- Domain drift, monitoring và fallback behavior.

Kết quả offline tốt không tự bảo đảm service ổn định khi production load thay đổi.

### 9.6. Cách viết giới hạn hữu ích

Một mục giới hạn tốt không chỉ nói “cần thêm dữ liệu”. Hãy nêu:

1. **Giới hạn cụ thể:** chỉ một dataset, một seed hoặc một hardware.
2. **Hệ quả:** điều gì có thể bị ảnh hưởng.
3. **Phạm vi kết luận:** claim nào vẫn được hỗ trợ.
4. **Cách giảm bất định:** dataset, control hoặc test nào nên thêm.

Ví dụ:

> Thí nghiệm chỉ dùng một validation split và ba seeds, nên chưa ước lượng chắc chắn biến thiên theo nguồn dữ liệu. Kết luận hiện tại chỉ áp dụng cho split và pipeline này. Bước tiếp theo là lặp lại trên group split độc lập và tăng số seeds trước khi quyết định triển khai.

## 10. Từ giới hạn đến hướng thử nghiệm tiếp theo

### 10.1. Mỗi thử nghiệm tiếp theo phải có câu hỏi

Không viết “thử thêm model khác” như một kế hoạch hoàn chỉnh. Một đề xuất có thể thực hiện cần:

- Câu hỏi chưa được giải đáp.
- Giả thuyết và cơ chế dự kiến.
- Can thiệp/biến độc lập.
- Những biến phải giữ cố định.
- Dataset/split và số lần lặp.
- Primary/secondary metrics.
- Compute/time budget.
- Decision rule: kết quả nào dẫn đến hành động nào?

### 10.2. Ưu tiên theo giá trị thông tin

Có thể xếp hạng thử nghiệm theo:

- **Impact:** nếu giả thuyết đúng, quyết định hoặc chất lượng thay đổi bao nhiêu?
- **Uncertainty:** mức chưa biết hiện tại lớn đến đâu?
- **Cost:** cần bao nhiêu GPU-hours, dữ liệu, công sức và thời gian?
- **Risk:** có rủi ro leakage, operational impact hoặc khó tái lập không?
- **Decision relevance:** kết quả có giúp chọn một phương án cụ thể không?

Một thử nghiệm đắt tiền nhưng không đổi quyết định có thể có ưu tiên thấp hơn một ablation nhỏ giúp xác định nguyên nhân chính.

### 10.3. Ma trận ưu tiên ví dụ

| Phát hiện/giới hạn | Câu hỏi tiếp theo | Thiết kế | Tiêu chí quyết định |
|---|---|---|---|
| Chênh lệch giữa seeds lớn | Kết quả có ổn định không? | Tăng số seeds, giữ split/config | Interval và effect size ổn định hơn |
| Candidate tăng F1 nhưng chậm | Trade-off có đáp ứng SLO không? | Benchmark cùng hardware, batch và concurrency | Quality đạt ngưỡng, p95 trong budget |
| Chỉ có một dataset | Kết quả có tổng quát không? | Thử dataset/site độc lập | Hướng hiệu ứng và quality không suy giảm ngoài mức cho phép |
| Một class có recall thấp | Lỗi do dữ liệu hay model? | Error analysis, kiểm tra label và subgroup | Xác định được nguồn lỗi và cải thiện recall |
| ViT tốn VRAM | Có thể giảm memory mà giữ quality? | Patch size/precision/batch ablation | Memory giảm, quality trong degradation margin |
| Kết quả nhạy với preprocessing | Pipeline nào tạo khác biệt? | Preprocessing ablation, giữ model/data cố định | Xác định bước tác động rõ nhất |

### 10.4. Không thử quá nhiều thay đổi cùng lúc

Nếu thay kiến trúc, optimizer, augmentation và dataset size đồng thời, kết quả không chỉ ra yếu tố nào tạo thay đổi. Dùng one-factor-at-a-time cho chẩn đoán ban đầu hoặc factorial design khi muốn ước lượng cả main effects và interactions.

### 10.5. Phân biệt replication, extension và exploration

- **Replication:** chạy lại cùng protocol để kiểm tra độ ổn định.
- **Extension:** mở rộng sang dataset, domain, metric hoặc điều kiện mới.
- **Exploration:** tìm giả thuyết mới từ pattern hoặc failure cases.

Ghi loại thử nghiệm trong kế hoạch. Replication giúp xác minh độ tin cậy; extension kiểm tra phạm vi; exploration tạo hướng mới nhưng thường cần confirmatory run sau đó.

## 11. Kết nối kết quả với quyết định

### 11.1. Decision statement

Kết luận thực nghiệm nên gắn với quyết định:

- Giữ baseline vì candidate chưa cải thiện đủ hoặc vượt resource budget.
- Chọn candidate cho pilot vì đạt quality threshold và đáp ứng latency target.
- Chưa quyết định vì uncertainty lớn hoặc external validity chưa được kiểm tra.
- Chạy thêm ablation vì nguyên nhân cải thiện chưa được cô lập.

Một quyết định có thể hợp lý ngay cả khi chưa biết mọi cơ chế, miễn là rủi ro và giới hạn được nêu rõ.

### 11.2. Decision log

Ghi lại:

- Ngày và run IDs được xem xét.
- Metric/threshold dùng để quyết định.
- Artifact/checkpoint đã chọn.
- Lý do chọn hoặc không chọn.
- Giới hạn còn mở.
- Người/nhóm chịu trách nhiệm cho bước tiếp theo nếu cần.

Decision log giúp người khác hiểu vì sao một model được chọn và tránh lặp lại các thử nghiệm đã có câu trả lời.

### 11.3. Kết quả âm tính cũng có giá trị

Nếu candidate không cải thiện, báo cáo vẫn có giá trị khi protocol đáng tin cậy. Nêu rõ:

- Không thấy cải thiện trên metric nào.
- Khoảng bất định có loại trừ mức cải thiện đáng quan tâm không.
- Candidate có cải thiện một metric phụ nhưng làm xấu metric khác không.
- Thí nghiệm có đủ power/compute để kiểm tra giả thuyết không.

Không đổi câu hỏi sau khi xem kết quả để biến thí nghiệm thất bại thành thành công.

## 12. Template báo cáo thực nghiệm

Template sau có thể sao chép và điền cho một thí nghiệm. Xóa hoặc đánh dấu “không áp dụng” ở mục không liên quan; không để placeholder như thể là số liệu thực.

```markdown
# Experiment report: <short title>

## 1. Executive summary
- Decision/question:
- Main finding:
- Confidence/uncertainty:
- Recommendation:
- Key limitation:

## 2. Research question and hypothesis
- Research question:
- Hypothesis and expected direction:
- Primary metric and practical threshold:
- Secondary/diagnostic metrics:
- Falsification condition:

## 3. Dataset and protocol
- Dataset name/version/snapshot:
- Source and inclusion/exclusion rules:
- Train/validation/test counts:
- Split method, seed and manifest:
- Preprocessing/augmentation:
- Leakage controls:
- Evaluation protocol:

## 4. Model and training configuration
- Architecture/model version:
- Checkpoint/pretraining source:
- Loss and optimizer:
- Learning rate/schedule:
- Batch/effective batch:
- Epochs/steps and stopping rule:
- Precision:
- Random seeds:
- Hyperparameter search budget:

## 5. Software and hardware
- Git commit:
- Config path/hash:
- Python/framework/runtime versions:
- OS/container:
- CPU/GPU/RAM/VRAM:
- Driver/CUDA/cuDNN:
- Exact command/run IDs:

## 6. Evidence and artifacts
- Training logs:
- Checkpoints and hashes:
- Raw predictions:
- Evaluation script/version:
- Metrics output:
- Plots:
- Failed runs/exclusions and reasons:

## 7. Results
| Model | Primary metric | Delta | Uncertainty | Latency | Memory |
|---|---:|---:|---:|---:|---:|
| Baseline | | | | | |
| Candidate | | | | | |

- Primary result:
- Secondary results:
- Per-class/subgroup results:
- Error analysis:
- Resource/performance results:

## 8. Interpretation
- Direct observations:
- Plausible explanations:
- Alternative explanations:
- Claims supported by evidence:

## 9. Limitations and validity threats
- Internal validity:
- External validity:
- Construct validity:
- Statistical conclusion validity:
- Operational validity:

## 10. Decision
- Decision:
- Rationale:
- Conditions/thresholds:
- Remaining risks:

## 11. Next experiments
| Priority | Question/hypothesis | Intervention and controls | Metric/decision rule | Cost |
|---|---|---|---|---|
| P0 | | | | |
| P1 | | | | |
| P2 | | | | |

## 12. Reproducibility checklist
- [ ] Dataset/split can be identified.
- [ ] Model/checkpoint and code revision are recorded.
- [ ] Actual resolved configuration is attached.
- [ ] Environment and hardware are recorded.
- [ ] Seeds and run IDs are recorded.
- [ ] Evaluation code and metric definitions are versioned.
- [ ] Raw evidence and derived artifacts are linked.
- [ ] Failed runs and deviations are disclosed.
- [ ] Claims match the scope of evidence.
```

Template là cấu trúc tối thiểu có thể điều chỉnh theo quy mô dự án. Với báo cáo ngắn, có thể đưa executive summary và decision lên đầu, còn cấu hình, evidence manifest và chi tiết thống kê đặt trong phụ lục.

## 13. Ví dụ rút gọn: từ kết quả đến thử nghiệm tiếp theo

Giả sử nhóm so sánh hai mô hình phân loại ảnh. Các số sau chỉ là **ví dụ giả định**, dùng để minh họa cách lập luận:

| Metric | CNN baseline | ViT candidate |
|---|---:|---:|
| Macro F1 | 0,880 | 0,892 |
| p95 latency | 18 ms | 27 ms |
| Peak VRAM | 2,1 GiB | 3,4 GiB |
| Seeds | 5 | 5 |

Cách viết report:

**Observation:** ViT candidate có macro F1 cao hơn 0,012 điểm tuyệt đối; p95 latency cao hơn 9 ms và peak VRAM cao hơn 1,3 GiB trong điều kiện benchmark giả định.

**Interpretation:** Kết quả cho thấy candidate có trade-off giữa chất lượng và tài nguyên. Chưa thể quy nguyên nhân cải thiện cho self-attention nếu recipe, pretraining hoặc tuning budget không tương đương.

**Limitations:** Ví dụ chưa có confidence interval, chưa kiểm tra test set độc lập, chưa đánh giá domain shift và chưa xác định latency SLO của ứng dụng. Các số giả định không đại diện hiệu năng thực tế.

**Next experiment P0:** chạy lại baseline và candidate trên cùng locked split với protocol và tuning budget đã định nghĩa, dùng paired seeds; báo macro F1 difference cùng interval và p95 latency trên hardware triển khai.

**Next experiment P1:** ablation riêng về pretrained initialization, giữ architecture và fine-tuning recipe được kiểm soát để ước lượng đóng góp của pretraining.

**Decision:** chưa chọn model production cho đến khi candidate đáp ứng quality threshold và latency/VRAM budget trên workload đại diện.

Ví dụ minh họa cho thấy một báo cáo tốt không cần phóng đại kết quả. Nó chỉ ra điều đã đo, điều có thể giải thích, điều chưa biết và phép thử có khả năng giải quyết bất định.

## 14. Những lỗi thường gặp khi viết báo cáo

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ báo metric tốt nhất | Che giấu baseline, variance và trade-off | Báo baseline, candidate, delta và uncertainty |
| Ghi cấu hình dự kiến thay cho cấu hình thực tế | Không tái lập được run | Lưu resolved config và deviations |
| Thiếu dataset version/split | Không biết metric thuộc dữ liệu nào | Ghi snapshot, manifest và split method |
| Không lưu checkpoint identity | Không truy ngược được model được đánh giá | Lưu run ID, checkpoint hash |
| Chỉ lưu plot | Không thể kiểm tra lại số liệu | Giữ raw metrics/predictions và plotting script |
| Gọi std là confidence interval | Diễn giải sai uncertainty | Ghi rõ đơn vị và phương pháp tính |
| Chỉ báo p-value | Bỏ qua effect size và ý nghĩa thực tế | Báo delta, interval và practical threshold |
| Chọn metric sau khi xem kết quả | Tăng nguy cơ selective reporting | Định nghĩa primary metric trước |
| Không báo failed runs | Tạo ấn tượng kết quả ổn định giả | Ghi số run, failure và exclusion reason |
| Viết nguyên nhân như sự thật | Claim vượt quá bằng chứng | Tách observation khỏi interpretation |
| Nêu limitation chung chung | Không giúp người đọc đánh giá phạm vi | Nêu giới hạn, hệ quả và cách giảm rủi ro |
| Next step không có tiêu chí quyết định | Tốn compute mà không giải đáp câu hỏi | Ghi hypothesis, controls, metric và decision rule |
| So sánh nhiều thay đổi đồng thời | Không biết yếu tố nào tạo hiệu ứng | Cô lập biến hoặc dùng factorial design |
| Để placeholder trong bản phát hành | Người đọc nhầm dữ liệu chưa có thành kết quả | Điền số liệu hoặc đánh dấu chưa đo rõ ràng |

## 15. Quy trình tạo và review báo cáo

1. **Chốt câu hỏi:** xác định quyết định cần hỗ trợ, giả thuyết và primary metric.
2. **Đóng băng protocol:** dataset/split, preprocessing, model, training config và stopping rule.
3. **Lưu resolved configuration:** ghi giá trị thực tế, seed, code revision và environment.
4. **Chạy thí nghiệm:** lưu logs, checkpoints, run IDs, failures và deviations.
5. **Đánh giá:** dùng evaluation script đã version, test split độc lập và metric definitions rõ.
6. **Tạo evidence bundle:** raw predictions, metrics, plots, hashes và manifests.
7. **Phân tích uncertainty:** seeds, paired comparison, confidence intervals và practical significance.
8. **Viết observations:** mô tả số đo trước khi giải thích nguyên nhân.
9. **Đánh giá limitations:** internal, external, construct, statistical và operational validity.
10. **Đưa ra decision:** nêu claim trong phạm vi evidence và các ngưỡng đã định nghĩa.
11. **Lập next experiments:** xếp ưu tiên theo impact, uncertainty, cost và decision relevance.
12. **Review và archive:** kiểm tra traceability, placeholders, claims, artifact access và report version.

### 15.1. Checklist review trước khi phát hành

- [ ] Câu hỏi và primary metric được nêu rõ.
- [ ] Dataset, split, preprocessing và sample counts được ghi.
- [ ] Cấu hình thực tế khác cấu hình dự kiến được giải thích.
- [ ] Model, checkpoint, code revision và environment có thể truy vết.
- [ ] Baseline và candidate dùng protocol so sánh có thể diễn giải.
- [ ] Metric có định nghĩa, đơn vị và chiều tối ưu.
- [ ] Uncertainty và failed runs được báo đúng.
- [ ] Bảng/hình có caption, axes, units và split.
- [ ] Observation, interpretation và claim được tách bạch.
- [ ] Limitations chỉ rõ hệ quả đối với kết luận.
- [ ] Next experiments có hypothesis, controls, metrics và decision rule.
- [ ] Không còn số liệu giả định hoặc placeholder chưa được đánh dấu.

## 16. Bài tập tự luyện

**Câu 1 — Cấu trúc.** Nêu bốn lớp thông tin cốt lõi của một báo cáo thực nghiệm và vai trò của từng lớp.

**Câu 2 — Câu hỏi nghiên cứu.** Viết lại câu hỏi “Transformer tốt hơn CNN không?” thành câu hỏi có task, dataset scope, metric và một điều kiện vận hành.

**Câu 3 — Provenance.** Liệt kê các artifact cần liên kết để truy ngược một metric đến checkpoint và dữ liệu đã dùng.

**Câu 4 — Metric.** Vì sao báo “F1 = 0,91” mà không ghi macro/micro, split và threshold là chưa đủ?

**Câu 5 — Uncertainty.** Phân biệt standard deviation qua nhiều seeds với confidence interval của mean.

**Câu 6 — Claim.** Cho observation “candidate có validation F1 cao hơn baseline 0,01”. Viết một interpretation thận trọng và một claim có phạm vi phù hợp.

**Câu 7 — Validity.** Một thí nghiệm chỉ dùng ảnh từ một camera. Đây là giới hạn thuộc loại nào và ảnh hưởng đến kết luận ra sao?

**Câu 8 — Next experiment.** Candidate có quality tốt hơn nhưng p95 latency vượt budget. Đề xuất một thử nghiệm tiếp theo có giả thuyết, biến kiểm soát, metric và decision rule.

**Câu 9 — Reporting bias.** Vì sao phải ghi failed runs và số lượng hyperparameter trials?

**Câu 10 — Review.** Nêu ít nhất năm mục trong checklist cần kiểm tra trước khi phát hành báo cáo.

### Đáp án tự đối chiếu

1. Cấu hình để tái lập; bằng chứng để kiểm chứng; giới hạn để xác định phạm vi kết luận; next experiments để giảm bất định và định hướng hành động.
2. Ví dụ: “Trên validation split theo nhóm của dataset ảnh X, ViT fine-tuning có tăng macro F1 ít nhất mức thực tiễn đã định nghĩa so với CNN baseline, đồng thời p95 latency batch 1 không vượt budget trên GPU triển khai hay không?”
3. Dataset snapshot, split manifest, resolved config, code revision, run ID, checkpoint hash, evaluation script/version, raw predictions và metrics output.
4. F1 phụ thuộc cách averaging, label set, threshold và split. Thiếu định nghĩa thì không thể tái lập hoặc so sánh.
5. Standard deviation mô tả độ phân tán giữa các runs/seeds; confidence interval ước lượng khoảng bất định của một tham số theo phương pháp lấy mẫu cụ thể.
6. Interpretation: “Kết quả gợi ý candidate có thể cải thiện phân loại trên split này; cần kiểm tra variance và leakage.” Claim: “Trong validation split và protocol đã nêu, candidate có F1 cao hơn baseline 0,01 ở lần đánh giá này.”
7. External validity; chưa biết kết quả có áp dụng cho camera/site khác hay không. Cần đánh giá trên nguồn độc lập.
8. Ví dụ: thử precision hoặc input resolution khác, giữ checkpoint/data split và serving hardware cố định; đo macro F1, p95 latency, VRAM; chấp nhận nếu quality vẫn trong degradation margin và p95 đạt budget.
9. Failed runs và trial count cho biết mức độ ổn định, ngân sách tìm kiếm và nguy cơ selective reporting/multiple comparisons.
10. Dataset/split, resolved config, checkpoint/code hashes, environment, metric definitions, uncertainty, failed runs, limitations, next steps và artifact links.

## Ghi nhớ

- Báo cáo thực nghiệm là lập luận có thể kiểm chứng, không chỉ là bảng metric.
- Cấu hình phải mô tả điều thực sự đã chạy, bao gồm data, model, training, code, environment và hardware.
- Bằng chứng cần có provenance từ dataset/split đến run, checkpoint và evaluation.
- Báo baseline, candidate, delta, uncertainty, resource cost và metric definitions.
- Phân biệt standard deviation, confidence interval, statistical significance và practical significance.
- Tách observation, interpretation và claim; không suy diễn nguyên nhân từ tương quan đơn lẻ.
- Limitations cần nêu cụ thể hệ quả và phạm vi kết luận còn được hỗ trợ.
- Next experiments cần hypothesis, intervention, controls, metrics, budget và decision rule.
- Ghi cả failed runs, deviations và số lượng tuning trials.
- Review traceability và scope of claims trước khi phát hành.

Một báo cáo có cấu hình rõ, bằng chứng truy vết được, giới hạn trung thực và thử nghiệm tiếp theo có tiêu chí sẽ giúp nhóm **AI_DEEP_LEARNING** chuyển kết quả mô hình thành quyết định đáng tin cậy. Giá trị của báo cáo không nằm ở việc mô hình nào có con số cao nhất, mà ở việc người đọc hiểu con số đó được tạo ra như thế nào, có thể tin đến mức nào và cần kiểm tra điều gì tiếp theo.
