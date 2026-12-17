# Kiểm tra robustness trước nhiễu, ngoại lệ và dữ liệu ngoài phân phối

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích robustness và phân biệt nó với accuracy trên một test set thông thường.
2. Phân biệt nhiễu đầu vào, outlier, lỗi dữ liệu và out-of-distribution (OOD).
3. Xây dựng threat model mô tả loại thay đổi mà hệ thống cần chịu được.
4. Thiết kế stress test với các mức nhiễu có ý nghĩa trong miền nghiệp vụ.
5. Đo mức suy giảm hiệu suất, độ ổn định dự đoán và hiệu suất ở nhóm xấu nhất.
6. Phát hiện outlier bằng thống kê robust và mô hình phát hiện bất thường.
7. Đánh giá OOD detection bằng dữ liệu in-domain và OOD tách biệt.
8. Chọn ngưỡng cảnh báo hoặc abstention trên validation, không dùng test để điều chỉnh.
9. Tránh xóa tự động những ngoại lệ có thể là sự kiện hiếm nhưng hợp lệ.
10. Xây dựng quy trình robustness evaluation có thể tái lập bằng Python.

Bài thuộc chương **Độ tin cậy và công bằng** của module **AI_MACHINE_LEARNING**. Một mô hình có điểm số tốt trên test set thông thường vẫn có thể thất bại khi ảnh bị mờ, cảm biến nhiễu, một feature có giá trị bất thường hoặc dữ liệu đến từ một nguồn chưa từng thấy. Kiểm tra robustness giúp xác định giới hạn của mô hình và cách hệ thống nên phản ứng khi đầu vào không còn giống dữ liệu huấn luyện. Bài tập trung vào ba nhóm: nhiễu, ngoại lệ và dữ liệu ngoài phân phối.

## 1. Robustness là gì?

Robustness (độ vững) là khả năng duy trì hành vi và chất lượng chấp nhận được khi đầu vào, môi trường hoặc điều kiện vận hành thay đổi trong phạm vi đã xác định.

Một mô hình robust không nhất thiết giữ nguyên dự đoán trước mọi thay đổi. Thay đổi đầu vào có thể hợp lệ và thực sự làm thay đổi nhãn. Điều quan trọng là:

- Mô hình không suy giảm quá mức trước những biến đổi không làm thay đổi ý nghĩa của mục tiêu.
- Mô hình nhận biết được khi đầu vào nằm ngoài phạm vi tin cậy.
- Hệ thống có phản ứng phù hợp khi dữ liệu lỗi, bất thường hoặc chưa từng thấy.
- Hiệu suất không chỉ tốt ở trung bình mà còn được kiểm tra trên các điều kiện quan trọng.

### Robustness khác accuracy

Accuracy hoặc một metric tổng thể đo hiệu suất trên một phân phối đánh giá cụ thể. Robustness xem xét hiệu suất trên nhiều điều kiện hoặc biến đổi có chủ đích.

Ví dụ, một mô hình phân loại ảnh có accuracy 96% trên ảnh sạch nhưng chỉ 62% khi ảnh bị giảm sáng. Accuracy sạch không cho biết mức suy giảm này.

## 2. Ba khái niệm cần phân biệt

### Nhiễu đầu vào (input noise)

Nhiễu là biến đổi hoặc sai số trong dữ liệu quan sát:

- Nhiễu cảm biến.
- Nhiễu đo lường.
- Ảnh mờ, nén hoặc thiếu sáng.
- Feature số bị perturb nhẹ.
- Văn bản có lỗi chính tả hoặc định dạng.

Nhiễu có thể là ngẫu nhiên hoặc có cấu trúc. Một số loại nhiễu là đặc tính bình thường của hệ thống thu thập dữ liệu.

### Ngoại lệ (outlier)

Outlier là quan sát khác biệt đáng kể so với phần lớn dữ liệu theo một thước đo hoặc mô hình tham chiếu.

Outlier có thể là:

- Lỗi nhập liệu hoặc cảm biến.
- Giá trị do đơn vị đo sai.
- Sự kiện hiếm nhưng hợp lệ.
- Một phân khúc quần thể ít xuất hiện.
- Một mẫu OOD.

Outlier không đồng nghĩa với dữ liệu sai. Không nên xóa chỉ vì một điểm nằm xa trung vị.

### Dữ liệu ngoài phân phối (OOD)

OOD là dữ liệu đến từ phân phối khác hoặc nằm ngoài miền dữ liệu mà mô hình được thiết kế để xử lý.

Ví dụ:

- Mô hình nhận ảnh từ loại camera mới.
- Mô hình tín dụng nhận hồ sơ từ thị trường chưa có trong training.
- Mô hình dự báo nhu cầu nhận dữ liệu sau một thay đổi lớn về quy trình.
- Mô hình phân loại văn bản nhận ngôn ngữ hoặc chủ đề chưa được đại diện.

