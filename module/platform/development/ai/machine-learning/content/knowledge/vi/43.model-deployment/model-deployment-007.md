# Theo dõi data drift, concept drift và chất lượng khi nhãn đến trễ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt data drift, covariate shift, label/prior shift và concept drift.
2. Giải thích vì sao thay đổi phân phối đầu vào không tự chứng minh mô hình đã giảm chất lượng.
3. Thiết kế baseline và cửa sổ theo dõi phù hợp với mùa vụ, cohort và độ trễ dữ liệu.
4. Theo dõi chất lượng dữ liệu, feature, prediction, nhãn và hiệu năng theo từng nhóm.
5. Chọn chỉ số drift như PSI, KS, Jensen-Shannon divergence hoặc MMD đúng phạm vi.
6. Phát hiện chất lượng mô hình khi ground truth chỉ đến sau nhiều giờ, ngày hoặc tuần.
7. Tránh đánh giá sai do cohort chưa đủ thời gian trưởng thành hoặc nhãn đến không ngẫu nhiên.
8. Thiết kế cảnh báo có ngưỡng, độ lớn thực tế, thời gian duy trì và quy trình điều tra.
9. Phân biệt cảnh báo drift với quyết định rollback, hiệu chỉnh hoặc huấn luyện lại.
10. Xây dựng quy trình monitoring có thể kiểm toán từ prediction log đến hành động vận hành.

Bài thuộc chương **Triển khai mô hình** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trọng tâm là theo dõi mô hình sau triển khai khi dữ liệu thực tế thay đổi và nhãn đúng không xuất hiện ngay. Monitoring tốt phải phân biệt tín hiệu bất thường của dữ liệu với suy giảm chất lượng dự đoán; đồng thời ghi nhận độ trễ nhãn để không so sánh những cohort chưa có đủ thời gian quan sát.

## 1. Vì sao cần theo dõi mô hình sau triển khai?

Hiệu năng đo trên validation/test chỉ mô tả mô hình trong dữ liệu và thời điểm đánh giá đó. Sau khi triển khai, hệ thống có thể gặp:

- Khách hàng mới có đặc điểm khác tập huấn luyện.
- Quy trình nghiệp vụ hoặc chính sách thay đổi.
- Thiết bị cảm biến được thay thế hoặc hiệu chuẩn lại.
- Nguồn dữ liệu đổi schema, đơn vị hoặc cách tính.
- Hành vi người dùng thay đổi theo mùa vụ hoặc sự kiện.
- Quan hệ giữa feature và outcome thay đổi.
- Nhãn chỉ được xác nhận sau khi sự kiện thực tế xảy ra.

Ví dụ mô hình dự đoán giao dịch gian lận cần theo dõi ngay phân phối số tiền, quốc gia, thiết bị và score dự đoán. Nhưng nhãn chargeback có thể chỉ đến sau vài tuần. Nếu chờ đủ nhãn mới phát hiện mọi vấn đề, hệ thống có thể vận hành lâu trong trạng thái suy giảm. Nếu chỉ dựa vào feature drift để tuyên bố mô hình kém, nhóm vận hành có thể retrain không cần thiết.

Vì vậy, monitoring cần nhiều lớp tín hiệu và phải ghi rõ tín hiệu nào là proxy, tín hiệu nào là đánh giá chất lượng thực tế.

## 2. Phân biệt data drift và concept drift

### 2.1. Data drift

Data drift là thay đổi trong phân phối dữ liệu đầu vào theo thời gian. Nếu \(X\) là vector feature, ta quan sát:

\[
P_t(X)\ne P_{ref}(X),
\]

trong đó \(P_{ref}\) là phân phối tham chiếu và \(P_t\) là phân phối ở thời điểm hiện tại.

Ví dụ:

- Tỷ lệ người dùng mobile tăng.
- Số tiền giao dịch trung bình thay đổi.
- Tỷ lệ feature missing tăng sau một lần nâng cấp upstream.
- Nguồn ảnh mới có độ sáng khác trước.

Data drift có thể phản ánh thay đổi thật của population, thay đổi quy trình thu thập hoặc lỗi kỹ thuật trong pipeline.

### 2.2. Concept drift

Concept drift là thay đổi trong quan hệ giữa feature và target:

\[
P_t(Y\mid X)\ne P_{ref}(Y\mid X).
\]

Ví dụ:

- Hành vi từng dự báo gian lận nay trở nên phổ biến ở giao dịch hợp lệ.
- Chính sách tín dụng thay đổi khiến cùng một hồ sơ có outcome khác.
- Quan hệ giữa mức sử dụng sản phẩm và churn thay đổi sau khi sản phẩm được thiết kế lại.

Concept drift có thể xảy ra ngay cả khi phân phối \(P(X)\) gần như không đổi. Vì vậy, chỉ theo dõi feature distribution là chưa đủ.

### 2.3. Label/prior shift

Label shift (còn gọi prior probability shift trong một số tài liệu) là thay đổi phân phối nhãn:

\[
P_t(Y)\ne P_{ref}(Y),
\]

trong khi một giả định thường được xem xét là \(P(X\mid Y)\) tương đối ổn định.

