# Đánh giá giảm chiều qua nhiệm vụ downstream

Giả sử bạn có bộ dữ liệu khách hàng với 200 đặc trưng. Bạn dùng Principal Component Analysis (PCA) để rút xuống còn 20 thành phần và thấy biểu đồ explained variance cho biết 90% phương sai đã được giữ lại. Liệu mô hình dự đoán khách hàng rời bỏ dịch vụ có tốt hơn không? Chưa thể kết luận. PCA giữ những hướng biến thiên lớn trong X, nhưng những hướng đó không nhất thiết chứa thông tin hữu ích nhất cho nhãn cần dự đoán.

Muốn biết phép giảm chiều có thực sự có ích, hãy đánh giá biểu diễn mới bằng **nhiệm vụ downstream**: dùng dữ liệu sau giảm chiều để huấn luyện một mô hình thực hiện công việc cuối cùng, rồi đo hiệu năng trên dữ liệu chưa dùng để fit phép giảm chiều hoặc mô hình. Nếu mục tiêu là phân loại, hãy đo chất lượng phân loại; nếu mục tiêu là hồi quy, hãy đo sai số dự đoán; nếu mục tiêu là phân cụm, hãy đánh giá cấu trúc cụm theo tiêu chí phù hợp.

Điểm quan trọng là so sánh với baseline dùng đặc trưng ban đầu trong cùng một quy trình đánh giá. Một biểu diễn có reconstruction error thấp hoặc giữ nhiều phương sai chưa chắc cải thiện dự đoán. Ngược lại, giảm chiều có thể bỏ bớt nhiễu, giảm chi phí tính toán và giúp mô hình downstream tổng quát hóa tốt hơn, ngay cả khi một phần thông tin đầu vào bị loại bỏ.

Bài học thuộc chương **Giảm chiều** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Đánh giá qua nhiệm vụ downstream kết nối trực tiếp bước xây dựng biểu diễn với mục tiêu thực tế của hệ thống.

Sau bài học, bạn có thể:

- Giải thích vì sao explained variance và reconstruction error không đủ để kết luận giảm chiều hữu ích.
- Thiết kế baseline raw features và reduced features để so sánh công bằng.
- Chọn metric downstream phù hợp cho classification, regression và clustering.
- Đặt scaler, reducer và estimator trong pipeline để tránh data leakage.
- Dùng cross-validation để chọn số chiều và siêu tham số.
- Phân biệt đánh giá có giám sát, không giám sát và đánh giá theo mục tiêu triển khai.
- Đánh giá cả hiệu năng, độ ổn định, chi phí huấn luyện, latency và khả năng diễn giải.
- Xác nhận lựa chọn cuối trên test độc lập.

## 1. Đánh giá giảm chiều thực sự đang trả lời câu hỏi nào?

Giảm chiều biến dữ liệu đầu vào X thành một biểu diễn có ít chiều hơn:

$$
Z=f_\theta(X),\qquad Z\in\mathbb R^{n\times k},
\quad k<p,
$$

trong đó p là số đặc trưng ban đầu, k là số chiều sau biến đổi và θ là tham số được học từ dữ liệu (ví dụ các thành phần chính của PCA).

Sau đó một mô hình downstream g dự đoán mục tiêu:

$$
\hat Y=g_\phi(Z).
$$

Mục tiêu của hệ thống cuối là chất lượng của Y-hat đối với Y, không phải chỉ là mức độ giống nhau giữa X và Z.

### 1.1. Câu hỏi cần trả lời

- Biểu diễn mới có giữ thông tin cần cho nhiệm vụ không?
- Hiệu năng downstream có tăng, giảm hay gần như không đổi?
- Có thể dùng ít chiều hơn mà vẫn đạt mức hiệu năng chấp nhận được không?
- Kết quả có ổn định qua các lần chia dữ liệu hoặc giai đoạn thời gian không?
- Lợi ích về tốc độ, bộ nhớ và chi phí lưu trữ có đủ bù cho thay đổi chất lượng không?

### 1.2. Đánh giá biểu diễn khác với đánh giá mô hình giảm chiều

Một thuật toán giảm chiều có thể được đánh giá theo mục tiêu nội tại:

- PCA: tỷ lệ phương sai được giữ lại.
- Autoencoder: reconstruction loss.
- t-SNE/UMAP: chất lượng bảo toàn một số quan hệ lân cận.

Những chỉ số này trả lời phép biến đổi giữ lại cấu trúc nào theo tiêu chí riêng của thuật toán. Downstream evaluation trả lời câu hỏi biểu diễn đó có giúp nhiệm vụ cuối hay không. Hai loại đánh giá bổ sung cho nhau.

## 2. Vì sao explained variance không đủ?

