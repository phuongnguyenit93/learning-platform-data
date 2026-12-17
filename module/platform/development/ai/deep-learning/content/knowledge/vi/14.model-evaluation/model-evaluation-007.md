# Phân tích false positive, false negative và lỗi có hệ thống

Một mô hình có thể đạt accuracy cao nhưng vẫn gây ra nhiều quyết định sai trong những trường hợp quan trọng. Ví dụ, hệ thống phát hiện lỗi sản phẩm có thể bỏ sót hàng lỗi (false negative); hệ thống cảnh báo sự cố có thể báo động nhầm (false positive); mô hình phân loại văn bản có thể hoạt động tốt với ngôn ngữ phổ biến nhưng sai có hệ thống với tài liệu dài hoặc miền chuyên ngành.

**False positive (FP)** và **false negative (FN)** mô tả hai loại sai lầm khác nhau theo nhãn mục tiêu. Phân tích chúng giúp hiểu mô hình đang nhầm lẫn điều gì, trong điều kiện nào và vì sao. **Lỗi có hệ thống** (systematic errors) là những sai lệch lặp lại theo một mẫu có thể nhận diện, chẳng hạn tập trung ở một lớp, thiết bị, nhóm thời gian, độ dài chuỗi hoặc quy trình tiền xử lý.

Bài học thuộc chương **Đánh giá mô hình** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua thực nghiệm. Bài này hướng dẫn đọc confusion matrix, đo FP/FN, phân tích lỗi theo nhóm và truy tìm nguyên nhân gốc trước khi quyết định điều chỉnh mô hình.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa TP, FP, TN và FN theo lớp dương đã chọn.
2. Tính precision, recall, specificity, FPR, FNR, F1 và balanced accuracy.
3. Giải thích ảnh hưởng của threshold và sự đánh đổi giữa false positive với false negative.
4. Chọn ngưỡng theo mục tiêu và chi phí sai mà không dùng test set để tuning.
5. Phân biệt lỗi ngẫu nhiên, lỗi có hệ thống, lỗi nhãn, lỗi dữ liệu và lỗi pipeline.
6. Phân tích lỗi theo lớp, nhóm, thời gian, thiết bị, độ tin cậy và điều kiện đầu vào.
7. Vận dụng cách phân tích FP/FN cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
8. Xây dựng quy trình điều tra, khắc phục và xác nhận rằng thay đổi thực sự cải thiện mô hình.

## 1. Bốn kết quả trong phân loại nhị phân

Trong phân loại nhị phân, ta xác định rõ **lớp dương (positive class)** là trạng thái cần phát hiện. Lớp còn lại là **lớp âm (negative class)**. Từ nhãn thật và dự đoán, mỗi mẫu thuộc một trong bốn nhóm:

| Kết quả | Nhãn thật | Dự đoán | Ý nghĩa |
|---|---|---|---|
| **True positive (TP)** | Dương | Dương | Phát hiện đúng một mẫu dương. |
| **False positive (FP)** | Âm | Dương | Báo dương nhầm; còn gọi là false alarm/type I error trong một số ngữ cảnh. |
| **True negative (TN)** | Âm | Âm | Nhận diện đúng một mẫu âm. |
| **False negative (FN)** | Dương | Âm | Bỏ sót một mẫu dương; còn gọi là miss/type II error trong một số ngữ cảnh. |

Ví dụ hệ thống kiểm tra sản phẩm:

- TP: sản phẩm lỗi và hệ thống báo lỗi.
- FP: sản phẩm tốt nhưng hệ thống báo lỗi.
- TN: sản phẩm tốt và hệ thống cho qua.
- FN: sản phẩm lỗi nhưng hệ thống cho qua.

FP và FN luôn phụ thuộc vào **định nghĩa lớp dương**. Nếu đổi lớp dương, vai trò của hai loại lỗi cũng đổi. Vì vậy, báo cáo phải nói rõ lớp nào được xem là positive.

### 1.1. Confusion matrix

Confusion matrix nhị phân thường được trình bày như sau:

| | Dự đoán dương | Dự đoán âm |
|---|---:|---:|
| **Thật dương** | TP | FN |
| **Thật âm** | FP | TN |

Một số thư viện có thể đặt trục hoặc thứ tự nhãn khác nhau. Luôn kiểm tra thứ tự nhãn, positive label và ý nghĩa hàng/cột trước khi diễn giải.

Tổng số mẫu:

\[
N=TP+FP+TN+FN.
\]

Số mẫu dương thật:

\[
N_+=TP+FN.
\]

Số mẫu âm thật:

\[
N_-=TN+FP.
\]

Số dự đoán dương:

\[
\widehat N_+=TP+FP.
\]

Số dự đoán âm:

\[
\widehat N_-=TN+FN.
\]

### 1.2. Ví dụ số

Một bộ kiểm tra 1.000 sản phẩm có 100 sản phẩm lỗi thật và 900 sản phẩm tốt. Hệ thống tạo kết quả:

- TP = 72
- FN = 28
- FP = 48
- TN = 852

Confusion matrix:

| | Dự đoán lỗi | Dự đoán tốt | Tổng nhãn thật |
|---|---:|---:|---:|
| Thật lỗi | 72 | 28 | 100 |
| Thật tốt | 48 | 852 | 900 |
| Tổng dự đoán | 120 | 880 | 1.000 |

Mô hình phát hiện được 72 trong 100 sản phẩm lỗi, nhưng bỏ sót 28 sản phẩm. Đồng thời, trong 120 sản phẩm bị báo lỗi, có 48 sản phẩm thực ra tốt.

Đây là hai góc nhìn khác nhau:

- FP phản ánh lượng báo động nhầm trên các mẫu âm.
- FN phản ánh lượng mẫu dương bị bỏ sót.

Không nên chỉ nhìn tổng số lỗi \(FP+FN=76\), vì một FP và một FN có thể có chi phí vận hành rất khác nhau.

## 2. Các metric liên quan đến FP và FN

### 2.1. Precision

Precision trả lời: **Trong những mẫu mô hình dự đoán dương, bao nhiêu mẫu thực sự dương?**

\[
\boxed{
\operatorname{Precision}
=\frac{TP}{TP+FP}.
}
\]

Precision thấp nghĩa là trong các cảnh báo dương có nhiều FP. Với hệ thống gửi cảnh báo cho con người, precision thấp có thể làm tăng khối lượng kiểm tra và gây mệt mỏi vì báo động.

Nếu \(TP+FP=0\), precision không xác định theo công thức; thư viện có thể trả 0, 1 hoặc cảnh báo tùy tham số. Báo cáo cần nêu quy tắc xử lý trường hợp không có dự đoán dương.

### 2.2. Recall / sensitivity / true positive rate

Recall trả lời: **Trong tất cả mẫu dương thật, mô hình phát hiện được bao nhiêu?**

\[
\boxed{
\operatorname{Recall}
=\operatorname{TPR}
=\operatorname{Sensitivity}
=\frac{TP}{TP+FN}.
}
\]

Recall thấp nghĩa là có nhiều FN. Với phát hiện lỗi nghiêm trọng hoặc sự kiện hiếm, FN có thể đặc biệt tốn kém.

Nếu \(TP+FN=0\), không có mẫu dương thật trong tập đánh giá và recall không thể ước lượng từ tập đó.

### 2.3. Specificity và false positive rate

Specificity đo tỷ lệ mẫu âm được nhận diện đúng:

\[
\boxed{
\operatorname{Specificity}
=\operatorname{TNR}
=\frac{TN}{TN+FP}.
}
\]

False positive rate (FPR) đo tỷ lệ mẫu âm bị dự đoán nhầm thành dương:

\[
\boxed{
\operatorname{FPR}
=\frac{FP}{FP+TN}
=1-\operatorname{Specificity}.
}
\]

FPR có mẫu số là **tất cả mẫu âm thật**, không phải tất cả dự đoán dương.

### 2.4. False negative rate

