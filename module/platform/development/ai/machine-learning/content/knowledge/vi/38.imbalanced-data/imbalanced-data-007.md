# Đặt bước resampling bên trong từng fold huấn luyện

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao resampling trước khi chia train/validation hoặc trước cross-validation gây data leakage.
2. Phân biệt oversampling, undersampling và cách tạo mẫu tổng hợp.
3. Mô tả đúng thứ tự fit preprocessing, resampling và estimator trong mỗi training fold.
4. Dùng imbalanced-learn Pipeline để sampler chỉ hoạt động trong quá trình fit.
5. Giữ nguyên phân phối lớp tự nhiên ở validation và test.
6. Chọn Stratified K-fold hoặc cách chia theo group/thời gian phù hợp với dữ liệu.
7. Chọn metric phù hợp cho dữ liệu mất cân bằng.
8. Phân biệt resampling với class weighting và điều chỉnh decision threshold.
9. Nhận biết tác động của resampling đến calibration và xác suất dự đoán.
10. Thiết kế nested cross-validation và đánh giá cuối không bị rò rỉ.

Bài thuộc chương **Dữ liệu mất cân bằng** của module **AI_MACHINE_LEARNING**. Khi lớp thiểu số rất ít, mô hình có thể đạt accuracy cao nhưng bỏ sót phần lớn trường hợp quan trọng. Oversampling hoặc undersampling có thể giúp quá trình học chú ý hơn đến lớp thiểu số. Tuy nhiên, nếu resample toàn bộ dữ liệu trước khi chia fold, mẫu validation có thể đã ảnh hưởng đến dữ liệu huấn luyện. Bài này tập trung vào cách đặt sampler đúng vị trí để đánh giá không bị leakage.

## 1. Dữ liệu mất cân bằng là gì?

Dữ liệu mất cân bằng xuất hiện khi số lượng mẫu giữa các lớp chênh lệch đáng kể.

Ví dụ bài toán phát hiện giao dịch gian lận:

| Lớp | Số mẫu | Tỷ lệ |
|---|---:|---:|
| Hợp lệ | 9.900 | 99% |
| Gian lận | 100 | 1% |
| Tổng | 10.000 | 100% |

Một mô hình luôn dự đoán hợp lệ có accuracy 99%, nhưng recall của lớp gian lận bằng 0. Vì vậy, accuracy đơn lẻ không phản ánh chất lượng hữu ích của mô hình trong bài toán này.

Mất cân bằng không tự động có nghĩa dữ liệu sai hoặc cần resampling. Trước tiên cần xác định:

- Lớp nào quan trọng về mặt nghiệp vụ?
- False negative và false positive có chi phí như thế nào?
- Tỷ lệ lớp trong dữ liệu đánh giá có đại diện cho deployment không?
- Mô hình có đủ dữ liệu để học lớp hiếm không?

## 2. Resampling là gì?

Resampling thay đổi số lượng mẫu trong tập dùng để huấn luyện nhằm điều chỉnh tỷ lệ giữa các lớp.

Ba nhóm phổ biến:

- **Oversampling:** tăng số mẫu của lớp thiểu số.
- **Undersampling:** giảm số mẫu của lớp đa số.
- **Synthetic sampling:** tạo thêm mẫu tổng hợp dựa trên các mẫu hiện có, ví dụ SMOTE.

Mục đích là thay đổi tín hiệu mà thuật toán học nhìn thấy trong training. Resampling không làm thay đổi phân phối thật của môi trường triển khai và không tạo ra thông tin độc lập mới về quần thể.

## 3. Vì sao phải resample bên trong từng fold?

Cross-validation chia dữ liệu thành nhiều folds. Trong mỗi vòng:

1. Một số folds được dùng để fit.
2. Fold còn lại được giữ làm validation.
3. Quy trình lặp lại để mỗi fold lần lượt làm validation.

Sampler chỉ được học từ phần training của vòng hiện tại. Nếu resample trước khi chia folds, các mẫu đã được nhân bản hoặc tạo tổng hợp có thể xuất hiện ở cả hai phía.

### Leakage khi oversample trước khi chia

