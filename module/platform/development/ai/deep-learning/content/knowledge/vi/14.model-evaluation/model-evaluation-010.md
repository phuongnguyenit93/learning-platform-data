# Đánh giá robustness khi dữ liệu bị nhiễu hoặc lệch phân phối

Một mô hình có thể đạt accuracy rất cao trên tập kiểm thử sạch nhưng giảm mạnh khi ảnh thiếu sáng, micro thu âm có tiếng ồn, văn bản có lỗi chính tả, cảm biến trôi giá trị hoặc dữ liệu đến từ một thiết bị mới. Kết quả trên một test set cố định vì thế chưa đủ để kết luận mô hình có thể hoạt động tin cậy trong môi trường thực.

**Robustness (độ bền vững)** mô tả mức độ mô hình duy trì chất lượng và hành vi hợp lý khi đầu vào, nhãn, điều kiện thu thập hoặc phân bố dữ liệu thay đổi trong phạm vi đã xác định. Đánh giá robustness cần nêu rõ **mô hình đang được thử trước loại thay đổi nào, thay đổi mạnh đến đâu, dữ liệu nào được phép dùng và quyết định nào sẽ dựa vào kết quả**.

Bài học thuộc chương **Đánh giá mô hình** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua thực nghiệm. Bài này trình bày cách xây bộ kiểm thử có nhiễu, mô phỏng lệch phân phối, đo suy giảm chất lượng, phân tích nhóm dễ thất bại và thiết kế quy trình đánh giá có thể tái lập.

Sau bài học, người học có thể:

1. Phân biệt **nhiễu đầu vào, nhiễu nhãn, corruption, distribution shift và out-of-distribution (OOD)**.
2. Phân biệt covariate shift, label/prior shift và concept shift ở mức khái niệm, đồng thời nhận biết giới hạn của từng giả định.
3. Thiết kế clean test, corruption test, domain/time split và stress test mà không làm rò rỉ dữ liệu.
4. Đo chất lượng tuyệt đối, mức suy giảm tương đối, worst-group performance, calibration và khả năng từ chối dự đoán.
5. Viết một pipeline PyTorch đánh giá trên nhiều mức nhiễu và tổng hợp kết quả theo từng điều kiện.
6. Diễn giải kết quả theo loại dữ liệu ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

## 1. Robustness là gì và vì sao cần đánh giá?

Trong quá trình phát triển, mô hình thường được huấn luyện và chọn cấu hình trên một tập dữ liệu có quy trình thu thập tương đối ổn định. Nhưng khi triển khai, dữ liệu có thể thay đổi vì:

- Thiết bị ghi nhận mới, cảm biến xuống cấp hoặc thay đổi cách hiệu chuẩn.
- Ánh sáng, thời tiết, tiếng ồn nền, vị trí camera hoặc môi trường vận hành khác.
- Người dùng viết tắt, đổi ngôn ngữ, dùng từ mới hoặc gửi dữ liệu không đầy đủ.
- Tỷ lệ các lớp thay đổi theo mùa, khu vực, sản phẩm hoặc hành vi người dùng.
- Quy trình nghiệp vụ, định nghĩa nhãn hoặc quan hệ giữa đặc trưng và nhãn thay đổi.

Một mô hình robust không có nghĩa là **không bao giờ sai**. Mục tiêu là định lượng mô hình suy giảm thế nào trong những thay đổi có khả năng xảy ra, nhận biết tình huống vượt khỏi phạm vi tin cậy và xác định khi nào cần thu thập dữ liệu mới, hiệu chuẩn lại hoặc huấn luyện lại.

### Robustness khác accuracy trên test sạch

Giả sử mô hình A có accuracy 96% trên ảnh sạch nhưng chỉ còn 62% khi ảnh thiếu sáng; mô hình B đạt 93% trên ảnh sạch và 84% trong điều kiện thiếu sáng. Nếu hệ thống thường xuyên vận hành ban đêm, mô hình B có thể phù hợp hơn dù accuracy sạch thấp hơn.

| Câu hỏi | Đánh giá thông thường | Đánh giá robustness |
|---|---|---|
| Dữ liệu | Test theo phân bố đã thu thập | Nhiều điều kiện, nhóm, thời điểm hoặc domain |
| Mục tiêu | Chất lượng trên một phân bố cụ thể | Mức duy trì chất lượng khi điều kiện thay đổi |
| Kết quả | Một hoặc vài metric tổng | Metric theo từng loại và mức thay đổi, trung bình và trường hợp xấu |
| Rủi ro | Có thể bỏ qua nhóm ít xuất hiện | Làm lộ điều kiện dễ gây thất bại |
| Quyết định | Chọn mô hình theo test/validation | Đặt giới hạn vận hành, fallback, giám sát và kế hoạch cải thiện |

Robustness luôn có **phạm vi**. Không thể chứng minh một mô hình robust trước mọi thay đổi chỉ bằng một bộ corruption hữu hạn. Cần nêu rõ những điều kiện đã thử và những điều kiện chưa được bao phủ.

## 2. Nhiễu, corruption, shift và OOD không đồng nghĩa

Các khái niệm thường liên quan nhưng mô tả những nguồn thay đổi khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Input noise** | Nhiễu ngẫu nhiên hoặc sai số trong giá trị đầu vào | Nhiễu Gaussian trên pixel, nhiễu điện tử trên cảm biến |
| **Corruption** | Biến đổi làm giảm chất lượng hoặc thay đổi hình thức dữ liệu | Mờ ảnh, nén JPEG, tiếng vang, mất từ |
| **Label noise** | Nhãn quan sát bị sai, thiếu chính xác hoặc không nhất quán | Ảnh lỗi bị gán nhãn bình thường |
| **Distribution shift** | Phân bố dữ liệu thay đổi giữa train và triển khai | Camera mới, mùa mới, người dùng mới |
| **OOD (out-of-distribution)** | Mẫu hoặc domain nằm ngoài phạm vi phân bố mà mô hình được huấn luyện/giả định | Ảnh chụp loại sản phẩm chưa từng có |
| **Adversarial perturbation** | Thay đổi được tạo có chủ đích để làm mô hình dự đoán sai | Nhiễu tối ưu theo gradient dưới một threat model cụ thể |

Một ảnh thiếu sáng có thể là corruption tự nhiên và đồng thời góp phần tạo domain shift nếu toàn bộ camera mới hoạt động trong môi trường tối. Một mẫu OOD không nhất thiết bị nhiễu: nó có thể hoàn toàn rõ nét nhưng thuộc một loại đối tượng khác.

**Không gộp mọi tình huống vào một nhãn “noise”.** Loại thay đổi quyết định cách tạo test, metric cần đo và biện pháp giảm thiểu.

## 3. Các dạng distribution shift cơ bản

Gọi \(X\) là đầu vào và \(Y\) là nhãn. Phân bố dữ liệu có thể viết \(P(X,Y)\). Khi train và triển khai khác nhau, có thể xem xét các thành phần sau.

### 3.1. Covariate shift

Covariate shift mô tả tình huống:

\[
P_{\mathrm{train}}(X)\ne P_{\mathrm{deploy}}(X),
\qquad
P_{\mathrm{train}}(Y\mid X)
\approx P_{\mathrm{deploy}}(Y\mid X).
\]

Phân bố đầu vào thay đổi, nhưng giả định quan hệ có điều kiện giữa nhãn và đầu vào vẫn giữ nguyên. Ví dụ, camera triển khai tạo ảnh có màu sắc/độ sáng khác, trong khi ý nghĩa của dấu hiệu lỗi trong ảnh không đổi.

Giả định này có thể không đúng trong thực tế. Nếu thay đổi thiết bị làm mất hẳn chi tiết quan trọng, \(P(Y\mid X)\) có thể thay đổi theo cách mà chỉ reweighting dữ liệu không giải quyết được.

### 3.2. Label shift / prior shift

Label shift giả định tỷ lệ lớp thay đổi:

\[
P_{\mathrm{train}}(Y)\ne P_{\mathrm{deploy}}(Y),
\qquad
P_{\mathrm{train}}(X\mid Y)
\approx P_{\mathrm{deploy}}(X\mid Y).
\]

Ví dụ, tỷ lệ giao dịch gian lận tăng vào một mùa cao điểm, trong khi đặc trưng của từng giao dịch gian lận và bình thường tương đối ổn định. Khi prior thay đổi, precision và calibration có thể thay đổi ngay cả khi khả năng xếp hạng theo lớp không đổi.

### 3.3. Concept shift

Concept shift xảy ra khi quan hệ giữa đầu vào và nhãn thay đổi:

\[
P_{\mathrm{train}}(Y\mid X)
\ne P_{\mathrm{deploy}}(Y\mid X).
\]

Ví dụ, quy định phân loại ticket thay đổi; một loại nội dung trước đây được xem là bình thường nay cần chuyển sang mức ưu tiên. Mô hình học từ quy tắc cũ có thể dự đoán sai dù hình thức đầu vào không thay đổi đáng kể.

### 3.4. Domain shift và temporal shift

**Domain shift** là cách mô tả tổng quát khi dữ liệu đến từ domain khác: thiết bị, bệnh viện, nhà máy, vùng địa lý, người dùng hoặc nguồn dữ liệu mới. Nó có thể bao gồm covariate shift, label shift, concept shift hoặc kết hợp.

**Temporal shift** là sự thay đổi theo thời gian: mùa vụ, drift cảm biến, hành vi người dùng, quy trình sản xuất hoặc quy định. Cần dùng phép chia theo thời gian để đánh giá khả năng dự báo ở tương lai.

Các loại shift không luôn tách biệt trong thực tế. Phân loại chúng giúp đặt giả thuyết, nhưng cần đo dữ liệu để biết thay đổi thực sự đến từ đâu.

## 4. Xây dựng bộ kiểm thử robustness

Một bộ kiểm thử tốt không chỉ thêm nhiễu ngẫu nhiên vào test. Cần có nhiều lớp đánh giá bổ sung:

1. **Clean test:** dữ liệu độc lập, phản ánh phân bố mục tiêu hoặc baseline đã xác định.
2. **Corruption test:** cùng ví dụ hoặc cùng nhóm ví dụ được biến đổi theo các loại và mức cường độ khác nhau.
3. **Domain test:** dữ liệu đến từ thiết bị, địa điểm, nhóm người dùng hoặc nguồn thu thập khác.
4. **Temporal test:** dữ liệu thuộc khoảng thời gian tương lai so với train.
5. **Stress test:** điều kiện biên có thể xảy ra nhưng ít gặp, chẳng hạn tín hiệu rất yếu, nhiều giá trị thiếu hoặc chuỗi rất dài.
6. **OOD test:** mẫu nằm ngoài phạm vi lớp/domain mà mô hình được thiết kế để nhận biết.

~~~mermaid
flowchart TD
    D["Dữ liệu đã định nghĩa đơn vị quan sát"] --> S["Chia train / validation / test"]
    S --> TR["Train: fit model và preprocessing"]
    S --> VA["Validation: chọn model, threshold, policy"]
    S --> TE["Test sạch: đánh giá độc lập"]
    TE --> C["Corruption suite: loại × mức độ"]
    TE --> G["Domain / time / subgroup tests"]
    TE --> O["OOD và stress tests"]
    TR --> M["Mô hình đã chốt"]
    VA --> M
    M --> TE
    C --> R["Báo cáo robustness"]
    G --> R
    O --> R
    TE --> R
~~~

Sơ đồ chỉ mô tả luồng logic. Trong triển khai thực tế, test sạch và các test robustness nên được quản lý bằng **manifest, phiên bản dữ liệu và quy tắc tạo corruption** riêng; không dùng các kết quả test để tiếp tục chọn siêu tham số nếu muốn giữ test độc lập.

### 4.1. Giữ nguyên nhãn khi corruption có bảo toàn ngữ nghĩa

Một phép biến đổi chỉ phù hợp cho robustness test nếu nhãn đúng **vẫn giữ nguyên** theo định nghĩa bài toán. Ví dụ:

- Tăng nhẹ nhiễu ảnh có thể giữ nhãn loại vật thể.
- Crop ảnh quá mạnh có thể cắt mất đối tượng, khiến nhãn cũ không còn đúng.
- Thêm tiếng ồn nhẹ có thể giữ nhãn clip, nhưng cắt bỏ đoạn chứa từ khóa có thể làm thay đổi nhãn.
- Xóa một từ trong văn bản có thể không đổi ý nghĩa; xóa từ phủ định có thể đảo nghĩa.

Nếu biến đổi làm thay đổi nội dung hoặc nhãn, phải **gán lại nhãn hoặc loại khỏi test corruption bảo toàn nhãn**. Không thể gọi một phép làm hỏng nhãn là phép thử robustness hợp lệ rồi kết luận mô hình thất bại.

### 4.2. Dùng cùng mẫu gốc khi so corruption

Khi có thể, tạo các phiên bản nhiễu từ **cùng tập mẫu gốc**. Cách này cho phép so sánh paired: mô hình nào giữ dự đoán tốt hơn trên cùng trường hợp khi điều kiện thay đổi. Lưu `sample_id`, loại corruption, mức severity, seed và nhãn gốc để truy vết.

Không để bản sạch của một mẫu ở train và bản nhiễu của chính mẫu ấy ở test nếu mục tiêu là đánh giá trên mẫu độc lập; điều này có thể làm kết quả lạc quan do mô hình đã thấy nội dung gốc.

## 5. Phân loại nguồn nhiễu và thiết kế phép thử

### 5.1. Nhiễu ngẫu nhiên

Nhiễu ngẫu nhiên có thể được mô hình hóa bằng một biến ngẫu nhiên \(\epsilon\):

\[
\tilde x=x+\epsilon.
\]

Ví dụ Gaussian noise:

\[
\epsilon\sim\mathcal N(0,\sigma^2 I).
\]

Tham số \(\sigma\) kiểm soát cường độ. Khi \(\sigma\) tăng, tín hiệu có thể bị che lấp nhiều hơn. Với dữ liệu bị chặn miền giá trị, cần xử lý clipping/normalization và ghi rõ thứ tự biến đổi.

### 5.2. Nhiễu có cấu trúc

Không phải mọi nhiễu đều độc lập từng phần tử. Ví dụ:

- Vệt xước hoặc vùng che khuất trên ảnh.
- Tiếng ồn nền liên tục, tiếng vang hoặc mất gói audio.
- Từ bị thay thế, đảo vị trí, lỗi chính tả hoặc ký tự lạ trong văn bản.
- Sensor drift, spike, dropout và khoảng trống thời gian trong chuỗi.
- Node/edge bị thiếu, thuộc tính nút sai hoặc topology thay đổi trong đồ thị.

Nhiễu có cấu trúc thường gần tình huống triển khai hơn Gaussian noise thuần, nhưng phải được xây dựng dựa trên hiểu biết về nguồn lỗi thực tế.

### 5.3. Mức severity

Mỗi loại corruption nên có một số mức cường độ, ví dụ:

| Mức | Ý nghĩa | Cách dùng |
|---|---|---|
| 0 | Dữ liệu sạch hoặc baseline | Mốc so sánh |
| 1 | Nhẹ | Sai số nhỏ, vẫn thường gặp |
| 2 | Vừa | Điều kiện bất lợi có thể xảy ra |
| 3 | Mạnh | Stress test trong phạm vi còn hợp lệ |
| 4 | Rất mạnh | Kiểm tra giới hạn; có thể vượt phạm vi bảo toàn nhãn |

Không có thang severity chung cho mọi modality. Phải định nghĩa tham số cụ thể: độ lệch chuẩn nhiễu pixel, SNR audio, tỷ lệ token bị thay đổi, phần trăm điểm cảm biến bị thiếu, hoặc tỷ lệ node/edge bị xóa. Mức cao nhất chỉ nên được dùng nếu **nhãn vẫn có ý nghĩa và dữ liệu vẫn thuộc tình huống cần đánh giá**.

