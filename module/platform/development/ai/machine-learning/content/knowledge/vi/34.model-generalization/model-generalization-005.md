# Regularization, early stopping và lựa chọn mô hình đơn giản

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao mô hình có thể khớp tốt dữ liệu huấn luyện nhưng tổng quát hóa kém.
2. Phân tích quan hệ giữa độ phức tạp mô hình, bias, variance và sai số trên dữ liệu mới.
3. Phân biệt regularization L1, L2 và Elastic Net.
4. Chọn kỹ thuật regularization phù hợp với mô hình tuyến tính, cây quyết định, SVM và mạng nơ-ron.
5. Dùng early stopping dựa trên validation đúng cách và tránh rò rỉ từ test.
6. So sánh mô hình bằng validation, cross-validation và nested cross-validation.
7. Áp dụng one-standard-error rule để ưu tiên mô hình đơn giản khi hiệu năng tương đương.
8. Dùng learning curve và metric theo lớp để chẩn đoán underfitting, overfitting.
9. Xây dựng pipeline tiền xử lý và tìm siêu tham số mà không làm rò rỉ dữ liệu.
10. Lập quy trình lựa chọn mô hình có thể tái lập và phù hợp mục tiêu triển khai.

Bài thuộc chương **Khả năng khái quát** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trọng tâm của bài là kiểm soát độ phức tạp và lựa chọn mô hình dựa trên bằng chứng từ dữ liệu chưa dùng để fit. Mô hình tốt không phải mô hình có điểm train cao nhất, mà là mô hình đạt hiệu năng đáng tin cậy trên dữ liệu mới với độ phức tạp, chi phí và rủi ro phù hợp.

## 1. Vì sao cần regularization và lựa chọn mô hình?

Giả sử một nhóm xây dựng mô hình dự đoán học viên có hoàn thành khóa học hay không. Mô hình ban đầu dùng vài đặc trưng như tiến độ, số lần đăng nhập và điểm quiz. Sau đó nhóm thêm hàng trăm biến tương tác, đa thức bậc cao và quy tắc đặc thù cho từng học viên.

Điểm trên tập huấn luyện tăng dần, thậm chí đạt gần 100%. Nhưng khi triển khai cho học viên mới hoặc khóa học mới, hiệu năng giảm mạnh. Mô hình đã học cả nhiễu, sai lệch ngẫu nhiên và những chi tiết riêng của tập train.

Ba công cụ giúp kiểm soát vấn đề:

- **Regularization:** thêm ràng buộc hoặc penalty để hạn chế mô hình quá phức tạp.
- **Early stopping:** dừng huấn luyện khi hiệu năng validation không còn cải thiện.
- **Model selection:** so sánh mô hình và siêu tham số trên dữ liệu đánh giá phù hợp, ưu tiên mô hình đủ tốt và đơn giản.

Ba công cụ này bổ trợ nhau. Regularization tác động vào không gian mô hình hoặc quá trình học; early stopping kiểm soát thời gian/số vòng tối ưu; model selection quyết định cấu hình nào có bằng chứng tổng quát hóa tốt hơn.

## 2. Underfitting, overfitting và khả năng khái quát

### 2.1. Underfitting

Underfitting xảy ra khi mô hình quá đơn giản hoặc chưa học đủ để nắm được quy luật chính.

Dấu hiệu thường gặp:

- Sai số train cao.
- Sai số validation cũng cao.
- Thêm dữ liệu cùng phân phối không cải thiện nhiều nếu biểu diễn hoặc mô hình vẫn quá yếu.
- Mô hình bỏ lỡ quan hệ phi tuyến hoặc tương tác quan trọng.

Ví dụ dữ liệu có quan hệ cong rõ ràng nhưng mô hình chỉ dùng đường thẳng và không có feature phù hợp.

### 2.2. Overfitting

Overfitting xảy ra khi mô hình khớp quá sát dữ liệu train, gồm cả nhiễu hoặc chi tiết không lặp lại trong quần thể.

Dấu hiệu:

- Metric train rất tốt.
- Metric validation kém hơn rõ rệt.
- Kết quả thay đổi mạnh theo split hoặc random seed.
- Mô hình có quá nhiều tham số/nhánh/đặc trưng so với lượng dữ liệu hữu ích.

Ví dụ cây quyết định phát triển sâu tới mức mỗi lá chứa một vài mẫu, ghi nhớ cả ngoại lệ riêng của train.

### 2.3. Generalization gap

Với loss, có thể định nghĩa:

\[
Gap=L_{validation}-L_{train}.
\]

