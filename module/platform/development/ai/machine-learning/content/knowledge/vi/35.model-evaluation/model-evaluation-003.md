
# ROC curve, ROC-AUC và PR-AUC theo tỷ lệ lớp

Trong bài toán phân loại nhị phân, một mô hình thường tạo ra điểm số hoặc xác suất cho lớp dương. Muốn biến điểm số đó thành quyết định, ta chọn một **ngưỡng phân loại**. Thay đổi ngưỡng sẽ làm số dự đoán đúng và sai thay đổi; vì vậy, đánh giá mô hình chỉ ở một ngưỡng mặc định có thể bỏ qua nhiều thông tin quan trọng.

Hai công cụ thường dùng để đánh giá khả năng xếp hạng của mô hình là **ROC curve** và **Precision-Recall (PR) curve**. ROC curve biểu diễn tỷ lệ phát hiện lớp dương theo tỷ lệ báo động giả. PR curve biểu diễn precision theo recall, tập trung trực tiếp vào chất lượng các dự đoán dương. Hai đường cong trả lời các câu hỏi khác nhau, đặc biệt khi dữ liệu mất cân bằng lớp.

Bài học thuộc chương **Đánh giá mô hình** của module **AI_MACHINE_LEARNING**. Ta sẽ xây dựng hai đường cong từ confusion matrix, hiểu ROC-AUC và PR-AUC, phân tích ảnh hưởng của tỷ lệ lớp, chọn metric theo mục tiêu và thực hành bằng scikit-learn.

Các số liệu trong ví dụ là dữ liệu giả lập để minh họa phép tính, không phải kết quả của một mô hình đã huấn luyện.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của score và threshold trong phân loại nhị phân.
2. Tính TPR, FPR, precision và recall từ confusion matrix.
3. Xây dựng và diễn giải ROC curve, ROC-AUC.
4. Xây dựng và diễn giải PR curve, Average Precision và PR-AUC.
5. Giải thích vì sao tỷ lệ lớp ảnh hưởng mạnh đến precision và PR-AUC.
6. Chọn ROC hoặc PR theo mục tiêu, tỷ lệ lớp và chi phí sai lầm.
7. Phân biệt chất lượng xếp hạng, chất lượng tại một threshold và calibration.
8. Đánh giá mô hình bằng dữ liệu độc lập và tránh leakage khi chọn threshold.

## 1. Điểm số, ngưỡng và confusion matrix

### 1.1. Mô hình thường tạo score trước khi tạo nhãn

Giả sử ta có bài toán phân loại hai lớp:

- Lớp âm: \(y=0\).
- Lớp dương: \(y=1\), là sự kiện ta muốn phát hiện.

Mô hình có thể xuất ra score \(s(x)\), hoặc xác suất dự đoán:

\[
\hat p(x)=P(Y=1\mid X=x).
\]

Chọn threshold \(\tau\), ta chuyển score thành nhãn dự đoán:

\[
\hat y=
\begin{cases}
1,&s(x)\ge\tau,\\
0,&s(x)<\tau.
\end{cases}
\]

Nếu score là xác suất đã hiệu chuẩn thì \(\tau\) có thể được diễn giải như một ngưỡng xác suất. Nếu score chỉ là decision function hoặc điểm xếp hạng, threshold vẫn dùng được để phân loại nhưng không nên gọi nó là xác suất.

Khi tăng threshold, mô hình thường dự đoán ít mẫu dương hơn: số false positive có xu hướng giảm, nhưng số false negative có thể tăng. Khi giảm threshold, mô hình thường bắt được nhiều mẫu dương hơn nhưng cũng có thể báo động giả nhiều hơn. ROC và PR curve mô tả sự đánh đổi này trên nhiều threshold.

### 1.2. Confusion matrix

Với một threshold cố định, so sánh nhãn thật và nhãn dự đoán:

| | Dự đoán dương \(\hat y=1\) | Dự đoán âm \(\hat y=0\) |
| --- | ---: | ---: |
| Thực tế dương \(y=1\) | True Positive (TP) | False Negative (FN) |
| Thực tế âm \(y=0\) | False Positive (FP) | True Negative (TN) |

Ý nghĩa:

- **TP:** phát hiện đúng một mẫu dương.
- **FN:** bỏ sót một mẫu dương.
- **FP:** báo dương nhầm cho một mẫu âm.
- **TN:** nhận diện đúng một mẫu âm.

Từ confusion matrix, ta tính các tỷ lệ:

\[
\boxed{\operatorname{TPR}=\operatorname{Recall}
=\frac{TP}{TP+FN}}
\]

\[
\boxed{\operatorname{FPR}
=\frac{FP}{FP+TN}}
\]

\[
\boxed{\operatorname{Precision}
=\frac{TP}{TP+FP}}
\]

\[
\operatorname{Specificity}
=\frac{TN}{TN+FP}=1-\operatorname{FPR}.
\]

TPR trả lời: trong tất cả mẫu dương thật, mô hình phát hiện được bao nhiêu phần? FPR trả lời: trong tất cả mẫu âm thật, mô hình báo nhầm dương bao nhiêu phần? Precision trả lời: trong các mẫu mô hình đã báo dương, có bao nhiêu phần thực sự dương?

Nếu mẫu số bằng 0, metric tương ứng không xác định. Thư viện có thể áp dụng quy ước như trả về 0 hoặc cảnh báo; khi báo cáo cần nêu rõ cách xử lý.

### 1.3. Vì sao cần xét nhiều threshold?

Một threshold duy nhất phụ thuộc vào mục tiêu vận hành. Ví dụ, hệ thống sàng lọc có thể ưu tiên recall cao để giảm bỏ sót; một hệ thống kiểm tra thủ công có giới hạn nhân lực có thể cần precision cao để tránh tạo quá nhiều cảnh báo sai.

