# Thiết lập cùng dữ liệu, split, đặc trưng và metric cho các mô hình

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Khi so sánh nhiều mô hình, câu hỏi không chỉ là mô hình nào có điểm số cao nhất. Ta cần xác định liệu khác biệt quan sát được có thực sự đến từ mô hình hay do dữ liệu, cách chia tập, feature, preprocessing, metric hoặc ngân sách tìm siêu tham số không giống nhau.

Một phép so sánh đáng tin cậy phải đặt các mô hình vào cùng một giao thức đánh giá. Các mô hình cần được huấn luyện trên cùng tập train, chọn cấu hình trên cùng validation hoặc cùng cross-validation folds, sử dụng cùng định nghĩa feature và target, rồi đánh giá trên cùng tập test độc lập. Nếu một mô hình được hưởng thêm dữ liệu, thêm thông tin tương lai hoặc nhiều lượt tuning hơn, kết quả cao hơn chưa chứng minh nó tốt hơn.

Bài học này xây dựng giao thức so sánh có kiểm soát: xác định đơn vị mẫu và target, khóa dataset và split, chuẩn hóa feature pipeline, chọn metric phù hợp, phân bổ ngân sách tuning, so sánh dự đoán theo từng mẫu và lượng hóa độ bất định. Ta thực hành bằng scikit-learn, đồng thời phân biệt một benchmark công bằng với một bài toán tối ưu triển khai có ràng buộc khác nhau.

Sau bài học, bạn có thể:

1. Giải thích vì sao phải giữ dữ liệu, split, feature và metric nhất quán khi so sánh mô hình.
2. Xác định đơn vị quan sát, target, thời điểm dự đoán và population đánh giá.
3. Chọn chiến lược split phù hợp với dữ liệu độc lập, dữ liệu nhóm hoặc dữ liệu thời gian.
4. Ngăn leakage trong preprocessing, feature selection và hyperparameter tuning.
5. Thiết kế feature pipeline có cùng thông tin đầu vào cho các mô hình.
6. Chọn metric, averaging, positive label, threshold và sample weight nhất quán.
7. Phân bổ ngân sách tuning và tài nguyên tính toán hợp lý.
8. So sánh mô hình trên cùng mẫu, cùng folds và nhiều seed khi cần.
9. Báo cáo chênh lệch metric cùng khoảng bất định và phân tích lỗi.
10. Xây dựng một protocol có thể tái lập và kiểm toán.

## 1. Vì sao phải kiểm soát điều kiện so sánh?

### 1.1. Điểm số không chỉ phụ thuộc mô hình

Kết quả đánh giá là hàm của nhiều thành phần:

\[
Score = F(Data, Split, Features, Pipeline, Model, Tuning, Metric).
\]

Nếu thay đổi đồng thời nhiều thành phần, ta không thể biết nguyên nhân nào tạo ra khác biệt. Ví dụ:

- Mô hình A dùng train/test split dễ hơn mô hình B.
- Mô hình A nhận thêm feature chỉ có ở một nguồn dữ liệu.
- Mô hình B được chuẩn hóa feature đúng cách, còn A thì không.
- A được tuning 200 cấu hình nhưng B chỉ dùng mặc định.
- Hai mô hình được chấm bằng threshold hoặc positive label khác nhau.
- Một mô hình được đánh giá trên test đã dùng để chọn siêu tham số.

Một benchmark có kiểm soát cố định những điều kiện không phải đối tượng nghiên cứu, để phép so sánh tập trung vào yếu tố đang muốn đánh giá.

### 1.2. So sánh công bằng không có nghĩa mọi model phải có cùng cấu trúc

Logistic Regression, Decision Tree, SVM và Random Forest có yêu cầu xử lý khác nhau. Ví dụ, scaling thường quan trọng với SVM và Logistic Regression, trong khi cây quyết định ít nhạy với đơn vị feature.

Điều cần giữ giống nhau là thông tin được phép sử dụng, cách định nghĩa feature và quy tắc đánh giá. Mỗi model có thể có preprocessing riêng nếu đó là lựa chọn hợp lý cho thuật toán, nhưng mọi bước phải được fit chỉ trên train của fold tương ứng và được mô tả trong protocol.

### 1.3. Xác định câu hỏi so sánh trước khi chạy

Một thí nghiệm tốt bắt đầu bằng câu hỏi rõ:

- Thuật toán nào có chất lượng dự đoán tốt hơn trên cùng dữ liệu?
- Feature engineering có cải thiện hiệu năng không?
- Scaling có cần thiết với nhóm mô hình nào?
- Model nào đạt chất lượng tương đương với thời gian inference thấp hơn?
- Mô hình nào ổn định hơn qua các split hoặc seed?

Mỗi câu hỏi quyết định yếu tố nào được phép thay đổi. Nếu muốn so sánh thuật toán, giữ feature pipeline và giao thức đánh giá tương đương. Nếu muốn so sánh feature set, giữ model family và tuning protocol cố định.

### 1.4. Định nghĩa trước tiêu chí thành công

Trước khi xem test result, ghi:

- Metric chính.
- Metric phụ và constraint.
- Hướng tối ưu (maximize/minimize).
- Ngưỡng chấp nhận tối thiểu.
- Chênh lệch có ý nghĩa thực tế.
- Ngân sách tính toán và thời gian.
- Cách xử lý khi hai mô hình gần như tương đương.

