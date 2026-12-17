# Nested cross-validation cho lựa chọn và đánh giá mô hình

Khi phát triển mô hình học máy, ta thường dùng cross-validation để chọn siêu tham số và ước lượng khả năng dự đoán trên dữ liệu mới. Nhưng nếu dùng cùng các fold để vừa chọn cấu hình tốt nhất vừa báo cáo hiệu quả cuối cùng, kết quả có thể lạc quan: quy trình lựa chọn đã thích nghi với những fold đó.

**Nested cross-validation** giải quyết vấn đề này bằng cách lồng hai vòng cross-validation:

- **Vòng trong (inner loop):** lựa chọn mô hình, siêu tham số, đặc trưng hoặc các quyết định huấn luyện trên phần dữ liệu phát triển của vòng ngoài.
- **Vòng ngoài (outer loop):** đánh giá cấu hình được chọn bằng các mẫu chưa tham gia lựa chọn trong vòng trong.

Vòng ngoài không chỉ đánh giá một bộ tham số cố định. Nó đánh giá toàn bộ quy trình lựa chọn mô hình. Đây là điểm quan trọng giúp ước lượng hiệu quả tổng quát hóa sau khi đã thực hiện model selection.

Trong mô-đun **AI_MACHINE_LEARNING**, bài này trình bày lý do cần nested cross-validation, cách tổ chức hai vòng, cách triển khai với scikit-learn, cách xử lý dữ liệu có nhóm hoặc thứ tự thời gian, và cách diễn giải kết quả mà không đánh giá quá lạc quan.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao đánh giá mô hình trên cùng validation folds đã dùng để chọn siêu tham số tạo ra thiên lệch lựa chọn.
2. Phân biệt vai trò của inner cross-validation và outer cross-validation.
3. Triển khai nested cross-validation bằng scikit-learn.
4. Đưa preprocessing và feature selection vào pipeline để tránh leakage.
5. Chọn splitter phù hợp với dữ liệu IID, dữ liệu theo nhóm và chuỗi thời gian.
6. Diễn giải outer scores, độ biến động và hyperparameter stability.
7. Phân biệt nested CV với holdout test và repeated cross-validation.
8. Báo cáo giới hạn của ước lượng và huấn luyện mô hình cuối cùng sau đánh giá.

## 1. Vì sao cross-validation thông thường có thể đánh giá quá lạc quan?

### 1.1. Cross-validation dùng để ước lượng hiệu quả

Trong K-fold cross-validation, dữ liệu được chia thành K phần. Mỗi lượt dùng K-1 fold để fit và fold còn lại để validation. Mỗi fold lần lượt làm validation:

~~~text
Fold 1: [VALID] [TRAIN] [TRAIN] [TRAIN] [TRAIN]
Fold 2: [TRAIN] [VALID] [TRAIN] [TRAIN] [TRAIN]
Fold 3: [TRAIN] [TRAIN] [VALID] [TRAIN] [TRAIN]
Fold 4: [TRAIN] [TRAIN] [TRAIN] [VALID] [TRAIN]
Fold 5: [TRAIN] [TRAIN] [TRAIN] [TRAIN] [VALID]
~~~

Trung bình metric trên các fold thường được dùng để ước lượng hiệu quả của một quy trình huấn luyện với cấu hình đã xác định.

### 1.2. Điều gì xảy ra khi thử nhiều cấu hình?

Giả sử ta thử 30 cấu hình siêu tham số và chọn cấu hình có mean validation error thấp nhất. Mỗi cấu hình đều chịu biến động do cách chia mẫu. Ngay cả khi các cấu hình có hiệu quả thực gần nhau, một cấu hình có thể tình cờ đạt điểm tốt nhờ đặc điểm riêng của các fold.

Khi chọn giá trị nhỏ nhất trong nhiều ước lượng nhiễu, ta có xu hướng chọn cả phần may mắn của phép đo. Đây là selection bias, thường được gọi là *winner's curse* trong ngữ cảnh lựa chọn phương án tốt nhất.

Ví dụ minh họa:

| Cấu hình | Mean CV error dùng để chọn |
| --- | ---: |
| A | 12,1% |
| B | 11,7% |
| C | 11,4% |
| D | 11,8% |

Cấu hình C được chọn vì có error thấp nhất. Nhưng 11,4% là kết quả trên chính các fold đã được dùng để lựa chọn C. Nó không còn là phép đo hoàn toàn độc lập cho quyết định đó.

Nếu tiếp tục báo 11,4% như hiệu quả cuối cùng của quy trình đã chọn, ta có thể đánh giá quá lạc quan.

### 1.3. Validation error sau tuning không phải test error độc lập

Validation có thể được dùng nhiều lần để:

- Chọn mô hình.
- Chọn siêu tham số.
- Chọn feature set.
- Chọn threshold.
- Chọn epoch hoặc checkpoint.
- Chọn quy tắc xử lý dữ liệu.

Mỗi quyết định đều có thể thích nghi với validation. Việc chỉ giữ lại cấu hình có điểm tốt nhất khiến kết quả validation cuối cùng phản ánh cả chất lượng mô hình lẫn quá trình tìm kiếm.

Test set độc lập có thể đánh giá cuối cùng một lần. Khi không có test set đủ lớn, nested cross-validation là cách dùng dữ liệu hiệu quả hơn để đánh giá toàn bộ quy trình model selection.

## 2. Cấu trúc hai vòng lặp

### 2.1. Inner loop: lựa chọn mô hình

Ở mỗi outer fold, dữ liệu được chia thành:

- Outer-training set: phần dữ liệu được phép dùng để phát triển mô hình trong lượt đó.
- Outer-test fold: phần dữ liệu giữ riêng để đánh giá.

Inner loop chỉ hoạt động bên trong outer-training set. Nó tiếp tục chia phần này thành các inner folds để:

- Fit các cấu hình ứng viên.
- Đánh giá từng cấu hình trên inner validation folds.
- Chọn cấu hình tốt nhất theo metric đã xác định.
- Fit lại estimator đã chọn trên toàn bộ outer-training set nếu dùng chế độ refit.

Inner loop không được nhìn thấy outer-test fold.

### 2.2. Outer loop: đánh giá quy trình lựa chọn

Sau khi inner loop chọn được cấu hình, mô hình được fit trên toàn bộ outer-training set. Sau đó dùng mô hình đó dự đoán outer-test fold.

Lặp lại cho từng outer fold. Mỗi mẫu sẽ xuất hiện trong outer-test đúng một lần ở K-fold không lặp, trong khi các outer-training sets có thể chồng lấn.

### 2.3. Sơ đồ nested cross-validation

~~~mermaid
flowchart TD
    A["Toàn bộ dữ liệu phát triển"] --> B["Outer CV: chia K outer folds"]
    B --> C["Outer-training set"]
    B --> D["Outer-test fold"]
    C --> E["Inner CV: chia J inner folds"]
    E --> F["Fit các cấu hình ứng viên"]
    F --> G["Đo inner validation scores"]
    G --> H["Chọn cấu hình tốt nhất"]
    H --> I["Refit trên toàn bộ outer-training set"]
    I --> J["Dự đoán outer-test fold"]
    D --> J
    J --> K["Lưu outer score"]
    K --> L["Tổng hợp K outer scores"]
~~~

### 2.4. Hai vòng trả lời hai câu hỏi

| Vòng | Dữ liệu được dùng | Câu hỏi |
| --- | --- | --- |
| Inner CV | Chỉ outer-training set | Cấu hình nào tốt nhất trong các phương án đang xét? |
| Outer CV | Outer-test fold chưa tham gia tuning | Quy trình lựa chọn này hoạt động thế nào trên dữ liệu chưa dùng để chọn? |

Không dùng outer score để quay lại chọn siêu tham số rồi vẫn báo chính các outer scores đó như đánh giá độc lập. Nếu outer results tiếp tục điều khiển quyết định phát triển, chúng cũng đã tham gia model selection.

## 3. Nested CV đánh giá điều gì?

### 3.1. Đánh giá toàn bộ quy trình

Giả sử quy trình phát triển gồm:

1. Chuẩn hóa đặc trưng.
2. Chọn một trong ba thuật toán.
3. Tìm siêu tham số.
4. Chọn threshold.
5. Fit mô hình cuối.

Nếu các bước này được thực hiện bên trong inner loop, outer loop đánh giá cả quy trình từ đầu đến cuối trên từng outer-test fold.

Vì vậy, nested CV đánh giá khả năng tổng quát hóa của *quy trình lựa chọn*, không chỉ của một bộ tham số cố định.

### 3.2. Ước lượng hiệu quả có điều kiện theo kích thước train

Trong K-fold outer CV, mỗi outer model được huấn luyện trên khoảng \((K-1)/K\) số mẫu. Ví dụ outer 5-fold dùng khoảng 80% dữ liệu ở mỗi lượt.

Do đó, outer score ước lượng hiệu quả của quy trình khi được huấn luyện trên lượng dữ liệu gần bằng outer-training size. Mô hình cuối được fit trên toàn bộ dữ liệu phát triển có thể hoạt động tốt hơn vì có nhiều mẫu hơn, nhưng nested CV không đo trực tiếp chính xác hiệu quả của mô hình cuối đó.

### 3.3. Nested CV không tự sửa được split sai

