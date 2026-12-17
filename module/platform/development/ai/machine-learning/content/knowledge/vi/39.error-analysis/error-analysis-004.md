# Phân tích false positive, false negative và lớp bị nhầm lẫn

## 1. Vì sao cần phân tích từng lỗi dự đoán?

Một metric tổng hợp như accuracy, F1 hoặc ROC-AUC cho biết hiệu năng ở một mức khái quát, nhưng không giải thích mô hình đang sai ở đâu và vì sao sai. Hai mô hình có cùng accuracy vẫn có thể tạo ra những loại lỗi rất khác nhau.

Trong phân loại nhị phân, hai lỗi quan trọng là:

- **False positive (FP):** mô hình dự đoán positive trong khi thực tế là negative.
- **False negative (FN):** mô hình dự đoán negative trong khi thực tế là positive.

Trong phân loại nhiều lớp, ta còn cần biết lớp thật nào thường bị dự đoán thành lớp nào. Ví dụ, hệ thống nhận diện ảnh có thể nhầm chó thành sói nhiều hơn nhầm chó thành xe đạp. Những cặp nhầm lẫn này có thể chỉ ra đặc trưng mô hình đang dựa vào hoặc nhóm dữ liệu chưa được đại diện.

Phân tích sai số (*error analysis*) là quá trình kiểm tra có hệ thống các dự đoán sai, phân nhóm chúng, tìm nguyên nhân có thể kiểm chứng và ưu tiên hành động cải thiện. Mục tiêu không phải chỉ liệt kê lỗi, mà là tìm ra thay đổi có khả năng cải thiện hiệu năng ngoài mẫu.

Trong mô-đun **AI_MACHINE_LEARNING**, phân tích false positive, false negative và lớp bị nhầm lẫn nối kết quả đánh giá với công việc chuẩn bị dữ liệu, xây dựng đặc trưng, lựa chọn mô hình và phân tích khả năng khái quát hóa.

Sau bài học, bạn có thể:

- Định nghĩa FP và FN theo lớp positive đã chọn.
- Đọc confusion matrix nhị phân và đa lớp đúng chiều.
- Phân tích FP, FN theo chi phí và mục tiêu nghiệp vụ.
- Xác định những cặp lớp thường bị nhầm lẫn.
- Phân biệt lỗi do nhãn, dữ liệu, feature, mô hình, threshold và thay đổi phân phối.
- Tạo error slices để tìm nhóm có tỷ lệ lỗi cao.
- Kiểm tra dự đoán tự tin nhưng sai và các trường hợp mô hình không chắc chắn.
- Ưu tiên lỗi cần xử lý theo số lượng, mức độ nghiêm trọng và khả năng sửa.
- Dùng Python và scikit-learn để trích xuất, kiểm tra các mẫu dự đoán sai.
- Thiết kế vòng lặp error analysis mà không làm rò rỉ test set.

## 2. False positive và false negative

### 2.1. Phải xác định lớp positive trước

Trong phân loại nhị phân, positive là sự kiện mà ta muốn phát hiện. Positive thường là lớp thiểu số, nhưng không bắt buộc.

Ví dụ:

- Phát hiện giao dịch gian lận: gian lận là positive.
- Sàng lọc bệnh: có bệnh là positive.
- Phát hiện lỗi máy: có lỗi là positive.
- Phát hiện email rác: spam là positive.

Nếu đổi quy ước positive và negative, FP và FN cũng đổi vai trò. Vì vậy, báo cáo phải ghi rõ nhãn nào được xem là positive.

### 2.2. Confusion matrix

Confusion matrix nhị phân có dạng:

|  | Dự đoán positive | Dự đoán negative |
| --- | --- | --- |
| Thực tế positive | True Positive (TP) | False Negative (FN) |
| Thực tế negative | False Positive (FP) | True Negative (TN) |

- **TP:** mô hình phát hiện đúng sự kiện.
- **FN:** mô hình bỏ sót sự kiện.
- **FP:** mô hình báo động nhầm.
- **TN:** mô hình loại đúng trường hợp không có sự kiện.

Hai loại lỗi FP và FN là những trường hợp mô hình đưa ra hành động khác với nhãn thực tế. Cần xem tác động thực tế của mỗi lỗi thay vì giả định chúng có chi phí ngang nhau.

### 2.3. Ví dụ về FP và FN

Một hệ thống phát hiện giao dịch gian lận tạo kết quả:

| Thành phần | Số giao dịch |
| --- | ---: |
| TP | 48 |
| FN | 12 |
| FP | 40 |
| TN | 900 |
| Tổng | 1.000 |

Có 60 giao dịch gian lận thực tế. Hệ thống phát hiện 48 và bỏ sót 12. Hệ thống cũng chặn nhầm 40 giao dịch hợp lệ.

Các metric:

\[
Precision=\frac{TP}{TP+FP}
=\frac{48}{48+40}\approx0,545.
\]

\[
Recall=\frac{TP}{TP+FN}
=\frac{48}{48+12}=0,8.
\]

