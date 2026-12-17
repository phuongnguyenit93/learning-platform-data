# Chuẩn bị model card, data card và báo cáo giới hạn sử dụng

## 1. Vì sao cần tài liệu hóa mô hình và dữ liệu?

Một mô hình đạt metric tốt trong thí nghiệm chưa đủ để người khác hiểu khi nào nên dùng, dữ liệu nào đã tạo ra nó, những nhóm nào được đánh giá, và rủi ro nào còn tồn tại. Nếu chỉ bàn giao checkpoint cùng một con số accuracy, người triển khai có thể áp dụng mô hình sai đối tượng, dùng input ngoài phạm vi, hoặc diễn giải confidence như một bảo đảm chắc chắn.

**Model Card** mô tả một model cụ thể: mục đích, cách phát triển, dữ liệu huấn luyện ở mức phù hợp, phương pháp đánh giá, hiệu năng theo các nhóm quan trọng, giới hạn và điều kiện sử dụng. **Data Card** mô tả một dataset: nguồn gốc, cách thu thập, thành phần, nhãn, xử lý, quyền sử dụng, các thiên lệch và giới hạn của dữ liệu. Hai tài liệu liên kết với nhau nhưng trả lời các câu hỏi khác nhau.

**Báo cáo giới hạn sử dụng** làm rõ các điều kiện mà mô hình chưa được đánh giá, không đáng tin cậy hoặc không nên được dùng để ra quyết định. Giới hạn phải cụ thể, gắn với bằng chứng và hướng dẫn hành động; một câu chung chung như “AI có thể mắc lỗi” không giúp người dùng xác định rủi ro.

Trong chương **Trách nhiệm nghiên cứu** của module **AI_DEEP_LEARNING**, bài học này hướng dẫn chuẩn bị Model Card, Data Card và báo cáo giới hạn sử dụng. Module nghiên cứu thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Tài liệu hóa phải phản ánh đúng thí nghiệm đã chạy và bằng chứng hiện có. Không điền giả định thành kết quả, không suy rộng metric ngoài population đã đánh giá, và không dùng một Model Card để thay thế đánh giá rủi ro trong bối cảnh triển khai cụ thể.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt mục đích và phạm vi của Model Card, Data Card và limitation report.
- Ghi lại intended use, out-of-scope use, stakeholders và deployment assumptions.
- Mô tả dataset provenance, collection, composition, labels, preprocessing và governance.
- Báo cáo phương pháp đánh giá, metrics, uncertainty và kết quả theo slices.
- Phát hiện những giới hạn do coverage, label quality, domain shift và evaluation design.
- Viết limitation statements có bằng chứng, tác động và biện pháp giảm thiểu.
- Liên kết model version với dataset, code, preprocessing và evaluation artifacts.
- Điều chỉnh tài liệu cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
- Thiết lập review, approval, versioning và update policy.

## 2. Ba tài liệu và câu hỏi chúng trả lời

### 2.1. Model Card

Model Card trả lời:

- Model được thiết kế để làm gì?
- Ai là người dùng dự kiến và ai có thể bị ảnh hưởng?
- Model nhận input gì và trả output gì?
- Model được huấn luyện/đánh giá trên dữ liệu và protocol nào?
- Metric nào đã đo, trên nhóm nào, với độ bất định ra sao?
- Những trường hợp nào model hoạt động kém hoặc chưa được kiểm chứng?
- Điều kiện triển khai, giám sát và human review nào cần có?

Đối tượng chính là một model version hoặc một họ model có phạm vi được xác định rõ.

### 2.2. Data Card

Data Card trả lời:

- Dataset đến từ đâu, ai thu thập và vì mục đích gì?
- Ai hoặc đối tượng nào được đại diện trong dữ liệu?
- Dữ liệu được lấy mẫu, gán nhãn, lọc và biến đổi ra sao?
- Các trường dữ liệu, nhãn, missing values và chất lượng được mô tả thế nào?
- Có quyền sử dụng, điều kiện truy cập, retention hoặc hạn chế chia sẻ nào?
- Dataset không đại diện cho ai/điều kiện nào?
- Những rủi ro về privacy, bias, leakage hoặc misuse nào cần biết?

Data Card có thể mô tả dataset gốc, phiên bản đã xử lý hoặc từng split; phải ghi rõ đối tượng được mô tả.

### 2.3. Báo cáo giới hạn sử dụng

Limitation report tập trung vào khoảng cách giữa năng lực đã được chứng minh và cách người dùng có thể định sử dụng model. Nó nêu:

- Giới hạn đã quan sát được.
- Vùng chưa có đủ dữ liệu hoặc bằng chứng.
- Điều kiện khiến kết quả có thể suy giảm.
- Hệ quả nếu dùng sai phạm vi.
- Biện pháp giảm thiểu và người chịu trách nhiệm.
- Các câu hỏi còn bỏ ngỏ và kế hoạch kiểm chứng.

Giới hạn thường được tích hợp thành một phần trong Model Card, nhưng hệ thống có rủi ro cao có thể cần báo cáo riêng chi tiết hơn.

### 2.4. Mối liên hệ

| Tài liệu | Đơn vị được mô tả | Trọng tâm |
| --- | --- | --- |
| Data Card | Dataset/version | Nguồn gốc, thành phần, chất lượng, quyền sử dụng, bias và coverage |
| Model Card | Model/version | Intended use, phương pháp, evaluation, performance và deployment guidance |
| Limitation report | Model trong một bối cảnh sử dụng | Failure modes, uncertainty, out-of-scope conditions và mitigations |

