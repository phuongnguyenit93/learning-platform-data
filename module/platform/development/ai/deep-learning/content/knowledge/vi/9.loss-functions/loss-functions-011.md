# Phân biệt objective huấn luyện với metric đánh giá

Một mạng nơ-ron có thể giảm **training loss** rất đều nhưng **F1, recall, mAP, WER hoặc sai số dự báo trên tập kiểm thử** không cải thiện. Điều này không nhất thiết là lỗi của optimizer. Mục tiêu được dùng để **tính gradient và cập nhật trọng số** thường khác thước đo mà ta dùng để **đánh giá chất lượng** hoặc ra quyết định trong thực tế.

Bài học nằm trong chương **Hàm mất mát** của module **AI_DEEP_LEARNING**. Các ví dụ gắn với việc thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời hỗ trợ so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm có thể kiểm chứng.

**Ý chính:** *Training objective* xác định thuật toán tối ưu đang giảm đại lượng nào; *evaluation metric* xác định ta báo cáo thành công theo tiêu chí nào. Hai đại lượng có thể liên hệ chặt chẽ nhưng **không được mặc định là một**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt hàm loss cho một mẫu, objective trên tập huấn luyện, metric báo cáo và tiêu chí ra quyết định.
2. Viết objective dạng kỳ vọng hoặc rủi ro thực nghiệm, nêu rõ trọng số, regularization, mask và cách giảm chiều (reduction).
3. Giải thích tại sao accuracy, F1, IoU, mAP, WER hoặc các chỉ số xếp hạng thường không được tối ưu trực tiếp bằng backpropagation thông thường.
4. Chọn surrogate loss tương thích với dạng output và tác vụ, đồng thời đặt metric sát mục tiêu sử dụng.
5. Phân tích ví dụ số cho thấy objective giảm nhưng metric không đổi hoặc metric này tăng khi metric kia giảm.
6. Tổ chức quy trình train/validation/test, checkpoint, threshold tuning và đánh giá theo nhóm để tránh rò rỉ thông tin.
7. Viết vòng huấn luyện PyTorch có objective khả vi và metric độc lập, không đưa thao tác tính metric vào đồ thị gradient.
8. Thiết kế bảng so sánh thí nghiệm công bằng, có baseline, lựa chọn metric chính và các chỉ số bổ sung.

## 2. Bốn đại lượng dễ bị nhầm

### 2.1. Loss của một ví dụ

Với mẫu \((x,y)\) và mô hình tham số \(\theta\), **loss** là:

\[
\ell(f_\theta(x),y).
\]

Ví dụ:

- Cross-entropy phạt việc gán xác suất thấp cho nhãn đúng.
- Mean squared error (MSE) phạt bình phương sai số hồi quy.
- Contrastive loss khuyến khích biểu diễn của các cặp được chỉ định gần hoặc xa nhau theo thiết kế.
- Loss theo token của mô hình ngôn ngữ phạt dự đoán sai token mục tiêu.

Loss có thể tính theo **mẫu**, **pixel**, **token**, **frame**, **nút**, **cạnh** hoặc **cặp mẫu**, tùy nhiệm vụ. Trước khi so sánh hai giá trị loss phải biết đơn vị và phép chuẩn hóa.

### 2.2. Training objective

Training objective là đại lượng mà phương pháp huấn luyện muốn tối ưu trên tập train. Dạng tổng quát:

\[
\boxed{
J_{\mathrm{train}}(\theta)
=
\frac{\sum_{i=1}^{N}w_i m_i
\ell(f_\theta(x_i),y_i)}
{\sum_{i=1}^{N}w_i m_i}
+\lambda\Omega(\theta)
}
\]

khi mẫu số dương, với:

- \(w_i\): trọng số mẫu hoặc lớp, nếu có.
- \(m_i\): mask hợp lệ, có thể bằng 0 hoặc 1.
- \(\Omega(\theta)\): regularizer được cộng **tường minh vào objective**.
- \(\lambda\): cường độ regularization.

Đây là **một dạng** objective, không phải mọi thuật toán đều dùng đúng công thức đó. Có mô hình dùng tổng không chuẩn hóa, loss nhiều thành phần, mục tiêu đối kháng, constraint hoặc phép cập nhật đặc biệt. Phải đọc chính công thức triển khai.

Dạng lý tưởng khi quan tâm phân phối mục tiêu \(P_{\mathrm{target}}\):

\[
R(\theta)
=
\mathbb E_{(X,Y)\sim P_{\mathrm{target}}}
[\ell(f_\theta(X),Y)].
\]

Do không có quyền truy cập mọi mẫu trong phân phối mục tiêu, ta tối ưu một ước lượng từ dữ liệu train. Nếu train được chọn mẫu có điều kiện, dùng weighting hoặc được augment, objective có thể mô tả **một phân phối hiệu dụng khác** với phân phối triển khai.

### 2.3. Evaluation metric

**Metric** là thước đo dùng để mô tả kết quả dự đoán trên một tập dữ liệu có nhãn hoặc tín hiệu đánh giá. Ký hiệu khái quát:

\[
M(D,f_\theta,\tau),
\]

trong đó \(D\) là tập đánh giá, \(\tau\) có thể là ngưỡng quyết định. Ví dụ:

- Accuracy hoặc F1 trong phân loại.
- IoU/Dice khi phân đoạn.
- mAP trong phát hiện vật thể.
- WER trong nhận dạng tiếng nói.
- MAE/RMSE trong dự báo.
- Recall@K hoặc NDCG@K trong xếp hạng.

Metric không nhất thiết khả vi. Nhiều metric phụ thuộc **toàn bộ tập đánh giá** chứ không phân tách đơn giản thành tổng loss trên từng mẫu.

### 2.4. Quy tắc ra quyết định

Từ xác suất mô hình dự đoán, hệ thống có thể chọn hành động theo ngưỡng, chi phí hoặc ràng buộc vận hành.

Ví dụ bộ phát hiện lỗi dự đoán \(p=P(Y=1\mid x)\), nhưng cảnh báo khi \(p\ge\tau\). Việc chọn \(\tau\) ảnh hưởng trực tiếp precision, recall, số cảnh báo sai và chi phí vận hành, trong khi **BCE tại một bộ logits cố định không thay đổi chỉ vì đổi ngưỡng báo cáo**.

### 2.5. Bảng so sánh

| Thành phần | Vai trò | Thời điểm dùng | Có cần khả vi theo tham số? |
|---|---|---|---|
| Per-sample loss | Đo lỗi/dissimilarity của một mẫu hoặc đơn vị dự đoán | Forward và backward khi train | Thường có, hoặc có surrogate gradient |
| Training objective | Đại lượng tổng hợp dẫn tới bước cập nhật | Mỗi batch/step | Thường cần gradient đối với tham số được học |
| Evaluation metric | Đo chất lượng theo tiêu chí nghiên cứu hoặc nghiệp vụ | Validation, test; đôi khi theo dõi train | Không nhất thiết |
| Decision utility/cost | Đo lợi ích hoặc hậu quả của hành động | Chọn ngưỡng, chính sách triển khai | Không nhất thiết |
| Hyperparameter-selection criterion | Chọn model/epoch/tham số | Validation và quy trình tìm kiếm | Không nhất thiết |

**Không nên kết luận metric đang được tối ưu trực tiếp chỉ vì nó được truyền vào danh sách metrics trong Keras hoặc được ghi log trong PyTorch.** Backprop sử dụng những thành phần thực sự nằm trên đường đạo hàm của objective.

## 3. Tại sao cần surrogate loss?

