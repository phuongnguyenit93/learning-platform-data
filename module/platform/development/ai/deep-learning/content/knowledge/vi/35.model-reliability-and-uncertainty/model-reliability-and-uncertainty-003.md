# Calibration, reliability diagram và expected calibration error

## 1. Vì sao xác suất dự đoán cần đáng tin cậy?

Một mô hình phân loại thường trả về không chỉ nhãn dự đoán mà còn xác suất cho từng lớp. Ví dụ, mô hình dự đoán một ảnh thuộc lớp “mèo” với xác suất 0,9. Xác suất này hữu ích cho việc xếp hạng, đặt ngưỡng, chuyển trường hợp khó cho người kiểm tra hoặc ước lượng rủi ro. Tuy nhiên, softmax bằng 0,9 không tự động có nghĩa là mô hình đúng trong khoảng 90% những trường hợp tương tự.

**Calibration (hiệu chỉnh xác suất)** đo mức độ phù hợp giữa confidence mà mô hình dự báo và tần suất đúng quan sát được. Nếu trong nhóm các dự đoán có confidence xấp xỉ 0,8, khoảng 80% dự đoán thực sự đúng, mô hình được xem là calibrated ở vùng confidence đó.

Hai công cụ thường dùng để kiểm tra là:

- **Reliability diagram:** biểu đồ so sánh confidence trung bình với accuracy thực nghiệm trong từng nhóm dự đoán.
- **Expected Calibration Error (ECE):** một chỉ số tổng hợp độ chênh giữa confidence và accuracy theo các bins.

Calibration quan trọng khi hệ thống dùng xác suất để ra quyết định: từ chối dự đoán khi không chắc, ưu tiên kiểm tra thủ công, kết hợp nhiều nguồn bằng chứng hoặc đặt ngưỡng cảnh báo. Một mô hình có accuracy cao nhưng quá tự tin vẫn có thể tạo quyết định rủi ro.

Trong chương **Độ tin cậy mô hình** của module **AI_DEEP_LEARNING**, bài học này tập trung vào calibration, reliability diagram và expected calibration error. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Calibration trả lời “xác suất có khớp với tần suất đúng hay không?”, còn accuracy trả lời “mô hình dự đoán đúng bao nhiêu?”. Cần đánh giá cả hai và dùng dữ liệu hiệu chỉnh độc lập với tập test cuối cùng.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Định nghĩa calibration và phân biệt confidence với accuracy.
- Phân biệt calibration với discrimination/ranking performance.
- Giải thích reliability diagram và cách đọc overconfidence/underconfidence.
- Tính top-label ECE từ logits và labels.
- Phân biệt ECE, adaptive ECE, classwise ECE và MCE.
- Giải thích ảnh hưởng của số bins, binning strategy và sample size.
- So sánh ECE với NLL và Brier score.
- Áp dụng temperature scaling và hiểu Platt scaling/isotonic regression.
- Viết code PyTorch để tính ECE, tạo reliability diagram và fit temperature.
- Thiết kế calibration/evaluation split, phân tích subgroup và kiểm tra calibration drift.

## 2. Calibration trong phân loại

### 2.1. Xác suất dự đoán

Với bài toán phân loại \(C\) lớp, mô hình tạo logits \(z_i\in\mathbb R^C\). Softmax biến logits thành xác suất:

\[
p_{ic}=
\frac{\exp(z_{ic})}
{\sum_{j=1}^{C}\exp(z_{ij})},
\qquad
\sum_{c=1}^{C}p_{ic}=1.
\]

Nhãn dự đoán:

\[
\hat y_i=\arg\max_c p_{ic},
\]

và top-label confidence:

\[
\hat p_i=\max_c p_{ic}.
\]

Confidence là mức tin tưởng của mô hình vào lớp mà nó chọn. Accuracy là kết quả đúng/sai sau khi so \(\hat y_i\) với ground-truth \(y_i\).

### 2.2. Định nghĩa top-label calibration

Đặt biến đúng/sai:

\[
r_i=\mathbb 1(\hat y_i=y_i).
\]

Một mô hình được calibrated theo top-label nếu, với mọi mức confidence \(q\) có đủ dữ liệu:

\[
\boxed{
\mathbb E[r_i\mid \hat p_i=q]=q.
}
\]

Ví dụ, trong các dự đoán có confidence gần 0,7, tỷ lệ dự đoán đúng nên gần 70%. Điều kiện này nói về tần suất trong một nhóm dự đoán, không bảo đảm một dự đoán riêng lẻ có xác suất đúng chính xác như vậy.

### 2.3. Ví dụ trực quan

Giả sử mô hình đưa ra 100 dự đoán với confidence quanh 0,9:

- Nếu có khoảng 90 dự đoán đúng, mô hình calibrated ở vùng đó.
- Nếu chỉ có 65 dự đoán đúng, mô hình overconfident.
- Nếu có 98 dự đoán đúng, mô hình underconfident.

Một mô hình có thể calibrated ở confidence thấp nhưng overconfident ở confidence cao. Vì vậy, một con số trung bình duy nhất không cho biết sai lệch xuất hiện ở vùng nào.

### 2.4. Top-label calibration và classwise calibration

Top-label calibration chỉ xét confidence của lớp được dự đoán và việc lớp đó có đúng hay không. Nó không kiểm tra đầy đủ mọi xác suất lớp còn lại.

