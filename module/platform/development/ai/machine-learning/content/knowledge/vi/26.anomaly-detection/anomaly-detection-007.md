# Lựa chọn contamination và threshold theo năng lực xử lý cảnh báo

## Mục tiêu học tập

Trong chương **Phát hiện bất thường** của module **AI_MACHINE_LEARNING**, mô hình anomaly detection thường tạo một điểm số cho biết quan sát khác thường đến mức nào. Để đưa mô hình vào vận hành, nhóm cần quyết định bao nhiêu quan sát sẽ được gắn cờ và chuyển cho người kiểm tra. Hai khái niệm quan trọng là **contamination** trong cấu hình một số thuật toán và **threshold** dùng để biến điểm số thành quyết định cảnh báo.

Sau bài học, bạn có thể:

1. Phân biệt contamination của thuật toán với tỷ lệ bất thường thật và ngưỡng cảnh báo vận hành.
2. Hiểu chiều điểm số của các thuật toán anomaly detection và chuẩn hóa quy ước «điểm càng cao càng bất thường».
3. Chọn threshold theo số cảnh báo tối đa, tỷ lệ cảnh báo hoặc thời gian xử lý.
4. Chọn threshold bằng nhãn validation theo precision, recall, chi phí lỗi và năng lực xử lý.
5. Đánh giá precision@K, recall@K, số cảnh báo, false alerts và backlog.
6. Giữ test độc lập khi chọn contamination, threshold và chính sách ưu tiên.
7. Báo cáo độ bất định bằng bootstrap và nhận diện giới hạn khi không có nhãn.
8. Theo dõi thay đổi phân phối điểm số và điều chỉnh chính sách cảnh báo có kiểm soát.
9. Triển khai quy trình chọn ngưỡng bằng scikit-learn.

**Ý tưởng cốt lõi:** Contamination là tham số liên quan đến cách một số estimator đặt ranh giới inlier/outlier. Threshold là quyết định vận hành dựa trên điểm số và năng lực xử lý. Một ngưỡng tốt phải cân bằng khả năng phát hiện, số cảnh báo, chi phí bỏ sót và nguồn lực kiểm tra; nó không thể được chọn chỉ bằng cách đoán tỷ lệ bất thường.

## 1. Từ điểm bất thường đến cảnh báo có thể xử lý

### 1.1. Mô hình thường tạo score, không tự biết năng lực vận hành

Một bộ phát hiện bất thường có thể trả về điểm số cho mỗi giao dịch, yêu cầu truy cập, thiết bị hoặc sự kiện. Điểm số biểu diễn mức khác biệt theo tiêu chí của thuật toán.

Ví dụ, hệ thống giám sát giao dịch có thể tạo 50.000 sự kiện mỗi ngày. Nhóm vận hành chỉ có thể xem xét thủ công 300 sự kiện. Nếu gắn cờ 5.000 sự kiện, mô hình có thể tìm được nhiều bất thường nhưng quy trình xử lý sẽ quá tải.

Do đó, cần tách ba bước:

1. **Scoring:** tính điểm bất thường cho từng quan sát.
2. **Thresholding/ranking:** quyết định quan sát nào cần gắn cờ hoặc được ưu tiên.
3. **Review and response:** phân bổ cảnh báo cho nhân viên, xác minh và xử lý.

Chất lượng của bước scoring quan trọng, nhưng chính sách threshold/ranking quyết định lượng công việc đi vào hàng đợi.

### 1.2. Điểm bất thường không phải xác suất

Một anomaly score thường không có ý nghĩa xác suất như «điểm 0,9 nghĩa là 90% khả năng gian lận». Điểm số có thể phụ thuộc thuật toán, scale, dữ liệu huấn luyện và phiên bản mô hình.

Hai mô hình có thể trả điểm số ở hai thang hoàn toàn khác nhau. Không so sánh trực tiếp score 0,8 của mô hình này với score 0,8 của mô hình khác nếu chưa có calibration hoặc quy ước chung.

Trong bài học này, ta chuẩn hóa cách diễn giải:

> **Anomaly score càng cao thì quan sát càng đáng nghi và càng được ưu tiên kiểm tra.**

Nếu estimator trả score càng thấp càng bất thường, ta đổi dấu hoặc biến đổi thứ tự để có quy ước này.

### 1.3. Cảnh báo là một quyết định có chi phí

Một cảnh báo có thể dẫn đến thời gian kiểm tra, khóa tài khoản tạm thời, gọi khách hàng, điều tra hoặc chuyển cấp. Cảnh báo sai có chi phí; bỏ sót bất thường cũng có chi phí.

Hai loại lỗi:

- **False positive (FP):** quan sát bình thường nhưng bị gắn cờ.
- **False negative (FN):** quan sát bất thường nhưng không được gắn cờ.

Nếu cảnh báo tốn 5 phút kiểm tra và bỏ sót một sự cố gây thiệt hại lớn, không thể chọn threshold chỉ theo accuracy. Cần biết năng lực xử lý và chi phí tương đối của từng loại lỗi.

## 2. Contamination là gì?

### 2.1. Ý nghĩa trong anomaly detection

Trong một số thuật toán, contamination là tham số cho biết tỷ lệ outlier dự kiến hoặc tỷ lệ dùng để xác định ranh giới phân loại outlier trong tập dữ liệu fit.

Ví dụ, với Isolation Forest trong scikit-learn:

- **contamination="auto"** dùng quy tắc ngưỡng mặc định của estimator.
- Một giá trị số như **contamination=0.02** yêu cầu estimator đặt ngưỡng sao cho khoảng 2% quan sát train được gắn cờ theo quy tắc của estimator.

Cách diễn giải cụ thể phụ thuộc thuật toán và thư viện. Với Isolation Forest, contamination chủ yếu ảnh hưởng offset/ngưỡng dùng để phân loại inlier và outlier; nó không làm cho score trở thành xác suất bất thường đã calibration.

### 2.2. Contamination không phải tỷ lệ bất thường thật đã biết

Giả sử đặt contamination=0.02. Điều đó **không chứng minh** 2% dữ liệu thật là bất thường. Nó chỉ là cấu hình ngưỡng của estimator theo giả định/heuristic đã chọn.

Tỷ lệ bất thường thật có thể là 0,1%, 1%, 5% hoặc thay đổi theo ngày, mùa vụ và loại sự kiện. Nếu không có nhãn đáng tin cậy, ta thường không biết chính xác tỷ lệ đó.

Nếu đặt contamination quá cao:

- Nhiều quan sát bình thường có thể bị gắn cờ.
- Hàng đợi cảnh báo tăng.
- Nhân viên mất thời gian vào các trường hợp ít rủi ro.

