# Liên kết phân tích lỗi với đề xuất cải thiện dữ liệu hoặc kiến trúc

## 1. Từ lỗi dự đoán đến hành động cải thiện

Một mô hình có thể đạt metric tổng thể tốt nhưng vẫn thất bại trên những nhóm quan trọng: ảnh thiếu sáng, âm thanh có nhiễu, câu văn có phủ định, chuỗi thời gian có regime mới hoặc đồ thị có quan hệ hiếm. Nếu chỉ nhìn một con số accuracy hay loss, ta khó biết nên thu thập thêm dữ liệu, sửa nhãn, thay đổi augmentation, điều chỉnh kiến trúc hay đổi cách huấn luyện.

**Error analysis (phân tích lỗi)** là quá trình xem xét có hệ thống những dự đoán sai và những trường hợp mô hình chưa đáp ứng mục tiêu. Kết quả cần chuyển thành giả thuyết cụ thể về nguyên nhân và một hành động có thể kiểm chứng. Ví dụ:

- Lỗi tập trung ở ảnh vật thể nhỏ: kiểm tra độ phân giải, crop và multi-scale features.
- Lỗi tăng trên một thiết bị thu âm: kiểm tra domain shift, microphone response và dữ liệu theo thiết bị.
- Mô hình bỏ sót câu có phủ định: kiểm tra dữ liệu phủ định, tokenizer và khả năng biểu diễn ngữ cảnh.
- Dự báo sai khi xu hướng đổi regime: kiểm tra split thời gian, feature lịch sử và kiến trúc temporal.
- GNN thất bại với node bậc thấp: kiểm tra coverage của node/edge types và message passing.

Mục tiêu của phân tích lỗi không phải tìm một lời giải thích nghe hợp lý cho mọi dự đoán. Mục tiêu là xác định **mẫu lỗi có thể lặp lại**, đề xuất thay đổi phù hợp và đo xem thay đổi đó có giảm lỗi trên dữ liệu độc lập hay không.

Trong chương **Giải thích mô hình** của module **AI_DEEP_LEARNING**, bài học này tập trung vào việc liên kết phân tích lỗi với đề xuất cải thiện dữ liệu hoặc kiến trúc. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Một quan sát lỗi tạo ra giả thuyết; một can thiệp có kiểm soát và một đánh giá độc lập mới cung cấp bằng chứng cho giả thuyết đó. Không suy ra quan hệ nhân quả chỉ từ heatmap hoặc một nhóm mẫu có metric thấp.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Xây dựng quy trình phân tích lỗi từ dự đoán, nhãn thật và metadata.
- Phân biệt lỗi cá biệt, lỗi hệ thống, lỗi dữ liệu và giới hạn kiến trúc.
- Phân nhóm lỗi theo class, domain, điều kiện thu thập, độ khó và modality.
- Dùng confusion matrix, per-class metrics, slice analysis và uncertainty để tìm pattern.
- Kết hợp feature attribution với kiểm tra dữ liệu và kiến thức domain.
- Chuyển một pattern lỗi thành đề xuất cải thiện dữ liệu hoặc kiến trúc.
- Ưu tiên đề xuất theo tác động, độ tin cậy, chi phí và rủi ro.
- Thiết kế ablation để xác nhận một thay đổi thực sự có ích.
- Viết pipeline PyTorch ghi prediction-level error records và tổng hợp lỗi theo slice.
- Tránh leakage, multiple-comparison bias và overfitting vào test set.

## 2. Phân tích lỗi là một vòng lặp kỹ thuật

### 2.1. Quy trình tổng quát

Một vòng error analysis có thể tổ chức thành tám bước:

1. **Định nghĩa mục tiêu:** chọn metric chính, mức lỗi chấp nhận được và các nhóm quan trọng.
2. **Thu thập prediction records:** lưu prediction, confidence/logits, ground truth, sample ID và metadata hợp lệ.
3. **Xác minh lỗi:** kiểm tra nhãn, preprocessing, mapping class và tính hợp lệ của sample.
4. **Tìm pattern:** phân tích theo class, domain, điều kiện thu thập, độ dài, kích thước hoặc cấu trúc.
5. **Hình thành giả thuyết:** nêu rõ tín hiệu quan sát, nguyên nhân có thể và bằng chứng còn thiếu.
6. **Đề xuất can thiệp:** sửa/thu thập dữ liệu, thay augmentation, điều chỉnh loss hoặc kiến trúc.
7. **Thử nghiệm có kiểm soát:** thay một yếu tố hoặc thiết kế ablation để đo tác động.
8. **Đánh giá và cập nhật:** xác nhận trên validation/test độc lập, ghi lại kết quả và quyết định tiếp theo.

Không nên bắt đầu bằng việc đổi kiến trúc ngay khi thấy metric thấp. Trước hết cần loại trừ lỗi pipeline, nhãn sai, split không đúng và preprocessing mismatch.

### 2.2. Prediction record

Một prediction record tối thiểu nên chứa:

| Trường | Ý nghĩa |
| --- | --- |
| sample_id | Định danh ổn định của mẫu |
| split | Train/validation/test hoặc deployment batch |
| y_true | Nhãn thật đã được xác minh |
| y_pred | Nhãn mô hình dự đoán |
| confidence/logits | Mức tin cậy hoặc điểm theo lớp |
| loss | Loss theo mẫu nếu tính được |
| group/domain | Site, device, subject, session hoặc nguồn |
| input attributes | Kích thước, độ dài, missingness, noise level |
| model_version | Checkpoint, preprocessing và config |

