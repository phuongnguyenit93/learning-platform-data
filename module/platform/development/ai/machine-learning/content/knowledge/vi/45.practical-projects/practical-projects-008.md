# Phát hiện bất thường và lựa chọn ngưỡng theo năng lực xử lý cảnh báo

## Mục tiêu dự án

Sau dự án, người học có thể:

1. Chuyển một nhu cầu vận hành thành bài toán phát hiện bất thường có đầu ra và giới hạn rõ ràng.
2. Thiết kế dữ liệu và feature chỉ sử dụng thông tin có sẵn tại thời điểm giao dịch.
3. Chia dữ liệu theo thời gian và xử lý nhãn đến trễ.
4. Xây dựng baseline bằng quy tắc và mô hình phát hiện bất thường cổ điển.
5. Chuyển anomaly score thành hàng đợi cảnh báo có giới hạn số lượng mỗi ngày.
6. Chọn score floor theo validation, chi phí và năng lực review.
7. Đánh giá Precision@K, Recall@K, PR-AUC, coverage và workload.
8. Kiểm tra hiệu suất theo ngày, kênh, nhóm giao dịch và mức độ mới của khách hàng.
9. Tránh coi giao dịch chưa được xác minh là giao dịch bình thường.
10. Đề xuất quy trình triển khai, giám sát và cập nhật mô hình.

Bài thuộc chương **Dự án thực hành** của module **AI_MACHINE_LEARNING**. Mục tiêu không phải tìm một mô hình có anomaly score cao nhất, mà xây dựng hệ thống đưa ra cảnh báo hữu ích trong giới hạn nhân lực. Một hệ thống có thể phát hiện được nhiều giao dịch lạ nhưng tạo ra quá nhiều cảnh báo giả khiến chuyên viên không thể xử lý. Ngược lại, đặt ngưỡng quá cao có thể giữ hàng đợi nhỏ nhưng bỏ sót nhiều sự kiện nghiêm trọng. Dự án này kết hợp phát hiện bất thường, lựa chọn ngưỡng và thiết kế hàng đợi theo năng lực vận hành.

## 1. Bối cảnh nghiệp vụ

Một nền tảng thanh toán trực tuyến xử lý khoảng **40.000 giao dịch mỗi ngày**. Nhóm vận hành có thể xem xét thủ công tối đa **120 cảnh báo mỗi ngày**. Mỗi cảnh báo cần đủ thông tin để chuyên viên quyết định giữ giao dịch, yêu cầu xác minh hoặc đóng cảnh báo.

Hệ thống hiện tại dùng một số quy tắc tĩnh như:

- Giá trị giao dịch vượt ngưỡng cố định.
- Một tài khoản thực hiện quá nhiều giao dịch trong thời gian ngắn.
- Thiết bị mới xuất hiện cùng với thay đổi bất thường trong hành vi.
- Nhiều lần xác thực thất bại trước một giao dịch thành công.

Các quy tắc này dễ giải thích nhưng khó kết hợp nhiều tín hiệu và khó thích nghi với hành vi khác nhau giữa khách hàng. Nhóm dự án muốn thử một mô hình phát hiện bất thường để xếp hạng giao dịch theo mức độ cần điều tra.

**Các con số 40.000 giao dịch/ngày và 120 lượt review/ngày là giả định của bài tập.** Khi áp dụng vào hệ thống thật, cần thay bằng volume, lịch trực, thời gian xử lý và backlog thực tế.

## 2. Phát biểu bài toán

Đơn vị dự đoán là một giao dịch tại thời điểm hệ thống tiếp nhận giao dịch đó.

Đầu vào:

- Thông tin giao dịch hiện tại.
- Lịch sử hành vi đã xảy ra trước giao dịch.
- Feature tổng hợp trong các cửa sổ thời gian đã xác định.

Đầu ra:

- Một anomaly score để xếp hạng giao dịch.
- Quyết định có đưa giao dịch vào hàng đợi cảnh báo hay không.
- Các tín hiệu giải thích giúp chuyên viên hiểu vì sao giao dịch được ưu tiên.

Ràng buộc chính:

- Không vượt quá 120 cảnh báo mới mỗi ngày trong cấu hình vận hành giả định.
- Chỉ dùng feature có sẵn tại thời điểm chấm điểm.
- Không coi score là xác suất gian lận nếu chưa được calibration.
- Không coi giao dịch chưa có kết quả điều tra là giao dịch bình thường.
- Giữ khả năng truy vết model version, score, ngưỡng và quyết định.

Phát hiện bất thường và phát hiện gian lận có liên quan nhưng không đồng nhất. Một giao dịch hợp lệ vẫn có thể rất khác thói quen thông thường; một giao dịch gian lận có thể được tạo theo cách trông rất bình thường. Chuyên viên cần xác minh outcome trước khi kết luận.

## 3. Mô hình hóa năng lực xử lý cảnh báo

Gọi:

- \(N_d\): số giao dịch trong ngày d.
- \(K_d\): năng lực review tối đa trong ngày d.
- \(s_i\): anomaly score của giao dịch i.
- \(t\): score floor tối thiểu để một giao dịch đủ điều kiện vào hàng đợi.

Chính sách cảnh báo:

1. Chỉ giữ các giao dịch có \(s_i \ge t\).
2. Xếp hạng các giao dịch đủ điều kiện theo score giảm dần.
3. Chọn tối đa \(K_d\) giao dịch có score cao nhất.

Với giả định ban đầu:

\[
N_d \approx 40.000,\qquad K_d=120.
\]

Tỷ lệ cảnh báo tối đa theo volume trung bình là:

\[
\frac{120}{40.000}=0,003=0,3\%.
\]