Model Card nên trỏ đến Data Card của các dataset quan trọng; Data Card nên nêu những model/task mà dataset được tạo ra để hỗ trợ nếu biết. Limitation report phải liên kết model version, evaluation evidence và use case cụ thể.

## 3. Xác định phạm vi và đối tượng đọc

### 3.1. Người đọc khác nhau cần thông tin khác nhau

- **Researcher:** cần protocol, baseline, ablation, dataset splits, uncertainty và khả năng tái lập.
- **ML engineer:** cần input/output contract, dependency, preprocessing, hardware/runtime và known failure modes.
- **Product owner/domain expert:** cần intended use, expected benefit, constraints và escalation paths.
- **Operator/annotator:** cần cách diễn giải output, khi nào review/override và cách ghi nhận feedback.
- **Affected users:** cần hiểu hệ thống dùng dữ liệu gì, tác động nào có thể xảy ra và cách yêu cầu xem xét khi phù hợp.
- **Governance/risk reviewer:** cần provenance, data rights, privacy, fairness evidence, approvals và residual risks.

Một tài liệu có thể phục vụ nhiều nhóm nhưng phải dùng ngôn ngữ rõ ràng, giải thích thuật ngữ và phân biệt thông tin kỹ thuật với hướng dẫn vận hành.

### 3.2. Chốt phạm vi trước khi viết

Ghi rõ:

- Model artifact ID, version và ngày phát hành.
- Dataset versions và splits liên quan.
- Task, population và deployment context.
- Input/output contract.
- Evaluation date, environment và protocol.
- Chủ sở hữu kỹ thuật, domain reviewer và người phê duyệt.

Nếu tài liệu mô tả một model family, chỉ rõ biến thể nào đã được đánh giá. Không lấy kết quả của checkpoint A để đại diện checkpoint B nếu không có bằng chứng tương đương.

### 3.3. Phân biệt facts, interpretations và plans

Trong tài liệu, phân loại thông tin:

- **Observed:** trực tiếp đo/kiểm tra được, có artifact hoặc record hỗ trợ.
- **Derived:** tính từ dữ liệu quan sát bằng công thức/protocol được mô tả.
- **Interpretation:** nhận định có căn cứ nhưng vẫn có thể cần kiểm chứng.
- **Unknown/not evaluated:** chưa có bằng chứng.
- **Planned:** công việc dự kiến, chưa phải khả năng hiện tại.

Không viết planned work ở thì quá khứ hoặc đặt mục tiêu tương lai trong bảng kết quả đã đạt.

## 4. Xây dựng Model Card

### 4.1. Tóm tắt model

Phần mở đầu nên có tên model, version, task, modality, architecture family, trạng thái phát hành và một mô tả ngắn về output. Người đọc cần biết ngay đây là classifier, detector, segmenter, encoder, generator, forecaster hay graph predictor.

Không dùng tên model để ngụ ý chất lượng hoặc mức an toàn. Tên checkpoint, model family và deployed endpoint có thể khác nhau; ghi cả artifact identifier lẫn serving version khi cần.

### 4.2. Intended use

Mô tả:

- Mục tiêu dự đoán cụ thể.
- Population hoặc domain dự kiến.
- Người vận hành và mức chuyên môn cần có.
- Model hỗ trợ hay tự động đưa ra quyết định.
- Hành động downstream được phép.
- Human review/escalation khi confidence thấp hoặc input ngoài phạm vi.

Ví dụ: “Hỗ trợ nhân viên phân loại ảnh sản phẩm trong catalog nội bộ để ưu tiên bước kiểm tra thủ công” cụ thể hơn “phân loại ảnh”. Câu đầu nêu actor, context và vai trò của model.

### 4.3. Out-of-scope use

Ghi các mục đích không được đánh giá hoặc không được phép:

- Dùng cho population, geography, device hoặc setting chưa có validation.
- Dùng output như chẩn đoán/quyết định cuối cùng khi model chỉ hỗ trợ sàng lọc.
- Dùng để nhận dạng cá nhân nếu model chỉ được đánh giá cho phân loại nội dung.
- Dùng làm ground truth hoặc thay thế quy trình chuyên môn.
- Dùng input vượt giới hạn kích thước, thời lượng, ngôn ngữ hoặc schema.
- Dùng để tự động thực hiện hành động có hậu quả lớn khi chưa có guardrails.

Out-of-scope không chỉ là câu miễn trừ trách nhiệm. Nó phải chỉ ra giới hạn thực tế và cách hệ thống ngăn hoặc phát hiện cách dùng đó.

### 4.4. Model architecture và training

Ghi đủ thông tin để người đọc hiểu model được tạo ra như thế nào:

- Architecture/family và biến thể.
- Initialization/pretrained checkpoint nếu có.
- Input representation và output head.
- Loss, optimizer, scheduler và regularization chính.
- Training procedure, batch strategy, precision và stopping rule.
- Hyperparameter selection và checkpoint selection.
- Random seeds hoặc mức độ không deterministic đã biết.
- Code revision và framework/runtime versions.

Không cần chép toàn bộ training config vào phần văn xuôi; có thể liên kết config artifact bất biến, nhưng Model Card phải tóm tắt những yếu tố ảnh hưởng đến interpretation.

### 4.5. Training data summary

Model Card tóm tắt dataset versions, số lượng mẫu/đơn vị, time range, source types, label scheme và các giới hạn quan trọng. Data Card chứa chi tiết đầy đủ hơn. Nếu dữ liệu không thể công khai, nêu mức mô tả được phép, lý do hạn chế và cách reviewer được ủy quyền truy cập.

