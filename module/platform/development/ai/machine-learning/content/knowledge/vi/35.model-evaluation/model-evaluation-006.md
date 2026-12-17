# Lựa chọn threshold bằng validation theo chi phí sai sót

Một mô hình phân loại thường tạo ra score hoặc xác suất cho mỗi mẫu. Để biến đầu ra đó thành quyết định vận hành, hệ thống cần một **decision threshold**: nếu score vượt ngưỡng thì phát cảnh báo, chặn giao dịch, chuyển hồ sơ cho nhân viên hoặc dự đoán mẫu thuộc lớp dương. Chọn ngưỡng vì vậy là một phần của chính sách ra quyết định, gắn với chi phí sai sót và năng lực xử lý của tổ chức.

Ngưỡng mặc định 0,5 thường được dùng trong ví dụ phân loại nhị phân, nhưng hiếm khi là lựa chọn tối ưu cho mọi ứng dụng. Nếu bỏ sót một trường hợp dương gây thiệt hại lớn, tổ chức có thể chấp nhận nhiều cảnh báo sai hơn để tăng recall. Nếu mỗi cảnh báo cần nhân viên điều tra và số nhân viên có hạn, hệ thống phải giới hạn số cảnh báo hoặc ưu tiên precision. Cùng một mô hình có thể tạo ra nhiều chính sách khác nhau chỉ bằng cách thay đổi threshold.

Bài học này trình bày cách lựa chọn threshold bằng validation theo chi phí sai sót. Người học sẽ phân biệt threshold với tham số mô hình, hiểu chiều của score và xác suất, đọc confusion matrix, tính precision/recall/F-beta, xây dựng hàm chi phí, phân tích ROC/PR curve, kiểm soát alert capacity và đánh giá độ ổn định của ngưỡng. Phần thực hành dùng scikit-learn Pipeline, quét threshold trên validation và chỉ đánh giá test một lần sau khi đã khóa quyết định.

Sau bài học, người học có thể:

1. Phân biệt tham số mô hình, score, xác suất và decision threshold.
2. Xác định đúng lớp dương và chiều score trước khi đặt ngưỡng.
3. Tính confusion matrix và các metric phụ thuộc threshold.
4. Tính expected cost từ chi phí false positive và false negative.
5. Chọn threshold theo precision, recall, F-beta và giới hạn năng lực xử lý.
6. Diễn giải ROC curve, Precision–Recall curve và vai trò của từng threshold.
7. Chọn threshold trên validation mà không làm rò rỉ test.
8. Giải thích nested cross-validation và holdout discipline.
9. Đánh giá calibration, prior shift và ảnh hưởng đến threshold.
10. Kiểm tra metric theo nhóm, theo thời gian và độ bất định của threshold.
11. Xây dựng workflow Python có Pipeline, threshold sweep và test độc lập.

## 1. Threshold là gì và khác tham số mô hình ra sao?

### 1.1. Hai giai đoạn của một quyết định

Một bộ phân loại thường có hai giai đoạn:

1. **Scoring:** mô hình đã huấn luyện nhận đặc trưng x và tạo score hoặc xác suất.
2. **Decision:** một quy tắc hậu xử lý chuyển score thành nhãn hoặc hành động.

Với xác suất của lớp dương \(p(x)=P(Y=1\mid X=x)\), quy tắc đơn giản là:

\[
\hat y_t(x)=
\begin{cases}
1 & \text{nếu } p(x)\ge t,\\
0 & \text{nếu } p(x)<t.
\end{cases}
\]

Trong đó t là threshold. Khi t giảm, nhiều mẫu được gán lớp dương hơn; recall thường tăng và precision có thể giảm. Khi t tăng, ít mẫu bị gán dương hơn; precision thường tăng nhưng recall có thể giảm.

### 1.2. Threshold không phải trọng số học được

Tham số mô hình như trọng số w, bias b, hệ số cây hoặc tham số kernel được ước lượng trong quá trình fit. Threshold thường được chọn sau khi mô hình đã tạo score, dựa trên validation và mục tiêu vận hành.

Thay threshold:
- Không làm thay đổi trọng số hoặc cấu trúc mô hình đã fit.
- Không thay đổi thứ tự xếp hạng nếu score giữ nguyên.
- Có thể thay đổi nhãn dự đoán, confusion matrix, precision, recall, F1 và chi phí.
- Không cải thiện khả năng phân biệt giữa mẫu dương và âm; nó chỉ chọn điểm vận hành trên đường cong hiện có.

Nếu mô hình xếp một mẫu dương có score thấp hơn nhiều mẫu âm, thay threshold không thể sửa lỗi xếp hạng đó. Khi ranking kém, cần cải thiện dữ liệu, đặc trưng hoặc mô hình thay vì chỉ tìm một ngưỡng khác.

### 1.3. Vì sao threshold 0,5 không phải mặc định tối ưu?

Threshold 0,5 có ý nghĩa đơn giản khi xác suất được hiệu chuẩn, hai loại quyết định có chi phí đối xứng và không có ràng buộc khác. Trong nhiều bài toán:
- Bỏ sót gian lận tốn kém hơn điều tra nhầm một giao dịch.
- Bỏ sót bệnh cần kiểm tra thêm có thể nguy hiểm hơn gọi thêm người đến khám.
- Cảnh báo quá nhiều có thể vượt năng lực nhân viên.
- Tỷ lệ lớp dương rất thấp nên precision ở ngưỡng 0,5 có thể không đáp ứng mục tiêu.

Threshold nên được chọn từ chi phí, yêu cầu chất lượng và giới hạn vận hành được xác định trước.

## 2. Score, probability và chiều của lớp dương

### 2.1. Score không nhất thiết là xác suất

Mô hình có thể trả về:
- Xác suất từ predict_proba.
- Decision score từ decision_function.
- Similarity hoặc distance được biến đổi thành score.
- Điểm rủi ro do một hệ thống kết hợp nhiều tín hiệu tạo ra.

Chỉ xác suất đã được hiệu chuẩn mới có thể diễn giải trực tiếp như ước lượng xác suất lớp dương. Một score 0,8 không mặc nhiên có nghĩa xác suất đúng là 80%.

### 2.2. Xác định lớp dương rõ ràng

Trong bài toán nhị phân, lớp dương là lớp mà tổ chức muốn phát hiện hoặc hành động. Lớp dương không nhất thiết có nhãn số 1; nó có thể là chuỗi như fraud, urgent hoặc positive.

