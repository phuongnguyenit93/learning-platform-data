# Selective prediction và chuyển trường hợp không chắc chắn cho con người

Một mô hình dự đoán không phải lúc nào cũng nên tự động đưa ra kết quả. Khi đầu vào mơ hồ, dữ liệu khác phân phối huấn luyện hoặc hậu quả của sai lầm lớn, hệ thống có thể **từ chối dự đoán (abstention)** hoặc **chuyển trường hợp cho con người xem xét (human deferral)**. Cách làm này cho phép mô hình tự xử lý những trường hợp đủ tin cậy và dành nguồn lực chuyên gia cho các trường hợp khó.

Selective prediction bổ sung một cơ chế lựa chọn bên cạnh predictor: mô hình tạo dự đoán, một selection function quyết định có chấp nhận dự đoán hay không. Human deferral mở rộng cơ chế đó bằng một đường xử lý tiếp theo, trong đó reviewer đưa ra quyết định hoặc yêu cầu thêm thông tin. Chất lượng hệ thống vì thế cần được đánh giá đồng thời theo độ chính xác của các dự đoán được chấp nhận, tỷ lệ tự động xử lý, chi phí chuyển tuyến, chất lượng đánh giá của con người và rủi ro ở các nhóm dữ liệu khác nhau.

Bài học thuộc chương **Độ tin cậy mô hình** của mô-đun **AI_DEEP_LEARNING**, tập trung vào selective prediction và chuyển trường hợp không chắc chắn cho con người. Nội dung bao gồm uncertainty signals, calibration, risk–coverage analysis, chọn ngưỡng, quy trình human review và triển khai bằng PyTorch.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt confidence, uncertainty, calibration và reliability.
2. Giải thích selective prediction, abstention và human deferral.
3. Mô tả predictor kết hợp selection function.
4. Phân biệt aleatoric uncertainty, epistemic uncertainty và out-of-distribution risk.
5. Tính confidence từ maximum probability, margin và predictive entropy.
6. Đánh giá calibration bằng reliability diagram, ECE, Brier score và NLL.
7. Hiểu temperature scaling và giới hạn của calibration.
8. Tính coverage, selective risk, risk–coverage curve và AURC.
9. Chọn threshold theo mục tiêu rủi ro trên validation set.
10. Xây dựng chính sách chuyển tuyến theo mức độ không chắc chắn và tác động.
11. Thiết kế human review queue có ưu tiên, SLA và quy tắc khi quá tải.
12. Triển khai selective classifier và metric bằng PyTorch.
13. Đánh giá hệ thống theo nhóm, theo thời gian và dưới distribution shift.

## 2. Vì sao mô hình cần quyền từ chối dự đoán?

### 2.1. Dự đoán luôn có thể sai

Một classifier thường trả về lớp có xác suất dự đoán cao nhất:

\[
\hat{y}(x)=\arg\max_y p_\theta(y\mid x).
\]

Tuy nhiên, việc có một lớp đứng đầu không có nghĩa mô hình chắc chắn đúng. Ví dụ:

- Hai lớp có xác suất gần bằng nhau.
- Đầu vào bị mờ hoặc thiếu thông tin.
- Mẫu đến từ domain khác với dữ liệu huấn luyện.
- Mô hình chưa gặp pattern tương tự.
- Nhãn vốn có tính mơ hồ hoặc không nhất quán.

Nếu hệ thống luôn tự động chốt lớp đứng đầu, mọi trường hợp đều được xử lý như nhau dù độ tin cậy rất khác nhau.

### 2.2. Selective prediction

Selective prediction tách hai chức năng:

- **Predictor** \(f(x)\): tạo dự đoán.
- **Selection function** \(g(x)\): quyết định có chấp nhận dự đoán hay không.

Với selection nhị phân:

\[
g(x)\in\{0,1\},
\]

trong đó \(g(x)=1\) nghĩa là tự động chấp nhận; \(g(x)=0\) nghĩa là abstain hoặc chuyển sang quy trình khác.

Hệ thống chỉ công bố dự đoán tự động khi:

\[
g(x)=1.
\]

Nếu \(g(x)=0\), hệ thống có thể yêu cầu con người đánh giá, thu thập thêm dữ liệu hoặc trả trạng thái chưa đủ căn cứ.

### 2.3. Abstention và human deferral

Hai cách xử lý thường được phân biệt:

- **Abstention:** mô hình không đưa ra dự đoán cuối cùng cho mẫu đó.
- **Human deferral:** hệ thống chuyển mẫu cho reviewer có thẩm quyền để đưa ra quyết định tiếp theo.

Human deferral là một dạng selective system có tuyến xử lý bổ sung. Nếu không có reviewer, abstention có thể dẫn tới yêu cầu bổ sung dữ liệu hoặc từ chối xử lý.

### 2.4. Ví dụ

| Tình huống | Hành vi tự động | Hành vi khi không chắc chắn |
|---|---|---|
| Phân loại ảnh sản phẩm | Gán nhãn khi confidence đạt ngưỡng | Chuyển ảnh mờ hoặc lớp gần nhau cho reviewer |
| Kiểm tra tài liệu | Trích xuất trường rõ ràng | Yêu cầu người xác minh trường mâu thuẫn |
| Phân loại ticket | Tự định tuyến ticket phổ biến | Chuyển ticket hiếm hoặc có tác động lớn |
| Kiểm tra lỗi cảm biến | Cảnh báo khi pattern rõ | Yêu cầu kỹ thuật viên kiểm tra khi tín hiệu bất thường |
| Phân tích nội dung | Tự xử lý trường hợp rõ | Chuyển trường hợp nhạy cảm hoặc mơ hồ cho reviewer |

Ngưỡng và quy trình phụ thuộc vào chi phí của false positive, false negative, độ trễ và năng lực reviewer. Không có một confidence threshold phù hợp cho mọi ứng dụng.

## 3. Confidence, uncertainty và reliability

### 3.1. Confidence không phải xác suất đúng đã được bảo đảm

Trong classification, maximum softmax probability thường được dùng làm confidence:

\[
c(x)=\max_y p_\theta(y\mid x).
\]

Đây là điểm số do mô hình tạo ra. Nếu mô hình dự đoán confidence 0.95, điều đó không tự động có nghĩa 95% các dự đoán tương tự sẽ đúng. Cần kiểm tra calibration trên dữ liệu đại diện.

Một mô hình có thể rất tự tin nhưng sai, đặc biệt khi gặp distribution shift, shortcut features hoặc dữ liệu OOD.

### 3.2. Aleatoric uncertainty

Aleatoric uncertainty phản ánh tính bất định vốn có trong dữ liệu hoặc quan sát:

- Ảnh bị che khuất khiến hai lớp khó phân biệt.
- Âm thanh nền lấn át tín hiệu.
- Một mẫu có nhiều cách diễn giải hợp lý.
- Đo lường có nhiễu ngẫu nhiên.

