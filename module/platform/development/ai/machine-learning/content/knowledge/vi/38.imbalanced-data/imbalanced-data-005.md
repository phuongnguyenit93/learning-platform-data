# Random oversampling và rủi ro overfitting
## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mất cân bằng lớp và vì sao accuracy có thể gây hiểu nhầm.
2. Mô tả cơ chế random oversampling bằng cách lấy mẫu có hoàn lại từ lớp thiểu số.
3. Chọn và diễn giải sampling strategy cho bài toán nhị phân và đa lớp.
4. Phân biệt random oversampling với class weighting, threshold tuning và SMOTE.
5. Nhận diện rủi ro overfitting do lặp lại mẫu, nhiễu nhãn và ngoại lệ.
6. Chia train/validation/test trước khi resampling để tránh leakage.
7. Đặt RandomOverSampler trong imbalanced-learn Pipeline khi dùng cross-validation.
8. Đánh giá mô hình bằng metric phù hợp với lớp thiểu số và tỷ lệ lớp triển khai.
9. Hiểu tác động của resampling lên xác suất dự đoán, calibration và decision threshold.
10. Thiết kế thí nghiệm so sánh random oversampling với baseline và phương pháp thay thế.

Bài thuộc chương **Dữ liệu mất cân bằng** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trọng tâm của bài là tăng mức độ xuất hiện của lớp thiểu số trong dữ liệu huấn luyện bằng cách lấy lại các quan sát đã có. Kỹ thuật này dễ triển khai và là baseline hữu ích, nhưng không tạo thêm thông tin độc lập; nếu lặp mẫu quá mức, mô hình có thể ghi nhớ các quan sát thiểu số thay vì học quy luật có thể khái quát.

## 1. Bài toán phân loại mất cân bằng

Một bài toán classification mất cân bằng có số quan sát giữa các lớp chênh lệch đáng kể. Ví dụ:

- Phát hiện giao dịch gian lận: 0,5% giao dịch là gian lận.
- Phát hiện lỗi sản phẩm: 2% sản phẩm được kiểm tra có lỗi.
- Sàng lọc sự cố: phần lớn phiên hoạt động bình thường, chỉ một tỷ lệ nhỏ có sự cố.
- Dự đoán khách hàng rời bỏ: nhóm rời bỏ nhỏ hơn nhiều nhóm tiếp tục sử dụng.

Giả sử có 10.000 giao dịch, trong đó 100 giao dịch gian lận và 9.900 giao dịch bình thường. Một mô hình luôn dự đoán “bình thường” đạt accuracy 99%, nhưng recall của lớp gian lận bằng 0.

Vì vậy, accuracy đơn lẻ không phản ánh khả năng tìm lớp hiếm. Cần xem confusion matrix, precision, recall, F1, balanced accuracy và PR-AUC tùy mục tiêu.

## 2. Random oversampling là gì?

Random oversampling (ROS) tăng số quan sát của lớp thiểu số trong tập huấn luyện bằng cách lấy ngẫu nhiên các quan sát hiện có của lớp đó, thường là **lấy mẫu có hoàn lại** (sampling with replacement).

Nếu một lớp có 100 mẫu và mục tiêu là tăng lên 500 mẫu, thuật toán lấy thêm 400 lần từ 100 mẫu ban đầu. Một mẫu có thể được chọn nhiều lần; vì vậy tập sau resampling có 500 dòng của lớp đó nhưng không có 500 quan sát độc lập.

ROS không tạo ra điểm dữ liệu mới nằm giữa các quan sát. Nó lặp lại nguyên bản ghi, giữ nguyên feature và label của bản ghi được chọn.

### 2.1. Ví dụ trước và sau oversampling

| Lớp | Trước ROS | Sau ROS |
|---|---:|---:|
| Bình thường (0) | 9.900 | 9.900 |
| Gian lận (1) | 100 | 4.950 |
| Tổng | 10.000 | 14.850 |

Ví dụ này cân bằng số mẫu hai lớp bằng cách lặp lại mẫu gian lận. Trong thực tế, không nhất thiết phải đưa tỷ lệ về 1:1; mức resampling cần được chọn trên validation theo metric và chi phí nghiệp vụ.

## 3. Cơ chế lấy mẫu có hoàn lại

Giả sử lớp thiểu số có các quan sát:

\[
D_{minority}=\{x_1,x_2,\ldots,x_m\}.
\]

ROS lấy ngẫu nhiên các chỉ số từ tập \(\{1,\ldots,m\}\) có hoàn lại để tạo thêm bản sao. Vì có hoàn lại, một chỉ số có thể xuất hiện nhiều lần và một số mẫu khác có thể không được chọn thêm.

Nếu cần thêm \(q\) quan sát, số lần mỗi mẫu được chọn thêm tuân theo phân phối đa thức trong trường hợp lấy đều. Số bản sao của từng mẫu không nhất thiết bằng nhau.

Hệ quả:

- Mẫu được chọn nhiều lần có trọng số hiệu dụng lớn hơn trong loss.
- Mẫu thiểu số không được chọn vẫn chỉ có một bản ghi gốc.
- Không có thêm biến thiên tự nhiên của lớp thiểu số.
- Các điểm hiếm, nhiễu hoặc gán nhãn sai có thể được lặp lại.

## 4. Xác định mức oversampling

Không nên mặc định cân bằng hoàn toàn mọi lớp. Mức oversampling cần phản ánh mục tiêu và được đánh giá qua validation giữ nguyên phân phối tự nhiên.

### 4.1. Tỷ lệ sampling_strategy cho bài toán nhị phân

Với RandomOverSampler trong imbalanced-learn, giá trị float của sampling_strategy biểu thị tỷ lệ:

\[
\alpha_{os}=
\frac{N_{minority,\ after}}
{N_{majority}}.
\]

Ví dụ nếu lớp đa số có 1.000 mẫu và chọn alpha_os=0,5, lớp thiểu số sau resampling có 500 mẫu.

Nếu trước resampling lớp thiểu số có 100 mẫu, ROS cần bổ sung 400 bản sao để đạt mục tiêu này.

### 4.2. Các lựa chọn thường gặp

- sampling_strategy="auto": tăng các lớp không phải lớp đa số theo quy tắc mặc định của thư viện.
- Float trong khoảng (0, 1] cho bài toán nhị phân: đặt tỷ lệ thiểu số/đa số sau resampling.
- Dictionary: chỉ định số lượng mẫu mục tiêu cho từng lớp; hữu ích cho đa lớp.
- Callable: tính số lượng mục tiêu từ phân phối lớp đầu vào khi cần quy tắc linh hoạt.

Float không được hỗ trợ như một tỷ lệ chung cho bài toán đa lớp trong RandomOverSampler; hãy dùng dictionary hoặc chiến lược phù hợp.

### 4.3. Chọn tỷ lệ bằng validation

Có thể thử các tỷ lệ như 0,25; 0,5; 0,75; 1,0 và so sánh:

- Recall lớp thiểu số.
- Precision lớp thiểu số.
- Macro-F1 hoặc balanced accuracy.
- PR-AUC nếu bài toán nhị phân và xác suất/score phù hợp.
- False positive theo chi phí vận hành.

Không chọn tỷ lệ chỉ dựa trên phân phối lớp sau resampling. Tỷ lệ tốt phụ thuộc mô hình, feature, lượng dữ liệu, độ nhiễu và mục tiêu triển khai.

## 5. Vì sao random oversampling có thể gây overfitting?

ROS tăng tần suất xuất hiện của các mẫu thiểu số trong quá trình fit. Nó không cung cấp ví dụ độc lập mới, nên mô hình có thể học quá sát các bản ghi được lặp lại.

### 5.1. Ghi nhớ các mẫu lặp

Với mô hình linh hoạt như cây sâu, boosting hoặc neural network lớn, một số bản ghi thiểu số có thể xuất hiện nhiều lần. Mô hình có thể tạo quy tắc rất cụ thể quanh những điểm đó.

Dấu hiệu:

- Train recall tăng mạnh.
- Validation recall hoặc PR-AUC không cải thiện tương ứng.
- Khoảng cách train-validation lớn hơn.
- Kết quả thay đổi nhiều theo random seed.

### 5.2. Nhân bản nhiễu nhãn

Nếu một mẫu thiểu số bị gán nhãn sai, ROS có thể lặp nó nhiều lần. Mô hình nhận tín hiệu sai lặp đi lặp lại và có thể học decision boundary lệch.

### 5.3. Nhân bản ngoại lệ

