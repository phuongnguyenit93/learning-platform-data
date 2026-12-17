# Phát hiện dữ liệu ngoài phân phối và giới hạn của điểm confidence

Trong module **AI_DEEP_LEARNING**, mô hình học sâu thường được huấn luyện trên một tập dữ liệu có phân phối xác định, sau đó được triển khai trên dữ liệu mới. Trong thực tế, dữ liệu vận hành có thể khác dữ liệu huấn luyện: ảnh chụp từ camera khác, âm thanh có nhiễu, văn bản thuộc chủ đề chưa từng gặp, cảm biến bị lỗi hoặc mẫu thuộc một lớp hoàn toàn mới. Khi gặp những trường hợp này, mô hình phân loại vẫn thường trả về một xác suất softmax cho từng lớp đã biết, dù đầu vào có thể nằm ngoài phạm vi mà mô hình từng học.

**Out-of-distribution detection (OOD detection)** tìm cách nhận biết những đầu vào không phù hợp với phân phối dữ liệu mà mô hình được thiết kế để xử lý. **Confidence score** biểu thị mức độ tin tưởng theo một thước đo cụ thể, chẳng hạn xác suất softmax lớn nhất; nó không tự động là xác suất mẫu thuộc phân phối huấn luyện, cũng không bảo đảm dự đoán đúng. **Calibration** kiểm tra liệu mức confidence có phù hợp với tần suất đúng thực tế trên một phân phối đánh giá hay không. Ba khái niệm này liên quan nhưng trả lời các câu hỏi khác nhau.

Bài học thuộc chương **Độ tin cậy mô hình** tập trung vào phát hiện OOD và giới hạn của confidence scores. Nội dung phân biệt covariate shift, semantic shift, near-OOD và far-OOD; giải thích vì sao softmax có thể tự tin với đầu vào lạ; trình bày maximum softmax probability, entropy, energy score, ODIN, distance-based scores, ensembles và Monte Carlo dropout. Bài cũng phân biệt calibration với OOD detection, hướng dẫn chọn threshold từ validation, giới thiệu AUROC, AUPR, FPR@95TPR và selective risk, cùng các ví dụ PyTorch để tính score và đánh giá.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa in-distribution (ID) và out-of-distribution (OOD).
2. Phân biệt covariate shift, label shift, concept shift và semantic OOD.
3. Phân biệt near-OOD với far-OOD.
4. Giải thích vì sao classifier vẫn trả về softmax confidence cho mẫu OOD.
5. Phân biệt confidence, predictive probability, calibration và OOD score.
6. Giải thích maximum softmax probability (MSP), entropy và logit margin.
7. Tính và diễn giải energy score.
8. Mô tả nguyên lý và giới hạn của ODIN.
9. Hiểu distance-based OOD scores trong feature space.
10. Giải thích vì sao likelihood cao không luôn đồng nghĩa với ID.
11. Phân biệt aleatoric uncertainty và epistemic uncertainty.
12. Dùng ensembles hoặc Monte Carlo dropout để ước lượng uncertainty.
13. Phân biệt conformal prediction với OOD detection.
14. Chọn threshold theo mục tiêu false positive rate.
15. Tính AUROC, AUPR, FPR@95TPR và selective risk.
16. Thiết kế ID/OOD validation splits không gây leakage.
17. Viết PyTorch code để tính confidence và energy scores.
18. Đánh giá OOD theo near/far shifts, corruption và subgroup.
19. Xây dựng reject option và quy trình chuyển mẫu không chắc chắn cho người xử lý.
20. Thiết kế benchmark OOD có thể tái lập và phù hợp vận hành.

## 2. In-distribution và out-of-distribution

Gọi phân phối dữ liệu huấn luyện là \(P_{train}(x,y)\), còn phân phối vận hành là \(P_{test}(x,y)\). Một mẫu được xem là in-distribution nếu nó phù hợp với phạm vi phân phối mà mô hình được huấn luyện và đánh giá để xử lý. Một mẫu OOD nằm ngoài phạm vi đó theo định nghĩa của bài toán.

Trong phân loại đóng (closed-set classification), tập nhãn \(\mathcal Y_{ID}\) được xác định trước. Mô hình phải dự đoán một lớp trong tập này. Khi gặp một đối tượng thuộc lớp chưa có trong \(\mathcal Y_{ID}\), classifier thông thường vẫn chọn lớp có logit lớn nhất trừ khi hệ thống có cơ chế reject/OOD riêng.

### 2.1. Phân phối không chỉ là danh sách lớp

Hai tập dữ liệu có cùng lớp nhưng khác camera, ánh sáng, ngôn ngữ, cảm biến hoặc cách tiền xử lý vẫn có thể khác phân phối. Ngược lại, một mẫu thuộc lớp chưa biết có thể trông rất giống các lớp đã biết ở mức pixel hoặc embedding.

Vì vậy, cần xác định OOD theo mục tiêu triển khai: khác nguồn dữ liệu, khác điều kiện thu thập, khác lớp ngữ nghĩa hay nằm ngoài giới hạn kỹ thuật của cảm biến.

### 2.2. Phân loại ID/OOD phụ thuộc phạm vi hệ thống

Một ảnh mèo có thể là ID trong classifier thú cưng, nhưng là OOD trong hệ thống chỉ nhận diện linh kiện công nghiệp. OOD không phải thuộc tính tuyệt đối của một mẫu; nó phụ thuộc label space, data domain và mục đích sử dụng.

## 3. Các dạng distribution shift

### 3.1. Covariate shift

Covariate shift xảy ra khi phân phối input thay đổi:

\[
P_{train}(x)\ne P_{test}(x),
\]

trong khi quan hệ có điều kiện giữa nhãn và input được giả định gần như giữ nguyên:

\[
P_{train}(y|x)\approx P_{test}(y|x).
\]

Ví dụ: ảnh cùng loại sản phẩm nhưng chụp bằng camera khác, độ sáng khác hoặc độ phân giải khác.

### 3.2. Label shift

Label shift xảy ra khi prior của nhãn thay đổi:

\[
P_{train}(y)\ne P_{test}(y),
\]

trong khi \(P(x|y)\) được giả định gần ổn định. Ví dụ tỷ lệ các loại lỗi máy trong sản xuất thay đổi theo mùa.

### 3.3. Concept shift

Concept shift xảy ra khi quan hệ giữa input và nhãn thay đổi:

\[
P_{train}(y|x)\ne P_{test}(y|x).
\]

Ví dụ tiêu chuẩn phân loại hoặc định nghĩa nhãn được cập nhật. Chỉ phát hiện input bất thường không đủ để giải quyết loại shift này.

### 3.4. Semantic OOD

Semantic OOD thường chỉ các mẫu thuộc lớp hoặc khái niệm không có trong tập nhãn đã biết. Ví dụ classifier được huấn luyện để nhận diện chó, mèo và chim nhưng nhận đầu vào là xe đạp.

### 3.5. Near-OOD và far-OOD

- **Near-OOD:** Khác lớp nhưng có đặc trưng gần ID, ví dụ các loài động vật gần nhau về hình dạng.
- **Far-OOD:** Khác biệt rõ rệt, ví dụ classifier ảnh động vật nhận một ảnh vệ tinh.

Far-OOD thường dễ phát hiện hơn. Một benchmark chỉ dùng far-OOD có thể đánh giá quá lạc quan về khả năng vận hành.

## 4. OOD detection khác domain generalization

OOD detection trả lời câu hỏi: đầu vào có đủ phù hợp với phạm vi mà mô hình biết để hệ thống chấp nhận dự đoán hay không?

Domain generalization hướng tới duy trì hiệu năng dự đoán khi domain thay đổi, kể cả khi hệ thống không reject đầu vào. Domain adaptation dùng dữ liệu từ domain đích để điều chỉnh mô hình.

Một hệ thống có thể:
- Phát hiện một số mẫu OOD nhưng không phân loại đúng chúng.
- Duy trì accuracy tốt trên domain mới nhưng không có OOD score đáng tin cậy.
- Vừa phát hiện shift vừa chuyển mẫu khó cho người xử lý.

Không nên xem OOD detection là giải pháp tự động cho mọi loại distribution shift.

## 5. Confidence score là gì?

Classifier với K lớp thường tạo logits:

\[
z(x)=(z_1(x),\ldots,z_K(x)).
\]

Softmax chuyển logits thành một vector tổng bằng 1:

\[
p_k(x)=
\frac{\exp(z_k(x))}
{\sum_{j=1}^{K}\exp(z_j(x))}.
\]

Dự đoán thường là:

\[
\hat y=\arg\max_k p_k(x).
\]

Một confidence score phổ biến là maximum softmax probability:

\[
C_{MSP}(x)=\max_k p_k(x).
\]

MSP cao nghĩa lớp được chọn có xác suất softmax lớn nhất. Nó không trực tiếp biểu thị xác suất mẫu là ID.

### 5.1. Softmax luôn phân phối xác suất trên lớp đã biết

Softmax được chuẩn hóa trên K lớp hiện có. Nếu input thuộc lớp hoàn toàn mới, mô hình vẫn phải phân chia tổng xác suất 1 cho các lớp đã biết. Vì vậy, một lớp có thể nhận 0.99 dù mọi lớp trong tập nhãn đều không phù hợp.

### 5.2. Logits không phải xác suất

Logits là điểm số chưa chuẩn hóa. Softmax tạo ra phân phối xác suất tương đối từ logits, nhưng không bảo đảm xác suất đó đã calibrated. Nhân tất cả logits với một hệ số dương có thể làm softmax sắc hơn hoặc phẳng hơn mà không thay đổi argmax.

### 5.3. Confidence không phải xác suất đúng

Một model có MSP 0.95 không nhất thiết đúng 95% trên mẫu đó. Ý nghĩa xác suất chỉ có thể đánh giá ở mức tập hợp: trong nhóm dự đoán có confidence gần 0.95, tỷ lệ đúng có gần 95% hay không.

## 6. Vì sao mô hình tự tin với dữ liệu lạ?

Mạng nơ-ron thường được tối ưu trên training distribution và không nhất thiết được ràng buộc hành vi ngoài phân phối. Các vùng input ngoài dữ liệu huấn luyện có thể tạo activation lớn hoặc logits chênh lệch mạnh.

Các nguyên nhân thường gặp:
- Cross-entropy chỉ yêu cầu phân biệt lớp trên dữ liệu train.
- Mạng có thể extrapolate không đáng tin cậy ngoài vùng dữ liệu đã thấy.
- Feature representation có thể đưa mẫu OOD gần một lớp ID.
- Softmax chuẩn hóa tương đối giữa các lớp hiện có, không có lớp reject mặc định.
- Dataset bias khiến model dựa vào background hoặc shortcut.
- Distribution shift có thể làm một số logits tăng bất thường.

### 6.1. Ví dụ trực quan

Một classifier nhận diện các loại hoa được huấn luyện trên ảnh nền tự nhiên. Khi nhận ảnh một chiếc lá với nền tương tự, model có thể dự đoán một loại hoa với MSP rất cao. Điểm confidence cao chỉ cho biết một lớp thắng các lớp còn lại theo logits, không chứng minh đầu vào là hoa.

### 6.2. Overconfidence và OOD là hai vấn đề liên quan nhưng khác nhau

Overconfidence có thể xảy ra trên ID khi model dự đoán sai nhưng xác suất quá cao. OOD model có thể dự đoán sai hoặc đôi khi vẫn đưa ra điểm uncertainty cao. Cần đánh giá cả calibration trên ID lẫn khả năng phân biệt ID/OOD.

## 7. Calibration và giới hạn của calibration

Một classifier calibrated nếu trong nhóm dự đoán có confidence khoảng q, tỷ lệ dự đoán đúng xấp xỉ q:

\[
P(\hat y=y\mid C(x)\approx q)\approx q.
\]

Calibration là thuộc tính thống kê của một tập mẫu và phân phối cụ thể, không phải bảo đảm cho từng sample.

### 7.1. Reliability diagram

Chia predictions thành các bins theo confidence. Với mỗi bin:
- Tính mean confidence.
- Tính empirical accuracy.
- Vẽ hai giá trị để so sánh.

Nếu điểm nằm gần đường chéo, calibration trên các bins đó tốt hơn.

### 7.2. Expected Calibration Error (ECE)

Một dạng ECE:

\[
ECE=
\sum_{b=1}^{B}
\frac{|S_b|}{N}
\left|
acc(S_b)-conf(S_b)
\right|.
\]

