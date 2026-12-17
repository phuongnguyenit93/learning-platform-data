# Tác động của gamma, scaling và độ phức tạp ranh giới

Support Vector Machine (SVM) phân loại bằng cách tìm một ranh giới có biên (margin) lớn giữa các lớp. Khi dùng kernel RBF, mô hình có thể tạo ranh giới phi tuyến; hình dạng ranh giới chịu ảnh hưởng rõ rệt bởi hai tham số **C** và **gamma**. Đồng thời, vì RBF dựa trên khoảng cách giữa các vector, **thang đo đặc trưng (feature scaling)** quyết định hình học mà SVM nhìn thấy.

Nếu không scale các đặc trưng số có đơn vị rất khác nhau, một chiều có giá trị lớn có thể chi phối khoảng cách. Nếu gamma quá thấp, ảnh hưởng của từng điểm lan rộng và ranh giới có thể quá trơn; nếu gamma quá cao, ảnh hưởng trở nên cục bộ và ranh giới dễ uốn theo từng điểm. C lại điều chỉnh mức phạt cho các lỗi phân loại và điểm nằm trong margin. Ba yếu tố này cần được xem cùng nhau.

Trong module AI_MACHINE_LEARNING, bài học đặt SVM vào quy trình chuyển bài toán thực tế thành bài toán phân loại, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Mục tiêu không phải tìm một bộ tham số mặc định cho mọi dữ liệu, mà là hiểu cách chúng tác động đến mô hình và lựa chọn bằng validation đúng cách.

Sau bài học, người học có thể:

1. Giải thích margin, support vectors và soft-margin SVM.
2. Mô tả kernel RBF và vai trò của gamma.
3. Giải thích C điều khiển mức phạt lỗi và regularization như thế nào.
4. Phân tích tương tác giữa C và gamma đối với độ phức tạp ranh giới.
5. Giải thích vì sao cần scaling trước SVM, đặc biệt với kernel dựa trên khoảng cách.
6. Phân biệt gamma = scale, auto và một giá trị số cụ thể trong scikit-learn.
7. Dùng Pipeline, cross-validation và GridSearchCV để chọn cấu hình mà không rò rỉ dữ liệu.
8. Đánh giá ranh giới phức tạp bằng train/validation/test, metric và phân tích lỗi.

## 1. SVM và ranh giới phân loại

Với bài toán phân loại nhị phân, mỗi mẫu có vector đặc trưng:

\[
\mathbf{x}_i=(x_{i1},x_{i2},\ldots,x_{ip})
\]

và nhãn \(y_i\in\{-1,+1\}\). Linear SVM tìm một siêu phẳng:

\[
\mathbf{w}^{T}\mathbf{x}+b=0.
\]

Các điểm nằm ở hai phía của siêu phẳng được dự đoán thuộc hai lớp khác nhau. SVM tìm ranh giới sao cho **margin** — khoảng cách từ ranh giới đến các điểm gần nhất của hai lớp — được tối đa hóa, đồng thời kiểm soát các điểm không thể phân tách hoàn hảo.

### 1.1. Margin và support vectors

Trong trường hợp tuyến tính, hai siêu phẳng biên chuẩn hóa là:

\[
\mathbf{w}^{T}\mathbf{x}+b=+1,\qquad
\mathbf{w}^{T}\mathbf{x}+b=-1.
\]

Độ rộng margin giữa hai siêu phẳng này là:

\[
\text{margin width}=\frac{2}{\|\mathbf{w}\|}.
\]

Những mẫu nằm trên hoặc ở phía trong margin, cũng như một số mẫu vi phạm margin, có vai trò quyết định vị trí ranh giới. Chúng được gọi là **support vectors**. Những điểm ở xa margin thường không trực tiếp quyết định ranh giới của nghiệm hiện tại.

Trong không gian nhiều chiều, ranh giới là siêu phẳng; trong hình minh họa hai chiều, nó là một đường. Với kernel phi tuyến, ranh giới trong không gian đặc trưng có thể tương ứng với đường cong hoặc nhiều vùng phức tạp trong không gian đầu vào.

### 1.2. Soft margin và tham số C

Dữ liệu thực tế thường có nhiễu, ngoại lệ hoặc hai lớp chồng lấn. Soft-margin SVM cho phép một số điểm nằm trong margin hoặc bị phân loại sai, thông qua biến slack \(\xi_i\):

\[
\min_{\mathbf{w},b,\boldsymbol{\xi}}
\frac{1}{2}\|\mathbf{w}\|^2+
C\sum_{i=1}^{n}\xi_i
\]

