# Thiết kế vòng phản hồi dữ liệu và tiêu chí huấn luyện lại

## 1. Vì sao mô hình triển khai cần vòng phản hồi dữ liệu?

Sau khi một mô hình được đưa vào sử dụng, môi trường thực tế không đứng yên. Người dùng thay đổi hành vi, thiết bị thu thập được thay mới, điều kiện ánh sáng/âm thanh thay đổi, sản phẩm hoặc quy trình vận hành cập nhật, và các lớp dữ liệu hiếm có thể xuất hiện thường xuyên hơn. Một mô hình từng đạt kết quả tốt trên test set có thể dần dự đoán kém khi phân phối dữ liệu hoặc quan hệ giữa input và target thay đổi.

**Vòng phản hồi dữ liệu (data feedback loop)** là quy trình thu thập thông tin từ hệ thống đang vận hành, kết hợp với nhãn thật hoặc đánh giá của con người, phân tích lỗi, cập nhật tập dữ liệu và quyết định có cần huấn luyện lại hay không. Vòng lặp có trách nhiệm phải theo dõi cả chất lượng mô hình lẫn chất lượng dữ liệu, tránh biến mọi thay đổi thống kê thành một lần retrain không cần thiết.

Một hệ thống triển khai tốt không chỉ ghi lại prediction. Nó cần biết prediction được tạo bởi model version nào, input đã qua preprocessing nào, nhãn phản hồi đến từ đâu, nhãn có đáng tin cậy không, và thay đổi nào được phép đưa vào training set tiếp theo.

Trong chương **Triển khai suy luận** của module **AI_DEEP_LEARNING**, bài học này tập trung vào thiết kế vòng phản hồi dữ liệu và tiêu chí huấn luyện lại. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Drift là tín hiệu để điều tra, không phải lệnh tự động retrain. Chỉ đưa dữ liệu vào training khi nguồn gốc, nhãn và quyền sử dụng được xác minh; chỉ phát hành model mới khi candidate vượt qua các quality gates trên dữ liệu độc lập.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Thiết kế closed-loop feedback workflow từ inference logs đến model release.
- Phân biệt data drift, covariate shift, label shift, concept drift và performance degradation.
- Xác định những signals cần giám sát khi chưa có labels và khi labels đến trễ.
- Thiết kế feedback collection có kiểm soát selection bias và label noise.
- Xây dựng data quality gates, lineage và versioning.
- Định nghĩa trigger, retraining criteria và điều kiện không nên retrain.
- Phân biệt retraining, recalibration, threshold adjustment và sửa pipeline.
- Thiết kế temporal/group splits để đánh giá candidate công bằng.
- Triển khai champion-challenger, canary, rollback và post-release monitoring.
- Xây dựng ví dụ logging/monitoring và quyết định retraining bằng Python.

## 2. Vòng phản hồi dữ liệu end-to-end

### 2.1. Các giai đoạn

Một vòng feedback có thể chia thành chín giai đoạn:

1. **Inference:** nhận input, chạy model và tạo output.
2. **Event logging:** ghi model/version, prediction, confidence, timestamp và metadata được phép.
3. **Feedback acquisition:** nhận nhãn thật, human review, outcome nghiệp vụ hoặc delayed labels.
4. **Data validation:** kiểm tra schema, duplicate, label validity, provenance và privacy rules.
5. **Error/drift analysis:** đo performance, slice metrics, input drift và label distribution.
6. **Data curation:** chọn dữ liệu đại diện, sửa nhãn, loại mẫu lỗi và tạo dataset version.
7. **Training/evaluation:** huấn luyện candidate, so sánh với champion và kiểm tra quality gates.
8. **Release:** shadow/canary rollout, promote hoặc rollback.
9. **Post-release monitoring:** tiếp tục đo chất lượng, drift, latency và feedback để mở vòng mới.

### 2.2. Sơ đồ vòng lặp

```mermaid
flowchart TD
    A[Inference service] --> B[Versioned prediction events]
    B --> C[Feedback and ground-truth collection]
    C --> D[Label and data quality gates]
    D --> E[Drift and error analysis]
    E --> F[Curated dataset version]
    F --> G[Train candidate model]
    G --> H[Offline evaluation and release gates]
    H -->|Pass| I[Shadow / canary / promote]
    H -->|Fail| J[Reject candidate and investigate]
    I --> K[Production monitoring]
    K --> B
    J --> E
```

Vòng lặp có thể dừng ở bước điều tra nếu không có đủ bằng chứng để thay đổi model. Một feedback event không nhất thiết phải trở thành training example.

### 2.3. Phân biệt ba luồng dữ liệu

- **Prediction telemetry:** thông tin mô hình đã dự đoán gì, confidence bao nhiêu, version nào và điều kiện request.
- **Ground-truth feedback:** nhãn hoặc outcome được xác nhận sau inference.
- **Training data:** tập mẫu đã qua validation, curation, deduplication và policy checks, được version hóa để huấn luyện.

Không nên tự động đưa toàn bộ production logs vào training data. Prediction có thể sai; user feedback có thể nhiễu; một số request không có quyền lưu trữ hoặc tái sử dụng.

