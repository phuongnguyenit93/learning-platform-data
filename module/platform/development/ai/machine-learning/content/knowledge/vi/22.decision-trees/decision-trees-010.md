# So sánh cây với mô hình tuyến tính trên dữ liệu có tương tác phi tuyến

Mô hình tuyến tính và Decision Tree có những giả định khác nhau về cách đặc trưng liên hệ với mục tiêu. Mô hình tuyến tính cộng tính thường mô tả mỗi đặc trưng đóng góp một phần riêng vào dự đoán. Decision Tree chia dữ liệu thành các vùng và có thể đặt những điều kiện khác nhau ở các nhánh khác nhau. Vì vậy, cây có thể biểu diễn tương tác giữa đặc trưng và quan hệ phi tuyến mà một mô hình tuyến tính chỉ dùng các biến gốc khó nắm bắt.

Tuy nhiên, không nên kết luận cây luôn tốt hơn. Một mô hình tuyến tính được bổ sung tích tương tác, bình phương hoặc spline vẫn có thể biểu diễn nhiều quan hệ phi tuyến theo biến đầu vào mà vẫn tuyến tính theo hệ số. Cây lại tạo dự đoán dạng từng vùng, có thể cần nhiều nút để xấp xỉ một bề mặt trơn. Cách đúng là xác định cấu trúc quan hệ có thể có, xây dựng các ứng viên hợp lý, so sánh trên cùng dữ liệu và kiểm tra khả năng khái quát hóa.

Trong module AI_MACHINE_LEARNING, bài học chuyển tình huống dự đoán điểm cuối khóa thành bài toán hồi quy, chuẩn bị dữ liệu và xây dựng đặc trưng tương tác, rồi huấn luyện và so sánh mô hình tuyến tính cộng tính, mô hình tuyến tính có đặc trưng tương tác và Decision Tree. Người học dùng cross-validation để chọn độ phức tạp, phân tích sai số qua phần dư và đánh giá khả năng khái quát hóa trên dữ liệu chưa thấy.

Sau bài học, người học có thể:

1. Phân biệt mô hình tuyến tính cộng tính với mô hình có interaction terms.
2. Giải thích vì sao tích \(x_1x_2\) tạo tương tác giữa hai đặc trưng.
3. Mô tả cách Decision Tree học tương tác qua các phép chia liên tiếp.
4. So sánh khả năng biểu diễn, diễn giải, ngoại suy và độ ổn định của cây với mô hình tuyến tính.
5. Thiết kế thí nghiệm công bằng trên dữ liệu có quan hệ phi tuyến.
6. Dùng scikit-learn để so sánh baseline, Linear Regression, Polynomial Features và DecisionTreeRegressor.
7. Đánh giá bằng MAE, RMSE, \(R^2\), cross-validation và test độc lập.
8. Phân tích phần dư, overfitting, feature importance và giới hạn của kết luận.

## 1. Bài toán: khi tác động của một đặc trưng phụ thuộc đặc trưng khác

Giả sử nền tảng học tập muốn dự đoán điểm cuối khóa từ hai đặc trưng:

- \(x_1\): số phút học mỗi ngày.
- \(x_2\): tỷ lệ bài kiểm tra luyện tập đã hoàn thành.

Một mô hình cộng tính đơn giản có dạng:

\[
\hat y=\beta_0+\beta_1x_1+\beta_2x_2.
\]

Trong mô hình này, mức thay đổi dự đoán khi \(x_1\) tăng một đơn vị là \(\beta_1\), bất kể \(x_2\) đang ở mức nào. Tương tự, tác động dự đoán của \(x_2\) luôn là \(\beta_2\), khi giữ \(x_1\) cố định.

Nhưng trong thực tế, thêm thời gian học có thể mang lại lợi ích khác nhau tùy mức hoàn thành bài luyện tập. Một học viên học lâu nhưng ít làm bài có thể không đạt kết quả tương đương học viên vừa học vừa luyện tập. Khi tác động của \(x_1\) thay đổi theo \(x_2\), ta có **tương tác (interaction)**.

### 1.1. Tương tác trong mô hình tuyến tính

Ta có thể thêm tích hai đặc trưng:

\[
\hat y=\beta_0+\beta_1x_1+\beta_2x_2+\beta_{12}x_1x_2.
\]

Hệ số \(\beta_{12}\) mô tả mức thay đổi của tác động một đặc trưng khi đặc trưng kia thay đổi. Đạo hàm theo \(x_1\):

\[
\frac{\partial \hat y}{\partial x_1}
=\beta_1+\beta_{12}x_2.
\]

Do đó, tác động của \(x_1\) phụ thuộc vào \(x_2\). Mặc dù quan hệ theo biến đầu vào không còn cộng tính, mô hình vẫn **tuyến tính theo các hệ số** \(\beta_0,\beta_1,\beta_2,\beta_{12}\).

### 1.2. Phi tuyến khác với tương tác

Hai khái niệm liên quan nhưng không giống nhau:

- **Tương tác:** tác động của một đặc trưng phụ thuộc giá trị của đặc trưng khác.
- **Phi tuyến:** thay đổi của mục tiêu theo một đặc trưng không được mô tả bằng một đường thẳng trên toàn miền.

