# Chọn đặc trưng bên trong cross-validation để tránh thiên lệch đánh giá

## 1. Vì sao vị trí chọn đặc trưng lại quan trọng?

Giả sử một nhóm xây dựng mô hình dự đoán khách hàng có rời bỏ dịch vụ hay không. Bộ dữ liệu có 5.000 khách hàng và 2.000 đặc trưng, trong đó chỉ một phần nhỏ thực sự liên quan đến mục tiêu. Nhóm muốn chọn 20 đặc trưng tốt nhất rồi đánh giá mô hình bằng cross-validation.

Nếu nhóm tính điểm liên hệ giữa **toàn bộ đặc trưng và toàn bộ nhãn** trước khi chia fold, thông tin nhãn của những mẫu sau này nằm trong validation đã tham gia chọn đặc trưng. Khi mô hình được đánh giá trên fold đó, nó đã gián tiếp biết những đặc trưng nào có vẻ phù hợp với nhãn validation.

Điểm cross-validation khi ấy thường lạc quan hơn khả năng dự đoán trên dữ liệu mới. Đây là một dạng **data leakage** và **selection bias**.

**Feature selection (chọn đặc trưng)** là quá trình chọn một tập con các đặc trưng ban đầu để huấn luyện mô hình. Khi lựa chọn dựa trên dữ liệu, phép chọn phải được học **chỉ từ phần train của từng fold**. Nếu số lượng đặc trưng, phương pháp chọn hoặc tham số của mô hình cũng được điều chỉnh, cần tách phần chọn cấu hình khỏi phần đánh giá cuối.

Trong module **AI_MACHINE_LEARNING**, người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Bài học này tập trung vào một nguyên tắc đánh giá quan trọng: **toàn bộ quy trình chọn đặc trưng phải nằm bên trong cross-validation**, để điểm số phản ánh đúng quy trình sẽ được áp dụng cho dữ liệu chưa thấy.

Sau bài học, người học có thể:

1. Giải thích vì sao chọn đặc trưng trước cross-validation gây rò rỉ thông tin.
2. Phân biệt đánh giá một pipeline đã cố định với đánh giá quy trình có tuning số lượng đặc trưng và siêu tham số.
3. Dùng Pipeline để fit tiền xử lý và feature selector riêng trong từng fold.
4. Thiết kế nested cross-validation với inner CV để lựa chọn và outer CV để ước lượng khả năng tổng quát hóa.
5. Chọn splitter phù hợp với phân loại, dữ liệu nhóm và dữ liệu thời gian.
6. Phân tích độ ổn định của tập đặc trưng được chọn và báo cáo kết quả một cách trung thực.

## 2. Feature selection và cross-validation

### 2.1. Chọn đặc trưng là một bước học từ dữ liệu

Giả sử có ma trận đặc trưng:

**X ∈ Rⁿˣᵖ**

và vector nhãn:

**y ∈ {0,1}ⁿ**.

Trong đó n là số quan sát, p là số đặc trưng. Một thuật toán chọn đặc trưng có thể nhận X và y rồi trả về một tập chỉ số:

**S = SelectFeatures(X, y, λ)**,

với λ là tham số của phương pháp, ví dụ số đặc trưng k cần giữ lại.

Nếu dùng SelectKBest với kiểm định F, thuật toán tính điểm liên hệ giữa từng cột Xⱼ và nhãn y, sau đó giữ k cột có điểm cao nhất.

Điểm quan trọng là **S phụ thuộc vào dữ liệu đã dùng để fit selector**. Khi nhãn của validation tham gia vào phép tính điểm, validation không còn độc lập với quá trình huấn luyện.

### 2.2. Cross-validation đánh giá điều gì?

Trong k-fold cross-validation:

1. Chia dữ liệu thành k phần.
2. Mỗi lượt giữ một phần làm validation.
3. Dùng k−1 phần còn lại để fit mô hình.
4. Dự đoán trên phần giữ lại.
5. Tổng hợp metric của các lượt.

Mục tiêu là ước lượng hiệu năng của **quy trình huấn luyện** trên dữ liệu chưa được dùng để fit.

Một quy trình huấn luyện thực tế không chỉ gồm estimator cuối cùng. Nó có thể bao gồm:

- Điền giá trị thiếu.
- Mã hóa category.
- Scaling.
- Lọc đặc trưng có phương sai thấp.
- Chọn đặc trưng theo nhãn.
- Giảm chiều.
- Cân bằng lớp.
- Tuning siêu tham số.
- Huấn luyện bộ phân loại.

Mọi bước học tham số từ dữ liệu phải được fit trong phần train tương ứng của từng fold. Đó là lý do nên đóng gói các bước vào **Pipeline**.

### 2.3. Rò rỉ xảy ra như thế nào?

~~~text
Dữ liệu đầy đủ X, y
       |
       v
Chọn đặc trưng bằng toàn bộ X, y
       |
       v
Chia cross-validation
       |
       +-------------------------+
       |                         |
       v                         v
  Fold train                Fold validation
  Huấn luyện                 Đánh giá
       |                         ^
       +-------------------------+
                                 |
                  Nhãn validation đã ảnh hưởng
                  tới tập đặc trưng được chọn
~~~

Validation đã tác động đến lựa chọn đặc trưng trước khi được dùng để đánh giá. Vì thế điểm validation không còn là đánh giá độc lập.

Cần phân biệt:

- **Feature list cố định từ kiến thức nghiệp vụ trước khi xem tập dữ liệu:** có thể áp dụng giống nhau cho mọi fold nếu quy tắc thực sự độc lập với dữ liệu đánh giá.
- **Feature selection học từ X hoặc y của dataset:** phải fit riêng trong từng fold.
- **Chọn số lượng đặc trưng k dựa trên điểm CV:** k là siêu tham số, cần được lựa chọn trong inner CV nếu muốn có ước lượng outer CV ít thiên lệch.

