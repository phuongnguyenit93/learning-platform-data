# Tổng hợp nhiều seed hoặc fold để đánh giá tính ổn định

Một mô hình có thể đạt F1 = 0,91 trong một lần chạy nhưng chỉ đạt 0,84 khi thay seed hoặc cách chia dữ liệu. Nếu chỉ báo cáo kết quả tốt nhất, người đọc không biết mô hình có ổn định hay kết quả chỉ đến từ một split thuận lợi. So sánh thực nghiệm cần lặp lại có thiết kế, tổng hợp kết quả đúng đơn vị và mô tả cả hiệu năng trung tâm lẫn mức biến động.

Hai nguồn lặp phổ biến là **nhiều random seed** và **nhiều fold trong cross-validation**. Chạy nhiều seed trên cùng một split giúp quan sát ảnh hưởng của randomness trong thuật toán hoặc quy trình lấy mẫu. Cross-validation thay đổi phần dữ liệu dùng để huấn luyện và đánh giá. Hai cách này trả lời các câu hỏi khác nhau; không nên gộp mọi con số thành một tập mẫu độc lập mà không xem xét cấu trúc phụ thuộc.

Bài học thuộc chương **So sánh thực nghiệm** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Tổng hợp nhiều seed hoặc fold giúp đánh giá độ ổn định, so sánh mô hình công bằng và tránh kết luận dựa trên một lần chạy may mắn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao một kết quả đơn lẻ chưa đủ đánh giá tính ổn định của mô hình.
2. Phân biệt lặp theo random seed với lặp theo cross-validation fold.
3. Thiết kế thí nghiệm nhiều seed hoặc nhiều fold theo câu hỏi nghiên cứu.
4. Giữ cùng split và điều kiện so sánh khi đối chiếu nhiều mô hình.
5. Tính mean, median, standard deviation, IQR và range.
6. Phân biệt độ phân tán của kết quả với độ bất định của trung bình.
7. Tổng hợp metric đúng cách khi kích thước fold khác nhau.
8. So sánh mô hình theo cặp trên cùng split và tính chênh lệch.
9. Hiểu vì sao các fold trong K-fold không độc lập hoàn toàn.
10. Chọn confidence interval hoặc kiểm định phù hợp với thiết kế.
11. Tránh chọn seed tốt nhất, tuning trên test hoặc báo cáo thiếu số lần chạy.
12. Viết báo cáo kết quả có bảng, biểu đồ, effect size và giới hạn diễn giải.

## 2. Vì sao cần nhiều seed hoặc fold?

Một lần chạy chỉ quan sát một hiện thực cụ thể của quy trình. Kết quả có thể phụ thuộc vào:

- Cách chia train, validation và test.
- Thứ tự dữ liệu hoặc shuffle.
- Khởi tạo tham số.
- Bootstrap sampling, mini-batch hoặc augmentation.
- Thuật toán tối ưu và dừng sớm.
- Fold cụ thể được dùng để đánh giá.
- Tính không xác định của backend số học.

Nếu một mô hình chỉ tốt trên một split, khả năng tổng quát hóa có thể kém hơn điều metric đơn lẻ gợi ý. Lặp lại giúp quan sát độ nhạy với những nguồn biến động đã được đưa vào thiết kế.

Lặp lại không tự động loại bỏ bias. Nếu tất cả lần chạy dùng cùng dữ liệu bị lệch, cùng một lỗi leakage hoặc cùng cách chọn test, mean của nhiều lần chạy vẫn có thể sai.

## 3. Hai loại lặp trả lời hai câu hỏi khác nhau

| Thiết kế | Điều được thay đổi | Điều chủ yếu được quan sát |
|---|---|---|
| Nhiều seed, giữ split cố định | Seed của estimator, sampler hoặc quy trình ngẫu nhiên được chỉ định | Độ nhạy với randomness khi tập đánh giá giữ nguyên |
| K-fold cross-validation | Tập train/validation theo fold | Độ nhạy với cách phân hoạch dữ liệu |
| Repeated K-fold | Phân hoạch K-fold được lặp với nhiều seed | Biến động do phân hoạch qua nhiều lần lặp |
| Nhiều seed trên nhiều split | Cả seed và split theo thiết kế | Nhiều nguồn biến động, nhưng cần mô hình hóa cấu trúc lặp |

Không nên gọi nhiều lần huấn luyện trên cùng train/test split là cross-validation. Cũng không nên coi K fold là K lần chạy hoàn toàn độc lập vì các tập train chồng lấp.

## 4. Xác định câu hỏi và đơn vị phân tích

Trước khi chạy, hãy viết rõ câu hỏi:

- Mô hình có nhạy với seed khởi tạo không?
- Hiệu năng có ổn định khi thay split không?
- Mô hình A có tốt hơn mô hình B trên cùng các fold không?
- Chênh lệch có lớn hơn mức biến động trong từng lần chạy không?
- Mô hình có giữ được hiệu năng trên các nhóm hoặc giai đoạn khác nhau không?

Đơn vị phân tích có thể là:

- Một seed trên cùng split.
- Một fold của một lần cross-validation.
- Một repeat của repeated cross-validation.
- Một dataset hoặc một task trong benchmark nhiều dataset.

Đơn vị phân tích quyết định cách tính độ bất định. Không được dùng số lượng prediction rows làm số lần chạy nếu mục tiêu là suy luận về biến động giữa các lần huấn luyện.

## 5. Thiết kế nhiều seed với split cố định

Thiết kế này phù hợp khi muốn cô lập ảnh hưởng của randomness trong quá trình huấn luyện. Tạo một split cố định trước, sau đó chạy các seed đã định trước trên đúng train và validation đó.

Ví dụ:

| Run | Split ID | Model seed | F1 |
|---|---|---:|---:|
| 1 | split-2025-a | 11 | 0,842 |
| 2 | split-2025-a | 23 | 0,851 |
| 3 | split-2025-a | 37 | 0,847 |
| 4 | split-2025-a | 51 | 0,839 |
| 5 | split-2025-a | 89 | 0,850 |

Mean và độ lệch chuẩn mô tả biến động qua các seed trên split đã chọn. Chúng không đo biến động do chọn một partition validation khác. Nếu muốn khái quát sang các split khác, phải thay đổi split theo thiết kế riêng.

Không chọn seed sau khi xem kết quả. Danh sách seed và số lần chạy nên được xác định trước, hoặc quy tắc thêm seed phải được ghi rõ.

## 6. Thiết kế K-fold cross-validation

Trong K-fold, dữ liệu được chia thành K phần. Ở mỗi lượt, một fold làm validation và K - 1 fold còn lại làm train. Mỗi mẫu thường xuất hiện một lần trong validation nếu dùng K-fold tiêu chuẩn.

Quy trình:

1. Xác định tập dữ liệu phát triển và tách test cuối nếu cần.
2. Chọn splitter phù hợp với dữ liệu: KFold, StratifiedKFold, GroupKFold hoặc TimeSeriesSplit.
3. Tạo fold indices và lưu lại để tái lập.
4. Fit toàn bộ preprocessing và model chỉ trên phần train của fold.
5. Đánh giá trên fold validation tương ứng.
6. Lưu metric và metadata của từng fold.
7. Tổng hợp metric theo quy tắc đã xác định trước.

Cross-validation thường dùng để ước lượng hiệu năng và lựa chọn mô hình trong dữ liệu phát triển. Nếu cần một ước lượng cuối ít thiên lệch sau khi lựa chọn, dùng test độc lập hoặc nested cross-validation theo thiết kế phù hợp.

## 7. Chọn splitter đúng với cấu trúc dữ liệu

Splitter phải phản ánh cách mô hình sẽ gặp dữ liệu mới:

| Dữ liệu | Splitter gợi ý | Lý do |
|---|---|---|
| Phân loại i.i.d. | StratifiedKFold | Giữ tỷ lệ lớp gần tương tự giữa các fold |
| Có nhiều bản ghi trên một cá thể | GroupKFold hoặc StratifiedGroupKFold | Không để cùng group xuất hiện ở train và validation |
| Chuỗi thời gian | TimeSeriesSplit hoặc walk-forward | Tôn trọng thứ tự thời gian |
| Dữ liệu theo địa điểm | Group split theo địa điểm | Kiểm tra tổng quát hóa sang địa điểm mới |
| Dữ liệu theo bệnh nhân/thiết bị | Group split theo thực thể | Tránh rò rỉ thông tin giữa các bản ghi liên quan |

Không dùng StratifiedKFold một cách máy móc khi dữ liệu có phụ thuộc thời gian hoặc group. Tỷ lệ lớp đẹp không bù được leakage do chia sai đơn vị.

## 8. Lặp cross-validation: repeated K-fold

Repeated K-fold chạy K-fold nhiều lần với các cách phân hoạch khác nhau. Ví dụ 5-fold lặp 3 lần tạo ra 15 kết quả fold-level.

Thiết kế này giúp quan sát độ nhạy với cách chia dữ liệu nhiều hơn một lần K-fold. Tuy nhiên, 15 kết quả không phải 15 mẫu độc lập: folds trong cùng repeat có train overlap, và các repeats vẫn dùng lại cùng tập dữ liệu.

Khi báo cáo, giữ lại cả repeat ID và fold ID. Không chỉ lưu một cột score rồi quên mất cấu trúc tạo ra score.

