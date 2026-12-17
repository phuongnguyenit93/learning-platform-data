# Tách lựa chọn siêu tham số khỏi đánh giá cuối cùng

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm. Một mô hình có điểm số cao trên tập đánh giá chưa chắc đã thực sự tổng quát tốt. Nếu nhóm nghiên cứu đã dùng tập đó để chọn learning rate, kiến trúc, checkpoint, threshold, cách tiền xử lý hoặc số epoch, kết quả cuối cùng có thể bị **lạc quan do lựa chọn**.

Vấn đề cốt lõi của thiết kế thực nghiệm là **tách dữ liệu dùng để đưa ra quyết định khỏi dữ liệu dùng để ước lượng kết quả cuối**. Train dùng để học tham số; validation hoặc các fold bên trong dùng để lựa chọn; test độc lập dùng để đánh giá sau khi quy trình đã được khóa. Với dữ liệu ít, **nested cross-validation** có thể ước lượng hiệu năng của toàn bộ quy trình lựa chọn mà vẫn giữ vai trò đánh giá riêng cho các fold ngoài.

**Nguyên tắc:** Bất kỳ quyết định nào được điều chỉnh sau khi nhìn một metric đều đã sử dụng thông tin từ tập tạo ra metric đó. Khi một tập đánh giá bắt đầu dẫn dắt lựa chọn, nó đã trở thành một phần của validation và không còn là phép đo cuối độc lập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt vai trò của **train, validation, test**, inner folds và outer folds.
2. Nhận diện những quyết định thuộc quá trình lựa chọn siêu tham số, kể cả checkpoint, threshold, preprocessing và seed.
3. Giải thích vì sao thử nhiều cấu hình trên cùng test làm kết quả bị lạc quan.
4. Thiết kế holdout evaluation và **nested cross-validation** phù hợp với mục tiêu tổng quát hóa.
5. Tránh leakage khi chuẩn hóa, chọn đặc trưng, augmentation, tiền huấn luyện và tạo embedding.
6. Dùng pipeline scikit-learn và quy trình PyTorch để lựa chọn trên development data rồi đánh giá cuối.
7. So sánh mô hình công bằng bằng metric định trước, nhiều seed, khoảng bất định và báo cáo đầy đủ giao thức.

## 1. Ba vai trò dữ liệu trong một thực nghiệm

| Tập | Dùng để làm gì? | Những quyết định được phép dựa vào |
|---|---|---|
| **Train** | Tính gradient, cập nhật trọng số và fit phép biến đổi học từ dữ liệu | Ước lượng tham số mô hình và thống kê preprocessing |
| **Validation** | Chọn cấu hình và theo dõi tổng quát hóa trong quá trình phát triển | Kiến trúc, learning rate, regularization, checkpoint, epoch, threshold, calibration và các lựa chọn khác |
| **Test** | Ước lượng chất lượng cuối khi lựa chọn đã khóa | Báo cáo metric và phân tích sai số đã định trước; không dùng để tiếp tục chỉnh mô hình |

Một quy trình cơ bản:

```mermaid
flowchart TD
    A["Dữ liệu thô + xác định mục tiêu triển khai"] --> B["Chia development và test độc lập"]
    B --> C["Development: train / validation hoặc inner CV"]
    C --> D["Chọn preprocessing, kiến trúc, siêu tham số, checkpoint"]
    D --> E["Khóa toàn bộ quy trình"]
    E --> F["Fit mô hình cuối theo quy tắc đã chọn"]
    F --> G["Đánh giá test một lần theo giao thức"]
    G --> H["Báo cáo metric, độ bất định và giới hạn"]
```

Ở đây, “một lần” nói về **một giai đoạn đánh giá không được dùng để điều chỉnh**, không có nghĩa chỉ được tính một metric hoặc chỉ được chạy một câu lệnh. Có thể tính trước accuracy, macro-F1, MAE, calibration và các phân tích nhóm trên cùng test nếu các phép đo đó đã được quy định. Điều cần tránh là xem kết quả rồi thay đổi mô hình, sau đó tiếp tục coi cùng test như chưa từng được sử dụng.

### 1.1. Development data là gì?

**Development data** là toàn bộ dữ liệu được phép dùng trong quá trình xây dựng mô hình, bao gồm phần train và validation, hoặc các fold dùng cho lựa chọn. Tùy quy trình, ta có thể:

- Chia cố định thành **train/validation/test**.
- Dùng cross-validation bên trong development để lựa chọn siêu tham số.
- Dùng nested cross-validation để ước lượng hiệu năng của **cả quy trình lựa chọn**.

Test được giữ riêng khỏi development. Khi đã dùng test để quyết định chọn model A thay vì B, test đã tham gia lựa chọn; không còn là đánh giá cuối độc lập của quyết định đó.

### 1.2. Vì sao không gộp validation và test?

Validation trả lời: **“Trong những cấu hình đã thử, cấu hình nào có vẻ phù hợp nhất?”** Test trả lời: **“Quy trình đã khóa có thể đạt kết quả nào trên dữ liệu chưa tham gia lựa chọn?”**

Nếu cùng một tập trả lời cả hai câu hỏi, nhóm nghiên cứu sẽ vô tình tối ưu cho những đặc điểm riêng của tập đó. Điều này có thể xảy ra ngay cả khi không dùng nhãn test trong gradient descent: chỉ cần xem điểm test, thay threshold, tăng dropout, đổi seed hoặc chọn checkpoint là đã sử dụng thông tin từ test.

## 2. Những gì được xem là lựa chọn siêu tham số?

Siêu tham số không chỉ là learning rate. Mọi quyết định phát triển mô hình có thể ảnh hưởng kết quả đánh giá đều cần được xem là một phần của **model selection**.