Ngay cả selector không dùng y, như VarianceThreshold, vẫn học thống kê từ X. Fit nó trên toàn bộ dữ liệu trước khi cross-validation cũng làm validation tham gia vào tiền xử lý.

## 3. Ví dụ sai: chọn đặc trưng trước khi chia fold

Đoạn mã sau minh họa lỗi thường gặp:

~~~python
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.model_selection import cross_val_score
from sklearn.linear_model import LogisticRegression

selector = SelectKBest(
    score_func=f_classif,
    k=20,
)

# Sai: selector nhìn thấy toàn bộ X và y,
# bao gồm cả nhãn của những mẫu sẽ làm validation.
X_selected = selector.fit_transform(X, y)

model = LogisticRegression(max_iter=2000)

scores = cross_val_score(
    model,
    X_selected,
    y,
    cv=5,
    scoring="roc_auc",
)
~~~

Khi gọi fit_transform, SelectKBest dùng toàn bộ y để xếp hạng đặc trưng. Sau đó cross_val_score chỉ chia ma trận đã được chọn; nó không thể hoàn tác việc validation đã tham gia lựa chọn.

Vấn đề không biến mất chỉ vì estimator cuối cùng được fit riêng trong từng fold. Leakage đã xảy ra **trước** lúc chia fold.

### 3.1. Lỗi tương tự với scaling và các bước tiền xử lý

Ví dụ:

~~~python
from sklearn.preprocessing import StandardScaler

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

# Sau đó mới cross-validation trên X_scaled.
~~~

StandardScaler không dùng y, nhưng mean và standard deviation đã được tính từ cả validation. Đây vẫn là việc học tham số tiền xử lý từ dữ liệu đánh giá.

Các bước có thể gây leakage nếu fit trước CV gồm:

- Imputation học median, mean hoặc mode.
- Scaling học mean/std, min/max, median/IQR.
- Feature selection dựa trên điểm thống kê.
- PCA học các thành phần chính.
- Target encoding.
- Chọn ngưỡng hoặc binning dựa trên phân phối dữ liệu.
- Resampling dữ liệu mất cân bằng.

Cách sửa là đặt những bước này vào Pipeline để cross-validation điều khiển thời điểm fit.

## 4. Pipeline: đặt selector bên trong mỗi fold

### 4.1. Cấu trúc đúng

Pipeline cho phép khai báo tuần tự các bước tiền xử lý, chọn đặc trưng và mô hình:

~~~text
Fold train
    |
    v
Imputer.fit
    |
    v
Scaler.fit
    |
    v
Selector.fit(X_train, y_train)
    |
    v
Classifier.fit
    |
    v
------------------------------ ranh giới đánh giá
    |
Fold validation
    |
    v
Imputer.transform
    |
    v
Scaler.transform
    |
    v
Selector.transform
    |
    v
Classifier.predict / predict_proba
~~~

Ở mỗi fold, selector chỉ nhìn thấy X_train và y_train của fold đó. Khi validation đi qua Pipeline, nó chỉ được transform bằng selector đã fit trên train.

### 4.2. Ví dụ Pipeline với SelectKBest

~~~python
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score, StratifiedKFold

pipeline = Pipeline(
    steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("selector", SelectKBest(
            score_func=f_classif,
            k=20,
        )),
        ("model", LogisticRegression(max_iter=2000)),
    ]
)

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
    scoring="roc_auc",
)

print("AUC từng fold:", scores)
print("AUC trung bình:", scores.mean())
print("Độ lệch chuẩn:", scores.std())
~~~

Khi truyền **toàn bộ Pipeline** vào cross_val_score, mỗi fold tạo một bản Pipeline được fit riêng. Imputer, scaler, selector và classifier đều chỉ học từ phần train của fold đó.

Ví dụ này đánh giá pipeline với k=20 đã được chọn trước. Nếu k=20 được quyết định sau khi thử nhiều giá trị k trên cùng CV rồi lấy điểm cao nhất, điểm CV đó đã tham gia vào quyết định chọn cấu hình. Khi cần đánh giá cả quy trình tuning, hãy dùng nested CV.

### 4.3. Thứ tự bước trong Pipeline

Thứ tự phụ thuộc phương pháp và loại dữ liệu:

- Imputer thường cần trước selector hoặc scaler nếu các bước sau không chấp nhận missing.
- Scaler thường đặt trước các phương pháp chọn đặc trưng hoặc mô hình nhạy với thang đo.
- SelectKBest với kiểm định F đơn biến có thể không đổi thứ hạng khi chỉ scale tuyến tính từng cột, nhưng vẫn phải đặt trong fold vì nó dùng y.
- Một số selector dựa trên mô hình cần scaling trước, ví dụ RFE với Logistic Regression có regularization.
- Nếu dữ liệu có số và category, cần ColumnTransformer để mỗi loại cột được xử lý phù hợp.

Không có thứ tự duy nhất cho mọi selector. Hãy hiểu đầu vào mà mỗi bước yêu cầu và bảo đảm mọi bước fit dữ liệu đều nằm trong ranh giới train của fold.

## 5. Nested cross-validation: tách lựa chọn và đánh giá

### 5.1. Vì sao cần hai vòng CV?

Giả sử ta thử k = 5, 10, 20, 40 và nhiều giá trị regularization C. Nếu chạy CV trên toàn bộ dữ liệu để chọn tổ hợp tốt nhất rồi báo chính điểm CV cao nhất, ta đã chọn cấu hình dựa trên chính các điểm dùng để đánh giá.

Ngay cả khi selector nằm trong Pipeline, việc **tuning k trên cùng CV rồi báo max score của CV đó** vẫn tạo thiên lệch lựa chọn mô hình.

