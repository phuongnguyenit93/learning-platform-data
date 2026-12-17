# Xử lý class weight và dữ liệu có tỷ lệ lớp lệch

## Mục tiêu bài học

Trong module **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Với bài toán phân loại, một khó khăn thường gặp là **mất cân bằng lớp (class imbalance)**: số mẫu của một lớp lớn hơn nhiều so với lớp còn lại.

Ví dụ, hệ thống phát hiện giao dịch gian lận có thể có 9.900 giao dịch bình thường và chỉ 100 giao dịch gian lận. Một mô hình luôn dự đoán “bình thường” đạt accuracy 99%, nhưng bỏ sót toàn bộ gian lận. Vì vậy, cần điều chỉnh cách mô hình học và cách đánh giá để lớp ít gặp vẫn được quan tâm đúng mức.

Bài học này tập trung vào **trọng số lớp (class weight)**, một cách huấn luyện có tính đến chi phí sai lầm và tần suất lớp. Sau bài học, bạn có thể:

1. Nhận biết vì sao accuracy dễ gây hiểu nhầm khi tỷ lệ lớp lệch.
2. Tính và giải thích trọng số lớp cân bằng.
3. Dùng `class_weight` và `sample_weight` trong các mô hình phân loại hỗ trợ.
4. Chọn metric, ngưỡng quyết định và chiến lược validation phù hợp mục tiêu nghiệp vụ.
5. So sánh mô hình có và không có trọng số lớp mà không rò rỉ dữ liệu.

## 1. Hiểu đúng bài toán mất cân bằng lớp

### 1.1. Tỷ lệ lớp và lớp thiểu số

Giả sử nhãn nhị phân có:

- Lớp 0: giao dịch bình thường.
- Lớp 1: giao dịch gian lận.

Nếu có 9.900 mẫu lớp 0 và 100 mẫu lớp 1:

\[
\text{tỷ lệ lớp 1}=\frac{100}{10.000}=1\%.
\]

Lớp có ít mẫu hơn thường gọi là **lớp thiểu số (minority class)**; lớp có nhiều mẫu hơn là **lớp đa số (majority class)**. Tên gọi này chỉ mô tả số lượng, không nói lớp nào quan trọng hơn về nghiệp vụ. Trong phát hiện gian lận, lớp thiểu số có thể là lớp cần phát hiện nhất.

Tỷ lệ lệch tự nó chưa chứng minh mô hình sẽ kém. Nếu hai lớp phân tách rõ, mô hình vẫn có thể học tốt. Ngược lại, nếu nhãn nhiễu, hai lớp chồng lấn hoặc dữ liệu đại diện kém, tăng trọng số không tự tạo ra thông tin mới.

### 1.2. Vì sao accuracy có thể đánh lừa?

Với 10.000 giao dịch, trong đó 100 giao dịch gian lận, mô hình dự đoán tất cả là bình thường có:

- Accuracy: \(9.900/10.000=99\%\).
- Recall của lớp gian lận: \(0/100=0\%\).
- Số giao dịch gian lận phát hiện được: 0.

Mô hình có accuracy cao nhưng không thực hiện được mục tiêu phát hiện gian lận. Đây là lý do phải nhìn vào ma trận nhầm lẫn và metric theo từng lớp.

### 1.3. Ma trận nhầm lẫn

Với lớp 1 là lớp cần phát hiện:

| | Dự đoán lớp 1 | Dự đoán lớp 0 |
|---|---:|---:|
| **Thực tế lớp 1** | True Positive (TP) | False Negative (FN) |
| **Thực tế lớp 0** | False Positive (FP) | True Negative (TN) |

- **TP:** phát hiện đúng một mẫu thuộc lớp 1.
- **FN:** bỏ sót một mẫu lớp 1.
- **FP:** báo nhầm một mẫu lớp 0 thành lớp 1.
- **TN:** nhận diện đúng một mẫu lớp 0.

Hai kiểu sai lầm FP và FN thường có chi phí khác nhau. Trong sàng lọc bệnh, bỏ sót ca bệnh có thể nghiêm trọng; trong kiểm duyệt giao dịch, báo nhầm có thể khiến khách hàng hợp lệ bị từ chối hoặc phải xác minh thêm. Mục tiêu nghiệp vụ quyết định ta ưu tiên loại sai lầm nào.