Nếu outer và inner đều dùng random K-fold trong khi dữ liệu có nhóm khách hàng hoặc thứ tự thời gian, leakage vẫn có thể xảy ra. Lồng hai vòng không làm cho phép chia dữ liệu trở nên hợp lệ một cách tự động.

Phải chọn splitter dựa trên cách dữ liệu được tạo và loại dữ liệu mới mà hệ thống sẽ gặp.

## 4. Quy trình thiết kế nested cross-validation

### 4.1. Xác định đơn vị độc lập

Trước khi chia fold, xác định đơn vị nào được xem là độc lập:

- Dòng dữ liệu độc lập.
- Khách hàng hoặc bệnh nhân.
- Thiết bị hoặc địa điểm.
- Phiên giao dịch.
- Giai đoạn thời gian.

Nếu nhiều dòng của cùng một thực thể có tương quan, chia từng dòng có thể làm mẫu gần giống nhau lọt vào cả train và test. Cần giữ nhóm trong cùng fold nếu mục tiêu là tổng quát hóa sang nhóm mới.

### 4.2. Chọn outer splitter và inner splitter

Thông thường hai vòng nên mô phỏng cùng loại tổng quát hóa:

- IID classification: StratifiedKFold cho cả hai vòng.
- Regression IID: KFold hoặc RepeatedKFold nếu cần đo độ biến động.
- Grouped data: GroupKFold hoặc StratifiedGroupKFold cho cả hai vòng.
- Time series: TimeSeriesSplit hoặc rolling-origin cho cả hai vòng.

Số fold không nhất thiết phải giống nhau. Inner loop có thể dùng ít fold hơn để giảm chi phí tính toán, miễn là số mẫu validation mỗi fold đủ cho metric.

### 4.3. Xác định metric trước khi chạy

Chọn metric theo mục tiêu:

- Classification: ROC-AUC, average precision, F1, balanced accuracy hoặc log loss.
- Regression: MAE, RMSE, MAPE phù hợp khi target không gần 0, hoặc metric theo nghiệp vụ.
- Ranking: NDCG@K, MAP hoặc MRR được tính theo query.

Nếu metric yêu cầu threshold, threshold phải được chọn bên trong inner loop. Không chọn threshold bằng outer-test fold.

### 4.4. Đặt mọi bước học được vào pipeline

Các bước cần fit từ dữ liệu như:

- Imputation.
- Scaling.
- Encoding.
- Feature selection.
- Dimensionality reduction.
- Resampling cho class imbalance.

phải được thực hiện bên trong pipeline được fit riêng ở từng inner training fold.

Không fit scaler, chọn feature hoặc resample toàn bộ dữ liệu trước khi nested CV bắt đầu. Nếu làm vậy, inner validation và outer-test có thể ảnh hưởng đến preprocessing.

## 5. Ví dụ Python với scikit-learn

Ví dụ dùng dữ liệu phân loại nhị phân, pipeline gồm StandardScaler và LogisticRegression. Inner loop chọn regularization parameter C theo ROC-AUC; outer loop ước lượng hiệu quả của quy trình chọn C.

### 5.1. Chuẩn bị dữ liệu và splitter

~~~python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import StratifiedKFold

X, y = make_classification(
    n_samples=1500,
    n_features=20,
    n_informative=8,
    n_redundant=4,
    weights=[0.75, 0.25],
    random_state=42,
)

outer_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

inner_cv = StratifiedKFold(
    n_splits=4,
    shuffle=True,
    random_state=7,
)
~~~

StratifiedKFold giữ tỷ lệ lớp gần tương tự giữa các fold. Ví dụ giả định mẫu IID. Nếu nhiều mẫu đến từ cùng khách hàng hoặc có thứ tự thời gian, không dùng cách chia này một cách máy móc.

### 5.2. Tạo pipeline và không gian tìm kiếm

~~~python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV

pipeline = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)

param_grid = {
    "logisticregression__C": [0.01, 0.1, 1.0, 10.0, 100.0],
}
~~~

Tên tham số có tiền tố là tên bước trong pipeline. Scaler sẽ được fit bên trong từng inner training fold, sau đó áp dụng cho inner validation fold tương ứng.

### 5.3. Chạy inner search bên trong từng outer fold

~~~python
from sklearn.metrics import roc_auc_score

outer_scores = []
selected_params = []