PCA tìm các hướng có phương sai lớn trong X. Thành phần chính thứ nhất giữ phương sai lớn nhất; các thành phần tiếp theo giữ phần phương sai còn lại lớn nhất theo thứ tự trực giao.

Tỷ lệ phương sai giải thích của k thành phần đầu:

$$
EVR(k)=
\frac{\sum_{j=1}^{k}\lambda_j}
{\sum_{j=1}^{p}\lambda_j},
$$

trong đó λ_j là eigenvalue tương ứng với thành phần chính j.

EVR cao cho biết tổng phương sai của X được giữ nhiều. Nó không cho biết phần phương sai đó có liên quan đến Y hay không.

### 2.1. Ví dụ tín hiệu có phương sai nhỏ

Giả sử dữ liệu có hai đặc trưng:

- X1: biến động lớn do ánh sáng hoặc môi trường đo.
- X2: biến động nhỏ nhưng phân biệt rõ hai lớp.

PCA có thể ưu tiên X1 vì phương sai lớn hơn. Nếu chỉ giữ thành phần đầu, biểu diễn mới có thể bỏ mất hướng X2 chứa tín hiệu phân loại.

Vì vậy:

- 95% explained variance không đồng nghĩa giữ 95% thông tin dự đoán.
- Giữ ít thành phần hơn có thể cải thiện tổng quát hóa nếu các chiều bị bỏ chủ yếu là nhiễu.
- Giữ quá ít thành phần có thể loại bỏ tín hiệu quan trọng cho nhiệm vụ.

### 2.2. Reconstruction error cũng không phải metric downstream

Với bộ mã hóa f và bộ giải mã h:

$$
\hat X=h(f(X)).
$$

Reconstruction error có thể đo bằng mean squared error:

$$
L_{\mathrm{recon}}=
\frac{1}{np}\sum_{i=1}^{n}
\|x_i-\hat x_i\|_2^2.
$$

Error thấp nghĩa là có thể tái tạo X khá gần theo hàm mất mát đã chọn. Nhưng một chi tiết trong X có thể không hữu ích cho Y; ngược lại, một tín hiệu dự đoán nhỏ có thể bị reconstruction objective xem nhẹ.

Không nên chọn số chiều chỉ bằng một ngưỡng EVR hoặc reconstruction loss rồi mặc định đó là cấu hình tốt nhất cho mọi downstream task.

## 3. Thiết kế phép so sánh raw và reduced

Để biết giảm chiều có tạo giá trị, hãy thiết kế thí nghiệm có baseline rõ ràng.

### 3.1. Baseline dùng đặc trưng ban đầu

Pipeline baseline:

$$
X\longrightarrow
\text{preprocessing}\longrightarrow
\text{downstream model}\longrightarrow
\hat Y.
$$

Đây là mốc để biết mô hình có thể đạt hiệu năng nào khi dùng toàn bộ đặc trưng hợp lệ.

### 3.2. Pipeline có giảm chiều

Pipeline cần đánh giá:

$$
X\longrightarrow
\text{preprocessing}\longrightarrow
\text{reducer}\longrightarrow
Z\longrightarrow
\text{downstream model}\longrightarrow
\hat Y.
$$

Chỉ khác biệt ở bước reducer thì phép so sánh dễ diễn giải hơn. Cần dùng cùng dữ liệu, cùng cách chia fold và cùng metric chính.

### 3.3. Hai cách so sánh bổ sung

**So sánh có kiểm soát (fixed configuration):**

- Giữ cùng loại downstream model và cùng siêu tham số.
- Chạy trên raw features và reduced features.
- Quan sát riêng ảnh hưởng của phép giảm chiều.

Cách này hữu ích để nghiên cứu representation, nhưng có thể bất lợi cho một cấu hình nếu siêu tham số ban đầu không phù hợp với số chiều mới.

**So sánh hiệu năng tốt nhất có thể đạt (tuned configuration):**

- Tune siêu tham số downstream cho từng pipeline.
- Tune số chiều hoặc cấu hình reducer trong pipeline giảm chiều.
- Dùng cùng ngân sách tìm kiếm và cùng quy trình cross-validation.

Cách này trả lời cấu hình nào phù hợp hơn khi được tối ưu đúng cách. Nếu chỉ tune pipeline giảm chiều mà để baseline ở cấu hình mặc định, phép so sánh sẽ không công bằng.

## 4. Chọn metric downstream theo nhiệm vụ

Metric phải phản ánh điều hệ thống cần làm. Không có một metric chung cho mọi bài toán.

### 4.1. Classification

Với phân loại:

- Accuracy: tỷ lệ dự đoán đúng; dễ hiểu nhưng có thể gây hiểu nhầm khi lớp mất cân bằng.
- Precision: trong các dự đoán dương, tỷ lệ thật sự dương.
- Recall: trong các mẫu dương thật, tỷ lệ được phát hiện.
- F1: trung bình điều hòa của precision và recall.
- ROC AUC: khả năng xếp hạng mẫu dương cao hơn mẫu âm qua các threshold.
- PR AUC / Average Precision: tập trung vào precision-recall, hữu ích khi lớp dương hiếm.
- Log loss/Brier score: đánh giá chất lượng xác suất, không chỉ nhãn cuối.

Chọn metric chính theo chi phí nghiệp vụ. Ví dụ phát hiện gian lận có thể cần recall cao nhưng vẫn phải kiểm soát số cảnh báo sai.

### 4.2. Regression

Với hồi quy:

$$
MAE=\frac{1}{n}\sum_{i=1}^{n}|y_i-\hat y_i|,
$$

$$
MSE=\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2,
\qquad RMSE=\sqrt{MSE}.
$$

- MAE dễ diễn giải theo đơn vị mục tiêu và ít nhạy với ngoại lệ hơn MSE.
- RMSE phạt lỗi lớn mạnh hơn.
- R² so sánh mức cải thiện so với dự đoán bằng trung bình trong tập đánh giá; R² có thể âm trên dữ liệu mới.

Chọn metric phù hợp với chi phí sai số và phân phối mục tiêu.

### 4.3. Clustering

Nếu downstream task là phân cụm và có nhãn thật:

- Adjusted Rand Index (ARI).
- Normalized Mutual Information (NMI).
- Homogeneity/completeness khi cần phân tích cấu trúc.

Nếu không có nhãn:

- Silhouette score.
- Davies–Bouldin index.
- Calinski–Harabasz index.
- Độ ổn định của cụm qua resampling hoặc thay đổi nhỏ của dữ liệu.

Các metric nội tại có giả định riêng về hình dạng cụm và khoảng cách. Không dùng silhouette để kết luận mọi kiểu cấu trúc đều tốt hơn; kiểm tra thêm tính hữu ích và diễn giải nghiệp vụ.

### 4.4. Retrieval, tìm kiếm và tác vụ khác

Nếu biểu diễn được dùng để tìm hàng xóm hoặc truy xuất tài liệu, metric phù hợp có thể là Recall@K, Precision@K, mean average precision hoặc NDCG. Nếu dùng cho trực quan hóa, cần đánh giá chất lượng lân cận và khả năng đọc được cấu trúc, không chỉ nhìn hình có tách màu đẹp.

## 5. Cross-validation: đánh giá không leakage

Đây là nguyên tắc quan trọng nhất khi đánh giá giảm chiều: **mọi bước học tham số từ dữ liệu phải được fit chỉ trên phần train của từng fold**.

Một quy trình sai thường gặp:

1. Fit StandardScaler trên toàn bộ X.
2. Fit PCA trên toàn bộ X.
3. Chia dữ liệu thành train và test.
4. Huấn luyện classifier trên train đã giảm chiều.
5. Báo kết quả test.

Test đã ảnh hưởng đến mean, scale và các thành phần PCA. Dù PCA không dùng nhãn, cấu trúc của test vẫn đã tham gia học phép biến đổi; đây là leakage đối với đánh giá inductive.

Quy trình đúng:

1. Chia train/test hoặc tạo các fold.
2. Trong mỗi fold, fit imputer/scaler/reducer trên phần train của fold.
3. Transform phần validation bằng các tham số đã học.
4. Fit downstream model trên representation của phần train.
5. Đánh giá trên representation của phần validation.

### 5.1. Pipeline đảm bảo thứ tự fit

Với scikit-learn, đặt các bước trong Pipeline:

```python
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression

reduced_pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("reduce", PCA(n_components=10)),
    ("model", LogisticRegression(max_iter=2000)),
])
```

Khi truyền pipeline vào cross-validation hoặc GridSearchCV, mỗi fold clone và fit lại từng bước trên train fold. Không fit PCA trước rồi đưa ma trận đã biến đổi vào cross-validation.

### 5.2. Chọn số chiều bên trong CV

Số thành phần k là siêu tham số. Nếu thử k=5, 10, 20, 30 trên cùng validation rồi chọn kết quả tốt nhất, validation đã được dùng để lựa chọn. Cross-validation giúp ước lượng lựa chọn đó tốt hơn; nếu cần báo cáo hiệu năng không thiên lệch sau khi tune nhiều cấu hình, cần nested cross-validation hoặc một test độc lập cuối cùng.

## 6. Nested cross-validation và test độc lập

Khi vừa chọn số chiều, vừa chọn reducer, vừa tune downstream model, số cấu hình có thể lớn. Nếu dùng cùng một CV để chọn và báo best score, kết quả có thể lạc quan do đã chọn cấu hình hợp với nhiễu của các fold.

