# So sánh baseline, mô hình tuyến tính, kNN, SVM và mô hình cây

Khi giải một bài toán học máy, việc huấn luyện một mô hình có điểm số cao chưa đủ để kết luận đó là lựa chọn tốt. Cần so sánh mô hình với baseline hợp lý, dùng cùng dữ liệu và quy trình đánh giá, kiểm soát chi phí tuning, đo độ bất định và xem xét khả năng triển khai. Một mô hình phức tạp chỉ có giá trị khi cải thiện đủ lớn so với phương án đơn giản và đáp ứng các ràng buộc thực tế.

Bài học này tập trung vào thiết kế thí nghiệm để so sánh **baseline, mô hình tuyến tính, k-nearest neighbors (kNN), support vector machine (SVM) và mô hình cây**. Các họ mô hình có giả định và hành vi khác nhau: mô hình tuyến tính học ranh giới đơn giản, kNN dựa trên lân cận, SVM tối ưu biên phân tách, còn cây học các quy tắc phân nhánh phi tuyến. Kết quả so sánh chỉ có ý nghĩa khi split, preprocessing, metric và ngân sách lựa chọn được thiết kế công bằng.

Bài thuộc chương **So sánh thực nghiệm** của module **AI_MACHINE_LEARNING**. Nội dung kết nối việc xây dựng đặc trưng, huấn luyện mô hình học máy cổ điển, phân tích sai số và đánh giá khả năng khái quát hóa.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Xác định baseline phù hợp với bài toán và giải thích vì sao baseline là mốc bắt buộc.
2. Mô tả giả định, ưu điểm và giới hạn của mô hình tuyến tính, kNN, SVM và mô hình cây.
3. Thiết kế split và cross-validation phù hợp với dữ liệu độc lập, dữ liệu theo nhóm hoặc theo thời gian.
4. Đặt preprocessing vào pipeline để tránh leakage và bảo đảm từng mô hình được xử lý đúng.
5. Chọn metric chính, metric bổ trợ và tiêu chí vận hành trước khi chạy thí nghiệm.
6. Phân bổ ngân sách tuning và random seed hợp lý giữa các họ mô hình.
7. So sánh kết quả bằng paired evaluation, khoảng tin cậy và kiểm định phù hợp.
8. Phân tích lỗi theo lớp, phân khúc, độ khó và điều kiện dữ liệu.
9. Cân nhắc chi phí huấn luyện, suy luận, bộ nhớ, khả năng giải thích và bảo trì.
10. Viết báo cáo thực nghiệm có thể tái lập và đưa ra kết luận dựa trên bằng chứng.

## 2. Vì sao phải có baseline?

Baseline là một phương án tham chiếu đơn giản để trả lời câu hỏi: mô hình học được có thực sự tốt hơn một quy tắc dễ triển khai hay không?

Nếu không có baseline, một metric trông có vẻ cao có thể gây ấn tượng sai. Ví dụ, dữ liệu phân loại có 95% mẫu thuộc lớp âm; mô hình luôn dự đoán lớp âm đạt accuracy 95% nhưng recall lớp dương bằng 0.

### 2.1. Baseline ngây thơ cho phân loại

Một số baseline thường dùng:

- **Most frequent:** luôn dự đoán lớp xuất hiện nhiều nhất.
- **Prior:** dự đoán phân phối lớp theo tần suất huấn luyện.
- **Stratified:** lấy nhãn ngẫu nhiên theo tỷ lệ lớp trong train.
- **Rule-based:** áp dụng quy tắc nghiệp vụ đơn giản đã tồn tại.
- **Constant score:** dùng một score cố định hoặc xác suất theo prior để làm mốc cho metric xếp hạng.

Baseline ngây thơ không phải ứng viên triển khai mặc định. Nó cho biết mức hiệu quả có thể đạt được mà không học quan hệ phức tạp từ feature.

### 2.2. Baseline cho hồi quy

Với bài toán dự đoán giá trị liên tục, có thể dùng:

- Dự đoán trung bình của target trong train;
- Dự đoán trung vị;
- Dự đoán giá trị gần nhất theo thời gian (persistence) nếu bài toán chuỗi thời gian;
- Quy tắc nghiệp vụ hoặc mô hình hiện tại đang vận hành.

Mean baseline tối thiểu hóa MSE trên train; median baseline tối thiểu hóa MAE. Chọn baseline phải gắn với metric và cách sử dụng kết quả.

### 2.3. Baseline nghiệp vụ

Một quy tắc hiện có có thể là baseline mạnh hơn baseline ngây thơ. Ví dụ:

- Xếp hạng khách hàng theo số lần giao dịch gần đây;
- Dự báo bằng giá trị kỳ trước;
- Phân loại theo ngưỡng đã được chuyên gia thiết lập;
- Dùng mô hình cũ đang vận hành.

Cần ghi rõ cách baseline được tạo, dữ liệu nào nó được phép dùng và liệu nó có được tối ưu trên cùng development data hay không. Không dùng thông tin tương lai để tạo baseline.

### 2.4. Baseline giúp tránh overengineering

Nếu logistic regression chỉ cải thiện rất ít so với baseline đơn giản nhưng tăng mạnh latency và chi phí bảo trì, mô hình phức tạp hơn có thể không đáng triển khai. Ngược lại, nếu baseline thất bại trên nhóm quan trọng, mô hình học được có thể tạo ra giá trị rõ ràng.

Không đặt mục tiêu “phải thắng baseline” bằng mọi giá. Nếu baseline đã đáp ứng yêu cầu, đó cũng là một kết luận có giá trị.

## 3. Các họ mô hình được so sánh

Mỗi họ mô hình có inductive bias riêng: cách nó giả định cấu trúc của quan hệ giữa feature và target. Không có họ nào tốt nhất cho mọi dữ liệu.

### 3.1. Mô hình tuyến tính

Với phân loại nhị phân, logistic regression mô hình hóa log-odds tuyến tính:

\[
\log\frac{P(Y=1\mid x)}{1-P(Y=1\mid x)}
=\beta_0+\beta_1x_1+\cdots+\beta_px_p.
\]

Với hồi quy tuyến tính:

\[
\hat y=\beta_0+\sum_{j=1}^{p}\beta_jx_j.
\]

**Ưu điểm:**

- Dễ huấn luyện, suy luận nhanh;
- Hệ số có thể hỗ trợ giải thích;
- Thường là baseline học máy mạnh;
- Regularization giúp kiểm soát overfitting;
- Phù hợp khi quan hệ gần tuyến tính hoặc feature đã được biến đổi tốt.

**Giới hạn:**

- Ranh giới quyết định cơ bản là tuyến tính theo feature đã đưa vào;
- Tương tác và phi tuyến cần feature engineering;
- Nhạy với scale nếu regularization áp dụng đồng đều theo hệ số;
- Multicollinearity có thể làm hệ số khó diễn giải;
- Quan hệ phức tạp có thể cần mô hình khác.

Ridge, Lasso và Elastic Net là các lựa chọn regularization thường gặp cho hồi quy; logistic regression cũng có thể dùng L1/L2 penalty tùy solver và phiên bản thư viện.

### 3.2. k-nearest neighbors (kNN)

kNN dự đoán dựa trên các điểm huấn luyện gần nhất theo một metric khoảng cách. Trong phân loại, nhãn có thể được chọn bằng bỏ phiếu đa số hoặc bỏ phiếu có trọng số.

Với tập láng giềng \(N_k(x)\), dự đoán đơn giản là:

\[
\hat y(x)=
\operatorname{mode}\{y_i:i\in N_k(x)\}.
\]

**Ưu điểm:**

- Dễ hiểu, ít giả định về dạng hàm;
- Có thể biểu diễn ranh giới phi tuyến;
- Là phương pháp tham chiếu hữu ích cho dữ liệu có cấu trúc lân cận rõ;
- Ít bước tối ưu tham số trong giai đoạn fit.

**Giới hạn:**

- Cần scaling khi feature có thang đo khác nhau;
- Suy luận có thể chậm khi tập train lớn;
- Tốn bộ nhớ để lưu dữ liệu;
- Nhạy với nhiễu, feature không liên quan và lựa chọn metric;
- Hiệu quả giảm trong không gian nhiều chiều do khoảng cách kém phân biệt.

Tham số quan trọng gồm số láng giềng \(k\), cách tính khoảng cách, trọng số láng giềng và cách xử lý tie.

### 3.3. Support vector machine (SVM)

SVM tìm siêu phẳng phân tách với biên (margin) lớn. Với dữ liệu không phân tách tuyến tính, kernel có thể biểu diễn quan hệ phi tuyến trong không gian đặc trưng tương ứng.

**Ưu điểm:**

- Có cơ sở tối ưu hóa rõ;
- Linear SVM phù hợp với dữ liệu nhiều chiều;
- Kernel SVM có thể tạo ranh giới phi tuyến;
- Regularization thông qua \(C\) điều chỉnh trade-off giữa margin và lỗi huấn luyện.

**Giới hạn:**

- Nhạy với scale feature;
- Kernel RBF cần tuning \(C\) và \(\gamma\);
- Huấn luyện có thể tốn kém với dữ liệu lớn;
- Khó giải thích hơn mô hình tuyến tính hoặc cây nhỏ;
- Xác suất dự đoán không có sẵn mặc định trong mọi cấu hình; nếu cần xác suất phải dùng calibration phù hợp.

Trong SVM, \(C\) lớn phạt lỗi phân loại mạnh hơn và có thể tạo biên phức tạp hơn; \(C\) nhỏ regularize mạnh hơn. Với RBF, \(\gamma\) điều khiển phạm vi ảnh hưởng của từng điểm: giá trị lớn tạo ảnh hưởng cục bộ hơn.

### 3.4. Cây quyết định

Decision tree chia không gian feature thành các vùng bằng các điều kiện như \(x_j\leq t\). Mỗi lá đưa ra dự đoán.

**Ưu điểm:**

- Học quan hệ phi tuyến và tương tác feature;
- Không yêu cầu scaling trong đa số trường hợp;
- Quy tắc có thể trực quan nếu cây nông;
- Có thể xử lý feature số và categorical sau encoding phù hợp.

**Giới hạn:**

- Cây sâu dễ overfit;
- Thay đổi nhỏ trong dữ liệu có thể làm cấu trúc cây thay đổi;
- Một cây đơn lẻ thường có variance cao;
- Cây lớn khó giải thích dù có thể vẽ được.

Tham số thường cần kiểm tra gồm `max_depth`, `min_samples_split`, `min_samples_leaf`, `max_features` và pruning như `ccp_alpha`.

### 3.5. Ensemble dựa trên cây

Random Forest huấn luyện nhiều cây trên bootstrap samples và tập feature con, sau đó tổng hợp dự đoán. Gradient boosting xây dựng tuần tự các cây để giảm lỗi của mô hình trước.

**Ưu điểm:**

- Học phi tuyến và tương tác mà ít feature engineering hơn;
- Random Forest thường giảm variance so với một cây đơn;
- Boosting có thể đạt hiệu quả mạnh trên dữ liệu bảng;
- Không cần scaling feature trong nhiều triển khai cây.

**Giới hạn:**

- Nhiều tham số và lựa chọn cần tuning;
- Mô hình ensemble khó giải thích trực tiếp hơn một cây nhỏ;
- Bộ nhớ, thời gian huấn luyện và latency có thể tăng;
- Có thể kém hiệu quả với dữ liệu rất sparse hoặc extrapolation ngoài miền train.

Trong bài này, “mô hình cây” bao gồm cả cây quyết định đơn và ensemble cây để thấy khác biệt giữa một cây dễ diễn giải và hệ thống nhiều cây.

## 4. Bảng so sánh nhanh

| Họ mô hình | Giả định/đặc tính | Scaling | Điểm mạnh | Rủi ro cần kiểm tra |
|---|---|---|---|---|
| Baseline | Quy tắc đơn giản hoặc prior | Không | Mốc tham chiếu rõ | Có thể quá yếu nếu baseline không phù hợp |
| Tuyến tính | Quan hệ tuyến tính theo feature | Thường cần/khuyến nghị | Nhanh, dễ giải thích | Underfit nếu quan hệ phi tuyến |
| kNN | Điểm gần nhau có target tương tự | Rất quan trọng | Linh hoạt, trực quan | Curse of dimensionality, inference chậm |
| Linear SVM | Biên phân tách tuyến tính | Thường cần | Hiệu quả trong không gian nhiều chiều | Cần tuning C, khó diễn giải hơn logistic |
| Kernel SVM | Biên phi tuyến qua kernel | Rất quan trọng | Biểu diễn quan hệ phi tuyến | Tốn thời gian, tuning C/gamma |
| Decision Tree | Quy tắc phân nhánh | Thường không cần | Giải thích bằng rule, học tương tác | Overfit, variance cao |
| Random Forest/Boosting | Kết hợp nhiều cây | Thường không cần | Mạnh trên dữ liệu bảng | Chi phí, phức tạp, cần kiểm soát overfit |

Bảng này là định hướng ban đầu, không thay thế đánh giá trên dữ liệu cụ thể. “Không cần scaling” cũng không có nghĩa preprocessing khác là không cần; missing values, categorical encoding và data leakage vẫn phải xử lý.

## 5. Nguyên tắc so sánh công bằng

Một thí nghiệm chỉ có giá trị khi khác biệt kết quả chủ yếu đến từ mô hình hoặc chiến lược đang so sánh, không phải do một mô hình được hưởng dữ liệu hoặc ngân sách thuận lợi hơn.

### 5.1. Cùng dữ liệu và cùng định nghĩa target

Mọi mô hình phải dùng cùng:

- Snapshot dữ liệu;
- Định nghĩa nhãn và prediction horizon;
- Feature set hoặc quy tắc feature engineering đã công bố;
- Quy tắc loại bỏ mẫu;
- Đơn vị quan sát;
- Train/validation/test split.

Nếu một mô hình dùng feature riêng, cần ghi rõ đó là một phần của phương pháp và đánh giá xem cải thiện đến từ feature hay thuật toán.

### 5.2. Cùng split hoặc cùng folds

So sánh mô hình trên cùng các folds giúp tạo kết quả ghép cặp. Nếu mỗi mô hình dùng một split ngẫu nhiên khác, khác biệt metric có thể đến từ độ khó của mẫu được chọn thay vì mô hình.

Với dữ liệu độc lập, có thể dùng StratifiedKFold cho phân loại. Với nhiều dòng của cùng thực thể, dùng group split. Với dự báo tương lai, dùng time-based split và không trộn thông tin tương lai vào train.

### 5.3. Cùng ngân sách lựa chọn

Mô hình được thử 200 cấu hình có lợi thế tìm kiếm so với mô hình chỉ thử 3 cấu hình. Nên đặt ngân sách tuning tương đương về số lần fit hoặc tài nguyên tính toán, hoặc giải thích rõ vì sao ngân sách khác nhau.