Trong scikit-learn, các cột của predict_proba được sắp theo estimator.classes_. Không nên mặc định cột thứ hai luôn là lớp nghiệp vụ mà mình muốn theo dõi nếu chưa kiểm tra classes_.

Ví dụ, nếu classes_ là ["normal", "fraud"], xác suất fraud nằm ở cột thứ hai. Nếu thứ tự lớp khác, phải tìm chỉ số cột bằng nhãn cụ thể.

### 2.3. Chiều của decision score

Với phân loại nhị phân của các estimator scikit-learn có decision_function, score dương thường hướng về classes_[1] và score âm hướng về classes_[0]. Tuy nhiên, phải kiểm tra tài liệu estimator cụ thể, đặc biệt với mô hình anomaly detection, ranking hoặc score tự xây dựng.

Với anomaly score, giá trị lớn có thể biểu thị bất thường; với distance score, giá trị nhỏ có thể biểu thị gần lớp mục tiêu. Trước khi chọn threshold:
1. Xác định score cao hay thấp tương ứng lớp dương.
2. Kiểm tra bằng vài mẫu đã biết nhãn.
3. Kiểm tra lớp và thứ tự cột xác suất.
4. Ghi lại quy ước score trong báo cáo và code.

### 2.4. Threshold trên score và threshold trên probability

Threshold 0,35 trên xác suất không tương đương threshold 0,35 trên decision score. Ngưỡng score phụ thuộc thang đo của mô hình và có thể thay đổi sau khi fit lại, đổi regularization hoặc thay đổi preprocessing.

Nếu cần diễn giải chi phí theo xác suất, nên dùng xác suất được hiệu chuẩn. Nếu chỉ cần giới hạn số cảnh báo hoặc chọn top-K, score ranking có thể đủ, nhưng ngưỡng vận hành khi đó mang ý nghĩa xếp hạng chứ không phải xác suất.

## 3. Confusion matrix và bốn loại kết quả

Với lớp dương được định nghĩa rõ, confusion matrix gồm:

| | Dự đoán dương | Dự đoán âm |
| --- | ---: | ---: |
| Thực tế dương | True Positive (TP) | False Negative (FN) |
| Thực tế âm | False Positive (FP) | True Negative (TN) |

- **TP:** phát hiện đúng một trường hợp dương.
- **FN:** bỏ sót một trường hợp dương.
- **FP:** cảnh báo nhầm một trường hợp âm.
- **TN:** loại đúng một trường hợp âm.

Threshold làm thay đổi cách phân loại score, do đó làm thay đổi cả bốn ô. Tổng số mẫu không đổi:

\[
N=TP+FP+FN+TN.
\]

### 3.1. Ví dụ nhỏ

Giả sử có 100 giao dịch, trong đó 10 giao dịch gian lận. Ở một threshold, hệ thống phát hiện đúng 8 giao dịch gian lận, bỏ sót 2, đồng thời cảnh báo nhầm 9 giao dịch bình thường.

Khi đó:
- TP = 8.
- FN = 2.
- FP = 9.
- TN = 81.
- Tổng cảnh báo = TP + FP = 17.

Confusion matrix giúp chuyển các chỉ số trừu tượng thành số lượng công việc và sai sót thực tế.

### 3.2. Cẩn thận với thứ tự nhãn

Khi dùng confusion_matrix trong scikit-learn, thứ tự hàng/cột phụ thuộc labels hoặc thứ tự lớp được xác định. Nếu tự unpack thành tn, fp, fn, tp, phải truyền labels=[negative_label, positive_label] để bảo đảm thứ tự:

\[
\begin{bmatrix}
TN & FP\\
FN & TP
\end{bmatrix}.
\]

Nếu không, có thể tính sai chi phí dù code không báo lỗi.

## 4. Các metric phụ thuộc threshold

### 4.1. Precision

\[
Precision=\frac{TP}{TP+FP}.
\]

Precision trả lời: trong các trường hợp được cảnh báo, bao nhiêu trường hợp thực sự dương? Precision cao giúp giảm số cảnh báo nhầm và công việc điều tra không cần thiết.

Nếu không có dự đoán dương, mẫu số bằng 0; cần quy ước metric hoặc báo rằng không có cảnh báo.

### 4.2. Recall (Sensitivity/TPR)

\[
Recall=\frac{TP}{TP+FN}.
\]

Recall trả lời: trong tất cả trường hợp dương thật, hệ thống phát hiện được bao nhiêu? Recall cao giúp giảm bỏ sót, nhưng thường phải đánh đổi bằng nhiều FP hơn khi threshold giảm.

### 4.3. Specificity và false positive rate

\[
Specificity=\frac{TN}{TN+FP},
\qquad
FPR=\frac{FP}{FP+TN}=1-Specificity.
\]

Specificity đo tỷ lệ mẫu âm được loại đúng. FPR đo tỷ lệ mẫu âm bị cảnh báo nhầm.

### 4.4. F1 và F-beta

F1 là trung bình điều hòa của precision và recall:

\[
F_1=2\frac{Precision\cdot Recall}{Precision+Recall}.
\]

F-beta cho phép điều chỉnh trọng số tương đối:

\[
F_\beta=(1+\beta^2)
\frac{Precision\cdot Recall}
{\beta^2 Precision+Recall}.
\]

- \(\beta>1\): ưu tiên recall hơn precision.
- \(\beta<1\): ưu tiên precision hơn recall.
- \(\beta=1\): F1 cân bằng hai chỉ số theo trung bình điều hòa.

F-beta hữu ích khi cần một metric gộp, nhưng nó không biểu diễn trực tiếp chi phí tiền bạc. Hai mô hình có cùng F1 vẫn có thể tạo số lượng FP/FN và chi phí khác nhau.

### 4.5. Accuracy và balanced accuracy

\[
Accuracy=\frac{TP+TN}{N}.
\]

Accuracy có thể gây hiểu lầm khi lớp dương hiếm. Nếu 99% mẫu là âm, mô hình luôn dự đoán âm vẫn đạt accuracy 99% nhưng recall lớp dương bằng 0.

Balanced accuracy nhị phân là trung bình recall của hai lớp:

\[
BalancedAccuracy=\frac{Sensitivity+Specificity}{2}.
\]

Khi dữ liệu mất cân bằng, nên báo cáo confusion matrix, precision, recall, F-beta và metric theo lớp thay vì chỉ nhìn accuracy.

## 5. Chi phí nghiệp vụ và expected cost