Gap lớn thường là dấu hiệu overfitting, nhưng cần đọc cùng mức loss tuyệt đối. Train loss 0,01 và validation loss 0,02 có gap nhỏ; train loss 1,0 và validation loss 1,01 cũng có gap nhỏ nhưng cả hai đều có thể quá cao.

Với metric càng cao càng tốt như accuracy hoặc F1, có thể xem chênh lệch train minus validation. Không so sánh gap giữa các split nếu phân phối hoặc độ khó của chúng khác nhau đáng kể.

## 3. Bias–variance trade-off

Sai số dự đoán có thể được phân tích thành:

- **Bias:** sai lệch do giả định hoặc cấu trúc mô hình quá đơn giản.
- **Variance:** mức độ mô hình thay đổi khi dữ liệu huấn luyện thay đổi.
- **Irreducible noise:** nhiễu vốn có trong dữ liệu và nhãn.

Trong một thiết lập hồi quy với squared error và các giả định phù hợp:

\[
\mathbb{E}[(Y-\hat f(X))^2]
=Bias(\hat f)^2+Variance(\hat f)+\sigma^2.
\]

Mô hình quá đơn giản thường có bias cao. Mô hình rất linh hoạt có thể có variance cao nếu dữ liệu ít hoặc nhiễu lớn.

Regularization thường giảm variance bằng cách hạn chế độ linh hoạt, nhưng nếu quá mạnh sẽ tăng bias. Mục tiêu là tìm điểm cân bằng trên dữ liệu validation đại diện, không phải làm mô hình càng đơn giản càng tốt.

## 4. Regularization là gì?

Regularization đưa thêm penalty hoặc ràng buộc vào quá trình học. Với mô hình tham số \(\theta\):

\[
\hat\theta=
\arg\min_\theta
\left[
\frac{1}{n}\sum_{i=1}^{n}
\ell(y_i,f_\theta(x_i))
+\lambda\Omega(\theta)
\right].
\]

Trong đó:

- \(\ell\): loss trên dữ liệu huấn luyện.
- \(\Omega(\theta)\): penalty đo độ phức tạp hoặc độ lớn tham số.
- \(\lambda\): hệ số regularization.

Khi \(\lambda=0\), penalty không ảnh hưởng. Khi \(\lambda\) tăng, mô hình bị ràng buộc mạnh hơn. Nếu quá lớn, mô hình có thể underfit.

Regularization không nhất thiết luôn là penalty trên trọng số. Với cây quyết định, giới hạn độ sâu hoặc số mẫu tối thiểu ở lá cũng là regularization. Với mạng nơ-ron, dropout, weight decay và augmentation là các kỹ thuật thường dùng để cải thiện tổng quát hóa.

## 5. L2 regularization và Ridge

L2 penalty:

\[
\Omega_{L2}(w)=\sum_{j=1}^{p}w_j^2.
\]

Trong hồi quy tuyến tính, Ridge giải:

\[
\hat w=
\arg\min_w
\left[
\sum_{i=1}^{n}(y_i-x_i^\top w)^2
+\lambda\sum_{j=1}^{p}w_j^2
\right].
\]

L2 làm các hệ số nhỏ lại một cách liên tục. Thông thường nó không đưa hệ số về đúng 0, nên phần lớn feature vẫn có thể còn trong mô hình.

### 5.1. Khi nào L2 hữu ích?

- Có nhiều feature tương quan.
- Muốn giảm độ nhạy của hệ số với mẫu train.
- Muốn giữ nhiều feature nhưng hạn chế hệ số quá lớn.
- Mô hình có thể có variance cao do đa cộng tuyến.

### 5.2. Hệ số regularization và quy ước thư viện

Một số tài liệu viết penalty bằng \(\lambda\), trong khi thư viện có thể dùng tham số nghịch đảo như C. Ví dụ trong LogisticRegression của scikit-learn, C nhỏ tương ứng regularization mạnh hơn, C lớn tương ứng regularization yếu hơn.

Không so sánh trực tiếp trị số \(\lambda\) và C giữa các thư viện nếu chưa kiểm tra công thức loss và cách chuẩn hóa theo số mẫu.

## 6. L1 regularization và Lasso

L1 penalty:

\[
\Omega_{L1}(w)=\sum_{j=1}^{p}|w_j|.
\]

Lasso giải:

\[
\hat w=
\arg\min_w
\left[
\frac{1}{2n}\|y-Xw\|_2^2
+\lambda\|w\|_1
\right].
\]

L1 có thể đưa một số hệ số về đúng 0, tạo mô hình thưa (sparse). Điều này hữu ích khi muốn giảm số feature và tăng khả năng diễn giải.

### 6.1. Ưu điểm