Nếu dùng repeated stratified CV, cần bảo đảm mỗi repeat dùng splitter có seed khác nhau theo một quy tắc xác định trước. Không tạo seed bằng cách đọc kết quả trước đó.

Ví dụ dùng RepeatedStratifiedKFold và giữ lại cả repeat/fold ID:

~~~python
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score
from sklearn.model_selection import RepeatedStratifiedKFold

X, y = make_classification(
    n_samples=2400,
    n_features=16,
    n_informative=8,
    weights=[0.7, 0.3],
    random_state=42,
)

n_splits = 5
cv = RepeatedStratifiedKFold(
    n_splits=n_splits,
    n_repeats=3,
    random_state=2025,
)
records = []

for run_index, (train_idx, valid_idx) in enumerate(cv.split(X, y)):
    repeat_id = run_index // n_splits + 1
    fold_id = run_index % n_splits + 1
    model = RandomForestClassifier(
        n_estimators=200,
        random_state=17,
        n_jobs=-1,
    )
    model.fit(X[train_idx], y[train_idx])
    prediction = model.predict(X[valid_idx])
    records.append({
        "repeat": repeat_id,
        "fold": fold_id,
        "f1": f1_score(y[valid_idx], prediction),
    })

repeated_results = pd.DataFrame(records)
print(repeated_results)
print(repeated_results.groupby("repeat")["f1"].mean())
~~~

Đoạn code giữ model seed cố định để tập trung quan sát thay đổi do phân hoạch. Nếu muốn đo đồng thời randomness của estimator, hãy thiết kế thêm một chiều seed riêng và lưu cả model seed; không gộp hai nguồn biến động mà không ghi metadata.

## 9. Tổng hợp metric qua các fold

Có hai cách tổng hợp thường gặp:

**Trung bình không trọng số của fold scores**

\[
\bar m_{fold}=\frac{1}{K}\sum_{k=1}^{K}m_k.
\]

Cách này cho mỗi fold trọng số bằng nhau. Nó phù hợp khi các fold có vai trò tương đương và metric fold-level là đại lượng muốn báo cáo.

**Metric gộp từ toàn bộ out-of-fold predictions**

Với K-fold tiêu chuẩn trong một repeat, ghép prediction của tất cả mẫu validation rồi tính metric một lần. Cách này cho mỗi mẫu đóng góp theo định nghĩa của metric, và với metric không tuyến tính như F1 có thể khác trung bình F1 của từng fold.

Với repeated K-fold, mỗi mẫu có thể có nhiều prediction out-of-fold qua các repeat. Hãy tính pooled OOF metric riêng cho từng repeat rồi tổng hợp giữa các repeat, hoặc định nghĩa rõ một cách gộp khác. Không nối mọi prediction lặp thành một tập lớn rồi xem chúng như các mẫu độc lập.

Không có một công thức tổng hợp đúng cho mọi metric. Cần nêu rõ đang báo cáo mean fold score, weighted fold score hay pooled out-of-fold metric.

## 10. Khi nào dùng weighted mean?

Nếu fold có kích thước khác nhau, có thể tính trung bình có trọng số:

\[
\bar m_w=\frac{\sum_{k=1}^{K}n_km_k}{\sum_{k=1}^{K}n_k},
\]

trong đó n_k là số mẫu validation của fold k.

Weighted mean phù hợp với một số metric có ý nghĩa trung bình theo quan sát, nhưng không thay thế pooled metric trong mọi trường hợp. Với F1, AUC hoặc metric phi tuyến, weighted average của fold scores vẫn có thể khác metric tính trên toàn bộ out-of-fold predictions.

Nếu các fold có số mẫu và phân bố lớp gần bằng nhau, mean không trọng số thường dễ diễn giải hơn. Hãy báo số mẫu từng fold khi kích thước khác biệt đáng kể.

## 11. Thống kê mô tả: mean, median và độ phân tán

Với các kết quả m_1, ..., m_n:

**Mean**

\[
\bar m=\frac{1}{n}\sum_{i=1}^{n}m_i.
\]

Mean nhạy với giá trị cực đoan nhưng dùng được trong nhiều phép tổng hợp.

**Sample standard deviation**

\[
s=\sqrt{\frac{1}{n-1}\sum_{i=1}^{n}(m_i-\bar m)^2}.
\]

Standard deviation mô tả mức phân tán của các lần chạy quanh mean. Nó không phải standard error của mean.

**Median và IQR**

Median là trung vị; IQR = Q3 - Q1 mô tả độ rộng của 50% kết quả ở giữa. Các thống kê này hữu ích khi phân phối lệch hoặc có outlier.

**Range**

\[
Range=\max(m_i)-\min(m_i).
\]

