# Công bố kết quả âm, độ bất định và trường hợp mô hình thất bại

Một nghiên cứu deep learning có trách nhiệm phải trình bày trung thực cả kết quả thuận lợi lẫn kết quả không đạt kỳ vọng. Một mô hình có accuracy cao trên một benchmark không đủ để mô tả toàn bộ năng lực của nó. Người đọc cần biết kết quả có ổn định qua random seeds hay không, khoảng bất định lớn đến đâu, những nhóm dữ liệu nào hoạt động kém, các điều kiện nào khiến mô hình thất bại và kết luận nào không được dữ liệu hỗ trợ.

**Kết quả âm (negative result)** có thể là một giả thuyết không được ủng hộ, một cải tiến không vượt baseline, một phương pháp chỉ hoạt động trong điều kiện hẹp hoặc một thí nghiệm không phát hiện được hiệu ứng. Kết quả như vậy vẫn có giá trị khoa học nếu câu hỏi, phương pháp, dữ liệu và giới hạn được mô tả rõ. Không tìm thấy bằng chứng về hiệu ứng không đồng nghĩa đã chứng minh hiệu ứng bằng không.

**Độ bất định (uncertainty)** thể hiện mức độ chưa chắc chắn của dự đoán hoặc của kết luận thực nghiệm. Nó có thể đến từ tính ngẫu nhiên vốn có của dữ liệu, giới hạn kiến thức của mô hình, sự biến thiên do huấn luyện, việc lấy mẫu hoặc thay đổi phân phối. Một báo cáo đáng tin cậy cần phân biệt các nguồn này và không dùng một confidence score duy nhất để thay thế mọi dạng bất định.

Bài học thuộc chương **Trách nhiệm nghiên cứu** của mô-đun **AI_DEEP_LEARNING**. Mô-đun nghiên cứu thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào cách công bố kết quả âm, định lượng và diễn giải uncertainty, ghi nhận failure cases và trình bày bằng chứng để cộng đồng có thể tái lập, kiểm tra và sử dụng kết quả đúng phạm vi.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt kết quả âm, kết quả không có ý nghĩa thống kê và bằng chứng về tương đương.
2. Giải thích vì sao cần công bố cả thí nghiệm không thành công.
3. Phân biệt aleatoric uncertainty, epistemic uncertainty và uncertainty do sampling.
4. Phân biệt confidence, probability, calibration và prediction interval.
5. Báo cáo biến thiên qua random seeds và khoảng tin cậy.
6. Nhận diện failure cases, subgroup failures và distribution shifts.
7. Phân tích calibration và selective prediction khi phù hợp.
8. Tránh selective reporting, p-hacking, data leakage và benchmark overfitting.
9. Viết protocol, bảng kết quả và limitations minh bạch.
10. Xây dựng checklist công bố kết quả cho nghiên cứu deep learning.

## 2. Vì sao phải công bố kết quả âm?

Nghiên cứu thường đặt ra giả thuyết rằng một kiến trúc, loss, optimizer hoặc data augmentation sẽ cải thiện kết quả. Tuy nhiên, thực nghiệm có thể cho thấy:

- Phương pháp mới không vượt baseline.
- Cải thiện chỉ xuất hiện trên một dataset hoặc một random seed.
- Tăng accuracy nhưng giảm calibration hoặc robustness.
- Mô hình lớn hơn chỉ tăng chi phí mà không cải thiện chất lượng có ý nghĩa.
- Kết quả tốt trên benchmark nội bộ nhưng không chuyển sang domain triển khai.
- Một kỹ thuật có hiệu quả với ảnh nhưng không hiệu quả với âm thanh hoặc chuỗi thời gian.

Các kết quả này giúp cộng đồng tránh lặp lại thử nghiệm ít triển vọng, hiểu điều kiện mà một phương pháp hoạt động và xây dựng giả thuyết chính xác hơn.

### 2.1. Negative result không phải thất bại của nhà nghiên cứu

Một thí nghiệm không ủng hộ giả thuyết vẫn có thể là một kết quả tốt về mặt phương pháp nếu:

1. Câu hỏi nghiên cứu có ý nghĩa.
2. Thiết kế thí nghiệm phù hợp với câu hỏi.
3. Baseline và evaluation protocol được xác định hợp lý.
4. Dữ liệu và phân tích được kiểm tra.
5. Kết luận không vượt quá bằng chứng.

Giá trị của nghiên cứu đến từ độ tin cậy của quy trình và thông tin được tạo ra, không chỉ từ việc phương pháp mới thắng baseline.

### 2.2. Không tìm thấy hiệu ứng khác với chứng minh không có hiệu ứng

Giả sử một thí nghiệm so sánh metric trung bình của phương pháp A và B. Kiểm định không có ý nghĩa thống kê có thể xảy ra vì:

- Hai phương pháp thật sự gần như tương đương.
- Sample size hoặc số random seeds quá nhỏ.
- Metric có variance lớn.
- Thí nghiệm không đủ power để phát hiện effect size quan trọng.
- Protocol hoặc implementation có vấn đề.

Do đó, không được diễn giải đơn giản “p-value lớn hơn 0,05” thành “hai phương pháp giống nhau”.

### 2.3. Kết quả âm có thể làm rõ điều kiện biên

Ví dụ, một augmentation chỉ giúp model khi training data ít, nhưng không giúp khi data đã lớn. Kết quả âm ở regime data-rich giúp xác định phạm vi lợi ích của augmentation. Một phương pháp không cải thiện average accuracy nhưng giảm lỗi ở subgroup hiếm có thể vẫn có giá trị nếu subgroup đó quan trọng với ứng dụng.

### 2.4. Chi phí của việc chỉ công bố kết quả thuận lợi

Nếu chỉ những thí nghiệm có kết quả tích cực được công bố, literature có thể bị lệch:

- Hiệu quả trung bình của phương pháp bị ước lượng quá cao.
- Các phương pháp thất bại hoặc điều kiện không hiệu quả biến mất khỏi hồ sơ.
- Nhóm khác lặp lại thí nghiệm tốn kém mà không biết kết quả trước đó.
- Benchmark leaderboard tạo động lực tối ưu quá mức trên test set.
- Người dùng triển khai đánh giá sai rủi ro vì chỉ thấy trường hợp thành công.

## 3. Phân loại kết quả thực nghiệm

Nên phân loại kết quả theo câu hỏi và bằng chứng thay vì chỉ gắn nhãn “positive” hoặc “negative”.

| Loại kết quả | Ý nghĩa | Cách báo cáo |
| --- | --- | --- |
| Positive | Có bằng chứng ủng hộ giả thuyết/hiệu ứng | Báo effect size, uncertainty và protocol |
| Negative | Không quan sát được hiệu ứng như dự đoán hoặc phương pháp không cải thiện | Báo cả estimate, interval, power/limitations |
| Null/inconclusive | Dữ liệu chưa đủ để kết luận rõ | Nêu điều gì chưa phân biệt được |
| Mixed | Hiệu quả khác nhau theo dataset, class, seed hoặc condition | Báo từng nhóm và tương tác |
| Harmful regression | Phương pháp làm xấu metric hoặc subgroup quan trọng | Báo mức giảm và failure context |
| Replication failure | Không tái lập được kết quả đã công bố | Nêu khác biệt protocol, artifacts và uncertainty |

### 3.1. Negative result

