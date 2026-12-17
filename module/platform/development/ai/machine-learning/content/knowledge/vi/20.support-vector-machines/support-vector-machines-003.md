# Kernel trick với linear, polynomial và RBF kernel

Máy vector hỗ trợ (*Support Vector Machine – SVM*) tìm một ranh giới phân loại có biên (*margin*) lớn giữa các lớp. Khi dữ liệu không thể tách tốt bằng một đường thẳng hoặc siêu phẳng trong không gian đặc trưng ban đầu, ta có thể dùng **kernel trick** để mô hình biểu diễn quan hệ phi tuyến mà không cần tạo tường minh toàn bộ đặc trưng ở không gian mới. Ba kernel thường gặp là **linear**, **polynomial** và **Radial Basis Function (RBF)**.

Bài học thuộc chương **Máy vector hỗ trợ** của module **AI_MACHINE_LEARNING**. Nội dung đi từ bài toán tối ưu SVM và dạng dual đến ý tưởng hàm kernel, sau đó so sánh công thức, hình dạng và tham số của từng kernel. Ta cũng sẽ thực hành bằng scikit-learn, chuẩn hóa dữ liệu đúng cách, tìm siêu tham số bằng cross-validation và kiểm tra ranh giới quyết định trên dữ liệu chưa thấy.

Các điểm dữ liệu và kết quả minh họa trong bài là **dữ liệu giả lập phục vụ học tập**, không đại diện cho một ứng dụng thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao SVM có thể dùng kernel để tạo ranh giới phi tuyến.
2. Mô tả feature map \(\phi(x)\), tích vô hướng trong không gian mới và điều kiện một kernel hợp lệ.
3. Viết và diễn giải linear, polynomial và RBF kernel.
4. Hiểu vai trò của \(C\), \(\gamma\), degree và coef0, bao gồm tương tác giữa \(C\) và \(\gamma\).
5. Phân biệt kernel trick với việc tạo tường minh các đặc trưng mở rộng.
6. Huấn luyện SVM với Pipeline, StandardScaler và GridSearchCV mà không rò rỉ thông tin.
7. Đánh giá mô hình bằng metric, cross-validation và kiểm tra ranh giới trên dữ liệu chưa thấy.

## 1. Vì sao SVM cần kernel?

### 1.1. Siêu phẳng tuyến tính

Với vector đặc trưng \(x\in\mathbb R^d\), một bộ phân loại tuyến tính có ranh giới:

\[
w^\mathsf T x+b=0.
\]

SVM tuyến tính tìm siêu phẳng phân tách hai lớp với biên lớn nhất, tức tối đa hóa khoảng cách từ ranh giới đến các điểm gần nhất của hai lớp. Các điểm nằm gần biên hoặc vi phạm biên được gọi là **support vectors**; chúng có vai trò quyết định vị trí ranh giới.

Nếu dữ liệu gần tuyến tính, linear SVM thường là lựa chọn đơn giản, dễ huấn luyện và ít tham số. Nhưng nếu các lớp có cấu trúc cong, vòng tròn lồng nhau hoặc tương tác phi tuyến, một siêu phẳng trong không gian ban đầu có thể không đủ.

### 1.2. Mở rộng không gian đặc trưng

Một ý tưởng là biến đổi đầu vào qua ánh xạ:

\[
\phi:\mathbb R^d\rightarrow\mathcal H,
\]

trong đó \(\mathcal H\) là một không gian đặc trưng mới, có thể có số chiều lớn hơn hoặc thậm chí vô hạn. Sau biến đổi, ta tìm một siêu phẳng tuyến tính trong không gian \(\mathcal H\):

\[
w^\mathsf T\phi(x)+b=0.
\]

Ranh giới tuyến tính trong không gian mới có thể tương ứng với một đường cong hoặc mặt cong khi nhìn trong không gian đầu vào ban đầu.

Ví dụ với dữ liệu hai chiều \((x_1,x_2)\), một phép mở rộng có thể thêm \(x_1^2\), \(x_2^2\), \(x_1x_2\). Một mặt phẳng trong không gian có các đặc trưng mới này có thể tạo ranh giới bậc hai trong không gian ban đầu.

Tuy nhiên, nếu phải tạo và lưu hàng triệu hoặc vô hạn đặc trưng mới một cách tường minh, chi phí có thể rất lớn. Kernel trick cho phép tính trực tiếp tích vô hướng giữa hai vector sau biến đổi mà không cần tạo \(\phi(x)\) đầy đủ.

