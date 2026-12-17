# Support vector regression và tham số epsilon

## 1. Vì sao cần Support Vector Regression?

Một doanh nghiệp muốn dự đoán thời gian giao hàng dựa trên khoảng cách, khối lượng đơn, loại phương tiện, thời tiết và mật độ giao thông. Quan hệ giữa đầu vào và thời gian giao hàng có thể phi tuyến: thêm một kilomet không phải lúc nào cũng làm thời gian tăng như nhau; tác động của mật độ giao thông có thể rất khác giữa giờ cao điểm và giờ bình thường.

Hồi quy tuyến tính là baseline hữu ích, nhưng một đường thẳng có thể chưa mô tả đủ quan hệ. **Support Vector Regression (SVR)** mở rộng ý tưởng Support Vector Machine sang bài toán hồi quy. Thay vì cố khớp mọi điểm bằng cách giảm bình phương sai số, SVR xây dựng một hàm dự đoán có độ phức tạp được kiểm soát và dùng vùng dung sai quanh dự đoán gọi là **epsilon-tube**.

Tham số **epsilon (ε)** xác định độ rộng vùng mà sai số được xem là có thể chấp nhận. Sai số nằm trong vùng này không bị phạt bởi epsilon-insensitive loss. Các điểm nằm ngoài vùng có thể ảnh hưởng đến nghiệm và trở thành support vectors.

Trong module **AI_MACHINE_LEARNING**, người học cần chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. SVR là một mô hình hồi quy quan trọng khi quan hệ đầu vào–đầu ra có thể phi tuyến và cần kiểm soát độ phức tạp.

Sau bài học, người học có thể:

1. Phân biệt Support Vector Regression với Support Vector Classification.
2. Giải thích epsilon-insensitive loss và vùng epsilon-tube.
3. Phân tích ảnh hưởng của epsilon và C đến số support vectors, độ khớp và khả năng tổng quát hóa.
4. Chọn linear kernel hoặc kernel phi tuyến như RBF theo cấu trúc dữ liệu.
5. Chuẩn hóa đặc trưng và hiểu đơn vị của epsilon, đặc biệt khi biến đổi mục tiêu y.
6. Tuning C, epsilon và gamma bên trong cross-validation.
7. Đánh giá SVR bằng MAE, RMSE, R² và phân tích residual trên dữ liệu chưa thấy.

## 2. Từ Support Vector Machine đến bài toán hồi quy

### 2.1. SVC và SVR giải quyết hai mục tiêu khác nhau

Support Vector Classification (SVC) tìm ranh giới phân tách các lớp với margin lớn, đồng thời cho phép một số điểm vi phạm margin theo mức phạt. Support Vector Regression (SVR) tìm một hàm số liên tục để dự đoán giá trị mục tiêu, với vùng dung sai epsilon quanh hàm đó.

| Thành phần | SVC | SVR |
| --- | --- | --- |
| Bài toán | Phân loại | Hồi quy |
| Đầu ra | Nhãn hoặc điểm/xác suất tùy mô hình | Giá trị số liên tục |
| Mục tiêu hình học | Ranh giới phân lớp và margin | Hàm dự đoán và epsilon-tube |
| Điểm ảnh hưởng nghiệm | Support vectors gần hoặc vi phạm margin | Support vectors nằm trên biên hoặc ngoài epsilon-tube |
| Tham số quan trọng | C, kernel, gamma | C, epsilon, kernel, gamma |

Cả hai đều có thể dùng kernel để biểu diễn quan hệ phi tuyến trong không gian đầu vào.

### 2.2. Hàm dự đoán

Với đầu vào x, SVR tuyến tính có dạng:

**f(x) = wᵀx + b**.

Trong đó w là vector hệ số và b là intercept. Để biểu diễn phi tuyến, ta có thể ánh xạ x sang không gian đặc trưng φ(x):

**f(x) = wᵀφ(x) + b**.

Kernel cho phép tính tích vô hướng trong không gian đặc trưng mà không cần tạo tường minh toàn bộ vector φ(x). Đây là kernel trick.

## 3. Epsilon-insensitive loss và epsilon-tube

### 3.1. Ý tưởng về vùng dung sai

Trong nhiều bài toán, sai số rất nhỏ không đáng để mô hình phải phức tạp hơn nhằm khớp chính xác từng quan sát. SVR dùng một vùng dung sai quanh hàm dự đoán:

**[f(x) − ε, f(x) + ε]**.

Nếu giá trị thực y nằm trong vùng này, sai số epsilon-insensitive được xem là bằng 0. Nếu nằm ngoài vùng, chỉ phần sai số vượt quá epsilon mới bị tính phạt.

### 3.2. Công thức epsilon-insensitive loss

Với giá trị thực y và dự đoán f(x):

**Lε(y, f(x)) = max(0, |y − f(x)| − ε)**.

Có thể viết theo từng trường hợp:

- Nếu **|y − f(x)| ≤ ε**, loss bằng 0.
- Nếu **|y − f(x)| > ε**, loss bằng **|y − f(x)| − ε**.

Ví dụ epsilon = 2 giờ:

| Giá trị thực | Dự đoán | Sai số tuyệt đối | Epsilon loss |
| ---: | ---: | ---: | ---: |
| 10 | 9 | 1 | 0 |
| 10 | 12 | 2 | 0 |
| 10 | 13 | 3 | 1 |
| 10 | 7 | 3 | 1 |
| 10 | 5 | 5 | 3 |

SVR không phạt phần sai số nằm trong vùng dung sai. Khi sai số vượt epsilon, loss tăng theo phần vượt quá.

### 3.3. Hình dung epsilon-tube

~~~text
y
^
|       điểm nằm ngoài tube
|                 *
|      +ε  =================  f(x) + ε
|             *       *
|  f(x)  -------------------  hàm dự đoán
|       *       *
|      -ε  =================  f(x) - ε
|                         *
+------------------------------------> x

Các điểm trong vùng giữa hai đường biên có epsilon loss = 0.
Điểm nằm ngoài vùng có phần sai số vượt epsilon bị phạt.
~~~

Trong hình minh họa, hai đường song song nằm cách hàm dự đoán một khoảng ε theo trục y. Epsilon có cùng đơn vị với biến mục tiêu.

### 3.4. Hàm mục tiêu của SVR

Một cách viết dạng primal cho epsilon-SVR là:

**minimize  ½||w||² + C Σᵢ(ξᵢ + ξᵢ*)**

với các ràng buộc:

**yᵢ − (wᵀφ(xᵢ) + b) ≤ ε + ξᵢ**

**(wᵀφ(xᵢ) + b) − yᵢ ≤ ε + ξᵢ⁎**

**ξᵢ ≥ 0,  ξᵢ⁎ ≥ 0**.

Trong đó:

- **½||w||²:** khoản regularization kiểm soát độ phức tạp của hàm.
- **ξᵢ, ξᵢ*:** slack variables đo phần vi phạm epsilon-tube theo hai phía.
- **C:** mức phạt cho tổng vi phạm ngoài tube.
- **ε:** độ rộng vùng dung sai.

Với kernel, nghiệm có thể được biểu diễn thông qua các tích vô hướng giữa các mẫu và kernel function. Những mẫu có hệ số đối ngẫu khác 0 là support vectors.

Công thức trên là một cách trình bày chuẩn của epsilon-SVR. Các thư viện có thể quy ước cách scale loss và tham số khác nhau; khi so sánh giá trị C giữa công cụ, cần đọc đúng định nghĩa của estimator.

## 4. Tham số epsilon điều khiển điều gì?

### 4.1. Epsilon nhỏ

Khi ε nhỏ:

- Epsilon-tube hẹp.
- Nhiều quan sát có thể nằm ngoài tube hơn.
- Sai số nhỏ cũng dễ bị tính vào loss.
- Mô hình có xu hướng cố gắng khớp dữ liệu sát hơn.
- Số support vectors thường có thể tăng.

Nếu ε quá nhỏ, mô hình có thể nhạy với nhiễu đo lường. Mục tiêu không phải làm mọi residual gần 0, mà là chọn dung sai phù hợp với độ chính xác dữ liệu và yêu cầu nghiệp vụ.

### 4.2. Epsilon lớn

Khi ε lớn:

- Epsilon-tube rộng hơn.
- Nhiều điểm nằm trong vùng không bị phạt.
- Ít điểm cần tác động đến nghiệm hơn trong nhiều tình huống.
- Hàm dự đoán có thể đơn giản và trơn hơn.
- Mô hình có thể bỏ qua những biến động nhỏ mà nghiệp vụ không quan tâm.

Nếu ε quá lớn, mô hình có thể bỏ qua tín hiệu quan trọng và underfit.

### 4.3. Epsilon phải được hiểu theo đơn vị của y

Đây là điểm quan trọng khi chọn epsilon.

| Bài toán | Đơn vị của y | Epsilon có cùng đơn vị |
| --- | --- | --- |
| Dự đoán thời gian giao hàng | Giờ | Giờ |
| Dự đoán giá nhà | Triệu đồng | Triệu đồng |
| Dự đoán nhiệt độ | °C | °C |
| Dự đoán nhu cầu | Số sản phẩm | Sản phẩm |

Nếu epsilon = 2 trong bài toán thời gian, vùng dung sai là 2 giờ. Nếu epsilon = 2 trong bài toán giá, vùng dung sai là 2 đơn vị tiền theo cách mã hóa target.

Không nên chọn epsilon theo thói quen hoặc sao chép giá trị từ một dataset khác mà không xét scale mục tiêu.

### 4.4. Chọn epsilon dựa trên độ nhiễu và mục tiêu nghiệp vụ

Có thể bắt đầu bằng các câu hỏi:

- Sai số nhỏ nhất có ý nghĩa thực tế là bao nhiêu?
- Thiết bị đo hoặc quy trình ghi nhãn có độ chính xác đến mức nào?
- Sai số 5 phút có đáng quan tâm như sai số 2 giờ không?
- Mô hình cần theo sát từng quan sát hay dự đoán xu hướng tổng quát?
- Epsilon có làm mất tín hiệu quan trọng ở các vùng mục tiêu hiếm không?