Ví dụ: phương pháp mới đạt accuracy trung bình 84,1%, baseline đạt 84,3% trong cùng protocol. Nếu interval của chênh lệch bao gồm cả cải thiện và suy giảm có ý nghĩa thực tế, kết luận phù hợp là dữ liệu chưa cho thấy phương pháp mới tốt hơn; không khẳng định hai phương pháp tương đương.

### 3.2. Null hoặc inconclusive result

Kết quả chưa kết luận được có thể xuất phát từ độ bất định lớn. Hãy báo estimate và interval để người đọc thấy những effect sizes nào vẫn tương thích với dữ liệu.

### 3.3. Mixed result

Một phương pháp có thể cải thiện accuracy trung bình nhưng làm giảm recall ở nhóm hiếm, hoặc cải thiện một dataset nhưng giảm dataset khác. Gộp tất cả vào một average duy nhất có thể che giấu trade-off quan trọng.

### 3.4. Replication failure

Không tái lập kết quả không tự động chứng minh nghiên cứu ban đầu sai. Cần kiểm tra:

- Dataset/version/split khác nhau.
- Preprocessing hoặc label mapping khác.
- Checkpoint, hyperparameters hoặc random seeds khác.
- Hardware/framework numerical behavior.
- Evaluation metric hoặc postprocessing khác.
- Data contamination hoặc leakage trong một protocol.

Sau đó báo phần nào đã tái lập được, phần nào không và các khác biệt có thể giải thích kết quả.

## 4. Thiết kế nghiên cứu để giảm selective reporting

Selective reporting xảy ra khi chỉ chọn những kết quả thuận lợi trong nhiều lần thử nghiệm hoặc nhiều metrics. Thiết kế nghiên cứu tốt giúp giảm rủi ro này.

### 4.1. Xác định câu hỏi và primary metric

Trước khi chạy thí nghiệm chính, xác định:

- Hypothesis hoặc research question.
- Primary outcome/metric.
- Secondary metrics.
- Dataset và split.
- Baselines và ablations.
- Evaluation protocol.
- Điều kiện dừng hoặc tiêu chí chọn checkpoint.

Primary metric giúp tránh việc sau khi xem kết quả mới chọn metric nào thuận lợi nhất để báo cáo.

### 4.2. Preregister hoặc ghi protocol trước

Với nghiên cứu cần kiểm soát chặt, ghi trước giả thuyết, outcomes và phân tích dự kiến (preregistration). Trong thực hành engineering, có thể lưu experiment plan/config trước khi chạy. Preregistration không cấm khám phá thêm; nó giúp phân biệt confirmatory analysis (kiểm định giả thuyết đã định) với exploratory analysis (khám phá phát sinh sau khi xem dữ liệu).

### 4.3. Lưu mọi experiment runs

Không chỉ lưu best checkpoint. Ghi cả:

- Run ID và random seed.
- Model/config/commit hash.
- Dataset version và split.
- Hyperparameters.
- Training duration/compute budget.
- Validation/test metrics.
- Checkpoint selection rule.
- Warnings, crashes và runs bị loại cùng lý do.

Các run bị lỗi có thể không tạo kết quả khoa học, nhưng phải lưu lý do loại khỏi phân tích nếu việc loại đó ảnh hưởng cách hiểu kết quả.

### 4.4. Phân biệt validation và test

Validation được dùng tune hyperparameters, threshold, calibration hoặc model selection. Test set chỉ nên được dùng cho đánh giá cuối cùng theo protocol đã định. Nếu lặp lại việc tune dựa trên test results, test set dần trở thành validation set và kết quả cuối bị optimistic bias.

### 4.5. Multiple comparisons

Thử nhiều architectures, seeds, datasets và metrics làm tăng khả năng tình cờ thấy một kết quả “có ý nghĩa”. Cần báo số lượng comparisons và cân nhắc điều chỉnh multiple testing hoặc dùng validation/holdout mới. Không chọn duy nhất run tốt nhất trong hàng trăm runs rồi trình bày như kết quả đại diện.

## 5. Các nguồn độ bất định

Không có một loại uncertainty duy nhất. Trong machine learning, hai nhóm thường được phân biệt là aleatoric và epistemic uncertainty; ngoài ra, kết quả thực nghiệm còn có sampling uncertainty và variability do training procedure.

### 5.1. Aleatoric uncertainty

Aleatoric uncertainty đến từ tính ngẫu nhiên hoặc mơ hồ vốn có của observations. Ví dụ:

- Ảnh mờ hoặc bị che khuất khiến nhiều class đều hợp lý.
- Âm thanh có tiếng ồn nền hoặc nhiều người nói chồng lấn.
- Nhãn do con người gán không thống nhất.
- Chuỗi thời gian có nhiễu đo lường hoặc biến động ngẫu nhiên.

Thêm dữ liệu có thể giúp ước lượng phân phối tốt hơn, nhưng không nhất thiết loại bỏ được uncertainty vốn có trong observation. Một model probabilistic có thể biểu diễn aleatoric uncertainty qua output distribution hoặc variance phụ thuộc input.

### 5.2. Epistemic uncertainty

Epistemic uncertainty đến từ việc mô hình chưa biết đủ về hàm dự đoán hoặc vùng dữ liệu. Nó có thể tăng khi:

- Training data ít hoặc không đại diện.
- Input nằm ngoài training distribution.
- Model capacity/architecture không phù hợp.
- Các mô hình có dự đoán bất đồng.

Thêm dữ liệu phù hợp, cải thiện coverage hoặc thay đổi model có thể giảm phần uncertainty này. Tuy nhiên, một uncertainty estimator không tự động phát hiện mọi out-of-distribution inputs.

### 5.3. Sampling uncertainty

Sampling uncertainty là độ biến thiên do chỉ quan sát một sample hữu hạn từ population. Ví dụ, accuracy 90% trên 100 samples có uncertainty khác accuracy 90% trên 100.000 samples.

Sampling uncertainty phụ thuộc sampling design, sample size, dependence giữa observations và metric. Nếu dữ liệu có nhiều examples từ cùng một patient, user, video hoặc source, coi tất cả examples độc lập có thể làm confidence interval quá hẹp.

### 5.4. Training variability

Deep learning có thể biến thiên do:

- Random initialization.
- Data shuffling và minibatch order.
- Dropout/augmentation randomness.
- Non-deterministic kernels.
- Hyperparameter sensitivity.
- Distributed training order hoặc hardware numerical differences.

Nhiều random seeds giúp ước lượng variability của training procedure, nhưng seeds không thay thế independent test samples. Cần phân biệt variance qua seeds với uncertainty do sampling test data.

### 5.5. Distributional uncertainty

Deployment distribution có thể thay đổi theo thời gian, thiết bị, địa lý, người dùng, sensor hoặc workflow. Distribution shift có thể là covariate shift, label shift hoặc concept drift. Model có thể tự tin nhưng sai khi input rời khỏi điều kiện đã kiểm tra; vì vậy cần theo dõi drift và failure rates sau deployment.

### 5.6. Tóm tắt nguồn uncertainty

| Nguồn | Câu hỏi | Ví dụ | Cách khảo sát |
| --- | --- | --- | --- |
| Aleatoric | Bản thân observation mơ hồ đến đâu? | Noise, occlusion, ambiguous label | Probabilistic outputs, repeated measurements |
| Epistemic | Model thiếu kiến thức ở vùng nào? | Sparse data, OOD inputs | Ensembles, model disagreement, data coverage |
| Sampling | Kết quả có phụ thuộc sample hữu hạn không? | Test set nhỏ | Confidence intervals, bootstrap |
| Training | Kết quả có ổn định qua runs không? | Seed variation | Multiple seeds, report all runs |
| Distribution shift | Deployment khác evaluation ra sao? | Sensor/version drift | Temporal/domain holdouts, monitoring |

