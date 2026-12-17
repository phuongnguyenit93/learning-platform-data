# Embedded selection từ regularization và mô hình cây

Một bộ dữ liệu có thể chứa hàng trăm đặc trưng: số phiên học, số ngày hoạt động, loại khóa học, mức độ hoàn thành, thời gian tương tác, các biến được mã hóa từ danh mục và nhiều phép kết hợp khác. Đưa tất cả vào mô hình không phải lúc nào cũng tốt. Một số đặc trưng dư thừa, nhiễu, khó thu thập hoặc chỉ hữu ích do rò rỉ dữ liệu. **Feature selection (chọn đặc trưng)** giúp xác định tập biến đầu vào có ích cho mục tiêu dự đoán, giảm độ phức tạp và hỗ trợ giải thích mô hình.

**Embedded feature selection** là cách lựa chọn đặc trưng gắn với quá trình học của mô hình. Với **regularization**, hàm mục tiêu phạt độ lớn hệ số để một số hệ số có thể về đúng 0. Với **mô hình cây**, thuật toán tự chọn biến và ngưỡng khi xây các nhánh; các đặc trưng không đóng góp vào những lần chia có thể không được sử dụng. Ta có thể khai thác thông tin này để tạo tập đặc trưng gọn hơn.

Trong module **AI_MACHINE_LEARNING**, embedded selection nối bước xây dựng đặc trưng với huấn luyện và so sánh mô hình học máy cổ điển. Bài học tập trung vào hai nhóm phương pháp: **L1/Lasso và Elastic Net** cho mô hình có hệ số, cùng **Decision Tree/Random Forest** cho quan hệ phi tuyến và tương tác. Chất lượng lựa chọn phải được đánh giá trên dữ liệu chưa dùng để fit, theo đúng cách chia tập và bối cảnh thời điểm dự đoán.

Sau bài học, bạn có thể:

- Giải thích embedded selection và phân biệt nó với filter và wrapper methods.
- Hiểu L1, L2, Lasso và Elastic Net; giải thích vì sao L1 có thể tạo hệ số bằng 0.
- Thiết kế pipeline chuẩn hóa, mã hóa và chọn đặc trưng bằng Logistic Regression/Lasso.
- Sử dụng cấu trúc cây, impurity-based importance và SelectFromModel để chọn biến.
- Nhận biết ảnh hưởng của thang đo, đặc trưng tương quan, cardinality, mất cân bằng lớp và ngưỡng lựa chọn.
- Đặt bước chọn đặc trưng bên trong cross-validation để tránh leakage.
- Đánh giá độ ổn định của tập đặc trưng, chất lượng dự đoán và chi phí triển khai.

## 1. Feature selection và ba cách tiếp cận

Chọn đặc trưng nhằm giữ lại các biến phù hợp với câu hỏi dự đoán. Ví dụ, dự đoán học viên có hoàn thành bài trong tuần tới có thể dùng số phiên trong 7 ngày trước, số ngày từ lần nộp gần nhất, loại khóa học và tỷ lệ bài đã nộp. Một mã định danh duy nhất hoặc một cột được cập nhật sau khi kết quả xảy ra có thể làm mô hình học sai.

Ba nhóm cách tiếp cận phổ biến:

| Phương pháp | Cách lựa chọn | Ví dụ | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **Filter** | Chấm điểm đặc trưng trước khi fit mô hình cuối | Variance threshold, tương quan, mutual information, chi-square | Nhanh, nhưng thường không xét đầy đủ tương tác theo mô hình |
| **Wrapper** | Thử các tập con bằng cách huấn luyện và đánh giá mô hình | Sequential forward selection, backward elimination, RFE | Có thể tốn nhiều lần huấn luyện và dễ overfit validation nếu không kiểm soát |
| **Embedded** | Việc chọn biến gắn với quá trình học của mô hình | L1/Lasso, cây quyết định, Random Forest | Phụ thuộc giả định, hàm mục tiêu và cấu trúc của estimator |

### 1.1. Embedded selection diễn ra ở đâu?

Với L1, mô hình tối ưu hàm mất mát có thêm hình phạt tổng trị tuyệt đối của hệ số. Các hệ số không giúp giảm lỗi đủ nhiều có thể bị đẩy về đúng 0. Việc lựa chọn xuất hiện **ngay trong bài toán tối ưu**.

Với cây quyết định, ở mỗi nút, thuật toán tìm đặc trưng và ngưỡng chia để cải thiện tiêu chí như giảm Gini, entropy hoặc MSE. Cây chỉ dùng những đặc trưng được chọn trong các nhánh thực tế. Với Random Forest, quá trình này lặp lại trên nhiều cây và các mẫu/đặc trưng ngẫu nhiên.

Một bước lấy feature_importances_ rồi đặt ngưỡng để bỏ cột là **khai thác thông tin từ mô hình cây đã fit**. Nó thường được gọi là model-based/embedded selection, nhưng cần phân biệt: việc chia nhánh nằm trong quá trình học cây; quyết định ngưỡng giữ/bỏ đặc trưng thường được thực hiện sau khi cây đã fit. Ngưỡng đó vẫn phải được chọn trong quy trình validation, không dựa trên test cuối.

### 1.2. Chọn đặc trưng không đồng nghĩa với tạo đặc trưng

- **Feature engineering:** tạo hoặc biến đổi biến đầu vào từ dữ liệu gốc.
- **Feature selection:** quyết định biến nào được đưa vào mô hình.
- **Dimensionality reduction:** biến đổi tập biến thành không gian mới ít chiều hơn, ví dụ PCA; các thành phần mới thường là tổ hợp của nhiều biến cũ, không phải chỉ giữ lại một số cột nguyên gốc.

Một pipeline thực tế có thể làm cả ba, nhưng mỗi bước có mục đích và nguy cơ leakage riêng.