Range dễ hiểu nhưng nhạy với số lần chạy: càng nhiều lần chạy càng dễ quan sát một cực trị.

## 12. Độ lệch chuẩn khác sai số chuẩn

Standard deviation (SD) mô tả độ phân tán giữa các quan sát. Standard error (SE) mô tả độ bất định của một ước lượng, thường là mean.

Nếu có n quan sát độc lập và cùng phân phối:

\[
SE(\bar m)=\frac{s}{\sqrt n}.
\]

Không áp dụng công thức này một cách máy móc cho K fold vì các fold không độc lập. Các mô hình được fit trên các tập train chồng lấp, nên score có tương quan. SE tính bằng SD chia căn bậc hai K có thể đánh giá thấp độ bất định.

Trong báo cáo, hãy nói rõ SD dùng để mô tả variability; nếu đưa SE hoặc confidence interval, phải giải thích phương pháp và giả định.

## 13. So sánh mô hình theo cặp trên cùng split

Khi so sánh hai mô hình A và B, nên chạy cả hai trên cùng các fold hoặc cùng các seed/split. Với mỗi đơn vị so sánh i, tính:

\[
d_i=m_{A,i}-m_{B,i}.
\]

Sau đó tổng hợp d_i:

- Mean hoặc median difference.
- SD/IQR của difference.
- Tỷ lệ split mà A tốt hơn B.
- Confidence interval hoặc kiểm định phù hợp nếu thiết kế cho phép.

So sánh theo cặp kiểm soát một phần độ khó của split. Nếu split i khó cho cả hai mô hình, hiệu số trên cùng split thường có ý nghĩa hơn so sánh hai mean lấy từ hai nhóm split khác nhau.

Giữ cùng preprocessing protocol, metric, test fold và ngân sách tuning. Nếu một mô hình được tuning kỹ hơn mô hình kia, kết quả không chỉ phản ánh thuật toán.

## 14. Effect size và ý nghĩa thực tế

Một chênh lệch có thể có ý nghĩa thống kê nhưng quá nhỏ để thay đổi quyết định sản phẩm. Ngược lại, một chênh lệch có thể đáng kể về nghiệp vụ nhưng confidence interval rộng do dữ liệu ít.

Nên báo:

- Chênh lệch metric theo đơn vị gốc, ví dụ +0,012 F1.
- Chênh lệch tương đối nếu dễ diễn giải và không gây hiểu nhầm.
- Effect size chuẩn hóa khi phù hợp với thiết kế.
- Khoảng tin cậy của chênh lệch nếu có phương pháp hợp lệ.
- Chi phí inference, latency hoặc bộ nhớ nếu liên quan quyết định triển khai.

Không chỉ báo p-value. P-value không cho biết chênh lệch lớn đến đâu hoặc có đáng giá trong bối cảnh thực tế không.

## 15. Confidence interval cho kết quả nhiều lần chạy

Với các quan sát độc lập phù hợp, confidence interval cho mean có thể dùng t-interval:

\[
\bar m \pm t_{1-\alpha/2,n-1}\frac{s}{\sqrt n}.
\]

Nhưng cần thận trọng:

- Các seed trên cùng test set có thể không độc lập theo nghĩa dữ liệu đánh giá.
- Các fold trong K-fold có training overlap.
- Repeated CV tạo cấu trúc phụ thuộc giữa repeats.
- Nhiều lần tuning và chọn model có thể làm estimate lạc quan.

Vì vậy, không mặc định dùng t-interval trên K fold như thể có K quan sát độc lập. Có thể dùng bootstrap ở đơn vị dữ liệu phù hợp, repeated/nested CV hoặc phương pháp so sánh được thiết kế cho cấu trúc cụ thể. Cần nêu rõ phương pháp và giới hạn, không khẳng định một CI có bảo đảm nếu giả định không phù hợp.

## 16. Kiểm định thống kê khi so sánh mô hình

Kiểm định cần phù hợp với cách tạo dữ liệu:

- Với dự đoán nhị phân trên cùng mẫu, McNemar có thể phù hợp để so sánh hai bộ phân loại trên cùng test set.
- Với nhiều dataset độc lập, có thể cân nhắc Wilcoxon signed-rank hoặc Friedman tùy câu hỏi và thiết kế.
- Với các split/fold có phụ thuộc, không dùng paired t-test chuẩn trên fold scores mà bỏ qua dependence.
- Với nhiều mô hình hoặc nhiều metric, cần cân nhắc multiple comparisons và xác định primary metric trước.

Kiểm định thống kê không thay thế kiểm tra leakage, thiết kế dữ liệu hoặc đánh giá effect size. Một test hợp lệ trên một thiết kế sai vẫn tạo ra kết luận sai.

## 17. Nested cross-validation và lựa chọn mô hình

