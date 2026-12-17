# Lựa chọn metric và threshold theo mục tiêu của lớp thiểu số

## 1. Vì sao accuracy thường không đủ cho dữ liệu mất cân bằng?

Trong bài toán phân loại, lớp thiểu số thường là lớp quan trọng cần phát hiện: gian lận, bệnh hiếm, lỗi thiết bị, xâm nhập mạng hoặc khách hàng có nguy cơ rời bỏ. Tỷ lệ mẫu của lớp này có thể rất nhỏ so với lớp đa số.

Giả sử 10.000 giao dịch có 100 giao dịch gian lận và 9.900 giao dịch hợp lệ. Một mô hình dự đoán tất cả giao dịch đều hợp lệ sẽ đạt accuracy:

\[
Accuracy=\frac{9900}{10000}=99\%.
\]

Nhưng mô hình không phát hiện được bất kỳ giao dịch gian lận nào. Recall của lớp gian lận bằng 0. Nếu mục tiêu là phát hiện gian lận, accuracy 99% không phản ánh chất lượng cần thiết.

Vì vậy, đánh giá dữ liệu mất cân bằng phải trả lời các câu hỏi cụ thể:

- Mô hình bỏ sót bao nhiêu mẫu thuộc lớp thiểu số?
- Trong số các cảnh báo, có bao nhiêu cảnh báo đúng?
- Khả năng phát hiện lớp thiểu số có đạt mức tối thiểu không?
- Số cảnh báo sai có vượt quá khả năng xử lý của con người không?
- Chi phí false negative và false positive khác nhau như thế nào?
- Ngưỡng chuyển xác suất thành nhãn nên được đặt ở đâu?

**Metric** đo một khía cạnh hiệu năng. **Threshold** quyết định score hoặc xác suất được chuyển thành nhãn hành động. Chọn metric và threshold cần bắt đầu từ mục tiêu vận hành, không phải mặc định dùng accuracy và ngưỡng 0,5.

Trong mô-đun **AI_MACHINE_LEARNING**, bài học này giúp chuyển kết quả mô hình thành quyết định có thể đánh giá được, đặc biệt khi lớp thiểu số mang rủi ro hoặc chi phí lớn.

Sau bài học, bạn có thể:

- Đọc confusion matrix khi lớp dương tính là lớp thiểu số.
- Tính precision, recall, specificity, F1, F-beta, balanced accuracy, G-mean và MCC.
- Phân biệt ROC-AUC, PR-AUC và Average Precision.
- Giải thích tác động của prevalence lên precision.
- Chọn metric theo chi phí bỏ sót, cảnh báo sai và năng lực xử lý.
- Chọn threshold bằng validation theo F-beta hoặc ràng buộc nghiệp vụ.
- Hiểu khi nào cần calibration trước khi dùng threshold theo chi phí xác suất.
- Phân biệt class weighting, resampling và threshold tuning.
- Đánh giá lớp thiểu số trong bài toán đa lớp.
- Xây dựng quy trình Python không rò rỉ dữ liệu và đánh giá trên test độc lập.

## 2. Confusion matrix và lớp thiểu số

### 2.1. Xác định lớp dương tính

Trong phân loại nhị phân, ta thường quy ước:

- Positive (lớp dương tính): sự kiện cần phát hiện, thường là lớp thiểu số.
- Negative (lớp âm tính): lớp còn lại.

Quy ước này phải được xác định rõ trước khi tính metric. Nếu lớp thiểu số được mã hóa là 0 thay vì 1, cần chỉ định nhãn positive tương ứng trong thư viện đánh giá.

### 2.2. Bốn thành phần của confusion matrix

|  | Dự đoán positive | Dự đoán negative |
| --- | --- | --- |
| Thực tế positive | True Positive (TP) | False Negative (FN) |
| Thực tế negative | False Positive (FP) | True Negative (TN) |

- **TP:** phát hiện đúng một mẫu thuộc lớp thiểu số.
- **FN:** bỏ sót một mẫu thuộc lớp thiểu số.
- **FP:** cảnh báo nhầm một mẫu thuộc lớp đa số.
- **TN:** nhận diện đúng một mẫu thuộc lớp đa số.

Trong phát hiện bệnh, FN có thể là người bệnh không được cảnh báo; FP có thể là người khỏe mạnh phải làm thêm xét nghiệm. Hai loại lỗi có thể có chi phí rất khác nhau.

### 2.3. Ví dụ

Một hệ thống phát hiện lỗi có kết quả:

| Thành phần | Số mẫu |
| --- | ---: |
| TP | 72 |
| FN | 28 |
| FP | 90 |
| TN | 9.810 |
| Tổng | 10.000 |

Có 100 mẫu lỗi thật. Hệ thống phát hiện đúng 72 mẫu và bỏ sót 28 mẫu. Hệ thống cũng tạo ra 90 cảnh báo sai.

Từ confusion matrix, ta có thể tính các metric theo từng mục tiêu thay vì chỉ nhìn tổng số dự đoán đúng.

## 3. Các metric quan trọng cho lớp thiểu số

### 3.1. Precision

Precision trả lời: trong tất cả mẫu được dự đoán là positive, tỷ lệ nào thực sự positive?

\[
\boxed{
Precision=\frac{TP}{TP+FP}
}
\]

Precision cao nghĩa là cảnh báo ít bị sai. Metric này quan trọng khi:

- Mỗi cảnh báo cần chuyên gia xử lý.
- Can thiệp nhầm gây chi phí cao.
- Số lượng cảnh báo mỗi ngày bị giới hạn.
- Người dùng mất niềm tin nếu hệ thống báo động quá nhiều.

