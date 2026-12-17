# Hiệu chỉnh xác suất và kiểm tra reliability diagram

Một mô hình phân loại có thể xếp hạng mẫu dương cao hơn mẫu âm khá tốt nhưng xác suất mà nó đưa ra vẫn không phản ánh đúng tần suất thực tế. Chẳng hạn, trong nhóm giao dịch được dự đoán có rủi ro 80%, chỉ 55% thực sự là gian lận. Mô hình có thể hữu ích để xếp hàng điều tra, nhưng nếu dùng xác suất 0,8 để ước lượng tổn thất, phân bổ nguồn lực hoặc giải thích rủi ro, kết quả sẽ sai lệch.

**Calibration (hiệu chỉnh xác suất)** đo mức độ phù hợp giữa xác suất dự đoán và tần suất nhãn thực tế. **Reliability diagram** là biểu đồ gom các dự đoán thành nhóm xác suất rồi so sánh xác suất trung bình với tỷ lệ dương quan sát được. Một mô hình được hiệu chỉnh tốt có tỷ lệ dương gần với xác suất trung bình trong các nhóm dự đoán, trong phạm vi sai số lấy mẫu.

Calibration khác với khả năng phân biệt (discrimination/ranking). Mô hình có thể xếp hạng tốt nhưng quá tự tin, hoặc có calibration tổng thể tốt nhưng không phân biệt được mẫu nào rủi ro hơn. Bài học này trình bày cách đọc reliability diagram, tính Brier score, log loss và Expected Calibration Error, chọn phương pháp hiệu chỉnh, đánh giá theo nhóm và thời gian, cũng như dùng scikit-learn để tạo xác suất đã hiệu chỉnh mà không rò rỉ dữ liệu.

Sau bài học, người học có thể:

1. Phân biệt calibration với discrimination và accuracy.
2. Diễn giải xác suất dự đoán và tần suất dương quan sát.
3. Đọc reliability diagram và hiểu ảnh hưởng của binning.
4. Tính Brier score, log loss, ECE và các thống kê calibration cơ bản.
5. Nhận diện overconfidence và underconfidence.
6. Đánh giá calibration theo nhóm, thời gian và lớp.
7. So sánh sigmoid/Platt scaling, isotonic regression và temperature scaling.
8. Thiết kế train/calibration/validation/test để tránh leakage.
9. Dùng scikit-learn CalibratedClassifierCV và calibration_curve.
10. Theo dõi calibration khi prevalence hoặc dữ liệu thay đổi.
11. Phân biệt hiệu chỉnh xác suất với lựa chọn decision threshold.
12. Đề xuất quy trình monitoring và cập nhật calibrator có kiểm soát.

## 1. Calibration và discrimination trả lời hai câu hỏi khác nhau

### 1.1. Discrimination: mô hình xếp hạng có tốt không?

Discrimination đo khả năng xếp mẫu dương cao hơn mẫu âm. Các metric thường dùng:
- ROC AUC.
- Average Precision (AP).
- Precision–Recall curve.
- Ranking metrics theo top-K nếu ứng dụng chọn một số trường hợp ưu tiên.

Một mô hình có AUC cao thường xếp hạng tương đối tốt, nhưng điều đó không bảo đảm xác suất 0,7 tương ứng tần suất dương 70%.

### 1.2. Calibration: xác suất có đúng nghĩa không?

Một mô hình được hiệu chỉnh tốt nếu trong các dự đoán có xác suất gần 0,7, khoảng 70% mẫu thực tế thuộc lớp dương, khi xét đủ nhiều mẫu đại diện.

Về mặt lý tưởng:

\[
P(Y=1\mid \hat p=p)=p.
\]

Trong thực tế, ta chỉ quan sát hữu hạn mẫu nên kiểm tra calibration bằng các bin, đường reliability hoặc metric tổng hợp.

### 1.3. Accuracy không đo calibration

Accuracy chỉ xét nhãn dự đoán sau khi áp dụng threshold. Nếu threshold không đổi, hai mô hình có thể có cùng accuracy nhưng xác suất rất khác nhau.

Ví dụ:
- Mô hình A dự đoán 0,51 cho một trường hợp dương.
- Mô hình B dự đoán 0,95 cho cùng trường hợp.
- Cả hai đều phân loại dương tại threshold 0,5.

Accuracy không cho biết mô hình nào đưa ra xác suất đáng tin hơn.

### 1.4. Bốn trường hợp thường gặp

| Discrimination | Calibration | Diễn giải |
| --- | --- | --- |
| Tốt | Tốt | Xếp hạng tốt và xác suất có ý nghĩa |
| Tốt | Kém | Có thể xếp hạng nhưng quá tự tin/thiếu tự tin |
| Kém | Tốt tổng thể | Xác suất trung bình phù hợp nhưng ít phân biệt cá thể |
| Kém | Kém | Cần điều tra cả dữ liệu, mô hình và pipeline |

Một mô hình dự đoán prevalence chung cho mọi mẫu có thể có calibration tổng thể gần đúng nhưng discrimination rất thấp.

## 2. Xác suất dự đoán và tần suất quan sát

### 2.1. Positive class

Với phân loại nhị phân, xác định rõ lớp dương trước khi kiểm tra calibration. Nếu nhãn là 0/1, xác suất dương thường là cột tương ứng với lớp 1, nhưng trong scikit-learn phải kiểm tra estimator.classes_.

