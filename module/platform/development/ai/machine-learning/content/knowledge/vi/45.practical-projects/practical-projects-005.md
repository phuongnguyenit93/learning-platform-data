# So sánh hồi quy tuyến tính, Random Forest và boosting cho dự đoán số

Một bài toán dự đoán số có thể được giải bằng nhiều họ mô hình. Hồi quy tuyến tính tạo một quan hệ cộng có thể diễn giải; Random Forest kết hợp nhiều cây quyết định để học quan hệ phi tuyến; boosting xây dựng các bộ học tuần tự để sửa những sai số còn lại. Không có mô hình nào luôn tốt nhất: kết quả phụ thuộc dữ liệu, cách chia tập, đặc trưng, metric và mục tiêu sử dụng.

Bài thực hành này hướng dẫn thiết kế một thí nghiệm công bằng để so sánh ba họ mô hình trên cùng dữ liệu. Người học sẽ xác định biến mục tiêu, khảo sát dữ liệu, tạo baseline, xây dựng pipeline, đánh giá bằng cross-validation, khóa mô hình dựa trên validation và chỉ dùng test độc lập ở bước cuối. Phân tích residual và chi phí triển khai giúp giải thích vì sao một mô hình phù hợp hơn, thay vì chỉ chọn con số metric cao nhất.

Bài thuộc chương **Dự án thực hành** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa.

## 1. Mục tiêu dự án

Sau khi hoàn thành, người học có thể:

1. Chuyển một nhu cầu dự đoán thành bài toán hồi quy có biến mục tiêu và đơn vị đo rõ ràng.
2. Kiểm tra dữ liệu, kiểu biến, missing values, outliers và phân phối target.
3. Thiết kế train, validation và test phù hợp với cách dữ liệu phát sinh.
4. Xây dựng baseline để biết mô hình phức tạp có thực sự tạo giá trị.
5. Giải thích nguyên lý và giả định của hồi quy tuyến tính, Random Forest và boosting.
6. Dùng pipeline để ngăn preprocessing leakage.
7. So sánh mô hình trên cùng folds và cùng metric.
8. Đọc MAE, RMSE, R² và hiểu giới hạn của từng metric.
9. Phân tích residual, overfitting và sai số theo nhóm.
10. Chọn mô hình theo hiệu năng, độ ổn định, khả năng diễn giải và chi phí vận hành.
11. Viết báo cáo thực nghiệm có thể tái lập.

## 2. Phát biểu bài toán dự đoán số

Hãy bắt đầu bằng câu hỏi nghiệp vụ, không bắt đầu bằng tên thuật toán. Ví dụ:

> Dựa trên các thông tin có sẵn tại thời điểm yêu cầu, hệ thống cần dự đoán một giá trị số để hỗ trợ lập kế hoạch hoặc phân bổ nguồn lực.

Đây là bài toán supervised regression khi mỗi quan sát có:

- Một vector đặc trưng đầu vào \(x\).
- Một giá trị mục tiêu liên tục \(y\).
- Một thời điểm hoặc bối cảnh mà dự đoán được tạo ra.

Mô hình học hàm \(\hat f\) để tạo dự đoán:

\[
\hat y=\hat f(x).
\]

Ví dụ về target có thể là nhu cầu, thời gian xử lý, mức tiêu thụ, giá trị giao dịch hoặc một đại lượng đo được. Phải xác định đơn vị, thời điểm đo và ý nghĩa của target. Nếu mục tiêu là dự đoán nhu cầu ngày mai, đặc trưng chỉ được dùng thông tin đã có trước thời điểm dự báo.

## 3. Xác định target và phạm vi dự đoán

Một target tốt cần trả lời được:

- Dự đoán chính xác đại lượng nào?
- Đơn vị là gì: đồng, sản phẩm, giờ, kWh hay đơn vị đo khác?
- Target được ghi nhận tại thời điểm nào?
- Một dòng dữ liệu tương ứng với cá nhân, đơn hàng, ngày, cửa hàng hay thiết bị?
- Dự đoán được tạo trước hay sau khi target phát sinh?
- Những trường hợp nào nằm ngoài phạm vi áp dụng?

Không dùng một biến chỉ được biết sau khi kết quả xảy ra làm feature. Ví dụ, nếu dự đoán thời gian hoàn tất đơn hàng ngay lúc nhận đơn, trạng thái giao hàng cuối cùng là leakage.

Nếu target có giá trị âm hoặc bằng 0, cần chọn metric và phép biến đổi phù hợp. Không log-transform target khi miền giá trị không dương nếu chưa xác định cách xử lý có ý nghĩa.

