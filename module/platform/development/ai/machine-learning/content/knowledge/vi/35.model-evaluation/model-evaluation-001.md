# Confusion matrix, accuracy, precision, recall và F1

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Để biết một mô hình phân loại hoạt động tốt đến đâu, ta cần nhìn vào loại dự đoán đúng, loại dự đoán sai và hậu quả của từng loại sai lầm.

Accuracy thường được dùng đầu tiên, nhưng một con số tổng thể có thể che giấu việc mô hình bỏ sót lớp hiếm. Trong phát hiện gian lận, bỏ sót giao dịch gian lận có thể tốn kém; trong sàng lọc bệnh, bỏ sót ca dương tính có thể nghiêm trọng; trong kiểm duyệt nội dung, đánh dấu nhầm nội dung hợp lệ cũng gây thiệt hại. Confusion matrix cho biết mô hình đang nhầm lớp nào với lớp nào, còn precision, recall và F1 tóm tắt các khía cạnh khác nhau của những lỗi đó.

Bài học này bắt đầu từ ma trận nhầm lẫn nhị phân, xây dựng các metric cơ bản, mở rộng sang phân loại đa lớp, rồi hướng dẫn chọn ngưỡng dự đoán và đánh giá trên dữ liệu chưa từng dùng để huấn luyện.

Sau bài học, bạn có thể:

1. Đọc confusion matrix và phân biệt TP, TN, FP, FN.
2. Tính accuracy, precision, recall, specificity và F1.
3. Giải thích vì sao accuracy có thể gây hiểu nhầm khi dữ liệu mất cân bằng.
4. Phân biệt macro, micro và weighted averaging trong phân loại đa lớp.
5. Hiểu ảnh hưởng của threshold đến precision và recall.
6. Chọn metric theo chi phí của false positive và false negative.
7. Dùng scikit-learn để tạo confusion matrix và classification report.
8. Đánh giá mô hình bằng quy trình train, validation, test không rò rỉ dữ liệu.

## 1. Bài toán phân loại và nhãn dự đoán

### 1.1. Nhãn thật và nhãn dự đoán

Trong bài toán phân loại nhị phân, mỗi mẫu thuộc một trong hai lớp:

- Lớp dương (positive), thường được mã hóa là 1.
- Lớp âm (negative), thường được mã hóa là 0.

Ví dụ, trong phát hiện giao dịch gian lận:

- Positive: giao dịch gian lận.
- Negative: giao dịch hợp lệ.

Với mỗi mẫu, mô hình tạo ra dự đoán \(\hat y\). Khi so sánh với nhãn thật y, ta có bốn khả năng:

- Dự đoán dương và thật sự dương.
- Dự đoán âm và thật sự âm.
- Dự đoán dương nhưng thật sự âm.
- Dự đoán âm nhưng thật sự dương.

Hai trường hợp đầu là dự đoán đúng; hai trường hợp sau là lỗi phân loại. Confusion matrix đếm số lượng mẫu ở từng trường hợp.

### 1.2. Vì sao phải thống nhất lớp dương?

Precision và recall phụ thuộc vào lớp được xem là positive. Nếu đổi lớp dương từ gian lận sang hợp lệ, ý nghĩa của hai metric cũng đổi theo.

Trước khi báo cáo, hãy ghi rõ:

- Nhãn nào là positive.
- Nhãn nào là negative.
- Thứ tự nhãn trong confusion matrix.
- Metric được tính cho lớp nào hay trung bình trên các lớp.

Không nên chỉ ghi “precision = 0,9” mà không cho biết precision của lớp nào hoặc cách averaging.

## 2. Confusion matrix cho phân loại nhị phân

### 2.1. Cấu trúc ma trận

Với quy ước hàng là nhãn thật và cột là nhãn dự đoán:

| | Dự đoán positive | Dự đoán negative |
|---|---:|---:|
| Thật positive | TP (True Positive) | FN (False Negative) |
| Thật negative | FP (False Positive) | TN (True Negative) |

Ý nghĩa:

- **TP:** mô hình phát hiện đúng một mẫu positive.
- **TN:** mô hình nhận diện đúng một mẫu negative.
- **FP:** mô hình báo positive trong khi mẫu thật là negative; còn gọi là false alarm.
- **FN:** mô hình báo negative trong khi mẫu thật là positive; còn gọi là missed positive.

