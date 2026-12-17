# Kết hợp Pipeline và ColumnTransformer trong scikit-learn

## 1. Vì sao cần kết hợp hai công cụ?

Trong **AI_MACHINE_LEARNING**, một bài toán học máy thực tế không kết thúc ở việc gọi phương thức huấn luyện mô hình. Trước đó, dữ liệu thường cần được chia tập, xử lý giá trị thiếu, chuẩn hóa số, mã hóa dữ liệu phân loại và xây dựng đặc trưng. Sau đó ta phải so sánh mô hình, đánh giá sai số và khả năng khái quát hóa trên dữ liệu chưa thấy.

Ví dụ, bài toán **dự đoán khách hàng có rời bỏ dịch vụ trong tháng tới hay không** có thể sử dụng:

- **age**, **spend_30d**, **sessions_30d**: thuộc tính số, có thể chứa giá trị thiếu hoặc có thang đo khác nhau.
- **channel**, **region**: thuộc tính phân loại (category), cần mã hóa trước khi dùng với nhiều mô hình.
- **churn_next_month**: nhãn đích 0/1, không được đưa vào đầu vào của bộ biến đổi đặc trưng.

Nếu chuẩn hóa toàn bộ dữ liệu trước khi tách train/test, thông tin thống kê từ tập test có thể ảnh hưởng quá trình huấn luyện. Nếu mã hóa các cột category khác nhau bằng thao tác thủ công không đồng bộ, thứ tự và số cột giữa lúc học và lúc dự đoán có thể lệch nhau. Hai đối tượng **Pipeline** và **ColumnTransformer** giúp biểu diễn toàn bộ quy trình này thành một bộ xử lý có thể huấn luyện, kiểm định và sử dụng lại.

Sau bài học, người học có thể:

1. Phân biệt vai trò **Pipeline** (chuỗi bước theo thứ tự) với **ColumnTransformer** (các nhánh biến đổi cho các nhóm cột).
2. Xây dựng quy trình xử lý riêng cho dữ liệu số và dữ liệu phân loại, rồi ghép với bộ phân loại.
3. Chia dữ liệu trước khi học các phép biến đổi và kiểm định chéo toàn bộ quy trình để giảm **data leakage**.
4. Tối ưu tham số các bước lồng nhau bằng **GridSearchCV**.
5. Kiểm tra tên đặc trưng sau biến đổi, xử lý category mới và dự đoán nhất quán trên dữ liệu mới.

## 2. Hai ý tưởng bổ sung cho nhau

### 2.1. Pipeline: thực hiện tuần tự các bước

Một **Pipeline** trong scikit-learn là chuỗi các bước có tên; các bước trung gian là đối tượng có **fit** và **transform**, còn bước cuối thường là một bộ ước lượng (**estimator**) như **LogisticRegression**.

~~~text
Dữ liệu X
   |
   v
[Điền giá trị thiếu] --fit/transform-->
   |
   v
[Chuẩn hóa hoặc mã hóa] --fit/transform-->
   |
   v
[Mô hình phân loại] --fit/predict-->
   |
   v
Nhãn / xác suất dự đoán
~~~

Khi gọi **pipeline.fit(X_train, y_train)**, các bước biến đổi được **fit trên dữ liệu huấn luyện** rồi chuyển đầu ra qua bước kế tiếp. Khi gọi **pipeline.predict(X_new)**, những bước biến đổi đã học được dùng với dữ liệu mới thông qua **transform** trước khi mô hình đưa ra dự đoán. Không cần và không nên tự gọi **fit** lại các bộ biến đổi trên tập test.

### 2.2. ColumnTransformer: biến đổi theo từng nhóm cột

Một **ColumnTransformer** cho phép chạy các quy trình biến đổi **song song trên những tập cột khác nhau**, rồi ghép kết quả theo chiều đặc trưng:

~~~text
                        DataFrame gốc
                               |
                     ColumnTransformer
                    /                  \
     [Cột số: age, spend, visits]   [Cột category: channel, region]
                    |                             |
             SimpleImputer                  SimpleImputer
                    |                             |
             StandardScaler                  OneHotEncoder
                    \                             /
                     \         Ghép cột         /
                      ------> Ma trận X' <------
                                |
                         LogisticRegression
                                |
                         Dự đoán / xác suất
~~~

Phân biệt nhanh:

| Đối tượng | Giải quyết vấn đề gì? | Ví dụ |
| --- | --- | --- |
| **Pipeline** | Chạy nhiều bước **theo thứ tự** trên đầu ra bước trước | Điền thiếu → chuẩn hóa → Logistic Regression |
| **ColumnTransformer** | Áp các phép biến đổi **khác nhau trên từng tập cột**, sau đó ghép đầu ra | Cột số → scaler; cột category → one-hot |
| **Pipeline + ColumnTransformer** | Tiền xử lý theo loại cột, rồi học và dự đoán bằng một đối tượng thống nhất | ColumnTransformer → Logistic Regression |

**ColumnTransformer** không tự chọn mô hình; **Pipeline** không tự hiểu cột nào là số hoặc category. Ta thường đặt **các Pipeline nhỏ bên trong ColumnTransformer**, rồi đặt **ColumnTransformer làm bước đầu của Pipeline lớn**.

## 3. Dựng bài toán thực hành và nguyên tắc chống rò rỉ dữ liệu

Giả sử nhãn **churn_next_month = 1** nghĩa là khách sẽ rời bỏ trong tháng tiếp theo. Cần dự báo từ những thông tin đã biết ở **thời điểm dự báo**. Các đặc trưng **spend_30d** và **sessions_30d** được hiểu là chi tiêu và số phiên của **30 ngày đã qua**; tuyệt đối không lấy hành vi xảy ra sau thời điểm quyết định để làm đầu vào.

Quy trình đúng:

1. Xác định **X** (đặc trưng) và **y** (nhãn đích).
2. **train_test_split** trên dữ liệu chưa fit phép biến đổi nào. Tách tập test làm tập đánh giá cuối cùng.
3. Khai báo hai nhánh: số và category.
4. Lồng **ColumnTransformer** trong **Pipeline** chứa mô hình.
5. Kiểm định chéo và chọn tham số **chỉ trên tập train**.
6. Đánh giá **một lần trên tập test** sau khi quyết định mô hình.

Trong nội bộ kiểm định chéo, scikit-learn tự sao chép và fit lại Pipeline cho mỗi fold: trung vị, trung bình, độ lệch chuẩn và các category hợp lệ **chỉ được học từ phần train của fold**.

Một hạn chế quan trọng: Pipeline chỉ phòng tránh rò rỉ do những phép **fit/transform đặt bên trong nó**. Nó không thể tự phát hiện một cột vốn chứa kết quả tương lai, dữ liệu bị trùng khách giữa hai tập, hoặc phép chọn đặc trưng đã thực hiện trên toàn bộ dữ liệu trước khi tách tập.

## 4. Ví dụ hoàn chỉnh chạy với dữ liệu số và phân loại

Ví dụ bên dưới **tạo dữ liệu giả lập** để người học có thể chạy mà không cần tải tệp ngoài. Dữ liệu được tạo cho mục đích minh họa kỹ thuật; các con số không phản ánh một hệ thống chăm sóc khách hàng thực tế.

Cần có các thư viện **numpy**, **pandas** và **scikit-learn** trong môi trường Python.

~~~python
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    classification_report,
    roc_auc_score,
)
from sklearn.model_selection import (
    GridSearchCV,
    StratifiedKFold,
    cross_val_score,
    train_test_split,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


# 1. Tạo dữ liệu giả lập (không chứa thông tin cá nhân thật).
rng = np.random.default_rng(42)
n = 600

age = rng.integers(18, 66, size=n)
spend_30d = np.clip(rng.normal(190, 65, size=n), 10, None)
sessions_30d = rng.poisson(4, size=n)
channel = rng.choice(["app", "web", "store"], size=n)
region = rng.choice(["north", "central", "south"], size=n)

# Xác suất rời bỏ giả lập phụ thuộc một số yếu tố quan sát được.
logit = (
    -0.9
    + 0.65 * (sessions_30d <= 2)
    + 0.40 * (channel == "web")
    + 0.30 * (age < 30)
    - 0.005 * (spend_30d - 190)
    + rng.normal(0, 0.5, size=n)
)
p_churn = 1.0 / (1.0 + np.exp(-logit))
y = rng.binomial(1, p_churn)

X = pd.DataFrame(
    {
        "age": age,
        "spend_30d": spend_30d,
        "sessions_30d": sessions_30d,
        "channel": channel,
        "region": region,
    }
)

# Tạo thiếu dữ liệu để mô phỏng công việc tiền xử lý.
X.loc[rng.choice(n, 35, replace=False), "spend_30d"] = np.nan
X.loc[rng.choice(n, 20, replace=False), "channel"] = np.nan

# 2. Tách dữ liệu trước khi fit bộ điền thiếu, scaler hay encoder.
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y,
)