## 2. Từ primal đến dual: nơi kernel xuất hiện

### 2.1. Soft-margin SVM

Với dữ liệu huấn luyện \((x_i,y_i)\), \(y_i\in\{-1,+1\}\), soft-margin SVM giải bài toán:

\[
\min_{w,b,\xi}
\frac12\lVert w\rVert^2+C\sum_{i=1}^{n}\xi_i
\]

với ràng buộc:

\[
y_i(w^\mathsf T x_i+b)\ge1-\xi_i,\qquad
\xi_i\ge0.
\]

Trong đó:

- \(\lVert w\rVert^2\) điều khiển độ phức tạp của siêu phẳng và biên.
- \(\xi_i\) là biến slack cho phép một số điểm nằm trong biên hoặc bị phân loại sai.
- \(C>0\) điều chỉnh mức phạt tổng slack so với độ rộng biên.

Với \(C\) lớn, mô hình phạt lỗi huấn luyện mạnh hơn và có xu hướng cố gắng phân loại đúng các điểm train, có thể tạo ranh giới phức tạp hơn. Với \(C\) nhỏ, mô hình chấp nhận nhiều vi phạm biên hơn để giữ biên rộng và regularization mạnh hơn.

### 2.2. Dạng dual chỉ cần tích vô hướng

Sau khi lập Lagrangian và chuyển sang bài toán đối ngẫu, ta thu được:

\[
\max_{\alpha}
\sum_{i=1}^{n}\alpha_i
-\frac12\sum_{i=1}^{n}\sum_{j=1}^{n}
\alpha_i\alpha_jy_iy_j(x_i^\mathsf T x_j)
\]

với:

\[
0\le\alpha_i\le C,\qquad
\sum_{i=1}^{n}\alpha_i y_i=0.
\]

Điểm đáng chú ý là dữ liệu chỉ xuất hiện trong tích vô hướng \(x_i^\mathsf T x_j\), không cần xuất hiện riêng lẻ trong một phép biến đổi khác. Vector trọng số tối ưu có thể biểu diễn:

\[
w=\sum_{i=1}^{n}\alpha_i y_i x_i.
\]

Chỉ những điểm có \(\alpha_i>0\) mới đóng góp vào ranh giới; chúng là support vectors.

### 2.3. Thay tích vô hướng bằng kernel

Nếu ánh xạ sang không gian \(\mathcal H\), tích vô hướng mới là:

\[
\phi(x_i)^\mathsf T\phi(x_j).
\]

Ta định nghĩa hàm kernel:

\[
\boxed{K(x_i,x_j)=\phi(x_i)^\mathsf T\phi(x_j).}
\]

Khi thay mọi tích vô hướng trong bài toán dual bằng \(K(x_i,x_j)\), ta không cần tính tường minh \(\phi(x)\). Đây là **kernel trick**.

Hàm quyết định của SVM kernel:

\[
f(x)=\sum_{i=1}^{n}\alpha_i y_i K(x_i,x)+b.
\]

Nhãn dự đoán thường là dấu của \(f(x)\); với SVC, xác suất không mặc định được cung cấp nếu chưa bật bước calibration phù hợp.

## 3. Thế nào là một kernel hợp lệ?

### 3.1. Kernel phải tạo ma trận Gram dương bán xác định

Với tập điểm \(x_1,\ldots,x_n\), ma trận Gram:

\[
G_{ij}=K(x_i,x_j).
\]

Một kernel hợp lệ theo định lý Mercer trong bối cảnh thông dụng phải tạo ma trận Gram **đối xứng và dương bán xác định** với mọi tập hữu hạn điểm:

\[
c^\mathsf T Gc\ge0
\quad\text{với mọi }c\in\mathbb R^n.
\]

Điều này bảo đảm có thể xem \(K\) như tích vô hướng trong một không gian đặc trưng nào đó (với các điều kiện kỹ thuật thích hợp). Không phải hàm đo độ giống nhau bất kỳ nào cũng là kernel hợp lệ.

### 3.2. Vì sao điều kiện này quan trọng?