Nếu đặt quá thấp:

- Nhiều bất thường có thể không được gắn cờ.
- Recall có thể giảm.
- Sự cố quan trọng có thể bị bỏ sót.

Tuy nhiên, tác động cụ thể còn phụ thuộc cách estimator xác định score và phân phối dữ liệu.

### 2.3. Contamination khác threshold vận hành

| Khái niệm | Vai trò | Câu hỏi trả lời |
| --- | --- | --- |
| Contamination | Tham số của một số estimator để xác định ngưỡng inlier/outlier | Mô hình dùng giả định tỷ lệ outlier nào khi đặt ranh giới mặc định? |
| Anomaly score | Điểm số do estimator tạo ra | Quan sát nào khác thường hơn theo mô hình? |
| Threshold | Ngưỡng biến score thành cảnh báo | Điểm nào được chuyển vào hàng đợi? |
| Capacity | Giới hạn nhân lực/hệ thống | Mỗi giờ/ngày có thể xử lý bao nhiêu cảnh báo? |
| Policy | Quy tắc chọn và ưu tiên cảnh báo | Cảnh báo nào được xử lý trước, theo chi phí và rủi ro nào? |

Có thể fit Isolation Forest với contamination="auto" rồi áp dụng một threshold riêng dựa trên validation hoặc năng lực xử lý. Không bắt buộc phải dùng nhãn do predict() trả về làm chính sách cuối cùng.

### 2.4. Không phải thuật toán nào cũng có contamination

Các estimator có tham số khác nhau:

- **IsolationForest** có contamination.
- **LocalOutlierFactor** có contamination.
- **EllipticEnvelope** có contamination.
- **OneClassSVM** dùng nu, không có tham số contamination. nu có vai trò ràng buộc liên quan đến tỷ lệ lỗi huấn luyện và số support vectors trong bài toán, không nên đồng nhất nó với tỷ lệ bất thường thật hoặc số cảnh báo vận hành.

Không nên chuyển cùng một giá trị contamination sang mọi thuật toán rồi cho rằng chúng có cùng ý nghĩa hoặc tạo cùng số cảnh báo.

## 3. Hiểu chiều score trước khi chọn threshold

### 3.1. Quy ước score cao là bất thường

Để so sánh và viết chính sách nhất quán, có thể tạo:

\[
s_{\mathrm{anom}}(x)
\]

sao cho score càng cao thì quan sát càng bất thường.

Sau đó, quyết định đơn giản là:

\[
\text{Alert}(x)=
\begin{cases}
1 & \text{nếu }s_{\mathrm{anom}}(x)\ge t,\\
0 & \text{nếu }s_{\mathrm{anom}}(x)<t.
\end{cases}
\]

$t$ là threshold vận hành. Tăng $t$ thường giảm số cảnh báo và tăng độ chọn lọc; giảm $t$ thường tăng số cảnh báo và có thể tăng recall.

### 3.2. Isolation Forest

Trong scikit-learn:

- score_samples(X) trả score thấp hơn cho các mẫu bất thường hơn.
- decision_function(X) dịch score theo offset; giá trị âm được xem là outlier theo ngưỡng nội bộ.
- predict(X) trả -1 cho outlier và 1 cho inlier.

Để dùng quy ước score cao là bất thường:

\[
s_{\mathrm{anom}}(x)=-\operatorname{decision\_function}(x).
\]

Hoặc dùng dấu âm của score_samples. Nếu đổi cách biểu diễn score, cần giữ nguyên quy ước đó trong mọi bước chọn và đánh giá threshold.

### 3.3. Local Outlier Factor

LOF so sánh mật độ cục bộ của một điểm với mật độ các láng giềng. Trong scikit-learn:

- negative_outlier_factor_ càng thấp thường biểu thị điểm càng bất thường trong tập fit.
- Khi dùng novelty=True, decision_function của dữ liệu mới có chiều cao hơn cho inlier và thấp hơn cho outlier.
- Có thể dùng dấu âm của decision_function để tạo anomaly score cao là bất thường.

Lưu ý: LOF mặc định dùng để phát hiện outlier trong chính tập fit; muốn chấm điểm dữ liệu mới cần cấu hình novelty detection và tuân theo giới hạn API của estimator.

### 3.4. One-Class SVM

One-Class SVM học vùng chứa phần lớn dữ liệu huấn luyện. Trong scikit-learn:

- decision_function dương thường là inlier, âm là outlier.
- Có thể dùng -decision_function làm anomaly score theo quy ước score cao là bất thường.
- nu ảnh hưởng biên và số điểm vi phạm theo cách đặc thù của thuật toán.

### 3.5. Không so sánh score thô giữa các estimator

Isolation Forest, LOF và One-Class SVM có thể dùng thang điểm khác nhau. Nếu kết hợp hoặc so sánh nhiều mô hình:

- Dùng thứ hạng (rank) nếu mục tiêu là ưu tiên.
- Calibration score trên validation có nhãn nếu cần xác suất.
- Không lấy trung bình score thô nếu chưa đưa về thang đo tương thích.
- Ghi rõ chiều score và phiên bản estimator.

## 4. Năng lực xử lý cảnh báo là một ràng buộc của bài toán

### 4.1. Capacity theo số lượng

Giả sử nhóm điều tra có thể xem tối đa 200 cảnh báo mỗi ngày. Nếu mỗi cảnh báo có thời gian xử lý tương tự, ta có thể đặt:

\[
K=200
\]

và chọn top 200 score cao nhất trong ngày.

Chính sách này trực tiếp đảm bảo số cảnh báo không vượt K, miễn là không thêm cảnh báo ngoài danh sách top K.

### 4.2. Capacity theo thời gian xử lý

Thực tế, mỗi cảnh báo có thể mất thời gian khác nhau. Ví dụ:

- Giao dịch đơn giản: 2 phút.
- Tài khoản cần đối chiếu: 10 phút.
- Sự cố cần điều tra: 45 phút.

Khi đó, giới hạn thật có thể là 20 giờ công mỗi ngày thay vì một số lượng cố định.

Nếu thời gian xử lý dự kiến của cảnh báo i là h_i và tổng thời gian sẵn có là H, chính sách cần thỏa:

\[
\sum_i a_i h_i\le H,
\]

trong đó $a_i=1$ nếu chọn cảnh báo.

Nếu lợi ích kỳ vọng của việc kiểm tra cảnh báo i là b_i, có thể ưu tiên theo lợi ích trên mỗi đơn vị thời gian b_i/h_i hoặc giải bài toán phân bổ nguồn lực có ràng buộc. Chọn top K theo anomaly score đơn thuần có thể không tối ưu khi thời gian xử lý khác nhau.