Nếu chỉ báo cáo accuracy tại threshold 0.5, ta không biết mô hình có thể đạt recall cao hơn bằng cách hạ threshold hay không, và phải đánh đổi bao nhiêu false positive. ROC và PR curve giữ lại thông tin từ toàn bộ thứ tự score để ta so sánh các threshold.

## 2. ROC curve

### 2.1. Định nghĩa

**Receiver Operating Characteristic (ROC) curve** là đồ thị:

- Trục hoành: False Positive Rate (FPR).
- Trục tung: True Positive Rate (TPR), cũng chính là recall.

Mỗi điểm trên đường cong ứng với một threshold:

\[
\operatorname{ROC}(\tau)=
\left(
\operatorname{FPR}(\tau),
\operatorname{TPR}(\tau)
\right).
\]

Khi threshold giảm dần, nhiều mẫu được dự đoán là dương hơn. TPR thường tăng hoặc giữ nguyên; FPR cũng thường tăng hoặc giữ nguyên. Một mô hình tốt hướng tới góc trên bên trái: TPR cao trong khi FPR thấp.

### 2.2. Các mốc tham chiếu

- Điểm \((0,0)\): không mẫu nào bị dự đoán dương.
- Điểm \((1,1)\): mọi mẫu đều bị dự đoán dương.
- Đường chéo từ \((0,0)\) đến \((1,1)\): mức xếp hạng tương đương ngẫu nhiên trong kỳ vọng.
- Đường cong càng nằm phía trên đường chéo, khả năng xếp hạng lớp dương cao hơn lớp âm càng tốt.

ROC curve được tạo bằng cách sắp xếp score và thay threshold qua các giá trị phân biệt. Nó không yêu cầu chọn threshold trước. Khi score có nhiều giá trị trùng nhau, đường cong có các bước nhảy thay vì một đường trơn.

### 2.3. ROC-AUC

**ROC-AUC** là diện tích dưới ROC curve:

\[
\boxed{
\operatorname{ROC\text{-}AUC}
=\int_0^1 \operatorname{TPR}(u)\,du,
\quad u=\operatorname{FPR}.
}
\]

ROC-AUC có cách diễn giải theo thứ hạng: với một mẫu dương và một mẫu âm được lấy độc lập, xác suất score của mẫu dương cao hơn score của mẫu âm bằng AUC, nếu tính nửa điểm cho trường hợp hòa điểm:

\[
\operatorname{AUC}
=P(s(X^+)>s(X^-))
+\frac12P(s(X^+)=s(X^-)).
\]

Diễn giải này giúp hiểu AUC là chất lượng xếp hạng trên các cặp dương-âm, không phải tỷ lệ dự đoán đúng tại một threshold.

Giá trị tham chiếu thường gặp:

- AUC gần 1: xếp hạng hai lớp rất tốt trên tập đánh giá.
- AUC gần 0.5: xếp hạng không tốt hơn ngẫu nhiên đáng kể.
- AUC dưới 0.5: score có thể đang xếp hạng ngược; kiểm tra lại chiều score, nhãn dương và dữ liệu.

Không nên gán nhãn chất lượng tuyệt đối chỉ dựa trên các mốc này. AUC 0.8 có thể hữu ích hoặc chưa đủ tùy chi phí lỗi, miền ứng dụng, độ bất định thống kê và mức hiệu năng cần đạt.

### 2.4. Ưu điểm và giới hạn của ROC

ROC cho thấy khả năng phân biệt hai lớp qua nhiều threshold, và FPR được chuẩn hóa theo số mẫu âm. Với cùng phân phối score có điều kiện theo lớp, ROC curve và ROC-AUC không đổi chỉ vì tỷ lệ lớp dương thay đổi.

Tuy nhiên, FPR thấp không nhất thiết đồng nghĩa số false positive nhỏ. Nếu số mẫu âm rất lớn, một tỷ lệ FPR nhỏ vẫn có thể tạo ra nhiều cảnh báo giả. ROC curve cũng không cho biết trực tiếp trong các cảnh báo dương có bao nhiêu cảnh báo đúng; câu hỏi đó được trả lời bởi precision.


## 3. Precision-Recall curve

### 3.1. Định nghĩa

**Precision-Recall (PR) curve** là đồ thị:

- Trục hoành: Recall (TPR).
- Trục tung: Precision.

Mỗi threshold tạo ra một cặp:

\[
\operatorname{PR}(\tau)=
\left(
\operatorname{Recall}(\tau),
\operatorname{Precision}(\tau)
\right).
\]

Recall cho biết mô hình phát hiện được bao nhiêu phần mẫu dương thật. Precision cho biết trong các mẫu được báo dương, bao nhiêu phần là dương thật. PR curve vì vậy thể hiện trực tiếp sự đánh đổi giữa bắt được nhiều mẫu dương và giữ cho các cảnh báo dương có độ tin cậy cao.

Khi hạ threshold, recall thường tăng vì mô hình đánh dấu thêm mẫu là dương. Precision có thể tăng hoặc giảm tùy các mẫu mới được thêm vào có bao nhiêu mẫu dương thật và âm thật. Do đó PR curve không nhất thiết đơn điệu theo cả hai trục.

### 3.2. Đường cơ sở của PR curve

Tỷ lệ lớp dương trong tập đánh giá là:

\[
\boxed{
\pi=P(Y=1)=\frac{TP+FN}{TP+FN+FP+TN}.
}
\]

Với bộ phân loại ngẫu nhiên không có khả năng xếp hạng, precision kỳ vọng ở các mức recall xấp xỉ tỷ lệ lớp dương \(\pi\). Vì vậy, đường cơ sở PR nằm ở mức:

\[
\operatorname{Precision}_{\text{baseline}}\approx\pi.
\]

Ví dụ, nếu chỉ 2% mẫu là dương, precision baseline xấp xỉ 0.02. Một mô hình có PR curve nằm rõ rệt phía trên đường này đã cải thiện khả năng ưu tiên mẫu dương so với xếp hạng ngẫu nhiên. Baseline này phụ thuộc trực tiếp vào tỷ lệ lớp trong tập đánh giá.

### 3.3. Average Precision và PR-AUC

Trong thực tế, cụm từ PR-AUC đôi khi được dùng cho các cách tính diện tích khác nhau. Hai đại lượng cần phân biệt:

**Average Precision (AP)** là tổng precision tại các mức recall mới đạt được, có trọng số là phần tăng recall:

\[
\boxed{
\operatorname{AP}
=\sum_n (R_n-R_{n-1})P_n.
}
\]

Trong đó \(P_n\) và \(R_n\) là precision và recall tại điểm thứ \(n\), sau khi sắp các điểm theo recall tăng dần và đặt \(R_0=0\). Đây là cách tính không nội suy thường dùng trong scikit-learn; khi dùng mảng trả về bởi `precision_recall_curve`, recall được trả theo thứ tự giảm dần nên thư viện xử lý chiều cộng tương ứng.

**PR-AUC theo hình thang** tính diện tích bằng quy tắc trapezoidal trên các điểm của đường PR:

\[
\operatorname{PR\text{-}AUC}_{\text{trap}}
=\int_0^1 P(R)\,dR
\approx \operatorname{trapezoid}(P,R).
\]

Hai giá trị có thể khác nhau vì AP dùng cách tổng hợp theo các bước recall và không nội suy tuyến tính như quy tắc hình thang. Khi báo cáo, cần ghi rõ dùng Average Precision hay trapezoidal PR-AUC, cùng thư viện và quy ước tính.

AP cao cho thấy mô hình duy trì precision tốt khi tăng recall. AP gần baseline cho thấy thứ hạng dương-âm chưa tốt hơn nhiều so với ngẫu nhiên ở tỷ lệ lớp hiện tại. Không có một ngưỡng AP chung phù hợp với mọi bài toán.

### 3.4. Ưu điểm và giới hạn của PR

PR curve tập trung vào lớp dương và làm rõ số cảnh báo dương có ích. Nó đặc biệt hữu ích khi:

- Lớp dương hiếm.
- False positive tạo chi phí xử lý đáng kể.
- Người dùng cần danh sách ưu tiên để rà soát.
- Mục tiêu là đạt recall cao nhưng vẫn giữ precision ở mức chấp nhận được.

PR curve phụ thuộc tỷ lệ lớp. Khi tỷ lệ dương giảm, precision thường giảm ngay cả khi TPR và FPR giữ nguyên. Do đó, so sánh AP giữa hai tập có tỷ lệ lớp rất khác nhau cần thận trọng. PR-AUC cũng không thay thế việc chọn threshold và đo số lượng cảnh báo thực tế.

## 4. Tỷ lệ lớp ảnh hưởng ROC và PR như thế nào?

### 4.1. Mối liên hệ giữa precision, TPR, FPR và prevalence

Gọi \(\pi=P(Y=1)\) là tỷ lệ lớp dương. Theo định nghĩa:

\[
TP=\pi N\cdot TPR,\qquad
FP=(1-\pi)N\cdot FPR,
\]

với \(N\) là tổng số mẫu. Thay vào công thức precision:

\[
\boxed{
\operatorname{Precision}
=\frac{\pi\cdot TPR}
{\pi\cdot TPR+(1-\pi)\cdot FPR}.
}
\]

Công thức này cho thấy precision phụ thuộc cả chất lượng phân biệt của mô hình (TPR, FPR) và tỷ lệ lớp dương \(\pi\). Khi \(\pi\) giảm, thành phần \((1-\pi)FPR\) có thể lấn át số true positive, làm precision giảm mạnh.

Trong khi đó, TPR và FPR được tính riêng trong từng lớp. Nếu phân phối score có điều kiện \(P(s\mid Y=1)\) và \(P(s\mid Y=0)\) giữ nguyên, các điểm ROC tại từng threshold giữ nguyên khi thay đổi tỷ lệ lớp. Đây là lý do ROC-AUC không trực tiếp phản ánh độ hiếm của lớp dương.

### 4.2. Ví dụ số: cùng TPR và FPR nhưng precision khác nhau

Xét một bộ phân loại có:

\[
TPR=0.8,\qquad FPR=0.1.
\]

**Trường hợp A — Lớp dương chiếm 5%**

Trong 1.000 mẫu có 50 mẫu dương và 950 mẫu âm:

- \(TP=0.8\times50=40\), \(FN=10\).
- \(FP=0.1\times950=95\), \(TN=855\).
- \(\operatorname{Precision}=40/(40+95)\approx0.2963\).

**Trường hợp B — Lớp dương chiếm 1%**

Trong 10.000 mẫu có 100 mẫu dương và 9.900 mẫu âm:

- \(TP=0.8\times100=80\), \(FN=20\).
- \(FP=0.1\times9.900=990\), \(TN=8.910\).
- \(\operatorname{Precision}=80/(80+990)\approx0.0748\).

| Chỉ số | Trường hợp A: 5% dương | Trường hợp B: 1% dương |
| --- | ---: | ---: |
| TPR / Recall | 0.80 | 0.80 |
| FPR | 0.10 | 0.10 |
| TP | 40 | 80 |
| FP | 95 | 990 |
| Precision | 29.63% | 7.48% |