Chỉ lưu metadata cần thiết và được phép sử dụng. Không đưa thông tin nhận dạng cá nhân hoặc trường nhạy cảm vào báo cáo phân tích nếu không có căn cứ và quyền xử lý.

### 2.3. Lỗi cần phân tích ở cấp nào?

- **Sample-level:** một dự đoán sai cụ thể; hữu ích để debug preprocessing hoặc nhãn.
- **Class-level:** một lớp bị nhầm có hệ thống với lớp khác.
- **Slice-level:** một nhóm theo domain/điều kiện có hiệu suất thấp.
- **Task-level:** một tác vụ hoặc mục tiêu con không đạt yêu cầu.
- **System-level:** lỗi do pipeline, dữ liệu đầu vào, post-processing hoặc tích hợp.

Các cấp này bổ sung cho nhau. Một lỗi sample-level có thể là ngoại lệ; nhiều lỗi tương tự trong cùng slice gợi ý vấn đề hệ thống hơn.

## 3. Phân biệt loại lỗi trước khi đề xuất giải pháp

### 3.1. Lỗi nhãn (label noise)

Nhãn có thể sai, thiếu nhất quán hoặc không đủ thông tin để xác định đáp án duy nhất. Ví dụ, ảnh mờ được gán nhãn chắc chắn; transcript bỏ sót từ; timestamp sự kiện bị lệch; hoặc graph annotation thiếu edge.

Dấu hiệu:

- Nhiều người gán nhãn không đồng thuận.
- Mẫu có loss cao qua nhiều checkpoint nhưng prediction hợp lý theo nội dung.
- Các mẫu tương tự có labels mâu thuẫn.
- Lỗi tập trung ở quy tắc annotation mơ hồ.

Hành động phù hợp: audit nhãn, làm rõ guideline, adjudication hoặc đánh dấu sample ambiguous. Không nên tăng model capacity để học một target không nhất quán.

### 3.2. Thiếu coverage dữ liệu

Train set không đại diện đủ cho deployment: thiếu lớp hiếm, điều kiện môi trường, thiết bị, ngôn ngữ, regime hoặc cấu trúc graph. Mô hình thường thất bại trên những nhóm ít xuất hiện.

Hành động: thu thập thêm dữ liệu ở slice thiếu, dùng sampling có chủ đích, cân bằng task/class khi phù hợp và kiểm tra rằng dữ liệu mới đại diện cho deployment.

### 3.3. Shortcut learning

Mô hình dựa vào tín hiệu phụ tương quan với nhãn trong train nhưng không ổn định khi triển khai: watermark, background, filename, site ID, speaker identity, timestamp hoặc node ID.

Dấu hiệu: performance giảm khi thay background/source; attribution tập trung vào vùng không liên quan; model phân loại tốt trên metadata-only baseline; hoặc group split làm kết quả giảm mạnh.

Hành động: loại bỏ shortcut không hợp lệ, đa dạng hóa dữ liệu, thiết kế split theo group và kiểm tra bằng counterfactual/intervention phù hợp.

### 3.4. Domain shift

Phân phối train và deployment khác nhau:

\[
P_{\mathrm{train}}(X,Y)\ne P_{\mathrm{deploy}}(X,Y).
\]

Shift có thể nằm ở input \(P(X)\), prior nhãn \(P(Y)\) hoặc quan hệ \(P(Y\mid X)\). Ví dụ camera mới làm thay đổi màu/độ phân giải; microphone mới làm đổi phổ âm; vocabulary mới làm đổi text distribution; sensor mới làm thay đổi scale; graph mới có degree distribution khác.

Hành động: đo theo domain, kiểm tra nguồn shift, thu thập dữ liệu target có nhãn hoặc chưa nhãn theo protocol phù hợp, và thử adaptation/normalization/architecture có lý do.

### 3.5. Giới hạn biểu diễn hoặc kiến trúc

Mô hình có thể không nắm được cấu trúc cần thiết: receptive field quá nhỏ, độ phân giải feature quá thấp, thiếu temporal context, thiếu quan hệ dài hạn hoặc message passing không đủ.

Dấu hiệu: lỗi có cấu trúc dù dữ liệu và nhãn hợp lệ; tăng dữ liệu tương tự không cải thiện; mô hình đơn giản không phân biệt được các trường hợp cần quan hệ dài hạn; hoặc lỗi tập trung ở scale/sequence length/topology cụ thể.

Hành động: thay đổi kiến trúc, receptive field, multi-scale pathway, attention, temporal context, graph aggregation hoặc output head; xác nhận bằng ablation.

### 3.6. Mismatch giữa loss và metric mục tiêu

Mô hình tối ưu cross-entropy nhưng ứng dụng cần recall lớp hiếm, ranking, calibration hoặc cost-sensitive decisions. Lỗi không nhất thiết đến từ architecture; có thể đến từ objective, threshold hoặc class weighting.

Hành động: chọn metric/loss phản ánh mục tiêu, hiệu chỉnh threshold trên validation và báo nhiều metrics để thấy trade-off.

## 4. Định lượng lỗi trước khi xem ví dụ

### 4.1. Confusion matrix

Với classification, confusion matrix \(C\) có phần tử \(C_{ij}\) là số mẫu có ground truth lớp \(i\) nhưng được dự đoán thành lớp \(j\). Nó cho biết cặp lớp thường bị nhầm:

\[
C_{ij}=\sum_{n=1}^{N}
\mathbb 1(y_n=i,\hat y_n=j).
\]

Đọc theo hàng để xem mỗi lớp thật bị phân tán sang lớp dự đoán nào. Chuẩn hóa theo hàng cho recall từng lớp; chuẩn hóa theo cột giúp xem precision theo lớp dự đoán.

