# Đánh giá cải thiện từ tiền xử lý và xây dựng đặc trưng

## Mục tiêu

Sau bài học này, người học có thể:

- Thiết kế thí nghiệm để xác định tiền xử lý hoặc kỹ thuật xây dựng đặc trưng có thực sự cải thiện mô hình hay không.
- Xây dựng đường cơ sở (baseline), các biến thể thí nghiệm và phép so sánh có kiểm soát.
- Ngăn rò rỉ dữ liệu bằng cách đặt các bước học từ dữ liệu bên trong pipeline và chỉ fit trên phần huấn luyện của từng lần chia.
- Chọn metric phù hợp, so sánh kết quả trên cùng các fold và diễn giải mức cải thiện theo cả ý nghĩa thống kê lẫn ý nghĩa thực tế.
- Phân tích sai số, độ ổn định, chi phí và khả năng khái quát hóa trước khi kết luận một thay đổi là đáng giữ lại.

## 1. Vì sao cần đánh giá riêng tác động của tiền xử lý và đặc trưng?

Trong một dự án học máy, mô hình không chỉ phụ thuộc thuật toán. Kết quả còn chịu ảnh hưởng của cách dữ liệu được làm sạch, cách xử lý giá trị thiếu, mã hóa biến phân loại, chuẩn hóa thang đo và cách tạo đặc trưng từ dữ liệu ban đầu.

Ví dụ, một mô hình dự đoán khách hàng có rời bỏ dịch vụ hay không có thể sử dụng các trường như số lần đăng nhập, số lần liên hệ hỗ trợ và thời gian sử dụng dịch vụ. Nhóm phát triển có thể thử:

- Điền giá trị thiếu bằng trung vị thay vì loại bỏ bản ghi.
- Chuẩn hóa các biến số có thang đo rất khác nhau.
- Mã hóa biến phân loại bằng one-hot encoding.
- Tạo đặc trưng như số lần đăng nhập trung bình mỗi tuần hoặc tỷ lệ thay đổi số lần sử dụng.
- Tạo đặc trưng tương tác giữa thời gian sử dụng và mức độ hoạt động gần đây.

Một kết quả tốt hơn sau khi thay đổi đồng thời nhiều bước chưa cho biết bước nào tạo ra cải thiện. Mô hình có thể tốt hơn do một đặc trưng mới, do cách xử lý dữ liệu thiếu, do thay đổi siêu tham số hoặc đơn giản do biến động ngẫu nhiên của phép chia dữ liệu. Vì vậy, cần thiết kế so sánh có kiểm soát để tách các nguyên nhân này.

Trong phạm vi học máy cổ điển, bài học này tập trung vào việc chuyển bài toán thực tế thành bài toán dự đoán, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình. Mục tiêu không chỉ là tìm cấu hình có metric cao nhất mà còn là hiểu cải thiện đến từ đâu, có lặp lại được hay không và có còn đúng trên dữ liệu mới hay không.

## 2. Xây dựng đường cơ sở và xác định câu hỏi thí nghiệm

### 2.1. Baseline là mốc tham chiếu

Baseline là quy trình đơn giản, hợp lý và có thể tái lập để làm mốc so sánh. Baseline không nhất thiết là mô hình ngây thơ nhất; nó phải đủ đúng về mặt quy trình để kết quả có ý nghĩa. Ví dụ, baseline có thể gồm:

- Một cách chia dữ liệu phù hợp với bối cảnh.
- Xử lý giá trị thiếu và mã hóa biến phân loại ở mức tối thiểu.
- Một mô hình chuẩn như Logistic Regression, Decision Tree hoặc Random Forest.
- Một metric chính đã được xác định trước.
- Một tập validation hoặc quy trình cross-validation cố định.

Không thay đổi baseline giữa chừng chỉ để làm cho một biến thể mới có vẻ tốt hơn. Nếu phát hiện lỗi trong baseline, cần sửa quy trình và chạy lại tất cả biến thể có liên quan trên cùng điều kiện.

### 2.2. Viết câu hỏi có thể kiểm chứng

Một câu hỏi tốt nêu rõ thay đổi và kết quả kỳ vọng. Ví dụ:

> Với cùng dữ liệu, mô hình, cách chia và ngân sách tìm siêu tham số, việc chuẩn hóa các biến số có cải thiện ROC-AUC so với chỉ điền giá trị thiếu hay không?