SVM dual là bài toán tối ưu lồi khi kernel tạo ma trận Gram dương bán xác định. Nếu tự thiết kế một hàm similarity không thỏa điều kiện, ta có thể làm mất bảo đảm lồi và khiến thuật toán không còn hành vi như SVM kernel chuẩn.

Các kernel linear, polynomial và RBF là những lựa chọn phổ biến có tính chất hợp lệ khi dùng đúng miền tham số. Với công thức polynomial ở phần sau, điều kiện đủ quen thuộc là `degree` là số nguyên dương, `gamma >= 0` và `coef0 >= 0`. Khi tự tạo kernel, nên kiểm tra tính đối xứng, tính dương bán xác định trên các tập dữ liệu đại diện và điều kiện toán học của hàm.

## 4. Linear kernel

### 4.1. Công thức

\[
\boxed{K(x,z)=x^\mathsf T z.}
\]

Linear kernel chính là tích vô hướng trong không gian đặc trưng ban đầu, tương ứng với ánh xạ đồng nhất \(\phi(x)=x\). Do đó, nó không tạo thêm quan hệ phi tuyến.

### 4.2. Khi nào dùng?

- Số đặc trưng lớn, dữ liệu thưa như bag-of-words hoặc TF-IDF.
- Số mẫu lớn và muốn mô hình tương đối nhanh.
- Quan hệ giữa đặc trưng và nhãn gần tuyến tính hoặc cần baseline dễ hiểu.
- Muốn giảm rủi ro overfit do kernel quá linh hoạt.

### 4.3. Cách diễn giải

Linear SVM học một siêu phẳng trong không gian đầu vào. Nếu các biến đã được chuẩn hóa, độ lớn hệ số có thể hỗ trợ việc hiểu đóng góp tương đối, nhưng dấu và độ lớn vẫn phụ thuộc tương quan giữa đặc trưng, scale và regularization.

Linear kernel thường ít tốn bộ nhớ hơn kernel phi tuyến vì không nhất thiết phải lưu ma trận Gram đầy đủ. Tuy nhiên, chi phí thực tế phụ thuộc thuật toán và thư viện; với dữ liệu rất lớn, có thể cân nhắc LinearSVC hoặc SGDClassifier thay vì SVC kernel tổng quát.

## 5. Polynomial kernel

### 5.1. Công thức

\[
\boxed{
K(x,z)=(\gamma x^\mathsf T z+r)^d,
}
\]

trong đó:

- \(d\) (degree) là bậc đa thức, thường là số nguyên dương.
- \(\gamma\) (gamma) điều chỉnh scale của tích vô hướng.
- \(r\) (coef0) là hằng số độc lập (*independent term*).

Trong scikit-learn, tham số tương ứng là `kernel="poly"`, `degree`, `gamma` và `coef0`.

### 5.2. Kernel này biểu diễn điều gì?

Với dữ liệu hai chiều và kernel bậc 2, khai triển:

\[
(\gamma x^\mathsf T z+r)^2
=\gamma^2(x^\mathsf T z)^2
+2\gamma r(x^\mathsf T z)+r^2.
\]

Thành phần \((x^\mathsf T z)^2\) chứa các tích bậc hai như \(x_1^2\), \(x_1x_2\), \(x_2^2\). Kernel bậc cao hơn cho phép biểu diễn tương tác và cấu trúc đa thức phức tạp hơn.

Kernel polynomial có thể phù hợp khi kiến thức miền gợi ý quan hệ tương tác bậc thấp. Tăng degree làm biểu diễn linh hoạt hơn nhưng cũng có thể làm mô hình nhạy với scale và overfit.

### 5.3. Vai trò của gamma và coef0

- gamma lớn làm thành phần tích vô hướng có ảnh hưởng mạnh hơn trước khi nâng lũy thừa.
- coef0 điều chỉnh ảnh hưởng của các thành phần bậc thấp so với thành phần bậc cao.
- degree quyết định bậc đa thức.

Không nên diễn giải một tham số riêng lẻ mà bỏ qua scale dữ liệu và các tham số còn lại. Khi đầu vào chưa chuẩn hóa, tích vô hướng có thể rất lớn khiến lũy thừa bậc cao gây giá trị kernel cực đoan.

## 6. RBF kernel

### 6.1. Công thức Gaussian/Radial Basis Function

\[
\boxed{
K(x,z)=\exp(-\gamma\lVert x-z\rVert^2),
\qquad\gamma>0.
}
\]