Sau đó tạo một grid epsilon hợp lý theo đơn vị y và đánh giá bằng cross-validation. Không dùng test cuối để chọn epsilon.

## 5. Tham số C điều khiển mức phạt vi phạm

### 5.1. C nhỏ

C nhỏ làm khoản phạt cho vi phạm epsilon-tube nhẹ hơn so với khoản regularization:

- Mô hình có thể chấp nhận nhiều sai số ngoài tube hơn.
- Hàm dự đoán thường ít cố khớp mọi điểm.
- Có thể giảm overfitting khi dữ liệu nhiễu.
- Nếu quá nhỏ, mô hình có thể underfit.

### 5.2. C lớn

C lớn khiến các vi phạm ngoài tube đắt hơn:

- Mô hình cố gắng giảm phần sai số vượt epsilon.
- Có thể khớp dữ liệu huấn luyện sát hơn.
- Độ phức tạp hiệu dụng có thể tăng.
- Nếu dữ liệu có nhiễu hoặc outlier, mô hình có thể bị kéo theo các quan sát đó.

C không phải ngưỡng sai số. Epsilon xác định phần sai số được bỏ qua; C xác định mức phạt khi sai số vượt vùng đó.

### 5.3. C và epsilon tương tác

| Cấu hình | Xu hướng thường gặp | Rủi ro |
| --- | --- | --- |
| C thấp, epsilon lớn | Dung sai rộng, phạt vi phạm nhẹ | Underfit |
| C cao, epsilon nhỏ | Phạt mạnh, vùng dung sai hẹp | Overfit/nhiễu ảnh hưởng mạnh |
| C vừa, epsilon vừa | Cân bằng giữa độ khớp và độ phức tạp | Cần validation để xác nhận |

Đây là trực giác, không phải quy tắc xác định cho mọi dữ liệu. C và epsilon cần được tuning cùng nhau vì một giá trị tốt của tham số này có thể thay đổi khi tham số kia thay đổi.

## 6. Kernel trong Support Vector Regression

### 6.1. Linear kernel

Linear kernel:

**K(x, x') = xᵀx'**.

Dùng khi quan hệ dự đoán gần tuyến tính hoặc số chiều lớn khiến mô hình tuyến tính đã đủ hữu ích. SVR với linear kernel thường dễ kiểm soát hơn kernel phi tuyến và có thể là baseline.

### 6.2. RBF kernel

RBF (Gaussian) kernel:

**K(x, x') = exp(−γ||x − x'||²)**.

RBF cho phép mô hình biểu diễn quan hệ phi tuyến. Gamma (γ) điều khiển phạm vi ảnh hưởng của một mẫu:

- **Gamma nhỏ:** ảnh hưởng trải rộng, hàm thường trơn hơn.
- **Gamma lớn:** ảnh hưởng cục bộ, hàm có thể uốn lượn phức tạp hơn và dễ overfit.

RBF là lựa chọn phổ biến khi chưa biết dạng phi tuyến cụ thể, nhưng cần scale đặc trưng và tuning gamma.

### 6.3. Polynomial kernel

Polynomial kernel có dạng:

**K(x, x') = (γxᵀx' + r)ᵈ**.

Trong đó d là bậc đa thức, γ là hệ số scale và r là hằng số độc lập (coef0). Kernel này có thể biểu diễn tương tác theo bậc, nhưng bậc cao làm mô hình phức tạp và cần tuning cẩn thận.

### 6.4. Chọn kernel

| Kernel | Khi nên thử | Điểm cần chú ý |
| --- | --- | --- |
| Linear | Quan hệ gần tuyến tính, nhiều chiều | Có thể bỏ lỡ phi tuyến |
| RBF | Quan hệ phi tuyến chưa rõ dạng | Cần scale và tuning gamma |
| Polynomial | Có giả thuyết về tương tác/bậc | Nhiều tham số, dễ tăng độ phức tạp |

Không nên chọn kernel chỉ dựa vào điểm train. Hãy so sánh bằng cùng folds và một metric được xác định trước.

## 7. Vì sao cần chuẩn hóa đặc trưng đầu vào?

SVR, đặc biệt với RBF kernel, phụ thuộc vào khoảng cách giữa các điểm. Nếu một feature có thang đo hàng triệu và feature khác chỉ từ 0 đến 1, khoảng cách Euclidean có thể bị chi phối bởi feature lớn.

StandardScaler biến đổi cột j:

**zⱼ = (xⱼ − μⱼ) / σⱼ**.

Tham số μⱼ và σⱼ phải được học trên train của từng fold. Vì vậy, đặt scaler trong Pipeline:

- Tránh leakage từ validation.
- Đảm bảo inference dùng đúng mean và scale của tập huấn luyện.
- Giúp khoảng cách giữa các đặc trưng có thang đo hợp lý hơn.

SVR tuyến tính cũng thường hưởng lợi từ scaling vì regularization tác động lên độ lớn hệ số. Cây quyết định thường không cần scaling, nhưng SVR không có tính bất biến theo thang đo như cách chia ngưỡng đơn điệu của cây.

Nếu có outlier lớn trong X, có thể thử RobustScaler hoặc xử lý dữ liệu theo quy tắc nghiệp vụ. Scaling không tự loại bỏ outlier.

## 8. Scale biến mục tiêu y và ảnh hưởng đến epsilon

### 8.1. Khi nào cần scale y?

Nếu y có giá trị rất lớn hoặc đơn vị không thuận tiện, có thể chuẩn hóa y để tối ưu ổn định hơn. Tuy nhiên, epsilon được định nghĩa theo đơn vị của target mà SVR nhận vào.

Ví dụ y là thời gian giao hàng theo phút, có mean 500 và standard deviation 100. Nếu chuyển y thành:

**z = (y − μᵧ) / σᵧ**,

thì epsilon = 0,1 trong không gian z tương ứng 10 phút trong không gian gốc.

### 8.2. Quy đổi epsilon

Nếu target chỉ được scale tuyến tính:

**z = (y − μᵧ) / σᵧ**,

thì:

**ε_original = ε_scaled × σᵧ**.

Nếu y được đổi đơn vị bằng hệ số a dương, epsilon cũng đổi theo trị tuyệt đối của a. Do đó, epsilon trong model sau biến đổi target không còn được hiểu theo đơn vị gốc nếu chưa inverse-transform.

### 8.3. Dùng TransformedTargetRegressor

scikit-learn có TransformedTargetRegressor để fit mô hình trên target đã biến đổi và tự inverse-transform dự đoán. Khi dùng cách này, tham số epsilon bên trong SVR được áp dụng trên thang target đã biến đổi.

~~~python
from sklearn.compose import TransformedTargetRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR

x_and_svr = Pipeline(
    steps=[
        ("x_scaler", StandardScaler()),
        ("svr", SVR(kernel="rbf", C=10.0, epsilon=0.1)),
    ]
)

model = TransformedTargetRegressor(
    regressor=x_and_svr,
    transformer=StandardScaler(),
)

# model.fit(X_train, y_train)
# predictions = model.predict(X_test)
~~~

Trong ví dụ, epsilon = 0,1 được áp dụng sau khi target được StandardScaler biến đổi. Nếu tuning epsilon, grid phải dùng đơn vị của target đã scale. Không thể dùng trực tiếp một ngưỡng 10 phút rồi đặt epsilon=10 bên trong mô hình đang học trên target chuẩn hóa.

Nếu muốn epsilon dễ diễn giải theo đơn vị gốc, có thể giữ y ở đơn vị gốc và tuning epsilon theo đơn vị nghiệp vụ.

## 9. Support vectors và độ phức tạp mô hình

### 9.1. Điểm nào trở thành support vector?

Trong epsilon-SVR, những điểm nằm ngoài epsilon-tube cần được xử lý bằng slack và có thể có hệ số đối ngẫu khác 0. Các điểm nằm trong tube thường không ảnh hưởng trực tiếp tới nghiệm và thường không phải support vectors.

Điểm nằm đúng trên biên tube cũng có thể trở thành support vector tùy nghiệm tối ưu. Vì vậy, không nên hiểu support vector chỉ là những điểm có sai số rất lớn.

### 9.2. Số support vectors

Số support vectors phụ thuộc:

- Epsilon.
- C.
- Kernel và gamma.
- Số lượng mẫu.
- Mức nhiễu.
- Phân phối của X và y.

Epsilon tăng thường làm ít điểm vi phạm tube hơn và có thể giảm số support vectors. Epsilon giảm thường làm nhiều điểm có tác động hơn. Đây là xu hướng, không phải định luật đơn điệu cho mọi tập dữ liệu.

### 9.3. Số support vectors không phải thước đo duy nhất của chất lượng

Ít support vectors có thể giúp mô hình gọn hơn ở giai đoạn dự đoán, nhưng không tự chứng minh mô hình tốt hơn. Cần xem metric trên validation/test, residual, chi phí inference và khả năng tổng quát hóa.

Với kernel SVR, dự đoán thường phụ thuộc vào các support vectors đã lưu. Khi dữ liệu lớn, số support vectors nhiều có thể làm mô hình nặng và dự đoán chậm.

## 10. Python: huấn luyện SVR với RBF kernel

Ví dụ sau tạo một quan hệ phi tuyến một chiều có nhiễu, chia train/test, scale X trong Pipeline và tuning C, epsilon, gamma bằng GridSearchCV.

~~~python
import numpy as np

from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split, KFold, GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR

rng = np.random.default_rng(42)

X = np.linspace(-3, 3, 300).reshape(-1, 1)
y = np.sin(1.5 * X[:, 0]) + 0.15 * rng.normal(size=len(X))

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
)

pipeline = Pipeline(
    steps=[
        ("scaler", StandardScaler()),
        ("svr", SVR(kernel="rbf")),
    ]
)

param_grid = {
    "svr__C": [0.1, 1, 10, 100],
    "svr__epsilon": [0.02, 0.05, 0.1, 0.2],
    "svr__gamma": ["scale", 0.1, 1, 10],
}