Không nhất thiết mọi họ mô hình phải có cùng số tham số. Điều quan trọng là ghi số cấu hình, số fold, thời gian và tiêu chí lựa chọn để người đọc hiểu mức độ tìm kiếm đã thực hiện.

### 5.4. Cùng metric chính và quy tắc chọn

Xác định trước metric chính, metric guardrail và cách tổng hợp folds. Không chọn metric sau khi xem kết quả chỉ vì nó làm mô hình mong muốn trông tốt hơn.

Nếu metric chính là PR-AUC, vẫn nên báo precision/recall tại threshold triển khai và workload. Nếu metric chính là MAE, vẫn có thể báo RMSE và sai số theo phân khúc.

### 5.5. Cùng quy trình tránh leakage

Mọi bước học tham số từ dữ liệu như imputation, scaling, encoding, feature selection, resampling và calibration phải fit bên trong training fold tương ứng. Dùng Pipeline hoặc ColumnTransformer để đảm bảo mỗi fold chỉ học preprocessing từ phần train của fold.


## 6. Chia dữ liệu và cross-validation

Thiết kế split quyết định liệu kết quả đánh giá có mô phỏng đúng dữ liệu tương lai hay không. Chọn sai split có thể làm mọi mô hình cùng đạt điểm cao giả tạo.

### 6.1. Train, validation và test

Một quy trình thông dụng gồm:

- **Train:** fit tham số mô hình và preprocessing;
- **Validation:** chọn hyperparameter, threshold hoặc cấu hình;
- **Test:** đánh giá cuối cùng sau khi quy trình đã khóa.

Có thể dùng cross-validation trên development data thay cho một validation split đơn lẻ. Test lockbox cần được giữ riêng khỏi mọi quyết định lựa chọn.

### 6.2. Stratified split cho phân loại

Nếu các mẫu độc lập và cần giữ tỷ lệ lớp, StratifiedKFold phân tầng giúp mỗi fold có tỷ lệ nhãn gần với toàn bộ dữ liệu.

Điều này đặc biệt hữu ích khi lớp hiếm. Tuy nhiên, stratification không xử lý sự phụ thuộc giữa các mẫu. Nếu một khách hàng có nhiều giao dịch, stratify theo dòng vẫn có thể đặt giao dịch của cùng khách hàng ở cả train và validation.

### 6.3. Group split

Nếu dữ liệu có nhiều mẫu thuộc cùng một cá nhân, khách hàng, bệnh nhân, thiết bị hoặc tài liệu, cần cân nhắc GroupKFold hoặc StratifiedGroupKFold (nếu phiên bản thư viện hỗ trợ).

Mục tiêu là bảo đảm group không xuất hiện đồng thời trong train và validation khi bài toán triển khai cần tổng quát hóa sang group mới.

Nếu triển khai trên các group đã từng xuất hiện, thiết kế đánh giá có thể khác. Cần mô tả rõ target deployment: dự đoán mẫu mới của khách cũ hay dự đoán khách hoàn toàn mới.

### 6.4. Time-based split

Với dự báo tương lai, train phải nằm trước validation/test theo thời gian. Random split có thể để thông tin tương lai đi vào train và làm kết quả không thực tế.

Cần xác định prediction time, feature availability time, label window và khoảng cách giữa các tập. Với nhãn có độ trễ hoặc cửa sổ quan sát chồng lấn, có thể cần gap/purging giữa các fold.

### 6.5. Nested cross-validation

Khi cần ước lượng hiệu quả của cả quy trình lựa chọn hyperparameter, nested CV có hai vòng:

- Inner CV chọn cấu hình trên outer training fold;
- Outer CV đánh giá cấu hình đã chọn trên outer validation fold.

Nested CV giảm thiên lệch do dùng cùng CV score để chọn cấu hình và báo cáo hiệu quả. Nó không sửa được leakage xảy ra trước split, nhãn sai hoặc chiến lược chia dữ liệu không phù hợp.

### 6.6. Cùng folds cho mọi mô hình

Khi so sánh nhiều họ mô hình, hãy dùng cùng outer folds hoặc cùng train/validation/test. Khi đó, mỗi mô hình được đánh giá trên cùng các trường hợp và chênh lệch score có cấu trúc ghép cặp.

Lưu sample IDs hoặc fold assignment để có thể tái lập so sánh. Không thay split cho riêng mô hình có kết quả kém.

## 7. Preprocessing phù hợp với từng họ mô hình

Không phải mọi mô hình cần cùng phép biến đổi dữ liệu. Công bằng trong so sánh có nghĩa là mỗi mô hình nhận dữ liệu được chuẩn bị đúng, trong cùng giới hạn thông tin và cùng quy tắc đánh giá.

### 7.1. Missing values

Nhiều estimator của scikit-learn yêu cầu dữ liệu không có missing values. Có thể dùng:

- SimpleImputer với median cho số;
- SimpleImputer với most frequent cho categorical;
- Missing indicator nếu việc thiếu dữ liệu mang thông tin;
- Mô hình có hỗ trợ missing values nếu phù hợp và được xác minh theo phiên bản.

Imputer phải được fit trên training fold. Không tính median/mode trên toàn bộ dữ liệu trước CV.

### 7.2. Categorical encoding

Các mô hình tuyến tính, kNN và SVM thường cần biểu diễn số. One-hot encoding thường phù hợp với categorical nominal; ordinal encoding chỉ nên dùng khi thứ tự có ý nghĩa hoặc estimator xử lý category theo cách tương ứng.

Với cây scikit-learn truyền thống, categorical cũng cần được mã hóa số; không nên giả định cây tự hiểu mã category là danh mục. Một số thư viện boosting khác có cơ chế categorical riêng, nhưng phải ghi rõ.

### 7.3. Scaling

- Logistic regression và SVM thường cần scaling, đặc biệt khi dùng regularization hoặc kernel khoảng cách.
- kNN rất nhạy với scale vì khoảng cách trực tiếp phụ thuộc độ lớn feature.
- Cây quyết định và ensemble cây dựa trên ngưỡng phân chia nên thường không cần standardization.
- Baseline đơn giản có thể không cần scaling, nhưng vẫn cần preprocessing phù hợp với loại dữ liệu.

Dùng StandardScaler hoặc RobustScaler bên trong pipeline. Không fit scaler trên toàn bộ dữ liệu.

### 7.4. Feature selection và dimensionality reduction

Feature selection, PCA và các phép biến đổi học từ dữ liệu phải nằm trong pipeline để được fit lại ở từng training fold. Nếu chọn feature một lần trên toàn bộ dataset rồi CV, validation đã ảnh hưởng lựa chọn.

Nếu chỉ muốn so sánh thuật toán, nên giữ feature set cố định. Nếu muốn so sánh toàn bộ pipeline, cần ghi rõ feature selection là một phần của từng ứng viên.

### 7.5. Resampling và class weighting

Với dữ liệu mất cân bằng, có thể thử class weighting hoặc resampling. Resampling chỉ chạy trên training fold; không resample validation/test nếu mục tiêu là đánh giá trên prevalence triển khai.

Không nên cho một mô hình dùng class weight, mô hình khác dùng SMOTE, rồi kết luận khác biệt chỉ do thuật toán. Cần xem đó là so sánh các pipeline và mô tả rõ cấu hình.

### 7.6. Pipeline là ranh giới chống leakage

