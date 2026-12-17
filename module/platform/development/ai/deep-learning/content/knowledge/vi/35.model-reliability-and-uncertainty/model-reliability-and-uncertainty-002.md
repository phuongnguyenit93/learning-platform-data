# Ước lượng bất định bằng ensemble và Monte Carlo dropout

Một mô hình học sâu thường đưa ra dự đoán dưới dạng nhãn, xác suất hoặc giá trị số. Nhưng một dự đoán đơn lẻ không cho biết mô hình hiểu dữ liệu đến mức nào, có đang gặp một trường hợp khác xa dữ liệu huấn luyện hay không, hoặc kết quả có đáng tin để đưa vào quyết định tiếp theo hay không.

**Ước lượng bất định (uncertainty estimation)** bổ sung thông tin về mức độ không chắc chắn của dự đoán. Hai phương pháp thực dụng thường dùng là **deep ensembles** và **Monte Carlo dropout (MC dropout)**. Deep ensemble huấn luyện nhiều mô hình độc lập rồi tổng hợp dự đoán; MC dropout giữ dropout hoạt động ở inference và lấy nhiều dự đoán ngẫu nhiên từ cùng một mạng.

Cả hai phương pháp tạo ra một phân phối dự đoán gần đúng, từ đó có thể ước lượng độ phân tán, entropy hoặc các chỉ số bất định khác. Tuy nhiên, bất định không đồng nghĩa với xác suất sai, và một mô hình có uncertainty thấp vẫn có thể tự tin sai khi gặp dữ liệu ngoài phân phối hoặc shortcut chưa được phát hiện.

Bài học trình bày cách xây dựng ensemble và MC dropout, cách tách bất định do mô hình với nhiễu vốn có trong dữ liệu, cách tính uncertainty cho classification và regression, và cách đánh giá calibration, error detection, selective prediction cùng OOD detection. Trọng tâm là protocol thực nghiệm có thể tái lập và cách diễn giải đúng giới hạn của từng phép đo.

Bài học thuộc chương **Độ tin cậy mô hình** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt aleatoric uncertainty và epistemic uncertainty.
2. Giải thích cách deep ensembles tạo phân phối dự đoán từ nhiều mô hình.
3. Giải thích MC dropout và lý do cần nhiều stochastic forward passes.
4. Tổng hợp xác suất classification và tính predictive entropy.
5. Tính expected entropy và mutual information để phân tích bất định.
6. Phân rã predictive variance trong regression ensemble.
7. Phân biệt uncertainty estimation với confidence calibration.
8. Đánh giá NLL, Brier score, ECE, interval coverage và risk-coverage.
9. Dùng uncertainty để hỗ trợ error detection, selective prediction và OOD screening.
10. Cài đặt ensemble và MC dropout bằng PyTorch, đồng thời kiểm soát BatchNorm/dropout mode.
11. Thiết kế benchmark có nhiều seeds, validation calibration và test holdout.
12. Nhận diện các trường hợp uncertainty thấp nhưng mô hình vẫn sai.

## 1. Bất định trong dự đoán học sâu

Một mô hình phân loại có thể trả về:

\[
p_\theta(y\mid x)
=
[p_1,p_2,\ldots,p_C],
\qquad
\sum_{c=1}^{C}p_c=1.
\]

Trong đó \(p_c\) là xác suất dự đoán cho lớp c. Mô hình có thể đưa ra xác suất lớp cao nhất là 0,99, nhưng con số đó chỉ đáng tin nếu mô hình được hiệu chỉnh tốt và dữ liệu kiểm tra phù hợp với điều kiện triển khai.

Với regression, mô hình có thể trả một giá trị dự đoán \(\hat y\), hoặc một phân phối như Gaussian với mean \(\mu(x)\) và variance \(\sigma^2(x)\). Một dự đoán điểm không mô tả được mức độ phân tán quanh kết quả.

### 1.1. Aleatoric uncertainty

**Aleatoric uncertainty** là bất định do nhiễu hoặc tính không xác định vốn có trong quan sát và nhãn. Ví dụ:

- Ảnh bị mờ khiến ranh giới giữa hai lớp không rõ.
- Một đoạn âm thanh có nhiều nguồn âm chồng lấn.
- Nhãn do nhiều annotator đánh giá không hoàn toàn thống nhất.
- Cùng một trạng thái đầu vào có thể dẫn đến nhiều kết quả do môi trường ngẫu nhiên.
- Dữ liệu cảm biến có noise vật lý hoặc độ phân giải hữu hạn.

Aleatoric uncertainty thường không biến mất chỉ bằng cách tăng số lượng mô hình. Có thể giảm một phần bằng dữ liệu tốt hơn, cảm biến tốt hơn hoặc định nghĩa nhãn rõ hơn, nhưng phần nhiễu không thể loại bỏ có thể vẫn tồn tại.

Trong regression, một mô hình heteroscedastic có thể dự đoán variance phụ thuộc đầu vào:

\[
p(y\mid x)=
\mathcal N\left(
\mu_\theta(x),\sigma_\theta^2(x)
\right).
\]

Variance dự đoán biểu diễn mức nhiễu có điều kiện theo x, nếu mô hình và likelihood được đặc tả phù hợp.

### 1.2. Epistemic uncertainty

**Epistemic uncertainty** là bất định do mô hình chưa biết đủ về hàm dự đoán hoặc vùng dữ liệu. Nó thường tăng khi:

- Dữ liệu huấn luyện ít hoặc thiếu coverage.
- Mẫu nằm xa các vùng dữ liệu đã quan sát.
- Một lớp hiếm có ít ví dụ.
- Mô hình có nhiều cách giải thích dữ liệu gần tương đương.
- Dữ liệu triển khai khác nguồn, thiết bị hoặc thời gian so với train.

Trong nguyên tắc, epistemic uncertainty có thể giảm khi bổ sung dữ liệu đại diện hoặc cải thiện mô hình. Ensemble và MC dropout thường được dùng để ước lượng một phần bất định này thông qua độ bất đồng giữa các dự đoán.

### 1.3. Phân biệt hai nguồn bất định

