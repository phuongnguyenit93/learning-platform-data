# Chia sẻ kết quả âm và thử nghiệm không ủng hộ giả thuyết

## 1. Vì sao cần chia sẻ kết quả âm?

Một nhóm phát triển mô hình dự đoán rời bỏ khách hàng giả thuyết rằng bổ sung dữ liệu hành vi trong 7 ngày gần nhất sẽ cải thiện ROC-AUC ít nhất 0,02. Nhóm thử nghiệm nhiều cách tạo feature, chạy nhiều seed và so sánh với baseline. Kết quả cuối cho thấy mức tăng rất nhỏ; khoảng tin cậy của chênh lệch bao gồm cả không cải thiện lẫn một mức cải thiện có ý nghĩa thực tế.

Nếu nhóm chỉ công bố thử nghiệm thành công hoặc chỉ giữ lại lần chạy có điểm cao nhất, cộng đồng sẽ khó biết feature mới thực sự có ích hay không. Các nhóm khác có thể lặp lại cùng hướng thử, tốn tài nguyên và đưa ra quyết định dựa trên một bức tranh bằng chứng bị chọn lọc.

**Kết quả âm (negative result)** là kết quả không ủng hộ giả thuyết hoặc không cho thấy hiệu quả như kỳ vọng. Nó vẫn là bằng chứng có giá trị nếu câu hỏi được xác định rõ, thiết kế phù hợp, dữ liệu đủ chất lượng và độ bất định được báo cáo trung thực.

Chia sẻ kết quả âm giúp:
- Tránh lặp lại thử nghiệm đã cho kết quả không ủng hộ giả thuyết.
- Giảm thiên lệch công bố và thiên lệch chọn kết quả.
- Cung cấp bằng chứng về giới hạn của phương pháp, feature hoặc giả định.
- Giúp người khác đánh giá mức độ chắc chắn và khả năng khái quát hóa.
- Cải thiện quyết định đầu tư dữ liệu, compute và thời gian nghiên cứu.
- Tạo cơ sở cho tổng hợp bằng chứng qua nhiều nhóm và nhiều bối cảnh.

Trong module **AI_MACHINE_LEARNING**, người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Bài học này tập trung vào việc ghi nhận và chia sẻ toàn bộ bằng chứng thực nghiệm, kể cả khi một phương pháp không vượt baseline hoặc giả thuyết ban đầu không được dữ liệu ủng hộ.

Sau bài học, người học có thể:

1. Phân biệt kết quả âm, kết quả chưa kết luận, thử nghiệm thất bại và kết quả trái chiều.
2. Giải thích vì sao không bác bỏ giả thuyết không đồng nghĩa chứng minh không có hiệu ứng.
3. Diễn giải effect size, confidence interval, p-value và practical significance.
4. Hiểu vai trò của sample size, statistical power và minimum detectable effect.
5. Nhận diện publication bias, selective reporting, p-hacking và optional stopping.
6. Thiết kế preregistration và analysis plan cho thử nghiệm ML.
7. Phân biệt phân tích confirmatory với exploratory.
8. Báo cáo đầy đủ baseline, metric, split, seed, hyperparameter và chi phí tính toán.
9. Chia sẻ cả lần chạy thất bại, kết quả không thuận lợi và giới hạn dữ liệu.
10. Tạo artifact đủ thông tin để người khác kiểm tra và tái lập.
11. Dùng kết quả âm để quyết định dừng, điều chỉnh hoặc chuyển hướng nghiên cứu.
12. Viết báo cáo kết quả âm có cấu trúc và không phóng đại kết luận.

## 2. Phân loại kết quả thực nghiệm

Không phải mọi thử nghiệm không thành công đều là kết quả âm. Cần phân biệt trạng thái để người đọc hiểu bằng chứng thực sự nói lên điều gì.

### 2.1. Kết quả dương (positive result)

Dữ liệu ủng hộ giả thuyết đã định trước theo tiêu chí phân tích. Ví dụ:
- Mô hình mới cải thiện metric chính so với baseline.
- Confidence interval cho chênh lệch nằm trên ngưỡng cải thiện tối thiểu có ý nghĩa.
- Hiệu quả lặp lại qua seed, fold hoặc tập dữ liệu độc lập.

Kết quả dương vẫn cần báo độ lớn hiệu ứng, độ bất định, điều kiện áp dụng và chi phí.

### 2.2. Kết quả âm hoặc null result

Kết quả không cho thấy hiệu quả theo hướng kỳ vọng hoặc không đạt tiêu chí đã đặt.

Ví dụ:
- Feature mới không cải thiện metric chính.
- Mô hình phức tạp không tốt hơn baseline đơn giản.
- Data augmentation không tăng khả năng tổng quát hóa.
- Một giả thuyết về nhóm feature không được dữ liệu ủng hộ.

Kết quả âm không nhất thiết có nghĩa hiệu ứng bằng 0. Nó có thể cho thấy hiệu ứng nhỏ, dữ liệu chưa đủ chính xác hoặc hiệu quả chỉ xuất hiện trong điều kiện chưa được kiểm tra.

### 2.3. Kết quả chưa kết luận được (inconclusive result)

Ước lượng có độ bất định lớn đến mức dữ liệu chưa phân biệt được:
- Không có hiệu ứng.
- Hiệu ứng nhỏ.
- Hiệu ứng có ý nghĩa thực tế.

Ví dụ chênh lệch ROC-AUC là +0,01 nhưng khoảng tin cậy 95% từ −0,02 đến +0,04. Kết quả này không xác nhận cải thiện và cũng không loại trừ một cải thiện đáng kể.

Đây không phải bằng chứng tương đương với “không có hiệu ứng”.

### 2.4. Thử nghiệm thất bại về quy trình (failed/invalid experiment)

Thử nghiệm không tạo ra bằng chứng có thể diễn giải vì một lỗi thiết kế hoặc vận hành:
- Pipeline bị lỗi hoặc không hoàn tất.
- Nhãn sai hoặc không được định nghĩa nhất quán.
- Leakage giữa train và test.
- Instrumentation ghi metric sai.
- Nhánh thử nghiệm không được phân bổ ngẫu nhiên đúng.
- Dữ liệu thiếu hoặc hỏng ngoài kế hoạch.

Cần báo cáo lỗi và quyết định loại kết quả khỏi phân tích xác nhận. Không nên gắn nhãn một lần chạy lỗi là “kết quả âm” về mặt khoa học.

### 2.5. Kết quả trái chiều hoặc phụ thuộc bối cảnh

Một phương pháp có thể:
- Tốt hơn trên dataset A nhưng kém hơn trên dataset B.
- Tăng recall nhưng giảm precision.
- Có lợi với nhóm khách hàng mới nhưng không có lợi với nhóm cũ.
- Tốt ở một seed nhưng không ổn định qua nhiều seed.

Kết quả này không nên bị ép thành một kết luận nhị phân. Cần mô tả bối cảnh, metric, subgroup và mức bất định.

