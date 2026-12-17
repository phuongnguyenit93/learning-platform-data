# Đánh giá độ tương đồng giữa miền nguồn và miền đích

## 1. Vì sao cần đo độ tương đồng giữa hai miền?

Học chuyển giao (transfer learning) tận dụng kiến thức đã học từ một miền nguồn (source domain) để cải thiện mô hình trên miền đích (target domain). Ví dụ, một backbone được huấn luyện trên ảnh tự nhiên có thể được điều chỉnh cho ảnh sản phẩm; mô hình nhận dạng tiếng nói trong phòng thu có thể được chuyển sang âm thanh ngoài đường; mô hình dự báo chuỗi thời gian ở một cửa hàng có thể được chuyển sang cửa hàng khác.

Chuyển giao có lợi khi biểu diễn, cấu trúc hoặc quy luật học từ nguồn còn hữu ích cho mục tiêu đích. Nhưng hai tập dữ liệu nhìn giống nhau chưa chắc có cùng quan hệ giữa input và label. Ngược lại, ảnh nguồn và ảnh đích có thể khác màu sắc, độ phân giải hoặc thiết bị thu nhưng vẫn chia sẻ đặc trưng ngữ nghĩa quan trọng.

Vì vậy, **độ tương đồng giữa miền nguồn và miền đích không phải một con số duy nhất**. Cần xem xét phân phối input, phân phối nhãn, quan hệ input-label, không gian hỗ trợ (support), chất lượng dữ liệu, biểu diễn mà mô hình học được và mục tiêu downstream. Đánh giá này giúp chọn cách chuyển giao, dự đoán nguy cơ negative transfer và thiết kế thí nghiệm kiểm chứng.

Trong chương **Học chuyển giao** của module **AI_DEEP_LEARNING**, bài học này tập trung đánh giá độ tương đồng giữa miền nguồn và miền đích. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Độ giống nhau của input chỉ là một phần của transferability. Câu hỏi quan trọng là kiến thức nguồn có giúp dự đoán đúng mục tiêu đích hay không, trên một protocol đánh giá không leakage.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Định nghĩa source domain và target domain theo phân phối dữ liệu và tác vụ.
- Phân biệt covariate shift, label shift, concept shift và domain shift tổng quát.
- Đánh giá support overlap, label-space compatibility và task similarity.
- Sử dụng domain classifier/proxy A-distance, MMD, CORAL và Wasserstein distance.
- Phân biệt marginal similarity với class-conditional similarity.
- Đọc metric trong feature space và hiểu giới hạn của từng phép đo.
- Thiết kế protocol so sánh source-only, frozen encoder, fine-tuning và target-only baselines.
- Nhận biết negative transfer và chọn chiến lược theo dữ liệu, nhãn và mức độ dịch chuyển.

## 2. Định nghĩa miền nguồn và miền đích

### 2.1. Domain và task

Một miền có thể được mô tả bởi:

\[
\mathcal D=(\mathcal X,P(X)),
\]

trong đó \(\mathcal X\) là không gian input và \(P(X)\) là phân phối biên của input. Một tác vụ thường được mô tả bởi:

\[
\mathcal T=(\mathcal Y,f),
\]

trong đó \(\mathcal Y\) là không gian nhãn và \(f\) là quy luật dự đoán hoặc phân phối có điều kiện \(P(Y\mid X)\).

Source và target:

\[
\mathcal D_s=(\mathcal X_s,P_s(X)),\qquad
\mathcal D_t=(\mathcal X_t,P_t(X)),
\]

\[
\mathcal T_s=(\mathcal Y_s,P_s(Y\mid X)),\qquad
\mathcal T_t=(\mathcal Y_t,P_t(Y\mid X)).
\]

Trong nhiều bài toán, \(\mathcal X_s=\mathcal X_t\) và \(\mathcal Y_s=\mathcal Y_t\), nhưng các phân phối có thể khác. Trong bài toán khác, label spaces chỉ giao nhau một phần hoặc target có lớp mới.

### 2.2. Ví dụ

| Miền nguồn | Miền đích | Khác biệt cần kiểm tra |
| --- | --- | --- |
| Ảnh sản phẩm studio | Ảnh sản phẩm từ điện thoại | Ánh sáng, nền, góc chụp, độ phân giải |
| Tiếng nói phòng thu | Tiếng nói ngoài đường | Nhiễu, microphone, accent, khoảng cách |
| Văn bản tin tức | Văn bản hỗ trợ khách hàng | Vocabulary, phong cách, ý định và nhãn |
| Chuỗi thời gian một nhà máy | Chuỗi thời gian nhà máy khác | Sensor, sampling rate, operating regime |
| Đồ thị citation học thuật | Đồ thị citation ở lĩnh vực khác | Node/edge types, degree, semantics, thời gian |

Không nên gọi mọi khác biệt là covariate shift. Chẳng hạn, nếu cùng một câu được gán nhãn theo guideline khác nhau, thay đổi nằm ở quan hệ input-label hoặc định nghĩa task, không chỉ ở phân phối input.

### 2.3. Độ tương đồng phụ thuộc vào mục tiêu

Hai miền có thể:

- Gần nhau trong pixel space nhưng khác nhãn.
- Xa nhau trong pixel space nhưng có cùng đặc trưng ngữ nghĩa.
- Có phân phối input tương tự nhưng class priors khác.
- Có cùng label set nhưng ranh giới quyết định khác.
- Có embedding gần nhau nhưng target có lớp mới chưa xuất hiện ở source.

Do đó, cần xác định task trước khi chọn metric similarity. Metric tốt cho image style transfer không nhất thiết phù hợp cho cross-domain classification hoặc forecasting.

## 3. Các dạng distribution shift

### 3.1. Covariate shift

Covariate shift xảy ra khi phân phối input thay đổi nhưng quan hệ nhãn có điều kiện được giả định giữ nguyên:

\[
\boxed{
P_s(X)\ne P_t(X),\qquad
P_s(Y\mid X)=P_t(Y\mid X).
}
\]