\[
Specificity=\frac{TN}{TN+FP}
=\frac{900}{900+40}\approx0,957.
\]

\[
F1=2\cdot\frac{Precision\cdot Recall}{Precision+Recall}
\approx0,649.
\]

Hệ thống phát hiện được 80% giao dịch gian lận, nhưng khoảng 45,5% cảnh báo là sai. Nếu mỗi giao dịch bị chặn cần nhân viên xử lý, 40 FP có thể tạo tải đáng kể.

### 2.4. Ý nghĩa vận hành của false positive

FP là một cảnh báo hoặc dự đoán positive không đúng.

Tác động có thể gồm:

- Khách hàng hợp lệ bị từ chối giao dịch.
- Người khỏe mạnh phải làm thêm xét nghiệm.
- Dây chuyền sản xuất bị dừng để kiểm tra.
- Email hợp lệ bị đưa vào thư mục spam.
- Nhân viên điều tra mất thời gian vào trường hợp không có sự cố.
- Người dùng mất niềm tin vì hệ thống cảnh báo quá thường xuyên.

FP thường làm tăng chi phí kiểm tra, gây gián đoạn hoặc tạo trải nghiệm không tốt.

### 2.5. Ý nghĩa vận hành của false negative

FN là một sự kiện thật nhưng mô hình không phát hiện.

Tác động có thể gồm:

- Giao dịch gian lận được thông qua.
- Bệnh cần xử lý không được cảnh báo.
- Lỗi thiết bị không được phát hiện trước khi hỏng.
- Tấn công mạng không bị ngăn chặn.
- Khách hàng có nguy cơ rời bỏ không được chăm sóc.

FN có thể gây thiệt hại lớn hơn FP trong hệ thống an toàn hoặc sàng lọc rủi ro. Tuy nhiên, không phải bài toán nào FN cũng đắt hơn; cần xác định chi phí theo bối cảnh.

## 3. Đọc confusion matrix để tìm nơi mô hình sai

### 3.1. Nhìn cả số lượng và tỷ lệ

Không nên chỉ báo cáo tỷ lệ lỗi. Số lượng tuyệt đối cho biết khối lượng công việc và thiệt hại tiềm năng.

Ví dụ:

- Recall 90% trên 100 positive nghĩa là bỏ sót 10.
- Recall 90% trên 100.000 positive nghĩa là bỏ sót 10.000.

Tỷ lệ giống nhau nhưng tác động vận hành rất khác.

Ngược lại, số FP tuyệt đối cần được xem cùng số negative. 100 FP trong 1.000 negative khác với 100 FP trong 10 triệu negative.

### 3.2. Đọc theo hàng và cột

Trong cách trình bày phổ biến của scikit-learn:

- Hàng biểu diễn nhãn thật.
- Cột biểu diễn nhãn dự đoán.
- Đường chéo chính là dự đoán đúng.
- Ô ngoài đường chéo là các nhầm lẫn.

Luôn kiểm tra thứ tự labels truyền vào hàm confusion_matrix. Nếu đổi thứ tự nhãn, vị trí hàng và cột thay đổi.

### 3.3. Chuẩn hóa theo hàng

Chuẩn hóa theo hàng giúp trả lời: với mỗi lớp thật, mô hình phân loại thành các lớp nào?

\[
CM^{row}_{ij}
=
\frac{CM_{ij}}{\sum_j CM_{ij}}.
\]

Tổng mỗi hàng bằng 1 nếu lớp đó có mẫu. Đường chéo của ma trận chuẩn hóa theo hàng chính là recall của từng lớp.

Dạng này hữu ích để tìm lớp nào bị bỏ sót nhiều nhất và thường bị nhầm sang lớp nào.

### 3.4. Chuẩn hóa theo cột

Chuẩn hóa theo cột giúp trả lời: trong các mẫu được dự đoán thuộc một lớp, nhãn thật phân bố thế nào?

\[
CM^{col}_{ij}
=
\frac{CM_{ij}}{\sum_i CM_{ij}}.
\]

Đường chéo của ma trận chuẩn hóa theo cột tương ứng precision của từng lớp, nếu cột có mẫu dự đoán.

Dạng này hữu ích để xem một lớp dự đoán có bị nhiễm nhiều mẫu từ lớp khác hay không.

### 3.5. Ví dụ confusion matrix ba lớp

Giả sử có ba lớp: A, B và C. Ma trận có hàng là lớp thật và cột là lớp dự đoán:

| Lớp thật \ Dự đoán | A | B | C | Tổng hàng |
| --- | ---: | ---: | ---: | ---: |
| A | 80 | 15 | 5 | 100 |
| B | 12 | 70 | 18 | 100 |
| C | 4 | 20 | 76 | 100 |
| Tổng cột | 96 | 105 | 99 | 300 |

Độ chính xác tổng thể:

\[
Accuracy=\frac{80+70+76}{300}
=\frac{226}{300}\approx0,753.
\]

Recall theo lớp:

\[
Recall_A=80/100=0,80.
\]

\[
Recall_B=70/100=0,70.
\]

\[
Recall_C=76/100=0,76.
\]