numeric_cols = ["age", "spend_30d", "sessions_30d"]
categorical_cols = ["channel", "region"]

# 3. Pipeline riêng cho từng kiểu cột.
numeric_pipeline = Pipeline(
    steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ]
)

categorical_pipeline = Pipeline(
    steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore")),
    ]
)

# 4. ColumnTransformer áp hai nhánh lên hai nhóm cột.
preprocessor = ColumnTransformer(
    transformers=[
        ("numeric", numeric_pipeline, numeric_cols),
        ("categorical", categorical_pipeline, categorical_cols),
    ],
    remainder="drop",
)

# 5. Pipeline tổng: tiền xử lý rồi phân loại.
pipeline = Pipeline(
    steps=[
        ("preprocess", preprocessor),
        ("classifier", LogisticRegression(max_iter=2000)),
    ]
)

# 6. Cross-validation chỉ trên train.
cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)
cv_auc = cross_val_score(
    pipeline,
    X_train,
    y_train,
    scoring="roc_auc",
    cv=cv,
)
print("AUC từng fold:", cv_auc)
print("AUC trung bình:", cv_auc.mean())

# 7. Tối ưu tham số của các bước bên trong Pipeline.
param_grid = {
    "classifier__C": [0.1, 1.0, 10.0],
    "preprocess__numeric__imputer__strategy": ["mean", "median"],
}
search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="roc_auc",
    cv=cv,
    n_jobs=1,
    refit=True,
)
search.fit(X_train, y_train)

print("Tham số tối ưu theo CV:", search.best_params_)
print("AUC CV cao nhất:", search.best_score_)

# 8. Đánh giá trên tập test chưa dùng trong quá trình chọn mô hình.
best_pipeline = search.best_estimator_
y_pred = best_pipeline.predict(X_test)
y_prob = best_pipeline.predict_proba(X_test)[:, 1]

print(classification_report(y_test, y_pred, zero_division=0))
print("ROC AUC test:", roc_auc_score(y_test, y_prob))

# 9. Kiểm tra tên đặc trưng thực sự đi vào mô hình.
feature_names = (
    best_pipeline.named_steps["preprocess"].get_feature_names_out()
)
print("Số đặc trưng sau biến đổi:", len(feature_names))
print("Tên đặc trưng:", feature_names)

# 10. Dùng cùng Pipeline để dự đoán một bản ghi mới.
# 'kiosk' chưa xuất hiện trong dữ liệu huấn luyện:
# OneHotEncoder(handle_unknown='ignore') sẽ xử lý được.
new_customers = pd.DataFrame(
    [
        {
            "age": 28,
            "spend_30d": np.nan,
            "sessions_30d": 1,
            "channel": "kiosk",
            "region": "south",
        }
    ]
)
print(
    "Xác suất rời bỏ giả lập:",
    best_pipeline.predict_proba(new_customers)[:, 1],
)
~~~

**Đọc đúng kết quả:** Các dòng in ra AUC, tham số được chọn, số lượng đặc trưng và xác suất được tính tại lúc chạy; không có một bộ số “chuẩn” cố định để chép lại. Chúng phụ thuộc dữ liệu và phiên bản phần mềm. Do **LogisticRegression** là bộ phân loại hai lớp 0/1 trong ví dụ, cột xác suất **[:, 1]** tương ứng lớp 1; với bài toán tổng quát nên đối chiếu **best_pipeline.classes_** để xác định đúng vị trí lớp cần báo cáo.

### 4.1. Giải thích từng thành phần quan trọng

**SimpleImputer(strategy="median")** điền các giá trị số bị thiếu bằng trung vị học từ train. Trung vị thường ít nhạy với giá trị ngoại lai hơn trung bình. **StandardScaler** đưa mỗi đặc trưng số về thang đo có trung bình xấp xỉ 0 và độ lệch chuẩn xấp xỉ 1 **trên dữ liệu đã fit**. Điều này phù hợp với các thuật toán nhạy với thang đo như hồi quy logistic có regularization.

**SimpleImputer(strategy="most_frequent")** điền category thiếu bằng nhãn xuất hiện nhiều nhất trong train. **OneHotEncoder(handle_unknown="ignore")** tạo các cột chỉ báo cho các category đã thấy trong train. Khi nhận một category mới như **kiosk**, encoder không báo lỗi mà mã hóa thành các giá trị 0 ở những cột tương ứng với đặc trưng đó; nó **không học thêm cột mới trong quá trình dự đoán**.