| Nhóm quyết định | Ví dụ | Tập được phép dùng để lựa chọn |
|---|---|---|
| Kiến trúc | CNN hay ViT, số layer, hidden size, số head, loại GNN | Validation / inner CV |
| Tối ưu | Optimizer, learning rate, scheduler, weight decay, batch size | Validation / inner CV |
| Regularization | Dropout, augmentation, label smoothing, early stopping patience | Validation / inner CV |
| Tiền xử lý | Chuẩn hóa, imputation, feature selection, tokenizer, PCA | Fit trên train của từng fold; lựa chọn cấu hình qua validation |
| Huấn luyện | Số epoch, checkpoint, gradient clipping, accumulation | Validation / inner CV |
| Hậu xử lý | Decision threshold, calibration, quy tắc ensemble | Validation / inner CV |
| Đặc trưng | Feature engineering, chọn embedding, pooling, window length | Validation / inner CV |
| Khởi tạo và ngẫu nhiên | Chọn seed có kết quả cao nhất, chọn augmentation seed | Không chọn theo test; nên báo nhiều seed |
| Quy tắc báo cáo | Metric chính, cách tổng hợp, phân nhóm đánh giá | Xác định trước khi mở test |

Một điểm dễ bỏ sót: **chọn epoch tốt nhất theo validation** cũng là lựa chọn siêu tham số (số bước huấn luyện). Tương tự, chọn threshold 0,37 sau khi xem F1 validation là một quyết định hợp lệ nếu validation được dành cho lựa chọn; chọn threshold sau khi xem F1 test làm test mất vai trò độc lập.

## 3. Vì sao dùng test nhiều lần làm kết quả lạc quan?

### 3.1. Hiệu ứng chọn người thắng

Giả sử 20 cấu hình có chất lượng thực gần tương đương. Điểm đo trên một tập hữu hạn luôn có nhiễu do cách lấy mẫu, phân phối lớp, seed và các yếu tố ngẫu nhiên. Khi chọn **điểm cao nhất** trong 20 lần thử, ta có xu hướng chọn cả cấu hình có nhiễu thuận lợi nhất.

Ngay cả khi các cấu hình có năng lực tổng quát hóa thật ngang nhau, giá trị lớn nhất quan sát được thường cao hơn giá trị kỳ vọng của một cấu hình đơn lẻ. Hiện tượng này được gọi là **selection bias** hoặc *winner's curse*.

Ví dụ giả định:

| Cấu hình | Điểm test quan sát |
|---|---:|
| A | 0,842 |
| B | 0,851 |
| C | 0,846 |
| D | 0,857 |
| E | 0,839 |

Nếu D được chọn vì điểm test 0,857, thì test đã trở thành tập validation. Con số 0,857 không còn là ước lượng cuối không thiên lệch cho quyết định chọn D. Một test mới độc lập hoặc một giao thức đánh giá ngoài phù hợp mới có thể cung cấp phép đo cuối sau lựa chọn đó.

### 3.2. Số lần thử càng nhiều, nguy cơ càng lớn

Việc thử nhiều cấu hình không sai; nó là một phần bình thường của nghiên cứu. Vấn đề là **tập dùng để chọn cấu hình** có bị đem ra báo cáo như thể chưa từng được dùng hay không. Thử 5 cấu hình hay 500 cấu hình đều cần giữ một lớp đánh giá ngoài quá trình chọn.

Các quyết định có thể làm test bị “nhiễm” gồm:

- Chạy nhiều kiến trúc và chọn kiến trúc có test F1 cao nhất.
- Xem test loss mỗi epoch để chọn checkpoint.
- Thay threshold sau khi xem test precision/recall.
- Thử nhiều seed rồi chỉ báo seed tốt nhất trên test.
- Chọn tập feature sau khi xem lỗi trên test.
- Xem kết quả test của từng nhóm rồi thay preprocessing cho riêng nhóm đó.

Không cần gradient từ test mới gây leakage. **Quyết định của con người dựa trên test cũng là một đường thông tin đi từ test vào mô hình.**

### 3.3. Validation cũng có thể bị overfit

Validation không phải tài nguyên vô hạn. Nếu dùng cùng validation để thử quá nhiều lựa chọn và liên tục điều chỉnh theo các sai lệch nhỏ, kết quả tốt nhất có thể bị lạc quan. Có thể giảm rủi ro bằng cách:

- Đặt trước metric chính và phạm vi tuning hợp lý.
- Dùng inner cross-validation cho lựa chọn khi dữ liệu đủ điều kiện.
- Dùng nested cross-validation để ước lượng quy trình chọn.
- Giữ test hoặc external test độc lập.
- Ghi lại toàn bộ cấu hình đã thử, không chỉ cấu hình thắng.

## 4. Holdout protocol: train/validation/test tách biệt

Đây là cách dễ triển khai và dễ giải thích khi có đủ dữ liệu độc lập.

### 4.1. Quy trình

1. Xác định **đơn vị độc lập** và mục tiêu tổng quát hóa.
2. Chia test trước, lưu danh sách ID và không mở test trong quá trình phát triển.
3. Dùng phần development để train và validation hoặc inner CV.
4. Chọn toàn bộ quyết định: preprocessing, kiến trúc, hyperparameter, epoch/checkpoint, threshold.
5. Khóa cấu hình và quy tắc fit mô hình cuối.
6. Đánh giá test, lưu metric và phân tích đã định trước.

Ví dụ tỷ lệ 70/15/15 hoặc 80/10/10 chỉ là **điểm khởi đầu**, không phải quy luật. Cần đủ đơn vị độc lập và đủ ví dụ của lớp/nhóm quan trọng để đánh giá có ý nghĩa. Với dữ liệu rất nhỏ hoặc phụ thuộc nhóm, chia ngẫu nhiên từng dòng có thể không phù hợp.

### 4.2. Chia theo đúng cấu trúc dữ liệu

| Mục tiêu triển khai | Cách chia thường phù hợp |
|---|---|
| Mẫu mới i.i.d. | Random split; stratified nếu phân loại |
| Bệnh nhân, người nói, người dùng hoặc thiết bị mới | Group split theo ID thực thể |
| Dự báo tương lai | Chronological split / rolling-origin; kiểm tra horizon và gap |
| Vùng địa lý mới | Spatial/block split, có thể dùng buffer |
| Graph mới | Split theo toàn graph |
| Node trên graph đã biết | Giao thức transductive/inductive rõ ràng; giữ nhãn test ẩn |
| Cạnh chưa quan sát | Edge split; loại cạnh mục tiêu khỏi input graph theo giao thức |

**Không được chọn split sau khi nhìn test để tìm ra split cho điểm đẹp.** Định nghĩa mục tiêu và quy tắc chia trước khi xem kết quả cuối.

### 4.3. Preprocessing phải fit bên trong development/fold