| Khía cạnh | Aleatoric | Epistemic |
|---|---|---|
| Nguồn gốc | Noise/ambiguity của dữ liệu | Thiếu kiến thức hoặc bất định về mô hình |
| Tăng dữ liệu | Không nhất thiết giảm | Có thể giảm nếu dữ liệu mới hữu ích |
| Heteroscedastic regression | Có thể dự đoán trực tiếp qua variance | Thường được ước lượng qua variation giữa mô hình |
| Ensemble | Không tự động tách được nếu model chỉ dự đoán mean | Variation giữa các model là proxy thường dùng |
| MC dropout | Predictive spread có thể chứa cả hai nguồn | Mutual information thường dùng làm proxy epistemic |
| Ví dụ | Ảnh quá mờ, nhãn mơ hồ | Mẫu thuộc một loại máy chưa từng thấy |

Đây là phân biệt khái niệm. Trong thực tế, ước lượng từ ensemble hoặc MC dropout có thể bị trộn lẫn bởi model misspecification, optimization noise, data shift và các giả định của mô hình.

## 2. Predictive distribution và tổng hợp nhiều dự đoán

Giả sử có \(S\) stochastic predictions:

\[
p_s(y\mid x),\qquad s=1,\ldots,S.
\]

Predictive distribution gần đúng được tính bằng trung bình:

\[
\boxed{
\bar p(y\mid x)
=
\frac{1}{S}\sum_{s=1}^{S}p_s(y\mid x).
}
\]

Mỗi dự đoán có thể đến từ một model riêng trong ensemble hoặc một lần forward với dropout mask khác nhau trong MC dropout.

Không nên nhầm trung bình xác suất với trung bình logits. Với classification, cách tổng hợp mixture dự đoán thường là tính softmax cho từng member/pass rồi lấy trung bình xác suất. Trung bình logits trước softmax tạo một phép tổng hợp khác và không tương đương với predictive mixture.

### 2.1. Predictive entropy

Entropy của predictive distribution:

\[
\boxed{
H[\bar p]
=
-\sum_{c=1}^{C}
\bar p_c\log(\bar p_c).
}
\]

- Entropy thấp: predictive distribution tập trung vào một số lớp.
- Entropy cao: xác suất phân tán giữa nhiều lớp.

Entropy phụ thuộc số lớp và phân phối lớp; khi so các task có số lớp khác nhau, cần chuẩn hóa hoặc diễn giải trong đúng bối cảnh. Entropy thấp không bảo đảm dự đoán đúng.

### 2.2. Expected entropy

Tính entropy cho từng stochastic prediction rồi lấy trung bình:

\[
\mathbb E[H[p_s]]
=
\frac{1}{S}
\sum_{s=1}^{S}
\left(
-\sum_c p_{s,c}\log p_{s,c}
\right).
\]

Expected entropy phản ánh độ mơ hồ trung bình bên trong từng dự đoán.

### 2.3. Mutual information

Một thước đo thường dùng để tách phần bất đồng giữa các stochastic predictions là:

\[
\boxed{
MI
=
H[\bar p]
-
\frac{1}{S}\sum_{s=1}^{S}H[p_s].
}
\]

Với cách diễn giải Bayesian model averaging, MI giữa nhãn và tham số mô hình có điều kiện theo x là proxy cho epistemic uncertainty.

- Predictive entropy cao, MI thấp: từng lần dự đoán đều khá mơ hồ, có thể do aleatoric ambiguity.
- Predictive entropy cao, MI cao: các model/pass bất đồng đáng kể, có thể do epistemic uncertainty.
- Predictive entropy thấp, MI thấp: các lần dự đoán đồng thuận và tập trung; vẫn cần calibration/OOD evaluation để biết sự tự tin có đáng tin không.

MI không phải phép đo hoàn hảo cho epistemic uncertainty nếu stochastic predictions không đại diện tốt cho posterior hoặc các model cùng mắc một lỗi hệ thống.

## 3. Deep ensembles

Deep ensemble huấn luyện nhiều mạng có kiến trúc giống hoặc tương tự nhau, nhưng dùng khởi tạo, thứ tự batch, data sampling hoặc bootstrap samples khác nhau.

Với S models:

\[
p_s(y\mid x)=p(y\mid x,\theta_s),
\]

predictive distribution là:

\[
p_{\mathrm{ens}}(y\mid x)
=
\frac{1}{S}\sum_{s=1}^{S}
p(y\mid x,\theta_s).
\]

### 3.1. Vì sao ensemble có thể hữu ích?

Các mô hình được huấn luyện độc lập có thể hội tụ đến nghiệm khác nhau. Nếu chúng mắc lỗi trên những mẫu khác nhau, tổng hợp dự đoán có thể:
- Giảm variance của dự đoán.
- Cải thiện accuracy hoặc log likelihood.
- Tạo tín hiệu bất đồng để ước lượng uncertainty.
- Hỗ trợ phát hiện một số trường hợp ngoài phân phối.
- Giảm phụ thuộc vào một lần khởi tạo.

Lợi ích phụ thuộc diversity thực tế. Nhiều bản sao gần như giống hệt nhau có thể tạo ensemble ít thông tin.

### 3.2. Cách tạo diversity

Có thể tạo diversity bằng:
- Random initialization khác nhau.
- Data order và minibatch sampling khác nhau.
- Bootstrap resampling trên training set.
- Augmentation stochastic khác nhau.
- Kiến trúc hoặc hyperparameters hơi khác nhau khi protocol cho phép.
- Checkpoint từ các lần huấn luyện độc lập.

Không nên tạo diversity bằng cách thay đổi test data hoặc chọn model theo test performance.

### 3.3. Kích thước ensemble

Tăng số member thường tăng compute và memory gần theo số model khi inference tuần tự hoặc song song. Uncertainty estimate có thể ổn định hơn khi có nhiều member, nhưng lợi ích biên thường giảm dần.

Nên benchmark số member như 2, 3, 5, 8 hoặc mức phù hợp với ngân sách. Không có một con số tối ưu cho mọi task.

### 3.4. Deep ensemble và snapshot ensemble

- **Deep ensemble:** các model được huấn luyện độc lập, thường có khởi tạo và trajectory tối ưu khác nhau.
- **Snapshot ensemble:** lưu nhiều checkpoint từ các thời điểm khác nhau của một quá trình training, thường kết hợp learning-rate schedule để tạo nghiệm đa dạng hơn.