Ví dụ tỷ lệ gian lận tăng từ 0,5% lên 1,5%. Thay đổi prevalence có thể làm precision, calibration và số cảnh báo thay đổi dù khả năng xếp hạng có điều kiện chưa chắc giảm.

### 2.4. Covariate shift

Covariate shift là trường hợp phân phối feature thay đổi:

\[
P_t(X)\ne P_{ref}(X),
\]

nhưng quan hệ \(P(Y\mid X)\) được giả định ổn định. Đây là giả định có thể dùng trong một số phương pháp điều chỉnh phân phối, nhưng phải kiểm tra và không mặc định đúng.

Các thuật ngữ này mô tả những khía cạnh khác nhau của thay đổi dữ liệu. Một hệ thống có thể đồng thời có data drift, label shift và concept drift.

## 3. Drift không đồng nghĩa mô hình giảm chất lượng

Data drift là tín hiệu cần điều tra, không phải bằng chứng trực tiếp rằng model performance đã giảm.

Ví dụ:

- Tỷ lệ người dùng mobile tăng nhưng mô hình hoạt động tốt như cũ trên nhóm mobile.
- Một feature thay đổi phân phối nhưng mô hình hầu như không sử dụng feature đó.
- Feature drift xảy ra trong một segment nhỏ, không ảnh hưởng metric tổng.
- Dữ liệu thay đổi theo mùa vụ đã biết và mô hình được thiết kế để xử lý.

Ngược lại, mô hình có thể giảm chất lượng do concept drift dù feature distribution không thay đổi rõ rệt. Cần đánh giá bằng nhãn thực tế khi nhãn đã đủ trưởng thành, kết hợp proxy và kiểm tra theo slice trong thời gian chờ.

## 4. Monitoring cần những lớp tín hiệu nào?

Một hệ thống monitoring thực tế nên theo dõi nhiều lớp:

| Lớp | Ví dụ tín hiệu | Câu hỏi |
|---|---|---|
| Data quality | Schema, null rate, range, freshness | Dữ liệu có đúng và đến đủ không? |
| Feature drift | Mean, quantile, PSI, KS, MMD | Đầu vào có đổi phân phối không? |
| Prediction drift | Score distribution, class rate, threshold crossing | Đầu ra mô hình có đổi không? |
| Label/outcome | Prevalence, label delay, missing label rate | Outcome thực tế có đổi không? |
| Model quality | Precision, recall, F1, MAE, calibration | Mô hình còn dự đoán tốt không? |
| Operational | Latency, error rate, throughput, cost | Dịch vụ có vận hành đúng không? |
| Segment/fairness | Metric theo nhóm, coverage, error gap | Có nhóm nào bị ảnh hưởng không? |

Không một chỉ số nào thay thế được tất cả lớp còn lại.

## 5. Thiết kế baseline và cửa sổ thời gian

### 5.1. Baseline

Baseline là dữ liệu tham chiếu dùng để so sánh dữ liệu hiện tại. Có thể chọn:

- Tập train sau khi đã làm sạch và xác định schema.
- Tập validation/test đại diện cho giai đoạn triển khai ban đầu.
- Một giai đoạn production đã được xác nhận là hoạt động bình thường.
- Baseline riêng cho từng mùa vụ hoặc segment nếu khác biệt có quy luật.

Không nên dùng một baseline cũ mãi mãi nếu population và quy trình đã thay đổi hợp lệ. Nhưng cũng không tự động cập nhật baseline mỗi ngày: việc đó có thể làm drift kéo dài bị hấp thụ dần mà không ai nhận ra.

### 5.2. Cửa sổ quan sát

Có thể dùng:

- Rolling window: 7 ngày gần nhất, 30 ngày gần nhất.
- Tumbling window: các tuần/tháng không chồng lấn.
- Cohort window: nhóm bản ghi được tạo trong cùng khoảng thời gian.
- Event-time window: dựa trên thời điểm sự kiện thực sự xảy ra.

Chọn cửa sổ đủ lớn để có mẫu đại diện, nhưng đủ ngắn để phát hiện thay đổi kịp thời. Với lớp hiếm, cửa sổ quá ngắn có thể có quá ít positive examples.

### 5.3. Mùa vụ và ngày đặc biệt

So sánh ngày thường với ngày lễ, đầu tháng hoặc chiến dịch lớn có thể tạo cảnh báo drift giả. Nên so sánh với baseline cùng mùa vụ, cùng ngày trong tuần hoặc cùng loại chiến dịch khi có căn cứ.

## 6. Theo dõi chất lượng dữ liệu trước khi đo drift

Trước khi so sánh phân phối, kiểm tra:

- Schema và kiểu dữ liệu.
- Feature mới/mất, tên cột và đơn vị.
- Null rate, sentinel values và tỷ lệ parse lỗi.
- Miền hợp lệ, min/max và quantiles.
- Tỷ lệ duplicate và khóa định danh.
- Freshness, độ trễ ingestion và số bản ghi mỗi cửa sổ.
- Thứ tự thời gian và tính duy nhất của event.