Ví dụ không đúng:

```python
# Sai: scaler học mean/std từ cả train và test.
scaler.fit(X_all)
X_scaled = scaler.transform(X_all)
# Sau đó mới chia X_scaled thành train/test.
```

Ví dụ đúng:

```python
# X_train và X_test đã được chia theo giao thức.
scaler.fit(X_train)
X_train_scaled = scaler.transform(X_train)
X_test_scaled = scaler.transform(X_test)
```

Trong cross-validation, quy tắc này áp dụng **cho từng fold**: scaler, imputer, PCA, feature selection và mọi bước học thống kê phải fit trên phần train của fold đó. Dùng `Pipeline` trong scikit-learn giúp tránh nhiều lỗi này.

Một phép biến đổi xác định riêng từng mẫu, chỉ dùng thông tin sẵn có tại thời điểm dự đoán, có thể hợp lệ trên validation/test; cần phân biệt nó với phép biến đổi học tham số từ toàn bộ tập.

## 5. Cross-validation: dùng development data hiệu quả hơn

Với \(K\)-fold cross-validation, dữ liệu được chia thành \(K\) fold. Mỗi lượt dùng \(K-1\) fold để fit và một fold để đánh giá. Các fold lần lượt đóng vai trò validation.

```text
Fold 1: [Validation] [------ Train ------]
Fold 2: [--- Train ---] [Validation] [--- Train ---]
Fold 3: [------ Train ------] [Validation]
...
Fold K: [------ Train ------] [Validation]

Tổng hợp điểm qua K lượt để so sánh cấu hình.
```

### 5.1. Cross-validation dùng để lựa chọn

Trong **ordinary CV**, mỗi cấu hình hyperparameter được đánh giá qua các fold; cấu hình có điểm CV tốt nhất được chọn. Nhưng chính điểm CV đó đã được dùng để lựa chọn, nên nếu báo nó như ước lượng cuối cùng không thiên lệch cho toàn bộ quy trình lựa chọn, kết quả có thể lạc quan.

Ordinary CV rất hữu ích cho **model selection**, nhưng không tự động thay thế một phép đánh giá ngoài độc lập. Khi có test holdout riêng, có thể dùng CV trong development để chọn rồi đánh giá test cuối. Khi không có test riêng và muốn ước lượng hiệu năng của quy trình chọn, cân nhắc nested CV.

### 5.2. Chọn loại fold

| Cấu trúc | Bộ chia thường dùng | Điều kiện |
|---|---|---|
| Phân loại i.i.d. | `StratifiedKFold` | Mỗi lớp có đủ mẫu trong các fold |
| Hồi quy i.i.d. | `KFold` | Không có nhóm/thời gian phụ thuộc cần giữ riêng |
| Nhiều mẫu cùng thực thể | `GroupKFold` | Một group chỉ thuộc một fold |
| Phân loại có nhóm | `StratifiedGroupKFold` khi phù hợp | Cố gắng cân bằng lớp đồng thời giữ group |
| Chuỗi thời gian | `TimeSeriesSplit` / rolling-origin | Train luôn trước validation theo thời gian |
| Không gian | Block/spatial split | Tách khu vực gần nhau theo mục tiêu |
| Graph | Graph-level split hoặc giao thức node/edge cụ thể | Phân biệt inductive và transductive |

Không dùng `KFold(shuffle=True)` cho chuỗi thời gian nếu việc đó làm tương lai lọt vào train. Với dữ liệu nhóm, stratify theo nhãn không quan trọng bằng việc **giữ nguyên group** nếu mục tiêu là thực thể mới.

## 6. Nested cross-validation: tách lựa chọn khỏi ước lượng

Nested CV có hai lớp:

- **Inner loop:** lựa chọn hyperparameter/kiến trúc trên phần train của outer fold.
- **Outer loop:** đánh giá cấu hình được inner loop chọn trên dữ liệu outer validation chưa tham gia lựa chọn.

```mermaid
flowchart TD
    A["Development data"] --> B["Chia outer folds"]
    B --> C["Outer train fold"]
    B --> D["Outer validation fold: giữ ngoài lựa chọn"]
    C --> E["Inner CV trên outer train"]
    E --> F["Thử cấu hình và chọn hyperparameter"]
    F --> G["Fit cấu hình được chọn trên outer train"]
    G --> H["Đánh giá trên outer validation"]
    H --> I["Tổng hợp điểm các outer folds"]
    I --> J["Ước lượng hiệu năng của quy trình lựa chọn"]
```

### 6.1. Vì sao hai lớp này quan trọng?

Nếu dùng cùng một fold vừa chọn hyperparameter vừa báo cáo điểm, điểm đó có xu hướng lạc quan vì cấu hình đã được chọn để phù hợp với fold. Nested CV dành **outer validation** cho đánh giá, còn mọi quyết định nằm trong inner loop.

Outer score phản ánh chất lượng của **quy trình lựa chọn** (bao gồm việc tìm hyperparameter), chứ không chỉ một cấu hình cố định. Các outer folds cho nhiều phép đánh giá trên các phần dữ liệu khác nhau; chúng không hoàn toàn độc lập vì tập train giữa các fold chồng lấn. Vì vậy, không nên diễn giải độ lệch chuẩn giữa folds như sai số chuẩn đơn giản của các phép đo độc lập.

### 6.2. Nested CV không phải là “tối ưu hai lần trên test”

Outer fold không được dùng để điều chỉnh lựa chọn trong inner loop của chính fold đó. Sau khi có outer scores, nhóm nghiên cứu có thể báo cáo ước lượng hiệu năng của quy trình. Để tạo mô hình triển khai, chạy **quy trình inner selection trên toàn bộ development data**, rồi fit mô hình với cấu hình được chọn. Nếu còn một external test đã khóa, đánh giá mô hình cuối trên external test.

Nếu nhóm nhìn outer results rồi sửa phạm vi hyperparameter, kiến trúc hoặc tiền xử lý và tuyên bố outer scores cũ vẫn là đánh giá cuối cho **quy trình mới**, kết luận đó không còn đúng. Quy trình mới chưa được outer evaluation độc lập đánh giá.

## 7. Ví dụ scikit-learn: holdout test với CV lựa chọn

