# So sánh phát hiện bất thường với phân loại có giám sát

Phát hiện bất thường (anomaly detection) và phân loại có giám sát (supervised classification) đều có thể được dùng để tìm các trường hợp đáng chú ý như giao dịch gian lận, lỗi thiết bị hoặc hành vi bất thường. Tuy nhiên, hai cách tiếp cận bắt đầu từ những giả định khác nhau về dữ liệu và nhãn.

Phân loại có giám sát học ranh giới giữa các lớp từ các ví dụ đã gán nhãn. Phát hiện bất thường tìm những quan sát khác biệt so với hành vi hoặc cấu trúc được xem là bình thường; phương pháp này có thể hoạt động khi nhãn bất thường hiếm, thiếu hoặc chưa biết trước. Chọn sai cách tiếp cận có thể dẫn đến mô hình học không đúng mục tiêu, đánh giá sai hiệu năng hoặc tạo quá nhiều cảnh báo.

Bài học thuộc chương **Phát hiện bất thường** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài này tập trung so sánh phát hiện bất thường với phân loại có giám sát, lựa chọn phương pháp theo tình trạng nhãn và đánh giá hiệu quả trong bối cảnh bất thường hiếm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt anomaly detection với supervised classification về mục tiêu, dữ liệu và giả định.
2. Phân biệt outlier detection, novelty detection và phân loại nhị phân.
3. Nhận diện khi nào nhãn đầy đủ, nhãn thiếu, nhãn trễ hoặc nhãn nhiễu ảnh hưởng tới lựa chọn mô hình.
4. So sánh cách học của Isolation Forest, Local Outlier Factor, One-Class SVM với Logistic Regression hoặc Random Forest.
5. Phân biệt anomaly score, class probability và decision threshold.
6. Chọn metric phù hợp với lớp bất thường hiếm và ngân sách điều tra cảnh báo.
7. Thiết kế train/validation/test để tránh leakage theo thời gian hoặc thực thể.
8. Xây dựng ví dụ scikit-learn cho detector học từ dữ liệu bình thường và classifier học từ nhãn.
9. Xem xét chi phí vận hành, drift, human review và phản hồi nhãn.

## 2. Hai bài toán có mục tiêu khác nhau

### 2.1. Phân loại có giám sát

Trong phân loại nhị phân, mỗi quan sát có nhãn đã biết:

\[
y_i\in\{0,1\},
\]

trong đó 0 có thể là bình thường và 1 là bất thường. Mô hình học từ cặp \((x_i,y_i)\) để dự đoán nhãn hoặc xác suất lớp cho quan sát mới.

Mục tiêu là học hàm:

\[
f:X\rightarrow\{0,1\}
\]

hoặc điểm xác suất:

\[
\hat p(x)=P(Y=1\mid X=x).
\]

Classifier cần ví dụ của cả hai lớp, đặc biệt là những dạng bất thường mà hệ thống cần nhận diện.

### 2.2. Phát hiện bất thường

Anomaly detection tìm quan sát lệch khỏi cấu trúc, mật độ hoặc hành vi được xem là thông thường. Nhiều phương pháp tạo anomaly score:

\[
s(x)\in\mathbb R,
\]

trong đó score lớn hơn thường biểu thị mức nghi ngờ bất thường cao hơn (quy ước chiều score phụ thuộc thuật toán).

Mô hình có thể được học:

- Không cần nhãn lớp: tìm các điểm khác biệt trong dữ liệu.
- Chủ yếu từ dữ liệu bình thường: học vùng hành vi bình thường rồi phát hiện điểm mới lệch khỏi vùng đó.
- Từ một ít nhãn: kết hợp detector với thông tin xác nhận hoặc quy tắc nghiệp vụ.

Nhiều detector không trả về xác suất một sự kiện là gian lận. Chúng thường trả về thứ hạng hoặc điểm bất thường cần được diễn giải và chọn ngưỡng.

### 2.3. So sánh tổng quan

| Khía cạnh | Phát hiện bất thường | Phân loại có giám sát |
| --- | --- | --- |
| Mục tiêu | Tìm điểm lệch khỏi hành vi/cấu trúc bình thường | Dự đoán một trong các lớp đã định nghĩa |
| Nhãn cần có | Có thể không cần nhãn bất thường; đôi khi chỉ có dữ liệu bình thường | Cần nhãn cho các lớp trong tập train |
| Lớp hiếm | Có thể xử lý khi nhãn bất thường rất ít hoặc chưa có | Có thể xử lý nhưng cần đủ ví dụ đại diện và đánh giá phù hợp |
| Đầu ra phổ biến | Anomaly score hoặc nhãn inlier/outlier | Class label, class probability hoặc decision score |
| Khả năng phát hiện loại mới | Có thể phát hiện điểm lệch chưa từng thấy, nếu khác cấu trúc bình thường | Khó nhận diện loại mới nếu không giống lớp bất thường đã học |
| Rủi ro chính | Chọn sai định nghĩa bình thường, threshold và cấu trúc dữ liệu | Nhãn thiếu/sai, mất cân bằng, lệch phân phối và leakage |
| Đánh giá | PR/ROC, precision@k, recall ở ngân sách cảnh báo, kiểm tra chuyên gia | PR/ROC, precision/recall/F1, calibration và chi phí phân loại |

Hai cách tiếp cận không loại trừ nhau. Một hệ thống thực tế có thể dùng detector để xếp hạng, sau đó dùng classifier hoặc chuyên gia để xác minh.

## 3. Phân biệt outlier detection, novelty detection và classification

Các thuật ngữ trong tài liệu và thư viện có thể được dùng hơi khác nhau. Cần xác định rõ dữ liệu nào được xem là đã thấy khi fit.

### 3.1. Outlier detection

Outlier detection thường giả định tập huấn luyện có thể chứa cả điểm bình thường và điểm bất thường, nhưng nhãn của chúng không được cung cấp. Thuật toán tìm những quan sát khác biệt đáng kể so với phần còn lại.

Ví dụ: trong log truy cập chưa gán nhãn, một số hành vi có tần suất hoặc cấu trúc khác biệt có thể được đưa lên đầu danh sách để kiểm tra.

### 3.2. Novelty detection

Novelty detection thường fit trên dữ liệu được giả định là bình thường, sau đó đánh giá mẫu mới để tìm hành vi khác với tập bình thường đã học.

Ví dụ: học mẫu rung động của thiết bị khi vận hành ổn định, rồi phát hiện tín hiệu mới lệch khỏi vùng bình thường.

Nếu tập fit bị nhiễm nhiều bất thường, detector có thể học một phần hành vi bất thường như bình thường. Chất lượng và độ đại diện của tập normal vì vậy rất quan trọng.

### 3.3. Supervised anomaly classification

Khi đã có nhãn xác nhận bình thường/bất thường cho đủ ví dụ đại diện, có thể huấn luyện classifier nhị phân. Đây vẫn là phân loại có giám sát, dù mục tiêu nghiệp vụ là phát hiện bất thường.

Classifier có thể học những mẫu gian lận đã biết rất tốt, nhưng có thể bỏ sót kiểu gian lận mới nếu chúng khác xa dữ liệu bất thường trong train.

### 3.4. Semi-supervised và weak supervision

Trong thực tế, dữ liệu thường có một phần nhãn:

- Nhiều dữ liệu chưa gán nhãn.
- Một số giao dịch được xác minh là bình thường.
- Một số ít trường hợp đã xác nhận bất thường.
- Nhãn có thể trễ, nhiễu hoặc chỉ có cho những trường hợp đã bị điều tra.