Hai trường hợp có cùng một điểm ROC là \((0.10,0.80)\), nhưng precision khác biệt rõ rệt. Ở trường hợp B, số mẫu âm rất lớn nên một FPR 10% tạo ra 990 cảnh báo giả. PR curve phản ánh trực tiếp tác động đó thông qua precision thấp hơn.

### 4.3. Ý nghĩa khi tỷ lệ lớp thay đổi theo thời gian

Tỷ lệ sự kiện dương trong vận hành có thể khác tỷ lệ trong tập benchmark hoặc tập validation. Ví dụ, tỷ lệ gian lận, lỗi thiết bị hay bệnh hiếm có thể thay đổi theo mùa, chiến dịch hoặc quy trình thu thập.

Nếu chỉ nhìn ROC-AUC, ta có thể bỏ qua việc precision thực tế giảm khi prevalence giảm. Khi triển khai, cần:

1. Ước lượng tỷ lệ lớp trong môi trường mục tiêu.
2. Tính precision kỳ vọng tại các TPR/FPR quan tâm bằng công thức prevalence.
3. Đo lại PR curve trên tập đánh giá đại diện.
4. Theo dõi prevalence và số lượng cảnh báo sau triển khai.
5. Đánh giá lại threshold khi chi phí hoặc tỷ lệ lớp thay đổi.

Nếu dữ liệu đánh giá được lấy mẫu cân bằng nhân tạo, precision và AP trên tập đó không đại diện trực tiếp cho vận hành. Có thể dùng trọng số mẫu hoặc tái lập prevalence mục tiêu khi ước lượng chỉ số cần thiết, đồng thời ghi rõ phương pháp.

### 4.4. ROC-AUC có thể cao nhưng precision thấp

Khi lớp dương rất hiếm, mô hình có thể xếp hạng mẫu dương cao hơn phần lớn mẫu âm và đạt ROC-AUC tốt. Tuy nhiên, chỉ cần một tỷ lệ nhỏ mẫu âm lọt vào nhóm score cao, số false positive tuyệt đối vẫn có thể lớn hơn số true positive.

Điều này không làm ROC-AUC sai; nó cho thấy ROC-AUC đang trả lời câu hỏi về khả năng xếp hạng theo cặp dương-âm, trong khi người vận hành cần biết chất lượng và khối lượng cảnh báo dương. PR curve bổ sung góc nhìn đó.

## 5. Chọn threshold theo mục tiêu vận hành

### 5.1. AUC không chọn threshold thay cho người vận hành

ROC-AUC và AP tóm tắt chất lượng xếp hạng qua nhiều threshold. Chúng không tự xác định threshold nào phù hợp để triển khai. Để chọn threshold, cần xác định mục tiêu và chi phí của từng loại lỗi.

Giả sử chi phí của một false negative là \(C_{FN}\), chi phí của một false positive là \(C_{FP}\), và tỷ lệ lớp dương là \(\pi\). Chi phí kỳ vọng trên mỗi mẫu ở threshold \(\tau\), bỏ qua chi phí TP/TN, có thể viết:

\[
\boxed{
\mathcal C(\tau)
=C_{FN}\pi[1-TPR(\tau)]
+C_{FP}(1-\pi)FPR(\tau).
}
\]

Ta có thể chọn threshold làm nhỏ chi phí này trên validation, hoặc đặt ràng buộc như:

- Recall ít nhất 95%, rồi chọn threshold có precision cao nhất trong các ngưỡng thỏa điều kiện.
- Precision ít nhất 80%, rồi tối đa hóa recall.
- Số cảnh báo mỗi ngày không vượt quá năng lực xử lý.
- Chi phí kỳ vọng hoặc lợi ích ròng đạt mục tiêu đã xác định.

Các ràng buộc cần phản ánh mục tiêu thật và được chọn trước khi xem test. Nếu chi phí sai lầm thay đổi theo đối tượng hoặc bối cảnh, một threshold duy nhất có thể không phù hợp; cần xem xét chính sách theo nhóm và các yêu cầu công bằng, pháp lý liên quan.

### 5.2. Youden's J và các tiêu chí đơn giản

Một tiêu chí thường gặp là Youden's J:

\[
J=TPR-FPR=\operatorname{Sensitivity}
+\operatorname{Specificity}-1.
\]

Chọn threshold tối đa hóa \(J\) cân bằng sensitivity và specificity theo một tiêu chí thống kê đơn giản. Nó không tự phản ánh prevalence, chi phí FP/FN hoặc giới hạn nhân lực; do đó không phải lựa chọn mặc định cho mọi ứng dụng mất cân bằng lớp.

### 5.3. Threshold phải được chọn trên validation

Quy trình hợp lý:

1. Huấn luyện mô hình trên train.
2. Tính score trên validation.
3. Dùng ROC/PR curve và chi phí để chọn threshold.
4. Khóa mô hình, tiền xử lý và threshold.
5. Đánh giá trên test độc lập một lần.

Nếu chọn threshold trên test rồi báo cáo kết quả của chính threshold đó, test đã tham gia lựa chọn và metric sẽ lạc quan. Khi dữ liệu ít, có thể dùng cross-validation hoặc nested cross-validation để đánh giá toàn bộ quy trình chọn threshold.

## 6. ROC-AUC, PR-AUC, calibration và các metric tại threshold

### 6.1. Các metric trả lời câu hỏi khác nhau