Ví dụ dùng hồi quy giả lập với `StandardScaler` và `Ridge`. Pipeline bảo đảm scaler được fit **bên trong từng fold**; `GridSearchCV` dùng CV trên development data để chọn hệ số regularization \(\alpha\), sau đó fit lại estimator tốt nhất trên toàn bộ development data. Test chỉ được đánh giá sau lựa chọn.

```python
import numpy as np
from sklearn.datasets import make_regression
from sklearn.model_selection import train_test_split, KFold, GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error

# Dữ liệu giả lập: mỗi dòng là một mẫu độc lập theo giả định ví dụ.
X, y = make_regression(
    n_samples=1200,
    n_features=20,
    noise=15.0,
    random_state=7,
)

# Tách test và cất riêng. Không dùng test trong GridSearchCV.
X_dev, X_test, y_dev, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42
)

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("model", Ridge()),
])

inner_cv = KFold(n_splits=5, shuffle=True, random_state=11)
search = GridSearchCV(
    estimator=pipeline,
    param_grid={"model__alpha": [0.01, 0.1, 1.0, 10.0, 100.0]},
    scoring="neg_mean_absolute_error",
    cv=inner_cv,
    refit=True,
    n_jobs=-1,
)

# Chỉ development data tham gia lựa chọn.
search.fit(X_dev, y_dev)
best_model = search.best_estimator_  # Đã refit trên toàn bộ X_dev.
print("Best parameters:", search.best_params_)
print("Best inner-CV MAE:", -search.best_score_)

# Test được mở sau khi đã chọn cấu hình.
test_prediction = best_model.predict(X_test)
test_mae = mean_absolute_error(y_test, test_prediction)
test_rmse = mean_squared_error(
    y_test, test_prediction
) ** 0.5
print("Final test MAE:", test_mae)
print("Final test RMSE:", test_rmse)
```

**Cách diễn giải:**

1. `best_score_` là điểm CV dùng trong lựa chọn; nó có thể lạc quan do đã chọn cấu hình tốt nhất trong grid.
2. `best_estimator_` được refit trên toàn bộ `X_dev` vì `refit=True`.
3. `test_mae` và `test_rmse` là kết quả cuối trên test đã giữ riêng, với điều kiện test không được dùng để thay đổi mô hình.
4. Ví dụ giả định mẫu i.i.d. Nếu dữ liệu thực có patient ID, speaker ID, thiết bị, thời gian hoặc graph, phải thay split phù hợp; không dùng random split mặc định.

## 8. Ví dụ nested CV để ước lượng quy trình lựa chọn

Khi muốn ước lượng hiệu năng của **toàn bộ quy trình chọn alpha** trên development data, có thể lồng một GridSearchCV trong mỗi outer fold:

```python
import numpy as np
from sklearn.model_selection import KFold, GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error

outer_cv = KFold(n_splits=5, shuffle=True, random_state=21)
outer_scores = []
outer_choices = []

for fold, (outer_train, outer_val) in enumerate(
    outer_cv.split(X_dev, y_dev), start=1
):
    inner_cv = KFold(
        n_splits=4, shuffle=True, random_state=100 + fold
    )
    estimator = Pipeline([
        ("scale", StandardScaler()),
        ("model", Ridge()),
    ])
    search = GridSearchCV(
        estimator=estimator,
        param_grid={"model__alpha": [0.01, 0.1, 1.0, 10.0, 100.0]},
        scoring="neg_mean_absolute_error",
        cv=inner_cv,
        refit=True,
        n_jobs=-1,
    )

    # Inner CV chỉ nhìn thấy outer_train.
    search.fit(X_dev[outer_train], y_dev[outer_train])
    prediction = search.predict(X_dev[outer_val])
    score = mean_absolute_error(y_dev[outer_val], prediction)

    outer_scores.append(score)
    outer_choices.append(search.best_params_["model__alpha"])
    print(
        f"Outer fold {fold}: MAE={score:.3f}, "
        f"alpha={outer_choices[-1]}"
    )

print("Nested CV mean MAE:", float(np.mean(outer_scores)))
print("Outer fold MAE:", outer_scores)
print("Chosen alpha by outer fold:", outer_choices)
```

Mỗi outer fold có một lựa chọn hyperparameter riêng. `outer_scores` ước lượng hiệu năng của **quy trình inner selection**, không phải năm phép đo độc lập tuyệt đối. Nếu muốn một mô hình cuối để triển khai, chạy GridSearchCV mới trên toàn bộ development data và refit theo cấu hình được chọn. Nếu đã có test holdout, chỉ đánh giá test sau khi quy trình cuối đã khóa.

### 8.1. Khi nào nên dùng nested CV?

- Dữ liệu nhỏ, không muốn dành quá nhiều dữ liệu cho một validation cố định.
- Cần ước lượng hiệu năng của **model selection procedure**, không chỉ điểm của một cấu hình đã biết trước.
- Nghiên cứu so sánh nhiều kiến trúc/siêu tham số và cần kiểm soát selection bias.
- Muốn báo cáo độ biến động giữa các outer folds.

Nested CV tốn compute hơn vì mỗi outer fold chạy một quy trình lựa chọn bên trong. Với deep learning lớn, có thể cần giảm grid, dùng random/Bayesian search có ngân sách cố định hoặc giữ một holdout test lớn hơn. Không được tiết kiệm compute bằng cách cho outer validation tham gia lựa chọn của chính outer fold.

## 9. Nhóm, thời gian và graph trong inner/outer split

Kỹ thuật nested CV không tự sửa được cách chia dữ liệu sai. **Cả inner split lẫn outer split đều phải phản ánh mục tiêu triển khai.**

### 9.1. Grouped nested CV

Nếu mục tiêu là bệnh nhân mới hoặc speaker mới, một group không được xuất hiện đồng thời trong hai phần của cùng fold. Ví dụ dùng `GroupKFold`:

```python
from sklearn.model_selection import GroupKFold, GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error

# X_dev, y_dev và groups_dev có cùng số dòng/thứ tự.
outer = GroupKFold(n_splits=5)
scores = []

for outer_train, outer_val in outer.split(
    X_dev, y_dev, groups=groups_dev
):
    inner = GroupKFold(n_splits=4)
    pipe = Pipeline([
        ("scale", StandardScaler()),
        ("model", Ridge()),
    ])
    search = GridSearchCV(
        pipe,
        {"model__alpha": [0.01, 0.1, 1.0, 10.0]},
        scoring="neg_mean_absolute_error",
        cv=inner,
        refit=True,
    )
    search.fit(
        X_dev[outer_train],
        y_dev[outer_train],
        groups=groups_dev[outer_train],
    )
    pred = search.predict(X_dev[outer_val])
    scores.append(mean_absolute_error(y_dev[outer_val], pred))

print("Grouped nested CV MAE:", scores)
```

