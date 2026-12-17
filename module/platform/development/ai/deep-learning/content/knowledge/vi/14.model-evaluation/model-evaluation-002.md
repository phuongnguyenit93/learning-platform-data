# Accuracy, precision, recall, F1 và confusion matrix

Một mô hình phân loại có thể đạt **accuracy 99%** nhưng bỏ sót toàn bộ sự kiện nguy hiểm nếu lớp đó rất hiếm. Một mô hình khác có recall cao nhưng tạo quá nhiều cảnh báo nhầm khiến đội vận hành không thể xử lý. Vì vậy, đánh giá mô hình không dừng ở một con số duy nhất: cần hiểu **confusion matrix**, cách tính **accuracy, precision, recall, F1**, và mối quan hệ giữa các chỉ số với ngưỡng quyết định, tỷ lệ lớp và mục tiêu sử dụng.

Bài học thuộc chương **Đánh giá mô hình** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua thực nghiệm. Các metric trong bài áp dụng cho phân loại nhị phân và mở rộng sang đa lớp, đa nhãn; khi dùng với detection, segmentation, âm thanh theo thời gian hoặc đồ thị, cần xác định đúng **đơn vị đánh giá** trước khi đếm TP, FP, FN và TN.

Sau bài này, người học có thể:

1. Đọc confusion matrix và xác định TP, FP, FN, TN theo đúng quy ước.
2. Tính và diễn giải accuracy, precision, recall, specificity và F1.
3. Giải thích đánh đổi precision–recall khi thay đổi threshold.
4. Phân biệt micro, macro và weighted averaging trong bài toán đa lớp/đa nhãn.
5. Chọn metric theo tỷ lệ lớp, chi phí sai lầm, năng lực hành động và loại dữ liệu.
6. Tính metric bằng tay và sử dụng `scikit-learn` để kiểm tra kết quả.

## 1. Từ dự đoán đến bốn loại kết quả

Trong phân loại nhị phân, quy ước:

- **Positive (dương, \(y=1\))**: sự kiện cần phát hiện, ví dụ giao dịch gian lận, ảnh có lỗi, cuộc gọi cần chuyển cấp.
- **Negative (âm, \(y=0\))**: trường hợp không có sự kiện đó.

So sánh nhãn thật với nhãn dự đoán sẽ có bốn trường hợp:

| Kết quả | Nhãn thật | Dự đoán | Ý nghĩa |
|---|---:|---:|---|
| **True Positive (TP)** | 1 | 1 | Phát hiện đúng một trường hợp dương |
| **False Positive (FP)** | 0 | 1 | Báo động nhầm: mô hình nói dương nhưng thực tế âm |
| **False Negative (FN)** | 1 | 0 | Bỏ sót: thực tế dương nhưng mô hình nói âm |
| **True Negative (TN)** | 0 | 0 | Nhận diện đúng trường hợp âm |

Tên gọi “false positive” và “false negative” dễ nhầm nếu chỉ nhìn chữ positive/negative. Hãy luôn đặt câu hỏi **mô hình dự đoán gì và nhãn thật là gì**.

~~~mermaid
flowchart TD
    A["Một ví dụ được đánh giá"] --> B{"Nhãn thật là gì?"}
    B -->|Positive| C{"Mô hình dự đoán?"}
    B -->|Negative| D{"Mô hình dự đoán?"}
    C -->|Positive| TP["TP: phát hiện đúng"]
    C -->|Negative| FN["FN: bỏ sót"]
    D -->|Positive| FP["FP: báo động nhầm"]
    D -->|Negative| TN["TN: nhận diện âm đúng"]
~~~

## 2. Confusion matrix là gì?

**Confusion matrix (ma trận nhầm lẫn)** đếm số ví dụ theo nhãn thật và nhãn dự đoán. Với phân loại nhị phân, ta dùng quy ước **hàng là nhãn thật, cột là nhãn dự đoán**:

|  | Dự đoán dương | Dự đoán âm |
|---|---:|---:|
| **Thực tế dương** | TP | FN |
| **Thực tế âm** | FP | TN |

Tổng số mẫu:

\[
N=TP+FP+FN+TN.
\]

Các tổng theo hàng/cột cho biết:

- **Actual positives** = \(TP+FN\): tổng số ví dụ dương thật.
- **Actual negatives** = \(FP+TN\): tổng số ví dụ âm thật.
- **Predicted positives** = \(TP+FP\): tổng số dự đoán dương.
- **Predicted negatives** = \(FN+TN\): tổng số dự đoán âm.

Confusion matrix là nền tảng để tính các metric dựa trên một **ngưỡng quyết định cụ thể**. Nó cũng giúp phát hiện mô hình thiên về một lớp hoặc nhóm lỗi nào chiếm nhiều nhất.

### Vì sao phải ghi rõ thứ tự hàng và cột?

Một số thư viện hoặc báo cáo hiển thị ma trận theo thứ tự nhãn khác nhau. Nếu đảo hàng và cột, vị trí TP/TN có thể không còn như cách đọc quen thuộc. Với đa lớp, cần ghi rõ **danh sách labels và thứ tự labels** tương ứng với các hàng/cột.

## 3. Ví dụ xuyên suốt: phát hiện giao dịch rủi ro

Giả sử một hệ thống chấm điểm **1.000 giao dịch**. Trong dữ liệu đánh giá có:

- 100 giao dịch thực sự rủi ro (positive).
- 900 giao dịch bình thường (negative).
- Tại ngưỡng đang xét, mô hình dự đoán đúng 72 giao dịch rủi ro, bỏ sót 28; đồng thời báo nhầm 45 giao dịch bình thường.

Ta có:

|  | Dự đoán rủi ro | Dự đoán bình thường | Tổng thực tế |
|---|---:|---:|---:|
| **Thực tế rủi ro** | TP = 72 | FN = 28 | 100 |
| **Thực tế bình thường** | FP = 45 | TN = 855 | 900 |
| **Tổng dự đoán** | 117 | 883 | 1.000 |

Kiểm tra tổng: \(72+28+45+855=1.000\). Từ cùng một ma trận, ta có thể tính nhiều metric khác nhau. **Mọi số trong ví dụ là giả định minh họa**, không phải kết quả của hệ thống thực tế.

## 4. Accuracy: tỷ lệ dự đoán đúng trên toàn bộ mẫu

Accuracy (độ chính xác tổng thể) là tỷ lệ dự đoán đúng:

\[
\operatorname{Accuracy}
=\frac{TP+TN}{TP+FP+FN+TN}.
\]

Với ví dụ giao dịch:

\[
\operatorname{Accuracy}
=\frac{72+855}{1000}
=92.7\%.
\]

**Diễn giải:** mô hình phân loại đúng 927 trong 1.000 giao dịch tại ngưỡng đang xét.

### Khi nào accuracy hữu ích?

- Khi các lớp không quá mất cân bằng.
- Khi chi phí sai lầm giữa các lớp tương đối tương đương.
- Khi cần một chỉ số tổng quan dễ hiểu và luôn xem cùng confusion matrix.

### Khi nào accuracy gây hiểu lầm?

Nếu dữ liệu có 99% giao dịch bình thường và 1% rủi ro, mô hình luôn dự đoán “bình thường” vẫn có accuracy 99% nhưng **recall lớp rủi ro bằng 0**. Vì vậy accuracy không cho biết mô hình có phát hiện được lớp mà ta quan tâm hay không.

Accuracy cũng phụ thuộc vào tỷ lệ lớp trong tập đánh giá. Nếu test được cân bằng nhân tạo trong khi môi trường thực chỉ có 1% dương, accuracy trên test cân bằng không phản ánh tỷ lệ đúng tổng thể khi triển khai.

## 5. Precision: trong các dự đoán dương, bao nhiêu là đúng?

Precision (độ chính xác dương tính) trả lời: **mỗi khi mô hình phát cảnh báo dương, xác suất/cơ cấu các cảnh báo đó đúng đến đâu?**

\[
\operatorname{Precision}
=\frac{TP}{TP+FP}.
\]

Trong ví dụ:

\[
\operatorname{Precision}
=\frac{72}{72+45}
=\frac{72}{117}
\approx61.54\%.
\]

**Diễn giải:** trong 117 giao dịch bị cảnh báo, khoảng 61.54% thực sự rủi ro; khoảng 38.46% là báo động nhầm.

Precision quan trọng khi:

- Mỗi cảnh báo cần nhân viên kiểm tra thủ công.
- Báo động nhầm làm gián đoạn quy trình hoặc gây chi phí lớn.
- Một sản phẩm không thể xử lý quá nhiều cảnh báo trong một giờ/ngày.

Precision cao không đảm bảo mô hình tìm được nhiều ca dương. Mô hình chỉ cảnh báo 2 giao dịch và cả 2 đều đúng có precision 100%, nhưng có thể bỏ sót gần như mọi trường hợp nguy hiểm.

**Trường hợp không có dự đoán dương:** \(TP+FP=0\), precision không xác định theo công thức. Thư viện thường cho phép chọn quy tắc như trả 0 hoặc cảnh báo; báo cáo cần ghi cách xử lý.

## 6. Recall: trong các trường hợp dương thật, phát hiện được bao nhiêu?

Recall (độ bao phủ, true positive rate/sensitivity) trả lời: **trong tất cả trường hợp dương thực tế, mô hình tìm ra được bao nhiêu?**

\[
\operatorname{Recall}
=\frac{TP}{TP+FN}.
\]

Trong ví dụ:

\[
\operatorname{Recall}
=\frac{72}{72+28}
=72\%.
\]

**Diễn giải:** mô hình tìm được 72 trong 100 giao dịch rủi ro; bỏ sót 28 giao dịch.

Recall quan trọng khi:

- Bỏ sót sự kiện có thể gây hậu quả lớn.
- Cần sàng lọc ca bệnh, lỗi thiết bị, nội dung nguy hiểm hoặc gian lận.
- Hệ thống là bước đầu của quy trình, sau đó có người kiểm tra để loại cảnh báo nhầm.

Recall cao không có nghĩa mô hình đáng tin ở mọi quyết định: nếu dự đoán tất cả đều dương, recall có thể đạt 100% nhưng precision rất thấp.

**Trường hợp không có dương tính thật:** \(TP+FN=0\), recall không xác định trên tập đó. Không nên kết luận mô hình có recall tốt chỉ vì tập test không chứa ví dụ dương.

## 7. Specificity, false positive rate và negative predictive value

Ba chỉ số bổ sung giúp hiểu cách mô hình xử lý lớp âm:

**Specificity (độ đặc hiệu, true negative rate):**

\[
\operatorname{Specificity}
=\frac{TN}{TN+FP}.
\]

Trong ví dụ:

\[
\operatorname{Specificity}
=\frac{855}{855+45}
=95\%.
\]

**False Positive Rate (FPR):**

\[
\operatorname{FPR}
=\frac{FP}{FP+TN}
=1-\operatorname{Specificity}
=5\%.
\]

**Negative Predictive Value (NPV):**

\[
\operatorname{NPV}
=\frac{TN}{TN+FN}
=\frac{855}{855+28}
\approx96.83\%.
\]

Phân biệt:

- Specificity: trong **tất cả mẫu âm thật**, tỷ lệ được dự đoán âm.
- NPV: trong **tất cả mẫu được dự đoán âm**, tỷ lệ thực sự âm.

Specificity/FPR chủ yếu phản ánh khả năng loại bỏ lớp âm theo nhãn thật; NPV còn phụ thuộc prevalence (tỷ lệ dương) của tập đánh giá. Trong sàng lọc, cả hai có thể hữu ích tùy quyết định.