Precision không cho biết mô hình bỏ sót bao nhiêu positive. Một mô hình chỉ phát ra vài cảnh báo rất chắc chắn có thể precision cao nhưng recall thấp.

### 3.2. Recall, Sensitivity và True Positive Rate

Recall đo tỷ lệ mẫu positive thật được phát hiện:

\[
\boxed{
Recall=Sensitivity=TPR=\frac{TP}{TP+FN}
}
\]

Recall cao nghĩa là ít bỏ sót lớp thiểu số. Nó thường quan trọng khi:

- Bỏ sót bệnh hoặc lỗi có hậu quả nghiêm trọng.
- Cần sàng lọc để không bỏ qua nhiều trường hợp nguy hiểm.
- Có thể chấp nhận nhiều cảnh báo sai hơn để phát hiện phần lớn sự kiện.

Recall không xét số FP. Nếu mô hình dự đoán gần như mọi mẫu là positive, recall có thể rất cao nhưng precision có thể rất thấp.

### 3.3. Specificity và False Positive Rate

Specificity đo tỷ lệ mẫu negative được nhận diện đúng:

\[
\boxed{
Specificity=TNR=\frac{TN}{TN+FP}
}
\]

False Positive Rate là:

\[
\boxed{
FPR=\frac{FP}{FP+TN}=1-Specificity
}
\]

Specificity cao giúp hạn chế cảnh báo sai trên lớp đa số. Trong một hệ thống cảnh báo, FPR nhỏ vẫn có thể tạo ra nhiều FP tuyệt đối khi số mẫu negative rất lớn.

Ví dụ, FPR chỉ 1% trên 100.000 mẫu negative vẫn tạo khoảng 1.000 cảnh báo sai.

### 3.4. False Negative Rate

False Negative Rate là tỷ lệ positive bị bỏ sót:

\[
\boxed{
FNR=\frac{FN}{FN+TP}=1-Recall
}
\]

Nếu mục tiêu là giảm bỏ sót, có thể đặt yêu cầu FNR tối đa hoặc Recall tối thiểu.

### 3.5. F1-score

F1 là trung bình điều hòa của precision và recall:

\[
\boxed{
F1=
2\cdot
\frac{Precision\cdot Recall}
{Precision+Recall}
}
\]

F1 cao khi cả precision và recall đều cao. Do là trung bình điều hòa, một giá trị thấp trong hai metric sẽ kéo F1 xuống đáng kể.

F1 không tính TN trực tiếp và không thể hiện đầy đủ chi phí nghiệp vụ. Nếu lớp thiểu số rất quan trọng, F1 có thể hữu ích nhưng không phải lúc nào cũng là metric đủ để chọn mô hình.

### 3.6. F-beta

F-beta cho phép điều chỉnh mức ưu tiên giữa recall và precision:

\[
\boxed{
F_\beta=
(1+\beta^2)
\frac{Precision\cdot Recall}
{\beta^2 Precision+Recall}
}
\]

- \(\beta=1\): F1, cân bằng precision và recall theo công thức.
- \(\beta>1\): ưu tiên recall.
- \(\beta<1\): ưu tiên precision.

Ví dụ:

- F2 phù hợp khi muốn giảm bỏ sót và chấp nhận thêm cảnh báo sai.
- F0.5 phù hợp khi cảnh báo sai đắt đỏ và cần precision cao.

F-beta vẫn không thay thế việc xác định chi phí thực tế. Hệ số beta là cách đặt trọng số metric, không phải tự động tương đương với tỷ lệ chi phí false negative/false positive trong mọi bài toán.

### 3.7. Balanced accuracy

Balanced accuracy là trung bình recall của từng lớp trong phân loại nhị phân:

\[
\boxed{
BalancedAccuracy=
\frac{Sensitivity+Specificity}{2}
}
\]

Nó cân bằng đóng góp của hai lớp, thay vì để lớp đa số chi phối accuracy.

Nếu mô hình dự đoán tất cả mẫu là negative:

- Sensitivity = 0.
- Specificity = 1.
- Balanced accuracy = 0,5.

Điều này phản ánh mô hình không phân biệt được hai lớp tốt hơn mức ngẫu nhiên theo cách đo này.

### 3.8. G-mean

G-mean trong phân loại nhị phân thường được định nghĩa:

\[
\boxed{
GMean=\sqrt{Sensitivity\cdot Specificity}
}
\]

G-mean khuyến khích mô hình có hiệu năng tốt đồng thời ở cả positive và negative. Nếu một trong hai thành phần bằng 0, G-mean bằng 0.

### 3.9. Matthews Correlation Coefficient (MCC)

MCC sử dụng cả bốn thành phần confusion matrix:

\[
\boxed{
MCC=
\frac{TP\cdot TN-FP\cdot FN}
{\sqrt{
(TP+FP)(TP+FN)(TN+FP)(TN+FN)
}}
}
\]

MCC có miền giá trị từ -1 đến 1:

- 1: dự đoán hoàn hảo.
- 0: không có tương quan giữa dự đoán và nhãn thật theo metric này.
- -1: dự đoán ngược hoàn toàn.

MCC hữu ích khi cần một metric tổng hợp sử dụng cả hai lớp. Nếu một mẫu số bằng 0 do mô hình hoặc nhãn chỉ có một lớp, MCC không xác định theo công thức; thư viện có thể trả về giá trị quy ước, cần kiểm tra cách xử lý.

### 3.10. Ví dụ tính metric

Với TP = 72, FN = 28, FP = 90, TN = 9.810:

\[
Precision=\frac{72}{72+90}\approx0,444.
\]