Nếu dùng cùng CV để chọn hyperparameter và báo cáo hiệu năng, estimate có thể lạc quan vì đã tối ưu theo các fold scores.

Nested CV tách hai vòng:

- **Inner CV:** chọn hyperparameter hoặc pipeline.
- **Outer CV:** đánh giá quy trình lựa chọn trên fold chưa tham gia inner tuning.

Ở mỗi outer fold, inner search chỉ được nhìn thấy outer-training data. Outer-validation fold chỉ dùng đánh giá. Sau khi đánh giá xong, có thể chạy search trên toàn bộ development data để tạo model triển khai, nhưng không dùng kết quả đó như một test độc lập mới.

Nested CV tốn tài nguyên hơn. Chỉ dùng khi câu hỏi cần ước lượng hiệu năng của toàn bộ quy trình chọn mô hình và không có test độc lập phù hợp.

## 18. Tránh leakage trong từng fold

Mọi bước học từ dữ liệu phải được fit bên trong training partition của fold:

- Imputation.
- Scaling và normalization.
- Feature selection.
- Target encoding.
- Resampling.
- Dimensionality reduction.
- Calibration.
- Hyperparameter selection.

Dùng Pipeline hoặc ColumnTransformer của scikit-learn để gói preprocessing và estimator. Với sampler của imbalanced-learn, dùng imblearn.pipeline.Pipeline để sampler chỉ fit_resample trên training fold.

Không preprocess toàn bộ dữ liệu rồi mới chia fold. Cách đó có thể để thông tin validation ảnh hưởng đến preprocessing, làm metric lạc quan.

## 19. Ví dụ Python: nhiều seed trên split cố định

Đây là thiết kế giữ một train/validation split cố định và thay model seed để đo độ nhạy với randomness trong Random Forest. Split seed được giữ riêng và không thay đổi. Validation được dùng để quan sát độ ổn định qua seed; test cuối độc lập phải được giữ lại cho đến khi cấu hình đã khóa.

~~~python
import numpy as np
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=3000,
    n_features=20,
    n_informative=10,
    weights=[0.75, 0.25],
    random_state=123,
)

X_train, X_valid, y_train, y_valid = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=2025,
)

model_seeds = [11, 23, 37, 51, 89]
records = []

for seed in model_seeds:
    model = RandomForestClassifier(
        n_estimators=300,
        min_samples_leaf=2,
        random_state=seed,
        n_jobs=-1,
    )
    model.fit(X_train, y_train)
    prediction = model.predict(X_valid)
    records.append({
        "split_seed": 2025,
        "model_seed": seed,
        "f1": f1_score(y_valid, prediction),
    })

results = pd.DataFrame(records)
print(results)
print("Mean F1:", results["f1"].mean())
print("SD F1:", results["f1"].std(ddof=1))
print("Median F1:", results["f1"].median())
print("IQR F1:", results["f1"].quantile(0.75) - results["f1"].quantile(0.25))
~~~

Kết quả chỉ mô tả độ nhạy với model seed trên split validation cụ thể. Không diễn giải SD này như độ biến động do chọn một tập đánh giá khác. Nếu dùng các kết quả này để chọn mô hình hoặc cấu hình, không dùng lại cùng validation scores như một ước lượng cuối không thiên lệch; hãy giữ test cuối độc lập cho đánh giá sau khi khóa quyết định.

## 20. Ví dụ Python: tổng hợp K-fold

Ví dụ sau dùng StratifiedKFold và lưu score cùng fold ID. Mỗi fold có preprocessing/model được fit độc lập:

~~~python
import numpy as np
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer

X, y = make_classification(
    n_samples=2500,
    n_features=18,
    n_informative=9,
    weights=[0.7, 0.3],
    random_state=42,
)

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=2025)
records = []
oof_prediction = np.empty_like(y)

for fold, (train_idx, valid_idx) in enumerate(cv.split(X, y), start=1):
    model = make_pipeline(
        SimpleImputer(strategy="median"),
        RandomForestClassifier(
            n_estimators=250,
            random_state=2025,
            n_jobs=-1,
        ),
    )
    model.fit(X[train_idx], y[train_idx])
    prediction = model.predict(X[valid_idx])
    oof_prediction[valid_idx] = prediction

    records.append({
        "fold": fold,
        "n_valid": len(valid_idx),
        "f1": f1_score(y[valid_idx], prediction),
    })

fold_results = pd.DataFrame(records)
print(fold_results)
print("Mean fold F1:", fold_results["f1"].mean())
print("SD fold F1:", fold_results["f1"].std(ddof=1))
print("Pooled OOF F1:", f1_score(y, oof_prediction))
~~~