- Có thể loại bỏ feature không cần thiết bằng hệ số bằng 0.
- Tạo mô hình gọn hơn.
- Hỗ trợ khi số feature lớn so với số mẫu.

### 6.2. Hạn chế

- Với các feature tương quan mạnh, L1 có thể chọn một feature và bỏ feature khác theo cách không ổn định.
- Feature được chọn có thể thay đổi giữa các split.
- Sparse không đồng nghĩa với đúng về mặt nhân quả hoặc nghiệp vụ.

Nếu các feature tương quan thành nhóm, Elastic Net thường đáng thử để cân bằng khả năng chọn biến và ổn định hệ số.

## 7. Elastic Net: kết hợp L1 và L2

Elastic Net dùng cả hai loại penalty:

\[
\Omega(w)=
\alpha\|w\|_1+
\frac{1-\alpha}{2}\|w\|_2^2.
\]

Trong đó \(\alpha\in[0,1]\) điều khiển tỷ lệ L1/L2 theo quy ước của công thức trên.

- \(\alpha=1\): L1.
- \(\alpha=0\): L2 (với hệ số chuẩn hóa tương ứng).
- Giá trị ở giữa: kết hợp cả hai.

Elastic Net hữu ích khi có nhiều feature và các feature có tương quan. Nó có thể giữ nhóm feature liên quan tốt hơn Lasso thuần, nhưng vẫn cần chọn hyperparameter bằng validation/CV.

## 8. Chuẩn hóa feature trước regularization

Penalty trên hệ số phụ thuộc scale của feature. Nếu một feature đo bằng đồng có giá trị hàng triệu và feature khác là tỷ lệ từ 0 đến 1, cùng một thay đổi thực tế có thể tương ứng với độ lớn hệ số rất khác.

Với mô hình tuyến tính dùng L1/L2, thường cần scale feature số, ví dụ StandardScaler. Categorical encoding và feature số phải được xử lý đúng kiểu.

Scaler phải được fit chỉ trên train của từng fold, sau đó transform validation/test. Fit scaler trên toàn bộ dataset trước cross-validation làm rò rỉ thông tin về phân phối validation vào pipeline. Dùng Pipeline/ColumnTransformer để đóng gói tiền xử lý cùng mô hình là cách an toàn.

## 9. Regularization theo từng họ mô hình

### 9.1. Hồi quy tuyến tính và logistic regression

- Ridge/L2: shrink hệ số.
- Lasso/L1: tạo hệ số thưa.
- Elastic Net: kết hợp L1 và L2.
- Giới hạn feature hoặc dùng prior/domain constraints nếu có cơ sở.

### 9.2. Cây quyết định

Các tham số regularization phổ biến:

- max_depth: giới hạn độ sâu.
- min_samples_split: số mẫu tối thiểu để chia nút.
- min_samples_leaf: số mẫu tối thiểu trong lá.
- max_leaf_nodes: giới hạn số lá.
- ccp_alpha: cost-complexity pruning.

Cây quá sâu dễ ghi nhớ dữ liệu. Tăng min_samples_leaf hoặc pruning thường làm cây ổn định hơn, nhưng nếu quá mạnh sẽ bỏ lỡ cấu trúc thật.

### 9.3. Random Forest và Gradient Boosting

Random Forest giảm variance bằng cách kết hợp nhiều cây được huấn luyện trên các mẫu/feature ngẫu nhiên. Tuy nhiên, cây quá sâu và dữ liệu nhỏ vẫn có thể tạo dự đoán không ổn định.

Gradient Boosting có các nút điều chỉnh như số cây, learning rate, độ sâu, leaf size, subsampling và regularization theo thư viện. Nhiều cây quá sâu hoặc quá nhiều vòng boosting có thể overfit.

### 9.4. Support Vector Machine

Với SVM, tham số C điều khiển trade-off giữa biên rộng và lỗi trên train. C nhỏ thường regularize mạnh hơn; C lớn phạt lỗi mạnh hơn và có thể tạo biên phức tạp hơn. Với kernel RBF, gamma cũng điều khiển phạm vi ảnh hưởng của từng mẫu.

### 9.5. Mạng nơ-ron

Một số kỹ thuật:

- Weight decay/L2 trên trọng số.
- Dropout trong quá trình train.
- Data augmentation bảo toàn nhãn.
- Early stopping.
- Giảm kích thước mạng hoặc số tầng.
- Batch normalization trong kiến trúc phù hợp (không thay thế regularization).

Dropout chỉ hoạt động như thiết kế khi mô hình ở chế độ train; khi inference, framework thường tắt dropout và dùng quy tắc scale tương ứng.

## 10. Early stopping

