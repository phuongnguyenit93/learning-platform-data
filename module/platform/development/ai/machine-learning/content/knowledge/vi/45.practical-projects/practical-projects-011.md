# Phân tích sai số, calibration và chênh lệch chất lượng theo nhóm

Một mô hình học máy có thể đạt điểm số tổng thể tốt nhưng vẫn mắc những lỗi nghiêm trọng ở một số loại trường hợp hoặc một nhóm người dùng. Mô hình cũng có thể xếp hạng mẫu tương đối tốt nhưng xác suất dự đoán không phản ánh tần suất thực tế. Nếu chỉ nhìn accuracy hoặc một metric trung bình, nhóm phát triển có thể bỏ sót các vấn đề về nhãn, dữ liệu, threshold, calibration và khả năng tổng quát hóa.

**Phân tích sai số (error analysis)** là quá trình tìm hiểu có hệ thống những dự đoán sai, các vùng dữ liệu mô hình hoạt động kém và nguyên nhân có thể giải thích chúng. **Calibration** đánh giá mức độ phù hợp giữa xác suất dự đoán và tần suất nhãn quan sát. **Đánh giá theo nhóm (group-wise evaluation)** đo chất lượng riêng trên các phân khúc có ý nghĩa để phát hiện chênh lệch bị che khuất bởi metric tổng thể.

Ba hoạt động này bổ sung cho nhau. Error analysis giúp tìm loại lỗi và giả thuyết nguyên nhân; calibration kiểm tra xác suất có thể được diễn giải như mức độ rủi ro hay không; group-wise evaluation cho biết lỗi và độ tin cậy phân bố thế nào giữa các nhóm. Không hoạt động nào tự chứng minh quan hệ nhân quả hoặc kết luận fairness toàn diện. Kết quả phải được diễn giải cùng chất lượng nhãn, support, cách lấy mẫu, thời điểm và hậu quả của quyết định.

Bài học này hướng dẫn xây dựng một quy trình thực hành từ xác định mục tiêu, chia dữ liệu, phân tích false positives/false negatives hoặc residuals, kiểm tra reliability diagram, tính metric theo nhóm, ước lượng bất định, đến lựa chọn hành động cải thiện. Ví dụ dùng scikit-learn trên dữ liệu tổng hợp để người học có thể tái tạo quy trình mà không phụ thuộc dữ liệu riêng của tổ chức.

Sau bài học, người học có thể:

1. Phân biệt error analysis, calibration và group-wise evaluation.
2. Xác định lỗi ở cấp bản ghi, lát cắt dữ liệu và quy trình ra quyết định.
3. Phân tích confusion matrix, precision, recall, FPR và chi phí lỗi.
4. Đọc reliability diagram và tính Brier score, log loss, ECE.
5. Phân biệt ranking tốt với xác suất được hiệu chuẩn tốt.
6. Đánh giá chất lượng và calibration theo nhóm, thời gian và phân khúc.
7. Diễn giải metric khi support nhỏ hoặc nhãn chưa chắc chắn.
8. Sử dụng bootstrap hoặc khoảng tin cậy cho tỷ lệ lỗi theo nhóm.
9. Tránh leakage khi chọn threshold, fit calibrator và phân tích test.
10. Xây dựng workflow scikit-learn có train, validation và test độc lập.
11. Đề xuất hành động dựa trên bằng chứng thay vì chỉ tăng độ phức tạp mô hình.
12. Viết báo cáo kết luận có phạm vi, giới hạn và kế hoạch theo dõi rõ ràng.

## 1. Xác định mục tiêu phân tích

### 1.1. Bắt đầu từ quyết định thực tế

Trước khi mở các dự đoán sai, hãy xác định mô hình được dùng để hỗ trợ quyết định nào:
- Phát hiện giao dịch có khả năng gian lận để chuyển kiểm tra.
- Dự đoán khách hàng có nguy cơ rời bỏ để ưu tiên chăm sóc.
- Ước lượng thời gian xử lý để phân bổ nguồn lực.
- Phân loại hồ sơ để hỗ trợ chuyên viên thẩm định.
- Dự báo nhu cầu để lập kế hoạch tồn kho.

Mỗi ứng dụng có hậu quả lỗi khác nhau. False negative có thể bỏ sót rủi ro; false positive có thể tạo cảnh báo nhầm và tăng tải xử lý. Với hồi quy, sai số 10 đơn vị có thể nhỏ ở một miền target nhưng rất lớn ở miền khác.

### 1.2. Viết câu hỏi phân tích có thể kiểm chứng

Ví dụ câu hỏi tốt:
- False negatives tập trung ở nhóm hồ sơ nào?
- Recall của nhóm B có thấp hơn nhóm A sau khi tính đến support không?
- Trong vùng xác suất 0,8, tỷ lệ positive quan sát có gần 80% không?
- Sai số tuyệt đối tăng ở vùng target cao hay ở một giai đoạn cụ thể?
- Chênh lệch chất lượng có xuất hiện ổn định qua nhiều lần chia dữ liệu không?

Tránh câu hỏi mơ hồ như “vì sao model tệ?” Hãy giới hạn loại lỗi, population, thời điểm, metric và giả thuyết cần kiểm tra.

### 1.3. Định nghĩa metric chính và guardrails

Chọn metric theo mục tiêu:
- Phân loại mất cân bằng: Average Precision, recall, precision hoặc expected cost.
- Xác suất: Brier score, log loss và calibration diagnostics.
- Hồi quy: MAE, RMSE, median absolute error và mean residual.
- Phân khúc: metric từng nhóm, worst-group metric và group gap.
- Vận hành: latency, tỷ lệ fallback và số cảnh báo.

Metric chính dùng để trả lời mục tiêu tối ưu. Guardrails bảo vệ các yêu cầu không được vi phạm, chẳng hạn recall tối thiểu ở một nhóm hoặc latency tối đa. Định nghĩa chúng trước khi xem kết quả candidate.

## 2. Chuẩn bị dữ liệu và thiết kế tập đánh giá

### 2.1. Xác minh target và nhãn

Trước khi phân tích lỗi:
- Xác minh định nghĩa positive/negative hoặc đơn vị target.
- Kiểm tra thời điểm nhãn được xác nhận.
- Phân biệt nhãn thật đã kiểm chứng với nhãn tạm thời.
- Kiểm tra duplicate, missing labels và lỗi ghép dữ liệu.
- Xác định nhãn có thể thay đổi sau một khoảng thời gian hay không.

Một dự đoán bị xem là sai chỉ khi ground truth đủ tin cậy. Nếu nhãn chưa được xác minh, ghi nhận là trường hợp cần review thay vì ép nó vào false positive hoặc false negative.

### 2.2. Giữ đúng thời điểm dự đoán

Mỗi feature phải có sẵn tại thời điểm hệ thống cần đưa ra dự đoán. Không dùng dữ liệu phát sinh sau quyết định, chẳng hạn trạng thái xử lý cuối cùng, kết quả điều tra hoặc tổng hợp lịch sử có chứa tương lai.

Khi phân tích một lỗi, tái tạo feature snapshot tại đúng thời điểm dự đoán. Nếu dữ liệu hiện tại đã được cập nhật, không dùng trực tiếp để giải thích dự đoán lịch sử.

### 2.3. Chia train, validation và test

Một quy trình cơ bản:
- **Train:** fit preprocessing và mô hình.
- **Validation:** chọn hyperparameters, threshold, calibration method và quy tắc vận hành.
- **Test:** đánh giá cuối cùng sau khi khóa quy trình.