### 4.3. Capacity có thể thay đổi

Năng lực xử lý có thể khác nhau theo ca, ngày nghỉ, số nhân viên, sự cố lớn hoặc backlog từ ngày trước.

Cần định nghĩa rõ:

- Capacity theo giờ, ngày hay tuần.
- Cảnh báo chưa xử lý có được cộng dồn không.
- Có mức ưu tiên riêng cho sự cố nghiêm trọng không.
- Có giới hạn tối đa cho từng nhóm hoặc nguồn dữ liệu không.
- Cảnh báo nào cần phản ứng ngay bất kể queue đã đầy.

Không nên để một threshold tự động loại bỏ các sự kiện khẩn cấp nếu hệ thống có quy tắc an toàn riêng.

## 5. Chọn threshold khi có nhãn validation

### 5.1. Vì sao cần validation có nhãn?

Nếu có nhãn xác minh bình thường/bất thường, có thể đo precision và recall tại nhiều threshold.

- Precision: trong các cảnh báo, tỷ lệ thực sự bất thường.
- Recall: trong các bất thường thật, tỷ lệ được cảnh báo.

Với anomaly detection, lớp bất thường thường hiếm. Accuracy có thể rất cao ngay cả khi mô hình bỏ sót gần hết bất thường. Precision-recall curve thường hữu ích hơn ROC curve khi lớp dương rất hiếm.

Nhãn validation phải độc lập với quá trình fit mô hình và đại diện đủ tốt cho giai đoạn vận hành.

### 5.2. Chọn threshold theo giới hạn số cảnh báo

Giả sử validation có 10.000 sự kiện, nhưng nhóm chỉ có thể kiểm tra tối đa 300 sự kiện trong một giai đoạn tương đương.

Có thể tìm threshold thấp nhất vẫn giữ số cảnh báo không vượt 300, sau đó xem recall và precision tại ngưỡng đó.

Nếu mục tiêu ưu tiên phát hiện, ta có thể chọn threshold đạt recall cao nhất trong số các ngưỡng đáp ứng capacity. Nếu cần giảm cảnh báo sai, có thể đặt thêm điều kiện precision tối thiểu.

### 5.3. Chọn theo precision tối thiểu

Ví dụ, nhóm vận hành yêu cầu ít nhất 40% cảnh báo phải là bất thường đã xác minh. Khi đó, chọn threshold thỏa:

\[
Precision(t)\ge0{,}40
\]

và trong các threshold thỏa điều kiện, chọn threshold có recall cao nhất hoặc utility cao nhất, miễn là số cảnh báo vẫn trong capacity.

Precision tối thiểu phải xuất phát từ khả năng xử lý và chi phí, không chọn tùy ý sau khi xem test.

### 5.4. Chọn theo chi phí lỗi

Nếu biết chi phí:

- $C_{FP}$: chi phí của một cảnh báo sai.
- $C_{FN}$: chi phí của một bất thường bị bỏ sót.

Có thể ước lượng tổng chi phí trên validation:

\[
Cost(t)=C_{FP}\cdot FP(t)+C_{FN}\cdot FN(t).
\]

Chọn threshold giảm chi phí kỳ vọng nhưng vẫn thỏa capacity.

Nếu score đã được calibration thành xác suất bất thường $p=P(A=1\mid x)$ và chỉ có hai hành động cảnh báo/không cảnh báo, quy tắc Bayes đơn giản là cảnh báo khi:

\[
p>\frac{C_{FP}}{C_{FP}+C_{FN}}.
\]

Công thức này giả định chi phí cố định và không có chi phí/giá trị bổ sung của hành động xử lý. Với score chưa calibration, không thể áp trực tiếp công thức xác suất này.

### 5.5. Không tối ưu một metric tách rời

Chọn threshold theo F1 có thể hữu ích khi muốn cân bằng precision và recall, nhưng F1 không mô tả trực tiếp số cảnh báo mỗi ngày, thời gian xử lý, mức độ nghiêm trọng của từng sự kiện, chi phí bỏ sót, backlog và thời gian phản hồi.

Nên xem threshold như một quyết định chính sách có ràng buộc, không chỉ là giá trị tối ưu của một metric.

## 6. Chọn top-K khi capacity cố định

### 6.1. Quy tắc xếp hạng

Nếu nhóm có thể xử lý đúng K cảnh báo trong mỗi batch, chính sách top-K là:

1. Tính anomaly score cho toàn bộ batch.
2. Sắp xếp score giảm dần.
3. Chọn K quan sát đầu.
4. Chuyển chúng vào hàng đợi.
5. Xử lý các trường hợp còn lại theo chính sách khác hoặc không cảnh báo.

Ngưỡng score tương ứng là score của phần tử thứ K. Vì threshold phụ thuộc batch, nó có thể thay đổi mỗi ngày.

### 6.2. Top-K và fixed threshold khác nhau

| Chính sách | Cách hoạt động | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Fixed threshold | Cảnh báo mọi điểm có score vượt t | Dễ giải thích, ổn định về quy tắc | Số cảnh báo thay đổi theo phân phối |
| Top-K | Chọn đúng K điểm cao nhất trong batch | Kiểm soát số lượng trực tiếp | Threshold biến động; có thể buộc chọn điểm rủi ro thấp khi ngày yên ắng |
| Quantile threshold | Chọn score trên quantile đã định | Duy trì tỷ lệ cảnh báo gần mục tiêu | Số lượng vẫn thay đổi theo batch size; không đảm bảo capacity tuyệt đối |
| Hybrid | Threshold tối thiểu rồi giới hạn top-K | Không cảnh báo điểm dưới mức rủi ro tối thiểu và vẫn giữ giới hạn | Có thể không dùng hết capacity |

### 6.3. Hybrid threshold + top-K

Một chính sách thực tế thường dùng:

- Chỉ xét những điểm có score lớn hơn threshold tối thiểu t_min.
- Trong số đó, chọn tối đa K điểm score cao nhất.
- Nếu ít hơn K điểm vượt t_min, không cần lấp đầy hàng đợi bằng cảnh báo yếu.

Quy tắc này tránh việc top-K buộc hệ thống phải tạo đủ K cảnh báo trong một ngày không có sự kiện đáng ngờ.

### 6.4. Xử lý điểm bằng nhau

Nếu nhiều quan sát có score đúng bằng threshold top-K, chọn tất cả có thể làm vượt capacity.

Cần có quy tắc tie-break xác định trước, ví dụ ưu tiên mức độ thiệt hại tiềm năng, ưu tiên sự kiện mới hơn nếu phù hợp, dùng một khóa ổn định đã xác định trước hoặc giữ đúng K bằng stable sort và quy tắc thứ tự nhất quán.