Precision theo lớp:

\[
Precision_A=80/96\approx0,833.
\]

\[
Precision_B=70/105\approx0,667.
\]

\[
Precision_C=76/99\approx0,768.
\]

Lớp B có recall và precision thấp nhất trong ví dụ. Các lỗi cho thấy:

- 18 mẫu B bị nhầm thành C.
- 12 mẫu B bị nhầm thành A.
- 20 mẫu C bị nhầm thành B.
- 15 mẫu A bị nhầm thành B.

Nhầm lẫn giữa B và C xuất hiện theo cả hai hướng. Điều này gợi ý cần kiểm tra xem hai lớp có đặc trưng gần nhau, nhãn chưa rõ hoặc thiếu feature phân biệt hay không.

## 4. False positive và false negative trong phân loại nhiều lớp

### 4.1. One-vs-rest cho từng lớp

Trong phân loại nhiều lớp, không có một cặp FP/FN duy nhất cho toàn bộ bài toán nếu có hơn hai lớp. Ta thường phân tích từng lớp theo one-vs-rest:

- Lớp đang xét là positive.
- Tất cả lớp còn lại được gộp thành negative.
- Tính TP, FP, FN và TN cho lớp đó.

Với lớp \(c\):

\[
TP_c=CM_{cc}.
\]

\[
FN_c=\sum_j CM_{cj}-TP_c.
\]

\[
FP_c=\sum_i CM_{ic}-TP_c.
\]

\[
TN_c=N-TP_c-FN_c-FP_c.
\]

Ví dụ, FP của lớp B gồm mọi mẫu thật thuộc A hoặc C nhưng bị dự đoán thành B. FN của lớp B gồm mẫu thật thuộc B nhưng bị dự đoán thành A hoặc C.

### 4.2. Phân biệt nhầm lẫn hai chiều

Nếu lớp A thường bị nhầm thành B nhưng lớp B ít khi bị nhầm thành A, hai lớp không có cùng kiểu lỗi.

Ví dụ:

- A → B: 30 mẫu.
- B → A: 4 mẫu.

Có thể A chứa một nhóm mẫu có đặc trưng giống B, hoặc ranh giới lớp đang thiên về B. Cần kiểm tra các mẫu A bị dự đoán thành B và so sánh với các mẫu A được phân loại đúng.

Không nên gộp hai hướng nhầm lẫn thành một con số nếu chúng có ý nghĩa nghiệp vụ khác nhau.

### 4.3. Cặp lớp bị nhầm nhiều nhất

Với mỗi cặp lớp, có thể tính:

\[
Confusion(A,B)=CM_{AB}+CM_{BA}.
\]

Đại lượng này đo tổng số lỗi qua lại giữa hai lớp. Nó hữu ích để xếp hạng cặp cần điều tra.

Tuy nhiên, cần xem thêm tỷ lệ chuẩn hóa. Cặp lớp có số mẫu lớn thường có số lỗi tuyệt đối lớn hơn. Có thể báo cáo cả số lỗi và tỷ lệ theo hàng của từng lớp.

### 4.4. Không nhầm confusion matrix với quan hệ tương tự

Hai lớp bị nhầm nhiều không chứng minh chúng thực sự giống nhau về bản chất. Nguyên nhân có thể là:

- Feature chưa đủ.
- Nhãn không nhất quán.
- Dữ liệu train thiếu biến thể.
- Một lớp có nhiều subtype.
- Mô hình hoặc threshold không phù hợp.
- Dữ liệu test có nguồn hoặc điều kiện khác train.

Confusion matrix cho biết nơi sai, không tự giải thích nguyên nhân.

## 5. Phân loại nguyên nhân của lỗi

### 5.1. Lỗi nhãn

Một số mẫu có thể bị gán nhãn sai do:

- Người gán nhãn hiểu khác tiêu chí.
- Nhãn được tạo từ rule không hoàn hảo.
- Thiếu bằng chứng để xác định lớp.
- Nhãn bị trễ so với trạng thái thực.
- Hai lớp có định nghĩa chồng lấn.

Dấu hiệu thường gặp:

- Mô hình dự đoán khác nhãn nhưng dự đoán có căn cứ rõ.
- Nhiều annotator bất đồng.
- Lỗi tập trung vào một nguồn hoặc một người gán nhãn.
- Các mẫu tương tự nhận nhãn khác nhau.

Cách xử lý là kiểm tra bằng bằng chứng gốc, làm rõ guideline và yêu cầu phân xử. Không tự động đổi nhãn chỉ vì mô hình không đồng ý.

### 5.2. Lỗi do thiếu dữ liệu đại diện

Train có thể thiếu các biến thể của lớp:

- Góc chụp, ánh sáng hoặc nền khác nhau.
- Thiết bị hoặc môi trường vận hành mới.
- Nhóm khách hàng hoặc khu vực ít xuất hiện.
- Trường hợp biên hoặc hiếm.
- Các mức độ nghiêm trọng khác nhau.