Gradient descent cần thông tin về việc **một thay đổi nhỏ của tham số làm objective biến thiên ra sao**. Các metric như accuracy hoặc F1 chứa phép so sánh ngưỡng, argmax hoặc đếm trường hợp đúng/sai. Chúng thường không trơn, có đoạn hằng và không cung cấp gradient hữu ích theo logits.

Ví dụ phân loại nhị phân:

\[
\widehat y=\mathbf1[\sigma(z)\ge0{,}5].
\]

Với nhãn thật \(y=1\), hai giá trị xác suất 0,51 và 0,99 đều tạo \(\widehat y=1\), nên accuracy trên mẫu đều bằng 1. Nhưng binary cross-entropy:

\[
\ell_{\mathrm{BCE}}(p,1)=-\ln p
\]

cho:

\[
\ell(0{,}51,1)\approx0{,}67334,
\qquad
\ell(0{,}99,1)\approx0{,}01005.
\]

BCE phân biệt hai mức tự tin và cung cấp tín hiệu gradient liên tục. Ngược lại, nếu nhãn \(y=0\) nhưng mô hình dự đoán \(p=0{,}99\), loss là:

\[
-\ln(1-0{,}99)=-\ln0{,}01\approx4{,}60517.
\]

Một dự đoán sai rất tự tin bị phạt nặng hơn dự đoán sai sát ngưỡng. Accuracy chỉ ghi nhận **sai** cho cả hai.

### 3.1. Surrogate tốt chưa chắc khớp mọi metric

Cross-entropy là một **surrogate** phù hợp cho việc học phân phối nhãn; dưới những điều kiện lý tưởng về dữ liệu và năng lực mô hình, tối ưu cross-entropy hướng tới ước lượng xác suất có điều kiện đúng. Tuy nhiên:

- F1 và precision/recall phụ thuộc ngưỡng, tỷ lệ lớp và cả tập.
- Chi phí cảnh báo sai và bỏ sót có thể không bằng nhau.
- Top-K metric chỉ đánh giá thứ hạng một phần đầu danh sách.
- IoU và Dice đo chồng lắp vùng, khác với lỗi xác suất từng pixel.
- BLEU, ROUGE hoặc WER phụ thuộc giải mã chuỗi, chuẩn hóa văn bản và so sánh cấu trúc đầu ra.
- mAP phụ thuộc ranking, ngưỡng IoU và cách ghép dự đoán với ground truth.

Vì vậy, **chọn loss** để mô hình học tín hiệu phù hợp, rồi **chọn metric** phản ánh mục đích sử dụng; không kỳ vọng chúng có giá trị số hoặc thứ tự tốt/xấu đồng nhất.

## 4. Đồ thị giữa objective, gradient và metric

~~~mermaid
flowchart TD
    TRAIN["Dữ liệu train"] --> FWD["Forward: logits / dự đoán"]
    FWD --> LOSS["Training objective: data loss + thành phần cần tối ưu"]
    LOSS --> GRAD["Autograd: gradient theo tham số"]
    GRAD --> OPT["Optimizer cập nhật weights"]
    OPT --> FWD
    VAL["Dữ liệu validation"] --> METRIC["Metric validation + cost/slice"]
    FWD --> METRIC
    METRIC --> SELECT["Chọn checkpoint, hyperparameter, threshold"]
    SELECT --> TEST["Đánh giá cuối trên test giữ riêng"]
~~~

Sơ đồ là mô tả khái niệm: khi chạy validation, model phải được forward **trên validation**, thay vì trực tiếp dùng logits của batch train. Bước chọn mô hình phải dựa trên dữ liệu validation và quy tắc đã xác định; test chỉ dùng để đánh giá sau khi hoàn tất lựa chọn.

Một objective có thể là **tổ hợp nhiều loss**:

\[
J(\theta)=\lambda_1L_{\mathrm{cls}}
+\lambda_2L_{\mathrm{reg}}
+\lambda_3L_{\mathrm{aux}}.
\]

Việc thêm \(L_{\mathrm{aux}}\) có thể giúp tối ưu biểu diễn, nhưng khi báo cáo test phải tách rõ các metric ứng với nhiệm vụ chính và nhiệm vụ phụ. Mức giảm của tổng \(J\) không cho biết trực tiếp thành phần nào đã tốt hơn.

## 5. Phân loại: cross-entropy với accuracy, precision, recall và F1

### 5.1. Binary cross-entropy tối ưu gì?

Với một logit \(z\), xác suất lớp dương \(p=\sigma(z)\), nhãn \(y\in\{0,1\}\):

\[
\ell_{\mathrm{BCE}}(z,y)
=-y\ln p-(1-y)\ln(1-p).
\]

Đạo hàm theo logit:

\[
\boxed{
\frac{\partial\ell_{\mathrm{BCE}}}{\partial z}=p-y
}.
\]

Với batch trung bình:

\[
L_B=\frac1B\sum_{i=1}^{B}\ell_{\mathrm{BCE}}(z_i,y_i).
\]

Hàm này được tối ưu trong huấn luyện, thường trực tiếp từ logits bằng phép tính ổn định số như BCEWithLogitsLoss trong PyTorch hoặc BinaryCrossentropy(from_logits=True) trong Keras.

### 5.2. Metric sau khi áp ngưỡng

Gọi TP, FP, TN, FN là số trường hợp dương đúng, dương sai, âm đúng và âm sai. Với tập có \(N=TP+FP+TN+FN\):

\[
\operatorname{Accuracy}=\frac{TP+TN}{N},
\]

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN},
\]

\[
\boxed{
F_1=\frac{2TP}{2TP+FP+FN}
}
\]

khi các mẫu số tương ứng khác 0. Nếu không có dự đoán dương hoặc không có dương thật, phải nêu rõ quy ước cho các metric không xác định; thư viện có thể cho phép đặt zero_division.

F1 là trung bình điều hòa của precision và recall, nhưng **không trực tiếp phạt true negative**, cũng không phản ánh mọi chi phí nghiệp vụ.

### 5.3. Ví dụ 10.000 ảnh có 200 ảnh lỗi

Giả định tập test có 200 ảnh lỗi và 9.800 ảnh bình thường. Hai mô hình cùng đánh giá trên **đúng tập đó** ở một ngưỡng cố định:

| Thành phần | Mô hình A | Mô hình B |
|---|---:|---:|
| TP | 120 | 170 |
| FN | 80 | 30 |
| FP | 90 | 270 |
| TN | 9.710 | 9.530 |
| Tổng | 10.000 | 10.000 |
| Accuracy | 98,30% | 97,00% |
| Precision | 57,14% | 38,64% |
| Recall | 60,00% | 85,00% |
| F1 | 58,54% | 53,13% |

Kiểm tra công thức:

\[
\operatorname{Accuracy}_A
=\frac{120+9710}{10000}=0{,}983,
\]

\[
F_{1,A}=\frac{2\cdot120}{240+90+80}
=\frac{240}{410}\approx0{,}5854.
\]

Đối với B:

\[
\operatorname{Accuracy}_B
=\frac{170+9530}{10000}=0{,}97,
\]

\[
F_{1,B}=\frac{340}{340+270+30}
=\frac{340}{640}=0{,}53125.
\]

Mô hình A có accuracy, precision và F1 cao hơn theo các số đã giả định; B có recall cao hơn. Nếu bỏ sót ảnh lỗi có chi phí lớn, B có thể phù hợp hơn dù F1 thấp hơn. Muốn ra quyết định cần biết **chi phí thực tế, ngưỡng và ràng buộc vận hành**.

Một mô hình luôn đoán “bình thường” có accuracy:

\[
\frac{9800}{10000}=98\%,
\]