Điều này giảm nguy cơ chọn metric hoặc ngưỡng sau khi đã biết mô hình nào thắng.

## 2. Xác định đơn vị mẫu và target

### 2.1. Đơn vị quan sát

Trước khi chia dữ liệu, xác định một hàng đại diện cho điều gì:

- Một giao dịch.
- Một khách hàng tại một thời điểm.
- Một phiên truy cập.
- Một thiết bị trong một khoảng thời gian.
- Một bệnh nhân hoặc một lần khám.
- Một sản phẩm trong một ngày.

Nếu một entity có nhiều hàng, các hàng đó thường không độc lập. Chia ngẫu nhiên từng hàng có thể đưa cùng entity vào train và test, khiến mô hình ghi nhớ đặc điểm riêng và tạo điểm số lạc quan.

### 2.2. Target và thời điểm dự đoán

Ghi rõ:

- Target được định nghĩa thế nào?
- Nhãn được quan sát vào thời điểm nào?
- Dự đoán được đưa ra trước sự kiện bao lâu?
- Có cửa sổ quan sát và cửa sổ outcome không?
- Nhãn đã trưởng thành ở thời điểm đánh giá chưa?

Ví dụ dự đoán churn trong 60 ngày cần xác định ngày index, khoảng feature history và 60 ngày outcome. Không được dùng thông tin phát sinh sau ngày index để tạo feature.

### 2.3. Population mục tiêu

Tập test cần đại diện cho quần thể mà mô hình sẽ gặp khi triển khai:

- Khách hàng mới hay khách hàng hiện tại?
- Giao dịch tương lai hay giao dịch cùng giai đoạn?
- Thiết bị đã biết hay thiết bị chưa từng xuất hiện?
- Một khu vực cụ thể hay toàn bộ thị trường?

Nếu mục tiêu là dự đoán tương lai, random split có thể không mô phỏng đúng deployment. Nếu mục tiêu là generalize sang entity mới, cần giữ entity ở một phía split.

### 2.4. Khóa định nghĩa trước khi so sánh

Các mô hình phải dự đoán cùng target, cùng horizon và cùng đơn vị mẫu. Nếu một model dự đoán theo giao dịch còn model khác dự đoán theo khách hàng, metric không thể so trực tiếp nếu chưa quy đổi về cùng đơn vị đánh giá.

## 3. Khóa dataset và cohort

### 3.1. Dataset version

Mỗi phép so sánh cần xác định:

- Dataset ID/version.
- Snapshot hoặc query revision.
- Thời điểm trích xuất.
- Điều kiện lọc cohort.
- Schema và đơn vị.
- Số hàng, số cột và phân bố target.
- Checksum hoặc fingerprint.

Không dùng đường dẫn latest hoặc tên file cố định làm bằng chứng dataset giống nhau. Nội dung có thể thay đổi dù tên file không đổi.

### 3.2. Cohort phải được định nghĩa một lần

Nếu loại bỏ mẫu thiếu target, mẫu lỗi hoặc mẫu ngoài phạm vi, áp dụng cùng quy tắc cho tất cả mô hình. Lưu:

- Số mẫu trước lọc.
- Số mẫu sau từng bước lọc.
- Lý do loại.
- Quy tắc xử lý duplicate.
- Điều kiện inclusion/exclusion.

Không được để mỗi model tự loại những mẫu khó theo cách riêng rồi so metric trên các cohort khác nhau.

### 3.3. Dữ liệu thiếu và ngoại lệ

Quy tắc xử lý missing/outlier cần được ghi trong pipeline. Nếu mô hình cần cách xử lý khác nhau, sự khác biệt phải được xem là một phần của pipeline model và được fit trong từng fold.

Ví dụ:

- Numeric imputation bằng median.
- Categorical imputation bằng most frequent hoặc category riêng.
- Giữ missing indicator nếu có lý do.
- Clip outlier theo ngưỡng học từ train.

Không tính median hoặc ngưỡng clipping trên toàn bộ dữ liệu trước khi split.

### 3.4. Cùng dữ liệu không có nghĩa cùng mọi feature

Khi so sánh thuật toán, cùng tập hàng và cùng tập thông tin đầu vào là nguyên tắc cơ bản. Khi so sánh feature set, việc thay đổi feature là biến độc lập được nghiên cứu; cần giữ các yếu tố còn lại giống nhau và ghi rõ đây là một thí nghiệm feature ablation/feature addition.

Không gộp kết luận model A tốt hơn nếu A đồng thời dùng một feature set khác model B. Khi đó chỉ có thể kết luận pipeline A tổng thể tốt hơn trong giao thức đã thử.

## 4. Chia train, validation và test nhất quán

### 4.1. Vai trò từng tập

- **Train:** fit preprocessing và model parameters.
- **Validation:** chọn model, siêu tham số, threshold và các quyết định phát triển.
- **Test:** đánh giá cuối cùng sau khi đã khóa toàn bộ quyết định.

Nếu dùng cross-validation trong development, mỗi fold đóng vai trò validation cho lượt fit tương ứng. Test lockbox vẫn được giữ riêng.

### 4.2. Random split và stratified split

Random split phù hợp khi mẫu độc lập và việc lấy mẫu ngẫu nhiên phản ánh mục tiêu đánh giá. Với classification mất cân bằng, stratification giúp giữ tỷ lệ lớp tương tự giữa các tập.