| Metric | Câu hỏi chính | Phụ thuộc prevalence? |
| --- | --- | --- |
| ROC-AUC | Mẫu dương có thường được xếp score cao hơn mẫu âm không? | Không trực tiếp, nếu phân phối score có điều kiện theo lớp giữ nguyên. |
| Average Precision / PR-AUC | Khi tăng recall, precision duy trì ở mức nào? | Có; baseline và precision phụ thuộc tỷ lệ lớp. |
| Precision tại threshold | Trong các cảnh báo dương, tỷ lệ đúng là bao nhiêu? | Có |
| Recall tại threshold | Phát hiện được bao nhiêu phần mẫu dương thật? | Không trực tiếp theo định nghĩa, nhưng ước lượng vẫn phụ thuộc dữ liệu và split. |
| FPR tại threshold | Báo nhầm bao nhiêu phần mẫu âm thật? | Không trực tiếp theo định nghĩa. |
| Accuracy | Tỷ lệ dự đoán đúng trên tổng số mẫu là bao nhiêu? | Có thể gây hiểu nhầm khi lớp mất cân bằng. |
| Log loss / Brier score | Xác suất dự đoán có chính xác và phù hợp với kết quả không? | Phân phối đánh giá và prevalence có ảnh hưởng. |

ROC-AUC và AP đánh giá thứ hạng theo các threshold. Precision, recall và FPR tại một threshold mô tả một điểm vận hành cụ thể. Không nên dùng một metric để trả lời thay cho tất cả câu hỏi.

### 6.2. AUC không đo calibration

Hai mô hình có thể có cùng thứ tự score và do đó có ROC-AUC, PR curve giống nhau, nhưng xác suất đầu ra khác nhau. Một mô hình dự đoán 0.9 cho nhóm sự kiện có tỷ lệ thực tế 0.6 có thể xếp hạng tốt nhưng xác suất chưa được hiệu chuẩn.

Calibration hỏi: trong các dự đoán có xác suất khoảng \(p\), tỷ lệ sự kiện thực tế có gần \(p\) hay không? Có thể đánh giá bằng reliability diagram, Brier score hoặc log loss. Nếu cần diễn giải xác suất để ra quyết định, cần đánh giá calibration riêng.

Một phép biến đổi đơn điệu tăng nghiêm ngặt của score giữ nguyên thứ tự và thường giữ nguyên ROC/PR curve, nhưng có thể thay đổi ý nghĩa xác suất và threshold số học. Vì vậy, không suy ra calibration từ AUC.

### 6.3. Partial ROC-AUC

Trong một số ứng dụng, chỉ vùng FPR thấp mới có ý nghĩa vận hành. Khi đó có thể quan tâm diện tích ROC trong một khoảng FPR giới hạn, ví dụ:

\[
\operatorname{pAUC}_{[0,\alpha]}
=\int_0^\alpha TPR(u)\,du.
\]

Thư viện có thể chuẩn hóa partial AUC theo quy ước riêng. Khi báo cáo, ghi rõ khoảng FPR, cách chuẩn hóa và cách tính. Partial AUC hữu ích khi hệ thống chỉ chấp nhận tỷ lệ báo động giả rất thấp.

## 7. Thực hành Python với scikit-learn

### 7.1. Chuẩn bị score

Để dựng ROC/PR curve, cần nhãn thật và score liên tục cho lớp dương:

- Với mô hình hỗ trợ xác suất, thường dùng `predict_proba(X)[:, 1]`.
- Với mô hình margin-based, có thể dùng `decision_function(X)`.
- Kiểm tra thứ tự lớp trong `classes_`; cột xác suất cần lấy phải đúng lớp được định nghĩa là dương.
- Không dùng nhãn dự đoán 0/1 đã threshold để dựng đường cong, vì thông tin thứ hạng đã bị mất.

Tập đánh giá cần có cả mẫu dương và mẫu âm để ROC-AUC có ý nghĩa; nếu một lớp vắng mặt, ROC-AUC không xác định. Với lớp dương rất ít, cần kiểm tra support trước khi diễn giải AP hoặc một đường PR có vẻ bất thường.

Giả sử mô hình đã được huấn luyện chỉ trên train và `X_test`, `y_test` là tập test độc lập:

### 7.2. Tính ROC-AUC và Average Precision

~~~python
import numpy as np
from sklearn.metrics import (
    roc_curve,
    roc_auc_score,
    precision_recall_curve,
    average_precision_score,
    auc,
)

# Positive class is encoded as 1.
# y_score contains probabilities or continuous decision scores for class 1.
fpr, tpr, roc_thresholds = roc_curve(y_test, y_score)
roc_auc = roc_auc_score(y_test, y_score)

precision, recall, pr_thresholds = precision_recall_curve(
    y_test,
    y_score,
)
average_precision = average_precision_score(y_test, y_score)

# Optional trapezoidal area; report it separately from Average Precision.
pr_auc_trapezoid = auc(recall, precision)

prevalence = np.mean(y_test == 1)

print(f"Positive prevalence: {prevalence:.4f}")
print(f"ROC-AUC: {roc_auc:.4f}")
print(f"Average Precision: {average_precision:.4f}")
print(f"Trapezoidal PR-AUC: {pr_auc_trapezoid:.4f}")
~~~

`roc_curve` trả về FPR, TPR và các threshold tương ứng. `precision_recall_curve` trả về precision, recall và threshold; mảng threshold có ít phần tử hơn mảng precision/recall một phần tử. `average_precision_score` tính AP theo quy ước không nội suy của scikit-learn.

`auc(recall, precision)` ở ví dụ trên là diện tích hình thang. Không nên gọi hai giá trị AP và trapezoidal PR-AUC là cùng một phép tính nếu chúng khác nhau.

### 7.3. Vẽ hai đường cong

~~~python
import matplotlib.pyplot as plt

fig, axes = plt.subplots(1, 2, figsize=(12, 5))

axes[0].plot(fpr, tpr, label=f"ROC-AUC = {roc_auc:.3f}")
axes[0].plot([0, 1], [0, 1], linestyle="--", label="Random ranking")
axes[0].set(
    xlabel="False Positive Rate",
    ylabel="True Positive Rate / Recall",
    title="ROC curve",
    xlim=(0, 1),
    ylim=(0, 1),
)
axes[0].legend()