Đây là giới hạn công suất, không phải tỷ lệ bất thường thực tế và cũng không phải ngưỡng score. Không nên lấy 0,3% rồi diễn giải thành xác suất gian lận 0,3%.

### Vì sao cần cả top-K và score floor?

- Top-K bảo đảm hàng đợi không vượt công suất.
- Score floor ngăn hệ thống phải gửi cảnh báo khi tất cả giao dịch trong ngày đều có score thấp.
- Nếu số giao dịch vượt score floor ít hơn K, chỉ gửi số cảnh báo thực sự đủ điều kiện.
- Nếu có nhiều hơn K giao dịch vượt floor, ưu tiên K giao dịch có score cao nhất.

Khi nhân sự thay đổi theo ngày hoặc ca, \(K_d\) có thể thay đổi theo lịch trực. Cần ghi phiên bản chính sách và capacity thực tế cho từng ngày.

## 4. Định nghĩa outcome và nhãn

Nhãn cần phân biệt ít nhất ba trạng thái:

| Giá trị | Ý nghĩa |
|---|---|
| 1 | Đã được xác minh là bất thường/gian lận theo tiêu chí dự án |
| 0 | Đã được xem xét và xác nhận không phải bất thường theo tiêu chí |
| Unknown | Chưa được xem xét hoặc outcome chưa trưởng thành |

Không gán Unknown thành 0. Nếu chỉ những giao dịch score cao được review, nhãn sẽ tập trung ở vùng score cao. Khi đó, precision và recall tính trên phần đã review có thể bị thiên lệch.

### Nhãn đến trễ

Một giao dịch có thể cần nhiều ngày hoặc nhiều tuần để có kết luận chargeback, khiếu nại hoặc điều tra. Cần lưu:

- Thời điểm giao dịch.
- Thời điểm bắt đầu review.
- Thời điểm kết luận.
- Nguồn bằng chứng.
- Phiên bản tiêu chí gán nhãn.

Chỉ dùng outcome đã đủ thời gian trưởng thành để đánh giá. Không xem một giao dịch chưa có chargeback là giao dịch bình thường nếu thời gian theo dõi chưa đủ.

### Lấy mẫu audit ngoài hàng đợi

Để ước lượng false negatives, cần review một mẫu ngẫu nhiên hoặc có thiết kế xác suất từ các giao dịch không được cảnh báo. Nếu chỉ review top-K, ta biết phần nào đúng trong hàng đợi nhưng không biết đầy đủ số bất thường bị bỏ sót.

Nếu tỷ lệ lấy mẫu khác nhau theo score band hoặc nhóm, hãy lưu xác suất được chọn để dùng trọng số phù hợp khi ước lượng metric cho toàn bộ population.

## 5. Thiết kế bảng dữ liệu

Một bảng giao dịch ở mức một dòng/giao dịch có thể gồm:

| Trường | Loại | Ý nghĩa |
|---|---|---|
| transaction_id | ID | Mã giao dịch duy nhất |
| event_time | Timestamp | Thời điểm giao dịch được tiếp nhận |
| customer_key | ID giả danh | Khóa khách hàng đã pseudonymize |
| amount | Numeric | Giá trị giao dịch |
| currency | Category | Loại tiền |
| channel | Category | Web, app hoặc kênh khác |
| merchant_category | Category | Nhóm ngành hàng |
| account_age_days | Numeric | Tuổi tài khoản tại event time |
| device_age_days | Numeric | Số ngày thiết bị đã xuất hiện trước event time |
| tx_count_prev_1h | Numeric | Số giao dịch trước đó trong một giờ |
| tx_count_prev_24h | Numeric | Số giao dịch trước đó trong 24 giờ |
| amount_sum_prev_24h | Numeric | Tổng giá trị trước đó trong 24 giờ |
| failed_auth_prev_1h | Numeric | Số lần xác thực thất bại trước đó trong một giờ |
| geo_mismatch_flag | Binary | Cờ khác biệt vị trí theo quy tắc đã định nghĩa |
| label | 0/1/Unknown | Kết quả đã xác minh |
| label_matured_at | Timestamp | Thời điểm nhãn đủ trưởng thành |

Không đưa trực tiếp thông tin định danh cá nhân vào feature table. Customer key và device key chỉ dùng cho join, tính lịch sử và audit trong môi trường được kiểm soát; cần giới hạn quyền truy cập và thời hạn lưu trữ.

## 6. Kiểm tra dữ liệu và rò rỉ thời gian

Mỗi feature phải có thời điểm khả dụng. Với giao dịch tại thời điểm \(t\), feature lịch sử chỉ được dùng sự kiện có timestamp nhỏ hơn \(t\).

Ví dụ:

- tx_count_prev_1h chỉ đếm giao dịch trước giao dịch hiện tại.
- amount_sum_prev_24h không bao gồm các giao dịch xảy ra sau event time.
- device_age_days được tính từ lần đầu thiết bị xuất hiện trước thời điểm chấm điểm.
- geo_mismatch_flag chỉ dùng dữ liệu vị trí có sẵn khi giao dịch được tiếp nhận.

Không dùng các trường được tạo sau điều tra như chargeback status, analyst decision, refund outcome hoặc account closure làm feature tại thời điểm dự đoán. Chúng có thể dùng để tạo nhãn sau này.

### Kiểm tra bắt buộc

1. transaction_id không trùng.
2. event_time hợp lệ và đúng timezone.
3. amount không âm nếu nghiệp vụ không cho phép.
4. currency và channel thuộc danh mục hợp lệ.
5. Feature lịch sử không nhìn thấy giao dịch tương lai.
6. Missing values được phân tích theo nguồn và thời gian.
7. Tỷ lệ nhãn Unknown được báo riêng.