Mô hình có thể học tốt các trường hợp phổ biến nhưng thất bại trên nhóm chưa thấy đủ trong train.

Hướng xử lý là thu thập thêm mẫu có mục tiêu, giữ split độc lập và đo hiệu năng theo từng nhóm.

### 5.3. Lỗi do feature chưa đủ

Mô hình không thể phân biệt hai lớp nếu thông tin cần thiết không có trong đầu vào hoặc bị mất trong preprocessing.

Ví dụ:

- Dự báo lỗi máy nhưng không có nhiệt độ vận hành.
- Phân loại giao dịch nhưng thiếu thông tin về thiết bị hoặc thời điểm.
- Phân loại ảnh nhưng độ phân giải quá thấp để thấy chi tiết phân biệt.

Cần kiểm tra feature availability, chất lượng đo, feature engineering và khả năng dùng thông tin mới tại thời điểm dự đoán. Không thêm feature nếu feature đó chỉ biết sau khi sự kiện xảy ra.

### 5.4. Lỗi do mô hình hoặc độ phức tạp

Một mô hình quá đơn giản có thể không biểu diễn được ranh giới phức tạp. Mô hình quá linh hoạt có thể học nhiễu train.

Dấu hiệu:

- Train và validation đều kém: có thể underfit.
- Train tốt nhưng validation kém: có thể overfit hoặc lệch phân phối.
- Một số cặp lớp sai ổn định qua nhiều split: có thể thiếu biểu diễn hoặc đặc trưng phân biệt.

Có thể thử mô hình khác, regularization, feature selection hoặc tăng dữ liệu đại diện. Cần kiểm chứng từng thay đổi trên validation.

### 5.5. Lỗi do threshold hoặc policy

Mô hình có thể xếp hạng tốt nhưng threshold hiện tại không phù hợp.

Ví dụ, một mẫu positive có xác suất 0,42. Nếu threshold là 0,5, nó trở thành FN. Hạ threshold có thể giảm FN nhưng tăng FP.

Cần xem score/probability của từng mẫu sai và đánh giá trade-off trên validation. Nếu xác suất dùng để tính chi phí, cần kiểm tra calibration.

### 5.6. Lỗi do thay đổi phân phối

Dữ liệu triển khai có thể khác train:

- Concept drift: quan hệ giữa X và Y thay đổi.
- Covariate shift: phân phối X thay đổi.
- Label shift: prevalence của Y thay đổi.
- Thay đổi quy trình đo hoặc nguồn dữ liệu.

Lỗi tăng theo thời gian hoặc tập trung ở một nguồn mới là dấu hiệu cần kiểm tra drift.

Không nên mặc định mọi drift đều giải quyết bằng retraining; trước hết cần xác định thay đổi nằm ở feature, nhãn, prevalence hay quan hệ dự báo.

## 6. Error slicing: phân tích lỗi theo nhóm

### 6.1. Error slice là gì?

Error slice là một tập con dữ liệu được xác định bằng điều kiện, ví dụ:

- Ảnh chụp ban đêm.
- Giao dịch vào cuối tuần.
- Thiết bị thuộc một dòng sản phẩm.
- Mẫu có giá trị feature bị thiếu.
- Khách hàng mới.
- Văn bản ngắn hơn một số token nhất định.

Ta đo metric trên từng slice để xem lỗi tập trung ở đâu.

### 6.2. Vì sao metric tổng thể có thể che giấu lỗi?

Giả sử accuracy chung là 95%, nhưng:

| Nhóm | Số mẫu | Accuracy |
| --- | ---: | ---: |
| Ban ngày | 9.000 | 98% |
| Ban đêm | 1.000 | 68% |

Accuracy chung vẫn cao, nhưng nhóm ban đêm có vấn đề rõ rệt. Nếu nhóm này là bối cảnh quan trọng, cần ưu tiên điều tra.

### 6.3. Chọn slice có ý nghĩa

Có thể bắt đầu từ:

- Nhóm nghiệp vụ quan trọng.
- Nhóm có đủ mẫu để đánh giá.
- Nguồn dữ liệu hoặc thiết bị.
- Thời gian, mùa vụ hoặc phiên.
- Khoảng giá trị feature.
- Lớp thật và lớp dự đoán.
- Mức confidence của mô hình.

Tránh tạo quá nhiều slice tùy ý rồi chỉ báo cáo nhóm xấu nhất. Khi thử hàng trăm nhóm, một vài nhóm có metric thấp có thể xuất hiện do ngẫu nhiên. Cần kiểm tra kích thước mẫu, khoảng tin cậy và xác nhận trên dữ liệu khác.

### 6.4. Báo cáo cả số lỗi và tỷ lệ lỗi

Với mỗi slice, nên báo cáo:

- Số mẫu.
- Số positive thật.
- Số dự đoán positive.
- FP và FN.
- Precision và recall.
- Tỷ lệ lỗi tổng thể.
- Khoảng tin cậy nếu phù hợp.

Một slice có recall 0% nhưng chỉ chứa một positive chưa đủ để kết luận mô hình thất bại trên toàn nhóm.