Hoặc:

> Khi giữ nguyên quy trình tiền xử lý, việc thêm đặc trưng tương tác bậc hai có cải thiện khả năng phát hiện lớp dương mà không làm tăng quá nhiều thời gian huấn luyện hay không?

Tránh câu hỏi chung chung như “pipeline mới có tốt hơn không?” vì pipeline mới có thể thay đổi đồng thời nhiều yếu tố và khiến kết luận khó quy nguyên nhân.

### 2.3. Tách các nhóm thay đổi

Một thiết kế theo từng tầng giúp đọc kết quả dễ hơn:

| Mã | Cấu hình | Câu hỏi được trả lời |
|---|---|---|
| B0 | Baseline với tiền xử lý cơ bản | Mốc tham chiếu ban đầu là gì? |
| P1 | B0 cộng thay đổi tiền xử lý | Chỉ riêng thay đổi tiền xử lý có ích không? |
| F1 | P1 cộng đặc trưng mới | Đặc trưng mới có tạo thêm giá trị không? |
| A1 | Loại bỏ một nhóm đặc trưng khỏi F1 | Nhóm đặc trưng đó có đóng góp cần thiết không? |

Nếu muốn đánh giá riêng ảnh hưởng của tiền xử lý và xây dựng đặc trưng, có thể dùng thiết kế 2 × 2:

| | Đặc trưng ban đầu | Đặc trưng mở rộng |
|---|---|---|
| Tiền xử lý cơ bản | B0 | F1 |
| Tiền xử lý cải tiến | P1 | P1 + F1 |

Thiết kế này cho phép xem liệu tác động của đặc trưng mới có phụ thuộc vào cách tiền xử lý hay không. Chẳng hạn, phép biến đổi log có thể giúp một đặc trưng tương tác hoạt động tốt hơn, nhưng bản thân đặc trưng tương tác có thể không hữu ích khi dữ liệu còn nhiều ngoại lệ.

## 3. Những thay đổi cần đánh giá

### 3.1. Xử lý giá trị thiếu

Các lựa chọn phổ biến gồm:

- Loại bỏ hàng hoặc cột có quá nhiều giá trị thiếu khi việc loại bỏ không làm sai lệch quần thể mục tiêu.
- Điền trung vị cho biến số có phân phối lệch hoặc có ngoại lệ.
- Điền trung bình khi phân phối và ý nghĩa dữ liệu phù hợp.
- Điền giá trị phổ biến nhất hoặc một nhãn riêng cho biến phân loại.
- Tạo cờ cho biết giá trị ban đầu có bị thiếu hay không nếu chính sự thiếu hụt mang thông tin.

Không có chiến lược điền thiếu tốt nhất cho mọi bài toán. Cần so sánh trên cùng các fold và kiểm tra xem tỷ lệ thiếu có khác biệt giữa các nhóm hoặc theo thời gian hay không. Bộ điền thiếu phải được fit trên tập huấn luyện của mỗi fold; nếu fit trên toàn bộ dữ liệu trước khi chia, thông tin từ validation hoặc test đã đi vào quá trình học.

### 3.2. Mã hóa biến phân loại

One-hot encoding thường phù hợp với biến danh mục không có thứ tự tự nhiên. Ordinal encoding chỉ nên dùng khi thứ tự có ý nghĩa và được định nghĩa đúng. Với biến có nhiều giá trị hiếm, có thể cân nhắc gom nhóm giá trị hiếm hoặc phương pháp mã hóa khác, nhưng mọi quy tắc học từ tần suất dữ liệu phải được fit trong fold huấn luyện.

Khi dữ liệu triển khai có thể xuất hiện danh mục mới, cấu hình mã hóa cần xử lý được giá trị chưa từng thấy, ví dụ `handle_unknown="ignore"` với `OneHotEncoder` trong scikit-learn.

### 3.3. Chuẩn hóa và biến đổi biến số

Chuẩn hóa thường quan trọng với mô hình dựa trên khoảng cách hoặc mô hình tuyến tính có regularization, ví dụ KNN, SVM và Logistic Regression. Cây quyết định và nhiều mô hình dựa trên cây thường ít nhạy với đơn vị đo hơn, do cách chúng chọn ngưỡng chia.

Các lựa chọn có thể so sánh gồm:

- StandardScaler: đưa biến về trung bình gần 0 và độ lệch chuẩn gần 1.
- RobustScaler: dùng trung vị và khoảng tứ phân vị, có thể phù hợp hơn khi có ngoại lệ.
- Biến đổi log hoặc biến đổi lũy thừa: giảm độ lệch của một số biến dương, nếu phép biến đổi phù hợp về mặt miền giá trị.
- Binning: chia biến liên tục thành các khoảng khi quan hệ với mục tiêu có dạng ngưỡng hoặc cần mô hình đơn giản hơn.

Phải cân nhắc ý nghĩa và đơn vị của biến sau biến đổi. Ví dụ, logarit của doanh thu có thể giúp mô hình học quan hệ theo tỷ lệ, nhưng không thể áp dụng trực tiếp cho giá trị âm nếu chưa xác định cách xử lý hợp lệ.

### 3.4. Xây dựng đặc trưng

Đặc trưng mới nên xuất phát từ giả thuyết về bài toán và chỉ sử dụng thông tin có sẵn tại thời điểm dự đoán. Một số nhóm thường gặp:

- **Tỷ lệ:** số sự kiện trên mỗi ngày hoạt động, số lỗi trên mỗi giao dịch.
- **Tổng hợp theo cửa sổ:** số lần đăng nhập trong 7 ngày gần nhất, doanh thu trong 30 ngày trước thời điểm dự đoán.
- **Độ thay đổi:** chênh lệch hoặc phần trăm thay đổi so với kỳ trước.
- **Tương tác:** tích hoặc tỷ số giữa hai đặc trưng có ý nghĩa nghiệp vụ.
- **Đặc trưng thời gian:** thứ trong tuần, tháng, khoảng cách từ sự kiện gần nhất, thời gian kể từ khi đăng ký.
- **Đặc trưng miền:** tỷ lệ sử dụng hạn mức, số giao dịch bất thường so với mức thông thường của đối tượng.

Đặc trưng tổng hợp theo cửa sổ phải được tính bằng dữ liệu trước thời điểm dự đoán. Nếu dự đoán rời bỏ tại ngày D, không được dùng số lần liên hệ hỗ trợ phát sinh sau ngày D để tạo đặc trưng. Đây là nguồn rò rỉ dữ liệu rất phổ biến.

### 3.5. Giảm số chiều và chọn đặc trưng

Việc tạo nhiều đặc trưng không đồng nghĩa mô hình tốt hơn. Đặc trưng dư thừa có thể làm tăng nhiễu, thời gian tính toán và nguy cơ overfitting. Có thể đánh giá bằng ablation: lần lượt bỏ một nhóm đặc trưng hoặc một họ biến đổi, sau đó đo thay đổi metric trên cùng các fold.

Nếu chọn đặc trưng dựa trên nhãn, bước chọn đặc trưng phải nằm bên trong pipeline hoặc được thực hiện riêng trong từng fold huấn luyện. Chọn đặc trưng một lần trên toàn bộ dữ liệu rồi mới cross-validation sẽ làm rò rỉ thông tin nhãn.

## 4. Thiết kế so sánh công bằng

Để quy kết cải thiện cho đúng thay đổi, các yếu tố khác cần được giữ nhất quán hoặc được kiểm soát rõ ràng.

### 4.1. Dùng cùng dữ liệu và cùng cách chia

Các biến thể phải được đánh giá trên cùng tập quan sát và cùng fold. Nếu mỗi mô hình được chia dữ liệu ngẫu nhiên khác nhau, chênh lệch metric có thể đến từ độ khó của fold thay vì thay đổi pipeline.

Chọn chiến lược chia phù hợp:

- `StratifiedKFold` cho phân loại khi cần giữ tỷ lệ lớp giữa các fold.
- `KFold` cho hồi quy khi các quan sát độc lập và không cần ràng buộc nhóm hoặc thời gian.
- `GroupKFold` hoặc biến thể phân tầng theo nhóm khi nhiều hàng thuộc cùng một khách hàng, bệnh nhân, thiết bị hoặc đơn vị; một nhóm không được xuất hiện ở cả train và validation nếu mục tiêu là tổng quát hóa sang nhóm mới.
- `TimeSeriesSplit` hoặc chia theo mốc thời gian cho dữ liệu chuỗi thời gian; không xáo trộn tương lai vào quá khứ.

### 4.2. Đặt tiền xử lý trong pipeline