Trong đó \(S_b\) là tập predictions thuộc bin b. ECE phụ thuộc số bins, cách chia bins và sample size; nó không phải thước đo hoàn hảo.

### 7.3. Brier score và negative log-likelihood

Brier score đo squared error giữa predicted probability vector và one-hot target:

\[
BS=\frac{1}{N}\sum_i\sum_{k=1}^{K}
(p_{ik}-\mathbf 1[y_i=k])^2.
\]

Negative log-likelihood:

\[
NLL=-\frac{1}{N}\sum_i\log p_{i,y_i}.
\]

Hai metric này đánh giá chất lượng xác suất trên labeled evaluation data. Chúng không trực tiếp đo khả năng phát hiện OOD.

### 7.4. Calibration trên ID không bảo đảm calibration trên OOD

Temperature scaling hoặc các phương pháp calibration có thể cải thiện reliability trên validation ID. Khi phân phối thay đổi, quan hệ confidence–accuracy cũng có thể thay đổi. Không được suy ra OOD detection tốt chỉ từ ECE thấp trên ID.

## 8. Aleatoric và epistemic uncertainty

### 8.1. Aleatoric uncertainty

Aleatoric uncertainty đến từ tính mơ hồ hoặc nhiễu vốn có trong dữ liệu:
- Ảnh mờ hoặc bị che.
- Âm thanh nhiều nguồn chồng lấp.
- Nhãn do con người bất đồng.
- Cảm biến có nhiễu đo lường.

Thêm dữ liệu cùng chất lượng không nhất thiết loại bỏ được bất định này.

### 8.2. Epistemic uncertainty

Epistemic uncertainty phản ánh giới hạn kiến thức của mô hình hoặc bất định về tham số/representation. Nó có thể giảm khi có thêm dữ liệu phù hợp và mô hình học tốt hơn.

### 8.3. Liên hệ với OOD

OOD thường làm tăng epistemic uncertainty, nhưng không phải lúc nào cũng vậy. Mô hình có thể rất tự tin trên một vùng OOD do extrapolation hoặc shortcut. Aleatoric uncertainty cũng có thể cao trên ID khó. Vì vậy, không có một uncertainty score nào tự động tương đương OOD detector.

## 9. Quy trình OOD detection tổng quát

Một hệ thống OOD detection thường gồm:

1. Xác định rõ ID scope và các loại OOD cần phát hiện.
2. Huấn luyện predictor trên training ID.
3. Chọn một hoặc nhiều OOD scoring methods.
4. Tính score trên ID validation và OOD validation/proxy data.
5. Chọn threshold theo mục tiêu vận hành.
6. Đánh giá trên test splits độc lập.
7. Theo dõi score distributions sau triển khai.
8. Định nghĩa hành động khi mẫu bị reject.

OOD score nên có quy ước rõ. Trong bài này, score lớn hơn được xem là nghiêng về OOD. Với MSP, dùng \(1-C_{MSP}\) để đổi chiều.

### 9.1. Không có detector hoàn hảo

Các detector thường khai thác tín hiệu khác nhau: output probabilities, logit scale, feature geometry, density hoặc model disagreement. Một detector có thể tốt với far-OOD nhưng kém với near-OOD. Benchmark cần chứa các loại shift gần với môi trường triển khai.

## 10. Maximum Softmax Probability (MSP)

MSP là baseline đơn giản và rẻ:

\[
C_{MSP}(x)=\max_k p_k(x).
\]

Để score lớn biểu thị OOD:

\[
S_{MSP}(x)=1-C_{MSP}(x).
\]

Mẫu có MSP thấp sẽ có OOD score cao.

### 10.1. Ưu điểm

- Dễ tính từ logits.
- Không cần huấn luyện thêm detector.
- Không cần dữ liệu OOD để fit tham số.
- Là baseline cần có trong benchmark.

### 10.2. Hạn chế

- Softmax có thể rất sắc trên OOD.
- Temperature và logit scale ảnh hưởng score.
- Near-OOD thường khó phân biệt với ID.
- Model có thể dựa vào shortcut làm confidence sai.
- MSP không mô tả feature distance hay uncertainty về parameters.

### 10.3. Khi nào dùng?

MSP phù hợp làm baseline và có thể đủ cho một số ứng dụng có OOD rất khác biệt. Trước khi triển khai, cần đo false rejection trên ID và miss rate trên OOD đại diện.

## 11. Predictive entropy

Entropy của softmax distribution:

\[
H(p(x))=
-\sum_{k=1}^{K}p_k(x)\log p_k(x).
\]

Entropy cao biểu thị xác suất phân tán trên nhiều lớp; entropy thấp biểu thị phân phối tập trung vào một vài lớp.

### 11.1. OOD score

Có thể dùng trực tiếp entropy làm OOD score vì score cao biểu thị uncertainty cao.

### 11.2. Hạn chế

Một OOD sample có thể tạo logits rất lệch và entropy thấp. Một ID sample khó hoặc có nhãn mơ hồ có thể có entropy cao. Do đó entropy là tín hiệu hữu ích nhưng không phải detector phổ quát.

### 11.3. So sánh với MSP

MSP chỉ xem xác suất lớn nhất; entropy xét toàn bộ phân phối. Hai score có thể xếp hạng các samples khác nhau, đặc biệt khi nhiều lớp còn lại có xác suất nhỏ nhưng không đồng đều.

## 12. Logit margin

Sắp xếp logits thành \(z_{(1)}\ge z_{(2)}\ge\cdots\). Margin:

\[
M(x)=z_{(1)}-z_{(2)}.
\]

Margin lớn nghĩa lớp đứng đầu cách lớp thứ hai xa hơn. Có thể dùng \(S_{margin}=-M(x)\) làm OOD score, hoặc dùng margin của probabilities.

### 12.1. Ý nghĩa

Margin đo độ tách giữa hai lớp đứng đầu, trong khi entropy đo độ phân tán toàn bộ distribution. Margin không phản ánh mức tuyệt đối của logits.

### 12.2. Hạn chế

Nếu tất cả logits đều rất thấp nhưng chênh lệch top-1/top-2 lớn, margin vẫn có thể lớn. Vì vậy margin cũng có thể tự tin sai với OOD.

## 13. Energy-based OOD score

Từ logits z, energy score ở temperature T:

\[
E_T(x)=
-T\log\sum_{k=1}^{K}
\exp\left(\frac{z_k(x)}{T}\right).
\]