Một ngoại lệ hợp lệ nhưng hiếm có thể được lấy nhiều lần. Mô hình có thể xem trường hợp đặc biệt đó như một quy luật phổ biến hơn thực tế.

### 5.4. Thiếu đa dạng trong lớp thiểu số

Nếu 100 mẫu thiểu số chỉ đại diện cho một vài nhóm con, oversampling lên 5.000 dòng vẫn chỉ lặp lại những nhóm đó. Các kiểu gian lận, lỗi hoặc hành vi hiếm chưa có trong dữ liệu vẫn không được mô hình học.

### 5.5. Không khắc phục được thiếu dữ liệu gốc

ROS không thay thế việc thu thập thêm nhãn, cải thiện quy trình lấy mẫu hoặc bổ sung feature có ích. Khi lớp thiểu số quá nhỏ, cần báo cáo giới hạn về độ tin cậy và xem xét thu thập thêm dữ liệu.

## 6. Data leakage nếu resampling sai thời điểm

Một lỗi nghiêm trọng là oversample toàn bộ dataset trước khi chia train/test hoặc trước cross-validation.

Ví dụ: một bản ghi thiểu số được nhân bản thành nhiều dòng. Nếu sau đó chia ngẫu nhiên, bản gốc có thể vào train còn bản sao vào test. Mô hình đã thấy chính quan sát đó khi huấn luyện, khiến test score lạc quan giả tạo.

Quy tắc:

1. Chia train/validation/test trên dữ liệu gốc.
2. Chỉ resample phần train.
3. Trong cross-validation, resample riêng train fold ở mỗi lượt.
4. Validation và test giữ nguyên phân phối lớp tự nhiên.

Không oversample validation/test để làm metric đẹp hoặc cân bằng. Các tập này cần phản ánh phân phối mà mô hình sẽ gặp khi triển khai.

## 7. Dùng imbalanced-learn Pipeline với cross-validation

Khi chạy cross-validation, đặt RandomOverSampler bên trong pipeline. Trong mỗi fold, pipeline sẽ:

- Fit preprocessing trên train fold.
- Resample train fold.
- Fit estimator trên train fold đã resample.
- Đánh giá trên validation fold chưa resample.

Đây là cách ngăn các bản sao xuất hiện đồng thời ở train và validation của cùng fold.

Lưu ý dùng imblearn.pipeline.Pipeline, vì sampler cần phương thức fit_resample; sklearn Pipeline thông thường không xử lý sampler như một bước trung gian theo cách này.

## 8. Random oversampling và class weighting

Hai cách này đều có thể tăng ảnh hưởng của lớp thiểu số lên quá trình học nhưng cơ chế khác nhau.

| Tiêu chí | Random oversampling | Class weighting |
|---|---|---|
| Cách tác động | Lặp mẫu thiểu số | Tăng trọng số loss của lớp |
| Số dòng train | Tăng | Giữ nguyên |
| Tạo quan sát mới | Không | Không |
| Phụ thuộc estimator | Ít hơn, sampler tách riêng | Estimator phải hỗ trợ weight |
| Rủi ro | Ghi nhớ bản sao, nhân bản nhiễu | Trọng số quá lớn làm mô hình nhạy với nhiễu |
| Chi phí | Tăng kích thước dữ liệu | Thường không tăng số dòng |

Nên thử cả hai như các baseline riêng. Không mặc định kết hợp class_weight mạnh với ROS mạnh, vì có thể bù mất cân bằng hai lần và làm false positive tăng cao.

## 9. Random oversampling và threshold tuning

Classifier thường tạo score hoặc xác suất, sau đó dùng threshold để chuyển thành nhãn. Threshold mặc định 0,5 không nhất thiết tối ưu khi lớp hiếm hoặc chi phí lỗi bất đối xứng.

Có thể giữ dữ liệu train gốc, fit mô hình, sau đó chọn threshold trên validation có phân phối tự nhiên. Threshold thấp hơn thường tăng recall và có thể giảm precision; threshold cao hơn thường tăng precision và giảm recall.

Threshold tuning không làm thay đổi mô hình đã fit, trong khi ROS làm thay đổi phân phối dữ liệu huấn luyện. Hai kỹ thuật giải quyết các phần khác nhau của bài toán và có thể được so sánh riêng hoặc kết hợp có kiểm soát.