## 7. Phân tích độ tự tin của dự đoán sai

### 7.1. Sai với confidence cao

Một mẫu bị phân loại sai nhưng mô hình rất tự tin cần được ưu tiên kiểm tra.

Nguyên nhân có thể:

- Nhãn sai.
- Mẫu ngoài phân phối train.
- Feature gây nhiễu hoặc shortcut.
- Mô hình học tương quan không bền vững.
- Lỗi preprocessing hoặc mapping nhãn.
- Xác suất chưa calibrated.

Không thể kết luận nhãn sai chỉ từ confidence cao. Cần đối chiếu với dữ liệu gốc và tiêu chí gán nhãn.

### 7.2. Sai với confidence thấp

Các mẫu có xác suất gần ranh giới thường khó phân biệt. Chúng có thể phản ánh:

- Hai lớp thực sự chồng lấn.
- Feature chưa đủ thông tin.
- Nhãn mơ hồ.
- Độ nhiễu cao.
- Mô hình chưa được huấn luyện đủ.

Có thể dùng các mẫu này để yêu cầu chuyên gia gán nhãn lại hoặc thu thập thêm feature, nếu chi phí phù hợp.

### 7.3. Margin và uncertainty

Trong phân loại nhị phân, margin theo xác suất có thể là:

\[
Margin=|p-0,5|.
\]

Margin nhỏ nghĩa là dự báo gần ngưỡng 0,5. Tuy nhiên, nếu threshold vận hành khác 0,5, cần đo khoảng cách tới threshold thực tế:

\[
Margin_t=|p-t|.
\]

Trong đa lớp, có thể xem chênh lệch giữa xác suất lớn nhất và lớn thứ hai:

\[
Margin_{multi}=p_{(1)}-p_{(2)}.
\]

Margin nhỏ cho biết hai lớp đứng đầu có xác suất gần nhau, nhưng không tự bảo đảm xác suất đã calibrated.

## 8. Ưu tiên lỗi theo mức độ tác động

### 8.1. Không phải mọi lỗi đều quan trọng như nhau

Có thể xếp hạng lỗi theo:

- Số lượng lỗi.
- Chi phí hoặc mức độ nghiêm trọng.
- Khả năng ngăn ngừa.
- Mức độ ảnh hưởng đến nhóm quan trọng.
- Chi phí sửa và khả năng triển khai.

Một lỗi hiếm nhưng gây hậu quả nghiêm trọng có thể quan trọng hơn nhiều lỗi nhỏ.

### 8.2. Expected error cost

Với chi phí đơn giản:

\[
TotalCost=FP\cdot C_{FP}+FN\cdot C_{FN}.
\]

Nếu có nhiều loại nhầm lẫn, dùng cost matrix:

\[
Cost=
\sum_{i=1}^{C}\sum_{j=1}^{C}
N_{ij}C_{ij}
\]

Trong đó:

- \(N_{ij}\): số mẫu có lớp thật \(i\), dự đoán \(j\).
- \(C_{ij}\): chi phí khi lớp thật \(i\) bị dự đoán thành \(j\).

Không nhất thiết mọi ô ngoài đường chéo có chi phí như nhau. Nhầm bệnh nhẹ thành bệnh trung bình có thể khác với nhầm bệnh nặng thành khỏe mạnh.

### 8.3. Bảng ưu tiên minh họa

| Nhóm lỗi | Số lượng | Mức độ | Hướng điều tra |
| --- | ---: | --- | --- |
| FN ở sự kiện nghiêm trọng | 5 | Rất cao | Kiểm tra feature, threshold và dữ liệu hiếm |
| FP ở giao dịch giá trị thấp | 120 | Trung bình | Kiểm tra threshold và rule hậu xử lý |
| B → C trong nhận diện ảnh | 45 | Cao | Audit cặp lớp và biến thể hình ảnh |
| Lỗi do thiếu dữ liệu đầu vào | 30 | Cao | Kiểm tra pipeline thu thập và imputation |

Đây là bảng minh họa cách lập thứ tự điều tra. Mức độ thực tế phải được xác định từ nghiệp vụ và dữ liệu.

## 9. Quy trình điều tra một mẫu dự đoán sai

Với mỗi mẫu hoặc nhóm mẫu sai, có thể lần lượt hỏi:

1. Nhãn thật có đáng tin không?
2. Định nghĩa lớp có rõ ràng và loại trừ nhau không?
3. Feature đầu vào có đầy đủ tại thời điểm dự đoán không?
4. Có lỗi parse, đơn vị, encoding hoặc preprocessing không?
5. Mẫu có thuộc nhóm ít xuất hiện trong train không?
6. Mô hình có score gần threshold hay rất tự tin?
7. Mẫu có nằm ngoài phân phối train không?
8. Các mẫu tương tự có cùng kiểu lỗi không?
9. Lỗi có lặp lại trên nhiều split hoặc thời điểm không?
10. Có thay đổi nào ít tốn kém nhưng xử lý được nguyên nhân không?

Nên ghi lại giả thuyết, bằng chứng và kết quả kiểm chứng. Tránh kết luận nguyên nhân chỉ từ một ví dụ.

