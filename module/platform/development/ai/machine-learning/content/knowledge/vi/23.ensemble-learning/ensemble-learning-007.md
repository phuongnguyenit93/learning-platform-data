# Regularization qua learning rate, số cây, độ sâu và subsampling

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao mô hình boosting có thể overfit khi thêm quá nhiều cây hoặc dùng cây cơ sở quá sâu.
2. Mô tả vai trò của **learning rate**, **n_estimators**, **max_depth** và **subsample** trong Gradient Boosting.
3. Phân biệt shrinkage (giảm bước cập nhật), giới hạn độ phức tạp cây và lấy mẫu ngẫu nhiên theo dòng/đặc trưng.
4. Giải thích vì sao tác động của số cây khác nhau giữa boosting và bagging/random forest.
5. Chọn một vùng siêu tham số hợp lý, theo dõi validation curve và dùng early stopping mà không rò rỉ test.
6. Đánh giá trade-off bias–variance bằng metric, độ ổn định, thời gian huấn luyện và chi phí dự đoán.
7. Xây dựng pipeline và quy trình cross-validation phù hợp với dữ liệu độc lập, dữ liệu theo nhóm hoặc theo thời gian.

Bài thuộc chương **Mô hình tổ hợp** của module **AI_MACHINE_LEARNING**. Ensemble kết hợp nhiều mô hình cơ sở để cải thiện dự đoán. Với Gradient Boosting, các cây được thêm tuần tự để sửa sai số còn lại của tổ hợp hiện tại. Cách học tuần tự này tạo ra mô hình mạnh, nhưng cũng khiến số cây, độ sâu, learning rate và subsampling trở thành các nút điều khiển quan trọng đối với độ phức tạp và khả năng khái quát hóa.

## 1. Vì sao cần regularization cho mô hình tổ hợp?

Một cây quyết định đơn có thể tạo các quy tắc rất chi tiết và ghi nhớ nhiễu trong train. Boosting cộng dồn nhiều cây; nếu mỗi cây quá mạnh hoặc được thêm quá nhiều, tổ hợp có thể học cả những sai lệch riêng của tập huấn luyện.

Trong bài toán dự đoán người học có hoàn thành khóa học hay không, mô hình có thể học:

- Quy luật tổng quát: người học có hoạt động đều và hoàn thành bài tập thường có khả năng hoàn thành cao hơn.
- Tương tác có ích: tác động của số lần đăng nhập có thể khác nhau giữa khóa học ngắn và dài.
- Nhiễu riêng: một mã thiết bị hiếm hoặc một mẫu dữ liệu lỗi tình cờ gắn với nhãn dương trong train.

Regularization giúp hạn chế việc mô hình dựa quá nhiều vào các quy luật mong manh. Mục tiêu là giữ tín hiệu có thể tái hiện trên dữ liệu mới, đồng thời duy trì hiệu năng và chi phí vận hành phù hợp.

### Dấu hiệu overfitting

| Dấu hiệu | Có thể cho biết |
|---|---|
| Train loss tiếp tục giảm nhưng validation loss tăng | Các cây mới đang học chi tiết không tổng quát |
| Train score rất cao, validation score thấp hơn rõ | Độ phức tạp mô hình có thể quá lớn |
| Cấu trúc/feature importance thay đổi mạnh giữa các split | Mô hình nhạy với mẫu huấn luyện |
| Tăng số cây chỉ cải thiện train | Cần kiểm tra early stopping hoặc learning rate |
| Validation tốt nhưng test suy giảm | Validation có thể chưa đại diện, hoặc đã bị dùng quá nhiều để chọn mô hình |

Không có một tham số nào giải quyết mọi nguyên nhân. Cần xem đồng thời loss/metric, cấu trúc cây cơ sở, cách lấy mẫu và thiết kế đánh giá.

## 2. Gradient Boosting xây dựng tổ hợp như thế nào?

Gradient Boosting tạo mô hình cộng dồn:

\[
F_M(x)=F_0(x)+\sum_{m=1}^{M}\eta h_m(x),
\]

trong đó:

- \(F_0(x)\) là dự đoán khởi tạo.
- \(h_m(x)\) là cây cơ sở thứ \(m\), thường là cây hồi quy nhỏ.
- \(M\) là số stage/cây được thêm vào.
- \(\eta\) là learning rate (shrinkage).