### 5.1. Gắn từng loại sai sót với chi phí

Trong nhiều ứng dụng, FP và FN không có hậu quả như nhau:
- FP có thể tốn thời gian nhân viên xác minh.
- FN có thể gây thất thoát, rủi ro an toàn hoặc mất khách hàng.
- TP có thể tạo lợi ích do phát hiện đúng.
- TN có thể tránh được chi phí xử lý.

Một hàm chi phí đơn giản chỉ xét hai loại lỗi:

\[
TotalCost=C_{FP}\cdot FP+C_{FN}\cdot FN.
\]

Chi phí trung bình trên mỗi mẫu:

\[
ExpectedCostPerCase=
\frac{C_{FP}FP+C_{FN}FN}{N}.
\]

C_FP và C_FN phải được xác định cùng đơn vị tiền hoặc đơn vị tổn thất. Không cộng một chi phí tính bằng đồng với một chi phí tính bằng phút nếu chưa quy đổi.

### 5.2. Hàm chi phí đầy đủ hơn

Nếu cần tính cả lợi ích và chi phí của quyết định đúng:

\[
TotalCost=
C_{FP}FP+C_{FN}FN+C_{TP}TP+C_{TN}TN.
\]

Có thể dùng giá trị âm để biểu diễn lợi ích, nhưng cần thống nhất quy ước. Trong thực tế, chi phí của TP có thể bao gồm nhân lực xử lý, còn lợi ích phát hiện đúng có thể phụ thuộc giá trị giao dịch hoặc mức độ nghiêm trọng.

### 5.3. Expected cost theo xác suất

Giả sử xác suất lớp dương p đã được hiệu chuẩn, chi phí của quyết định đúng bằng 0, chi phí FP là C_FP và chi phí FN là C_FN.

- Nếu dự đoán dương, expected cost là \(C_{FP}(1-p)\).
- Nếu dự đoán âm, expected cost là \(C_{FN}p\).

Chọn dự đoán dương khi:

\[
C_{FP}(1-p)\le C_{FN}p.
\]

Suy ra ngưỡng Bayes:

\[
t^*=\frac{C_{FP}}{C_{FP}+C_{FN}}.
\]

Nếu C_FN lớn hơn C_FP, threshold lý thuyết thấp hơn 0,5. Công thức này chỉ là điểm khởi đầu khi xác suất được hiệu chuẩn, chi phí đúng/sai ổn định, không có giới hạn năng lực xử lý và các quyết định được xét độc lập. Khi có alert capacity, chi phí theo nhóm hoặc calibration không tốt, cần chọn threshold bằng validation theo đúng chính sách thực tế.

### 5.4. Chi phí phải được xác định trước khi xem kết quả

Nếu liên tục thay C_FP và C_FN để làm một mô hình thắng, đánh giá sẽ bị thiên lệch. Hãy làm rõ với nghiệp vụ:
- FP và FN gây hậu quả gì?
- Chi phí trung bình có thay đổi theo loại trường hợp không?
- Có chi phí xử lý cho mỗi cảnh báo?
- Có mức thiệt hại tối đa hoặc yêu cầu an toàn bắt buộc?
- Chi phí có khác theo phân khúc hoặc thời điểm?

Ghi lại giả định và đơn vị trong tài liệu đánh giá.

## 6. Precision, recall, F-beta và giới hạn năng lực xử lý

### 6.1. Ràng buộc precision hoặc recall

Một chính sách có thể yêu cầu:
- Recall tối thiểu 90% để hạn chế bỏ sót.
- Precision tối thiểu 70% để mỗi cảnh báo có khả năng hữu ích.
- F2 tối đa nếu recall quan trọng hơn precision.
- F0.5 tối đa nếu cần giảm cảnh báo sai.

Có thể chọn threshold thấp nhất đạt recall tối thiểu, hoặc threshold cao nhất vẫn đạt precision tối thiểu, tùy mục tiêu. Không nên chỉ tối ưu F-beta nếu nghiệp vụ có một giới hạn cứng cần thỏa mãn.

### 6.2. Alert capacity

Nếu đội vận hành chỉ xử lý được tối đa K cảnh báo mỗi ngày, threshold cần thỏa:

\[
TP(t)+FP(t)\le K.
\]

Trong trường hợp này, có thể chọn threshold có expected cost thấp nhất trong tập threshold không vượt K. Nếu số cảnh báo thay đổi theo lưu lượng, K có thể là số tuyệt đối theo ca hoặc tỷ lệ theo số giao dịch.

### 6.3. Top-K và threshold cố định

- **Threshold cố định:** cảnh báo mọi mẫu có score ít nhất t. Số cảnh báo thay đổi theo lưu lượng và phân phối score.
- **Top-K:** xếp hạng mẫu theo score và chọn K mẫu cao nhất trong một batch/ca. Số cảnh báo bị giới hạn nhưng threshold hiệu dụng thay đổi theo batch.
- **Hybrid:** dùng threshold tối thiểu để loại mẫu rủi ro thấp, sau đó giới hạn top-K trong phần còn lại.

Top-K có thể buộc hệ thống chọn K mẫu ngay cả khi tất cả score đều thấp. Nếu không có đủ trường hợp cần xử lý, nên cho phép số cảnh báo thấp hơn K thay vì lấp đầy quota bằng mẫu kém chất lượng.

### 6.4. Khi không có threshold khả thi

Nếu không threshold nào vừa đạt precision tối thiểu vừa đạt recall tối thiểu và alert capacity, đó là tín hiệu cho thấy mô hình hoặc nguồn lực chưa đáp ứng yêu cầu. Không nên âm thầm bỏ một ràng buộc. Cần cải thiện ranking, bổ sung nhân lực, phân tầng xử lý hoặc thương lượng lại mục tiêu vận hành.

## 7. ROC curve và lựa chọn điểm vận hành

### 7.1. ROC curve

ROC curve biểu diễn:
- Trục x: False Positive Rate.
- Trục y: True Positive Rate (Recall).

Mỗi điểm trên đường cong tương ứng với một threshold. Khi giảm threshold, TPR thường tăng nhưng FPR cũng có thể tăng.

### 7.2. ROC AUC

ROC AUC đo khả năng xếp hạng một mẫu dương cao hơn một mẫu âm trên toàn bộ threshold. Nó không chọn threshold và không trực tiếp phản ánh chi phí vận hành tại một điểm cụ thể.