## 3. Giả thuyết cần được xác định trước

### 3.1. Chuyển ý tưởng thành giả thuyết kiểm tra được

Một giả thuyết tốt xác định:
- Đối tượng hoặc population.
- Can thiệp/phương pháp được so sánh.
- Baseline hoặc control.
- Outcome chính.
- Hướng kỳ vọng.
- Mức hiệu ứng có ý nghĩa thực tế.
- Khoảng thời gian và điều kiện đánh giá.

Ví dụ chưa đủ cụ thể:

“Feature hành vi sẽ giúp mô hình tốt hơn.”

Ví dụ cụ thể hơn:

“Trên tập khách hàng mới thuộc giai đoạn đánh giá đã định, bổ sung nhóm feature hành vi 7 ngày gần nhất vào baseline sẽ tăng ROC-AUC ít nhất 0,02, đo trên cùng temporal holdout và cùng quy trình huấn luyện.”

### 3.2. Xác định primary outcome

Nên chọn một metric chính gắn với mục tiêu ra quyết định. Các metric khác được phân loại thành:
- Secondary outcomes.
- Guardrail metrics.
- Exploratory metrics.

Nếu sau khi xem kết quả mới chọn metric có lợi nhất làm metric chính, xác suất kết luận dương giả tăng lên.

### 3.3. Xác định hướng và ngưỡng hiệu quả

Cần làm rõ:
- Hiệu ứng theo hướng nào được xem là có lợi?
- Mức cải thiện nhỏ nhất có giá trị thực tế là bao nhiêu?
- Mức suy giảm nào là không chấp nhận được?
- Chi phí tính toán hoặc độ trễ tăng bao nhiêu thì không còn đáng giá?

Một cải thiện metric rất nhỏ có thể không bù được chi phí triển khai.

### 3.4. Giả thuyết không và giả thuyết đối

Trong kiểm định frequentist đơn giản:
- H₀: không có chênh lệch theo tham số đang xét.
- H₁: có chênh lệch hoặc chênh lệch theo hướng định trước.

Ví dụ với chênh lệch metric Δ = M_new − M_baseline:
- H₀: Δ = 0.
- H₁ hai phía: Δ ≠ 0.
- H₁ một phía: Δ > 0, nếu hướng này được xác định trước và phù hợp câu hỏi.

Kiểm định thống kê chỉ trả lời câu hỏi trong mô hình xác suất và giả định đã chọn. Nó không tự quyết định hiệu quả có ý nghĩa nghiệp vụ hay không.

## 4. “Không có bằng chứng về hiệu ứng” khác “có bằng chứng không có hiệu ứng”

Đây là phân biệt quan trọng nhất khi viết kết luận âm.

### 4.1. Không bác bỏ H₀ không chứng minh H₀ đúng

Nếu p-value lớn hơn ngưỡng α, ta không có đủ bằng chứng để bác bỏ H₀ theo phép kiểm định đã chọn.

Điều đó không chứng minh:
- Hai phương pháp hoàn toàn giống nhau.
- Hiệu ứng bằng 0.
- Mọi hiệu ứng có ý nghĩa thực tế đều đã bị loại trừ.

Một thử nghiệm có sample size nhỏ có thể không phát hiện được hiệu ứng thật.

### 4.2. Khoảng tin cậy giúp hiểu điều gì còn phù hợp với dữ liệu

Giả sử chênh lệch metric được ước lượng là:

**Δ̂ = +0,004; 95% CI = [−0,012; +0,020]**.

Dữ liệu phù hợp với:
- Một mức suy giảm nhỏ.
- Không có chênh lệch.
- Một mức cải thiện đến khoảng +0,020.

Không thể kết luận phương pháp mới vô ích. Kết luận phù hợp hơn là thử nghiệm chưa chứng minh được cải thiện và vẫn còn bất định về hiệu ứng có thể có.

### 4.3. Khi nào có thể kết luận hiệu ứng nhỏ hơn ngưỡng thực tế?

Nếu nhóm định nghĩa trước biên tương đương ±δ, có thể thực hiện equivalence testing.

Ví dụ:
- Mức cải thiện nhỏ hơn 0,01 ROC-AUC được xem là không có giá trị triển khai.
- Kiểm định tương đương đánh giá liệu hiệu ứng có nằm trong khoảng [−0,01; +0,01] hay không.
- TOST (two one-sided tests) là một cách thực hiện kiểm định tương đương.
- Với mức ý nghĩa 5%, thường xem xét confidence interval 90% trong cách diễn giải TOST hai phía.

Chỉ khi thiết kế, giả định và kết quả kiểm định tương đương phù hợp mới có thể nói dữ liệu ủng hộ rằng hiệu ứng nằm trong biên không đáng kể đã định trước. Không được thay thế bằng việc nhìn p-value của kiểm định khác lớn hơn 0,05.

### 4.4. Kết luận phải phản ánh mức bằng chứng

| Kết quả | Kết luận phù hợp |
| --- | --- |
| Ước lượng cải thiện rõ, CI vượt ngưỡng có ý nghĩa | Có bằng chứng ủng hộ cải thiện |
| p-value lớn, CI rộng | Chưa đủ bằng chứng; kết quả chưa kết luận |
| CI hẹp quanh 0 và nằm trong biên tương đương định trước | Có bằng chứng hiệu ứng nhỏ hơn ngưỡng thực tế |
| Ước lượng suy giảm rõ, CI không chứa 0 | Có bằng chứng phương pháp làm giảm metric |
| Chỉ một subgroup có hiệu ứng | Bằng chứng phụ thuộc nhóm; cần xác nhận và kiểm soát multiplicity |

## 5. Effect size và Practical Significance

### 5.1. Báo độ lớn hiệu ứng

Không chỉ báo “có/không có ý nghĩa thống kê”. Cần báo:
- Metric baseline.
- Metric của phương pháp mới.
- Chênh lệch tuyệt đối.
- Chênh lệch tương đối nếu có ý nghĩa.
- Confidence interval.
- Sample size.
- Chi phí hoặc guardrail thay đổi.

Ví dụ:
- Baseline ROC-AUC = 0,842.
- Mô hình mới ROC-AUC = 0,849.
- Chênh lệch tuyệt đối = +0,007.
- Relative change có thể được báo thêm, nhưng không thay thế chênh lệch tuyệt đối.

### 5.2. Statistical significance không đồng nghĩa practical significance

Với sample size rất lớn, một chênh lệch rất nhỏ có thể có p-value thấp nhưng không đủ để thay đổi quyết định.

Ngược lại, một hiệu ứng có ý nghĩa thực tế có thể chưa đạt statistical significance khi sample size nhỏ hoặc variance lớn.

Cần định nghĩa ngưỡng có ý nghĩa thực tế trước khi xem kết quả.

### 5.3. Chi phí và guardrails