Tên hàng/cột có thể khác thứ tự giữa các tài liệu hoặc thư viện. Luôn kiểm tra quy ước trước khi đọc số liệu. Với scikit-learn, khi truyền nhãn theo thứ tự [0, 1], hàng là nhãn thật và cột là nhãn dự đoán, nên ma trận có dạng:

\[
\begin{bmatrix}
TN & FP\\
FN & TP
\end{bmatrix}.
\]

### 2.2. Ví dụ đếm số trường hợp

Giả sử hệ thống kiểm tra 1.000 giao dịch và thu được:

| | Dự đoán gian lận | Dự đoán hợp lệ |
|---|---:|---:|
| Thật gian lận | 72 | 28 |
| Thật hợp lệ | 48 | 852 |

Ta có:

- TP = 72: phát hiện đúng 72 giao dịch gian lận.
- FN = 28: bỏ sót 28 giao dịch gian lận.
- FP = 48: cảnh báo nhầm 48 giao dịch hợp lệ.
- TN = 852: nhận diện đúng 852 giao dịch hợp lệ.

Tổng số mẫu:

\[
N=TP+TN+FP+FN=1000.
\]

Confusion matrix cho biết loại lỗi nào đang xảy ra. Chỉ nhìn tổng số dự đoán đúng sẽ không cho ta biết mô hình bỏ sót hay cảnh báo nhầm nhiều hơn.

## 3. Accuracy

### 3.1. Công thức

Accuracy là tỷ lệ dự đoán đúng trên tổng số mẫu:

\[
Accuracy=\frac{TP+TN}{TP+TN+FP+FN}.
\]

Với ví dụ trên:

\[
Accuracy=\frac{72+852}{1000}=0.924.
\]

Mô hình dự đoán đúng 92,4% số giao dịch.

### 3.2. Khi accuracy hữu ích

Accuracy dễ hiểu và hữu ích khi:

- Các lớp có mức độ quan trọng tương đối tương đương.
- Chi phí false positive và false negative không chênh lệch quá lớn.
- Tỷ lệ lớp trong tập đánh giá gần với phân phối mục tiêu.
- Người dùng cần một thước đo tổng quan về tỷ lệ đúng.

Accuracy nên được trình bày cùng confusion matrix hoặc metric theo lớp để người đọc hiểu mô hình đang hoạt động thế nào.

### 3.3. Vì sao accuracy có thể gây hiểu nhầm?

Giả sử có 10.000 giao dịch, trong đó chỉ 100 giao dịch gian lận. Một mô hình luôn dự đoán “hợp lệ” sẽ có:

\[
Accuracy=\frac{9900}{10000}=99\%.
\]

Nhưng mô hình bỏ sót toàn bộ 100 giao dịch gian lận. Nếu mục tiêu là phát hiện gian lận, mô hình này gần như vô dụng dù accuracy rất cao.

Khi dữ liệu mất cân bằng, cần xem precision, recall, F1, specificity, balanced accuracy hoặc PR-AUC tùy mục tiêu.

## 4. Precision

### 4.1. Công thức

Precision trả lời câu hỏi: trong tất cả mẫu mà mô hình dự đoán positive, có bao nhiêu mẫu thực sự positive?

\[
Precision=\frac{TP}{TP+FP}.
\]

Với ví dụ giao dịch:

\[
Precision=\frac{72}{72+48}=0.60.
\]

Trong số các giao dịch bị cảnh báo là gian lận, 60% thật sự gian lận.

### 4.2. Khi nào precision quan trọng?

Precision quan trọng khi false positive gây tốn kém:

- Một cảnh báo gian lận khiến nhân viên phải điều tra.
- Một email hợp lệ bị chuyển nhầm vào thư rác.
- Một nội dung hợp lệ bị chặn hoặc đưa đi kiểm duyệt.
- Một khách hàng tốt bị từ chối giao dịch.

Precision cao giúp giảm cảnh báo nhầm trong số các cảnh báo được phát ra. Tuy nhiên, precision cao không bảo đảm mô hình phát hiện được phần lớn positive; mô hình có thể chỉ chọn một số ít trường hợp rất chắc chắn.

### 4.3. Precision không có nghĩa là xác suất mô hình đúng cho mọi lớp

Precision là tỷ lệ đúng có điều kiện trên các mẫu được dự đoán positive tại một threshold cụ thể. Nó phụ thuộc vào:

- Chất lượng mô hình.
- Threshold phân loại.
- Tỷ lệ positive trong dữ liệu đánh giá.

