# Fit phép biến đổi trong pipeline cross-validation để tránh leakage

Trong học máy, dữ liệu thường cần được biến đổi trước khi huấn luyện: điền giá trị thiếu, chuẩn hóa, mã hóa biến phân loại, chọn đặc trưng, giảm chiều bằng PCA hoặc tạo đặc trưng mới. Những phép biến đổi này cũng học thông tin từ dữ liệu. Nếu fit chúng trên toàn bộ tập trước khi chia cross-validation, thông tin từ fold validation có thể lọt vào quá trình huấn luyện và làm điểm đánh giá lạc quan.

Nguyên tắc quan trọng là: **trong mỗi fold, mọi bước có học tham số từ dữ liệu phải chỉ fit trên phần train của fold đó**. Phần validation chỉ được transform bằng các tham số đã học từ fold train. Trong scikit-learn, Pipeline và ColumnTransformer giúp thực thi nguyên tắc này nhất quán.

Bài học thuộc chương **Giảm chiều** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài này tập trung vào cách đặt các phép biến đổi trong pipeline cross-validation để tránh data leakage, đặc biệt với scaling, feature selection và dimensionality reduction.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích data leakage và vì sao nó làm sai lệch đánh giá ngoài mẫu.
2. Phân biệt phép biến đổi cố định với phép biến đổi phải fit từ dữ liệu.
3. Nhận diện leakage do imputation, scaling, encoding, feature selection, PCA và resampling.
4. Giải thích vai trò của Pipeline và ColumnTransformer.
5. Đặt preprocessing và dimensionality reduction bên trong cross-validation.
6. Tuning siêu tham số của cả preprocessing và estimator bằng GridSearchCV.
7. Phân biệt validation, test, nested CV và OOB trong bối cảnh leakage.
8. Chọn splitter phù hợp với dữ liệu độc lập, theo nhóm hoặc theo thời gian.
9. Xây dựng quy trình fit cuối và dự đoán dữ liệu mới mà không fit lại preprocessing sai cách.

## 2. Data leakage là gì?

Data leakage xảy ra khi thông tin không được phép biết tại thời điểm huấn luyện hoặc dự đoán ảnh hưởng đến việc fit mô hình hay lựa chọn cấu hình. Hệ quả thường thấy là metric validation/test tốt bất thường, nhưng hiệu năng giảm khi triển khai trên dữ liệu thực sự mới.

### 2.1. Ví dụ đơn giản với StandardScaler

Giả sử có 100 quan sát, trong đó 80 dùng để train và 20 dùng để validation. StandardScaler học trung bình và độ lệch chuẩn:

\[
\mu=\frac1n\sum_{i=1}^{n}x_i,
\qquad
\sigma=\sqrt{\frac1n\sum_{i=1}^{n}(x_i-\mu)^2}.
\]

Sau đó biến đổi:

\[
z_i=\frac{x_i-\mu}{\sigma}.
\]

Nếu fit scaler trên cả 100 quan sát trước khi chia, 20 quan sát validation đã góp phần quyết định \(\mu\) và \(\sigma\). Mô hình train vì thế được hưởng thông tin về phân phối của validation.

Đúng quy trình:

1. Chia train/validation.
2. Fit scaler trên 80 quan sát train.
3. Transform train bằng scaler đã fit.
4. Transform validation bằng chính scaler đó.
5. Fit estimator trên train đã transform và đánh giá validation.

Trong cross-validation, quy trình này lặp lại độc lập ở từng fold.

### 2.2. Leakage không chỉ liên quan đến nhãn

Nhiều người chỉ nghĩ leakage là dùng trực tiếp nhãn validation để train. Trên thực tế, ngay cả phép biến đổi không dùng y cũng có thể rò rỉ thông tin:

- StandardScaler học mean và variance từ validation.
- PCA học hướng phương sai từ validation.
- Imputer học median hoặc mode từ validation.
- OneHotEncoder học vocabulary/category từ validation.
- Feature selection có giám sát dùng nhãn toàn bộ dữ liệu.
- TF-IDF học document frequency từ validation.

Việc không dùng nhãn không đồng nghĩa phép biến đổi được phép fit trên validation/test. Nếu mục tiêu là đánh giá khả năng khái quát hóa sang dữ liệu chưa thấy, các tham số preprocessing phải chỉ học từ train.

### 2.3. Fit và transform là hai hành động khác nhau

Với một transformer trong scikit-learn:

- **fit(X_train)** học tham số từ dữ liệu train.
- **transform(X)** áp dụng các tham số đã học lên dữ liệu mới.
- **fit_transform(X_train)** thường thực hiện cả hai trên train.

Validation/test chỉ gọi transform sau khi transformer đã fit trên phần train tương ứng. Không gọi fit, fit_transform hoặc partial_fit trên validation/test trong quy trình đánh giá chuẩn.

### 2.4. Phép biến đổi cố định và phép biến đổi học từ dữ liệu

| Loại thao tác | Ví dụ | Có cần fit riêng trong fold? |
| --- | --- | --- |
| Quy tắc cố định, không ước lượng từ dữ liệu | Đổi đơn vị mét sang centimet bằng hệ số 100 đã biết | Không, nếu quy tắc được xác định độc lập. |
| Ước lượng thống kê | Impute median, StandardScaler, RobustScaler | Có. |
| Học cấu trúc dữ liệu | PCA, TruncatedSVD, clustering để tạo feature | Có. |
| Học vocabulary/encoding | OneHotEncoder, CountVectorizer, TfidfVectorizer | Có. |
| Chọn đặc trưng theo dữ liệu/nhãn | VarianceThreshold, SelectKBest, RFE | Có. |
| Thay đổi phân bố mẫu | RandomOverSampler, SMOTE, undersampling | Có và chỉ áp dụng lên fold train. |

Một phép biến đổi thủ công vẫn có thể gây leakage nếu người xây dựng chọn quy tắc sau khi xem toàn bộ test. Ranh giới không chỉ nằm ở API fit; nó nằm ở nguồn thông tin dùng để đưa ra quyết định.

## 3. Các kiểu leakage thường gặp trong preprocessing

### 3.1. Imputation trước khi chia fold

Sai:

~~~python
from sklearn.impute import SimpleImputer
from sklearn.model_selection import cross_val_score
from sklearn.linear_model import LogisticRegression