Một thay đổi đơn vị từ đồng sang nghìn đồng có thể tạo PSI rất lớn, nhưng nguyên nhân là lỗi pipeline. Một feature bị null toàn bộ có thể làm score thay đổi mà không phải concept drift.

Data quality checks cần chạy trước hoặc song song với drift checks để giúp phân biệt thay đổi nghiệp vụ và lỗi kỹ thuật.

## 7. Đo drift cho feature số

### 7.1. Population Stability Index (PSI)

PSI so sánh tỷ lệ quan sát trong các bin của baseline và current window:

\[
PSI=\sum_{i=1}^{k}(p_i-q_i)\ln\left(\frac{p_i}{q_i}\right),
\]

trong đó \(p_i\) là tỷ lệ baseline ở bin i và \(q_i\) là tỷ lệ current ở cùng bin.

Các bin phải được xác định nhất quán, thường dựa trên baseline. Cần xử lý bin có tỷ lệ 0 bằng epsilon hoặc quy tắc smoothing được ghi rõ.

PSI đo độ khác biệt phân phối theo cách chia bin; nó không trực tiếp đo suy giảm performance hay quan hệ nhân quả. Các ngưỡng như 0,1 hoặc 0,25 chỉ là quy ước tham khảo trong một số quy trình, không phải ngưỡng phổ quát.

### 7.2. Kolmogorov–Smirnov (KS)

KS hai mẫu so sánh hàm phân phối tích lũy thực nghiệm của hai mẫu số. Nó hữu ích để phát hiện khác biệt phân phối, nhưng p-value rất nhạy với sample size: dữ liệu lớn có thể làm khác biệt nhỏ trở nên có ý nghĩa thống kê.

Vì vậy nên báo cả effect size/độ lớn khác biệt và ý nghĩa thực tế, không chỉ p-value.

### 7.3. Wasserstein distance

Wasserstein distance đo chi phí vận chuyển khối lượng xác suất giữa hai phân phối. Với feature có ý nghĩa đơn vị, nó có thể dễ diễn giải hơn một số chỉ số khác, nhưng scale feature ảnh hưởng mạnh đến trị số.

Chuẩn hóa hoặc đặt ngưỡng theo domain nếu so sánh nhiều feature có đơn vị khác nhau.

## 8. Drift cho feature categorical và dữ liệu nhiều chiều

Với feature categorical, có thể so sánh:

- Tỷ lệ từng category.
- Jensen-Shannon divergence.
- Chi-square test khi điều kiện áp dụng phù hợp.
- Tỷ lệ category mới/unknown.

Với dữ liệu nhiều chiều, từng feature riêng lẻ có thể ổn định trong khi quan hệ giữa chúng thay đổi. Một số lựa chọn:

- MMD (Maximum Mean Discrepancy).
- Classifier-based two-sample test.
- Distance trong embedding đã được định nghĩa.
- Theo dõi correlation hoặc feature interaction.

Các phép đo nhiều chiều có thể nhạy với lựa chọn kernel, bandwidth, scaling và sample size. Cần xác định baseline và ngưỡng qua dữ liệu lịch sử hoặc mô phỏng thay vì chọn tùy ý.

## 9. Theo dõi prediction drift

Ngay cả khi chưa có nhãn, có thể theo dõi:

- Phân phối score/probability.
- Tỷ lệ dự đoán từng lớp.
- Tỷ lệ vượt threshold.
- Số lượng cảnh báo mỗi giờ/ngày.
- Score theo segment, nguồn dữ liệu và phiên bản model.

Prediction drift giúp phát hiện hệ thống đang thay đổi cách phản hồi. Nhưng prediction drift không đồng nghĩa concept drift: nó có thể do input drift, threshold/config thay đổi, traffic mix thay đổi hoặc bug ở post-processing.

Nếu class rate dự đoán tăng đột ngột, cần kiểm tra upstream feature, model version, threshold và phân phối traffic trước khi kết luận mô hình suy giảm.

## 10. Chất lượng mô hình khi nhãn đến trễ

Trong nhiều ứng dụng, target chỉ có sau khi một sự kiện hoàn tất:

- Chargeback/gian lận cần thời gian xác nhận.
- Khách hàng churn chỉ được xác định sau một khoảng không hoạt động.
- Giao hàng trễ chỉ biết sau khi đơn được giao.
- Vỡ nợ chỉ được xác nhận sau thời gian theo dõi.
- Lỗi bảo hành chỉ xuất hiện khi khách hàng gửi yêu cầu.

Do đó, không thể đánh giá chất lượng trên tất cả prediction mới nhất ngay lập tức. Những bản ghi chưa có nhãn không phải negative examples; chúng là pending/unlabeled tại thời điểm báo cáo.

## 11. Prediction log cần lưu những gì?

Mỗi dự đoán nên có một bản ghi có thể nối với outcome sau này:

- Prediction ID duy nhất.
- Entity/event ID hoặc khóa liên kết đã được kiểm soát quyền riêng tư.
- Prediction timestamp và event timestamp.
- Model version và feature schema version.
- Score/probability, predicted class và threshold.
- Snapshot hoặc reference của feature đầu vào tại prediction time.
- Source/system version và các thông tin cohort cần thiết.
- Label status: pending, observed, adjudicated, unavailable hoặc invalid.
- Label timestamp, outcome window và nguồn nhãn khi có.