## 8. F1-score: cân bằng precision và recall

F1 là trung bình điều hòa (harmonic mean) của precision và recall:

\[
F_1=2\cdot
\frac{\operatorname{Precision}\cdot\operatorname{Recall}}
{\operatorname{Precision}+\operatorname{Recall}}.
\]

Thay ví dụ:

\[
F_1=2\cdot\frac{0.6154\times0.72}{0.6154+0.72}
\approx0.664.
\]

Cũng có thể tính trực tiếp từ confusion matrix:

\[
F_1=\frac{2TP}{2TP+FP+FN}
=\frac{144}{144+45+28}
=\frac{144}{217}
\approx66.36\%.
\]

F1 không tính TN trực tiếp. Do đó, nó tập trung vào chất lượng lớp dương và có thể hữu ích khi cần cân bằng precision/recall.

### F1 có giới hạn gì?

- Không phản ánh trực tiếp chi phí tiền tệ hoặc mức độ nghiêm trọng của từng loại lỗi.
- Không dùng TN trong công thức nên không mô tả đầy đủ chất lượng lớp âm.
- Không tự chọn được threshold tối ưu; F1 thay đổi theo threshold.
- F1 cao trên tập cân bằng không nhất thiết dẫn đến precision tương tự ở môi trường có prevalence thấp.
- Một F1 duy nhất có thể che khuất việc precision và recall chênh lệch lớn.

Khi bỏ sót nguy hiểm hơn báo động nhầm, có thể dùng \(F_\beta\) với \(\beta>1\) để ưu tiên recall. Khi cảnh báo nhầm rất tốn kém, \(\beta<1\) đặt trọng số tương đối lớn hơn cho precision.

\[
F_\beta=(1+\beta^2)
\frac{P\,R}{\beta^2P+R},
\]

trong đó \(P\) là precision và \(R\) là recall. \(F_1\) là trường hợp \(\beta=1\).

## 9. Ngưỡng quyết định làm thay đổi confusion matrix

Mạng phân loại thường trả về **logit** \(z\), sau đó chuyển thành điểm xác suất:

\[
p=\sigma(z)=\frac{1}{1+e^{-z}}.
\]

Để tạo nhãn dự đoán nhị phân, chọn ngưỡng \(\tau\):

\[
\hat y=
\begin{cases}
1,&p\ge\tau,\\
0,&p<\tau.
\end{cases}
\]

Ngưỡng \(\tau=0.5\) thường là mặc định tiện lợi, **không phải ngưỡng tối ưu cho mọi bài toán**. Khi thay đổi threshold, các dự đoán dương/âm thay đổi, do đó TP, FP, FN, TN và các metric cũng thay đổi.

Xu hướng thường gặp:

- **Tăng threshold:** mô hình khó phát cảnh báo dương hơn; số dự đoán dương thường giảm, recall không tăng và thường giảm. Precision có xu hướng tăng trong nhiều trường hợp nhưng **không được bảo đảm tăng đơn điệu** trên mọi tập điểm số.
- **Giảm threshold:** nhiều ví dụ được gán dương hơn; recall thường tăng, đồng thời có thể tăng FP và giảm precision.

~~~mermaid
flowchart LR
    S["Logits / scores"] --> P["Xác suất hoặc điểm"]
    P --> T["Chọn threshold τ"]
    T --> C["Nhãn dự đoán"]
    C --> M["Confusion matrix"]
    M --> R["Precision / Recall / F1"]
    R --> V["Chọn chính sách trên validation"]
~~~

### Chọn threshold theo mục tiêu vận hành

Không nên chỉ chọn threshold để tối đa F1 nếu mục tiêu thật là giới hạn số cảnh báo mỗi ngày. Ví dụ:

- Đội điều tra chỉ xử lý tối đa 50 giao dịch/ngày: xếp hạng điểm rủi ro và chọn **top 50** có thể sát năng lực hơn threshold cố định.
- Sàng lọc bệnh cần hạn chế bỏ sót: đặt mục tiêu recall tối thiểu, rồi xem precision và số ca chuyển khám tương ứng.
- Kiểm duyệt nội dung có chi phí báo nhầm cao: đặt mục tiêu precision hoặc giới hạn FP, rồi đánh giá recall đạt được.

Threshold/top-K và tiêu chí chọn phải được xác định trên **validation**. Sau khi chốt, dùng đúng chính sách ấy để đánh giá test độc lập. Nếu liên tục xem test rồi đổi threshold, test đã trở thành dữ liệu điều chỉnh.

## 10. Tỷ lệ lớp ảnh hưởng precision như thế nào?

**Prevalence** là tỷ lệ lớp dương trong quần thể:

\[
\pi=P(y=1)=\frac{TP+FN}{N}.
\]

Precision phụ thuộc cả khả năng phân biệt của mô hình và prevalence. Với sensitivity \(TPR\) và false positive rate \(FPR\):

\[
\operatorname{Precision}
=\frac{TPR\cdot\pi}
{TPR\cdot\pi+FPR\cdot(1-\pi)}.
\]

Giả sử mô hình có sensitivity 90% và FPR 5%:

- Nếu prevalence là 10%, precision kỳ vọng:

\[
\frac{0.90\times0.10}
{0.90\times0.10+0.05\times0.90}
=66.67\%.
\]

- Nếu prevalence chỉ là 1%, precision kỳ vọng:

\[
\frac{0.90\times0.01}
{0.90\times0.01+0.05\times0.99}
\approx15.38\%.
\]

Khả năng phân biệt theo TPR/FPR được giả định không đổi, nhưng precision giảm mạnh khi sự kiện hiếm hơn. Điều này giải thích vì sao một mô hình có kết quả tốt trên test cân bằng có thể tạo nhiều cảnh báo nhầm khi triển khai trên dữ liệu tự nhiên có tỷ lệ dương thấp.