RBF kernel còn được gọi là Gaussian kernel. Nó đo độ gần nhau theo khoảng cách Euclid:

- Nếu \(x=z\), \(K(x,z)=1\).
- Khi khoảng cách tăng, giá trị kernel giảm về gần 0.
- Kernel chỉ phụ thuộc khoảng cách giữa hai điểm, không phụ thuộc hướng trong không gian đầu vào.

RBF tương ứng với một ánh xạ vào không gian đặc trưng có số chiều vô hạn (trong miền Euclid thông dụng), nhưng ta vẫn chỉ cần tính hàm mũ của khoảng cách bình phương.

### 6.2. Vai trò của gamma

`gamma` điều chỉnh phạm vi ảnh hưởng của mỗi điểm:

- **Gamma nhỏ:** kernel thay đổi chậm theo khoảng cách; mỗi điểm có ảnh hưởng trên vùng rộng, ranh giới thường trơn hơn.
- **Gamma lớn:** kernel giảm nhanh khi điểm cách xa; ảnh hưởng tập trung quanh các điểm train, ranh giới có thể uốn lượn mạnh và overfit.

Trong scikit-learn, `gamma="scale"` là giá trị mặc định thường dùng cho SVC: \(1/(n_{\text{features}}\cdot\operatorname{Var}(X))\), với variance được tính trên đầu vào theo cách triển khai của thư viện. `gamma="auto"` dùng \(1/n_{\text{features}}\). Khi dữ liệu được chuẩn hóa, scale của gamma dễ kiểm soát hơn.

### 6.3. Hình dung bằng khoảng cách

Với \(\gamma=0{,}5\):

- Nếu \(\lVert x-z\rVert^2=0\), \(K=1\).
- Nếu \(\lVert x-z\rVert^2=1\), \(K=e^{-0{,}5}\approx0{,}607\).
- Nếu \(\lVert x-z\rVert^2=4\), \(K=e^{-2}\approx0{,}135\).
- Nếu \(\lVert x-z\rVert^2=9\), \(K=e^{-4{,}5}\approx0{,}011\).

Khi gamma tăng, với cùng khoảng cách khác 0, kernel nhỏ hơn. Vì vậy, scale của đặc trưng có ảnh hưởng rất lớn đến RBF.

## 7. So sánh ba kernel và tương tác siêu tham số

### 7.1. Bảng so sánh

| Đặc điểm | Linear | Polynomial | RBF |
| --- | --- | --- | --- |
| Công thức | \(x^\mathsf Tz\) | \((\gamma x^\mathsf Tz+r)^d\) | \(e^{-\gamma\lVert x-z\rVert^2}\) |
| Biểu diễn | Tuyến tính trong đầu vào | Tương tác đa thức đến bậc \(d\) | Phi tuyến linh hoạt, không gian đặc trưng vô hạn |
| Tham số chính | \(C\) | \(C,\gamma,r,d\) | \(C,\gamma\) |
| Phù hợp | Nhiều chiều, dữ liệu thưa, baseline tuyến tính | Quan hệ tương tác đa thức có cấu trúc | Quan hệ phi tuyến chưa biết dạng |
| Rủi ro | Bỏ sót cấu trúc phi tuyến | Nhạy với degree và scale | Overfit khi gamma quá lớn; underfit khi gamma quá nhỏ |
| Chi phí điển hình | Thường nhẹ hơn | Kernel matrix và tính toán lũy thừa | Kernel matrix và tính khoảng cách |

### 7.2. \(C\) và gamma cùng quyết định độ linh hoạt

Với RBF:

- \(C\) lớn: phạt lỗi train mạnh, mô hình cố gắng giảm vi phạm biên.
- \(\gamma\) lớn: vùng ảnh hưởng của mỗi support vector hẹp hơn, ranh giới có thể phức tạp.
- \(C\) nhỏ: regularization mạnh hơn, chấp nhận nhiều lỗi/vi phạm biên.
- \(\gamma\) nhỏ: mỗi điểm ảnh hưởng rộng, mô hình có thể quá trơn.

Hai tham số tương tác. Một gamma lớn kết hợp C lớn thường tạo ranh giới rất linh hoạt và có thể overfit; gamma nhỏ và C nhỏ có thể underfit. Không nên chọn C hoặc gamma riêng rẽ mà bỏ qua tham số còn lại.