Snapshot ensemble tiết kiệm chi phí huấn luyện hơn trong một số trường hợp, nhưng các checkpoint có thể tương quan cao hơn model độc lập. Cần đánh giá diversity và calibration thực tế.

## 4. MC dropout

Dropout thường ngẫu nhiên tắt một phần activation khi training để regularize mạng. Trong MC dropout, ta tiếp tục bật dropout khi inference và chạy nhiều forward passes với các dropout masks khác nhau.

Mỗi lần forward tạo một dự đoán:

\[
p_t(y\mid x)=
p(y\mid x,\theta,\omega_t),
\]

trong đó \(\omega_t\) biểu diễn dropout mask ở lần t.

Predictive distribution:

\[
\boxed{
\bar p(y\mid x)
=
\frac{1}{T}\sum_{t=1}^{T}p_t(y\mid x).
}
\]

Các dropout masks tạo nhiều subnetwork ngẫu nhiên chia sẻ weights. MC dropout có thể được diễn giải như một xấp xỉ variational Bayesian inference dưới những giả định nhất định.

### 4.1. Vì sao phải chạy nhiều lần?

Nếu chỉ chạy một lần, dropout tạo một dự đoán ngẫu nhiên nhưng không cho biết độ phân tán giữa các lần. Nhiều stochastic passes cho phép:
- Ước lượng predictive mean.
- Tính predictive variance hoặc entropy.
- Đo mức bất đồng giữa các passes.
- Ước lượng MI như proxy epistemic uncertainty.

Khi T tăng, Monte Carlo estimate thường ổn định hơn nhưng latency tăng. Nên kiểm tra convergence của uncertainty estimates theo số passes.

### 4.2. Bật dropout nhưng giữ BatchNorm ở eval

Một lỗi thường gặp là bật chế độ train cho toàn mạng khi MC inference. Việc này vừa bật dropout vừa đưa BatchNorm sang training mode, khiến running statistics bị cập nhật hoặc output phụ thuộc batch composition.

Một protocol thường dùng:
1. Đặt toàn model vào eval mode.
2. Chỉ bật các dropout modules.
3. Giữ BatchNorm và các normalization layers có running statistics ở eval.
4. Chạy nhiều forward passes dưới no-gradient context.
5. Khôi phục mode ban đầu nếu tiếp tục dùng model cho mục đích khác.

Nếu model dùng functional dropout hoặc custom stochastic layers, cần bật đúng cơ chế trong code của model; chỉ dò các module Dropout tiêu chuẩn có thể chưa đủ.

### 4.3. Dropout rate và vị trí

MC dropout phụ thuộc:
- Dropout probability.
- Vị trí dropout layers.
- Kiến trúc và cách training.
- Số stochastic passes.
- Data distribution và calibration.

Không nên thêm dropout tùy tiện ở inference nếu model không được huấn luyện với cơ chế tương ứng. Uncertainty từ một cấu hình MC dropout sai có thể không có ý nghĩa.

## 5. So sánh deep ensemble và MC dropout

| Tiêu chí | Deep ensemble | MC dropout |
|---|---|---|
| Số mô hình weights | Nhiều model độc lập | Một model |
| Stochasticity | Khác khởi tạo/training data/trajectory | Dropout masks ở inference |
| Training cost | Cao hơn | Gần một lần train |
| Inference cost | Nhiều forward passes/model | Nhiều stochastic passes |
| Diversity | Thường tốt nếu train độc lập | Phụ thuộc dropout placement/rate |
| Triển khai | Lưu và phục vụ nhiều model | Một checkpoint, nhiều passes |
| BatchNorm | Mỗi member có statistics riêng | Giữ running statistics ở eval |
| Uncertainty | Model disagreement và predictive spread | Variation qua dropout samples |
| Giới hạn | Các member vẫn có thể cùng sai | Xấp xỉ phụ thuộc dropout assumptions |

Deep ensemble thường là baseline mạnh cho uncertainty estimation khi đủ tài nguyên. MC dropout có thể hữu ích khi cần một checkpoint duy nhất và muốn ước lượng variation với chi phí training thấp hơn. So sánh phải dựa trên quality, calibration, uncertainty usefulness và latency.

## 6. Classification: tổng hợp xác suất và uncertainty

Giả sử có S predictions với shape [S, B, C], trong đó:
- S là số model/pass.
- B là batch size.
- C là số lớp.

Predictive probability trung bình:

\[
\bar p_{b,c}=\frac{1}{S}\sum_s p_{s,b,c}.
\]

Predictive entropy theo từng mẫu:

\[
H_b=-\sum_c\bar p_{b,c}\log\bar p_{b,c}.
\]

Expected entropy:

\[
\bar H_b=
-\frac{1}{S}\sum_s\sum_c
p_{s,b,c}\log p_{s,b,c}.
\]

Mutual information:

\[
MI_b=H_b-\bar H_b.
\]

### 6.1. Ví dụ trực giác

Xét hai stochastic predictions cho một bài toán hai lớp:

- Trường hợp A: model 1 là [0,99; 0,01], model 2 là [0,98; 0,02].
- Trường hợp B: model 1 là [0,99; 0,01], model 2 là [0,01; 0,99].

Cả hai model trong từng trường hợp đều đưa ra dự đoán khá tự tin. Nhưng trường hợp A đồng thuận cao, còn trường hợp B bất đồng mạnh. Predictive entropy và MI giúp phân biệt hai kiểu này.

### 6.2. Majority vote và probability averaging

Majority vote chỉ giữ lớp dự đoán của từng member. Probability averaging giữ thông tin về mức tự tin của từng member và thường phù hợp hơn để tính predictive distribution.

Khi cần calibration hoặc uncertainty metrics, nên lưu xác suất từng member/pass và predictive mean, không chỉ lưu nhãn vote cuối cùng.

## 7. Regression: predictive mean và variance

Với regression ensemble, member s dự đoán mean \(\mu_s(x)\). Predictive mean:

\[
\bar\mu(x)=\frac{1}{S}\sum_s\mu_s(x).
\]

Between-model variance:

\[
\boxed{
\sigma^2_{\mathrm{epistemic}}(x)
=
\frac{1}{S}\sum_s
(\mu_s(x)-\bar\mu(x))^2.
}
\]

