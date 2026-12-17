# Chọn metric phù hợp với mục tiêu sử dụng và chi phí sai sót

Trong module **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Một mô hình có loss thấp hoặc accuracy cao chưa chắc đáp ứng yêu cầu sử dụng. **Metric đánh giá phải phản ánh loại quyết định mà hệ thống đưa ra và chi phí của từng sai lầm.**

Một hệ thống cảnh báo lỗi máy có thể đạt 99% accuracy chỉ vì 99% thời điểm máy hoạt động bình thường, nhưng bỏ sót hầu hết sự cố. Một mô hình phân loại ảnh y tế có thể đạt recall cao bằng cách cảnh báo gần như mọi ảnh, nhưng tạo quá nhiều cảnh báo giả. Một mô hình dự đoán xác suất có thể xếp hạng ca nguy cơ rất tốt nhưng xác suất 0.8 lại chỉ xảy ra đúng khoảng 0.5 số lần. Ba vấn đề này liên quan đến ba khía cạnh khác nhau: **phân loại đúng/sai tại một ngưỡng**, **khả năng phân biệt/xếp hạng**, và **độ hiệu chỉnh xác suất (calibration)**.

Bài học thuộc chương **Đánh giá mô hình** trình bày cách đọc confusion matrix, lựa chọn precision/recall/F-score, ROC và PR, đặt threshold theo chi phí, đánh giá calibration và định lượng độ bất định. Ta cũng thực hành bằng Python/PyTorch để tính metric trên dữ liệu validation/test, tránh chọn ngưỡng trên test và diễn giải kết quả đúng phạm vi.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt metric, loss huấn luyện, threshold và quyết định cuối cùng của hệ thống.
2. Xây dựng confusion matrix và tính accuracy, precision, recall, specificity, F1, F-beta và balanced accuracy.
3. Giải thích tại sao accuracy có thể gây hiểu nhầm khi dữ liệu mất cân bằng hoặc chi phí sai lầm bất đối xứng.
4. Đọc ROC curve, ROC-AUC, precision–recall curve và average precision; hiểu ưu/nhược điểm khi lớp positive hiếm.
5. Chọn threshold dựa trên validation, yêu cầu vận hành hoặc chi phí false positive/false negative.
6. Đánh giá bài toán đa lớp và đa nhãn bằng macro, micro, weighted và per-class metrics.
7. Phân biệt khả năng phân biệt (discrimination/ranking) với độ hiệu chỉnh xác suất (calibration).
8. Tính Brier score, log loss, reliability diagram và Expected Calibration Error (ECE), đồng thời hiểu giới hạn của từng thước đo.
9. Thiết kế calibration/threshold selection không rò rỉ test; đánh giá mô hình theo nhóm, thời gian và đơn vị độc lập.
10. Báo cáo effect size, confidence interval và độ biến thiên để kết luận có cơ sở về hiệu năng mô hình.

## 2. Loss, metric, threshold và quyết định là bốn khái niệm khác nhau

Với đầu vào `x`, mô hình tạo đầu ra `f_\theta(x)`. Trong phân loại nhị phân, đầu ra thường là logit `z`; xác suất lớp positive là `p=\sigma(z)`. Bốn thành phần có vai trò riêng:

| Thành phần | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Loss huấn luyện | Tín hiệu nào được dùng để cập nhật tham số? | BCEWithLogitsLoss, CrossEntropyLoss |
| Metric đánh giá | Dự đoán tốt đến đâu theo tiêu chí nào? | F1, ROC-AUC, PR-AUC, Brier |
| Threshold | Khi nào xác suất/điểm được chuyển thành nhãn? | Dự đoán positive nếu `p\ge0.35` |
| Quy tắc quyết định | Hành động nào được chọn và chi phí ra sao? | Gửi cảnh báo, từ chối giao dịch, chuyển chuyên gia |

Một mô hình có thể được huấn luyện bằng cross-entropy nhưng được đánh giá bằng macro-F1, PR-AUC và calibration. Đây là điều bình thường: loss cần khả vi và cung cấp gradient, còn metric phải phù hợp mục tiêu sử dụng. **Không mặc định metric được tối ưu trực tiếp chỉ vì nó được báo cáo sau huấn luyện.**

### 2.1. Xác định positive class và đơn vị đánh giá

Trước khi tính metric, cần xác định:

- **Positive class:** lớp nào được xem là sự kiện cần phát hiện? Ví dụ lỗi máy, bệnh, gian lận hoặc sự kiện hiếm.
- **Đơn vị dự đoán:** ảnh, bệnh nhân, clip, phiên âm thanh, câu, tài liệu, cửa sổ thời gian, thiết bị, nút hay đồ thị.
- **Đơn vị quyết định:** một cảnh báo mỗi frame, mỗi clip, mỗi bệnh nhân hay mỗi ngày?
- **Population triển khai:** dữ liệu tương lai, người dùng mới, thiết bị mới, bệnh viện mới hay cùng nguồn dữ liệu?

Nếu mô hình dự đoán trên từng frame nhưng hệ thống chỉ gửi một cảnh báo cho cả clip, metric ở mức frame không nhất thiết phản ánh chi phí thực tế ở mức clip. Phải định nghĩa đúng đơn vị trước khi tổng hợp.

## 3. Confusion matrix cho phân loại nhị phân

Giả sử lớp 1 là positive, lớp 0 là negative. Sau khi chọn threshold `t`, ta có:

- **TP (True Positive):** thực tế positive và dự đoán positive.
- **FP (False Positive):** thực tế negative nhưng dự đoán positive.
- **TN (True Negative):** thực tế negative và dự đoán negative.
- **FN (False Negative):** thực tế positive nhưng dự đoán negative.

Confusion matrix theo quy ước **hàng là nhãn thật, cột là nhãn dự đoán**:

| Nhãn thật / Dự đoán | Positive (1) | Negative (0) |
|---|---:|---:|
| **Positive (1)** | TP | FN |
| **Negative (0)** | FP | TN |

Với thư viện scikit-learn, khi gọi `confusion_matrix(y_true, y_pred, labels=[0,1])`, ma trận có dạng:

\[
\begin{bmatrix}
TN&FP\\
FN&TP
\end{bmatrix}.
\]

Cần ghi rõ thứ tự nhãn vì một số bảng/biểu đồ dùng quy ước trục khác. Không đọc nhầm FP thành FN; hai lỗi này có thể có chi phí rất khác.

### 3.1. Ví dụ số liệu

Một tập đánh giá có 1.000 trường hợp, gồm 100 positive và 900 negative. Mô hình tạo kết quả:

| Nhãn thật / Dự đoán | Dự đoán positive | Dự đoán negative | Tổng |
|---|---:|---:|---:|
| Positive | TP = 80 | FN = 20 | 100 |
| Negative | FP = 90 | TN = 810 | 900 |
| Tổng | 170 | 830 | 1.000 |

Mô hình phát hiện được 80/100 positive nhưng đồng thời tạo 90 cảnh báo giả. Từ một confusion matrix, ta có thể tính nhiều metric; mỗi metric nhấn mạnh một khía cạnh khác nhau.

## 4. Các metric cơ bản và cách diễn giải

### 4.1. Accuracy

\[
\mathrm{Accuracy}=\frac{TP+TN}{TP+FP+TN+FN}.
\]

Accuracy là tỷ lệ dự đoán đúng trên toàn bộ mẫu. Trong ví dụ:

\[
\frac{80+810}{1000}=0.89=89\%.
\]

Accuracy dễ hiểu khi lớp tương đối cân bằng và chi phí lỗi gần tương đương. Khi lớp positive rất hiếm, mô hình đoán toàn bộ negative vẫn có thể có accuracy cao.

### 4.2. Precision và recall

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}.
\]

Trong ví dụ:

\[
\mathrm{Precision}=\frac{80}{80+90}\approx47.06\%,
\]

\[
\mathrm{Recall}=\frac{80}{80+20}=80\%.
\]

- **Precision** trả lời: trong các trường hợp mô hình cảnh báo positive, bao nhiêu phần trăm thực sự positive?
- **Recall** (còn gọi sensitivity/true positive rate) trả lời: trong các positive thật, mô hình phát hiện được bao nhiêu?