Thêm dữ liệu huấn luyện không nhất thiết loại bỏ được loại bất định này. Có thể cần đo lường tốt hơn, nhiều modality hơn hoặc chuyển reviewer.

### 3.3. Epistemic uncertainty

Epistemic uncertainty phản ánh sự thiếu hiểu biết của mô hình về hàm dự đoán hoặc vùng dữ liệu:

- Ít ví dụ trong một vùng feature space.
- Mô hình chưa học đủ một nhóm pattern.
- Nhiều mô hình hoặc posterior samples đưa ra dự đoán khác nhau.

Có thể giảm epistemic uncertainty bằng dữ liệu có chất lượng và coverage phù hợp, hoặc bằng việc cải thiện mô hình. Ensemble, Bayesian approximation và MC dropout có thể cung cấp tín hiệu bất đồng.

### 3.4. Out-of-distribution risk

OOD input đến từ phân phối khác với phân phối huấn luyện. OOD detection cố gắng nhận diện trường hợp như vậy, nhưng không có một score đơn giản nào bảo đảm phát hiện mọi OOD.

Cần phân biệt:

- **Covariate shift:** phân phối input thay đổi.
- **Label/prior shift:** tỷ lệ lớp thay đổi.
- **Concept drift:** quan hệ giữa input và target thay đổi.
- **OOD:** input nằm ngoài vùng phân phối đã học theo một định nghĩa cụ thể.

Một mẫu OOD vẫn có thể có softmax confidence cao. Vì vậy, maximum probability không nên là cơ chế OOD detection duy nhất.

### 3.5. Reliability là thuộc tính của toàn hệ thống

Reliability không chỉ là confidence của một prediction. Nó còn phụ thuộc:

- Calibration có phù hợp với population hiện tại không.
- Selection policy có giữ risk trong giới hạn không.
- Reviewer có đủ năng lực và thời gian không.
- Hàng đợi có xử lý đúng các trường hợp ưu tiên không.
- Hệ thống có phát hiện drift và lỗi vận hành không.
- Kết quả có được giám sát theo nhóm và theo thời gian không.

## 4. Tạo uncertainty score cho classification

Không có một uncertainty score tốt nhất trong mọi bài toán. Có thể dùng một hoặc nhiều tín hiệu, sau đó đánh giá khả năng phân biệt đúng/sai và calibration trên validation.

### 4.1. Maximum softmax probability

Với xác suất lớp \(p_1,\ldots,p_C\):

\[
c_{\max}(x)=\max_{k=1,\ldots,C}p_k.
\]

Confidence thấp thường biểu thị mô hình phân vân giữa các lớp. Tuy nhiên, mô hình có thể cho xác suất cực đại cao trên OOD data.

### 4.2. Prediction margin

Gọi \(p_{(1)}\) và \(p_{(2)}\) là xác suất lớn nhất và lớn thứ hai:

\[
m(x)=p_{(1)}-p_{(2)}.
\]

Margin nhỏ nghĩa là hai lớp đứng đầu gần nhau. Margin bỏ qua phần xác suất của các lớp còn lại, nên có thể cho góc nhìn khác với entropy.

### 4.3. Predictive entropy

\[
H(p_\theta(y\mid x))
=
-\sum_{k=1}^{C}p_k\log p_k.
\]

Entropy cao biểu thị phân phối dự đoán phân tán. Entropy thấp biểu thị xác suất tập trung vào một vài lớp.

Với selection threshold, có thể dùng entropy thấp hơn ngưỡng để chấp nhận. Phải chú ý chiều score: confidence càng cao càng tốt, còn entropy càng thấp thường càng tốt.

### 4.4. Ensemble disagreement

Với \(M\) mô hình, mỗi mô hình dự đoán phân phối \(p_m(y\mid x)\). Mean predictive probability:

\[
\bar{p}(y\mid x)=\frac{1}{M}\sum_{m=1}^{M}p_m(y\mid x).
\]

Một tín hiệu bất đồng đơn giản là variance của xác suất hoặc tỷ lệ mô hình không đồng ý về lớp dự đoán.

Có thể phân rã bất định bằng mutual information:

\[
MI
=
H(\bar{p})
-
\frac{1}{M}\sum_{m=1}^{M}H(p_m).
\]

Giá trị lớn cho thấy các mô hình bất đồng đáng kể, thường được dùng như proxy cho epistemic uncertainty. Đây vẫn là xấp xỉ phụ thuộc cách tạo ensemble.

### 4.5. MC dropout

Giữ dropout hoạt động trong inference và chạy nhiều forward passes:

\[
p_m(y\mid x),\quad m=1,\ldots,M.
\]

Sau đó tổng hợp mean probability, variance hoặc entropy. Cần giữ BatchNorm ở chế độ eval nếu dùng dropout sampling, để tránh cập nhật running statistics không mong muốn.

### 4.6. Feature-space distance và OOD scores

Có thể đo khoảng cách embedding tới train distribution hoặc prototype:

- Nearest-neighbor distance.
- Mahalanobis distance.
- Density estimate.
- Energy score từ logits.
- Reconstruction error của representation model.

Các score này có thể bổ sung confidence nhưng cần validation trên cả in-distribution và OOD examples đại diện. Không nên diễn giải một distance threshold như bảo đảm an toàn nếu chưa kiểm tra domain shift thực tế.

## 5. Calibration: confidence có khớp với độ chính xác không?

### 5.1. Định nghĩa calibration

Một classifier được calibrated theo nghĩa top-label nếu trong các dự đoán có confidence gần \(p\), tỷ lệ đúng cũng gần \(p\):

\[
P(\hat{Y}=Y\mid C(X)=p)\approx p.
\]

Ví dụ, trong nhóm prediction có confidence khoảng 0.8, xấp xỉ 80% nên đúng trên population tương ứng.

Calibration là thuộc tính theo phân phối dữ liệu và cách gom nhóm. Mô hình calibrated trên validation không tự động calibrated sau khi dữ liệu production thay đổi.

### 5.2. Reliability diagram

Chia confidence thành các bins. Với bin \(B_b\):

\[
\operatorname{acc}(B_b)
=
\frac{1}{|B_b|}
\sum_{i\in B_b}\mathbb{1}(\hat{y}_i=y_i),
\]

\[
\operatorname{conf}(B_b)
=
\frac{1}{|B_b|}
\sum_{i\in B_b}c_i.
\]

Vẽ accuracy theo confidence. Mô hình lý tưởng nằm gần đường chéo \(y=x\). Nếu accuracy thấp hơn confidence, mô hình đang overconfident ở vùng đó.

### 5.3. Expected Calibration Error (ECE)

Một định nghĩa phổ biến:

\[
ECE=
\sum_{b=1}^{B}
\frac{|B_b|}{N}
\left|
\operatorname{acc}(B_b)
-
\operatorname{conf}(B_b)
\right|.
\]

ECE nhỏ hơn thường biểu thị calibration tốt hơn theo cách chia bins đã chọn. Tuy nhiên ECE phụ thuộc số bins, binning strategy và có thể che giấu sai lệch cục bộ.

Nên báo thêm reliability diagram, số lượng mẫu mỗi bin và các metric khác.

### 5.4. Brier score

Với one-hot target \(y_i\) và probability vector \(p_i\):

\[
\operatorname{Brier}
=
\frac{1}{N}
\sum_{i=1}^{N}
\sum_{k=1}^{C}(p_{ik}-y_{ik})^2.
\]

Brier score đánh giá chất lượng xác suất và kết hợp calibration với discrimination/resolution. Giá trị thấp hơn tốt hơn theo định nghĩa này.

### 5.5. Negative log-likelihood

\[
NLL=
-\frac{1}{N}
\sum_{i=1}^{N}\log p_\theta(y_i\mid x_i).
\]

NLL phạt mạnh khi mô hình gán xác suất rất thấp cho lớp đúng. Cần clamp xác suất khi triển khai số học để tránh log(0), nhưng không nên clamp quá lớn làm thay đổi đánh giá.

### 5.6. Temperature scaling

Với logits \(z\), temperature scaling tạo xác suất:

\[
p_T(y\mid x)
=
\operatorname{softmax}(z/T).
\]

- \(T>1\): phân phối mềm hơn.
- \(0<T<1\): phân phối sắc hơn.
- \(T=1\): giữ logits ban đầu.

T thường được fit trên validation set bằng cách tối thiểu hóa NLL. Temperature scaling không thay đổi argmax class trong classification chuẩn, nhưng điều chỉnh confidence.

Calibration cần được fit trên validation/calibration split độc lập với test. Nếu class imbalance hoặc subgroup calibration quan trọng, cần đánh giá theo lớp và nhóm, không chỉ một ECE toàn cục.

## 6. Selective prediction: coverage và selective risk

### 6.1. Coverage

Coverage là tỷ lệ mẫu mà hệ thống chấp nhận tự động:

\[
\boxed{
\phi(g)=\mathbb{E}[g(X)]
}
\]

Với tập đánh giá gồm \(N\) mẫu:

\[
\widehat{\phi}
=
\frac{1}{N}\sum_{i=1}^{N}g(x_i).
\]

Coverage cao nghĩa là mô hình tự xử lý nhiều mẫu hơn. Tuy nhiên coverage cao không tốt nếu risk của các mẫu được chấp nhận quá lớn.

### 6.2. Selective risk

Với loss \(\ell(f(x),y)\), selective risk là loss trung bình trên các mẫu được chấp nhận:

\[
\boxed{
R_{\mathrm{sel}}(g)
=
\frac{
\mathbb{E}[g(X)\ell(f(X),Y)]
}{
\mathbb{E}[g(X)]
}
}
\]

Nếu dùng classification error:

\[
\ell(f(x),y)=\mathbb{1}(\hat{y}(x)\ne y).
\]

Selective risk là tỷ lệ lỗi trong phần hệ thống tự động xử lý. Nếu không có mẫu nào được chấp nhận, risk không xác định; khi báo cáo cần ghi coverage bằng 0 và risk là N/A.

### 6.3. Risk–coverage curve

Thay đổi confidence threshold tạo nhiều điểm:

\[
(\operatorname{Coverage}(\tau),R_{\mathrm{sel}}(\tau)).
\]

Threshold cao thường giảm coverage và có thể giảm selective risk. Đường cong cho biết hệ thống đánh đổi bao nhiêu tự động hóa để đạt mức rủi ro nhất định.

Không nên chỉ báo một threshold. Risk–coverage curve cho phép so sánh chất lượng selection function trên nhiều mức coverage.

### 6.4. Area Under the Risk–Coverage Curve (AURC)

AURC tổng hợp risk trên nhiều mức coverage. Với đường cong rời rạc, có thể xấp xỉ diện tích bằng tổng hoặc quy tắc hình thang trên các điểm coverage tăng dần.

AURC thấp hơn thường tốt hơn khi so sánh trên cùng tập dữ liệu, loss và quy ước tính. Cần nêu cách tích phân và cách xử lý ties/coverage=0 vì các biến thể triển khai có thể khác nhau.

### 6.5. Coverage–risk target

Một hệ thống có thể có yêu cầu:

- Selective risk không vượt quá mức \(r_{\max}\).
- Coverage đạt ít nhất một mức mong muốn.
- Human review volume nằm trong năng lực xử lý.
- Một số nhóm có risk không vượt giới hạn riêng.

Đây là các yêu cầu khác nhau. Chọn threshold chỉ để đạt coverage mục tiêu mà không kiểm tra risk có thể khiến hệ thống tự động hóa quá mức.

## 7. Chọn threshold cho selection function

### 7.1. Quy tắc confidence threshold

Với confidence \(c(x)\), có thể đặt:

\[
g_\tau(x)=\mathbb{1}(c(x)\geq\tau).
\]

- Confidence cao hơn hoặc bằng \(\tau\): chấp nhận dự đoán.
- Confidence thấp hơn \(\tau\): abstain hoặc defer.

Threshold tăng thường làm coverage giảm. Risk trên phần còn lại cần được đo bằng validation data.

### 7.2. Chọn threshold theo target risk

Một quy trình thực dụng:

1. Train predictor trên train split.
2. Fit calibration trên validation/calibration split.
3. Tính confidence trên validation set.
4. Thử các threshold.
5. Chọn threshold có coverage cao nhất trong số threshold đạt target risk.
6. Khóa threshold và đánh giá một lần trên test set.

Nếu rủi ro là ràng buộc nghiêm ngặt, không nên chỉ dựa vào empirical risk point estimate. Cần tính confidence interval hoặc upper confidence bound cho error rate của accepted subset. Khi dữ liệu ít, threshold có thể cần bảo thủ hơn.

### 7.3. Threshold theo lớp

Một lớp hiếm hoặc có chi phí lỗi cao có thể cần threshold riêng:

\[
g(x)=\mathbb{1}(c(x,\hat{y})\geq\tau_{\hat{y}}).
\]

Threshold theo lớp có thể cải thiện risk ở một số lớp nhưng dễ overfit nếu lớp có ít validation samples. Cần đặt minimum sample requirements, shrinkage hoặc chính sách fallback.

### 7.4. Threshold theo nhóm

Có thể đánh giá threshold theo subgroup hoặc domain. Nếu một nhóm có confidence calibration kém, threshold chung có thể tạo risk khác biệt đáng kể.

Threshold riêng cần được xem xét về fairness, tính hợp pháp, cỡ mẫu và mục tiêu vận hành. Không được suy ra threshold từ test labels sau khi xem kết quả cuối.

