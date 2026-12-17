# Đánh giá tác động của noise, corruption và domain shift

Một mô hình học sâu thường được đánh giá trên tập test có phân phối gần với dữ liệu huấn luyện. Nhưng khi triển khai, ảnh có thể mờ hoặc thiếu sáng, âm thanh có thể lẫn tiếng ồn, cảm biến có thể trôi, văn bản có thể đến từ nền tảng khác, và tỷ lệ lớp có thể thay đổi theo thời gian. Hiệu năng trên test sạch vì vậy chưa đủ để mô tả độ tin cậy của mô hình trong vận hành.

Ba khái niệm cần phân biệt là **noise**, **corruption** và **domain shift**. Noise có thể đến từ phép đo, quá trình sinh dữ liệu hoặc nhãn không chính xác. Corruption là một dạng biến đổi làm suy giảm hoặc thay đổi dữ liệu, thường được kiểm soát theo loại và mức độ nghiêm trọng. Domain shift là sự khác biệt giữa phân phối dữ liệu huấn luyện và phân phối triển khai; nó có thể liên quan đến đầu vào, tỷ lệ lớp hoặc chính quy tắc gán nhãn.

Đánh giá đúng cần đo mô hình trên dữ liệu sạch, các corruption có kiểm soát và các domain thực tế đại diện. Đồng thời cần theo dõi hiệu năng theo severity, class, nhóm dữ liệu và mức độ bất định; kiểm tra calibration và khả năng từ chối dự đoán; so sánh với baseline và báo cáo chi phí tính toán. Một con số accuracy trung bình có thể che mất việc mô hình thất bại hoàn toàn ở một loại corruption hoặc một nhóm người dùng.

Bài học thuộc chương **Độ tin cậy mô hình** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Đánh giá độ tin cậy bằng một ma trận điều kiện có thể tái lập: dữ liệu sạch, loại corruption, severity, domain, class và nhóm vận hành. Ghi rõ phép biến đổi nào giữ nhãn, phép biến đổi nào tạo OOD, và protocol có cho phép adaptation hay không.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt noise, corruption, distribution shift và domain shift.
2. Phân biệt input noise, label noise, measurement noise và annotation noise.
3. Giải thích covariate shift, label shift, class-conditional shift và concept shift.
4. Thiết kế corruption benchmark với nhiều loại và severity.
5. Đo clean performance, corrupted performance, robustness gap và robustness curve.
6. Đánh giá class-wise, subgroup-wise và worst-group performance.
7. Phân biệt corruption robustness với OOD detection.
8. Đo calibration, uncertainty và selective prediction dưới shift.
9. Thiết kế stress test cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
10. Dùng paired evaluation và confidence intervals để so sánh mô hình.
11. Xây dựng PyTorch evaluation harness cho nhiều corruption/severity.
12. Tránh leakage khi chọn corruption, threshold và checkpoint.
13. So sánh augmentation, robust training, domain adaptation và test-time adaptation.
14. Viết báo cáo độ tin cậy có giới hạn, rủi ro và khuyến nghị triển khai.

## 2. Noise, corruption và domain shift

### 2.1. Noise

Noise là biến thiên ngẫu nhiên hoặc sai số trong dữ liệu, phép đo hay nhãn. Ví dụ:

- Sensor noise trong ảnh hoặc tín hiệu;
- Background noise trong âm thanh;
- Nhiễu do lỗi truyền dữ liệu;
- Label noise do annotator gán nhầm;
- Measurement noise trong cảm biến vật lý.

Noise có thể là ngẫu nhiên, có cấu trúc, phụ thuộc tín hiệu hoặc phụ thuộc class. Không nên mặc định noise luôn là Gaussian hay độc lập với input.

### 2.2. Corruption

Corruption là một phép biến đổi làm dữ liệu suy giảm hoặc thay đổi theo một kiểu cụ thể. Ví dụ, ảnh bị blur, JPEG artifacts, thiếu sáng; âm thanh bị thêm noise hoặc reverberation; văn bản có lỗi chính tả hoặc ký tự bị thay; chuỗi thời gian có missing values hoặc spike.

Một corruption benchmark thường định nghĩa một tập transformation và các mức severity. Corruption nên được thiết kế để giữ nhãn nếu mục tiêu là kiểm tra robustness của cùng task. Nếu biến đổi làm đổi nhãn, nó cần được mô tả như thay đổi nhiệm vụ/ontology hoặc một stress test có ground truth được cập nhật.

### 2.3. Distribution shift

Distribution shift xảy ra khi phân phối dữ liệu triển khai khác phân phối huấn luyện:

\[
P_{\mathrm{train}}(X,Y)\ne P_{\mathrm{deploy}}(X,Y).
\]

Shift có thể do input, class prior, conditional labeling rule hoặc nhiều thành phần cùng thay đổi.

### 2.4. Quan hệ giữa ba khái niệm

Corruption có thể tạo ra distribution shift; noise có thể là nguyên nhân của corruption; domain shift có thể xuất hiện mà không có corruption nhân tạo. Ví dụ, camera mới tạo màu sắc khác là domain shift tự nhiên; thêm Gaussian noise vào ảnh test là corruption nhân tạo; cảm biến đo có nhiễu ngẫu nhiên là measurement noise.

## 3. Các loại noise cần phân biệt

### 3.1. Input noise

Nhiễu được thêm vào hoặc xuất hiện trong input. Ví dụ, Gaussian noise trong pixel, background noise trong audio, token substitution trong văn bản hoặc sensor jitter trong time series.

### 3.2. Measurement noise

Thiết bị đo tạo ra sai số do độ phân giải, hiệu chuẩn, nhiệt độ, vị trí lắp đặt hoặc giới hạn vật lý. Measurement noise thường phụ thuộc thiết bị và điều kiện vận hành, vì vậy noise thực tế có thể khác mô hình synthetic.

### 3.3. Label noise

Nhãn quan sát \(\tilde Y\) khác nhãn thật Y. Có thể mô hình hóa bằng transition matrix:

\[
T_{ij}=P(\tilde Y=j\mid Y=i).
\]

Label noise có thể symmetric (mọi class có xác suất nhầm tương tự) hoặc class-dependent/asymmetric. Một số lỗi annotation tập trung vào các class gần nhau.

### 3.4. Missingness và censoring

Dữ liệu thiếu không nhất thiết tương đương noise. Missingness có thể hoàn toàn ngẫu nhiên (MCAR), phụ thuộc quan sát được (MAR) hoặc phụ thuộc giá trị chưa quan sát (MNAR). Sensor dropout, token truncation và missing intervals có thể tạo bias nếu chỉ đánh giá trên samples đầy đủ.

### 3.5. Noise trong target liên tục

Với regression, nhãn có thể là:

\[
\tilde y=y+\epsilon.
\]

Nếu noise có phương sai không đổi, đây là homoscedastic noise; nếu phương sai phụ thuộc input, đây là heteroscedastic noise. Mô hình cần được đánh giá cả sai số trung bình lẫn calibration/uncertainty của dự đoán.

## 4. Corruption benchmark và severity

### 4.1. Corruption families

Một benchmark nên có nhiều họ corruption để tránh tối ưu cho một loại duy nhất:

- **Noise:** Gaussian, shot, impulse, speckle;
- **Blur:** motion blur, defocus blur, Gaussian blur;
- **Weather/lighting:** fog, rain, snow, brightness, contrast;
- **Digital:** compression artifacts, quantization, resize artifacts;
- **Occlusion/missingness:** cutout, missing patches, dropped segments;
- **Sensor/domain:** color response, microphone response, calibration drift.

Tên gọi và phép biến đổi cụ thể phụ thuộc modality và benchmark. Phải ghi rõ implementation, tham số và thứ tự áp dụng.

### 4.2. Severity levels

Severity có thể là các mức rời rạc 1 đến 5 hoặc các khoảng tham số liên tục. Ví dụ, Gaussian noise tăng standard deviation theo severity. Cần công bố mapping từ severity sang tham số thực tế.

### 4.3. Severity phải có ý nghĩa vận hành

Một mức severity nên gắn với điều kiện thực tế nếu có dữ liệu đo: SNR, lux, blur kernel size, packet loss rate, missing ratio hoặc sensor drift. Các mức synthetic quá cực đoan có thể hữu ích như stress test nhưng không nên mô tả là điều kiện triển khai điển hình.

### 4.4. Label-preserving check

Với từng corruption, xác minh rằng nhãn vẫn hợp lệ. Blur nhẹ có thể giữ class; blur nặng có thể khiến đối tượng không còn nhận dạng được. Crop có thể cắt mất vật thể; time warp có thể đổi vị trí sự kiện; text deletion có thể xóa từ phủ định. Khi nhãn không còn hợp lệ, cần cập nhật ground truth hoặc phân loại đó thành test ngoài phạm vi task ban đầu.

### 4.5. Synthetic và natural corruption

Synthetic corruption giúp kiểm soát severity và tái lập. Natural corruption phản ánh thiết bị, môi trường và hành vi thực. Nên dùng cả hai nếu có thể: synthetic để phân tích cơ chế, natural data để kiểm tra khả năng chuyển giao sang vận hành.

## 5. Domain shift: các phân phối nào thay đổi?

Với input X và label Y, các phân phối chính:

| Đại lượng | Ý nghĩa |
|---|---|
| \(P(X)\) | Phân phối đầu vào |
| \(P(Y)\) | Tỷ lệ lớp |
| \(P(X\mid Y)\) | Phân phối đặc trưng theo lớp |
| \(P(Y\mid X)\) | Quy tắc gán nhãn có điều kiện |

Joint distribution thỏa:

\[
P(X,Y)=P(Y\mid X)P(X)=P(X\mid Y)P(Y).
\]

### 5.1. Covariate shift

\[
P_s(X)\ne P_t(X),\qquad
P_s(Y\mid X)=P_t(Y\mid X).
\]

Input distribution thay đổi nhưng conditional label rule được giả định giữ nguyên. Ví dụ, ánh sáng ảnh khác nhưng ý nghĩa hình dạng và nhãn không đổi.

### 5.2. Label shift

\[
P_s(Y)\ne P_t(Y),\qquad
P_s(X\mid Y)=P_t(X\mid Y).
\]

Tỷ lệ class thay đổi trong khi class-conditional feature distribution được giả định ổn định. Marginal \(P(X)\) vẫn có thể thay đổi do tỷ trọng các class khác nhau.

### 5.3. Class-conditional shift

\[
P_s(X\mid Y)\ne P_t(X\mid Y).
\]

Đặc trưng trong cùng một class thay đổi, ví dụ microphone mới làm phổ của từng loại âm thanh khác đi. Đây thường là một dạng feature/domain shift.

### 5.4. Concept shift

\[
P_s(Y\mid X)\ne P_t(Y\mid X).
\]

Mối quan hệ input-label thay đổi, chẳng hạn tiêu chuẩn kiểm định hoặc định nghĩa class được cập nhật. Căn chỉnh feature marginal đơn thuần không giải quyết được quy tắc nhãn mới.

### 5.5. Mixed shift

Nhiều thành phần có thể cùng thay đổi. Trong báo cáo, hãy viết giả định nào được dùng và dữ liệu nào hỗ trợ giả định đó; không kết luận loại shift chỉ từ một biểu đồ embedding.

## 6. Domain shift tự nhiên và domain generalization

Domain có thể được xác định bởi camera, microphone, bệnh viện, nhà máy, vùng địa lý, ngôn ngữ, người dùng, thời gian hoặc phiên bản quy trình. Các domain tự nhiên thường chứa nhiều thay đổi cùng lúc.

- **Domain adaptation:** sử dụng dữ liệu target theo protocol để điều chỉnh mô hình;
- **Domain generalization:** huấn luyện trên các source domains và đánh giá trên domain chưa thấy, không dùng target adaptation data;
- **Out-of-distribution (OOD):** input hoặc label semantics nằm ngoài phân phối/miền mà mô hình được thiết kế để xử lý.