Một bài toán có thể có tương tác nhưng từng thành phần vẫn tuyến tính theo hệ số; cũng có thể có quan hệ phi tuyến đơn biến mà không có tương tác. Ví dụ \(x_1^2\) mô tả độ cong theo \(x_1\), còn \(x_1x_2\) mô tả tương tác giữa \(x_1\) và \(x_2\).

## 2. Mô hình tuyến tính: baseline cộng tính và đặc trưng tương tác

### 2.1. Linear Regression cộng tính

Mô hình cơ sở:

\[
\hat y=\beta_0+\sum_{j=1}^{p}\beta_jx_j.
\]

Đây là baseline hữu ích vì dễ fit, dễ diễn giải và có ít bậc tự do hơn một cây sâu. Nếu quan hệ thực gần tuyến tính cộng tính, mô hình này có thể dự đoán tốt và ổn định.

Khi dữ liệu có tương tác mạnh hoặc dạng cong, mô hình cộng tính có thể để lại phần dư có cấu trúc. Nó có thể dự đoán thấp ở một số vùng và cao ở vùng khác dù điểm MAE tổng thể chưa quá lớn.

### 2.2. Thêm interaction term

Với hai đặc trưng, có thể thêm tích \(x_1x_2\):

\[
\hat y=\beta_0+\beta_1x_1+\beta_2x_2+\beta_{12}x_1x_2.
\]

Với nhiều đặc trưng, số tích tương tác có thể tăng nhanh. Nếu có \(p\) đặc trưng, số cặp khác nhau là \(p(p-1)/2\). Việc tạo tất cả tương tác có thể làm mô hình lớn, tăng đa cộng tuyến và overfitting.

Nên tạo tương tác dựa trên giả thuyết hoặc dùng validation để lựa chọn. Không dùng thông tin test để quyết định cần thêm tích nào.

### 2.3. Polynomial Features

PolynomialFeatures có thể tạo:

- Bình phương: \(x_1^2,x_2^2\).
- Tích tương tác: \(x_1x_2\).
- Bậc cao hơn: \(x_1^3,x_1^2x_2,x_1x_2^2,\ldots\).

Ví dụ bậc hai:

\[
\hat y=\beta_0+\beta_1x_1+\beta_2x_2+
\beta_{11}x_1^2+\beta_{12}x_1x_2+\beta_{22}x_2^2.
\]

Đây vẫn là hồi quy tuyến tính theo các hệ số. Polynomial features giúp mô hình mô tả một số tương tác và độ cong mà không cần thay estimator LinearRegression.

### 2.4. Giới hạn của mô hình tuyến tính mở rộng

Mô hình đa thức có thể biểu diễn nhiều quan hệ nhưng:

- Số cột tăng nhanh theo số đặc trưng và bậc.
- Các cột \(x\), \(x^2\), \(x^3\) có thể tương quan mạnh.
- Bậc cao có thể dao động mạnh ở rìa miền dữ liệu.
- Cần lựa chọn bậc và regularization bằng validation.

Một mô hình tuyến tính có đặc trưng tương tác không đồng nghĩa với việc đã mô hình hóa được mọi dạng phi tuyến. Nó chỉ biểu diễn các thành phần đã được tạo ra.

## 3. Decision Tree học tương tác như thế nào?

Decision Tree chia không gian đặc trưng thành các vùng bằng các điều kiện như:

\[
x_1\le t_1,\qquad x_2\le t_2.
\]

Một đường đi có thể hỏi \(x_1\) trước, sau đó hỏi \(x_2\) trong từng nhánh. Như vậy, ngưỡng hoặc kết quả dự đoán theo \(x_2\) có thể khác nhau tùy vùng \(x_1\). Đây là cách cây biểu diễn tương tác bằng các phép chia tuần tự.

Ví dụ:

```mermaid
flowchart TD
    A["x1: thời gian học <= 40?"]
    A -->|Có| B["x2: tỷ lệ bài tập <= 0.3?"]
    A -->|Không| C["x2: tỷ lệ bài tập <= 0.7?"]
    B -->|Có| D["Leaf: dự đoán điểm thấp"]
    B -->|Không| E["Leaf: dự đoán điểm trung bình"]
    C -->|Có| F["Leaf: dự đoán điểm khá"]
    C -->|Không| G["Leaf: dự đoán điểm cao"]
```

Trong cây minh họa, ngưỡng của \(x_2\) ở nhánh trái là 0,3, còn ở nhánh phải là 0,7. Quy tắc dành cho tỷ lệ bài tập thay đổi theo vùng thời gian học. Mô hình tuyến tính cộng tính với hai hệ số cố định không thể tạo chính xác cấu trúc phân vùng này.

### 3.1. Ranh giới dạng từng vùng

DecisionTreeRegressor dự đoán một giá trị cố định trong mỗi leaf, thường là trung bình nhãn của các mẫu train trong lá khi dùng squared-error criterion. Vì vậy, bề mặt dự đoán là dạng bậc thang, gồm nhiều vùng.

Tăng độ sâu giúp cây tạo nhiều vùng nhỏ hơn để xấp xỉ quan hệ phức tạp. Nhưng cây quá sâu có thể tạo các vùng chỉ chứa rất ít mẫu và ghi nhớ nhiễu.