### 7.3. Lưới tìm kiếm thực dụng

Một quy trình thường dùng:

1. Chuẩn hóa dữ liệu trong pipeline.
2. Dùng log-scale cho C, gamma, vì các giá trị hữu ích có thể cách nhau nhiều bậc độ lớn.
3. Thử linear làm baseline.
4. Thử polynomial với một số degree nhỏ, cùng các giá trị gamma/coef0 hợp lý.
5. Thử RBF với lưới C và gamma.
6. Chọn theo cross-validation, sau đó đánh giá test một lần.

Không có lưới tham số đúng cho mọi dataset. Nên bắt đầu từ miền hợp lý, xem kết quả và mở rộng nếu nghiệm tốt nằm sát biên lưới.

## 8. Thực hành Python: so sánh linear, polynomial và RBF

Ví dụ sử dụng NumPy, Matplotlib và scikit-learn. Cài đặt:

```bash
pip install numpy matplotlib scikit-learn
```

### 8.1. Tạo dữ liệu phi tuyến và chia tập

Ta dùng `make_circles`: lớp này nằm thành vòng tròn quanh lớp kia, nên không thể phân tách tốt bằng một đường thẳng trong không gian hai chiều ban đầu.

```python
import numpy as np
import matplotlib.pyplot as plt

from sklearn.datasets import make_circles
from sklearn.model_selection import train_test_split, StratifiedKFold, GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score

X, y = make_circles(
    n_samples=1400,
    factor=0.42,
    noise=0.12,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.25,
    stratify=y, random_state=42
)

plt.figure(figsize=(6, 5))
plt.scatter(X_train[:, 0], X_train[:, 1], c=y_train, s=18, alpha=0.7)
plt.xlabel("x1")
plt.ylabel("x2")
plt.title("Dữ liệu make_circles (train)")
plt.tight_layout()
plt.show()
```

Việc chia train/test được thực hiện trước khi fit scaler hoặc mô hình. Vì ví dụ có một dòng độc lập cho mỗi điểm, stratified split phù hợp. Với dữ liệu có nhiều quan sát cùng một thực thể hoặc dữ liệu theo thời gian, phải thay cách chia bằng group/time split.

### 8.2. Tạo Pipeline cho từng kernel

```python
def make_svm(kernel, **kernel_params):
    return Pipeline([
        ("scale", StandardScaler()),
        ("svc", SVC(
            kernel=kernel,
            C=1.0,
            **kernel_params
        )),
    ])


models = {
    "linear": make_svm("linear"),
    "polynomial": make_svm(
        "poly", degree=3, gamma="scale", coef0=1.0
    ),
    "rbf": make_svm("rbf", gamma="scale"),
}
```

StandardScaler nằm trong Pipeline để mỗi lần fit chỉ học trung bình và độ lệch chuẩn từ phần train của fold. Với RBF và polynomial, bước này đặc biệt quan trọng vì khoảng cách và tích vô hướng phụ thuộc scale.

### 8.3. So sánh bằng cùng các fold

```python
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=7)
same_splits = list(cv.split(X_train, y_train))

cv_rows = {}
for name, pipeline in models.items():
    fold_scores = []
    for fit_idx, valid_idx in same_splits:
        X_fit, X_valid = X_train[fit_idx], X_train[valid_idx]
        y_fit, y_valid = y_train[fit_idx], y_train[valid_idx]

        pipeline.fit(X_fit, y_fit)
        score = pipeline.decision_function(X_valid)
        prediction = pipeline.predict(X_valid)
        fold_scores.append({
            "accuracy": accuracy_score(y_valid, prediction),
            "f1": f1_score(y_valid, prediction),
            "roc_auc": roc_auc_score(y_valid, score),
        })

    cv_rows[name] = {
        metric: np.mean([row[metric] for row in fold_scores])
        for metric in ("accuracy", "f1", "roc_auc")
    }

print("Cross-validation on training data:")
for name, row in cv_rows.items():
    print(name, {k: round(v, 4) for k, v in row.items()})
```

Ba kernel dùng cùng danh sách fold. `decision_function` tạo điểm xếp hạng để tính ROC-AUC; `predict` dùng quy tắc phân lớp mặc định của SVC. Kết quả CV dùng để so sánh ban đầu, chưa phải kết quả test cuối.

### 8.4. Tuning C và gamma cho RBF