False negative rate (FNR) là tỷ lệ mẫu dương bị bỏ sót:

\[
\boxed{
\operatorname{FNR}
=\frac{FN}{FN+TP}
=1-\operatorname{Recall}.
}
\]

FNR thấp nghĩa là ít bỏ sót dương tính hơn. Khi theo dõi hệ thống phát hiện sự cố, cần đo FNR trên đúng định nghĩa sự kiện và cửa sổ thời gian.

### 2.5. F1-score

F1 là trung bình điều hòa của precision và recall:

\[
\boxed{
F_1=
2\frac{\operatorname{Precision}\cdot\operatorname{Recall}}
{\operatorname{Precision}+\operatorname{Recall}}
=\frac{2TP}{2TP+FP+FN}.
}
\]

F1 cân bằng precision và recall theo trung bình điều hòa, nhưng không tính TN trực tiếp. Nó hữu ích khi quan tâm cả FP lẫn FN, song không thể thay thế phân tích chi phí nếu hai loại lỗi có hậu quả khác nhau.

### 2.6. Accuracy và balanced accuracy

Accuracy:

\[
\boxed{
\operatorname{Accuracy}
=\frac{TP+TN}{TP+FP+TN+FN}.
}
\]

Balanced accuracy trong phân loại nhị phân là trung bình recall của hai lớp:

\[
\boxed{
\operatorname{BalancedAccuracy}
=\frac{\operatorname{TPR}+\operatorname{TNR}}{2}.
}
\]

Khi dữ liệu mất cân bằng, accuracy có thể cao dù mô hình bỏ sót phần lớn lớp hiếm. Balanced accuracy giúp quan sát cân bằng hơn giữa hai lớp, nhưng vẫn cần xem precision, recall và confusion matrix.

### 2.7. Tính các metric trong ví dụ

Với \(TP=72, FN=28, FP=48, TN=852\):

\[
\operatorname{Precision}
=\frac{72}{72+48}
=\boxed{0.60}.
\]

\[
\operatorname{Recall}
=\frac{72}{72+28}
=\boxed{0.72}.
\]

\[
\operatorname{Specificity}
=\frac{852}{852+48}
\approx\boxed{0.9467}.
\]

\[
\operatorname{FPR}
=\frac{48}{900}
\approx\boxed{0.0533}.
\]

\[
\operatorname{FNR}
=\frac{28}{100}
=\boxed{0.28}.
\]

\[
F_1=\frac{144}{144+48+28}
=\frac{144}{220}
\approx\boxed{0.6545}.
\]

\[
\operatorname{Accuracy}
=\frac{72+852}{1000}
=\boxed{0.924}.
\]

Accuracy 92.4% trông có vẻ cao, nhưng recall chỉ 72%: hệ thống bỏ sót 28% sản phẩm lỗi. Đây là lý do phải đọc nhiều metric cùng nhau.

### 2.8. Precision và FPR không phải cùng một thứ

Hai tỷ lệ dễ nhầm:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{FPR}=\frac{FP}{FP+TN}.
\]

Precision xem **các dự đoán dương**; FPR xem **các mẫu âm thật**. Tỷ lệ nền của lớp dương ảnh hưởng mạnh đến precision.

Một hệ thống có FPR khá thấp vẫn có thể tạo nhiều FP hơn TP nếu lớp dương cực hiếm. Vì vậy, trong bài toán phát hiện sự kiện hiếm, hãy báo cả prevalence (tỷ lệ dương thật), precision, recall và PR curve.

## 3. Đọc lỗi theo mục tiêu vận hành

Không có metric nào luôn quan trọng nhất. Chọn metric theo hậu quả của FP và FN.

| Bối cảnh | FP có thể gây ra | FN có thể gây ra | Metric cần xem |
|---|---|---|---|
| Kiểm tra lỗi sản phẩm | Loại nhầm hàng tốt, tăng chi phí kiểm tra | Hàng lỗi lọt qua | Precision, recall, FPR, FNR, chi phí trên mỗi sản phẩm |
| Phát hiện gian lận | Giao dịch hợp lệ bị chặn | Giao dịch gian lận được chấp nhận | Precision, recall, PR-AUC, chi phí theo loại giao dịch |
| Phân loại email | Email bình thường vào spam | Spam vào hộp thư đến | Precision lớp spam, recall, FPR |
| Phát hiện sự kiện âm thanh | Cảnh báo tiếng động không liên quan | Bỏ lỡ sự kiện cần phát hiện | Event precision/recall, false alarms/hour, miss rate |
| Phát hiện bất thường sensor | Kỹ thuật viên bị gọi không cần thiết | Không phát hiện sự cố | False alarm rate, event recall, thời gian phát hiện |
| Sàng lọc tài liệu | Tài liệu phù hợp bị loại khỏi danh sách | Tài liệu không phù hợp được đưa vào | Precision/recall theo mục tiêu quy trình |

Trong một số ứng dụng, hệ thống không đưa ra quyết định cuối cùng mà chỉ **ưu tiên mẫu cho con người kiểm tra**. Khi đó, chi phí FP có thể là thời gian xem xét; FN có thể là một mẫu quan trọng không được chuyển đến chuyên gia. Cần mô hình hóa đúng quy trình sau dự đoán.

## 4. Threshold làm thay đổi FP và FN

Nhiều mô hình phân loại nhị phân xuất ra xác suất hoặc score \(p(x)\). Ta chọn ngưỡng \(\tau\):

\[
\boxed{
\hat y=
\begin{cases}
1,&p(x)\ge\tau,\\
0,&p(x)<\tau.
\end{cases}
}
\]

Nếu giảm threshold, nhiều mẫu được dự đoán dương hơn. Thông thường:

- Recall tăng hoặc giữ nguyên vì mô hình bắt thêm mẫu dương.
- FP có thể tăng vì một số mẫu âm cũng vượt ngưỡng.
- Precision có thể giảm, nhưng không phải mọi tập dữ liệu đều giảm đơn điệu trong từng bước nhỏ nếu các điểm score rời rạc.
- Nếu tăng threshold, số dự đoán dương thường giảm, có thể giảm FP nhưng tăng FN.

Threshold không phải tham số kiến trúc. Nó là một phần của **quy tắc quyết định** sau khi mô hình tạo score.

### 4.1. Ví dụ hai ngưỡng

Trên cùng 1.000 mẫu, giả sử:

| Threshold | TP | FN | FP | TN |
|---:|---:|---:|---:|---:|
| 0.50 | 72 | 28 | 48 | 852 |
| 0.30 | 88 | 12 | 105 | 795 |

Ở threshold 0.30:

- Recall tăng từ 0.72 lên 0.88.
- FNR giảm từ 0.28 xuống 0.12.
- FPR tăng từ \(48/900\approx0.0533\) lên \(105/900\approx0.1167\).
- Precision giảm từ \(72/120=0.60\) xuống \(88/193\approx0.4560\).

Ngưỡng thấp hơn phát hiện thêm 16 mẫu dương, nhưng tạo thêm 57 FP. Có đáng hay không phụ thuộc chi phí và năng lực xử lý cảnh báo.

### 4.2. ROC curve

ROC curve vẽ:

- Trục x: FPR.
- Trục y: TPR/recall.

Mỗi điểm tương ứng một threshold. Đường cong cho biết trade-off giữa phát hiện dương và báo động nhầm trên các threshold.

ROC-AUC đo khả năng xếp hạng dương cao hơn âm trên các cặp mẫu, không phụ thuộc một threshold duy nhất. Tuy nhiên, khi lớp dương rất hiếm, ROC-AUC có thể tạo cảm giác tốt dù số FP tuyệt đối lớn; nên bổ sung PR curve và precision tại mức recall cần thiết.

### 4.3. Precision-recall curve

PR curve biểu diễn precision theo recall khi thay đổi threshold. Nó đặc biệt hữu ích khi lớp dương hiếm và mục tiêu là phát hiện lớp dương.