Nếu tỷ lệ positive thay đổi giữa các môi trường, precision cũng có thể thay đổi ngay cả khi đặc tính phân biệt của mô hình không đổi.

## 5. Recall

### 5.1. Công thức

Recall còn gọi là sensitivity hoặc true positive rate. Nó trả lời: trong tất cả mẫu thực sự positive, mô hình phát hiện được bao nhiêu?

\[
Recall=\frac{TP}{TP+FN}.
\]

Với ví dụ:

\[
Recall=\frac{72}{72+28}=0.72.
\]

Mô hình phát hiện được 72% giao dịch gian lận thật và bỏ sót 28%.

### 5.2. Khi nào recall quan trọng?

Recall quan trọng khi bỏ sót positive gây hậu quả lớn:

- Sàng lọc bệnh cần hạn chế bỏ sót ca có nguy cơ.
- Phát hiện xâm nhập cần phát hiện càng nhiều cuộc tấn công càng tốt.
- Kiểm tra lỗi sản xuất cần tìm được nhiều sản phẩm lỗi.
- Cảnh báo gian lận cần giảm số giao dịch gian lận lọt qua.

Tăng recall thường có thể làm tăng false positive, vì mô hình đánh dấu nhiều mẫu hơn là positive. Cần cân bằng với năng lực xử lý cảnh báo và chi phí điều tra.

### 5.3. Recall khác precision

Precision tập trung vào độ tin cậy của các cảnh báo positive. Recall tập trung vào độ bao phủ các positive thật.

Một hệ thống có thể:

- Precision cao, recall thấp: chỉ cảnh báo những trường hợp rất chắc chắn, nhưng bỏ sót nhiều positive.
- Recall cao, precision thấp: phát hiện gần hết positive, nhưng tạo nhiều cảnh báo nhầm.

Không có metric nào luôn quan trọng hơn; thứ tự ưu tiên phụ thuộc chi phí nghiệp vụ.

## 6. Specificity, false positive rate và negative predictive value

### 6.1. Specificity

Specificity còn gọi là true negative rate:

\[
Specificity=\frac{TN}{TN+FP}.
\]

Nó đo tỷ lệ negative thật được nhận diện đúng. Với ví dụ:

\[
Specificity=\frac{852}{852+48}\approx0.9467.
\]

Mô hình nhận diện đúng khoảng 94,67% giao dịch hợp lệ.

### 6.2. False positive rate

False positive rate (FPR):

\[
FPR=\frac{FP}{FP+TN}=1-Specificity.
\]

Với ví dụ, FPR = 48/900 ≈ 5,33%. Trong tất cả giao dịch hợp lệ, khoảng 5,33% bị cảnh báo nhầm.

### 6.3. False negative rate

False negative rate (FNR):

\[
FNR=\frac{FN}{FN+TP}=1-Recall.
\]

Với ví dụ, FNR = 28/100 = 28%. Trong tất cả giao dịch gian lận, 28% bị bỏ sót.

### 6.4. Negative predictive value

Negative predictive value (NPV) trả lời: trong số mẫu được dự đoán negative, có bao nhiêu mẫu thật sự negative?

\[
NPV=\frac{TN}{TN+FN}.
\]

NPV cũng phụ thuộc vào tỷ lệ lớp trong dữ liệu đánh giá. Nó có ích khi quyết định “không cảnh báo” cần có độ tin cậy cao.

### 6.5. Bảng tổng hợp các metric

| Metric | Công thức | Câu hỏi |
|---|---|---|
| Accuracy | (TP+TN)/N | Tổng thể dự đoán đúng bao nhiêu? |
| Precision | TP/(TP+FP) | Cảnh báo positive đúng bao nhiêu? |
| Recall / Sensitivity | TP/(TP+FN) | Bắt được bao nhiêu positive thật? |
| Specificity | TN/(TN+FP) | Nhận diện đúng bao nhiêu negative thật? |
| FPR | FP/(FP+TN) | Negative bị cảnh báo nhầm bao nhiêu? |
| FNR | FN/(FN+TP) | Positive bị bỏ sót bao nhiêu? |
| NPV | TN/(TN+FN) | Dự đoán negative đúng bao nhiêu? |

Nếu mẫu số bằng 0, metric tương ứng không xác định theo công thức. Thư viện có thể trả 0, 1 hoặc cảnh báo tùy tham số zero_division; khi báo cáo cần nêu cách xử lý.

## 7. F1-score

### 7.1. Công thức

F1 là trung bình điều hòa của precision và recall:

\[
F1=2\cdot\frac{Precision\cdot Recall}
{Precision+Recall}.
\]

Có thể viết trực tiếp theo TP, FP, FN:

\[
F1=\frac{2TP}{2TP+FP+FN}.
\]

Với ví dụ:

\[
F1=2\cdot\frac{0.60\cdot0.72}{0.60+0.72}
\approx0.6545.
\]

### 7.2. Vì sao dùng trung bình điều hòa?

Trung bình điều hòa phạt mạnh khi một trong hai thành phần thấp. Nếu precision cao nhưng recall thấp, F1 không thể cao như trung bình cộng đơn giản.

F1 hữu ích khi muốn một metric duy nhất cân bằng precision và recall, đặc biệt trong dữ liệu mất cân bằng. Tuy nhiên, F1 không phản ánh TN trực tiếp và không thể hiện chi phí nghiệp vụ của từng loại lỗi.

### 7.3. F-beta

F-beta tổng quát hóa F1:

\[
F_\beta=(1+\beta^2)
\frac{Precision\cdot Recall}
{\beta^2 Precision+Recall}.
\]

- \(\beta>1\): đặt trọng số lớn hơn cho recall.
- \(\beta<1\): đặt trọng số lớn hơn cho precision.
- \(\beta=1\): trở thành F1.

Chọn beta dựa trên ưu tiên đã xác định trước, không chọn sau khi xem test để làm kết quả đẹp hơn.

### 7.4. Giới hạn của F1

F1 không sử dụng TN trong công thức. Hai mô hình có cùng precision và recall nhưng số lượng negative đúng rất khác vẫn có thể có F1 bằng nhau.

F1 cũng không tự phản ánh chi phí FP/FN, không đo calibration và phụ thuộc threshold. Khi quyết định vận hành có chi phí cụ thể, nên xem confusion matrix, precision/recall, expected cost và các metric bổ sung.

## 8. Balanced accuracy và dữ liệu mất cân bằng

### 8.1. Balanced accuracy nhị phân

Balanced accuracy là trung bình recall của hai lớp:

\[
BalancedAccuracy=\frac{Sensitivity+Specificity}{2}.
\]

Với ví dụ:

\[
BalancedAccuracy=\frac{0.72+0.9467}{2}
\approx0.8333.
\]

Mỗi lớp đóng góp ngang nhau, nên metric này ít bị lớp đa số chi phối hơn accuracy.

### 8.2. Khi nào nên báo cáo?

Balanced accuracy hữu ích khi tỷ lệ lớp khác biệt lớn và cần đánh giá khả năng nhận diện cả hai lớp. Có thể báo cùng macro-F1 và confusion matrix để phân tích sâu hơn.

Balanced accuracy không thay thế hiểu biết nghiệp vụ. Nếu bỏ sót positive nguy hiểm hơn false positive rất nhiều, trung bình hai recall có thể không phản ánh đúng mức ưu tiên.

## 9. Threshold và trade-off precision-recall

### 9.1. Từ xác suất sang nhãn

Nhiều bộ phân loại tạo xác suất hoặc score \(p(y=1\mid x)\). Để chuyển thành nhãn, ta chọn threshold \(\tau\):

\[
\hat y=
\begin{cases}
1 & \text{nếu } p(y=1\mid x)\ge\tau,\\
0 & \text{nếu } p(y=1\mid x)<\tau.
\end{cases}
\]

Threshold mặc định thường là 0,5 với xác suất nhị phân, nhưng không phải lúc nào cũng phù hợp với chi phí nghiệp vụ hoặc tỷ lệ lớp.

### 9.2. Threshold thay đổi confusion matrix

Giảm threshold thường khiến nhiều mẫu được dự đoán positive hơn:

- TP có thể tăng.
- FN có thể giảm.
- FP thường tăng.
- Precision có thể giảm.
- Recall thường tăng.

Tăng threshold thường có xu hướng ngược lại. Các xu hướng này phụ thuộc dữ liệu và score, nhưng là trực giác hữu ích khi điều chỉnh chính sách phân loại.

### 9.3. Chọn threshold theo mục tiêu

Ví dụ:

- Muốn recall ít nhất 95%: chọn threshold trên validation sao cho recall đạt yêu cầu, sau đó xem precision và số cảnh báo.
- Muốn precision ít nhất 90%: chọn threshold đáp ứng precision, rồi kiểm tra recall còn lại.
- Có chi phí FP và FN: chọn threshold giảm expected cost.