OOD không phải lúc nào cũng có thể nhận diện chỉ bằng một feature đơn lẻ. Một mẫu có từng feature nằm trong range nhưng tổ hợp feature lại rất khác dữ liệu huấn luyện.

## 3. Robustness cần threat model

Trước khi kiểm tra, cần xác định mô hình phải chịu được loại thay đổi nào. Threat model mô tả:

1. **Nguồn thay đổi:** sensor, người dùng, nguồn dữ liệu, môi trường, thời gian hoặc quy trình.
2. **Biến đổi:** noise, missingness, outlier, corruption, shift hoặc OOD.
3. **Phạm vi hợp lệ:** mức biến đổi nào có thể xảy ra trong vận hành.
4. **Mục tiêu bảo vệ:** metric, nhóm người dùng, giới hạn latency hoặc rủi ro cần giữ.
5. **Phản ứng:** dự đoán, cảnh báo, abstain, yêu cầu kiểm tra hoặc fallback.

Không có một robustness score duy nhất áp dụng cho mọi threat model. Một mô hình nhận diện ảnh cần thử corruption hình ảnh; một mô hình tabular cần kiểm tra missing, đơn vị đo và feature shift; một mô hình chuỗi thời gian cần kiểm tra thay đổi chế độ và độ trễ dữ liệu.

### Ví dụ threat model

| Nguồn thay đổi | Biến đổi | Kiểm tra | Phản ứng có thể có |
|---|---|---|---|
| Cảm biến | Nhiễu đo nhỏ | Thêm noise theo độ chính xác sensor | Cảnh báo hoặc giữ dự đoán nếu ổn định |
| Camera | Thiếu sáng, blur | Corruption test theo mức độ | Chụp lại hoặc human review |
| Người nhập liệu | Giá trị ngoài miền | Range và consistency checks | Yêu cầu xác minh |
| Nguồn mới | OOD | OOD score và slice evaluation | Abstain hoặc fallback |
| Theo thời gian | Distribution shift | Monitoring theo cửa sổ | Điều tra và đánh giá lại |

## 4. Xác định biến đổi nào không làm đổi nhãn

Một robustness test hợp lệ cần phân biệt biến đổi bảo toàn nhãn với biến đổi làm thay đổi mục tiêu.

Ví dụ:

- Tăng/giảm sáng nhẹ có thể không đổi nhãn của ảnh sản phẩm.
- Xoay ảnh quá mạnh có thể làm mất thông tin hướng cần dự đoán.
- Nhiễu nhỏ trong cảm biến nhiệt độ có thể không đổi trạng thái thiết bị.
- Thay đổi feature tuổi hoặc thời gian có thể thực sự làm đổi nhãn trong một bài toán dự đoán rủi ro.

Không nên giả định mọi perturbation đều bảo toàn nhãn. Cần chuyên gia miền xác nhận phạm vi biến đổi hợp lý.

## 5. Xây dựng corruption test

Corruption test tạo các phiên bản biến đổi của cùng một tập dữ liệu:

- Gaussian noise.
- Salt-and-pepper noise.
- Blur.
- Brightness/contrast shift.
- Compression artifacts.
- Missing feature.
- Rounding hoặc quantization.
- Measurement error.

Với mỗi corruption:

1. Chọn một mức nhẹ, vừa và nặng có ý nghĩa thực tế.
2. Giữ nguyên nhãn nếu biến đổi được xác nhận là label-preserving.
3. Áp dụng cùng biến đổi cho các mô hình so sánh.
4. Tính metric ở từng mức.
5. Báo mức suy giảm so với dữ liệu sạch.

Không chỉ báo một mức noise tùy ý. Mức perturbation nên gắn với giới hạn thiết bị, dữ liệu vận hành hoặc đánh giá của chuyên gia.

## 6. Đo mức suy giảm robustness

Gọi \(M_{clean}\) là metric trên dữ liệu sạch và \(M_{perturbed}(s)\) là metric tại mức perturbation \(s\).

Với metric càng cao càng tốt, absolute degradation:

\[
\Delta(s)=M_{clean}-M_{perturbed}(s).
\]

Relative degradation:

\[
R(s)=\frac{M_{clean}-M_{perturbed}(s)}
{|M_{clean}|+\epsilon}.
\]

Với loss càng thấp càng tốt, cần đảo chiều diễn giải: loss tăng là suy giảm.

Nên báo cả metric sạch, metric sau perturbation và chênh lệch. Một mô hình có metric sạch cao hơn nhưng suy giảm nhanh hơn có thể không phải lựa chọn phù hợp với môi trường nhiều nhiễu.

### Robustness curve

Vẽ metric theo severity level giúp nhìn thấy:

- Mức bắt đầu suy giảm.
- Tốc độ suy giảm.
- Ngưỡng mà hệ thống không còn đạt SLA.
- Loại corruption gây tác động lớn nhất.

