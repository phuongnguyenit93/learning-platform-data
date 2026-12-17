# Semi-supervised learning với pseudo-label và consistency regularization

Semi-supervised learning (học bán giám sát, SSL) kết hợp một tập dữ liệu nhỏ có nhãn với một tập dữ liệu lớn chưa có nhãn để huấn luyện mô hình. Mục tiêu là tận dụng cấu trúc của dữ liệu chưa gán nhãn nhằm cải thiện khả năng tổng quát hóa khi nhãn đắt đỏ hoặc khó thu thập. Hai kỹ thuật thường được kết hợp là **pseudo-labeling** và **consistency regularization**.

Pseudo-labeling dùng dự đoán của mô hình hoặc teacher để tạo nhãn tạm cho dữ liệu chưa gán nhãn. Consistency regularization yêu cầu dự đoán ổn định khi cùng một mẫu được biến đổi theo những cách phù hợp. Một cách kết hợp phổ biến là dự đoán nhãn từ augmentation yếu, giữ lại dự đoán đủ tin cậy, rồi yêu cầu mô hình dự đoán cùng nhãn trên augmentation mạnh.

Hai kỹ thuật này có thể tăng hiệu quả sử dụng dữ liệu, nhưng cũng có rủi ro tự củng cố sai lầm. Nếu mô hình tự tin nhưng dự đoán sai, pseudo-label có thể đưa lỗi vào training set. Nếu augmentation làm thay đổi ý nghĩa của mẫu, consistency loss có thể ép mô hình học bất biến không phù hợp. Vì vậy, chất lượng dữ liệu chưa nhãn, calibration, ngưỡng confidence, chiến lược augmentation và cách đánh giá đều là thành phần của thuật toán.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài thuộc chương **Học ít dữ liệu**, tập trung vào semi-supervised learning với pseudo-label và consistency regularization.

Sau bài học, người học có thể:

- Phân biệt supervised, unsupervised, semi-supervised và self-supervised learning.
- Mô tả giả định dữ liệu giúp SSL khai thác cấu trúc của tập chưa nhãn.
- Tạo hard/soft pseudo-label và giải thích confidence threshold.
- Xây dựng consistency loss giữa các perturbations hoặc giữa teacher và student.
- Giải thích quy trình weak-to-strong augmentation kiểu FixMatch.
- Xử lý calibration, class imbalance, confirmation bias và distribution shift.
- Triển khai một training step SSL cơ bản bằng PyTorch.
- Đánh giá pseudo-label quality, coverage, calibration và hiệu năng downstream.
- Thiết kế ablation để xác định phần lợi ích đến từ pseudo-label hay consistency.

## 1. Bài toán semi-supervised learning

### 1.1. Dữ liệu có nhãn và chưa nhãn

Giả sử có tập có nhãn:

\[
\mathcal D_L=\{(x_i,y_i)\}_{i=1}^{N_L},
\]

và tập chưa nhãn:

\[
\mathcal D_U=\{u_j\}_{j=1}^{N_U},
\qquad N_U\gg N_L
\]

trong nhiều bài toán SSL. Mục tiêu là học mô hình \(f_\theta\) dự đoán \(y\) từ \(x\), tận dụng cả hai tập:

\[
\theta^\star=\arg\min_\theta
\mathbb E_{(x,y)\sim\mathcal D_L}
[\ell(f_\theta(x),y)]
+\text{regularization từ }\mathcal D_U.
\]

Tập chưa nhãn không trực tiếp cung cấp target đúng. Thuật toán phải suy ra tín hiệu học từ prediction, augmentation, neighborhood structure, teacher hoặc một objective tự giám sát.

### 1.2. Phân biệt các cách học

| Paradigm | Dữ liệu chính | Tín hiệu học |
| --- | --- | --- |
| Supervised learning | Có nhãn | Target do người/thiết bị gán |
| Unsupervised learning | Không nhãn | Cấu trúc, density hoặc reconstruction |
| Self-supervised learning | Không cần nhãn thủ công cho pretext task | Target tạo từ chính dữ liệu |
| Semi-supervised learning | Ít nhãn + nhiều mẫu chưa nhãn | Kết hợp supervised loss và tín hiệu từ dữ liệu chưa nhãn |

Self-supervised pretraining có thể là một giai đoạn trước SSL fine-tuning; hai khái niệm không loại trừ nhau.

### 1.3. Vì sao dữ liệu chưa nhãn có thể giúp?

SSL thường dựa trên một số giả định về cấu trúc dữ liệu:

- **Smoothness assumption:** các điểm gần nhau trong input space có xu hướng có target tương tự, nếu khoảng cách đó phù hợp với tác vụ.
- **Cluster assumption:** các điểm thuộc cùng cluster thường có cùng class; ranh giới phân loại nên đi qua vùng mật độ thấp.
- **Manifold assumption:** dữ liệu thực nằm gần một cấu trúc có chiều thấp hơn input space; mô hình có thể khai thác cấu trúc này để học representation.
- **Low-density separation:** decision boundary nên tránh vùng dữ liệu có mật độ cao khi giả định cluster phù hợp.

Đây là giả định, không phải định luật. Chúng có thể sai khi class chồng lấn, dữ liệu chưa nhãn khác domain hoặc khoảng cách hình học không phản ánh semantic similarity.

### 1.4. Khi SSL có ích

SSL phù hợp khi:

- Nhãn cần chuyên gia hoặc annotation tốn kém.
- Có nhiều dữ liệu cùng nguồn và gần với deployment distribution.
- Tập có nhãn nhỏ nhưng đại diện cho các lớp chính.
- Có augmentation giữ nguyên semantic label.
- Model supervised baseline còn overfit hoặc thiếu coverage.

SSL ít có khả năng giúp nếu tập chưa nhãn lệch domain mạnh, chứa nhiều dữ liệu lỗi, không đại diện hoặc có label space khác với tập có nhãn.

### 1.5. Inductive và transductive setting

Trong inductive SSL, tập chưa nhãn dùng để học mô hình, rồi model phải generalize sang các mẫu mới. Trong transductive setting, một tập input cụ thể cần dự đoán có thể được dùng như dữ liệu chưa nhãn trong quá trình học. Cần khai báo rõ setting, đặc biệt khi tập chưa nhãn có liên quan đến test inputs. Không dùng test labels để tạo pseudo-label, chọn threshold hoặc điều chỉnh model.

### 1.6. Phân phối dữ liệu

Ký hiệu \(p_L(x,y)\) cho tập có nhãn và \(p_U(x)\) cho tập chưa nhãn. Nhiều thuật toán cơ bản ngầm giả định \(p_L(x)\) và \(p_U(x)\) tương tự. Nếu có distribution shift, pseudo-labels có thể phản ánh sai class prior hoặc decision boundary.

Nên so sánh source, thời gian, thiết bị, domain, class coverage ước lượng và preprocessing. Với SSL trong production, dữ liệu chưa nhãn phải tuân thủ cùng điều kiện truy cập, quyền sử dụng và chính sách dữ liệu như tập có nhãn.

## 2. Pseudo-labeling

### 2.1. Ý tưởng

Pseudo-labeling dùng dự đoán của mô hình để gán target tạm thời cho một mẫu chưa nhãn. Với classifier \(f_\theta\), xác suất dự đoán:

\[
p_\theta(y=c\mid u)=
\operatorname{softmax}(f_\theta(u))_c.
\]

Hard pseudo-label:

\[
\hat y=\arg\max_c p_\theta(y=c\mid u).
\]

Mẫu có thể được đưa vào supervised-style loss như thể \(\hat y\) là nhãn. Vì \(\hat y\) là nhãn do mô hình tạo ra, phải kiểm soát độ tin cậy và tác động của lỗi.

### 2.2. Confidence score

Confidence phổ biến là xác suất lớp lớn nhất:

\[
s(u)=\max_c p_\theta(y=c\mid u).
\]

Giữ mẫu nếu:

\[
m(u)=\mathbb 1[s(u)\geq\tau],
\]

trong đó \(\tau\) là confidence threshold. Mẫu bị loại khỏi pseudo-label loss ở bước đó nếu confidence thấp.

Confidence không tự động bằng xác suất đúng. Neural networks có thể overconfident; cần đánh giá calibration trên validation set có nhãn độc lập.

### 2.3. Hard pseudo-label

Hard label chọn một class duy nhất. Với cross-entropy:

\[
\mathcal L_{\mathrm{PL}}=
\frac{1}{B_U}\sum_{j=1}^{B_U}
m(u_j)\,
\operatorname{CE}(f_\theta(u_j),\hat y_j).
\]