## 2. Regularization: kiểm soát độ phức tạp của mô hình

Xét mô hình tuyến tính:

\[
\hat y = \beta_0+\sum_{j=1}^{p}\beta_j x_j.
\]

Trong đó `p` là số đặc trưng, \(\beta_j\) là hệ số của đặc trưng `j`. Khi số biến lớn hoặc các biến tương quan mạnh, mô hình có thể tạo hệ số không ổn định và dự đoán quá khớp. **Regularization** thêm hình phạt vào hàm mục tiêu để kiểm soát độ lớn hệ số.

Một dạng tổng quát:

\[
\min_{\boldsymbol{\beta}}\quad
\frac{1}{n}\sum_{i=1}^{n}
L\left(y_i,\hat y_i\right)
+\lambda\,\Omega(\boldsymbol{\beta}).
\]

- Thành phần đầu đo lỗi dự đoán trên dữ liệu huấn luyện.
- \(\Omega\) là hàm phạt độ phức tạp.
- \(\lambda\ge0\) điều khiển mức regularization.

\(\lambda\) nhỏ thường cho mô hình linh hoạt hơn; \(\lambda\) lớn phạt mạnh hơn. Nếu phạt quá mạnh, mô hình có thể underfit. Nếu phạt quá yếu, mô hình có thể giữ nhiều hệ số/quan hệ nhiễu.

### 2.1. L1: phạt tổng trị tuyệt đối

L1 dùng:

\[
\Omega_{L1}(\boldsymbol{\beta})
=\sum_{j=1}^{p}|\beta_j|
=\|\boldsymbol{\beta}\|_1.
\]

Với hồi quy tuyến tính, đây là ý tưởng của **Lasso**. Với phân loại logistic, ta có logistic regression kèm L1 penalty.

L1 có đặc tính quan trọng: nghiệm tối ưu có thể đặt **một số hệ số đúng bằng 0**. Những đặc trưng tương ứng không đóng góp trực tiếp vào dự đoán của mô hình tuyến tính đã fit. Vì vậy L1 có thể thực hiện regularization và selection cùng lúc.

Trực giác hình học: miền ràng buộc L1 có các góc nằm trên các trục tọa độ; nghiệm tối ưu thường chạm vào góc, khiến một số tọa độ bằng 0. Đây là lý do L1 tạo nghiệm thưa (*sparse solution*).

### 2.2. L2: phạt bình phương hệ số

L2 dùng:

\[
\Omega_{L2}(\boldsymbol{\beta})
=\sum_{j=1}^{p}\beta_j^2
=\|\boldsymbol{\beta}\|_2^2.
\]

Với hồi quy tuyến tính, phương pháp này là **Ridge regression**. L2 thường kéo hệ số về gần 0 nhưng **không thường tạo hệ số chính xác bằng 0**. Do đó Ridge là regularization, không phải phương pháp selection thưa theo nghĩa trực tiếp.

Khi nhiều đặc trưng tương quan, L2 thường chia sẻ hệ số giữa chúng và có thể ổn định hơn việc chỉ chọn một biến. Tuy vậy, nếu yêu cầu giảm số cột để tiết kiệm chi phí hoặc tăng khả năng giải thích, Ridge đơn thuần không tạo tập con nhỏ rõ ràng.

### 2.3. So sánh L1 và L2

| Thuộc tính | L1 | L2 |
| --- | --- | --- |
| Hình phạt | \(\sum|\beta_j|\) | \(\sum\beta_j^2\) |
| Hệ số chính xác bằng 0 | Có thể, thường tạo nghiệm thưa | Thường không |
| Tác động | Có thể loại một số biến | Co nhỏ nhiều hệ số |
| Đặc trưng tương quan | Có thể chọn một biến trong nhóm theo cách không ổn định | Có xu hướng chia hệ số giữa nhóm |
| Tính ổn định | Có thể thay đổi tập biến khi dữ liệu hơi đổi | Hệ số thường mượt hơn |
| Mục tiêu | Regularization và selection | Chủ yếu regularization |

L1 không tự biết biến nào có ý nghĩa nhân quả hoặc nghiệp vụ. Nó chọn biến giúp tối ưu mục tiêu dự đoán dưới hình phạt đã đặt, với dữ liệu và mô hình cụ thể.

## 3. Elastic Net: kết hợp L1 và L2

Khi các đặc trưng có tương quan cao, L1 có thể chọn một biến và loại các biến còn lại; thay đổi mẫu huấn luyện nhỏ có thể làm biến được chọn đổi khác. **Elastic Net** kết hợp L1 và L2:

\[
\Omega_{\mathrm{EN}}(\boldsymbol{\beta})
=\alpha\left[
\rho\|\boldsymbol{\beta}\|_1+
\frac{1-\rho}{2}\|\boldsymbol{\beta}\|_2^2
\right],
\]

với \(\alpha\ge0\) điều khiển mức phạt tổng thể và \(0\le\rho\le1\) điều khiển tỷ lệ L1/L2.

- \(\rho=1\): chỉ còn L1 (Lasso).
- \(\rho=0\): chỉ còn L2 theo dạng Ridge.
- \(0<\rho<1\): phối hợp hai loại phạt, có thể tạo nghiệm thưa và ổn định hơn khi có nhóm biến tương quan.

Elastic Net thường đáng thử khi nhiều biến đo các khía cạnh gần nhau, ví dụ `sessions_7d`, `sessions_14d`, `sessions_28d` hoặc nhiều thống kê của cùng một chuỗi hoạt động. Tuy nhiên, nó không bảo đảm giữ toàn bộ một nhóm tương quan; kết quả vẫn phụ thuộc dữ liệu, mức phạt và tỷ lệ trộn.

### 3.1. Tham số C trong Logistic Regression của scikit-learn