Giả sử một mẫu thiểu số được nhân bản ba lần trước khi chia train/test. Một bản sao có thể nằm trong train, bản sao khác nằm trong test. Mô hình được đánh giá trên một quan sát gần như đã thấy trong huấn luyện.

Với SMOTE, vấn đề còn nghiêm trọng hơn: mẫu tổng hợp có thể được tạo bằng cách nội suy giữa hai điểm thiểu số, trong đó một điểm sau đó thuộc validation. Như vậy, validation đã góp thông tin vào mẫu huấn luyện.

### Minh họa quy trình sai và đúng

~~~text
SAI:
Toàn bộ dữ liệu
       |
       v
  Resampling
       |
       v
Chia train / validation
       |
       v
Đánh giá có nguy cơ leakage

ĐÚNG:
Toàn bộ dữ liệu
       |
       v
Chia các folds
       |
       +----------------------+
       |                      |
       v                      v
Training fold            Validation fold
       |                      |
       v                      |
Preprocessing fit             |
       |                      |
       v                      |
Resample training fold        |
       |                      |
       v                      |
Fit estimator                 |
       |                      |
       +------ Predict -------+
                  |
                  v
           Score validation
~~~

Validation fold phải giữ nguyên các quan sát gốc và tỷ lệ lớp tự nhiên của nó.

## 4. Resampling chỉ được fit trên training data

Trong mỗi fold, quy trình đúng thường là:

1. Fit bước imputation trên training fold.
2. Fit scaler/encoder trên training fold nếu cần.
3. Áp dụng biến đổi đã fit lên training fold.
4. Fit sampler và resample training fold.
5. Fit estimator trên dữ liệu đã resample.
6. Transform validation fold bằng preprocessing đã fit.
7. Dự đoán và tính metric trên validation fold chưa resample.

Thứ tự cụ thể phụ thuộc thuật toán sampler:

- SMOTE dựa trên khoảng cách, thường cần scaling trước khi tìm láng giềng.
- RandomOverSampler chỉ nhân bản mẫu nên không bắt buộc scaling.
- Sampler dựa trên cây hoặc quy tắc khác có thể có yêu cầu riêng.

Điểm cốt lõi: mọi thống kê, láng giềng hoặc quyết định của sampler phải chỉ dựa trên training fold.

## 5. Oversampling

Oversampling tăng số mẫu lớp thiểu số trong training data.

### Random oversampling

RandomOverSampler lấy mẫu có hoàn lại từ lớp thiểu số. Một mẫu có thể xuất hiện nhiều lần.

Ưu điểm:

- Dễ triển khai.
- Không tạo điểm nằm ngoài dữ liệu quan sát.
- Có thể hữu ích khi dữ liệu thiểu số ít.

Hạn chế:

- Lặp lại các mẫu cũ có thể làm mô hình overfit.
- Không bổ sung đa dạng thông tin thực sự.
- Tăng kích thước tập huấn luyện.

### SMOTE

SMOTE (Synthetic Minority Over-sampling Technique) tạo điểm mới bằng cách nội suy giữa một mẫu thiểu số và một láng giềng thiểu số:

\[
x_{new}=x_i+\lambda(x_{nn}-x_i),
\qquad \lambda\sim U(0,1).
\]

Trong đó:

- \(x_i\) là mẫu thiểu số được chọn.
- \(x_{nn}\) là một láng giềng thiểu số.
- \(\lambda\) là hệ số nội suy.

SMOTE có thể giúp giảm việc chỉ lặp lại các mẫu giống hệt nhau, nhưng các điểm tổng hợp không nhất thiết hợp lệ về mặt nghiệp vụ. Nội suy giữa hai hồ sơ có thể tạo ra tổ hợp feature không thực tế.

### Biến thể của SMOTE

- Borderline-SMOTE tập trung vào vùng gần ranh giới lớp.
- ADASYN tạo nhiều mẫu hơn ở vùng khó phân loại theo cơ chế của thuật toán.
- SMOTENC xử lý dữ liệu có cả feature số và categorical.

Các biến thể này vẫn phải được fit riêng trong training fold.

## 6. Undersampling

Undersampling giảm số mẫu lớp đa số.

### Random undersampling

RandomUnderSampler chọn ngẫu nhiên một phần mẫu của lớp đa số.

Ưu điểm:

- Giảm kích thước dữ liệu.
- Giảm thời gian huấn luyện.
- Có thể giảm việc lớp đa số áp đảo objective.

Hạn chế:

- Loại bỏ thông tin có thể hữu ích.
- Kết quả phụ thuộc cách lấy mẫu.
- Có thể bỏ mất các vùng hiếm của lớp đa số.

### Một số phương pháp chọn mẫu

- Tomek Links loại bỏ một số điểm gần nhau khác lớp theo quy tắc láng giềng.
- NearMiss chọn mẫu đa số theo khoảng cách đến lớp thiểu số.
- ClusterCentroids thay các vùng lớp đa số bằng đại diện cụm.

Phương pháp undersampling có thể thay đổi hình dạng phân phối lớp đa số. Cần đánh giá trên validation có phân phối thật.

## 7. Chọn sampling strategy

Không nhất thiết phải cân bằng lớp thành tỷ lệ 1:1. Tỷ lệ quá mạnh có thể làm mô hình học prior lớp khác xa deployment.

Với hai lớp, sampling strategy có thể chỉ định tỷ lệ mục tiêu của lớp thiểu số so với lớp đa số sau resampling.

Ví dụ:

- Giữ nguyên dữ liệu.
- Tăng lớp thiểu số lên 30% số mẫu lớp đa số.
- Cân bằng hai lớp.

Nên thử một phạm vi nhỏ, có căn cứ nghiệp vụ và chọn trong inner validation. Không nên điều chỉnh sampling ratio bằng cách nhìn test score.

## 8. Vì sao validation và test không được resample?

Validation và test dùng để ước lượng hiệu suất trên dữ liệu mà hệ thống sẽ gặp. Nếu resample chúng:

- Tỷ lệ lớp không còn giống deployment.
- Precision và các metric phụ thuộc prevalence bị thay đổi.
- Duplicate hoặc synthetic samples có thể làm metric không đại diện.
- Kết quả không phản ánh workload thực tế.

Ví dụ, precision của một mô hình phụ thuộc tỷ lệ lớp dương. Nếu test được cân bằng 50:50 trong khi deployment chỉ có 1% trường hợp dương, precision đo trên test cân bằng không thể được diễn giải trực tiếp như precision trong production.

Quy tắc: chỉ resample training fold. Validation, calibration set và test holdout phải giữ phân phối tự nhiên hoặc dùng thiết kế lấy mẫu đã biết trọng số để ước lượng đúng metric quần thể.

## 9. Stratified cross-validation

Với phân loại mất cân bằng và dữ liệu gần IID, StratifiedKFold cố gắng giữ tỷ lệ lớp tương tự trong mỗi fold.

Nếu dữ liệu có \(N_+\) mẫu dương và \(N_-\) mẫu âm, mỗi fold sẽ có tỷ lệ lớp gần với toàn bộ tập, tùy kích thước và khả năng chia nguyên.

### Điều kiện số mẫu

Mỗi fold cần có đủ mẫu của các lớp để fit và tính metric. Nếu lớp thiểu số chỉ có 4 mẫu nhưng dùng 5 folds, ít nhất một fold không thể có mẫu thiểu số theo cách chia stratified thông thường.

Đặc biệt với SMOTE, mỗi training fold phải có đủ mẫu thiểu số để tìm láng giềng. Với tham số k_neighbors mặc định là 5, số mẫu thiểu số trong training fold phải lớn hơn 5.

Không khắc phục tình trạng thiếu mẫu bằng cách sao chép toàn bộ dữ liệu trước khi chia. Hãy giảm số folds, thu thập thêm dữ liệu hoặc chọn chiến lược phù hợp hơn.

## 10. Group và temporal split khi có mất cân bằng

Stratification không được phép phá vỡ cấu trúc phụ thuộc.

### Grouped data

Nếu nhiều bản ghi thuộc cùng khách hàng, bệnh nhân hoặc thiết bị, random stratified split có thể đưa cùng entity vào train và validation.

Khi mục tiêu là tổng quát sang entity mới, hãy chia theo group. Có thể dùng StratifiedGroupKFold nếu phiên bản scikit-learn hỗ trợ và cấu trúc lớp/group cho phép.