Hard pseudo-label đơn giản, dễ triển khai và thường phù hợp classification. Tuy nhiên, nó bỏ thông tin về các class alternatives và có thể khuếch đại lỗi khi top class sai nhưng confidence cao.

### 2.4. Soft pseudo-label

Soft pseudo-label giữ phân phối xác suất:

\[
q_j(c)=p_{\mathrm{teacher}}(y=c\mid u_j).
\]

Student có thể học bằng cross-entropy mềm hoặc KL divergence:

\[
\mathcal L_{\mathrm{soft}}=
\frac{1}{B_U}\sum_j
D_{\mathrm{KL}}\big(q_j\;\|\;p_{\mathrm{student},j}\big).
\]

Soft target giữ thông tin về mức mơ hồ giữa classes. Nó vẫn có thể sai nếu teacher không calibrated hoặc distribution shift.

### 2.5. Temperature sharpening

Có thể làm phân phối pseudo-label sắc hơn bằng temperature \(T\):

\[
q_c=
\frac{\exp(z_c/T)}
{\sum_k\exp(z_k/T)}.
\]

Với \(T<1\), phân phối sắc hơn; với \(T>1\), phân phối mềm hơn. Sharpening không tạo thêm thông tin đúng, chỉ thay đổi độ tập trung của target. Nếu teacher sai tự tin, sharpening có thể làm lỗi nghiêm trọng hơn.

### 2.6. Confidence threshold

Ngưỡng cao thường tăng precision của pseudo-label được giữ nhưng giảm coverage; ngưỡng thấp tăng coverage nhưng có thể đưa nhiều nhãn sai vào loss. Cần xem cả:

- **Precision:** trong số pseudo-label được nhận, tỷ lệ đúng là bao nhiêu?
- **Coverage:** tỷ lệ mẫu chưa nhãn được nhận pseudo-label là bao nhiêu?
- **Class coverage:** từng lớp có được nhận với tỷ lệ tương tự không?
- **Learning impact:** thêm các pseudo-label này có cải thiện main validation metric không?

Chọn threshold theo validation, không chọn chỉ vì tạo được nhiều pseudo-label.

### 2.7. Class-wise threshold

Một threshold chung có thể thiên về lớp dễ hoặc phổ biến. Có thể dùng ngưỡng theo lớp:

\[
m(u)=\mathbb 1[
\max_c p(c\mid u)\geq\tau_{\hat c}],
\qquad \hat c=\arg\max_c p(c\mid u).
\]

Class-wise thresholds có thể dựa trên validation calibration, lịch sử confidence hoặc target coverage. Cần tránh điều chỉnh quá khớp khi một lớp có ít validation examples.

### 2.8. Dynamic threshold

Threshold có thể thay đổi theo epoch hoặc theo class. Ví dụ bắt đầu với ngưỡng cao để giảm nhiễu, sau đó điều chỉnh khi teacher tốt hơn. Một số phương pháp như FlexMatch điều chỉnh threshold theo learning status của từng lớp. Không nên mặc định threshold luôn phải giảm: nếu model drift hoặc unlabeled domain thay đổi, chất lượng pseudo-label có thể xấu đi.

### 2.9. Confirmation bias

Confirmation bias xảy ra khi model dùng dự đoán sai của chính mình làm target, rồi học mạnh hơn để tái tạo dự đoán đó. Vòng lặp có thể:

1. Model dự đoán sai một mẫu chưa nhãn.
2. Sai lầm được chấp nhận làm pseudo-label.
3. Student tối ưu để khớp pseudo-label sai.
4. Confidence của dự đoán sai tăng.
5. Nhiều mẫu tương tự bị gán sai theo cùng cách.

Giảm rủi ro bằng threshold, teacher EMA, augmentation, class balance, label audit và monitoring pseudo-label precision trên validation proxy.

### 2.10. Pseudo-label từ teacher

Thay vì dùng cùng student weights hiện tại, có thể dùng teacher ổn định hơn. Teacher có thể là:

- Một model pretrained/frozen.
- Ensemble nhiều models.
- Exponential moving average (EMA) của student.
- Model ở checkpoint trước hoặc một vòng self-training.

Teacher giảm một số dao động nhưng không bảo đảm dự đoán đúng. Nếu teacher và student cùng mắc lỗi hệ thống, pseudo-label vẫn sai.

### 2.11. Self-training theo vòng

Self-training có thể chạy nhiều vòng: train trên labeled data, gán pseudo-label cho unlabeled pool, thêm các pseudo-label được chọn rồi train lại. Cần kiểm soát:

- Không thêm lặp một mẫu nhiều lần như các quan sát độc lập.
- Theo dõi pseudo-label quality qua từng vòng.
- Giới hạn số lượng mỗi class.
- Giữ validation/test độc lập.
- Lưu model, threshold và pool composition của từng vòng.

Không phải bài toán nào cũng cần nhiều vòng; joint training thường đơn giản hơn và tránh một số lỗi data bookkeeping.

## 3. Consistency regularization

### 3.1. Nguyên tắc

Nếu hai phiên bản biến đổi của cùng một mẫu vẫn mang cùng target, model nên đưa ra dự đoán nhất quán:

\[
f_\theta(a_1(u))\approx f_\theta(a_2(u)).
\]

Ở đây \(a_1,a_2\) là perturbations hoặc augmentations được thiết kế để giữ nguyên nhãn. Consistency regularization dùng dữ liệu chưa nhãn vì không cần biết class đúng để so sánh hai dự đoán.

### 3.2. Consistency loss trên xác suất

Gọi:

\[
p_1=p_\theta(y\mid a_1(u)),\qquad
p_2=p_\theta(y\mid a_2(u)).
\]

Một loss đơn giản là mean squared error:

\[
\mathcal L_{\mathrm{cons}}=
\frac{1}{B_U}\sum_j\|p_{1,j}-p_{2,j}\|_2^2.
\]

Có thể dùng KL divergence hoặc Jensen-Shannon divergence. KL không đối xứng; nếu dùng teacher distribution làm target, thường stop-gradient ở nhánh teacher.

### 3.3. Consistency trên logits

Một số phương pháp so sánh logits thay vì softmax probabilities. Logits giữ scale thông tin nhưng không phải phân phối xác suất; loss cần được chuẩn hóa/điều chỉnh phù hợp. So sánh logits có thể nhạy với logit magnitude và temperature.

### 3.4. Weak và strong augmentation

Weak augmentation tạo thay đổi nhẹ như crop/flip nhẹ, color jitter nhỏ hoặc noise thấp. Strong augmentation tạo perturbation mạnh hơn như RandAugment, Cutout hoặc augmentation composition.

Trong weak-to-strong consistency:

- Teacher/student dự đoán từ weak view để có target tương đối ổn định.
- Student dự đoán strong view.
- Loss khuyến khích strong-view prediction khớp target.

Augmentation phải bảo toàn semantic label. Với chữ trong ảnh, crop có thể xóa ký tự; với time series, time warp có thể thay đổi sự kiện; với audio, pitch shift có thể làm đổi speaker/emotion hoặc ngữ âm. Cần chọn transform theo modality/task.

### 3.5. Invariance và equivariance

Consistency thông thường thường áp đặt invariance: output không đổi dưới transform. Nhưng một số task cần equivariance: output biến đổi tương ứng với input. Ví dụ segmentation mask phải được crop/flip theo ảnh; keypoints phải được biến đổi tọa độ theo phép hình học. Nếu ép output giống hệt sau transform mà không inverse-transform target, consistency objective sẽ sai.

### 3.6. Teacher-student consistency

Teacher tạo target với weights ổn định; student được cập nhật bằng gradient:

\[
q=\operatorname{stopgrad}
\big(p_{\bar\theta}(y\mid a_w(u))\big),
\]

\[
\mathcal L_{\mathrm{cons}}=
D(q,p_\theta(y\mid a_s(u))).
\]

Teacher không nhận gradient trực tiếp từ consistency loss. Nó có thể cập nhật bằng EMA từ student.

### 3.7. Exponential moving average teacher

EMA teacher update:

\[
\bar\theta_t=
\alpha\bar\theta_{t-1}
+(1-\alpha)\theta_t,
\]

với \(\alpha\) gần 1. EMA làm mượt weight trajectory của student và thường tạo prediction ổn định hơn. Khởi tạo teacher từ student; trong training teacher ở eval/no-grad mode và không update optimizer.

### 3.8. Virtual adversarial training