## 4. Bộ dữ liệu thực hành và giới hạn

Ví dụ trong bài sử dụng bộ Diabetes có sẵn trong scikit-learn. Bộ dữ liệu này có 442 quan sát, 10 đặc trưng đầu vào và một target số liên quan đến chỉ số tiến triển bệnh sau một năm. Dữ liệu phù hợp để minh họa quy trình hồi quy trên bộ dữ liệu nhỏ.

Đây là dữ liệu học tập, không phải công cụ chẩn đoán, tiên lượng lâm sàng hoặc căn cứ ra quyết định chăm sóc sức khỏe. Không suy rộng kết quả thực hành sang bệnh nhân hoặc hệ thống y tế thực tế.

Trong dự án thật, thay bộ dữ liệu ví dụ bằng dữ liệu đã được phép sử dụng và ghi lại:

- Nguồn, phiên bản và thời điểm trích xuất.
- Đơn vị của mỗi dòng và quy tắc loại trùng.
- Định nghĩa target và cách xử lý nhãn thiếu.
- Phạm vi thời gian, địa lý hoặc nhóm đối tượng.
- Những giới hạn quyền riêng tư và quyền truy cập.

## 5. Khảo sát dữ liệu trước khi huấn luyện

Trước khi fit mô hình, kiểm tra:

1. Số dòng, số cột và kiểu dữ liệu.
2. Missing values theo cột và theo nhóm quan sát.
3. Giá trị trùng lặp hoặc ID bị lặp ngoài dự kiến.
4. Phân phối target: min, max, mean, median và quantiles.
5. Phân phối đặc trưng số và danh mục.
6. Outliers và giá trị nằm ngoài miền hợp lệ.
7. Tương quan giữa các feature và giữa feature với target.
8. Thay đổi theo thời gian, địa điểm hoặc nguồn dữ liệu.

EDA giúp phát hiện lỗi và hình thành giả thuyết. Không được dùng toàn bộ dữ liệu test để quyết định cách xử lý feature rồi xem test như chưa từng được quan sát. Các quyết định học từ dữ liệu cần được thực hiện trên training data hoặc trong cross-validation.

## 6. Chia dữ liệu và xác định giao thức đánh giá

Với dữ liệu i.i.d. thông thường, có thể chia một lần thành development set và test set. Development set được dùng cho cross-validation, chọn mô hình và tuning. Test set được giữ riêng cho lần đánh giá cuối sau khi khóa lựa chọn.

Một giao thức minh họa:

| Phần dữ liệu | Tỷ lệ ví dụ | Mục đích |
|---|---:|---|
| Development | 80% | Cross-validation, chọn mô hình và tuning |
| Final test | 20% | Đánh giá một lần sau khi khóa quy trình |

Tỷ lệ không phải quy tắc bắt buộc. Với dữ liệu nhỏ, có thể dùng nested cross-validation hoặc một thiết kế đánh giá phù hợp hơn.

Nếu dữ liệu có cấu trúc, chọn cách chia theo cách dự đoán được sử dụng:

- Dữ liệu theo thời gian: train trên quá khứ, validation/test ở tương lai.
- Nhiều bản ghi cùng khách hàng hoặc thiết bị: dùng group split nếu mục tiêu là tổng quát hóa sang group mới.
- Nhiều địa điểm: giữ địa điểm riêng nếu cần đánh giá khả năng chuyển sang địa điểm chưa thấy.

Random split có thể tạo leakage khi các bản ghi liên quan nằm ở cả train và test.

## 7. Ngăn data leakage

Data leakage xảy ra khi thông tin không được phép biết tại thời điểm dự đoán ảnh hưởng đến quá trình học hoặc đánh giá. Những nguồn thường gặp:

- Fit imputer hoặc scaler trên toàn bộ dữ liệu trước khi chia fold.
- Feature selection dùng cả validation/test labels.
- Dùng target hoặc biến được tạo sau thời điểm dự đoán.
- Chia ngẫu nhiên các bản ghi của cùng thực thể vào train và test.
- Dùng dữ liệu tương lai để tạo rolling statistics cho dự đoán quá khứ.
- Tuning nhiều lần theo kết quả final test.

Đặt mọi bước preprocessing học từ dữ liệu vào Pipeline hoặc ColumnTransformer của scikit-learn. Khi cross-validation chạy, pipeline được fit lại trên training partition của từng fold.

## 8. Metric cho bài toán hồi quy

Không chọn metric chỉ vì thư viện cung cấp sẵn. Metric phải phản ánh loại sai số mà người dùng quan tâm.

**Mean Absolute Error (MAE)**