Một dạng chi phí:

\[
Cost=C_{FP}\cdot FP+C_{FN}\cdot FN.
\]

Nếu \(C_{FN}\) lớn hơn nhiều \(C_{FP}\), ta có lý do ưu tiên giảm FN, nhưng cần tính cả năng lực xử lý false alarm.

### 9.4. Chọn threshold trên validation

Không chọn threshold trên test. Quy trình:

1. Fit mô hình trên train.
2. Tạo xác suất trên validation.
3. Tính confusion matrix và metric ở nhiều threshold.
4. Chọn threshold theo metric hoặc ràng buộc nghiệp vụ đã định trước.
5. Khóa threshold.
6. Đánh giá một lần trên test.

Nếu dùng cross-validation để chọn threshold, cần thực hiện việc chọn trong vòng validation của từng fold hoặc dùng out-of-fold predictions; không dùng dự đoán trên chính dữ liệu đã fit để tối ưu threshold.

## 10. ROC curve, Precision-Recall curve và calibration

### 10.1. ROC curve

ROC curve biểu diễn:

- Trục x: False Positive Rate.
- Trục y: True Positive Rate (Recall).

Mỗi điểm tương ứng một threshold. ROC-AUC tóm tắt khả năng xếp hạng positive cao hơn negative qua các ngưỡng.

ROC-AUC hữu ích để so sánh ranking, nhưng khi positive cực hiếm, FPR thấp vẫn có thể tương ứng với số lượng false positive lớn. Cần xem thêm số cảnh báo thực tế.

### 10.2. Precision-Recall curve

Precision-Recall curve biểu diễn precision theo recall ở nhiều threshold. Nó tập trung vào chất lượng phát hiện lớp positive và thường hữu ích hơn ROC khi positive hiếm.

Average Precision (AP) là một cách tổng hợp diện tích có trọng số theo recall dưới đường PR theo định nghĩa của thư viện. Không nên mặc định AP bằng mọi cách tính diện tích hình học của đường cong PR.

### 10.3. ROC-AUC và PR-AUC không thay thế confusion matrix

ROC-AUC và AP đánh giá score trên nhiều threshold; confusion matrix đánh giá quyết định tại một threshold cụ thể. Một hệ thống triển khai cần chọn threshold, vì vậy vẫn cần confusion matrix và metric tại ngưỡng đó.

### 10.4. Calibration

Một mô hình calibrated có nghĩa là trong nhóm mẫu được gán xác suất khoảng 0,8, tỷ lệ positive thực tế xấp xỉ 80% trong điều kiện đánh giá phù hợp.

Calibration khác với khả năng xếp hạng. Một mô hình có ROC-AUC tốt chưa chắc xác suất dự đoán đã calibrated. Nếu quyết định dựa trên expected cost hoặc xác suất rủi ro, cần kiểm tra calibration bằng reliability diagram, Brier score hoặc log loss.

## 11. Phân loại đa lớp và averaging

### 11.1. Confusion matrix đa lớp

Với K lớp, confusion matrix có kích thước \(K\times K\). Hàng i chứa mẫu có nhãn thật i; cột j chứa mẫu được dự đoán là j.

Phần tử đường chéo là dự đoán đúng của từng lớp. Phần tử ngoài đường chéo cho biết lớp nào thường bị nhầm sang lớp nào.

Ví dụ ba lớp A, B, C:

| Thật / Dự đoán | A | B | C |
|---|---:|---:|---:|
| A | 45 | 4 | 1 |
| B | 7 | 35 | 8 |
| C | 2 | 5 | 43 |

Lớp B bị nhầm sang C nhiều hơn các lớp khác trong ví dụ. Đây là thông tin mà accuracy tổng thể không thể hiện.

### 11.2. Metric theo từng lớp

Với lớp k, coi k là positive và các lớp còn lại là negative:

- \(TP_k\): mẫu lớp k dự đoán đúng là k.
- \(FP_k\): mẫu thuộc lớp khác nhưng dự đoán là k.
- \(FN_k\): mẫu thật thuộc lớp k nhưng dự đoán thành lớp khác.
- \(TN_k\): các mẫu còn lại được phân loại ngoài k đúng theo cách nhìn one-vs-rest.

Từ đó tính precision, recall và F1 cho từng lớp. Việc này giúp tìm lớp có hiệu năng thấp dù accuracy tổng cao.

### 11.3. Macro average