## 6. Confidence không đồng nghĩa uncertainty đã được đo đúng

Classifier thường trả softmax probabilities. Giá trị lớn nhất được gọi là confidence score, nhưng nó chỉ là xác suất được model gán theo output distribution, không mặc nhiên là xác suất prediction đúng đã được hiệu chuẩn.

### 6.1. Confidence

Với logits $z$:

$$
p(y=c\mid x)=
\frac{\exp(z_c)}
{\sum_j\exp(z_j)}.
$$

Confidence top-1:

$$
\operatorname{conf}(x)=\max_c p(y=c\mid x).
$$

Một model có thể đạt confidence 0,99 trên nhiều examples nhưng accuracy trong nhóm đó chỉ 0,85. Khi đó model overconfident.

### 6.2. Calibration

Một classifier được calibrated nếu trong nhóm predictions có confidence gần $q$, tỷ lệ dự đoán đúng cũng gần $q$. Calibration đánh giá mối quan hệ giữa confidence và empirical correctness.

Calibration không đồng nghĩa accuracy cao. Một model có thể calibrated nhưng accuracy thấp; ngược lại, model accuracy cao vẫn có thể overconfident.

### 6.3. Expected Calibration Error

Chia predictions thành $M$ bins theo confidence. Một dạng ECE:

$$
\operatorname{ECE}=
\sum_{m=1}^{M}
\frac{|B_m|}{N}
\left|
\operatorname{acc}(B_m)-
\operatorname{conf}(B_m)
\right|.
$$

Trong đó $B_m$ là tập predictions trong bin $m$, $\operatorname{acc}$ là accuracy trung bình và $\operatorname{conf}$ là confidence trung bình. ECE phụ thuộc số bins, cách chia bins và sample size; nó không phải một metric hoàn hảo hoặc một estimate không bias trong mọi điều kiện.

### 6.4. Brier score

Với multiclass probabilities $p_{ic}$ và one-hot labels $y_{ic}$:

$$
\operatorname{Brier}=
\frac1N\sum_{i=1}^{N}
\sum_{c=1}^{C}(p_{ic}-y_{ic})^2.
$$

Brier score đánh giá chất lượng probabilistic predictions và kết hợp calibration với discrimination/resolution. Cần nêu convention, vì một số định nghĩa chuẩn hóa theo số classes hoặc theo cách khác.

### 6.5. Negative log-likelihood

$$
\operatorname{NLL}=
-\frac1N\sum_{i=1}^{N}
\log p(y_i\mid x_i).
$$

NLL phạt mạnh những predictions gán xác suất rất thấp cho nhãn đúng. Nó hữu ích để đánh giá probabilistic outputs nhưng nhạy với outliers và numerical clipping.

### 6.6. Reliability diagram

Reliability diagram vẽ empirical accuracy theo confidence bins. Đường gần đường chéo biểu thị calibration tốt hơn trên các bins có dữ liệu. Cần hiển thị số samples mỗi bin hoặc histogram confidence; một bin có rất ít samples không nên được diễn giải mạnh.

### 6.7. Calibration có thể thay đổi theo domain

Temperature scaling hoặc calibration trên validation có thể cải thiện calibration trong domain đó. Khi deployment distribution đổi, calibration có thể suy giảm. Không fit calibrator trên final test set rồi báo kết quả test như independent evaluation.

## 7. Định lượng uncertainty và khoảng tin cậy

### 7.1. Confidence interval cho accuracy

Với $k$ correct predictions trong $N$ independent examples:

$$
\hat p=\frac{k}{N}.
$$

Một approximate standard error:

$$
\operatorname{SE}(\hat p)=
\sqrt{\frac{\hat p(1-\hat p)}{N}}.
$$

Khoảng $\hat p\pm1,96\,\operatorname{SE}$ là normal approximation 95% interval, nhưng có thể kém chính xác khi sample nhỏ hoặc $\hat p$ gần 0/1. Wilson interval hoặc exact binomial interval thường phù hợp hơn trong các trường hợp đó.

### 7.2. Confidence interval cho metric

Với metrics phức tạp như F1, AUROC hoặc mAP, có thể dùng bootstrap:

1. Lấy mẫu có hoàn lại từ evaluation units.
2. Tính lại metric trên mỗi bootstrap sample.
3. Lặp nhiều lần.
4. Lấy percentile interval hoặc phương pháp bootstrap interval đã chọn.

Đơn vị resampling phải phù hợp với dữ liệu. Nếu samples phụ thuộc theo patient/session/video/source, bootstrap theo group thay vì theo từng row độc lập.

### 7.3. Confidence interval qua random seeds

Nếu chạy $S$ seeds, tính metric $m_s$ cho mỗi seed:

$$
\bar m=\frac1S\sum_{s=1}^{S}m_s,
\qquad
s_m=
\sqrt{\frac{1}{S-1}
\sum_{s=1}^{S}(m_s-\bar m)^2}.
$$

Báo mean và standard deviation qua seeds; nếu dùng confidence interval cho mean, nêu phương pháp và số seeds. Với số seeds nhỏ, interval có thể rất không ổn định. Không báo mean ± std như thể đó là confidence interval 95%.

### 7.4. Paired comparisons

Khi hai models được đánh giá trên cùng examples, so sánh paired differences thường tận dụng được thông tin ghép cặp. Ví dụ, bootstrap cùng sample indices cho cả hai models rồi tính chênh lệch metric ở mỗi replicate. Không bootstrap hai models độc lập nếu mục tiêu là uncertainty của paired difference.

### 7.5. Effect size và practical significance

Không chỉ báo p-value. Báo:

- Metric difference tuyệt đối/tương đối.
- Confidence interval của difference.
- Effect size có ý nghĩa thực tế theo ứng dụng.
- Chi phí tính toán, latency hoặc memory thay đổi.

Một cải thiện 0,1 điểm phần trăm có thể không đáng đổi lấy gấp đôi inference cost; ngược lại, giảm một loại lỗi hiếm nhưng nghiêm trọng có thể có giá trị lớn dù average metric ít thay đổi.

### 7.6. Prediction interval và uncertainty interval

Prediction interval mô tả vùng giá trị có thể xảy ra cho outcome mới theo một mức coverage đã định. Confidence interval mô tả uncertainty của một parameter/estimate. Hai khái niệm này không thể thay thế nhau. Với regression/forecasting, báo coverage thực tế và interval width trên test distribution.

## 8. Phương pháp ước lượng uncertainty

Phương pháp cần được chọn theo uncertainty muốn đo, chi phí tính toán và task.

### 8.1. Predictive distribution

Model probabilistic dự đoán phân phối $p(y\mid x)$ thay vì chỉ một point estimate. Với regression Gaussian:

$$
y\mid x\sim\mathcal N(\mu_\theta(x),\sigma_\theta^2(x)).
$$

$\mu_\theta(x)$ là mean prediction; $\sigma_\theta^2(x)$ biểu diễn conditional variance theo giả định mô hình. Nếu model học variance theo input, nó có thể mô tả heteroscedastic aleatoric uncertainty.

### 8.2. Deep ensembles

Train nhiều models với initialization/data order khác nhau, sau đó tổng hợp predictions. Với regression, có thể tính:

$$
\bar\mu(x)=\frac1K\sum_{k=1}^{K}\mu_k(x),
$$