## 7. Chia dữ liệu theo thời gian

Không chia ngẫu nhiên từng giao dịch nếu mục tiêu là mô phỏng vận hành tương lai. Random split có thể để các giao dịch gần nhau về thời gian hoặc cùng một chuỗi hành vi xuất hiện ở cả train và test.

Một lịch minh họa:

| Tập | Khoảng thời gian event | Mục đích |
|---|---|---|
| Train | Tháng 1–3 | Fit preprocessing và detector |
| Validation | Tháng 4 | Chọn mô hình, score floor và policy |
| Test | Tháng 5 | Đánh giá cuối sau khi khóa cấu hình |

Nếu nhãn cần 30 ngày để trưởng thành, chỉ đánh giá các giao dịch đã đủ cửa sổ theo dõi tại ngày trích xuất dữ liệu. Cần có một khoảng embargo phù hợp khi feature hoặc nhãn sử dụng cửa sổ thời gian dài.

Các giao dịch của khách hàng cũ có thể xuất hiện ở cả train và test nếu đó là cách hệ thống sẽ hoạt động thật. Nên báo riêng kết quả cho khách hàng mới và khách hàng đã có lịch sử.

## 8. Feature engineering

Feature nên mô tả mức độ khác thường của giao dịch so với ngữ cảnh có sẵn:

### Feature giá trị

- log1p(amount).
- Tỷ lệ amount so với median hoặc quantile lịch sử của khách hàng.
- Độ lệch robust so với lịch sử cùng loại giao dịch.

### Feature tần suất

- Số giao dịch trong 1 giờ và 24 giờ trước đó.
- Số lần xác thực thất bại trong cửa sổ trước đó.
- Thời gian kể từ giao dịch gần nhất.

### Feature thiết bị và kênh

- Tuổi thiết bị.
- Thiết bị mới đối với tài khoản.
- Kênh chưa từng hoặc ít xuất hiện trong lịch sử.

### Feature thời gian

- Giờ trong ngày.
- Ngày trong tuần.
- Khoảng cách đến hoạt động gần nhất.

### Feature tương tác

- Giá trị cao kết hợp với thiết bị mới.
- Tần suất tăng cùng lúc với nhiều lần xác thực thất bại.
- Kênh và vị trí khác với lịch sử gần đây.

Không nên thêm quá nhiều feature chỉ vì chúng có tương quan với nhãn lịch sử. Kiểm tra khả năng có sẵn tại inference time, độ ổn định, missingness và nguy cơ proxy không phù hợp.

## 9. Baseline trước khi dùng mô hình

Baseline giúp biết mô hình có tạo giá trị so với quy trình hiện tại không.

### Rule-based baseline

Ví dụ:

- Chọn giao dịch vượt một ngưỡng amount đã được nghiệp vụ phê duyệt.
- Chọn giao dịch có số lần xác thực thất bại vượt ngưỡng.
- Chọn giao dịch có đồng thời thiết bị mới và velocity cao.

Đặt các rule trên validation để tạo danh sách top-K theo cùng capacity. Không chọn rule sau khi xem kết quả test.

### Robust statistical baseline

Có thể tính median/MAD hoặc quantile theo nhóm phù hợp để phát hiện giá trị bất thường. Cần tính reference statistics trên training period và tránh coi một điểm hiếm là lỗi nếu chưa xác minh.

## 10. Chọn thuật toán phát hiện bất thường

### Isolation Forest

Isolation Forest phân tách ngẫu nhiên các feature. Điểm dễ bị cô lập thường có anomaly score cao hơn sau khi đảo dấu score theo quy ước triển khai.

Phù hợp làm baseline cho dữ liệu tabular nhiều feature số. Cần kiểm tra score stability và tác động của nhóm feature.

### Local Outlier Factor

LOF so sánh mật độ cục bộ của một điểm với mật độ láng giềng. Khi chấm điểm dữ liệu mới, cần cấu hình novelty detection phù hợp; LOF mặc định trên training data không giống chế độ novelty.

LOF nhạy với scaling, metric và số láng giềng. Nó có thể hữu ích khi bất thường là điểm nằm trong vùng mật độ thấp cục bộ.

### One-Class SVM

One-Class SVM học vùng hỗ trợ của dữ liệu tham chiếu. Phương pháp có thể phù hợp với dữ liệu đã scale và kích thước vừa phải, nhưng nhạy với kernel, gamma, nu và scale.

### Mô hình có giám sát

Nếu có đủ nhãn đã xác minh và tập dữ liệu được thiết kế đại diện, có thể so sánh thêm classifier như Logistic Regression hoặc Gradient Boosting. Cần xử lý class imbalance và selection bias do quy trình review. Mô hình supervised không thể tự sửa vấn đề nhãn sai hoặc nhãn thiếu.

## 11. Đánh giá khi dữ liệu mất cân bằng

Anomaly thường hiếm, vì vậy accuracy có thể gây hiểu nhầm. Nếu 99,8% giao dịch không bất thường, mô hình luôn dự đoán bình thường vẫn có accuracy rất cao.

Các metric nên xem:

- Precision: trong các cảnh báo, bao nhiêu phần đã được xác minh là bất thường.
- Recall: trong các trường hợp bất thường đã xác minh, bao nhiêu được phát hiện.
- Average Precision/PR-AUC: chất lượng xếp hạng qua nhiều threshold.
- Precision@K: độ chính xác trong K cảnh báo có score cao nhất.
- Recall@K: tỷ lệ bất thường được phát hiện trong giới hạn K cảnh báo.
- False positives per day: số cảnh báo sai mỗi ngày.
- Detection delay: thời gian từ event đến lúc cảnh báo.