Mean fold F1 và pooled OOF F1 có thể khác nhau vì F1 là metric phi tuyến. Cần báo rõ con số nào là primary result. Ví dụ không dùng fold scores để tuning hyperparameter; nếu cần tuning, thực hiện search bên trong training fold hoặc dùng nested CV.

## 21. Ví dụ Python: so sánh paired models trên cùng folds

Khi so sánh hai mô hình, dùng cùng splitter và cùng fold indices:

~~~python
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold

X, y = make_classification(
    n_samples=3000,
    n_features=20,
    n_informative=10,
    weights=[0.72, 0.28],
    random_state=42,
)

models = {
    "random_forest": RandomForestClassifier(
        n_estimators=250, random_state=7, n_jobs=-1
    ),
    "extra_trees": ExtraTreesClassifier(
        n_estimators=250, random_state=7, n_jobs=-1
    ),
}

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=2025)
records = []

for fold, (train_idx, valid_idx) in enumerate(cv.split(X, y), start=1):
    for name, estimator in models.items():
        estimator.fit(X[train_idx], y[train_idx])
        pred = estimator.predict(X[valid_idx])
        records.append({
            "fold": fold,
            "model": name,
            "f1": f1_score(y[valid_idx], pred),
        })

scores = pd.DataFrame(records)
wide = scores.pivot(index="fold", columns="model", values="f1")
wide["difference_rf_minus_extra"] = (
    wide["random_forest"] - wide["extra_trees"]
)

print(wide)
print("Mean paired difference:", wide["difference_rf_minus_extra"].mean())
print("Median paired difference:", wide["difference_rf_minus_extra"].median())
print("RF wins:", (wide["difference_rf_minus_extra"] > 0).sum())
print("ExtraTrees wins:", (wide["difference_rf_minus_extra"] < 0).sum())
~~~

Đây là bảng chênh lệch mô tả theo fold, không phải cơ sở để áp dụng paired t-test chuẩn mà bỏ qua phụ thuộc giữa folds. Để kết luận thống kê, cần chọn phương pháp phù hợp với thiết kế và nêu rõ giới hạn.

## 22. Trình bày kết quả bằng bảng và biểu đồ

Một bảng so sánh nên giữ cả kết quả trung tâm và biến động:

| Model | Mean F1 | SD | Median | IQR | Mean paired difference |
|---|---:|---:|---:|---:|---:|
| Model A | 0,842 | 0,012 | 0,845 | 0,016 | +0,018 |
| Model B | 0,824 | 0,009 | 0,826 | 0,011 | — |

Các con số chỉ là minh họa. Trong báo cáo thật, ghi thêm số seed/fold, splitter, số mẫu và cách tính metric.

Biểu đồ hữu ích:

- Boxplot hoặc violin plot để xem phân phối fold/seed scores.
- Paired dot plot để nối kết quả A và B trên cùng split.
- Line plot theo repeat hoặc thời gian khi có thứ tự có ý nghĩa.
- Scatter plot giữa metric và latency/cost để thấy trade-off.

Tránh biểu đồ chỉ vẽ mean mà không thể hiện độ phân tán. Không dùng error bar mà không nói rõ đó là SD, SE hay confidence interval.

## 23. Những lỗi thường gặp khi tổng hợp nhiều lần chạy

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ báo seed tốt nhất | Kết quả bị chọn lọc lạc quan | Báo toàn bộ seed đã định trước |
| Đổi seed đến khi đạt metric mong muốn | Tuning ngầm trên tập đánh giá | Khóa quy tắc seed trước |
| Xem K fold là độc lập | SE/CI có thể quá lạc quan | Mô tả dependence và dùng phương pháp phù hợp |
| Trộn seed và fold vào một cột | Mất cấu trúc thiết kế | Lưu run, repeat, fold và seed riêng |
| So sánh mô hình trên split khác nhau | Split difficulty gây nhiễu | Paired comparison trên cùng splits |
| Fit preprocessing trước CV | Data leakage | Dùng pipeline trong từng fold |
| Tuning và báo cáo trên cùng CV | Estimate lạc quan | Nested CV hoặc test độc lập |
| Chỉ báo mean | Không thấy độ biến động | Báo SD/IQR và số lần chạy |
| Nhầm SD với SE | Diễn giải sai độ bất định | Ghi rõ thống kê và đơn vị |
| Gộp F1 bằng trung bình không phù hợp | Kết quả khác pooled metric | Báo mean fold F1 và pooled OOF F1 riêng |
| Chọn primary metric sau khi xem kết quả | Báo cáo chọn lọc | Định nghĩa metric trước |
| Bỏ qua failed runs | Thiên lệch do chỉ giữ lần thành công | Ghi mọi run, lý do lỗi và quy tắc loại |