### 4.2. Per-class metrics

Accuracy tổng thể có thể che giấu lớp hiếm. Báo precision, recall, F1 và support cho từng lớp; dùng macro-F1 khi mỗi lớp cần trọng số ngang nhau, weighted-F1 khi muốn phản ánh tần suất nhưng vẫn ghi rõ class support.

Với detection/segmentation, xem false positives/false negatives theo class, kích thước đối tượng, IoU threshold và vùng ảnh. Với regression, xem residual theo target range, horizon và group.

### 4.3. Loss và confidence

Loss cao có thể chỉ ra mẫu khó, sai nhãn hoặc prediction sai tự tin. Confidence thấp không đồng nghĩa prediction sai; confidence cao không bảo đảm đúng. Phân tích đồng thời:

- Correctness.
- Confidence/calibration.
- Per-sample loss.
- Margin giữa lớp dự đoán và lớp đứng thứ hai.
- Attribution hoặc input diagnostics khi cần.

### 4.4. Error rate theo slice

Với slice \(G\):

\[
\operatorname{ErrorRate}(G)
=\frac{\sum_{i\in G}\mathbb 1(\hat y_i\ne y_i)}
{|G|}.
\]

Luôn báo cả numerator và denominator. Error rate 40% trên 5 mẫu có độ bất định lớn hơn 20% trên 5.000 mẫu. Khi so sánh slices, xem confidence intervals hoặc bootstrap intervals và cân nhắc group dependence.

### 4.5. So với baseline và mức tham chiếu

Một slice có metric thấp chưa chắc là lỗi riêng của mô hình nếu slice đó vốn khó cho mọi phương pháp. So với:

- Baseline đơn giản hoặc model trước đó.
- Human/annotation agreement nếu có.
- Metric tổng thể và các slice tương tự.
- Expected operating threshold/cost.
- Kết quả của cùng model trên điều kiện kiểm soát.

Mục tiêu là tìm khoảng cách có thể cải thiện và có ý nghĩa vận hành.

## 5. Slice analysis và tìm nhóm lỗi

### 5.1. Tạo slice có ý nghĩa

Slice có thể dựa trên:

- Class/label và class pairs thường nhầm.
- Điều kiện thu thập: camera, microphone, sensor, site, thời gian.
- Input properties: resolution, duration, sequence length, graph size.
- Chất lượng: blur, noise, missing values, compression.
- Ngữ nghĩa: phủ định, số lượng, từ hiếm, event type, relation type.
- Độ khó: margin thấp, confidence thấp, loss cao.

Chỉ tạo slice từ metadata có sẵn hoặc feature được định nghĩa trước; tránh tạo hàng trăm nhóm hậu nghiệm rồi chỉ báo nhóm tệ nhất như một kết luận chắc chắn.

### 5.2. So sánh slice với phần còn lại

Với mỗi slice, tính metric trong slice và phần dữ liệu ngoài slice. Chênh lệch:

\[
\Delta_G=
\operatorname{Metric}(G)
-\operatorname{Metric}(\bar G).
\]

Định nghĩa chiều tốt/xấu rõ ràng. Với error rate, chênh lệch dương nghĩa là slice có lỗi nhiều hơn. Với accuracy/F1, chênh lệch âm nghĩa là slice kém hơn.

### 5.3. Slice discovery và multiple comparisons

Nếu thử rất nhiều điều kiện, một vài slice sẽ trông xấu chỉ do ngẫu nhiên. Để giảm false discoveries:

- Định nghĩa slice hypotheses trước khi xem test outcomes khi có thể.
- Dùng validation để khám phá và test độc lập để xác nhận.
- Yêu cầu sample count tối thiểu phù hợp.
- Dùng bootstrap/grouped bootstrap hoặc confidence intervals.
- Kiểm soát multiple comparisons khi làm phân tích suy luận nhiều nhóm.
- Lặp lại trên các seeds, thời điểm hoặc cohort độc lập.

### 5.4. Phân tích giao nhau giữa slices

Lỗi có thể chỉ xuất hiện ở giao của hai điều kiện: ảnh vật thể nhỏ trong camera đêm, audio speaker mới trong noise lớn, câu dài có phủ định kép, sensor mới ở regime tải cao hoặc node degree thấp trong graph type cụ thể.

Kiểm tra intersection có thể phát hiện vấn đề ẩn, nhưng sample size thường giảm nhanh. Báo count và uncertainty; không suy rộng từ nhóm rất nhỏ.

## 6. Dùng giải thích mô hình để hình thành giả thuyết

### 6.1. Feature attribution

Saliency maps, Integrated Gradients, Grad-CAM, SHAP hoặc permutation importance có thể gợi ý input regions/features ảnh hưởng đến prediction. Chúng hữu ích để đặt câu hỏi:

- Model có chú ý vào vật thể hay background?
- Từ phủ định có ảnh hưởng đến text score không?
- Một đoạn thời gian quan trọng có bị bỏ qua?
- Node/edge nào đóng góp lớn vào dự đoán?

Attribution phụ thuộc phương pháp, baseline, layer và output target. Heatmap đẹp không tự chứng minh model dùng feature đó theo quan hệ nhân quả.

### 6.2. Kiểm tra faithfulness

Có thể kiểm tra bằng perturbation có kiểm soát:

- Che vùng được attribution đánh giá cao và xem score thay đổi.
- Hoán đổi/loại feature để đo ảnh hưởng.
- So với random regions/features làm đối chứng.
- Kiểm tra stability của attribution qua seeds và perturbations nhỏ.