```python
rbf_pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("svc", SVC(kernel="rbf")),
])

param_grid = {
    "svc__C": [0.1, 1, 10, 100],
    "svc__gamma": [0.001, 0.01, 0.1, 1, "scale"],
}

search = GridSearchCV(
    estimator=rbf_pipeline,
    param_grid=param_grid,
    scoring="roc_auc",
    cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=11),
    n_jobs=-1,
    refit=True,
)
search.fit(X_train, y_train)

print("Best parameters:", search.best_params_)
print("Best mean CV ROC-AUC:", round(search.best_score_, 4))
```

GridSearchCV fit scaler bên trong từng fold nhờ Pipeline. Nếu thử nhiều kernel và chọn kernel có điểm CV cao nhất, CV đó đã tham gia lựa chọn; để có ước lượng ít thiên lệch hơn cho toàn bộ quy trình chọn kernel/siêu tham số, dùng nested CV hoặc một validation ngoài riêng. Test vẫn được giữ đến cuối.

### 8.5. Đánh giá test và trực quan hóa ranh giới

Sau khi khóa mô hình RBF từ quy trình phát triển, dùng test để đánh giá:

```python
best_model = search.best_estimator_
test_score = best_model.decision_function(X_test)
test_prediction = best_model.predict(X_test)

print("Test accuracy:", round(
    accuracy_score(y_test, test_prediction), 4
))
print("Test F1:", round(
    f1_score(y_test, test_prediction), 4
))
print("Test ROC-AUC:", round(
    roc_auc_score(y_test, test_score), 4
))
```

Để vẽ ranh giới, tạo lưới điểm trong mặt phẳng và tính decision score:

```python
x_min, x_max = X[:, 0].min() - 0.4, X[:, 0].max() + 0.4
y_min, y_max = X[:, 1].min() - 0.4, X[:, 1].max() + 0.4
xx, yy = np.meshgrid(
    np.linspace(x_min, x_max, 300),
    np.linspace(y_min, y_max, 300)
)
grid = np.c_[xx.ravel(), yy.ravel()]
decision = best_model.decision_function(grid).reshape(xx.shape)

plt.figure(figsize=(7, 5.5))
plt.contourf(
    xx, yy, decision,
    levels=[-10, 0, 10],
    alpha=0.18
)
plt.contour(
    xx, yy, decision,
    levels=[-1, 0, 1],
    linestyles=["dashed", "solid", "dashed"]
)
plt.scatter(
    X_train[:, 0], X_train[:, 1],
    c=y_train, s=16, alpha=0.65
)
plt.xlabel("x1")
plt.ylabel("x2")
plt.title("Ranh giới quyết định của RBF SVM")
plt.tight_layout()
plt.show()
```

Đường decision score bằng 0 là ranh giới phân lớp mặc định. Hai đường ±1 biểu diễn các mức biên trong thang decision score của SVM. Đây không phải xác suất; SVC không tự động hiệu chuẩn decision score thành xác suất.

## 9. Những điểm cần lưu ý khi dùng kernel

### 9.1. Chuẩn hóa gần như luôn quan trọng

Giả sử một đặc trưng là thu nhập tính bằng triệu đồng (có thể lên đến hàng trăm), còn một đặc trưng là tỷ lệ trong khoảng 0–1. Khoảng cách Euclid sẽ bị đặc trưng thu nhập chi phối nếu không scale. RBF khi đó có thể gần như bỏ qua tỷ lệ.

Hãy đặt scaler trong Pipeline và fit trên train/fold. Không fit scaler trên toàn bộ dữ liệu trước cross-validation hoặc trước khi tách test.

### 9.2. Kernel matrix và chi phí

Kernel SVM thường cần tính các giá trị \(K(x_i,x_j)\) giữa nhiều cặp điểm. Ma trận Gram có kích thước \(n\times n\), nên bộ nhớ tăng theo \(O(n^2)\); thời gian huấn luyện phụ thuộc solver, số support vector, cấu trúc dữ liệu và tham số. Với số mẫu rất lớn, SVC kernel có thể không phù hợp.

Các lựa chọn khi dữ liệu lớn:

- Linear SVM hoặc LinearSVC nếu ranh giới tuyến tính đủ tốt.
- SGDClassifier với hinge loss cho huấn luyện gia tăng hoặc dữ liệu lớn.
- Kernel approximation như Nyström hoặc Random Fourier Features, sau đó dùng mô hình tuyến tính.
- Giảm số mẫu bằng chiến lược có căn cứ, không loại mẫu tùy tiện làm sai phân phối.

### 9.3. SVC không trực tiếp cho xác suất mặc định

`decision_function` trả điểm có dấu, không phải xác suất. Nếu cần xác suất để ra quyết định theo chi phí hoặc dùng downstream, có thể dùng calibration (ví dụ CalibratedClassifierCV) với quy trình cross-validation phù hợp. Calibration phải được fit mà không dùng nhãn test; cần kiểm tra reliability curve, Brier score hoặc log loss.

### 9.4. Nhiều lớp

SVC hỗ trợ phân loại nhiều lớp theo chiến lược one-vs-one trong triển khai scikit-learn. Kernel trick vẫn áp dụng cho mỗi bài toán nhị phân thành phần. Khi đánh giá, cần chọn metric macro/weighted phù hợp và xem nhầm lẫn giữa từng lớp; không giả định ranh giới nhiều lớp là một siêu phẳng duy nhất.

### 9.5. Đặc trưng thiếu, category và dữ liệu thưa

SVC yêu cầu đầu vào số và không chấp nhận NaN trực tiếp trong pipeline chuẩn. Cần impute trong Pipeline. Biến phân loại phải được mã hóa phù hợp (ví dụ OneHotEncoder); với kernel RBF, số chiều và scale sau mã hóa ảnh hưởng khoảng cách. Nếu số chiều rất lớn và dữ liệu thưa, linear kernel thường là baseline đáng thử trước.

## 10. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Nghĩ kernel trick tự động làm dữ liệu phân loại hoàn hảo | Kernel chỉ tạo biểu diễn; mô hình vẫn có lỗi và phụ thuộc tham số. | Đánh giá bằng CV và dữ liệu test. |
| Dùng RBF mà không chuẩn hóa | Đặc trưng scale lớn chi phối khoảng cách. | Dùng StandardScaler trong Pipeline. |
| Chọn gamma rất lớn chỉ vì train score cao | Ranh giới uốn quanh điểm train, dễ overfit. | Chọn C/gamma bằng CV và kiểm tra test. |
| Tuning C mà cố định gamma tùy tiện | Bỏ qua tương tác độ rộng biên và phạm vi kernel. | Tìm kiếm trên lưới C–gamma. |
| Tạo scaler hoặc feature selector trước khi CV | Validation ảnh hưởng bước tiền xử lý. | Đặt toàn bộ bước học tham số trong Pipeline. |
| Dùng test để chọn kernel | Test không còn là đánh giá độc lập. | Chọn bằng validation/nested CV; test cuối một lần. |
| Xem decision score là xác suất | Điểm SVM không nằm trong thang xác suất đã hiệu chuẩn. | Calibration nếu thực sự cần xác suất. |
| Dùng kernel SVM với hàng triệu mẫu mà không đo chi phí | Kernel matrix và solver có thể quá tốn RAM/thời gian. | Benchmark; cân nhắc linear hoặc kernel approximation. |
| Tự tạo hàm similarity bất kỳ | Ma trận Gram có thể không dương bán xác định. | Dùng kernel hợp lệ hoặc kiểm tra điều kiện toán học. |

## 11. Bài tập tự luyện

### Đề bài

**Bài 1 — Ý tưởng kernel trick.** Vì sao SVM dual có thể dùng kernel mà không cần tạo tường minh vector \(\phi(x)\)? Hãy viết công thức kernel theo feature map.

**Bài 2 — Linear kernel.** Với \(x=(1,2)\), \(z=(3,4)\), tính linear kernel \(K(x,z)\).

**Bài 3 — Polynomial kernel.** Cho \(x^\mathsf Tz=2\), \(\gamma=0{,}5\), \(coef0=1\), \(degree=2\). Tính \(K(x,z)\).

**Bài 4 — RBF kernel.** Cho \(\lVert x-z\rVert^2=4\), \(\gamma=0{,}5\). Tính kernel value xấp xỉ. Nếu gamma tăng gấp đôi, giá trị thay đổi thế nào?

**Bài 5 — Chọn gamma.** Một RBF SVM có train accuracy gần 100% nhưng validation thấp. Gamma đang rất lớn. Hãy giải thích hiện tượng và đề xuất cách điều chỉnh.