Macro average tính metric riêng cho từng lớp rồi lấy trung bình không trọng số:

\[
MacroF1=\frac{1}{K}\sum_{k=1}^{K}F1_k.
\]

Mỗi lớp có trọng số ngang nhau, bất kể số mẫu. Macro-F1 hữu ích khi lớp hiếm cũng quan trọng như lớp phổ biến.

### 11.4. Weighted average

Weighted average lấy trung bình metric từng lớp theo support, tức số mẫu thật của lớp:

\[
WeightedF1=\sum_{k=1}^{K}
\frac{n_k}{N}F1_k.
\]

Lớp nhiều mẫu có ảnh hưởng lớn hơn. Weighted-F1 phản ánh hiệu năng theo phân bố dữ liệu nhưng có thể che giấu hiệu năng thấp ở lớp rất hiếm.

### 11.5. Micro average

Micro average cộng TP, FP, FN của tất cả lớp trước rồi mới tính metric:

\[
MicroPrecision=
\frac{\sum_k TP_k}{\sum_k(TP_k+FP_k)}.
\]

Micro recall và micro F1 được tính tương tự. Trong phân loại single-label đa lớp, mỗi mẫu chỉ có một nhãn thật và một nhãn dự đoán, micro-F1 bằng accuracy. Trong multi-label, một mẫu có thể có nhiều nhãn, nên micro-F1 có ý nghĩa khác và không bằng accuracy thông thường.

### 11.6. Chọn averaging

| Cách tính | Cách tổng hợp | Khi nào hữu ích? |
|---|---|---|
| Macro | Trung bình đều theo lớp | Muốn mỗi lớp có tầm quan trọng ngang nhau |
| Weighted | Trung bình theo support | Muốn phản ánh phân bố mẫu thực tế |
| Micro | Cộng đếm toàn cục rồi tính | Muốn đo hiệu quả tổng thể theo từng quyết định nhãn |

Khi báo cáo đa lớp, nên đưa confusion matrix, metric từng lớp và ít nhất một metric tổng hợp. Ghi rõ averaging để tránh so sánh sai.

## 12. Thực hành Python với scikit-learn

### 12.1. Chia dữ liệu và huấn luyện

Ví dụ dưới đây tạo dữ liệu phân loại mất cân bằng, chia train, validation và test có phân tầng. Pipeline đặt StandardScaler cùng Logistic Regression để preprocessing chỉ fit trên train:

```python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

X, y = make_classification(
    n_samples=4000,
    n_features=16,
    n_informative=7,
    n_redundant=3,
    weights=[0.92, 0.08],
    flip_y=0.01,
    random_state=31,
)

X_dev, X_test, y_dev, y_test = train_test_split(
    X, y,
    test_size=0.20,
    stratify=y,
    random_state=41,
)

X_train, X_val, y_train, y_val = train_test_split(
    X_dev, y_dev,
    test_size=0.25,
    stratify=y_dev,
    random_state=42,
)

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)
model.fit(X_train, y_train)
```

Ở ví dụ này, lớp 1 là positive. Trong bài toán thật, phải xác nhận ý nghĩa lớp 1 và cách chia dữ liệu theo nhóm hoặc thời gian nếu các mẫu không độc lập.

### 12.2. Tạo confusion matrix và metric

Ta đánh giá trước trên validation với threshold 0,5:

```python
from sklearn.metrics import (
    confusion_matrix,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    balanced_accuracy_score,
)

val_probability = model.predict_proba(X_val)[:, 1]
val_prediction = (val_probability >= 0.5).astype(int)

cm = confusion_matrix(
    y_val,
    val_prediction,
    labels=[0, 1],
)

tn, fp, fn, tp = cm.ravel()

print("Confusion matrix:\n", cm)
print("TN, FP, FN, TP:", tn, fp, fn, tp)
print("Accuracy:", accuracy_score(y_val, val_prediction))
print("Precision:", precision_score(
    y_val, val_prediction, zero_division=0
))
print("Recall:", recall_score(
    y_val, val_prediction, zero_division=0
))
print("F1:", f1_score(
    y_val, val_prediction, zero_division=0
))
print("Balanced accuracy:", balanced_accuracy_score(
    y_val, val_prediction
))
print(classification_report(
    y_val,
    val_prediction,
    labels=[0, 1],
    target_names=["negative", "positive"],
    zero_division=0,
))
```

Vì truyền labels=[0,1], ma trận có thứ tự [[TN, FP], [FN, TP]]. Nếu thay thứ tự labels, cách đọc các ô cũng đổi theo.