Early stopping dừng huấn luyện khi metric/loss trên validation không còn cải thiện. Thay vì chọn checkpoint cuối cùng, ta giữ checkpoint tốt nhất theo tiêu chí đã định.

Ví dụ:

| Epoch | Train loss | Validation loss |
|---:|---:|---:|
| 1 | 0,68 | 0,70 |
| 5 | 0,42 | 0,48 |
| 10 | 0,25 | 0,34 |
| 15 | 0,16 | 0,33 |
| 20 | 0,10 | 0,39 |

Train loss tiếp tục giảm nhưng validation loss bắt đầu tăng sau khoảng epoch 10–15. Có thể chọn checkpoint có validation loss thấp nhất thay vì epoch 20.

### 10.1. Patience

Patience là số epoch cho phép validation không cải thiện trước khi dừng. Patience quá nhỏ có thể dừng vì nhiễu; quá lớn có thể tốn tài nguyên và đi xa vào vùng overfit.

### 10.2. Restore best weights

Khi dừng, cần khôi phục trọng số ở checkpoint tốt nhất, không mặc định giữ trọng số của epoch cuối cùng. Nhiều framework có tùy chọn restore_best_weights.

### 10.3. Early stopping không thay thế validation đúng

Nếu validation không đại diện cho dữ liệu triển khai, early stopping có thể chọn sai checkpoint. Nếu thử nhiều epoch và nhiều cấu hình rồi báo kết quả trên cùng test, test đã bị dùng gián tiếp để lựa chọn mô hình.

## 11. Validation, test và cross-validation

### 11.1. Train/validation/test

- Train: fit tham số mô hình và preprocessing.
- Validation: chọn hyperparameter, checkpoint, threshold hoặc mô hình.
- Test: ước lượng cuối cùng trên dữ liệu chưa tham gia lựa chọn.

Không dùng test để chọn regularization strength, epoch, feature hoặc cấu trúc mô hình rồi vẫn gọi kết quả đó là test độc lập.

### 11.2. K-fold cross-validation

K-fold chia dữ liệu thành K phần. Mỗi lần dùng K−1 phần để train và một phần để validation. Kết quả tổng hợp giúp giảm phụ thuộc vào một split duy nhất.

Với classification mất cân bằng, StratifiedKFold thường giữ tỷ lệ lớp gần nhau giữa các fold. Với dữ liệu theo nhóm, dùng GroupKFold hoặc split theo entity để tránh cùng nhóm xuất hiện ở cả train và validation.

Với dữ liệu thời gian, dùng time-based split hoặc TimeSeriesSplit; không xáo trộn tương lai vào quá khứ.

### 11.3. Nested cross-validation

Khi cần ước lượng hiệu năng của toàn bộ quy trình tuning, nested CV có:

- Inner loop: chọn hyperparameter.
- Outer loop: đánh giá cấu hình được chọn trên fold chưa tham gia inner loop.

Nested CV tốn chi phí hơn nhưng giúp giảm bias do lựa chọn hyperparameter trên cùng dữ liệu dùng để báo cáo.

## 12. Lựa chọn mô hình đơn giản

Nếu hai mô hình có hiệu năng validation tương đương, mô hình đơn giản hơn thường dễ triển khai, giám sát và giải thích hơn.

Độ đơn giản có thể xét qua:

- Số feature cần thiết.
- Số tham số hoặc kích thước mô hình.
- Độ sâu cây/số lá.
- Chi phí inference và bộ nhớ.
- Số bước tiền xử lý.
- Độ nhạy với seed, split và drift.
- Khả năng giải thích, kiểm toán và bảo trì.

Không nên dùng một thước đo độ phức tạp duy nhất cho mọi mô hình. Một mô hình tuyến tính có nhiều feature có thể dễ vận hành hơn một cây nhỏ nhưng cần pipeline đặc biệt; cần xem tổng chi phí.

### 12.1. One-standard-error rule

Trong cross-validation, chọn cấu hình có score tốt nhất chưa chắc là lựa chọn hợp lý nếu khác biệt rất nhỏ và nhiễu giữa các fold lớn.

One-standard-error rule chọn mô hình đơn giản nhất có score nằm trong một standard error của mô hình tốt nhất. Với loss càng thấp càng tốt, chọn mô hình đơn giản nhất có mean loss không vượt quá mean loss tốt nhất cộng một standard error theo quy tắc đã định. Với score càng cao càng tốt, dùng mean score không thấp hơn best score trừ một standard error.

Đây là heuristic để tránh chọn cấu hình phức tạp vì một khác biệt nhỏ không ổn định; không phải định lý bảo đảm mô hình đơn giản sẽ tốt hơn.