## 3. Phân biệt drift và suy giảm chất lượng

### 3.1. Data drift

Data drift là thay đổi trong phân phối input:

\[
P_{\mathrm{new}}(X)\ne P_{\mathrm{reference}}(X).
\]

Ví dụ: ảnh từ camera mới có màu sắc/độ phân giải khác; microphone mới thay đổi phổ âm; văn bản có vocabulary mới; sensor có scale mới; graph có degree distribution khác.

Data drift có thể xảy ra mà performance không giảm nếu model vẫn robust với thay đổi đó. Ngược lại, performance có thể giảm do lỗi nhãn hoặc pipeline dù input distribution không thay đổi đáng kể.

### 3.2. Covariate shift

Covariate shift là trường hợp phân phối input đổi nhưng quan hệ target có điều kiện được giả định ổn định:

\[
P_{\mathrm{new}}(X)\ne P_{\mathrm{reference}}(X),
\qquad
P_{\mathrm{new}}(Y\mid X)\approx P_{\mathrm{reference}}(Y\mid X).
\]

Giả định này cần được kiểm tra trong domain cụ thể; không thể kết luận chỉ từ feature histograms.

### 3.3. Label shift

Label shift mô tả thay đổi prior của nhãn:

\[
P_{\mathrm{new}}(Y)\ne P_{\mathrm{reference}}(Y),
\]

trong khi một số formulation giả định \(P(X\mid Y)\) ổn định. Ví dụ, tỷ lệ sự kiện bất thường tăng theo mùa. Label shift có thể ảnh hưởng precision, calibration và decision thresholds dù conditional class patterns tương đối ổn định.

### 3.4. Concept drift

Concept drift là thay đổi quan hệ giữa input và target:

\[
P_{\mathrm{new}}(Y\mid X)\ne P_{\mathrm{reference}}(Y\mid X).
\]

Ví dụ, định nghĩa lỗi nghiệp vụ thay đổi; hành vi người dùng phản ứng với chính hệ thống gợi ý; quy trình y tế hoặc sản xuất thay đổi cách outcome được ghi nhận. Concept drift thường cần labels/outcomes để xác nhận.

### 3.5. Performance degradation

Performance degradation là chất lượng đo được giảm trên dữ liệu có ground truth phù hợp. Ví dụ accuracy/recall giảm, false alarm tăng, forecast error tăng hoặc calibration xấu đi.

Đây là tín hiệu trực tiếp hơn để quyết định retraining, nhưng cần xem xét label delay, sample representativeness, metric uncertainty và thay đổi quy trình gán nhãn.

### 3.6. Pipeline drift và data quality incidents

Input schema, decoder, tokenizer, feature ordering, timezone, normalization hoặc graph construction có thể thay đổi ngoài ý muốn. Đây là pipeline/data quality incident. Retraining trên dữ liệu đã xử lý sai có thể làm vấn đề nặng hơn; cần sửa pipeline và đánh giá lại trước.

## 4. Giám sát khi chưa có ground-truth labels

### 4.1. Input distribution signals

Khi labels chưa đến, có thể theo dõi:

- Missing rate, invalid rate, decode failures và schema violations.
- Feature statistics: mean, variance, quantiles, ranges và category frequencies.
- Input length, resolution, duration, graph size và sparsity.
- Embedding distributions hoặc distance đến reference distribution.
- Tỷ lệ unknown/new categories và out-of-range values.
- Tần suất từng source/device/site/time bucket.

Các chỉ số này cho biết input thay đổi hoặc pipeline có vấn đề, nhưng không trực tiếp đo correctness.

### 4.2. Prediction behavior signals

Theo dõi:

- Predicted class distribution.
- Confidence distribution và entropy.
- Tỷ lệ low-confidence/abstain.
- Top-k margin.
- Output ranges, invalid outputs và constraint violations.
- Tỷ lệ prediction bị human reviewer override khi có review.

Prediction distribution có thể đổi do input shift, threshold change, model version change hoặc traffic mix change. Luôn gắn telemetry với model version và request cohort.

### 4.3. Drift metrics

Một số phương pháp so sánh phân phối:

- Population Stability Index (PSI).
- Kolmogorov–Smirnov statistic cho biến liên tục.
- Chi-square hoặc frequency distance cho categorical features.
- Wasserstein distance.
- Jensen–Shannon divergence.
- Embedding-based two-sample tests.

Không có một ngưỡng drift phổ quát cho mọi feature và dataset. Chọn metric phù hợp loại dữ liệu, sample size và tác động thực tế; hiệu chỉnh ngưỡng bằng historical baseline và false alarm rate.

### 4.4. Reference window

Reference distribution có thể là training data, validation data hoặc một cửa sổ production ổn định đã được xác nhận. Cần ghi rõ reference version và thời gian. Nếu reference đã lỗi thời, drift alert có thể mất ý nghĩa; nếu cập nhật reference quá thường xuyên, drift thực sự có thể bị che khuất.

### 4.5. Cảnh báo không nhãn