Ở mỗi stage, thuật toán tìm cây mới để giảm loss của mô hình hiện tại. Với loss khả vi, cây thường được fit vào negative gradient của loss theo dự đoán hiện tại; vì vậy các cây sau tập trung sửa phần mô hình đang dự đoán chưa tốt.

### Bốn nút điều khiển chính

| Tham số | Vai trò | Câu hỏi cần trả lời |
|---|---|---|
| **learning_rate** | Thu nhỏ đóng góp của mỗi cây | Mỗi bước cập nhật nên mạnh đến mức nào? |
| **n_estimators** | Số cây/stage tuần tự | Mô hình được phép cập nhật bao nhiêu lần? |
| **max_depth** | Độ sâu của từng cây cơ sở | Mỗi cây được học tương tác phức tạp đến đâu? |
| **subsample** | Tỷ lệ mẫu dùng để fit mỗi cây | Mỗi stage nhìn thấy bao nhiêu dòng dữ liệu? |

Các tham số tương tác với nhau. Ví dụ, giảm learning rate thường cần tăng số cây để đạt cùng mức độ khớp; giảm depth có thể cần nhiều stage hơn để mô hình hóa các quan hệ phức tạp.

## 3. Learning rate — shrinkage cho mỗi cây

Learning rate \(\eta\) nhân với đầu ra của cây mới trước khi cộng vào tổ hợp:

\[
F_m(x)=F_{m-1}(x)+\eta h_m(x).
\]

Nếu \(\eta\) nhỏ, mỗi cây chỉ điều chỉnh mô hình một lượng nhỏ. Quá trình học chậm hơn nhưng thường có thể tạo ra tổ hợp ổn định hơn và cần nhiều cây hơn.

### Trực giác

Giả sử một cây mới đưa ra điều chỉnh \(h_m(x)=2\):

| Learning rate | Đóng góp thực tế \(\eta h_m(x)\) |
|---:|---:|
| 1,0 | 2,0 |
| 0,3 | 0,6 |
| 0,1 | 0,2 |
| 0,03 | 0,06 |

Learning rate thấp làm mỗi lần cập nhật dè dặt hơn. Điều đó không tự bảo đảm mô hình tốt hơn: nếu số cây quá ít, mô hình có thể underfit.

### Chọn learning rate

- Bắt đầu bằng một vài giá trị trên thang log, chẳng hạn 0,2; 0,1; 0,05; 0,02.
- Với learning rate thấp, tăng ngân sách số cây và theo dõi validation.
- Tránh chọn giá trị cực nhỏ nếu không đủ ngân sách huấn luyện.
- Đánh giá chất lượng và thời gian fit cùng nhau.

Không có quy tắc rằng learning rate càng thấp luôn càng tốt. Giá trị phù hợp phụ thuộc loss, dữ liệu, cây cơ sở, số stage và mức nhiễu.

## 4. n_estimators — số cây tuần tự

Trong Gradient Boosting, **n_estimators** là số stage boosting. Mỗi stage thêm một cây mới vào tổng dự đoán.

### Quá ít cây

- Tổ hợp chưa sửa đủ sai số.
- Train và validation đều có thể còn loss cao.
- Mô hình có bias lớn hoặc chưa hội tụ đủ.

### Quá nhiều cây

- Train loss tiếp tục giảm.
- Validation loss có thể ngừng cải thiện rồi tăng.
- Thời gian fit và kích thước mô hình tăng.
- Suy luận phải đi qua nhiều cây hơn.

Tuy nhiên, không phải cứ thêm cây là chắc chắn overfit ngay. Với learning rate nhỏ, nhiều cây có thể cần thiết để đạt hiệu năng tốt. Điểm dừng phải được chọn bằng validation hoặc cross-validation.

### Learning rate và số cây phải được chọn cùng nhau

Một quy tắc thực nghiệm thường dùng là: khi giảm learning rate, tăng số cây cần thử. Quan hệ không phải nghịch đảo chính xác; không thể khẳng định giảm learning rate 10 lần thì chỉ cần tăng cây đúng 10 lần.

| Learning rate | Số cây nên khảo sát | Ý nghĩa |
|---:|---:|---|
| 0,2 | 100–300 | Bước lớn, cần kiểm tra sớm nguy cơ overfit |
| 0,1 | 200–600 | Điểm khởi đầu thường dùng |
| 0,05 | 400–1.200 | Bước nhỏ hơn, cần thêm stage |
| 0,02 | 800–2.000 | Có thể tốn thời gian đáng kể |

