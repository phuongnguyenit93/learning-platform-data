# Validation curve để đánh giá ảnh hưởng siêu tham số

## 1. Vì sao cần validation curve?

Một mô hình học máy có thể đạt điểm rất cao trên dữ liệu huấn luyện nhưng hoạt động kém trên dữ liệu mới. Một nguyên nhân thường gặp là siêu tham số (hyperparameter) được đặt chưa phù hợp: mô hình quá đơn giản nên không học được cấu trúc dữ liệu, hoặc quá linh hoạt nên học cả nhiễu của tập huấn luyện.

**Validation curve** là đồ thị biểu diễn điểm số trên tập huấn luyện và tập xác thực khi thay đổi giá trị của một siêu tham số. Đồ thị giúp quan sát mức độ ảnh hưởng của siêu tham số tới khả năng học và khả năng khái quát hóa của mô hình.

Trong mô-đun **AI_MACHINE_LEARNING**, validation curve là một công cụ thực nghiệm để phân tích sai số và khả năng khái quát hóa. Nó giúp trả lời những câu hỏi như: tăng độ phức tạp mô hình có còn cải thiện kết quả trên dữ liệu chưa thấy không, mức điều chuẩn nào cân bằng tốt giữa học và khái quát hóa, hoặc vùng giá trị nào của siêu tham số đáng được khảo sát sâu hơn.

Sau bài học, bạn có thể:

- Phân biệt tham số được học và siêu tham số do người dùng cấu hình.
- Giải thích cách tạo validation curve bằng cross-validation.
- Đọc khoảng cách giữa đường điểm huấn luyện và đường điểm xác thực.
- Nhận biết dấu hiệu underfitting, overfitting và vùng siêu tham số phù hợp.
- Chọn miền giá trị và thang đo cho siêu tham số.
- Dùng `validation_curve` của scikit-learn với pipeline để tránh rò rỉ dữ liệu.
- Chọn siêu tham số mà không sử dụng tập test để tinh chỉnh.
- Hiểu giới hạn của validation curve và khi nào cần Grid Search, Random Search hoặc nested cross-validation.

## 2. Tham số và siêu tham số

**Tham số (parameter)** là giá trị được thuật toán ước lượng từ dữ liệu huấn luyện. Ví dụ, hệ số và intercept của hồi quy tuyến tính, trọng số của mạng nơ-ron hoặc vector hỗ trợ của SVM là các thành phần được học.

**Siêu tham số (hyperparameter)** là cấu hình được chọn trước hoặc trong quá trình đánh giá mô hình. Ví dụ:

- `C` trong SVM hoặc Logistic Regression, điều khiển mức phạt sai số so với độ lớn hệ số.
- `gamma` trong SVM kernel RBF, điều khiển phạm vi ảnh hưởng của một điểm dữ liệu.
- `n_neighbors` trong K-nearest neighbors, quyết định số láng giềng được dùng để dự đoán.
- `max_depth` trong cây quyết định, giới hạn độ sâu của cây.
- `min_samples_leaf` trong cây quyết định, quy định số mẫu tối thiểu ở một lá.
- `alpha` trong Ridge hoặc Lasso, điều khiển cường độ điều chuẩn.

Siêu tham số ảnh hưởng đến cách thuật toán học, cấu trúc mô hình hoặc mức độ linh hoạt của mô hình. Validation curve khảo sát ảnh hưởng của một siêu tham số bằng cách giữ các điều kiện khác cố định và đo điểm số ở nhiều giá trị khác nhau.

## 3. Validation curve được xây dựng như thế nào?

### 3.1. Ý tưởng

Giả sử cần khảo sát siêu tham số \(h\) trên một tập giá trị:

\[
\mathcal{H}=\{h_1,h_2,\ldots,h_m\}.
\]

Với mỗi giá trị \(h_j\), ta huấn luyện mô hình trên các fold huấn luyện của cross-validation và tính điểm số trên:

1. Chính fold huấn luyện tương ứng, để biết mô hình khớp dữ liệu đã thấy đến mức nào.
2. Fold xác thực được giữ lại, để ước lượng khả năng hoạt động trên dữ liệu chưa dùng để fit mô hình ở lượt đó.

Nếu dùng \(K\)-fold cross-validation, mỗi giá trị siêu tham số tạo ra \(K\) điểm số huấn luyện và \(K\) điểm số xác thực. Ta thường vẽ trung bình theo fold và thể hiện độ phân tán.

Ký hiệu điểm số xác thực ở fold \(k\), tại giá trị siêu tham số \(h_j\), là \(v_{j,k}\). Điểm xác thực trung bình là:

\[
\bar v_j=\frac{1}{K}\sum_{k=1}^{K}v_{j,k}.
\]

Độ lệch chuẩn giữa các fold là:

\[
s_{v,j}=\sqrt{\frac{1}{K-1}
\sum_{k=1}^{K}(v_{j,k}-\bar v_j)^2}.
\]

Ta tính tương tự cho điểm huấn luyện. Validation curve thường có:

- Trục ngang: các giá trị của siêu tham số đang khảo sát.
- Trục dọc: điểm số của mô hình theo một metric đã chọn.
- Đường thứ nhất: điểm trung bình trên fold huấn luyện.
- Đường thứ hai: điểm trung bình trên fold xác thực.
- Dải quanh đường: thường biểu diễn một độ lệch chuẩn giữa các fold.

### 3.2. Vì sao phải dùng cùng các fold?

Khi so sánh nhiều giá trị siêu tham số, nên dùng cùng một bộ chia fold. Khi đó khác biệt giữa các điểm số ít bị chi phối bởi việc một giá trị tình cờ nhận được fold dễ hơn giá trị khác.

Trong scikit-learn, truyền cùng một đối tượng splitter như `StratifiedKFold` vào `validation_curve` giúp giữ cách chia nhất quán. Với dữ liệu phân loại mất cân bằng, stratification giúp tỷ lệ lớp trong các fold gần với tỷ lệ lớp tổng thể.

### 3.3. Điểm số cao hay thấp là tốt?

Điều này phụ thuộc metric. Accuracy, F1, ROC AUC và R² thường được diễn giải theo hướng cao hơn là tốt hơn. Với các lỗi như log loss, MAE hoặc RMSE, giá trị thấp hơn mới tốt hơn.

Scikit-learn quy ước `scoring` theo hướng **điểm càng cao càng tốt**. Vì vậy các metric dạng loss thường có tên như `neg_log_loss` hoặc `neg_root_mean_squared_error`; điểm trả về là số âm của loss. Khi tối đa hóa điểm số âm, thuật toán đang tìm loss nhỏ hơn.

## 4. Đọc hình dạng validation curve

### 4.1. Underfitting: cả hai đường đều thấp

Nếu điểm huấn luyện thấp và điểm xác thực cũng thấp, mô hình có thể chưa đủ linh hoạt để biểu diễn quan hệ trong dữ liệu. Tăng độ phức tạp hoặc giảm điều chuẩn có thể cải thiện cả hai đường, tùy siêu tham số đang khảo sát.

Ví dụ, với KNN, `n_neighbors` quá lớn có thể làm dự đoán bị làm mượt quá mức. Với SVM RBF, `gamma` quá nhỏ có thể tạo biên quyết định quá trơn. Với Ridge, `alpha` quá lớn có thể co hệ số quá mạnh.

### 4.2. Overfitting: điểm huấn luyện cao, điểm xác thực thấp

Nếu đường huấn luyện cao nhưng đường xác thực thấp, mô hình có thể đang khớp quá sát tập huấn luyện và không khái quát tốt. Khoảng cách giữa hai đường thường được gọi là generalization gap.

Tùy thuật toán, có thể giảm độ phức tạp, tăng điều chuẩn, tăng số mẫu huấn luyện hoặc cải thiện dữ liệu. Tuy nhiên, không nên kết luận chỉ từ khoảng cách: cần xem thêm độ biến thiên giữa các fold, kích thước dữ liệu và metric.

### 4.3. Vùng cân bằng tốt

Một vùng đáng quan tâm thường có điểm xác thực cao, ổn định giữa các fold và khoảng cách với điểm huấn luyện không quá lớn. Điểm huấn luyện không nhất thiết phải bằng điểm xác thực; điều quan trọng là mô hình đạt hiệu năng xác thực tốt và không quá nhạy với cách chia dữ liệu.

Nếu nhiều giá trị có điểm xác thực gần nhau, có thể ưu tiên cấu hình đơn giản hơn, ít tốn tài nguyên hơn hoặc ổn định hơn. Chênh lệch nhỏ hơn độ biến thiên giữa các fold thường không đủ để khẳng định một cấu hình vượt trội.

### 4.4. Điểm xác thực giảm khi mô hình phức tạp hơn

Nếu điểm huấn luyện tiếp tục tăng nhưng điểm xác thực đạt đỉnh rồi giảm, đây là dấu hiệu rõ của overfitting khi siêu tham số làm mô hình linh hoạt hơn. Điểm xác thực cực đại thường nằm gần vùng cân bằng giữa bias và variance.

### 4.5. Cả hai đường đều cao và gần nhau

Đây thường là tín hiệu tích cực: mô hình học tốt trên fold huấn luyện và duy trì kết quả tốt trên fold xác thực. Dù vậy, cần kiểm tra metric có phù hợp với mục tiêu thực tế hay không, dữ liệu có đại diện cho môi trường triển khai hay không và quy trình có rò rỉ dữ liệu hay không.

### 4.6. Đường xác thực dao động mạnh

Nếu độ lệch chuẩn lớn hoặc đường xác thực thay đổi thất thường theo giá trị siêu tham số, kết quả có thể nhạy với fold. Nguyên nhân có thể là dữ liệu ít, lớp hiếm, ngoại lệ, nhóm dữ liệu phụ thuộc nhau hoặc metric có phương sai lớn.

Có thể cân nhắc:

- Tăng số fold nếu dữ liệu và ngân sách tính toán cho phép.
- Dùng repeated cross-validation để đánh giá độ ổn định qua nhiều cách chia.
- Chọn splitter phù hợp với nhóm hoặc thời gian.
- Thu thập thêm dữ liệu hoặc đánh giá riêng các nhóm quan trọng.
- Báo cáo cả trung bình và độ phân tán thay vì chỉ nêu điểm tốt nhất.