for fold, (train_idx, test_idx) in enumerate(
    outer_cv.split(X, y),
    start=1,
):
    X_outer_train = X[train_idx]
    y_outer_train = y[train_idx]
    X_outer_test = X[test_idx]
    y_outer_test = y[test_idx]

    search = GridSearchCV(
        estimator=pipeline,
        param_grid=param_grid,
        scoring="roc_auc",
        cv=inner_cv,
        refit=True,
        n_jobs=-1,
    )

    # Chỉ outer-training data được đưa vào inner search.
    search.fit(X_outer_train, y_outer_train)

    # best_estimator_ đã được refit trên toàn bộ outer-training set.
    test_score = search.predict_proba(X_outer_test)[:, 1]
    fold_auc = roc_auc_score(y_outer_test, test_score)

    outer_scores.append(fold_auc)
    selected_params.append(search.best_params_)

    print(
        f"Fold {fold}: "
        f"outer AUC={fold_auc:.4f}, "
        f"params={search.best_params_}"
    )

print("Outer scores:", outer_scores)
print("Mean outer AUC:", np.mean(outer_scores))
print("Std outer AUC:", np.std(outer_scores, ddof=1))
print("Selected parameters:", selected_params)
~~~

Outer-test fold chỉ được dùng sau khi inner search đã chọn cấu hình và refit estimator. Điểm AUC của từng outer fold là kết quả đánh giá cho quy trình lựa chọn trong lượt đó.

Độ lệch chuẩn giữa các outer scores mô tả mức biến động giữa các fold. Các fold có tập train chồng lấn nên score không độc lập hoàn toàn; không nên mặc định lấy standard deviation chia căn K là một confidence interval chính xác.

### 5.4. Chọn cấu hình để huấn luyện mô hình cuối

Sau khi báo cáo nested CV, nếu cần một mô hình triển khai, chạy lại inner search trên toàn bộ dữ liệu phát triển:

~~~python
final_search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="roc_auc",
    cv=inner_cv,
    refit=True,
    n_jobs=-1,
)

final_search.fit(X, y)
final_model = final_search.best_estimator_

print("Final parameters:", final_search.best_params_)
~~~

Mô hình cuối được fit trên toàn bộ dữ liệu phát triển với cấu hình chọn từ CV trên toàn bộ dữ liệu đó. Không dùng mean inner score của final_search làm ước lượng không thiên lệch cho quy trình lựa chọn; outer scores mới là kết quả đánh giá nested CV.

Nếu có một test set độc lập được giữ riêng từ đầu, có thể fit final model trên dữ liệu phát triển và đánh giá test đúng một lần. Khi đó test cung cấp phép đánh giá cuối bổ sung.

## 6. Những gì phải nằm bên trong inner loop

### 6.1. Preprocessing

Ví dụ sai:

1. Fit StandardScaler trên toàn bộ X.
2. Chia các fold.
3. Chạy nested CV trên dữ liệu đã scale.

Mean và standard deviation đã chứa thông tin từ inner validation và outer-test. Cách đúng là đặt scaler trong pipeline như ví dụ trên.

### 6.2. Feature selection

Nếu chọn đặc trưng bằng mutual information, ANOVA, correlation hoặc feature importance, phép chọn phải được fit riêng trên từng inner training fold. Nếu chọn feature một lần trên toàn bộ dữ liệu trước nested CV, nhãn ở outer-test đã ảnh hưởng đến tập đặc trưng.

### 6.3. Resampling và class imbalance

Oversampling, undersampling hoặc SMOTE chỉ được fit trên training partition của từng fold. Không resample toàn bộ dữ liệu trước khi chia vì mẫu tổng hợp có thể chứa thông tin từ validation/test và tỷ lệ lớp của test không còn phản ánh thực tế.

Với scikit-learn, có thể dùng imbalanced-learn Pipeline để đặt sampler cùng preprocessing và estimator trong cùng quy trình.

### 6.4. Threshold và calibration

Nếu production cần threshold cụ thể, việc chọn threshold là một phần model selection:

- Chọn threshold trong inner loop bằng inner validation predictions hoặc inner cross-validation.
- Refit quy trình trên outer-training set.
- Áp dụng threshold đã chọn lên outer-test fold.

Không chọn threshold bằng outer-test labels.

Calibration như Platt scaling hoặc isotonic regression cũng cần được fit bên trong quy trình train/validation, không fit trên outer-test.

### 6.5. Early stopping

Nếu dùng early stopping, tập validation để chọn epoch phải được lấy bên trong outer-training data. Không truyền outer-test fold vào callback hoặc dùng metric outer-test để chọn checkpoint.

## 7. Nested CV cho dữ liệu có nhóm

### 7.1. Khi nào cần GroupKFold?

Nếu dữ liệu có nhiều mẫu thuộc cùng thực thể và mục tiêu là dự đoán cho thực thể chưa thấy, các mẫu của cùng group phải được giữ trong cùng fold.

Ví dụ:

- Nhiều giao dịch của cùng khách hàng.
- Nhiều ảnh của cùng bệnh nhân.
- Nhiều phép đo của cùng thiết bị.
- Nhiều phiên của cùng người dùng.

### 7.2. Truyền groups vào cả hai vòng

Outer splitter chia theo group. Inner splitter cũng phải chia theo group trong phần outer-training. Với GridSearchCV, truyền groups tương ứng vào fit để inner splitter nhận được group ID:

~~~python
from sklearn.model_selection import GroupKFold, GridSearchCV

outer_group_cv = GroupKFold(n_splits=5)
inner_group_cv = GroupKFold(n_splits=4)

group_outer_scores = []

for train_idx, test_idx in outer_group_cv.split(X, y, groups):
    search = GridSearchCV(
        estimator=pipeline,
        param_grid=param_grid,
        scoring="roc_auc",
        cv=inner_group_cv,
        refit=True,
        n_jobs=-1,
    )

    search.fit(
        X[train_idx],
        y[train_idx],
        groups=groups[train_idx],
    )

    score = roc_auc_score(
        y[test_idx],
        search.predict_proba(X[test_idx])[:, 1],
    )
    group_outer_scores.append(score)
~~~

Đoạn mã giả định groups là mảng có cùng thứ tự và chiều dài với X, y. GroupKFold không bảo đảm cân bằng lớp; nếu cần vừa giữ nhóm vừa gần cân bằng lớp, có thể dùng StratifiedGroupKFold ở phiên bản scikit-learn hỗ trợ.

### 7.3. Chọn group split theo mục tiêu

Nếu production dự đoán khách hàng mới, giữ customer ID riêng là phù hợp. Nếu production dự đoán giao dịch tiếp theo của khách hàng đã biết, một split theo thời gian có thể phù hợp hơn: lịch sử trước thời điểm cắt dùng để fit, các giao dịch sau thời điểm cắt dùng để đánh giá.

Không phải cứ có group là luôn phải GroupKFold. Phải xác định chính xác câu hỏi triển khai.

## 8. Nested CV cho chuỗi thời gian

### 8.1. Không shuffle thời gian

Trong dự báo tương lai, train phải nằm trước validation/test. Random K-fold có thể đưa quan sát tương lai vào train khi dự đoán quá khứ, gây leakage.

Nested CV cho time series cần dùng splitter có thứ tự ở cả hai vòng:

- Outer TimeSeriesSplit tạo các giai đoạn test tương lai.
- Inner TimeSeriesSplit chỉ dùng lịch sử thuộc outer-training để chọn cấu hình.

### 8.2. Ví dụ cấu trúc

~~~text
Outer fold 1:
  Outer train: [quá khứ ----------------]
  Inner folds: [train -> valid] [train ------> valid]
  Outer test:                       [tương lai]

Outer fold 2:
  Outer train: [quá khứ ------------------------]
  Inner folds: [train -> valid] [train ------> valid]
  Outer test:                                     [tương lai mới]
~~~

### 8.3. Ví dụ mã với TimeSeriesSplit

~~~python
from sklearn.model_selection import TimeSeriesSplit, GridSearchCV
from sklearn.metrics import mean_absolute_error
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer

time_pipeline = make_pipeline(
    SimpleImputer(strategy="median"),
    HistGradientBoostingRegressor(random_state=42),
)

time_param_grid = {
    "histgradientboostingregressor__max_leaf_nodes": [7, 15, 31],
    "histgradientboostingregressor__learning_rate": [0.03, 0.1],
}

outer_time_cv = TimeSeriesSplit(n_splits=5, gap=0)
inner_time_cv = TimeSeriesSplit(n_splits=3, gap=0)

time_outer_scores = []

for train_idx, test_idx in outer_time_cv.split(X_time):
    search = GridSearchCV(
        estimator=time_pipeline,
        param_grid=time_param_grid,
        scoring="neg_mean_absolute_error",
        cv=inner_time_cv,
        refit=True,
        n_jobs=-1,
    )
    search.fit(X_time[train_idx], y_time[train_idx])

    prediction = search.predict(X_time[test_idx])
    score = mean_absolute_error(y_time[test_idx], prediction)
    time_outer_scores.append(score)

print("Outer MAE:", time_outer_scores)
print("Mean outer MAE:", np.mean(time_outer_scores))
~~~

Ví dụ giả định X_time đã được tạo theo thứ tự thời gian và chỉ chứa đặc trưng có sẵn tại mỗi thời điểm dự báo. Nếu target là cửa sổ tương lai, feature windows chồng lấn hoặc nhãn đến muộn, cần dùng gap, purge hoặc embargo phù hợp. Gap bằng 0 trong ví dụ không phù hợp cho mọi chuỗi.

### 8.4. Expanding window và sliding window

