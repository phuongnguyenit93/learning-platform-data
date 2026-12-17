# Theo dõi data drift, chất lượng đầu ra và suy giảm hiệu năng

Một mô hình chạy tốt trên tập kiểm thử chưa chắc tiếp tục hoạt động tốt sau khi triển khai. Nguồn dữ liệu có thể thay đổi, hệ thống upstream có thể đổi schema hoặc preprocessing, hành vi người dùng có thể dịch chuyển, và quan hệ giữa input với nhãn mục tiêu có thể thay đổi theo thời gian. Những thay đổi này có thể làm dự đoán kém chính xác, confidence mất calibration hoặc latency vượt yêu cầu.

Monitoring sau triển khai cần theo dõi đồng thời ba lớp: **dữ liệu đầu vào**, **đầu ra của mô hình** và **hiệu năng thực tế khi có nhãn hoặc phản hồi**. Data drift là tín hiệu cho thấy phân phối dữ liệu thay đổi; prediction drift cho thấy phân phối đầu ra thay đổi; performance degradation cho thấy chất lượng nhiệm vụ hoặc chất lượng vận hành giảm. Ba hiện tượng có liên quan nhưng không đồng nghĩa. Input drift có thể không làm giảm accuracy, còn concept drift có thể làm accuracy giảm dù các thống kê input gần như không đổi.

Bài học thuộc chương **Triển khai suy luận** của mô-đun **AI_DEEP_LEARNING**, tập trung vào theo dõi data drift, chất lượng đầu ra và suy giảm hiệu năng. Nội dung trình bày các loại drift, baseline và cửa sổ giám sát, thống kê phát hiện thay đổi, metric chất lượng, telemetry, alerting, điều tra sự cố và quy trình phản ứng sau triển khai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao cần monitoring sau khi mô hình được triển khai.
2. Phân biệt data drift, prediction drift, label shift, concept drift và training-serving skew.
3. Phân biệt drift signal với bằng chứng performance degradation.
4. Theo dõi data quality, schema, missing values và input range.
5. Chọn baseline và cửa sổ thời gian phù hợp.
6. Sử dụng PSI, KS test, Wasserstein distance, Jensen-Shannon divergence và phép kiểm định cho biến phân loại.
7. Hiểu giới hạn của univariate drift tests và p-values.
8. Theo dõi phân phối prediction, confidence, entropy và tỷ lệ abstention.
9. Đánh giá task performance khi ground truth đến trễ.
10. Theo dõi calibration, subgroup performance và chất lượng đầu ra theo slice.
11. Xây dựng telemetry có model version, data version và traceability.
12. Thiết kế alert, triage và incident response.
13. Xây dựng ví dụ monitoring bằng Python/PyTorch.
14. Đặt điều kiện kiểm thử, rollback, recalibration và retraining có kiểm soát.

## 2. Vì sao monitoring sau triển khai là cần thiết?

### 2.1. Test set chỉ mô tả một thời điểm và một phạm vi

Khi đánh giá trước triển khai, mô hình được kiểm tra trên một tập dữ liệu cụ thể với một quy trình preprocessing cụ thể. Sau khi triển khai, hệ thống có thể gặp:

- Người dùng, thiết bị hoặc nguồn dữ liệu mới.
- Input có độ phân giải, định dạng hoặc độ dài khác.
- Tỷ lệ lớp hoặc loại yêu cầu thay đổi.
- Sensor, camera, microphone hoặc phần mềm upstream được cập nhật.
- Dữ liệu theo mùa hoặc theo thời gian thay đổi.
- Quy trình gán nhãn và hành vi người dùng thay đổi.
- Lưu lượng tăng làm hệ thống inference quá tải.

Một mô hình có thể vẫn đạt metric tốt trên test set cũ nhưng suy giảm trên dữ liệu mới. Monitoring giúp phát hiện sớm tín hiệu bất thường và xác định khi nào cần đánh giá lại.

### 2.2. Ba lớp monitoring

| Lớp | Câu hỏi chính | Ví dụ tín hiệu |
|---|---|---|
| Input/data monitoring | Dữ liệu đến có còn hợp lệ và giống điều kiện đã kiểm thử? | Schema, null rate, range, feature distribution, drift |
| Output monitoring | Mô hình đang trả kết quả như thế nào? | Class distribution, score, entropy, abstention, output constraints |
| Performance monitoring | Kết quả có còn đúng và đáp ứng yêu cầu? | Accuracy, F1, MAE, calibration, latency, error rate |

Cần tách **model quality** khỏi **service reliability**. Một inference service có thể có latency thấp nhưng model dự đoán sai; ngược lại model có chất lượng tốt nhưng service timeout hoặc không xử lý kịp lưu lượng.

### 2.3. Monitoring phải gắn với quyết định

Không phải mọi thay đổi thống kê đều cần retrain. Một cảnh báo có ích cần trả lời:

- Thay đổi nào vừa xảy ra?
- Phạm vi nào bị ảnh hưởng?
- Mức độ lớn và độ tin cậy của tín hiệu?
- Có nhãn hoặc bằng chứng chất lượng để xác nhận không?
- Tác động tới người dùng hoặc business metric là gì?
- Hành động an toàn tiếp theo là gì?

Mục tiêu là chuyển từ dashboard chỉ hiển thị số liệu sang quy trình phát hiện, điều tra và xử lý có thể audit.

## 3. Các loại drift và hiện tượng liên quan

### 3.1. Covariate shift: thay đổi phân phối input

Covariate shift thường được mô tả là:

\[
P_{\mathrm{prod}}(X)\ne P_{\mathrm{ref}}(X),
\]

trong khi quan hệ mục tiêu có điều kiện \(P(Y\mid X)\) được giả định không đổi.

Ví dụ:

- Camera mới tạo ảnh sáng hơn.
- Người dùng gửi ảnh có tỷ lệ khung hình khác.
- Văn bản production dài hơn văn bản trong train set.
- Sensor có dải đo hoặc noise profile khác.

Input distribution thay đổi là tín hiệu cần điều tra, nhưng không tự động chứng minh task performance đã giảm.

### 3.2. Label shift

Label shift xảy ra khi phân phối nhãn thay đổi:

\[
P_{\mathrm{prod}}(Y)\ne P_{\mathrm{ref}}(Y),
\]

trong khi \(P(X\mid Y)\) được giả định gần như ổn định.

Ví dụ, hệ thống phân loại ticket vốn nhận nhiều câu hỏi thông thường nhưng trong một giai đoạn lại nhận nhiều ticket thanh toán. Tỷ lệ lớp thay đổi có thể làm accuracy, precision, recall và calibration thay đổi.

Nếu chỉ có input không nhãn, label shift khó xác định trực tiếp. Phân phối prediction không phải ground truth class distribution; nó chỉ là tín hiệu gián tiếp và có thể bị ảnh hưởng bởi model error.

### 3.3. Concept drift

Concept drift là thay đổi quan hệ giữa input và target:

\[
P_{\mathrm{prod}}(Y\mid X)\ne P_{\mathrm{ref}}(Y\mid X).
\]

Ví dụ:

- Quy tắc gian lận thay đổi khi đối tượng thích nghi với hệ thống.
- Ý nghĩa của một từ hoặc chủ đề thay đổi theo thời gian.
- Quan hệ giữa tín hiệu cảm biến và trạng thái thiết bị thay đổi sau bảo trì.
- Hành vi khách hàng thay đổi dù các feature đầu vào nhìn bề ngoài vẫn tương tự.