Đoạn mã giả định có đủ số group độc lập để tạo 5 outer folds và 4 inner folds. Nếu số nhóm ít hoặc phân phối nhãn theo nhóm mất cân bằng, cần thiết kế số fold và báo giới hạn. Với phân loại nhiều lớp có nhóm, cân nhắc `StratifiedGroupKFold` khi có trong phiên bản scikit-learn và khi điều kiện dữ liệu cho phép.

### 9.2. Time-series split

Với dự báo tương lai, fold validation phải nằm **sau** fold train. Không shuffle ngẫu nhiên các mốc thời gian. `TimeSeriesSplit` hoặc rolling-origin có thể dùng trong inner/outer loop, nhưng cần xét:

- Lookback và forecast horizon.
- Thời điểm nhãn thực sự khả dụng.
- Gap/embargo để ngăn nhãn của train kéo qua ranh giới validation.
- Feature có dùng dữ liệu tương lai hay không.
- Mô hình có được phép dùng lịch sử ngay trước ranh giới làm input không.

Nếu có cả **thực thể mới và tương lai mới**, một split theo thời gian đơn thuần chưa đủ; phải thiết kế outer/inner folds giữ đồng thời ranh giới thời gian và group theo đúng câu hỏi nghiên cứu.

### 9.3. Graph evaluation

- **Graph classification inductive:** chia theo graph ID; mọi node/edge của một graph thuộc cùng split.
- **Node classification transductive:** có thể quan sát cấu trúc/đặc trưng graph theo giao thức, nhưng nhãn validation/test không được dùng trong training loss hoặc lựa chọn ngoài phạm vi được phép.
- **Link prediction:** cạnh cần đánh giá phải được loại khỏi input graph theo protocol; xử lý cả hai chiều cạnh của graph vô hướng và negative sampling.

Nếu inner loop chọn kiến trúc dựa trên validation node labels thì outer protocol cũng phải giữ riêng node labels theo đúng cách triển khai. Không dùng một kết quả transductive để tuyên bố khả năng tổng quát hóa sang graph hoàn toàn mới.

## 10. Deep learning: tách lựa chọn checkpoint và test

Trong mạng nơ-ron, nhiều quyết định được đưa ra **qua từng epoch**. Một quy trình chuẩn:

1. Fit model trên train; cập nhật gradient chỉ từ train.
2. Đánh giá validation theo metric đã chọn.
3. Lưu checkpoint tốt nhất theo validation; early stopping dựa trên validation.
4. Khóa kiến trúc, optimizer, số epoch/checkpoint, threshold và các lựa chọn khác.
5. Nạp checkpoint được chọn và đánh giá test độc lập.

```mermaid
flowchart LR
    A["Train batches"] --> B["Forward + loss + backward"]
    B --> C["Optimizer update"]
    C --> A
    C --> D["Cuối epoch: validation eval"]
    D --> E["Chọn checkpoint / patience"]
    E --> F["Khóa mô hình"]
    F --> G["Test evaluation"]
```

### 10.1. Ví dụ PyTorch: checkpoint theo validation

Mã sau minh họa phân loại hai lớp. Giả sử `train_loader` và `val_loader` đã được tạo từ split hợp lệ, còn `test_loader` được giữ ngoài quá trình lựa chọn:

```python
import copy
import torch
from torch import nn
from torch.nn import functional as F

model = nn.Sequential(
    nn.Linear(20, 64),
    nn.ReLU(),
    nn.Dropout(0.2),
    nn.Linear(64, 2),
).to(device)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

best_val_loss = float("inf")
best_state = None
best_epoch = None
patience = 10
wait = 0

for epoch in range(1, 101):
    model.train()
    for inputs, targets in train_loader:
        inputs = inputs.to(device)
        targets = targets.to(device, dtype=torch.long)
        optimizer.zero_grad(set_to_none=True)
        logits = model(inputs)
        loss = F.cross_entropy(logits, targets)
        loss.backward()
        optimizer.step()

    model.eval()
    val_loss_sum = 0.0
    val_count = 0
    with torch.inference_mode():
        for inputs, targets in val_loader:
            inputs = inputs.to(device)
            targets = targets.to(device, dtype=torch.long)
            logits = model(inputs)
            val_loss_sum += F.cross_entropy(
                logits, targets, reduction="sum"
            ).item()
            val_count += targets.numel()

    if val_count == 0:
        raise ValueError("Validation set rỗng")
    val_loss = val_loss_sum / val_count

    if val_loss < best_val_loss:
        best_val_loss = val_loss
        best_state = copy.deepcopy(model.state_dict())
        best_epoch = epoch
        wait = 0
    else:
        wait += 1

    if wait >= patience:
        break

if best_state is None:
    raise RuntimeError("Không có checkpoint validation")
model.load_state_dict(best_state)
model.eval()
print("Selected epoch:", best_epoch)
```

Sau bước này, mô hình đã được chọn bằng validation. Chỉ khi cấu hình cuối đã khóa mới chạy test:

```python
@torch.inference_mode()
def final_test(model, test_loader, device):
    model.eval()
    loss_sum = 0.0
    correct = 0
    count = 0
    for inputs, targets in test_loader:
        inputs = inputs.to(device)
        targets = targets.to(device, dtype=torch.long)
        logits = model(inputs)
        loss_sum += F.cross_entropy(
            logits, targets, reduction="sum"
        ).item()
        correct += (logits.argmax(dim=-1) == targets).sum().item()
        count += targets.numel()
    if count == 0:
        raise ValueError("Test set rỗng")
    return {
        "loss": loss_sum / count,
        "accuracy": correct / count,
    }

# Gọi sau khi đã khóa mọi quyết định phát triển.
test_result = final_test(model, test_loader, device)
print(test_result)
```