Perturbation cũng có thể tạo input ngoài phân phối, nên cần diễn giải cẩn thận. Dùng attribution như một nguồn bằng chứng, kết hợp với slice metrics và domain knowledge.

### 6.3. Counterfactual và minimal edits

Counterfactual hỏi: thay đổi input tối thiểu nào có thể làm dự đoán thay đổi? Ví dụ, đổi background, thêm noise, thay một token hoặc bỏ một edge. Cần bảo đảm biến đổi giữ tính hợp lệ của sample và không làm đổi nhãn thật ngoài dự kiến.

Counterfactual hợp lệ có thể giúp phát hiện shortcut. Counterfactual không hợp lệ có thể tạo kết luận sai về model behavior.

### 6.4. Phân biệt tương quan và nguyên nhân

Nếu tất cả ảnh từ camera A có nhiều lỗi hơn, chưa thể kết luận camera A gây lỗi. Có thể camera A chụp nhiều lớp khó hơn hoặc được dùng trong ca đêm. Cần stratify theo class/time hoặc thử controlled evaluation trên cùng điều kiện.

## 7. Từ pattern lỗi đến đề xuất cải thiện dữ liệu

### 7.1. Khi nào nên thu thập thêm dữ liệu?

Thu thập thêm khi lỗi tập trung ở những điều kiện deployment ít xuất hiện trong train, class support thấp hoặc coverage của input properties chưa đủ. Cần xác định rõ:

- Slice nào thiếu?
- Cần bao nhiêu mẫu và diversity nào?
- Có cần labels mới hay dữ liệu chưa gán nhãn?
- Sampling có đại diện deployment không?
- Cách annotation và quality control nào cần bổ sung?

Không chỉ tăng số lượng tổng thể; thêm nhiều mẫu từ slice đã phổ biến có thể không giải quyết lỗi ở slice hiếm.

### 7.2. Active learning và targeted sampling

Có thể ưu tiên mẫu:

- Confidence thấp hoặc margin nhỏ.
- Loss cao lặp lại qua nhiều checkpoints.
- Đại diện cho slice có error rate cao.
- Bất đồng giữa nhiều models/annotators.
- Có giá trị phủ vùng feature space còn thiếu.

Uncertainty sampling dễ tập trung vào outliers/noisy labels. Nên kết hợp diversity, slice coverage và human review để tránh chỉ thu thập những mẫu bất thường.

### 7.3. Sửa nhãn và guideline

Nếu audit cho thấy label noise:

1. Lấy mẫu có hệ thống từ nhóm nghi ngờ.
2. Cho annotator độc lập gán nhãn theo guideline.
3. Phân xử các bất đồng.
4. Cập nhật guideline và ví dụ biên.
5. Đánh giá lại inter-annotator agreement.
6. Huấn luyện lại và so sánh trên test labels được giữ độc lập.

Không tự động đổi nhãn chỉ vì model dự đoán khác nhãn cũ. Mô hình có thể sai; cần quy trình xác minh.

### 7.4. Cân bằng và sampling

Class weighting, oversampling hoặc balanced batches có thể giúp lớp hiếm có gradient đủ lớn. Nhưng oversampling lặp lại ít mẫu có thể overfit; class weighting thay đổi objective và có thể ảnh hưởng calibration. Cần đo per-class precision/recall, calibration và performance tổng thể.

### 7.5. Augmentation có mục tiêu

Nếu lỗi tập trung ở điều kiện ánh sáng, noise hoặc biến thiên scale, augmentation có thể mô phỏng những điều kiện đó. Chỉ áp dụng khi:

- Biến đổi hợp lệ với semantics/label.
- Phản ánh biến thiên deployment.
- Không phá thông tin nhỏ cần dự đoán.
- Được đánh giá bằng ablation.

### 7.6. Data cleaning và pipeline

Lỗi do ảnh decode sai, sample rate không thống nhất, tokenization lỗi, timestamp lệch, missing values bị điền sai hoặc graph edges bị rơi cần sửa pipeline. Đây thường là biện pháp trực tiếp hơn thay kiến trúc.

## 8. Từ pattern lỗi đến đề xuất cải thiện kiến trúc

### 8.1. Ảnh: lỗi theo kích thước/vị trí

Pattern: vật thể nhỏ hoặc ở rìa ảnh bị bỏ sót.

Giả thuyết: downsampling làm mất chi tiết; receptive field/feature pyramid chưa phù hợp; crop train không đại diện.

Đề xuất:

- Tăng input resolution nếu compute cho phép.
- Dùng multi-scale features/FPN hoặc feature pyramid.
- Giảm stride sớm hoặc thêm high-resolution branch.
- Kiểm tra anchor/decoder và loss cho object sizes nếu là detection.

Xác nhận bằng per-size AP/recall, latency, memory và cùng evaluation split.

### 8.2. Âm thanh: lỗi theo thời lượng và noise

Pattern: event dài hoặc âm thanh trong noise bị nhận dạng sai.

Giả thuyết: crop quá ngắn, receptive field thời gian thiếu, pooling làm mất event order hoặc encoder chưa robust với microphone noise.

Đề xuất:

- Tăng context window hoặc dùng chunking/hierarchical encoder.
- Dùng temporal attention/TCN hoặc pooling có nhận biết thời gian.
- Chuẩn hóa sample rate và kiểm tra spectrogram settings.
- Bổ sung augmentation noise/reverb đại diện.

Đánh giá theo event duration, SNR, microphone và false alarm/miss rates.