axes[1].plot(
    recall,
    precision,
    label=f"Average Precision = {average_precision:.3f}",
)
axes[1].axhline(
    prevalence,
    linestyle="--",
    label=f"Prevalence = {prevalence:.3f}",
)
axes[1].set(
    xlabel="Recall",
    ylabel="Precision",
    title="Precision-Recall curve",
    xlim=(0, 1),
    ylim=(0, 1),
)
axes[1].legend()

plt.tight_layout()
plt.show()
~~~

Đường ngang prevalence là baseline tham chiếu cho PR trên tập đánh giá. Khi so sánh các tập có tỷ lệ lớp khác nhau, hãy ghi tỷ lệ lớp cạnh AP để người đọc hiểu bối cảnh.

### 7.4. Đánh giá tại một threshold

Sau khi chọn threshold trên validation, áp dụng threshold đã khóa lên score của test:

~~~python
from sklearn.metrics import confusion_matrix, precision_score, recall_score

chosen_threshold = 0.35  # Example only; select this on validation data.
y_pred = (y_score >= chosen_threshold).astype(int)

tn, fp, fn, tp = confusion_matrix(
    y_test,
    y_pred,
    labels=[0, 1],
).ravel()

precision_at_threshold = precision_score(
    y_test, y_pred, zero_division=0
)
recall_at_threshold = recall_score(
    y_test, y_pred, zero_division=0
)
fpr_at_threshold = fp / (fp + tn) if (fp + tn) else np.nan

print({"TP": tp, "FP": fp, "FN": fn, "TN": tn})
print("Precision:", precision_at_threshold)
print("Recall:", recall_at_threshold)
print("FPR:", fpr_at_threshold)
~~~

Threshold 0.35 chỉ là giá trị minh họa, không phải ngưỡng mặc định hay khuyến nghị. Nếu score không phải xác suất đã hiệu chuẩn, giá trị threshold càng không nên diễn giải như xác suất 35%.

### 7.5. Chọn threshold theo ràng buộc recall trên validation

Ví dụ, giả sử mục tiêu là đạt recall ít nhất 0.90 và muốn precision cao nhất trong các threshold thỏa điều kiện. Tính đường PR trên validation, lọc các điểm thỏa recall rồi chọn điểm có precision cao nhất. Sau đó lưu threshold tương ứng và chỉ đánh giá một lần trên test.

~~~python
precision_val, recall_val, thresholds_val = precision_recall_curve(
    y_val,
    y_score_val,
)

# Each threshold corresponds to precision_val[:-1], recall_val[:-1].
target_recall = 0.90
valid = np.flatnonzero(recall_val[:-1] >= target_recall)

if valid.size == 0:
    raise ValueError("No threshold reaches the target recall")

best_index = valid[np.argmax(precision_val[:-1][valid])]
selected_threshold = thresholds_val[best_index]
selected_precision = precision_val[best_index]
selected_recall = recall_val[best_index]

print("Threshold:", selected_threshold)
print("Validation precision:", selected_precision)
print("Validation recall:", selected_recall)
~~~

Vì recall/precision tại threshold có thể thay đổi theo dữ liệu, nên sau khi triển khai cần giám sát lại. Nếu tỷ lệ lớp hoặc chi phí sai lầm thay đổi, threshold cũ có thể không còn đáp ứng mục tiêu.

## 8. Mở rộng cho nhiều lớp

ROC-AUC và PR-AUC thường được giới thiệu cho phân loại nhị phân. Với bài toán nhiều lớp, cần xác định rõ cách chuyển bài toán thành các phép đo nhị phân hoặc cách tổng hợp score:

- **One-vs-Rest (OvR):** lần lượt xem một lớp là dương và tất cả lớp còn lại là âm; tính ROC-AUC hoặc AP cho từng lớp.
- **Macro average:** tính metric riêng cho từng lớp rồi lấy trung bình không trọng số. Mỗi lớp có vai trò như nhau, kể cả lớp hiếm.
- **Weighted macro:** lấy trung bình có trọng số theo support của từng lớp. Lớp có nhiều mẫu ảnh hưởng lớn hơn.
- **Micro average:** gộp các quyết định theo lớp trước khi tính metric; các lớp có nhiều mẫu/nhãn đóng góp nhiều hơn.

Với bài toán nhiều lớp, báo cáo một con số macro hoặc micro có thể che giấu lớp mà mô hình hoạt động kém. Nên xem metric theo từng lớp, tỷ lệ lớp, cách average và quy ước score. Với bài toán multilabel, mỗi nhãn có thể được đánh giá như một bài toán nhị phân riêng rồi tổng hợp theo mục tiêu.

## 9. Độ bất định và so sánh mô hình

### 9.1. AUC là ước lượng từ một mẫu hữu hạn

ROC-AUC và AP tính trên một tập đánh giá hữu hạn có độ bất định. Khi số mẫu dương rất ít, chỉ một vài mẫu bị xếp sai có thể làm AP hoặc recall thay đổi đáng kể. Khi số mẫu âm ít, FPR cũng có thể dao động mạnh.

Khi so sánh mô hình:

1. Dùng cùng một tập test độc lập và cùng định nghĩa lớp dương.
2. Báo cáo số lượng mẫu dương, mẫu âm và prevalence.
3. Nếu có thể, ước lượng khoảng tin cậy bằng bootstrap trên đơn vị lấy mẫu độc lập.
4. So sánh chênh lệch metric theo bootstrap ghép cặp trên cùng mẫu, thay vì xem hai khoảng tin cậy độc lập như một kiểm định chính thức.
5. Với dữ liệu theo người dùng, thiết bị hoặc episode, bootstrap theo group/episode phù hợp thay vì lấy mẫu từng hàng độc lập.