Virtual Adversarial Training (VAT) tìm perturbation nhỏ trong input space làm thay đổi dự đoán mạnh, rồi regularize để prediction ổn định trước perturbation đó. VAT không cần nhãn cho mẫu chưa nhãn nhưng phải tính perturbation qua gradient và có thể tốn compute. Perturbation cần giữ input hợp lệ; pixel-space noise không phải lúc nào cũng tương ứng perturbation semantic.

### 3.9. Consistency không thay thế ground truth

Một model có thể nhất quán nhưng luôn sai. Nếu hai augmentation đều khiến model bỏ qua cùng một đặc trưng quan trọng, consistency loss vẫn thấp. Do đó cần supervised anchors, validation labels, class-wise error analysis và kiểm tra augmentation semantics.

## 4. Kết hợp pseudo-label và consistency regularization

### 4.1. Objective tổng

Một objective thường dùng:

\[
\mathcal L=
\mathcal L_{\mathrm{sup}}
+\lambda_u(t)\mathcal L_{\mathrm{unsup}},
\]

trong đó supervised loss dùng dữ liệu có nhãn, còn unsupervised loss dùng prediction consistency hoặc pseudo-labels từ dữ liệu chưa nhãn. \(\lambda_u(t)\) là hệ số điều chỉnh mức đóng góp của unsupervised term theo training step/epoch.

### 4.2. Weak-to-strong pseudo-label objective

Với unlabeled sample \(u_j\), tạo weak view \(a_w(u_j)\) và strong view \(a_s(u_j)\). Teacher/student dự đoán trên weak view:

\[
q_j=p_{\mathrm{teacher}}(y\mid a_w(u_j)),
\qquad
\hat y_j=\arg\max_c q_j(c).
\]

Confidence mask:

\[
m_j=\mathbb 1[\max_c q_j(c)\geq\tau].
\]

Student dự đoán strong view và tối ưu:

\[
\mathcal L_u=
\frac{1}{B_U}\sum_{j=1}^{B_U}
m_j\,\operatorname{CE}
\big(f_\theta(a_s(u_j)),\hat y_j\big).
\]

Mask được áp dụng theo sample. Mẫu không đủ confidence không đóng góp pseudo-label loss ở step đó, nhưng vẫn có thể được dùng trong một consistency objective khác nếu phương pháp cho phép.

### 4.3. Vì sao dùng weak view để tạo target?

Augmentation mạnh có thể làm thay đổi nhiều chi tiết và khiến teacher dự đoán không ổn định. Weak view thường giữ nhiều thông tin gốc hơn, giúp tạo target đáng tin hơn. Strong view buộc student học feature bền vững trước perturbations.

Đây là lựa chọn thiết kế, không phải bảo đảm. Nếu weak augmentation làm biến đổi semantics hoặc teacher chưa tốt, pseudo-label vẫn có thể sai.

### 4.4. FixMatch

FixMatch là một phương pháp SSL kết hợp:

1. Supervised loss trên labeled batch.
2. Weak augmentation của unlabeled batch để tạo hard pseudo-label.
3. Confidence threshold để chọn pseudo-label.
4. Strong augmentation của cùng unlabeled batch.
5. Unsupervised cross-entropy để student strong-view prediction khớp pseudo-label.

FixMatch đơn giản nhưng hiệu quả trong nhiều bài toán image classification với augmentation phù hợp. Cần chú ý ratio giữa unlabeled batch và labeled batch, threshold, unsupervised loss weight và chất lượng augmentation.

### 4.5. Mean Teacher

Mean Teacher duy trì teacher bằng EMA của student. Teacher và student nhận các perturbations khác nhau; consistency loss buộc output tương ứng gần nhau. Mean Teacher có thể dùng consistency trên cả labeled và unlabeled examples, tùy thiết kế.

Khác biệt trọng tâm so với pseudo-label hard-label là target teacher có thể là soft prediction và consistency objective không nhất thiết chuyển target thành một class cứng.

### 4.6. MixMatch

MixMatch kết hợp nhiều ý tưởng:

- Tạo nhiều augmentations của unlabeled sample.
- Average dự đoán để giảm noise.
- Sharpen distribution thành guessed labels.
- MixUp labeled và unlabeled examples cùng targets.

MixMatch dùng soft guessed labels và data mixing để regularize training. Nó khác quy trình weak-to-strong hard pseudo-label thuần túy.

### 4.7. ReMixMatch và distribution alignment

ReMixMatch mở rộng MixMatch với các cơ chế như distribution alignment, augmentation anchoring và rotation loss trong một số thiết lập. Distribution alignment điều chỉnh marginal class distribution của pseudo-labels theo một prior tham chiếu. Prior này phải hợp lý; nếu class prior giả định sai, việc căn chỉnh có thể tạo bias mới.

### 4.8. UDA

Unsupervised Data Augmentation (UDA) dùng consistency giữa prediction trên weak/clean input và augmented input, thường với augmentation mạnh và sharpened target. UDA nhấn mạnh augmentation chất lượng cao và consistency objective. Pseudo-label có thể mềm thay vì chỉ dùng hard class.

### 4.9. So sánh nhanh

| Phương pháp | Target từ dữ liệu chưa nhãn | Cơ chế nổi bật |
| --- | --- | --- |
| Self-training | Pseudo-label do model tạo | Lặp lại việc gán nhãn và fine-tune |
| Mean Teacher | EMA teacher predictions | Teacher-student consistency |
| MixMatch | Average + sharpened soft labels | MixUp labeled/unlabeled |
| FixMatch | Hard pseudo-label từ weak view | Confidence mask + strong-view CE |
| UDA | Prediction trên weak/clean view | Consistency với strong augmentation |
| ReMixMatch | Soft guessed labels đã căn chỉnh | Distribution alignment và augmentation anchoring |

Các phương pháp có thể chia sẻ thành phần nhưng không nên xem tên gọi là cùng một thuật toán. Khi tái lập, ghi rõ target type, teacher update, augmentation, threshold, loss và schedule.

## 5. Chọn augmentation phù hợp

### 5.1. Augmentation là giả thuyết về semantics

Một transform chỉ nên dùng cho consistency nếu target được kỳ vọng giữ nguyên hoặc có thể biến đổi tương ứng. Tăng độ mạnh augmentation không luôn cải thiện robustness. Nếu transform tạo mẫu không hợp lệ, model có thể học invariant sai.

### 5.2. Ảnh

Các phép biến đổi thường gặp:

- Random crop/resize.
- Horizontal flip khi hướng không mang nhãn.
- Color jitter.
- Grayscale hoặc blur nhẹ.
- RandAugment, CTAugment, Cutout/RandomErasing.

Kiểm tra object có bị crop mất, màu có mang thông tin class, text/logo có bị đảo, và flip có làm sai nhãn trái/phải hay không.

### 5.3. Văn bản

Có thể dùng token dropout, synonym replacement có kiểm soát, back-translation hoặc paraphrase. Cần tránh:

- Thay negation hoặc entity quan trọng.
- Làm thay đổi số, đơn vị hoặc thời gian.
- Thay đổi quan hệ chủ thể/đối tượng.
- Sinh paraphrase sai ngữ pháp hoặc khác ý.

Augmentation text phải giữ semantics theo target cụ thể; sentiment, entailment và entity extraction có yêu cầu khác nhau.

### 5.4. Âm thanh

Các transform có thể gồm noise addition, time masking, frequency masking, gain, reverberation hoặc speed perturbation. Pitch shift có thể ảnh hưởng identity, emotion hoặc phoneme. Với speaker recognition, cần cân nhắc kỹ transform làm thay đổi speaker cues.

### 5.5. Chuỗi thời gian

Có thể dùng jitter, scaling, window slicing, time masking hoặc time warping nếu phù hợp. Không đảo thứ tự thời gian khi task phụ thuộc causal order. Không dùng future segment trong augmentation nếu deployment chỉ có past observations.

### 5.6. Đồ thị

Có thể perturb edges, mask node features, sample subgraphs hoặc augment attributes. Cần giữ graph validity và không vô tình xóa edge quan trọng cho target. Với link prediction, tránh để positive target edge xuất hiện trong message-passing graph nếu protocol yêu cầu loại edge đó.

### 5.7. Weak/strong pair

Weak và strong augmentation phải tạo hai view từ cùng một sample gốc, với mapping rõ ràng. Khi dùng spatial transform cho dense prediction, áp dụng cùng transform tới mask/boxes/keypoints hoặc chuyển output về coordinate system chung trước khi tính consistency.

### 5.8. Augmentation policy phải được audit