Không nên dùng trường thông tin chỉ xuất hiện sau khi điều tra để phá hòa.

## 7. Đánh giá chất lượng tại capacity thực tế

### 7.1. Precision@K

Nếu chọn top K cảnh báo và có nhãn thật, precision@K:

\[
Precision@K=\frac{TP@K}{K}.
\]

Nó cho biết tỷ lệ cảnh báo trong K vị trí đầu thực sự là bất thường.

Ví dụ, top 100 cảnh báo có 35 trường hợp xác minh là bất thường:

\[
Precision@100=35/100=0{,}35.
\]

Nhóm cần kiểm tra xem 35 phát hiện này có tạo giá trị đủ lớn so với 100 lần kiểm tra không.

### 7.2. Recall@K

\[
Recall@K=\frac{TP@K}{N_{\mathrm{anomaly}}},
\]

trong đó $N_{\mathrm{anomaly}}$ là tổng số bất thường thật trong tập đánh giá.

Recall@K cho biết chính sách top K tìm được bao nhiêu phần trăm bất thường. Nó chỉ có ý nghĩa khi tập đánh giá có nhãn đủ tin cậy và có cả các quan sát không được cảnh báo.

### 7.3. Các metric vận hành khác

Nên theo dõi:

- **Alerts per day:** số cảnh báo được tạo.
- **Precision@K:** tỷ lệ cảnh báo đúng trong năng lực xử lý.
- **Recall@K:** tỷ lệ bất thường tìm được trong tập có nhãn.
- **False alerts per day:** số cảnh báo sai mỗi ngày.
- **Missed anomalies:** số bất thường bị bỏ sót.
- **Review time:** thời gian kiểm tra trung bình và tổng thời gian.
- **Backlog:** số cảnh báo chưa xử lý.
- **Time to detection:** thời gian từ sự kiện tới lúc được phát hiện.
- **Severity-weighted yield:** tỷ lệ hoặc giá trị phát hiện có tính đến mức độ nghiêm trọng.

Accuracy tổng thể không nên là metric chính khi bất thường rất hiếm.

### 7.4. PR-AUC và ROC-AUC

PR-AUC hoặc Average Precision tóm tắt precision-recall trên nhiều threshold. Đây là metric hữu ích khi lớp bất thường hiếm, nhưng vẫn không thể thay thế precision@K ở capacity thật.

ROC-AUC đo khả năng xếp hạng dương cao hơn âm qua các threshold. Khi số âm rất lớn, ROC-AUC có thể trông tốt trong khi số false positives ở operating point vẫn quá cao.

Hãy báo cáo metric tổng quát cùng metric tại chính sách vận hành đã chọn.

## 8. Giữ test độc lập khi chọn threshold

### 8.1. Quy trình train, validation, test

Một quy trình hợp lý:

1. **Train:** fit estimator và các bước tiền xử lý.
2. **Validation:** chọn contamination nếu có, chọn mô hình, chọn threshold, K, quantile và quy tắc tie-break.
3. **Test:** đánh giá một lần với mô hình và chính sách đã đóng băng.
4. **Production:** triển khai, giám sát capacity và drift.

Nếu nhãn đến chậm, có thể dùng giai đoạn dữ liệu cũ hơn làm train, giai đoạn kế tiếp làm validation và giai đoạn mới nhất làm test.

### 8.2. Không dùng test để chọn contamination

Nếu thử nhiều giá trị contamination rồi chọn giá trị cho precision@K cao nhất trên test, test đã tham gia chọn mô hình.

Thay vào đó, chọn contamination trên validation hoặc dùng auto làm baseline; giữ nguyên cách tạo score; chọn threshold theo capacity trên validation; đánh giá trên test độc lập.

### 8.3. Split theo thời gian hoặc thực thể

Anomaly detection thường có dữ liệu theo thời gian và thực thể:

- Giao dịch của cùng tài khoản.
- Log của cùng thiết bị.
- Sự kiện từ cùng máy chủ.
- Nhiều phiên của cùng người dùng.

Random split theo hàng có thể làm train và test chứa các bản ghi gần như trùng nguồn, tạo đánh giá lạc quan.

Nếu triển khai dự đoán tương lai, nên dùng time split. Nếu cần tổng quát sang thực thể chưa thấy, cân nhắc group split theo tài khoản/thiết bị.

### 8.4. Nhãn kiểm tra có thể bị thiên lệch

Nếu chỉ điều tra các cảnh báo top-K, ta chỉ biết nhãn của các điểm đã được chọn. Những điểm không cảnh báo vẫn chưa được xác minh.

Điều này tạo verification bias: không thể tính recall hoặc tỷ lệ bất thường toàn bộ quần thể một cách đáng tin chỉ từ các trường hợp được điều tra.

Có thể lấy mẫu ngẫu nhiên một phần điểm không cảnh báo để kiểm tra, ghi lại xác suất lấy mẫu và dùng thiết kế đánh giá phù hợp. Cần có holdout hoặc audit sampling để ước lượng phần bị bỏ sót.

## 9. Khi không có nhãn xác nhận

### 9.1. Top-K vẫn kiểm soát được workload

Nếu chưa có nhãn, vẫn có thể xếp hạng score và chọn top-K theo capacity. Đây là quyết định về phân bổ nguồn lực, không phải bằng chứng rằng các điểm được chọn đều bất thường.

Có thể báo cáo số điểm được đưa vào hàng đợi, phân phối score, số lượng theo loại sự kiện/nhóm, tỷ lệ nhân viên xác nhận sau kiểm tra, thời gian xử lý và backlog.

Không thể báo precision/recall thật nếu chưa có nhãn đáng tin.

### 9.2. Quantile threshold

Một cách đơn giản là dùng quantile của score trên tập calibration không nhãn đại diện:

\[
t=Q_{1-q}(s),
\]

trong đó q là tỷ lệ cảnh báo mong muốn.

Ví dụ, nếu q=0,01, chọn score từ percentile 99 trở lên. Đây là cách giữ tỷ lệ cảnh báo gần 1% khi phân phối mới giống tập calibration.

Quantile không đảm bảo đúng 1% trong tương lai nếu volume hoặc phân phối score thay đổi. Nếu cần giới hạn số lượng chính xác mỗi batch, top-K phù hợp hơn.

### 9.3. Lấy mẫu kiểm tra ngẫu nhiên

Để xây dựng nhãn, nên kiểm tra cả các điểm score rất cao, các điểm ngay dưới threshold, một mẫu ngẫu nhiên từ phần score thấp và các nhóm hoặc thời gian khác nhau.