### 12.3. Chọn threshold trên validation

Giả sử nghiệp vụ yêu cầu recall ít nhất 90%. Ta khảo sát threshold trên validation và chọn threshold cao nhất vẫn đạt điều kiện recall; sau đó kiểm tra precision:

```python
from sklearn.metrics import precision_score, recall_score

thresholds = np.linspace(0.05, 0.95, 91)
candidates = []

for threshold in thresholds:
    prediction = (val_probability >= threshold).astype(int)
    precision = precision_score(
        y_val, prediction, zero_division=0
    )
    recall = recall_score(
        y_val, prediction, zero_division=0
    )
    if recall >= 0.90:
        candidates.append((threshold, precision, recall))

if not candidates:
    raise ValueError("No threshold satisfies the recall target")

chosen_threshold, chosen_precision, chosen_recall = max(
    candidates,
    key=lambda item: item[0],
)

print("Chosen threshold:", chosen_threshold)
print("Validation precision:", chosen_precision)
print("Validation recall:", chosen_recall)
```

Đây chỉ là một quy tắc chọn threshold. Nếu nghiệp vụ có chi phí FP/FN cụ thể, nên tính expected cost trên validation thay vì dùng recall constraint. Ngưỡng đã chọn phải được khóa trước khi đánh giá test.

### 12.4. Đánh giá cuối trên test

Sau khi khóa mô hình và threshold, đánh giá trên test:

```python
from sklearn.metrics import confusion_matrix, classification_report

test_probability = model.predict_proba(X_test)[:, 1]
test_prediction = (
    test_probability >= chosen_threshold
).astype(int)

test_cm = confusion_matrix(
    y_test,
    test_prediction,
    labels=[0, 1],
)

print("Fixed test confusion matrix:\n", test_cm)
print(classification_report(
    y_test,
    test_prediction,
    labels=[0, 1],
    target_names=["negative", "positive"],
    zero_division=0,
))
```

Không điều chỉnh threshold hoặc mô hình sau khi xem kết quả test rồi tiếp tục báo cáo cùng test như đánh giá độc lập. Nếu dùng test để ra quyết định phát triển, cần một tập test mới để có đánh giá cuối không thiên lệch.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ báo cáo accuracy | Che giấu việc bỏ sót lớp hiếm | Báo confusion matrix và metric theo lớp |
| Không nói rõ positive class | Precision/recall khó diễn giải | Ghi rõ nhãn positive |
| Đảo hàng và cột confusion matrix | Đọc nhầm FP thành FN hoặc ngược lại | Ghi quy ước true rows, predicted columns |
| Gọi precision là recall | Hiểu sai loại lỗi | Precision xét dự đoán positive; recall xét positive thật |
| Cho rằng F1 dùng TN | Đánh giá sai ý nghĩa metric | Nhớ F1 chỉ dùng TP, FP, FN |
| Dùng macro và weighted như nhau | Che giấu khác biệt lớp hiếm | Ghi rõ averaging |
| Chọn threshold trên test | Leakage từ test vào quyết định | Chọn threshold trên validation |
| So sánh metric ở threshold khác nhau mà không nói rõ | So sánh không tương đương | Báo threshold và mục tiêu chọn |
| Chỉ dùng ROC-AUC cho lớp cực hiếm | Không thấy gánh nặng cảnh báo | Xem thêm PR curve, AP và số FP |
| Xem xác suất là đã calibrated | Quyết định theo rủi ro sai lệch | Kiểm tra calibration riêng |
| Bỏ qua zero_division | Metric có thể không xác định | Ghi rõ chính sách xử lý |
| Dùng random split cho dữ liệu có nhóm/thời gian | Đánh giá lạc quan do leakage | Group split hoặc chronological split |

## 14. Bài tập tự luyện

**Bài 1 — Đọc confusion matrix.** Một mô hình phát hiện lỗi sản phẩm có TP=80, FP=20, FN=40 và TN=860. Tính tổng số mẫu và viết ma trận theo quy ước hàng là nhãn thật, cột là nhãn dự đoán.

**Bài 2 — Accuracy.** Với số liệu Bài 1, tính accuracy. Vì sao chỉ số này chưa đủ để kết luận mô hình tốt?

**Bài 3 — Precision và recall.** Tính precision và recall. Diễn giải hai con số trong bối cảnh phát hiện lỗi sản phẩm.

