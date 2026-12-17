# So sánh tổ hợp theo chất lượng, thời gian train và latency

Mô hình tổ hợp (*ensemble*) kết hợp dự đoán của nhiều mô hình thành phần để cải thiện độ chính xác, độ ổn định hoặc khả năng khái quát hóa. Tuy nhiên, thêm cây, thêm vòng boosting hoặc thêm tầng kết hợp cũng làm tăng chi phí huấn luyện và suy luận. Một mô hình có điểm số cao hơn đôi chút có thể không phù hợp nếu thời gian huấn luyện vượt ngân sách hoặc độ trễ dự đoán không đáp ứng yêu cầu sản phẩm.

Bài này trình bày cách so sánh các mô hình tổ hợp theo ba trục: **chất lượng dự đoán**, **thời gian huấn luyện** và **độ trễ suy luận (latency)**. Ta dùng một bộ dữ liệu phân loại giả lập và cùng một tập train/test để minh họa cách đo các họ ensemble phổ biến như Random Forest, Extra Trees, HistGradientBoosting, soft voting và stacking; Logistic Regression được dùng làm baseline tham chiếu.

Trong mô-đun **AI_MACHINE_LEARNING**, việc lựa chọn mô hình cần gắn với mục tiêu và điều kiện triển khai. Điểm số trên test chỉ là một phần của quyết định. Cần đo trên cùng phần cứng, cùng cách tiền xử lý, cùng kích thước batch, cùng quy tắc chọn ngưỡng và cùng ngân sách tinh chỉnh để kết quả có thể so sánh.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt bagging, random forest, extra trees, boosting, voting và stacking.
2. Chọn metric chất lượng phù hợp với bài toán và dữ liệu mất cân bằng.
3. Đo thời gian fit một cách công bằng, tách thời gian huấn luyện khỏi thời gian tìm siêu tham số.
4. Đo latency suy luận cho một mẫu và cho batch, báo cáo P50, P95 và throughput.
5. Giải thích các yếu tố làm tăng thời gian train hoặc latency của từng họ ensemble.
6. Xây dựng bảng benchmark trên cùng split và cùng môi trường chạy.
7. Chọn mô hình theo ràng buộc chất lượng, độ trễ, tài nguyên và khả năng vận hành.

## 1. Ba trục đánh giá không thể thay thế cho nhau

### 1.1. Chất lượng dự đoán

Chất lượng trả lời câu hỏi: mô hình dự đoán đúng và hữu ích đến mức nào trên dữ liệu chưa từng thấy?

Với phân loại, có thể dùng:

- **Accuracy:** tỷ lệ dự đoán đúng; dễ hiểu nhưng có thể gây hiểu lầm khi lớp mất cân bằng.
- **Balanced accuracy:** trung bình recall theo lớp, hữu ích khi các lớp có tỷ lệ rất khác nhau.
- **Precision, recall, F1:** đánh giá chất lượng nhận diện lớp dương và sự đánh đổi giữa cảnh báo đúng với bỏ sót.
- **ROC-AUC:** khả năng xếp hạng mẫu dương cao hơn mẫu âm trên nhiều ngưỡng.
- **Average precision / PR-AUC:** tóm tắt đường Precision–Recall; thường hữu ích hơn ROC-AUC khi lớp dương rất hiếm.
- **Log-loss hoặc Brier score:** đánh giá xác suất dự đoán, không chỉ nhãn cuối.

Không có một metric duy nhất phù hợp mọi mục tiêu. Nếu bỏ sót một trường hợp gian lận tốn kém hơn việc điều tra nhầm, recall và chi phí kỳ vọng có thể quan trọng hơn accuracy. Nếu hệ thống cần xác suất để định giá rủi ro, log-loss và calibration cũng phải được xem xét.

### 1.2. Thời gian huấn luyện

Thời gian train là thời gian từ lúc gọi fit đến khi mô hình sẵn sàng dự đoán. Cần xác định rõ phép đo bao gồm những gì:

- Thời gian fit mô hình với siêu tham số đã chọn.
- Thời gian tiền xử lý nếu tiền xử lý được fit cùng pipeline.
- Thời gian cross-validation bên trong stacking.
- Thời gian tìm siêu tham số (grid/random/Bayesian search).
- Thời gian lưu artifact hoặc nạp mô hình, nếu đó là phần đáng kể của quy trình triển khai.

