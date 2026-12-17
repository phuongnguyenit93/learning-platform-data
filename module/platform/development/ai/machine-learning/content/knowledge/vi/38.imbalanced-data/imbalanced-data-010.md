# Đánh giá theo precision-recall và năng lực xử lý kết quả dự đoán

Trong bài toán phân loại mất cân bằng, mô hình có thể tìm được nhiều trường hợp thuộc lớp hiếm nhưng đồng thời tạo ra quá nhiều cảnh báo giả. Một hệ thống phát hiện gian lận có recall cao chưa chắc vận hành tốt nếu đội điều tra không thể xử lý toàn bộ giao dịch bị gắn cờ. Ngược lại, mô hình có precision cao nhưng chỉ phát hiện được một phần nhỏ trường hợp thực sự quan trọng có thể bỏ sót quá nhiều rủi ro.

Vì vậy, đánh giá mô hình cần kết nối **precision-recall** với **năng lực xử lý kết quả dự đoán**. Precision và recall mô tả chất lượng phân loại ở một ngưỡng; năng lực xử lý mô tả số lượng cảnh báo mà con người hoặc hệ thống phía sau có thể tiếp nhận trong một đơn vị thời gian, thời gian xử lý trung bình, tồn đọng và yêu cầu SLA. Điểm vận hành phù hợp phải thỏa cả mục tiêu chất lượng lẫn giới hạn nguồn lực.

Bài thuộc chương **Dữ liệu mất cân bằng**, tập trung vào đánh giá theo precision-recall và năng lực xử lý kết quả dự đoán. Người học sẽ đọc PR curve, chọn threshold, ước lượng số true/false positives, so sánh threshold với top-K, quy đổi metric thành workload, thiết kế hàng đợi xử lý và xác nhận quyết định trên validation/test có prevalence phù hợp.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích precision, recall và mối quan hệ đánh đổi giữa chúng.
2. Đọc precision-recall curve và average precision trong dữ liệu mất cân bằng.
3. Tính số cảnh báo, true positives, false positives và false negatives từ volume cùng prevalence.
4. Chuyển giới hạn nhân lực hoặc hệ thống thành ngân sách xử lý kết quả dự đoán.
5. Phân biệt chọn threshold với chọn top-K theo năng lực cố định.
6. Chọn điểm vận hành theo ràng buộc precision, recall, workload và chi phí sai lầm.
7. Phân biệt metric xếp hạng với calibration của xác suất.
8. Đánh giá tác động của prevalence và sampling design lên precision.
9. Thiết kế validation/test để phản ánh đúng lưu lượng và năng lực vận hành.
10. Theo dõi cảnh báo, backlog, SLA và hiệu quả sau triển khai.

## 2. Precision và recall trong bài toán mất cân bằng

Trong phân loại nhị phân, quy ước lớp cần phát hiện là positive. Từ confusion matrix:

- **TP (True Positive):** positive thật được dự đoán positive;
- **FP (False Positive):** negative thật bị dự đoán positive;
- **FN (False Negative):** positive thật bị dự đoán negative;
- **TN (True Negative):** negative thật được dự đoán negative.

Precision và recall được định nghĩa:

\[
Precision=\frac{TP}{TP+FP},
\qquad
Recall=\frac{TP}{TP+FN}.
\]

### 2.1. Precision trả lời câu hỏi nào?

Precision cho biết trong số kết quả được gắn cờ positive, tỷ lệ nào thực sự là positive.

Ví dụ, hệ thống tạo 200 cảnh báo và 60 cảnh báo đúng là gian lận:

\[
Precision=\frac{60}{200}=0.30.
\]

Như vậy, 30% cảnh báo đúng và 70% là false positive. Nếu mỗi cảnh báo cần chuyên viên điều tra, precision thấp làm tăng khối lượng công việc trên mỗi trường hợp phát hiện đúng.

### 2.2. Recall trả lời câu hỏi nào?

Recall cho biết trong số tất cả positive thật, mô hình tìm được bao nhiêu.

Nếu trong ngày có 100 giao dịch gian lận và mô hình phát hiện 60:

\[
Recall=\frac{60}{100}=0.60.
\]

Recall 60% nghĩa là còn 40 trường hợp gian lận bị bỏ sót trong tập đánh giá.

### 2.3. Đánh đổi giữa precision và recall

Khi hạ threshold, mô hình thường gắn cờ nhiều mẫu hơn:

- Recall thường tăng vì ít positive bị bỏ sót;
- Precision có thể giảm vì thêm nhiều false positive;
- Số cảnh báo và workload thường tăng.

Khi nâng threshold:

- Số cảnh báo thường giảm;
- Precision có thể tăng;
- Recall thường giảm.

Đây là xu hướng thường gặp, không phải quy luật đơn điệu tuyệt đối ở mọi tập dữ liệu do thứ tự score và các điểm hòa có thể ảnh hưởng. Cần đo trên dữ liệu validation.

### 2.4. F1 và F-beta không mô tả đầy đủ năng lực xử lý

F1 là trung bình điều hòa của precision và recall:

\[
F_1=
2\cdot\frac{Precision\cdot Recall}
{Precision+Recall}.
\]

F-beta tổng quát:

\[
F_\beta=
(1+\beta^2)
\frac{Precision\cdot Recall}
{\beta^2 Precision+Recall}.
\]

Với \(\beta>1\), recall có trọng số tương đối lớn hơn; với \(\beta<1\), precision được ưu tiên hơn. Tuy nhiên, F1/F-beta không trực tiếp nói đội vận hành phải xử lý bao nhiêu cảnh báo mỗi ngày. Một mô hình có F1 cao vẫn có thể vượt quá năng lực xử lý.

## 3. Precision-recall curve và average precision

Một bộ phân loại thường tạo score hoặc xác suất \(s(x)\). Threshold \(t\) chuyển score thành nhãn:

\[
\hat y=
\begin{cases}
1 & s(x)\geq t,\\
0 & s(x)<t.
\end{cases}
\]

Thay đổi \(t\) tạo ra nhiều cặp precision-recall khác nhau.

### 3.1. PR curve

Precision-recall curve biểu diễn precision theo recall khi thay đổi threshold. Mỗi điểm trên đường cong tương ứng một ngưỡng và một số lượng dự đoán positive.

PR curve hữu ích khi positive hiếm vì cho thấy chất lượng của nhóm cảnh báo ở các mức recall khác nhau. Nó giúp trả lời: “Nếu muốn tìm thêm positive, precision và số cảnh báo sẽ thay đổi ra sao?”.

### 3.2. Average Precision

Average Precision (AP) tổng hợp precision tại các mức recall tăng dần. Một cách viết thường dùng là:

\[
AP=\sum_n (R_n-R_{n-1})P_n,
\]

trong đó \(P_n\) là precision tại điểm thứ \(n\) và \(R_n\) là recall tương ứng. AP thường được dùng như một chỉ số xếp hạng cho bài toán mất cân bằng. AP và diện tích PR curve tính bằng quy tắc nội suy hình thang không nhất thiết giống nhau; báo cáo cần ghi rõ metric được dùng.

AP khác với việc lấy một threshold rồi tính F1. AP đánh giá thứ tự xếp hạng trên nhiều threshold; nó không cho biết một điểm vận hành cụ thể có nằm trong năng lực xử lý hay không.

### 3.3. Baseline của PR phụ thuộc prevalence

Với bộ xếp hạng ngẫu nhiên, precision kỳ vọng xấp xỉ prevalence của positive class. Nếu chỉ 1% mẫu là positive, baseline precision của xếp hạng ngẫu nhiên xấp xỉ 0.01.