**Accuracy** cũng thay đổi theo prevalence. Vì vậy, báo cáo cần ghi **số lượng dương/âm và tỷ lệ lớp** trong từng split, đặc biệt khi dữ liệu được lấy mẫu có chủ đích hoặc cân bằng nhân tạo.

## 11. Đường ROC, đường Precision–Recall và AUC

Một confusion matrix chỉ mô tả **một threshold**. Để xem chất lượng xếp hạng qua nhiều threshold, có thể dùng các đường cong:

### 11.1. ROC curve

ROC biểu diễn:

- Trục \(x\): False Positive Rate \(=FP/(FP+TN)\).
- Trục \(y\): True Positive Rate \(=TP/(TP+FN)=Recall\).

**ROC-AUC** đo khả năng xếp hạng một ví dụ dương cao hơn một ví dụ âm trên nhiều threshold. Giá trị gần 1 thể hiện khả năng phân biệt tốt; gần 0.5 tương đương thứ tự ngẫu nhiên trong trường hợp nhị phân.

ROC-AUC có ích để so sánh ranking tổng thể, nhưng khi lớp dương rất hiếm, FPR nhỏ vẫn có thể tương ứng với số FP lớn vì số âm rất nhiều. Do đó, ROC-AUC cao không tự bảo đảm precision tại công suất xử lý thực tế.

### 11.2. Precision–Recall curve

PR curve biểu diễn precision theo recall khi threshold thay đổi. Nó thường hữu ích khi **lớp dương hiếm** và ta quan tâm trực tiếp tới chất lượng cảnh báo dương.

**Average Precision (AP)** là một cách tóm tắt PR curve phổ biến. Tuy nhiên, AP và diện tích PR-AUC tính bằng nội suy hình thang không nhất thiết giống nhau. Khi báo cáo, cần ghi rõ thư viện và quy tắc tính.

### 11.3. AUC không chọn thay threshold

ROC-AUC hoặc AP tổng thể không nói trực tiếp mô hình sẽ đạt precision/recall nào tại threshold hoặc top-K đang dùng. Hai mô hình có AUC tương tự có thể khác đáng kể tại vùng recall mà sản phẩm quan tâm. Cần xem **đường cong**, **confusion matrix tại chính sách đã chọn** và metric theo năng lực hành động.

## 12. Đa lớp: tính metric từng lớp và cách averaging

Với \(C\) lớp loại trừ nhau, confusion matrix có kích thước \(C\times C\). Mỗi hàng là lớp thật, mỗi cột là lớp dự đoán. Các phần tử trên đường chéo là dự đoán đúng; ngoài đường chéo là các nhầm lẫn giữa cặp lớp.

Ví dụ ba lớp phân loại ticket:

- 0: thông thường.
- 1: cần ưu tiên.
- 2: khẩn cấp.

Ma trận giả định:

| Thực tế \ Dự đoán | 0: Thường | 1: Ưu tiên | 2: Khẩn cấp | Tổng |
|---|---:|---:|---:|---:|
| **0: Thường** | 50 | 2 | 3 | 55 |
| **1: Ưu tiên** | 4 | 35 | 6 | 45 |
| **2: Khẩn cấp** | 1 | 5 | 24 | 30 |
| **Tổng** | 55 | 42 | 33 | 130 |

Accuracy:

\[
\operatorname{Accuracy}=\frac{50+35+24}{130}
=\frac{109}{130}\approx83.85\%.
\]

Với từng lớp, có thể tính precision/recall/F1 theo cách **one-vs-rest**: coi lớp đang xét là positive, tất cả lớp còn lại là negative.

| Lớp | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| 0: Thường | 50 | 5 | 5 | 90.91% | 90.91% | 90.91% |
| 1: Ưu tiên | 35 | 7 | 10 | 83.33% | 77.78% | 80.46% |
| 2: Khẩn cấp | 24 | 9 | 6 | 72.73% | 80.00% | 76.19% |

Nhìn vào đây, lớp khẩn cấp có precision thấp nhất: nhiều ticket khác bị nhầm thành khẩn cấp. Lớp ưu tiên có recall thấp hơn: một số ticket ưu tiên bị xếp sang nhóm khác.

### 12.1. Macro average

**Macro** tính metric riêng từng lớp rồi lấy trung bình không trọng số:

\[
F_{1,\mathrm{macro}}=\frac1C\sum_{c=1}^{C}F_{1,c}.
\]

Với ví dụ:

\[
F_{1,\mathrm{macro}}
=\frac{0.9091+0.8046+0.7619}{3}
\approx82.52\%.
\]

Macro xem mỗi lớp có **trọng lượng như nhau**, do đó phản ánh tốt hơn chất lượng trên lớp ít mẫu. Nhưng nó có thể dao động mạnh nếu một lớp chỉ có rất ít ví dụ.

### 12.2. Weighted average

**Weighted** lấy trung bình theo support (số mẫu thật của mỗi lớp):

\[
F_{1,\mathrm{weighted}}
=\frac{\sum_{c=1}^{C}n_cF_{1,c}}
{\sum_{c=1}^{C}n_c}.
\]

Với support 55, 45, 30:

\[
F_{1,\mathrm{weighted}}
\approx\frac{55(0.9091)+45(0.8046)+30(0.7619)}{130}
\approx83.90\%.
\]

Weighted phản ánh phân bố mẫu thật của tập đánh giá; lớp phổ biến đóng góp nhiều hơn. Nó có thể che khuất chất lượng thấp ở lớp hiếm.

### 12.3. Micro average

**Micro** cộng TP, FP, FN của mọi lớp trước rồi mới tính metric:

\[
P_{\mathrm{micro}}=\frac{\sum_c TP_c}{\sum_c TP_c+\sum_c FP_c},
\quad
R_{\mathrm{micro}}=\frac{\sum_c TP_c}{\sum_c TP_c+\sum_c FN_c}.
\]

Với phân loại đa lớp **single-label** (mỗi mẫu đúng một lớp), micro precision, micro recall và micro F1 bằng accuracy. Trong ví dụ, micro F1 \(=109/130\approx83.85\%\).

### Chọn averaging nào?

| Averaging | Khi nào hữu ích | Giới hạn |
|---|---|---|
| **Micro** | Quan tâm tổng số dự đoán đúng/sai trên mọi lớp | Lớp phổ biến thường chi phối |
| **Macro** | Muốn mỗi lớp có tiếng nói ngang nhau | Nhạy với lớp rất ít mẫu |
| **Weighted** | Muốn phản ánh support thực tế | Có thể che khuất lớp hiếm |
| **Per-class** | Muốn biết lớp nào được/mất chất lượng | Cần trình bày nhiều chỉ số hơn |

Không chọn macro chỉ vì nó “công bằng” hoặc weighted chỉ vì nó “thực tế”. Cần đặt câu hỏi lớp nào quan trọng, mỗi lớp có chi phí sai lầm ra sao và người dùng cần quyết định gì.

## 13. Đa nhãn: mỗi nhãn có một bài toán nhị phân riêng

Trong **multi-label classification**, một ví dụ có thể đồng thời thuộc nhiều lớp. Ví dụ, một đoạn âm thanh có thể chứa cả **tiếng còi** và **tiếng động cơ**; một ảnh có thể có nhiều loại lỗi. Khác với multi-class single-label, các nhãn không loại trừ nhau.

Với \(C\) nhãn, mô hình thường trả về \(C\) logits. Sau sigmoid, mỗi nhãn có một xác suất/điểm riêng; có thể dùng một threshold chung hoặc threshold riêng từng nhãn. Với mỗi nhãn \(c\), lập một confusion matrix nhị phân:

\[
TP_c,\ FP_c,\ FN_c,\ TN_c.
\]

Sau đó có thể tính precision/recall/F1 theo từng nhãn, rồi lấy micro/macro/weighted. Cần công bố **cách averaging** và **threshold của từng nhãn**.

### Exact match và Hamming loss

- **Exact match / subset accuracy:** một mẫu chỉ được tính đúng nếu dự đoán đúng **toàn bộ vector nhãn**. Chỉ số này nghiêm ngặt; một nhãn sai khiến cả mẫu bị tính sai.
- **Hamming loss:** tỷ lệ quyết định nhãn sai trên tổng số cặp (mẫu, nhãn). Nó tính riêng từng nhãn và có thể hữu ích khi một mẫu có nhiều nhãn.

Hai metric trả lời câu hỏi khác nhau. Exact match quan tâm toàn bộ bộ nhãn của từng mẫu; Hamming loss quan tâm tỷ lệ nhãn sai trên mọi vị trí.

**Lưu ý về lớp vắng mặt:** một nhãn không xuất hiện trong test có thể làm precision/recall/F1 cho nhãn đó không xác định hoặc phụ thuộc quy tắc `zero_division`. Phải báo support và chính sách xử lý, không tự diễn giải giá trị 0 như bằng chứng mô hình thất bại.

## 14. Tính metric bằng Python và scikit-learn

Ví dụ dưới đây dùng nhãn thật và **xác suất dự đoán**. Ngưỡng 0.5 chỉ để minh họa; với dữ liệu thực, chọn threshold trên validation theo mục tiêu đã xác định.

~~~python
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
)

y_true = np.array([
    1, 1, 1, 1, 1, 1, 1, 1, 1, 1,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
])

prob_positive = np.array([
    0.95, 0.80, 0.72, 0.61, 0.55,
    0.49, 0.35, 0.20, 0.10, 0.05,
    0.91, 0.70, 0.45, 0.40, 0.30,
    0.25, 0.15, 0.08, 0.03, 0.01,
])

threshold = 0.5
y_pred = (prob_positive >= threshold).astype(int)

# Luôn khai báo labels để giữ thứ tự [[TN, FP], [FN, TP]].
cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
tn, fp, fn, tp = cm.ravel()

print("Confusion matrix:\n", cm)
print("TP, FP, FN, TN:", tp, fp, fn, tn)
print("Accuracy:", accuracy_score(y_true, y_pred))
print("Precision:", precision_score(y_true, y_pred, zero_division=0))
print("Recall:", recall_score(y_true, y_pred, zero_division=0))
print("F1:", f1_score(y_true, y_pred, zero_division=0))
print(classification_report(
    y_true, y_pred, labels=[0, 1],
    target_names=["negative", "positive"],
    zero_division=0,
))
~~~

Trong ví dụ này, ma trận từ `confusion_matrix` của scikit-learn được sắp theo **nhãn thật ở hàng, dự đoán ở cột**, và `labels=[0,1]` giúp xác định thứ tự. Vì vậy `.ravel()` trả lần lượt **TN, FP, FN, TP**. Đây là thứ tự khác cách ta thường liệt kê TP, FP, FN, TN trong công thức; cần đọc đúng trước khi tính.

### 14.1. Thay threshold và so sánh

~~~python
from sklearn.metrics import precision_score, recall_score, f1_score

for threshold in [0.2, 0.5, 0.8]:
    pred = (prob_positive >= threshold).astype(int)
    print({
        "threshold": threshold,
        "precision": precision_score(y_true, pred, zero_division=0),
        "recall": recall_score(y_true, pred, zero_division=0),
        "f1": f1_score(y_true, pred, zero_division=0),
        "predicted_positive": int(pred.sum()),
    })
~~~