## 2. Các metric phù hợp khi tỷ lệ lớp lệch

### 2.1. Precision, recall và F1

Với lớp dương tính là lớp 1:

\[
\text{Precision}=\frac{TP}{TP+FP},
\qquad
\text{Recall}=\frac{TP}{TP+FN}.
\]

- **Precision (độ chính xác dương tính):** trong số mẫu được báo là lớp 1, có bao nhiêu mẫu thực sự thuộc lớp 1?
- **Recall (độ bao phủ):** trong số mẫu thực sự thuộc lớp 1, mô hình tìm được bao nhiêu?

F1 là trung bình điều hòa của precision và recall:

\[
F_1=2\cdot\frac{\text{Precision}\cdot\text{Recall}}
{\text{Precision}+\text{Recall}}.
\]

F1 thấp nếu một trong hai thành phần thấp. Khi chi phí FP và FN khác nhau, có thể xem thêm \(F_\beta\): \(\beta>1\) ưu tiên recall, còn \(\beta<1\) ưu tiên precision.

### 2.2. Balanced accuracy và macro F1

**Balanced accuracy** là trung bình recall của từng lớp. Với phân loại nhị phân:

\[
\text{Balanced Accuracy}
=\frac{\text{Recall}_{0}+\text{Recall}_{1}}{2}.
\]

Metric này không để lớp đa số lấn át hoàn toàn lớp thiểu số. **Macro F1** tính F1 riêng cho từng lớp rồi lấy trung bình không trọng số; mỗi lớp có tầm quan trọng ngang nhau trong phép tổng hợp. Ngược lại, weighted F1 lấy trung bình có trọng số theo số mẫu từng lớp và có thể vẫn bị lớp đa số chi phối.

### 2.3. Precision–Recall và ROC

- **Precision–Recall curve** mô tả sự đánh đổi precision–recall khi thay đổi ngưỡng. Average Precision (AP) tóm tắt đường cong này và thường hữu ích khi lớp dương hiếm.
- **ROC curve / ROC-AUC** đánh giá khả năng xếp hạng dương tính cao hơn âm tính trên nhiều ngưỡng. ROC-AUC vẫn có thể trông tốt khi lớp dương rất hiếm, trong khi precision ở vùng vận hành thực tế thấp.
- **Accuracy** chỉ nên là một phần của báo cáo, không phải metric duy nhất.

AP phụ thuộc tỷ lệ lớp dương trong tập đánh giá; baseline AP của bộ phân loại ngẫu nhiên xấp xỉ tỷ lệ dương. Vì vậy, khi so sánh giữa các tập có prevalence khác nhau, cần ghi rõ tỷ lệ lớp và bối cảnh đánh giá.

Không có metric nào tự động phù hợp mọi bài toán. Hãy chọn metric chính từ chi phí FP/FN, năng lực xử lý cảnh báo và yêu cầu nghiệp vụ; sau đó báo cáo thêm các metric bổ trợ để thấy các đánh đổi.

## 3. Class weight thay đổi quá trình học như thế nào?

### 3.1. Ý tưởng trọng số lớp

Trong huấn luyện thông thường, mỗi mẫu thường đóng góp tương đương vào hàm mất mát. Khi lớp đa số có nhiều mẫu hơn, tổng đóng góp của lớp đó có thể lớn hơn. **Class weight** gán một trọng số cho mỗi lớp để sai số ở lớp được ưu tiên có ảnh hưởng lớn hơn tới quá trình tối ưu.

Với mẫu thứ \(i\), nhãn \(y_i\), trọng số lớp \(w_{y_i}\) và loss \(\ell_i\), có thể biểu diễn mục tiêu tổng quát:

\[
J(\theta)=\sum_{i=1}^{N}w_{y_i}\ell(y_i,f_\theta(x_i))
+\lambda\Omega(\theta).
\]

Trong đó \(\Omega(\theta)\) là thành phần regularization nếu mô hình có dùng. Cách chuẩn hóa loss và regularization cụ thể phụ thuộc estimator; công thức trên mô tả ý tưởng rằng lỗi của mẫu thuộc lớp có trọng số lớn sẽ bị phạt nặng hơn.

Class weight không nhân bản dữ liệu và không thay đổi nhãn. Nó thay đổi mức ảnh hưởng của từng mẫu trong lúc fit.

### 3.2. Trọng số cân bằng theo tần suất