\[
Recall=\frac{72}{72+28}=0,72.
\]

\[
Specificity=\frac{9810}{9810+90}=0,991.
\]

\[
F1\approx
2\cdot\frac{0,444\cdot0,72}{0,444+0,72}
\approx0,55.
\]

\[
BalancedAccuracy=
\frac{0,72+0,991}{2}
\approx0,856.
\]

Mô hình phát hiện được 72% lỗi, nhưng chưa đến một nửa cảnh báo là đúng. Nếu mỗi cảnh báo cần kiểm tra thủ công, số FP có thể là vấn đề vận hành dù specificity gần 99%.

## 4. Vì sao prevalence ảnh hưởng precision?

### 4.1. Prevalence là gì?

Prevalence là tỷ lệ positive trong quần thể:

\[
\pi=P(Y=1).
\]

Với dữ liệu mất cân bằng, \(\pi\) thường nhỏ. Precision phụ thuộc không chỉ vào TPR và FPR mà còn vào prevalence:

\[
\boxed{
Precision=
\frac{TPR\cdot\pi}
{TPR\cdot\pi+FPR\cdot(1-\pi)}
}
\]

Công thức cho thấy ngay cả khi TPR và FPR giữ nguyên, precision có thể giảm mạnh khi prevalence giảm.

### 4.2. Ví dụ sự kiện hiếm

Giả sử:

- Prevalence = 0,1% (\(\pi=0,001\)).
- TPR = 90%.
- FPR = 1%.

Trong 100.000 mẫu:

- Có 100 positive.
- Mô hình phát hiện khoảng 90 positive.
- Có 99.900 negative.
- FPR 1% tạo khoảng 999 FP.

Precision:

\[
\frac{90}{90+999}\approx0,083.
\]

Chỉ khoảng 8,3% cảnh báo là đúng, dù TPR đạt 90% và FPR chỉ 1%.

Đây là lý do cần tính số FP tuyệt đối và precision khi triển khai trên quần thể có prevalence rất thấp.

### 4.3. Accuracy paradox

Khi lớp positive hiếm, dự đoán toàn bộ là negative có thể tạo accuracy rất cao. Vì vậy, accuracy cần được báo cáo cùng confusion matrix và metric theo lớp.

Accuracy không vô dụng trong mọi tình huống, nhưng không nên dùng một mình để đánh giá hệ thống phát hiện lớp thiểu số.

## 5. ROC-AUC và Precision-Recall

### 5.1. ROC curve

ROC curve biểu diễn:

- Trục hoành: False Positive Rate.
- Trục tung: True Positive Rate.

Mỗi điểm ứng với một threshold. ROC-AUC đo khả năng xếp hạng một mẫu positive cao hơn một mẫu negative.

Ưu điểm:

- Đánh giá thứ hạng trên nhiều threshold.
- Không khóa mô hình vào một threshold duy nhất.
- Có cách diễn giải xác suất xếp hạng.

Hạn chế trong dữ liệu rất mất cân bằng: FPR có mẫu số là số negative rất lớn. FPR nhỏ có thể vẫn tương ứng với nhiều FP tuyệt đối.

ROC-AUC cũng không cho biết threshold nào phù hợp với năng lực xử lý hoặc chi phí nghiệp vụ.

### 5.2. Precision-Recall curve

Precision-Recall curve biểu diễn:

- Trục hoành: Recall.
- Trục tung: Precision.

Nó tập trung vào chất lượng phát hiện positive. Khi positive là lớp hiếm và là lớp quan tâm, PR curve thường cho thấy rõ trade-off giữa số mẫu phát hiện được và tỷ lệ cảnh báo đúng.

Baseline precision của mô hình không có khả năng phân biệt, nếu dự đoán theo thứ hạng ngẫu nhiên, xấp xỉ prevalence của positive trong tập đánh giá.

### 5.3. PR-AUC và Average Precision

Tên gọi PR-AUC có thể được dùng cho nhiều cách tính diện tích dưới đường Precision-Recall. Average Precision (AP) trong scikit-learn thường được tính theo tổng precision tại các mức recall tăng, có trọng số theo bước tăng recall:

\[
AP=\sum_n(R_n-R_{n-1})P_n.
\]

AP không nhất thiết bằng diện tích hình thang (trapezoidal area) của các điểm PR. Khi báo cáo, cần nêu rõ đang dùng Average Precision hay cách tính PR-AUC nào.

### 5.4. Chọn ROC-AUC hay PR-AUC?

| Tình huống | Metric nên xem |
| --- | --- |
| Cần đánh giá khả năng xếp hạng tổng thể | ROC-AUC |
| Positive rất hiếm và là lớp quan tâm | PR-AUC / Average Precision |
| Cần biết tỷ lệ cảnh báo đúng tại một threshold | Precision |
| Cần biết tỷ lệ positive được phát hiện | Recall |
| Cần cân bằng precision và recall | F1 hoặc F-beta |
| Cần xem hiệu năng cân bằng hai lớp | Balanced accuracy, G-mean |
| Cần metric tổng hợp từ cả bốn ô confusion matrix | MCC |

Không có metric duy nhất phù hợp mọi tình huống. Nên chọn metric chính theo quyết định thực tế và báo cáo thêm metric bổ trợ để tránh che giấu một loại lỗi quan trọng.

## 6. Chọn metric theo mục tiêu của lớp thiểu số

### 6.1. Khi bỏ sót positive rất đắt

Ví dụ: sàng lọc bệnh nghiêm trọng hoặc phát hiện lỗi có nguy cơ gây tai nạn.

Ưu tiên có thể là:

- Recall cao.
- FNR thấp.
- F-beta với beta lớn hơn 1.
- PR curve để quan sát precision phải đánh đổi khi tăng recall.

Tuy nhiên, không nên tối đa hóa recall bằng cách cảnh báo tất cả mẫu nếu năng lực xử lý có giới hạn. Cần đặt thêm giới hạn FP hoặc số cảnh báo.

### 6.2. Khi cảnh báo sai rất đắt

Ví dụ: mỗi cảnh báo yêu cầu dừng dây chuyền sản xuất hoặc kiểm tra chuyên sâu.

Ưu tiên có thể là:

- Precision cao.
- Specificity cao hoặc FPR thấp.
- F-beta với beta nhỏ hơn 1.
- Giới hạn số cảnh báo tối đa.

Cần kiểm tra recall để bảo đảm mô hình không bỏ sót quá nhiều trường hợp quan trọng.

### 6.3. Khi cần cân bằng hai loại lỗi

Có thể xem:

- F1.
- Balanced accuracy.
- G-mean.
- MCC.

Các metric này có cách kết hợp khác nhau. Chúng không mã hóa chính xác chi phí thực tế nếu chi phí FP và FN khác nhau mạnh.

### 6.4. Khi có giới hạn năng lực xử lý

Nếu nhóm vận hành chỉ xử lý được 200 cảnh báo mỗi ngày, mục tiêu có thể là:

- Chọn threshold sao cho số cảnh báo trung bình không vượt năng lực.
- Tối đa hóa recall trong giới hạn số cảnh báo.
- Tối đa hóa precision tại top-K.
- Đánh giá tỷ lệ positive trong top-K.

Đây là bài toán xếp hạng có ràng buộc vận hành. Threshold có thể thay đổi theo số lượng mẫu trong ngày hoặc capacity, vì vậy cần kiểm tra tính ổn định.

### 6.5. Ma trận lựa chọn ban đầu

| Mục tiêu | Metric chính có thể dùng | Metric kiểm tra kèm |
| --- | --- | --- |
| Giảm bỏ sót | Recall hoặc F2 | Precision, FP tuyệt đối |
| Giảm cảnh báo sai | Precision hoặc F0.5 | Recall, FPR |
| Cân bằng hai lớp | Balanced accuracy hoặc G-mean | Per-class recall |
| Cần metric tổng hợp cân bằng | MCC | Confusion matrix |
| Positive hiếm, cần xếp hạng | Average Precision | ROC-AUC, precision tại recall mục tiêu |
| Giới hạn số cảnh báo | Precision/Recall tại top-K hoặc capacity | Recall@K, số FP |

## 7. Threshold là gì và vì sao 0,5 không phải mặc định tối ưu?

### 7.1. Chuyển xác suất thành nhãn

Mô hình tạo score hoặc xác suất \(p(x)\). Ta dùng threshold \(t\):

\[
\boxed{
\hat y=
\begin{cases}
1,&p(x)\geq t,\\
0,&p(x)<t.
\end{cases}
}
\]

Threshold thay đổi số TP, FP, FN và TN. Khi giảm threshold:

- Nhiều mẫu được dự đoán positive hơn.
- Recall thường tăng hoặc giữ nguyên.
- FP thường tăng.
- Precision có thể giảm.

Khi tăng threshold, thường xảy ra chiều ngược lại.

### 7.2. Vì sao threshold 0,5 thường không phù hợp?

Ngưỡng 0,5 chỉ có ý nghĩa tối ưu trong một số điều kiện cụ thể, chẳng hạn xác suất đã calibrated và chi phí phân loại hai phía bằng nhau, không có thêm ràng buộc hoặc chi phí can thiệp.

Trong dữ liệu mất cân bằng:

- Positive có thể hiếm.
- Chi phí FN có thể cao hơn FP.
- Mô hình có thể chưa calibrated.
- Năng lực xử lý cảnh báo có thể giới hạn.

Vì vậy, threshold cần được chọn trên validation theo mục tiêu.

### 7.3. Threshold làm thay đổi metric tại một điểm

ROC-AUC và AP đánh giá thứ hạng trên nhiều threshold. Khi đổi threshold, các metric như precision, recall, F1 và confusion matrix thay đổi.

Nếu chỉ báo ROC-AUC mà không nêu threshold, ta chưa biết hệ thống sẽ tạo bao nhiêu cảnh báo và bỏ sót bao nhiêu positive khi vận hành.

## 8. Các chiến lược chọn threshold

### 8.1. Tối đa hóa F-beta

Nếu muốn ưu tiên recall, có thể chọn threshold tối đa hóa F2 trên validation:

\[
t^*=\arg\max_t F_2(t).
\]

Nếu muốn cân bằng precision và recall, dùng F1. Nếu muốn ưu tiên precision, có thể dùng F0.5.

Việc tối ưu F-beta là một tiêu chí lựa chọn; không bảo đảm tối ưu chi phí tiền tệ thực tế nếu beta không phản ánh đúng chi phí.

### 8.2. Tối đa hóa recall với precision tối thiểu

Ví dụ yêu cầu:

\[
Precision(t)\geq0,8.
\]

Trong các threshold thỏa điều kiện, chọn threshold có recall cao nhất:

\[
t^*=
\arg\max_{t:Precision(t)\geq0,8}Recall(t).
\]

Cách này phù hợp khi hệ thống cần cảnh báo đúng ít nhất 80% để nhóm vận hành chấp nhận.

Nếu không threshold nào đạt precision tối thiểu, cần báo rõ rằng mô hình hiện tại chưa đáp ứng yêu cầu. Không nên âm thầm hạ tiêu chuẩn sau khi xem test.

### 8.3. Tối đa hóa precision với recall tối thiểu