Một mô hình có thể tăng ROC-AUC nhưng:
- Tăng inference latency.
- Tăng bộ nhớ.
- Tăng false positive tại threshold vận hành.
- Giảm recall ở một nhóm quan trọng.
- Tốn gấp nhiều lần GPU-hours.
- Khó giải thích hoặc bảo trì hơn.

Kết quả âm có thể xuất hiện ở guardrail dù metric chính tăng. Báo cáo cần phản ánh toàn bộ trade-off đã định trước.

## 6. Sample Size, Statistical Power và Minimum Detectable Effect

### 6.1. Statistical power

Power là xác suất bác bỏ H₀ khi một hiệu ứng cụ thể tồn tại, theo giả định của thiết kế và mô hình kiểm định.

Các yếu tố ảnh hưởng:
- Sample size.
- Effect size.
- Variance.
- Mức ý nghĩa α.
- Thiết kế paired hay independent.
- Tỷ lệ lớp và prevalence.
- Mức phụ thuộc giữa quan sát.
- Số phép kiểm định.

Power thấp làm tăng nguy cơ không phát hiện hiệu ứng thực.

### 6.2. Minimum Detectable Effect (MDE)

MDE là mức hiệu ứng nhỏ nhất mà thiết kế có khả năng phát hiện với power và alpha đã chọn.

Ví dụ:
- Primary metric: ROC-AUC difference.
- MDE: +0,02.
- Alpha: 0,05.
- Power mục tiêu: 0,80.

MDE không phải hiệu ứng mà dữ liệu chắc chắn sẽ tạo ra. Nó là ngưỡng phục vụ lập kế hoạch sample size và đánh giá khả năng phát hiện.

### 6.3. Không chọn sample size sau khi đã xem kết quả

Nếu liên tục thu thập thêm dữ liệu cho đến khi p-value đạt ngưỡng, sai số loại I có thể tăng nếu không dùng thiết kế sequential hợp lệ.

Nên:
1. Xác định outcome chính.
2. Ước lượng variance hoặc baseline rate từ dữ liệu độc lập/pilot.
3. Chọn MDE, alpha và power.
4. Tính sample size hoặc số lần chạy cần thiết.
5. Định nghĩa thời điểm dừng.
6. Ghi lại các giả định.

### 6.4. ML cần xem đơn vị độc lập

Một dataset có 100.000 dòng không nhất thiết có 100.000 quan sát độc lập:
- Nhiều dòng thuộc cùng một khách hàng.
- Nhiều ảnh thuộc cùng một người.
- Các cửa sổ thời gian chồng lấn.
- Các mẫu đến từ cùng một thiết bị hoặc địa điểm.

Nếu bỏ qua clustering hoặc temporal dependence, standard error có thể bị đánh giá thấp và power bị ước lượng sai.

### 6.5. Nhiều seed không thay thế nhiều dữ liệu độc lập

Chạy cùng một train/test split với 20 random seeds giúp đánh giá độ nhạy của quá trình huấn luyện, nhưng không tạo ra 20 test populations độc lập. Cần phân biệt:
- Variance do seed/initialization.
- Variance do split/fold.
- Variance do lấy mẫu population.
- Variance do thời gian hoặc domain.

## 7. Confidence Interval và p-value khi so sánh mô hình

### 7.1. Báo cáo cả ước lượng và độ bất định

Một báo cáo nên có:
- Điểm ước lượng metric cho từng phương pháp.
- Chênh lệch paired giữa hai phương pháp.
- Confidence interval của chênh lệch.
- Phương pháp ước lượng interval.
- Số mẫu và cấu trúc phụ thuộc.

### 7.2. Paired comparison

Khi hai mô hình được đánh giá trên cùng test observations, kết quả có tính paired. So sánh trực tiếp hai tập metric như thể độc lập có thể bỏ qua tương quan do cùng quan sát.

Các phương pháp có thể dùng tùy metric:
- Paired bootstrap trên cùng các observation.
- McNemar test cho hai classifier dự đoán nhãn trên cùng mẫu, với giả định phù hợp.
- DeLong test để so sánh ROC-AUC trong bối cảnh phù hợp.
- Permutation test cho chênh lệch metric.
- Cluster bootstrap khi có group dependence.
- Block bootstrap khi có temporal dependence.

Không có một kiểm định duy nhất phù hợp với mọi metric và mọi cấu trúc dữ liệu.

### 7.3. P-value không đo xác suất giả thuyết đúng

P-value là xác suất, giả sử H₀ và các giả định của kiểm định đúng, quan sát được thống kê kiểm định ít nhất cực đoan như kết quả đã thấy.

Nó không phải:
- Xác suất H₀ đúng.
- Xác suất kết quả do ngẫu nhiên theo nghĩa thông thường.
- Độ lớn của hiệu ứng.
- Xác suất mô hình mới tốt hơn trong production.

### 7.4. Không chỉ báo một con số p

Nên báo:
- Kiểm định nào được dùng.
- Giả thuyết nào.
- Hướng kiểm định.
- Alpha.
- Số phép thử.
- Effect size.
- Confidence interval.
- Các giả định và giới hạn.

## 8. Multiple Comparisons và Selective Reporting

### 8.1. Vấn đề nhiều phép thử

Một nhóm có thể thử:
- 30 feature sets.
- 12 hyperparameter configurations.
- 5 seeds.
- 4 metrics.
- 8 subgroup analyses.

Nếu chọn kết quả tốt nhất sau hàng trăm phép thử mà không kiểm soát, khả năng tìm được một kết quả có vẻ ấn tượng chỉ do ngẫu nhiên sẽ tăng.

### 8.2. Multiple testing

Các cách xử lý có thể gồm:
- Holm hoặc Bonferroni để kiểm soát family-wise error rate.
- Benjamini–Hochberg để kiểm soát false discovery rate trong bối cảnh phù hợp.
- Xác định trước một primary outcome.
- Dùng validation để khám phá và test độc lập để xác nhận.
- Nested cross-validation cho quy trình lựa chọn mô hình/feature.

Việc điều chỉnh nào phù hợp phụ thuộc câu hỏi, cấu trúc phụ thuộc giữa tests và mục tiêu nghiên cứu.

### 8.3. Selective reporting

Selective reporting xảy ra khi chỉ báo:
- Seed có điểm cao.
- Fold thuận lợi.
- Metric có cải thiện.
- Subgroup đạt kết quả tốt.
- Lần chạy không lỗi.
- Phiên bản cuối cùng được chọn.

Các kết quả không thuận lợi bị bỏ khỏi báo cáo, làm người đọc đánh giá quá cao hiệu quả.

### 8.4. Winner's curse

Khi chọn cấu hình có điểm cao nhất từ nhiều thử nghiệm nhiễu, điểm của cấu hình được chọn có xu hướng lạc quan hơn hiệu năng thật. Đây là winner's curse.

Cách giảm:
- Tách validation và test.
- Dùng nested CV.
- Xác nhận trên dataset độc lập.
- Báo số lượng thử nghiệm đã chạy.
- Lưu kết quả toàn bộ search, không chỉ best run.