Nested CV chia thành hai vòng:

- **Inner CV:** chọn reducer, số chiều và siêu tham số downstream chỉ trong outer-train.
- **Outer CV:** đánh giá cấu hình được chọn trên outer-validation chưa tham gia inner selection.

Sau khi ước lượng quy trình bằng outer CV, có thể tune lại trên toàn bộ train và đánh giá đúng một lần trên test độc lập nếu có.

Nếu dữ liệu có nhóm hoặc thời gian, splitter phải phản ánh cách triển khai:

- GroupKFold/StratifiedGroupKFold khi nhiều dòng thuộc cùng một thực thể.
- TimeSeriesSplit hoặc holdout theo thời gian khi dự đoán tương lai.
- StratifiedKFold cho phân loại IID cần giữ tỷ lệ lớp tương đối ổn định.

Không dùng random split nếu nó làm rò rỉ khách hàng, bệnh nhân, thiết bị hoặc thông tin tương lai.

## 7. Ví dụ PCA cho classification: so sánh raw và reduced

Ví dụ dùng dữ liệu phân loại tổng hợp. Ta so sánh Logistic Regression trên toàn bộ đặc trưng với Logistic Regression sau PCA. Mỗi pipeline được tune trên cùng train folds; test chỉ được dùng ở cuối.

### 7.1. Tạo dữ liệu và chia tập

```python
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=3000,
    n_features=40,
    n_informative=8,
    n_redundant=10,
    n_repeated=0,
    n_classes=2,
    class_sep=1.0,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)
```

Đây là dữ liệu mô phỏng để minh họa quy trình. Không có kết quả hiệu năng nào được giả định trước; cần chạy thí nghiệm trong môi trường có scikit-learn để thu được số liệu.

### 7.2. Baseline dùng tất cả đặc trưng

```python
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import GridSearchCV, StratifiedKFold

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

raw_pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("model", LogisticRegression(max_iter=2000)),
])

raw_search = GridSearchCV(
    estimator=raw_pipeline,
    param_grid={
        "model__C": [0.01, 0.1, 1.0, 10.0],
    },
    scoring="roc_auc",
    cv=cv,
    n_jobs=-1,
)

raw_search.fit(X_train, y_train)
```

### 7.3. Pipeline có PCA

```python
from sklearn.decomposition import PCA

pca_pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("reduce", PCA()),
    ("model", LogisticRegression(max_iter=2000)),
])

pca_search = GridSearchCV(
    estimator=pca_pipeline,
    param_grid={
        "reduce__n_components": [5, 10, 20, 30],
        "model__C": [0.01, 0.1, 1.0, 10.0],
    },
    scoring="roc_auc",
    cv=cv,
    n_jobs=-1,
)

pca_search.fit(X_train, y_train)

print("Raw CV ROC AUC:", raw_search.best_score_)
print("PCA CV ROC AUC:", pca_search.best_score_)
print("PCA parameters:", pca_search.best_params_)
```

Trong mỗi fold, StandardScaler và PCA được fit lại trên phần train fold. Số chiều và C được chọn đồng thời trong inner search.

### 7.4. So sánh trên test

```python
from sklearn.metrics import roc_auc_score, accuracy_score

raw_best = raw_search.best_estimator_
pca_best = pca_search.best_estimator_

raw_probability = raw_best.predict_proba(X_test)[:, 1]
pca_probability = pca_best.predict_proba(X_test)[:, 1]

print("Raw test ROC AUC:", roc_auc_score(y_test, raw_probability))
print("PCA test ROC AUC:", roc_auc_score(y_test, pca_probability))

print(
    "Raw test accuracy:",
    accuracy_score(y_test, raw_best.predict(X_test)),
)
print(
    "PCA test accuracy:",
    accuracy_score(y_test, pca_best.predict(X_test)),
)
```

Chỉ so sánh test sau khi đã chốt quy trình chọn cấu hình. Không thử thêm nhiều số chiều dựa trên test rồi tiếp tục báo cùng test đó như đánh giá độc lập.

## 8. Ví dụ cho regression

Với hồi quy, ta có thể so sánh Linear Regression hoặc Ridge trên raw features và PCA features. Dùng cùng folds, cùng metric chính (ví dụ RMSE) và tune regularization cho từng pipeline.