Nested cross-validation dùng hai vòng:

- **Inner CV:** chỉ dùng outer-train để chọn feature selector, số lượng đặc trưng, siêu tham số và cấu hình mô hình.
- **Outer CV:** đánh giá pipeline đã được lựa chọn từ inner CV trên outer-validation chưa từng tham gia lựa chọn.

### 5.2. Sơ đồ nested CV

~~~text
Toàn bộ dữ liệu
      |
      v
+---------------- Outer CV ----------------+
|                                          |
|  Outer train                 Outer test  |
|      |                           ^       |
|      v                           |       |
|  +------ Inner CV ------+        |       |
|  |                      |        |       |
|  | Chia inner train/val |        |       |
|  |                      |        |       |
|  | Fit preprocessing    |        |       |
|  | Chọn features        |        |       |
|  | Chọn k và model params|       |       |
|  +----------+-----------+        |       |
|             |                    |       |
|             v                    |       |
|  Refit pipeline tốt nhất         |       |
|  trên toàn bộ outer train        |       |
|             |                    |       |
|             +---- predict -------+       |
|                                          |
+------------------------------------------+
      |
      v
Tổng hợp metric trên các outer test folds
      |
      v
Ước lượng hiệu năng của quy trình lựa chọn
~~~

### 5.3. Các bước cụ thể

Với mỗi outer fold:

1. Tách outer-train và outer-test.
2. Chỉ đưa outer-train vào inner CV.
3. Với từng cấu hình, fit Pipeline trên inner-train; đánh giá trên inner-validation.
4. Chọn cấu hình có metric inner CV tốt nhất theo tiêu chí đã định.
5. GridSearchCV refit cấu hình tốt nhất trên toàn outer-train.
6. Dùng pipeline đã refit dự đoán outer-test.
7. Lưu metric outer-test và cấu hình được chọn.

Lặp lại cho các outer fold. Các điểm outer-test được tổng hợp để ước lượng hiệu năng của **quy trình chọn đặc trưng và tuning**, không phải chỉ của một tập đặc trưng cố định.

### 5.4. Vì sao outer test không được tham gia chọn k?

Outer-test đóng vai trò mô phỏng dữ liệu mới. Nếu dùng điểm outer-test để chọn k, chọn thuật toán hoặc sửa quy tắc rồi vẫn báo chính điểm đó là đánh giá cuối, outer-test đã bị dùng để ra quyết định.

Inner CV là nơi lựa chọn. Outer CV là nơi đánh giá. Ranh giới này phải được giữ trong toàn bộ quá trình thử nghiệm.

## 6. Python: nested CV với SelectKBest và Logistic Regression

Ví dụ sau tạo dữ liệu phân loại giả lập, sau đó so sánh số đặc trưng k và mức regularization C. Tất cả bước imputation, scaling và selection nằm trong Pipeline.

~~~python
import numpy as np

from sklearn.datasets import make_classification
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import (
    StratifiedKFold,
    GridSearchCV,
    cross_validate,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# Dữ liệu giả lập: 40 đặc trưng, chỉ một phần mang tín hiệu.
X, y = make_classification(
    n_samples=1200,
    n_features=40,
    n_informative=8,
    n_redundant=8,
    n_repeated=0,
    n_classes=2,
    weights=[0.7, 0.3],
    random_state=42,
)

feature_names = np.array(
    [f"x{i}" for i in range(X.shape[1])]
)

# Mỗi bước được fit lại trong từng fold.
pipeline = Pipeline(
    steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("selector", SelectKBest(
            score_func=f_classif,
        )),
        ("model", LogisticRegression(
            max_iter=2000,
        )),
    ]
)

# k và C đều là lựa chọn được thực hiện trong inner CV.
param_grid = {
    "selector__k": [5, 10, 20, "all"],
    "model__C": [0.1, 1.0, 10.0],
}

inner_cv = StratifiedKFold(
    n_splits=4,
    shuffle=True,
    random_state=7,
)

outer_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

inner_search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="roc_auc",
    cv=inner_cv,
    refit=True,
    n_jobs=-1,
)

# Outer CV chỉ đánh giá kết quả đã được chọn từ inner CV.
# Để tránh oversubscription, vòng ngoài chạy tuần tự.
nested_scores = cross_validate(
    estimator=inner_search,
    X=X,
    y=y,
    scoring="roc_auc",
    cv=outer_cv,
    return_estimator=True,
    n_jobs=1,
)

outer_auc = nested_scores["test_score"]

print("Outer AUC từng fold:", np.round(outer_auc, 4))
print("Nested CV AUC trung bình:", outer_auc.mean())
print("Độ lệch chuẩn outer folds:", outer_auc.std())

# Xem cấu hình và tập đặc trưng được chọn trong mỗi outer fold.
for fold_number, fitted_search in enumerate(
    nested_scores["estimator"],
    start=1,
):
    best_pipeline = fitted_search.best_estimator_
    selector = best_pipeline.named_steps["selector"]
    selected_names = feature_names[selector.get_support()]

    print(f"\nOuter fold {fold_number}")
    print("Best params:", fitted_search.best_params_)
    print("Selected features:", selected_names.tolist())
~~~

### 6.1. Đọc kết quả đúng cách

- **nested_scores["test_score"]** chứa metric trên từng outer-test fold. Đây là phần dùng để ước lượng khả năng tổng quát hóa của toàn bộ quy trình.
- **fitted_search.best_params_** cho biết cấu hình được chọn bằng inner CV của outer fold tương ứng.
- **best_estimator_** là Pipeline đã được refit trên toàn outer-train sau khi inner CV chọn cấu hình.
- **selector.get_support()** cho biết các cột được chọn trong pipeline của fold đó.