Một drift alert nên tạo investigation ticket hoặc tăng sampling/review, không tự động kích hoạt training. Trước khi quyết định, kiểm tra traffic mix, upstream schema/preprocessing, tính hợp lệ của input, prediction risk và lượng labels/outcomes đủ đại diện để xác nhận performance.

## 5. Thu thập ground truth và feedback

### 5.1. Nguồn ground truth

Ground truth có thể đến từ human annotation/review, outcome nghiệp vụ phát sinh sau một khoảng thời gian, kết quả kiểm tra chất lượng hoặc thiết bị độc lập, event labels được xác minh bởi quy trình domain, hay user feedback sau khi có bước xác nhận.

Nguồn nào cũng cần định nghĩa nhãn, thời điểm, độ tin cậy và điều kiện sử dụng.

### 5.2. Delayed labels

Nhiều task không có nhãn ngay tại inference. Ví dụ fraud outcome cần thời gian xác minh; forecast cần đợi horizon kết thúc; sự kiện âm thanh cần annotator; graph link prediction cần quan sát edge tương lai.

Mỗi event nên có prediction_time, label_time, label_status và label_source. Khi đánh giá, chỉ so prediction với labels đã trưởng thành (matured labels) theo một horizon được định nghĩa, tránh coi mẫu chưa có outcome là negative.

### 5.3. Selection bias

Nếu chỉ lấy nhãn cho prediction confidence thấp hoặc chỉ review những case bị người dùng khiếu nại, tập feedback sẽ không đại diện cho toàn bộ traffic. Model có thể có lỗi tự tin cao nhưng không bao giờ được review.

Kết hợp:

- Random audit sample từ toàn traffic.
- Targeted review cho high-risk/uncertain cases.
- Slice-based sampling cho domain/class hiếm.
- Review các trường hợp model và human bất đồng.
- Theo dõi xác suất một mẫu được chọn để review.

Khi cần ước lượng performance population từ sample có sampling bias, cân nhắc weighting theo sampling probabilities và ghi rõ giả định.

### 5.4. Human-in-the-loop và chất lượng nhãn

Annotation guideline phải có định nghĩa class, ví dụ biên, cách xử lý ambiguous cases và quy tắc escalation. Với mẫu quan trọng, có thể dùng nhiều annotators và adjudication. Theo dõi inter-annotator agreement, disagreement rate và label revision rate.

Không dùng model prediction làm ground truth để đánh giá chính model đó. Pseudo-labels có thể hữu ích cho semi-supervised training nhưng cần confidence filters, teacher/student protocol và tập đánh giá có labels độc lập.

### 5.5. Feedback không đồng nghĩa quyền tái sử dụng

User feedback hoặc production data chỉ được lưu và dùng lại khi đáp ứng policy, consent, retention và access-control áp dụng. Minimize fields, pseudonymize identifiers khi phù hợp, đặt retention period và hỗ trợ deletion theo quy trình. Không đưa secrets hoặc dữ liệu cá nhân không cần thiết vào model logs.

## 6. Thiết kế event schema và data lineage

### 6.1. Prediction event schema

Một event tối thiểu có thể gồm:

| Field | Mục đích |
| --- | --- |
| event_id | ID duy nhất của prediction event |
| sample_ref | Reference an toàn để nối với input/label |
| prediction_time | Thời điểm inference |
| model_version | Model artifact/version |
| pipeline_version | Preprocess/postprocess version |
| input_schema_version | Input contract version |
| prediction | Output hoặc class IDs cần thiết |
| confidence/score | Confidence hoặc score liên quan |
| cohort metadata | Source, device, region/time bucket nếu được phép |
| feedback_status | Pending, labeled, rejected, expired |

Không nhất thiết lưu raw input hoặc toàn bộ logits cho mọi request. Chọn telemetry tối thiểu đủ phục vụ monitoring/debugging, cân nhắc storage cost và privacy.

### 6.2. Label event schema

Label event nên chứa event_id, label, label_time, label_source, annotator/reviewer role hoặc process ID đã được pseudonymize, label_schema_version, adjudication_status và quality_status.

### 6.3. Join và deduplication

Join labels với predictions bằng stable event/sample references, không chỉ dựa trên timestamp gần đúng. Deduplicate retry requests, repeated events và duplicated source records. Xác định rõ một sample có thể có nhiều labels/version hay chỉ một adjudicated label.

### 6.4. Lineage

Mỗi training dataset version cần truy xuất được nguồn dữ liệu và ingestion batch; label schema/version và label quality process; filtering, deduplication và transformation code version; sampling strategy và sampling weights; thời gian cutoff và split assignment; model version đã tạo prediction nếu dùng feedback/pseudo-label.

Lineage cho phép tái tạo dataset và điều tra regression sau retraining.

## 7. Data quality gates trước khi huấn luyện lại

### 7.1. Schema và integrity

Kiểm tra required fields, dtype, units, valid ranges, file readability, encoding, shape và modality-specific constraints. Reject hoặc quarantine records không hợp lệ; không âm thầm coercion khiến ý nghĩa dữ liệu thay đổi.

### 7.2. Label quality