Nếu mỗi member dự đoán thêm aleatoric variance \(\sigma_s^2(x)\), tổng variance có thể xấp xỉ:

\[
\boxed{
\sigma^2_{\mathrm{total}}(x)
=
\underbrace{
\frac{1}{S}\sum_s\sigma_s^2(x)
}_{\text{aleatoric}}
+
\underbrace{
\frac{1}{S}\sum_s(\mu_s(x)-\bar\mu(x))^2
}_{\text{epistemic}}.
}
\]

Công thức này dựa trên luật phân rã variance của mixture predictive distribution với các thành phần được mô hình hóa nhất quán.

### 7.1. Regression ensemble chỉ dự đoán mean

Nếu các member chỉ trả mean, variance giữa members phản ánh disagreement và có thể dùng làm proxy epistemic uncertainty. Nó không ước lượng đầy đủ aleatoric noise.

### 7.2. Heteroscedastic regression

Nếu member dự đoán mean và log variance:

\[
(\mu_s,\log\sigma_s^2)=f_{\theta_s}(x),
\]

thì có thể dùng Gaussian negative log likelihood:

\[
L=
\frac{1}{2}
\left[
\log\sigma^2+
\frac{(y-\mu)^2}{\sigma^2}
\right]
+\mathrm{const}.
\]

Trong implementation, clamp log variance hoặc dùng parameterization ổn định để tránh variance bằng 0 hoặc overflow. Cần kiểm tra likelihood có phù hợp residual distribution không; Gaussian assumption có thể không đủ cho heavy-tailed data.

### 7.3. Prediction intervals

Nếu predictive distribution gần Gaussian, có thể xây interval:

\[
[\bar\mu-z_{1-\alpha/2}\sigma_{\mathrm{total}},
\bar\mu+z_{1-\alpha/2}\sigma_{\mathrm{total}}].
\]

Nhưng coverage thực tế không được bảo đảm chỉ vì dùng công thức Gaussian. Cần đo empirical coverage trên validation/test độc lập và cân nhắc conformal calibration nếu cần coverage guarantee dưới các giả định phù hợp.

## 8. Calibration: xác suất có đáng tin không?

Một mô hình calibrated khi trong các dự đoán có confidence khoảng q, tỷ lệ dự đoán đúng tương ứng gần q trên tập dữ liệu được xét.

Ví dụ, trong nhóm dự đoán confidence khoảng 0,8, xấp xỉ 80% mẫu nên đúng nếu calibration tốt ở nhóm đó.

Calibration khác với accuracy:
- Accuracy đo tỷ lệ dự đoán đúng.
- Calibration đo sự phù hợp giữa confidence và tần suất đúng.
- Một mô hình có thể accuracy cao nhưng overconfident.
- Một mô hình có thể calibrated nhưng accuracy chưa cao.

### 8.1. Negative log likelihood (NLL)

\[
NLL=
-\frac{1}{N}\sum_{i=1}^{N}
\log p_\theta(y_i\mid x_i).
\]

NLL phạt mạnh các dự đoán xác suất thấp cho nhãn đúng. Đây là proper scoring rule và đánh giá cả correctness lẫn confidence.

### 8.2. Brier score

Với classification C lớp:

\[
Brier=
\frac{1}{N}
\sum_{i=1}^{N}
\sum_{c=1}^{C}
(p_{i,c}-\mathbb 1[y_i=c])^2.
\]

Brier score thấp hơn là tốt hơn. Nó đo sai số bình phương của xác suất so với one-hot labels.

### 8.3. Expected Calibration Error (ECE)

Chia predictions thành K confidence bins. Với bin k:
- \(acc(k)\): accuracy trong bin.
- \(conf(k)\): confidence trung bình trong bin.
- \(n_k\): số mẫu trong bin.

\[
ECE=
\sum_{k=1}^{K}
\frac{n_k}{N}
|acc(k)-conf(k)|.
\]

ECE dễ hiểu nhưng phụ thuộc cách chia bins, số bins và class imbalance. ECE không phải proper scoring rule và có thể che giấu calibration khác nhau theo lớp. Nên báo cùng NLL, Brier và reliability diagram.

### 8.4. Temperature scaling

Temperature scaling biến đổi logits z:

\[
p_T(y\mid x)=
\mathrm{softmax}\left(\frac{z}{T}\right),
\qquad T>0.
\]

- \(T>1\): phân phối mềm hơn.
- \(0<T<1\): phân phối sắc hơn.
- \(T=1\): giữ nguyên logits.

T được fit bằng cách tối thiểu hóa validation NLL. Với ensemble đã tổng hợp xác suất, có thể dùng log predictive probabilities làm logits hiệu chỉnh, nhưng phải cố định protocol. Temperature scaling thường điều chỉnh calibration mà không thay đổi argmax của một vector logits; nó không tự sửa OOD representation hoặc thứ hạng chất lượng mô hình.

## 9. Đánh giá chất lượng uncertainty

Một uncertainty score hữu ích cần liên hệ với lỗi hoặc rủi ro, không chỉ có giá trị số.

### 9.1. Error detection

Dùng uncertainty score để xếp mẫu theo mức rủi ro, sau đó kiểm tra score có xếp các lỗi lên cao hay không.

Có thể đo:
- AUROC khi phân biệt correct vs incorrect.
- AUPRC khi lỗi hiếm.
- Risk-coverage curve.
- Area Under the Risk-Coverage Curve (AURC).

Cần định nghĩa chiều score: uncertainty cao phải tương ứng rủi ro cao. Đừng đảo chiều nhầm khi tính AUROC.

### 9.2. Selective prediction

Hệ thống có thể từ chối tự động dự đoán với mẫu uncertainty cao và chuyển sang người đánh giá hoặc quy trình khác.

Coverage là tỷ lệ mẫu hệ thống chấp nhận; risk là lỗi trên tập được chấp nhận.

Khi coverage giảm, risk thường giảm nếu uncertainty xếp hạng lỗi tốt. Cần báo toàn bộ đường risk-coverage thay vì chỉ chọn một threshold thuận lợi.

### 9.3. OOD detection

Uncertainty có thể dùng làm score phát hiện mẫu ngoài phân phối:
- In-distribution (ID): gần với phân phối huấn luyện.
- Out-of-distribution (OOD): khác đáng kể so với phân phối huấn luyện.