## 9. Publication Bias và File Drawer Problem

### 9.1. Publication bias

Kết quả dương, mới lạ hoặc có ý nghĩa thống kê thường có khả năng được chia sẻ hoặc xuất bản cao hơn kết quả âm. Khi tổng hợp tài liệu, người đọc có thể chỉ thấy phần bằng chứng thuận lợi.

### 9.2. File drawer problem

Các thử nghiệm không cho kết quả như mong đợi có thể nằm trong notebook, ổ đĩa hoặc log nội bộ mà không được chia sẻ. Khi đó, bức tranh bằng chứng bị thiếu.

Ví dụ:
- 10 nhóm thử một kiến trúc.
- 1 nhóm báo cải thiện rõ.
- 9 nhóm không cải thiện nhưng không công bố.

Người đọc có thể nghĩ phương pháp có xác suất thành công cao hơn thực tế.

### 9.3. Hệ quả với Machine Learning

Publication bias có thể làm:
- Mô hình benchmark trông tốt hơn khả năng tái lập.
- Các phương pháp mới được đánh giá quá cao.
- Baseline đơn giản bị xem nhẹ.
- Chi phí compute bị lãng phí khi lặp lại các hướng không hiệu quả.
- Kết quả tổng hợp/meta-analysis bị lệch.

Chia sẻ kết quả âm có chất lượng giúp cộng đồng ước lượng hiệu quả thực tế chính xác hơn.

## 10. Preregistration và Analysis Plan

### 10.1. Preregistration là gì?

Preregistration là ghi lại câu hỏi, giả thuyết, outcome, thiết kế, tiêu chí phân tích và quy tắc dừng trước khi xem kết quả chính.

Nó giúp phân biệt:
- Phân tích xác nhận (confirmatory).
- Phân tích khám phá (exploratory).

Preregistration không ngăn việc điều chỉnh thiết kế khi cần. Nó yêu cầu ghi rõ điều gì đã thay đổi, khi nào thay đổi và vì sao.

### 10.2. Nội dung nên đăng ký trước

Một plan có thể ghi:
1. Research question.
2. Primary hypothesis.
3. Null/alternative hypothesis.
4. Primary metric và hướng hiệu ứng.
5. MDE hoặc practical margin.
6. Dataset, inclusion/exclusion criteria.
7. Train/validation/test split.
8. Randomization hoặc sampling unit.
9. Baseline và treatment.
10. Hyperparameter search space.
11. Random seeds hoặc quy tắc seed.
12. Statistical test/CI method.
13. Sample size/power.
14. Multiple-testing correction.
15. Stopping rule.
16. Missing-data handling.
17. Subgroup analysis đã định trước.
18. Artifact và code version.

### 10.3. Phân tích khám phá vẫn có giá trị

Không phải mọi phân tích đều có thể dự đoán trước. Khám phá dữ liệu có thể gợi ý giả thuyết mới, tìm lỗi, phát hiện subgroup hoặc xác định feature hữu ích.

Điều quan trọng là gắn nhãn đúng:
- Confirmatory: kiểm tra giả thuyết đã định trước.
- Exploratory: tìm mẫu hoặc giả thuyết mới sau khi xem dữ liệu.

Một phát hiện exploratory cần được xác nhận bằng dữ liệu mới hoặc một protocol độc lập trước khi coi là bằng chứng xác nhận.

### 10.4. Ghi deviations

Nếu thay đổi:
- Metric chính.
- Data exclusion.
- Sample size.
- Hyperparameter search.
- Stopping rule.
- Subgroup.
- Cách tính CI.

Hãy ghi thời điểm, lý do và liệu quyết định được đưa ra trước hay sau khi xem outcome. Không viết lại preregistration để làm như kế hoạch ban đầu đã khác.

## 11. Báo cáo toàn bộ thử nghiệm trong quy trình ML

### 11.1. Không chỉ báo best run

Một search có thể chạy 100 cấu hình. Báo duy nhất cấu hình tốt nhất sẽ che giấu:
- Số cấu hình đã thử.
- Phân phối hiệu năng.
- Tỷ lệ cấu hình không vượt baseline.
- Mức độ nhạy theo seed.
- Chi phí tìm kiếm.
- Việc chọn cấu hình có thể bị winner's curse.

Cần lưu search history và tóm tắt toàn bộ candidate theo protocol.

### 11.2. Các lần chạy cần ghi nhận

- Run hoàn tất nhưng không cải thiện.
- Run thất bại do lỗi kỹ thuật.
- Run bị dừng theo stopping rule.
- Run vi phạm protocol.
- Run bị loại do data quality.
- Run exploratory.
- Run xác nhận.
- Run có kết quả trái chiều theo subgroup.

Không phải tất cả đều được gộp vào phân tích metric chính. Nhưng trạng thái và lý do loại phải được ghi rõ.

### 11.3. Baseline phải được định nghĩa rõ

Baseline có thể là:
- Majority-class predictor.
- Simple heuristic.
- Linear model.
- Mô hình hiện hành trong production.
- Phiên bản trước của hệ thống.

Cần mô tả baseline có được tuning với ngân sách tương đương không. So sánh một mô hình mới được tối ưu kỹ với baseline mặc định chưa tuning có thể không công bằng.

### 11.4. Ablation và negative findings

Ablation có thể cho thấy:
- Một feature group không đóng góp.
- Một augmentation không giúp.
- Một loss function mới không cải thiện.
- Một preprocessing step làm hiệu năng giảm.
- Một mô hình phức tạp không vượt baseline đơn giản.

Báo cáo cần mô tả protocol, metric, effect size và uncertainty; không chỉ liệt kê “thử rồi không được”.

## 12. Báo cáo kết quả âm trong Machine Learning

### 12.1. Dataset và nhãn

Ghi:
- Nguồn dữ liệu và thời gian thu thập.
- Số mẫu ban đầu và sau lọc.
- Số mẫu theo class/group.
- Định nghĩa label và label maturity.
- Missing values và duplicate.
- Data leakage audit.
- Inclusion/exclusion criteria.
- Giới hạn đại diện của dataset.

Một kết quả âm trên dataset quá nhỏ hoặc nhãn nhiễu có thể phản ánh chất lượng dữ liệu hơn là giới hạn của thuật toán.

### 12.2. Split và validation

Ghi:
- Random, stratified, group hay temporal split.
- Tỷ lệ train/validation/test.
- Split seed hoặc cutoff date.
- Số folds và repeated CV.
- Cách ngăn cùng entity xuất hiện giữa các folds.
- Cách preprocessing được fit trong từng fold.

### 12.3. Model và training

Ghi:
- Model family và phiên bản thư viện.
- Hyperparameter search space.
- Best configuration và toàn bộ search budget.
- Optimizer, learning rate, batch size, epochs nếu có.
- Early stopping và checkpoint selection.
- Random seeds.
- Hardware và thời gian chạy.
- Lỗi hoặc lần chạy bị dừng.

### 12.4. Metric và uncertainty