### 4.6. Evaluation procedure

Ghi:

- Evaluation dataset/version và split strategy.
- Temporal/group separation và leakage checks.
- Preprocessing/augmentation lúc evaluation.
- Baselines và comparison protocol.
- Metrics, averaging method và thresholds.
- Sample counts/support cho từng metric/slice.
- Confidence intervals, repeated runs hoặc uncertainty method.
- Hardware/software environment khi ảnh hưởng kết quả.

Một metric không có denominator hoặc protocol thường khó diễn giải. Accuracy trên 200 mẫu không tương đương accuracy trên 200.000 mẫu; metric macro và micro cũng trả lời câu hỏi khác nhau.

### 4.7. Results và subgroup performance

Báo primary metrics cùng các metrics phản ánh failure costs. Với classification có thể báo precision, recall, F1, AUROC/PR-AUC và calibration; với detection/segmentation có thể báo mAP, IoU, per-class recall; với forecasting báo MAE/RMSE theo horizon; với audio/text dùng WER, event F1 hoặc task-specific metrics.

Chọn slices theo rủi ro và deployment context, không chỉ theo những cột dữ liệu sẵn có. Báo support, missingness và uncertainty. Nếu subgroup nhỏ, ghi “insufficient evidence” thay vì kết luận model công bằng hoặc tương đương.

### 4.8. Ethical considerations và risk controls

Ghi các rủi ro có liên quan:

- Sai số không đồng đều giữa nhóm hoặc điều kiện.
- Privacy, consent, retention và secondary use.
- Automation bias và over-reliance.
- Misuse, adversarial inputs hoặc prompt/input manipulation.
- Feedback loops và model influence lên dữ liệu tương lai.
- Accessibility, language coverage và exclusion.
- Security, access control và artifact integrity.

Nêu biện pháp đang có, bằng chứng kiểm tra và residual risk. Không ghi “bias-free”, “safe” hoặc “privacy-preserving” nếu không có định nghĩa và đánh giá cụ thể.

### 4.9. Limitations và recommendations

Mỗi limitation nên mô tả: điều kiện, bằng chứng, mức ảnh hưởng, nhóm bị ảnh hưởng, cách nhận biết, hành động giảm thiểu và phần chưa biết. Recommendations phải gắn với intended use: human review, fallback, abstention, threshold, input validation hoặc không sử dụng.

## 5. Xây dựng Data Card

### 5.1. Dataset identity và motivation

Ghi tên dataset, version, creator/owner, purpose, creation date, license/access status và task dự kiến. Nêu lý do dataset được tạo, vấn đề nó hỗ trợ và những mục đích không nằm trong phạm vi.

### 5.2. Provenance và collection process

Mô tả:

- Nguồn trực tiếp/gián tiếp và cách lấy mẫu.
- Thời gian, địa điểm hoặc domain thu thập ở mức có thể công bố.
- Thiết bị, phần mềm hoặc quy trình thu thập.
- Inclusion/exclusion criteria.
- Consent, license, permissions và data sharing restrictions.
- Các bước filtering, deduplication và curation.

Nếu dataset được tổng hợp từ nhiều nguồn, mô tả tỷ trọng/đặc tính từng nguồn khi có thể. Không ghi nguồn “public” như thể quyền tái sử dụng là mặc nhiên; kiểm tra license và điều khoản thực tế.

### 5.3. Composition

Ghi đơn vị đếm rõ ràng: files, records, subjects, sessions, images, clips, documents, time windows, nodes hoặc edges. Một “sample” có thể là một ảnh, một frame, một sequence hay một graph; không dùng số lượng mơ hồ.

Báo class distribution, source/device/site/time distribution và các thuộc tính quan trọng khác. Nêu missing values, duplicates, corrupted records, unknown labels và tỷ lệ đã loại.

### 5.4. Annotation và label policy

Mô tả:

- Label taxonomy và schema version.
- Annotation instructions và annotator qualifications.
- Tool/process dùng để gán nhãn.
- Số annotators, agreement và adjudication.
- Ambiguous/uncertain labels và cách xử lý.
- Label revisions và known systematic errors.

Nếu label được suy ra từ proxy hoặc business outcome, gọi đúng là proxy/observed outcome, không khẳng định đó là ground truth hoàn hảo.

### 5.5. Preprocessing và transformations

Ghi decoding, normalization, resizing, resampling, tokenization, feature extraction, filtering, augmentation, imputation và transformations khác. Phân biệt preprocessing dùng để tạo dataset với transforms chỉ áp dụng trong training.

Nếu dataset có nhiều versions, nêu code version, parameters và migration rules. Không làm mất khả năng truy xuất raw/source reference nếu policy cho phép và việc lưu giữ là hợp lệ.

### 5.6. Splits và leakage prevention

Ghi cách chia train/validation/test, random seed nếu phù hợp, stratification, temporal cutoff và group constraints. Nêu cách tránh cùng subject/session/document/entity hoặc near-duplicate xuất hiện ở nhiều split.

Nếu test set đã được dùng nhiều lần để tune model, không mô tả nó như một holdout độc lập chưa từng xem. Cần có evaluation set mới hoặc nêu rõ mức độ tái sử dụng.

### 5.7. Privacy, governance và access

Ghi loại dữ liệu nhạy cảm có thể xuất hiện, cách giảm thiểu, de-identification/pseudonymization nếu có, retention policy, access control, approved purposes và quy trình xử lý deletion/correction requests.

Không công bố thông tin cá nhân hoặc chi tiết nguồn có thể tái nhận dạng. Khi không thể tiết lộ, giải thích hạn chế và mô tả cách kiểm tra độc lập có kiểm soát.