### 12.2. Pareto trade-off

Có thể so sánh mô hình trên nhiều tiêu chí:

- Hiệu năng validation.
- Độ phức tạp.
- Latency/cost.
- Khả năng giải thích.
- Độ ổn định theo segment.

Một mô hình bị trội nếu có mô hình khác tốt ít nhất bằng ở mọi tiêu chí và tốt hơn ở ít nhất một tiêu chí. Các mô hình còn lại tạo thành tập Pareto để nhóm lựa chọn theo mục tiêu triển khai.

## 13. Learning curve để chẩn đoán

Learning curve mô tả metric train và validation theo số lượng mẫu huấn luyện.

Các kiểu thường gặp:

- Cả train và validation đều kém, gap nhỏ: có thể underfit hoặc feature chưa đủ thông tin.
- Train tốt, validation kém, gap lớn: có thể overfit hoặc distribution shift.
- Validation tiếp tục cải thiện khi thêm dữ liệu: thu thập thêm dữ liệu có thể hữu ích.
- Cả hai đã ổn định: thêm dữ liệu cùng phân phối có thể mang lại lợi ích nhỏ.

Learning curve nên được tính bằng các split phù hợp và cùng quy trình preprocessing. Nếu dữ liệu thời gian, tăng số mẫu bằng cách lấy thêm tương lai có thể thay đổi phân phối; cần phân biệt hiệu ứng lượng dữ liệu với drift.

## 14. Chọn metric phù hợp khi so sánh mô hình

Không chọn mô hình chỉ theo accuracy nếu lớp mất cân bằng hoặc chi phí lỗi không đối xứng.

| Mục tiêu | Metric có thể dùng |
|---|---|
| Phân loại cân bằng | Accuracy, macro-F1 |
| Lớp dương hiếm | Precision, recall, PR-AUC, average precision |
| Cần kiểm soát false positive | Precision tại recall mục tiêu, FPR |
| Hồi quy | MAE, RMSE, pinball loss |
| Xác suất cần calibration | Brier score, log loss, reliability curve |
| Dữ liệu theo nhóm | Metric tổng hợp và metric theo từng nhóm |

Khi so sánh regularization, cần dùng cùng split, cùng preprocessing và cùng metric. Nếu tune threshold cho một mô hình, threshold phải được chọn trên validation riêng, không trên test.

## 15. Data leakage làm sai lựa chọn mô hình

Một mô hình có thể trông như tổng quát hóa tốt nếu thông tin từ validation/test đã lọt vào train.

Ví dụ:

- Fit scaler/imputer/encoder trên toàn bộ dữ liệu trước split.
- Feature chứa outcome xảy ra sau thời điểm dự đoán.
- Chia ngẫu nhiên các bản ghi của cùng user/session sang nhiều tập.
- Dùng target encoding trên toàn bộ dữ liệu.
- Chọn feature theo tương quan với target trước cross-validation.
- Dùng test nhiều lần để quyết định hyperparameter.

Giải pháp:

- Đặt preprocessing trong Pipeline.
- Chia tập trước khi fit mọi bước học từ dữ liệu.
- Dùng group/time split phù hợp.
- Thực hiện feature selection bên trong CV.
- Giữ test cuối tách biệt đến khi khóa cấu hình.

## 16. Quy trình chọn regularization và mô hình

1. Xác định mục tiêu, metric và ràng buộc triển khai.
2. Tạo baseline đơn giản.
3. Chọn split phù hợp thời gian/nhóm/lớp.
4. Đưa preprocessing vào pipeline.
5. Xác định họ mô hình và phạm vi regularization hợp lý.
6. Tuning trên validation hoặc inner CV.
7. So sánh train/validation metric và learning curve.
8. Kiểm tra hiệu năng theo lớp, nhóm và thời gian.
9. Chọn mô hình đơn giản trong nhóm hiệu năng tương đương.
10. Khóa cấu hình và đánh giá test một lần.
11. Ghi lại seed, split, version dữ liệu, hyperparameter và metric.
12. Theo dõi hiệu năng sau triển khai và đánh giá lại khi dữ liệu drift.

## 17. Ví dụ Python: chọn C cho Logistic Regression

Ví dụ dưới đây dùng Pipeline để scaler chỉ fit trong từng fold. C nhỏ tương ứng regularization mạnh hơn trong scikit-learn LogisticRegression.

~~~python
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("model", LogisticRegression(
        penalty="l2",
        solver="lbfgs",
        max_iter=2000,
        random_state=42,
    )),
])

param_grid = {
    "model__C": [0.001, 0.01, 0.1, 1.0, 10.0, 100.0],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="f1_macro",
    cv=cv,
    n_jobs=-1,
    return_train_score=True,
)
search.fit(X_train, y_train)