Stratification không khắc phục phụ thuộc theo entity hoặc thời gian. Không dùng stratified random split nếu nó làm rò rỉ cùng người dùng hoặc thông tin tương lai.

### 4.3. Group split

Khi nhiều hàng thuộc cùng entity, dùng GroupShuffleSplit hoặc GroupKFold để giữ các nhóm tách biệt:

- Tất cả giao dịch của một khách hàng chỉ nằm trong một split.
- Các phiên của một thiết bị không bị chia giữa train và test nếu mục tiêu là thiết bị mới.
- Các bản ghi của một bệnh nhân không xuất hiện ở hai phía nếu mục tiêu là bệnh nhân mới.

Ghi rõ group key và cách xử lý nhóm có kích thước lớn hoặc phân bố target lệch.

### 4.4. Time-based split

Với dự báo tương lai, chia theo thời gian:

1. Train trên giai đoạn cũ.
2. Validation trên giai đoạn sau train.
3. Test trên giai đoạn mới nhất đã đủ nhãn.

Có thể cần gap/embargo giữa các tập để tránh overlap của feature window hoặc label horizon. Ghi cutoff timestamp, timezone và quy tắc xử lý sự kiện đến trễ.

### 4.5. Tạo split một lần và dùng chung

Với benchmark nhiều model, tạo split indices hoặc sample IDs một lần rồi dùng chung. Không gọi splitter độc lập trong từng nhánh model nếu có khả năng tạo ra tập khác nhau.

Ví dụ:

```python
import numpy as np
from sklearn.model_selection import train_test_split

all_indices = np.arange(len(y))
train_idx, test_idx = train_test_split(
    all_indices,
    test_size=0.2,
    stratify=y,
    random_state=2025,
)

np.savez(
    "artifacts/shared_split.npz",
    train_idx=train_idx,
    test_idx=test_idx,
)
```

Nếu thứ tự hàng thay đổi, index số nguyên có thể trỏ sang mẫu khác. Nên lưu cả stable sample IDs hoặc fingerprint thứ tự dữ liệu để xác minh.

### 4.6. Cùng folds cho cross-validation

Khi so sánh bằng cross-validation, truyền cùng splitter hoặc cùng danh sách folds cho mọi model. Điều này tạo so sánh paired: mỗi model được đánh giá trên cùng phần validation ở từng fold.

Không chọn số fold hoặc cách split riêng cho từng model dựa trên kết quả tốt hơn. Nếu có lý do kỹ thuật để dùng chiến lược khác, phải công bố rõ và tránh kết luận trực tiếp về chênh lệch thuật toán.

## 5. Feature engineering và preprocessing nhất quán

### 5.1. Cùng thông tin, không nhất thiết cùng biến đổi

Đối với benchmark thuật toán, các model nên nhận cùng thông tin hợp lệ từ cùng cohort. Tuy nhiên, biến đổi có thể khác theo đặc tính thuật toán:

- Logistic Regression và SVM thường cần scaling.
- Decision Tree và Random Forest thường không cần scaling số học.
- Model tuyến tính có thể cần one-hot encoding cho category.
- Một số estimator xử lý missing trực tiếp, số khác cần imputation.

Các khác biệt này phải được ghi như thành phần của pipeline. Nếu mục tiêu là so sánh cả pipeline thực tế, đó là câu hỏi hợp lệ nhưng cần gọi đúng tên: so sánh pipeline, không cô lập riêng thuật toán.

### 5.2. Fit preprocessing chỉ trên train

Mọi bước học tham số từ dữ liệu phải fit trong training partition của từng fold:

- Imputation.
- Scaling.
- Encoding có học từ dữ liệu.
- Feature selection.
- PCA.
- Target encoding.
- Resampling.

Dùng Pipeline và ColumnTransformer để bảo đảm transformer được fit đúng trong cross-validation. Không fit scaler trên toàn bộ dataset rồi CV.

### 5.3. Feature selection

Nếu chọn feature dựa trên target, việc chọn phải nằm trong pipeline hoặc được thực hiện riêng bên trong từng fold. Chọn feature một lần trên toàn bộ dữ liệu rồi CV sẽ làm validation information ảnh hưởng vào train.

### 5.4. Feature availability và leakage

Các model phải chỉ nhận feature có sẵn tại thời điểm dự đoán. Kiểm tra:

- Event time và availability time.
- Cửa sổ rolling.
- Join với bảng cập nhật tương lai.
- Target leakage trực tiếp hoặc gián tiếp.
- Train-serving skew.

Một benchmark dùng feature tương lai cho tất cả mô hình vẫn là benchmark sai, dù điều kiện đó giống nhau.

### 5.5. Feature version và schema

Ghi:

- Feature name/version.
- Công thức và đơn vị.
- Nguồn dữ liệu.
- Missing policy.
- Category mapping.
- Thời điểm feature sẵn có.
- Thứ tự cột hoặc feature schema.

Nếu feature pipeline thay đổi, tạo version mới và chạy lại toàn bộ model trong benchmark.

## 6. Chọn metric chung và quy ước tính

### 6.1. Chọn metric từ mục tiêu nghiệp vụ

Không có metric tốt nhất cho mọi bài toán. Metric chính phải phản ánh loại lỗi và mục tiêu:

| Bài toán | Metric thường dùng | Câu hỏi cần trả lời |
|---|---|---|
| Classification cân bằng | Accuracy, F1, ROC-AUC | Tỷ lệ đúng và trade-off precision/recall |
| Classification mất cân bằng | PR-AUC, recall, precision, balanced accuracy | Lớp hiếm có được phát hiện không? |
| Regression | MAE, RMSE, R² | Mức sai số và độ nhạy với lỗi lớn |
| Ranking | NDCG, MAP, MRR | Kết quả liên quan có đứng đầu không? |
| Forecasting | MAE, RMSE, MASE hoặc metric nghiệp vụ | Sai số theo horizon và baseline nào? |

Chọn một metric chính để xếp hạng và một nhóm metric phụ để tránh tối ưu một chiều.

### 6.2. Positive label và averaging

Với classification nhiều lớp hoặc mất cân bằng, ghi rõ:

- Positive label.
- Macro, micro hoặc weighted averaging.
- zero_division policy.
- Sample weights.
- Label order.

Macro F1 cho mỗi lớp trọng số như nhau; weighted F1 phụ thuộc support; micro F1 tổng hợp đóng góp theo từng mẫu/nhãn. Các cách averaging có thể xếp hạng model khác nhau.

### 6.3. Threshold

Nếu model xuất probability, threshold ảnh hưởng precision/recall/F1. Dùng cùng threshold chỉ hợp lý nếu threshold được cố định trước hoặc là một phần của chính sách vận hành.

Nếu mỗi model được tối ưu threshold, hãy chọn threshold trên cùng validation protocol, không dùng test. Khi đó cần công bố rằng benchmark so sánh các pipeline đã được tune threshold, không phải raw ranking score ở threshold mặc định.

### 6.4. Metric cho xác suất

Nếu xác suất được dùng để ra quyết định, cân nhắc:

- Log loss.
- Brier score.
- Calibration curve.
- Expected calibration error với lưu ý về binning.

ROC-AUC/PR-AUC đo khả năng xếp hạng, không đánh giá đầy đủ calibration.

### 6.5. Regression và scale target

Nếu target được biến đổi log hoặc chuẩn hóa, ghi rõ metric được tính trên thang transformed hay thang đơn vị gốc. So sánh model trên các thang target khác nhau sẽ không có ý nghĩa nếu không inverse-transform nhất quán.

### 6.6. Metric theo sample và theo nhóm

Ngoài metric tổng, báo metric theo:

- Thời gian hoặc cohort.
- Nhóm entity.
- Nguồn dữ liệu.
- Segment nghiệp vụ.
- Nhóm có missing hoặc feature freshness khác nhau.

Các model cần được đánh giá trên cùng slice definition và cùng sample IDs.

## 7. Giữ ngân sách tuning công bằng

### 7.1. Vì sao ngân sách tuning quan trọng?

Model có nhiều siêu tham số và search space lớn có thể được lợi khi thử nhiều cấu hình. Nếu model A được 500 trials còn model B chỉ dùng default, điểm tốt hơn có thể phản ánh nỗ lực tuning chứ không chỉ thuật toán.

Trước khi chạy, xác định:

- Số trial hoặc số cấu hình tối đa.
- Thời gian CPU/GPU.
- Search space.
- Tuning method.
- Cross-validation folds.
- Early stopping policy.
- Quy tắc xử lý trial lỗi.

### 7.2. Công bằng về số trial và công bằng về compute

Có ít nhất hai cách phân bổ:

- **Equal trial budget:** mỗi model có cùng số cấu hình thử.
- **Equal compute budget:** mỗi model có cùng thời gian hoặc tài nguyên tính toán.

Hai cách không tương đương. Một model có fit nhanh có thể thử nhiều cấu hình hơn trong cùng thời gian. Runbook cần chọn cách phù hợp với câu hỏi và báo rõ.

### 7.3. Dùng cùng protocol CV

Mọi model nên dùng cùng folds, metric scorer và quy tắc chọn best estimator. Nếu tuning bằng nested CV, giữ cấu trúc outer folds nhất quán giữa model.

### 7.4. Không tuning trên test

Test chỉ được dùng sau khi đã khóa:

- Model family.
- Feature pipeline.
- Search space và best parameters.
- Threshold.
- Calibration.
- Quy tắc hậu xử lý.

Nếu test được dùng để chọn model hoặc threshold, nó không còn là đánh giá độc lập.

### 7.5. Ghi lại mọi trial

Lưu model, parameters, fold scores, mean/std, thời gian, seed, trạng thái và lỗi. Không chỉ lưu cấu hình tốt nhất vì như vậy không thể kiểm tra mức độ tìm kiếm và độ ổn định của kết quả.

## 8. Ví dụ scikit-learn: cùng split, cùng metric

### 8.1. Tạo dữ liệu minh họa và split một lần

Ví dụ sau dùng dữ liệu tổng hợp để minh họa giao thức. Với dự án thật, thay phần tạo dữ liệu bằng dataset version đã khóa:

```python
import numpy as np
import pandas as pd

from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X_array, y = make_classification(
    n_samples=4000,
    n_features=20,
    n_informative=8,
    n_redundant=4,
    weights=[0.8, 0.2],
    class_sep=1.0,
    random_state=2025,
)

feature_names = [f"feature_{i:02d}" for i in range(X_array.shape[1])]
X = pd.DataFrame(X_array, columns=feature_names)

all_idx = np.arange(len(y))
train_idx, test_idx = train_test_split(
    all_idx,
    test_size=0.25,
    stratify=y,
    random_state=42,
)

X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
y_train, y_test = y[train_idx], y[test_idx]
```