Khi so sánh cấu hình đã cố định, có thể báo thời gian fit. Khi so sánh quy trình phát triển hoàn chỉnh, cần báo thêm thời gian tuning và số lần thử. Không nên so thời gian fit một lần của mô hình A với thời gian tìm kiếm hàng trăm cấu hình của mô hình B mà không tách hai khoản này.

### 1.3. Latency và throughput

**Latency** là thời gian xử lý một yêu cầu dự đoán. **Throughput** là số mẫu xử lý được trong một đơn vị thời gian.

Độ trễ thường có phân phối lệch; một số yêu cầu chậm do khởi tạo, cấp phát bộ nhớ, cache hoặc tải hệ thống. Vì vậy, ngoài trung bình, hãy báo:

- **P50:** độ trễ trung vị.
- **P95:** 95% yêu cầu hoàn tất không vượt quá mức này.
- **P99:** hữu ích với dịch vụ có yêu cầu nghiêm ngặt về tail latency.
- **Throughput:** số mẫu/giây trong điều kiện batch hoặc tải đã mô tả.

Phải phân biệt:

1. **Single-row latency:** thời gian dự đoán một mẫu mỗi lần gọi, gần với API nhận từng yêu cầu.
2. **Batch latency:** thời gian dự đoán một nhóm mẫu trong một lần gọi.
3. **Batch throughput:** số mẫu xử lý được mỗi giây khi chạy theo batch.

Không thể lấy thời gian dự đoán cả batch chia cho số mẫu rồi gọi đó là latency của một yêu cầu đơn lẻ. Batch có thể tận dụng vectorization và giảm overhead nên chi phí trung bình mỗi mẫu thấp hơn.

## 2. Các họ mô hình tổ hợp và chi phí thường gặp

### 2.1. Bagging

Bagging (*bootstrap aggregating*) huấn luyện nhiều mô hình trên các mẫu bootstrap lấy từ train, sau đó tổng hợp dự đoán. Với phân loại, thường dùng bỏ phiếu; với hồi quy, thường lấy trung bình.

Mục tiêu chính là giảm phương sai của một mô hình học không ổn định. Các mô hình thành phần có thể huấn luyện độc lập và song song.

### 2.2. Random Forest

Random Forest kết hợp:

- Bootstrap sample cho từng cây.
- Chỉ xem xét một tập con đặc trưng ngẫu nhiên tại mỗi lần chia nút.
- Gộp dự đoán từ nhiều cây.

Tăng số cây thường làm dự đoán ổn định hơn đến một mức nhất định, nhưng cũng tăng thời gian train, kích thước mô hình và chi phí suy luận. Các cây có thể được huấn luyện song song, nhưng dự đoán vẫn phải đi qua nhiều cây.

### 2.3. Extra Trees

Extra Trees (*Extremely Randomized Trees*) tăng tính ngẫu nhiên khi chọn ngưỡng chia. Tùy cấu hình, thuật toán có thể dùng toàn bộ dữ liệu train thay vì bootstrap sampling cho từng cây. Ngẫu nhiên mạnh hơn có thể giảm tương quan giữa các cây và giúp giảm phương sai, nhưng cũng có thể tăng bias.

Extra Trees thường dễ song song hóa tương tự Random Forest. Không thể mặc định nó luôn nhanh hơn hoặc chính xác hơn Random Forest; cần đo trên dữ liệu và cấu hình thực tế.

### 2.4. Boosting

Boosting xây dựng mô hình tuần tự. Mô hình sau tập trung vào phần lỗi hoặc phần dư mà tổ hợp hiện tại chưa giải thích tốt.

- **AdaBoost:** điều chỉnh trọng số mẫu qua các vòng để nhấn mạnh mẫu bị dự đoán sai.
- **Gradient Boosting:** mỗi cây mới xấp xỉ hướng giảm hàm mất mát.
- **Histogram Gradient Boosting:** lượng tử hóa đặc trưng vào các bin để tìm điểm chia hiệu quả hơn trên dữ liệu lớn.

Do các vòng phụ thuộc kết quả vòng trước, boosting khó song song hóa hoàn toàn theo chiều số vòng như bagging. Đổi lại, boosting có thể đạt chất lượng cao với số cây và độ sâu được kiểm soát.

### 2.5. Voting và Stacking

**Voting** kết hợp nhiều mô hình khác loại:

- Hard voting: mỗi mô hình bỏ một phiếu cho lớp.
- Soft voting: trung bình hoặc trung bình có trọng số các xác suất lớp.