TimeSeriesSplit thường dùng expanding training window: tập train tăng dần qua các fold. Nếu hệ thống chỉ dùng lịch sử gần đây do concept drift, cần thiết kế sliding window hoặc giới hạn max_train_size phù hợp ở cả inner và outer loop.

## 9. Độ ổn định của lựa chọn mô hình

### 9.1. Hyperparameter stability

Sau mỗi outer fold, inner loop có thể chọn một cấu hình khác nhau. Ví dụ:

| Outer fold | C được chọn |
| ---: | ---: |
| 1 | 0,1 |
| 2 | 1,0 |
| 3 | 1,0 |
| 4 | 10,0 |
| 5 | 1,0 |

Sự thay đổi này có thể cho thấy:

- Một số cấu hình có hiệu quả gần nhau.
- Dữ liệu ít khiến lựa chọn nhạy với mẫu.
- Các fold có phân phối hoặc độ khó khác nhau.
- Không gian tìm kiếm chứa các cấu hình tương đương.

Không nên chỉ báo cấu hình được chọn nhiều nhất rồi bỏ qua outer scores. Hãy báo cả độ ổn định của lựa chọn và hiệu quả dự đoán.

### 9.2. Mean và độ biến động outer scores

Báo cáo nên có:

- Outer score từng fold.
- Mean và standard deviation.
- Phạm vi min–max hoặc median/IQR khi phân phối lệch.
- Kích thước từng outer-test fold.
- Cách chia và seed.

Các outer folds có tập train chồng lấn nên score có tương quan. Standard deviation mô tả độ biến động giữa các fold, không tự động là standard error độc lập hoặc confidence interval chính xác.

### 9.3. Repeated nested cross-validation

Nếu dữ liệu IID và đủ tài nguyên, có thể lặp nested CV với các cách chia khác nhau để đánh giá độ nhạy theo split. Điều này tăng chi phí đáng kể vì mỗi lần lặp lại toàn bộ inner searches.

Với dữ liệu có nhóm hoặc thời gian, lặp lại phải giữ đúng cấu trúc phụ thuộc. Không randomize lại theo cách phá vỡ group hoặc thứ tự thời gian chỉ để có thêm scores.

## 10. Nested CV và các phương pháp đánh giá khác

| Phương pháp | Cách hoạt động | Khi phù hợp | Hạn chế |
| --- | --- | --- | --- |
| Train/validation/test holdout | Một lần chia riêng ba tập | Dữ liệu đủ lớn, có test đại diện | Kết quả phụ thuộc một lần chia |
| K-fold CV | Lặp train/validation trên K fold | Đánh giá cấu hình đã xác định | Nếu dùng cùng CV để chọn và báo hiệu quả, có selection bias |
| Repeated K-fold | Lặp K-fold với nhiều cách chia | Đo độ nhạy theo split trong dữ liệu IID | Không tự loại selection bias nếu cùng scores dùng để chọn |
| Nested CV | Inner chọn, outer đánh giá | Dữ liệu hạn chế, cần đánh giá cả quy trình model selection | Tốn tính toán, ước lượng phụ thuộc thiết kế fold |
| Independent test sau tuning | Chọn bằng development data, test một lần | Có đủ dữ liệu giữ riêng | Test có thể không đại diện hoặc bị dùng lặp lại |

Nested CV và independent test không loại trừ nhau. Nếu có đủ dữ liệu, có thể dùng nested CV trong development để so sánh quy trình, sau đó đánh giá mô hình cuối trên một test độc lập được giữ riêng.

## 11. So sánh hai mô hình bằng nested CV

### 11.1. Dùng cùng outer splits

Khi so sánh hai quy trình A và B, nên dùng cùng outer folds để phép so sánh được ghép cặp theo các tập test giống nhau.

Với mỗi outer fold:

- Inner loop của A chọn cấu hình A chỉ từ outer-training.
- Inner loop của B chọn cấu hình B chỉ từ outer-training.
- Cả hai được đánh giá trên cùng outer-test fold.

Có thể tính chênh lệch score theo fold:

\[
\Delta_k=Score_{A,k}-Score_{B,k}.
\]

Dấu của \(\Delta_k\) phụ thuộc metric. Với metric càng cao càng tốt, \(\Delta_k>0\) có lợi cho A; với loss càng thấp càng tốt, cần định nghĩa chiều chênh lệch cho rõ.

### 11.2. Không dùng kiểm định t đơn giản một cách máy móc

Các fold không độc lập hoàn toàn vì tập train chồng lấn. Vì vậy, không nên mặc định dùng paired t-test trên K fold như thể có K quan sát độc lập để kết luận ý nghĩa thống kê.