Classwise calibration xét riêng từng lớp \(c\): trong các mẫu mà mô hình gán xác suất \(p_{ic}\) cho lớp \(c\), tần suất ground-truth thuộc lớp \(c\) có khớp với \(p_{ic}\) không. Một mô hình có top-label ECE thấp vẫn có thể có xác suất theo lớp chưa calibrated.

Full multiclass calibration là điều kiện mạnh hơn, liên quan đến vector xác suất dự đoán. Khi ứng dụng dùng toàn bộ phân phối xác suất (ví dụ expected cost với ma trận chi phí), chỉ đo top-label ECE có thể chưa đủ.

## 3. Calibration khác accuracy và discrimination như thế nào?

### 3.1. Accuracy

Accuracy là tỷ lệ dự đoán đúng:

\[
\operatorname{Accuracy}
=\frac1N\sum_{i=1}^{N}\mathbb 1(\hat y_i=y_i).
\]

Accuracy không xét mô hình tự tin bao nhiêu. Hai mô hình có thể có cùng accuracy nhưng xác suất rất khác nhau.

### 3.2. Discrimination/ranking

Discrimination mô tả khả năng xếp hạng mẫu dương cao hơn mẫu âm hoặc xếp lớp đúng lên trên lớp sai. Các metric như AUROC và average precision thường đo khả năng xếp hạng. Calibration đo mức xác suất khớp với tần suất thực nghiệm.

Một mô hình có thể phân biệt tốt nhưng confidence quá cao. Ngược lại, mô hình có thể dự báo xác suất gần base rate và tương đối calibrated nhưng khả năng phân biệt yếu.

### 3.3. Ví dụ hai mô hình

Giả sử hai mô hình dự đoán đúng cùng một tập mẫu:

- Mô hình A gán confidence 0,99 cho các dự đoán đúng và 0,8 cho một số dự đoán sai.
- Mô hình B gán confidence 0,85 cho dự đoán đúng và 0,55 cho dự đoán sai.

Accuracy có thể bằng nhau nhưng B có thể calibrated hơn tùy tần suất thực nghiệm. Việc xếp hạng giữa hai mô hình cần được kiểm tra bằng reliability metrics và proper scoring rules.

### 3.4. Không nên dùng một metric thay cho tất cả

| Câu hỏi | Metric/diagnostic phù hợp |
| --- | --- |
| Dự đoán đúng bao nhiêu? | Accuracy, precision, recall, F1 |
| Xếp hạng positive tốt không? | AUROC, average precision |
| Xác suất có đáng tin không? | Reliability diagram, ECE, classwise calibration |
| Xác suất dự đoán tổng thể tốt không? | NLL, Brier score |
| Từ chối dự đoán có giảm rủi ro không? | Risk-coverage curve, selective risk |

## 4. Reliability diagram

### 4.1. Chia confidence thành bins

Chọn \(M\) bins trên khoảng confidence \([0,1]\). Với bin \(B_m\), tính:

\[
\operatorname{conf}(B_m)
=\frac1{|B_m|}\sum_{i\in B_m}\hat p_i,
\]

\[
\operatorname{acc}(B_m)
=\frac1{|B_m|}\sum_{i\in B_m}r_i.
\]

Bin không có mẫu thì bỏ qua khi tính hoặc vẽ. Các bin còn lại cho một cặp giá trị: confidence trung bình và accuracy thực nghiệm.

### 4.2. Cách đọc biểu đồ

Trục x thường là mean confidence; trục y là empirical accuracy:

- Điểm nằm gần đường chéo \(y=x\): calibrated trong bin đó.
- Điểm nằm dưới đường chéo: accuracy thấp hơn confidence, mô hình overconfident.
- Điểm nằm trên đường chéo: accuracy cao hơn confidence, mô hình underconfident.

Nên hiển thị thêm số lượng mẫu hoặc histogram confidence bên dưới. Một bin có 8 mẫu không cung cấp bằng chứng chắc chắn như một bin có 8.000 mẫu.

### 4.3. Equal-width bins

Equal-width binning chia khoảng [0,1] thành các đoạn có cùng độ rộng. Ví dụ 10 bins có độ rộng 0,1:

\[
[0,0.1],(0.1,0.2],\ldots,(0.9,1.0].
\]

Ưu điểm là dễ diễn giải theo confidence range. Nhược điểm là phân bố confidence thường tập trung ở một số vùng, khiến nhiều bins có rất ít mẫu hoặc rỗng.

### 4.4. Equal-frequency/adaptive bins

Equal-frequency binning chọn biên sao cho mỗi bin có số mẫu gần bằng nhau. Cách này làm ước lượng accuracy trong từng bin ổn định hơn khi phân bố confidence lệch. Tuy nhiên, độ rộng confidence của các bins không bằng nhau và ranh giới phụ thuộc tập dữ liệu.

Khi so sánh các mô hình, phải dùng cùng quy tắc binning và báo rõ số bins.

### 4.5. Đường cong và histogram

Reliability diagram nên đi kèm histogram confidence để người đọc biết metric được hỗ trợ bởi bao nhiêu quan sát ở từng vùng. Có thể thêm error bars hoặc confidence intervals bằng bootstrap để thể hiện bất định của empirical accuracy.

