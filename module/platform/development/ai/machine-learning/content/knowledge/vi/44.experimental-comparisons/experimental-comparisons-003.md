# So sánh Random Forest với các phương pháp boosting

Trong học máy cổ điển, Random Forest và các phương pháp boosting đều kết hợp nhiều cây quyết định để tạo dự đoán mạnh hơn một cây đơn lẻ. Tuy vậy, cách xây dựng tập hợp cây, loại sai số mà chúng thường cải thiện, mức độ nhạy với nhiễu và chi phí huấn luyện của hai họ phương pháp khác nhau.

**Random Forest** là phương pháp bagging: huấn luyện nhiều cây trên các mẫu bootstrap và các tập đặc trưng ngẫu nhiên, sau đó tổng hợp dự đoán. **Boosting** xây dựng các learner theo trình tự; mỗi learner mới được huấn luyện để cải thiện những phần mà tổ hợp hiện tại còn dự đoán chưa tốt. AdaBoost điều chỉnh trọng số quan sát, còn Gradient Boosting tối ưu một hàm mất mát bằng cách lần lượt fit cây vào negative gradient của loss.

Không có phương pháp nào luôn thắng. Random Forest thường là baseline mạnh, ít cần chuẩn hóa và có thể huấn luyện các cây song song. Boosting thường tạo ra ranh giới dự đoán tinh hơn trên dữ liệu bảng có cấu trúc, nhưng nhạy hơn với lựa chọn learning rate, độ sâu, số vòng boosting và quy trình regularization. Kết quả còn phụ thuộc kích thước dữ liệu, nhiễu nhãn, class imbalance, kiểu feature, metric và giới hạn vận hành.

Bài học này thuộc module **AI_MACHINE_LEARNING**, tập trung vào cách chọn thuật toán và so sánh mô hình bằng thực nghiệm có kiểm soát. Ta sẽ phân tích cơ chế, giả định, hyperparameters, metric, protocol validation và một workflow scikit-learn có thể tái sử dụng.

Sau bài học, người học có thể:

1. Giải thích bagging của Random Forest và cơ chế tuần tự của boosting.
2. Phân biệt AdaBoost, Gradient Boosting và Histogram-based Gradient Boosting.
3. Phân tích bias, variance, correlation giữa cây và ảnh hưởng của nhiễu.
4. Chọn metric phù hợp cho classification hoặc regression.
5. Thiết kế split và cross-validation không rò rỉ dữ liệu.
6. So sánh mô hình trên cùng dữ liệu, metric và ngân sách tuning.
7. Điều chỉnh các hyperparameters quan trọng của từng họ thuật toán.
8. Đọc kết quả theo fold, seed, nhóm và thời gian.
9. Dùng scikit-learn để chạy baseline, repeated cross-validation và tìm hyperparameters.
10. Diễn giải trade-off về chất lượng, độ ổn định, tốc độ và khả năng triển khai.

## 1. Bài toán so sánh và câu hỏi cần trả lời

So sánh thuật toán không chỉ là tìm mô hình có metric cao nhất. Trước khi chạy, cần xác định:

- **Nhiệm vụ:** phân loại nhị phân, đa lớp hay hồi quy?
- **Đối tượng dự đoán:** một bản ghi độc lập, một khách hàng mới hay một thời điểm tương lai?
- **Metric chính:** Average Precision, ROC AUC, recall, MAE, RMSE hay chi phí nghiệp vụ?
- **Ràng buộc:** latency, bộ nhớ, throughput, khả năng giải thích và chi phí cập nhật?
- **Mức chấp nhận:** metric tối thiểu, chênh lệch có ý nghĩa và độ ổn định cần đạt?
- **Dữ liệu:** có mất cân bằng, missing values, biến phân loại, outlier hoặc nhóm lặp hay không?

Một so sánh có ý nghĩa phải trả lời câu hỏi thực tế, ví dụ: “Với cùng ngân sách huấn luyện và cùng quy trình validation, mô hình nào đạt Average Precision tốt hơn mà vẫn giữ recall tối thiểu và latency dưới giới hạn?”

Nếu không định nghĩa mục tiêu trước, nhóm có thể chọn thuật toán theo một metric không phản ánh nhu cầu triển khai.

## 2. Random Forest hoạt động như thế nào?

### 2.1. Bagging và bootstrap

Random Forest tạo nhiều cây quyết định. Với mỗi cây, thuật toán thường lấy một mẫu bootstrap từ training data: lấy ngẫu nhiên các quan sát có hoàn lại, với kích thước thường gần bằng tập huấn luyện ban đầu.

Một quan sát có thể xuất hiện nhiều lần trong bootstrap sample; một số quan sát không được chọn vào cây đó. Những quan sát bị bỏ qua có thể được dùng để ước lượng Out-of-Bag (OOB) score nếu cấu hình và estimator hỗ trợ.

### 2.2. Chọn feature ngẫu nhiên tại mỗi split

Khi một cây cần chọn phép chia, Random Forest chỉ xét một tập con feature ngẫu nhiên thay vì luôn xét toàn bộ feature. Điều này làm các cây ít giống nhau hơn.

Nếu tất cả cây đều rất tương quan, việc lấy trung bình sẽ giảm variance ít hơn. Random feature selection giúp tăng tính đa dạng giữa cây và cải thiện hiệu quả tổng hợp.

### 2.3. Tổng hợp dự đoán

Với regression, dự đoán thường là trung bình dự đoán của các cây:

\[
\hat f(x)=\frac{1}{T}\sum_{t=1}^{T}\hat f_t(x).
\]

Với classification, các cây bỏ phiếu hoặc tổng hợp xác suất lớp theo cách triển khai của estimator. Dự đoán cuối cùng được chọn từ kết quả tổng hợp.

### 2.4. Vì sao Random Forest thường giảm variance?

Một cây sâu có thể thay đổi mạnh khi dữ liệu huấn luyện thay đổi. Trung bình nhiều cây có sai số không hoàn toàn tương quan giúp giảm variance.

Nếu các cây có variance \(\sigma^2\) và tương quan cặp gần \(\rho\), variance của trung bình có dạng trực giác:

\[
Var(\bar f)\approx \rho\sigma^2+
\frac{1-\rho}{T}\sigma^2.
\]

Khi T tăng, phần variance không tương quan giảm; phần do tương quan còn lại không biến mất. Vì vậy, tăng số cây không bảo đảm cải thiện vô hạn.

### 2.5. Out-of-Bag estimate

Với bootstrap sampling, mỗi cây không dùng một phần quan sát để fit. Có thể tổng hợp dự đoán từ các cây đã bỏ qua quan sát đó để tạo OOB estimate.

OOB hữu ích như một chẩn đoán nhanh, nhưng không thay thế một test set độc lập đã được giữ kín. OOB cũng không giải quyết leakage do cùng entity, thời gian hoặc preprocessing sai.

## 3. Boosting hoạt động như thế nào?

### 3.1. Xây dựng mô hình theo trình tự

Boosting bắt đầu từ một mô hình đơn giản, sau đó thêm learner mới để cải thiện dự đoán hiện tại. Mỗi bước phụ thuộc vào kết quả của các bước trước.

Một mô hình additive có thể viết:

\[
F_M(x)=F_0(x)+\sum_{m=1}^{M}\eta h_m(x),
\]

trong đó:
- \(F_0\) là dự đoán ban đầu.
- \(h_m\) là learner được thêm ở bước m.
- \(\eta\) là learning rate.
- M là số vòng boosting.

Cây thường được dùng làm learner cơ sở vì có thể mô tả tương tác và quan hệ phi tuyến.

### 3.2. AdaBoost: tập trung vào quan sát khó

AdaBoost điều chỉnh trọng số của các quan sát qua từng vòng. Những quan sát bị phân loại sai thường được tăng trọng số, khiến learner tiếp theo chú ý nhiều hơn đến chúng.

Một dạng cập nhật trọng số thường được mô tả bằng:

\[
w_i^{(m+1)}\propto w_i^{(m)}
\exp(-\alpha_m y_i h_m(x_i)),
\]

với quy ước nhãn và learner phù hợp. Hệ số \(\alpha_m\) phụ thuộc lỗi của learner ở bước m.

Cơ chế này có thể cải thiện vùng khó phân loại, nhưng cũng khiến AdaBoost nhạy với outlier và nhãn sai: một mẫu bị gán nhãn sai có thể liên tục nhận trọng số cao.

### 3.3. Gradient Boosting: fit negative gradient

Gradient Boosting tổng quát hóa boosting bằng cách tối ưu một loss differentiable. Ở mỗi vòng, thuật toán tính negative gradient của loss theo dự đoán hiện tại rồi fit learner mới để xấp xỉ hướng cải thiện đó.

Với regression squared error, negative gradient liên quan đến residual:

\[
r_i^{(m)}=y_i-F_{m-1}(x_i).
\]

Cây mới học cách dự đoán residual này. Với classification hoặc loss khác, mục tiêu fit là negative gradient tương ứng chứ không đơn giản là residual của nhãn 0/1.

### 3.4. Learning rate và số cây

Learning rate nhỏ làm mỗi cây đóng góp ít hơn; thường cần nhiều vòng boosting hơn. Learning rate lớn học nhanh nhưng có thể làm mô hình quá nhạy hoặc kém tổng quát hóa.

Số cây và learning rate cần được điều chỉnh cùng nhau. Không thể kết luận mô hình tốt hơn chỉ vì một cấu hình có nhiều cây hơn.

### 3.5. Histogram-based Gradient Boosting

Histogram-based Gradient Boosting lượng tử hóa feature liên tục thành các bin rồi xây dựng split trên biểu diễn đã bin. Việc này có thể giảm chi phí tìm split và tăng tốc trên dữ liệu bảng lớn.

Trong scikit-learn, **HistGradientBoostingClassifier** và **HistGradientBoostingRegressor** là các estimator dựa trên ý tưởng này. Phiên bản hiện hành hỗ trợ một số khả năng như xử lý missing values; hãy kiểm tra tài liệu phiên bản đang dùng trước khi dựa vào hành vi cụ thể.

## 4. Các phương pháp boosting thường gặp

### 4.1. AdaBoost

- Kết hợp các learner yếu, thường là cây rất nông.
- Điều chỉnh trọng số quan sát qua các vòng.
- Có thể tạo ranh giới quyết định tốt từ các learner đơn giản.
- Nhạy với nhãn nhiễu và outlier vì các mẫu khó có thể nhận trọng số lớn.
- Cần điều chỉnh số learner và learning rate.

### 4.2. Gradient Boosting truyền thống

- Tối ưu loss bằng cách thêm learner theo gradient.
- Hỗ trợ nhiều loại loss cho classification và regression.
- Có thể mô tả tương tác và quan hệ phi tuyến.
- Cần kiểm soát độ sâu, số cây, learning rate và subsampling.
- Huấn luyện tuần tự nên khó song song hóa toàn bộ các vòng boosting.

### 4.3. Histogram-based Gradient Boosting

- Dùng histogram/binning để tìm split hiệu quả.
- Thường phù hợp với dữ liệu bảng có số mẫu tương đối lớn.
- Có tham số kiểm soát số bin, số leaf, số vòng và regularization.
- Có thể xử lý missing values theo cơ chế estimator hỗ trợ.
- Cần xem xét số lượng bin và leaf vì chúng ảnh hưởng độ phức tạp.

### 4.4. Các thư viện boosting khác

Trong thực tế còn có XGBoost, LightGBM và CatBoost. Chúng không phải các estimator tích hợp sẵn trong scikit-learn, dù thường cung cấp API tương thích hoặc wrapper.

- XGBoost có regularization và các cơ chế tối ưu riêng.
- LightGBM dùng histogram-based learning và nhiều tối ưu cho dữ liệu lớn.
- CatBoost có các cơ chế xử lý categorical feature và giảm một số dạng target leakage trong encoding.

Không nên coi tên thư viện là bảo đảm chất lượng. Cần so sánh phiên bản, cấu hình, preprocessing, ngân sách tuning và protocol giống nhau.