Tập đặc trưng có thể khác giữa các outer fold. Điều này bình thường vì mỗi fold có tập train khác nhau. Không nên ép mọi fold dùng cùng một tập đặc trưng bằng cách chọn một lần trên toàn bộ dữ liệu trước khi CV.

### 6.2. Vì sao không báo best_score_ làm kết quả cuối?

**best_score_** của GridSearchCV là điểm inner CV tốt nhất trong số các cấu hình đã thử. Vì ta chọn cấu hình có điểm cao nhất, điểm đó có xu hướng lạc quan do quá trình lựa chọn.

Điểm **outer test_score** mới là đánh giá trên dữ liệu không tham gia chọn cấu hình trong outer fold. Vì vậy, không thay nested CV bằng việc lấy best_score_ của lần GridSearchCV chạy trên toàn bộ dữ liệu rồi báo như hiệu năng tổng quát hóa.

### 6.3. Fit mô hình cuối sau khi đã đánh giá

Khi đã hoàn thành đánh giá quy trình bằng nested CV và chốt phương pháp, có thể chạy GridSearchCV trên toàn bộ tập phát triển để chọn cấu hình cuối cùng:

~~~python
final_search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="roc_auc",
    cv=inner_cv,
    refit=True,
    n_jobs=-1,
)

# X_dev, y_dev là toàn bộ dữ liệu được phép dùng để phát triển.
final_search.fit(X_dev, y_dev)

final_model = final_search.best_estimator_

# Nếu có external test chưa từng được dùng để lựa chọn:
# from sklearn.metrics import roc_auc_score
# test_probability = final_model.predict_proba(X_test)[:, 1]
# external_test_auc = roc_auc_score(y_test, test_probability)
~~~

Nếu có external test, chỉ dùng nó sau khi đã khóa pipeline và cấu hình. Nếu không có external test, nested CV cung cấp ước lượng cho quy trình; mô hình cuối có thể được fit trên toàn bộ dữ liệu phát triển bằng quy trình tuning đã định.

**Không báo final_search.best_score_ như một đánh giá độc lập cuối cùng.** Đó vẫn là điểm inner CV dùng để chọn cấu hình.

## 7. Các phương pháp chọn đặc trưng và cách đặt trong CV

### 7.1. Filter methods

Filter method chấm điểm từng đặc trưng bằng thống kê hoặc tiêu chí độc lập với mô hình cuối:

- **VarianceThreshold:** loại đặc trưng có phương sai thấp.
- **f_classif:** kiểm định F đơn biến cho phân loại.
- **f_regression:** kiểm định F cho hồi quy.
- **mutual_info_classif / mutual_info_regression:** ước lượng thông tin tương hỗ.
- **Chi-square:** có thể dùng với đặc trưng không âm và nhãn phân loại phù hợp.

Ưu điểm: nhanh, dễ áp dụng khi số đặc trưng lớn. Hạn chế: nhiều phương pháp đánh giá từng cột riêng lẻ, có thể bỏ qua tương tác giữa các đặc trưng.

Ví dụ SelectKBest phải được fit bên trong Pipeline. Nếu số lượng k được chọn từ nhiều giá trị, k phải được tuning trong inner CV.

### 7.2. Wrapper methods

Wrapper method đánh giá tập con bằng cách huấn luyện mô hình:

- **RFE (Recursive Feature Elimination):** fit estimator, loại đặc trưng ít quan trọng, lặp lại.
- **RFECV:** dùng cross-validation để tìm số đặc trưng phù hợp.
- **Sequential Feature Selection:** thêm hoặc bỏ đặc trưng từng bước theo hiệu năng.

Wrapper có thể nắm bắt quan hệ với estimator cụ thể nhưng tốn tính toán hơn. Nếu dùng RFECV hoặc một selector đã có CV nội bộ, vẫn phải đặt toàn bộ selector đó trong Pipeline của outer CV. CV bên trong selector chỉ được nhìn thấy outer-train, không được nhìn outer-test.

Không nên chạy RFECV trên toàn bộ dữ liệu rồi cross_validate mô hình sau khi đã chọn xong tập đặc trưng.

### 7.3. Embedded methods

Embedded method chọn đặc trưng trong quá trình fit mô hình:

- Logistic Regression với **L1 regularization** có thể đẩy một số hệ số về 0.
- Một số mô hình cây cung cấp feature importance.
- Lasso trong hồi quy có thể tạo hệ số bằng 0.

Nếu sử dụng hệ số hoặc feature importance để lọc rồi huấn luyện estimator tiếp theo, bước lựa chọn đó vẫn phải fit trên train của từng fold. Có thể dùng SelectFromModel bên trong Pipeline.

Ví dụ:

~~~python
from sklearn.feature_selection import SelectFromModel
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import cross_val_score

embedded_pipeline = Pipeline(
    steps=[
        ("scaler", StandardScaler()),
        ("selector", SelectFromModel(
            LogisticRegression(
                penalty="l1",
                solver="liblinear",
                C=0.5,
                max_iter=2000,
            )
        )),
        ("model", LogisticRegression(max_iter=2000)),
    ]
)

scores = cross_val_score(
    embedded_pipeline,
    X,
    y,
    cv=5,
    scoring="roc_auc",
)
~~~

Nếu cần chọn C hoặc ngưỡng importance, đưa các tham số đó vào GridSearchCV bên trong outer CV.

### 7.4. Chọn đặc trưng không đồng nghĩa với giảm chiều

| Phương pháp | Kết quả | Ví dụ |
| --- | --- | --- |
| Feature selection | Giữ một tập con cột gốc | Chọn x2, x7, x10 |
| Feature extraction | Tạo đặc trưng mới từ tổ hợp đầu vào | PCA tạo PC1, PC2 |
| Feature construction | Tạo biến mới theo nghiệp vụ hoặc phép biến đổi | Tỷ lệ chi tiêu/thu nhập |