ROC-AUC có thể vẫn cao khi precision thấp ở tỷ lệ bất thường rất nhỏ. Nên đọc PR curve và các metric tại operating point thực tế.

## 12. Lựa chọn ngưỡng theo capacity

Có hai quyết định riêng:

1. Score floor \(t\): điểm tối thiểu để một giao dịch đủ điều kiện cảnh báo.
2. Daily capacity \(K_d\): số cảnh báo tối đa chuyên viên có thể xử lý.

Với mỗi ngày, xếp các giao dịch đủ điều kiện theo score giảm dần và lấy tối đa K giao dịch đầu. Khi volume thay đổi, top-K vẫn giữ giới hạn workload nhưng score cutoff ở vị trí K có thể thay đổi.

### Chọn score floor

Score floor được chọn trên validation. Một cách thực tế là:

- Đặt minimum precision hoặc mức lợi ích tối thiểu dựa trên chi phí review và tổn thất kỳ vọng.
- Thử một dải score floor.
- Với mỗi floor, mô phỏng top-K mỗi ngày.
- Chọn floor có recall cao nhất trong số các cấu hình đáp ứng yêu cầu precision và capacity.
- Khóa floor trước khi chạy test.

Nếu score chưa được calibration thành xác suất, không diễn giải score floor là xác suất rủi ro. Có thể dùng empirical precision trên validation như một ước lượng vận hành, nhưng phải có nhãn đại diện và đủ trưởng thành.

### Ngưỡng theo ngày và ngưỡng cố định

- Fixed floor giúp score có ý nghĩa nhất quán theo thời gian nếu score distribution ổn định.
- Top-K mỗi ngày thích ứng với volume và capacity, nhưng ngưỡng score tại vị trí K sẽ biến đổi theo ngày.
- Floor kết hợp top-K vừa giới hạn workload vừa tránh cảnh báo khi toàn bộ score thấp.

Theo dõi phân phối score và số cảnh báo bị loại do vượt capacity. Nếu score distribution drift, không tự động hạ floor để lấp đầy hàng đợi.

## 13. Chi phí và mức precision tối thiểu

Một cảnh báo sai tiêu tốn thời gian review. Một bất thường bị bỏ sót có thể gây tổn thất. Có thể mô tả chi phí:

\[
C = C_{FP}\cdot FP + C_{FN}\cdot FN + C_{review}\cdot N_{alerts}.
\]

Trong đó:

- \(C_{FP}\): chi phí của một cảnh báo sai ngoài chi phí review nếu nghiệp vụ tách riêng.
- \(C_{FN}\): tổn thất kỳ vọng của một bất thường bị bỏ sót.
- \(C_{review}\): chi phí xử lý một cảnh báo.

Không nhất thiết mọi bất thường có cùng mức tổn thất. Có thể phân tầng severity nếu outcome và chi phí được định nghĩa đáng tin cậy.

Minimum precision nên xuất phát từ cost model và khả năng xử lý của chuyên viên. Nếu dùng một con số minh họa trong code, phải thay bằng mục tiêu được chủ sở hữu nghiệp vụ phê duyệt.

## 14. Precision@K và Recall@K

Với K cảnh báo được chọn trong một khoảng thời gian:

\[
Precision@K=\frac{TP@K}{K_{actual}},
\]

trong đó \(K_{actual}\) là số cảnh báo thực tế được gửi, có thể nhỏ hơn capacity nếu không có đủ mẫu vượt score floor.

\[
Recall@K=\frac{TP@K}{\text{tổng số bất thường trong population đánh giá}}.
\]

Recall@K chỉ đáng tin nếu tổng số bất thường được ước lượng từ một tập nhãn đại diện hoặc audit có thiết kế xác suất. Nếu chỉ biết nhãn trong top-K, không thể ước lượng đầy đủ mẫu số.

Nên báo cả:

- Precision@K.
- Recall@K hoặc ước lượng có trọng số.
- Số alert thực tế mỗi ngày.
- Số ngày hàng đợi chạm capacity.
- Số cảnh báo vượt score floor nhưng bị loại do capacity.
- Tỷ lệ review hoàn tất đúng SLA.

## 15. Quy trình thực hiện dự án

### Giai đoạn 1 — Hiểu nghiệp vụ

1. Xác nhận capacity mỗi ngày/ca.
2. Xác định severity và cost của false positive/false negative.
3. Thống nhất định nghĩa bất thường.
4. Xác định thời gian trưởng thành của nhãn.
5. Chọn primary metrics và guardrails.

### Giai đoạn 2 — Kiểm tra dữ liệu

1. Kiểm tra schema, duplicate và missingness.
2. Xác minh timestamp và thứ tự sự kiện.
3. Audit feature availability tại event time.
4. Phân tích tỷ lệ nhãn Unknown.
5. Xây dựng temporal split.

### Giai đoạn 3 — Baseline và model

1. Chạy rule-based baseline.
2. Fit robust statistical baseline.
3. Fit Isolation Forest.
4. Thử LOF novelty hoặc One-Class SVM nếu phù hợp.
5. So sánh supervised model nếu nhãn đủ chất lượng.

### Giai đoạn 4 — Chọn threshold và capacity policy

1. Tạo anomaly score trên validation.
2. Thử các score floor.
3. Áp dụng top-K theo ngày.
4. Tính precision, recall, workload và cost.
5. Chọn policy theo mục tiêu đã thống nhất.
6. Khóa model và policy.

### Giai đoạn 5 — Đánh giá cuối

1. Chạy model/policy đã khóa trên test.
2. Chỉ dùng nhãn đã trưởng thành.
3. Báo metric tổng thể và theo ngày/nhóm.
4. Kiểm tra capacity và SLA.
5. Phân tích các false positives và false negatives.