Do đó, AP/PR-AUC phụ thuộc tỷ lệ positive trong tập đánh giá. Không nên so sánh AP từ hai tập có prevalence rất khác nhau mà không xem xét cách lấy mẫu và mục tiêu triển khai.

### 3.4. PR curve không thay thế confusion matrix

PR curve mô tả nhiều ngưỡng nhưng báo cáo vận hành vẫn cần confusion matrix tại threshold được chọn:

- Bao nhiêu TP được tìm thấy?
- Bao nhiêu FP phải xử lý?
- Bao nhiêu FN còn bị bỏ sót?
- Có bao nhiêu mẫu được đưa vào hàng đợi?

Các số đếm giúp chuyển metric thành quyết định nguồn lực.

## 4. Từ prevalence và volume đến số cảnh báo

Precision và recall có thể được quy đổi thành số lượng dự kiến khi biết tổng lưu lượng và prevalence.

Giả sử trong một khoảng thời gian:

- \(N\): tổng số trường hợp đầu vào;
- \(\pi\): prevalence của positive class;
- \(r\): recall tại threshold;
- \(p\): precision tại threshold.

Số positive thật kỳ vọng:

\[
N_+=N\pi.
\]

Số true positives:

\[
TP=N\pi r.
\]

Số false negatives:

\[
FN=N\pi(1-r).
\]

Nếu precision khác 0, tổng số cảnh báo positive là:

\[
A=TP+FP=\frac{TP}{p}.
\]

Do đó:

\[
FP=A-TP
= N\pi r\left(\frac{1}{p}-1\right).
\]

Số trường hợp được gắn cờ mỗi ngày phụ thuộc cả volume, prevalence, recall và precision. Precision không chỉ là một tỷ lệ thống kê; nó quyết định workload trên mỗi TP được phát hiện.

### 4.1. Ví dụ tính workload

Một hệ thống nhận 10.000 giao dịch mỗi ngày, prevalence gian lận là 1%. Tại một threshold, mô hình đạt recall 80% và precision 20%.

Số gian lận thật:

\[
N_+=10{,}000\times0.01=100.
\]

Số gian lận phát hiện đúng:

\[
TP=100\times0.80=80.
\]

Tổng số cảnh báo:

\[
A=\frac{80}{0.20}=400.
\]

Số cảnh báo giả:

\[
FP=400-80=320.
\]

Số gian lận bị bỏ sót:

\[
FN=100-80=20.
\]

Như vậy, để phát hiện 80 giao dịch gian lận, đội điều tra phải tiếp nhận 400 cảnh báo, trong đó 320 cảnh báo là giả.

### 4.2. Workload trên mỗi true positive

Số cảnh báo cần xử lý trên mỗi trường hợp phát hiện đúng:

\[
WorkloadPerTP=\frac{TP+FP}{TP}=\frac{1}{Precision}.
\]

Nếu precision là 20%, trung bình cần xử lý 5 cảnh báo để có 1 true positive. Nếu precision là 50%, con số giảm còn 2 cảnh báo cho mỗi true positive.

Chỉ số này hữu ích khi mỗi cảnh báo có chi phí điều tra tương tự. Nếu thời gian xử lý khác nhau theo loại cảnh báo, cần tính workload bằng thời gian hoặc chi phí thực tế.

### 4.3. Giới hạn khi prevalence thay đổi

Cùng một mô hình và threshold có thể có precision khác khi prevalence thay đổi. Nếu tỷ lệ gian lận tăng, precision có thể tăng; nếu tỷ lệ gian lận giảm, precision có thể giảm, ngay cả khi sensitivity và specificity không đổi.

Vì vậy, dự báo workload cần dùng prevalence phù hợp với giai đoạn vận hành, đồng thời theo dõi drift và tỷ lệ positive thực tế khi nhãn đã trưởng thành.


## 5. Ước lượng năng lực xử lý của đội vận hành

Năng lực xử lý (review capacity) là số trường hợp đội vận hành có thể xem xét trong một đơn vị thời gian mà vẫn đáp ứng chất lượng và SLA.

### 5.1. Tính từ nhân lực và thời gian xử lý

Giả sử:

- \(R\): số người có thể xử lý cảnh báo;
- \(H\): số giờ làm việc mỗi người trong ngày;
- \(u\): tỷ lệ thời gian dành cho xử lý cảnh báo sau khi trừ họp, nghỉ và công việc khác;
- \(t\): thời gian xử lý trung bình cho một cảnh báo, tính bằng phút.

Năng lực xử lý xấp xỉ:

\[
C=\frac{R\times H\times60\times u}{t}.
\]

Ví dụ có 5 chuyên viên, mỗi người làm việc 6 giờ mỗi ngày, dành 75% thời gian cho cảnh báo và trung bình cần 12 phút cho một trường hợp:

\[
C=\frac{5\times6\times60\times0.75}{12}
=112.5.
\]

Năng lực ước tính khoảng 112 trường hợp/ngày. Đây là mức trung bình lý thuyết; cần dự phòng cho ngày cao điểm, ca khó và thời gian xử lý không đồng đều.

### 5.2. Dùng phân phối thời gian xử lý thay vì chỉ trung bình

Thời gian xử lý có thể lệch phải: phần lớn trường hợp đơn giản nhưng một số ít cần điều tra lâu. Khi đó, trung bình có thể che giấu tải ở phân vị cao.

Nên theo dõi median, P90/P95 handling time, tỷ lệ chuyển cấp, tỷ lệ cần bổ sung chứng cứ và thời gian từ lúc nhận đến lúc đóng cảnh báo.

Nếu các loại cảnh báo có thời gian xử lý khác nhau, tính năng lực theo từng nhóm hoặc dùng tổng phút lao động dự kiến thay cho số lượng đơn thuần.

### 5.3. Năng lực không nên dùng hết 100%

Nếu dự báo đúng bằng năng lực tối đa, một đợt tăng lưu lượng hoặc nhiều ca khó bất thường có thể làm backlog tăng. Cần có buffer cho biến động và các nhiệm vụ phát sinh.

Có thể đặt ngân sách vận hành dưới năng lực lý thuyết, dựa trên dữ liệu thực tế về arrival rate, thời gian xử lý và SLA. Mức buffer nên được xác định bằng mô phỏng hoặc dữ liệu vận hành, không áp dụng một tỷ lệ cố định cho mọi đội.

### 5.4. Backlog và SLA

Gọi:

- \(B_t\): số trường hợp tồn đầu kỳ;
- \(A_t\): số cảnh báo mới đến trong kỳ;
- \(D_t\): số trường hợp được xử lý xong trong kỳ.

Backlog cuối kỳ:

\[
B_{t+1}=\max(0,B_t+A_t-D_t).
\]

Nếu cảnh báo đến liên tục nhiều kỳ với tốc độ lớn hơn năng lực xử lý, backlog sẽ tăng và thời gian chờ kéo dài. Một threshold có precision tốt vẫn không phù hợp nếu nó tạo lượng cảnh báo vượt throughput trong các giờ cao điểm.

Cần đánh giá không chỉ số cảnh báo trung bình mỗi ngày mà cả phân bố theo giờ, ngày trong tuần và mùa vụ.

### 5.5. SLA và mức độ ưu tiên

Không phải mọi cảnh báo đều có cùng thời hạn. Có thể chia hàng đợi theo mức rủi ro:

- Cảnh báo rất cao cần xử lý trong thời gian ngắn;
- Cảnh báo trung bình được xử lý theo hàng đợi;
- Cảnh báo thấp có thể được lấy mẫu kiểm tra hoặc chuyển sang phân tích sau.

Quy tắc ưu tiên cần được xác định trước, có tiêu chí rõ và được đánh giá theo cả recall ở nhóm quan trọng lẫn tỷ lệ đáp ứng SLA.

## 6. Chọn threshold dưới ràng buộc năng lực