PCA không chọn ra những cột gốc quan trọng nhất; nó tạo các trục mới. Tuy nhiên PCA cũng học từ X, nên phải fit bên trong fold. Tương tự, feature construction có tham số học từ dữ liệu như binning theo quantile cũng cần đặt trong pipeline.

## 8. Nested CV và lựa chọn số lượng đặc trưng

### 8.1. k là siêu tham số

Trong SelectKBest, k quyết định số đặc trưng được giữ. Chọn k quá nhỏ có thể bỏ mất tín hiệu; chọn k quá lớn có thể giữ nhiều nhiễu.

Ta có thể thử:

**k ∈ {5, 10, 20, 40, all}**.

Inner CV chọn k phù hợp với mô hình và dữ liệu. Outer CV đánh giá hiệu năng của quá trình lựa chọn đó.

Không nên chọn k bằng cách xem điểm outer fold rồi quay lại thay k và báo lại chính các điểm outer fold như kết quả độc lập. Nếu cần so sánh nhiều quy trình khác nhau dựa trên outer scores, phải xem xét thêm một tập đánh giá độc lập hoặc thiết kế đánh giá lồng sâu hơn.

### 8.2. Quan hệ giữa k và regularization

Số đặc trưng k và mức regularization C có thể tương tác:

- k nhỏ có thể giúp mô hình đơn giản hơn.
- C nhỏ trong Logistic Regression tương ứng regularization mạnh hơn.
- k lớn cùng C lớn có thể làm mô hình linh hoạt hơn và tăng nguy cơ overfit.

Vì vậy nên tuning các tham số này cùng trong inner CV nếu mục tiêu là chọn tổ hợp tốt nhất. Không được chọn k bằng một CV, chọn C bằng một CV khác trên toàn dữ liệu rồi coi hai lựa chọn độc lập.

### 8.3. Nhiều lần thử tạo thêm selection bias

Nếu thử hàng trăm selector, hàng trăm k, nhiều model và nhiều metric rồi chọn kết quả outer tốt nhất, outer scores đã tham gia vào lựa chọn giữa các **quy trình**. Mức thiên lệch ở tầng lựa chọn đó có thể vẫn tồn tại.

Để giảm vấn đề:

- Định trước một số ít giả thuyết và grid hợp lý.
- Dùng inner CV cho các quyết định cần tuning.
- Giữ external test chưa đụng tới cho đánh giá cuối.
- Nếu so sánh nhiều phương pháp rồi chọn winner, xem việc chọn winner như một bước lựa chọn mô hình cần được đánh giá độc lập.
- Báo rõ số phương pháp và cấu hình đã thử.

Nested CV xử lý lựa chọn cấu hình bên trong inner loop; nó không phải giấy phép để xem outer score nhiều lần cho đến khi tìm được kết quả mong muốn.

## 9. Chọn splitter đúng với cấu trúc dữ liệu

Nested CV chỉ đáng tin nếu cả outer và inner splitter phù hợp với cách dữ liệu được sinh ra.

### 9.1. Phân loại thông thường

Với dữ liệu phân loại và các mẫu tương đối độc lập, **StratifiedKFold** giữ tỷ lệ lớp gần giống nhau giữa các fold. Nếu dữ liệu rất nhỏ hoặc một lớp hiếm, cần kiểm tra số mẫu mỗi lớp ở từng fold; số fold không thể lớn hơn khả năng phân chia hợp lý của lớp nhỏ nhất.

### 9.2. Dữ liệu có nhóm

Nếu nhiều hàng thuộc cùng một khách hàng, bệnh nhân, thiết bị hoặc cuộc hội thoại, chia ngẫu nhiên theo hàng có thể để bản ghi cùng nhóm xuất hiện trong cả train và validation.

Dùng splitter theo nhóm như **GroupKFold** hoặc **StratifiedGroupKFold** khi phù hợp. Cả outer và inner CV phải giữ nguyên ranh giới nhóm.

Ví dụ, nếu mục tiêu là khái quát sang khách hàng mới, không để các giao dịch của cùng khách hàng xuất hiện ở cả hai phía. Nếu mục tiêu là dự đoán giao dịch tiếp theo của khách hàng đã biết, thiết kế đánh giá có thể khác; phải mô phỏng đúng tình huống triển khai.

### 9.3. Dữ liệu thời gian

Với dữ liệu có thứ tự thời gian, random K-fold có thể dùng thông tin tương lai để dự đoán quá khứ. Cần dùng **TimeSeriesSplit** hoặc một splitter theo thời gian phù hợp.

Trong nested CV theo thời gian:

- Outer train nằm trước outer test.
- Inner folds cũng phải chia theo thời gian bên trong outer train.
- Mọi rolling feature và preprocessing phải tuân thủ cutoff.
- Nếu có khoảng trễ nhãn hoặc cửa sổ dự báo chồng lấn, cần gap/embargo phù hợp để tránh các mẫu chia sẻ thông tin tương lai.

Không dùng StratifiedKFold ngẫu nhiên chỉ vì bài toán là phân loại nếu dữ liệu thực chất có cấu trúc thời gian.

### 9.4. Dữ liệu mất cân bằng

Nếu lớp dương hiếm, accuracy có thể cao dù mô hình bỏ sót hầu hết lớp dương. Chọn metric phù hợp với mục tiêu:

- ROC-AUC cho khả năng xếp hạng tổng quát.
- PR-AUC / average precision khi lớp dương hiếm và precision-recall quan trọng.
- Recall, precision, F1 hoặc cost-based metric nếu có ngưỡng nghiệp vụ.

Nếu dùng oversampling hoặc undersampling, thao tác đó chỉ được thực hiện trên phần train của mỗi fold. Với scikit-learn, có thể dùng class_weight; với sampler của imbalanced-learn, đặt sampler trong imblearn Pipeline để tránh resampling validation.