Không mặc định cột thứ hai luôn là lớp nghiệp vụ cần quan tâm nếu nhãn có dạng chuỗi hoặc thứ tự lớp khác dự kiến.

### 2.2. Xác suất là ước lượng có điều kiện

Xác suất dự đoán \(\hat p(x)\) là ước lượng của \(P(Y=1\mid X=x)\). Nó không phải cam kết rằng một cá thể cụ thể có đúng một phần trăm khả năng xảy ra sự kiện theo cách có thể quan sát trực tiếp. Calibration được kiểm tra trên tập hợp nhiều dự đoán có xác suất tương tự.

### 2.3. Reliability theo nhóm xác suất

Chia dự đoán thành các bin \(B_1,\ldots,B_K\). Với bin k:

\[
conf_k=\frac{1}{|B_k|}\sum_{i\in B_k}\hat p_i,
\]

\[
freq_k=\frac{1}{|B_k|}\sum_{i\in B_k}y_i.
\]

- \(conf_k\): xác suất trung bình mà mô hình đưa ra.
- \(freq_k\): tỷ lệ dương quan sát được.

Nếu \(conf_k\) lớn hơn \(freq_k\), mô hình có xu hướng dự đoán quá cao trong bin đó. Nếu \(conf_k\) nhỏ hơn \(freq_k\), mô hình có xu hướng dự đoán thấp.

### 2.4. Calibration là tính chất của một population và thời điểm

Một mô hình có thể được hiệu chỉnh tốt trên validation lịch sử nhưng kém trên production khi prevalence, hành vi hoặc quy trình gán nhãn thay đổi. Luôn nêu rõ calibration được đo trên population, thời gian và nguồn dữ liệu nào.

## 3. Reliability diagram

### 3.1. Cách đọc biểu đồ

Reliability diagram có:
- Trục x: xác suất trung bình trong mỗi bin.
- Trục y: tỷ lệ lớp dương quan sát được trong bin.
- Đường chéo \(y=x\): calibration hoàn hảo theo các bin.

Điểm nằm dưới đường chéo nghĩa là tần suất dương thấp hơn xác suất dự đoán, tức mô hình quá tự tin ở vùng đó. Điểm nằm trên đường chéo nghĩa là tần suất dương cao hơn xác suất dự đoán, tức mô hình dự đoán thấp.

### 3.2. Ví dụ diễn giải

Nếu bin có confidence 0,8 nhưng fraction of positives là 0,6, mô hình dự đoán quá cao khoảng 0,2 ở vùng này. Nếu confidence 0,3 nhưng fraction of positives là 0,4, mô hình dự đoán thấp khoảng 0,1.

Không nên kết luận từ một bin nhỏ. Một bin có 8 mẫu và 6 positive có tỷ lệ 75%, nhưng khoảng bất định rộng hơn nhiều so với bin có 8.000 mẫu cùng tỷ lệ.

### 3.3. Đường chéo không có nghĩa mọi dự đoán đều đúng

Calibration là thuộc tính tổng hợp theo nhóm xác suất. Một mô hình có thể hiệu chỉnh tốt ở từng bin nhưng vẫn dự đoán sai từng cá thể. Calibration không thay thế đánh giá discrimination, residual, decision cost hoặc chất lượng dữ liệu.

### 3.4. Hiển thị số lượng mẫu

Một reliability diagram tốt nên kèm:
- Số mẫu mỗi bin.
- Số positive mỗi bin.
- Histogram phân phối predicted probabilities.
- Khoảng bất định của fraction of positives nếu có thể.

Nếu không hiển thị support, một đường biểu đồ mượt có thể tạo cảm giác chắc chắn giả.

## 4. Chọn binning strategy

### 4.1. Uniform bins

Chia khoảng [0,1] thành các khoảng có độ rộng bằng nhau. Ví dụ 10 bin: [0,0.1), [0.1,0.2), [0.2,0.3) và tiếp tục đều đến [0.9,1].

Ưu điểm:
- Dễ diễn giải.
- Mỗi bin tương ứng một khoảng xác suất cố định.

Hạn chế:
- Có thể có nhiều bin rất ít mẫu nếu xác suất tập trung ở một vùng.
- Các bin rỗng hoặc thưa làm biểu đồ nhiễu.

### 4.2. Quantile bins

Chia sao cho mỗi bin có số dự đoán gần bằng nhau.

Ưu điểm:
- Support mỗi bin tương đối cân bằng.
- Hữu ích khi score tập trung ở một số vùng.

Hạn chế:
- Độ rộng xác suất của các bin không bằng nhau.
- Nhiều giá trị trùng nhau có thể làm số bin thực tế ít hơn mong muốn.

### 4.3. Không chọn số bin để làm đường đẹp

Số bin ít có thể che sai lệch cục bộ; quá nhiều bin làm ước lượng tần suất rất nhiễu. Hãy thử một vài lựa chọn hợp lý, báo support và kiểm tra độ ổn định của kết luận. Không chọn binning chỉ vì nó làm candidate trông được hiệu chỉnh tốt hơn.

### 4.4. Binning không phải mô hình hiệu chỉnh

Reliability diagram là công cụ chẩn đoán. Nó gom dự đoán để so sánh confidence với frequency, không tự thay đổi xác suất của mô hình. Muốn hiệu chỉnh, cần một phương pháp được fit trên dữ liệu calibration phù hợp.