Threshold biến score thành hành động. Trong vận hành, chọn threshold là bài toán tối ưu có ràng buộc, không chỉ là tìm giá trị làm F1 cao nhất.

### 6.1. Ràng buộc workload

Có thể chọn threshold để tối đa recall trong khi số cảnh báo không vượt quá năng lực:

\[
\max_t Recall(t)
\]

với điều kiện:

\[
Alerts(t)\leq C.
\]

Cũng có thể đặt thêm precision tối thiểu:

\[
Precision(t)\geq p_{min}.
\]

Cách đặt ràng buộc tùy nghiệp vụ. Nếu bỏ sót có chi phí rất lớn, ưu tiên recall trong ngân sách xử lý; nếu cảnh báo giả gây quá tải hoặc ảnh hưởng khách hàng, cần thêm precision/FP guardrail.

### 6.2. Tối ưu chi phí kỳ vọng

Một cách khác là ước lượng tổng chi phí:

\[
Cost(t)=
c_{FN}\cdot FN(t)
+c_{FP}\cdot FP(t)
+c_R\cdot Alerts(t),
\]

trong đó:

- \(c_{FN}\): chi phí của một false negative;
- \(c_{FP}\): chi phí của một false positive;
- \(c_R\): chi phí xử lý một cảnh báo.

Có thể thêm chi phí trễ SLA hoặc chi phí tồn đọng nếu có dữ liệu. Các chi phí cần được ước lượng từ nghiệp vụ; không nên đặt tùy ý chỉ để chọn threshold mong muốn.

### 6.3. Chọn threshold trên validation

Quy trình:

1. Fit mô hình trên train;
2. Tạo score trên validation có prevalence phù hợp;
3. Tính PR curve và số cảnh báo ở từng threshold;
4. Loại threshold vi phạm năng lực hoặc precision guardrail;
5. Chọn threshold tối đa hóa mục tiêu đã định;
6. Khóa threshold cùng phiên bản mô hình;
7. Đánh giá một lần trên test độc lập.

Không chọn threshold bằng cách thử trên test rồi giữ giá trị tốt nhất. Nếu validation được dùng nhiều vòng, cân nhắc nested CV hoặc một validation holdout mới để kiểm tra độ ổn định của lựa chọn.

### 6.4. Khi không có threshold khả thi

Có thể không tồn tại threshold đồng thời đáp ứng recall tối thiểu, precision tối thiểu và capacity. Đây là thông tin quan trọng: mô hình hiện tại chưa đạt yêu cầu vận hành.

Các lựa chọn gồm cải thiện dữ liệu/mô hình, tăng năng lực xử lý, giảm phạm vi tự động hóa, dùng nhiều mức ưu tiên hoặc chuyển một phần trường hợp sang quy trình khác. Không nên nới metric sau khi xem test mà không ghi rõ quyết định nghiệp vụ.

## 7. Threshold cố định và top-K theo năng lực

Hai cách phổ biến để kiểm soát số lượng kết quả cần xử lý là threshold cố định và top-K.

### 7.1. Threshold cố định

Chỉ chuyển mẫu thành cảnh báo nếu:

\[
s(x)\geq t.
\]

Ưu điểm:

- Có quy tắc dễ giải thích;
- Có thể vận hành trực tuyến từng mẫu;
- Score vượt ngưỡng có ý nghĩa nhất quán nếu mô hình và phân phối score ổn định; nếu diễn giải score như xác suất, cần kiểm tra calibration.

Hạn chế:

- Số cảnh báo thay đổi khi volume hoặc prevalence thay đổi;
- Một ngày cao điểm có thể vượt năng lực;
- Nếu phân phối score drift, cùng threshold có thể tạo workload rất khác.

### 7.2. Top-K trong mỗi khoảng thời gian

Nếu đội chỉ xử lý tối đa \(K\) trường hợp mỗi ngày, có thể xếp hạng score và chọn K trường hợp cao nhất trong ngày:

\[
Selected=\operatorname{TopK}\{s(x_1),\ldots,s(x_N)\}.
\]

Ưu điểm:

- Số trường hợp được đưa vào hàng đợi có giới hạn rõ;
- Phù hợp khi năng lực xử lý cố định và có thể chấm điểm theo batch;
- Không cần xác suất đã calibration để xếp hạng, miễn score có thứ tự hữu ích.

Hạn chế:

- Threshold hiệu dụng thay đổi theo ngày;
- Nếu ngày đó không có positive, top-K vẫn tạo K cảnh báo;
- Nếu số mẫu đầu vào ít hơn K, có thể không dùng hết năng lực;
- Khi chất lượng ranking giảm, top-K vẫn lấp đầy hàng đợi nhưng precision có thể thấp.

### 7.3. Xử lý điểm hòa tại ranh giới K

Nếu nhiều mẫu có cùng score tại vị trí thứ K, quy tắc top-K cần tie-break ổn định, chẳng hạn timestamp hoặc ID đã được quy định. Không dùng thuộc tính nhạy cảm hoặc thông tin tương lai làm tie-break nếu không có cơ sở hợp lệ.

Có thể chọn tất cả mẫu có score bằng ngưỡng K, nhưng khi đó số cảnh báo có thể vượt capacity. Nếu capacity là giới hạn cứng, cần quy tắc chọn đúng K mẫu.

### 7.4. K nên được tính theo kỳ vận hành

Không nên lấy top 200 trên toàn bộ một tập test kéo dài 30 ngày nếu đội có thể xử lý 200 trường hợp mỗi ngày. Cần xếp hạng theo từng ngày hoặc từng ca, đúng với kỳ mà capacity được cấp.

Khi lưu lượng theo giờ biến động, có thể dùng top-K theo ca hoặc phân bổ quota theo mức độ ưu tiên.

### 7.5. Kết hợp threshold và top-K

Một quy tắc kết hợp có thể là:

- Chỉ xem xét mẫu có score vượt ngưỡng chất lượng tối thiểu;
- Trong số đó, chọn tối đa K mẫu có score cao nhất;
- Nếu ít hơn K mẫu vượt ngưỡng, không cần lấp đầy quota bằng cảnh báo điểm thấp.

Cách này giữ một guardrail score và giới hạn workload. Cần kiểm tra recall bị mất do quota và số năng lực không dùng hết.

## 8. Precision@K và Recall@K

Khi quy trình dùng top-K, metric cần phản ánh đúng danh sách được chọn.

\[
Precision@K=\frac{TP@K}{K},
\]

\[
Recall@K=\frac{TP@K}{N_+}.
\]

Trong đó \(TP@K\) là số positive thật nằm trong K kết quả được chọn và \(N_+\) là tổng số positive thật trong kỳ đánh giá. Công thức giả định \(K\leq N\); nếu số ứng viên ít hơn K, mẫu số precision là số thực tế được chọn.

### 8.1. Ví dụ

Một ngày có 10.000 giao dịch và 100 giao dịch gian lận thật. Đội điều tra có thể xem 150 giao dịch/ngày. Nếu top 150 chứa 60 giao dịch gian lận:

\[
Precision@150=\frac{60}{150}=0.40,
\]

\[
Recall@150=\frac{60}{100}=0.60.
\]

Đội xử lý 150 trường hợp, tìm được 60 gian lận và bỏ sót 40 gian lận. Đây là cách diễn giải trực tiếp hơn một threshold không gắn với quota.

### 8.2. So sánh top-K giữa các mô hình

Dùng cùng K, cùng thời gian, cùng tập ứng viên và cùng quy tắc tie-break. Nếu số lượng ứng viên mỗi ngày khác nhau, có thể báo cả K cố định và tỷ lệ K/N.

Không so sánh Precision@100 của một mô hình với Precision@500 của mô hình khác như thể cùng một ngân sách.