### 8.3. Văn bản: lỗi theo phủ định và phụ thuộc dài

Pattern: câu có phủ định, quan hệ xa hoặc nhiều mệnh đề bị nhầm.

Giả thuyết: truncation, tokenizer, pooling hoặc model context chưa đủ; dữ liệu train ít ví dụ về cấu trúc ngôn ngữ đó.

Đề xuất:

- Kiểm tra truncation/tokenizer trước.
- Tăng context length khi giới hạn sequence là nguyên nhân.
- Dùng contextual Transformer hoặc attention pooling phù hợp.
- Bổ sung examples có phủ định/quan hệ dài và kiểm tra labels.

Không tăng model size trước khi xác minh token bị cắt hoặc preprocessing sai.

### 8.4. Chuỗi thời gian: lỗi theo horizon/regime

Pattern: dự báo tốt ngắn hạn nhưng kém ở horizon dài hoặc sau regime change.

Giả thuyết: receptive field ngắn, thiếu covariates, seasonality thay đổi hoặc train/test temporal shift.

Đề xuất:

- Tăng lịch sử hoặc dùng multi-scale temporal encoder.
- Thêm known future covariates nếu có thật tại inference.
- Dùng decomposition/seasonal features hoặc regime-aware model.
- Dùng probabilistic forecasting nếu target có bất định lớn.

Đánh giá theo horizon, regime và chronological test; tránh future leakage.

### 8.5. Đồ thị: lỗi theo degree/quan hệ

Pattern: node degree thấp, graph lớn hoặc relation hiếm có lỗi cao.

Giả thuyết: neighborhood sampling thiếu context, over-smoothing, thiếu edge types hoặc graph split không đại diện.

Đề xuất:

- Thử GraphSAGE sampling, attention hoặc relation-specific message passing.
- Thêm residual/jumping knowledge để giữ thông tin tầng nông.
- Điều chỉnh neighborhood depth và sampling.
- Thu thập graph/subgraph đại diện cho relation hiếm.

Đánh giá theo degree bucket, relation type, graph size và split theo entity/time.

### 8.6. Thay đổi kiến trúc không phải lựa chọn duy nhất

Một pattern có thể do data, objective hoặc inference threshold. Ví dụ false negatives nhiều có thể cần class weighting hoặc threshold tuning; không nhất thiết cần backbone lớn hơn. Hãy đối chiếu nguyên nhân với loại can thiệp.

## 9. Bảng ánh xạ pattern lỗi sang hành động

| Pattern quan sát | Kiểm tra đầu tiên | Đề xuất dữ liệu | Đề xuất kiến trúc/objective |
| --- | --- | --- | --- |
| Lớp hiếm recall thấp | Support, label quality, confusion pairs | Thu thập/oversample có kiểm soát | Class-weighted loss, balanced sampling |
| Lỗi theo camera/site | Split và metadata leakage | Bổ sung domain coverage | Domain normalization/adaptation |
| Vật thể nhỏ bị bỏ sót | Resolution/crop/label boxes | Ảnh độ phân giải cao | Multi-scale/FPN, high-resolution branch |
| Audio SNR thấp | Sample rate, noise profile | Thêm recordings đa SNR | Longer context, temporal attention |
| Câu có phủ định bị nhầm | Tokenizer/truncation/labels | Thêm hard examples đã kiểm chứng | Context length, contextual encoder |
| Forecast horizon dài kém | Temporal split/covariates | Thêm lịch sử và regime | Multi-scale temporal model |
| Node degree thấp kém | Graph construction/edge coverage | Thêm nodes/relations đại diện | Neighbor sampling, residual GNN |
| Confidence cao nhưng sai | Calibration và label audit | Thêm hard/ambiguous reviewed samples | Calibration/loss/ensemble nếu cần |
| Attribution vào background | Counterfactual/group split | Đa dạng hóa background/source | Invariance/attention design có kiểm chứng |
| Loss cao nhưng nhãn mơ hồ | Annotation agreement | Sửa guideline/adjudicate | Robust loss chỉ khi có lý do |

Đây là bản đồ gợi ý chẩn đoán, không phải luật tự động. Mỗi đề xuất cần được xác minh với dữ liệu và ràng buộc triển khai cụ thể.

## 10. Ưu tiên đề xuất theo tác động và chi phí

### 10.1. Ước lượng mức ưu tiên

Một cách xếp hạng đơn giản:

\[
\operatorname{Priority}
=\frac{\operatorname{ExpectedImpact}
\times\operatorname{EvidenceStrength}
\times\operatorname{Coverage}}
{\operatorname{Cost}\times\operatorname{Risk}}.
\]

Đây là heuristic để thảo luận, không phải metric khoa học. Có thể chấm từng thành phần theo thang nội bộ, nhưng phải ghi rõ giả định và người đánh giá.

### 10.2. Ma trận impact-effort

| | Effort thấp | Effort cao |
| --- | --- | --- |
| Impact cao | Ưu tiên thử sớm | Lập thí nghiệm/roadmap |
| Impact thấp | Làm khi có cơ hội | Hoãn hoặc loại bỏ |

Ví dụ, sửa preprocessing sai thường có impact cao và effort thấp. Thay toàn bộ backbone có thể effort cao và cần bằng chứng rõ hơn.

### 10.3. Tính coverage và chi phí

Một lỗi có error rate cao nhưng chỉ xuất hiện ở vài mẫu có thể ít tác động tổng thể; một lỗi nhẹ nhưng ảnh hưởng phần lớn traffic có thể quan trọng hơn. Ước lượng:

- Tỷ lệ slice trong deployment.
- Severity/cost của lỗi trong slice.
- Số lượng mẫu cần thu thập hoặc audit.
- Compute, latency và memory sau thay đổi.
- Rủi ro regression trên các slice hiện đang tốt.

### 10.4. Đề xuất phải có tiêu chí thành công

Mỗi proposal cần nêu trước:

- Pattern lỗi mục tiêu.
- Metric chính và slice được kỳ vọng cải thiện.
- Guardrail metrics không được suy giảm quá mức.
- Dataset/split dùng đánh giá.
- Compute/tuning budget.
- Điều kiện chấp nhận hoặc rollback.

## 11. Thiết kế thí nghiệm xác nhận giả thuyết

### 11.1. Baseline cố định

Lưu checkpoint, preprocessing, data version, seed và evaluation script của baseline. Nếu baseline thay đổi giữa các thí nghiệm, khó xác định tác động của can thiệp.

### 11.2. Thay một yếu tố trước

Khi có thể, thay một yếu tố mỗi lần:

- Data-only: thêm hoặc làm sạch dữ liệu, giữ architecture.
- Augmentation-only: đổi transform, giữ model/training budget.
- Architecture-only: đổi block/head, giữ data split và objective.
- Objective-only: đổi loss/sampling, giữ backbone.

Sau đó mới chạy combination experiments để đo interaction.

### 11.3. Ablation matrix

| Run | Data change | Architecture change | Mục tiêu |
| --- | --- | --- | --- |
| A | Không | Không | Baseline |
| B | Có | Không | Đo tác động dữ liệu |
| C | Không | Có | Đo tác động kiến trúc |
| D | Có | Có | Đo tương tác |

Giữ seed hoặc dùng nhiều seeds có kiểm soát; ghi compute và hyperparameter search budget.

### 11.4. Đánh giá tổng thể và theo slice

Một thay đổi chỉ tốt nếu cải thiện mục tiêu mà không tạo regression nghiêm trọng. Báo:

- Primary metric toàn bộ test.
- Metric của slice mục tiêu.
- Guardrail metrics của slice quan trọng khác.
- Per-class metrics và calibration nếu confidence được sử dụng.
- Latency, memory, throughput và model size.

### 11.5. Confidence intervals và paired comparison

Nếu hai model dự đoán trên cùng test samples, dùng paired bootstrap hoặc kiểm định phù hợp để ước lượng uncertainty của chênh lệch. Nếu samples phụ thuộc theo subject/site/time, resample theo group. Không coi từng frame/window là độc lập khi chúng cùng một recording.

### 11.6. Giữ test set cho xác nhận cuối

Dùng train/validation để khám phá và chọn đề xuất. Test set được giữ cho đánh giá cuối sau khi quyết định pipeline. Nếu liên tục xem test slices để chọn can thiệp, test dần trở thành validation và kết quả sẽ lạc quan.

## 12. PyTorch: ghi nhận lỗi ở cấp mẫu

### 12.1. Tạo prediction records

Ví dụ dưới đây giả định batch cung cấp input, labels và metadata gồm sample ID cùng các thuộc tính slice. Model trả logits shape \([B,C]\). Không cần giữ raw inputs trong bảng phân tích nếu chỉ cần metadata và scores.

```python
import torch
import torch.nn.functional as F


@torch.no_grad()
def collect_classification_records(
    model, loader, device, model_version
):
    model.eval()
    records = []

    for batch in loader:
        inputs = batch["inputs"].to(device)
        labels = batch["labels"].to(device, dtype=torch.long)
        logits = model(inputs)
        probabilities = F.softmax(logits.float(), dim=1)
        confidence, predictions = probabilities.max(dim=1)
        losses = F.cross_entropy(
            logits.float(), labels, reduction="none"
        )

        for index in range(labels.shape[0]):
            records.append({
                "sample_id": batch["sample_id"][index],
                "y_true": int(labels[index].item()),
                "y_pred": int(predictions[index].item()),
                "confidence": float(confidence[index].item()),
                "loss": float(losses[index].item()),
                "correct": bool(
                    predictions[index].eq(labels[index]).item()
                ),
                "model_version": model_version,
                "site": batch["site"][index],
                "condition": batch["condition"][index],
            })

    return records
```

Ở thực tế, metadata fields phụ thuộc dataset. Hãy giữ sample IDs ổn định để truy xuất mẫu gốc, nhưng loại bỏ identifiers nhạy cảm khỏi báo cáo chia sẻ.

### 12.2. Tổng hợp error rate theo slice

```python
import pandas as pd


def summarize_error_slices(records, slice_columns):
    frame = pd.DataFrame.from_records(records)
    if frame.empty:
        raise ValueError("Không có prediction records")

    summaries = []
    for column in slice_columns:
        grouped = frame.groupby(column, dropna=False)
        for value, group in grouped:
            count = len(group)
            errors = int((~group["correct"]).sum())
            summaries.append({
                "slice": column,
                "value": value,
                "count": count,
                "errors": errors,
                "error_rate": errors / count if count else float("nan"),
                "mean_loss": float(group["loss"].mean()),
                "mean_confidence": float(group["confidence"].mean()),
            })

    return pd.DataFrame(summaries).sort_values(
        ["error_rate", "count"], ascending=[False, False]
    )
```

Bảng này giúp tìm nhóm cần xem xét, nhưng chưa có confidence intervals và chưa kiểm soát multiple comparisons. Chỉ diễn giải các slice đủ mẫu; xác nhận pattern trên validation/test độc lập và theo group nếu dữ liệu phụ thuộc.

### 12.3. Kiểm tra confusion pairs