Theo quy ước thường dùng, ID samples có energy thấp hơn (thường âm hơn), còn OOD samples có energy cao hơn. Vì vậy E_T có thể được dùng làm OOD score trực tiếp.

### 13.1. Khác MSP ở điểm nào?

MSP chỉ phụ thuộc softmax probabilities, vốn bất biến nếu cộng cùng một hằng số vào mọi logits. Energy giữ thông tin về logit scale tổng thể. Điều này có thể giúp phân biệt một số OOD samples mà MSP không tách tốt.

### 13.2. Temperature

T ảnh hưởng cách tổng hợp logits. Temperature không được chọn tùy ý dựa trên test performance. Có thể tune trên validation protocol và báo rõ.

### 13.3. Giới hạn

Energy vẫn là score từ classifier; nó không tạo ra mô hình xác suất đầy đủ của input distribution. Nếu logits ngoài phân phối không có hành vi phù hợp, energy cũng thất bại. Cần đánh giá trên nhiều OOD sources.

## 14. ODIN: temperature scaling và input perturbation

ODIN kết hợp temperature scaling với một perturbation nhỏ theo gradient input nhằm làm tăng sự phân biệt giữa ID và OOD trong một số thiết lập.

Ý tưởng tổng quát:
1. Chia logits cho temperature lớn hơn 1 trước softmax.
2. Tính gradient của log probability lớp dự đoán theo input.
3. Tạo perturbation nhỏ theo hướng làm tăng confidence của lớp dự đoán.
4. Tính lại confidence trên input đã perturb.

### 14.1. Vì sao có thể hữu ích?

Temperature làm thay đổi độ sắc của softmax; perturbation có thể làm ID samples phản ứng khác OOD samples trong một số models/datasets.

### 14.2. Giới hạn

- Cần forward/backward bổ sung.
- Phụ thuộc preprocessing, input scale và perturbation magnitude.
- Không bảo đảm hiệu quả trên mọi kiến trúc hoặc modality.
- Có thể nhạy với near-OOD và adaptive inputs.
- Không nên xem perturbation là phép sửa input cho prediction task.

ODIN cần được benchmark như một detector cụ thể, với hyperparameters được chọn trên validation.

## 15. Feature-space distance: Mahalanobis và k-nearest neighbors

Một cách tiếp cận là xem feature representation của ID samples tạo thành các vùng trong embedding space. Mẫu xa các vùng này có thể là OOD.

### 15.1. Mahalanobis distance

Giả sử feature của lớp c có mean \(\mu_c\) và shared covariance \(\Sigma\). Distance:

\[
d_c^2(h)=
(h-\mu_c)^T\Sigma^{-1}(h-\mu_c).
\]

OOD score:

\[
S_{Mah}(x)=\min_c d_c^2(h(x)).
\]

Score lớn nghĩa feature xa các class clusters hơn.

### 15.2. Ước lượng thống kê

Mean và covariance được ước lượng từ training ID features. Covariance trong không gian chiều cao có thể singular hoặc nhiễu; cần regularization, shrinkage hoặc dimensionality reduction.

### 15.3. kNN distance

Lưu embeddings của training ID. Với feature mới, tính khoảng cách tới k nearest neighbors; khoảng cách trung bình hoặc khoảng cách tới neighbor thứ k có thể làm OOD score.

### 15.4. Hạn chế

Feature space có thể không phản ánh đúng semantic similarity. Embeddings có thể collapse hoặc gom các OOD samples gần ID. Distance methods cũng phụ thuộc normalization, layer được chọn và density của training data.

## 16. Density và likelihood-based methods

Generative models có thể ước lượng likelihood hoặc density của input:

\[
p_\theta(x).
\]

Một trực giác ban đầu là mẫu có likelihood thấp có thể là OOD. Tuy nhiên, likelihood cao không luôn đồng nghĩa mẫu thuộc semantic ID distribution.

### 16.1. Background statistics

Generative model có thể ưu tiên các đặc trưng low-level như texture, background hoặc pixel statistics. Một dataset OOD có cấu trúc đơn giản có thể có likelihood cao hơn ID phức tạp.

### 16.2. Likelihood ratio

Một số phương pháp so sánh likelihood của input với likelihood của một background/reference model hoặc dùng feature-level statistics để giảm ảnh hưởng yếu tố không liên quan tới semantics.

### 16.3. Kết luận

Không dùng raw likelihood làm OOD detector mà không benchmark trên ID, near-OOD và far-OOD. Cần kiểm tra score có phản ánh nội dung/task semantics hay chỉ low-level complexity.

## 17. Ensembles và Monte Carlo dropout

### 17.1. Deep ensembles

Huấn luyện nhiều models với initialization hoặc data order khác nhau. Mỗi model tạo predictive distribution riêng. Có thể lấy trung bình probabilities:

\[
\bar p(y|x)=
\frac{1}{M}\sum_{m=1}^{M}p_{\theta_m}(y|x).
\]

Ensemble disagreement hoặc mutual information có thể làm uncertainty score.

### 17.2. Monte Carlo dropout

Giữ dropout active trong nhiều stochastic forward passes khi inference. Mỗi pass tạo một predictive distribution; trung bình các distributions để ước lượng prediction và uncertainty.

### 17.3. Predictive entropy và expected entropy

Predictive entropy:

\[
H[\bar p]=-\sum_k\bar p_k\log\bar p_k.
\]

Expected entropy:

\[
\mathbb E[H[p_m]]
=
\frac1M\sum_m
\left(-\sum_kp_{m,k}\log p_{m,k}\right).
\]

Mutual information estimate:

\[
MI=H[\bar p]-\mathbb E[H[p_m]].
\]

MI thường được dùng như tín hiệu epistemic uncertainty; predictive entropy kết hợp cả bất định do ambiguity và model disagreement.

### 17.4. Hạn chế

- Tốn compute và memory.
- Các models có thể mắc cùng shortcut.
- Dropout uncertainty phụ thuộc vị trí/rate dropout.
- Ensemble disagreement không bảo đảm phát hiện mọi OOD.
- Cần đánh giá cost-quality trade-off.

## 18. Conformal prediction không đồng nghĩa OOD detection

Conformal prediction xây dựng prediction sets với bảo đảm coverage marginal dưới giả định exchangeability giữa calibration samples và future ID samples.