imputer = SimpleImputer(strategy="median")
X_imputed = imputer.fit_transform(X)  # Học median từ toàn bộ X

scores = cross_val_score(
    LogisticRegression(max_iter=1000),
    X_imputed,
    y,
    cv=5,
)
~~~

Median được tính từ cả các fold sẽ đóng vai validation. Điểm CV không còn mô phỏng đúng quy trình khi gặp dữ liệu mới.

Đúng: đặt imputer trong Pipeline cùng estimator để mỗi lần fit của fold chỉ học median từ phần train của fold đó.

### 3.2. Scaling trước cross-validation

Sai:

~~~python
from sklearn.preprocessing import StandardScaler

X_scaled = StandardScaler().fit_transform(X)
scores = cross_val_score(model, X_scaled, y, cv=5)
~~~

Scaler đã nhìn thấy phân phối của tất cả fold. Ngay cả khi không dùng nhãn, đây vẫn là leakage theo quy trình đánh giá inductive.

### 3.3. PCA trước cross-validation

PCA học các thành phần chính từ ma trận hiệp phương sai hoặc SVD của X. Nếu fit PCA trên toàn bộ dữ liệu trước CV, các hướng phương sai đã phản ánh cả validation fold.

Sai:

~~~python
from sklearn.decomposition import PCA

X_pca = PCA(n_components=10).fit_transform(X_scaled)
scores = cross_val_score(model, X_pca, y, cv=5)
~~~

Đúng: đặt scaler, PCA và estimator nối tiếp trong cùng Pipeline. Mỗi fold tự học scaler và các principal components từ fold train.

### 3.4. Feature selection trước cross-validation

Feature selection có giám sát như SelectKBest với ANOVA F-test hoặc mutual information dùng cả X và y. Nếu chọn top-k đặc trưng trên toàn bộ dữ liệu rồi mới CV, nhãn của validation đã tham gia chọn feature.

Ngay cả khi số đặc trưng được chọn rất nhỏ, điểm CV có thể tăng đáng kể một cách giả tạo, đặc biệt khi số feature lớn so với số mẫu.

Đặt selector trong Pipeline để mỗi fold chọn feature chỉ từ dữ liệu train của fold.

### 3.5. Encoding và vocabulary

OneHotEncoder, OrdinalEncoder, CountVectorizer và TfidfVectorizer đều học danh mục hoặc từ vựng từ tập được fit. Fit chúng trên toàn bộ dữ liệu trước CV làm validation tham gia định nghĩa không gian feature.

Với TF-IDF, document frequency và inverse document frequency phải được tính từ fold train. Validation chỉ được chuyển đổi theo IDF đã học từ fold train.

### 3.6. Resampling trước khi chia fold

Nếu oversample, undersample hoặc SMOTE toàn bộ dữ liệu rồi mới chia CV, các mẫu gốc hoặc mẫu tổng hợp có thể xuất hiện ở cả train và validation. Điều này làm validation quá giống train.

Resampling phải chỉ chạy trên phần train của từng fold. Với scikit-learn thuần, bước resampling không phải transformer thông thường; có thể dùng imblearn.pipeline.Pipeline để bảo đảm thứ tự fit/resample đúng trong CV.

### 3.7. Leakage qua thời gian hoặc thực thể

Ngay cả khi mọi transformer đã nằm trong Pipeline, split vẫn có thể sai:

- Dòng của cùng khách hàng có mặt ở cả train và validation khi mục tiêu là khách hàng mới.
- Dữ liệu tương lai lọt vào train khi dự báo quá khứ.
- Feature được tổng hợp từ toàn bộ vòng đời của một đối tượng, bao gồm thời gian sau mốc dự đoán.

Pipeline xử lý leakage do preprocessing, nhưng không tự sửa một chiến lược chia dữ liệu sai. Splitter phải phản ánh cách mô hình được sử dụng.

## 4. Pipeline bảo đảm fit đúng trong từng fold

Pipeline đóng gói chuỗi transformer và estimator thành một estimator duy nhất. Khi cross-validation gọi fit trên một fold train, Pipeline lần lượt fit từng bước trên dữ liệu của fold đó rồi truyền kết quả sang bước tiếp theo.

### 4.1. Cách Pipeline hoạt động

Ví dụ:

\[
X
\xrightarrow{\text{Imputer}}
X_1
\xrightarrow{\text{Scaler}}
X_2
\xrightarrow{\text{PCA}}
Z
\xrightarrow{\text{Classifier}}
\hat y.
\]

Khi gọi fit:

1. Imputer học thống kê missing từ X của fold train và transform X train.
2. Scaler học mean/scale từ kết quả train đã impute và transform.
3. PCA học components từ dữ liệu train đã scale và transform.
4. Classifier học quan hệ giữa embedding và y train.

Khi gọi predict trên validation:

1. Imputer chỉ transform bằng thống kê đã học.
2. Scaler chỉ transform bằng mean/scale đã học.
3. PCA chỉ transform bằng components đã học.
4. Classifier dự đoán.

Không bước nào học tham số từ validation.

### 4.2. cross_val_score với Pipeline

~~~python
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("pca", PCA(n_components=0.95)),
    ("model", LogisticRegression(max_iter=2000)),
])

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

scores = cross_val_score(
    pipeline,
    X,
    y,
    cv=cv,
    scoring="f1_macro",
    n_jobs=-1,
)

print("Fold scores:", scores)
print("Mean:", scores.mean())
print("Std:", scores.std())
~~~

PCA ở đây giữ số thành phần đủ để giải thích ít nhất 95% phương sai trong **từng fold train**. Số thành phần thực tế có thể khác nhau giữa các fold, vì phân phối dữ liệu train mỗi fold khác nhau.

### 4.3. Vì sao cross-validation không làm thay đổi Pipeline gốc?

Các công cụ model selection của scikit-learn clone estimator cho từng lần fit. Mỗi fold có bản sao Pipeline riêng, do đó trạng thái đã fit của fold trước không được tái sử dụng để transform fold tiếp theo.

Khi GridSearchCV chạy nhiều cấu hình, mỗi cấu hình và fold đều được fit độc lập. Sau khi chọn cấu hình, refit=True mặc định fit estimator tốt nhất trên toàn bộ dữ liệu train được truyền vào GridSearchCV.