Mọi bước cần ước lượng tham số từ dữ liệu, như điền thiếu, chuẩn hóa, mã hóa theo tần suất, chọn đặc trưng hoặc giảm chiều, phải được fit chỉ trên phần huấn luyện của fold hiện tại. Pipeline giúp tự động hóa quy tắc này.

Một lỗi thường gặp là chuẩn hóa toàn bộ `X` trước khi gọi cross-validation. Dù chuẩn hóa không dùng trực tiếp nhãn, trung bình và độ lệch chuẩn của validation đã tác động đến phép biến đổi. Điều đó làm quy trình đánh giá không còn mô phỏng đúng việc gặp dữ liệu mới.

### 4.3. Giữ mô hình và ngân sách tìm kiếm nhất quán

Khi muốn đo tác động của tiền xử lý hoặc đặc trưng, nên giữ thuật toán và siêu tham số cố định ở vòng so sánh đầu tiên. Nếu mỗi biến thể được tinh chỉnh với ngân sách rất khác nhau, không thể biết cải thiện đến từ dữ liệu hay từ quá trình tìm kiếm.

Sau vòng so sánh có kiểm soát, có thể tinh chỉnh từng cấu hình tốt nhất bằng cùng một chiến lược và ngân sách. Nếu lựa chọn cấu hình dựa trên cross-validation rồi báo cáo chính điểm cross-validation đó như kết quả cuối cùng, ước lượng có thể lạc quan do đã chọn cấu hình tốt nhất trên chính các fold đó. Với bài toán cần ước lượng tổng quát hóa nghiêm ngặt, dùng nested cross-validation hoặc giữ một tập test cuối cùng chưa được dùng trong lựa chọn.

### 4.4. Cố định các yếu tố vận hành

Ghi nhận phiên bản dữ liệu, quy tắc lọc, seed, thư viện, phần cứng, thời gian huấn luyện và ngân sách tìm kiếm. Nếu có tính ngẫu nhiên trong thuật toán, dùng cùng seed khi có thể và lặp lại nhiều seed khi biến động đó có ý nghĩa. Không loại bỏ một lần chạy bất lợi nếu không có tiêu chí loại bỏ được xác định trước.

## 5. Chọn metric trước khi chạy thí nghiệm

Metric phải phản ánh mục tiêu thực tế. Không nên chọn metric sau khi đã xem kết quả chỉ vì nó làm nổi bật cấu hình mong muốn.

### 5.1. Phân loại

| Metric | Khi hữu ích | Giới hạn cần nhớ |
|---|---|---|
| Accuracy | Các lớp tương đối cân bằng và chi phí sai lầm tương đương | Có thể gây hiểu nhầm khi dữ liệu mất cân bằng. |
| Precision | Muốn giảm dự đoán dương tính giả | Có thể giảm nếu tăng recall. |
| Recall | Muốn hạn chế bỏ sót lớp dương | Có thể tăng bằng cách dự đoán dương tính nhiều hơn, làm precision giảm. |
| F1 | Cần cân bằng precision và recall ở một ngưỡng | Không phản ánh trực tiếp chất lượng xác suất và phụ thuộc ngưỡng. |
| ROC-AUC | Đánh giá khả năng xếp hạng qua nhiều ngưỡng | Có thể trông tốt trong dữ liệu rất mất cân bằng dù hiệu quả ở lớp hiếm chưa đủ. |
| PR-AUC / Average Precision | Quan tâm đến lớp dương hiếm và precision-recall | Phụ thuộc tỷ lệ lớp dương trong dữ liệu đánh giá. |
| Log loss | Cần đánh giá chất lượng xác suất và phạt dự đoán tự tin nhưng sai | Nhạy với xác suất cực đoan; cần xác suất có ý nghĩa. |

Với dữ liệu mất cân bằng, thường cần xem precision, recall, PR-AUC và confusion matrix thay vì chỉ accuracy. Nếu quyết định cuối cùng dùng một ngưỡng khác 0,5, ngưỡng đó phải được chọn trên validation hoặc dự đoán out-of-fold, không chọn bằng tập test cuối.

### 5.2. Hồi quy