Có thể kết hợp detector, classifier, luật nghiệp vụ và human review. Cần mô tả rõ nhãn nào được dùng để fit, nhãn nào dùng để chọn threshold và nhãn nào chỉ dùng đánh giá.

## 4. Tình trạng nhãn quyết định cách tiếp cận

### 4.1. Khi chưa có nhãn bất thường

Nếu chưa từng xác nhận loại bất thường:

- Có thể bắt đầu bằng unsupervised outlier detection.
- Nếu có tập dữ liệu bình thường đáng tin cậy, thử novelty detection.
- Xếp hạng các trường hợp nghi ngờ để chuyên gia xem xét.
- Thu thập phản hồi và tạo tập nhãn có kiểm soát.

Không thể đánh giá recall thực sự nếu không biết đầy đủ những bất thường đã xảy ra. Chỉ số từ các mẫu được điều tra không nhất thiết đại diện toàn bộ dữ liệu.

### 4.2. Khi chỉ có nhãn bình thường

Đây là trường hợp phù hợp để thử one-class hoặc novelty detection. Ví dụ One-Class SVM, Isolation Forest fit trên tập normal hoặc mô hình reconstruction học cấu trúc bình thường.

Giả định quan trọng: tập normal phải phản ánh đủ các chế độ vận hành bình thường. Nếu chỉ thu thập một mùa, một loại thiết bị hoặc một nhóm khách hàng, các biến thể bình thường khác có thể bị báo động giả.

### 4.3. Khi có nhãn của cả hai lớp nhưng lớp bất thường rất ít

Có thể dùng classifier có giám sát với:

- Stratified split/CV nếu quan sát độc lập.
- Class weighting hoặc sampling chỉ trong fold train.
- Metric chú trọng lớp hiếm.
- Threshold được chọn theo chi phí hoặc ngân sách điều tra.
- Kiểm tra recall theo loại bất thường, thời gian và nhóm.

Anomaly detector vẫn có thể là baseline hoặc nguồn feature bổ sung. Cần so sánh bằng cùng tập đánh giá và cùng điều kiện.

### 4.4. Khi nhãn trễ hoặc không đầy đủ

Trong gian lận thanh toán, kết quả xác minh có thể chỉ xuất hiện sau nhiều ngày hoặc nhiều tuần. Giao dịch chưa bị xác nhận không đồng nghĩa chắc chắn là bình thường.

Nếu gán tất cả trường hợp chưa có kết luận thành lớp 0, mô hình có thể học nhãn sai. Cần:

- Định nghĩa khoảng thời gian chờ nhãn.
- Tách nhãn chưa biết khỏi nhãn bình thường đã xác minh.
- Xem xét censoring hoặc delayed feedback.
- Chỉ dùng nhãn đã có hiệu lực tại thời điểm huấn luyện.
- Đánh giá trên cohort đã đủ thời gian để nhãn hoàn tất.

### 4.5. Khi có nhiều loại bất thường mới

Nếu mục tiêu là phát hiện cả loại chưa từng có nhãn, classifier nhị phân có thể bị giới hạn bởi định nghĩa lớp bất thường trong train. Detector có thể bổ sung khả năng phát hiện điểm lệch mới, nhưng không bảo đảm mọi novelty đều là rủi ro.

Một mẫu khác biệt có thể là hành vi hợp lệ mới, mùa vụ, khách hàng mới hoặc lỗi đo lường. Cần quy trình phân loại và xác minh nguyên nhân sau khi cảnh báo.

## 5. Cách các mô hình học

### 5.1. Isolation Forest

Isolation Forest xây nhiều cây ngẫu nhiên. Mỗi cây chọn ngẫu nhiên một đặc trưng và một điểm chia trong phạm vi giá trị của đặc trưng đó. Những điểm dễ bị cô lập thường có đường đi ngắn hơn trong rừng.

Trực giác:

- Điểm bình thường thường nằm trong vùng đông, cần nhiều lần chia để cô lập.
- Điểm bất thường thường nằm xa vùng đông, có thể bị cô lập sau ít lần chia.
- Kết hợp nhiều cây tạo anomaly score ổn định hơn một phép chia ngẫu nhiên.

Isolation Forest thường phù hợp với dữ liệu số nhiều chiều và có thể mở rộng khá tốt. Nó không cần nhãn bất thường, nhưng vẫn cần chọn threshold và kiểm tra false positives.

### 5.2. Local Outlier Factor (LOF)

LOF so sánh mật độ cục bộ của một điểm với mật độ của các láng giềng. Một điểm có mật độ thấp hơn đáng kể so với các điểm lân cận có thể bị xem là outlier.

LOF hữu ích khi bất thường được xác định tương đối so với vùng lân cận. Tuy nhiên:

- Kết quả nhạy với số láng giềng và metric.
- Dữ liệu nhiều chiều có thể làm khoảng cách kém phân biệt.
- Một vùng bình thường có mật độ thấp có thể bị đánh dấu sai nếu không có ngữ cảnh.
- Trong scikit-learn, muốn dùng LOF để chấm điểm mẫu mới cần bật novelty=True; chế độ mặc định chủ yếu dùng để phát hiện outlier ngay trên tập fit.

### 5.3. One-Class SVM

One-Class SVM học một vùng bao quanh phần lớn dữ liệu được xem là bình thường trong không gian đặc trưng, thường thông qua kernel. Điểm nằm ngoài vùng được học có thể được xem là novelty.

Ưu điểm:

- Có thể học ranh giới phi tuyến với kernel.
- Hữu ích khi có tập normal tương đối sạch.

Hạn chế:

- Nhạy với scaling và lựa chọn kernel/gamma.
- Có thể tốn tài nguyên khi số mẫu lớn.
- Nhạy với tham số nu và dữ liệu nhiễu.

One-Class SVM thường cần chuẩn hóa đặc trưng số trong Pipeline.

Trong formulation One-Class SVM của scikit-learn, nu là cận trên cho tỷ lệ lỗi huấn luyện và cận dưới cho tỷ lệ support vectors. Đây là tham số hình dạng biên, không phải ước lượng trực tiếp, đã được bảo đảm, của tỷ lệ bất thường ngoài môi trường.

### 5.4. Reconstruction-based detection

Autoencoder hoặc mô hình reconstruction học cách tái tạo dữ liệu bình thường. Nếu một mẫu có reconstruction error cao, nó có thể khác với cấu trúc đã học:

\[
s(x)=\|x-\hat x\|^2
\]

hoặc một hàm lỗi phù hợp với kiểu dữ liệu.

Điểm cần thận trọng: mô hình đủ mạnh có thể tái tạo cả một số bất thường; reconstruction error cao không tự động đồng nghĩa rủi ro cao. Cần hiệu chỉnh threshold trên dữ liệu phù hợp và đánh giá theo loại bất thường.

### 5.5. Supervised classifiers

Các mô hình thường dùng:

- Logistic Regression: baseline dễ giải thích, có thể tạo xác suất nhưng cần kiểm tra calibration.
- Decision Tree/Random Forest: mô hình hóa tương tác và phi tuyến.
- Gradient Boosting: thường mạnh trên dữ liệu dạng bảng, nhưng cần tuning và kiểm tra drift.
- SVM: có thể tạo decision score; xác suất cần bước calibration nếu cần.