## 6. Các metric đo robustness

Không nên chỉ báo accuracy trên dữ liệu nhiễu. Cần đo chất lượng tuyệt đối và mức suy giảm so với baseline sạch.

### 6.1. Metric tuyệt đối theo điều kiện

Với mỗi loại corruption \(c\) và severity \(s\), tính metric:

\[
M_{c,s}=\operatorname{Metric}(f_\theta,\mathcal D_{c,s}).
\]

Ví dụ:

- Phân loại: accuracy, macro-F1, per-class recall, balanced accuracy.
- Phát hiện lớp hiếm: AP, precision@K, recall@K.
- Hồi quy: MAE, RMSE, lỗi theo horizon/nhóm.
- Detection/segmentation: mAP, IoU, Dice, per-class recall.
- Xác suất: log loss, Brier score, calibration error.

Metric phải khớp mục tiêu. Nếu lớp dương hiếm, accuracy có thể che khuất sự sụt giảm recall.

### 6.2. Mức suy giảm tương đối

Với metric mà **giá trị cao tốt hơn** (accuracy, F1, AP), mức suy giảm tương đối có thể định nghĩa:

\[
D_{c,s}=
\frac{M_{\mathrm{clean}}-M_{c,s}}
{\max(|M_{\mathrm{clean}}|,\varepsilon)}.
\]

Nếu \(D_{c,s}>0\), metric giảm so với clean; nếu âm, metric ở điều kiện đó cao hơn clean. Cần nêu cách xử lý khi clean metric gần 0.

Với loss/error mà **giá trị thấp tốt hơn**:

\[
D^{\mathrm{loss}}_{c,s}=
\frac{L_{c,s}-L_{\mathrm{clean}}}
{\max(|L_{\mathrm{clean}}|,\varepsilon)}.
\]

Ví dụ, clean accuracy 0.95, noisy accuracy 0.80:

\[
D=\frac{0.95-0.80}{0.95}\approx15.79\%.
\]

Mô hình mất khoảng 15.79% accuracy tương đối so với mốc sạch. Mức giảm tuyệt đối là **15 điểm phần trăm**. Hai cách diễn đạt khác nhau; báo cáo nên ghi rõ đang dùng absolute drop hay relative drop.

### 6.3. Trung bình và trường hợp xấu

Có thể báo:

- **Mean corruption score:** trung bình metric qua các loại corruption/mức severity theo trọng số đã xác định.
- **Worst-case score:** metric thấp nhất trong các điều kiện được thử.
- **Worst-group performance:** chất lượng thấp nhất theo nhóm domain/thiết bị/đối tượng.
- **Area under severity curve:** diện tích dưới metric theo mức nhiễu, có thể chuẩn hóa theo khoảng severity.

Trung bình giúp tổng hợp, nhưng có thể che khuất một điều kiện rất tệ. Worst-case giúp nhìn rủi ro, nhưng dễ dao động nếu một nhóm có ít mẫu. Nên báo **cả trung bình, trường hợp xấu, support và phân bố kết quả**.

## 7. Robustness của phân loại, calibration và selective prediction

Một mô hình có thể giữ accuracy nhưng trở nên **quá tự tin khi sai** dưới nhiễu. Vì vậy, robustness không chỉ là giữ nhãn dự đoán đúng mà còn là giữ chất lượng của độ tin cậy.

### 7.1. Calibration

Một mô hình được hiệu chuẩn tốt khi trong các dự đoán có xác suất khoảng 0.8, tỷ lệ sự kiện đúng xấp xỉ 80% trong điều kiện đánh giá tương ứng. Khi dữ liệu shift, calibration có thể suy giảm ngay cả khi ranking metric thay đổi ít.

Các thước đo có thể dùng:

- **Brier score:** sai số bình phương giữa xác suất và nhãn.
- **Log loss:** phạt mạnh các dự đoán xác suất rất tự tin nhưng sai.
- **ECE (Expected Calibration Error):** tổng hợp chênh lệch giữa confidence trung bình và accuracy thực nghiệm theo các bin.

ECE phụ thuộc cách chia bin, số lượng mẫu và cách xử lý bin rỗng; không nên báo ECE như thước đo hoàn hảo duy nhất. Có thể kết hợp reliability diagram, Brier/log loss và calibration theo nhóm.

### 7.2. Selective prediction và abstention

Trong một số hệ thống, mô hình có thể **từ chối dự đoán** hoặc chuyển ca cho con người khi độ tin cậy thấp. Gọi coverage là tỷ lệ mẫu mô hình chấp nhận dự đoán; selective risk là lỗi trên phần đã chấp nhận.