Các khoảng trên chỉ là ví dụ để lập ngân sách thử nghiệm, không phải khuyến nghị phổ quát. Số cây tốt nhất có thể nằm ngoài các khoảng đó.

## 5. Max depth — độ phức tạp của cây cơ sở

Trong Gradient Boosting dạng cây, mỗi \(h_m(x)\) thường là cây quyết định nhỏ. **max_depth** giới hạn độ sâu của từng cây, không phải độ sâu của toàn bộ tổ hợp.

### Cây nông

- Mỗi cây chỉ học một vài điều kiện.
- Cây stump depth 1 thường học một phép chia, nên tổ hợp có thể cộng dồn nhiều quy tắc đơn giản.
- Có xu hướng giảm variance của từng learner, nhưng có thể cần nhiều cây để biểu diễn tương tác.

### Cây sâu

- Có thể học tương tác giữa nhiều đặc trưng trong một stage.
- Mỗi cây có năng lực biểu diễn cao hơn.
- Có nguy cơ học nhiễu và làm tăng variance, đặc biệt khi dữ liệu ít.
- Có thể giảm số cây cần thiết nhưng làm mỗi cây phức tạp hơn.

### Chọn độ sâu theo cấu trúc bài toán

| Độ sâu | Cách hiểu trực giác | Khi thử |
|---:|---|---|
| 1 | Quy tắc một mức, hiệu ứng đơn giản | Baseline mạnh, dữ liệu ít hoặc cần regularization cao |
| 2–3 | Có thể mô tả một số tương tác nhỏ | Điểm khởi đầu phổ biến cho boosting |
| 4–6 | Học tương tác sâu hơn | Khi có đủ dữ liệu và validation chứng minh lợi ích |
| Lớn hơn | Cây cơ sở rất linh hoạt | Chỉ thử khi có bằng chứng và ngân sách phù hợp |

Độ sâu tốt phụ thuộc số mẫu, số đặc trưng, độ nhiễu và metric. Cây sâu hơn không mặc nhiên tốt hơn vì nó có thể giảm train loss mà không cải thiện dữ liệu mới.

## 6. Subsample — stochastic gradient boosting

Với **subsample=1.0**, mỗi cây thường được fit trên toàn bộ mẫu train ở mỗi stage.

Với **subsample<1.0**, mỗi stage sử dụng một mẫu con ngẫu nhiên của train để fit cây. Đây là stochastic gradient boosting.

Ví dụ, nếu có 10.000 dòng:

- **subsample=1.0**: mỗi stage dùng 10.000 dòng.
- **subsample=0.8**: mỗi stage dùng khoảng 8.000 dòng.
- **subsample=0.5**: mỗi stage dùng khoảng 5.000 dòng.

Các dòng được chọn lại qua các stage; một dòng có thể xuất hiện ở stage này nhưng vắng mặt ở stage khác.

### Vì sao subsampling có thể regularize?

- Mỗi cây không nhìn thấy toàn bộ dữ liệu.
- Nhiễu riêng của một số dòng khó chi phối mọi stage.
- Ngẫu nhiên hóa có thể giảm tương quan giữa các cây và giảm variance.
- Có thể giảm chi phí fit mỗi cây vì dùng ít dòng hơn.

### Đánh đổi

- Subsample thấp có thể làm tăng bias hoặc khiến gradient ước lượng nhiễu hơn.
- Quá thấp có thể khiến mô hình bỏ lỡ nhóm hiếm hoặc mẫu quan trọng.
- Tính ngẫu nhiên làm kết quả thay đổi theo seed; cần đánh giá độ ổn định.
- Subsampling không thay thế việc chia train/validation/test đúng cách.

Thử các giá trị như 1,0; 0,8; 0,6 hoặc 0,5 để khảo sát. Đây là các điểm khởi đầu; chọn theo validation và cấu trúc dữ liệu.

## 7. Subsample khác feature subsampling

Hai loại lấy mẫu ngẫu nhiên cần phân biệt:

- **Row subsampling:** chọn một phần dòng dữ liệu cho mỗi cây; trong scikit-learn GradientBoostingClassifier dùng tham số **subsample**.
- **Feature subsampling:** giới hạn số đặc trưng được xem xét khi tìm split; trong nhiều estimator cây dùng **max_features**.