Không gộp các corruption khác bản chất vào một điểm trung bình nếu điều đó che khuất một failure mode nghiêm trọng.

## 7. Prediction stability

Với biến đổi được xác nhận là bảo toàn nhãn, có thể kiểm tra mức ổn định của dự đoán.

Ví dụ với classifier:

\[
Stability=
\frac{1}{N}\sum_{i=1}^{N}
\mathbb{1}\left[f(x_i)=f(T(x_i))\right].
\]

Trong đó \(T\) là phép biến đổi đầu vào.

Prediction stability cao không đảm bảo dự đoán đúng. Một mô hình có thể giữ nguyên một dự đoán sai trên cả dữ liệu sạch và dữ liệu nhiễu.

Vì vậy, cần đo đồng thời:

- Prediction stability.
- Task performance.
- Calibration.
- Error rate theo từng loại corruption.

## 8. Outlier detection bằng thống kê robust

Thống kê robust ít nhạy hơn với các điểm cực trị so với mean và standard deviation thông thường.

### Median và MAD

Median:

\[
\tilde{x}=median(x_1,\ldots,x_n).
\]

Median Absolute Deviation:

\[
MAD=median(|x_i-\tilde{x}|).
\]

Một robust z-score thường dùng:

\[
z_i^{robust}=
\frac{0.6745(x_i-\tilde{x})}{MAD}.
\]

Hằng số 0,6745 giúp scale MAD để so sánh gần với standard deviation khi dữ liệu tuân theo phân phối chuẩn. Ngưỡng như \(|z^{robust}|>3.5\) chỉ là quy ước sàng lọc phổ biến, không phải quy luật cho mọi dữ liệu.

Nếu MAD bằng 0, feature có thể gần như hằng hoặc có nhiều giá trị trùng nhau; cần xử lý riêng thay vì chia cho 0.

### IQR rule

Interquartile range:

\[
IQR=Q_3-Q_1.
\]

Một quy tắc sàng lọc thường dùng:

\[
x<Q_1-1.5IQR
\quad\text{hoặc}\quad
x>Q_3+1.5IQR.
\]

Đây là cờ đánh dấu quan sát xa vùng trung tâm, không phải bằng chứng rằng mẫu sai hoặc cần xóa.

## 9. Outlier đơn biến và đa biến

### Univariate outlier

Một giá trị bất thường trên một feature:

- Nhiệt độ vượt giới hạn thiết bị.
- Tuổi âm.
- Tốc độ giao dịch lớn hơn mức có thể xảy ra.

Có thể phát hiện bằng range check, quantile, IQR hoặc robust z-score.

### Multivariate outlier

Một mẫu có từng feature riêng lẻ trông bình thường nhưng tổ hợp feature lại bất thường.

Ví dụ:

- Tuổi và thu nhập đều hợp lệ, nhưng quan hệ của chúng khác xa dữ liệu tham chiếu.
- Nhiệt độ và áp suất riêng lẻ nằm trong range, nhưng tổ hợp không phù hợp trạng thái máy.

Có thể dùng Mahalanobis distance, Isolation Forest, Local Outlier Factor hoặc phương pháp density-based.

## 10. Mahalanobis distance

Với vector feature \(x\), trung bình \(\mu\) và covariance matrix \(\Sigma\):

\[
\boxed{
D_M(x)=\sqrt{(x-\mu)^T\Sigma^{-1}(x-\mu)}.
}
\]

Mahalanobis distance xét đến scale và tương quan tuyến tính giữa các feature. Nó có thể phát hiện điểm xa cấu trúc đa biến hơn Euclidean distance.

### Hạn chế

- Ước lượng covariance nhạy với outlier.
- Trong chiều cao hoặc khi số mẫu nhỏ, covariance có thể suy biến.
- Quan hệ phi tuyến có thể không được mô tả tốt.
- Ngưỡng dựa trên phân phối lý thuyết cần giả định phù hợp.

Có thể dùng robust covariance estimator hoặc shrinkage covariance, nhưng vẫn phải fit trên reference training data và kiểm tra bằng validation.

## 11. Isolation Forest và Local Outlier Factor

### Isolation Forest

Isolation Forest xây các cây phân hoạch ngẫu nhiên. Điểm dễ bị cô lập bằng ít phép chia thường có anomaly score cao hơn.

Ưu điểm:

- Không cần nhãn bất thường.
- Có thể xử lý nhiều feature.
- Hữu ích làm detector tham chiếu cho dữ liệu tabular.

Hạn chế:

- Score phụ thuộc cấu trúc feature và tham số.
- Không phải detector OOD hoàn hảo.
- Có thể đánh dấu các nhóm hiếm nhưng hợp lệ là bất thường.

### Local Outlier Factor (LOF)

LOF so sánh mật độ cục bộ của một điểm với mật độ các láng giềng. Điểm nằm trong vùng mật độ thấp so với lân cận có thể được đánh dấu bất thường.