Đường precision-recall baseline của một bộ phân loại ngẫu nhiên có precision gần tỷ lệ dương thật (prevalence) trong điều kiện lấy mẫu phù hợp. Vì vậy, báo prevalence giúp người đọc hiểu mức PR-AUC.

PR-AUC không tự xác định threshold triển khai. Vẫn cần chọn operating point theo chi phí, số cảnh báo có thể xử lý hoặc yêu cầu recall.

### 4.4. Chọn threshold theo chi phí sai

Giả sử:

- \(C_{FP}\): chi phí một false positive.
- \(C_{FN}\): chi phí một false negative.

Tổng chi phí trên tập đánh giá:

\[
\boxed{
\operatorname{Cost}
=C_{FP}\cdot FP+C_{FN}\cdot FN.
}
\]

Với ví dụ threshold 0.50 và 0.30, đặt \(C_{FP}=1\), \(C_{FN}=5\):

\[
\operatorname{Cost}_{0.50}
=1\cdot48+5\cdot28
=\boxed{188}.
\]

\[
\operatorname{Cost}_{0.30}
=1\cdot105+5\cdot12
=\boxed{165}.
\]

Dù precision giảm, threshold 0.30 có tổng chi phí giả định thấp hơn vì FN đắt hơn FP. Đây là ví dụ minh họa, không phải kết luận threshold 0.30 luôn tốt hơn.

Nếu score là xác suất hậu nghiệm **được hiệu chuẩn** \(p=P(Y=1\mid x)\), chỉ có chi phí sai \(C_{FP}\), \(C_{FN}\), không có chi phí khác và quyết định độc lập từng mẫu, quy tắc Bayes chọn dương khi:

\[
C_{FP}(1-p)\le C_{FN}p,
\]

tương đương:

\[
\boxed{
p\ge\frac{C_{FP}}{C_{FP}+C_{FN}}.
}
\]

Với \(C_{FP}=1,C_{FN}=5\), threshold lý thuyết là \(1/6\approx0.1667\). Đây là quy tắc lý thuyết dưới giả định nêu trên. Nếu xác suất chưa calibration, chi phí thay đổi theo mẫu hoặc có giới hạn năng lực xử lý, cần chọn ngưỡng bằng validation và mô hình hóa quy trình thực tế.

### 4.5. Chọn threshold đúng cách

1. Huấn luyện mô hình trên train.
2. Tạo score trên validation độc lập.
3. Xác định metric/chi phí hoặc ràng buộc vận hành.
4. Chọn threshold trên validation theo tiêu chí đã định.
5. Khóa threshold cùng checkpoint.
6. Đánh giá một lần trên test sau khi quy trình được chốt.
7. Theo dõi drift và hiệu năng sau triển khai; không tự động dùng test cũ để điều chỉnh liên tục.

Không chọn threshold bằng cách nhìn test rồi báo metric test như một ước lượng độc lập.

## 5. Phân tích lỗi có hệ thống là gì?

Một lỗi riêng lẻ có thể chỉ là biến động ngẫu nhiên. **Lỗi có hệ thống** xuất hiện lặp lại trong một điều kiện hoặc nhóm có đặc điểm chung.

Ví dụ:

- FP tập trung ở ảnh chụp ban đêm.
- FN chủ yếu xảy ra với vật thể nhỏ hoặc bị che khuất.
- Mô hình nhận dạng tiếng nói thường bỏ sót từ ở cuối câu khi có tiếng ồn.
- Phân loại văn bản nhầm câu phủ định thành khẳng định.
- Mô hình dự báo bỏ lỡ sự kiện ngắn nhưng đột ngột.
- GNN dự đoán sai nhiều nút có degree thấp hoặc thuộc loại nút mới.

Phân tích có hệ thống đi tìm **mẫu sai lặp lại**, không chỉ thu thập một số ví dụ dễ gây chú ý.

### 5.1. Các chiều phân tích (slices)

Có thể phân nhóm lỗi theo:

- **Lớp:** lớp nào có FP/FN cao?
- **Độ tin cậy:** lỗi ở score gần threshold hay lỗi rất tự tin?
- **Đặc trưng đầu vào:** độ sáng, độ dài, nhiễu, missing rate, kích thước.
- **Nguồn/thiết bị:** camera, micro, sensor, nguồn tài liệu.
- **Thời gian:** ca làm việc, ngày, mùa, giai đoạn trước/sau cập nhật.
- **Nhóm cấu trúc:** bệnh nhân, người nói, tài liệu, chuỗi, đồ thị hoặc node type.
- **Pipeline:** phiên bản tokenizer, resize, chuẩn hóa, graph construction.
- **Điều kiện vận hành:** latency, batch size, model version, threshold.

Mỗi slice cần có số mẫu và số lỗi. Một tỷ lệ 50% từ 2 mẫu không có độ tin cậy giống 50% từ 2.000 mẫu.

### 5.2. Bảng phân tích lỗi theo nhóm

Ví dụ giả định một mô hình phát hiện sản phẩm lỗi:

| Nhóm ảnh | Số mẫu dương thật | FN | Recall |
|---|---:|---:|---:|
| Ánh sáng tốt | 60 | 8 | 0.867 |
| Ánh sáng yếu | 40 | 20 | 0.500 |
| **Tổng** | **100** | **28** | **0.720** |

Recall tổng thể 72% che giấu việc recall ở ảnh thiếu sáng chỉ 50%. Đây là dấu hiệu cần điều tra.

Có thể xem thêm FP theo nhóm ảnh âm:

| Nhóm ảnh âm | Số mẫu âm thật | FP | FPR |
|---|---:|---:|---:|
| Ánh sáng tốt | 500 | 15 | 0.030 |
| Ánh sáng yếu | 400 | 33 | 0.0825 |
| **Tổng** | **900** | **48** | **0.0533** |

Cả FNR và FPR đều cao hơn ở ảnh thiếu sáng. Có thể nguyên nhân là chất lượng ảnh, thiết bị, nhãn, preprocessing hoặc dữ liệu train thiếu đại diện. Bảng chỉ chỉ ra **mối liên hệ**, chưa chứng minh nguyên nhân.

### 5.3. Phân biệt tỷ lệ lỗi và số lỗi tuyệt đối

Một nhóm lớn có thể đóng góp nhiều FP dù FPR thấp; nhóm nhỏ có thể có FPR cao nhưng chỉ vài trường hợp.

Vì vậy, báo cả:

- Số mẫu trong slice.
- Số FP/FN.
- Tỷ lệ FP/FN hoặc FPR/FNR theo mẫu số phù hợp.
- Khoảng tin cậy hoặc mức bất định khi cần.
- Tỷ lệ của slice trong tổng dữ liệu.

Không xếp hạng nhóm chỉ theo số lỗi tuyệt đối nếu kích thước nhóm khác nhau.

## 6. Quy trình phân tích FP/FN từ đầu đến cuối

~~~mermaid
flowchart TD
    A["Chốt checkpoint, dataset và threshold"] --> B["Tính confusion matrix và metric"]
    B --> C["Tách FP và FN"]
    C --> D["Gắn metadata / chia slice"]
    D --> E["Xem ví dụ sai và ví dụ đúng tương ứng"]
    E --> F["Phân loại nguyên nhân khả dĩ"]
    F --> G["Kiểm tra nhãn, dữ liệu, pipeline, mô hình"]
    G --> H["Đề xuất thay đổi có kiểm soát"]
    H --> I["Chạy lại validation và ablation"]
    I --> J["Xác nhận trên test đã khóa / tập mới phù hợp"]
    J --> K["Ghi nhận, triển khai và giám sát"]
~~~

### 6.1. Bước 1 — Cố định điều kiện đánh giá

Trước khi phân tích, ghi:

- Model/checkpoint ID và code revision.
- Dataset version, split và thời gian dữ liệu.
- Threshold hoặc quy tắc argmax.
- Positive label, class mapping và metric definition.
- Preprocessing, tokenizer, sample rate hoặc graph snapshot.
- Phiên bản thư viện và cấu hình suy luận liên quan.