Ví dụ, ảnh đích tối hơn ảnh nguồn nhưng đối tượng và quy tắc gán nhãn không đổi. Nếu có support overlap và các giả định cần thiết, có thể dùng importance weighting:

\[
w(x)=\frac{p_t(x)}{p_s(x)}.
\]

Khi đó risk trên target có thể được ước lượng bằng các mẫu source có trọng số. Cách này không giải quyết được vùng target có xác suất dương nhưng source không có support; tỷ số cũng có thể rất lớn và gây variance cao.

### 3.2. Label shift (prior probability shift)

Label shift xảy ra khi class prior thay đổi, còn class-conditional input distribution được giả định giữ nguyên:

\[
\boxed{
P_s(Y)\ne P_t(Y),\qquad
P_s(X\mid Y)=P_t(X\mid Y).
}
\]

Ví dụ, nguồn có tỷ lệ ảnh sản phẩm loại A và B gần bằng nhau, trong khi target có nhiều ảnh loại A hơn. Classifier có thể cần hiệu chỉnh posterior theo prior target, nhưng phải ước lượng class prior target đáng tin cậy.

### 3.3. Concept shift

Concept shift xảy ra khi quan hệ giữa input và nhãn thay đổi:

\[
\boxed{
P_s(Y\mid X)\ne P_t(Y\mid X).
}
\]

Ví dụ, cùng một tín hiệu sensor nhưng quy tắc cảnh báo ở nhà máy đích đã thay đổi; hoặc một từ trong văn bản có ý nghĩa khác trong domain chuyên ngành. Chỉ align marginal input distributions không thể sửa một quy tắc nhãn đã đổi.

### 3.4. General distribution shift

Trong thực tế, nhiều thành phần có thể thay đổi cùng lúc:

\[
P_s(X,Y)\ne P_t(X,Y).
\]

Covariate shift, label shift và concept shift là những mô hình hóa khác nhau cho một số trường hợp. Dữ liệu thực thường không thỏa hoàn toàn một giả định đơn giản; cần kiểm tra thay vì gán nhãn loại shift chỉ từ một metric.

### 3.5. Domain shift theo thời gian

Phân phối target có thể trôi theo thời gian (temporal drift), ví dụ nhu cầu khách hàng, sensor hoặc ngôn ngữ thay đổi. Một target dataset thu thập trong một tháng có thể không đại diện cho tháng tiếp theo. Đánh giá nên dùng chronological split hoặc rolling-origin evaluation nếu deployment dự báo tương lai.

### 3.6. Bảng nhận diện

| Dạng shift | Thành phần thay đổi | Giả định thường dùng | Hướng xử lý có thể khảo sát |
| --- | --- | --- | --- |
| Covariate | \(P(X)\) | \(P(Y\mid X)\) ổn định | Reweighting, feature alignment, robust training |
| Label shift | \(P(Y)\) | \(P(X\mid Y)\) ổn định | Prior estimation, posterior correction |
| Concept shift | \(P(Y\mid X)\) | Không ổn định | Target labels, recalibration/retraining |
| Support shift | Vùng input có thể xuất hiện | Có thể thiếu overlap | Thu thập target data, open-set handling |
| Temporal drift | Các phân phối đổi theo thời gian | Có thể không stationary | Time-aware validation, monitoring, adaptation |

## 4. Support overlap và khả năng chuyển giao

### 4.1. Support là gì?

Support của phân phối \(P(X)\) là vùng input có xác suất xuất hiện. Trong bài toán liên tục, có thể hiểu trực giác là vùng mà mật độ dữ liệu khác 0 hoặc đủ lớn.

Nếu target có vùng input quan trọng mà source chưa từng bao phủ, mô hình source phải ngoại suy. Một distance trung bình nhỏ vẫn có thể che giấu vùng target hiếm nhưng quan trọng.

### 4.2. Overlap

Một khái niệm tổng quát là overlap giữa source và target densities:

\[
\mathcal O=\int \min(p_s(x),p_t(x))\,dx.
\]

Overlap cao nghĩa là hai phân phối chia sẻ nhiều khối lượng xác suất. Với dữ liệu nhiều chiều, density thường không thể ước lượng trực tiếp đáng tin; có thể dùng proxy trong feature space, domain classifier hoặc nearest-neighbor coverage.

### 4.3. Vì sao support quan trọng?

Importance weighting cần \(p_s(x)>0\) ở vùng target có \(p_t(x)>0\). Nếu điều kiện này vi phạm, \(p_t(x)/p_s(x)\) không xác định hoặc không ổn định. Fine-tuning bằng ít target labels cũng khó sửa vùng target hoàn toàn mới nếu encoder không tạo được feature hữu ích.

### 4.4. Local overlap và subgroup

Không chỉ đo overlap tổng thể. Cần phân tích theo class hoặc nhóm nhãn, thiết bị/site/địa lý, thời gian/mùa vụ/operating regime và nhóm chất lượng dữ liệu. Target có thể overlap tốt với source ở lớp phổ biến nhưng thiếu support ở lớp hiếm. Một metric trung bình sẽ không thể hiện đầy đủ rủi ro này.

## 5. Label-space và task compatibility

### 5.1. Label spaces giống nhau

Transfer classification đơn giản nhất thường giả định:

\[
\mathcal Y_s=\mathcal Y_t.
\]

Ví dụ, cả source và target đều phân loại 10 loại sản phẩm theo cùng taxonomy. Tuy vậy, cùng tên lớp không bảo đảm guideline hoặc ranh giới lớp giống nhau; cần kiểm tra định nghĩa nhãn.

### 5.2. Label spaces giao nhau một phần

Nếu:

\[
\mathcal Y_s\cap\mathcal Y_t\ne\varnothing,
\qquad
\mathcal Y_s\ne\mathcal Y_t,
\]

target có thể có lớp mới hoặc source có lớp không tồn tại ở target. Cần xác định đây là partial transfer, open-set hoặc universal domain adaptation; không nên ép mọi target sample vào một lớp source gần nhất.