Với dữ liệu rất mất cân bằng, ROC AUC có thể trông tốt dù số FP tuyệt đối vẫn lớn vì số mẫu âm rất nhiều. Vì vậy cần chuyển FPR thành số cảnh báo dự kiến và đối chiếu năng lực xử lý.

### 7.3. Youden J

Một tiêu chí thường gặp là:

\[
J=TPR-FPR.
\]

Chọn threshold tối đa hóa J tương đương tìm điểm cân bằng sensitivity và specificity theo một cách nhất định. Đây không phải lựa chọn tối ưu trong mọi bài toán: J không sử dụng trực tiếp C_FP, C_FN, prevalence hay alert capacity.

Dùng J khi mục tiêu cân bằng hai tỷ lệ phù hợp với bài toán, không dùng như quy tắc mặc định thay cho phân tích chi phí.

## 8. Precision–Recall curve

### 8.1. Định nghĩa

Precision–Recall curve biểu diễn precision theo recall khi threshold thay đổi. Đường cong cho thấy mức precision phải đánh đổi để đạt một mức recall cụ thể.

Với lớp dương hiếm, PR curve thường giúp nhìn rõ chất lượng phát hiện lớp dương hơn ROC curve. Baseline precision của một bộ xếp hạng ngẫu nhiên xấp xỉ prevalence của lớp dương.

### 8.2. Average Precision

Average Precision (AP) tổng hợp precision trên các mức recall. AP phản ánh chất lượng ranking nhưng không tự chọn threshold vận hành. Một mô hình AP cao vẫn có thể không đáp ứng alert capacity hoặc chi phí tại threshold cần dùng.

### 8.3. Chọn threshold từ PR curve

Có thể:
1. Xác định recall tối thiểu hoặc precision tối thiểu.
2. Tìm các threshold thỏa ràng buộc trên validation.
3. Tính expected cost và số cảnh báo tại các threshold đó.
4. Chọn threshold phù hợp nhất trong tập khả thi.

Không nên chọn threshold chỉ bằng cách nhìn đường cong rồi ước lượng bằng mắt. Hãy tính confusion matrix và chi phí thực tế ở điểm được chọn.

## 9. Quy trình lựa chọn threshold trên validation

Một quy trình rõ ràng:

1. Xác định lớp dương và chiều score.
2. Huấn luyện mô hình bằng tập train.
3. Tạo score/probability cho validation chưa được dùng để fit mô hình.
4. Quét một dải threshold phù hợp.
5. Tính confusion matrix, precision, recall, F-beta, expected cost và alert count.
6. Loại các threshold vi phạm ràng buộc.
7. Chọn threshold có chi phí thấp nhất trong tập khả thi hoặc tối ưu tiêu chí đã định trước.
8. Kiểm tra độ ổn định của threshold trên các fold hoặc bootstrap.
9. Khóa mô hình, threshold và chính sách.
10. Đánh giá một lần trên test độc lập.

Validation phải đại diện cho quần thể và thời điểm triển khai. Nếu tỷ lệ lớp hoặc chi phí ở production khác validation, cần hiệu chỉnh protocol hoặc cập nhật validation set trước khi đưa ra quyết định.

## 10. Holdout discipline và nested cross-validation

### 10.1. Vai trò của train, validation và test

- **Train:** fit preprocessing và tham số mô hình.
- **Validation:** chọn hyperparameter, threshold, calibration và chính sách quyết định theo protocol đã định.
- **Test:** ước lượng chất lượng cuối cùng sau khi mọi lựa chọn đã được khóa.

Nếu dùng test để thử nhiều threshold rồi chọn threshold có cost thấp nhất, test đã trở thành validation. Kết quả test sau đó sẽ lạc quan và không còn là ước lượng độc lập.

### 10.2. Tại sao tune hyperparameter và threshold có thể gây overfit validation?

Nếu thử hàng trăm cấu hình mô hình và hàng trăm threshold trên cùng một validation nhỏ, ta có thể vô tình chọn một tổ hợp hưởng lợi từ nhiễu lấy mẫu. Càng thử nhiều lựa chọn, nguy cơ overfit validation càng cao.

### 10.3. Nested cross-validation

Nested CV có hai vòng:
- **Inner loop:** chọn hyperparameter, calibration và threshold theo quy trình được định trước.
- **Outer loop:** đánh giá toàn bộ quy trình đã chọn trên fold chưa tham gia lựa chọn.

Trong mỗi outer fold, threshold phải được chọn chỉ từ dữ liệu huấn luyện/validation bên trong outer training partition. Outer test fold không được dùng để chọn threshold.

### 10.4. Holdout cuối cùng

Một protocol đơn giản và minh bạch:
- Tách test độc lập ngay từ đầu.
- Chia phần development thành train và validation.
- Fit mô hình trên train.
- Chọn threshold trên validation.
- Giữ nguyên mô hình và threshold.
- Đánh giá một lần trên test.

Nếu refit mô hình trên train + validation sau khi chọn threshold, phân phối score có thể thay đổi. Khi đó threshold cũ có thể không còn phù hợp; cần một tập calibration/threshold độc lập hoặc cross-fitted predictions để xác định lại chính sách mà vẫn giữ test kín.

## 11. Calibration và ý nghĩa của xác suất

### 11.1. Calibration là gì?

Mô hình được hiệu chuẩn tốt nếu trong nhóm dự đoán có xác suất khoảng 0,8, tỷ lệ mẫu dương thực tế xấp xỉ 80%. Calibration trả lời xác suất có phản ánh tần suất quan sát hay không; discrimination trả lời mô hình có xếp mẫu dương cao hơn mẫu âm hay không.

Một mô hình có ranking tốt chưa chắc calibration tốt. Ngược lại, một mô hình dự đoán prevalence chung cho mọi mẫu có thể được hiệu chuẩn tổng thể nhưng không phân biệt được mẫu nào rủi ro hơn.

### 11.2. Đánh giá calibration

Có thể dùng:
- Reliability diagram.
- Brier score.
- Log loss.
- Expected Calibration Error (ECE), với lưu ý kết quả phụ thuộc cách chia bin.

Nên kiểm tra calibration theo lớp và theo phân khúc khi số mẫu đủ lớn. ECE đơn lẻ không mô tả toàn bộ chất lượng xác suất.

### 11.3. Hiệu chuẩn xác suất

Các phương pháp thường dùng:
- Sigmoid/Platt scaling.
- Isotonic regression.
- Temperature scaling cho mô hình neural phù hợp.