### Giai đoạn 6 — Thiết kế vận hành

1. Ghi anomaly score, rank, floor và model version.
2. Tạo hàng đợi cho chuyên viên.
3. Thu thập kết quả review và lý do.
4. Audit ngẫu nhiên một phần giao dịch ngoài hàng đợi.
5. Theo dõi drift và hiệu suất.
6. Định nghĩa rollback và retraining policy.

## 16. Ví dụ Python: chia dữ liệu theo thời gian

Ví dụ giả định bảng feature đã được tính theo nguyên tắc as-of-time. Các mốc ngày chỉ minh họa; thay bằng thời gian thực tế của dự án. Nhãn không được đưa vào feature matrix.

~~~python
import pandas as pd

df = transactions.copy()
df["event_time"] = pd.to_datetime(
    df["event_time"],
    utc=True,
)
df = df.sort_values("event_time").reset_index(drop=True)

feature_columns = [
    "log_amount",
    "account_age_days",
    "device_age_days",
    "tx_count_prev_1h",
    "tx_count_prev_24h",
    "amount_sum_prev_24h",
    "failed_auth_prev_1h",
    "geo_mismatch_flag",
]

required = {
    "transaction_id",
    "event_time",
    "label",
    "label_matured_at",
    *feature_columns,
}
missing = required - set(df.columns)
if missing:
    raise ValueError(f"Missing columns: {sorted(missing)}")

train_end = pd.Timestamp("2025-04-01", tz="UTC")
valid_end = pd.Timestamp("2025-05-01", tz="UTC")
test_end = pd.Timestamp("2025-06-01", tz="UTC")

train = df[df["event_time"] < train_end].copy()
valid = df[
    (df["event_time"] >= train_end)
    & (df["event_time"] < valid_end)
].copy()
test = df[
    (df["event_time"] >= valid_end)
    & (df["event_time"] < test_end)
].copy()

X_train = train[feature_columns]
X_valid = valid[feature_columns]
X_test = test[feature_columns]

# Evaluate only outcomes that have matured by the chosen extraction date.
evaluation_as_of = pd.Timestamp("2025-07-15", tz="UTC")
for frame in (valid, test):
    frame["label_matured_at"] = pd.to_datetime(
        frame["label_matured_at"],
        utc=True,
        errors="coerce",
    )
    frame["label_ready"] = (
        frame["label"].notna()
        & (frame["label_matured_at"] <= evaluation_as_of)
    )

print({
    "train_rows": len(train),
    "validation_rows": len(valid),
    "test_rows": len(test),
    "validation_matured_labels": int(valid["label_ready"].sum()),
    "test_matured_labels": int(test["label_ready"].sum()),
})
~~~

Trong dự án thật, cần kiểm tra rằng feature table không chứa thông tin sau event time. Nếu dùng rolling features, phép tổng hợp phải loại giao dịch hiện tại và mọi sự kiện tương lai. Các nhãn chưa trưởng thành được giữ là Unknown, không đổi thành 0.

## 17. Ví dụ Python: fit Isolation Forest và tạo anomaly score

Isolation Forest thường không cần chuẩn hóa feature theo cách giống mô hình dựa trên khoảng cách, nhưng cần xử lý missing values. Imputer được fit trên training period và tái sử dụng nguyên trạng cho validation/test.

~~~python
import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.ensemble import IsolationForest

imputer = SimpleImputer(strategy="median")
X_train_ready = imputer.fit_transform(X_train)
X_valid_ready = imputer.transform(X_valid)
X_test_ready = imputer.transform(X_test)

detector = IsolationForest(
    n_estimators=300,
    max_samples="auto",
    contamination="auto",
    random_state=42,
    n_jobs=-1,
)
detector.fit(X_train_ready)

# In scikit-learn, lower score_samples means more abnormal.
# Negating the score makes larger values mean more anomalous.
valid_score = -detector.score_samples(X_valid_ready)
test_score = -detector.score_samples(X_test_ready)

valid_scored = valid.copy()
valid_scored["anomaly_score"] = valid_score

test_scored = test.copy()
test_scored["anomaly_score"] = test_score
~~~

Ví dụ fit trên toàn bộ training period theo cách unsupervised. Nếu có một tập normal đã được xác minh đáng tin cậy, có thể thử fit reference trên tập đó như một biến thể riêng. Không dùng label hoặc cột outcome làm feature. Score của Isolation Forest là score xếp hạng, không phải xác suất gian lận.

## 18. Ví dụ Python: chọn score floor và giới hạn top-K mỗi ngày

Đoạn mã dưới giả định validation là một cohort đại diện đã được gán nhãn đầy đủ và trưởng thành. Nếu nhãn chỉ có ở các giao dịch được cảnh báo, hoặc chỉ có một mẫu review không ngẫu nhiên, không được dùng trực tiếp các metric này; cần thiết kế random audit và trọng số lấy mẫu phù hợp.

~~~python
import numpy as np
import pandas as pd

def apply_capacity_policy(
    frame,
    daily_capacity,
    score_floor,
):
    ranked = frame.copy()
    ranked["event_day"] = pd.to_datetime(
        ranked["event_time"],
        utc=True,
    ).dt.floor("D")

    ranked = ranked.sort_values(
        ["event_day", "anomaly_score", "transaction_id"],
        ascending=[True, False, True],
        kind="mergesort",
    )
    ranked["rank_in_day"] = (
        ranked.groupby("event_day").cumcount() + 1
    )
    ranked["alert"] = (
        (ranked["rank_in_day"] <= daily_capacity)
        & (ranked["anomaly_score"] >= score_floor)
    )
    return ranked