Nếu cần phát hiện ít nhất 90% trường hợp:

\[
Recall(t)\geq0,9.
\]

Ta có thể chọn threshold có precision cao nhất trong tập threshold thỏa điều kiện. Điều này phù hợp với các hệ thống sàng lọc mà bỏ sót quá nhiều là không thể chấp nhận.

### 8.4. Chọn theo chi phí kỳ vọng

Giả sử:

- \(C_{FP}\): chi phí một false positive.
- \(C_{FN}\): chi phí một false negative.
- \(p\): xác suất positive đã được calibrated.

Chi phí kỳ vọng nếu dự đoán positive:

\[
Cost(+\mid p)=(1-p)C_{FP}.
\]

Chi phí kỳ vọng nếu dự đoán negative:

\[
Cost(-\mid p)=pC_{FN}.
\]

Chọn positive khi:

\[
(1-p)C_{FP}<pC_{FN}.
\]

Suy ra threshold:

\[
\boxed{
t^*=\frac{C_{FP}}{C_{FP}+C_{FN}}
}
\]

Nếu \(C_{FN}\) lớn hơn nhiều so với \(C_{FP}\), threshold giảm để ưu tiên phát hiện positive.

Công thức này giả định:

- Xác suất \(p\) calibrated cho quần thể triển khai.
- Chi phí FP và FN cố định.
- Chỉ có hai hành động positive/negative.
- Không có chi phí can thiệp hoặc ràng buộc bổ sung chưa được mô hình hóa.

Nếu có chi phí kiểm tra, lợi ích phát hiện sớm, capacity hoặc nhiều hành động, cần xây dựng expected utility/cost đầy đủ thay vì dùng công thức đơn giản.

### 8.5. Youden's J

Một lựa chọn threshold khác là tối đa hóa:

\[
J=Sensitivity+Specificity-1.
\]

Youden's J cân bằng TPR và TNR theo cách cộng. Nó không trực tiếp phản ánh prevalence hoặc chi phí tuyệt đối, vì vậy không nên mặc định là tối ưu cho mọi bài toán mất cân bằng.

### 8.6. Threshold theo top-K hoặc capacity

Nếu chỉ có thể xử lý K cảnh báo:

1. Xếp mẫu theo score giảm dần.
2. Chọn K mẫu đầu.
3. Đo precision@K và recall@K.
4. Theo dõi số mẫu thực tế được chuyển cho đội vận hành.

Cách này phù hợp khi capacity cố định hơn là threshold cố định. Nếu số lượng mẫu đầu vào biến động, threshold tương ứng có thể thay đổi theo ngày.

## 9. Calibration và threshold theo chi phí

### 9.1. Threshold theo metric không nhất thiết cần xác suất calibrated

Nếu chọn threshold để tối đa F1 hoặc F2 trên validation, ta chỉ cần score có thứ tự phù hợp và đánh giá đúng trên dữ liệu validation đại diện. Xác suất chưa calibrated vẫn có thể hữu ích cho mục tiêu này.

Tuy nhiên, threshold được chọn theo F-beta là threshold thực nghiệm, có thể thay đổi khi prevalence hoặc phân phối dữ liệu thay đổi.

### 9.2. Threshold theo chi phí cần xác suất đáng tin

Công thức:

\[
t^*=\frac{C_{FP}}{C_{FP}+C_{FN}}
\]

dựa trên xác suất positive có ý nghĩa thực tế. Nếu mô hình dự đoán 0,8 nhưng tần suất xảy ra chỉ 0,4, chi phí kỳ vọng tính từ 0,8 sẽ sai.

Trong trường hợp này, cần đánh giá và có thể hiệu chỉnh xác suất bằng calibration set độc lập hoặc dự báo out-of-fold trước khi dùng expected cost.

### 9.3. Calibration và discrimination là hai việc khác nhau

Calibration sửa độ lớn xác suất. Discrimination phản ánh khả năng xếp hạng. Một phép hiệu chỉnh đơn điệu có thể thay đổi threshold tương ứng mà vẫn giữ thứ hạng, nhưng không tạo ra thông tin phân biệt mới.

Nếu mô hình không xếp hạng được positive cao hơn negative, chỉ hiệu chỉnh xác suất không thể giải quyết vấn đề discrimination.

## 10. Class weighting, resampling và threshold tuning

Ba kỹ thuật này thường bị nhầm là cùng một việc.

### 10.1. Class weighting

Class weighting tăng trọng số loss cho lớp thiểu số:

\[
\mathcal{L}
=
\sum_{i=1}^{n}w_{y_i}\ell_i.
\]

Mục đích là làm lỗi trên lớp thiểu số có ảnh hưởng lớn hơn trong quá trình fit.

Class weighting thay đổi objective huấn luyện và có thể làm thay đổi score/xác suất. Xác suất đầu ra có thể cần calibration trước khi diễn giải như xác suất thực tế.

### 10.2. Resampling

Các phương pháp thường gặp:

- Random oversampling: lấy mẫu lặp lại từ lớp thiểu số.
- Random undersampling: giảm mẫu lớp đa số.
- SMOTE: tạo mẫu tổng hợp dựa trên láng giềng của lớp thiểu số.
- Các biến thể như Borderline-SMOTE hoặc SMOTE-NC tùy loại dữ liệu.

Resampling thay đổi phân phối dữ liệu mà mô hình nhìn thấy khi fit. Nó phải được thực hiện chỉ trên training fold.

Không được oversample toàn bộ dữ liệu trước khi chia train/test vì các bản sao hoặc mẫu tổng hợp liên quan có thể lọt sang test, tạo leakage.