## 5. Ý nghĩa phụ thuộc vào siêu tham số nào?

Không có quy tắc chung rằng tăng siêu tham số luôn làm mô hình phức tạp hơn. Cần hiểu ý nghĩa của tham số đang khảo sát.

### 5.1. KNN: số láng giềng `n_neighbors`

Với KNN, dự đoán được tổng hợp từ \(k\) điểm gần nhất.

- \(k\) rất nhỏ: mô hình nhạy với từng điểm dữ liệu, biên quyết định có thể gồ ghề, dễ overfit.
- \(k\) lớn: dự đoán được làm mượt hơn, có thể bỏ qua cấu trúc cục bộ và underfit.

Validation curve theo `n_neighbors` thường giúp tìm vùng ở giữa, nơi điểm xác thực tốt mà không quá nhạy với dữ liệu huấn luyện.

### 5.2. SVM RBF: `C` và `gamma`

Trong SVM, `C` điều khiển đánh đổi giữa biên phân tách rộng và mức phạt cho các lỗi trên tập huấn luyện. `C` nhỏ cho phép nhiều vi phạm hơn và thường tạo regularization mạnh hơn; `C` lớn phạt lỗi mạnh hơn và có thể làm mô hình khớp sát hơn.

Với kernel RBF, `gamma` điều khiển mức ảnh hưởng của một điểm. `gamma` nhỏ tạo ảnh hưởng rộng và biên thường trơn hơn; `gamma` lớn tạo ảnh hưởng cục bộ, có thể làm biên phức tạp hơn.

Hai tham số có thể tương tác. Khảo sát riêng `C` khi giữ `gamma` cố định chỉ cho biết ảnh hưởng có điều kiện tại giá trị `gamma` đó. Muốn xem tương tác, cần dùng heatmap hoặc tìm kiếm kết hợp nhiều tham số.

### 5.3. Ridge/Lasso: hệ số điều chuẩn `alpha`

Trong Ridge và Lasso của scikit-learn, `alpha` lớn hơn tương ứng với mức phạt điều chuẩn mạnh hơn. Khi `alpha` quá lớn, hệ số bị co quá nhiều và mô hình có thể underfit. Khi `alpha` quá nhỏ, mô hình ít bị ràng buộc hơn và có thể overfit, tùy dữ liệu.

### 5.4. Cây quyết định: `max_depth`

Độ sâu tối đa nhỏ giới hạn số lần phân chia, thường làm cây đơn giản hơn. Tăng `max_depth` cho phép cây mô tả các tương tác phức tạp hơn, nhưng cây sâu có thể ghi nhớ nhiễu của tập huấn luyện.

### 5.5. Không suy luận chiều phức tạp chỉ từ tên tham số

Mỗi thuật toán định nghĩa siêu tham số khác nhau. Trước khi đọc validation curve, cần kiểm tra:

- Giá trị lớn hơn làm regularization mạnh hơn hay yếu hơn?
- Giá trị lớn hơn làm mô hình linh hoạt hơn hay đơn giản hơn?
- Tham số có tác động trực tiếp hay tương tác với tham số khác?
- Miền giá trị hợp lệ và thang đo tự nhiên là gì?

## 6. Chọn miền giá trị cho siêu tham số

### 6.1. Thang tuyến tính

Thang tuyến tính phù hợp khi các thay đổi tuyệt đối có ý nghĩa tương tự nhau, ví dụ số láng giềng từ 1 đến 30 hoặc độ sâu cây từ 1 đến 20.

### 6.2. Thang logarit

Với tham số thay đổi qua nhiều bậc độ lớn, như `C`, `gamma` hoặc `alpha`, nên khảo sát theo thang logarit. Ví dụ:

\[
\mathcal{H}=\{10^{-4},10^{-3},\ldots,10^2,10^3\}.
\]

Khoảng cách giữa 0,001 và 0,01 có ý nghĩa tương đối tương tự khoảng cách giữa 1 và 10. Thang logarit giúp không tập trung quá nhiều điểm ở vùng giá trị lớn.

### 6.3. Khảo sát thô rồi tinh chỉnh

Một quy trình thực tế là:

1. Chọn miền rộng dựa trên tài liệu thuật toán và hiểu biết dữ liệu.
2. Dùng một số điểm cách đều theo log hoặc tuyến tính để nhận biết vùng tốt.
3. Thu hẹp miền quanh vùng điểm xác thực tốt.
4. Tăng mật độ điểm trong vùng đó.
5. Kiểm tra xem kết quả có ổn định qua fold hoặc seed không.

Không nên khảo sát quá dày ngay từ đầu nếu mỗi lần fit tốn kém. Một validation curve gồm \(m\) giá trị và \(K\) fold cần khoảng \(mK\) lần fit mô hình.

### 6.4. Bao gồm giá trị biên

Nếu điểm xác thực tốt nhất nằm ở biên của miền khảo sát, miền hiện tại có thể chưa đủ rộng. Ví dụ, nếu `C` tốt nhất là giá trị lớn nhất đang thử, hãy cân nhắc mở rộng lên các giá trị lớn hơn trước khi kết luận.

