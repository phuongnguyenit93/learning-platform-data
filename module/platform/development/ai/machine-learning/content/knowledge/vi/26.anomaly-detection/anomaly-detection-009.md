# Phân tích false alarm, drift và bất thường theo ngữ cảnh

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt anomaly score, cảnh báo, false alarm và sự kiện bất thường đã được xác nhận.
2. Đánh giá hệ thống phát hiện bất thường bằng precision, recall, PR-AUC, false alarm rate và chi phí vận hành.
3. Chọn ngưỡng cảnh báo theo dữ liệu validation, ngân sách xử lý và mức độ nghiêm trọng.
4. Nhận diện bất thường theo ngữ cảnh, tức một giá trị chỉ bất thường khi xét thời điểm, nhóm hoặc trạng thái liên quan.
5. Phân biệt data drift, score drift, prior/label drift và concept drift.
6. Thiết kế giám sát drift bằng cửa sổ thời gian, chỉ số phân phối và kiểm tra theo phân khúc.
7. Xây dựng quy trình điều tra false alarm, tiếp nhận phản hồi và cập nhật mô hình có kiểm soát.
8. Dùng scikit-learn và Python để tạo anomaly score, chọn threshold, tính metric, tạo residual theo ngữ cảnh và theo dõi phân phối đầu vào.

Bài thuộc chương **Phát hiện bất thường** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Một hệ thống anomaly detection chỉ hữu ích khi các cảnh báo phản ánh rủi ro có thể hành động. Vì vậy, cần phân tích false alarm, thay đổi dữ liệu theo thời gian và điều kiện cụ thể của từng quan sát, thay vì chỉ tối ưu một anomaly score trên tập huấn luyện.

## 1. Bài toán thực tế: cảnh báo bất thường không đồng nghĩa sự cố

Giả sử một nền tảng học trực tuyến theo dõi hoạt động của tài khoản và khóa học. Hệ thống phát hiện bất thường báo các trường hợp:

- Một học viên có số lần đăng nhập tăng đột biến.
- Một khóa học có lượng truy cập giảm mạnh vào một buổi sáng.
- Một tài khoản tải nội dung nhiều hơn mức thường thấy.
- Một nhóm học viên có tỷ lệ hoàn thành thấp bất thường trong tuần.

Các cảnh báo này có thể hữu ích, nhưng mỗi cảnh báo cần được đặt vào ngữ cảnh:

- Đăng nhập tăng có thể do học viên đang ôn thi hoặc vừa nhận thông báo khóa học.
- Lượng truy cập giảm có thể do ngày nghỉ, lịch bảo trì hoặc sự cố ghi nhận sự kiện.
- Tải nội dung nhiều có thể là hành vi hợp lệ của giảng viên, hoặc hoạt động tự động cần điều tra.
- Tỷ lệ hoàn thành thấp có thể do nhóm mới bắt đầu khóa học, chưa đến hạn hoàn thành.

Một mô hình chỉ nhìn độ lệch so với trung bình chung có thể báo động nhiều trường hợp hợp lệ. Ngược lại, một hành vi bất thường trong một nhóm nhỏ có thể bị bỏ sót vì nó không đủ lớn so với toàn bộ hệ thống.

Mục tiêu vận hành không phải là tạo ra càng nhiều cảnh báo càng tốt. Mục tiêu là tìm ra các trường hợp đáng xem xét với độ tin cậy và chi phí phù hợp, đồng thời phát hiện khi điều kiện dữ liệu hoặc hành vi đã thay đổi.

## 2. Phân biệt anomaly score, cảnh báo và sự kiện bất thường

Các thuật ngữ này có liên quan nhưng không đồng nghĩa:

- **Anomaly score:** điểm số do mô hình hoặc quy tắc tạo ra để xếp hạng mức độ khác thường. Chiều điểm cao/thấp phụ thuộc thuật toán.
- **Threshold:** ngưỡng chuyển score thành một quyết định hoặc cảnh báo.
- **Alert:** thông báo được gửi đến người hoặc hệ thống xử lý.
- **Confirmed anomaly:** trường hợp được điều tra và xác nhận là bất thường theo định nghĩa nghiệp vụ.
- **False alarm / false positive:** cảnh báo được phát ra nhưng sau điều tra không phải sự kiện cần xử lý theo định nghĩa mục tiêu.
- **Miss / false negative:** sự kiện bất thường thực sự xảy ra nhưng hệ thống không phát cảnh báo.

Điểm anomaly cao không tự chứng minh một sự cố. Nó chỉ cho biết quan sát đó khác với mẫu mà mô hình đã học. Một hành vi hiếm có thể hoàn toàn hợp lệ; một sự cố có thể xảy ra theo cách không hiếm trong dữ liệu lịch sử.

### 2.1. Score không nhất thiết là xác suất

Isolation Forest, Local Outlier Factor, One-Class SVM và nhiều mô hình khác tạo score hoặc decision function. Các giá trị này thường không phải xác suất sự kiện bất thường.

Không diễn giải score 0,9 là “90% khả năng có sự cố” trừ khi đã có một quy trình calibration được thiết kế và kiểm chứng trên dữ liệu có nhãn đại diện.

### 2.2. Định nghĩa mục tiêu trước khi đo false alarm

Trước khi tính false positive, cần xác định rõ:

- Đơn vị cảnh báo là một bản ghi, một tài khoản, một phiên hay một sự kiện?
- Khoảng thời gian nào được xem là một sự cố?
- Một sự cố kéo dài nhiều bản ghi được tính là một hay nhiều alert?
- Ai hoặc hệ thống nào xác nhận alert?
- Trường hợp hợp lệ nhưng hiếm có được xem là false alarm không?

Nếu không định nghĩa đơn vị đánh giá, cùng một hệ thống có thể có precision rất khác nhau khi tính theo từng dòng dữ liệu hoặc theo từng sự kiện đã gom nhóm.

## 3. False alarm và confusion matrix

Khi có nhãn tham chiếu, kết quả phân loại cảnh báo có bốn trường hợp:

| | Thực tế có sự kiện bất thường | Thực tế không có sự kiện |
|---|---|---|
| Có cảnh báo | True positive (TP) | False positive (FP), false alarm |
| Không cảnh báo | False negative (FN), missed anomaly | True negative (TN) |

Các chỉ số cơ bản:

\[
Precision=\frac{TP}{TP+FP}
\]

\[
Recall=\frac{TP}{TP+FN}
\]

\[
FPR=\frac{FP}{FP+TN}
\]

\[
F_1=2\cdot\frac{Precision\cdot Recall}{Precision+Recall}.
\]

Thuật ngữ false alarm rate đôi khi được dùng không thống nhất. Trong bài này, FPR là tỷ lệ bình thường bị cảnh báo \((FP/(FP+TN))\); tỷ lệ cảnh báo sai trong tổng số alert là false discovery rate \((FP/(TP+FP)=1-Precision)\). Khi báo cáo, luôn ghi công thức và mẫu số thay vì chỉ ghi chữ FAR.