Đoạn mã giúp quan sát đánh đổi trên **cùng tập ví dụ**. Không chọn threshold dựa trên test; hãy áp dụng vòng lặp này trên validation, chọn chính sách, khóa nó rồi mới đánh giá test.

### 14.2. Metric đa lớp với averaging

~~~python
from sklearn.metrics import confusion_matrix, precision_score, recall_score, f1_score

y_true_multi = [0] * 55 + [1] * 45 + [2] * 30
y_pred_multi = (
    [0] * 50 + [1] * 2 + [2] * 3
    + [0] * 4 + [1] * 35 + [2] * 6
    + [0] * 1 + [1] * 5 + [2] * 24
)

print(confusion_matrix(y_true_multi, y_pred_multi, labels=[0, 1, 2]))
for average in ["micro", "macro", "weighted"]:
    print(
        average,
        precision_score(y_true_multi, y_pred_multi, average=average),
        recall_score(y_true_multi, y_pred_multi, average=average),
        f1_score(y_true_multi, y_pred_multi, average=average),
    )
~~~

Các danh sách trong ví dụ được tạo theo từng hàng của ma trận đã trình bày. Khi làm dự án, không cần dựng danh sách thủ công; dùng `y_true` và `y_pred` thật từ pipeline. Nếu thứ tự lớp có ý nghĩa nghiệp vụ, luôn chỉ định `labels` để ma trận và báo cáo nhất quán.

## 15. Chọn metric đúng đơn vị cho từng miền dữ liệu

Confusion matrix chỉ có ý nghĩa sau khi ta xác định **một dự đoán tương ứng với đối tượng nào**. Đếm pixel, frame, ảnh, clip, ticket, sự kiện hay cặp nút sẽ tạo ra các metric khác nhau dù cùng một mô hình.

| Miền | Đơn vị dự đoán cần xác định | Metric có thể dùng | Rủi ro khi chọn sai đơn vị |
|---|---|---|---|
| **Ảnh – phân loại** | Một ảnh, một sản phẩm hay một phiên kiểm tra | Accuracy, per-class precision/recall/F1, macro-F1 | Nhiều ảnh cùng sản phẩm bị tính như mẫu độc lập hoặc lọt qua train/test |
| **Ảnh – detection** | Một bounding box/đối tượng được ghép với ground truth | Precision/recall theo IoU, AP/mAP | Không thể chỉ so nhãn ảnh; cần quy tắc matching box |
| **Ảnh – segmentation** | Pixel, vùng hoặc đối tượng | Pixel precision/recall/F1, Dice, IoU | Pixel nền áp đảo; số pixel không bằng số đối tượng độc lập |
| **Âm thanh** | Clip, frame, đoạn sự kiện hoặc sự kiện hoàn chỉnh | Clip-level F1, frame/event precision/recall, event-based F1 | Một sự kiện dài tạo nhiều frame; cần quy tắc ghép đoạn và dung sai thời gian |
| **Văn bản** | Một ticket, câu, tài liệu hoặc span | Precision/recall/F1 theo lớp, macro-F1 | Một tài liệu có nhiều span; nhãn ở cấp tài liệu khác nhãn span |
| **Chuỗi thời gian** | Một cửa sổ, một mốc dự đoán hoặc một sự kiện lỗi | Recall@horizon, event recall, precision/lead time | Các cửa sổ chồng lấn cùng trỏ tới một sự cố |
| **Đồ thị** | Node, edge, cặp ứng viên hoặc toàn graph | Per-class F1, link AP/ROC-AUC, precision@K | Negative sampling làm thay đổi tỷ lệ lớp; cạnh tương quan theo thời gian |

### 15.1. Detection: TP/FP phụ thuộc quy tắc ghép đối tượng

Trong object detection, một dự đoán bounding box thường được coi là TP nếu:

1. Dự đoán có lớp đúng.
2. Được ghép với một ground-truth box theo quy tắc matching.
3. IoU (intersection over union) vượt ngưỡng đã quy định.
4. Một ground-truth object không bị ghép thành nhiều TP nếu quy tắc yêu cầu matching một-một.

Các box dự đoán trùng lặp cho cùng một vật thể có thể tạo **FP** sau khi một box đã được ghép TP. Vì vậy, precision/recall detection cần báo **IoU threshold**, confidence threshold, quy tắc matching và cách tính AP theo lớp.

### 15.2. Segmentation: pixel-level và object-level

Một ảnh có một vùng lỗi nhỏ trên nền rất lớn. Nếu đánh giá từng pixel, hàng triệu pixel nền có thể làm accuracy gần 100% ngay cả khi mô hình bỏ sót vùng lỗi. Khi đó cần xem **IoU/Dice**, precision/recall lớp lỗi và có thể metric theo từng đối tượng/vùng. Cần ghi rõ cách xử lý vùng ignore và lớp không xuất hiện trong ảnh.

### 15.3. Âm thanh và chuỗi thời gian: frame-level không phải event-level

Một tiếng còi kéo dài 3 giây có thể tạo hàng trăm frame dương. Nếu mô hình phát cảnh báo ở nhiều frame liên tiếp, không nên mặc định coi mỗi frame là một sự kiện độc lập. Có thể cần gộp các đoạn liền kề thành **event**, đặt dung sai thời gian, rồi tính event-level TP/FP/FN. Với dự đoán sự cố trong tương lai, cần quy định **horizon**, khoảng cách tối thiểu giữa cảnh báo và sự cố, và cách xử lý nhiều cửa sổ cùng trỏ tới một sự kiện.

### 15.4. Đồ thị: đánh giá theo node hay edge?

Trong node classification, một đối tượng là một node; trong link prediction, một đối tượng là một cặp node/candidate edge. Tỷ lệ lớp phụ thuộc cách lấy negative candidates. Nếu test chỉ lấy một số ít cạnh âm để cân bằng, precision/AP có thể không phản ánh quần thể cạnh ứng viên triển khai. Cần mô tả graph split, thời điểm snapshot và chính sách negative sampling.