## 7. Quy trình đánh giá bằng validation curve

Một quy trình có thể áp dụng cho bài toán phân loại hoặc hồi quy:

1. **Xác định metric:** chọn metric gắn với mục tiêu sử dụng, như F1 cho lớp quan tâm, ROC AUC cho xếp hạng, MAE cho sai số tuyệt đối hoặc RMSE khi muốn phạt lỗi lớn.
2. **Tách test set:** nếu có đủ dữ liệu, giữ một tập test độc lập trước khi tinh chỉnh siêu tham số.
3. **Chọn splitter:** dùng StratifiedKFold cho phân loại thông thường, KFold cho hồi quy độc lập, GroupKFold khi có nhóm phụ thuộc hoặc TimeSeriesSplit cho dữ liệu thời gian.
4. **Đóng gói tiền xử lý:** đặt bước điền thiếu, chuẩn hóa, chọn đặc trưng và mô hình trong một Pipeline để mỗi fold chỉ fit tiền xử lý trên phần huấn luyện của fold.
5. **Chọn một siêu tham số:** xác định tên tham số, miền giá trị và các tham số còn lại cần cố định.
6. **Tính điểm train và validation:** dùng cùng fold cho tất cả giá trị đang khảo sát.
7. **Vẽ đường và độ phân tán:** hiển thị trung bình và độ lệch chuẩn giữa các fold.
8. **Giải thích hình dạng:** xác định dấu hiệu underfitting, overfitting, vùng tốt và mức độ bất ổn.
9. **Chọn cấu hình:** xem xét điểm xác thực, độ phân tán, độ phức tạp và chi phí triển khai.
10. **Đánh giá cuối:** fit lại trên toàn bộ dữ liệu huấn luyện với cấu hình đã chọn và chỉ đánh giá test set một lần theo quy trình đã định.

## 8. Triển khai với scikit-learn

Ví dụ dưới đây dùng SVM kernel RBF để khảo sát ảnh hưởng của `C`. Giả sử `X` là ma trận đặc trưng và `y` là nhãn phân loại. Tập test được tách riêng; validation curve chỉ dùng phần huấn luyện. Chuẩn hóa được đặt trong Pipeline để tránh rò rỉ thông tin từ fold xác thực.

~~~python
import numpy as np
import matplotlib.pyplot as plt

from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
    validation_curve,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.metrics import accuracy_score


# X, y là dữ liệu phân loại đã được nạp từ nguồn của bạn.
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("svc", SVC(kernel="rbf", gamma="scale")),
])

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

C_values = np.logspace(-3, 3, 13)

train_scores, validation_scores = validation_curve(
    estimator=pipeline,
    X=X_train,
    y=y_train,
    param_name="svc__C",
    param_range=C_values,
    cv=cv,
    scoring="accuracy",
    n_jobs=-1,
)

train_mean = train_scores.mean(axis=1)
train_std = train_scores.std(axis=1)
validation_mean = validation_scores.mean(axis=1)
validation_std = validation_scores.std(axis=1)

plt.figure(figsize=(9, 5))
plt.semilogx(C_values, train_mean, marker="o", label="Train")
plt.semilogx(C_values, validation_mean, marker="o", label="Validation")
plt.fill_between(
    C_values,
    train_mean - train_std,
    train_mean + train_std,
    alpha=0.15,
)
plt.fill_between(
    C_values,
    validation_mean - validation_std,
    validation_mean + validation_std,
    alpha=0.15,
)
plt.xlabel("C")
plt.ylabel("Accuracy")
plt.title("Validation curve của SVM RBF theo C")
plt.legend()
plt.tight_layout()
plt.show()

best_index = int(np.argmax(validation_mean))
best_C = float(C_values[best_index])
print("C được chọn:", best_C)
print("Validation accuracy trung bình:", validation_mean[best_index])
print("Validation accuracy độ lệch chuẩn:", validation_std[best_index])

# Fit lại pipeline trên toàn bộ tập train với C đã chọn.
final_model = pipeline.set_params(svc__C=best_C)
final_model.fit(X_train, y_train)

# Chỉ đánh giá trên test sau khi đã chốt cấu hình.
test_predictions = final_model.predict(X_test)
print("Test accuracy:", accuracy_score(y_test, test_predictions))
~~~

### 8.1. Hiểu kết quả trả về

- `train_scores` có kích thước `(số_giá_trị_siêu_tham_số, số_fold)`.
- `validation_scores` có cùng kích thước và chứa điểm trên fold được giữ lại.
- `train_mean` và `validation_mean` là trung bình theo fold tại từng giá trị `C`.
- `train_std` và `validation_std` mô tả độ phân tán giữa các fold.
- `best_index` lấy vị trí có điểm validation trung bình cao nhất vì ví dụ dùng accuracy.
- `best_C` là giá trị `C` tương ứng với vị trí đó.

`validation_curve` trả về cả điểm train và điểm validation; không cần yêu cầu thêm một cờ `return_train_score`. Nếu dùng metric dạng loss của scikit-learn, hãy chọn scorer dạng âm và vẫn lấy điểm lớn nhất.

