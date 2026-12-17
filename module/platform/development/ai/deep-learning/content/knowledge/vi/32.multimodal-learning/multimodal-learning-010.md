# Kiểm tra shortcut learning và thiên lệch từ một phương thức

Mô hình học đa phương thức (multimodal learning) kết hợp thông tin từ nhiều nguồn như ảnh, văn bản, âm thanh, video, cảm biến hoặc dữ liệu đồ thị. Mục tiêu là khai thác tín hiệu bổ sung giữa các phương thức để dự đoán tốt hơn, hiểu ngữ cảnh đầy đủ hơn hoặc hoạt động ổn định khi một nguồn thông tin bị thiếu.

Tuy nhiên, mô hình có thể đạt điểm validation cao bằng cách dựa vào một tín hiệu dễ nhưng không bền vững. Ví dụ, hệ thống phân loại ảnh và chú thích có thể học rằng một từ khóa thường xuất hiện cùng nhãn; mô hình âm thanh-video có thể dự đoán hành động chỉ từ nền âm thanh; mô hình ảnh y tế có thể dựa vào ký hiệu của bệnh viện hoặc chữ in trên ảnh thay vì cấu trúc giải phẫu. Đây là **shortcut learning** khi mô hình khai thác tương quan dễ học nhưng không phản ánh quy luật cần tổng quát hóa.

Một vấn đề liên quan là **modality dominance**: một nhánh như văn bản hoặc âm thanh có thể chi phối fusion representation, khiến các nhánh khác gần như không đóng góp. Modality dominance không phải lúc nào cũng sai; một phương thức có thể thật sự chứa phần lớn thông tin hữu ích cho một tác vụ. Vấn đề xuất hiện khi sự phụ thuộc đó che giấu shortcut, làm mô hình yếu khi phương thức chi phối bị nhiễu, thay đổi hoặc không có.

Bài học này xây dựng cách kiểm tra shortcut learning và thiên lệch từ một phương thức bằng các baseline đơn phương thức, ablation, hoán đổi/can thiệp modality, split theo nguồn dữ liệu và đánh giá độ bền vững. Cần phân biệt bằng chứng mô hình đang dựa vào tín hiệu nào với kết luận nhân quả về lý do dự đoán; các phép thử thực nghiệm phải được thiết kế theo quan hệ dữ liệu của từng bài toán.

Bài học thuộc chương **Học đa phương thức** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích shortcut learning, spurious correlation và modality dominance.
2. Phân biệt modality dominance có ích với sự phụ thuộc mong manh vào một modality.
3. Thiết kế unimodal baselines và multimodal baseline công bằng.
4. Dùng modality ablation, permutation, swap và counterfactual tests đúng cách.
5. Xây dựng split kiểm tra domain shift, source leakage và shortcut cues.
6. Phân tích modality reliance theo mẫu, lớp, nhóm và điều kiện dữ liệu.
7. Kiểm tra ảnh hưởng của missing modality, corruption và modality dropout.
8. Dùng gating, late fusion hoặc modality-specific adapters khi cần.
9. Cài đặt multimodal fusion và các diagnostic cơ bản bằng PyTorch.
10. Báo cáo kết quả theo task, modality, subgroup và độ bất định.

## 1. Các khái niệm cần phân biệt

### 1.1. Multimodal representation

Giả sử một mẫu có \(M\) modality:

\[
x=(x^{(1)},x^{(2)},\ldots,x^{(M)}).
\]

Mỗi encoder ánh xạ modality tương ứng thành biểu diễn:

\[
z^{(m)}=f_{\theta_m}^{(m)}(x^{(m)}).
\]

Fusion module kết hợp các biểu diễn:

\[
z_{\mathrm{fused}}=
g_\phi(z^{(1)},z^{(2)},\ldots,z^{(M)}),
\]

sau đó task head dự đoán:

\[
\hat y=h_\psi(z_{\mathrm{fused}}).
\]

Fusion có thể là early fusion, intermediate fusion, late fusion, cross-attention hoặc gating. Kiến trúc fusion ảnh hưởng cách thông tin các modality tương tác, nhưng bản thân fusion phức tạp không bảo đảm mô hình học được quan hệ liên phương thức đúng.

### 1.2. Shortcut learning

Shortcut learning xảy ra khi mô hình dùng một tín hiệu dự đoán dễ trong tập huấn luyện nhưng không phải quy luật mục tiêu mà hệ thống cần dựa vào khi triển khai.

Ví dụ:
- Ảnh động vật có watermark của nguồn dữ liệu tương ứng với nhãn loài.
- Bản ghi âm có tiếng quạt đặc trưng của một lớp máy.
- Văn bản chứa template hoặc từ khóa chỉ xuất hiện trong một nhãn.
- Video có logo hoặc cảnh nền tương quan với hành động.
- Dữ liệu cảm biến có device ID tương quan với nhãn lỗi.
- Cặp ảnh-văn bản được ghép từ một website, nên mô hình nhận diện phong cách website thay vì nội dung.

Shortcut có thể nằm trong một modality, trong metadata, trong quy trình thu thập hoặc trong cách ghép cặp giữa các modality.

### 1.3. Spurious correlation

Spurious correlation là tương quan thống kê không ổn định hoặc không mang quan hệ mục tiêu cần tổng quát hóa. Nó có thể rất mạnh trong train/validation nhưng biến mất hoặc đảo chiều trong môi trường triển khai.

Một tương quan không phải lúc nào cũng “giả” trong mọi bối cảnh. Ví dụ âm thanh còi báo động có thể là tín hiệu hợp lệ để phát hiện sự kiện khẩn cấp. Cần định nghĩa mục tiêu, điều kiện triển khai và quan hệ nào được phép sử dụng trước khi gọi một feature là shortcut.

### 1.4. Modality dominance