\[
\operatorname{Coverage}(\tau)
=\frac{\#\{i:\operatorname{confidence}_i\ge\tau\}}{N}.
\]

\[
\operatorname{SelectiveRisk}(\tau)
=\frac{\#\{\text{dự đoán sai được chấp nhận}\}}
{\#\{\text{dự đoán được chấp nhận}\}}.
\]

Khi tăng ngưỡng confidence, coverage thường giảm; selective risk có thể giảm nếu confidence phản ánh tốt xác suất đúng, nhưng **không được bảo đảm**. Phải đánh giá risk–coverage curve trên clean và shifted data.

Một hệ thống có thể robust hơn về mặt vận hành nếu biết **từ chối ở tình huống không chắc chắn**, miễn là tỷ lệ từ chối và năng lực chuyển tiếp được chấp nhận. Không nên xem abstention là cách làm đẹp metric bằng việc bỏ qua ca khó; cần báo coverage cùng selective risk.

## 8. Đánh giá OOD: nhận biết dữ liệu ngoài phạm vi

**Out-of-distribution detection** là bài toán nhận diện một mẫu có nằm ngoài phân bố/phạm vi dữ liệu mà mô hình được thiết kế để xử lý hay không. Nó khác với phân loại thông thường:

- Phân loại: chọn một trong các lớp đã biết.
- OOD detection: xác định mẫu có đủ giống phân bố trong phạm vi (in-distribution, ID) để hệ thống xử lý hay cần chuyển hướng.

Một mô hình softmax có thể cho confidence cao trên mẫu OOD. Vì vậy, **max softmax probability** không phải bằng chứng chắc chắn rằng mẫu thuộc ID.

### 8.1. Các metric cho OOD detection

Khi có tập ID và OOD được gán nguồn rõ ràng, có thể xem OOD detection như một bài toán nhị phân trên score:

- **AUROC:** khả năng xếp hạng mẫu OOD so với ID qua nhiều threshold.
- **AUPR:** diện tích/average precision của đường precision–recall; cần nêu lớp positive là OOD hay ID.
- **FPR@95TPR:** tỷ lệ ID/OOD bị nhận nhầm tại điểm đạt TPR 95%, tùy quy ước positive.

Vì các báo cáo OOD dùng quy ước positive khác nhau, cần ghi rõ **score lớn có nghĩa là OOD hay ID**, lớp positive và cách tính. AUPR phụ thuộc tỷ lệ OOD trong bộ đánh giá; không so sánh AUPR giữa các bộ có prevalence rất khác mà không nêu điều đó.

### 8.2. Đánh giá OOD không thay thế đánh giá lỗi phân loại ID

Một detector có thể tách ID/OOD tốt nhưng classifier vẫn phân loại sai các mẫu ID. Ngược lại, classifier có accuracy tốt trên ID nhưng không biết từ chối mẫu ngoài phạm vi. Vì vậy cần báo hai nhóm kết quả:

1. **ID task performance:** accuracy/F1/AP/MAE hoặc metric chính trên mẫu thuộc phạm vi.
2. **OOD detection and handling:** AUROC/AUPR/FPR, coverage, tỷ lệ từ chối và chất lượng fallback.

OOD là một khái niệm phụ thuộc **phạm vi sản phẩm và dữ liệu huấn luyện**. Một loại sản phẩm mới có thể là OOD với classifier chỉ được thiết kế cho ba loại cũ, nhưng lại là ID với một hệ thống nhận dạng tổng quát hơn.

## 9. Adversarial robustness khác với nhiễu tự nhiên

**Adversarial robustness** đánh giá mô hình trước thay đổi được tạo có chủ đích để làm sai dự đoán, thường dưới một threat model xác định. Ví dụ, một perturbation nhỏ theo chuẩn \(L_p\) được tối ưu để làm thay đổi đầu ra:

\[
\tilde x=x+\delta,\qquad
\|\delta\|_p\le\epsilon.
\]

Trong đó \(\epsilon\), chuẩn \(L_p\), quyền truy cập của attacker (white-box/black-box), mục tiêu tấn công và ràng buộc miền đầu vào phải được mô tả. Không có một con số adversarial accuracy độc lập với threat model.

Nhiễu tự nhiên (ánh sáng, tiếng ồn, sensor drift) và perturbation đối kháng có thể cùng làm mô hình sai, nhưng là **hai nhóm đánh giá khác nhau**:

| Khía cạnh | Corruption/shift tự nhiên | Adversarial robustness |
|---|---|---|
| Nguồn thay đổi | Điều kiện thu thập, môi trường, người dùng | Thay đổi được tối ưu có chủ đích |
| Cách tạo | Mô phỏng hoặc thu thập từ môi trường | Attack algorithm theo threat model |
| Mức thay đổi | Severity theo điều kiện thực tế | Norm/constraint \(\epsilon\), mục tiêu attack |
| Câu hỏi | Mô hình chịu được điều kiện vận hành đến đâu? | Mô hình chống được tấn công đã định nghĩa đến đâu? |

Không nên gọi một mô hình “robust” chỉ vì đã chạy Gaussian noise test; cũng không nên khẳng định an toàn trước tấn công từ một vài perturbation đơn giản.

## 10. Thiết kế robustness test theo từng loại dữ liệu

Mỗi modality có nguồn thay đổi, cách bảo toàn nhãn và đơn vị đánh giá riêng.

| Miền | Corruption/shift nên xem xét | Mức độ cần kiểm soát | Metric/đơn vị đánh giá |
|---|---|---|---|
| **Ảnh** | Thiếu sáng, mờ, nhiễu cảm biến, nén, che khuất, thay camera | Độ sáng, blur kernel, SNR, tỷ lệ vùng che; giữ đối tượng còn nhận diện được | Accuracy/F1 theo ảnh, mAP theo box, IoU/Dice theo pixel |
| **Âm thanh** | Noise nền, echo, clipping, thay micro, sample rate, mất đoạn | SNR, reverberation, dropout duration; giữ sự kiện/nhãn còn hiện diện | Clip/event F1, event recall, false alarms/hour |
| **Văn bản** | Lỗi chính tả, viết tắt, đổi ngôn ngữ, từ mới, nhiễu OCR, prompt/format khác | Tỷ lệ token biến đổi; bảo toàn nghĩa và nhãn | Per-class F1, exact match, semantic/task metric |
| **Chuỗi thời gian** | Sensor drift, spike, missing values, sampling rate, delay, seasonal shift | Tỷ lệ thiếu, độ lệch, độ dài gap, horizon | MAE/RMSE theo horizon, event recall, false alarms |
| **Đồ thị** | Node/edge missing, feature corruption, topology shift, degree distribution shift | Tỷ lệ node/edge thay đổi, quy tắc giữ graph hợp lệ | Node/edge F1, link AP, metric theo graph/domain |

### 10.1. Ảnh

Các phép thử có thể bao gồm brightness/contrast, Gaussian blur, motion blur, sensor noise, JPEG compression, occlusion và thay đổi màu. Khi crop/occlusion, cần xác định **nhãn có còn đúng không**. Với object detection, nếu biến đổi cắt mất một đối tượng, ground-truth box và nhãn phải được cập nhật hoặc mẫu không còn phù hợp với test bảo toàn nhãn.

Nếu mô hình được đánh giá theo ảnh nhưng triển khai ra quyết định theo **sản phẩm**, nhiều ảnh của cùng sản phẩm cần được nhóm lại khi chia tập và khi bootstrap.

### 10.2. Âm thanh

Thử SNR ở nhiều mức, reverberation, tiếng ồn nền, codec compression, clipping, thay sample rate và mất đoạn. Cần kiểm tra phép resampling đúng và không thay đổi nhãn sự kiện. Với phát hiện sự kiện, báo **false alarms per hour** và event-level recall; frame accuracy có thể rất cao chỉ vì phần lớn thời gian là im lặng.

### 10.3. Văn bản

Thử lỗi chính tả, dấu câu, viết tắt, biến thể từ vựng, OCR noise, thay đổi template và ngôn ngữ. Phép thay từ phải tôn trọng ngữ nghĩa: thay “không lỗi” thành “lỗi” sẽ đảo nhãn. Có thể dùng bộ biến đổi tự động để sàng lọc, nhưng cần kiểm tra thủ công một mẫu đủ đại diện và gán lại nhãn khi cần.

### 10.4. Chuỗi thời gian

Thử missingness ngẫu nhiên và theo cụm, spike, drift, thay sampling rate, timestamp lệch, sensor stuck-at-value và thay đổi mùa vụ. Missingness có thể mang thông tin (ví dụ thiết bị ngừng gửi vì sự cố), nên không phải lúc nào cũng nên điền trung bình. Đánh giá theo **horizon dự báo**, thực thể và sự kiện; tránh chia cửa sổ chồng lấn ngẫu nhiên.

### 10.5. Đồ thị

Thử thiếu node/edge, nhiễu thuộc tính, thay đổi degree distribution, graph sparsity và domain graph khác. Với link prediction, negative sampling và tập ứng viên phải được giữ nhất quán hoặc công bố rõ. Một thay đổi topology có thể làm thay đổi cấu trúc bài toán chứ không chỉ thêm nhiễu đầu vào.

## 11. Ví dụ PyTorch: đánh giá một mô hình trên nhiều mức nhiễu

Đoạn mã dưới đây minh họa phân loại nhị phân với dữ liệu đầu vào dạng tensor số thực. Mô hình trả **logits** có shape `[B,1]`; dữ liệu loader trả `(x, y)`, trong đó `x` là dữ liệu thô đã ở thang phù hợp cho corruption được định nghĩa. Nếu pipeline có scaler, phải áp dụng **scaler đã fit trên train** sau khi tạo corruption ở đúng miền dữ liệu.

### 11.1. Hàm đánh giá

~~~python
import torch
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
)

@torch.inference_mode()
def evaluate_binary(model, loader, device, threshold=0.5, input_transform=None):
    model.eval()
    all_y = []
    all_pred = []
    all_prob = []

    for x, y in loader:
        x = x.to(device)
        y = y.to(device).reshape(-1).long()

        # input_transform dùng scaler/preprocessing đã fit trên TRAIN.
        if input_transform is not None:
            x = input_transform(x)

        logits = model(x).reshape(-1)
        probs = torch.sigmoid(logits)
        preds = (probs >= threshold).long()

        all_y.append(y.cpu())
        all_pred.append(preds.cpu())
        all_prob.append(probs.cpu())

    y_true = torch.cat(all_y).numpy()
    y_pred = torch.cat(all_pred).numpy()
    y_prob = torch.cat(all_prob).numpy()
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])

    return {
        "n": int(len(y_true)),
        "positive_support": int((y_true == 1).sum()),
        "confusion_matrix": cm.tolist(),
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(y_true, y_pred, zero_division=0),
        "recall": recall_score(y_true, y_pred, zero_division=0),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "probabilities": y_prob,
        "labels": y_true,
    }
~~~

Hàm trên giữ lại xác suất và nhãn để có thể tính thêm AP, Brier score hoặc calibration. Nếu tập đánh giá không có positive, precision/recall theo thư viện phụ thuộc `zero_division`; cần đọc support và ghi rõ trường hợp này. Với dữ liệu lớn, không nhất thiết giữ toàn bộ xác suất trong RAM; có thể ghi score theo batch vào file/stream phù hợp.