Nếu chỉ xem top cảnh báo, mô hình sẽ được đánh giá trên vùng nó đã chọn và có thể bỏ qua false negatives. Lấy mẫu ngẫu nhiên ngoài hàng đợi giúp ước lượng tỷ lệ bất thường nền và phát hiện điểm bỏ sót.

### 9.4. Human-in-the-loop

Người kiểm tra có thể gán nhãn:

- Confirmed anomaly.
- Benign/expected behavior.
- Needs more information.
- Duplicate/already investigated.
- Uncertain.

Cần có hướng dẫn gán nhãn nhất quán, cơ chế xử lý bất đồng và thời điểm đóng nhãn. Không nên coi mọi cảnh báo chưa được xác minh là false positive hoặc mọi cảnh báo đã được đóng là bình thường.

## 10. Chọn threshold theo chi phí và mức độ nghiêm trọng

### 10.1. Ma trận chi phí

Một chính sách đơn giản có thể tối thiểu hóa:

\[
ExpectedCost(t)=
C_{FP}\cdot FP(t)+C_{FN}\cdot FN(t).
\]

Nhưng trong nhiều bài toán, chi phí của anomaly khác nhau. Một giao dịch có giá trị lớn hoặc sự cố bảo mật nghiêm trọng có thể cần ưu tiên hơn một sai lệch nhỏ.

Có thể mở rộng:

\[
Utility=
\sum_{i\in Alerts}B_i
-\sum_{i\in Alerts}ReviewCost_i
-\sum_{i\notin Alerts}MissedRisk_i,
\]

trong đó $B_i$ là lợi ích kỳ vọng khi điều tra/xử lý đúng sự kiện, còn $MissedRisk_i$ là thiệt hại kỳ vọng nếu không xử lý.

Các đại lượng này cần được ước lượng hoặc định nghĩa bởi nghiệp vụ; anomaly score đơn thuần không tự cung cấp chi phí.

### 10.2. Ưu tiên theo severity

Có thể dùng nhiều hàng đợi:

- **Critical:** chuyển ngay theo quy tắc khẩn cấp.
- **High:** xử lý trong SLA ngắn.
- **Review:** xếp hạng theo score và capacity còn lại.
- **Monitor:** ghi nhận để phân tích, không tạo cảnh báo thủ công.

Việc phân tầng giúp không để hàng đợi chung làm chậm sự cố nghiêm trọng. Các ngưỡng severity cần được xác định trước và kiểm thử bằng dữ liệu phù hợp.

### 10.3. Threshold theo nhóm

Một số nhóm dữ liệu có score nền khác nhau. Ví dụ, một loại thiết bị có hành vi tự nhiên biến động hơn nhóm khác.

Có thể xem xét threshold theo phân khúc nếu có căn cứ thống kê và nghiệp vụ. Nhưng cần đánh giá tỷ lệ false positive theo nhóm, recall theo nhóm, số cảnh báo theo nhóm, khả năng tiếp cận kiểm tra công bằng và rủi ro che khuất bất thường ở nhóm ít dữ liệu.

Không nên đặt threshold riêng chỉ để làm số cảnh báo mỗi nhóm bằng nhau; điều đó có thể tạo ra mức sai lệch và rủi ro khác nhau.

## 11. Độ bất định của metric tại capacity

### 11.1. Precision@K là một ước lượng

Giả sử top 100 có 30 cảnh báo đúng. Precision@100 là 0,30, nhưng nếu số lượng mẫu nhỏ thì độ bất định có thể lớn.

Có thể dùng khoảng tin cậy nhị thức hoặc bootstrap trên các đơn vị độc lập để báo mức bất định. Nếu có cụm theo tài khoản/thiết bị, bootstrap theo cụm phù hợp hơn bootstrap từng hàng.

### 11.2. Bootstrap giữ chính sách cố định

Để đánh giá precision@K trên test:

1. Đóng băng mô hình và score.
2. Resample các đơn vị test phù hợp.
3. Tính lại top-K theo chính sách đã xác định trong từng replicate.
4. Tính precision@K, recall@K hoặc utility.
5. Lấy percentile bootstrap làm khoảng tin cậy.

Nếu threshold cố định, có thể giữ threshold trong bootstrap và đo biến động số cảnh báo, precision/recall. Nếu policy là top-K theo batch, cần bootstrap đúng đơn vị batch/thời gian để giữ cấu trúc vận hành.

### 11.3. Khoảng tin cậy không sửa được leakage

Bootstrap trên test không làm cho test trở nên độc lập nếu đã dùng test để chọn threshold, contamination hoặc mô hình. Cần tách lại một tập xác nhận mới hoặc thu thập dữ liệu mới nếu test đã bị dùng để điều chỉnh nhiều lần.

### 11.4. So sánh hai chính sách

Nếu so sánh threshold A và top-K B trên cùng test, hãy dùng cùng đơn vị bootstrap cho cả hai. Tính chênh lệch metric theo từng replicate, ví dụ:

\[
\Delta Precision@K=
Precision@K_A-Precision@K_B.
\]

Báo khoảng tin cậy của chênh lệch. Đây là cách so sánh paired, giúp giảm nhiễu do hai chính sách được đánh giá trên các mẫu khác nhau.

## 12. Theo dõi threshold sau triển khai

### 12.1. Score drift

Sau khi triển khai, phân phối score có thể thay đổi vì hành vi người dùng đổi, mùa vụ hoặc chiến dịch mới, kênh dữ liệu thay đổi, có lỗi logging hoặc pipeline, mô hình được cập nhật, hoặc có một sự cố thật làm nhiều điểm cùng bất thường.

Cần theo dõi histogram/quantile score, số cảnh báo, tỷ lệ vượt threshold và phân bố theo nguồn/nhóm.

### 12.2. Alert volume và backlog

Một threshold cố định có thể tạo nhiều cảnh báo hơn khi score distribution dịch chuyển. Theo dõi số cảnh báo mỗi giờ/ngày, số cảnh báo mới và đã đóng, backlog cuối ca, thời gian từ tạo đến xem, tỷ lệ cảnh báo được xác minh và tỷ lệ sự cố nghiêm trọng bị bỏ sót qua audit.

Nếu queue tăng đột ngột, cần xác định nguyên nhân trước khi tăng threshold một cách tự động. Có thể là drift, lỗi dữ liệu hoặc sự cố thật.

### 12.3. Recalibration có kiểm soát

Nếu cần thay threshold:

1. Xác định nguyên nhân thay đổi score hoặc volume.
2. Thu thập nhãn xác minh mới.
3. Đánh giá threshold trên validation/giai đoạn hiệu chỉnh mới.
4. So sánh precision, recall, workload và missed risk.
5. Ghi lại phiên bản threshold, thời điểm áp dụng và người phê duyệt theo quy trình nội bộ.
6. Theo dõi sau thay đổi.