Trong `sklearn.linear_model.LogisticRegression`, tham số `C` là **nghịch đảo của cường độ regularization** theo quy ước API:

- `C` nhỏ → regularization mạnh hơn.
- `C` lớn → regularization yếu hơn.

Điều này ngược chiều với cách thường ký hiệu \(\lambda\) trong công thức phạt. Khi thử nghiệm, nên tìm `C` bằng cross-validation thay vì chọn chỉ dựa trên số hệ số bằng 0.

Với `solver="saga"`, scikit-learn hỗ trợ L1 và Elastic Net trong các cấu hình phù hợp. Cấu hình chính xác có thể phụ thuộc phiên bản thư viện; cần kiểm tra API của môi trường dự án trước khi cố định phiên bản.

## 4. Vì sao phải chuẩn hóa trước L1/Lasso?

Regularization tác động lên **độ lớn hệ số**, nên thang đo của đặc trưng ảnh hưởng trực tiếp đến mức phạt tương đối.

Giả sử:

- `sessions_7d` có giá trị trong khoảng 0–100.
- `age` trong khoảng 18–60.
- `completion_rate` trong khoảng 0–1.

Nếu không chuẩn hóa, thay đổi một đơn vị ở mỗi cột có ý nghĩa rất khác nhau. Mô hình có thể dùng hệ số nhỏ cho biến đo trên thang lớn và hệ số lớn cho biến đo trên thang nhỏ; L1/L2 sẽ phạt chúng theo trị số hệ số chứ không hiểu đơn vị nghiệp vụ.

Một quy trình thường dùng:

1. Chia train/validation/test trước.
2. Fit imputer trên train.
3. Fit scaler trên train.
4. Fit mô hình regularized trên dữ liệu đã biến đổi.
5. Áp dụng đúng imputer/scaler đã fit cho validation/test.

Với dữ liệu số, `StandardScaler` biến đổi theo:

\[
z_{ij}=\frac{x_{ij}-\mu_j}{\sigma_j}.
\]

Với dữ liệu phân loại, one-hot encoding tạo các biến 0/1. Cần cân nhắc cách scale dummy variables và ảnh hưởng của category hiếm; không nên tự động chuẩn hóa mọi cột bằng cùng một cách nếu điều đó làm nhóm hiếm bị phóng đại quá mức.

**Không fit scaler trên toàn bộ train+validation+test.** Việc học trung bình/độ lệch chuẩn từ validation/test làm rò rỉ thông tin của các tập đánh giá vào pipeline.

## 5. Ví dụ L1 Logistic Regression để chọn đặc trưng

Giả sử mục tiêu là dự đoán học viên có hoàn thành một hoạt động trong tuần tới (`completed_next_week`) hay không. Các đặc trưng đã được tạo đúng thời điểm dự đoán:

- Số phiên trong 7 và 28 ngày trước snapshot.
- Số ngày hoạt động.
- Số ngày từ lần nộp gần nhất.
- Tỷ lệ bài đã nộp.
- Gói học và cấp độ khóa học tại thời điểm dự đoán.

Ta dùng Logistic Regression L1. Các bước imputation, scale và one-hot encoding nằm trong pipeline để mỗi lần fit chỉ học thống kê từ phần train.

```python
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_features = [
    "sessions_7d",
    "sessions_28d",
    "active_days_28d",
    "recency_days",
    "submission_ratio",
]
categorical_features = [
    "plan_at_prediction",
    "course_level_at_prediction",
]

numeric_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(
        strategy="median",
        add_indicator=True,
    )),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(
        handle_unknown="ignore",
        drop="first",
    )),
])

preprocessor = ColumnTransformer(transformers=[
    ("numeric", numeric_pipeline, numeric_features),
    ("categorical", categorical_pipeline, categorical_features),
])

l1_model = Pipeline(steps=[
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(
        penalty="l1",
        solver="saga",
        C=0.1,
        max_iter=5000,
        random_state=42,
    )),
])

# Chỉ fit trên train; validation/test được transform bởi pipeline đã fit.
l1_model.fit(X_train, y_train)

transformed_names = (
    l1_model.named_steps["preprocess"].get_feature_names_out()
)
coefficients = l1_model.named_steps["classifier"].coef_

# Ví dụ phân loại nhị phân: một hàng hệ số.
coef_magnitude = np.abs(coefficients).mean(axis=0)
selected_mask = coef_magnitude > 1e-8

selected_features = transformed_names[selected_mask]
zeroed_features = transformed_names[~selected_mask]

print("Được giữ:", selected_features.tolist())
print("Hệ số bằng 0/gần 0:", zeroed_features.tolist())
```

### 5.1. Đọc kết quả

- `C=0.1` chỉ là giá trị minh họa, không phải cấu hình tối ưu mặc định.
- `penalty="l1"` yêu cầu solver hỗ trợ L1; ở ví dụ dùng `solver="saga"`.
- `max_iter=5000` tạo giới hạn lặp đủ rộng hơn cho một số bài toán nhưng không bảo đảm thuật toán đã hội tụ. Cần xem cảnh báo hội tụ và tăng/điều chỉnh nếu cần.
- `get_feature_names_out()` trả tên các cột sau preprocessing, có thể gồm tên biến số và các dummy category.
- `coef_` của mô hình đa lớp có nhiều hàng. Lấy trung bình trị tuyệt đối ở ví dụ chỉ là một quy tắc tổng hợp đơn giản; với bài toán đa lớp cần quyết định cách kết hợp hệ số theo lớp và mục tiêu.
- Hệ số bằng 0 nghĩa là biến không đóng góp trực tiếp trong mô hình đã fit theo cấu hình này; không chứng minh biến vô dụng trong mọi mô hình hoặc mọi quần thể.