| Metric | Cách hiểu | Lưu ý |
|---|---|---|
| MAE | Sai số tuyệt đối trung bình, cùng đơn vị với mục tiêu | Dễ diễn giải và ít nhạy với ngoại lệ hơn RMSE. |
| RMSE | Căn bậc hai của sai số bình phương trung bình | Phạt sai số lớn mạnh hơn MAE. |
| R² | Mức cải thiện tương đối so với dự đoán bằng trung bình trên tập đánh giá | Có thể âm khi mô hình kém hơn mốc đó; không phải phần trăm độ chính xác. |

### 5.3. Metric chính và metric bảo vệ

Nên chọn một metric chính để xếp hạng và một số metric bảo vệ để tránh tối ưu lệch. Ví dụ, tối ưu PR-AUC nhưng đặt ràng buộc recall không thấp hơn một ngưỡng nghiệp vụ; hoặc giảm MAE nhưng không cho phép sai số ở nhóm quan trọng tăng quá mức.

Ngoài chất lượng dự đoán, có thể theo dõi:

- Thời gian fit và thời gian dự đoán.
- Dung lượng mô hình và số lượng đặc trưng.
- Tỷ lệ dữ liệu không thể xử lý hoặc danh mục chưa biết.
- Độ ổn định của metric theo fold, thời gian và phân khúc.
- Mức độ dễ triển khai, giám sát và giải thích.

## 6. Thực hành: so sánh tiền xử lý và đặc trưng trong scikit-learn

Ví dụ sau là bài toán phân loại nhị phân. Giả sử `X_train` là DataFrame chứa các cột số và phân loại; `y_train` là nhãn 0/1. Danh sách `numeric_features` và `categorical_features` được xác định từ schema dữ liệu, không dựa vào tập test.

Ta so sánh ba cấu hình với cùng Logistic Regression và cùng fold:

1. `baseline`: điền thiếu; mã hóa biến phân loại; giữ nguyên thang đo biến số.
2. `preprocessed`: cùng cách điền thiếu và mã hóa, đồng thời chuẩn hóa biến số.
3. `engineered`: tiền xử lý như cấu hình thứ hai và thêm các tổ hợp đa thức bậc hai cho biến số.

```python
import numpy as np

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, PolynomialFeatures, StandardScaler

# Các cột này phải tồn tại trong X_train.
numeric_features = ["age", "monthly_usage", "support_contacts"]
categorical_features = ["plan_type", "region"]

numeric_basic = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
])

numeric_scaled = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

numeric_engineered = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("polynomial", PolynomialFeatures(degree=2, include_bias=False)),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

def make_preprocessor(numeric_pipeline):
    return ColumnTransformer([
        ("numeric", numeric_pipeline, numeric_features),
        ("categorical", categorical_pipeline, categorical_features),
    ])

models = {
    "baseline": Pipeline([
        ("preprocess", make_preprocessor(numeric_basic)),
        ("classifier", LogisticRegression(max_iter=2000)),
    ]),
    "preprocessed": Pipeline([
        ("preprocess", make_preprocessor(numeric_scaled)),
        ("classifier", LogisticRegression(max_iter=2000)),
    ]),
    "engineered": Pipeline([
        ("preprocess", make_preprocessor(numeric_engineered)),
        ("classifier", LogisticRegression(max_iter=2000)),
    ]),
}

# Dùng cùng các fold để so sánh từng cặp cấu hình.
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
folds = list(cv.split(X_train, y_train))

# Ví dụ giả định nhãn dương là 1 và bài toán có đúng hai lớp.
scoring = {
    "roc_auc": "roc_auc",
    "average_precision": "average_precision",
    "f1": "f1",
    "precision": "precision",
    "recall": "recall",
}

results = {}
for name, model in models.items():
    results[name] = cross_validate(
        model,
        X_train,
        y_train,
        cv=folds,
        scoring=scoring,
        n_jobs=-1,
        return_train_score=False,
    )

for name, scores in results.items():
    print(
        name,
        "ROC-AUC:", np.mean(scores["test_roc_auc"]),
        "PR-AUC:", np.mean(scores["test_average_precision"]),
        "F1:", np.mean(scores["test_f1"]),
    )

# Chênh lệch ROC-AUC theo từng fold giữa hai cấu hình.
delta = (
    results["engineered"]["test_roc_auc"]
    - results["preprocessed"]["test_roc_auc"]
)
print("ROC-AUC delta theo fold:", delta)
print("ROC-AUC delta trung bình:", delta.mean())
```