Nếu model hoặc threshold đổi trong lúc thu thập lỗi, các mẫu FP/FN có thể không còn cùng định nghĩa.

### 6.2. Bước 2 — Tạo danh sách lỗi có thể truy vết

Mỗi mẫu lỗi nên có tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| sample_id | ID ổn định để truy lại dữ liệu gốc |
| y_true | Nhãn thật hoặc trạng thái đã xác minh |
| y_pred | Nhãn dự đoán theo threshold hiện tại |
| score/probability | Điểm hoặc xác suất mô hình |
| error_type | TP, FP, TN hoặc FN |
| model_version | Checkpoint/phiên bản mô hình |
| dataset_version | Phiên bản dữ liệu và nhãn |
| slice metadata | Thời gian, nguồn, thiết bị, nhóm, độ dài... |
| annotation_status | Nhãn đã xác minh hay còn nghi vấn |

Không lưu thêm dữ liệu nhạy cảm không cần thiết. Khi chia sẻ báo cáo, sử dụng ID nội bộ hoặc ví dụ đã được phép sử dụng.

### 6.3. Bước 3 — Xem ví dụ sai cùng các ví dụ đối chứng

Với mỗi nhóm FP/FN:

- Chọn mẫu theo quy tắc xác định, chẳng hạn score cao nhất, score gần threshold, hoặc lấy mẫu ngẫu nhiên.
- So sánh với TP/TN tương tự để xem khác biệt đầu vào.
- Kiểm tra nhãn thật, chất lượng dữ liệu và metadata.
- Ghi nhận các giả thuyết nguyên nhân trước khi thay đổi mô hình.

Chỉ xem các ví dụ sai có score cao có thể bỏ sót lỗi phổ biến ở vùng gần threshold. Chỉ xem ví dụ ngẫu nhiên có thể bỏ qua các trường hợp nghiêm trọng. Nên kết hợp mẫu đại diện, mẫu rủi ro cao và mẫu ngẫu nhiên.

### 6.4. Bước 4 — Phân loại nguyên nhân

Một taxonomy thực tế:

1. **Lỗi nhãn (label error):** nhãn sai, hướng dẫn gán nhãn mơ hồ, disagreement giữa người gán nhãn.
2. **Lỗi chất lượng dữ liệu:** ảnh hỏng, âm thanh clipping, văn bản mất dấu, sensor thiếu mẫu, graph edge sai.
3. **Lỗi coverage:** train không có đủ ví dụ đại diện cho một nhóm/điều kiện.
4. **Lỗi biểu diễn/mô hình:** đặc trưng không phân biệt được trường hợp, receptive field hoặc context không đủ.
5. **Lỗi pipeline:** khác chuẩn hóa, tokenizer, đơn vị đo, padding, thứ tự lớp hoặc preprocessing train/inference.
6. **Lỗi quyết định:** threshold, calibration hoặc chi phí FP/FN chưa phù hợp.
7. **Distribution shift:** dữ liệu vận hành khác baseline train/validation.
8. **Lỗi đánh giá:** split leakage, duplicate, metric implementation sai hoặc mapping nhãn không nhất quán.

Một lỗi có thể có nhiều nguyên nhân đồng thời. Ví dụ ảnh thiếu sáng vừa ít xuất hiện trong train, vừa bị preprocessing clip cường độ; không nên buộc mọi trường hợp vào một nhãn nguyên nhân duy nhất nếu bằng chứng chưa đủ.

### 6.5. Bước 5 — Kiểm tra giả thuyết trước khi sửa

Ví dụ giả thuyết “FN cao do ảnh thiếu sáng”:

- Kiểm tra ảnh gốc và thống kê độ sáng.
- Xem recall theo nhóm độ sáng với số mẫu đủ lớn.
- Xác nhận nhãn của các ảnh bị bỏ sót.
- Kiểm tra pipeline resize/normalization giữa train và inference.
- So sánh chất lượng trên một tập validation có phân tầng theo điều kiện ánh sáng.
- Chạy thử augmentation hoặc bổ sung dữ liệu có kiểm soát.

Nếu thêm augmentation làm recall thiếu sáng tăng nhưng precision giảm mạnh ở điều kiện khác, cần báo trade-off chứ không chỉ báo kết quả thuận lợi.

## 7. Phân tích lỗi trong bài toán đa lớp và đa nhãn

### 7.1. Multiclass: one-vs-rest cho từng lớp

Với \(C\) lớp loại trừ nhau, confusion matrix có shape \([C,C]\). Theo quy ước hàng là nhãn thật, cột là dự đoán:

\[
M_{ij}=\#\{n:y_n=i,\hat y_n=j\}.
\]

Với lớp \(c\), xem lớp đó là positive và tất cả lớp còn lại là negative:

\[
TP_c=M_{cc},
\]

\[
FN_c=\sum_{j\ne c}M_{cj},
\]

\[
FP_c=\sum_{i\ne c}M_{ic},
\]

\[
TN_c=\sum_{i\ne c}\sum_{j\ne c}M_{ij}.
\]

Nhờ vậy, có thể xác định lớp nào thường bị **nhầm thành lớp khác** (FN) và lớp nào thường **nhận nhầm mẫu từ các lớp khác** (FP).

Ví dụ lớp “xe tải” có FN cao vì thường bị dự đoán thành “xe buýt”; đồng thời lớp “xe buýt” có FP từ các ảnh xe tải. Đây là một cặp nhầm lẫn có thể gợi ý xem xét kích thước, góc chụp hoặc đặc trưng phân biệt.

### 7.2. Macro, micro và weighted averaging

- **Macro average:** tính metric từng lớp rồi lấy trung bình đều. Lớp hiếm có trọng số ngang lớp phổ biến.
- **Micro average:** cộng TP/FP/FN của các lớp trước rồi tính metric. Lớp có nhiều mẫu thường chi phối.
- **Weighted average:** trung bình theo support (số mẫu thật của mỗi lớp).

Không có cách gộp nào luôn đúng. Nếu quan tâm năng lực trên từng lớp, macro-F1 và per-class recall hữu ích; nếu quan tâm tổng lượng dự đoán, micro metric có thể phù hợp. Luôn báo per-class metric khi lớp có ý nghĩa khác nhau.

### 7.3. Multilabel: mỗi nhãn có một quyết định

Với multilabel, mỗi mẫu có vector nhãn \(\mathbf y\in\{0,1\}^C\) và xác suất sigmoid \(\mathbf p\). Mỗi nhãn có threshold riêng hoặc threshold chung:

\[
\hat y_c=\mathbb1[p_c\ge\tau_c].
\]

Tính TP/FP/FN/TN cho từng nhãn theo one-vs-rest. Một mẫu có thể tạo nhiều lỗi: FP ở nhãn A và FN ở nhãn B.

Nên báo:

- Per-label precision/recall/F1.
- Micro và macro metric.
- Exact match/subset accuracy nếu cần đo toàn bộ vector nhãn đúng.
- Tỷ lệ nhãn thiếu, nhãn không chắc chắn và quy tắc xử lý.

Nếu nhãn thật không đầy đủ (positive-unlabeled hoặc missing annotation), một dự đoán dương chưa được gán nhãn có thể bị tính FP sai. Cần xác minh chính sách gán nhãn trước khi kết luận.

## 8. Lỗi trong object detection và segmentation

FP/FN ở detection không hoàn toàn giống phân loại một nhãn trên toàn ảnh.

### 8.1. Object detection

Trong object detection, một dự đoán bounding box thường được ghép với ground truth nếu:

- Cùng lớp theo quy tắc đánh giá.
- Intersection over Union (IoU) vượt ngưỡng quy định.
- Được ghép theo thuật toán matching của evaluator, thường mỗi ground-truth chỉ ghép một detection.