Dữ liệu calibration phải độc lập với dữ liệu dùng để fit mô hình nền theo protocol. Không fit calibrator trên test. Isotonic linh hoạt nhưng dễ overfit khi calibration set nhỏ; sigmoid có ít bậc tự do hơn.

### 11.4. Threshold phụ thuộc calibration

Công thức threshold theo chi phí ở mục 5 dựa trên xác suất có ý nghĩa. Nếu model overconfident hoặc underconfident, threshold 0,1 không còn diễn giải đúng là rủi ro 10%. Có thể vẫn tối ưu empirical cost trên validation bằng score, nhưng threshold đó chỉ có ý nghĩa trong thang score và phân phối đã đánh giá.

## 12. Prior shift và thay đổi prevalence

### 12.1. Prevalence ảnh hưởng precision

Precision phụ thuộc tỷ lệ lớp dương trong quần thể. Ngay cả khi TPR và FPR không đổi, khi prevalence giảm, số FP có thể lớn so với TP và precision giảm.

Vì vậy, precision đo trên validation có prevalence khác production có thể không dự báo đúng khối lượng cảnh báo thực tế.

### 12.2. Label shift

Trong một giả định label shift, phân phối đặc trưng theo lớp \(P(X\mid Y)\) ổn định nhưng prior \(P(Y)\) thay đổi. Khi prior thay đổi, posterior probability \(P(Y\mid X)\) cũng thay đổi. Threshold tối ưu theo chi phí có thể cần điều chỉnh.

Không được mặc định mọi thay đổi prevalence đều là label shift. Nếu quan hệ đặc trưng theo lớp cũng thay đổi, phép hiệu chỉnh prior đơn giản có thể sai.

### 12.3. Cập nhật chính sách khi prevalence thay đổi

- Đo prevalence bằng nhãn thật mới khi có thể.
- Kiểm tra calibration và precision theo thời gian.
- Ước lượng số cảnh báo dự kiến tại threshold hiện tại.
- Chọn lại threshold trên validation đại diện cho prevalence mới.
- Giữ test độc lập cho lần đánh giá cuối của chu kỳ cập nhật.

Không thay threshold chỉ dựa trên tỷ lệ dự đoán dương của mô hình vì tỷ lệ đó không phải prevalence thật.

## 13. Segmentation theo nhóm và theo thời gian

### 13.1. Đánh giá theo nhóm

Một threshold toàn cục có thể tạo precision, recall và alert rate khác nhau giữa:
- Khu vực.
- Nhóm sản phẩm.
- Loại thiết bị.
- Kênh giao dịch.
- Nhóm khách hàng hoặc phân khúc nghiệp vụ.

Cần báo cáo confusion matrix và metric theo nhóm quan trọng để phát hiện nơi mô hình bỏ sót hoặc cảnh báo quá mức.

### 13.2. Threshold riêng theo nhóm

Threshold riêng có thể hữu ích khi chi phí, prevalence hoặc quy trình xử lý thực sự khác nhau. Nhưng đây là một quyết định chính sách có hệ quả công bằng và pháp lý. Cần:
- Có lý do nghiệp vụ hợp lệ.
- Kiểm tra fairness và quy định áp dụng.
- Có đủ dữ liệu cho từng nhóm.
- Ghi rõ người phê duyệt và cách giám sát.
- Không dùng thuộc tính nhạy cảm tùy tiện để tạo ngưỡng khác biệt.

Nếu không có cơ sở cho threshold riêng, dùng một threshold chung và theo dõi metric theo nhóm.

### 13.3. Segmentation theo thời gian

Tỷ lệ lớp, lưu lượng và năng lực xử lý có thể khác theo giờ, ngày trong tuần hoặc mùa vụ. Báo cáo metric theo các khoảng thời gian giúp phát hiện threshold chỉ tốt ở một giai đoạn.

Nếu chọn threshold theo ca hoặc theo ngày, phải mô phỏng đúng quy tắc vận hành trên validation. Không điều chỉnh ngưỡng bằng cách nhìn nhãn của chính khoảng thời gian đang được đánh giá.

### 13.4. Tránh leakage theo thực thể

Nếu một khách hàng hoặc thiết bị xuất hiện trong nhiều partition, dữ liệu gần trùng lặp có thể làm validation quá dễ. Khi mục tiêu là tổng quát hóa sang khách hàng mới, cần group split theo entity. Khi mục tiêu là dự đoán tương lai, cần temporal split.

## 14. Độ bất định và độ ổn định của threshold

### 14.1. Threshold tối ưu có thể không ổn định

Trên validation nhỏ, chỉ một vài mẫu thay đổi nhãn cũng có thể làm threshold có cost thấp nhất dịch chuyển mạnh. Điều này thường xảy ra khi:
- Lớp dương hiếm.
- Nhiều score tập trung gần ngưỡng.
- Chi phí FP/FN chênh lệch lớn.
- Validation không đại diện cho production.
- Có nhiều threshold cho kết quả gần như ngang nhau.

### 14.2. Bootstrap và cross-validation

Có thể bootstrap validation theo mẫu hoặc theo nhóm phù hợp, lặp lại việc chọn threshold để quan sát phân phối ngưỡng. Nếu dữ liệu có phụ thuộc theo người dùng hoặc thời gian, bootstrap ngẫu nhiên từng dòng có thể đánh giá thấp độ bất định; nên bootstrap theo group hoặc block thời gian.

Báo cáo:
- Median threshold.
- Khoảng percentile, ví dụ 10–90%.
- Phân phối expected cost.
- Tỷ lệ lần chọn threshold vi phạm capacity.
- Số mẫu dương trong từng lần lấy mẫu.

### 14.3. Chọn vùng ổn định thay vì một điểm sắc nhọn

Nếu một vùng threshold rộng tạo cost gần như nhau, có thể chọn threshold nằm trong vùng ổn định và dễ vận hành. Nếu một threshold duy nhất có vẻ tốt vượt trội nhưng các ngưỡng lân cận kém hẳn, hãy kiểm tra số lượng mẫu và độ bất định trước khi tin kết quả.

### 14.4. Khoảng tin cậy cho metric

Precision và recall là ước lượng từ mẫu, không phải hằng số chắc chắn. Với số TP nhỏ, precision có thể dao động mạnh. Cần báo cáo số lượng hỗ trợ (support), khoảng tin cậy hoặc kết quả qua nhiều fold, đặc biệt khi quyết định có hậu quả lớn.