và disagreement giữa models:

$$
V_{\mathrm{ensemble}}(x)=
\frac1K\sum_{k=1}^{K}
(\mu_k(x)-\bar\mu(x))^2.
$$

Disagreement có thể phản ánh epistemic uncertainty, nhưng không phải một certificate rằng input OOD hay prediction sai. Ensemble tốn inference compute/memory hơn một model đơn nếu chạy mọi members.

### 8.3. Monte Carlo dropout

Giữ dropout hoạt động khi inference và lấy nhiều stochastic forward passes. Variability giữa predictions được dùng làm uncertainty proxy. Cần kiểm soát các stochastic layers khác và mô tả số passes; cách này có thể kém calibration nếu dropout assumptions không phù hợp.

### 8.4. Test-time augmentation

Chạy model trên nhiều transformed views của cùng input, rồi tổng hợp predictions. Disagreement giữa views có thể chỉ ra sensitivity với transformations. TTA tăng inference latency và không đảm bảo uncertainty estimate đầy đủ.

### 8.5. Conformal prediction

Conformal prediction xây prediction sets hoặc intervals với coverage guarantee marginal dưới exchangeability assumptions và một calibration set phù hợp. Ví dụ, classification có thể trả một set classes thay vì một class duy nhất. Guarantee không tự động áp dụng dưới arbitrary distribution shift; cần kiểm tra assumptions và coverage theo subgroup.

### 8.6. OOD scores

Các tín hiệu như maximum softmax probability, energy score, embedding distance hoặc ensemble disagreement có thể dùng để xếp hạng mức độ khác thường. Chúng cần được đánh giá trên in-distribution và OOD test sets đã định nghĩa; không có một threshold phổ quát cho mọi model/domain.

### 8.7. So sánh phương pháp

| Method | Uncertainty signal | Chi phí/giới hạn |
| --- | --- | --- |
| Predictive distribution | Conditional output variance/distribution | Phụ thuộc likelihood assumptions |
| Deep ensemble | Disagreement giữa models | Nhiều models và inference cost |
| MC dropout | Variability qua stochastic passes | Nhiều forward passes, calibration phụ thuộc setup |
| Test-time augmentation | Sensitivity qua transformed inputs | Tăng latency, chỉ đo các transforms đã chọn |
| Conformal prediction | Prediction set/interval coverage | Cần calibration data và exchangeability assumptions |
| OOD score | Mức khác thường theo score | Threshold/domain dependent, không phải proof |

## 9. Ghi nhận và phân tích trường hợp mô hình thất bại

Failure analysis cần có cấu trúc. Không chỉ đưa một vài ảnh ví dụ đẹp/xấu mà không nói cách chọn chúng.

### 9.1. Phân loại failure

Một taxonomy thực dụng:

- **Data failures:** nhãn sai, thiếu dữ liệu, duplicates, corrupted samples, preprocessing errors.
- **Model failures:** underfitting, overfitting, capacity limit, unstable optimization.
- **Evaluation failures:** metric không phù hợp, split leakage, threshold mismatch, test contamination.
- **Distribution failures:** domain shift, covariate shift, rare conditions, new devices.
- **Operational failures:** timeout, OOM, latency spikes, malformed input, dependency/version mismatch.
- **Human/process failures:** annotation disagreement, unclear escalation, operator overreliance.

### 9.2. Phân tích theo subgroup

Chia kết quả theo nhóm có ý nghĩa và hợp pháp đối với task, ví dụ:

- Thiết bị/sensor hoặc điều kiện thu thập.
- Loại môi trường, resolution hoặc chất lượng tín hiệu.
- Class frequency và rare classes.
- Sequence length hoặc missingness pattern.
- Graph size, degree distribution hoặc node types.
- Site/time period/domain.

Không chỉ báo average. Một model có thể tốt tổng thể nhưng thất bại có hệ thống trên một subgroup. Khi subgroup sample nhỏ, phải báo sample count và uncertainty; tránh kết luận mạnh từ vài observations.

### 9.3. Confusion matrix

Confusion matrix giúp thấy class pairs thường bị nhầm. Báo normalized/absolute counts và class support. Với class imbalance, accuracy tổng có thể che giấu recall thấp của lớp hiếm; bổ sung macro-F1, per-class recall hoặc task-specific metrics.

### 9.4. Error severity

Không phải mọi lỗi có tác động như nhau. Phân loại theo severity/impact trong bối cảnh ứng dụng:

- Lỗi có thể sửa dễ dàng.
- Lỗi gây chậm workflow hoặc cần human review.
- Lỗi dẫn đến quyết định sai có hậu quả lớn.
- Lỗi khó phát hiện hoặc lặp lại có hệ thống.

Severity rubric phải được định nghĩa trước hoặc giải thích rõ, tránh gán mức độ sau khi xem kết quả chỉ để làm nổi bật một narrative.

### 9.5. Failure case record

Mỗi case nên lưu:

1. Sample ID đã pseudonymize hoặc reference an toàn.
2. Ground truth và nguồn xác minh.
3. Model prediction, confidence và uncertainty signals.
4. Input context/preprocessing/model version.
5. Failure category và severity.
6. Điều kiện gây lỗi (nếu xác định được).
7. Cách phát hiện và khả năng khắc phục.
8. Giới hạn quyền truy cập/riêng tư đối với sample.

Không đưa dữ liệu cá nhân, bí mật thương mại hoặc raw inputs nhạy cảm vào public artifacts nếu không có cơ sở và quyền chia sẻ phù hợp. Có thể dùng synthetic/redacted examples hoặc aggregate statistics.

### 9.6. Không cherry-pick failure examples

Nếu đưa ví dụ minh họa, mô tả quy tắc chọn (random sample, worst errors, category-based sample hoặc case được người dùng báo cáo). Nếu chỉ chọn các ví dụ nổi bật, nói rõ chúng không đại diện cho toàn bộ error distribution.

### 9.7. Failure rate và denominator

Khi báo failure rate, ghi rõ denominator: toàn bộ requests, samples clean-correct, valid inputs, subgroup members hay requests không timeout. Tách model errors khỏi invalid inputs, infrastructure failures và abstentions.

## 10. Distribution shift và giới hạn tổng quát hóa

### 10.1. Covariate shift

Input distribution thay đổi:

$$
p_{\mathrm{train}}(x)\ne p_{\mathrm{deploy}}(x),
$$

trong khi quan hệ $p(y\mid x)$ được giả định gần ổn định. Ví dụ camera mới tạo màu sắc/resolution khác.

### 10.2. Label shift

Phân phối labels thay đổi:

$$
p_{\mathrm{train}}(y)\ne p_{\mathrm{deploy}}(y),
$$

trong khi class-conditional input distributions được giả định gần ổn định. Ví dụ tỷ lệ class trong production khác benchmark.

### 10.3. Concept drift

Quan hệ giữa inputs và labels thay đổi theo thời gian:

$$
p_{\mathrm{train}}(y\mid x)\ne
p_{\mathrm{deploy}}(y\mid x).
$$

Ví dụ hành vi người dùng, quy trình sản xuất hoặc định nghĩa nhãn thay đổi. Concept drift có thể khiến model suy giảm dù input statistics nhìn bề ngoài không đổi nhiều.

### 10.4. Temporal và domain holdouts

Để kiểm tra generalization:

- Hold out time periods tương lai.
- Hold out sites/devices/sources.
- Hold out users/groups để tránh leakage qua repeated entities.
- Stress test corruption/noise hợp lý với deployment.
- Đánh giá trên rare conditions có ý nghĩa.