## 24. Quy trình tổng hợp và báo cáo

Quy trình đề xuất:

1. Viết câu hỏi so sánh và primary metric.
2. Xác định đơn vị lặp: seed, fold, repeat hoặc dataset.
3. Chọn splitter phù hợp với group/time/label structure.
4. Xác định danh sách seed và số fold trước khi chạy.
5. Dùng cùng splits cho các mô hình cần so sánh theo cặp.
6. Đặt preprocessing, sampler và estimator trong pipeline.
7. Tuning bên trong training data; dùng nested CV nếu cần estimate toàn bộ quy trình chọn model.
8. Lưu run ID, seed, repeat, fold, sample IDs, config, model version và metric.
9. Kiểm tra run thất bại và ghi lý do, không âm thầm bỏ kết quả.
10. Tính mean/median/SD/IQR/range theo đúng đơn vị.
11. Tính paired differences khi so sánh trên cùng splits.
12. Chọn confidence interval hoặc kiểm định phù hợp với dependence và thiết kế.
13. Báo effect size, uncertainty, chi phí và giới hạn diễn giải.
14. Khóa kết luận trước khi mở test độc lập cuối cùng nếu có.

Một báo cáo tái lập cần có:

- Câu hỏi và giả thuyết.
- Dataset version và cách split.
- Số seed, số fold, số repeat.
- Danh sách seed hoặc quy tắc tạo seed.
- Primary metric và secondary metrics.
- Kết quả từng run/fold.
- Quy tắc tổng hợp.
- SD/IQR và CI nếu hợp lệ.
- Paired difference/effect size.
- Failed runs và lý do.
- Hạn chế về dependence, leakage và khả năng khái quát hóa.

## 25. Bài tập, đáp án và checklist

Các số liệu dưới đây là **giả định để luyện tập**, không phải kết quả của một thực nghiệm thực tế.

### Bài A — Tổng hợp nhiều seed

Một mô hình có F1 qua 5 seed là [0,81; 0,84; 0,83; 0,80; 0,87].

1. Tính mean và median.
2. Vì sao không nên chỉ báo cáo 0,87?
3. SD mô tả điều gì trong thiết kế này?

### Bài B — Mean fold và pooled OOF

Ba fold có F1 lần lượt là 0,90; 0,70; 0,80. Kích thước validation lần lượt là 100, 200 và 300.

1. Tính mean không trọng số của fold F1.
2. Tính weighted mean theo số mẫu.
3. Vì sao weighted mean vẫn có thể khác pooled F1?

### Bài C — So sánh paired

Trên 4 split giống nhau, chênh lệch F1 của A trừ B là [0,02; -0,01; 0,03; 0,01].

1. Tính mean paired difference.
2. Có bao nhiêu split A tốt hơn B?
3. Vì sao so sánh này hữu ích hơn lấy mean A trên split A và mean B trên split B?

### Bài D — SD và SE

Có 9 lần chạy độc lập theo một thiết kế seed cố định, SD của F1 là 0,03.

1. Tính SE của mean theo công thức độc lập.
2. SE có phải độ biến động giữa các lần chạy không?
3. Vì sao không áp dụng công thức này máy móc cho 9 fold của K-fold?

### Bài E — Leakage và nested CV

Một nhóm chọn hyperparameter bằng 5-fold CV, sau đó báo cáo mean score của chính 5 fold đó như hiệu năng cuối cùng.

1. Vì sao estimate có thể lạc quan?
2. Nested CV giải quyết vấn đề bằng cách nào?
3. Nếu có test set độc lập được giữ kín, dùng nó ở giai đoạn nào?

### Bài F — Lựa chọn splitter

Dataset có nhiều giao dịch của cùng khách hàng và các giao dịch có timestamp.

1. Random StratifiedKFold có thể gây vấn đề gì?
2. Cần chọn split theo group, thời gian hay kết hợp cả hai?
3. Đơn vị tổng quát hóa mà nhóm muốn đánh giá là gì?

### Gợi ý đáp án

**Bài A.**

1. Mean = (0,81 + 0,84 + 0,83 + 0,80 + 0,87) / 5 = 0,83; median = 0,83.
2. 0,87 là lần chạy cao nhất và có thể chỉ là một hiện thực thuận lợi; chọn nó tạo selection bias.
3. SD mô tả độ phân tán qua model seeds trên cùng split, không đo độ biến động do đổi tập test.

**Bài B.**

1. Mean = (0,90 + 0,70 + 0,80) / 3 = 0,80.
2. Weighted mean = (100×0,90 + 200×0,70 + 300×0,80) / 600 = 0,7833.
3. F1 là metric phi tuyến; pooled F1 được tính từ tổng TP/FP/FN trên tất cả out-of-fold predictions, không phải trung bình của F1 fold-level.