Pipeline gom preprocessing và estimator thành một đối tượng có thể fit độc lập trong mỗi fold. Với dữ liệu hỗn hợp, ColumnTransformer có thể áp dụng imputer/scaler cho cột số và imputer/encoder cho cột categorical.

Một pipeline tốt giúp giảm lỗi vận hành, tái lập preprocessing và bảo đảm test chỉ được transform bằng tham số học từ train.

## 8. Chọn metric theo loại bài toán

Không có một metric duy nhất đủ để đánh giá mọi mô hình. Metric chính cần phản ánh mục tiêu và chi phí sai lầm.

### 8.1. Phân loại cân bằng

Có thể xem:

- Accuracy: tỷ lệ dự đoán đúng tổng thể;
- Balanced accuracy: trung bình recall theo lớp;
- Precision, recall và F1;
- ROC-AUC;
- Log loss hoặc Brier score nếu cần đánh giá xác suất.

Accuracy dễ hiểu nhưng có thể che giấu lỗi ở lớp ít mẫu.

### 8.2. Phân loại mất cân bằng

Nên cân nhắc:

- Average Precision (AP) hoặc PR-AUC;
- Recall tại precision tối thiểu;
- Precision tại recall tối thiểu;
- F1/F-beta tại threshold đã chọn;
- Confusion matrix và số FP/FN;
- Workload và chi phí nghiệp vụ.

AP tập trung vào thứ tự xếp hạng trên nhiều threshold; nó không thay thế đánh giá tại operating point. Khi prevalence khác nhau, AP và precision có thể thay đổi.

### 8.3. ROC-AUC và PR-AUC

ROC-AUC đo khả năng xếp hạng positive cao hơn negative trên nhiều threshold. PR-AUC/AP tập trung vào precision và recall của lớp dương.

Với positive hiếm, ROC-AUC có thể trông cao dù precision ở các threshold thực tế thấp. Vì vậy, cần xem PR curve và số cảnh báo nếu mục tiêu là tìm lớp hiếm.

### 8.4. Hồi quy

Các metric thường dùng:

\[
MAE=\frac{1}{N}\sum_{i=1}^{N}|y_i-\hat y_i|,
\]

\[
RMSE=\sqrt{\frac{1}{N}\sum_{i=1}^{N}(y_i-\hat y_i)^2},
\]

\[
R^2=1-\frac{\sum_i(y_i-\hat y_i)^2}
{\sum_i(y_i-\bar y)^2}.
\]

MAE dễ diễn giải theo đơn vị target và ít nhạy với outlier hơn RMSE. RMSE phạt lỗi lớn mạnh hơn. \(R^2\) có thể âm trên test nếu mô hình kém hơn baseline dự đoán trung bình test; trong đánh giá thực, baseline mean phải được fit từ train.

### 8.5. Metric theo nhóm và slice

Báo metric theo lớp, nhóm khách hàng, thời gian, nguồn dữ liệu hoặc mức độ khó khi các slice có ý nghĩa nghiệp vụ. Metric tổng thể có thể che giấu một mô hình chỉ tốt trên nhóm đông.

Luôn báo support cho từng slice. Nếu một nhóm có ít mẫu, chênh lệch metric có thể có độ bất định lớn.

### 8.6. Chọn metric chính trước thí nghiệm

Ghi trước:

- Metric chính dùng để chọn mô hình;
- Metric guardrail;
- Threshold hoặc quy tắc chọn operating point;
- Cách tổng hợp các folds;
- Cách xử lý missing class hoặc metric không xác định.

Không đổi metric chính sau khi xem kết quả mà không ghi nhận đây là phân tích khám phá.

## 9. Thiết kế tuning có ngân sách

Hyperparameter tuning là một phần của thực nghiệm. Một mô hình có nhiều cấu hình được thử có cơ hội tìm được điểm tốt hơn, nhưng cũng có nguy cơ overfit validation/CV score.

### 9.1. Không gian tham số tiêu biểu

| Họ mô hình | Tham số thường thử | Tác động chính |
|---|---|---|
| Logistic regression | C, penalty, class_weight | Regularization và trọng số lớp |
| kNN | n_neighbors, weights, p | Độ mịn, trọng số và metric khoảng cách |
| SVM | C, kernel, gamma | Độ rộng margin và độ phức tạp ranh giới |
| Decision tree | max_depth, min_samples_leaf, ccp_alpha | Độ sâu, kích thước lá và pruning |
| Random Forest | n_estimators, max_depth, max_features, min_samples_leaf | Số cây, độ đa dạng và độ phức tạp |

### 9.2. Grid search và randomized search

GridSearchCV thử toàn bộ tổ hợp trong lưới. Nó phù hợp khi không gian nhỏ và rời rạc.

RandomizedSearchCV lấy mẫu một số cấu hình từ phân phối hoặc danh sách. Nó hữu ích khi không gian lớn hoặc có tham số liên tục.

Có thể dùng successive halving hoặc Bayesian optimization nếu hạ tầng và quy trình hỗ trợ, nhưng phải ghi rõ ngân sách và cách dừng.

### 9.3. Ngân sách công bằng

Khi so sánh các họ mô hình, nên kiểm soát:

- Số lần fit;
- Số folds;
- Thời gian CPU/GPU;
- Số seed;
- Điều kiện phần cứng;
- Tiêu chí dừng.

Cùng số lần fit không có nghĩa cùng thời gian tính toán; cần báo cả số cấu hình và wall-clock time. Một SVM RBF có thể tốn nhiều hơn logistic regression dù số cấu hình bằng nhau.

### 9.4. Tuning theo metric chính

Nếu metric chính là AP, search phải dùng `scoring="average_precision"`. Không tối ưu accuracy rồi kết luận dựa trên AP nếu mục tiêu thực sự là lớp hiếm.

Với nhiều metric, có thể dùng scoring đa mục tiêu và một quy tắc refit rõ ràng, chẳng hạn tối đa AP trong khi balanced accuracy không thấp hơn một ngưỡng định trước.

### 9.5. Tránh selection bias

Khi thử nhiều cấu hình và chọn điểm cao nhất, score được chọn có thể lạc quan. Nested CV hoặc test lockbox độc lập giúp đánh giá quy trình lựa chọn.

Không chọn seed, checkpoint hoặc cấu hình theo test score. Test chỉ đánh giá model/pipeline đã khóa.


## 10. So sánh kết quả và độ bất định

Một chênh lệch metric trên một test set hữu hạn chưa đủ để khẳng định một mô hình tốt hơn trong mọi tình huống. Cần xem độ lớn chênh lệch, độ bất định và cách các dự đoán được ghép cặp.

### 10.1. Báo cáo chênh lệch thay vì chỉ xếp hạng

Giả sử metric của mô hình A là \(M_A\), mô hình B là \(M_B\). Chênh lệch:

\[
\Delta=M_A-M_B.
\]

Nếu \(\Delta>0\) với metric càng cao càng tốt, A có điểm quan sát cao hơn B. Nhưng cần báo thêm khoảng tin cậy hoặc khoảng bất định cho \(\Delta\), support và metric gốc của cả hai mô hình.

Chênh lệch rất nhỏ có thể không đáng kể về mặt nghiệp vụ ngay cả khi có ý nghĩa thống kê. Ngược lại, chênh lệch lớn trên nhóm nhỏ có thể rất bất định.

### 10.2. Paired bootstrap

Nếu hai mô hình dự đoán trên cùng các mẫu test, có thể bootstrap theo sample IDs: mỗi lần lấy mẫu lại cùng chỉ số cho cả A và B, tính metric difference, sau đó dùng phân phối bootstrap để tạo khoảng bất định.

