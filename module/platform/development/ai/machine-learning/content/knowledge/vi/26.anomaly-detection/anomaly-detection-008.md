# Đánh giá khi nhãn bất thường ít hoặc không đầy đủ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt trường hợp nhãn bất thường hiếm nhưng đầy đủ với trường hợp chỉ một phần bất thường được xác nhận và trường hợp hoàn toàn không có nhãn.
2. Chọn metric phù hợp cho dữ liệu mất cân bằng, hiểu vì sao accuracy và đôi khi cả ROC-AUC có thể tạo cảm giác quá lạc quan.
3. Đánh giá mô hình theo thứ hạng cảnh báo, ngân sách xử lý top-K và chất lượng ở ngưỡng vận hành.
4. Thiết kế quy trình kiểm tra thủ công (audit) có lấy mẫu để ước lượng tỷ lệ bất thường khi nhãn chưa đầy đủ.
5. Phân biệt metric tính trên nhãn đã biết với chất lượng thật trên toàn bộ dữ liệu chưa gán nhãn.
6. Đánh giá bất thường theo sự kiện và theo thời gian, có xét độ trễ xác nhận nhãn.
7. Chọn ngưỡng, theo dõi drift và so sánh mô hình mà không dùng tập test để điều chỉnh.

Bài thuộc chương **Phát hiện bất thường** của module **AI_MACHINE_LEARNING**. Phát hiện bất thường thường được dùng khi sự kiện hiếm, nhãn tốn công xác minh hoặc chỉ xuất hiện sau một khoảng thời gian. Trong bối cảnh đó, việc đánh giá khó hơn phân loại có nhãn đầy đủ: một mẫu chưa bị gắn nhãn bất thường không đồng nghĩa chắc chắn là bình thường. Cần xác định rõ mức độ đầy đủ của nhãn trước khi chọn metric và diễn giải kết quả.

## 1. Ba tình huống nhãn cần phân biệt

Trước khi đánh giá, hãy trả lời câu hỏi: **nhãn âm có thực sự xác nhận mẫu bình thường hay chỉ có nghĩa là chưa biết?**

| Tình huống | Ý nghĩa dữ liệu | Có thể dùng metric phân loại chuẩn? |
|---|---|---|
| Nhãn hiếm nhưng đầy đủ | Mọi mẫu trong tập đánh giá đã được xác minh; bất thường rất ít | Có. Dùng precision, recall, PR curve, ROC-AUC và metric phù hợp khác |
| Nhãn dương chưa đầy đủ | Một số bất thường đã được xác nhận, phần còn lại chưa được kiểm tra | Chỉ tính metric trên tập đã xác minh; không coi mẫu chưa xác minh là âm |
| Không có nhãn hoặc gần như không có | Không biết mẫu nào thực sự bất thường | Không thể tính precision/recall thật trực tiếp; cần audit, kiểm tra chuyên gia và proxy khác |

### Nhãn hiếm không đồng nghĩa nhãn thiếu

Giả sử có 100.000 giao dịch, trong đó 200 giao dịch gian lận và toàn bộ trạng thái đã được xác minh. Tỷ lệ dương là 0,2%, nhưng nhãn vẫn đầy đủ. Ta có thể tính metric chuẩn trên tập test độc lập, dù cần chú ý độ bất định do số mẫu dương nhỏ.

Ngược lại, nếu chỉ 50 giao dịch gian lận được đội điều tra xác nhận, còn 99.950 giao dịch chưa được kiểm tra, thì các mẫu chưa kiểm tra là **unlabeled** (chưa biết), không phải negative đã xác minh. Tính precision/recall bằng cách gán tất cả chúng thành bình thường sẽ làm kết quả sai lệch.

## 2. Vì sao accuracy dễ gây hiểu lầm?

Khi bất thường rất hiếm, mô hình dự đoán mọi mẫu là bình thường có thể đạt accuracy rất cao.

Ví dụ:

- Tổng số giao dịch: 100.000.
- Giao dịch bất thường: 100.
- Giao dịch bình thường: 99.900.
- Mô hình dự đoán tất cả là bình thường.

Accuracy là:

\[
\frac{99.900}{100.000}=99,9\%.
\]

Nhưng recall bất thường bằng 0 vì mô hình không phát hiện được bất kỳ trường hợp nào.

Do đó, accuracy không nên là metric duy nhất cho anomaly detection. Cần chọn metric phản ánh khả năng tìm ra sự kiện hiếm và chi phí xử lý cảnh báo.

## 3. Precision, recall và F1

Khi nhãn đánh giá đầy đủ:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

Trong đó:

- \(TP\): bất thường được phát hiện đúng.
- \(FP\): cảnh báo nhầm mẫu bình thường.
- \(FN\): bất thường bị bỏ sót.

F1 là trung bình điều hòa của precision và recall:

\[
F1=2\frac{\operatorname{Precision}\times\operatorname{Recall}}
{\operatorname{Precision}+\operatorname{Recall}}.
\]

F1 hữu ích khi cần cân bằng precision và recall, nhưng không phản ánh trực tiếp chi phí nghiệp vụ. Nếu bỏ sót một sự cố nghiêm trọng đắt hơn nhiều so với một cảnh báo nhầm, có thể cần ưu tiên recall hoặc dùng hàm chi phí.