```python
from sklearn.datasets import make_regression
from sklearn.decomposition import PCA
from sklearn.linear_model import Ridge
from sklearn.model_selection import GridSearchCV, KFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error

X, y = make_regression(
    n_samples=2500,
    n_features=35,
    n_informative=10,
    noise=15.0,
    random_state=7,
)

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=7,
)

cv_reg = KFold(n_splits=5, shuffle=True, random_state=7)

raw_reg = Pipeline([
    ("scale", StandardScaler()),
    ("model", Ridge()),
])

pca_reg = Pipeline([
    ("scale", StandardScaler()),
    ("reduce", PCA()),
    ("model", Ridge()),
])

raw_reg_search = GridSearchCV(
    raw_reg,
    {"model__alpha": [0.01, 0.1, 1.0, 10.0, 100.0]},
    scoring="neg_root_mean_squared_error",
    cv=cv_reg,
    n_jobs=-1,
)

pca_reg_search = GridSearchCV(
    pca_reg,
    {
        "reduce__n_components": [5, 10, 15, 25],
        "model__alpha": [0.01, 0.1, 1.0, 10.0, 100.0],
    },
    scoring="neg_root_mean_squared_error",
    cv=cv_reg,
    n_jobs=-1,
)

raw_reg_search.fit(X_train, y_train)
pca_reg_search.fit(X_train, y_train)

raw_pred = raw_reg_search.predict(X_test)
pca_pred = pca_reg_search.predict(X_test)

raw_rmse = mean_squared_error(y_test, raw_pred) ** 0.5
pca_rmse = mean_squared_error(y_test, pca_pred) ** 0.5

print("Raw test RMSE:", raw_rmse)
print("PCA test RMSE:", pca_rmse)
```

Vì scoring dùng negative RMSE để phù hợp quy ước score càng lớn càng tốt của scikit-learn, giá trị best_score_ là số âm. Khi báo cáo cho người đọc, đổi dấu để hiển thị RMSE dương.

## 9. Đánh giá giảm chiều cho clustering

Khi mục tiêu downstream là phân cụm, cần so sánh clustering trên raw representation và reduced representation.

Ví dụ quy trình:

1. Chuẩn hóa đặc trưng số.
2. Thử clustering trên không gian gốc.
3. Fit reducer trên dữ liệu đánh giá theo cách không leakage.
4. Cluster biểu diễn sau giảm chiều.
5. So sánh silhouette hoặc metric ngoài nếu có nhãn tham chiếu.
6. Kiểm tra kích thước cụm, độ ổn định và ý nghĩa nghiệp vụ.

### 9.1. Chú ý khi tính silhouette

Silhouette được tính từ khoảng cách giữa các điểm. Nếu clustering được chạy trên PCA representation, nên báo rõ silhouette được tính trong không gian nào:

- Silhouette trên reduced space phản ánh metric mà thuật toán clustering thực sự nhìn thấy.
- Silhouette trên original feature space đánh giá các cụm theo khoảng cách ở không gian gốc.

Hai kết quả có thể khác nhau. Không nên tính silhouette ở không gian dễ tạo cụm rồi bỏ qua việc các nhóm đó có còn tách biệt theo dữ liệu gốc hoặc theo ý nghĩa nghiệp vụ hay không.

### 9.2. Khi có nhãn tham chiếu

Nếu có nhãn dùng để đánh giá bên ngoài (không dùng để fit reducer không giám sát hoặc clustering), có thể tính ARI/NMI giữa nhãn cụm và nhãn tham chiếu. Nhãn này chỉ được dùng để đánh giá, không đưa vào bước chọn đặc trưng hoặc fit mô hình nếu muốn đánh giá unsupervised.

Nếu dùng supervised dimensionality reduction, nhãn phải nằm trong phần train của từng fold; không được dùng nhãn validation/test để học projection.

### 9.3. Inductive và transductive clustering

Nếu mục tiêu là mô tả cấu trúc của chính một tập dữ liệu hiện có, clustering thường mang tính **transductive**: reducer và thuật toán phân cụm có thể được fit trên toàn bộ tập quan sát cần khám phá vì chính tập đó là đối tượng phân tích. Khi đó không nên diễn giải kết quả như bằng chứng mô hình sẽ gán đúng cụm cho khách hàng mới.

Nếu mục tiêu là gán cụm cho dữ liệu tương lai hoặc dữ liệu chưa thấy, cần thiết kế quy trình **inductive**:

- Chia dữ liệu theo thời gian, nhóm hoặc quy tắc triển khai.
- Fit preprocessing và reducer trên phần train.
- Fit mô hình clustering có khả năng dự đoán hoặc quy tắc gán cụm trên representation train.
- Đánh giá việc gán cụm trên phần dữ liệu giữ lại bằng metric phù hợp.

Không phải mọi thuật toán phân cụm phân cấp đều có hàm `predict` cho điểm mới. Với agglomerative clustering, có thể cần một quy tắc gán cụm bổ sung (ví dụ láng giềng gần nhất đến prototype/đại diện cụm) và phải đánh giá riêng quy tắc đó.

## 10. Giảm chiều có giám sát và không giám sát

### 10.1. Unsupervised reduction