### 4.4. fit_transform và transform bên trong Pipeline

Pipeline gọi fit_transform cho các bước trung gian nếu có hỗ trợ, sau đó fit bước cuối. Khi predict/transform dữ liệu mới, các bước trung gian chỉ được gọi transform.

Không tự transform X toàn bộ rồi đưa kết quả vào cross_val_score nếu phép biến đổi đã học tham số từ X. Hãy truyền X gốc và Pipeline hoàn chỉnh vào công cụ CV.

## 5. Đặt dimensionality reduction trong Pipeline

Giảm chiều là một trong các bước dễ gây leakage vì PCA, TruncatedSVD, feature selection và manifold learning đều học cấu trúc từ tập dữ liệu.

### 5.1. PCA sau scaling

PCA tìm các hướng có phương sai lớn. Nếu đặc trưng có đơn vị khác nhau, biến có thang đo lớn có thể chi phối components. Một pipeline thường dùng:

\[
\text{Imputation}
\rightarrow
\text{Scaling}
\rightarrow
\text{PCA}
\rightarrow
\text{Estimator}.
\]

Thứ tự có thể thay đổi theo ý nghĩa dữ liệu, nhưng mọi bước học thống kê phải nằm trong Pipeline.

### 5.2. Tuning số thành phần PCA

Có thể thử cả số chiều cố định và tỷ lệ phương sai:

~~~python
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("reduce", PCA()),
    ("model", LogisticRegression(max_iter=2000)),
])

param_grid = {
    "reduce__n_components": [0.80, 0.90, 0.95, 10, 20],
    "model__C": [0.1, 1.0, 10.0],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    pipeline,
    param_grid=param_grid,
    scoring="f1_macro",
    cv=cv,
    refit=True,
    n_jobs=-1,
)

search.fit(X_train, y_train)

print("Best parameters:", search.best_params_)
print("Best CV score:", search.best_score_)
best_pipeline = search.best_estimator_
~~~

Lưới ví dụ trộn tỷ lệ phương sai với số thành phần nguyên. Cấu hình số chiều phải hợp lệ trong mọi fold: n_components nguyên không được vượt số feature hoặc số mẫu train nhỏ hơn theo giới hạn của PCA. Nếu không chắc kích thước fold, chia lưới thành các cấu hình hợp lệ hoặc dùng tỷ lệ phương sai.

### 5.3. Feature selection trong Pipeline

Ví dụ SelectKBest dùng nhãn để chấm điểm đặc trưng. Vì thế selector phải được fit trong từng fold:

~~~python
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


selection_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("select", SelectKBest(score_func=f_classif)),
    ("model", LogisticRegression(max_iter=2000)),
])

selection_search = GridSearchCV(
    selection_pipeline,
    param_grid={
        "select__k": [5, 10, 20, "all"],
        "model__C": [0.1, 1.0, 10.0],
    },
    scoring="f1_macro",
    cv=StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=42,
    ),
    refit=True,
)

selection_search.fit(X_train, y_train)
~~~

Lưu ý: StandardScaler mặc định tạo feature có mean 0 và có thể tạo giá trị âm; điều này phù hợp với ANOVA F-test và LogisticRegression. Nếu bước sau yêu cầu feature không âm, cần chọn phép biến đổi và thứ tự khác.

### 5.4. TruncatedSVD và dữ liệu sparse

Với ma trận sparse như bag-of-words hoặc TF-IDF, PCA chuẩn thường cần centering làm mất tính sparse. TruncatedSVD có thể giảm chiều mà không cần center toàn bộ ma trận:

~~~python
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline


text_pipeline = Pipeline([
    ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2)),
    ("svd", TruncatedSVD(random_state=42)),
    ("model", LogisticRegression(max_iter=2000)),
])

text_search = GridSearchCV(
    text_pipeline,
    param_grid={
        "svd__n_components": [50, 100, 200],
        "model__C": [0.1, 1.0, 10.0],
    },
    scoring="f1_macro",
    cv=StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=42,
    ),
    refit=True,
)

text_search.fit(text_train, y_train)
~~~

TfidfVectorizer và TruncatedSVD đều được fit bên trong mỗi fold. Vocabulary, IDF và các thành phần SVD vì vậy chỉ học từ tài liệu train của fold.

### 5.5. Các phép giảm chiều khác

Các transformer như NMF, KernelPCA, feature agglomeration hoặc learned embedding cũng phải nằm trong quy trình CV nếu chúng học từ dữ liệu. Với UMAP/t-SNE và các phương pháp manifold:

- Kiểm tra estimator có hỗ trợ transform cho điểm mới hay không.
- Nếu chỉ có fit_transform, không thể tùy tiện fit trên toàn bộ X trước CV.
- t-SNE chủ yếu phục vụ trực quan hóa; khoảng cách giữa các cụm trên biểu đồ không nên tự động dùng làm metric đánh giá.
- UMAP có thể hỗ trợ transform trong một số cấu hình, nhưng embedding vẫn phải fit trong fold train khi đánh giá inductive.

## 6. ColumnTransformer cho dữ liệu hỗn hợp

Nhiều bộ dữ liệu có cả số, danh mục và văn bản. ColumnTransformer cho phép áp dụng pipeline riêng theo nhóm cột, rồi ghép các kết quả thành một ma trận feature chung.

### 6.1. Ví dụ số và categorical

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


numeric_features = ["age", "income", "account_age"]
categorical_features = ["region", "plan"]

numeric_pipe = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

categorical_pipe = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer([
    ("num", numeric_pipe, numeric_features),
    ("cat", categorical_pipe, categorical_features),
])

full_pipeline = Pipeline([
    ("preprocess", preprocessor),
    ("model", LogisticRegression(max_iter=2000)),
])
~~~

Khi truyền full_pipeline vào cross_val_score hoặc GridSearchCV, cả imputer, scaler và encoder được fit riêng trong từng fold.

### 6.2. Kết hợp nhánh văn bản

Nếu DataFrame có cột text, có thể dùng TfidfVectorizer trên cột đó qua ColumnTransformer. Cần xác định dữ liệu đầu vào một cột Series 1D hay ma trận 2D và chọn cách selector phù hợp. Ví dụ:

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression


numeric_pipe = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
])