`drop="first"` trong one-hot encoding tạo một nhóm tham chiếu cho mỗi biến phân loại, tránh mã hóa dư thừa trong một số mô hình tuyến tính. Nếu dùng cách mã hóa khác, cần diễn giải hệ số theo cấu trúc mã hóa tương ứng. Các biến category được chọn có thể chỉ là **một vài mức** của biến gốc; nếu muốn quyết định giữ/bỏ toàn bộ biến `plan_at_prediction`, cần tổng hợp theo nhóm hoặc dùng phương pháp group-aware.

### 5.2. Điều chỉnh C bằng cross-validation

Không nên chọn `C` dựa vào kết quả test. Ta có thể tìm cấu hình bằng validation/cross-validation bên trong train:

```python
from sklearn.model_selection import GridSearchCV, StratifiedKFold

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=l1_model,
    param_grid={
        "classifier__C": [0.01, 0.03, 0.1, 0.3, 1.0, 3.0],
    },
    scoring="roc_auc",
    cv=cv,
    n_jobs=-1,
    refit=True,
)

search.fit(X_train, y_train)

best_l1_pipeline = search.best_estimator_
print("C tốt nhất trong CV:", search.best_params_)
print("ROC-AUC CV:", search.best_score_)
```

`StratifiedKFold` duy trì tỷ lệ lớp tương đối trong từng fold, nhưng **không phù hợp mặc định cho mọi dữ liệu**. Nếu các snapshot lặp theo học viên hoặc dữ liệu theo thời gian, hãy dùng group/time-aware split phù hợp với mục tiêu triển khai. Đặc biệt, các bước tiền xử lý và lựa chọn hệ số phải được fit lại bên trong từng fold; pipeline giúp đảm bảo điều đó.

## 6. Lasso và Elastic Net cho hồi quy

Với mục tiêu liên tục, có thể dùng Lasso hoặc Elastic Net. Ví dụ dự báo thời lượng hoàn thành bài:

```python
import numpy as np
from sklearn.linear_model import ElasticNet
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

elastic_net = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("model", ElasticNet(
        alpha=0.05,
        l1_ratio=0.7,
        max_iter=10000,
        random_state=42,
    )),
])

elastic_net.fit(X_train_numeric, y_train_numeric)

weights = elastic_net.named_steps["model"].coef_
selected_mask = np.abs(weights) > 1e-8
selected_numeric = np.asarray(X_train_numeric.columns)[selected_mask]

print("Đặc trưng được giữ:", selected_numeric.tolist())
```

Với Elastic Net trong ví dụ:

- `alpha` điều khiển mức phạt tổng thể.
- `l1_ratio=0.7` đặt trọng số L1 là 70% và L2 là 30% theo quy ước của estimator.
- `l1_ratio=1` tương ứng Lasso; `l1_ratio=0` tương ứng Ridge trong công thức Elastic Net.
- `coef_` bằng 0 cho thấy một số biến bị loại khỏi phương trình tuyến tính đã fit.

`alpha=0.05` chỉ là giá trị minh họa. Nên tìm `alpha` và `l1_ratio` bằng CV, đánh giá theo metric hồi quy phù hợp như MAE, RMSE hoặc một metric gắn với chi phí nghiệp vụ. Nếu dữ liệu có outlier mạnh, MSE/RMSE có thể bị chi phối; cần cân nhắc metric và mô hình robust.

## 7. Lựa chọn đặc trưng bằng mô hình cây

### 7.1. Cây chọn đặc trưng như thế nào?

Một cây quyết định chia dữ liệu thành các nhánh dựa trên đặc trưng và ngưỡng. Với phân loại, tiêu chí thường là giảm impurity như Gini hoặc entropy; với hồi quy, tiêu chí có thể dựa trên giảm phương sai/MSE.

Ví dụ, cây có thể học:

- Nếu `sessions_7d < 2`, đi nhánh trái.
- Nếu `submission_ratio < 0.4`, tiếp tục chia.
- Nếu `plan_at_prediction` là một nhóm cụ thể, đi nhánh tương ứng.

Những đặc trưng được dùng để chia là những biến cây lựa chọn trong quá trình fit. Cây nông có thể dễ giải thích nhưng bỏ sót tương tác sâu; cây quá sâu có thể tạo nhiều nhánh chỉ phù hợp với một số ít bản ghi.

### 7.2. Regularization cho cây

Một số tham số giúp kiểm soát độ phức tạp:

| Tham số | Tác động | Nếu đặt quá cực đoan |
| --- | --- | --- |
| `max_depth` | Giới hạn độ sâu cây | Quá thấp: underfit; quá cao: dễ overfit |
| `min_samples_split` | Số mẫu tối thiểu để tách nút | Quá lớn: không chia được các nhóm hữu ích |
| `min_samples_leaf` | Số mẫu tối thiểu ở lá | Quá lớn: cây quá thô; quá nhỏ: lá dễ nhiễu |
| `max_features` | Số biến được xem xét khi tìm split | Quá ít: bỏ lỡ biến hữu ích; quá nhiều: tăng tương quan giữa cây trong ensemble |
| `ccp_alpha` | Mức phạt cho pruning theo độ phức tạp | Quá lớn: cây bị cắt mạnh |

Với Random Forest, mỗi cây thường được huấn luyện trên một mẫu bootstrap và một tập con đặc trưng ở các lần chia. Ensemble giúp giảm phương sai so với một cây đơn trong nhiều bài toán, nhưng không tự loại mọi nhiễu hoặc leakage.

### 7.3. Feature importance theo impurity

Với nhiều cây, `feature_importances_` thường tổng hợp mức giảm impurity có trọng số do mỗi biến tạo ra qua các lần chia, rồi chuẩn hóa tổng thành 1. Đây là **mean decrease in impurity (MDI)** trong nhiều estimator cây của scikit-learn.

Một cách đọc:

- Giá trị lớn: biến thường đóng góp vào các split làm giảm impurity đáng kể trong các cây đã fit.
- Giá trị 0: biến không được dùng trong các split của mô hình.
- Giá trị này **không phải hệ số**, không có dấu dương/âm và không phải mức tăng xác suất/đơn vị tác động.
- Tổng importance đã chuẩn hóa thường bằng 1; không có nghĩa 0,2 là “giải thích 20% nguyên nhân”.

### 7.4. Hạn chế của impurity-based importance

**Bias theo cardinality:** biến liên tục hoặc biến phân loại có rất nhiều mức có nhiều điểm/ngưỡng ứng viên để chia. Chúng có thể nhận importance cao ngay cả khi tín hiệu thực không mạnh.

**Đặc trưng tương quan:** nếu hai biến mang thông tin gần giống nhau, cây có thể chọn một trong hai ở các split. Importance bị chia sẻ hoặc một biến thay thế biến kia; biến có importance thấp không nhất thiết không có giá trị.

**Tác động theo cấu trúc cây:** importance phụ thuộc siêu tham số, mẫu huấn luyện, cách chia và ngẫu nhiên trong ensemble. Một tập importance từ một lần fit không phải kết luận phổ quát.

Do đó, không nên loại bỏ đặc trưng chỉ vì MDI thấp trong một mô hình duy nhất. Hãy kiểm tra bằng validation, các split khác, nhóm tương quan và hiểu biết nghiệp vụ.

### 7.5. Random Forest và SelectFromModel

Ví dụ phân loại với Random Forest:

```python
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import SelectFromModel
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
import numpy as np

tree_selector = SelectFromModel(
    estimator=RandomForestClassifier(
        n_estimators=400,
        min_samples_leaf=5,
        max_features="sqrt",
        class_weight="balanced_subsample",
        random_state=42,
        n_jobs=-1,
    ),
    threshold="median",
)

tree_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("select", tree_selector),
    ("scaler", StandardScaler()),
    ("model", LogisticRegression(max_iter=2000)),
])

tree_pipeline.fit(X_train_numeric, y_train)
selected_mask = (
    tree_pipeline.named_steps["select"].get_support()
)
selected_tree_features = np.asarray(
    X_train_numeric.columns
)[selected_mask]

print("Đặc trưng được chọn:", selected_tree_features.tolist())
```

Trong ví dụ, Random Forest học importance và `SelectFromModel` giữ những biến vượt ngưỡng median. Logistic Regression ở sau được fit trên tập đã chọn. Đây là một **quy trình model-based selection**: estimator cây cung cấp tín hiệu lựa chọn, estimator cuối học trên tập con.

`threshold="median"` là ngưỡng minh họa, không phải giá trị tối ưu phổ quát. Nếu nhiều biến có importance bằng 0, median có thể bằng 0 và các biến có importance dương sẽ được giữ; số biến cuối có thể nhiều hơn mong đợi. Có thể thử ngưỡng khác hoặc `max_features`, nhưng lựa chọn đó phải nằm trong CV.

Ví dụ trên dùng cột số đã được chuẩn bị. Với dữ liệu có cả cột phân loại, cần đặt `ColumnTransformer`/encoder trước selector trong cùng pipeline; khi đó phải lấy tên cột sau biến đổi để diễn giải kết quả. Không được fit encoder hoặc selector trên toàn bộ dữ liệu trước khi chia tập.

## 8. Permutation importance để kiểm tra lựa chọn

Permutation importance đo mức giảm hiệu năng khi **xáo trộn một đặc trưng** trên tập đánh giá:

1. Tính metric của mô hình trên validation.
2. Xáo trộn giá trị của một cột, giữ các cột khác.
3. Tính lại metric.
4. Mức giảm metric trung bình qua nhiều lần xáo trộn là importance theo phép thử đó.

Khác với MDI, permutation importance đánh giá ảnh hưởng tới metric trên tập đánh giá cụ thể. Nhưng đây **không phải embedded selection**; nó là công cụ đánh giá sau khi fit. Có thể dùng nó để kiểm tra các quyết định từ L1/cây.

Một ví dụ:

```python
import pandas as pd
from sklearn.inspection import permutation_importance

# fitted_model phải đã fit trên X_train và y_train.
# Chỉ dùng validation để phân tích, không dùng test cuối để chọn feature.
result = permutation_importance(
    fitted_model,
    X_valid,
    y_valid,
    scoring="roc_auc",
    n_repeats=20,
    random_state=42,
    n_jobs=-1,
)

importance = pd.DataFrame({
    "feature": X_valid.columns,
    "mean_drop": result.importances_mean,
    "std_drop": result.importances_std,
}).sort_values("mean_drop", ascending=False)

print(importance)
```

Nếu hai biến tương quan mạnh, xáo trộn riêng từng biến có thể chỉ giảm metric ít vì biến còn lại vẫn mang thông tin tương tự. Có thể xem xét permutation theo **nhóm đặc trưng tương quan** hoặc ablation nhóm. Với dữ liệu thời gian, xáo trộn ngẫu nhiên có thể phá cấu trúc chuỗi; cần chọn cách đánh giá tôn trọng cấu trúc thời gian và mục tiêu dự đoán.

## 9. Đặc trưng tương quan và chọn biến không ổn định

### 9.1. Vì sao L1 có thể chọn biến khác nhau?

Giả sử `sessions_7d` và `active_days_7d` gần như cùng mang thông tin về hoạt động gần đây. Khi fit trên một mẫu, L1 có thể giữ biến thứ nhất; khi đổi fold hoặc seed, nó có thể giữ biến thứ hai. Cả hai mô hình có thể có metric gần giống nhau.

Điều đó không nhất thiết là lỗi. Dữ liệu có thể không đủ thông tin để phân biệt đóng góp riêng của hai biến. Tuy nhiên, nếu cần giải thích hoặc triển khai ổn định, việc biến được chọn thay đổi liên tục là tín hiệu cần xem xét.