Có thể đánh giá AUROC/AUPR giữa ID và OOD theo uncertainty score. Nhưng ensemble hoặc MC dropout không bảo đảm phát hiện mọi OOD; mô hình có thể đồng thuận và tự tin sai trên một domain mới.

OOD benchmark cần nhiều loại shift:
- Covariate shift.
- Semantic/OOD class.
- Domain/site/device shift.
- Corruption.
- Temporal drift.

### 9.4. Regression uncertainty metrics

Có thể dùng:
- Gaussian NLL.
- CRPS nếu predictive distribution được xác định.
- Empirical interval coverage.
- Mean interval width.
- Coverage theo subgroup và target range.
- Calibration plots giữa predicted std và residual magnitude.

Interval rộng có thể đạt coverage cao nhưng ít hữu ích. Luôn đọc coverage cùng sharpness/width.

## 10. PyTorch: tổng hợp deep ensemble cho classification

Ví dụ giả định mỗi model nhận cùng batch x và trả logits shape [B,C]. Mỗi model đã được train độc lập và ở eval mode.

~~~python
import torch
import torch.nn.functional as F

@torch.no_grad()
def ensemble_classification(models, x, eps=1e-8):
    member_probs = []

    for model in models:
        model.eval()
        logits = model(x)
        member_probs.append(F.softmax(logits, dim=-1))

    probs = torch.stack(member_probs, dim=0)  # [S, B, C]
    mean_probs = probs.mean(dim=0)

    predictive_entropy = -(
        mean_probs * mean_probs.clamp_min(eps).log()
    ).sum(dim=-1)

    member_entropy = -(
        probs * probs.clamp_min(eps).log()
    ).sum(dim=-1)

    expected_entropy = member_entropy.mean(dim=0)
    mutual_information = predictive_entropy - expected_entropy

    return {
        "probabilities": mean_probs,
        "prediction": mean_probs.argmax(dim=-1),
        "predictive_entropy": predictive_entropy,
        "expected_entropy": expected_entropy,
        "mutual_information": mutual_information.clamp_min(0.0),
        "member_probabilities": probs,
    }
~~~

Mutual information có thể âm rất nhỏ do floating-point error; clamp ở đây chỉ loại bỏ sai số số học âm nhỏ. Nếu giá trị âm đáng kể, hãy kiểm tra cách tính, shape và số học thay vì dựa vào clamp để che lỗi.

### 10.1. Chạy ensemble tuần tự và song song

Đoạn code trên chạy từng member tuần tự. Có thể chạy song song nếu phần cứng đủ memory, nhưng batching nhiều model có thể không đơn giản do kiến trúc hoặc thiết bị khác nhau.

Khi benchmark, báo:
- Số members.
- Batch size.
- Sequential hay parallel inference.
- Peak memory.
- Latency end-to-end.
- Throughput.
- Tổng số parameters.

## 11. PyTorch: MC dropout cho classification

Mục tiêu là giữ dropout hoạt động trong inference, đồng thời giữ các module khác ở eval mode.

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F

DROPOUT_TYPES = (
    nn.Dropout,
    nn.Dropout1d,
    nn.Dropout2d,
    nn.Dropout3d,
    nn.AlphaDropout,
    nn.FeatureAlphaDropout,
)

def enable_mc_dropout(model):
    model.eval()
    for module in model.modules():
        if isinstance(module, DROPOUT_TYPES):
            module.train()

@torch.no_grad()
def mc_dropout_classification(model, x, num_passes=30, eps=1e-8):
    if num_passes < 2:
        raise ValueError("num_passes must be at least 2")

    enable_mc_dropout(model)
    pass_probs = []

    for _ in range(num_passes):
        logits = model(x)
        pass_probs.append(F.softmax(logits, dim=-1))

    probs = torch.stack(pass_probs, dim=0)  # [T, B, C]
    mean_probs = probs.mean(dim=0)

    predictive_entropy = -(
        mean_probs * mean_probs.clamp_min(eps).log()
    ).sum(dim=-1)

    pass_entropy = -(
        probs * probs.clamp_min(eps).log()
    ).sum(dim=-1)

    expected_entropy = pass_entropy.mean(dim=0)
    mutual_information = (
        predictive_entropy - expected_entropy
    ).clamp_min(0.0)

    return {
        "probabilities": mean_probs,
        "prediction": mean_probs.argmax(dim=-1),
        "predictive_entropy": predictive_entropy,
        "expected_entropy": expected_entropy,
        "mutual_information": mutual_information,
        "pass_probabilities": probs,
    }
~~~

Hàm đặt model ở eval trước, sau đó chỉ chuyển các dropout modules tiêu chuẩn sang train mode. BatchNorm vẫn giữ eval mode. Nếu forward dùng functional dropout với cờ training riêng, cần sửa model để có một chế độ MC dropout rõ ràng.

### 11.1. Khôi phục mode sau MC inference

Ví dụ trên để dropout modules ở train mode cho các lần gọi kế tiếp. Trong ứng dụng production, nên lưu và khôi phục trạng thái training/eval ban đầu, hoặc dùng context manager chuyên biệt để tránh làm thay đổi mode của model ngoài ý muốn.

Không bật chế độ train cho toàn mạng sau khi bật MC dropout nếu muốn BatchNorm giữ running statistics ở eval.

### 11.2. Chọn số passes

Có thể thử T = 10, 20, 30, 50 hoặc lớn hơn tùy ngân sách. So sánh:
- Mean probability thay đổi bao nhiêu.
- Entropy/MI có ổn định không.
- Ranking uncertainty có ổn định không.
- Latency tăng theo T.
- Lợi ích khi tăng T có đáng chi phí không.

Không chọn số passes bằng cách tối ưu trên test set.

## 12. PyTorch: regression ensemble và variance decomposition

Giả định mỗi member trả:
- mean: dự đoán \(\mu_s(x)\).
- log_var: log của aleatoric variance \(\sigma_s^2(x)\).

~~~python
import torch