## 5. Bảng so sánh Random Forest và boosting

| Khía cạnh | Random Forest | AdaBoost | Gradient Boosting | HistGradientBoosting |
| --- | --- | --- | --- | --- |
| Họ phương pháp | Bagging | Boosting | Boosting | Boosting |
| Cách tạo cây | Độc lập tương đối | Tuần tự | Tuần tự | Tuần tự |
| Tập trung chính | Giảm variance bằng trung bình hóa | Tập trung vào mẫu khó | Fit gradient của loss | Fit gradient trên feature đã bin |
| Song song hóa cây | Dễ hơn | Hạn chế giữa các vòng | Hạn chế giữa các vòng | Hạn chế giữa các vòng |
| Nhạy với nhãn nhiễu | Có thể bị ảnh hưởng nhưng averaging giúp ổn định | Có thể nhạy cao | Phụ thuộc loss và regularization | Phụ thuộc loss và regularization |
| Hyperparameters nổi bật | max_features, max_depth, min_samples_leaf | n_estimators, learning_rate | n_estimators, learning_rate, max_depth | max_iter, learning_rate, max_leaf_nodes |
| Extrapolation ngoài miền train | Hạn chế | Hạn chế | Hạn chế | Hạn chế |
| Baseline | Thường mạnh, dễ dùng | Hữu ích với learner yếu | Mạnh trên dữ liệu bảng | Hữu ích khi dữ liệu lớn |

Bảng này mô tả xu hướng, không phải quy luật tuyệt đối. Một cấu hình tốt hay kém phụ thuộc dữ liệu và metric cụ thể.

## 6. Bias, variance và noise

### 6.1. Random Forest

Random Forest thường giảm variance của cây quyết định bằng cách trung bình hóa nhiều cây đa dạng. Tuy nhiên:
- Nếu cây quá nông, mô hình có thể underfit.
- Nếu feature ngẫu nhiên làm cây quá yếu, bias có thể tăng.
- Nếu các cây tương quan cao, lợi ích của averaging giảm.
- Tăng số cây thường làm dự đoán ổn định hơn nhưng tăng thời gian và bộ nhớ.

### 6.2. Boosting

Boosting có thể giảm bias bằng cách tuần tự sửa các phần mô hình hiện tại chưa giải thích tốt. Nhưng nếu learner quá sâu, số vòng quá lớn hoặc learning rate cao, mô hình có thể overfit.

Regularization gồm:
- Giới hạn depth hoặc số leaf.
- Tăng min_samples_leaf/min_samples_split.
- Giảm learning rate.
- Giới hạn số vòng boosting.
- Dùng subsampling nếu estimator hỗ trợ.
- Dùng L2 regularization trong các estimator có tham số tương ứng.

### 6.3. Noise và outlier

AdaBoost có thể liên tục tập trung vào một số mẫu khó, kể cả mẫu sai nhãn. Gradient Boosting cũng có thể fit noise nếu cấu hình quá linh hoạt. Random Forest không miễn nhiễm với nhãn nhiễu, nhưng cơ chế trung bình hóa có thể làm một số biến động cục bộ bớt mạnh.

Cần kiểm tra:
- Nhãn không nhất quán.
- Outlier do lỗi nhập liệu.
- Feature bất thường.
- Trường hợp hiếm nhưng hợp lệ.
- Các nhóm có chất lượng đo khác nhau.

Không loại bỏ outlier chỉ vì chúng làm metric xấu; cần xác minh ý nghĩa dữ liệu.

### 6.4. Bias-variance không quyết định một mình

Mô hình có variance thấp nhưng bias cao vẫn có thể kém. Mô hình có metric trung bình tốt nhưng rất nhạy với split có thể khó triển khai. Hãy xem cả performance, variability, worst-case, chi phí và giới hạn vận hành.

## 7. Dữ liệu nào phù hợp với từng phương pháp?

### 7.1. Dữ liệu bảng với quan hệ phi tuyến

Cả Random Forest và boosting thường là baseline đáng thử cho dữ liệu bảng có feature số, tương tác và ranh giới phi tuyến.

- Random Forest phù hợp để có baseline mạnh, ít cần scale và có thể chạy song song.
- Gradient Boosting phù hợp khi cần tối ưu dần loss và có thể tuning có kiểm soát.
- HistGradientBoosting đáng thử khi dữ liệu lớn hơn và chi phí tìm split trở thành vấn đề.

### 7.2. Dữ liệu ít mẫu

Với dữ liệu rất nhỏ, nhiều cây sâu hoặc nhiều vòng boosting có thể overfit. Cần:
- Giới hạn độ phức tạp.
- Dùng validation phù hợp.
- Báo uncertainty.
- So sánh với baseline đơn giản như Logistic Regression hoặc mô hình tuyến tính.
- Tránh tuning quá rộng so với lượng dữ liệu.

### 7.3. Dữ liệu nhiều feature hoặc sparse

Random Forest và boosting không tự động tốt nhất cho dữ liệu sparse có hàng chục nghìn feature, chẳng hạn bag-of-words. Linear models có thể nhanh, gọn và cạnh tranh hơn.

Cần thử baseline tuyến tính trước khi kết luận ensemble cây phù hợp.

### 7.4. Feature categorical

Tree split trên mã số category có thể hiểu nhầm các mã như một trật tự số. Với scikit-learn, One-Hot Encoding trong ColumnTransformer là lựa chọn tổng quát; Ordinal Encoding chỉ phù hợp khi có thứ tự thật hoặc estimator xử lý categorical theo cách đã được xác định.

Một số thư viện như CatBoost có xử lý categorical chuyên biệt. So sánh phải tính cả preprocessing và chi phí triển khai.

### 7.5. Missing values

Không phải mọi estimator đều có cùng cách xử lý missing. Có thể dùng imputation trong Pipeline để đảm bảo cách xử lý nhất quán. Một số HistGradientBoosting phiên bản hiện hành hỗ trợ NaN trực tiếp; kiểm tra API và dữ liệu thực trước khi chọn.