## 10. Ví dụ Python với scikit-learn

### 10.1. Huấn luyện mô hình và trích xuất lỗi nhị phân

Ví dụ sau tạo dữ liệu tổng hợp, huấn luyện Logistic Regression và lấy các mẫu dự đoán sai. Trong dữ liệu thực, cần giữ nguyên định danh mẫu hoặc khóa để truy ngược nguồn dữ liệu.

~~~python
import numpy as np
import pandas as pd

from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X_array, y = make_classification(
    n_samples=3000,
    n_features=12,
    n_informative=6,
    n_redundant=3,
    weights=[0.85, 0.15],
    class_sep=0.8,
    random_state=17,
)

feature_names = [f"feature_{i}" for i in range(X_array.shape[1])]
X = pd.DataFrame(X_array, columns=feature_names)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=23,
)

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000, class_weight="balanced"),
)
model.fit(X_train, y_train)

y_pred = model.predict(X_test)
probability = model.predict_proba(X_test)[:, 1]

cm = confusion_matrix(y_test, y_pred, labels=[0, 1])
tn, fp, fn, tp = cm.ravel()

print("Confusion matrix:\n", cm)
print("TN, FP, FN, TP:", tn, fp, fn, tp)
print(classification_report(y_test, y_pred, zero_division=0))

# Tạo bảng các mẫu dự đoán sai.
error_mask = np.asarray(y_test) != y_pred
error_rows = X_test.loc[error_mask].copy()
error_rows["true_label"] = np.asarray(y_test)[error_mask]
error_rows["predicted_label"] = y_pred[error_mask]
error_rows["predicted_probability"] = probability[error_mask]

# Sắp xếp để xem các dự đoán positive rất tự tin nhưng sai.
false_positive = error_rows[
    (error_rows["true_label"] == 0)
    & (error_rows["predicted_label"] == 1)
].sort_values("predicted_probability", ascending=False)

# Các FN có xác suất positive thấp nhất.
false_negative = error_rows[
    (error_rows["true_label"] == 1)
    & (error_rows["predicted_label"] == 0)
].sort_values("predicted_probability", ascending=True)

print("False positives:\n", false_positive.head(10))
print("False negatives:\n", false_negative.head(10))
~~~

### 10.2. Phân tích metric theo slice

Giả sử DataFrame có cột nhóm như nguồn dữ liệu hoặc loại thiết bị. Có thể tính số mẫu và recall theo từng nhóm:

~~~python
from sklearn.metrics import recall_score, precision_score

# X_test cần có cột group được giữ lại từ dữ liệu gốc.
review = X_test.copy()
review["true_label"] = np.asarray(y_test)
review["predicted_label"] = y_pred

rows = []

for group_name, group in review.groupby("group"):
    rows.append({
        "group": group_name,
        "n_samples": len(group),
        "positive_count": int((group["true_label"] == 1).sum()),
        "recall": recall_score(
            group["true_label"],
            group["predicted_label"],
            zero_division=0,
        ),
        "precision": precision_score(
            group["true_label"],
            group["predicted_label"],
            zero_division=0,
        ),
    })

slice_report = pd.DataFrame(rows)
print(slice_report.sort_values("recall"))
~~~

Đoạn code này giả định dữ liệu có cột group. Nếu không có, cần bổ sung metadata hợp lệ từ nguồn dữ liệu. Không được tạo nhóm giả chỉ để chạy ví dụ.

### 10.3. Phân tích confusion matrix đa lớp

~~~python
import numpy as np
from sklearn.metrics import confusion_matrix

class_names = ["A", "B", "C"]

# y_true và y_pred là nhãn thật và nhãn dự đoán của cùng tập đánh giá.
# Giá trị nhãn phải khớp với class_names; nếu dùng số nguyên, đổi class_names tương ứng.
cm_multi = confusion_matrix(
    y_true,
    y_pred,
    labels=class_names,
)

true_counts = cm_multi.sum(axis=1)
predicted_counts = cm_multi.sum(axis=0)
true_positives = np.diag(cm_multi)

recall_per_class = np.divide(
    true_positives,
    true_counts,
    out=np.zeros(len(class_names), dtype=float),
    where=true_counts != 0,
)

precision_per_class = np.divide(
    true_positives,
    predicted_counts,
    out=np.zeros(len(class_names), dtype=float),
    where=predicted_counts != 0,
)

print("Confusion matrix:\n", cm_multi)
print("Recall:", dict(zip(class_names, recall_per_class)))
print("Precision:", dict(zip(class_names, precision_per_class)))

# Xếp hạng các cặp lớp bị nhầm lẫn qua hai chiều.
for i, true_class in enumerate(class_names):
    for j, predicted_class in enumerate(class_names):
        if i != j and cm_multi[i, j] > 0:
            print(
                true_class,
                "->",
                predicted_class,
                ":",
                cm_multi[i, j],
            )
~~~

### 10.4. Cách đọc kết quả