def evaluate_alert_policy(
    frame,
    daily_capacity,
    score_floor,
):
    if frame["label"].isna().any():
        raise ValueError(
            "Use a fully adjudicated representative evaluation cohort."
        )
    if not frame["label"].isin([0, 1]).all():
        raise ValueError("Labels must be binary 0/1.")

    scored = apply_capacity_policy(
        frame,
        daily_capacity,
        score_floor,
    )
    alerts = scored[scored["alert"]]

    true_positives = int(alerts["label"].sum())
    total_positives = int(scored["label"].sum())
    precision = (
        true_positives / len(alerts)
        if len(alerts) else np.nan
    )
    recall = (
        true_positives / total_positives
        if total_positives else np.nan
    )
    daily_counts = scored.groupby("event_day")["alert"].sum()

    return {
        "score_floor": float(score_floor),
        "alerts": int(len(alerts)),
        "precision_at_capacity": float(precision),
        "recall_at_capacity": float(recall),
        "mean_alerts_per_day": float(daily_counts.mean()),
        "max_alerts_per_day": int(daily_counts.max()),
        "days_at_capacity": int(
            (daily_counts == daily_capacity).sum()
        ),
        "scored": scored,
    }


def choose_score_floor(
    validation,
    daily_capacity,
    minimum_precision,
):
    if validation["label"].isna().any():
        raise ValueError(
            "Validation labels must be mature and adjudicated."
        )

    candidate_floors = np.unique(
        np.quantile(
            validation["anomaly_score"],
            np.linspace(0.0, 1.0, 101),
        )
    )

    feasible = []
    for floor in candidate_floors:
        result = evaluate_alert_policy(
            validation,
            daily_capacity,
            floor,
        )
        if (
            np.isfinite(result["precision_at_capacity"])
            and result["precision_at_capacity"] >= minimum_precision
        ):
            feasible.append(result)

    if not feasible:
        raise ValueError(
            "No score floor meets the approved minimum precision."
        )

    # Maximize recall, then precision, among policies meeting the constraint.
    best = max(
        feasible,
        key=lambda item: (
            item["recall_at_capacity"],
            item["precision_at_capacity"],
        ),
    )
    return best["score_floor"], best


# This target is illustrative. Replace it with a business-approved value
# derived from review cost, expected loss and operational constraints.
approved_minimum_precision = 0.20
daily_capacity = 120

# Do not filter to reviewed rows before ranking: that would simulate top-K
# on a selected subset rather than on the full daily transaction population.
# This example requires a fully adjudicated, representative cohort.
if not valid_scored["label_ready"].all():
    raise ValueError(
        "Validation cohort must have mature labels for every transaction."
    )
if not test_scored["label_ready"].all():
    raise ValueError(
        "Test cohort must have mature labels for every transaction."
    )

valid_scored["label"] = valid_scored["label"].astype(int)
test_scored["label"] = test_scored["label"].astype(int)

selected_floor, validation_result = choose_score_floor(
    valid_scored,
    daily_capacity=daily_capacity,
    minimum_precision=approved_minimum_precision,
)

print("Selected score floor:", selected_floor)
print({
    key: value
    for key, value in validation_result.items()
    if key != "scored"
})

# Freeze the score floor, then evaluate once on the full matured test cohort.
test_result = evaluate_alert_policy(
    test_scored,
    daily_capacity=daily_capacity,
    score_floor=selected_floor,
)
print({
    key: value
    for key, value in test_result.items()
    if key != "scored"
})
~~~

Đây là skeleton minh họa cho cohort có nhãn đầy đủ. Khi chỉ một phần giao dịch được review, lọc các hàng đã review rồi xếp hạng lại sẽ không mô phỏng đúng hàng đợi ban đầu. Cần xếp hạng trên toàn bộ giao dịch, sau đó ước lượng precision/recall bằng audit sample có thiết kế xác suất và trọng số tương ứng. Ngoài ra, ví dụ chọn score floor dùng minimum precision minh họa; giá trị thật phải được phê duyệt theo chi phí và rủi ro.

## 19. So sánh các mô hình dưới cùng capacity

Không so mô hình bằng cách cho mỗi mô hình một số cảnh báo khác nhau rồi chỉ so precision. Hãy cố định:

- Cùng population và temporal split.
- Cùng feature availability.
- Cùng daily capacity.
- Cùng quy tắc nhãn trưởng thành.
- Cùng quy tắc chọn score floor trên validation.
- Cùng primary metric và guardrails.

Bảng kết quả có thể dùng:

| Model/policy | Precision@120 | Recall@120 | PR-AUC | Alert/day | Noise/Unknown handling | Runtime |
|---|---:|---:|---:|---:|---|---:|
| Existing rules | Đo | Đo | N/A hoặc đo nếu có score | Đo | Theo rule | Đo |
| Robust statistics | Đo | Đo | Đo nếu có ranking score | Đo | Theo policy | Đo |
| Isolation Forest | Đo | Đo | Đo | Đo | Theo score floor | Đo |
| LOF novelty | Đo | Đo | Đo | Đo | Theo score floor | Đo |
| One-Class SVM | Đo | Đo | Đo | Đo | Theo score floor | Đo |
| Supervised baseline | Đo | Đo | Đo | Đo | Theo threshold | Đo |

Không có nhãn đầy đủ thì PR-AUC và Recall@K không thể được ước lượng trực tiếp theo cách thông thường. Cần báo giới hạn nhãn và thiết kế audit trước khi xếp hạng model.

## 20. Phân tích cảnh báo sai và bất thường bị bỏ sót

Với các false positives:

- Giao dịch hợp lệ nhưng hiếm.
- Khách hàng mới chưa có lịch sử.
- Mùa vụ hoặc chiến dịch làm hành vi thay đổi.
- Feature thiếu hoặc sai đơn vị.
- Một feature tương quan làm score tăng quá mức.