Ví dụ chỉ minh họa một lần lựa chọn checkpoint bằng validation. Trong thực nghiệm thật, nếu còn thay threshold, calibration, ensemble hoặc postprocessing, các bước đó cũng phải được quyết định từ validation/development data trước khi test.

### 10.2. Có nên refit trên train + validation?

Sau khi chọn hyperparameter, có hai chiến lược hợp lệ, tùy giao thức:

**Chiến lược A — Giữ checkpoint đã chọn:** huấn luyện trên train, dùng validation chọn epoch/checkpoint và đánh giá chính checkpoint đó trên test. Cách này đơn giản, giữ đúng mô hình đã được validation chọn.

**Chiến lược B — Refit trên toàn development:** dùng validation/CV để chọn hyperparameter và quy tắc huấn luyện (ví dụ số epoch), sau đó fit lại model trên train + validation với hyperparameter đã khóa. Test được giữ riêng. Khi refit, không dùng test để quyết định số epoch; số epoch hoặc lịch phải được xác định từ quy trình development trước đó, chẳng hạn median best epoch qua inner folds.

Không có quyền “học thêm trên test” chỉ vì đã chọn cấu hình. Nếu dùng test để chọn số epoch của lần refit, test đã bị đưa vào vòng lựa chọn.

## 11. Threshold, calibration và ensemble cũng phải tách

Trong phân loại nhị phân, mô hình thường xuất xác suất \(p(y=1\mid x)\). Ngưỡng mặc định 0,5 không phải lúc nào cũng phù hợp. Nếu mục tiêu là tối ưu F1, recall tối thiểu hoặc chi phí false negative/false positive, threshold có thể được chọn trên validation:

\[
\hat y=\mathbf{1}[p(y=1\mid x)\geq t].
\]

Chọn \(t\) bằng cách quét threshold trên test rồi báo F1 tốt nhất là **dùng test để lựa chọn**. Quy tắc đúng:

1. Xác định metric/chi phí.
2. Chọn threshold trên validation.
3. Khóa threshold.
4. Áp dụng threshold đó lên test và báo kết quả.

Tương tự, **calibration** (Platt scaling, isotonic regression, temperature scaling) phải fit trên validation/calibration set được dành riêng; không fit calibrator trên test rồi báo calibration error như phép đo độc lập. Ensemble weights và quy tắc chọn thành viên cũng là siêu tham số.

Nếu validation đã được dùng quá nhiều cho cả checkpoint, threshold và calibration, có thể cần inner CV hoặc tách một **calibration subset** riêng trong development.

## 12. Tiền huấn luyện và dữ liệu không nhãn

Tiền huấn luyện tự giám sát hoặc mô hình pretrained làm ranh giới đánh giá phức tạp hơn:

- **Inductive protocol:** encoder không được học từ chính các mẫu test bị giữ kín nếu mục tiêu là đánh giá trên dữ liệu chưa từng gặp.
- **Transductive protocol:** có bài toán cho phép nhìn đặc trưng không nhãn của tập dự đoán; phải công bố rõ giả định và không so trực tiếp với inductive nếu điều kiện khác nhau.
- **External pretraining:** checkpoint công khai có thể đã gặp dữ liệu benchmark hoặc near-duplicate. Cần ghi nguồn, phiên bản và nguy cơ contamination.
- **Semi-supervised learning:** pseudo-label trên dữ liệu train không nhãn có thể hợp lệ; không được sử dụng nhãn test để cập nhật mô hình.
- **Retrieval/embedding:** corpus dùng để tạo chỉ mục hoặc embedding cũng cần được kiểm soát; test document không nên vô tình xuất hiện trong kho truy hồi nếu giao thức yêu cầu tài liệu mới.

Một điểm số cao sau pretraining trên toàn benchmark **không tương đương** điểm số của mô hình chỉ học từ train. Cần báo cáo chính xác mô hình đã nhìn thấy dữ liệu nào, có nhãn hay không và theo protocol nào.

## 13. So sánh mô hình: metric, seed và độ bất định

### 13.1. Chọn metric trước khi mở test

| Nhiệm vụ | Metric có thể phù hợp | Cần báo thêm |
|---|---|---|
| Phân loại lệch lớp | Macro-F1, balanced accuracy, PR-AUC | Recall/precision lớp quan trọng, confusion matrix |
| Phân loại đa lớp | Accuracy, macro-F1 | Per-class metric và calibration nếu xác suất được dùng |
| Hồi quy | MAE, RMSE, \(R^2\) | Sai số theo nhóm/horizon và đơn vị gốc |
| Segmentation | IoU, Dice | Metric theo lớp/đối tượng |
| ASR | WER, CER | Theo speaker, session, điều kiện thu |
| Dự báo chuỗi | MAE/RMSE theo horizon | Theo thiết bị, mùa, thời điểm |
| Link prediction | MRR, Hits@K, ROC-AUC tùy protocol | Negative sampling và cạnh bị loại khỏi graph |

Metric chính phải gắn với **mục tiêu triển khai**. Nếu chỉ chọn metric sau khi nhìn test rồi báo metric có lợi nhất, kết quả cũng bị selection bias.

### 13.2. Nhiều seed và so sánh paired

Deep learning có biến động do khởi tạo, thứ tự batch, dropout, augmentation và nondeterminism của phần cứng. Thay vì chỉ báo seed tốt nhất, nên chạy nhiều seed theo ngân sách hợp lý và báo:

- Trung bình và độ phân tán (ví dụ standard deviation) của metric.
- Số seed, cách khởi tạo và các nguồn ngẫu nhiên được cố định.
- Chi phí compute và quy tắc chọn checkpoint cho từng seed.

Khi so hai mô hình trên **cùng test samples**, kết quả là paired theo từng mẫu; có thể phân tích chênh lệch metric trên cùng mẫu hoặc bootstrap phù hợp. Nếu các mẫu phụ thuộc trong cùng bệnh nhân/graph/máy, resample ở **mức group độc lập**, không coi mọi patch/cửa sổ là độc lập.

**Không chọn seed có test score cao nhất.** Seed là nguồn biến động cần mô tả, không phải cơ hội để tối ưu test.

### 13.3. Khoảng tin cậy không xóa được selection bias