### 8.2. Thay đổi metric

Với dữ liệu mất cân bằng, accuracy có thể che giấu việc mô hình bỏ sót lớp hiếm. Có thể thay:

~~~python
scoring="f1"
~~~

hoặc `balanced_accuracy`, `roc_auc`, `average_precision` tùy mục tiêu và cách diễn giải. Với phân loại nhiều lớp, cần chọn scorer tương ứng như `f1_macro` nếu muốn mỗi lớp có trọng số ngang nhau.

Với hồi quy, có thể dùng `neg_mean_absolute_error` hoặc `neg_root_mean_squared_error`. Do scorer mang dấu âm, giá trị gần 0 hơn thường biểu thị lỗi nhỏ hơn.

## 9. Khảo sát một siêu tham số khác

### 9.1. Validation curve theo gamma của SVM RBF

Giữ `C` cố định và thay `gamma`:

~~~python
gamma_values = np.logspace(-4, 1, 12)

train_scores, validation_scores = validation_curve(
    estimator=pipeline,
    X=X_train,
    y=y_train,
    param_name="svc__gamma",
    param_range=gamma_values,
    cv=cv,
    scoring="accuracy",
    n_jobs=-1,
)
~~~

Khi diễn giải, nhớ rằng `gamma` lớn tạo ảnh hưởng cục bộ hơn. Nếu điểm train tăng nhưng điểm validation giảm ở vùng gamma lớn, có thể mô hình đang trở nên quá linh hoạt.

### 9.2. Khảo sát số láng giềng của KNN

Với KNN, miền giá trị phải là số nguyên dương và không nên vượt quá số mẫu trong fold huấn luyện:

~~~python
from sklearn.neighbors import KNeighborsClassifier

knn_pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("knn", KNeighborsClassifier()),
])

k_values = np.arange(1, 31, 2)

knn_train_scores, knn_validation_scores = validation_curve(
    estimator=knn_pipeline,
    X=X_train,
    y=y_train,
    param_name="knn__n_neighbors",
    param_range=k_values,
    cv=cv,
    scoring="accuracy",
    n_jobs=-1,
)
~~~

Với KNN, chuẩn hóa thường quan trọng vì khoảng cách bị chi phối bởi thang đo đặc trưng. Pipeline bảo đảm scaler được fit riêng trên fold huấn luyện.

## 10. Validation curve và các công cụ đánh giá khác

### 10.1. Validation curve và learning curve

Hai đồ thị có mục tiêu khác nhau:

| Công cụ | Trục ngang | Câu hỏi chính |
| --- | --- | --- |
| Validation curve | Giá trị của một siêu tham số | Chọn siêu tham số nào để đạt điểm xác thực tốt? |
| Learning curve | Số lượng mẫu huấn luyện | Thêm dữ liệu có giúp cải thiện khả năng khái quát hóa không? |

Validation curve khảo sát độ nhạy của mô hình với cấu hình. Learning curve khảo sát độ nhạy với lượng dữ liệu. Hai công cụ bổ sung cho nhau khi phân tích bias và variance.

### 10.2. Validation curve và Grid Search

Validation curve thường thay đổi một siêu tham số trong khi giữ các tham số khác cố định. Nó phù hợp để hiểu hình dạng mối quan hệ và chọn miền giá trị.

Grid Search đánh giá mọi tổ hợp trong lưới siêu tham số được chỉ định. Nó có thể phát hiện tương tác giữa các tham số nhưng chi phí tăng nhanh theo số tổ hợp.

Ví dụ, SVM RBF có tương tác giữa `C` và `gamma`. Khảo sát `C` ở một `gamma` cố định không cho biết chắc cấu hình tốt nhất khi cả hai thay đổi. Có thể dùng validation curve để hiểu từng tham số, sau đó dùng `GridSearchCV` hoặc `RandomizedSearchCV` trên vùng hứa hẹn.

### 10.3. Validation curve và validation set đơn lẻ

Một validation set cố định có thể dùng để so sánh cấu hình, nhưng kết quả phụ thuộc cách chia duy nhất. Cross-validation trung bình qua nhiều fold thường cho ước lượng ổn định hơn khi dữ liệu không quá lớn.

Cross-validation cũng không tự động giải quyết mọi vấn đề. Nếu các mẫu phụ thuộc theo người dùng, bệnh nhân, thiết bị hoặc thời gian, phải dùng splitter phản ánh cấu trúc phụ thuộc đó.

## 11. Chọn splitter đúng với dữ liệu

Việc chia fold sai có thể tạo validation curve rất đẹp nhưng không phản ánh khả năng khái quát hóa thật.

| Cấu trúc dữ liệu | Splitter nên cân nhắc | Lý do |
| --- | --- | --- |
| Phân loại độc lập, tỷ lệ lớp cần giữ | `StratifiedKFold` | Giữ tỷ lệ lớp tương đối ổn định giữa các fold |
| Hồi quy với mẫu độc lập | `KFold` | Chia mẫu thành các fold mà không cần stratify nhãn liên tục |
| Nhiều hàng thuộc cùng một người dùng/nhóm | `GroupKFold` hoặc `StratifiedGroupKFold` nếu phù hợp | Tránh cùng nhóm xuất hiện ở train và validation |
| Chuỗi thời gian | `TimeSeriesSplit` | Không dùng tương lai để dự đoán quá khứ |
| Cần đo độ nhạy với cách chia | Repeated K-fold hoặc repeated stratified CV | Đánh giá qua nhiều lần chia độc lập |