Classifier học từ nhãn, nên khả năng phát hiện phụ thuộc chất lượng, độ bao phủ và tính đại diện của các ví dụ bất thường trong train.

### 5.6. Bảng so sánh cách học

| Mô hình | Dữ liệu fit thường dùng | Đầu ra | Điểm cần chú ý |
| --- | --- | --- | --- |
| Isolation Forest | Không cần nhãn; có thể fit normal-only trong novelty setting | Anomaly score | Nhạy với feature engineering và threshold; ít cần scaling. |
| LOF | Dữ liệu không nhãn để so mật độ lân cận | Local outlier score | Metric và mật độ cục bộ rất quan trọng; novelty mode cần cấu hình riêng. |
| One-Class SVM | Chủ yếu dữ liệu normal | Decision/anomaly score | Cần scaling; tuning kernel, gamma và nu. |
| Autoencoder | Thường fit trên dữ liệu normal hoặc dữ liệu đại diện | Reconstruction error | Cần kiểm tra mô hình có tái tạo được bất thường hay không. |
| Supervised classifier | Nhãn của cả lớp bình thường và bất thường | Class score/probability | Cần nhãn đại diện; xử lý imbalance và threshold. |

## 6. Điểm bất thường, xác suất lớp và threshold

Một sai lầm phổ biến là xem anomaly score như xác suất một quan sát là bất thường. Hai đại lượng này không tương đương.

### 6.1. Anomaly score là thứ hạng hoặc mức độ lệch

Detector có thể trả về score liên tục. Chiều score tùy estimator:

- Có mô hình trả score lớn hơn cho điểm bất thường.
- Một số API trả decision_function lớn hơn cho điểm bình thường.
- Một số estimator trả negative score hoặc quy ước nhãn -1/1.

Luôn đọc đúng định nghĩa score của estimator. Nếu cần một quy ước chung trong hệ thống, có thể chuyển thành anomaly_score sao cho giá trị lớn hơn luôn biểu thị đáng ngờ hơn.

### 6.2. Class probability

Classifier có thể trả:

\[
\hat p(x)=P(Y=1\mid X=x).
\]

Nhưng đây là xác suất có ý nghĩa khi:

- Nhãn train đại diện cho phân phối triển khai.
- Quy trình lấy mẫu và prior được hiểu đúng.
- Mô hình được đánh giá và calibration phù hợp.

Nếu dữ liệu train được oversample lớp bất thường, xác suất thô có thể không phản ánh tỷ lệ lớp thật trong môi trường triển khai.

### 6.3. Threshold biến score thành quyết định

Với anomaly score mà lớn hơn là đáng ngờ:

\[
\hat y(x)=
\begin{cases}
1,&s(x)\ge t,\\
0,&s(x)\lt t.
\end{cases}
\]

Threshold t quyết định trade-off:

- Giảm threshold: thường tăng recall nhưng cũng tăng false positives.
- Tăng threshold: thường giảm false positives nhưng có thể bỏ sót nhiều bất thường.

Threshold không phải hằng số tự nhiên của thuật toán. Nó là quyết định dựa trên validation, chi phí sai lầm và khả năng xử lý cảnh báo.

### 6.4. Chọn threshold theo mục tiêu

Một số cách:

- Chọn threshold để đạt recall tối thiểu với precision chấp nhận được.
- Chọn threshold để giữ false positive rate dưới giới hạn.
- Chọn top-K điểm có score cao nhất theo ngân sách điều tra.
- Tối ưu expected cost nếu có ước lượng chi phí false positive/false negative.
- Dùng ngưỡng theo nhóm hoặc mùa vụ nếu phân phối bình thường khác nhau và có căn cứ.

Không chọn threshold bằng cách tối ưu trên test cuối. Nếu dùng nhãn validation để chọn threshold cho detector không giám sát, hãy mô tả rõ đây là bước hiệu chỉnh có giám sát ở tầng quyết định.

## 7. Đánh giá trong bối cảnh bất thường hiếm

Khi bất thường rất hiếm, accuracy thường gây hiểu lầm. Một mô hình luôn dự đoán bình thường có thể đạt accuracy rất cao nhưng không phát hiện được bất thường nào.

### 7.1. Confusion matrix

| | Dự đoán bất thường | Dự đoán bình thường |
| --- | ---: | ---: |
| Thực tế bất thường | True Positive (TP) | False Negative (FN) |
| Thực tế bình thường | False Positive (FP) | True Negative (TN) |

Từ đó:

\[
\operatorname{Precision}=\frac{TP}{TP+FP}
\]

\[
\operatorname{Recall}=\frac{TP}{TP+FN}
\]

\[
\operatorname{FPR}=\frac{FP}{FP+TN}
\]

Precision trả lời: trong số cảnh báo, bao nhiêu trường hợp thực sự bất thường? Recall trả lời: trong số bất thường thực tế, hệ thống tìm được bao nhiêu?

### 7.2. Vì sao PR curve quan trọng?

ROC curve biểu diễn TPR theo FPR. Khi lớp bất thường rất hiếm, FPR nhỏ vẫn có thể tạo số lượng false positive lớn vì số bình thường rất nhiều.

Precision–Recall curve tập trung vào precision và recall của lớp bất thường, thường dễ diễn giải hơn trong bài toán rare-event. Average Precision hoặc PR AUC nên được xem cùng ROC AUC, không thay thế hoàn toàn việc phân tích confusion matrix.

Average Precision (AP) và diện tích PR curve tính bằng quy tắc nội suy hình thang không nhất thiết cho cùng một con số. Khi báo cáo, cần ghi rõ metric và cách tính của thư viện; không dùng hai tên này thay thế nhau nếu phép tính khác nhau.

### 7.3. Các metric nên xem

- Precision, recall và F1 của lớp bất thường.
- Macro F1 hoặc balanced accuracy khi cần xem các lớp cân bằng hơn.
- Average Precision/PR AUC cho lớp bất thường.
- ROC AUC để xem khả năng xếp hạng tổng thể.
- FPR ở ngưỡng vận hành.
- Precision@K hoặc Recall@K nếu chỉ điều tra được K cảnh báo.
- Calibration, Brier score hoặc log loss nếu đầu ra là xác suất được dùng để ra quyết định.

Không báo một metric duy nhất nếu nó che khuất chi phí thực tế.

### 7.4. Precision@K và ngân sách điều tra

Nếu đội vận hành chỉ có thể xem 100 cảnh báo mỗi ngày, metric top-K có thể sát thực tế hơn threshold cố định:

\[
\operatorname{Precision@K}=
\frac{\text{số bất thường thật trong top K}}{K}.
\]

Recall@K cho biết top K phát hiện được bao nhiêu phần của toàn bộ bất thường đã biết. Khi so sánh mô hình, cần dùng cùng K và cùng tập đánh giá.

### 7.5. Đánh giá theo sự kiện thay vì từng dòng

Một sự cố có thể tạo hàng nghìn điểm bất thường liên tiếp. Nếu tính từng dòng, một sự kiện có thể chiếm phần lớn TP và làm metric trông cao hơn thực tế.

Với dữ liệu thời gian, có thể đánh giá:

- Tỷ lệ sự kiện được phát hiện.
- Thời gian từ lúc sự kiện bắt đầu đến cảnh báo đầu tiên.
- Số cảnh báo giả mỗi ngày/thiết bị/khách hàng.
- Số sự kiện bị bỏ sót hoàn toàn.
- Số cảnh báo trùng lặp cho cùng một sự kiện.

