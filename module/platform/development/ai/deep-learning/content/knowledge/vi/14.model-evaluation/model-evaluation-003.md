# ROC-AUC, PR-AUC và giới hạn khi dữ liệu mất cân bằng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Tính và diễn giải **TPR/Recall, FPR, Precision, Specificity**, đường ROC và đường Precision–Recall.
2. Giải thích ROC-AUC như một chỉ số xếp hạng, phân biệt nó với độ chính xác phân loại tại một ngưỡng cụ thể.
3. Hiểu vì sao ROC-AUC cao vẫn có thể đi kèm Precision thấp khi lớp dương hiếm; tính mối liên hệ giữa prevalence, TPR, FPR và Precision.
4. Phân biệt **Average Precision (AP)** với diện tích hình thang dưới đường PR; không dùng hai cách tính như thể luôn giống nhau.
5. Chọn metric và threshold theo mục tiêu vận hành, chi phí false positive/false negative và năng lực xử lý.
6. Đánh giá mô hình trên dữ liệu mất cân bằng bằng scikit-learn, confidence interval, kiểm tra calibration và protocol chia tập không rò rỉ.

Bài thuộc chương **Đánh giá mô hình** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm. Khi lớp dương hiếm, chỉ báo cáo Accuracy hoặc ROC-AUC có thể che khuất số lượng cảnh báo sai mà hệ thống tạo ra; cần chọn chỉ số phù hợp với mục tiêu và phân phối dữ liệu triển khai.

> **Thông điệp chính:** ROC-AUC đo khả năng xếp hạng mẫu dương cao hơn mẫu âm trên nhiều threshold. PR-AUC/AP nhấn mạnh Precision và Recall của lớp dương. Với dữ liệu mất cân bằng, hãy đọc cả hai cùng prevalence, confusion matrix, threshold và chi phí vận hành.

## 1. Ma trận nhầm lẫn và các tỷ lệ nền tảng

Giả sử bài toán phân loại nhị phân có lớp dương là sự kiện cần phát hiện, chẳng hạn ảnh có tổn thương, bản ghi âm có bất thường, giao dịch gian lận hoặc thông điệp độc hại. Tại một threshold, mô hình dự đoán positive/negative và ta so với nhãn thật:

| | Dự đoán dương | Dự đoán âm |
|---|---:|---:|
| **Thực tế dương** | True Positive (TP) | False Negative (FN) |
| **Thực tế âm** | False Positive (FP) | True Negative (TN) |

Từ bốn số đếm này:

\[
\operatorname{Recall}=\operatorname{TPR}
=\frac{TP}{TP+FN},
\]

\[
\operatorname{FPR}=\frac{FP}{FP+TN},
\qquad
\operatorname{Specificity}=1-\operatorname{FPR}
=\frac{TN}{TN+FP},
\]

\[
\operatorname{Precision}
=\frac{TP}{TP+FP},
\qquad
\operatorname{Accuracy}
=\frac{TP+TN}{TP+FP+FN+TN}.
\]

Trong bài toán phát hiện lớp dương hiếm:

- **Recall/TPR** trả lời: trong số sự kiện dương thật, mô hình tìm được bao nhiêu phần trăm?
- **Precision** trả lời: trong số cảnh báo dương do mô hình đưa ra, bao nhiêu phần trăm đúng?
- **FPR** trả lời: trong số mẫu âm thật, bao nhiêu phần trăm bị báo động nhầm?
- **Specificity** trả lời: mô hình loại đúng bao nhiêu phần trăm mẫu âm?

Không nên nhầm FPR với tỷ lệ false discovery \(FP/(TP+FP)=1-\text{Precision}\). FPR lấy mẫu âm làm mẫu số; false discovery lấy các dự đoán dương làm mẫu số.

### 1.1. Vì sao Accuracy dễ gây hiểu lầm?

Giả sử có 10.000 mẫu, chỉ 100 mẫu dương và 9.900 mẫu âm. Một mô hình luôn dự đoán âm có:

\[
\operatorname{Accuracy}=\frac{9900}{10000}=99\%.
\]

Nhưng Recall của lớp dương bằng 0: mô hình **bỏ sót toàn bộ sự kiện cần phát hiện**. Accuracy cao trong trường hợp này không chứng minh mô hình hữu ích.

Prevalence, tức tỷ lệ lớp dương trong dữ liệu:

\[
\boxed{\pi=P(Y=1)=\frac{TP+FN}{N}.}
\]

Trong ví dụ trên, \(\pi=100/10000=1\%\). Đây là thông tin cần ghi kèm khi báo cáo PR metric vì baseline của Precision phụ thuộc prevalence.

## 2. ROC curve: TPR đổi theo FPR khi thay threshold

Một bộ phân loại thường trả **score** hoặc xác suất \(s(x)\), rồi ta chọn threshold \(t\):

\[
\hat y_t=
\begin{cases}
1,&s(x)\ge t,\\
0,&s(x)<t.
\end{cases}
\]

Thay đổi \(t\) làm TP, FP, FN và TN thay đổi. Đường ROC (*Receiver Operating Characteristic*) biểu diễn:

\[
\boxed{x=\operatorname{FPR}(t),\qquad y=\operatorname{TPR}(t).}
\]

- Trục ngang: FPR, từ 0 đến 1.
- Trục dọc: TPR/Recall, từ 0 đến 1.
- Threshold cao thường tạo ít dự đoán dương hơn: FPR và TPR thường giảm.
- Threshold thấp thường tăng Recall, đồng thời có thể làm tăng FPR.

~~~mermaid
flowchart TD
    A["Score liên tục từ mô hình"] --> B["Chọn threshold t"]
    B --> C["Dự đoán dương nếu score ≥ t"]
    C --> D["Tính TP, FP, FN, TN"]
    D --> E["TPR = TP / (TP + FN)"]
    D --> F["FPR = FP / (FP + TN)"]
    E --> G["Một điểm trên ROC: (FPR, TPR)"]
    F --> G
    G --> H["Lặp với nhiều threshold"]
    H --> I["ROC curve"]
~~~

Một bộ phân loại hoàn hảo có điểm \((0,1)\): không có false positive và tìm được toàn bộ positive. Một mô hình ngẫu nhiên không có khả năng phân biệt thường nằm quanh đường chéo từ \((0,0)\) đến \((1,1)\).