Precision thấp có thể gây nhiều cảnh báo giả và tốn nguồn lực xác minh. Recall thấp có thể bỏ sót sự cố, bệnh hoặc giao dịch gian lận.

### 4.3. Specificity, FPR và FNR

\[
\mathrm{Specificity}=\frac{TN}{TN+FP},
\]

\[
\mathrm{FPR}=\frac{FP}{FP+TN}=1-\mathrm{Specificity},
\]

\[
\mathrm{FNR}=\frac{FN}{FN+TP}=1-\mathrm{Recall}.
\]

Trong ví dụ, specificity `=810/900=90\%`, FPR `=10\%` và FNR `=20\%`.

- **FPR** là tỷ lệ negative thật bị báo nhầm positive.
- **FNR** là tỷ lệ positive thật bị bỏ sót.
- Specificity hữu ích khi muốn kiểm soát tỷ lệ cảnh báo giả trên nhóm negative.

### 4.4. F1 và F-beta

F1 là trung bình điều hòa của precision và recall:

\[
F_1=\frac{2PR}{P+R}
=\frac{2TP}{2TP+FP+FN}.
\]

Trong ví dụ:

\[
F_1=\frac{160}{160+90+20}
\approx0.5926.
\]

F1 cân bằng precision và recall theo cách trung bình điều hòa; nó **không** xét TN trực tiếp và không biểu diễn chi phí tiền tệ/vận hành. Nếu cả precision và recall đều thấp, F1 sẽ thấp; nếu một đại lượng gần 0, F1 bị kéo xuống mạnh.

F-beta tổng quát:

\[
F_\beta=(1+\beta^2)
\frac{PR}{\beta^2P+R}.
\]

- `\beta>1` đặt trọng số tương đối lớn hơn cho recall.
- `0<\beta<1` đặt trọng số tương đối lớn hơn cho precision.
- `\beta=1` chính là F1.

Không chọn beta chỉ theo thói quen; cần nêu lý do gắn với chi phí sai lầm. F-beta vẫn là metric tổng hợp, không thay thế việc báo precision và recall riêng.

### 4.5. Balanced accuracy và negative predictive value

Với phân loại nhị phân:

\[
\mathrm{BalancedAccuracy}
=\frac{\mathrm{Recall}+\mathrm{Specificity}}2.
\]

Balanced accuracy lấy trung bình recall của hai lớp, giúp tránh việc lớp đông chi phối hoàn toàn accuracy. Với đa lớp, balanced accuracy thường là trung bình recall theo lớp.

Negative predictive value:

\[
\mathrm{NPV}=\frac{TN}{TN+FN}.
\]

NPV trả lời trong số các trường hợp mô hình dự đoán negative, bao nhiêu phần trăm thực sự negative. Cả NPV và precision đều phụ thuộc prevalence của lớp trong tập đánh giá.

### 4.6. Matthews correlation coefficient (MCC)

\[
\mathrm{MCC}=
\frac{TP\cdot TN-FP\cdot FN}
{\sqrt{(TP+FP)(TP+FN)(TN+FP)(TN+FN)}}.
\]

MCC thường nằm trong `[-1,1]`: 1 là dự đoán hoàn hảo, 0 gần với không có tương quan, -1 là dự đoán ngược hoàn toàn. Nếu mẫu số bằng 0, cần công bố quy ước phần mềm sử dụng. MCC hữu ích khi lớp mất cân bằng vì nó xem xét cả hai lớp, nhưng vẫn cần báo confusion matrix và metric theo lớp để diễn giải.

### 4.7. Bảng tóm tắt câu hỏi của từng metric

| Metric | Câu hỏi chính | Dùng khi |
|---|---|---|
| Accuracy | Bao nhiêu mẫu được phân loại đúng? | Lớp/chi phí tương đối cân bằng |
| Precision | Cảnh báo positive đáng tin đến đâu? | Cảnh báo giả tốn kém |
| Recall | Phát hiện được bao nhiêu positive? | Bỏ sót tốn kém |
| Specificity | Loại negative đúng đến đâu? | Muốn kiểm soát báo nhầm |
| F1/F-beta | Trade-off precision–recall ra sao? | Cần một metric tổng hợp cho positive |
| Balanced accuracy | Recall hai lớp cân bằng ra sao? | Dữ liệu lệch lớp |
| MCC | Mức tương quan giữa nhãn thật và dự đoán? | Cần metric tổng hợp sử dụng cả bốn ô |
| NPV | Dự đoán negative đáng tin đến đâu? | Quyết định loại trừ/không cảnh báo |

Nếu mẫu số của precision, recall hoặc specificity bằng 0, metric không xác định theo công thức. Phần mềm có thể trả 0, 1 hoặc cảnh báo tùy cấu hình; báo cáo phải ghi rõ quy ước, không che giấu trường hợp không có positive hoặc không có dự đoán positive.

## 5. Threshold làm thay đổi confusion matrix

Mô hình phân loại nhị phân thường xuất xác suất `p_i=P(Y_i=1\mid x_i)`. Ta biến xác suất thành nhãn dự đoán:

\[
\hat y_i(t)=
\begin{cases}
1,&p_i\ge t,\\
0,&p_i<t.
\end{cases}
\]

Khi hạ threshold `t`, nhiều mẫu hơn được gán positive. Thông thường recall tăng và precision có thể giảm; khi nâng threshold, số cảnh báo giảm và recall có thể giảm. Đây là xu hướng thường thấy, nhưng độ thay đổi cụ thể phụ thuộc phân bố xác suất.

**Threshold 0.5 không phải chân lý phổ quát.** Nó là quy tắc mặc định thường phù hợp khi xác suất đã được hiệu chỉnh và chi phí FP/FN bằng nhau trong một quyết định nhị phân đơn giản. Trong nhiều hệ thống, chi phí bỏ sót cao hơn nhiều chi phí cảnh báo giả hoặc ngược lại.

### 5.1. Threshold không làm thay đổi thứ hạng score

Nếu giữ nguyên điểm dự đoán, thay threshold chỉ thay cách cắt score thành nhãn. Nó làm confusion matrix, precision, recall, F1, specificity và accuracy thay đổi; nhưng **ROC-AUC và average precision (AP)** được tính trên toàn bộ thứ hạng score, không phụ thuộc một threshold đơn lẻ.

Nếu mô hình chỉ cung cấp nhãn 0/1 mà không có score liên tục, khả năng phân tích ROC/PR bị hạn chế; đường cong chỉ có rất ít điểm. Vì vậy nên lưu logits hoặc xác suất trước threshold.

## 6. ROC curve và ROC-AUC

### 6.1. Định nghĩa ROC

ROC (Receiver Operating Characteristic) biểu diễn:

\[
\mathrm{TPR}(t)=\frac{TP(t)}{TP(t)+FN(t)}
\]

theo trục tung và:

\[
\mathrm{FPR}(t)=\frac{FP(t)}{FP(t)+TN(t)}
\]

theo trục hoành khi thay đổi threshold `t`. Mỗi threshold tạo ra một điểm trên đường ROC.

Một mô hình lý tưởng có TPR gần 1 trong khi FPR gần 0. Đường chéo từ (0,0) đến (1,1) biểu diễn mức xếp hạng ngẫu nhiên trong trường hợp điển hình. ROC cho thấy trade-off giữa khả năng phát hiện positive và tỷ lệ negative bị báo nhầm.

### 6.2. ROC-AUC

AUC là diện tích dưới đường ROC. Với score liên tục và cách xử lý ties phù hợp, có thể diễn giải:

\[
\mathrm{AUC}
=P(s(X^+)>s(X^-))
+\frac12P(s(X^+)=s(X^-)).
\]

Nói cách khác, AUC là xác suất một positive ngẫu nhiên được xếp điểm cao hơn một negative ngẫu nhiên, với điểm hòa được tính một nửa.

- AUC = 1: thứ hạng phân biệt hoàn hảo.
- AUC gần 0.5: thứ hạng gần ngẫu nhiên.
- AUC dưới 0.5: có thể score đang đảo chiều hoặc mô hình xếp hạng ngược.

ROC-AUC **không** cho biết threshold vận hành nào nên dùng; cũng không trực tiếp cho biết xác suất dự đoán có được hiệu chỉnh hay không.