Nếu dùng cross-validation, mọi bước học từ dữ liệu phải nằm bên trong từng training fold. Không fit imputer, scaler, encoder, feature selector, sampler hoặc calibrator trên toàn bộ dữ liệu trước khi chia.

### 2.4. Chọn splitter theo cấu trúc dữ liệu

- Mẫu độc lập: StratifiedKFold hoặc RepeatedStratifiedKFold cho classification.
- Nhiều bản ghi của cùng entity: GroupKFold hoặc StratifiedGroupKFold khi phù hợp.
- Dự đoán tương lai: TimeSeriesSplit hoặc rolling-origin evaluation.
- Có cả nhóm và thời gian: thiết kế split phải giữ cả hai ràng buộc, có thể cần splitter tùy chỉnh.

Một metric cao trên random split không có ý nghĩa nếu production cần dự đoán cho khách hàng mới hoặc giai đoạn tương lai nhưng các bản ghi tương quan đã lọt vào cả train và validation.

### 2.5. Khóa test trước error analysis

Test cuối không phải nơi thử đi thử lại các giả thuyết cho đến khi tìm được mô hình tốt. Có thể dùng validation để điều tra, chọn cách xử lý và kiểm tra nhiều biến thể. Sau khi dùng test để quyết định thay đổi, test đã trở thành một phần của development process; cần một tập đánh giá độc lập mới cho kết luận cuối.

## 3. Phân loại lỗi dự đoán

### 3.1. Classification: bốn loại kết quả

Với nhãn dương là 1:

| Kết quả | Điều kiện | Diễn giải |
| --- | --- | --- |
| True Positive (TP) | y=1, dự đoán 1 | Phát hiện đúng trường hợp dương |
| True Negative (TN) | y=0, dự đoán 0 | Nhận diện đúng trường hợp âm |
| False Positive (FP) | y=0, dự đoán 1 | Cảnh báo nhầm |
| False Negative (FN) | y=1, dự đoán 0 | Bỏ sót trường hợp dương |

Không gọi mọi lỗi là “model đoán sai” rồi dừng ở đó. FP và FN thường có nguyên nhân và hậu quả khác nhau, do đó cần phân tích riêng.

### 3.2. Regression: residual và absolute error

Với target thực \(y_i\) và dự đoán \(\hat y_i\):

\[
e_i=y_i-\hat y_i
\]

Residual dương nghĩa mô hình dự đoán thấp hơn thực tế; residual âm nghĩa mô hình dự đoán cao hơn thực tế.

Sai số tuyệt đối:

\[
AE_i=|y_i-\hat y_i|.
\]

Sai số bình phương:

\[
SE_i=(y_i-\hat y_i)^2.
\]

MAE phản ánh sai số điển hình theo đơn vị target; RMSE phạt mạnh các lỗi lớn. Mean residual giúp phát hiện bias có hướng, nhưng residual dương và âm có thể triệt tiêu nên cần xem thêm phân phối AE.

### 3.3. Lỗi dữ liệu, nhãn, feature và mô hình

Một lỗi có thể bắt nguồn từ:
- **Label error:** nhãn sai, trễ hoặc định nghĩa không nhất quán.
- **Data quality:** missing, sai đơn vị, duplicate hoặc outlier do nhập liệu.
- **Feature pipeline:** sai timezone, sai cửa sổ tổng hợp hoặc category mapping.
- **Model limitation:** feature chưa đủ thông tin, quan hệ phi tuyến hoặc tương tác chưa được mô hình hóa.
- **Decision policy:** threshold, class order hoặc hậu xử lý không phù hợp.
- **Distribution mismatch:** dữ liệu production khác tập huấn luyện.

Phân loại nguyên nhân trước khi thay thuật toán. Một lỗi timezone không được sửa bằng cách tăng số cây.

## 4. Đọc confusion matrix và metric lỗi

### 4.1. Precision và recall

\[
Precision=\frac{TP}{TP+FP},
\qquad
Recall=\frac{TP}{TP+FN}.
\]

Precision trả lời: trong các trường hợp được báo dương, bao nhiêu trường hợp thực sự dương? Recall trả lời: trong các trường hợp dương thực tế, mô hình phát hiện được bao nhiêu?

Nếu chi phí cảnh báo nhầm cao, precision có thể là guardrail quan trọng. Nếu bỏ sót nguy hiểm, recall có thể được ưu tiên. Không tối ưu một metric mà bỏ qua metric còn lại.

### 4.2. False positive rate và specificity

\[
FPR=\frac{FP}{FP+TN},
\qquad
Specificity=\frac{TN}{TN+FP}=1-FPR.
\]

FPR đo tỷ lệ âm thật bị cảnh báo nhầm. Khi so sánh nhóm, FPR cần đi cùng số negative support vì nhóm có ít negative cases sẽ có ước lượng dao động mạnh.

### 4.3. Balanced accuracy và F1

Balanced accuracy là trung bình recall của các lớp. F1 là trung bình điều hòa giữa precision và recall:

\[
F1=2\frac{Precision\times Recall}{Precision+Recall}.
\]

F1 không chứa true negatives và không phản ánh trực tiếp chi phí nghiệp vụ. Khi lớp dương rất hiếm, Average Precision và PR curve thường cho thêm thông tin hữu ích.

### 4.4. Threshold làm thay đổi confusion matrix

Mô hình tạo score hoặc xác suất; threshold biến chúng thành nhãn dự đoán. Hạ threshold thường tăng recall và tăng false positives; tăng threshold thường giảm false positives nhưng có thể bỏ sót nhiều positive hơn.

Khi phân tích một lỗi, lưu cả score, threshold, predicted label và model version. Nếu chỉ lưu nhãn cuối, khó phân biệt lỗi do ranking hay do threshold.

## 5. Phân tích false positives và false negatives

### 5.1. Bắt đầu từ các trường hợp có hậu quả cao

Không nhất thiết đọc ngẫu nhiên hàng nghìn lỗi. Có thể ưu tiên:
- FN có thiệt hại lớn hoặc liên quan đến rủi ro an toàn.
- FP tạo nhiều công việc kiểm tra thủ công.
- Lỗi lặp lại theo một nguồn dữ liệu.
- Lỗi ở nhóm ít được đại diện.
- Các trường hợp score gần threshold.
- Các trường hợp mô hình rất tự tin nhưng sai.

Mọi quy tắc ưu tiên cần ghi rõ để tránh chỉ chọn các lỗi dễ giải thích.

### 5.2. So sánh score của FP và FN

Phân tích histogram hoặc quantile của score:
- FP có score rất cao có thể cho thấy overlap giữa hai lớp, nhãn nhiễu hoặc feature gây nhầm.
- FN có score ngay dưới threshold có thể gợi ý threshold đang bỏ lỡ nhiều trường hợp.
- FN có score rất thấp có thể gợi ý mô hình thiếu tín hiệu hoặc feature không đại diện.
- Các lỗi có score gần 0,5 thường có uncertainty cao hơn nhưng không phải lúc nào cũng vậy.

Không suy ra nguyên nhân chỉ từ score; cần đối chiếu dữ liệu và nhãn.

### 5.3. Kiểm tra feature và bối cảnh

Với mỗi nhóm lỗi, xem:
- Feature nào thiếu hoặc có giá trị ngoài miền?
- Có category mới hoặc mapping sai không?
- Có thay đổi quy trình thu thập dữ liệu?
- Lỗi có tập trung theo thời gian, thiết bị, khu vực hoặc kênh?
- Feature có sẵn tại thời điểm dự đoán không?
- Có nhóm feature tương quan đang che lấp nguyên nhân?