LOF nhạy với số láng giềng, metric khoảng cách và scaling. Với chế độ novelty detection, cần cấu hình phù hợp để chấm điểm dữ liệu mới; cách dùng LOF mặc định cho outlier detection trên training set không giống chấm điểm mẫu mới.

## 12. Không tự động xóa outlier

Outlier có thể chứa thông tin quan trọng:

- Giao dịch gian lận thật.
- Thiết bị bắt đầu hỏng.
- Bệnh hiếm.
- Một phân khúc khách hàng mới.
- Sự kiện rủi ro có tần suất thấp nhưng hậu quả lớn.

Xóa mọi outlier có thể làm mô hình mất khả năng nhận diện đúng những sự kiện quan trọng nhất.

### Quy trình xử lý

1. Kiểm tra đơn vị đo, schema và nguồn.
2. Xác minh với dữ liệu gốc hoặc chuyên gia.
3. Phân biệt lỗi đo với sự kiện hiếm hợp lệ.
4. Ghi lý do sửa, loại hoặc giữ mẫu.
5. Đánh giá riêng hiệu suất trên nhóm outlier hợp lệ.

Nếu một giá trị chắc chắn là lỗi nhập liệu, có thể sửa theo nguồn xác minh hoặc đánh dấu missing theo quy tắc. Không nên thay bằng median chỉ để làm phân phối đẹp hơn mà không ghi nhận nguồn lỗi.

## 13. OOD detection là gì?

OOD detection cố gắng xác định đầu vào có khác đáng kể so với miền dữ liệu mà mô hình đã học hay không.

Có thể phân biệt:

- **In-distribution (ID):** dữ liệu phù hợp với miền tham chiếu.
- **Near-OOD:** dữ liệu có thay đổi tương đối nhỏ hoặc đến từ domain gần.
- **Far-OOD:** dữ liệu khác biệt rõ về nguồn hoặc nội dung.

Ví dụ mô hình nhận diện linh kiện được huấn luyện trên ảnh của 10 loại linh kiện. Ảnh một loại linh kiện mới có thể là near-OOD; ảnh phong cảnh là far-OOD.

OOD detection không đồng nghĩa phân loại nhãn. Detector có thể cảnh báo rằng đầu vào khác miền tham chiếu nhưng không cho biết nhãn đúng của nó.

## 14. Các dạng OOD

### Covariate shift

Phân phối feature thay đổi:

\[
P_{train}(X)\ne P_{deploy}(X).
\]

### Label shift

Tỷ lệ lớp thay đổi:

\[
P_{train}(Y)\ne P_{deploy}(Y).
\]

### Concept shift

Quan hệ feature và nhãn thay đổi:

\[
P_{train}(Y\mid X)\ne P_{deploy}(Y\mid X).
\]

### Novel class hoặc unseen domain

Xuất hiện lớp hoặc domain chưa có trong training. Một classifier đóng thường vẫn buộc đầu vào vào một trong các lớp đã biết, dù đầu vào không thuộc lớp nào.

Một detector OOD cần được đánh giá riêng với các loại thay đổi mà sản phẩm thực sự quan tâm. Một detector tốt với far-OOD không nhất thiết phát hiện được near-OOD.

## 15. Các tín hiệu phát hiện OOD

### Confidence hoặc maximum softmax probability

Với classifier có xác suất softmax:

\[
MSP(x)=\max_k P(y=k\mid x).
\]

MSP thấp có thể là tín hiệu OOD, nhưng mô hình có thể rất tự tin trên dữ liệu OOD. Không nên dùng confidence đơn độc như một bảo đảm.

### Entropy

\[
H(p)=-\sum_k p_k\log p_k.
\]

Entropy cao biểu thị phân phối xác suất ít tập trung. Tuy nhiên, OOD sample vẫn có thể có entropy thấp nếu mô hình tự tin sai.

### Distance-based score

Có thể so embedding hoặc feature representation với phân phối tham chiếu bằng:

- Euclidean distance.
- Mahalanobis distance.
- k-nearest-neighbor distance.

Các score phụ thuộc biểu diễn và metric khoảng cách. Cần hiệu chỉnh trên validation.

### Density hoặc anomaly score

Isolation Forest, LOF hoặc density model có thể tạo score bất thường. Score không phải xác suất OOD nếu chưa được hiệu chỉnh.

## 16. Đánh giá OOD detector

Để đánh giá, cần:

- Tập ID validation/test đại diện.
- Một hoặc nhiều tập OOD có nguồn và loại shift được ghi rõ.
- Quy tắc phân chia không rò rỉ giữa các tập.
- Định nghĩa rõ score nào lớn nghĩa là bất thường.

Các metric thường dùng:

### AUROC

Đo khả năng xếp hạng OOD cao hơn ID trên mọi threshold. AUROC không phản ánh trực tiếp false alarm rate tại ngưỡng vận hành.