nhưng recall lỗi bằng 0 và F1 lỗi bằng 0 theo quy ước phổ biến. Accuracy cao trong bối cảnh lệch lớp không đủ để kết luận hệ thống phát hiện lỗi tốt.

**Lưu ý:** Ma trận nhầm lẫn không cho biết BCE. Hai mô hình có cùng TP/FP/TN/FN vẫn có thể có phân phối xác suất khác nhau, vì BCE còn phạt độ tự tin của từng dự đoán. Để so sánh BCE phải có logits hoặc xác suất của từng mẫu.

### 5.4. Metrics không phụ thuộc ngưỡng: ROC-AUC và PR-AUC

Một số metric dựa trên thứ tự điểm dự đoán qua nhiều ngưỡng:

- **ROC-AUC:** mô tả khả năng xếp hạng dương cao hơn âm; có thể cao khi số FP tuyệt đối vẫn lớn trong tập mất cân bằng.
- **Precision–Recall curve / Average Precision:** tập trung vào trade-off giữa precision và recall của lớp dương; phụ thuộc mạnh vào tỷ lệ lớp dương.

Đánh giá **AUC/PR-AUC trên toàn bộ tập** cần gom dự đoán và nhãn tương ứng, hoặc dùng bộ tính metric streaming đúng chuẩn. Trung bình đơn giản AUC của từng mini-batch nói chung **không bằng** AUC của toàn tập, đặc biệt khi một số batch không chứa đủ hai lớp.

## 6. Loss giảm nhưng metric không đổi hoặc đi ngược

### 6.1. Trường hợp metric không đổi

Với nhãn \(y=1\), mô hình đổi dự đoán từ \(p=0{,}60\) thành \(p=0{,}90\):

\[
-\ln0{,}60\approx0{,}51083,\quad
-\ln0{,}90\approx0{,}10536.
\]

BCE giảm rõ rệt nhưng với ngưỡng 0,5, cả hai lần đều dự đoán đúng: **accuracy của mẫu vẫn bằng 1**. Loss chứa nhiều thông tin về xác suất hơn accuracy.

### 6.2. Loss trên train giảm nhưng metric trên validation giảm

Một mạng quá nhiều tham số có thể ghi nhớ train:

\[
J_{\mathrm{train}}(\theta_t)\downarrow
\]

trong khi:

\[
M_{\mathrm{val}}(\theta_t)\downarrow
\]

nếu metric là đại lượng cần tối đa hóa. Nguyên nhân có thể là overfitting, khác biệt train/validation, sai pipeline hoặc nhãn nhiễu. Không nên suy ra nguyên nhân duy nhất từ hai đường cong; kiểm tra trước cách chia dữ liệu, augmentation, các lớp phụ thuộc train/eval và thống kê theo nhóm.

### 6.3. Metric này tăng nhưng metric khác giảm

Trong ví dụ A/B, thay đổi ngưỡng hoặc trọng số lớp có thể tăng recall nhưng làm giảm precision. Không có “mô hình tốt nhất” độc lập với tiêu chí đánh giá; cần định nghĩa một **metric chính hoặc hàm chi phí** cùng các ràng buộc chấp nhận.

### 6.4. Objective thường gồm cả penalty không có trong metric

Ví dụ với regularization L2 tường minh:

\[
J_{\mathrm{train}}=
L_{\mathrm{data}}+\lambda\|\theta\|_2^2.
\]

Khi so sánh hai lần chạy, \(J\) có thể tăng dù \(L_{\mathrm{data}}\) giảm nếu penalty tăng; ngược lại \(J\) có thể giảm trong khi accuracy không thay đổi.

**Phân biệt:** Trong AdamW, weight decay thường được áp theo cơ chế **decoupled weight decay** của optimizer; không nên mặc định giá trị BCE ghi log cộng với một biểu thức L2 đơn giản chính là objective gradient được thực thi. Muốn báo cáo chính xác các thành phần, phải dựa trên công thức và optimizer đang sử dụng.

## 7. Hồi quy: MSE, MAE, RMSE và metric vận hành

### 7.1. Định nghĩa

Với dự báo \(\widehat y_i\) và nhãn \(y_i\):

\[
\operatorname{MSE}
=\frac1N\sum_{i=1}^{N}(\widehat y_i-y_i)^2,
\]

\[
\operatorname{RMSE}=\sqrt{\operatorname{MSE}},
\qquad
\operatorname{MAE}
=\frac1N\sum_{i=1}^{N}|\widehat y_i-y_i|.
\]

MSE phạt lỗi lớn mạnh hơn MAE. RMSE có **cùng đơn vị** với mục tiêu, còn MSE có đơn vị bình phương. MSE và RMSE có cùng thứ tự xếp hạng mô hình trên **cùng tập dữ liệu, cùng mẫu số và cùng định nghĩa lỗi**, vì hàm căn tăng đơn điệu; không nên suy rộng nếu các tập hoặc phép trọng số khác nhau.

### 7.2. Ví dụ có MAE bằng nhau nhưng MSE khác nhau

Giả sử có bốn điểm dự báo chuỗi thời gian, lỗi tuyệt đối của hai mô hình:

| Mẫu | A | B |
|---|---:|---:|
| 1 | 0 | 1 |
| 2 | 0 | 1 |
| 3 | 0 | 1 |
| 4 | 4 | 1 |

Khi đó:

\[
\operatorname{MAE}_A=\frac{0+0+0+4}{4}=1,
\]

\[
\operatorname{MAE}_B=\frac{1+1+1+1}{4}=1.
\]

Nhưng:

\[
\operatorname{MSE}_A=\frac{16}{4}=4,
\quad
\operatorname{RMSE}_A=2,
\]

\[
\operatorname{MSE}_B=\frac{4}{4}=1,
\quad
\operatorname{RMSE}_B=1.
\]

Hai mô hình có cùng MAE nhưng B tốt hơn theo MSE/RMSE vì A có một lỗi lớn. Nếu sai số cực đoan gây hậu quả nghiêm trọng, metric kiểu RMSE có thể phản ánh yêu cầu; nếu nhạy cảm với ngoại lai do lỗi đo, MAE có thể hữu ích hơn. Cần xác định cách xử lý ngoại lai bằng quy trình dữ liệu, không tùy tiện loại những mẫu làm metric xấu.

### 7.3. Loss tối ưu dự đoán nào?

Với hồi quy, khi chỉ chọn một giá trị dự đoán \(a\) dựa trên \(X=x\):

\[
\arg\min_a\mathbb E[(Y-a)^2\mid X=x]
=\mathbb E[Y\mid X=x],
\]

nếu kỳ vọng bình phương tồn tại. Còn minimizer của expected absolute error là **một trung vị có điều kiện** của \(Y\mid X=x\).

Nếu mục tiêu là dự báo **phân vị 90%** chứ không phải mean, có thể dùng quantile/pinball loss:

\[
\rho_\tau(u)=
\begin{cases}
\tau u,&u\ge0,\\
(\tau-1)u,&u<0,
\end{cases}
\qquad u=y-\widehat y.
\]

Minimizer của expected pinball loss ở mức \(\tau\) là một **phân vị \(\tau\) có điều kiện**, trong điều kiện thích hợp. Khi đánh giá, nên dùng quantile coverage và interval quality nếu bài toán yêu cầu độ bất định, thay vì chỉ báo MSE.

### 7.4. MAPE và giá trị gần 0

MAPE thường dùng tỷ lệ \(|y-\widehat y|/|y|\), nên không xác định với \(y=0\) và có thể lớn bất thường khi \(|y|\) rất nhỏ. Với chuỗi thời gian có nhiều số 0, phải xác định cách xử lý mẫu số hoặc dùng metric khác như MAE, MASE hoặc sMAPE với định nghĩa cụ thể, vì các biến thể sMAPE cũng có trường hợp biên cần xử lý.