### 6.3. ROC-AUC có thể che giấu số cảnh báo giả lớn

Khi negative rất đông, FPR nhỏ vẫn có thể tạo nhiều FP tuyệt đối. Ví dụ có 10.000 mẫu, trong đó 100 positive và 9.900 negative. Tại một threshold, TPR = 90% và FPR = 1%:

\[
TP=90,\quad FN=10,\quad FP=99,\quad TN=9801.
\]

Precision khi đó:

\[
\frac{90}{90+99}\approx47.62\%.
\]

FPR chỉ 1% nghe có vẻ thấp, nhưng mô hình vẫn tạo 99 cảnh báo giả, nhiều hơn số positive phát hiện. Đây là lý do cần đọc ROC cùng confusion matrix, PR curve và khối lượng cảnh báo thực tế.

## 7. Precision–Recall curve và Average Precision

### 7.1. PR curve

PR curve biểu diễn precision theo recall khi thay đổi threshold:

\[
P(t)=\frac{TP(t)}{TP(t)+FP(t)},\qquad
R(t)=\frac{TP(t)}{TP(t)+FN(t)}.
\]

Đường cong cho biết khi tăng độ bao phủ positive thì độ tin cậy của các cảnh báo thay đổi ra sao. Với lớp positive hiếm, PR thường giúp thấy rõ trade-off liên quan trực tiếp đến nhóm cần phát hiện.

Precision không được xác định khi mô hình không dự đoán positive; thư viện có thể dùng quy ước riêng cho điểm đầu/cuối của đường cong. Khi diễn giải PR, phải hiểu cách phần mềm xử lý trường hợp không có dự đoán positive.

### 7.2. Average Precision (AP)

Một cách tổng hợp phổ biến là Average Precision:

\[
AP=\sum_n(R_n-R_{n-1})P_n,
\]

với các điểm recall và precision theo thứ tự threshold, theo quy ước nội suy bậc thang của AP. **AP không nhất thiết bằng diện tích hình thang dưới PR curve**; các thư viện và benchmark có thể định nghĩa cách tích phân khác nhau. Khi báo “PR-AUC”, hãy ghi rõ đang dùng AP hay phép tích phân hình thang.

### 7.3. Baseline của PR phụ thuộc prevalence

Nếu mô hình xếp hạng ngẫu nhiên, precision kỳ vọng gần tỷ lệ positive:

\[
\pi=P(Y=1)=\frac{N_+}{N}.
\]

Do đó một AP = 0.20 có ý nghĩa rất khác khi prevalence là 1% so với 30%. Báo cáo PR-AUC/AP phải ghi tỷ lệ positive trong tập đánh giá.

## 8. ROC hay PR khi dữ liệu mất cân bằng?

| Đặc điểm | ROC/ROC-AUC | PR/AP |
|---|---|---|
| Trục | TPR theo FPR | Precision theo Recall |
| Nhấn mạnh | Khả năng phân biệt hai phân phối score | Chất lượng cảnh báo positive |
| Ảnh hưởng prevalence | ROC-AUC ít phụ thuộc prevalence nếu phân phối score theo lớp giữ nguyên | Baseline precision/AP phụ thuộc mạnh prevalence |
| Khi positive hiếm | Có thể trông tốt dù số FP tuyệt đối lớn | Thường bộc lộ rõ trade-off cảnh báo giả |
| Không trả lời trực tiếp | Threshold triển khai, calibration, số cảnh báo | Threshold triển khai, calibration, chi phí tuyệt đối |

Không có quy tắc rằng PR luôn thay thế ROC. Hai đường cong trả lời câu hỏi bổ sung. Nếu cần đánh giá khả năng phân biệt tổng quát, ROC-AUC hữu ích; nếu hệ thống tập trung phát hiện lớp hiếm, PR/AP thường gần với vấn đề vận hành hơn. Trong báo cáo nghiêm túc, có thể trình bày cả hai, kèm confusion matrix ở threshold được chọn.

### 8.1. Ví dụ prevalence làm precision thay đổi

Với TPR = 90% và FPR = 1%, precision phụ thuộc prevalence `\pi`:

\[
\mathrm{Precision}
=\frac{\pi\cdot TPR}
{\pi\cdot TPR+(1-\pi)\cdot FPR}.
\]

- Nếu prevalence = 10%: precision `=0.09/(0.09+0.009)\approx90.91\%`.
- Nếu prevalence = 1%: precision `=0.009/(0.009+0.0099)\approx47.62\%`.
- Nếu prevalence = 0.1%: precision `=0.0009/(0.0009+0.00999)\approx8.26\%`.

Cùng TPR/FPR nhưng prevalence giảm làm precision giảm mạnh. Khi tập đánh giá được lấy mẫu cân bằng nhân tạo, precision đo trên tập đó có thể không đại diện cho môi trường thật.

## 9. Chọn threshold theo chi phí sai sót

### 9.1. Hàm chi phí đơn giản

Giả sử chỉ tính chi phí false positive và false negative:

\[
C(t)=C_{FP}\,FP(t)+C_{FN}\,FN(t),
\]

trong đó `C_{FP}` và `C_{FN}` là chi phí tương ứng. Nếu cần so sánh các tập có kích thước khác nhau, có thể báo chi phí trung bình trên mỗi mẫu hoặc theo ngày/thiết bị/1.000 giao dịch.

Ví dụ: một hệ thống phát hiện sự cố có chi phí bỏ sót `C_{FN}=100` đơn vị và chi phí xác minh cảnh báo giả `C_{FP}=2` đơn vị. Khi đó một FN có chi phí bằng 50 FP. Threshold tối ưu theo chi phí có thể thấp hơn 0.5, nhưng phải tính trên phân phối validation đại diện và kiểm tra giới hạn vận hành.

### 9.2. Ngưỡng Bayes khi xác suất đã hiệu chỉnh

Nếu `p=P(Y=1\mid x)` là xác suất posterior đã hiệu chỉnh theo population triển khai, quyết định positive có chi phí kỳ vọng:

\[
C(+\mid x)=C_{FP}(1-p).
\]

Quyết định negative có chi phí kỳ vọng:

\[
C(-\mid x)=C_{FN}p.
\]

Chọn positive khi:

\[
C_{FP}(1-p)<C_{FN}p
\quad\Longleftrightarrow\quad
\boxed{p>\frac{C_{FP}}{C_{FP}+C_{FN}}}.
\]

Đây là ngưỡng lý thuyết trong mô hình chi phí đơn giản, không có hành động thứ ba, chi phí TP/TN bằng 0 và posterior đúng với môi trường sử dụng. Nếu xác suất chưa calibration, prevalence thay đổi hoặc chi phí phụ thuộc nhóm, công thức không tự động cho ngưỡng tối ưu.

### 9.3. Các tiêu chí chọn threshold thực tế

- Tối đa hóa F1 hoặc F-beta trên validation nếu đó là mục tiêu được định trước.
- Đạt recall tối thiểu, rồi chọn threshold có precision cao nhất trong các ngưỡng đáp ứng.
- Đạt precision tối thiểu, rồi tối đa recall.
- Giới hạn số cảnh báo mỗi giờ/ngày hoặc FPR theo nhóm.
- Tối thiểu hóa chi phí kỳ vọng theo bảng chi phí.
- Chọn threshold theo capacity của đội xác minh (ví dụ chỉ xử lý được 200 cảnh báo/ngày).

**Quy trình đúng:** chọn threshold trên validation hoặc tập calibration/decision riêng; cố định nó; sau đó đánh giá test một lần. Không điều chỉnh threshold dựa trên test F1 rồi báo test F1 đó như đánh giá độc lập.

### 9.4. Threshold theo nhóm

Một threshold chung dễ triển khai và thường giúp quy trình nhất quán. Nhưng nếu prevalence hoặc chất lượng dữ liệu khác biệt mạnh giữa nhóm, precision/recall có thể khác nhau. Threshold riêng theo nhóm có thể cải thiện một số metric nhưng cũng tạo vấn đề về fairness, ổn định và quy định. Trước khi áp dụng, cần định nghĩa nhóm hợp lệ, chi phí, tiêu chí công bằng và kiểm tra dữ liệu đủ lớn; không tối ưu ngưỡng riêng trên những nhóm có vài mẫu.