## 15. Cost-sensitive alternatives và class weights

### 15.1. Điều chỉnh threshold sau huấn luyện

Nếu mô hình có ranking đủ tốt, thay threshold trên validation thường là cách đơn giản để phản ánh chi phí bất đối xứng mà không phải huấn luyện lại.

Ưu điểm:
- Dễ giải thích và triển khai.
- Không cần thay đổi tham số mô hình.
- Có thể áp dụng nhiều chính sách cho cùng score nếu governance cho phép.

Giới hạn:
- Không sửa ranking kém.
- Threshold phụ thuộc calibration, prevalence và chi phí.
- Không tự giải quyết giới hạn năng lực nếu chính sách không đưa capacity vào.

### 15.2. Class weights

Có thể tăng trọng số lớp quan trọng trong loss huấn luyện, ví dụ class_weight hoặc sample_weight. Điều này khiến lỗi của lớp được tăng trọng số ảnh hưởng mạnh hơn đến quá trình fit.

Class weights thay đổi mô hình và có thể thay đổi cả ranking lẫn calibration. Nó không tương đương với việc hạ threshold sau fit. Sau khi dùng class weights, vẫn cần chọn threshold trên validation và kiểm tra xác suất.

### 15.3. Resampling

Oversampling lớp thiểu số hoặc undersampling lớp đa số có thể giúp mô hình học tín hiệu lớp hiếm. Tuy nhiên, resampling làm thay đổi phân phối huấn luyện hiệu dụng. Nếu cần xác suất cho prevalence production, phải kiểm tra calibration trên dữ liệu đại diện.

Resampling chỉ thực hiện bên trong training fold, không áp dụng trước khi chia train/validation/test.

### 15.4. Cost-sensitive loss và quyết định nhiều tầng

Có thể dùng custom loss, sample weights theo mức thiệt hại hoặc chính sách nhiều tầng:
- Score thấp: tự động chấp nhận.
- Score trung bình: chuyển nhân viên xem xét.
- Score cao: chặn hoặc xử lý ưu tiên.

Quy trình nhiều tầng có thể phản ánh thực tế tốt hơn một threshold nhị phân, nhưng cần đo chi phí và năng lực từng tầng.

## 16. Thực hành scikit-learn: Pipeline và threshold sweep

Ví dụ dưới dùng phân loại nhị phân trên đặc trưng số. Giả định X và y đã được kiểm tra schema, nhãn và dữ liệu trùng lặp. Các biến dữ liệu được chia thành development và test ngay từ đầu.

### 16.1. Chia train, validation và test

```python
import numpy as np

from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=42,
)

X_train, X_valid, y_train, y_valid = train_test_split(
    X_dev,
    y_dev,
    test_size=0.25,
    stratify=y_dev,
    random_state=43,
)

model = Pipeline([
    ("scale", StandardScaler()),
    ("classifier", LogisticRegression(
        C=1.0,
        max_iter=2000,
        class_weight=None,
        random_state=42,
    )),
])

model.fit(X_train, y_train)
```

Pipeline bảo đảm scaler chỉ fit trên X_train. Với dữ liệu theo thời gian, thay train_test_split ngẫu nhiên bằng temporal split. Với nhiều dòng của cùng một khách hàng/thiết bị, dùng group split nếu mục tiêu là tổng quát hóa sang entity mới.

### 16.2. Lấy đúng cột xác suất lớp dương

```python
positive_label = 1
negative_label = 0

classes = model.named_steps["classifier"].classes_
positive_index = np.flatnonzero(classes == positive_label)

if len(positive_index) != 1:
    raise ValueError("Positive label is missing or ambiguous.")

positive_index = int(positive_index[0])
p_valid = model.predict_proba(X_valid)[:, positive_index]
```

Không giả định lớp dương luôn nằm ở cột 1. Nếu nhãn dương là chuỗi, đặt positive_label bằng chính chuỗi đó và dùng nhãn còn lại làm negative_label.

### 16.3. Hàm quét threshold theo chi phí và capacity

```python
from sklearn.metrics import confusion_matrix

def sweep_thresholds(
    y_true,
    p_positive,
    thresholds,
    negative_label,
    positive_label,
    cost_fp,
    cost_fn,
    max_alerts=None,
    min_precision=None,
    min_recall=None,
    beta=1.0,
):
    records = []

    for threshold in thresholds:
        y_pred = np.where(
            p_positive >= threshold,
            positive_label,
            negative_label,
        )

        tn, fp, fn, tp = confusion_matrix(
            y_true,
            y_pred,
            labels=[negative_label, positive_label],
        ).ravel()

        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0

        if precision + recall == 0:
            f_beta = 0.0
        else:
            f_beta = (
                (1 + beta ** 2) * precision * recall
                / (beta ** 2 * precision + recall)
            )

        alerts = tp + fp
        total_cost = cost_fp * fp + cost_fn * fn
        expected_cost = total_cost / len(y_true)

        feasible = True
        if max_alerts is not None and alerts > max_alerts:
            feasible = False
        if min_precision is not None and precision < min_precision:
            feasible = False
        if min_recall is not None and recall < min_recall:
            feasible = False

        records.append({
            "threshold": float(threshold),
            "tn": int(tn),
            "fp": int(fp),
            "fn": int(fn),
            "tp": int(tp),
            "precision": precision,
            "recall": recall,
            "f_beta": f_beta,
            "alerts": int(alerts),
            "total_cost": float(total_cost),
            "expected_cost": float(expected_cost),
            "feasible": feasible,
        })

    feasible_records = [row for row in records if row["feasible"]]
    if not feasible_records:
        raise ValueError("No threshold satisfies the operational constraints.")

    best = min(feasible_records, key=lambda row: row["expected_cost"])
    return records, best
```

Hàm trả về toàn bộ bảng để kiểm tra trade-off và một threshold tốt nhất trong tập khả thi. Nếu không có ngưỡng nào thỏa ràng buộc, cần xem lại mô hình hoặc năng lực xử lý; không tự động bỏ qua giới hạn.

### 16.4. Chọn threshold chỉ trên validation

```python
threshold_grid = np.linspace(0.01, 0.99, 99)

records, best = sweep_thresholds(
    y_true=y_valid,
    p_positive=p_valid,
    thresholds=threshold_grid,
    negative_label=negative_label,
    positive_label=positive_label,
    cost_fp=10,
    cost_fn=100,
    max_alerts=120,
    min_precision=None,
    min_recall=0.70,
    beta=2.0,
)

selected_threshold = best["threshold"]
print("Selected threshold:", selected_threshold)
print("Validation decision:", best)
```