## 10. Random oversampling và SMOTE

SMOTE tạo mẫu tổng hợp bằng cách nội suy giữa một điểm thiểu số và một số láng giềng thiểu số. ROS chỉ lặp lại các bản ghi đã có.

| Tiêu chí | Random oversampling | SMOTE |
|---|---|---|
| Cơ chế | Lấy lại mẫu có hoàn lại | Nội suy tạo điểm tổng hợp |
| Giá trị feature | Bản sao nguyên gốc | Có thể là giá trị mới |
| Cần khoảng cách/láng giềng | Không | Có |
| Dữ liệu categorical | Có thể lặp bản ghi nguyên vẹn | Cần biến thể xử lý categorical phù hợp |
| Rủi ro | Ghi nhớ bản sao/noisy points | Tạo điểm không thực tế hoặc chồng lấn lớp |

SMOTE không phải lúc nào cũng tốt hơn ROS. Với dữ liệu categorical, hỗn hợp kiểu dữ liệu hoặc feature có ràng buộc nghiệp vụ, nội suy có thể tạo bản ghi không hợp lệ. Với ROS, bản ghi gốc được giữ nguyên nhưng vẫn có rủi ro lặp nhiễu.

## 11. Chọn metric cho lớp thiểu số

Không đánh giá ROS bằng accuracy đơn lẻ.

- **Recall:** trong số mẫu thiểu số thật, mô hình tìm được bao nhiêu.
- **Precision:** trong số mẫu mô hình dự đoán là thiểu số, bao nhiêu mẫu đúng.
- **F1:** trung bình điều hòa precision và recall.
- **Macro-F1:** tính F1 từng lớp rồi lấy trung bình đều.
- **Balanced accuracy:** trung bình recall theo lớp.
- **PR-AUC / Average Precision:** hữu ích khi quan tâm lớp dương hiếm và trade-off precision-recall.
- **Confusion matrix:** cho thấy số false positive và false negative.

ROC-AUC vẫn có thể cung cấp thông tin về khả năng xếp hạng, nhưng khi prevalence rất thấp, PR curve thường giúp nhìn rõ hơn chi phí false positive và chất lượng dự đoán lớp dương.

Chọn metric chính theo chi phí nghiệp vụ. Ví dụ sàng lọc có thể ưu tiên recall với giới hạn false positive; hệ thống điều tra thủ công có thể ưu tiên precision để giảm số cảnh báo cần xử lý.

## 12. Tác động lên xác suất và calibration

ROS thay đổi tỷ lệ lớp trong tập huấn luyện. Một mô hình xác suất fit trên phân phối đã resample có thể không còn phản ánh trực tiếp xác suất xảy ra lớp thiểu số trong môi trường triển khai có prevalence thấp hơn.

Ví dụ, nếu tỷ lệ lớp dương trong train sau ROS là 50% nhưng trong triển khai chỉ là 1%, xác suất dự đoán 0,7 không nên mặc định được hiểu là xác suất thực tế 70%.

Nên:

- Đánh giá calibration trên validation có phân phối tự nhiên.
- Nếu cần, dùng calibration method trên dữ liệu validation riêng, không resample.
- Chọn threshold theo chi phí false positive/false negative và năng lực vận hành.
- Theo dõi prevalence sau triển khai vì base rate có thể thay đổi.

Không dùng validation đã oversample để fit calibration nếu mục tiêu là xác suất trên phân phối tự nhiên.

## 13. Multi-class imbalance

Với nhiều hơn hai lớp, có thể một lớp chiếm đa số, một số lớp trung gian và một lớp cực hiếm.

Không nhất thiết tăng mọi lớp lên bằng lớp lớn nhất. Có thể dùng dictionary để đặt số lượng mục tiêu riêng:

\[
N_{target}=\{c_1:n_1,\;c_2:n_2,\ldots\}.
\]

Thiết kế cần xem từng lớp có đủ mẫu đại diện không, nhãn có phân cấp hoặc chồng lấn không, lớp hiếm bị nhầm với lớp nào, macro-F1/per-class recall có phù hợp và có cần chiến lược one-vs-rest hoặc mô hình phân cấp không.

Float sampling_strategy không phải cách đặt tỷ lệ chung cho multi-class; dùng dictionary hoặc chiến lược được thư viện hỗ trợ.