## 5. Các metric calibration

### 5.1. Brier score

Với phân loại nhị phân:

\[
Brier=\frac{1}{N}\sum_{i=1}^{N}(\hat p_i-y_i)^2.
\]

Brier score càng thấp càng tốt. Nó đánh giá sai số bình phương của xác suất. Brier score chịu ảnh hưởng cả calibration và discrimination/resolution; không nên diễn giải như metric calibration thuần túy.

### 5.2. Log loss

\[
LogLoss=-\frac{1}{N}\sum_{i=1}^{N}
[y_i\log(\hat p_i)+(1-y_i)\log(1-\hat p_i)].
\]

Log loss phạt mạnh các dự đoán rất tự tin nhưng sai. Cần tránh xác suất đúng bằng 0 hoặc 1 khi tính toán trực tiếp; thư viện thường xử lý clipping nội bộ.

### 5.3. Expected Calibration Error (ECE)

Với K bin:

\[
ECE=\sum_{k=1}^{K}\frac{|B_k|}{N}
|freq_k-conf_k|.
\]

ECE là trung bình có trọng số của chênh lệch giữa frequency và confidence trong từng bin. ECE thấp hơn thường biểu thị calibration gần hơn theo cách chia bin đã chọn.

ECE phụ thuộc số bin, chiến lược binning và support. Không có một giá trị ECE có thể so sánh công bằng nếu cách chia bin khác nhau.

### 5.4. Maximum Calibration Error (MCE)

\[
MCE=\max_k |freq_k-conf_k|.
\]

MCE tập trung vào bin lệch nhiều nhất. Nó nhạy với bin nhỏ và outlier, nên cần đọc cùng support và uncertainty.

### 5.5. Calibration intercept và slope

Có thể kiểm tra mối quan hệ giữa log-odds dự đoán và nhãn thực tế:
- Intercept lệch khỏi 0 có thể chỉ ra xác suất tổng thể quá cao/thấp.
- Slope nhỏ hơn 1 thường gợi ý dự đoán quá cực đoan.
- Slope lớn hơn 1 có thể gợi ý xác suất chưa đủ cực đoan.

Cách ước lượng phụ thuộc phương pháp và mô hình; cần dùng dữ liệu đánh giá độc lập, không fit lại calibrator trên test.

### 5.6. Không dùng một metric đơn lẻ

Báo cáo calibration nên kết hợp:
- Reliability diagram.
- Brier score.
- Log loss.
- ECE/MCE với cách binning được ghi rõ.
- Support và prevalence.
- Metric discrimination như ROC AUC/AP.
- Calibration theo nhóm/thời gian khi cần.

## 6. Overconfidence và underconfidence

### 6.1. Overconfidence

Mô hình quá tự tin khi xác suất dự đoán thường xa 0,5 hơn mức tần suất quan sát hỗ trợ. Ví dụ, dự đoán 0,9 nhưng chỉ khoảng 0,7 trường hợp là positive.

Nguyên nhân có thể gồm:
- Mô hình quá phức tạp hoặc overfit.
- Training distribution khác validation/production.
- Class weights hoặc resampling làm thay đổi prior hiệu dụng.
- Nhãn nhiễu hoặc thiếu đại diện.
- Regularization và tối ưu chưa phù hợp.

### 6.2. Underconfidence

Mô hình dự đoán quá dè dặt. Ví dụ, bin confidence 0,6 nhưng tần suất positive là 0,8. Mô hình vẫn có thể xếp hạng đúng nhưng xác suất không đủ lớn để diễn giải rủi ro.

### 6.3. Sai lệch toàn cục và cục bộ

- **Global miscalibration:** xác suất có xu hướng quá cao hoặc quá thấp trên phần lớn miền dự đoán.
- **Local miscalibration:** chỉ một vùng xác suất, nhóm hoặc giai đoạn bị lệch.

Một intercept correction có thể giúp sai lệch tổng thể nhưng không sửa được các vùng calibration cong hoặc khác nhau theo nhóm.

### 6.4. Calibration không sửa ranking kém

Một phép biến đổi đơn điệu như sigmoid thường giữ thứ tự score, nên không thể biến một ranking kém thành ranking tốt. Nếu AUC/AP thấp, cần xem lại feature, nhãn và mô hình nền thay vì chỉ hiệu chỉnh xác suất.

## 7. Phương pháp hiệu chỉnh xác suất

### 7.1. Sigmoid/Platt scaling

Fit một hàm sigmoid trên score của mô hình nền để ánh xạ score thành xác suất. Phương pháp này:
- Có ít tham số.
- Thường phù hợp khi quan hệ giữa score và log-odds gần tuyến tính.
- Ít linh hoạt hơn isotonic, nên có thể ổn định hơn khi calibration data không lớn.

### 7.2. Isotonic regression

Isotonic học một hàm đơn điệu không giảm từ score sang xác suất. Phương pháp linh hoạt, có thể mô tả quan hệ phi tuyến, nhưng dễ overfit khi calibration set nhỏ.

Isotonic có thể tạo các đoạn bậc thang và tie giữa các xác suất. Vì vậy ranking có thể thay đổi nhẹ do các tie mới.

### 7.3. Temperature scaling