## 8. Phân đoạn ảnh: per-pixel loss khác IoU và Dice

### 8.1. Loss theo pixel

Với segmentation nhị phân, mỗi pixel \(j\) có nhãn \(y_j\) và logit \(z_j\). Một training loss thường dùng là BCE theo pixel hợp lệ:

\[
L_{\mathrm{pixel}}
=\frac{\sum_j m_j\ell_{\mathrm{BCE}}(z_j,y_j)}
{\sum_jm_j},
\]

trong đó \(m_j=1\) cho pixel hợp lệ, 0 cho vị trí bỏ qua. Nếu lớp nền chiếm đa số, loss này có thể bị chi phối bởi pixel nền tùy mức dự đoán và cách trọng số.

### 8.2. Metric sau nhị phân hóa mask

Với dự đoán mask nhị phân \(\widehat A\) và mask thật \(A\):

\[
\operatorname{IoU}
=\frac{|\widehat A\cap A|}
{|\widehat A\cup A|},
\]

\[
\operatorname{Dice}
=\frac{2|\widehat A\cap A|}
{|\widehat A|+|A|}.
\]

Khi hai mẫu số đều có nghĩa, có quan hệ:

\[
\boxed{\operatorname{Dice}=\frac{2\operatorname{IoU}}{1+\operatorname{IoU}}}.
\]

**Ví dụ:** Hai mask có \(|\widehat A|=40\), \(|A|=50\), vùng giao bằng 30 pixel:

\[
|\widehat A\cup A|=40+50-30=60,
\]

\[
\operatorname{IoU}=\frac{30}{60}=0{,}5,
\qquad
\operatorname{Dice}=\frac{60}{90}\approx0{,}6667.
\]

Dice/IoU thường tính trên **mask sau threshold hoặc argmax**, nên khác BCE, vốn sử dụng xác suất và phản ánh độ tự tin. Soft Dice loss hoặc các surrogate chồng lắp có thể được dùng để huấn luyện, nhưng **soft Dice loss không bằng metric Dice nhị phân** và cách tính macro/micro, loại bỏ lớp nền, xử lý ảnh không có đối tượng phải được công bố.

### 8.3. Cảnh báo về aggregation

Hai cách tổng hợp có thể cho số khác:

- **Micro IoU:** cộng số pixel giao/hợp trên toàn tập trước khi chia.
- **Macro IoU:** tính IoU từng ảnh/lớp trước rồi lấy trung bình theo một quy tắc.

Nếu ảnh có kích thước khác nhau hoặc lớp hiếm, micro có thể bị chi phối bởi ảnh/lớp lớn; macro nhạy với trường hợp ít pixel. Không so sánh hai bảng kết quả khi protocol aggregation khác nhau.

## 9. Phát hiện vật thể: classification/regression losses và mAP

Một detector thường tối ưu tổ hợp:

\[
J=\lambda_{\mathrm{cls}}L_{\mathrm{cls}}
+\lambda_{\mathrm{box}}L_{\mathrm{box}}
+\lambda_{\mathrm{aux}}L_{\mathrm{aux}},
\]

trong đó:

- \(L_{\mathrm{cls}}\): loss phân lớp candidate/anchor/query, có thể dùng BCE, cross-entropy hoặc focal loss.
- \(L_{\mathrm{box}}\): loss hồi quy hộp, có thể dựa trên tọa độ hoặc biến thể IoU có surrogate khả vi.
- \(L_{\mathrm{aux}}\): loss phụ trợ như objectness hoặc phân đoạn, tùy kiến trúc.

**mAP (mean average precision)** thường tính bằng cách ghép các dự đoán với ground truth theo ngưỡng IoU, xếp hạng confidence rồi tổng hợp AP qua lớp và/hoặc ngưỡng. Cách tính phụ thuộc benchmark. Nó **không đơn giản là trung bình classification loss**, và không thể suy ra từ ba thành phần loss mà không chạy quy trình đánh giá.

Ví dụ tăng \(\lambda_{\mathrm{box}}\) có thể cải thiện localization nhưng giảm chất lượng xếp hạng lớp; mAP thay đổi theo cả hai. Khi so sánh detector phải cố định image resolution, post-processing, NMS nếu có, giới hạn số dự đoán, matching protocol và metric benchmark.

## 10. Văn bản và âm thanh: token/sequence loss khác chỉ số chuỗi

### 10.1. Mô hình ngôn ngữ và perplexity

Với mô hình dự đoán token tiếp theo, thường tối ưu negative log-likelihood trung bình trên token hợp lệ:

\[
L_{\mathrm{token}}
=-\frac1T\sum_{t=1}^{T}
\log p_\theta(x_t\mid x_{<t}),
\]

trong đó \(T\) là số token được tính loss, đã loại padding hoặc token bị ignore theo quy tắc.

Perplexity (PPL) dưới đúng protocol tokenization/loss có thể được viết:

\[
\boxed{\operatorname{PPL}=\exp(L_{\mathrm{token}})}.
\]

Trên **cùng dữ liệu và tokenization**, giảm loss này làm perplexity giảm. Nhưng PPL không tự nói văn bản sinh ra có đúng thông tin, hữu ích hoặc phù hợp với con người. So sánh PPL giữa tokenizer khác nhau cần thận trọng vì đơn vị token và mục tiêu dự đoán thay đổi.

### 10.2. Sinh chuỗi và BLEU/ROUGE

Với dịch máy hoặc tóm tắt, mô hình thường được huấn luyện bằng teacher forcing và cross-entropy theo token tham chiếu. Khi suy luận, mô hình sinh một **chuỗi** bằng greedy/beam/sampling; metric như BLEU hoặc ROUGE so chuỗi sinh với tham chiếu theo quy tắc n-gram/khớp chuỗi.

Loss token thấp hơn **không bảo đảm** BLEU/ROUGE cao hơn vì: chính sách giải mã, sự tích lũy sai lệch qua bước sinh, nhiều câu trả lời đúng và cấu trúc metric khác mục tiêu token-level. Cần ghi rõ tokenizer, cách chuẩn hóa văn bản, beam size/decoding và bộ tham chiếu.

### 10.3. Nhận dạng tiếng nói và WER

Đối với automatic speech recognition (ASR), loss có thể là CTC, attention/seq2seq cross-entropy hoặc objective kết hợp. WER (word error rate) được tính:

\[
\boxed{\operatorname{WER}=\frac{S+D+I}{N_{\mathrm{ref}}}},
\]

trong đó \(S,D,I\) lần lượt là số từ thay thế, bị xóa và chèn; \(N_{\mathrm{ref}}\) là số từ của câu tham chiếu. WER có thể **vượt 100%** nếu số từ chèn nhiều, và cần chuẩn hóa văn bản nhất quán trước khi đếm.

Việc giảm CTC loss không bảo đảm WER giảm theo từng epoch vì bước giải mã, language model, beam search và lỗi chuỗi phụ thuộc nhiều yếu tố. Ngoài WER toàn bộ, nên đánh giá theo tiếng ồn, micro, giọng nói, phương ngữ hoặc độ dài phát ngôn khi phù hợp.

## 11. Chuỗi thời gian và đồ thị: đơn vị đánh giá quyết định ý nghĩa metric

### 11.1. Dự báo theo nhiều horizon

Mô hình dự báo \(H\) bước tiếp theo có thể tối ưu loss trung bình trên các cặp (mẫu, horizon):

\[
L_{\mathrm{forecast}}
=\frac1{NH}\sum_{i=1}^{N}\sum_{h=1}^{H}
|\widehat y_{i,h}-y_{i,h}|.
\]