### 3.2. Cây có thể học tương tác mà không tạo tích tường minh

Với mô hình tuyến tính, muốn biểu diễn tương tác \(x_1x_2\), người làm dữ liệu thường phải tạo cột tích đó. Cây có thể học tương tác qua các phép chia liên tiếp mà không cần tạo cột tích thủ công.

Điều này không có nghĩa cây luôn tìm đúng tương tác. Cây dùng chiến lược chia tham lam tại từng nút; nếu một đặc trưng không cải thiện tiêu chí đủ nhiều ở nút hiện tại, cây có thể không chọn nó dù tương tác nhiều chiều có ích ở các bước sau.

## 4. Dữ liệu minh họa có tương tác phi tuyến

Để so sánh công bằng, ta tạo một bộ dữ liệu có hai đặc trưng số và nhãn liên tục:

\[
f(x_1,x_2)=1{,}2+1{,}5x_1-0{,}8x_2
+2{,}5x_1x_2+1{,}1\sin(1{,}5x_1),
\qquad y=f(x_1,x_2)+\epsilon.
\]

trong đó:

- \(x_1,x_2\) được lấy trong khoảng [-2, 2].
- \(x_1x_2\) tạo tương tác.
- \(\sin(1{,}5x_1)\) tạo quan hệ phi tuyến theo \(x_1\).
- \(\epsilon\) là nhiễu ngẫu nhiên có trung bình gần 0.

Tác động cục bộ theo \(x_1\) của hàm kỳ vọng \(f\) là:

\[
\frac{\partial y}{\partial x_1}
=1{,}5+2{,}5x_2+1{,}65\cos(1{,}5x_1).
\]

Đạo hàm này phụ thuộc cả \(x_1\) lẫn \(x_2\). Mô hình tuyến tính cộng tính chỉ có một hệ số cố định cho \(x_1\), nên không thể mô tả đầy đủ cấu trúc đã tạo. Mô hình đa thức bậc hai có thể học tích \(x_1x_2\) và độ cong gần đúng; cây có thể chia không gian thành các vùng và xấp xỉ bề mặt.

### 4.1. Vì sao cần dữ liệu tổng hợp?

Dữ liệu tổng hợp cho phép biết trước hàm sinh nhãn, tương tác và mức nhiễu. Ta có thể quan sát mô hình nào khôi phục được cấu trúc đã biết. Tuy nhiên, kết quả trên dữ liệu tổng hợp không đảm bảo hiệu quả trên dữ liệu thực có thiếu dữ liệu, sai lệch đo, nhóm hoặc thay đổi theo thời gian.

## 5. So sánh cách biểu diễn và giả định của mô hình

| Tiêu chí | Linear Regression cộng tính | Linear Regression có Polynomial Features | Decision Tree |
| --- | --- | --- | --- |
| Quan hệ theo biến gốc | Cộng tính, tuyến tính | Có thể cong và có tương tác theo các cột được tạo | Phi tuyến dạng từng vùng |
| Tương tác | Không tự biểu diễn tích giữa các biến | Có nếu tạo interaction terms | Có thể học qua chia liên tiếp |
| Dạng dự đoán | Mặt phẳng/siêu phẳng | Bề mặt đa thức trơn hơn | Bậc thang, từng vùng |
| Diễn giải | Hệ số tương đối trực tiếp | Nhiều hệ số, khó đọc hơn | Quy tắc IF–THEN theo đường đi |
| Scaling | OLS không bắt buộc để giữ khả năng biểu diễn; hữu ích cho regularization/số học | Nên scale sau khi tạo đặc trưng khi thang đo chênh lệch | Thường không cần scale |
| Ngoại suy | Tiếp tục xu hướng theo công thức, có thể sai xa ngoài miền | Đa thức có thể dao động mạnh ngoài miền | Thường trả giá trị leaf ở vùng biên, không ngoại suy xu hướng tốt |
| Độ ổn định | Thường ổn định hơn nếu đặc trưng hợp lý | Có thể nhạy với bậc và đa cộng tuyến | Một cây đơn có thể thay đổi mạnh khi dữ liệu đổi |
| Rủi ro chính | Underfitting khi thiếu tương tác/phi tuyến | Overfitting do nhiều đặc trưng/bậc cao | Overfitting do cây quá sâu |

Không có cột nào trong bảng là kết luận thắng tuyệt đối. Chọn mô hình phải dựa trên hiệu năng validation/test, độ ổn định, khả năng giải thích và chi phí vận hành.

## 6. Đọc các chỉ số đánh giá

Với bài toán hồi quy, nên xem nhiều chỉ số:

### 6.1. Mean Absolute Error

\[
MAE=\frac{1}{n}\sum_{i=1}^{n}|y_i-\hat y_i|.
\]

MAE là độ lớn sai số tuyệt đối trung bình, cùng đơn vị với mục tiêu. Giá trị nhỏ hơn thường tốt hơn.

### 6.2. Root Mean Squared Error

\[
RMSE=\sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2}.
\]

RMSE phạt sai số lớn mạnh hơn MAE. Nếu một số dự đoán rất xa gây hậu quả cao, cần xem RMSE cùng phân phối sai số.