Có thể dùng permutation importance, SHAP hoặc phân tích rule của cây để tạo giả thuyết. Những công cụ này mô tả hành vi dự đoán, không chứng minh quan hệ nhân quả.

### 5.4. Không biến một ví dụ thành quy luật

Một case sai có thể là nhãn sai hoặc trường hợp bất thường. Trước khi thêm feature hoặc sửa policy, tìm thêm các trường hợp tương tự, đo support và xác minh nhãn. Ghi rõ giả thuyết nào đã được kiểm chứng và giả thuyết nào còn mở.

## 6. Calibration: xác suất có đáng tin không?

### 6.1. Calibration khác discrimination

Discrimination đo khả năng xếp hạng mẫu dương cao hơn mẫu âm. ROC AUC và Average Precision thường được dùng cho mục tiêu này.

Calibration đo mức độ phù hợp giữa xác suất dự đoán và tần suất quan sát. Nếu một nhóm lớn các dự đoán có xác suất khoảng 0,8, khoảng 80% trong nhóm đó nên là positive khi calibration tốt.

Một model có thể có AUC cao nhưng quá tự tin. Ngược lại, một model luôn dự đoán prevalence chung có thể calibrated tổng thể gần đúng nhưng discrimination rất kém.

### 6.2. Reliability diagram

Chia predicted probabilities thành các bin. Với bin k:

\[
confidence_k=\frac{1}{|B_k|}\sum_{i\in B_k}\hat p_i,
\]

\[
frequency_k=\frac{1}{|B_k|}\sum_{i\in B_k}y_i.
\]

Vẽ frequency theo confidence và thêm đường chéo y=x:
- Điểm gần đường chéo: calibration gần đúng trong bin.
- Điểm dưới đường chéo: xác suất dự đoán cao hơn tần suất thực tế, mô hình overconfident.
- Điểm trên đường chéo: xác suất dự đoán thấp hơn tần suất thực tế, mô hình underconfident.

Mỗi bin cần có số mẫu và số positive. Bin nhỏ có thể dao động mạnh nên không đọc đường biểu đồ mà bỏ qua support.

### 6.3. Brier score và log loss

Brier score cho binary classification:

\[
Brier=\frac{1}{N}\sum_{i=1}^{N}(\hat p_i-y_i)^2.
\]

Log loss:

\[
LogLoss=-\frac{1}{N}\sum_i
[y_i\log(\hat p_i)+(1-y_i)\log(1-\hat p_i)].
\]

Hai metric thấp hơn thường tốt hơn. Brier score phản ánh chất lượng xác suất tổng hợp, bao gồm calibration và khả năng phân biệt/resolution; không nên coi nó là calibration thuần túy. Log loss phạt mạnh dự đoán rất tự tin nhưng sai.

### 6.4. Expected Calibration Error

Với K bin:

\[
ECE=\sum_{k=1}^{K}\frac{|B_k|}{N}
|frequency_k-confidence_k|.
\]

ECE dễ diễn giải nhưng phụ thuộc số bin và cách chia bin. Khi so sánh mô hình, giữ cùng binning strategy và population. Báo thêm reliability diagram, Brier/log loss và support để tránh một con số ECE che khuất sai lệch cục bộ.

### 6.5. Calibration không chọn threshold

Calibration giúp xác suất có ý nghĩa hơn. Threshold quyết định khi nào chuyển xác suất thành hành động. Một xác suất 0,15 có thể cần hành động dương nếu chi phí FN rất lớn; cũng có thể không cần nếu chi phí FP và năng lực xử lý cao. Chọn threshold trên validation theo cost matrix, không dùng test.

## 7. Hiệu chỉnh xác suất khi cần

### 7.1. Khi nào nên hiệu chỉnh?

Cân nhắc calibration khi:
- Xác suất được dùng để ước lượng rủi ro hoặc tổn thất.
- Quyết định phụ thuộc expected cost.
- Score được dùng để phân bổ nguồn lực theo xác suất.
- Reliability diagram cho thấy sai lệch đáng kể và đủ support.
- Calibration suy giảm trên dữ liệu mới có nhãn đã xác minh.

Nếu chỉ cần ranking top-K, calibration có thể ít quan trọng hơn, nhưng vẫn cần hiểu score có ý nghĩa gì.

### 7.2. Sigmoid/Platt scaling

Sigmoid scaling fit một hàm sigmoid để ánh xạ score sang xác suất. Phương pháp ít tham số, thường phù hợp khi quan hệ giữa score và log-odds tương đối đơn giản.

### 7.3. Isotonic regression

Isotonic regression học một hàm đơn điệu linh hoạt hơn. Nó có thể sửa quan hệ phi tuyến nhưng dễ overfit nếu calibration set nhỏ. Cần so sánh bằng validation phù hợp.

### 7.4. Tránh leakage khi fit calibrator

Không fit calibrator trên prediction của chính dữ liệu đã dùng để fit model nền nếu các prediction đó quá lạc quan. Dùng calibration set độc lập hoặc out-of-fold predictions. Trong scikit-learn, CalibratedClassifierCV hỗ trợ quy trình calibration bằng cross-validation; splitter vẫn phải phù hợp với group/time structure.

Test cuối chỉ được dùng để đánh giá sau khi model, calibrator và threshold đã khóa.

## 8. Đánh giá chất lượng theo nhóm

### 8.1. Vì sao metric tổng thể có thể gây hiểu nhầm?

Giả sử nhóm A chiếm 90% dữ liệu và có recall 0,92; nhóm B chiếm 10% và có recall 0,55. Recall tổng có thể vẫn trông khá cao, nhưng nhóm B đang bị bỏ sót nhiều hơn.

Aggregate metric là cần thiết để mô tả population, nhưng không đủ để mô tả tác động lên từng phân khúc.

### 8.2. Chọn group attributes có căn cứ

Nhóm có thể được xác định theo:
- Kênh hoặc nguồn dữ liệu.
- Loại thiết bị.
- Khu vực vận hành.
- Nhóm sản phẩm.
- Khoảng tuổi của tài khoản hoặc thời gian sử dụng.
- Các thuộc tính được phép dùng trong đánh giá fairness theo chính sách và luật áp dụng.

Không tự suy đoán thuộc tính nhạy cảm từ dữ liệu khác. Thu thập, sử dụng và báo cáo thuộc tính nhóm phải tuân thủ quy định, quyền riêng tư và governance của tổ chức.

### 8.3. Metric theo nhóm

Với mỗi nhóm, báo cáo:
- Tổng support.
- Positive và negative support.
- TP, FP, FN, TN.
- Precision, recall, FPR và specificity.
- Brier score hoặc calibration diagnostics nếu xác suất quan trọng.
- Expected cost nếu có cost matrix.
- Khoảng bất định hoặc cảnh báo support thấp.

Không chỉ báo một tỷ lệ phần trăm. Ví dụ recall 80% trên 5 positive cases có độ bất định lớn hơn recall 80% trên 5.000 positive cases.

### 8.4. Worst-group và group gap

Với metric càng cao càng tốt:

\[
M_{worst}=\min_g M_g.
\]

Với metric lỗi càng thấp càng tốt:

\[
E_{worst}=\max_g E_g.
\]

Group gap có thể định nghĩa:

\[
Gap=\max_g M_g-\min_g M_g.
\]

Luôn nói rõ metric và tập nhóm được đưa vào phép tính. Không tính worst-group trên một nhóm chỉ có vài mẫu mà không nêu support và uncertainty.