Split được tạo đúng một lần. Mọi model bên dưới dùng cùng X_train, X_test, y_train và y_test.

### 8.2. Định nghĩa pipeline cho từng thuật toán

Logistic Regression và SVM được scale; Random Forest dùng feature gốc. Cả ba dùng cùng feature columns, target và split:

```python
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

models = {
    "logistic_regression": make_pipeline(
        StandardScaler(),
        LogisticRegression(
            max_iter=2000,
            class_weight=None,
            random_state=42,
        ),
    ),
    "random_forest": RandomForestClassifier(
        n_estimators=300,
        min_samples_leaf=2,
        random_state=42,
        n_jobs=1,
    ),
    "rbf_svm": make_pipeline(
        StandardScaler(),
        SVC(
            C=1.0,
            kernel="rbf",
            probability=True,
            random_state=42,
        ),
    ),
}
```

Các preprocessing nằm trong pipeline nên scaler chỉ được fit trên train. Khác biệt preprocessing ở đây là đặc tính thuật toán đã định trước; không có model nào nhận thêm thông tin từ test.

### 8.3. Dùng cùng metric và cùng tập test

```python
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    f1_score,
    roc_auc_score,
)

rows = []
predictions = {}

for name, model in models.items():
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)
    y_score = model.predict_proba(X_test)[:, 1]

    predictions[name] = {
        "y_pred": y_pred,
        "y_score": y_score,
    }

    rows.append({
        "model": name,
        "accuracy": accuracy_score(y_test, y_pred),
        "f1": f1_score(y_test, y_pred, pos_label=1),
        "roc_auc": roc_auc_score(y_test, y_score),
        "average_precision": average_precision_score(y_test, y_score),
    })

results = pd.DataFrame(rows).sort_values("average_precision", ascending=False)
print(results)
```

Trong scikit-learn, average_precision_score trả về Average Precision (AP), một cách tóm tắt đường Precision–Recall. AP không đồng nhất với mọi cách tính diện tích hình thang dưới PR curve; vì vậy báo cáo cần ghi chính xác scorer được dùng.

Đây là benchmark baseline với tham số đã định trước. Nó chưa phải kết luận cuối nếu một model cần tuning hoặc threshold tối ưu. Không nên chọn winner từ test rồi tiếp tục điều chỉnh model trên chính test đó.

Trong thực nghiệm thật, nếu bảng kết quả được dùng để lựa chọn model, hãy tính nó trên validation hoặc out-of-fold predictions; chỉ chạy trên test sau khi đã khóa candidate, tham số và threshold. Đoạn code trên minh họa báo cáo cuối cho các candidate đã được chốt trước.

### 8.4. Kiểm tra cùng mẫu test

```python
test_predictions = pd.DataFrame({
    "sample_id": test_idx,
    "y_true": y_test,
})

for name, output in predictions.items():
    test_predictions[f"{name}_pred"] = output["y_pred"]
    test_predictions[f"{name}_score"] = output["y_score"]

assert test_predictions["sample_id"].is_unique
assert len(test_predictions) == len(y_test)
```

Giữ sample ID giúp phân tích các trường hợp hai model bất đồng và so sánh paired. Với dữ liệu thực tế, dùng ID ổn định đã được giả danh hóa thay cho index dòng.

## 9. Cross-validation dùng chung folds

### 9.1. Vì sao dùng CV?

Một test split có thể may mắn hoặc khó bất thường. Cross-validation giúp đánh giá độ ổn định qua nhiều partition trong development. Khi so sánh model, cùng folds tạo phép so sánh paired tốt hơn.

### 9.2. Ví dụ StratifiedKFold

```python
from sklearn.model_selection import StratifiedKFold, cross_validate

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=2025,
)

scoring = {
    "f1": "f1",
    "roc_auc": "roc_auc",
    "average_precision": "average_precision",
}

cv_results = {}

for name, model in models.items():
    scores = cross_validate(
        model,
        X_train,
        y_train,
        cv=cv,
        scoring=scoring,
        return_train_score=False,
        n_jobs=-1,
    )
    cv_results[name] = scores
```

Vì cv là cùng một splitter với seed cố định và cùng X_train, các model nhận cùng validation folds. Nếu có grouping hoặc time dependency, thay bằng splitter phù hợp và truyền cùng fold assignment cho từng model.

### 9.3. Báo cáo mean và độ phân tán

```python
summary_rows = []

for name, scores in cv_results.items():
    values = scores["test_average_precision"]
    summary_rows.append({
        "model": name,
        "mean_average_precision": values.mean(),
        "std_average_precision": values.std(ddof=1),
        "min_pr_auc": values.min(),
        "max_pr_auc": values.max(),
    })

cv_summary = pd.DataFrame(summary_rows)
print(cv_summary)
```

Độ lệch chuẩn giữa folds mô tả độ biến động trên các partition đã chọn; nó không tự động là confidence interval cho hiệu năng trên mọi quần thể. Các folds cũng có tập train chồng lấn nên không hoàn toàn độc lập.

### 9.4. Không chọn best model chỉ theo một fold

Không xếp hạng model dựa trên fold tốt nhất. Dùng toàn bộ fold scores, metric chính đã định và xem cả mức biến động. Nếu chênh lệch nhỏ, cần xem uncertainty và ý nghĩa nghiệp vụ trước khi kết luận.