Kiểm tra một tập mẫu bằng mắt/nghe/đọc và đo tỷ lệ transform làm thay đổi nhãn. Lưu augmentation config và seed. Khi pseudo-label quality giảm, thử giảm cường độ transform hoặc loại transform có hại trước khi thay đổi threshold.

## 6. Confidence, calibration và class distribution

### 6.1. Confidence không đồng nghĩa correctness

Model có thể dự đoán xác suất 0.99 nhưng chỉ đúng 80% trong nhóm mẫu tương ứng. Calibration đo mức phù hợp giữa confidence và empirical accuracy. Reliability diagram chia predictions theo confidence bins; ECE là một cách tổng hợp sai lệch, nhưng phụ thuộc binning và có thể che khuất subgroup miscalibration.

### 6.2. Temperature scaling

Có thể calibrate logits trên validation set bằng temperature \(T_{\mathrm{cal}}>0\):

\[
p_{\mathrm{cal}}(y\mid x)=
\operatorname{softmax}(z/T_{\mathrm{cal}}).
\]

Temperature scaling điều chỉnh confidence mà không đổi argmax class. Fit temperature trên validation labels riêng, không dùng unlabeled test predictions như ground truth. Sau calibration, cần kiểm tra lại threshold precision/coverage.

### 6.3. Threshold precision-coverage curve

Sweep \(\tau\) và đo:

- Coverage: phần trăm unlabeled samples có confidence vượt ngưỡng.
- Pseudo-label precision: accuracy của accepted pseudo-labels trên một audit subset có nhãn.
- Per-class precision/coverage.
- Main validation performance sau khi train với ngưỡng đó.

Chọn threshold theo trade-off và mục tiêu task. Audit subset phải được lấy độc lập, đại diện và không dùng làm test cuối cùng.

### 6.4. Class imbalance

Nếu class phổ biến có nhiều prediction confidence cao, pseudo-label pool có thể lệch hơn labeled set. Hệ quả là model học thêm class phổ biến và bỏ qua lớp hiếm. Theo dõi predicted class histogram và accepted pseudo-label histogram theo epoch.

### 6.5. Distribution alignment

Giả sử class prior tham chiếu là \(\pi(c)\), còn marginal pseudo-label distribution hiện tại là \(r(c)\). Một dạng điều chỉnh:

\[
\tilde q(c\mid u)\propto
q(c\mid u)\frac{\pi(c)}{r(c)+\epsilon}.
\]

Sau đó normalize trên classes. Cách này có thể giảm bias nếu prior đúng, nhưng có thể làm hỏng pseudo-labels nếu prior không khớp distribution thực. Không mặc định class balance nếu dữ liệu deployment vốn mất cân bằng.

### 6.6. Class-wise threshold và adaptive selection

Có thể chọn \(\tau_c\) theo class để đạt precision hoặc coverage mục tiêu. Khi validation per-class nhỏ, estimate nhiễu; dùng smoothing hoặc threshold chung làm baseline. Adaptive threshold như FlexMatch theo dõi learning status của từng class, nhưng vẫn cần kiểm tra class prior và pseudo-label quality.

### 6.7. Open-set và out-of-distribution samples

Unlabeled pool có thể chứa class ngoài label space, corrupted inputs hoặc domain chưa biết. Softmax confidence cao không bảo đảm sample thuộc known classes. Cần kiểm tra OOD detection, reject option hoặc filtering dựa trên data quality. Nếu OOD samples bị ép vào một known class, pseudo-labeling có thể làm decision boundary lệch.

### 6.8. Multi-label và structured outputs

Với multi-label classification, confidence và threshold được xét theo từng label thay vì argmax một class. Với segmentation, dùng mask confidence theo pixel và chú ý class imbalance/spatial consistency. Với detection, pseudo-label gồm class, box và score; cần NMS/filtering và đánh giá localization quality. Công thức hard pseudo-label classification không áp dụng nguyên xi cho mọi output structure.

### 6.9. Confidence monitoring

Theo dõi theo epoch:

- Histogram confidence.
- Tỷ lệ accepted samples.
- Accepted samples theo class/domain.
- Pseudo-label precision trên audit subset.
- Main validation metric và calibration.

Nếu confidence tăng nhưng pseudo-label precision giảm, đó có thể là confirmation bias hoặc drift.

## 7. Data pipeline và protocol huấn luyện

### 7.1. Tách dữ liệu

Tách labeled data thành train và validation; giữ test set độc lập. Unlabeled pool dùng cho training theo setting đã công bố. Không lấy validation/test labels để tạo pseudo-labels, tune model liên tục hoặc chọn augmentation policy sau khi nhìn test.

### 7.2. Labeled/unlabeled batch ratio

Mỗi step có labeled batch size \(B_L\) và unlabeled batch size \(B_U=\mu B_L\), với \(\mu\) là unlabeled ratio. \(\mu\) lớn làm tăng số pseudo-label candidates mỗi step nhưng cũng tăng compute và ảnh hưởng tỷ lệ supervised/unsupervised gradients.

### 7.3. Sampling

Sampling có thể:

- Uniform từ labeled và unlabeled pools.
- Class-balanced trên labeled data.
- Domain-balanced hoặc source-balanced.
- Repeated sampling từ unlabeled pool nếu pool lớn.

Ghi rõ sampling policy. Nếu unlabeled data được lấy từ một source nhiều hơn, model có thể tối ưu theo source đó thay vì deployment mix.

### 7.4. Supervised warm-up

Một số pipeline khởi tạo bằng supervised training trên labeled set để model có dự đoán ban đầu tốt hơn. Sau đó bật unsupervised loss hoặc tăng dần \(\lambda_u(t)\). Warm-up giảm nguy cơ pseudo-label sớm quá nhiễu, nhưng không phải bắt buộc trong mọi phương pháp.

### 7.5. Ramp-up của unsupervised loss

Có thể tăng dần weight:

\[
\lambda_u(t)=\lambda_{\max}
\min\left(1,\frac{t}{T_{\mathrm{ramp}}}\right).
\]

Schedule tuyến tính chỉ là ví dụ. Ramp-up quá chậm có thể lãng phí dữ liệu chưa nhãn; quá nhanh có thể làm noisy pseudo-labels chi phối. Tune bằng validation và theo dõi gradient contributions.

### 7.6. Teacher update và optimizer

Student được cập nhật bằng optimizer; EMA teacher được cập nhật sau optimizer step. Teacher thường ở eval mode, không tính gradient. Khi dùng BatchNorm, cần xác định teacher có copy/EMA running statistics hay cập nhật theo forward pass; policy này ảnh hưởng kết quả.

### 7.7. Checkpoint và resume

Lưu student weights, teacher EMA weights, optimizer, scheduler, scaler nếu mixed precision, global step, random states, threshold và augmentation configs. Chỉ lưu student có thể làm mất teacher state và khiến resumed run khác trajectory.

### 7.8. Data leakage

Kiểm tra duplicate/near-duplicate giữa labeled, unlabeled, validation và test. Nếu cùng entity/video/session xuất hiện ở nhiều split, model có thể nhận ra sample thay vì học generalizable features. Dùng group/time split theo use case.

### 7.9. Pseudo-label audit

Chọn một audit subset từ unlabeled pool, gán nhãn thủ công độc lập và đo precision/coverage theo class/domain. Không đưa audit labels vào training nếu đang dùng chúng để báo cáo pseudo-label quality; nếu dùng để tune threshold thì phải tách khỏi test và ghi rõ vai trò.

## 8. Ví dụ PyTorch: weak-to-strong pseudo-labeling với EMA teacher

### 8.1. Giả định của ví dụ

Ví dụ minh họa image classification với:

- Student nhận labeled images và strong-augmented unlabeled images.
- EMA teacher nhận weak-augmented unlabeled images.
- Teacher tạo hard pseudo-label.
- Confidence threshold quyết định sample nào đóng góp unsupervised loss.
- Tổng loss gồm supervised cross-entropy và weighted pseudo-label cross-entropy.

Đây là training step minh họa theo hướng FixMatch kết hợp EMA teacher. Các phương pháp chuẩn có thể dùng teacher/update/BatchNorm policy khác; khi tái lập paper cần tuân đúng implementation và config gốc.

### 8.2. Khởi tạo teacher

~~~python
import copy
import torch
import torch.nn.functional as F

student = build_model(num_classes=num_classes).to(device)
teacher = copy.deepcopy(student).to(device)
teacher.requires_grad_(False)
teacher.eval()

optimizer = torch.optim.AdamW(
    student.parameters(), lr=3e-4, weight_decay=1e-4
)
~~~