Ghi:
- Primary metric.
- Secondary/guardrail metrics.
- Baseline score.
- New method score.
- Absolute difference.
- Confidence interval.
- Statistical test nếu có.
- Multiple testing adjustment.
- Practical threshold/MDE.
- Subgroup results đã định trước.

### 12.5. Negative result không phải một con số đơn lẻ

Ví dụ báo cáo chưa đủ:

“Phương pháp mới không cải thiện accuracy.”

Báo cáo có ích hơn:

“Trên temporal holdout đã định trước gồm 18.400 quan sát, phương pháp mới đạt ROC-AUC 0,846 so với baseline 0,844; chênh lệch +0,002, paired bootstrap 95% CI [−0,006; +0,010]. Kết quả không chứng minh mức cải thiện tối thiểu 0,02 đã đặt trước. Khoảng tin cậy vẫn cho phép một cải thiện nhỏ, vì vậy kết luận là chưa có bằng chứng về lợi ích ở mức triển khai, không phải chứng minh hai phương pháp tương đương.”

Các con số trên chỉ là ví dụ minh họa cách viết; khi báo cáo thực tế phải thay bằng kết quả thật.

## 13. Chia sẻ thất bại kỹ thuật mà không làm sai lệch bằng chứng

### 13.1. Phân biệt lỗi kỹ thuật và kết quả khoa học

Một lần chạy bị lỗi CUDA, hết bộ nhớ hoặc thiếu package không phải bằng chứng mô hình không hiệu quả.

Cần phân loại:
- Infrastructure failure.
- Configuration error.
- Data pipeline failure.
- Numerical instability.
- Convergence failure.
- Protocol violation.
- Valid completed experiment with null/negative result.

### 13.2. Những lỗi vẫn cần ghi lại

Ngay cả khi không có metric cuối:
- Command/configuration đã chạy.
- Commit hoặc code version.
- Environment.
- Error message đã làm sạch thông tin nhạy cảm.
- Thời điểm và stage lỗi.
- Thời gian/compute đã tiêu thụ.
- Cách xử lý hoặc lý do không retry.

Không nên xóa log lỗi nếu chúng giải thích vì sao một nhánh thí nghiệm không tạo ra kết quả.

### 13.3. Retry phải có quy tắc

Nếu retry:
- Ghi run mới.
- Liên kết với run gốc.
- Nêu thay đổi cấu hình.
- Không ghi đè log cũ.
- Không chọn lần retry có kết quả tốt hơn mà bỏ lần lỗi nếu việc retry có thể ảnh hưởng kết luận.

## 14. Tái lập kết quả âm

### 14.1. Reproducibility artifacts

Một kết quả âm có thể tái lập cần lưu:
- Code và commit hash.
- Dataset version hoặc data snapshot identifier.
- Data schema và preprocessing config.
- Split indices hoặc split definition.
- Random seeds.
- Environment/lockfile.
- Model configuration.
- Training/evaluation logs.
- Metric implementation.
- Statistical analysis script.
- Machine/hardware details khi có ảnh hưởng.
- Report và limitations.

### 14.2. Exact reproducibility và statistical reproducibility

Exact reproducibility: cùng code, dữ liệu, môi trường và seed tạo ra kết quả giống hoặc gần như giống trong giới hạn tính toán.

Statistical reproducibility: khi lặp lại với seed, split hoặc mẫu mới, kết luận và phân phối kết quả tương tự, dù số đo không giống hệt.

Một kết quả âm chỉ xuất hiện ở một seed nhưng biến mất ở seed khác cần được mô tả là không ổn định.

### 14.3. Không phải mọi dữ liệu đều có thể công khai

Có thể chia sẻ:
- Code.
- Schema.
- Synthetic data.
- Aggregate statistics.
- Data access procedure.
- Hash/version.
- Environment.
- Reproduction instructions.

Nếu dữ liệu chứa thông tin cá nhân, bí mật thương mại hoặc điều kiện giấy phép, không công khai dữ liệu trái phép. Nêu rõ hạn chế truy cập và cách người đủ quyền có thể tái lập.

### 14.4. Artifact phải gắn với đúng kết quả

Một report cần liên kết tới:
- Experiment ID.
- Run IDs.
- Commit.
- Dataset version.
- Model artifact.
- Evaluation output.
- Analysis notebook/script.

Không dùng một artifact mới hơn hoặc khác cấu hình rồi gắn vào báo cáo cũ.

## 15. Quy trình chia sẻ kết quả âm

1. **Khóa câu hỏi:** ghi hypothesis, primary metric và MDE.
2. **Kiểm tra validity:** xác minh data, labels, split và protocol.
3. **Phân loại kết quả:** negative, inconclusive, failed hay mixed.
4. **Tính effect size:** báo baseline, new score và chênh lệch.
5. **Ước lượng uncertainty:** CI, paired bootstrap hoặc phương pháp phù hợp.
6. **Kiểm tra power:** xác định thử nghiệm có khả năng phát hiện hiệu ứng mục tiêu không.
7. **Rà multiple testing:** ghi số phép thử và điều chỉnh nếu cần.
8. **Báo toàn bộ runs:** phân biệt completed, failed, stopped và excluded.
9. **Phân tích lỗi:** xem subgroup, seed, fold, thời gian và nguồn dữ liệu.
10. **Đối chiếu preregistration:** ghi mọi deviation.
11. **Đóng gói artifact:** code, data version, config, logs và environment.
12. **Viết kết luận thận trọng:** chỉ khẳng định điều dữ liệu hỗ trợ.
13. **Chia sẻ:** dùng repository, report, registry hoặc venue phù hợp.
14. **Lưu để tổng hợp:** giữ cả kết quả âm để meta-analysis hoặc so sánh sau này.

## 16. Ví dụ Python: paired bootstrap cho chênh lệch ROC-AUC

Khi hai mô hình dự đoán trên cùng test observations, có thể bootstrap theo cặp: mỗi lần lấy cùng các chỉ số mẫu cho cả hai mô hình rồi tính chênh lệch ROC-AUC. Ví dụ dưới đây lấy mẫu phân tầng theo nhãn để mỗi bootstrap replicate có cả hai lớp.

~~~python
import numpy as np
from sklearn.metrics import roc_auc_score