### 7.5. Threshold theo cost

Nếu model có xác suất sai \(p_m(x)\) với loss \(L_m\), human review có cost vận hành \(C_r(x)\), và reviewer có xác suất sai \(p_h(x)\) với loss \(L_h\), có thể so sánh:

\[
C_{\mathrm{auto}}(x)=p_m(x)L_m,
\]

\[
C_{\mathrm{defer}}(x)
=
C_r(x)+p_h(x)L_h+C_{\mathrm{delay}}(x).
\]

Defer khi:

\[
C_{\mathrm{auto}}(x)>C_{\mathrm{defer}}(x).
\]

Đây là khung quyết định khái niệm; các xác suất và costs cần được ước lượng từ dữ liệu vận hành. Nếu human review không sẵn có hoặc reviewer quá tải, cần định nghĩa thêm fallback thay vì giả định mọi case đều được xử lý ngay.

## 8. Human deferral workflow

### 8.1. Quy trình đầu-cuối

Một workflow có thể gồm:

~~~text
             Incoming sample
                    │
                    ▼
              Model inference
                    │
           Prediction + uncertainty
                    │
                    ▼
             Selection policy
               /         \
          Accept           Defer
            │                │
            ▼                ▼
      Auto response      Review queue
                             │
                             ▼
                       Human reviewer
                             │
                    ┌────────┴────────┐
                    ▼                 ▼
                 Confirm          Correct / escalate
                    │                 │
                    └────────┬────────┘
                             ▼
                     Final decision + audit
~~~

Mỗi bước cần có timestamp, model version, selection policy version và trạng thái xử lý để có thể audit.

### 8.2. Payload chuyển cho reviewer

Một review item nên chứa đủ thông tin để reviewer đánh giá, nhưng chỉ gồm dữ liệu cần thiết:

- Input gốc hoặc đường dẫn có quyền truy cập.
- Model prediction và alternative classes nếu phù hợp.
- Confidence/uncertainty score và cách tính.
- Lý do defer, ví dụ low margin, OOD flag hoặc rule conflict.
- Metadata liên quan và provenance.
- Phiên bản model, preprocessing và policy.
- Thời hạn xử lý và mức ưu tiên.
- Nơi ghi nhận quyết định, lý do và evidence.

Không nên chỉ hiển thị một con số confidence mà thiếu bối cảnh. Cũng cần tránh trình bày prediction của model theo cách gây automation bias; reviewer phải có khả năng kiểm tra evidence độc lập.

### 8.3. Phân loại lý do defer

Có thể lưu reason codes:

- `LOW_CONFIDENCE`: confidence dưới ngưỡng.
- `LOW_MARGIN`: hai lớp đầu quá gần.
- `HIGH_ENTROPY`: predictive distribution phân tán.
- `ENSEMBLE_DISAGREEMENT`: các model không đồng ý.
- `OOD_SUSPECTED`: input có dấu hiệu ngoài phân phối.
- `QUALITY_FAILURE`: ảnh/audio/tín hiệu không đạt quality criteria.
- `RULE_CONFLICT`: model và business/safety rule mâu thuẫn.
- `HIGH_IMPACT`: trường hợp có hậu quả lớn cần người xác minh.

Reason code giúp phân tích nguyên nhân và cải thiện policy, nhưng không thay thế review thực tế.

### 8.4. Ưu tiên hàng đợi

Nếu review capacity hữu hạn, không phải case nào cũng có thể xử lý theo thứ tự đến trước. Có thể ưu tiên theo:

- Expected harm nếu model sai.
- Chênh lệch expected cost giữa auto và human.
- Thời hạn xử lý.
- Độ trễ hiện tại.
- Mức độ ảnh hưởng đến người dùng hoặc hệ thống.
- Khả năng giải quyết của reviewer chuyên môn.

Không nên ưu tiên chỉ theo confidence thấp nhất. Một case confidence rất thấp nhưng tác động nhỏ có thể ít khẩn cấp hơn case confidence vừa phải nhưng hậu quả sai lầm lớn.

### 8.5. Review capacity và overload

Gọi \(\lambda_d\) là số case defer trung bình đến mỗi đơn vị thời gian, và \(\mu_h\) là năng lực review trong cùng đơn vị. Nếu arrival rate kéo dài vượt capacity, queue sẽ tăng.

Cần theo dõi:

- Deferred cases per hour/day.
- Queue length và age.
- Median/p95 review latency.
- SLA breach rate.
- Reviewer utilization.
- Escalation rate.
- Tỷ lệ case cần thêm thông tin.

Khi queue quá tải, hệ thống cần fallback rõ: trì hoãn, yêu cầu thêm dữ liệu, chuyển sang reviewer khác hoặc tạm ngừng tự động hóa ở nhóm rủi ro. Không được âm thầm đổi threshold để đẩy thêm case sang auto mà không phê duyệt và đánh giá risk.

### 8.6. Human feedback loop

Kết quả review có thể hỗ trợ cải thiện hệ thống:

1. Lưu prediction, uncertainty và decision ban đầu.
2. Lưu kết quả reviewer cùng reason/evidence.
3. Kiểm tra nhãn và giải quyết disagreement nếu có.
4. Đưa mẫu vào candidate pool cho phân tích hoặc retraining.
5. Kiểm tra data leakage và quyền sử dụng trước khi dùng.
6. Đánh giá model/policy mới trên split độc lập.
7. Phê duyệt và version hóa trước deployment.

Không nên tự động coi mọi thao tác reviewer là ground truth hoàn hảo. Có thể có reviewer error, thiếu ngữ cảnh hoặc nhãn không nhất quán.

## 9. Calibration và uncertainty trong PyTorch

Ví dụ dưới đây dùng classifier trả về logits. Các hàm minh họa maximum probability, margin, entropy, ECE, Brier score, NLL và temperature scaling.

### 9.1. Tính uncertainty scores

~~~python
import torch
import torch.nn.functional as F


@torch.no_grad()
def classification_uncertainty(logits):
    probabilities = F.softmax(logits, dim=-1)

    top_values, top_indices = probabilities.topk(
        k=min(2, probabilities.shape[-1]),
        dim=-1,
    )

    confidence = top_values[:, 0]

    if probabilities.shape[-1] >= 2:
        margin = top_values[:, 0] - top_values[:, 1]
    else:
        margin = torch.ones_like(confidence)

    entropy = -(
        probabilities * probabilities.clamp_min(1e-12).log()
    ).sum(dim=-1)

    return {
        "probabilities": probabilities,
        "prediction": top_indices[:, 0],
        "confidence": confidence,
        "margin": margin,
        "entropy": entropy,
    }
~~~

Confidence và margin càng lớn thường càng dễ chấp nhận; entropy càng lớn thường biểu thị uncertainty cao. Các score này cần được kiểm tra với đúng task và validation distribution.