Đo missing labels, disagreement, adjudication rate, revision rate và class consistency. Những nhóm có label quality thấp cần được review hoặc loại khỏi supervised training cho đến khi được xử lý.

### 7.3. Duplicate và leakage

Tìm exact duplicates và near duplicates. Split theo subject, session, device, source hoặc time khi các mẫu có phụ thuộc. Tránh cùng một recording/image sequence hoặc cùng entity xuất hiện cả train và test nếu mục tiêu là generalization sang unseen groups.

### 7.4. Coverage và representativeness

So sánh dataset candidate với target population theo class, domain, input attributes và time windows. Dữ liệu mới không nên chỉ tập trung vào những trường hợp dễ review hoặc confidence thấp.

### 7.5. Data acceptance checklist

- [ ] Nguồn và quyền sử dụng được xác nhận.
- [ ] Schema/encoding/units hợp lệ.
- [ ] Labels được xác minh theo guideline hiện hành.
- [ ] Duplicates và leakage đã được kiểm tra.
- [ ] Slice coverage và sampling bias được mô tả.
- [ ] Dataset version và lineage được lưu.
- [ ] Train/validation/test splits phù hợp thời gian và group.

## 8. Phân tích performance và drift theo slice

### 8.1. Metrics phải phù hợp task

Classification: accuracy, macro/micro F1, precision, recall, AUROC/PR-AUC và calibration. Detection/segmentation: mAP, IoU, per-class recall và false alarms. Regression/forecasting: MAE, RMSE, MAPE/sMAPE khi phù hợp, metrics theo horizon. Audio: WER, event F1, false alarm/miss rate. Graph: node/edge/graph metrics theo split và topology.

### 8.2. Slice metrics

Đo performance theo class, domain, device, site, time, input quality, sequence length, graph degree hoặc task-specific cohorts. Báo numerator/denominator, support và confidence intervals; một aggregate score có thể che giấu slice quan trọng.

### 8.3. Performance baseline

So sánh với champion model hiện đang phục vụ; historical performance trong cùng cohort/season; baseline đơn giản hoặc business rule; human/annotation reference khi có thể; operating threshold/cost đã được chấp nhận.

Không so metric từ cohorts hoặc label maturity khác nhau mà không giải thích.

### 8.4. Statistical uncertainty

Metric trên ít mẫu có variance lớn. Có thể dùng bootstrap hoặc confidence intervals; nếu samples phụ thuộc theo subject/session/site/time, resample theo group. Khi kiểm tra nhiều slices, kiểm soát multiple comparisons hoặc xác nhận trên cohort độc lập.

### 8.5. Calibration và decision quality

Nếu downstream system dùng confidence để tự động quyết định, theo dõi ECE/reliability, Brier/NLL và selective risk/coverage. Một thay đổi base rate có thể làm precision và calibration thay đổi dù accuracy tổng thể tương đối ổn định.

## 9. Tiêu chí kích hoạt điều tra và retraining

### 9.1. Tách trigger khỏi quyết định

Trigger là tín hiệu khiến nhóm mở investigation. Retraining criterion là điều kiện đủ để đầu tư tạo candidate model. Release gate là điều kiện để candidate được phép thay champion. Ba bước này không nên bị gộp thành một threshold duy nhất.

### 9.2. Nhóm trigger

**Performance trigger:** metric chính giảm dưới service-level target hoặc giảm đáng kể so với champion trên đủ mẫu có nhãn.

**Slice trigger:** một cohort quan trọng có recall/error/calibration vượt giới hạn đã định.

**Drift trigger:** input/prediction distribution thay đổi vượt control limits đã hiệu chỉnh; cần xác minh bằng labels hoặc risk review.

**Data/pipeline trigger:** schema, tokenizer, decoder, sensor, feature pipeline hoặc label policy thay đổi.

**Business trigger:** cost of errors, product policy, class taxonomy hoặc operational workflow thay đổi.

**Scheduled review:** đánh giá định kỳ để kiểm tra model/data freshness, ngay cả khi không có alert.

### 9.3. Retraining criteria phải định lượng

Một policy nên chỉ rõ primary metric và ngưỡng chấp nhận; mức suy giảm tối thiểu so với baseline/champion; minimum labeled sample count và label maturity; slice nào là critical và guardrail threshold tương ứng; confidence interval hoặc statistical test rule; drift window/reference và alert persistence; compute/data budget và cadence review; người/nhóm phê duyệt candidate.

Không có một ngưỡng như PSI > 0,2 hay accuracy giảm 2% phù hợp cho mọi hệ thống. Ngưỡng phải được hiệu chỉnh theo historical variance, business cost, sample size và risk tolerance.

### 9.4. Ví dụ policy minh họa

Một service classification có thể đặt policy giả định:

- Mở investigation khi recall của critical class trên labeled rolling window thấp hơn target đã duyệt trong hai cửa sổ liên tiếp.
- Chỉ xem xét retraining khi có ít nhất một số lượng mẫu đã matured và được adjudicate theo guideline.
- Candidate phải cải thiện primary metric hoặc khôi phục performance gap có ý nghĩa trên temporal holdout.
- Candidate không được làm critical-slice recall giảm quá guardrail và phải đạt latency/memory budget.
- Drift alert không có labels chỉ tăng sampling/review; không tự động promote model.