### 8.5. Không kết luận nhân quả từ group gap

Chênh lệch có thể liên quan đến:
- Chất lượng nhãn khác nhau.
- Feature đo lường không đồng nhất.
- Support hoặc prevalence khác nhau.
- Nguồn dữ liệu và quy trình thu thập.
- Mức độ khó vốn có của bài toán.
- Quyết định threshold hoặc calibration.

Group gap là tín hiệu cần điều tra, không tự chứng minh nguyên nhân hoặc phân biệt đối xử. Ngược lại, gap nhỏ cũng không tự chứng minh fairness.

## 9. Các khái niệm fairness metrics

### 9.1. Demographic parity

So sánh tỷ lệ dự đoán dương giữa các nhóm:

\[
P(\hat Y=1\mid A=a).
\]

Metric này quan tâm tỷ lệ được chọn hoặc nhận một kết quả, không xét trực tiếp nhãn thật.

### 9.2. Equal opportunity

So sánh true positive rate giữa các nhóm:

\[
TPR_a=P(\hat Y=1\mid Y=1,A=a).
\]

Nó tập trung vào cơ hội được phát hiện đúng trong nhóm positive. Cần đủ positive support ở mỗi nhóm.

### 9.3. Equalized odds

Yêu cầu TPR và FPR gần nhau giữa các nhóm:

\[
TPR_a\approx TPR_b,\qquad FPR_a\approx FPR_b.
\]

Tiêu chí này xem xét cả bỏ sót và cảnh báo nhầm. Các fairness criteria có thể xung đột trong một số điều kiện, nhất là khi base rates khác nhau và mô hình không hoàn hảo.

### 9.4. Calibration theo nhóm

Calibration theo nhóm kiểm tra xác suất dự đoán có ý nghĩa tương tự giữa các nhóm hay không. Ví dụ, trong các dự đoán khoảng 0,7 của mỗi nhóm, tỷ lệ positive quan sát nên gần 70% nếu support đủ.

Calibration, demographic parity và equalized odds trả lời các câu hỏi khác nhau. Không thể dùng một metric duy nhất để tuyên bố mô hình công bằng trong mọi bối cảnh.

### 9.5. Chọn tiêu chí theo hậu quả và governance

Trước khi dùng fairness metric, thống nhất:
- Ai chịu tác động của quyết định?
- Loại lỗi nào gây hậu quả lớn nhất?
- Nhãn có đáng tin và được đo nhất quán không?
- Nhóm được định nghĩa ra sao?
- Tiêu chí nào có cơ sở pháp lý, nghiệp vụ và đạo đức?
- Ai phê duyệt trade-off và chịu trách nhiệm theo dõi?

Không tự động đặt threshold riêng cho từng nhóm chỉ để làm một metric bằng nhau. Đây là quyết định chính sách nhạy cảm cần căn cứ và phê duyệt phù hợp.

## 10. Support, uncertainty và nhóm nhỏ

### 10.1. Support quyết định độ tin cậy của metric

Recall có mẫu số là positive support; FPR có mẫu số là negative support. Một nhóm có nhiều tổng mẫu nhưng rất ít positive vẫn có recall không ổn định.

Báo riêng:
- n tổng.
- n positive.
- n negative.
- Số TP/FP/FN/TN.
- Khoảng thời gian và nguồn dữ liệu.

### 10.2. Khoảng Wilson cho tỷ lệ

Với tỷ lệ quan sát \(\hat p=x/n\), khoảng Wilson 95% có thể dùng để mô tả bất định của một tỷ lệ nhị thức. Nó thường ổn định hơn xấp xỉ chuẩn đơn giản khi tỷ lệ gần 0/1 hoặc n nhỏ.

Không diễn giải khoảng này như bảo đảm cho mọi kiểu lấy mẫu. Nếu có nhiều bản ghi cùng entity hoặc phụ thuộc thời gian, giả định độc lập cần được xem xét.

### 10.3. Bootstrap theo đơn vị độc lập

Nếu nhiều dòng thuộc cùng khách hàng, bootstrap từng dòng có thể đánh giá thấp bất định. Lấy mẫu entity rồi giữ toàn bộ dòng của entity được chọn. Với dữ liệu thời gian, cân nhắc block bootstrap.

Bootstrap không sửa selection bias, leakage hoặc nhãn sai. Nó chỉ mô tả biến thiên theo thiết kế lấy mẫu được chọn.

### 10.4. Không tự động loại nhóm nhỏ

Nhóm nhỏ có thể chịu tác động lớn. Thay vì xóa nhóm khỏi báo cáo:
- Đánh dấu chưa đủ dữ liệu để kết luận.
- Thu thập thêm audit cases.
- Dùng human review khi hậu quả cao.
- Báo khoảng bất định.
- Ghi rõ ngưỡng support tối thiểu và lý do.

### 10.5. Intersectional groups

Một nhóm tổng thể có thể che khác biệt ở giao của nhiều thuộc tính. Phân tích intersectional hữu ích nhưng số nhóm tăng nhanh và support giảm. Chọn các giao nhóm có ý nghĩa trước, báo support và tránh khái quát khi dữ liệu quá ít.

## 11. Phân tích sai số cho bài toán hồi quy

### 11.1. Residual theo vùng dự đoán

Vẽ residual theo predicted value để tìm:
- Bias thay đổi theo mức dự đoán.
- Phương sai residual tăng theo giá trị.
- Các vùng mô hình liên tục dự đoán thấp hoặc cao.
- Một số outlier có ảnh hưởng lớn.

### 11.2. Residual theo nhóm

Tính MAE, RMSE, mean residual và quantile absolute error cho từng nhóm. Mean residual gần 0 không bảo đảm sai số nhỏ vì lỗi dương và âm có thể triệt tiêu.

### 11.3. Sai số theo thời gian

Vẽ MAE hoặc mean residual theo cửa sổ thời gian. Nếu sai số tăng ở giai đoạn mới, kiểm tra thay đổi population, quy trình đo, seasonality và feature availability.

### 11.4. Target scale và metric

Nếu target có scale khác nhau giữa nhóm, MAE tuyệt đối có thể khó so sánh. Có thể bổ sung normalized error với định nghĩa rõ. Tránh MAPE khi actual gần 0; mẫu số nhỏ làm phần trăm lỗi bùng nổ.

### 11.5. Prediction intervals

Nếu mô hình cung cấp khoảng dự đoán, kiểm tra coverage và interval width theo nhóm. Coverage tổng thể đạt mục tiêu vẫn có thể che coverage thấp ở một nhóm cụ thể.

## 12. Tìm lát cắt dữ liệu có lỗi cao

### 12.1. Slice analysis

Một slice là tập con được định nghĩa bằng điều kiện có ý nghĩa, ví dụ:
- Nguồn traffic là mobile.
- Tài khoản mới dưới 30 ngày.
- Giao dịch vào cuối tuần.
- Giá trị feature nằm trong một khoảng.
- Dữ liệu có ít nhất một feature bị thiếu.

Tính metric và support cho từng slice. Không tạo quá nhiều slice tùy tiện rồi chỉ báo cáo những slice xấu hoặc tốt nhất.

### 12.2. Phân tích nhiều chiều

Có thể xem giao giữa nhóm và loại lỗi, ví dụ FN ở nhóm B trong giờ cao điểm. Nhưng số tổ hợp tăng nhanh; cần chọn giả thuyết trước và dùng validation để khám phá.