- Precision trả lời: trong các cảnh báo, bao nhiêu phần là sự kiện đúng?
- Recall trả lời: trong các sự kiện bất thường đã biết, hệ thống phát hiện được bao nhiêu?
- False positive rate (FPR) trả lời: trong các trường hợp bình thường, tỷ lệ bị cảnh báo là bao nhiêu?
- F1 cân bằng precision và recall theo trung bình điều hòa, nhưng không phản ánh trực tiếp chi phí vận hành.

### 3.1. Vì sao accuracy dễ gây hiểu nhầm?

Giả sử trong 100.000 giao dịch, chỉ có 100 giao dịch bất thường. Một mô hình không phát cảnh báo nào vẫn có accuracy 99,9%, nhưng recall bằng 0.

Với bài toán hiếm, nên xem:

- Precision và recall ở ngưỡng triển khai.
- PR-AUC (diện tích dưới precision-recall curve).
- FPR hoặc số false alarm trên một đơn vị thời gian.
- Số cảnh báo mà đội xử lý có thể tiếp nhận.
- Thời gian phát hiện và độ trễ cảnh báo.
- Chi phí của false positive và false negative.

ROC-AUC vẫn có thể hữu ích để đánh giá khả năng xếp hạng trên nhiều ngưỡng, nhưng khi lớp dương rất hiếm, PR curve thường thể hiện rõ hơn sự đánh đổi giữa precision và recall của lớp bất thường.

### 3.2. False alarm rate theo vận hành

Một hệ thống có FPR 0,1% nghe có vẻ thấp. Nhưng nếu xử lý 10 triệu sự kiện mỗi ngày, tỷ lệ đó có thể tạo ra khoảng 10.000 false alarm mỗi ngày.

Do đó, báo cáo nên có cả tỷ lệ và số lượng:

- False alarm trên 1.000 tài khoản/ngày.
- False alarm trên 10.000 giao dịch.
- Số alert cần điều tra mỗi ca trực.
- Tỷ lệ alert bị đóng là hợp lệ.

Chọn đơn vị theo cách đội vận hành nhận và xử lý cảnh báo.

## 4. Đánh giá khi nhãn bất thường hiếm hoặc đến trễ

Trong nhiều hệ thống, nhãn không có ngay:

- Điều tra viên cần thời gian xác minh alert.
- Sự cố chỉ được xác nhận sau khi có khiếu nại hoặc thiệt hại.
- Một số cảnh báo không được kiểm tra nên trạng thái thực tế chưa biết.
- Nhãn có thể không đầy đủ vì đội xử lý chỉ xem các alert có score cao.

Đây là vấn đề **delayed labels** và **selective labels**. Không được xem mọi alert chưa xác nhận là false positive, cũng không được xem mọi quan sát chưa cảnh báo là true negative.

### 4.1. Gắn trạng thái nhãn rõ ràng

Nên lưu các trạng thái như:

- Confirmed anomaly.
- Confirmed normal / legitimate behavior.
- Inconclusive / chưa đủ bằng chứng.
- Pending investigation.
- Data quality issue.

Khi tính metric có nhãn, chỉ dùng những trường hợp có kết luận đủ tin cậy theo quy tắc đã định. Báo riêng tỷ lệ chưa xác minh để người đọc hiểu độ bao phủ của nhãn.

### 4.2. Lấy mẫu để kiểm tra cả vùng không cảnh báo

Nếu chỉ kiểm tra các alert, ta không biết hệ thống bỏ sót bao nhiêu bất thường. Cần lấy mẫu có kiểm soát từ:

- Các alert score cao.
- Các quan sát ngay dưới threshold.
- Một mẫu ngẫu nhiên từ vùng score thấp.
- Các nhóm tài khoản, thời gian hoặc khu vực có ít alert.

Việc lấy mẫu vùng không cảnh báo giúp ước lượng false negative và phát hiện các dạng bất thường mà score hiện tại không xếp hạng cao. Nếu lấy mẫu có xác suất khác nhau giữa các nhóm, cần lưu xác suất lấy mẫu để điều chỉnh ước lượng khi tổng hợp.

## 5. Chọn threshold để kiểm soát false alarm

Mô hình tạo score liên tục. Threshold quyết định khi nào score đủ cao để tạo alert. Không có ngưỡng tối ưu độc lập với mục tiêu và năng lực xử lý.

### 5.1. Threshold theo validation có nhãn

Nếu có tập validation với nhãn đủ tin cậy:

1. Tạo score cho validation bằng mô hình đã fit trên train.
2. Thử một dải threshold.
3. Tính precision, recall, FPR, số alert và chi phí tại từng ngưỡng.
4. Chọn ngưỡng theo yêu cầu nghiệp vụ.
5. Đánh giá một lần trên test giữ lại.

Ví dụ, đội vận hành yêu cầu recall ít nhất 90% và không quá 200 alert mỗi ngày. Chọn threshold thỏa hai điều kiện trên validation, sau đó kiểm tra khả năng đạt yêu cầu trên test và các giai đoạn thời gian khác.

### 5.2. Threshold theo quantile khi thiếu nhãn

Nếu chưa có nhãn, có thể chọn threshold theo quantile của score trên một tập tham chiếu được xem là chủ yếu bình thường:

\[
\tau=Q_{1-\alpha}(s_{\text{reference}}),
\]

trong đó \(Q\) là quantile và \(\alpha\) là tỷ lệ đuôi trên dự kiến sẽ bị đánh dấu.

Ví dụ chọn quantile 99,5% tương đương đặt khoảng 0,5% điểm tham chiếu ở phía score cao nhất thành ứng viên cảnh báo.

Đây là chính sách giới hạn tỷ lệ alert trên tập tham chiếu, không phải bảo đảm 0,5% alert là false positive hoặc 99,5% dữ liệu là bình thường. Nếu tập tham chiếu đã chứa nhiều anomaly hoặc phân phối triển khai thay đổi, threshold có thể sai lệch.

### 5.3. Threshold theo ngân sách cảnh báo

Nếu đội xử lý chỉ có thể xem tối đa \(B\) alert mỗi ngày, có thể xếp hạng score và chỉ phát \(B\) alert cao nhất. Đây là top-B policy.

Ưu điểm là kiểm soát tải công việc. Hạn chế là threshold thay đổi theo ngày và mức độ bất thường chung; khi có nhiều sự cố cùng lúc, các trường hợp có score đáng kể vẫn có thể bị loại khỏi danh sách.

Nên báo cả threshold thực tế, số alert và phân phối score theo thời gian. Nếu có mức độ nghiêm trọng khác nhau, top-B có thể cần kết hợp severity hoặc nhóm dịch vụ.

### 5.4. Threshold theo chi phí

Giả sử:

- \(C_{FP}\): chi phí một false alarm.
- \(C_{FN}\): chi phí bỏ sót một anomaly.
- \(N_{FP}\), \(N_{FN}\): số lượng tương ứng.

Chi phí kỳ vọng trên tập đánh giá:

\[
Cost=C_{FP}N_{FP}+C_{FN}N_{FN}.
\]