## 10. Đánh giá phân loại đa lớp

Với `C` lớp loại trừ lẫn nhau, confusion matrix có kích thước `C\times C`. Hàng `i` biểu diễn nhãn thật lớp `i`; cột `j` biểu diễn dự đoán lớp `j`. Đường chéo là số dự đoán đúng; các ô ngoài đường chéo cho biết cặp lớp thường bị nhầm.

### 10.1. One-vs-rest cho từng lớp

Để tính precision/recall của lớp `c`, xem lớp `c` là positive và mọi lớp khác là negative. Ta thu được `TP_c, FP_c, FN_c, TN_c` và các metric theo lớp.

Ví dụ ba lớp: cat, dog, bird. Mô hình có thể đạt recall 95% ở cat, 90% ở dog nhưng chỉ 20% ở bird. Accuracy tổng có thể che giấu lớp bird nếu lớp đó hiếm. Vì vậy nên báo **per-class recall, precision, support** và confusion matrix.

### 10.2. Macro, micro và weighted average

- **Macro average:** tính metric riêng từng lớp rồi lấy trung bình không trọng số. Mỗi lớp có vai trò ngang nhau.
- **Weighted average:** lấy trung bình theo support (số mẫu thật) của từng lớp; lớp đông ảnh hưởng nhiều hơn.
- **Micro average:** cộng TP/FP/FN qua mọi lớp rồi tính metric trên tổng. Với phân loại đa lớp một nhãn, micro-F1 bằng accuracy.

Macro-F1 hữu ích khi muốn chú ý lớp hiếm; weighted-F1 phản ánh trung bình theo tần suất; micro-F1 cho kết quả tổng thể bị lớp phổ biến chi phối hơn. Không metric nào thay thế báo cáo per-class.

### 10.3. Top-k accuracy

Trong bài toán nhiều lớp như ImageNet, mô hình có thể dự đoán đúng lớp thật trong top 5 xác suất cao nhất dù top 1 sai. Top-k accuracy đo tỷ lệ mẫu mà nhãn thật nằm trong k dự đoán có điểm cao nhất.

Top-k hữu ích khi người dùng xem danh sách gợi ý, nhưng không phù hợp nếu hệ thống tự động chỉ chọn một lớp hoặc hành động không có bước xác nhận. Nêu rõ k và cách xử lý tie.

### 10.4. ROC/PR đa lớp

Có thể tính ROC-AUC hoặc AP theo one-vs-rest cho từng lớp rồi lấy macro/weighted average. Phải nêu:

- Cách chuyển logits thành xác suất theo softmax.
- Cách tính one-vs-rest và averaging.
- Có lớp nào không xuất hiện trong test không.
- Có dùng micro average trên tất cả cặp nhãn–lớp hay không.

Nếu một lớp không có positive hoặc không có negative trong tập đánh giá, một số AUC không xác định. Không tự thay giá trị thiếu bằng 0 mà không công bố; cần xem lại giao thức split hoặc báo metric không tính được.

## 11. Đánh giá phân loại đa nhãn

Trong multi-label classification, một mẫu có thể có nhiều nhãn cùng đúng. Ví dụ ảnh vừa có người, xe và biển báo. Mô hình thường xuất `C` logits, sigmoid độc lập theo từng nhãn; mỗi nhãn có thể dùng threshold riêng.

Metric quan trọng:

- **Per-label precision/recall/F1:** xem chất lượng từng nhãn.
- **Macro-F1:** trung bình F1 của các nhãn, nhãn hiếm ngang trọng số.
- **Micro-F1:** gộp mọi quyết định nhãn trên toàn bộ mẫu.
- **Subset accuracy/exact match:** chỉ tính đúng nếu toàn bộ vector nhãn của một mẫu trùng khớp; rất nghiêm ngặt.
- **Hamming loss:** tỷ lệ quyết định nhãn sai trên tổng số cặp mẫu–nhãn.
- **mAP:** trung bình AP theo nhãn trong một số benchmark đa nhãn.

### 11.1. Threshold riêng cho từng nhãn

Một threshold 0.5 cho mọi nhãn không phải lúc nào cũng tối ưu. Nhãn hiếm có thể có score distribution khác nhãn phổ biến. Nếu chọn threshold riêng, phải chọn trên validation với đủ số positive/negative và kiểm tra nguy cơ overfit ở nhãn rất ít dữ liệu.

Không chỉ báo macro-F1; nên có bảng per-label support, AP, precision/recall và threshold. Một nhãn có 3 positive trong test không đủ dữ liệu để ước lượng metric ổn định.

## 12. Calibration: xác suất có đáng tin không?

### 12.1. Phân biệt discrimination và calibration

**Discrimination/ranking** đo khả năng xếp positive cao hơn negative. ROC-AUC và AP chủ yếu phản ánh khía cạnh này.

**Calibration** đo mức độ khớp giữa xác suất dự đoán và tần suất sự kiện thực tế. Một mô hình được calibration tốt có ý nghĩa:

\[
P(Y=1\mid \hat p\approx0.8)\approx0.8.
\]

Nếu trong nhóm mẫu được dự đoán xác suất khoảng 0.8, chỉ 55% thực sự positive, mô hình đang **overconfident** ở vùng đó. Nếu 95% positive, mô hình đang underconfident.

Một mô hình có AUC cao vẫn có thể calibration kém. Một phép biến đổi đơn điệu của score nhị phân có thể giữ nguyên thứ hạng/AUC nhưng thay đổi xác suất đáng kể. Vì vậy không dùng ROC-AUC để kết luận xác suất đã đáng tin.

### 12.2. Reliability diagram

Chia xác suất dự đoán thành các bin, ví dụ:

- Bin 1: `[0.0,0.1)`
- Bin 2: `[0.1,0.2)`
- …
- Bin 10: `[0.9,1.0]`

Với mỗi bin, tính:

- **Confidence trung bình:** trung bình xác suất dự đoán trong bin.
- **Accuracy/frequency:** tỷ lệ positive thật trong bin.

Vẽ confidence trung bình trên trục x và tỷ lệ positive quan sát trên trục y. Mô hình calibration hoàn hảo nằm gần đường chéo `y=x`.

Cần ghi số mẫu mỗi bin. Một bin có 5 mẫu có thể cho tỷ lệ 0%, 20%, 40%… và biến động lớn. Equal-width bins dễ diễn giải; quantile bins giúp mỗi bin có số mẫu gần nhau nhưng độ rộng xác suất khác nhau. Kết quả phụ thuộc cách chia bin.

### 12.3. Overconfidence và underconfidence

- **Overconfidence:** xác suất dự đoán cao hơn tần suất sự kiện thực tế; ví dụ nhóm dự đoán 90% chỉ đúng 70%.
- **Underconfidence:** xác suất dự đoán thấp hơn tần suất thực tế; ví dụ nhóm dự đoán 60% thực tế positive 80%.

Calibration tổng thể không đảm bảo calibration theo từng nhóm, theo thời gian hoặc theo lớp. Một mô hình có thể calibration tốt toàn bộ tập nhưng kém ở nhóm thiết bị mới hoặc nhóm bệnh nhân nhỏ. Cần xem reliability theo nhóm nếu ứng dụng yêu cầu.

## 13. Các metric đánh giá calibration

### 13.1. Brier score

Với dự đoán xác suất nhị phân `p_i` và nhãn `y_i\in\{0,1\}`:

\[
\mathrm{Brier}=\frac1N\sum_{i=1}^{N}(p_i-y_i)^2.
\]

Brier score càng thấp càng tốt; nó đánh giá chất lượng xác suất bằng sai số bình phương. Brier là **proper scoring rule**, nhưng không phải thước đo calibration thuần túy: nó còn phản ánh khả năng phân biệt/resolution và prevalence.

Với đa lớp, một quy ước thường dùng là:

\[
\mathrm{Brier}_{multi}
=\frac1N\sum_{i=1}^{N}
\sum_{c=1}^{C}(p_{ic}-y_{ic})^2.
\]

Một số tài liệu/thư viện chia thêm cho `C`; khi so sánh phải ghi rõ quy ước.

### 13.2. Log loss / negative log-likelihood

Với nhị phân:

\[
\mathrm{NLL}
=-\frac1N\sum_i
[y_i\log p_i+(1-y_i)\log(1-p_i)].
\]