Teacher khởi tạo từ student để hai model có cùng weights ban đầu. Trong ví dụ này, teacher chỉ được cập nhật bằng EMA sau mỗi optimizer step.

### 8.3. EMA update

~~~python
@torch.no_grad()
def update_ema(teacher, student, decay=0.999):
    for teacher_param, student_param in zip(
        teacher.parameters(), student.parameters()
    ):
        teacher_param.mul_(decay).add_(
            student_param, alpha=1.0 - decay
        )

    # Copy buffers such as BatchNorm running statistics.
    for teacher_buffer, student_buffer in zip(
        teacher.buffers(), student.buffers()
    ):
        teacher_buffer.copy_(student_buffer)
~~~

EMA áp dụng cho parameters; ví dụ copy buffers từ student để teacher dùng running statistics mới. Một số implementation dùng policy khác cho BatchNorm buffers. Cần ghi rõ policy và kiểm tra teacher prediction stability.

### 8.4. Một training step

~~~python
def train_step(
    student,
    teacher,
    optimizer,
    x_l,
    y_l,
    u_weak,
    u_strong,
    thresholds,
    lambda_u,
    device,
):
    student.train()
    teacher.eval()

    x_l = x_l.to(device)
    y_l = y_l.to(device)
    u_weak = u_weak.to(device)
    u_strong = u_strong.to(device)
    thresholds = torch.as_tensor(
        thresholds, device=device, dtype=torch.float32
    )

    # Supervised objective.
    logits_l = student(x_l)
    loss_sup = F.cross_entropy(logits_l, y_l)

    # Teacher creates targets from weak views without gradients.
    with torch.no_grad():
        logits_u_w = teacher(u_weak)
        probs_u_w = torch.softmax(logits_u_w, dim=-1)
        confidence, pseudo_y = probs_u_w.max(dim=-1)
        if thresholds.ndim == 0:
            sample_threshold = thresholds.expand_as(confidence)
        else:
            sample_threshold = thresholds[pseudo_y]
        mask = (confidence >= sample_threshold).float()

    # Student must match pseudo-labels on strong views.
    logits_u_s = student(u_strong)
    per_sample_unsup = F.cross_entropy(
        logits_u_s, pseudo_y, reduction="none"
    )
    loss_unsup = (per_sample_unsup * mask).mean()

    loss = loss_sup + lambda_u * loss_unsup

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
    update_ema(teacher, student)

    stats = {
        "loss": loss.detach(),
        "loss_sup": loss_sup.detach(),
        "loss_unsup": loss_unsup.detach(),
        "pseudo_coverage": mask.mean().detach(),
        "mean_confidence": confidence.mean().detach(),
    }
    return stats
~~~

Ở đây thresholds có thể là một scalar lặp cho mọi lớp hoặc một vector có một giá trị mỗi class. Nếu dùng class-wise threshold, phần tử threshold được chọn theo class pseudo-label dự đoán. Mask được lấy từ teacher và không có gradient.

### 8.5. Unsupervised loss normalization

Đoạn code chia tổng masked loss cho \(B_U\), tương đương:

\[
\mathcal L_u=\frac{1}{B_U}\sum_jm_j\ell_j.
\]

Cách này khiến loss nhỏ khi coverage thấp. Một lựa chọn khác là chia cho số accepted samples:

\[
\mathcal L_u^{\mathrm{accepted}}=
\frac{\sum_jm_j\ell_j}{\max(1,\sum_jm_j)}.
\]

Hai cách có ý nghĩa khác nhau. Cách thứ nhất để coverage ảnh hưởng trực tiếp tới tổng gradient; cách thứ hai giữ scale gần ổn định khi coverage thay đổi nhưng mỗi accepted sample có trọng số lớn hơn lúc coverage thấp. Chọn theo thuật toán và ghi rõ trong experiment config.

### 8.6. Ramp-up unsupervised weight

~~~python
def unsup_weight(step, ramp_steps, max_weight=1.0):
    if ramp_steps <= 0:
        return max_weight
    progress = min(1.0, step / ramp_steps)
    return max_weight * progress
~~~

Hàm trên tạo linear ramp-up đơn giản. Có thể dùng sigmoid hoặc schedule khác. Chọn schedule bằng validation và theo dõi gradient contribution, không chỉ total loss.

### 8.7. Labeled/unlabeled training loop

~~~python
for step, (labeled_batch, unlabeled_batch) in enumerate(train_iter):
    x_l = labeled_batch["image"]
    y_l = labeled_batch["label"]
    u_weak = unlabeled_batch["weak"]
    u_strong = unlabeled_batch["strong"]

    weight_u = unsup_weight(
        step, ramp_steps=5000, max_weight=1.0
    )
    stats = train_step(
        student, teacher, optimizer,
        x_l, y_l, u_weak, u_strong,
        thresholds=class_thresholds,
        lambda_u=weight_u,
        device=device,
    )
~~~

Ví dụ giả định dataloader đã trả về hai views từ cùng unlabeled sample. Cần đảm bảo thứ tự weak/strong views khớp nhau theo batch index; nếu shuffle độc lập, pseudo-label sẽ gán cho nhầm mẫu.

### 8.8. Đo pseudo-label quality trên audit subset

~~~python
@torch.no_grad()
def pseudo_label_audit(
    teacher, images, true_labels, threshold, device
):
    teacher.eval()
    probs = torch.softmax(teacher(images.to(device)), dim=-1)
    confidence, pseudo_y = probs.max(dim=-1)
    threshold = torch.as_tensor(
        threshold, device=device, dtype=confidence.dtype
    )
    if threshold.ndim == 0:
        selected_threshold = threshold.expand_as(confidence)
    else:
        selected_threshold = threshold[pseudo_y]
    accepted = confidence >= selected_threshold

    if accepted.any():
        precision = (
            pseudo_y[accepted] == true_labels.to(device)[accepted]
        ).float().mean()
    else:
        precision = torch.tensor(float("nan"), device=device)

    coverage = accepted.float().mean()
    return precision.item(), coverage.item()
~~~

Hàm này chỉ dùng cho một audit subset có ground-truth labels được gán độc lập. Không gọi nó trên test labels trong quá trình training/tuning. Nếu không có audit labels, có thể theo dõi confidence/coverage nhưng không được gọi đó là pseudo-label precision.

### 8.9. Lưu checkpoint

~~~python
torch.save(
    {
        "student": student.state_dict(),
        "teacher": teacher.state_dict(),
        "optimizer": optimizer.state_dict(),
        "step": step,
        "class_thresholds": class_thresholds,
        "lambda_u": weight_u,
    },
    checkpoint_path,
)
~~~

Trong thực tế cần lưu thêm scheduler, AMP scaler, random states, augmentation config, dataset version và EMA decay. Khi resume, phục hồi cả teacher state để giữ đúng training trajectory.

### 8.10. Những điểm cần hoàn thiện trong production

- Dùng mixed precision và gradient clipping nếu phù hợp.
- Cân nhắc interleaving labeled/weak/strong batches để quản lý BatchNorm statistics.
- Kiểm tra teacher/student mode và buffers.
- Hỗ trợ distributed training, sampler và deterministic seeds.
- Ghi pseudo-label coverage/precision theo class và domain.
- Đảm bảo threshold tensor, label IDs và class mapping thống nhất.

## 9. Đánh giá semi-supervised learning

### 9.1. Main task metrics

Đánh giá trên validation/test có nhãn độc lập bằng metric phù hợp:

- Classification: accuracy, macro-F1, balanced accuracy, AUROC hoặc PR-AUC.
- Segmentation: mIoU, Dice và per-class IoU.
- Detection: mAP, recall và localization quality.
- Regression: MAE, RMSE và calibration/uncertainty nếu có.

Với class imbalance, macro metrics và per-class recall thường cung cấp thông tin mà accuracy tổng bỏ sót.

### 9.2. Label efficiency curve

Đánh giá model ở nhiều tỷ lệ labeled data, ví dụ 1%, 5%, 10%, 25% và 100% của training labels. Vẽ main metric theo số lượng nhãn. SSL tốt nên cải thiện trong vùng ít nhãn mà không suy giảm khi có thêm labels.

### 9.3. Pseudo-label precision và coverage

Trên audit subset có nhãn độc lập, báo:

- Precision của accepted pseudo-labels.
- Coverage tổng và theo class.
- Confidence distribution của correct/incorrect pseudo-labels.
- Precision/coverage theo domain hoặc subgroup.

Coverage cao với precision thấp có thể gây hại; precision cao nhưng coverage rất thấp có thể không đủ tín hiệu bổ trợ.