Nếu không thể vừa giữ group vừa đạt tỷ lệ lớp mong muốn, ưu tiên tính hợp lệ của đơn vị đánh giá. Ghi rõ phân phối lớp giữa các folds và giới hạn của metric.

### Temporal data

Nếu mục tiêu là dự đoán tương lai, cần giữ thứ tự thời gian. Không shuffle dữ liệu để đạt tỷ lệ lớp đẹp hơn.

Với TimeSeriesSplit:

- Mỗi training window chỉ chứa dữ liệu quá khứ.
- Validation window nằm sau training window.
- Sampler chỉ được fit trên training window hiện tại.
- Không nội suy SMOTE qua ranh giới train/validation.

Nếu lớp thiểu số không xuất hiện trong một training window, thuật toán không thể học lớp đó từ cửa sổ ấy. Cần thiết kế cửa sổ hoặc quy trình đánh giá phù hợp với tình huống triển khai.

## 11. imbalanced-learn Pipeline

Scikit-learn Pipeline tiêu chuẩn giả định các bước trung gian có thể transform dữ liệu mà không thay đổi số lượng mẫu theo cách sampler thực hiện. SMOTE hoặc RandomUnderSampler thay đổi số hàng trong bước fit, vì vậy nên dùng Pipeline của thư viện imbalanced-learn.

Trong imblearn Pipeline:

- Khi gọi fit, sampler được fit_resample trên dữ liệu training đi qua pipeline.
- Khi gọi predict, predict_proba hoặc score, sampler không resample dữ liệu đầu vào.
- Validation/test giữ nguyên số hàng và phân phối lớp.

Đây là cơ chế giúp đặt resampling đúng bên trong từng fold khi Pipeline được truyền vào cross-validation hoặc GridSearchCV.

### Thứ tự pipeline với SMOTE

Với dữ liệu số và Logistic Regression:

1. SimpleImputer: fit trên training fold.
2. StandardScaler: fit trên training fold.
3. SMOTE: tạo mẫu chỉ từ training fold đã biến đổi.
4. LogisticRegression: fit trên tập training đã resample.

Validation được transform bằng imputer/scaler đã fit, sau đó đi thẳng đến estimator để dự đoán.

Với cây quyết định hoặc Random Forest, scaling thường không cần thiết. Tuy nhiên, imputation vẫn phải fit riêng trong từng fold.

## 12. Vì sao không dùng sampler trước cross-validation?

Ví dụ quy trình sai:

1. Gọi SMOTE trên toàn bộ X, y.
2. Chạy cross_val_score trên dữ liệu mới.

Cross-validation lúc này không còn đánh giá mô hình trên các fold độc lập với bước tạo mẫu. Neighbor graph của SMOTE đã được tính từ cả các quan sát sau này nằm trong validation.

Một quy trình khác cũng sai:

1. Random oversample toàn bộ dữ liệu.
2. Chia train/test.
3. Báo test score.

Các bản sao của cùng một mẫu có thể xuất hiện ở cả hai phía. Test score trở nên lạc quan.

Đưa sampler vào Pipeline trước khi gọi cross-validation là cách đúng; Pipeline phải là estimator được cross-validation clone và fit riêng ở từng fold.

## 13. Metric phù hợp cho dữ liệu mất cân bằng

Không nên chỉ dựa vào accuracy.

### Precision và recall

\[
Precision=\frac{TP}{TP+FP},
\qquad
Recall=\frac{TP}{TP+FN}.
\]

- Precision cao: trong các dự đoán dương, tỷ lệ đúng cao.
- Recall cao: mô hình tìm được nhiều mẫu dương thật.

### F1 và F-beta

\[
F_1=2\frac{Precision\cdot Recall}{Precision+Recall}.
\]

F-beta:

\[
F_\beta=(1+\beta^2)
\frac{Precision\cdot Recall}
{\beta^2 Precision+Recall}.
\]

Beta lớn hơn 1 ưu tiên recall; beta nhỏ hơn 1 ưu tiên precision.

### Balanced accuracy

Với phân loại nhị phân:

\[
BalancedAccuracy=\frac{TPR+TNR}{2}.
\]

Metric này cho trọng số bằng nhau giữa recall của các lớp.