Không nên diễn giải một điểm lệch lớn ở bin rất nhỏ như bằng chứng chắc chắn về miscalibration; hãy xem sample count và uncertainty.

## 5. Expected Calibration Error (ECE)

### 5.1. Công thức top-label ECE

ECE xấp xỉ khoảng cách có trọng số giữa accuracy và confidence trong các bins:

\[
\boxed{
\operatorname{ECE}
=\sum_{m=1}^{M}
\frac{|B_m|}{N}
\left|
\operatorname{acc}(B_m)
-\operatorname{conf}(B_m)
\right|.
}
\]

Trong đó:

- \(N\): tổng số dự đoán.
- \(M\): số bins.
- \(|B_m|\): số mẫu trong bin \(m\).
- \(\operatorname{acc}(B_m)\): accuracy thực nghiệm của bin.
- \(\operatorname{conf}(B_m)\): confidence trung bình của bin.

ECE bằng 0 khi accuracy và confidence khớp trong mọi bin có mẫu. Giá trị càng nhỏ thường biểu thị sai lệch tổng hợp càng thấp theo cách chia bins đã chọn.

### 5.2. Ví dụ tính ECE

Giả sử có 100 dự đoán chia thành 2 bins:

| Bin | Số mẫu | Confidence trung bình | Accuracy |
| --- | ---: | ---: | ---: |
| 1 | 60 | 0,70 | 0,60 |
| 2 | 40 | 0,90 | 0,85 |

ECE:

\[
\begin{aligned}
\operatorname{ECE}
&=\frac{60}{100}|0.60-0.70|
+\frac{40}{100}|0.85-0.90|\\
&=0.6(0.10)+0.4(0.05)\\
&=\boxed{0.08}.
\end{aligned}
\]

Mô hình có ECE 0,08 theo cách chia bins này. Điều đó không có nghĩa mọi xác suất sai 8%; ECE là trung bình có trọng số của các sai lệch bin.

### 5.3. ECE có dấu và over/underconfidence

ECE chuẩn dùng trị tuyệt đối nên không cho biết chiều sai lệch. Để phân biệt overconfidence và underconfidence, có thể báo signed calibration gap:

\[
\operatorname{Gap}(B_m)
=\operatorname{conf}(B_m)-\operatorname{acc}(B_m).
\]

Gap dương biểu thị overconfidence; gap âm biểu thị underconfidence. Reliability diagram thường thể hiện chiều sai lệch trực quan hơn.

### 5.4. ECE phụ thuộc binning

ECE không phải một hằng số độc lập với cách tính. Kết quả thay đổi theo số bins \(M\), equal-width hay equal-frequency binning, cách xử lý biên bins, số mẫu và phân phối confidence, top-label hay classwise formulation.

Hai nghiên cứu báo ECE với số bins khác nhau có thể không so sánh trực tiếp được. Luôn báo đầy đủ cấu hình và, khi cần, thêm reliability diagram.

### 5.5. Giới hạn của ECE

- Gom nhiều confidence values vào một bin có thể che giấu sai lệch bên trong bin.
- Bin ít mẫu có empirical accuracy biến động mạnh.
- ECE có thể thấp khi confidence tập trung ở một vùng, dù các vùng khác không được đánh giá tốt.
- Top-label ECE không kiểm tra calibration của mọi class probabilities.
- ECE không phải proper scoring rule và không nên là metric duy nhất để chọn mô hình.
- ECE tổng thể có thể che giấu miscalibration theo class, domain hoặc subgroup.

### 5.6. MCE và các biến thể ECE

**Maximum Calibration Error (MCE)** lấy sai lệch lớn nhất trong các bins:

\[
\operatorname{MCE}
=\max_m
\left|
\operatorname{acc}(B_m)-\operatorname{conf}(B_m)
\right|.
\]

MCE nhạy với bin nhỏ và outliers.

**Adaptive ECE** dùng bins có số mẫu gần bằng nhau để giảm vấn đề bins thưa. **Classwise ECE** đánh giá từng lớp thay vì chỉ top-label confidence. Một số biến thể debiased ECE cố gắng giảm bias do ước lượng hữu hạn mẫu. Cần ghi rõ định nghĩa, vì tên biến thể có thể được triển khai khác nhau.

## 6. Classwise calibration

### 6.1. Định nghĩa theo từng lớp

Với lớp \(c\), xác suất là \(p_{ic}\) và binary target là:

\[
y_{ic}=\mathbb 1(y_i=c).
\]

Chia \(p_{ic}\) thành bins, tính mean probability và empirical frequency của lớp \(c\) trong từng bin. Classwise ECE có thể viết:

\[
\operatorname{ECE}_{\mathrm{class}}
=\frac1C\sum_{c=1}^{C}
\sum_{m=1}^{M}
\frac{|B_{m,c}|}{N}
\left|
\operatorname{freq}_{c}(B_{m,c})
-\operatorname{prob}_{c}(B_{m,c})
\right|.
\]

Ở đây \(B_{m,c}\) là các mẫu có xác suất lớp \(c\) rơi vào bin \(m\). Cần định nghĩa rõ mẫu rỗng và cách chuẩn hóa nếu dùng một biến thể classwise khác.

### 6.2. Vì sao cần classwise metrics?