Modality dominance là tình trạng một modality đóng góp phần lớn vào dự đoán hoặc gradient cập nhật, trong khi các modality còn lại đóng góp ít.

Có thể xuất hiện khi:
- Một modality có tín hiệu nhãn mạnh hơn.
- Một encoder pretrained tốt hơn nhiều encoder khác.
- Feature scale hoặc gradient norm giữa các nhánh không cân bằng.
- Một modality có ít missingness/noise hơn.
- Dataset chứa shortcut dễ đọc trong một modality.
- Fusion/gating học cách bỏ qua nhánh yếu.

Dominance có thể là hợp lý nếu deployment thật sự chỉ cần modality đó. Nó trở thành vấn đề nếu yêu cầu của hệ thống là khai thác nhiều modality, chịu được modality shift hoặc duy trì chất lượng khi một nguồn bị thiếu.

## 2. Ví dụ shortcut và thiên lệch theo modality

| Modality | Shortcut có thể học | Tín hiệu mục tiêu cần kiểm tra |
|---|---|---|
| Ảnh | Watermark, viền ảnh, nền, thiết bị chụp, chữ trên ảnh | Hình dạng, cấu trúc và vùng nội dung liên quan |
| Văn bản | Từ khóa, template, tên nguồn, độ dài câu, ID | Ngữ nghĩa và quan hệ nội dung |
| Âm thanh | Microphone, codec, tiếng nền, speaker, mức âm lượng | Sự kiện âm học hoặc nội dung lời nói |
| Video | Logo, cảnh nền, camera, phụ đề, vị trí vật thể | Chuyển động và tương tác theo thời gian |
| Chuỗi thời gian | Sensor ID, missingness pattern, lịch thu thập | Động lực học và quan hệ thời gian |
| Đồ thị | Node ID, degree, source graph, edge artifacts | Cấu trúc/quan hệ có ý nghĩa của bài toán |
| Cross-modal | Quy tắc ghép cặp, thứ tự file, nguồn website | Mối liên hệ thực giữa các modality |

### 2.1. Ví dụ ảnh và văn bản

Một dataset phân loại ảnh có caption được thu thập từ nhiều website. Ảnh của lớp A thường đến từ website X, còn lớp B từ website Y. Caption của website X có một template riêng. Mô hình fusion có thể đạt accuracy cao nhờ nhận diện template caption hoặc phong cách ảnh, dù không hiểu nội dung ảnh.

Nếu triển khai trên website mới, template thay đổi và accuracy giảm. Đây là shortcut do nguồn thu thập, có thể nằm ở text, image hoặc cả hai.

### 2.2. Ví dụ video và âm thanh

Trong tập dữ liệu hành động, một số lớp thường đi kèm nhạc nền đặc trưng. Audio-only model có thể dự đoán lớp từ nhạc; video branch ít được dùng. Khi âm thanh bị mute hoặc nhạc nền thay đổi, kết quả giảm dù chuyển động trong video vẫn thể hiện hành động.

Cần kiểm tra liệu âm thanh là bằng chứng mục tiêu hay chỉ là dấu hiệu đi kèm do dataset construction.

### 2.3. Ví dụ ảnh y tế và metadata văn bản

Mô hình kết hợp ảnh X-quang với ghi chú lâm sàng. Một bệnh viện dùng một loại marker hoặc template ghi chú cho một nhóm bệnh. Mô hình có thể dựa vào marker/template. Nếu dữ liệu từ bệnh viện khác không có những dấu hiệu này, hiệu năng có thể suy giảm.

Với dữ liệu nhạy cảm, việc đánh giá phải tuân thủ quyền truy cập và quy trình bảo vệ dữ liệu của tổ chức; không đưa thông tin định danh vào báo cáo mẫu.

## 3. Thiết lập giả thuyết trước khi kiểm tra

Trước khi chạy ablation, hãy viết rõ giả thuyết:

- Modality nào được kỳ vọng cung cấp tín hiệu nào?
- Shortcut tiềm năng là gì?
- Trong triển khai, modality nào có thể bị nhiễu, thiếu hoặc thay đổi?
- Mối quan hệ nào giữa modalities cần được bảo toàn?
- Split nào có thể kiểm tra giả thuyết?
- Metric nào sẽ cho thấy sự phụ thuộc mong manh?

Ví dụ:

| Giả thuyết | Phép thử | Kết quả cần quan sát |
|---|---|---|
| Text branch dựa vào template nguồn | Thay template nhưng giữ nội dung | Performance không nên giảm mạnh |
| Audio branch dựa vào microphone | Test trên thiết bị khác | Độ giảm theo device |
| Image branch dựa vào watermark | Che/xóa watermark trong controlled test | Mức thay đổi prediction |
| Fusion bỏ qua ảnh | So full model với text-only | Chênh lệch rất nhỏ có thể là dấu hiệu |
| Cặp image-text bị ghép sai theo source ID | Shuffle text giữa mẫu cùng split | Kiểm tra mức phụ thuộc vào nội dung ghép |

Một phép thử chỉ có ý nghĩa khi can thiệp không vô tình phá hủy tín hiệu mục tiêu. Ví dụ xóa toàn bộ âm thanh có thể làm mất cả lời nói lẫn tiếng nền; nếu nhãn phụ thuộc lời nói thì kết quả giảm không chứng minh mô hình dùng shortcut.

## 4. Baseline đơn phương thức và đa phương thức

Đây là bước nền tảng để biết mỗi modality tự nó mang bao nhiêu thông tin.

### 4.1. Unimodal baselines

Huấn luyện riêng:
- Image-only.
- Text-only.
- Audio-only.
- Video-only hoặc temporal-only.
- Các modality khác phù hợp dữ liệu.

Mỗi baseline dùng cùng target split, label definitions và evaluation protocol. Không so sánh một unimodal model được tuning kỹ với multimodal model chưa được tuning, hoặc ngược lại.