Soft voting có thể tận dụng điểm mạnh bổ sung giữa các mô hình, nhưng dự đoán thường phải chạy qua mọi thành phần. Xác suất cần được hiệu chỉnh tương đối tốt và cùng ý nghĩa trước khi lấy trung bình.

**Stacking** dùng dự đoán của các mô hình cơ sở làm đầu vào cho mô hình tầng hai (*meta-model*). Để tránh meta-model học từ dự đoán in-sample quá lạc quan, stacking thường tạo dự đoán out-of-fold cho train. Vì vậy, thời gian train bao gồm nhiều lượt fit qua các fold và lượt fit cuối trên toàn bộ train. Suy luận cũng phải chạy mô hình cơ sở rồi mới chạy meta-model.

## 3. Bảng so sánh định tính

| Họ mô hình | Cách kết hợp | Thời gian train thường gặp | Latency thường gặp | Điểm cần theo dõi |
| --- | --- | --- | --- | --- |
| Random Forest | Trung bình/phiếu từ nhiều cây bootstrap | Trung bình; cây có thể song song | Tăng theo số cây và độ sâu | Số cây, độ sâu, số đặc trưng mỗi lần chia |
| Extra Trees | Nhiều cây với ngưỡng chia ngẫu nhiên hơn | Trung bình; dễ song song | Tăng theo số cây và độ sâu | Mức ngẫu nhiên, bias/variance |
| Gradient Boosting | Cây nối tiếp sửa lỗi | Có thể lâu do các vòng phụ thuộc nhau | Tăng theo số vòng và độ sâu | Learning rate, số vòng, early stopping |
| HistGradientBoosting | Boosting trên histogram đặc trưng | Có thể hiệu quả trên dữ liệu lớn | Phụ thuộc số vòng và số nút lá | Số bin, số vòng, số lá |
| Soft Voting | Trung bình xác suất từ nhiều mô hình | Tổng thời gian fit các thành phần | Chạy các thành phần để tạo xác suất | Độ đa dạng và calibration |
| Stacking | Meta-model học từ dự đoán out-of-fold | Có thể cao do cross-validation | Chạy base models và meta-model | Số fold, số mô hình cơ sở |

Đây là xu hướng định tính, không phải bảng xếp hạng. Kích thước dữ liệu, số chiều, số cây, độ sâu, số vòng, thư viện, phần cứng và cấu hình luồng xử lý đều có thể đảo ngược thứ tự.

## 4. Thiết kế benchmark công bằng

### 4.1. Kiểm soát dữ liệu

Một benchmark nên:

1. Dùng cùng tập train/test cho mọi mô hình.
2. Chia theo nhóm hoặc thời gian nếu mẫu có quan hệ, tránh cùng thực thể xuất hiện ở train và test.
3. Fit imputer, scaler, encoder và chọn đặc trưng chỉ trên train.
4. Dùng cùng cột đầu vào và cùng định nghĩa nhãn.
5. Chọn siêu tham số bằng cùng nguyên tắc validation hoặc cùng ngân sách tuning.
6. Chỉ dùng test cuối để báo cáo sau khi đã khóa cấu hình.

Nếu mỗi mô hình được tuning, hãy ghi số cấu hình, số fold và tổng thời gian tìm kiếm. Cũng nên báo kết quả của cấu hình mặc định hoặc baseline để người đọc hiểu phần cải thiện đến từ thuật toán hay công sức tìm kiếm.

### 4.2. Kiểm soát môi trường đo

Ghi lại:

- CPU, số lõi được cấp, RAM và hệ điều hành.
- Phiên bản Python và thư viện học máy.
- Cấu hình số luồng (single-thread hay multi-thread).
- Kích thước train, số đặc trưng và tỷ lệ lớp.
- Số lần lặp benchmark và cách tổng hợp (median/mean).
- Batch size, số mẫu đo latency, số lần warm-up.

Chạy các mô hình trên cùng máy và tránh để tác vụ nền làm một lần đo bị chậm bất thường. Nếu triển khai thật dùng CPU nhiều luồng, GPU hoặc phần cứng khác, cần đo lại trên đúng môi trường đó.

### 4.3. Không đánh đồng độ chính xác với độ ổn định