### 6.3. Coefficient of determination

\[
R^2=1-\frac{\sum_i(y_i-\hat y_i)^2}
{\sum_i(y_i-\bar y)^2}.
\]

\(R^2\) so sánh tổng bình phương sai số với baseline trung bình trên tập đánh giá. Trên test, \(R^2\) có thể âm nếu mô hình kém hơn baseline trung bình của tập đó.

### 6.4. Không chỉ nhìn một điểm trung bình

Nên báo cáo mean và độ lệch chuẩn của metric qua các folds. Nếu chênh lệch MAE giữa cây và mô hình tuyến tính nhỏ hơn biến động giữa folds, chưa có bằng chứng mạnh rằng một mô hình vượt trội ổn định.

## 7. Thiết kế phép so sánh công bằng

Một thí nghiệm hợp lý cần bảo đảm:

1. Mọi mô hình dùng cùng định nghĩa đặc trưng và nhãn.
2. Cùng một train/test split và cùng cross-validation folds.
3. Preprocessing được fit trong Pipeline trên phần train của từng fold.
4. Siêu tham số được chọn bằng validation/CV, không bằng test.
5. Dùng metric phù hợp và báo cáo độ phân tán.
6. Giữ test độc lập đến khi đã khóa quy trình lựa chọn.

### 7.1. Train, validation và test

- **Train:** fit hệ số tuyến tính hoặc cấu trúc cây.
- **Validation/CV:** chọn bậc polynomial, độ sâu cây, min_samples_leaf và các cấu hình khác.
- **Test:** đánh giá cuối cùng trên dữ liệu chưa tham gia lựa chọn.

Nếu vừa chọn loại mô hình vừa điều chỉnh nhiều siêu tham số, nested cross-validation có thể ước lượng hiệu quả của toàn bộ quy trình lựa chọn. Nếu có test holdout độc lập đủ lớn, giữ test cho lần đánh giá cuối.

### 7.2. Nhóm và thời gian

Nếu mỗi học viên có nhiều bản ghi, chia ngẫu nhiên theo dòng có thể đưa cùng học viên vào train và test. Nếu mục tiêu là học viên mới, cần chia theo student_id. Nếu dự đoán cohort tương lai, train ở cohort/kỳ trước và test ở kỳ sau. Các bước tạo đặc trưng, imputation và scaling chỉ được học từ phần train tương ứng.

## 8. Thực hành Python: tạo dữ liệu và chia tập

Ví dụ dùng NumPy và scikit-learn. Dữ liệu được tạo có tương tác \(x_1x_2\), thành phần sin và nhiễu để mô phỏng bài toán có quan hệ phi tuyến.

Cài thư viện nếu môi trường chưa có:

```bash
python -m pip install numpy pandas scikit-learn matplotlib
```

### 8.1. Tạo dữ liệu tổng hợp

```python
import numpy as np
import pandas as pd

from sklearn.model_selection import train_test_split, KFold

rng = np.random.default_rng(42)
n_samples = 1200

X = rng.uniform(-2.0, 2.0, size=(n_samples, 2))
x1 = X[:, 0]
x2 = X[:, 1]

noise = rng.normal(0.0, 0.7, size=n_samples)
y = (
    1.2
    + 1.5 * x1
    - 0.8 * x2
    + 2.5 * x1 * x2
    + 1.1 * np.sin(1.5 * x1)
    + noise
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
)

cv = KFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

print("Train shape:", X_train.shape)
print("Test shape:", X_test.shape)
```

Tập test được giữ riêng. Không dùng test để chọn độ sâu, bậc polynomial hoặc loại mô hình.

## 9. Huấn luyện các mô hình ứng viên

Ta so sánh ba cách:

- **Baseline tuyến tính cộng tính:** chỉ dùng \(x_1,x_2\).
- **Polynomial Linear Regression:** thử các bậc để thêm bình phương và tương tác.
- **Decision Tree Regressor:** học các vùng bằng phép chia liên tiếp.

### 9.1. Khai báo pipeline

```python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler, PolynomialFeatures
from sklearn.linear_model import LinearRegression
from sklearn.tree import DecisionTreeRegressor
from sklearn.dummy import DummyRegressor

baseline = DummyRegressor(strategy="mean")

linear_additive = make_pipeline(
    StandardScaler(),
    LinearRegression(),
)

polynomial_linear = make_pipeline(
    PolynomialFeatures(include_bias=False),
    StandardScaler(),
    LinearRegression(),
)

tree = DecisionTreeRegressor(
    max_depth=5,
    min_samples_leaf=10,
    random_state=42,
)
```

StandardScaler nằm trong pipeline của mô hình tuyến tính để đưa các cột về thang đo thuận tiện cho tính toán và so sánh hệ số. Với OLS không regularization, scaling không làm thay đổi không gian hàm tuyến tính có thể biểu diễn nếu biến đổi khả nghịch; nhưng nó giúp số học ổn định hơn. Cây chia theo ngưỡng từng cột nên thường không cần scaling.

### 9.2. So sánh trên cùng folds