Temperature scaling thường dùng cho neural networks. Chia logits cho một temperature dương rồi đưa qua softmax. Nó điều chỉnh độ tự tin mà thường giữ thứ tự lớp trong nhiều trường hợp.

### 7.4. Chọn phương pháp

| Phương pháp | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| Sigmoid/Platt | Gọn, ít tham số | Có thể không đủ linh hoạt |
| Isotonic | Linh hoạt, đơn điệu | Cần calibration data đủ lớn |
| Temperature scaling | Đơn giản cho logits neural | Chủ yếu điều chỉnh độ sắc của phân phối |

Không có phương pháp luôn tốt nhất. So sánh bằng validation/calibration protocol và giữ test cuối độc lập.

## 8. Thiết kế dữ liệu để calibration không bị leakage

### 8.1. Vai trò từng tập

- **Train:** fit mô hình nền và preprocessing.
- **Calibration:** fit phép biến đổi xác suất hoặc tạo out-of-fold scores cho calibrator.
- **Validation:** chọn cấu hình, phương pháp calibration hoặc chính sách nếu cần một tập riêng.
- **Test:** đánh giá cuối cùng sau khi đã khóa model và calibrator.

Không dùng test để fit calibrator.

### 8.2. Vì sao không fit calibrator trên prediction train?

Prediction trên chính dữ liệu đã fit thường quá lạc quan. Calibrator học từ các prediction này sẽ thấy score distribution không đại diện cho dữ liệu mới, dẫn tới xác suất sai khi triển khai.

### 8.3. Cross-validated calibration

CalibratedClassifierCV có thể dùng cross-validation để tạo dự đoán out-of-fold cho việc fit calibrator. Cần chọn CV splitter phù hợp với dữ liệu:
- Stratified folds cho mẫu phân loại độc lập.
- Group-aware folds cho entity lặp.
- Time-aware validation nếu dự đoán tương lai.

Không dùng random CV khi có temporal leakage hoặc group leakage.

### 8.4. Nested model selection

Nếu vừa tune hyperparameters vừa chọn phương pháp calibration, cần đánh giá toàn bộ quy trình trong nested CV hoặc dùng một test holdout độc lập. Mọi lựa chọn phải nằm trong development data; test chỉ mở sau khi khóa quyết định.

### 8.5. Refit sau calibration

Nếu fit calibrator trên score từ một model cụ thể rồi refit model nền trên nhiều dữ liệu hơn, score distribution có thể đổi. Calibrator cũ có thể không còn phù hợp. Cần dùng một protocol nhất quán: cross-validated calibration, giữ model/calibrator đã fit, hoặc tạo calibration data mới cho model cuối.

## 9. Calibration theo nhóm và theo thời gian

### 9.1. Group-wise calibration

Một mô hình có thể hiệu chỉnh tốt tổng thể nhưng quá tự tin ở một nhóm và dự đoán thấp ở nhóm khác. Kiểm tra reliability diagram, Brier score và ECE riêng theo nhóm khi support đủ.

### 9.2. Không kết luận từ bin nhỏ

Một nhóm có ít positive có thể tạo fraction of positives dao động mạnh. Báo:
- Tổng support.
- Positive support.
- Số mẫu mỗi bin.
- Khoảng bất định của frequency.
- Số bin thực tế.

Nếu support thấp, ghi “chưa đủ dữ liệu đánh giá” thay vì khẳng định calibration tốt hoặc kém.

### 9.3. Calibration theo thời gian

Theo dõi reliability theo tháng/quý hoặc các cửa sổ vận hành. Nếu xác suất 0,8 trước đây tương ứng 80% positive nhưng hiện chỉ 60%, calibrator có thể đã lỗi thời hoặc dữ liệu/nhãn thay đổi.

### 9.4. Không tự động dùng calibrator riêng cho từng nhóm

Calibrator riêng có thể giảm sai lệch cục bộ nhưng cần đủ dữ liệu, cơ sở nghiệp vụ, kiểm tra fairness và governance. Không chia nhóm quá nhỏ rồi fit một calibrator riêng vì sẽ overfit.

## 10. Calibration và class imbalance

### 10.1. Prevalence ảnh hưởng xác suất

Khi positive class hiếm, xác suất nền thấp. Một mô hình train trên dữ liệu cân bằng nhân tạo có thể tạo score hữu ích cho ranking nhưng xác suất thô không phản ánh prevalence production.

### 10.2. Class weights

Class weights làm thay đổi đóng góp của từng lớp vào loss. Điều này có thể thay đổi ranking và calibration. Không giả định predict_proba sau khi dùng class_weight là xác suất population đã hiệu chuẩn.

### 10.3. Resampling

Oversampling/undersampling thay đổi phân phối lớp trong training data. Calibration set và test nên giữ phân phối mục tiêu tự nhiên hoặc dùng thiết kế trọng số phù hợp.

Không resample calibration/test chỉ để tạo số lớp cân bằng rồi diễn giải xác suất như production.

### 10.4. Prior shift

Nếu giả định \(P(X\mid Y)\) ổn định nhưng class prior thay đổi, posterior probability có thể cần điều chỉnh theo prior mới. Đây là trường hợp đặc biệt; nếu quan hệ đặc trưng theo lớp cũng đổi, phép prior correction đơn giản không đủ.

### 10.5. Calibration sau khi triển khai