### 9.2. Elastic Net và nhóm biến tương quan

Thành phần L2 của Elastic Net có thể giúp các biến tương quan chia sẻ hệ số ổn định hơn so với L1 thuần trong nhiều tình huống. Nhưng nó không tự bảo đảm lựa chọn cả nhóm hoặc lựa chọn đúng biến theo ý nghĩa nghiệp vụ.

Nếu cần chọn/loại **cả nhóm** (ví dụ mọi dummy của một trường danh mục, mọi lag của một tín hiệu), hãy cân nhắc group lasso, sparse-group lasso hoặc một quy tắc nhóm được định nghĩa rõ. Các estimator chuẩn như `Lasso`/`LogisticRegression` L1 thường làm việc ở mức từng cột sau biến đổi, không tự hiểu các dummy thuộc cùng một trường gốc.

### 9.3. Đo độ ổn định lựa chọn

Có thể fit lại mô hình trên nhiều fold hoặc bootstrap và ghi tần suất mỗi feature được chọn:

\[
selection\_frequency_j
=\frac{\text{số lần feature }j\text{ được chọn}}
{\text{tổng số lần fit}}.
\]

Ví dụ một biến được chọn trong 9/10 lần có tần suất 0,9; biến khác chỉ được chọn 2/10 lần có tần suất 0,2. Đây là thước đo **độ ổn định theo quy trình thử nghiệm**, không phải xác suất biến có quan hệ nhân quả hoặc xác suất nó “đúng”.

Cần dùng cùng quy trình tiền xử lý, cùng chiến lược split và cùng tiêu chí chọn qua các lần lặp. Nếu thử nhiều cấu hình trên cùng validation rồi báo tần suất như thể hoàn toàn độc lập, độ ổn định có thể bị đánh giá quá lạc quan.

## 10. Quy trình chống leakage khi chọn đặc trưng

Feature selection là bước học từ dữ liệu và nhãn. Nếu chọn biến trên toàn bộ dataset rồi mới chia train/test, tập test đã ảnh hưởng tới danh sách biến. Kết quả đánh giá có thể lạc quan ngay cả khi mô hình cuối không trực tiếp fit hệ số trên test.

Quy trình khuyến nghị:

1. Xác định đối tượng dự đoán, thời điểm dự đoán và nhãn.
2. Chia train/validation/test theo thời gian, nhóm hoặc đơn vị độc lập phù hợp.
3. Trong từng fold train, fit imputer, encoder, scaler và selector.
4. Fit mô hình dự đoán trên các biến được chọn.
5. Chọn siêu tham số/ngưỡng bằng validation hoặc cross-validation.
6. Chốt pipeline và đánh giá test cuối đúng một quy trình đã định.

### 10.1. Pipeline và cross-validation

Một pipeline chứa cả preprocessing, selector và model giúp mỗi fold chỉ học thông tin từ phần train của fold:

```python
from sklearn.feature_selection import SelectFromModel
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline

selection_pipeline = Pipeline(steps=[
    ("preprocess", preprocessor),
    ("select", SelectFromModel(
        LogisticRegression(
            penalty="l1",
            solver="saga",
            C=0.1,
            max_iter=5000,
            random_state=42,
        ),
        threshold=1e-8,
    )),
    ("model", LogisticRegression(
        max_iter=2000,
    )),
])

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    selection_pipeline,
    param_grid={
        "select__estimator__C": [0.03, 0.1, 0.3, 1.0],
    },
    scoring="roc_auc",
    cv=cv,
    n_jobs=-1,
    refit=True,
)

search.fit(X_train, y_train)
best_pipeline = search.best_estimator_
```

Lưu ý:

- `SelectFromModel` fit estimator L1 trên dữ liệu đã qua preprocessing của từng fold.
- `threshold=1e-8` giữ các hệ số có trị tuyệt đối vượt ngưỡng rất nhỏ; có thể cần ngưỡng khác tùy scale và độ chính xác số.
- Tham số `select__estimator__C` được tìm trong CV.
- Sau `refit=True`, pipeline tốt nhất được fit lại trên toàn bộ `X_train`/`y_train`.
- Chỉ đánh giá cuối trên `X_test`/`y_test` sau khi đã chốt quy trình.

Đây là ví dụ minh họa API; với dữ liệu theo thời gian hoặc snapshot lặp theo người học, thay `StratifiedKFold` bằng splitter phù hợp. Nếu chọn feature và siêu tham số bằng cùng một CV rồi dùng chính điểm CV như ước lượng cuối không thiên lệch, có thể cần **nested cross-validation** hoặc một test độc lập để đánh giá toàn bộ quy trình lựa chọn.

### 10.2. Time split và group split

- Dự đoán tương lai: train ở giai đoạn trước, validation/test ở giai đoạn sau.
- Dự đoán cho người dùng mới: không để cùng một entity xuất hiện ở cả train và test.
- Dự đoán tương lai cho người dùng mới: kết hợp điều kiện thời gian và nhóm.
- Dữ liệu có nhiều snapshot chồng lấn: xem xét purge/embargo nếu cửa sổ nhãn hoặc feature tạo ra phụ thuộc giữa các fold.

Lựa chọn feature phải tuân theo cùng mục tiêu split. Một biến có thể hữu ích khi dự đoán cho người học cũ nhưng không dùng được cho người học mới vì họ chưa có lịch sử.

## 11. Đánh giá lựa chọn: không chỉ đếm số cột

Một tập đặc trưng nhỏ hơn chưa chắc tốt hơn. Cần đánh giá đồng thời:

| Khía cạnh | Câu hỏi |
| --- | --- |
| Chất lượng dự đoán | Metric trên validation/test có tốt hơn baseline không? |
| Độ ổn định | Tập biến có thay đổi mạnh giữa fold/seed không? |
| Khả năng giải thích | Có giải thích được vì sao biến được giữ không? |
| Độ bền theo thời gian | Lựa chọn có ổn định qua các giai đoạn/cohort không? |
| Tính đúng thời điểm | Feature có sẵn khi dự đoán và không leakage không? |
| Chi phí | Có giảm thời gian tính, lưu trữ hoặc latency không? |
| Khả năng bảo trì | Nguồn dữ liệu và định nghĩa feature có ổn định không? |
| Công bằng và quyền riêng tư | Feature có tạo khác biệt không phù hợp giữa nhóm hoặc dùng dữ liệu không cần thiết không? |

### 11.1. So sánh baseline và mô hình đã chọn biến

Có thể xây dựng các phương án:

- Baseline dùng toàn bộ feature hợp lệ đã định nghĩa trước.
- L1 Logistic Regression.
- Elastic Net.
- Random Forest với tập biến đầy đủ.
- Random Forest/SelectFromModel với tập biến được chọn.
- Một tập feature rút gọn theo kiến thức nghiệp vụ.

So sánh bằng cùng split, cùng metric và ngân sách tìm kiếm tương đương. Nếu bài toán mất cân bằng lớp, không chỉ báo accuracy; cân nhắc PR-AUC, recall/precision tại ngưỡng nghiệp vụ, log loss và calibration. Nếu hồi quy, cân nhắc MAE/RMSE và phân tích sai số theo vùng giá trị.

### 11.2. Ablation theo nhóm

Thay vì chỉ bỏ từng cột, có thể thử bỏ cả nhóm:

- Nhóm đặc trưng hồ sơ.
- Nhóm hoạt động 7 ngày.
- Nhóm hoạt động 28 ngày.
- Nhóm đặc trưng nội dung.
- Nhóm đặc trưng lịch.
- Nhóm tương tác.

Ablation cho biết nhóm nào tạo giá trị tăng thêm. Với biến tương quan, bỏ một cột riêng có thể không làm metric giảm vì cột khác thay thế; bỏ cả nhóm sẽ cho thông tin rõ hơn.

### 11.3. Không diễn giải selection như quan hệ nhân quả

Một đặc trưng được L1 giữ lại hoặc cây đánh importance cao chỉ có nghĩa nó đóng góp cho **mô hình và dữ liệu đã fit** theo tiêu chí tương ứng. Điều đó không chứng minh thay đổi đặc trưng sẽ gây ra thay đổi kết quả. Feature có thể là proxy cho nhóm, quy trình hoặc yếu tố bị bỏ sót.

Nếu mục tiêu là ra quyết định can thiệp (ví dụ gửi nhắc học có làm tăng tỷ lệ hoàn thành không), cần thiết kế đánh giá nhân quả phù hợp; feature importance không thay thế thử nghiệm hoặc phương pháp causal inference.

## 12. Những tình huống đặc biệt cần chú ý

### 12.1. Nhiều lớp (multiclass)

Với phân loại nhiều lớp, mô hình có thể có một vector hệ số cho mỗi lớp. Cần xác định cách tổng hợp để chọn biến:

- Giữ biến nếu hệ số khác 0 ở ít nhất một lớp.
- Dùng trị tuyệt đối lớn nhất qua các lớp.
- Dùng chuẩn vector hệ số qua các lớp.
- Dùng tiêu chí importance tổng hợp của mô hình.

Mỗi cách tạo tập biến khác nhau. Nêu rõ quy tắc và chọn nó trong quy trình validation.

### 12.2. Dữ liệu mất cân bằng

Nếu lớp dương hiếm, cây và logistic có thể ưu tiên lớp phổ biến. Có thể cân nhắc `class_weight`, metric phù hợp và kiểm tra selection có bỏ các biến hữu ích cho lớp hiếm không. Không dùng test để điều chỉnh ngưỡng phân loại hoặc chọn feature sau nhiều lần xem kết quả.

### 12.3. Đặc trưng one-hot và biến gốc

Một cột `plan` sau one-hot có thể thành nhiều cột như `plan_basic`, `plan_pro`, `plan_premium`. L1 có thể giữ một số dummy và loại số khác. Điều này không giống quyết định giữ toàn bộ biến gốc `plan`. Nếu cần chọn theo nhóm, hãy định nghĩa nhóm dummy hoặc dùng phương pháp group-aware.

### 12.4. Số lượng đặc trưng lớn hơn số mẫu

Khi \(p\gg n\), L1 có thể hữu ích để tạo nghiệm thưa, nhưng tập được chọn có thể không ổn định và chịu ảnh hưởng mạnh của nhiễu, tương quan và regularization. Cần giới hạn độ phức tạp, kiểm tra nhiều split, dùng prior nghiệp vụ hợp lý và đánh giá ngoài mẫu. Không diễn giải một danh sách biến được chọn từ một lần fit như sự thật cố định.

## 13. Bài tập thực hành

### Bài 1 — L1 và L2

Một mô hình có hệ số sau khi fit:

| Đặc trưng | L1 | L2 |
| --- | ---: | ---: |
| `sessions_7d` | 0,42 | 0,31 |
| `active_days_7d` | 0,00 | 0,24 |
| `recency_days` | -0,18 | -0,12 |
| `plan_pro` | 0,00 | 0,03 |

**Yêu cầu:**

1. Đặc trưng nào bị loại trực tiếp bởi L1?
2. Vì sao L2 vẫn có hệ số nhỏ khác 0?
3. Có thể kết luận `active_days_7d` vô dụng không?

### Bài 2 — Tương quan và Elastic Net

Hai biến `sessions_7d` và `active_days_7d` có tương quan rất cao. L1 chỉ giữ một trong hai, nhưng biến được giữ thay đổi qua các fold.