Nếu khám phá nhiều slice, xác nhận phát hiện trên một tập độc lập hoặc giai đoạn mới để giảm selection bias.

### 12.3. Feature bins

Chia một feature thành các khoảng theo ngưỡng nghiệp vụ hoặc quantile được xác định trên train. Kiểm tra metric và support mỗi khoảng. Không dùng quantile của test để tạo bins rồi coi kết quả là phân tích đã định trước.

### 12.4. Error concentration

Tính tỷ trọng lỗi theo slice:
- Số FN trong slice.
- Tỷ lệ FN trên toàn bộ FN.
- Recall của slice.
- Tỷ lệ slice trong population.

Một slice có nhiều lỗi chỉ vì chiếm phần lớn dữ liệu; một slice có recall rất thấp có thể có tỷ trọng lỗi nhỏ nhưng vẫn quan trọng.

## 13. Từ phát hiện đến hành động cải thiện

### 13.1. Bắt đầu bằng nguyên nhân có bằng chứng

Một quy trình:
1. Chọn loại lỗi hoặc slice có ảnh hưởng.
2. Xác minh nhãn và feature snapshot.
3. So sánh với các trường hợp tương tự được dự đoán đúng.
4. Đưa ra giả thuyết nguyên nhân.
5. Chọn một thay đổi có thể kiểm chứng.
6. Thiết kế ablation hoặc thí nghiệm đối chứng.
7. Đánh giá trên cùng validation splits.
8. Kiểm tra metric tổng, nhóm, calibration và chi phí.
9. Xác nhận trên test độc lập sau khi khóa phương án.

### 13.2. Sửa dữ liệu trước khi đổi thuật toán

Nếu lỗi đến từ:
- Sai đơn vị: sửa quy ước đơn vị và validation.
- Timezone sai: sửa timestamp pipeline.
- Nhãn sai: audit và adjudication.
- Missing handling không nhất quán: đưa transformer vào Pipeline.
- Category mới: định nghĩa fallback hoặc encoder phù hợp.

Thay mô hình mà không sửa nguyên nhân dữ liệu có thể chỉ che lỗi ở một tập cụ thể.

### 13.3. Feature engineering có giả thuyết

Tạo feature khi có lý do miền rõ ràng và feature sẵn có tại prediction time. Kiểm tra leakage, tương quan, độ ổn định và tác động theo nhóm. Dùng ablation để xác nhận feature mới có đóng góp.

### 13.4. Model và threshold

Nếu ranking kém, xem feature, model class, regularization và dữ liệu. Nếu ranking tốt nhưng trade-off FP/FN chưa phù hợp, kiểm tra threshold trên validation. Nếu xác suất không đáng tin, cân nhắc calibration trước khi dùng expected cost theo xác suất.

### 13.5. Human review và fallback

Khi dữ liệu thiếu căn cứ hoặc uncertainty cao, hệ thống có thể chuyển review thay vì ép dự đoán. Định nghĩa rõ:
- Điều kiện fallback.
- Ai xử lý.
- Thời gian phản hồi.
- Cách ghi nhận outcome.
- Cách đưa nhãn đã xác minh vào vòng cải thiện.

## 14. Ví dụ số: chênh lệch lỗi giữa hai nhóm

Giả sử mô hình được đánh giá trên một tập validation có hai nhóm. Các con số dưới đây là **dữ liệu giả lập để minh họa**, không phải kết quả thực nghiệm:

| Nhóm | TP | FN | FP | TN | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 85 | 15 | 40 | 360 | 500 |
| B | 39 | 21 | 48 | 192 | 300 |

Tính metric:

| Metric | Nhóm A | Nhóm B |
| --- | ---: | ---: |
| Positive support | 100 | 60 |
| Negative support | 400 | 240 |
| Recall | 85/100 = 0,85 | 39/60 = 0,65 |
| FPR | 40/400 = 0,10 | 48/240 = 0,20 |
| Precision | 85/125 = 0,68 | 39/87 ≈ 0,448 |

Nhóm B có recall thấp hơn 20 điểm phần trăm và FPR cao hơn 10 điểm phần trăm. Precision của nhóm B cũng thấp hơn. Đây là tín hiệu cần điều tra, nhưng chưa chứng minh nguyên nhân là mô hình, nhóm hay quy trình nhãn.

Giả sử chi phí FP = 2 đơn vị và FN = 10 đơn vị:

\[
Cost_A=2(40)+10(15)=230,
\]

\[
Cost_B=2(48)+10(21)=306.
\]

Chi phí trên mỗi bản ghi:
- Nhóm A: 230/500 = 0,46.
- Nhóm B: 306/300 = 1,02.

Nhóm B có chi phí trung bình cao hơn trong ví dụ. Cần xem prevalence, support, chất lượng nhãn, feature distribution và hậu quả của từng loại lỗi. Không nên chỉ tăng trọng số nhóm B rồi kết luận đã giải quyết vấn đề.

### 14.1. Kiểm tra calibration theo nhóm

Giả sử trong một bin xác suất khoảng 0,70:
- Nhóm A có mean predicted probability 0,70 và observed positive rate 0,68.
- Nhóm B có mean predicted probability 0,70 và observed positive rate 0,52.

Mô hình có vẻ overconfident hơn ở nhóm B trong vùng này. Trước khi hiệu chỉnh riêng, cần kiểm tra support trong bin, số positive, thời điểm và nhãn. Nếu bin B chỉ có ít mẫu, chênh lệch có thể chủ yếu do sampling uncertainty.

### 14.2. Kết luận có giới hạn

Kết quả giả lập cho thấy nhóm B có recall thấp hơn, FPR cao hơn và calibration kém hơn ở bin được xét. Bước tiếp theo là audit nhãn, phân tích FP/FN, kiểm tra feature quality và ước lượng khoảng bất định. Chỉ sau đó mới thử thay đổi preprocessing, feature, calibration hoặc decision policy trên validation.

## 15. Workflow scikit-learn: dữ liệu tổng hợp và chia tập

Ví dụ sau tạo hai nhóm giả lập với phân phối target khác nhau. Group label chỉ dùng để đánh giá; không đưa vào feature matrix của mô hình trong ví dụ. Đây là lựa chọn minh họa, không phải quy tắc rằng mọi ứng dụng đều phải loại group attribute khỏi model.

### 15.1. Tạo dữ liệu

```python
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
n_samples = 6000

groups = rng.choice(["A", "B"], size=n_samples, p=[0.6, 0.4])
feature_1 = rng.normal(size=n_samples)
feature_2 = rng.normal(size=n_samples)

group_effect = np.where(groups == "B", -0.65, 0.0)
logit = -1.8 + 1.2 * feature_1 + 0.7 * feature_2 + group_effect
probability = 1.0 / (1.0 + np.exp(-logit))
y = rng.binomial(1, probability)

X = pd.DataFrame({
    "feature_1": feature_1,
    "feature_2": feature_2,
})
groups = np.asarray(groups)
y = np.asarray(y)
```

Dữ liệu tổng hợp giúp tái tạo workflow, nhưng không mô phỏng đầy đủ các dạng bias, nhãn nhiễu hoặc cấu trúc của dữ liệu thật.

### 15.2. Tách development, validation và test

```python
from sklearn.model_selection import train_test_split

(
    X_dev, X_test,
    y_dev, y_test,
    groups_dev, groups_test,
) = train_test_split(
    X,
    y,
    groups,
    test_size=0.20,
    stratify=y,
    random_state=202,
)

(
    X_fit, X_valid,
    y_fit, y_valid,
    groups_fit, groups_valid,
) = train_test_split(
    X_dev,
    y_dev,
    groups_dev,
    test_size=0.25,
    stratify=y_dev,
    random_state=303,
)
```