```python
from sklearn.model_selection import cross_validate

scoring = {
    "mae": "neg_mean_absolute_error",
    "mse": "neg_mean_squared_error",
    "r2": "r2",
}

models = {
    "baseline_mean": baseline,
    "linear_additive": linear_additive,
    "polynomial_degree_2": make_pipeline(
        PolynomialFeatures(degree=2, include_bias=False),
        StandardScaler(),
        LinearRegression(),
    ),
    "decision_tree_depth_5": tree,
}

rows = []
for name, model in models.items():
    scores = cross_validate(
        model,
        X_train,
        y_train,
        cv=cv,
        scoring=scoring,
        return_train_score=True,
        n_jobs=-1,
    )

    fold_rmse = np.sqrt(-scores["test_mse"])
    rows.append({
        "model": name,
        "cv_mae_mean": -scores["test_mae"].mean(),
        "cv_mae_std": scores["test_mae"].std(),
        "cv_rmse_mean": fold_rmse.mean(),
        "cv_r2_mean": scores["test_r2"].mean(),
        "train_mae_mean": -scores["train_mae"].mean(),
    })

cv_table = pd.DataFrame(rows).sort_values("cv_mae_mean")
print(cv_table.to_string(index=False))
```

Scikit-learn dùng điểm âm cho các metric loss để giữ quy ước điểm càng lớn càng tốt. Vì vậy phải đổi dấu neg_mean_absolute_error và neg_mean_squared_error. RMSE được tính bằng căn bậc hai MSE của từng fold rồi lấy trung bình.

Kết quả cụ thể phụ thuộc phiên bản thư viện và cách sinh dữ liệu. Không nên ghi trước một con số thắng cuộc; hãy chạy thí nghiệm và diễn giải dựa trên kết quả thực tế.

## 10. Chọn độ phức tạp bằng GridSearchCV

So sánh một cây với max_depth cố định chưa cho biết cây hoạt động tốt nhất ở độ sâu nào. Tương tự, bậc hai có thể chưa phải lựa chọn phù hợp cho mô hình polynomial. Ta có thể tìm cấu hình bằng CV trên train.

### 10.1. Tìm bậc polynomial

```python
from sklearn.model_selection import GridSearchCV

poly_search = GridSearchCV(
    estimator=polynomial_linear,
    param_grid={
        "polynomialfeatures__degree": [1, 2, 3, 4],
    },
    scoring="neg_mean_absolute_error",
    cv=cv,
    n_jobs=-1,
    return_train_score=True,
)

poly_search.fit(X_train, y_train)
print("Best polynomial parameters:", poly_search.best_params_)
print("Best polynomial CV MAE:", -poly_search.best_score_)
```

### 10.2. Tìm cấu hình cây

```python
tree_search = GridSearchCV(
    estimator=DecisionTreeRegressor(random_state=42),
    param_grid={
        "max_depth": [2, 3, 4, 5, 7, None],
        "min_samples_leaf": [3, 5, 10, 20],
        "ccp_alpha": [0.0, 0.001, 0.01, 0.05],
    },
    scoring="neg_mean_absolute_error",
    cv=cv,
    n_jobs=-1,
    return_train_score=True,
)

tree_search.fit(X_train, y_train)
print("Best tree parameters:", tree_search.best_params_)
print("Best tree CV MAE:", -tree_search.best_score_)
```

Lưới tham số chỉ là ví dụ. Phạm vi ccp_alpha phụ thuộc thang đo mục tiêu và dữ liệu; có thể lấy các giá trị ứng viên từ cost_complexity_pruning_path trên train. Tăng số cấu hình làm tăng số lần fit và cũng tăng nguy cơ chọn quá sát validation.

### 10.3. So sánh ứng viên sau tuning

Ta chọn họ mô hình theo CV MAE thấp nhất giữa baseline, linear additive, polynomial đã chọn bậc và cây đã chọn độ sâu/pruning:

```python
candidate_models = {
    "baseline_mean": baseline,
    "linear_additive": linear_additive,
    "polynomial_tuned": poly_search.best_estimator_,
    "tree_tuned": tree_search.best_estimator_,
}

candidate_cv_mae = {
    "baseline_mean": -cross_validate(
        baseline, X_train, y_train, cv=cv,
        scoring="neg_mean_absolute_error"
    )["test_score"].mean(),
    "linear_additive": -cross_validate(
        linear_additive, X_train, y_train, cv=cv,
        scoring="neg_mean_absolute_error"
    )["test_score"].mean(),
    "polynomial_tuned": -poly_search.best_score_,
    "tree_tuned": -tree_search.best_score_,
}

for name, score in candidate_cv_mae.items():
    print(name, "CV MAE:", round(score, 4))

best_name = min(candidate_cv_mae, key=candidate_cv_mae.get)
best_model = candidate_models[best_name]
print("Selected by CV:", best_name)
```

Ở đây, các lựa chọn đều được thực hiện trên train. Vì polynomial và tree đã dùng CV để chọn siêu tham số, nếu cần một ước lượng ít thiên lệch hơn cho **toàn bộ quy trình lựa chọn**, hãy dùng nested CV hoặc giữ một test độc lập chưa từng được xem.

## 11. Đánh giá cuối trên test

