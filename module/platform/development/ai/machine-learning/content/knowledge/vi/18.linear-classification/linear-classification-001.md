# Logistic regression cho phân loại nhị phân

## 1. Bài toán phân loại nhị phân

Một trung tâm vận hành muốn dự đoán đơn hàng nào có nguy cơ giao trễ để nhân viên chủ động kiểm tra. Mỗi đơn được mô tả bằng các đặc trưng như thời gian đã chờ, loại dịch vụ, khu vực và số lần quét vận đơn. Kết quả cần dự đoán chỉ có hai khả năng:

- **y = 1:** đơn giao trễ theo định nghĩa nghiệp vụ.
- **y = 0:** đơn giao đúng hạn theo định nghĩa nghiệp vụ.

Đây là bài toán **phân loại nhị phân** (*binary classification*). Mô hình cần học mối liên hệ giữa các đặc trưng \(X\) và xác suất một mẫu thuộc lớp dương:

\[
P(y=1\mid X=x).
\]

Một thuật toán phù hợp cho bài toán này là **logistic regression**. Dù có chữ “regression” trong tên, logistic regression thường được dùng để phân loại: nó ước lượng xác suất thuộc lớp, sau đó áp dụng một ngưỡng quyết định để gán nhãn.

Bài thuộc chương **Phân loại tuyến tính** trong mô-đun **AI_MACHINE_LEARNING**. Mô-đun hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Logistic regression là một baseline quan trọng vì mô hình có cấu trúc tương đối đơn giản, đầu ra xác suất dễ sử dụng và hệ số có thể hỗ trợ giải thích.

Sau bài học, bạn có thể:

1. Giải thích vì sao logistic regression phù hợp với phân loại nhị phân.
2. Viết được hàm sigmoid, logit và mối liên hệ giữa xác suất với odds.
3. Hiểu cách mô hình học hệ số bằng cực đại hóa likelihood hoặc tối thiểu hóa binary cross-entropy.
4. Diễn giải hệ số và odds ratio trong điều kiện các biến khác được giữ cố định.
5. Phân biệt xác suất dự đoán với quyết định nhãn sau khi chọn threshold.
6. Sử dụng regularization, xử lý mất cân bằng lớp và đánh giá calibration.
7. Xây dựng pipeline huấn luyện, validation và test để tránh data leakage.

## 2. Từ tổ hợp tuyến tính đến xác suất

### 2.1. Điểm số tuyến tính

Với \(p\) đặc trưng, logistic regression trước hết tạo một điểm số tuyến tính:

\[
z=\beta_0+\beta_1x_1+\beta_2x_2+\cdots+\beta_px_p.
\]

Trong đó:

- \(x_j\) là giá trị đặc trưng thứ \(j\).
- \(\beta_j\) là hệ số tương ứng.
- \(\beta_0\) là hệ số chặn (*intercept*).
- \(z\) là điểm số chưa bị giới hạn.

Nếu dùng trực tiếp \(z\) làm dự đoán, giá trị có thể nằm ở bất kỳ đâu trên trục số thực. Nhưng xác suất phải nằm trong khoảng từ 0 đến 1. Logistic regression chuyển điểm số thành xác suất bằng hàm sigmoid.

### 2.2. Hàm sigmoid

Hàm sigmoid được định nghĩa:

\[
\sigma(z)=\frac{1}{1+e^{-z}}.
\]

Do đó:

\[
\boxed{
P(y=1\mid x)=p(x)=
\frac{1}{1+e^{-(\beta_0+\beta^\top x)}}
}
\]

và với phân loại nhị phân:

\[
P(y=0\mid x)=1-p(x).
\]

Một vài giá trị trực quan:

| Điểm số \(z\) | Sigmoid \(\sigma(z)\) |
| ---: | ---: |
| -4 | 0,018 |
| -2 | 0,119 |
| -1 | 0,269 |
| 0 | 0,500 |
| 1 | 0,731 |
| 2 | 0,881 |
| 4 | 0,982 |

Khi \(z\) tăng, xác suất lớp 1 tăng. Khi \(z=0\), xác suất bằng 0,5. Khi \(z\) âm rất lớn, xác suất tiến gần 0; khi \(z\) dương rất lớn, xác suất tiến gần 1.

### 2.3. Vì sao dùng sigmoid?

Sigmoid có ba đặc điểm hữu ích:

1. Biến mọi điểm số thực thành một giá trị nằm trong khoảng \((0,1)\).
2. Là hàm liên tục, khả vi, thuận lợi cho tối ưu hóa.
3. Có thể đảo ngược để biểu diễn mối liên hệ giữa xác suất và tổ hợp tuyến tính của đặc trưng.