### 9.2. Expected Calibration Error

~~~python
@torch.no_grad()
def expected_calibration_error(logits, labels, n_bins=15):
    probabilities = F.softmax(logits, dim=-1)
    confidence, predictions = probabilities.max(dim=-1)
    accuracy = predictions.eq(labels).float()

    bin_edges = torch.linspace(
        0.0,
        1.0,
        n_bins + 1,
        device=logits.device,
    )

    ece = torch.zeros((), device=logits.device)
    bin_stats = []

    for bin_index in range(n_bins):
        lower = bin_edges[bin_index]
        upper = bin_edges[bin_index + 1]

        if bin_index == n_bins - 1:
            in_bin = (confidence >= lower) & (confidence <= upper)
        else:
            in_bin = (confidence >= lower) & (confidence < upper)

        count = in_bin.sum()

        if count.item() == 0:
            continue

        bin_accuracy = accuracy[in_bin].mean()
        bin_confidence = confidence[in_bin].mean()
        weight = count.float() / labels.numel()

        ece += weight * (bin_accuracy - bin_confidence).abs()

        bin_stats.append({
            "count": int(count.item()),
            "accuracy": float(bin_accuracy.item()),
            "confidence": float(bin_confidence.item()),
        })

    return float(ece.item()), bin_stats
~~~

ECE ở đây dùng top-label confidence với equal-width bins. Khi so sánh báo cáo, cần giữ cách binning và số bins nhất quán; ECE không thay thế reliability diagram.

### 9.3. Brier score và NLL

~~~python
@torch.no_grad()
def calibration_metrics(logits, labels):
    probabilities = F.softmax(logits, dim=-1)
    one_hot = F.one_hot(
        labels,
        num_classes=probabilities.shape[-1],
    ).to(probabilities.dtype)

    brier = (probabilities - one_hot).square().sum(dim=-1).mean()

    nll = F.nll_loss(
        probabilities.clamp_min(1e-12).log(),
        labels,
    )

    ece, bins = expected_calibration_error(logits, labels)

    return {
        "brier": float(brier.item()),
        "nll": float(nll.item()),
        "ece": ece,
        "reliability_bins": bins,
    }
~~~

### 9.4. Fit temperature trên validation

~~~python
def fit_temperature(validation_logits, validation_labels, max_iter=50):
    """
    Chỉ fit trên validation/calibration split, không fit trên test.
    """
    log_temperature = torch.nn.Parameter(
        torch.zeros((), device=validation_logits.device)
    )

    optimizer = torch.optim.LBFGS(
        [log_temperature],
        lr=0.05,
        max_iter=max_iter,
    )

    def closure():
        optimizer.zero_grad()
        temperature = log_temperature.exp().clamp_min(1e-4)
        loss = F.cross_entropy(
            validation_logits / temperature,
            validation_labels,
        )
        loss.backward()
        return loss

    optimizer.step(closure)

    return float(log_temperature.detach().exp().clamp_min(1e-4).item())
~~~

Sau khi fit, dùng temperature cố định để chuyển logits của validation/test/production thành probabilities. Nếu dữ liệu production thay đổi, cần theo dõi calibration drift và quy trình fit lại có kiểm soát.

## 10. Triển khai selective prediction bằng PyTorch

### 10.1. Áp dụng confidence threshold

~~~python
import torch
import torch.nn.functional as F


@torch.no_grad()
def selective_predict(model, inputs, threshold):
    model.eval()

    logits = model(inputs)
    probabilities = F.softmax(logits, dim=-1)
    confidence, prediction = probabilities.max(dim=-1)

    accepted = confidence >= threshold

    # -1 là sentinel cho trạng thái không tự động dự đoán.
    selective_output = prediction.clone()
    selective_output[~accepted] = -1

    return {
        "prediction": selective_output,
        "raw_prediction": prediction,
        "confidence": confidence,
        "accepted": accepted,
        "review_indices": (~accepted).nonzero(as_tuple=False).flatten(),
    }
~~~

Sentinel `-1` chỉ là mã trạng thái trong ví dụ, không phải class label. API thực tế nên trả status riêng như accepted hoặc deferred, để tránh nhầm với lớp hợp lệ.

### 10.2. Coverage và selective risk

~~~python
@torch.no_grad()
def selective_metrics(predictions, labels, accepted):
    accepted = accepted.bool()
    total = labels.numel()
    accepted_count = int(accepted.sum().item())

    coverage = accepted_count / max(total, 1)

    if accepted_count == 0:
        selective_risk = float("nan")
        selective_accuracy = float("nan")
    else:
        errors = predictions[accepted].ne(labels[accepted]).float()
        selective_risk = float(errors.mean().item())
        selective_accuracy = 1.0 - selective_risk

    return {
        "coverage": coverage,
        "selective_risk": selective_risk,
        "selective_accuracy": selective_accuracy,
        "accepted_count": accepted_count,
        "deferred_count": total - accepted_count,
    }
~~~

Metric chỉ tính trên accepted subset. Cần báo riêng deferred count; nếu bỏ các case defer khỏi báo cáo mà không công bố coverage, kết quả accuracy sẽ gây hiểu nhầm.

### 10.3. Risk–coverage curve và AURC

~~~python
@torch.no_grad()
def risk_coverage_curve(confidence, predictions, labels):
    if confidence.numel() == 0:
        raise ValueError("Cần ít nhất một mẫu")

    order = torch.argsort(confidence, descending=True)
    sorted_errors = predictions[order].ne(labels[order]).float()

    cumulative_errors = sorted_errors.cumsum(dim=0)
    counts = torch.arange(
        1,
        confidence.numel() + 1,
        device=confidence.device,
        dtype=confidence.dtype,
    )

    coverage = counts / confidence.numel()
    selective_risk = cumulative_errors / counts

    # Xấp xỉ diện tích bằng right-endpoint rectangle rule.
    aurc = selective_risk.mean()

    return coverage, selective_risk, float(aurc.item())
~~~

Hàm trên sắp xếp từ confidence cao xuống thấp, giả định ties được xử lý theo thứ tự sort của tensor. Khi dùng threshold thực tế, các mẫu có cùng confidence thường được chấp nhận cùng nhau; vì vậy đường cong theo từng mẫu có thể có các điểm coverage mà một threshold đơn không đạt được. Khi cần threshold deployment, nên tính risk/coverage trên các ngưỡng duy nhất như ví dụ tiếp theo.

### 10.4. Chọn threshold theo target risk