Nếu cần kiểm định so sánh mô hình, phải chọn phương pháp phù hợp với thiết kế lấy mẫu và đơn vị độc lập. Có thể cân nhắc repeated nested CV, bootstrap theo đơn vị độc lập, corrected resampled tests hoặc một test set độc lập đủ lớn. Cần báo effect size và khoảng bất định, không chỉ p-value.

### 11.3. Không lựa chọn mô hình bằng outer scores rồi báo chúng như không thiên lệch

Nếu chạy nested CV cho 20 họ mô hình rồi chọn họ có outer mean tốt nhất, outer scores đã được dùng để chọn họ mô hình. Điểm tốt nhất có thể chịu selection bias ở cấp độ so sánh họ mô hình.

Khi cần lựa chọn giữa nhiều quy trình cấp cao, đưa lựa chọn đó vào phạm vi inner loop, hoặc giữ một test độc lập cuối cùng cho quyết định đã chốt.

## 12. Những lỗi thường gặp

1. **Tuning ngoài inner loop:** thử nhiều siêu tham số dựa trên outer-test scores.
2. **Preprocessing trước khi chia fold:** scaler, imputer hoặc feature selector đã nhìn thấy validation/test.
3. **Resample trước nested CV:** dữ liệu tổng hợp có thể rò rỉ thông tin giữa các fold.
4. **Chọn threshold trên outer-test:** outer fold không còn độc lập.
5. **Early stopping bằng outer-test:** dùng kết quả đánh giá để chọn checkpoint.
6. **Dùng random splitter cho grouped data:** mẫu cùng thực thể lọt vào cả train và test.
7. **Shuffle chuỗi thời gian:** mô hình được học từ tương lai khi dự đoán quá khứ.
8. **Dùng outer mean như performance của final model tuyệt đối:** outer model được fit trên ít mẫu hơn final model.
9. **Coi outer folds là độc lập:** đánh giá thấp bất định khi dùng công thức thống kê không phù hợp.
10. **Báo mỗi mean:** che giấu fold khó, sự biến động hoặc lựa chọn siêu tham số thiếu ổn định.
11. **Dùng quá nhiều cấu hình không có lý do:** làm tăng chi phí và nguy cơ chọn trúng kết quả may mắn.
12. **Quên refit final model:** sau đánh giá vẫn cần một quy trình rõ ràng để chọn cấu hình và fit trên toàn bộ dữ liệu phát triển.

## 13. Quy trình thực hiện và báo cáo

~~~mermaid
flowchart TD
    A["Xác định mục tiêu, metric và đơn vị độc lập"] --> B["Chọn outer và inner splitters"]
    B --> C["Đưa preprocessing và selection vào pipeline"]
    C --> D["Chạy inner search trong từng outer train"]
    D --> E["Refit cấu hình được chọn trên outer train"]
    E --> F["Đánh giá trên outer test"]
    F --> G["Tổng hợp scores và selection stability"]
    G --> H["Diễn giải giới hạn và độ bất định"]
    H --> I["Chọn cấu hình cuối trên toàn bộ development data"]
    I --> J["Fit final model và đánh giá independent test nếu có"]
~~~

Checklist:

1. Outer folds mô phỏng đúng loại dữ liệu mới cần dự đoán chưa?
2. Inner folds chỉ dùng outer-training data chưa?
3. Tất cả preprocessing được fit bên trong pipeline chưa?
4. Feature selection, resampling, calibration và threshold có nằm trong inner loop chưa?
5. Early stopping có dùng validation nội bộ thay vì outer-test không?
6. Group IDs hoặc thứ tự thời gian có được giữ đúng ở cả hai vòng không?
7. Metric và hướng tối ưu đã được chốt trước khi xem outer scores chưa?
8. Có lưu best parameters của từng outer fold không?
9. Có báo từng outer score, mean và độ biến động không?
10. Có giải thích outer scores ước lượng quy trình ở outer-training size không?
11. Có phân biệt nested CV estimate với inner best score của final search không?
12. Nếu chọn giữa nhiều họ mô hình bằng outer results, có đánh giá độc lập bổ sung không?

## 14. Bài tập tự luyện

Hãy tự giải trước khi xem phần tự đối chiếu.

### Bài 1 — Nhận diện selection bias

Một nhóm chạy 5-fold cross-validation cho 40 cấu hình. Nhóm chọn cấu hình có mean validation accuracy cao nhất rồi báo chính accuracy đó là kết quả tổng quát hóa cuối cùng.

a. Rủi ro chính của cách làm này là gì?

b. Inner loop trong nested CV giải quyết phần nào?

c. Outer loop cung cấp loại bằng chứng nào?

### Bài 2 — Vai trò của hai vòng