### 2.1. ROC-AUC là gì?

**ROC-AUC** là diện tích dưới đường ROC:

\[
\operatorname{ROC\text{-}AUC}
=\int_0^1 \operatorname{TPR}(u)\,du,
\]

trong đó \(u\) là FPR. AUC nằm trong khoảng 0 đến 1:

| ROC-AUC | Diễn giải khái quát |
|---:|---|
| 1,00 | Xếp hạng hoàn hảo trên tập đánh giá. |
| 0,50 | Tương đương mức ngẫu nhiên theo kỳ vọng. |
| Dưới 0,50 | Xếp hạng có thể đang đảo chiều; kiểm tra nhãn positive/negative và hướng score. |

Một diễn giải quan trọng: ROC-AUC xấp xỉ xác suất score của một mẫu dương được xếp cao hơn score của một mẫu âm lấy ngẫu nhiên; nếu hai score bằng nhau, phép diễn giải chuẩn tính một nửa điểm cho cặp hòa. Đây là chỉ số **khả năng xếp hạng**, không phải tỷ lệ dự đoán đúng tại một threshold.

### 2.2. ROC-AUC không cho biết threshold nào nên dùng

Một mô hình có ROC-AUC 0,95 vẫn cần threshold phù hợp với ứng dụng. ROC-AUC gộp hành vi trên nhiều threshold; nó không cho biết:

- Ở threshold triển khai, Precision là bao nhiêu?
- Hệ thống sẽ tạo bao nhiêu cảnh báo mỗi ngày?
- Recall có đạt mức tối thiểu nghiệp vụ không?
- Chi phí false positive và false negative có chấp nhận được không?

Vì vậy, ROC-AUC không thay thế confusion matrix và metric tại threshold đã chọn.

## 3. Precision–Recall curve: tập trung vào lớp dương

Đường PR (*Precision–Recall*) biểu diễn:

\[
\boxed{x=\operatorname{Recall}(t)=\operatorname{TPR}(t),
\qquad y=\operatorname{Precision}(t).}
\]

Mỗi threshold tạo một cặp Recall–Precision. Khi hạ threshold, thường tìm được thêm mẫu dương nên Recall tăng; nhưng nhiều mẫu âm cũng có thể được dự đoán dương, khiến Precision giảm.

- **Recall cao**: ít bỏ sót sự kiện dương.
- **Precision cao**: ít cảnh báo sai trong số các dự đoán dương.
- Đường PR cho thấy sự đánh đổi giữa hai mục tiêu này theo threshold.

~~~mermaid
flowchart LR
    A["Score của mô hình"] --> B["Quét threshold"]
    B --> C["TP, FP, FN"]
    C --> D["Recall = TP / (TP + FN)"]
    C --> E["Precision = TP / (TP + FP)"]
    D --> F["Điểm (Recall, Precision)"]
    E --> F
    F --> G["PR curve"]
~~~

### 3.1. Baseline của PR curve

Với bộ phân loại ngẫu nhiên độc lập với nhãn, Precision kỳ vọng tại các dự đoán dương xấp xỉ prevalence:

\[
\boxed{\operatorname{Precision}_{\mathrm{baseline}}\approx\pi.}
\]

Nếu chỉ 1% mẫu là positive, baseline PR nằm quanh Precision 0,01. Nếu prevalence tăng lên 20%, baseline tăng lên khoảng 0,20. Vì vậy, khi báo PR curve hoặc AP cần ghi **tỷ lệ lớp dương trong tập đánh giá**.

Đường ROC của một bộ phân loại ngẫu nhiên vẫn có kỳ vọng là đường chéo với AUC 0,5, bất kể prevalence. ROC và PR nhìn cùng score nhưng nhấn mạnh những khía cạnh khác nhau.

### 3.2. Precision phụ thuộc prevalence như thế nào?

Gọi \(\pi\) là prevalence, TPR là Recall và FPR là tỷ lệ báo dương nhầm trên mẫu âm. Theo định lý Bayes:

\[
\boxed{
\operatorname{Precision}
=\frac{\pi\operatorname{TPR}}
{\pi\operatorname{TPR}+(1-\pi)\operatorname{FPR}}.
}
\]

Đây là công thức quan trọng nhất để hiểu giới hạn ROC-AUC trên dữ liệu mất cân bằng. Ngay cả khi TPR cao và FPR trông nhỏ, số mẫu âm rất lớn vẫn có thể tạo nhiều FP so với số TP.

## 4. Ví dụ số: ROC nhìn tốt nhưng Precision vẫn thấp

Giả sử tập kiểm tra có 10.000 mẫu:

- 100 mẫu dương: prevalence \(=1\%\).
- 9.900 mẫu âm.

Xét hai threshold của cùng một mô hình hoặc hai điểm vận hành:

| Số đếm | Threshold A | Threshold B |
|---|---:|---:|
| TP | 90 | 80 |
| FN | 10 | 20 |
| FP | 495 | 90 |
| TN | 9.405 | 9.810 |
| Recall/TPR | \(90/100=0,90\) | \(80/100=0,80\) |
| FPR | \(495/9900=0,05\) | \(90/9900\approx0,0091\) |
| Precision | \(90/(90+495)\approx0,154\) | \(80/(80+90)\approx0,471\) |

Ở threshold A:

- Recall đạt 90%.
- FPR chỉ 5%.
- Nhưng Precision chỉ khoảng 15,4%: trong 585 cảnh báo, chỉ có 90 cảnh báo đúng.

Ở threshold B:

- Recall giảm còn 80%.
- FPR giảm xuống khoảng 0,91%.
- Precision tăng lên khoảng 47,1%.

Hai threshold minh họa một đánh đổi vận hành. Nếu bỏ sót sự kiện rất đắt, A có thể được cân nhắc; nếu mỗi cảnh báo phải được chuyên gia xử lý và năng lực xử lý thấp, B có thể phù hợp hơn. **Không thể chọn threshold chỉ bằng việc nhìn một điểm ROC hoặc PR**; cần chi phí và ràng buộc thật.

### 4.1. Tính Precision bằng prevalence

Với threshold A:

\[
\operatorname{Precision}
=\frac{0,01\times0,90}
{0,01\times0,90+0,99\times0,05}
=\frac{0,009}{0,0585}
\approx0,1538.
\]

Kết quả khớp \(90/(90+495)\). Nếu giữ nguyên TPR \(=0,90\) và FPR \(=0,05\) nhưng prevalence chỉ còn 0,1%:

\[
\operatorname{Precision}
=\frac{0,001\times0,90}
{0,001\times0,90+0,999\times0,05}
\approx0,0177.
\]

Precision chỉ còn khoảng 1,77%. Đây là lý do mô hình có thể hoạt động khác đáng kể khi tỷ lệ sự kiện trong môi trường triển khai thay đổi, dù ROC curve theo phân phối score có điều kiện của từng lớp không đổi.

### 4.2. ROC không hoàn toàn vô ích khi dữ liệu mất cân bằng

ROC-AUC vẫn hữu ích để đánh giá **khả năng phân biệt/xếp hạng** giữa positive và negative. Trong điều kiện phân phối score của từng lớp không thay đổi, TPR và FPR là các tỷ lệ có điều kiện nên đường ROC không phụ thuộc trực tiếp vào prevalence. Tuy nhiên:

- FPR 1% trên 10 triệu mẫu âm tương ứng 100.000 false positives.
- FPR 1% trên 1.000 mẫu âm tương ứng 10 false positives.
- Precision và số cảnh báo phụ thuộc prevalence và quy mô tập dữ liệu.

Do đó, giới hạn không phải "ROC-AUC sai", mà là **ROC-AUC một mình không mô tả đầy đủ hiệu quả phát hiện positive hiếm và khối lượng cảnh báo thực tế**.

## 5. PR-AUC, Average Precision và cách tính diện tích

Trong tài liệu và thư viện, thuật ngữ **PR-AUC** đôi khi được dùng không thống nhất. Cần nói rõ cách tính thay vì chỉ ghi một con số.

### 5.1. Average Precision (AP)

AP tổng hợp Precision theo các mức tăng Recall, với dạng không nội suy thường dùng:

\[
\boxed{
\operatorname{AP}
=\sum_k (R_k-R_{k+1})P_k,
}
\]

trong đó các điểm Recall được sắp theo chiều giảm, \(P_k\) là Precision tương ứng và mỗi khoảng Recall được nhân với mức Precision tại điểm theo quy ước xấp xỉ của AP. AP thường được dùng để đánh giá xếp hạng lớp dương hiếm.

Trong scikit-learn, average_precision_score tính AP theo cách cộng trọng số các giá trị Precision tại những mức tăng Recall; **không nội suy tuyến tính** giữa các điểm như quy tắc hình thang.

### 5.2. Diện tích hình thang dưới PR curve

Một cách khác là áp dụng tích phân số hình thang:

\[
A_{\mathrm{PR,trapezoid}}
=\int_0^1 \operatorname{Precision}(R)\,dR
\approx\operatorname{trapz}(P,R).
\]

Vì PR curve là đường bậc thang theo threshold và có điểm nhảy, diện tích hình thang có thể khác AP không nội suy. Cả hai cách đều có thể xuất hiện dưới nhãn "PR-AUC" trong báo cáo; phải ghi rõ đang dùng **AP** hay **trapezoidal PR-AUC**.

| Chỉ số | Cách tính | Khi báo cáo |
|---|---|---|
| ROC-AUC | Diện tích dưới ROC curve. | Ghi score dùng để xếp hạng và tập đánh giá. |
| Average Precision | Tổng Precision có trọng số theo mức tăng Recall, không nội suy tuyến tính. | Ghi rõ AP, thư viện và average mode nếu đa lớp. |
| PR-AUC hình thang | Tích phân số bằng quy tắc hình thang trên các điểm PR. | Ghi rõ cách tích phân và thứ tự điểm. |

Không so sánh hai kết quả nếu một nhóm báo AP và nhóm khác báo diện tích hình thang mà không kiểm tra phương pháp.

### 5.3. AP không phải Precision tại threshold 0,5

AP là chỉ số tổng hợp qua nhiều threshold. Precision tại threshold 0,5 chỉ là một điểm vận hành, và threshold 0,5 chỉ có ý nghĩa đặc biệt nếu score đã được hiệu chuẩn theo xác suất và chi phí/priors phù hợp. Một mô hình có AP cao vẫn có thể có Precision kém tại threshold đang triển khai.

## 6. Chọn metric theo mục tiêu hệ thống

Không có một metric duy nhất phù hợp cho mọi ứng dụng. Hãy xác định trước chi phí của FN, FP, số cảnh báo có thể xử lý và mục tiêu tối thiểu.

| Mục tiêu nghiệp vụ | Metric nên theo dõi | Câu hỏi cần trả lời |
|---|---|---|
| Không bỏ sót sự kiện nghiêm trọng | Recall, Recall tại FPR/Precision tối thiểu | Có thể tìm được bao nhiêu positive mà không tạo quá nhiều cảnh báo? |
| Chuyên gia phải duyệt từng cảnh báo | Precision, PR-AUC/AP, số FP/ngày | Trong các cảnh báo, bao nhiêu là đúng và khối lượng công việc ra sao? |
| Giới hạn tỷ lệ báo động sai | FPR, Specificity, Recall tại FPR mục tiêu | Khi FPR không vượt ngưỡng, Recall đạt bao nhiêu? |
| Giới hạn số lượng cảnh báo | Precision@K, Recall@K, top-K recall | Trong K cảnh báo ưu tiên, có bao nhiêu sự kiện đúng? |
| Cần cân bằng Precision và Recall | F1 hoặc F-beta | Mức đánh đổi có phù hợp chi phí thực tế không? |
| Cần xác suất đáng tin để ra quyết định | Calibration curve, Brier score, log loss | Dự đoán 0,8 có thực sự đúng khoảng 80% trên nhóm tương ứng không? |

### 6.1. F1 và F-beta

F1 là trung bình điều hòa giữa Precision và Recall:

\[
F_1=2\frac{\operatorname{Precision}\cdot\operatorname{Recall}}
{\operatorname{Precision}+\operatorname{Recall}}.
\]

F-beta cho phép đặt trọng số tương đối:

\[
F_\beta=(1+\beta^2)
\frac{\beta^2PR}{\beta^2P+R},
\]