@torch.no_grad()
def ensemble_regression(models, x):
    means = []
    variances = []

    for model in models:
        model.eval()
        mean, log_var = model(x)
        means.append(mean)
        variances.append(log_var.exp())

    means = torch.stack(means, dim=0)
    variances = torch.stack(variances, dim=0)

    predictive_mean = means.mean(dim=0)

    epistemic_var = means.var(dim=0, unbiased=False)
    aleatoric_var = variances.mean(dim=0)
    total_var = epistemic_var + aleatoric_var

    return {
        "mean": predictive_mean,
        "epistemic_variance": epistemic_var,
        "aleatoric_variance": aleatoric_var,
        "total_variance": total_var,
        "total_std": total_var.clamp_min(1e-12).sqrt(),
    }
~~~

Đây là variance decomposition cho mixture Gaussian khi mỗi member dự đoán variance có điều kiện. Nếu model chỉ dự đoán mean, bỏ aleatoric term và không gọi ensemble variance là tổng bất định.

### 12.1. MC dropout cho regression

Có thể áp dụng cùng cách tính cho nhiều stochastic forward passes của một model:
- Variance giữa các predicted means là proxy epistemic.
- Mean của predicted variances là aleatoric nếu model dự đoán variance có điều kiện.
- Tổng hai phần là predictive variance theo mixture approximation.

Cần xác minh dropout sampling không làm thay đổi các normalization statistics và variance head được train bằng likelihood phù hợp.

## 13. PyTorch: calibration metrics cơ bản

Ví dụ ECE dưới đây dùng confidence của lớp được dự đoán và correctness. Đây là ECE dạng top-label với các confidence bins đều nhau.

~~~python
import torch
import torch.nn.functional as F

@torch.no_grad()
def classification_metrics_from_probs(probs, labels, num_bins=15):
    confidence, predictions = probs.max(dim=-1)
    correct = predictions.eq(labels).float()

    ece = torch.zeros((), device=probs.device)
    bin_edges = torch.linspace(
        0.0, 1.0, num_bins + 1, device=probs.device
    )

    for index in range(num_bins):
        lower = bin_edges[index]
        upper = bin_edges[index + 1]

        if index == 0:
            in_bin = (confidence >= lower) & (confidence <= upper)
        else:
            in_bin = (confidence > lower) & (confidence <= upper)

        if in_bin.any():
            bin_accuracy = correct[in_bin].mean()
            bin_confidence = confidence[in_bin].mean()
            bin_fraction = in_bin.float().mean()
            ece += bin_fraction * (bin_accuracy - bin_confidence).abs()

    one_hot = F.one_hot(labels, num_classes=probs.size(-1)).float()
    brier = ((probs - one_hot) ** 2).sum(dim=-1).mean()
    nll = -probs.gather(
        1, labels.unsqueeze(1)
    ).clamp_min(1e-8).log().mean()

    return {
        "accuracy": correct.mean(),
        "ece": ece,
        "brier": brier,
        "nll": nll,
    }
~~~

Đây là ví dụ cho labels dạng class index và dữ liệu một nhãn mỗi mẫu. Với multilabel hoặc class imbalance, cần metric/calibration protocol phù hợp hơn. ECE phụ thuộc bins; nên báo thêm reliability diagram, NLL và Brier.

## 14. Temperature scaling trên validation

Temperature scaling là cách hiệu chỉnh xác suất sau training. Fit temperature trên validation logits hoặc log predictive probabilities; không fit trên test.

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F

def fit_temperature(validation_logits, validation_labels):
    log_temperature = nn.Parameter(torch.zeros(()))
    optimizer = torch.optim.LBFGS(
        [log_temperature],
        lr=0.1,
        max_iter=100,
    )

    def closure():
        optimizer.zero_grad()
        temperature = log_temperature.exp()
        loss = F.cross_entropy(
            validation_logits / temperature,
            validation_labels,
        )
        loss.backward()
        return loss

    optimizer.step(closure)
    return log_temperature.detach().exp()
~~~

Nếu dùng ensemble, có thể lấy log của predictive mean probabilities làm logits hiệu chỉnh rồi fit temperature trên validation. Giữ nguyên protocol giữa validation và test. Temperature scaling không làm model biết thêm về domain mới; nó chỉ điều chỉnh độ sắc của predictive probabilities theo dữ liệu hiệu chỉnh.

## 15. Uncertainty và OOD detection

Một hệ thống có thể dùng uncertainty score để ưu tiên review các mẫu có khả năng OOD. Ví dụ:
- Predictive entropy.
- Mutual information.
- Ensemble disagreement.
- Predictive variance trong regression.
- Density/feature distance bổ sung.

### 15.1. Không có uncertainty score nào bao phủ mọi OOD

Một số OOD samples rất giống ID về feature và có thể làm mọi member đồng thuận. Ngược lại, một mẫu ID mơ hồ có thể có entropy cao. Vì vậy:
- OOD detection cần test sets riêng theo từng shift.
- Error detection và OOD detection là hai mục tiêu khác nhau.
- Không đặt threshold chỉ dựa trên một split thuận lợi.
- Báo false positive/false negative ở threshold triển khai.

### 15.2. Threshold và operating point

Chọn threshold uncertainty dựa trên:
- Tỷ lệ review mà tổ chức có thể xử lý.
- Chi phí bỏ sót lỗi.
- Chi phí chuyển mẫu sang người đánh giá.
- Coverage mục tiêu.
- Performance theo subgroup.

Chọn threshold trên validation/calibration set; test dùng để đánh giá cuối.

## 16. Selective prediction và abstention

Selective prediction cho phép model trả lời khi đủ tin cậy và abstain khi uncertainty cao.

Với uncertainty score \(u(x)\), nhận dự đoán nếu:

\[
u(x)\le \tau.
\]

Coverage:

\[
Coverage(\tau)
=
\frac{1}{N}
\sum_i \mathbb 1[u(x_i)\le\tau].
\]

Selective risk:

\[
Risk(\tau)=
\frac{
\sum_i \mathbb 1[u(x_i)\le\tau]\mathbb 1[\hat y_i\ne y_i]
}{
\sum_i \mathbb 1[u(x_i)\le\tau]
}.
\]

Cần báo risk theo nhiều coverage levels. Một hệ thống có thể đạt risk thấp bằng cách từ chối gần hết mẫu; do đó chỉ báo risk mà không báo coverage là thiếu.