Có thể chọn threshold làm giảm tổng chi phí, nhưng chỉ khi các chi phí được ước lượng hợp lý và dữ liệu validation phản ánh vận hành. Nếu một sự cố có mức độ nghiêm trọng rất khác nhau, cần dùng cost theo từng loại sự cố thay vì một hệ số chung.

### 5.5. Threshold theo phân khúc

Một threshold chung có thể tạo quá nhiều alert ở nhóm hoạt động cao và bỏ sót bất thường ở nhóm hoạt động thấp. Có thể cân nhắc threshold theo phân khúc, nhưng:

- Phân khúc phải có đủ mẫu để ước lượng score ổn định.
- Ngưỡng cần được xác định trên dữ liệu lịch sử phù hợp.
- Nhóm mới hoặc ít dữ liệu cần fallback về ngưỡng toàn cục/hệ thống phân cấp.
- Phải theo dõi số alert và recall theo từng nhóm để tránh che giấu vấn đề.

Không tạo hàng trăm threshold riêng chỉ để làm precision lịch sử đẹp hơn; điều đó dễ overfit và làm chính sách khó kiểm soát.

## 6. Chọn threshold không làm score thành xác suất

Threshold chỉ chuyển score thành hành động. Nó không tự calibration score.

Nếu muốn diễn giải đầu ra thành xác suất sự kiện:

1. Cần dữ liệu validation có nhãn đủ đại diện.
2. Chọn phương pháp calibration phù hợp, ví dụ isotonic hoặc logistic/Platt scaling khi phù hợp.
3. Fit calibrator trên dữ liệu riêng hoặc bằng cross-validation đúng cách.
4. Đánh giá reliability diagram, Brier score hoặc log loss trên dữ liệu giữ lại.
5. Kiểm tra calibration theo thời gian và phân khúc.

Với anomaly detection không giám sát, nhãn thường thiếu và lệch do chỉ điều tra alert. Calibration có thể không đáng tin nếu dữ liệu nhãn không đại diện cho toàn bộ score range.

## 7. Phân tích false alarm theo nguyên nhân

Khi một alert bị kết luận là false alarm, không chỉ đóng ticket. Hãy ghi nguyên nhân để cải thiện dữ liệu, quy tắc hoặc mô hình.

### 7.1. Lỗi hoặc thay đổi dữ liệu

- Đơn vị đo thay đổi, ví dụ phút thành giây.
- Pipeline ghi nhận sự kiện bị lặp hoặc mất dữ liệu.
- Timestamp sai múi giờ hoặc sai thứ tự.
- Một cột mới được điền mặc định bằng 0.
- Schema thay đổi hoặc một nguồn dữ liệu ngừng gửi.

Đây thường là vấn đề data quality hoặc instrumentation. Huấn luyện lại mô hình trên dữ liệu sai không giải quyết nguyên nhân.

### 7.2. Hành vi hợp lệ nhưng hiếm

- Mùa thi, chiến dịch hoặc ngày khai giảng.
- Tài khoản quản trị có quyền thao tác khác người học.
- Một khóa học mới được quảng bá rộng rãi.
- Hoạt động tăng mạnh vào ngày nghỉ hoặc sự kiện đặc biệt.

Đây là dấu hiệu mô hình thiếu ngữ cảnh hoặc baseline chưa phản ánh chu kỳ thực tế.

### 7.3. Threshold không phù hợp

- Threshold thấp khiến alert quá nhiều.
- Threshold được chọn trên giai đoạn yên tĩnh nên quá nhạy khi vào mùa cao điểm.
- Score thay đổi scale sau khi cập nhật mô hình nhưng threshold cũ vẫn được giữ.
- Threshold chung không phù hợp với các phân khúc có mức hoạt động khác nhau.

### 7.4. Mô hình học sai mẫu

- Train bị nhiễm nhiều anomaly.
- Một số nhóm hợp lệ bị đại diện quá ít.
- Đặc trưng chứa proxy cho một sự kiện ngẫu nhiên trong lịch sử.
- Mô hình bị leakage hoặc được đánh giá trên split không phản ánh triển khai.

### 7.5. Nhiều phép kiểm tra cùng lúc

Nếu hệ thống theo dõi hàng nghìn metric, ngay cả khi từng metric có tỷ lệ false positive nhỏ, tổng số cảnh báo có thể lớn. Đây là hiệu ứng multiple testing.

Có thể giảm tải bằng cách:

- Gom các tín hiệu liên quan thành một sự kiện.
- Dùng điều kiện tồn tại liên tục trong một số cửa sổ thay vì cảnh báo theo một điểm đơn lẻ.
- Điều chỉnh ngưỡng theo số phép kiểm tra và mục tiêu FDR khi phù hợp.
- Dùng phân cấp: cảnh báo tổng quan trước, sau đó drill down.
- Đánh giá false alarm ở cấp sự kiện, không chỉ từng metric.

## 8. Bất thường theo ngữ cảnh (contextual anomaly)

Một giá trị có thể bình thường trong ngữ cảnh này nhưng bất thường trong ngữ cảnh khác.

Ví dụ số lượt đăng nhập:

- 40 lần đăng nhập trong một ngày có thể bình thường với tài khoản kiểm thử tự động.
- Cùng 40 lần đó có thể bất thường với tài khoản học viên chỉ đăng nhập vài lần mỗi tuần.
- 40 lần đăng nhập lúc diễn ra kỳ thi có thể khác với 40 lần vào ngày nghỉ.

**Contextual anomaly** là quan sát bất thường khi so với các quan sát tương tự trong một ngữ cảnh xác định.

### 8.1. Các chiều ngữ cảnh thường gặp

- Thời gian: giờ trong ngày, thứ trong tuần, mùa, kỳ học, ngày lễ.
- Đối tượng: loại tài khoản, vai trò, nhóm khách hàng, khóa học.
- Trạng thái: phiên hoạt động, chiến dịch, giai đoạn vòng đời.
- Môi trường: khu vực, thiết bị, phiên bản ứng dụng, loại mạng.
- Điều kiện vận hành: lịch bảo trì, chiến dịch marketing, lịch thi.

Không nên đưa mọi cột vào context. Chọn các chiều có cơ sở nghiệp vụ và có đủ dữ liệu để ước lượng baseline.

### 8.2. Baseline toàn cục có thể gây false alarm

Giả sử số phút học mỗi ngày:

| Nhóm | Median thường thấy |
|---|---:|
| Học viên mới | 12 phút |
| Học viên ôn thi | 95 phút |
| Giảng viên | 140 phút |

Một ngưỡng chung 80 phút có thể đánh dấu nhiều giảng viên và học viên ôn thi là bất thường cao, trong khi không phát hiện một học viên mới tăng từ 2 lên 50 phút nếu chỉ so với ngưỡng tuyệt đối.

Baseline theo nhóm giúp đặt quan sát vào phân phối phù hợp hơn.

### 8.3. Phân biệt contextual anomaly với collective anomaly