### 11.2. Một corruption số học đơn giản

Ví dụ thêm Gaussian noise và clipping cho tensor ảnh hoặc đặc trưng đã được định nghĩa trong miền [0,1]:

~~~python
def add_gaussian_noise(x, severity, generator=None):
    # x được giả định ở miền [0,1], severity là sigma.
    noise = torch.randn(
        x.shape, dtype=x.dtype, device=x.device, generator=generator
    ) * severity
    return (x + noise).clamp(0.0, 1.0)
~~~

Nếu đầu vào đã được z-score, clipping về [0,1] là **sai miền**; cần áp dụng corruption ở miền dữ liệu phù hợp, rồi dùng scaler train. Với ảnh RGB, có thể corruption trên ảnh float [0,1] trước normalization theo mean/std. Với dữ liệu khác, phải định nghĩa corruption đúng đơn vị và semantics.

Nếu muốn mỗi mẫu luôn nhận cùng một corruption giữa các lần chạy, có thể tạo dataset wrapper với seed cố định theo `sample index`. Ví dụ dưới đây giả định dataset gốc trả tensor ảnh CPU trong [0,1] và nhãn:

~~~python
from torch.utils.data import Dataset, DataLoader

class GaussianCorruptionDataset(Dataset):
    def __init__(self, base_dataset, sigma, seed=2026):
        self.base_dataset = base_dataset
        self.sigma = float(sigma)
        self.seed = int(seed)

    def __len__(self):
        return len(self.base_dataset)

    def __getitem__(self, index):
        x, y = self.base_dataset[index]
        if self.sigma > 0:
            generator = torch.Generator().manual_seed(self.seed + index)
            x = add_gaussian_noise(x, self.sigma, generator=generator)
        return x, y

# base_test_dataset phải trả ảnh raw [0,1] và nhãn tham chiếu.
clean_loader = DataLoader(
    base_test_dataset, batch_size=64, shuffle=False
)
gaussian_loader_002 = DataLoader(
    GaussianCorruptionDataset(base_test_dataset, sigma=0.02),
    batch_size=64, shuffle=False,
)
gaussian_loader_005 = DataLoader(
    GaussianCorruptionDataset(base_test_dataset, sigma=0.05),
    batch_size=64, shuffle=False,
)
gaussian_loader_010 = DataLoader(
    GaussianCorruptionDataset(base_test_dataset, sigma=0.10),
    batch_size=64, shuffle=False,
)
~~~

Dataset wrapper giúp giữ cùng thứ tự mẫu và tái lập nhiễu theo index. Với dataset có nhiều worker, cách tạo generator cục bộ theo index vẫn tránh phụ thuộc thứ tự worker. Nếu ảnh gốc được lưu dạng PIL hoặc tensor đã chuẩn hóa, cần điều chỉnh wrapper để biến đổi đúng miền và không áp dụng clipping sai.

### 11.3. Chạy qua corruption suite

Để minh họa luồng đánh giá, giả sử `clean_loader` và các loader corruption đã được tạo từ **cùng test IDs**, cùng nhãn và cùng số mẫu. `corrupted_loaders` là dictionary chứa loader theo từng điều kiện.

~~~python
conditions = {
    "clean": clean_loader,
    "gaussian_sigma_0.02": gaussian_loader_002,
    "gaussian_sigma_0.05": gaussian_loader_005,
    "gaussian_sigma_0.10": gaussian_loader_010,
}

results = {}
for condition, loader in conditions.items():
    results[condition] = evaluate_binary(
        model=model,
        loader=loader,
        device=device,
        threshold=0.5,  # Ngưỡng đã chốt trên validation.
        input_transform=train_fitted_transform,
    )

for condition, metrics in results.items():
    print(
        condition,
        "n=", metrics["n"],
        "accuracy=", round(metrics["accuracy"], 4),
        "precision=", round(metrics["precision"], 4),
        "recall=", round(metrics["recall"], 4),
        "f1=", round(metrics["f1"], 4),
    )
~~~

Các tên `clean_loader`, `gaussian_loader_002`, `device` và `train_fitted_transform` là đối tượng cần tạo trong pipeline của dự án; đoạn mã là **mẫu tích hợp**, không phải chương trình tự tạo mọi loader. Điểm quan trọng là mọi điều kiện dùng **cùng test IDs, nhãn gốc và threshold đã khóa** để phép so sánh có ý nghĩa.

Không chọn threshold 0.5 chỉ vì đây là giá trị trong ví dụ. Nếu threshold được chọn từ validation, phải lưu nó cùng cấu hình model và dùng nhất quán trên clean/noisy test. Nếu mục tiêu là đo đường PR hoặc AP, dùng xác suất/score liên tục thay vì nhãn threshold.

## 12. Tính mức suy giảm và tổng hợp robustness

Sau khi có kết quả clean và nhiều điều kiện, cần xây bảng và công thức tổng hợp rõ ràng.

~~~python
def relative_drop(clean_metric, shifted_metric, eps=1e-12):
    # Metric càng cao càng tốt: accuracy, F1, AP, ...
    return (clean_metric - shifted_metric) / max(abs(clean_metric), eps)

clean_acc = results["clean"]["accuracy"]
for condition, metrics in results.items():
    drop = relative_drop(clean_acc, metrics["accuracy"])
    print(condition, "absolute drop =", clean_acc - metrics["accuracy"],
          "relative drop =", drop)
~~~

Ví dụ, clean F1 = 0.90, F1 dưới noise = 0.72:

- Suy giảm tuyệt đối: \(0.90-0.72=0.18\), tức 18 điểm phần trăm.
- Suy giảm tương đối: \(0.18/0.90=20\%\).

Không dùng cùng công thức dấu cho metric càng thấp càng tốt. Với MAE/RMSE/loss, mức tăng tương đối có thể viết:

\[
\operatorname{RelativeIncrease}
=\frac{L_{\mathrm{shift}}-L_{\mathrm{clean}}}
{\max(|L_{\mathrm{clean}}|,\varepsilon)}.
\]

### 12.1. Mean corruption score

Nếu có \(C\) corruption và \(S\) severity, có thể lấy trung bình:

\[
\overline M_{\mathrm{corr}}
=\frac{1}{CS}\sum_{c=1}^{C}\sum_{s=1}^{S}M_{c,s}.
\]

Nếu số lượng mẫu hoặc mức severity không tương đương, cần cân nhắc trọng số phù hợp thay vì trung bình máy móc. Một corruption xuất hiện thường xuyên trong triển khai có thể cần trọng số cao hơn, nhưng trọng số phải được xác định **trước khi xem test** hoặc dựa trên yêu cầu vận hành độc lập.

### 12.2. Worst-case score

\[
M_{\mathrm{worst}}=\min_{c,s}M_{c,s}
\]

cho metric càng cao càng tốt. Với loss/error, dùng max thay vì min. Worst-case hữu ích để xem giới hạn, nhưng có thể bị chi phối bởi một điều kiện cực đoan hoặc ít mẫu; luôn kèm support và mô tả severity.

### 12.3. Robustness curve theo severity

Vẽ metric theo severity cho từng corruption giúp thấy mô hình suy giảm từ từ hay sụp đột ngột. Có thể tính diện tích dưới đường cong đã chuẩn hóa trên khoảng severity:

\[
R_c=\frac{1}{s_{\max}-s_{\min}}
\int_{s_{\min}}^{s_{\max}}M_{c}(s)\,ds.
\]

Nếu các mức severity rời rạc, dùng quy tắc nội suy/trapezoid và ghi rõ. Đừng so AUC của hai corruption có khoảng severity khác nhau mà không chuẩn hóa.

### 12.4. Bảng báo cáo mẫu