**Bài 6 — Vai trò C.** Với cùng gamma, điều gì thường xảy ra khi giảm C? Vì sao không thể nói giảm C luôn cải thiện mô hình?

**Bài 7 — Kernel matrix.** Với 5.000 mẫu, ma trận Gram đầy đủ có bao nhiêu phần tử? Vì sao bộ nhớ có thể trở thành vấn đề?

**Bài 8 — Chống leakage.** Bạn muốn tìm C và gamma bằng GridSearchCV. Vì sao StandardScaler phải nằm trong Pipeline? Nếu còn chọn đặc trưng, bước đó nên đặt ở đâu?

**Bài 9 — Xác suất.** `SVC.decision_function` trả 2,1. Có thể nói xác suất lớp dương là 91% không? Giải thích.

**Bài 10 — Chọn kernel.** Dữ liệu văn bản TF-IDF có hàng chục nghìn đặc trưng thưa và hàng trăm nghìn mẫu. Bạn sẽ bắt đầu với kernel nào, và vì sao?

### Gợi ý đối chiếu

1. Dạng dual chỉ cần tích vô hướng giữa từng cặp mẫu. Thay \(x_i^\mathsf Tx_j\) bằng \(K(x_i,x_j)=\phi(x_i)^\mathsf T\phi(x_j)\), ta không cần tạo vector \(\phi(x)\) đầy đủ.
2. \(K=1\cdot3+2\cdot4=11\).
3. \(K=(0{,}5\cdot2+1)^2=2^2=4\).
4. \(K=e^{-0{,}5\cdot4}=e^{-2}\approx0{,}1353\). Nếu gamma tăng lên 1, \(K=e^{-4}\approx0{,}0183\), nhỏ hơn vì khoảng cách khác 0 bị phạt mạnh hơn.
5. Gamma lớn làm vùng ảnh hưởng hẹp và ranh giới quá linh hoạt, có thể nhớ dữ liệu train. Thử giảm gamma, điều chỉnh C bằng CV và kiểm tra độ ổn định.
6. C nhỏ hơn tăng mức regularization và cho phép nhiều vi phạm biên hơn; có thể giảm overfit nhưng nếu quá nhỏ sẽ underfit. Cần chọn bằng validation.
7. \(5.000^2=25.000.000\) phần tử. Nếu lưu float64, riêng ma trận dense cần khoảng 200 MB (chưa tính overhead và bản sao); kích thước tăng bình phương theo số mẫu.
8. Scaler học mean/std từ dữ liệu; nếu fit trước CV, validation ảnh hưởng thống kê chuẩn hóa. Đặt scaler và selector bên trong Pipeline để mỗi fold chỉ fit trên fold train.
9. Không. 2,1 là decision score, không phải xác suất. Cần calibration nếu muốn xác suất và phải đánh giá calibration trên dữ liệu phù hợp.
10. Bắt đầu với linear SVM vì dữ liệu rất lớn, thưa và nhiều chiều; kernel phi tuyến có thể tốn ma trận Gram \(O(n^2)\). Sau baseline, cân nhắc kernel approximation nếu có bằng chứng cần phi tuyến.

## Ghi nhớ

- **Kernel trick** thay tích vô hướng trong không gian đặc trưng mới bằng \(K(x,z)=\phi(x)^\mathsf T\phi(z)\), không cần tạo tường minh \(\phi(x)\).
- **Linear kernel** giữ ranh giới tuyến tính; **polynomial kernel** biểu diễn tương tác đa thức; **RBF kernel** biểu diễn quan hệ phi tuyến dựa trên khoảng cách.
- Với RBF, gamma nhỏ tạo ảnh hưởng rộng và ranh giới trơn hơn; gamma lớn tạo ảnh hưởng cục bộ và có thể overfit. \(C\) điều chỉnh đánh đổi giữa biên và lỗi train.
- Chuẩn hóa dữ liệu và tuning C/gamma/degree bên trong Pipeline/CV; giữ test độc lập.
- Kernel SVM có thể tốn \(O(n^2)\) bộ nhớ cho ma trận Gram; với dữ liệu rất lớn, cân nhắc linear SVM hoặc kernel approximation.
- Decision score không phải xác suất; chỉ dùng xác suất sau khi calibration phù hợp và được đánh giá.