Các điều kiện này là ví dụ về cấu trúc policy; con số cụ thể phải do chủ hệ thống xác định từ dữ liệu vận hành.

### 9.5. Khi nào không nên retrain?

- Drift alert nhưng chưa có bằng chứng performance giảm.
- Input schema/preprocessing bị lỗi và chưa được sửa.
- Nhãn chưa đủ trưởng thành hoặc có disagreement lớn.
- Feedback sample bị selection bias nghiêm trọng.
- Candidate chỉ cải thiện training/validation nhưng không cải thiện temporal/group holdout.
- Chưa biết regression có ảnh hưởng critical slices hay không.
- Vấn đề thực ra cần sửa threshold, calibration, postprocessing hoặc service code.

## 10. Chọn hành động: sửa pipeline, recalibrate hay retrain?

| Dấu hiệu | Hành động ưu tiên | Vì sao |
| --- | --- | --- |
| Decode/channel order/tokenizer sai | Sửa pipeline và chạy parity tests | Input bị biến đổi sai |
| Confidence lệch nhưng ranking/accuracy ổn | Xem xét recalibration | Có thể chỉ cần sửa xác suất |
| Base rate thay đổi, costs đổi | Re-evaluate thresholds/cost policy | Decision boundary có thể cần cập nhật |
| Coverage thiếu ở domain/class mới | Thu thập và curate dữ liệu, rồi đánh giá retraining | Model chưa học đủ điều kiện mới |
| Concept/performance drift đã xác nhận | Tạo candidate retraining | Quan hệ input-target đã thay đổi |
| Label schema thay đổi | Version schema, relabel/migrate rồi train/evaluate | Target semantics thay đổi |
| Latency/throughput không đạt | Optimize serving/runtime | Retraining không trực tiếp giải quyết runtime bottleneck |

Một số trường hợp cần nhiều hành động kết hợp. Ví dụ thay tokenizer có thể yêu cầu cập nhật preprocessing và retraining; thay threshold có thể cần recalibration và decision-policy review.

## 11. Thiết kế retraining pipeline

### 11.1. Dataset snapshot

Chốt một immutable dataset snapshot với thời điểm cutoff. Tách records có labels đã matured, ghi source/label version và không để dữ liệu đến sau cutoff rò vào historical evaluation.

### 11.2. Split theo deployment objective

Nếu mục tiêu là dự đoán tương lai, dùng chronological split. Nếu cần generalize sang users/sites/devices mới, dùng group split. Có thể cần cả temporal và group holdouts để kiểm tra hai dạng generalization.

### 11.3. Training recipe

Ghi model architecture/version và initialization; training dataset version; loss, optimizer, scheduler, batch size và seeds; preprocessing/augmentation; training duration, early stopping và checkpoint selection; hardware/runtime versions.

Không thay nhiều thành phần cùng lúc nếu mục tiêu là hiểu nguyên nhân cải thiện. Dùng ablations khi data, architecture, loss hoặc sampling strategy thay đổi.

### 11.4. Candidate evaluation

Candidate cần được so với champion trên cùng evaluation sets và cùng metric definitions. Báo aggregate, critical slices, calibration, robustness, latency, memory và operational cost.

### 11.5. Release gates

Candidate chỉ được promote khi data/label quality gates pass; primary metric đạt target hoặc cải thiện có ý nghĩa; critical slice guardrails pass; không có regression không chấp nhận được trên historical/temporal/group holdouts; runtime latency, throughput, memory và compatibility đạt yêu cầu; model card/manifest, lineage và rollback version đầy đủ.

## 12. Triển khai champion-challenger và rollback

### 12.1. Champion và challenger

Champion là model đang phục vụ; challenger là candidate được đánh giá song song. Có thể chạy challenger ở shadow mode trên cùng requests để so output mà không ảnh hưởng người dùng. Shadow results không thay thế labels thật nếu không có feedback source.

### 12.2. Canary rollout

Phát hành candidate cho một phần traffic hoặc một cohort giới hạn. Theo dõi error rates, latency, resource usage, output distributions và user/business outcomes. Chỉ tăng traffic khi guardrails pass trong cửa sổ đủ đại diện.

### 12.3. Rollback criteria

Rollback nếu error/critical slice vượt hard limit; schema/compatibility failures hoặc invalid outputs tăng; latency/memory vượt service budget; business outcome hoặc safety guardrail xấu đi; có lỗi artifact, preprocessing hoặc label mapping.

Rollback cần quay lại toàn bộ model bundle và preprocessing/postprocessing configuration tương ứng, không chỉ weights.

### 12.4. Không dùng feedback của candidate để tự xác nhận candidate

Nếu human reviewers biết model version hoặc prediction, đánh giá có thể bị ảnh hưởng. Dùng blinded review hoặc adjudication protocol khi phù hợp; lưu model version nhưng kiểm soát thông tin hiển thị cho annotator theo mục tiêu đánh giá.

## 13. Monitoring sau retraining