Định nghĩa cửa sổ gộp cảnh báo và sự kiện phải được cố định trước khi đánh giá.

## 8. Thiết kế dữ liệu và đánh giá để tránh leakage

Phát hiện bất thường có những nguy cơ leakage riêng vì nhãn thường được tạo sau khi sự kiện xảy ra hoặc sau quá trình điều tra.

### 8.1. Chia theo thời gian

Nếu mục tiêu là phát hiện bất thường trong tương lai:

1. Train dùng dữ liệu trước một mốc thời gian.
2. Validation nằm sau train để chọn tham số và threshold.
3. Test nằm ở giai đoạn muộn hơn, chưa được xem trong quá trình lựa chọn.
4. Feature chỉ sử dụng thông tin có sẵn tại thời điểm dự đoán.

Random split có thể đưa các phiên giao dịch gần nhau hoặc cùng một sự cố vào cả train và test, làm điểm số lạc quan.

### 8.2. Nhãn đến trễ

Trong phát hiện gian lận, nhãn giao dịch có thể được xác nhận sau nhiều ngày. Nếu lấy dữ liệu gần thời điểm hiện tại làm test, nhiều trường hợp vẫn chưa có nhãn cuối cùng.

Nên xác định:

- Label maturity window: khoảng thời gian cần chờ trước khi coi nhãn đã đủ chín.
- Observation window: thời gian dùng để tạo đặc trưng.
- Prediction horizon: khoảng thời gian sau dự đoán mà sự kiện được xác định.
- Ngày thông tin nhãn thực sự có sẵn cho hệ thống.

Không dùng kết quả chargeback hoặc kết luận điều tra xảy ra sau prediction time làm feature.

### 8.3. Nhãn chưa biết không phải nhãn bình thường

Một giao dịch chưa bị báo cáo có thể là bình thường, nhưng cũng có thể là gian lận chưa được phát hiện. Gộp tất cả trường hợp chưa có kết luận vào lớp 0 gây label noise và selection bias.

Có thể giữ ba trạng thái:

- Bình thường đã xác minh.
- Bất thường đã xác minh.
- Chưa biết/chưa đủ thời gian xác minh.

Khi train supervised classifier, chỉ dùng nhãn đủ tin cậy theo quy tắc đã định; khi đánh giá, cần xác định cohort có đủ thời gian quan sát nhãn.

### 8.4. Selection bias từ quá trình điều tra

Nếu chuyên gia chỉ kiểm tra các giao dịch mà hệ thống cũ đã cảnh báo, nhãn được thu thập sẽ tập trung vào các trường hợp đã bị chọn. Các bất thường nằm ngoài danh sách đó không được gán nhãn.

Classifier học từ dữ liệu này có thể tái tạo thiên lệch của hệ thống cũ. Có thể giảm rủi ro bằng cách:

- Lấy mẫu ngẫu nhiên một phần giao dịch không bị cảnh báo để kiểm tra.
- Lưu xác suất một mẫu được chọn để điều tra.
- Ghi nhận lý do và quy trình xác minh.
- Theo dõi coverage của nhãn theo score, nhóm và thời gian.

### 8.5. Leakage giữa thực thể và sự kiện

Nếu một sự cố tạo nhiều bản ghi, chia ngẫu nhiên từng dòng có thể để các bản ghi cùng sự cố ở cả train và test. Tùy mục tiêu, cần chia theo:

- Customer/account/device.
- Session hoặc transaction group.
- Incident/event ID.
- Thời gian hoặc cohort.

Không phải lúc nào cũng phải group split. Nếu triển khai dự báo sự kiện mới của cùng khách hàng đã biết, split theo thời gian có thể phù hợp hơn. Quan trọng là mô phỏng đúng mục tiêu.

## 9. Xây dựng supervised classifier cho lớp bất thường hiếm

Khi có nhãn đáng tin cậy của cả hai lớp, classifier có giám sát thường là baseline mạnh cần thử.

### 9.1. Class weighting

Nếu lớp bất thường ít, loss thông thường có thể bị lớp bình thường chi phối. Có thể dùng class_weight để tăng ảnh hưởng của lỗi trên lớp bất thường.

Class weighting:

- Không tạo thêm mẫu mới.
- Không sửa nhãn thiếu hoặc nhiễu.
- Có thể làm tăng recall nhưng giảm precision.
- Có thể ảnh hưởng calibration của xác suất.

### 9.2. Resampling

Một số cách:

- Random oversampling lớp bất thường.
- Random undersampling lớp bình thường.
- SMOTE hoặc biến thể phù hợp nếu dữ liệu và hình học feature cho phép.

Resampling chỉ áp dụng trên fold train. Không resample validation/test vì cần đo hiệu năng trên phân bố gần với môi trường triển khai.

### 9.3. Threshold của classifier

Threshold 0,5 là mặc định thường gặp, nhưng không phải quyết định nghiệp vụ tối ưu. Nếu false negative có chi phí cao, threshold có thể thấp hơn; nếu false positive tạo nhiều chi phí điều tra, threshold có thể cao hơn.

Chọn threshold trên validation theo:

- Chi phí kỳ vọng.
- Recall tối thiểu.
- Precision tối thiểu.
- Ngân sách số cảnh báo.
- Mức FPR có thể chấp nhận.

### 9.4. Calibration và prior

Nếu dữ liệu train được cân bằng lại bằng oversampling hoặc undersampling, tỷ lệ lớp trong train khác tỷ lệ thực tế. Classifier có thể tạo xác suất không phản ánh prior triển khai.

Nếu xác suất là đầu vào cho quyết định:

- Dùng tập calibration đại diện hoặc phương pháp hiệu chỉnh phù hợp.
- Đánh giá Brier score, log loss và reliability diagram.
- Xem calibration theo nhóm và theo thời gian.
- Không fit calibrator trên test cuối.

## 10. Python với scikit-learn: detector học từ dữ liệu bình thường

Ví dụ dưới đây minh họa novelty detection bằng Isolation Forest. Giả định:

- X_train, y_train là tập phát triển; y=0 biểu thị bình thường đã xác minh và y=1 là bất thường đã xác minh.
- X_val, y_val là tập validation ở giai đoạn sau.
- X_test, y_test là test độc lập ở giai đoạn muộn hơn.
- Các đặc trưng số đã được tạo từ thông tin có sẵn tại thời điểm dự đoán.

Detector chỉ fit trên các quan sát bình thường trong train. Validation bình thường được dùng để đặt threshold theo mục tiêu FPR; nhãn validation không được đưa vào fit Isolation Forest.

~~~python
import numpy as np

from sklearn.ensemble import IsolationForest
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_score,
    recall_score,
)


X_train_normal = X_train[y_train == 0]

detector = IsolationForest(
    n_estimators=300,
    max_samples="auto",
    contamination="auto",
    random_state=42,
    n_jobs=-1,
)

detector.fit(X_train_normal)

# IsolationForest score_samples càng lớn thường càng bình thường.
# Đổi dấu để anomaly_score càng lớn thì càng đáng ngờ.
normal_validation_scores = -detector.score_samples(
    X_val[y_val == 0]
)

# Chọn ngưỡng để khoảng 2% mẫu normal validation vượt ngưỡng.
threshold = np.quantile(normal_validation_scores, 0.98)

test_scores = -detector.score_samples(X_test)
test_prediction = (test_scores >= threshold).astype(int)