Abstention chỉ hữu ích nếu có fallback process: người đánh giá, model khác, thu thập thêm dữ liệu hoặc trả trạng thái không đủ thông tin.

## 17. Kiểm tra diversity giữa các member

Ensemble uncertainty chỉ có ý nghĩa khi các member có mức diversity phù hợp.

Có thể đo:
- Prediction disagreement rate.
- Pairwise error correlation.
- Pairwise KL divergence giữa predictive distributions.
- Variation theo class/domain.
- Ensemble gain so với từng member tốt nhất.
- Calibration của từng member và của ensemble.

Diversity quá thấp khiến ensemble gần như một model duy nhất. Diversity quá cao do model không học được task cũng không hữu ích; cần xem cùng accuracy/NLL.

### 17.1. Disagreement rate

Với dự đoán lớp của S members:

\[
D=
1-
\frac{
\max_c \sum_s \mathbb 1[\hat y_s=c]
}{S}.
\]

Disagreement cao cho biết member không đồng thuận về lớp. Đây là một uncertainty score đơn giản nhưng bỏ qua confidence và mức độ khác nhau giữa xác suất.

### 17.2. Error correlation

Nếu tất cả members mắc lỗi trên cùng một mẫu, ensemble có thể không giúp phát hiện lỗi đó. Hãy đo pairwise error correlation trên validation và OOD subsets, không chỉ accuracy tổng.

## 18. Quy trình đánh giá ensemble và MC dropout

Một protocol thực nghiệm nên gồm:

1. Xác định task, target population và các loại shift quan trọng.
2. Tạo train/validation/test splits theo entity, source hoặc thời gian phù hợp.
3. Huấn luyện một deterministic baseline.
4. Huấn luyện ensemble với nhiều seeds/trajectories.
5. Huấn luyện model với dropout phù hợp nếu dùng MC dropout.
6. Chọn số members và số MC passes bằng validation.
7. Tính predictive probabilities/means và uncertainty scores.
8. Đánh giá accuracy/task metric, NLL, Brier, ECE hoặc regression calibration.
9. Đánh giá error detection, risk-coverage và OOD splits.
10. Phân tích theo class, domain, subgroup và quality level.
11. Đo latency, throughput, memory và compute cost.
12. Fit calibration/threshold trên validation, khóa test.
13. Báo mean/std hoặc confidence intervals qua nhiều seeds.
14. Lưu checkpoint, preprocessing, seeds, inference settings và calibration parameters.

### 18.1. Bảng benchmark gợi ý

| Cấu hình | Members/passes | Task quality | NLL/ECE | Error detection | Latency |
|---|---:|---:|---:|---:|---:|
| Single model | 1 | ... | ... | ... | ... |
| Deep ensemble | 3 | ... | ... | ... | ... |
| Deep ensemble | 5 | ... | ... | ... | ... |
| MC dropout | 10 | ... | ... | ... | ... |
| MC dropout | 30 | ... | ... | ... | ... |
| MC dropout | 50 | ... | ... | ... | ... |

Các ô là kết quả cần đo, không phải giá trị mặc định. So sánh trên cùng hardware, batch size, input resolution và preprocessing.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Gọi confidence cao là uncertainty thấp và kết luận đáng tin | Mô hình có thể tự tin sai | Đo calibration và OOD robustness |
| Đồng nhất aleatoric với epistemic | Chọn sai biện pháp xử lý | Phân tích noise dữ liệu và disagreement |
| Lấy trung bình logits rồi gọi là predictive mixture | Sai cách tổng hợp xác suất | Softmax từng member rồi average probabilities |
| MC dropout chỉ chạy một pass | Không ước lượng được variation | Dùng nhiều stochastic passes |
| Bật chế độ train toàn mạng khi MC inference | BatchNorm statistics có thể thay đổi | Eval toàn model, chỉ bật dropout |
| Dùng dropout ở inference khi chưa train với dropout | Uncertainty không đáng tin | Giữ dropout configuration nhất quán |
| Ensemble members giống hệt nhau | Thiếu diversity | Độc lập initialization/training trajectories |
| Chỉ báo predictive entropy | Không phân tích disagreement | Báo expected entropy và MI khi phù hợp |
| Chỉ báo ECE | Bỏ qua ranking và proper scoring | Kết hợp NLL, Brier, risk-coverage |
| Dùng test để fit temperature/threshold | Test leakage | Fit trên validation/calibration split |
| Coi uncertainty cao là OOD chắc chắn | ID ambiguity cũng có thể cao | Đánh giá riêng ID errors và OOD |
| Chỉ báo risk mà không báo coverage | Hệ thống có thể từ chối gần hết mẫu | Báo risk-coverage curve |
| Dùng Gaussian interval mà không đo coverage | Interval có thể miscalibrated | Đo coverage/width theo split và subgroup |
| Bỏ qua latency của nhiều passes | Ước lượng sai chi phí triển khai | Benchmark end-to-end |

## 20. Ví dụ ứng dụng theo modality

### 20.1. Computer vision

Một ensemble phân loại ảnh sản phẩm có thể bất đồng mạnh trên góc chụp hiếm hoặc vật thể bị che khuất. Predictive entropy cao có thể phản ánh ảnh mơ hồ; MI cao có thể cho thấy các model học các decision boundaries khác nhau.

Đánh giá thêm theo camera/site, background, object size và corruption. Không mặc định mọi ảnh có MI thấp đều nằm trong phân phối.

### 20.2. Audio

MC dropout trên audio encoder có thể ước lượng variation giữa các lần dự đoán cho đoạn âm thanh có nhiều nguồn chồng lấn. Aleatoric uncertainty có thể cao vì tiếng ồn; epistemic proxy có thể cao khi microphone hoặc môi trường khác train.

Đánh giá theo device, sample rate, speaker, noise condition và event class.

### 20.3. NLP

Ensemble có thể bất đồng trên câu đa nghĩa, câu rất ngắn hoặc domain-specific terms. Calibration cần kiểm tra theo intent/class và domain. OOD text có thể vẫn tạo softmax confidence cao nếu tokenizer và encoder map nó vào vùng feature quen thuộc.

### 20.4. Time series