Điều này giữ cấu trúc ghép cặp. Nếu nhiều dòng thuộc cùng khách hàng hoặc bệnh nhân, cần bootstrap theo entity thay vì từng dòng.

### 10.3. McNemar test

Với hai bộ phân loại nhị phân dự đoán trên cùng mẫu, McNemar test tập trung vào các mẫu mà hai mô hình bất đồng về đúng/sai:

- \(b\): A đúng, B sai;
- \(c\): A sai, B đúng.

Kiểm định đánh giá liệu hai loại bất đồng có cân bằng hay không. Nó hữu ích khi so sánh error rate của hai classifier trên cùng mẫu, nhưng không thay thế phân tích precision, recall, calibration hoặc chi phí lỗi.

Khi số cặp bất đồng nhỏ, cân nhắc phiên bản exact thay cho xấp xỉ chi-square. Cần xác định trước kiểm định và mức ý nghĩa.

### 10.4. Không dùng t-test ngây thơ trên K folds

Các điểm từ K-fold CV không độc lập hoàn toàn vì các training folds chồng lấn. Xem K score như K quan sát độc lập rồi áp dụng paired t-test thông thường có thể đánh giá thấp độ bất định.

Có thể dùng thiết kế repeated CV với phương pháp kiểm định điều chỉnh phù hợp, nested CV hoặc một test holdout độc lập. Cần nêu rõ giả định và giới hạn của phương pháp đã chọn.

### 10.5. Multiple comparisons

Nếu thử nhiều họ mô hình, hàng trăm hyperparameter, nhiều metric và nhiều slice rồi chỉ báo kết quả tốt nhất, nguy cơ false discovery tăng.

Nên:

- Định trước metric chính;
- Ghi số cấu hình và phép so sánh;
- Dùng nested CV khi phù hợp;
- Xem metric phụ là phân tích bổ trợ;
- Điều chỉnh multiple comparisons khi thực hiện nhiều kiểm định suy luận;
- Xác nhận lựa chọn cuối trên dữ liệu độc lập.

Không chọn metric sau khi xem kết quả chỉ vì nó làm mô hình mong muốn có vẻ thắng.

### 10.6. Ý nghĩa thống kê và ý nghĩa thực tế

Một chênh lệch rất nhỏ có thể đạt p-value thấp khi test rất lớn nhưng không làm thay đổi quyết định. Cần xác định trước mức cải thiện tối thiểu có ý nghĩa thực tế, ví dụ giảm một lượng lỗi đủ để giảm chi phí hoặc đáp ứng SLA.

Báo cáo nên trả lời: mức cải thiện là bao nhiêu, khoảng bất định ra sao, có đạt guardrail không và cải thiện đó có đáng với chi phí tăng thêm không?

## 11. Hiệu năng tính toán và khả năng triển khai

Metric dự đoán chỉ là một phần của lựa chọn mô hình. Một mô hình tốt trong notebook có thể không phù hợp với hệ thống thật.

### 11.1. Thời gian huấn luyện

Đo wall-clock time trong cùng điều kiện phần cứng và phần mềm. Ghi số CPU/GPU, số luồng, bộ nhớ, phiên bản thư viện và số lần fit.

Không so sánh thời gian từ hai môi trường khác nhau mà không nêu khác biệt. Random Forest với nhiều cây và SVM RBF có thể tốn thời gian đáng kể khi số mẫu tăng.

### 11.2. Latency suy luận

Đo latency trên batch và từng mẫu nếu hệ thống cần đáp ứng request trực tuyến. Báo median và P90/P95, không chỉ trung bình.

- kNN thường phải tìm láng giềng khi dự đoán;
- Kernel SVM phụ thuộc số support vectors;
- Logistic regression thường có suy luận nhanh;
- Decision tree có thể đi qua một chuỗi nhánh ngắn;
- Ensemble cây phải tổng hợp nhiều cây.

Đây là xu hướng kiến trúc; kết quả thực tế phụ thuộc dữ liệu, triển khai, phần cứng và tối ưu hóa.

### 11.3. Bộ nhớ và kích thước artifact

kNN thường lưu nhiều hoặc gần như toàn bộ dữ liệu train. SVM kernel lưu support vectors. Random Forest lưu cấu trúc nhiều cây. Logistic regression thường có artifact nhỏ hơn.

Đo kích thước artifact, RAM khi load và bộ nhớ đỉnh khi suy luận nếu đây là ràng buộc triển khai.

### 11.4. Khả năng giải thích và bảo trì

Cân nhắc:

- Có thể giải thích dự đoán cho từng trường hợp không?
- Có thể kiểm tra quy tắc hoặc hệ số không?
- Khi feature thay đổi, cần cập nhật pipeline ra sao?
- Mô hình có ổn định giữa các lần huấn luyện không?
- Đội vận hành có đủ kỹ năng giám sát không?

Một cây nông có thể dễ giải thích hơn ensemble lớn; logistic regression có hệ số trực tiếp nhưng cần hiểu scale và encoding. Không nên đồng nhất “có feature importance” với “giải thích nhân quả”.

### 11.5. Pareto frontier

Có thể xem lựa chọn mô hình như một bài toán đa mục tiêu giữa chất lượng dự đoán, latency, bộ nhớ, chi phí và khả năng giải thích.

Một mô hình bị trội (dominated) nếu có mô hình khác tốt ít nhất bằng ở mọi tiêu chí và tốt hơn rõ ở ít nhất một tiêu chí. Các mô hình không bị trội tạo thành Pareto frontier. Quyết định cuối phụ thuộc ưu tiên của hệ thống, không chỉ một metric.

## 12. Phân tích lỗi sau khi so sánh

Metric tổng thể cho biết mô hình nào có điểm tốt hơn, nhưng không giải thích vì sao. Error analysis giúp hiểu mô hình thất bại ở đâu và có thể cải thiện bằng cách nào.

### 12.1. Confusion matrix và loại lỗi

Với phân loại, so sánh TP, FP, FN, TN và các ví dụ sai. Hai mô hình có cùng F1 vẫn có thể có kiểu lỗi khác nhau.

Nếu false negative gây hậu quả lớn hơn false positive, cần xem recall và FN ở threshold phù hợp thay vì chỉ xếp hạng theo accuracy.

### 12.2. Phân tích theo slice

Tạo các nhóm có ý nghĩa như:

- Khoảng tuổi hoặc mức giá;
- Nguồn dữ liệu;
- Khu vực;
- Mức độ thiếu dữ liệu;
- Nhóm phổ biến và hiếm;
- Các khoảng thời gian;
- Nhóm có độ khó hoặc nhiễu cao.

Báo support cùng metric từng slice. Tránh tạo quá nhiều slice sau khi xem kết quả rồi chỉ chọn những slice thuận lợi.

### 12.3. Phân tích lỗi chung và lỗi riêng

Có thể chia test errors thành:

- Cả A và B cùng sai;
- Chỉ A sai;
- Chỉ B sai;
- Cả hai cùng đúng.

Những mẫu chỉ một mô hình sai cho biết mô hình nào có lợi thế trong vùng dữ liệu cụ thể. Có thể kiểm tra feature, nhãn, outlier và điều kiện thu thập của các mẫu đó.

### 12.4. Phân tích residual cho hồi quy

Với hồi quy, residual:

\[
e_i=y_i-\hat y_i.
\]