Bootstrap hoặc khoảng tin cậy giúp mô tả độ bất định lấy mẫu **sau khi protocol đã được xác định**. Chúng không khắc phục việc đã thử nhiều cấu hình trên test rồi chọn cấu hình thắng. Nếu test đã bị dùng cho lựa chọn, khoảng tin cậy tính quanh điểm thắng vẫn không khôi phục tính độc lập đã mất.

## 14. Báo cáo thực nghiệm có thể tái lập

Một báo cáo đủ để người khác hiểu kết quả nên ghi:

| Thành phần | Nội dung cần lưu |
|---|---|
| Câu hỏi triển khai | Dự đoán mẫu mới, người mới, thời gian mới, vùng mới hay graph mới |
| Dataset | Phiên bản, nguồn, thời gian thu, checksum/manifest, nhãn và chính sách lọc |
| Split | Đơn vị chia, seed, group/time constraints, số mẫu/nhóm/lớp mỗi tập |
| Selection protocol | Holdout, CV, nested CV; inner/outer folds và metric lựa chọn |
| Search space | Danh sách kiến trúc, LR, weight decay, dropout, batch, epoch, threshold |
| Preprocessing | Pipeline, bước fit ở fold nào, tokenizer/encoder/pretraining |
| Training | Optimizer, scheduler, số update, precision, accumulation, checkpoint |
| Randomness | Seed, số lần chạy, deterministic settings nếu có |
| Final evaluation | Test chỉ mở sau khi khóa; metric định trước, khoảng tin cậy, phân nhóm |
| Compute | GPU/CPU, thời gian, peak memory, số lượt thử và ngân sách tuning |

Nên lưu **toàn bộ kết quả các cấu hình đã thử** trên development data, không chỉ kết quả tốt nhất. Điều này giúp phát hiện search quá rộng, lựa chọn thiếu ổn định và các cấu hình có hiệu năng tương đương nhưng chi phí khác nhau.

## 15. Tình huống: so sánh CNN và Transformer cho ảnh sản phẩm

Giả sử một nhóm nghiên cứu có ảnh sản phẩm từ nhiều nhà máy. Mục tiêu triển khai là phân loại lỗi trên **nhà máy mới**. Mỗi sản phẩm có nhiều ảnh, mỗi nhà máy có điều kiện ánh sáng và camera khác nhau.

### 15.1. Thiết kế sai

Nhóm chia ngẫu nhiên từng ảnh thành train/validation/test. Họ thử 30 cấu hình CNN và 30 cấu hình Transformer, chọn cấu hình có test macro-F1 cao nhất. Điểm số rất cao nhưng nhiều ảnh cùng sản phẩm/nhà máy xuất hiện ở các tập.

Có hai vấn đề:

1. **Leakage do split:** mô hình có thể nhận diện đặc điểm sản phẩm/camera đã thấy, không đo khả năng trên nhà máy mới.
2. **Selection bias:** test được dùng để chọn trong 60 cấu hình nên điểm thắng không còn là đánh giá cuối độc lập.

### 15.2. Thiết kế phù hợp hơn

1. Chốt mục tiêu “nhà máy mới” và chia **theo nhà máy**. Nếu số nhà máy ít, cân nhắc leave-one-factory-out hoặc grouped CV, đồng thời nêu giới hạn số nhóm.
2. Dành một nhà máy hoặc một nhóm nhà máy làm **external test** nếu dữ liệu cho phép; không mở kết quả trong quá trình tuning.
3. Trên development factories, dùng inner CV/group split để chọn kiến trúc, augmentation, learning rate và regularization.
4. Chọn checkpoint/threshold trên validation; fit preprocessing và feature selection chỉ trong fold train.
5. Khóa quy trình; đánh giá external test theo macro-F1, recall từng loại lỗi, false negative và độ ổn định theo camera.
6. Báo cáo nhiều seed và chi phí compute; không chỉ báo seed hoặc cấu hình tốt nhất.

### 15.3. Bảng kết quả giả định để thảo luận

| Quy trình | Validation macro-F1 | External test macro-F1 | Có thể kết luận gì? |
|---|---:|---:|---|
| Random split ảnh, chọn theo test | 0,96 | 0,98 | Không thể dùng làm ước lượng độc lập cho nhà máy mới |
| Group CV theo nhà máy, khóa cấu hình | 0,84 | 0,81 | Gần mục tiêu triển khai hơn; vẫn cần xem số nhà máy và độ bất định |
| Group CV + augmentation đã chọn trên inner CV | 0,87 | 0,85 | Có tín hiệu cải thiện trong ví dụ; cần nhiều seed/nhà máy để xác nhận |

*Toàn bộ số liệu là giả định minh họa, không phải kết quả thực nghiệm.*

Điểm quan trọng không phải mô hình nào có số lớn nhất trong bảng, mà là **quy trình nào trả lời đúng câu hỏi triển khai mà không sử dụng dữ liệu đánh giá cuối để lựa chọn**.

## 16. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Dùng test để chọn hyperparameter | Test trở thành validation; điểm cuối lạc quan | Chuyển lựa chọn sang development/inner CV |
| Chọn checkpoint bằng test loss | Dùng thông tin test theo epoch | Early stopping theo validation |
| Fit scaler/PCA trên toàn bộ dữ liệu trước CV | Leakage từ validation/outer fold | Đưa preprocessing vào Pipeline bên trong CV |
| Random split ảnh/clip/window khi có nhóm | Cùng thực thể xuất hiện nhiều tập | Group split theo đơn vị triển khai |
| Shuffle chuỗi thời gian | Tương lai lọt vào train | Chronological/rolling-origin split |
| Chọn seed tốt nhất trên test | Selection bias theo ngẫu nhiên | Báo nhiều seed, quy tắc seed định trước |
| Dùng outer fold để sửa search trong cùng nested CV | Outer evaluation bị dùng cho lựa chọn | Giữ outer fold độc lập; đánh giá lại protocol mới |
| Chọn threshold/calibrator trên test | Test bị tham gia hậu xử lý | Fit trên validation/calibration set |
| Chỉ báo metric thắng lợi | Bỏ qua lỗi lớp hiếm/nhóm quan trọng | Định trước metric chính và báo phân tích bổ sung |
| Báo CI nhưng bỏ qua test reuse | CI không sửa selection bias | Tạo đánh giá độc lập mới nếu test đã bị dùng |
| Pretraining trên benchmark test mà không công bố | Contamination, protocol không so sánh được | Ghi nguồn và phân biệt inductive/transductive |
| Chọn split có kết quả đẹp nhất | Lựa chọn trên dữ liệu đánh giá | Định nghĩa split trước, lưu manifest |