### 7.6. Dữ liệu nhóm hoặc thời gian

Nếu có nhiều bản ghi của cùng khách hàng, bệnh nhân hoặc thiết bị, random split có thể gây leakage. Nếu mục tiêu là dự đoán tương lai, cần split theo thời gian.

Việc chọn splitter đúng quan trọng hơn việc chọn một thuật toán có điểm CV cao trên split sai.

## 8. Chọn metric trước khi chạy

### 8.1. Classification

- **Accuracy:** tỷ lệ dự đoán đúng; dễ gây hiểu nhầm khi class imbalance.
- **Balanced Accuracy:** trung bình recall theo lớp.
- **Precision:** trong các dự đoán dương, tỷ lệ đúng.
- **Recall:** trong các trường hợp dương thật, tỷ lệ phát hiện.
- **F1/F-beta:** kết hợp precision và recall.
- **ROC AUC:** khả năng xếp hạng dương cao hơn âm qua nhiều threshold.
- **Average Precision (AP):** tổng hợp precision-recall, thường hữu ích khi lớp dương hiếm.
- **Log Loss/Brier:** đánh giá chất lượng xác suất.

Nếu chi phí FN và FP khác nhau, cần thêm expected cost trên validation với cost matrix đã xác định.

### 8.2. Regression

- **MAE:** sai số tuyệt đối trung bình, dễ diễn giải theo đơn vị target.
- **RMSE:** phạt mạnh lỗi lớn.
- **R²:** so sánh với baseline dự đoán trung bình theo định nghĩa chuẩn.
- **Median Absolute Error:** ít nhạy hơn với một số outlier.
- **Mean residual:** đo bias có dấu.

Chọn metric theo chi phí thực tế, không theo thói quen.

### 8.3. Metric chính và guardrails

Chọn một metric chính để xếp hạng candidate, sau đó định nghĩa guardrails:
- Recall tối thiểu.
- Precision tối thiểu.
- Worst-group metric.
- Latency tối đa.
- Bộ nhớ tối đa.
- Chênh lệch metric qua các lần chạy.

Không thay metric chính sau khi xem kết quả chỉ để một mô hình được chọn.

## 9. Thiết kế so sánh công bằng

### 9.1. Cùng dữ liệu và cùng split

Các mô hình cần dùng cùng:
- Training/validation/test partitions.
- Label definition.
- Feature set hoặc preprocessing contract.
- Metric và cách tính.
- Điều kiện dừng hoặc ngân sách tuning tương đương.

Nếu một mô hình được đánh giá trên split dễ hơn, chênh lệch metric không phản ánh thuật toán.

### 9.2. Chống leakage

Mọi bước học từ dữ liệu phải fit trên training partition:
- Imputer.
- Scaler.
- Encoder.
- Feature selector.
- Sampler.
- Calibration model.

Dùng Pipeline hoặc ColumnTransformer để preprocessing được fit bên trong từng fold.

### 9.3. Cross-validation

Với dữ liệu phân loại độc lập, StratifiedKFold giữ tỷ lệ lớp gần nhau giữa folds. RepeatedStratifiedKFold lặp nhiều cách chia để xem độ biến thiên.

Với dữ liệu nhóm, dùng GroupKFold hoặc StratifiedGroupKFold khi phù hợp. Với dữ liệu thời gian, dùng TimeSeriesSplit hoặc rolling-origin evaluation.

### 9.4. Nested CV và tuning

Nếu chọn hyperparameters và ước lượng hiệu năng trên cùng một CV loop, kết quả tốt nhất có thể lạc quan do selection. Nested CV dùng inner CV để tuning và outer CV để ước lượng quy trình chọn model.

Một lựa chọn thực tế khác là:
1. Chia development và test holdout.
2. Dùng CV trên development để chọn model/hyperparameters.
3. Fit lại candidate trên toàn bộ development.
4. Chỉ đánh giá test một lần sau khi khóa quy trình.

### 9.5. Ngân sách tuning

So sánh một Random Forest được tuning kỹ với một Gradient Boosting mặc định là không công bằng. Cần quy định trước:
- Số cấu hình thử.
- Phạm vi hyperparameters.
- Scoring metric.
- CV splitter.
- Time budget hoặc compute budget.
- Quy tắc chọn candidate.

Không cần ngân sách phải giống hệt từng giây, nhưng khác biệt lớn phải được ghi nhận.

## 10. Hyperparameters của Random Forest

### 10.1. n_estimators

Số cây trong forest. Tăng số cây thường giảm biến thiên do lấy mẫu cây nhưng tăng thời gian, bộ nhớ và kích thước artifact.

Nên tăng đến khi metric và độ ổn định gần bão hòa.

### 10.2. max_features

Số feature được xét tại mỗi split. Giá trị nhỏ tăng đa dạng giữa cây nhưng có thể làm từng cây yếu hơn. Giá trị lớn làm cây tương đồng hơn và có thể giảm lợi ích của averaging.

### 10.3. max_depth

Giới hạn độ sâu cây. Cây sâu có thể học tương tác phức tạp nhưng tăng nguy cơ overfit và chi phí.

### 10.4. min_samples_leaf và min_samples_split

Tăng số mẫu tối thiểu ở leaf hoặc split thường làm cây mượt hơn, giảm khả năng học các vùng rất nhỏ.

### 10.5. bootstrap, max_samples và class_weight

- **bootstrap:** lấy mẫu có hoàn lại để tạo từng cây.
- **max_samples:** số lượng mẫu bootstrap nếu estimator hỗ trợ.
- **class_weight:** thay đổi đóng góp theo lớp trong classification.

Các tham số này cần được điều chỉnh cùng metric và class distribution.

## 11. Hyperparameters của boosting

### 11.1. n_estimators hoặc max_iter

Số vòng boosting. Quá ít có thể underfit; quá nhiều có thể overfit hoặc tăng chi phí. Early stopping có thể giúp chọn số vòng nếu dùng validation hợp lệ.

### 11.2. learning_rate

Điều khiển mức đóng góp của mỗi learner. Learning rate thấp thường cần nhiều vòng hơn. Hãy so sánh các cặp learning rate và số vòng thay vì thay một tham số đơn lẻ.