Với các false negatives:

- Hành vi bất thường nhưng từng feature riêng lẻ vẫn bình thường.
- Giao dịch gian lận mô phỏng hành vi hợp lệ.
- Feature lịch sử bị thiếu.
- Score floor quá cao.
- Top-K bị chiếm bởi các trường hợp có score cao hơn.

Phân tích theo channel, merchant category, new/existing customer và ngày trong tuần. Với mỗi slice, báo số mẫu, số nhãn đã xác minh và khoảng bất định.

## 21. Thiết kế hàng đợi cho chuyên viên

Một alert record tối thiểu nên có:

- transaction_id và event_time.
- anomaly score và rank trong ngày.
- model version và policy version.
- score floor và daily capacity áp dụng.
- các feature/tín hiệu giải thích đã được phê duyệt.
- trạng thái review.
- reviewer outcome và reason code.
- thời điểm nhận, bắt đầu và hoàn tất review.

Hàng đợi nên ưu tiên score cao, nhưng có thể cần nhóm severity hoặc rule escalation nếu nghiệp vụ yêu cầu. Mọi thay đổi thứ tự cần được ghi lại để có thể giải thích vì sao một cảnh báo được xử lý trước.

Không hiển thị thông tin cá nhân không cần thiết. Dùng customer key giả danh và cơ chế truy cập theo vai trò.

## 22. Giám sát sau triển khai

### Chỉ số vận hành hằng ngày

- Số giao dịch được chấm điểm.
- Số alert mới và backlog.
- Tỷ lệ sử dụng capacity.
- Score floor và score cutoff tại vị trí K.
- Latency chấm điểm.
- Tỷ lệ lỗi hoặc fallback.
- Tỷ lệ feature missing.

### Chỉ số chất lượng khi nhãn trưởng thành

- Precision@K.
- Recall@K ước lượng từ audit.
- Tỷ lệ cảnh báo xác nhận bất thường.
- Tỷ lệ false positives theo nhóm.
- Detection delay.
- Chi phí trên một trường hợp được xác minh.

### Drift

Theo dõi:

- Feature distributions.
- Score distributions.
- Tỷ lệ giao dịch mới/khách hàng mới.
- Tỷ lệ alert theo channel và merchant category.
- Thay đổi volume theo giờ/ngày.

Drift không tự động có nghĩa mô hình sai. Nó là tín hiệu để kiểm tra dữ liệu, vận hành và hiệu suất sau khi nhãn đã đủ trưởng thành.

## 23. Quy tắc dừng và điều chỉnh

Định trước các trường hợp cần tạm dừng hoặc rollback:

- Hệ thống chấm điểm thiếu dữ liệu hoặc dùng sai feature version.
- Alert volume vượt capacity do lỗi policy.
- Latency hoặc lỗi serving vượt ngưỡng vận hành.
- Tỷ lệ cảnh báo sai vượt ngưỡng sau khi đủ nhãn trưởng thành.
- Có một nhóm hoặc kênh chịu tác động bất lợi rõ rệt.
- Audit phát hiện leakage hoặc lỗi nghiêm trọng trong nhãn.

Không tự động hạ score floor khi alert volume giảm. Trước hết cần kiểm tra traffic, score distribution và dữ liệu đầu vào. Tăng alert volume chỉ hợp lý khi capacity và bằng chứng rủi ro cho phép.

## 24. Sản phẩm bàn giao

Người học cần nộp:

1. Problem statement và capacity assumptions.
2. Data dictionary và kiểm tra feature availability.
3. Báo cáo EDA, missingness và label maturity.
4. Temporal split protocol.
5. Rule-based baseline và ít nhất hai anomaly detectors.
6. Bảng so sánh dưới cùng daily capacity.
7. Phân tích chọn score floor trên validation.
8. Đánh giá cuối trên test đã trưởng thành.
9. Error analysis cho false positives/false negatives.
10. Dashboard/đặc tả hàng đợi và monitoring plan.
11. Model card ngắn ghi rõ giới hạn, version và điều kiện sử dụng.

## 25. Tiêu chí hoàn thành

| Tiêu chí | Điều kiện đạt |
|---|---|
| Data integrity | ID, timestamp, schema và feature availability đã được kiểm tra |
| Leakage control | Không có feature sau event time trong model input |
| Temporal evaluation | Train/validation/test được tách theo thời gian |
| Label quality | Unknown và nhãn chưa trưởng thành không bị coi là normal |
| Baseline | Có kết quả rule-based để so sánh |
| Model comparison | Ít nhất hai detector được đánh giá cùng population và capacity |
| Capacity | Chính sách không vượt số alert tối đa mỗi ngày |
| Threshold | Score floor được chọn trên validation và khóa trước test |
| Metrics | Báo precision/recall tại capacity, workload và giới hạn nhãn |
| Audit | Có kế hoạch review mẫu ngoài hàng đợi |
| Operations | Có logging, monitoring, fallback và rollback |
| Reproducibility | Lưu seed, feature list, model version và policy version |

Không đặt một target precision hoặc recall tùy ý để tuyên bố dự án đạt. Mức chấp nhận phải được thống nhất từ cost model, rủi ro và năng lực review.

## 26. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Công suất hàng đợi

Một ngày có 52.000 giao dịch và capacity là 130 lượt review.

1. Tỷ lệ cảnh báo tối đa theo volume là bao nhiêu?
2. Vì sao tỷ lệ này không phải xác suất bất thường?
3. Nếu chỉ có 80 giao dịch vượt score floor thì hệ thống gửi bao nhiêu alert?

### Bài 2 — Score floor và top-K