Khi có nhãn mới đại diện, kiểm tra prevalence, reliability và Brier/log loss. Chỉ cập nhật calibrator sau khi nhãn được xác minh và dùng một tập calibration phù hợp; giữ test hoặc audit độc lập để kiểm tra.

## 11. Thực hành scikit-learn: fit model và calibrator

Ví dụ dưới dùng phân loại nhị phân với nhãn 0/1, dữ liệu độc lập và đặc trưng số. Với dữ liệu nhóm hoặc thời gian, thay CV splitter bằng thiết kế phù hợp.

### 11.1. Pipeline nền

```python
import numpy as np
import pandas as pd

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.calibration import CalibratedClassifierCV

base_model = Pipeline([
    ("scale", StandardScaler()),
    ("classifier", LogisticRegression(
        max_iter=2000,
        class_weight=None,
        random_state=42,
    )),
])

calibrated_model = CalibratedClassifierCV(
    estimator=base_model,
    method="sigmoid",
    cv=5,
)

calibrated_model.fit(X_train, y_train)
```

CalibratedClassifierCV dùng cross-validation bên trong tập train để tạo cơ sở fit calibration. Nếu chọn method hoặc hyperparameters bằng validation, không dùng test cho các lựa chọn đó.

### 11.2. Lấy đúng xác suất positive class

```python
classes = calibrated_model.classes_
positive_label = 1
positive_index = np.flatnonzero(classes == positive_label)

if len(positive_index) != 1:
    raise ValueError("Positive label is missing or ambiguous.")

positive_index = int(positive_index[0])
p_valid = calibrated_model.predict_proba(X_valid)[:, positive_index]
```

Kiểm tra classes_ trước khi lấy cột xác suất. Với nhãn dạng chuỗi, đặt positive_label theo đúng nhãn cần theo dõi.

### 11.3. Reliability diagram và Brier score

```python
import matplotlib.pyplot as plt

from sklearn.calibration import calibration_curve
from sklearn.metrics import brier_score_loss, log_loss

p_test = calibrated_model.predict_proba(X_test)[:, positive_index]

fraction_positive, mean_predicted = calibration_curve(
    y_test,
    p_test,
    n_bins=10,
    strategy="quantile",
)

fig, ax = plt.subplots(figsize=(6, 6))
ax.plot([0, 1], [0, 1], linestyle="--", label="Perfect calibration")
ax.plot(mean_predicted, fraction_positive, marker="o", label="Model")
ax.set_xlabel("Mean predicted probability")
ax.set_ylabel("Fraction of positives")
ax.set_title("Reliability diagram")
ax.legend()
plt.tight_layout()
plt.show()

print("Brier:", brier_score_loss(y_test, p_test))
print("Log loss:", log_loss(y_test, p_test, labels=[0, 1]))
```

Đoạn này dùng test để minh họa đánh giá cuối cùng sau khi model/calibrator đã được khóa. Trong quá trình phát triển, dùng validation để chọn phương pháp và giữ test kín.

### 11.4. Tính ECE với binning tường minh

```python
def expected_calibration_error(y_true, probabilities, n_bins=10):
    y_true = np.asarray(y_true)
    probabilities = np.asarray(probabilities)

    if len(y_true) != len(probabilities):
        raise ValueError("y_true and probabilities must have equal length.")
    if len(y_true) == 0:
        raise ValueError("Calibration data is empty.")
    if not np.isfinite(probabilities).all():
        raise ValueError("Probabilities must be finite.")
    if np.any((probabilities < 0) | (probabilities > 1)):
        raise ValueError("Probabilities must lie in [0, 1].")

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

        ece += (count / len(y_true)) * gap
        details.append({
            "bin": bin_id,
            "count": count,
            "confidence": confidence,
            "observed_rate": observed,
            "absolute_gap": gap,
        })

    return ece, pd.DataFrame(details)


ece, ece_table = expected_calibration_error(y_test, p_test, n_bins=10)
print("ECE:", ece)
print(ece_table)
```

ECE phụ thuộc số bin và cách chia. Khi so sánh model, giữ cùng binning strategy, cùng population và cùng khoảng thời gian. Với multiclass, cần định nghĩa rõ cách tính ECE one-vs-rest hay top-label.

## 12. Calibration theo nhóm

### 12.1. Brier score theo nhóm

```python
group_values = np.asarray(groups_test)
y_test_array = np.asarray(y_test)
group_records = []

for group_name in np.unique(group_values):
    mask = group_values == group_name
    y_group = y_test_array[mask]
    p_group = p_test[mask]

    if len(y_group) == 0:
        continue

    group_records.append({
        "group": group_name,
        "n": len(y_group),
        "positive_support": int((y_group == 1).sum()),
        "prevalence": float(y_group.mean()),
        "brier": brier_score_loss(y_group, p_group),
    })

group_calibration = pd.DataFrame(group_records)
print(group_calibration)
```

Brier score là metric xác suất tổng hợp, không phải calibration thuần túy. Cần xem reliability diagram hoặc ECE theo nhóm để hiểu vùng xác suất bị lệch.

### 12.2. Reliability theo từng nhóm

Có thể lặp calibration_curve cho từng nhóm đủ support. Không gộp bin nhỏ hoặc thiếu positive mà không ghi chú. Nếu một nhóm có rất ít positive, cần thêm dữ liệu audit hoặc báo khoảng bất định rộng.