### Không tính metric trên nhãn chưa xác minh như thể là nhãn âm

Nếu chỉ một phần mẫu được xác minh, precision và recall tính trên phần đó là metric của **tập đã xác minh**. Chúng không tự động đại diện cho toàn bộ luồng dữ liệu. Cần ghi rõ mẫu được xác minh được chọn theo cách nào và tỷ lệ nhãn bao phủ là bao nhiêu.

## 4. PR curve và Average Precision

Với dữ liệu mất cân bằng mạnh, Precision–Recall (PR) curve thường hữu ích hơn ROC curve để xem chất lượng phát hiện lớp dương hiếm.

PR curve biểu diễn precision và recall ở nhiều ngưỡng score. Nó trả lời câu hỏi: khi tăng độ bao phủ bất thường, ta phải chấp nhận bao nhiêu cảnh báo nhầm?

**Average Precision (AP)** tổng hợp precision theo các mức recall. Trong scikit-learn, hàm **average_precision_score** tính AP theo cách cộng có trọng số theo mức tăng recall; AP không hoàn toàn giống diện tích hình học tính bằng quy tắc hình thang trên PR curve.

### Đường cơ sở của PR

Nếu tập đánh giá có tỷ lệ bất thường \(\pi\), một bộ xếp hạng ngẫu nhiên có precision kỳ vọng gần \(\pi\). Vì vậy:

- Tỷ lệ bất thường 0,2% thì đường cơ sở precision của xếp hạng ngẫu nhiên xấp xỉ 0,2%.
- AP 5% có thể là cải thiện lớn so với baseline 0,2%, nhưng vẫn có thể chưa đủ tốt cho ngân sách điều tra.
- AP phụ thuộc prevalence (tỷ lệ dương), nên khi test được lấy mẫu hoặc cân bằng nhân tạo, cần diễn giải theo prevalence của tập đó.

### Khi nào AP không đáng tin?

- Tập test chỉ có rất ít bất thường được xác minh.
- Các mẫu dương được lấy theo quy tắc khác với phân bố triển khai.
- Nhãn dương chỉ là những trường hợp dễ phát hiện hoặc đã bị hệ thống cũ chọn ra.
- Một sự kiện tạo ra nhiều dòng tương quan và bị chia qua train/test.

Trong các trường hợp này, cần báo số lượng mẫu dương, cách lấy mẫu, khoảng bất định và cách thu thập nhãn, không chỉ đưa một con số AP.

## 5. ROC-AUC vẫn hữu ích nhưng cần đọc đúng

ROC curve biểu diễn true positive rate theo false positive rate ở nhiều ngưỡng. ROC-AUC đo khả năng xếp một mẫu dương cao hơn một mẫu âm được chọn ngẫu nhiên.

ROC-AUC có thể hữu ích khi muốn đánh giá thứ hạng tổng thể và nhãn test đầy đủ. Tuy nhiên, khi lớp âm áp đảo, false positive rate thấp vẫn có thể tương ứng với số cảnh báo nhầm rất lớn.

Ví dụ với 1.000.000 giao dịch, có 1.000 bất thường và 999.000 bình thường:

- False positive rate 0,1% tạo khoảng 999 cảnh báo nhầm.
- Nếu recall là 80%, mô hình phát hiện 800 bất thường.
- Precision xấp xỉ \(800/(800+999)\), chỉ khoảng 44,5%.

Vì vậy, ROC-AUC cao không đảm bảo precision ở ngưỡng vận hành đủ tốt. Hãy xem PR curve, số cảnh báo mỗi ngày và precision@K cùng với ROC-AUC.

## 6. Precision@K và ngân sách cảnh báo

Trong nhiều hệ thống, nhóm vận hành chỉ có thể xem xét \(K\) cảnh báo mỗi ngày. Khi đó, câu hỏi thực tế là: **trong K cảnh báo được xếp hạng cao nhất, có bao nhiêu trường hợp thực sự bất thường?**

\[
\operatorname{Precision@K}
=\frac{\text{số bất thường trong top K}}{K}.
\]

Nếu nhãn đầy đủ, Precision@K đo trực tiếp tỷ lệ cảnh báo đúng trong ngân sách xử lý.

Ví dụ:

- Hệ thống phát ra top 100 giao dịch có score cao nhất.
- 35 giao dịch trong số đó được xác minh là gian lận.
- Precision@100 = 35%.

Metric này dễ chuyển thành kế hoạch vận hành: nếu nhóm chỉ điều tra được 100 trường hợp mỗi ngày, có thể so sánh các mô hình theo số bất thường được tìm thấy trong 100 cảnh báo.

### Khi nhãn không đầy đủ

Nếu chỉ những giao dịch đã bị hệ thống cũ gắn cờ mới được điều tra, số trường hợp dương đã biết trong top-K chỉ là **known-positive hits@K**. Nó không phải precision thật, vì những mẫu chưa được điều tra có thể còn bất thường.

Hãy ghi rõ tên metric và phạm vi nhãn, ví dụ:

- Known-positive hits@100: 18.
- Confirmed-label hit rate@100: 18%.
- Precision@100 trên tập đã được xác minh đầy đủ: chỉ dùng tên này khi mọi mẫu top-K đều đã được xác minh.

## 7. Recall tại ngân sách cảnh báo

Khi nhãn đầy đủ, có thể tính:

\[
\operatorname{Recall@K}
=\frac{\text{số bất thường trong top K}}
{\text{tổng số bất thường trong tập đánh giá}}.
\]

Metric này trả lời: với ngân sách K cảnh báo, hệ thống tìm được bao nhiêu phần trăm bất thường?

Nếu nhãn chỉ bao phủ một phần, có thể tính tỷ lệ known-positive được tìm thấy trong top-K, nhưng không được gọi đó là recall thật trên toàn bộ dữ liệu. Bất thường chưa xác minh ngoài top-K chưa được đếm.

### Chọn K theo năng lực vận hành

K có thể được xác định từ:

- Số chuyên viên có thể xử lý mỗi ca.
- Thời gian điều tra trung bình.
- Ngân sách xử lý mỗi ngày/tuần.
- Mức nghiêm trọng của từng loại bất thường.
- Yêu cầu SLA phát hiện.

Nên báo kết quả ở nhiều mức K, chẳng hạn 20, 50, 100 và 500, thay vì chỉ chọn một K thuận lợi cho mô hình.

## 8. Ngưỡng score và điểm vận hành

Anomaly detector thường trả về score thay vì nhãn 0/1. Ngưỡng \(t\) biến score thành cảnh báo:

\[
\hat y_i=
\begin{cases}
1,&s_i\ge t,\\
0,&s_i<t.
\end{cases}
\]

Quy ước này giả định score càng lớn càng bất thường. Một số estimator trả score càng nhỏ càng bất thường; cần chuẩn hóa hướng score trước khi so sánh.

### Chọn ngưỡng theo mục tiêu

- **Ngân sách cố định:** chọn top-K score mỗi ngày hoặc mỗi batch.
- **Precision tối thiểu:** chọn ngưỡng đạt precision validation mục tiêu khi nhãn đủ đầy.
- **Recall tối thiểu:** chọn ngưỡng có recall validation đáp ứng yêu cầu.
- **Chi phí kỳ vọng:** chọn ngưỡng giảm tổng chi phí false positive và false negative.
- **Tỷ lệ cảnh báo:** giới hạn phần trăm mẫu được chuyển cho người kiểm tra.

Nếu nhãn không đầy đủ, precision/recall validation không phản ánh đầy đủ toàn bộ luồng. Khi đó, cần audit mẫu chưa được gắn nhãn hoặc dùng một tiêu chí vận hành có kiểm chứng.

## 9. Chuẩn hóa hướng anomaly score

Các thuật toán khác nhau có quy ước score khác nhau:

| Estimator | Hàm/thuộc tính thường gặp trong scikit-learn | Hướng thường gặp |
|---|---|---|
| IsolationForest | decision_function, score_samples | Giá trị thấp/âm hơn thường bất thường hơn |
| LocalOutlierFactor | negative_outlier_factor_; decision_function khi novelty=True | Giá trị thấp hơn thường bất thường hơn |
| OneClassSVM | decision_function | Giá trị âm thường nằm ngoài vùng inlier |
| Estimator tùy biến | Theo định nghĩa triển khai | Phải kiểm tra bằng ví dụ và tài liệu của estimator |

Để thống nhất thứ hạng, có thể định nghĩa:

\[
s_{\text{anomaly}}=-s_{\text{inlier}}
\]

nếu estimator gốc có score cao hơn cho inlier. Không nên giả định mọi hàm score_samples đều cùng hướng; hãy kiểm tra tài liệu của phiên bản và xác minh bằng các mẫu đã biết.

## 10. Khi chỉ có nhãn dương đã xác nhận: positive–unlabeled

Trong nhiều bài toán, dữ liệu có:

- **P:** mẫu bất thường đã xác nhận.
- **U:** mẫu chưa có nhãn, có thể gồm cả bất thường chưa phát hiện và mẫu bình thường.

Đây là bối cảnh positive–unlabeled (PU). Không thể xem U như negative mà không có giả định bổ sung.

### Vì sao metric thông thường bị lệch?

Giả sử mô hình xếp hạng các mẫu có bất thường thật lên đầu, nhưng phần lớn mẫu đó chưa từng được điều tra. Khi tính precision bằng cách coi mọi U là âm:

- Các bất thường thật trong U bị tính thành false positive.
- Precision bị đánh giá thấp hơn thực tế nếu nhãn dương đã xác nhận là đúng.
- Recall trên tập P chỉ đo tỷ lệ phát hiện lại các ca đã biết, không phải recall trên tất cả bất thường.

Tuy nhiên, nhãn P cũng có thể thiên lệch: các ca nghiêm trọng hoặc dễ phát hiện thường được xác nhận nhiều hơn. Vì vậy, metric trên P và U không tự động cho phép suy ra chất lượng tổng thể.

### Những gì có thể báo cáo an toàn