Một lớp hiếm có thể bị overconfident trong khi các lớp phổ biến calibrated tốt. Top-label ECE tổng thể có thể không làm lộ vấn đề nếu lớp hiếm ít được dự đoán. Classwise reliability plots giúp phát hiện xác suất của từng lớp bị lệch.

### 6.3. Per-class và subgroup analysis

Ngoài classwise calibration, nên phân tích theo site, thiết bị, thời gian, domain hoặc nhóm dữ liệu có ý nghĩa vận hành. Chỉ thực hiện khi có đủ mẫu và có cơ sở để xác định subgroup. Cần báo sample counts và uncertainty; không diễn giải chênh lệch từ nhóm rất nhỏ quá mức.

## 7. Proper scoring rules: NLL và Brier score

### 7.1. Negative log-likelihood

NLL đo log-loss của xác suất gán cho ground-truth:

\[
\boxed{
\operatorname{NLL}
=-\frac1N\sum_{i=1}^{N}\log p_{i,y_i}.
}
\]

NLL phạt rất mạnh khi mô hình gán xác suất rất thấp cho lớp đúng. Đây là proper scoring rule: về kỳ vọng, báo đúng phân phối xác suất tối ưu hơn việc cố tình báo một phân phối khác.

### 7.2. Brier score

Với multiclass one-hot targets:

\[
\boxed{
\operatorname{Brier}
=\frac1N\sum_{i=1}^{N}
\sum_{c=1}^{C}(p_{ic}-y_{ic})^2.
}
\]

Brier score cũng là proper scoring rule. Với binary classification, có thể dùng trung bình \((p_i-y_i)^2\). Cần ghi quy ước sum/mean theo lớp khi so sánh implementation.

### 7.3. So sánh ECE, NLL và Brier

| Metric | Đo gì? | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| ECE | Chênh confidence-accuracy theo bins | Dễ diễn giải | Phụ thuộc binning, không proper |
| NLL | Xác suất gán cho nhãn thật | Proper scoring rule, phạt sai tự tin | Nhạy với xác suất cực nhỏ |
| Brier | Sai số bình phương của vector xác suất | Proper scoring rule, dễ diễn giải | Phụ thuộc quy ước multiclass reduction |

NLL và Brier phản ánh chất lượng xác suất tổng thể, kết hợp nhiều khía cạnh như calibration và khả năng phân biệt/resolution. Chúng không thay thế reliability diagram khi cần chẩn đoán vùng confidence bị lệch.

## 8. Post-hoc calibration

Post-hoc calibration điều chỉnh xác suất sau khi mô hình dự đoán đã được huấn luyện. Calibrator được fit trên một calibration set có labels, sau đó áp dụng cho validation/test/deployment theo protocol cố định.

### 8.1. Temperature scaling

Với logits \(z_i\), temperature scaling chia logits cho một scalar \(T>0\):

\[
\boxed{
p_{ic}^{(T)}
=\operatorname{softmax}(z_i/T)_c.
}
\]

Chọn \(T\) bằng cách tối thiểu hóa NLL trên calibration set:

\[
T^*=\arg\min_{T>0}
-\sum_i\log
\operatorname{softmax}(z_i/T)_{y_i}.
\]

- \(T>1\): phân phối thường mềm hơn, giảm confidence cực đoan.
- \(0<T<1\): phân phối sắc hơn, tăng confidence.
- \(T=1\): giữ nguyên logits.

Temperature scaling dùng một tham số nên ít nguy cơ overfit hơn các calibrator linh hoạt. Với multiclass logits, chia cho scalar dương không đổi argmax trong từng mẫu, vì vậy top-1 predicted class và accuracy giữ nguyên; xác suất và NLL/ECE có thể thay đổi.

### 8.2. Platt scaling

Trong binary classification, Platt scaling fit logistic transform:

\[
p^{\mathrm{cal}}=\sigma(az+b),
\]

với logit \(z\), slope \(a\), intercept \(b\). Nó có thể hiệu chỉnh cả scale lẫn bias. Cần đủ dữ liệu calibration và kiểm tra slope/intercept không bị fit quá mức.

### 8.3. Isotonic regression

Isotonic regression học một hàm đơn điệu từ score sang xác suất mà không giả định dạng logistic. Nó linh hoạt nhưng cần nhiều calibration examples; với dữ liệu nhỏ, dễ tạo bậc thang quá khớp.

### 8.4. Histogram binning

Histogram binning chia score/confidence thành bins và thay giá trị trong bin bằng empirical positive rate. Dễ triển khai nhưng kết quả nhạy với bin boundaries và cần đủ mẫu trong mỗi bin.

### 8.5. Vector scaling và matrix scaling

Vector scaling học scale/bias riêng theo lớp; matrix scaling học phép biến đổi tuyến tính trên logits trước softmax. Chúng linh hoạt hơn temperature scaling nhưng có nhiều tham số hơn, nên dễ overfit khi calibration set nhỏ.

### 8.6. Chọn calibrator

| Calibrator | Số tham số/độ linh hoạt | Phù hợp khi |
| --- | --- | --- |
| Temperature scaling | Một scalar | Cần hiệu chỉnh confidence toàn cục, calibration set hạn chế |
| Platt scaling | Slope + intercept | Binary score cần điều chỉnh scale và bias |
| Isotonic regression | Hàm đơn điệu phi tham số | Có calibration data đủ lớn |
| Histogram binning | Giá trị theo bins | Cần cách làm đơn giản, chấp nhận phụ thuộc bins |
| Vector/matrix scaling | Nhiều tham số hơn | Có đủ calibration data cho multiclass |