**ColumnTransformer** áp nhánh **numeric** lên đúng ba cột số và nhánh **categorical** lên hai cột phân loại. Kết quả được ghép theo chiều cột thành ma trận mà LogisticRegression có thể tiếp nhận. Các cột gốc không được liệt kê sẽ bị loại bỏ bởi **remainder="drop"**.

**GridSearchCV** dùng chuỗi tên phân cấp nối bằng **hai dấu gạch dưới (__):**

- **classifier__C**: tham số C của LogisticRegression; C nhỏ hơn nghĩa là regularization mạnh hơn.
- **preprocess__numeric__imputer__strategy**: tham số strategy trong bước imputer của nhánh numeric, thuộc bước preprocess trong Pipeline tổng.

Trình tự tên này phản ánh chính xác cấu trúc các đối tượng đã khai báo; viết sai tên sẽ khiến scikit-learn báo lỗi tham số không hợp lệ. Có thể dùng **pipeline.get_params().keys()** để xem danh sách tham số mà pipeline hỗ trợ.

### 4.2. Vì sao không viết tiền xử lý theo cách thủ công?

Cách xử lý dễ mắc lỗi:

~~~python
# Minh họa thao tác KHÔNG nên làm:
# scaler.fit_transform(X) trước khi tách train/test
# hoặc imputer.fit(X_train + X_test)
# hoặc one_hot.fit_transform toàn bộ dữ liệu trước cross-validation
~~~

Vấn đề không nằm ở bản thân phép chuẩn hóa hay mã hóa, mà ở chỗ **fit** các phép đó dùng thống kê hoặc category có mặt trong **tập chưa được phép nhìn thấy**. Khi được gói trong Pipeline, mỗi lượt CV và mỗi lần dự đoán sẽ dùng đúng phép biến đổi đã học.

Tuy nhiên, nếu tự tạo ra một biến như “số ngày kể từ khi khách chính thức rời bỏ” rồi đưa vào X, **Pipeline vẫn có thể huấn luyện bình thường nhưng dự đoán bị rò rỉ tương lai**. Cần xử lý từ bước định nghĩa bài toán và dữ liệu.

## 5. Kiểm tra ColumnTransformer sâu hơn

### 5.1. Dữ liệu đầu vào và đầu ra có hình dạng nào?

Với ví dụ:

- Trước biến đổi: **X_train** có 5 cột đầu vào.
- Nhánh số: tạo **3 cột số** đã điền thiếu và chuẩn hóa.
- Nhánh category: tạo **một cột cho mỗi category được biết** ở từng thuộc tính. Nếu train chứa đầy đủ 3 category của channel và 3 category của region, nhánh này tạo 6 cột.
- Khi đó tổng cộng **9 cột**. Con số thực tế cần kiểm tra bằng **get_feature_names_out()** vì nó phụ thuộc category xuất hiện trong train và cấu hình encoder.

Tên cột sau biến đổi thường có tiền tố nhánh như **numeric__age**, **categorical__channel_app**. Không giả định mọi bộ biến đổi đều giữ nguyên tên cột, kiểu ma trận hoặc thứ tự cột gốc.

Kết quả ColumnTransformer có thể là **mảng NumPy dạng dense** hoặc **ma trận thưa (sparse)** tùy bộ biến đổi và **sparse_threshold**. OneHotEncoder mặc định thường trả về ma trận thưa ở những phiên bản scikit-learn hiện đại. Với dữ liệu category lớn, chọn dạng thưa giúp tiết kiệm bộ nhớ; đừng ép chuyển sang dense một cách vô điều kiện.

### 5.2. Truy xuất thành phần đã được fit

Sau khi gọi **fit**:

~~~python
# best_pipeline đã được fit từ GridSearchCV ở ví dụ trước.

fitted_preprocess = best_pipeline.named_steps["preprocess"]
fitted_numeric = fitted_preprocess.named_transformers_["numeric"]
fitted_categorical = fitted_preprocess.named_transformers_["categorical"]

print("Trung vị đã học:", fitted_numeric.named_steps["imputer"].statistics_)
print("Các category đã học:", fitted_categorical.named_steps["encoder"].categories_)
print("Tên đặc trưng:", fitted_preprocess.get_feature_names_out())
~~~

Phân biệt hai dạng tên truy cập:

- **named_steps**: lấy bước trong một **Pipeline**.
- **named_transformers_**: lấy transformer **đã fit** bên trong một **ColumnTransformer** (có dấu gạch dưới cuối tên thuộc tính).