```python
from collections import Counter


def most_common_confusions(records, top_k=10):
    pairs = Counter(
        (row["y_true"], row["y_pred"])
        for row in records
        if not row["correct"]
    )
    return pairs.most_common(top_k)
```

Confusion pairs giúp xác định lớp nào bị nhầm với lớp nào. Cần kết hợp xem examples và label definitions; hai lớp gần nghĩa có thể cần taxonomy/guideline rõ hơn thay vì chỉ tăng capacity.

## 13. Ví dụ quy trình phân tích lỗi và đề xuất

Giả sử mô hình phân loại ảnh sản phẩm có accuracy tổng thể 94%, nhưng nhóm ảnh chụp trong điều kiện thiếu sáng có accuracy 72%. Các bước:

**Bước 1 — Xác minh slice:** kiểm tra sample counts, class composition và camera/site distribution. Đảm bảo nhóm thiếu sáng được gán bằng metadata hoặc tiêu chí định lượng ổn định.

**Bước 2 — Xem lỗi:** kiểm tra false predictions, crop, exposure, blur và labels. Xác minh các lỗi không phải do ảnh hỏng hoặc annotation sai.

**Bước 3 — Hình thành giả thuyết:** model phụ thuộc color/texture và train set thiếu ảnh thiếu sáng; hoặc preprocessing làm noise khuếch đại.

**Bước 4 — Đề xuất data:** thu thập ảnh thiếu sáng từ nhiều sản phẩm/camera, cân bằng class trong slice và thử brightness/noise augmentation có giới hạn.

**Bước 5 — Đề xuất architecture nếu có bằng chứng:** nếu ảnh thiếu sáng làm feature map mất chi tiết, thử normalization phù hợp hoặc backbone/feature extractor robust hơn. Không mặc định cần model lớn hơn.

**Bước 6 — Ablation:** baseline, data addition only, augmentation only, architecture change only và tổ hợp. Giữ test set theo camera/time chưa dùng để tuning.

**Bước 7 — Đánh giá:** báo accuracy/macro-F1 tổng thể, slice recall, confusion pairs, confidence calibration và latency. Chấp nhận thay đổi nếu slice mục tiêu cải thiện có ý nghĩa mà không gây regression quá mức ở các nhóm khác.

Ví dụ này minh họa cách biến một chênh lệch metric thành quy trình kiểm chứng. Accuracy 72% là dữ kiện giả định cho bài tập, không phải kết quả thực nghiệm của module.

## 14. Các lỗi thường gặp trong error analysis

### 14.1. Chỉ xem những mẫu sai dễ thấy

Một vài ví dụ trực quan có thể không đại diện cho pattern chung. Dùng sampling có hệ thống: random errors, high-confidence errors, high-loss cases và slices quan trọng.

### 14.2. Chỉ tối ưu metric tổng thể

Accuracy tổng thể có thể tăng trong khi recall của lớp hiếm giảm. Báo per-class/slice metrics và đặt guardrails.

### 14.3. Suy ra nguyên nhân từ attribution

Heatmap tập trung vào background không chứng minh background gây prediction. Cần controlled perturbations, group splits hoặc data interventions để kiểm tra.

### 14.4. Nhầm lỗi dữ liệu với lỗi kiến trúc

Nhãn sai, timestamp lệch hoặc preprocessing bug không được giải quyết bằng backbone mới. Kiểm tra pipeline và labels trước khi sửa model.

### 14.5. Tạo quá nhiều slices

Thử nhiều combinations có thể tạo slice thấp do ngẫu nhiên. Đặt minimum support, dùng validation discovery/test confirmation và báo uncertainty.

### 14.6. Chỉ sửa đúng slice mà quên regression

Thêm hard examples hoặc class weighting có thể làm false positives tăng ở lớp khác. Luôn xem tổng thể và guardrail metrics.

### 14.7. Thay nhiều thành phần cùng lúc

Nếu vừa đổi data, augmentation, architecture và loss, không thể biết thành phần nào giúp hoặc gây hại. Chạy ablation tuần tự và combination có thiết kế.

### 14.8. Dùng test set như dashboard tuning

Liên tục chọn đề xuất theo test error slices gây overfitting vào test. Dùng validation cho vòng phân tích lặp; giữ test cho xác nhận cuối hoặc dùng test mới theo thời gian.

## 15. Bài tập tự kiểm tra

Các con số dưới đây là tình huống luyện tập, không phải benchmark.

### Bài 1 — Error slice

Mô hình có 92% accuracy tổng thể. Trên slice camera đêm, 45/100 mẫu bị sai; trên camera ngày, 30/400 mẫu bị sai. Tính error rate mỗi slice và nêu điều cần kiểm tra trước khi kết luận camera đêm gây lỗi.

### Bài 2 — Label noise

Một nhóm mẫu có loss cao, nhưng hai annotators thường xuyên bất đồng. Nên đề xuất thay đổi dữ liệu hay kiến trúc trước? Nêu quy trình xác minh.

### Bài 3 — Shortcut

Grad-CAM tập trung vào watermark ở góc ảnh. Nêu hai giả thuyết và một can thiệp có kiểm soát để kiểm tra shortcut learning.

### Bài 4 — Architecture

Object detector bỏ sót vật thể nhỏ, nhưng phát hiện tốt vật thể lớn. Nêu hai nguyên nhân kiến trúc có thể có và hai đề xuất cần ablation.

### Bài 5 — Temporal failure

Forecasting model tốt ở horizon 1–3 nhưng sai lớn ở horizon 12–24 sau một regime change. Nêu những kiểm tra dữ liệu và thay đổi mô hình có thể thử.