Nhưng nghiệp vụ có thể quan tâm nhất đến 24 giờ tới, đỉnh tải ở giờ thứ 12 hoặc số lần vượt ngưỡng. Khi đó nên báo MAE/RMSE **theo từng horizon và nhóm điều kiện**, kèm metric mục tiêu nếu có. Loss trung bình có thể che việc lỗi tăng mạnh ở horizon xa.

Chuỗi thời gian phải được chia theo thời điểm phù hợp, tránh đặc trưng tương lai và các cửa sổ chồng lấn xuyên split; không thể khắc phục leakage bằng cách đổi metric.

### 11.2. GNN phân loại nút và edge prediction

Trong phân loại nút, objective có thể chỉ tính cross-entropy trên **train nodes có nhãn**. Metric đánh giá có thể là micro-F1, macro-F1 hoặc accuracy trên val/test nodes.

Với dự đoán cạnh, có thể tối ưu binary cross-entropy trên positive/negative edges được lấy mẫu, rồi báo ROC-AUC, AP, Hits@K hoặc MRR trên protocol đánh giá. Negative sampling làm **tỷ lệ nhãn trong train** khác phân phối các cặp nút thực tế; metric phải ghi rõ cách tạo negative và phạm vi ứng dụng.

Trong bài toán ranking đồ thị hoặc gợi ý, loss như pairwise ranking có thể cải thiện thứ hạng, còn metric Recall@K hoặc NDCG@K chỉ quan tâm top K. Phải xác định tập ứng viên, cách loại item đã quan sát, negative sampling và đơn vị người dùng/nút trước khi so sánh.

### 11.3. Tóm tắt theo loại dữ liệu

| Dữ liệu | Objective huấn luyện thường gặp | Metric đánh giá phổ biến | Sai lệch cần chú ý |
|---|---|---|---|
| Ảnh phân loại | Cross-entropy, focal loss | Accuracy, macro-F1, PR-AUC | Lớp hiếm, shift camera |
| Ảnh segmentation | Pixel CE/BCE, soft Dice | mIoU, Dice theo lớp | Mask threshold, lớp nền |
| Ảnh object detection | Cls loss + box loss | mAP theo protocol | Ranking, IoU matching, NMS |
| Âm thanh ASR | CTC hoặc sequence CE | WER/CER | Giải mã, cách chuẩn hóa |
| Văn bản sinh | Token CE | Perplexity, BLEU/ROUGE, đánh giá nhiệm vụ | Teacher forcing vs generation |
| Chuỗi thời gian | MSE, MAE, pinball loss | MAE/RMSE theo horizon, coverage | Drift, dữ liệu tương lai |
| Đồ thị | Node/edge CE, ranking loss | Macro-F1, AP, Hits@K, NDCG | Split/negative sampling |

Đây là các **cặp gợi ý**, không phải ánh xạ bắt buộc. Ví dụ, khi mô hình dự đoán xác suất rủi ro, calibration và chi phí quyết định có thể quan trọng hơn accuracy dù dữ liệu là ảnh, văn bản hay chuỗi thời gian.

## 12. Chọn checkpoint theo metric nào?

### 12.1. Không dùng train loss để chọn thay test

Một quy trình thường dùng:

1. **Train:** tối ưu objective và xem loss/gradient để phát hiện lỗi học.
2. **Validation:** chọn kiến trúc, epoch, learning rate, regularization, threshold hoặc các hyperparameter khác theo tiêu chí đã xác định.
3. **Test:** đo hiệu năng cuối cùng của cấu hình đã chọn và báo cáo kết quả độc lập.

Dừng sớm theo **val_loss** có thể hợp lý nếu ưu tiên xác suất hoặc muốn một chỉ số mượt, nhưng nếu mục tiêu vận hành là recall ở một giới hạn FP, phải kiểm tra metric tương ứng trên validation. Có thể theo dõi nhiều metric, nhưng cần định nghĩa **metric chính và tie-breaker** trước khi dùng kết quả để chọn model.

Nếu lặp lại nhiều lần điều chỉnh theo test, test đã trở thành validation trên thực tế; ước lượng cuối sẽ có nguy cơ lạc quan.

### 12.2. Threshold được chọn ở đâu?

Giả sử mạng trả xác suất lớp dương \(p_\theta(x)\). Đối với threshold \(\tau\):

\[
\widehat y_\tau(x)=\mathbf1[p_\theta(x)\ge\tau].
\]

Nên chọn \(\tau\) trên validation, ví dụ tối đa F1 hoặc đạt recall tối thiểu dưới ràng buộc false positive rate. Sau đó **khóa threshold** để đánh giá test.

Nếu thay threshold trong lúc xem lỗi test, việc báo một điểm test duy nhất có thể khiến kết quả bị thiên lệch. Nếu quyết định phụ thuộc chi phí, phải quy đổi chi phí và độ tin cậy của xác suất trước khi chọn ngưỡng.

### 12.3. Khi nào dùng loss làm metric?

Một hàm loss có thể đồng thời được báo như metric đánh giá nếu nó đo điều ta quan tâm. Ví dụ **held-out negative log-likelihood** đánh giá chất lượng mô hình xác suất. Tuy vậy cần phân biệt:

- **train NLL:** được tối ưu và chịu hiệu ứng ghi nhớ train;
- **validation NLL:** dùng lựa chọn model;
- **test NLL:** dùng đánh giá ngoài mẫu;
- **total objective:** có thể thêm regularization hoặc các hạng phụ, vì vậy khác NLL thuần.

Một con số “loss” không đủ ý nghĩa nếu thiếu split, reduction, unit, weight, mask và các thành phần được cộng vào.

## 13. Class weighting, focal loss và việc thay đổi objective

### 13.1. Weighted loss không chỉ là chỉnh tốc độ hội tụ

Với BCE có trọng số dương \(w_+\) và âm \(w_-\):

\[
L_{\mathrm{weighted}}=
-\frac1N\sum_i
\left[
w_+y_i\ln p_i
+w_-(1-y_i)\ln(1-p_i)
\right].
\]

Điều này **đổi đóng góp gradient tương đối** của lớp dương/âm. Nó có thể tăng recall lớp hiếm nhưng cũng có thể làm precision hoặc calibration giảm; phải đo bằng validation trên phân phối phù hợp.

Trong PyTorch, BCEWithLogitsLoss với pos_weight thay đổi trọng số hạng dương; cách chuẩn hóa khi dùng reduction="mean" và các weight bổ sung cần đọc đúng API, không mặc định giống công thức đã chia theo tổng trọng số.

### 13.2. Focal loss và metric lớp hiếm

Focal loss giảm tương đối đóng góp của các mẫu dễ bằng một hệ số phụ thuộc xác suất dự đoán. Trong detection hoặc classification lớp hiếm, phương pháp này có thể hữu ích, nhưng không phải lúc nào cũng cho macro-F1, AP hoặc calibration tốt hơn BCE/CE.

Thực nghiệm cần cố định backbone, split, ngân sách tối ưu, seed, cách sampling và ngưỡng đánh giá; sau đó mới đánh giá việc thay loss có cải thiện metric mục tiêu hay không.

### 13.3. Loss tổng có đơn vị và trọng số khác nhau

Nếu mô hình đa nhiệm dự đoán nhãn ảnh và một giá trị hồi quy:

\[
J=\lambda_{\mathrm{cls}}L_{\mathrm{CE}}
+\lambda_{\mathrm{reg}}L_{\mathrm{MSE}}.
\]