## 13. Ước lượng bất định cho reliability

### 13.1. Tỷ lệ dương trong bin là ước lượng

Fraction of positives trong bin là tỷ lệ mẫu dương quan sát. Với bin có n mẫu, tỷ lệ này có sampling uncertainty. Đường reliability không nên được xem như đường sự thật chính xác.

### 13.2. Bootstrap theo mẫu

Với dữ liệu i.i.d., có thể bootstrap các cặp (y, p) để tính lại reliability, ECE hoặc Brier. Nếu có nhiều bản ghi mỗi entity, lấy mẫu theo entity; nếu có phụ thuộc thời gian, dùng block bootstrap.

### 13.3. Bin quá nhỏ

Nếu bin có rất ít mẫu:
- Tỷ lệ dương thay đổi mạnh khi một nhãn đổi.
- ECE/MCE biến động theo cách chia bin.
- Đường reliability có thể gấp khúc không ổn định.

Giảm số bin, dùng quantile strategy hoặc thu thập thêm dữ liệu; luôn báo support.

### 13.4. So sánh calibrator

Khi so sánh sigmoid và isotonic, dùng cùng split và cùng evaluation data. Báo Brier, log loss, ECE với cùng binning và reliability diagram. Không chọn calibrator trên test rồi báo test như đánh giá độc lập.

## 14. Ví dụ số: đọc reliability diagram và ECE

Giả sử validation có 1.000 dự đoán được chia thành bốn bin bằng nhau. Các số dưới đây là **dữ liệu giả lập để minh họa**, không phải kết quả benchmark:

| Bin | Số mẫu | Mean predicted probability | Fraction of positives | Absolute gap |
| --- | ---: | ---: | ---: | ---: |
| 1 | 250 | 0,10 | 0,08 | 0,02 |
| 2 | 250 | 0,30 | 0,24 | 0,06 |
| 3 | 250 | 0,60 | 0,58 | 0,02 |
| 4 | 250 | 0,90 | 0,84 | 0,06 |

Vì mỗi bin có 25% số mẫu:

\[
ECE=0,25(0,02+0,06+0,02+0,06)=0,04.
\]

ECE bằng 0,04 theo cách chia bốn bin này. Mô hình có xu hướng overpredict ở cả bốn bin vì fraction of positives thấp hơn mean predicted probability. Sai lệch lớn nhất là 0,06 ở bin 2 và 4.

Không nên kết luận calibration tổng thể tốt chỉ vì ECE là 0,04. Cần xem binning, support, confidence intervals, Brier/log loss, prevalence và các nhóm quan trọng. Nếu bin 4 chỉ chứa 250 mẫu nhưng 5 positive bị đổi nhãn, fraction of positives có thể thay đổi đáng kể.

## 15. Calibration không phải decision threshold

### 15.1. Hai bước khác nhau

- Calibration biến score thành xác suất có ý nghĩa hơn.
- Decision threshold biến xác suất/score thành hành động.

Một xác suất đã hiệu chuẩn 0,2 có thể được dùng để dự đoán dương nếu chi phí bỏ sót rất cao, hoặc dự đoán âm nếu chi phí cảnh báo nhầm cao. Calibration không tự chọn hành động tối ưu.

### 15.2. Threshold theo chi phí

Nếu xác suất đã hiệu chuẩn, chi phí false positive là \(C_{FP}\), false negative là \(C_{FN}\), và chi phí quyết định đúng được xem là 0, threshold Bayes đơn giản là:

\[
t^*=\frac{C_{FP}}{C_{FP}+C_{FN}}.
\]

Công thức cần các giả định về chi phí, calibration và không có ràng buộc năng lực xử lý. Trong thực tế, threshold cần được chọn trên validation theo chi phí và guardrail đã xác định.

### 15.3. Không hiệu chỉnh chỉ để đạt threshold mong muốn

Không điều chỉnh calibrator chỉ để làm nhiều mẫu vượt threshold hoặc đạt một tỷ lệ cảnh báo mong muốn. Calibration phải phản ánh quan hệ giữa xác suất và tần suất nhãn; decision policy mới là nơi xử lý mục tiêu và giới hạn vận hành.

## 16. Multiclass calibration

### 16.1. Xác suất nhiều lớp

Với K lớp, mô hình trả vector:

\[
\hat{\mathbf p}(x)=(\hat p_1,\ldots,\hat p_K),
\quad \sum_{k=1}^{K}\hat p_k=1.
\]

Calibration đa lớp có nhiều định nghĩa. Có thể kiểm tra one-vs-rest cho từng lớp hoặc top-label calibration, trong đó xét độ tin cậy của lớp có xác suất cao nhất.

### 16.2. One-vs-rest reliability

Với lớp k, tạo nhãn nhị phân \(y_k=1\) nếu mẫu thuộc lớp k và so sánh \(\hat p_k\) với tỷ lệ \(y_k=1\) theo bins. Cách này giúp tìm lớp nào có xác suất quá cao hoặc quá thấp.

### 16.3. Top-label calibration

Lấy lớp có xác suất lớn nhất và confidence tương ứng. Gom confidence thành bins rồi so sánh tỷ lệ dự đoán đúng trong mỗi bin. Cách này đánh giá độ tin cậy của nhãn đứng đầu, nhưng có thể che vấn đề ở các lớp không đứng đầu.