### 5.8. Dataset limitations

Data Card phải nêu ai/điều kiện nào thiếu đại diện, nhãn nào mơ hồ, thời gian nào không bao phủ, nguồn nào chiếm ưu thế, cách thu thập nào có selection bias và những phép đo chất lượng nào chưa thực hiện. Đây là cơ sở để tránh suy rộng model claims.

## 6. Viết báo cáo giới hạn sử dụng có thể kiểm chứng

### 6.1. Cấu trúc limitation statement

Một limitation tốt có thể theo mẫu:

**Trong điều kiện [population/input/domain], model [failure hoặc chưa được đánh giá] dựa trên [bằng chứng và sample support]. Điều này có thể dẫn đến [tác động]. Người dùng cần [mitigation/fallback], và trước khi mở rộng cần [evaluation còn thiếu].**

Ví dụ: “Model chưa được đánh giá trên ảnh chụp ban đêm từ camera hồng ngoại. Vì vậy, không sử dụng output để tự động phân loại ảnh từ nguồn này; chuyển sang review thủ công cho đến khi có tập đánh giá đại diện và protocol được phê duyệt.”

Ví dụ này nêu rõ điều kiện chưa kiểm chứng và hành động, không khẳng định model chắc chắn thất bại.

### 6.2. Phân loại giới hạn

- **Coverage limitations:** thiếu domain, population, class, language, device hoặc conditions.
- **Measurement limitations:** metric, label hoặc evaluation sample chưa phản ánh đầy đủ mục tiêu.
- **Technical limitations:** input size, latency, memory, sequence length, graph scale hoặc runtime compatibility.
- **Robustness limitations:** noise, corruption, adversarial changes, out-of-distribution inputs.
- **Calibration/uncertainty limitations:** confidence chưa được hiệu chỉnh hoặc không phản ánh xác suất lỗi.
- **Operational limitations:** cần human review, fallback, monitoring hoặc domain expert.
- **Governance limitations:** quyền sử dụng, consent, retention, access hoặc regulatory review chưa hoàn tất.
- **Temporal limitations:** dữ liệu cũ, regime change hoặc label horizon chưa trưởng thành.

### 6.3. Bằng chứng và mức độ chắc chắn

Gắn mỗi limitation với:

- Dataset/evaluation version.
- Test conditions và metric.
- Sample support/denominator.
- Confidence interval hoặc qualitative evidence.
- Ngày kiểm tra và model version.
- Owner và trạng thái xử lý.

Phân biệt “đã quan sát lỗi”, “chưa đánh giá”, “không có đủ dữ liệu” và “đã thử nhưng chưa thấy lỗi”. Những câu này có ý nghĩa khác nhau.

### 6.4. Severity và mitigation

Có thể xếp mức ưu tiên theo:

- **Critical:** có thể gây hậu quả nghiêm trọng; chặn deployment/use case cho đến khi có kiểm soát.
- **High:** ảnh hưởng đáng kể đến một nhóm hoặc workflow; yêu cầu mitigation và approval.
- **Moderate:** có ảnh hưởng nhưng có thể quản lý bằng review/monitoring.
- **Low/Informational:** ít tác động hoặc chủ yếu là giới hạn tiện ích.

Severity cần dựa trên harm, likelihood, exposure và detectability; không chỉ dựa trên mức giảm metric. Một lỗi hiếm nhưng hậu quả lớn có thể cần ưu tiên cao.

### 6.5. Residual risk

Sau mitigation vẫn có rủi ro còn lại. Ghi rõ biện pháp đã áp dụng, bằng chứng kiểm tra, điều gì vẫn có thể xảy ra, ai chấp nhận residual risk và trigger nào buộc phải xem xét lại.

## 7. Chọn metrics và slices để tài liệu hóa

### 7.1. Không chỉ báo một aggregate metric

Một metric chính giúp tóm tắt, nhưng không cho thấy failure costs hoặc performance heterogeneity. Model Card nên có metric theo mục tiêu và các slice quan trọng. Chọn metric trước khi xem kết quả để giảm việc chỉ báo con số thuận lợi.

### 7.2. Classification

Ghi confusion matrix hoặc per-class precision/recall/F1; macro/micro/weighted averaging; threshold; class support; calibration nếu confidence được dùng. Với class imbalance, accuracy có thể cao dù recall của lớp hiếm thấp.

### 7.3. Detection và segmentation

Ghi IoU thresholds, mAP definition, confidence threshold, NMS settings, image-size policy, per-class AP/recall và object-size slices. Segmentation cần nêu pixel-level vs instance-level aggregation, class averaging và handling của empty masks.

### 7.4. Audio

Ghi sample rate, language/accent/noise/device conditions và segmentation protocol. Với speech recognition có thể dùng WER/CER; với event detection dùng event F1, false alarms/hour, miss rate và onset/offset tolerance. Báo kết quả theo noise level, microphone và duration.

### 7.5. Text và language models

Ghi language, script, domain, tokenizer coverage, sequence length, prompt/task format và decoding settings. Metrics có thể là accuracy/F1, exact match, BLEU/ROUGE khi phù hợp, human preference hoặc task success. Với generative outputs, đánh giá factuality, harmful content, refusal behavior và human review protocol nếu liên quan.

### 7.6. Time series

Ghi forecast horizon, sampling frequency, missingness, seasonality, target scale và rolling-origin split. Báo MAE/RMSE/quantile loss theo horizon, series group và regime. MAPE không phù hợp khi target bằng hoặc gần zero; chọn metric khác khi cần.