## 10. So sánh feature set như một thí nghiệm riêng

### 10.1. Feature ablation

Muốn biết một nhóm feature có ích không, tạo các cấu hình:

- Baseline feature set.
- Baseline cộng nhóm feature mới.
- Baseline bỏ nhóm feature nghi ngờ leakage hoặc không ổn định.

Giữ nguyên dataset rows, split, target, metric và protocol tuning. Chỉ thay feature set đang nghiên cứu.

### 10.2. Tránh chọn feature trên test

Nếu xem test score của nhiều feature set rồi chọn nhóm tốt nhất, test đã trở thành validation. Dùng validation/CV trong development để chọn feature set; test lockbox chỉ đánh giá lựa chọn cuối.

### 10.3. Ghi rõ nguồn và thời điểm feature

Feature mới phải có:

- Nguồn.
- Công thức.
- Đơn vị.
- Availability time.
- Missing policy.
- Lineage.
- Kiểm tra leakage.

Không gọi một feature set là công bằng chỉ vì tất cả model cùng nhận nó; nếu feature chứa thông tin tương lai thì toàn bộ benchmark đều không hợp lệ.

## 11. So sánh threshold và calibration

### 11.1. Hai câu hỏi khác nhau

So sánh ranking quality và so sánh quyết định sau threshold là hai bài toán:

- ROC-AUC/PR-AUC so sánh khả năng xếp hạng score.
- Precision/recall/F1 tại threshold đánh giá quyết định ở một operating point.
- Log loss/Brier score đánh giá chất lượng xác suất.

Không dùng F1 ở threshold mặc định để đại diện cho mọi khía cạnh của model.

### 11.2. Chọn threshold trên validation

Nếu mục tiêu là tối ưu F1 hoặc đáp ứng constraint precision/recall, chọn threshold bằng validation hoặc out-of-fold predictions. Sau khi chọn, khóa threshold và áp dụng một lần lên test.

Nếu mỗi model có threshold riêng được tối ưu theo cùng protocol, báo rõ kết quả là hiệu năng của model cộng policy threshold.

### 11.3. Calibration

Một model có ROC-AUC tốt chưa chắc probability calibrated. Nếu cần xác suất đáng tin, dùng calibration set hoặc cross-validation calibration trong development, không fit calibrator trên test.

So sánh calibration bằng cùng metric và cùng bins hoặc phương pháp đã định. Nêu rõ calibration có nằm trong pipeline được so sánh hay không.

## 12. So sánh theo từng mẫu và lượng hóa chênh lệch

### 12.1. Paired comparison

Khi hai model dự đoán cùng tập test, mỗi mẫu tạo thành một cặp kết quả. Ta có thể:

- Đếm mẫu cả hai đúng.
- Đếm mẫu chỉ A đúng.
- Đếm mẫu chỉ B đúng.
- Xem score chênh lệch.
- Phân tích slice mà hai model bất đồng.

Không so hai metric được tính trên hai test sets khác nhau rồi xem chênh lệch đó như hiệu ứng của model.

### 12.2. Bootstrap paired trên test predictions

Có thể bootstrap các sample IDs theo cặp để ước lượng độ bất định của chênh lệch metric. Mỗi lần lấy mẫu phải lấy cùng chỉ số cho cả hai model:

```python
import numpy as np
from sklearn.metrics import f1_score


def paired_bootstrap_f1_difference(
    y_true,
    pred_a,
    pred_b,
    n_bootstrap=2000,
    random_state=2025,
):
    rng = np.random.default_rng(random_state)
    n = len(y_true)
    differences = []

    for _ in range(n_bootstrap):
        idx = rng.integers(0, n, size=n)
        score_a = f1_score(
            y_true[idx], pred_a[idx], zero_division=0
        )
        score_b = f1_score(
            y_true[idx], pred_b[idx], zero_division=0
        )
        differences.append(score_a - score_b)

    return np.quantile(differences, [0.025, 0.5, 0.975])
```

Bootstrap trên từng hàng giả định các hàng độc lập. Nếu nhiều hàng thuộc cùng khách hàng, bệnh nhân hoặc thiết bị, cần cluster bootstrap theo entity. Với dữ liệu thời gian, cân nhắc block bootstrap hoặc thiết kế đánh giá theo cohort thời gian.

Khoảng bootstrap mô tả uncertainty theo thiết kế lấy mẫu đã chọn; không sửa được leakage, test contamination hoặc population không đại diện.
Chỉ dùng bootstrap trên test như phân tích bất định của cặp mô hình đã khóa; không dùng kết quả này để tiếp tục lựa chọn mô hình trên test.

### 12.3. Kiểm định thống kê

Với classification trên cùng mẫu, McNemar test có thể kiểm tra chênh lệch bất đồng đúng/sai của hai classifier trong một số thiết kế. Với nhiều folds hoặc nhiều datasets, có các phương pháp khác nhưng cần chú ý phụ thuộc giữa folds và số phép so sánh.

Không dùng p-value thay cho ý nghĩa thực tế. Báo effect size, khoảng bất định, support và mức cải thiện có ý nghĩa nghiệp vụ.

### 12.4. Nhiều model và multiple comparisons

Nếu so sánh rất nhiều model, feature set và threshold, xác suất tìm được một winner tình cờ tăng. Cần:

- Định nghĩa số so sánh trước.
- Giữ test lockbox.
- Dùng nested CV hoặc holdout selection riêng nếu cần.
- Xem xét multiple-comparison correction khi thực hiện nhiều kiểm định.
- Xác nhận winner trên dữ liệu độc lập hoặc cohort tương lai.

## 13. Công bằng về tài nguyên và thời gian

### 13.1. Ghi compute budget

Ngoài metric, đo:

- Fit time.
- Inference latency.
- Peak memory.
- Model size.
- CPU/GPU requirement.
- Throughput.
- Chi phí triển khai ước tính.

Một model tốt hơn 0,2 điểm PR-AUC nhưng chậm hơn 20 lần có thể không phù hợp nếu SLA nghiêm ngặt.

### 13.2. Tách chất lượng và chi phí

Không gộp mọi thứ thành một score tổng hợp nếu trọng số không có cơ sở. Có thể báo bảng Pareto giữa chất lượng và chi phí, sau đó chọn theo constraint triển khai.

### 13.3. Equal budget không phải lúc nào cũng equal effort

Cùng số trial có thể tạo cơ hội khác nhau cho search space lớn/nhỏ. Cùng thời gian có thể ưu ái model fit nhanh. Nên báo cả số trial và compute time để người đọc hiểu mức độ tuning.

### 13.4. Cùng phần cứng và concurrency

Đo thời gian trên cùng loại máy, giới hạn thread và tải nền tương đương. Không so thời gian model A trên GPU với model B trên CPU rồi kết luận model B chậm hơn mà không giải thích.

## 14. Thiết kế protocol so sánh có thể tái lập

### 14.1. Protocol cần khóa

Một protocol tối thiểu ghi:

| Thành phần | Giá trị cần khóa |
|---|---|
| Dataset | ID/version/checksum |
| Cohort | inclusion/exclusion và sample IDs |
| Target | định nghĩa, horizon, positive label |
| Split | strategy, seed, group/time keys và fold IDs |
| Features | schema, version, lineage và availability |
| Preprocessing | pipeline theo model, fit trong fold |
| Models | estimator và search space |
| Tuning | budget, scorer, CV và early stopping |
| Metric | định nghĩa, averaging, threshold và weights |
| Test | lockbox IDs và thời điểm chỉ dùng cuối |
| Compute | hardware, threads, time và memory |
| Reproducibility | code commit, lockfile, seeds và manifest |

### 14.2. Thứ tự chạy đề xuất

1. Chốt câu hỏi và metric chính.
2. Khóa cohort, target và dataset version.
3. Tạo split/fold IDs dùng chung.
4. Kiểm tra feature availability và leakage.
5. Định nghĩa pipeline cho từng model.
6. Chạy baseline đơn giản.
7. Tuning trong development với ngân sách đã định.
8. Chọn model/threshold trên validation.
9. Khóa protocol và cấu hình cuối.
10. Chạy test một lần theo kế hoạch.
11. Phân tích paired predictions và slice.
12. Báo metric, uncertainty, chi phí và giới hạn.

### 14.3. Ví dụ manifest so sánh

```yaml
experiment:
  id: model-benchmark-001
  question: compare-classifiers-on-shared-features

data:
  dataset_id: risk-snapshot-v4
  checksum: verified-dataset-digest
  target: outcome
  positive_label: 1

split:
  strategy: stratified
  random_state: 2025
  train_ids: artifacts/train_ids.parquet
  validation_ids: artifacts/validation_ids.parquet
  test_ids: artifacts/test_ids.parquet

features:
  schema_version: feature-set-v3
  availability_cutoff: prediction_timestamp

evaluation:
  primary_metric: average_precision
  secondary_metrics:
    - f1
    - recall
    - roc_auc
  threshold_policy: selected_on_validation

tuning:
  method: randomized_search
  max_trials_per_model: 40
  cv_folds: 5
  random_state: 2025
```

Manifest là ví dụ cấu trúc; giá trị phải được thay bằng ID, checksum và đường dẫn thực tế của experiment. Không dùng giá trị minh họa như bằng chứng dataset đã được khóa.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Mỗi model dùng split riêng | Chênh lệch do độ khó split | Dùng cùng sample IDs/folds |
| Random split cho dữ liệu nhóm/thời gian | Leakage và điểm lạc quan | Group/time split |
| Fit scaler trước CV | Validation leakage | Đặt preprocessing trong Pipeline |
| Feature set khác nhau nhưng kết luận thuật toán | Không biết yếu tố tạo khác biệt | Tách benchmark model và feature ablation |
| Chọn feature trên toàn bộ dữ liệu | Target leakage | Chọn bên trong fold |
| Dùng test để tune threshold | Test không còn độc lập | Chọn trên validation/OOF |
| Metric khác averaging/positive label | Điểm không so sánh được | Khóa scorer và label convention |
| Chỉ báo accuracy với lớp mất cân bằng | Che giấu lỗi lớp hiếm | Báo PR-AUC, recall, precision và confusion matrix |
| Model A tuning nhiều hơn B | Ngân sách tìm kiếm không công bằng | Định trước trial/compute budget |
| Chỉ báo best CV score | Che giấu độ biến động | Báo từng fold, mean và dispersion |
| So metric trên cohort khác nhau | Chênh lệch không do model | Dùng cùng cohort và sample IDs |
| Không lưu prediction theo mẫu | Không phân tích được bất đồng | Lưu paired predictions |
| Bỏ qua calibration | Xác suất có thể sai dù ranking tốt | Đánh giá log loss/Brier/calibration |
| So thời gian trên phần cứng khác nhau | Benchmark latency sai lệch | Chuẩn hóa hardware và concurrency |
| Chọn winner từ hàng trăm phép thử trên test | Multiple comparisons và test overfit | Development selection và test lockbox |