Ví dụ: PCA, TruncatedSVD và một số autoencoder không dùng nhãn Y để học biểu diễn.

Ưu điểm:

- Có thể dùng khi chưa có nhãn.
- Học cấu trúc biến thiên của X.
- Dễ tái sử dụng cho nhiều nhiệm vụ nếu biểu diễn giữ được tín hiệu chung.

Giới hạn:

- Không tối ưu trực tiếp cho mục tiêu downstream.
- Có thể ưu tiên phương sai hoặc cấu trúc không liên quan đến Y.

Với ma trận văn bản hoặc dữ liệu thưa, PCA chuẩn thường cần center dữ liệu và có thể làm biểu diễn trở nên dense. TruncatedSVD thường phù hợp hơn vì có thể xử lý sparse matrix mà không center theo cách của PCA. Cần đánh giá lựa chọn này qua downstream task thay vì mặc định một reducer dùng tốt cho mọi kiểu dữ liệu.

### 10.2. Supervised reduction

Ví dụ: Linear Discriminant Analysis (LDA) projection, supervised feature selection hoặc supervised metric learning. Những phương pháp này dùng nhãn để tìm biểu diễn phân biệt mục tiêu.

Ưu điểm:

- Có thể giữ hướng phân biệt lớp dù phương sai tổng thể nhỏ.
- Có mục tiêu gần với downstream classification hơn.

Giới hạn:

- Cần đủ nhãn và kiểm soát overfitting.
- Dễ leakage nếu học projection trước khi chia fold.
- Biểu diễn tối ưu cho một nhiệm vụ không nhất thiết hữu ích cho nhiệm vụ khác.

### 10.3. Giới hạn số chiều của LDA

Trong bài toán phân loại có C lớp, LDA projection tối đa có C−1 chiều phân biệt (ngoài giới hạn hạng của dữ liệu). Vì vậy không thể tùy ý yêu cầu số thành phần lớn hơn giới hạn này.

Khi đánh giá LDA như bước giảm chiều, cần dùng transformer phù hợp (ví dụ LinearDiscriminantAnalysis với transform) và đặt bên trong Pipeline để nhãn chỉ được dùng ở train fold.

## 11. Reconstruction, neighborhood preservation và downstream utility

Không phải mọi phương pháp giảm chiều đều được thiết kế để tối ưu reconstruction.

### 11.1. Reconstruction

PCA và autoencoder thường có thể đo sai số tái tạo. Chỉ số này hữu ích để biết biểu diễn giữ lại bao nhiêu thông tin đầu vào theo loss đã chọn. Nhưng reconstruction tốt không bảo đảm dự đoán tốt.

### 11.2. Neighborhood preservation

Với các phương pháp như t-SNE hoặc UMAP, một mục tiêu quan trọng là giữ cấu trúc lân cận. Có thể đánh giá:

- Trustworthiness: các láng giềng mới trong không gian thấp chiều có thực sự gần trong không gian gốc không?
- Continuity: các láng giềng gốc có còn gần trong không gian thấp chiều không?
- Recall@K của lân cận hoặc các chỉ số neighborhood overlap.

Các chỉ số này hữu ích khi biểu diễn dùng cho tìm kiếm, khám phá hoặc trực quan hóa. Chúng vẫn không thay thế metric downstream nếu mục tiêu cuối là dự đoán nhãn hay giá trị.

### 11.3. Downstream utility

Nếu mục tiêu là phát hiện gian lận, đo recall/PR AUC và chi phí cảnh báo. Nếu mục tiêu là dự báo nhu cầu, đo MAE/RMSE. Nếu mục tiêu là truy xuất hàng tương tự, đo Recall@K hoặc NDCG. Chọn metric đúng mục tiêu là cách trực tiếp nhất để đánh giá biểu diễn.

## 12. Các nguồn gây đánh giá sai

### 12.1. Fit reducer trước khi chia dữ liệu

Đây là leakage phổ biến nhất. PCA, scaler, imputer, feature selector, autoencoder hoặc embedding model có thể học thống kê từ dữ liệu validation/test. Đặt chúng trong Pipeline hoặc fit riêng trên train fold.

### 12.2. Dùng test để chọn số chiều

Nếu thử nhiều k rồi chọn k có test score cao nhất, test đã trở thành validation. Hãy chọn k bằng CV trên train; test chỉ dùng sau khi khóa quy trình.

### 12.3. So sánh ngân sách tuning không công bằng

Nếu pipeline raw được giữ ở mặc định nhưng pipeline PCA được tune kỹ, kết luận không phản ánh riêng hiệu quả giảm chiều. Cấp ngân sách tuning tương đương và báo rõ giao thức.

### 12.4. Đổi metric giữa các cấu hình