### 5.3. Label mapping

Hai dataset có thể dùng tên lớp khác nhau nhưng có thể ánh xạ về taxonomy chung. Ví dụ, source phân loại “xe con”, “xe tải”, “xe buýt”, trong khi target chỉ có “phương tiện”. Mapping cần được định nghĩa rõ và có thể làm mất độ chi tiết.

Nếu target label gộp nhiều source classes, có thể tổng hợp xác suất source classes thành target class. Nếu target tách một source class thành nhiều lớp con, chỉ source labels không đủ để phân biệt lớp mới; cần target supervision hoặc thông tin bổ sung.

### 5.4. Task similarity

Task similarity hỏi liệu feature và decision structure hữu ích cho source có còn hữu ích cho target hay không. Hai miền có thể có input distributions khá gần nhưng task khác nhau, ví dụ cùng ảnh y tế nhưng một task phân loại bệnh và task kia phân đoạn cơ quan.

Transferability do đó phụ thuộc cả domain và task. Nên đánh giá bằng baseline trên target validation labels nếu có, hoặc một tập target labels nhỏ được thiết kế đại diện.

## 6. Đo similarity trong input space và feature space

### 6.1. Input-space comparison

Với dữ liệu số có cùng feature schema, có thể so mean, variance, quantiles, missingness, histogram, empirical CDF, correlation/covariance, tỷ lệ outlier, range và clipping. Các thống kê này dễ diễn giải nhưng chỉ phát hiện khác biệt theo những đặc trưng đã đo.

Với ảnh thô, khoảng cách pixel thường nhạy với ánh sáng, crop và alignment; không nhất thiết phản ánh semantic similarity.

### 6.2. Feature-space comparison

Dùng một encoder chung \(f\) để ánh xạ source/target:

\[
z_s=f(x_s),\qquad z_t=f(x_t).
\]

Sau đó đo distribution distance trên \(z_s,z_t\). Encoder có thể là backbone pretrained trên dữ liệu lớn, encoder tự giám sát, encoder source-trained hoặc một representation cố định được chọn trước.

Kết quả phụ thuộc encoder. Nếu encoder đã học domain-specific shortcuts, feature-space distance có thể che giấu hoặc phóng đại khác biệt. Nên thử nhiều representation khi quyết định quan trọng.

### 6.3. So sánh theo class

Nếu có source và target labels, tính distance riêng từng lớp:

\[
d_k=d(P_s(Z\mid Y=k),P_t(Z\mid Y=k)).
\]

Đây là cách phát hiện class-conditional mismatch mà marginal distance có thể bỏ qua. Nếu target không có labels, có thể dùng pseudo-labels nhưng phải báo confidence, uncertainty và bias do model tạo pseudo-label.

### 6.4. Feature similarity không phải task similarity

Hai domains có thể có embedding distributions gần nhau nhưng class boundaries khác. Vì thế feature alignment cần được kiểm tra cùng linear probe hoặc target validation performance, class-conditional distributions, label mapping, confusion matrix và calibration theo subgroup.

## 7. Domain classifier và proxy A-distance

### 7.1. Ý tưởng

Gộp source features và target features, gán nhãn domain: 0 cho source và 1 cho target. Huấn luyện classifier dự đoán domain từ features. Nếu classifier khó phân biệt hai miền, chúng có thể gần nhau trong representation space đối với classifier family đó. Nếu classifier phân biệt rất tốt, có dấu hiệu domain shift.

### 7.2. Proxy A-distance

Một định nghĩa thường dùng:

\[
\boxed{
\hat d_A=2(1-2\hat\epsilon),
}
\]

trong đó \(\hat\epsilon\) là lỗi kiểm tra của domain classifier tốt nhất trong một hypothesis class đã chọn, với hai domain được cân bằng. Khi classifier chỉ đạt chance error \(\epsilon=0.5\), proxy distance bằng 0. Khi classifier phân biệt hoàn hảo, \(\epsilon=0\), proxy distance bằng 2.

Trong thực hành, dùng validation/test domain split độc lập với tập huấn luyện classifier. Nếu error lớn hơn 0,5 do classifier dự đoán ngược chiều, có thể đảo nhãn dự đoán hoặc dùng \(\min(\epsilon,1-\epsilon)\) để tính proxy.

### 7.3. Ưu điểm

- Dễ áp dụng trong feature space nhiều chiều.
- Không cần ước lượng density trực tiếp.
- Có thể dùng nhiều classifier capacity để khảo sát mức độ phân biệt domain.
- Cho phép kiểm tra representation trước và sau adaptation.

### 7.4. Hạn chế

- Phụ thuộc classifier family, capacity, regularization và sample size.
- Domain classifier yếu có thể cho error gần 0,5 dù hai miền khác nhau.
- Classifier quá mạnh có thể học artifact hoặc sample source identifiers.
- Hai miền không phân biệt được không có nghĩa label function giống nhau.
- Mất cân bằng số lượng source/target làm accuracy và error khó diễn giải nếu không xử lý.

### 7.5. Classifier two-sample test

Domain classifier cũng là một dạng classifier two-sample test. Cần chia train/validation theo sample hoặc group, tránh cùng subject/session xuất hiện ở cả hai phía. Nếu dữ liệu có nhóm phụ thuộc, random row split có thể khiến classifier nhận diện group leakage thay vì domain shift.

## 8. Maximum Mean Discrepancy (MMD)

### 8.1. Định nghĩa

MMD đo khoảng cách giữa hai phân phối bằng cách so mean embeddings của chúng trong reproducing kernel Hilbert space:

\[
\boxed{
\operatorname{MMD}^2(P,Q)
=\mathbb E_{x,x'\sim P}[k(x,x')]
+\mathbb E_{y,y'\sim Q}[k(y,y')]
-2\mathbb E_{x\sim P,y\sim Q}[k(x,y)].
}
\]

Với kernel characteristic thích hợp, MMD bằng 0 khi hai phân phối bằng nhau. Trong thực hành, thường dùng RBF/Gaussian kernel:

\[
k(x,y)=\exp\left(-\frac{\|x-y\|_2^2}{2\sigma^2}\right).
\]

### 8.2. Empirical estimate

Một estimator biased nhưng đơn giản:

\[
\widehat{\operatorname{MMD}}_b^2
=\frac1{n^2}\sum_{i,j}k(x_i,x_j)
+\frac1{m^2}\sum_{i,j}k(y_i,y_j)
-\frac{2}{nm}\sum_{i,j}k(x_i,y_j).
\]

Estimator này có thể có bias hữu hạn mẫu nhưng dễ triển khai. Unbiased U-statistic loại các diagonal terms ở hai tổng within-domain; có thể hơi âm do noise mẫu dù MMD population không âm.

### 8.3. Kernel bandwidth

RBF bandwidth \(\sigma\) ảnh hưởng mạnh đến MMD. Bandwidth quá nhỏ khiến kernel gần như bằng 0 giữa hầu hết điểm khác nhau; bandwidth quá lớn khiến kernel gần hằng số và khó phân biệt distributions.

Median heuristic thường lấy median khoảng cách cặp trên một sample gộp để khởi tạo bandwidth. Nên báo bandwidth, kernel, estimator và có thể khảo sát nhiều bandwidth.

### 8.4. Diễn giải

MMD nhỏ cho thấy hai phân phối gần nhau theo kernel và representation đã chọn. Nó không chứng minh class-conditional distributions hoặc decision boundary giống nhau. Nên tính MMD tổng thể và theo class/subgroup khi có labels.

## 9. CORAL: căn chỉnh covariance

### 9.1. Ý tưởng

CORAL (Correlation Alignment) căn chỉnh covariance giữa source và target features. Với ma trận feature đã center \(X_s\in\mathbb R^{n_s\times d}\), \(X_t\in\mathbb R^{n_t\times d}\):

\[
C_s=\frac{1}{n_s-1}X_s^\top X_s,\qquad
C_t=\frac{1}{n_t-1}X_t^\top X_t.
\]

CORAL loss thường viết:

\[
\boxed{
\mathcal L_{\mathrm{CORAL}}
=\frac{1}{4d^2}\|C_s-C_t\|_F^2.
}
\]

### 9.2. CORAL đo điều gì?

CORAL so sánh phương sai từng chiều và tương quan tuyến tính giữa các chiều trong feature space. Nó không trực tiếp so sánh mọi moment hoặc mọi cấu trúc phi tuyến của hai phân phối.

### 9.3. Ưu điểm và hạn chế

Ưu điểm:

- Dễ tính và có thể dùng làm loss trong quá trình adaptation.
- Không cần target labels để căn chỉnh covariance.
- Có thể áp dụng lên intermediate features.

Hạn chế:

- Cần đủ samples để covariance ổn định.
- Không phân biệt class nếu chỉ align marginal covariance.
- Có thể align nhầm các lớp khác nhau khi class priors/conditional distributions khác.
- Covariance gần nhau không bảo đảm distributions giống nhau.

CORAL nên được đánh giá cùng class-conditional metrics và target task performance.

## 10. Wasserstein distance và các phép đo khác

### 10.1. Wasserstein-1 distance