Trong ví dụ, `engineered` so với `preprocessed` giúp đánh giá tác động tăng thêm của đặc trưng đa thức khi các bước tiền xử lý cơ bản đã giống nhau. `preprocessed` so với `baseline` giúp xem chuẩn hóa biến số có hữu ích với mô hình tuyến tính này hay không. Với mô hình cây, phép so sánh chuẩn hóa có thể cho kết quả khác vì cây thường không cần biến số cùng thang đo.

Các tên cột trong đoạn mã là ví dụ. Cần thay bằng cột thực tế và xác nhận rằng mọi đặc trưng đều có thể tính tại thời điểm dự đoán. Nếu có nhiều lớp, cần đổi scorer, chẳng hạn dùng `f1_macro` và cấu hình ROC-AUC phù hợp với bài toán nhiều lớp. Nếu nhãn dương không phải 1 hoặc có quy tắc nghiệp vụ riêng, phải xác định rõ `pos_label` và metric tương ứng.

Đoạn mã minh họa quy trình so sánh cross-validation, chưa phải toàn bộ quy trình triển khai. Sau khi chọn cấu hình bằng validation, huấn luyện lại pipeline trên toàn bộ tập train và đánh giá đúng một lần trên tập test cuối cùng đã được giữ riêng. Không dùng kết quả test để tiếp tục sửa đặc trưng hoặc chọn mô hình.

## 7. Đọc chênh lệch kết quả

### 7.1. So sánh trên cùng fold

Giả sử metric chính là ROC-AUC và hai cấu hình A, B được đánh giá trên cùng năm fold. Với mỗi fold, tính:

\[
\Delta_k = m_{B,k} - m_{A,k}
\]

Sau đó xem trung bình chênh lệch:

\[
\overline{\Delta}=\frac{1}{K}\sum_{k=1}^{K}\Delta_k
\]

So sánh theo cặp giúp loại bớt ảnh hưởng do fold này dễ hoặc khó hơn fold khác. Tuy nhiên, các fold trong cross-validation có phần dữ liệu huấn luyện chồng lấn; không nên coi chúng là những mẫu độc lập hoàn toàn để áp dụng tùy tiện một kiểm định t thông thường.

### 7.2. Phân biệt điểm phần trăm và phần trăm tương đối

Nếu ROC-AUC tăng từ 0,80 lên 0,83 thì chênh lệch tuyệt đối là 0,03, thường diễn đạt là tăng 3 điểm phần trăm trên thang ROC-AUC. Mức tăng tương đối so với 0,80 là 3,75%. Hai cách diễn đạt này khác nhau.

Với metric lỗi như MAE, chiều tốt hơn là giảm. Nếu MAE giảm từ 10 xuống 9,4 thì mức giảm tuyệt đối là 0,6 đơn vị và mức giảm tương đối là 6%. Luôn ghi rõ metric, đơn vị, chiều cải thiện và tập dữ liệu đánh giá.

### 7.3. Không chỉ nhìn trung bình

Một biến thể có metric trung bình cao hơn nhưng dao động mạnh giữa các fold có thể kém tin cậy hơn biến thể có kết quả ổn định. Cần xem:

- Điểm số từng fold và độ phân tán.
- Chênh lệch theo cặp trên cùng fold.
- Kết quả theo seed hoặc lần lặp nếu thuật toán có độ ngẫu nhiên đáng kể.
- Hiệu năng theo nhóm người dùng, khu vực, thiết bị hoặc giai đoạn thời gian.
- Metric bảo vệ và chi phí tính toán.

Không dùng một ngưỡng chênh lệch tùy ý như “tăng ít nhất 1% là tốt” cho mọi bài toán. Mức cải thiện có ý nghĩa phải gắn với chi phí sai lầm, quy mô dữ liệu, độ bất định và lợi ích nghiệp vụ.

### 7.4. Khi cần kiểm định hoặc khoảng tin cậy

Nếu cần định lượng độ bất định, có thể dùng bootstrap trên các quan sát của một tập đánh giá độc lập, lấy mẫu theo cặp để giữ cùng bản ghi cho hai mô hình. Với dữ liệu có nhóm hoặc cấu trúc thời gian, bootstrap cũng phải giữ cấu trúc đó, ví dụ lấy mẫu theo khách hàng hoặc khối thời gian.