## 14. Group và time data: oversampling phải theo đúng đơn vị

Nếu dữ liệu có nhiều dòng cho cùng khách hàng, bệnh nhân, thiết bị hoặc phiên, không chia ngẫu nhiên các dòng sang train/test rồi mới oversample. Phải split theo group trước, sau đó chỉ oversample các dòng thuộc train fold.

Với dữ liệu thời gian, cần giữ thứ tự thời gian khi tạo train/validation/test. ROS trên các cửa sổ train có thể lặp các quan sát lịch sử, nhưng không tạo ra ví dụ của tương lai và không khắc phục drift. Với chuỗi hoặc event sequence, việc lặp một dòng độc lập có thể phá vỡ ngữ cảnh chuỗi; cần thiết kế sampler theo sequence hoặc dùng loss weighting.

## 15. Ví dụ Python: oversample phần train sau khi split

Ví dụ nhị phân với nhãn dương được mã hóa là 1. Tập validation được giữ nguyên phân phối.

~~~python
from collections import Counter

from imblearn.over_sampling import RandomOverSampler
from sklearn.model_selection import train_test_split

X_train, X_valid, y_train, y_valid = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

print("Train before:", Counter(y_train))
print("Validation:", Counter(y_valid))

sampler = RandomOverSampler(
    sampling_strategy=0.5,
    random_state=42,
)
X_train_resampled, y_train_resampled = sampler.fit_resample(
    X_train,
    y_train,
)

print("Train after:", Counter(y_train_resampled))
print("Validation remains unchanged:", Counter(y_valid))
~~~

Với sampling_strategy=0.5, số mẫu lớp thiểu số sau resampling bằng một nửa số mẫu lớp đa số trong tập train. Float chỉ áp dụng cho binary classification; với multi-class, dùng dictionary hoặc chiến lược tương ứng.

## 16. Ví dụ Python: RandomOverSampler bên trong cross-validation

Ví dụ dưới đây dùng numeric features và Logistic Regression. Scaler được fit trên train fold, sampler chỉ resample dữ liệu train fold, validation fold được đánh giá trên phân phối gốc.

~~~python
from imblearn.over_sampling import RandomOverSampler
from imblearn.pipeline import Pipeline

from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import RepeatedStratifiedKFold, cross_validate
from sklearn.preprocessing import StandardScaler

pipeline = Pipeline([
    ("scale", StandardScaler()),
    ("oversample", RandomOverSampler(
        sampling_strategy=0.5,
        random_state=42,
    )),
    ("model", LogisticRegression(
        max_iter=2000,
        random_state=42,
    )),
])

cv = RepeatedStratifiedKFold(
    n_splits=5,
    n_repeats=3,
    random_state=42,
)

scores = cross_validate(
    pipeline,
    X_train,
    y_train,
    cv=cv,
    scoring={
        "macro_f1": "f1_macro",
        "balanced_accuracy": "balanced_accuracy",
        "precision": "precision",
        "recall": "recall",
    },
    n_jobs=-1,
)

for metric, values in scores.items():
    if metric.startswith("test_"):
        print(metric, values.mean(), values.std())
~~~

Ví dụ dùng mặc định positive label là 1 cho precision/recall. Nếu nhãn dương có mã khác, cần định nghĩa scorer với pos_label phù hợp. Nếu dữ liệu có group hoặc time dependency, thay RepeatedStratifiedKFold bằng splitter phù hợp.

## 17. Ví dụ Python: so sánh baseline, class weight và random oversampling

So sánh trên cùng các fold giúp biết ROS có thực sự cải thiện metric hay không. Ví dụ này dùng classification nhị phân với positive label là 1.

~~~python
from imblearn.over_sampling import RandomOverSampler
from imblearn.pipeline import Pipeline

from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.preprocessing import StandardScaler