## 16. Bài tập tự luyện

**Bài 1 — Split.** Một khách hàng có 12 giao dịch. Khi mục tiêu là dự đoán khách hàng mới, vì sao random split theo từng giao dịch có thể tạo leakage? Nên dùng cách chia nào?

**Bài 2 — Feature pipeline.** Vì sao fit StandardScaler trên toàn bộ dữ liệu trước khi cross-validation là sai, dù scaler không dùng nhãn?

**Bài 3 — So sánh thuật toán.** Logistic Regression cần scaling, Random Forest thường không cần. Có phải bắt buộc đưa cả hai qua cùng một scaler để benchmark công bằng không?

**Bài 4 — Metric.** Dataset có 98% negative và 2% positive. Vì sao accuracy có thể gây hiểu nhầm? Nêu metric bổ sung.

**Bài 5 — Threshold.** Hai model có PR-AUC khác nhau nhưng F1 ở threshold 0,5 đảo thứ hạng. Cần báo cáo và kiểm tra điều gì?

**Bài 6 — Tuning budget.** Model A thử 200 cấu hình, model B thử 20 cấu hình. Có thể kết luận A tốt hơn về thuật toán không? Cần bổ sung gì?

**Bài 7 — Paired comparison.** Vì sao bootstrap so sánh hai model phải lấy cùng sample indices cho cả hai?

**Bài 8 — Feature ablation.** Muốn đo giá trị của nhóm feature mới, những yếu tố nào phải giữ cố định?

**Bài 9 — Test lockbox.** Sau khi xem test score, nhóm đổi threshold và chạy lại test. Test còn độc lập không? Cần làm gì?

**Bài 10 — Báo cáo.** Hãy lập danh sách các thành phần cần có trong protocol để người khác tái lập benchmark.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Giao dịch cùng khách hàng có thể xuất hiện ở cả train và test, làm model tận dụng đặc điểm entity đã thấy. Dùng GroupShuffleSplit hoặc GroupKFold theo customer ID.
2. Scaler học mean/std từ toàn bộ dữ liệu, nên validation distribution đã ảnh hưởng preprocessing. Đặt scaler trong Pipeline để mỗi fold chỉ fit trên fold train.
3. Không. Công bằng là cùng thông tin hợp lệ và cùng quy tắc đánh giá; preprocessing phù hợp thuật toán có thể khác nhưng phải được ghi rõ và fit trong train của từng fold.
4. Model đoán toàn negative đã đạt 98% accuracy nhưng không tìm được positive. Báo PR-AUC, recall, precision, F1, balanced accuracy và confusion matrix.
5. Báo cả ranking metric và metric tại operating threshold. Kiểm tra positive label, threshold policy, calibration và chọn threshold trên validation, không trên test.
6. Chưa thể cô lập lợi thế thuật toán. Cần cân bằng hoặc công bố trial/compute budget, search space, CV và mức tuning.
7. Cùng mẫu tạo cặp kết quả; paired resampling giữ tương quan giữa hai dự đoán và ước lượng trực tiếp chênh lệch trên cùng quan sát.
8. Dataset/cohort, split, target, metric, threshold protocol, tuning budget và evaluation procedure. Chỉ thay feature set được nghiên cứu.
9. Không. Test đã ảnh hưởng quyết định threshold. Cần chọn threshold trên validation/OOF và đánh giá trên một holdout độc lập mới hoặc cohort tương lai.
10. Dataset/version/checksum, cohort, target/horizon, split/fold IDs, feature schema/lineage, preprocessing, model/search space, tuning budget, metric conventions, threshold, hardware, seeds, commit và manifest.

</details>

## 17. Tổng kết

Một phép so sánh mô hình đáng tin cậy phải bắt đầu từ giao thức chung. Xác định cùng đơn vị mẫu, target, horizon, cohort và dataset version; tạo split hoặc folds dùng chung; giữ thông tin feature hợp lệ giống nhau; đặt preprocessing trong pipeline để tránh leakage; và dùng cùng metric, positive label, averaging cùng quy tắc threshold.

Ngân sách tuning, compute, phần cứng và thời gian cũng ảnh hưởng kết quả. Hãy định trước trial budget hoặc compute budget, lưu mọi trial và không dùng test để lựa chọn. Khi đánh giá, so sánh trên cùng sample IDs, xem metric tổng cùng slice, paired predictions và độ bất định. Nếu chênh lệch nhỏ, cần đánh giá ý nghĩa thực tế thay vì chỉ nhìn thứ hạng.

Khi mục tiêu nghiên cứu là feature set, threshold hoặc chi phí triển khai, hãy gọi đúng yếu tố đang được thay đổi và giữ các yếu tố còn lại cố định. Ghi manifest gồm dữ liệu, split, feature, pipeline, model, metric và môi trường để người khác có thể tái lập. Chỉ khi giao thức được kiểm soát, chênh lệch quan sát mới là bằng chứng có ý nghĩa về các mô hình đang so sánh.