### 13.1. Technical health

Theo dõi latency p50/p95/p99, throughput, error rate, timeout, CPU/GPU memory, utilization, queue length và artifact load failures.

### 13.2. Data health

Theo dõi schema violations, missingness, feature ranges, decode failures, new categories, input distribution và feedback coverage.

### 13.3. Model behavior

Theo dõi prediction distribution, confidence, abstention, class rates, calibration khi labels đến, performance theo slices và human override rates.

### 13.4. Retraining outcome

Sau promote, so sánh champion cũ và model mới trên cohort tương ứng. Ghi rõ ngày promote, traffic share, model version, trigger ban đầu và metric thay đổi. Giữ historical dashboard để phát hiện regression chậm.

## 14. Ví dụ theo modality

### 14.1. Ảnh

Camera mới làm resolution/color distribution thay đổi. Theo dõi input dimensions, color statistics, blur/brightness và prediction rates theo camera. Lấy random audit images cùng targeted samples từ camera mới; xác minh labels, so AP/recall theo camera và object size. Nếu preprocessing decode sai, sửa pipeline; nếu domain gap đã xác nhận, curate ảnh mới và train candidate.

### 14.2. Âm thanh

Microphone mới làm noise profile và frequency response thay đổi. Theo dõi sample rate, clipping, SNR proxy, duration và event prediction distribution. Thu thập recordings có consent, annotate theo event guideline và đo WER/event F1/false alarms theo device/SNR. Kiểm tra resampling/feature extraction trước khi thay encoder.

### 14.3. Văn bản

Vocabulary hoặc intent distribution thay đổi theo mùa/sản phẩm. Theo dõi tokenizer unknown/subword rates, sequence length, language mix và predicted intent distribution. Lấy random sample và uncertainty sample để review; kiểm tra taxonomy/label definitions trước khi mở rộng training set. Nếu tokenizer revision đổi, version hóa assets và đánh giá lại toàn pipeline.

### 14.4. Chuỗi thời gian

Sensor drift hoặc regime change có thể làm forecast error tăng. Theo dõi missingness, ranges, sampling intervals, residuals theo horizon và prediction interval coverage. Đợi actual values đủ horizon trước khi tính metrics; dùng rolling-origin evaluation và giữ temporal holdout. Không dùng future observations để tạo features tại prediction time.

### 14.5. Đồ thị

Graph topology thay đổi khi nodes/edges mới xuất hiện. Theo dõi node/edge counts, degree distribution, new relation types, feature missingness và performance theo degree/relation. Xác định graph snapshot/time cutoff, tránh edge leakage từ tương lai và đánh giá trên temporal graph split trước khi retrain.

## 15. Python: ghi prediction events và feedback

### 15.1. Ghi event tối thiểu

Ví dụ sau tạo record cho một prediction. Trong production, event ID nên được sinh ở request layer; metadata phải được lọc theo privacy policy.

```python
from datetime import datetime, timezone
from uuid import uuid4


def make_prediction_event(
    sample_ref,
    model_version,
    pipeline_version,
    prediction,
    confidence,
    cohort,
):
    return {
        "event_id": str(uuid4()),
        "sample_ref": sample_ref,
        "prediction_time": datetime.now(timezone.utc).isoformat(),
        "model_version": model_version,
        "pipeline_version": pipeline_version,
        "prediction": prediction,
        "confidence": float(confidence),
        "cohort": cohort,
        "feedback_status": "pending",
    }
```

Không ghi raw input hoặc identifiers nhạy cảm vào event nếu không cần. sample_ref phải là reference được kiểm soát và có thể truy xuất theo quyền.

### 15.2. Nối feedback với prediction

```python
def attach_ground_truth(prediction_event, label_event):
    if prediction_event["event_id"] != label_event["event_id"]:
        raise ValueError("Prediction/label event ID mismatch")
    if label_event["label_status"] != "adjudicated":
        raise ValueError("Label is not ready for evaluation")

    return {
        **prediction_event,
        "y_true": label_event["label"],
        "label_time": label_event["label_time"],
        "label_source": label_event["label_source"],
        "label_schema_version": label_event["label_schema_version"],
        "feedback_status": "labeled",
    }
```

Ví dụ giả định label event đã qua adjudication. Production pipeline cần validate schema, deduplicate event IDs, kiểm tra label maturity và lưu immutable lineage.

## 16. Python: tính performance theo rolling window

### 16.1. Error rate theo cohort

```python
import pandas as pd


def performance_by_cohort(labeled_events, cohort_column):
    frame = pd.DataFrame(labeled_events)
    required = {
        "y_true", "prediction", "model_version", cohort_column
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    if frame.empty:
        raise ValueError("No matured labeled events")

    frame["error"] = frame["y_true"] != frame["prediction"]
    report = (
        frame.groupby(["model_version", cohort_column], dropna=False)
        .agg(
            samples=("error", "size"),
            errors=("error", "sum"),
            error_rate=("error", "mean"),
        )
        .reset_index()
    )
    return report
```