Một lựa chọn phổ biến là công thức balanced:

\[
w_c=\frac{N}{K\,N_c},
\]

trong đó:

- \(N\): tổng số mẫu huấn luyện.
- \(K\): số lớp.
- \(N_c\): số mẫu của lớp \(c\).
- \(w_c\): trọng số gán cho lớp \(c\).

Vì \(N_cw_c=N/K\), tổng trọng số của mỗi lớp bằng nhau. Với bài toán nhị phân có 9.900 mẫu lớp 0 và 100 mẫu lớp 1:

\[
w_0=\frac{10.000}{2\times9.900}\approx0{,}505,
\qquad
w_1=\frac{10.000}{2\times100}=50.
\]

Một mẫu lớp 1 có trọng số lớn hơn nhiều một mẫu lớp 0, giúp lớp thiểu số có tổng ảnh hưởng tương đương trong loss. Đây là điểm khởi đầu hữu ích, không phải đáp án tối ưu cho mọi bài toán.

### 3.3. Trọng số theo chi phí nghiệp vụ

Nếu bỏ sót lớp dương đắt hơn báo nhầm, có thể chọn trọng số phản ánh chi phí sai lầm. Chẳng hạn, nếu một FN có chi phí 10 đơn vị và một FP có chi phí 1 đơn vị, ta có lý do để quan tâm mạnh hơn tới FN.

Tuy nhiên, **trọng số theo tần suất và trọng số theo chi phí là hai lựa chọn khác nhau**:

- Balanced weight dựa trên số lượng lớp, nhằm cân bằng đóng góp theo lớp.
- Cost-sensitive weight dựa trên chi phí sai lầm hoặc mức ưu tiên nghiệp vụ.

Không nên tự động gán trọng số bằng nghịch đảo tỷ lệ lớp rồi cho rằng đã mô hình hóa chính xác chi phí. Cần thử nghiệm, đánh giá trên validation đại diện và trao đổi với người sở hữu quyết định nghiệp vụ.

## 4. Dùng class_weight và sample_weight

### 4.1. Class weight trong scikit-learn

Nhiều estimator phân loại của scikit-learn có tham số `class_weight`. Với những estimator hỗ trợ giá trị `"balanced"`, thư viện tự tính trọng số từ nhãn truyền vào lúc gọi `fit`.

Ví dụ:

```python
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier

logistic = LogisticRegression(class_weight="balanced", max_iter=1000)
svm = SVC(class_weight="balanced", probability=True)
tree = DecisionTreeClassifier(class_weight="balanced", random_state=42)
forest = RandomForestClassifier(
    class_weight="balanced",
    n_estimators=300,
    random_state=42,
)
```

Đoạn mã minh họa cách khai báo estimator; chưa fit mô hình. Hãy kiểm tra tài liệu của estimator và phiên bản scikit-learn đang dùng vì không phải mọi mô hình đều hỗ trợ cùng một tham số hoặc cùng cách diễn giải.

Có thể truyền dictionary để tự đặt trọng số:

```python
class_weight = {
    0: 1.0,
    1: 8.0,
}
model = LogisticRegression(
    class_weight=class_weight,
    max_iter=1000,
)
```

Trong ví dụ này, lỗi của một mẫu lớp 1 có ảnh hưởng gấp 8 lần mẫu lớp 0 trước các chi tiết chuẩn hóa loss của estimator. Các con số chỉ minh họa; phải chọn dựa trên validation và chi phí nghiệp vụ.

### 4.2. Tự tính balanced weight

Có thể dùng `compute_class_weight` để xem trọng số được tạo ra:

```python
import numpy as np
from sklearn.utils.class_weight import compute_class_weight

classes = np.unique(y_train)
weights = compute_class_weight(
    class_weight="balanced",
    classes=classes,
    y=y_train,
)
balanced_weights = dict(zip(classes, weights))
print(balanced_weights)
```

`y_train` ở đây chỉ là nhãn của tập huấn luyện. Không tính trọng số từ toàn bộ dữ liệu trước khi chia train/test; mỗi fold trong cross-validation cũng cần xác định trọng số từ phần train của fold đó.

### 4.3. Sample weight

`class_weight` gán trọng số theo nhãn lớp; **sample weight** gán trọng số riêng cho từng quan sát. Nó hữu ích khi các mẫu cùng lớp cũng có độ tin cậy hoặc tầm quan trọng khác nhau, chẳng hạn:

- Một quan sát được lấy mẫu với xác suất khác nhau và cần trọng số khảo sát.
- Một mẫu có mức độ quan trọng nghiệp vụ riêng.
- Một số bản ghi có chất lượng hoặc độ tin cậy được xác định theo quy trình.

Ví dụ với estimator hỗ trợ tham số `sample_weight` trong `fit`:

```python
sample_weights = np.where(y_train == 1, 5.0, 1.0)
model.fit(X_train, y_train, sample_weight=sample_weights)
```

Ví dụ này tạo trọng số 5 cho lớp 1 và 1 cho lớp 0. Hãy kiểm tra API của estimator; khi dùng `Pipeline`, tham số thường cần được chuyển tới đúng bước, ví dụ `classifier__sample_weight`. Một số estimator kết hợp class weight và sample weight theo quy tắc riêng; không giả định mọi thư viện đều giống nhau.

## 5. Class weight khác gì điều chỉnh ngưỡng dự đoán?

### 5.1. Hai bước khác nhau

Một bộ phân loại thường tạo điểm số hoặc xác suất \(\hat p=P(Y=1\mid X)\), rồi dùng ngưỡng để chuyển thành nhãn:

\[
\hat y=
\begin{cases}
1,&\hat p\ge t,\\
0,&\hat p<t.
\end{cases}
\]

Ngưỡng mặc định thường là 0,5 đối với `predict` của nhiều mô hình xác suất nhị phân. Hai cách can thiệp có vai trò khác nhau:

- **Class weight:** thay đổi mục tiêu tối ưu trong lúc huấn luyện, từ đó có thể thay đổi tham số và ranh giới phân loại.
- **Threshold tuning:** giữ mô hình đã fit, thay ngưỡng chuyển điểm số thành quyết định để điều chỉnh precision/recall.

Có thể dùng một trong hai hoặc cả hai, nhưng phải đánh giá chúng trên validation. Nếu vừa tăng mạnh trọng số lớp dương vừa hạ ngưỡng quá thấp, mô hình có thể tạo quá nhiều cảnh báo FP.

### 5.2. Chọn ngưỡng theo chi phí

Giả sử xác suất \(\hat p\) đã được hiệu chỉnh tốt theo phân phối triển khai; chi phí dự đoán dương tính sai là \(C_{FP}\), chi phí bỏ sót dương tính là \(C_{FN}\), và chi phí quyết định đúng được xem là 0. Khi đó, chọn lớp 1 nếu:

\[
\hat p>\frac{C_{FP}}{C_{FP}+C_{FN}}.
\]

Nếu \(C_{FP}=1\) và \(C_{FN}=9\), ngưỡng lý thuyết là \(1/(1+9)=0{,}1\). Ngưỡng thấp phản ánh việc bỏ sót lớp dương đắt hơn báo nhầm.

Đây là kết quả dưới giả định xác suất được hiệu chỉnh và chi phí đã được định nghĩa đầy đủ. Trong thực tế, có thể có giới hạn số cảnh báo mỗi ngày, chi phí xử lý theo mức rủi ro hoặc nhiều hành động khác nhau; khi đó cần tối ưu theo quy trình thật.

### 5.3. Chọn ngưỡng bằng validation

Nếu mục tiêu là F1, có thể thử nhiều ngưỡng trên validation và chọn ngưỡng cho F1 tốt nhất. Nếu nghiệp vụ yêu cầu recall tối thiểu, chọn ngưỡng cao nhất vẫn đạt recall đó; nếu giới hạn số cảnh báo, chọn theo ngân sách cảnh báo.

**Không chọn ngưỡng trên test.** Test chỉ dùng một lần ở bước đánh giá cuối sau khi mô hình, metric và ngưỡng đã được quyết định. Nếu dùng test để chọn ngưỡng rồi báo metric trên chính test, kết quả sẽ lạc quan hơn thực tế.

### 5.4. Lưu ý về xác suất và calibration

Class weight có thể cải thiện khả năng phát hiện lớp thiểu số nhưng làm xác suất `predict_proba` lệch khỏi prevalence tự nhiên. Vì vậy:

- Không mặc định xác suất 0,8 từ mô hình weighted có nghĩa rủi ro thực tế là 80%.
- Kiểm tra calibration trên dữ liệu validation đại diện cho phân phối triển khai.
- Nếu cần xác suất đáng tin cậy, cân nhắc calibration (ví dụ sigmoid hoặc isotonic) bằng dữ liệu riêng hoặc cross-validation phù hợp.
- Sau calibration, chọn ngưỡng theo chi phí hoặc mục tiêu vận hành; không dùng test để hiệu chỉnh.

Nếu tỷ lệ lớp trong môi trường triển khai thay đổi theo thời gian, calibration và ngưỡng có thể cần được theo dõi/cập nhật.

## 6. Ví dụ thực hành: phân loại dữ liệu lệch lớp

Ta tạo bộ dữ liệu nhị phân giả lập với khoảng 3% mẫu lớp 1. Quy trình chia thành train, validation và test có stratification; fit baseline và mô hình có class weight; chọn ngưỡng theo F1 trên validation; cuối cùng đánh giá trên test.

### 6.1. Tạo dữ liệu và chia tập

```python
import numpy as np
import pandas as pd

from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=10_000,
    n_features=12,
    n_informative=7,
    n_redundant=2,
    n_clusters_per_class=2,
    weights=[0.97, 0.03],
    flip_y=0.005,
    class_sep=1.0,
    random_state=42,
)

# Giữ test riêng; stratify để tỷ lệ lớp gần với dữ liệu ban đầu.
X_train_val, X_test, y_train_val, y_test = train_test_split(
    X, y,
    test_size=0.20,
    stratify=y,
    random_state=42,
)

# Chia phần còn lại thành train và validation.
X_train, X_val, y_train, y_val = train_test_split(
    X_train_val, y_train_val,
    test_size=0.25,
    stratify=y_train_val,
    random_state=43,
)

print("Train:", np.bincount(y_train))
print("Validation:", np.bincount(y_val))
print("Test:", np.bincount(y_test))
```

Với tỷ lệ chia trên, dữ liệu có khoảng 60% train, 20% validation và 20% test. Stratification giữ tỷ lệ lớp tương tự giữa các tập, nhưng không thay thế việc chia theo nhóm hoặc thời gian nếu dữ liệu có phụ thuộc như vậy.

### 6.2. Fit baseline và mô hình có trọng số

```python
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_class_weight

# Tính trọng số chỉ từ y_train.
classes = np.unique(y_train)
weights = compute_class_weight(
    class_weight="balanced",
    classes=classes,
    y=y_train,
)
balanced_weights = dict(zip(classes, weights))
print("Balanced class weights:", balanced_weights)

def build_model(class_weight=None):
    return make_pipeline(
        StandardScaler(),
        LogisticRegression(
            class_weight=class_weight,
            max_iter=2000,
            random_state=42,
        ),
    )

baseline_model = build_model(class_weight=None)
weighted_model = build_model(class_weight=balanced_weights)

baseline_model.fit(X_train, y_train)
weighted_model.fit(X_train, y_train)

baseline_val_scores = baseline_model.predict_proba(X_val)[:, 1]
weighted_val_scores = weighted_model.predict_proba(X_val)[:, 1]
```

`StandardScaler` được fit bên trong pipeline trên tập train. Nếu chuẩn hóa trước khi chia dữ liệu, thông tin phân phối từ validation/test sẽ đi vào bước tiền xử lý.

### 6.3. Chọn ngưỡng trên validation và đánh giá