category_pipe = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocess = ColumnTransformer([
    ("num", numeric_pipe, ["age", "monthly_spend"]),
    ("cat", category_pipe, ["region"]),
    ("text", TfidfVectorizer(min_df=2), "message"),
])

mixed_pipeline = Pipeline([
    ("preprocess", preprocess),
    ("model", LogisticRegression(max_iter=2000)),
])
~~~

Tên cột và định dạng DataFrame phải khớp dữ liệu thực tế. Nếu cột text có missing, cần xử lý chúng trước TfidfVectorizer bằng một transformer tương thích hoặc quy tắc chuẩn hóa cố định có căn cứ.

### 6.3. Tuning tham số của nhánh preprocessing

Tham số lồng trong Pipeline/ColumnTransformer được truy cập bằng tên bước nối với dấu gạch dưới kép:

- preprocess__num__imputer__strategy
- preprocess__cat__onehot__min_frequency (nếu phiên bản hỗ trợ)
- preprocess__text__ngram_range
- model__C

GridSearchCV có thể tìm cấu hình của preprocessing cùng estimator trong một quy trình CV thống nhất. Lưới quá rộng làm tăng chi phí và nguy cơ chọn quá khớp với validation.

## 7. Resampling và target encoding trong Pipeline

Một số thao tác cần xử lý đặc biệt vì chúng thay đổi số dòng hoặc sử dụng trực tiếp nhãn để tạo đặc trưng.

### 7.1. Resampling với imbalanced-learn Pipeline

SMOTE và các sampler không hoạt động như transformer thông thường: chúng có thể tạo hoặc loại bỏ dòng khi fit_resample. Không đặt chúng trong sklearn.pipeline.Pipeline thông thường nếu API yêu cầu sampler chuyên biệt.

~~~python
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline as ImbPipeline
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.preprocessing import StandardScaler


resampling_pipeline = ImbPipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("smote", SMOTE(random_state=42)),
    ("model", LogisticRegression(max_iter=2000)),
])

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

scores = cross_val_score(
    resampling_pipeline,
    X_train,
    y_train,
    cv=cv,
    scoring="f1_macro",
)
~~~

Trong mỗi fold, imputer và scaler fit trên fold train; SMOTE chỉ tạo mẫu từ fold train đã transform. Fold validation được transform và chấm điểm trên phân bố tự nhiên, không bị resample.

SMOTE với dữ liệu categorical hoặc hỗn hợp cần biến thể phù hợp như SMOTENC và quy trình encoding đúng. Không áp dụng SMOTE sau one-hot một cách máy móc vì nội suy có thể tạo vector category không hợp lệ.

### 7.2. Target encoding

Target encoding thay category bằng thống kê tính từ nhãn, ví dụ mean target theo từng category. Nếu tính mean trên toàn bộ dữ liệu rồi chia CV, nhãn validation đã được dùng để tạo feature validation và train.

Các lựa chọn an toàn:

- Dùng encoder có cơ chế cross-fitting/out-of-fold phù hợp.
- Đặt encoder trong Pipeline và xác minh rõ cách encoder tạo encoding cho dữ liệu train.
- Dùng smoothing và xử lý category hiếm.
- Với target encoding thủ công, tạo encoding out-of-fold cho train và fit mapping cuối trên toàn bộ fold train để transform validation.

Chỉ đặt một transformer trong Pipeline chưa chắc đủ nếu transformer tự dùng nhãn của từng mẫu để encode chính mẫu đó theo cách gây target leakage. Cần kiểm tra hành vi fit_transform của encoder.

### 7.3. Feature engineering dựa trên toàn bộ dữ liệu

Một số feature engineering có thể vô tình nhìn về tương lai:

- Tính trung bình chi tiêu của khách hàng bằng toàn bộ giao dịch, bao gồm giao dịch sau thời điểm dự đoán.
- Tính số lần khiếu nại bằng toàn bộ vòng đời khách hàng.
- Dùng thống kê nhóm được tính từ cả train và validation khi nhóm có thể thay đổi theo thời gian.

Pipeline chỉ giúp fit đúng trong fold; nó không biết một cột có chứa thông tin tương lai hay không. Mỗi feature phải được định nghĩa theo thời điểm dự đoán (point-in-time correctness).

## 8. Cross-validation và GridSearchCV

Cross-validation chia dữ liệu train thành các fold. Mỗi lần, một fold làm validation và các fold còn lại làm train. Pipeline đảm bảo các bước preprocessing được fit lại trong phần train của từng lần.

### 8.1. Quy trình một fold

Với 5-fold CV:

1. Chia train thành 5 phần.
2. Chọn 4 phần làm fold train, 1 phần làm fold validation.
3. Clone và fit toàn bộ Pipeline trên 4 phần train.
4. Transform và dự đoán phần validation.
5. Lặp lại để mỗi phần làm validation đúng một lần.
6. Tổng hợp metric của 5 lần.

Mỗi fold có imputer, scaler, PCA, selector và encoder riêng. Không dùng transformer đã fit ở fold trước.

### 8.2. GridSearchCV chọn cả preprocessing

GridSearchCV tìm siêu tham số trong Pipeline. Ví dụ có thể đồng thời chọn số thành phần PCA và regularization của LogisticRegression:

\[
\text{PCA components}\times\text{model regularization}.
\]

Với mỗi tổ hợp, CV fit lại toàn bộ Pipeline trên từng fold. Điểm trung bình CV là cơ sở chọn cấu hình, không phải đánh giá cuối độc lập sau khi đã thử nhiều cấu hình.

### 8.3. refit sau khi chọn cấu hình

GridSearchCV với refit=True (mặc định) fit lại estimator tốt nhất trên toàn bộ dữ liệu được truyền vào search.fit. Nếu dữ liệu truyền vào là X_train, y_train, mô hình cuối sẽ fit trên toàn bộ train, bao gồm cả các fold validation đã dùng trong tuning.

Điều này là đúng: validation fold trong CV là một phần của tập phát triển, không phải test cuối. Test độc lập vẫn chưa được sử dụng.

### 8.4. Nested cross-validation

Khi cần ước lượng không thiên lệch hơn cho cả quy trình chọn mô hình/siêu tham số, có thể dùng nested CV:

- **Inner CV:** chọn preprocessing, số chiều, feature selection và estimator.
- **Outer CV:** đánh giá cấu hình được chọn trên fold outer validation chưa tham gia tuning.