Một lần chia train/test có thể cho kết quả may rủi. Với dữ liệu đủ lớn, có thể giữ test cuối và dùng cross-validation trên train để chọn cấu hình. Nếu cần ước lượng độ dao động của chất lượng, báo trung bình và độ lệch chuẩn qua các fold hoặc nhiều seed. Không dùng test cuối lặp đi lặp lại để chọn mô hình.

## 5. Ví dụ thực nghiệm bằng scikit-learn

Ví dụ dưới đây tạo dữ liệu phân loại nhị phân mất cân bằng, sau đó so sánh Logistic Regression làm baseline với Random Forest, Extra Trees, Histogram Gradient Boosting, Soft Voting và Stacking. Dữ liệu đầu vào là số liên tục; mọi mô hình dùng cùng ma trận đặc trưng và cùng split.

### 5.1. Tạo dữ liệu và chia tập

~~~python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=8000,
    n_features=24,
    n_informative=8,
    n_redundant=6,
    n_repeated=0,
    n_classes=2,
    weights=[0.90, 0.10],
    flip_y=0.01,
    class_sep=1.0,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
    stratify=y,
)

print("Train:", X_train.shape)
print("Test:", X_test.shape)
print("Positive rate:", y.mean())
~~~

Tập dữ liệu này chỉ để minh họa quy trình đo. Với dữ liệu thực, cần chọn cách chia theo đúng đơn vị triển khai; nếu các dòng của cùng khách hàng, thiết bị hoặc phiên giao dịch có liên hệ, hãy chia theo nhóm hoặc thời gian.

### 5.2. Khai báo mô hình

~~~python
from sklearn.ensemble import (
    RandomForestClassifier,
    ExtraTreesClassifier,
    HistGradientBoostingClassifier,
    VotingClassifier,
    StackingClassifier,
)
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

linear_base = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        C=1.0,
        max_iter=1000,
        solver="lbfgs",
        random_state=42,
    ),
)

random_forest = RandomForestClassifier(
    n_estimators=150,
    max_features="sqrt",
    min_samples_leaf=2,
    n_jobs=1,
    random_state=42,
)

extra_trees = ExtraTreesClassifier(
    n_estimators=150,
    max_features="sqrt",
    min_samples_leaf=2,
    n_jobs=1,
    random_state=42,
)

hist_gradient_boosting = HistGradientBoostingClassifier(
    learning_rate=0.08,
    max_iter=120,
    max_leaf_nodes=31,
    l2_regularization=1.0,
    random_state=42,
)

soft_voting = VotingClassifier(
    estimators=[
        ("linear", linear_base),
        ("forest", random_forest),
        ("hist", hist_gradient_boosting),
    ],
    voting="soft",
    n_jobs=1,
)

stacking = StackingClassifier(
    estimators=[
        ("linear", linear_base),
        ("forest", random_forest),
        ("hist", hist_gradient_boosting),
    ],
    final_estimator=LogisticRegression(
        max_iter=1000,
        random_state=42,
    ),
    stack_method="predict_proba",
    cv=3,
    n_jobs=1,
)

estimators = {
    "LogisticRegression": linear_base,
    "RandomForest": random_forest,
    "ExtraTrees": extra_trees,
    "HistGradientBoosting": hist_gradient_boosting,
    "SoftVoting": soft_voting,
    "Stacking": stacking,
}
~~~

Các tham số ở đây là cấu hình minh họa cố định, không phải kết quả tuning tối ưu. Voting và Stacking dùng cùng ba mô hình cơ sở để minh họa chi phí cộng thêm của tầng kết hợp. Stacking với 3 fold cần nhiều lượt fit base estimator; thời gian đó được tính trong phép đo train ở phần tiếp theo. Nếu máy có tài nguyên hạn chế, hãy bắt đầu với ít mẫu/cây hơn rồi tăng dần khi benchmark đã chạy ổn định.

### 5.3. Đo thời gian fit

Để mỗi lần đo bắt đầu từ một estimator chưa huấn luyện, dùng clone. Lặp ba lần và báo median để giảm ảnh hưởng của một lần chạy bất thường. Giới hạn thread pool ở một luồng trong ví dụ giúp phép đo dễ tái lập hơn; benchmark production cần dùng đúng cấu hình tài nguyên dự kiến.

~~~python
from time import perf_counter
from statistics import median
from sklearn.base import clone
from threadpoolctl import threadpool_limits

fitted_models = {}
training_times = {}
training_repeats = 3