Không chỉ lưu feature mới nhất của entity. Khi nhãn đến, cần đánh giá mô hình trên đúng feature snapshot đã tạo ra prediction ban đầu.

## 12. Label delay, maturity và censoring

### 12.1. Label delay

Label delay là khoảng thời gian từ prediction/event đến lúc nhãn được quan sát hoặc xác nhận.

\[
Delay_i=t_{label,i}-t_{prediction,i}.
\]

Phân phối delay có thể khác nhau theo lớp, segment, nguồn hoặc loại outcome. Ví dụ giao dịch hợp lệ có thể được xác nhận nhanh, trong khi chargeback thường đến muộn.

### 12.2. Cohort maturity

Một cohort chỉ nên được đánh giá trên outcome khi đã qua đủ thời gian quan sát theo định nghĩa target và quy trình nhãn.

Nếu target là churn trong 30 ngày, prediction mới 5 ngày chưa thể được coi là “không churn”. Nếu label delay thường là 10 ngày sau khi hết cửa sổ, cohort có thể cần 40 ngày mới đủ trưởng thành.

### 12.3. Censoring và nhãn chưa quan sát

Một số bản ghi chưa có nhãn vì chưa đủ thời gian theo dõi; một số khác không bao giờ được quan sát hoặc bị mất liên lạc. Đây có thể là censoring hoặc missing outcome, không phải negative label.

Nếu xác suất nhãn được quan sát phụ thuộc vào feature hoặc outcome, metric tính trên các bản ghi có nhãn có thể bị selection bias. Cần phân tích coverage/label availability theo segment và thời gian.

## 13. Đánh giá trên cohort đã trưởng thành

Một cách tiếp cận:

1. Chia prediction thành cohort theo event/prediction date.
2. Định nghĩa outcome window và thời gian label maturation.
3. Xác định cohort đã đủ tuổi theo quy tắc được phê duyệt.
4. Chỉ tính metric trên cohort trưởng thành và có nhãn hợp lệ.
5. Báo coverage: bao nhiêu prediction có nhãn, pending và unavailable.
6. So sánh metric theo cohort, không gộp mọi thời điểm một cách mù quáng.

Có thể dùng maturity lag dựa trên phân phối label delay lịch sử, ví dụ chọn mốc mà 95% nhãn thường đã đến. Nhưng percentile đó phải được xác nhận theo outcome và segment; nó không biến 5% còn lại thành negative.

## 14. Metric phù hợp khi nhãn đến trễ

Khi nhãn đã đủ:

- Classification: precision, recall, F1, balanced accuracy, PR-AUC, ROC-AUC và confusion matrix.
- Regression: MAE, RMSE, median absolute error, residual distribution.
- Probability: log loss, Brier score, calibration curve.
- Ranking: NDCG@K, Recall@K hoặc metric theo thứ tự ưu tiên.

Khi nhãn chưa đủ, có thể theo dõi proxy như score distribution, feature drift, tỷ lệ cảnh báo, review rate hoặc kết quả kiểm tra thủ công. Phải ghi rõ proxy không thay thế ground truth và có thể bị lệch.

## 15. Nhãn đến không ngẫu nhiên: cảnh giác selection bias

Ví dụ hệ thống chỉ gửi giao dịch score cao cho nhóm điều tra. Nhãn xác nhận gian lận vì vậy chủ yếu có ở giao dịch đã bị đánh dấu; giao dịch score thấp ít được điều tra.

Nếu tính precision/recall chỉ trên các giao dịch được điều tra, ta có thể đánh giá sai toàn bộ population. Đây là selective labeling/verification bias.

Hướng xử lý có thể gồm:

- Lấy mẫu kiểm tra ngẫu nhiên ở nhiều mức score.
- Ghi xác suất được chọn để review và quy trình lựa chọn.
- Duy trì một tập audit độc lập.
- Dùng phương pháp điều chỉnh selection bias nếu có giả định và dữ liệu cần thiết.
- Báo coverage và phạm vi mà metric đại diện.

Không mặc định các nhãn đã quan sát là đại diện cho toàn bộ traffic.

## 16. Concept drift detection khi nhãn đến muộn

Concept drift khó xác nhận trực tiếp khi target chưa đến. Có thể dùng các lớp tín hiệu:

- Feature/prediction drift để phát hiện thay đổi đầu vào hoặc phản hồi mô hình.
- Delayed-label metrics để xác nhận chất lượng khi outcome đủ trưởng thành.
- Error rate theo cohort và segment sau khi nhãn đến.
- Proxy từ human review hoặc kiểm tra thủ công có thiết kế lấy mẫu rõ.
- Domain/operational events như thay đổi chính sách, sản phẩm hoặc quy trình.

Các detector như DDM, EDDM, ADWIN hoặc Page-Hinkley có thể phát hiện thay đổi trong chuỗi error/metric hoặc statistic theo cách triển khai. Chúng cần stream đầu vào phù hợp và giả định riêng; nếu dùng nhãn trễ, phải cập nhật detector theo thời điểm nhãn thực sự đến và xử lý cohort/time alignment.