cv = KFold(
    n_splits=5,
    shuffle=True,
    random_state=7,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="neg_root_mean_squared_error",
    cv=cv,
    refit=True,
    n_jobs=-1,
)

search.fit(X_train, y_train)

best_model = search.best_estimator_
predictions = best_model.predict(X_test)

rmse = np.sqrt(mean_squared_error(y_test, predictions))
mae = mean_absolute_error(y_test, predictions)
r2 = r2_score(y_test, predictions)

print("Best parameters:", search.best_params_)
print("Best inner CV RMSE:", -search.best_score_)
print("Test RMSE:", rmse)
print("Test MAE:", mae)
print("Test R2:", r2)
print(
    "Number of support vectors:",
    len(best_model.named_steps["svr"].support_),
)
~~~

### 10.1. Cách đọc kết quả

- StandardScaler được fit riêng trên phần train của mỗi fold nhờ Pipeline.
- GridSearchCV thử các tổ hợp C, epsilon và gamma trong inner CV.
- Scoring dùng negative RMSE vì scikit-learn tối đa hóa scorer; đổi dấu để báo RMSE dương.
- best_estimator_ đã được refit trên toàn bộ X_train sau khi chọn tham số.
- Test metrics được tính một lần trên X_test chưa tham gia tuning.
- support_ cho biết chỉ số các mẫu huấn luyện được dùng làm support vectors.

Không nên chọn lại tham số nhiều lần dựa trên test score rồi tiếp tục báo test đó là đánh giá độc lập. Nếu cần ước lượng cả quy trình tuning, dùng nested cross-validation hoặc giữ một external test mới chưa được xem.

## 11. Nested cross-validation cho SVR

Khi tuning nhiều tham số như kernel, C, epsilon, gamma và degree, việc chọn tổ hợp tốt nhất trên cùng CV rồi báo best_score_ có thể tạo kết quả lạc quan.

Nested CV tách hai nhiệm vụ:

- **Inner CV:** chọn kernel và siêu tham số trên outer-train.
- **Outer CV:** đánh giá pipeline đã chọn trên outer-test chưa tham gia lựa chọn.

~~~python
from sklearn.model_selection import KFold, GridSearchCV, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR

pipeline = Pipeline(
    steps=[
        ("scaler", StandardScaler()),
        ("svr", SVR()),
    ]
)

param_grid = [
    {
        "svr__kernel": ["linear"],
        "svr__C": [0.1, 1, 10, 100],
        "svr__epsilon": [0.05, 0.1, 0.2],
    },
    {
        "svr__kernel": ["rbf"],
        "svr__C": [0.1, 1, 10, 100],
        "svr__epsilon": [0.05, 0.1, 0.2],
        "svr__gamma": ["scale", 0.01, 0.1, 1],
    },
]

inner_cv = KFold(
    n_splits=4,
    shuffle=True,
    random_state=7,
)

outer_cv = KFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

inner_search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="neg_root_mean_squared_error",
    cv=inner_cv,
    refit=True,
    n_jobs=-1,
)

nested_result = cross_validate(
    estimator=inner_search,
    X=X,
    y=y,
    scoring="neg_root_mean_squared_error",
    cv=outer_cv,
    return_estimator=True,
    n_jobs=1,
)

outer_rmse = -nested_result["test_score"]

print("Outer RMSE:", outer_rmse)
print("Mean outer RMSE:", outer_rmse.mean())
print("Std outer RMSE:", outer_rmse.std())

for fold, fitted_search in enumerate(
    nested_result["estimator"],
    start=1,
):
    print(f"Fold {fold}: {fitted_search.best_params_}")
~~~

Inner CV chọn tham số. Outer scores ước lượng hiệu năng của toàn bộ quy trình lựa chọn. Không dùng outer-test để chọn lại gamma hoặc epsilon rồi báo chính điểm outer cũ như kết quả độc lập.

### 11.1. Chọn splitter theo cấu trúc dữ liệu

- Dữ liệu hồi quy độc lập: KFold hoặc RepeatedKFold.
- Nhiều bản ghi thuộc cùng khách hàng, bệnh nhân hoặc thiết bị: GroupKFold hoặc GroupShuffleSplit.
- Dự báo tương lai: TimeSeriesSplit hoặc thiết kế rolling-origin phù hợp.
- Dữ liệu thời gian có nhãn trễ hoặc horizon chồng lấn: cân nhắc gap/embargo để tránh thông tin gần tương lai lọt qua ranh giới.

Cả inner và outer CV phải tôn trọng cùng cấu trúc nhóm/thời gian. Pipeline chỉ ngăn leakage từ các bước fit transformer; nó không tự sửa cách chia dữ liệu sai hoặc logic feature đã chứa thông tin tương lai.

## 12. Đánh giá SVR và phân tích residual

### 12.1. Metric hồi quy

| Metric | Ý nghĩa | Khi hữu ích |
| --- | --- | --- |
| MAE | Trung bình trị tuyệt đối sai số | Dễ diễn giải theo đơn vị mục tiêu |
| RMSE | Căn bậc hai của trung bình bình phương sai số | Phạt sai số lớn mạnh hơn |
| R² | So sánh với baseline dự đoán trung bình theo định nghĩa chuẩn | Đánh giá mức giải thích biến thiên; có thể âm trên test |
| Median absolute error | Trung vị trị tuyệt đối sai số | Ít bị một vài sai số cực lớn chi phối |