| Điều kiện | Severity | Số mẫu | Accuracy | Precision | Recall | F1 | Suy giảm F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Clean | 0 | Ghi thực tế | Đo | Đo | Đo | Đo | 0 |
| Gaussian noise | Nhẹ | Ghi thực tế | Đo | Đo | Đo | Đo | Tính |
| Gaussian noise | Vừa | Ghi thực tế | Đo | Đo | Đo | Đo | Tính |
| Gaussian noise | Mạnh | Ghi thực tế | Đo | Đo | Đo | Đo | Tính |
| Sensor drift | Theo đơn vị drift | Ghi thực tế | Đo | Đo | Đo | Đo | Tính |

Không điền số giả định vào báo cáo thực nghiệm. Phải lưu confusion matrix hoặc dự đoán theo mẫu để truy nguyên điều kiện nào tạo ra FP/FN.

## 13. Nhiễu nhãn cần một thiết kế đánh giá riêng

**Input corruption** thay đổi \(X\); **label noise** làm nhãn huấn luyện hoặc nhãn quan sát không còn chính xác. Hai trường hợp không nên đánh giá bằng cùng một phép thử.

### 13.1. Kiểm tra khả năng chịu nhiễu nhãn khi huấn luyện

Một thí nghiệm label-noise thường thực hiện:

1. Giữ một tập validation/test có **nhãn tham chiếu đáng tin cậy**.
2. Tạo các phiên bản train có tỷ lệ nhãn bị lật hoặc nhiễu khác nhau (ví dụ 0%, 5%, 10%, 20%).
3. Huấn luyện mô hình riêng trên từng phiên bản train.
4. Đánh giá tất cả mô hình trên **cùng clean test có nhãn đáng tin**.
5. Báo chất lượng theo tỷ lệ label noise, seed và loại nhiễu nhãn.

Với phân loại nhị phân, một mô hình nhiễu đơn giản là lật nhãn với xác suất \(\rho\):

\[
\tilde y=
\begin{cases}
1-y,&\text{với xác suất }\rho,\\
y,&\text{với xác suất }1-\rho.
\end{cases}
\]

Đây là **symmetric label noise**. Trong thực tế, nhiễu có thể phụ thuộc lớp (class-dependent), nhóm, người gán nhãn hoặc độ khó (instance-dependent). Một tỷ lệ lật nhãn đối xứng không đại diện cho mọi kiểu lỗi gán nhãn.

### 13.2. Không làm bẩn nhãn test rồi vẫn coi nhãn đó là sự thật

Nếu thêm noise vào nhãn test rồi dùng nhãn đã bị nhiễu làm ground truth, ta đang đo mức phù hợp với **nhãn lỗi**, không còn đo độ chính xác so với sự thật tham chiếu. Muốn nghiên cứu độ bền trước label noise, cần phân biệt:

- **Nhãn train bị nhiễu:** dùng để kiểm tra quá trình học có chịu được nhãn sai hay không.
- **Nhãn test không chắc chắn:** cần kiểm tra/đối soát bằng người gán nhãn hoặc quy trình adjudication; báo độ tin cậy và bất đồng.
- **Nhãn mục tiêu thay đổi:** đây có thể là concept shift, không đơn thuần là label noise.

Nếu không có nhãn tham chiếu đáng tin, phải nêu rõ giới hạn: metric được tính theo nhãn quan sát, có thể bị ảnh hưởng bởi lỗi nhãn.

## 14. Paired evaluation và độ bất định thống kê

Khi tạo corruption từ cùng các mẫu test gốc, ta có **paired data**. Mỗi mẫu \(i\) có kết quả clean và kết quả dưới điều kiện thay đổi. Có thể so chênh lệch theo mẫu, nhưng phải tôn trọng đơn vị quan sát độc lập.

Ví dụ, với accuracy:

\[
\Delta_i=
\mathbb{1}[\hat y_i^{\mathrm{clean}}=y_i]
-\mathbb{1}[\hat y_i^{\mathrm{shift}}=y_i].
\]

Trung bình \(\Delta_i\) cho biết thay đổi accuracy theo mẫu paired. Để ước lượng độ bất định, có thể bootstrap các **đơn vị độc lập** rồi tính lại chênh lệch metric ở mỗi lần lấy mẫu.

### 14.1. Bootstrap đúng cấp

Nếu test gồm nhiều frame từ cùng clip, nhiều cửa sổ từ cùng máy, hoặc nhiều ảnh từ cùng sản phẩm, các hàng không độc lập. Bootstrap từng hàng có thể làm khoảng tin cậy quá hẹp. Hãy bootstrap theo **clip, máy, sản phẩm, bệnh nhân, phiên hoặc nhóm nguồn** tùy đơn vị suy rộng.

Khi so hai mô hình trên cùng các mẫu, nên dùng cùng bootstrap indices cho cả hai để bảo toàn cấu trúc paired. Báo trung bình chênh lệch, khoảng tin cậy và số nhóm độc lập.

### 14.2. Nhiều seed và nhiều nguồn shift

Một kết quả robustness có thể biến động theo:

- Khởi tạo và thứ tự mini-batch.
- Seed dùng tạo corruption.
- Domain/thiết bị/nhóm nguồn.
- Giai đoạn thời gian.

Nên tách rõ **biến thiên do huấn luyện** và **biến thiên do dữ liệu test**. Ví dụ, chạy 5 seed huấn luyện trên một test set không thay thế việc kiểm tra nhiều domain độc lập; ngược lại, một mô hình trên 5 domain không đo được độ nhạy do khởi tạo.

### 14.3. So sánh mô hình bằng chênh lệch, không chỉ từng điểm riêng

Nếu mô hình A có clean F1 = 0.91 và corrupted F1 = 0.82; mô hình B có clean F1 = 0.88 và corrupted F1 = 0.83, thì:

- A có clean score cao hơn.
- B có corrupted score cao hơn một chút.
- Mức giảm tuyệt đối của A là 0.09; của B là 0.05.

Không có một câu trả lời duy nhất “A robust hơn” hay “B tốt hơn” nếu chưa xác định yêu cầu. Nếu cần chất lượng tối thiểu ở điều kiện xấu, B có thể phù hợp hơn; nếu clean quality quan trọng và điều kiện xấu hiếm, A có thể vẫn được chọn. Cần xem thêm worst-case, chi phí lỗi, coverage và độ bất định.

## 15. Calibration và confidence dưới distribution shift

Khi dữ liệu thay đổi, xác suất đầu ra có thể trở nên sai lệch. Ví dụ, một mô hình dự đoán confidence 0.95 cho nhóm ảnh thiếu sáng nhưng chỉ đúng 70% trên nhóm đó. Nếu sản phẩm dùng confidence để tự động ra quyết định, đây là rủi ro đáng kể.

### 15.1. Brier score

Với dự đoán xác suất nhị phân \(p_i\) và nhãn \(y_i\):

\[
\operatorname{Brier}
=\frac1N\sum_{i=1}^{N}(p_i-y_i)^2.
\]

Brier thấp hơn thường tốt hơn. Nó đánh giá chất lượng xác suất, kết hợp thông tin về calibration và discrimination; không nên diễn giải như calibration thuần túy.

### 15.2. Expected Calibration Error

Chia các dự đoán thành \(K\) bin theo confidence. Với bin \(B_k\), ECE thường được tính:

\[
\operatorname{ECE}
=\sum_{k=1}^{K}\frac{|B_k|}{N}
\left|\operatorname{acc}(B_k)-\operatorname{conf}(B_k)\right|.
\]

ECE phụ thuộc số bin, cách chia bin (equal-width/equal-mass), kích thước mẫu và cách tính confidence. Khi shift, cần vẽ reliability diagram riêng cho từng domain hoặc severity nếu support đủ.

### 15.3. Hiệu chuẩn lại không tự sửa ranking

Temperature scaling hoặc một phép hiệu chuẩn khác có thể cải thiện cách diễn giải xác suất trên validation phù hợp, nhưng không tự khôi phục thông tin đã mất vì corruption, cũng không bảo đảm ranking tốt hơn. Nếu prevalence hoặc quan hệ đặc trưng–nhãn thay đổi, cần kiểm tra lại giả định và dữ liệu.