với \(P\) là Precision và \(R\) là Recall. \(\beta>1\) nhấn mạnh Recall; \(\beta<1\) nhấn mạnh Precision. F1/F-beta vẫn phụ thuộc threshold và không phản ánh trực tiếp số cảnh báo hay chi phí tiền tệ.

### 6.2. Expected cost

Nếu chi phí FN là \(C_{FN}\), chi phí FP là \(C_{FP}\), chi phí kỳ vọng trên mỗi mẫu tại threshold \(t\) có thể viết:

\[
\boxed{
\mathcal C(t)=
C_{FN}\pi[1-\operatorname{TPR}(t)]
+C_{FP}(1-\pi)\operatorname{FPR}(t).
}
\]

Đây là mô hình chi phí đơn giản, giả định chi phí mỗi lỗi cố định và cùng quy mô cho mỗi mẫu. Trong thực tế có thể cần tính chi phí theo thời gian, nhóm khách hàng, mức độ nghiêm trọng, số người xử lý và giới hạn công suất.

### 6.3. Threshold theo ràng buộc thay vì tối đa hóa một metric

Một số quy tắc có thể dùng trên **validation set**:

- Chọn threshold có Recall cao nhất trong các threshold đạt Precision tối thiểu.
- Chọn threshold có FPR không vượt quá giới hạn nghiệp vụ và Recall cao nhất.
- Chọn threshold giảm expected cost theo ma trận chi phí đã thống nhất.
- Chọn top-K theo công suất xử lý, sau đó báo Precision@K và Recall@K.

Nếu mục tiêu là "Recall ít nhất 95%", không nên chọn threshold chỉ vì nó cho F1 cao nhất mà không kiểm tra Recall có đạt 95% hay không.

## 7. Chọn threshold và đánh giá tại điểm vận hành

ROC-AUC/AP đánh giá score trên nhiều threshold. Hệ thống thực tế cần một threshold cụ thể, hoặc một chính sách top-K. Quy trình đúng:

1. Huấn luyện trên train.
2. Dùng validation để chọn mô hình, threshold và quy tắc vận hành.
3. Đóng băng mô hình cùng threshold.
4. Đánh giá một lần trên test độc lập.
5. Khi triển khai, theo dõi prevalence, Precision, Recall, FPR, số cảnh báo và drift.

Không chọn threshold trên test rồi báo kết quả test đó như đánh giá độc lập; việc đó làm test tham gia vào quyết định mô hình.

### 7.1. Ví dụ chọn threshold theo Precision tối thiểu

Giả sử bộ phận xử lý yêu cầu Precision trên validation **ít nhất 40%**, sau đó muốn Recall cao nhất trong các threshold đáp ứng ràng buộc. Ta cần:

- Tính Precision và Recall tại từng threshold.
- Bỏ điểm cuối của mảng precision/recall nếu không có threshold tương ứng (chi tiết API ở phần code).
- Chọn threshold hợp lệ có Recall cao nhất.
- Kiểm tra số lượng cảnh báo và độ ổn định của Precision trên các khoảng thời gian/nhóm khác nhau.

Đây là ví dụ chính sách, không phải khuyến nghị 40% cho mọi ứng dụng. Ngưỡng cần được xác định bởi năng lực xử lý và chi phí thật.

### 7.2. Threshold 0,5 không phải mặc định tối ưu

Threshold 0,5 thường được dùng như ví dụ cho xác suất nhị phân, nhưng:

- Nếu prevalence thấp, threshold 0,5 có thể tạo Recall rất thấp.
- Nếu chi phí FN cao hơn FP nhiều, threshold tối ưu theo chi phí có thể thấp hơn 0,5.
- Nếu xác suất chưa calibration, giá trị 0,5 có thể không mang ý nghĩa xác suất thực.
- Nếu có giới hạn số cảnh báo, top-K hoặc threshold động có thể phù hợp hơn.

Threshold phải được chọn theo validation và kiểm tra lại trên test, không mặc định theo quy ước.

## 8. ROC-AUC/AP và calibration: hai câu hỏi khác nhau

Một mô hình có thể xếp hạng mẫu dương cao hơn mẫu âm tốt nhưng xác suất dự đoán không chính xác. ROC-AUC và AP chủ yếu đo **xếp hạng**; calibration đo **độ phù hợp giữa xác suất dự đoán và tần suất thực tế**.

Ví dụ, nếu trong nhóm các mẫu được dự đoán xác suất 0,8 chỉ có 50% là positive, mô hình đang quá tự tin ở nhóm đó. AUC có thể vẫn tốt nếu thứ tự score được giữ nguyên.

Các cách đánh giá calibration:

- **Reliability diagram/calibration curve:** chia xác suất thành bins và so xác suất trung bình với tỷ lệ positive thực tế.
- **Brier score:** sai số bình phương trung bình của xác suất nhị phân.
- **Log loss:** phạt dự đoán xác suất sai, đặc biệt khi mô hình rất tự tin nhưng sai.

Các phương pháp như Platt scaling hoặc isotonic regression có thể hiệu chỉnh score trên validation/calibration split độc lập. Hiệu chỉnh xác suất có thể thay đổi giá trị score nhưng nếu phép biến đổi đơn điệu nghiêm ngặt thì thứ tự không đổi và AUC thường giữ nguyên; isotonic có thể tạo nhiều score bằng nhau, nên metric xếp hạng có thể thay đổi nhẹ do ties.

**Calibration không giải quyết prevalence drift một cách tự động.** Nếu tỷ lệ positive thay đổi sau triển khai, Precision có thể thay đổi ngay cả khi TPR/FPR có điều kiện tương tự; cần theo dõi dữ liệu mới và cập nhật chính sách khi có nhãn đáng tin.

## 9. Thực hành scikit-learn: ROC-AUC, AP, PR curve và threshold

Đoạn mã sau giả định đã có:

- y_true: mảng nhãn nhị phân 0/1, lớp 1 là positive.
- y_score: score liên tục hoặc xác suất cho lớp positive, cùng thứ tự mẫu.

**Không truyền nhãn dự đoán 0/1 vào ROC-AUC/AP nếu mục tiêu là đánh giá khả năng xếp hạng**; dùng score liên tục từ predict_proba hoặc decision_function.