Sigmoid không tự bảo đảm xác suất dự đoán được hiệu chỉnh tốt trên dữ liệu thực tế. Calibration vẫn cần được kiểm tra riêng.

## 3. Logit, odds và ý nghĩa tuyến tính

### 3.1. Odds là gì?

Nếu xác suất một đơn giao trễ là \(p\), **odds** của sự kiện giao trễ là:

\[
\operatorname{odds}=\frac{p}{1-p}.
\]

Ví dụ:

- Nếu \(p=0,5\), odds = 1:1.
- Nếu \(p=0,8\), odds = 4:1.
- Nếu \(p=0,2\), odds = 1:4.

Odds không giống xác suất. Xác suất 0,8 nghĩa là 80%; odds 4:1 nghĩa là khả năng xảy ra so với không xảy ra theo tỷ lệ bốn trên một.

### 3.2. Logit biến xác suất thành điểm số tuyến tính

Hàm logit là logarit tự nhiên của odds:

\[
\operatorname{logit}(p)=
\ln\left(\frac{p}{1-p}\right).
\]

Với logistic regression:

\[
\boxed{
\ln\left(\frac{p(x)}{1-p(x)}\right)
=\beta_0+\beta_1x_1+\cdots+\beta_px_p
}
\]

Đây là ý nghĩa của chữ “linear” trong logistic regression: **log-odds** là hàm tuyến tính theo các đặc trưng, không phải xác suất trực tiếp.

### 3.3. Hệ số thay đổi odds như thế nào?

Giữ các đặc trưng khác cố định, khi \(x_j\) tăng một đơn vị:

\[
\operatorname{odds}_{new}
=
\operatorname{odds}_{old}\cdot e^{\beta_j}.
\]

Vì vậy, \(e^{\beta_j}\) được gọi là **odds ratio** (*OR*) cho một đơn vị tăng của \(x_j\).

- Nếu \(\beta_j>0\), odds tăng khi \(x_j\) tăng.
- Nếu \(\beta_j<0\), odds giảm khi \(x_j\) tăng.
- Nếu \(\beta_j=0\), odds không thay đổi theo đặc trưng đó trong mô hình.

Ví dụ, nếu hệ số của thời gian chờ là \(\beta=0,7\):

\[
OR=e^{0,7}\approx2,01.
\]

Khi thời gian chờ tăng một đơn vị (ví dụ một giờ, nếu đơn vị của biến là giờ), odds giao trễ được nhân khoảng 2,01 lần, **giữ các biến khác cố định**.

Điều này **không có nghĩa xác suất giao trễ tăng gấp đôi**. Mức thay đổi xác suất phụ thuộc xác suất ban đầu và các đặc trưng còn lại.

### 3.4. Ví dụ odds ratio và xác suất

Giả sử một đơn có xác suất giao trễ ban đầu là 0,2:

\[
\operatorname{odds}_{old}=\frac{0,2}{0,8}=0,25.
\]

Nếu một đơn vị tăng của đặc trưng làm odds nhân 2,01:

\[
\operatorname{odds}_{new}=0,25\times2,01=0,5025.
\]

Xác suất mới là:

\[
p_{new}=\frac{0,5025}{1+0,5025}\approx0,334.
\]

Xác suất tăng từ 20% lên khoảng 33,4%, chứ không phải 40%. Cùng một odds ratio có thể tạo ra mức thay đổi xác suất khác nhau tại các điểm xuất phát khác nhau.

### 3.5. Hệ số của biến phân loại

Với biến phân loại, one-hot encoding thường tạo các cột chỉ báo. Một category được chọn làm nhóm tham chiếu; hệ số của category khác biểu diễn chênh lệch log-odds so với nhóm tham chiếu, khi giữ các biến còn lại cố định.

Ví dụ, nếu **standard** là nhóm tham chiếu và có hệ số của **express** bằng 0,4, odds của lớp dương ở nhóm express bằng \(e^{0,4}\) lần odds ở nhóm standard, theo mô hình và điều kiện các biến khác không đổi.

Không nên diễn giải hệ số category nếu chưa biết encoder đã chọn category tham chiếu nào và cách xử lý category lạ.

## 4. Logistic regression học tham số như thế nào?

### 4.1. Bernoulli likelihood

Với mỗi mẫu \(i\), nhãn \(y_i\) chỉ nhận 0 hoặc 1. Mô hình dự đoán xác suất \(p_i\). Xác suất quan sát nhãn của mẫu đó là:

\[
P(y_i\mid x_i)=p_i^{y_i}(1-p_i)^{1-y_i}.
\]

Nếu giả sử các quan sát độc lập có điều kiện theo đặc trưng và tham số, likelihood của toàn bộ dữ liệu là:

\[
L(\beta)=
\prod_{i=1}^{n}
p_i^{y_i}(1-p_i)^{1-y_i}.
\]

Mục tiêu cực đại hóa likelihood tương đương cực tiểu hóa negative log-likelihood.

### 4.2. Binary cross-entropy

Hàm mất mát thường dùng là binary cross-entropy (log loss):

\[
\boxed{
J(\beta)=
-\frac{1}{n}\sum_{i=1}^{n}
\left[
y_i\ln(p_i)+(1-y_i)\ln(1-p_i)
\right]
}
\]

Nếu mô hình gán xác suất cao cho nhãn đúng, loss nhỏ. Nếu mô hình rất tự tin nhưng dự đoán sai, loss bị phạt mạnh.

Ví dụ:

- Nhãn thật \(y=1\), dự đoán \(p=0,95\): loss nhỏ.
- Nhãn thật \(y=1\), dự đoán \(p=0,05\): loss lớn.
- Nhãn thật \(y=0\), dự đoán \(p=0,02\): loss nhỏ.
- Nhãn thật \(y=0\), dự đoán \(p=0,98\): loss lớn.

Cross-entropy đánh giá chất lượng xác suất, không chỉ nhãn sau threshold.

### 4.3. Tối ưu hóa

Logistic regression thường được huấn luyện bằng các phương pháp tối ưu số như gradient-based optimization hoặc các solver chuyên dụng. Với dữ liệu phù hợp, hàm loss có cấu trúc lồi theo hệ số trong logistic regression chuẩn, nên có thể tìm nghiệm tối ưu toàn cục (nếu nghiệm hữu hạn và bài toán được đặt đúng).

Không giống hồi quy tuyến tính bình phương tối thiểu, logistic regression không có nghiệm đóng thông thường cho hệ số. Thuật toán lặp cập nhật tham số để giảm loss.

### 4.4. Regularization để hạn chế overfitting

Khi có nhiều đặc trưng hoặc các biến tương quan, hệ số có thể lớn và mô hình dễ nhạy với dữ liệu. Regularization thêm một khoản phạt vào hàm mục tiêu.

**L2 regularization (Ridge):**

\[
J_{L2}(\beta)=J(\beta)+\lambda\sum_{j=1}^{p}\beta_j^2.
\]

L2 thu nhỏ hệ số, thường không đưa chúng chính xác về 0.

**L1 regularization (Lasso):**

\[
J_{L1}(\beta)=J(\beta)+\lambda\sum_{j=1}^{p}|\beta_j|.
\]

L1 có thể đưa một số hệ số về 0, tạo hiệu ứng chọn đặc trưng.

**Elastic Net** kết hợp L1 và L2, có thể hữu ích khi có các nhóm biến tương quan.

Trong scikit-learn, tham số **C** thường là nghịch đảo cường độ regularization: C nhỏ hơn nghĩa là regularization mạnh hơn. Không nên nhầm C lớn với phạt mạnh.

### 4.5. Solver và penalty

Thư viện có thể cung cấp nhiều solver với giới hạn penalty và loại dữ liệu khác nhau. Ví dụ, **lbfgs** thường dùng tốt cho L2; **liblinear** hỗ trợ L1/L2 trong nhiều thiết lập nhị phân; **saga** hỗ trợ các lựa chọn regularization rộng hơn và phù hợp một số bài toán lớn/thưa. Cần xem tài liệu phiên bản thư viện đang sử dụng khi kết hợp solver, penalty và multiclass.

## 5. Ngưỡng quyết định: từ xác suất sang nhãn

### 5.1. Ngưỡng 0,5 chỉ là lựa chọn mặc định

Logistic regression trả về xác suất \(p(x)\). Để biến xác suất thành nhãn, có thể dùng:

\[
\hat y=
\begin{cases}
1,&p(x)\ge t,\\
0,&p(x)<t.
\end{cases}
\]

Ngưỡng \(t=0,5\) thường là mặc định dễ hiểu, nhưng không phải luôn tối ưu. Trong bài toán phát hiện đơn có nguy cơ giao trễ, bỏ sót đơn thực sự trễ có thể tốn kém hơn việc kiểm tra nhầm một đơn không trễ. Khi đó có thể cần threshold thấp hơn để tăng recall.

### 5.2. Confusion matrix

Với nhãn dương là “giao trễ”:

| | Dự đoán trễ | Dự đoán đúng hạn |
| --- | ---: | ---: |
| Thực tế trễ | True Positive (TP) | False Negative (FN) |
| Thực tế đúng hạn | False Positive (FP) | True Negative (TN) |