Một ngày có 500 giao dịch vượt score floor nhưng capacity là 120.

1. Hệ thống chọn giao dịch nào?
2. 380 giao dịch còn lại được xử lý thế nào?
3. Cần ghi log những thông tin nào để audit?

### Bài 3 — Nhãn đến trễ

Một giao dịch chưa có chargeback sau 5 ngày, trong khi quy trình xác minh thường cần 30 ngày.

Có thể gán nhãn 0 không? Cần lưu trạng thái nào?

### Bài 4 — Review selection bias

Chuyên viên chỉ review 120 giao dịch score cao nhất mỗi ngày. Nhóm dự án tính recall bằng số giao dịch bất thường trong 120 alert chia cho số bất thường đã biết trong chính 120 alert.

Vì sao phép tính này sai? Cần thiết kế audit nào?

### Bài 5 — So sánh mô hình

Model A có precision@120 cao hơn nhưng recall@120 thấp hơn Model B. Nên chọn mô hình nào?

Nêu những chi phí và rủi ro cần biết trước khi quyết định.

### Bài 6 — Volume drift

Score distribution không thay đổi nhiều nhưng số giao dịch tăng gấp đôi. Top-K vẫn là 120.

Điều gì có thể thay đổi về tỷ lệ alert và recall? Cần theo dõi metric nào?

### Bài 7 — Leakage

Feature list có cột analyst_resolution_time và chargeback_status. Vì sao đây là nguy cơ leakage? Có thể dùng chúng ở đâu?

### Bài 8 — Quyết định rollout

Isolation Forest tăng Precision@120 so với rules, nhưng audit ngẫu nhiên ngoài hàng đợi phát hiện nhiều bất thường bị bỏ sót ở nhóm khách hàng mới.

Nên làm gì trước khi rollout?

### Gợi ý tự đối chiếu

1. \(130/52.000=0,25\%\). Đây là tỷ lệ alert tối đa theo capacity, không phải prevalence hoặc xác suất bất thường. Nếu chỉ 80 mẫu vượt floor thì gửi 80 alert.
2. Chọn 120 mẫu score cao nhất trong số đủ điều kiện. Các mẫu còn lại không vào queue tự động; cần ghi score, rank, floor và lý do bị loại do capacity để audit.
3. Chưa thể gán 0. Trạng thái là Unknown/pending cho đến khi nhãn trưởng thành theo cửa sổ 30 ngày.
4. Mẫu số không bao gồm các bất thường ngoài queue nên không thể ước lượng recall. Cần random audit mẫu ngoài top-K, ghi xác suất lấy mẫu và dùng trọng số nếu xác suất khác nhau.
5. Cần biết chi phí false positive, false negative, tổn thất, thời gian review, severity và mục tiêu nghiệp vụ. So sánh trên cùng test và capacity; không chọn chỉ theo một metric.
6. Tỷ lệ alert trên tổng volume có thể giảm dù số alert vẫn bị chặn ở 120; cơ hội bỏ sót có thể tăng vì nhiều giao dịch cạnh tranh cùng capacity. Theo dõi Precision@K, Recall@K từ audit, score cutoff tại K, volume, backlog và detection delay.
7. Hai cột được tạo sau giao dịch hoặc sau review nên không có tại inference time. Chúng có thể hỗ trợ tạo label, phân tích outcome hoặc đo thời gian vận hành sau khi dự đoán, nhưng không làm feature đầu vào.
8. Chưa rollout ngay. Điều tra feature coverage và behavior của khách hàng mới, kiểm tra false negatives theo slice, bổ sung audit/data đại diện, thử feature hoặc policy riêng trên validation rồi xác nhận trên test mới.

## 27. Checklist trước khi đưa cảnh báo vào vận hành

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Problem | Định nghĩa bất thường và đơn vị dự đoán đã rõ chưa? |
| Capacity | Số review tối đa theo ngày/ca đã được xác nhận chưa? |
| Labels | Unknown và nhãn chưa trưởng thành có được giữ riêng không? |
| Audit | Có review ngẫu nhiên ngoài hàng đợi không? |
| Features | Tất cả feature có sẵn tại event time không? |
| Leakage | Không có analyst outcome hoặc chargeback tương lai trong input? |
| Split | Temporal split và label maturity đã được xử lý chưa? |
| Baseline | Có so với rule hiện tại không? |
| Models | Có ít nhất hai detector và cùng protocol so sánh không? |
| Scores | Chiều score và cách diễn giải đã được xác nhận chưa? |
| Threshold | Score floor được chọn trên validation chưa? |
| Queue | Top-K và score floor có giữ capacity không? |
| Metrics | Có Precision@K, Recall@K, PR-AUC và workload không? |
| Slices | Có kiểm tra khách hàng mới, channel và ngày/giờ không? |
| Operations | Có alert reason, model version và policy version không? |
| Monitoring | Có score drift, volume, backlog và label feedback không? |
| Safety | Có rollback và quy tắc dừng khi vượt guardrail không? |
| Governance | Dữ liệu định danh có được tối thiểu hóa và kiểm soát truy cập không? |

**Ghi nhớ:** Bài toán phát hiện bất thường trong môi trường có giới hạn nhân lực là bài toán xếp hạng và phân bổ năng lực review. Hãy xây dựng feature đúng thời điểm, giữ nhãn chưa trưởng thành ở trạng thái Unknown, so sánh mô hình trên cùng dữ liệu và chọn score floor bằng validation. Kết hợp score floor với top-K mỗi ngày để kiểm soát workload; đánh giá precision, recall và chi phí bằng nhãn đại diện, đồng thời audit ngẫu nhiên các giao dịch ngoài hàng đợi để biết hệ thống đang bỏ sót điều gì.