### 8.3. Coverage và tỷ lệ chuyển tiếp

Nếu hệ thống có thể bỏ qua mẫu dưới một ngưỡng hoặc chuyển một phần cho con người, cần báo:

- Tỷ lệ mẫu được tự động xử lý;
- Tỷ lệ mẫu chuyển chuyên viên;
- Số mẫu không được xem xét;
- Recall trên toàn bộ positive;
- Recall trong nhóm được chuyển tiếp.

Chỉ báo precision trong nhóm được xem xét có thể che giấu positive bị bỏ qua ở ngoài hàng đợi.


## 9. Calibration và quyết định theo chi phí

Precision-recall curve chỉ cần score có khả năng xếp hạng. Nhưng nếu muốn diễn giải score như xác suất hoặc tính chi phí kỳ vọng cho từng trường hợp, calibration trở nên quan trọng.

### 9.1. Ranking không đồng nghĩa với xác suất chính xác

Một mô hình có thể xếp hạng giao dịch rủi ro cao lên trước nhưng dự đoán xác suất 0.8 trong khi tỷ lệ gian lận thực tế ở nhóm đó chỉ 0.3. Ranking vẫn có thể hữu ích cho top-K, nhưng xác suất không được calibration.

### 9.2. Calibration

Một mô hình được calibration tốt nếu trong các trường hợp dự đoán xác suất gần \(p\), tỷ lệ positive thực tế xấp xỉ \(p\).

Có thể kiểm tra reliability diagram, Brier score và log loss trên validation độc lập. Nếu dùng Platt scaling hoặc isotonic regression, fit calibrator trên dữ liệu calibration thuộc development, không fit trên test.

### 9.3. Ngưỡng theo chi phí Bayes

Nếu xác suất \(P(Y=1\mid x)\) được calibration và chỉ có hai hành động: cảnh báo hoặc không cảnh báo, ngưỡng quyết định có thể được suy ra từ chi phí:

- \(C_{FP}\): chi phí cảnh báo nhầm;
- \(C_{FN}\): chi phí bỏ sót positive.

Trong trường hợp đơn giản, không có chi phí hành động khác và xác suất đã calibration, cảnh báo khi:

\[
P(Y=1\mid x)>
\frac{C_{FP}}{C_{FP}+C_{FN}}.
\]

Đây là ngưỡng lý thuyết dưới các giả định đơn giản. Trong thực tế còn có năng lực xử lý, SLA, chi phí điều tra, tác động tới khách hàng và sai số của ước lượng chi phí. Khi có giới hạn capacity, cần kết hợp tối ưu chi phí với ràng buộc workload.

### 9.4. Chi phí xử lý không chỉ là chi phí FP

Mỗi cảnh báo có thể cần thời gian chuyên viên ngay cả khi đó là TP. Có thể tách:

- Chi phí xử lý một cảnh báo;
- Chi phí của FP ngoài thời gian xử lý;
- Thiệt hại của FN;
- Chi phí trễ phát hiện;
- Chi phí backlog và vi phạm SLA.

Một cảnh báo đúng nhưng phát hiện quá muộn vẫn có thể làm giảm giá trị vận hành.

## 10. Prevalence và cách lấy mẫu ảnh hưởng precision

Precision phụ thuộc tỷ lệ positive trong quần thể. Đây là điểm quan trọng khi đánh giá dữ liệu hiếm hoặc test được lấy mẫu phân tầng.

### 10.1. Công thức precision theo prevalence

Nếu sensitivity/recall là \(TPR\), false positive rate là \(FPR\), và prevalence là \(\pi\), thì:

\[
Precision=
\frac{TPR\cdot\pi}
{TPR\cdot\pi+FPR\cdot(1-\pi)}.
\]

Ngay cả khi TPR và FPR không đổi, precision có thể giảm mạnh khi prevalence thấp hơn.

### 10.2. Ví dụ prevalence giảm

Giả sử mô hình có recall 90% và FPR 2%.

Nếu prevalence là 5%:

\[
Precision=
\frac{0.90\times0.05}
{0.90\times0.05+0.02\times0.95}
\approx0.703.
\]

Nếu prevalence chỉ còn 1%:

\[
Precision=
\frac{0.90\times0.01}
{0.90\times0.01+0.02\times0.99}
\approx0.313.
\]

Mô hình giữ nguyên TPR và FPR nhưng precision giảm từ khoảng 70.3% xuống 31.3%. Điều này làm số cảnh báo giả tăng trên mỗi true positive.

### 10.3. Test cân bằng không đại diện precision triển khai

Nếu test được tạo bằng cách lấy 50% positive và 50% negative để tăng support, precision trên test không trực tiếp phản ánh prevalence thực tế.

Có thể dùng test phân tầng để ước lượng recall hoặc sensitivity theo lớp, nhưng khi báo precision, workload hoặc metric tổng thể, cần dùng prevalence mục tiêu và sampling weights phù hợp. Cách đơn giản nhất nếu có đủ dữ liệu là giữ một test set đại diện cho lưu lượng triển khai.

### 10.4. Prevalence thay đổi theo thời gian

Prevalence có thể thay đổi theo mùa vụ, chiến dịch, khu vực hoặc hành vi đối tượng. Cần theo dõi:

- Tỷ lệ positive khi nhãn đã trưởng thành;
- Số cảnh báo mỗi kỳ;
- Precision thực tế theo cohort;
- Tỷ lệ false positive và false negative;
- Phân phối score;
- Workload và backlog.

Không thể suy ra precision mới chỉ từ AP cũ nếu prevalence đã thay đổi.

## 11. Thiết kế đánh giá gắn với năng lực vận hành

Một phép đánh giá phù hợp cần mô phỏng cách mô hình sẽ tạo và chuyển kết quả cho đội xử lý.

### 11.1. Xác định đơn vị và kỳ vận hành

Trước khi tính top-K hoặc capacity, cần chốt:

- Một mẫu là giao dịch, khách hàng, hồ sơ hay sự kiện;
- Một cảnh báo tương ứng với một mẫu hay có thể gộp nhiều mẫu;
- Kỳ quota là giờ, ca, ngày hay tuần;
- Cảnh báo trùng lặp có được gộp không;
- Một positive có thể tạo nhiều cảnh báo hay chỉ một case.

Nếu 20 giao dịch cùng một khách hàng được gộp thành một case, năng lực xử lý phải tính theo case, không phải số giao dịch.

### 11.2. Validation phải mô phỏng volume thực tế

Validation dùng để chọn threshold hoặc K nên phản ánh:

- Prevalence mục tiêu;
- Volume trong từng kỳ;
- Mùa vụ và phân đoạn quan trọng;
- Cách gộp cảnh báo;
- Thời gian xử lý;
- Giới hạn nhân lực và SLA.

Nếu validation chỉ có 1.000 mẫu ngẫu nhiên nhưng vận hành xử lý 100.000 giao dịch/ngày, số cảnh báo dự kiến cần được quy đổi theo prevalence và volume, hoặc dùng một validation window đại diện.

### 11.3. Không chỉ kiểm tra trung bình

Hai mô hình có cùng 100 cảnh báo trung bình/ngày nhưng một mô hình có ngày 40 và ngày 250, mô hình còn lại ổn định quanh 100. Nếu capacity là 150/ngày, mô hình thứ hai có nguy cơ vượt tải cao hơn.

Nên báo:

- Mean/median alerts per period;
- P90/P95 alerts;
- Tỷ lệ kỳ vượt capacity;
- Backlog cuối kỳ;
- Tỷ lệ vi phạm SLA;
- Recall/precision theo kỳ và phân khúc.

### 11.4. Đánh giá theo ca hoặc theo nhóm xử lý