- Confusion matrix cho biết lỗi tập trung ở cặp lớp nào.
- Bảng false positive cho thấy các mẫu negative bị cảnh báo nhầm.
- Bảng false negative cho thấy các mẫu positive bị bỏ sót.
- Xác suất dự đoán giúp phân biệt lỗi gần threshold với lỗi rất tự tin.
- Slice report giúp phát hiện nhóm có recall hoặc precision thấp.

Trong ví dụ slice, cần thay tên cột group theo dữ liệu thực. Các metric trên nhóm nhỏ cần được đọc cùng số mẫu và khoảng bất định.

## 11. Những lỗi thường gặp khi phân tích sai số

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Chỉ nhìn accuracy | Không biết mô hình sai ở lớp nào | Xem confusion matrix và per-class metrics |
| Gọi mọi lỗi phân loại là FP | FP phụ thuộc lớp positive | Xác định positive và phân tích từng lớp |
| Chỉ xem số lỗi tuyệt đối | Nhóm lớn thường có nhiều lỗi hơn | Xem cả tỷ lệ lỗi và kích thước nhóm |
| Chỉ xem tỷ lệ lỗi | Bỏ qua quy mô tác động | Báo cáo cả count và rate |
| Giả định lớp bị nhầm là giống nhau | Nhầm lẫn có thể do nhãn hoặc feature | Audit từng cặp và kiểm tra bằng chứng |
| Đổi nhãn theo dự đoán mô hình | Mô hình có thể sai hoặc thiên lệch | Xác minh bằng nguồn gốc và guideline |
| Chỉ xem mẫu confidence thấp | Bỏ qua lỗi tự tin nhưng sai | Kiểm tra cả hai nhóm |
| Điều chỉnh threshold trên test | Làm test mất độc lập | Chọn threshold trên validation |
| Tạo quá nhiều slice rồi chọn nhóm xấu nhất | Có thể gặp kết quả cực đoan do ngẫu nhiên | Đặt giả thuyết trước, kiểm tra cỡ mẫu và xác nhận |
| Sửa dữ liệu mà không ghi lại | Không tái lập được thay đổi | Lưu nguồn, lý do và lịch sử audit |
| Dùng metric nhóm với quá ít mẫu | Ước lượng không ổn định | Báo cáo count và khoảng tin cậy |
| Chỉ sửa mô hình | Lỗi có thể bắt nguồn từ nhãn hoặc pipeline | Kiểm tra toàn bộ vòng đời dữ liệu |

## 12. Quy trình error analysis đề xuất

1. **Chọn tập để điều tra:** ưu tiên validation/development set khi tìm nguyên nhân và đề xuất thay đổi. Test chỉ dùng audit mô tả sau khi đã khóa mô hình; nếu dùng phát hiện từ test để sửa mô hình, cần một test set độc lập mới cho đánh giá cuối.
2. **Xác định positive:** ghi rõ lớp nào là sự kiện cần phát hiện.
3. **Tính confusion matrix:** báo cáo cả số lượng và tỷ lệ.
4. **Tách FP và FN:** lưu các mẫu cùng dự đoán, score và metadata hợp lệ.
5. **Phân tích đa lớp:** xem các ô ngoài đường chéo và cặp lớp nhầm lẫn nhiều.
6. **Tạo error slices:** phân tích theo nguồn, thời gian, nhóm và khoảng feature.
7. **Kiểm tra confidence:** xem lỗi gần threshold và lỗi tự tin nhưng sai.
8. **Audit nhãn:** đối chiếu nguồn gốc, guideline và người gán nhãn.
9. **Kiểm tra feature/pipeline:** xác định dữ liệu thiếu, sai đơn vị hoặc leakage.
10. **Kiểm tra phân phối:** so sánh train và evaluation theo thời gian, nhóm và nguồn.
11. **Ước lượng tác động:** dùng chi phí FP/FN hoặc cost matrix.
12. **Ưu tiên giả thuyết:** chọn vấn đề có tác động cao và có thể kiểm chứng.
13. **Thử thay đổi trên train/validation:** không điều chỉnh theo test.
14. **Đánh giá lại:** so sánh trên cùng protocol và nhiều split nếu phù hợp.
15. **Ghi lại quyết định:** lưu bằng chứng, thay đổi và kết quả.

## 13. Bài tập tự luyện

### Bài 1 — Phân biệt FP và FN

Một hệ thống phát hiện bệnh có 100 bệnh nhân thực sự mắc bệnh. Mô hình phát hiện 82 người và bỏ sót 18 người. Trong số người không mắc bệnh, mô hình cảnh báo nhầm 35 người.

1. FN bằng bao nhiêu?
2. FP bằng bao nhiêu?
3. Recall của lớp bệnh là bao nhiêu?
4. Cần xem thêm metric nào để biết cảnh báo có đáng tin không?

### Bài 2 — Đọc confusion matrix đa lớp

Cho ma trận hàng là lớp thật, cột là lớp dự đoán:

\[
CM=
\begin{bmatrix}
70&20&10\\
5&80&15\\
10&25&65
\end{bmatrix}.
\]