def paired_stratified_bootstrap_auc(
    y_true,
    probability_a,
    probability_b,
    n_boot=2000,
    random_state=42,
):
    y_true = np.asarray(y_true)
    probability_a = np.asarray(probability_a)
    probability_b = np.asarray(probability_b)

    if not (
        len(y_true) == len(probability_a) == len(probability_b)
    ):
        raise ValueError("All inputs must have the same length")

    positive = np.flatnonzero(y_true == 1)
    negative = np.flatnonzero(y_true == 0)

    if len(positive) == 0 or len(negative) == 0:
        raise ValueError("Both classes are required")

    rng = np.random.default_rng(random_state)
    differences = []

    for _ in range(n_boot):
        sampled_positive = rng.choice(
            positive,
            size=len(positive),
            replace=True,
        )
        sampled_negative = rng.choice(
            negative,
            size=len(negative),
            replace=True,
        )
        sampled_indices = np.concatenate([
            sampled_positive,
            sampled_negative,
        ])

        auc_a = roc_auc_score(
            y_true[sampled_indices],
            probability_a[sampled_indices],
        )
        auc_b = roc_auc_score(
            y_true[sampled_indices],
            probability_b[sampled_indices],
        )

        differences.append(auc_b - auc_a)

    differences = np.asarray(differences)

    return {
        "observed_difference": (
            roc_auc_score(y_true, probability_b)
            - roc_auc_score(y_true, probability_a)
        ),
        "ci_95": np.quantile(differences, [0.025, 0.975]),
        "bootstrap_mean": differences.mean(),
        "bootstrap_std": differences.std(ddof=1),
        "n_boot": n_boot,
    }


# y_test, probability_baseline and probability_new
# must come from the same untouched test observations.
result = paired_stratified_bootstrap_auc(
    y_test,
    probability_baseline,
    probability_new,
    n_boot=2000,
    random_state=42,
)

print("Observed AUC difference:", result["observed_difference"])
print("Paired bootstrap 95% CI:", result["ci_95"])
print("Bootstrap standard deviation:", result["bootstrap_std"])
~~~

### 16.1. Cách diễn giải

- Chênh lệch được tính theo hướng model B trừ model A.
- Cả hai mô hình dùng cùng bootstrap indices, giữ cấu trúc paired.
- Lấy mẫu phân tầng giúp mỗi replicate có cả hai class.
- Confidence interval mô tả bất định lấy mẫu test có điều kiện theo số lượng mỗi class trong test.
- Nó không bao gồm đầy đủ biến động do huấn luyện lại model, đổi seed, đổi dataset hoặc temporal drift.
- Nếu dữ liệu có group/time dependence, cần bootstrap theo cluster hoặc block thay vì lấy mẫu từng dòng độc lập.
- Bootstrap CI không thay thế preregistration, sample size planning hoặc kiểm soát multiple testing.

## 17. Mẫu báo cáo kết quả âm

Có thể dùng cấu trúc sau cho một thử nghiệm ML:

~~~text
Experiment ID:
Title:
Status: completed / failed / inconclusive
Date and owner:

Research question:
Primary hypothesis:
Null/alternative hypothesis:
Preregistered: yes/no
Protocol deviations:

Dataset:
- Source and version:
- Time range:
- Number of rows/entities:
- Label definition and maturity:
- Inclusion/exclusion:
- Known limitations:

Design:
- Baseline/control:
- Treatment/new method:
- Split strategy:
- Randomization/sampling unit:
- Train/validation/test sizes:
- Primary metric:
- Secondary metrics:
- Guardrails:
- MDE/practical threshold:
- Sample size and power assumptions:
- Stopping rule:

Implementation:
- Code commit:
- Environment:
- Model/config:
- Hyperparameter search:
- Random seeds:
- Hardware and compute:
- Run IDs and failed runs:

Results:
- Baseline estimate:
- New method estimate:
- Absolute effect:
- Relative effect, if useful:
- Confidence interval:
- Statistical test and p-value, if used:
- Multiplicity adjustment:
- Subgroup results:
- Runtime/latency/memory:

Interpretation:
- What the data support:
- What remains uncertain:
- Is the result negative, inconclusive, failed or mixed?
- Practical significance:
- Alternative explanations:

Reproducibility:
- Code/artifact location:
- Data access:
- Reproduction command:
- Known deviations or missing artifacts:

Limitations:
Decision:
Next experiment:
~~~

Mẫu này cần được điều chỉnh theo lĩnh vực, metric và yêu cầu bảo mật. Không để trường chưa biết thành số liệu giả; ghi rõ “not measured”, “not available” hoặc lý do thiếu.

## 18. Chia sẻ kết quả mà không gây hiểu lầm

### 18.1. Tiêu đề và abstract

Tiêu đề nên nêu câu hỏi và bối cảnh, tránh giật tít như:
- “Phương pháp X hoàn toàn thất bại”.
- “Không có feature nào hữu ích”.
- “Mô hình Y không bao giờ tổng quát hóa”.

Một kết quả trên một dataset, một metric và một protocol không đủ để đưa ra khẳng định phổ quát.

### 18.2. Mô tả chính xác mức kết luận

Dùng cách diễn đạt phù hợp:
- “Không quan sát thấy cải thiện có ý nghĩa trong protocol này.”
- “Ước lượng có độ bất định lớn; chưa thể kết luận.”
- “Kết quả không ủng hộ giả thuyết đã đăng ký.”
- “Hiệu ứng nằm trong biên tương đương đã định trước.”
- “Thử nghiệm không hợp lệ do lỗi split; không dùng để suy luận về hiệu quả.”

Tránh:
- “Chứng minh không có hiệu ứng” chỉ vì p > 0,05.
- “Tương đương” khi chưa làm equivalence testing.
- “Phương pháp vô dụng” từ một dataset.
- “Không tái lập được” khi chỉ thử một seed hoặc môi trường khác biệt chưa kiểm soát.

### 18.3. Không che giấu deviation và negative runs

Báo cáo nên cho biết:
- Số lần chạy đã thử.
- Số lần hoàn tất.
- Số lần lỗi kỹ thuật.
- Số lần bị loại và lý do.
- Kết quả nào confirmatory và exploratory.
- Metric nào được chọn sau khi xem dữ liệu.

Việc ghi đầy đủ giúp người đọc đánh giá selection process và nguy cơ bias.

### 18.4. Bảo vệ dữ liệu và thông tin nhạy cảm

Trước khi chia sẻ:
- Loại bỏ token, credential và secret khỏi log.
- Không công khai dữ liệu cá nhân trái phép.
- Không chia sẻ thông tin có thể tái nhận diện cá nhân.
- Kiểm tra license và điều khoản dataset.
- Dùng aggregate results hoặc synthetic examples khi cần.
- Mô tả cách xin quyền truy cập dữ liệu hạn chế.

Minh bạch khoa học không yêu cầu công khai thông tin nhạy cảm hoặc vi phạm quyền sử dụng dữ liệu.

## 19. Dùng kết quả âm để ra quyết định

### 19.1. Khi nào nên dừng?

Có thể dừng một hướng khi:
- Kết quả lặp lại không đạt MDE.
- Confidence interval loại trừ lợi ích có ý nghĩa thực tế.
- Chi phí triển khai vượt giá trị dự kiến.
- Guardrail bị vi phạm.
- Giả định dữ liệu không thể đáp ứng.
- Phương pháp phức tạp hơn nhưng không đem lại lợi ích tương xứng.

Cần phân biệt “dừng vì bằng chứng không ủng hộ” với “dừng vì chưa đủ tài nguyên để kết luận”.

### 19.2. Khi nào nên thiết kế lại?