Khoảng tin cậy hẹp hay rộng phụ thuộc cỡ mẫu và cách lấy mẫu. Không có số lượng mẫu tối thiểu chung cho mọi bài toán; đặc biệt cần đủ positive cases để đánh giá ổn định hiệu năng lớp dương.

### 9.2. So sánh curve thay vì chỉ so sánh AUC

Hai mô hình có thể có AUC gần nhau nhưng đường cong khác nhau ở vùng vận hành quan trọng. Ví dụ, mô hình A có TPR tốt hơn khi FPR dưới 1%, còn mô hình B tốt hơn ở vùng FPR cao. Nếu hệ thống chỉ chấp nhận FPR thấp, vùng đó cần được ưu tiên khi so sánh.

Với PR curve, xem precision ở các mức recall mục tiêu hoặc recall ở mức precision tối thiểu. Nếu chỉ so sánh AP, ta có thể bỏ qua vùng recall mà ứng dụng thực sự cần.

### 9.3. Khi tỷ lệ lớp trong test không giống triển khai

ROC-AUC dựa trên thứ hạng cặp dương-âm nên không trực tiếp đổi chỉ vì prevalence đổi, với điều kiện phân phối score trong từng lớp giữ nguyên. Precision, AP và số lượng cảnh báo chịu ảnh hưởng của prevalence.

Nếu test được lấy mẫu có chủ đích để tăng số mẫu dương, hãy phân biệt:

- Metric xếp hạng theo lớp, như ROC-AUC, được tính trên mẫu có đại diện phù hợp cho từng lớp.
- Precision/AP theo prevalence của tập đánh giá.
- Precision dự kiến ở prevalence mục tiêu, có thể ước lượng bằng công thức ở mục 4 nếu TPR/FPR theo lớp có thể chuyển sang môi trường đó.

Không nên âm thầm gọi precision trên tập cân bằng là precision triển khai. Ghi rõ prevalence và cách điều chỉnh trọng số nếu có.

## 10. Chọn ROC hay PR?

| Tình huống | Nên ưu tiên xem | Vì sao |
| --- | --- | --- |
| Tỷ lệ lớp tương đối cân bằng, cần đánh giá thứ hạng tổng thể | ROC curve và ROC-AUC; xem thêm PR nếu precision quan trọng | ROC mô tả TPR so với FPR trên nhiều threshold. |
| Lớp dương hiếm, cần phát hiện sự kiện hiếm | PR curve và AP, đồng thời xem ROC | Precision phản ánh trực tiếp tỷ lệ cảnh báo đúng trong bối cảnh prevalence. |
| Chi phí false positive rất cao | Precision, FPR và ROC ở vùng FPR thấp; chi phí tại threshold | Cần giới hạn số báo động giả. |
| Chi phí false negative rất cao | Recall/TPR, PR tại recall cao và chi phí tại threshold | Cần kiểm soát tỷ lệ bỏ sót. |
| Chỉ có thể xử lý một số cảnh báo mỗi ngày | Precision và số lượng cảnh báo ở capacity thực tế | Cần biết chất lượng top-k và khối lượng công việc. |
| Cần xác suất có ý nghĩa để ra quyết định | Calibration, log loss/Brier, cùng ROC/PR | AUC đo thứ hạng, không đo độ chính xác xác suất. |

Không có quy tắc rằng ROC luôn tốt hơn PR hoặc PR luôn thay thế ROC. Chúng bổ sung cho nhau. Lựa chọn metric phải bắt đầu từ câu hỏi quyết định, prevalence và chi phí lỗi.

## 11. Lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng nhãn 0/1 thay cho score để tính curve | Chỉ còn một điểm vận hành, mất thông tin về thứ hạng và threshold. | Dùng xác suất hoặc decision score liên tục. |
| Nhầm ROC-AUC là accuracy | AUC đo khả năng xếp hạng trên các cặp dương-âm, không phải tỷ lệ đúng tại threshold. | Báo cáo thêm confusion matrix và metric tại threshold. |
| Cho rằng ROC-AUC cao bảo đảm precision cao | Khi prevalence thấp, false positive vẫn có thể nhiều hơn true positive. | Xem PR curve, prevalence và số cảnh báo. |
| So sánh AP trên hai tập có prevalence rất khác mà không ghi chú | Baseline và precision khác nhau do tỷ lệ lớp. | Báo cáo prevalence và dùng tập đánh giá phù hợp mục tiêu. |
| Gọi AP và trapezoidal PR-AUC là một | Hai cách tính có thể cho kết quả khác. | Ghi rõ phương pháp và thư viện. |
| Chọn threshold bằng test | Test bị dùng trong quá trình lựa chọn, làm metric lạc quan. | Chọn threshold trên validation/CV rồi khóa trước test. |
| Dùng threshold 0.5 như quy tắc bắt buộc | Bỏ qua chi phí lỗi, prevalence và calibration. | Chọn threshold theo mục tiêu và validation. |
| Chỉ nhìn AUC tổng thể | Có thể bỏ qua vùng FPR thấp hoặc recall cao quan trọng. | Xem curve và metric tại vùng vận hành. |
| Coi AUC là calibration | Mô hình xếp hạng tốt vẫn có thể dự đoán xác suất sai. | Đánh giá reliability, Brier score hoặc log loss. |
| Báo cáo AUC mà không có cỡ mẫu positive | Không thấy được độ bất định khi lớp dương ít. | Báo cáo support, prevalence và khoảng tin cậy. |
| Dùng split ngẫu nhiên khi có nhóm hoặc thời gian | Có thể rò rỉ dữ liệu tương quan giữa train và test. | Chia theo group hoặc thời gian đúng kịch bản triển khai. |