Log loss phạt rất nặng các dự đoán sai nhưng cực kỳ tự tin. Ví dụ một positive được gán xác suất 0.001 tạo loss lớn hơn nhiều so với dự đoán 0.4. Đây là điểm hữu ích để đánh giá xác suất, nhưng cũng khiến log loss nhạy với outlier/nhãn sai và yêu cầu tính toán ổn định.

Không nên tính log thủ công trên xác suất đúng bằng 0 hoặc 1; dùng logits và các hàm loss ổn định số khi huấn luyện.

### 13.3. Expected Calibration Error (ECE)

Một định nghĩa phổ biến:

\[
ECE=\sum_{b=1}^{B}
\frac{|S_b|}{N}
\left|\mathrm{acc}(S_b)-\mathrm{conf}(S_b)\right|,
\]

trong đó `S_b` là tập mẫu trong bin `b`, `acc` là tỷ lệ positive thật hoặc accuracy theo quy ước, `conf` là confidence trung bình.

ECE nhỏ biểu thị chênh lệch trung bình giữa confidence và tần suất quan sát nhỏ theo cách chia bin đã chọn. Nhưng ECE có các giới hạn:

- Phụ thuộc số bin và cách chia bin.
- Có thể che giấu sai lệch trong các nhóm nhỏ.
- Không phải proper scoring rule theo mọi cách định nghĩa.
- Một ECE thấp trên tập nhỏ có thể chỉ là do độ phân giải thô.
- Với đa lớp, cần nêu rõ dùng top-label calibration hay calibration theo từng lớp.

Do đó nên báo ECE cùng reliability diagram, Brier/NLL và support mỗi bin, không dùng ECE đơn độc để tuyên bố mô hình đã calibration tốt.

### 13.4. Calibration và prevalence

Nếu mô hình được huấn luyện trên dữ liệu cân bằng nhân tạo hoặc có class weighting, xác suất đầu ra có thể không phản ánh prevalence trong triển khai. Ví dụ train được oversample positive lên 50% nhưng môi trường thật chỉ có 1% positive. Ngay cả khi mô hình xếp hạng tốt, precision và xác suất posterior có thể không đúng với prevalence mới.

Cần đánh giá calibration trên dữ liệu validation đại diện cho môi trường mục tiêu. Nếu prevalence hoặc phân phối dữ liệu thay đổi theo thời gian, phải theo dõi lại calibration và threshold; không mặc định xác suất cũ còn đúng.

## 14. Hiệu chỉnh xác suất sau huấn luyện

Calibration hậu xử lý dùng một tập dữ liệu riêng hoặc phần validation dành cho calibration để học phép biến đổi score thành xác suất đáng tin hơn. Các phương pháp phổ biến:

### 14.1. Temperature scaling

Với logits đa lớp `z` và nhiệt độ `T>0`:

\[
p_c(T)=\operatorname{softmax}(z/T)_c.
\]

Chọn `T` bằng cách tối thiểu hóa NLL trên tập calibration. `T>1` thường làm phân phối mềm hơn; `T<1` làm phân phối sắc hơn. Với binary logit, dùng `\sigma(z/T)`.

Temperature scaling chỉ học một tham số, ít nguy cơ overfit hơn các phép biến đổi linh hoạt khi dữ liệu calibration hạn chế. Với nhị phân, phép biến đổi score đơn điệu nên thứ hạng và ROC-AUC không đổi (bỏ qua ties/số học). Với đa lớp, top-1 class của từng mẫu không đổi khi chia toàn bộ logits cho cùng `T>0`, nhưng xác suất thay đổi.

### 14.2. Platt scaling và isotonic regression

- **Platt scaling:** học phép biến đổi sigmoid `p=\sigma(az+b)` từ score sang xác suất; thường phù hợp với dữ liệu calibration vừa phải và dạng quan hệ gần sigmoid.
- **Isotonic regression:** học một hàm đơn điệu linh hoạt; có thể hiệu chỉnh tốt hơn khi có nhiều dữ liệu, nhưng dễ overfit khi tập calibration nhỏ và có thể tạo nhiều ties.

Chọn phương pháp bằng validation/calibration data, không chọn dựa trên test Brier/ECE.

### 14.3. Không dùng cùng test để calibration

Quy trình an toàn:

1. Huấn luyện mô hình trên train.
2. Chọn kiến trúc/checkpoint/hyperparameter trên validation.
3. Dùng một calibration split riêng hoặc một phần validation được dành riêng để fit temperature/Platt/isotonic.
4. Chọn threshold trên dữ liệu decision/validation phù hợp và ghi quy tắc.
5. Đánh giá một lần trên test độc lập.

Nếu dùng cùng validation để chọn checkpoint, fit calibrator và chọn threshold, có thể overfit vào validation. Khi dữ liệu nhỏ, cân nhắc cross-validation hoặc out-of-fold predictions để tạo dự đoán calibration, và mô tả chính xác giao thức.

### 14.4. Calibration không sửa mọi vấn đề

Hiệu chỉnh xác suất không làm mô hình hiểu thêm đặc trưng, không khắc phục data leakage, không đảm bảo hiệu năng trên domain shift và không thay thế threshold theo chi phí. Nếu ranking kém, calibration không thể tự biến mô hình thành bộ xếp hạng tốt. Nếu phân phối triển khai thay đổi, calibration cũ có thể mất hiệu lực.

## 15. Đánh giá theo nhóm, thời gian và đơn vị độc lập

### 15.1. Pooled metric và group metric

Giả sử có 10 bệnh nhân, mỗi người 100 ảnh. Nếu tính metric trên toàn bộ 1.000 ảnh, bệnh nhân có nhiều ảnh hoặc nhóm có đặc trưng dễ nhận diện có thể chi phối kết quả. Một cách khác là tính metric từng bệnh nhân rồi lấy trung bình theo bệnh nhân. Hai cách trả lời câu hỏi khác nhau:

- **Pooled metric:** chất lượng trên một ảnh lấy ngẫu nhiên từ toàn bộ tập ảnh.
- **Group-average metric:** chất lượng trung bình trên một bệnh nhân/thiết bị/phiên lấy ngẫu nhiên.

Nếu triển khai đưa ra quyết định theo bệnh nhân, group-level evaluation thường phù hợp hơn. Cần báo rõ đơn vị tính và cách gộp.

### 15.2. Temporal evaluation

Với dự báo chuỗi thời gian, không nên shuffle ngẫu nhiên cửa sổ tương quan rồi chia train/test nếu mục tiêu là dự đoán tương lai. Dùng temporal split, đảm bảo không dùng tương lai để chuẩn hóa hoặc tạo feature. Metric có thể được báo theo horizon (1 giờ, 1 ngày, 7 ngày) và theo thời gian/thiết bị.

Nếu sự kiện hiếm, metric theo từng giai đoạn hoặc event-based precision/recall có thể hữu ích hơn metric theo từng timestep. Ví dụ một cảnh báo đúng trong vòng 10 phút sau sự cố có thể được tính là phát hiện đúng theo quy tắc vận hành; phải định nghĩa cửa sổ matching trước.

### 15.3. Ảnh, âm thanh, văn bản và đồ thị

- **Ảnh:** báo per-class recall, mAP cho detection, mIoU/Dice cho segmentation; không dùng accuracy pixel làm chỉ số duy nhất khi background áp đảo.
- **Âm thanh:** báo event-based F1, false alarms/hour, miss rate và latency; một clip có nhiều event cần metric theo event.
- **Văn bản:** báo macro-F1/per-class metrics với lớp hiếm; nếu dữ liệu có tài liệu cùng nguồn, chia theo nguồn/tác giả khi mục tiêu là tổng quát hóa sang nguồn mới.
- **Chuỗi thời gian:** báo MAE/RMSE theo horizon và theo thiết bị; tránh leakage từ cửa sổ chồng lấn.
- **Đồ thị:** xác định transductive/inductive; đánh giá theo node, edge hoặc graph đúng với nhiệm vụ và cách lấy mẫu negative.

## 16. Khoảng tin cậy và so sánh hai mô hình

### 16.1. Vì sao một metric đơn lẻ chưa đủ?