### 10.3. Threshold tuning

Threshold tuning thay đổi quy tắc chuyển score thành nhãn sau khi mô hình đã tạo score. Nó không tự thay đổi tham số đã học của classifier.

Có thể kết hợp:

1. Class weighting hoặc resampling để giúp mô hình học tín hiệu lớp thiểu số.
2. Calibration để xác suất phản ánh prevalence triển khai.
3. Threshold tuning để đáp ứng chi phí hoặc ràng buộc.

Cần so sánh từng bước trên cùng validation protocol để biết kỹ thuật nào thực sự có ích.

## 11. Đánh giá phân loại đa lớp có lớp thiểu số

### 11.1. One-vs-rest

Với C lớp, có thể đánh giá từng lớp theo cách one-vs-rest:

- Lớp đang xét là positive.
- Tất cả lớp còn lại là negative.
- Tính precision, recall, F1 hoặc AP cho từng lớp.

Cách này giúp nhìn thấy lớp hiếm bị bỏ sót dù accuracy tổng thể cao.

### 11.2. Macro, micro và weighted average

- **Macro average:** tính metric riêng từng lớp rồi lấy trung bình đều. Mỗi lớp có trọng số như nhau.
- **Weighted average:** lấy trung bình theo số mẫu mỗi lớp. Lớp đa số có trọng số lớn hơn.
- **Micro average:** cộng TP, FP, FN trên các lớp rồi tính metric. Trong phân loại một nhãn, micro metric thường bị chi phối bởi lớp phổ biến.

Nếu quan tâm lớp thiểu số, cần báo cáo per-class recall/precision và macro average. Weighted average có thể trông tốt dù lớp hiếm hoạt động kém.

### 11.3. Threshold đa lớp

Mặc định argmax chọn lớp có xác suất cao nhất. Điều này phù hợp khi các lớp loại trừ lẫn nhau và chi phí sai nhãn được xem tương tự.

Nếu lớp thiểu số có chi phí bỏ sót khác biệt, có thể cần policy riêng:

- Threshold one-vs-rest cho từng lớp.
- Ưu tiên lớp nguy cơ cao khi vượt ngưỡng.
- Chuyển sang trạng thái cần xem xét thủ công nếu không lớp nào vượt ngưỡng.
- Dùng expected cost matrix để chọn hành động.

Các threshold độc lập có thể dẫn đến không lớp nào hoặc nhiều lớp cùng vượt ngưỡng. Cần định nghĩa quy tắc xử lý xung đột trước triển khai.

## 12. Ví dụ Python: chọn threshold theo F2 trên validation

Ví dụ sau tạo dữ liệu nhị phân mất cân bằng, huấn luyện Logistic Regression, chọn threshold tối đa F2 trên validation rồi đánh giá đúng một lần trên test.

~~~python
import numpy as np

from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    fbeta_score,
    matthews_corrcoef,
    precision_recall_curve,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=8000,
    n_features=25,
    n_informative=8,
    n_redundant=5,
    weights=[0.97, 0.03],
    class_sep=0.9,
    random_state=17,
)

# Tách test trước; validation chỉ dùng chọn threshold.
X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=23,
)

X_train, X_val, y_train, y_val = train_test_split(
    X_dev,
    y_dev,
    test_size=0.25,
    stratify=y_dev,
    random_state=29,
)

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        class_weight="balanced",
        max_iter=3000,
        random_state=31,
    ),
)

model.fit(X_train, y_train)

# Chọn threshold trên validation.
val_probability = model.predict_proba(X_val)[:, 1]
precision, recall, thresholds = precision_recall_curve(
    y_val,
    val_probability,
)

beta = 2.0
f_beta = (
    (1 + beta**2) * precision[:-1] * recall[:-1]
    / (beta**2 * precision[:-1] + recall[:-1] + 1e-12)
)

best_index = np.argmax(f_beta)
chosen_threshold = thresholds[best_index]

print("Chosen threshold:", chosen_threshold)
print("Validation F2:", f_beta[best_index])
print("Validation precision:", precision[best_index])
print("Validation recall:", recall[best_index])

# Đánh giá cuối cùng trên test độc lập.
test_probability = model.predict_proba(X_test)[:, 1]
test_prediction = (
    test_probability >= chosen_threshold
).astype(int)

tn, fp, fn, tp = confusion_matrix(
    y_test,
    test_prediction,
    labels=[0, 1],
).ravel()

print("Confusion matrix:", [[tn, fp], [fn, tp]])
print("Precision:", tp / (tp + fp) if tp + fp else 0.0)
print("Recall:", tp / (tp + fn) if tp + fn else 0.0)
print("Specificity:", tn / (tn + fp) if tn + fp else 0.0)
print("F2:", fbeta_score(y_test, test_prediction, beta=2, zero_division=0))
print("Balanced accuracy:", balanced_accuracy_score(y_test, test_prediction))
print("MCC:", matthews_corrcoef(y_test, test_prediction))
print("Accuracy:", accuracy_score(y_test, test_prediction))
print("Average precision:", average_precision_score(y_test, test_probability))
print("ROC-AUC:", roc_auc_score(y_test, test_probability))
print(classification_report(y_test, test_prediction, zero_division=0))
~~~

### 12.1. Cách đọc kết quả

- Threshold được chọn bằng F2 trên validation, không phải test.
- F2 đặt trọng số lớn hơn cho recall so với precision.
- Confusion matrix cho biết số TP, FP, FN và TN tuyệt đối.
- Balanced accuracy và MCC bổ sung góc nhìn từ cả hai lớp.
- Average Precision và ROC-AUC đánh giá score trên nhiều threshold.
- Accuracy chỉ là metric bổ sung, không phải tiêu chí chính của ví dụ.