models = {
    "baseline": Pipeline([
        ("scale", StandardScaler()),
        ("model", LogisticRegression(max_iter=2000, random_state=42)),
    ]),
    "class_weight": Pipeline([
        ("scale", StandardScaler()),
        ("model", LogisticRegression(
            max_iter=2000,
            class_weight="balanced",
            random_state=42,
        )),
    ]),
    "random_oversampling": Pipeline([
        ("scale", StandardScaler()),
        ("oversample", RandomOverSampler(
            sampling_strategy=0.5,
            random_state=42,
        )),
        ("model", LogisticRegression(max_iter=2000, random_state=42)),
    ]),
}

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
for name, estimator in models.items():
    result = cross_validate(
        estimator,
        X_train,
        y_train,
        cv=cv,
        scoring={
            "macro_f1": "f1_macro",
            "balanced_accuracy": "balanced_accuracy",
            "precision": "precision",
            "recall": "recall",
        },
        n_jobs=-1,
    )
    print(
        name,
        "macro-F1=", result["test_macro_f1"].mean(),
        "balanced-accuracy=", result["test_balanced_accuracy"].mean(),
        "precision=", result["test_precision"].mean(),
        "recall=", result["test_recall"].mean(),
    )
~~~

Không chọn ROS chỉ vì recall cao hơn. Kiểm tra precision, số cảnh báo, chi phí false positive và độ ổn định giữa các fold. Class weighting và ROS là các cấu hình so sánh; không cần kết hợp chúng ngay từ đầu.

## 18. Đánh giá cuối trên test không resample

Sau khi chọn pipeline và hyperparameter bằng train/CV/validation, fit lại pipeline trên train đã được phép sử dụng, sau đó đánh giá trên test gốc. Sampler trong imbalanced-learn Pipeline chỉ chạy trong fit; khi predict, test không bị resample.

~~~python
from sklearn.metrics import classification_report, confusion_matrix

final_model = models["random_oversampling"]
final_model.fit(X_train, y_train)
y_pred = final_model.predict(X_test)

print(confusion_matrix(y_test, y_pred))
print(classification_report(y_test, y_pred, digits=3))
~~~

Nếu đã dùng validation để chọn threshold, áp dụng threshold đã khóa lên score của test đúng một lần. Không điều chỉnh threshold sau khi nhìn test result.

## 19. Chẩn đoán overfitting sau oversampling

Để kiểm tra ROS có làm overfit:

- So sánh train và validation metric trước/sau ROS.
- Theo dõi precision-recall trade-off, không chỉ recall.
- Xem kết quả qua nhiều seed/split.
- Kiểm tra các false positive và false negative điển hình.
- Xem feature distribution và số bản ghi gốc duy nhất của lớp thiểu số.
- Phân tích performance theo segment và theo thời gian.
- So sánh với class_weight và threshold tuning.

Nếu train recall gần 1 nhưng validation precision/recall không cải thiện, có thể mô hình đã ghi nhớ bản sao hoặc học nhiễu. Hãy giảm mức oversampling, tăng regularization, giới hạn độ phức tạp hoặc cải thiện dữ liệu gốc.

## 20. Những trường hợp nên cân nhắc phương pháp khác

ROS là baseline hữu ích nhưng không phải lúc nào cũng phù hợp:

- Rất ít mẫu thiểu số: ưu tiên thu thập thêm dữ liệu, review nhãn hoặc dùng phương pháp có regularization phù hợp; nhân bản không tạo thông tin mới.
- Nhiễu nhãn nhiều: làm sạch nhãn và kiểm tra ngoại lệ trước khi nhân bản.
- Dữ liệu có cấu trúc nhóm/thời gian: dùng split và sampler tôn trọng cấu trúc.
- Feature categorical/mixed: ROS có thể lặp bản ghi nguyên vẹn; SMOTE thông thường có thể tạo giá trị categorical vô nghĩa.
- Chi phí false positive cao: chọn threshold và metric theo năng lực xử lý, không cân bằng lớp máy móc.
- Cần xác suất đáng tin: kiểm tra calibration trên phân phối tự nhiên.

Các lựa chọn khác gồm class weighting, threshold tuning, focal loss trong một số mô hình, SMOTE/SMOTENC, undersampling lớp đa số, anomaly detection hoặc mô hình hai giai đoạn. Cần chọn theo dữ liệu và chi phí lỗi.