Concept drift có thể làm mô hình sai nhiều hơn mà univariate feature distributions không phát hiện được. Để xác nhận, thường cần ground truth, phản hồi chuyên gia hoặc proxy đã được kiểm chứng.

### 3.4. Prediction drift

Prediction drift là thay đổi phân phối đầu ra mô hình:

\[
P_{\mathrm{prod}}(\hat{Y})\ne P_{\mathrm{ref}}(\hat{Y}).
\]

Có thể theo dõi:
- Tỷ lệ từng class được dự đoán.
- Phân phối confidence.
- Predictive entropy.
- Score hoặc xác suất theo lớp.
- Tỷ lệ abstention/human deferral.
- Tỷ lệ output bị rule engine từ chối.

Prediction drift có thể xuất hiện do input drift, model version mới, threshold thay đổi hoặc lỗi preprocessing. Nó không chứng minh model đã sai; cần điều tra nguyên nhân và đối chiếu với labels khi có.

### 3.5. Training-serving skew

Training-serving skew là khác biệt giữa dữ liệu hoặc phép biến đổi khi train và khi inference.

Ví dụ:

- Train dùng RGB nhưng serving gửi BGR.
- Train chuẩn hóa mean/std nhưng serving quên normalization.
- Tokenizer hoặc vocabulary khác phiên bản.
- Timestamp dùng timezone khác.
- Feature aggregation dùng cửa sổ thời gian khác.
- Missing values được impute khác nhau.

Đây có thể là lỗi pipeline ngay từ thời điểm deploy, không nhất thiết là drift theo thời gian. Cần kiểm tra cả input schema và preprocessing parity.

### 3.6. Data quality degradation

Data quality degradation là dữ liệu không còn thỏa contract hoặc điều kiện hợp lệ:

- Field bắt buộc bị thiếu.
- Dtype hoặc schema thay đổi.
- Giá trị ngoài miền hợp lệ.
- Đơn vị đo thay đổi.
- Record trùng, rỗng hoặc lỗi parse.
- Timestamp cũ, đến muộn hoặc không đúng thứ tự.
- Ảnh/audio hỏng hoặc độ dài bằng 0.

Data quality có thể gây model degradation ngay cả khi distribution metric tổng thể chưa báo drift.

### 3.7. Phân biệt các hiện tượng

| Hiện tượng | Cái gì thay đổi? | Cần gì để xác nhận? |
|---|---|---|
| Covariate shift | \(P(X)\) | Input/reference data |
| Label shift | \(P(Y)\) | Ground truth hoặc giả định/model-based estimation |
| Concept drift | \(P(Y\mid X)\) | Nhãn, feedback hoặc proxy có kiểm chứng |
| Prediction drift | \(P(\hat Y)\) hoặc score | Prediction logs |
| Training-serving skew | Pipeline/feature transformation | So sánh preprocessing và data contracts |
| Data quality issue | Tính hợp lệ của record | Schema, validation rules, source checks |
| Performance degradation | Task metric hoặc outcome xấu đi | Ground truth hoặc metric vận hành liên quan |

## 4. Thiết kế baseline và cửa sổ monitoring

### 4.1. Reference baseline

Baseline là phân phối hoặc metric được dùng để so sánh với production hiện tại. Có thể có nhiều baseline:

- **Validation baseline:** dữ liệu độc lập dùng để chọn model và đánh giá trước deploy.
- **Pre-deployment baseline:** dữ liệu production-like gần thời điểm deploy.
- **Stable production baseline:** một giai đoạn production đã được xác nhận ổn định.
- **Rolling baseline:** cửa sổ production gần đây dùng phát hiện thay đổi tương đối ngắn hạn.

Không nên tự động lấy toàn bộ training set làm baseline duy nhất. Training data có thể khác validation và production, hoặc không đại diện cho phiên bản pipeline đang chạy.

### 4.2. Frozen baseline và rolling baseline

Frozen baseline giữ nguyên để so sánh lâu dài. Rolling baseline cập nhật theo cửa sổ gần đây để phát hiện thay đổi ngắn hạn.

Nếu chỉ dùng rolling baseline, một drift kéo dài có thể dần trở thành “bình thường” vì baseline tự dịch chuyển. Nếu chỉ dùng frozen baseline, hệ thống có thể cảnh báo liên tục với mùa vụ đã biết.

Thực tế có thể theo dõi cả hai:
- So sánh production hiện tại với frozen baseline để biết mức thay đổi tích lũy.
- So sánh với rolling baseline để biết biến động gần đây.
- Giữ seasonal baseline riêng nếu dữ liệu có chu kỳ ngày/tuần/mùa.

### 4.3. Chọn cửa sổ thời gian

Các cửa sổ thường gặp:
- Theo request hoặc batch.
- Theo phút/giờ cho hệ thống lưu lượng cao.
- Theo ngày/tuần cho dữ liệu thưa hoặc nhãn đến trễ.
- Theo cohort hoặc version cho hệ thống nhiều nguồn dữ liệu.

Cửa sổ quá ngắn tạo thống kê nhiễu và cảnh báo giả. Cửa sổ quá dài làm chậm phát hiện thay đổi đột ngột. Chọn cửa sổ theo volume, tốc độ thay đổi, độ trễ label và thời gian phản ứng cần thiết.

### 4.4. So sánh cùng điều kiện

Khi so sánh reference và production, cần kiểm soát:
- Cùng feature definition và đơn vị.
- Cùng preprocessing stage.
- Cùng population/slice hoặc có weighting rõ.
- Cùng cách xử lý missing values.
- Cùng quy tắc lọc bot/test traffic.
- Cùng timezone và event-time semantics.
- Model version và policy version được ghi rõ.

Nếu không, một thay đổi schema hoặc pipeline có thể bị hiểu nhầm là drift trong hành vi người dùng.

### 4.5. Cỡ mẫu và độ ổn định

Drift metrics phụ thuộc cỡ mẫu. Với ít record, histogram và tỷ lệ class biến động mạnh. Với rất nhiều record, kiểm định thống kê có thể phát hiện khác biệt rất nhỏ nhưng không có ý nghĩa thực tế.

Mỗi dashboard nên hiển thị sample count, window duration và tỷ lệ dữ liệu bị loại. Khi sample size chưa đủ, hiển thị “insufficient data” thay vì gán trạng thái bình thường.

## 5. Theo dõi chất lượng dữ liệu đầu vào

### 5.1. Schema và data contract

Xác định contract cho từng input field:
- Tên và kiểu dữ liệu.
- Bắt buộc hay optional.
- Đơn vị và miền giá trị hợp lệ.
- Quy tắc null/default.
- Timestamp và timezone.
- Version của feature pipeline.
- Điều kiện kiểm tra liên trường.

Ví dụ contract cho một classifier ảnh:

| Field | Contract minh họa |
|---|---|
| image | Tensor/array, 3 channel |
| color order | RGB |
| dtype | uint8 trước preprocessing |
| height, width | Lớn hơn 0, nằm trong giới hạn hệ thống |
| normalized tensor | Cùng mean/std với model artifact |
| sample_id | Duy nhất trong phạm vi event |
| event_time | UTC hoặc timezone được quy định |

Contract cần phản ánh model thực tế; không sao chép các giới hạn ví dụ thành ngưỡng production mà chưa xác minh.

### 5.2. Missingness

Theo dõi missing rate:

\[
r_{\mathrm{missing}}=
\frac{\text{số giá trị thiếu}}{\text{tổng số record}}.
\]

Không chỉ theo dõi tỷ lệ tổng. Missingness có thể tập trung vào một source, class, thiết bị hoặc nhóm người dùng.