Một tập dữ liệu khác nguồn không tự động là OOD theo mọi định nghĩa. Cần xác định support, task semantics và mục tiêu vận hành.

## 7. Thiết kế ma trận đánh giá

Một ma trận đánh giá tốt bao gồm các trục:

1. **Model:** checkpoint, architecture, training recipe;
2. **Data split:** clean test, corruption test, target domain, OOD;
3. **Corruption family:** noise, blur, compression, missingness, sensor;
4. **Severity:** các mức được định nghĩa trước;
5. **Class:** từng nhãn;
6. **Subgroup/domain:** thiết bị, thời gian, vị trí, nhóm người dùng nếu phù hợp;
7. **Metric:** task quality, calibration, uncertainty, selective risk;
8. **Protocol:** zero-shot, adaptation, test-time adaptation hay retraining.

Không cần tạo mọi tổ hợp nếu chi phí quá lớn. Chọn một core matrix đại diện và một stress matrix bổ sung, công bố rõ phạm vi đã kiểm tra.

## 8. Clean performance và robustness gap

### 8.1. Clean metric

Đo task metric trên clean test distribution:

\[
M_{\mathrm{clean}}.
\]

### 8.2. Corrupted metric

Với corruption c và severity s:

\[
M_{c,s}.
\]

### 8.3. Absolute degradation

Với metric càng cao càng tốt:

\[
\Delta_{c,s}=M_{\mathrm{clean}}-M_{c,s}.
\]

Với loss/error càng thấp càng tốt, định nghĩa tăng error:

\[
\Delta E_{c,s}=E_{c,s}-E_{\mathrm{clean}}.
\]

### 8.4. Relative degradation

Có thể báo relative drop:

\[
D_{c,s}=
\frac{M_{\mathrm{clean}}-M_{c,s}}
{|M_{\mathrm{clean}}|+\epsilon}.
\]

Relative drop khó diễn giải nếu metric gần zero hoặc không có ratio meaning; khi đó ưu tiên absolute difference.

### 8.5. Robustness curve

Vẽ metric theo severity cho từng corruption family. Đường cong cho biết mô hình suy giảm từ từ hay đột ngột. Một mô hình có clean accuracy cao hơn vẫn có thể suy giảm nhanh hơn dưới corruption.

## 9. Tổng hợp kết quả qua corruption

### 9.1. Mean Corruption Performance

Có thể lấy trung bình metric qua C corruption types và S severity levels:

\[
M_{\mathrm{mean-corrupt}}
=
\frac{1}{CS}\sum_{c=1}^{C}\sum_{s=1}^{S}M_{c,s}.
\]

Đây là aggregate đơn giản; phải báo thêm kết quả từng corruption vì trung bình che failure modes.

### 9.2. Mean Corruption Error

Một số benchmark như ImageNet-C dùng Mean Corruption Error (mCE), chuẩn hóa corruption error của model theo error tham chiếu trên benchmark. Công thức cụ thể phụ thuộc cách benchmark định nghĩa và aggregation; không nên tự gọi mọi mean error là mCE nếu không dùng đúng normalization/reference.

### 9.3. Worst-corruption performance

\[
M_{\mathrm{worst}}=\min_{c,s}M_{c,s}
\]

cho metric càng cao càng tốt. Worst-case hữu ích khi failure ở một corruption cũng không chấp nhận được, nhưng có thể nhạy với một cell nhỏ hoặc quá cực đoan.

### 9.4. Weighted operational score

Nếu biết tần suất điều kiện triển khai \(q(c,s)\), có thể tính:

\[
M_{\mathrm{operational}}
=
\sum_{c,s}q(c,s)M_{c,s},
\qquad \sum_{c,s}q(c,s)=1.
\]

Weights phải dựa trên dữ liệu vận hành hoặc giả định được công bố, không chọn sau khi xem model nào thắng.

### 9.5. Robustness không chỉ là average

Báo mean, worst-case, per-corruption và severity curve. Trong ứng dụng an toàn, một số failure modes có thể cần constraint riêng thay vì bị bù bởi hiệu năng tốt ở điều kiện khác.

## 10. Metrics theo loại nhiệm vụ

| Task | Metrics chính | Robustness slice nên xem |
|---|---|---|
| Classification | Accuracy, macro-F1, AUROC, AUPRC | Per-class recall, confusion |
| Regression | MAE, RMSE, R² | Error theo range, bias, interval coverage |
| Detection | mAP, AP50/AP75 | AP theo class/size, missed objects |
| Segmentation | mIoU, Dice | Per-class IoU, boundary score |
| Speech/audio | WER, CER, event F1 | SNR, speaker, microphone, noise type |
| Forecasting | MAE, RMSE, MASE, sMAPE | Horizon-wise error, drift, missingness |
| Graph learning | Accuracy/F1, link metrics | Node degree, graph/domain split |

Chọn metric phản ánh lỗi có ý nghĩa trong ứng dụng. Với class imbalance, macro-F1 hoặc per-class recall thường bổ sung thông tin mà accuracy tổng không thể hiện.

## 11. Worst-group và subgroup robustness

### 11.1. Group definition

Group có thể là thiết bị, địa điểm, thời gian, demographic group, class, chất lượng cảm biến hoặc tổ hợp điều kiện. Chỉ dùng các group có ý nghĩa và có dữ liệu đủ để đánh giá.

### 11.2. Worst-group metric

Với group set G:

\[
M_{\mathrm{worst-group}}=\min_{g\in G}M_g
\]

cho metric càng cao càng tốt. Với error metric, dùng max group error.

### 11.3. Sample size

Một group nhỏ có estimate rất nhiễu. Luôn báo số samples, uncertainty interval và tiêu chí gộp group. Không kết luận group tốt hơn chỉ từ chênh lệch nhỏ khi sample size thấp.

### 11.4. Intersections