```python
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

def evaluate_scores(y_true, scores, threshold=0.5):
    predictions = (scores >= threshold).astype(int)
    return {
        "threshold": threshold,
        "average_precision": average_precision_score(y_true, scores),
        "roc_auc": roc_auc_score(y_true, scores),
        "balanced_accuracy": balanced_accuracy_score(y_true, predictions),
        "precision": precision_score(
            y_true, predictions, zero_division=0
        ),
        "recall": recall_score(
            y_true, predictions, zero_division=0
        ),
        "f1": f1_score(
            y_true, predictions, zero_division=0
        ),
    }

# Chọn ngưỡng tối đa F1 trên validation của mô hình weighted.
threshold_grid = np.linspace(0.05, 0.95, 91)
best_threshold = max(
    threshold_grid,
    key=lambda threshold: f1_score(
        y_val,
        (weighted_val_scores >= threshold).astype(int),
        zero_division=0,
    ),
)
print("Validation threshold:", best_threshold)

# Chỉ sau khi đã chốt ngưỡng mới tính điểm trên test.
baseline_test_scores = baseline_model.predict_proba(X_test)[:, 1]
weighted_test_scores = weighted_model.predict_proba(X_test)[:, 1]

results = pd.DataFrame([
    {
        "model": "Baseline, threshold 0.50",
        **evaluate_scores(y_test, baseline_test_scores, 0.50),
    },
    {
        "model": "Weighted, threshold 0.50",
        **evaluate_scores(y_test, weighted_test_scores, 0.50),
    },
    {
        "model": "Weighted, validation threshold",
        **evaluate_scores(y_test, weighted_test_scores, best_threshold),
    },
])
print(results.round(3))

final_predictions = (
    weighted_test_scores >= best_threshold
).astype(int)
print("Confusion matrix, labels [0, 1]:")
print(confusion_matrix(y_test, final_predictions, labels=[0, 1]))
```

Kết quả số cụ thể có thể khác đôi chút theo phiên bản thư viện. Điều cần quan sát là:

- AP và ROC-AUC đo khả năng xếp hạng điểm số, không phụ thuộc một ngưỡng cố định.
- Precision, recall, F1 và balanced accuracy phụ thuộc ngưỡng.
- Weighted model có thể tăng recall lớp 1 nhưng làm precision giảm.
- Ngưỡng được chọn bằng validation có thể khác 0,5; đánh giá cuối vẫn phải dùng test chưa tham gia lựa chọn.

Không kết luận weighted model tốt hơn chỉ vì recall cao hơn. Hãy đối chiếu số FP mà đội vận hành có thể xử lý và số FN có thể chấp nhận.

## 7. Kết hợp class weight với các kỹ thuật khác

### 7.1. So sánh với resampling

Ba nhóm phương pháp thường gặp:

| Phương pháp | Cách làm | Rủi ro/cần lưu ý |
|---|---|---|
| Class weighting | Tăng ảnh hưởng loss của lớp cần ưu tiên | Có thể làm xác suất kém calibration; không tạo thêm thông tin |
| Random oversampling | Lấy lặp mẫu lớp thiểu số | Dễ overfit vào các mẫu lặp |
| Random undersampling | Bớt mẫu lớp đa số | Có thể bỏ mất thông tin hữu ích |
| SMOTE | Tạo mẫu tổng hợp từ lân cận lớp thiểu số | Không phù hợp mọi loại dữ liệu; có thể tạo điểm không thực tế |

Nên bắt đầu bằng baseline và class weight để có mốc so sánh. Nếu dùng oversampling, undersampling hoặc SMOTE, chỉ thực hiện trên phần train của từng fold. Không resample toàn bộ dữ liệu trước khi chia tập vì bản sao hoặc mẫu tổng hợp có thể làm thông tin lọt sang validation/test. Với dữ liệu phân loại hỗn hợp, cần kỹ thuật phù hợp kiểu biến; SMOTE chuẩn không xử lý category như biến liên tục một cách đúng đắn.

### 7.2. Chọn trọng số bằng cross-validation

Không nhất thiết chỉ thử `"balanced"`. Có thể thử một tập trọng số hợp lý, ví dụ:

- `{0: 1, 1: 2}`
- `{0: 1, 1: 5}`
- `{0: 1, 1: 10}`
- `"balanced"`

Dùng cross-validation hoặc validation cố định để so sánh metric chính và chi phí FP/FN. Trọng số cần được chọn trong quy trình huấn luyện; không chọn bằng test. Với `GridSearchCV`, đặt `class_weight` vào tham số của pipeline/estimator và chọn `scoring` phù hợp mục tiêu.

### 7.3. Dữ liệu có nhóm hoặc thời gian

Stratified split hữu ích khi các mẫu độc lập và phân phối tương đối ổn định. Nhưng nếu nhiều dòng thuộc cùng khách hàng, bệnh nhân, thiết bị hoặc cửa hàng, chia ngẫu nhiên có thể đưa dữ liệu của cùng thực thể vào cả train và test. Khi đó cân nhắc group split.

Với dự báo tương lai, nên chia theo thời gian: train ở giai đoạn trước, validation ở giai đoạn kế tiếp, test ở giai đoạn sau nữa. Trọng số lớp được tính từ nhãn train của từng lần fit; không dùng nhãn validation/test để điều chỉnh.