## 10. Độ ổn định của tập đặc trưng được chọn

### 10.1. Vì sao tập đặc trưng giữa các fold có thể khác nhau?

Mỗi outer fold có tập train hơi khác. Khi dữ liệu có nhiều đặc trưng tương quan hoặc tín hiệu yếu, selector có thể chọn một trong vài biến thay thế nhau.

Ví dụ:

- Fold 1 chọn income.
- Fold 2 chọn monthly_spend.
- Fold 3 chọn average_order_value.

Ba biến có thể mang thông tin gần giống nhau. Việc không chọn cùng một cột trong mọi fold không nhất thiết có nghĩa quy trình không ổn định về hiệu năng.

Cần phân biệt:

- **Stability of prediction:** điểm dự đoán/metric có ổn định không?
- **Stability of selected features:** tập cột được chọn có giống nhau không?
- **Interpretability:** tập cột có phù hợp với kiến thức nghiệp vụ không?

### 10.2. Tần suất được chọn

Với m outer folds, định nghĩa tần suất chọn feature j:

**selection_frequency(j) = số outer folds chọn j / m**.

Ví dụ một feature được chọn trong 4/5 folds có tần suất 0,8. Đây là thống kê mô tả mức ổn định của lựa chọn qua các tập train khác nhau.

Có thể lập bảng:

| Feature | Số fold được chọn | Tần suất |
| --- | ---: | ---: |
| income | 5/5 | 1,00 |
| monthly_spend | 4/5 | 0,80 |
| account_age | 2/5 | 0,40 |
| browser_id | 1/5 | 0,20 |

Không nên tự động giữ mọi feature có tần suất trên 0,8 rồi báo lại điểm outer CV cũ. Nếu tần suất được dùng để tạo một quy tắc chọn cuối, quy tắc đó là một bước học thêm và phải được thiết kế/đánh giá bên trong quy trình training phù hợp.

### 10.3. Độ tương đồng Jaccard

Với hai tập đặc trưng S₁ và S₂:

**Jaccard(S₁,S₂) = |S₁ ∩ S₂| / |S₁ ∪ S₂|**.

- Bằng 1 nếu hai tập giống hệt.
- Bằng 0 nếu không có phần tử chung.
- Nằm giữa 0 và 1 trong các trường hợp còn lại.

Jaccard hữu ích khi các fold chọn số lượng feature tương tự. Nếu k khác nhau, nên báo thêm kích thước tập và tần suất từng feature, vì Jaccard chịu ảnh hưởng bởi độ lớn tập.

### 10.4. Tương quan giữa các đặc trưng

Nếu nhiều đặc trưng tương quan cao, selector đơn biến có thể thay thế biến này bằng biến khác giữa các fold. Có thể:

- Gom nhóm đặc trưng tương quan và chọn đại diện theo quy tắc nghiệp vụ.
- Dùng regularization hoặc selector có khả năng xử lý nhóm.
- Kiểm tra hiệu năng khi bỏ từng nhóm.
- Báo cả độ ổn định theo nhóm, không chỉ theo tên cột.

Không nên coi feature được chọn nhiều nhất luôn là nguyên nhân thực sự của kết quả dự đoán. Feature selection cho biết biến hữu ích theo tiêu chí và dữ liệu đã dùng, không tự chứng minh quan hệ nhân quả.

## 11. Báo cáo kết quả nested CV

Một báo cáo có thể gồm:

| Nội dung | Cần báo cáo |
| --- | --- |
| Dữ liệu | Số mẫu, số đặc trưng, số lớp, cách chia nhóm/thời gian |
| Outer CV | Số fold và splitter |
| Inner CV | Số fold và splitter dùng tuning |
| Selector | Phương pháp và tiêu chí chấm điểm |
| Search space | Giá trị k, tham số selector và model đã thử |
| Metric | Metric chính, metric phụ và lý do chọn |
| Outer performance | Điểm từng fold, trung bình và độ phân tán |
| Selected features | Tần suất chọn hoặc tập được chọn theo từng outer fold |
| Chi phí | Thời gian, số lần fit, tài nguyên |
| Hạn chế | Nhãn nhiễu, dữ liệu nhỏ, drift, nhóm chưa đại diện |

### 11.1. Diễn giải trung bình và độ lệch chuẩn

Giả sử outer AUC là:

**[0,81; 0,84; 0,79; 0,83; 0,82]**.

Trung bình là khoảng 0,818 và độ lệch chuẩn mô tả mức dao động giữa các outer folds. Nên báo cả hai thay vì chỉ đưa ra một con số.

Tuy nhiên, các fold không hoàn toàn độc lập vì tập train của chúng chồng lấn. Không nên tự động lấy standard deviation chia căn bậc hai số fold rồi gọi đó là khoảng tin cậy chính xác. Nếu cần khoảng bất định, hãy chọn phương pháp phù hợp với thiết kế lấy mẫu, ví dụ repeated nested CV hoặc bootstrap theo đơn vị độc lập.

### 11.2. So sánh với baseline tất cả đặc trưng

Nên có baseline không chọn đặc trưng:

- Pipeline tiền xử lý + mô hình dùng tất cả đặc trưng.
- Pipeline có feature selection + mô hình tương ứng.

Đánh giá cả hai bằng cùng outer folds, cùng metric và cùng cách tuning hợp lý. Feature selection có thể giảm thời gian, tăng khả năng diễn giải hoặc giảm nhiễu ngay cả khi điểm số tương đương. Ngược lại, nếu metric giảm đáng kể, cần xem lại selector hoặc giả thuyết về đặc trưng.

### 11.3. Đừng dùng outer test để điều chỉnh sau khi xem kết quả