### 7.7. Graphs

Ghi node/edge/graph task, graph snapshot, temporal cutoff, transductive/inductive setting, negative sampling và leakage controls. Báo metric theo node degree, relation type, graph size và unseen nodes/entities khi đó là mục tiêu triển khai.

### 7.8. Fairness và subgroup evaluation

Chọn nhóm theo bối cảnh tác động và tính hợp lệ của thuộc tính, không thu thập sensitive attributes chỉ để điền bảng. Định nghĩa metric parity/odds hoặc error-rate gap cụ thể; giải thích khi không thể đo. Không kết luận “fair” chỉ từ một vài subgroup metrics.

## 8. Uncertainty, confidence và giới hạn của metric

### 8.1. Sample support

Mọi metric nên có số mẫu hoặc denominator. Slice có 15 samples không đủ cơ sở để khẳng định hiệu năng ổn định. Ghi rõ khi kết quả chỉ mang tính exploratory.

### 8.2. Confidence intervals

Có thể dùng bootstrap hoặc phương pháp phù hợp với metric. Nếu observations phụ thuộc theo person/session/site/time, resample theo group hoặc dùng statistical method phản ánh dependence. Không giả định mỗi frame/window là độc lập nếu chúng đến từ cùng recording hoặc subject.

### 8.3. Multiple comparisons

Nếu kiểm tra hàng chục slices, một số khác biệt có thể xuất hiện do ngẫu nhiên. Ghi số slices đã kiểm tra, dùng correction/confirmatory cohort khi cần, và tránh chỉ chọn subgroup có kết quả xấu/tốt nhất để báo.

### 8.4. Confidence không phải calibration

Model trả confidence 0,9 không có nghĩa mọi prediction như vậy đúng 90% nếu calibration chưa được kiểm tra. Báo reliability/calibration metrics, binning procedure và cohort. Không gọi raw softmax score là “probability of correctness” nếu chưa có bằng chứng.

### 8.5. OOD và abstention

Nếu có OOD detector hoặc abstention mechanism, mô tả cách hoạt động, threshold, validation data và false accept/reject trade-off. Không khẳng định model biết khi nào nó sai nếu chỉ dựa vào confidence.

## 9. Versioning, reproducibility và liên kết artifacts

### 9.1. Version graph

Một Model Card cần liên kết:

- Model artifact/version và checksum.
- Source code revision.
- Training configuration.
- Dataset/Data Card versions.
- Preprocessing/postprocessing versions.
- Evaluation code, dataset và reports.
- Runtime/container dependencies.

Nếu một trong các thành phần thay đổi, xác định liệu Model Card có cần update hay không. Thay đổi weights, labels, threshold hoặc preprocessing có thể làm thay đổi model behavior dù architecture không đổi.

### 9.2. Reproducibility record

Ghi seed, hardware, library versions, deterministic settings, distributed setup và các nguồn non-determinism đã biết. Reproducible không nhất thiết đồng nghĩa bitwise identical trên mọi hardware; nêu tolerance và mức tái lập thực tế.

### 9.3. Immutable release artifacts

Lưu bản Model Card/Data Card gắn với version phát hành. Không sửa lịch sử âm thầm; tạo version mới hoặc changelog nêu phần thay đổi, lý do và ảnh hưởng.

### 9.4. Change log

Change log có thể ghi:

| Version | Ngày | Thay đổi | Lý do | Phần đánh giá lại |
| --- | --- | --- | --- | --- |
| 1.0 | YYYY-MM-DD | Initial release | First approved version | Full evaluation |
| 1.1 | YYYY-MM-DD | Updated label mapping | Taxonomy revision | Output contract and affected metrics |

Đây là ví dụ format; thay bằng version và ngày thực khi phát hành.

## 10. Quy trình chuẩn bị và review

### 10.1. Thu thập evidence trước khi viết

Tạo evidence inventory gồm model registry record, training config, dataset manifests/cards, split definitions, evaluation reports, subgroup analysis, error analysis, risk review, runtime benchmark và approval records. Nếu thiếu artifact, ghi missing evidence thay vì điền bằng trí nhớ.

### 10.2. Soạn bản nháp theo owner

- Research owner: architecture, training và evaluation protocol.
- Data owner: provenance, composition, labels, rights và quality.
- Deployment owner: input/output contract, runtime assumptions, monitoring và rollback.
- Domain/risk reviewer: intended use, failure consequences, human oversight và residual risks.
- Documentation owner: consistency, version links và readability.

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng trách nhiệm và review phải được ghi rõ.

### 10.3. Review factual accuracy

Đối chiếu từng claim với evidence. Kiểm tra model version, dataset counts, metric denominator, thresholds, dates, label names và links. Đảm bảo kết quả trong Model Card khớp evaluation report; Data Card khớp ingestion/annotation records.

### 10.4. Review use and harm

Hỏi:

- Người đọc có thể hiểu nhầm model làm được gì không?
- Có use case ngoài phạm vi nào dễ bị suy diễn không?
- Nhóm/điều kiện quan trọng nào thiếu bằng chứng?
- Failure có thể gây harm gì và có được phát hiện không?
- Human review/fallback có thực sự khả thi?
- Data rights và retention đã được xác nhận?

### 10.5. Publish và maintain

Publish tài liệu cùng model artifact/version; cấp quyền truy cập phù hợp; ghi ngày review tiếp theo và trigger cập nhật. Khi phát hiện incident, data source thay đổi, model retrain hoặc use case mở rộng, đánh giá lại tài liệu liên quan.

## 11. Template Model Card