### 12.2. Lưu ý về class_weight và xác suất

Class_weight="balanced" làm thay đổi trọng số loss trong quá trình fit. Xác suất đầu ra không mặc nhiên calibrated theo prevalence triển khai.

Trong ví dụ, threshold được chọn thực nghiệm theo F2 trên validation. Nếu cần chọn threshold từ chi phí kỳ vọng bằng công thức xác suất, hãy kiểm tra calibration và prevalence trước.

### 12.3. Chọn threshold theo ràng buộc precision

Nếu yêu cầu precision tối thiểu 0,8, có thể tìm các threshold thỏa điều kiện rồi chọn recall cao nhất:

~~~python
minimum_precision = 0.80

eligible = np.flatnonzero(
    precision[:-1] >= minimum_precision
)

if len(eligible) == 0:
    raise ValueError(
        "Không có threshold nào đạt precision tối thiểu."
    )

best_index = eligible[np.argmax(recall[eligible])]
threshold_for_precision = thresholds[best_index]

print("Threshold:", threshold_for_precision)
print("Precision:", precision[best_index])
print("Recall:", recall[best_index])
~~~

Nếu không có threshold nào thỏa điều kiện, mô hình chưa đáp ứng yêu cầu trên validation. Cần cải thiện dữ liệu, mô hình hoặc xem lại mục tiêu vận hành, không tự hạ ngưỡng yêu cầu sau khi đã xem test.

## 13. Những lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Chỉ báo cáo accuracy | Lớp đa số có thể che giấu recall bằng 0 của lớp hiếm | Báo cáo confusion matrix và metric theo lớp |
| Dùng precision mà bỏ qua recall | Mô hình có thể chỉ phát ra rất ít cảnh báo | Xem cả precision và recall |
| Dùng recall mà bỏ qua FP | Cảnh báo có thể vượt năng lực xử lý | Báo cáo số FP tuyệt đối và precision |
| Mặc định threshold = 0,5 | Không phản ánh chi phí và prevalence | Chọn threshold trên validation |
| Chọn threshold bằng test | Test bị biến thành dữ liệu tuning | Dùng validation hoặc OOF predictions |
| Dùng ROC-AUC một mình | Không cho biết số cảnh báo tại threshold | Xem PR curve, confusion matrix và AP |
| So sánh AP với PR-AUC không ghi cách tính | Hai cách tích phân có thể khác nhau | Ghi rõ Average Precision hay trapezoidal PR-AUC |
| Tối đa F1 dù bỏ sót rất đắt | F1 không mã hóa chi phí nghiệp vụ | Cân nhắc F-beta hoặc expected cost |
| Dùng weighted average để kết luận lớp hiếm tốt | Lớp đa số chi phối trung bình | Báo cáo macro và per-class metrics |
| Oversample trước khi chia dữ liệu | Mẫu trùng hoặc tổng hợp có thể lọt sang test | Resample bên trong training fold |
| Dùng class_weight rồi mặc định xác suất calibrated | Trọng số làm thay đổi objective | Kiểm tra calibration và prevalence |
| Chọn threshold trên validation quá nhỏ | Threshold có thể không ổn định | CV, OOF predictions và khoảng bất định |
| Bỏ qua capacity | Số cảnh báo có thể vượt khả năng xử lý | Đánh giá top-K hoặc cảnh báo/ngày |
| Không kiểm tra drift | Prevalence thay đổi làm precision và cost thay đổi | Giám sát metric theo thời gian |

## 14. Quy trình thực hành đề xuất

1. **Định nghĩa positive:** xác định rõ lớp thiểu số và thời điểm sự kiện được xác nhận.
2. **Mô tả chi phí:** ước lượng hậu quả của FN, FP và chi phí xử lý cảnh báo.
3. **Xem prevalence:** đo tỷ lệ positive trong dữ liệu phát triển và môi trường triển khai.
4. **Chọn metric chính:** recall, precision, F-beta, AP, balanced accuracy, MCC hoặc metric theo capacity.
5. **Báo cáo metric bổ trợ:** confusion matrix, per-class metrics và số lỗi tuyệt đối.
6. **Chia dữ liệu:** giữ test độc lập; dùng stratified, group hoặc time split phù hợp.
7. **Huấn luyện baseline:** tạo score/probability trên validation.
8. **Vẽ PR và ROC:** xem trade-off qua nhiều threshold.
9. **Chọn threshold:** theo F-beta, constraint, expected cost hoặc capacity.
10. **Kiểm tra calibration:** bắt buộc khi diễn giải xác suất thành chi phí kỳ vọng.
11. **So sánh class weighting/resampling:** thực hiện bên trong train/fold, không tác động validation/test.
12. **Đánh giá test:** khóa metric, threshold và quy trình trước khi dùng test.
13. **Đánh giá theo nhóm:** kiểm tra lớp hiếm, nguồn, thời gian và cá thể.
14. **Triển khai:** lưu threshold cùng phiên bản mô hình và định nghĩa positive.
15. **Giám sát:** theo dõi prevalence, precision, recall, FP/FN và năng lực xử lý.

## 15. Bài tập tự luyện

### Bài 1 — Accuracy paradox

Một tập dữ liệu có 5.000 mẫu, trong đó 50 mẫu thuộc lớp positive. Mô hình dự đoán tất cả là negative.

1. Accuracy bằng bao nhiêu?
2. Recall của positive bằng bao nhiêu?
3. Balanced accuracy bằng bao nhiêu?
4. Vì sao accuracy gây hiểu nhầm?