Phân biệt:
- Field bị thiếu vì không có thông tin.
- Field bị thiếu do lỗi upstream.
- Field được mã hóa bằng sentinel như -1 hoặc chuỗi rỗng.
- Record bị loại trước khi đến model.

Nếu production impute bằng 0 nhưng training dùng median, model có thể nhận một pattern khác hẳn.

### 5.3. Range và domain validation

Với feature số, theo dõi min/max, percentile và tỷ lệ ngoài miền. Với feature categorical, theo dõi unknown category rate và category cardinality.

Ví dụ:
- Tuổi âm hoặc vượt giới hạn domain.
- Timestamp nằm trong tương lai không hợp lý.
- Sensor reading vượt dải vật lý.
- Token ID ngoài vocabulary.
- Ảnh có kích thước 0 hoặc channel không đúng.

Một outlier hợp lệ không nhất thiết là lỗi. Cần phân biệt input hiếm nhưng hợp lệ với input corrupt.

### 5.4. Freshness và completeness

Theo dõi độ trễ từ event time đến ingestion time:

\[
\mathrm{lateness}=\mathrm{ingestion\_time}-\mathrm{event\_time}.
\]

Theo dõi:
- Tỷ lệ event đến muộn.
- Khoảng trống theo thời gian.
- Số record mỗi partition.
- Tỷ lệ batch hoàn chỉnh.
- Duplicate event IDs.
- Tỷ lệ record bị reject.

Nếu input đến trễ, dashboard theo processing time có thể cho thấy một phân phối khác với event-time window.

### 5.5. Modality-specific quality

Với ảnh:
- Decode failure.
- Kích thước và aspect ratio.
- Blur, brightness, saturation.
- Channel order và color profile.

Với audio:
- Sample rate.
- Clip duration.
- Silence ratio.
- Clipping và noise level.
- Channel count.

Với văn bản:
- Length distribution.
- Empty/whitespace rate.
- Language mix.
- Unknown token rate.
- Truncation/padding ratio.

Với chuỗi thời gian:
- Missing timestamps.
- Sampling interval.
- Gap, duplicate và out-of-order points.
- Sensor range.
- Timezone và daylight-saving handling.

Với đồ thị:
- Node/edge count.
- Degree distribution.
- Isolated nodes.
- Invalid edge endpoints.
- Feature schema và graph connectivity.

## 6. Đo data drift bằng thống kê

Không có một phép đo duy nhất phù hợp với mọi feature. Cần chọn metric theo loại dữ liệu, cỡ mẫu, hình dạng phân phối và mục tiêu vận hành.

### 6.1. Population Stability Index (PSI)

PSI so sánh tỷ lệ mẫu trong các bin của reference và production:

\[
PSI=\sum_{i=1}^{B}(p_i-q_i)\ln\left(\frac{p_i}{q_i}\right),
\]

trong đó \(p_i\) là tỷ lệ reference trong bin i, \(q_i\) là tỷ lệ production trong bin i, và B là số bin.

PSI thường được dùng cho feature số hoặc score đã được chia bin. Cần cố định bin edges theo reference hoặc theo domain rule để các cửa sổ so sánh được với nhau.

Nếu bin có tỷ lệ bằng 0, log ratio không xác định; triển khai thường dùng epsilon nhỏ và chuẩn hóa tỷ lệ sau smoothing. Giá trị PSI không có ngưỡng phổ quát bảo đảm performance drop. Các ngưỡng như 0.1 hoặc 0.25 chỉ là quy ước tham khảo trong một số bối cảnh, phải hiệu chỉnh theo feature, volume và tác động thực tế.

### 6.2. Kolmogorov-Smirnov two-sample test

KS test so sánh hai empirical cumulative distribution functions của biến liên tục:

\[
D=\sup_x|F_{\mathrm{ref}}(x)-F_{\mathrm{prod}}(x)|.
\]

D là effect size của khác biệt lớn nhất giữa hai empirical CDF. Kiểm định trả p-value dưới giả thuyết hai mẫu đến từ cùng phân phối liên tục.

Ưu điểm:
- Không cần chia bin.
- Phát hiện khác biệt về vị trí và hình dạng CDF.
- Dễ dùng với biến số liên tục.

Hạn chế:
- P-value rất nhạy với sample size.
- Ties và dữ liệu rời rạc cần diễn giải cẩn thận.
- Kiểm định từng feature không mô tả đầy đủ quan hệ đa biến.
- Khác biệt có ý nghĩa thống kê chưa chắc có ý nghĩa sản phẩm.

Nên báo cả D, p-value, sample size và biểu đồ phân phối.

### 6.3. Wasserstein distance

Wasserstein-1 distance đo chi phí tối thiểu để biến đổi một phân phối thành phân phối khác theo metric khoảng cách đã chọn. Với phân phối một chiều, nó có thể được diễn giải như diện tích giữa hai CDF:

\[
W_1(P,Q)=\int_{-\infty}^{+\infty}|F_P(x)-F_Q(x)|\,dx.
\]

Metric này giữ thông tin về độ lớn của sự dịch chuyển theo đơn vị feature. Do đó, cần chuẩn hóa hoặc so sánh theo domain scale khi tổng hợp nhiều feature khác đơn vị.

### 6.4. Jensen-Shannon divergence

Jensen-Shannon divergence đo khác biệt giữa hai phân phối xác suất rời rạc:

\[
JSD(P,Q)=\frac{1}{2}KL(P\|M)+\frac{1}{2}KL(Q\|M),
\]

\[
M=\frac{1}{2}(P+Q).
\]

JSD đối xứng và hữu hạn với các phân phối có support khác nhau nếu dùng quy ước phù hợp. Cần dùng cùng category vocabulary hoặc binning scheme khi so sánh.

### 6.5. Chi-square cho categorical features

Với biến phân loại, có thể lập contingency table giữa reference/production và category. Chi-square test đánh giá độc lập giữa nhóm thời gian và category.

Cần gộp hoặc xử lý category hiếm có expected count quá thấp theo quy tắc phù hợp. Khi category mới xuất hiện, theo dõi unknown/new category rate riêng vì nó có ý nghĩa data quality.

### 6.6. Multivariate drift

Feature-wise tests có thể bỏ qua thay đổi trong quan hệ giữa các feature. Ví dụ, từng feature vẫn giữ marginal distribution nhưng tương quan giữa chúng thay đổi.

Một số phương pháp:
- Maximum Mean Discrepancy (MMD).
- Classifier-based two-sample test.
- Distance trên embedding.
- Multivariate density/likelihood scores.
- Correlation/covariance monitoring.

Classifier-based test huấn luyện một classifier phân biệt reference với production. Nếu classifier dễ phân biệt, hai nhóm có thể khác nhau. Nhưng kết quả phụ thuộc feature representation, model capacity, split và leakage; cần đánh giá bằng cross-validation hoặc holdout.

### 6.7. So sánh phương pháp

| Phương pháp | Dữ liệu phù hợp | Điểm mạnh | Lưu ý |
|---|---|---|---|
| PSI | Số/categorical đã bin | Dễ giải thích | Nhạy bin edges và smoothing |
| KS | Biến số liên tục | Non-parametric, có effect size D | P-value nhạy cỡ mẫu |
| Wasserstein | Số liên tục | Có đơn vị khoảng cách | Cần scale phù hợp |
| JSD | Histogram/categorical | Đối xứng, bounded theo log base | Cần cùng support/binning |
| Chi-square | Categorical | Kiểm tra khác biệt tỷ lệ | Expected counts đủ lớn |
| MMD | Vector/embedding | Có thể phát hiện khác biệt đa biến | Phụ thuộc kernel/bandwidth |
| Classifier test | Feature vector | Phát hiện pattern đa biến | Dễ leakage/overfit nếu split sai |