Ví dụ, dữ liệu giao dịch có nhiều giao dịch của cùng một khách hàng. Nếu chia ngẫu nhiên theo hàng, các giao dịch của cùng khách hàng có thể xuất hiện ở cả train và validation. Điểm validation khi đó có thể lạc quan vì mô hình đã thấy thông tin liên quan đến khách hàng trong fold huấn luyện. Dùng group split theo khách hàng sẽ phản ánh tốt hơn tình huống dự đoán cho khách hàng mới.

Với dữ liệu thời gian, không được xáo trộn ngẫu nhiên nếu mục tiêu là dự báo tương lai. Dùng `TimeSeriesSplit` hoặc một chiến lược chia theo thời điểm phù hợp với quy trình triển khai.

## 12. Tránh data leakage khi tạo validation curve

Rò rỉ dữ liệu xảy ra khi thông tin từ phần validation hoặc test ảnh hưởng đến quá trình fit mô hình hoặc tiền xử lý. Khi đó điểm xác thực bị lạc quan.

Các tình huống thường gặp:

- Chuẩn hóa toàn bộ dữ liệu trước khi chia fold.
- Điền giá trị thiếu bằng thống kê tính từ cả train và validation.
- Chọn đặc trưng bằng toàn bộ dữ liệu rồi mới cross-validation.
- Dùng oversampling trước khi chia fold, khiến bản sao hoặc mẫu tổng hợp liên quan xuất hiện ở cả hai phía.
- Tính target encoding hoặc thống kê theo nhóm trên toàn bộ dữ liệu.
- Dùng test set để chọn miền siêu tham số hoặc quyết định cấu hình.

Giải pháp là đặt các bước học từ dữ liệu bên trong `Pipeline` hoặc `imblearn.pipeline.Pipeline` khi có bước resampling. Mỗi fold sẽ fit các bước tiền xử lý trên phần train của fold và chỉ transform phần validation.

Tách test set trước khi tinh chỉnh. Test set chỉ được dùng để đánh giá cuối cùng sau khi cấu hình đã được chọn. Nếu không có test set độc lập và phải ước lượng cả quá trình lựa chọn siêu tham số, hãy cân nhắc nested cross-validation.

## 13. Chọn siêu tham số khi điểm số gần nhau

Giả sử hai cấu hình có điểm validation trung bình gần nhau. Không nên tự động chọn cấu hình có điểm lớn hơn vài phần nghìn nếu chênh lệch nhỏ so với độ biến thiên giữa các fold.

Có thể cân nhắc theo thứ tự:

1. **Điểm validation:** cấu hình có đạt ngưỡng hiệu năng cần thiết không?
2. **Độ ổn định:** độ lệch chuẩn giữa fold có nhỏ không?
3. **Độ phức tạp:** cấu hình nào đơn giản hơn hoặc ít nhạy với nhiễu hơn?
4. **Chi phí:** thời gian huấn luyện, độ trễ suy luận và bộ nhớ có phù hợp không?
5. **Rủi ro theo nhóm:** hiệu năng có ổn định trên các phân nhóm quan trọng không?

Một quy tắc thực dụng là ưu tiên cấu hình đơn giản hơn nếu điểm xác thực của nó nằm trong một mức sai khác nhỏ đã định trước so với điểm tốt nhất. Đây là một quyết định kỹ thuật cần được nêu rõ, không phải định luật thống kê phổ quát.

Độ lệch chuẩn giữa fold không phải khoảng tin cậy chính xác của điểm tổng quát hóa vì các fold có tập huấn luyện chồng lấp. Hãy dùng nó như chỉ báo độ biến thiên, tránh tuyên bố khác biệt có ý nghĩa thống kê chỉ dựa trên hai dải độ lệch chuẩn.

## 14. Nhiều siêu tham số và nested cross-validation

### 14.1. Khảo sát từng tham số có điều kiện

Nếu mô hình có nhiều siêu tham số, validation curve thường khảo sát từng tham số trong khi cố định các tham số còn lại. Kết quả phụ thuộc vào các giá trị cố định đó. Một vùng `C` tốt khi `gamma=0.01` có thể không còn tốt khi `gamma=1`.

Vì thế, validation curve là công cụ phân tích và thu hẹp miền tìm kiếm, không phải lúc nào cũng đủ để tìm tổ hợp tối ưu toàn cục.

### 14.2. Nested cross-validation

Nếu dùng cùng một kết quả cross-validation vừa để chọn siêu tham số vừa để báo cáo hiệu năng cuối, ước lượng có thể lạc quan vì ta đã chọn cấu hình có kết quả tốt nhất trên chính dữ liệu đánh giá đó.

Nested cross-validation dùng hai vòng:

- **Vòng trong (inner CV):** chọn siêu tham số bằng validation curve, Grid Search hoặc phương pháp tìm kiếm khác.
- **Vòng ngoài (outer CV):** đánh giá quy trình lựa chọn trên fold chưa tham gia chọn siêu tham số.

Ở mỗi vòng ngoài, quá trình chọn siêu tham số được chạy lại chỉ trên phần train của vòng ngoài. Điểm trên fold ngoài được dùng để ước lượng hiệu năng của toàn bộ quy trình chọn mô hình.

Nested CV tốn nhiều phép fit hơn nhưng hữu ích khi dữ liệu hạn chế và cần ước lượng ít thiên lệch hơn cho quy trình lựa chọn. Nếu đã có test set độc lập đủ đại diện, có thể chọn cấu hình bằng cross-validation trên train rồi đánh giá test sau cùng.

## 15. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ nhìn điểm train | Dễ chọn mô hình overfit | Đọc đồng thời đường train và validation |
| Chọn cấu hình chỉ từ một lần chia | Kết quả phụ thuộc cách chia dữ liệu | Dùng cross-validation phù hợp |
| Dùng test set để thử nhiều giá trị | Test bị biến thành validation, gây lạc quan | Giữ test riêng cho đánh giá cuối |
| Chuẩn hóa trước cross-validation | Thống kê từ validation lọt vào bước fit | Đặt scaler trong Pipeline |
| Khảo sát miền quá hẹp | Điểm tốt nhất có thể nằm ngoài miền | Kiểm tra điểm biên và mở rộng miền khi cần |
| Dùng thang tuyến tính cho tham số nhiều bậc độ lớn | Bỏ sót vùng giá trị quan trọng | Dùng logspace khi phù hợp |
| Nhầm chiều của siêu tham số | Diễn giải sai độ phức tạp mô hình | Kiểm tra tài liệu và định nghĩa tham số |
| Bỏ qua tương tác giữa các tham số | Kết luận có điều kiện bị hiểu thành tối ưu toàn cục | Dùng heatmap hoặc tìm kiếm kết hợp |
| Chọn điểm có trung bình cao hơn rất ít | Có thể chọn cấu hình kém ổn định | Xem độ phân tán, độ phức tạp và chi phí |
| Dùng KFold ngẫu nhiên cho dữ liệu thời gian | Rò rỉ thông tin tương lai | Dùng chia theo thời gian |
| Để cùng nhóm xuất hiện ở train và validation | Điểm validation lạc quan | Dùng group-aware split |
| Tinh chỉnh quá nhiều lần trên cùng validation | Có thể overfit vào quy trình đánh giá | Dùng test độc lập hoặc nested CV |

## 16. Bài tập tự luyện

### Bài 1 — Đọc validation curve

Một mô hình có điểm số như sau (metric càng cao càng tốt):

| Giá trị siêu tham số | Train mean | Validation mean |
| ---: | ---: | ---: |
| 1 | 0,72 | 0,70 |
| 3 | 0,82 | 0,79 |
| 5 | 0,91 | 0,84 |
| 7 | 0,97 | 0,80 |
| 9 | 0,99 | 0,74 |

1. Giá trị nào có validation mean cao nhất?
2. Từ giá trị nào trở đi có dấu hiệu overfitting?
3. Vì sao không nên chọn giá trị 9 dù train mean cao nhất?
4. Nếu validation std tại giá trị 5 là 0,02 và tại giá trị 3 là 0,005, bạn cần cân nhắc gì?

### Bài 2 — Chọn thang giá trị

Bạn khảo sát `C` của SVM trong miền từ 0,0001 đến 10.000.

1. Nên dùng `np.linspace` hay `np.logspace`? Vì sao?
2. Tạo một mảng gồm 9 giá trị theo logarit từ \(10^{-4}\) đến \(10^4\).
3. Nếu điểm validation tốt nhất nằm ở \(10^4\), bước tiếp theo nên là gì?

### Bài 3 — Phân tích KNN

Một validation curve của KNN cho thấy `n_neighbors=1` có train accuracy gần 1, validation accuracy thấp. Khi tăng `n_neighbors`, train accuracy giảm dần, validation accuracy tăng rồi giảm.

1. Giải thích hiện tượng ở `n_neighbors=1`.
2. Vì sao validation accuracy có thể giảm khi số láng giềng quá lớn?
3. Nên chọn vùng nào và cần xem thêm chỉ số gì trước khi chốt?

### Bài 4 — Phát hiện rò rỉ dữ liệu

Một nhóm chuẩn hóa toàn bộ ma trận `X` bằng `StandardScaler.fit_transform(X)` trước khi gọi `validation_curve`.

1. Vì sao đây là rò rỉ dữ liệu?
2. Hãy mô tả cách sửa bằng Pipeline.
3. Nếu có bước chọn đặc trưng, bước đó nên được đặt ở đâu?

### Bài 5 — Chọn splitter

Bạn có dữ liệu gồm nhiều bản ghi của cùng một khách hàng và muốn dự đoán hành vi của khách hàng chưa từng xuất hiện trong tập huấn luyện.