Random split có thể quá lạc quan nếu các samples gần trùng lặp hoặc cùng entity xuất hiện trong cả train/test.

### 10.5. OOD evaluation

Định nghĩa rõ OOD so với training distribution theo dimension nào: semantic classes mới, sensor domain mới, corruption, sequence regime hoặc graph structure. Báo detection AUROC/AUPRC, false positive rate tại operating point và coverage/error trade-off nếu dùng abstention. OOD benchmark không đại diện mọi possible shifts.

### 10.6. Monitoring sau triển khai

Theo dõi:

- Input/data drift và missingness.
- Prediction distribution và confidence.
- Error rates khi có labels trễ.
- Calibration theo thời gian/domain.
- Subgroup performance.
- Latency, timeout, OOM và fallback/abstention rates.

Monitoring phải có ownership, alert thresholds và quy trình phản hồi. Không chỉ thu thập dashboard mà không có hành động khi metric suy giảm.

## 11. Ví dụ tính toán và code phân tích uncertainty

### 11.1. Ví dụ confidence interval cho accuracy

Giả sử model phân loại đúng 920 trên 1.000 independent test examples:

$$
\hat p=\frac{920}{1000}=0,92.
$$

Approximate standard error:

$$
\operatorname{SE}=
\sqrt{\frac{0,92(1-0,92)}{1000}}
\approx0,00858.
$$

Normal approximation 95% interval:

$$
0,92\pm1,96(0,00858)
\approx[0,903;0,937].
$$

Đây là minh họa normal approximation. Khi báo cáo chính thức, nên cân nhắc Wilson/exact interval và kiểm tra giả định độc lập của examples.

### 11.2. Bootstrap confidence interval cho metric

~~~python
import numpy as np


def bootstrap_metric_ci(
    y_true,
    y_pred,
    metric_fn,
    n_bootstrap=2000,
    confidence=0.95,
    seed=0,
):
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have equal length")
    if len(y_true) == 0:
        raise ValueError("evaluation data must not be empty")

    rng = np.random.default_rng(seed)
    n = len(y_true)
    estimates = []

    for _ in range(n_bootstrap):
        indices = rng.integers(0, n, size=n)
        estimates.append(
            metric_fn(y_true[indices], y_pred[indices])
        )

    alpha = 1.0 - confidence
    lower, upper = np.quantile(
        estimates,
        [alpha / 2.0, 1.0 - alpha / 2.0],
    )
    return {
        "estimate": float(metric_fn(y_true, y_pred)),
        "lower": float(lower),
        "upper": float(upper),
        "confidence": confidence,
        "bootstrap_samples": n_bootstrap,
    }
~~~

Đây là percentile bootstrap cho metric trên examples được giả định độc lập và identically sampled. Với repeated measurements, multiple rows trên cùng entity hoặc temporal dependence, cần bootstrap theo groups/blocks phù hợp. Metric function phải xử lý được class-absent bootstrap samples (ví dụ F1/AUROC có thể undefined ở một replicate); cần định nghĩa policy rõ thay vì âm thầm bỏ các replicate khó.

### 11.3. Paired bootstrap cho chênh lệch hai models

~~~python
import numpy as np


def paired_bootstrap_difference(
    y_true,
    pred_a,
    pred_b,
    metric_fn,
    n_bootstrap=2000,
    confidence=0.95,
    seed=0,
):
    y_true = np.asarray(y_true)
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)
    if not (len(y_true) == len(pred_a) == len(pred_b)):
        raise ValueError("all arrays must have equal length")

    rng = np.random.default_rng(seed)
    n = len(y_true)
    differences = []
    for _ in range(n_bootstrap):
        indices = rng.integers(0, n, size=n)
        score_a = metric_fn(y_true[indices], pred_a[indices])
        score_b = metric_fn(y_true[indices], pred_b[indices])
        differences.append(score_b - score_a)

    alpha = 1.0 - confidence
    lower, upper = np.quantile(
        differences,
        [alpha / 2.0, 1.0 - alpha / 2.0],
    )
    return {
        "difference_b_minus_a": float(
            metric_fn(y_true, pred_b) - metric_fn(y_true, pred_a)
        ),
        "lower": float(lower),
        "upper": float(upper),
        "confidence": confidence,
    }
~~~

Hai models được đánh giá trên cùng resampled indices nên giữ paired structure. Nếu interval của difference bao gồm 0, dữ liệu chưa cho thấy chênh lệch rõ theo interval này; điều đó không chứng minh hai models tương đương.

### 11.4. Tính ECE cơ bản

~~~python
import torch


def expected_calibration_error(
    probabilities,
    labels,
    n_bins=15,
):
    confidence, predictions = probabilities.max(dim=1)
    correct = predictions.eq(labels).float()
    bin_edges = torch.linspace(
        0.0, 1.0, n_bins + 1,
        device=probabilities.device,
    )
    ece = torch.zeros(
        (), device=probabilities.device
    )

    for index in range(n_bins):
        lower = bin_edges[index]
        upper = bin_edges[index + 1]
        if index == 0:
            mask = (confidence >= lower) & (confidence <= upper)
        else:
            mask = (confidence > lower) & (confidence <= upper)
        if mask.any():
            bin_accuracy = correct[mask].mean()
            bin_confidence = confidence[mask].mean()
            ece += mask.float().mean() * (
                bin_accuracy - bin_confidence
            ).abs()
    return ece
~~~

Hàm giả định probabilities đã là normalized class probabilities và labels là class indices. ECE phụ thuộc binning; khi so sánh models, giữ số bins và binning rule cố định, đồng thời báo reliability diagram và bin counts.

### 11.5. Tổng hợp metrics qua seeds

~~~python
import numpy as np


def summarize_seed_metrics(values):
    values = np.asarray(values, dtype=float)
    if values.size < 2:
        raise ValueError("at least two seeds are required")
    return {
        "n_seeds": int(values.size),
        "mean": float(values.mean()),
        "std": float(values.std(ddof=1)),
        "min": float(values.min()),
        "max": float(values.max()),
    }
~~~

Báo cáo tất cả seed-level values nếu có thể, không chỉ summary. Mean ± standard deviation mô tả variability giữa seeds; nó không phải interval cho generalization trên population.

## 12. Công bố kết quả âm một cách chính xác

### 12.1. Báo estimate trước diễn giải

Một báo cáo rõ ràng nêu:

1. Metric của baseline và proposed method.
2. Chênh lệch tuyệt đối và relative difference nếu hữu ích.
3. Confidence interval hoặc variability.
4. Sample size, number of seeds và protocol.
5. Chi phí compute/latency/memory.
6. Kết luận giới hạn trong conditions đã thử.

### 12.2. Ví dụ câu kết luận phù hợp

Giả sử method mới tăng accuracy trung bình 0,2 điểm phần trăm, nhưng paired 95% interval của difference là [-0,3; 0,7] điểm phần trăm. Cách diễn giải phù hợp:

> Trong protocol này, chưa quan sát được bằng chứng rõ rằng phương pháp mới cải thiện accuracy so với baseline. Ước lượng chênh lệch là +0,2 điểm phần trăm; interval còn tương thích với cả suy giảm nhỏ lẫn cải thiện vừa phải. Cần thêm dữ liệu hoặc thí nghiệm có power phù hợp để phân biệt các khả năng này.

Không viết “hai phương pháp giống hệt nhau” hoặc “phương pháp mới không có tác dụng” chỉ dựa trên việc interval chứa 0.