\[
MAE=\frac{1}{n}\sum_{i=1}^{n}|y_i-\hat y_i|.
\]

MAE cho biết sai số tuyệt đối trung bình theo cùng đơn vị với target. Nó ít nhạy với outliers hơn RMSE.

**Root Mean Squared Error (RMSE)**

\[
RMSE=\sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2}.
\]

RMSE phạt sai số lớn mạnh hơn do bình phương residual. Đây là lựa chọn phù hợp khi sai số lớn gây chi phí đặc biệt cao.

**Coefficient of determination (R²)**

\[
R^2=1-\frac{\sum_i(y_i-\hat y_i)^2}
{\sum_i(y_i-\bar y)^2}.
\]

R² so sánh mô hình với baseline dự đoán mean trên tập đang đánh giá. R² có thể âm nếu mô hình kém hơn baseline đó; không phải xác suất và không có nghĩa là tỷ lệ phần trăm dự đoán đúng.

## 9. Chọn metric chính theo chi phí sai số

Trước khi chạy, xác định primary metric và giải thích lý do:

| Bối cảnh | Metric thường hữu ích | Lưu ý |
|---|---|---|
| Sai số tuyệt đối có chi phí gần tuyến tính | MAE | Dễ diễn giải theo đơn vị target |
| Sai số rất lớn đặc biệt tốn kém | RMSE | Nhạy với outliers |
| Cần so với baseline mean | R² | Có thể âm trên dữ liệu mới |
| Cần xem sai số theo phân vị | Median absolute error hoặc quantile loss | Không thay thế phân tích phân phối lỗi |
| Target dương, so sánh sai số tương đối | MAPE hoặc metrics tương đối | Không ổn định khi target gần 0 |

MAPE có thể rất lớn hoặc không xác định khi target bằng 0; khi target gần 0, phần trăm sai số có thể gây hiểu nhầm. Với target có nhiều số 0 hoặc giá trị âm, hãy cân nhắc MAE, RMSE, quantile loss hoặc metric nghiệp vụ.

Không chọn primary metric sau khi xem mô hình nào thắng. Có thể báo nhiều metric, nhưng phải xác định metric chính trước.

## 10. Baseline trước mô hình phức tạp

Baseline cho biết mức hiệu năng có thể đạt được bằng một quy tắc đơn giản. Với hồi quy, DummyRegressor có thể dự đoán mean hoặc median của target trong training data.

Baseline giúp trả lời:

- Mô hình có học được tín hiệu tốt hơn quy tắc đơn giản không?
- Lợi ích có đủ lớn so với độ phức tạp và chi phí không?
- Có vấn đề dữ liệu hoặc metric khiến mô hình phức tạp không vượt baseline?

Nếu mô hình không vượt baseline ổn định, cần xem lại target, feature, cách chia dữ liệu và chất lượng nhãn trước khi tăng độ phức tạp.

## 11. Hồi quy tuyến tính

Hồi quy tuyến tính mô hình hóa target như tổng có trọng số của các feature:

\[
\hat y=\beta_0+\beta_1x_1+\cdots+\beta_px_p.
\]

Các hệ số được ước lượng bằng cách tối thiểu hóa tổng bình phương residual trong ordinary least squares:

\[
\min_{\beta_0,\ldots,\beta_p}
\sum_{i=1}^{n}(y_i-\hat y_i)^2.
\]

Ưu điểm:

- Dễ huấn luyện và dự đoán.
- Hệ số giúp mô tả quan hệ tuyến tính có điều kiện giữa feature và target.
- Là baseline mạnh khi quan hệ gần tuyến tính.
- Ít tốn tài nguyên và thường dễ triển khai.

Giới hạn:

- Quan hệ phi tuyến cần được biểu diễn bằng biến đổi hoặc feature tương tác.
- Outliers có thể ảnh hưởng mạnh đến least squares.
- Multicollinearity làm hệ số kém ổn định.
- Ngoại suy xa vùng dữ liệu quan sát có thể không đáng tin.

StandardScaler thường hữu ích khi feature có thang đo rất khác nhau, nhất là khi dùng regularization như Ridge. Với OLS thuần, scaling không bắt buộc để dự đoán, nhưng giúp so sánh hệ số trên thang chuẩn hóa dễ hơn.

## 12. Random Forest Regressor

Random Forest huấn luyện nhiều decision tree trên các bootstrap samples và xem xét một tập con feature tại các lần chia. Dự đoán hồi quy thường là trung bình dự đoán của các cây:

\[
\hat y(x)=\frac{1}{T}\sum_{t=1}^{T}h_t(x),
\]

trong đó T là số cây và h_t là dự đoán của cây t.

Ưu điểm:

- Học được quan hệ phi tuyến và tương tác feature mà không cần chỉ định dạng hàm trước.
- Ít nhạy với scaling đơn vị của feature.
- Trung bình nhiều cây thường giảm variance so với một cây đơn lẻ.
- Có thể cung cấp impurity-based feature importance để khảo sát sơ bộ.

Giới hạn:

- Model lớn có thể tốn RAM và thời gian inference.
- Dự đoán thường khó ngoại suy xu hướng tuyến tính vượt xa miền train.
- Feature importance impurity có thể thiên lệch về feature có nhiều điểm chia hoặc nhiều mức.
- Cây sâu có thể học nhiễu; cần kiểm soát min_samples_leaf, max_depth và các tham số khác.

Các tham số đáng khảo sát gồm n_estimators, max_depth, min_samples_leaf, max_features và max_samples. Tăng số cây thường làm kết quả ổn định hơn đến một mức nào đó nhưng làm tăng chi phí.

## 13. Boosting cho hồi quy

Boosting xây dựng các weak learners tuần tự. Mỗi bước bổ sung một learner để cải thiện objective hiện tại. Với gradient boosting, hướng cập nhật được xác định từ gradient âm của loss theo dự đoán hiện tại; trong trường hợp squared error, điều này tương ứng với việc học từ residual.

Một cách viết khái quát:

\[
F_m(x)=F_{m-1}(x)+\eta h_m(x),
\]

trong đó h_m là learner mới và \(\eta\) là learning rate.

Ưu điểm:

- Có thể học quan hệ phi tuyến và tương tác phức tạp.
- Thường đạt hiệu năng tốt trên dữ liệu bảng.
- Có nhiều tham số để kiểm soát độ phức tạp và tốc độ học.

Giới hạn:

- Nhạy với lựa chọn hyperparameter hơn baseline tuyến tính.
- Quá nhiều cây hoặc cây quá sâu có thể overfit.
- Huấn luyện tuần tự thường khó song song hóa hoàn toàn như Random Forest.
- Phải kiểm soát learning rate, số estimator, độ sâu cây và regularization.

Trong bài thực hành, dùng GradientBoostingRegressor để minh họa boosting cổ điển. Các thư viện cũng có HistGradientBoosting, XGBoost, LightGBM và CatBoost; mỗi công cụ có đặc điểm, dependency và cách xử lý dữ liệu riêng.

## 14. So sánh ba họ mô hình

| Tiêu chí | Linear Regression | Random Forest | Gradient Boosting |
|---|---|---|---|
| Quan hệ học được | Tuyến tính theo feature đã tạo | Phi tuyến, tương tác qua cây | Phi tuyến, cập nhật tuần tự |
| Scaling feature | Có thể hữu ích | Thường không cần | Thường không cần với cây |
| Ngoại suy | Theo dạng tuyến tính đã fit | Thường yếu ngoài miền train | Thường hạn chế ngoài miền train |
| Diễn giải | Hệ số tương đối trực tiếp | Cần công cụ giải thích bổ sung | Cần công cụ giải thích bổ sung |
| Tuning | Ít tham số | Vừa phải | Nhạy với learning rate và cây |
| Chi phí | Thấp | Có thể cao khi nhiều cây | Huấn luyện tuần tự, có thể tốn thời gian |

Không kết luận mô hình nào tốt nhất chỉ từ lý thuyết. Chọn bằng thí nghiệm đúng thiết kế và xem xét điều kiện triển khai.

## 15. Tiền xử lý và pipeline

Tiền xử lý phụ thuộc loại feature:

- Feature số: imputation, scaling nếu cần.
- Feature danh mục: imputation và one-hot encoding hoặc encoding phù hợp.
- Feature thời gian: tạo biến lịch, độ trễ và rolling features chỉ từ dữ liệu quá khứ.
- Feature văn bản: vectorization fit trên training fold.

Linear Regression thường cần xử lý biến danh mục và scale nếu so sánh hệ số. Random Forest và Gradient Boosting dựa trên cây thường không cần chuẩn hóa thang đo, nhưng vẫn cần xử lý missing values tùy estimator và phiên bản thư viện.

Không dùng một pipeline preprocessing giống hệt cho mọi model nếu điều đó làm sai đặc tính thuật toán. Có thể dùng pipeline riêng cho từng model, nhưng cùng một nguyên tắc: fit preprocessing chỉ trên training partition và đánh giá trên cùng fold.

## 16. Thiết kế thí nghiệm công bằng

Để so sánh mô hình có ý nghĩa:

1. Dùng cùng dữ liệu và cùng định nghĩa target.
2. Dùng cùng train/validation/test partitions.
3. Dùng cùng splitter và fold indices trong cross-validation.
4. Dùng cùng primary metric.
5. Đặt ngân sách tuning hợp lý và ghi lại.
6. Không dùng final test để chọn hyperparameter hoặc feature.
7. Ghi seed, phiên bản thư viện, cấu hình và thời gian chạy.
8. Lưu mọi kết quả, kể cả run thất bại và lý do.

Nếu mỗi model được tuning với ngân sách rất khác nhau, kết quả phản ánh cả thuật toán lẫn mức độ đầu tư tìm kiếm. Cần ghi rõ điều đó trong báo cáo.

## 17. Cross-validation và độ ổn định

K-fold cross-validation đánh giá mô hình trên nhiều partition validation. Với regression i.i.d., KFold có shuffle có thể phù hợp. Nếu dữ liệu có group hoặc thời gian, hãy dùng splitter tương ứng.

Có thể báo:

- Mean và standard deviation của fold scores.
- Median và IQR nếu phân phối lệch.
- Kết quả từng fold.
- Chênh lệch paired giữa các model trên cùng fold.

Các fold không độc lập hoàn toàn vì training sets chồng lấp. Do đó, không mặc định xem SD chia căn bậc hai K là standard error hợp lệ hoặc dùng paired t-test chuẩn trên fold scores mà bỏ qua dependence.

Khi so sánh hai mô hình, hãy dùng cùng fold indices và tính chênh lệch metric theo từng fold. Báo mean hoặc median của paired differences và mức biến động. Nếu cần khoảng tin cậy cho sai số trên các quan sát, có thể bootstrap theo đơn vị độc lập phù hợp; với dữ liệu theo khách hàng hoặc thời gian, resample theo group hoặc block. Không xem từng fold như một mẫu độc lập chỉ vì có nhiều score.

## 18. Tuning hyperparameter mà không rò rỉ test

Hyperparameter được chọn bằng cross-validation trên development data. Ví dụ:

- Linear Regression: ít tham số; có thể dùng Ridge làm mô hình tuyến tính regularized để mở rộng.
- Random Forest: max_depth, min_samples_leaf, max_features, n_estimators.
- Gradient Boosting: n_estimators, learning_rate, max_depth, min_samples_leaf và loss.

Có thể dùng GridSearchCV hoặc RandomizedSearchCV với pipeline. Nếu cần ước lượng hiệu năng của cả quy trình tuning, nested CV là lựa chọn phù hợp. Nếu đã giữ một final test độc lập, chỉ đánh giá trên test sau khi chọn mô hình và khóa cấu hình.

Không liên tục xem test score rồi thay đổi model. Hành động đó biến test thành validation và làm mất vai trò đánh giá cuối.

## 19. Ví dụ Python: tải dữ liệu và định nghĩa mô hình

Ví dụ dùng bộ Diabetes tích hợp sẵn trong scikit-learn, không cần tải từ mạng. Bộ dữ liệu có quy mô nhỏ và chỉ nhằm minh họa kỹ thuật.

~~~python
import pandas as pd

from sklearn.datasets import load_diabetes
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

dataset = load_diabetes()
X = pd.DataFrame(dataset.data, columns=dataset.feature_names)
y = pd.Series(dataset.target, name="target")

models = {
    "dummy_median": DummyRegressor(strategy="median"),
    "linear_regression": make_pipeline(
        StandardScaler(),
        LinearRegression(),
    ),
    "random_forest": RandomForestRegressor(
        n_estimators=400,
        min_samples_leaf=2,
        max_features=1.0,
        random_state=42,
        n_jobs=-1,
    ),
    "gradient_boosting": GradientBoostingRegressor(
        n_estimators=200,
        learning_rate=0.05,
        max_depth=2,
        min_samples_leaf=3,
        loss="squared_error",
        random_state=42,
    ),
}

print("Rows:", len(X))
print("Features:", list(X.columns))
~~~

Baseline median là một lựa chọn đơn giản. Có thể thử thêm DummyRegressor với strategy="mean" để kiểm tra ảnh hưởng của cách dự đoán hằng số. Mọi estimator được khai báo riêng để mỗi mô hình có preprocessing phù hợp.

## 20. Ví dụ Python: cross-validation trên development data

Đoạn code sau chia final test trước, sau đó so sánh mô hình bằng cùng KFold trên development set. Test không được dùng trong bước này.

~~~python
import pandas as pd

from sklearn.model_selection import train_test_split, KFold, cross_validate

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=2025,
)

cv = KFold(
    n_splits=5,
    shuffle=True,
    random_state=2025,
)