~~~python
@torch.no_grad()
def choose_threshold_for_target_risk(
    confidence,
    predictions,
    labels,
    max_risk,
):
    """
    Chọn threshold có coverage lớn nhất trong các threshold
    có empirical selective risk <= max_risk.
    Nếu không có threshold khả thi, trả +inf (defer tất cả).
    """
    if not 0.0 <= max_risk <= 1.0:
        raise ValueError("max_risk phải nằm trong [0, 1]")

    candidate_thresholds = torch.unique(confidence).sort().values
    best_threshold = float("inf")
    best_coverage = 0.0

    for threshold in candidate_thresholds:
        accepted = confidence >= threshold
        count = int(accepted.sum().item())

        if count == 0:
            continue

        risk = predictions[accepted].ne(labels[accepted]).float().mean()
        coverage = count / labels.numel()

        if risk.item() <= max_risk and coverage > best_coverage:
            best_coverage = coverage
            best_threshold = float(threshold.item())

    return best_threshold, best_coverage
~~~

Threshold được chọn bằng empirical risk trên validation. Nếu cần bảo đảm risk với mức tin cậy thống kê, hãy dùng upper confidence bound cho error rate và đủ số accepted examples. Không chọn threshold bằng test labels.

### 10.5. Đánh giá threshold đã khóa

~~~python
@torch.no_grad()
def evaluate_threshold(confidence, predictions, labels, threshold):
    accepted = confidence >= threshold

    metrics = selective_metrics(
        predictions=predictions,
        labels=labels,
        accepted=accepted,
    )

    return {
        "threshold": float(threshold),
        **metrics,
    }
~~~

Quy trình đúng là chọn threshold trên validation, lưu threshold cùng model/policy version, rồi đánh giá trên test độc lập. Nếu thay model, calibration hoặc preprocessing, threshold cũ có thể không còn phù hợp.

## 11. Chuyển tuyến và quản lý human review queue

### 11.1. Decision object

Một decision object nên tách prediction khỏi trạng thái xử lý:

~~~python
import torch


def build_review_decisions(
    predictions,
    confidence,
    threshold,
    impact_scores=None,
):
    accepted = confidence >= threshold
    deferred = ~accepted

    if impact_scores is None:
        impact_scores = torch.ones_like(confidence)
    else:
        if impact_scores.shape != confidence.shape:
            raise ValueError("impact_scores phải cùng shape với confidence")
        impact_scores = impact_scores.to(
            device=confidence.device,
            dtype=confidence.dtype,
        )
        if torch.any(impact_scores < 0):
            raise ValueError("impact_scores phải không âm")

    # Ví dụ ưu tiên đơn giản: uncertainty x impact.
    uncertainty = 1.0 - confidence
    priority = uncertainty * impact_scores

    review_order = torch.argsort(
        priority.masked_fill(~deferred, float("-inf")),
        descending=True,
    )

    review_order = review_order[deferred[review_order]]

    return {
        "predictions": predictions,
        "accepted": accepted,
        "deferred": deferred,
        "priority": priority,
        "review_order": review_order,
    }
~~~

Priority score ở đây chỉ là ví dụ minh họa. Trong production, nên dùng expected harm hoặc expected value of review đã được kiểm chứng. Confidence thấp không đồng nghĩa mức độ tác động cao.

### 11.2. Hạn mức review capacity

Nếu reviewer chỉ xử lý được \(K\) case trong một batch, cần chính sách khi deferred cases vượt capacity:

- Xử lý theo priority và SLA.
- Đưa phần còn lại vào queue có timestamp.
- Áp dụng fallback an toàn khi quá hạn.
- Theo dõi backlog và cảnh báo.
- Không tự động chuyển các case tồn đọng sang accepted.

Một ví dụ chọn top-K ưu tiên:

~~~python
def select_review_batch(review_order, capacity):
    if capacity < 0:
        raise ValueError("capacity không được âm")

    return review_order[:capacity]
~~~

Nếu không được xử lý ngay, trạng thái nên là pending/queued chứ không phải approved.

### 11.3. Kết quả human review

Một review record có thể gồm:

| Field | Ý nghĩa |
|---|---|
| case_id | ID của trường hợp |
| model_version | Phiên bản model |
| policy_version | Phiên bản threshold/routing |
| prediction | Dự đoán ban đầu |
| confidence | Confidence/uncertainty score |
| defer_reason | Lý do chuyển tuyến |
| priority | Mức ưu tiên |
| reviewer_decision | Kết quả reviewer |
| review_reason | Lý do hoặc evidence |
| reviewed_at | Thời điểm xử lý |
| final_status | accepted, corrected, escalated hoặc pending |

Không đưa thông tin cá nhân không cần thiết vào queue. Quyền truy cập, retention và audit log cần tuân theo quy định của hệ thống.

### 11.4. Human-in-the-loop không phải oracle hoàn hảo

Reviewer cũng có thể sai hoặc thiếu thông tin. Hệ thống nên hỗ trợ:

- Reviewer chuyên môn theo loại case.
- Escalation khi có disagreement.
- Double review cho trường hợp tác động cao.
- Rubric và hướng dẫn nhất quán.
- Theo dõi inter-reviewer agreement.
- Kiểm tra mẫu ngẫu nhiên của auto-accepted cases.

Cần đo chất lượng reviewer và model riêng, rồi đánh giá chất lượng của quy trình kết hợp.

## 12. Conformal prediction như một lựa chọn bổ sung

### 12.1. Prediction sets

Thay vì trả một lớp duy nhất, conformal prediction có thể trả một tập lớp:

\[
\mathcal{C}(x)\subseteq\{1,\ldots,C\}.
\]

Nếu tập có đúng một lớp, hệ thống có thể cân nhắc tự động dự đoán. Nếu tập có nhiều lớp hoặc rỗng, có thể defer cho người xem xét.

### 12.2. Split conformal với nonconformity score

Một score đơn giản cho classification:

\[
s(x,y)=1-p_\theta(y\mid x).
\]

Trên calibration set gồm \(n\) mẫu, tính scores \(s_1,\ldots,s_n\), sắp xếp tăng dần và chọn quantile ở vị trí:

\[
k=\left\lceil(n+1)(1-\alpha)\right\rceil.
\]

Nếu k vượt n, quy ước quantile là \(+\infty\). Tạo prediction set:

\[
\mathcal{C}(x)=
\{y:1-p_\theta(y\mid x)\leq q\}.
\]

Dưới giả định exchangeability giữa calibration data và future examples, split conformal với quantile hữu hạn mẫu nêu trên bảo đảm marginal coverage ít nhất \(1-\alpha\). Bảo đảm này không phải conditional coverage cho từng nhóm và không tự động còn đúng dưới distribution shift.

### 12.3. Conformal coverage không đồng nghĩa selective risk thấp

Prediction set coverage là xác suất nhãn thật nằm trong tập. Nó không tự động bảo đảm:

- Tập luôn singleton.
- Selective risk trên các mẫu singleton thấp.
- OOD được phát hiện.
- Calibration còn đúng dưới distribution shift.
- Human review đủ năng lực.