Có thể cần thiết kế lại khi:
- Power quá thấp.
- Label noise cao.
- Outcome không phù hợp mục tiêu.
- Split không phản ánh production.
- Baseline chưa được kiểm soát công bằng.
- Metric không phản ánh utility.
- Feature chỉ có sau thời điểm dự đoán.

Thiết kế lại cần được ghi thành thử nghiệm mới hoặc protocol amendment.

### 19.3. Khi nào nên chuyển hướng?

Kết quả âm có thể chỉ ra:
- Feature không có thông tin bổ sung.
- Model capacity quá lớn so với dữ liệu.
- Vấn đề chủ yếu nằm ở nhãn.
- Baseline đã đủ tốt.
- Cần thu thập dữ liệu mới.
- Cần thay đổi mục tiêu hoặc quy trình nghiệp vụ.

Một kết quả không cải thiện model có thể vẫn giúp xác định bottleneck thật sự.

### 19.4. Không biến negative result thành vòng tuning vô tận

Sau nhiều lần không đạt kết quả, nhóm có thể tiếp tục thay metric, split, seed hoặc subgroup đến khi tìm được một cải thiện. Nếu không kiểm soát, quá trình này tạo ra selection bias.

Nên đặt:
- Số vòng khám phá.
- Quy tắc chuyển từ exploratory sang confirmatory.
- Ngân sách compute.
- Tiêu chí dừng.
- Holdout độc lập cho xác nhận cuối.

## 20. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi p-value lớn là chứng minh không có hiệu ứng | Kết luận quá mạnh | Báo effect size, CI và power |
| Chỉ báo metric tốt nhất | Selective reporting và winner's curse | Lưu search history và số lần thử |
| Bỏ các lần chạy lỗi khỏi nhật ký | Không hiểu chi phí và tính khả thi | Ghi trạng thái, stage và lý do lỗi |
| Đổi primary metric sau khi xem kết quả | Tăng nguy cơ kết luận dương giả | Preregister primary outcome |
| Thử nhiều subgroup rồi chỉ báo nhóm tốt | Multiple comparisons | Định trước subgroup hoặc điều chỉnh |
| Tăng sample size đến khi p < 0,05 | Optional stopping | Định nghĩa stopping rule hoặc dùng sequential design |
| Không báo CI | Không biết mức bất định | Báo interval cho effect size |
| Dùng nhiều seed như nhiều test population độc lập | Đánh giá sai uncertainty | Tách seed variance và sample variance |
| Baseline không được tuning tương đương | So sánh thiếu công bằng | Dùng protocol/budget hợp lý cho baseline |
| Chỉ báo kết quả âm mà không báo protocol | Không thể diễn giải/tái lập | Báo dataset, split, metric và config |
| Gọi thử nghiệm lỗi là negative result | Nhầm lỗi vận hành với bằng chứng khoa học | Phân loại failed/invalid riêng |
| Khái quát từ một dataset | Overclaim | Giới hạn kết luận và xác nhận ngoài mẫu |
| Không chia sẻ artifact | Khó kiểm tra | Lưu code, config, data version và logs |
| Công khai log có secret hoặc dữ liệu cá nhân | Rủi ro bảo mật và quyền riêng tư | Làm sạch và kiểm tra quyền trước chia sẻ |

## 21. Checklist trước khi chia sẻ kết quả âm

- [ ] Câu hỏi nghiên cứu và giả thuyết được nêu rõ.
- [ ] Primary metric và hướng hiệu ứng được xác định trước.
- [ ] MDE hoặc practical significance threshold được giải thích.
- [ ] Baseline và phương pháp mới được so sánh công bằng.
- [ ] Dataset, label, split và inclusion/exclusion được mô tả.
- [ ] Đơn vị độc lập và phụ thuộc group/time được xem xét.
- [ ] Sample size, power và stopping rule được báo cáo.
- [ ] Effect size và confidence interval được cung cấp.
- [ ] P-value, nếu dùng, được diễn giải đúng.
- [ ] Multiple comparisons và exploratory analyses được nêu.
- [ ] Tất cả run được lưu trạng thái, kể cả failed/stopped.
- [ ] Confirmatory và exploratory results được phân biệt.
- [ ] Protocol deviations được ghi rõ.
- [ ] Subgroup results không bị chọn lọc.
- [ ] Code, config, seed, environment và data version có thể truy vết.
- [ ] Log đã được làm sạch secret và thông tin nhạy cảm.
- [ ] Kết luận không phóng đại phạm vi của dữ liệu.
- [ ] Có quyết định và bước tiếp theo dựa trên bằng chứng.

## 22. Bài tập tự luyện

### Bài 1 — Kết quả không có ý nghĩa thống kê

Một mô hình mới tăng ROC-AUC 0,006 so với baseline, 95% CI là [−0,010; +0,022], p xấp xỉ 0,46 theo kiểm định hai phía dựa trên xấp xỉ chuẩn. MDE đã đăng ký là +0,02.

1. Có thể nói mô hình không có hiệu ứng không?
2. Có thể nói mô hình cải thiện ít nhất MDE không?
3. Kết luận phù hợp là gì?
4. Cần thêm thông tin nào để hiểu độ bất định?

### Bài 2 — Power và sample size

Một nhóm có dataset nhỏ và chỉ 20% power để phát hiện mức cải thiện 0,01 ROC-AUC.

1. Vì sao kết quả null chưa đủ thuyết phục?
2. Nêu ba cách tăng power hoặc cải thiện thiết kế.
3. Vì sao không nên tăng sample size tùy ý sau mỗi lần xem p-value?
4. Nếu không thể thu thập thêm dữ liệu, nên báo cáo ra sao?

### Bài 3 — Multiple comparisons

Một nhóm thử 40 feature sets, 5 metrics và 6 seeds rồi chỉ công bố cấu hình tốt nhất.

1. Có bao nhiêu tổ hợp feature-metric-seed được thử nếu mọi tổ hợp đều chạy?
2. Vì sao kết quả tốt nhất có thể bị winner's curse?
3. Nêu hai cách giảm bias lựa chọn.
4. Nên lưu những gì trong experiment registry?

### Bài 4 — Phân biệt failed và negative

Một run bị lỗi do thiếu memory trước khi hoàn tất training. Một run khác hoàn tất nhưng không cải thiện validation metric.

1. Run nào là failed experiment?
2. Run nào có thể là negative result?
3. Cần lưu gì cho run thất bại?
4. Vì sao không gộp hai run thành cùng một loại kết quả?

### Bài 5 — Chọn kết luận tương đương

Nhóm muốn chứng minh hai mô hình có hiệu năng tương đương trong biên ±0,01 ROC-AUC.

1. Vì sao p > 0,05 trong kiểm định khác biệt không đủ?
2. Tên phương pháp kiểm định tương đương thường dùng là gì?
3. Với TOST mức ý nghĩa 5%, thường xem xét confidence interval mức nào?
4. Biên tương đương cần được quyết định khi nào?