Mỗi outer fold chạy một quá trình inner search riêng chỉ trên outer train. Điểm outer fold phản ánh cả quá trình chọn cấu hình, không chỉ một cấu hình cố định.

Nested CV tốn tính toán hơn và không phải lúc nào cũng cần nếu đã có test độc lập đủ lớn. Nhưng khi dữ liệu ít và quá trình tuning rộng, đây là lựa chọn hữu ích.

### 8.5. Sơ đồ fit đúng trong CV

~~~mermaid
flowchart TD
    A["Dữ liệu phát triển X, y"] --> B["Cross-validation splitter"]
    B --> C["Fold train"]
    B --> D["Fold validation"]
    C --> E["Fit imputer / encoder / scaler"]
    E --> F["Fit PCA / feature selector"]
    F --> G["Fit estimator"]
    D --> H["Transform bằng các bước đã fit"]
    G --> I["Predict validation"]
    H --> I
    I --> J["Tính metric"]
    J --> K["Lặp qua các fold và tổng hợp"]
~~~

## 9. Chọn splitter phù hợp

Pipeline không thể bù đắp một cách chia fold sai. Splitter phải mô phỏng đúng tình huống dự đoán.

### 9.1. Dữ liệu độc lập và cùng phân phối

Với các quan sát độc lập, có thể dùng:

- KFold cho hồi quy.
- StratifiedKFold cho phân loại, giữ tỷ lệ lớp gần tương tự giữa fold.
- RepeatedKFold hoặc RepeatedStratifiedKFold để xem độ biến thiên theo nhiều lần chia.

Shuffling và random_state giúp tái lập cách chia. Nếu dữ liệu đã có thứ tự thời gian hoặc nhóm, không nên dùng random split mặc định chỉ vì nó tiện.

### 9.2. Dữ liệu theo nhóm

Nếu mỗi khách hàng có nhiều dòng và mục tiêu là dự đoán khách hàng chưa từng thấy, dùng GroupKFold hoặc StratifiedGroupKFold nếu phù hợp phiên bản và cấu trúc nhãn.

Nhóm phải không giao nhau giữa train và validation. Nếu một khách hàng có 50 giao dịch, toàn bộ giao dịch của khách hàng đó thuộc cùng một fold.

Ví dụ:

~~~python
from sklearn.model_selection import GroupKFold, cross_val_score


group_cv = GroupKFold(n_splits=5)

scores = cross_val_score(
    pipeline,
    X,
    y,
    groups=customer_id,
    cv=group_cv,
    scoring="f1_macro",
)
~~~

Nếu mục tiêu là dự báo giao dịch tiếp theo của khách hàng đã biết, GroupKFold có thể không phản ánh đúng triển khai; khi đó cần split theo thời gian và đảm bảo chỉ dùng lịch sử quá khứ.

### 9.3. Dữ liệu theo thời gian

Với dự báo tương lai, dùng TimeSeriesSplit hoặc custom rolling/forward-chaining split:

~~~python
from sklearn.model_selection import TimeSeriesSplit, cross_val_score


time_cv = TimeSeriesSplit(n_splits=5)

scores = cross_val_score(
    pipeline,
    X_sorted_by_time,
    y_sorted_by_time,
    cv=time_cv,
    scoring="neg_root_mean_squared_error",
)
~~~

Trước khi dùng, sắp xếp dữ liệu theo thời gian và kiểm tra cửa sổ train/validation. Nếu nhãn có horizon dài hoặc feature có cửa sổ thời gian chồng lấn, có thể cần gap/embargo để ngăn thông tin gần tương lai lọt qua ranh giới fold.

### 9.4. Dữ liệu không gian hoặc theo thiết bị

Nếu các điểm gần nhau có tương quan không gian, có thể dùng spatial block split hoặc holdout theo khu vực. Với cảm biến, thiết bị hoặc bệnh nhân, chia theo group nếu mục tiêu là đối tượng mới.

### 9.5. Stratification không sửa leakage

StratifiedKFold chỉ cố giữ tỷ lệ lớp giữa các fold. Nó không đảm bảo các khách hàng độc lập, không giữ thứ tự thời gian và không ngăn feature tương lai. Chọn splitter theo cấu trúc dữ liệu trước khi chọn scoring.

## 10. Quy trình hoàn chỉnh từ train đến test

Một quy trình đáng tin cậy cần giữ ranh giới rõ giữa dữ liệu phát triển và test cuối.

### 10.1. Tách test trước khi khám phá và tuning

Với bài toán dự đoán inductive:

1. Xác định đơn vị quan sát, thời điểm dự đoán và nhãn mục tiêu.
2. Tạo test độc lập theo split phù hợp.
3. Không dùng test để chọn feature, scaler, PCA, số chiều, tham số mô hình hoặc threshold.
4. Dùng CV trên train để lựa chọn toàn bộ Pipeline.
5. Fit lại cấu hình tốt nhất trên toàn bộ train.
6. Đánh giá test sau khi khóa quy trình.

Nếu cần kiểm tra nhiều phương án trên test, test dần trở thành validation. Khi đó cần một tập đánh giá mới hoặc một thiết kế nested CV phù hợp.

### 10.2. Ví dụ end-to-end với PCA

~~~python
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.model_selection import (
    GridSearchCV,
    StratifiedKFold,
    train_test_split,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


# X và y là dữ liệu ban đầu, chưa fit preprocessing.
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("pca", PCA()),
    ("model", LogisticRegression(max_iter=2000)),
])

search = GridSearchCV(
    pipeline,
    param_grid={
        "pca__n_components": [0.80, 0.90, 0.95],
        "model__C": [0.1, 1.0, 10.0],
    },
    scoring="f1_macro",
    cv=StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=42,
    ),
    refit=True,
    n_jobs=-1,
)

search.fit(X_train, y_train)

best_pipeline = search.best_estimator_
test_prediction = best_pipeline.predict(X_test)

print("Best parameters:", search.best_params_)
print("Mean CV macro-F1:", search.best_score_)
print("Test macro-F1:", f1_score(
    y_test,
    test_prediction,
    average="macro",
))
print(classification_report(y_test, test_prediction))
~~~