Giả sử \(L_{\mathrm{CE}}=0{,}5\) còn \(L_{\mathrm{MSE}}=100\), hai trị số không thể trực tiếp cho biết nhánh hồi quy “quan trọng hơn”. Độ lớn phụ thuộc **đơn vị mục tiêu và reduction**. Việc chọn \(\lambda\) cần dựa trên mục tiêu, gradient/hiệu quả học và đánh giá từng nhiệm vụ; chỉ cộng loss thô mà không xem scale có thể làm một nhánh chi phối tối ưu.

## 14. Mã PyTorch: loss khả vi và metric tách riêng

Đoạn mã sau sử dụng dữ liệu nhị phân **tổng hợp**, một mạng tuyến tính, BCEWithLogitsLoss để huấn luyện, sau đó lựa chọn checkpoint theo **validation BCE** và threshold theo **validation F1**. Cuối cùng chỉ dùng test để báo cáo. Không có kết quả benchmark nào được giả định trước khi chạy.

### 14.1. Chuẩn bị dữ liệu và vòng train

~~~python
import copy
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

torch.manual_seed(42)

# Dữ liệu tổng hợp: chỉ nhằm minh họa quy trình.
n, d = 1200, 8
x = torch.randn(n, d)
true_w = torch.tensor([1.0, -0.8, 0.5, 0.0, 0.3, -0.5, 0.0, 0.2])
true_logits = x @ true_w - 2.4
y = torch.bernoulli(torch.sigmoid(true_logits)).float()

# Giữ split độc lập, không sử dụng nhãn validation/test để đặt loss.
train_x, train_y = x[:800], y[:800]
val_x, val_y = x[800:1000], y[800:1000]
test_x, test_y = x[1000:], y[1000:]

train_loader = DataLoader(
    TensorDataset(train_x, train_y),
    batch_size=64,
    shuffle=True,
)

model = nn.Linear(d, 1)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-2)
criterion = nn.BCEWithLogitsLoss()

def predict_logits(features):
    return model(features).squeeze(-1)

def evaluate_nll(features, labels):
    model.eval()
    with torch.no_grad():
        logits = predict_logits(features)
        return criterion(logits, labels).item()

best_val_nll = float("inf")
best_state = None

for epoch in range(30):
    model.train()
    sum_train_loss = 0.0
    n_train_seen = 0

    for batch_x, batch_y in train_loader:
        optimizer.zero_grad(set_to_none=True)
        batch_logits = predict_logits(batch_x)
        objective = criterion(batch_logits, batch_y)
        objective.backward()
        optimizer.step()

        # Tổng theo số mẫu để không lệch ở batch cuối nhỏ hơn.
        batch_n = batch_y.numel()
        sum_train_loss += objective.detach().item() * batch_n
        n_train_seen += batch_n

    train_nll = sum_train_loss / n_train_seen
    val_nll = evaluate_nll(val_x, val_y)

    if val_nll < best_val_nll:
        best_val_nll = val_nll
        best_state = copy.deepcopy(model.state_dict())

    print(
        f"epoch={epoch + 1:02d}, "
        f"train_bce={train_nll:.4f}, "
        f"val_bce={val_nll:.4f}"
    )

model.load_state_dict(best_state)
~~~

Giải thích:

- criterion tính **objective có gradient**. optimizer cập nhật weight từ objective.backward().
- Metrics trong khối no_grad() không tham gia cập nhật tham số.
- Khi log loss batch với reduction mean, nhân với số mẫu giúp báo trung bình đúng cho các batch khác kích thước.
- best_state được deepcopy để giữ **snapshot trọng số** của epoch được chọn; không giữ tham chiếu trực tiếp tới các tensor weight đang tiếp tục thay đổi.
- Chọn checkpoint theo val BCE có thể khác checkpoint tối đa F1; đó là một quyết định cần được ghi rõ.

Trong ví dụ, nhãn được sinh từ phân phối xác suất dựa vào đặc trưng, nên tỷ lệ dương phụ thuộc lần lấy mẫu. Không có giả định rằng chính xác 5%, 10% hoặc một số lượng dương nhất định sẽ xuất hiện trong từng split.

### 14.2. Tính metric không cần gradient

~~~python
def binary_metrics(probs, labels, threshold):
    predicted = probs >= threshold
    actual = labels.bool()

    tp = int((predicted & actual).sum().item())
    fp = int((predicted & ~actual).sum().item())
    tn = int((~predicted & ~actual).sum().item())
    fn = int((~predicted & actual).sum().item())

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )
    accuracy = (tp + tn) / (tp + fp + tn + fn)
    brier = torch.mean((probs - labels) ** 2).item()

    return {
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "brier": brier,
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
    }

model.eval()
with torch.no_grad():
    val_probs = torch.sigmoid(predict_logits(val_x))
    test_probs = torch.sigmoid(predict_logits(test_x))

thresholds = [i / 20 for i in range(1, 20)]  # 0.05, ..., 0.95

# Chỉ chọn threshold từ validation.
best_threshold = max(
    thresholds,
    key=lambda t: binary_metrics(val_probs, val_y, t)["f1"],
)
val_report = binary_metrics(val_probs, val_y, best_threshold)

# Khóa model + threshold, chỉ sau đó đánh giá test.
test_report = binary_metrics(
    test_probs, test_y, best_threshold
)

print("chosen_threshold =", best_threshold)
print("validation =", val_report)
print("test =", test_report)
print("test_bce =", evaluate_nll(test_x, test_y))
~~~

Ví dụ cố tình chỉ dùng một tập validation để chọn threshold nhằm minh họa luồng dữ liệu. Trong thí nghiệm nghiêm túc, số mẫu dương ít khiến threshold tối ưu theo F1 có thể biến động mạnh; nên cân nhắc độ bất định, ngưỡng theo chi phí, quy trình chọn hyperparameter và đánh giá ngoài mẫu lớn hơn.

Nếu muốn đổi tiêu chí thành “recall cao nhất với precision ít nhất 0,8”, ta cần quy tắc chọn threshold riêng, giải quyết cả trường hợp **không có threshold nào đạt ràng buộc**. Không tự tuyên bố một model hợp lệ khi ràng buộc không đạt.

### 14.3. So sánh loss và metric trong cùng lượt chạy

Một bảng log hữu ích:

| Epoch | Train BCE | Val BCE | Val F1 @ threshold đã quy định | Val Brier |
|---|---|---|---|---|
| 1 | Theo kết quả chạy | Theo kết quả chạy | Theo kết quả chạy | Theo kết quả chạy |
| 2 | Theo kết quả chạy | Theo kết quả chạy | Theo kết quả chạy | Theo kết quả chạy |
| ... | ... | ... | ... | ... |

Không điền các giá trị giả vào bảng và gọi đó là thực nghiệm. Nếu báo F1 mỗi epoch, nên chọn ngưỡng **cố định trước** hoặc nói rõ đang chọn lại theo validation. Việc chọn đi chọn lại threshold trong suốt quá trình thử nghiệm có thể làm kết quả validation trở nên lạc quan.

## 15. Keras: loss và metrics trong compile/fit

Trong TensorFlow/Keras, một cấu hình điển hình:

~~~python
import tensorflow as tf

model = tf.keras.Sequential(
    [
        tf.keras.Input(shape=(8,)),
        tf.keras.layers.Dense(16, activation="relu"),
        tf.keras.layers.Dense(1),  # logit, không thêm sigmoid
    ]
)

model.compile(
    optimizer=tf.keras.optimizers.Adam(learning_rate=1e-3),
    loss=tf.keras.losses.BinaryCrossentropy(from_logits=True),
    metrics=[
        tf.keras.metrics.BinaryAccuracy(
            threshold=0.0, name="accuracy_at_logit_zero"
        ),
        tf.keras.metrics.AUC(
            curve="PR", from_logits=True, name="pr_auc"
        ),
    ],
)
~~~