Các metric phổ biến:

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

\[
\mathrm{Specificity}=\frac{TN}{TN+FP}
\]

\[
F1=2\cdot\frac{\mathrm{Precision}\cdot\mathrm{Recall}}
{\mathrm{Precision}+\mathrm{Recall}}.
\]

- Precision cao: trong số đơn bị cảnh báo, tỷ lệ thực sự trễ cao.
- Recall cao: phát hiện được nhiều đơn thực sự trễ.
- Specificity cao: nhận diện tốt các đơn đúng hạn.
- F1 cân bằng precision và recall theo trung bình điều hòa.

Không có metric nào tự tốt nhất cho mọi tình huống. Cần gắn metric với chi phí nhân viên kiểm tra, hậu quả giao trễ và năng lực xử lý.

### 5.3. Chọn threshold theo chi phí

Giả sử:

- \(C_{FP}\): chi phí cảnh báo nhầm một đơn không trễ.
- \(C_{FN}\): chi phí bỏ sót một đơn thực sự trễ.

Nếu xác suất giao trễ là \(p\), chi phí kỳ vọng khi dự đoán trễ là:

\[
(1-p)C_{FP}.
\]

Chi phí kỳ vọng khi dự đoán đúng hạn là:

\[
pC_{FN}.
\]

Chọn dự đoán trễ khi:

\[
(1-p)C_{FP}<pC_{FN},
\]

tương đương:

\[
\boxed{p>\frac{C_{FP}}{C_{FP}+C_{FN}}}.
\]

Đây là ngưỡng lý thuyết trong mô hình chi phí đơn giản, giả sử xác suất đã được hiệu chỉnh và chi phí cố định. Trong thực tế còn có giới hạn số nhân viên, chi phí theo mức độ trễ và hành động can thiệp; threshold cần được chọn bằng dữ liệu validation và quy trình vận hành.

### 5.4. Threshold phải được chọn trên validation

Quy trình đúng:

1. Fit mô hình trên train.
2. Dự đoán xác suất trên validation.
3. Thử threshold theo chi phí, recall, precision hoặc giới hạn xử lý.
4. Chốt threshold trước khi đánh giá test.
5. Đánh giá cuối trên test bằng mô hình và threshold đã chốt.

Không chọn threshold tối ưu trên test rồi báo kết quả đó như đánh giá độc lập.

## 6. Đánh giá logistic regression

### 6.1. ROC-AUC

ROC curve biểu diễn quan hệ giữa:

- True Positive Rate (Recall).
- False Positive Rate = FP/(FP+TN).

ROC-AUC đo khả năng xếp hạng mẫu dương cao hơn mẫu âm trên nhiều threshold. Nó không phụ thuộc một threshold cụ thể.

### 6.2. Precision-Recall và PR-AUC

Khi lớp dương hiếm, Precision-Recall curve thường cung cấp góc nhìn hữu ích hơn ROC curve. PR-AUC tập trung vào khả năng phát hiện lớp dương và số cảnh báo nhầm.

Baseline của PR-AUC phụ thuộc tỷ lệ lớp dương trong dữ liệu đánh giá. Vì vậy cần báo cáo prevalence cùng metric.

### 6.3. Log loss và Brier score

ROC-AUC/PR-AUC đánh giá khả năng xếp hạng, còn log loss và Brier score đánh giá chất lượng xác suất.

Brier score cho phân loại nhị phân:

\[
\mathrm{Brier}=\frac{1}{n}\sum_{i=1}^{n}(p_i-y_i)^2.
\]

Giá trị thấp hơn thường tốt hơn. Cần xem metric này cùng calibration plot và phân phối xác suất, vì một mô hình xếp hạng tốt chưa chắc đưa ra xác suất chính xác.

### 6.4. Đánh giá theo nhóm và thời gian

Ngoài metric tổng thể, cần phân tích theo:

- Khu vực giao hàng.
- Loại dịch vụ.
- Nhóm khách hàng hoặc loại đơn phù hợp với chính sách.
- Ngày trong tuần, mùa vụ hoặc giai đoạn vận hành.
- Mức độ thiếu dữ liệu và nguồn dữ liệu.

Một mô hình có ROC-AUC tốt toàn cục vẫn có thể hoạt động kém ở một khu vực hoặc giai đoạn. Phân tích theo nhóm giúp phát hiện sai lệch dữ liệu, drift và các giới hạn triển khai.

## 7. Class imbalance và xác suất dự đoán

### 7.1. Vì sao accuracy có thể gây hiểu lầm?

Giả sử chỉ 5% đơn giao trễ. Một mô hình luôn dự đoán “đúng hạn” đạt accuracy 95%, nhưng recall cho lớp trễ bằng 0. Đây là baseline vô dụng nếu mục tiêu là phát hiện rủi ro.