Không cập nhật threshold liên tục dựa trên chính lượng cảnh báo vừa tạo mà không kiểm tra chất lượng; cách làm đó có thể che lấp drift hoặc sự cố.

## 13. Ví dụ Python: fit Isolation Forest và tạo anomaly score

Ví dụ dưới đây tạo dữ liệu giả lập gồm đa số quan sát bình thường và một nhóm bất thường. Mô hình được fit trên các mẫu bình thường trong train; validation/test có cả hai lớp để đánh giá.

### 13.1. Tạo dữ liệu và chia tập

~~~python
import numpy as np

from sklearn.model_selection import train_test_split

rng = np.random.default_rng(42)

n_normal = 5000
n_anomaly = 250

X_normal = rng.normal(
    loc=0.0,
    scale=1.0,
    size=(n_normal, 4),
)

X_anomaly = rng.normal(
    loc=3.0,
    scale=0.8,
    size=(n_anomaly, 4),
)

X = np.vstack([X_normal, X_anomaly])
y = np.r_[
    np.zeros(n_normal, dtype=int),
    np.ones(n_anomaly, dtype=int),
]

X_train, X_temp, y_train, y_temp = train_test_split(
    X,
    y,
    test_size=0.40,
    random_state=7,
    stratify=y,
)

X_validation, X_test, y_validation, y_test = train_test_split(
    X_temp,
    y_temp,
    test_size=0.50,
    random_state=8,
    stratify=y_temp,
)
~~~

Nhãn ở đây chỉ dùng để minh họa đánh giá. Khi fit detector, ta chỉ đưa các mẫu bình thường của train vào mô hình. Trong dữ liệu thực, việc biết chắc mẫu train bình thường cần quy trình kiểm tra hoặc giả định phù hợp.

### 13.2. Fit Isolation Forest và đổi chiều score

~~~python
from sklearn.ensemble import IsolationForest

detector = IsolationForest(
    n_estimators=300,
    contamination="auto",
    random_state=42,
    n_jobs=-1,
)

detector.fit(X_train[y_train == 0])

# In scikit-learn, lower decision_function means more anomalous.
# Negating it makes a larger score mean a more suspicious observation.
validation_score = -detector.decision_function(X_validation)
test_score = -detector.decision_function(X_test)

print("Validation score range:", validation_score.min(), validation_score.max())
print("Test score range:", test_score.min(), test_score.max())
~~~

Mô hình dùng contamination="auto" để minh họa việc tách threshold nội bộ của estimator khỏi threshold vận hành. validation_score và test_score có cùng chiều: càng cao càng bất thường.

## 14. Ví dụ Python: chọn threshold theo capacity và nhãn validation

### 14.1. Chọn threshold để recall cao nhất dưới giới hạn cảnh báo

Ví dụ giả định validation tương ứng một giai đoạn vận hành và nhóm có thể xử lý tối đa 5% số sự kiện trong giai đoạn đó. Ta chọn threshold trên validation sao cho số cảnh báo không vượt giới hạn và recall cao nhất.

~~~python
import numpy as np

from sklearn.metrics import precision_recall_curve

capacity_fraction = 0.05
max_alerts = int(np.floor(capacity_fraction * len(y_validation)))

precision, recall, thresholds = precision_recall_curve(
    y_validation,
    validation_score,
)

# precision[:-1] and recall[:-1] align with thresholds.
alert_counts = np.array([
    np.sum(validation_score >= threshold)
    for threshold in thresholds
])

feasible = np.flatnonzero(alert_counts <= max_alerts)

if max_alerts == 0 or len(feasible) == 0:
    selected_threshold = np.nextafter(
        validation_score.max(),
        np.inf,
    )
else:
    best_index = feasible[
        np.argmax(recall[feasible])
    ]
    selected_threshold = thresholds[best_index]

print("Maximum validation alerts:", max_alerts)
print("Selected threshold:", selected_threshold)
print(
    "Validation alerts at threshold:",
    np.sum(validation_score >= selected_threshold),
)
~~~

Đây là ví dụ chọn recall cao nhất trong giới hạn capacity. Nếu nghiệp vụ yêu cầu precision tối thiểu, có thể thêm điều kiện precision trước khi chọn. Threshold được chọn bằng validation; không điều chỉnh bằng test.

### 14.2. Đánh giá threshold đã đóng băng trên test

~~~python
from sklearn.metrics import (
    confusion_matrix,
    precision_score,
    recall_score,
)

test_alert = (
    test_score >= selected_threshold
).astype(int)

print("Alerts:", int(test_alert.sum()))
print(
    "Precision:",
    precision_score(y_test, test_alert, zero_division=0),
)
print(
    "Recall:",
    recall_score(y_test, test_alert, zero_division=0),
)
print(
    "Confusion matrix:",
    confusion_matrix(y_test, test_alert),
)
~~~

Test chỉ được dùng sau khi threshold đã cố định. Số cảnh báo test có thể khác capacity tuyệt đối vì threshold cố định và phân phối test có thể khác validation. Nếu chính sách vận hành là top-K theo từng batch, cần đánh giá đúng chính sách top-K đó.

### 14.3. Đánh giá precision@K và recall@K

~~~python
def precision_recall_at_k(y_true, anomaly_score, k):
    y_true = np.asarray(y_true)
    anomaly_score = np.asarray(anomaly_score)

    k = min(max(int(k), 0), len(y_true))
    if k == 0:
        return 0.0, 0.0

    top_indices = np.argsort(
        -anomaly_score,
        kind="stable",
    )[:k]

    true_positives = int(y_true[top_indices].sum())
    precision_at_k = true_positives / k

    total_anomalies = int(y_true.sum())
    recall_at_k = (
        true_positives / total_anomalies
        if total_anomalies > 0
        else 0.0
    )

    return precision_at_k, recall_at_k


test_capacity = int(np.floor(
    capacity_fraction * len(y_test)
))

p_at_k, r_at_k = precision_recall_at_k(
    y_test,
    test_score,
    test_capacity,
)

print("K:", test_capacity)
print("Precision@K:", p_at_k)
print("Recall@K:", r_at_k)
~~~

Top-K là một policy riêng: chọn đúng K điểm score cao nhất trong test batch. K phải được xác định trước từ capacity hoặc validation. Không dùng nhãn test để thay đổi K.

## 15. Ví dụ Python: chọn top-K khi chưa có nhãn

Nếu chưa có nhãn xác nhận, không thể tối ưu precision/recall thật. Tuy nhiên, có thể giới hạn hàng đợi bằng top-K.