Không đưa prediction chưa có nhãn vào detector như thể đã biết đúng/sai.

## 17. Thiết kế cảnh báo drift

Một cảnh báo tốt cần nhiều điều kiện:

1. **Ngưỡng thống kê:** mức khác biệt so với baseline.
2. **Ngưỡng thực tế:** thay đổi có đủ lớn để ảnh hưởng vận hành không?
3. **Sample size:** cửa sổ có đủ quan sát để kết luận không?
4. **Persistence:** tín hiệu tồn tại bao lâu hoặc lặp lại mấy cửa sổ?
5. **Segment:** thay đổi nằm ở nhóm nào?
6. **Data quality:** có lỗi schema, freshness hoặc pipeline không?
7. **Action owner:** ai nhận và điều tra cảnh báo?

Ví dụ chỉ cảnh báo khi PSI vượt ngưỡng đã hiệu chỉnh, có đủ số mẫu và kéo dài hai cửa sổ liên tiếp. Con số cụ thể phải được backtest trên lịch sử; không sao chép ngưỡng từ một bài viết khác.

Theo dõi nhiều feature cùng lúc làm tăng false alarms. Cần quản lý multiple testing, ưu tiên feature quan trọng hoặc dùng quy trình cảnh báo phân tầng.

## 18. Phân biệt cảnh báo với hành động

Một drift alert không tự động có nghĩa phải retrain. Quy trình điều tra:

1. Kiểm tra pipeline/schema/unit/freshness.
2. Xác định thay đổi có phải mùa vụ hoặc thay đổi traffic hợp lệ không.
3. Xác định segment và feature liên quan.
4. Kiểm tra prediction distribution và threshold.
5. Khi nhãn trưởng thành, xem performance và calibration.
6. So sánh với model champion/challenger trên dữ liệu phù hợp.
7. Quyết định tiếp tục theo dõi, sửa dữ liệu, hiệu chỉnh threshold, retrain hoặc rollback.

Retrain trên dữ liệu mới nhưng nhãn sai, lệch hoặc chưa trưởng thành có thể làm mô hình tệ hơn. Cần xác nhận nhãn và kiểm tra leakage trước khi dùng dữ liệu mới để huấn luyện.

## 19. Monitoring theo segment và fairness

Metric tổng có thể che giấu một nhóm bị suy giảm. Nên theo dõi theo:

- Khu vực, kênh, loại thiết bị.
- Nhóm sản phẩm hoặc loại giao dịch.
- Cohort mới/cũ.
- Nhóm có đủ nhãn và nhóm thường thiếu nhãn.
- Các nhóm được phép và phù hợp về pháp lý/đạo đức để audit fairness.

Với mỗi segment, báo số mẫu, label coverage, prevalence, metric và khoảng bất định. Không công bố kết luận chắc chắn cho nhóm có quá ít quan sát. Bảo vệ dữ liệu cá nhân và giới hạn quyền truy cập khi lưu prediction log.

## 20. Ví dụ Python: tính PSI với bins cố định từ baseline

Ví dụ dưới đây dùng bin edges được tính từ baseline và áp dụng nguyên vẹn cho current window. Epsilon giúp xử lý bin có tỷ lệ bằng 0; sau smoothing, các tỷ lệ được chuẩn hóa lại. Kết quả cần được xem cùng sample size và data quality.

~~~python
import numpy as np
import pandas as pd

def calculate_psi(reference, current, bins=10, epsilon=1e-6):
    reference = pd.Series(reference).dropna().to_numpy()
    current = pd.Series(current).dropna().to_numpy()

    if len(reference) == 0 or len(current) == 0:
        raise ValueError("Both windows must contain non-missing values.")

    edges = np.unique(
        np.quantile(reference, np.linspace(0, 1, bins + 1))
    )
    if len(edges) < 2:
        edges = np.array([-np.inf, reference[0], np.inf])

    edges[0] = -np.inf
    edges[-1] = np.inf

    ref_counts, _ = np.histogram(reference, bins=edges)
    cur_counts, _ = np.histogram(current, bins=edges)

    p = ref_counts / ref_counts.sum()
    q = cur_counts / cur_counts.sum()
    p = np.clip(p, epsilon, None)
    q = np.clip(q, epsilon, None)
    p = p / p.sum()
    q = q / q.sum()

    return float(np.sum((p - q) * np.log(p / q)))

psi = calculate_psi(
    reference=reference_df["transaction_amount"],
    current=current_df["transaction_amount"],
    bins=10,
)
print("PSI:", psi)
~~~

Nếu baseline có nhiều giá trị trùng khiến quantile edges bị lặp, số bin thực tế có thể ít hơn yêu cầu. Với categorical feature hoặc dữ liệu có sentinel values, cần định nghĩa bin/category riêng và không gộp missing thành giá trị số bình thường một cách vô thức.

## 21. Ví dụ Python: theo dõi label maturity và coverage