Một prediction set có thể chứa:
- Một lớp nếu model đủ chắc chắn.
- Nhiều lớp nếu dữ liệu mơ hồ.
- Rỗng nếu thresholding rule không có lớp nào đạt tiêu chí, tùy phương pháp.

### 18.1. Coverage guarantee

Bảo đảm conformal thường áp dụng cho dữ liệu exchangeable với calibration set. Nếu input là OOD và exchangeability không còn, coverage guarantee không tự động còn đúng.

### 18.2. Prediction set lớn

Set lớn có thể báo model khó phân biệt các lớp. Nhưng set lớn không chứng minh sample OOD; một ID sample khó cũng có thể tạo set lớn.

### 18.3. Kết hợp với reject option

Có thể dùng conformal set size, empty-set rate hoặc nonconformity score như một tín hiệu reject. Tuy nhiên, nếu mục tiêu là OOD detection, vẫn cần benchmark ID/OOD riêng và không diễn giải conformal coverage như OOD guarantee.

## 19. Calibration methods: temperature scaling

Temperature scaling chia logits cho scalar T dương:

\[
p_k^{(T)}(x)=
\operatorname{softmax}(z(x)/T)_k.
\]

T thường được fit bằng cách minimize NLL trên validation ID labels.

### 19.1. Tác dụng

- T>1 thường làm phân phối mềm hơn.
- T<1 thường làm phân phối sắc hơn.
- Argmax prediction không đổi với T dương.
- Có thể cải thiện calibration mà không thay đổi class predictions.

### 19.2. Không biến classifier thành OOD detector

Temperature scaling điều chỉnh confidence calibration trên validation distribution. Nó không thêm một lớp OOD hay học ranh giới ID/OOD.

### 19.3. Fit đúng split

Fit T trên validation ID độc lập với training. Không fit T trên test. Nếu validation không đại diện deployment, calibration có thể suy giảm khi triển khai.

## 20. Chọn threshold cho OOD detection

Giả sử OOD score S(x) lớn hơn nghĩa là nghi OOD. Reject mẫu nếu:

\[
S(x)\ge\tau.
\]

Threshold tau điều khiển trade-off giữa:
- False positives: ID bị reject nhầm.
- False negatives: OOD được chấp nhận nhầm.

### 20.1. Chọn theo ID false positive rate

Nếu mục tiêu chỉ reject tối đa alpha tỷ lệ ID validation, có thể chọn tau là quantile \(1-\alpha\) của ID validation scores:

\[
\tau=Q_{1-\alpha}(S_{ID,val}).
\]

Ví dụ alpha=0.01 thì tau gần percentile 99 của ID scores. Đây là empirical threshold; tỷ lệ thực tế trên deployment chỉ gần mục tiêu nếu validation đại diện và đủ lớn.

### 20.2. Chọn theo chi phí nghiệp vụ

False accept OOD và false reject ID có thể có chi phí khác nhau. Trong kiểm tra an toàn, bỏ sót OOD có thể rất đắt; trong hệ thống hỗ trợ sáng tạo, reject ID quá nhiều có thể làm giảm trải nghiệm.

Chọn threshold bằng validation và cost matrix đã xác định trước.

### 20.3. Không tune threshold trên test

Test dùng để đánh giá threshold đã chọn. Nếu xem test results rồi điều chỉnh tau, test đã trở thành validation và kết quả cuối bị optimistic bias.

### 20.4. OOD validation có đại diện không?

Nếu dùng proxy OOD validation, threshold có thể tối ưu cho các nguồn OOD đó nhưng không tổng quát sang loại shift khác. Nên có nhiều OOD sources và báo rõ threshold được chọn theo ID FPR hay theo một validation mixture.

## 21. Metrics cho OOD detection

Cần quy ước OOD là positive class và score càng cao càng nghi OOD.

### 21.1. AUROC

AUROC đo khả năng xếp hạng một OOD sample cao hơn một ID sample. Nó ít phụ thuộc threshold cụ thể, nhưng không cho biết operating point phù hợp triển khai.

### 21.2. AUPR

AUPR tóm tắt precision-recall. Cần nói rõ OOD-positive hay ID-positive. AUPR phụ thuộc prevalence của positive class, nên tỷ lệ ID/OOD trong benchmark ảnh hưởng kết quả.

### 21.3. FPR@95TPR

Chọn threshold sao cho OOD true positive rate đạt 95%, sau đó đo tỷ lệ ID bị nhầm là OOD. FPR càng thấp càng tốt. Nếu benchmark ít OOD samples, estimate TPR và threshold có thể nhiễu.

### 21.4. Accuracy không đủ

Một detector có thể có accuracy cao khi benchmark chứa rất nhiều ID và rất ít OOD, ngay cả khi nó bỏ sót phần lớn OOD. Hãy báo AUROC, AUPR, FPR@95TPR và confusion matrix ở threshold vận hành.

### 21.5. OSCR

Open Set Classification Rate xem xét đồng thời khả năng phân loại đúng ID samples được chấp nhận và khả năng reject OOD. Nó hữu ích khi hệ thống phải vừa phân loại ID vừa phát hiện unknown classes.

## 22. Selective prediction và risk-coverage

Selective classifier có quyền abstain/reject thay vì luôn dự đoán. Với confidence score C(x), có thể chỉ chấp nhận mẫu nếu C(x)≥tau.

Coverage:

\[
Coverage(\tau)=
P(C(x)\ge\tau).
\]

Selective risk:

\[
Risk(\tau)=
P(\hat y\ne y\mid C(x)\ge\tau).
\]

### 22.1. Risk-coverage curve

Tăng threshold thường giảm coverage nhưng có thể giảm error trong nhóm được chấp nhận. Đường risk-coverage cho biết chất lượng khi hệ thống từ chối nhiều hay ít mẫu.

### 22.2. Khác OOD detection

Selective prediction thường reject các dự đoán không đáng tin, gồm cả ID samples khó. OOD detection tập trung phân biệt ID và OOD. Hai mục tiêu có thể kết hợp nhưng không đồng nhất.

### 22.3. Chuyển người xử lý

Trong hệ thống rủi ro cao, mẫu bị reject có thể được chuyển cho chuyên gia hoặc quy trình kiểm tra bổ sung. Cần đo tỷ lệ chuyển, thời gian xử lý và tỷ lệ lỗi sau human review.

## 23. PyTorch: tính MSP, entropy, margin và energy