## 17. Bài tập tự kiểm tra

**Câu 1.** Một nhóm train 10 kiến trúc, xem test accuracy và chọn kiến trúc có test accuracy cao nhất. Vì sao điểm test của mô hình thắng không còn là ước lượng cuối độc lập?

**Câu 2.** Phân biệt vai trò của validation và test trong một quy trình holdout. Nếu dùng validation để chọn checkpoint mỗi epoch, điều đó có hợp lệ không?

**Câu 3.** Trong nested CV, inner loop và outer loop làm nhiệm vụ gì? Vì sao không được dùng outer validation để chọn learning rate của chính outer fold?

**Câu 4.** Một pipeline chạy StandardScaler.fit trên toàn bộ X trước khi GridSearchCV. Vì sao điều này tạo leakage? Cách sửa trong scikit-learn là gì?

**Câu 5.** Mục tiêu là nhận diện bệnh nhân mới, dữ liệu có 500 ảnh từ 20 bệnh nhân. Nên chia theo ảnh hay patient ID? Nếu bootstrap khoảng tin cậy, nên resample ở mức nào?

**Câu 6.** Với dự báo chuỗi thời gian, tại sao KFold shuffle ngẫu nhiên có thể làm kết quả quá lạc quan? Nêu một cách chia phù hợp hơn.

**Câu 7.** Nhóm dùng validation để chọn threshold và calibration, sau đó dùng test để đánh giá. Đây có phải quy trình hợp lệ không? Điều kiện nào cần được bảo đảm?

**Câu 8.** Nested CV cho 5 outer scores. Nhóm dùng kết quả outer để thay search space rồi báo 5 scores cũ là ước lượng cho protocol mới. Sai ở đâu?

**Câu 9.** Một mô hình có test score trung bình qua 5 seed là 0,84, nhóm chỉ báo seed tốt nhất 0,91. Vì sao báo cáo như vậy gây hiểu nhầm?

**Câu 10.** Pretrained encoder được học tự giám sát trên toàn bộ ảnh benchmark, bao gồm ảnh test không nhãn. Có thể so trực tiếp với encoder chỉ tiền huấn luyện trên train theo giao thức inductive không?

### Đáp án tự đối chiếu

1. Test đã được dùng để **chọn người thắng** trong 10 cấu hình; điểm cao nhất chịu selection bias. Cần lựa chọn trên validation/inner CV và một test độc lập chưa tham gia quyết định.
2. Validation dùng để chọn checkpoint/siêu tham số; test chỉ đánh giá sau khi khóa lựa chọn. Dùng validation mỗi epoch cho early stopping là hợp lệ nếu không dùng test và quy tắc đã được xác định.
3. Inner loop chọn hyperparameter trên outer train; outer loop đánh giá cấu hình được inner loop chọn trên dữ liệu chưa tham gia lựa chọn. Nếu outer validation chọn LR, nó đã đi vào model selection và outer score không còn đánh giá độc lập.
4. Scaler đã học mean/std từ cả validation folds trước khi chia fold; thông tin đánh giá lọt vào preprocessing. Đưa `StandardScaler()` vào `Pipeline` cùng estimator để mỗi fold fit scaler trên phần train riêng.
5. Chia theo **patient ID** để bệnh nhân không xuất hiện ở cả train và test. Bootstrap theo bệnh nhân (hoặc đơn vị độc lập phù hợp), không coi 500 ảnh là 500 bệnh nhân độc lập.
6. Shuffle có thể cho phép train chứa mốc tương lai so với validation, hoặc các cửa sổ chồng lấn gần nhau rơi vào hai tập. Dùng chronological split, `TimeSeriesSplit` hoặc rolling-origin với gap phù hợp.
7. **Có**, nếu threshold và calibration được fit/chọn chỉ trên validation/calibration data; sau đó khóa mọi quyết định và áp dụng một lần lên test độc lập.
8. Outer scores cũ đã đánh giá protocol search space cũ. Khi dùng chúng để sửa search space, outer results đã tham gia lựa chọn protocol mới; cần một đánh giá ngoài mới cho kết luận không thiên lệch về protocol mới.
9. Chọn seed theo test là một dạng lựa chọn trên test. Báo trung bình và độ phân tán qua các seed theo quy tắc đã định, cùng chi phí và checkpoint protocol.
10. **Không thể so trực tiếp như cùng protocol inductive.** Mô hình thứ nhất đã nhìn đặc trưng test trong pretraining (transductive exposure); phải công bố điều kiện và thiết kế so sánh cùng phạm vi dữ liệu nhìn thấy.

## Ghi nhớ

- **Train để học; validation/inner CV để lựa chọn; test/outer fold để đánh giá quy trình chưa dùng cho lựa chọn.**
- Mọi quyết định dựa trên một tập — hyperparameter, checkpoint, threshold, calibration, seed, feature — đều khiến tập đó tham gia model selection.
- Thử nhiều cấu hình trên test rồi chọn điểm cao nhất tạo **selection bias/winner's curse**; không cần dùng gradient test mới gây ra vấn đề.
- **Nested CV** đặt lựa chọn ở inner loop và đánh giá ở outer loop; cả hai lớp split phải phù hợp mục tiêu tổng quát hóa.
- Preprocessing học thống kê phải fit bên trong từng train fold; dùng Pipeline để giảm leakage.
- Group, time, spatial và graph split phải phản ánh đúng đơn vị triển khai; random row split không phải mặc định đúng.
- Báo cáo metric định trước, nhiều seed, độ bất định, search space, nguồn pretraining và chi phí; không chọn seed/cấu hình bằng test.

Tách lựa chọn siêu tham số khỏi đánh giá cuối cùng là nền tảng để kết quả học sâu có thể tin cậy và tái lập. Một con số test chỉ có ý nghĩa khi dữ liệu tạo ra nó **thực sự nằm ngoài quá trình đưa ra quyết định**; đó là điều kiện cần để so sánh công bằng kiến trúc, biểu diễn và phương pháp tối ưu trong **AI_DEEP_LEARNING**.