với các ràng buộc:

\[
y_i(\mathbf{w}^{T}\mathbf{x}_i+b)\ge1-\xi_i,
\qquad \xi_i\ge0.
\]

Đây là dạng tuyến tính để giải thích trực giác; với kernel, phần biểu diễn được thay bằng ánh xạ đặc trưng ngầm và bài toán tối ưu tương ứng.

**C** điều khiển mức phạt cho vi phạm margin:

- C lớn: phạt mạnh điểm vi phạm, mô hình cố gắng phân loại đúng nhiều điểm train hơn; margin có thể hẹp hơn và ranh giới có thể phức tạp hơn.
- C nhỏ: chấp nhận nhiều vi phạm hơn để ưu tiên margin rộng và regularization mạnh hơn; ranh giới thường trơn hơn.

Không nên hiểu C lớn luôn tạo nhiều support vectors hơn hoặc ít hơn. Số support vectors phụ thuộc dữ liệu, kernel và cấu hình; C thay đổi nghiệm tối ưu, nhưng số lượng support vectors không biến thiên đơn điệu trong mọi bộ dữ liệu.

## 2. Kernel trick và kernel RBF

Nếu ranh giới tuyến tính không mô tả được dữ liệu, SVM có thể sử dụng kernel để tính độ tương đồng trong một không gian đặc trưng có thể có số chiều cao mà không cần tạo tường minh mọi tọa độ của không gian đó.

### 2.1. Kernel RBF

Radial Basis Function (RBF), còn gọi là Gaussian kernel, có dạng:

\[
K(\mathbf{x},\mathbf{x}')
=\exp\left(-\gamma\|\mathbf{x}-\mathbf{x}'\|^2\right),
\qquad \gamma>0.
\]

Kernel nhận giá trị gần 1 khi hai vector gần nhau và tiến về 0 khi chúng cách xa nhau. Khoảng cách trong công thức thường là bình phương Euclidean distance.

### 2.2. Trực giác về gamma

Gamma điều khiển tốc độ kernel giảm khi khoảng cách tăng:

- **Gamma nhỏ:** hai điểm vẫn có độ tương đồng đáng kể ở khoảng cách tương đối xa. Mỗi điểm ảnh hưởng đến vùng rộng; ranh giới thường trơn và ít uốn lượn.
- **Gamma lớn:** độ tương đồng giảm rất nhanh khi hai điểm cách nhau. Ảnh hưởng của từng điểm tập trung trong vùng nhỏ; ranh giới có thể uốn sát các điểm train.

Ví dụ, nếu bình phương khoảng cách giữa hai điểm là 2:

| Gamma | Kernel \(e^{-2\gamma}\) | Diễn giải |
| ---: | ---: | --- |
| 0,1 | 0,819 | Hai điểm vẫn khá tương đồng |
| 2 | 0,0183 | Độ tương đồng đã nhỏ |
| 10 | 0,0000000021 | Gần như không tương đồng theo kernel |

Đây là giá trị kernel giữa một cặp điểm, không phải xác suất hai điểm cùng lớp.

### 2.3. Ranh giới trơn và ranh giới ngoằn ngoèo

Với gamma thấp, một support vector có ảnh hưởng rộng trong không gian; nhiều điểm có thể tương tác với nhau ở khoảng cách tương đối xa. Mô hình thường tạo ranh giới đơn giản hơn.

Với gamma cao, vùng ảnh hưởng của mỗi support vector rất cục bộ. Mô hình có thể tạo nhiều vùng nhỏ để phù hợp với dữ liệu train. Nếu dữ liệu có nhiễu, ranh giới có thể bám cả nhiễu và khái quát hóa kém.

Gamma không trực tiếp chỉ định số đường cong hoặc số support vectors. Nó điều chỉnh độ rộng vùng ảnh hưởng của kernel; ranh giới cuối cùng còn phụ thuộc C, vị trí các điểm, nhãn và số chiều.

## 3. Scaling thay đổi hình học của RBF SVM

RBF phụ thuộc vào:

\[
\|\mathbf{x}-\mathbf{x}'\|^2
=\sum_{j=1}^{p}(x_j-x'_j)^2.
\]

Nếu một đặc trưng có phạm vi từ 0 đến 100.000 còn đặc trưng khác chỉ từ 0 đến 1, chênh lệch ở chiều thứ nhất có thể chi phối khoảng cách. Khi đó kernel gần như tập trung vào cột có con số lớn.

### 3.1. Ví dụ về đơn vị đo

Giả sử hai mẫu có chênh lệch:

- study_minutes: 20 phút.
- quiz_rate: 0,2.

Bình phương khoảng cách gốc:

\[
d^2=20^2+0{,}2^2=400{,}04.
\]

Phần lớn khoảng cách đến từ số phút học. Nếu độ lệch chuẩn của study_minutes trên train là 20 và của quiz_rate là 0,2, sau StandardScaler hai chênh lệch đều bằng 1 độ lệch chuẩn:

\[
d_{\mathrm{scaled}}^2=1^2+1^2=2.
\]

Với gamma bằng 1, kernel giữa cặp điểm theo dữ liệu gốc là \(e^{-400{,}04}\), gần 0; sau scale là \(e^{-2}\approx0{,}1353\). Scaling đã thay đổi mạnh độ tương đồng mà RBF nhìn thấy.

Điều này không có nghĩa hai đặc trưng phải có tầm quan trọng bằng nhau trong mọi bài toán. Scaling điều chỉnh đơn vị; nếu nghiệp vụ yêu cầu một đặc trưng có trọng số lớn hơn, cần thiết kế weighting có chủ đích và đánh giá nó bằng validation.

### 3.2. StandardScaler

StandardScaler biến đổi từng cột:

\[
z_j=\frac{x_j-\mu_{j,\mathrm{train}}}
{\sigma_{j,\mathrm{train}}}.
\]

Sau khi fit trên train, các cột số thường có trung bình gần 0 và độ lệch chuẩn gần 1 trên train. Đây là điểm bắt đầu phổ biến cho RBF SVM.

StandardScaler không làm dữ liệu thành phân phối chuẩn và nhạy với ngoại lệ. Nếu đặc trưng có đuôi dài hoặc outlier hợp lệ, có thể thử RobustScaler và so sánh bằng cross-validation.

### 3.3. MinMaxScaler và RobustScaler

- **MinMaxScaler:** đưa mỗi cột về phạm vi dựa trên min/max của train; nhạy với outlier và giá trị test có thể nằm ngoài khoảng đã đặt.
- **RobustScaler:** dùng median và IQR; ít nhạy hơn với một số outlier khi ước lượng tâm và thang đo, nhưng không loại bỏ outlier.

Không nên chọn scaler chỉ theo thói quen. Hãy so sánh các phương án trong cùng quy trình validation, và fit scaler bên trong Pipeline để mỗi fold học thống kê riêng từ phần train.

### 3.4. Biến phân loại và dữ liệu sparse

One-hot encoding tạo các cột 0/1. Nếu chuẩn hóa từng cột category hiếm bằng z-score, giá trị 1 có thể bị phóng đại do độ lệch chuẩn nhỏ; điều đó có thể khiến category hiếm tác động mạnh đến khoảng cách. Cần xem cách biểu diễn biến phân loại và weighting của nhóm cột.

Với ma trận sparse, trừ mean có thể làm mất sparsity. Có thể dùng StandardScaler(with_mean=False) khi cần scale mà vẫn giữ cấu trúc sparse, hoặc dùng cách biến đổi phù hợp với dữ liệu. Cần kiểm tra tương thích giữa encoder, scaler và estimator trong pipeline.

## 4. C tương tác với gamma như thế nào?

C và gamma kiểm soát hai khía cạnh khác nhau:

- C quyết định mức phạt cho lỗi và vi phạm margin.
- Gamma quyết định phạm vi ảnh hưởng của một điểm trong kernel RBF.

Kết hợp chúng sẽ tạo ra các mức độ phức tạp ranh giới khác nhau.

| C | Gamma | Xu hướng ranh giới | Rủi ro thường gặp |
| --- | --- | --- | --- |
| Thấp | Thấp | Ranh giới rất trơn, cho phép nhiều vi phạm | Underfitting |
| Cao | Thấp | Kernel vẫn có ảnh hưởng rộng; mô hình cố giảm lỗi train nhưng khả năng tạo chi tiết bị giới hạn | Có thể vẫn underfit nếu gamma quá thấp |
| Thấp | Cao | Ảnh hưởng cục bộ nhưng phạt lỗi nhẹ, margin/regularization vẫn được ưu tiên | Có thể bỏ qua cấu trúc thật hoặc underfit |
| Cao | Cao | Mô hình cố khớp điểm train với ảnh hưởng kernel rất cục bộ | Overfitting, ranh giới ngoằn ngoèo |

Đây là xu hướng trực giác, không phải định luật bảo đảm cho mọi dữ liệu. Cách tốt nhất để biết cấu hình nào phù hợp là kiểm tra train score và validation score qua một lưới C/gamma có giới hạn.

### 4.1. Minh họa tương tác

```mermaid
flowchart TD
    A["Chọn kernel RBF"] --> B["Scaling đặc trưng"]
    B --> C["Chọn gamma"]
    C --> D["Độ rộng ảnh hưởng của từng điểm"]
    A --> E["Chọn C"]
    E --> F["Mức phạt lỗi / regularization"]
    D --> G["Ranh giới phân loại"]
    F --> G
    G --> H["Đánh giá trên validation"]
    H --> I["Chọn cấu hình khái quát hóa tốt"]
```

### 4.2. Dấu hiệu underfitting và overfitting

| Quan sát | Cách diễn giải có thể có |
| --- | --- |
| Train score thấp, validation score thấp | Mô hình quá đơn giản, đặc trưng chưa đủ hoặc dữ liệu quá nhiễu |
| Train score rất cao, validation score thấp | Ranh giới quá phức tạp hoặc mô hình khai thác nhiễu/leakage |
| Train và validation đều tốt, chênh lệch nhỏ | Cấu hình có khả năng khái quát hóa tốt trong cách chia hiện tại |
| Validation thay đổi mạnh giữa folds | Dữ liệu ít, nhóm không đồng nhất hoặc cấu hình thiếu ổn định |

Không kết luận overfitting chỉ dựa vào hình dạng ranh giới. Phải kiểm tra hiệu năng trên dữ liệu chưa tham gia huấn luyện và xem cấu trúc chia dữ liệu có đúng mục tiêu hay không.

## 5. Gamma trong scikit-learn: scale, auto và số cụ thể

Với SVC dùng kernel RBF, scikit-learn hỗ trợ các cách đặt gamma phổ biến:

- gamma = scale: \(1/(n_{\mathrm{features}}\cdot \operatorname{Var}(X))\), trong đó phương sai được tính trên ma trận đầu vào được đưa vào SVC.
- gamma = auto: \(1/n_{\mathrm{features}}\).
- Gamma số: dùng trực tiếp giá trị dương do người dùng chỉ định.

### 5.1. Vì sao scale thường là mặc định hữu ích?

scale điều chỉnh gamma theo số đặc trưng và phương sai dữ liệu đầu vào. Nếu các đặc trưng đã được StandardScaler và mỗi cột có phương sai xấp xỉ 1, phương sai tổng thể của ma trận thường gần 1, do đó gamma scale thường gần \(1/n_{\mathrm{features}}\), tương tự auto.

Tuy nhiên, scale không thay thế việc scaling từng đặc trưng. Nếu một cột có phạm vi lớn, phương sai tổng thể có thể lớn và gamma scale giảm, nhưng cột đó vẫn chi phối khoảng cách giữa các mẫu. Scaling và gamma giải quyết hai vấn đề khác nhau.

### 5.2. Khi nào dùng gamma số?

Gamma số hữu ích khi muốn tìm kiếm có hệ thống các độ rộng kernel khác nhau. Thường thử trên thang log, ví dụ 0,001; 0,01; 0,1; 1; 10, nhưng phạm vi thực tế cần phụ thuộc số chiều, phân phối và cấu hình scaling.

Không nên chép nguyên một giá trị gamma từ bài toán khác. Sau khi đổi scaler, số đặc trưng hoặc cách mã hóa, khoảng cách thay đổi và gamma phù hợp cũng có thể đổi.

## 6. Ví dụ trực giác với dữ liệu hai chiều

Hãy tưởng tượng hai lớp điểm tạo thành hai nửa mặt trăng đan xen. Một đường thẳng không thể phân tách tốt hai lớp; RBF SVM có thể tạo đường cong bao quanh cấu trúc này.

- Gamma thấp có thể tạo ranh giới gần như trơn, bỏ qua các vùng cong cần thiết.
- Gamma vừa phải có thể theo được hình dạng chính của hai nửa mặt trăng.
- Gamma quá cao có thể tạo các đường uốn nhỏ quanh từng điểm.
- C quá thấp có thể cho phép nhiều điểm train nằm sai phía để giữ margin/regularization.
- C quá cao khiến mô hình phạt nặng các lỗi train và có thể cố uốn ranh giới để khớp nhiễu.

Một cấu hình tốt cân bằng giữa khả năng khớp dữ liệu train và khả năng dự đoán điểm mới. Hình ranh giới đẹp trên train không phải tiêu chí cuối cùng.

## 7. Scaling và SVM phải nằm trong cùng Pipeline

Fit scaler trên toàn bộ dữ liệu trước khi cross-validation sẽ làm thống kê của fold validation lọt vào preprocessing. Điều này gây leakage và làm điểm đánh giá lạc quan.

Quy trình đúng:

1. Chia train/test theo mục tiêu triển khai.
2. Đặt imputer, scaler và SVC trong một Pipeline.
3. Đưa Pipeline vào cross-validation hoặc GridSearchCV.
4. Mỗi fold tự fit preprocessing trên phần train của fold.
5. Chọn cấu hình bằng validation; chỉ đánh giá test sau cùng.

Ví dụ cấu hình cơ bản:

```python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

model = make_pipeline(
    StandardScaler(),
    SVC(
        kernel="rbf",
        C=1.0,
        gamma="scale",
    ),
)
```

Khi gọi fit, StandardScaler học mean/std từ dữ liệu train, sau đó SVC học ranh giới trên dữ liệu đã scale. Khi gọi predict, pipeline áp dụng đúng scaler đã fit trước khi dự đoán.

### 7.1. Kết hợp imputation

Nếu dữ liệu có giá trị thiếu, đặt imputer trước scaler:

```python
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

model = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    SVC(kernel="rbf", C=1.0, gamma="scale"),
)
```

Median cũng phải được học từ train trong từng fold. Không điền thiếu bằng median tính trên toàn bộ dataset trước khi chia.

### 7.2. Dữ liệu hỗn hợp

Với cột số và cột phân loại, có thể dùng ColumnTransformer. Cần cân nhắc scale nhóm số, mã hóa nhóm phân loại và ảnh hưởng của category hiếm lên khoảng cách. Không tự động áp dụng StandardScaler cho mọi cột one-hot mà không xem weighting.

```python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.svm import SVC

numeric_features = ["age", "study_minutes", "quiz_score"]
categorical_features = ["course_type", "device_type"]

numeric_pipeline = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
)

categorical_pipeline = make_pipeline(
    SimpleImputer(strategy="most_frequent"),
    OneHotEncoder(handle_unknown="ignore"),
)

preprocessor = ColumnTransformer(
    transformers=[
        ("numeric", numeric_pipeline, numeric_features),
        ("categorical", categorical_pipeline, categorical_features),
    ]
)

svm_pipeline = make_pipeline(
    preprocessor,
    SVC(kernel="rbf", C=1.0, gamma="scale"),
)
```

## 8. Tìm C và gamma bằng cross-validation

Vì C và gamma tương tác, không nên chỉnh từng tham số dựa trên một lần đoán. Có thể dùng GridSearchCV trên lưới log-spaced để so sánh các cặp cấu hình.

### 8.1. Chọn metric

Metric phải phản ánh chi phí sai:

- Accuracy có thể phù hợp nếu các lớp cân bằng và lỗi hai phía có chi phí tương tự.
- Balanced accuracy hoặc macro F1 hữu ích hơn khi lớp mất cân bằng.
- Precision/recall theo lớp cần được xem nếu một loại lỗi đặc biệt tốn kém.
- Confusion matrix cho biết lớp nào bị nhầm với lớp nào.

SVC mặc định tối ưu margin, không tự tối ưu trực tiếp balanced accuracy hoặc F1. Metric trong GridSearchCV dùng để chọn cấu hình theo validation.

### 8.2. GridSearchCV với Pipeline

Ví dụ dưới dùng dữ liệu hai chiều tổng hợp để dễ hình dung hiệu ứng ranh giới. Một đặc trưng được nhân lên để mô phỏng khác biệt đơn vị; pipeline sẽ scale nó trong từng fold.

```python
import numpy as np

from sklearn.datasets import make_moons
from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
    GridSearchCV,
    cross_val_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
)

X, y = make_moons(
    n_samples=800,
    noise=0.28,
    random_state=42,
)

# Mô phỏng hai đặc trưng có đơn vị rất khác nhau.
X[:, 1] = X[:, 1] * 100

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=42,
)

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

pipeline = make_pipeline(
    StandardScaler(),
    SVC(kernel="rbf"),
)

# So sánh cùng một cấu hình trước và sau scaling trên cùng folds.
raw_model = SVC(kernel="rbf", C=1.0, gamma="scale")
raw_scores = cross_val_score(
    raw_model, X_train, y_train, cv=cv, scoring="accuracy"
)
scaled_scores = cross_val_score(
    pipeline, X_train, y_train, cv=cv, scoring="accuracy"
)

print("Raw CV accuracy:", raw_scores.mean())
print("Scaled CV accuracy:", scaled_scores.mean())

param_grid = {
    "svc__C": [0.1, 1, 10, 100],
    "svc__gamma": [0.001, 0.01, 0.1, 1, 10],
}

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="accuracy",
    cv=cv,
    n_jobs=-1,
    return_train_score=True,
)

search.fit(X_train, y_train)

print("Best parameters:", search.best_params_)
print("Best CV accuracy:", search.best_score_)
```

### 8.3. Đánh giá test một lần

Sau khi chọn cấu hình bằng CV, đánh giá trên test đã giữ riêng:

```python
best_model = search.best_estimator_
test_predictions = best_model.predict(X_test)

print("Test accuracy:",
      accuracy_score(y_test, test_predictions))
print("Test balanced accuracy:",
      balanced_accuracy_score(y_test, test_predictions))
print(classification_report(y_test, test_predictions))
```

Không tiếp tục đổi C/gamma dựa trên test rồi báo lại điểm test như đánh giá độc lập. Nếu cần chọn lại sau khi xem test, phải dùng một tập đánh giá mới hoặc nested cross-validation.

### 8.4. Xem train score và validation score

GridSearchCV có thể lưu điểm train và validation cho từng cặp C/gamma. So sánh chúng giúp phát hiện cấu hình có train score rất cao nhưng validation score thấp.

```python
import pandas as pd

results = pd.DataFrame(search.cv_results_)
summary = results[
    [
        "param_svc__C",
        "param_svc__gamma",
        "mean_train_score",
        "mean_test_score",
        "std_test_score",
        "rank_test_score",
    ]
].sort_values("rank_test_score")

print(summary.to_string(index=False))
```

Trong bảng cv_results_, mean_test_score là điểm validation trung bình qua các fold, không phải điểm trên tập test holdout. Tên trường này được scikit-learn đặt theo góc nhìn của từng lần fit/cross-validation.

## 9. Quan sát ranh giới quyết định

Với dữ liệu hai chiều, có thể vẽ decision boundary để hiểu C và gamma:

- Vùng có decision function dương được dự đoán thuộc lớp dương.
- Vùng âm được dự đoán thuộc lớp âm.
- Đường mức 0 là ranh giới phân loại.
- Các đường mức gần 0 có thể biểu diễn vùng margin tùy cách vẽ và cấu hình.

Ví dụ code vẽ ranh giới của mô hình đã chọn. Lưới được tạo trong không gian đặc trưng gốc; Pipeline tự scale khi tính decision function:

```python
import matplotlib.pyplot as plt

x_min, x_max = X_train[:, 0].min() - 0.5, X_train[:, 0].max() + 0.5
y_min, y_max = X_train[:, 1].min() - 20, X_train[:, 1].max() + 20

xx, yy = np.meshgrid(
    np.linspace(x_min, x_max, 300),
    np.linspace(y_min, y_max, 300),
)

grid = np.c_[xx.ravel(), yy.ravel()]
decision = best_model.decision_function(grid).reshape(xx.shape)

plt.contourf(
    xx, yy, decision,
    levels=20,
    cmap="coolwarm",
    alpha=0.35,
)
plt.contour(
    xx, yy, decision,
    levels=[-1, 0, 1],
    colors="black",
    linestyles=["--", "-", "--"],
)
plt.scatter(
    X_train[:, 0],
    X_train[:, 1],
    c=y_train,
    cmap="coolwarm",
    edgecolors="black",
    s=20,
)
plt.xlabel("Feature 1")
plt.ylabel("Feature 2 (scaled unit)")
plt.title("RBF SVM decision boundary")
plt.show()
```

Đồ thị giúp quan sát hình dạng, nhưng không thay thế đánh giá trên dữ liệu chưa thấy. Một ranh giới rất ngoằn ngoèo có thể phân loại đúng train mà vẫn dự đoán kém ở test.

## 10. Support vectors và độ phức tạp

Support vectors là các mẫu quan trọng đối với nghiệm SVM. Trong scikit-learn, sau khi fit SVC, có thể xem:

- support_: chỉ số support vectors trong tập dữ liệu fit.
- support_vectors_: tọa độ các support vectors trong không gian đầu vào của estimator SVC.
- n_support_: số support vectors của từng lớp.

Nếu SVC nằm trong Pipeline có StandardScaler, tọa độ support_vectors_ thuộc không gian đã scale ở bước đưa vào SVC, không phải đơn vị gốc.

### 10.1. Số support vectors có nói lên độ phức tạp không?

Số support vectors cung cấp một góc nhìn về các điểm đang ràng buộc nghiệm, nhưng không phải thước đo duy nhất hoặc đầy đủ của độ phức tạp. Một mô hình có nhiều support vectors chưa chắc có ranh giới phức tạp hơn trong mọi trường hợp. Hãy xem cùng C, gamma, train/validation score, độ ổn định và thời gian dự đoán.

### 10.2. Chi phí tính toán

SVC kernel cần tính độ tương đồng giữa các mẫu; chi phí huấn luyện có thể tăng nhanh theo số lượng mẫu và phụ thuộc dữ liệu, kernel, solver và cấu hình. RBF SVC thường phù hợp với dữ liệu vừa phải hơn là hàng triệu mẫu thô. Với dữ liệu rất lớn, có thể cân nhắc LinearSVC, SGDClassifier hoặc phương pháp xấp xỉ kernel tùy bài toán.

Gamma lớn có thể làm nghiệm bám sát dữ liệu hơn, nhưng không đồng nghĩa luôn cần nhiều thời gian dự đoán theo một quy luật đơn giản. Số support vectors và cấu trúc nghiệm ảnh hưởng đến chi phí inference; hãy đo trên kích thước dữ liệu triển khai.

## 11. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không scale trước RBF SVM | Một cột có đơn vị lớn chi phối khoảng cách | Đặt scaler trong Pipeline |
| Fit scaler trên toàn bộ dữ liệu trước CV | Validation/test ảnh hưởng thống kê scale | Fit preprocessing riêng trong từng fold |
| Gamma quá cao | Kernel chỉ phản ứng với vùng rất cục bộ, ranh giới dễ bám nhiễu | Thử gamma thấp hơn và xem validation |
| Gamma quá thấp | Các điểm có ảnh hưởng quá rộng, ranh giới quá trơn | Thử gamma cao hơn trong lưới có giới hạn |
| C quá cao | Phạt mạnh lỗi train, dễ khớp cả nhiễu | Thử giảm C và kiểm tra chênh lệch train/validation |
| C quá thấp | Chấp nhận nhiều vi phạm, có thể underfit | Thử tăng C và xem validation |
| Chỉ chỉnh C mà bỏ qua gamma | Bỏ qua tương tác giữa regularization và độ rộng kernel | Tìm kiếm trên lưới hai chiều |
| Chọn tham số bằng test | Test trở thành dữ liệu điều chỉnh | Dùng CV/validation, test một lần |
| Dùng accuracy với lớp mất cân bằng | Điểm cao nhưng bỏ sót lớp hiếm | Xem balanced accuracy, macro F1, precision/recall |
| Scale one-hot category hiếm máy móc | Category hiếm có thể bị phóng đại trong khoảng cách | Xem weighting và thiết kế preprocessing |
| Không xử lý dữ liệu thiếu | SVC không nhận NaN trực tiếp trong pipeline thông thường | Impute trong Pipeline |
| Dùng random split khi có nhóm/thời gian | Leakage, ước lượng tổng quát hóa sai | Group-aware hoặc time-aware split |
| Đọc số support vectors như độ phức tạp tuyệt đối | Kết luận sai về mô hình | Kết hợp score, boundary, ổn định và chi phí |

## 12. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Tác động của gamma

Hai điểm có bình phương Euclidean distance bằng 2. Tính RBF kernel cho gamma = 0,1 và gamma = 2.

1. Giá trị kernel nào lớn hơn?
2. Điều đó nói gì về phạm vi ảnh hưởng của một điểm?
3. Vì sao kernel value không phải xác suất cùng lớp?

### Bài tập 2 — Tác động của C

Một SVM có nhiều điểm train nằm trong margin và bị phân loại sai.

1. Nếu tăng C, mô hình sẽ phạt các vi phạm margin như thế nào?
2. Vì sao C quá lớn có thể làm validation kém dù train score tăng?
3. Vì sao C nhỏ có thể dẫn đến underfitting?

### Bài tập 3 — Scaling

Một bộ dữ liệu có study_minutes trong khoảng 0–500 và quiz_rate trong khoảng 0–1. Nhóm dùng RBF SVM trực tiếp trên hai cột.

1. Cột nào có khả năng chi phối bình phương khoảng cách?
2. Đề xuất một cách scaling.
3. Vì sao scaler phải được fit trong từng training fold?

### Bài tập 4 — Đọc ma trận C/gamma

Một thí nghiệm cho kết quả giả lập:

| C | Gamma | Train accuracy | CV accuracy |
| ---: | ---: | ---: | ---: |
| 0,1 | 0,01 | 0,78 | 0,76 |
| 1 | 0,1 | 0,90 | 0,87 |
| 100 | 10 | 1,00 | 0,72 |

1. Cấu hình nào có dấu hiệu overfitting rõ nhất?
2. Cấu hình nào có CV accuracy cao nhất trong bảng?
3. Vì sao không chọn cấu hình chỉ dựa vào train accuracy?

### Bài tập 5 — Quy trình đánh giá

Một bộ dữ liệu có nhiều bản ghi cho cùng một học viên; mục tiêu là dự đoán cho học viên mới. Nhóm muốn thử nhiều C, gamma và scaler.

1. Nên chia dữ liệu theo dòng hay theo học viên?
2. Đặt scaler ở đâu trong quy trình GridSearchCV?
3. Nếu chọn scaler và C/gamma bằng inner CV, dùng gì để đánh giá toàn bộ quy trình?
4. Khi nào mới dùng test holdout?

### Gợi ý tự đối chiếu

**Bài 1:** Với gamma 0,1: \(K=e^{-0{,}2}\approx0{,}819\). Với gamma 2: \(K=e^{-4}\approx0{,}0183\). Gamma lớn làm độ tương đồng giảm nhanh hơn theo khoảng cách. Kernel là độ tương đồng theo hàm đã định nghĩa, không phải xác suất nhãn.

**Bài 2:** C lớn tăng mức phạt cho các vi phạm margin, nên mô hình có xu hướng cố phân loại đúng train hơn. Nếu dữ liệu nhiễu, nó có thể khớp cả nhiễu và giảm khả năng khái quát hóa. C nhỏ cho phép nhiều vi phạm và có thể tạo ranh giới quá đơn giản.

**Bài 3:** study_minutes có phạm vi số học lớn hơn và có thể chi phối khoảng cách. Có thể bắt đầu bằng StandardScaler, hoặc RobustScaler nếu có outlier. Fit scaler trong từng training fold để thống kê validation không lọt vào preprocessing.

**Bài 4:** C=100, gamma=10 có train accuracy 1,00 nhưng CV accuracy 0,72, dấu hiệu overfitting rõ nhất. C=1, gamma=0,1 có CV accuracy cao nhất là 0,87. Train accuracy chỉ đo mức khớp dữ liệu đã học, không cho biết hiệu quả trên mẫu mới.

**Bài 5:** Chia theo student_id để học viên không xuất hiện ở cả train và test. Đặt scaler trong Pipeline trước SVC để GridSearchCV fit riêng trong mỗi fold. Dùng outer CV/nested CV hoặc test holdout độc lập để đánh giá cuối. Test chỉ dùng sau khi đã khóa quy trình lựa chọn.

## 13. Ghi nhớ

Khi dùng RBF SVM, hãy suy nghĩ theo thứ tự:

1. **Scaling:** các cột số có cùng thang đo hợp lý chưa? Có ngoại lệ, category hiếm hoặc sparse data không?
2. **Gamma:** mỗi điểm ảnh hưởng đến vùng rộng hay hẹp? Ranh giới có quá trơn hoặc quá ngoằn ngoèo không?
3. **C:** mô hình phạt lỗi train mạnh đến đâu? Nó đang ưu tiên margin hay cố khớp từng điểm?
4. **Tương tác C–gamma:** thử các cặp cấu hình, không chọn từng tham số tách rời.
5. **Validation:** train score và validation score có chênh lệch lớn không? Kết quả có ổn định giữa folds không?
6. **Khái quát hóa:** chia theo nhóm/thời gian đúng mục tiêu và giữ test độc lập.
7. **Vận hành:** xem số support vectors, chi phí inference, độ trễ và khả năng giải thích.

Gamma quyết định phạm vi ảnh hưởng của kernel, C điều chỉnh mức phạt vi phạm margin, còn scaling quyết định hình học của khoảng cách đầu vào. Khi ba yếu tố được đặt trong cùng một Pipeline và lựa chọn bằng cross-validation phù hợp, SVM có cơ hội tạo ranh giới đủ linh hoạt để học cấu trúc thật mà vẫn khái quát hóa trên dữ liệu mới.