- Số lượng known positives được phát hiện.
- Tỷ lệ known positives nằm trong top-K.
- Phân bố anomaly score của P so với U.
- Kết quả trên tập con đã được xác minh đầy đủ.
- Kết quả audit ngẫu nhiên hoặc có xác suất lấy mẫu đã biết.

Không gọi tỷ lệ P trong top-K là precision thật nếu các mẫu còn lại chưa được xác minh.

## 11. Audit thủ công để ước lượng chất lượng thật

Khi nhãn thiếu, một cách thực tế là lấy mẫu các giao dịch/sự kiện để chuyên gia xác minh. Điều quan trọng là cách chọn mẫu phải được ghi lại.

### Hai cách audit

**Audit top-score:** lấy các mẫu score cao nhất để tìm hiểu chất lượng cảnh báo và phát hiện các ca nghiêm trọng. Cách này hữu ích cho vận hành nhưng không đại diện cho toàn bộ dữ liệu; không thể dùng riêng nó để ước lượng tỷ lệ bất thường toàn hệ thống.

**Audit xác suất:** lấy mẫu ngẫu nhiên hoặc phân tầng từ toàn bộ luồng, với xác suất được chọn đã biết. Cách này cho phép ước lượng tỷ lệ bất thường và chất lượng của một chính sách cảnh báo.

### Lấy mẫu phân tầng theo score

Có thể chia score thành các dải:

- Top 0,1%.
- 0,1–1%.
- 1–5%.
- 5–20%.
- Phần còn lại.

Lấy một số mẫu trong mỗi dải, xác minh thủ công và ghi lại:

- Tổng số mẫu trong tầng.
- Số mẫu được chọn audit.
- Xác suất chọn mỗi mẫu.
- Số bất thường xác nhận.
- Mức độ đồng thuận giữa người đánh giá.

Lấy mẫu nhiều ở vùng score cao giúp đánh giá cảnh báo; vẫn cần lấy mẫu vùng score thấp để ước lượng số bất thường bị bỏ sót.

### Ước lượng có trọng số

Gọi \(\pi_i\) là xác suất mẫu \(i\) được chọn audit và \(y_i\in\{0,1\}\) là kết quả xác minh. Ước lượng Horvitz–Thompson cho tổng số bất thường trong quần thể là:

\[
\widehat{N}_{A}=\sum_{i\in S}\frac{y_i}{\pi_i},
\]

trong đó \(S\) là tập mẫu được audit.

Nếu \(a_i=1\) khi mẫu thuộc vùng được hệ thống cảnh báo, tổng số bất thường ước lượng trong vùng cảnh báo là:

\[
\widehat{TP}=\sum_{i\in S}\frac{a_i y_i}{\pi_i}.
\]

Nếu biết tổng số cảnh báo \(N_{\text{alert}}\) trên toàn bộ quần thể:

\[
\widehat{\operatorname{Precision}}
=\frac{\widehat{TP}}{N_{\text{alert}}},
\qquad
\widehat{\operatorname{Recall}}
=\frac{\widehat{TP}}{\widehat{N}_{A}}.
\]

Các ước lượng này dựa trên thiết kế lấy mẫu xác suất và nhãn audit đủ chính xác. Cần tính khoảng tin cậy theo thiết kế lấy mẫu (ví dụ bootstrap phân tầng hoặc phương pháp survey sampling); không nên chỉ báo một ước lượng điểm.

## 12. Ví dụ Python: ước lượng từ audit phân tầng

Ví dụ dưới giả định:

- Có toàn bộ score và cờ cảnh báo cho quần thể.
- Chỉ một mẫu con được audit.
- Xác suất chọn từng mẫu \(\pi_i\) đã được lưu.
- Nhãn audit đã được chuyên gia xác minh.

~~~python
import numpy as np

# Các mảng sau chỉ chứa những dòng đã được audit.
# audit_is_anomaly: nhãn chuyên gia, 1 = bất thường, 0 = bình thường.
# audit_is_alert: mẫu đó có thuộc vùng cảnh báo hay không.
# inclusion_probability: xác suất mẫu được chọn audit.

audit_is_anomaly = np.asarray(audit_is_anomaly, dtype=int)
audit_is_alert = np.asarray(audit_is_alert, dtype=bool)
inclusion_probability = np.asarray(
    inclusion_probability, dtype=float
)

if np.any(inclusion_probability <= 0) or np.any(
    inclusion_probability > 1
):
    raise ValueError("Inclusion probabilities must be in (0, 1].")

weights = 1.0 / inclusion_probability

estimated_total_anomalies = np.sum(
    weights * audit_is_anomaly
)
estimated_alert_anomalies = np.sum(
    weights * audit_is_anomaly * audit_is_alert
)

# Số cảnh báo trong toàn bộ quần thể, không chỉ trong mẫu audit.
total_alerts_in_population = int(total_alerts_in_population)

estimated_precision = (
    estimated_alert_anomalies / total_alerts_in_population
    if total_alerts_in_population > 0
    else np.nan
)
estimated_recall = (
    estimated_alert_anomalies / estimated_total_anomalies
    if estimated_total_anomalies > 0
    else np.nan
)