- **Contextual anomaly:** một quan sát bất thường trong điều kiện cụ thể, ví dụ lượt truy cập cao bất thường vào 3 giờ sáng ngày thường.
- **Collective anomaly:** một chuỗi hoặc nhóm quan sát chỉ bất thường khi xét cùng nhau, ví dụ 100 lần thử đăng nhập thất bại liên tiếp trong vài phút.
- **Point anomaly:** một điểm riêng lẻ có giá trị khác biệt rõ so với phần còn lại.

Một sự kiện có thể đồng thời có nhiều dạng. Ví dụ một chuỗi truy cập ban đêm có thể là collective anomaly và chỉ bất thường với vai trò tài khoản thông thường.

## 9. Tạo anomaly score theo ngữ cảnh bằng residual

Một cách đơn giản là dự đoán giá trị kỳ vọng theo ngữ cảnh rồi đo residual:

\[
r_i=x_i-\widehat{\mathbb{E}}[X\mid c_i],
\]

trong đó \(c_i\) là ngữ cảnh của quan sát.

Để so sánh các nhóm có độ biến động khác nhau, chuẩn hóa residual:

\[
z_i^{(ctx)}=
\frac{x_i-\widehat{\mu}_{c_i}}
{\widehat{\sigma}_{c_i}+\epsilon}.
\]

Nếu phân phối lệch hoặc có outlier, có thể dùng median và MAD:

\[
z_{robust}=
0.6745\cdot
\frac{x-\operatorname{median}(X_c)}
{\operatorname{MAD}(X_c)+\epsilon}.
\]

MAD là median của độ lệch tuyệt đối so với median. Robust z-score cho biết quan sát lệch bao nhiêu đơn vị robust scale so với nhóm tham chiếu.

### 9.1. Ví dụ theo thứ trong tuần và giờ

Một hệ thống muốn phát hiện số lượt tải nội dung bất thường. Baseline nên so sánh:

- 9 giờ sáng thứ Hai với các ngày thứ Hai vào khung giờ tương tự.
- 2 giờ sáng ngày thường với các đêm ngày thường.
- Tài khoản giảng viên với tài khoản giảng viên, nếu hành vi hai vai trò khác nhau.

Không nên so trực tiếp lượt tải lúc 2 giờ sáng với trung bình của toàn bộ ngày.

### 9.2. Nhóm quá nhỏ

Nếu một nhóm chỉ có 3 quan sát, median và MAD có thể không ổn định. Có thể:

- Dùng baseline của nhóm cha, ví dụ loại tài khoản thay cho từng tài khoản.
- Dùng shrinkage kết hợp thống kê nhóm và thống kê toàn cục.
- Yêu cầu số mẫu tối thiểu trước khi tạo threshold riêng.
- Dùng mô hình có điều kiện thay vì chia nhóm cứng.

Ví dụ kết hợp:

\[
\hat\mu_c^{*}
=w_c\hat\mu_c+(1-w_c)\hat\mu_{parent},
\]

trong đó \(w_c\) tăng khi nhóm có nhiều dữ liệu tin cậy. Đây là một cách làm trơn đơn giản; cần chọn quy tắc trọng số bằng validation.

### 9.3. Context phải có sẵn tại thời điểm phát hiện

Không dùng thông tin chỉ xuất hiện sau sự kiện để xác định context khi đánh giá. Ví dụ trạng thái “đã xác minh sự cố” không thể là feature đầu vào của cảnh báo tại thời điểm sự cố chưa được điều tra.

Đây là dạng temporal leakage. Baseline theo thời gian cũng phải chỉ dùng lịch sử đã có trước cutoff, không dùng dữ liệu tương lai để tính median hoặc threshold.

## 10. Thực hành Python: robust anomaly score theo context

Ví dụ sau tính baseline theo thứ trong tuần và giờ. Nó minh họa cách so sánh một quan sát với nhóm thời gian tương tự. Trong hệ thống thực, baseline cần được fit trên giai đoạn tham chiếu trước đó và kiểm tra độ đủ mẫu.

~~~python
import numpy as np
import pandas as pd

# reference_events là giai đoạn lịch sử đã kết thúc.
# current_events là giai đoạn mới cần chấm điểm.
reference = reference_events.copy()
current = current_events.copy()

for frame in (reference, current):
    frame["timestamp"] = pd.to_datetime(frame["timestamp"])
    frame["weekday"] = frame["timestamp"].dt.dayofweek
    frame["hour"] = frame["timestamp"].dt.hour

context_cols = ["weekday", "hour"]
global_median = reference["event_count"].median()
global_mad = (
    reference["event_count"] - global_median
).abs().median()

group_stats = (
    reference.groupby(context_cols)["event_count"]
    .agg(
        group_median="median",
        group_count="count",
        group_mad=lambda values: (
            values - values.median()
        ).abs().median(),
    )
    .reset_index()
)

scored = current.merge(
    group_stats,
    on=context_cols,
    how="left",
)

min_group_size = 30
use_group = scored["group_count"].fillna(0) >= min_group_size
baseline_median = scored["group_median"].where(
    use_group,
    global_median,
)
baseline_mad = scored["group_mad"].where(
    use_group,
    global_mad,
)

scale = 1.4826 * baseline_mad
scored["context_score"] = (
    scored["event_count"] - baseline_median
) / (scale + 1e-8)
scored["is_candidate"] = scored["context_score"].abs() > 3.5
~~~

Lưu ý:

- Hệ số 1,4826 chuyển MAD thành ước lượng độ lệch chuẩn tương đương dưới giả định Gaussian; nó không làm phân phối dữ liệu trở thành Gaussian.
- Code tách reference và current: thống kê nhóm chỉ được fit trên reference rồi áp dụng sang current, tránh dùng tương lai để tạo baseline.
- Đoạn mã dùng global fallback khi nhóm thiếu mẫu; nếu global baseline cũng không đại diện, cần baseline theo nhóm cha hoặc quy tắc nghiệp vụ.
- Dùng trị tuyệt đối để tìm cả bất thường tăng và giảm. Nếu chỉ quan tâm spike tăng, dùng score có dấu và threshold phía dương.
- Với MAD bằng 0, cần fallback scale hoặc quy tắc riêng; epsilon chỉ tránh chia cho 0 chứ không tự tạo một thước đo biến động hợp lý.

## 11. Drift là gì?

**Drift** là sự thay đổi của dữ liệu hoặc mối quan hệ mà hệ thống dựa vào theo thời gian. Mô hình được huấn luyện trên quá khứ có thể không còn phù hợp với dữ liệu hiện tại.

Trong anomaly detection, drift có thể làm:

- Score tăng hàng loạt dù không có sự cố tương ứng.
- Một loại sự cố mới không được phát hiện vì mô hình chưa từng thấy.
- Threshold theo quantile tạo số alert tăng hoặc giảm mạnh.
- Baseline theo ngữ cảnh trở nên lỗi thời.
- Precision/recall thay đổi sau một bản phát hành sản phẩm.

Drift không tự động có nghĩa mô hình hỏng. Có thay đổi hợp lệ theo mùa hoặc chiến dịch. Cần phân biệt thay đổi tự nhiên, thay đổi dữ liệu và thay đổi khái niệm mục tiêu.