Có thể kết hợp conformal sets với selective policy, nhưng phải báo cả set coverage, singleton rate, selective risk và human referral rate.

## 13. Đánh giá hệ thống selective và human deferral

### 13.1. Các metric cốt lõi

| Metric | Câu hỏi |
|---|---|
| Overall accuracy/risk | Model dự đoán tốt đến đâu nếu luôn trả lời? |
| Coverage | Bao nhiêu mẫu được tự động xử lý? |
| Selective risk | Tỷ lệ lỗi trong các mẫu được chấp nhận? |
| AURC | Selection function xếp hạng độ tin cậy tổng thể ra sao? |
| ECE/Brier/NLL | Confidence có phù hợp với xác suất đúng không? |
| Referral rate | Bao nhiêu mẫu được chuyển reviewer? |
| Human correction rate | Reviewer thay đổi bao nhiêu dự đoán? |
| Human accuracy/agreement | Chất lượng quyết định của reviewer ra sao? |
| Review latency | Mất bao lâu để có quyết định cuối? |
| Queue backlog/SLA | Năng lực review có đáp ứng nhu cầu không? |

### 13.2. So sánh các hệ thống

Nên so sánh ít nhất:

1. Always-predict baseline: model luôn tự động trả lời.
2. Confidence threshold selection.
3. Margin/entropy selection.
4. Calibrated confidence selection.
5. Ensemble/MC-dropout uncertainty nếu có.
6. Human deferral với review workflow thực tế.

Đánh giá cùng test population, cùng label definition và cùng cost assumptions.

### 13.3. Risk–coverage và operating point

Một đường risk–coverage tốt cho phép đạt selective risk thấp ở coverage cao. Tuy nhiên, operating point phải phản ánh năng lực và cost thực tế.

Ví dụ báo cáo:

| Threshold | Coverage | Selective risk | Referral rate |
|---:|---:|---:|---:|
| 0.50 | 0.92 | 0.12 | 0.08 |
| 0.70 | 0.78 | 0.07 | 0.22 |
| 0.85 | 0.55 | 0.03 | 0.45 |

Các số trong bảng chỉ minh họa cách trình bày, không phải kết quả benchmark. Trong hệ thống thật, referral rate có thể gần \(1-\)coverage nếu mọi mẫu bị từ chối đều được chuyển reviewer; nếu có fallback khác, cần báo từng tỷ lệ riêng.

### 13.4. Human review metrics

Cần đo:

- Tỷ lệ reviewer đồng ý với model.
- Tỷ lệ reviewer sửa prediction.
- Accuracy sau review.
- Inter-reviewer agreement.
- Thời gian xử lý theo loại case.
- Tỷ lệ escalation.
- Tỷ lệ pending/expired.
- Chi phí trên mỗi case được giải quyết.

Correction rate thấp không chứng minh model đúng: reviewer có thể bị automation bias hoặc chỉ kiểm tra sơ bộ. Cần audit mẫu accepted và reviewed.

### 13.5. Subgroup evaluation

Báo coverage, selective risk, calibration và referral rate theo:

- Lớp.
- Domain/source.
- Thiết bị hoặc điều kiện thu thập.
- Mức chất lượng input.
- Nhóm phù hợp với mục tiêu đánh giá và quy định.

Một threshold có thể đạt risk trung bình thấp nhưng để một subgroup có coverage rất thấp hoặc selective risk cao. Cần xem trade-off giữa coverage, risk, fairness và reviewer capacity.

### 13.6. Temporal monitoring và drift

Theo dõi theo thời gian:

- Confidence distribution.
- Coverage và referral rate.
- Selective risk khi label đến trễ.
- Calibration drift.
- OOD/quality flags.
- Human correction rate.
- Queue latency và backlog.

Nếu drift vượt ngưỡng, có thể giảm coverage, tăng review hoặc tạm dừng auto-decision ở domain liên quan cho đến khi kiểm tra xong. Thay threshold cần version hóa và đánh giá trước khi áp dụng.

## 14. Thiết kế thí nghiệm

### 14.1. Chia dữ liệu

- Train split để học predictor.
- Validation/calibration split để fit temperature và chọn threshold.
- Test split độc lập để đánh giá cuối.
- Nếu dữ liệu có thời gian hoặc entity, split theo time/entity để tránh leakage.

Không fit temperature hoặc threshold trên test set. Không sử dụng reviewer outcome của test để điều chỉnh policy rồi báo kết quả trên chính test đó.

### 14.2. Xác định operating constraints

Trước khi chạy thí nghiệm, ghi rõ:

- Target selective risk.
- Minimum coverage mong muốn.
- Human review capacity theo thời gian.
- SLA và chi phí trễ.
- Chi phí lỗi theo lớp hoặc nhóm.
- Hành vi khi no-reviewer hoặc queue overload.
- Điều kiện bắt buộc defer.

### 14.3. Ablation

Có thể so sánh:

- Raw confidence vs calibrated confidence.
- Maximum probability vs margin vs entropy.
- Single model vs ensemble.
- Global threshold vs class-specific threshold.
- Threshold-only vs cost-aware deferral.
- Không có review capacity limit vs có capacity.
- Không có OOD signal vs có OOD signal.

### 14.4. Statistical uncertainty

Selective risk được tính trên accepted subset. Khi threshold cao, accepted count có thể nhỏ, khiến estimate risk có variance lớn. Luôn báo accepted count và confidence interval nếu có thể.

Không nên tuyên bố đạt target risk chỉ vì point estimate nhỏ trên một tập rất ít mẫu. Có thể dùng bootstrap hoặc binomial confidence interval phù hợp với loss và sampling design.

## 15. Các lỗi thường gặp

**Dùng softmax confidence như xác suất đúng đã được bảo đảm.** Cần đánh giá calibration và distribution shift.

**Chỉ đo accuracy, bỏ qua coverage.** Hệ thống có thể đạt accuracy cao bằng cách từ chối gần hết mẫu.

**Chỉ báo coverage, bỏ qua selective risk.** Tự động xử lý nhiều không có ý nghĩa nếu lỗi quá nhiều.

**Chọn threshold trên test set.** Đây là leakage và làm metric test lạc quan.

**Dùng ECE như metric calibration duy nhất.** ECE phụ thuộc bins; bổ sung reliability diagram, Brier và NLL.

**Nhầm entropy với epistemic uncertainty.** Entropy của predictive distribution và model disagreement đo các khía cạnh khác nhau.

**Coi OOD score là bảo đảm phát hiện OOD.** Cần kiểm tra với nhiều loại shift và dữ liệu thực tế.

**Defer mọi case confidence thấp nhưng bỏ qua impact.** Ưu tiên review nên xét expected harm và SLA.

**Human queue không có capacity policy.** Backlog tăng có thể khiến quyết định bị trễ hoặc case bị bỏ quên.

