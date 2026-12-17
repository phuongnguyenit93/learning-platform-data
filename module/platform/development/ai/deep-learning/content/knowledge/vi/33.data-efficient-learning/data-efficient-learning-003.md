# Kiểm soát chất lượng pseudo-label và lỗi tự khuếch đại

Khi dữ liệu có nhãn khan hiếm, mô hình có thể tận dụng dữ liệu chưa gán nhãn bằng cách tự dự đoán nhãn cho chúng. Những dự đoán được dùng làm nhãn huấn luyện tạm thời gọi là **pseudo-label**. Cách làm này giúp mở rộng tín hiệu giám sát với chi phí annotation thấp, nhưng cũng tạo ra rủi ro: mô hình có thể học lại chính những dự đoán sai của mình, làm lỗi ban đầu lan rộng và ngày càng tự tin.

Hiện tượng đó thường được gọi là **confirmation bias** hoặc lỗi tự khuếch đại trong self-training. Nếu mô hình gán nhầm một nhóm mẫu, rồi dùng các nhãn sai ấy để cập nhật, ranh giới quyết định có thể dịch chuyển theo hướng củng cố nhầm lẫn. Ở vòng tiếp theo, mô hình có thể dự đoán cùng nhãn sai với confidence cao hơn, khiến bộ lọc tiếp tục chấp nhận chúng.

Kiểm soát pseudo-label vì vậy không chỉ là đặt một confidence threshold. Cần đo đồng thời **độ chính xác của nhãn được chọn (precision)**, **tỷ lệ dữ liệu được sử dụng (coverage)**, calibration, sai lệch theo lớp, uncertainty, độ ổn định qua augmentation và tác động lên mô hình cuối. Bài học này trình bày cách xây dựng quy trình self-training có kiểm soát, cách dùng teacher-student/EMA và weak-strong consistency, cùng các phép kiểm tra để phát hiện lỗi trước khi chúng tích lũy.

Bài học thuộc chương **Học ít dữ liệu** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Pseudo-label là giả thuyết do mô hình tạo ra, không phải ground truth. Chỉ mở rộng tập huấn luyện khi có bằng chứng rằng nhãn được chọn đủ tin cậy và việc thêm chúng cải thiện kết quả trên validation độc lập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích pseudo-labeling và self-training trong học ít dữ liệu.
2. Phân biệt hard pseudo-label, soft pseudo-label và consistency target.
3. Mô tả confirmation bias và cơ chế lỗi tự khuếch đại qua nhiều vòng.
4. Đánh giá trade-off giữa pseudo-label precision và coverage.
5. Giải thích vì sao confidence cao không đồng nghĩa dự đoán đúng.
6. Dùng calibration, entropy, margin và ensemble disagreement để đánh giá uncertainty.
7. Thiết kế confidence threshold toàn cục hoặc theo lớp.
8. Xử lý class imbalance và pseudo-label distribution skew.
9. Áp dụng weak-strong augmentation, EMA teacher và FixMatch-style training.
10. Kết hợp filtering, curriculum, diversity sampling và human review.
11. Nhận diện OOD samples, label noise và support mismatch.
12. Viết PyTorch training step với unlabeled data và masked pseudo-label loss.
13. Đo precision, coverage, per-class quality và tác động của pseudo-labels.
14. Thiết kế self-training protocol tránh leakage và kiểm soát các vòng lặp.

## 2. Pseudo-labeling trong học ít dữ liệu

### 2.1. Thiết lập dữ liệu

Giả sử có tập nhỏ có nhãn:

\[
\mathcal D_L=\{(x_i,y_i)\}_{i=1}^{N_L}
\]

và tập lớn chưa gán nhãn:

\[
\mathcal D_U=\{u_j\}_{j=1}^{N_U}.
\]

Thông thường \(N_U\) lớn hơn nhiều so với \(N_L\). Mô hình đầu tiên được huấn luyện trên \(\mathcal D_L\), sau đó dự đoán nhãn cho các mẫu trong \(\mathcal D_U\).

### 2.2. Sinh pseudo-label

Với classifier \(f_\theta\), xác suất dự đoán:

\[
p_\theta(y\mid u)=\operatorname{softmax}(f_\theta(u)).
\]

Nhãn cứng:

\[
\hat y(u)=\arg\max_y p_\theta(y\mid u).
\]

Confidence tương ứng:

\[
c(u)=\max_y p_\theta(y\mid u).
\]

Pseudo-label có thể được chọn nếu confidence vượt ngưỡng hoặc thỏa thêm các tiêu chí chất lượng khác.

### 2.3. Self-training

Quy trình lặp cơ bản:

1. Huấn luyện model trên dữ liệu có nhãn;
2. Dự đoán nhãn cho dữ liệu chưa gán nhãn;
3. Lọc những dự đoán được xem là đủ tin cậy;
4. Kết hợp pseudo-labeled samples với dữ liệu có nhãn;
5. Huấn luyện lại hoặc tiếp tục fine-tune;
6. Lặp lại nếu validation cho thấy có lợi.

### 2.4. Semi-supervised learning

Pseudo-labeling là một họ kỹ thuật trong semi-supervised learning. Các phương pháp consistency regularization cũng có thể tạo target từ teacher hoặc prediction của một view khác, ngay cả khi không thêm pseudo-label cố định vào dataset. Cần mô tả rõ target được cập nhật theo từng step hay lưu thành nhãn qua nhiều vòng.

## 3. Hard pseudo-label và soft pseudo-label

### 3.1. Hard pseudo-label

Hard label chỉ giữ class có xác suất lớn nhất:

\[
\hat y=\arg\max_k p_k.
\]

Loss thường dùng là cross-entropy:

\[
\mathcal L_U^{hard}
=
-\log p_\theta(\hat y\mid u).
\]

Ưu điểm là đơn giản, dễ tính và tương thích với supervised classification. Nhược điểm là bỏ thông tin về các class thay thế và có thể biến một dự đoán chưa chắc chắn thành nhãn tuyệt đối.

### 3.2. Soft pseudo-label

Soft pseudo-label giữ vector xác suất:

\[
q_k(u)\approx P(Y=k\mid u).
\]

Có thể dùng cross-entropy mềm hoặc KL divergence:

\[
\mathcal L_U^{soft}
=
-\sum_k q_k(u)\log p_\theta(k\mid u).
\]

Soft labels thể hiện uncertainty và quan hệ giữa các class. Tuy nhiên, nếu teacher sai hoặc miscalibrated, phân phối mềm vẫn có thể truyền bias; soft labels không tự động an toàn hơn hard labels.

### 3.3. Temperature sharpening