print("Threshold:", threshold)
print("Average precision:", average_precision_score(y_test, test_scores))
print("Precision:", precision_score(
    y_test,
    test_prediction,
    zero_division=0,
))
print("Recall:", recall_score(
    y_test,
    test_prediction,
    zero_division=0,
))
print(confusion_matrix(y_test, test_prediction))
~~~

### 10.1. Diễn giải quy trình

- Isolation Forest học cấu trúc từ normal training data.
- anomaly_score được tạo bằng cách đổi dấu score_samples để score lớn hơn biểu thị bất thường hơn.
- Threshold được lấy từ phân vị 98% của score trên normal validation; mục tiêu là kiểm soát FPR xấp xỉ 2% trên nhóm normal validation.
- Test chỉ được chấm sau khi threshold đã khóa.
- Average Precision dùng score liên tục; precision/recall dùng nhãn sau threshold.

FPR thực tế trên test có thể khác 2% nếu phân phối thay đổi. Đây là ngưỡng được hiệu chỉnh từ validation, không phải bảo đảm FPR trong tương lai.

### 10.2. Nếu không có nhãn validation

Nếu có một tập calibration được xác nhận là bình thường, có thể đặt threshold theo phân vị score của tập đó mà không cần nhãn bất thường. Ví dụ quantile 0,99 đặt ngưỡng sao cho khoảng 1% điểm calibration normal nằm phía trên ngưỡng.

Nếu chỉ có dữ liệu train normal, có thể dùng phân vị score trên train normal, nhưng score in-sample có thể lạc quan vì detector đã fit trên các điểm đó. Một tập normal calibration tách riêng hoặc score out-of-fold thường đáng tin cậy hơn.

### 10.3. Lưu ý contamination

Trong IsolationForest, contamination ảnh hưởng đến offset/ngưỡng dùng cho predict và decision_function theo API. Nó không phải ước lượng tự động chính xác tỷ lệ bất thường của môi trường triển khai. Trong ví dụ, threshold được đặt riêng từ normal validation và dùng score_samples để tách scoring khỏi threshold mặc định.

Nếu fit trên normal-only, không nên diễn giải contamination="auto" như tỷ lệ bất thường thật của dữ liệu.

### 10.4. Dùng One-Class SVM

One-Class SVM thường cần scaling:

~~~python
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM


one_class_model = Pipeline([
    ("scale", StandardScaler()),
    ("detector", OneClassSVM(
        kernel="rbf",
        gamma="scale",
        nu=0.05,
    )),
])

one_class_model.fit(X_train_normal)

# decision_function lớn hơn thường biểu thị điểm giống normal hơn.
one_class_anomaly_score = -one_class_model.decision_function(X_test)
~~~

Scaling được fit trên normal training data nhờ Pipeline. nu là tham số điều khiển mức ngoại lệ/độ phức tạp biên theo formulation của One-Class SVM; không nên xem nó như tỷ lệ bất thường triển khai đã biết một cách chính xác.

## 11. Python với scikit-learn: supervised classification

Khi đã có nhãn đủ tin cậy của cả hai lớp, có thể huấn luyện classifier trực tiếp. Ví dụ dùng Logistic Regression làm baseline cho dữ liệu số.

~~~python
import numpy as np

from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
    precision_recall_curve,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


classifier_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
    ("model", LogisticRegression(
        class_weight="balanced",
        max_iter=2000,
    )),
])

search = GridSearchCV(
    classifier_pipeline,
    param_grid={
        "model__C": [0.01, 0.1, 1.0, 10.0],
    },
    scoring="average_precision",
    cv=StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=42,
    ),
    refit=True,
    n_jobs=-1,
)

search.fit(X_train, y_train)
best_classifier = search.best_estimator_

# Chọn threshold trên validation, không dùng test.
validation_probability = best_classifier.predict_proba(X_val)[:, 1]
precision, recall, thresholds = precision_recall_curve(
    y_val,
    validation_probability,
)

f1_values = (
    2 * precision[:-1] * recall[:-1]
    / np.maximum(precision[:-1] + recall[:-1], 1e-12)
)
best_index = np.argmax(f1_values)
threshold = thresholds[best_index]

test_probability = best_classifier.predict_proba(X_test)[:, 1]
test_prediction = (test_probability >= threshold).astype(int)

print("Best parameters:", search.best_params_)
print("Best CV average precision:", search.best_score_)
print("Selected threshold:", threshold)
print("Test average precision:", average_precision_score(
    y_test,
    test_probability,
))
print(classification_report(y_test, test_prediction, zero_division=0))
print(confusion_matrix(y_test, test_prediction))
~~~

### 11.1. Đọc ví dụ classifier

- Imputer và scaler được fit riêng trong từng fold nhờ Pipeline.
- class_weight="balanced" điều chỉnh trọng số lớp dựa trên tần suất trong fold train.
- GridSearchCV chọn C theo Average Precision, phù hợp hơn accuracy đơn thuần khi lớp bất thường hiếm.
- Validation dùng để chọn threshold theo F1; test chỉ dùng để đánh giá sau khi threshold đã khóa.
- Average Precision trên test đánh giá thứ hạng xác suất/score; classification report đánh giá quyết định tại threshold.

Tối ưu F1 chỉ là một lựa chọn minh họa. Nếu vận hành có ngân sách 50 cảnh báo/ngày hoặc yêu cầu recall tối thiểu 95%, hãy chọn threshold theo ràng buộc đó thay vì tối đa hóa F1.

### 11.2. Threshold theo ngân sách cảnh báo

Nếu đội điều tra chỉ xem được K trường hợp mỗi ngày, có thể xếp score validation giảm dần và chọn ngưỡng tương ứng top K theo lượng dữ liệu/ngày. Khi triển khai, cần tính theo cùng đơn vị thời gian và theo dõi biến động số cảnh báo.

Top-K là chính sách xếp hạng, không phải xác suất cố định. Nếu số lượng giao dịch mỗi ngày thay đổi, threshold score cố định và top-K có thể tạo số lượng cảnh báo khác nhau.

### 11.3. Không dùng cùng validation để báo hiệu năng độc lập

Sau khi chọn threshold trên validation, không báo metric validation tại threshold đó như một đánh giá độc lập không thiên lệch. Hãy dùng test độc lập hoặc outer fold của nested CV để báo kết quả cuối.

## 12. So sánh công bằng hai cách tiếp cận

Muốn biết anomaly detection hay supervised classification phù hợp hơn, cần so sánh theo cùng mục tiêu, cùng dữ liệu đánh giá và cùng ngân sách vận hành.

### 12.1. Ma trận lựa chọn

| Điều kiện thực tế | Hướng ưu tiên để thử | Lý do và lưu ý |
| --- | --- | --- |
| Chưa có nhãn bất thường | Unsupervised anomaly detection | Có thể tạo thứ hạng để điều tra; chưa thể đo recall thật nếu thiếu nhãn. |
| Có tập normal sạch, bất thường mới có thể xuất hiện | Novelty detection | Học vùng bình thường và phát hiện lệch khỏi vùng đó. |
| Có nhãn hai lớp đủ đại diện | Supervised classification | Học trực tiếp ranh giới giữa lớp đã định nghĩa. |
| Có ít nhãn bất thường và nhiều dữ liệu chưa nhãn | Detector + review; thử semi-supervised/hybrid | Dùng nhãn ít để hiệu chỉnh, xác minh và bổ sung dữ liệu. |
| Nhãn trễ hoặc chỉ điều tra cảnh báo cũ | Detector và quy trình thu thập nhãn | Tránh coi chưa biết là bình thường; xử lý selection bias. |
| Cần phát hiện loại bất thường chưa từng thấy | Kết hợp novelty detection và classifier | Classifier nhận diện loại đã biết; detector có thể phát hiện lệch mới. |
| Cần xác suất rủi ro được hiệu chuẩn | Supervised classifier đã calibration hoặc mô hình xác suất phù hợp | Anomaly score thô không phải posterior probability. |