Row subsampling làm thay đổi quan sát mà cây học ở mỗi stage. Feature subsampling làm thay đổi tập đặc trưng có thể được xét tại nút hoặc cây, tùy estimator.

Hai cách có thể kết hợp, nhưng không nên gọi chung là subsample. Với dữ liệu có feature rất quan trọng hoặc nhóm đặc trưng nhỏ, feature subsampling quá mạnh có thể làm mất tín hiệu cần thiết.

## 8. Các regularization bổ trợ cho cây cơ sở

Ngoài bốn tham số chính, có thể kiểm soát learner bằng:

| Tham số | Tác động |
|---|---|
| **min_samples_leaf** | Yêu cầu mỗi lá có đủ mẫu, giảm quy tắc dựa trên ít quan sát |
| **min_samples_split** | Ngăn chia nút có quá ít mẫu |
| **max_leaf_nodes** | Giới hạn số lá của mỗi cây |
| **min_impurity_decrease** | Chỉ chấp nhận split có cải thiện đủ lớn |
| **max_features** | Giới hạn số đặc trưng xét khi tìm split |

Với GradientBoostingClassifier/Regressor cổ điển của scikit-learn, các tham số cây như **max_depth**, **min_samples_leaf** và **max_features** được truyền cho cây cơ sở. Không phải mọi thư viện boosting đều có cùng API.

### L2 regularization trong boosting hiện đại

Các thư viện như XGBoost, LightGBM hoặc HistGradientBoosting của scikit-learn có thêm những cơ chế riêng như phạt trọng số lá, giới hạn số lá, regularization L2 hoặc early stopping. Tên và ý nghĩa chính xác phụ thuộc thư viện; không nên sao chép tham số giữa các API mà không kiểm tra.

Ví dụ, **HistGradientBoostingClassifier** có **l2_regularization**, **max_leaf_nodes**, **max_depth**, **learning_rate** và **max_iter**; API này không có tham số row **subsample** giống **GradientBoostingClassifier** cổ điển.

## 9. Early stopping — dừng khi validation không còn cải thiện

Thay vì chọn cố định số cây từ đầu, có thể huấn luyện với ngân sách stage lớn rồi theo dõi metric validation qua từng stage.

Quy trình:

1. Fit mô hình trên train.
2. Sau mỗi stage, dự đoán validation.
3. Tính loss hoặc metric đã chọn.
4. Lưu stage tốt nhất.
5. Dừng khi validation không cải thiện trong một số vòng hoặc chọn số cây tốt nhất rồi fit lại.

Với **GradientBoostingClassifier**, có các phương thức **staged_predict** và **staged_predict_proba** để quan sát dự đoán sau từng stage.

### Early stopping tích hợp

**GradientBoostingClassifier** có **n_iter_no_change**, **validation_fraction** và **tol** trong các phiên bản scikit-learn hỗ trợ. Khi bật, estimator giữ một phần dữ liệu train làm validation nội bộ để quyết định dừng.

Lưu ý:

- Validation nội bộ được tạo từ train; không phải test cuối.
- Nếu dữ liệu có group, người học lặp lại hoặc thời gian, phép chia nội bộ ngẫu nhiên có thể không phù hợp.
- Với dữ liệu theo thời gian hoặc group, nên tự tạo validation theo đúng cấu trúc và dùng **staged_predict_proba**.
- Không dùng test để quyết định stage dừng.

## 10. Ví dụ Python: theo dõi validation theo số cây

Ví dụ sau minh họa việc fit boosting trên train rồi chọn stage dựa trên log loss của validation. Test được giữ riêng để đánh giá cuối.

~~~python
import numpy as np
import pandas as pd

from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import log_loss, balanced_accuracy_score

# X_train, y_train, X_valid, y_valid, X_test, y_test
# đã được chia trước theo cấu trúc dữ liệu phù hợp.

model = GradientBoostingClassifier(
    n_estimators=800,
    learning_rate=0.05,
    max_depth=2,
    min_samples_leaf=10,
    subsample=0.8,
    random_state=42,
)
model.fit(X_train, y_train)

validation_losses = []
for probability in model.staged_predict_proba(X_valid):
    validation_losses.append(
        log_loss(y_valid, probability, labels=model.classes_)
    )

best_stage = int(np.argmin(validation_losses) + 1)
best_validation_loss = validation_losses[best_stage - 1]

print("Best number of trees:", best_stage)
print("Best validation log loss:", best_validation_loss)