Template dưới đây là khung điền. Các giá trị trong ngoặc vuông phải được thay bằng evidence thực tế; không phát hành nguyên placeholder.

```markdown
# Model Card — [MODEL_NAME]

## Model identity
- Model ID/version: [ID, VERSION]
- Owner: [TEAM/CONTACT]
- Release date: [DATE]
- Task/modality: [TASK, MODALITY]
- Architecture: [ARCHITECTURE]
- Artifact/checksum: [REFERENCE]

## Summary
[Mô tả model, output và vai trò trong workflow.]

## Intended use
- Intended users: [USERS]
- Intended population/domain: [POPULATION/DOMAIN]
- Supported inputs: [INPUT CONTRACT]
- Supported outputs: [OUTPUT CONTRACT]
- Human oversight: [REVIEW/ESCALATION]

## Out-of-scope use
- [UNSUPPORTED POPULATION/DOMAIN]
- [PROHIBITED OR UNVALIDATED DECISION]
- [INPUT LIMITS]

## Model development
- Training procedure: [METHOD]
- Initialization/pretraining: [DETAILS]
- Loss/optimizer/schedule: [DETAILS]
- Code/config version: [REFERENCES]

## Data
- Training dataset versions: [DATASET IDS]
- Data Card references: [LINKS/IDS]
- Known coverage limitations: [DETAILS]

## Evaluation
- Evaluation dataset/split: [VERSION/PROTOCOL]
- Metrics and thresholds: [DEFINITIONS]
- Aggregate results with support: [RESULTS]
- Critical slices with support/uncertainty: [RESULTS]
- Baselines/comparisons: [RESULTS]

## Limitations and risks
- Observed failure modes: [EVIDENCE]
- Not evaluated: [CONDITIONS]
- Potential impact: [IMPACT]
- Mitigations/fallback: [CONTROLS]
- Residual risk/owner: [DETAILS]

## Deployment guidance
- Runtime/dependencies: [VERSIONS]
- Pre/postprocessing: [REFERENCES]
- Monitoring/rollback: [PLAN]

## Change log and approvals
- Version history: [ENTRIES]
- Reviewers/approvals: [ROLES, DATES]
- Next review trigger/date: [DETAILS]
```

## 12. Template Data Card

```markdown
# Data Card — [DATASET_NAME]

## Dataset identity
- Dataset ID/version: [ID, VERSION]
- Owner/creator: [TEAM]
- Creation/update date: [DATES]
- License/access status: [TERMS]

## Motivation and intended use
- Purpose: [WHY CREATED]
- Supported tasks: [TASKS]
- Out-of-scope uses: [USES]

## Provenance and collection
- Sources: [SOURCE TYPES]
- Collection period/context: [DATES/CONTEXT]
- Sampling/inclusion/exclusion: [METHOD]
- Consent/permissions: [STATUS/REFERENCE]

## Composition
- Unit of observation: [UNIT]
- Counts by split/class/source: [COUNTS]
- Missingness/duplicates/corruption: [SUMMARY]
- Coverage and underrepresented conditions: [DETAILS]

## Labels and annotation
- Label schema/version: [SCHEMA]
- Annotation process: [GUIDELINES/TOOLS]
- Annotators/adjudication: [PROCESS]
- Agreement/known label issues: [RESULTS]

## Processing and splits
- Decode/normalization/transforms: [PIPELINE VERSION]
- Deduplication/leakage checks: [METHOD/RESULT]
- Split strategy and cutoff: [METHOD]
- Known transformations/limitations: [DETAILS]

## Governance
- Sensitive data/privacy: [ASSESSMENT]
- Retention/deletion: [POLICY]
- Access controls/sharing restrictions: [TERMS]
- Security and misuse considerations: [DETAILS]

## Limitations and maintenance
- Known biases/coverage gaps: [DETAILS]
- Quality checks not performed: [DETAILS]
- Update cadence/change log: [DETAILS]
- Contact/issue process: [OWNER]
```

Template phải được điều chỉnh theo dataset thực tế. Không có một danh sách trường duy nhất phù hợp cho mọi modality, quyền truy cập hoặc mục đích nghiên cứu.

## 13. Ví dụ limitation register

Một limitation register giúp chuyển phần mô tả thành các hành động có owner:

| ID | Giới hạn | Bằng chứng | Tác động/rủi ro | Mitigation | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| L-01 | Chưa có đánh giá trên thiết bị mới | Evaluation chỉ gồm device A/B | Hiệu năng trên device C chưa biết | Chặn auto-decision, thu mẫu và review | Open |
| L-02 | Nhãn lớp hiếm có disagreement cao | Annotation audit ghi nhận bất đồng | Metric lớp hiếm không ổn định | Adjudication và guideline revision | In progress |
| L-03 | Confidence chưa calibration theo site | Chưa có calibration study | Threshold có thể không chuyển giao | Human review, calibration study | Open |

Các hàng trên chỉ minh họa cách tổ chức. Trong tài liệu phát hành, thay bằng evidence thật, support, owner và deadline; không sao chép các trạng thái ví dụ như kết quả của dự án.

## 14. Ví dụ theo modality

### 14.1. Ảnh

**Data Card** nên ghi nguồn camera, thiết bị, resolution, lighting, geography/time range nếu phù hợp, label taxonomy, annotator protocol, image duplicates và train/test split theo subject/site khi cần. Nêu tỷ lệ ảnh blur/occluded, class imbalance và điều kiện chưa được thu thập.