Sau khi đã chọn quy trình bằng CV, fit mô hình được chọn trên toàn bộ train và đánh giá một lần trên test:

```python
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)

best_model.fit(X_train, y_train)
test_predictions = best_model.predict(X_test)

test_mae = mean_absolute_error(y_test, test_predictions)
test_rmse = np.sqrt(mean_squared_error(y_test, test_predictions))
test_r2 = r2_score(y_test, test_predictions)

print("Selected model:", best_name)
print("Test MAE:", round(test_mae, 4))
print("Test RMSE:", round(test_rmse, 4))
print("Test R2:", round(test_r2, 4))
```

Không quay lại thử nhiều mô hình dựa trên điểm test rồi chọn điểm cao nhất để báo cáo như đánh giá độc lập. Nếu kết quả test dẫn đến thay đổi thiết kế, cần một tập test mới hoặc nested CV để ước lượng quy trình đã điều chỉnh.

## 12. Quan sát bề mặt dự đoán và phần dư

Với hai đặc trưng, có thể vẽ bề mặt dự đoán để quan sát khác biệt:

- Linear Regression cộng tính tạo một mặt phẳng.
- Polynomial Regression tạo bề mặt cong trơn theo các đặc trưng đã tạo.
- Decision Tree tạo các vùng phẳng dạng bậc thang.

### 12.1. Vẽ bề mặt của mô hình được chọn

```python
import matplotlib.pyplot as plt

x1_grid = np.linspace(X_train[:, 0].min(), X_train[:, 0].max(), 70)
x2_grid = np.linspace(X_train[:, 1].min(), X_train[:, 1].max(), 70)
xx1, xx2 = np.meshgrid(x1_grid, x2_grid)
grid = np.c_[xx1.ravel(), xx2.ravel()]
surface = best_model.predict(grid).reshape(xx1.shape)

fig = plt.figure(figsize=(9, 6))
ax = fig.add_subplot(111, projection="3d")
ax.plot_surface(xx1, xx2, surface, alpha=0.65)
ax.scatter(
    X_train[:, 0],
    X_train[:, 1],
    y_train,
    s=8,
    alpha=0.25,
)
ax.set_xlabel("x1")
ax.set_ylabel("x2")
ax.set_zlabel("Predicted target")
ax.set_title(f"Prediction surface: {best_name}")
plt.tight_layout()
plt.show()
```

Đồ thị bề mặt chỉ là công cụ trực quan. Một mặt phẳng hoặc bậc thang có thể khó nhìn thấy khác biệt ở một góc nhìn; cần kết hợp metric và phần dư.

### 12.2. Phân tích residual

Phần dư:

\[
e_i=y_i-\hat y_i.
\]

Vẽ residual theo prediction hoặc theo từng đặc trưng để tìm cấu trúc bị bỏ sót:

```python
residuals = y_test - test_predictions

fig, axes = plt.subplots(1, 3, figsize=(15, 4))

axes[0].scatter(test_predictions, residuals, alpha=0.7)
axes[0].axhline(0, linestyle="--")
axes[0].set_xlabel("Predicted")
axes[0].set_ylabel("Residual")
axes[0].set_title("Residual vs predicted")

axes[1].scatter(X_test[:, 0], residuals, alpha=0.7)
axes[1].axhline(0, linestyle="--")
axes[1].set_xlabel("x1")
axes[1].set_ylabel("Residual")
axes[1].set_title("Residual vs x1")

residual_map = axes[2].scatter(
    X_test[:, 0],
    X_test[:, 1],
    c=residuals,
    cmap="coolwarm",
    alpha=0.8,
)
axes[2].set_xlabel("x1")
axes[2].set_ylabel("x2")
axes[2].set_title("Residual over feature space")
fig.colorbar(residual_map, ax=axes[2], label="Residual")

plt.tight_layout()
plt.show()
```

Nếu residual có dạng cong hoặc thay đổi theo \(x_2\), mô hình có thể bỏ sót tương tác/phi tuyến. Nếu residual phân tán thành hình phễu, phương sai sai số có thể thay đổi theo mức dự đoán. Các biểu đồ gợi ý giả thuyết cần kiểm tra, không tự chứng minh nguyên nhân.

## 13. Diễn giải tương tác và giới hạn của từng mô hình

### 13.1. Mô hình tuyến tính cộng tính

Hệ số \(\beta_1\) và \(\beta_2\) dễ diễn giải theo thay đổi dự đoán khi giữ các biến khác cố định. Nhưng khi tương tác tồn tại, cách diễn giải tác động cố định có thể không phù hợp. Residual có thể cho thấy sai số có hệ thống ở những vùng kết hợp đặc trưng.

### 13.2. Polynomial Linear Regression

Mô hình polynomial có thể biểu diễn \(x_1x_2\), \(x_1^2\) và các thành phần được tạo. Nó vẫn có thể diễn giải theo hệ số, nhưng số hệ số tăng và các đặc trưng đa thức có thể tương quan. Cần cân nhắc Ridge hoặc lựa chọn bậc phù hợp bằng CV.

### 13.3. Decision Tree

Cây có thể được đọc bằng đường đi từ root đến leaf. Ví dụ, một đường đi gồm:

- \(x_1\le 0{,}4\)
- \(x_2>0{,}6\)
- Dự đoán tại leaf là 7,8

Đây là quy tắc cục bộ dễ trình bày. Tuy nhiên, cây có thể không ổn định: một thay đổi nhỏ trong dữ liệu train có thể làm ngưỡng hoặc thứ tự chia thay đổi. Một cây đơn sâu cũng dễ học nhiễu.

### 13.4. Feature importance không phải bằng chứng nhân quả

Feature importance dựa trên impurity cho biết mức giảm impurity mà các phép chia trên đặc trưng đóng góp trong cây. Nó có thể thiên lệch về biến liên tục có nhiều ngưỡng ứng viên hoặc biến có nhiều category. Với các đặc trưng tương quan, tầm quan trọng có thể bị chia sẻ hoặc dồn vào một biến.

Permutation importance trên dữ liệu validation hoặc một tập giải thích riêng có thể bổ sung góc nhìn về mức suy giảm score khi xáo trộn một đặc trưng, nhưng cũng bị ảnh hưởng bởi tương quan và cách chia dữ liệu. Không dùng feature importance để kết luận đặc trưng gây ra mục tiêu.

## 14. Khi nào chọn cây, khi nào chọn mô hình tuyến tính?

Có thể cân nhắc:

**Linear Regression cộng tính** khi:

- Quan hệ gần tuyến tính cộng tính.
- Cần baseline đơn giản, nhanh và dễ diễn giải.
- Dữ liệu ít, muốn kiểm soát số tham số.
- Residual không cho thấy cấu trúc tương tác rõ.

**Linear Regression có interaction/polynomial features** khi:

- Có giả thuyết rõ về tích tương tác hoặc độ cong.
- Muốn giữ dạng mô hình tuyến tính theo hệ số.
- Số đặc trưng sau biến đổi còn kiểm soát được.
- Validation cho thấy cải thiện ổn định.

**Decision Tree** khi:

- Quan hệ có ngưỡng, phân vùng hoặc tương tác phức tạp.
- Muốn biểu diễn quy tắc IF–THEN.
- Không muốn tạo thủ công mọi tích tương tác.
- Có đủ dữ liệu và có thể kiểm soát độ sâu/pruning.

Nếu cần dự đoán trơn và ổn định, cây đơn có thể không phù hợp; Random Forest hoặc Gradient Boosting là các ứng viên ensemble khác, nhưng cần được đánh giá riêng. Không chọn mô hình chỉ vì một họ thuật toán có khả năng biểu diễn linh hoạt hơn.

## 15. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| So sánh cây với mô hình tuyến tính chỉ trên train | Kết luận quá lạc quan | Dùng cùng CV và test độc lập |
| Cho rằng Linear Regression không thể học tương tác | Bỏ qua interaction terms và polynomial features | Tách mô hình cộng tính khỏi mô hình tuyến tính mở rộng |
| Cho rằng cây luôn phát hiện mọi tương tác | Bỏ qua tính tham lam của split | Kiểm tra depth, dữ liệu và validation |
| Tạo quá nhiều tích/bậc đa thức | Số chiều tăng, overfit và đa cộng tuyến | Chọn đặc trưng có căn cứ, regularize và CV |
| Để cây phát triển không giới hạn | Cây ghi nhớ nhiễu | Giới hạn depth/leaf và pruning |
| Chọn depth hoặc degree bằng test | Test bị dùng để lựa chọn | Dùng GridSearchCV trên train |
| Chỉ nhìn \(R^2\) | Che giấu sai số theo đơn vị và lỗi lớn | Xem MAE, RMSE, residual và metric theo nhóm |
| Dùng feature importance để kết luận nhân quả | Diễn giải sai | Phân biệt mô hình dự đoán với nghiên cứu nhân quả |
| Bỏ qua ngoại suy | Dự đoán ngoài miền không đáng tin | Kiểm tra phạm vi đầu vào và phân phối train |
| Chia ngẫu nhiên khi có nhóm/thời gian | Leakage | Group-aware hoặc time-aware split |
| Dùng bề mặt đẹp làm bằng chứng mô hình tốt | Hình vẽ không đo khả năng tổng quát hóa | Dùng CV, test và phân tích lỗi |

## 16. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Nhận diện tương tác

Một mô hình dự đoán có dạng:

\[
\hat y=2+1{,}5x_1-0{,}5x_2+3x_1x_2.
\]

1. Tác động dự đoán của \(x_1\) là gì khi giữ \(x_2\) cố định?
2. Tác động này thay đổi thế nào khi \(x_2\) tăng?
3. Vì sao mô hình vẫn được gọi là tuyến tính theo hệ số?

### Bài tập 2 — Cây học tương tác

Một cây hỏi \(x_1\le 10\) ở root. Nhánh trái hỏi \(x_2\le 0{,}3\), nhánh phải hỏi \(x_2\le 0{,}7\).

1. Vì sao đây là một dạng tương tác giữa \(x_1\) và \(x_2\)?
2. Vì sao mô hình tuyến tính cộng tính với hai hệ số cố định không biểu diễn chính xác cùng quy tắc phân vùng?
3. Một cây sâu hơn có lợi ích và rủi ro gì?