### 16.4. Không chỉ xem tổng xác suất bằng 1

Tổng xác suất bằng 1 là invariant cần thiết nhưng không chứng minh calibration. Một mô hình luôn trả [0,9; 0,1] vẫn có tổng bằng 1 nhưng có thể quá tự tin.

## 17. Monitoring và cập nhật calibrator

### 17.1. Theo dõi khi nhãn đã có

Theo dõi:
- Reliability diagram theo cửa sổ thời gian.
- Brier score và log loss.
- ECE với binning cố định.
- Calibration theo nhóm.
- Prevalence và positive support.
- Score distribution và tỷ lệ missing label.

### 17.2. Khi nhãn chưa có

Có thể theo dõi phân phối score, feature và tỷ lệ dự đoán theo nhóm. Những tín hiệu này giúp phát hiện thay đổi đầu vào nhưng không xác nhận calibration vì chưa có outcome thật.

### 17.3. Khi nào fit lại calibrator?

Cân nhắc cập nhật khi:
- Calibration suy giảm kéo dài trên nhãn đã xác minh.
- Prevalence hoặc quy trình nghiệp vụ thay đổi.
- Mô hình nền được retrain.
- Feature pipeline hoặc cách đo lường thay đổi.

Không cập nhật calibrator chỉ vì một batch nhỏ có ECE xấu. Xác minh support, label delay và tính đại diện trước.

### 17.4. Versioning

Lưu đồng bộ:
- Model version.
- Calibrator version và method.
- Dataset/calibration snapshot.
- Positive label và class order.
- Binning strategy và metric implementation.
- Threshold/decision policy.
- Thời gian fit và thời gian hiệu lực.

Khi rollback, khôi phục model và calibrator tương thích cùng decision policy.

## 18. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi AUC cao là calibration tốt | Xác suất có thể vẫn quá tự tin | Xem reliability diagram và Brier/log loss |
| Coi accuracy là metric calibration | Không thấy sai lệch xác suất | Đánh giá trực tiếp probability |
| Fit calibrator trên train predictions | Calibrator học score quá lạc quan | Dùng out-of-fold hoặc calibration set độc lập |
| Dùng test để chọn calibrator | Test mất tính độc lập | Chọn trên development/validation |
| Bỏ qua positive label và class order | Lấy nhầm cột xác suất | Kiểm tra classes_ |
| Quá nhiều bins | Bin ít mẫu, đường nhiễu | Báo support và thử binning hợp lý |
| Quá ít bins | Che sai lệch cục bộ | Kiểm tra nhiều mức bin và uncertainty |
| Resample calibration/test | Xác suất không phản ánh prevalence mục tiêu | Giữ phân phối đánh giá tự nhiên |
| Dùng ECE mà không nêu binning | Không thể so sánh kết quả | Ghi n_bins và strategy |
| Coi Brier là calibration thuần túy | Bỏ qua discrimination/resolution | Báo cùng ranking và reliability |
| Fit calibrator riêng cho nhóm nhỏ | Overfit và bất ổn | Kiểm tra support và governance |
| Không theo dõi theo thời gian | Calibrator lỗi thời | Monitoring có nhãn và audit |
| Refit model nhưng giữ calibrator cũ | Score distribution có thể thay đổi | Recalibrate theo protocol |
| Dùng threshold thay cho calibration | Quyết định không có xác suất đáng tin | Tách calibration và decision policy |

## 19. Bài tập thực hành

### Bài tập 1 — Calibration và discrimination

Một mô hình có ROC AUC = 0,91 nhưng các dự đoán khoảng 0,8 chỉ có 60% positive thực tế.

1. Discrimination có tốt không?
2. Calibration ở vùng 0,8 như thế nào?
3. Có thể dùng xác suất 0,8 để ước lượng rủi ro trực tiếp không?

### Bài tập 2 — Đọc reliability bin

Một bin có mean predicted probability 0,35 và fraction of positives 0,50.

1. Mô hình overconfident hay underconfident?
2. Chênh lệch tuyệt đối là bao nhiêu?
3. Cần biết thêm thông tin gì trước khi kết luận?

### Bài tập 3 — Tính ECE

Có ba bin:
- Bin A: 100 mẫu, confidence 0,2, observed rate 0,1.
- Bin B: 200 mẫu, confidence 0,5, observed rate 0,4.
- Bin C: 700 mẫu, confidence 0,8, observed rate 0,75.

1. Tính absolute gap từng bin.
2. Tính ECE có trọng số.
3. Vì sao ECE thay đổi nếu đổi binning?

### Bài tập 4 — Chọn phương pháp calibration

Calibration set có 300 mẫu. Nhóm muốn so sánh sigmoid và isotonic.

1. Phương pháp nào ít tham số hơn?
2. Phương pháp nào linh hoạt hơn nhưng có nguy cơ overfit hơn?
3. Cần dùng tập nào để so sánh và giữ tập nào cho đánh giá cuối?

### Bài tập 5 — Leakage

Một nhóm fit model trên train, lấy predict_proba trên chính train rồi fit isotonic calibrator.

1. Vì sao đây là thiết kế không phù hợp?
2. Có thể dùng phương pháp nào để tạo score ngoài mẫu?
3. Test nên được sử dụng ở thời điểm nào?

### Bài tập 6 — Class imbalance