with threadpool_limits(limits=1):
    for name, estimator in estimators.items():
        elapsed_runs = []
        fitted = None

        for _ in range(training_repeats):
            candidate = clone(estimator)
            start = perf_counter()
            candidate.fit(X_train, y_train)
            elapsed_runs.append(perf_counter() - start)
            fitted = candidate

        fitted_models[name] = fitted
        training_times[name] = median(elapsed_runs)

for name, seconds in training_times.items():
    print(f"{name}: {seconds:.3f} seconds")
~~~

Thời gian trên bao gồm pipeline preprocessing của Logistic Regression và các lượt cross-validation nội bộ của Stacking. Nó **không** bao gồm tìm kiếm siêu tham số, tạo dữ liệu, chia train/test, tải dữ liệu từ ổ đĩa hoặc lưu artifact. Nếu hệ thống cần tính cả những bước đó, hãy đo và báo thành các khoản riêng.

### 5.4. Đo chất lượng trên cùng test

~~~python
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    average_precision_score,
    roc_auc_score,
    log_loss,
)

quality_results = {}

for name, model in fitted_models.items():
    probabilities = model.predict_proba(X_test)[:, 1]
    predictions = (probabilities >= 0.5).astype(int)

    quality_results[name] = {
        "accuracy": accuracy_score(y_test, predictions),
        "balanced_accuracy": balanced_accuracy_score(y_test, predictions),
        "precision": precision_score(y_test, predictions, zero_division=0),
        "recall": recall_score(y_test, predictions, zero_division=0),
        "f1": f1_score(y_test, predictions, zero_division=0),
        "average_precision": average_precision_score(y_test, probabilities),
        "roc_auc": roc_auc_score(y_test, probabilities),
        "log_loss": log_loss(y_test, model.predict_proba(X_test)),
    }
~~~

Tất cả mô hình dùng cùng ngưỡng 0,5 để tính precision/recall/F1. Nếu ngưỡng tối ưu khác nhau theo chi phí nghiệp vụ, hãy chọn ngưỡng riêng bằng validation cho từng mô hình và ghi rõ quy trình. Average precision, ROC-AUC và log-loss dùng xác suất nên không phụ thuộc một ngưỡng phân loại cố định.

### 5.5. Đo single-row latency và batch throughput

Đo latency sau khi mô hình đã fit và đã warm-up. Hàm dưới đây báo P50/P95 cho từng lần gọi một mẫu, rồi đo thời gian batch cố định và throughput:

~~~python
from time import perf_counter
import numpy as np
from threadpoolctl import threadpool_limits

def benchmark_inference(
    model,
    X_eval,
    warmup_calls=20,
    n_single_samples=200,
    batch_size=64,
    batch_repeats=30,
):
    single_count = min(n_single_samples, len(X_eval))
    batch_count = min(batch_size, len(X_eval))

    with threadpool_limits(limits=1):
        # Warm-up để giảm ảnh hưởng khởi tạo và cache lạnh.
        for i in range(min(warmup_calls, len(X_eval))):
            model.predict_proba(X_eval[i:i + 1])

        single_latencies_ms = []
        for i in range(single_count):
            row = X_eval[i:i + 1]
            start = perf_counter()
            model.predict_proba(row)
            single_latencies_ms.append(
                (perf_counter() - start) * 1000
            )

        batch = X_eval[:batch_count]
        batch_latencies_ms = []
        for _ in range(batch_repeats):
            start = perf_counter()
            model.predict_proba(batch)
            batch_latencies_ms.append(
                (perf_counter() - start) * 1000
            )

    median_batch_ms = float(np.median(batch_latencies_ms))
    return {
        "single_p50_ms": float(np.percentile(single_latencies_ms, 50)),
        "single_p95_ms": float(np.percentile(single_latencies_ms, 95)),
        "batch_size": batch_count,
        "batch_p50_ms": median_batch_ms,
        "batch_ms_per_sample": median_batch_ms / batch_count,
        "batch_throughput_samples_s":
            batch_count / (median_batch_ms / 1000),
    }

latency_results = {
    name: benchmark_inference(model, X_test)
    for name, model in fitted_models.items()
}

for name, metrics in latency_results.items():
    print(name, metrics)
~~~

Đây là **model-side latency** trong tiến trình Python, không bao gồm mạng, hàng đợi, xác thực request, giải mã JSON, truy xuất feature store hoặc logging. Để ước lượng độ trễ API, cần đo end-to-end ở môi trường triển khai. P95 từ 200 mẫu chỉ là ước lượng ban đầu; dịch vụ quan trọng cần nhiều lượt đo hơn, nhiều lần chạy độc lập và tải gần với production.