scoring = {
    "mae": "neg_mean_absolute_error",
    "rmse": "neg_root_mean_squared_error",
    "r2": "r2",
}

rows = []
fold_mae = {}
for model_name, estimator in models.items():
    scores = cross_validate(
        estimator,
        X_train,
        y_train,
        cv=cv,
        scoring=scoring,
        return_train_score=True,
        n_jobs=1,
    )
    rows.append({
        "model": model_name,
        "cv_mae_mean": -scores["test_mae"].mean(),
        "cv_mae_sd": scores["test_mae"].std(ddof=1),
        "cv_rmse_mean": -scores["test_rmse"].mean(),
        "cv_r2_mean": scores["test_r2"].mean(),
        "train_mae_mean": -scores["train_mae"].mean(),
    })
    fold_mae[model_name] = -scores["test_mae"]

cv_results = pd.DataFrame(rows).sort_values("cv_mae_mean")
print(cv_results.to_string(index=False))

fold_mae_table = pd.DataFrame(fold_mae)
fold_mae_table.index = fold_mae_table.index + 1
fold_mae_table.index.name = "fold"
fold_mae_table["rf_minus_linear"] = (
    fold_mae_table["random_forest"] - fold_mae_table["linear_regression"]
)
fold_mae_table["boost_minus_rf"] = (
    fold_mae_table["gradient_boosting"] - fold_mae_table["random_forest"]
)
print(fold_mae_table)
~~~

Scikit-learn dùng dấu âm cho loss trong scoring để thống nhất quy tắc score càng lớn càng tốt. Vì vậy code đổi dấu neg_mean_absolute_error và neg_root_mean_squared_error khi trình bày MAE/RMSE. Bảng paired fold MAE dùng cùng KFold object với random_state cố định; hiệu số âm nghĩa là mô hình đứng trước trong phép trừ có MAE thấp hơn. Các fold vẫn phụ thuộc do training sets chồng lấp, nên đây là mô tả theo cặp chứ không phải cơ sở để dùng kiểm định độc lập trên năm fold. Bảng kết quả là ví dụ cấu trúc báo cáo; không điền trước một mô hình thắng khi chưa chạy trên môi trường thực tế.

## 21. Ví dụ Python: khóa mô hình và đánh giá final test

Sau khi xem cross-validation, chọn mô hình theo primary metric và các ràng buộc đã xác định trước. Fit lại trên toàn bộ development data rồi đánh giá final test một lần.

~~~python
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# Chọn sau khi xem cv_results và cân nhắc chi phí/độ ổn định.
selected_model_name = cv_results.iloc[0]["model"]
final_model = models[selected_model_name]

final_model.fit(X_train, y_train)
test_prediction = final_model.predict(X_test)

test_mae = mean_absolute_error(y_test, test_prediction)
test_rmse = mean_squared_error(y_test, test_prediction) ** 0.5
test_r2 = r2_score(y_test, test_prediction)

print("Selected model:", selected_model_name)
print("Final test MAE:", test_mae)
print("Final test RMSE:", test_rmse)
print("Final test R2:", test_r2)
~~~

Trong một dự án có tuning, selected_model_name phải đến từ quy trình validation hoặc search đã định trước. Nếu dùng final test để quyết định chọn model rồi tiếp tục sửa mô hình, test không còn là đánh giá cuối độc lập.

## 22. Phân tích residual và lỗi theo nhóm

Residual của quan sát i:

\[
e_i=y_i-\hat y_i.
\]

Residual dương nghĩa là mô hình dự đoán thấp hơn thực tế; residual âm nghĩa là dự đoán cao hơn thực tế.

Hãy kiểm tra:

- Residual theo fitted values: có dạng cong hoặc hình phễu không?
- Residual theo target: sai số có tăng theo quy mô target không?
- Residual theo feature: có nhóm mà mô hình thường dự đoán lệch không?
- Phân phối residual: có outliers hoặc đuôi dài không?
- MAE/RMSE theo nhóm: nhóm nào chịu sai số lớn hơn?

Linear Regression có thể cho thấy pattern phi tuyến hoặc phương sai thay đổi qua residual plots. Tree ensembles có thể giảm một số pattern nhưng vẫn có thể sai lệch ở vùng dữ liệu hiếm hoặc target cực trị.

Không loại outliers chỉ để cải thiện metric. Trước hết xác định đó là lỗi dữ liệu, trường hợp hiếm nhưng hợp lệ hay phần quan trọng của bài toán.

## 23. Diễn giải mô hình và kiểm tra khả năng khái quát hóa