## 12. Các loại drift cần phân biệt

### 12.1. Covariate shift / data drift

Phân phối đặc trưng đầu vào thay đổi:

\[
P_t(X)\ne P_{t+1}(X).
\]

Ví dụ nền tảng có thêm người dùng di động, làm tỷ lệ phiên truy cập từ thiết bị di động tăng.

### 12.2. Prior / label shift

Tỷ lệ lớp mục tiêu thay đổi:

\[
P_t(Y)\ne P_{t+1}(Y).
\]

Ví dụ tỷ lệ tài khoản bị xâm nhập tăng trong một giai đoạn. Với anomaly detection không giám sát, nhãn có thể thiếu nên khó ước lượng trực tiếp.

### 12.3. Concept drift

Quan hệ giữa đặc trưng và nhãn thay đổi:

\[
P_t(Y\mid X)\ne P_{t+1}(Y\mid X).
\]

Ví dụ cùng một kiểu đăng nhập lặp lại từng là dấu hiệu tài khoản bị chiếm quyền, nhưng sau khi ứng dụng thay đổi cơ chế đồng bộ, hành vi đó trở nên hợp lệ.

### 12.4. Score drift

Phân phối anomaly score thay đổi theo thời gian. Đây là tín hiệu trực tiếp cần theo dõi trong hệ thống anomaly detection, nhưng không cho biết nguyên nhân là input drift, thay đổi mô hình, thay đổi preprocessing hay tỷ lệ anomaly thực tế.

### 12.5. Seasonal change

Phân phối thay đổi theo chu kỳ ngày, tuần, tháng hoặc mùa. Đây có thể là biến thiên lặp lại chứ không phải drift bất thường. Nếu không so sánh cùng mùa/cùng khung thời gian, hệ thống dễ tạo false alarm.

### 12.6. Data quality drift

Schema, missing rate, đơn vị đo, logging hoặc độ trễ dữ liệu thay đổi. Đây là loại cần ưu tiên kiểm tra vì score có thể bị sai do pipeline.

## 13. Theo dõi drift ở nhiều lớp

Không nên chỉ theo dõi một chỉ số drift. Có thể chia thành các lớp:

1. **Data quality:** schema, kiểu dữ liệu, missing, giá trị ngoài miền, duplicate, timestamp và độ trễ.
2. **Feature distribution:** phân phối từng feature theo thời gian và theo nhóm.
3. **Anomaly score:** phân phối score, quantile, tỷ lệ vượt threshold.
4. **Alert operations:** số alert, tỷ lệ xác nhận, thời gian xử lý, số alert tồn đọng.
5. **Outcome/performance:** precision, recall, false alarm và missed anomaly khi nhãn đã trưởng thành.

Một biến đầu vào có thể drift nhưng score không đổi vì mô hình không dùng biến đó nhiều. Ngược lại, score có thể drift do phiên bản mô hình hoặc preprocessing đổi dù phân phối đầu vào không đổi.

### 13.1. Theo dõi theo phân khúc

Tổng thể có thể ổn định trong khi một nhóm nhỏ thay đổi mạnh. Nên xem theo:

- Loại tài khoản hoặc nhóm khách hàng.
- Khu vực, thiết bị hoặc phiên bản ứng dụng.
- Loại sự kiện hoặc dịch vụ.
- Giờ trong ngày và thứ trong tuần.
- Nhóm score hoặc severity.

Tránh phân đoạn quá nhỏ làm số mẫu ít và tạo nhiều cảnh báo drift ngẫu nhiên. Dùng phân cấp và ngưỡng số mẫu tối thiểu.

## 14. Đo drift bằng thống kê phân phối

Không có một phép đo duy nhất phù hợp cho mọi kiểu dữ liệu.

### 14.1. PSI (Population Stability Index)

PSI so sánh tỷ trọng mẫu trong các bin giữa phân phối tham chiếu và phân phối hiện tại:

\[
PSI=\sum_{b=1}^{B}(p_b-q_b)
\ln\frac{p_b}{q_b},
\]

trong đó:

- \(p_b\): tỷ trọng ở bin \(b\) trong reference.
- \(q_b\): tỷ trọng ở bin \(b\) trong current.

PSI lớn hơn cho thấy phân phối bin thay đổi nhiều hơn. Các ngưỡng như 0,1 hoặc 0,25 thường được dùng làm heuristic trong một số bối cảnh, không phải kiểm định thống kê phổ quát hay quy tắc tự động retrain.

Khi một bin có tỷ lệ bằng 0, cần smoothing nhỏ để tránh log không xác định và phải ghi rõ quy tắc smoothing.

### 14.2. Kolmogorov-Smirnov (KS)

KS so sánh hai phân phối liên tục bằng khoảng cách lớn nhất giữa các empirical CDF. KS có thể hữu ích cho một feature số, nhưng:

- P-value nhạy với cỡ mẫu lớn.
- Kiểm tra nhiều feature làm tăng xác suất báo drift giả.
- Không cho biết thay đổi có ý nghĩa nghiệp vụ hay không.
- Cần xem effect size và hình dạng phân phối, không chỉ p-value.

### 14.3. Chi-square cho biến phân loại

Có thể so sánh tần suất danh mục giữa reference và current bằng kiểm định chi-square khi các giả định về tần suất kỳ vọng phù hợp. Với category hiếm hoặc nhiều ô có tần suất nhỏ, cân nhắc gộp nhóm hợp lý hoặc phương pháp khác.

### 14.4. Jensen-Shannon divergence và MMD

- Jensen-Shannon divergence đo khác biệt giữa hai phân phối đã được biểu diễn trên cùng support/bin.
- Maximum Mean Discrepancy (MMD) so sánh phân phối mẫu thông qua kernel và có thể áp dụng cho dữ liệu nhiều chiều.

Các phép đo này cần lựa chọn biểu diễn, kernel, binning và cỡ mẫu phù hợp. Chúng báo thay đổi phân phối, không tự xác định thay đổi đó là sự cố hay hành vi hợp lệ.

## 15. Cửa sổ thời gian và baseline so sánh

Để phát hiện drift, cần xác định:

- **Reference window:** giai đoạn được xem là baseline.
- **Current window:** giai đoạn đang theo dõi.
- **Window size:** độ dài mỗi cửa sổ.
- **Cadence:** tần suất tính lại.
- **Maturity delay:** thời gian chờ nhãn hoặc sự kiện hoàn tất trước khi đánh giá.

Ví dụ:

- So sánh 7 ngày gần nhất với 4 tuần cùng thứ trong tuần trước đó.
- So sánh tháng hiện tại với cùng tháng năm trước nếu mùa vụ rõ.
- Dùng cửa sổ trượt 24 giờ cho dịch vụ thời gian thực.

Không chọn reference window chứa một giai đoạn sự cố kéo dài rồi xem nó là trạng thái bình thường. Cũng không chọn baseline quá cũ nếu sản phẩm đã thay đổi căn bản.

### 15.1. Tránh nhầm seasonality với drift