# Fit lại trên tập train đã dùng để chọn cấu hình và validation.
# X_train_full/y_train_full là dữ liệu train + validation.
final_model = GradientBoostingClassifier(
    n_estimators=best_stage,
    learning_rate=0.05,
    max_depth=2,
    min_samples_leaf=10,
    subsample=0.8,
    random_state=42,
)
final_model.fit(X_train_full, y_train_full)

# Test chỉ được dùng sau khi đã khóa cấu hình.
test_probability = final_model.predict_proba(X_test)
test_prediction = final_model.predict(X_test)

print(
    "Test log loss:",
    log_loss(y_test, test_probability, labels=final_model.classes_),
)
print(
    "Test balanced accuracy:",
    balanced_accuracy_score(y_test, test_prediction),
)
~~~

### Cách đọc kết quả

- Nếu validation loss giảm rồi tăng, stage tại vùng thấp nhất là ứng viên hợp lý.
- Nếu validation loss vẫn giảm ở stage cuối 800, ngân sách cây có thể chưa đủ; cần thử thêm stage hoặc learning rate khác.
- Nếu loss gần như phẳng, mô hình có thể đã đạt mức cải thiện nhỏ; cân nhắc cây nhỏ hơn hoặc ít stage hơn để giảm chi phí.
- Chọn stage bằng log loss phù hợp khi chất lượng xác suất quan trọng. Nếu mục tiêu là recall/precision hoặc chi phí nghiệp vụ, cần chọn metric phù hợp trên validation.
- Ví dụ refit trên train + validation với stage đã chọn. Nếu dùng CV để chọn toàn bộ cấu hình, nên đánh giá quy trình lựa chọn bằng test độc lập hoặc nested CV.

## 11. Ví dụ Python: so sánh cấu hình regularization

Đoạn mã sau khảo sát một số cấu hình learning rate, số cây, depth và subsample trên cùng train/validation:

~~~python
import time
import pandas as pd

from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import log_loss, balanced_accuracy_score

configurations = [
    {"learning_rate": 0.1, "n_estimators": 200,
     "max_depth": 1, "subsample": 1.0},
    {"learning_rate": 0.05, "n_estimators": 400,
     "max_depth": 2, "subsample": 1.0},
    {"learning_rate": 0.05, "n_estimators": 600,
     "max_depth": 2, "subsample": 0.8},
    {"learning_rate": 0.03, "n_estimators": 800,
     "max_depth": 3, "subsample": 0.7},
]

rows = []
for config in configurations:
    candidate = GradientBoostingClassifier(
        **config,
        min_samples_leaf=10,
        random_state=42,
    )

    start = time.perf_counter()
    candidate.fit(X_train, y_train)
    fit_seconds = time.perf_counter() - start

    probability = candidate.predict_proba(X_valid)
    prediction = candidate.predict(X_valid)

    rows.append({
        **config,
        "fit_seconds": fit_seconds,
        "validation_log_loss": log_loss(
            y_valid, probability, labels=candidate.classes_
        ),
        "validation_balanced_accuracy": balanced_accuracy_score(
            y_valid, prediction
        ),
        "tree_count": len(candidate.estimators_),
    })

results = pd.DataFrame(rows).sort_values(
    "validation_log_loss"
)
print(results.to_string(index=False))
~~~

Đây là thí nghiệm minh họa, không phải grid tối ưu. Cấu hình có depth khác nhau cũng có số nút khác nhau; để hiểu chi phí đầy đủ, có thể đo thêm kích thước mô hình, latency dự đoán và độ ổn định qua nhiều seed.

## 12. Cross-validation và thiết kế tuning

Các tham số tương tác mạnh nên tuning từng tham số riêng lẻ có thể bỏ lỡ cấu hình tốt. Tuy nhiên, tìm kiếm toàn bộ tổ hợp cũng rất tốn thời gian.

Một quy trình hiệu quả:

1. Tạo baseline với cây nông và learning rate vừa phải.
2. Tìm vùng learning rate và số cây bằng validation curve hoặc staged prediction.
3. Thử một vài depth hợp lý.
4. Thử subsample dưới 1 và so với dùng toàn bộ train.
5. Sau đó tinh chỉnh min_samples_leaf/max_features nếu cần.
6. Chạy cross-validation với search space đã thu hẹp.

### Ví dụ RandomizedSearchCV

~~~python
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold
from scipy.stats import loguniform, randint, uniform