### 12.2. So sánh cùng điều kiện đánh giá

Để so sánh:

1. Xác định cùng prediction time và cùng định nghĩa bất thường.
2. Dùng cùng train/validation/test split theo thời gian hoặc nhóm phù hợp.
3. Với detector, fit theo quy tắc normal-only hoặc unsupervised đã định.
4. Với classifier, fit nhãn hợp lệ của cả hai lớp.
5. Chọn threshold trên validation theo cùng chi phí hoặc ngân sách cảnh báo.
6. Đánh giá trên test bằng PR AUC, recall, precision, FPR và metric vận hành.
7. Phân tích các loại bất thường bị bỏ sót và cảnh báo giả.

Không so sánh một detector được tune threshold bằng test với classifier được đánh giá trên test chưa đụng tới. Quy trình lựa chọn phải được tách khỏi đánh giá cuối cho cả hai.

### 12.3. Ví dụ bảng báo cáo

| Mô hình | AP test | Recall tại ngân sách | Precision tại ngân sách | Cảnh báo giả/ngày | Ghi chú |
| --- | ---: | ---: | ---: | ---: | --- |
| Isolation Forest | Chờ đo | Chờ đo | Chờ đo | Chờ đo | Fit trên normal-only hoặc tập không nhãn theo thiết kế. |
| One-Class SVM | Chờ đo | Chờ đo | Chờ đo | Chờ đo | Cần scaling và kiểm soát chi phí tính toán. |
| Logistic Regression | Chờ đo | Chờ đo | Chờ đo | Chờ đo | Fit nhãn hai lớp; có thể calibration. |
| Random Forest | Chờ đo | Chờ đo | Chờ đo | Chờ đo | Có thể học tương tác phi tuyến. |

Không điền số giả định vào bảng. Chỉ báo các giá trị sau khi chạy cùng test độc lập và cùng định nghĩa ngân sách.

## 13. Kết hợp detector và classifier

Hai cách tiếp cận có thể bổ trợ:

### 13.1. Detector để tạo ứng viên, classifier để xác minh

Quy trình:

1. Detector xếp hạng hoặc lọc những quan sát lệch khỏi hành vi bình thường.
2. Classifier dùng nhãn lịch sử để phân loại các loại rủi ro đã biết.
3. Luật nghiệp vụ bổ sung điều kiện bắt buộc hoặc ngoại lệ.
4. Chuyên gia xem xét trường hợp score cao nhưng classifier không chắc chắn.

Detector có thể tăng khả năng phát hiện novelty, còn classifier có thể tăng độ chính xác với các loại đã có nhãn.

### 13.2. Anomaly score như một feature

Có thể dùng anomaly score làm feature cho classifier, nhưng phải tạo score out-of-fold hoặc score từ detector chỉ fit trên phần train tương ứng. Nếu fit detector trên toàn bộ dữ liệu rồi tạo score cho chính các mẫu train, classifier có thể học từ score in-sample quá lạc quan.

Một quy trình an toàn hơn:

- Trong mỗi fold, fit detector trên phần train phù hợp.
- Tạo score out-of-fold cho train để huấn luyện classifier phụ.
- Fit detector cuối trên toàn bộ train hợp lệ.
- Tạo score cho validation/test bằng detector đã fit.

Nếu detector chỉ fit trên normal, cần định nghĩa rõ cách lấy normal train và đảm bảo không dùng nhãn validation/test để fit detector.

### 13.3. Human-in-the-loop

Khi nhãn ít hoặc bất thường thay đổi liên tục, chuyên gia có thể:

- Xem top-K trường hợp có score cao.
- Xác nhận bình thường/bất thường và loại bất thường.
- Ghi lý do và mức độ chắc chắn.
- Chọn thêm một số mẫu ngẫu nhiên ngoài danh sách cảnh báo để kiểm tra.
- Cập nhật tập nhãn theo chu kỳ.

Chỉ điều tra top score sẽ tạo selection bias. Một lượng mẫu ngẫu nhiên từ vùng score thấp giúp ước lượng false negatives và mở rộng độ bao phủ nhãn.

## 14. Vận hành, drift và phản hồi nhãn

Phân phối bình thường có thể thay đổi theo mùa vụ, sản phẩm, thiết bị, khu vực hoặc hành vi người dùng. Một detector học từ dữ liệu cũ có thể bắt đầu báo động giả khi hệ thống vận hành bình thường thay đổi.

### 14.1. Data drift và concept drift

- **Data drift:** phân phối đặc trưng đầu vào thay đổi.
- **Prior/label shift:** tỷ lệ lớp thay đổi.
- **Concept drift:** quan hệ giữa đặc trưng và nhãn thay đổi.

Anomaly detector có thể nhạy với data drift vì nó định nghĩa bình thường từ cấu trúc dữ liệu đã học. Supervised classifier có thể suy giảm khi tỷ lệ lớp hoặc quan hệ giữa feature và label thay đổi.

### 14.2. Theo dõi khi chưa có nhãn

Ngay cả khi nhãn trễ, có thể theo dõi:

- Phân phối anomaly score.
- Tỷ lệ cảnh báo theo ngày, thiết bị, khách hàng hoặc nhóm.
- Số điểm vượt threshold.
- Tỷ lệ dữ liệu thiếu, giá trị ngoài miền và lỗi pipeline.
- Thay đổi degree/mật độ hoặc reconstruction error tùy detector.

Các chỉ số này phát hiện thay đổi hệ thống nhưng không thay thế đánh giá precision/recall khi nhãn đã có.

### 14.3. Theo dõi sau khi có nhãn

Khi nhãn trưởng thành, cập nhật:

- Precision và recall theo cohort.
- PR AUC/average precision trên giai đoạn mới.
- False positive rate và số cảnh báo giả mỗi ngày.
- Recall theo loại bất thường.
- Độ trễ phát hiện và số sự kiện bị bỏ sót.
- Calibration nếu dùng xác suất.

Không chỉ xem metric tổng thể; một loại bất thường mới có thể bị bỏ sót dù điểm tổng vẫn ổn định.

### 14.4. Điều chỉnh threshold

Threshold có thể cần thay đổi khi ngân sách điều tra hoặc phân phối score thay đổi. Mọi điều chỉnh cần:

1. Dựa trên validation/cohort đã trưởng thành.
2. Ghi lại phiên bản model, dữ liệu và threshold.
3. Đánh giá tác động lên precision, recall và số cảnh báo.
4. Theo dõi sau triển khai.

Không tự động điều chỉnh threshold chỉ để giữ một tỷ lệ cảnh báo cố định nếu điều đó có thể che một đợt tăng bất thường thực sự.

### 14.5. Retraining và cập nhật dữ liệu

Khi retrain:

- Xác minh lại nhãn và label maturity.
- Loại bỏ feature tương lai hoặc dữ liệu rò rỉ.
- Kiểm tra tập normal có còn đại diện không.
- Dùng split theo thời gian hoặc nhóm phù hợp.
- Đánh giá model mới trên giai đoạn chưa dùng trong tuning.
- Giữ khả năng rollback nếu false positives hoặc false negatives tăng.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi anomaly score là xác suất | Diễn giải sai mức rủi ro. | Đọc đúng score; calibration chỉ khi có quy trình phù hợp. |
| Dùng accuracy cho dữ liệu bất thường hiếm | Mô hình luôn dự đoán normal vẫn có thể đạt điểm cao. | Xem PR AUC, recall, precision, FPR và precision@K. |
| Gán mọi nhãn chưa biết thành normal | Label noise và bias. | Giữ trạng thái chưa biết; xác định label maturity. |
| Fit novelty detector trên dữ liệu normal bị nhiễm nhiều bất thường | Detector học một phần bất thường như hành vi bình thường. | Làm sạch hoặc kiểm soát chất lượng tập normal; đánh giá độ nhạy. |
| Dùng supervised classifier khi nhãn chỉ bao phủ các loại cũ | Bỏ sót novelty chưa từng có trong train. | Bổ sung detector hoặc quy trình phát hiện loại mới. |
| Xem mọi điểm khác biệt là sự cố | Tạo cảnh báo giả từ mùa vụ, người dùng mới hoặc lỗi đo. | Thêm ngữ cảnh, review và phân tích nhóm. |
| Chọn threshold trên test | Test trở thành dữ liệu tuning. | Chọn threshold trên validation, test chỉ xác nhận. |
| Chỉ điều tra cảnh báo score cao | Selection bias, không biết false negatives. | Lấy mẫu ngẫu nhiên cả vùng score thấp. |
| Random split giao dịch theo dòng | Cùng người/sự kiện xuất hiện ở cả train và test. | Group/time split theo mục tiêu. |
| Dùng nhãn xảy ra sau prediction time làm feature | Leakage thời gian. | Point-in-time feature engineering. |
| Resample validation/test | Metric không phản ánh phân bố triển khai. | Resample chỉ trên fold train. |
| Chọn metric không gắn ngân sách | Điểm tốt nhưng quá nhiều cảnh báo để xử lý. | Đánh giá precision/recall tại top-K hoặc ngân sách thực. |
| Bỏ qua drift | Threshold và score mất ý nghĩa theo thời gian. | Theo dõi score, tỷ lệ cảnh báo và metric khi nhãn trưởng thành. |
| Coi contamination hoặc nu là tỷ lệ bất thường thật | Hiểu sai tham số của detector. | Xem chúng là tham số mô hình; hiệu chỉnh threshold riêng. |

## 16. Checklist chọn và đánh giá phương pháp

**Định nghĩa bài toán**

- [ ] Đã định nghĩa bất thường theo mục tiêu nghiệp vụ.
- [ ] Đã xác định đơn vị dự đoán và prediction time.
- [ ] Phân biệt outlier detection, novelty detection và supervised classification.
- [ ] Đã xác định loại bất thường mới có cần phát hiện hay không.

**Nhãn và dữ liệu**

- [ ] Nhãn bình thường, bất thường và chưa biết được phân biệt.
- [ ] Đã xác định label maturity và độ trễ xác minh.
- [ ] Tập normal đủ đại diện cho các chế độ vận hành bình thường.
- [ ] Đã kiểm tra selection bias trong quy trình điều tra.
- [ ] Feature không chứa thông tin tương lai.

**Mô hình và threshold**

- [ ] Có baseline detector phù hợp (Isolation Forest, LOF, One-Class SVM hoặc phương pháp khác).
- [ ] Có supervised baseline nếu nhãn hai lớp đủ tin cậy.
- [ ] Chiều anomaly score đã được chuẩn hóa và kiểm tra.
- [ ] Threshold được chọn trên validation theo chi phí hoặc ngân sách.
- [ ] Calibration được kiểm tra nếu dùng xác suất.

**Đánh giá**

- [ ] Split phù hợp thời gian, nhóm và sự kiện.
- [ ] Báo PR AUC/AP cùng precision, recall và FPR.
- [ ] Đánh giá top-K hoặc cảnh báo mỗi ngày nếu có giới hạn điều tra.
- [ ] Có metric theo loại bất thường và theo cohort.
- [ ] Test độc lập không tham gia tuning.

**Vận hành**

- [ ] Có quy trình human review và phản hồi nhãn.
- [ ] Có mẫu kiểm tra ngẫu nhiên ngoài vùng cảnh báo.
- [ ] Theo dõi drift, score distribution và tỷ lệ cảnh báo.
- [ ] Có quy trình retrain, versioning và rollback.

## 17. Bài tập thực hành

Các số liệu trong bài tập là **giả định để luyện tập**, không phải kết quả từ hệ thống thực tế.

### Bài A — Chọn cách tiếp cận theo nhãn

Một nền tảng có 5 triệu giao dịch mỗi ngày. Chỉ 0,05% giao dịch được xác nhận gian lận và nhãn thường đến sau 20 ngày. Hệ thống chưa có nhãn cho các kiểu gian lận mới.

1. Vì sao supervised classifier đơn thuần có thể chưa đủ?
2. Đề xuất cách kết hợp anomaly detection và classifier.
3. Nhãn chưa trưởng thành nên được xử lý thế nào?

### Bài B — Novelty hay outlier detection

Một nhà máy có dữ liệu rung động từ 50 máy. Có một tập lịch sử được kỹ sư xác nhận là vận hành bình thường; sau đó hệ thống cần phát hiện máy có hành vi mới.

1. Đây gần với outlier detection hay novelty detection?
2. Nêu hai mô hình có thể thử.
3. Vì sao cần kiểm tra normal training set theo từng loại máy?

### Bài C — Accuracy gây hiểu lầm

Trong 100.000 giao dịch có 100 giao dịch gian lận. Một mô hình dự đoán tất cả là bình thường.

1. Tính accuracy.
2. Recall gian lận là bao nhiêu?
3. Nêu ba metric khác nên xem.

### Bài D — Precision và recall

Hai mô hình trên cùng test:

| Mô hình | TP | FP | FN |
| --- | ---: | ---: | ---: |
| A | 80 | 120 | 20 |
| B | 70 | 30 | 30 |

1. Tính precision và recall của mỗi mô hình.
2. Mô hình nào phù hợp nếu chi phí điều tra cảnh báo giả rất cao?
3. Mô hình nào phù hợp nếu bỏ sót gian lận rất tốn kém?

### Bài E — Threshold cho detector

Anomaly score càng lớn càng bất thường. Trên validation normal, phân vị 98% của score là 0,72.

1. Nếu chọn threshold 0,72, tỷ lệ normal validation vượt ngưỡng xấp xỉ bao nhiêu?
2. Đây có phải FPR được bảo đảm trên test/tương lai không?
3. Nêu hai nguyên nhân khiến FPR thực tế khác.

### Bài F — Đánh giá top-K

Một nhóm chỉ điều tra được 50 cảnh báo/ngày. Trong 50 điểm có score cao nhất, 15 điểm được xác minh là bất thường.

1. Tính Precision@50.
2. Vì sao accuracy không phù hợp để mô tả năng suất điều tra?
3. Cần thêm dữ liệu nào để tính Recall@50?

### Bài G — Nhãn trễ

Giao dịch được gán nhãn gian lận trung bình sau 30 ngày. Nhóm lấy 7 ngày gần nhất làm test và coi mọi giao dịch chưa có nhãn là normal.