Nếu lượng truy cập tăng vào thứ Hai và giảm vào cuối tuần, so sánh tuần này với toàn bộ tuần trước có thể che giấu thay đổi theo thứ. Hãy so sánh cùng thứ, cùng giờ hoặc dùng baseline mùa vụ.

### 15.2. Chọn kích thước cửa sổ

- Cửa sổ quá ngắn: nhiễu lấy mẫu cao, cảnh báo dao động.
- Cửa sổ quá dài: phát hiện chậm, thay đổi mới bị pha loãng.
- Cửa sổ trượt: cập nhật thường xuyên nhưng các lần đo có phụ thuộc vì dữ liệu chồng lấn.

Có thể kết hợp cửa sổ nhanh để phát hiện sớm và cửa sổ dài để xác nhận thay đổi bền vững.

## 16. Thực hành Python: PSI cho một feature

Ví dụ sau dùng các bin được xác định từ reference để so sánh với current. Không tính lại bin riêng cho từng giai đoạn vì như vậy hai phân phối không còn được so trên cùng ranh giới.

~~~python
import numpy as np

def population_stability_index(reference, current, n_bins=10, eps=1e-6):
    reference = np.asarray(reference, dtype=float)
    current = np.asarray(current, dtype=float)

    reference = reference[np.isfinite(reference)]
    current = current[np.isfinite(current)]

    if len(reference) == 0 or len(current) == 0:
        raise ValueError("Both windows must contain finite values.")

    quantiles = np.linspace(0, 1, n_bins + 1)
    edges = np.quantile(reference, quantiles)
    edges = np.unique(edges)

    if len(edges) < 3:
        raise ValueError("Reference has too few distinct values for bins.")

    # Extend the outer edges so current values outside the reference range
    # are counted in the first or last bin.
    edges[0] = -np.inf
    edges[-1] = np.inf

    ref_counts, _ = np.histogram(reference, bins=edges)
    cur_counts, _ = np.histogram(current, bins=edges)

    p = ref_counts / ref_counts.sum()
    q = cur_counts / cur_counts.sum()

    p = np.clip(p, eps, None)
    q = np.clip(q, eps, None)
    p = p / p.sum()
    q = q / q.sum()

    return float(np.sum((q - p) * np.log(q / p)))

# reference_values và current_values là hai cửa sổ cùng đơn vị.
psi = population_stability_index(
    reference_values,
    current_values,
    n_bins=10,
)
print("PSI:", psi)
~~~

Hàm trên là ví dụ thực hành. Khi triển khai cần lưu edges từ reference để dùng ổn định qua các lần đo, kiểm tra missing riêng, theo dõi số mẫu và không áp dụng PSI cho biến phân loại như thể nó là liên tục.

## 17. Theo dõi score và alert rate

Ngay cả khi chưa có nhãn, có thể theo dõi:

- Median, P90, P95, P99 của anomaly score.
- Tỷ lệ vượt threshold.
- Số alert trên giờ/ngày.
- Số tài khoản hoặc thực thể duy nhất bị cảnh báo.
- Tỷ lệ alert được xác nhận, bị bác bỏ hoặc chưa xử lý.
- Phân phối score theo phiên bản mô hình và phân khúc.

Nếu threshold là quantile cố định trên reference, alert rate tăng có thể do score drift. Nếu threshold được cập nhật quantile mỗi ngày, alert rate có thể ổn định theo thiết kế nhưng mức score tuyệt đối vẫn thay đổi. Cần lưu cả score và threshold theo thời gian để tránh che khuất drift.

### 17.1. Giám sát theo phiên bản

Mỗi alert nên lưu:

- Model version và preprocessing version.
- Feature timestamp/cutoff.
- Anomaly score và threshold áp dụng.
- Context/segment.
- Rule hoặc model đã tạo alert.
- Trạng thái điều tra và thời điểm cập nhật.

Nếu không lưu version, khó phân biệt drift tự nhiên với thay đổi do phát hành mô hình hoặc pipeline.

## 18. Quy trình phản ứng khi phát hiện drift

Drift detector nên khởi tạo điều tra, không tự động kích hoạt retrain hoặc thay threshold trong mọi trường hợp.

Một quy trình:

1. Xác minh pipeline: schema, missing, timestamp, duplicate, đơn vị và độ trễ.
2. Kiểm tra thay đổi sản phẩm: release, chiến dịch, lịch mùa vụ, thay đổi logging.
3. Xác định phạm vi: feature, score, segment, region và thời gian nào thay đổi.
4. Đối chiếu alert với nhãn đã xác minh và lấy mẫu vùng không alert.
5. Phân loại nguyên nhân: data quality, legitimate shift, concept drift, sự cố thật hoặc chưa rõ.
6. Chọn hành động: sửa dữ liệu, cập nhật context, điều chỉnh threshold, thêm feature, retrain hoặc giữ nguyên.
7. Đánh giá trên validation/test thời gian mới trước khi triển khai.
8. Theo dõi sau triển khai và có phương án rollback.

### 18.1. Khi nào nên điều chỉnh threshold?

Điều chỉnh threshold có thể phù hợp khi:

- Score scale thay đổi nhưng thứ hạng vẫn có ích.
- Ngân sách cảnh báo thay đổi.
- Có dữ liệu validation mới cho thấy trade-off precision/recall đã khác.

Không nên chỉ tăng threshold để làm alert rate giảm nếu điều đó che giấu một sự cố thực hoặc làm recall tụt mạnh.

### 18.2. Khi nào nên retrain?

Retrain có thể cần khi:

- Mối quan hệ dữ liệu và mục tiêu thay đổi bền vững.
- Có đủ dữ liệu mới đại diện cho trạng thái triển khai.
- Nhãn mới cho thấy mô hình bỏ sót một dạng anomaly quan trọng.
- Đánh giá ngoài thời gian xác nhận mô hình mới tốt hơn.

Không retrain chỉ vì PSI vượt một ngưỡng heuristic. Nếu drift là lỗi đơn vị hoặc logging, phải sửa pipeline trước; nếu drift là hành vi hợp lệ theo mùa, có thể cần context/seasonality thay vì thay mô hình.

## 19. Feedback loop và chất lượng nhãn

Phản hồi của người xử lý là nguồn dữ liệu quan trọng, nhưng có thể tạo thiên lệch:

- Chỉ alert score cao được điều tra.
- Các nhóm có nhiều alert được gắn nhãn nhiều hơn.
- Người điều tra có thể dùng cùng một quy tắc nên bỏ sót một dạng anomaly mới.
- False alarm được đóng nhanh nhưng không ghi nguyên nhân.

Để cải thiện:

1. Dùng taxonomy kết luận thống nhất.
2. Lưu bằng chứng và lý do đóng/mở alert.
3. Lấy mẫu ngẫu nhiên cả vùng score thấp.
4. Đo thời gian từ alert tới nhãn.
5. Theo dõi tỷ lệ pending và inconclusive.
6. Tách dữ liệu điều tra khỏi dữ liệu test cuối.
7. Kiểm tra bias theo nhóm và người xử lý.