~~~python
def select_top_k(anomaly_score, capacity):
    anomaly_score = np.asarray(anomaly_score)

    k = min(max(int(capacity), 0), len(anomaly_score))
    order = np.argsort(
        -anomaly_score,
        kind="stable",
    )

    selected = order[:k]
    return selected


# Assume scores were produced for one operational batch.
batch_score = -detector.decision_function(X_test[:500])
daily_capacity = 25

selected_indices = select_top_k(
    batch_score,
    daily_capacity,
)

print("Selected alerts:", len(selected_indices))
print("Selected batch rows:", selected_indices)
~~~

Top-K đảm bảo không vượt số lượng xử lý, nhưng không chứng minh các điểm được chọn là bất thường. Cần thu thập kết quả điều tra và audit ngẫu nhiên một phần điểm không được chọn.

## 16. Ví dụ Python: bootstrap khoảng tin cậy cho precision@K

Đoạn code sau bootstrap các quan sát test độc lập và tính lại precision@K. Trong dữ liệu thực, nếu các hàng thuộc cùng tài khoản/thiết bị hoặc cùng cụm randomization, cần bootstrap theo đơn vị độc lập phù hợp.

~~~python
import numpy as np

def bootstrap_precision_at_k(
    y_true,
    anomaly_score,
    k,
    n_boot=1000,
    seed=123,
):
    y_true = np.asarray(y_true)
    anomaly_score = np.asarray(anomaly_score)

    rng = np.random.default_rng(seed)
    values = []

    n = len(y_true)
    for _ in range(n_boot):
        sample = rng.integers(0, n, size=n)

        precision_k, _ = precision_recall_at_k(
            y_true[sample],
            anomaly_score[sample],
            k,
        )
        values.append(precision_k)

    return np.quantile(values, [0.025, 0.975])


precision_ci = bootstrap_precision_at_k(
    y_test,
    test_score,
    k=test_capacity,
    n_boot=1000,
)

print("Precision@K 95% bootstrap CI:", precision_ci)
~~~

Khoảng này phản ánh biến động lấy mẫu trên test theo cách resampling đã dùng. Nó không bao gồm đầy đủ bất định do fit mô hình, chọn contamination hoặc chọn threshold. Nếu muốn đánh giá toàn bộ quy trình lựa chọn, cần lặp lại cả bước huấn luyện và chọn policy trong thiết kế resampling phù hợp.

## 17. Ví dụ Python: quantile threshold khi không có nhãn

Nếu có một tập calibration không nhãn đại diện cho traffic vận hành, có thể dùng quantile để tạo ngưỡng tỷ lệ cảnh báo gần mục tiêu.

~~~python
import numpy as np

# Calibration scores should come from a representative,
# held-out period and use the same frozen model.
calibration_score = -detector.decision_function(X_validation)

target_alert_fraction = 0.02
quantile_threshold = np.quantile(
    calibration_score,
    1.0 - target_alert_fraction,
)

new_batch_score = -detector.decision_function(X_test)
quantile_alerts = (
    new_batch_score >= quantile_threshold
)

print("Quantile threshold:", quantile_threshold)
print("Alert count:", int(quantile_alerts.sum()))
print("Alert fraction:", float(quantile_alerts.mean()))
~~~

Ngưỡng quantile giữ tỷ lệ gần mục tiêu khi phân phối score của batch mới tương tự calibration. Nó không đảm bảo số cảnh báo cố định khi batch size hoặc phân phối thay đổi. Dùng top-K nếu giới hạn số lượng là cứng.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi contamination là tỷ lệ bất thường thật | Diễn giải sai mức phổ biến của anomaly | Xem contamination là tham số/ngưỡng theo estimator, xác minh prevalence bằng nhãn/audit |
| Đồng nhất contamination với capacity | Số cảnh báo thực tế có thể vượt năng lực | Chọn threshold/policy riêng theo queue |
| Không kiểm tra chiều score | Cảnh báo nhầm điểm bình thường | Kiểm tra tài liệu estimator và chuẩn hóa score cao là bất thường |
| Coi anomaly score là xác suất | Diễn giải quá mức điểm số | Calibration nếu cần xác suất |
| Dùng cùng contamination cho mọi thuật toán | Tham số có ý nghĩa khác nhau | Đọc semantics của từng estimator; One-Class SVM dùng nu |
| Chọn threshold theo accuracy | Bỏ sót vấn đề lớp hiếm | Dùng PR curve, precision@K, recall@K và chi phí |
| Chọn threshold bằng test | Test bị rò vào quá trình lựa chọn | Chọn trên validation, test sau khi đóng băng |
| Dùng top-K rồi kết luận mọi điểm đều bất thường | Nhầm giới hạn queue với chất lượng phát hiện | Báo rõ top-K là ưu tiên; xác minh bằng nhãn |
| Chỉ kiểm tra các cảnh báo đã chọn | Verification bias, không ước lượng được missed anomalies | Audit ngẫu nhiên cả điểm không cảnh báo |
| Dùng quantile như capacity cứng | Số cảnh báo đổi theo batch size và drift | Dùng top-K khi cần giới hạn tuyệt đối |
| Bỏ qua thời gian xử lý mỗi alert | Queue có thể quá tải dù số lượng không lớn | Theo dõi workload theo phút/giờ và severity |
| Tăng threshold khi queue tăng mà không điều tra | Có thể che giấu drift hoặc sự cố thật | Phân tích nguồn thay đổi trước khi điều chỉnh |
| Bootstrap từng hàng khi dữ liệu theo cụm | CI quá hẹp | Bootstrap theo tài khoản, thiết bị hoặc cụm phù hợp |
| Chỉ báo một điểm metric | Che giấu độ bất định | Báo CI, số mẫu, số nhánh và thời gian đo |
| Không theo dõi phiên bản threshold | Không tái lập được quyết định | Version hóa model, score transform và threshold policy |

## 19. Bài tập tự kiểm tra

### Bài 1. Contamination và prevalence

Nhóm đặt contamination=0.03 cho Isolation Forest.

**Câu hỏi:** Có thể kết luận chính xác 3% traffic production là bất thường không?

**Tự đối chiếu:** Không. Đây là tham số dùng để xác định ngưỡng outlier của estimator theo tập fit, không phải phép đo prevalence thật.

### Bài 2. Contamination và capacity

Mô hình được fit với contamination 1%. Một ngày có 100.000 sự kiện, nhưng hôm nay phân phối score dịch chuyển.

**Câu hỏi:** Có chắc hệ thống tạo đúng 1.000 cảnh báo không?

**Tự đối chiếu:** Không. Ngưỡng nội bộ được xác định từ tập fit; số lượng vượt ngưỡng trong batch mới phụ thuộc phân phối score. Dùng top-K nếu cần giới hạn cứng 1.000.