Epsilon-insensitive loss là hàm mục tiêu huấn luyện, không phải metric duy nhất để đánh giá. Nếu nghiệp vụ quan tâm RMSE hoặc MAE, hãy báo đúng metric đó trên dữ liệu chưa thấy.

### 12.2. Phân tích residual

Residual:

**eᵢ = yᵢ − ŷᵢ**.

Nên kiểm tra:

- Residual theo giá trị dự đoán.
- Residual theo từng vùng của X.
- Residual theo thời gian.
- Sai số theo nhóm khách hàng, sản phẩm hoặc địa điểm.
- Những quan sát có sai số tuyệt đối lớn nhất.

Nếu residual có hình dạng cong, có thể kernel chưa đủ linh hoạt hoặc feature thiếu biến quan trọng. Nếu residual tăng theo mức dự đoán, có thể phương sai sai số thay đổi. Nếu sai số tập trung ở một phân khúc, cần kiểm tra dữ liệu và cách mô hình hóa riêng cho nhóm đó.

### 12.3. Kiểm tra vùng epsilon-tube

Ngoài MAE/RMSE, có thể đo tỷ lệ quan sát validation/test có sai số tuyệt đối không vượt epsilon:

**coverage_ε = mean(|y − ŷ| ≤ ε)**.

Đây là tỷ lệ mẫu nằm trong epsilon-tube theo ngưỡng đang dùng, không phải prediction interval với mức bảo đảm thống kê. Nếu y đã scale, cần đổi epsilon về cùng thang đo với y trước khi tính coverage.

### 12.4. So sánh với baseline

Nên so sánh SVR với:

- DummyRegressor (mean hoặc median).
- LinearRegression hoặc Ridge.
- Một mô hình phi tuyến đơn giản khác nếu phù hợp, chẳng hạn DecisionTreeRegressor.

Dùng cùng folds, cùng metric và quy trình preprocessing không leakage. SVR có thể đạt sai số tốt nhưng chi phí huấn luyện cao hơn, đặc biệt với kernel và dữ liệu nhiều mẫu.

## 13. Khi nào nên dùng SVR?

SVR đáng thử khi:

- Dữ liệu có số lượng mẫu vừa phải và quan hệ đầu vào–đầu ra có thể phi tuyến.
- Muốn dùng kernel để mô hình hóa quan hệ mà không tự tạo toàn bộ biến tương tác.
- Có thể chuẩn hóa đặc trưng và tuning tham số.
- Sai số nhỏ trong một vùng dung sai không cần bị phạt.
- Có yêu cầu kiểm soát độ phức tạp và đánh giá bằng validation.

SVR có thể không phải lựa chọn phù hợp khi:

- Dữ liệu cực lớn khiến kernel training và lưu support vectors quá tốn kém.
- Cần khả năng giải thích trực tiếp từng hệ số theo đơn vị gốc.
- Có nhiều category thô chưa được mã hóa phù hợp.
- Cần prediction interval hoặc uncertainty estimate trực tiếp mà chưa có phương pháp bổ sung.
- Hệ thống yêu cầu cập nhật mô hình liên tục với chi phí rất thấp.

Với dữ liệu lớn, có thể cân nhắc LinearSVR hoặc mô hình khác phù hợp hơn. LinearSVR có cách tối ưu và quy ước tham số khác với SVR dùng kernel của libsvm; không nên giả định epsilon và C có thể chuyển đổi trực tiếp giữa mọi estimator.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi epsilon là ngưỡng phân loại | Hiểu sai vai trò tham số | Epsilon là độ rộng dung sai theo đơn vị y |
| Chọn epsilon mà không xem scale y | Tube quá rộng hoặc quá hẹp | Chọn theo đơn vị và độ nhiễu của target |
| Nhầm C với epsilon | Không phân biệt độ rộng tube và mức phạt | Tuning riêng nhưng cùng inner CV |
| Không scale X trước RBF | Khoảng cách bị feature lớn chi phối | Đặt StandardScaler trong Pipeline |
| Fit scaler trước CV | Validation tham gia preprocessing | Fit scaler riêng trong từng fold |
| Chọn gamma quá lớn | Hàm quá cục bộ, dễ overfit | Tuning gamma trên validation |
| Chọn gamma quá nhỏ | Hàm quá trơn, có thể underfit | Thử dải gamma phù hợp |
| Dùng C rất lớn để ép khớp dữ liệu nhiễu | Mô hình bị kéo theo nhiễu/outlier | Kiểm tra C, epsilon và residual |
| Scale y nhưng giữ nguyên epsilon theo đơn vị cũ | Dùng nhầm thang đo epsilon | Quy đổi epsilon theo transformer của y |
| Chọn tham số bằng test | Test mất vai trò đánh giá độc lập | Inner CV và outer CV/external test |
| Chỉ báo epsilon loss | Không phản ánh metric nghiệp vụ | Báo MAE, RMSE, R² và residual |
| Coi coverage epsilon là prediction interval | Diễn giải sai độ bất định | Gọi đúng là tỷ lệ nằm trong epsilon-tube |
| Dùng kernel SVR cho dữ liệu rất lớn mà không xét chi phí | Training/inference tốn tài nguyên | Benchmark, thử LinearSVR hoặc mô hình khác |
| Bỏ qua cấu trúc nhóm/thời gian khi chia folds | Đánh giá lạc quan | Dùng GroupKFold hoặc TimeSeriesSplit phù hợp |