Không fit calibration mapping trên test rồi báo metric test như một đánh giá độc lập. Nếu cần hiệu chuẩn cho domain mới, phải có tập calibration được phép dùng, tách khỏi test cuối.

## 16. Giám sát sau triển khai và phản ứng với shift

Đánh giá offline là một phần của quy trình; robustness trong sản phẩm cần **giám sát có kiểm soát**.

Các tín hiệu có thể theo dõi:

- Phân bố đặc trưng đầu vào và tỷ lệ giá trị thiếu/ngoài miền.
- Phân bố confidence, tỷ lệ abstain và tỷ lệ cảnh báo.
- Tỷ lệ lớp khi nhãn thực tế có sẵn.
- Metric theo nhóm, domain, thiết bị và thời gian sau khi nhãn được xác minh.
- Thay đổi trong preprocessing, schema, đơn vị hoặc phiên bản nguồn dữ liệu.

### Phản ứng theo mức độ bằng chứng

| Tín hiệu | Hành động phù hợp |
|---|---|
| Input drift nhưng metric có nhãn vẫn ổn định | Tiếp tục theo dõi, kiểm tra nhóm mới và khả năng nhãn đến trễ |
| Confidence tăng bất thường hoặc nhiều mẫu OOD | Tăng kiểm tra thủ công/abstention, xác minh nguồn dữ liệu |
| Metric giảm ở một thiết bị/domain | Điều tra thiết bị, thu thập mẫu đại diện, đánh giá theo nhóm |
| Label/prior shift được xác nhận | Xem lại threshold, calibration và chính sách quyết định |
| Concept shift hoặc quy tắc nhãn thay đổi | Cập nhật định nghĩa mục tiêu, dữ liệu gán nhãn và huấn luyện/đánh giá lại |
| Pipeline/schema thay đổi | Khóa phiên bản, kiểm thử tương thích và đánh giá lại end-to-end |

**Input drift không đồng nghĩa performance drift.** Phân bố \(X\) thay đổi không tự chứng minh mô hình đang sai nhiều hơn; ngược lại, metric có thể giảm mà một thống kê đơn giản trên \(X\) không phát hiện được. Cần kết hợp tín hiệu đầu vào với nhãn thực tế khi có, và tránh tự động huấn luyện lại chỉ vì một chỉ số drift vượt ngưỡng chưa được xác nhận.

## 17. Các lỗi thường gặp khi đánh giá robustness

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ thêm Gaussian noise rồi kết luận robust | Bỏ qua corruption có cấu trúc và domain shift | Xây suite theo nguồn lỗi thực tế |
| Severity cao làm nhãn không còn đúng | Đang đo dữ liệu sai nhãn chứ không phải robustness | Kiểm tra bảo toàn ngữ nghĩa, gán lại nhãn hoặc loại |
| Cùng mẫu gốc xuất hiện ở train và noisy test | Rò rỉ nội dung, kết quả lạc quan | Chia theo sample/entity trước khi tạo biến thể |
| Chọn threshold sau khi xem noisy test | Test tham gia tuning | Chọn policy trên validation và khóa trước test |
| Báo mean corruption duy nhất | Che khuất một corruption rất xấu | Báo từng loại/severity, mean và worst-case |
| Chỉ báo relative drop | Có thể che giấu clean score thấp hoặc support nhỏ | Báo clean score, shifted score và absolute/relative drop |
| Chỉ báo accuracy | Bỏ qua lớp hiếm hoặc chi phí lỗi | Báo per-class recall/F1/AP và confusion matrix |
| Không ghi seed tạo nhiễu | Không tái lập được test corruption | Lưu seed, sample ID và tham số biến đổi |
| Đánh giá frame nhưng triển khai theo event | Metric không phản ánh quyết định thực tế | Gộp event và định nghĩa matching/time tolerance |
| Gọi mọi thay đổi là covariate shift | Chọn sai biện pháp xử lý | Phân tích prior, conditional relation và domain |
| Dùng OOD score như classifier metric | Nhầm hai nhiệm vụ | Báo riêng ID task performance và OOD detection |
| Báo adversarial robustness không có threat model | Kết luận không thể diễn giải | Nêu attack, norm, epsilon, quyền truy cập và mục tiêu |
| Bootstrap từng frame/cửa sổ tương quan | Khoảng tin cậy quá hẹp | Bootstrap theo clip, máy, sự kiện hoặc nhóm độc lập |
| Fit calibration trên test | Đánh giá bị thiên lệch | Dùng validation/calibration split riêng |

## 18. Quy trình thực hiện một robustness study

Một nghiên cứu có thể triển khai theo trình tự:

1. **Xác định phạm vi sử dụng:** mô hình nhận dữ liệu nào, từ thiết bị/đối tượng nào, tại thời điểm nào và đưa ra quyết định gì?
2. **Xác định loại thay đổi:** input noise, corruption, label noise, covariate/prior/concept shift, OOD hay adversarial.
3. **Chọn đơn vị quan sát:** ảnh, sản phẩm, clip, event, ticket, cửa sổ thời gian, node, edge hoặc graph.
4. **Chia dữ liệu trước:** giữ clean test độc lập, time/group/domain split phù hợp; không để các biến thể cùng nguồn lọt qua ranh giới.
5. **Định nghĩa corruption:** tham số, severity, seed, bảo toàn nhãn và cách tạo dữ liệu.
6. **Chốt model và policy:** checkpoint, preprocessing, threshold, top-K hoặc abstention được chọn bằng validation.
7. **Đánh giá theo điều kiện:** clean, từng corruption/severity, domain/time/group và OOD nếu cần.
8. **Tổng hợp metric:** absolute score, absolute/relative drop, mean, worst-case, per-class/group và calibration.
9. **Ước lượng độ bất định:** nhiều seed, paired comparison và bootstrap đúng cấp.
10. **Phân tích lỗi:** xem FP/FN, confidence, support, nhóm bị ảnh hưởng và khả năng nhãn không còn đúng.
11. **Đưa ra quyết định:** chấp nhận giới hạn, bổ sung dữ liệu, tăng abstention, sửa pipeline hoặc huấn luyện lại.
12. **Lưu phiên bản:** model, scaler, corruption config, test manifest, code metric, seed và phần cứng.

### Mẫu báo cáo robustness

| Trường | Nội dung cần ghi |
|---|---|
| Model/version | Kiến trúc, checkpoint, phiên bản preprocessing |
| Đơn vị quan sát | Ví dụ, clip, event, thiết bị, node/edge |
| Clean test | Nguồn, thời gian, số mẫu và support từng lớp |
| Shift/corruption | Loại, tham số, severity, seed |
| Nhãn | Cách xác minh nhãn và bảo toàn ngữ nghĩa |
| Policy | Threshold/top-K/abstention đã chốt từ validation |
| Metrics | Clean/shifted score, absolute/relative drop, worst-case |
| Calibration/OOD | Brier/ECE, AUROC/AUPR/FPR và quy ước positive |
| Uncertainty | Số seed, bootstrap unit, khoảng tin cậy |
| Limitations | Domain chưa thử, support thấp, giả định chưa kiểm chứng |

## 19. Bài tập thực hành

### Bài A — Phân biệt các dạng shift

Một mô hình phân loại lỗi sản phẩm được huấn luyện bằng ảnh từ camera A. Khi triển khai, có bốn hiện tượng:

1. Camera B tạo ảnh tối hơn nhưng đối tượng và định nghĩa lỗi không đổi.
2. Tỷ lệ sản phẩm lỗi tăng từ 1% lên 8%, đặc trưng có điều kiện theo lớp gần như giữ nguyên.
3. Quy định mới thay đổi loại vết xước nào được xem là lỗi.
4. Xuất hiện một loại sản phẩm hoàn toàn chưa có trong tập train.