print("Estimated anomalies:", estimated_total_anomalies)
print("Estimated anomalies in alerts:", estimated_alert_anomalies)
print("Estimated precision:", estimated_precision)
print("Estimated recall:", estimated_recall)
~~~

Đây là ước lượng dựa trên thiết kế audit, không phải metric trực tiếp từ toàn bộ nhãn. Trong triển khai thật, cần tính phương sai/khoảng tin cậy theo tầng lấy mẫu, xử lý trường hợp reviewer không thống nhất và đảm bảo mỗi tầng có xác suất được chọn dương.

## 13. Nhãn đến trễ và thời gian trưởng thành của nhãn

Một sự kiện bất thường có thể chỉ được xác nhận sau vài ngày hoặc vài tuần. Ví dụ:

- Giao dịch bị chargeback sau 30 ngày.
- Sự cố hệ thống chỉ được xác nhận sau điều tra.
- Tài khoản bị đánh cắp chỉ được báo cáo khi người dùng phát hiện.

Nếu đánh giá quá sớm, các mẫu chưa có kết quả có thể bị xem nhầm là bình thường. Đây là **label maturity** (độ trưởng thành của nhãn).

### Cách thiết kế temporal evaluation

1. Chọn mốc thời gian phát sinh sự kiện.
2. Xác định cửa sổ chờ nhãn, ví dụ 30 ngày.
3. Chỉ dùng các cohort đã đi qua đủ cửa sổ này để đánh giá.
4. Dùng dữ liệu trước mốc cắt để train và dữ liệu sau mốc cắt để validation/test.
5. Không dùng thông tin phát sinh sau thời điểm dự đoán làm feature.

Nếu một cohort chưa đủ thời gian để nhãn trưởng thành, hãy đánh dấu là pending/censored thay vì negative.

## 14. Đánh giá theo sự kiện thay vì từng dòng

Trong dữ liệu chuỗi thời gian, một sự kiện bất thường có thể tạo ra hàng trăm điểm liên tiếp. Đánh giá từng timestamp có thể:

- Phạt nhiều false negative dù hệ thống đã cảnh báo một lần trong sự kiện.
- Tính một sự kiện thành rất nhiều true positive nếu mọi timestamp đều được gắn nhãn.
- Không phản ánh độ trễ phát hiện hoặc số lần cảnh báo lặp.

### Event-level precision và recall

Trước khi tính, cần định nghĩa:

- Một sự kiện bất thường bắt đầu/kết thúc ở đâu.
- Cửa sổ dung sai cho phép cảnh báo sớm hoặc muộn bao lâu.
- Một cảnh báo có thể ghép với tối đa bao nhiêu sự kiện.
- Các cảnh báo lặp trong cùng sự kiện được gộp như thế nào.

Sau khi ghép cảnh báo với sự kiện theo quy tắc đã định, có thể tính:

\[
\operatorname{Event\ Recall}
=\frac{\text{số sự kiện được phát hiện}}
{\text{tổng số sự kiện đã xác minh}},
\]

\[
\operatorname{Event\ Precision}
=\frac{\text{số cảnh báo ghép đúng sự kiện}}
{\text{tổng số cảnh báo sau khi gộp}}.
\]

Nên báo thêm detection delay (thời gian từ lúc sự kiện bắt đầu đến lúc cảnh báo đầu tiên), số cảnh báo lặp và số cảnh báo trên một đơn vị thời gian.

## 15. Không có nhãn: đánh giá bằng nhiều nguồn bằng chứng

Khi không có nhãn đáng tin cậy, không thể tính precision/recall thật chỉ từ anomaly score. Cần kết hợp các cách đánh giá khác nhau:

### Kiểm tra chuyên gia

- Xem top-score và các vùng score khác nhau.
- Yêu cầu chuyên gia phân loại nguyên nhân và mức nghiêm trọng.
- Ghi nhận trường hợp bất thường mới, false alarm và trường hợp chưa đủ thông tin.
- Dùng hướng dẫn gán nhãn nhất quán và kiểm tra đồng thuận giữa người đánh giá.

### Kiểm tra độ ổn định

- Huấn luyện với nhiều seed hoặc nhiều mẫu train.
- So sánh mức chồng lấp top-K giữa các lần chạy.
- Kiểm tra score có thay đổi mạnh khi perturbation nhỏ không.
- Theo dõi độ ổn định theo thời gian và theo nhóm dữ liệu.

Độ ổn định cao không chứng minh mô hình tìm đúng bất thường; nó chỉ cho biết kết quả ít phụ thuộc vào một lần chạy.

### Kiểm tra synthetic anomalies

Có thể tạo bất thường nhân tạo như:

- Giá trị vượt miền hợp lệ.
- Tần suất sự kiện tăng đột ngột.
- Hoán đổi hoặc kết hợp đặc trưng không tương thích.
- Mẫu có cấu trúc khác rõ so với dữ liệu nền.

Synthetic anomalies giúp kiểm tra khả năng phát hiện một số dạng lỗi đã định nghĩa. Chúng không đại diện đầy đủ cho bất thường thực tế và không nên được dùng như ground truth thay thế.

### Kiểm tra tác động downstream