## 21. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Oversample trước khi split | Bản sao rơi vào cả train và test | Split dữ liệu gốc trước |
| Oversample validation/test | Metric không phản ánh prevalence triển khai | Giữ validation/test nguyên bản |
| Mặc định cân bằng 1:1 | Có thể tăng false positive và overfit | Tune sampling ratio trên validation |
| Chỉ xem accuracy | Bỏ sót lớp thiểu số | Báo precision, recall, macro-F1, PR-AUC |
| Xem bản sao như dữ liệu độc lập mới | Đánh giá quá cao lượng thông tin | Ghi nhận số mẫu gốc và bản sao |
| Lặp nhiễu nhãn/ngoại lệ | Mô hình học tín hiệu sai | Kiểm tra nhãn và lỗi trước ROS |
| Dùng sklearn Pipeline cho sampler | Sampler không được áp dụng đúng | Dùng imblearn Pipeline |
| Kết hợp ROS và class_weight mạnh ngay | Bù mất cân bằng quá mức | So sánh riêng trước |
| Dùng validation đã resample để calibration | Xác suất lệch prevalence | Calibration trên validation gốc |
| Random split theo dòng có group/time | Leakage giữa các tập | Group/time split trước ROS |
| Chọn theo một seed | Bỏ qua độ nhạy do lấy mẫu ngẫu nhiên | Lặp seed và báo độ biến thiên |

## 22. Quy trình thực hành

1. Xác định lớp thiểu số, prevalence và chi phí false positive/false negative.
2. Tạo baseline không resampling.
3. Chia dữ liệu gốc thành train, validation và test theo đúng cấu trúc.
4. Chọn metric chính và guardrail.
5. Đặt RandomOverSampler trong imbalanced-learn Pipeline.
6. Chọn sampling_strategy ban đầu có căn cứ.
7. Đánh giá bằng cross-validation chỉ trên train.
8. So sánh với class_weight và threshold tuning.
9. Kiểm tra overfitting, calibration và metric theo segment.
10. Chọn cấu hình trên validation gốc, không resample.
11. Khóa mô hình/threshold rồi đánh giá test gốc một lần.
12. Theo dõi prevalence, precision, recall và false positive sau triển khai.

## 23. Bài tập thực hành

### Bài tập 1 — Tính tỷ lệ oversampling

Tập train có 8.000 mẫu lớp 0 và 400 mẫu lớp 1. Bạn đặt sampling_strategy=0.5.

1. Sau ROS, lớp 1 có bao nhiêu mẫu?
2. Cần thêm bao nhiêu bản sao?
3. Tỷ lệ lớp 1 trong tập sau ROS là bao nhiêu phần trăm?

### Bài tập 2 — Rủi ro nhân bản nhiễu

Trong 50 mẫu lớp thiểu số, nhóm phát hiện 5 mẫu có nhãn chưa chắc chắn. Một số mẫu này được ROS chọn lặp nhiều lần.

1. Vì sao mô hình có thể bị ảnh hưởng mạnh?
2. Nên làm gì với nhãn không chắc chắn?
3. Vì sao tăng số dòng sau ROS không giải quyết thiếu đa dạng?

### Bài tập 3 — Data leakage

Một nhóm chạy RandomOverSampler trên toàn bộ dataset, sau đó dùng train_test_split để tạo train/test.

1. Vì sao đây là leakage?
2. Hậu quả với metric test là gì?
3. Sửa thứ tự pipeline như thế nào?

### Bài tập 4 — Chọn metric

Một hệ thống phát hiện lỗi có prevalence 0,2%. Bộ phận vận hành chỉ có thể điều tra 30 cảnh báo mỗi ngày.

1. Vì sao accuracy không đủ?
2. Nên xem metric nào để cân bằng phát hiện lỗi và số cảnh báo?
3. Threshold nên được chọn trên tập nào?

### Bài tập 5 — ROS hay class weight?

Logistic Regression với class_weight="balanced" đạt recall 0,78 và precision 0,35. ROS với tỷ lệ 0,5 đạt recall 0,82 và precision 0,24.

1. Cấu hình nào có recall cao hơn?
2. Cấu hình nào tạo nhiều false positive hơn tương đối?
3. Cần biết thêm chi phí gì trước khi chọn?

### Bài tập 6 — Calibration

Sau ROS, mô hình trả xác suất 0,8 cho một giao dịch. Prevalence lớp gian lận trong dữ liệu triển khai chỉ là 1%.

1. Vì sao không thể diễn giải 0,8 là xác suất thực tế 80% một cách mặc định?
2. Nên đánh giá calibration trên dữ liệu nào?
3. Vì sao không nên oversample validation dùng cho calibration?

## 24. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