### 12.3. Equivalence và non-inferiority

Nếu câu hỏi là liệu hai phương pháp có đủ gần nhau về mặt thực tế hay không, định nghĩa trước equivalence margin $\Delta$:

$$
-\Delta < \theta_B-\theta_A < \Delta.
$$

Equivalence testing cần interval/test phù hợp để hỗ trợ kết luận chênh lệch nằm trong margin. Non-inferiority kiểm tra liệu phương pháp mới không kém baseline quá một margin đã định. Cả hai đòi hỏi margin có lý do thực tế và được xác định trước khi xem kết quả; không suy ra equivalence từ p-value không significant.

### 12.4. Báo thí nghiệm không đạt

Nếu training diverged, OOM hoặc không hội tụ, ghi config và compute budget đã dùng, điểm dừng và lỗi quan sát được, các lần thử/điều chỉnh đã thực hiện, điều kiện tái hiện nếu biết và những gì chưa thể kết luận.

Không trình bày crash do bug như bằng chứng khoa học rằng phương pháp không hiệu quả. Phân biệt implementation failure với evidence about method.

### 12.5. Báo nhiều metrics

Nếu method tăng accuracy nhưng giảm calibration, latency hoặc subgroup recall, trình bày trade-off. Không chỉ chọn metric có kết quả thuận lợi nhất. Primary metric có thể dẫn narrative, nhưng secondary metrics và harms liên quan vẫn phải được báo cáo.

## 13. Reproducibility và artifacts nghiên cứu

Một kết quả chỉ hữu ích lâu dài nếu người khác có đủ thông tin để kiểm tra và tái lập trong điều kiện hợp lý.

### 13.1. Thông tin cần ghi

- Model architecture và parameter count.
- Dataset name/version, source, license và preprocessing.
- Split definition, grouping rules và deduplication.
- Hyperparameters, optimizer, scheduler, batch size và epochs.
- Random seeds và deterministic settings.
- Framework, library, driver và hardware versions.
- Checkpoint selection rule và early stopping.
- Metrics, aggregation và uncertainty method.
- Compute budget, training/inference time và failures.

### 13.2. Code và configuration

Khi có thể chia sẻ, cung cấp:

- Training/evaluation scripts.
- Config files và environment specification.
- Data preparation instructions.
- Checkpoint hoặc model weights nếu license cho phép.
- Evaluation scripts và expected output format.
- Experiment logs và random seeds.

Nếu không thể chia sẻ code/data vì privacy, licensing hoặc security, mô tả giới hạn và cung cấp thông tin thay thế đủ để đánh giá phương pháp.

### 13.3. Dataset documentation

Ghi nguồn dữ liệu, cách thu thập, consent/legal basis phù hợp, annotation protocol, class definitions, known gaps, duplicates, missingness và restrictions. Không chỉ mô tả số lượng rows/images; cần giải thích dữ liệu đại diện cho population/use case nào.

### 13.4. Model documentation

Một model card hoặc model report nên nêu:

- Intended use và out-of-scope use.
- Training/evaluation data.
- Performance tổng thể và subgroup.
- Calibration/uncertainty behavior.
- Failure modes và known limitations.
- Robustness/OOD evaluation.
- Hardware/runtime và resource requirements.
- Human oversight, escalation và fallback behavior.

### 13.5. Versioning và provenance

Gắn kết quả với immutable identifiers: code commit, config hash, dataset version, checkpoint hash và environment version. Nếu checkpoint được cập nhật, báo version mới và đánh giá regression thay vì âm thầm thay artifacts.

### 13.6. Reproducibility không luôn có nghĩa bitwise identity

GPU kernels, distributed execution, framework versions và hardware có thể gây non-determinism. Nêu mức tái lập mong đợi: bitwise deterministic, metric reproducibility trong tolerance hoặc trend reproducibility. Nếu không thể tái tạo đúng từng bit, vẫn có thể đánh giá độ ổn định thống kê.

## 14. Responsible reporting và quyền riêng tư

Failure analysis có thể liên quan đến dữ liệu nhạy cảm, người dùng hoặc tổ chức. Trách nhiệm nghiên cứu bao gồm cả cách lưu, chia sẻ và diễn giải artifacts.

### 14.1. Data minimization

Chỉ thu thập và giữ dữ liệu cần thiết cho mục tiêu nghiên cứu. Hạn chế raw personal data trong logs, screenshots và failure examples. Dùng pseudonymous IDs, redaction hoặc aggregate statistics khi có thể.

### 14.2. Consent, license và access control

Kiểm tra quyền sử dụng dữ liệu, điều kiện chia sẻ và mục đích xử lý. Một dataset có thể được dùng cho nghiên cứu nội bộ nhưng không được public hoặc dùng cho mục đích khác. Ghi rõ access restrictions.

### 14.3. Tránh tiết lộ qua artifacts

Checkpoint, logs, embeddings và sample IDs đôi khi có thể chứa hoặc làm lộ thông tin. Trước khi public, kiểm tra metadata, training samples, credentials, internal paths và personally identifiable information.

### 14.4. Subgroup analysis có trách nhiệm

Chọn subgroup variables có lý do liên quan đến task, fairness hoặc safety; tránh suy đoán sensitive attributes từ dữ liệu không phù hợp. Báo sample counts, uncertainty và giới hạn đại diện. Không kết luận về một population chỉ từ subgroup nhỏ hoặc biased.

### 14.5. Human review và escalation

Nếu model được dùng trong quyết định có tác động lớn, báo quy trình human review, override, appeal hoặc fallback. Không diễn giải confidence cao thành lý do bỏ qua chuyên môn con người trong các tình huống ngoài phạm vi validation.

### 14.6. Không che giấu failure có tác động

Nếu phát hiện failure mode có thể gây hại hoặc dẫn đến misuse, cần thông báo theo quy trình tổ chức/đơn vị triển khai phù hợp. Công bố công khai cần cân bằng tính minh bạch với quyền riêng tư, bảo mật và nguy cơ khuếch đại tác hại.

## 15. Cấu trúc báo cáo kết quả nghiên cứu

Một báo cáo ngắn nhưng đủ minh bạch có thể theo cấu trúc:

### 15.1. Research question và hypothesis

Nêu câu hỏi, giả thuyết, phạm vi và primary outcome. Phân biệt giả thuyết định trước với phân tích khám phá.

### 15.2. Data và protocol

Mô tả dataset/version, split, sample counts, preprocessing, exclusion rules, baselines và evaluation conditions.

### 15.3. Model và training

Ghi architecture, checkpoint, hyperparameters, seeds, optimizer, compute budget và model selection.

### 15.4. Results

Báo primary/secondary metrics, sample sizes, mean/variance hoặc confidence intervals, paired differences và practical effect sizes. Hiển thị cả kết quả âm/mixed.

### 15.5. Failure analysis

Báo confusion matrix, subgroup metrics, representative failure categories, severity và cách chọn examples. Phân biệt data/model/evaluation/operational failures.

### 15.6. Uncertainty and calibration

Mô tả uncertainty method, calibration metrics/plots, prediction intervals hoặc OOD tests và assumptions.

### 15.7. Limitations

Nêu domain chưa kiểm tra, subgroup sample nhỏ, data restrictions, compute limits, uncertainty estimator assumptions và những kết luận chưa thể rút ra.

### 15.8. Artifacts

Liệt kê code/config/checkpoint/data documentation, version hashes và điều kiện truy cập/reuse.

### 15.9. Bảng kết quả tối thiểu