**Tự động hạ threshold khi queue quá tải.** Đây là thay đổi risk policy và cần phê duyệt, đánh giá, version hóa.

**Coi reviewer là oracle.** Reviewer cũng có thể sai; cần rubric, escalation, agreement và audit.

**Không kiểm tra subgroup risk.** Metric trung bình có thể che giấu nhóm bị bỏ lại hoặc chịu lỗi cao.

**Không version hóa threshold/calibration.** Khi model hoặc data pipeline thay đổi, operating point cũ có thể không còn đúng.

## 16. Bài tập thực hành

### Bài 1. Selective prediction

Một classifier xử lý 1.000 mẫu. Selection function chấp nhận 800 mẫu, trong đó có 40 mẫu sai.

1. Tính coverage.
2. Tính selective risk.
3. Tính referral/abstention rate nếu mọi mẫu bị từ chối đều được chuyển reviewer.
4. Vì sao không thể chỉ báo accuracy trên 800 mẫu?

### Bài 2. Confidence và margin

Một mẫu có xác suất lớp:

\[
p=[0.55,\ 0.40,\ 0.05].
\]

1. Tính maximum probability.
2. Tính top-two margin.
3. Tính entropy theo công thức.
4. Nêu hai lý do vì sao confidence 0.55 không thể tự động được diễn giải là xác suất đúng 55%.

### Bài 3. Calibration

Một bin có 100 dự đoán, confidence trung bình 0.8 và accuracy 0.65.

1. Bin này overconfident hay underconfident?
2. Đóng góp của bin vào ECE là bao nhiêu nếu chiếm 10% dataset?
3. Vì sao cần xem cả số lượng mẫu trong mỗi bin?

### Bài 4. Chọn threshold

Validation set có các threshold ứng viên:

| Threshold | Coverage | Selective risk |
|---:|---:|---:|
| 0.50 | 0.95 | 0.10 |
| 0.65 | 0.82 | 0.06 |
| 0.80 | 0.60 | 0.03 |
| 0.90 | 0.35 | 0.015 |

Nếu target selective risk là 0.04:

1. Chọn threshold nào để tối đa coverage?
2. Coverage tương ứng là bao nhiêu?
3. Nêu một lý do cần kiểm tra confidence interval trước khi đưa threshold vào production.

### Bài 5. Human review capacity

Một hệ thống nhận 600 case/giờ, 25% được defer. Reviewer team xử lý tối đa 120 case/giờ.

1. Tính số case defer mỗi giờ.
2. So sánh với capacity.
3. Nêu hai hành vi fallback khi backlog tăng.
4. Vì sao không nên tự hạ threshold để giảm queue?

### Bài 6. Thiết kế selective system

Thiết kế một pipeline cho classifier có human review. Nêu uncertainty signal, calibration split, threshold policy, reason codes, queue priority, SLA, fallback, metric và cách audit reviewer quality.

### Gợi ý tự đối chiếu

**Bài 1.**

Coverage = 800/1.000 = 0.8. Selective risk = 40/800 = 0.05. Referral rate = 200/1.000 = 0.2. Accuracy trên accepted subset không mô tả coverage hoặc kết quả của phần deferred; phải báo cả hai.

**Bài 2.**

Maximum probability = 0.55. Margin = 0.55 - 0.40 = 0.15. Entropy:

\[
H=-\left(
0.55\ln0.55+
0.40\ln0.40+
0.05\ln0.05
\right).
\]

Confidence không được calibrated tự động; mô hình có thể overconfident, hoặc mẫu đến từ OOD domain.

**Bài 3.**

Accuracy thấp hơn confidence nên bin overconfident. ECE contribution = 0.1 × |0.65 - 0.8| = 0.015. Số lượng mẫu ảnh hưởng độ tin cậy của accuracy estimate; bin ít mẫu có variance lớn.

**Bài 4.**

Threshold 0.80 là threshold có coverage cao nhất trong các lựa chọn đạt risk không quá 0.04. Coverage = 0.60. Cần confidence interval vì accepted subset có thể nhỏ và empirical risk có sampling uncertainty.

**Bài 5.**

Deferred = 600 × 0.25 = 150 case/giờ, vượt capacity 120 case/giờ. Có thể ưu tiên theo expected harm/SLA và đưa phần còn lại vào pending queue hoặc fallback an toàn. Hạ threshold sẽ tăng tự động hóa nhưng có thể làm risk vượt giới hạn mà chưa được đánh giá.

**Bài 6.**

Dùng confidence/margin/ensemble disagreement đã kiểm tra calibration; fit temperature và chọn threshold trên validation. Defer với reason codes rõ; ưu tiên theo expected harm và SLA; queue overload giữ pending hoặc fallback an toàn. Báo coverage, selective risk, AURC, calibration, referral rate, review latency, correction rate và subgroup metrics. Audit reviewer bằng double review hoặc sampling độc lập.

## 17. Checklist triển khai selective prediction và human deferral

- **Xác định mục tiêu:** risk tối đa, coverage tối thiểu và chi phí sai lầm.
- **Chọn uncertainty signals:** confidence, margin, entropy, ensemble disagreement hoặc OOD score.
- **Đánh giá calibration:** reliability diagram, ECE, Brier và NLL.
- **Tách dữ liệu:** train, calibration/validation và test độc lập.
- **Chọn threshold:** theo target risk, cost hoặc capacity đã xác định.
- **Đo risk–coverage:** báo cả curve, AURC, accepted count và referral rate.
- **Phân nhóm:** lớp, domain, input quality và nhóm liên quan.
- **Thiết kế reason codes:** giải thích vì sao case bị defer.
- **Tạo review payload:** prediction, evidence, uncertainty, version và metadata cần thiết.
- **Ưu tiên queue:** expected harm, SLA và năng lực reviewer.
- **Xử lý overload:** pending, fallback, escalation; không âm thầm nới threshold.
- **Kiểm tra reviewer quality:** agreement, correction, audit và escalation.
- **Giám sát drift:** calibration, coverage, selective risk và queue metrics.
- **Version hóa:** model, calibration, threshold, routing policy và reviewer rubric.
- **Tái lập:** lưu split, seed, metric definitions và decision logs.

**Ghi nhớ:** Selective prediction cho phép mô hình tự xử lý phần dữ liệu đủ tin cậy và từ chối phần còn lại. Human deferral biến quyết định từ chối thành một workflow có reviewer, ưu tiên, capacity và SLA. Confidence cần được calibration; selection function cần được đánh giá bằng cả coverage lẫn selective risk. Risk–coverage curve cho thấy trade-off trên nhiều threshold, còn threshold triển khai phải được chọn trên validation theo target risk hoặc cost và kiểm tra với uncertainty thống kê. Hệ thống đáng tin cậy cần audit cả model lẫn reviewer, theo dõi subgroup và drift, đồng thời có fallback rõ khi hàng đợi quá tải.