### 5.6. Ghép kết quả thành bảng benchmark

~~~python
import pandas as pd

rows = []
for name in estimators:
    row = {
        "model": name,
        "train_seconds_median": training_times[name],
    }
    row.update(quality_results[name])
    row.update(latency_results[name])
    rows.append(row)

benchmark_table = pd.DataFrame(rows).sort_values(
    by="average_precision",
    ascending=False,
)
print(benchmark_table.to_string(index=False))
~~~

Bảng kết quả giúp đặt các con số cạnh nhau. Không nên chỉ sắp xếp theo một metric rồi gọi hàng đầu tiên là mô hình tốt nhất; cần đối chiếu với giới hạn latency, ngân sách train và chi phí sai lầm.

## 6. Đọc benchmark và giải thích trade-off

### 6.1. Khi Random Forest hoặc Extra Trees phù hợp

Bagging thường phù hợp khi cây đơn có phương sai cao và các cây có thể tạo dự đoán tương đối đa dạng. Random Forest và Extra Trees dễ song song hóa ở giai đoạn train; thời gian thường tăng khi tăng số cây, độ sâu hoặc số mẫu.

Nếu tăng từ 100 lên 500 cây, chất lượng có thể cải thiện rồi bão hòa, trong khi latency và kích thước mô hình tiếp tục tăng gần theo số cây. Khi đường chất lượng đã phẳng, số cây thấp hơn có thể đáp ứng SLA tốt hơn.

### 6.2. Khi boosting phù hợp

Boosting có thể đạt chất lượng cao khi các cây nhỏ lần lượt sửa lỗi của tổ hợp trước đó. Tuy nhiên, nhiều vòng tuần tự làm tăng thời gian train và số bước dự đoán. Learning rate thấp thường cần nhiều vòng hơn; cây sâu hơn tăng năng lực biểu diễn nhưng có thể tăng quá khớp và latency.

Histogram Gradient Boosting thường có lợi thế trên dữ liệu bảng lớn nhờ gom giá trị vào bin, nhưng không phải lúc nào cũng nhanh hơn Random Forest. Cần đo với kích thước dữ liệu, số đặc trưng và cấu hình cụ thể.

### 6.3. Khi Voting hoặc Stacking phù hợp

Voting có thể cải thiện chất lượng nếu các mô hình thành phần mắc lỗi khác nhau và xác suất đủ đáng tin. Nếu mọi mô hình gần như giống nhau, việc cộng thêm thành phần có thể tăng chi phí mà không cải thiện nhiều.

Stacking có thêm chi phí tạo dự đoán out-of-fold khi train và phải chạy nhiều base model khi suy luận. Nó chỉ đáng dùng khi mức cải thiện trên validation/test độc lập đủ bù cho chi phí train, latency, dung lượng và độ phức tạp vận hành.

### 6.4. Phân tích Pareto

Một mô hình bị **trội** (*dominated*) nếu tồn tại mô hình khác có chất lượng không thấp hơn, thời gian train không dài hơn và latency không cao hơn, đồng thời tốt hơn ít nhất một tiêu chí. Các mô hình không bị trội tạo thành tập Pareto.

Ví dụ, mô hình A có average precision 0,91, P95 8 ms; mô hình B có average precision 0,92, P95 35 ms. Nếu SLA cho phép 50 ms và chi phí sai lầm đủ lớn, B có thể đáng chọn. Nếu SLA là 10 ms, A có thể là lựa chọn khả thi hơn. Không thể kết luận chỉ từ chênh lệch chất lượng 0,01.

~~~mermaid
flowchart TD
    A["Đo chất lượng, train time và latency"] --> B["Loại cấu hình vi phạm SLA / ngân sách"]
    B --> C["Tìm các mô hình không bị trội"]
    C --> D["So sánh chi phí sai lầm và độ ổn định"]
    D --> E["Chọn cấu hình phù hợp môi trường triển khai"]
~~~