Không chọn calibrator chỉ vì ECE trên chính calibration set giảm mạnh. Cần đánh giá trên một tập độc lập sau khi fit.

## 9. Calibration trong quá trình huấn luyện

### 9.1. Label smoothing

Label smoothing thay one-hot target bằng phân phối mềm hơn, ví dụ phân bổ một phần mass cho các lớp còn lại. Nó có thể giảm confidence cực đoan trong một số thiết lập, nhưng không bảo đảm calibration tốt trên mọi dữ liệu.

### 9.2. MixUp và augmentation

MixUp huấn luyện mô hình trên input/target nội suy, đôi khi cải thiện calibration. Hiệu quả phụ thuộc dataset, augmentation và training recipe; vẫn phải đo trên held-out data.

### 9.3. Focal loss

Focal loss nhấn mạnh các ví dụ khó và thay đổi mục tiêu tối ưu so với cross-entropy. Nó hữu ích trong một số bài toán mất cân bằng nhưng có thể làm xác suất kém calibrated nếu dùng trực tiếp như probability estimates. Cần đánh giá và calibrate hậu xử lý khi xác suất được dùng cho quyết định.

### 9.4. Ensembles

Ensemble kết hợp nhiều mô hình có thể cải thiện độ ổn định và uncertainty estimates; nhưng ensemble không tự động calibrated. Đo calibration sau khi kết hợp probabilities/logits và cân nhắc fit calibrator cho ensemble cuối.

### 9.5. Calibration không đồng nghĩa uncertainty estimation

Calibration kiểm tra tần suất đúng của xác suất dự báo trên phân phối đánh giá. Uncertainty estimation rộng hơn:

- **Aleatoric uncertainty:** bất định vốn có trong dữ liệu, ví dụ ảnh mờ hoặc nhãn mơ hồ.
- **Epistemic uncertainty:** bất định do mô hình/kiến thức chưa đủ, có thể tăng khi gặp dữ liệu ngoài phân phối.

Một mô hình có thể calibrated tổng thể nhưng vẫn không nhận diện tốt OOD inputs. Cần kết hợp OOD detection, uncertainty diagnostics và calibration trên các phân phối mục tiêu.

## 10. Quy trình đánh giá calibration đúng cách

### Bước 1 — Huấn luyện mô hình

Huấn luyện model trên train split theo protocol đã định. Chọn checkpoint bằng validation rules đã xác định.

### Bước 2 — Tạo calibration set

Giữ một tập có labels độc lập để fit temperature hoặc calibrator. Không dùng test labels để fit calibrator. Nếu dữ liệu hạn chế, dùng cross-validation/cross-fitting để giảm lãng phí, nhưng phải giữ quy trình tách biệt giữa fitting và reporting.

### Bước 3 — Fit calibrator

Fit trên calibration set bằng objective phù hợp, thường là NLL. Ghi calibrator type, hyperparameters và số mẫu.

### Bước 4 — Đánh giá trên held-out test

Áp dụng model và calibrator cố định lên test set. Báo accuracy, NLL, Brier, ECE, reliability diagram và metric discrimination phù hợp.

### Bước 5 — Phân tích subgroup

Đánh giá classwise/domain/subgroup calibration với sample counts và uncertainty. Không tune calibrator trên các subgroup test.

### Bước 6 — Kiểm tra sau triển khai

Theo dõi confidence distribution, error rate, calibration gap và drift theo thời gian. Khi phân phối dữ liệu thay đổi, calibrator cũ có thể không còn đúng.

### 10.1. Calibration split và test leakage

Nếu fit temperature trên validation rồi báo ECE trên cùng validation, kết quả phản ánh một phần việc tối ưu trên tập đó và có thể lạc quan. Báo cáo cuối nên dùng test độc lập hoặc một thiết kế cross-validation được mô tả rõ.

Không dùng test labels để chọn số bins, loại calibrator, checkpoint, subgroup threshold hoặc temperature.

### 10.2. Confidence intervals

Bootstrap trên test predictions có thể ước lượng uncertainty của ECE/NLL/Brier. Khi các mẫu phụ thuộc theo subject/session/time, bootstrap theo group thay vì lấy mẫu độc lập từng row.

## 11. PyTorch: tính top-label ECE

### 11.1. Hàm ECE với equal-width bins

Hàm sau nhận logits shape \([N,C]\) và integer labels shape \([N]\). Nó dùng top-label confidence và correctness, bỏ qua bins rỗng và trả về ECE cùng thống kê từng bin.