Một corruption có thể ảnh hưởng mạnh hơn trên một thiết bị hoặc class cụ thể. Có thể kiểm tra intersections (ví dụ camera × low-light), nhưng số tổ hợp tăng nhanh và dễ tạo multiple-comparisons problem. Xác định trước các slices quan trọng.

### 11.5. Fairness và robustness

Worst-group accuracy là một góc nhìn robustness, không thay thế đánh giá fairness đầy đủ. Cần hiểu group definitions, error costs và bối cảnh ứng dụng trước khi diễn giải.

## 12. Calibration dưới noise và domain shift

Một model có thể giữ accuracy tương đối nhưng trở nên overconfident trên corrupted samples.

### 12.1. Reliability

Model calibrated nếu trong nhóm dự đoán có confidence gần q, tỷ lệ đúng thực nghiệm cũng gần q.

### 12.2. Expected Calibration Error

\[
ECE=\sum_{b=1}^{B}\frac{|S_b|}{N}
|\operatorname{acc}(S_b)-\operatorname{conf}(S_b)|.
\]

ECE phụ thuộc số bins và binning scheme; báo cấu hình và kết hợp reliability diagram.

### 12.3. Brier score và NLL

\[
BS=\frac1N\sum_i\sum_k(p_{ik}-\mathbb 1[y_i=k])^2.
\]

Negative log-likelihood:

\[
NLL=-\frac1N\sum_i\log p_\theta(y_i\mid x_i).
\]

Brier và NLL đánh giá chất lượng xác suất, không chỉ class prediction. Chúng có thể xấu đi dù accuracy giảm ít.

### 12.4. Calibration theo condition

Tính calibration trên clean, từng corruption family, severity và domain. Một temperature fitted trên clean validation không bảo đảm calibrated dưới blur hoặc domain shift.

### 12.5. Calibration không đồng nghĩa robustness

Model có thể calibrated nhưng accuracy thấp; hoặc accuracy cao nhưng confidence sai. Cần báo cả task metric và calibration metric.

## 13. Uncertainty và OOD detection

### 13.1. Predictive entropy

\[
H(p)=-\sum_kp_k\log p_k.
\]

Entropy cao có thể biểu thị prediction mơ hồ, nhưng model có thể tự tin trên OOD samples.

### 13.2. Maximum softmax probability

MSP là \(\max_kp_k\). Đây là baseline đơn giản cho OOD detection, không phải xác suất input thuộc training distribution.

### 13.3. Energy score

Một score dựa trên logits:

\[
E(x)=-T\log\sum_k\exp(z_k(x)/T).
\]

Cách dùng dấu/threshold phụ thuộc convention; hiệu chỉnh trên validation và kiểm tra direction empirically.

### 13.4. Embedding distance

So embedding với class prototypes hoặc training distribution statistics. Distance lớn có thể là OOD signal, nhưng embedding có thể không giữ geometry đáng tin cậy dưới corruption.

### 13.5. Ensemble disagreement

Các model khác initialization hoặc training data có thể bất đồng khi input khó hoặc ngoài phân phối. Ensemble tăng chi phí; đồng thuận vẫn có thể sai nếu các model cùng bias.

### 13.6. OOD metrics

Có thể báo AUROC, AUPR và FPR at 95% TPR. Nêu rõ positive/negative class, score direction và OOD dataset. OOD detection không thay thế task evaluation trên corruption giữ nhãn.

## 14. Selective prediction và abstention

Một hệ thống có thể từ chối dự đoán khi uncertainty cao hoặc input có dấu hiệu OOD.

### 14.1. Coverage và risk

Với selection function \(g(x)\in\{0,1\}\):

\[
\operatorname{Coverage}=P(g(X)=1),
\]

\[
\operatorname{Risk}
=
\mathbb E[\ell(f(X),Y)\mid g(X)=1].
\]

### 14.2. Risk-coverage curve

Thay đổi threshold để xem risk giảm thế nào khi coverage giảm. Một hệ thống có thể đạt risk thấp bằng cách abstain nhiều, vì vậy phải báo cả hai.

### 14.3. Operational fallback

Khi abstain, hệ thống có thể yêu cầu đo lại, chuyển human review, dùng model chuyên biệt hoặc trì hoãn quyết định. Fallback cần có SLA và metric riêng.

### 14.4. Không chọn threshold trên test

Chọn threshold trên validation có nhãn phù hợp với deployment protocol. Test chỉ đánh giá cuối sau khi threshold và policy đã cố định.

## 15. Stress testing theo modality

### 15.1. Ảnh

Kiểm tra noise, blur, low light, contrast, weather, occlusion, compression, resize và sensor/color shifts. Đánh giá object size, background, camera và image acquisition pipeline.

### 15.2. Âm thanh

Kiểm tra SNR, reverberation, clipping, codec, microphone frequency response, sample-rate mismatch, background speakers và channel dropout. Với speech recognition, báo WER/CER; với event detection, báo event-level precision/recall/F1.

### 15.3. Văn bản

Kiểm tra typo, casing, punctuation, whitespace, paraphrase, domain vocabulary, language mixing, truncation và prompt/template changes. Phép biến đổi cần giữ semantics nếu nhãn không thay đổi; xóa từ phủ định có thể đổi label.

### 15.4. Chuỗi thời gian

Kiểm tra sensor noise, bias drift, spikes, missing intervals, sampling-rate changes, time shift, seasonality shift và covariate drift. Split theo thời gian; tránh dùng future statistics để chuẩn hóa quá khứ.

### 15.5. Đồ thị

Kiểm tra node/edge feature corruption, edge dropout, degree distribution shift, graph size, topology changes và temporal graph drift. Phân biệt corruption trên features với thay đổi cấu trúc có thể làm đổi task semantics.

### 15.6. Tính hợp lệ theo task

Mỗi modality có transformation cần giữ nhãn riêng. Một augmentation hợp lệ cho classification có thể không hợp lệ cho localization, sequence alignment hoặc graph link prediction.

## 16. Noise robustness và label noise robustness

### 16.1. Input noise test