Nếu chuyên viên có chuyên môn khác nhau hoặc mỗi nhóm chỉ xử lý một loại case, cần tính capacity theo queue. Một mô hình có thể không vượt tổng capacity nhưng vẫn làm quá tải một queue chuyên biệt.

Có thể phân bổ quota theo nhóm rủi ro, nhưng cần kiểm tra recall và false negative trong từng queue.

### 11.5. Human-in-the-loop

Kết quả dự đoán có thể đi qua nhiều mức tự động hóa:

1. Score và xếp hạng;
2. Tự động xử lý trường hợp rất rõ theo chính sách;
3. Chuyển trường hợp trung gian cho con người;
4. Lưu mẫu điểm thấp để audit hoặc lấy mẫu giám sát.

Cần đánh giá chất lượng ở từng nhánh, tỷ lệ chuyển tiếp, workload và lỗi do con người. Không nên tự động hóa quyết định có tác động lớn chỉ dựa trên một threshold nếu quy trình cần kiểm tra bổ sung.


## 12. Chọn điểm vận hành có thể giải thích

Một quyết định vận hành tốt cần gắn với các ràng buộc cụ thể thay vì chọn threshold theo thói quen.

### 12.1. Xác định mục tiêu và guardrail

Ví dụ hệ thống phát hiện gian lận có thể đặt:

- Mục tiêu chính: tối đa recall;
- Giới hạn: không quá 150 cảnh báo/ngày;
- Guardrail: precision tối thiểu 25%;
- SLA: 90% cảnh báo rủi ro cao được xử lý trong 2 giờ;
- Guardrail bổ sung: số false positive không vượt khả năng điều tra.

Mỗi mục tiêu phải có cách đo và đơn vị thời gian rõ ràng. “Recall cao” hoặc “ít cảnh báo” chưa đủ để vận hành.

### 12.2. Không dùng F1 làm mục tiêu duy nhất

Nếu năng lực xử lý cố định, top-K có thể phù hợp hơn F1. Nếu precision phải đạt một mức tối thiểu, có thể tối đa recall dưới ràng buộc precision và capacity. Nếu chi phí FP/FN được ước lượng đáng tin cậy, tối ưu expected cost có thể phù hợp.

Metric lựa chọn cần được định trước và phản ánh hậu quả của hành động.

### 12.3. Đánh đổi theo đường cong PR

Có thể tạo bảng các threshold ứng viên. Bảng minh họa dưới đây giả định có 100 positive thật mỗi ngày:

| Threshold | Precision | Recall | Alerts/ngày | FP/ngày | Đáp ứng capacity 150? |
|---:|---:|---:|---:|---:|---|
| 0.20 | 0.18 | 0.90 | 500 | 410 | Không |
| 0.40 | 0.28 | 0.78 | 279 | 201 | Không |
| 0.60 | 0.43 | 0.62 | 144 | 82 | Có |
| 0.80 | 0.67 | 0.38 | 57 | 19 | Có |

Các số liệu trên chỉ minh họa cách đọc. Threshold 0.60 có thể là điểm khả thi nếu capacity là 150/ngày; nhưng nếu precision tối thiểu là 50%, nó không đạt guardrail. Threshold 0.80 đạt precision cao hơn nhưng bỏ sót nhiều positive hơn.

### 12.4. Chọn điểm trên validation rồi khóa

Sau khi chọn điểm vận hành, lưu threshold hoặc quy tắc top-K, model version, metric mục tiêu, capacity giả định và ngày đánh giá. Không thay đổi các quyết định này dựa trên test score.

Nếu đội vận hành thay đổi capacity sau đó, đó là thay đổi điều kiện nghiệp vụ. Có thể tính lại chính sách bằng validation/development data và cần đánh giá độc lập cho chính sách mới.

## 13. Ví dụ Python: chọn threshold theo capacity trên validation

Ví dụ tạo dữ liệu mất cân bằng, huấn luyện Logistic Regression và chọn threshold trên validation sao cho số cảnh báo không vượt quota cùng precision guardrail. Test chỉ đánh giá threshold đã chọn.

```python
import numpy as np

from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=6000,
    n_features=18,
    n_informative=7,
    n_redundant=4,
    weights=[0.95, 0.05],
    class_sep=1.0,
    random_state=42,
)

# Tách test lockbox trước mọi lựa chọn.
X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=11,
)

X_train, X_valid, y_train, y_valid = train_test_split(
    X_dev,
    y_dev,
    test_size=0.25,
    stratify=y_dev,
    random_state=17,
)

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        max_iter=2000,
        class_weight="balanced",
        random_state=23,
    ),
)
model.fit(X_train, y_train)

valid_scores = model.predict_proba(X_valid)[:, 1]

# Ví dụ: một batch validation tương ứng một ngày vận hành.
daily_capacity = 120
minimum_precision = 0.20

candidate_rules = []

for threshold in np.unique(valid_scores):
    valid_pred = (valid_scores >= threshold).astype(int)
    alert_count = int(valid_pred.sum())

    if alert_count == 0 or alert_count > daily_capacity:
        continue

    p = precision_score(
        y_valid,
        valid_pred,
        zero_division=0,
    )
    r = recall_score(
        y_valid,
        valid_pred,
        zero_division=0,
    )

    if p >= minimum_precision:
        candidate_rules.append({
            "threshold": float(threshold),
            "precision": float(p),
            "recall": float(r),
            "alerts": alert_count,
        })

if not candidate_rules:
    raise RuntimeError(
        "Không có threshold thỏa capacity và precision guardrail. "
        "Cần xem lại mô hình hoặc yêu cầu vận hành trên development data."
    )

# Tối đa recall trong các quy tắc khả thi.
selected = max(
    candidate_rules,
    key=lambda row: row["recall"],
)
selected_threshold = selected["threshold"]

print("Selected validation operating point:", selected)

# Chỉ mở test sau khi threshold đã được khóa.
test_scores = model.predict_proba(X_test)[:, 1]
test_pred = (test_scores >= selected_threshold).astype(int)

print("Test average precision:",
      average_precision_score(y_test, test_scores))
print("Test precision:",
      precision_score(y_test, test_pred, zero_division=0))
print("Test recall:",
      recall_score(y_test, test_pred, zero_division=0))
print("Test alerts:", int(test_pred.sum()))
print("Test confusion matrix:")
print(confusion_matrix(y_test, test_pred))
```

### 13.1. Diễn giải

- Validation dùng để chọn threshold theo capacity và precision guardrail;
- Test không tham gia chọn threshold;
- Test alerts có thể khác quota nếu volume hoặc phân phối score khác validation;
- Nếu capacity là giới hạn cứng trong từng batch, top-K có thể phù hợp hơn threshold cố định;
- Nếu không tìm được threshold khả thi, đó là tín hiệu mô hình/chính sách chưa đáp ứng yêu cầu.

Ví dụ giả định validation và test mỗi tập đại diện cho một kỳ có cùng quy mô. Nếu dữ liệu bao phủ nhiều ngày, phải nhóm theo ngày và đánh giá capacity theo từng ngày thay vì áp một quota cho toàn bộ tập.

## 14. Ví dụ Python: đánh giá top-K theo quota

Hàm sau chọn đúng K mẫu có score cao nhất trong một batch. Quy tắc sắp xếp ổn định giúp xử lý điểm hòa có thể tái lập; trong hệ thống thực, cần dùng tie-break được quy định trước.

Ví dụ này tiếp nối mục 13, sử dụng lại `model`, `X_valid`, `y_valid`, `X_test` và `y_test` đã được tạo ở đó.