**Bài C.**

1. Mean difference = (0,02 - 0,01 + 0,03 + 0,01) / 4 = 0,0125.
2. A tốt hơn B trên 3/4 split.
3. Cùng split kiểm soát độ khó tương đối của split; hiệu số theo cặp phản ánh chênh lệch trực tiếp hơn.

**Bài D.**

1. SE = 0,03 / sqrt(9) = 0,01.
2. Không. SD mô tả độ phân tán lần chạy; SE mô tả độ bất định của mean theo giả định độc lập.
3. Các fold có training sets chồng lấp và scores phụ thuộc; công thức SE độc lập có thể đánh giá thấp độ bất định.

**Bài E.**

1. Hyperparameter được chọn theo score của các fold đó, nên cùng score vừa dùng chọn vừa dùng báo cáo; estimate bị optimistic selection bias.
2. Inner CV chọn hyperparameter trên outer-training partition; outer fold chưa tham gia tuning dùng để đánh giá quy trình chọn model.
3. Chỉ dùng sau khi pipeline, hyperparameter và quyết định đã khóa, để đánh giá cuối cùng một lần theo protocol.

**Bài F.**

1. Cùng khách hàng có thể xuất hiện ở train và validation; dữ liệu tương lai cũng có thể bị trộn với quá khứ, gây leakage.
2. Có thể cần group-aware time split hoặc thiết kế walk-forward theo khách hàng và cutoff. Chọn theo kịch bản triển khai, không theo tiện lợi.
3. Nếu mục tiêu là khách hàng mới, giữ khách hàng hoàn toàn ở một partition; nếu dự đoán tương lai cho khách hàng hiện tại, giữ thứ tự thời gian và đảm bảo feature chỉ dùng thông tin có trước thời điểm dự đoán.

### Checklist

**Thiết kế**

- [ ] Đã xác định câu hỏi và đơn vị phân tích.
- [ ] Đã phân biệt repeated seeds với CV folds.
- [ ] Đã chọn splitter phù hợp với dữ liệu group/time.
- [ ] Đã khóa danh sách seed, số fold và số repeat.
- [ ] Các mô hình được so sánh trên cùng splits khi có thể.
- [ ] Primary metric và quy tắc tổng hợp được xác định trước.

**Thực thi**

- [ ] Preprocessing và sampler được fit trong từng training fold.
- [ ] Tuning nằm trong training data; dùng nested CV khi cần.
- [ ] Lưu run ID, seed, repeat, fold và sample IDs.
- [ ] Lưu mọi kết quả và ghi lý do failed runs.
- [ ] Không chọn seed hoặc split tốt nhất sau khi xem test.

**Tổng hợp và báo cáo**

- [ ] Nêu mean/median cùng SD hoặc IQR.
- [ ] Phân biệt SD với SE.
- [ ] Nêu rõ mean fold score, weighted score hay pooled OOF metric.
- [ ] Báo paired differences trên cùng splits.
- [ ] CI và kiểm định phù hợp với dependence của thiết kế.
- [ ] Báo effect size và ý nghĩa thực tế, không chỉ p-value.
- [ ] Ghi số lần chạy, failed runs và giới hạn khái quát hóa.
- [ ] Test độc lập cuối được giữ kín cho đến khi khóa quyết định.

Ghi nhớ:

- Nhiều seed đo độ nhạy với randomness; nhiều fold đo độ nhạy với phân hoạch dữ liệu.
- Giữ cấu trúc run, repeat, fold và seed khi lưu kết quả.
- So sánh mô hình theo cặp trên cùng splits để kiểm soát độ khó của từng split.
- Báo mean/median cùng SD hoặc IQR; SD không phải SE.
- K-fold scores phụ thuộc vì training sets chồng lấp; không mặc định coi folds độc lập để tính CI hoặc kiểm định.
- Mean fold F1, weighted fold F1 và pooled out-of-fold F1 có thể khác nhau; nêu rõ cách tổng hợp.
- Tuning và preprocessing phải nằm bên trong training folds; nested CV giúp đánh giá quy trình lựa chọn mô hình.
- Không chọn seed tốt nhất hoặc bỏ failed runs mà không giải thích.
- Báo effect size, độ bất định phù hợp và ý nghĩa thực tế cùng với metric.

Trong module **AI_MACHINE_LEARNING**, tổng hợp nhiều seed hoặc fold giúp đánh giá mô hình qua nhiều lần thực nghiệm có kiểm soát. Khi thiết kế lặp đúng, giữ được cấu trúc dữ liệu và báo cáo cả hiệu năng lẫn độ biến động, kết luận so sánh sẽ đáng tin cậy và hữu ích hơn cho quyết định lựa chọn mô hình.