**Giải thích:** Đầu ra là logits; BinaryCrossentropy(from_logits=True) dùng logits để tính loss. BinaryAccuracy(threshold=0.0) phù hợp với **logit threshold 0**, tương đương xác suất sigmoid 0,5. Nếu metric nhận xác suất, ngưỡng và cấu hình metric phải thay tương ứng. AUC với curve="PR", from_logits=True mô tả đường precision–recall theo cơ chế ngưỡng của metric; giá trị AUC xấp xỉ theo discretization có thể khác Average Precision (AP) theo cách tích phân hoặc nội suy của một benchmark cụ thể.

Keras thêm metrics vào báo cáo fit/evaluate, nhưng chúng không tự tham gia gradient nếu chỉ được khai báo ở metrics. Các metric vẫn cần input/label shape phù hợp. Trong model subclassing với train_step riêng, lập trình viên phải tự cập nhật metric đúng cách hoặc dùng cơ chế compile đầy đủ.

## 16. Thiết kế metric theo mục tiêu nghiệp vụ và giới hạn dữ liệu

### 16.1. Đặt một metric chính, thêm guardrail

Một thiết kế thực nghiệm rõ ràng:

- **Metric chính:** dùng để chọn model hoặc kết luận cải thiện; ví dụ macro-F1, PR-AUC, WER hoặc MAE.
- **Guardrail:** tiêu chí không được suy giảm vượt mức; ví dụ recall trên lớp an toàn, false positive rate, inference latency, bộ nhớ hoặc chi phí.
- **Metric chẩn đoán:** loss, gradient norm, calibration, kết quả theo nhóm, error breakdown.
- **Chi phí quyết định:** nếu có thể định lượng, dùng bảng chi phí để chọn ngưỡng/hành động.

Cùng một objective có thể đi với nhiều metric đánh giá. Không nên tạo một danh sách lớn rồi chọn metric nào cải thiện đẹp nhất **sau khi đã nhìn kết quả**; cách đó làm tăng nguy cơ báo cáo thiên lệch.

### 16.2. Đánh giá theo nhóm và phân phối

Với dữ liệu mất cân bằng hoặc shift, số tổng có thể che hiệu năng kém ở:

- Loại camera hoặc điều kiện ánh sáng trong ảnh.
- Micro, tiếng ồn, ngôn ngữ, người nói trong âm thanh.
- Chủ đề, độ dài, ngôn ngữ hoặc thời kỳ của văn bản.
- Horizon, thời điểm mùa vụ, loại thiết bị trong chuỗi thời gian.
- Loại nút/cạnh, bậc nút, graph source trong dữ liệu đồ thị.

Ví dụ metric tổng accuracy 95% có thể gồm nhóm A accuracy 99% và nhóm B 60% nếu nhóm B rất ít mẫu. Cần báo **số lượng mẫu mỗi nhóm, tỷ lệ nhãn và khoảng bất định khi phù hợp**. Không kết luận nhóm ít mẫu là tốt/xấu một cách chắc chắn chỉ từ tỷ lệ quan sát.

### 16.3. Chất lượng metric phụ thuộc cách đo

Trước khi so sánh run A và B, ghi rõ:

1. Cùng phiên bản dữ liệu và split manifest.
2. Cùng preprocessing/label mapping và cách tính ignore mask.
3. Cùng ngưỡng, giải mã hoặc quy tắc tuning trên validation.
4. Cùng aggregation micro/macro/weighted và đơn vị trung bình.
5. Cùng cách xử lý lớp không có mẫu, empty mask, nhãn thiếu hoặc mẫu bị bỏ qua.
6. Cùng ngân sách huấn luyện hoặc ít nhất ghi rõ số optimizer step, số dữ liệu đã thấy, thời gian/FLOPs và phần cứng.
7. Nhiều seed hoặc độ bất định khi khác biệt nhỏ.

Một model có val F1 lớn hơn 0,5 điểm phần trăm trên một tập rất nhỏ chưa đủ để kết luận cải thiện vững chắc nếu sai khác giữa seed và biến động do lấy mẫu lớn hơn mức đó.

## 17. Những nhầm lẫn thường gặp

1. **Loss càng thấp thì F1 càng cao.** Không có quan hệ tăng/giảm đơn điệu tổng quát vì F1 còn phụ thuộc ngưỡng và ma trận nhầm lẫn.
2. **Metric trong compile chính là loss được backprop.** Metrics là thành phần theo dõi; optimizer chỉ nhận gradient từ objective.
3. **Dùng accuracy làm tiêu chí duy nhất trên lớp hiếm.** Một model luôn dự đoán lớp đa số vẫn có thể có accuracy cao.
4. **Tính F1 riêng trên từng batch rồi lấy trung bình.** Thường khác F1 tính từ tổng TP/FP/FN; nếu cần F1 toàn tập phải tích lũy đủ số đếm.
5. **Tính AUC trên batch đơn.** AUC liên quan thứ hạng giữa nhiều mẫu; AUC mỗi batch không thể lấy trung bình đơn giản để ra AUC toàn tập.
6. **So sánh MSE và RMSE như cùng đơn vị.** MSE có đơn vị bình phương, RMSE dùng đơn vị mục tiêu.
7. **So sánh mAP giữa các benchmark khác protocol.** Ngưỡng IoU, cách ghép, NMS, số dự đoán tối đa và averaging có thể khác.
8. **Thay đổi threshold bằng cách xem test.** Tạo leakage trong quy trình chọn model.
9. **Thấy train loss giảm thì dừng kiểm tra validation.** Overfitting và data shift có thể khiến hiệu năng ngoài mẫu giảm.
10. **Dùng metric không tương ứng với output.** Ví dụ F1 đa nhãn tính như phân loại độc quyền hoặc BinaryAccuracy nhận logits với ngưỡng xác suất 0,5.
11. **Gộp loss nhiều nhiệm vụ mà không xem scale.** Trọng số loss và reduction ảnh hưởng trực tiếp tới gradient.
12. **Đánh giá nhầm mẫu số.** Loss theo pixel/token khác loss theo ảnh/chuỗi; padding hoặc nhãn thiếu cần mask.
13. **Dùng test để chọn tham số regularization.** Điều chỉnh theo test làm mất tính độc lập của ước lượng cuối.
14. **Quên hiệu chuẩn xác suất sau weighting/oversampling.** Metric ranking có thể tốt trong khi xác suất không phù hợp với tần suất triển khai.
15. **Tin rằng một metric tổng đủ cho mọi nhóm.** Thiếu phân tích slice có thể che lỗi trên nhóm hiếm hoặc miền mới.

## 18. Bài tập tự thực hành

### Bài 1 — Loss và accuracy

Một mẫu có nhãn \(y=1\). Mô hình lần lượt cho xác suất dương \(0{,}55\) rồi \(0{,}95\), dùng ngưỡng 0,5.

1. Accuracy của mẫu đổi không?
2. BCE trong hai trường hợp là bao nhiêu?
3. Kết quả này giải thích điều gì về training objective?

### Bài 2 — Lớp hiếm và confusion matrix

Trên 1.000 ảnh có 40 ảnh lỗi, một mô hình cho TP = 28, FN = 12, FP = 32, TN = 928.

1. Tính accuracy, precision, recall, F1 của lớp lỗi.
2. Nếu đoán tất cả ảnh là bình thường, accuracy bằng bao nhiêu?
3. Tại sao accuracy một mình có thể dẫn đến lựa chọn không phù hợp?

### Bài 3 — MAE và MSE