Nếu test có 20 positive, mỗi lần dự đoán sai thêm một positive làm recall thay đổi 5 điểm phần trăm. Metric trên tập nhỏ có biến thiên lớn. Báo một số duy nhất không cho người đọc biết độ chắc chắn của ước lượng.

Có thể báo confidence interval cho recall, precision, accuracy, AUC hoặc chênh lệch metric. Phương pháp phải phù hợp với metric và đơn vị độc lập.

### 16.2. Bootstrap

Bootstrap tạo nhiều mẫu giả lập bằng lấy mẫu có hoàn lại từ tập đánh giá, tính metric trên mỗi mẫu rồi lấy percentile làm khoảng tin cậy. Với so sánh hai mô hình trên **cùng mẫu test**, dùng paired bootstrap: mỗi lần lấy cùng chỉ số mẫu cho cả hai mô hình, tính chênh lệch metric.

Nếu nhiều ảnh thuộc cùng bệnh nhân hoặc nhiều cửa sổ thuộc cùng thiết bị, cần **cluster bootstrap**: lấy mẫu bệnh nhân/thiết bị rồi giữ toàn bộ bản ghi trong nhóm. Không bootstrap từng ảnh độc lập khi các ảnh tương quan mạnh.

Với chuỗi thời gian, có thể cần block bootstrap hoặc chia theo giai đoạn để giữ cấu trúc tự tương quan. Bootstrap không khắc phục test đã bị dùng để lựa chọn mô hình; nó chỉ ước lượng bất định theo giao thức resampling.

### 16.3. So sánh AUC và metric theo cặp

Khi hai classifier được đánh giá trên cùng đối tượng, chênh lệch AUC có thể được phân tích bằng phương pháp phù hợp như DeLong hoặc bootstrap paired. Với nhãn dự đoán nhị phân ở cùng threshold, McNemar có thể kiểm tra khác biệt cặp dự đoán bất đồng. Không áp dụng một kiểm định cho mọi metric mà không xem giả định.

### 16.4. Phân biệt biến thiên qua seed và biến thiên test

- **Nhiều seed trên cùng split:** cho biết độ nhạy của quá trình huấn luyện với khởi tạo, sampler và stochastic training.
- **Bootstrap test:** cho biết bất định do lấy mẫu đơn vị đánh giá theo giả định bootstrap.
- **Nhiều split/group/time period:** cho biết độ biến thiên do thay đổi tập huấn luyện/đánh giá.
- **External validation:** kiểm tra khả năng tổng quát hóa sang nguồn hoặc miền khác.

Không gộp tất cả thành một “standard deviation” mà không nói rõ nó đến từ nguồn nào.

## 17. Ví dụ Python: confusion matrix, ROC, PR và threshold

Ví dụ sau giả định có các mảng:

- `y_val`: nhãn validation 0/1.
- `p_val`: xác suất positive từ validation, shape `(N_val,)`.
- `y_test`, `p_test`: tương ứng trên test.
- Positive class được mã hóa là 1.

Mã dùng scikit-learn để tính metric. **Threshold được chọn trên validation**, sau đó áp dụng cố định cho test.

### 17.1. Hàm tính metric tại một threshold

```python
import numpy as np
from sklearn.metrics import (
    confusion_matrix,
    precision_score,
    recall_score,
    f1_score,
    accuracy_score,
    roc_auc_score,
    average_precision_score,
)

def binary_metrics(y_true, y_prob, threshold=0.5):
    y_true = np.asarray(y_true).astype(int)
    y_prob = np.asarray(y_prob, dtype=float)

    if y_true.ndim != 1 or y_prob.ndim != 1:
        raise ValueError("y_true và y_prob phải là vector 1 chiều")
    if len(y_true) != len(y_prob):
        raise ValueError("Số nhãn và xác suất không khớp")
    if not np.isfinite(y_prob).all():
        raise ValueError("Xác suất chứa NaN hoặc Inf")
    if ((y_prob < 0) | (y_prob > 1)).any():
        raise ValueError("Xác suất phải nằm trong [0,1]")

    y_pred = (y_prob >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(
        y_true, y_pred, labels=[0, 1]
    ).ravel()

    specificity = (
        tn / (tn + fp) if (tn + fp) > 0 else np.nan
    )

    return {
        "threshold": float(threshold),
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(
            y_true, y_pred, zero_division=0
        ),
        "recall": recall_score(
            y_true, y_pred, zero_division=0
        ),
        "specificity": specificity,
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "tn": int(tn), "fp": int(fp),
        "fn": int(fn), "tp": int(tp),
    }
```

Hàm quy ước precision/recall/F1 bằng 0 khi không có dự đoán positive hoặc trường hợp mẫu số bằng 0 theo `zero_division=0`; specificity được trả `NaN` nếu tập không có negative. Cần ghi rõ quy ước trong báo cáo.

### 17.2. Chọn threshold theo F1 trên validation

```python
thresholds = np.linspace(0.01, 0.99, 99)

validation_candidates = [
    binary_metrics(y_val, p_val, threshold=t)
    for t in thresholds
]

best_validation = max(
    validation_candidates,
    key=lambda row: row["f1"]
)
chosen_threshold = best_validation["threshold"]

print("Chosen threshold:", chosen_threshold)
print("Validation:", best_validation)

# Chỉ sau khi đã chốt threshold mới đánh giá test.
test_result = binary_metrics(
    y_test, p_test, threshold=chosen_threshold
)
print("Test:", test_result)
```

Ví dụ tối ưu F1 chỉ là một chính sách lựa chọn. Nếu yêu cầu thực tế là recall tối thiểu 95% hoặc false-positive rate dưới 1%, hãy thay tiêu chí chọn threshold tương ứng. Không dùng `y_test` trong vòng chọn `thresholds`.

### 17.3. ROC và PR curve

```python
from sklearn.metrics import (
    roc_curve,
    roc_auc_score,
    precision_recall_curve,
    average_precision_score,
)

# ROC-AUC cần cả positive và negative trong y_val.
fpr, tpr, roc_thresholds = roc_curve(y_val, p_val)
roc_auc = roc_auc_score(y_val, p_val)

# PR/AP cũng được tính trên score/probability liên tục.
precision, recall, pr_thresholds = precision_recall_curve(
    y_val, p_val
)
average_precision = average_precision_score(y_val, p_val)

print("Validation ROC-AUC:", roc_auc)
print("Validation AP:", average_precision)
```

Trong scikit-learn, `precision_recall_curve` trả precision/recall có một điểm nhiều hơn `pr_thresholds`; không ghép trực tiếp ba mảng theo cùng index mà không xem quy ước. AP sử dụng cách tổng hợp precision theo mức tăng recall của thư viện, không nhất thiết bằng tích phân hình thang.

Nếu validation không có cả hai lớp, ROC-AUC không xác định. Cần sửa giao thức chia tập hoặc báo rõ metric không tính được, không thay bằng 0 một cách tùy tiện.

## 18. Ví dụ PyTorch: lấy xác suất từ logits và đánh giá đa lớp

### 18.1. Nhị phân một logit

Với `BCEWithLogitsLoss`, mô hình trả logits, không phải xác suất. Khi đánh giá, chuyển logits sang xác suất bằng sigmoid:

```python
import torch

model.eval()
all_logits = []
all_targets = []

with torch.inference_mode():
    for features, targets in test_loader:
        logits = model(features.to(device))
        all_logits.append(logits.detach().cpu().reshape(-1))
        all_targets.append(targets.detach().cpu().reshape(-1))

test_logits = torch.cat(all_logits)
test_targets = torch.cat(all_targets).numpy()
test_probabilities = torch.sigmoid(test_logits).numpy()
```

Nếu model xuất shape `(B,1)`, reshape thành vector chỉ khi mỗi mẫu thực sự có đúng một logit. Với multi-label `(B,C)`, không gộp mọi phần tử thành một vector nếu cần metric theo từng nhãn.

### 18.2. Đa lớp một nhãn

Với `CrossEntropyLoss`, model trả logits `(B,C)`; xác suất được tính bằng softmax theo trục lớp:

```python
import torch

model.eval()
logits_batches = []
target_batches = []

with torch.inference_mode():
    for features, targets in test_loader:
        logits = model(features.to(device))
        logits_batches.append(logits.cpu())
        target_batches.append(targets.cpu())

all_logits = torch.cat(logits_batches, dim=0)
y_true = torch.cat(target_batches, dim=0).numpy()
probabilities = all_logits.softmax(dim=1).numpy()
y_pred = probabilities.argmax(axis=1)
```

Các metric có thể tính bằng `classification_report`, confusion matrix, macro-F1 và per-class recall. Nếu tính ROC-AUC đa lớp one-vs-rest, cần dùng ma trận xác suất `(N,C)` và chỉ định `multi_class="ovr"` hoặc quy tắc phù hợp; các lớp phải có support đủ để metric được xác định.

### 18.3. Báo cáo classification đa lớp

```python
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    balanced_accuracy_score,
)

labels = [0, 1, 2]
print(classification_report(
    y_true,
    y_pred,
    labels=labels,
    target_names=["class_A", "class_B", "class_C"],
    zero_division=0,
))

cm = confusion_matrix(y_true, y_pred, labels=labels)
balanced_acc = balanced_accuracy_score(y_true, y_pred)

print("Confusion matrix:\n", cm)
print("Balanced accuracy:", balanced_acc)
```

Tên lớp phải đúng thứ tự với `labels`. Khi một lớp vắng mặt trong test, classification report có thể vẫn hiện lớp với support 0 nếu truyền danh sách labels; AUC hoặc recall của lớp đó có thể không xác định. Không diễn giải metric lớp thiếu dữ liệu như bằng chứng mô hình dự đoán tốt.

## 19. Ví dụ calibration: Brier, ECE và temperature scaling

### 19.1. Tính Brier score và ECE nhị phân

```python
import numpy as np
from sklearn.metrics import brier_score_loss, log_loss
from sklearn.calibration import calibration_curve

def expected_calibration_error(y_true, probabilities, n_bins=10):
    y_true = np.asarray(y_true).astype(int)
    probabilities = np.asarray(probabilities, dtype=float)

    if len(y_true) != len(probabilities):
        raise ValueError("Số nhãn và xác suất không khớp")
    if n_bins < 1:
        raise ValueError("n_bins phải >= 1")

    # Equal-width bins; p=1 được đưa vào bin cuối.
    bin_ids = np.minimum(
        (probabilities * n_bins).astype(int),
        n_bins - 1,
    )

    ece = 0.0
    for bin_index in range(n_bins):
        mask = bin_ids == bin_index
        if not mask.any():
            continue

        bin_accuracy = y_true[mask].mean()
        bin_confidence = probabilities[mask].mean()
        ece += mask.mean() * abs(
            bin_accuracy - bin_confidence
        )

    return float(ece)


brier = brier_score_loss(y_val, p_val)
nll = log_loss(y_val, p_val, labels=[0, 1])
ece = expected_calibration_error(y_val, p_val, n_bins=10)

fraction_positive, mean_predicted = calibration_curve(
    y_val, p_val, n_bins=10, strategy="quantile"
)

print("Brier:", brier)
print("NLL:", nll)
print("ECE:", ece)
```

`calibration_curve` trả tỷ lệ positive quan sát và xác suất trung bình theo bin. Nếu dùng `strategy="quantile"`, mỗi bin có số mẫu gần bằng nhau nhưng ranh giới xác suất không đều. ECE ở trên dùng **equal-width bins**; hai kết quả không nhất thiết giống nhau. Báo rõ cách chia bin và số mẫu mỗi bin.

### 19.2. Temperature scaling đa lớp với PyTorch

Đoạn sau fit một nhiệt độ dương `T` bằng NLL trên **calibration logits/labels**. Các logits phải được tạo từ checkpoint đã chọn và calibration data chưa dùng để huấn luyện tham số mô hình.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F

def fit_temperature(calibration_logits, calibration_labels):
    # logits: (N,C), labels: (N,) long
    logits = calibration_logits.detach()
    labels = calibration_labels.detach().long()

    log_temperature = nn.Parameter(
        torch.zeros((), device=logits.device)
    )
    optimizer = torch.optim.LBFGS(
        [log_temperature], lr=0.1, max_iter=50
    )

    def closure():
        optimizer.zero_grad()
        temperature = log_temperature.exp()
        loss = F.cross_entropy(
            logits / temperature, labels
        )
        loss.backward()
        return loss

    optimizer.step(closure)
    return log_temperature.detach().exp()