Không so accuracy của cấu hình A với F1 của cấu hình B rồi kết luận B tốt hơn. Chọn metric chính trước thí nghiệm; có thể báo thêm metric phụ để hiểu trade-off.

### 12.5. Dùng một lần chia dữ liệu

Một lần split có thể tạo kết quả may rủi. Dùng cross-validation hoặc lặp lại split phù hợp, báo trung bình và độ phân tán. Nếu dữ liệu nhóm/thời gian, splitter phải giữ cấu trúc đó.

### 12.6. Chỉ báo điểm trung bình

Hai phương pháp có cùng điểm trung bình nhưng một phương pháp biến động mạnh hơn. Hãy báo độ lệch chuẩn, khoảng tin cậy hoặc phân phối kết quả giữa folds; xem cả sai số theo nhóm quan trọng.

### 12.7. Không kiểm tra class imbalance

Giảm chiều có thể làm mất hướng tín hiệu của lớp hiếm. Accuracy tổng thể có thể không thay đổi dù recall của lớp quan trọng giảm. Báo metric theo lớp và confusion matrix.

## 13. Đánh giá cả chi phí và lợi ích triển khai

Một reducer có thể giảm số chiều đáng kể nhưng thêm chi phí fit hoặc transform. Quyết định triển khai cần xét toàn bộ pipeline.

Các đại lượng nên ghi:

- Số chiều đầu vào p và số chiều sau giảm k.
- Tỷ lệ giảm chiều \(1-k/p\).
- Downstream metric trên CV và test.
- Thời gian fit reducer và downstream model.
- Latency transform và predict trên một batch hoặc một request.
- Bộ nhớ mô hình và kích thước representation.
- Chi phí cập nhật reducer khi dữ liệu drift.

### 13.1. Ví dụ trade-off

| Phương án | Số chiều | ROC AUC CV | Latency dự đoán | Nhận xét |
| --- | ---: | ---: | ---: | --- |
| Raw | 200 | 0,91 | 12 ms | Baseline chất lượng cao |
| PCA | 50 | 0,90 | 7 ms | Giảm chi phí, giảm nhẹ hiệu năng |
| PCA | 10 | 0,84 | 4 ms | Nhanh hơn nhưng mất nhiều tín hiệu |

Đây là bảng số liệu giả định để minh họa cách suy nghĩ, không phải kết quả benchmark. Nếu yêu cầu nghiệp vụ là ROC AUC tối thiểu 0,89 và latency dưới 8 ms, phương án PCA 50 chiều có thể là ứng viên; nếu yêu cầu AUC tối đa thì raw có thể phù hợp hơn.

### 13.2. Chi phí fit và inference

Một số reducer tốn nhiều thời gian khi fit nhưng transform nhanh; phương pháp khác có thể transform chậm hoặc cần lưu cấu trúc lân cận. Đo trên môi trường gần với triển khai:

- Batch size và phần cứng phù hợp.
- Có tính thời gian preprocessing không?
- Có tính thời gian reducer transform không?
- Có tính thời gian downstream prediction không?
- Có tính chi phí truyền và lưu representation không?

Không chỉ đo thời gian của classifier sau khi bỏ qua reducer.

## 14. Quy trình thực tế để chọn phương pháp giảm chiều

1. **Xác định nhiệm vụ downstream:** classification, regression, clustering, retrieval hay trực quan hóa.
2. **Chọn metric chính:** phản ánh chi phí và mục tiêu thực tế.
3. **Tạo baseline raw:** preprocessing và downstream model hợp lý, đánh giá bằng CV.
4. **Đề xuất reducer:** PCA, TruncatedSVD, supervised projection hoặc autoencoder dựa trên kiểu dữ liệu.
5. **Đặt pipeline đúng:** fit mọi bước học từ dữ liệu trong train fold.
6. **Tune reducer và downstream model:** chọn số chiều và siêu tham số với cùng ngân sách.
7. **Đánh giá trên cùng folds:** báo trung bình, độ biến thiên và metric phụ.
8. **Kiểm tra cấu trúc:** EVR, reconstruction, neighborhood preservation nếu phù hợp.
9. **Đo chi phí:** fit time, transform latency, predict latency, bộ nhớ và kích thước representation.
10. **Xác nhận trên test:** chỉ sau khi đã khóa quy trình lựa chọn.
11. **Theo dõi sau triển khai:** drift, phân phối representation, chất lượng downstream và nhu cầu refit reducer.

### 14.1. Checklist trước khi kết luận

- Baseline raw có được tune và đánh giá công bằng?
- Reducer có fit riêng trong từng fold?
- Số chiều được chọn trên train/CV thay vì test?
- Metric có đúng với downstream task?
- Có báo độ biến thiên giữa các folds?
- Có xem metric theo lớp/nhóm quan trọng?
- Có so sánh chi phí toàn pipeline?
- Có test độc lập để đánh giá cuối?
- Có phân biệt kết quả nội tại của reducer với utility downstream?