| Method | Dataset/split | Metric | Mean/estimate | Uncertainty | Compute/resource |
| --- | --- | --- | ---: | --- | --- |
| Baseline | Test v1 | Accuracy |  |  |  |
| Proposed | Test v1 | Accuracy |  |  |  |
| Baseline | Test v1 | Calibration |  |  |  |
| Proposed | Test v1 | Calibration |  |  |  |
| Baseline | Test v1 | Latency/memory |  |  |  |
| Proposed | Test v1 | Latency/memory |  |  |  |

Điền sample counts và number of seeds trong caption/notes. Không để trống uncertainty column nếu metric không có interval; ghi rõ phương pháp nào được dùng hoặc vì sao không ước lượng.

## 16. Case study: phương pháp mới không cải thiện benchmark

Một nhóm nghiên cứu đề xuất loss mới cho image classifier. Hypothesis ban đầu là loss sẽ cải thiện macro-F1 trên dataset mất cân bằng. Nhóm so sánh với cross-entropy baseline.

### 16.1. Thiết kế thí nghiệm

- Cố định dataset version, train/validation/test splits và preprocessing.
- Dùng cùng student architecture, optimizer family và training budget.
- Chọn macro-F1 làm primary metric vì class imbalance.
- Ghi accuracy, per-class recall, calibration và inference cost làm secondary metrics.
- Chạy nhiều random seeds cho mỗi method.
- Dùng validation để tune hyperparameters và chỉ dùng test theo protocol cuối.

### 16.2. Kết quả giả định

Giả sử kết quả trung bình qua 5 seeds:

| Metric | Baseline | Loss mới |
| --- | ---: | ---: |
| Accuracy | 91,2% | 91,4% |
| Macro-F1 | 78,5% | 78,6% |
| Rare-class recall | 62,0% | 59,5% |
| ECE | 0,041 | 0,067 |
| Inference latency | 8,0 ms | 8,1 ms |

Các số liệu là giả định minh họa, không phải kết quả của một nghiên cứu thật. Dù accuracy và macro-F1 tăng nhẹ, rare-class recall giảm và ECE xấu đi.

### 16.3. Phân tích uncertainty

Nhóm cần báo từng seed, mean/std, paired confidence interval cho macro-F1 difference và rare-class recall difference. Nếu interval rộng, chưa đủ bằng chứng rằng mức tăng 0,1 điểm phần trăm là ổn định. ECE cũng cần báo binning rule và reliability diagram.

### 16.4. Failure analysis

Kiểm tra rare-class confusion matrix, sample counts, annotation quality và conditions của các lỗi mới. Xác định lỗi tập trung ở một device/domain hay do label ambiguity. Không chỉ đưa vài samples minh họa rồi kết luận nguyên nhân đã được chứng minh.

### 16.5. Cách công bố

Kết luận có trách nhiệm có thể nêu: loss mới không cho thấy cải thiện macro-F1 rõ ràng trong protocol này; một số metric phụ, đặc biệt rare-class recall và calibration, có xu hướng xấu đi. Cần thêm nghiên cứu để xác định liệu thay đổi này ổn định và nguyên nhân thuộc loss, hyperparameters hay subgroup coverage.

### 16.6. Điều nhóm không nên làm

- Chỉ báo accuracy vì metric này tăng.
- Bỏ seed có kết quả thấp mà không có exclusion rule định trước.
- Chỉ chọn checkpoint tốt nhất của loss mới và checkpoint trung bình của baseline.
- Dùng test set để tune threshold sau khi thấy rare-class failures.
- Khẳng định loss mới “tốt hơn” chỉ từ chênh lệch 0,1 điểm phần trăm.

## 17. Power, sample size và diễn giải kiểm định

### 17.1. Statistical power

Statistical power là xác suất một kiểm định phát hiện effect khi effect thực sự tồn tại ở mức đã giả định. Power phụ thuộc effect size, sample size, variability, significance level và test design.

Một nghiên cứu power thấp có thể không phát hiện effect có ý nghĩa thực tế. Vì vậy, kết quả không significant có thể là inconclusive thay vì bằng chứng phương pháp không hiệu quả.

### 17.2. Minimum detectable effect

Trước khi thu thập dữ liệu, xác định effect size nhỏ nhất có ý nghĩa thực tế (minimum practically important effect). Dùng nó để lập kế hoạch sample size/power khi có thể. Effect size cần xuất phát từ ứng dụng hoặc chi phí lỗi, không chọn tùy tiện sau khi xem kết quả.

### 17.3. Sample size phải tính theo independent units

1.000 frames từ 10 videos không tương đương 1.000 independent videos. Nếu các observations tương quan trong cùng group, effective sample size nhỏ hơn số rows. Split/bootstrap/CI cần tôn trọng grouping structure.

### 17.4. p-value không phải xác suất giả thuyết đúng

p-value là xác suất quan sát dữ liệu ít nhất cực đoan như dữ liệu đã thấy dưới giả thuyết null và assumptions của test. Nó không phải xác suất null hypothesis đúng, không đo effect size và không nói kết quả có ý nghĩa thực tế.

### 17.5. Không dùng threshold 0,05 như cổng chân lý

Diễn giải nên kết hợp estimate, interval, prior assumptions, design quality và practical impact. Một p-value 0,049 không tự nhiên tạo ra một discovery mạnh hơn p-value 0,051.

### 17.6. Multiple testing và exploratory findings

Khi thử nhiều metrics/subgroups/hyperparameters, báo rõ số lượng analyses và cách kiểm soát false discoveries nếu có. Exploratory findings hữu ích để tạo giả thuyết mới, nhưng nên được xác nhận trên independent data hoặc study tiếp theo.

## 18. Các lỗi thường gặp

1. **Chỉ công bố positive results:** tạo publication bias và làm hiệu quả phương pháp bị ước lượng quá cao.
2. **Gọi p-value không significant là không có effect:** bỏ qua power và interval.
3. **Nhầm mean ± std với confidence interval:** hai đại lượng mô tả uncertainty khác nhau.
4. **Chỉ chạy một random seed:** không thấy training variability.
5. **Chọn best seed:** tạo optimistic estimate và che giấu độ bất ổn.
6. **Bỏ runs thất bại mà không ghi lý do:** làm sai lệch hồ sơ thực nghiệm.
7. **Tune trên test set:** test contamination khiến final score không còn độc lập.
8. **Chọn primary metric sau khi xem kết quả:** tăng selective reporting.
9. **Thử nhiều comparisons mà không báo:** tăng false positive risk.
10. **Báo p-value mà không có effect size:** người đọc không biết mức tác động thực tế.
11. **Bootstrap theo rows khi dữ liệu có group dependence:** interval có thể quá hẹp.
12. **Bootstrap hai models độc lập khi so sánh paired samples:** bỏ mất paired structure.
13. **Dùng ECE mà không ghi binning:** metric không thể so sánh.
14. **Coi softmax confidence là calibrated probability:** confidence cao có thể sai.
15. **Nhầm aleatoric với epistemic uncertainty:** chọn sai biện pháp giảm uncertainty.
16. **Coi ensemble disagreement là proof of OOD:** disagreement chỉ là signal cần đánh giá.
17. **Bỏ qua subgroup metrics:** average score che giấu failure có hệ thống.
18. **Cherry-pick failure examples:** minh họa không đại diện bị trình bày như pattern phổ biến.
19. **Không ghi denominator của failure rate:** metric khó diễn giải và tái lập.
20. **Gộp implementation crash với method failure:** không phân biệt bug với bằng chứng về phương pháp.
21. **Bỏ qua data leakage/duplicates:** test score bị optimistic.
22. **Dùng random split cho dữ liệu temporal/grouped không phù hợp:** đánh giá generalization quá lạc quan.
23. **Suy rộng từ một dataset sang mọi domain:** vượt quá phạm vi evidence.
24. **Không báo calibration/uncertainty:** chỉ biết accuracy mà không biết confidence reliability.
25. **Không mô tả OOD conditions:** không rõ model đã được stress test ở đâu.
26. **Báo model card thiếu limitations:** người dùng không biết out-of-scope cases.
27. **Public raw failure examples chứa thông tin nhạy cảm:** vi phạm privacy/license.
28. **Báo compute không đầy đủ:** bỏ qua số runs, teacher/ensemble cost hoặc hyperparameter search.
29. **Coi reproducibility là bitwise identity duy nhất:** bỏ qua metric-level reproducibility và numerical nondeterminism.
30. **Không có monitoring/fallback plan:** failure sau deployment không được phát hiện hoặc xử lý.