Tập test chỉ dùng sau khi mô hình, calibrator và threshold đã được chọn. Nếu dữ liệu có entity lặp hoặc thời gian, thay random split bằng group-aware hoặc time-aware design.

## 16. Workflow scikit-learn: fit và calibration

### 16.1. Pipeline nền

```python
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

base_pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("classifier", LogisticRegression(
        max_iter=2000,
        random_state=42,
    )),
])

calibrated_model = CalibratedClassifierCV(
    estimator=base_pipeline,
    method="sigmoid",
    cv=5,
)

calibrated_model.fit(X_fit, y_fit)
```

CalibratedClassifierCV tạo quy trình hiệu chỉnh bằng cross-validation trên tập fit. Trong môi trường group/time, cần cấu hình splitter phù hợp hoặc cung cấp thiết kế calibration ngoài mẫu thích hợp. Kiểm tra API của phiên bản scikit-learn đang dùng.

### 16.2. Lấy xác suất đúng lớp

```python
positive_label = 1
positive_indices = np.flatnonzero(
    calibrated_model.classes_ == positive_label
)

if len(positive_indices) != 1:
    raise ValueError("Positive class is missing or ambiguous.")

positive_index = int(positive_indices[0])

p_valid = calibrated_model.predict_proba(X_valid)[:, positive_index]
p_test = calibrated_model.predict_proba(X_test)[:, positive_index]
```

Không mặc định cột xác suất thứ hai luôn là lớp dương. Kiểm tra classes_ và dùng đúng nhãn nghiệp vụ.

### 16.3. Kiểm tra calibration trên validation

```python
from sklearn.calibration import calibration_curve
from sklearn.metrics import brier_score_loss, log_loss

fraction_positive, mean_predicted = calibration_curve(
    y_valid,
    p_valid,
    n_bins=10,
    strategy="quantile",
)

brier = brier_score_loss(y_valid, p_valid)
loss = log_loss(y_valid, p_valid, labels=[0, 1])

print("Brier score:", brier)
print("Log loss:", loss)
print("Mean predicted by bin:", mean_predicted)
print("Observed positive rate by bin:", fraction_positive)
```

Đây là bước chẩn đoán validation. Nếu chọn calibration method hoặc thay đổi model sau khi xem kết quả, không dùng cùng kết quả đó như một ước lượng độc lập cuối cùng.

## 17. Chọn threshold theo chi phí trên validation

### 17.1. Định nghĩa cost matrix

Giả sử FP có chi phí 2 đơn vị và FN có chi phí 10 đơn vị. Chi phí quyết định đúng bằng 0. Khi xác suất đã có ý nghĩa, có thể so sánh expected cost của nhiều threshold.

### 17.2. Quét threshold

```python
from sklearn.metrics import confusion_matrix

cost_fp = 2.0
cost_fn = 10.0
thresholds = np.linspace(0.05, 0.95, 91)

threshold_results = []

for threshold in thresholds:
    prediction = (p_valid >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(
        y_valid,
        prediction,
        labels=[0, 1],
    ).ravel()

    total_cost = cost_fp * fp + cost_fn * fn

    threshold_results.append({
        "threshold": float(threshold),
        "fp": int(fp),
        "fn": int(fn),
        "total_cost": float(total_cost),
        "cost_per_record": float(total_cost / len(y_valid)),
    })

threshold_table = pd.DataFrame(threshold_results)
best_row = threshold_table.loc[threshold_table["total_cost"].idxmin()]
chosen_threshold = float(best_row["threshold"])

print(best_row)
```

Threshold được chọn trên validation. Nếu có giới hạn năng lực xử lý, thêm constraint như số cảnh báo tối đa hoặc precision tối thiểu thay vì chỉ tối thiểu hóa cost.

### 17.3. Không chọn threshold riêng theo nhóm một cách tự động

Trong bài thực hành, ta dùng một threshold chung. Threshold riêng theo nhóm là lựa chọn chính sách nhạy cảm, có thể chịu ràng buộc pháp lý và đạo đức. Chỉ cân nhắc sau khi có căn cứ, đánh giá tác động, governance và phê duyệt phù hợp.

## 18. Tính metric và calibration theo nhóm

### 18.1. Hàm ECE với binning cố định

```python
def expected_calibration_error(y_true, probabilities, n_bins=10):
    y_true = np.asarray(y_true)
    probabilities = np.asarray(probabilities)

    if len(y_true) != len(probabilities):
        raise ValueError("Inputs must have equal length.")
    if len(y_true) == 0:
        raise ValueError("Evaluation data is empty.")
    if not np.isfinite(probabilities).all():
        raise ValueError("Probabilities must be finite.")
    if np.any((probabilities < 0) | (probabilities > 1)):
        raise ValueError("Probabilities must be in [0, 1].")

    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    details = []

    for bin_id in range(n_bins):
        left, right = edges[bin_id], edges[bin_id + 1]
        if bin_id == n_bins - 1:
            mask = (probabilities >= left) & (probabilities <= right)
        else:
            mask = (probabilities >= left) & (probabilities < right)

        count = int(mask.sum())
        if count == 0:
            continue

        confidence = float(probabilities[mask].mean())
        observed = float(y_true[mask].mean())
        gap = abs(confidence - observed)
        ece += count / len(y_true) * gap

        details.append({
            "bin": bin_id,
            "n": count,
            "confidence": confidence,
            "observed_rate": observed,
            "absolute_gap": gap,
        })

    return ece, pd.DataFrame(details)
```

ECE phụ thuộc n_bins và chiến lược chia. Khi so sánh nhóm, giữ cùng quy tắc bins và báo support của từng bin.

### 18.2. Hàm tính metric theo nhóm

```python
from sklearn.metrics import brier_score_loss, confusion_matrix

def evaluate_by_group(y_true, probabilities, group_labels, threshold):
    y_true = np.asarray(y_true)
    probabilities = np.asarray(probabilities)
    group_labels = np.asarray(group_labels)
    prediction = (probabilities >= threshold).astype(int)

    rows = []

    for group_name in np.unique(group_labels):
        mask = group_labels == group_name
        yt = y_true[mask]
        yp = prediction[mask]
        pp = probabilities[mask]

        tn, fp, fn, tp = confusion_matrix(
            yt,
            yp,
            labels=[0, 1],
        ).ravel()

        positive_support = int((yt == 1).sum())
        negative_support = int((yt == 0).sum())

        recall = tp / (tp + fn) if (tp + fn) else np.nan
        fpr = fp / (fp + tn) if (fp + tn) else np.nan
        precision = tp / (tp + fp) if (tp + fp) else np.nan

        ece, _ = expected_calibration_error(yt, pp, n_bins=10)

        rows.append({
            "group": group_name,
            "n": int(mask.sum()),
            "positive_support": positive_support,
            "negative_support": negative_support,
            "tp": int(tp),
            "fp": int(fp),
            "fn": int(fn),
            "tn": int(tn),
            "precision": precision,
            "recall": recall,
            "fpr": fpr,
            "brier": brier_score_loss(yt, pp),
            "ece": ece,
        })

    return pd.DataFrame(rows)

group_report = evaluate_by_group(
    y_test,
    p_test,
    groups_test,
    chosen_threshold,
)

print(group_report)
```