Tạo input variants với noise level biết trước, giữ nhãn khi giả định hợp lệ. Báo metric theo noise scale và kiểm tra clipping/normalization.

### 16.2. Label noise test

Để kiểm tra khả năng học với label noise, tạo noisy training labels theo noise transition được định nghĩa, nhưng giữ clean validation/test labels. Không làm nhiễu nhãn test rồi đánh giá với nhãn sai.

### 16.3. Noise transition matrix

Với K classes, matrix T mô tả xác suất nhãn quan sát chuyển từ true class i sang noisy class j. Báo T hoặc cách tạo noise; symmetric noise rate đơn lẻ có thể không mô tả asymmetric mistakes.

### 16.4. Annotation disagreement

Nếu nhiều annotators bất đồng, có thể báo inter-annotator agreement và adjudication protocol. Đôi khi label ambiguity là thuộc tính của task chứ không đơn thuần là lỗi dữ liệu.

### 16.5. Robust training methods

Có thể thử data augmentation, noise-aware loss, sample reweighting, co-teaching, label correction hoặc robust statistics. Mỗi phương pháp có giả định riêng; cần so sánh trên cùng noise model và clean test.

## 17. Robustness training và augmentation

### 17.1. Data augmentation

Train với biến đổi gần các corruption dự kiến để mở rộng invariance. Augmentation phải giữ nhãn và phản ánh điều kiện có thể gặp. Quá mạnh có thể làm mất tín hiệu task.

### 17.2. Corruption-specific augmentation

Nếu lỗi triển khai đã biết, thêm augmentation tương ứng. Ví dụ, blur/noise cho camera hoặc reverberation cho microphone. Nhưng tránh tối ưu quá mức một corruption duy nhất.

### 17.3. Mixup/CutMix và consistency

Các phương pháp regularization có thể cải thiện robustness trong một số setting nhưng không bảo đảm OOD performance. Đánh giá bằng test distributions độc lập.

### 17.4. Adversarial robustness

Adversarial perturbations được tối ưu để làm model sai dưới constraint cụ thể. Chúng khác random corruption: perturbation được chọn có chủ đích dựa trên model. Báo threat model, norm, epsilon, attack steps, restarts và preprocessing.

### 17.5. Robust optimization

Có thể tối ưu worst-case hoặc distributionally robust objective:

\[
\min_\theta\max_{q\in\mathcal Q}
\mathbb E_{(x,y)\sim q}[\ell(f_\theta(x),y)].
\]

Kết quả phụ thuộc ambiguity set \(\mathcal Q\); robust training có thể giảm clean accuracy hoặc tăng compute. Cần báo trade-off clean/robust.

## 18. Domain adaptation và test-time adaptation trong evaluation

### 18.1. Zero-shot evaluation

Đánh giá model đã huấn luyện trực tiếp trên target domain mà không update. Đây là baseline quan trọng để đo shift impact.

### 18.2. Domain adaptation

Cho phép sử dụng target adaptation data theo protocol (có nhãn, một phần nhãn hoặc không nhãn). Tách rõ adaptation set khỏi target validation/test.

### 18.3. Test-time adaptation

Model cập nhật trong quá trình inference hoặc trên target stream. Phải ghi adaptation batch, update steps, reset policy, optimizer state và việc có truy cập nhãn hay không.

### 18.4. Online order effects

Trong online adaptation, thứ tự sample có thể ảnh hưởng kết quả. Báo thứ tự stream, batch size, khả năng truy cập samples tương lai và cách xử lý drift đột ngột.

### 18.5. So sánh công bằng

Không so zero-shot model với model đã được adaptation mà bỏ qua adaptation compute/data. Báo cả performance và chi phí adaptation, latency, memory và khả năng rollback.

## 19. PyTorch — định nghĩa corruption có severity

Ví dụ Gaussian noise cho tensor ảnh nằm trong miền [0,1]. Trong pipeline chuẩn, áp corruption trước normalization bằng mean/std của pretrained backbone.

~~~python
import torch

def gaussian_noise(images, severity, generator=None):
    """
    images: float tensor in [0, 1], shape (B, C, H, W)
    severity: positive noise standard deviation
    """
    noise = torch.randn(
        images.shape,
        device=images.device,
        dtype=images.dtype,
        generator=generator,
    ) * float(severity)

    return (images + noise).clamp(0.0, 1.0)
~~~

Severity ở đây là standard deviation của Gaussian noise. Khi dùng benchmark khác, phải theo đúng scale và implementation của benchmark; không so severity index giữa các benchmark nếu mapping khác nhau.

## 20. PyTorch — metrics và evaluation harness

~~~python
import torch
import torch.nn.functional as F

@torch.no_grad()
def expected_calibration_error(logits, labels, n_bins=15):
    probabilities = torch.softmax(logits, dim=1)
    confidence, predictions = probabilities.max(dim=1)
    correct = predictions.eq(labels).float()

    bin_edges = torch.linspace(
        0.0, 1.0, n_bins + 1, device=logits.device
    )
    ece = torch.zeros((), device=logits.device)

    for index in range(n_bins):
        lower = bin_edges[index]
        upper = bin_edges[index + 1]
        if index == n_bins - 1:
            in_bin = (confidence >= lower) & (confidence <= upper)
        else:
            in_bin = (confidence >= lower) & (confidence < upper)

        if in_bin.any():
            bin_accuracy = correct[in_bin].mean()
            bin_confidence = confidence[in_bin].mean()
            ece += in_bin.float().mean() * (
                bin_accuracy - bin_confidence
            ).abs()

    return ece