Ví dụ giả định bài toán phân loại có đủ mẫu của từng lớp để stratified 5-fold hoạt động. Nếu số mẫu của lớp hiếm quá ít, cần giảm số fold hoặc chọn cách đánh giá phù hợp.

### 10.3. Dự đoán dữ liệu mới

Sau khi GridSearchCV với refit=True hoàn tất, best_pipeline đã được fit trên toàn bộ X_train, y_train. Với dữ liệu mới:

~~~python
new_predictions = best_pipeline.predict(X_new)
~~~

Không fit lại imputer, scaler hoặc PCA trên X_new. Pipeline tự áp dụng đúng tham số đã học trong train. Nếu cần retrain khi có dữ liệu mới, phải thực hiện một quy trình huấn luyện mới với dữ liệu được phép và đánh giá lại.

### 10.4. Nếu cần calibration hoặc threshold

Calibration và chọn threshold cũng là một phần của quy trình học:

- Calibrator phải fit từ dữ liệu train/validation phù hợp, không dùng test.
- Nếu dùng CalibratedClassifierCV, estimator cần được truyền vào dưới dạng Pipeline đầy đủ để preprocessing được fit bên trong từng fold calibration.
- Threshold tối ưu theo chi phí phải được chọn bằng validation hoặc out-of-fold predictions của train.
- Khóa threshold trước khi đánh giá test.

Không dùng test probability để chọn threshold rồi báo metric trên chính test đó.

## 11. Trường hợp đặc biệt: unsupervised và transductive learning

Một phép biến đổi không dùng nhãn vẫn có thể leakage trong đánh giá inductive. Tuy nhiên, có bài toán transductive trong đó toàn bộ tập không nhãn cần phân tích đã có sẵn tại thời điểm xây dựng embedding.

### 11.1. Inductive evaluation

Trong inductive setting, mục tiêu là học từ train và áp dụng cho mẫu chưa thấy. Khi đó:

- PCA chỉ fit trên train.
- Scaler chỉ fit trên train.
- Clustering/embedding học từ train chỉ được transform hoặc mở rộng theo cơ chế đã định cho validation/test.
- Test không được tham gia học cấu trúc dữ liệu.

Đây là giả định mặc định của bài học khi nói đến tránh leakage.

### 11.2. Transductive setting

Trong transductive setting, toàn bộ các điểm cần phân tích có thể đã biết trước nhưng nhãn chưa biết. Một số thuật toán như spectral clustering xây embedding trên graph của toàn bộ tập điểm cần phân cụm. Dùng tất cả các điểm không nhãn có thể hợp lệ nếu đó đúng là tình huống triển khai.

Nhưng không được lấy điểm số trong setting này rồi tuyên bố hiệu năng inductive trên dữ liệu tương lai. Thiết kế đánh giá phải mô phỏng đúng lượng dữ liệu không nhãn mà hệ thống được phép nhìn thấy.

### 11.3. Unsupervised preprocessing vẫn cần kỷ luật

PCA, imputation, scaling và feature selection không giám sát vẫn học phân phối dữ liệu. Nếu validation/test đại diện cho môi trường tương lai và không có sẵn khi fit, phải giữ chúng ngoài quá trình fit transformer.

## 12. Kiểm tra và phát hiện leakage

Không có một metric đơn lẻ nào chứng minh không có leakage. Có thể dùng các kiểm tra sau để tìm dấu hiệu bất thường.

### 12.1. So sánh pipeline đúng và preprocessing toàn cục

Nếu điểm số tăng mạnh khi fit preprocessing trước CV, đó là tín hiệu cần điều tra. Tuy nhiên, chênh lệch nhỏ không chứng minh không có leakage; chênh lệch lớn cũng cần xem cấu trúc dữ liệu và độ biến thiên.

### 12.2. Kiểm tra feature theo thời điểm

Với từng feature, hỏi:

- Giá trị có sẵn tại thời điểm dự đoán không?
- Có dùng dữ liệu tương lai hoặc nhãn được cập nhật sau đó không?
- Có tổng hợp từ cả vòng đời đối tượng không?
- Có dùng thông tin từ tập validation/test để tạo mapping không?

### 12.3. Kiểm tra trùng lặp và nhóm

- Tìm bản ghi trùng hoặc gần trùng giữa train và test.
- Kiểm tra ID khách hàng/thiết bị có xuất hiện ở nhiều fold không.
- Xác nhận cùng một sự kiện không bị chia thành nhiều bản ghi nằm ở các tập khác nhau.
- Với dữ liệu thời gian, xác nhận thứ tự và cửa sổ quan sát.

### 12.4. Sanity check

Các dấu hiệu đáng ngờ:

- Điểm CV gần tuyệt đối trong bài toán vốn khó.
- Feature importance tập trung vào ID hoặc cột được tạo sau sự kiện.
- Kết quả giảm mạnh khi dùng group/time split.
- Validation cao bất thường nhưng production thấp.
- Một feature gần như mã hóa trực tiếp target.

Có thể thử baseline đơn giản, bỏ feature nghi ngờ và đánh giá lại. Không xóa feature chỉ vì nó mạnh; cần xác minh tính hợp lệ về thời điểm và nguồn dữ liệu.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Fit imputer trên toàn bộ X trước CV | Validation góp phần quyết định median/mode. | Đặt imputer trong Pipeline. |
| Scale toàn bộ dữ liệu trước khi chia fold | Mean và variance của validation lọt vào train. | Fit scaler riêng trong từng fold train. |
| Fit PCA trước CV | Components phản ánh cả validation. | Đặt PCA sau scaler trong Pipeline. |
| Chọn feature bằng toàn bộ y trước CV | Nhãn validation ảnh hưởng danh sách feature. | Đặt selector trong Pipeline. |
| Fit TF-IDF/vocabulary toàn corpus | Document frequency và vocabulary nhìn thấy validation. | Đặt vectorizer trong Pipeline. |
| SMOTE trước cross-validation | Mẫu tổng hợp/bản sao có thể lọt vào cả train và validation. | Dùng imblearn Pipeline để resample trong fold train. |
| Chỉ đặt classifier trong Pipeline | Preprocessing bên ngoài vẫn có thể leakage. | Đóng gói toàn bộ bước học tham số vào Pipeline. |
| Dùng Pipeline nhưng feature đã chứa tương lai | Leakage tồn tại trước khi Pipeline nhận dữ liệu. | Xây feature point-in-time đúng. |
| Random KFold cho dữ liệu cùng khách hàng | Cùng thực thể xuất hiện ở cả train và validation. | GroupKFold hoặc splitter theo mục tiêu. |
| Random split cho dự báo tương lai | Dữ liệu tương lai có thể tham gia huấn luyện. | TimeSeriesSplit/forward chaining. |
| Dùng test để chọn số chiều/threshold | Test trở thành validation. | Chọn trên CV/validation; test xác nhận cuối. |
| Target encoder dùng nhãn của chính dòng để encode dòng đó | Target leakage ở bước feature engineering. | Dùng out-of-fold/cross-fitting đúng cách. |
| Cho rằng transformer không giám sát thì không thể leakage | Thống kê X của validation vẫn ảnh hưởng fit. | Fit transformer trong fold train cho inductive evaluation. |
| Dùng OOB như bằng chứng duy nhất không leakage | OOB không sửa sai split thời gian/nhóm hoặc preprocessing toàn cục. | Kiểm tra toàn quy trình và dùng splitter phù hợp. |
| Tuning quá nhiều cấu hình trên cùng CV | Chọn cấu hình quá khớp với CV. | Giới hạn lưới có căn cứ; dùng test độc lập hoặc nested CV. |