## 15. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Explained variance.** PCA giữ 95% phương sai của X. Vì sao điều này không bảo đảm classifier dự đoán Y tốt hơn?

**Bài 2 — Baseline.** Bạn muốn kiểm tra PCA có giúp phân loại không. Hãy nêu hai pipeline cần so sánh và điều kiện để phép so sánh công bằng.

**Bài 3 — Leakage.** Một nhóm fit StandardScaler và PCA trên toàn bộ X rồi mới cross-validate classifier. Vấn đề là gì? Sửa thế nào?

**Bài 4 — Metric.** Một bài toán phát hiện lỗi hiếm có chi phí bỏ sót cao. Vì sao accuracy không nên là metric duy nhất? Nêu các metric phù hợp.

**Bài 5 — Nested CV.** Khi vừa chọn số thành phần PCA, vừa chọn C của Logistic Regression, vì sao best CV score sau tuning có thể lạc quan? Nested CV giải quyết ra sao?

**Bài 6 — Reconstruction.** Autoencoder có reconstruction loss thấp hơn phương án khác nhưng downstream AUC thấp hơn. Nên chọn phương án nào nếu mục tiêu là phân loại? Giải thích.

**Bài 7 — Clustering.** Silhouette trên reduced space cao nhưng silhouette trên original space thấp. Điều này có thể gợi ý điều gì? Cần kiểm tra thêm gì?

**Bài 8 — Chi phí.** Raw model có AUC 0,92 và latency 15 ms; PCA model có AUC 0,91 và latency 7 ms. Nếu SLA yêu cầu latency dưới 10 ms và AUC ít nhất 0,90, cấu hình nào đạt yêu cầu?

**Bài 9 — Thiết kế đánh giá.** Dữ liệu có nhiều giao dịch của cùng khách hàng và mục tiêu là dự đoán khách hàng mới. Vì sao random KFold có thể gây leakage? Chọn splitter nào phù hợp?

### Tự đối chiếu đáp án

1. PCA giữ phương sai lớn của X chứ không tối đa hóa thông tin về Y. Hướng có phương sai lớn có thể là nhiễu; tín hiệu phân lớp có thể nằm ở hướng phương sai nhỏ.
2. Baseline: preprocessing → classifier. Pipeline giảm chiều: preprocessing → reducer → classifier. Cùng dữ liệu/folds/metric và ngân sách tuning; tune siêu tham số phù hợp cho cả hai.
3. Thống kê mean/scale và các thành phần PCA đã dùng cả validation fold. Đặt scaler và PCA trong Pipeline để chúng fit riêng trên train fold.
4. Accuracy có thể cao chỉ vì luôn dự đoán lớp phổ biến. Xem recall, precision, F1, PR AUC/average precision, confusion matrix và chi phí FN/FP.
5. CV vừa chọn cấu hình vừa ước lượng cấu hình tốt nhất, nên kết quả bị lạc quan do selection. Nested CV dùng inner folds để chọn và outer folds để đánh giá quy trình chọn.
6. Nếu mục tiêu chính là phân loại, ưu tiên phương án downstream AUC cao hơn sau đánh giá công bằng; reconstruction loss là chỉ số phụ về tái tạo X.
7. Reducer có thể làm các cụm trông compact trong không gian mới nhưng cấu trúc đó không giữ nguyên trong không gian gốc. Kiểm tra metric, stability, nhãn tham chiếu (nếu có) và ý nghĩa nghiệp vụ.
8. PCA model đạt cả hai điều kiện: AUC 0,91 ≥ 0,90 và latency 7 ms < 10 ms. Raw model vi phạm SLA latency.
9. Giao dịch của cùng khách hàng có thể xuất hiện ở cả train và validation, làm mô hình gián tiếp thấy khách hàng đang được đánh giá. Dùng GroupKFold hoặc StratifiedGroupKFold với customer ID làm group; giữ group test độc lập.

## Ghi nhớ

Đánh giá giảm chiều qua nhiệm vụ downstream nghĩa là đo chất lượng công việc cuối sau khi dữ liệu được biến đổi, chẳng hạn classification, regression, clustering hoặc retrieval. Explained variance và reconstruction error mô tả mục tiêu nội tại của reducer, không bảo đảm hiệu năng downstream. Hãy so sánh raw và reduced representations bằng cùng folds, metric và ngân sách tuning; đặt scaler, reducer và estimator trong pipeline để tránh leakage; chọn số chiều bằng CV và dùng nested CV hoặc test độc lập để xác nhận. Quyết định cuối nên cân bằng chất lượng nhiệm vụ, độ ổn định, latency, bộ nhớ và khả năng triển khai.