### AUPRC

Hữu ích khi tỷ lệ OOD trong evaluation có ý nghĩa cụ thể. AUPRC phụ thuộc prevalence của positive class, nên phải báo rõ cách định nghĩa OOD là positive và tỷ lệ ID/OOD.

### FPR at 95% TPR

Đo tỷ lệ ID bị báo nhầm là OOD tại threshold đạt 95% TPR OOD. Đây là chỉ số quan trọng khi hệ thống cần phát hiện phần lớn OOD nhưng vẫn muốn hạn chế từ chối nhầm ID.

### Coverage và selective risk

Nếu hệ thống abstain khi score không đáng tin:

- Coverage: tỷ lệ mẫu được mô hình tự động xử lý.
- Selective risk: lỗi trên các mẫu được giữ lại để dự đoán.

Giảm coverage có thể giảm selective risk, nhưng làm tăng số mẫu cần người hoặc quy trình fallback xử lý.

## 17. Chọn ngưỡng OOD và abstention

Detector tạo score liên tục. Để đưa ra quyết định, cần threshold:

- Score vượt ngưỡng: cảnh báo OOD hoặc abstain.
- Score dưới ngưỡng: tiếp tục dự đoán bình thường.

Threshold nên được chọn trên validation có ID và OOD đại diện cho threat model. Ví dụ có thể đặt ngưỡng để giữ false positive rate trên ID dưới một mức vận hành đã xác định.

Không chọn threshold trên final test. Nếu chỉ có dữ liệu ID, có thể đặt ngưỡng theo quantile của ID validation để kiểm soát tỷ lệ cảnh báo giả trên dữ liệu tham chiếu; cách này không chứng minh khả năng phát hiện OOD thực tế.

### Abstention policy

Khi score OOD vượt ngưỡng, hệ thống có thể:

- Yêu cầu nhập lại hoặc thu thập lại dữ liệu.
- Chuyển đến human review.
- Dùng fallback model đã được kiểm chứng.
- Trả trạng thái chưa đủ điều kiện dự đoán.

Không nên chỉ trả một nhãn đã biết với confidence cao khi hệ thống không có bằng chứng đầu vào thuộc miền hỗ trợ.

## 18. Robustness theo nhóm và worst-group performance

Metric tổng thể có thể che giấu nhóm bị suy giảm mạnh.

Ví dụ:

- Mô hình nhận diện ảnh tốt trên camera A nhưng kém trên camera B.
- Mô hình văn bản tốt ở ngôn ngữ phổ biến nhưng kém ở phương ngữ.
- Mô hình tabular tốt với khách hàng hiện tại nhưng kém với nhóm mới.

Nên báo:

- Metric tổng thể.
- Metric theo từng nhóm quan trọng.
- Số mẫu và class support của mỗi nhóm.
- Worst-group metric.
- Chênh lệch giữa các nhóm.

Worst-group performance giúp tìm nhóm yếu nhất, nhưng cần thận trọng với nhóm rất nhỏ và khoảng bất định rộng.

Robustness và fairness có liên quan nhưng không đồng nhất. Một mô hình có thể robust với noise nhưng vẫn có chênh lệch hiệu suất giữa các nhóm; cần kiểm tra cả hai.

## 19. Corruption benchmark và stress testing

Stress testing tạo điều kiện bất lợi có kiểm soát để xác định biên hoạt động của hệ thống.

Một protocol có thể gồm:

1. Xác định các corruption phù hợp với nguồn dữ liệu.
2. Định nghĩa severity levels.
3. Giữ cùng example IDs giữa clean và perturbed versions.
4. Chạy cùng model artifact.
5. Ghi prediction, score và latency.
6. Tính metric theo corruption và severity.
7. Kiểm tra trường hợp mô hình thay đổi dự đoán.

### Test nhiều corruption

Không nên chỉ chọn corruption mà mô hình dễ vượt qua. Nên dựa trên incident history, giới hạn thiết bị, ý kiến chuyên gia và phân tích dữ liệu thực tế.

Nếu một biến đổi làm nhãn trở nên không xác định, không nên dùng nhãn gốc để tính metric như thể nhãn được bảo toàn.

## 20. Robustness của dữ liệu tabular

Với dữ liệu bảng, cần kiểm tra:

- Missingness tăng.
- Giá trị ngoài range hợp lệ.
- Đơn vị đo bị đổi.
- Category mới.
- Feature bị constant hoặc lệch phân phối.
- Tương quan giữa feature thay đổi.
- Tổ hợp feature không hợp lý.

### Perturbation theo miền

Không nên thêm Gaussian noise vào mọi cột một cách máy móc:

- Feature tuổi là số nguyên và có giới hạn.
- Mã bưu chính hoặc mã sản phẩm là categorical, không phải đại lượng liên tục.
- Tỷ lệ phần trăm thường nằm trong [0, 1] hoặc [0, 100].
- Ngày tháng cần biến đổi theo lịch hợp lệ.