Khi lớp dương hiếm, hãy xem precision, recall, PR-AUC, confusion matrix và chi phí vận hành. Có thể dùng class weighting hoặc resampling trong training, nhưng không làm thay đổi phân phối validation/test để báo cáo metric.

### 7.2. Class weight

Trong scikit-learn, tham số **class_weight="balanced"** tự đặt trọng số nghịch đảo tỷ lệ lớp trong tập fit. Điều này làm mô hình chú ý hơn đến lớp hiếm.

Tuy nhiên, class weighting thay đổi hàm mục tiêu; xác suất đầu ra có thể không còn phản ánh trực tiếp prevalence tự nhiên. Nếu cần xác suất để ra quyết định chi phí, hãy kiểm tra calibration trên validation có phân phối phù hợp với vận hành.

### 7.3. Resampling

Có thể dùng over-sampling, under-sampling hoặc SMOTE, nhưng chỉ thực hiện trên training fold. Không resample validation/test vì các tập này phải giữ phân phối đại diện cho tình huống đánh giá.

Nếu resampling được dùng trong cross-validation, đặt sampler trong pipeline tương thích, chẳng hạn pipeline của imbalanced-learn, để thao tác chỉ diễn ra trong bước fit của training fold.

## 8. Calibration: xác suất 0,8 có nghĩa gì?

Một mô hình được hiệu chỉnh tốt khi trong nhóm các dự đoán gần 0,8, khoảng 80% mẫu thực sự thuộc lớp dương (xét trong điều kiện đánh giá phù hợp).

Calibration khác với discrimination:

- **Discrimination:** mô hình xếp hạng mẫu dương cao hơn mẫu âm.
- **Calibration:** xác suất dự đoán phù hợp với tần suất thực tế.

Một mô hình có ROC-AUC cao có thể vẫn quá tự tin hoặc thiếu tự tin. Nếu xác suất được dùng để ước lượng chi phí, phân bổ nguồn lực hoặc ra quyết định theo ngưỡng, calibration đặc biệt quan trọng.

### 8.1. Reliability diagram

Chia các dự đoán thành nhóm theo xác suất, rồi so sánh xác suất trung bình với tỷ lệ dương thực tế trong từng nhóm. Nếu mô hình hiệu chỉnh tốt, các điểm gần đường chéo \(y=x\).

### 8.2. Platt scaling và isotonic calibration

Một số phương pháp hiệu chỉnh:

- **Sigmoid/Platt scaling:** học phép biến đổi sigmoid trên điểm số mô hình.
- **Isotonic regression:** học hàm đơn điệu linh hoạt hơn, nhưng cần đủ dữ liệu calibration để tránh overfit.

Calibration phải được fit trên dữ liệu validation/calibration riêng hoặc bằng cross-validation được thiết kế đúng. Không fit calibrator trên test rồi báo metric test như độc lập.

## 9. Các giả định và giới hạn cần hiểu

### 9.1. Tuyến tính trong log-odds

Logistic regression giả định log-odds thay đổi tuyến tính theo các đặc trưng đầu vào trong mô hình đã chỉ định:

\[
\operatorname{logit}(p)=\beta_0+\beta^\top x.
\]

Điều này không có nghĩa quan hệ giữa xác suất và từng biến là đường thẳng; sigmoid tạo quan hệ cong trên thang xác suất. Nếu quan hệ trong logit phi tuyến, có thể tạo biến đa thức, spline, biến tương tác hoặc dùng mô hình khác.

### 9.2. Không yêu cầu đặc trưng phân phối chuẩn

Logistic regression **không yêu cầu các biến đầu vào phải phân phối chuẩn**, cũng không yêu cầu hai lớp có ma trận hiệp phương sai bằng nhau như một số cách diễn giải của LDA cổ điển.

Chuẩn hóa vẫn có ích cho tối ưu hóa và regularization, đặc biệt khi các biến có đơn vị rất khác nhau.

### 9.3. Độc lập và cấu trúc dữ liệu

Các quan sát phụ thuộc nhau (ví dụ nhiều đơn của cùng khách hàng hoặc nhiều bản ghi của cùng thiết bị) có thể làm sai lệch đánh giá nếu chia tập ngẫu nhiên. Cần chọn group split, time split hoặc phương pháp ước lượng độ bất định phù hợp với cấu trúc dữ liệu.

### 9.4. Đa cộng tuyến và phân tách hoàn hảo