## 14. Checklist trước khi chạy Cross-validation

**Thiết kế đánh giá**

- [ ] Đã xác định đơn vị quan sát, target và thời điểm dự đoán.
- [ ] Đã tách test độc lập trước khi tuning.
- [ ] Splitter phản ánh dữ liệu độc lập, nhóm, thời gian hoặc không gian.
- [ ] Đã kiểm tra duplicate và overlap giữa các fold.

**Preprocessing**

- [ ] Imputation nằm trong Pipeline.
- [ ] Scaling/normalization nằm trong Pipeline.
- [ ] Encoding và vocabulary nằm trong Pipeline.
- [ ] PCA/SVD/manifold reduction nằm trong Pipeline hoặc quy trình transductive được mô tả rõ.
- [ ] Feature selection nằm trong Pipeline.
- [ ] Resampling chỉ chạy trên fold train.
- [ ] Target encoding dùng cross-fitting/out-of-fold đúng cách.
- [ ] Feature engineering không dùng thông tin sau prediction time.

**Model selection**

- [ ] GridSearchCV nhận toàn bộ Pipeline.
- [ ] Tham số transformer được tuning qua tên bước đúng.
- [ ] Số chiều và số feature hợp lệ trong mọi fold.
- [ ] Metric phản ánh chi phí sai lầm.
- [ ] Đã cân nhắc nested CV nếu tuning rộng và dữ liệu ít.

**Đánh giá cuối và triển khai**

- [ ] Cấu hình được chốt bằng dữ liệu phát triển.
- [ ] Pipeline được refit trên toàn bộ train.
- [ ] Test chỉ được đánh giá sau khi khóa quy trình.
- [ ] Dữ liệu mới chỉ gọi transform/predict, không fit preprocessing lại.
- [ ] Lưu pipeline, tham số, phiên bản thư viện, splitter và seed.

## 15. Bài tập thực hành

Các số liệu trong bài tập là **giả định để luyện tập**, không phải kết quả từ một hệ thống thực tế.

### Bài A — Nhận diện leakage của StandardScaler

Một tập có 10 quan sát. Nhóm nghiên cứu fit StandardScaler trên cả 10 dòng, sau đó chạy 5-fold CV cho LogisticRegression.

1. Thống kê nào của validation đã tham gia fit scaler?
2. Vì sao điểm CV không còn là ước lượng đúng cho quy trình inductive?
3. Cách sửa trong scikit-learn là gì?

### Bài B — PCA trước hay trong CV?

Một bộ dữ liệu có 200 đặc trưng. Nhóm nghiên cứu fit PCA giữ 20 components trên toàn bộ X, sau đó cross-validation classifier.

1. PCA đã học thông tin gì từ validation?
2. Việc PCA không dùng y có làm quy trình an toàn không?
3. Viết thứ tự Pipeline đúng.

### Bài C — Feature selection

Một bộ dữ liệu có 5.000 đặc trưng và 120 mẫu. Nhóm chọn 30 feature có ANOVA F-score cao nhất bằng toàn bộ X, y, sau đó đánh giá 5-fold CV.

1. Vì sao kết quả có thể rất cao một cách giả tạo?
2. Selector phải được đặt ở đâu?
3. Vì sao rủi ro lớn hơn khi số feature rất lớn so với số mẫu?

### Bài D — Điền missing và chia nhóm

Mỗi khách hàng có 15 giao dịch. Một nhóm fit imputer trên toàn dữ liệu rồi dùng GroupKFold theo customer_id.

1. GroupKFold đã giải quyết vấn đề leakage nào?
2. Imputer vẫn gây leakage gì?
3. Quy trình đúng cần thay đổi thế nào?

### Bài E — Resampling

Một bộ dữ liệu mất cân bằng. Nhóm áp dụng SMOTE trên toàn bộ dữ liệu rồi mới chạy StratifiedKFold.

1. Vì sao validation có thể bị quá giống train?
2. Dùng loại Pipeline nào để đặt SMOTE đúng chỗ?
3. Fold validation có được resample không?

### Bài F — PCA và tuning

Một nhóm muốn thử PCA giữ 80%, 90%, 95% phương sai và LogisticRegression với C bằng 0,1; 1; 10.

1. Có bao nhiêu tổ hợp cấu hình?
2. Dùng công cụ nào để so sánh trong CV?
3. Tham số PCA được ghi trong param_grid theo tên nào nếu bước được đặt tên reduce?

### Bài G — Dữ liệu thời gian

Mô hình dự báo nhu cầu tuần tới. Nhóm dùng KFold(shuffle=True), đồng thời tính rolling mean của nhu cầu bằng cả chuỗi trước và sau tuần dự đoán.

1. Có những nguồn leakage nào?
2. Splitter nào phù hợp hơn?
3. Rolling feature phải được tính như thế nào?

### Bài H — Dữ liệu văn bản

Một pipeline phân loại văn bản dùng TfidfVectorizer và LogisticRegression. Nhóm fit TfidfVectorizer trên toàn corpus trước CV nhưng classifier nằm trong cross_val_score.