Tạo perturbation phải tuân theo semantics và constraint của feature. Nếu không, stress test có thể đo phản ứng với dữ liệu vô nghĩa.

## 21. Robustness của ảnh và văn bản

### Ảnh

Các phép thử có thể gồm:

- Thay đổi brightness/contrast trong phạm vi camera.
- Gaussian blur ở mức phù hợp.
- Compression artifacts.
- Resize hoặc crop theo pipeline thực tế.
- Occlusion hoặc che khuất một phần.

Không phải mọi phép xoay, crop hoặc màu sắc đều bảo toàn nhãn. Xác nhận với chuyên gia miền.

### Văn bản

Các phép thử có thể gồm:

- Lỗi chính tả nhẹ.
- Khác biệt viết hoa/viết thường.
- Khoảng trắng hoặc dấu câu.
- Unicode normalization.
- Biến thể từ vựng.
- Nhiễu OCR.

Không thay từ khóa hoặc phủ định nếu thay đổi đó làm đổi ý nghĩa. Một perturbation bảo toàn cú pháp chưa chắc bảo toàn nhãn ngữ nghĩa.

## 22. Ví dụ Python: stress test với noise cho feature số

Ví dụ dùng scikit-learn để đo hiệu suất sạch và sau khi thêm Gaussian noise đã scale theo độ lệch chuẩn của training features. Chỉ áp dụng cho feature liên tục mà nhiễu nhỏ được xác nhận là hợp lệ.

~~~python
import numpy as np
from sklearn.metrics import balanced_accuracy_score

def evaluate_noise_robustness(
    model,
    X_train,
    X_test,
    y_test,
    severity_levels=(0.0, 0.05, 0.10, 0.20),
    random_state=42,
):
    X_train = np.asarray(X_train, dtype=float)
    X_test = np.asarray(X_test, dtype=float)
    y_test = np.asarray(y_test)

    if X_train.ndim != 2 or X_test.ndim != 2:
        raise ValueError("Expected two-dimensional numeric features.")
    if X_train.shape[1] != X_test.shape[1]:
        raise ValueError("Train and test feature counts differ.")

    # Estimate scale from training data only.
    feature_scale = np.nanstd(X_train, axis=0)
    feature_scale = np.where(feature_scale > 0, feature_scale, 0.0)

    rng = np.random.default_rng(random_state)
    results = []

    for severity in severity_levels:
        if severity < 0:
            raise ValueError("Severity must be non-negative.")

        noise = rng.normal(
            loc=0.0,
            scale=severity * feature_scale,
            size=X_test.shape,
        )
        X_perturbed = X_test + noise
        predictions = model.predict(X_perturbed)

        results.append({
            "severity": float(severity),
            "balanced_accuracy": float(
                balanced_accuracy_score(y_test, predictions)
            ),
        })

    return results
~~~

Hàm giả định model đã được fit và preprocessing phù hợp đã nằm trong model pipeline. Với dữ liệu có feature categorical, giới hạn vật lý hoặc feature phụ thuộc, cần tạo corruption theo từng feature thay vì thêm noise đồng nhất. Nên dùng cùng bộ nhiễu cố định khi so sánh các model để tránh nhiễu ngẫu nhiên làm lệch kết luận.

## 23. Ví dụ Python: đánh dấu outlier bằng median và MAD

Ví dụ dưới đây tính robust z-score từ reference training data. Ngưỡng chỉ tạo cờ để điều tra, không tự động loại hàng.

~~~python
import numpy as np
import pandas as pd

def fit_mad_reference(train_frame, columns):
    reference = {}
    for column in columns:
        values = train_frame[column].dropna().to_numpy(dtype=float)
        if len(values) == 0:
            raise ValueError(f"No reference values for {column}")

        median = np.median(values)
        mad = np.median(np.abs(values - median))
        reference[column] = {
            "median": float(median),
            "mad": float(mad),
        }
    return reference


def flag_robust_outliers(frame, reference, threshold=3.5):
    flagged = pd.DataFrame(index=frame.index)

    for column, stats in reference.items():
        values = frame[column].astype(float)
        mad = stats["mad"]

        if mad == 0:
            flagged[column] = values.notna() & (
                values != stats["median"]
            )
        else:
            robust_z = (
                0.6745 * (values - stats["median"]) / mad
            )
            flagged[column] = robust_z.abs() > threshold

    flagged["any_outlier"] = flagged.any(axis=1)
    return flagged


numeric_columns = ["temperature", "pressure", "flow_rate"]
reference = fit_mad_reference(train_df, numeric_columns)
outlier_flags = flag_robust_outliers(
    validation_df,
    reference,
    threshold=3.5,
)
print(outlier_flags.sum())
~~~