### 9.4. Calibration

Đo ECE, Brier score hoặc NLL trên validation. Vẽ reliability diagram và kiểm tra calibration theo class/domain. Calibration tổng tốt không đảm bảo threshold có cùng precision trên mọi subgroup.

### 9.5. Robustness

Đánh giá dưới domain shift, corruptions, noise hoặc augmentation conditions phù hợp use case. Với unlabeled pool khác domain, báo riêng hiệu năng trên in-domain và shifted test.

### 9.6. Compute and data efficiency

Ghi:

- Tổng số labeled/unlabeled examples được đọc.
- Training steps, epochs và optimizer updates.
- GPU time, peak memory và throughput.
- Chi phí augmentation/teacher forward.
- Số lượng pseudo-label được accepted.

So sánh supervised baseline với compute budget hợp lý. SSL có thể cải thiện metric nhưng cần nhiều forward passes hơn.

### 9.7. Ablation bắt buộc

Các run tối thiểu:

| Run | Thành phần | Câu hỏi |
| --- | --- | --- |
| R0 | Supervised only | Baseline khi chỉ dùng labeled data |
| R1 | Pseudo-label, weak view | Pseudo-label có ích không? |
| R2 | Consistency, không hard threshold | Consistency có ích độc lập không? |
| R3 | Weak-to-strong + threshold | Kết hợp hai view có cải thiện không? |
| R4 | EMA teacher | Teacher stability ảnh hưởng thế nào? |
| R5 | Threshold/schedule sweep | Sensitivity với hyperparameters ra sao? |

Giữ cùng data splits, backbone, compute budget và validation policy càng nhất quán càng tốt.

### 9.8. Statistical uncertainty

Chạy nhiều seeds khi có thể; báo mean/std hoặc confidence intervals. Với ít labeled examples, sample selection và random seed có thể ảnh hưởng mạnh. Nên lặp lại labeled subset sampling nếu mục tiêu là đánh giá label efficiency.

### 9.9. Test discipline

Chỉ dùng validation để chọn threshold, schedule, augmentation và checkpoint. Sau khi khóa cấu hình, đánh giá test một lần theo protocol đã định. Nếu dùng test để điều chỉnh pseudo-labeling, test không còn là đánh giá độc lập.

## 10. Failure modes và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Supervised metric giảm sau khi bật SSL | Pseudo-label noise hoặc unsupervised weight quá lớn | So R0/R1, accepted precision và gradient contribution |
| Coverage gần 0 | Threshold quá cao hoặc teacher chưa học được | Confidence histogram, supervised warm-up |
| Coverage cao nhưng precision thấp | Threshold thấp, overconfidence hoặc OOD samples | Audit subset, calibration, per-class precision |
| Pseudo-labels tập trung vài lớp | Class imbalance hoặc class-wise confidence khác nhau | Accepted histogram theo class, confusion matrix |
| Confidence tăng nhưng accuracy giảm | Confirmation bias | Audit precision theo epoch và subgroup |
| Train loss giảm nhưng validation không tăng | Consistency shortcut hoặc unlabeled domain shift | Domain split, augmentation audit |
| Model dự đoán một class | Class collapse hoặc distribution alignment sai | Predicted class prior, class-wise recall |
| Teacher và student lệch mạnh | EMA decay/update/buffers không phù hợp | Teacher-student agreement và BN statistics |
| Strong augmentation tạo nhiều lỗi | Transform làm thay đổi semantics | Xem mẫu augmented và đo label preservation |
| SSL chỉ tốt trên unlabeled source | Domain overfitting | Held-out source/time/device evaluation |

### 10.1. Confirmation bias

Nếu accepted pseudo-labels sai có hệ thống, tăng unsupervised weight sẽ làm lỗi mạnh hơn. Hãy kiểm tra pseudo-label precision trên audit subset theo epoch, class và domain. Có thể giảm weight, tăng threshold, dùng teacher ổn định hơn hoặc dừng pseudo-labeling khi chất lượng giảm.

### 10.2. Class collapse

Model có thể dự đoán phần lớn unlabeled samples thành một class, khiến pseudo-label pool mất cân bằng. Kiểm tra predicted class distribution trước và sau thresholding. Cân nhắc class-balanced labeled batches, per-class thresholds hoặc distribution alignment chỉ khi class prior tham chiếu đáng tin.

### 10.3. Threshold quá cao

Nếu chỉ một nhóm mẫu rất dễ được nhận, model có thể không học thêm các vùng quyết định khó. Xem precision-coverage curve và per-class coverage. Có thể dùng dynamic/class-wise threshold, nhưng cần đảm bảo accepted pseudo-label precision không giảm dưới mức chấp nhận.

### 10.4. Threshold quá thấp

Threshold thấp đưa nhiều noisy targets vào loss. Nếu validation giảm sau khi tăng coverage, kiểm tra precision trước khi giảm threshold thêm. Có thể dùng soft pseudo-label, temperature, teacher ensemble hoặc confidence calibration.

### 10.5. Unlabeled domain shift

Nếu unlabeled pool khác deployment hoặc labeled data, model có thể học phân phối sai. So sánh feature statistics, source metadata, predicted class priors và audit labels theo domain. Lọc OOD, domain adaptation hoặc thu thập unlabeled data gần deployment hơn có thể cần thiết.

### 10.6. Augmentation làm đổi nhãn

Consistency loss sẽ phạt model khi nó phản ứng đúng với một thay đổi có ý nghĩa. Ví dụ crop bỏ vật thể chính, đảo trái/phải trong task hướng, time reversal trong forecasting hoặc pitch shift trong speaker recognition. Audit từng transform và bỏ các phép biến đổi không giữ semantics.

### 10.7. Teacher không ổn định

EMA decay quá thấp khiến teacher gần student và ít smoothing; quá cao khiến teacher chậm thích nghi. Kiểm tra teacher-student agreement, validation performance và pseudo-label precision. Đồng thời xác minh buffers như BatchNorm running mean/variance được cập nhật đúng policy.

### 10.8. BatchNorm và batch composition

Nếu teacher forward weak view và student forward labeled/strong views ở các batch riêng, running statistics có thể phản ánh các distributions khác nhau. Có thể interleave views, dùng normalization ít phụ thuộc batch hoặc áp dụng policy riêng cho teacher buffers. Cần đánh giá ảnh hưởng tới inference mode.

### 10.9. Unsupervised loss chi phối

Theo dõi \(\lambda_u\mathcal L_u\), gradient norms và cosine giữa supervised/unsupervised gradients trên shared parameters. Scalar loss nhỏ vẫn có thể tạo gradient lớn; scalar loss lớn không nhất thiết chi phối. Điều chỉnh weight/schedule dựa trên gradient và main validation.

### 10.10. Duplicate và leakage

Nếu cùng ảnh/video/entity xuất hiện trong labeled, unlabeled và test splits, model có thể ghi nhớ sample. Dùng duplicate detection và group/time splits. Unlabeled data không được dùng để truy cập hoặc suy ra test labels.

## 11. Mở rộng theo loại dữ liệu và bài toán

### 11.1. Semi-supervised segmentation

Pseudo-label là mask dự đoán theo pixel. Có thể threshold confidence từng pixel, dùng class-wise thresholds và consistency sau khi transform mask về cùng coordinate frame. Pixel labels có spatial correlation; không coi hàng triệu pixels là các observations độc lập khi tính uncertainty.

Các vấn đề thường gặp:

- Class imbalance giữa background và foreground.
- Biên đối tượng có confidence thấp.
- Strong geometric augmentation cần biến đổi mask đồng bộ.
- Pseudo-label sai ở vùng nhỏ có thể bị loss background lấn át.

Đánh giá mIoU/Dice và per-class metrics, đặc biệt với classes nhỏ/hiếm.

### 11.2. Semi-supervised object detection

Pseudo-label gồm bounding boxes, class scores và localization. Pipeline thường cần confidence filtering, non-maximum suppression và xử lý box regression consistency. Detection pseudo-label quality không thể chỉ đánh giá bằng class confidence; box localization cũng quan trọng.

### 11.3. Semi-supervised NLP

Pseudo-label có thể là class sentence, token tags hoặc sequence. Với sequence labeling, confidence có thể tính theo token, sequence hoặc span; chọn cách nào ảnh hưởng mạnh đến coverage. Augmentation cần bảo toàn entity, negation, số và quan hệ cú pháp.

### 11.4. Speech và audio