Kiểm tra residual theo predicted value, feature, thời gian và phân khúc. Nếu sai số tăng ở vùng target lớn, MAE trung bình có thể che giấu vấn đề. RMSE nhạy với lỗi lớn, còn MAE cho biết độ lệch tuyệt đối điển hình.

### 12.5. Kiểm tra calibration và threshold

Nếu mô hình dùng xác suất, kiểm tra reliability diagram, Brier score hoặc log loss. Một mô hình có AP tốt chưa chắc có xác suất calibration tốt.

Threshold phải được chọn trên validation theo chi phí hoặc ràng buộc. Không điều chỉnh threshold trên test rồi báo kết quả đó như đánh giá độc lập.

### 12.6. Nhãn sai và giới hạn dữ liệu

Một mẫu dự đoán sai có thể do mô hình, feature thiếu, label noise hoặc định nghĩa target mơ hồ. Không tự động sửa nhãn dựa trên dự đoán mô hình; cần quy trình xác minh độc lập.

Nếu nhiều mô hình cùng sai trên một nhóm, có thể vấn đề nằm ở dữ liệu hoặc cách định nghĩa bài toán hơn là họ thuật toán.

## 13. Quy trình thực nghiệm đề xuất

Một quy trình so sánh có thể được tổ chức theo các bước:

1. **Xác định mục tiêu:** phân loại hay hồi quy, đối tượng sử dụng và hậu quả của sai lầm.
2. **Chốt baseline:** baseline ngây thơ và baseline nghiệp vụ nếu có.
3. **Chốt dữ liệu:** snapshot, target, prediction time, đơn vị mẫu và feature set.
4. **Thiết kế split:** stratified, group hoặc time-based theo kịch bản triển khai.
5. **Chọn metric:** metric chính, guardrail, slice và operating point.
6. **Xây dựng pipeline:** preprocessing đúng với từng họ mô hình và chống leakage.
7. **Đặt ngân sách tuning:** số cấu hình, folds, seed và tài nguyên.
8. **Chạy cross-validation:** dùng cùng folds cho các mô hình có thể so sánh.
9. **Chọn ứng viên:** dựa trên metric chính và guardrail trong development.
10. **Phân tích độ ổn định:** seed, fold, khoảng tin cậy và lỗi theo slice.
11. **Đo chi phí triển khai:** latency, bộ nhớ, thời gian huấn luyện và bảo trì.
12. **Khóa mô hình:** preprocessing, hyperparameter, threshold và artifact.
13. **Đánh giá test:** chỉ mở test sau khi mọi quyết định đã được khóa.
14. **Báo cáo:** metric, chênh lệch, độ bất định, chi phí và giới hạn.
15. **Theo dõi sau triển khai:** drift, hiệu năng và nhu cầu retraining.


## 14. Ví dụ Python: so sánh các họ mô hình phân loại

Ví dụ sau dùng dữ liệu tổng hợp mất cân bằng để minh họa quy trình. Test được tách trước; các hyperparameter được chọn bằng cross-validation trên phần fit; threshold được chọn trên validation; test chỉ đánh giá mô hình và threshold đã khóa.

```python
import numpy as np

from sklearn.datasets import make_classification
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import (
    RandomizedSearchCV,
    StratifiedKFold,
    cross_val_score,
    train_test_split,
)
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

X, y = make_classification(
    n_samples=5000,
    n_features=20,
    n_informative=8,
    n_redundant=4,
    weights=[0.90, 0.10],
    class_sep=0.9,
    random_state=42,
)

# Tách test lockbox trước mọi bước fit hoặc lựa chọn.
X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=11,
)

# Tách validation để chọn threshold sau khi chọn hyperparameter.
X_fit, X_valid, y_fit, y_valid = train_test_split(
    X_dev,
    y_dev,
    test_size=0.20,
    stratify=y_dev,
    random_state=17,
)

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=23,
)

baseline = DummyClassifier(strategy="prior")
baseline_cv_ap = cross_val_score(
    baseline,
    X_fit,
    y_fit,
    cv=cv,
    scoring="average_precision",
    n_jobs=-1,
).mean()

candidates = {
    "Logistic regression": (
        Pipeline([
            ("scale", StandardScaler()),
            ("model", LogisticRegression(max_iter=3000)),
        ]),
        {
            "model__C": [0.01, 0.1, 1.0, 10.0],
            "model__class_weight": [None, "balanced"],
        },
    ),
    "kNN": (
        Pipeline([
            ("scale", StandardScaler()),
            ("model", KNeighborsClassifier()),
        ]),
        {
            "model__n_neighbors": [5, 11, 21, 31],
            "model__weights": ["uniform", "distance"],
            "model__p": [1, 2],
        },
    ),
    "SVM": (
        Pipeline([
            ("scale", StandardScaler()),
            ("model", SVC()),
        ]),
        [
            {
                "model__kernel": ["linear"],
                "model__C": [0.1, 1.0, 10.0],
            },
            {
                "model__kernel": ["rbf"],
                "model__C": [0.1, 1.0, 10.0],
                "model__gamma": ["scale", 0.01, 0.1],
            },
        ],
    ),
    "Decision tree": (
        Pipeline([
            ("model", DecisionTreeClassifier(random_state=42)),
        ]),
        {
            "model__max_depth": [None, 3, 6, 10],
            "model__min_samples_leaf": [1, 5, 15],
            "model__class_weight": [None, "balanced"],
        },
    ),
    "Random forest": (
        Pipeline([
            ("model", RandomForestClassifier(
                n_estimators=150,
                random_state=42,
                n_jobs=1,
            )),
        ]),
        {
            "model__max_depth": [None, 10, 20],
            "model__min_samples_leaf": [1, 3, 8],
            "model__max_features": ["sqrt", 0.8],
            "model__class_weight": [None, "balanced_subsample"],
        },
    ),
}

search_results = {}

for name, (pipeline, parameter_space) in candidates.items():
    search = RandomizedSearchCV(
        estimator=pipeline,
        param_distributions=parameter_space,
        n_iter=8,
        scoring="average_precision",
        cv=cv,
        refit=True,
        random_state=42,
        n_jobs=-1,
    )
    search.fit(X_fit, y_fit)

    search_results[name] = {
        "cv_ap": float(search.best_score_),
        "best_params": search.best_params_,
        "estimator": search.best_estimator_,
    }

print("Dummy baseline CV AP:", baseline_cv_ap)
for name, result in search_results.items():
    print(name, result["cv_ap"], result["best_params"])

# Chọn họ mô hình theo CV AP, không xem test.
selected_name = max(
    search_results,
    key=lambda name: search_results[name]["cv_ap"],
)
selected_model = search_results[selected_name]["estimator"]
print("Selected model:", selected_name)


def get_continuous_score(estimator, X_part):
    if hasattr(estimator, "decision_function"):
        return estimator.decision_function(X_part)
    return estimator.predict_proba(X_part)[:, 1]


# Chọn threshold theo F1 trên validation.
valid_scores = get_continuous_score(selected_model, X_valid)
precision, recall, thresholds = precision_recall_curve(
    y_valid,
    valid_scores,
)

f1_values = (
    2 * precision[:-1] * recall[:-1]
    / (precision[:-1] + recall[:-1] + 1e-12)
)
best_index = int(np.argmax(f1_values))
selected_threshold = float(thresholds[best_index])

# Đánh giá mô hình đã chọn đúng một lần trên test.
test_scores = get_continuous_score(selected_model, X_test)
test_predictions = (test_scores >= selected_threshold).astype(int)

print("Selected threshold:", selected_threshold)
print("Test AP:", average_precision_score(y_test, test_scores))
print("Test ROC-AUC:", roc_auc_score(y_test, test_scores))
print(
    "Test balanced accuracy:",
    balanced_accuracy_score(y_test, test_predictions),
)
print("Test precision:", precision_score(
    y_test, test_predictions, zero_division=0
))
print("Test recall:", recall_score(
    y_test, test_predictions, zero_division=0
))
print("Test F1:", f1_score(
    y_test, test_predictions, zero_division=0
))
print("Test confusion matrix:")
print(confusion_matrix(y_test, test_predictions))

# Baseline đã được xác định trước, có thể báo thêm trên cùng test.
baseline.fit(X_fit, y_fit)
baseline_scores = baseline.predict_proba(X_test)[:, 1]
print(
    "Dummy baseline test AP:",
    average_precision_score(y_test, baseline_scores),
)
```