Nếu outer CV cho kết quả thấp, việc xem lỗi để đề xuất một phương pháp mới là hoạt động phát triển mô hình. Sau khi thay đổi quy trình, điểm outer CV cũ không còn là đánh giá độc lập cho quy trình mới.

Có thể:
- Thiết kế lại và chạy nested CV mới theo một kế hoạch đã xác định.
- Dùng external test chưa từng được dùng để lựa chọn.
- Ghi nhận rõ rằng các vòng thử nghiệm đã ảnh hưởng quyết định phát triển.

Minh bạch lịch sử thử nghiệm giúp tránh vô tình biến outer validation thành tập tuning.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| SelectKBest fit trên toàn bộ X,y trước CV | Nhãn validation ảnh hưởng thứ hạng feature | Đặt selector trong Pipeline |
| VarianceThreshold fit trước CV | Thống kê X validation ảnh hưởng lựa chọn | Fit selector trong từng fold |
| Scaling hoặc imputation trước CV | Thống kê validation tham gia preprocessing | Đặt toàn bộ bước trong Pipeline |
| Chọn k bằng cùng CV rồi báo điểm tốt nhất | Thiên lệch do chọn cấu hình có điểm cao | Dùng nested CV |
| Báo GridSearchCV.best_score_ như hiệu năng cuối | Dùng điểm inner đã được tối ưu | Báo outer scores hoặc external test |
| Dùng outer test để chọn feature | Outer test không còn độc lập | Mọi lựa chọn nằm trong inner loop |
| Chỉ chạy CV cho classifier sau khi selector đã fit | Không đánh giá toàn bộ quy trình | CV toàn bộ Pipeline |
| Fit selector một lần rồi tái sử dụng cho mọi fold | Các fold dùng thông tin chung từ dữ liệu đầy đủ | Để CV clone và fit Pipeline từng fold |
| Random split dữ liệu có nhóm | Nhóm trùng ở train và validation | Group-aware split |
| Random split chuỗi thời gian | Dùng tương lai để dự đoán quá khứ | Time-aware split |
| Resample trước CV | Mẫu tổng hợp có thể chứa thông tin validation | Sampler trong pipeline của từng fold |
| Chọn winner từ nhiều outer scores rồi báo winner score | Có selection bias ở tầng so sánh phương pháp | External test hoặc thiết kế đánh giá bổ sung |
| Coi feature chọn ổn định là feature nhân quả | Diễn giải quá mức | Phân biệt dự đoán, liên hệ và nhân quả |
| Không so với baseline all-features | Không biết selection có thực sự giúp | Đánh giá baseline cùng folds |
| Không lưu danh sách feature từng fold | Không thể phân tích stability | Lưu selector đã fit và tần suất chọn |
| Dùng metric không phù hợp lớp hiếm | Điểm số che giấu lỗi quan trọng | Chọn metric theo chi phí nghiệp vụ |

## 13. Quy trình thực hành từ dữ liệu đến đánh giá

1. **Định nghĩa mục tiêu dự đoán:** nhãn, thời điểm dự đoán, đơn vị độc lập và metric chính.
2. **Xác định cấu trúc dữ liệu:** phân loại, hồi quy, nhóm khách hàng/bệnh nhân, thứ tự thời gian, mất cân bằng lớp.
3. **Thiết kế pipeline:** imputation, encoding, scaling, selector và estimator theo thứ tự hợp lý.
4. **Chọn splitter outer:** mô phỏng dữ liệu mới trong bối cảnh triển khai.
5. **Chọn splitter inner:** phù hợp với outer-train và cùng ràng buộc nhóm/thời gian.
6. **Xác định search space trước:** selector, số feature, ngưỡng và siêu tham số mô hình.
7. **Chạy nested CV:** inner lựa chọn, outer đánh giá.
8. **So sánh baseline:** dùng tất cả feature và pipeline có selection trên cùng thiết kế outer folds.
9. **Phân tích stability:** tần suất chọn, Jaccard, nhóm đặc trưng tương quan và chi phí.
10. **Khóa quy trình:** ghi phiên bản dữ liệu, selector, tham số, splitter, metric và seed.
11. **Fit mô hình cuối:** chạy tuning trên toàn bộ dữ liệu phát triển rồi refit pipeline.
12. **Đánh giá cuối:** dùng external test nếu có; không quay lại điều chỉnh theo kết quả test.
13. **Theo dõi sau triển khai:** drift, thay đổi phân phối, feature thiếu và hiệu năng theo nhóm.

## 14. Bài tập tự luyện

### Bài 1 — Nhận diện leakage

Một nhóm có 2.000 mẫu và 500 đặc trưng. Họ chạy SelectKBest(f_classif, k=30) trên toàn bộ X,y, sau đó dùng 5-fold cross-validation cho Logistic Regression.

1. Vì sao kết quả CV có thể lạc quan?
2. Bước nào đã nhìn thấy nhãn validation?
3. Sửa kiến trúc quy trình thế nào?

### Bài 2 — Phân biệt inner và outer CV

Một nhóm thử 10 giá trị k và 5 giá trị C.

1. Vòng nào dùng để chọn k và C?
2. Vòng nào dùng để đánh giá quy trình lựa chọn?
3. Vì sao không dùng max(inner CV scores) làm ước lượng cuối?

### Bài 3 — Tính tần suất chọn

Trong 5 outer folds, selector chọn:

- Fold 1: {A, B, C}
- Fold 2: {A, B, D}
- Fold 3: {A, C, D}
- Fold 4: {A, B, C}
- Fold 5: {B, C, D}

Tính tần suất chọn của A, B, C, D. Feature nào có tần suất cao nhất? Vì sao chưa thể khẳng định nó là feature nhân quả?

### Bài 4 — Jaccard similarity