```python
import torch
import torch.nn.functional as F


@torch.no_grad()
def expected_calibration_error(logits, labels, n_bins=15):
    if logits.ndim != 2:
        raise ValueError("logits phải có shape [N, C]")
    if labels.ndim != 1 or labels.shape[0] != logits.shape[0]:
        raise ValueError("labels phải có shape [N]")
    if logits.shape[0] == 0:
        raise ValueError("Không thể tính ECE trên tập rỗng")
    if n_bins < 1:
        raise ValueError("n_bins phải >= 1")

    labels = labels.to(device=logits.device, dtype=torch.long)
    probabilities = F.softmax(logits.float(), dim=1)
    confidences, predictions = probabilities.max(dim=1)
    accuracies = predictions.eq(labels).float()

    bin_edges = torch.linspace(
        0.0, 1.0, n_bins + 1, device=logits.device
    )
    ece = torch.zeros((), device=logits.device)
    bin_stats = []

    for index in range(n_bins):
        lower = bin_edges[index]
        upper = bin_edges[index + 1]
        if index == 0:
            in_bin = (confidences >= lower) & (confidences <= upper)
        else:
            in_bin = (confidences > lower) & (confidences <= upper)

        count = in_bin.sum()
        if count.item() == 0:
            continue

        mean_confidence = confidences[in_bin].mean()
        mean_accuracy = accuracies[in_bin].mean()
        weight = count.float() / labels.numel()
        ece = ece + weight * (mean_accuracy - mean_confidence).abs()

        bin_stats.append({
            "lower": lower.item(),
            "upper": upper.item(),
            "count": count.item(),
            "confidence": mean_confidence.item(),
            "accuracy": mean_accuracy.item(),
        })

    return ece, bin_stats
```

Hàm này là top-label ECE với equal-width bins. Nó không tính classwise ECE. Với tập rỗng, cần xử lý trước ở evaluation pipeline; không gọi ECE khi không có predictions.

### 11.2. Tạo reliability diagram

Có thể dùng thống kê bin ở trên để vẽ reliability diagram. Histogram confidence giúp nhìn rõ vùng nào có nhiều mẫu:

```python
import matplotlib.pyplot as plt


def plot_reliability_diagram(bin_stats):
    mean_conf = [item["confidence"] for item in bin_stats]
    mean_acc = [item["accuracy"] for item in bin_stats]
    counts = [item["count"] for item in bin_stats]

    fig, axes = plt.subplots(
        2, 1, figsize=(6, 7), sharex=True,
        gridspec_kw={"height_ratios": [3, 1]}
    )
    axes[0].plot([0, 1], [0, 1], linestyle="--", label="Perfect calibration")
    axes[0].plot(mean_conf, mean_acc, marker="o", label="Model")
    axes[0].set_ylabel("Empirical accuracy")
    axes[0].set_xlim(0, 1)
    axes[0].set_ylim(0, 1)
    axes[0].legend()

    centers = [
        0.5 * (item["lower"] + item["upper"])
        for item in bin_stats
    ]
    widths = [
        item["upper"] - item["lower"]
        for item in bin_stats
    ]
    axes[1].bar(centers, counts, width=widths, align="center")
    axes[1].set_xlabel("Mean confidence / confidence bins")
    axes[1].set_ylabel("Count")
    fig.tight_layout()
    return fig, axes
```

Biểu đồ này vẽ các bins có mẫu; khoảng trống tương ứng bins rỗng. Khi so sánh nhiều mô hình, dùng cùng bins và cùng test set. Với số mẫu ít, nên thêm error bars/bootstrap intervals thay vì chỉ nhìn đường nối các điểm.

## 12. PyTorch: temperature scaling

### 12.1. Fit temperature trên calibration set

Đầu vào là logits và labels từ calibration split. Chỉ tối ưu một tham số log-temperature để temperature luôn dương:

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


class TemperatureScaler(nn.Module):
    def __init__(self, initial_temperature=1.0):
        super().__init__()
        if initial_temperature <= 0:
            raise ValueError("initial_temperature phải dương")
        self.log_temperature = nn.Parameter(
            torch.tensor([initial_temperature]).log()
        )

    def forward(self, logits):
        temperature = self.log_temperature.exp().clamp(
            min=1e-3, max=1e3
        )
        return logits / temperature


def fit_temperature(calibration_logits, calibration_labels):
    scaler = TemperatureScaler().to(calibration_logits.device)
    optimizer = torch.optim.LBFGS(
        scaler.parameters(), lr=0.01, max_iter=100
    )

    logits = calibration_logits.detach().float()
    labels = calibration_labels.detach().to(
        device=logits.device, dtype=torch.long
    )

    def closure():
        optimizer.zero_grad()
        calibrated_logits = scaler(logits)
        loss = F.cross_entropy(calibrated_logits, labels)
        loss.backward()
        return loss

    optimizer.step(closure)
    return scaler
```

### 12.2. Áp dụng và đánh giá

```python
# Obtain these tensors from a held-out calibration split.
# calibration_logits: [N_cal, C]
# calibration_labels: [N_cal]
scaler = fit_temperature(calibration_logits, calibration_labels)

# Apply the frozen scaler to a separate test split.
with torch.no_grad():
    calibrated_test_logits = scaler(test_logits.float())
    test_logits = test_logits.float()
    test_labels = test_labels.to(device=test_logits.device, dtype=torch.long)
    test_nll_before = F.cross_entropy(test_logits, test_labels)
    test_nll_after = F.cross_entropy(
        calibrated_test_logits, test_labels
    )

    ece_before, _ = expected_calibration_error(
        test_logits, test_labels, n_bins=15
    )
    ece_after, _ = expected_calibration_error(
        calibrated_test_logits, test_labels, n_bins=15
    )