Một detection không được ghép có thể tính là FP; một ground-truth không có detection phù hợp có thể tính là FN. Vì thế FP/FN phụ thuộc cả score threshold, IoU threshold, NMS và quy tắc matching.

Các dạng lỗi thường gặp:

- **Localization error:** box lệch nên IoU không đủ.
- **Classification error:** box đúng vùng nhưng sai lớp.
- **Duplicate detection:** nhiều box dự đoán cùng một vật thể; box thừa có thể là FP.
- **Missed object:** vật thể thật không được phát hiện, tạo FN.
- **Background false alarm:** mô hình báo vật thể ở vùng nền.

Khi phân tích, cần tách score threshold và IoU threshold. Thay đổi một trong hai có thể làm số FP/FN thay đổi đáng kể.

### 8.2. Segmentation

Trong segmentation, TP/FP/FN thường được tính theo pixel hoặc voxel cho từng lớp. Ví dụ lớp tổn thương:

- TP: pixel tổn thương thật được dự đoán tổn thương.
- FP: pixel nền bị dự đoán tổn thương.
- FN: pixel tổn thương bị dự đoán nền.

Metric Dice và IoU liên hệ với TP/FP/FN:

\[
\operatorname{Dice}
=\frac{2TP}{2TP+FP+FN},
\]

\[
\operatorname{IoU}
=\frac{TP}{TP+FP+FN}.
\]

Cần xác định cách xử lý pixel ignore, class background, ảnh không có đối tượng và cách trung bình theo ảnh hay theo toàn bộ pixel. Một ảnh lớn có thể chi phối metric nếu gộp tất cả pixel; mean theo ảnh trả lời câu hỏi khác.

## 9. Lỗi theo miền dữ liệu

### 9.1. Ảnh và video

Các nhóm lỗi nên kiểm tra:

- Điều kiện sáng/tối, bóng, phản xạ và màu sắc.
- Kích thước vật thể, độ phân giải, blur, occlusion.
- Góc camera, thiết bị, vị trí và thời gian chụp.
- Nền và bối cảnh dễ gây shortcut learning.
- Nhóm lớp gần giống nhau hoặc vật thể hiếm.
- Video: frame lặp, chuyển động nhanh, độ trễ và lỗi theo đoạn.

Ví dụ mô hình phân loại bệnh cây tạo FN ở ảnh lá có triệu chứng nhỏ. Có thể do resize làm mất chi tiết, dữ liệu train thiếu giai đoạn bệnh sớm hoặc nhãn không nhất quán. Hãy so sánh ảnh gốc, ảnh sau preprocessing và vùng attention/feature khi phù hợp; không kết luận nguyên nhân chỉ từ heatmap.

Với detection, xem box miss, localization, class confusion và duplicate detection riêng. Với segmentation, phân tích lỗi biên, vùng nhỏ và lớp có diện tích thấp.

### 9.2. Âm thanh và tiếng nói

Các nhóm lỗi:

- Tỷ lệ tín hiệu trên nhiễu (SNR), tiếng ồn nền và tiếng vọng.
- Micro, sample rate, codec, gain và channel.
- Accent, tốc độ nói, giọng chồng lấn và người nói mới.
- Từ hiếm, tên riêng, từ ngoài từ vựng.
- Độ dài bản ghi, im lặng đầu/cuối và phân đoạn.

Trong ASR, các lỗi từ vựng thường được chia thành:

- **Substitution (S):** từ dự đoán thay cho từ thật.
- **Deletion (D):** từ thật bị bỏ.
- **Insertion (I):** từ được chèn thêm.

Word Error Rate:

\[
\boxed{
WER=\frac{S+D+I}{N_{\mathrm{ref}}},
}
\]

với \(N_{\mathrm{ref}}\) là số từ trong transcript tham chiếu. Deletion gần với dạng bỏ sót, insertion gần với dạng báo thừa, nhưng không nên đồng nhất hoàn toàn với FN/FP của phân loại nhị phân: WER đánh giá chuỗi và alignment ở cấp từ.

Với phát hiện âm thanh sự kiện, cần xem event-based precision/recall, số false alarms mỗi giờ và miss rate theo sự kiện; đếm frame độc lập có thể không phản ánh đúng trải nghiệm vận hành.

### 9.3. Văn bản và ngôn ngữ

Các nhóm lỗi:

- Ngôn ngữ, phương ngữ, code-switching và từ hiếm.
- Độ dài câu/tài liệu, tài liệu có cấu trúc đặc biệt.
- Phủ định, mỉa mai, ngữ cảnh xa và tham chiếu đại từ.
- Tên riêng, số, đơn vị và ký tự đặc biệt.
- Domain shift giữa nguồn train và nguồn sử dụng.
- Lỗi tokenizer, truncation và normalization.

Ví dụ bộ phân loại cảm xúc tạo FP “tích cực” cho câu có từ tích cực nhưng có phủ định (“không hài lòng”). Cần kiểm tra câu đầy đủ, ngữ cảnh, cách cắt đoạn và nhãn. Nếu chỉ nhìn token nổi bật, ta có thể bỏ qua tương tác ngữ nghĩa.

Với retrieval, FP có thể là tài liệu không liên quan được xếp hạng cao; FN có thể là tài liệu liên quan không xuất hiện trong top-k. Dùng precision@k, recall@k, MRR hoặc nDCG theo định nghĩa relevance thay vì ép mọi vấn đề vào confusion matrix nhị phân đơn giản.

### 9.4. Chuỗi thời gian

Các nhóm lỗi:

- Mùa vụ, ngày trong tuần, giờ trong ngày.
- Sensor/thiết bị, thay đổi hiệu chuẩn và missing data.
- Forecast horizon ngắn/dài.
- Đột biến, sự kiện ngắn, chuyển chế độ và drift.
- Độ trễ nhãn hoặc dữ liệu đến muộn.

Trong phát hiện bất thường chuỗi thời gian:

- FP có thể là cảnh báo trong giai đoạn hoạt động bình thường.
- FN có thể là sự cố thật không được phát hiện.
- Một sự kiện kéo dài nhiều điểm có thể tạo nhiều FP/FN nếu đánh giá theo từng timestamp.

Cần xác định **event matching**: một cảnh báo trong khoảng dung sai trước/sau sự kiện có được tính phát hiện đúng không? Bao nhiêu cảnh báo liên tiếp được gộp thành một event? Có yêu cầu phát hiện trước thời hạn hay không? Metric event-based và point-based trả lời câu hỏi khác nhau.

Với forecasting, FP/FN chỉ áp dụng trực tiếp nếu dự đoán được chuyển thành quyết định nhị phân, ví dụ vượt ngưỡng cảnh báo. Với dự báo giá trị liên tục, hãy phân tích residual dương/âm, MAE/RMSE theo horizon và lỗi theo chế độ vận hành.

### 9.5. Đồ thị

Các nhóm lỗi:

- Degree thấp/cao và node mới (cold-start).
- Node type, edge type hoặc cộng đồng.
- Graph snapshot, thời điểm tạo cạnh và temporal neighborhood.
- Mức homophily/heterophily.
- Negative sampling và cách chọn candidate.
- Thiếu cạnh, cạnh sai hoặc node feature thiếu.

Trong node classification, FP/FN được tính one-vs-rest theo lớp; cần xem theo degree, loại nút và cộng đồng. Trong link prediction, negative sampling quyết định phần lớn các cặp được xem là âm; nếu negative sample quá dễ hoặc có false negatives (cặp chưa quan sát nhưng thực ra có quan hệ), metric có thể không phản ánh đúng chất lượng.

Không để cạnh hoặc nhãn tương lai rò rỉ vào tập huấn luyện nếu mục tiêu là dự đoán trên graph snapshot tương lai.

## 10. Lỗi có hệ thống và distribution shift

Một mô hình có thể hoạt động tốt trên validation nhưng gặp nhiều lỗi có hệ thống khi phân phối dữ liệu thay đổi.

Ví dụ:

- Camera mới làm độ sáng và màu sắc khác.
- Micro mới thay đổi dải tần hoặc gain.
- Nguồn văn bản mới dùng từ vựng khác.
- Sensor mới có đơn vị hoặc tần suất lấy mẫu khác.
- Graph vận hành có tỷ lệ node/edge mới khác baseline train.

Phân tích FP/FN theo thời gian và nguồn giúp phát hiện sự thay đổi này. Nhưng cần phân biệt:

- **Input drift:** phân phối \(P(X)\) thay đổi.
- **Label shift:** tỷ lệ lớp \(P(Y)\) thay đổi trong một số giả định.
- **Concept drift:** quan hệ \(P(Y\mid X)\) thay đổi.
- **Data quality incident:** schema, đơn vị, missingness hoặc dữ liệu lỗi.
- **Decision-policy shift:** threshold hoặc chi phí vận hành đã thay đổi.

Không thể suy ra concept drift chỉ từ việc FPR tăng; cần nhãn thật và kiểm tra pipeline/nhóm liên quan.

### 10.1. Theo dõi theo thời gian

Có thể lập bảng theo tuần hoặc phiên bản nguồn:

| Cửa sổ | Số mẫu | Prevalence | Precision | Recall | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|
| Tuần 1 | 10.000 | 10% | 0.70 | 0.80 | 0.04 | 0.20 |
| Tuần 2 | 9.500 | 8% | 0.66 | 0.78 | 0.05 | 0.22 |
| Tuần 3 | 11.000 | 5% | 0.52 | 0.79 | 0.07 | 0.21 |

Các số liệu chỉ là ví dụ giả định. Precision giảm trong khi recall gần như giữ nguyên có thể liên quan đến prevalence giảm, FPR tăng hoặc cả hai. Không nên chỉ dựa vào precision để kết luận mô hình suy giảm; hãy kiểm tra confusion counts và prevalence.

### 10.2. Phân biệt thay đổi prevalence và thay đổi chất lượng phân biệt

Precision có thể thay đổi dù TPR và FPR giữ nguyên, chỉ vì tỷ lệ dương thật thay đổi. Với prevalence \(\pi=P(Y=1)\):

\[
\operatorname{Precision}
=\frac{\operatorname{TPR}\cdot\pi}
{\operatorname{TPR}\cdot\pi+\operatorname{FPR}(1-\pi)}.
\]

Công thức này cho thấy khi \(\pi\) giảm, precision có thể giảm ngay cả khi TPR/FPR không đổi. Vì vậy, khi so sánh các cửa sổ thời gian, cần báo prevalence, TPR, FPR và precision cùng nhau.

## 11. Kiểm tra confidence và calibration của lỗi

Một FP có score 0.51 và một FP có score 0.999 có thể cần cách điều tra khác nhau:

- Lỗi gần threshold có thể liên quan đến quyết định/ngưỡng hoặc mẫu mơ hồ.
- Lỗi rất tự tin có thể cho thấy mô hình học shortcut, dữ liệu ngoài phân phối, nhãn sai hoặc calibration kém.

### 11.1. Phân nhóm theo score

Với mỗi mẫu, lưu score và error type. Có thể chia các khoảng score:

| Khoảng score dự đoán dương | Số FP | Số TP | Câu hỏi |
|---|---:|---:|---|
| Gần threshold | ... | ... | Có cần thay threshold hoặc thêm bước review? |
| Trung bình | ... | ... | Có nhóm đặc trưng nào bị lẫn? |
| Rất cao | ... | ... | Có shortcut, lỗi nhãn hoặc shift? |

Không nên chỉ xem độ tự tin mà bỏ qua nhãn và dữ liệu. Score cao không chứng minh mô hình “biết chắc”; đó chỉ là mức điểm do mô hình xuất ra.

### 11.2. Reliability diagram và calibration

Một mô hình được calibration tốt khi trong nhóm dự đoán khoảng 0.8, tỷ lệ dương thật xấp xỉ 0.8. Có thể kiểm tra bằng reliability diagram, Brier score hoặc Expected Calibration Error (ECE).

Calibration quan trọng khi threshold được diễn giải như xác suất và khi dùng công thức chi phí Bayes. Nếu xác suất không được hiệu chuẩn, threshold lý thuyết dựa trên \(C_{FP},C_{FN}\) có thể không phù hợp.

Calibration cần được kiểm tra trên validation phù hợp; nếu dùng temperature scaling hoặc phương pháp hiệu chỉnh khác, phải fit trên validation/calibration set, không fit trên test.

## 12. Tìm nguyên nhân gốc và chọn biện pháp khắc phục

Không phải mọi FP/FN đều cần tăng kích thước mô hình. Hãy nối loại nguyên nhân với biện pháp phù hợp.

| Nguyên nhân có bằng chứng | Biện pháp có thể thử | Điều cần đo lại |
|---|---|---|
| Nhãn sai hoặc mơ hồ | Rà soát guideline, adjudication, sửa nhãn có kiểm soát | Metric trên tập nhãn đã xác minh |
| Thiếu ví dụ một điều kiện | Thu thập/bổ sung dữ liệu đại diện, augmentation hợp lý | Recall/precision theo slice và toàn cục |
| Pipeline train/inference khác | Sửa chuẩn hóa, tokenizer, sample rate, đơn vị hoặc mapping lớp | Kiểm tra parity và metric |
| Threshold không phù hợp chi phí | Chọn threshold trên validation theo cost/constraint | FP/FN, cost, capacity |
| Calibration kém | Temperature scaling hoặc phương pháp hiệu chuẩn | Reliability, Brier/ECE, cost tại threshold |
| Mô hình thiếu khả năng phân biệt | Thử biểu diễn/kiến trúc/loss phù hợp | Ablation, per-class metric, compute |
| Dữ liệu đổi theo thời gian | Giám sát, cập nhật dữ liệu, retrain có kiểm soát | Performance trên cửa sổ mới và tập cũ |
| Lỗi do mất cân bằng lớp | Sampling/weighting hoặc threshold theo mục tiêu | Precision-recall, calibration, nhóm hiếm |

### 12.1. Không sửa mô hình trước khi kiểm tra nhãn

Một FP có thể thực ra là mẫu được gán nhãn âm sai. Nếu huấn luyện thêm trên nhãn sai, mô hình có thể học sâu hơn sai lệch đó.

Quy trình rà soát nhãn nên:

1. Lấy mẫu FP/FN theo quy tắc xác định.
2. Cho người có chuyên môn xem lại theo guideline.
3. Ghi trạng thái đồng thuận/không chắc chắn.
4. Không tự động đổi nhãn chỉ vì mô hình dự đoán khác.
5. Nếu sửa nhãn, version dataset và đánh giá lại các comparator liên quan.

### 12.2. Chọn threshold hay huấn luyện lại?

Nếu ranking tốt nhưng operating point chưa phù hợp, thay threshold có thể đủ. Nếu mô hình không xếp hạng được các trường hợp cần phát hiện, thay threshold chỉ di chuyển trade-off và không tạo thêm khả năng phân biệt.

Dấu hiệu cần xem:

- ROC/PR curve có vùng vận hành đáp ứng yêu cầu không?
- FP/FN có tập trung quanh threshold hay có nhiều lỗi score rất tự tin?
- Có nhóm dữ liệu nào mà score phân biệt kém rõ rệt?
- Calibration có phù hợp với mục tiêu quyết định không?
- Thay đổi threshold có tạo khối lượng cảnh báo vượt năng lực vận hành không?

Nếu curve không đạt yêu cầu, cần xem lại dữ liệu, biểu diễn, nhãn hoặc kiến trúc thay vì chỉ điều chỉnh ngưỡng.

### 12.3. Đánh giá sau khi sửa

Mỗi biện pháp cần có thí nghiệm xác nhận:

- Baseline trước thay đổi.
- Một thay đổi có chủ đích.
- Cùng dataset/split và metric chính.
- Nhiều seed nếu huấn luyện lại.
- Slice metrics để kiểm tra lỗi đã giảm ở nhóm mục tiêu.
- Kiểm tra không làm tăng lỗi nghiêm trọng ở nhóm khác.
- Chi phí và latency.
- Test độc lập hoặc tập vận hành mới theo protocol đã khóa.

Nếu chỉ báo “FN giảm” mà không báo FP tăng bao nhiêu, kết luận chưa đầy đủ.

## 13. Thực hành Python: tính confusion matrix và phân tích threshold

Đoạn mã sau sử dụng NumPy để tính confusion counts, precision, recall, specificity, FPR, FNR và F1 cho một ví dụ nhị phân. Nó không dùng thư viện học máy; mục đích là kiểm tra định nghĩa và mẫu số.

~~~python
import numpy as np

# 100 mẫu dương thật, sau đó là 900 mẫu âm thật.
y_true = np.concatenate([
    np.ones(100, dtype=int),
    np.zeros(900, dtype=int),
])

# Score được dựng để tạo đúng số TP/FP ở hai threshold minh họa.
scores = np.concatenate([
    np.linspace(0.51, 0.99, 72),  # 72 positive vượt 0.50
    np.linspace(0.31, 0.49, 16),  # thêm 16 positive khi threshold 0.30
    np.linspace(0.01, 0.29, 12),  # 12 positive còn lại
    np.linspace(0.51, 0.99, 48),  # 48 negative vượt 0.50
    np.linspace(0.31, 0.49, 57),  # thêm 57 negative khi threshold 0.30
    np.linspace(0.01, 0.29, 795), # negative còn lại
])

def binary_metrics(y, score, threshold):
    pred = (score >= threshold).astype(int)

    tp = int(np.sum((y == 1) & (pred == 1)))
    fn = int(np.sum((y == 1) & (pred == 0)))
    fp = int(np.sum((y == 0) & (pred == 1)))
    tn = int(np.sum((y == 0) & (pred == 0)))

    def safe_div(a, b):
        return float(a / b) if b else float("nan")

    precision = safe_div(tp, tp + fp)
    recall = safe_div(tp, tp + fn)
    specificity = safe_div(tn, tn + fp)
    fpr = safe_div(fp, fp + tn)
    fnr = safe_div(fn, fn + tp)
    f1 = safe_div(2 * tp, 2 * tp + fp + fn)

    return {
        "threshold": threshold,
        "TP": tp, "FP": fp, "TN": tn, "FN": fn,
        "precision": precision,
        "recall": recall,
        "specificity": specificity,
        "FPR": fpr,
        "FNR": fnr,
        "F1": f1,
    }

for threshold in (0.50, 0.30):
    result = binary_metrics(y_true, scores, threshold)
    print(result)
~~~

Với cách ghép dữ liệu và score như trên, hai ngưỡng tạo ra các confusion counts đã nêu:

- Threshold 0.50: TP=72, FN=28, FP=48, TN=852.
- Threshold 0.30: TP=88, FN=12, FP=105, TN=795.

Khi dùng dữ liệu thực, cần đảm bảo score và y_true được ghép theo **cùng sample ID**; không ghép riêng theo lớp như ví dụ minh họa. Mã thực tế nên lấy dự đoán từ cùng một thứ tự dữ liệu và xác nhận mapping positive label.

### 13.1. Tạo danh sách FP và FN để điều tra

~~~python
threshold = 0.50
pred = (scores >= threshold).astype(int)

fp_indices = np.flatnonzero((y_true == 0) & (pred == 1))
fn_indices = np.flatnonzero((y_true == 1) & (pred == 0))

print("FP count:", len(fp_indices))
print("FN count:", len(fn_indices))

# Trong pipeline thật, dùng các index này tra sample_id,
# metadata, nhãn đã xác minh và đường dẫn artifact được phép truy cập.
~~~

Không nên chỉ lưu index theo vị trí trong một dataframe đã được shuffle. Hãy lưu sample ID ổn định để truy vết đúng dữ liệu gốc và phiên bản nhãn.

## 14. Báo cáo phân tích lỗi

Một báo cáo tốt nên cho biết **lỗi nào, ở đâu, nhiều đến mức nào, nguyên nhân nào có bằng chứng và thay đổi nào đã được kiểm chứng**.

### 14.1. Bảng tổng quan

| Thành phần | Nội dung nên ghi |
|---|---|
| Model | Model ID, checkpoint, code revision |
| Data | Dataset version, split, thời gian, nguồn |
| Decision rule | Positive label, threshold, class mapping |
| Confusion counts | TP, FP, TN, FN hoặc ma trận đa lớp |
| Metrics | Precision, recall, FPR, FNR, F1, metric chính |
| Slices | Lớp, thiết bị, thời gian, độ dài, nhóm nguồn |
| Error examples | Sample ID, score, nhãn, dự đoán, trạng thái review |
| Root-cause hypotheses | Nhãn, chất lượng, coverage, pipeline, model, threshold, shift |
| Actions | Thay đổi đề xuất và giả thuyết |
| Validation | Kết quả trước/sau, CI/seed, metric phụ |
| Risks | Lỗi tăng ở nhóm nào, chi phí và giới hạn |
| Decision | Giữ, sửa, thu thập thêm dữ liệu hoặc đánh giá tiếp |

### 14.2. Ví dụ kết luận có căn cứ

Một kết luận nên có phạm vi cụ thể, ví dụ:

“Trên validation version X, ở threshold 0.5, mô hình có recall 0.72 và FPR 0.053. Phân tích theo điều kiện ảnh cho thấy recall ở nhóm thiếu sáng thấp hơn nhóm đủ sáng; việc rà soát mẫu xác nhận một phần FN liên quan đến ảnh mờ và nhãn không nhất quán. Sau khi sửa preprocessing và bổ sung dữ liệu đã xác minh, recall nhóm thiếu sáng tăng ..., trong khi FPR toàn bộ thay đổi ... . Kết quả cần được xác nhận trên test đã khóa và các nguồn camera mới.”

Các dấu ba chấm phải được thay bằng kết quả đo thực. Không được gọi một giả thuyết nguyên nhân là kết luận nếu chưa kiểm tra.

## 15. Những sai lầm thường gặp

| Sai lầm | Vì sao gây hiểu nhầm | Cách khắc phục |
|---|---|---|
| Không định nghĩa positive class | FP/FN bị đảo nghĩa | Ghi rõ nhãn dương và mapping lớp. |
| Chỉ báo accuracy | Che giấu FN/FP ở lớp hiếm | Báo confusion matrix, precision, recall, FPR/FNR và metric phù hợp. |
| Nhầm precision với FPR | Dùng sai mẫu số | Precision chia dự đoán dương; FPR chia mẫu âm thật. |
| Hạ threshold để tăng recall rồi không báo FP | Chỉ trình bày một phía của trade-off | Báo đồng thời precision, FPR, số FP và chi phí. |
| Chọn threshold trên test | Test bị dùng để tuning | Chọn trên validation, khóa rồi đánh giá test. |
| Kết luận từ một slice rất nhỏ | Tỷ lệ lỗi biến động mạnh | Báo support, CI hoặc thu thập thêm dữ liệu. |
| Chỉ xem ví dụ lỗi tự tin cao | Bỏ qua lỗi gần threshold hoặc lỗi phổ biến | Kết hợp mẫu đại diện, ngẫu nhiên và rủi ro cao. |
| Cho rằng mọi FP đều là lỗi mô hình | Có thể nhãn thật sai hoặc chưa đầy đủ | Rà soát nhãn và guideline. |
| Gộp lỗi nhiều nhóm vào một tỷ lệ | Che giấu lỗi có hệ thống | Phân tích theo slice và thời gian. |
| Thay mô hình khi lỗi do preprocessing | Tăng độ phức tạp mà không sửa nguyên nhân | Kiểm tra parity train/inference và schema. |
| Dùng cùng threshold cho mọi lớp mà không đánh giá | Các lớp có prevalence/chi phí khác nhau | Xem per-class threshold trên validation khi nhiệm vụ cho phép. |
| So sánh metric khác cách aggregation | Không còn cùng thước đo | Cố định matching, mask, averaging và code metric. |
| Không kiểm soát multiple comparisons | Dễ tìm thấy slice “xấu” ngẫu nhiên | Định trước slice, xác nhận độc lập, báo exploratory analysis. |
| Retrain ngay khi drift hoặc FP tăng | Có thể học từ dữ liệu lỗi hoặc nhãn chưa xác minh | Điều tra nguồn, nhãn, pipeline và đánh giá offline trước. |
| Không đánh giá tác dụng phụ sau sửa | Lỗi mục tiêu giảm nhưng lỗi khác tăng | Kiểm tra toàn cục, per-class và slice metrics. |