```python
import numpy as np

from sklearn.metrics import (
    average_precision_score,
    precision_score,
    recall_score,
)

def predict_top_k(scores, k):
    scores = np.asarray(scores)
    predictions = np.zeros(len(scores), dtype=int)

    if k <= 0 or len(scores) == 0:
        return predictions

    k = min(int(k), len(scores))
    # Stable sort giữ thứ tự đầu vào khi score bằng nhau.
    # Trong production, đầu vào phải có thứ tự ổn định theo tie-break đã duyệt.
    order = np.argsort(scores, kind="stable")
    selected_indices = order[-k:]
    predictions[selected_indices] = 1

    return predictions

# Quota được xác định từ năng lực đội xử lý.
daily_capacity = 120

valid_scores = model.predict_proba(X_valid)[:, 1]
valid_top_k = predict_top_k(valid_scores, daily_capacity)

print("Validation alerts:", int(valid_top_k.sum()))
print("Validation precision@K:",
      precision_score(y_valid, valid_top_k, zero_division=0))
print("Validation recall@K:",
      recall_score(y_valid, valid_top_k, zero_division=0))

# Khóa K theo capacity; test chỉ đánh giá quy tắc đã định.
test_scores = model.predict_proba(X_test)[:, 1]
test_top_k = predict_top_k(test_scores, daily_capacity)

print("Test alerts:", int(test_top_k.sum()))
print("Test precision@K:",
      precision_score(y_test, test_top_k, zero_division=0))
print("Test recall@K:",
      recall_score(y_test, test_top_k, zero_division=0))
print("Test average precision:",
      average_precision_score(y_test, test_scores))
```

### 14.1. Top-K phải áp dụng theo kỳ

Đoạn code giả định mỗi mảng score là một kỳ vận hành. Nếu test có nhiều ngày, phải áp dụng hàm theo từng ngày rồi ghép kết quả. Không chọn 120 mẫu trên toàn bộ test nhiều tuần nếu quota thực tế là 120 mẫu/ngày.

Top-K bảo đảm số lượng được chọn, không bảo đảm precision hoặc recall. Nếu prevalence giảm hoặc ranking kém, precision@K có thể giảm dù số cảnh báo vẫn đúng quota.


## 15. Độ bất định của precision, recall và workload

Precision, recall và số cảnh báo là ước lượng từ một khoảng thời gian hoặc một tập mẫu hữu hạn. Với lớp hiếm, số positive có thể ít nên metric biến động mạnh.

### 15.1. Báo cáo số đếm cùng tỷ lệ

Một báo cáo vận hành nên có:

- Tổng số mẫu đầu vào;
- Số positive thật;
- TP, FP, FN và TN;
- Precision và recall;
- Số cảnh báo mỗi kỳ;
- Thời gian xử lý và backlog;
- Khoảng bất định của metric chính.

Precision 50% trên 10 cảnh báo không có cùng độ tin cậy với precision 50% trên 10.000 cảnh báo. Recall 80% trên 5 positive cũng cần được diễn giải thận trọng.

### 15.2. Khoảng tin cậy cho precision và recall

Precision là tỷ lệ TP trong số dự đoán positive; recall là tỷ lệ TP trong số positive thật. Có thể dùng Wilson interval cho từng tỷ lệ nhị thức khi các trường hợp độc lập.

Với precision:

\[
\hat p=\frac{TP}{TP+FP},\qquad n=TP+FP.
\]

Với recall:

\[
\hat r=\frac{TP}{TP+FN},\qquad n=TP+FN.
\]

Nếu dữ liệu có nhiều giao dịch từ cùng khách hàng hoặc nhiều ngày phụ thuộc, bootstrap nên lấy mẫu theo đơn vị độc lập như khách hàng hoặc ngày, thay vì coi mọi hàng là độc lập.

### 15.3. Bất định của workload

Với threshold cố định, số cảnh báo/ngày thay đổi theo volume và score distribution. Nên báo trung bình, median, P90/P95 và tỷ lệ ngày vượt capacity.

Với top-K, số cảnh báo bị giới hạn bởi K trong từng batch, nhưng precision@K và recall@K vẫn dao động theo prevalence và chất lượng ranking.

### 15.4. Bootstrap theo ngày hoặc kỳ vận hành

Nếu mục tiêu là dự báo tải hàng ngày, lấy mẫu lại các ngày/ca để ước lượng phân phối alerts/day và backlog. Nếu mục tiêu là tổng quát hóa tới khách hàng mới, bootstrap theo customer ID. Đơn vị bootstrap phải phù hợp với đơn vị phụ thuộc và quyết định vận hành.

### 15.5. Không chỉ nhìn khoảng tin cậy của metric

Ngay cả khi precision có khoảng tin cậy hẹp, thời gian xử lý trung bình hoặc arrival rate có thể biến động. Cần xem bất định của cả metric và capacity. Nếu đội chỉ đủ khả năng xử lý 150 case nhưng P95 alerts là 230, chính sách có nguy cơ vi phạm SLA trong các kỳ cao điểm.

## 16. Phân tích workload theo phân khúc và ưu tiên

Một tổng quota có thể che giấu việc một nhóm chuyên trách bị quá tải. Cần đánh giá số cảnh báo và hiệu quả theo slice có ý nghĩa nghiệp vụ.

### 16.1. Workload theo nhóm

Có thể phân tích theo:

- Loại cảnh báo;
- Khu vực hoặc kênh;
- Nhóm khách hàng;
- Mức rủi ro;
- Thời gian hoặc ca;
- Đơn vị chuyên viên xử lý.

Với mỗi nhóm, báo support, precision, recall, số alerts, thời gian xử lý và tỷ lệ SLA. Một nhóm có precision thấp có thể tạo nhiều việc hơn dù số cảnh báo nhỏ.

### 16.2. Quota theo mức rủi ro

Có thể phân bổ capacity thành nhiều hàng đợi:

- Nhóm rủi ro cao: quota ưu tiên và SLA ngắn;
- Nhóm rủi ro vừa: quota theo năng lực còn lại;
- Nhóm rủi ro thấp: lấy mẫu audit hoặc theo dõi tự động.

Cần kiểm tra recall toàn hệ thống và recall của từng nhóm. Quota ưu tiên có thể khiến positive ở nhóm thấp bị bỏ sót nhiều hơn; đây là một đánh đổi phải được công khai.

### 16.3. Gộp cảnh báo trùng lặp

Nếu nhiều giao dịch cùng liên quan một khách hàng hoặc một sự kiện, có thể gộp thành một case để giảm workload. Tuy nhiên, việc gộp có thể che giấu nhiều hành vi riêng biệt.

Đánh giá phải dùng cùng đơn vị mà đội xử lý thực sự nhận. Nếu metric mô hình tính theo giao dịch nhưng capacity tính theo case, cần có bước mapping rõ giữa giao dịch và case.

### 16.4. Phân tích thời gian xử lý theo loại case

Không phải mỗi cảnh báo tốn cùng số phút. Có thể dùng:

\[
TotalReviewMinutes=
\sum_{j=1}^{M}t_j,
\]

trong đó \(t_j\) là thời gian xử lý case thứ \(j\). So sánh tổng phút cần thiết với tổng phút lao động khả dụng sẽ phản ánh tải chính xác hơn số lượng cảnh báo.

Nếu thời gian xử lý thay đổi theo độ khó, cần ước lượng bằng dữ liệu lịch sử và kiểm tra drift sau khi triển khai.

## 17. Giám sát precision-recall và capacity sau triển khai

Metric offline chỉ là dự báo. Sau triển khai, cần theo dõi cả chất lượng dự đoán lẫn hệ quả vận hành.

### 17.1. Theo dõi score và volume trước khi nhãn về

Khi nhãn positive đến trễ, có thể theo dõi tạm thời:

- Số mẫu đầu vào;
- Số cảnh báo;
- Phân phối score;
- Tỷ lệ vượt threshold;
- Số mẫu top-K;
- Workload dự kiến;
- Backlog và thời gian chờ.

Các chỉ số này giúp phát hiện tải bất thường nhưng không thay thế precision/recall đã xác nhận bằng nhãn thật.

### 17.2. Theo dõi khi nhãn đã trưởng thành

Khi ground truth sẵn sàng, tính precision, recall, PR-AUC, confusion matrix theo cohort thời gian. Ghi rõ label maturity window để tránh so sánh kỳ mới chưa đủ thời gian xác nhận với kỳ cũ đã đầy đủ nhãn.

### 17.3. Cảnh báo quá tải

Có thể tạo cảnh báo khi:

- Alerts/day vượt ngưỡng;
- P90/P95 workload vượt capacity;
- Backlog tăng liên tiếp;
- SLA bị vi phạm;
- Precision giảm làm FP tăng;
- Thời gian xử lý trung bình tăng;
- Một queue hoặc nhóm chuyên trách quá tải.

Ngưỡng cảnh báo nên dựa trên năng lực thực tế và mức độ rủi ro, không chỉ dựa trên một metric mô hình.

### 17.4. Drift và thay đổi prevalence

Nếu prevalence giảm, precision có thể giảm và số false positive trên mỗi TP tăng. Nếu volume tăng, số cảnh báo có thể vượt capacity dù tỷ lệ alerts không đổi.

Cần phân biệt:
- Volume drift: số mẫu đầu vào thay đổi;
- Prevalence/label shift: tỷ lệ positive thay đổi;
- Score drift: phân phối score thay đổi;
- Concept drift: quan hệ giữa feature và nhãn thay đổi;
- Operational drift: nhân lực, thời gian xử lý hoặc SLA thay đổi.

Mỗi loại drift có cách xử lý khác nhau. Không phải cứ workload tăng là cần retrain; có thể do volume tăng hoặc năng lực giảm.

### 17.5. Quy trình cập nhật threshold

Nếu cần đổi threshold do prevalence, capacity hoặc chính sách thay đổi:

1. Thu thập dữ liệu có nhãn đủ trưởng thành;
2. Cập nhật validation/development window;
3. Tính lại PR curve và workload;
4. Đánh giá threshold/top-K ứng viên;
5. Kiểm tra guardrail, slice và SLA;
6. Khóa chính sách mới;
7. Xác nhận trên holdout độc lập hoặc cohort tương lai;
8. Theo dõi sau khi áp dụng.

Không điều chỉnh threshold trực tiếp trên test lockbox rồi tiếp tục báo cáo test score cũ như đánh giá độc lập.


## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ tối đa hóa recall | Số cảnh báo có thể vượt năng lực | Đặt capacity constraint hoặc quota |
| Chỉ tối đa hóa precision | Bỏ sót nhiều positive | Theo dõi recall và chi phí FN |
| Chọn threshold theo F1 mà không tính workload | Điểm F1 tốt nhưng không thể xử lý | Quy đổi alerts/day và thời gian xử lý |
| Dùng top-K trên toàn bộ test nhiều ngày | Quota không phản ánh capacity theo ngày | Xếp hạng theo từng kỳ vận hành |
| Cho rằng top-K bảo đảm chất lượng | Số lượng cố định nhưng precision có thể thấp | Theo dõi Precision@K, Recall@K và prevalence |
| Dùng threshold cố định khi volume biến động mạnh | Có ngày vượt tải | Theo dõi alerts/day và P90/P95 |
| Chỉ dùng capacity trung bình | Bỏ qua giờ cao điểm và backlog | Đánh giá phân phối tải theo kỳ |
| Bỏ qua thời gian xử lý khác nhau giữa case | Ước lượng sai năng lực | Tính workload theo phút/case hoặc nhóm |
| Dùng precision trên test cân bằng để dự báo vận hành | Precision bị sai do prevalence | Dùng test đại diện hoặc sampling weights |
| Chọn threshold trên test | Test bị dùng để điều chỉnh | Chọn trên validation/OOF |
| Xem AP là số cảnh báo/ngày | Nhầm metric xếp hạng với workload | Báo thêm threshold/top-K và số đếm |
| Xem score như xác suất đã calibration | Tính chi phí và rủi ro sai | Kiểm tra calibration độc lập |
| Bỏ qua backlog và SLA | Hệ thống tạo cảnh báo nhưng xử lý quá muộn | Theo dõi throughput, backlog và aging |
| Gộp giao dịch thành case nhưng capacity tính theo giao dịch | Sai đơn vị workload | Đồng bộ đơn vị đánh giá và xử lý |
| Chỉ báo metric trung bình | Che giấu kỳ cao điểm | Báo median, P90/P95 và tỷ lệ vượt capacity |
| Thay đổi threshold khi prevalence đổi nhưng không xác nhận | Chính sách mới chưa được đánh giá | Validation mới và holdout độc lập |

## 19. Quy trình chọn chính sách dự đoán có thể vận hành

Có thể áp dụng quy trình sau:

1. **Xác định đơn vị quyết định:** giao dịch, khách hàng, hồ sơ hay case.
2. **Xác định kỳ xử lý:** giờ, ca, ngày hoặc tuần.
3. **Đo prevalence và volume:** dùng dữ liệu đại diện, nhãn đã trưởng thành.
4. **Xác định capacity:** số người, thời gian hữu ích, thời gian xử lý, SLA và buffer.
5. **Huấn luyện mô hình:** chỉ dùng train; pipeline và preprocessing được fit trong fold.
6. **Tạo PR curve:** trên validation hoặc out-of-fold scores.
7. **Tính workload:** số alerts, TP, FP, FN và thời gian xử lý cho mỗi operating point.
8. **Chọn chính sách:** threshold, top-K hoặc kết hợp, với metric chính và guardrail.
9. **Kiểm tra độ ổn định:** theo ngày, nhóm, prevalence và nhiều split.
10. **Khóa chính sách:** model version, threshold/K, tie-break, capacity và SLA.
11. **Đánh giá test độc lập:** giữ prevalence mục tiêu, không điều chỉnh sau khi xem kết quả.
12. **Theo dõi vận hành:** alerts, backlog, precision/recall khi nhãn về và tỷ lệ vi phạm SLA.

### 19.1. Câu hỏi trước khi phê duyệt

- Số cảnh báo dự kiến mỗi kỳ là bao nhiêu?
- P90/P95 có vượt capacity không?
- Precision tối thiểu có đạt không?
- Recall còn lại có chấp nhận được không?
- Nhóm rủi ro cao có được ưu tiên hợp lý không?
- Nếu volume tăng gấp đôi, queue xử lý thế nào?
- Nếu prevalence giảm một nửa, precision có thể thay đổi ra sao?
- Có quy trình fallback khi hệ thống quá tải không?
- Ai có quyền thay đổi threshold hoặc quota?
- Khi nào cần đánh giá lại chính sách?

### 19.2. Fallback khi quá tải

Có thể định nghĩa trước các hành động an toàn khi alerts vượt capacity:

- Ưu tiên case có score/rủi ro cao nhất theo quy tắc đã duyệt;
- Tăng ca hoặc chuyển case sang đội hỗ trợ đủ chuyên môn;
- Chuyển một số case sang quy trình kiểm tra thứ cấp;
- Tạm dừng các hành động tự động có tác động lớn;
- Ghi nhận phần backlog chưa xử lý và theo dõi SLA.

Không nên âm thầm loại bỏ cảnh báo vượt quota mà không đo recall bị mất. Fallback phải có log và được đánh giá như một phần của hệ thống.

## 20. Bài tập tự luyện

### Bài 1 – Từ precision-recall đến số cảnh báo