## 7. Cách diễn giải drift đúng

### 7.1. Drift không đồng nghĩa với lỗi

Một hệ thống ảnh có thể nhận nhiều ảnh ban ngày hơn vào mùa hè. Phân phối brightness thay đổi nhưng accuracy vẫn ổn định. Nếu tự động retrain chỉ vì brightness drift, có thể tạo chi phí và rủi ro không cần thiết.

Ngược lại, concept drift có thể làm nhãn thay đổi theo một pattern mà marginal input statistics không thể phát hiện.

### 7.2. P-value không phải mức độ tác động

P-value thấp cho biết dữ liệu quan sát không phù hợp với null hypothesis theo mô hình kiểm định. Nó không cho biết:
- Model giảm bao nhiêu accuracy.
- Drift có gây thiệt hại thực tế hay không.
- Xác suất giả thuyết null đúng.
- Nguyên nhân của drift.

Luôn kết hợp p-value với effect size, sample size, domain context và task metrics.

### 7.3. Multiple comparisons

Nếu kiểm định hàng trăm feature mỗi giờ, một số p-value nhỏ có thể xuất hiện do multiple testing. Có thể dùng Benjamini-Hochberg false discovery rate hoặc phương pháp điều chỉnh phù hợp, nhưng vẫn cần kiểm tra effect size và sự lặp lại qua các cửa sổ.

Không nên tạo alert nghiêm trọng chỉ vì một feature đơn lẻ có p-value nhỏ trong một window ngắn.

### 7.4. Practical significance

Một khác biệt có thể có ý nghĩa thống kê nhưng không đáng kể với ứng dụng. Ví dụ, Wasserstein distance rất nhỏ so với miền feature hợp lệ và task metric không đổi.

Ngược lại, một thay đổi nhỏ ở feature quan trọng có thể tác động lớn. Cần phân biệt:
- Statistical significance.
- Magnitude/effect size.
- Model sensitivity.
- Business/safety impact.

### 7.5. Drift theo slice

Tổng thể có thể ổn định nhưng một subgroup bị drift mạnh. Cần theo dõi theo slice có ý nghĩa:
- Data source hoặc thiết bị.
- Lớp dự đoán.
- Region/domain nếu phù hợp.
- Input quality band.
- User journey hoặc request type.
- Model version và preprocessing version.

Đảm bảo mỗi slice có đủ sample count và tuân thủ quyền riêng tư. Không tạo slice quá nhỏ để suy diễn từ số liệu nhiễu.

## 8. Theo dõi prediction và output quality

### 8.1. Prediction distribution

Với classifier, theo dõi:
- Tỷ lệ dự đoán mỗi lớp.
- Top-k class frequencies.
- Confidence quantiles.
- Predictive entropy.
- Tỷ lệ prediction ngoài business rules.
- Tỷ lệ reject/abstain/human deferral.

Prediction distribution thay đổi có thể phản ánh population shift, threshold change hoặc model version change. Luôn gắn log với model version và decision policy version.

### 8.2. Confidence và entropy

Maximum class probability:

\[
c(x)=\max_k p_\theta(y=k\mid x).
\]

Predictive entropy:

\[
H(x)=-\sum_k p_\theta(k\mid x)\ln p_\theta(k\mid x).
\]

Theo dõi quantiles và histogram của confidence/entropy. Confidence tăng bất thường có thể biểu thị model overconfidence hoặc pipeline bug; confidence giảm có thể phản ánh input khó hơn, OOD hoặc model/version thay đổi.

Không diễn giải confidence là xác suất đúng nếu chưa đánh giá calibration.

### 8.3. Output constraints

Ngoài thống kê phân phối, kiểm tra các invariant của output:
- Xác suất hữu hạn, không NaN/Inf.
- Tổng xác suất gần 1 nếu API yêu cầu normalized probabilities.
- Class ID nằm trong vocabulary.
- Bounding boxes có tọa độ hợp lệ.
- Sequence output đúng schema và giới hạn độ dài.
- Regression output nằm trong miền nghiệp vụ nếu có ràng buộc.
- Không trả payload rỗng hoặc malformed.

Output validation có thể phát hiện lỗi serving ngay cả khi không có label.

### 8.4. Semantic quality và human feedback

Với tác vụ mà ground truth khó có ngay, có thể thu thập:
- User correction hoặc explicit feedback.
- Human review outcome.
- Downstream task success.
- Escalation rate.
- Search click/acceptance proxy.
- Reviewer disagreement.

Proxy cần được kiểm chứng. Ví dụ click-through rate không phải lúc nào cũng đo correctness; feedback có thể bị selection bias vì người dùng chỉ phản hồi một số trường hợp.

### 8.5. Human review metrics

Nếu hệ thống có abstention hoặc human deferral, theo dõi:
- Referral rate.
- Correction rate.
- Reviewer agreement.
- Escalation rate.
- Review latency.
- Queue backlog và SLA.
- Tỷ lệ case pending/expired.

Referral rate tăng có thể do input khó hơn, threshold thay đổi, calibration drift hoặc upstream quality degradation. Cần so sánh policy version trước khi kết luận.

## 9. Theo dõi task performance khi nhãn đến trễ

### 9.1. Delayed labels

Trong nhiều hệ thống, ground truth chỉ có sau:
- Reviewer hoàn tất.
- Giao dịch được xác nhận.
- Sự kiện thực tế xảy ra.
- Khách hàng phản hồi.
- Quy trình gán nhãn offline kết thúc.

Vì vậy, không thể luôn tính accuracy tại thời điểm inference. Cần lưu prediction cùng sample ID và ghép nhãn về sau.

### 9.2. Label join và label maturity

Một label chỉ nên được đưa vào metric khi đã đủ trưởng thành theo định nghĩa task. Ví dụ, nếu một giao dịch cần 30 ngày để xác định gian lận, label chưa có sau một ngày không có nghĩa là negative.

Theo dõi:
- Label coverage: tỷ lệ prediction đã có nhãn.
- Label delay distribution.
- Label maturity theo cohort.
- Tỷ lệ nhãn bị sửa.
- Tỷ lệ record không thể join.

So sánh performance giữa các cohort cần cùng quy tắc maturity hoặc phải hiệu chỉnh selection/censoring bias.

### 9.3. Metric cho classification

Khi có labels:
- Accuracy.
- Precision, recall, F1.
- Confusion matrix.
- ROC-AUC hoặc PR-AUC tùy class imbalance và use case.
- Log loss/NLL.
- Brier score và calibration error.
- False positive/false negative rate theo slice.

Với class imbalance, accuracy có thể che giấu việc model bỏ sót lớp hiếm. Chọn metric theo cost của từng loại lỗi.

### 9.4. Metric cho regression và ranking

Regression:
- MAE.
- RMSE.
- Median absolute error.
- Error quantiles.
- Residual distribution và residual theo slice.

Ranking/recommendation:
- NDCG, MAP, MRR hoặc metric theo task.
- Coverage/diversity nếu có yêu cầu.
- Downstream conversion hoặc success proxy đã được kiểm chứng.

Không dùng metric tổng thể duy nhất nếu lỗi có chi phí khác nhau giữa nhóm hoặc khoảng giá trị.

### 9.5. Confidence interval

Metric production là ước lượng từ một sample window. Cần báo số lượng nhãn và uncertainty của estimate. Có thể dùng bootstrap theo unit lấy mẫu phù hợp hoặc confidence interval cho tỷ lệ.