## 7. Các sai lầm thường gặp khi đo

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Dùng các split khác nhau | Khác biệt dữ liệu làm lệch so sánh | Dùng cùng chỉ số train/test |
| Tuning một mô hình nhiều hơn mô hình khác | Ngân sách tìm kiếm không công bằng | Báo số thử nghiệm và thời gian tuning riêng |
| Đo latency ngay lần gọi đầu | Bao gồm khởi tạo/cache lạnh | Warm-up rồi đo nhiều lần |
| Chỉ báo thời gian trung bình | Che khuất tail latency | Báo P50, P95, có thể thêm P99 |
| So batch latency với single-row latency | Hai chế độ có overhead khác nhau | Đo và ghi rõ cả hai chế độ |
| Chạy mỗi mô hình trên phần cứng khác | Không kiểm soát được môi trường | Dùng cùng máy và cùng giới hạn tài nguyên |
| Không giới hạn số luồng | Mô hình có thể tranh CPU hoặc dùng lõi khác nhau | Ghi rõ cấu hình thread và đo lại theo production |
| Chỉ nhìn accuracy | Có thể bỏ sót lớp hiếm | Dùng metric theo lớp, PR-AUC và chi phí |
| Chọn ngưỡng từ test | Rò rỉ thông tin đánh giá | Chọn ngưỡng trên validation |
| Đo fit một lần | Kết quả có thể nhiễu do tải hệ thống | Lặp lại và báo median/độ dao động |
| Bỏ qua thời gian stacking CV | Đánh giá thấp chi phí huấn luyện | Tính cả fit nội bộ trong thời gian train |
| Chỉ đo model predict | Bỏ qua phần còn lại của API | Đo end-to-end riêng ở môi trường triển khai |

## 8. Chọn mô hình theo ràng buộc sản phẩm

Trước khi chọn, hãy xác định:

- **Mục tiêu chất lượng:** metric chính, mức tối thiểu chấp nhận và chi phí FP/FN.
- **SLA latency:** P95 hoặc P99 tối đa, ở single request hay batch.
- **Ngân sách train:** thời gian retrain, tần suất cập nhật và khả năng chạy song song.
- **Tài nguyên suy luận:** CPU/RAM, số worker, concurrency và kích thước artifact.
- **Yêu cầu giải thích:** cần giải thích feature importance, xác suất hay quyết định từng mẫu ở mức nào.
- **Độ ổn định:** hiệu năng qua nhiều split, seed, nhóm khách hàng và giai đoạn thời gian.

Một cách ra quyết định thực tế:

1. Loại các cấu hình không đạt chất lượng tối thiểu.
2. Loại các cấu hình vi phạm SLA hoặc ngân sách huấn luyện.
3. Trong các cấu hình còn lại, so sánh Pareto giữa chất lượng, train time và latency.
4. Kiểm tra calibration, độ ổn định và lỗi theo nhóm.
5. Chạy benchmark end-to-end trên môi trường gần production.
6. Lưu cấu hình, phiên bản dữ liệu, phiên bản thư viện và kết quả đo để tái lập.

Không nhất thiết phải chọn mô hình có điểm số cao nhất. Mô hình tốt là mô hình đạt chất lượng cần thiết trong giới hạn vận hành và có thể duy trì ổn định.

## 9. Bài tập tự luyện

Hãy giải các bài sau trước khi xem gợi ý tự đối chiếu.

### Bài 1 — Phân biệt các họ ensemble

Một nhóm xây dựng ba hệ thống:

- A huấn luyện 300 cây trên các bootstrap sample và lấy trung bình xác suất.
- B huấn luyện cây nối tiếp, mỗi cây mới tập trung sửa lỗi của tổ hợp trước.
- C huấn luyện Random Forest, Logistic Regression và một mô hình boosting, rồi trung bình xác suất.

a. A thuộc họ nào?

b. B thuộc họ nào?

c. C là cách kết hợp nào?

### Bài 2 — Chọn metric

Một tập dữ liệu có 1% giao dịch gian lận. Mô hình dự đoán tất cả giao dịch là hợp lệ và đạt accuracy 99%.

a. Vì sao accuracy gây hiểu lầm?

b. Nêu ba metric phù hợp hơn để đánh giá lớp gian lận.

c. Nếu xác suất được dùng để xếp hạng giao dịch cần điều tra, metric nào có thể hữu ích?

### Bài 3 — Tính latency và throughput

Một batch 128 mẫu được xử lý trong 16 ms. Một request đơn lẻ có P50 2 ms và P95 5 ms.

a. Throughput batch là bao nhiêu mẫu/giây?

b. Chi phí trung bình trên mỗi mẫu của batch là bao nhiêu ms?

c. Vì sao không thể kết luận latency của một request là 0,125 ms?