### Bài 2 — Tính metric từ confusion matrix

Một hệ thống có TP = 45, FN = 5, FP = 30, TN = 920.

1. Tính precision.
2. Tính recall.
3. Tính specificity.
4. Tính balanced accuracy.
5. Nêu một tình huống mà mô hình này có thể chưa phù hợp dù recall cao.

### Bài 3 — Tác động prevalence

Một mô hình có TPR = 0,9 và FPR = 0,02.

1. Tính precision nếu prevalence = 10%.
2. Tính precision nếu prevalence = 1%.
3. Vì sao TPR và FPR giữ nguyên nhưng precision thay đổi?

### Bài 4 — Chọn threshold

Một nhóm muốn recall ít nhất 95% nhưng precision phải cao nhất có thể.

1. Nên dùng tiêu chí nào để chọn threshold trên validation?
2. Vì sao không nên chọn threshold bằng test?
3. Nếu không threshold nào đạt recall 95%, cần làm gì?

### Bài 5 — Chi phí kỳ vọng

Một false positive có chi phí 20 đơn vị; một false negative có chi phí 180 đơn vị.

1. Tính threshold theo công thức chi phí nếu xác suất calibrated.
2. Nếu mô hình dự đoán xác suất chưa calibrated, vì sao threshold này có thể sai?
3. Nêu hai cách kiểm tra trước khi áp dụng.

### Đáp án tự đối chiếu

**Bài 1:**

\[
Accuracy=\frac{4950}{5000}=99\%.
\]

Recall = 0. Specificity = 1 nên balanced accuracy = 0,5. Accuracy cao chỉ vì lớp negative chiếm gần như toàn bộ dữ liệu; mô hình không phát hiện positive.

**Bài 2:**

\[
Precision=\frac{45}{45+30}=0,6.
\]

\[
Recall=\frac{45}{45+5}=0,9.
\]

\[
Specificity=\frac{920}{920+30}\approx0,968.
\]

\[
BalancedAccuracy=\frac{0,9+0,968}{2}\approx0,934.
\]

Mô hình có recall cao nhưng precision 0,6; nếu mỗi cảnh báo cần can thiệp đắt đỏ hoặc capacity thấp, 30 FP có thể không chấp nhận được.

**Bài 3:**

Với prevalence 10%:

\[
Precision=\frac{0,9\cdot0,1}
{0,9\cdot0,1+0,02\cdot0,9}
\approx0,833.
\]

Với prevalence 1%:

\[
Precision=\frac{0,9\cdot0,01}
{0,9\cdot0,01+0,02\cdot0,99}
\approx0,3125.
\]

Precision phụ thuộc prevalence vì số negative rất lớn có thể tạo nhiều FP dù FPR nhỏ.

**Bài 4:** Chọn threshold có precision cao nhất trong các threshold đạt recall ít nhất 0,95. Không dùng test vì sẽ biến test thành dữ liệu lựa chọn. Nếu không đạt, cần cải thiện dữ liệu/mô hình hoặc xem lại yêu cầu nghiệp vụ; phải báo rõ giới hạn hiện tại.

**Bài 5:**

\[
t^*=\frac{C_{FP}}{C_{FP}+C_{FN}}
=\frac{20}{20+180}=0,1.
\]

Nếu xác suất không calibrated, giá trị 0,1 không tương ứng đúng tần suất sự kiện và chi phí kỳ vọng tính ra có thể sai. Có thể kiểm tra reliability diagram/Brier/log loss và hiệu chỉnh xác suất bằng calibration set độc lập hoặc dự báo out-of-fold.

## 16. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Prevalence** | Tỷ lệ positive trong quần thể. |
| **TP / FP / FN / TN** | Bốn thành phần của confusion matrix. |
| **Precision** | Tỷ lệ cảnh báo positive là đúng. |
| **Recall / Sensitivity** | Tỷ lệ positive thật được phát hiện. |
| **Specificity** | Tỷ lệ negative thật được nhận diện đúng. |
| **F1** | Trung bình điều hòa của precision và recall. |
| **F-beta** | Điều chỉnh mức ưu tiên recall so với precision. |
| **Balanced accuracy** | Trung bình recall của các lớp. |
| **G-mean** | Căn bậc hai của tích sensitivity và specificity. |
| **MCC** | Metric tương quan sử dụng TP, FP, FN và TN. |
| **ROC-AUC** | Khả năng xếp hạng positive cao hơn negative qua các threshold. |
| **PR-AUC / AP** | Chất lượng precision-recall qua nhiều threshold. |
| **Threshold** | Ngưỡng chuyển score/xác suất thành nhãn hoặc hành động. |
| **Class weighting** | Tăng trọng số loss cho lớp cần ưu tiên trong huấn luyện. |
| **Resampling** | Thay đổi mẫu train bằng oversampling/undersampling hoặc mẫu tổng hợp. |
| **Calibration** | Xác suất dự đoán phù hợp với tần suất sự kiện thực tế. |
| **Top-K** | Chọn số lượng cảnh báo cố định theo thứ hạng score. |

**Kết luận:** Với dữ liệu mất cân bằng, metric và threshold phải phản ánh mục tiêu của lớp thiểu số cùng chi phí FP/FN. Recall giúp kiểm soát bỏ sót, precision giúp kiểm soát cảnh báo sai, F-beta điều chỉnh mức ưu tiên, còn balanced accuracy, G-mean và MCC cung cấp góc nhìn từ cả hai lớp. PR-AUC/AP hữu ích khi positive hiếm; threshold cần được chọn trên validation theo metric, ràng buộc, chi phí hoặc capacity, rồi đánh giá một lần trên test độc lập.