Chỉ đưa vào labeled_events những labels đã matured và được xác minh. Với multi-class tasks, có thể mở rộng thành per-class precision/recall/F1; với regression/forecasting, thay correctness bằng residual metrics theo horizon.

### 16.2. Đánh giá rolling windows

```python
def rolling_error_report(
    labeled_events,
    time_column="label_time",
    window="7D",
):
    frame = pd.DataFrame(labeled_events).copy()
    frame[time_column] = pd.to_datetime(
        frame[time_column], utc=True
    )
    frame["error"] = frame["y_true"] != frame["prediction"]

    frame = frame.sort_values(time_column).set_index(time_column)
    report = (
        frame["error"]
        .resample(window)
        .agg(["count", "sum", "mean"])
        .rename(columns={
            "count": "samples",
            "sum": "errors",
            "mean": "error_rate",
        })
    )
    return report
```

Rolling report cần có minimum sample count và maturity cutoff. Không so sánh cửa sổ mới có ít labels với cửa sổ cũ đã có đủ labels; label delay có thể tạo vẻ ngoài performance thay đổi.

## 17. Python: policy đánh giá trigger

### 17.1. Trigger chỉ mở investigation

```python
def should_investigate(
    current_metric,
    baseline_metric,
    min_samples,
    observed_samples,
    max_allowed_drop,
    drift_alert=False,
):
    # An unlabeled drift alert can open an investigation by itself.
    if drift_alert:
        return True
    if observed_samples < min_samples:
        return False

    performance_drop = baseline_metric - current_metric
    return performance_drop >= max_allowed_drop
```

Hàm này chỉ minh họa logic tạo investigation signal. Trong hệ thống thật, cần confidence intervals, metric direction, slice criticality, persistence qua nhiều windows và kiểm soát false alarms.

### 17.2. Candidate release gate

```python
def candidate_passes_gates(
    candidate_primary,
    champion_primary,
    candidate_critical_slice,
    minimum_primary,
    minimum_critical_slice,
    candidate_latency_ms,
    max_latency_ms,
):
    return (
        candidate_primary >= minimum_primary
        and candidate_critical_slice >= minimum_critical_slice
        and candidate_primary >= champion_primary
        and candidate_latency_ms <= max_latency_ms
    )
```

Đây là gate minh họa cho metric có chiều cao hơn là tốt hơn. Với error/loss/latency, phải đảo chiều hoặc dùng comparator phù hợp. Production gate nên thêm statistical uncertainty, data quality status, calibration/robustness và các guardrails liên quan.

## 18. Những sai lầm thường gặp

### 18.1. Retrain mỗi khi thấy drift

Drift không đồng nghĩa model sai. Retrain thiếu kiểm soát có thể overfit vào noise hoặc feedback sample không đại diện. Xác minh performance và business impact trước.

### 18.2. Chỉ thu thập low-confidence samples

Selection bias bỏ sót lỗi tự tin cao. Kết hợp random audit và targeted sampling; theo dõi sampling probability.

### 18.3. Dùng prediction làm label

Pseudo-labels có thể khuếch đại lỗi của model cũ. Tách chúng khỏi ground truth, lưu provenance và đánh giá trên labels độc lập.

### 18.4. Bỏ qua label delay

Mẫu chưa có outcome không phải negative. Dùng matured-label windows và ghi label_time.

### 18.5. Gộp mọi cohorts

Metric aggregate có thể che giấu domain/class/device degradation. Báo critical slices, support và uncertainty.

### 18.6. Data leakage qua thời gian hoặc entity

Random split có thể đưa cùng subject, recording hoặc future information vào train và test. Chọn temporal/group split phù hợp deployment objective.

### 18.7. Retrain nhưng không version hóa dữ liệu

Không có dataset snapshot và lineage thì khó tái tạo model hoặc giải thích regression. Mỗi candidate phải tham chiếu dataset/config/code versions.

### 18.8. Promote chỉ vì offline score cao

Offline score không kiểm tra đầy đủ serving compatibility, latency, user outcomes hoặc distribution trong live traffic. Dùng shadow/canary và rollback.

### 18.9. Không phân biệt sửa model với sửa service

Preprocessing bug, label mapping sai hoặc threshold không phù hợp có thể được giải quyết bằng sửa pipeline/policy. Retraining không nên là phản xạ đầu tiên.

## 19. Bài tập tự kiểm tra

Các dữ kiện sau là tình huống luyện tập, không phải benchmark.

### Bài 1 — Drift và performance

Feature distribution thay đổi đáng kể trong tuần này, nhưng 2.000 matured labels cho thấy primary metric vẫn ổn định. Hành động nào phù hợp? Vì sao không tự động retrain?

### Bài 2 — Delayed labels

Forecast model dự đoán horizon 24 giờ. Sau 6 giờ đã có một phần actual values. Có nên tính full-horizon error cho toàn bộ predictions không? Nêu cách chọn matured cohort.

### Bài 3 — Selection bias

Chỉ những prediction confidence dưới 0,5 mới được human review. Vì sao estimate error rate từ feedback đó có thể sai? Đề xuất sampling strategy.

### Bài 4 — Concept drift