### 4.2. Multimodal baseline

Huấn luyện mô hình sử dụng tất cả modalities. Ghi rõ:
- Encoder/checkpoint của mỗi modality.
- Fusion architecture.
- Feature normalization.
- Loss và sampling.
- Missing modality handling.
- Training budget và parameter count.

Nếu multimodal model không vượt được modality mạnh nhất, cần điều tra fusion, optimization, data alignment và modality dominance. Nhưng điều đó chưa đủ để kết luận shortcut; có thể modality yếu chỉ bổ sung ít thông tin cho task.

### 4.3. Bảng kết quả cơ bản

| Model | Input | Primary metric | Latency | Ghi chú |
|---|---|---:|---:|---|
| Image-only | Image | ... | ... | Baseline modality |
| Text-only | Text | ... | ... | Baseline modality |
| Audio-only | Audio | ... | ... | Baseline modality |
| Multimodal | Image + Text + Audio | ... | ... | Full fusion |
| Multimodal ablated | Bỏ một modality | ... | ... | Reliance test |

Các dấu ba chấm phải được thay bằng số đo thực nghiệm. Bảng này nên được mở rộng theo class/domain và nhiều seeds.

## 5. Modality ablation: bỏ một modality

Ablation đo mức thay đổi khi một modality không được cung cấp.

Gọi \(Q_{\mathrm{full}}\) là quality score của full model và \(Q_{-m}\) là score khi bỏ modality \(m\):

\[
\Delta_m^{\mathrm{ablation}}
=
Q_{\mathrm{full}}-Q_{-m}.
\]

Nếu giá trị dương lớn, modality \(m\) có đóng góp đáng kể trong điều kiện ablation đó. Nếu gần 0, mô hình có thể ít phụ thuộc modality đó, hoặc các modality khác bù được thông tin.

### 5.1. Cách bỏ modality

Một số cách:
- Không đưa modality vào fusion và dùng mask hợp lệ.
- Dùng learned missing-modality token/embedding.
- Thay feature bằng vector zero sau normalization nếu kiến trúc đã được huấn luyện với quy ước đó.
- Dùng null input đã được định nghĩa trong training.

Không tùy tiện thay ảnh bằng ảnh đen hoặc text bằng chuỗi rỗng nếu model chưa được huấn luyện với các dạng input đó. Sự khác biệt có thể là out-of-distribution artifact thay vì phép thử reliance hợp lệ.

### 5.2. Cách diễn giải

- Bỏ text làm score giảm mạnh: mô hình phụ thuộc text trong test setup.
- Bỏ image gần như không đổi: image branch có thể ít đóng góp.
- Bỏ audio làm score tăng: audio branch có thể chứa nhiễu, shortcut hoặc làm fusion khó tối ưu.
- Bỏ một modality chỉ gây hại ở một subgroup: reliance có tính cục bộ.

Ablation không phân biệt được tín hiệu hợp lệ với shortcut. Cần kết hợp counterfactual và domain-shift tests.

## 6. Modality permutation và swap tests

Permutation/shuffle test phá quan hệ giữa một modality và nhãn hoặc giữa các modalities, trong khi giữ một phần phân phối đầu vào.

### 6.1. Shuffle một modality giữa các mẫu

Ví dụ giữ ảnh và tráo caption giữa các mẫu trong cùng batch. Nếu output gần như không đổi, mô hình có thể không sử dụng alignment giữa ảnh và caption. Nếu score giảm mạnh, mô hình sử dụng thông tin text hoặc quan hệ ghép cặp.

Tuy nhiên, shuffle có thể tạo cặp image-text vô nghĩa và out-of-distribution. Vì vậy, kết quả cho biết mô hình nhạy với can thiệp đó, không tự chứng minh nó đang dùng shortcut.

### 6.2. Swap có kiểm soát

Có thể swap modality giữa các mẫu:
- Cùng class nhưng khác source/site.
- Cùng source nhưng khác class.
- Cùng semantic content nhưng khác background/style.
- Cùng identity nhưng khác recording/device.

Mục tiêu là tách nội dung mục tiêu khỏi yếu tố nguồn. Chỉ dùng cặp swap khi quan hệ nhãn và tính hợp lệ của mẫu được xác định rõ.

### 6.3. Label-preserving interventions

Một counterfactual tốt cố gắng thay đổi shortcut mà giữ nguyên yếu tố quyết định nhãn. Ví dụ:
- Xóa watermark nhưng giữ nguyên vật thể.
- Thay nền ảnh bằng nền trung tính khi nhãn không phụ thuộc nền.
- Thay template văn bản nhưng giữ nội dung ngữ nghĩa.
- Thay noise profile/microphone response nhưng giữ sự kiện âm thanh.
- Thay metadata source ID nhưng giữ chuỗi đo.

Không phải mọi biến đổi đều label-preserving. Cần kiểm tra bằng domain expert, annotation hoặc task-specific validation.

## 7. Counterfactual và stress tests

### 7.1. Counterfactual pair