Pseudo-label ASR có thể là transcript; confidence có thể dùng token confidence, sequence score hoặc agreement giữa models. Consistency có thể dùng audio augmentations và teacher predictions. Transcript lỗi có thể làm sai alignments và tăng lỗi lặp; đánh giá WER/CER trên test có transcript chuẩn.

### 11.5. Time series

Unlabeled sequences có thể dùng consistency giữa noise/masking/window views. Pseudo-label cho event classification hoặc operating mode cần giữ causal timing. Forecasting không được dùng future context vượt quá thời điểm dự báo. Đánh giá theo time split và regime changes.

### 11.6. Graph data

Pseudo-label có thể gán node/graph classes; consistency có thể so dự đoán khi sample subgraph hoặc perturb edges/features. Cần tránh graph leakage giữa train/test nodes và giữ graph topology có ý nghĩa. Perturbation edge tùy tiện có thể phá cấu trúc quan hệ.

### 11.7. Multi-label classification

Không dùng argmax một class. Với mỗi label \(c\), pseudo-target có thể là binary decision dựa trên \(p_c\) và threshold riêng \(\tau_c\), hoặc soft target. Calibration/threshold phải được đánh giá riêng theo label và prevalence.

### 11.8. Regression

Pseudo-label là giá trị liên tục; confidence có thể dựa trên predictive uncertainty, ensemble variance hoặc teacher agreement. Threshold theo softmax max không áp dụng trực tiếp. Consistency loss có thể là MSE/Huber giữa predictions, nhưng cần scale/normalize target và tránh ép bất biến khi output phải biến đổi theo input.

### 11.9. OOD và open-set SSL

Nếu unlabeled pool có classes ngoài label set, pseudo-labeling closed-set có thể ép chúng vào lớp gần nhất. Cần reject/unknown class, OOD detection hoặc lọc theo domain. Báo riêng hiệu năng known-class và unknown detection; không dùng confidence threshold như một OOD detector đã được xác nhận.

## 12. Thiết kế thí nghiệm

### 12.1. Xác định câu hỏi

Ví dụ câu hỏi:

- Pseudo-label có cải thiện main task khi nhãn chỉ có 5% không?
- Strong augmentation có tăng robustness hay làm giảm pseudo-label precision?
- EMA teacher có ổn định hơn student self-labeling?
- Class-wise threshold có cải thiện lớp hiếm?
- Unlabeled data từ domain mới có giúp hay gây negative transfer?

Mỗi run nên trả lời một câu hỏi cụ thể.

### 12.2. Baselines

Tối thiểu nên có:

- Supervised-only trên đúng labeled subset.
- SSL không pseudo-label hoặc không consistency để tách tác động.
- Full method.
- Nếu có thể, pretrained/self-supervised baseline.

Đảm bảo baseline được tune hợp lý và không bị cắt compute quá mức so với SSL.

### 12.3. Labeled data fractions

Chạy nhiều labeled fractions và lặp lại việc chọn labeled subset với nhiều seeds. Ghi cách stratify, class balance và số sample thực tế. Cùng một labeled subset nên được dùng để so các phương pháp trong một paired comparison.

### 12.4. Ablation hyperparameters

Sweep có kiểm soát:

- Confidence threshold \(\tau\).
- Unlabeled ratio \(\mu\).
- Unsupervised weight \(\lambda_u\).
- Ramp-up length.
- EMA decay.
- Weak/strong augmentation policy.
- Temperature và class-wise threshold.

Không thay đồng thời quá nhiều biến khiến khó giải thích kết quả.

### 12.5. Pseudo-label audit protocol

Lấy một subset audit độc lập từ unlabeled pool, phân tầng theo class/domain/confidence và gán nhãn thủ công. Báo precision/coverage và confusion matrix. Nếu audit subset được dùng để tune, tạo thêm test set độc lập cho đánh giá cuối.

### 12.6. Domain split

Nếu dữ liệu đến từ nhiều camera/site/speaker/device/time periods, giữ một số groups làm held-out domain. Điều này giúp biết SSL cải thiện generalization hay chỉ tận dụng unlabeled samples gần training distribution.

### 12.7. Report table

| Method | Labeled fraction | Main metric | Pseudo-label precision | Coverage | ECE | GPU time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Supervised | ... | ... | — | — | ... | ... |
| Pseudo-label | ... | ... | ... | ... | ... | ... |
| Consistency | ... | ... | — | ... | ... | ... |
| Combined SSL | ... | ... | ... | ... | ... | ... |

Điền số đo thực nghiệm của chính dataset; không điền số minh họa như kết quả đã xác nhận.

### 12.8. Quyết định triển khai

Giữ SSL khi main metric cải thiện có ý nghĩa, pseudo-label precision đủ cao, subgroup không suy giảm ngoài constraints và chi phí compute/monitoring chấp nhận được. Nếu gain chỉ có trên in-domain data, giới hạn deployment scope hoặc thu thêm dữ liệu đại diện.

## 13. Ví dụ tính toán: threshold và unsupervised loss

### 13.1. Precision và coverage

Giả sử audit subset có 5 mẫu với confidence và kết quả pseudo-label:

| Mẫu | Confidence | Pseudo-label đúng? |
| --- | ---: | --- |
| \(u_1\) | 0.96 | Có |
| \(u_2\) | 0.82 | Không |
| \(u_3\) | 0.71 | Có |
| \(u_4\) | 0.55 | Không |
| \(u_5\) | 0.93 | Có |

Với \(\tau=0.80\), accepted samples là \(u_1,u_2,u_5\):

\[
\operatorname{coverage}=\frac{3}{5}=60\%,
\qquad
\operatorname{precision}=\frac{2}{3}\approx66.7\%.
\]

Với \(\tau=0.90\), accepted samples là \(u_1,u_5\):

\[
\operatorname{coverage}=\frac{2}{5}=40\%,
\qquad
\operatorname{precision}=\frac{2}{2}=100\%.
\]

Ví dụ cho thấy tăng threshold có thể tăng precision nhưng giảm coverage. Đây là số liệu minh họa; trong thực nghiệm phải đo trên audit subset độc lập. Nếu model overconfident, threshold cao vẫn có thể giữ nhiều pseudo-label sai.

### 13.2. Masked unsupervised loss

Giả sử per-sample cross-entropy là:

\[
\ell=[0.2,\;0.8,\;1.1,\;0.4,\;0.6]
\]

và mask:

\[
m=[1,\;1,\;0,\;0,\;1].
\]

Theo cách normalize trên batch size:

\[
\mathcal L_u=
\frac{0.2+0.8+0.6}{5}
=\boxed{0.32}.
\]

Theo cách normalize trên accepted count:

\[
\mathcal L_u^{\mathrm{accepted}}=
\frac{0.2+0.8+0.6}{3}
=\boxed{0.5333}.
\]

Loss thứ hai có scale lớn hơn khi coverage thấp. Vì vậy threshold và loss normalization tương tác với nhau; không nên tune riêng lẻ mà bỏ qua objective thực tế.

### 13.3. Tính unsupervised weight

Nếu \(\lambda_{\max}=2\), ramp-up trong \(T_{\mathrm{ramp}}=10\,000\) steps theo schedule tuyến tính, tại step \(t=2\,500\):

\[
\lambda_u(t)=2\frac{2500}{10000}=\boxed{0.5}.
\]

Tổng loss là:

\[
\mathcal L=\mathcal L_{\mathrm{sup}}+0.5\mathcal L_u.
\]

Weight chỉ là hệ số trong objective; ảnh hưởng lên shared update còn phụ thuộc gradient của từng loss.

## 14. Bài tập thực hành và tự đối chiếu

Các số liệu trong bài tập được tạo để luyện tính toán, không phải kết quả benchmark.

### Bài 1 — Phân biệt learning paradigms

Một nhóm có 2.000 ảnh gán nhãn và 100.000 ảnh cùng nguồn chưa gán nhãn. Họ dùng 2.000 ảnh để tính cross-entropy, dùng dự đoán teacher trên ảnh weak view làm pseudo-label và yêu cầu student khớp trên strong view.

1. Đây là supervised, self-supervised hay semi-supervised learning?
2. Thành phần nào là supervised loss?
3. Thành phần nào tận dụng unlabeled data?

### Bài 2 — Confidence threshold

Confidence của 6 mẫu chưa nhãn là:

\[
[0.98,\;0.91,\;0.84,\;0.79,\;0.62,\;0.51].
\]

1. Với \(\tau=0.8\), coverage là bao nhiêu?
2. Với \(\tau=0.9\), coverage là bao nhiêu?
3. Vì sao chưa thể suy ra pseudo-label precision chỉ từ confidence list?