Nếu dữ liệu có phụ thuộc theo user, device hoặc time series, bootstrap từng record độc lập có thể đánh giá thấp variance. Chọn resampling unit phù hợp với cách dữ liệu được tạo.

### 9.6. Không dùng nhãn chưa trưởng thành

Khi label delay khác nhau theo class hoặc outcome, metric gần đây có thể thiên lệch. Ví dụ, các negative cases được xác nhận sớm hơn positive cases. Cần chờ cohort mature hoặc dùng phương pháp xử lý censoring phù hợp trước khi kết luận.

## 10. Theo dõi calibration và uncertainty

### 10.1. Reliability theo thời gian

Một model có thể giữ accuracy nhưng confidence thay đổi. Nếu confidence cao hơn tỷ lệ đúng, downstream policy dựa trên threshold có thể tự động xử lý quá nhiều case.

Khi labels đã mature, theo dõi:
- Reliability diagram.
- Expected Calibration Error (ECE).
- Brier score.
- NLL.
- Calibration theo class và subgroup.

### 10.2. Confidence distribution không đủ để chứng minh calibration

Nếu chỉ có unlabeled data, có thể theo dõi confidence histogram, entropy và score quantiles. Nhưng không thể tính trực tiếp calibration error vì không có nhãn đúng/sai.

Khi labels đến trễ, tính calibration trên cohort đã mature và hiển thị label coverage cùng thời điểm quan sát.

### 10.3. Threshold và policy version

Nếu threshold thay đổi, referral rate và accepted population có thể thay đổi dù model không đổi. Mọi prediction record nên gắn:
- Model version.
- Calibration version.
- Threshold/policy version.
- Feature pipeline version.
- Runtime version.

Nếu không, một thay đổi policy có thể bị hiểu nhầm là drift của model.

## 11. Kiến trúc monitoring sau triển khai

### 11.1. Luồng dữ liệu

~~~text
       Online requests / input events
                    |
                    v
          Schema and quality checks
                    |
                    v
             Preprocessing
                    |
                    v
             Model inference
                    |
                    v
        Prediction + model metadata
                    |
          +---------+----------+
          |                    |
          v                    v
   Online telemetry       Prediction store
          |                    |
          v                    v
  Window aggregation      Delayed labels
          |                    |
          v                    v
   Drift dashboards       Label join / metrics
          |                    |
          +---------+----------+
                    |
                    v
          Alerts and investigation
                    |
                    v
       Mitigation / rollback / retrain
~~~

### 11.2. Prediction event schema

Một event có thể gồm:

| Field | Mục đích |
|---|---|
| event_id | Định danh request/event |
| sample_id | Ghép prediction với label sau này |
| event_time | Thời điểm dữ liệu phát sinh |
| inference_time | Thời điểm model xử lý |
| model_version | Xác định checkpoint |
| feature_version | Xác định preprocessing/features |
| policy_version | Xác định threshold/routing |
| prediction | Kết quả dự đoán |
| score_summary | Confidence/top-k/entropy nếu phù hợp |
| quality_flags | Lỗi schema, missing, out-of-range |
| slice_keys | Các nhóm được phép dùng để phân tích |
| latency_ms | Thời gian inference |
| status | Success, rejected, deferred hoặc error |

Không nhất thiết log toàn bộ raw input hoặc toàn bộ vector nhạy cảm. Dùng sample ID, aggregate statistics, feature summaries hoặc embedding đã được phê duyệt nếu đủ cho monitoring. Tuân thủ retention, access control và privacy policy.

### 11.3. Online và offline monitoring

Online monitoring:
- Request error/timeout.
- Latency và throughput.
- Input schema/range.
- Prediction distribution.
- Confidence và deferral.
- Resource utilization.

Offline monitoring:
- Delayed-label task metrics.
- Calibration.
- Slice analysis.
- Drift analysis trên snapshot.
- Audit mẫu và human review.
- So sánh model candidate với baseline.

Hai lớp bổ sung nhau. Online metrics phát hiện nhanh; offline labels giúp xác nhận chất lượng thực.

### 11.4. Model registry và lineage

Mỗi artifact nên liên kết:
- Model checkpoint/hash.
- Training dataset version.
- Validation/test metrics.
- Calibration data version.
- Preprocessing code/version.
- Quantization/runtime/backend nếu có.
- Deployment timestamp.
- Canary/shadow result.
- Rollback target.

Lineage cho phép truy nguyên regression về model, data, feature pipeline, policy hoặc runtime.

## 12. Alerting và incident response

### 12.1. Alert phải có điều kiện rõ

Một alert rule có thể dựa trên:
- Drift effect size vượt mức đã hiệu chỉnh.
- Data quality violation.
- Performance metric giảm dưới SLO.
- Confidence/abstention thay đổi mạnh.
- Latency hoặc error rate vượt SLO.
- Một subgroup có regression đáng kể.
- Nhiều tín hiệu độc lập cùng xảy ra.

Nên dùng persistence window hoặc nhiều cửa sổ liên tiếp cho một số tín hiệu nhiễu. Tuy nhiên, lỗi schema nghiêm trọng hoặc input corrupt có thể cần cảnh báo ngay.

### 12.2. Severity

| Mức | Ví dụ | Hành động |
|---|---|---|
| Info | Drift nhỏ, không ảnh hưởng metric | Ghi nhận và theo dõi |
| Warning | Drift lặp lại hoặc output score dịch chuyển | Điều tra theo slice, tăng sampling/audit |
| High | Task metric giảm hoặc quality contract bị vi phạm ở nguồn quan trọng | Mitigate, tăng review, đánh giá rollback |
| Critical | Output sai nghiêm trọng, service lỗi hoặc rủi ro an toàn | Giới hạn/tắt auto-decision theo runbook, kích hoạt incident |

Mức độ phải dựa trên tác động và độ chắc chắn, không chỉ dựa vào một PSI hay p-value.

### 12.3. Quy trình triage

1. Xác nhận alert không phải lỗi telemetry hoặc thiếu dữ liệu.
2. Kiểm tra model, feature, policy và runtime versions.
3. Xác định thời điểm bắt đầu và nguồn bị ảnh hưởng.
4. So sánh frozen baseline, rolling baseline và seasonal pattern.
5. Kiểm tra data quality, schema và preprocessing parity.
6. Phân tích input drift và prediction drift theo slice.
7. Khi labels mature, tính task metrics và confidence intervals.
8. Đánh giá tác động, chọn mitigation và ghi nhận quyết định.

### 12.4. Các hành động giảm thiểu

Tùy nguyên nhân:
- Sửa upstream schema/preprocessing.
- Chuyển traffic về model hoặc feature version ổn định.
- Giảm tự động hóa hoặc tăng human review.
- Tạm ngừng một input source lỗi.
- Recalibrate nếu chỉ scale/range hoặc confidence policy cần cập nhật.
- Fine-tune/retrain khi có dữ liệu nhãn và validation phù hợp.
- Rollback model/runtime nếu regression bắt nguồn từ deployment.

Không tự động retrain chỉ vì drift detector báo. Dữ liệu mới có thể chứa lỗi, poisoning, label noise hoặc một thay đổi tạm thời.

### 12.5. Rollback và post-incident review

Mỗi deployment nên có:
- Artifact ổn định để rollback.
- Model/policy version rõ.
- Canary hoặc staged rollout.
- Metric trước và sau.
- Runbook cho từng alert class.
- Owner và escalation path.
- Post-incident review ghi nguyên nhân gốc, phạm vi ảnh hưởng và hành động phòng ngừa.