Một nested CV dùng outer 5-fold và inner 3-fold.

a. Mỗi outer lượt có bao nhiêu phần dữ liệu được dùng cho outer-training trong K-fold chuẩn?

b. Inner search được phép dùng outer-test fold không?

c. Mô hình được đánh giá trên tập nào?

### Bài 3 — Phát hiện leakage

Một pipeline được chuẩn hóa bằng StandardScaler.fit_transform(X) trên toàn bộ dữ liệu trước khi chạy nested CV.

a. Vì sao đây là leakage?

b. Sửa cấu trúc bằng công cụ scikit-learn nào?

c. Nếu feature selection cũng cần học từ dữ liệu, đặt ở đâu?

### Bài 4 — Dữ liệu có nhóm

Một tập ảnh có 10 ảnh cho mỗi bệnh nhân. Mục tiêu là đánh giá trên bệnh nhân mới.

a. Vì sao StratifiedKFold theo từng ảnh có thể quá lạc quan?

b. Nên dùng splitter nào?

c. Groups cần được truyền vào những bước nào?

### Bài 5 — Chuỗi thời gian

Một nhóm dùng random K-fold cho bài toán dự báo nhu cầu tháng tiếp theo.

a. Vì sao phép chia có thể gây leakage?

b. Chọn splitter nào cho outer và inner loop?

c. Khi feature window chồng lấn, cần cân nhắc thêm điều gì?

### Bài 6 — Diễn giải kết quả

Nested CV cho outer AUC lần lượt là [0,82; 0,85; 0,78; 0,84; 0,81]. Inner search thường chọn C=1, nhưng một fold chọn C=10.

a. Tính mean outer AUC.

b. Sự thay đổi C cho biết điều gì?

c. Có thể xem standard deviation giữa năm fold là confidence interval chính xác không?

d. Sau nested CV, làm thế nào để fit mô hình cuối?

### Gợi ý tự đối chiếu

**Bài 1.** a. Selection bias: cấu hình tốt nhất có thể hưởng lợi từ biến động ngẫu nhiên của chính các folds đã dùng để chọn. b. Inner loop chọn cấu hình chỉ từ outer-training data. c. Outer loop đánh giá quy trình lựa chọn trên dữ liệu chưa tham gia tuning.

**Bài 2.** a. Khoảng 80% dữ liệu ở outer-training và 20% ở outer-test trong mỗi lượt. b. Không. c. Outer-test fold.

**Bài 3.** a. Scaler đã học mean và variance từ outer-test và inner-validation. b. Đặt StandardScaler trong sklearn Pipeline để fit riêng ở mỗi training fold. c. Đặt feature selector thành một bước trong cùng pipeline.

**Bài 4.** a. Ảnh của cùng bệnh nhân có thể xuất hiện ở cả train và test, tạo thông tin nhận dạng gần trùng. b. GroupKFold hoặc StratifiedGroupKFold nếu cần cân bằng lớp và phiên bản hỗ trợ. c. Truyền groups vào outer splitter và groups của outer-training vào inner search.

**Bài 5.** a. Dữ liệu tương lai có thể nằm trong train khi đánh giá một thời điểm quá khứ. b. TimeSeriesSplit hoặc rolling-origin ở cả hai vòng. c. Dùng gap, purge hoặc embargo để tránh cửa sổ train và test chia sẻ thông tin tương lai.

**Bài 6.** a. Mean \(=(0{,}82+0{,}85+0{,}78+0{,}84+0{,}81)/5=0{,}82\). b. C=10 ở một fold có thể do mẫu hoặc cấu trúc fold khác; cần báo selection stability và không kết luận chỉ từ mode. c. Không; outer folds có tập train chồng lấn nên scores phụ thuộc. d. Chạy inner search trên toàn bộ development data, lấy best estimator đã refit để dùng; đánh giá independent test một lần nếu có.

## Tổng kết

Nested cross-validation dùng inner loop để lựa chọn mô hình và outer loop để đánh giá quy trình lựa chọn đó trên dữ liệu chưa tham gia tuning. Cách này giảm thiên lệch khi dùng cùng validation folds cho cả model selection và báo cáo hiệu quả. Mọi bước học từ dữ liệu, gồm preprocessing, feature selection, resampling, calibration, threshold và early stopping, phải nằm trong inner loop hoặc pipeline phù hợp. Splitter ở cả hai vòng phải tôn trọng nhóm và thứ tự thời gian. Outer scores cần được báo cùng độ biến động và giới hạn do fold phụ thuộc; sau đánh giá, chạy lại inner search trên toàn bộ development data để fit mô hình cuối. Nested CV không thay thế test độc lập nếu có đủ dữ liệu và cũng không sửa được một thiết kế split sai.