- **Đa cộng tuyến:** các biến tương quan mạnh có thể làm hệ số khó ổn định và khó diễn giải. Regularization và kiểm tra tương quan/VIF có thể hỗ trợ.
- **Complete separation:** một hoặc một tổ hợp biến phân tách hoàn hảo hai lớp. Khi đó ước lượng maximum likelihood không phạt có thể không hữu hạn hoặc hệ số tăng rất lớn. Regularization và xem xét dữ liệu/đặc trưng giúp xử lý.
- **Ngoại lệ và điểm ảnh hưởng lớn:** một số mẫu cực đoan có thể tác động mạnh tới hệ số; cần kiểm tra dữ liệu và phân tích độ nhạy.

### 9.5. Hệ số không chứng minh quan hệ nhân quả

Hệ số dương không chứng minh tăng đặc trưng đó sẽ gây ra tăng xác suất kết quả. Hệ số là quan hệ có điều kiện theo mô hình và tập dữ liệu; có thể bị ảnh hưởng bởi biến bỏ sót, cách chọn mẫu, đo lường và confounding.

## 10. Ví dụ Python với scikit-learn

Ví dụ dưới đây tạo dữ liệu phân loại nhị phân có mất cân bằng lớp, chia train/validation/test theo phân tầng, chuẩn hóa bên trong pipeline và huấn luyện logistic regression.

~~~python
import numpy as np

from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    log_loss,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=4000,
    n_features=12,
    n_informative=6,
    n_redundant=2,
    weights=[0.85, 0.15],
    class_sep=1.0,
    random_state=42,
)

# Tách test trước; sau đó tách validation từ phần development.
X_dev, X_test, y_dev, y_test = train_test_split(
    X, y,
    test_size=0.20,
    stratify=y,
    random_state=42,
)

X_train, X_valid, y_train, y_valid = train_test_split(
    X_dev, y_dev,
    test_size=0.25,
    stratify=y_dev,
    random_state=42,
)

model = Pipeline([
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(
        C=1.0,
        penalty="l2",
        max_iter=2000,
        random_state=42,
    )),
])

model.fit(X_train, y_train)

valid_probability = model.predict_proba(X_valid)[:, 1]

print("Validation ROC-AUC:", roc_auc_score(y_valid, valid_probability))
print("Validation PR-AUC:", average_precision_score(y_valid, valid_probability))
print("Validation log loss:", log_loss(y_valid, valid_probability))

# Chọn threshold trên validation theo một mục tiêu đã định.
thresholds = np.linspace(0.05, 0.95, 91)
best_threshold = 0.5
best_cost = float("inf")

false_positive_cost = 1.0
false_negative_cost = 5.0