**Bài 4 — Specificity và FPR.** Tính specificity và false positive rate. Giải thích ý nghĩa của từng chỉ số.

**Bài 5 — F1.** Tính F1 từ precision và recall của Bài 3. Vì sao F1 thấp hơn trung bình cộng của hai chỉ số trong trường hợp này?

**Bài 6 — Dữ liệu mất cân bằng.** Có 9.900 mẫu negative và 100 mẫu positive. Một mô hình luôn dự đoán negative đạt accuracy bao nhiêu và recall positive bao nhiêu?

**Bài 7 — Threshold.** Nếu giảm threshold, vì sao recall thường tăng và precision có thể giảm? Nêu một trường hợp doanh nghiệp chấp nhận trade-off đó.

**Bài 8 — Averaging.** Một bộ phân loại ba lớp có 900 mẫu lớp A, 90 mẫu lớp B và 10 mẫu lớp C. Macro-F1 và weighted-F1 phản ánh điều gì khác nhau?

**Bài 9 — Chọn metric.** Trong sàng lọc ban đầu, bỏ sót ca bệnh có hậu quả nghiêm trọng. Nên ưu tiên metric nào và cần theo dõi thêm điều gì?

**Bài 10 — Quy trình đánh giá.** Mô tả cách fit mô hình, chọn threshold và đánh giá test mà không dùng thông tin test trong quá trình lựa chọn.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Tổng mẫu \(N=80+20+40+860=1000\). Ma trận là \(\begin{bmatrix}860&20\\40&80\end{bmatrix}\).
2. Accuracy = (80+860)/1000 = 0,94 hay 94%. Chỉ số này chưa cho biết còn bỏ sót 40 sản phẩm lỗi.
3. Precision = 80/(80+20)=0,80. Trong sản phẩm bị gắn cờ lỗi, 80% thật sự lỗi. Recall = 80/(80+40)=0,667. Mô hình phát hiện khoảng 66,7% sản phẩm lỗi.
4. Specificity = 860/(860+20) ≈ 0,9773. FPR = 20/(860+20) ≈ 0,0227. Khoảng 2,27% sản phẩm tốt bị cảnh báo nhầm.
5. F1 = 2(0,80)(0,667)/(0,80+0,667) ≈ 0,727. Trung bình điều hòa bị kéo xuống mạnh hơn khi một thành phần thấp.
6. Accuracy = 9.900/10.000 = 99%; recall positive = 0 vì không phát hiện mẫu positive nào.
7. Threshold thấp đánh dấu nhiều mẫu hơn là positive, thường giảm FN nhưng tăng FP. Có thể chấp nhận khi ưu tiên không bỏ sót lỗi nghiêm trọng và có đủ nguồn lực kiểm tra cảnh báo.
8. Macro-F1 cho mỗi lớp trọng số ngang nhau; weighted-F1 bị lớp A chi phối do có nhiều mẫu hơn.
9. Ưu tiên recall/sensitivity hoặc ràng buộc recall tối thiểu; đồng thời theo dõi precision, số false positive, specificity và khả năng xác nhận tiếp theo.
10. Tách train/validation/test trước; fit preprocessing và mô hình trên train; dùng validation để chọn threshold theo metric/chi phí đã định; khóa cấu hình; đánh giá một lần trên test và không điều chỉnh dựa trên kết quả test.

</details>

## 15. Tổng kết

Confusion matrix phân rã dự đoán thành TP, TN, FP và FN, giúp thấy mô hình mắc loại lỗi nào. Accuracy đo tỷ lệ đúng tổng thể; precision đo độ tin cậy của dự đoán positive; recall đo tỷ lệ positive thật được phát hiện; specificity đo khả năng nhận diện negative; F1 cân bằng precision và recall bằng trung bình điều hòa.

Khi dữ liệu mất cân bằng, accuracy có thể rất cao dù mô hình bỏ sót lớp hiếm. Hãy xem confusion matrix, metric theo lớp, balanced accuracy, macro-F1 hoặc PR-AUC tùy mục tiêu. Với phân loại đa lớp, cần ghi rõ macro, micro hay weighted averaging.

Threshold quyết định điểm cân bằng giữa false positive và false negative. Chọn threshold trên validation theo chi phí hoặc ràng buộc nghiệp vụ, khóa quyết định rồi mới đánh giá test. Cuối cùng, metric chỉ có ý nghĩa khi positive class, split dữ liệu, threshold và cách xử lý các trường hợp không xác định được công bố rõ ràng.