## 13. Ví dụ monitoring bằng Python

Các ví dụ dưới đây minh họa cách tính thống kê và tạo telemetry. Chúng không thay thế hệ thống stream processing, storage, privacy review hoặc alert management của production.

### 13.1. Tính PSI cho feature số

~~~python
import numpy as np


def population_stability_index(
    reference,
    production,
    bin_edges,
    epsilon=1e-6,
):
    reference = np.asarray(reference, dtype=float)
    production = np.asarray(production, dtype=float)
    bin_edges = np.asarray(bin_edges, dtype=float)

    if (
        bin_edges.ndim != 1
        or bin_edges.size < 2
        or not np.all(np.diff(bin_edges) > 0)
        or not np.isneginf(bin_edges[0])
        or not np.isposinf(bin_edges[-1])
    ):
        raise ValueError("bin_edges phải tăng dần và bao phủ từ -inf đến +inf")

    reference = reference[np.isfinite(reference)]
    production = production[np.isfinite(production)]

    if reference.size == 0 or production.size == 0:
        raise ValueError("Hai tập cần có ít nhất một giá trị hữu hạn")

    ref_counts, _ = np.histogram(reference, bins=bin_edges)
    prod_counts, _ = np.histogram(production, bins=bin_edges)

    ref_pct = ref_counts / ref_counts.sum()
    prod_pct = prod_counts / prod_counts.sum()

    ref_pct = np.clip(ref_pct, epsilon, None)
    prod_pct = np.clip(prod_pct, epsilon, None)

    ref_pct = ref_pct / ref_pct.sum()
    prod_pct = prod_pct / prod_pct.sum()

    psi = np.sum(
        (prod_pct - ref_pct) * np.log(prod_pct / ref_pct)
    )

    return float(psi)
~~~

`bin_edges` cần cố định cho các lần so sánh, thường được xác định từ reference data hoặc domain boundaries. Trong ví dụ, edges phải bao phủ toàn miền bằng -inf ở đầu và +inf ở cuối, hoặc cần có underflow/overflow bins riêng; nếu không, production values ngoài edges sẽ bị histogram bỏ qua và drift bị che khuất. Hàm loại NaN/Inf trước khi tạo histogram; monitoring phải báo missing/non-finite rate riêng.

### 13.2. KS test và Wasserstein distance

~~~python
import numpy as np
from scipy.stats import ks_2samp, wasserstein_distance


def compare_numeric_distributions(reference, production):
    reference = np.asarray(reference, dtype=float)
    production = np.asarray(production, dtype=float)

    reference = reference[np.isfinite(reference)]
    production = production[np.isfinite(production)]

    if reference.size == 0 or production.size == 0:
        raise ValueError("Không đủ giá trị hữu hạn để so sánh")

    ks = ks_2samp(reference, production)
    distance = wasserstein_distance(reference, production)

    return {
        "ks_statistic": float(ks.statistic),
        "ks_pvalue": float(ks.pvalue),
        "wasserstein_distance": float(distance),
        "reference_count": int(reference.size),
        "production_count": int(production.size),
    }
~~~

Báo KS statistic cùng p-value. Wasserstein distance có cùng đơn vị với feature nên cần hiểu scale của feature trước khi đặt alert threshold.

### 13.3. Missing rate và range violations

~~~python
import numpy as np


def numeric_quality_summary(values, valid_min=None, valid_max=None):
    values = np.asarray(values, dtype=float)

    missing_mask = np.isnan(values)
    finite_mask = np.isfinite(values)
    valid_values = values[finite_mask]

    result = {
        "count": int(values.size),
        "missing_rate": float(missing_mask.mean()) if values.size else float("nan"),
        "non_finite_rate": (
            float((~finite_mask & ~missing_mask).mean())
            if values.size else float("nan")
        ),
        "finite_count": int(valid_values.size),
    }

    if valid_values.size:
        result["min"] = float(valid_values.min())
        result["p50"] = float(np.quantile(valid_values, 0.50))
        result["p95"] = float(np.quantile(valid_values, 0.95))
        result["max"] = float(valid_values.max())

        outside = np.zeros(valid_values.shape, dtype=bool)

        if valid_min is not None:
            outside |= valid_values < valid_min
        if valid_max is not None:
            outside |= valid_values > valid_max

        result["out_of_range_rate"] = float(outside.mean())

    return result
~~~

NaN và Inf là hai trạng thái khác nhau. Một field bắt buộc bị thiếu cần có rule riêng; tỷ lệ out-of-range cũng phải được phân tích theo slice.

### 13.4. Theo dõi prediction distribution

~~~python
import numpy as np


def prediction_summary(probabilities):
    probabilities = np.asarray(probabilities, dtype=float)

    if probabilities.ndim != 2 or probabilities.shape[0] == 0:
        raise ValueError("probabilities phải có shape [N, num_classes]")

    if not np.isfinite(probabilities).all():
        raise ValueError("Prediction chứa NaN hoặc Inf")

    row_sums = probabilities.sum(axis=1)
    if np.any(probabilities < 0) or not np.allclose(row_sums, 1.0, atol=1e-4):
        raise ValueError("Đầu vào phải là probability vectors hợp lệ")

    predicted_class = probabilities.argmax(axis=1)
    class_frequency = np.bincount(
        predicted_class,
        minlength=probabilities.shape[1],
    ) / probabilities.shape[0]

    confidence = probabilities.max(axis=1)
    entropy = -(
        probabilities * np.log(np.clip(probabilities, 1e-12, 1.0))
    ).sum(axis=1)

    return {
        "class_frequency": class_frequency,
        "confidence_p50": float(np.quantile(confidence, 0.50)),
        "confidence_p95": float(np.quantile(confidence, 0.95)),
        "entropy_p50": float(np.quantile(entropy, 0.50)),
        "entropy_p95": float(np.quantile(entropy, 0.95)),
    }
~~~

Hàm này yêu cầu probability vectors đã được chuẩn hóa. Nếu model chỉ trả logits, hãy áp dụng softmax trước. Với multi-label classification, cách tính prediction frequency và entropy phải được điều chỉnh theo semantics của từng output.

### 13.5. Ghi inference telemetry bằng PyTorch

~~~python
from datetime import datetime, timezone
import torch
import torch.nn.functional as F
import time


@torch.inference_mode()
def infer_with_telemetry(
    model,
    inputs,
    sample_ids,
    event_times,
    model_version,
    feature_version,
    policy_version,
    device,
):
    model.eval()
    inputs = inputs.to(device, non_blocking=True)

    if len(sample_ids) != inputs.shape[0] or len(event_times) != inputs.shape[0]:
        raise ValueError("sample_ids và event_times phải khớp batch size")

    if device.type == "cuda":
        torch.cuda.synchronize(device)
    start_time = time.perf_counter()

    logits = model(inputs)
    if device.type == "cuda":
        torch.cuda.synchronize(device)
    batch_latency_ms = (time.perf_counter() - start_time) * 1000.0

    probabilities = F.softmax(logits, dim=-1)

    confidence, prediction = probabilities.max(dim=-1)
    entropy = -(
        probabilities * probabilities.clamp_min(1e-12).log()
    ).sum(dim=-1)

    inference_time = datetime.now(timezone.utc).isoformat()

    records = []
    for index in range(inputs.shape[0]):
        records.append({
            "sample_id": str(sample_ids[index]),
            "event_time": str(event_times[index]),
            "inference_time": inference_time,
            "model_version": model_version,
            "feature_version": feature_version,
            "policy_version": policy_version,
            "prediction": int(prediction[index].item()),
            "confidence": float(confidence[index].item()),
            "entropy": float(entropy[index].item()),
            "batch_latency_ms": batch_latency_ms,
        })

    return probabilities, records