Nếu một nhóm không có positive hoặc negative cases, recall hoặc FPR tương ứng không thể ước lượng và được ghi NaN. Không thay NaN bằng 0.

### 18.3. Tính group gap có điều kiện support

```python
minimum_positive_support = 20
eligible = group_report[
    group_report["positive_support"] >= minimum_positive_support
]

if len(eligible) >= 2:
    recall_gap = eligible["recall"].max() - eligible["recall"].min()
    worst_group_recall = eligible["recall"].min()
    print("Recall gap:", recall_gap)
    print("Worst-group recall:", worst_group_recall)
else:
    print("Insufficient positive support for a group comparison.")
```

Ngưỡng 20 chỉ là ví dụ minh họa, không phải chuẩn phổ quát. Cần đặt minimum support theo độ chính xác mong muốn, prevalence và hậu quả của quyết định.

## 19. Khoảng bất định cho recall theo nhóm

Với một nhóm có TP đúng trên n positive cases, recall là một tỷ lệ. Khoảng Wilson 95% có thể giúp thể hiện độ bất định:

```python
def wilson_interval(successes, trials, z=1.96):
    if trials <= 0:
        return (np.nan, np.nan)

    p_hat = successes / trials
    denominator = 1.0 + z**2 / trials
    center = (p_hat + z**2 / (2.0 * trials)) / denominator
    half_width = (
        z
        * np.sqrt(
            p_hat * (1.0 - p_hat) / trials
            + z**2 / (4.0 * trials**2)
        )
        / denominator
    )

    return center - half_width, center + half_width

for _, row in group_report.iterrows():
    lower, upper = wilson_interval(
        int(row["tp"]),
        int(row["positive_support"]),
    )
    print(row["group"], row["recall"], lower, upper)
```

Khoảng Wilson ở đây áp dụng cho tỷ lệ recall với positive cases được xem là các quan sát nhị thức độc lập. Nếu có nhiều bản ghi của cùng entity hoặc phụ thuộc thời gian, cần cluster/block bootstrap hoặc thiết kế uncertainty phù hợp hơn.

## 20. Ví dụ số tổng hợp và cách viết báo cáo

Giả sử một lần đánh giá tạo ra kết quả giả lập ở Mục 14. Báo cáo không nên chỉ ghi “nhóm B kém hơn”. Một báo cáo tốt có thể gồm:

- **Phạm vi:** hai nhóm A/B trên validation snapshot đã khóa.
- **Support:** A có 100 positive và 400 negative; B có 60 positive và 240 negative.
- **Kết quả:** recall A=0,85, B=0,65; FPR A=0,10, B=0,20.
- **Calibration:** trong bin confidence 0,70, observed rate của B thấp hơn A trong ví dụ.
- **Chi phí:** cost trên mỗi bản ghi của B cao hơn theo cost matrix đã định.
- **Giới hạn:** số liệu giả lập; chưa xác định nguyên nhân, chưa có kết luận nhân quả.
- **Bước tiếp theo:** audit nhãn, kiểm tra feature pipeline, xem FP/FN và tính khoảng bất định trước khi thử thay đổi.

Khi viết báo cáo thực tế, nêu model version, data snapshot, threshold, calibration method, group definition, metric code và thời gian đánh giá. Nếu metric nhóm có support thấp, ghi rõ chưa đủ bằng chứng thay vì bỏ nhóm khỏi bảng.

## 21. Monitoring sau triển khai

### 21.1. Khi nhãn đã có

Theo dõi theo cửa sổ thời gian:
- Precision, recall, FPR và expected cost.
- Brier score, log loss và reliability diagram.
- Metric theo nhóm và worst-group.
- Support từng nhóm và từng lớp.
- Tỷ lệ lỗi dữ liệu, missing và fallback.

Nhãn trễ có thể khiến metric gần đây chưa đầy đủ. Ghi rõ label maturity window và không so sánh các giai đoạn có mức hoàn thiện nhãn khác nhau.

### 21.2. Khi chưa có nhãn

Có thể theo dõi:
- Phân phối feature và missing rate.
- Tỷ lệ nhóm/nguồn trong traffic.
- Score distribution và prediction rate.
- Tỷ lệ out-of-range và fallback.
- Latency và lỗi pipeline.

Những tín hiệu này giúp phát hiện thay đổi đầu vào, nhưng không chứng minh mô hình còn chính xác hay calibrated khi chưa có nhãn.

### 21.3. Alert và rollback

Đặt guardrails trước khi triển khai, chẳng hạn:
- Recall nhóm quan trọng không thấp hơn mức tối thiểu.
- Group gap không vượt giới hạn đã thống nhất.
- ECE hoặc Brier không suy giảm vượt mức.
- Tỷ lệ fallback và latency không vượt ngân sách.

Nếu guardrail bị vi phạm:
1. Xác minh dữ liệu và nhãn.
2. Kiểm tra model, calibrator, threshold và feature pipeline version.
3. Tạm dừng rollout hoặc chuyển sang human review theo policy.
4. Rollback các artifact tương thích nếu cần.
5. Ghi incident và bổ sung regression case sau khi xác minh.

### 21.4. Version hóa

Lưu model, preprocessing, calibrator, threshold, feature schema, group definition, dataset snapshot, metric code và thời điểm hiệu lực. Nếu một thành phần thay đổi, phải biết kết quả nào thuộc phiên bản nào.

## 22. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ nhìn accuracy | Che giấu FN và chất lượng lớp hiếm | Xem confusion matrix, AP, recall và cost |
| Coi AUC cao là calibration tốt | Xác suất có thể quá tự tin | Reliability diagram, Brier và log loss |
| Chọn threshold trên test | Test bị biến thành development data | Chọn trên validation |
| Fit calibrator trên train predictions | Calibration quá lạc quan | Calibration set hoặc out-of-fold predictions |
| Báo metric nhóm không có support | Tạo cảm giác chắc chắn giả | Báo n, positive/negative support và interval |
| Gộp nhóm nhỏ không có căn cứ | Che giấu tác động | Định nghĩa group và aggregation minh bạch |
| Thay model trước khi audit nhãn | Không sửa được lỗi gốc | Xác minh nhãn và pipeline trước |
| Tạo quá nhiều slice rồi chỉ báo slice xấu | Selection bias | Định nghĩa giả thuyết và xác nhận độc lập |
| Random split cho dữ liệu nhóm/thời gian | Leakage | Group/time-aware split |
| Dùng thuộc tính tương lai | Metric lạc quan không triển khai được | Feature availability audit |
| Coi group gap là quan hệ nhân quả | Kết luận vượt bằng chứng | Điều tra nhãn, đo lường và sampling |
| Tự động đặt threshold riêng theo nhóm | Rủi ro chính sách/pháp lý | Governance và phê duyệt |
| Bỏ qua label delay | So sánh sai cửa sổ thời gian | Theo dõi label maturity |
| Chỉ theo dõi score khi chưa có nhãn | Không biết chất lượng thật | Thu thập audit labels |
| Rollback model nhưng giữ calibrator cũ | Artifact không tương thích | Version và rollback đồng bộ |

## 23. Bài tập thực hành

### Bài tập 1 — Phân biệt loại lỗi

Một mô hình phát hiện gian lận dự đoán âm cho một giao dịch thực sự gian lận. Điều tra cho thấy feature tổng hợp đã bỏ sót giao dịch trong ngày vì timezone bị chuyển sai.

1. Đây là FN hay FP?
2. Nguyên nhân gần nhất thuộc nhóm nào?
3. Nên sửa model trước hay kiểm tra feature pipeline trước?