Trong cross-validation lặp lại, có thể báo cáo phân bố chênh lệch qua các lần lặp và dùng phương pháp so sánh phù hợp với thiết kế. Không nên diễn giải khoảng trung bình ± một độ lệch chuẩn của các fold như khoảng tin cậy chuẩn nếu giả định độc lập không đúng. Nếu thực hiện nhiều phép thử trên nhiều nhóm đặc trưng, cần lưu ý vấn đề so sánh nhiều lần và tránh chọn kết quả may mắn.

## 8. Phân tích sai số để hiểu vì sao có cải thiện

Metric tổng hợp chỉ cho biết kết quả thay đổi bao nhiêu. Phân tích sai số giúp xác định thay đổi đó đến từ đâu.

### 8.1. Xem confusion matrix và loại lỗi

Với phân loại, so sánh số false positive và false negative trước và sau thay đổi. Một đặc trưng mới có thể làm recall tăng nhưng precision giảm. Nếu chi phí bỏ sót cao hơn chi phí cảnh báo nhầm, sự đánh đổi đó có thể chấp nhận được; ngược lại, nó có thể không phù hợp.

### 8.2. Kiểm tra theo phân khúc

Tính metric trên các nhóm quan trọng như khách hàng mới/cũ, vùng địa lý hoặc kênh giao dịch. Cần đủ số quan sát trong mỗi nhóm để tránh kết luận từ mẫu quá nhỏ. Một cải thiện tổng thể có thể che giấu suy giảm lớn ở một nhóm nhỏ.

### 8.3. Kiểm tra các quan sát thay đổi dự đoán

Tìm những quan sát mà cấu hình mới đổi dự đoán so với baseline. Kiểm tra xem đặc trưng mới có giá trị hợp lý, có sẵn trước thời điểm dự đoán và có liên quan đến sai số đã biết hay không. Với hồi quy, so sánh phần dư; với phân loại, xem xác suất dự đoán, ngưỡng và loại lỗi.

### 8.4. Kiểm tra độ nhạy với dữ liệu

Thử đánh giá theo giai đoạn thời gian hoặc nhóm dữ liệu khác nhau. Nếu cải thiện chỉ xuất hiện ở một khoảng thời gian, cần tìm nguyên nhân như thay đổi chính sách, mùa vụ, cách ghi nhận dữ liệu hoặc phân phối mục tiêu. Không nên xem một phép chia ngẫu nhiên là bằng chứng đầy đủ cho dữ liệu tương lai.

## 9. Những lỗi thiết kế thí nghiệm thường gặp

### 9.1. Rò rỉ dữ liệu

Các ví dụ điển hình:

- Điền thiếu hoặc chuẩn hóa trên toàn bộ dữ liệu trước khi chia fold.
- Chọn đặc trưng bằng toàn bộ nhãn rồi mới cross-validation.
- Tạo đặc trưng tổng hợp dùng dữ liệu sau thời điểm dự đoán.
- Để bản ghi của cùng một khách hàng xuất hiện ở cả train và validation khi mục tiêu là dự đoán cho khách hàng mới.
- Điều chỉnh ngưỡng dự đoán bằng tập test.

Khắc phục bằng cách xác định thời điểm dự đoán, thiết kế phép chia phù hợp và đưa mọi bước học từ dữ liệu vào pipeline bên trong quy trình đánh giá.

### 9.2. Thay đổi quá nhiều yếu tố cùng lúc

Nếu một thử nghiệm đồng thời đổi cách điền thiếu, chuẩn hóa, mã hóa, tạo tương tác và thuật toán, kết quả không thể chỉ ra thành phần tạo ra khác biệt. Dùng ablation hoặc thiết kế theo tầng để tách từng nhóm thay đổi. Sau đó mới kiểm tra cấu hình kết hợp.

### 9.3. Chọn metric không phù hợp

Accuracy cao có thể vô nghĩa khi lớp dương hiếm. RMSE giảm có thể che giấu việc sai số ở một nhóm tăng mạnh. Xác định metric chính và metric bảo vệ từ mục tiêu nghiệp vụ trước khi chạy.

### 9.4. Tối ưu quá mức trên validation

Thử quá nhiều biến thể rồi chỉ báo cáo cấu hình tốt nhất có thể làm kết quả validation lạc quan. Ghi lại toàn bộ thử nghiệm, giới hạn ngân sách, dùng nested cross-validation khi cần ước lượng không thiên lệch hơn và giữ test cuối cùng độc lập.

### 9.5. Bỏ qua chi phí và khả năng vận hành