## 16. Bài tập tự luyện

**Bài 1 — Confusion matrix.** Một mô hình phân loại 500 giao dịch có TP=36, FP=24, FN=14, TN=426. Tính precision, recall, specificity, FPR, FNR, F1 và accuracy. Diễn giải hai loại lỗi trong bối cảnh phát hiện gian lận.

**Bài 2 — Precision khác FPR.** Giải thích vì sao precision có thể giảm khi prevalence của lớp dương giảm dù TPR và FPR không đổi. Viết công thức precision theo TPR, FPR và prevalence.

**Bài 3 — Threshold và chi phí.** Hai threshold cho kết quả:
- A: TP=80, FN=20, FP=30, TN=870.
- B: TP=90, FN=10, FP=80, TN=820.

Với \(C_{FP}=1\), \(C_{FN}=4\), tính tổng cost mỗi threshold. Chọn threshold nào theo cost đã cho? Nêu trade-off precision/recall bằng lời.

**Bài 4 — Phân tích slice.** Mô hình có recall toàn bộ 0.90. Trên nhóm thiết bị cũ recall 0.65 (20 mẫu dương); trên nhóm thiết bị mới recall 0.93 (500 mẫu dương). Cần kiểm tra thêm gì trước khi kết luận mô hình có lỗi hệ thống với thiết bị cũ?

**Bài 5 — Multiclass.** Confusion matrix ba lớp, hàng là nhãn thật và cột là dự đoán:
\[
M=\begin{bmatrix}
40&8&2\\
5&30&5\\
1&4&25
\end{bmatrix}.
\]
Tính TP, FN và FP one-vs-rest cho lớp 1 (chỉ số 0). Lớp nào thường bị nhầm thành lớp 1?

**Bài 6 — ASR.** Một transcript tham chiếu có 100 từ; hệ thống có 6 substitutions, 4 deletions và 5 insertions. Tính WER. Nêu sự khác biệt giữa deletion trong WER và FN của phân loại nhị phân.

**Bài 7 — Phân biệt nguyên nhân.** Một mô hình phát hiện bất thường có FPR tăng đột ngột sau khi cập nhật pipeline sensor. Liệt kê ít nhất bốn kiểm tra trước khi thay kiến trúc hoặc retrain.

**Bài 8 — Kế hoạch điều tra.** Với một mô hình phân loại ảnh có nhiều FN ở vật thể nhỏ, hãy lập kế hoạch gồm: metadata cần lưu, slice cần phân tích, ví dụ đối chứng, giả thuyết nguyên nhân, thay đổi thử nghiệm và metric xác nhận.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Precision \(=36/(36+24)=0.60\). Recall \(=36/(36+14)=0.72\). Specificity \(=426/(426+24)=0.9467\). FPR \(=24/450=0.0533\). FNR \(=14/50=0.28\). F1 \(=72/(72+24+14)=72/110\approx0.6545\). Accuracy \(=(36+426)/500=0.924\). FP là giao dịch hợp lệ bị báo gian lận; FN là giao dịch gian lận bị bỏ qua.
2. \(\operatorname{Precision}=\frac{TPR\cdot\pi}{TPR\cdot\pi+FPR\cdot(1-\pi)}\), với \(\pi=P(Y=1)\). Khi \(\pi\) giảm và TPR/FPR giữ nguyên, số dương thật trong các dự đoán dương giảm tương đối, nên precision giảm.
3. A: \(30+4\cdot20=110\). B: \(80+4\cdot10=120\). Chọn A theo cost giả định. B có recall cao hơn (0.90 so với 0.80) nhưng tạo nhiều FP hơn; cost đã cho coi FN đắt gấp bốn lần FP nhưng chênh lệch vẫn khiến A có cost thấp hơn.
4. Kiểm tra support và CI; nguồn, tuổi và điều kiện vận hành của thiết bị; phiên bản preprocessing/hiệu chuẩn; tỷ lệ ảnh lỗi/missing; phân phối kích thước và nhãn; xác minh nhãn FN; so sánh cùng lớp/điều kiện. Hai nhóm khác kích thước nên không kết luận chỉ từ recall point estimate.
5. Lớp 1 (chỉ số 0): \(TP=40\), \(FN=8+2=10\), \(FP=5+1=6\). Lớp này có 50 mẫu thật và 46 dự đoán thành lớp 1. Trong các FN của lớp 1, có 8 mẫu bị dự đoán thành lớp 2 và 2 mẫu thành lớp 3. Ở chiều FP của lớp 1, lớp 2 đóng góp 5 mẫu bị nhầm thành lớp 1, còn lớp 3 đóng góp 1 mẫu; vì vậy lớp 2 là nguồn nhầm lẫn lớn hơn vào lớp 1.
6. \(WER=(6+4+5)/100=0.15=15\%\). Deletion là từ tham chiếu không được nhận ra trong alignment chuỗi; FN là mẫu thuộc lớp dương bị dự đoán âm. Hai khái niệm có đơn vị đánh giá khác nhau.
7. Kiểm tra schema/đơn vị, sample rate và timezone; missing/zero/NaN; calibration hoặc threshold; nguồn và phân phối sensor; phiên bản transform; nhãn thật/độ trễ nhãn; sự kiện vận hành; score và confusion counts theo sensor.
8. Lưu sample ID, nhãn, score, model/data version, kích thước vật thể, camera, độ sáng, độ phân giải và điều kiện chụp. Phân slice theo object size, class, device, distance/occlusion; xem FN và TP có kích thước tương đương. Kiểm tra resize, annotation, coverage và feature resolution. Thử tăng resolution hoặc multi-scale/augmentation trong ablation có kiểm soát. Đo recall theo size, precision/FPR, mAP/IoU nếu detection, latency và metric toàn cục trên validation/test đã khóa.

</details>

## Ghi nhớ khi áp dụng

- **FP** là mẫu âm bị dự đoán dương; **FN** là mẫu dương bị dự đoán âm. Phải định nghĩa positive class trước khi tính.
- **Precision** dùng mẫu số là dự đoán dương; **FPR** dùng mẫu số là mẫu âm thật. Recall và FNR là hai tỷ lệ bổ sung nhau.
- **Threshold** điều chỉnh trade-off FP/FN; chọn theo mục tiêu/chi phí trên validation và khóa trước khi đánh giá test.
- **Lỗi có hệ thống** cần được tìm bằng phân tích slice theo lớp, nguồn, thiết bị, thời gian, độ dài, cấu trúc và độ tin cậy; luôn báo support và độ bất định.
- **Nguyên nhân lỗi** có thể nằm ở nhãn, chất lượng dữ liệu, coverage, pipeline, mô hình, threshold hoặc distribution shift. Không mặc định mọi FP/FN đều do kiến trúc.
- Với **đa lớp, đa nhãn, detection, segmentation, ASR, chuỗi thời gian và GNN**, đơn vị matching và metric có thể khác; phải định nghĩa rõ trước khi phân tích.
- Một thay đổi chỉ được xem là cải thiện khi giảm lỗi mục tiêu mà vẫn kiểm soát lỗi khác, chi phí, độ ổn định và hiệu năng trên dữ liệu đánh giá độc lập.