## 15. Quy trình thực hành xây dựng SVR

1. **Xác định bài toán:** biến mục tiêu, đơn vị y, thời điểm dự đoán và dung sai nghiệp vụ.
2. **Kiểm tra dữ liệu:** missing, outlier, số mẫu, số chiều và phân phối target.
3. **Xây baseline:** DummyRegressor, LinearRegression hoặc Ridge.
4. **Chuẩn hóa X:** dùng StandardScaler hoặc lựa chọn robust phù hợp trong Pipeline.
5. **Chọn kernel ban đầu:** linear nếu quan hệ gần tuyến tính; RBF nếu có lý do nghi ngờ phi tuyến.
6. **Định nghĩa grid:** C, epsilon và gamma; polynomial kernel cần thêm degree/coef0 nếu có giả thuyết.
7. **Chọn splitter:** KFold, GroupKFold hoặc TimeSeriesSplit theo tình huống triển khai.
8. **Tuning trong inner CV:** fit scaler và SVR riêng trong từng fold.
9. **Đánh giá độc lập:** nested CV hoặc external test chưa tham gia lựa chọn.
10. **Phân tích residual:** metric, vùng epsilon-tube, sai số theo nhóm và giai đoạn.
11. **Đánh giá chi phí:** thời gian fit, dự đoán, số support vectors và bộ nhớ.
12. **Fit mô hình cuối:** dùng toàn bộ dữ liệu phát triển sau khi đã chốt quy trình.
13. **Lưu và giám sát:** pipeline, tham số, schema, phiên bản dữ liệu và drift.

## 16. Bài tập tự luyện

### Bài 1 — Tính epsilon-insensitive loss

Một SVR dự đoán thời gian giao hàng. Epsilon = 1,5 giờ. Tính loss cho các cặp:

1. y = 8, f(x) = 7.
2. y = 8, f(x) = 9,5.
3. y = 8, f(x) = 11.
4. y = 8, f(x) = 5.

### Bài 2 — Diễn giải epsilon

Một mô hình dự đoán giá sản phẩm theo triệu đồng và dùng epsilon = 0,2.

1. Vùng epsilon-tube có độ rộng bao nhiêu quanh dự đoán?
2. Một quan sát sai lệch 0,15 triệu đồng có epsilon loss bao nhiêu?
3. Nếu đổi target sang đồng, epsilon tương đương là bao nhiêu?

### Bài 3 — Phân biệt C và epsilon

Hai SVR dùng cùng kernel:

- Mô hình A: C = 0,1; epsilon = 0,5.
- Mô hình B: C = 100; epsilon = 0,5.

1. Hai mô hình có cùng độ rộng epsilon-tube không?
2. Mô hình nào phạt vi phạm ngoài tube mạnh hơn?
3. Rủi ro khi C quá lớn là gì?

### Bài 4 — Ảnh hưởng của epsilon

Một nhóm tăng epsilon từ 0,05 lên 0,5 trong bài toán dự đoán nhu cầu.

1. Epsilon-tube thay đổi thế nào?
2. Vì sao số support vectors thường có thể giảm?
3. Nếu epsilon quá lớn, metric validation có thể thay đổi ra sao?

### Bài 5 — Chọn kernel và preprocessing

Một dataset có 8 đặc trưng số, trong đó một cột là thu nhập tính bằng đồng (giá trị hàng triệu), một cột là tỷ lệ từ 0 đến 1. Nhóm muốn thử RBF-SVR.

1. Vì sao cần scale X?
2. Vì sao gamma lớn có thể overfit?
3. Đặt StandardScaler ở đâu để tránh leakage?

### Bài 6 — Phát hiện lỗi khi scale target

Target gốc là thời gian giao hàng theo phút. Nhóm chuẩn hóa y bằng StandardScaler, sau đó dùng SVR epsilon = 10 vì muốn dung sai 10 phút.

1. Vì sao cấu hình này sai thang đo?
2. Nếu độ lệch chuẩn của y trên train là 50 phút, epsilon_scaled tương ứng với 10 phút là bao nhiêu?
3. Khi tuning trong TransformedTargetRegressor, grid epsilon cần dùng đơn vị nào?

### Bài 7 — Thiết kế đánh giá

Một nhóm thử 30 tổ hợp C, epsilon và gamma bằng GridSearchCV, sau đó báo best_score_ là kết quả cuối.

1. Vì sao điểm này có thể lạc quan?
2. Nested CV phân chia nhiệm vụ thế nào?
3. Nếu dùng TimeSeriesSplit ở outer CV nhưng KFold ngẫu nhiên ở inner CV cho bài dự báo tương lai, vấn đề nằm ở đâu?