### PR-AUC và average precision

- Precision-recall curve hữu ích khi lớp dương hiếm.
- Average Precision (AP) tổng hợp precision theo recall theo định nghĩa của thư viện.
- PR-AUC có thể được tính bằng quy tắc tích phân; AP và diện tích trapezoid không nhất thiết bằng nhau.

ROC-AUC vẫn có thể hữu ích, nhưng khi lớp dương rất hiếm, nó có thể trông tốt dù precision thực tế thấp. Nên báo PR curve/AP cùng precision, recall ở threshold vận hành.

## 14. Chọn threshold sau resampling

Resampling làm thay đổi tỷ lệ lớp trong dữ liệu huấn luyện. Mô hình học từ prior lớp đã được điều chỉnh, vì vậy xác suất dự đoán có thể không còn calibrated theo prevalence tự nhiên.

Không mặc định threshold 0,5 là tối ưu.

Có thể chọn threshold theo:

- Chi phí false positive và false negative.
- Recall tối thiểu cần đạt.
- Precision tối thiểu cần đạt.
- Ngân sách số trường hợp cần kiểm tra thủ công.
- Utility hoặc expected cost của quyết định.

Threshold phải được chọn trên validation có phân phối phù hợp hoặc trong inner CV. Không chọn threshold trên test.

## 15. Calibration sau resampling

Một mô hình có thể xếp hạng tốt nhưng xác suất dự đoán không phản ánh đúng xác suất xảy ra trong deployment.

Ví dụ: sau oversampling, training set có tỷ lệ positive 30%, trong khi production chỉ có 1%. Nếu không hiệu chỉnh, mô hình có thể dự đoán xác suất dương cao hơn prevalence thực.

Calibration có thể dùng:

- Platt scaling.
- Isotonic regression.
- Calibration methods phù hợp khác.

Calibration phải được fit trên dữ liệu có nhãn giữ prevalence tự nhiên, tách khỏi dữ liệu dùng để fit base model theo protocol phù hợp. Nếu dùng cross-validation, calibration cũng cần được lồng đúng để tránh dùng dự đoán in-sample.

Không dùng test holdout để fit calibrator. Test chỉ đánh giá chất lượng xác suất sau khi pipeline và calibrator đã được khóa.

## 16. Resampling hay class weighting?

Class weighting thay đổi mức đóng góp của từng lớp trong loss mà không thay đổi số hàng.

Ví dụ với weighted loss:

\[
J(\theta)=
-\sum_{i=1}^{N}w_{y_i}\log P_\theta(y_i\mid x_i).
\]

### Resampling

Ưu điểm:

- Có thể thay đổi phân phối batch mà optimizer nhìn thấy.
- Hữu ích với thuật toán nhạy với tần suất mẫu.
- Có nhiều kỹ thuật tạo hoặc chọn mẫu.

Hạn chế:

- Có thể tạo leakage nếu đặt sai vị trí.
- Oversampling có thể overfit.
- Undersampling loại bỏ thông tin.
- Tăng chi phí hoặc thay đổi prior.

### Class weighting

Ưu điểm:

- Không nhân bản hoặc loại bỏ hàng.
- Dễ dùng với estimator hỗ trợ class_weight/sample_weight.
- Tránh một số rủi ro do tạo mẫu tổng hợp.

Hạn chế:

- Không phải estimator nào cũng hỗ trợ.
- Trọng số quá lớn có thể làm optimization khó ổn định.
- Không giải quyết mọi vấn đề về overlap hoặc thiếu thông tin lớp hiếm.

Có thể thử cả hai, nhưng mọi lựa chọn phải được đánh giá trong validation protocol đúng. Không kết hợp weighting và resampling một cách máy móc vì có thể khuếch đại quá mức tác động của lớp thiểu số.

## 17. Chọn sampler và tham số trong inner CV

Các lựa chọn cũng là hyperparameter:

- Loại sampler.
- Sampling strategy.
- Số láng giềng SMOTE.
- Loại distance metric.
- Tỷ lệ undersampling.
- Có dùng class weighting hay không.

Nếu thử nhiều lựa chọn, phải chọn trong inner CV hoặc validation development. Outer CV/test chỉ đánh giá quy trình đã khóa.