### 11.3. max_depth hoặc max_leaf_nodes

Kiểm soát độ phức tạp cây. Learner nông thường tạo mô hình cộng dồn đơn giản hơn; cây sâu hơn mô tả tương tác phức tạp nhưng có thể overfit.

### 11.4. min_samples_leaf

Giới hạn số mẫu ở leaf để tránh tạo vùng dự đoán dựa trên quá ít quan sát.

### 11.5. subsample và regularization

Một số Gradient Boosting hỗ trợ subsample nhỏ hơn 1, tạo stochastic gradient boosting. HistGradientBoosting có L2 regularization và các tham số leaf/bin riêng.

Không phải tham số nào cũng có ở mọi estimator. Kiểm tra API đúng phiên bản.

## 12. Đọc kết quả và phân tích sai số

### 12.1. Xem train và validation cùng nhau

- Train tốt, validation kém: có thể overfit.
- Cả train và validation kém: có thể underfit, feature yếu hoặc nhãn nhiễu.
- Cả hai tốt nhưng chênh lớn giữa folds: dữ liệu có biến thiên hoặc split không ổn định.
- Metric tốt nhưng calibration kém: ranking tốt nhưng xác suất không đáng tin.

### 12.2. Confusion matrix và PR curve

Với classification, xem TP/FP/FN/TN và precision-recall ở các threshold quan trọng. AUC/AP không tự chọn threshold triển khai.

### 12.3. Residual analysis cho regression

Xem residual theo:
- Giá trị dự đoán.
- Nhóm.
- Thời gian.
- Vùng target.
- Feature quan trọng.

Mô hình cây thường không ngoại suy tốt ngoài miền train. Nếu target có xu hướng tăng liên tục theo một feature vượt vùng quan sát, dự đoán có thể bị giới hạn ở các giá trị leaf đã học.

### 12.4. Feature importance

Impurity-based importance của Random Forest có thể thiên lệch với feature nhiều mức hoặc liên tục. Permutation importance đánh giá mức suy giảm metric khi xáo trộn một feature, nhưng có thể phân bổ thấp cho các feature tương quan.

Tính importance trên validation hoặc dữ liệu đánh giá phù hợp; không dùng kết quả importance để tuyên bố quan hệ nhân quả.

### 12.5. Phân tích theo nhóm

Báo metric theo phân khúc có ý nghĩa, kèm support. Một mô hình có metric tổng tốt vẫn có thể kém ở một nhóm quan trọng.

## 13. Thực hành scikit-learn: tạo dữ liệu và baseline

Ví dụ dưới dùng dữ liệu tổng hợp để minh họa classification mất cân bằng vừa phải. Đây không phải benchmark và không thể dùng để kết luận thuật toán nào tốt hơn trên dữ liệu của một tổ chức.

### 13.1. Tạo dữ liệu và giữ test holdout

```python
import numpy as np
import pandas as pd

from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=5000,
    n_features=20,
    n_informative=8,
    n_redundant=4,
    n_clusters_per_class=2,
    weights=[0.88, 0.12],
    class_sep=1.0,
    flip_y=0.02,
    random_state=42,
)

X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=202,
)
```

Tập test được giữ riêng. Mọi so sánh baseline, tuning và lựa chọn model sẽ diễn ra trên development data.

### 13.2. Khởi tạo các mô hình

```python
from sklearn.ensemble import (
    RandomForestClassifier,
    AdaBoostClassifier,
    GradientBoostingClassifier,
    HistGradientBoostingClassifier,
)

models = {
    "random_forest": RandomForestClassifier(
        n_estimators=300,
        max_features="sqrt",
        min_samples_leaf=2,
        random_state=42,
        n_jobs=1,
    ),
    "adaboost": AdaBoostClassifier(
        n_estimators=200,
        learning_rate=0.1,
        random_state=42,
    ),
    "gradient_boosting": GradientBoostingClassifier(
        n_estimators=150,
        learning_rate=0.05,
        max_depth=2,
        min_samples_leaf=3,
        random_state=42,
    ),
    "hist_gradient_boosting": HistGradientBoostingClassifier(
        max_iter=150,
        learning_rate=0.05,
        max_leaf_nodes=15,
        l2_regularization=1.0,
        early_stopping=False,
        random_state=42,
    ),
}
```

Các cấu hình trên là baseline khởi đầu, không phải cấu hình tối ưu. Dữ liệu ví dụ toàn số và không có missing values nên chưa cần preprocessing riêng.

### 13.3. Repeated cross-validation

```python
from sklearn.model_selection import RepeatedStratifiedKFold, cross_validate

cv = RepeatedStratifiedKFold(
    n_splits=5,
    n_repeats=2,
    random_state=17,
)

scoring = {
    "average_precision": "average_precision",
    "roc_auc": "roc_auc",
    "balanced_accuracy": "balanced_accuracy",
    "f1": "f1",
}

baseline_rows = []

for name, estimator in models.items():
    result = cross_validate(
        estimator,
        X_dev,
        y_dev,
        cv=cv,
        scoring=scoring,
        n_jobs=-1,
        return_train_score=False,
    )

    baseline_rows.append({
        "model": name,
        "ap_mean": result["test_average_precision"].mean(),
        "ap_std": result["test_average_precision"].std(),
        "roc_auc_mean": result["test_roc_auc"].mean(),
        "balanced_accuracy_mean": result["test_balanced_accuracy"].mean(),
        "f1_mean": result["test_f1"].mean(),
        "fit_time_mean": result["fit_time"].mean(),
        "score_time_mean": result["score_time"].mean(),
    })

baseline_table = pd.DataFrame(baseline_rows).sort_values(
    "ap_mean",
    ascending=False,
)
print(baseline_table)
```

Độ lệch chuẩn ở đây mô tả biến thiên qua các fold-run. Các fold có tập train chồng lặp, nên không được diễn giải chúng như các quan sát độc lập để tạo confidence interval ngây thơ.

## 14. Tuning và đánh giá test cuối