Với Linear Regression, xem hệ số cùng đơn vị hoặc hệ số chuẩn hóa, nhưng nhớ rằng hệ số không tự động chứng minh quan hệ nhân quả. Multicollinearity có thể làm hệ số thay đổi đáng kể.

Với Random Forest và boosting:

- Impurity-based importance chỉ là tín hiệu sơ bộ.
- Permutation importance đo mức giảm chất lượng khi xáo trộn một feature trên tập đánh giá được chọn.
- Partial dependence hoặc ICE có thể giúp khảo sát quan hệ dự đoán, nhưng cần thận trọng khi feature tương quan.
- SHAP có thể phân rã đóng góp dự đoán theo một quy ước, nhưng không chứng minh quan hệ nhân quả.

Đánh giá khả năng khái quát hóa theo đúng kịch bản: thời gian tương lai, group mới, khu vực mới hoặc phân phối mới. Random split tốt không đảm bảo mô hình hoạt động tốt trong các bối cảnh này.

## 24. Chọn mô hình và viết báo cáo dự án

Không chọn model chỉ vì MAE nhỏ nhất ở chữ số cuối. Cân nhắc:

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Hiệu năng | MAE/RMSE/R² trên validation và final test là bao nhiêu? |
| Độ ổn định | Metric biến động thế nào giữa các folds? |
| Sai số lớn | Mô hình có lỗi nghiêm trọng ở một số vùng target không? |
| Diễn giải | Có cần giải thích hệ số hoặc từng dự đoán không? |
| Ngoại suy | Mô hình có gặp feature/target ngoài miền train không? |
| Chi phí | Fit time, inference latency, RAM và kích thước model? |
| Vận hành | Có thể tái lập, giám sát và cập nhật không? |

Một báo cáo dự án cần có:

1. Câu hỏi nghiệp vụ, target, đơn vị và thời điểm dự đoán.
2. Nguồn dữ liệu, phiên bản, EDA và giới hạn.
3. Chiến lược split và lý do chọn splitter.
4. Baseline và cấu hình của từng model.
5. Primary metric, secondary metrics và kết quả từng fold.
6. Mean/SD hoặc median/IQR, cùng paired differences nếu so sánh theo cặp.
7. Kết quả final test sau khi khóa lựa chọn.
8. Residual analysis, lỗi theo nhóm và giới hạn.
9. Chi phí triển khai và khuyến nghị sử dụng.

## 25. Bài tập, đáp án và checklist

Các con số trong bài tập là **giả định để luyện tập**, không phải kết quả chạy trên bộ Diabetes hay dữ liệu sản xuất.

### Bài A — Chọn metric

Một hệ thống dự đoán nhu cầu. Sai số lớn gấp đôi có chi phí lớn hơn đáng kể so với hai sai số nhỏ cộng lại.

1. MAE hay RMSE có thể phù hợp hơn làm primary metric?
2. Vì sao vẫn nên báo thêm MAE?
3. Nếu target có nhiều giá trị bằng 0, có nên dùng MAPE làm metric chính không?

### Bài B — Đọc kết quả cross-validation

Hai mô hình có kết quả MAE qua 5 folds:

- Linear Regression: [42, 39, 41, 44, 40].
- Random Forest: [38, 45, 37, 43, 39].

1. Tính mean MAE của từng mô hình.
2. Mô hình nào có mean thấp hơn?
3. Vì sao cần xem paired differences và độ phân tán thay vì chỉ chọn mean thấp hơn?

### Bài C — Phát hiện leakage

Một nhóm chuẩn hóa toàn bộ dữ liệu trước khi chạy 5-fold CV, sau đó dùng kết quả CV để báo cáo.

1. Vấn đề nằm ở đâu?
2. Pipeline giải quyết điều gì?
3. Final test nên được sử dụng khi nào?

### Bài D — Chọn splitter

Một dataset có nhiều bản ghi của cùng cửa hàng theo ngày. Mục tiêu là dự đoán doanh số tuần tới tại các cửa hàng hiện có.

1. Random KFold có thể làm sai lệch đánh giá như thế nào?
2. Cần giữ thứ tự thời gian ra sao?
3. Nếu mục tiêu đổi thành dự đoán cho cửa hàng hoàn toàn mới, split cần thay đổi thế nào?

### Bài E — Phân tích residual

Residual plot của Linear Regression có hình cong rõ rệt. Random Forest giảm MAE nhưng sai số vẫn lớn ở vùng target cao.

1. Pattern cong gợi ý điều gì?
2. Vì sao Random Forest vẫn có thể sai ở target cực trị?
3. Cần kiểm tra gì trước khi kết luận Random Forest phù hợp hơn?

### Bài F — Chọn mô hình theo ràng buộc