Các chi phí và giới hạn trong ví dụ là giả định. Trong dự án thực, xác định chúng với nghiệp vụ trước khi xem kết quả. Nếu threshold được chọn sau khi thử nhiều cấu hình model, cần dùng nested CV hoặc một validation threshold riêng để giảm overfit lựa chọn.

### 16.5. Đánh giá test cuối cùng một lần

```python
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    precision_score,
    recall_score,
    fbeta_score,
)

p_test = model.predict_proba(X_test)[:, positive_index]
y_test_pred = np.where(
    p_test >= selected_threshold,
    positive_label,
    negative_label,
)

test_cm = confusion_matrix(
    y_test,
    y_test_pred,
    labels=[negative_label, positive_label],
)

test_precision = precision_score(
    y_test, y_test_pred, pos_label=positive_label, zero_division=0
)
test_recall = recall_score(
    y_test, y_test_pred, pos_label=positive_label, zero_division=0
)
test_f2 = fbeta_score(
    y_test, y_test_pred, beta=2,
    pos_label=positive_label, zero_division=0
)

tn, fp, fn, tp = test_cm.ravel()
test_cost = 10 * fp + 100 * fn

print("Confusion matrix:\n", test_cm)
print("Precision:", test_precision)
print("Recall:", test_recall)
print("F2:", test_f2)
print("Total business cost:", test_cost)
print(classification_report(y_test, y_test_pred, zero_division=0))
```

Sau khi xem test, không quay lại thay threshold rồi báo cáo lại cùng test như thể đó là đánh giá độc lập. Nếu kết quả test không đạt, quay lại quy trình phát triển, tạo một test set mới hoặc dùng quy trình đánh giá lồng nhau phù hợp.

## 17. Worked example: chi phí sai sót và giới hạn cảnh báo

Giả sử validation có 1.000 hồ sơ:
- 50 hồ sơ thuộc lớp dương.
- 950 hồ sơ thuộc lớp âm.
- Chi phí một false negative là 100 đơn vị.
- Chi phí một false positive là 10 đơn vị.
- Đội vận hành xử lý tối đa 120 cảnh báo trong kỳ.

Các số dưới đây là **dữ liệu giả lập để minh họa**, không phải kết quả quan sát thực tế:

| Threshold | TP | FP | FN | TN | Alerts | Precision | Recall | Total cost |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0,50 | 30 | 20 | 20 | 930 | 50 | 60,0% | 60,0% | 2.200 |
| 0,20 | 40 | 60 | 10 | 890 | 100 | 40,0% | 80,0% | 1.600 |
| 0,10 | 45 | 90 | 5 | 860 | 135 | 33,3% | 90,0% | 1.400 |
| 0,05 | 48 | 180 | 2 | 770 | 228 | 21,1% | 96,0% | 2.000 |

Tổng cost được tính bằng:

\[
Cost=10\cdot FP+100\cdot FN.
\]

Ví dụ threshold 0,20:

\[
Cost=10\cdot60+100\cdot10=1.600.
\]

Nếu chỉ tối thiểu hóa chi phí trong bốn lựa chọn, threshold 0,10 tốt nhất với cost 1.400. Nhưng ngưỡng này tạo 135 cảnh báo, vượt năng lực 120. Trong tập ngưỡng khả thi, threshold 0,20 có cost thấp nhất và chỉ tạo 100 cảnh báo.

So sánh threshold 0,50 và 0,20:
- Recall tăng từ 60% lên 80%.
- Precision giảm từ 60% xuống 40%.
- Số cảnh báo tăng từ 50 lên 100.
- Tổng chi phí giảm từ 2.200 xuống 1.600.

Ví dụ cho thấy không thể chọn threshold chỉ dựa trên precision, recall hoặc cost riêng lẻ. Cần tối ưu chi phí trong các ràng buộc thật của hệ thống. Nếu năng lực xử lý tăng lên 150 cảnh báo, threshold 0,10 có thể trở thành lựa chọn tốt hơn theo cùng giả định chi phí.

## 18. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng threshold 0,5 theo thói quen | Không phản ánh chi phí và capacity | Chọn trên validation theo chính sách |
| Nhầm threshold với tham số mô hình | Tưởng đổi threshold làm mô hình học tốt hơn | Phân biệt scoring và decision stage |
| Lấy nhầm cột predict_proba | Tối ưu ngưỡng cho lớp âm | Tra cứu cột bằng classes_ và positive label |
| Không kiểm tra chiều score | Threshold đảo ngược quyết định | Kiểm tra score trên mẫu đã biết nhãn |
| Chọn threshold bằng test | Test bị biến thành validation | Khóa threshold trước khi mở test |
| Chỉ tối ưu F1 | Bỏ qua chi phí hoặc giới hạn cảnh báo | Tính expected cost và constraints |
| Dùng ROC AUC làm threshold | AUC không chỉ ra điểm vận hành | Quét threshold và tính confusion matrix |
| Bỏ qua prevalence | Precision production khác validation | Dùng validation đại diện và theo dõi prior |
| Coi predict_proba luôn calibrated | Threshold xác suất có thể sai ý nghĩa | Kiểm tra reliability và calibration |
| Dùng class_weight thay cho threshold mà không đánh giá lại | Ranking/calibration thay đổi ngoài dự kiến | Chọn threshold lại trên validation |
| Chọn ngưỡng từ quá ít mẫu dương | Threshold không ổn định | Báo support, khoảng tin cậy và nhiều fold |
| Chỉ xem metric tổng | Nhóm quan trọng bị bỏ sót | Báo cáo theo nhóm và thời gian |
| Ép đủ alert quota | Tạo cảnh báo dù score thấp | Cho phép ít hơn K khi không có mẫu phù hợp |
| Refit sau khi chọn threshold mà giữ nguyên ngưỡng | Score distribution có thể đổi | Recalibrate hoặc chọn threshold cho model cuối |
| Không ghi version threshold | Không tái lập được quyết định | Version model, threshold, chi phí và validation |

## 19. Bài tập thực hành

### Bài tập 1 — Threshold và tham số mô hình

Một logistic regression đã fit xong. Nhóm vận hành đổi threshold từ 0,50 xuống 0,25.

1. Trọng số của logistic regression có thay đổi không?
2. Những thành phần nào của confusion matrix có thể thay đổi?
3. Ranking của mẫu có thay đổi không?