**Model Card** nên ghi architecture/input size/color preprocessing, detection/classification/segmentation metrics, per-class và object-size performance, device/site slices, calibration/threshold và inference constraints. **Limitations** có thể bao gồm night/infrared images, motion blur, unusual camera angles, rare objects hoặc image sizes vượt giới hạn đã đánh giá.

### 14.2. Âm thanh

**Data Card** nên mô tả nguồn recording, sample rate, codec, microphone, room/noise conditions, language/accent, speaker/session overlap, segmentation và transcription/event annotation. Xử lý speaker privacy và consent đặc biệt cẩn thận.

**Model Card** ghi waveform/spectrogram pipeline, chunking, model architecture, WER/CER hoặc event metrics, false alarms/hour, miss rate và kết quả theo noise/device/language. **Limitations** có thể gồm unseen accents, overlapping speakers, low SNR, far-field audio và duration ngoài training range.

### 14.3. Văn bản

**Data Card** ghi nguồn documents, collection date, language/script, domain, deduplication, personal/sensitive information handling, label taxonomy và annotation guidelines. Với corpus web, mô tả crawl/filter policy và license review.

**Model Card** ghi tokenizer/vocabulary version, max context, language coverage, task format, decoding parameters và evaluation protocol. Với generative models, báo human evaluation/rubric, factuality, refusal/unsafe output tests và known prompt sensitivity. **Limitations** có thể gồm ngôn ngữ ít dữ liệu, domain-specific jargon, long-context behavior hoặc knowledge cutoff.

### 14.4. Chuỗi thời gian

**Data Card** ghi sensor/source, units, sampling frequency, timezone, missingness, resampling, time range, entities/sites và temporal split. Nêu cách tránh future leakage và data revisions.

**Model Card** ghi lookback, forecast horizon, feature order, scaler, rolling-origin protocol, MAE/RMSE/quantile metrics theo horizon/regime và prediction interval coverage. **Limitations** có thể gồm regime changes, unseen sensors, irregular sampling, missing bursts và horizon vượt phạm vi đánh giá.

### 14.5. Đồ thị

**Data Card** ghi graph construction, node/edge types, source snapshot, entity resolution, relation labels, feature provenance, temporal cutoff, duplicate edges và sampling strategy.

**Model Card** ghi transductive/inductive setting, message-passing architecture, neighbor sampling, negative sampling, graph snapshot và metrics theo degree/relation/unseen nodes. **Limitations** có thể gồm graph sparsity, new entities, relation types chưa có, temporal leakage hoặc topology shift.

## 15. Những sai lầm thường gặp

### 15.1. Chỉ báo metric tốt nhất

Chỉ chọn checkpoint/metric thuận lợi làm tài liệu mất tính trung thực. Ghi primary metric đã xác định, các guardrails và slices quan trọng; giải thích nếu có kết quả bất lợi.

### 15.2. Gộp Model Card với Data Card

Model performance không mô tả hết dataset provenance; dataset description cũng không chứng minh model hoạt động tốt. Duy trì hai tài liệu liên kết qua version IDs.

### 15.3. Viết intended use quá rộng

“Dùng cho mọi ảnh” hoặc “hỗ trợ mọi ngôn ngữ” không phù hợp nếu evaluation chỉ bao phủ một domain. Viết theo population, input conditions và workflow thực tế.

### 15.4. Dùng câu giới hạn chung chung

“Có thể có bias” không chỉ ra nhóm nào, bằng chứng nào hoặc cần làm gì. Chuyển thành statement có condition, evidence, impact và mitigation.

### 15.5. Không báo sample support

Một metric slice không có denominator có thể gây hiểu nhầm. Báo số mẫu, missing labels và uncertainty.

### 15.6. Nhầm chưa đánh giá với đã chứng minh thất bại

Nếu chưa có test trên điều kiện X, hãy ghi “chưa được đánh giá”. Chỉ ghi “đã quan sát suy giảm” khi có evidence tương ứng.

### 15.7. Quên version preprocessing và labels

Weights giống nhau nhưng preprocessing hoặc label mapping đổi có thể làm output khác. Version hóa toàn pipeline và liên kết trong Model Card.

### 15.8. Không cập nhật sau deployment incident

Failure mode mới, source mới hoặc use case mở rộng có thể làm tài liệu cũ không còn đúng. Có trigger review và changelog rõ ràng.

## 16. Bài tập tự kiểm tra

Các tình huống dưới đây là bài tập phương pháp, không phải kết quả của một model hoặc dataset cụ thể.

### Bài 1 — Phân biệt tài liệu

Nhóm có dataset gồm 80.000 ảnh sản phẩm và model ResNet phân loại 12 lớp. Nêu ít nhất bốn thông tin thuộc Data Card và bốn thông tin thuộc Model Card.

### Bài 2 — Intended use

Model được đánh giá trên ảnh catalog chụp trong studio. Một nhóm muốn dùng nó để phân loại ảnh camera điện thoại ngoài cửa hàng. Cần ghi gì trong intended/out-of-scope use và cần thêm bằng chứng nào?

### Bài 3 — Metric và support

Model đạt macro-F1 0,91 trên 5.000 mẫu; một slice chỉ có 18 mẫu và F1 0,72. Có thể kết luận model hoạt động kém ổn định trên slice đó không? Nêu thông tin bổ sung cần có.

### Bài 4 — Label quality

Hai annotators bất đồng ở 22% mẫu của một class hiếm. Data Card cần mô tả gì và nhóm nên làm gì trước khi dùng class này để so sánh model?

### Bài 5 — Limitation statement

Viết một limitation statement cho audio model chưa được đánh giá trên microphone ngoài trời có tiếng gió mạnh. Statement phải có condition, evidence status, risk và mitigation.