## 8. Trường hợp nhiều lớp và các lưu ý triển khai

### 8.1. Phân loại nhiều lớp

Với \(K\) lớp, công thức balanced vẫn là:

\[
w_c=\frac{N}{K\,N_c}.
\]

Dictionary có thể gán trọng số riêng cho từng nhãn, ví dụ:

```python
class_weight = {
    "normal": 1.0,
    "warning": 3.0,
    "critical": 7.0,
}
```

Nhãn trong dictionary phải khớp kiểu và giá trị nhãn trong dữ liệu. Metric nên xem confusion matrix nhiều lớp, recall từng lớp, macro F1 và balanced accuracy; không chỉ xem accuracy tổng.

### 8.2. Nhãn hiếm và số lượng mẫu quá ít

Nếu lớp thiểu số chỉ có vài mẫu, stratified split có thể không tạo được đủ mẫu ở mỗi fold. Một số fold có thể không chứa lớp đó, khiến metric như ROC-AUC không xác định hoặc mô hình không thể học lớp này.

Trước khi tăng trọng số:

- Kiểm tra số mẫu độc lập thực sự, không chỉ số dòng.
- Xác minh nhãn và loại trùng theo khóa đúng.
- Xem xét thu thập thêm dữ liệu hoặc điều chỉnh cách chia tập.
- Kiểm tra xem lớp hiếm có phải một nhóm con khác biệt về cơ chế hay không.

Trọng số quá lớn có thể khiến mô hình chạy theo vài điểm nhiễu hoặc nhãn sai. Khi đó cần xử lý chất lượng dữ liệu và đánh giá độ ổn định, thay vì tiếp tục tăng weight.

### 8.3. Theo dõi sau triển khai

Tỷ lệ lớp có thể thay đổi theo mùa vụ, kênh hoặc hành vi người dùng. Theo dõi prevalence của từng lớp khi nhãn đã có; precision/recall theo thời gian và phân khúc; số cảnh báo và năng lực xử lý; calibration nếu hệ thống dùng xác suất; và tỷ lệ thiếu dữ liệu cùng thay đổi phân phối đầu vào.

Nếu prevalence thay đổi, precision có thể thay đổi ngay cả khi khả năng xếp hạng của mô hình gần như giữ nguyên. Vì vậy cần theo dõi cả metric, ngưỡng và bối cảnh dữ liệu.

## 9. Quy trình thực hành đề xuất

1. Xác định lớp nào cần quan tâm và chi phí của FP/FN.
2. Kiểm tra tỷ lệ lớp, số lượng mẫu độc lập, chất lượng nhãn và thời điểm dữ liệu.
3. Tạo baseline không trọng số; báo cáo confusion matrix, precision, recall, F1, balanced accuracy và AP.
4. Thử `class_weight="balanced"` và một vài trọng số dựa trên chi phí.
5. Chọn metric chính, trọng số và ngưỡng bằng validation/cross-validation phù hợp nhóm hoặc thời gian.
6. Kiểm tra calibration nếu cần diễn giải xác suất.
7. Chỉ đánh giá một lần trên test cuối; báo cáo metric theo lớp, chi phí sai lầm và giới hạn.
8. Theo dõi prevalence, hiệu năng và ngưỡng sau triển khai.

Một mô hình tốt không nhất thiết tối đa hóa recall bằng mọi giá. Nó phải đạt mức phát hiện cần thiết trong giới hạn cảnh báo, chi phí và rủi ro mà hệ thống có thể chấp nhận.

## 10. Bài tập tự luyện

**Bài 1 — Accuracy đánh lừa.** Một tập có 5.000 mẫu, trong đó 50 mẫu thuộc lớp dương. Bộ phân loại dự đoán tất cả là âm tính. Tính accuracy và recall lớp dương. Vì sao accuracy không đủ để đánh giá?

**Bài 2 — Balanced weight.** Tập train có 900 mẫu lớp 0 và 100 mẫu lớp 1. Tính \(w_0\) và \(w_1\) theo công thức balanced. Kiểm tra tổng trọng số của mỗi lớp.

**Bài 3 — Ma trận nhầm lẫn.** Mô hình phát hiện 80 trong 100 ca dương tính, nhưng báo nhầm 120 mẫu âm tính. Tính TP, FN, FP, recall và precision.