Với SMOTE, k_neighbors cần nhỏ hơn số mẫu thiểu số có trong mỗi training fold. Grid search có thể thất bại nếu một fold có quá ít mẫu. Hãy tính số mẫu thiểu số nhỏ nhất của training folds trước khi đặt search space.

## 18. Ví dụ Python: đặt SMOTE trong Pipeline của cross-validation

Ví dụ sử dụng imbalanced-learn Pipeline. Sampler chỉ chạy khi fit trên từng training fold; validation fold được giữ nguyên.

~~~python
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    make_scorer,
)
from sklearn.model_selection import (
    StratifiedKFold,
    cross_validate,
)
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline

X, y = make_classification(
    n_samples=3000,
    n_features=20,
    n_informative=5,
    n_redundant=3,
    weights=[0.97, 0.03],
    random_state=42,
)

pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("sampler", SMOTE(
        sampling_strategy=0.5,
        k_neighbors=3,
        random_state=42,
    )),
    ("classifier", LogisticRegression(max_iter=2000)),
])

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=17,
)

scoring = {
    "average_precision": "average_precision",
    "balanced_accuracy": make_scorer(balanced_accuracy_score),
}

results = cross_validate(
    pipeline,
    X,
    y,
    cv=cv,
    scoring=scoring,
    return_train_score=True,
)

print("Validation AP:", results["test_average_precision"])
print("Mean AP:", results["test_average_precision"].mean())
print("Balanced accuracy:", results["test_balanced_accuracy"])
~~~

Lưu ý:

- SMOTE nằm trong imblearn Pipeline, không chạy trước cross-validation.
- Scaler được fit trên training fold trước khi SMOTE tính láng giềng.
- Validation fold không được resample khi scoring.
- Kết quả là minh họa trên dữ liệu tổng hợp, không phải bằng chứng về hiệu quả của SMOTE trên mọi bài toán.

## 19. Ví dụ Python: GridSearchCV chọn sampling strategy

Ví dụ sau tìm sampling ratio và số láng giềng trong inner CV. GridSearchCV clone và fit pipeline riêng ở mỗi fold.

~~~python
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.preprocessing import StandardScaler
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline

X, y = make_classification(
    n_samples=2500,
    n_features=15,
    n_informative=5,
    weights=[0.96, 0.04],
    random_state=12,
)

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("smote", SMOTE(random_state=12)),
    ("model", LogisticRegression(max_iter=2000)),
])

param_grid = {
    "smote__sampling_strategy": [0.25, 0.5, 0.75],
    "smote__k_neighbors": [3, 5],
    "model__C": [0.1, 1.0, 10.0],
}

inner_cv = StratifiedKFold(
    n_splits=4,
    shuffle=True,
    random_state=21,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="average_precision",
    cv=inner_cv,
    refit=True,
    n_jobs=-1,
)
search.fit(X, y)

print("Best parameters:", search.best_params_)
print("Best inner CV AP:", search.best_score_)
~~~

Đây là inner search để lựa chọn cấu hình. best_score_ không phải một ước lượng test độc lập sau khi đã chọn cấu hình. Để đánh giá toàn bộ quy trình search, đặt GridSearchCV này bên trong outer cross-validation hoặc giữ một test holdout chưa từng được dùng để lựa chọn.

## 20. Ví dụ Python: holdout test giữ phân phối tự nhiên

Ví dụ minh họa chia test trước, tìm cấu hình trên training/development data, rồi đánh giá test chưa resample.

~~~python
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    classification_report,
)
from sklearn.model_selection import train_test_split, GridSearchCV, StratifiedKFold
from sklearn.preprocessing import StandardScaler
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline

X, y = make_classification(
    n_samples=4000,
    n_features=20,
    n_informative=6,
    weights=[0.98, 0.02],
    random_state=31,
)

X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=42,
)

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("smote", SMOTE(random_state=42, k_neighbors=3)),
    ("model", LogisticRegression(max_iter=2000)),
])

search = GridSearchCV(
    pipeline,
    param_grid={
        "smote__sampling_strategy": [0.25, 0.5],
        "model__C": [0.1, 1.0, 10.0],
    },
    scoring="average_precision",
    cv=StratifiedKFold(
        n_splits=4,
        shuffle=True,
        random_state=7,
    ),
    refit=True,
)
search.fit(X_dev, y_dev)