Các tên **numeric**, **categorical**, **preprocess**, **classifier** do người viết tự đặt. Nếu đổi tên lúc khai báo, phải đổi tên khi truy xuất và cấu hình tham số.

### 5.3. Chọn cột theo tên, vị trí hoặc kiểu dữ liệu

Trong ví dụ, danh sách cột được khai báo rõ:

~~~python
numeric_cols = ["age", "spend_30d", "sessions_30d"]
categorical_cols = ["channel", "region"]
~~~

Cách này phù hợp khi **schema ổn định**. Nếu cần tự chọn theo kiểu dữ liệu, có thể dùng **make_column_selector**:

~~~python
from sklearn.compose import make_column_selector

auto_preprocess = ColumnTransformer(
    transformers=[
        (
            "numeric",
            numeric_pipeline,
            make_column_selector(dtype_include=np.number),
        ),
        (
            "categorical",
            categorical_pipeline,
            make_column_selector(dtype_include=object),
        ),
    ],
    remainder="drop",
)
~~~

**Giới hạn của tự chọn kiểu:** một cột số thực ra có thể là **mã định danh** (ID) hoặc mã category, không nên tự động chuẩn hóa như đại lượng liên tục. Ngược lại, các cột category trong pandas có thể mang kiểu **category**, không phải **object**; bộ selector chỉ chọn kiểu đã khai báo. Nên kiểm tra schema và mục đích dự đoán thay vì chọn hoàn toàn tự động.

Tùy nhu cầu, **remainder="passthrough"** có thể giữ những cột chưa chọn. Nhưng với dữ liệu chứa văn bản hoặc kiểu không được estimator hỗ trợ, giữ nguyên không có nghĩa là mô hình sẽ học được. Cũng cần tránh vô tình giữ **ID, cột mục tiêu hoặc cột chứa dữ liệu tương lai**. Với người mới, **remainder="drop"** và liệt kê rõ cột đầu vào thường dễ kiểm soát hơn.

## 6. Cross-validation và GridSearchCV đúng với Pipeline

### 6.1. Pipeline được fit lại trong mỗi fold

Giả sử phần train của bạn được chia thành 5 fold. Ở một lượt CV, scikit-learn:

1. Lấy **4 fold** để fit bộ điền thiếu, scaler, encoder và mô hình.
2. Dùng **1 fold còn lại** để đánh giá bằng bộ biến đổi đã học ở bước trước.
3. Lặp lại để mỗi fold từng làm validation đúng một lượt.
4. Trả về 5 điểm đánh giá và một thống kê tổng hợp (ví dụ trung bình).

Bởi vậy, **cross_val_score(pipeline, X_train, y_train, ...)** là cách thực hành phù hợp khi các phép tiền xử lý cần học tham số từ dữ liệu. Nếu fit ColumnTransformer thủ công **trên toàn bộ X_train trước khi CV**, thống kê từ fold validation đã lọt vào quy trình học, khiến điểm CV có nguy cơ lạc quan.

Trong ví dụ, **StratifiedKFold** giúp mỗi fold giữ tỷ lệ hai lớp gần với tập train. Stratification không giải quyết mọi vấn đề chia tập; nếu cùng một khách xuất hiện nhiều dòng, cần phân chia theo **nhóm khách**. Nếu dữ liệu mang tính chuỗi thời gian và cần mô phỏng dự báo tương lai, nên dùng phép chia có tôn trọng **trật tự thời gian**.

### 6.2. Tối ưu tham số và tránh đánh giá lạc quan

**search.best_score_** là điểm CV tốt nhất trong những tổ hợp tham số đã thử. Con số này đã được dùng để **chọn mô hình**, nên không nên xem nó là ước lượng hoàn toàn độc lập về hiệu năng triển khai. Tập test giữ riêng giúp kiểm tra chất lượng cuối cùng.

Nếu phải so sánh nhiều bộ mô hình, nhiều bộ đặc trưng hoặc nhiều chiến lược tối ưu, cần coi **toàn bộ quyết định lựa chọn** là một phần của quá trình huấn luyện. Một tập test bị xem đi xem lại để sửa mô hình dần dần sẽ mất vai trò kiểm tra độc lập. Khi cần ước lượng ít thiên lệch cho quá trình chọn tham số, cân nhắc **nested cross-validation** hoặc một thiết kế train/validation/test phù hợp.

### 6.3. Chọn thước đo theo mục tiêu

Bài toán churn có thể mất cân bằng lớp, chẳng hạn chỉ ít khách rời bỏ. Vì vậy:

| Thước đo | Trả lời câu hỏi |
| --- | --- |
| **Accuracy** | Tỷ lệ dự đoán nhãn đúng nói chung là bao nhiêu? |
| **Precision** của lớp churn | Trong số khách dự đoán rời bỏ, bao nhiêu thực sự rời bỏ? |
| **Recall** của lớp churn | Trong số khách thực sự rời bỏ, phát hiện được bao nhiêu? |
| **F1** | Cân bằng precision và recall như thế nào? |
| **ROC AUC** | Mô hình phân hạng các trường hợp dương so với âm tốt đến đâu qua các ngưỡng? |
| **PR AUC / Average precision** | Hiệu quả nhận diện lớp dương khi tỷ lệ dương thấp như thế nào? |
| **Log loss / calibration** | Các xác suất dự đoán có đáng tin cho quyết định theo rủi ro không? |

Trong mã, **ROC AUC** được dùng để so sánh cấu hình. Để triển khai, cần bổ sung thước đo phù hợp với chi phí bỏ sót và chi phí liên hệ nhầm khách hàng, kiểm tra threshold và đối chiếu với baseline.

## 7. Những lỗi triển khai thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| **ValueError: could not convert string to float** | Đưa cột category dạng chuỗi trực tiếp cho estimator số | Kiểm tra tên cột và nhánh OneHotEncoder trong ColumnTransformer |
| **Input X contains NaN** | Có cột thiếu nhưng chưa impute hoặc cột bị bỏ sót trong nhóm cần xử lý | Kiểm tra danh sách cột và đường đi transform |
| **Found unknown categories** khi predict | Encoder chưa bật **handle_unknown="ignore"** hoặc dùng cấu hình báo lỗi | Bật xử lý category mới phù hợp; theo dõi mức độ xuất hiện category lạ |
| Kích thước ma trận train và predict khác | Fit encoder riêng cho hai tập hoặc tự ghép cột thủ công | Fit một Pipeline trên train; dùng lại nguyên Pipeline để dự đoán |
| AUC CV rất cao nhưng test thấp | Rò rỉ dữ liệu, chia tập sai hoặc overfitting do chọn tham số quá mức | Kiểm tra thời điểm đặc trưng, trùng nhóm, cách chia tập và test độc lập |
| Tên tham số GridSearchCV không hợp lệ | Sai tên bước hoặc sai số lượng dấu gạch dưới | Kiểm tra **get_params().keys()** và các tên khai báo |
| Bộ nhớ tăng mạnh sau one-hot | Quá nhiều category hoặc ép biểu diễn sparse sang dense | Giảm cardinality hợp lý, giữ sparse nếu estimator hỗ trợ |
| Cột đầu ra bị thiếu không mong muốn | Imputer có cột toàn thiếu khi fit, cấu hình có thể bỏ cột | Kiểm tra thống kê, tính đầy đủ và schema; cân nhắc tùy chọn **keep_empty_features** nếu phiên bản hỗ trợ |
| Chạy được nhưng mô hình học ID | Dùng **remainder="passthrough"** hoặc tự chọn cột không xét ngữ nghĩa | Loại ID, nhãn mục tiêu và các trường dữ liệu tương lai |
| Validation tốt nhưng kết quả thực tế kém | Phân phối, nhóm khách hoặc điều kiện vận hành đổi | Giám sát data drift, kiểm tra hiệu chuẩn và đánh giá định kỳ |

**Lưu ý về phiên bản:** Trong các phiên bản scikit-learn hiện đại, tham số điều khiển đầu ra thưa của OneHotEncoder có tên **sparse_output**. Một số ví dụ cũ dùng **sparse**. Đoạn mã chính sử dụng cấu hình mặc định nên không phụ thuộc vào sự khác biệt này. Với mã chạy trên nhiều môi trường, cần xác nhận phiên bản thư viện và kiểm tra thay đổi API trước khi dùng thêm những tham số đặc thù.

## 8. Mở rộng một Pipeline thực tế

### 8.1. Thử mô hình khác

Không cần viết lại tiền xử lý nếu muốn so sánh một bộ phân loại khác có giao diện estimator tương thích. Chẳng hạn có thể thay LogisticRegression bằng **RandomForestClassifier** hoặc **HistGradientBoostingClassifier** khi cách xử lý đầu vào cho phép. Khi thay estimator, cần cân nhắc:

- Một số mô hình không nhạy với chuẩn hóa như hồi quy logistic.
- Một số mô hình hỗ trợ sparse, một số đòi dense hoặc có yêu cầu đầu vào khác.
- Chi phí huấn luyện và khả năng diễn giải thay đổi.
- Nên kiểm tra **công bằng cùng phép chia**, cùng chỉ số đánh giá và chỉ fit các biến đổi từ train.

Nếu các bộ mô hình cần cách tiền xử lý khác nhau, xây dựng những Pipeline tương ứng, thay vì ép một bộ biến đổi cho mọi thuật toán.

### 8.2. Thêm đặc trưng và biến đổi riêng

Có thể thay hoặc bổ sung một nhánh bằng **FunctionTransformer**, **PolynomialFeatures** hoặc các transformer tuân thủ API của scikit-learn. Nhưng các phép biến đổi tùy chỉnh phải tôn trọng:

- Không dùng **y_test** hay bất kỳ thông tin từ tương lai.
- Giữ thứ tự và số lượng đặc trưng nhất quán giữa fit và transform.
- Xử lý giá trị thiếu, trường hợp biên và dữ liệu mới.
- Nếu biến đổi học thống kê từ dữ liệu, phải học trong **fit** trên train, không tính sẵn từ toàn bộ dữ liệu ngoài Pipeline.

Với một bộ dữ liệu có cột ngày giờ, ví dụ nên biến đổi ngày thành những thuộc tính có ý nghĩa (thứ trong tuần, mùa, số ngày kể từ hoạt động gần nhất) theo đúng thời điểm dự báo; không tự coi ngày giờ nguyên dạng là biến số có ý nghĩa tuyến tính.

### 8.3. Lưu và sử dụng trong sản phẩm

Sau khi chọn và fit mô hình, đối tượng cần lưu chính là **toàn bộ best_pipeline**, bao gồm cả imputer, scaler, encoder và estimator. Trong môi trường Python có thể dùng cơ chế lưu đối tượng như **joblib** theo quy trình triển khai đã kiểm soát. Khi tải lại, bảo đảm:

- Phiên bản scikit-learn và các thư viện phụ thuộc tương thích.
- Input còn đúng **schema, tên cột, đơn vị, kiểu dữ liệu**.
- Dữ liệu và mô hình được lấy từ nguồn tin cậy; không nạp tệp pickle/joblib không tin cậy vì chúng có thể thực thi mã khi được tải.
- Dữ liệu mới không bị thay đổi nguồn gốc hoặc thời điểm so với cách xây dựng dữ liệu train.

## 9. Quy trình tự kiểm trước khi chốt kết quả

Dùng danh sách này để kiểm tra một bài phân loại có dữ liệu hỗn hợp:

1. **Nhắm đúng bài toán:** Cột y phản ánh kết quả cần dự đoán; X chỉ chứa những thông tin có sẵn tại thời điểm dự đoán.
2. **Dữ liệu và phép chia:** Tách train/test trước khi fit tiền xử lý; nếu dữ liệu theo nhóm hoặc thời gian thì chia cho đúng.
3. **Schema:** Phân biệt biến số liên tục, category, ID và ngày giờ; ghi rõ đơn vị của các cột số.
4. **Pipeline cột:** Numeric và categorical dùng các bước thích hợp, biến đổi nhất quán và xử lý giá trị thiếu.
5. **Pipeline tổng:** Một đối tượng duy nhất chứa ColumnTransformer và estimator; fit, predict và predict_proba gọi qua đối tượng đó.
6. **Tuning:** Cross-validation chạy bên trong tập train; tên tham số lồng nhau đúng; không dựa vào test để chọn cấu hình.
7. **Kiểm tra thực thi:** Gọi được **get_feature_names_out()**, dữ liệu mới có category lạ không phá vỡ dự đoán.
8. **Đánh giá:** Báo cáo ít nhất một chỉ số phù hợp lớp mục tiêu, so sánh với baseline; xem sai số ở nhóm quan trọng.
9. **Khả năng khái quát hóa:** Xác minh kết quả trên dữ liệu chưa thấy và kiểm tra nguy cơ thay đổi phân phối khi triển khai.

## 10. Bài tập tự luyện

### Bài 1 — Thiết kế nhánh tiền xử lý

Một bộ dữ liệu dự đoán khách hủy đơn gồm các cột: **order_value** (số), **items_count** (số), **payment_method** (category), **city** (category), **customer_id** (mã định danh), **cancelled** (nhãn 0/1).

Hãy xác định X và y; đề xuất hai nhóm cột cho ColumnTransformer; giải thích vì sao không nên đưa customer_id vào mô hình mặc định.