### Bài 4 — Đọc trade-off

Hai mô hình có kết quả:

| Mô hình | Average precision | Train time | P95 latency |
| --- | ---: | ---: | ---: |
| A | 0,90 | 40 giây | 8 ms |
| B | 0,93 | 180 giây | 30 ms |

SLA P95 tối đa là 20 ms.

a. Mô hình nào vi phạm SLA?

b. Mô hình nào khả thi nếu chỉ xét các ràng buộc đã cho?

c. Nếu SLA tăng lên 40 ms, cần thêm thông tin gì trước khi chọn B?

### Bài 5 — Stacking có chi phí ở đâu?

Một StackingClassifier có ba base estimator và dùng 3-fold cross-validation để tạo dự đoán out-of-fold.

a. Vì sao thời gian train có thể cao hơn fit một mô hình cơ sở?

b. Khi inference cần chạy những thành phần nào?

c. Khi nào stacking không đáng dùng?

### Bài 6 — Thiết kế benchmark

Bạn cần chọn ensemble cho API dự đoán từng giao dịch, SLA P95 dưới 15 ms và retrain mỗi ngày.

a. Nêu ít nhất năm yếu tố cần cố định hoặc ghi lại khi benchmark.

b. Thiết kế phép đo latency phù hợp.

c. Nêu cách chọn mô hình nếu có một mô hình chính xác nhất nhưng vi phạm SLA.

### Gợi ý tự đối chiếu

**Bài 1.** a. Bagging/Random Forest nếu A có ngẫu nhiên đặc trưng khi chia nút; nếu chỉ bootstrap và cây nền thì là bagging. b. Boosting. c. Soft voting.

**Bài 2.** a. Mô hình không nhận diện được mẫu gian lận nào nhưng accuracy vẫn bằng tỷ lệ lớp đa số. b. Recall, precision, F1 hoặc balanced accuracy. c. Average precision/PR-AUC hoặc ROC-AUC; với lớp hiếm, PR-AUC thường phản ánh precision-recall rõ hơn.

**Bài 3.** a. \(128/0,016=8.000\) mẫu/giây. b. \(16/128=0,125\) ms/mẫu khi chạy batch. c. Batch tận dụng vectorization và chia sẻ overhead; request đơn lẻ có phân phối latency riêng, ở đây P50 2 ms và P95 5 ms.

**Bài 4.** a. B vì P95 30 ms lớn hơn 20 ms. b. A là mô hình duy nhất đạt SLA. c. Kiểm tra train time có phù hợp ngân sách, độ ổn định, calibration, chi phí sai lầm, tài nguyên và benchmark end-to-end trước khi chọn.

**Bài 5.** a. Stacking cần tạo dự đoán out-of-fold qua nhiều fold rồi fit lại base estimators và meta-model. b. Chạy các base estimator để tạo đầu vào, sau đó chạy meta-model. c. Khi cải thiện chất lượng nhỏ hoặc không ổn định, trong khi latency, train time, dung lượng hay độ phức tạp vận hành tăng quá mức.

**Bài 6.** a. Cùng dữ liệu/split, CPU/RAM, số luồng, phiên bản thư viện, số lần lặp, warm-up, batch size và metric. b. Đo single-row latency sau warm-up trên nhiều mẫu và nhiều lượt; báo P50/P95/P99, đồng thời đo end-to-end API. c. Loại cấu hình vi phạm SLA; chọn mô hình tốt nhất trong tập cấu hình đạt cả chất lượng tối thiểu và giới hạn latency, hoặc tối ưu lại cấu hình.

## Tổng kết

So sánh ensemble cần nhìn đồng thời chất lượng dự đoán, thời gian train và latency. Bagging/Random Forest/Extra Trees có thể song song hóa nhiều cây; boosting xây dựng mô hình tuần tự; voting chạy nhiều mô hình để kết hợp xác suất; stacking thêm chi phí cross-validation và một tầng meta-model. Benchmark công bằng phải dùng cùng dữ liệu, split, đặc trưng, phần cứng và ngân sách tuning. Hãy báo metric phù hợp với mục tiêu, median thời gian fit, P50/P95 latency cho single request, batch latency và throughput. Cuối cùng, chọn trong các cấu hình đạt SLA và ngân sách, xem xét Pareto, calibration, độ ổn định và chi phí sai lầm thay vì chỉ lấy mô hình có một điểm số cao nhất.