Nếu hệ thống phát hiện bất thường để giảm gian lận, thời gian gián đoạn hoặc lỗi vận hành, có thể chạy thử có kiểm soát và đo:

- Thời gian phát hiện.
- Số sự cố được xác nhận.
- Tỷ lệ cảnh báo được xử lý.
- Chi phí điều tra.
- Thiệt hại hoặc thời gian gián đoạn tránh được.

Kết quả cần có đối chứng hoặc baseline để tránh quy toàn bộ thay đổi cho mô hình.

## 16. So sánh mô hình khi nhãn không đầy đủ

Khi không có ground truth đầy đủ, nên so sánh theo một bộ bằng chứng thống nhất:

| Góc nhìn | Câu hỏi |
|---|---|
| Known-positive retrieval | Mô hình tìm lại được bao nhiêu ca bất thường đã xác nhận? |
| Top-K audit | Trong ngân sách điều tra, chuyên gia xác nhận bao nhiêu trường hợp? |
| Random audit | Tỷ lệ bất thường ước lượng trong toàn bộ luồng là bao nhiêu? |
| Score stability | Thứ hạng cảnh báo có ổn định qua seed/cohort không? |
| Drift | Score và tỷ lệ cảnh báo có thay đổi theo thời gian không? |
| Operational cost | Có bao nhiêu cảnh báo, thời gian xử lý và false alarm? |
| Synthetic challenge | Mô hình có phát hiện các kiểu bất thường nhân tạo đã định nghĩa không? |
| Downstream outcome | Thử nghiệm có cải thiện kết quả nghiệp vụ so với baseline không? |

Không nên gộp các chỉ số này thành một điểm duy nhất nếu chưa xác định cách quy đổi và giả định. Hãy báo từng bằng chứng, phạm vi áp dụng và giới hạn.

## 17. Thiết kế train, validation và test

Một quy trình đánh giá tốt cần tách rõ:

- **Train:** học scaler, encoder, mô hình phát hiện và các tham số.
- **Validation:** chọn mô hình, số chiều, ngưỡng, ngân sách top-K và chính sách cảnh báo.
- **Test:** đánh giá cuối trên dữ liệu độc lập sau khi đã khóa quyết định.

### Với dữ liệu theo thời gian

- Train trên giai đoạn cũ.
- Validation trên giai đoạn tiếp theo.
- Test trên giai đoạn mới hơn.
- Chờ nhãn của từng giai đoạn trưởng thành đủ lâu.

### Với dữ liệu theo người dùng/thiết bị

Nếu nhiều dòng thuộc cùng một tài khoản, thiết bị hoặc máy chủ, random split theo dòng có thể làm cùng một thực thể xuất hiện ở cả train và test. Dùng group split nếu mục tiêu là tổng quát hóa sang thực thể mới.

### Tránh chọn ngưỡng trên test

Nếu thử nhiều threshold trên test rồi báo threshold tốt nhất, test đã trở thành validation. Chọn threshold trên validation, khóa chính sách, rồi mới đánh giá test.

## 18. Ví dụ Python: đánh giá khi nhãn test đầy đủ nhưng hiếm

Ví dụ này chỉ phù hợp khi mọi mẫu trong tập test đã được xác minh. Score đầu vào phải được chuẩn hóa để giá trị lớn hơn nghĩa là bất thường hơn.

~~~python
import numpy as np
from sklearn.metrics import (
    average_precision_score,
    precision_recall_curve,
    roc_auc_score,
    precision_score,
    recall_score,
    f1_score,
)

# y_test: 1 = bất thường, 0 = bình thường; nhãn đã đầy đủ.
# anomaly_score: score càng lớn càng bất thường.

prevalence = np.mean(y_test)
ap = average_precision_score(y_test, anomaly_score)
roc_auc = roc_auc_score(y_test, anomaly_score)

precision, recall, thresholds = precision_recall_curve(
    y_test, anomaly_score
)

print("Test prevalence:", prevalence)
print("Average precision:", ap)
print("Random-ranking PR baseline:", prevalence)
print("ROC-AUC:", roc_auc)

# Ví dụ chọn threshold theo recall mục tiêu trên validation,
# không chọn trực tiếp trên test.
precision_valid, recall_valid, thresholds_valid = (
    precision_recall_curve(y_valid, anomaly_score_valid)
)
target_recall = 0.80
eligible = np.flatnonzero(recall_valid[:-1] >= target_recall)

if len(eligible) == 0:
    raise ValueError("Validation cannot reach the target recall.")

# thresholds tăng dần; chọn ngưỡng lớn nhất vẫn đạt recall mục tiêu.
chosen_index = eligible[-1]
threshold = thresholds_valid[chosen_index]

test_prediction = (anomaly_score_test >= threshold).astype(int)
print("Locked threshold:", threshold)
print("Test precision:", precision_score(y_test, test_prediction))
print("Test recall:", recall_score(y_test, test_prediction))
print("Test F1:", f1_score(y_test, test_prediction))
~~~

Trong ví dụ thực tế, cần dùng một tập validation riêng để chọn threshold và một test độc lập. Các biến test score phải đến từ mô hình đã fit trên train; không được fit lại hoặc điều chỉnh mô hình dựa trên test.