parameter_distributions = {
    "learning_rate": loguniform(0.02, 0.2),
    "n_estimators": randint(100, 801),
    "max_depth": randint(1, 5),
    "min_samples_leaf": randint(5, 31),
    "subsample": uniform(0.6, 0.4),
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = RandomizedSearchCV(
    estimator=GradientBoostingClassifier(random_state=42),
    param_distributions=parameter_distributions,
    n_iter=30,
    scoring="neg_log_loss",
    cv=cv,
    n_jobs=-1,
    random_state=42,
    refit=True,
)

search.fit(X_train, y_train)
print("Best parameters:", search.best_params_)
print("Best CV log loss:", -search.best_score_)
~~~

Nếu dữ liệu có nhiều dòng của cùng người học, phải dùng group-aware split để người đó không xuất hiện ở cả train và validation. Nếu mục tiêu là dự đoán tương lai, dùng time-based split. **StratifiedKFold** trong ví dụ chỉ phù hợp khi các dòng có thể xem là độc lập và phân phối lớp cần được giữ tương đối ổn định.

Pipeline nên chứa toàn bộ bước tiền xử lý học từ dữ liệu, ví dụ imputation hoặc feature selection. Với cây, scaling thường không cần thiết, nhưng imputation và mã hóa biến phân loại vẫn phải fit trong từng fold.

## 13. Số cây trong boosting khác số cây trong bagging

Không nên áp dụng một kết luận giống nhau cho mọi ensemble.

### Boosting

- Cây được thêm tuần tự; cây sau phụ thuộc dự đoán hiện tại.
- **n_estimators** tăng số bước sửa sai và năng lực mô hình.
- Quá nhiều stage có thể làm validation loss tăng, đặc biệt khi learner mạnh hoặc learning rate lớn.
- Learning rate, depth và early stopping thường được chọn cùng nhau.

### Bagging và Random Forest

- Cây thường được huấn luyện độc lập trên bootstrap samples hoặc các mẫu/feature ngẫu nhiên.
- Tăng số cây thường làm trung bình dự đoán ổn định hơn và giảm biến thiên do lấy mẫu hữu hạn của ensemble.
- Sau khi đủ nhiều cây, lợi ích thường bão hòa; chi phí bộ nhớ và dự đoán vẫn tăng.
- Thêm cây trong random forest thường không gây kiểu overfitting theo stage như boosting; cần phân biệt với độ phức tạp của từng cây và cách lấy mẫu.

| Tham số | Gradient Boosting | Random Forest/Bagging |
|---|---|---|
| Số cây | Số bước cập nhật tuần tự | Số mô hình độc lập được trung bình/biểu quyết |
| Learning rate | Thu nhỏ đóng góp mỗi stage | Không phải tham số chuẩn của RandomForest |
| Depth | Kiểm soát năng lực mỗi learner | Kiểm soát độ phức tạp mỗi cây |
| Row sampling | Subsample ở từng stage | Bootstrap/max_samples tùy estimator |
| Thêm cây | Có thể cần early stopping | Thường ổn định dần rồi bão hòa |

Trong scikit-learn, RandomForestClassifier dùng **n_estimators** và thường dùng **bootstrap/max_samples**; nó không có tham số **subsample** như GradientBoostingClassifier.

## 14. Đánh giá regularization bằng nhiều tiêu chí

Một cấu hình không nên được chọn chỉ vì có validation accuracy cao nhất.

| Tiêu chí | Câu hỏi |
|---|---|
| Validation loss/score | Mô hình có khái quát hóa tốt không? |
| Train–validation gap | Có dấu hiệu overfit không? |
| Số cây | Chi phí lưu trữ và suy luận ra sao? |
| Depth/leaves | Mỗi learner phức tạp đến đâu? |
| Subsample | Hiệu năng có ổn định theo seed không? |
| Fit time | Có nằm trong ngân sách huấn luyện không? |
| Predict latency | Có đáp ứng yêu cầu phục vụ không? |
| Hiệu năng theo nhóm | Có nhóm quan trọng bị suy giảm không? |
| Calibration | Nếu dùng xác suất, xác suất có đáng tin cậy không? |

Với phân loại mất cân bằng, có thể dùng macro-F1, balanced accuracy, PR-AUC hoặc log loss. Với hồi quy, dùng MAE/RMSE. Chọn metric theo mục tiêu nghiệp vụ và chi phí sai số.

### Learning curve và validation curve

- **Learning curve:** xem hiệu năng thay đổi theo số mẫu train; hữu ích để biết có cần thêm dữ liệu hay không.
- **Validation curve:** xem hiệu năng thay đổi theo một siêu tham số như depth, learning rate hoặc số cây.
- **Staged validation curve:** xem metric sau mỗi stage của boosting để chọn điểm dừng.

Khi thử nhiều cấu hình, validation dần trở thành một phần của quá trình tối ưu. Vì vậy cần giữ test cuối độc lập hoặc dùng nested CV để ước lượng quy trình lựa chọn.

## 15. Một số lưu ý theo thư viện

| Estimator | Các tham số thường gặp | Ghi chú |
|---|---|---|
| **GradientBoostingClassifier** | learning_rate, n_estimators, max_depth, subsample, min_samples_leaf | Boosting cây cổ điển; có staged predictions và hỗ trợ early stopping trong các phiên bản phù hợp |
| **HistGradientBoostingClassifier** | learning_rate, max_iter, max_leaf_nodes, max_depth, l2_regularization, early_stopping | Histogram-based; max_iter tương ứng số iteration, API khác và không có row subsample như estimator cổ điển |
| **XGBoost** | eta/learning_rate, n_estimators, max_depth, subsample, colsample_bytree, regularization | Có nhiều cơ chế regularization; tên/chi tiết theo phiên bản |
| **LightGBM** | learning_rate, n_estimators, num_leaves, max_depth, feature_fraction, bagging_fraction | Cần phân biệt lấy mẫu dòng và đặc trưng; một số tham số cần phối hợp |
| **CatBoost** | learning_rate, iterations, depth, l2_leaf_reg, random_strength | Có regularization và xử lý categorical riêng |

Không chuyển nguyên bộ tham số từ thư viện này sang thư viện khác. Ví dụ **max_depth** và **num_leaves** có quan hệ nhưng không đồng nhất; **iterations** có thể là tên tương đương số cây ở một số API.

## 16. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Tăng n_estimators mà không xem validation | Có thể tiếp tục học nhiễu sau khi chất lượng đã bão hòa | Dùng staged validation hoặc early stopping |
| Giảm learning_rate nhưng giữ quá ít cây | Mô hình chưa có đủ stage để học | Tăng ngân sách cây và theo dõi loss |
| Dùng cây quá sâu ngay từ đầu | Learner mạnh dễ fit chi tiết nhiễu | Thử depth 1–3 trước, tăng khi validation chứng minh lợi ích |
| Giảm subsample quá thấp | Mất tín hiệu, tăng nhiễu gradient và có thể bỏ nhóm hiếm | Thử nhiều mức và đánh giá theo nhóm |
| Nhầm row subsampling với feature subsampling | Chọn sai tham số hoặc diễn giải sai regularization | Phân biệt subsample và max_features/colsample |
| Cho rằng thêm cây luôn overfit | Không đúng với bagging/Random Forest theo cùng cơ chế | Phân biệt cây tuần tự trong boosting và cây độc lập trong bagging |
| Chọn stage/threshold trên test | Test bị rò rỉ vào lựa chọn mô hình | Dùng validation/CV, khóa mô hình rồi mới test |
| Random split dữ liệu có group/time | Dữ liệu liên quan lọt vào cả hai tập | Group split hoặc time split |
| So sánh cấu hình với ngân sách tuning khác nhau | Kết luận không công bằng | Ghi rõ search budget và dùng cùng split |
| Chỉ báo một metric | Bỏ qua latency, model size hoặc hiệu năng nhóm | Báo chất lượng và chi phí triển khai |

## 17. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Learning rate và số cây

Một mô hình dùng learning rate 0,1 và 200 cây. Nhóm thử giảm learning rate xuống 0,025 nhưng vẫn giữ 200 cây.

1. Mỗi cây đóng góp tương đối thay đổi thế nào?
2. Vì sao mô hình mới có thể underfit?
3. Nên điều chỉnh thí nghiệm tiếp theo ra sao?

### Bài 2 — Độ sâu cây

Hai cấu hình có cùng learning rate và số cây:

- A: max_depth=1.
- B: max_depth=5.

Nêu hai lợi ích tiềm năng và hai rủi ro của cấu hình B.

### Bài 3 — Subsampling

Với 20.000 dòng train, subsample=0.7 nghĩa là gì? Nó khác max_features=0.7 như thế nào?

### Bài 4 — Early stopping

Train loss tiếp tục giảm qua 600 stage, nhưng validation log loss thấp nhất ở stage 240 rồi tăng dần. Bạn nên chọn stage nào và test được dùng ở bước nào?

### Bài 5 — Boosting hay bagging?

Một nhóm cho rằng Random Forest sẽ overfit chỉ vì tăng số cây từ 100 lên 1.000. Hãy giải thích vì sao lập luận này chưa chính xác và nêu chi phí vẫn tăng khi thêm cây.

### Bài 6 — Thiết kế tuning

Dữ liệu có nhiều bản ghi của cùng một người học và được thu thập theo tháng. Bạn muốn dự đoán hành vi tháng tiếp theo. Hãy đề xuất cách chia dữ liệu, metric và quy trình chọn learning rate, n_estimators, depth, subsample.

### Gợi ý tự đối chiếu

1. Mỗi cây đóng góp bằng một phần tư so với trước nếu đầu ra cây giữ nguyên. 200 cây có thể chưa đủ để bù bước cập nhật nhỏ, nên mô hình có thể underfit. Thử tăng số cây theo staged validation, không giả định tỷ lệ bù chính xác.
2. Depth 5 có thể học tương tác phức tạp và giảm bias; nhưng cây mạnh hơn, dễ học nhiễu, tăng variance, thời gian fit và chi phí dự đoán.
3. **subsample=0.7** dùng khoảng 70% dòng ở mỗi stage; **max_features=0.7** giới hạn số đặc trưng được xét khi tìm split theo quy tắc của estimator. Một tham số lấy mẫu quan sát, tham số kia lấy mẫu feature.
4. Stage 240 là ứng viên theo validation log loss. Chọn stage bằng validation; sau khi khóa cấu hình và fit lại theo quy trình đã định, test độc lập chỉ dùng đánh giá cuối.
5. Random Forest trung bình các cây độc lập; thêm cây thường giảm biến thiên do số cây hữu hạn và dần bão hòa, không tạo chuỗi cập nhật residual như boosting. Tuy nhiên, model size, RAM, thời gian fit và latency dự đoán vẫn tăng.
6. Dùng time-based split để train trên các tháng trước và validation/test ở tháng sau; nếu cần đánh giá người học mới, kết hợp group split theo người. Chọn metric phù hợp như PR-AUC/recall hoặc log loss; tuning trong train/validation theo thời gian, khóa cấu hình rồi đánh giá test tương lai.

## 18. Checklist trước khi chốt cấu hình boosting

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Mục tiêu | Metric và chi phí sai số đã được xác định chưa? |
| Baseline | Có mô hình tuyến tính/cây đơn giản và boosting mặc định để so sánh không? |
| Learning rate | Đã thử một vài mức và theo dõi số stage cần thiết chưa? |
| Số cây | Validation có đạt điểm dừng rõ ràng không? |
| Depth | Cây cơ sở có đủ đơn giản để tránh học nhiễu không? |
| Subsample | Đã so sánh dùng toàn bộ mẫu với stochastic boosting chưa? |
| Feature sampling | Có phân biệt row subsampling và feature subsampling không? |
| Leaf constraints | min_samples_leaf/max_leaf_nodes có cần giới hạn thêm không? |
| Early stopping | Validation có đúng cấu trúc group/time của bài toán không? |
| Cross-validation | Split có tránh trùng người dùng và leakage theo thời gian không? |
| Độ ổn định | Kết quả có ổn định qua fold/seed không? |
| Triển khai | Model size, fit time và predict latency có phù hợp không? |
| Test | Test cuối có được giữ độc lập đến khi khóa cấu hình không? |
| Tái lập | Có lưu seed, phiên bản, split và toàn bộ tham số không? |

**Ghi nhớ:** Trong Gradient Boosting, learning rate thu nhỏ đóng góp của từng cây, n_estimators đặt số bước cập nhật, max_depth giới hạn độ phức tạp của learner, còn subsample tạo ngẫu nhiên bằng cách lấy một phần dòng ở mỗi stage. Các tham số cần được chọn cùng nhau qua validation hoặc cross-validation. Hãy phân biệt boosting với bagging khi đánh giá tác động của số cây, dùng early stopping đúng cách và kiểm tra cả chất lượng lẫn chi phí triển khai trước khi chốt mô hình.