Với sampling_strategy=0,5, lớp 1 sau ROS có \(0,5\times8.000=4.000\) mẫu. Cần thêm \(4.000-400=3.600\) bản sao. Tổng sau ROS là 12.000 mẫu, nên lớp 1 chiếm \(4.000/12.000=33,33\%\). Tỷ lệ sampling_strategy 0,5 là tỷ số minority/majority, không phải tỷ lệ minority trên tổng.

### Đáp án Bài tập 2

Mẫu nhãn không chắc chắn nếu được lặp nhiều lần có thể có ảnh hưởng lớn lên loss và decision boundary. Cần review nhãn, đánh dấu bất định, sửa hoặc loại theo quy tắc có thể kiểm toán trước resampling. ROS chỉ tăng tần suất mẫu hiện có, không tạo thêm đa dạng hoặc thông tin độc lập.

### Đáp án Bài tập 3

Bản sao của cùng một quan sát có thể bị chia sang cả train và test. Mô hình đã thấy bản ghi trong lúc fit, nên test score không còn độc lập và có thể lạc quan. Hãy chia dữ liệu gốc trước; trong mỗi train fold mới fit sampler và estimator. Validation/test luôn giữ phân phối tự nhiên.

### Đáp án Bài tập 4

Accuracy có thể rất cao nếu mô hình dự đoán tất cả là bình thường. Cần xem precision, recall, PR-AUC, confusion matrix và số false positive theo ngày; có thể chọn threshold sao cho số cảnh báo nằm trong năng lực 30 trường hợp/ngày trong khi giữ recall chấp nhận được. Chọn threshold trên validation gốc, sau đó khóa trước test.

### Đáp án Bài tập 5

ROS có recall cao hơn (0,82 so với 0,78), nhưng precision thấp hơn (0,24 so với 0,35), nên có xu hướng tạo tỷ lệ false positive cao hơn. Cần biết chi phí bỏ sót lỗi, chi phí điều tra cảnh báo, số cảnh báo tối đa và mức độ nghiêm trọng của lỗi. Không thể chọn chỉ từ recall.

### Đáp án Bài tập 6

ROS thay đổi tỷ lệ lớp trong dữ liệu fit và có thể làm xác suất dự đoán phản ánh prior của dữ liệu đã resample. Cần đánh giá calibration trên validation giữ prevalence tự nhiên và tách riêng khỏi dữ liệu dùng tuning nếu cần. Oversample validation làm thay đổi base rate, khiến calibration không đại diện môi trường triển khai.

## 25. Checklist trước khi dùng random oversampling

- [ ] Đã xác định prevalence và lớp thiểu số.
- [ ] Đã có baseline không resampling.
- [ ] Đã xác định metric chính và chi phí FP/FN.
- [ ] Đã chia train/validation/test trên dữ liệu gốc.
- [ ] Đã chọn group/time split khi dữ liệu có phụ thuộc.
- [ ] Chỉ oversample train hoặc train fold.
- [ ] Đã dùng imblearn Pipeline trong cross-validation.
- [ ] Đã chọn sampling_strategy có căn cứ và kiểm tra phân phối sau ROS.
- [ ] Đã so sánh với class weighting và threshold tuning.
- [ ] Đã kiểm tra nhãn nhiễu và ngoại lệ thiểu số.
- [ ] Đã kiểm tra train-validation gap và độ ổn định qua seed.
- [ ] Đã xem precision, recall, macro-F1, PR-AUC và confusion matrix phù hợp.
- [ ] Đã đánh giá calibration trên phân phối tự nhiên nếu dùng xác suất.
- [ ] Đã chọn threshold trên validation và khóa trước test.
- [ ] Test giữ nguyên phân phối và chỉ được dùng đánh giá cuối.
- [ ] Đã ghi random seed, sampling strategy, splitter, metric và version.

**Random oversampling giúp mô hình nhìn thấy lớp thiểu số thường xuyên hơn trong lúc học, nhưng không làm tăng số quan sát độc lập hay độ đa dạng thật của lớp đó.** Hãy split trước, resample chỉ trong train fold, chọn tỷ lệ bằng validation nguyên bản và theo dõi precision, recall, overfitting cùng calibration. Nếu bản sao không cải thiện hiệu năng trên dữ liệu chưa resample, cần xem lại chất lượng dữ liệu, feature, class weighting hoặc cách xác định ngưỡng quyết định.