### Bài 6 — Chia sẻ kết quả âm trong ML

Một augmentation làm training accuracy tăng nhưng temporal test ROC-AUC giảm. Nhóm chỉ báo training result.

1. Vì sao báo cáo này gây hiểu lầm?
2. Cần báo những metric và split nào?
3. Nêu ba giả thuyết giải thích hiện tượng.
4. Làm sao thiết kế thử nghiệm xác nhận tiếp theo?

### Bài 7 — Viết kết luận

Một thử nghiệm đã đăng ký trước cho thấy:
- Baseline PR-AUC = 0,41.
- Phương pháp mới PR-AUC = 0,40.
- Chênh lệch = −0,01.
- 95% CI = [−0,025; +0,005].
- MDE cải thiện đã đặt trước = +0,02.

Viết một đoạn kết luận 3–5 câu:
1. Nêu kết quả định lượng.
2. Nêu điều dữ liệu không ủng hộ.
3. Nêu điều vẫn chưa thể kết luận.
4. Đề xuất một bước tiếp theo hợp lý.

---

## 23. Đáp án tự đối chiếu

**Bài 1.**

- Không. CI còn chứa cả giá trị âm, 0 và mức cải thiện trên 0.
- Không. Ước lượng +0,006 nhỏ hơn MDE, và CI chưa cung cấp bằng chứng cải thiện ít nhất +0,02.
- Kết luận: chưa có bằng chứng cho thấy phương pháp đạt cải thiện có ý nghĩa; kết quả còn bất định và không chứng minh hai mô hình tương đương.
- Cần xem sample size, power, split, paired comparison, variance, số lần thử và protocol deviations.

**Bài 2.**

- Power 20% nghĩa là nếu hiệu ứng đúng bằng mức mục tiêu và giả định thiết kế đúng, xác suất phát hiện theo quy tắc kiểm định chỉ khoảng 20%; nguy cơ bỏ sót hiệu ứng cao.
- Có thể tăng sample size độc lập, giảm measurement noise, dùng paired design hợp lệ hoặc cải thiện chất lượng nhãn/đo lường.
- Tăng sample size theo p-value quan sát mà không có sequential plan có thể làm tăng false positive.
- Báo rõ power thấp, effect estimate, CI rộng và kết luận inconclusive; không khẳng định không có hiệu ứng.

**Bài 3.**

- 40×5×6 = **1.200 tổ hợp** nếu mọi kết hợp đều chạy.
- Khi chọn cực đại từ nhiều phép đo nhiễu, điểm tốt nhất có xu hướng cao hơn hiệu năng thật.
- Dùng primary metric preregistered, nested CV, holdout độc lập, multiple-testing correction hoặc xác nhận trên dataset mới.
- Lưu toàn bộ config, run status, seed, metrics, timestamps, commit, data version, logs và lý do loại.

**Bài 4.**

- Run thiếu memory trước khi hoàn tất là failed/invalid run.
- Run hoàn tất nhưng không cải thiện metric có thể là negative hoặc inconclusive tùy uncertainty và power.
- Lưu config, stage lỗi, error log đã làm sạch, environment, hardware, compute đã dùng và retry liên quan.
- Run lỗi không cung cấp metric hợp lệ để kiểm tra giả thuyết; run hoàn tất mới tạo bằng chứng về outcome theo protocol.

**Bài 5.**

- p > 0,05 chỉ cho biết chưa bác bỏ giả thuyết không khác biệt; không chứng minh chênh lệch nằm trong biên tương đương.
- TOST (two one-sided tests).
- Thường dùng 90% CI để kiểm tra tương đương hai phía ở alpha 5%, theo cách triển khai TOST chuẩn.
- Biên ±0,01 phải được xác định trước khi xem kết quả, dựa trên ý nghĩa thực tế.

**Bài 6.**

- Training accuracy không đo khả năng tổng quát hóa; temporal test giảm cho thấy augmentation có thể không giúp hoặc gây hại ngoài mẫu.
- Báo train/validation/temporal test, PR-AUC hoặc ROC-AUC phù hợp, calibration/guardrails, effect size và CI.
- Có thể augmentation tạo artifact, làm sai phân phối thời gian, khuếch đại label noise hoặc gây overfit.
- Đăng ký giả thuyết và metric, giữ temporal holdout mới, so sánh cùng baseline và ngân sách, lặp seed và kiểm tra subgroup.

**Bài 7.**

Một kết luận phù hợp có thể là:

“Trên protocol đã đăng ký, phương pháp mới đạt PR-AUC 0,40 so với 0,41 của baseline, chênh lệch −0,01 với 95% CI [−0,025; +0,005]. Kết quả không ủng hộ giả thuyết phương pháp mới cải thiện ít nhất 0,02 PR-AUC. Tuy nhiên, khoảng tin cậy vẫn cho phép một số mức suy giảm hoặc cải thiện nhỏ, nên chưa thể kết luận hai phương pháp tương đương hay phương pháp mới luôn kém hơn. Nhóm nên kiểm tra độ ổn định theo thời gian và subgroup, đồng thời chỉ thực hiện thử nghiệm xác nhận mới nếu có giả thuyết và dữ liệu độc lập phù hợp.”

## 24. Ghi nhớ

- Kết quả âm là bằng chứng có giá trị nếu thử nghiệm hợp lệ và được báo cáo đầy đủ.
- Không bác bỏ H₀ không đồng nghĩa chứng minh H₀ đúng hoặc hiệu ứng bằng 0.
- Cần phân biệt negative, inconclusive, failed/invalid và mixed results.
- Báo effect size, confidence interval, sample size, power và practical significance.
- Preregister primary metric, MDE, sample size và stopping rule để hạn chế lựa chọn sau khi xem dữ liệu.
- Multiple comparisons, optional stopping và selective reporting có thể làm kết quả tốt nhất trông lạc quan.
- Báo toàn bộ experiment runs và phân loại trạng thái; lỗi kỹ thuật không phải negative scientific result.
- Trong ML, ghi rõ dataset, labels, splits, baseline, metrics, seeds, search budget, code và environment.
- Chia sẻ artifact có thể tái lập nhưng phải bảo vệ privacy, secrets và quyền sử dụng dữ liệu.
- Dùng kết quả âm để tránh lặp lại hướng không hiệu quả, cải thiện thiết kế và định hướng nghiên cứu tiếp theo.
- Kết luận chỉ nên mạnh bằng mức bằng chứng và phạm vi dữ liệu hỗ trợ.

Một thử nghiệm không ủng hộ giả thuyết vẫn đóng góp tri thức nếu người đọc biết câu hỏi đã đặt ra, cách thử nghiệm được thực hiện, kết quả có độ bất định ra sao và điều gì chưa thể kết luận. Chia sẻ cả kết quả không thuận lợi giúp cộng đồng xây dựng bức tranh bằng chứng cân bằng hơn, tiết kiệm nguồn lực và cải thiện khả năng tái lập của nghiên cứu học máy.