Quy tắc xác định “fraud” thay đổi do policy mới. Cần làm gì với label schema, historical labels và retraining evaluation?

### Bài 5 — Pipeline incident

Sau deploy, ảnh được decode thành BGR thay vì RGB. Drift alert tăng và accuracy giảm. Tại sao cần sửa pipeline trước khi retrain?

### Bài 6 — Retraining criteria

Một slice critical có recall giảm nhưng chỉ có 12 labels đã adjudicate. Cần thêm điều kiện gì trước khi quyết định retrain?

### Bài 7 — Candidate gate

Candidate tăng macro-F1 nhưng giảm recall của critical class và latency vượt budget. Có nên promote? Hãy áp dụng guardrail reasoning.

### Bài 8 — Rollback

Model weights mới hoạt động tốt nhưng config tokenizer bị phát hành sai version. Cần rollback thành phần nào và vì sao?

### Đáp án và hướng tự đối chiếu

**Bài 1.** Mở investigation để hiểu drift và theo dõi thêm; chưa cần retrain vì labeled performance ổn định trên sample đủ lớn. Kiểm tra slice-level changes và tiếp tục random audit.

**Bài 2.** Không. Chỉ tính full-horizon error cho predictions đã đủ 24 giờ và actual values được xác nhận. Các mẫu chưa matured phải ở trạng thái pending; có thể đánh giá partial horizons riêng nếu metric được định nghĩa.

**Bài 3.** Feedback chỉ đại diện vùng confidence thấp, không phản ánh toàn traffic và bỏ sót high-confidence errors. Kết hợp random audit toàn traffic, targeted review và slice sampling; lưu sampling probabilities.

**Bài 4.** Version hóa label schema, xác định mapping/migration hoặc relabel historical examples theo policy mới, giữ lineage và đánh giá candidate trên labels cùng semantics với deployment mới.

**Bài 5.** BGR/RGB mismatch làm input sai so với training contract. Retraining trên dữ liệu đã decode sai có thể học sai phân phối; sửa decoder, chạy parity tests và đánh giá lại trước.

**Bài 6.** Cần minimum sample count, confidence interval/uncertainty, kiểm tra label quality và xác nhận slice đại diện qua thêm windows hoặc cohort độc lập. Mười hai mẫu có thể cho estimate rất nhiễu.

**Bài 7.** Không promote. Critical recall là guardrail không đạt và latency vượt budget; macro-F1 tăng không bù được vi phạm điều kiện bắt buộc.

**Bài 8.** Rollback toàn bundle tương thích: model artifact, tokenizer/preprocessing config, label/schema assets và postprocessing liên quan. Weights đơn lẻ không xác định đúng input representation.

## 20. Checklist vòng phản hồi và huấn luyện lại

### Inference telemetry

- [ ] Ghi event ID, timestamp, model/pipeline version và output cần thiết.
- [ ] Thu metadata cohort tối thiểu theo privacy policy.
- [ ] Có trạng thái pending/labeled/rejected/expired.
- [ ] Không log raw inputs/secrets nếu không cần.

### Feedback và labels

- [ ] Có nguồn label, label time, schema version và quality status.
- [ ] Xử lý delayed/matured labels đúng horizon.
- [ ] Kết hợp random audit với targeted review.
- [ ] Theo dõi selection bias, annotator disagreement và adjudication.
- [ ] Không nhầm pseudo-labels với ground truth.

### Monitoring và trigger

- [ ] Theo dõi data quality, input drift và prediction behavior.
- [ ] Đánh giá performance khi labels đã đủ matured.
- [ ] Báo primary metrics và critical slices cùng support/uncertainty.
- [ ] Tách investigation trigger, retraining criterion và release gate.
- [ ] Ngưỡng được hiệu chỉnh theo historical variance và business cost.

### Dataset và candidate

- [ ] Curate labels/data và kiểm tra schema, duplicates, leakage, representativeness.
- [ ] Version hóa dataset snapshot, transformations và lineage.
- [ ] Dùng temporal/group splits phù hợp deployment objective.
- [ ] So candidate với champion trên cùng evaluation protocol.
- [ ] Kiểm tra primary metric, slice guardrails, calibration và runtime budget.

### Release và hậu kiểm

- [ ] Chạy shadow/canary trước khi promote khi phù hợp.
- [ ] Theo dõi technical health, data health và model behavior.
- [ ] Có rollback criteria và giữ version bundle trước đó.
- [ ] Ghi trigger, dataset/model versions và kết quả sau release.
- [ ] Tiếp tục feedback loop sau khi promote.

**Ghi nhớ:** Vòng phản hồi dữ liệu nối prediction telemetry với ground truth đã xác minh, data curation, retraining và monitoring sau phát hành. Data drift, label shift và concept drift là các hiện tượng khác nhau; drift alert chỉ nên khởi tạo điều tra. Quyết định retraining cần matured labels, đủ sample support, label quality, performance/slice evidence và tiêu chí định lượng đã thống nhất. Candidate phải vượt qua offline quality gates, runtime constraints và canary monitoring; khi có lỗi, rollback toàn bộ bundle cùng preprocessing/postprocessing tương ứng.