Cho hai tập feature:

**S₁ = {A, B, C, D}**

**S₂ = {B, C, D, E}**

1. Tính giao và hợp.
2. Tính Jaccard similarity.
3. Giải thích ý nghĩa kết quả.

### Bài 5 — Chọn splitter

Đề xuất splitter phù hợp cho từng tình huống:

1. Dữ liệu phân loại độc lập, hai lớp mất cân bằng.
2. Nhiều giao dịch của cùng khách hàng, mục tiêu dự đoán khách hàng mới.
3. Dự báo số ticket của tuần tiếp theo từ dữ liệu nhiều tháng.
4. Dữ liệu nhiều bệnh nhân, mỗi người có nhiều lần đo, bài toán phân loại.

Nêu một rủi ro nếu chọn random KFold cho cả bốn tình huống.

### Bài 6 — Đọc kết quả nested CV

Một thử nghiệm có kết quả outer AUC:

**[0,82; 0,80; 0,84; 0,77; 0,81]**.

1. Tính trung bình outer AUC.
2. Nên báo cáo thêm thông tin nào ngoài trung bình?
3. Nếu GridSearchCV có best_score_ = 0,91, có nên thay outer mean bằng 0,91 không? Giải thích.

---

## 15. Đáp án tự đối chiếu

**Bài 1.**

1. Selector đã dùng toàn bộ nhãn để chọn 30 đặc trưng, nên thông tin từ các fold validation ảnh hưởng lựa chọn; classifier được đánh giá trên feature set đã biết một phần quan hệ với nhãn validation.
2. Lệnh fit_transform(X,y) của SelectKBest.
3. Đặt SelectKBest bên trong Pipeline cùng imputer/scaler/model rồi truyền Pipeline vào cross-validation. Nếu k được lựa chọn từ nhiều giá trị, dùng GridSearchCV trong inner CV và outer CV để đánh giá.

**Bài 2.**

1. Inner CV dùng để chọn k và C.
2. Outer CV đánh giá pipeline được inner CV lựa chọn trên outer-test chưa tham gia tuning.
3. max(inner CV scores) là giá trị đã được tối ưu qua nhiều cấu hình nên thường lạc quan; outer score mô phỏng dữ liệu mới tốt hơn cho đánh giá quy trình.

**Bài 3.**

- A xuất hiện ở folds 1, 2, 3, 4: **4/5 = 0,80**.
- B xuất hiện ở folds 1, 2, 4, 5: **4/5 = 0,80**.
- C xuất hiện ở folds 1, 3, 4, 5: **4/5 = 0,80**.
- D xuất hiện ở folds 2, 3, 5: **3/5 = 0,60**.

A, B, C đồng hạng cao nhất. Tần suất chọn chỉ phản ánh mức ổn định theo quy trình và mẫu; feature có thể tương quan với nguyên nhân hoặc là biến đại diện, không chứng minh quan hệ nhân quả.

**Bài 4.**

- Giao: **{B,C,D}**, có 3 phần tử.
- Hợp: **{A,B,C,D,E}**, có 5 phần tử.
- Jaccard = **3/5 = 0,60**.

Hai tập có mức chồng lấp 60% theo chỉ số Jaccard. Chúng tương đối giống nhau nhưng vẫn có feature A/E khác biệt.

**Bài 5.**

1. **StratifiedKFold** nếu mẫu độc lập và không có cấu trúc nhóm/thời gian khác.
2. **GroupKFold** hoặc **StratifiedGroupKFold** để khách hàng không xuất hiện ở cả hai phía.
3. **TimeSeriesSplit** hoặc splitter thời gian có gap phù hợp.
4. **GroupKFold/StratifiedGroupKFold** theo bệnh nhân, để các lần đo của một người không bị tách sang train và validation.

Random KFold có thể gây rò rỉ theo nhóm hoặc thời gian, khiến điểm validation lạc quan và không phản ánh dữ liệu triển khai.

**Bài 6.**

1. Trung bình = (0,82+0,80+0,84+0,77+0,81)/5 = **0,808**.
2. Báo điểm từng fold, độ phân tán, số outer/inner folds, splitter, metric, search space, phương pháp chọn đặc trưng, số feature được chọn và thời gian.
3. **Không.** 0,91 là best_score_ từ inner CV đã dùng để lựa chọn cấu hình; nó không thay thế outer mean 0,808 là ước lượng hiệu năng của quy trình.

## 16. Ghi nhớ

- Chọn đặc trưng dựa trên dữ liệu là một bước học; nếu fit trước cross-validation, validation có thể ảnh hưởng đến tập đặc trưng.
- Đặt imputer, scaler, selector và model trong **Pipeline** để từng fold fit riêng.
- Khi tuning số lượng đặc trưng hoặc siêu tham số, dùng **inner CV** để lựa chọn và **outer CV** để đánh giá.
- Không dùng outer test để chọn feature, chọn k hoặc điều chỉnh quy trình rồi báo lại chính điểm đó.
- Chọn splitter theo cấu trúc dữ liệu: stratified cho phân loại độc lập, group-aware cho nhóm và time-aware cho dự báo tương lai.
- Tập đặc trưng có thể thay đổi giữa các fold; hãy đo tần suất và độ tương đồng, không diễn giải chúng như bằng chứng nhân quả.
- So sánh với baseline dùng toàn bộ đặc trưng, báo outer scores và giữ external test cho đánh giá cuối nếu có.

Một điểm số đáng tin phải phản ánh đúng toàn bộ quy trình sẽ được triển khai: **từ tiền xử lý, chọn đặc trưng, tuning cho tới huấn luyện mô hình**. Nested cross-validation giúp tách việc lựa chọn khỏi việc đánh giá, nhờ đó kết quả gần với khả năng tổng quát hóa thực tế hơn.