1. Vì sao StratifiedKFold thông thường có thể đánh giá quá lạc quan?
2. Nên dùng nhóm khách hàng làm biến nhóm trong splitter nào?
3. Nếu dữ liệu còn có thứ tự thời gian và mục tiêu là dự đoán tương lai, cần điều chỉnh cách chia như thế nào?

### Bài 6 — Validation curve và nested CV

Bạn thử 50 cấu hình trên cùng một tập cross-validation và báo cáo điểm cao nhất như hiệu năng cuối cùng.

1. Vì sao ước lượng này có thể lạc quan?
2. Test set độc lập được dùng ở giai đoạn nào?
3. Nested cross-validation giải quyết vấn đề bằng hai vòng như thế nào?

### Đáp án tự đối chiếu

**Bài 1:** Giá trị 5 có validation mean cao nhất (0,84). Từ 7 trở đi, train tiếp tục tăng nhưng validation giảm, là dấu hiệu overfitting. Giá trị 9 chỉ tối ưu điểm train và có validation thấp hơn. Giá trị 5 có điểm trung bình cao hơn nhưng độ biến thiên lớn hơn; cần xem mức độ chấp nhận rủi ro, các fold riêng lẻ và độ ổn định. Không nên kết luận chỉ bằng một con số trung bình.

**Bài 2:** Dùng `np.logspace` vì miền trải qua nhiều bậc độ lớn. Có thể tạo `np.logspace(-4, 4, 9)`. Nếu điểm tốt nhất ở biên trên, mở rộng miền về phía giá trị lớn hơn và kiểm tra lại thay vì mặc định đó là tối ưu.

**Bài 3:** Với một láng giềng, KNN rất nhạy với từng điểm nên có thể ghi nhớ nhiễu. Khi số láng giềng quá lớn, vùng lân cận bị làm mượt quá mức và mô hình có thể underfit. Chọn vùng validation score cao và tương đối ổn định; kiểm tra độ lệch chuẩn giữa fold, metric phù hợp, chi phí suy luận và hiệu năng trên test độc lập.

**Bài 4:** Scaler đã dùng trung bình và độ lệch chuẩn của cả các mẫu sẽ nằm trong fold validation. Đưa `StandardScaler` và estimator vào cùng Pipeline rồi truyền Pipeline cho `validation_curve`. Bộ chọn đặc trưng cũng phải nằm trong Pipeline để được fit riêng trên fold huấn luyện.

**Bài 5:** Các bản ghi cùng khách hàng có thể xuất hiện ở cả train và validation, làm lộ thông tin đặc thù khách hàng. Dùng `GroupKFold` hoặc splitter có hỗ trợ nhóm phù hợp. Nếu cần dự đoán tương lai, phải chia theo thời gian và bảo đảm mọi mẫu validation xảy ra sau dữ liệu huấn luyện; nếu đồng thời cần giữ nhóm, phải thiết kế splitter đáp ứng cả hai ràng buộc.

**Bài 6:** Khi thử nhiều cấu hình, việc chọn cấu hình có điểm cao nhất trên cùng các fold làm kết quả bị ảnh hưởng bởi may rủi của quá trình tìm kiếm. Test độc lập chỉ được đánh giá sau khi chốt cấu hình. Nested CV dùng inner CV để chọn cấu hình và outer CV để đánh giá toàn bộ quy trình chọn trên các fold chưa tham gia lựa chọn.

## 17. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Hyperparameter | Cấu hình điều khiển cách mô hình học |
| Validation curve | Điểm train và validation theo giá trị của một siêu tham số |
| Train score | Điểm trên fold đã dùng để fit mô hình |
| Validation score | Điểm trên fold được giữ lại để đánh giá |
| Generalization gap | Chênh lệch giữa điểm train và validation |
| Underfitting | Mô hình chưa đủ khả năng học cấu trúc dữ liệu; cả train và validation thường thấp |
| Overfitting | Điểm train cao nhưng validation thấp hoặc giảm khi mô hình phức tạp hơn |
| Cross-validation | Đánh giá qua nhiều fold thay vì một lần chia |
| Pipeline | Đảm bảo tiền xử lý được fit riêng trong từng fold |
| Data leakage | Thông tin từ validation/test ảnh hưởng đến quá trình fit hoặc lựa chọn |
| Nested CV | Vòng trong chọn siêu tham số, vòng ngoài đánh giá quy trình chọn |
| Learning curve | Điểm số theo lượng dữ liệu huấn luyện |

**Kết luận:** Validation curve giúp quan sát ảnh hưởng của một siêu tham số bằng cách so sánh điểm huấn luyện và điểm xác thực qua nhiều giá trị. Đường train cho biết mô hình khớp dữ liệu đã thấy ra sao; đường validation giúp đánh giá khả năng khái quát hóa. Cần chọn miền giá trị phù hợp, dùng splitter phản ánh cấu trúc dữ liệu, đặt tiền xử lý trong Pipeline và giữ test set độc lập. Khi nhiều siêu tham số tương tác hoặc quá trình tìm kiếm lớn, hãy kết hợp validation curve với tìm kiếm đa tham số và nested cross-validation để đánh giá đáng tin cậy hơn.