Nếu dùng nhãn phản hồi để huấn luyện, cần tránh vòng lặp chỉ học những gì mô hình cũ đã cảnh báo. Một chiến lược sampling có kiểm soát giúp thu thập nhãn từ các vùng mà mô hình hiện tại ít chú ý.

## 20. Thực hành Python: Isolation Forest, threshold và metric

Ví dụ sau giả định tập train chủ yếu là hành vi bình thường, validation có nhãn để chọn threshold và test được giữ lại để đánh giá cuối. Tất cả feature phải được tạo từ thông tin sẵn có tại cutoff.

~~~python
import numpy as np

from sklearn.ensemble import IsolationForest
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_score,
    recall_score,
)

# y_valid và y_test: 1 = anomaly, 0 = normal.
model = IsolationForest(
    n_estimators=300,
    contamination="auto",
    random_state=42,
    n_jobs=-1,
)
model.fit(X_train_normal)

# score_samples: giá trị càng thấp thường càng bất thường.
# Đổi dấu để score lớn hơn nghĩa là đáng nghi hơn.
valid_score = -model.score_samples(X_valid)
test_score = -model.score_samples(X_test)

# Chọn threshold trên validation theo F-beta hoặc yêu cầu vận hành.
candidate_thresholds = np.quantile(
    valid_score,
    np.linspace(0.90, 0.999, 100),
)

best_threshold = None
best_f1 = -1.0

for threshold in candidate_thresholds:
    valid_pred = (valid_score >= threshold).astype(int)
    precision = precision_score(
        y_valid,
        valid_pred,
        zero_division=0,
    )
    recall = recall_score(
        y_valid,
        valid_pred,
        zero_division=0,
    )
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall > 0
        else 0.0
    )
    if f1 > best_f1:
        best_f1 = f1
        best_threshold = threshold

test_pred = (test_score >= best_threshold).astype(int)

print("Threshold:", best_threshold)
print("Validation F1:", best_f1)
print("Test precision:", precision_score(y_test, test_pred, zero_division=0))
print("Test recall:", recall_score(y_test, test_pred, zero_division=0))
print("Test average precision (AP):", average_precision_score(y_test, test_score))
print("Test confusion matrix:")
print(confusion_matrix(y_test, test_pred))
~~~

Các lưu ý quan trọng:

- Mã giả định nhãn 1 là anomaly và nhãn 0 là normal.
- Nếu train chứa anomaly, Isolation Forest vẫn có thể fit nhưng giả định “đa số là bình thường” cần được kiểm tra.
- Threshold được chọn trên validation; không chọn lại bằng test.
- Tối ưu F1 chỉ là ví dụ. Trong vận hành, có thể tối ưu recall với giới hạn alert/day hoặc tổng chi phí.
- `contamination` trong IsolationForest ảnh hưởng quy tắc threshold nội bộ của estimator; ở đây ta dùng score thô và threshold validation riêng. Không diễn giải contamination như tỷ lệ anomaly thật đã biết.
- Average precision (AP) tóm tắt precision-recall theo cách nội suy riêng của scikit-learn; không đồng nhất nó với diện tích hình học tính bằng quy tắc hình thang. Cần nhãn test đủ tin cậy và phản ánh tỷ lệ anomaly triển khai.

## 21. Ví dụ quy trình điều tra false alarm và drift

Giả sử hệ thống cảnh báo số lượt tải tài liệu của học viên tăng mạnh trong buổi tối. Đội vận hành xác minh phần lớn alert đến từ một nhóm giảng viên đang chuẩn bị tài liệu cho kỳ thi.

Một quy trình phân tích:

1. Kiểm tra timestamp, loại tài khoản và phiên bản ứng dụng để xác nhận dữ liệu đúng.
2. So sánh score theo vai trò tài khoản và khung giờ.
3. Kiểm tra lịch thi/chiến dịch để xác định thay đổi có hợp lệ không.
4. Đánh giá false alarm theo sự kiện, không tính mỗi lượt tải thành một false alert độc lập.
5. Thêm context role và lịch hoạt động nếu có cơ sở, hoặc tạo baseline theo vai trò.
6. Đánh giá lại precision/recall trên giai đoạn mới và kiểm tra nhóm học viên thông thường để tránh che giấu hành vi thật.
7. Theo dõi score, alert rate và phản hồi sau khi cập nhật.

Nếu số lượt tải tăng vì logging bị nhân đôi, đây là lỗi dữ liệu cần sửa. Nếu tăng vì kỳ thi, đó có thể là seasonal/contextual change. Nếu một nhóm tài khoản mới bắt đầu tải bất thường ngoài kỳ thi, cần tiếp tục điều tra chứ không được miễn cảnh báo toàn bộ nhóm.

## 22. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
Xem score cao là sự cố đã xác nhận | Tạo false alarm và báo cáo sai | Tách score, alert và nhãn xác minh |
Xem mọi alert chưa có nhãn là false positive | Đánh giá precision thấp giả | Theo dõi pending/inconclusive |
Chỉ kiểm tra alert, không lấy mẫu vùng score thấp | Không đo được false negative | Lấy mẫu có kiểm soát vùng không alert |
Dùng accuracy cho anomaly hiếm | Che giấu recall bằng 0 | Báo PR-AUC, precision, recall và alert burden |
Chọn threshold trên test | Overfit tập đánh giá cuối | Chọn trên validation, test một lần |
Dùng quantile như tỷ lệ false positive | Nhầm tỷ lệ đuôi với tỷ lệ lỗi | Nêu giả định về reference và nhãn |
Dùng một baseline cho mọi nhóm | Hành vi hợp lệ thành false alarm | Xây dựng context có căn cứ |
Tạo threshold riêng cho nhóm quá nhỏ | Ngưỡng không ổn định | Minimum sample và hierarchical fallback |
Nhầm seasonality với drift | Điều chỉnh mô hình sai nguyên nhân | So cùng giờ, thứ, mùa và lịch sự kiện |
Retrain ngay khi PSI cao | Học cả lỗi dữ liệu hoặc sự cố vào baseline | Điều tra data quality và nguyên nhân trước |
Không lưu model version/threshold | Không truy nguyên được alert | Lưu metadata theo từng cảnh báo |
Chỉ dùng feedback từ alert đã chọn | Feedback loop và selection bias | Lấy mẫu vùng score thấp, theo dõi xác suất lấy mẫu |
Đánh giá từng dòng thay vì sự kiện | Một sự cố bị đếm thành nhiều alert | Gom alert theo thực thể và cửa sổ thời gian |

## 23. Bài tập thực hành

### Bài tập 1 — Phân tích false alarm

Một hệ thống phát hiện bất thường gửi 500 alert trong một ngày. Đội điều tra xác nhận:

- 80 alert là sự cố thực.
- 320 alert là hành vi hợp lệ.
- 100 alert chưa đủ bằng chứng.

1. Precision đã xác minh tối thiểu theo các alert có kết luận là bao nhiêu?
2. Vì sao không nên tự động xem 100 alert pending là false positive?
3. Đề xuất hai metric vận hành cần báo cáo thêm.