Đoạn code nhận logits có shape (B,K). OOD scores được quy ước lớn hơn là nghi OOD.

```python
import torch
import torch.nn.functional as F

def compute_ood_scores(logits, temperature=1.0):
    if temperature <= 0:
        raise ValueError("temperature must be positive")

    scaled_logits = logits / temperature
    log_probs = F.log_softmax(scaled_logits, dim=-1)
    probs = log_probs.exp()

    msp = probs.max(dim=-1).values
    entropy = -(probs * log_probs).sum(dim=-1)

    top2 = scaled_logits.topk(k=2, dim=-1).values
    margin = top2[:, 0] - top2[:, 1]

    energy = -temperature * torch.logsumexp(
        scaled_logits,
        dim=-1,
    )

    return {
        "msp": msp,
        "msp_ood": 1.0 - msp,
        "entropy_ood": entropy,
        "margin_ood": -margin,
        "energy_ood": energy,
    }
```

Nếu classifier chỉ có một class, top-k margin không xác định; ví dụ giả định K≥2. MSP có chiều ID confidence, còn các keys có hậu tố _ood đều được định hướng score lớn là OOD.

## 24. PyTorch: temperature scaling trên validation ID

Ví dụ dùng scalar temperature học bằng NLL trên validation logits và labels. Validation phải độc lập với training; không dùng test labels.

```python
import torch.nn as nn
import torch.nn.functional as F

def fit_temperature(val_logits, val_labels, max_iter=50):
    log_temperature = nn.Parameter(
        torch.zeros((), device=val_logits.device)
    )
    optimizer = torch.optim.LBFGS(
        [log_temperature],
        lr=0.01,
        max_iter=max_iter,
    )

    def closure():
        optimizer.zero_grad()
        temperature = log_temperature.exp().clamp(1e-3, 1e3)
        loss = F.cross_entropy(
            val_logits / temperature,
            val_labels,
        )
        loss.backward()
        return loss

    optimizer.step(closure)
    return log_temperature.detach().exp()
```

Temperature scaling chỉ điều chỉnh logits để cải thiện NLL/calibration trên validation distribution. Sau khi fit, đánh giá lại trên một test split độc lập và đo OOD metrics riêng.

## 25. PyTorch: Mahalanobis score trên feature space

Đoạn code nhận features (B,D), class means (K,D) và inverse covariance/precision matrix (D,D). Precision nên được ước lượng từ training ID features với regularization.

```python
def mahalanobis_ood_score(features, class_means, precision):
    # features: (B, D), class_means: (K, D)
    diff = (
        features[:, None, :]
        - class_means[None, :, :]
    )

    distances = torch.einsum(
        "bkd,de,bke->bk",
        diff,
        precision,
        diff,
    )

    return distances.min(dim=1).values
```

Score là khoảng cách bình phương nhỏ nhất tới một class mean; score lớn hơn nghi OOD. Cần xác định feature layer, chuẩn hóa và covariance estimation trên train split. Nếu D lớn so với số samples, covariance cần regularization/shrinkage.

## 26. PyTorch: chọn threshold và đánh giá AUROC

Ví dụ sau dùng score lớn là OOD. Threshold được chọn từ ID validation scores để đạt empirical false positive rate mục tiêu. Test scores chỉ được dùng sau khi threshold đã cố định.

```python
import torch
import numpy as np
from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    confusion_matrix,
)

def choose_id_threshold(id_val_scores, target_fpr=0.01):
    if not 0.0 < target_fpr < 1.0:
        raise ValueError("target_fpr must be between 0 and 1")

    return torch.quantile(
        id_val_scores,
        1.0 - target_fpr,
    )

def evaluate_ood_scores(id_test_scores, ood_test_scores, threshold):
    id_scores = id_test_scores.detach().cpu().numpy()
    ood_scores = ood_test_scores.detach().cpu().numpy()

    scores = np.concatenate([id_scores, ood_scores])
    labels = np.concatenate([
        np.zeros(len(id_scores), dtype=np.int64),
        np.ones(len(ood_scores), dtype=np.int64),
    ])

    threshold_value = float(threshold.detach().cpu())
    predictions = (scores >= threshold_value).astype(np.int64)

    return {
        "auroc": roc_auc_score(labels, scores),
        "aupr_ood": average_precision_score(labels, scores),
        "confusion_matrix": confusion_matrix(
            labels,
            predictions,
        ),
        "id_false_positive_rate": predictions[:len(id_scores)].mean(),
        "ood_true_positive_rate": predictions[len(id_scores):].mean(),
    }
```

Code giả định ID validation và test scores có cùng hướng score, cùng cách preprocessing và threshold scalar. AUROC/AUPR cần có cả ID lẫn OOD test samples. Khi benchmark nhiều OOD sources, hãy báo metric theo từng source và aggregate rule rõ ràng.

## 27. Subgroup, modality và shift-specific evaluation

OOD detection có thể hoạt động khác nhau theo subgroup:
- Camera hoặc thiết bị.
- Site/nhà máy/bệnh viện.
- Điều kiện ánh sáng, thời tiết hoặc noise.
- Ngôn ngữ, độ dài văn bản hoặc miền chủ đề.
- Class và mức độ hiếm.
- Modality availability.

Một threshold toàn cục có thể reject một subgroup ID nhiều hơn các subgroup khác. Cần báo ID false positive rate theo subgroup và kiểm tra liệu khác biệt có đến từ data quality, coverage hoặc score distribution.

### 27.1. Near-OOD evaluation

Tạo OOD set có semantic similarity cao với ID labels. Ví dụ nếu ID gồm các loại chó, near-OOD có thể gồm loài thú gần nhau thay vì chỉ ảnh phong cảnh.

### 27.2. Corruption evaluation

Blur, noise, compression hoặc sensor drift có thể tạo covariate shift mà nhãn vẫn thuộc ID classes. Đừng tự động gán tất cả corrupted inputs là semantic OOD; cần xác định hệ thống muốn reject hay vẫn phải phân loại chúng.

### 27.3. Multimodal inputs

Nếu một modality bị thiếu hoặc sai alignment, detector có thể phản ánh missingness thay vì semantic OOD. Báo availability patterns, per-modality quality và combined score.