### Bài tập 3 — Chọn mô hình theo kết quả CV

Kết quả giả lập:

| Mô hình | CV MAE | Độ lệch chuẩn MAE giữa folds |
| --- | ---: | ---: |
| Linear additive | 2,8 | 0,15 |
| Polynomial degree 2 | 1,9 | 0,18 |
| Decision Tree depth 5 | 1,7 | 0,65 |

1. Mô hình nào có MAE trung bình thấp nhất?
2. Vì sao chưa thể kết luận cây chắc chắn tốt hơn polynomial?
3. Cần xem thêm những gì trước khi quyết định?

### Bài tập 4 — Đọc residual

Residual của mô hình tuyến tính cộng tính có xu hướng dương khi \(x_1\) và \(x_2\) cùng lớn, nhưng âm khi một biến lớn và biến kia nhỏ.

1. Mẫu hình này gợi ý thiếu thành phần nào?
2. Hãy đề xuất một feature engineering cho mô hình tuyến tính.
3. Hãy nêu cách kiểm tra cây có cải thiện ổn định hay không.

### Bài tập 5 — Thiết kế đánh giá

Một học viên có nhiều bản ghi theo tuần; mục tiêu là dự đoán điểm cuối khóa của học viên mới ở cohort tương lai. Nhóm muốn so sánh Linear Regression, Polynomial Features và Decision Tree.

1. Nên chia dữ liệu theo dòng hay theo student_id/cohort?
2. Những bước preprocessing nào cần nằm trong Pipeline?
3. Chọn degree và max_depth ở đâu?
4. Khi nào dùng test holdout?

### Gợi ý tự đối chiếu

**Bài 1:** \(\partial\hat y/\partial x_1=1{,}5+3x_2\). Khi \(x_2\) tăng, tác động biên của \(x_1\) tăng. Mô hình vẫn tuyến tính theo các hệ số 2, 1,5, -0,5 và 3; biến \(x_1x_2\) là một đặc trưng đã tạo.

**Bài 2:** Ngưỡng \(x_2\) phụ thuộc nhánh \(x_1\), nên quan hệ theo \(x_2\) thay đổi theo vùng \(x_1\). Mô hình cộng tính chỉ có một hệ số cố định cho từng biến, không tạo cùng các vùng ngưỡng. Cây sâu hơn có thể mô tả chi tiết hơn nhưng tăng số lá và nguy cơ overfit.

**Bài 3:** Decision Tree có CV MAE trung bình thấp nhất 1,7. Tuy nhiên, độ lệch chuẩn 0,65 cao hơn nhiều, cho thấy kết quả biến động giữa folds. Cần xem test độc lập, độ phân tán theo fold, residual, sai số theo nhóm, kích thước cây và chi phí vận hành.

**Bài 4:** Mẫu hình gợi ý tương tác \(x_1x_2\) hoặc một dạng phi tuyến kết hợp. Có thể thêm tích \(x_1x_2\), bình phương hoặc polynomial features. So sánh bằng cùng folds, dùng GridSearchCV trên train và đánh giá test độc lập; kiểm tra residual còn cấu trúc không.

**Bài 5:** Nếu cần học viên mới, group theo student_id; nếu cần cohort tương lai, train ở cohort trước và test ở cohort sau. Imputer, scaler và PolynomialFeatures cần fit trong Pipeline; cây có thể dùng Pipeline cùng imputer/encoder nếu cần. Chọn degree và max_depth bằng CV trên train; chỉ dùng test sau khi khóa quy trình.

## 17. Ghi nhớ

Khi so sánh Decision Tree với mô hình tuyến tính trên dữ liệu có tương tác phi tuyến:

1. **Bắt đầu bằng mô hình cộng tính:** đây là baseline dễ diễn giải để nhận diện phần cấu trúc chưa được mô hình hóa.
2. **Tách tương tác khỏi phi tuyến:** tích \(x_1x_2\) là interaction term; \(x_1^2\) hoặc sin là thành phần phi tuyến theo đầu vào.
3. **Mô hình tuyến tính có thể mở rộng:** PolynomialFeatures tạo tích và bậc cao nhưng làm tăng số chiều và nguy cơ overfit.
4. **Cây học quy tắc theo vùng:** chia liên tiếp có thể biểu diễn tương tác mà không cần tạo tích thủ công; dự đoán hồi quy có dạng bậc thang.
5. **Kiểm soát độ phức tạp:** chọn degree, max_depth, min_samples_leaf và pruning bằng validation.
6. **So sánh công bằng:** cùng dữ liệu, folds, metric, preprocessing và test độc lập.
7. **Đọc sai số:** residual, độ ổn định giữa folds, ngoại suy và sai số theo nhóm quan trọng hơn một điểm train đẹp.

Không có mô hình thắng trong mọi bài toán. Cây có lợi thế khi dữ liệu chứa ngưỡng và tương tác phức tạp; mô hình tuyến tính có lợi thế về cấu trúc gọn, độ ổn định và diễn giải. Mô hình tuyến tính mở rộng có thể thu hẹp khoảng cách nếu đặc trưng tương tác được thiết kế tốt. Hãy để validation và dữ liệu mới quyết định lựa chọn cuối cùng.