print("temperature:", scaler.log_temperature.exp().item())
print("NLL before/after:", test_nll_before.item(), test_nll_after.item())
print("ECE before/after:", ece_before.item(), ece_after.item())
```

Các biến `test_logits` và `test_labels` phải đến từ test split chưa được dùng để fit temperature hay chọn calibrator. Temperature scaling thường giữ nguyên top-1 class trong từng mẫu, nên accuracy không đổi; NLL/ECE và confidence distribution có thể thay đổi.

## 13. Diễn giải kết quả và quyết định triển khai

### 13.1. ECE giảm nhưng NLL tăng

Điều này có thể xảy ra vì ECE chỉ đo chênh lệch confidence-accuracy theo bins, còn NLL phạt mạnh xác suất rất thấp gán cho nhãn thật. Kiểm tra reliability diagram, extreme probabilities và classwise metrics trước khi kết luận.

### 13.2. Accuracy không đổi sau calibration

Đây là kết quả thường gặp với temperature scaling multiclass vì argmax trong mỗi mẫu không đổi. Calibration cải thiện chất lượng xác suất chứ không nhất thiết thay đổi nhãn dự đoán.

### 13.3. ECE tổng thể thấp nhưng subgroup kém

Tổng hợp trên toàn bộ test có thể che giấu một domain hoặc class bị miscalibrated. Báo ECE/reliability theo subgroup với số mẫu và confidence intervals; tránh tối ưu riêng trên test subgroup.

### 13.4. Calibration drift

Nếu base rate, sensor, acquisition process hoặc population thay đổi, calibration cũ có thể mất hiệu lực. Theo dõi confidence histogram và predicted class distribution; empirical error rate khi nhãn đến trễ; ECE/NLL/Brier theo thời gian hoặc domain; coverage và error rate ở từng confidence threshold.

Chỉ cập nhật calibrator khi có dữ liệu labels đại diện và quy trình giám sát phù hợp. Không tự động fit lại trên dữ liệu chưa có nhãn như thể đã biết correctness.

### 13.5. Dùng confidence để abstain

Selective prediction có thể từ chối những dự đoán confidence thấp. Risk-coverage curve đo error rate trên phần dự đoán được giữ lại theo coverage. Calibration giúp diễn giải threshold, nhưng threshold tốt còn phụ thuộc chi phí false positive/false negative và yêu cầu nghiệp vụ.

## 14. Những lỗi thường gặp

### 14.1. Đồng nhất confidence với xác suất đúng

Softmax output là xác suất theo mô hình; nếu chưa kiểm tra calibration, không thể diễn giải trực tiếp là tần suất đúng trong thực tế.

### 14.2. Chỉ báo ECE

ECE phụ thuộc bins và chỉ là một summary. Cần báo reliability diagram, NLL/Brier, accuracy và metric ranking phù hợp.

### 14.3. Dùng quá nhiều bins với ít mẫu

Nhiều bins tạo các bin rất thưa, empirical accuracy nhiễu. Chọn binning có cơ sở, báo count và thêm uncertainty.

### 14.4. Fit calibrator trên test

Đây là leakage. Dành calibration split riêng hoặc dùng cross-fitting đúng quy trình; test chỉ dùng đánh giá cuối.

### 14.5. Dùng top-label ECE cho ứng dụng cần mọi xác suất

Nếu downstream system tính expected cost trên tất cả class probabilities, top-label ECE có thể bỏ qua sai lệch ở các lớp không được chọn. Bổ sung classwise/full-vector calibration analysis.

### 14.6. Giả định calibration bền vững khi domain thay đổi

Calibrator fit trên source validation có thể sai khi base rate hoặc feature distribution đổi. Đánh giá theo domain/time và giám sát drift sau triển khai.

### 14.7. Nhầm calibration với OOD detection

Một mô hình calibrated trên in-distribution test không nhất thiết nhận diện được out-of-distribution samples. Cần đánh giá OOD riêng.

## 15. Ví dụ thực tế: hệ thống phân loại cảnh báo

Giả sử mô hình phân loại ảnh camera thành ba lớp: bình thường, cảnh báo nhẹ và cảnh báo nghiêm trọng. Hệ thống dùng xác suất để quyết định tự động xử lý hay chuyển cho người vận hành.

**Bước 1 — Đánh giá classifier:** đo accuracy, macro-F1, confusion matrix và NLL trên test split theo thời gian/camera.

**Bước 2 — Reliability:** vẽ top-label reliability diagram với confidence bins; xem mô hình có quá tự tin ở vùng 0,8–1,0 hay không.

**Bước 3 — ECE:** tính ECE với số bins đã công bố; thêm classwise ECE vì lớp cảnh báo nghiêm trọng có thể hiếm.

**Bước 4 — Calibration:** fit temperature trên calibration split có labels, giữ nguyên model weights.

**Bước 5 — Kiểm tra độc lập:** đánh giá NLL, Brier, ECE, reliability diagram và subgroup trên test split chưa dùng để fit temperature.

**Bước 6 — Chọn ngưỡng:** dùng chi phí bỏ sót cảnh báo và chi phí chuyển người kiểm tra để xác định threshold/abstention policy; đo risk-coverage.

**Bước 7 — Theo dõi:** khi camera hoặc điều kiện môi trường thay đổi, theo dõi confidence/error distribution và đánh giá lại calibration bằng labels mới.

ECE thấp không tự động chứng minh hệ thống an toàn; cần kiểm tra false negatives của lớp nghiêm trọng, subgroup và điều kiện deployment.

## 16. Bài tập tự kiểm tra

Các con số dưới đây là tình huống luyện tập, không phải benchmark.

### Bài 1 — Calibration

Trong 200 dự đoán có confidence quanh 0,8, có 150 dự đoán đúng. Mô hình overconfident hay underconfident ở vùng này? Sai lệch tuyệt đối là bao nhiêu?

### Bài 2 — ECE

Một bin chứa 40 mẫu, confidence trung bình 0,75 và accuracy 0,65. Bin đóng góp bao nhiêu vào ECE nếu tổng test set có 100 mẫu?

### Bài 3 — Reliability diagram

Một điểm nằm phía trên đường chéo \(y=x\). Điều này biểu thị overconfidence hay underconfidence? Giải thích.

### Bài 4 — Binning

Vì sao equal-width bins có thể tạo bins rỗng khi confidence tập trung ở vùng 0,9–1,0? Adaptive bins khắc phục điểm nào và có trade-off gì?

### Bài 5 — Calibration và accuracy

Temperature scaling làm NLL/ECE giảm nhưng accuracy không đổi. Vì sao kết quả này hợp lý?

### Bài 6 — ECE và NLL

Vì sao ECE giảm không bảo đảm NLL cũng giảm? Nêu vai trò của xác suất cực đoan.

### Bài 7 — Leakage

Bạn fit temperature trên validation logits rồi báo ECE trên chính validation set đó. Vì sao kết quả có thể lạc quan? Đề xuất protocol tốt hơn.

### Bài 8 — Classwise calibration

Top-label ECE tổng thể thấp nhưng lớp hiếm có xác suất dự đoán quá cao. Cần bổ sung phân tích nào?

### Đáp án và hướng tự đối chiếu

**Bài 1.** Accuracy thực nghiệm là \(150/200=0,75\), thấp hơn confidence 0,8; mô hình overconfident. Sai lệch tuyệt đối là \(|0,75-0,8|=0,05\).

**Bài 2.**

\[
\frac{40}{100}|0,65-0,75|
=0,4\times0,10
=\boxed{0,04}.
\]

**Bài 3.** Điểm trên đường chéo có accuracy lớn hơn confidence, nghĩa là mô hình underconfident trong bin đó.

**Bài 4.** Nếu phần lớn confidence nằm gần 1, các khoảng thấp có thể không có mẫu. Adaptive bins gom số mẫu gần bằng nhau, giảm bins thưa; đổi lại, độ rộng confidence không bằng nhau và biên phụ thuộc dữ liệu.

**Bài 5.** Temperature scaling thay đổi độ sắc của softmax nhưng chia mọi logits trong một mẫu cho cùng scalar dương, nên argmax không đổi. Xác suất được điều chỉnh để phù hợp hơn với correctness frequency.

**Bài 6.** ECE chỉ đo gap trung bình theo bins, còn NLL phạt mạnh khi xác suất của nhãn thật rất nhỏ. Một số dự đoán cực đoan có thể làm NLL tăng dù ECE giảm.

**Bài 7.** Calibrator được tối ưu trên validation labels nên metric trên cùng tập phản ánh cả quá trình fit và có thể lạc quan. Dùng calibration split để fit, test độc lập để báo cáo; hoặc cross-fitting được thiết kế trước.

**Bài 8.** Vẽ classwise reliability diagrams, tính classwise ECE và báo sample count/confidence intervals theo lớp; kiểm tra thêm subgroup/domain nếu có đủ dữ liệu.

## 17. Checklist đánh giá calibration

### Chuẩn bị dữ liệu

- [ ] Tách train, calibration và test theo đúng đơn vị độc lập.
- [ ] Không fit calibrator hoặc chọn bins bằng test labels.
- [ ] Kiểm tra class balance, domain shift và label quality.

### Đo calibration

- [ ] Báo top-label reliability diagram và confidence histogram.
- [ ] Ghi số bins, binning strategy và quy tắc biên.
- [ ] Tính ECE và nêu rõ top-label hay classwise.
- [ ] Báo NLL, Brier, accuracy và discrimination metrics.
- [ ] Báo per-class/subgroup counts và uncertainty.

### Hiệu chỉnh

- [ ] Chọn calibrator phù hợp kích thước calibration set.
- [ ] Fit temperature/parameters trên calibration split.
- [ ] Giữ model và calibrator cố định khi test.
- [ ] So sánh trước/sau trên cùng held-out test set.

### Triển khai

- [ ] Xác định confidence thresholds theo chi phí quyết định.
- [ ] Đo risk-coverage nếu có abstention.
- [ ] Theo dõi confidence distribution và calibration drift.
- [ ] Đánh giá lại khi domain, sensor hoặc base rate thay đổi.

**Ghi nhớ:** Calibration đo mức độ confidence khớp với tần suất dự đoán đúng. Reliability diagram cho thấy sai lệch theo vùng confidence; ECE tổng hợp khoảng cách có trọng số giữa accuracy và confidence theo bins. ECE dễ diễn giải nhưng phụ thuộc binning, sample size và formulation, nên cần báo cùng NLL, Brier, accuracy và classwise/subgroup analysis. Temperature scaling là phương pháp hậu xử lý gọn, fit trên calibration split độc lập và thường giữ nguyên top-1 accuracy. Sau triển khai, cần theo dõi calibration drift và đánh giá lại khi phân phối dữ liệu thay đổi.