### Bài 6 — Slice significance

Slice A có error rate 50% trên 8 mẫu; slice B có error rate 22% trên 1.000 mẫu. Vì sao không nên chỉ xếp A là vấn đề ưu tiên nhất?

### Bài 7 — Experiment design

Một nhóm vừa thêm dữ liệu, đổi backbone và đổi loss trong cùng run; metric tăng 2 điểm. Vì sao chưa thể biết nguyên nhân? Đề xuất ablation tối thiểu.

### Bài 8 — Test leakage

Nhóm liên tục xem test errors để sửa augmentation và architecture. Vì sao kết quả cuối có thể lạc quan? Thiết kế lại vòng lặp.

### Đáp án và hướng tự đối chiếu

**Bài 1.** Camera đêm có error rate \(45/100=45\%\); camera ngày \(30/400=7,5\%\). Trước khi kết luận, kiểm tra class composition, sample quality, site/device overlap, thời gian, annotation và uncertainty; có thể camera đêm chứa nhiều lớp khó hơn.

**Bài 2.** Ưu tiên audit nhãn. Lấy mẫu độc lập, cho annotators gán nhãn theo guideline, adjudicate bất đồng và làm rõ trường hợp mơ hồ. Chỉ huấn luyện lại sau khi target labels đáng tin cậy.

**Bài 3.** Có thể watermark tương quan với class trong train; hoặc Grad-CAM phản ánh vùng liên quan gián tiếp. Thử che/đổi watermark trong khi giữ nội dung, so với perturbation vùng ngẫu nhiên, và đánh giá trên nguồn không có watermark.

**Bài 4.** Feature map có thể mất chi tiết do downsampling sớm; detector có thể thiếu multi-scale features/anchors phù hợp. Thử tăng resolution hoặc giảm stride sớm; thêm FPN/multi-scale head. Đo AP/recall theo object size và latency.

**Bài 5.** Kiểm tra chronological split, covariates, missingness, change point và leakage. Thử tăng context, multi-scale temporal model, regime features hoặc probabilistic forecasts; đánh giá riêng từng horizon trên giai đoạn tương lai độc lập.

**Bài 6.** Slice A chỉ có 8 mẫu nên estimate biến động lớn; slice B ảnh hưởng nhiều mẫu hơn và có thể có tác động deployment lớn hơn. Cần confidence intervals, slice prevalence, severity và chi phí xử lý.

**Bài 7.** Nhiều yếu tố thay đổi cùng lúc nên không tách được hiệu ứng. Chạy baseline, data-only, architecture-only, loss-only; sau đó mới chạy tổ hợp để đo tương tác, với cùng splits/seeds/budget.

**Bài 8.** Test đã trở thành dữ liệu lựa chọn mô hình, gây overfitting vào test. Chuyển vòng lặp khám phá sang validation, khóa pipeline/checkpoint trước khi chạy test cuối hoặc dùng một test cohort mới chưa được quan sát.

## 16. Checklist liên kết lỗi với cải thiện

### Thu thập và xác minh

- [ ] Lưu sample ID, y_true, y_pred, confidence/loss, model version và metadata hợp lệ.
- [ ] Xác minh preprocessing, label mapping và annotation trước khi phân tích model.
- [ ] Có primary metrics, per-class metrics và các slice quan trọng.

### Tìm pattern

- [ ] Phân tích confusion pairs và high-confidence errors.
- [ ] So error rates theo class, domain, condition, input size/length và quality.
- [ ] Báo sample counts, uncertainty và group dependence.
- [ ] Tránh kết luận từ slice nhỏ hoặc multiple comparisons không kiểm soát.

### Hình thành giả thuyết

- [ ] Nêu pattern quan sát và nguyên nhân có thể.
- [ ] Phân biệt label noise, coverage gap, shortcut, domain shift, architecture và objective mismatch.
- [ ] Dùng attribution/counterfactual như bằng chứng gợi ý, không xem là kết luận nhân quả.
- [ ] Xác định dữ liệu hoặc thí nghiệm cần để phân biệt các giả thuyết.

### Chọn can thiệp

- [ ] Đề xuất data collection/cleaning/augmentation nếu nguyên nhân thuộc dữ liệu.
- [ ] Đề xuất architecture/objective nếu có bằng chứng về giới hạn biểu diễn hoặc loss.
- [ ] Ước lượng impact, coverage, cost, risk và regression.
- [ ] Định nghĩa metric mục tiêu và guardrails trước khi chạy.

### Xác nhận

- [ ] Giữ baseline, split, seed và compute budget được ghi lại.
- [ ] Chạy ablation data-only, architecture-only và combination khi phù hợp.
- [ ] Đánh giá cả overall và target slices trên validation/test độc lập.
- [ ] Dùng paired/grouped bootstrap khi samples phụ thuộc.
- [ ] Giữ test set cho xác nhận cuối, không dùng làm dashboard tuning.

**Ghi nhớ:** Phân tích lỗi có giá trị khi nó chuyển được từ prediction records sang pattern có thể lặp lại, từ pattern sang giả thuyết nguyên nhân, rồi thành can thiệp có tiêu chí thành công. Kiểm tra nhãn, pipeline, coverage và domain shift trước khi thay kiến trúc. Dùng slice analysis, confusion pairs và attribution để tìm hướng; dùng data-only/architecture-only ablations và test độc lập để xác nhận. Báo cả tác động tổng thể, slice mục tiêu, uncertainty, chi phí và regression để chọn cải thiện thực sự hữu ích.