### Bài 6 — Version linkage

Weights không đổi nhưng tokenizer revision và max sequence length thay đổi. Những phần nào của Model Card, Data Card và evaluation cần cập nhật?

### Bài 7 — Subgroup evidence

Một subgroup có 9 mẫu và không quan sát thấy lỗi. Có thể ghi “model không có bias với subgroup này” không? Giải thích.

### Bài 8 — Release review

Model Card đã đủ metrics nhưng chưa có owner cho rollback, Data Card chưa xác nhận quyền tái sử dụng một source. Có nên phát hành bundle không? Nêu release blockers.

### Đáp án và hướng tự đối chiếu

**Bài 1.** Data Card: nguồn ảnh, collection period/device, class taxonomy/annotation, duplicates/quality, privacy/license, splits. Model Card: ResNet version/weights, intended use, preprocessing, training setup, evaluation protocol, per-class metrics, thresholds và limitations.

**Bài 2.** Studio catalog là intended domain đã được đánh giá; ảnh điện thoại ngoài cửa hàng cần được ghi là out-of-scope hoặc unvalidated. Cần thu thập mẫu đại diện theo device, lighting, background và operator; gán nhãn; đánh giá quality, slices và error costs trước khi mở rộng.

**Bài 3.** Chưa đủ cơ sở để kết luận ổn định hay suy rộng; 18 mẫu tạo uncertainty lớn. Cần confusion counts, class support, confidence interval, sampling method, label quality và thêm mẫu/cohort độc lập.

**Bài 4.** Data Card ghi annotation guideline, disagreement rate, sample count, annotator process và adjudication. Cần review ambiguous examples, cập nhật guideline, adjudicate hoặc giữ nhãn uncertain; đánh giá model trên labels đã được xác minh.

**Bài 5.** Ví dụ: “Audio model chưa được đánh giá trên microphone ngoài trời khi gió mạnh; hiện chưa có evaluation samples cho điều kiện này. Event detection có thể bỏ sót hoặc tạo false alarms; không dùng output để tự động kích hoạt hành động, cần human review cho recording thuộc điều kiện đó cho đến khi có test đại diện.”

**Bài 6.** Model Card cần cập nhật input contract, tokenizer/runtime version, max context, evaluation và limitations. Data Card cập nhật preprocessing/tokenization transformation và dataset version nếu tokenized artifacts thay đổi. Chạy lại parity/golden tests và task evaluation.

**Bài 7.** Không. Không quan sát lỗi trên 9 mẫu không chứng minh không có bias; cần support đủ, định nghĩa fairness metric, uncertainty, sampling representativeness và đánh giá thêm. Ghi “bằng chứng hiện tại chưa đủ”.

**Bài 8.** Chưa nên phát hành. Cần xác minh quyền sử dụng source và chỉ định owner/trigger rollback; hoàn tất governance, artifact provenance và release approval trước khi đưa vào deployment.

## 17. Checklist Model Card, Data Card và limitation report

### Model Card

- [ ] Model ID/version, owner, task, modality và architecture rõ ràng.
- [ ] Intended users/population/use và out-of-scope use cụ thể.
- [ ] Input/output contract, preprocessing và postprocessing có version.
- [ ] Training method, data versions, code và runtime references đầy đủ.
- [ ] Evaluation protocol, metric definitions, thresholds và baselines được ghi.
- [ ] Aggregate và critical-slice results có support/uncertainty.
- [ ] Failure modes, ethical risks, mitigations và residual risks được mô tả.
- [ ] Deployment, monitoring, human oversight và rollback guidance rõ ràng.

### Data Card

- [ ] Dataset ID/version, owner, purpose và license/access status.
- [ ] Provenance, collection, sampling và inclusion/exclusion criteria.
- [ ] Unit of observation, composition, class/source/time coverage.
- [ ] Label schema, annotation guideline, disagreement và adjudication.
- [ ] Preprocessing/transformation code và parameters có version.
- [ ] Split strategy, temporal/group separation và leakage checks.
- [ ] Privacy, consent, retention, access control và deletion process.
- [ ] Bias, coverage gaps, quality issues và unsupported uses được ghi.

### Limitation report

- [ ] Mỗi limitation nêu condition, evidence status và model/dataset version.
- [ ] Có sample support, metric hoặc mô tả uncertainty phù hợp.
- [ ] Tác động và mức độ nghiêm trọng được đánh giá.
- [ ] Mitigation, fallback, owner và trạng thái được chỉ rõ.
- [ ] Phân biệt observed failure với not evaluated/insufficient evidence.
- [ ] Residual risks và trigger review được ghi.

### Review và maintenance

- [ ] Claims được đối chiếu với artifacts/evaluation reports.
- [ ] Domain, data, deployment và risk owners đã review.
- [ ] Version links, changelog và approval dates chính xác.
- [ ] Không còn placeholders hoặc số liệu minh họa trong bản phát hành.
- [ ] Có lịch review và trigger cập nhật sau incident/data/model/use-case changes.

**Ghi nhớ:** Model Card mô tả một model version và phạm vi sử dụng; Data Card mô tả dataset version, nguồn gốc, thành phần, nhãn và governance; limitation report nêu điều kiện chưa được chứng minh, failure modes và cách giảm thiểu. Cả ba phải dựa trên evidence, có version links và thể hiện uncertainty. Một model chỉ nên được sử dụng trong phạm vi đã xác định; mở rộng domain hoặc thay đổi data/pipeline cần đánh giá và cập nhật tài liệu trước khi coi đó là năng lực đã được xác nhận.