1. Rủi ro nào xảy ra?
2. Đề xuất label maturity window.
3. Nên chọn test cohort nào?

### Bài H — So sánh supervised và unsupervised

Isolation Forest đạt Average Precision 0,32; Logistic Regression đạt 0,41 trên cùng test. Tuy nhiên, Logistic Regression chỉ được huấn luyện trên các loại gian lận đã biết.

1. Có thể kết luận Logistic Regression luôn tốt hơn không?
2. Cần phân tích kết quả theo nhóm nào?
3. Vai trò nào vẫn có thể dành cho Isolation Forest?

### Bài I — Selection bias

Nhóm điều tra chỉ xem 1.000 giao dịch có score cao nhất mỗi ngày. Không có giao dịch score thấp nào được kiểm tra.

1. Vì sao không thể ước lượng đáng tin cậy false negative?
2. Đề xuất một chiến lược lấy mẫu kiểm tra bổ sung.
3. Nên lưu thông tin nào về quá trình chọn mẫu?

### Bài J — Kết hợp anomaly score và classifier

Một nhóm fit Isolation Forest trên toàn bộ dữ liệu train, tạo anomaly score cho chính train rồi dùng score đó làm feature cho Random Forest classifier.

1. Rủi ro nào xuất hiện?
2. Score train nên được tạo như thế nào?
3. Detector cuối được fit trên tập nào khi triển khai?

## 18. Gợi ý đáp án và tự đối chiếu

**Bài A.**

1. Nhãn rất hiếm và trễ; classifier có thể thiếu ví dụ đại diện, đồng thời không biết các kiểu gian lận mới.
2. Dùng classifier để nhận diện gian lận đã biết, detector để xếp hạng novelty và quy trình review để thu thập nhãn mới.
3. Giữ trạng thái chưa biết; chỉ dùng cohort đã đủ 20 ngày hoặc khoảng thời gian phù hợp để đánh giá nhãn hoàn chỉnh.

**Bài B.**

1. Novelty detection vì có tập normal được xác nhận và mục tiêu là phát hiện mẫu mới lệch khỏi hành vi bình thường.
2. Isolation Forest, One-Class SVM; có thể thử LOF novelty mode nếu cấu trúc lân cận phù hợp.
3. Các máy có chế độ rung động bình thường khác nhau; gộp không kiểm soát có thể báo máy hợp lệ thành bất thường.

**Bài C.**

1. Có 99.900 dự đoán đúng trên 100.000 giao dịch nên accuracy = 99,9%.
2. Recall = 0 vì không phát hiện giao dịch gian lận nào.
3. Precision/recall, F1, PR AUC/AP, FPR hoặc precision@K.

**Bài D.**

Mô hình A:

\[
Precision_A=\frac{80}{80+120}=0{,}40,
\qquad
Recall_A=\frac{80}{80+20}=0{,}80.
\]

Mô hình B:

\[
Precision_B=\frac{70}{70+30}=0{,}70,
\qquad
Recall_B=\frac{70}{70+30}=0{,}70.
\]

2. B phù hợp hơn khi chi phí cảnh báo giả cao vì precision lớn hơn.
3. A phù hợp hơn khi bỏ sót tốn kém vì recall cao hơn; cần cân nhắc số cảnh báo giả tăng.

**Bài E.**

1. Khoảng 2% normal validation có score từ phân vị 98% trở lên, tùy quy tắc xử lý ties.
2. Không. Threshold chỉ được hiệu chỉnh trên validation; phân phối test/tương lai có thể thay đổi.
3. Data drift, normal validation không đại diện, kích thước mẫu nhỏ hoặc nhiều score trùng quanh threshold.

**Bài F.**

1. Precision@50 = \(15/50=0{,}30\), tức 30%.
2. Accuracy phụ thuộc số lượng normal rất lớn và không cho biết chất lượng danh sách cảnh báo được điều tra.
3. Cần biết tổng số bất thường thực tế trong tập/ngày đánh giá đã đủ nhãn để tính số bất thường được top 50 phát hiện chia cho tổng số bất thường.

**Bài G.**

1. Nhiều giao dịch gian lận chưa có nhãn bị gán nhầm thành normal.
2. Chờ ít nhất khoảng thời gian mà phần lớn nhãn đã trưởng thành; ở đây có thể bắt đầu từ 30 ngày rồi xác minh phân phối độ trễ thực tế.
3. Chọn cohort đã qua label maturity window và giữ giai đoạn sau làm test độc lập.

**Bài H.**

1. Không. AP cao hơn chỉ phản ánh test và định nghĩa nhãn hiện có; classifier có thể bỏ sót kiểu gian lận mới.
2. Theo loại gian lận đã biết/chưa biết, thời gian, nhóm khách hàng, số tiền, kênh và cohort mới.
3. Isolation Forest có thể xếp hạng novelty, tạo feature bổ sung hoặc phát hiện nhóm khác biệt chưa có nhãn.

**Bài I.**

1. Các trường hợp score thấp không được kiểm tra nên không biết bao nhiêu bất thường bị bỏ sót.
2. Lấy mẫu ngẫu nhiên có phân tầng từ nhiều dải score, bao gồm vùng thấp và trung bình, rồi xác minh.
3. Lưu score, thời điểm, nhóm, xác suất được chọn để review, lý do chọn, kết quả và độ trễ nhãn.

**Bài J.**

1. Score in-sample được tạo từ detector đã fit trên chính các mẫu đó, có thể khác phân phối score của dữ liệu mới; classifier học một feature quá lạc quan.
2. Tạo anomaly score out-of-fold: mỗi mẫu train được chấm bởi detector không fit trên mẫu đó; chỉ sau đó mới huấn luyện classifier phụ.
3. Fit detector cuối trên toàn bộ dữ liệu train hợp lệ theo thiết kế, rồi tạo score cho validation/test/dữ liệu mới.

## 19. Ghi nhớ

- **Phát hiện bất thường** tìm điểm lệch khỏi hành vi hoặc cấu trúc bình thường; **phân loại có giám sát** học ranh giới từ nhãn của các lớp đã biết.
- Outlier detection thường tìm điểm lạ trong tập chưa gán nhãn; novelty detection học từ normal và đánh giá mẫu mới; supervised anomaly classification cần nhãn hai lớp.
- Nhãn chưa biết hoặc chưa trưởng thành không đồng nghĩa nhãn bình thường. Nhãn trễ và selection bias phải được xử lý rõ.
- Isolation Forest, LOF, One-Class SVM và reconstruction-based detection tạo anomaly score; score không tự động là xác suất bất thường.
- Supervised classifier phù hợp khi có nhãn đại diện; cần xử lý mất cân bằng, calibration và threshold theo chi phí.
- Với rare event, accuracy không đủ; cần PR AUC/AP, precision, recall, FPR, precision@K và metric theo sự kiện khi phù hợp.
- Threshold là quyết định vận hành được chọn trên validation; test chỉ xác nhận sau khi quy trình đã khóa.
- Split phải phản ánh thời gian, thực thể và sự kiện; feature không được chứa thông tin sau prediction time.
- Detector và classifier có thể kết hợp; anomaly score dùng làm feature cần được tạo out-of-fold cho dữ liệu train.
- Trong module **AI_MACHINE_LEARNING**, lựa chọn giữa anomaly detection và supervised classification phải dựa trên tình trạng nhãn, loại novelty cần phát hiện, chi phí cảnh báo và bằng chứng đánh giá ngoài mẫu.