### Bài 3. Chiều score

decision_function của Isolation Forest cho điểm A là -0,20 và điểm B là +0,08.

**Câu hỏi:** Điểm nào bất thường hơn theo quy ước scikit-learn?

**Tự đối chiếu:** A. Với Isolation Forest, decision function thấp hơn và giá trị âm biểu thị outlier. Nếu dùng score cao là bất thường, lấy dấu âm của decision function.

### Bài 4. Precision@K

Top 200 cảnh báo có 50 trường hợp được xác minh là bất thường.

**Câu hỏi:** Precision@200 là bao nhiêu?

**Tự đối chiếu:**

\[
Precision@200=50/200=0{,}25.
\]

Tức 25% cảnh báo trong năng lực xử lý là đúng theo nhãn đã xác minh.

### Bài 5. Recall@K

Tập test có 100 bất thường thật. Top 200 cảnh báo tìm được 50 trường hợp.

**Câu hỏi:** Recall@200 là bao nhiêu?

**Tự đối chiếu:**

\[
Recall@200=50/100=0{,}50.
\]

Chính sách phát hiện 50% bất thường trong tập test.

### Bài 6. Chọn threshold theo capacity

Validation có 5.000 sự kiện, nhóm xử lý tối đa 100 cảnh báo.

**Câu hỏi:** Tỷ lệ capacity tương ứng là bao nhiêu?

**Tự đối chiếu:** 100/5.000=0,02, tức 2%. Có thể chọn threshold trên validation để không vượt 100 cảnh báo, hoặc đánh giá top 100.

### Bài 7. Chi phí false positive và false negative

Một cảnh báo sai tốn 10 phút xử lý; một sự cố bỏ sót có chi phí ước lượng rất lớn.

**Câu hỏi:** Chọn threshold chỉ để precision cao nhất có phù hợp không?

**Tự đối chiếu:** Chưa chắc. Cần tính cả chi phí bỏ sót và capacity. Có thể tối ưu utility hoặc đặt recall tối thiểu trong giới hạn nguồn lực.

### Bài 8. Quantile và top-K

Nhóm dùng percentile 99 của score calibration để tạo cảnh báo. Batch production lớn gấp đôi batch calibration.

**Câu hỏi:** Số cảnh báo có thể tăng không?

**Tự đối chiếu:** Có. Quantile giữ tỷ lệ gần 1% nếu phân phối tương tự, nhưng số lượng tăng theo batch size. Top-K giới hạn số cảnh báo tuyệt đối.

### Bài 9. Verification bias

Nhóm chỉ điều tra 100 cảnh báo có score cao nhất và ghi nhận 30 bất thường.

**Câu hỏi:** Có thể kết luận recall toàn hệ thống là 30% không?

**Tự đối chiếu:** Không. Chưa biết tổng số bất thường trong các điểm không được cảnh báo. Cần audit mẫu ngẫu nhiên ngoài hàng đợi hoặc có tập test được gán nhãn đầy đủ.

### Bài 10. Threshold và test

Nhóm thử 20 threshold trên test rồi báo threshold có F1 cao nhất.

**Câu hỏi:** F1 đó có phải đánh giá cuối độc lập không?

**Tự đối chiếu:** Không. Test đã được dùng để lựa chọn. Cần chọn threshold trên validation và dùng test chưa từng xem để đánh giá.

### Bài 11. Capacity theo thời gian

Một ca có 4 giờ công. Cảnh báo A cần 5 phút, B cần 30 phút và C cần 60 phút.

**Câu hỏi:** Vì sao top 3 score cao nhất chưa chắc là cách phân bổ tốt?

**Tự đối chiếu:** Thời gian xử lý khác nhau nên số lượng cảnh báo không phản ánh workload. Cần xét lợi ích kỳ vọng trên mỗi phút hoặc tối ưu tổng lợi ích dưới ràng buộc 240 phút.

## 20. Checklist lựa chọn contamination và threshold

- [ ] Xác định rõ anomaly score và chiều score của estimator.
- [ ] Phân biệt contamination, score, threshold và capacity.
- [ ] Kiểm tra tham số của thuật toán cụ thể; không đồng nhất contamination với nu.
- [ ] Xác định capacity theo số lượng, thời gian xử lý hoặc backlog.
- [ ] Quy định sự kiện khẩn cấp và severity riêng nếu cần.
- [ ] Chia train, validation và test theo thời gian/nhóm phù hợp.
- [ ] Chọn contamination và mô hình trên train/validation, không dùng test.
- [ ] Chọn threshold theo precision/recall, chi phí hoặc giới hạn queue.
- [ ] Dùng top-K khi capacity là giới hạn số lượng cứng.
- [ ] Dùng hybrid threshold + top-K nếu không muốn lấp đầy queue bằng điểm rủi ro thấp.
- [ ] Báo precision@K, recall@K, false alerts/day, backlog và review time.
- [ ] Audit cả điểm không được cảnh báo để ước lượng missed anomalies.
- [ ] Báo khoảng tin cậy và bootstrap theo đơn vị độc lập phù hợp.
- [ ] Theo dõi score drift, alert volume và chất lượng theo nhóm.
- [ ] Version hóa model, score transform, threshold và quy tắc tie-break.
- [ ] Đánh giá lại chính sách sau khi có nhãn mới hoặc thay đổi môi trường.

## Ghi nhớ

Contamination là tham số của một số thuật toán để xác định ranh giới outlier theo giả định hoặc quy tắc của estimator. Nó không phải tỷ lệ bất thường thật đã được xác minh và cũng không tự động giới hạn số cảnh báo trong tương lai. Threshold là ngưỡng vận hành trên anomaly score; capacity là giới hạn nguồn lực để xử lý các cảnh báo được chọn.

Nếu có nhãn validation, chọn threshold theo precision/recall, chi phí lỗi và capacity. Nếu capacity cố định, top-K giới hạn số lượng trực tiếp; quantile threshold giữ tỷ lệ gần mục tiêu khi phân phối score ổn định; hybrid threshold + top-K tránh đưa điểm quá thấp vào hàng đợi. Đánh giá bằng precision@K, recall@K, false alerts, backlog, thời gian xử lý và khoảng tin cậy trên test độc lập.

Khi chưa có nhãn, top-K chỉ là chính sách ưu tiên, không chứng minh các điểm được chọn là bất thường. Cần audit cả điểm ngoài hàng đợi để tìm false negatives. Sau triển khai, theo dõi drift và volume; chỉ thay threshold sau khi hiểu nguyên nhân và xác nhận tác động lên chất lượng, năng lực xử lý và rủi ro bỏ sót.