### Bài tập 2 — Score orientation

Estimator có classes_ = ["normal", "fraud"] và predict_proba trả hai cột.

1. Cột nào là xác suất fraud?
2. Vì sao không nên mặc định cột 1 luôn là lớp dương nếu chưa kiểm tra classes_?
3. Với decision_function nhị phân của scikit-learn, cần kiểm tra điều gì trước khi dùng score?

### Bài tập 3 — Tính metric

Một validation set có TP=36, FP=24, FN=14, TN=926.

1. Tính precision.
2. Tính recall.
3. Tính specificity.
4. Tính F1.
5. Có bao nhiêu cảnh báo?

### Bài tập 4 — Tính chi phí

Với TP=36, FP=24, FN=14, TN=926, chi phí FP là 5 đơn vị và chi phí FN là 50 đơn vị.

1. Tính total cost.
2. Tính expected cost trên mỗi mẫu.
3. Nếu giảm threshold làm FN giảm 4 nhưng FP tăng 20, chi phí thay đổi bao nhiêu?

### Bài tập 5 — Ràng buộc năng lực

Một nhóm chỉ xử lý tối đa 80 cảnh báo/ngày. Threshold A tạo 65 cảnh báo với cost 2.100; threshold B tạo 95 cảnh báo với cost 1.700; threshold C tạo 78 cảnh báo với cost 1.850.

1. Threshold nào khả thi?
2. Trong các ngưỡng khả thi, ngưỡng nào có cost thấp nhất?
3. Vì sao không chọn B chỉ vì cost thấp nhất?

### Bài tập 6 — Validation và test

Một nhóm thử 30 threshold trên test rồi chọn threshold có F1 cao nhất.

1. Vì sao kết quả test không còn độc lập?
2. Nên dùng tập nào để chọn threshold?
3. Khi nào cần nested CV?

### Bài tập 7 — Calibration và prior

Mô hình được hiệu chuẩn trên tập có prevalence 10%. Khi triển khai, prevalence giảm còn 2%, nhưng ranking gần như không đổi.

1. Precision có thể thay đổi theo hướng nào?
2. Vì sao threshold xác suất cũ có thể không còn tối ưu?
3. Cần thu thập dữ liệu nào để đánh giá lại?

## 20. Đáp án tự đối chiếu

**Bài 1:** Trọng số mô hình không thay đổi vì threshold là quy tắc hậu xử lý. TP, FP, FN và TN có thể thay đổi do nhiều mẫu được chuyển từ dự đoán âm sang dương. Ranking giữ nguyên nếu score không đổi.

**Bài 2:** Cột có vị trí mà classes_ bằng "fraud" là xác suất fraud, ở ví dụ này là cột thứ hai. Không nên giả định thứ tự lớp vì estimator sắp theo classes_. Với decision_function, xác minh chiều score và lớp mà score dương hướng tới.

**Bài 3:** Precision = 36/(36+24) = 60%. Recall = 36/(36+14) = 72%. Specificity = 926/(926+24) ≈ 97,47%. F1 = 2×0,60×0,72/(0,60+0,72) ≈ 65,45%. Số cảnh báo = TP+FP = 60.

**Bài 4:** Total cost = 5×24 + 50×14 = 820 đơn vị. Expected cost = 820/1000 = 0,82 đơn vị mỗi mẫu. Nếu FN giảm 4, tiết kiệm 4×50 = 200; nếu FP tăng 20, chi phí tăng 20×5 = 100. Tổng cost giảm 100 đơn vị.

**Bài 5:** A và C khả thi vì không vượt 80 cảnh báo. C có cost 1.850 thấp hơn A 2.100 nên chọn C nếu không có ràng buộc phụ khác. B không khả thi dù cost thấp nhất vì vượt năng lực xử lý.

**Bài 6:** Test đã được dùng để chọn threshold nên kết quả phản ánh cả quá trình lựa chọn, không còn là đánh giá độc lập. Chọn threshold trên validation hoặc inner folds. Nested CV phù hợp khi cần ước lượng không thiên lệch toàn bộ quy trình lựa chọn hyperparameter và threshold, đặc biệt khi dữ liệu hạn chế và thử nhiều cấu hình.

**Bài 7:** Khi prevalence giảm, precision thường giảm nếu TPR và FPR không đổi, vì số mẫu âm tăng tương đối so với số mẫu dương. Posterior probability và expected cost theo xác suất có thể thay đổi theo prior. Cần nhãn thật mới đại diện cho production để ước lượng prevalence, calibration và precision/recall tại các threshold.

## 21. Ghi nhớ

Lựa chọn threshold là bài toán quyết định dựa trên score của mô hình, chi phí sai sót và giới hạn vận hành:

1. **Threshold khác tham số:** đổi threshold thay đổi quyết định, không thay đổi trọng số đã học.
2. **Xác định lớp dương:** kiểm tra classes_, cột xác suất và chiều decision score.
3. **Confusion matrix:** theo dõi TP, FP, FN và TN ở từng threshold.
4. **Metric:** precision, recall, specificity và F-beta phản ánh các khía cạnh khác nhau.
5. **Expected cost:** quy đổi FP/FN về cùng đơn vị và tối thiểu hóa chi phí trong tập ngưỡng khả thi.
6. **Alert capacity:** đưa giới hạn số cảnh báo vào điều kiện chọn threshold.
7. **ROC/PR:** dùng để hiểu trade-off và ranking; AUC không tự chọn threshold.
8. **Validation only:** chọn threshold trên validation, giữ test kín đến lần đánh giá cuối.
9. **Calibration và prior:** xác suất cần được kiểm tra trên phân phối đại diện; prevalence thay đổi có thể làm threshold cũ không còn tối ưu.
10. **Segmentation và uncertainty:** kiểm tra theo nhóm/thời gian, support và độ ổn định của threshold.
11. **Cost-sensitive training:** class weights và resampling có thể hỗ trợ học lớp quan trọng nhưng cần đánh giá lại calibration và threshold.
12. **Governance:** lưu model version, threshold, chi phí, constraints và kết quả validation để tái lập quyết định.

Threshold tốt là ngưỡng đáp ứng mục tiêu và giới hạn đã thống nhất trên dữ liệu validation đại diện. Hãy khóa chính sách trước khi đánh giá test, theo dõi hiệu quả sau triển khai và chỉ điều chỉnh bằng một chu kỳ đánh giá mới có dữ liệu nhãn phù hợp.