### 14.1. Không tuning trên test

Chọn hyperparameters bằng development data. Dùng cùng scoring và cùng CV protocol để so sánh các họ thuật toán. Nếu thử nhiều cấu hình, điểm CV tốt nhất có selection optimism; test holdout độc lập giúp ước lượng kết quả cuối sau khi đã khóa lựa chọn.

### 14.2. Khai báo không gian tìm kiếm

```python
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold

search_spaces = {
    "random_forest": {
        "n_estimators": [300, 500, 700],
        "max_features": ["sqrt", 0.5, 0.8],
        "max_depth": [None, 10, 20],
        "min_samples_leaf": [1, 2, 5],
    },
    "adaboost": {
        "n_estimators": [100, 200, 400],
        "learning_rate": [0.03, 0.1, 0.3, 0.7],
    },
    "gradient_boosting": {
        "n_estimators": [100, 200, 300],
        "learning_rate": [0.03, 0.05, 0.1],
        "max_depth": [1, 2, 3],
        "min_samples_leaf": [2, 5, 10],
    },
    "hist_gradient_boosting": {
        "max_iter": [100, 200, 300],
        "learning_rate": [0.03, 0.05, 0.1],
        "max_leaf_nodes": [7, 15, 31],
        "l2_regularization": [0.0, 0.5, 2.0],
    },
}

search_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=29,
)
```

Không gian này minh họa các tham số chính. Với dự án thật, giới hạn phạm vi dựa trên kích thước dữ liệu, thời gian và kiến thức miền.

### 14.3. Tìm cấu hình tốt nhất cho từng họ

```python
searches = {}

for name, estimator in models.items():
    search = RandomizedSearchCV(
        estimator=estimator,
        param_distributions=search_spaces[name],
        n_iter=8,
        scoring="average_precision",
        cv=search_cv,
        refit=True,
        random_state=31,
        n_jobs=-1,
        return_train_score=True,
    )
    search.fit(X_dev, y_dev)
    searches[name] = search

search_summary = pd.DataFrame([
    {
        "model": name,
        "best_cv_average_precision": search.best_score_,
        "best_params": search.best_params_,
    }
    for name, search in searches.items()
]).sort_values("best_cv_average_precision", ascending=False)

print(search_summary)
```

Số lần thử trong ví dụ là như nhau cho mỗi họ. Trong ứng dụng thực tế, độ rộng không gian tìm kiếm và chi phí một lần fit có thể khác nhau; cần báo ngân sách để người đọc diễn giải công bằng.

### 14.4. Chọn một candidate bằng development CV

```python
winner_name = max(
    searches,
    key=lambda name: searches[name].best_score_,
)

winner_search = searches[winner_name]
final_model = winner_search.best_estimator_

print("Selected model:", winner_name)
print("Selected parameters:", winner_search.best_params_)
```

Việc chọn winner được thực hiện trên development data. Nếu cần xác nhận độ ổn định của quy trình chọn model, dùng nested CV hoặc một tập external validation bổ sung.

### 14.5. Đánh giá test một lần sau khi khóa

```python
from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    balanced_accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
)

positive_index = int(np.flatnonzero(final_model.classes_ == 1)[0])
p_test = final_model.predict_proba(X_test)[:, positive_index]

# Threshold 0.5 is used here only as a reference decision rule.
# Select a business threshold on validation data if costs are asymmetric.
y_pred_test = (p_test >= 0.5).astype(int)

final_metrics = {
    "model": winner_name,
    "average_precision": average_precision_score(y_test, p_test),
    "roc_auc": roc_auc_score(y_test, p_test),
    "balanced_accuracy_at_0_5": balanced_accuracy_score(y_test, y_pred_test),
    "precision_at_0_5": precision_score(y_test, y_pred_test, zero_division=0),
    "recall_at_0_5": recall_score(y_test, y_pred_test, zero_division=0),
    "f1_at_0_5": f1_score(y_test, y_pred_test, zero_division=0),
    "confusion_matrix": confusion_matrix(y_test, y_pred_test, labels=[0, 1]).tolist(),
}

print(final_metrics)
```

Sau bước này, không tiếp tục thử threshold hoặc hyperparameters trên test. Nếu kết quả test khiến nhóm muốn thay đổi thiết kế, cần xem test đã trở thành dữ liệu phát triển và chuẩn bị một đánh giá độc lập mới.

## 15. Ví dụ số: diễn giải trade-off

Giả sử ba mô hình được đánh giá trên cùng các validation folds. Bảng dưới là **số giả lập để minh họa cách đọc kết quả**, không phải kết quả chạy từ workflow ở trên:

| Mô hình | AP trung bình | Độ lệch chuẩn AP | ROC AUC | Balanced Accuracy | Fit time trung bình |
| --- | ---: | ---: | ---: | ---: | ---: |
| Random Forest | 0,64 | 0,025 | 0,88 | 0,79 | 2,8 giây |
| Gradient Boosting | 0,68 | 0,031 | 0,90 | 0,81 | 5,6 giây |
| HistGradientBoosting | 0,70 | 0,020 | 0,91 | 0,82 | 1,9 giây |

Cách diễn giải:
- HistGradientBoosting có AP trung bình cao nhất trong ví dụ và độ lệch chuẩn thấp nhất.
- Gradient Boosting có AP thấp hơn một chút nhưng độ lệch chuẩn cao hơn.
- Random Forest có fit time trung bình thấp hơn Gradient Boosting trong giả định này, nhưng cao hơn HistGradientBoosting.
- Chênh lệch chỉ có ý nghĩa trong điều kiện dữ liệu, phần cứng và protocol đã nêu.

Không thể kết luận HistGradientBoosting luôn tốt hơn Random Forest. Nếu dữ liệu nhỏ, nhiều categorical features, noisy labels hoặc ràng buộc inference khác, thứ hạng có thể đổi.

## 16. Độ ổn định và so sánh thống kê

### 16.1. Báo mean và dispersion

Báo mean cùng standard deviation, range hoặc percentile qua các lần chạy. Một metric đơn lẻ không cho biết độ nhạy với split.