~~~

Đây là ví dụ minh họa. `event_time` đến từ nguồn dữ liệu, còn `inference_time` được ghi tại service. `batch_latency_ms` là thời gian forward của cả batch, không phải latency end-to-end của từng request; phép đo này không tính thời gian queue, network hoặc chuyển input lên device. Đồng bộ CUDA giúp đo thời gian thực thi GPU chính xác hơn nhưng có overhead, vì vậy cần dùng benchmark riêng hoặc đo request latency tại ranh giới service. Không log raw inputs nếu không cần thiết. Sample IDs phải có quy tắc access/retention phù hợp.

### 13.6. Tính metric khi labels đã mature

~~~python
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    precision_recall_fscore_support,
    confusion_matrix,
)


def classification_performance(y_true, y_pred, class_labels):
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)

    if y_true.shape != y_pred.shape or y_true.size == 0:
        raise ValueError("Cần hai vector nhãn cùng shape và không rỗng")

    precision, recall, f1, support = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=class_labels,
        average=None,
        zero_division=0,
    )

    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision_per_class": precision.tolist(),
        "recall_per_class": recall.tolist(),
        "f1_per_class": f1.tolist(),
        "support_per_class": support.tolist(),
        "confusion_matrix": confusion_matrix(
            y_true,
            y_pred,
            labels=class_labels,
        ).tolist(),
        "sample_count": int(y_true.size),
    }
~~~

Metric chỉ có ý nghĩa nếu labels đã mature và join đúng sample IDs. Khi class set thay đổi, cần truyền class labels cố định vào metric để so sánh giữa các window.

### 13.7. So sánh performance theo cửa sổ

~~~python
def performance_window_report(
    y_true,
    y_pred,
    class_labels,
    min_samples=100,
):
    count = len(y_true)

    if count < min_samples:
        return {
            "status": "insufficient_data",
            "sample_count": count,
        }

    metrics = classification_performance(y_true, y_pred, class_labels)

    return {
        "status": "measured",
        **metrics,
    }
~~~

`min_samples` ở đây chỉ là tham số ví dụ. Ngưỡng thực tế cần dựa trên class prevalence, mức sai số chấp nhận và confidence interval, không nên dùng chung cho mọi task.

## 14. Đặt alert threshold và SLO

### 14.1. Không dùng ngưỡng tùy tiện

Ngưỡng cảnh báo nên được xác định từ:
- Biến động tự nhiên trong baseline.
- Lịch sử stable production.
- Sample volume.
- Tác động của feature tới model.
- Mức suy giảm task metric có thể chấp nhận.
- Thời gian phản ứng và chi phí false alert.

PSI, KS p-value hay confidence quantile không có một ngưỡng phổ quát áp dụng cho mọi mô hình.

### 14.2. Kết hợp nhiều tín hiệu

Một cảnh báo có độ tin cậy cao hơn khi nhiều tín hiệu độc lập cùng chỉ về một vấn đề:
- Missing rate tăng.
- Input feature drift.
- Prediction distribution đổi.
- Human correction tăng.
- Delayed-label F1 giảm.
- Latency hoặc timeout tăng.

Không bắt buộc tất cả tín hiệu cùng xuất hiện. Data quality violation có thể cần xử lý ngay dù chưa có label.

### 14.3. SLO và error budget

Đối với service inference, có thể đặt SLO:
- Availability.
- Request success rate.
- p95/p99 latency.
- Throughput.
- Timeout/error rate.

Đối với model quality:
- Task metric tối thiểu trên mature labels.
- Maximum false negative rate.
- Calibration error.
- Maximum referral/abstention rate.
- Subgroup constraints.

Service SLO và model quality SLO nên được tách rõ. Error budget của service không thay thế quality target của model.

### 14.4. Alert fatigue

Quá nhiều alert không có hành động cụ thể khiến đội vận hành bỏ qua cảnh báo. Có thể:
- Gộp alert theo root cause.
- Dùng persistence windows cho tín hiệu nhiễu.
- Ưu tiên severity theo tác động.
- Hiển thị sample count và effect size.
- Gắn owner và runbook.
- Theo dõi alert precision và tỷ lệ cảnh báo không cần hành động.

## 15. Điều tra và xử lý performance degradation

### 15.1. Bắt đầu từ tính toàn vẹn của pipeline

Khi metric giảm, kiểm tra theo thứ tự:

1. Model version có đúng không?
2. Feature/preprocessing version có thay đổi không?
3. Schema, units và missing values có bất thường không?
4. Event-time/label join có chính xác không?
5. Serving có dùng cùng tokenizer/normalizer như validation không?
6. Runtime/backend hoặc quantization có thay đổi không?

Không vội retrain nếu nguyên nhân là bug input pipeline.

### 15.2. So sánh float và deployed artifact

Nếu deployed model là quantized hoặc export sang runtime khác, chạy shadow comparison trên một sample đã được phép:

- Cùng input tensor sau preprocessing.
- So sánh logits/scores.
- So sánh output task metrics.
- Kiểm tra output shape/dtype.
- Theo dõi operator fallback và conversion overhead.

Nếu float baseline vẫn tốt còn deployed artifact suy giảm, điều tra export, quantization, runtime và backend trước.

### 15.3. Phân tích theo slice

Tính metric theo source, class, quality band, region/domain hoặc nhóm vận hành có ý nghĩa. Một regression tổng thể có thể đến từ một source mới chiếm nhiều traffic, hoặc một subgroup nhỏ nhưng tác động lớn.

Đảm bảo mỗi slice đủ dữ liệu. Báo sample count và uncertainty; không suy diễn từ vài trường hợp.

### 15.4. Chọn hành động theo nguyên nhân

| Nguyên nhân khả dĩ | Bằng chứng cần kiểm tra | Hành động phù hợp |
|---|---|---|
| Schema/preprocessing bug | Contract violation, input tensor mismatch | Sửa pipeline, replay kiểm thử |
| Input source mới | Drift tập trung ở source | Validate source, calibration/evaluation riêng |
| Label/prior shift | Class prevalence và mature labels | Đánh giá lại threshold/cost, có thể recalibrate |
| Concept drift | Task metric giảm dù input marginal ổn định | Thu thập nhãn mới, đánh giá/fine-tune/retrain |
| Quantization/export regression | Float tốt, deployed artifact sai | Kiểm tra conversion/backend, rollback |
| Service overload | Latency/timeout/resource tăng | Scale, batching, queue hoặc rollback runtime |
| Label pipeline bug | Join rate, delay hoặc label definition đổi | Sửa label pipeline trước khi kết luận |

### 15.5. Retraining không phải phản ứng mặc định

Trước khi retrain:
- Xác nhận drift không phải data corruption.
- Xác nhận label mới đáng tin cậy.
- Kiểm tra class/selection bias.
- Xác định train/validation split theo thời gian hoặc entity.
- Đánh giá candidate trên test độc lập.
- So sánh với model hiện tại theo cùng protocol.
- Có canary và rollback.

Retraining trên dữ liệu production chưa kiểm tra có thể học nhầm lỗi upstream hoặc feedback loop.

## 16. Những lỗi thường gặp

**Coi mọi feature drift là model failure.** Drift chỉ là tín hiệu thay đổi phân phối; phải đối chiếu task performance và tác động.

**Coi không có feature drift là bảo đảm model tốt.** Concept drift có thể thay đổi \(P(Y\mid X)\) mà marginal input distribution ít thay đổi.