Có thể điều chỉnh xác suất teacher:

\[
q_k=
\frac{\exp(z_k/T)}
{\sum_j\exp(z_j/T)}.
\]

- \(T<1\): phân phối sắc nét hơn;
- \(T=1\): giữ nguyên softmax;
- \(T>1\): phân phối mềm hơn.

Sharpening làm teacher target quyết đoán hơn nhưng có thể khuếch đại nhầm lẫn nếu dự đoán ban đầu sai. Chọn T bằng validation, không chọn chỉ vì training loss giảm.

### 3.4. Khi nào chọn loại nào?

Hard labels phù hợp khi classifier đủ calibrated, selection precision cao và task có class rời rạc rõ. Soft labels hữu ích khi các class gần nhau hoặc cần giữ uncertainty. Với regression, pseudo-target thường là giá trị liên tục kèm uncertainty/variance thay vì argmax.

## 4. Chất lượng pseudo-label: precision và coverage

### 4.1. Precision của tập được chọn

Nếu có nhãn audit cho một tập target đại diện, pseudo-label precision:

\[
\operatorname{Precision}_{PL}
=
\frac{\#\{\text{pseudo-label đúng trong tập được chọn}\}}
{\#\{\text{pseudo-label được chọn}\}}.
\]

Precision đo độ tin cậy của các nhãn đã chấp nhận.

### 4.2. Coverage

\[
\operatorname{Coverage}
=
\frac{\#\{\text{unlabeled samples được chọn}\}}
{N_U}.
\]

Coverage đo lượng dữ liệu được đưa vào training. Threshold cao thường giảm coverage và có thể tăng precision, nhưng quan hệ này không được bảo đảm nếu confidence miscalibrated hoặc distribution shift.

### 4.3. Quality-coverage curve

Thay đổi threshold \(\tau\), đo precision và coverage trên cùng một audit set. Đồ thị này cho thấy mức độ đánh đổi giữa độ tin cậy và lượng dữ liệu. Chọn operating point theo chi phí nhãn sai, nhu cầu coverage và validation performance.

### 4.4. Per-class precision và coverage

Precision tổng có thể che class hiếm có chất lượng thấp. Báo số pseudo-label được chọn theo từng class, precision theo class, coverage theo class, confusion matrix giữa pseudo-label và audit label, và tỷ lệ class không có pseudo-label.

Nếu một class bị bỏ qua, model có thể ngày càng thiên về các class dễ.

### 4.5. Ví dụ

Giả sử 10.000 unlabeled samples có 3 lớp. Threshold toàn cục chọn 2.000 mẫu, precision tổng 96%. Nhưng class 2 chỉ có 30 pseudo-label với precision 60%, trong khi class 0 có 1.500 mẫu với precision 98%. Một con số tổng cao chưa đủ để kết luận quy trình an toàn; cần quyết định class 2 có cần thêm nhãn người, threshold riêng hay điều chỉnh sampling.

## 5. Confirmation bias và lỗi tự khuếch đại

### 5.1. Vòng lặp tự củng cố

Một vòng lặp điển hình:

1. Model ban đầu dự đoán sai một số unlabeled samples;
2. Bộ lọc chấp nhận các dự đoán sai nhưng confidence cao;
3. Các nhãn sai trở thành mục tiêu supervised;
4. Student điều chỉnh ranh giới để khớp pseudo-label;
5. Teacher/student tiếp tục dự đoán sai trên các mẫu tương tự;
6. Confidence tăng vì model đã học lại nhãn do chính nó tạo;
7. Vòng tiếp theo chọn thêm các mẫu sai cùng kiểu.

Đây là confirmation bias: mô hình ưu tiên bằng chứng phù hợp với dự đoán hiện tại và làm giảm cơ hội sửa niềm tin sai.

### 5.2. Vì sao confidence có thể tăng trong khi accuracy giảm?

Cross-entropy khuyến khích model khớp nhãn training. Nếu pseudo-label sai, tối ưu loss vẫn có thể làm xác suất của class sai tăng. Confidence đo mức độ model tin vào prediction, không trực tiếp đo xác suất prediction đúng khi dữ liệu thay đổi.

### 5.3. Sai lầm lan truyền theo cụm

Các mẫu gần nhau trong feature space thường nhận dự đoán giống nhau. Nếu một vùng bị gán nhầm class, pseudo-labeling có thể củng cố sai lầm cho cả cụm. Augmentation không bảo toàn nhãn hoặc domain shift cũng có thể làm lỗi tập trung theo nhóm.

### 5.4. Feedback loop theo lớp

Nếu model ưu tiên class đa số, class đó nhận nhiều pseudo-label hơn. Training tiếp tục củng cố class đa số; class hiếm có ít pseudo-label và ít cơ hội cải thiện. Phân phối pseudo-label ngày càng lệch, ngay cả khi target class prior ban đầu không lệch như vậy.

### 5.5. Dấu hiệu cảnh báo

- Coverage tăng nhanh nhưng audit precision giảm;
- Pseudo-label histogram lệch hơn theo từng vòng;
- Một số class gần như biến mất;
- Confidence trung bình tăng nhưng validation macro-F1 giảm;
- Teacher và student đồng thuận cao nhưng audit disagreement với ground truth cũng cao;
- Một nhóm domain/device/time có lỗi tập trung;
- Model dự đoán gần như cùng một class cho nhiều augmentation khác nhau.

## 6. Mô hình hóa rủi ro của pseudo-label selection

### 6.1. Conditional error trong tập được chọn

Đặt \(S_\tau=\{u:c(u)\ge\tau\}\). Rủi ro pseudo-label có điều kiện:

\[
R_{PL}(\tau)
=
P(\hat Y\ne Y\mid U\in S_\tau).
\]

Precision là \(1-R_{PL}\) trên population audit phù hợp. Nếu confidence calibration không giữ trên target, threshold không đảm bảo rủi ro thấp.

### 6.2. Selection bias

Những mẫu được chọn thường là mẫu dễ hoặc thuộc class phổ biến. Precision cao trên selected set không có nghĩa model hoạt động tốt trên toàn bộ target distribution. Cần báo cả coverage và kết quả trên target test đại diện.

### 6.3. Pseudo-label noise không nhất thiết ngẫu nhiên

Nếu lỗi chủ yếu xảy ra giữa hai class cụ thể hoặc trên một domain phụ, label noise là structured. Các phương pháp giả định noise ngẫu nhiên có thể thất bại. Phải phân tích confusion theo class/domain và kiểm tra mẫu lỗi.

### 6.4. Chi phí nhãn sai không đồng đều

Trong phát hiện bệnh hiếm hoặc lỗi an toàn, false negative có thể đắt hơn false positive. Threshold và selection policy nên phản ánh task cost, nhưng cần validation có nhãn đủ đại diện và không được tune trên test.

## 7. Confidence không đồng nghĩa correctness

### 7.1. Softmax confidence

Softmax chuẩn hóa logits thành tổng xác suất bằng 1. Giá trị max cao cho biết class đứng đầu cách các class khác như thế nào theo logits; nó không bảo đảm xác suất đúng được hiệu chỉnh.

### 7.2. Calibration

Model calibrated nếu trong các dự đoán có confidence xấp xỉ q, tỷ lệ đúng quan sát được cũng xấp xỉ q. Calibration có thể thay đổi theo domain, class và thời gian.

### 7.3. Reliability diagram

Chia predictions thành bins theo confidence. Với mỗi bin, so sánh mean confidence và empirical accuracy. Khoảng cách giữa hai đại lượng cho thấy miscalibration.

### 7.4. ECE và Brier score

Expected Calibration Error:

\[
ECE=\sum_{b=1}^{B}\frac{|S_b|}{N}
\left|\operatorname{acc}(S_b)-\operatorname{conf}(S_b)\right|.
\]

Brier score cho multi-class:

\[
BS=\frac1N\sum_{i=1}^{N}\sum_{k=1}^{K}
(p_{ik}-\mathbb 1[y_i=k])^2.
\]

ECE phụ thuộc cách chia bins; Brier kết hợp calibration và discrimination. Báo thêm NLL và reliability plot khi cần.

### 7.5. Temperature scaling

Dùng validation set có nhãn để fit temperature T trên logits:

\[
p_T(y\mid x)=\operatorname{softmax}(z/T).
\]

Temperature scaling thay độ sắc của phân phối nhưng không đổi argmax. Validation phải đại diện cho domain nơi pseudo-labels được chọn; calibration source-only có thể không chuyển sang target.

## 8. Uncertainty: epistemic và aleatoric

### 8.1. Aleatoric uncertainty

Đây là uncertainty nội tại của quan sát, ví dụ ảnh mờ, âm thanh nhiễu hoặc hai class có đặc trưng chồng lấn. Thêm dữ liệu cùng chất lượng không nhất thiết loại bỏ hoàn toàn uncertainty này.

### 8.2. Epistemic uncertainty

Đây là uncertainty do model chưa biết đủ về vùng dữ liệu. Nó có thể giảm khi có thêm dữ liệu đại diện hoặc một mô hình tốt hơn. OOD samples thường làm epistemic uncertainty tăng, nhưng không phải detector nào cũng đáng tin.

### 8.3. Entropy

Với prediction distribution p:

\[
H(p)=-\sum_kp_k\log p_k.
\]

Entropy thấp thể hiện prediction tập trung. Tuy nhiên, model có thể rất tự tin trên OOD data, nên entropy thấp không đủ để xác nhận sample in-distribution.

### 8.4. Margin

Margin giữa hai class có xác suất cao nhất:

\[
m(u)=p_{(1)}(u)-p_{(2)}(u).
\]

Margin lớn có thể cho thấy class đứng đầu tách biệt hơn, nhưng vẫn phụ thuộc calibration và model quality.

### 8.5. Ensemble disagreement

Huấn luyện nhiều models với initialization/data order khác nhau. Đo variance hoặc disagreement giữa predictions. Các model không đồng thuận là tín hiệu uncertainty hữu ích; ensemble đồng thuận vẫn có thể sai nếu mọi model cùng bias hoặc dùng cùng dữ liệu lệch.

### 8.6. Test-time augmentation disagreement

Dự đoán nhiều view hợp lệ của cùng sample. Nếu class thay đổi mạnh dưới augmentation được cho là semantics-preserving, sample có thể không ổn định. Không dùng augmentation làm thay đổi nhãn như flip chữ số 6 thành 9 nếu task không invariant với phép biến đổi đó.

## 9. Confidence threshold và các chiến lược chọn mẫu

### 9.1. Global threshold

Chọn mẫu nếu:

\[
c(u)\ge\tau.
\]

Đơn giản và dễ kiểm tra. Nhưng một threshold chung có thể thiên vị class dễ hoặc class có confidence scale khác nhau.

### 9.2. Class-wise threshold

Dùng ngưỡng riêng:

\[
c(u)\ge\tau_{\hat y(u)}.
\]

Threshold theo class có thể cải thiện precision cho class khó, nhưng cần đủ audit examples để ước lượng. Nếu class hiếm có rất ít mẫu, threshold estimate có variance cao.

### 9.3. Top-k hoặc quota

Chọn số lượng tối đa theo class hoặc theo batch. Quota tránh class đa số chiếm hết pseudo-label set, nhưng nếu quota ép class hiếm có dự đoán yếu, nó có thể đưa thêm nhãn sai. Chỉ dùng quota với class prior/coverage assumptions có căn cứ.

### 9.4. Threshold thích nghi

Một số phương pháp điều chỉnh threshold theo class learning status hoặc confidence distribution, ví dụ FlexMatch/Curriculum Pseudo Labeling. Threshold thích nghi cần log theo epoch để tránh feedback loop không quan sát được.

### 9.5. Confidence weighting

Có thể gán trọng số cho pseudo-label dựa trên confidence:

\[
\mathcal L_U=
\frac{\sum_iw_i\ell(\hat y_i,p_\theta(u_i))}
{\sum_iw_i+\epsilon}.
\]

Confidence weighting giảm ảnh hưởng của mẫu kém tự tin, nhưng nếu confidence sai calibration thì mẫu sai vẫn có thể nhận trọng số lớn. Kết hợp với filtering, clipping và audit.

### 9.6. Chọn theo nhiều tín hiệu

Một selection policy có thể yêu cầu đồng thời confidence, augmentation consistency, ensemble agreement và in-distribution score. Nhiều bộ lọc có thể tăng precision nhưng làm coverage giảm mạnh; đo trade-off thay vì thêm điều kiện một cách tùy tiện.

## 10. Class imbalance và pseudo-label distribution skew

### 10.1. Class imbalance ban đầu

Nếu labeled set mất cân bằng, classifier có thể học prior sai và confidence thấp ở class hiếm. Pseudo-labeling thường kế thừa bias đó.

### 10.2. Class imbalance trong unlabeled pool

Target class prior có thể khác source prior. Một pseudo-label histogram lệch chưa chắc là lỗi nếu target distribution thật sự lệch; cần prior estimate hoặc audit subset để phân biệt.

### 10.3. Distribution alignment

Một số SSL methods điều chỉnh marginal prediction distribution về prior kỳ vọng. Cách này hữu ích nếu prior biết hoặc ước lượng tốt. Nếu prior assumption sai, alignment có thể ép model gán nhãn theo tỷ lệ không đúng.

### 10.4. Class-wise threshold và sampling

Có thể chọn threshold riêng, cap số pseudo-label mỗi class hoặc oversample class hiếm. Các biện pháp này kiểm soát lượng dữ liệu, không tự sửa nhãn sai. Báo per-class precision và số lượng thực tế.

### 10.5. Long-tail classes

Với class rất hiếm, confidence có thể thấp vì thiếu dữ liệu chứ không phải sample sai. Nên dùng targeted annotation, few-shot support, prototype/metric learning hoặc class-specific augmentation hợp lệ thay vì chỉ hạ threshold mạnh.

## 11. Weak-strong augmentation và consistency

### 11.1. Ý tưởng

Teacher dự đoán trên weakly augmented view, student học trên strongly augmented view của cùng sample. Mục tiêu là prediction ổn định dưới các biến đổi được cho là giữ nguyên nhãn.

\[
\hat y(u)=
\arg\max p_{\theta_T}(y\mid a_w(u)).
\]

Student nhận \(a_s(u)\) và được huấn luyện để dự đoán nhãn teacher:

\[
\mathcal L_U=
\mathbb 1[c(u)\ge\tau]
\ell(p_{\theta_S}(y\mid a_s(u)),\hat y(u)).
\]

### 11.2. Weak augmentation

Weak augmentation thường là biến đổi nhẹ để teacher giữ dự đoán ổn định, ví dụ crop/flip hợp lệ hoặc jitter nhỏ.

### 11.3. Strong augmentation

Strong augmentation có thể dùng color jitter, RandAugment, noise, masking hoặc mixup/cutout tùy task. Phải bảo đảm semantics và label mapping vẫn đúng.

### 11.4. Consistency không tự sửa nhãn sai

Nếu teacher sai và cả weak/strong views đều duy trì cùng một bias, student sẽ học sai ổn định. Consistency là regularizer, không phải oracle. Cần audit pseudo-label quality và theo dõi các nhóm lỗi.

## 12. EMA teacher và Mean Teacher

### 12.1. Cập nhật EMA

Teacher parameters là exponential moving average của student:

\[
\theta_T\leftarrow
\alpha\theta_T+(1-\alpha)\theta_S.
\]

Alpha gần 1 làm teacher thay đổi chậm hơn, giảm nhiễu do từng optimizer step.

### 12.2. Vai trò

Teacher tạo targets ổn định hơn student hiện tại. Student học từ các targets đó trên augmented inputs. EMA có thể giảm dao động và confirmation bias do prediction thay đổi liên tục, nhưng teacher vẫn kế thừa lỗi có hệ thống của student.

### 12.3. Warm-up

Ở đầu training, student chưa đủ tốt. Có thể warm-up supervised learning trước, sau đó tăng dần unsupervised loss weight hoặc threshold coverage. Đưa pseudo-labels vào quá sớm có thể làm model củng cố lỗi khởi tạo.

### 12.4. Buffers và BatchNorm

EMA thường áp dụng cho trainable parameters; BatchNorm running buffers cần chính sách rõ, ví dụ copy từ student hoặc cập nhật riêng. Không nên vô tình EMA integer counters. Với model dùng GroupNorm/LayerNorm, vấn đề running statistics ít hơn.

### 12.5. Teacher không phải model độc lập

Teacher EMA và student cùng chia sẻ lịch sử học, dữ liệu và kiến trúc. Đồng thuận teacher-student không tương đương hai nguồn bằng chứng độc lập. Ensemble đa dạng hoặc human audit có thể phát hiện bias mà EMA không thấy.

## 13. FixMatch-style pseudo-labeling

FixMatch kết hợp pseudo-label hard từ weak augmentation với consistency loss trên strong augmentation:

1. Lấy labeled batch và unlabeled batch;
2. Tính supervised cross-entropy trên labeled data;
3. Teacher hoặc student eval view tạo prediction trên weak augmentation;
4. Chọn pseudo-label nếu confidence vượt threshold;
5. Student dự đoán strong augmentation;
6. Tính unsupervised loss chỉ trên selected samples;
7. Cộng supervised và weighted unsupervised losses.

Objective:

\[
\mathcal L=
\mathcal L_s+
\lambda_u\mathcal L_u.
\]

Với hard pseudo-label:

\[
\mathcal L_u=
\frac{1}{B_U}\sum_i
\mathbb 1[\max p_i\ge\tau]
H(\hat y_i,p_\theta(y\mid a_s(u_i))).
\]

Một số implementation chuẩn hóa theo batch size, một số chuẩn hóa theo số mẫu được chọn. Hai cách có scale khác nhau; phải ghi rõ và giữ nhất quán khi tune \(\lambda_u\).

## 14. Curriculum và lịch mở rộng pseudo-labels

### 14.1. Supervised warm-up

Huấn luyện ban đầu trên labeled set để model có khả năng phân biệt cơ bản trước khi dùng unlabeled targets.

### 14.2. Start high, expand carefully

Bắt đầu threshold cao để ưu tiên precision, sau đó có thể giảm threshold khi validation/audit cho thấy chất lượng vẫn đạt yêu cầu. Không hạ threshold chỉ vì coverage thấp.

### 14.3. Per-class curriculum

Mở rộng từng class dựa trên chất lượng pseudo-label theo class. Class dễ có thể đạt precision cao sớm; class khó cần thêm nhãn người hoặc model capacity thay vì bị ép theo cùng schedule.

### 14.4. Loss ramp-up

Tăng \(\lambda_u\) từ nhỏ lên mức mục tiêu theo epoch/step. Ramp-up giảm tác động của pseudo-label noise khi model còn yếu. Tuy nhiên, nếu pseudo-labels vẫn sai, tăng dần loss chỉ làm lỗi tích lũy chậm hơn.

### 14.5. Stopping rule

Dừng vòng self-training nếu validation metric không cải thiện, audit precision giảm, class coverage suy sụp, calibration xấu đi hoặc pseudo-labels mới chủ yếu là duplicates. Không cần tiếp tục thêm vòng chỉ vì còn unlabeled data.

## 15. Filtering ngoài confidence

### 15.1. Augmentation consistency

Giữ mẫu nếu nhiều views hợp lệ cho cùng prediction hoặc distribution đủ gần. Cần chọn augmentation đúng semantics.

### 15.2. Ensemble agreement

Giữ mẫu khi nhiều models độc lập dự đoán nhất quán. Chi phí inference/training tăng và ensemble có thể cùng bias.

### 15.3. Prototype/nearest-neighbor checks

So embedding với prototypes hoặc labeled neighbors. Một pseudo-label rất tự tin nhưng xa mọi cluster labeled của class đó có thể cần audit. Prototype phụ thuộc embedding quality và class coverage.

### 15.4. OOD detection

Có thể dùng energy score, distance trong embedding space, density estimate hoặc outlier detector để từ chối mẫu ngoài phân phối. Softmax confidence không phải OOD detector đáng tin cậy.

### 15.5. Diversity-aware selection

Chọn các mẫu vừa tin cậy vừa đa dạng trong feature space, tránh đưa hàng nghìn near-duplicates vào training. Cách này cải thiện coverage vùng dữ liệu nhưng cần tránh loại bỏ các biến thể hiếm quan trọng.

### 15.6. Human-in-the-loop

Chuyển các mẫu uncertainty cao, class hiếm, disagreement lớn hoặc có chi phí sai cao cho annotator. Active learning có thể ưu tiên mẫu có expected information gain hoặc đại diện cho vùng chưa được bao phủ.

## 16. Soft targets, sharpening và consistency loss trong PyTorch

~~~python
import torch
import torch.nn.functional as F

def sharpen_probabilities(probabilities, temperature=0.5):
    sharpened = probabilities.clamp_min(1e-8).pow(1.0 / temperature)
    return sharpened / sharpened.sum(dim=1, keepdim=True)


def soft_pseudo_label_loss(student_logits, teacher_probs, mask=None):
    log_probs = F.log_softmax(student_logits, dim=1)
    per_sample = -(teacher_probs * log_probs).sum(dim=1)

    if mask is None:
        return per_sample.mean()

    weights = mask.to(per_sample.dtype)
    return (per_sample * weights).sum() / weights.sum().clamp_min(1.0)
~~~

Hàm này dùng soft cross-entropy. Khi mask không có sample nào được chọn, loss trả 0 thay vì chia cho zero. Teacher probabilities cần được detach trước khi truyền vào hàm nếu không muốn gradient chạy qua teacher.

## 17. PyTorch — EMA teacher và chọn pseudo-label

~~~python
import copy
import torch
import torch.nn as nn

def make_ema_teacher(student):
    teacher = copy.deepcopy(student)
    teacher.eval()
    for parameter in teacher.parameters():
        parameter.requires_grad_(False)
    return teacher


@torch.no_grad()
def update_ema_teacher(teacher, student, decay=0.999):
    for teacher_param, student_param in zip(
        teacher.parameters(), student.parameters()
    ):
        teacher_param.mul_(decay).add_(
            student_param, alpha=1.0 - decay
        )

    # Copy non-parameter buffers (e.g. BatchNorm running stats).
    for teacher_buffer, student_buffer in zip(
        teacher.buffers(), student.buffers()
    ):
        teacher_buffer.copy_(student_buffer)


@torch.no_grad()
def make_pseudo_labels(
    teacher_logits,
    threshold=0.95,
    class_thresholds=None,
):
    probabilities = torch.softmax(teacher_logits, dim=1)
    confidence, pseudo_labels = probabilities.max(dim=1)

    if class_thresholds is None:
        thresholds = torch.full_like(confidence, float(threshold))
    else:
        thresholds = class_thresholds.to(
            device=confidence.device,
            dtype=confidence.dtype,
        )[pseudo_labels]

    selected = confidence >= thresholds
    return pseudo_labels, confidence, selected
~~~

class_thresholds là vector một chiều có một ngưỡng cho mỗi class, cùng thứ tự class với logits. EMA decay cao tạo teacher ổn định nhưng phản ứng chậm; decay cần được tune theo batch size và tốc độ cập nhật. Nếu model có buffer đặc biệt, hãy xác định chính sách đồng bộ riêng thay vì mặc định copy tất cả buffers.

## 18. PyTorch — training step kiểu FixMatch với EMA teacher

Ví dụ giả định:

- labeled batch là cặp (x_l, y_l);
- unlabeled batch có hai view (u_weak, u_strong);
- Model trả logits shape (B, num_classes);
- Augmentations đã được áp dụng trong Dataset/Collate;
- Teacher và student có cùng kiến trúc.

~~~python
def semi_supervised_train_step(
    student,
    teacher,
    optimizer,
    x_l,
    y_l,
    u_weak,
    u_strong,
    threshold=0.95,
    lambda_u=1.0,
    ema_decay=0.999,
    class_thresholds=None,
):
    student.train()
    teacher.eval()

    # Supervised objective.
    logits_l = student(x_l)
    loss_sup = F.cross_entropy(logits_l, y_l)

    # Teacher predicts on weakly augmented unlabeled samples.
    with torch.no_grad():
        teacher_logits = teacher(u_weak)
        pseudo_labels, confidence, selected = make_pseudo_labels(
            teacher_logits,
            threshold=threshold,
            class_thresholds=class_thresholds,
        )

    # Student must match pseudo-labels on strong views.
    logits_u = student(u_strong)
    per_sample_u = F.cross_entropy(
        logits_u,
        pseudo_labels,
        reduction="none",
    )
    mask = selected.to(per_sample_u.dtype)
    loss_unsup = (
        per_sample_u * mask
    ).sum() / mask.sum().clamp_min(1.0)

    loss = loss_sup + lambda_u * loss_unsup

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()

    update_ema_teacher(
        teacher,
        student,
        decay=ema_decay,
    )

    return {
        "loss": loss.detach(),
        "loss_sup": loss_sup.detach(),
        "loss_unsup": loss_unsup.detach(),
        "coverage": selected.float().mean().detach(),
        "mean_confidence": confidence.mean().detach(),
        "selected_count": selected.sum().detach(),
    }
~~~

Trong pipeline đầy đủ, cần thêm device transfer, gradient clipping nếu phù hợp, learning-rate schedule, unsupervised weight ramp-up và logging theo class. loss_unsup ở đây được chuẩn hóa theo số mẫu được chọn; nếu muốn chuẩn hóa theo batch size như một biến thể FixMatch khác, cần điều chỉnh và tune lambda_u tương ứng. Không dùng target test samples/labels để chọn threshold hoặc checkpoint.

## 19. Distribution alignment cho pseudo-labels

Một số phương pháp điều chỉnh average predicted class distribution trên unlabeled pool về một prior kỳ vọng \(\pi\):

\[
\bar p_k=\frac1N\sum_i p_\theta(k\mid u_i),
\qquad
r_k=\frac{\pi_k}{\bar p_k+\epsilon}.
\]

Sau đó reweight từng sample probability:

\[
\tilde p_{ik}\propto r_kp_\theta(k\mid u_i).
\]

Cách này có thể giảm collapse vào class đa số trong semi-supervised learning khi prior được biết hoặc có ước lượng đáng tin. Nếu prior \(\pi\) sai, nó có thể ép model tạo pseudo-label distribution sai. Không mặc định target phải cân bằng class; dùng prior thực tế hoặc báo rõ giả định.

## 20. Đánh giá pseudo-label quality

### 20.1. Labeled audit set

Tách một tập nhỏ target samples có nhãn chuẩn, độc lập với target test, để đo pseudo-label precision, coverage và class-wise errors. Audit set phải đại diện cho unlabeled pool; nếu chỉ lấy mẫu dễ, precision sẽ bị đánh giá quá cao.

### 20.2. Precision/coverage theo threshold

Tính các chỉ số tại nhiều thresholds. Chọn threshold theo yêu cầu chất lượng tối thiểu và lượng dữ liệu cần thiết. Báo cả khoảng tin cậy nếu audit set nhỏ.

### 20.3. Class-wise confusion matrix

So sánh pseudo-label với audit labels để biết nhầm lẫn giữa class nào. Nếu lỗi tập trung giữa hai class, global precision có thể che vấn đề nghiêm trọng.

### 20.4. Calibration metrics

Đo ECE, Brier score, NLL và reliability diagram trên audit/validation labels. Calibration của source validation không nhất thiết đại diện target unlabeled pool.

### 20.5. Training impact

So sánh supervised-only baseline, self-training với global threshold, class-wise threshold, EMA teacher/consistency và filtering bổ sung. Đánh giá task metric trên target validation/test độc lập, không chỉ pseudo-label precision. Một pseudo-label set precision cao nhưng coverage rất thấp có thể không cải thiện mô hình; một set lớn hơn có thể hữu ích nếu lỗi được kiểm soát.

### 20.6. Theo dõi qua từng vòng

Lưu pseudo-label precision/coverage, histogram class, confidence distribution, audit error types, validation metrics và calibration cho từng vòng. Nếu chỉ ghi metric cuối, khó xác định lỗi bắt đầu từ vòng nào.

## 21. Regression và structured prediction

Pseudo-labeling không chỉ dành cho classification.

### 21.1. Regression

Teacher tạo pseudo-target, có thể kèm variance hoặc interval. Chọn mẫu theo predictive uncertainty và consistency. Sai số nhỏ/lớn cần xem theo scale của target; normalize dựa trên train set.

### 21.2. Object detection

Pseudo-label có thể gồm class, bounding box và confidence. Cần threshold riêng cho class/box, NMS, matching và kiểm tra localization quality. Box sai có thể làm student học vị trí sai ngay cả khi class đúng.

### 21.3. Segmentation

Pseudo-label là mask theo pixel. Confidence cần đánh giá ở pixel/region level; ảnh có thể có vùng rõ và vùng mơ hồ. Dùng ignore mask cho pixel không chắc, boundary-aware metrics và class-wise coverage.

### 21.4. Sequence/audio

Với speech hoặc chuỗi thời gian, pseudo-label có thể là token sequence, frame labels hoặc event intervals. Cần kiểm tra alignment, timing, sequence length và confidence theo token/segment. Một lỗi ở đầu chuỗi có thể làm decoding phần sau lệch.

### 21.5. Graph data

Pseudo-label node/edge/graph có phụ thuộc cấu trúc. Chia train/validation theo graph hoặc time/entity đúng protocol; tránh để cạnh/neighbor leakage tiết lộ nhãn test.

## 22. Data quality và chống leakage

### 22.1. Split trước khi pseudo-label

Tách labeled train, unlabeled adaptation, audit/validation và test trước khi tạo pseudo-labels. Không dùng test labels để huấn luyện, chọn threshold hoặc quyết định vòng self-training.

### 22.2. Transductive setting

Một số SSL protocols cho phép dùng unlabeled test inputs trong adaptation. Đây là transductive adaptation và phải được công bố rõ. Không được dùng test labels; nếu benchmark cấm test inputs trong training, phải tuân thủ.

### 22.3. Duplicate và near-duplicate

Ảnh/crop từ cùng nguồn, các đoạn audio trùng hoặc overlapping time windows có thể xuất hiện ở nhiều split. Dùng group split theo source entity/session và kiểm tra duplicate để tránh leakage.

### 22.4. Annotation audit

Kiểm tra label ontology, class mapping, annotator disagreement và label noise. Pseudo-labeling không thể sửa định nghĩa nhãn mâu thuẫn nếu không có quy trình xác minh.

### 22.5. Reproducibility

Lưu model checkpoint, teacher EMA, pseudo-label version, threshold, class prior, selected indices, augmentation config, random seeds và dataset version. Có thể lưu hash/ID thay vì bản sao dữ liệu nhạy cảm.

## 23. Human review và active learning

### 23.1. Chọn mẫu cần người kiểm tra

Ưu tiên confidence thấp hoặc entropy cao, teacher/student disagreement, ensemble disagreement, class hiếm hoặc chưa có pseudo-label, OOD score cao, mẫu có chi phí sai lớn và mẫu đại diện cho vùng embedding chưa được bao phủ.

### 23.2. Không chỉ chọn mẫu khó

Chỉ lấy uncertainty cao có thể tập trung vào outliers hoặc noise. Kết hợp uncertainty sampling với diversity/coverage sampling để tập annotation vừa hữu ích vừa đại diện.

### 23.3. Review theo batch và audit ngẫu nhiên

Bên cạnh các mẫu được ưu tiên, lấy một mẫu ngẫu nhiên từ accepted pseudo-labels để ước lượng precision thực tế. Nếu chỉ review mẫu uncertainty cao, không đo được lỗi còn sót trong nhóm confidence cao.

### 23.4. Vòng phản hồi con người

Human corrections có thể được thêm vào labeled set. Ghi provenance để phân biệt ground-truth annotation, corrected pseudo-label và pseudo-label tự động. Không ghi đè nhãn chuẩn mà không có audit trail.

## 24. Stopping rule và rollback

Dừng hoặc rollback vòng pseudo-labeling khi audit precision giảm dưới ngưỡng chất lượng, coverage tăng nhưng validation metric giảm, class hiếm biến mất hoặc per-class recall giảm, calibration/uncertainty xấu đi, pseudo-label histogram lệch không giải thích được, OOD samples được chấp nhận nhiều, teacher/student disagreement tăng bất thường, training loss giảm nhưng validation error tăng hoặc một vòng mới không đem lại cải thiện có ý nghĩa.

Giữ checkpoint supervised-only và checkpoint tốt nhất theo validation. Không nhất thiết dùng vòng self-training cuối cùng; có thể chọn một vòng trước đó nếu kết quả tổng quát hóa tốt hơn.

## 25. Thiết kế thí nghiệm và ablation

### 25.1. Baselines

Nên có supervised-only trên labeled subset, pseudo-labeling với threshold toàn cục, EMA teacher/weak-strong consistency, class-wise threshold, distribution alignment nếu prior assumption hợp lý, filtering/ensemble/human review và oracle upper bound chỉ để phân tích nếu có nhãn target, không dùng làm kết quả triển khai.

### 25.2. Ablation

Thay đổi từng yếu tố: threshold, EMA decay, unsupervised loss weight, warm-up/ramp-up, weak/strong augmentation, hard/soft targets, global/class-wise threshold, class prior alignment, OOD filter và số vòng self-training.

### 25.3. Nhiều seeds

Pseudo-label selection phụ thuộc initialization, batch order và augmentation randomness. Chạy nhiều seeds và báo mean/std hoặc confidence interval khi ngân sách cho phép.

### 25.4. Ngân sách công bằng

Báo số labeled samples, unlabeled samples, training steps, GPU-hours, inference calls để tạo pseudo-labels, số vòng, human annotation budget và model size. So sánh chỉ bằng số epoch là không đủ.

### 25.5. Checkpoint selection

Chọn bằng target validation có nhãn nếu protocol cho phép. Nếu không có target validation labels, nêu rõ proxy selection criterion và giới hạn. Không chọn threshold/checkpoint dựa trên target test.

## 26. Các lỗi thường gặp

1. **Tin confidence tuyệt đối:** softmax cao không bảo đảm nhãn đúng.
2. **Chỉ báo pseudo-label count:** không đo precision/coverage.
3. **Chọn threshold theo test:** leakage.
4. **Dùng một threshold cho mọi class:** class khó bị loại bỏ hoặc class dễ chiếm ưu thế.
5. **Hạ threshold để tăng coverage:** có thể làm noise tăng nhanh.
6. **Dùng pseudo-labels từ model chưa warm-up:** khởi đầu yếu bị củng cố.
7. **Không kiểm tra calibration:** confidence không phản ánh accuracy.
8. **Dùng EMA như oracle:** teacher vẫn mang bias từ student.
9. **Augmentation đổi nhãn:** consistency buộc model khớp mục tiêu sai.
10. **Không theo dõi class histogram:** class collapse không được phát hiện.
11. **Distribution alignment với prior sai:** ép tỷ lệ class không đúng.
12. **Chỉ chọn uncertainty cao:** bỏ qua vùng dễ nhưng đại diện và gây outlier bias.
13. **Không kiểm tra OOD:** model tự tin trên dữ liệu ngoài phân phối.
14. **Chọn nhiều near-duplicates:** tăng số lượng mà không tăng coverage.
15. **Không audit accepted samples:** lỗi high-confidence không bị phát hiện.
16. **Không giữ supervised baseline:** không phát hiện negative impact.
17. **Chỉ nhìn training loss:** loss giảm có thể là model học pseudo-label sai.
18. **Không lưu pseudo-label version:** không thể tái lập vòng self-training.
19. **Bỏ qua annotation policy:** pseudo-labels có thể củng cố label ontology sai.
20. **Tiếp tục self-training vô hạn:** vòng mới có thể làm validation tệ hơn.

## 27. Ví dụ quyết định: chọn chiến lược theo bằng chứng

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Precision cao, coverage thấp | Bỏ sót nhiều unlabeled samples | Hạ threshold có kiểm soát, thêm teacher/ensemble |
| Coverage cao, precision thấp | Nhiều nhãn sai | Tăng threshold, calibration, audit |
| Class hiếm gần như không được chọn | Class imbalance/low confidence | Class-wise audit, targeted labels, threshold phù hợp |
| Confidence tăng nhưng validation giảm | Confirmation bias | Dừng vòng, rollback, xem confusion và calibration |
| Teacher/student disagreement lớn | Model chưa ổn định hoặc OOD | Tạm từ chối, human review, tăng warm-up |
| Domain mới có softmax confidence cao | OOD miscalibration | OOD detector, domain-specific audit |
| Pseudo-labels lặp nhiều mẫu gần giống | Thiếu diversity | Diversity-aware sampling |
| Prior target không rõ | Distribution alignment sai giả định | Không ép prior; ước lượng/audit trước |

Bảng là gợi ý điều tra. Một triệu chứng có thể có nhiều nguyên nhân và cần xác nhận trên audit/validation.

## 28. Bài tập thực hành

### Bài 1 — Precision và coverage

Một unlabeled pool có 5.000 mẫu. Threshold A chọn 1.000 mẫu với 960 pseudo-label đúng trên audit. Threshold B chọn 3.000 mẫu với 2.550 pseudo-label đúng.

1. Tính precision và coverage cho mỗi threshold.
2. Threshold nào có precision cao hơn?
3. Threshold nào đưa thêm nhiều dữ liệu vào training?
4. Chọn threshold nào nếu nhãn sai có chi phí rất cao? Cần thêm dữ kiện gì?

### Bài 2 — Confirmation bias

Một model có validation accuracy 88%. Sau 3 vòng self-training, pseudo-label confidence trung bình tăng từ 0,82 lên 0,96 nhưng validation accuracy giảm còn 81%.

1. Giải thích cơ chế có thể xảy ra.
2. Nêu bốn diagnostic cần xem.
3. Đề xuất quy trình rollback và thử lại.

### Bài 3 — Class-wise threshold

Ba class có số pseudo-label được chọn lần lượt là 4.000, 900 và 100. Audit precision tương ứng là 97%, 91% và 62%.

1. Vì sao precision tổng có thể gây hiểu lầm?
2. Nêu hai chiến lược để cải thiện class 3.
3. Vì sao chỉ hạ threshold class 3 có thể nguy hiểm?

### Bài 4 — Calibration

Một model có accuracy 90% nhưng trong nhóm confidence 0,95–1,0 chỉ đúng 75%.

1. Model có calibrated không?
2. Vì sao confidence threshold 0,95 không bảo đảm precision 95%?
3. Temperature scaling cần tập dữ liệu nào?

### Bài 5 — EMA teacher

1. Viết công thức cập nhật EMA teacher.
2. Vì sao teacher thường ổn định hơn student từng step?
3. Vì sao teacher/student agreement không chứng minh pseudo-label đúng?
4. Nêu chính sách xử lý BatchNorm buffers.

### Bài 6 — Weak-strong consistency

1. Teacher dự đoán trên view nào?
2. Student học trên view nào?
3. Nêu ba ví dụ augmentation có thể làm đổi nhãn tùy tác vụ.
4. Nếu confidence cao nhưng các strong views không nhất quán, nên xử lý ra sao?

### Bài 7 — OOD và pseudo-labels

Target unlabeled pool có 10% samples đến từ một thiết bị mới. Softmax confidence của các samples này vẫn cao nhưng audit precision thấp.

1. Vì sao confidence filter thất bại?
2. Nêu ba tín hiệu bổ sung để phát hiện OOD/uncertainty.
3. Khi nào nên chuyển human review thay vì tự gán nhãn?

### Bài 8 — Thiết kế protocol

Thiết kế thí nghiệm so sánh supervised-only, global-threshold self-training, EMA/FixMatch và class-wise thresholding. Nêu data splits, audit set, test isolation, precision/coverage, per-class metrics, calibration, seeds, compute và stopping rule.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Threshold A: precision \(960/1000=96\%\), coverage \(1000/5000=20\%\). Threshold B: precision \(2550/3000=85\%\), coverage \(3000/5000=60\%\). A có precision cao hơn, B có coverage cao hơn. Nếu nhãn sai rất đắt, A có thể là lựa chọn khởi đầu, nhưng cần xem per-class precision, confidence interval, task cost và validation impact.

**Bài 2.** Model có thể học lại pseudo-label sai, làm confidence tăng mà decision boundary lệch. Kiểm tra audit precision/coverage theo vòng, class histogram, confusion matrix, calibration, per-domain errors, teacher/student disagreement. Rollback về checkpoint tốt nhất theo validation; tăng supervised warm-up, kiểm tra label mapping, tune threshold/EMA và chỉ mở vòng mới khi audit precision đạt yêu cầu.

**Bài 3.** Class 1 chiếm đa số nên precision tổng bị chi phối, che class 3 chỉ đạt 62%. Có thể targeted human labels, class-wise threshold đã hiệu chỉnh, prototype/ensemble filtering hoặc tăng representation cho class 3. Hạ threshold đơn thuần có thể tăng coverage bằng các dự đoán sai hơn và làm confirmation bias nặng hơn.

**Bài 4.** Model miscalibrated trong bin đó: confidence gần 0,95–1,0 nhưng accuracy chỉ 75%. Threshold 0,95 là ngưỡng score, không phải bảo đảm precision 95%. Temperature scaling cần labeled validation/calibration set đại diện target domain, tách khỏi test.

**Bài 5.**
\[
\theta_T\leftarrow\alpha\theta_T+(1-\alpha)\theta_S.
\]
EMA làm mượt cập nhật student nên giảm dao động. Teacher/student cùng lịch sử và bias nên có thể đồng thuận sai. Với BatchNorm, copy running buffers từ student hoặc thiết kế cập nhật riêng; không EMA mọi buffer một cách mù quáng.

**Bài 6.** Teacher dự đoán weak view; student học strong view. Ví dụ flip ảnh chữ/số có hướng, time warp làm lệch event timing, pitch shift làm đổi speaker/emotion hoặc âm vị. Nếu views không nhất quán, từ chối pseudo-label hoặc chuyển audit, không ép consistency khi augmentation có thể làm đổi semantics.

**Bài 7.** Softmax có thể overconfident trên OOD vì không đo xác suất in-distribution. Tín hiệu bổ sung: ensemble disagreement, embedding distance/energy score, test-time augmentation instability, density/OOD detector. Human review khi OOD score cao, class hiếm, sai lầm có chi phí cao hoặc audit precision không đạt yêu cầu.

**Bài 8.** Chia labeled train, unlabeled adaptation, labeled audit/validation và test độc lập theo source entity/time/device. Không dùng test labels để chọn threshold/checkpoint. So sánh các phương pháp cùng labeled data, unlabeled pool và compute budget. Báo pseudo-label precision/coverage toàn cục và per-class, class histogram, ECE/Brier/NLL, task validation/test metrics, nhiều seeds và GPU-hours. Dừng khi audit precision giảm, validation không cải thiện hoặc class coverage/calibration xấu đi. Chỉ báo test cuối sau khi chốt protocol.

</details>

## 29. Checklist kiểm soát pseudo-label

**Trước khi sinh nhãn**

- [ ] Có supervised baseline và warm-up đủ ổn định.
- [ ] Data splits và label ontology được xác minh.
- [ ] Target unlabeled pool không chứa test leakage ngoài protocol.
- [ ] Model confidence được calibration trên validation phù hợp.
- [ ] Có audit set đại diện để đo pseudo-label quality.

**Khi chọn pseudo-label**

- [ ] Theo dõi precision/coverage trade-off.
- [ ] Báo số lượng và precision theo class/domain.
- [ ] Threshold có cơ sở và không chọn theo test.
- [ ] Kiểm tra augmentation/ensemble consistency.
- [ ] Có OOD rejection và human review khi cần.
- [ ] Kiểm soát duplicates và diversity.
- [ ] Distribution alignment chỉ dùng khi prior có căn cứ.

**Trong self-training**

- [ ] Teacher/student và EMA update đúng.
- [ ] Unsupervised loss được warm-up/ramp-up.
- [ ] Loss mask xử lý đúng khi không có sample được chọn.
- [ ] Log confidence, class histogram, selected counts và losses.
- [ ] Lưu pseudo-label version và selected sample IDs.
- [ ] Có stopping rule và checkpoint rollback.

**Đánh giá**

- [ ] Đo pseudo-label precision/coverage trên audit set.
- [ ] Đo target task metrics trên validation/test độc lập.
- [ ] Báo per-class recall, confusion và calibration.
- [ ] Theo dõi kết quả qua từng vòng, không chỉ vòng cuối.
- [ ] Chạy nhiều seeds và báo compute/annotation budget.
- [ ] Không coi confidence tăng hoặc training loss giảm là bằng chứng thành công.

Pseudo-labeling giúp biến dữ liệu chưa gán nhãn thành tín hiệu học tập, nhưng lợi ích phụ thuộc vào chất lượng selection và cách kiểm soát feedback loop. Confidence, EMA teacher và consistency chỉ là các tín hiệu hỗ trợ; chúng không thay thế calibration, audit labels, kiểm tra class-wise errors và validation độc lập. Một quy trình đáng tin cậy phải cân bằng precision với coverage, từ chối các mẫu không chắc/OOD khi cần, theo dõi từng vòng self-training và sẵn sàng rollback khi pseudo-label noise bắt đầu làm suy giảm mô hình trong **AI_DEEP_LEARNING**.