Wasserstein-1 distance (Earth Mover's Distance) đo chi phí tối thiểu để biến một phân phối thành phân phối khác:

\[
\boxed{
W_1(P,Q)=
\inf_{\gamma\in\Pi(P,Q)}
\mathbb E_{(x,y)\sim\gamma}[\|x-y\|].
}
\]

\(\Pi(P,Q)\) là tập các joint distributions có marginal lần lượt là \(P,Q\). Trực giác: cần “di chuyển” bao nhiêu khối lượng xác suất và với khoảng cách bao nhiêu.

Wasserstein distance có thể phản ánh hình học support tốt hơn một số divergence khi distributions ít overlap, nhưng ước lượng trong chiều cao khó và phụ thuộc metric/cost trong feature space.

### 10.2. Jensen-Shannon và KL divergence

KL divergence không đối xứng và có thể vô hạn khi một phân phối đặt xác suất dương ở vùng phân phối kia bằng 0. Jensen-Shannon divergence đối xứng và bị chặn, nhưng trong high-dimensional sample settings vẫn khó ước lượng trực tiếp.

Không nên chọn metric chỉ vì công thức quen thuộc. Cần xem metric có estimator đáng tin trên số mẫu, dimension và support của dữ liệu hiện có không.

### 10.3. Standardized mean difference

Với feature dimension \(j\), có thể tính:

\[
\operatorname{SMD}_j=
\frac{\mu_{s,j}-\mu_{t,j}}
{\sqrt{(s_{s,j}^2+s_{t,j}^2)/2}}.
\]

SMD dễ diễn giải cho từng feature, hữu ích trong kiểm tra dữ liệu tabular hoặc feature-engineered. Nó không đo đầy đủ tương quan và cấu trúc đa biến.

### 10.4. Population Stability Index

PSI so sánh tỷ lệ mẫu trong các bins giữa hai miền:

\[
\operatorname{PSI}=
\sum_b (p_{t,b}-p_{s,b})
\log\frac{p_{t,b}}{p_{s,b}}.
\]

PSI có thể dùng để monitoring feature drift, nhưng phụ thuộc cách chia bins, smoothing khi bin rỗng và không đo trực tiếp task similarity. Các ngưỡng diễn giải phổ biến chỉ là heuristic theo ngành, không phải kiểm định phổ quát.

### 10.5. Không có một metric tối ưu cho mọi trường hợp

| Metric | Chủ yếu đo | Điểm mù cần nhớ |
| --- | --- | --- |
| Domain classifier / proxy A-distance | Khả năng phân biệt source-target | Phụ thuộc classifier và không kiểm tra label function |
| MMD | Distribution distance theo kernel | Nhạy bandwidth và representation |
| CORAL | Mean/covariance structure sau centering | Không nắm mọi khác biệt phi tuyến/class-conditional |
| Wasserstein | Khoảng cách có xét geometry/support | Ước lượng khó ở chiều cao |
| SMD/PSI | Drift từng feature/bin | Không phản ánh đầy đủ cấu trúc joint |
| Class-conditional distance | Khác biệt trong từng lớp | Cần labels hoặc pseudo-labels đáng tin |

## 11. Marginal similarity và class-conditional similarity

### 11.1. Vì sao marginal alignment có thể gây hại?

Giả sử source có hai lớp nằm ở hai cụm rõ ràng. Target thay đổi class proportions hoặc hai cụm dịch chuyển khác hướng. Một phép align toàn bộ marginal \(P(Z)\) có thể làm hai cụm chồng lên nhau, dù mục tiêu là giữ ranh giới phân loại.

Đặc biệt khi label shift, marginal source và target khác nhau một phần vì class priors khác. Cố làm chúng giống hệt nhau có thể xóa bỏ khác biệt có ý nghĩa.

### 11.2. Conditional alignment

Nếu có nhãn:

\[
d_{\mathrm{cond}}
=\sum_{k}w_k\,
d(P_s(Z\mid Y=k),P_t(Z\mid Y=k)).
\]

Trọng số \(w_k\) có thể cân bằng giữa lớp hoặc theo phân phối mục tiêu tùy mục tiêu đánh giá. Cần báo cách chọn \(w_k\), nhất là khi lớp hiếm.

### 11.3. Target labels không có sẵn

Trong unsupervised domain adaptation, target labels không được dùng để train. Có thể dùng pseudo-labels, clustering hoặc confidence-based grouping để ước lượng conditional similarity, nhưng pseudo-label errors có thể tự củng cố; lớp target mới có thể bị gán nhầm vào lớp source; confidence cao không bảo đảm nhãn đúng khi domain shift mạnh.

Phải giữ một target validation/test set có nhãn độc lập nếu protocol cho phép đánh giá cuối cùng.

### 11.4. Kiểm tra class prior

Nếu nghi label shift, ước lượng target class prior bằng confusion matrix trên validation source hoặc các phương pháp label-shift estimation. Cần kiểm tra classifier calibration và invertibility/conditioning của confusion matrix; nếu classifier yếu, prior estimates có thể rất nhiễu.

## 12. Quy trình đánh giá độ tương đồng có hệ thống

### Bước 1 — Xác định mục tiêu chuyển giao

Ghi rõ source task và target task, label spaces và mapping, input schema/units/preprocessing, target có nhãn hay không, nhãn có được dùng để tune không, và chuyển giao inductive/transductive/domain adaptation.

### Bước 2 — Kiểm tra chất lượng và provenance

Kiểm tra duplicate, missing values, corrupted samples, sampling policy, device/site, time range, annotation guidelines và data collection process. Nhiều “domain shifts” thực chất là khác biệt preprocessing hoặc lỗi dữ liệu.

### Bước 3 — So sánh thống kê input

Tính feature summary, quantiles, histograms, SMD, PSI, missingness và subgroup frequencies. Trực quan hóa distribution nhưng không chỉ dựa vào t-SNE/UMAP vì kết quả phụ thuộc hyperparameters và có thể bóp méo khoảng cách toàn cục.

### Bước 4 — So sánh representation

Chạy cùng frozen encoder cho source và target; tính domain classifier, MMD, CORAL và nearest-neighbor overlap. Nếu quyết định quan trọng, thử hơn một encoder: pretrained tổng quát, source-trained và self-supervised.

### Bước 5 — Kiểm tra class-conditional/task similarity

Nếu target labels được phép dùng cho diagnostics, tính class-conditional distances, class priors, confusion matrix và calibration. Nếu không có labels, ghi rõ giới hạn và dùng pseudo-label diagnostics như tín hiệu không chắc chắn.

### Bước 6 — Đo transferability thực nghiệm

So sánh các baseline trên cùng target validation protocol:

1. Random initialization / target-only training.
2. Source model zero-shot hoặc source-only.
3. Frozen source encoder + target linear head.
4. Partial fine-tuning.
5. Full fine-tuning.
6. Domain adaptation/reweighting nếu có lý do.

Đo metric target task, learning curves theo số lượng target labels và chi phí huấn luyện. Nếu source initialization kém target-only baseline, có thể có negative transfer.

### Bước 7 — Phân tích subgroup và độ bất định

Báo hiệu quả theo class, device, site, time period và nhóm chất lượng. Dùng bootstrap confidence intervals hoặc nhiều seeds khi phù hợp. Một mean score tốt có thể che giấu lỗi nghiêm trọng trên subgroup nhỏ.

### Bước 8 — Quyết định và monitoring

Chọn chiến lược dựa trên cả distribution diagnostics lẫn validation transfer. Sau triển khai, theo dõi drift và performance khi có labels mới; similarity đo trước deployment không bảo đảm phân phối sẽ cố định.

## 13. Từ similarity đến chiến lược transfer learning

| Chẩn đoán | Hướng thử nghiệm | Cảnh báo |
| --- | --- | --- |
| Input và task rất gần | Frozen encoder hoặc fine-tune nhẹ | Vẫn kiểm tra label mapping |
| Covariate shift, conditional relation tương đối ổn | Reweighting, normalization hoặc feature alignment | Kiểm tra support overlap và weight variance |
| Label prior khác, class-conditionals gần | Prior correction/calibration | Cần ước lượng prior đáng tin |
| Một số classes dịch chuyển mạnh | Class-conditional adaptation hoặc target fine-tuning | Pseudo-labels có thể sai |
| Concept shift | Thu thập target labels, cập nhật head hoặc retrain | Marginal alignment không sửa được task đổi |
| Target có classes mới | Open-set/partial transfer, unknown detection | Không ép unknown vào source class |
| Support overlap thấp | Thu thập dữ liệu, mở rộng pretraining hoặc đổi nguồn | Reweighting không tạo ra support còn thiếu |
| Không rõ loại shift | Chạy baselines và ablations | Không chọn adaptation chỉ từ một distance |

### 13.1. Freeze hay fine-tune?

- Freeze encoder giúp giảm overfitting khi target labels ít và feature còn phù hợp.
- Partial fine-tuning cho phép điều chỉnh các tầng gần output trong khi giữ phần nền.
- Full fine-tuning linh hoạt hơn nhưng cần dữ liệu/regularization và có nguy cơ catastrophic forgetting.
- Discriminative learning rates có thể dùng learning rate nhỏ cho tầng thấp và lớn hơn cho head.

### 13.2. Reweighting

Nếu covariate shift assumption hợp lý, importance weighting điều chỉnh contribution của source samples theo mức độ đại diện cho target. Cần clip hoặc regularize weights khi tỷ số lớn; báo effective sample size để biết số mẫu source hữu hiệu sau weighting.

### 13.3. Feature alignment

MMD, CORAL hoặc adversarial domain adaptation có thể căn chỉnh feature distributions. Chỉ dùng khi alignment không phá class structure; so sánh với source-only và target-supervised baselines để phát hiện negative transfer.

### 13.4. Fine-tuning với ít target labels

Một protocol hữu ích là vẽ learning curve theo số target labels. Nếu pretrained source model cải thiện rõ ở mức label budget nhỏ, transfer có giá trị thực tế ngay cả khi full-data score gần target-only. Dùng nhiều cách lấy subset và nhiều seeds để tránh kết luận từ một split may mắn.

## 14. Negative transfer và các dấu hiệu cảnh báo

### 14.1. Định nghĩa

Negative transfer xảy ra khi sử dụng kiến thức nguồn làm hiệu quả target kém hơn một baseline phù hợp không dùng kiến thức đó, chẳng hạn target-only training hoặc một initialization khác.

Có thể định nghĩa hiệu quả transfer theo chênh lệch metric:

\[
\Delta_{\mathrm{transfer}}
=M(\text{transfer model})-M(\text{target-only baseline})
\]

với metric \(M\) được định nghĩa sao cho cao hơn là tốt hơn. Với loss/error cần đổi dấu hoặc định nghĩa chênh lệch ngược lại.

### 14.2. Nguyên nhân

- Source và target có concept/label definitions khác.
- Source representation chứa shortcut không tồn tại ở target.
- Label spaces không tương thích.
- Alignment làm trộn class clusters.
- Source model quá chuyên biệt hoặc overfit.
- Target labels ít và fine-tuning quá mạnh gây overfit.
- Preprocessing/normalization không nhất quán.

### 14.3. Dấu hiệu

- Target validation thấp hơn target-only baseline.
- Source features không tách được target labels.
- Fine-tuning cải thiện train nhưng validation giảm.
- Một số target classes/subgroups giảm mạnh.
- Domain classifier cho thấy khác biệt lớn và feature overlap thấp.
- Adaptation làm giảm marginal distance nhưng downstream accuracy cũng giảm.

### 14.4. Cách kiểm tra

Không dùng domain distance làm định nghĩa negative transfer. Cần so metric target task trên cùng split, cùng label budget và compute. Báo confidence intervals, per-class performance và learning curves.

## 15. Ví dụ PyTorch: đo MMD và CORAL trong feature space

### 15.1. RBF MMD

Đo MMD giữa hai batches features. Ví dụ dùng biased estimator với Gaussian RBF kernel:

```python
import torch


def rbf_kernel(x, y, bandwidth):
    distances_sq = torch.cdist(x, y, p=2).pow(2)
    return torch.exp(-distances_sq / (2.0 * bandwidth ** 2))


def mmd_rbf(source, target, bandwidth=None):
    if source.ndim != 2 or target.ndim != 2:
        raise ValueError("source và target phải có shape [N, D]")
    if source.shape[1] != target.shape[1]:
        raise ValueError("Hai miền phải có cùng feature dimension")
    if source.shape[0] == 0 or target.shape[0] == 0:
        raise ValueError("Hai batches không được rỗng")

    source = source.float()
    target = target.float()

    if bandwidth is None:
        pooled = torch.cat([source, target], dim=0)
        pairwise = torch.pdist(pooled, p=2)
        positive = pairwise[pairwise > 0]
        if positive.numel() == 0:
            bandwidth = source.new_tensor(1.0)
        else:
            bandwidth = positive.median().clamp_min(1e-6)

    k_ss = rbf_kernel(source, source, bandwidth)
    k_tt = rbf_kernel(target, target, bandwidth)
    k_st = rbf_kernel(source, target, bandwidth)

    # Biased empirical MMD^2 estimator (diagonal terms included).
    value = k_ss.mean() + k_tt.mean() - 2.0 * k_st.mean()
    return value.clamp_min(0.0), bandwidth.detach()


source_features = torch.randn(128, 64)
target_features = torch.randn(96, 64) + 0.2
mmd_value, used_bandwidth = mmd_rbf(source_features, target_features)
print(mmd_value.item(), used_bandwidth.item())
```

Median heuristic trong ví dụ lấy median khoảng cách Euclidean trên pooled features làm bandwidth \(\sigma\). Đây chỉ là điểm khởi đầu; nên thử nhiều bandwidth và báo cách chọn. Giá trị MMD phụ thuộc feature scale, kernel và sample size, nên không có ngưỡng tuyệt đối áp dụng cho mọi bài toán.

### 15.2. CORAL distance

```python
import torch


def covariance(features):
    if features.ndim != 2 or features.shape[0] < 2:
        raise ValueError("Cần features [N, D] với N >= 2")
    centered = features - features.mean(dim=0, keepdim=True)
    return centered.T @ centered / (features.shape[0] - 1)


def coral_loss(source, target):
    if source.ndim != 2 or target.ndim != 2:
        raise ValueError("source và target phải có shape [N, D]")
    if source.shape[1] != target.shape[1]:
        raise ValueError("Feature dimensions phải giống nhau")
    source_cov = covariance(source.float())
    target_cov = covariance(target.float())
    dim = source.shape[1]
    return (source_cov - target_cov).pow(2).sum() / (4.0 * dim * dim)


value = coral_loss(source_features, target_features)
print(value.item())
```

Đây là CORAL covariance loss trên features đã center riêng từng miền. Nếu dùng như adaptation loss, gradient có thể truyền qua feature extractor; nếu chỉ đo diagnostics, có thể detach features hoặc tính trong no-grad context. Loss nhỏ không chứng minh class-conditional alignment.

### 15.3. Proxy A-distance bằng domain classifier

Ví dụ dùng scikit-learn. Pipeline fit scaler chỉ trên training split; domain test split được giữ riêng. Hai miền được lấy số lượng cân bằng để accuracy có baseline chance 0,5.

```python
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score


def proxy_a_distance(source_features, target_features, seed=42):
    source = np.asarray(source_features, dtype=np.float32)
    target = np.asarray(target_features, dtype=np.float32)
    if source.ndim != 2 or target.ndim != 2:
        raise ValueError("Features phải là ma trận [N, D]")
    if source.shape[1] != target.shape[1]:
        raise ValueError("Hai miền phải cùng feature dimension")

    n = min(len(source), len(target))
    if n < 4:
        raise ValueError("Cần ít nhất 4 samples mỗi miền")
    rng = np.random.default_rng(seed)
    source = source[rng.choice(len(source), size=n, replace=False)]
    target = target[rng.choice(len(target), size=n, replace=False)]

    x = np.concatenate([source, target], axis=0)
    y = np.concatenate([
        np.zeros(n, dtype=np.int64),
        np.ones(n, dtype=np.int64),
    ])
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.3, random_state=seed, stratify=y
    )

    classifier = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=2000, class_weight="balanced"),
    )
    classifier.fit(x_train, y_train)
    predictions = classifier.predict(x_test)
    accuracy = accuracy_score(y_test, predictions)

    # If the classifier is systematically reversed, invert its predictions.
    error = min(1.0 - accuracy, accuracy)
    proxy_distance = 2.0 * (1.0 - 2.0 * error)
    return {
        "domain_accuracy": float(accuracy),
        "proxy_a_distance": float(np.clip(proxy_distance, 0.0, 2.0)),
    }
```

Ví dụ trên dùng một lần split để minh họa. Trong nghiên cứu, nên dùng stratified cross-validation hoặc nhiều seeds, group-aware split nếu samples phụ thuộc subject/session, và thử nhiều classifier capacities. Domain accuracy gần 0,5 chỉ nói classifier đã thử không phân biệt tốt hai miền.

## 16. Ví dụ thực tế: chọn nguồn pretraining

Giả sử cần phân loại ảnh lỗi bề mặt kim loại. Có ba nguồn ứng viên:

- Source A: ảnh sản phẩm studio với nền sạch, nhiều ánh sáng.
- Source B: ảnh công nghiệp từ dây chuyền khác, góc camera và vật liệu gần target.
- Source C: ảnh tự nhiên đa dạng từ một dataset tổng quát.

Không thể chọn nguồn chỉ bằng số lượng ảnh hoặc pixel distance. Có thể đánh giá:

1. So taxonomy: các loại lỗi có mapping rõ sang target không?
2. So thiết bị/texture/điều kiện chiếu sáng và resolution.
3. Dùng một encoder pretrained cố định để so domain classifier, MMD và CORAL.
4. Nếu có target labels, so class-conditional distances và linear probe.
5. Fine-tune cùng target label budget từ A, B, C và random initialization.
6. Báo performance theo từng loại lỗi, nhất là lớp hiếm.

Source B có thể gần target về texture nhưng chỉ hữu ích nếu label semantics tương thích. Source C có thể xa hơn về input appearance nhưng encoder tổng quát có thể cung cấp cạnh, hình dạng và feature nền hữu ích. Thí nghiệm target validation mới quyết định.

## 17. Khác biệt theo modality

### 17.1. Ảnh

Kiểm tra resolution, camera, illumination, color profile, compression, background, crop policy và class proportions. So sánh cả pixel/statistics lẫn pretrained feature spaces. Với ảnh y tế/công nghiệp, feature extractor ImageNet có thể không phản ánh đúng domain-specific semantics.

### 17.2. Âm thanh

Kiểm tra sample rate, codec, microphone, channel count, loudness, noise, room acoustics, speaker/accent và event taxonomy. Chuẩn hóa sample rate không loại bỏ domain shift về microphone hoặc môi trường. Dùng log-mel/features hoặc encoder âm thanh phù hợp để đo similarity.

### 17.3. Văn bản

Kiểm tra vocabulary, tokenizer coverage, language, length, style, entities, intent và annotation guidelines. Embedding distance có thể thấp nhưng label definitions khác; kiểm tra confusion matrix và per-intent performance.

### 17.4. Chuỗi thời gian

Kiểm tra sampling frequency, units, sensor calibration, missingness, seasonality, operating regime và temporal autocorrelation. Không random split các cửa sổ chồng lấn nếu chúng đến từ cùng recording/time series; dùng split theo thời gian hoặc entity để tránh leakage.

### 17.5. Đồ thị

Kiểm tra node/edge types, canonical relation semantics, degree distributions, graph size, motif/subgraph statistics, temporal availability và label coverage. Hai graph có degree distribution gần nhau nhưng relation semantics khác vẫn có thể không tương thích.

## 18. Bài tập tự kiểm tra

Các số liệu dưới đây là tình huống luyện tập, không phải benchmark.

### Bài 1 — Nhận diện shift

Source và target có cùng định nghĩa nhãn, cùng \(P(Y\mid X)\) theo giả định bài toán, nhưng ảnh target tối hơn và có histogram pixel khác. Đây là dạng shift nào? Nêu một cách kiểm tra.

### Bài 2 — Label shift

Source có prior lớp A/B lần lượt là 0,5/0,5; target có 0,8/0,2. Nếu \(P(X\mid Y)\) ổn định, đây là dạng shift nào? Vì sao accuracy có thể thay đổi dù class-conditional distributions không đổi?

### Bài 3 — Concept shift

Hai miền có cùng phân phối input nhưng guideline gán nhãn target thay đổi. Có thể giải quyết chỉ bằng CORAL không? Giải thích.

### Bài 4 — Proxy A-distance

Domain classifier có test error \(\epsilon=0,2\) trên hai domain được cân bằng. Tính proxy A-distance:

\[
\hat d_A=2(1-2\epsilon).
\]

Diễn giải kết quả và nêu một giới hạn của phép đo.

### Bài 5 — MMD

MMD phụ thuộc những thành phần nào ngoài source/target samples? Vì sao không thể so MMD từ hai encoder khác nhau mà không chuẩn hóa protocol?

### Bài 6 — CORAL

CORAL loss nhỏ cho biết covariance của source và target features gần nhau. Vì sao điều này chưa chứng minh class-conditional distributions gần nhau?

### Bài 7 — Support overlap

Target có một vùng input quan trọng không xuất hiện trong source. Importance weighting có giải quyết được không? Đề xuất hướng xử lý.

### Bài 8 — Negative transfer

Source-pretrained model đạt 78% target validation accuracy; target-only model đạt 82% với cùng label budget và protocol. Đây có thể là hiện tượng gì? Cần kiểm tra thêm điều gì trước khi kết luận?

### Đáp án và hướng tự đối chiếu

**Bài 1.** Covariate shift theo giả định \(P_s(X)\ne P_t(X)\) nhưng \(P(Y\mid X)\) ổn định. Có thể so histogram/quantiles, domain classifier hoặc MMD trong feature space; cần xác nhận label semantics thực sự ổn định.

**Bài 2.** Label shift vì \(P(Y)\) thay đổi còn \(P(X\mid Y)\) được giả định giữ nguyên. Accuracy phụ thuộc class proportions và error theo từng lớp; thay đổi prior làm aggregate accuracy đổi dù class-conditional distributions không đổi.

**Bài 3.** Không. CORAL chỉ align covariance features; nó không sửa quan hệ nhãn đã đổi. Cần target labels để cập nhật task/head hoặc định nghĩa lại annotation mapping.

**Bài 4.**

\[
\hat d_A=2(1-2\times0{,}2)
=2(0{,}6)=\boxed{1{,}2}.
\]

Classifier phân biệt hai miền tốt hơn chance, gợi ý domain shift trong representation. Giới hạn: kết quả phụ thuộc classifier capacity, split, sample size và feature extractor; không đo trực tiếp task compatibility.

**Bài 5.** MMD phụ thuộc kernel, bandwidth, estimator, sample size và feature representation. Encoder khác nhau tạo metric space khác nhau, nên thang đo và hình học thay đổi; cần dùng cùng encoder hoặc báo rõ representation và protocol.

**Bài 6.** Marginal covariance có thể gần nhau trong khi class clusters bị tráo, chồng lấn hoặc class priors khác. Cần tính class-conditional distances và đánh giá target labels/downstream task.

**Bài 7.** Không. Nếu \(p_s(x)=0\) trong vùng target có xác suất dương, importance ratio không xác định và source không cung cấp support để reweight. Cần thu thập target samples, chọn source khác hoặc dùng pretraining/representation rộng hơn rồi kiểm tra target validation.

**Bài 8.** Có thể là negative transfer. Cần lặp nhiều seeds/subsets, kiểm tra confidence intervals, label budget, tuning budget và checkpoint selection; so per-class/subgroup và learning curves để loại trừ biến thiên ngẫu nhiên hoặc protocol không công bằng.

## 19. Checklist đánh giá domain similarity

### Định nghĩa bài toán

- [ ] Source/target domains và tasks được mô tả rõ.
- [ ] Label spaces, taxonomy và annotation guidelines tương thích hoặc có mapping.
- [ ] Mục tiêu transfer và label availability được xác định.
- [ ] Đã phân biệt domain shift với thay đổi task.

### Phân phối và support

- [ ] Kiểm tra input statistics, missingness, outliers và preprocessing.
- [ ] Đo similarity trong một hoặc nhiều feature spaces.
- [ ] Kiểm tra support overlap và vùng target ngoài source support.
- [ ] Phân tích theo class, subgroup, site/device và thời gian.
- [ ] Đánh giá marginal và class-conditional distributions.

### Metric và giả định

- [ ] Domain classifier dùng balanced samples và validation split độc lập.
- [ ] Proxy A-distance ghi classifier family và cross-validation protocol.
- [ ] MMD ghi kernel, bandwidth và estimator.
- [ ] CORAL được diễn giải là covariance alignment, không phải semantic equality.
- [ ] Wasserstein/PSI/SMD ghi rõ representation, bins hoặc cost.
- [ ] Pseudo-label diagnostics ghi uncertainty và nguy cơ bias.

### Transferability và negative transfer

- [ ] Có target-only và source-only baselines.
- [ ] So frozen encoder, partial fine-tuning và full fine-tuning.
- [ ] Dùng cùng target label budget, validation split và tuning budget.
- [ ] Đo learning curves theo số target labels.
- [ ] Báo per-class/subgroup performance và uncertainty.
- [ ] Chỉ kết luận transfer có lợi khi target task performance cải thiện đáng tin cậy.

**Ghi nhớ:** Đánh giá độ tương đồng source-target cần xem \(P(X)\), \(P(Y)\), \(P(Y\mid X)\), support overlap, label-space compatibility và task similarity. Domain classifier/proxy A-distance, MMD, CORAL, Wasserstein, SMD và PSI đo những khía cạnh khác nhau, thường trong representation space đã chọn. Marginal alignment có thể che giấu hoặc làm hại class structure; domain similarity cao không bảo đảm transfer có lợi. Hãy kết hợp diagnostics với target validation experiments, so sánh target-only/source-only/fine-tuning baselines, phân tích subgroup và theo dõi negative transfer trước khi chọn chiến lược.