Giả sử mỗi dòng prediction có prediction_time, label_time và label nhị phân (lớp dương mã hóa là 1); target được xác nhận trong vòng 30 ngày, sau đó có thể cần thêm thời gian xử lý nhãn. Ví dụ minh họa cohort đã đủ 40 ngày tính từ prediction time.

~~~python
import pandas as pd
from sklearn.metrics import precision_score, recall_score, f1_score

predictions["prediction_time"] = pd.to_datetime(
    predictions["prediction_time"], utc=True
)
predictions["label_time"] = pd.to_datetime(
    predictions["label_time"], utc=True
)

as_of = pd.Timestamp.now(tz="UTC")
maturity_days = 40
cutoff = as_of - pd.Timedelta(days=maturity_days)

eligible = predictions[
    predictions["prediction_time"] <= cutoff
].copy()

eligible["has_label"] = (
    eligible["label"].notna()
    & eligible["label_time"].notna()
)

coverage = eligible["has_label"].mean()
scored = eligible[eligible["has_label"]].copy()

print("Eligible predictions:", len(eligible))
print("Label coverage:", coverage)
print("Pending/unlabeled:", len(eligible) - len(scored))

if len(scored) > 0:
    print("Precision:", precision_score(
        scored["label"], scored["prediction"], zero_division=0
    ))
    print("Recall:", recall_score(
        scored["label"], scored["prediction"], zero_division=0
    ))
    print("F1:", f1_score(
        scored["label"], scored["prediction"], zero_division=0
    ))
~~~

Mốc 40 ngày chỉ là giả định minh họa; cần ước lượng maturity lag từ phân phối label delay và định nghĩa outcome thực tế. Code trên chưa xử lý censoring hoặc selective labeling. Phải báo label coverage theo segment và không coi pending là negative.

## 22. Ví dụ Python: theo dõi chất lượng theo cohort

Khi có nhãn trễ, cohort là đơn vị quan trọng để nhìn xu hướng hiệu năng theo thời gian. Ví dụ dưới đây nhóm prediction theo tháng tạo prediction, chỉ giữ cohort đã đủ 40 ngày và tính label coverage trên toàn bộ prediction đủ tuổi. Nhãn là nhị phân với lớp dương mã hóa là 1.

~~~python
import pandas as pd
from sklearn.metrics import precision_score, recall_score, f1_score

predictions["prediction_time"] = pd.to_datetime(
    predictions["prediction_time"], utc=True
)
predictions["label_time"] = pd.to_datetime(
    predictions["label_time"], utc=True
)

as_of = pd.Timestamp.now(tz="UTC")
maturity_days = 40
cutoff = as_of - pd.Timedelta(days=maturity_days)
eligible = predictions[
    predictions["prediction_time"] <= cutoff
].copy()
eligible["cohort_month"] = (
    eligible["prediction_time"].dt.strftime("%Y-%m")
)

def cohort_metrics(group):
    has_label = (
        group["label"].notna()
        & group["label_time"].notna()
        & (group["label_time"] <= as_of)
    )
    scored = group.loc[has_label]
    result = {
        "n_eligible": len(group),
        "n_labeled": len(scored),
        "label_coverage": has_label.mean(),
        "prevalence": float("nan"),
        "precision": float("nan"),
        "recall": float("nan"),
        "f1": float("nan"),
    }
    if len(scored):
        result.update({
            "prevalence": scored["label"].mean(),
            "precision": precision_score(
                scored["label"], scored["prediction"], zero_division=0
            ),
            "recall": recall_score(
                scored["label"], scored["prediction"], zero_division=0
            ),
            "f1": f1_score(
                scored["label"], scored["prediction"], zero_division=0
            ),
        })
    return pd.Series(result)

report = eligible.groupby("cohort_month").apply(cohort_metrics)
print(report)
~~~

Mỗi cohort được lọc theo maturity cutoff trước khi tính metric. Label coverage dùng toàn bộ prediction đủ tuổi làm mẫu số; precision/recall/F1 chỉ tính trên bản ghi có nhãn hợp lệ. Mốc 40 ngày chỉ là giả định minh họa và cần được hiệu chỉnh theo outcome window cùng phân phối label delay. Code chưa xử lý censoring hoặc selective labeling; cần kiểm tra việc nhãn đến có phụ thuộc score/segment hay không.

## 23. Ví dụ Python: giám sát schema, missing rate và score

~~~python
import pandas as pd

def monitor_window(frame, feature_columns, score_column):
    summary = {
        "row_count": len(frame),
        "score_mean": frame[score_column].mean(),
        "score_p50": frame[score_column].quantile(0.50),
        "score_p95": frame[score_column].quantile(0.95),
    }

    for column in feature_columns:
        summary[f"{column}__missing_rate"] = frame[column].isna().mean()

    return pd.Series(summary)

feature_columns = ["transaction_amount", "account_age_days"]
baseline_summary = monitor_window(
    baseline_frame, feature_columns, "prediction_score"
)
current_summary = monitor_window(
    current_frame, feature_columns, "prediction_score"
)

print(pd.concat(
    [baseline_summary.rename("baseline"),
     current_summary.rename("current")],
    axis=1,
))
~~~