print("Best parameters:", search.best_params_)
print("Best CV macro-F1:", search.best_score_)
print("Best estimator:", search.best_estimator_)
~~~

Sau khi chọn cấu hình, dùng validation/test được giữ riêng để kiểm tra. Nếu dữ liệu có nhiều bản ghi cùng user hoặc có thứ tự thời gian, thay StratifiedKFold bằng GroupKFold hoặc time-based splitter phù hợp; không dùng split ngẫu nhiên chỉ vì tiện.

## 18. Ví dụ Python: early stopping với MLPClassifier

scikit-learn MLPClassifier hỗ trợ early stopping bằng cách tách một phần dữ liệu huấn luyện làm validation nội bộ. Tập test bên ngoài không được dùng cho quyết định dừng.

~~~python
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

model = Pipeline([
    ("scale", StandardScaler()),
    ("mlp", MLPClassifier(
        hidden_layer_sizes=(64, 32),
        alpha=1e-3,
        learning_rate_init=1e-3,
        early_stopping=True,
        validation_fraction=0.15,
        n_iter_no_change=15,
        max_iter=500,
        random_state=42,
    )),
])

model.fit(X_train, y_train)

mlp = model.named_steps["mlp"]
print("Epochs used:", mlp.n_iter_)
print("Best internal validation score:", mlp.best_validation_score_)
~~~

Lưu ý:

- alpha là regularization L2 trong MLPClassifier.
- validation_fraction được lấy từ phần dữ liệu đưa vào fit; không dùng tập test bên ngoài.
- Trong ví dụ Pipeline này, StandardScaler được fit trên toàn bộ X_train trước khi MLPClassifier tự tách validation nội bộ. Đây là cách minh họa gọn nhưng scaler đã thấy feature của phần validation nội bộ. Nếu cần tách biệt nghiêm ngặt, hãy tạo train/validation tường minh, fit scaler chỉ trên train con và dùng vòng lặp/framework cho phép theo dõi validation đó để lưu checkpoint tốt nhất.
- Nếu dữ liệu có thứ tự thời gian hoặc nhóm, validation nội bộ ngẫu nhiên có thể không phù hợp. Khi đó nên tự tạo validation theo thời gian/nhóm và dùng framework cho phép điều khiển checkpoint/early stopping theo split đó.
- best_validation_score_ là score theo cấu hình MLPClassifier, không nhất thiết là metric nghiệp vụ mà nhóm muốn tối ưu.

## 19. Ví dụ Python: one-standard-error rule

Ví dụ minh họa cách chọn mô hình đơn giản nhất trong số cấu hình có CV score nằm trong một standard error của cấu hình tốt nhất. Ở đây giả sử mỗi ứng viên có complexity_rank, số nhỏ hơn là đơn giản hơn.

~~~python
import numpy as np
import pandas as pd

# results có một dòng cho mỗi ứng viên:
# model, complexity_rank, fold_scores (list score theo từng fold).
rows = []
for candidate in results:
    scores = np.asarray(candidate["fold_scores"], dtype=float)
    if scores.ndim != 1 or len(scores) < 2 or not np.isfinite(scores).all():
        raise ValueError("Each candidate needs at least two finite fold scores")
    rows.append({
        "model": candidate["model"],
        "complexity_rank": candidate["complexity_rank"],
        "mean_score": scores.mean(),
        "se_score": scores.std(ddof=1) / np.sqrt(len(scores)),
    })

summary = pd.DataFrame(rows)
best = summary.loc[summary["mean_score"].idxmax()]
cutoff = best["mean_score"] - best["se_score"]

eligible = summary[summary["mean_score"] >= cutoff]
chosen = eligible.sort_values(
    ["complexity_rank", "mean_score"],
    ascending=[True, False],
).iloc[0]

print("Best mean-score model:", best["model"])
print("One-SE selected model:", chosen["model"])
print("One-SE cutoff:", cutoff)
~~~

complexity_rank phải được định nghĩa trước theo tiêu chí phù hợp, ví dụ số feature, độ sâu cây hoặc chi phí inference. Nếu số fold ít hoặc các fold có phụ thuộc, standard error đơn giản có thể không phản ánh đúng độ bất định; one-SE chỉ là quy tắc lựa chọn thực dụng.

## 20. Cách đọc kết quả khi chọn mô hình

Giả sử CV cho kết quả:

| Mô hình | Macro-F1 trung bình | SE | Độ phức tạp tương đối |
|---|---:|---:|---|
| Logistic L2, C=0,1 | 0,842 | 0,008 | Thấp |
| Logistic L2, C=10 | 0,846 | 0,012 | Thấp |
| Cây sâu | 0,849 | 0,021 | Cao |
| Random Forest | 0,850 | 0,010 | Trung bình/cao |

Chênh lệch giữa các mô hình nhỏ so với độ bất định giữa fold. Cây sâu có score trung bình cao hơn một chút nhưng SE lớn hơn và độ phức tạp cao. Có thể chọn Logistic L2 nếu đáp ứng metric và ràng buộc nghiệp vụ, sau đó kiểm tra test độc lập.

Không kết luận hai mô hình tương đương chỉ vì khoảng tin cậy chồng lấn; cần xem thiết kế so sánh paired trên cùng fold, mức chênh lệch có ý nghĩa thực tế và yêu cầu sản phẩm.

## 21. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chọn mô hình theo train score | Overfit được thưởng | Dùng validation/CV |
| Regularization quá mạnh | Underfitting | Kiểm tra learning curve và giảm penalty |
| Regularization quá yếu | Variance cao, overfit | Tăng penalty hoặc giảm độ phức tạp |
| Không scale trước L1/L2 | Penalty không công bằng giữa feature | Dùng scaler trong Pipeline |
| Fit scaler trước cross-validation | Leakage | Fit preprocessing trong từng fold |
| Chọn epoch bằng test | Test mất độc lập | Dùng validation riêng |
| Dùng random split cho dữ liệu thời gian/nhóm | Leakage và metric lạc quan | Time/group split |
| Chọn best score khi chênh lệch rất nhỏ | Chọn cấu hình phức tạp vì nhiễu | Xem SE và one-SE rule |
| Chỉ báo metric trung bình | Che giấu lớp/nhóm yếu | Báo per-class và per-segment |
| Dùng một seed | Kết quả không ổn định bị bỏ qua | Lặp seed/split phù hợp |
| Tune quá nhiều lần trên validation nhỏ | Overfit validation | Nested CV hoặc giữ holdout mới |
| Cho rằng mô hình đơn giản luôn tốt | Underfit hoặc bỏ lỡ tín hiệu | Ưu tiên đơn giản khi hiệu năng thực tế tương đương |

## 22. Bài tập thực hành

### Bài tập 1 — Chẩn đoán overfitting

Một mô hình có train accuracy 99%, validation accuracy 84%. Mô hình dùng cây quyết định sâu 25 tầng và mỗi lá có tối thiểu một mẫu.

1. Chẩn đoán hiện tượng có khả năng xảy ra.
2. Đề xuất ba cách giảm độ phức tạp.
3. Nêu cách kiểm tra mô hình sau điều chỉnh.

### Bài tập 2 — Chọn L1, L2 hay Elastic Net

Một bộ dữ liệu có 2.000 feature, 500 mẫu. Nhiều feature tương quan theo nhóm; mục tiêu là có mô hình gọn nhưng không muốn chọn feature quá bất ổn.

1. So sánh L1, L2 và Elastic Net.
2. Đề xuất cách chuẩn hóa và chọn hyperparameter.
3. Vì sao cần xem độ ổn định feature qua các fold?

### Bài tập 3 — Early stopping

Validation loss thấp nhất ở epoch 18. Sau epoch 18, validation loss không cải thiện trong 12 epoch; patience đặt bằng 10.

1. Early stopping sẽ dừng khoảng epoch nào?
2. Nên dùng trọng số ở epoch cuối hay epoch tốt nhất?
3. Nếu validation không đại diện triển khai, điều gì có thể xảy ra?

### Bài tập 4 — Lựa chọn mô hình đơn giản

Hai mô hình có CV macro-F1 lần lượt là 0,842 ± 0,008 và 0,846 ± 0,012. Mô hình thứ hai phức tạp gấp nhiều lần.

1. Vì sao chưa đủ bằng chứng để ưu tiên mô hình thứ hai?
2. One-standard-error rule có thể hỗ trợ quyết định như thế nào?
3. Ngoài macro-F1, cần kiểm tra những tiêu chí nào?

### Bài tập 5 — Data leakage

Một nhóm chuẩn hóa toàn bộ dataset rồi mới chia train/test. Sau đó họ chạy GridSearchCV trên train và báo test score.

1. Leakage đã xảy ra ở bước nào?
2. Vì sao scaler cũng có thể làm rò rỉ thông tin?
3. Sửa pipeline như thế nào?

### Bài tập 6 — Chọn phương pháp đánh giá

Dataset gồm nhiều bản ghi theo học viên, mỗi học viên có hàng chục phiên học theo thời gian. Mục tiêu là dự đoán phiên tiếp theo của học viên hiện tại.