## 12. Bài tập tự luyện

### Đề bài

**Bài 1 — Confusion matrix.** Với \(TP=40\), \(FN=10\), \(FP=95\), \(TN=855\), tính TPR, FPR, precision và specificity.

**Bài 2 — ROC point.** Giải thích ý nghĩa của điểm ROC \((FPR=0.10,TPR=0.80)\). Điểm này có xác định precision không nếu chưa biết prevalence?

**Bài 3 — ROC-AUC.** Diễn giải ROC-AUC bằng xác suất so sánh score của một mẫu dương và một mẫu âm. AUC 0.5 có nghĩa gì?

**Bài 4 — PR baseline.** Một tập đánh giá có 3% mẫu dương. Đường cơ sở precision của PR curve xấp xỉ bao nhiêu? Vì sao?

**Bài 5 — Ảnh hưởng prevalence.** Với \(TPR=0.8\) và \(FPR=0.1\), tính precision khi prevalence lần lượt là 5% và 1%.

**Bài 6 — Chọn metric.** Một hệ thống phát hiện lỗi hiếm tạo danh sách để kỹ thuật viên kiểm tra thủ công. Vì sao AP và precision ở capacity thực tế có thể quan trọng hơn accuracy?

**Bài 7 — AP và PR-AUC.** Nêu điểm khác nhau giữa Average Precision và diện tích hình thang trên PR curve. Khi báo cáo cần ghi điều gì?

**Bài 8 — Threshold.** Mô hình đạt ROC-AUC tốt nhưng ở threshold mặc định có recall quá thấp. Nêu cách chọn threshold mới mà không làm rò rỉ test.

**Bài 9 — Calibration.** Vì sao hai mô hình có ROC-AUC như nhau nhưng một mô hình có thể dự đoán xác suất kém tin cậy hơn?

**Bài 10 — Tỷ lệ lớp thay đổi.** Nếu prevalence trong vận hành giảm từ 5% xuống 1%, điều gì có thể xảy ra với precision dù TPR/FPR theo lớp giữ nguyên?

**Bài 11 — Độ bất định.** Vì sao AP đo trên tập chỉ có 12 positive cases có thể dao động mạnh? Đề xuất cách báo cáo bổ sung.

**Bài 12 — Nhiều lớp.** Phân biệt macro, weighted và micro averaging khi tổng hợp ROC-AUC/AP cho nhiều lớp.

### Gợi ý đối chiếu

1. \(TPR=40/(40+10)=0.8\); \(FPR=95/(95+855)=0.1\); precision \(=40/(40+95)\approx0.2963\); specificity \(=855/(855+95)=0.9\).
2. Trong số mẫu âm, 10% bị báo dương; trong số mẫu dương, 80% được phát hiện. Chưa biết prevalence thì không xác định được precision.
3. AUC là xác suất score của mẫu dương cao hơn score mẫu âm, tính nửa điểm cho hòa. 0.5 tương ứng thứ hạng ngẫu nhiên trong kỳ vọng.
4. Baseline xấp xỉ 0.03 vì bộ phân loại ngẫu nhiên có precision kỳ vọng bằng tỷ lệ dương trong tập đánh giá.
5. 5%: \(0.04/(0.04+0.095)\approx0.2963\). 1%: \(0.008/(0.008+0.099)\approx0.0748\).
6. Accuracy có thể cao chỉ nhờ dự đoán lớp âm; AP và precision cho biết thứ hạng/cảnh báo dương có ích đến đâu, còn capacity thực tế quyết định số cảnh báo có thể xử lý.
7. AP tổng hợp precision theo các bước tăng recall, không nội suy tuyến tính; trapezoidal PR-AUC dùng quy tắc hình thang. Cần ghi tên metric, cách tính và thư viện.
8. Dùng validation hoặc cross-validation để chọn threshold theo recall, precision, chi phí hoặc capacity; khóa threshold rồi đánh giá test một lần.
9. AUC chỉ phụ thuộc thứ hạng score. Một mô hình có thể giữ thứ tự nhưng gán xác suất quá cao hoặc quá thấp; cần kiểm tra calibration riêng.
10. Precision thường giảm do số mẫu âm và false positive tăng tương đối so với số positive được phát hiện, theo công thức prevalence.
11. Mỗi positive case có trọng số lớn trong ước lượng recall/precision; bootstrap có thể cho khoảng tin cậy rộng. Báo cáo support, prevalence, khoảng tin cậy và kết quả trên nhiều tập/episode nếu có.
12. Macro lấy trung bình đều giữa lớp; weighted macro trọng số theo support; micro gộp quyết định trước khi tính metric nên lớp nhiều mẫu đóng góp nhiều hơn.

## Ghi nhớ

- ROC curve vẽ TPR theo FPR; ROC-AUC đo khả năng xếp hạng mẫu dương cao hơn mẫu âm trên nhiều threshold.
- PR curve vẽ precision theo recall; baseline precision xấp xỉ prevalence của lớp dương.
- Khi prevalence giảm, precision và AP có thể giảm dù TPR/FPR và ROC curve giữ nguyên.
- ROC-AUC và AP không chọn threshold thay cho mục tiêu vận hành; threshold cần được chọn trên validation theo chi phí hoặc ràng buộc.
- Average Precision và trapezoidal PR-AUC có thể khác nhau; phải ghi rõ cách tính.
- AUC đo thứ hạng, không đo calibration; xác suất cần được đánh giá riêng.
- Với lớp hiếm, báo cáo support, prevalence, curve, metric tại threshold và độ bất định.
- Chia dữ liệu đúng theo thời gian/nhóm và giữ test độc lập để đánh giá không thiên lệch.