Một hệ thống nhận 12.000 giao dịch mỗi ngày. Prevalence gian lận là 0.5%. Một threshold đạt recall 75% và precision 30%.

1. Có bao nhiêu giao dịch gian lận thật kỳ vọng mỗi ngày?
2. Tính TP và FN.
3. Tính tổng số cảnh báo.
4. Tính FP.
5. Nếu đội chỉ xử lý được 100 cảnh báo/ngày, threshold này có phù hợp không?

### Bài 2 – Tính năng lực đội xử lý

Một nhóm có 4 chuyên viên. Mỗi người có 5.5 giờ hữu ích mỗi ngày; 70% thời gian đó dành cho xử lý cảnh báo. Thời gian xử lý trung bình là 10 phút/case.

1. Tính tổng số phút có thể dành cho cảnh báo.
2. Ước lượng capacity mỗi ngày.
3. Nếu mô hình tạo 110 cảnh báo/ngày, backlog tăng khoảng bao nhiêu case/ngày khi không có tồn đầu kỳ?
4. Nêu hai lý do khiến capacity thực tế có thể thấp hơn phép tính.

### Bài 3 – Precision@K và Recall@K

Một ngày có 8.000 giao dịch, trong đó 120 giao dịch gian lận. Đội điều tra có quota 80 giao dịch/ngày. Top-80 chứa 24 giao dịch gian lận.

1. Tính Precision@80.
2. Tính Recall@80.
3. Có bao nhiêu cảnh báo giả trong top-80?
4. Nếu prevalence giảm nhưng chất lượng ranking giữ nguyên theo TPR/FPR, precision có thể thay đổi như thế nào?
5. Vì sao top-K không bảo đảm precision?

### Bài 4 – Chọn threshold

Một bảng validation cho thấy:

| Threshold | Precision | Recall | Alerts/ngày |
|---:|---:|---:|---:|
| 0.25 | 0.22 | 0.88 | 420 |
| 0.40 | 0.31 | 0.76 | 260 |
| 0.55 | 0.42 | 0.65 | 170 |
| 0.70 | 0.58 | 0.48 | 95 |

Capacity là 120 cảnh báo/ngày và precision tối thiểu là 50%.

1. Threshold nào thỏa cả hai ràng buộc?
2. Vì sao không chọn threshold 0.55 dù recall cao hơn?
3. Nếu muốn recall cao hơn mà không vượt capacity, có thể thử thay đổi gì?
4. Quy trình xác nhận cuối cùng cần dùng tập nào?

### Bài 5 – Thiết kế chính sách vận hành

Một hệ thống cảnh báo rủi ro tạo cảnh báo theo giờ. Có ngày volume tăng gấp ba do chiến dịch, trong khi đội chuyên viên chỉ có capacity cố định theo ca.

1. Vì sao threshold cố định có thể gây quá tải?
2. Top-K theo giờ hoặc theo ca giải quyết được phần nào?
3. Những rủi ro nào vẫn còn với top-K?
4. Đề xuất chính sách kết hợp threshold, quota và ưu tiên.
5. Nêu các metric và chỉ số vận hành cần theo dõi sau triển khai.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Số gian lận kỳ vọng là \(12.000\times0.005=60\). TP là \(60\times0.75=45\); FN là \(60-45=15\). Tổng cảnh báo là \(45/0.30=150\); FP là \(150-45=105\). Capacity 100 nên threshold không phù hợp nếu quota là giới hạn cứng; cần chọn operating point khác hoặc tăng năng lực.

**Bài 2.** Tổng phút hữu ích là \(4\times5.5\times60=1.320\). Thời gian dành cho cảnh báo là \(1.320\times0.70=924\) phút. Capacity là \(924/10=92.4\), khoảng 92 case/ngày. Với 110 cảnh báo, backlog tăng khoảng 18 case/ngày nếu xử lý đủ capacity và không có tồn đầu kỳ. Capacity thực tế có thể thấp hơn do thời gian xử lý phân phối lệch, họp/đào tạo phát sinh, case phức tạp hoặc yêu cầu SLA ưu tiên.

**Bài 3.** Precision@80 là \(24/80=0.30\). Recall@80 là \(24/120=0.20\). FP trong top-80 là \(80-24=56\). Khi prevalence giảm, precision thường giảm nếu TPR/FPR giữ nguyên. Top-K chỉ giới hạn số lượng và xếp hạng theo score; nó không bảo đảm top-K chứa tỷ lệ positive cao.

**Bài 4.** Threshold 0.70 thỏa capacity 120 và precision tối thiểu 50%. Threshold 0.55 có 170 alerts, vượt capacity dù recall cao hơn. Có thể cải thiện ranking, bổ sung dữ liệu/feature, giảm false positive hoặc thiết kế thêm queue chuyên biệt; mọi thay đổi phải được đánh giá trên validation. Sau khi khóa mô hình và threshold, dùng test độc lập để đánh giá cuối.

**Bài 5.** Threshold cố định có thể tạo cảnh báo tỷ lệ với volume và vượt capacity trong ngày cao điểm. Top-K theo giờ/ca giữ số lượng trong quota của kỳ nhưng precision/recall vẫn phụ thuộc ranking và prevalence; top-K có thể lấp đầy hàng đợi bằng case kém nếu không có score guardrail. Một chính sách kết hợp có thể yêu cầu score vượt ngưỡng tối thiểu, sau đó xếp hạng top-K trong từng ca, có quota ưu tiên rủi ro cao và quy tắc fallback khi quá tải. Theo dõi PR-AUC, precision/recall, Precision@K/Recall@K, alerts/period, P90/P95 workload, backlog, aging, SLA, prevalence, score drift và thời gian xử lý.

</details>

## 21. Mẫu đặc tả đánh giá precision-recall và năng lực xử lý

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Lớp cần phát hiện, hành động sau dự đoán và chi phí FN/FP |
| Đơn vị mẫu | Giao dịch, khách hàng, hồ sơ hoặc case |
| Kỳ vận hành | Giờ, ca, ngày hoặc tuần |
| Volume | Số mẫu đầu vào trung bình và P90/P95 |
| Prevalence | Tỷ lệ positive theo thời gian và phân khúc |
| Model | Phiên bản, feature, score và calibration |
| Metric | Precision, recall, PR-AUC/AP, F1/F-beta |
| Operating point | Threshold hoặc top-K và quy tắc tie-break |
| Capacity | Số người, phút hữu ích, handling time và buffer |
| Workload | Alerts, TP, FP, FN, review minutes và backlog |
| Guardrail | Precision tối thiểu, recall tối thiểu, quota và SLA |
| Validation | Split, prevalence, volume và cách chọn threshold/K |
| Test | Snapshot độc lập, support và cách báo metric |
| Slices | Loại case, khu vực, kênh, thời gian và nhóm xử lý |
| Uncertainty | CI cho metric, bootstrap unit và phân phối alerts/period |
| Monitoring | Drift, prevalence, workload, backlog và label maturity |
| Fallback | Quy tắc khi vượt capacity hoặc vi phạm SLA |
| Reproducibility | Data/model version, code, seed và policy version |

**Nguyên tắc cốt lõi:** Precision cho biết chất lượng của các cảnh báo; recall cho biết tỷ lệ positive được tìm thấy. Cả hai phải được chuyển thành số TP, FP, FN và số case cần xử lý theo volume, prevalence và kỳ vận hành. Chọn threshold bằng validation dưới ràng buộc capacity/precision hoặc dùng top-K khi quota cố định; sau đó kiểm tra trên test độc lập. Một hệ thống chỉ có giá trị vận hành khi vừa phát hiện đúng những trường hợp quan trọng, vừa giữ workload, backlog và SLA trong giới hạn có thể đáp ứng.