## 19. Ví dụ Python: top-K và known-positive hits

Nếu chỉ có nhãn dương đã xác nhận, có thể báo số known positives trong top-K mà không gọi đó là precision thật.

~~~python
import numpy as np

def known_positive_hits_at_k(
    anomaly_score,
    known_positive,
    k,
):
    anomaly_score = np.asarray(anomaly_score)
    known_positive = np.asarray(known_positive, dtype=bool)

    if len(anomaly_score) != len(known_positive):
        raise ValueError("Scores and labels must have equal length.")
    if k <= 0:
        raise ValueError("k must be positive.")

    k = min(k, len(anomaly_score))
    top_indices = np.argsort(anomaly_score)[::-1][:k]
    hits = int(known_positive[top_indices].sum())

    return {
        "k": k,
        "known_positive_hits": hits,
        "known_positive_hit_rate": hits / k,
    }

result = known_positive_hits_at_k(
    anomaly_score=scores,
    known_positive=confirmed_anomaly_labels,
    k=100,
)
print(result)
~~~

Hàm này chỉ đo số nhãn dương đã biết trong top-K. Những mẫu chưa được xác minh không được coi là âm; do đó known_positive_hit_rate không phải precision thật. Muốn ước lượng precision cần audit có thiết kế lấy mẫu phù hợp.

## 20. Khoảng tin cậy và độ bất định

Khi bất thường rất hiếm, chỉ vài mẫu dương thay đổi có thể làm precision, recall hoặc AP biến động lớn. Nên báo:

- Số mẫu và số bất thường đã xác minh.
- Prevalence trong tập đánh giá.
- Khoảng tin cậy cho metric chính.
- Độ biến thiên qua nhiều thời điểm hoặc fold.
- Cách bootstrap phù hợp với đơn vị độc lập.

Nếu nhiều dòng thuộc cùng một người dùng hoặc cùng một sự cố, bootstrap từng dòng có thể đánh giá thấp độ bất định. Hãy bootstrap theo group hoặc theo sự kiện/thời gian tùy đơn vị lấy mẫu độc lập.

Với audit phân tầng, cần giữ cấu trúc tầng và xác suất lấy mẫu trong tính phương sai. Không dùng bootstrap đơn giản trên mẫu audit nếu thiết kế lấy mẫu không đồng nhất.

## 21. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Dùng accuracy làm metric chính | Dự đoán toàn bộ bình thường vẫn có thể đạt accuracy rất cao | Dùng PR/AP, recall, precision@K và chi phí |
| Gọi mẫu chưa xác minh là negative | Làm sai confusion matrix và metric | Phân biệt negative đã xác minh với unlabeled |
| Gọi known-positive hit rate là precision | Bỏ qua bất thường chưa được gắn nhãn trong top-K | Ghi rõ metric trên nhãn đã biết hoặc audit |
| Chỉ dùng ROC-AUC | Không phản ánh trực tiếp số cảnh báo nhầm khi prevalence thấp | Báo PR curve, AP, precision@K và alert volume |
| Audit chỉ top-score rồi ước lượng prevalence toàn hệ thống | Mẫu không đại diện cho phần còn lại | Có audit xác suất ở nhiều dải score |
| Không lưu xác suất lấy mẫu | Không thể hiệu chỉnh ước lượng theo thiết kế | Lưu inclusion probability cho từng tầng/mẫu |
| Đánh giá cohort chưa đủ thời gian có nhãn | Nhãn đến trễ bị coi là âm | Dùng label maturity và đánh dấu pending |
| Chia ngẫu nhiên chuỗi sự kiện theo dòng | Rò rỉ thực thể/sự kiện giữa train và test | Group split hoặc time split |
| Chọn threshold trên test | Làm test mất tính độc lập | Chọn threshold trên validation |
| Dùng synthetic anomalies làm ground truth | Dạng giả lập có thể không giống bất thường thật | Dùng như stress test bổ sung |
| Không kiểm tra hướng score | Xếp hạng ngược inlier/anomaly | Chuẩn hóa hướng score và xác minh bằng mẫu biết trước |
| Chỉ báo metric điểm | Che giấu bất định khi số positive nhỏ | Báo số mẫu, khoảng tin cậy và độ ổn định |

## 22. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Nhãn hiếm hay nhãn thiếu?

Một hệ thống có 500.000 giao dịch. Có 300 giao dịch gian lận đã được xác minh và mọi giao dịch còn lại cũng đã được xác minh là bình thường.

1. Đây là trường hợp nhãn hiếm hay nhãn thiếu?
2. Có thể tính precision, recall và AP trên test độc lập không?
3. Vì sao vẫn cần báo khoảng tin cậy?

### Bài 2 — Positive–unlabeled

Một hệ thống chỉ điều tra 100 giao dịch có score cao. 60 trường hợp được xác nhận gian lận; 40 trường hợp còn lại bình thường. Các giao dịch không được điều tra chưa có nhãn.

1. Có thể gọi precision của top-100 là 60% không?
2. Có thể tính recall thật không?
3. Cần bổ sung loại audit nào?

### Bài 3 — ROC và PR