### Bài tập 2 — Tính metric theo nhóm

Một nhóm có TP=72, FN=18, FP=30, TN=180.

1. Tính recall.
2. Tính FPR.
3. Tính precision.
4. Cần thêm support nào để diễn giải các tỷ lệ?

### Bài tập 3 — Đọc calibration

Trong bin dự đoán khoảng 0,8, confidence trung bình là 0,80 nhưng observed positive rate là 0,60.

1. Mô hình overconfident hay underconfident?
2. Absolute calibration gap là bao nhiêu?
3. Cần biết gì trước khi kết luận sai lệch có ý nghĩa?

### Bài tập 4 — Chọn metric

Một bài toán có prevalence 2%, chi phí bỏ sót cao và đội xử lý có giới hạn số cảnh báo mỗi ngày.

1. Vì sao accuracy không đủ?
2. Nên xem ranking metric nào?
3. Ngoài recall, cần thêm ràng buộc nào khi chọn threshold?

### Bài tập 5 — Leakage trong calibration

Nhóm fit Logistic Regression trên toàn bộ train, lấy predict_proba trên chính train rồi fit isotonic calibrator.

1. Vì sao quy trình này có thể quá lạc quan?
2. Hai cách tạo score ngoài mẫu là gì?
3. Test cuối được dùng ở thời điểm nào?

### Bài tập 6 — Nhóm có support nhỏ

Một nhóm có 8 positive cases, mô hình phát hiện đúng 6.

1. Recall là bao nhiêu?
2. Một trường hợp thay đổi sẽ làm recall đổi bao nhiêu điểm phần trăm?
3. Có nên kết luận nhóm này có recall ổn định không?

### Bài tập 7 — Group gap

Nhóm A có recall 0,90; nhóm B có recall 0,72.

1. Recall gap là bao nhiêu?
2. Có thể kết luận mô hình phân biệt đối xử chỉ từ con số này không?
3. Nêu ít nhất ba yếu tố cần kiểm tra.

### Bài tập 8 — Regression error analysis

Một mô hình có mean residual gần 0 nhưng RMSE cao.

1. Điều gì có thể xảy ra với residual dương và âm?
2. Nên xem thêm metric hoặc biểu đồ nào?
3. Vì sao mean residual một mình chưa đủ?

### Bài tập 9 — Hành động cải thiện

False negatives tập trung ở hồ sơ mới dưới 7 ngày, nơi nhiều feature lịch sử bị missing.

1. Đề xuất hai giả thuyết có thể kiểm chứng.
2. Nêu một thay đổi dữ liệu hoặc pipeline có thể thử.
3. Thiết kế đánh giá thế nào để biết thay đổi có thực sự cải thiện?

## 24. Đáp án tự đối chiếu

**Bài 1:** Đây là false negative vì nhãn thật dương nhưng dự đoán âm. Nguyên nhân gần nhất là feature pipeline/timezone transformation. Cần sửa và kiểm tra pipeline, tái tạo feature đúng thời điểm, rồi đánh giá lại model; đổi thuật toán trước khi sửa dữ liệu có thể không giải quyết lỗi.

**Bài 2:** Recall = 72/(72+18)=0,80. FPR = 30/(30+180)≈0,143. Precision = 72/(72+30)≈0,706. Cần biết tổng support, positive/negative support, khoảng thời gian, nguồn dữ liệu và độ tin cậy nhãn.

**Bài 3:** Mô hình overconfident vì xác suất dự đoán cao hơn tần suất positive. Gap tuyệt đối = 0,20. Cần biết số mẫu trong bin, positive count, cách binning, khoảng bất định và population/thời gian đánh giá.

**Bài 4:** Accuracy có thể cao do lớp âm chiếm đa số. Average Precision/PR curve hữu ích cho ranking khi lớp dương hiếm. Threshold cần đáp ứng expected cost, giới hạn cảnh báo/ngày, precision hoặc recall tối thiểu và quy trình review.

**Bài 5:** Prediction trên train thường lạc quan vì model đã fit trên chính các dòng đó; calibrator học từ score không đại diện dữ liệu mới. Dùng calibration set độc lập hoặc out-of-fold predictions qua cross-validation. Chỉ dùng test sau khi model và calibrator đã khóa.

**Bài 6:** Recall = 6/8=0,75. Một trường hợp làm recall thay đổi 1/8=12,5 điểm phần trăm. Support rất nhỏ nên không thể kết luận ổn định; cần thêm dữ liệu và khoảng bất định.

**Bài 7:** Gap = 0,90-0,72=0,18, tức 18 điểm phần trăm. Không thể kết luận quan hệ nhân quả hoặc phân biệt đối xử chỉ từ gap. Cần kiểm tra support, prevalence, label quality, feature measurement, temporal mix, threshold và quy trình thu thập dữ liệu.

**Bài 8:** Residual dương và âm có thể triệt tiêu làm mean gần 0 trong khi nhiều lỗi có độ lớn lớn. Xem MAE, RMSE, median absolute error, residual histogram và residual theo predicted value, nhóm và thời gian. Mean residual chỉ đo bias có hướng, không đo độ lớn sai số.

**Bài 9:** Giả thuyết có thể là dữ liệu lịch sử chưa đủ hình thành ở hồ sơ mới; hoặc missingness của feature mới mang thông tin nhưng pipeline đang xử lý không phù hợp. Có thể thử thêm missing indicators hoặc thiết kế fallback/feature window phù hợp. So sánh baseline và candidate trên cùng group/time-aware validation splits, báo recall, precision, calibration, support và guardrails; giữ test độc lập.

## 25. Ghi nhớ

Một quy trình phân tích sai số có giá trị cần nối kết chất lượng dự đoán, xác suất và tác động theo nhóm:

1. **Bắt đầu từ quyết định:** xác định loại lỗi và hậu quả thực tế.
2. **Xác minh nhãn và feature time:** không phân tích dự đoán dựa trên ground truth chưa chắc chắn hoặc dữ liệu tương lai.
3. **Tách FP và FN:** chúng có nguyên nhân và chi phí khác nhau.
4. **Phân tích residual:** với regression, xem cả hướng và độ lớn sai số.
5. **Tách discrimination và calibration:** ranking tốt không bảo đảm xác suất đáng tin.
6. **Đọc reliability diagram:** luôn kèm support và binning strategy.
7. **Báo metric theo nhóm:** precision, recall, FPR, calibration, cost và số mẫu.
8. **Diễn giải uncertainty:** nhóm nhỏ cần khoảng bất định và có thể cần thêm audit.
9. **Không suy nhân quả từ group gap:** điều tra nhãn, đo lường, sampling và quy trình.
10. **Chọn threshold trên validation:** không tối ưu policy trên test.
11. **Sửa nguyên nhân trước khi tăng độ phức tạp:** lỗi dữ liệu cần sửa ở pipeline.
12. **Theo dõi sau triển khai:** metric có nhãn, tín hiệu dữ liệu, version và rollback đều cần được quản lý.

Phân tích sai số không kết thúc ở việc liệt kê những dự đoán sai. Mục tiêu là biến từng phát hiện thành giả thuyết có thể kiểm chứng, cải thiện đúng thành phần của hệ thống và xác nhận rằng cải thiện không che giấu rủi ro ở một nhóm khác. Báo cáo tốt phải cho biết mô hình sai ở đâu, xác suất đáng tin đến mức nào, ai hoặc nhóm nào chịu ảnh hưởng, bằng chứng mạnh đến đâu và điều gì vẫn chưa thể kết luận.