1. Vì sao vẫn leakage?
2. TfidfVectorizer cần nằm ở đâu?
3. Những thống kê nào của TF-IDF phải chỉ học từ fold train?

### Bài I — Nested CV

Một nhóm thử 300 cấu hình preprocessing và estimator, sau đó báo điểm CV tốt nhất làm hiệu năng tổng quát hóa.

1. Vì sao điểm tốt nhất có thể lạc quan?
2. Nested CV chia vai trò inner và outer như thế nào?
3. Khi đã có test độc lập đủ lớn, có bắt buộc phải dùng nested CV không?

### Bài J — Dự đoán dữ liệu mới

GridSearchCV với Pipeline có refit=True đã fit trên X_train. Nhóm muốn dự đoán X_new và định gọi fit_transform scaler rồi transform PCA trước khi predict.

1. Có cần fit lại scaler/PCA không?
2. Lệnh dự đoán nào nên dùng?
3. Vì sao tự fit lại có thể làm sai không gian feature?

## 16. Gợi ý đáp án và tự đối chiếu

**Bài A.**

1. Mean và standard deviation của cả train lẫn validation.
2. Mỗi fold validation đã ảnh hưởng tới cách biểu diễn dữ liệu dùng để train; đánh giá không còn mô phỏng một transformer chưa nhìn thấy validation.
3. Đặt StandardScaler và LogisticRegression trong cùng Pipeline rồi truyền Pipeline vào cross_val_score.

**Bài B.**

1. PCA học covariance/correlation structure và các principal directions từ cả validation.
2. Không. Unsupervised không đồng nghĩa không leakage trong inductive evaluation.
3. Imputer nếu cần → scaler → PCA → classifier, tất cả trong Pipeline.

**Bài C.**

1. Nhãn validation đã được dùng để chọn feature, nên các feature có tương quan ngẫu nhiên với target trong validation được ưu tiên.
2. Đặt SelectKBest trong Pipeline trước classifier.
3. Khi số feature rất lớn, nhiều feature có thể tương quan ngẫu nhiên với nhãn; chọn trên toàn bộ dữ liệu dễ khai thác các tương quan ngẫu nhiên đó.

**Bài D.**

1. GroupKFold ngăn cùng customer_id xuất hiện đồng thời trong fold train và validation.
2. Imputer fit trên toàn dữ liệu vẫn học median/mode từ validation.
3. Đặt imputer trong Pipeline và truyền groups vào GroupKFold; mỗi fold tự fit imputer trên nhóm train.

**Bài E.**

1. Mẫu gốc hoặc điểm tổng hợp có thể gần như trùng/được tạo từ quan sát nằm ở validation, làm metric lạc quan.
2. Dùng imblearn.pipeline.Pipeline.
3. Không. SMOTE chỉ chạy trong fold train; validation giữ phân bố tự nhiên để đánh giá.

**Bài F.**

1. Có \(3\times3=9\) tổ hợp.
2. GridSearchCV với Pipeline chứa scaler, PCA và LogisticRegression.
3. reduce__n_components.

**Bài G.**

1. KFold trộn quá khứ/tương lai; rolling mean dùng cả quan sát sau thời điểm dự đoán.
2. TimeSeriesSplit hoặc forward-chaining theo thời gian.
3. Chỉ dùng lịch sử có trước prediction time; có thể shift chuỗi trước khi rolling và dùng gap/embargo nếu horizon/cửa sổ chồng lấn.

**Bài H.**

1. TfidfVectorizer đã học vocabulary và document frequency từ validation.
2. Đặt TfidfVectorizer và classifier trong cùng Pipeline.
3. Vocabulary, document frequency và inverse document frequency.

**Bài I.**

1. Việc chọn tốt nhất trong 300 cấu hình thích nghi với các fold validation; điểm cực đại có thể phản ánh cả nhiễu.
2. Inner CV chọn cấu hình trên outer train; outer validation chỉ đánh giá cấu hình được chọn mà không tham gia tuning.
3. Không bắt buộc. Test độc lập đủ lớn có thể xác nhận quy trình; nested CV hữu ích khi cần ước lượng toàn bộ quy trình lựa chọn hoặc không có holdout độc lập đáng tin.

**Bài J.**

1. Không. Pipeline đã giữ scaler/PCA được fit trong quá trình refit trên toàn train.
2. best_pipeline.predict(X_new).
3. Fit lại scaler/PCA trên dữ liệu mới tạo hệ tọa độ và components khác với classifier đã học, khiến vector feature không cùng không gian.

## 17. Ghi nhớ

- **Data leakage** xảy ra khi thông tin validation/test hoặc thông tin tương lai ảnh hưởng tới preprocessing, feature engineering, lựa chọn mô hình hay fit estimator.
- Mọi transformer học tham số từ dữ liệu — imputer, scaler, encoder, vectorizer, PCA, SVD, feature selector — phải fit trên fold train trong inductive CV.
- **Pipeline** đóng gói preprocessing và estimator; truyền toàn bộ Pipeline vào cross_val_score/GridSearchCV để từng fold tự fit các bước.
- **ColumnTransformer** áp dụng các pipeline riêng cho nhóm cột số, categorical và văn bản.
- Resampling như SMOTE chỉ chạy trên fold train và cần imblearn Pipeline; target encoding cần cross-fitting để tránh dùng nhãn của chính dòng.
- Pipeline không sửa leakage do feature chứa dữ liệu tương lai hoặc splitter không phản ánh nhóm/thời gian; cần point-in-time feature engineering và splitter phù hợp.
- GridSearchCV có thể tuning cả preprocessing và estimator; nested CV đánh giá toàn bộ quy trình chọn cấu hình khi cần.
- Với inductive evaluation, transformer không giám sát cũng chỉ fit trên train. Transductive learning là trường hợp riêng và phải được mô tả đúng.
- Sau khi chọn cấu hình, refit Pipeline trên toàn bộ train, đánh giá test độc lập và chỉ transform/predict dữ liệu mới bằng pipeline đã fit.
- Trong module **AI_MACHINE_LEARNING**, đặt phép biến đổi trong pipeline cross-validation là nguyên tắc thiết yếu để điểm đánh giá phản ánh đúng khả năng khái quát hóa của mô hình.