### Bài 2 — Sửa đoạn mã có rò rỉ dữ liệu

Đoạn mã sau mắc lỗi về trình tự:

~~~python
scaled_all = StandardScaler().fit_transform(X_numeric)
X_train, X_test, y_train, y_test = train_test_split(
    scaled_all, y, test_size=0.2, random_state=42
)
model.fit(X_train, y_train)
~~~

Hãy mô tả cách sửa bằng Pipeline. Nếu muốn dùng 5-fold CV, cần truyền đối tượng nào vào **cross_val_score**?

### Bài 3 — Gọi đúng tham số lồng nhau

Pipeline tổng tên các bước **preprocess** và **model**. Trong ColumnTransformer, nhánh số tên **num**, chứa Pipeline gồm **fill** (SimpleImputer) và **scale** (StandardScaler). Hãy viết tên tham số để GridSearchCV thử hai giá trị **mean** và **median** cho SimpleImputer.

### Bài 4 — Dữ liệu mới có category lạ

Encoder đã fit chỉ biết channel = **app**, **web**, **store**. Lúc dự đoán, bản ghi mới có channel = **kiosk**. Nếu dùng **OneHotEncoder(handle_unknown="ignore")**, bản ghi được xử lý như thế nào? Vì sao vẫn cần theo dõi số lượng category lạ dù chương trình không lỗi?

---

## 11. Đáp án tự đối chiếu

**Bài 1:** y = **cancelled**; X có thể gồm **order_value**, **items_count**, **payment_method**, **city**. Nhánh numeric: hai cột số, dùng imputation và cân nhắc scaling tùy mô hình. Nhánh categorical: **payment_method**, **city**, dùng imputation và OneHotEncoder. **customer_id** là mã định danh, có thể tạo khả năng học thuộc người mua thay vì tín hiệu khái quát; chỉ dùng nếu có giả thuyết rõ ràng và cách chia dữ liệu/đánh giá phù hợp.

**Bài 2:** Tách X, y trước, đưa **SimpleImputer/StandardScaler** vào **Pipeline** rồi gắn estimator ở bước cuối. Ví dụ khái quát: **pipeline = Pipeline([("scale", StandardScaler()), ("model", model)])**; gọi **pipeline.fit(X_train, y_train)**. Để CV, truyền **pipeline** vào **cross_val_score(pipeline, X_train, y_train, cv=5, ...)**, nhờ vậy scaler được fit lại riêng cho phần train của từng fold.

**Bài 3:** Khóa tham số là **preprocess__num__fill__strategy**; cấu hình GridSearchCV: **{"preprocess__num__fill__strategy": ["mean", "median"]}**. Mỗi cặp hai gạch dưới đi xuống một cấp tên bước/transformer.

**Bài 4:** Với **handle_unknown="ignore"**, category **kiosk** được biểu diễn bằng **toàn 0** trên nhóm cột one-hot của channel đã học, không phát sinh cột thứ tư và không cần fit lại. Tuy nhiên, tỷ lệ category mới tăng cao có thể báo hiệu **thay đổi phân phối** hoặc schema không đồng bộ; dự đoán của mô hình có thể kém tin cậy dù không gặp lỗi kỹ thuật.

## 12. Ghi nhớ

- **Pipeline** xâu chuỗi các bước: tiền xử lý → mô hình.
- **ColumnTransformer** phân luồng theo cột: numeric → imputer/scaler; category → imputer/encoder; rồi ghép đặc trưng.
- **Pipeline(ColumnTransformer, estimator)** là một đối tượng duy nhất để **fit, cross-validate, tune và predict** nhất quán.
- Học mọi thống kê và từ điển category **bên trong phần train của mỗi fold** để tránh rò rỉ dữ liệu do tiền xử lý.
- **Tách test trước**, chỉ dùng test sau khi hoàn tất lựa chọn mô hình; đánh giá đúng theo lớp mục tiêu và điều kiện triển khai.
- Trách nhiệm về **thời điểm dữ liệu, schema, khách trùng lặp, ID, thay đổi phân phối** vẫn thuộc về người thiết kế quy trình.

Khi chuyển từ ví dụ nhỏ sang dữ liệu thực tế, hãy mô tả rõ: **mỗi cột đến từ đâu, cần biến đổi như thế nào, các tham số được học trên tập nào, và cùng quy trình ấy sẽ chạy ra sao khi gặp dữ liệu mới**. Đó là giá trị thực hành quan trọng nhất của việc kết hợp **Pipeline** và **ColumnTransformer**.