@torch.no_grad()
def evaluate_classifier(model, dataloader, device, corruption=None, severity=None):
    model.eval()
    all_logits = []
    all_labels = []
    total_loss = 0.0
    total = 0

    for images, labels in dataloader:
        images = images.to(device)
        labels = labels.to(device)

        if corruption is not None:
            # Apply corruption in the input range expected by corruption.
            images = corruption(images, severity)

        logits = model(images)
        loss = F.cross_entropy(logits, labels, reduction="sum")

        total_loss += loss.item()
        total += labels.numel()
        all_logits.append(logits)
        all_labels.append(labels)

    logits = torch.cat(all_logits, dim=0)
    labels = torch.cat(all_labels, dim=0)
    predictions = logits.argmax(dim=1)

    return {
        "accuracy": predictions.eq(labels).float().mean().item(),
        "cross_entropy": total_loss / max(total, 1),
        "ece": expected_calibration_error(logits, labels).item(),
        "count": total,
    }
~~~

Harness trên giả định dataset trả tensor ở input range mà corruption mong đợi. Nếu model dùng normalized inputs, cần inverse-normalize trước corruption rồi normalize lại; không áp noise trực tiếp lên tensor normalized mà không định nghĩa rõ scale. Với dataset rỗng, cần xử lý riêng trước torch.cat.

### 20.1. Chạy ma trận corruption

~~~python
def evaluate_corruption_matrix(
    model,
    dataloader,
    device,
    corruption_functions,
    severities,
):
    results = {}

    clean = evaluate_classifier(model, dataloader, device)
    results["clean"] = clean

    for corruption_name, corruption_fn in corruption_functions.items():
        for severity in severities:
            key = f"{corruption_name}/severity_{severity}"
            results[key] = evaluate_classifier(
                model,
                dataloader,
                device,
                corruption=corruption_fn,
                severity=severity,
            )

    return results
~~~

Dataloader phải tái lập thứ tự và cùng samples cho từng corruption khi muốn so sánh paired. Nếu dataset augmentation ngẫu nhiên vẫn hoạt động trong evaluation, hãy cố định seed hoặc tắt augmentation. Với nhiều worker, cần quản lý random generators để không vô tình thay đổi corruption giữa các lần chạy.

## 21. Per-class metrics và confusion matrix

Accuracy tổng:

\[
Acc=\frac{1}{N}\sum_i\mathbb 1[\hat y_i=y_i].
\]

Recall class k:

\[
Recall_k=
\frac{TP_k}{TP_k+FN_k}.
\]

Macro recall/F1 cho mỗi class trọng số như nhau. Confusion matrix giúp xác định corruption nào khiến class A bị nhầm thành class B. Khi so sánh clean/corrupt, giữ cùng label mapping và class order.

Một report nên có:

- Support (số mẫu) theo class;
- Precision, recall và F1 theo class;
- Confusion matrix;
- Macro và micro aggregates;
- Metrics theo corruption/severity;
- Metrics theo domain/subgroup.

## 22. Confidence intervals và kiểm định so sánh

### 22.1. Paired evaluation

Nếu hai models được đánh giá trên cùng samples và cùng corruption seeds, chênh lệch per-sample có thể được phân tích paired. Điều này giảm nhiễu do sample composition.

### 22.2. Bootstrap

Resample test examples hoặc groups để ước lượng confidence intervals. Nếu samples thuộc cùng patient/device/session, bootstrap theo group thường phù hợp hơn bootstrap từng sample độc lập.

### 22.3. Training seeds

Chạy nhiều training seeds để đo biến thiên do initialization và optimization. Một model có mean cao hơn chút nhưng variance lớn có thể kém tin cậy hơn.

### 22.4. Multiple comparisons

Nếu thử nhiều corruption, severity và subgroup, xác suất thấy chênh lệch ngẫu nhiên tăng. Xác định primary metrics/slices trước; dùng điều chỉnh multiple comparisons hoặc xem các phân tích phụ là exploratory.

### 22.5. Practical significance

Không chỉ hỏi khác biệt có ý nghĩa thống kê hay không. Hãy xem mức suy giảm có vượt ngưỡng vận hành, safety margin hoặc business cost hay không.

## 23. Protocol split và chống leakage

### 23.1. Split theo nguồn tạo dữ liệu

Nếu nhiều crop từ cùng ảnh, nhiều đoạn từ cùng audio, nhiều windows từ cùng sensor session hoặc nhiều bản ghi của cùng entity, cần group split trước khi tạo corruption/augmentation.

### 23.2. Temporal split

Với time series hoặc dữ liệu drift theo thời gian, train phải ở quá khứ, test ở tương lai theo deployment scenario. Không fit normalization, feature selection hoặc imputation statistics trên future test.

### 23.3. Corruption parameters

Chọn corruption family/severity dựa trên benchmark specification hoặc validation/stress design định trước. Không điều chỉnh severity sau khi xem test performance rồi báo kết quả như protocol cố định.

### 23.4. Test isolation

Không dùng test labels để chọn checkpoint, threshold, calibration temperature, OOD threshold hoặc adaptation hyperparameters. Nếu benchmark cho phép unlabeled test inputs trong transductive adaptation, phải nêu rõ và không truy cập labels.

### 23.5. Reproducibility

Lưu dataset version, sample IDs, corruption code/version, severity parameters, random seeds, preprocessing, checkpoint hash, metrics config và evaluation environment.

## 24. Thiết kế stress test theo rủi ro vận hành

### 24.1. Xác định failure modes

Bắt đầu từ câu hỏi: dữ liệu có thể xấu đi theo cách nào trong vận hành? Thu thập log thiết bị, môi trường, sensor quality, operator feedback và lỗi trước đây.

### 24.2. Xếp hạng rủi ro

Ưu tiên corruption theo khả năng xảy ra và hậu quả. Một corruption hiếm nhưng có hậu quả nghiêm trọng vẫn cần stress test riêng.

### 24.3. Severity envelope

Định nghĩa dải điều kiện có thể vận hành, vùng cảnh báo và vùng ngoài phạm vi. Ví dụ SNR tối thiểu, lux range, missing ratio hoặc sensor drift tolerance.

### 24.4. Failure criteria

Đặt ngưỡng chấp nhận trước: minimum recall cho class quan trọng, maximum false negative, maximum calibration error hoặc maximum abstention latency. Ngưỡng cần dựa vào application requirements.

### 24.5. Escalation