### 16.2. So sánh ghép cặp

Khi có cùng folds, tính delta giữa hai mô hình trên từng fold:

\[
\Delta_r=M_{boosting,r}-M_{RF,r}.
\]

Xem mean delta, median delta, dấu của delta và các trường hợp candidate thua. Ghép cặp giúp giảm một phần biến thiên do split chung.

### 16.3. Không coi folds là độc lập hoàn toàn

Training folds chồng lặp nên các điểm CV có phụ thuộc. Không dùng standard error đơn giản trên các fold như thể chúng độc lập để tuyên bố ý nghĩa thống kê chắc chắn.

Có thể bổ sung repeated CV, bootstrap trên test độc lập hoặc một tập đánh giá ngoài. Phương pháp uncertainty cần phản ánh cấu trúc lấy mẫu.

### 16.4. Thực tiễn quan trọng hơn chênh lệch rất nhỏ

Nếu hai mô hình gần như ngang nhau, chọn mô hình dễ vận hành hơn có thể hợp lý:
- Dễ tái lập.
- Ít tài nguyên hơn.
- Dễ kiểm tra và giám sát.
- Tốc độ inference phù hợp.
- Ít nhạy với thay đổi dữ liệu.
- Dễ giải thích trong bối cảnh ứng dụng.

## 17. Chi phí tính toán và triển khai

### 17.1. Huấn luyện

Random Forest có thể huấn luyện cây độc lập và tận dụng nhiều CPU cores. Boosting cần tuần tự hóa các vòng học nên có dependency giữa các learner; một số thao tác bên trong vẫn có thể được tối ưu song song.

HistGradientBoosting có thể giảm chi phí tìm split trên dữ liệu bảng lớn nhờ binning.

### 17.2. Inference

Inference của Random Forest cần tổng hợp dự đoán từ nhiều cây. Boosting cũng cần đi qua chuỗi cây; số cây, depth và số leaf ảnh hưởng latency.

Đo:
- Latency một mẫu và batch.
- Throughput.
- Memory footprint.
- Cold start.
- CPU/GPU utilization nếu có.
- Kích thước artifact.

### 17.3. Cập nhật mô hình

Random Forest thường được fit lại toàn bộ khi thay dữ liệu trong workflow scikit-learn thông dụng. Boosting cũng thường được retrain hoặc tiếp tục theo cơ chế estimator hỗ trợ; không giả định mọi thư viện cho phép incremental update tương đương.

### 17.4. Extrapolation

Các mô hình cây chia feature space thành vùng và đưa dự đoán dựa trên leaf. Chúng thường không ngoại suy xu hướng tuyến tính ra ngoài miền feature đã quan sát. Nếu bài toán yêu cầu extrapolation, so sánh thêm mô hình tuyến tính hoặc mô hình có cấu trúc theo miền.

## 18. Các lỗi thường gặp khi so sánh

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| So một RF đã tune với boosting mặc định | Ngân sách tuning không công bằng | Định nghĩa cùng ngân sách và protocol |
| Chỉ so accuracy | Che giấu lỗi lớp hiếm | Dùng metric phù hợp mục tiêu |
| Dùng random split cho dữ liệu thời gian | Leakage tương lai | Temporal split |
| Để cùng entity ở train và validation | Leakage giữa nhóm | Group-aware split |
| Scale/impute trước cross-validation | Preprocessing leakage | Pipeline |
| Chọn model bằng test | Test selection bias | Chọn trên development CV |
| Tuning quá nhiều trên một validation | Overfit validation | Nested CV hoặc holdout cuối |
| Chỉ báo metric trung bình | Che giấu độ dao động | Báo dispersion và paired deltas |
| Coi fold như mẫu độc lập | Uncertainty bị đánh giá thấp | Diễn giải phụ thuộc và dùng thiết kế phù hợp |
| Tăng số cây vô hạn | Tăng chi phí, lợi ích giảm dần | Kiểm tra saturation |
| AdaBoost tập trung vào nhãn sai | Có thể overfit noise | Audit label và kiểm tra validation |
| Cây quá sâu trong boosting | Overfit | Giới hạn depth/leaves, learning rate |
| Dùng ordinal code cho category không có thứ tự | Tạo thứ tự giả | One-hot hoặc native categorical |
| Coi feature importance là nhân quả | Kết luận sai về quan hệ | Dùng phân tích phù hợp, không suy nhân quả |
| Không đo inference latency | Model tốt offline nhưng không đáp ứng SLA | Benchmark trong runtime mục tiêu |

## 19. Bài tập thực hành

### Bài tập 1 — Phân biệt bagging và boosting

1. Random Forest tạo cây theo cơ chế nào?
2. Boosting tạo learner mới để làm gì?
3. Vì sao các cây trong Random Forest cần có tính đa dạng?

### Bài tập 2 — AdaBoost và nhãn nhiễu

Một tập dữ liệu có một số nhãn bị gán sai. AdaBoost liên tục tăng trọng số các mẫu này.

1. Vì sao điều này có thể gây vấn đề?
2. Cần kiểm tra điều gì trước khi tăng số learner?
3. Có nên loại mọi mẫu khó khỏi training không?

### Bài tập 3 — Learning rate

Hai Gradient Boosting models có:
- Model A: learning_rate = 0,1; n_estimators = 100.
- Model B: learning_rate = 0,02; n_estimators = 500.

1. Vì sao không thể kết luận B tốt hơn chỉ vì có nhiều cây hơn?
2. Cần so sánh metric và chi phí nào?
3. Early stopping có thể giúp gì?

### Bài tập 4 — Chọn metric

Một bài toán fraud có prevalence 1%, chi phí FN cao hơn FP.

1. Vì sao accuracy không đủ?
2. Metric ranking nào nên xem?
3. Cần thêm bước nào để chọn hành động?

### Bài tập 5 — Chọn splitter

Một khách hàng có nhiều giao dịch và mục tiêu là dự đoán cho khách hàng mới.