1. Vì sao random K-fold theo dòng có thể sai?
2. Nên chọn split nào?
3. Nếu mục tiêu chuyển sang học viên hoàn toàn mới, cần thay đổi đánh giá ra sao?

## 23. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

Chênh lệch train–validation lớn và cây sâu với lá chỉ một mẫu là dấu hiệu overfitting. Có thể giảm max_depth, tăng min_samples_leaf, tăng min_samples_split hoặc dùng cost-complexity pruning. Đánh giá bằng cùng validation/CV, xem per-class metric và test giữ riêng sau khi khóa cấu hình.

### Đáp án Bài tập 2

L1 có thể tạo sparse nhưng chọn một feature trong nhóm tương quan theo cách không ổn định. L2 shrink hệ số nhưng thường giữ nhiều feature. Elastic Net kết hợp chọn biến và shrinkage, là ứng viên hợp lý để thử. Scale feature trong Pipeline, tune cả strength và tỷ lệ L1/L2 bằng CV. Xem tần suất feature được chọn qua fold để biết độ ổn định, không diễn giải hệ số được chọn như quan hệ nhân quả.

### Đáp án Bài tập 3

Sau epoch 18, validation không cải thiện trong 10 epoch nên quá trình có thể dừng ở khoảng epoch 28, tùy quy tắc kiểm tra của framework. Cần khôi phục trọng số tốt nhất tại epoch 18. Nếu validation không đại diện, checkpoint được chọn có thể tối ưu sai nhóm hoặc giai đoạn triển khai.

### Đáp án Bài tập 4

Chênh lệch 0,004 nhỏ so với SE của hai cấu hình và có thể không ổn định. One-SE rule chọn mô hình đơn giản nhất có score không thấp hơn best score trừ một SE của mô hình tốt nhất. Cần kiểm tra per-class recall, latency, memory, độ ổn định theo seed/fold, calibration và chi phí bảo trì.

### Đáp án Bài tập 5

Scaler đã học mean/variance từ cả validation/test trước khi split. Dù không dùng nhãn, thông tin phân phối của test đã ảnh hưởng preprocessing. Đặt StandardScaler và estimator trong Pipeline rồi đưa Pipeline vào GridSearchCV để mỗi fold chỉ fit scaler trên phần train của fold.

### Đáp án Bài tập 6

Random K-fold theo dòng có thể đưa các phiên của cùng học viên và các thời điểm tương lai vào train trong khi phiên trước của họ ở validation, tạo leakage theo entity/time. Với mục tiêu dự đoán tương lai của học viên hiện tại, dùng temporal split theo thời điểm, bảo đảm feature chỉ dùng lịch sử trước cutoff. Nếu mục tiêu là học viên mới, dùng group split theo learner ID hoặc thiết kế đánh giá cold-start riêng.

## 24. Checklist lựa chọn mô hình

- [ ] Đã xác định mục tiêu, metric và ràng buộc triển khai.
- [ ] Đã có baseline đơn giản để so sánh.
- [ ] Đã chẩn đoán train/validation gap và learning curve.
- [ ] Đã thử regularization phù hợp với họ mô hình.
- [ ] Đã scale feature trong pipeline khi penalty phụ thuộc scale.
- [ ] Đã tách train, validation và test đúng mục tiêu.
- [ ] Đã dùng group/time split khi dữ liệu có phụ thuộc.
- [ ] Đã dùng CV/nested CV phù hợp quy mô và mục tiêu đánh giá.
- [ ] Đã dùng early stopping trên validation, không trên test.
- [ ] Đã khôi phục best checkpoint.
- [ ] Đã xem metric theo lớp và phân khúc.
- [ ] Đã đánh giá độ ổn định qua fold/seed.
- [ ] Đã cân nhắc one-standard-error và độ phức tạp tổng thể.
- [ ] Đã khóa cấu hình trước khi đánh giá test cuối.
- [ ] Đã ghi lại preprocessing, hyperparameter, split, seed và model version.
- [ ] Đã có kế hoạch theo dõi drift và đánh giá lại sau triển khai.

**Regularization, early stopping và lựa chọn mô hình đơn giản là ba cách kiểm soát độ phức tạp ở những thời điểm khác nhau của quy trình học máy.** Hãy dùng regularization để giới hạn mô hình, validation để chọn checkpoint và cấu hình, cross-validation để hiểu độ ổn định, rồi ưu tiên mô hình đơn giản khi khác biệt hiệu năng không đủ thuyết phục. Đánh giá cuối cùng phải giữ độc lập, phù hợp cấu trúc dữ liệu và phản ánh đúng mục tiêu triển khai.