Hai mô hình hồi quy có lỗi tuyệt đối trên bốn mẫu lần lượt là:

- A: [0, 0, 0, 8]
- B: [2, 2, 2, 2]

Tính MAE, MSE và RMSE của từng mô hình; chỉ ra metric nào hòa và metric nào phân biệt hai mô hình.

### Bài 4 — Threshold tuning

Một mạng phát hiện sự kiện âm thanh được huấn luyện bằng BCE. Bạn có train, validation và test tách theo phiên ghi âm.

1. Nên chọn threshold để tối đa F1 trên tập nào?
2. Sau khi đã chọn, dùng tập nào để báo hiệu năng cuối?
3. Có được thay đổi threshold sau khi xem những lỗi test khó không? Giải thích.

### Bài 5 — mIoU và Dice

Một mask có 25 pixel dương dự đoán, ground truth có 35 pixel dương, và vùng giao là 20 pixel.

1. Tính hợp, IoU và Dice.
2. Giải thích vì sao BCE theo pixel và IoU có thể thay đổi khác nhau qua epoch.

### Bài 6 — Chuỗi văn bản và loss token

Hai mô hình dự đoán văn bản dùng hai tokenizer khác nhau. Một mô hình có perplexity 9, mô hình kia perplexity 8 trên tập câu giống nhau.

1. Có thể tuyên bố mô hình thứ hai sinh văn bản hữu ích hơn chỉ từ hai con số này không?
2. Cần kiểm soát điều kiện gì khi so sánh perplexity?
3. Nếu ứng dụng là tóm tắt, còn nên đo những gì?

### Bài 7 — Loss nhiều nhiệm vụ

Một mô hình có objective:

\[
J=0{,}2L_{\mathrm{classification}}+0{,}8L_{\mathrm{regression}}.
\]

Hai loss có thang đo lần lượt 0,5 và 100. Hãy giải thích tại sao không nên kết luận task hồi quy quan trọng gấp 4 lần chỉ vì hai hệ số 0,2 và 0,8; đề xuất cách theo dõi thực nghiệm.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1:** Cả hai dự đoán đúng nên accuracy vẫn 100% cho mẫu. BCE lần lượt là \(-\ln(0{,}55)\approx0{,}59784\) và \(-\ln(0{,}95)\approx0{,}05129\). Objective có gradient liên tục để cải thiện xác suất dù quyết định qua ngưỡng không đổi.

**Bài 2:** Accuracy \(=(28+928)/1000=95{,}6\%\); precision \(=28/(28+32)=46{,}67\%\); recall \(=28/(28+12)=70\%\); F1 \(=56/(56+32+12)=56\%\). Đoán tất cả bình thường cho accuracy \(960/1000=96\%\) nhưng recall lỗi 0%. Accuracy chỉ ưu tiên số trường hợp đúng tổng thể, dễ bỏ qua lớp hiếm.

**Bài 3:** A có MAE \(=8/4=2\), MSE \(=64/4=16\), RMSE \(=4\). B có MAE \(=8/4=2\), MSE \(=16/4=4\), RMSE \(=2\). MAE hòa; MSE/RMSE ưu tiên B vì không có lỗi quá lớn.

**Bài 4:** Tìm threshold trên validation theo tiêu chí đã định. Khóa model và threshold, rồi đánh giá một lần trên test giữ riêng. Không thay đổi sau khi xem lỗi test; làm vậy sẽ dùng test để chọn cấu hình và làm kết quả cuối lạc quan.

**Bài 5:** Hợp \(=25+35-20=40\); IoU \(=20/40=0{,}5\); Dice \(=40/(25+35)=2/3\approx0{,}6667\). BCE đánh giá xác suất theo pixel và mức tự tin; IoU đánh giá vùng nhị phân sau quyết định nên không có quan hệ đơn điệu chung.

**Bài 6:** Không thể kết luận chất lượng sinh văn bản tổng thể. Perplexity phụ thuộc tokenizer, đơn vị token, protocol tính NLL và tập đánh giá; cần thống nhất tokenizer/đơn vị hoặc thiết kế so sánh thích hợp. Đối với tóm tắt còn cần đánh giá thông tin đúng, độ bao phủ, ROUGE và tiêu chí phù hợp với người dùng.

**Bài 7:** Đóng góp số học được cân bởi cả hệ số và scale loss: \(0{,}2\cdot0{,}5=0{,}1\), \(0{,}8\cdot100=80\). Nhưng đóng góp **gradient** còn phụ thuộc đạo hàm của từng loss theo tham số, không thể đọc trực tiếp từ giá trị loss. Cần theo dõi từng loss, gradient norm từng nhiệm vụ, metric validation của từng head và ảnh hưởng khi chỉnh \(\lambda\).

</details>

## 19. Quy trình lựa chọn và kiểm chứng

Trước khi huấn luyện, viết rõ:

1. **Đơn vị dự đoán và phân phối mục tiêu:** ảnh, pixel, token, frame, cửa sổ thời gian, nút, cạnh; có sampling/weighting không?
2. **Objective:** phương trình loss, regularization, mask, loss weights và reduction; biết gradient xuất phát từ đâu.
3. **Output:** logits, xác suất, hộp, mask, chuỗi hay giá trị liên tục; chọn API loss khớp output.
4. **Metric chính:** cần tối đa hay tối thiểu, cách aggregation và xử lý lớp/nhóm hiếm.
5. **Metric phụ và guardrail:** calibration, latency, chi phí, sai số lớp hiếm hoặc hiệu năng theo nhóm.
6. **Validation protocol:** chọn epoch, cấu hình và threshold bằng dữ liệu nào; có tách biệt test không?
7. **Baselines:** lớp đa số, mô hình tuyến tính hoặc dự đoán hằng số, cùng dữ liệu và metric.
8. **Báo cáo:** nhiều seed khi cần, số lượng mẫu, phiên bản dữ liệu, bảng kết quả theo nhóm, phân tích lỗi và độ bất định.

Bảng tra nhanh:

| Mục đích | Objective hợp lý để bắt đầu | Metric nên cân nhắc |
|---|---|---|
| Phân loại xác suất | CE/BCE với logits | Held-out NLL, accuracy, calibration |
| Phát hiện lớp hiếm | BCE/weighted BCE/focal theo thiết kế | Precision, recall, PR-AUC, chi phí |
| Segmentation | Pixel CE/BCE, Dice surrogate | Per-class IoU/Dice, mIoU |
| Object detection | Cls + localization loss | mAP theo benchmark và metric lỗi nghiêm trọng |
| Hồi quy thông thường | MSE hoặc MAE | MAE, RMSE, sai số theo nhóm |
| Dự báo phân vị | Pinball loss | Coverage, pinball test, interval quality |
| Sinh văn bản | Token-level CE/NLL | PPL cùng protocol, task metric, kiểm tra factuality |
| Nhận dạng tiếng nói | CTC/seq2seq CE | WER/CER theo nguồn/tiếng ồn |
| Ranking hoặc GNN đề xuất | Pairwise/listwise/sampled loss | Recall@K, MRR, NDCG@K |

Training objective xác định **tín hiệu mà optimizer nhìn thấy**; metric đánh giá xác định **bằng chứng về chất lượng mà người dùng và nhóm nghiên cứu nhận được**. Khi hai đại lượng khác nhau, lựa chọn đúng không phải chỉ giảm loss bằng mọi giá mà là thiết kế loss đủ tốt để học, kiểm tra metric phù hợp trên dữ liệu độc lập và giải thích giới hạn của kết quả. Đó là cơ sở để so sánh kiến trúc và phương pháp tối ưu một cách đáng tin trong **AI_DEEP_LEARNING**.