Reference statistics chỉ được fit trên training data. Cờ outlier trên validation giúp điều tra; không dùng validation để cập nhật median/MAD rồi đánh giá lại trên cùng tập như thể đó là phép kiểm tra độc lập.

## 24. Ví dụ Python: Isolation Forest làm detector tham chiếu

Ví dụ này fit Isolation Forest trên dữ liệu ID training. Threshold được chọn bằng phân vị của score trên ID validation theo một false alarm target. Sau đó có thể đánh giá threshold trên ID test và các tập OOD riêng.

~~~python
import numpy as np
from sklearn.ensemble import IsolationForest

# X_train_id, X_valid_id, X_test_id, X_test_ood đã qua
# cùng preprocessing được fit chỉ trên X_train_id.

detector = IsolationForest(
    n_estimators=300,
    contamination="auto",
    random_state=42,
)
detector.fit(X_train_id)

# score_samples: score lớn hơn thường biểu thị mẫu giống in-distribution hơn.
valid_id_scores = detector.score_samples(X_valid_id)

# Chọn threshold để chỉ khoảng 1% ID validation bị cảnh báo.
false_alarm_target = 0.01
threshold = np.quantile(
    valid_id_scores,
    false_alarm_target,
)

def predict_ood(data):
    scores = detector.score_samples(data)
    return scores < threshold

id_alarms = predict_ood(X_test_id)
ood_alarms = predict_ood(X_test_ood)

print("ID false alarm rate:", id_alarms.mean())
print("OOD detection rate:", ood_alarms.mean())
~~~

Threshold được chọn từ ID validation, không từ test. Tỷ lệ false alarm trên test có thể khác 1% do sampling variation hoặc distribution change. OOD detection rate chỉ có ý nghĩa đối với tập OOD đã chọn; cần kiểm tra nhiều nguồn OOD phù hợp với threat model. Ví dụ này không khẳng định Isolation Forest phù hợp với mọi kiểu OOD.

## 25. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Gộp noise, outlier và OOD thành một khái niệm | Mỗi loại cần cách kiểm tra và phản ứng khác nhau | Phân loại threat trước |
| Xóa mọi outlier | Có thể loại bỏ sự kiện hiếm quan trọng | Xác minh nguồn và ý nghĩa nghiệp vụ |
| Dùng thống kê toàn bộ dữ liệu để đặt ngưỡng | Validation/test ảnh hưởng reference | Fit reference trên training |
| Thêm noise tùy ý | Perturbation có thể không thực tế hoặc đổi nhãn | Dùng threat model và severity có căn cứ |
| Chỉ đo accuracy sạch | Không thấy suy giảm theo corruption | Báo robustness curve và slice metrics |
| Chỉ báo prediction stability | Mô hình có thể ổn định nhưng sai | Đo task performance và calibration |
| Dùng confidence làm OOD detector duy nhất | Model có thể tự tin sai trên OOD | So sánh nhiều OOD scores và tập OOD |
| Chọn OOD threshold trên test | Test bị dùng để điều chỉnh | Chọn threshold trên validation |
| Chỉ dùng một tập OOD | Không đại diện các loại domain shift | Kiểm tra nhiều nguồn OOD theo threat model |
| Không giữ phân phối ID tự nhiên | FPR và prevalence không phản ánh vận hành | Duy trì ID evaluation đại diện |
| Bỏ qua feature semantics | Perturbation có thể tạo dữ liệu vô nghĩa | Tôn trọng type, range và constraint |
| Không xét sample count của slice | Metric nhóm nhỏ rất bất định | Báo số mẫu và khoảng bất định |
| Chỉ báo AUROC OOD | Không thể hiện FPR tại threshold vận hành | Báo FPR@TPR, AUPRC và coverage-risk |
| Dùng detector score như xác suất | Score thường chưa calibrated | Hiệu chỉnh và mô tả đúng ý nghĩa score |
| Không có fallback khi OOD | Hệ thống vẫn buộc dự đoán trong miền không biết | Abstain, human review hoặc fallback |

## 26. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Phân loại hiện tượng

Một hệ thống nhận các trường hợp:

1. Cảm biến nhiệt độ có sai số ngẫu nhiên nhỏ.
2. Một bản ghi có nhiệt độ 900 độ do nhập nhầm đơn vị.
3. Một thiết bị mới có đặc trưng vận hành khác hẳn thiết bị trong training.

Hãy phân loại từng trường hợp thành noise, outlier/data error hoặc OOD. Một trường hợp có thể thuộc nhiều nhóm không?

### Bài 2 — Robustness curve

Mô hình có balanced accuracy 0,94 trên dữ liệu sạch, sau đó đạt 0,90, 0,82 và 0,60 ở ba mức corruption tăng dần.

1. Tính absolute degradation ở mức cuối.
2. Vì sao cần báo cả metric sạch và metric từng mức?
3. Nên xác định mức chấp nhận được bằng cách nào?

### Bài 3 — Outlier