Một pipeline tăng nhẹ metric nhưng tạo hàng nghìn đặc trưng, tốn thời gian dự đoán hoặc khó tính dữ liệu trong môi trường thật có thể không đáng triển khai. Đánh giá cả chi phí tạo đặc trưng, độ trễ, dung lượng, độ bền khi gặp giá trị mới và khả năng giám sát.

### 9.6. Không lưu lại cấu hình

Nếu không lưu phiên bản dữ liệu, danh sách đặc trưng, tham số tiền xử lý, seed và metric từng fold, nhóm khác khó tái lập kết quả. Mỗi thí nghiệm nên có mã định danh và cấu hình được lưu cùng kết quả.

## 10. Mẫu bảng báo cáo thí nghiệm

Một bảng báo cáo ngắn có thể gồm:

| Thí nghiệm | Thay đổi | Metric chính (mean ± độ phân tán) | Metric bảo vệ | Thời gian fit | Kết luận |
|---|---|---|---|---|---|
| B0 | Baseline | Điền kết quả | Điền kết quả | Điền kết quả | Mốc tham chiếu |
| P1 | Thay đổi tiền xử lý | Điền kết quả | Điền kết quả | Điền kết quả | Có/không cải thiện |
| F1 | Thêm nhóm đặc trưng | Điền kết quả | Điền kết quả | Điền kết quả | Có/không cải thiện |
| A1 | Ablation một nhóm đặc trưng | Điền kết quả | Điền kết quả | Điền kết quả | Nhóm đó có cần thiết không? |

Kèm theo bảng, báo cáo nên nêu rõ:

- Định nghĩa mục tiêu và thời điểm dự đoán.
- Nguồn, phiên bản và khoảng thời gian của dữ liệu.
- Chiến lược chia dữ liệu, số fold và seed.
- Pipeline và các bước fit trong từng fold.
- Metric chính, metric bảo vệ và ngưỡng quyết định nếu có.
- Chênh lệch so với baseline, độ bất định và các nhóm bị ảnh hưởng.
- Giới hạn đã biết và điều kiện cần kiểm tra trước khi triển khai.

## 11. Quy trình ra quyết định

Có thể dùng trình tự sau cho mỗi vòng so sánh:

1. **Xác định mục tiêu:** nêu rõ dự đoán nào cần cải thiện, metric nào quan trọng và chi phí của từng loại lỗi.
2. **Tạo baseline:** xây dựng pipeline đơn giản, đánh giá đúng cách và lưu kết quả từng fold.
3. **Đặt giả thuyết:** mô tả thay đổi tiền xử lý hoặc đặc trưng và lý do kỳ vọng nó hữu ích.
4. **Thiết kế phép chia:** chọn stratified, group hoặc time-based split theo cấu trúc dữ liệu.
5. **Chạy so sánh có kiểm soát:** dùng cùng fold, mô hình, ngân sách và điều kiện vận hành.
6. **Phân tích chênh lệch:** xem metric chính, metric bảo vệ, độ ổn định và loại lỗi.
7. **Thực hiện ablation:** loại bỏ từng nhóm thay đổi để xác định thành phần thực sự đóng góp.
8. **Xác nhận ngoài mẫu:** sau khi chốt cấu hình, đánh giá trên test độc lập hoặc giai đoạn tương lai chưa được dùng trong lựa chọn.
9. **Đánh giá khả năng triển khai:** kiểm tra độ trễ, chi phí, dữ liệu thiếu, giá trị mới và khả năng tái tạo đặc trưng.
10. **Ghi quyết định:** giữ, loại bỏ hoặc cần thêm bằng chứng; nêu rõ lý do và điều kiện áp dụng.

## Kết luận

Đánh giá cải thiện từ tiền xử lý và xây dựng đặc trưng là một bài toán thiết kế thực nghiệm. Baseline rõ ràng, phép chia phù hợp, pipeline chống rò rỉ và so sánh trên cùng fold giúp quy kết thay đổi chính xác hơn. Metric phải phản ánh mục tiêu thực tế; kết quả cần được đọc cùng độ ổn định, phân tích sai số, hiệu năng theo nhóm và chi phí vận hành. Một thay đổi chỉ nên được giữ lại khi cải thiện có thể lặp lại trên dữ liệu chưa thấy, phù hợp với mục tiêu và có thể triển khai đáng tin cậy.