Nếu test vượt severity envelope, hệ thống có thể abstain, fallback, yêu cầu đo lại hoặc chuyển human review. Đánh giá cả hành vi fallback, không chỉ neural model.

## 25. Diễn giải kết quả và tìm nguyên nhân

Nếu hiệu năng giảm dưới corruption, hãy kiểm tra theo thứ tự:

1. Input preprocessing và normalization có đúng range không?
2. Corruption có giữ nhãn không?
3. Model giảm ở mọi class hay chỉ một vài class?
4. Lỗi tập trung ở severity/domain nào?
5. Confidence có calibration không?
6. Input có nằm ngoài support hay có concept shift?
7. Training augmentation có bao phủ condition tương tự không?
8. Có label/annotation policy mismatch không?
9. Model có dựa vào shortcut features như background, watermark hoặc device artifacts không?
10. Có thể cải thiện bằng data collection, adaptation, robust training hoặc abstention không?

Một mô hình có thể suy giảm vì input noise, nhưng cũng có thể suy giảm do class prior thay đổi hoặc label semantics đã đổi. Chọn biện pháp dựa trên chẩn đoán, không chỉ dựa trên tên benchmark.

## 26. Ví dụ báo cáo kết quả

Giả sử model A có clean accuracy 94%, model B có 92%. Ở corruption severity cao, A đạt 61% còn B đạt 74%. Không thể kết luận A tốt hơn chỉ vì clean score; cũng không thể kết luận B luôn tốt hơn nếu B có lỗi ở một class quan trọng hoặc latency cao hơn.

Báo cáo tối thiểu nên có:

| Điều kiện | Model A | Model B |
|---|---:|---:|
| Clean accuracy | 94% | 92% |
| Mean corrupted accuracy | 78% | 81% |
| Worst corruption accuracy | 61% | 74% |
| Macro recall trên domain mới | 65% | 76% |
| ECE trên corruption nặng | 0.18 | 0.09 |

Các số trên chỉ minh họa cách trình bày, không phải kết quả benchmark. Quyết định triển khai cần xem per-class metrics, confidence intervals, latency, compute và error cost.

## 27. Các lỗi thường gặp

1. **Chỉ đánh giá clean test:** không phản ánh điều kiện triển khai.
2. **Gọi mọi shift là noise:** bỏ qua thay đổi class prior hoặc label rule.
3. **Không kiểm tra label preservation:** corruption có thể làm đổi nhãn.
4. **Chỉ dùng một corruption:** không bao phủ failure modes.
5. **Không định nghĩa severity:** kết quả không tái lập hoặc không có ý nghĩa vận hành.
6. **So sánh severity index giữa benchmark khác nhau:** mapping tham số có thể khác.
7. **Chỉ báo mean corruption score:** che worst-case và class failures.
8. **Dùng mCE cho metric không đúng benchmark:** sai normalization/reference.
9. **Không đo calibration dưới shift:** confidence có thể quá cao.
10. **Nhầm corruption robustness với OOD detection:** hai bài toán liên quan nhưng khác nhau.
11. **Không dùng natural corruption data:** synthetic stress test có thể không đại diện thực tế.
12. **Fit preprocessing trên test:** leakage.
13. **Chọn threshold trên test:** kết quả lạc quan giả.
14. **Không group split:** near-duplicates rò rỉ qua các split.
15. **Bỏ qua class imbalance:** accuracy tổng che class hiếm.
16. **Không báo sample count:** group nhỏ có estimate nhiễu.
17. **Không kiểm soát random corruption seed:** so sánh không paired.
18. **Không chạy nhiều training seeds:** bỏ qua training variance.
19. **Không tính adaptation compute:** so sánh không công bằng.
20. **Không có fallback khi ngoài envelope:** model buộc phải dự đoán trong điều kiện không đáng tin.

## 28. Bài tập thực hành

### Bài 1 — Phân biệt noise, corruption và domain shift

Phân loại các tình huống:

1. Thêm Gaussian noise với standard deviation đã định vào ảnh test;
2. Camera mới có white balance khác và compression pipeline khác;
3. Annotator gán nhầm 3% nhãn class A thành class B;
4. Tỷ lệ class hiếm tăng từ 2% lên 15%, còn \(P(X\mid Y)\) ổn định;
5. Tiêu chuẩn “lỗi” được thay đổi nên cùng input có nhãn mới.

Nêu khái niệm chính và phân phối có thể thay đổi.

### Bài 2 — Tính robustness gap

Model có clean macro-F1 0,90. Với blur, noise và compression, macro-F1 lần lượt là 0,78; 0,72; 0,84.

1. Tính absolute degradation cho từng corruption.
2. Tính mean corrupted macro-F1.
3. Tính worst-corruption macro-F1.
4. Vì sao chỉ báo mean có thể gây hiểu lầm?

### Bài 3 — Severity curve

Một model đạt accuracy [0,92; 0,89; 0,81; 0,65; 0,42] ở severity 1–5. Model khác đạt [0,90; 0,88; 0,84; 0,78; 0,70].

1. Model nào có clean accuracy cao hơn?
2. Model nào suy giảm ổn định hơn?
3. Nếu deployment có thể gặp severity 4–5, nên xem thêm metric nào?

### Bài 4 — Calibration và abstention

Trên clean validation, ECE là 0,03. Trên corrupted validation, ECE là 0,19; accuracy giảm từ 93% xuống 82%.

1. Điều gì xảy ra với calibration?
2. Vì sao confidence threshold đã chọn trên clean validation có thể không còn phù hợp?
3. Đề xuất risk-coverage evaluation.

### Bài 5 — Label shift và covariate shift

Source có \(P_s(Y=1)=0,1\), target có \(P_t(Y=1)=0,4\), và giả sử \(P(X\mid Y)\) không đổi.

1. Đây là loại shift nào?
2. Marginal \(P(X)\) có nhất thiết giữ nguyên không?
3. Vì sao chỉ nhìn feature histogram không đủ để kết luận covariate shift?

### Bài 6 — Corruption benchmark