Tạo cặp \(x\) và \(x'\) sao cho:
- Nội dung mục tiêu được giữ.
- Shortcut candidate được thay đổi.
- Nhãn kỳ vọng không đổi.

Đo prediction consistency:

\[
C_{\mathrm{cf}}
=
\frac{1}{N}
\sum_{i=1}^{N}
\mathbb{1}
[
\hat y(x_i)=\hat y(x'_i)
].
\]

Với regression, có thể đo absolute prediction difference. Với xác suất, đo divergence như KL hoặc Jensen-Shannon giữa hai output distributions.

Consistency cao là tín hiệu tốt nếu intervention thực sự giữ nhãn; consistency cao không đảm bảo dự đoán đúng. Cần báo cả accuracy/performance trên counterfactual set.

### 7.2. Counterfactual sensitivity

Có thể đo:

\[
S_{\mathrm{cf}}
=
\frac{1}{N}
\sum_i
d\bigl(
p_\theta(y\mid x_i),
p_\theta(y\mid x'_i)
\bigr).
\]

Giá trị lớn cho biết dự đoán nhạy với intervention. Chọn distance \(d\) phù hợp, ví dụ total variation, KL có smoothing hoặc L1 trên probability vector. Với hard labels, chỉ đo tỷ lệ flip có thể bỏ qua thay đổi confidence.

### 7.3. Stress test theo modality

Ví dụ:
- Image: blur, occlusion, crop, background replacement, watermark removal.
- Text: paraphrase, template rewrite, spelling variation, remove source identifiers.
- Audio: noise, codec, volume, microphone response, silence segments.
- Video: frame drop, temporal shuffle, background changes.
- Time series: missing segments, sampling jitter, sensor calibration shift.
- Graph: node relabeling, edge perturbation hợp lệ, subgraph shift.

Mỗi stress test cần xác định mức biến đổi và nhãn có được bảo toàn không. Không so model dưới perturbation phá hủy input với model trên input sạch rồi gọi chênh lệch là shortcut.

## 8. Dataset split để phát hiện shortcut và leakage

Random split thường giữ cùng nguồn thu thập, template, thiết bị hoặc entity trong cả train và test. Khi đó mô hình có thể tận dụng shortcut nhưng vẫn đạt điểm cao.

### 8.1. Group split theo nguồn

Chia theo:
- Website/source organization.
- Camera, microphone hoặc device.
- Hospital/site/lab.
- Speaker/identity.
- Product family hoặc scene.
- Recording session/video.
- Graph/entity group.

Nếu deployment cần generalize sang source mới, hold out toàn bộ source groups khỏi training.

### 8.2. Temporal split

Với dữ liệu có drift, train trên thời gian trước và test trên thời gian sau. Không random split các đoạn liền kề của cùng một recording hoặc sequence nếu chúng tạo leakage.

### 8.3. Cross-domain evaluation

Có thể đánh giá:
- In-domain test.
- Held-out source test.
- Held-out device/site test.
- Temporal OOD test.
- Subgroup test.

Báo từng split riêng. Không gộp OOD và in-domain thành một số duy nhất nếu tỷ lệ từng nhóm thay đổi.

### 8.4. Alignment và duplicate checks

Multimodal datasets cần kiểm tra:
- Timestamp alignment giữa audio/video.
- Entity IDs giữa image/text.
- Duplicate/near-duplicate assets.
- Pairing manifest.
- Metadata leakage.
- Cách xử lý missing modalities.

Một file pairing sai có thể tạo shortcut hoặc label noise. Cần lưu manifest và kiểm tra sample pairs trước khi training.

## 9. Đo modality reliance và dominance

Không có một metric đơn lẻ mô tả đầy đủ reliance. Nên kết hợp ablation, feature/gradient statistics và counterfactual tests.

### 9.1. Ablation contribution

Với mỗi modality \(m\), báo:
- Full-model score.
- Score khi bỏ \(m\).
- Chênh lệch absolute và relative.
- Chênh lệch theo class/domain.
- Confidence interval.

Nếu modality m mạnh hơn các modality khác, hãy kiểm tra xem nó có chứa shortcut candidate hoặc có thật sự là nguồn tín hiệu chính trong deployment.

### 9.2. Gating weights

Với gated fusion:

\[
z_{\mathrm{fused}}
=
\sum_{m=1}^{M}a_m z^{(m)},
\qquad
\sum_m a_m=1,\quad a_m\ge0.
\]

Gate weights \(a_m\) có thể cho thấy model đang ưu tiên nhánh nào. Nhưng gate weight không phải thước đo đầy đủ về causal contribution:
- Feature norms có thể khác nhau.
- Các nhánh có thể mã hóa thông tin trùng lặp.
- Head có thể khuếch đại nhánh có gate nhỏ.
- Gate thay đổi theo mẫu.

Nên thống kê gate theo sample, class, source và corruption level; kết hợp với ablation/counterfactual.

### 9.3. Feature norm và gradient norm

Theo dõi:
- Feature norm của từng modality.
- Gradient norm trên mỗi encoder.
- Số lần optimizer update có gradient hợp lệ cho từng nhánh.
- Tỷ lệ missing modality.
- Loss contribution theo task/modality.

Gradient norm lớn có thể chỉ phản ánh scale hoặc architecture. Chuẩn hóa loss và feature trước khi diễn giải.

### 9.4. Conditional contribution

Một modality có thể chỉ hữu ích khi kết hợp với modality khác. Ví dụ âm thanh có ít thông tin độc lập nhưng giúp phân biệt hai hành động khi xem video. Unimodal score thấp không có nghĩa modality đó vô dụng.

Có thể đo interaction bằng so sánh:
- \(Q(A)\), \(Q(B)\), \(Q(A,B)\).
- Gain của B khi đã có A: \(Q(A,B)-Q(A)\).
- Gain của A khi đã có B: \(Q(A,B)-Q(B)\).

Các giá trị phụ thuộc dataset và model; chúng mô tả contribution trong protocol cụ thể, không phải quan hệ nhân quả phổ quát.

## 10. Modality dropout và robustness khi thiếu modality

Modality dropout ngẫu nhiên bỏ một hoặc nhiều nhánh trong training để model học cách sử dụng các tổ hợp modality khác nhau.

### 10.1. Mục tiêu

- Giảm phụ thuộc tuyệt đối vào một nhánh.
- Tăng robustness khi sensor hoặc input bị thiếu.
- Khuyến khích các nhánh còn lại học biểu diễn hữu ích.
- Mô phỏng điều kiện triển khai có missing data.

### 10.2. Cách áp dụng

Có thể:
- Drop toàn bộ modality với xác suất định trước.
- Drop theo modality-specific probabilities.
- Drop theo nhóm modality.
- Dùng missing-modality token và mask.
- Kết hợp với modality corruption augmentation.

Không nên drop tất cả modalities cùng lúc nếu không có fallback; cũng không nên dùng dropout quá mạnh khiến model không học được cross-modal interaction cần thiết.

### 10.3. Đánh giá robustness

Đo quality theo các cấu hình:
- Full modalities.
- Mỗi modality bị thiếu riêng.
- Các cặp modality bị thiếu.
- Corruption nhẹ/vừa/nặng.
- Domain shift trên từng modality.

Báo cả clean performance và missing/corrupted performance. Modality dropout có thể cải thiện robustness nhưng làm giảm clean accuracy; đây là trade-off cần định lượng.

## 11. Fusion architecture và biện pháp giảm dominance

### 11.1. Early fusion

Ghép raw inputs hoặc low-level features sớm. Ưu điểm là có thể học tương tác chi tiết; nhược điểm là alignment, scale và missing modality phức tạp.

### 11.2. Late fusion

Mỗi modality có encoder/head riêng, sau đó kết hợp logits hoặc scores. Dễ ablate và diễn giải contribution hơn; tuy nhiên, có thể bỏ lỡ tương tác feature-level.

### 11.3. Cross-attention

Một modality query thông tin từ modality khác. Cần kiểm tra attention maps cùng counterfactual/ablation; attention weight cao không tự chứng minh mô hình dựa vào thông tin có ý nghĩa.

### 11.4. Gated fusion

Gate học trọng số modality theo sample hoặc context. Gating có thể giảm nhánh nhiễu, nhưng cũng có thể collapse về một nhánh. Theo dõi gate distribution và task performance khi nhánh được ưu tiên bị corruption.

### 11.5. Modality-specific normalization/adapters

Nếu modality có scale hoặc domain khác nhau:
- Normalize feature theo nhánh.
- Dùng projection layer riêng.
- Dùng adapter riêng cho domain/modality.
- Cân bằng gradient hoặc learning rate.
- Dùng shared-private representation nếu cần.

Các biện pháp này không thay thế việc kiểm tra shortcut trong dữ liệu.

## 12. PyTorch: mô hình fusion có mask modality

Ví dụ dưới đây minh họa image/text fusion. Mỗi encoder trả feature vector; image_present và text_present là mask bool shape [B]. Model thay feature của modality bị thiếu bằng vector zero sau projection, đồng thời đưa mask vào fusion để model phân biệt “feature bằng zero” với “modality không có”.

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F

class ImageTextFusion(nn.Module):
    def __init__(self, image_encoder, text_encoder,
                 image_dim, text_dim, hidden_dim, num_classes):
        super().__init__()
        self.image_encoder = image_encoder
        self.text_encoder = text_encoder

        self.image_proj = nn.Linear(image_dim, hidden_dim)
        self.text_proj = nn.Linear(text_dim, hidden_dim)

        self.fusion = nn.Sequential(
            nn.Linear(hidden_dim * 2 + 2, hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.2),
        )
        self.classifier = nn.Linear(hidden_dim, num_classes)

    def forward(self, image, token_ids, attention_mask,
                image_present, text_present):
        image_features = self.image_encoder(image)
        text_features = self.text_encoder(
            input_ids=token_ids,
            attention_mask=attention_mask,
        )

        if hasattr(text_features, "pooler_output"):
            text_features = text_features.pooler_output
        elif hasattr(text_features, "last_hidden_state"):
            text_features = text_features.last_hidden_state[:, 0]

        image_features = self.image_proj(image_features)
        text_features = self.text_proj(text_features)

        image_mask = image_present.to(image_features.dtype).unsqueeze(-1)
        text_mask = text_present.to(text_features.dtype).unsqueeze(-1)

        image_features = image_features * image_mask
        text_features = text_features * text_mask

        fused_input = torch.cat(
            [image_features, text_features, image_mask, text_mask],
            dim=-1,
        )
        fused = self.fusion(fused_input)
        return self.classifier(fused)
~~~

Đây là skeleton minh họa; encoder cụ thể có thể trả output khác nhau. Cần kiểm tra pooling, normalization, input shape, padding và device theo model thực tế. Khi modality bị thiếu, dataloader vẫn phải cung cấp placeholder có shape hợp lệ và mask chính xác.

### 12.1. Modality dropout trong training

~~~python
def sample_modality_masks(batch_size, device,
                          image_drop_prob=0.15,
                          text_drop_prob=0.15):
    image_present = (
        torch.rand(batch_size, device=device) >= image_drop_prob
    )
    text_present = (
        torch.rand(batch_size, device=device) >= text_drop_prob
    )

    # Bảo đảm mỗi mẫu còn ít nhất một modality.
    both_missing = ~(image_present | text_present)
    image_present[both_missing] = True

    return image_present, text_present
~~~

Xác suất dropout cần phù hợp missingness thực tế. Nếu chỉ dùng hai modality, quy tắc giữ ít nhất một nhánh giúp tránh mẫu không có thông tin đầu vào. Với nhiều modality, có thể áp dụng mask sampling bảo đảm ít nhất một nhánh còn hiện diện.

## 13. PyTorch: modality ablation và permutation diagnostics

Các hàm sau minh họa cách so sánh output khi thay đổi một nhánh. Chúng không tự tạo ra counterfactual hợp lệ; người xây dataset phải bảo đảm các biến đổi giữ đúng semantics cần đánh giá.

~~~python
@torch.no_grad()
def evaluate_with_masks(model, batch, device):
    model.eval()

    image = batch["image"].to(device)
    token_ids = batch["token_ids"].to(device)
    attention_mask = batch["attention_mask"].to(device)
    batch_size = image.size(0)

    all_present = torch.ones(batch_size, dtype=torch.bool, device=device)
    none_present = torch.zeros(batch_size, dtype=torch.bool, device=device)

    full_logits = model(
        image, token_ids, attention_mask,
        all_present, all_present,
    )

    image_only_logits = model(
        image, token_ids, attention_mask,
        all_present, none_present,
    )

    text_only_logits = model(
        image, token_ids, attention_mask,
        none_present, all_present,
    )

    return {
        "full": full_logits,
        "image_only": image_only_logits,
        "text_only": text_only_logits,
    }
~~~

Để tính metric, dùng cùng labels và cùng evaluation examples cho cả ba cấu hình. Nếu model chưa được huấn luyện với missing-modality masks, image-only/text-only forward có thể là OOD; khi đó nên huấn luyện/validation theo missingness protocol hoặc dùng các unimodal models riêng làm baseline.

### 13.1. Shuffle modality giữa các mẫu

~~~python
@torch.no_grad()
def shuffle_text_within_batch(token_ids, attention_mask):
    permutation = torch.randperm(
        token_ids.size(0),
        device=token_ids.device,
    )
    return (
        token_ids[permutation],
        attention_mask[permutation],
        permutation,
    )
~~~

Sau khi shuffle, giữ image và labels ban đầu, thay text bằng text của mẫu khác. Đây là diagnostic về độ nhạy với cross-modal pairing. Nó có thể tạo cặp không hợp lệ; hãy diễn giải như stress test và bổ sung controlled swaps theo class/source khi cần.

## 14. Phân tích modality reliance theo mẫu

Average performance có thể che giấu trường hợp model chỉ dựa vào một modality trên một subgroup.

### 14.1. Reliance profile

Với mỗi sample, đo prediction confidence hoặc score khi:
- Có đủ modalities.
- Bỏ modality A.
- Bỏ modality B.
- Thay modality bằng counterfactual.
- Corrupt một modality ở mức xác định.

Có thể định nghĩa score drop theo mẫu:

\[
r_i^{(m)}
=
Q_i^{\mathrm{full}}-Q_i^{(-m)}
\]

nhưng với một mẫu đơn lẻ, \(Q_i\) thường là correctness hoặc một loss, không phải aggregate metric. Nên chọn quy ước rõ:
- Correctness drop: \(1[\hat y_{\mathrm{full}}=y]-1[\hat y_{-m}=y]\).
- Loss increase: \(\ell_{-m}-\ell_{\mathrm{full}}\).
- Probability change: distance giữa output distributions.

### 14.2. Phân tích theo subgroup

Báo reliance theo:
- Class và rare labels.
- Site/device/source.
- Quality level của từng modality.
- Missingness pattern.
- Language/speaker/recording condition.
- Time period hoặc environment.

Một modality có thể là nguồn chính xác ở nhóm này nhưng shortcut ở nhóm khác. Không nên gán một nhãn “dominant modality” cho toàn mô hình nếu reliance thay đổi theo sample.

### 14.3. Confidence và calibration

Khi modality chi phối bị thay đổi, model có thể vẫn tự tin dù dự đoán sai. Theo dõi:
- Expected Calibration Error (ECE).
- Brier score.
- Negative log-likelihood.
- Confidence distribution trên clean và OOD splits.
- Error detection/abstention behavior nếu có.

Calibration cũng phụ thuộc class balance và protocol; không dùng một con số duy nhất để kết luận robustness.

## 15. Phân biệt shortcut với modality hữu ích

Một modality dự đoán tốt không tự động là shortcut. Để phân biệt, cần xem:
1. Tín hiệu modality đó có thuộc định nghĩa task không?
2. Nó có sẵn và ổn định trong deployment không?
3. Nếu thay đổi tín hiệu đó nhưng giữ target semantics, prediction có thay đổi bất hợp lý không?
4. Model có duy trì chất lượng trên held-out source/device/domain không?
5. Các modality khác có bổ sung thông tin ngoài nhánh mạnh nhất không?

Ví dụ, âm thanh tiếng còi là bằng chứng hợp lệ trong bài toán phát hiện còi báo động. Nhưng microphone ID chỉ tương quan với nhãn do một thiết bị được dùng cho một lớp có thể là shortcut.

Nếu modality A một mình đạt gần bằng full model, điều đó có thể cho thấy A chứa hầu hết thông tin cần thiết. Nếu A-only vẫn mạnh trên OOD, counterfactual và source-heldout tests, dominance có thể hợp lý. Nếu A-only sụp đổ khi template/device thay đổi, có dấu hiệu phụ thuộc shortcut.

## 16. Thiết kế benchmark kiểm tra shortcut

Một benchmark nên có nhiều trục:

| Split/test | Mục tiêu | Ví dụ |
|---|---|---|
| In-domain IID | Baseline trên cùng phân phối | Random/group-aware holdout |
| Source-heldout | Kiểm tra phụ thuộc nguồn | Hold out website, hospital, device |
| Temporal OOD | Kiểm tra drift | Train trước, test sau |
| Modality ablation | Đo reliance | Image-only, text-only, bỏ audio |
| Modality corruption | Độ bền trước nhiễu | Blur, noise, codec shift |
| Pairing shuffle | Kiểm tra alignment | Swap caption/audio giữa mẫu |
| Counterfactual | Thay shortcut, giữ nhãn | Remove watermark, rewrite template |
| Missing modality | Robustness khi thiếu input | Drop image hoặc audio |
| Subgroup | Suy giảm cục bộ | Rare class, site, speaker |

### 16.1. Giữ nguyên các yếu tố khác

Khi so sánh full với ablated model:
- Dùng cùng test examples.
- Dùng cùng checkpoint nếu phép thử là inference-time ablation.
- Nếu huấn luyện lại model unimodal, giữ split và tuning budget hợp lý.
- Cố định preprocessing, labels và metric.
- Báo số lượng mẫu còn hợp lệ sau từng filter.

### 16.2. Tránh leakage trong counterfactual generation

Nếu dùng generative model để xóa watermark hoặc thay background, cần kiểm tra:
- Tool không thêm artifact liên quan đến label.
- Transform không được chọn theo nhãn test.
- Cùng pipeline áp dụng cho mọi class.
- Có sample audit hoặc human verification.
- Dữ liệu biến đổi không rò rỉ giữa train/test.

### 16.3. Báo cáo nhiều seeds

Multimodal training có thể nhạy với initialization, task sampling, batch alignment và pretrained encoders. Báo mean/std hoặc confidence interval qua nhiều seeds khi ngân sách cho phép. Không chọn seed tốt nhất sau khi xem test.

## 17. Quy trình thực nghiệm đề xuất

1. **Định nghĩa task:** ghi rõ nhãn, modality bắt buộc và tín hiệu nào được phép sử dụng.
2. **Kiểm tra dataset:** alignment, duplicate, source IDs, metadata và missingness.
3. **Viết shortcut hypotheses:** liệt kê watermark, template, device, background hoặc pairing artifacts.
4. **Tạo split:** IID, source-heldout, temporal/domain OOD và subgroup.
5. **Huấn luyện unimodal baselines:** một baseline cho từng modality.
6. **Huấn luyện multimodal baseline:** ghi rõ encoders, fusion và training budget.
7. **Tính modality ablation:** full, bỏ từng nhánh và các tổ hợp cần thiết.
8. **Chạy permutation/swap tests:** bắt đầu với shuffle đơn giản, sau đó controlled swaps.
9. **Tạo counterfactuals:** chỉ dùng can thiệp giữ nhãn theo task.
10. **Đo robustness:** corruption, missing modality và domain shift.
11. **Phân tích reliance:** theo sample, class, source và quality level.
12. **Thử biện pháp giảm dominance:** modality dropout, gating, adapters hoặc loss balancing.
13. **Chọn trên validation:** khóa test trước khi điều chỉnh hyperparameters.
14. **Báo uncertainty:** nhiều seeds, support và confidence intervals.
15. **Lưu protocol:** split manifests, pairing IDs, transforms, checkpoint và metric code.

## 18. Những biện pháp khắc phục và trade-off

### 18.1. Làm sạch dữ liệu và sửa shortcut source

Ưu tiên xử lý nguồn shortcut:
- Loại metadata vô tình mã hóa nhãn.
- Cân bằng source/device giữa classes nếu phù hợp.
- Sửa pairing/alignment sai.
- Chuẩn hóa template hoặc thiết bị theo cách không xóa tín hiệu mục tiêu.
- Bổ sung dữ liệu từ nguồn mới.

Data curation thường hiệu quả hơn việc chỉ thêm một loss regularizer khi shortcut bắt nguồn từ thiết kế dataset.

### 18.2. Modality dropout

Dùng trong training để giảm phụ thuộc tuyệt đối vào một modality. Cần kiểm tra clean performance, missing-modality performance và cross-modal task performance.

### 18.3. Balanced sampling và modality-specific augmentation

Nếu một modality có nhiều dữ liệu hoặc chất lượng tốt hơn, sampling và augmentation có thể giúp nhánh khác học đủ. Ví dụ:
- Cân bằng nguồn và class.
- Tăng cường modality yếu.
- Augment từng modality độc lập khi label-preserving.
- Giữ alignment khi áp dụng transform.

### 18.4. Gating và expert routing

Gating cho phép model chọn modality theo sample; expert routing cho phép biểu diễn chuyên biệt. Nhưng gate có thể collapse. Theo dõi gate distribution, expert utilization và robustness khi modality được chọn nhiều nhất bị corrupt.

### 18.5. Auxiliary unimodal losses

Thêm loss riêng cho từng nhánh để đảm bảo mỗi encoder giữ được thông tin task hữu ích:

\[
L_{\mathrm{total}}
=
L_{\mathrm{fusion}}
+
\sum_m \lambda_m L_{\mathrm{uni}}^{(m)}.
\]

Loss phụ có thể giúp nhánh yếu học representation, nhưng nếu quá lớn có thể làm model tối ưu các task unimodal và giảm lợi ích cross-modal. Chọn weights bằng validation và báo ablation.

### 18.6. Contrastive alignment

Contrastive objectives có thể giúp align representations của các modality khi chúng mô tả cùng một nội dung. Tuy nhiên, nếu positive pairs chứa shortcut từ nguồn chung hoặc negative pairs có semantic overlap, alignment có thể củng cố bias. Cần audit pairing và hard negatives.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ báo multimodal accuracy | Không biết nhánh nào đóng góp | Báo unimodal và modality ablation |
| Coi modality dominance luôn là lỗi | Bỏ qua modality thật sự giàu thông tin | Kiểm tra deployment assumptions và OOD |
| Shuffle modality rồi kết luận nhân quả | Shuffle tạo cặp OOD không hợp lệ | Dùng controlled swap và label-preserving counterfactual |
| Xóa modality bằng zero mà model chưa thấy khi train | Đo artifact của zero input | Dùng mask/null token và missingness training |
| Chỉ random split | Shortcut theo source/device lọt vào test | Group/source/time split |
| Không kiểm tra pairing manifest | Alignment lỗi tạo shortcut hoặc noise | Audit IDs, timestamps và duplicates |
| Chỉ xem gate weights | Nhầm attention/gate với causal importance | Kết hợp ablation, counterfactual và OOD |
| Chỉ dùng unimodal scores | Bỏ lỡ synergy giữa modalities | Đo conditional contribution và pairwise fusion |
| Tăng modality dropout quá mạnh | Cross-modal learning suy giảm | Tune theo missingness deployment |
| Chỉ đánh giá average score | Che giấu subgroup failure | Báo per-class/domain metrics |
| Thay nhiều modality/augmentation cùng lúc | Không biết nguyên nhân cải thiện | Ablation có kiểm soát |
| Chọn counterfactual theo test labels | Test leakage và selection bias | Xác định transform trước, dùng validation |
| Chỉ đo accuracy khi OOD | Bỏ qua confidence sai | Thêm calibration và error analysis |
| Không báo latency/memory | Robustness cost không rõ | Báo compute và deployment trade-offs |

## 20. Bài tập tự luyện

**Bài 1 — Phân biệt khái niệm.** Một mô hình ảnh-văn bản đạt accuracy cao. Text-only đạt gần bằng full model, image-only thấp. Hãy nêu hai cách giải thích khác nhau và các phép thử cần làm trước khi kết luận text shortcut.

**Bài 2 — Modality ablation.** Full model đạt 0,91 accuracy; bỏ audio còn 0,90; bỏ video còn 0,72. Tính ablation drops và giải thích điều gì có thể suy ra, điều gì chưa thể kết luận.

**Bài 3 — Shortcut theo source.** Dataset có ảnh từ ba bệnh viện; mỗi bệnh viện có tỷ lệ nhãn khác nhau và marker riêng. Hãy thiết kế split và một counterfactual test để kiểm tra model có dựa vào marker hay không.

**Bài 4 — Shuffle test.** Khi tráo caption giữa các ảnh, accuracy giảm mạnh. Điều đó chứng minh điều gì? Vì sao chưa đủ để khẳng định mô hình học ngữ nghĩa ảnh-văn bản đúng?

**Bài 5 — Counterfactual consistency.** Một cặp ảnh gốc và ảnh đã xóa watermark có cùng nhãn. Định nghĩa consistency metric và nêu vì sao phải báo cả accuracy trên ảnh đã biến đổi.

**Bài 6 — Missing modality.** Một mô hình chỉ được train với đủ image và text. Khi inference bỏ text, accuracy giảm mạnh. Vì sao đây chưa chắc là shortcut? Đề xuất training/evaluation protocol cho missing modality.

**Bài 7 — Modality dropout.** Nêu lợi ích và hai rủi ro khi tăng xác suất modality dropout. Chọn các metric để đánh giá trade-off clean vs missing-modality performance.

**Bài 8 — Thiết kế benchmark.** Bạn xây hệ thống audio-video nhận diện hoạt động. Nhạc nền tương quan với nhãn trong train, còn deployment có audio từ microphone khác. Hãy đề xuất unimodal baselines, source/device splits, audio counterfactuals, modality ablations, modality dropout và báo cáo uncertainty.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Text có thể thật sự chứa thông tin quyết định; hoặc text chứa template/source shortcut. Kiểm tra text-only trên source-heldout, rewrite template giữ semantics, text permutation có kiểm soát và so performance theo source.
2. Bỏ audio drop \(0,01\); bỏ video drop \(0,19\). Video đóng góp lớn trong phép thử này, audio đóng góp ít theo aggregate metric. Chưa thể kết luận audio vô dụng hoặc video không dùng shortcut; cần OOD/counterfactual và subgroup tests.
3. Group split theo bệnh viện, ưu tiên hold out một site; cân bằng hoặc báo support theo site. Tạo controlled marker removal/replacement giữ vùng ảnh mục tiêu, audit ảnh biến đổi và đo prediction consistency cùng accuracy.
4. Chứng minh output nhạy với pairing giữa ảnh và caption trong phép shuffle đó. Shuffle có thể tạo cặp phi thực tế và chưa xác định mô hình dùng ngữ nghĩa hay metadata/style; cần controlled swaps và source-heldout tests.
5. \(C_{\mathrm{cf}}=\frac{1}{N}\sum_i 1[\hat y(x_i)=\hat y(x'_i)]\). Báo accuracy trên counterfactual để tránh model nhất quán nhưng luôn dự đoán sai.
6. Model chưa được train với missing-modality condition nên inference là distribution shift. Huấn luyện với modality masks/dropout, so full/missing/corrupted sets và báo clean cùng missing-modality performance.
7. Lợi ích là giảm reliance vào một nhánh và tăng robustness khi thiếu input. Rủi ro: giảm clean accuracy và làm yếu cross-modal interaction. Đo full-modality score, score từng missing pattern, OOD performance, calibration và latency.
8. Train image/video-only, audio-only và full audio-video baselines; group split theo recording/device/source và temporal holdout; thay nhạc nền hoặc noise profile bằng transform giữ hoạt động, audit label preservation; bỏ từng modality và shuffle audio-video có kiểm soát; train modality dropout; báo accuracy/macro-F1, per-class recall, calibration, clean/OOD scores, latency, nhiều seeds và CI.

</details>

## Ghi nhớ khi áp dụng

- Shortcut learning là dựa vào tín hiệu dễ nhưng không bền vững; modality dominance là một nhánh chi phối dự đoán. Hai hiện tượng có thể trùng nhau nhưng không đồng nghĩa.
- Luôn so unimodal baselines với multimodal model và báo contribution theo từng modality.
- Modality ablation đo reliance trong protocol cụ thể; nó không tự phân biệt tín hiệu hợp lệ với shortcut.
- Shuffle/swap có thể tạo cặp out-of-distribution; ưu tiên controlled swaps và counterfactuals giữ nhãn.
- Split theo source, device, site, entity hoặc thời gian để kiểm tra shortcut và leakage.
- Đánh giá clean, OOD, corruption và missing-modality conditions; báo theo class/domain/subgroup.
- Gate weights, attention và gradient norms là diagnostic, không phải bằng chứng causal độc lập.
- Modality dropout, auxiliary losses, gating và adapters có trade-off; đo cả clean quality và robustness.
- Kiểm tra alignment, duplicate và pairing manifest trước khi quy lỗi cho fusion architecture.
- Khóa test; chọn transforms, thresholds và training strategy bằng validation; lưu seeds, split và protocol để tái lập.