## 28. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| OOD có MSP rất cao | Softmax chỉ chuẩn hóa trên lớp ID | So entropy, energy và feature distance |
| ID khó bị reject nhiều | Threshold quá chặt hoặc ID uncertainty cao | Xem risk-coverage và subgroup FPR |
| AUROC cao nhưng vận hành kém | Operating threshold không phù hợp | Báo FPR/TPR tại threshold đã chọn |
| AUPR thay đổi mạnh giữa benchmarks | OOD prevalence khác nhau | Báo class prevalence và AUPR-positive class |
| Energy không tách ID/OOD | Logit scale không mang tín hiệu phù hợp | So score distributions và feature methods |
| Mahalanobis score bất ổn | Covariance singular hoặc feature scale lệch | Regularize covariance, kiểm tra layer |
| Likelihood cao trên OOD | Model học low-level statistics | Thử near-OOD và likelihood-ratio controls |
| Temperature scaling không giúp OOD | Calibration không đồng nghĩa detection | Đánh giá OOD AUROC/FPR độc lập |
| Ensemble vẫn tự tin sai | Models chia sẻ shortcut hoặc cùng training bias | Phân tích disagreement và OOD source |
| MC dropout gần như không đổi | Dropout không tác động representation quan trọng | Kiểm tra dropout placement/rate |
| Threshold tốt trên validation, xấu ở production | Validation không đại diện deployment | Theo dõi score drift và cập nhật validation |
| Conformal set lớn bị gọi là OOD | Nhầm ambiguity với distribution membership | Báo coverage và OOD metrics riêng |
| OOD detector thiên lệch subgroup | ID score distributions khác nhau theo nhóm | Báo subgroup FPR và calibration |
| Corruption bị reject quá nhiều | Detector nhầm degradation với semantic OOD | Xác định policy cho corrupted-but-valid inputs |

## 29. Thiết kế benchmark OOD có thể tái lập

Một benchmark tốt cần mô tả rõ ID scope và nguồn OOD.

### 29.1. Data splits

- Train ID: huấn luyện classifier và feature statistics.
- Validation ID: fit calibration/threshold theo protocol.
- Validation OOD: tune detector nếu phương pháp cần OOD examples.
- Test ID: đánh giá false positives và ID accuracy.
- Test OOD: đánh giá detection trên nguồn độc lập.

Không dùng test data để fit temperature, covariance, threshold hoặc chọn detector.

### 29.2. OOD source diversity

Có thể chia OOD thành:
- Near semantic OOD.
- Far semantic OOD.
- Domain-shifted ID-like data.
- Corrupted inputs.
- Missing/incomplete inputs.

Báo kết quả từng nhóm; aggregate score không được che giấu một nhóm khó.

### 29.3. Baselines

Nên so sánh ít nhất:
- MSP.
- Predictive entropy.
- Energy score.
- Một feature-distance method.
- Ensemble hoặc MC dropout nếu compute cho phép.
- Detector hiện có của hệ thống nếu có.

### 29.4. Metrics

Báo:
- AUROC.
- AUPR-OOD và prevalence.
- FPR@95TPR.
- ID accuracy trên accepted samples.
- Coverage và selective risk.
- Subgroup FPR.
- Latency và memory.

### 29.5. Repeated seeds và uncertainty

Chạy nhiều seeds khi huấn luyện lại detector/classifier. Với test sample hữu hạn, có thể bootstrap để ước lượng confidence interval. Nếu samples phụ thuộc cùng subject, session hoặc video, bootstrap theo independent unit.

### 29.6. Deployment protocol

Ghi:
- Score được tính ở layer nào.
- Temperature và threshold.
- Điều kiện reject.
- Hành động sau reject.
- Quy trình review/label lại.
- Monitoring score distributions và drift.
- Quy trình versioning khi cập nhật model.

## 30. Ví dụ thực tế: classifier ảnh sản phẩm

Một hệ thống nhận diện bốn nhóm sản phẩm: chai, hộp, túi và lon. Trong production, camera có thể gặp:
- Một sản phẩm thuộc lớp chưa biết.
- Ảnh chụp quá gần hoặc bị che.
- Camera mới với màu sắc khác.
- Ảnh không phải sản phẩm.
- Ảnh ID nhưng ánh sáng kém.

Một protocol hợp lý:
1. Huấn luyện classifier trên train ID.
2. Chọn temperature trên validation ID labels.
3. Tính MSP, entropy, energy và feature-distance baselines.
4. Tạo near-OOD bằng các sản phẩm chưa có trong bốn lớp.
5. Tạo far-OOD bằng ảnh ngoài domain sản phẩm.
6. Tạo corruption set riêng cho blur/lighting.
7. Chọn threshold theo ID FPR mục tiêu.
8. Báo AUROC, AUPR-OOD, FPR@95TPR, accepted-ID accuracy và subgroup FPR.
9. Chuyển mẫu reject sang human review thay vì gán tự động một lớp đã biết.

### 30.1. Diễn giải

Nếu energy phát hiện tốt far-OOD nhưng MSP thất bại, logit scale có thể mang thêm tín hiệu. Nếu cả hai thất bại với near-OOD, cần xem lại representation, training data và label scope. Nếu camera mới làm nhiều ID bị reject, đây có thể là domain shift cần adaptation hoặc calibration lại bằng dữ liệu đích được gán nhãn phù hợp.

## 31. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Softmax confidence

Một classifier có logits [8, 1, -2] cho một mẫu OOD. Vì sao softmax có thể cho confidence lớp đầu rất cao dù mẫu không thuộc bất kỳ lớp ID nào?

<details>
<summary>Đáp án bài 1</summary>

Softmax chỉ chuẩn hóa tương đối giữa các lớp đã biết và tổng xác suất luôn bằng 1. Nó không có lớp reject mặc định; logit lớp đầu vượt xa các lớp còn lại nên MSP cao dù input OOD.

</details>

### Bài 2 — MSP OOD score

MSP của một mẫu là 0.92. Tính OOD score theo quy ước 1−MSP và diễn giải.

<details>
<summary>Đáp án bài 2</summary>

OOD score = 1−0.92=0.08. Score thấp cho thấy classifier rất tự tin theo softmax; điều đó không chứng minh mẫu là ID.

</details>

### Bài 3 — Entropy

Một dự đoán có probabilities [0.5, 0.5, 0]. Entropy có lớn hơn dự đoán [0.98, 0.01, 0.01] không? Vì sao?

<details>
<summary>Đáp án bài 3</summary>