Thiết kế benchmark cho model phân loại âm thanh với ba microphones.

1. Chọn ít nhất bốn corruption families.
2. Định nghĩa severity có đơn vị hoặc mapping tham số.
3. Nêu cách giữ cùng clips giữa các conditions.
4. Chọn task metrics, calibration metrics và subgroup metrics.

### Bài 7 — PyTorch evaluation harness

Dùng evaluation harness trong bài để đánh giá clean, Gaussian noise ở ba severity và blur ở hai severity.

1. Vì sao phải áp corruption ở input range phù hợp?
2. Làm thế nào bảo đảm paired samples giữa các lần đánh giá?
3. Nêu hai cách mở rộng để log per-class metrics.

### Bài 8 — Protocol domain shift

Thiết kế thí nghiệm đánh giá model camera A trên camera B và C. Nêu split theo nguồn, zero-shot baseline, adaptation setting, metrics, calibration, confidence intervals, compute và cách giữ test domain độc lập.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.**
1. Synthetic input corruption/noise.
2. Natural domain shift, có thể gồm class-conditional feature shift và preprocessing shift.
3. Label/annotation noise.
4. Label shift theo giả định class-conditional ổn định.
5. Concept/conditional shift vì \(P(Y\mid X)\) thay đổi.

**Bài 2.** Degradation: blur \(0,90-0,78=0,12\); noise \(0,18\); compression \(0,06\). Mean corrupted score \(=(0,78+0,72+0,84)/3=0,78\). Worst là 0,72. Mean che việc noise làm hiệu năng giảm nhiều hơn các corruption khác.

**Bài 3.** Model thứ nhất có clean accuracy 0,92 cao hơn 0,90. Model thứ hai giảm ít hơn ở severity cao và ổn định hơn. Nếu deployment gặp severity 4–5, xem worst/high-severity accuracy, class-wise recall, confidence intervals, calibration và abstention coverage.

**Bài 4.** Model miscalibrated hơn dưới corruption; confidence không còn phản ánh accuracy. Threshold clean có thể accept quá nhiều prediction sai. Vẽ risk-coverage curve trên corrupted validation, chọn operating threshold theo risk target rồi đánh giá trên test corruption độc lập.

**Bài 5.** Label shift. \(P(X)\) thường thay đổi vì marginal là mixture của \(P(X\mid Y)\) theo class prior. Histogram feature khác nhau không phân biệt được label shift với covariate/class-conditional shift; cần nhãn target hoặc assumptions bổ sung.

**Bài 6.** Ví dụ: additive background noise với SNR dB; reverberation với RT60; clipping theo clipping ratio; codec compression theo bitrate; microphone response EQ theo measured frequency response. Giữ cùng clips, label và split, chỉ thay transformation/seed. Báo WER/CER hoặc event F1, ECE/NLL, per-speaker/per-microphone metrics và số clips mỗi group.

**Bài 7.** Corruption phải áp trên pixel/audio range có ý nghĩa; tensor đã normalize có scale khác [0,1]. Dùng cùng sample IDs, deterministic dataloader và cố định corruption seeds. Per-class metrics có thể tích lũy confusion matrix rồi tính precision/recall/F1, hoặc dùng streaming counters theo class.

**Bài 8.** Group split theo source image/session trước crop; train trên camera A; camera B/C tách validation/test theo protocol. Báo zero-shot trước; nếu adaptation, tách unlabeled/labeled adaptation set khỏi target test và tính compute/latency. Đo accuracy, macro-F1, per-class recall, ECE/Brier/NLL, worst-domain, confidence intervals qua training seeds và paired samples. Không dùng target test labels để chọn checkpoint/threshold.

</details>

## 29. Checklist đánh giá noise, corruption và domain shift

**Định nghĩa bài toán**

- [ ] Phân biệt input noise, label noise, corruption và domain shift.
- [ ] Ghi phân phối/giả định nào thay đổi.
- [ ] Xác định transformation có giữ nhãn hay không.
- [ ] Xác định domain và OOD boundary theo task.
- [ ] Ghi rõ zero-shot, adaptation hay test-time adaptation.

**Thiết kế benchmark**

- [ ] Có clean baseline và nhiều corruption families.
- [ ] Severity có mapping tham số rõ ràng.
- [ ] Có natural corruption/domain data nếu khả thi.
- [ ] Dùng cùng sample IDs và paired conditions.
- [ ] Split theo source entity/session/time để tránh leakage.
- [ ] Có stress envelope và failure criteria.

**Metrics**

- [ ] Báo clean và corrupted task metrics.
- [ ] Báo severity curves, mean và worst-corruption.
- [ ] Báo per-class và worst-group performance.
- [ ] Đo calibration dưới từng condition.
- [ ] Đo OOD detection nếu ngoài phân phối là rủi ro.
- [ ] Đo risk-coverage nếu hệ thống có abstention.

**Phân tích và tái lập**

- [ ] Có confidence intervals và nhiều training seeds.
- [ ] Ghi sample count cho từng class/group/condition.
- [ ] Cố định corruption code, parameters và random seeds.
- [ ] Không dùng test labels để chọn model, threshold hoặc calibration.
- [ ] Báo adaptation compute và operational latency.
- [ ] Ghi rõ giới hạn và conditions chưa được kiểm tra.

Đánh giá tác động của noise, corruption và domain shift cần xem xét đồng thời chất lượng dự đoán, calibration, uncertainty và failure modes theo từng điều kiện. Corruption benchmark cung cấp phép thử có kiểm soát; dữ liệu domain thực tế cho biết mô hình có chuyển giao được sang môi trường vận hành hay không. Phân biệt đúng input noise, label noise, covariate shift, label shift và concept shift giúp chọn biện pháp phù hợp: augmentation, robust training, domain adaptation, recalibration hoặc abstention. Một mô hình đáng tin cậy không chỉ đạt điểm cao trên dữ liệu sạch mà còn phải có giới hạn vận hành được đo lường, công bố và giám sát trong **AI_DEEP_LEARNING**.