### Bài 3 — Precision và coverage

Trong 20 accepted pseudo-labels, 17 nhãn đúng theo audit. Tổng unlabeled pool có 100 mẫu.

1. Tính precision.
2. Tính coverage.
3. Nêu trade-off nếu giảm threshold để nhận thêm 30 mẫu nhưng precision giảm.

### Bài 4 — Masked loss

Per-sample losses là \([0.3,0.7,1.0,0.5]\), mask là \([1,0,1,0]\). Tính unsupervised loss khi normalize theo batch size và theo accepted count.

### Bài 5 — EMA teacher

Teacher parameter hiện tại là 2.0, student parameter sau optimizer step là 4.0, EMA decay \(\alpha=0.9\). Tính teacher parameter mới:

\[
\bar\theta_t=\alpha\bar\theta_{t-1}+(1-\alpha)\theta_t.
\]

### Bài 6 — Augmentation semantics

Main task nhận diện biển báo giao thông. Đánh giá horizontal flip, random crop mạnh và color jitter. Phép nào có nguy cơ làm thay đổi target? Giải thích và đề xuất policy.

### Bài 7 — Class imbalance

Accepted pseudo-label histogram là [800, 150, 50] cho ba lớp. Labeled training set gần cân bằng. Nêu hai nguyên nhân có thể và ba cách kiểm tra/khắc phục.

### Bài 8 — Confirmation bias

Sau 20 epochs, confidence trung bình tăng từ 0.72 lên 0.94 nhưng pseudo-label precision trên audit subset giảm từ 90% xuống 76%. Diễn giải và đề xuất hành động.

### Bài 9 — Distribution shift

Labeled data đến từ camera A ban ngày; unlabeled pool chủ yếu từ camera B ban đêm. Vì sao pseudo-labeling có thể gây hại? Thiết kế domain-aware evaluation.

### Bài 10 — Phân biệt FixMatch và Mean Teacher

Mô tả nguồn target, cách cập nhật teacher và loss chính của mỗi phương pháp. Nêu một lý do vì sao không nên gọi mọi weak/strong consistency method là FixMatch.

### Bài 11 — Thiết kế ablation

Bạn có 5% labeled data và nhiều unlabeled samples. Đề xuất các run để tách tác động supervised baseline, pseudo-labeling, consistency, EMA teacher và threshold.

### Bài 12 — Đánh giá triển khai

Một SSL model tăng accuracy tổng 2 điểm phần trăm nhưng giảm recall lớp hiếm 6 điểm, tăng latency 25% và chỉ có pseudo-label audit trên một camera. Bạn cần thêm bằng chứng nào trước khi quyết định triển khai?

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** Đây là semi-supervised learning vì dùng labeled và unlabeled data. Cross-entropy trên 2.000 ảnh là supervised loss; teacher pseudo-label và consistency giữa weak/strong views tạo unsupervised loss.

**Bài 2.** Với \(\tau=0.8\), 3/6 mẫu được nhận, coverage \(=\boxed{50\%}\). Với \(\tau=0.9\), 2/6, coverage \(=\boxed{33.3\%}\). Confidence không cho biết correctness nếu chưa biết calibration hoặc audit labels.

**Bài 3.** Precision \(=17/20=\boxed{85\%}\). Coverage \(=20/100=\boxed{20\%}\). Nhận thêm 30 mẫu có thể tăng coverage nhưng cần đo precision mới và tác động lên main validation; không nên giả định nhiều pseudo-label hơn luôn tốt hơn.

**Bài 4.** Accepted loss sum \(=0.3+1.0=1.3\). Normalize theo batch size: \(1.3/4=\boxed{0.325}\). Normalize theo accepted count: \(1.3/2=\boxed{0.65}\).

**Bài 5.** \(\bar\theta_t=0.9(2.0)+0.1(4.0)=1.8+0.4=\boxed{2.2}\).

**Bài 6.** Horizontal flip có thể đảo hướng/biểu tượng và làm sai biển báo; random crop mạnh có thể cắt mất ký hiệu; color jitter mạnh có thể làm đổi màu tín hiệu. Dùng flip chỉ khi nhãn bất biến với hướng, crop giữ trọn biển báo và color jitter giới hạn theo điều kiện camera.

**Bài 7.** Có thể model thiên về class phổ biến hoặc unlabeled pool thật sự lệch prior; threshold chung có thể nhận lớp dễ nhiều hơn. Kiểm tra predicted/accepted histogram theo domain, confusion matrix trên audit set, per-class precision/coverage; thử class-wise threshold, balanced sampling hoặc distribution alignment với prior đã xác minh.

**Bài 8.** Model đang tự tin hơn nhưng kém chính xác trên pseudo-labels, dấu hiệu confirmation bias hoặc distribution drift. Giảm unsupervised weight, kiểm tra class/domain precision, tăng threshold có kiểm chứng, cải thiện teacher/calibration, xem lại augmentation và unlabeled pool.

**Bài 9.** Domain shift về camera và ánh sáng làm teacher có thể gán sai có hệ thống; confidence có thể overestimate. Giữ camera/time group làm held-out domains, audit pseudo-labels riêng ngày/đêm và camera A/B, báo precision/coverage và main metric theo từng group.

**Bài 10.** FixMatch dùng hard pseudo-label từ weak augmentation, confidence mask và student CE trên strong augmentation; thường dùng cùng model weights để tạo weak prediction trong thuật toán cơ bản. Mean Teacher duy trì teacher bằng EMA của student và tối ưu consistency giữa teacher/student predictions. Tên FixMatch chỉ đúng khi các thành phần cốt lõi tương ứng, không phải mọi phương pháp có hai augmentations.

**Bài 11.** Chạy supervised-only; pseudo-label với weak view; consistency-only; weak-to-strong combined; combined + EMA teacher; sweep threshold và unsupervised weight. Dùng cùng labeled subsets/seeds, validation và compute budget hợp lý; đo pseudo-label audit precision/coverage.

**Bài 12.** Cần per-class/subgroup recall, confidence intervals, false-negative cost, pseudo-label precision/coverage theo camera và ban đêm, calibration, latency trên target hardware và domain-shift test. Chỉ tăng accuracy tổng chưa đủ để triển khai nếu lớp hiếm là lớp quan trọng.

</details>

## 15. Checklist triển khai semi-supervised learning

- [ ] Đã định nghĩa main task, label space và primary metric.
- [ ] Labeled/unlabeled pools cùng phù hợp với deployment setting.
- [ ] Train/validation/test splits độc lập; đã kiểm tra duplicate và group leakage.
- [ ] Đã ghi rõ inductive hay transductive SSL.
- [ ] Augmentations giữ semantics hoặc output được biến đổi equivariantly đúng cách.
- [ ] Supervised-only baseline được huấn luyện và tune hợp lý.
- [ ] Pseudo-label type (hard/soft), teacher source và confidence definition được ghi rõ.
- [ ] Threshold chung/class-wise và precision-coverage được đánh giá.
- [ ] Đã kiểm tra calibration và OOD/unlabeled domain shift.
- [ ] Unsupervised weight, ramp-up và labeled/unlabeled ratio được ghi rõ.
- [ ] EMA teacher parameters và buffers được cập nhật theo policy xác định.
- [ ] Missing labels, class imbalance và class prior được xử lý có kiểm soát.
- [ ] Theo dõi pseudo-label precision/coverage theo class/domain trên audit subset.
- [ ] Đánh giá main metrics, subgroup, robustness và calibration.
- [ ] Có ablation tách pseudo-label, consistency, EMA và augmentation.
- [ ] Báo compute, latency, memory và số unlabeled examples đã dùng.
- [ ] Checkpoint lưu student, teacher, optimizer, scheduler, threshold và configs.
- [ ] Test set chỉ dùng sau khi khóa toàn bộ lựa chọn.

**Kết luận:** Semi-supervised learning tận dụng dữ liệu chưa nhãn bằng cách tạo thêm tín hiệu học từ prediction và tính ổn định dưới perturbations. Pseudo-labeling cung cấp target tạm thời; consistency regularization buộc model giữ dự đoán phù hợp giữa các views. Kết hợp weak-to-strong augmentation, confidence filtering và teacher EMA có thể cải thiện hiệu quả khi nhãn ít, nhưng chỉ khi pseudo-label đủ chính xác và augmentation bảo toàn semantics. Cần theo dõi precision cùng coverage, class/domain balance, calibration và main-task metrics; số pseudo-label lớn hoặc confidence cao tự thân không chứng minh model tốt hơn.