1. Recall của lớp A, B, C là bao nhiêu?
2. Cặp lớp nào có nhầm lẫn hai chiều lớn nhất?
3. Vì sao cần xem cả hai hướng A → B và B → A?

### Bài 3 — Phân tích slice

Một mô hình có recall tổng thể 90,1%. Theo nhóm:

| Nhóm | Số positive thật | TP | FN |
| --- | ---: | ---: | ---: |
| Nhóm A | 900 | 846 | 54 |
| Nhóm B | 100 | 55 | 45 |

1. Recall từng nhóm là bao nhiêu?
2. Vì sao recall tổng thể che giấu vấn đề nhóm B?
3. Nêu ba giả thuyết cần kiểm tra.

### Bài 4 — Ưu tiên theo chi phí

Một hệ thống có 20 FN và 100 FP. Chi phí mỗi FN là 50 đơn vị, mỗi FP là 2 đơn vị.

1. Tổng chi phí lỗi là bao nhiêu?
2. Loại lỗi nào đóng góp nhiều hơn?
3. Có nên giảm threshold ngay không? Cần kiểm tra điều gì trước?

### Bài 5 — Điều tra mẫu sai

Một mẫu bị phân loại sai với xác suất dự đoán lớp positive là 0,99.

1. Nêu ít nhất bốn nguyên nhân có thể.
2. Vì sao không thể tự động đổi nhãn?
3. Cần lưu thông tin gì để audit mẫu này?

### Đáp án tự đối chiếu

**Bài 1:** FN = 18, FP = 35. Recall = \(82/(82+18)=0,82\). Cần xem precision \(TP/(TP+FP)\), specificity và chi phí cảnh báo sai.

**Bài 2:** Mỗi hàng có 100 mẫu. Recall A = 70%, B = 80%, C = 65%. Nhầm lẫn hai chiều: A/B = 20+5=25; A/C = 10+10=20; B/C = 15+25=40. Cặp B/C có tổng nhầm lẫn lớn nhất. Hai hướng có thể có nguyên nhân và tác động khác nhau.

**Bài 3:** Recall A = 846/900 = 94%; recall B = 55/100 = 55%. Nhóm A lớn nên chi phối recall tổng thể. Cần kiểm tra số mẫu train của nhóm B, chất lượng nhãn, feature có sẵn, nguồn dữ liệu và mức độ drift.

**Bài 4:**

\[
Cost=20\cdot50+100\cdot2=1200.
\]

FN đóng góp 1.000 đơn vị, FP đóng góp 200. Không nên tự động hạ threshold; cần xem precision-recall trade-off trên validation, calibration nếu dùng chi phí xác suất và năng lực xử lý FP.

**Bài 5:** Có thể do nhãn sai, shortcut feature, mẫu ngoài phân phối, lỗi preprocessing hoặc mô hình chưa calibrated. Cần đối chiếu bằng chứng gốc và guideline trước khi đổi nhãn. Nên lưu sample ID, nhãn hiện tại, dự đoán, xác suất, phiên bản model, feature đầu vào, nguồn và thời điểm, lý do audit và kết quả phân xử.

## 14. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **False positive** | Dự đoán positive nhưng thực tế negative. |
| **False negative** | Dự đoán negative nhưng thực tế positive. |
| **Confusion matrix** | Bảng đếm nhãn thật theo nhãn dự đoán. |
| **Row normalization** | Tỷ lệ dự đoán theo từng lớp thật; đường chéo là recall. |
| **Column normalization** | Tỷ lệ nhãn thật trong từng lớp dự đoán; đường chéo là precision. |
| **One-vs-rest** | Phân tích từng lớp như positive, các lớp còn lại là negative. |
| **Error slice** | Tập con dùng để kiểm tra lỗi theo nhóm hoặc điều kiện. |
| **Error analysis** | Quy trình phân nhóm, điều tra và ưu tiên lỗi dự đoán. |
| **High-confidence error** | Dự đoán sai với độ tự tin cao, cần audit kỹ. |
| **Margin** | Khoảng cách giữa các score/xác suất cạnh tranh. |
| **Cost matrix** | Chi phí tương ứng với từng cặp lớp thật và lớp dự đoán. |
| **Concept drift** | Quan hệ giữa feature và target thay đổi theo thời gian. |
| **Covariate shift** | Phân phối feature thay đổi. |
| **Label shift** | Tỷ lệ lớp thay đổi trong khi phân phối feature theo lớp được giả định ổn định. |

**Kết luận:** False positive cho biết mô hình cảnh báo nhầm, false negative cho biết mô hình bỏ sót sự kiện. Trong phân loại nhiều lớp, confusion matrix chỉ ra lớp thật nào thường bị nhầm thành lớp nào. Muốn cải thiện đúng nguyên nhân, cần kết hợp metric tổng thể với error slicing, kiểm tra confidence, audit nhãn, kiểm tra feature và phân tích chi phí. Mọi thay đổi phải được xác nhận trên validation theo quy trình nhất quán, còn test cần giữ độc lập cho đánh giá cuối cùng.