Summary này là lớp kiểm tra nhanh, chưa thay thế schema validation, distribution tests hoặc metric trên nhãn. Trong hệ thống thật, cần kiểm tra cột tồn tại, kiểu dữ liệu, timezone, đơn vị và sample size trước khi tính.

## 24. Những lỗi thường gặp khi monitoring

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi mọi data drift là model failure | Retrain không cần thiết | Xác nhận bằng performance và điều tra nguyên nhân |
| Chỉ theo dõi feature drift | Bỏ lỡ concept drift khi P(X) ổn định | Theo dõi delayed-label quality |
| Coi pending label là negative | Metric sai và lạc quan/bi quan giả | Dùng trạng thái pending và maturity rule |
| So sánh cohort chưa trưởng thành | Cohort mới có vẻ ít positive hơn | So sánh cohort đủ tuổi |
| Không đo label coverage | Bỏ qua selective labeling | Báo coverage theo thời gian/segment |
| Dùng baseline không cùng mùa vụ | Cảnh báo giả | So sánh baseline phù hợp mùa vụ |
| Chỉ dùng p-value | Cảnh báo khác biệt rất nhỏ | Báo effect size và ngưỡng thực tế |
| PSI bins thay đổi mỗi lần | Kết quả không so sánh được | Cố định bin edges từ baseline |
| Cảnh báo quá nhiều feature | Alert fatigue, false discovery | Phân tầng và kiểm soát multiple testing |
| Retrain ngay khi có drift | Học từ dữ liệu sai hoặc nhãn non-mature | Điều tra, xác nhận nhãn và đánh giá trước |
| Chỉ xem metric tổng | Che giấu segment suy giảm | Báo metric theo cohort và slice |
| Dùng nhãn chỉ từ các case được review | Verification bias | Audit ngẫu nhiên và ghi cơ chế chọn review |
| Không lưu feature snapshot | Không tái tạo được prediction cũ | Lưu snapshot/version và prediction ID |

## 25. Quy trình monitoring sau triển khai

1. Xác định outcome, prediction time, outcome window và label maturity.
2. Thiết kế prediction log có ID, model version, feature snapshot và label status.
3. Xây baseline theo population, segment và mùa vụ phù hợp.
4. Kiểm tra schema, freshness, null rate và miền giá trị.
5. Theo dõi feature drift và prediction drift theo cửa sổ.
6. Ghi nhận label arrival, coverage, delay và maturity theo cohort.
7. Chỉ tính performance trên nhãn hợp lệ của cohort đủ trưởng thành.
8. Theo dõi metric tổng, per-class, per-segment và calibration.
9. Đặt alert có sample size, effect size, persistence và owner.
10. Điều tra data quality, traffic mix, policy và concept changes.
11. So sánh champion/challenger hoặc thử nghiệm can thiệp trước retraining.
12. Ghi quyết định, phiên bản, bằng chứng và kết quả sau hành động.

## 26. Bài tập thực hành

### Bài tập 1 — Phân biệt các loại drift

Một ứng dụng có các thay đổi:

- Tỷ lệ người dùng mobile tăng từ 40% lên 70%.
- Tỷ lệ churn tăng từ 4% lên 8%.
- Với cùng nhóm feature usage, xác suất churn thực tế tăng sau khi chính sách giá đổi.

1. Thay đổi nào là data drift?
2. Thay đổi nào là label/prior shift?
3. Thay đổi nào gợi ý concept drift?
4. Cần dữ liệu nào để xác nhận?

### Bài tập 2 — Nhãn đến trễ

Mô hình dự đoán churn trong 30 ngày. Nhãn được xác định sau khi hết 30 ngày và hệ thống cập nhật thêm 5 ngày để đồng bộ dữ liệu.

1. Cohort prediction mới 20 ngày có đủ trưởng thành không?
2. Maturity lag tối thiểu theo giả định này là bao nhiêu?
3. Các bản ghi chưa có nhãn nên được xử lý thế nào?

### Bài tập 3 — Data drift nhưng metric không giảm

PSI của feature số tiền giao dịch tăng mạnh, nhưng precision/recall trên cohort đã trưởng thành không đổi.

1. Có thể kết luận mô hình thất bại không?
2. Cần kiểm tra nguyên nhân drift nào?
3. Có cần retrain ngay không?

### Bài tập 4 — Selective labeling

Chỉ giao dịch score trên 0,8 được điều tra và có nhãn xác nhận. Nhóm dùng những nhãn này để báo cáo precision/recall toàn hệ thống.

1. Vấn đề bias nào có thể xuất hiện?
2. Thiết kế audit sample thế nào để có thêm thông tin về traffic score thấp?
3. Cần ghi dữ liệu gì về quy trình review?

### Bài tập 5 — Thiết kế cảnh báo

Một feature có PSI 0,18 trong một cửa sổ 2 giờ với 80 bản ghi; PSI giảm còn 0,04 trong cửa sổ tiếp theo.

1. Vì sao không nên lập tức retrain?
2. Những yếu tố nào cần xem trước khi cảnh báo?
3. Đề xuất một quy tắc persistence/sample-size phù hợp để backtest.

### Bài tập 6 — Theo dõi concept drift