Linear Regression có MAE 12, Random Forest có MAE 10, Gradient Boosting có MAE 9,8. Tuy nhiên boosting có inference latency cao gấp ba và chênh lệch MAE so với Random Forest rất nhỏ.

1. Có nhất thiết chọn boosting không?
2. Cần thêm thông tin nào trước quyết định?
3. Làm sao giải thích trade-off trong báo cáo?

### Gợi ý đáp án

**Bài A.**

1. RMSE có thể phù hợp hơn vì phạt sai số lớn mạnh hơn.
2. MAE vẫn cho biết sai số tuyệt đối trung bình theo đơn vị nhu cầu, dễ diễn giải với người dùng.
3. Không nên dùng MAPE làm metric chính khi target có nhiều giá trị 0; cần metric khác hoặc một định nghĩa tương đối phù hợp.

**Bài B.**

1. Linear Regression mean = (42 + 39 + 41 + 44 + 40) / 5 = 41,2. Random Forest mean = (38 + 45 + 37 + 43 + 39) / 5 = 40,4.
2. Random Forest có mean MAE thấp hơn 0,8 đơn vị.
3. Kết quả theo fold cho thấy mô hình nào ổn định và liệu lợi ích có nhất quán trên cùng split. Các folds phụ thuộc, vì vậy không tự động dùng kiểm định độc lập trên năm điểm.

**Bài C.**

1. Scaler đã học mean và variance từ cả validation folds trước khi đánh giá, nên thông tin validation ảnh hưởng preprocessing.
2. Pipeline fit scaler riêng trên training partition của mỗi fold rồi transform validation partition.
3. Final test chỉ dùng sau khi quy trình và lựa chọn model đã khóa.

**Bài D.**

1. Cùng cửa hàng hoặc ngày tương lai có thể xuất hiện trong train và validation, làm đánh giá lạc quan so với dự đoán tuần tới.
2. Dùng rolling-origin hoặc time-based split: train trên quá khứ, validation trên khoảng thời gian sau đó.
3. Giữ toàn bộ cửa hàng ở một partition bằng group split, đồng thời cân nhắc cutoff thời gian nếu có drift.

**Bài E.**

1. Quan hệ giữa feature và target có thể phi tuyến hoặc thiếu biến đổi/interaction trong Linear Regression.
2. Cây thường dự đoán trong miền giá trị học được và vùng target cực trị có ít mẫu, nên dự đoán bị kéo về vùng trung tâm.
3. Kiểm tra cùng split, residual theo nhóm, outliers, target distribution, độ ổn định CV, leakage và chi phí.

**Bài F.**

1. Không. Random Forest có thể là lựa chọn hợp lý nếu hiệu năng gần tương đương và latency quan trọng.
2. Cần xem độ biến động CV, uncertainty của chênh lệch, throughput, RAM, chi phí vận hành và mức sai số nghiệp vụ chấp nhận.
3. Báo hiệu năng cùng chi phí và nêu rõ lý do chọn trade-off, không chỉ nêu thứ hạng metric.

### Checklist

**Bài toán và dữ liệu**

- [ ] Target, đơn vị, thời điểm dự đoán và đơn vị quan sát được định nghĩa.
- [ ] Đã kiểm tra missing values, duplicates, outliers và target distribution.
- [ ] Split phản ánh group/time structure của triển khai.
- [ ] Final test được giữ riêng.

**Mô hình và thí nghiệm**

- [ ] Có DummyRegressor baseline.
- [ ] Có Linear Regression, Random Forest và boosting.
- [ ] Preprocessing nằm trong pipeline và không leakage.
- [ ] Các model dùng cùng folds và primary metric.
- [ ] Hyperparameter được chọn trên development data.
- [ ] Lưu seed, config, package versions và kết quả từng fold.

**Đánh giá và báo cáo**

- [ ] Báo MAE, RMSE và R² với cách diễn giải đúng.
- [ ] Báo mean cùng SD hoặc median cùng IQR qua folds.
- [ ] Phân tích residual và lỗi theo nhóm.
- [ ] So sánh effect thực tế với chi phí triển khai.
- [ ] Final test chỉ được đánh giá sau khi khóa model.
- [ ] Nêu rõ giới hạn dữ liệu và khả năng khái quát hóa.

Kết luận của dự án không phải là một thuật toán luôn thắng. Hồi quy tuyến tính là mốc đơn giản, Random Forest là lựa chọn cây theo bagging, còn boosting là lựa chọn học tuần tự. Thí nghiệm được thiết kế đúng, metric gắn với chi phí và phân tích residual sẽ cho biết mô hình nào phù hợp với bài toán cụ thể.