## 16. Độ bất định, tính đại diện và các sai lầm khi báo cáo

Metric đo trên một tập hữu hạn luôn có độ bất định. Nếu test chỉ có 20 ca dương, mỗi FN làm recall thay đổi 5 điểm phần trăm. Không nên báo một con số nhiều chữ số thập phân như thể nó rất chính xác.

### 16.1. Báo số lượng cùng với metric

Một báo cáo nên kèm:

- Tổng số mẫu và số lượng từng lớp trong train/validation/test.
- TP, FP, FN, TN hoặc support theo lớp.
- Threshold hoặc chính sách top-K đã dùng.
- Precision, recall, F1 và metric bổ sung phù hợp.
- Cách xử lý lớp không có dự đoán hoặc không có nhãn thật.
- Đơn vị quan sát và quy tắc ghép đối tượng/sự kiện.

### 16.2. Bootstrap theo đơn vị độc lập

Có thể ước lượng khoảng bất định bằng bootstrap: lấy mẫu có hoàn lại từ các đơn vị test, tính lại metric nhiều lần và lấy phân vị của phân bố metric. Nhưng **đơn vị bootstrap phải phù hợp tính độc lập**:

- Nhiều ảnh từ cùng một sản phẩm: lấy mẫu theo sản phẩm nếu muốn suy rộng sang sản phẩm mới.
- Nhiều frame cùng clip: lấy mẫu theo clip hoặc sự kiện, không giả định mọi frame độc lập.
- Cửa sổ liên tiếp của cùng máy: cân nhắc lấy mẫu theo máy/giai đoạn/sự kiện.

Bootstrap từng hàng khi các hàng phụ thuộc mạnh có thể tạo khoảng tin cậy quá hẹp. Với test rất nhỏ, cũng cần báo giới hạn của ước lượng và cân nhắc thêm dữ liệu độc lập.

### 16.3. Các lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ báo accuracy trên dữ liệu mất cân bằng | Che giấu recall lớp hiếm bằng 0 hoặc rất thấp | Báo confusion matrix, precision, recall, F1 và AP |
| Không ghi positive class | Có thể tính precision/recall cho nhầm lớp | Nêu rõ lớp dương và thứ tự labels |
| Đảo hàng/cột confusion matrix | Đọc sai TP/FP/FN/TN | Ghi rõ hàng là actual, cột là predicted |
| Mặc định threshold 0.5 | Chính sách có thể không phù hợp chi phí/năng lực | Chọn threshold/top-K trên validation |
| Chọn threshold trên test | Làm test tham gia tuning | Khóa threshold bằng validation |
| Dùng macro/weighted mà không ghi | Khó tái lập và dễ hiểu sai lớp được ưu tiên | Ghi `average` và support từng lớp |
| Dùng F1 duy nhất | Che mất precision hoặc recall đang yếu | Báo cả hai và confusion matrix |
| Cân bằng test nhân tạo rồi báo precision triển khai | Ước lượng precision sai do prevalence thay đổi | Giữ test theo phân bố mục tiêu hoặc hiệu chỉnh theo thiết kế hợp lệ |
| Tính metric pixel rồi diễn giải như metric object | Không phản ánh số vật thể/sự kiện phát hiện | Định nghĩa matching và đơn vị đánh giá |
| Chia ngẫu nhiên frame/cửa sổ tương quan | Kết quả test lạc quan | Chia theo clip, thực thể, thời gian hoặc nhóm nguồn |
| Bỏ qua mẫu thiếu nhãn | TN/FN/FP/TP có thể bị tính sai | Xác định ignore mask và tập đánh giá hợp lệ |
| Không báo lớp không có support | Macro metric có thể không xác định hoặc bị hiểu sai | Báo support và `zero_division` |

## 17. Bài tập thực hành

### Bài A — Tính các metric từ confusion matrix

Một mô hình phân loại email có ma trận:

|  | Dự đoán spam | Dự đoán bình thường |
|---|---:|---:|
| **Thực tế spam** | TP = 48 | FN = 12 |
| **Thực tế bình thường** | FP = 32 | TN = 908 |

Hãy tính:

1. Tổng số email và accuracy.
2. Precision và recall của lớp spam.
3. F1-score.
4. Specificity và FPR.

### Bài B — Accuracy cao nhưng vô dụng

Một tập test có **2.000 giao dịch**, gồm **20 giao dịch gian lận** và 1.980 giao dịch bình thường. Mô hình luôn dự đoán bình thường.

1. Tính accuracy.
2. Tính recall lớp gian lận.
3. Precision có xác định được không theo công thức? Nếu thư viện trả 0 do `zero_division=0`, cần diễn giải thế nào?
4. Nêu hai metric/chính sách phù hợp hơn cho đội điều tra.

### Bài C — Macro và weighted F1

Dùng confusion matrix ba lớp ở mục 12:

| Thực tế \ Dự đoán | 0 | 1 | 2 |
|---|---:|---:|---:|
| 0 | 50 | 2 | 3 |
| 1 | 4 | 35 | 6 |
| 2 | 1 | 5 | 24 |

Hãy:

1. Tính support của mỗi lớp.
2. Tính F1 từng lớp.
3. Tính macro-F1 và weighted-F1.
4. Giải thích tại sao hai giá trị khác nhau.

### Bài D — Chọn threshold theo mục tiêu

Một nhóm vận hành có thể kiểm tra tối đa **30 cảnh báo mỗi ngày**. Mô hình trả điểm rủi ro cho 1.000 giao dịch/ngày. Hãy giải thích vì sao chính sách top-30 có thể phù hợp hơn threshold 0.5. Nêu metric validation cần theo dõi và vì sao không được chọn top-30 dựa trên nhãn test.