Hãy ghép từng hiện tượng với covariate/domain shift, label/prior shift, concept shift hoặc OOD; nêu một phép đánh giá phù hợp cho mỗi trường hợp.

### Bài B — Tính mức suy giảm robustness

Một mô hình có clean accuracy **0.96**. Khi thử trên ba điều kiện:

| Điều kiện | Accuracy |
|---|---:|
| Thiếu sáng nhẹ | 0.90 |
| Mờ vừa | 0.84 |
| Nhiễu mạnh | 0.72 |

Hãy tính:

1. Absolute drop và relative drop của từng điều kiện.
2. Mean accuracy trên ba điều kiện.
3. Worst-case accuracy.
4. Giải thích vì sao chỉ báo mean có thể chưa đủ.

### Bài C — Chọn đơn vị đánh giá cho âm thanh

Một mô hình phát hiện tiếng còi chạy trên frame 100 ms. Một tiếng còi kéo dài 2 giây tạo ra nhiều frame dương liên tiếp. Hãy đề xuất:

1. Một metric frame-level.
2. Một metric event-level.
3. Quy tắc gộp frame thành event và cách xử lý cảnh báo trùng.
4. Một nguy cơ khi chia ngẫu nhiên frame vào train/test.

### Bài D — Thiết kế label-noise experiment

Tập train có 10.000 mẫu được gán nhãn, tập test sạch có nhãn đã được xác minh. Nhóm muốn kiểm tra mô hình khi train label noise ở mức 0%, 10%, 20%.

Hãy mô tả quy trình tạo ba phiên bản train, cách huấn luyện, tập dùng để đánh giá và vì sao không nên thêm noise vào nhãn test rồi vẫn coi nhãn đó là ground truth.

### Bài E — Đánh giá OOD và selective prediction

Một classifier có thể trả confidence cao cho ảnh sản phẩm chưa từng gặp. Hãy nêu:

1. Vì sao max softmax probability không đủ để chứng minh ảnh thuộc ID?
2. Hai metric có thể dùng cho OOD detection.
3. Hai nhóm metric cần báo riêng cho ID classification và OOD handling.
4. Coverage và selective risk giúp giải thích quyết định từ chối như thế nào?

### Bài F — Phân tích kết quả hai mô hình

Hai mô hình được đánh giá trên cùng clean test và corruption test:

| Mô hình | Clean F1 | F1 khi shift | Worst-group recall |
|---|---:|---:|---:|
| A | 0.92 | 0.78 | 0.55 |
| B | 0.89 | 0.82 | 0.74 |

Hãy tính absolute/relative F1 drop của mỗi mô hình. Nếu hệ thống yêu cầu worst-group recall ít nhất 0.70, mô hình nào đáp ứng? Vì sao không nên chọn chỉ dựa trên clean F1?

## 20. Tự đối chiếu

**Bài A:**

1. Ảnh tối hơn với quan hệ nhãn gần như không đổi: có thể là **covariate shift** hoặc domain shift từ camera B. Dùng domain test riêng, đo accuracy/per-class recall theo camera và mức thiếu sáng.
2. Tỷ lệ lỗi tăng nhưng phân bố đầu vào theo lớp gần giữ nguyên: **label/prior shift**. Đánh giá theo prevalence mới, precision, calibration và chính sách threshold.
3. Quy định vết xước thay đổi: **concept shift** vì định nghĩa/quan hệ nhãn thay đổi. Cần gán nhãn theo quy định mới và đánh giá trên test mới.
4. Loại sản phẩm chưa có: có thể là **OOD** đối với phạm vi lớp đã biết. Đánh giá OOD detection, tỷ lệ từ chối và xử lý fallback.

**Bài B:** absolute drop lần lượt là \(0.96-0.90=0.06\), \(0.96-0.84=0.12\), \(0.96-0.72=0.24\). Relative drop lần lượt là \(0.06/0.96=6.25\%\), \(12.5\%\), \(25\%\). Mean accuracy ba điều kiện là \((0.90+0.84+0.72)/3=0.82\). Worst-case accuracy là 0.72. Mean chưa đủ vì nhiễu mạnh có thể không chấp nhận được dù hai điều kiện còn lại tốt; cần báo từng điều kiện và mức severity.

**Bài C:** có thể báo frame-level precision/recall/F1; event-level precision/recall hoặc false alarms/hour. Gộp các frame dương liên tiếp thành một event theo khoảng nghỉ tối đa, quy tắc onset/offset và dung sai thời gian đã định trước; gộp cảnh báo trùng trong cùng sự kiện. Chia frame ngẫu nhiên có thể để frame gần nhau của cùng clip/sự kiện lọt vào cả train và test, gây leakage.

**Bài D:** tạo ba bản train từ cùng mẫu gốc với seed và quy tắc lật nhãn được lưu, lần lượt 0%, 10%, 20%; có thể thử symmetric hoặc class-dependent noise. Huấn luyện model riêng với cùng pipeline/seed/budget. Đánh giá mọi model trên **test sạch có nhãn đã xác minh**. Nếu làm bẩn nhãn test, metric sẽ đo sự phù hợp với nhãn sai thay vì độ đúng theo ground truth.

**Bài E:** softmax được chuẩn hóa trong các lớp đã biết nên vẫn có thể phân bố xác suất cao cho OOD. Có thể đo AUROC và AUPR (ghi rõ positive là OOD hay ID), hoặc FPR@95TPR. Báo riêng ID classification metrics và OOD detection/handling metrics. Coverage là tỷ lệ mẫu được mô hình chấp nhận; selective risk là lỗi trên phần đã chấp nhận. Cần báo cả hai để thấy đổi lại bao nhiêu mẫu bị từ chối để giảm rủi ro.

**Bài F:** A có absolute drop \(0.92-0.78=0.14\), relative drop \(0.14/0.92\approx15.22\%\). B có absolute drop \(0.89-0.82=0.07\), relative drop \(0.07/0.89\approx7.87\%\). A worst-group recall 0.55 không đạt yêu cầu 0.70; B đạt 0.74. Theo ràng buộc đã nêu, B phù hợp hơn dù clean F1 thấp hơn. Cần xem thêm support nhóm, độ bất định và chi phí vận hành.

## 21. Ghi nhớ

- **Robustness luôn gắn với một phạm vi thay đổi được xác định**, không phải lời khẳng định mô hình đúng trong mọi điều kiện.
- Phân biệt **input noise, corruption, label noise, covariate/prior/concept shift, domain/time shift, OOD và adversarial perturbation**.
- Bộ test cần có clean baseline, nhiều corruption/severity, domain/time/group test và OOD khi phù hợp; bảo đảm biến đổi giữ nhãn hoặc gán lại nhãn.
- Báo **metric tuyệt đối, absolute/relative drop, mean, worst-case và worst-group**, cùng support của từng điều kiện.
- Với phân loại, theo dõi precision/recall/F1, calibration và risk–coverage; OOD detection là nhiệm vụ riêng với quy ước score/positive rõ ràng.
- Chọn đúng **đơn vị đánh giá** cho ảnh, box, pixel, clip, event, ticket, cửa sổ, node, edge hoặc graph; không xem các quan sát tương quan là độc lập tùy tiện.
- **Validation chọn model và policy; test độc lập đánh giá sau khi chốt.** Lưu seed, sample IDs, corruption config, preprocessing và phiên bản model để tái lập.
- Kết quả robustness cần dẫn tới quyết định cụ thể: thu thập dữ liệu, sửa pipeline, tăng giám sát, từ chối dự đoán, cập nhật calibration hoặc huấn luyện lại.

Đánh giá robustness có giá trị khi mô hình được thử trước **những thay đổi có khả năng xảy ra trong môi trường sử dụng**, theo đúng đơn vị và metric của quyết định thực tế. Một báo cáo rõ ràng về điều kiện sạch, điều kiện shift, mức suy giảm và giới hạn còn lại giúp nhóm phát triển biết mô hình đáng tin ở đâu, dễ thất bại ở đâu và cần cải thiện điều gì tiếp theo.