Training data được oversample để cân bằng lớp, nhưng production prevalence chỉ 1%.

1. Xác suất đầu ra có thể gặp vấn đề gì?
2. Calibration/test nên giữ phân phối nào?
3. Vì sao không nên resample calibration set theo tỷ lệ 50/50?

### Bài tập 7 — Calibration theo nhóm

Reliability diagram tổng thể gần đường chéo. Nhóm A nằm trên đường chéo, nhóm B nằm dưới đường chéo.

1. Mô hình dự đoán thấp ở nhóm nào?
2. Mô hình overpredict ở nhóm nào?
3. Cần kiểm tra support và dữ liệu nào trước khi fit calibrator riêng?

### Bài tập 8 — Calibration và threshold

Một xác suất đã hiệu chuẩn là 0,12. Chi phí FP là 5 đơn vị, chi phí FN là 45 đơn vị, giả định chi phí quyết định đúng bằng 0 và không có capacity constraint.

1. Tính threshold Bayes đơn giản.
2. Quyết định dương hay âm ở xác suất 0,12?
3. Vì sao calibration tốt không tự quyết định threshold trong mọi bài toán?

## 20. Đáp án tự đối chiếu

**Bài 1:** ROC AUC 0,91 cho thấy khả năng xếp hạng tốt. Ở vùng confidence 0,8, observed rate 0,6 nên mô hình overpredict/overconfident khoảng 0,2. Không nên diễn giải 0,8 là tần suất thực tế nếu chưa hiệu chỉnh và kiểm tra trên population phù hợp.

**Bài 2:** Observed rate 0,50 cao hơn confidence 0,35, nên mô hình underconfident ở bin đó. Gap tuyệt đối là 0,15. Cần biết support, positive count, binning và khoảng bất định.

**Bài 3:** Gap A = 0,10; B = 0,10; C = 0,05. ECE = 0,1×(100/1000) + 0,1×(200/1000) + 0,05×(700/1000) = 0,065. ECE phụ thuộc cách gom bins vì confidence và observed rate được tính lại theo từng bin.

**Bài 4:** Sigmoid/Platt có ít tham số hơn. Isotonic linh hoạt hơn nhưng có nguy cơ overfit khi calibration set nhỏ. Dùng development/validation hoặc cross-validation để so sánh, giữ test độc lập cho đánh giá cuối.

**Bài 5:** Prediction trên train thường lạc quan vì model đã fit trên chính các mẫu đó. Calibrator sẽ học từ score không đại diện cho dữ liệu mới. Dùng out-of-fold predictions hoặc calibration set độc lập. Chỉ mở test sau khi model và calibrator đã được khóa.

**Bài 6:** Oversampling thay đổi class prior hiệu dụng nên xác suất có thể không khớp prevalence production. Calibration/test nên phản ánh population mục tiêu hoặc dùng trọng số thiết kế phù hợp. Resample calibration set sẽ làm thay đổi tần suất lớp và không còn đại diện cho production probability.

**Bài 7:** Nhóm A nằm trên đường chéo nghĩa observed rate cao hơn predicted probability: mô hình dự đoán thấp. Nhóm B nằm dưới đường chéo: mô hình dự đoán quá cao. Cần kiểm tra số mẫu, positive support, chất lượng nhãn, prevalence, thời gian và feature distribution trước khi cân nhắc calibrator riêng.

**Bài 8:** Threshold = 5/(5+45) = 0,10. Vì 0,12 lớn hơn 0,10, quyết định dương theo giả định. Calibration chỉ làm xác suất đáng tin hơn; threshold còn phụ thuộc chi phí, capacity, yêu cầu precision/recall và chính sách nghiệp vụ.

## 21. Ghi nhớ

Calibration giúp xác suất mô hình phản ánh tần suất thực tế trong population được đánh giá:

1. **Calibration khác discrimination:** ranking tốt không bảo đảm xác suất đúng nghĩa.
2. **Reliability diagram:** so sánh mean predicted probability với fraction of positives theo bins.
3. **Overconfidence:** predicted probability cao hơn observed rate; underconfidence là ngược lại.
4. **Binning:** uniform và quantile có trade-off; luôn báo support.
5. **Metrics:** kết hợp Brier, log loss, ECE/MCE và reliability diagram.
6. **Methods:** sigmoid, isotonic và temperature scaling phù hợp với các điều kiện khác nhau.
7. **No leakage:** fit calibrator trên out-of-fold scores hoặc calibration data độc lập, không dùng test.
8. **Group/time:** calibration tổng thể có thể che sai lệch theo nhóm và giai đoạn.
9. **Class imbalance:** resampling và class weights có thể làm xác suất lệch prevalence production.
10. **Prior shift:** cần kiểm tra giả định trước khi điều chỉnh posterior.
11. **Threshold riêng biệt:** calibration không thay thế decision policy.
12. **Monitoring/versioning:** lưu model, calibrator, data snapshot, class order, binning và threshold đồng bộ.

Một xác suất chỉ hữu ích khi người dùng hiểu nó đại diện cho điều gì và được kiểm tra trên population nào. Hãy đánh giá calibration bằng dữ liệu phù hợp, báo support và bất định, tách việc hiệu chỉnh khỏi quyết định nghiệp vụ, rồi theo dõi lại khi dữ liệu và prevalence thay đổi.