~~~python
import numpy as np
from sklearn.metrics import (
    average_precision_score,
    auc,
    confusion_matrix,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

# y_true: [0, 1, 0, ...], y_score: score cho lớp positive (1).
y_true = np.asarray(y_true, dtype=np.int64)
y_score = np.asarray(y_score, dtype=np.float64)

if y_true.ndim != 1 or y_score.ndim != 1:
    raise ValueError("y_true và y_score phải là mảng một chiều")
if len(y_true) != len(y_score):
    raise ValueError("Số nhãn và số score không khớp")
if not np.isfinite(y_score).all():
    raise ValueError("y_score chứa NaN hoặc Inf")
if set(np.unique(y_true)) - {0, 1}:
    raise ValueError("Ví dụ này yêu cầu nhãn nhị phân 0/1")
if len(np.unique(y_true)) != 2:
    raise ValueError("Tập đánh giá phải có cả positive và negative")

prevalence = float(np.mean(y_true == 1))
roc_auc = roc_auc_score(y_true, y_score)
ap = average_precision_score(y_true, y_score)

fpr, tpr, roc_thresholds = roc_curve(y_true, y_score)
precision, recall, pr_thresholds = precision_recall_curve(y_true, y_score)

# PR-AUC theo hình thang là một phép tính khác với AP.
pr_auc_trapezoid = auc(recall, precision)

print(f"Prevalence: {prevalence:.4%}")
print(f"ROC-AUC: {roc_auc:.4f}")
print(f"Average Precision: {ap:.4f}")
print(f"PR-AUC trapezoid: {pr_auc_trapezoid:.4f}")

# Chọn threshold trên validation: Recall cao nhất với Precision >= 0.40.
min_precision = 0.40
eligible = np.flatnonzero(precision[:-1] >= min_precision)

if len(eligible) == 0:
    raise RuntimeError("Không có threshold nào đạt Precision tối thiểu")

best_idx = eligible[np.argmax(recall[:-1][eligible])]
chosen_threshold = pr_thresholds[best_idx]

y_pred = (y_score >= chosen_threshold).astype(np.int64)
tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()

print("Chosen threshold:", float(chosen_threshold))
print("TP, FP, FN, TN:", int(tp), int(fp), int(fn), int(tn))
print("Precision:", precision_score(y_true, y_pred, zero_division=0))
print("Recall:", recall_score(y_true, y_pred, zero_division=0))
print("FPR:", fp / (fp + tn) if (fp + tn) else float("nan"))
~~~

**Cách đọc code:**

1. Prevalence được tính trực tiếp từ nhãn validation đang đánh giá.
2. roc_auc_score và average_precision_score dùng score liên tục.
3. precision_recall_curve trả precision và recall có thêm một điểm cuối không gắn với threshold; vì vậy dùng precision[:-1], recall[:-1] khi ghép với pr_thresholds.
4. Threshold được chọn bằng chính dữ liệu đưa vào đoạn code. Trong quy trình thật, đoạn chọn threshold phải chạy trên **validation**, rồi áp dụng threshold đã khóa vào test.
5. auc(recall, precision) là diện tích hình thang, có thể khác AP. Ghi rõ con số nào đang báo cáo.

### 9.1. Vẽ ROC và PR curve

~~~python
import matplotlib.pyplot as plt
from sklearn.metrics import PrecisionRecallDisplay, RocCurveDisplay

fig, axes = plt.subplots(1, 2, figsize=(11, 4))
RocCurveDisplay.from_predictions(y_true, y_score, ax=axes[0])
axes[0].plot([0, 1], [0, 1], linestyle="--", label="Random baseline")
axes[0].set_title(f"ROC curve (AUC={roc_auc:.3f})")
axes[0].legend()

PrecisionRecallDisplay.from_predictions(y_true, y_score, ax=axes[1])
axes[1].axhline(
    prevalence, linestyle="--", label=f"Prevalence={prevalence:.3f}"
)
axes[1].set_title(f"Precision–Recall (AP={ap:.3f})")
axes[1].legend()

fig.tight_layout()
plt.show()
~~~

Đường baseline PR được đặt ở prevalence của tập đang đánh giá. Khi so sánh các tập có prevalence khác nhau, cần ghi rõ vì baseline và Precision có thể thay đổi.

## 10. Tạo score đúng cách từ mô hình học sâu

Với mô hình nhị phân trong PyTorch trả về **một logit**:

~~~python
import torch

model.eval()
all_scores = []
all_labels = []

with torch.no_grad():
    for x, y in validation_loader:
        logits = model(x).reshape(-1)
        probabilities = torch.sigmoid(logits)
        all_scores.append(probabilities.cpu())
        all_labels.append(y.reshape(-1).cpu())

y_score = torch.cat(all_scores).numpy()
y_true = torch.cat(all_labels).numpy()
~~~

Với mô hình phân loại hai lớp trả về **hai logits**, xác suất lớp 1 có thể lấy bằng softmax ở chiều lớp:

\[
p(y=1\mid x)=\operatorname{softmax}(z)_1.
\]

Nếu dùng CrossEntropyLoss, forward thường trả logits; khi đánh giá cần lấy xác suất hoặc score của đúng lớp positive. Không lấy softmax trên một chiều batch nhầm.

### 10.1. Score có nhất thiết là xác suất?

Không. ROC-AUC và AP có thể nhận score quyết định liên tục; score càng cao biểu thị mô hình càng nghiêng về positive. Xác suất thường tiện cho threshold và calibration, nhưng decision_function cũng có thể dùng để xếp hạng.

Không được dùng:

- Nhãn dự đoán cứng 0/1 nếu muốn đánh giá đường cong đầy đủ.
- Score của lớp 0 trong khi nhãn positive là 1.
- Logit của lớp âm mà không đảo dấu/đổi quy ước.
- Score được tính trên train nếu mục tiêu là đánh giá khả năng tổng quát hóa.

## 11. Giới hạn của ROC-AUC và PR-AUC trên dữ liệu mất cân bằng

### 11.1. ROC-AUC không mô tả khối lượng false positive

ROC dùng tỷ lệ FPR, không phải số lượng FP tuyệt đối. Một FPR nhỏ vẫn có thể tạo rất nhiều cảnh báo nếu số mẫu âm lớn. Hãy chuyển FPR thành **số FP kỳ vọng**:

\[
FP\approx N_-(\operatorname{FPR}),
\]

với \(N_-\) là số mẫu âm trong quy mô vận hành. Báo FPR cùng số mẫu âm hoặc số ngày vận hành sẽ dễ diễn giải hơn.

### 11.2. AP/PR phụ thuộc prevalence

Precision chứa TP và FP, nên phụ thuộc tỷ lệ lớp dương. AP của hai tập có prevalence khác nhau không nên so trực tiếp mà không xem phân phối và mục tiêu đánh giá. Nếu môi trường triển khai có prevalence khác test, Precision dự kiến cũng có thể khác.

### 11.3. AP không đo calibration

AP cao không có nghĩa xác suất 0,9 là đúng 90%. Nếu quyết định cần xác suất đáng tin hoặc expected cost, phải kiểm tra calibration và có thể hiệu chỉnh bằng một tập riêng.

### 11.4. ROC-AUC/AP không đánh giá một threshold cụ thể

Hai mô hình có cùng AUC có thể có Precision/Recall rất khác tại threshold đã chọn; hai đường cong cũng có thể cắt nhau. Nếu có FPR tối đa hoặc Recall tối thiểu, hãy báo metric tại vùng vận hành liên quan thay vì chỉ AUC toàn miền.

### 11.5. Tập đánh giá có quá ít positive

Khi chỉ có rất ít mẫu dương, một vài mẫu thay đổi có thể làm Recall, Precision và AP biến động mạnh. Cần báo:

- Tổng số positive/negative.
- Prevalence.
- Số nhóm độc lập (người bệnh, người nói, thiết bị, ngày, đồ thị), không chỉ số dòng dữ liệu.
- Confidence interval hoặc phân bố qua các lần chia/seed phù hợp.

Một con số AP 0,9 trên 10 positive không có cùng độ chắc chắn với AP 0,9 trên 10.000 positive.

### 11.6. Dataset shift và label shift

Nếu tỷ lệ positive thay đổi (label/prevalence shift), Precision có thể thay đổi ngay cả khi TPR/FPR theo lớp gần như giữ nguyên. Nếu phân phối score trong từng lớp cũng thay đổi (covariate/concept shift), ROC và PR đều có thể suy giảm. Cần theo dõi metric trên dữ liệu triển khai đã có nhãn và xác định cơ chế cập nhật mô hình.

### 11.7. Đường cong có thể che giấu hiệu quả ở vùng không quan trọng

ROC-AUC tích phân toàn bộ FPR từ 0 đến 1. Trong ứng dụng mà FPR phải cực thấp, một mô hình có AUC cao nhờ phần FPR lớn nhưng kém ở vùng FPR cho phép vẫn không đáp ứng yêu cầu. Có thể báo **partial ROC-AUC** trong một vùng FPR được định nghĩa trước hoặc Recall tại FPR mục tiêu.

Tương tự, AP gộp nhiều mức Recall; nếu chỉ một vùng vận hành được sử dụng, cần báo Precision/Recall tại vùng đó.

## 12. Khoảng tin cậy và so sánh mô hình

Metric trên một tập test là một **ước lượng từ mẫu**, không phải giá trị chắc chắn của toàn bộ quần thể. Với dữ liệu mất cân bằng, sai số có thể lớn do số positive ít hoặc các mẫu phụ thuộc theo nhóm.

### 12.1. Bootstrap theo đơn vị độc lập

Một quy trình bootstrap:

1. Chọn lại mẫu có hoàn lại từ tập test, ưu tiên phân tầng theo nhãn để mỗi lần lấy có cả positive/negative nếu phù hợp với mục tiêu ước lượng.
2. Nếu các dòng dữ liệu phụ thuộc (nhiều ảnh của một bệnh nhân, nhiều đoạn audio của một bản ghi, nhiều cửa sổ của một chuỗi), lấy lại **group/đơn vị độc lập**, không lấy từng dòng như thể độc lập.
3. Tính ROC-AUC, AP và metric vận hành trên mỗi mẫu bootstrap.
4. Dùng các percentile thích hợp để lập confidence interval; ghi phương pháp, số lần lặp và đơn vị lấy mẫu.

DeLong là một phương pháp thường dùng để ước lượng phương sai và so sánh ROC-AUC trên cùng tập quan sát. Với AP, bootstrap thường tiện để ước lượng khoảng tin cậy; việc so sánh hai mô hình cần dùng **cùng các mẫu bootstrap** để giữ tính ghép cặp.

### 12.2. So sánh hai mô hình công bằng

- Cùng test set, cùng nhãn positive, cùng preprocessing và cùng cách tạo score.
- Threshold của từng mô hình được chọn độc lập trên validation theo **cùng một chính sách**.
- Báo ROC-AUC và AP cùng khoảng tin cậy; thêm Precision/Recall/FPR và confusion matrix tại threshold đã khóa.
- Nếu chênh lệch nhỏ, xem confidence interval và biến động qua seed; không kết luận chỉ từ chữ số thập phân thứ ba.
- Không thay đổi threshold sau khi xem test để làm đẹp kết quả.

### 12.3. Chia tập theo dữ liệu thực tế

| Miền dữ liệu | Đơn vị cần cân nhắc khi split | Nguy cơ nếu chia ngẫu nhiên từng dòng |
|---|---|---|
| **Ảnh** | Bệnh nhân, đối tượng, phiên chụp hoặc địa điểm. | Ảnh gần trùng của cùng người xuất hiện ở train và test. |
| **Âm thanh** | Người nói, bản ghi, thiết bị hoặc phiên thu. | Các đoạn cắt từ cùng file xuất hiện ở nhiều tập. |
| **Văn bản** | Người dùng, hội thoại, tài liệu gốc hoặc thời gian. | Các đoạn/câu trùng nguồn hoặc template rò rỉ giữa các tập. |
| **Chuỗi thời gian** | Mốc thời gian và đơn vị dự báo. | Cửa sổ chồng lấn khiến thông tin tương lai lọt vào train. |
| **Đồ thị** | Graph, node, edge và thiết lập transductive/inductive. | Cạnh hoặc đặc trưng từ test bị sử dụng ngoài protocol cho phép. |

Stratification giúp duy trì tỷ lệ lớp khi chia dữ liệu IID, nhưng **không thay thế group split hoặc time split** nếu dữ liệu phụ thuộc. Với tập dương cực hiếm, có thể cần thiết kế cross-validation có kiểm soát và bảo đảm mỗi fold có đủ positive để tính metric.

## 13. Đa lớp, đa nhãn và cách average

ROC-AUC và AP vốn được định nghĩa dễ nhất cho phân loại nhị phân. Với nhiều lớp hoặc đa nhãn, cần nói rõ cách chuyển thành bài toán nhị phân và cách tổng hợp.

### 13.1. One-vs-rest

Với \(K\) lớp loại trừ nhau, đánh giá từng lớp \(k\) theo kiểu:

- Positive: mẫu thuộc lớp \(k\).
- Negative: mẫu thuộc mọi lớp còn lại.
- Score: xác suất hoặc logit tương ứng lớp \(k\).

Sau đó tính ROC-AUC/AP từng lớp rồi tổng hợp.

### 13.2. Macro, micro và weighted average

| Cách average | Cách tổng hợp | Ý nghĩa trong dữ liệu mất cân bằng |
|---|---|---|
| **Macro** | Tính metric từng lớp rồi lấy trung bình đều. | Mỗi lớp có trọng số ngang nhau, làm nổi bật lớp hiếm. |
| **Weighted** | Trung bình theo support/số mẫu của từng lớp. | Lớp nhiều mẫu chi phối hơn; có thể che hiệu năng lớp hiếm. |
| **Micro** | Gộp TP/FP/FN qua các lớp rồi tính metric. | Phản ánh tổng quyết định, lớp nhiều mẫu có ảnh hưởng lớn. |

Với đa nhãn, micro-AP và macro-AP trả lời các câu hỏi khác nhau. Với one-vs-rest, lớp positive hiếm có thể có baseline PR thấp hơn rất nhiều lớp phổ biến. Báo metric theo từng lớp cùng support/prevalence trước khi chỉ đưa một giá trị tổng hợp.

Trong scikit-learn, roc_auc_score có các tùy chọn multi_class và average cho một số dạng đầu vào đa lớp; average_precision_score cũng hỗ trợ average theo cấu hình. Hãy kiểm tra shape, thứ tự cột score và quy ước nhãn của API đang dùng; không áp dụng code nhị phân ở mục 9 nguyên xi cho mọi bài đa lớp.

## 14. Quy trình báo cáo kết quả cho lớp dương hiếm

Một báo cáo có thể theo mẫu:

| Thành phần | Thông tin cần ghi |
|---|---|
| Tập đánh giá | Số mẫu, số positive, số negative, prevalence, đơn vị độc lập. |
| Cách chia | Random/stratified/group/time/graph split; thời gian và quy tắc split. |
| Score | Xác suất hay decision score; lớp positive; cách tạo score. |
| Ranking metrics | ROC-AUC, AP; nếu báo PR-AUC hình thang phải ghi riêng. |
| Vận hành | Threshold đã chọn trên validation; TP/FP/FN/TN; Precision/Recall/FPR/Specificity/F1. |
| Khối lượng | Số cảnh báo mỗi 1.000 hoặc 10.000 mẫu, FP/ngày, số ca cần xử lý. |
| Calibration | Brier/log loss/reliability diagram nếu quyết định cần xác suất. |
| Bất định | Confidence interval, bootstrap unit, số seed hoặc fold. |
| Triển khai | Prevalence mục tiêu, domain, latency, throughput và drift monitoring. |

### 14.1. Ví dụ đoạn báo cáo có cấu trúc

> Trên tập test độc lập gồm \(N\) mẫu, có \(N_+\) positive và prevalence \(\pi\), mô hình đạt ROC-AUC = … và AP = …. Threshold được chọn trước trên validation theo ràng buộc Precision tối thiểu …, cho TP = …, FP = …, FN = …, TN = …. Tại threshold đó, Precision = …, Recall = …, FPR = … và hệ thống tạo khoảng … cảnh báo trên … mẫu. Khoảng tin cậy được ước lượng bằng …, lấy mẫu lại theo đơn vị …. Các con số này cần được bổ sung từ thí nghiệm thực, không điền bằng giả định.

## 15. Bài tập tự kiểm tra

### Bài 1 — Accuracy trên dữ liệu mất cân bằng

Một tập có 20.000 mẫu, trong đó 200 mẫu positive. Mô hình luôn dự đoán negative.

1. Tính prevalence và accuracy.
2. Tính Recall của lớp positive.
3. Giải thích vì sao Accuracy không thể là metric duy nhất.

### Bài 2 — Tính ROC và PR tại một threshold

Tập test có 100 positive và 9.900 negative. Ở threshold \(t\), mô hình có TP = 90, FN = 10, FP = 495, TN = 9.405.

1. Tính Recall/TPR, FPR và Specificity.
2. Tính Precision.
3. Tính số false positive trên 10.000 mẫu.
4. Giải thích vì sao FPR 5% vẫn tạo 495 cảnh báo sai.

### Bài 3 — Ảnh hưởng của prevalence

Giữ TPR = 0,90 và FPR = 0,05.

1. Tính Precision khi prevalence \(\pi=1\%\).
2. Tính Precision khi prevalence \(\pi=0,1\%\).
3. Vì sao ROC operating point có thể giữ nguyên nhưng Precision thay đổi?

### Bài 4 — Chọn threshold theo ràng buộc

Trên validation, có ba threshold:

| Threshold | Precision | Recall |
|---:|---:|---:|
| 0,80 | 0,90 | 0,40 |
| 0,50 | 0,60 | 0,75 |
| 0,20 | 0,30 | 0,95 |

Nếu yêu cầu Precision tối thiểu 0,50 và muốn Recall cao nhất, threshold nào được chọn? Vì sao không chọn threshold 0,20?

### Bài 5 — Phân biệt AP và PR-AUC

1. Giải thích vì sao AP và diện tích hình thang dưới PR curve có thể khác nhau.
2. Trong báo cáo, bạn cần ghi thông tin gì để người đọc biết chỉ số đang dùng?
3. AP có phải Precision tại threshold 0,5 không?

### Bài 6 — ROC-AUC cao nhưng triển khai thất bại

Một mô hình phát hiện gian lận có ROC-AUC = 0,97, nhưng tại threshold triển khai Precision chỉ 2%. Nêu ít nhất bốn khả năng hoặc thông tin cần kiểm tra, bao gồm prevalence, FPR, threshold và domain shift. Đề xuất metric vận hành bổ sung.

### Bài 7 — Thiết kế đánh giá cho âm thanh hiếm

Một hệ thống phát hiện âm thanh bất thường có 1% đoạn positive. Mỗi bản ghi dài được cắt thành nhiều đoạn chồng lấn và cùng người nói có nhiều bản ghi.

1. Đề xuất đơn vị chia train/validation/test để tránh leakage.
2. Chọn metric ranking và metric tại threshold.
3. Nêu cách chọn threshold nếu chuyên gia chỉ xử lý được tối đa 50 cảnh báo/ngày.
4. Nêu cách ước lượng khoảng tin cậy mà không coi các đoạn cùng bản ghi là độc lập.

### Bài 8 — Code scikit-learn

Chạy đoạn mã ở mục 9 với score validation/test của một mô hình nhị phân:

1. Ghi prevalence, ROC-AUC, AP và PR-AUC hình thang.
2. Chọn threshold trên validation theo Precision tối thiểu 0,40.
3. Áp threshold đã khóa vào test và lập confusion matrix.
4. So sánh với threshold 0,5; giải thích vì sao kết quả khác nhau.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Prevalence \(=200/20000=1\%\). Accuracy \(=19800/20000=99\%\). Recall \(=0/200=0\). Mô hình bỏ sót toàn bộ positive, nên cần Recall/Precision/AP cùng confusion matrix.

**Bài 2.** TPR \(=90/100=0,90\); FPR \(=495/9900=0,05\); Specificity \(=0,95\). Precision \(=90/(90+495)\approx0,1538\). Có 495 FP trên 10.000 mẫu. Vì mẫu âm chiếm 99% nên 5% của 9.900 vẫn là 495.

**Bài 3.** Với prevalence 1%, Precision \(\approx0,1538\). Với 0,1%, Precision \(=0,0009/(0,0009+0,04995)\approx0,0177\). ROC point dùng TPR/FPR có điều kiện theo lớp, còn Precision phụ thuộc tỷ lệ positive và negative.

**Bài 4.** Chọn threshold **0,50**: Precision 0,60 đạt ràng buộc và Recall 0,75 cao nhất trong các lựa chọn hợp lệ. Threshold 0,20 có Recall 0,95 nhưng Precision 0,30 thấp hơn mức tối thiểu.

**Bài 5.** AP cộng trọng số Precision theo mức tăng Recall mà không nội suy tuyến tính; trapezoid nối các điểm bằng đoạn thẳng nên có thể cho diện tích khác. Báo rõ average_precision_score hay auc(recall, precision), thư viện/phiên bản và cách average. AP tổng hợp nhiều threshold, không phải Precision tại 0,5.

**Bài 6.** Kiểm tra prevalence thực tế và test có đại diện không; FPR ở threshold triển khai; threshold có được chọn trên validation không; số mẫu âm rất lớn; score calibration; label/domain shift; nhãn positive và hướng score. Bổ sung AP, Precision/Recall/FPR tại threshold, FP/ngày, Precision@K và calibration nếu cần xác suất.

**Bài 7.** Chia theo bản ghi hoặc người nói/nhóm triển khai phù hợp, không chia ngẫu nhiên từng đoạn chồng lấn. Ranking: ROC-AUC và AP; vận hành: Precision, Recall, FPR, FP/ngày. Chọn threshold hoặc top-50/ngày trên validation theo năng lực xử lý. Bootstrap theo bản ghi/người nói, không bootstrap từng đoạn như quan sát độc lập.

**Bài 8.** Không có số liệu đầu vào cố định trong bài; phải chạy trên score thực. Threshold được chọn trên validation, sau đó áp nguyên trạng vào test. So sánh với 0,5 bằng confusion matrix và metric vận hành; không chọn lại threshold dựa trên test.

</details>

## 16. Checklist trước khi báo cáo ROC-AUC và PR-AUC

- [ ] Đã xác định rõ lớp positive và chiều score; score càng cao phải biểu thị positive hơn.
- [ ] Tập đánh giá có cả hai lớp; đã ghi số positive, negative và prevalence.
- [ ] Dùng score liên tục để tính ROC-AUC/AP, không chỉ dùng nhãn dự đoán cứng.
- [ ] Ghi rõ AP hay PR-AUC hình thang; không gọi hai chỉ số bằng một tên mà không nêu cách tính.
- [ ] Đã xem Precision–Recall curve cùng ROC curve, baseline prevalence và vùng threshold vận hành.
- [ ] Đã chọn threshold trên validation theo ràng buộc/chi phí; không tối ưu threshold trên test.
- [ ] Báo confusion matrix, Precision, Recall, FPR, Specificity và số FP theo quy mô triển khai.
- [ ] Nếu xác suất được dùng để ra quyết định, đã kiểm tra calibration.
- [ ] Split phản ánh đơn vị độc lập: bệnh nhân, bản ghi, người nói, thời gian hoặc graph.
- [ ] Đã xem confidence interval/biến động khi positive ít hoặc mẫu có tương quan.
- [ ] Đã đánh giá khả năng prevalence/domain shift và kế hoạch giám sát sau triển khai.

**Kết luận:** ROC-AUC hữu ích để đo khả năng xếp hạng positive so với negative trên nhiều threshold, nhưng không cho biết trực tiếp Precision hoặc số cảnh báo sai khi positive hiếm. PR curve và AP làm rõ sự đánh đổi Precision–Recall, song phụ thuộc prevalence và không đo calibration. Một báo cáo có trách nhiệm cần kết hợp **prevalence, ROC-AUC, AP (hoặc PR-AUC được định nghĩa rõ), threshold đã chọn trên validation, confusion matrix, chi phí vận hành và độ bất định**. Chỉ khi đó mới có thể quyết định mô hình có thực sự phù hợp với ảnh, âm thanh, văn bản, chuỗi thời gian hay đồ thị trong môi trường sử dụng hay không.