---

## 17. Đáp án tự đối chiếu

**Bài 1.**

Dùng **Lε = max(0, |y − f(x)| − ε)** với ε = 1,5:

1. Sai số = 1; loss = **0**.
2. Sai số = 1,5; loss = **0**.
3. Sai số = 3; loss = **3 − 1,5 = 1,5**.
4. Sai số = 3; loss = **3 − 1,5 = 1,5**.

**Bài 2.**

1. Tube nằm từ f(x) − 0,2 đến f(x) + 0,2 triệu đồng; tổng bề rộng là 0,4 triệu đồng.
2. Sai số 0,15 nhỏ hơn epsilon nên loss = **0**.
3. 0,2 triệu đồng = **200.000 đồng**, vì đổi đơn vị y từ triệu đồng sang đồng thì epsilon phải nhân 1.000.000.

**Bài 3.**

1. Có. Cả hai có epsilon = 0,5 nên cùng độ rộng dung sai theo đơn vị y.
2. Mô hình B có C = 100 nên phạt slack/vi phạm ngoài tube mạnh hơn mô hình A.
3. C quá lớn có thể khiến mô hình cố khớp cả nhiễu và outlier, tăng độ phức tạp hoặc giảm khả năng tổng quát hóa.

**Bài 4.**

1. Tube rộng hơn mười lần theo đơn vị mục tiêu.
2. Nhiều điểm trước đây nằm ngoài hoặc gần biên tube có thể trở thành điểm nằm bên trong vùng không bị phạt; vì vậy ít điểm cần tác động tới nghiệm hơn trong nhiều tình huống.
3. Epsilon quá lớn có thể làm mô hình bỏ qua biến động có ý nghĩa, khiến RMSE/MAE validation tăng hoặc mô hình underfit. Cần kiểm tra trên validation.

**Bài 5.**

1. RBF dùng khoảng cách; thu nhập có thang đo lớn có thể chi phối khoảng cách so với tỷ lệ 0–1.
2. Gamma lớn làm ảnh hưởng của mỗi điểm rất cục bộ, hàm có thể uốn lượn theo dữ liệu train và học nhiễu.
3. Đặt StandardScaler trong Pipeline trước SVR để scaler được fit riêng trên phần train của từng fold.

**Bài 6.**

1. Sau StandardScaler, y có đơn vị độ lệch chuẩn, không còn là phút. Epsilon = 10 khi đó là 10 độ lệch chuẩn, không phải 10 phút.
2. ε_scaled = 10/50 = **0,2**.
3. Grid epsilon phải dùng **đơn vị target đã biến đổi** mà SVR nhận vào. Với ví dụ này, epsilon_scaled tương đương 10 phút là 0,2 nếu scale có standard deviation 50 phút.

**Bài 7.**

1. best_score_ là điểm CV tốt nhất trong số 30 cấu hình đã thử; việc chọn giá trị cao nhất có thể tận dụng biến động ngẫu nhiên của folds và tạo selection bias.
2. Inner CV chọn C, epsilon, gamma; outer CV đánh giá quy trình lựa chọn trên outer-test chưa tham gia tuning.
3. Inner KFold ngẫu nhiên có thể trộn dữ liệu tương lai vào train khi đánh giá một mốc quá khứ, khiến việc chọn tham số không mô phỏng đúng dự báo tương lai. Cả hai vòng cần tôn trọng thứ tự thời gian.

## 18. Ghi nhớ

- **SVR** tìm hàm hồi quy có độ phức tạp được kiểm soát và dùng epsilon-tube quanh hàm dự đoán.
- **Epsilon-insensitive loss** bằng 0 khi sai số tuyệt đối không vượt ε; chỉ phần sai số vượt epsilon mới bị phạt.
- **Epsilon** là độ rộng dung sai theo đơn vị của target y; scale y sẽ làm thay đổi đơn vị epsilon.
- **C** điều khiển mức phạt vi phạm ngoài tube: C lớn phạt mạnh hơn, C nhỏ cho phép vi phạm nhiều hơn.
- **Kernel** quyết định cách mô hình biểu diễn quan hệ; RBF cần scale X và tuning gamma.
- Đặt scaler và mọi bước tiền xử lý trong Pipeline; tuning C, epsilon, gamma bằng inner CV.
- Dùng outer CV hoặc external test để đánh giá quy trình đã lựa chọn; chọn splitter phù hợp nhóm/thời gian.
- Đánh giá bằng MAE, RMSE, R², residual và chi phí tính toán; epsilon coverage không phải prediction interval.
- So sánh với baseline tuyến tính và cân nhắc số support vectors, latency, dữ liệu và khả năng vận hành.

SVR hữu ích khi muốn kiểm soát độ phức tạp của hàm hồi quy và chấp nhận một vùng sai số nhỏ theo ý nghĩa nghiệp vụ. Chất lượng mô hình phụ thuộc vào việc chọn **epsilon theo đúng đơn vị mục tiêu**, cân bằng với C, chọn kernel phù hợp và đánh giá trên dữ liệu chưa tham gia tuning.