**Dùng prediction distribution thay cho ground truth.** Prediction drift không trực tiếp cho biết label distribution hay accuracy.

**Chỉ nhìn p-value.** P-value phụ thuộc sample size; báo thêm effect size, count và task impact.

**Không cố định bin edges.** PSI giữa hai cửa sổ không còn so sánh nhất quán nếu binning thay đổi.

**Bỏ qua missing và invalid values.** Loại NaN trước khi tính drift nhưng không báo missing rate sẽ che giấu lỗi chất lượng dữ liệu.

**Dùng training data làm baseline duy nhất.** Training distribution có thể khác validation và stable production.

**Không xử lý mùa vụ.** Biến động tuần/ngày có thể tạo alert lặp lại.

**Đánh giá bằng nhãn chưa mature.** Label delay có thể làm metric gần đây bị thiên lệch.

**Không theo dõi slice.** Metric tổng thể có thể che giấu regression theo source hoặc subgroup.

**Retrain tự động khi có drift.** Có thể đưa data corruption hoặc feedback bias vào model mới.

**Không version hóa model và policy.** Không thể phân biệt drift với thay đổi threshold hoặc runtime.

**Log toàn bộ raw input không cần thiết.** Tăng rủi ro privacy và chi phí lưu trữ. Chỉ lưu trường cần thiết và có kiểm soát.

## 17. Bài tập thực hành

### Bài 1. Phân biệt drift

Một classifier nhận ảnh từ camera. Sau khi triển khai, brightness distribution thay đổi, class prediction frequency cũng đổi, nhưng accuracy trên nhãn đã mature chưa thay đổi đáng kể.

1. Những loại drift nào có thể đang xảy ra?
2. Vì sao chưa thể kết luận model degradation?
3. Cần theo dõi thêm những gì?

### Bài 2. PSI

Reference data có tỷ lệ theo ba bin là [0.5, 0.3, 0.2]. Production có tỷ lệ [0.3, 0.4, 0.3].

1. Viết công thức PSI cho ba bin.
2. Nêu vai trò của epsilon khi có bin bằng 0.
3. Vì sao không nên áp dụng một PSI threshold cho mọi feature?

### Bài 3. Delayed labels

Một hệ thống phát hiện gian lận chỉ xác nhận nhãn sau 30 ngày. Dashboard hiện tại tính tất cả giao dịch chưa có nhãn là negative.

1. Metric có thể bị thiên lệch theo hướng nào?
2. Cần định nghĩa label maturity ra sao?
3. Nên báo label coverage và delay như thế nào?

### Bài 4. Chọn drift detector

Một pipeline có các feature: tuổi (continuous), quốc gia (categorical), vector embedding và output confidence.

1. Chọn phương pháp phù hợp cho từng loại.
2. Nêu một hạn chế của univariate tests.
3. Vì sao cần effect size và sample count?

### Bài 5. Incident response

Sau một lần cập nhật preprocessing, p95 latency tăng, missing rate tăng và F1 giảm trên một source cụ thể.

1. Những giả thuyết nguyên nhân nào cần kiểm tra?
2. Thứ tự triage nên như thế nào?
3. Hành động giảm thiểu tức thời nào có thể phù hợp?
4. Khi nào mới nên retrain?

### Bài 6. Thiết kế monitoring plan

Thiết kế monitoring plan cho một model production. Nêu baseline, window, input checks, drift metrics, prediction metrics, delayed-label metrics, slices, alert thresholds, owner, runbook và rollback criteria.

### Gợi ý tự đối chiếu

**Bài 1.**

Có input/covariate drift ở brightness và prediction drift ở class frequency. Chưa có bằng chứng performance degradation vì accuracy mature chưa giảm đáng kể. Tiếp tục theo dõi slice theo camera/brightness, confidence, calibration, label coverage, data quality và task metric theo thời gian.

**Bài 2.**

\[
PSI=\sum_{i=1}^{3}(p_i-q_i)\ln(p_i/q_i).
\]

Thay từng cặp tỷ lệ vào công thức. Epsilon tránh log(0) và chia cho 0; cần smoothing nhất quán rồi chuẩn hóa lại. Ngưỡng phụ thuộc binning, sample size, feature sensitivity và baseline variability.

**Bài 3.**

Nếu coi mọi giao dịch chưa xác nhận là negative, positive cases có thể bị tính sai thành false negative hoặc làm metric lệch tùy định nghĩa. Chỉ đánh giá cohort đã đủ 30 ngày hoặc maturity rule tương ứng; báo label coverage, age distribution và tỷ lệ label bị sửa.

**Bài 4.**

Tuổi: PSI, KS hoặc Wasserstein; quốc gia: category rate, JSD hoặc chi-square; embedding: MMD hoặc classifier-based two-sample test; confidence: histogram/quantile, JSD/PSI và calibration khi có nhãn. Univariate tests bỏ qua tương quan feature. Effect size cho biết độ lớn thay đổi; sample count giúp diễn giải độ ổn định.

**Bài 5.**

Kiểm tra preprocessing version, feature contract, input dtype/range và source-specific transform; sau đó kiểm tra model/runtime resource và label join. Có thể rollback preprocessing, route source lỗi sang pipeline ổn định hoặc tăng review. Chỉ retrain sau khi xác nhận data/labels hợp lệ và candidate vượt evaluation độc lập.

**Bài 6.**

Một plan tốt có frozen và rolling baselines, cửa sổ phù hợp volume, data contract, drift detectors theo loại feature, output score/deferral monitoring, delayed-label task metrics, slice metrics, alert severity có persistence và owner. Runbook phải chỉ rõ triage, mitigation, rollback và điều kiện retrain.

## 18. Checklist monitoring sau triển khai

- **Baseline:** lưu validation và stable production reference.
- **Versioning:** model, feature pipeline, policy, runtime và data schema.
- **Input contract:** type, range, missing, freshness, duplicate và schema checks.
- **Data quality:** theo dõi null, non-finite, out-of-range và modality-specific quality.
- **Input drift:** chọn PSI/KS/Wasserstein/JSD/MMD theo loại feature.
- **Prediction drift:** class frequency, score, confidence, entropy và deferral.
- **Ground truth:** ghép nhãn theo sample ID và maturity rule.
- **Performance:** task metrics, confidence intervals và per-slice results.
- **Calibration:** ECE/Brier/NLL khi labels đã mature.
- **Operations:** latency, throughput, timeout, error rate và resource.
- **Windows:** frozen, rolling và seasonal baselines nếu cần.
- **Alerting:** effect size, sample count, persistence và severity.
- **Triage:** kiểm tra pipeline, model version, slices và label integrity.
- **Mitigation:** rollback, route, review, recalibrate hoặc retrain theo nguyên nhân.
- **Privacy:** giới hạn raw input logs, access và retention.
- **Audit:** lưu alert, quyết định, owner, model artifact và kết quả sau xử lý.

**Ghi nhớ:** Monitoring production phải quan sát input/data quality, prediction output và task performance cùng lúc. Covariate shift, label shift, concept drift, prediction drift và training-serving skew mô tả các thay đổi khác nhau. PSI, KS, Wasserstein, JSD và MMD cung cấp tín hiệu thống kê, nhưng không tự chứng minh model đã giảm chất lượng. Khi nhãn đến trễ, cần ghép đúng sample ID và chỉ đánh giá cohort đã mature. Hãy kết hợp effect size, sample count, task metrics, slice analysis và service SLO; điều tra nguyên nhân trước khi recalibrate, retrain hoặc rollback.