Có. Distribution [0.5,0.5,0] phân tán hơn nên entropy cao hơn. Entropy đo độ phân tán probability vector, không trực tiếp đo ID membership.

</details>

### Bài 4 — Calibration

ECE trên validation ID rất thấp. Có thể kết luận OOD detection tốt không?

<details>
<summary>Đáp án bài 4</summary>

Không. ECE đo calibration trên labeled ID validation. Cần đánh giá ID/OOD separability bằng AUROC, AUPR, FPR@95TPR và các test shifts độc lập.

</details>

### Bài 5 — Threshold

ID validation scores có percentile 99 bằng 0.73 và score lớn là OOD. Chọn threshold để đạt empirical ID FPR khoảng 1%.

<details>
<summary>Đáp án bài 5</summary>

Chọn tau=0.73 theo quantile 0.99. Reject khi score ≥0.73. Tỷ lệ thật trên deployment phụ thuộc validation representativeness và sample uncertainty.

</details>

### Bài 6 — FPR@95TPR

OOD detector đạt TPR=95% tại threshold 0.6, và 8% ID samples có score vượt threshold. FPR@95TPR là bao nhiêu?

<details>
<summary>Đáp án bài 6</summary>

FPR@95TPR=8%. Tức detector phát hiện 95% OOD nhưng reject nhầm 8% ID tại operating point đó.

</details>

### Bài 7 — Near-OOD và far-OOD

Vì sao chỉ dùng ảnh phong cảnh làm OOD cho classifier các loài chó có thể đánh giá quá lạc quan?

<details>
<summary>Đáp án bài 7</summary>

Phong cảnh là far-OOD, khác biệt rõ với ID. Các loài thú hoặc giống chó chưa thấy là near-OOD và thường khó phân biệt hơn. Benchmark cần nhiều mức semantic similarity.

</details>

### Bài 8 — Aleatoric và epistemic uncertainty

Ảnh ID bị mờ khiến hai lớp khó phân biệt. Đây nghiêng về loại uncertainty nào? Nếu một mẫu thuộc domain hoàn toàn mới, có thể xuất hiện loại nào?

<details>
<summary>Đáp án bài 8</summary>

Ảnh mờ có thể làm tăng aleatoric uncertainty do ambiguity/noise. Domain mới có thể làm tăng epistemic uncertainty, nhưng model vẫn có thể tự tin sai nên cần detector và evaluation riêng.

</details>

### Bài 9 — Conformal prediction

Prediction set có ba lớp cho một mẫu. Có thể kết luận mẫu OOD không?

<details>
<summary>Đáp án bài 9</summary>

Không. Set lớn thể hiện prediction ambiguity theo nonconformity score. ID sample khó cũng có thể tạo set lớn; conformal coverage guarantee dựa trên exchangeability và không tự đảm bảo OOD detection.

</details>

### Bài 10 — Thiết kế benchmark

Thiết kế benchmark cho classifier có 5 lớp ID. Nêu ít nhất ba loại OOD, bốn metrics và cách chọn threshold mà không dùng test leakage.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Dùng near semantic OOD, far OOD và domain-shifted/corrupted inputs. Báo AUROC, AUPR-OOD kèm prevalence, FPR@95TPR, ID accuracy trên accepted samples, subgroup FPR và latency. Chọn threshold từ ID validation theo target FPR hoặc từ validation mixture/cost objective đã định trước. Test ID/OOD chỉ dùng đánh giá cuối; không fit temperature, covariance hoặc threshold trên test.

</details>

## 32. Checklist trước khi triển khai OOD detection

- [ ] Đã định nghĩa ID scope và label space.
- [ ] Đã phân biệt covariate, label, concept và semantic shifts.
- [ ] Đã có near-OOD và far-OOD evaluation sources.
- [ ] Đã tách confidence, calibration và OOD score.
- [ ] Đã đo MSP, entropy và energy baselines.
- [ ] Đã xác định chiều score: lớn hơn nghĩa ID hay OOD.
- [ ] Đã fit temperature chỉ trên validation ID.
- [ ] Đã fit feature statistics chỉ trên training ID.
- [ ] Đã chọn threshold từ validation theo mục tiêu FPR/cost.
- [ ] Đã giữ test ID/OOD độc lập khỏi tuning.
- [ ] Đã báo AUROC, AUPR-OOD, FPR@95TPR.
- [ ] Đã báo ID accuracy và coverage sau reject.
- [ ] Đã đánh giá risk-coverage khi có selective prediction.
- [ ] Đã phân tích subgroup FPR và missingness patterns.
- [ ] Đã kiểm tra corrupted-but-valid inputs.
- [ ] Đã kiểm tra likelihood/feature scores trên nhiều OOD sources.
- [ ] Đã ghi uncertainty method và inference cost.
- [ ] Đã xác định hành động sau reject/human review.
- [ ] Đã lưu model, score config, threshold, splits và predictions.
- [ ] Đã thiết lập monitoring score drift và quy trình đánh giá lại.

## 33. Ghi nhớ cốt lõi

Softmax confidence là điểm tương đối giữa các lớp đã biết; nó không phải xác suất mẫu thuộc ID distribution. Vì softmax luôn chuẩn hóa trên label space hiện có, classifier có thể đưa ra confidence rất cao cho một mẫu OOD. Calibration đo sự phù hợp giữa confidence và accuracy trên một phân phối đánh giá, nhưng calibration tốt trên ID không bảo đảm khả năng phát hiện OOD.

MSP, entropy, margin, energy, ODIN và feature-distance methods khai thác những tín hiệu khác nhau. Ensembles và Monte Carlo dropout có thể cung cấp thêm uncertainty estimates; likelihood và conformal prediction có các giả định riêng, không nên đồng nhất với OOD detection. Không có score đơn lẻ nào phát hiện hoàn hảo mọi near-OOD, far-OOD và domain shifts.

Hãy định nghĩa OOD theo phạm vi ứng dụng, chọn threshold trên validation, giữ test độc lập và báo AUROC, AUPR, FPR@95TPR cùng coverage/selective risk. Đánh giá theo subgroup, corruption, missingness và chi phí triển khai. Với **AI_DEEP_LEARNING**, OOD detector nên là một phần của hệ thống quyết định có reject/review policy và monitoring, không phải một con số confidence được diễn giải như bảo đảm an toàn.