Regression ensemble có thể tạo predictive variance lớn ở horizon xa hoặc khi chuỗi có regime mới. Tách mean disagreement khỏi predicted observation variance để biết uncertainty tăng do mô hình hay do nhiễu quan sát.

Đánh giá coverage theo horizon, sensor, season và temporal split.

### 20.5. Graph

Ensemble GNN có thể bất đồng ở node ít neighborhood context hoặc graph domain mới. Cần group split theo graph/entity để tránh node hoặc subgraph leakage. Đánh giá uncertainty theo node degree, graph size, label frequency và graph source.

## 21. Bài tập tự luyện

**Bài 1 — Aleatoric và epistemic.** Một ảnh bị mờ khiến nhiều annotator không thống nhất nhãn. Một mẫu khác thuộc loại thiết bị chưa xuất hiện trong training. Hãy phân loại nguồn bất định chính và đề xuất dữ liệu cần thu thập.

**Bài 2 — Predictive entropy.** Có hai model dự đoán cùng một mẫu với xác suất [0,98; 0,02] và [0,97; 0,03]. So sánh mức đồng thuận với trường hợp [0,98; 0,02] và [0,02; 0,98]. Đại lượng nào thể hiện disagreement?

**Bài 3 — MC dropout.** Vì sao cần nhiều forward passes? Tại sao không nên bật chế độ train cho toàn mạng khi muốn giữ BatchNorm running statistics cố định?

**Bài 4 — Regression decomposition.** Ba model dự đoán means 10, 11, 9; mỗi model dự đoán aleatoric variance lần lượt 1, 2, 3. Tính predictive mean, between-model variance, mean aleatoric variance và total variance theo công thức population variance.

**Bài 5 — Calibration.** Một model có accuracy 92% nhưng confidence trung bình 99%. Dấu hiệu này gợi ý điều gì? Hãy nêu ba metric hoặc biểu đồ để kiểm tra.

**Bài 6 — Selective prediction.** Hệ thống có risk 2% tại coverage 30% và risk 8% tại coverage 90%. Giải thích trade-off và vì sao không thể chỉ báo risk thấp nhất.

**Bài 7 — OOD detection.** Deep ensemble cho MI thấp trên một tập OOD nhưng accuracy gần 0. Vì sao điều này có thể xảy ra? Hãy đề xuất cách bổ sung đánh giá.

**Bài 8 — Thiết kế benchmark.** Bạn triển khai mô hình phân loại ảnh trong môi trường có nhiều camera và điều kiện ánh sáng. Hãy thiết kế so sánh single model, deep ensemble và MC dropout; định nghĩa ID/OOD splits, calibration protocol, error detection metrics, risk-coverage, latency và cách chọn threshold mà không dùng test để tuning.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Ảnh mờ và bất đồng annotator chủ yếu gợi ý aleatoric ambiguity; thiết bị chưa từng thấy gợi ý epistemic uncertainty do thiếu coverage. Thu thêm annotation/quan sát tốt hơn cho trường hợp đầu; thu dữ liệu đại diện từ thiết bị mới cho trường hợp sau.
2. Cặp đầu gần đồng thuận; cặp sau bất đồng mạnh dù từng model đều tự tin. Mutual information hoặc disagreement giữa predictions phản ánh khác biệt này; predictive entropy của mean distribution cũng thay đổi.
3. Nhiều passes tạo mẫu từ các dropout masks khác nhau để ước lượng phân phối dự đoán. Bật chế độ train toàn mạng có thể cập nhật BatchNorm running stats và làm output phụ thuộc batch; đặt eval toàn model rồi chỉ bật dropout modules.
4. Mean là 10. Population variance của [10,11,9] là \((0^2+1^2+(-1)^2)/3=2/3\). Mean aleatoric variance là \((1+2+3)/3=2\). Total variance là \(2+2/3=8/3\).
5. Gợi ý overconfidence/miscalibration. Kiểm tra reliability diagram/ECE, NLL và Brier score; phân tích theo class/subgroup.
6. Risk thấp ở coverage 30% nghĩa là hệ thống chỉ chấp nhận phần nhỏ mẫu dễ, còn 70% bị abstain. Cần báo toàn bộ risk-coverage curve, workload/fallback cost và chất lượng ở coverage vận hành.
7. Các members có thể cùng mắc lỗi do shared architecture/data bias hoặc OOD nằm trong vùng representation quen thuộc. Bổ sung nhiều loại OOD, source-heldout splits, feature/density baselines, calibration/error analysis và không xem MI là detector hoàn hảo.
8. Dùng group split theo camera/site và temporal holdout; fit temperature và threshold trên validation/calibration set; test gồm ID và held-out camera/lighting OOD; so accuracy, NLL, Brier, ECE, AUROC/AUPR error/OOD, risk-coverage, latency/memory qua nhiều seeds; chọn operating point theo review capacity và risk budget trên validation rồi khóa test.

</details>

## Ghi nhớ khi áp dụng

- Aleatoric uncertainty đến từ noise/ambiguity vốn có trong dữ liệu; epistemic uncertainty đến từ thiếu kiến thức hoặc bất định của mô hình.
- Deep ensemble tổng hợp dự đoán từ nhiều model độc lập; MC dropout lấy nhiều stochastic predictions từ một model có dropout bật ở inference.
- Với classification, softmax từng member/pass rồi average probabilities để tạo predictive mixture.
- Predictive entropy đo độ phân tán của predictive distribution; expected entropy đo mơ hồ trung bình từng pass; mutual information đo phần bất đồng giữa các passes như proxy epistemic.
- Với regression ensemble, between-model variance là proxy epistemic; average predicted variance có thể biểu diễn aleatoric; tổng hai phần cho predictive variance dưới giả định phù hợp.
- MC dropout cần nhiều passes; giữ BatchNorm ở eval và chỉ bật dropout modules.
- Calibration khác accuracy và uncertainty ranking; báo NLL, Brier, ECE cùng reliability diagrams.
- Đánh giá uncertainty bằng error detection, risk-coverage, OOD splits và interval coverage; không chỉ nhìn confidence.
- Chọn temperature, threshold và số passes bằng validation; khóa test cho đánh giá cuối.
- Ensemble và MC dropout không bảo đảm phát hiện mọi OOD hoặc mọi dự đoán tự tin sai; cần kiểm tra theo domain, class và subgroup.