# predict_proba không gọi sampler; X_test giữ tỷ lệ lớp ban đầu.
test_probability = search.predict_proba(X_test)[:, 1]
test_prediction = search.predict(X_test)

print("Test AP:", average_precision_score(y_test, test_probability))
print(classification_report(y_test, test_prediction, digits=3))
print("Original test prevalence:", y_test.mean())
~~~

Không gọi SMOTE trực tiếp trên X_test hoặc y_test. Nếu muốn fit lại estimator trên toàn bộ development data sau khi chọn cấu hình, có thể dùng search.best_estimator_ đã refit trên X_dev. Test vẫn chỉ được dùng để đánh giá cuối.

## 21. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Resample trước train/test split | Bản sao hoặc mẫu tổng hợp có thể rò rỉ sang test | Chia trước, resample trong training |
| Resample trước cross-validation | Validation ảnh hưởng neighbor graph hoặc mẫu được nhân bản | Đặt sampler trong imblearn Pipeline |
| Dùng sklearn Pipeline cho SMOTE | Sampler thay đổi số hàng và không tuân theo transform thông thường | Dùng imblearn.pipeline.Pipeline |
| Resample validation/test | Thay đổi prevalence và làm metric không đại diện | Giữ validation/test nguyên trạng |
| Scale toàn bộ dữ liệu trước CV | Leakage từ validation folds | Đặt scaler trong Pipeline |
| SMOTE trước khi scale feature | Khoảng cách có thể bị feature lớn chi phối | Scale trong training fold trước SMOTE |
| Dùng quá nhiều neighbors khi lớp hiếm | Fold không đủ mẫu thiểu số | Kiểm tra số mẫu nhỏ nhất và giảm k |
| Ép tỷ lệ 1:1 trong mọi trường hợp | Có thể làm prior học lệch xa deployment | Tune sampling ratio trên validation |
| Chỉ báo accuracy | Bỏ qua false negative của lớp hiếm | Báo AP/PR-AUC, recall, precision, F1 |
| Chọn threshold trên test | Test bị dùng trong model selection | Chọn threshold trên validation/inner CV |
| Coi xác suất sau SMOTE là calibrated | Resampling làm thay đổi prior huấn luyện | Calibrate trên dữ liệu tự nhiên tách biệt |
| Dùng stratified random split cho dữ liệu nhóm/thời gian | Có thể phá vỡ cấu trúc và gây leakage | Group hoặc temporal split |
| Kết hợp class weight và oversampling quá mạnh | Khuếch đại tác động lớp thiểu số ngoài dự kiến | Đánh giá từng chiến lược và kết hợp có kiểm soát |
| Chọn sampler bằng outer/test score | Tạo selection bias | Chọn trong inner CV, đánh giá ở outer/test |

## 22. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Phát hiện leakage

Một nhóm có 1.000 mẫu lớp đa số và 50 mẫu lớp thiểu số. Họ chạy SMOTE trên toàn bộ dữ liệu để tạo 1.000 mẫu thiểu số, sau đó mới dùng 5-fold cross-validation.

1. Quy trình này sai ở đâu?
2. Vì sao validation score có thể lạc quan?
3. Cần sửa lại pipeline như thế nào?

### Bài 2 — Đặt sampler đúng vị trí

Một pipeline gồm imputation, scaling, SMOTE và Logistic Regression.

Hãy viết đúng thứ tự các bước trong một training fold và mô tả đường đi của validation fold.

### Bài 3 — Chọn số folds

Tập dữ liệu chỉ có 18 mẫu thiểu số. Nhóm muốn dùng 10-fold CV và SMOTE với k_neighbors=5.

Những rủi ro nào có thể xảy ra? Hãy đề xuất cách điều chỉnh.

### Bài 4 — Metric

Một mô hình có accuracy 98%, recall lớp dương 20% và precision 40%.

1. Vì sao accuracy có thể gây hiểu nhầm?
2. Nêu ít nhất ba metric cần xem thêm.

### Bài 5 — Grouped data