### 14.1. Đọc quy trình

- Test được tách trước mọi bước lựa chọn;
- Mọi mô hình dùng cùng training data và cùng StratifiedKFold;
- Logistic regression, kNN và SVM có scaling bên trong pipeline;
- Cây và Random Forest không cần scaling;
- Các họ mô hình dùng cùng số lượt randomized search;
- Họ mô hình được chọn bằng CV AP;
- Threshold được chọn trên validation;
- Test chỉ đánh giá mô hình đã chọn và baseline tham chiếu đã định trước.

Ví dụ dùng `average_precision` làm metric chính vì dữ liệu có lớp dương hiếm. Nếu mục tiêu là chi phí hoặc recall tại một mức precision, cần thay scoring và quy tắc chọn threshold cho phù hợp.

SVM trong ví dụ dùng `decision_function`; score này dùng được cho ranking metric như AP và ROC-AUC nhưng không phải xác suất đã calibration. Nếu cần xác suất, phải bổ sung calibration trên dữ liệu development phù hợp.

### 14.2. Giới hạn của ví dụ

Dữ liệu tổng hợp không mô phỏng mọi vấn đề của dữ liệu thực. Split phân tầng chỉ phù hợp khi các mẫu độc lập; dữ liệu theo khách hàng hoặc thời gian cần splitter tương ứng như GroupKFold hoặc TimeSeriesSplit. Ví dụ tối ưu F1 để minh họa threshold, không phải khuyến nghị chung cho mọi nghiệp vụ.

## 15. Ví dụ Python: paired bootstrap cho chênh lệch metric

Khi hai mô hình đã được khóa và dự đoán trên cùng một test set, paired bootstrap có thể ước lượng độ bất định của chênh lệch accuracy. Mỗi lần bootstrap dùng cùng sample indices cho cả hai mô hình.

```python
import numpy as np

def paired_bootstrap_accuracy_difference(
    y_true,
    predictions_a,
    predictions_b,
    n_bootstrap=2000,
    random_state=42,
):
    y_true = np.asarray(y_true)
    predictions_a = np.asarray(predictions_a)
    predictions_b = np.asarray(predictions_b)

    if not (
        len(y_true) == len(predictions_a) == len(predictions_b)
    ):
        raise ValueError("Các mảng phải có cùng số mẫu.")

    rng = np.random.default_rng(random_state)
    n_samples = len(y_true)
    differences = np.empty(n_bootstrap)

    for i in range(n_bootstrap):
        indices = rng.integers(0, n_samples, size=n_samples)
        accuracy_a = np.mean(
            predictions_a[indices] == y_true[indices]
        )
        accuracy_b = np.mean(
            predictions_b[indices] == y_true[indices]
        )
        differences[i] = accuracy_a - accuracy_b

    point_difference = (
        np.mean(predictions_a == y_true)
        - np.mean(predictions_b == y_true)
    )
    interval = np.quantile(differences, [0.025, 0.975])

    return {
        "difference_a_minus_b": float(point_difference),
        "bootstrap_interval_95": tuple(interval),
    }
```

Đây là bootstrap theo hàng độc lập và chỉ minh họa accuracy. Nếu có nhiều mẫu thuộc cùng khách hàng, cần bootstrap theo khách hàng; nếu metric chính là AP hoặc F1, thay hàm metric và bảo đảm mỗi replicate có đủ lớp để metric được xác định. Không dùng bootstrap test để chọn lại mô hình rồi tiếp tục coi test là độc lập.


## 16. Những lỗi thường gặp khi so sánh mô hình

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Không có baseline | Không biết mô hình có tạo giá trị so với phương án đơn giản | Xây dựng baseline ngây thơ và nghiệp vụ |
| Dùng split khác nhau cho từng mô hình | Chênh lệch do độ khó tập đánh giá | Dùng cùng sample IDs hoặc folds |
| Random split cho dữ liệu theo thời gian | Leakage từ tương lai | Dùng time-based split |
| Chia theo dòng khi có nhiều mẫu cùng entity | Entity xuất hiện ở cả train và test | Dùng group split |
| Fit scaler/imputer trước CV | Validation ảnh hưởng preprocessing | Đặt preprocessing trong pipeline |
| Dùng cùng preprocessing cho mọi họ mà không cân nhắc | Một số mô hình bị bất lợi | Thiết kế pipeline phù hợp và ghi rõ |
| Chỉ tuning một mô hình | Ngân sách tìm kiếm không cân bằng | Quy định ngân sách hoặc giải thích khác biệt |
| Chọn metric sau khi xem kết quả | Selection bias | Định trước metric chính và guardrail |
| Chỉ báo accuracy trên dữ liệu mất cân bằng | Che giấu lỗi lớp hiếm | Báo AP, precision, recall và confusion matrix |
| Chọn threshold trên test | Test bị dùng để lựa chọn | Chọn trên validation/OOF |
| Chọn seed tốt nhất theo test | Overfit test | Đánh giá seed trong development |
| Dùng t-test ngây thơ trên K folds | Đánh giá thấp độ bất định | Dùng paired design/kiểm định phù hợp |
| Chỉ báo mean score | Che giấu độ biến động | Báo spread, CI và support |
| Bỏ qua latency và bộ nhớ | Mô hình không triển khai được | Đo tài nguyên trong cùng điều kiện |
| Chỉ nhìn metric tổng thể | Bỏ sót slice yếu | Phân tích theo nhóm và thời gian |
| Chọn mô hình chỉ vì score cao nhất | Bỏ qua chi phí và độ phức tạp | Xem Pareto frontier và ràng buộc |
| Dùng test lặp lại để cải tiến | Test dần thành development data | Tạo holdout mới hoặc cohort tương lai |

## 17. Bài tập tự luyện

### Bài 1 – Baseline trên dữ liệu mất cân bằng

Một tập phân loại có 10.000 mẫu, trong đó 9.000 mẫu thuộc lớp 0 và 1.000 mẫu thuộc lớp 1. Baseline luôn dự đoán lớp 0.

1. Accuracy của baseline là bao nhiêu?
2. Recall của lớp 1 là bao nhiêu?
3. Vì sao accuracy không đủ để đánh giá?
4. Nêu hai metric bổ sung phù hợp.

### Bài 2 – Chọn họ mô hình và preprocessing

Một bộ dữ liệu bảng có 50 feature số, thang đo khác nhau, 20.000 mẫu và quan hệ phi tuyến.

1. Vì sao kNN và SVM cần chú ý scaling?
2. Vì sao cây quyết định thường không cần standardization?
3. Hãy chọn ít nhất ba họ mô hình để so sánh và nêu giả thuyết của bạn.
4. Những preprocessing nào phải đặt trong pipeline?