## 19. Bài tập tự luyện

### Bài A — Negative result

Một phương pháp mới đạt accuracy 90,2%, baseline 90,1%. Confidence interval 95% của difference là [-0,4; 0,6] điểm phần trăm. Viết kết luận phù hợp và nêu điều không thể kết luận.

### Bài B — Sampling uncertainty

Model đúng 920 trên 1.000 independent examples. Tính accuracy và approximate standard error theo công thức trong bài.

### Bài C — Training variability

Một model chạy 5 seeds có accuracy [88, 89, 87, 90, 86]%. Tính mean và sample standard deviation (có thể làm tròn). Mean ± std có phải 95% confidence interval không?

### Bài D — Paired comparison

Hai classifiers được đánh giá trên cùng test examples. Vì sao paired bootstrap resample cùng indices cho hai models? Điều gì mất đi nếu resample độc lập?

### Bài E — Uncertainty type

Ảnh bị motion blur khiến nhãn khó phân biệt ngay cả với người chuyên môn. Đây gần với loại uncertainty nào? Nếu model chưa từng thấy loại camera này, nguồn uncertainty nào có thể tăng thêm?

### Bài F — Calibration

Một model có confidence trung bình 0,95 trên một bin nhưng accuracy trong bin là 0,80. Điều này gợi ý gì? Nêu một cách trực quan để kiểm tra calibration.

### Bài G — Failure analysis

Average accuracy là 94%, nhưng recall của rare class là 52%. Nêu các phân tích và thông tin cần báo trước khi kết luận model phù hợp triển khai.

### Bài H — Distribution shift

Model được train và test bằng random split từ dữ liệu của cùng các camera. Khi triển khai camera mới, performance giảm. Vì sao random split có thể đánh giá quá lạc quan? Đề xuất evaluation split phù hợp hơn.

### Bài I — Equivalence

Một nghiên cứu muốn kết luận hai methods tương đương trong margin ±0,5 điểm phần trăm. Vì sao p-value lớn hơn 0,05 trong kiểm định khác biệt không đủ để kết luận equivalence?

### Đáp án tự đối chiếu

**A.** Chênh lệch ước lượng là +0,1 điểm phần trăm; interval vẫn tương thích với giảm 0,4 đến tăng 0,6 điểm. Chưa có bằng chứng rõ về cải thiện; cũng không thể kết luận hai methods tương đương hoặc chắc chắn không có effect.

**B.** Accuracy $=920/1000=0,92$ (92%). Standard error $\sqrt{0,92(0,08)/1000}\approx0,00858$, tức khoảng 0,858 điểm phần trăm.

**C.** Mean $=88\%$. Sample standard deviation xấp xỉ 1,58 điểm phần trăm. Mean ± std mô tả dispersion qua 5 seeds, không phải 95% confidence interval.

**D.** Resample cùng indices giữ việc mỗi sample được đánh giá bởi cả hai models, từ đó ước lượng distribution của paired difference. Resample độc lập phá pairing và thêm sampling noise không cần thiết.

**E.** Motion blur/ambiguous image gần với aleatoric uncertainty. Camera chưa từng thấy có thể làm tăng epistemic uncertainty hoặc tạo distribution shift.

**F.** Model overconfident trong bin: confidence 95% nhưng empirical accuracy 80%. Dùng reliability diagram hoặc ECE với bin counts để kiểm tra calibration trên evaluation set độc lập.

**G.** Báo rare-class support, per-class precision/recall/F1, confusion matrix, confidence intervals, subgroup/domain conditions, error severity và threshold. Xem annotation quality, failure samples và yêu cầu ứng dụng trước khi kết luận.

**H.** Frames/samples từ cùng camera có thể tương quan và xuất hiện ở cả train/test, khiến model tận dụng camera-specific patterns. Hold out toàn bộ camera/site hoặc thời gian/đơn vị thu thập để đo generalization sang source mới.

**I.** Không bác bỏ null difference không chứng minh difference nằm trong equivalence margin. Cần equivalence test/interval được thiết kế để xác nhận toàn bộ effect interval nằm trong [-0,5; +0,5] theo protocol đã định.

## 20. Checklist công bố kết quả, uncertainty và failures

- [ ] Nêu research question, hypothesis và primary metric trước evaluation.
- [ ] Phân biệt confirmatory và exploratory analyses.
- [ ] Công bố positive, negative, null, mixed và harmful results.
- [ ] Ghi mọi runs, seeds, failures và exclusion reasons.
- [ ] Tách training variability khỏi sampling uncertainty.
- [ ] Báo sample size và independent sampling unit.
- [ ] Báo estimate, effect size và confidence interval phù hợp.
- [ ] Không diễn giải p-value như xác suất hypothesis đúng.
- [ ] Không kết luận equivalence từ non-significant difference.
- [ ] Báo multiple comparisons và cách kiểm soát nếu áp dụng.
- [ ] Đánh giá calibration bằng metrics/plots và binning rule rõ.
- [ ] Phân biệt aleatoric, epistemic và distributional uncertainty.
- [ ] Báo subgroup metrics, support và uncertainty.
- [ ] Ghi failure taxonomy, denominator và severity.
- [ ] Mô tả cách chọn representative failure examples.
- [ ] Kiểm tra leakage, duplicates và temporal/group splits.
- [ ] Định nghĩa OOD/shift conditions đã thử.
- [ ] Nêu limitations và out-of-scope uses.
- [ ] Chia sẻ code/config/artifacts theo quyền và license.
- [ ] Bảo vệ privacy trong logs, checkpoints và failure examples.
- [ ] Gắn kết quả với version hashes và compute budget.
- [ ] Có monitoring, escalation và fallback plan khi triển khai.

**Kết luận:** Công bố kết quả âm và các trường hợp mô hình thất bại là một phần của bằng chứng khoa học, không phải phần phụ cần giấu đi. Uncertainty phải được phân loại và định lượng đúng nguồn; confidence cần được kiểm tra calibration; kết quả cần có effect size, interval, seed variability và subgroup analysis. Failure cases phải có denominator, cách chọn và bối cảnh, đồng thời tôn trọng privacy và quyền sử dụng dữ liệu. Trong **AI_DEEP_LEARNING**, một báo cáo có trách nhiệm giúp người đọc hiểu không chỉ mô hình làm được gì mà còn khi nào nó không đáng tin, mức độ chắc chắn của kết luận và những giới hạn chưa được kiểm tra.