**Yêu cầu:** Giải thích nguyên nhân, đề xuất cách thử Elastic Net và cách đo độ ổn định. Nếu cả hai biến cùng mô tả một nhóm khái niệm, cần cân nhắc điều gì khi báo cáo?

### Bài 3 — Importance của cây

Một Random Forest cho importance:

| Đặc trưng | MDI |
| --- | ---: |
| `course_id` (hàng trăm giá trị) | 0,42 |
| `sessions_7d` | 0,25 |
| `recency_days` | 0,20 |
| `plan` | 0,13 |

**Yêu cầu:** Vì sao không nên lập tức kết luận `course_id` là biến quan trọng nhất? Nêu ít nhất hai kiểm tra bổ sung.

### Bài 4 — Phát hiện leakage trong chọn biến

Một nhóm tính mutual information trên toàn bộ dataset, chọn 20 biến, sau đó mới chia train/test và fit Logistic Regression.

**Yêu cầu:** Vấn đề nằm ở đâu? Hãy mô tả thứ tự đúng khi dùng cross-validation.

### Bài 5 — Chọn ngưỡng cây

Một mô hình cây có 30 biến với importance dương rất nhỏ và 70 biến có importance bằng 0. `SelectFromModel(threshold="median")` giữ nhiều biến hơn mong muốn.

**Yêu cầu:** Giải thích tại sao median có thể bằng 0 và đề xuất ít nhất hai cách điều chỉnh mà không dùng test để chọn ngưỡng.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:**

1. L1 đặt `active_days_7d` và `plan_pro` bằng 0 trong mô hình này.
2. L2 co nhỏ hệ số nhưng thường không tạo nghiệm thưa với hệ số chính xác bằng 0.
3. Không. Biến có thể tương quan với `sessions_7d`, bị L1 loại do thông tin trùng lặp, hoặc hữu ích trong mô hình khác/nhóm khác. Cần kiểm tra validation, nhóm tương quan và độ ổn định.

**Bài 2:** Khi hai biến mang thông tin gần giống nhau, nhiều tập hệ số có thể dự đoán tương đương; L1 thường chọn một biến tùy mẫu và tối ưu. Thử Elastic Net với nhiều `l1_ratio`/`alpha` trong CV, ghi selection frequency qua fold/seed. Nếu cùng nhóm khái niệm, có thể báo cáo ở mức nhóm hoặc dùng group-aware selection; không nên khẳng định biến được chọn là nguyên nhân.

**Bài 3:** `course_id` có cardinality cao, tạo nhiều điểm chia ứng viên và MDI có thể thiên lệch. Cần kiểm tra ý nghĩa ID và khả năng ghi nhớ khóa học, đánh giá permutation importance trên validation, thử ablation theo nhóm, kiểm tra hiệu năng trên khóa học mới và split phù hợp. Nếu ID không sẵn có hoặc không tổng quát khi triển khai, không giữ chỉ vì MDI cao.

**Bài 4:** Mutual information đã sử dụng cả nhãn của test để chọn biến, làm rò rỉ thông tin target. Chia tập trước; đặt bước chọn mutual information trong pipeline/CV để nó được fit chỉ trên fold train. Test cuối chỉ dùng sau khi quy trình được chốt.

**Bài 5:** Khi ít nhất một nửa importance bằng 0, median có thể bằng 0; ngưỡng median không loại hết các biến có importance dương nhỏ. Có thể thử ngưỡng tuyệt đối/mean, đặt `max_features`, so sánh số biến và metric qua validation/CV hoặc chọn ngưỡng dựa trên ngân sách triển khai. Không điều chỉnh bằng test cuối.

</details>

## 14. Bảng kiểm trước khi chốt tập đặc trưng

- [ ] Đã xác định mục tiêu dự đoán, đối tượng, thời điểm và nhãn.
- [ ] Mọi đặc trưng đầu vào đều hợp lệ và có sẵn tại thời điểm dự đoán.
- [ ] Đã loại thông tin trực tiếp hoặc gián tiếp tiết lộ target.
- [ ] Đã hiểu sự khác nhau giữa L1, L2 và Elastic Net.
- [ ] Đã scale/impute đúng cách trước regularization, chỉ fit trên train/fold train.
- [ ] Đã chọn solver và tham số tương thích với loại penalty.
- [ ] Đã kiểm tra cảnh báo hội tụ và tính nhạy theo `C`/`alpha`/`l1_ratio`.
- [ ] Đã xem xét biến tương quan và nhóm dummy từ one-hot encoding.
- [ ] Với cây, đã hiểu cách tạo MDI và bias theo cardinality/tương quan.
- [ ] Đã kiểm tra thêm bằng validation, permutation hoặc ablation theo nhóm.
- [ ] Selector và preprocessing nằm trong pipeline/CV; không chọn biến trên toàn bộ dataset trước split.
- [ ] Split phản ánh mục tiêu theo thời gian, nhóm hoặc entity mới.
- [ ] Đã đo selection frequency qua nhiều fold/seed nếu tính ổn định quan trọng.
- [ ] Đã so sánh metric, số biến, chi phí tính toán và khả năng bảo trì.
- [ ] Test cuối vẫn độc lập với mọi quyết định chọn biến và siêu tham số.

**Ghi nhớ:** L1/Lasso có thể tạo hệ số bằng 0 để chọn một tập biến thưa; Elastic Net kết hợp L1/L2 để cân bằng tính thưa và ổn định; mô hình cây chọn đặc trưng thông qua các phép chia và cung cấp importance để khai thác. Không phương pháp nào tự chứng minh biến được chọn là quan hệ nhân quả hoặc luôn hữu ích. Chọn đặc trưng đúng đòi hỏi pipeline không leakage, validation phù hợp, kiểm tra độ ổn định và hiểu rõ bối cảnh dữ liệu.