### Bài E — Đánh giá đa nhãn

Một clip có thể đồng thời chứa tiếng còi và tiếng động cơ. Với batch 32 clip, mô hình trả 2 logits cho mỗi clip.

1. Dạng tensor logits và labels phù hợp là gì?
2. Nên dùng confusion matrix một lần hay một ma trận nhị phân cho từng nhãn?
3. Nếu một clip có cả hai nhãn dương, vì sao không thể ép bài toán thành 3 lớp loại trừ nhau mà không thay đổi ý nghĩa nhãn?

### Bài F — Đơn vị đánh giá cho phát hiện sự kiện

Một máy hỏng lúc 14:00. Mô hình dự đoán nguy cơ tại 10:00, 11:00, 12:00 và 13:00; cả bốn cửa sổ đều được gán nhãn “hỏng trong 4 giờ tới”. Hãy nêu:

1. Vì sao bốn hàng dương không nhất thiết là bốn sự cố độc lập?
2. Hai cách đánh giá bổ sung ngoài window-level recall.
3. Một nguy cơ khi chia ngẫu nhiên các cửa sổ vào train và test.

## 18. Tự đối chiếu

**Bài A:** tổng \(N=48+12+32+908=1.000\). Accuracy \(=(48+908)/1000=95.6\%\). Precision \(=48/(48+32)=60\%\). Recall \(=48/(48+12)=80\%\). F1 \(=96/(96+32+12)=96/140\approx68.57\%\). Specificity \(=908/(908+32)=96.60\%\); FPR \(=32/940\approx3.40\%\).

**Bài B:** accuracy \(=1980/2000=99\%\), recall gian lận \(=0/20=0\). Vì không dự đoán dương, \(TP+FP=0\), precision không xác định; nếu thư viện trả 0 với `zero_division=0`, đó là quy ước hiển thị, không có nghĩa mô hình đã phát hiện dương với precision bằng 0 từ một số cảnh báo thực tế. Có thể theo dõi recall, AP/PR curve và Precision@K/Recall@K theo năng lực điều tra.

**Bài C:** support là 55, 45, 30. F1 lớp 0 \(=100/(100+5+5)=90.91\%\); lớp 1 \(=70/(70+7+10)=80.46\%\); lớp 2 \(=48/(48+9+6)=76.19\%\). Macro-F1 \(\approx82.52\%\); weighted-F1 \(\approx83.90\%\). Weighted cao hơn vì lớp 0 có support lớn và F1 cao, đóng góp nhiều hơn trong trung bình.

**Bài D:** top-30 đảm bảo số cảnh báo phù hợp công suất mỗi ngày; threshold 0.5 có thể tạo ít hơn hoặc nhiều hơn 30 cảnh báo tùy calibration/phân bố điểm. Trên validation, theo dõi Precision@30, Recall@30, số dương tìm được, độ ổn định theo ngày và chi phí bỏ sót. Dùng test để chọn danh sách/threshold sẽ làm test tham gia quyết định, khiến kết quả test không còn độc lập.

**Bài E:** logits `[32,2]`, labels `[32,2]` với mỗi phần tử 0/1. Tính confusion matrix nhị phân riêng cho tiếng còi và tiếng động cơ (hoặc báo micro/macro sau đó). Vì hai nhãn có thể cùng đúng, chúng không loại trừ nhau; ép thành 3 lớp sẽ thay đổi định nghĩa và cần quy tắc mới cho tổ hợp nhãn.

**Bài F:** bốn cửa sổ cùng trỏ tới một sự cố nên có tương quan và cùng một nguyên nhân thực; không tương đương bốn sự kiện độc lập. Có thể bổ sung event-level recall/precision, lead time (thời gian báo trước), số cảnh báo trùng hoặc tỷ lệ sự cố được phát hiện ít nhất một lần. Chia ngẫu nhiên cửa sổ có thể để các cửa sổ rất gần cùng một sự cố lọt vào cả train và test, làm đánh giá lạc quan.

## 19. Ghi nhớ

- **Confusion matrix** đếm TP, FP, FN, TN theo nhãn thật và nhãn dự đoán; luôn ghi rõ positive class, thứ tự hàng/cột và threshold.
- **Accuracy** đo tỷ lệ đúng toàn bộ; **precision** đo độ tin cậy của cảnh báo dương; **recall** đo mức phát hiện dương thật; **F1** cân bằng precision/recall theo trung bình điều hòa.
- **Specificity/FPR** mô tả khả năng xử lý lớp âm; **NPV** là tỷ lệ âm thật trong các dự đoán âm và phụ thuộc prevalence.
- **Threshold** thay đổi confusion matrix. Chọn threshold/top-K theo mục tiêu và năng lực trên validation, không mặc định 0.5.
- **Macro, micro, weighted** trả lời những câu hỏi khác nhau trong đa lớp/đa nhãn; luôn báo per-class support và metric khi lớp hiếm quan trọng.
- **ROC-AUC/AP** đo ranking qua nhiều threshold; chúng không thay thế metric tại chính sách vận hành hoặc calibration khi cần xác suất.
- **Đơn vị đánh giá** phải khớp với bài toán: ảnh, box, pixel, clip, event, ticket, cửa sổ, node hay edge. Các quan sát tương quan không được xem là độc lập một cách tùy tiện.
- **Test độc lập** chỉ dùng sau khi chốt mô hình, threshold và chính sách đánh giá; báo số lượng lớp, nhiều lát cắt và độ bất định khi phù hợp.

Đánh giá tốt không phải là tìm một metric lớn nhất, mà là **đo đúng loại lỗi ở đúng đơn vị, với tỷ lệ lớp và chính sách quyết định phản ánh môi trường sử dụng**. Khi hiểu confusion matrix và các chỉ số liên quan, nhóm có thể so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng bằng chứng thực nghiệm có ý nghĩa.