1. Vì sao StratifiedKFold ngẫu nhiên có thể lạc quan?
2. Nên dùng splitter nào?
3. Nếu mục tiêu là dự đoán giao dịch trong tương lai của khách hàng hiện hữu thì thiết kế có thể khác ra sao?

### Bài tập 6 — Đọc bảng kết quả

Random Forest có AP = 0,70 ± 0,01; HistGradientBoosting có AP = 0,71 ± 0,04.

1. Mô hình nào có mean AP cao hơn?
2. Mô hình nào ổn định hơn theo độ lệch chuẩn?
3. Cần thêm bằng chứng gì trước khi chọn?

### Bài tập 7 — Feature importance

Permutation importance cho thấy một feature giảm AP mạnh khi bị xáo trộn.

1. Điều đó cho biết điều gì?
2. Vì sao không thể kết luận feature gây ra target?
3. Nếu hai feature tương quan cao, permutation importance có thể bị ảnh hưởng thế nào?

### Bài tập 8 — Test holdout

Nhóm tune bốn họ thuật toán trên development CV, chọn model có CV score cao nhất, rồi đánh giá test một lần.

1. Vì sao test cần được giữ kín đến bước cuối?
2. Nếu nhóm tiếp tục chọn threshold dựa trên test, điều gì thay đổi?
3. Cần làm gì nếu sau đó muốn thay đổi model?

## 20. Đáp án tự đối chiếu

**Bài 1:** Random Forest dùng bootstrap samples và random feature subsets để tạo nhiều cây tương đối độc lập rồi tổng hợp dự đoán. Boosting thêm learner tuần tự để cải thiện loss hoặc lỗi hiện tại. Cây đa dạng giúp giảm tương quan và tăng lợi ích của averaging.

**Bài 2:** Nhãn sai có thể liên tục bị xem là mẫu khó và nhận trọng số cao, khiến learner tập trung fit noise. Cần audit nhãn, kiểm tra outlier và validation theo nhóm. Không loại mọi mẫu khó; mẫu khó có thể là trường hợp hiếm nhưng hợp lệ.

**Bài 3:** Learning rate và số vòng tác động cùng nhau. B có nhiều cây nhưng mỗi cây đóng góp nhỏ hơn; chưa thể biết tổng quát hóa tốt hơn nếu không đánh giá. So metric trên cùng CV, độ biến thiên, fit time và inference cost. Early stopping có thể dừng khi validation không còn cải thiện, nếu validation protocol được thiết kế đúng.

**Bài 4:** Accuracy có thể cao khi mô hình dự đoán âm gần như mọi mẫu. Xem Average Precision/PR curve, recall và precision. Sau đó chọn threshold trên validation theo cost matrix và capacity; kiểm tra calibration nếu dùng xác suất.

**Bài 5:** Cùng khách hàng xuất hiện ở train và validation có thể làm mô hình tận dụng pattern riêng của entity, khiến điểm số lạc quan. Dùng GroupKFold hoặc StratifiedGroupKFold nếu phù hợp. Nếu mục tiêu là dự đoán tương lai của khách hàng hiện hữu, có thể cần temporal split theo thời điểm, đồng thời bảo đảm feature không chứa thông tin tương lai.

**Bài 6:** HistGradientBoosting có mean AP cao hơn 0,01. Random Forest có độ lệch chuẩn thấp hơn và ổn định hơn trong các lần chạy được đo. Cần paired deltas trên cùng folds, support, uncertainty, latency, chi phí và guardrails.

**Bài 7:** Feature có đóng góp dự đoán đối với metric trên tập được xáo trộn. Điều này không chứng minh quan hệ nhân quả vì dữ liệu quan sát có confounding và tương quan. Nếu hai feature tương quan, xáo trộn một feature có thể được feature còn lại thay thế, làm importance riêng thấp hơn mức đóng góp chung.

**Bài 8:** Test được giữ kín để cung cấp đánh giá cuối không bị ảnh hưởng bởi lựa chọn model. Nếu chọn threshold trên test, test trở thành dữ liệu phát triển và metric cuối có thể lạc quan. Cần quay lại development data để chọn lại, rồi dùng một tập đánh giá độc lập mới nếu test cũ đã được dùng cho quyết định.

## 21. Ghi nhớ

Random Forest và boosting đều kết hợp nhiều cây nhưng học theo hai cơ chế khác nhau:

1. **Random Forest:** bagging, bootstrap, random feature subsets và averaging để giảm variance.
2. **AdaBoost:** điều chỉnh trọng số quan sát qua các vòng, có thể nhạy với outlier và nhãn sai.
3. **Gradient Boosting:** thêm learner theo negative gradient của loss.
4. **HistGradientBoosting:** dùng histogram/binning để tăng hiệu quả trên dữ liệu bảng.
5. **Không có thuật toán thắng tuyệt đối:** kết quả phụ thuộc dữ liệu, metric, split, tuning và ràng buộc vận hành.
6. **Chọn metric trước:** AP/PR cho lớp hiếm, metric theo chi phí khi FP/FN bất đối xứng, MAE/RMSE cho regression.
7. **Validation đúng:** stratified cho mẫu độc lập, group-aware cho entity lặp và temporal cho dự đoán tương lai.
8. **So sánh công bằng:** cùng split, cùng scoring, ngân sách tuning minh bạch và preprocessing nằm trong Pipeline.
9. **Đọc độ biến thiên:** báo mean, standard deviation, paired deltas và worst-group khi phù hợp.
10. **Tách development và test:** chọn model bằng development data, chỉ đánh giá test sau khi khóa quy trình.
11. **Đo triển khai:** latency, memory, throughput và kích thước artifact là một phần của quyết định.
12. **Không suy nhân quả từ importance:** feature importance chỉ là tín hiệu về đóng góp dự đoán trong thiết kế đánh giá cụ thể.

Hãy bắt đầu bằng baseline mạnh và protocol đánh giá rõ ràng, sau đó so sánh boosting với cùng điều kiện, phân tích sai số và độ ổn định. Chọn mô hình dựa trên chất lượng dự đoán, chi phí, khả năng tái lập và điều kiện sử dụng thực tế, không chỉ dựa vào một điểm số cao nhất.