Phân phối feature và prediction score gần như ổn định, nhưng sau khi nhãn đến, recall giảm liên tục trong ba cohort đã trưởng thành.

1. Vì sao feature drift monitoring có thể bỏ lỡ vấn đề?
2. Đây là tín hiệu nào cần điều tra?
3. Nêu các bước xác nhận trước khi retrain hoặc rollback.

## 27. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

Tỷ lệ mobile tăng là thay đổi phân phối X, tức data/covariate drift ở feature kênh. Tỷ lệ churn tăng là label/prior shift nếu prevalence target thực sự đổi. Việc cùng nhóm feature usage có xác suất churn cao hơn sau đổi chính sách gợi ý concept drift vì P(Y|X) thay đổi. Cần nhãn đã trưởng thành, cohort trước/sau chính sách, kiểm soát mùa vụ và các thay đổi đồng thời để xác nhận.

### Đáp án Bài tập 2

Cohort mới 20 ngày chưa đủ thời gian quan sát outcome 30 ngày. Theo giả định, maturity lag tối thiểu là 35 ngày kể từ prediction time (30 ngày outcome window + 5 ngày đồng bộ). Bản ghi chưa có nhãn là pending, không gán negative; cần theo dõi coverage và label arrival.

### Đáp án Bài tập 3

Không thể kết luận mô hình thất bại vì metric trên cohort đủ nhãn chưa giảm. Cần kiểm tra thay đổi đơn vị, nguồn dữ liệu, mix giao dịch, mùa vụ, feature validity và metric theo segment. Không retrain ngay; theo dõi thêm, điều tra data pipeline và đánh giá lại trên các cohort trưởng thành tiếp theo.

### Đáp án Bài tập 4

Đây là selective labeling/verification bias: nhãn chỉ có ở score cao nên không đại diện traffic. Có thể lấy mẫu ngẫu nhiên theo strata score, bao gồm cả score thấp, rồi review mù theo quy trình chuẩn. Ghi xác suất chọn review, thời điểm, lý do chọn, reviewer, kết quả adjudication và coverage.

### Đáp án Bài tập 5

80 mẫu có thể quá ít; PSI dao động giữa hai cửa sổ cho thấy tín hiệu chưa bền. Cần kiểm tra sample size, missing/schema, baseline bins, seasonality, feature source và các metric khác. Có thể backtest quy tắc yêu cầu tối thiểu N mẫu và drift vượt ngưỡng trong hai hoặc ba cửa sổ liên tiếp; N và số cửa sổ phải được hiệu chỉnh từ lịch sử false alarms và chi phí bỏ sót.

### Đáp án Bài tập 6

Feature/prediction distribution có thể ổn định trong khi P(Y|X) thay đổi, nên theo dõi X đơn thuần bỏ lỡ concept drift. Recall giảm qua ba cohort đã trưởng thành là tín hiệu chất lượng thực tế suy giảm. Cần kiểm tra label coverage/selection bias, định nghĩa nhãn, threshold/model version, metric theo segment, thay đổi chính sách và lỗi dữ liệu; sau đó so sánh challenger, xác nhận trên cohort độc lập rồi mới quyết định retrain/rollback.

## 28. Checklist trước khi đưa monitoring vào vận hành

- [ ] Đã định nghĩa prediction time, outcome window và label maturity.
- [ ] Đã phân biệt data drift, covariate shift, label shift và concept drift.
- [ ] Đã chọn baseline và cửa sổ có xét mùa vụ/segment.
- [ ] Đã có schema, freshness, null, range và duplicate checks.
- [ ] Đã cố định cách chia bin và smoothing cho drift metrics.
- [ ] Đã theo dõi feature drift và prediction drift riêng.
- [ ] Đã lưu prediction ID, model version và feature snapshot.
- [ ] Đã lưu label status, label timestamp và nguồn nhãn.
- [ ] Đã đo label delay, maturity và coverage theo cohort.
- [ ] Không coi pending/unlabeled là negative.
- [ ] Đã đánh giá selective labeling/verification bias.
- [ ] Chỉ tính model quality trên nhãn hợp lệ và cohort đủ trưởng thành.
- [ ] Đã báo metric theo lớp, segment và calibration khi phù hợp.
- [ ] Alert có sample size, effect size, persistence và owner.
- [ ] Đã backtest ngưỡng cảnh báo và kiểm soát false alarms.
- [ ] Có quy trình điều tra trước khi retrain/rollback.
- [ ] Đã lưu quyết định, bằng chứng và phiên bản sau mỗi hành động.

**Theo dõi drift cho biết dữ liệu hoặc đầu ra mô hình đang thay đổi; nhãn trưởng thành mới cho phép đo trực tiếp chất lượng dự đoán theo outcome đã định nghĩa.** Hãy theo dõi data quality, feature, prediction, label coverage và performance như các lớp tín hiệu riêng. Với nhãn đến trễ, dùng cohort và maturity rule, ghi nhận pending/censoring và kiểm tra selective labeling. Cảnh báo là điểm bắt đầu của điều tra; retrain hoặc rollback chỉ nên diễn ra sau khi nguyên nhân và tác động được xác nhận bằng dữ liệu phù hợp.