### Bài 3 – Chọn chiến lược split

Dữ liệu có nhiều giao dịch của cùng khách hàng trong 18 tháng. Mục tiêu là dự đoán giao dịch tương lai của khách hàng hiện tại và khách hàng mới.

1. Vì sao random split theo dòng có thể lạc quan?
2. Thiết kế nào đánh giá khách hàng mới?
3. Thiết kế nào mô phỏng dự báo tương lai?
4. Nếu muốn đánh giá cả hai tình huống, nên báo cáo ra sao?

### Bài 4 – Đọc kết quả cross-validation

Ba mô hình có AP trung bình trên cùng 5 folds:

| Mô hình | AP trung bình | Độ lệch chuẩn giữa folds |
|---|---:|---:|
| Logistic regression | 0,36 | 0,02 |
| RBF SVM | 0,39 | 0,07 |
| Random Forest | 0,38 | 0,03 |

1. Mô hình nào có AP trung bình cao nhất?
2. Có thể kết luận SVM chắc chắn tốt hơn Random Forest không?
3. Cần kiểm tra những thông tin nào trước khi chọn?
4. Vì sao không nên áp dụng t-test ngây thơ trên 5 folds?

### Bài 5 – Phát hiện leakage

Một nhóm fit StandardScaler trên toàn bộ dữ liệu, sau đó chạy 5-fold CV cho logistic regression, kNN và SVM.

1. Vì sao quy trình có leakage?
2. Leakage có thể ảnh hưởng các mô hình nào?
3. Cách sửa đúng?
4. Có cần fit scaler cho cây quyết định không?

### Bài 6 – Chọn mô hình triển khai

Logistic regression có AP thấp hơn Random Forest 0,01 nhưng latency thấp hơn 20 lần, artifact nhỏ hơn nhiều và dễ giải thích hơn. Random Forest vượt guardrail về latency của hệ thống.

1. Mô hình nào phù hợp hơn với ràng buộc hiện tại?
2. Vì sao không nên chỉ chọn mô hình có AP cao nhất?
3. Có thể thử những hướng cải thiện nào cho logistic regression?
4. Cần ghi rõ giới hạn nào trong báo cáo?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Accuracy là \(9000/10000=90\%\). Recall lớp 1 bằng 0 vì baseline không dự đoán positive nào. Accuracy không cho biết khả năng tìm lớp hiếm. Có thể báo balanced accuracy, recall, precision, F1, AP và confusion matrix.

**Bài 2.** kNN và SVM dựa vào khoảng cách/regularization nên scale lớn có thể chi phối. Cây chia theo ngưỡng từng feature nên phép biến đổi đơn điệu theo feature thường không làm thay đổi cấu trúc chia cơ bản. Có thể so sánh logistic regression, kNN, SVM RBF và Random Forest. Imputation, scaling, encoding và feature selection phải fit trong từng training fold; scaling có thể bỏ khỏi pipeline cây.

**Bài 3.** Random split theo dòng có thể đặt giao dịch của cùng khách hàng ở train và test, đồng thời trộn thời gian. Group split giữ khách hàng test tách khỏi train để đo tổng quát hóa sang khách mới. Time split dùng giai đoạn trước để train và giai đoạn sau để test, có thể cho phép khách hàng xuất hiện ở cả hai nếu đó là kịch bản triển khai. Nếu cả hai mục tiêu quan trọng, tạo và báo hai thiết kế đánh giá riêng.

**Bài 4.** RBF SVM có AP trung bình cao nhất là 0,39. Không thể kết luận chắc chắn SVM tốt hơn Random Forest chỉ từ mean và độ lệch chuẩn của 5 folds. Cần xem paired fold differences, support, metric chính, độ bất định, chi phí và hiệu năng trên validation/test độc lập. Các folds không độc lập hoàn toàn nên t-test ngây thơ có thể đánh giá thấp sai số chuẩn.

**Bài 5.** Scaler đã học mean/variance từ cả validation folds trước khi CV, nên thông tin phân phối validation đi vào preprocessing. Điều này ảnh hưởng logistic regression, kNN và SVM, đặc biệt khi khoảng cách/regularization nhạy scale. Đặt scaler trong Pipeline để mỗi training fold fit riêng. Cây quyết định thường không cần scaler nhưng vẫn cần các preprocessing khác như imputation và encoding khi phù hợp.

**Bài 6.** Logistic regression phù hợp hơn với ràng buộc latency hiện tại nếu AP vẫn đạt yêu cầu nghiệp vụ. AP cao hơn không có ý nghĩa nếu hệ thống không đáp ứng SLA. Có thể thử regularization, tương tác hoặc biến đổi feature, calibration và threshold phù hợp; mọi thay đổi cần validation. Báo rõ chênh lệch AP, latency, artifact size, khả năng giải thích và guardrail Random Forest vi phạm.

</details>

## 18. Mẫu báo cáo so sánh thực nghiệm

| Thành phần | Nội dung cần ghi |
|---|---|
| Câu hỏi | Bài toán, đối tượng và mục tiêu dự đoán |
| Dữ liệu | Snapshot, số mẫu, feature, target và thời điểm |
| Split | Train/validation/test, group/time strategy và seed |
| Baseline | Loại baseline, quy tắc và metric |
| Candidate models | Logistic, kNN, SVM, cây và ensemble cây |
| Preprocessing | Imputation, encoding, scaling, feature selection |
| Tuning | Search space, số cấu hình, folds và tài nguyên |
| Metric chính | Metric dùng để chọn mô hình |
| Guardrails | Metric/latency/memory không được vi phạm |
| CV results | Mean, spread/CI và kết quả từng fold |
| Model selection | Quy tắc chọn họ mô hình và hyperparameter |
| Threshold | Cách chọn trên validation hoặc OOF |
| Final test | Metric, confusion matrix, support và khoảng bất định |
| Statistical comparison | Paired bootstrap/McNemar hoặc phương pháp khác |
| Error analysis | Lỗi chung, lỗi riêng và slice |
| Efficiency | Training time, latency, RAM và artifact size |
| Limitations | Shift, support nhỏ, label noise và giới hạn ngoại suy |
| Reproducibility | Code commit, library versions, seed và model artifact |
| Decision | Mô hình được chọn và lý do theo mục tiêu/chi phí |

## 19. Nguyên tắc kết luận

Một kết luận thực nghiệm tốt không chỉ nói mô hình nào có metric cao nhất. Nó cần trả lời:

- Mô hình có cải thiện so với baseline không?
- Cải thiện có ổn định trên các folds và seed không?
- Chênh lệch có đủ lớn để quan trọng trong nghiệp vụ không?
- Mô hình có đạt guardrail về precision/recall, latency và bộ nhớ không?
- Có nhóm hoặc phân khúc nào bị suy giảm đáng kể không?
- Quy trình có leakage hoặc lựa chọn dựa trên test không?
- Kết quả có thể tái lập với cùng dữ liệu và code không?

**Nguyên tắc cốt lõi:** So sánh baseline, mô hình tuyến tính, kNN, SVM và mô hình cây phải dùng cùng mục tiêu, dữ liệu và thiết kế đánh giá; preprocessing và tuning phải nằm trong quy trình chống leakage. Hãy định trước metric và ngân sách, dùng folds ghép cặp, phân tích độ bất định và lỗi theo slice, đồng thời đo latency, bộ nhớ và khả năng giải thích. Chọn mô hình phù hợp nhất với mục tiêu và ràng buộc triển khai, không chỉ mô hình có một con số score cao nhất.