### Bài tập 2 — Chọn threshold

Validation cho kết quả:

| Threshold | TP | FP | FN | Alert/ngày dự kiến |
|---:|---:|---:|---:|---:|
| 0,40 | 90 | 180 | 10 | 270 |
| 0,55 | 82 | 70 | 18 | 152 |
| 0,70 | 65 | 25 | 35 | 90 |

Đội vận hành có thể xử lý tối đa 160 alert/ngày và muốn recall ít nhất 80%.

1. Threshold nào thỏa cả hai điều kiện trên?
2. Tính precision và recall của cấu hình đó.
3. Vì sao vẫn cần đánh giá trên test theo thời gian?

### Bài tập 3 — Bất thường theo ngữ cảnh

Một hệ thống dùng ngưỡng chung 50 lượt tải/giờ. Tài khoản giảng viên thường tải 80 lượt/giờ vào tuần trước kỳ thi; tài khoản học viên thường tải 3 lượt/giờ. Một học viên tải 25 lượt/giờ.

1. Vì sao ngưỡng chung có thể bỏ sót trường hợp đáng điều tra?
2. Đề xuất context và baseline phù hợp.
3. Cần làm gì nếu một nhóm chỉ có 5 quan sát lịch sử?

### Bài tập 4 — Phân biệt drift

Sau khi ứng dụng phát hành phiên bản mới:

- Tỷ lệ sự kiện thiếu trường device tăng từ 1% lên 25%.
- Anomaly score tăng mạnh.
- Nhãn sự cố đã xác minh chưa tăng.

1. Loại drift/vấn đề nào cần nghi ngờ đầu tiên?
2. Nên điều tra điều gì trước khi retrain?
3. Nêu hai chỉ số cần theo dõi sau khi sửa.

### Bài tập 5 — Feedback loop

Đội điều tra chỉ xem 1% alert có score cao nhất. Các trường hợp score thấp chưa bao giờ được lấy mẫu. Sau vài tháng, mô hình mới chỉ học từ các loại anomaly mà mô hình cũ đã phát hiện.

1. Đây là loại thiên lệch nào?
2. Vì sao nhãn thu được không đại diện?
3. Thiết kế một chính sách sampling để cải thiện coverage.

## 24. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

Trong 400 alert đã có kết luận, 80 là sự cố thực và 320 là hợp lệ. Precision trên nhóm đã xác minh là:

\[
Precision=\frac{80}{80+320}=0{,}20=20\%.
\]

100 alert pending chưa có nhãn nên không thể tự động tính là false positive. Cần báo tỷ lệ pending là 20% tổng alert và theo dõi thời gian xác minh. Metric vận hành bổ sung có thể là alert trên 1.000 tài khoản/ngày, thời gian xử lý trung vị, tỷ lệ alert được xác minh hoặc số false alarm mỗi ca.

### Đáp án Bài tập 2

Threshold 0,55 có 152 alert/ngày, không vượt ngân sách 160, và recall:

\[
Recall=\frac{82}{82+18}=0{,}82=82\%.
\]

Precision:

\[
Precision=\frac{82}{82+70}\approx0{,}539=53{,}9\%.
\]

Threshold 0,40 vượt ngân sách. Threshold 0,70 có alert thấp nhưng recall chỉ \(65/(65+35)=65\%\). Cần test theo thời gian vì phân phối và tỷ lệ sự cố có thể thay đổi; validation có thể không đại diện cho giai đoạn triển khai.

### Đáp án Bài tập 3

Ngưỡng chung 50 có thể không phát hiện 25 lượt/giờ ở học viên, dù mức này cao hơn nhiều so với baseline 3. Nên so theo vai trò tài khoản, khung giờ, giai đoạn khóa học hoặc lịch thi. Nhóm chỉ có 5 mẫu chưa đủ để tạo threshold riêng ổn định; dùng baseline nhóm cha/toàn cục có điều kiện, shrinkage và yêu cầu thêm dữ liệu.

### Đáp án Bài tập 4

Trước tiên nghi ngờ data quality drift hoặc thay đổi instrumentation do phiên bản mới, vì missing device tăng rõ cùng lúc score tăng mà nhãn sự cố chưa tăng. Kiểm tra schema, logging, mapping phiên bản, tỷ lệ missing theo endpoint và timestamp trước khi retrain. Sau sửa, theo dõi missing rate, score distribution, alert rate và precision/recall khi nhãn đã trưởng thành.

### Đáp án Bài tập 5

Đây là selection bias trong quá trình gắn nhãn, đồng thời tạo feedback loop. Nhãn chỉ phản ánh vùng mà mô hình cũ chọn nên không thể đại diện cho toàn bộ score distribution. Có thể lấy mẫu ngẫu nhiên theo các dải score, theo phân khúc và theo thời gian; lưu xác suất chọn mẫu; tăng tỷ lệ lấy mẫu vùng score thấp đủ để ước lượng false negative; tiếp tục ưu tiên điều tra alert nguy cơ cao.

## 25. Checklist vận hành anomaly detection

- [ ] Đã định nghĩa anomaly, alert, false alarm và đơn vị đánh giá theo sự kiện.
- [ ] Đã tách score, threshold, alert và nhãn xác minh.
- [ ] Đã báo precision, recall, PR-AUC, FPR và số alert theo thời gian.
- [ ] Đã theo dõi pending/inconclusive và độ trễ gắn nhãn.
- [ ] Đã chọn threshold trên validation theo chi phí hoặc ngân sách xử lý.
- [ ] Đã giữ test cuối theo thời gian/nhóm phù hợp với mục tiêu triển khai.
- [ ] Đã lấy mẫu có kiểm soát cả vùng score thấp để tìm false negative.
- [ ] Đã xác định context có ý nghĩa và minimum sample cho baseline nhóm.
- [ ] Đã tránh temporal leakage trong context và baseline.
- [ ] Đã theo dõi data quality, feature distribution, score, alert và outcome.
- [ ] Đã phân biệt data drift, seasonal change và concept drift.
- [ ] Đã dùng cửa sổ reference/current phù hợp và so sánh cùng mùa khi cần.
- [ ] Đã điều tra nguyên nhân trước khi đổi threshold hoặc retrain.
- [ ] Đã lưu model version, preprocessing, threshold, context và kết quả điều tra.
- [ ] Đã có runbook, người phụ trách và phương án rollback.

**Một hệ thống phát hiện bất thường tốt phải kiểm soát được false alarm, nhận ra khi dữ liệu thay đổi và đánh giá mỗi quan sát trong ngữ cảnh phù hợp.** Hãy kết hợp metric có nhãn với tải cảnh báo thực tế, xây dựng baseline theo điều kiện có đủ dữ liệu, theo dõi drift ở cả đầu vào lẫn score và kết quả, rồi điều tra nguyên nhân trước khi điều chỉnh mô hình. Anomaly score là tín hiệu để ưu tiên xem xét; quyết định cuối cùng cần dựa trên bằng chứng và mục tiêu vận hành.