Một bộ dữ liệu y tế có nhiều ảnh của cùng bệnh nhân. Mục tiêu là dự đoán cho bệnh nhân mới.

Vì sao StratifiedKFold thông thường có thể không phù hợp? Cần chọn splitter nào và đặt SMOTE ở đâu?

### Bài 6 — Calibration

Sau SMOTE, mô hình cho xác suất dương trung bình cao hơn nhiều so với prevalence production.

1. Vì sao điều này có thể xảy ra?
2. Dùng tập nào để calibration?
3. Vì sao không fit calibrator trên test?

### Gợi ý tự đối chiếu

1. SMOTE đã dùng toàn bộ dữ liệu để tạo mẫu trước khi chia folds. Mẫu validation có thể tham gia tạo điểm synthetic trong training. Chia folds trước rồi đặt SMOTE trong imblearn Pipeline để sampler chỉ fit trên training fold.
2. Fit imputer và scaler trên training fold; transform training; SMOTE trên training đã transform; fit Logistic Regression. Validation chỉ transform bằng imputer/scaler đã fit rồi predict/score, không resample.
3. Một số training folds có thể không đủ mẫu thiểu số cho 5 neighbors; validation folds cũng có thể có rất ít mẫu dương. Giảm số folds, giảm k_neighbors theo số mẫu nhỏ nhất, thu thập thêm dữ liệu hoặc dùng class weighting và báo độ bất định.
4. Accuracy chủ yếu phản ánh lớp đa số. Xem precision, recall, F1/F-beta, balanced accuracy, PR-AUC/AP, confusion matrix và calibration.
5. Các ảnh cùng bệnh nhân phụ thuộc; random split có thể đưa bệnh nhân vào cả train và validation. Dùng StratifiedGroupKFold nếu phù hợp hoặc GroupKFold; SMOTE chỉ fit trên training portion của từng fold sau preprocessing.
6. SMOTE thay đổi prior lớp trong training nên xác suất có thể không khớp prevalence production. Dùng calibration set hoặc out-of-fold predictions có nhãn và prevalence tự nhiên. Test phải giữ riêng để đánh giá cuối, không fit calibrator.

## 23. Checklist triển khai resampling trong cross-validation

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Class distribution | Đã đo số mẫu và tỷ lệ từng lớp chưa? |
| Business objective | Chi phí false positive/false negative đã rõ chưa? |
| Split | Đã chia train/validation trước mọi bước resampling chưa? |
| Fold composition | Mỗi training fold có đủ mẫu thiểu số không? |
| Preprocessing | Imputer/scaler/encoder có fit riêng trong từng training fold không? |
| Sampler | Sampler có nằm trong imblearn Pipeline không? |
| Fit scope | fit_resample chỉ nhận training fold hiện tại chứ? |
| Validation | Validation fold có giữ nguyên mẫu và prevalence không? |
| Test | Test holdout có được giữ nguyên và chưa dùng để lựa chọn không? |
| SMOTE | k_neighbors có phù hợp số mẫu thiểu số tối thiểu không? |
| Data type | Feature categorical có cần SMOTENC hoặc phương pháp khác không? |
| Split structure | Có cần Group hoặc temporal split thay stratified random split không? |
| Metric | Có AP/PR-AUC, precision, recall và balanced accuracy không? |
| Threshold | Threshold có được chọn trên validation không? |
| Calibration | Xác suất có được kiểm tra trên prevalence tự nhiên không? |
| Comparison | Có so sánh resampling với class weighting/baseline không? |
| Reproducibility | Có lưu sampler, ratio, k, folds và random seeds không? |

**Ghi nhớ:** Resampling là một bước học từ dữ liệu và phải được fit bên trong từng training fold. Chia dữ liệu trước, đặt preprocessing và sampler trong imblearn Pipeline, chỉ resample phần training, rồi đánh giá trên validation/test giữ nguyên phân phối tự nhiên. Stratification giúp giữ tỷ lệ lớp khi dữ liệu gần IID, nhưng group hoặc temporal structure phải được ưu tiên khi mục tiêu triển khai đòi hỏi. Chọn metric và threshold theo chi phí nghiệp vụ, đồng thời kiểm tra calibration vì resampling có thể làm thay đổi prior mà mô hình nhìn thấy.