for threshold in thresholds:
    prediction = (valid_probability >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(
        y_valid, prediction, labels=[0, 1]
    ).ravel()

    cost = (
        false_positive_cost * fp
        + false_negative_cost * fn
    )

    if cost < best_cost:
        best_cost = cost
        best_threshold = threshold

print("Chosen threshold:", best_threshold)

# Chỉ đánh giá test sau khi mô hình và threshold đã được chốt.
test_probability = model.predict_proba(X_test)[:, 1]
test_prediction = (test_probability >= best_threshold).astype(int)

print("Test ROC-AUC:", roc_auc_score(y_test, test_probability))
print("Test PR-AUC:", average_precision_score(y_test, test_probability))
print("Test log loss:", log_loss(y_test, test_probability))
print("Test confusion matrix:")
print(confusion_matrix(y_test, test_prediction))
~~~

**Giải thích:**

- StandardScaler nằm trong Pipeline nên chỉ fit trên X_train; validation và test được transform bằng thống kê đã học.
- X_test không tham gia chọn mô hình hoặc threshold.
- Threshold được chọn trên validation theo chi phí giả định; chi phí thực tế cần được thống nhất với nghiệp vụ.
- Dữ liệu mô phỏng chỉ minh họa quy trình, không chứng minh hiệu quả trên dữ liệu đơn hàng thực.
- Khi triển khai, cần đánh giá calibration, drift, khả năng tái tạo đặc trưng và các nhóm có ảnh hưởng nghiệp vụ.

### 10.1. Xem hệ số và odds ratio

Sau khi fit, có thể xem hệ số của logistic regression:

~~~python
classifier = model.named_steps["classifier"]

coefficients = classifier.coef_[0]
odds_ratios = np.exp(coefficients)

for index, (coefficient, odds_ratio) in enumerate(
    zip(coefficients, odds_ratios)
):
    print(
        index,
        "coefficient =", coefficient,
        "odds_ratio =", odds_ratio,
    )
~~~

Do các đặc trưng đã được chuẩn hóa, một đơn vị tăng ở đây tương ứng **một độ lệch chuẩn của biến gốc** (theo scaler fit trên train), không phải một đơn vị đo ban đầu. Nếu muốn diễn giải theo đơn vị nghiệp vụ, cần chuyển đổi hoặc trình bày rõ thang đo.

## 11. Các lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Nghĩ logistic regression dự đoán trực tiếp nhãn 0/1 | Mô hình cơ bản ước lượng xác suất; nhãn cần threshold | Phân biệt predict_proba với predict |
| Nghĩ hệ số 0,7 nghĩa xác suất tăng 70% | Hệ số tác động lên log-odds | Dùng odds ratio \(e^\beta\), giải thích có điều kiện |
| Mặc định threshold 0,5 luôn tốt nhất | Chi phí FP/FN và prevalence khác nhau | Chọn threshold trên validation theo mục tiêu |
| Chỉ báo cáo accuracy | Có thể che giấu bỏ sót lớp hiếm | Báo cáo precision, recall, PR-AUC, confusion matrix |
| Fit scaler trên toàn bộ dữ liệu | Leakage từ validation/test | Dùng Pipeline, fit trên train |
| Dùng class_weight rồi tin xác suất đã hiệu chỉnh | Reweighting có thể làm thay đổi xác suất ước lượng | Kiểm tra calibration trên phân phối phù hợp |
| Xem ROC-AUC cao là xác suất chính xác | AUC đo xếp hạng, không đo calibration | Xem log loss, Brier và reliability diagram |
| Cho rằng logistic regression yêu cầu X phân phối chuẩn | Đây không phải giả định của mô hình | Kiểm tra logit, cấu trúc dữ liệu và chất lượng biến |
| Diễn giải hệ số như quan hệ nhân quả | Mô hình quan sát không tự xác định nhân quả | Nêu giới hạn và thiết kế nghiên cứu phù hợp |
| Chọn threshold hoặc feature bằng test | Test mất tính độc lập | Dùng validation/inner CV, giữ test cuối |

## 12. Quy trình thực hành đề xuất

1. **Định nghĩa lớp dương:** mô tả chính xác sự kiện y=1, thời điểm và quy tắc tạo nhãn.
2. **Xác định thời điểm dự đoán:** loại dữ liệu chưa sẵn có hoặc không được phép sử dụng.
3. **Khám phá dữ liệu:** tỷ lệ lớp, missingness, outlier, tương quan và các biến có nguy cơ leakage.
4. **Chia train/validation/test:** dùng stratified, temporal hoặc group split tùy tình huống.
5. **Xây pipeline:** imputation, encoding, scaling và logistic regression nằm trong cùng pipeline.
6. **Huấn luyện baseline:** bắt đầu với regularization hợp lý và metric đã chọn.
7. **Tối ưu siêu tham số:** dùng validation hoặc cross-validation trên training partition.
8. **Đánh giá xác suất:** log loss, Brier score, ROC/PR và calibration.
9. **Chọn threshold:** dựa trên chi phí sai lầm và năng lực vận hành, chỉ dùng validation.
10. **Phân tích sai số:** xem FP/FN theo nhóm, thời gian và loại đối tượng.
11. **Đánh giá cuối:** chỉ dùng test sau khi đã chốt pipeline và threshold.
12. **Triển khai và giám sát:** lưu scaler/model/threshold, theo dõi drift, calibration và hiệu năng.

## 13. Bài tập tự luyện

### Bài 1 — Tính xác suất từ điểm số

Một logistic regression có:

\[
z=-1+0,8x_1-0,5x_2.
\]

Với \(x_1=2\), \(x_2=1\):

1. Tính z.
2. Tính xác suất lớp 1 bằng sigmoid.
3. Với threshold 0,5, dự đoán nhãn nào?
4. Nếu threshold tăng lên 0,8, kết quả có đổi không?

### Bài 2 — Diễn giải hệ số

Một mô hình có hệ số của thời gian chờ (đơn vị giờ) là 0,4.

1. Tính odds ratio.
2. Diễn giải ý nghĩa khi thời gian chờ tăng 1 giờ, giữ các biến khác cố định.
3. Vì sao không thể nói xác suất tăng 40%?

### Bài 3 — Chọn threshold theo chi phí

Một hệ thống có chi phí cảnh báo nhầm \(C_{FP}=2\) đơn vị và chi phí bỏ sót \(C_{FN}=8\) đơn vị.

1. Tính threshold lý thuyết theo công thức chi phí đơn giản.
2. Vì sao threshold 0,5 có thể không phù hợp?
3. Nêu cách kiểm tra threshold trên dữ liệu thực.

### Bài 4 — Đánh giá lớp mất cân bằng

Trong tập test có 1.000 đơn, 50 đơn giao trễ. Một mô hình dự đoán tất cả đơn đều đúng hạn.

1. Tính accuracy.
2. Tính recall cho lớp giao trễ.
3. Giải thích vì sao accuracy không phản ánh khả năng phát hiện đơn trễ.
4. Nêu hai metric hoặc công cụ bổ sung cần xem.

### Bài 5 — Nhận diện rò rỉ trong pipeline

Một nhóm chuẩn hóa X trên toàn bộ dữ liệu, rồi mới chia train/test và fit logistic regression. Hãy chỉ ra lỗi, giải thích hậu quả và viết lại cấu trúc quy trình bằng Pipeline.

### Đáp án tự đối chiếu

**Bài 1:**

\[
z=-1+0,8(2)-0,5(1)=0,1.
\]

\[
p=\sigma(0,1)=\frac{1}{1+e^{-0,1}}\approx0,525.
\]

Với threshold 0,5, dự đoán lớp 1. Với threshold 0,8, dự đoán lớp 0 vì 0,525 nhỏ hơn 0,8.

**Bài 2:**

\[
OR=e^{0,4}\approx1,492.
\]

Khi thời gian chờ tăng một giờ, odds của sự kiện dương được nhân khoảng 1,492 lần, giữ các biến khác cố định. Không thể nói xác suất tăng 40% vì hệ số tác động lên log-odds; thay đổi xác suất phụ thuộc điểm xuất phát và các đặc trưng khác.

**Bài 3:**

\[
t=\frac{C_{FP}}{C_{FP}+C_{FN}}
=\frac{2}{2+8}=0,2.
\]

Ngưỡng 0,5 có thể bỏ sót nhiều trường hợp dương khi chi phí bỏ sót cao hơn chi phí cảnh báo nhầm. Trên dữ liệu thực, dùng validation có phân phối phù hợp, tính chi phí cho nhiều threshold, xem năng lực xử lý và chốt threshold trước khi mở test.

**Bài 4:** Accuracy = 950/1000 = 95%. Recall lớp trễ = 0/50 = 0%. Mô hình không phát hiện được đơn trễ dù accuracy cao do lớp âm chiếm đa số. Cần xem confusion matrix, precision/recall, PR-AUC hoặc balanced accuracy; metric cụ thể tùy mục tiêu phát hiện.

**Bài 5:** Scaler đã học mean/std từ cả test nên test ảnh hưởng trạng thái tiền xử lý. Hãy chia dữ liệu trước, tạo Pipeline gồm StandardScaler và LogisticRegression, fit Pipeline trên train rồi đánh giá trên test. Trong cross-validation, truyền pipeline chưa fit vào cross_validate để scaler được fit riêng trên từng training fold.

## 14. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Binary classification** | Dự đoán một trong hai lớp 0/1. |
| **Sigmoid** | Chuyển điểm số tuyến tính thành xác suất trong khoảng (0,1). |
| **Logit** | Logarit của odds; tuyến tính theo đặc trưng trong logistic regression. |
| **Odds** | Tỷ lệ xác suất xảy ra so với không xảy ra. |
| **Odds ratio** | \(e^{\beta_j}\), hệ số nhân odds khi đặc trưng tăng một đơn vị. |
| **Binary cross-entropy** | Loss đánh giá xác suất dự đoán cho nhãn nhị phân. |
| **L1/L2 regularization** | Phạt hệ số để kiểm soát độ phức tạp và overfitting. |
| **Threshold** | Ngưỡng chuyển xác suất thành nhãn quyết định. |
| **ROC-AUC / PR-AUC** | Đánh giá khả năng xếp hạng qua nhiều threshold. |
| **Calibration** | Mức phù hợp giữa xác suất dự đoán và tần suất thực tế. |
| **Class imbalance** | Tỷ lệ lớp không cân bằng; accuracy có thể gây hiểu lầm. |
| **Pipeline** | Đóng gói preprocessing và mô hình để fit đúng trên train/fold train. |

**Kết luận:** Logistic regression xây dựng một điểm số tuyến tính trên đặc trưng, biến điểm số thành xác suất bằng sigmoid và học hệ số bằng cách tối ưu binary cross-entropy. Hệ số tác động tuyến tính lên log-odds; odds ratio giúp diễn giải mức thay đổi odds khi một biến tăng, nhưng không được hiểu nhầm thành phần trăm thay đổi xác suất. Để dùng mô hình đáng tin cậy, cần chọn threshold theo chi phí, đánh giá cả khả năng xếp hạng lẫn calibration, xử lý mất cân bằng và đặt mọi bước tiền xử lý trong pipeline được fit trên dữ liệu huấn luyện hợp lệ.