Một giao dịch có giá trị rất cao so với phần lớn dữ liệu.

Nêu ít nhất ba khả năng giải thích và quy trình kiểm tra trước khi quyết định giữ, sửa hoặc loại mẫu.

### Bài 4 — OOD threshold

Detector được hiệu chỉnh để có false alarm target 1% trên ID validation. Trên ID test, false alarm đo được là 2,5%.

Có thể kết luận detector bị lỗi không? Nêu các yếu tố cần kiểm tra.

### Bài 5 — OOD detection metrics

Một detector có AUROC 0,95 nhưng FPR tại 95% TPR là 35%.

Điều gì có thể suy ra về việc dùng detector trong vận hành? Vì sao AUROC đơn lẻ chưa đủ?

### Bài 6 — Perturbation hợp lệ

Một mô hình dự báo rủi ro dùng các feature tuổi, mã vùng, thu nhập và số lần giao dịch.

Vì sao không nên thêm Gaussian noise vào tất cả các cột? Hãy đề xuất perturbation phù hợp hơn cho từng loại feature.

### Bài 7 — Abstention

Một hệ thống phát hiện OOD và chuyển 15% request sang human review. Selective risk trên 85% còn lại giảm đáng kể.

Những metric và chi phí nào cần xem trước khi quyết định triển khai?

### Gợi ý tự đối chiếu

1. Trường hợp 1 là measurement noise; trường hợp 2 là outlier có khả năng là data error; trường hợp 3 là OOD hoặc domain shift. Một mẫu có thể vừa là outlier vừa OOD tùy reference distribution và nguyên nhân.
2. Degradation là \(0,94-0,60=0,34\). Cần metric từng mức để thấy tốc độ suy giảm và ngưỡng failure. Mức chấp nhận dựa trên SLA, rủi ro và điều kiện thực tế đã xác nhận.
3. Có thể là giao dịch hợp lệ lớn, gian lận hoặc lỗi đơn vị/nhập liệu. Kiểm tra raw record, đơn vị, nguồn, lịch sử entity và nhãn xác minh trước khi xử lý.
4. Chưa đủ bằng chứng kết luận lỗi. Kiểm tra cỡ mẫu, biến động lấy mẫu, ID test có cùng phân phối với validation không, cách tính score và threshold. FPR thực tế có thể lệch mục tiêu.
5. AUROC cho khả năng xếp hạng tổng thể, nhưng FPR 35% ở operating point có thể tạo quá nhiều cảnh báo nhầm. Cần cân nhắc cost, coverage và threshold khác hoặc detector khác.
6. Tuổi và số lần giao dịch có giới hạn/kiểu rời rạc; mã vùng là categorical; thu nhập có range và skew. Dùng perturbation theo semantics, chẳng hạn missingness, thay đổi category hợp lệ hoặc measurement error theo độ chính xác nguồn.
7. Xem coverage, selective risk, số review, thời gian xử lý, chi phí human review, false negative trong nhóm được tự động xử lý, và tỷ lệ OOD bị bỏ sót.

## 27. Checklist kiểm tra robustness

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Threat model | Nguồn và loại thay đổi cần chịu được đã được mô tả chưa? |
| Label preservation | Perturbation có thực sự giữ nguyên ý nghĩa nhãn không? |
| Clean baseline | Có metric và prediction log trên dữ liệu sạch không? |
| Severity | Mức nhiễu có gắn với điều kiện thực tế không? |
| Corruption | Có kiểm tra nhiều loại corruption liên quan không? |
| Robustness curve | Có báo metric theo severity và degradation không? |
| Stability | Có đo prediction stability cùng task performance không? |
| Outlier | Có phân biệt data error và rare-but-valid cases không? |
| Reference | Thống kê outlier có fit trên training reference không? |
| Multivariate | Có kiểm tra tổ hợp feature bất thường không? |
| OOD sets | Có nhiều nguồn OOD đại diện threat model không? |
| OOD metrics | Có AUROC, AUPRC, FPR@TPR và coverage-risk không? |
| Threshold | Ngưỡng OOD/abstention có được chọn trên validation không? |
| Slices | Có báo worst-group và sample count không? |
| Fallback | Có quy trình abstain, review hoặc fallback không? |
| Reproducibility | Có lưu corruption, severity, seed, model version và threshold không? |

**Ghi nhớ:** Nhiễu là sai số hoặc biến đổi đầu vào; outlier là quan sát khác biệt nhưng có thể vẫn hợp lệ; OOD là dữ liệu nằm ngoài miền tham chiếu của mô hình. Hãy xác định threat model, tạo stress test có ý nghĩa, đo degradation theo severity, phát hiện outlier mà không xóa tự động, và đánh giá OOD detector trên các tập ID/OOD riêng. Chọn threshold trên validation và thiết kế abstention hoặc fallback để hệ thống có cách xử lý khi độ tin cậy không đủ.