Một mô hình có ROC-AUC 0,99 trên tập có 0,1% bất thường. Vì sao kết quả này chưa đủ để quyết định triển khai? Nêu ít nhất ba metric hoặc số đo cần xem thêm.

### Bài 4 — Ngân sách cảnh báo

Nhóm vận hành xử lý tối đa 50 cảnh báo/ngày. Có nhãn đầy đủ cho một giai đoạn test. Hãy đề xuất metric chính và cách chọn chính sách top-K.

### Bài 5 — Audit phân tầng

Một luồng có ba tầng score với số mẫu lần lượt là 1.000, 9.000 và 90.000. Nhóm audit 100, 300 và 900 mẫu tương ứng.

1. Xác suất lấy mẫu trong mỗi tầng là bao nhiêu?
2. Vì sao không thể lấy tỷ lệ bất thường gộp từ 1.300 mẫu audit mà bỏ qua trọng số?
3. Cần lưu thông tin nào để ước lượng tổng số bất thường?

### Bài 6 — Nhãn đến trễ

Gian lận có thể chỉ được xác nhận sau 45 ngày. Một nhóm đánh giá các giao dịch mới phát sinh 10 ngày trước và xem giao dịch chưa xác nhận là bình thường. Vấn đề là gì và nên thiết kế lại cohort ra sao?

### Gợi ý tự đối chiếu

1. Đây là nhãn hiếm nhưng đầy đủ. Có thể tính metric chuẩn trên test độc lập. Khoảng tin cậy cần thiết vì chỉ có 300 positive; vài mẫu thay đổi có thể làm recall/AP thay đổi đáng kể.
2. Không thể khẳng định top-100 có precision 60% nếu 40 trường hợp còn lại chưa được xác minh là bình thường. 60% chỉ là tỷ lệ known-positive/confirmed hit trên các nhãn đã biết. Recall thật cũng chưa tính được vì chưa biết tổng bất thường trong phần unlabeled. Cần audit xác suất cả vùng score thấp và vùng score cao.
3. ROC-AUC không cho biết precision ở ngân sách cảnh báo. Xem AP/PR curve, precision@K, số false alerts ở ngưỡng vận hành, recall và khoảng tin cậy.
4. Dùng Precision@50 và Recall@50 trên test đã xác minh; chọn chính sách top-50 bằng validation. Báo số bất thường được tìm thấy, số cảnh báo nhầm và độ ổn định qua nhiều giai đoạn.
5. Xác suất lần lượt là 100/1.000=0,1; 300/9.000≈0,0333; 900/90.000=0,01. Mẫu được lấy với tỷ lệ khác nhau nên mẫu audit gộp không đại diện trực tiếp cho toàn luồng. Lưu tầng, tổng số mẫu tầng, số được chọn, inclusion probability và kết quả xác minh.
6. Cohort mới chưa đủ label maturity; giao dịch chưa xác nhận là pending/censored chứ không phải negative. Chỉ đánh giá cohort đã qua ít nhất 45 ngày hoặc thời hạn xác nhận được định nghĩa, đồng thời giữ thứ tự thời gian train/validation/test.

## 23. Checklist đánh giá anomaly detection khi nhãn thiếu

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Trạng thái nhãn | Nhãn âm đã xác minh hay chỉ là chưa được kiểm tra? |
| Coverage | Bao nhiêu phần trăm dữ liệu đã được xác minh? |
| Selection bias | Mẫu được gắn nhãn có được chọn bởi hệ thống cũ hoặc chuyên gia không? |
| Metric | AP, PR, precision@K, recall@K hay event metric phù hợp mục tiêu? |
| Prevalence | Tỷ lệ bất thường trong test có phản ánh triển khai không? |
| Score direction | Score lớn hơn có thực sự nghĩa là bất thường hơn không? |
| Threshold | Ngưỡng/top-K được chọn trên validation chưa? |
| Audit | Có lấy mẫu ở cả vùng score cao và thấp không? |
| Sampling design | Có lưu xác suất lấy mẫu và trọng số không? |
| Label maturity | Cohort đã đủ thời gian để nhãn trưởng thành chưa? |
| Event matching | Đã định nghĩa cửa sổ và quy tắc ghép cảnh báo với sự kiện chưa? |
| Uncertainty | Có khoảng tin cậy và bootstrap theo group/event phù hợp không? |
| Leakage | Chia train/test theo thời gian hoặc group phù hợp chưa? |
| Operations | Số cảnh báo, thời gian xử lý và chi phí false alarm có phù hợp không? |
| Monitoring | Có theo dõi drift, label coverage và chất lượng audit định kỳ không? |

**Ghi nhớ:** Nhãn hiếm nhưng đầy đủ vẫn cho phép dùng metric phân loại chuẩn; nhãn dương chưa đầy đủ thì mẫu chưa xác minh phải được xem là chưa biết, không tự động là âm. Khi đó, hãy báo known-positive retrieval một cách minh bạch, audit có xác suất ở nhiều vùng score, dùng trọng số lấy mẫu để ước lượng chất lượng và chờ nhãn trưởng thành đủ lâu. Chỉ chốt mô hình sau khi xem đồng thời chất lượng phát hiện, độ bất định và ngân sách cảnh báo thực tế.