temperature = fit_temperature(calibration_logits, calibration_labels)
calibrated_probabilities = (
    test_logits / temperature
).softmax(dim=1)
```

`calibration_logits` không được lấy từ test nếu sau đó ta muốn báo test NLL/Brier như đánh giá độc lập. Có thể dành một phần validation cho calibration, hoặc dùng out-of-fold predictions khi dữ liệu hạn chế. Nếu cùng validation vừa chọn checkpoint, vừa fit temperature và threshold, cần ghi rõ nguy cơ overfit vào validation.

## 20. Các lỗi thường gặp khi đánh giá mô hình

| Biểu hiện/lỗi | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Chỉ báo accuracy | Có thể che lớp hiếm và chi phí FN/FP | Báo confusion matrix, per-class recall, PR/AP |
| Không xác định positive class | Precision/recall có thể bị đảo ý nghĩa | Ghi rõ nhãn positive và thứ tự labels |
| Chọn threshold 0.5 mặc định | Không phản ánh chi phí sai lầm | Chọn trên validation theo mục tiêu |
| Chọn threshold bằng test | Test bị rò rỉ vào quyết định | Dùng validation/calibration split |
| Dùng ROC-AUC làm bằng chứng calibration | AUC chỉ đánh giá thứ hạng | Báo Brier/NLL/reliability diagram |
| Chỉ báo PR-AUC không nói định nghĩa | AP và tích phân hình thang có thể khác | Ghi rõ average_precision hay trapezoidal PR-AUC |
| So sánh precision trên tập cân bằng nhân tạo | Prevalence không giống triển khai | Báo prevalence và đánh giá trên tập đại diện |
| Chỉ báo macro/micro mà không có per-class | Lớp cụ thể bị suy giảm có thể bị che | Báo support và metric từng lớp |
| Dùng bootstrap theo ảnh khi ảnh cùng bệnh nhân | Giả định độc lập sai, CI quá hẹp | Bootstrap theo bệnh nhân/nhóm |
| Chọn mô hình sau nhiều lần xem test | Test dần thành validation | Giữ external test hoặc nested CV |
| ECE thấp nhưng reliability bins quá ít mẫu | Kết quả calibration không ổn định | Báo bin counts, Brier/NLL, CI và theo nhóm |
| Chọn metric sau khi nhìn kết quả | Tăng nguy cơ cherry-picking | Định trước primary metric và secondary metrics |
| Chỉ báo best seed | Bỏ qua độ biến thiên huấn luyện | Báo tất cả seed, mean và SD/CI |
| Không ghi phiên bản/threshold | Không tái lập quyết định | Lưu config, threshold, model/data version |

## 21. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Tính metric từ confusion matrix

Một mô hình có `TP=72`, `FN=18`, `FP=30`, `TN=880`.

a. Tính accuracy, precision, recall và specificity.  
b. Tính F1 và balanced accuracy.  
c. Nêu metric nào trực tiếp phản ánh tỷ lệ positive bị bỏ sót.

<details>
<summary>Đáp án bài 1</summary>

Tổng mẫu là 1.000. Accuracy `=(72+880)/1000=95.2\%`. Precision `=72/(72+30)\approx70.59\%`. Recall `=72/(72+18)=80\%`. Specificity `=880/(880+30)\approx96.70\%`. F1 `=144/(144+30+18)=75\%`. Balanced accuracy `=(0.80+0.9670)/2\approx88.35\%`. Recall (hay FNR = 1 - recall) phản ánh tỷ lệ positive bị bỏ sót.

</details>

### Bài 2 — Accuracy và mất cân bằng

Tập đánh giá có 10.000 mẫu, trong đó 100 positive. Một mô hình luôn dự đoán negative.

a. Accuracy bằng bao nhiêu?  
b. Recall positive bằng bao nhiêu?  
c. Vì sao accuracy không đủ để kết luận mô hình hữu ích?

<details>
<summary>Đáp án bài 2</summary>

Có 9.900 TN và 100 FN, nên accuracy `=9900/10000=99\%`. Recall `=0/100=0\%`. Mô hình bỏ sót toàn bộ positive dù accuracy rất cao; cần xem recall, specificity, PR/AP và chi phí lỗi.

</details>

### Bài 3 — Tác động prevalence lên precision

Một mô hình có TPR = 90% và FPR = 1%. Tính precision khi prevalence lần lượt là 10% và 1%.

<details>
<summary>Đáp án bài 3</summary>

Công thức `P=\pi TPR/[\pi TPR+(1-\pi)FPR]`. Với `\pi=0.10`: `0.09/(0.09+0.009)\approx90.91\%`. Với `\pi=0.01`: `0.009/(0.009+0.0099)\approx47.62\%`. Tỷ lệ positive giảm làm precision giảm mạnh dù TPR/FPR giữ nguyên.

</details>

### Bài 4 — Threshold và chi phí

Chi phí false positive là 4 đơn vị, false negative là 36 đơn vị. Giả sử xác suất đã calibration đúng với môi trường triển khai và không có chi phí TP/TN. Ngưỡng Bayes đơn giản là bao nhiêu?

<details>
<summary>Đáp án bài 4</summary>

`t=C_{FP}/(C_{FP}+C_{FN})=4/(4+36)=0.1`. Quy tắc này giả định xác suất posterior đúng, chi phí cố định và chỉ có hai hành động. Thực tế vẫn cần kiểm tra trên validation và ràng buộc vận hành.

</details>

### Bài 5 — Chọn ROC hay PR

Một hệ thống phát hiện gian lận có 0.2% giao dịch positive. Nhà vận hành quan tâm số cảnh báo giả và precision của danh sách cảnh báo. Nên ưu tiên xem đường nào và vì sao? Có cần bỏ ROC-AUC không?

<details>
<summary>Đáp án bài 5</summary>

PR curve/AP thường gần với câu hỏi vận hành hơn vì thể hiện precision theo recall và phản ánh prevalence thấp. Không cần bỏ ROC-AUC; ROC bổ sung khả năng phân biệt TPR/FPR trên các threshold. Cần báo cả confusion matrix, precision/recall tại threshold và số cảnh báo thực tế.

</details>

### Bài 6 — Calibration khác ranking

Mô hình A có ROC-AUC 0.93 nhưng nhóm dự đoán xác suất 0.8 chỉ có 55% positive thật. Mô hình B có ROC-AUC 0.91 và nhóm 0.8 có khoảng 78% positive thật. Điều gì có thể kết luận và cần kiểm tra gì thêm?

<details>
<summary>Gợi ý đáp án bài 6</summary>

A có ranking tốt hơn theo AUC, nhưng có dấu hiệu overconfidence ở vùng 0.8; B có thể calibration tốt hơn tại vùng đó. Không thể kết luận B calibration toàn cục chỉ từ một bin. Cần reliability diagram, Brier/NLL/ECE, support mỗi bin và calibration theo nhóm; đánh giá trên tập đại diện và có CI nếu dữ liệu nhỏ.

</details>

### Bài 7 — Macro và micro

Một bài toán ba lớp có support [900, 90, 10]. Recall từng lớp là [0.98, 0.80, 0.20]. Tính macro recall (balanced accuracy đa lớp) và giải thích vì sao weighted recall khác.

<details>
<summary>Đáp án bài 7</summary>

Macro recall `=(0.98+0.80+0.20)/3=0.66`. Weighted recall theo support `=(900·0.98+90·0.80+10·0.20)/1000=0.954`. Weighted recall bị lớp đông chi phối, trong khi macro recall cho mỗi lớp trọng số ngang nhau. Trong phân loại đa lớp một nhãn, weighted recall bằng accuracy.

</details>

### Bài 8 — ECE và binning

Hai nhóm dự đoán có confidence trung bình 0.8. Nhóm A có 100 mẫu, 80 positive; nhóm B có 5 mẫu, 2 positive. Hãy tính calibration gap của từng nhóm và giải thích vì sao số mẫu cần được báo.

<details>
<summary>Đáp án bài 8</summary>

Nhóm A có accuracy/frequency 0.8, gap bằng 0. Nhóm B có frequency 0.4, gap bằng `|0.4-0.8|=0.4`. Nhóm B chỉ có 5 mẫu nên ước lượng tần suất rất bất định; bin count cần được báo và không nên kết luận chắc chắn từ gap nhỏ/lớn trên nhóm ít mẫu.

</details>

### Bài 9 — Test leakage khi chọn threshold

Một nhóm thử 100 threshold trên test, chọn threshold có F1 cao nhất và báo F1 đó. Vì sao kết quả thiên lệch? Quy trình đúng là gì?

<details>
<summary>Đáp án bài 9</summary>

Test đã tham gia lựa chọn threshold nên metric tối ưu trên test bị lạc quan do multiple comparisons. Chọn threshold trên validation/calibration set theo mục tiêu định trước, cố định mô hình và threshold, rồi đánh giá test một lần. Nếu đã dùng test để lựa chọn, cần một external test mới cho đánh giá độc lập.

</details>

### Bài 10 — Đơn vị bootstrap

Một bộ dữ liệu có 500 ảnh từ 25 bệnh nhân, mỗi bệnh nhân có 20 ảnh. Mục tiêu là tổng quát hóa sang bệnh nhân mới. Khi bootstrap để tạo confidence interval cho metric, nên resample từng ảnh hay từng bệnh nhân? Vì sao?

<details>
<summary>Đáp án bài 10</summary>

Nên resample **bệnh nhân** và giữ toàn bộ ảnh thuộc bệnh nhân được lấy trong mỗi bootstrap replicate. Các ảnh cùng bệnh nhân tương quan nên bootstrap từng ảnh giả định độc lập và có thể làm CI quá hẹp. Đơn vị resampling phải khớp đơn vị tổng quát hóa.

</details>

## 22. Checklist đánh giá mô hình trước khi báo cáo

- [ ] Xác định positive class, đơn vị dự đoán, đơn vị quyết định và population triển khai.
- [ ] Báo prevalence/support của từng lớp trên tập đánh giá.
- [ ] Có confusion matrix tại threshold được chọn và ghi rõ thứ tự nhãn.
- [ ] Báo precision, recall, specificity và metric tổng hợp phù hợp; thêm per-class metrics khi cần.
- [ ] Dùng ROC-AUC và/hoặc AP với score liên tục; ghi rõ cách tính AP/PR-AUC.
- [ ] Chọn threshold trên validation theo mục tiêu hoặc chi phí đã định trước.
- [ ] Đánh giá calibration bằng reliability diagram và Brier/NLL; ECE chỉ là một phần bổ sung.
- [ ] Nếu fit calibrator, dùng calibration data tách biệt với train và test.
- [ ] Đánh giá theo nhóm/thời gian/đồ thị theo đúng đơn vị độc lập và giao thức triển khai.
- [ ] Báo confidence interval/độ biến thiên bằng phương pháp phù hợp với cấu trúc dữ liệu.
- [ ] Giữ test độc lập; không dùng test để chọn threshold, checkpoint hoặc hyperparameter.
- [ ] Ghi phiên bản dữ liệu, model, code, threshold, seed và cách tính metric.

## 23. Ghi nhớ cốt lõi

Không có một metric duy nhất mô tả toàn bộ chất lượng của mô hình. **Confusion matrix** cho biết loại lỗi tại một threshold; **precision/recall/F-score** mô tả trade-off phát hiện; **ROC/PR** đánh giá thứ hạng qua nhiều threshold; **calibration** kiểm tra xác suất có đáng tin; còn **confidence interval và bootstrap** cho biết độ bất định của kết quả theo một đơn vị lấy mẫu cụ thể.

Với các hệ thống **AI_DEEP_LEARNING** cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, hãy bắt đầu từ mục tiêu sử dụng và chi phí sai sót, xác định đúng đơn vị đánh giá, chọn metric chính, quyết định threshold trên validation và kiểm tra calibration nếu cần dùng xác suất. Chỉ sau khi cố định quy trình mới đánh giá test độc lập. Một báo cáo tốt không chỉ nêu con số cao nhất; nó giải thích **mô hình sai ở đâu, sai với ai, chi phí là gì và mức độ chắc chắn của kết luận đến đâu**.