**Bài 4 — Chọn metric.** Một hệ thống sàng lọc cần bỏ sót càng ít ca nguy hiểm càng tốt, nhưng mỗi cảnh báo đều cần nhân viên xử lý. Bạn sẽ báo cáo metric nào và cần hỏi thêm thông tin gì trước khi chọn ngưỡng?

**Bài 5 — Class weight hay threshold?** Giải thích sự khác nhau giữa tăng trọng số lớp dương khi fit và hạ ngưỡng dự đoán từ 0,5 xuống 0,2.

**Bài 6 — Leakage.** Một nhóm resample toàn bộ dữ liệu bằng SMOTE rồi mới chia train/test. Vì sao đánh giá có thể lạc quan? Hãy mô tả vị trí đúng của bước resampling.

**Bài 7 — Chọn ngưỡng.** Một mô hình có xác suất đã calibration; chi phí FP là 2 và chi phí FN là 8, chi phí quyết định đúng bằng 0. Tính ngưỡng theo công thức chi phí đơn giản và nêu giả định cần có.

**Bài 8 — Nhãn hiếm.** Lớp dương chỉ có 12 mẫu độc lập. Bạn chia 5 fold và thấy một fold không có mẫu dương. Nêu các vấn đề và cách xử lý hợp lý.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Accuracy \(=4.950/5.000=99\%\); recall lớp dương \(=0/50=0\%\). Mô hình không phát hiện được ca dương nào.
2. \(N=1.000,K=2\): \(w_0=1.000/(2\times900)\approx0,556\); \(w_1=1.000/(2\times100)=5\). Tổng trọng số mỗi lớp đều bằng 500.
3. TP = 80, FN = 20, FP = 120; recall \(=80/(80+20)=80\%\); precision \(=80/(80+120)=40\%\).
4. Xem recall, precision, PR curve/AP, confusion matrix và số cảnh báo; cần biết mức bỏ sót tối đa, năng lực xử lý, chi phí mỗi loại sai lầm và mức rủi ro chấp nhận.
5. Class weight thay đổi loss trong huấn luyện và có thể thay đổi mô hình/điểm số; threshold thay đổi quy tắc quyết định sau khi mô hình đã fit. Cả hai có thể làm recall tăng và precision giảm.
6. Mẫu tổng hợp có thể được tạo từ điểm sau này nằm ở test hoặc làm các mẫu gần nhau xuất hiện ở hai tập. Chia dữ liệu trước, rồi resample riêng bên trong train của từng fold/pipeline.
7. \(t=C_{FP}/(C_{FP}+C_{FN})=2/(2+8)=0,2\). Giả định xác suất đã calibration theo phân phối triển khai, chi phí đúng bằng 0 và chỉ có hai quyết định cùng hai loại chi phí sai lầm.
8. Mỗi fold có thể quá ít hoặc không có lớp dương, metric không ổn định và mô hình khó học. Kiểm tra số mẫu độc lập/nhãn; dùng chiến lược đánh giá phù hợp, giảm số fold nếu có thể, thu thập thêm dữ liệu và báo cáo bất định. Không tạo mẫu giả để giả vờ có thêm bằng chứng độc lập.

</details>

## 11. Tổng kết

Mất cân bằng lớp khiến accuracy có thể che giấu việc mô hình bỏ sót lớp thiểu số. Class weight điều chỉnh mức đóng góp của từng lớp vào loss; công thức balanced \(w_c=N/(K N_c)\) là điểm bắt đầu, còn trọng số theo chi phí cần xuất phát từ nghiệp vụ và được kiểm tra trên validation.

Class weight và threshold tuning tác động ở hai giai đoạn khác nhau. Hãy đánh giá bằng metric phù hợp như precision, recall, F1, balanced accuracy và Average Precision; kiểm soát cách chia dữ liệu; chọn ngưỡng trên validation; kiểm tra calibration nếu cần xác suất đáng tin cậy; và giữ test cho đánh giá cuối.

Trọng số không sửa được nhãn sai, thiếu dữ liệu hoặc thiếu tín hiệu. Muốn mô hình phân loại khái quát hóa tốt, cần kết hợp định nghĩa mục tiêu rõ ràng, dữ liệu đại diện, đánh giá đúng bối cảnh và theo dõi sau triển khai.
