
# Lưu metric theo fold, seed, nhóm dữ liệu và phiên bản mô hình

Một kết quả học máy chỉ có thể kiểm chứng và tái lập khi ta biết nó được tạo ra từ dữ liệu nào, cách chia tập nào, seed nào, pipeline nào và phiên bản mô hình nào. Chỉ lưu một dòng như “F1 = 0,84” là chưa đủ: con số đó không cho biết nó đến từ fold nào, có phải kết quả trung bình của nhiều lần chạy hay không, lớp nào được xem là positive, hoặc nhóm dữ liệu nào đang được đánh giá.

Trong cross-validation, mỗi fold dùng một tập train và validation khác nhau. Nếu lặp lại với nhiều seed, kết quả lại thay đổi do cách chia mẫu và các thành phần ngẫu nhiên trong thuật toán. Nếu dữ liệu có nhóm như khách hàng, bệnh nhân, thiết bị hoặc cửa hàng, cách chia theo nhóm còn quyết định liệu đánh giá có phản ánh đúng kịch bản triển khai hay không. Phiên bản mô hình cũng phải được gắn với metric: cùng một tên mô hình có thể chỉ nhiều cấu hình, checkpoint hoặc pipeline khác nhau.

Bài học thuộc chương **Tái lập thực nghiệm** của module **AI_MACHINE_LEARNING**. Ta sẽ thiết kế cách ghi metric ở cấp fold và cấp run, quản lý seed và group split, gắn kết quả với phiên bản dữ liệu/mô hình/mã nguồn, tổng hợp metric đúng cách và xây dựng một bản ghi đủ thông tin để người khác có thể lần lại kết quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao phải lưu metric riêng cho từng fold và từng seed.
2. Thiết kế một schema bản ghi thực nghiệm có định danh run, fold, split, seed và model version.
3. Ghi lại thông tin nhóm dữ liệu mà vẫn bảo vệ dữ liệu nhạy cảm.
4. Quản lý phiên bản dataset, feature schema, pipeline, tham số và mã nguồn.
5. Phân biệt metric từng fold, metric gộp từ out-of-fold predictions và metric trung bình qua nhiều seed.
6. Báo cáo biến động giữa các fold/seed mà không diễn giải sai độ bất định.
7. Tạo bản ghi JSONL/CSV có thể đọc lại và so sánh.
8. Xây dựng quy trình tái lập, kiểm tra và audit kết quả thực nghiệm.

## 1. Vì sao phải lưu metric ở cấp fold?

### 1.1. Một điểm số trung bình che khuất khác biệt

Giả sử mô hình được đánh giá bằng Stratified 5-fold cross-validation. Năm fold có F1 lần lượt là:

\[
0.82,\;0.79,\;0.85,\;0.68,\;0.84.
\]

Trung bình là:

\[
\bar M=\frac{1}{5}\sum_{k=1}^{5}M_k=0.796.
\]

Nếu chỉ lưu 0,796, ta không thấy fold thứ tư thấp hơn đáng kể. Điều đó có thể do fold này chứa nhóm dữ liệu khó, prevalence khác biệt, một số trường hợp hiếm hoặc biến động lấy mẫu. Lưu metric theo fold giúp phát hiện những khác biệt đó và hỗ trợ phân tích lỗi.

### 1.2. Metric từng fold cho phép truy vết

Mỗi metric phải gắn với:

- Fold index và định danh split.
- Số mẫu train/validation và số mẫu mỗi lớp.
- Metric name, giá trị và cấu hình tính.
- Seed dùng để tạo split và seed của estimator nếu có.
- Nhóm dữ liệu hoặc quy tắc group split.
- Phiên bản dữ liệu, feature schema và mô hình.

Khi phát hiện một fold bất thường, các thông tin này cho phép xác định nó chứa những nhóm hoặc giai đoạn nào, và có thể dựng lại chính xác split đó.

### 1.3. Không chỉ lưu metric cuối cùng

Đối với bài toán phân loại, nên lưu các thành phần cần thiết để diễn giải metric:

- Confusion matrix hoặc TP, FP, TN, FN tại threshold đã định.
- Support của từng lớp và prevalence.
- Threshold, positive label và quy tắc average.
- Precision, recall, F1 hoặc F-beta theo lớp.
- ROC-AUC và Average Precision nếu có score liên tục.

Đối với hồi quy, lưu MAE, RMSE, R² và số quan sát; với dự báo theo thời gian, cần lưu horizon, khoảng đánh giá và đơn vị dự báo. Chỉ lưu metric tổng hợp có thể làm mất thông tin cần thiết để kiểm tra cách tính.

## 2. Các cấp độ của một thực nghiệm

Nên phân biệt ba cấp:

| Cấp | Ý nghĩa | Ví dụ định danh |
| --- | --- | --- |
| Experiment | Một câu hỏi/thử nghiệm có mục tiêu và quy trình chung | So sánh logistic regression với random forest trên dataset v3 |
| Run | Một lần chạy hoàn chỉnh với cấu hình, seed và phiên bản cụ thể | Run 2026-12-15, seed 42, model version rf-17 |
| Fold record | Một kết quả trên một split cụ thể trong run | Run X, fold 3, split hash abc123 |

Một experiment có thể có nhiều run. Một run cross-validation có nhiều fold records. Nếu lặp nhiều seed, mỗi seed thường là một run riêng; mỗi run lại có các fold riêng.

Sơ đồ quan hệ:

~~~mermaid
flowchart TD
    E["Experiment"] --> R1["Run: seed 17"]
    E --> R2["Run: seed 42"]
    R1 --> F11["Fold 1"]
    R1 --> F12["Fold 2"]
    R1 --> F13["Fold tiếp theo"]
    R2 --> F21["Fold 1"]
    R2 --> F22["Fold 2"]
    R2 --> F23["Fold tiếp theo"]
    F11 --> M1["Metric + support + split metadata"]
    F21 --> M2["Metric + support + split metadata"]
~~~

Không nên dùng một tên file hoặc một số run làm định danh cho nhiều cấu hình khác nhau. Khi thay đổi dữ liệu, seed, feature engineering hoặc tham số mô hình, cần tạo run mới hoặc version mới có thể phân biệt.

## 3. Schema tối thiểu cho bản ghi metric

### 3.1. Trường định danh và cấu hình

Một bản ghi fold nên có tối thiểu:

| Trường | Mô tả |
| --- | --- |
| experiment_id | Mã câu hỏi/thử nghiệm tổng thể. |
| run_id | Mã duy nhất của lần chạy. |
| fold_id | Chỉ số hoặc tên fold trong run. |
| split_id | Mã/hash của danh sách mẫu train/validation hoặc split artifact. |
| seed | Seed điều khiển split hoặc thành phần ngẫu nhiên tương ứng. |
| split_strategy | StratifiedKFold, GroupKFold, TimeSeriesSplit |
| dataset_version | Phiên bản hoặc snapshot dữ liệu. |
| feature_schema_version | Phiên bản tên, thứ tự, kiểu và quy tắc tạo đặc trưng. |
| model_name | Họ mô hình, ví dụ LogisticRegression. |
| model_version | Phiên bản cấu hình/checkpoint/pipeline. |
| code_version | Git commit hoặc mã phát hành của mã nguồn. |
| environment_id | Phiên bản runtime và thư viện. |

### 3.2. Trường metric và support

Mỗi fold record cần chứa metric cùng ngữ cảnh:

- metric_name và metric_value.
- metric_config: positive label, average, threshold, multi-class strategy hoặc multi-output setting.
- n_train, n_valid, n_positive, n_negative.
- class_support: số mẫu theo từng lớp.
- group_count: số nhóm trong train/validation nếu split theo group.
- time_start và time_end nếu validation theo thời gian.
- confusion_matrix hoặc các thành phần metric có thể kiểm tra lại.

Không nên nhét nhiều metric không cùng đơn vị vào một trường chung. Có thể lưu dạng object theo tên metric hoặc lưu mỗi metric thành một record riêng có cùng run_id/fold_id.

### 3.3. Ví dụ một fold record

~~~json
{
  "experiment_id": "imbalance-baseline-compare",
  "run_id": "run-20261215-seed42",
  "fold_id": 3,
  "split_id": "sha256:8f2c91d0a7e4",
  "seed": {
    "split": 42,
    "estimator": 17
  },
  "split_strategy": "StratifiedGroupKFold",
  "dataset_version": "transactions-2026-11-snapshot",
  "feature_schema_version": "features-v5",
  "model_name": "RandomForestClassifier",
  "model_version": "rf-depth8-v2",
  "code_version": "git:4a92c1d",
  "environment_id": "python-3.12-sklearn-1.6",
  "metrics": {
    "average_precision": 0.731,
    "roc_auc": 0.914,
    "precision_at_threshold": 0.68,
    "recall_at_threshold": 0.72
  },
  "metric_config": {
    "positive_label": 1,
    "threshold": 0.35
  },
  "n_train": 8200,
  "n_valid": 2050,
  "class_support": {
    "negative": 1988,
    "positive": 62
  },
  "group_count": {
    "train": 1460,
    "valid": 365
  }
}
~~~

Các giá trị trên chỉ là dữ liệu minh họa. Trong hệ thống thật, split_id nên trỏ đến artifact có thể truy xuất hoặc hash được tính từ định danh mẫu đã chuẩn hóa; không cần ghi danh sách định danh cá nhân trực tiếp vào log metric.

## 4. Lưu seed đúng cách

### 4.1. Một run có thể có nhiều nguồn ngẫu nhiên

Chỉ ghi một trường seed chung đôi khi chưa đủ. Một pipeline có thể có nhiều nguồn ngẫu nhiên:

- Seed dùng để chia train/validation/test.
- Seed dùng để khởi tạo estimator.
- Seed dùng cho random undersampling hoặc oversampling.
- Seed dùng cho tìm kiếm hyperparameter hoặc sampling trial.
- Seed dùng cho augmentation hoặc thuật toán tối ưu ngẫu nhiên.

Nếu tất cả dùng cùng một seed, vẫn cần biết seed đó được truyền đến thành phần nào. Nếu mỗi thành phần dùng seed riêng, lưu chúng theo tên để có thể tái lập.

### 4.2. Quản lý seed trong Python

~~~python
import random
import numpy as np
from sklearn.model_selection import StratifiedKFold
from sklearn.ensemble import RandomForestClassifier

split_seed = 42
model_seed = 17
sampler_seed = 29

random.seed(split_seed)
np.random.seed(split_seed)

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=split_seed,
)

model = RandomForestClassifier(
    n_estimators=300,
    random_state=model_seed,
)
~~~

Trong ví dụ, seed của splitter và estimator được tách riêng. Nếu pipeline có sampler, truyền sampler_seed vào tham số random_state của sampler. Không giả định gọi random.seed một lần sẽ kiểm soát mọi thư viện hoặc mọi thành phần.

### 4.3. Seed không đảm bảo tái lập tuyệt đối

Seed là điều kiện cần trong nhiều quy trình ngẫu nhiên, nhưng chưa đủ. Kết quả có thể còn phụ thuộc:

- Phiên bản thư viện và thuật toán.
- Thứ tự dữ liệu đầu vào.
- Số luồng CPU và thứ tự phép tính song song.
- GPU, driver, CUDA/cuDNN và kernel được chọn.
- Các phép toán số thực và phần cứng.
- Mức hỗ trợ deterministic của thuật toán.

Vì vậy, cần lưu cả seed lẫn môi trường chạy. Khi thuật toán không deterministic hoàn toàn, nên định nghĩa mức tái lập chấp nhận được, ví dụ cùng split và metric sai khác không vượt dung sai đã nêu.

## 5. Lưu thông tin nhóm dữ liệu và split

### 5.1. Vì sao phải lưu group?

Với dữ liệu có nhiều bản ghi trên cùng khách hàng, bệnh nhân, thiết bị hoặc cửa hàng, các bản ghi trong một nhóm thường tương quan. Nếu mục tiêu là dự đoán trên nhóm mới, toàn bộ dữ liệu của một group phải nằm trong cùng partition. Nếu mục tiêu là dự đoán tương lai của cùng group đã biết, thiết kế split có thể khác.

Chỉ ghi split_strategy="GroupKFold" chưa đủ. Cần ghi:

- Tên cột hoặc quy tắc xác định group.
- Số group trong train và validation.
- Chính sách xử lý group mới hoặc group chưa từng xuất hiện.
- Có cho phép cùng group xuất hiện qua nhiều thời điểm hay không.
- Hash hoặc artifact của split để tái tạo đúng danh sách mẫu.

### 5.2. Không ghi dữ liệu nhận dạng nhạy cảm vào log

Group ID có thể chứa thông tin nhận dạng cá nhân hoặc thông tin nghiệp vụ nhạy cảm. Metric record thường chỉ cần group count, group split policy và một split artifact được kiểm soát quyền truy cập.

Nếu cần truy vết từng group để debug, dùng ID giả danh hoặc hash theo chính sách bảo mật của tổ chức. Không đưa tên, email, số điện thoại, mã bệnh nhân hoặc dữ liệu nhạy cảm vào log thông thường.

### 5.3. Split manifest

Một split manifest có thể lưu:

- Run ID và fold ID.
- Phiên bản dataset.
- Hash danh sách sample key thuộc train/validation.
- Split strategy, seed và tham số splitter.
- Group/time boundary nếu có.
- Số lượng mẫu và class support.

Manifest cho phép dựng lại split mà không phải lưu lặp toàn bộ dữ liệu trong mỗi record. Nếu sample key nhạy cảm, lưu manifest trong kho có kiểm soát truy cập và chỉ đưa hash/reference vào metric store.

## 6. Gắn metric với phiên bản mô hình và dữ liệu

### 6.1. Model version phải mô tả đúng thứ được đánh giá

Một model version không chỉ là tên thuật toán. Nên gắn với:

- Loại estimator và phiên bản thư viện.
- Hyperparameters đầy đủ.
- Trạng thái fit và artifact/checkpoint.
- Pipeline tiền xử lý và thứ tự các bước.
- Feature names, thứ tự cột và schema.
- Class mapping hoặc label encoder.
- Threshold hoặc calibration object nếu được dùng trong dự đoán cuối.

Hai model có cùng tên RandomForestClassifier nhưng khác max_depth, class_weight, random_state hoặc feature schema là hai cấu hình khác nhau.

### 6.2. Dataset version và feature version

Dataset version nên trỏ đến snapshot bất biến hoặc nguồn dữ liệu có thể tái tạo. Cần ghi:

- Data source và thời điểm snapshot.
- Bộ lọc, quy tắc loại trùng và chính sách missing values.
- Label definition và khoảng thời gian tạo nhãn.
- Feature schema/version.
- Quy tắc xử lý dữ liệu đến muộn hoặc thay đổi.
- Hash hoặc ID của snapshot.

Không dùng một tên như "latest" làm định danh duy nhất vì dữ liệu có thể thay đổi sau khi chạy. Nếu dữ liệu được cập nhật, tạo version mới và ghi lại ngày/giờ hoặc snapshot ID.

### 6.3. Code version và environment

Để tái lập, ghi git commit hoặc release tag, trạng thái working tree và dependency lockfile. Nếu có thay đổi chưa commit, lưu patch hoặc mã nguồn đã đóng gói theo quy trình nội bộ; một commit hash không mô tả các chỉnh sửa chưa commit.

Environment nên ghi:

- Python hoặc runtime version.
- Phiên bản thư viện học máy và xử lý dữ liệu.
- OS/container image.
- CPU/GPU và driver nếu có ảnh hưởng.
- Dependency lockfile hoặc container digest.

## 7. Tổng hợp metric qua fold và seed

### 7.1. Lưu từng fold trước khi tính trung bình

Mỗi fold phải được ghi thành một record độc lập. Sau đó mới tạo summary ở cấp run. Không chỉ lưu summary rồi xóa kết quả fold, vì khi metric thay đổi hoặc phát hiện một fold bất thường sẽ không thể truy lại nguyên nhân.

Với metric \(M_k\) trên fold \(k\), trung bình không trọng số là:

\[
\bar M_{\text{fold}}=\frac{1}{K}\sum_{k=1}^{K}M_k.
\]

Độ lệch chuẩn mô tả mức phân tán giữa các fold:

\[
s_{\text{fold}}=
\sqrt{\frac{1}{K-1}\sum_{k=1}^{K}(M_k-\bar M_{\text{fold}})^2}.
\]

Hãy ghi cả các giá trị fold, mean và standard deviation. Có thể bổ sung min/max hoặc phân vị để nhìn thấy độ phân tán.

### 7.2. Mean fold không phải lúc nào cũng bằng metric trên toàn bộ out-of-fold predictions

Một cách tổng hợp khác là ghép các dự đoán validation của mọi fold thành một tập out-of-fold (OOF), rồi tính metric một lần trên tất cả dự đoán:

\[
M_{\text{OOF}}=M(y_{\text{OOF}},\hat y_{\text{OOF}}).
\]

Với accuracy, nếu các fold có kích thước khác nhau, accuracy OOF tương đương trung bình accuracy có trọng số theo số mẫu fold; nó có thể khác mean không trọng số. Với F1, AUC, AP và nhiều metric phi tuyến khác, metric tính trên OOF predictions thường không bằng trung bình metric từng fold.

Hai cách trả lời hai câu hỏi khác nhau:

- Mean fold: hiệu năng trung bình trên các split/fold.
- OOF metric: hiệu năng khi ghép các dự đoán ngoài fold của các quan sát.

Khi báo cáo, ghi rõ cách tổng hợp. Không gọi cả hai là “cross-validation score” mà không nêu định nghĩa.

### 7.3. Support và trọng số

Nếu fold có số mẫu validation khác nhau, mean không trọng số cho mỗi fold vai trò như nhau. Mean có trọng số theo số mẫu:

\[
\bar M_{\text{weighted}}=
\frac{\sum_{k=1}^{K}n_kM_k}{\sum_{k=1}^{K}n_k}.
\]

Trọng số theo số mẫu phù hợp với một số metric có thể tổng hợp theo quan sát, nhưng không phải phép thay thế tổng quát cho OOF metric. Với F1 hoặc AUC, nên tính OOF metric nếu muốn metric trên toàn bộ quan sát, đồng thời giữ metric fold để kiểm tra độ biến động.

### 7.4. Lưu metric theo lớp

Với dữ liệu mất cân bằng hoặc nhiều lớp, ghi:

- Metric theo từng class label.
- Macro, weighted hoặc micro average.
- Support của mỗi lớp.
- Positive label với bài toán nhị phân.
- Quy tắc xử lý lớp không xuất hiện trong một fold.

Nếu validation fold không có mẫu của một lớp, một số metric như ROC-AUC cho lớp đó không xác định. Không âm thầm thay bằng 0 hoặc bỏ qua mà không ghi chú. Cần chọn số fold và chiến lược chia phù hợp với số mẫu hiếm.

## 8. Repeated cross-validation và nhiều seed

### 8.1. Vì sao lặp nhiều seed?

Một lần chia dữ liệu có thể may mắn hoặc bất lợi. Repeated cross-validation chạy nhiều lần với các seed khác nhau giúp quan sát độ nhạy của kết quả trước cách chia mẫu.

Ví dụ, 5-fold CV lặp với 3 seed tạo 15 fold records. Mỗi record phải gắn cả `repeat_id`, `seed` và `fold_id`; chỉ ghi fold 1 đến 5 sẽ không phân biệt được fold 1 của lần lặp nào.

### 8.2. Cấu trúc định danh

Một quy ước dễ đọc:

- experiment_id: câu hỏi thực nghiệm.
- run_id: một seed/cấu hình cụ thể.
- repeat_id: lần lặp cross-validation.
- fold_id: fold bên trong lần lặp.
- split_id: fingerprint của train/validation indices.

Ví dụ:

~~~text
experiment_id = model-comparison-v2
run_id        = rf-v2-seed-42
repeat_id     = 2
fold_id       = 4
split_id      = sha256:8f2c91d0a7e4
~~~

Không dùng cùng run_id cho các seed khác nhau hoặc cho model version khác nhau nếu chúng là các lần chạy độc lập.

### 8.3. Không coi mọi fold là quan sát độc lập

Các fold trong một lần cross-validation có tập train chồng lấn; các lần lặp cũng thường dùng lại cùng dataset. Vì vậy, standard deviation giữa fold là mô tả độ biến động của quy trình chia dữ liệu, không tự động là standard error của một mẫu gồm \(K\) quan sát độc lập.

Không nên lấy số fold làm cỡ mẫu độc lập để lập khoảng tin cậy hoặc kiểm định t thông thường mà bỏ qua phụ thuộc giữa các fold. Khi cần suy luận thống kê, phải dùng phương pháp phù hợp với thiết kế CV hoặc đánh giá trên một test set độc lập và so sánh ghép cặp đúng cách.

### 8.4. Seed của split và seed của mô hình cần tách biệt

Nếu đổi seed split, tập mẫu train/validation thay đổi. Nếu đổi seed estimator nhưng giữ split, dữ liệu đánh giá giống nhau nhưng thuật toán khởi tạo/ngẫu nhiên thay đổi. Hai nguồn biến động này cần được phân tích riêng:

1. Cố định split seed, lặp estimator seed để đo biến động do thuật toán.
2. Cố định estimator seed policy, thay split seed để đo biến động do cách chia.
3. Nếu cần, chạy ma trận kết hợp nhiều split seed và estimator seed; ghi đầy đủ hai seed trong từng record.

## 9. Lưu metric và artifact bằng JSONL

### 9.1. Vì sao JSONL phù hợp?

JSONL lưu mỗi record trên một dòng, thuận tiện ghi nối tiếp khi từng fold hoàn thành. Có thể đọc bằng Python, đưa vào database hoặc phân tích bằng công cụ log. Mỗi dòng nên là một record hoàn chỉnh, có schema version để sau này thay đổi cấu trúc vẫn phân biệt được.

### 9.2. Ví dụ ghi fold records

~~~python
import json
from pathlib import Path
from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    precision_score,
    recall_score,
    f1_score,
)

records_path = Path("artifacts/fold_metrics.jsonl")
records_path.parent.mkdir(parents=True, exist_ok=True)


def write_fold_record(record):
    with records_path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")


def evaluate_fold(
    y_true,
    y_score,
    y_pred,
    metadata,
):
    record = {
        "schema_version": "1.0",
        **metadata,
        "n_valid": int(len(y_true)),
        "positive_support": int((y_true == 1).sum()),
        "negative_support": int((y_true == 0).sum()),
        "metrics": {
            "average_precision": float(
                average_precision_score(y_true, y_score)
            ),
            "roc_auc": float(roc_auc_score(y_true, y_score)),
            "precision": float(
                precision_score(y_true, y_pred, zero_division=0)
            ),
            "recall": float(
                recall_score(y_true, y_pred, zero_division=0)
            ),
            "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        },
    }
    write_fold_record(record)
    return record
~~~

Trong thực tế, `metadata` phải chứa run_id, fold_id, split_id, các seed, dataset_version, model_version, code_version, split_strategy và metric_config. Ví dụ này minh họa cách lưu một record; cần bổ sung các trường bắt buộc trước khi dùng trong pipeline chính thức.

### 9.3. Ghi record cho từng fold

~~~python
from sklearn.base import clone
from sklearn.model_selection import StratifiedKFold

split_seed = 42
model_seed = 17
cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=split_seed,
)

for fold_id, (train_idx, valid_idx) in enumerate(
    cv.split(X_train, y_train),
    start=1,
):
    fold_model = clone(base_pipeline)
    fold_model.set_params(classifier__random_state=model_seed)
    fold_model.fit(X_train[train_idx], y_train[train_idx])

    y_score = fold_model.predict_proba(X_train[valid_idx])[:, 1]
    threshold = 0.35
    y_pred = (y_score >= threshold).astype(int)

    metadata = {
        "experiment_id": "baseline-vs-candidate",
        "run_id": "candidate-seed42",
        "fold_id": fold_id,
        "split_id": split_fingerprints[fold_id],
        "seed": {
            "split": split_seed,
            "estimator": model_seed,
        },
        "split_strategy": "StratifiedKFold",
        "dataset_version": "dataset-snapshot-2026-11",
        "feature_schema_version": "features-v5",
        "model_version": "candidate-v3",
        "code_version": "git:4a92c1d",
        "metric_config": {
            "positive_label": 1,
            "threshold": threshold,
        },
    }
    evaluate_fold(
        y_true=y_train[valid_idx],
        y_score=y_score,
        y_pred=y_pred,
        metadata=metadata,
    )
~~~

Đây là khung minh họa: `base_pipeline` phải là pipeline hoàn chỉnh; `split_fingerprints` phải được tạo từ đúng indices của mỗi fold và được lưu cùng manifest. Với pandas DataFrame, dùng `.iloc` để chọn theo vị trí; không dùng cú pháp indexing của NumPy nếu đối tượng không hỗ trợ.

### 9.4. Không lưu quá nhiều dữ liệu thô

Metric log không cần chứa toàn bộ feature values hoặc thông tin cá nhân. Nếu cần lưu dự đoán để tính lại metric:

- Lưu sample key giả danh hoặc hash.
- Lưu y_true, score và fold_id trong artifact được kiểm soát quyền truy cập.
- Không ghi PII vào log text hoặc hệ thống tracking mở rộng.
- Gắn artifact với run_id và dataset_version.
- Áp dụng retention policy và quyền truy cập phù hợp.

## 10. Lưu model artifact và model version

### 10.1. Metric record phải trỏ được đến artifact

Một run có thể lưu:

- Model artifact hoặc checkpoint.
- Pipeline đã fit.
- Config/parameters.
- Feature schema và class mapping.
- Prediction artifact nếu cần audit metric.
- Split manifest.
- Environment/dependency lock.
- Report tổng hợp.

Các artifact cần được đặt tên hoặc gắn metadata theo run_id và model_version. Tránh ghi đè file chung như `model.pkl` sau mỗi lần chạy.

### 10.2. Ví dụ lưu pipeline cùng manifest

~~~python
import json
import joblib
from pathlib import Path

run_dir = Path("artifacts") / "candidate-seed42"
run_dir.mkdir(parents=True, exist_ok=True)

joblib.dump(best_pipeline, run_dir / "pipeline.joblib")

manifest = {
    "run_id": "candidate-seed42",
    "model_version": "candidate-v3",
    "dataset_version": "dataset-snapshot-2026-11",
    "feature_schema_version": "features-v5",
    "code_version": "git:4a92c1d",
    "environment_file": "requirements.lock",
    "artifact": "pipeline.joblib",
}

(run_dir / "manifest.json").write_text(
    json.dumps(manifest, indent=2),
    encoding="utf-8",
)
~~~

Chỉ lưu artifact sau khi xác định chính xác đối tượng cần tái sử dụng. Nếu dùng pipeline chưa fit, nó không chứa trạng thái học. Nếu model được fit lại trên toàn bộ training set sau cross-validation, phải ghi rõ đó là final refit artifact; nó không phải một fold model.

## 11. Môi trường chạy và tính deterministic

### 11.1. Dependency lock

Ghi phiên bản trực tiếp của các thư viện chính là cần thiết nhưng có thể chưa đủ để tái lập toàn bộ môi trường. Một dependency có thể kéo theo nhiều dependency con; nếu các phiên bản con thay đổi, kết quả hoặc hành vi API có thể khác.

Nên lưu một trong các dạng sau:

- Lockfile đầy đủ của công cụ quản lý môi trường.
- Container image digest đã cố định.
- Environment specification có phiên bản runtime và dependency.

Không chỉ lưu một lệnh cài đặt không khóa phiên bản nếu mục tiêu là tái tạo cùng môi trường sau nhiều tháng.

### 11.2. Deterministic execution

Một số thuật toán có thể hỗ trợ chế độ deterministic; một số phép tính song song hoặc GPU có thể không đảm bảo kết quả bit-for-bit giống nhau. Nên ghi:

- Cờ deterministic đã bật hay chưa.
- Số thread/worker.
- Thiết bị và driver.
- Thư viện toán học hoặc backend liên quan.
- Dung sai chấp nhận khi so sánh kết quả tái chạy.

Nếu không thể đảm bảo deterministic tuyệt đối, hãy mô tả rõ mức tái lập: cùng split và cấu hình có thể cho metric nằm trong một khoảng dung sai đã xác định.

### 11.3. Kiểm tra tái lập

Một kiểm tra đơn giản:

1. Dùng cùng dataset snapshot, code commit, environment và seed.
2. Chạy lại pipeline từ đầu.
3. So sánh split fingerprint, model parameters và artifact metadata.
4. So sánh metric từng fold và metric tổng hợp.
5. Nếu khác nhau, xác định nguồn: dữ liệu, thứ tự mẫu, seed, thư viện, phần cứng hay nondeterministic operation.

Không chỉ so sánh một metric cuối cùng. Hai lần chạy có thể cho mean gần giống nhau nhưng khác fold assignments hoặc khác lỗi ở từng nhóm.

## 12. Dùng experiment tracker và registry

### 12.1. Khi nào cần công cụ tracking?

Khi số run ít, JSONL và thư mục artifact có cấu trúc có thể đủ. Khi có nhiều mô hình, seed, nhóm dữ liệu và người thực hiện, một experiment tracker giúp:

- Gom metrics theo experiment/run/fold.
- Lưu parameters và tags.
- Đính kèm artifact và manifest.
- So sánh run theo dataset/model/code version.
- Tìm lại kết quả theo thời gian.

Các công cụ tracking thường dùng gồm MLflow, Weights & Biases hoặc hệ thống nội bộ. Chọn công cụ theo chính sách dữ liệu, quyền truy cập, khả năng lưu artifact và yêu cầu audit.

### 12.2. Quy ước đặt tên và tags

Đặt tên có cấu trúc, ví dụ:

~~~text
experiment: fraud-detection-baseline
run: rf-v3-split42-model17
tags:
  dataset: transactions-v6
  feature_schema: features-v5
  model_version: rf-v3
  split_strategy: stratified-group-5fold
  code_commit: 4a92c1d
~~~

Không đưa PII, token truy cập, mật khẩu hoặc thông tin bí mật vào tên run, tag hay log. Các tags phải hỗ trợ truy vết chứ không trở thành nơi lưu dữ liệu nhạy cảm.

### 12.3. Model registry

Model registry có thể quản lý phiên bản model artifact, trạng thái phê duyệt và môi trường triển khai. Một metric record nên tham chiếu đến model version cụ thể trong registry nếu có.

Không đồng nhất:

- Run: một lần thực nghiệm.
- Model artifact: file/pipeline được tạo từ run.
- Model version: một phiên bản được đăng ký.
- Deployment version: phiên bản đang được phục vụ trong hệ thống.

Một run có thể sinh nhiều artifact; một artifact có thể được đăng ký thành model version; model version được triển khai có thể mang cấu hình serving riêng. Cần lưu các quan hệ này rõ ràng.

## 13. Mẫu báo cáo tái lập thực nghiệm

Một báo cáo đủ thông tin có thể theo cấu trúc:

### 13.1. Mục tiêu và thiết kế

- **Experiment ID:** mã thử nghiệm.
- **Câu hỏi:** mô hình hoặc phương pháp nào đang được so sánh?
- **Dataset version:** snapshot, thời điểm và hash/reference.
- **Feature schema:** phiên bản đặc trưng và label definition.
- **Split strategy:** phương pháp, số fold, group/time policy.
- **Seeds:** seed split, estimator, sampler và các thành phần ngẫu nhiên.
- **Model version:** estimator, parameters, pipeline và threshold.
- **Code/environment:** commit, lockfile/container, runtime và phần cứng.

### 13.2. Bảng metric theo fold

| Run | Fold | Seed split | Seed model | N validation | Positive support | AP | ROC-AUC | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| run-A | 1 | 42 | 17 | 1000 | 80 | 0.410 | 0.820 | 0.460 |
| run-A | 2 | 42 | 17 | 1000 | 80 | 0.440 | 0.840 | 0.480 |
| run-A | 3 | 42 | 17 | 1000 | 80 | 0.390 | 0.810 | 0.450 |
| run-A | 4 | 42 | 17 | 1000 | 80 | 0.430 | 0.830 | 0.470 |
| run-A | 5 | 42 | 17 | 1000 | 80 | 0.420 | 0.820 | 0.460 |

**Ví dụ tổng hợp (synthetic):** Toàn bộ số liệu trong cả hai bảng này được tạo giả lập để minh họa, không phải kết quả của một thực nghiệm đã chạy. Mỗi fold có 1.000 mẫu validation và 80 mẫu positive. `Std fold` dùng độ lệch chuẩn tổng thể (`ddof=0`) trên năm fold. Trong báo cáo thực tế, điền các trường fold từ metric đã lưu cho từng fold và trường `OOF metric` từ các dự đoán out-of-fold đã lưu; không thay thế bằng số liệu giả định.

### 13.3. Bảng summary theo run

| Run | Dataset | Model version | Split strategy | Metric | Mean fold | Std fold | OOF metric |
| --- | --- | --- | --- | --- | ---: | ---: | ---: |
| run-A | v6 | rf-v3 | StratifiedGroupKFold | AP | 0.4180 | 0.0172 | 0.4160 |
| run-A | v6 | rf-v3 | StratifiedGroupKFold | ROC-AUC | 0.8240 | 0.0102 | 0.8230 |
| run-A | v6 | rf-v3 | StratifiedGroupKFold | F1 | 0.4640 | 0.0102 | 0.4630 |

Ghi rõ summary được tính từ các fold metric hay từ OOF predictions. Nếu có nhiều seed, tạo summary cấp experiment từ các run nhưng không gộp mất run-level metrics.

### 13.4. Kết luận và giới hạn

Kết luận nên nêu:

1. Model version nào được đánh giá.
2. Dataset/split và số fold/seed đã dùng.
3. Metric từng fold và cách tổng hợp.
4. Mức biến động giữa fold/seed.
5. Các nhóm hoặc giai đoạn có kết quả khác biệt.
6. Môi trường và khả năng tái lập.
7. Artifact/manifest nào cho phép dựng lại kết quả.

## 14. Quy trình tái lập từ đầu đến cuối

~~~mermaid
flowchart TD
    A["Khóa dataset snapshot và feature schema"] --> B["Ghi experiment config"]
    B --> C["Tạo split manifest theo seed/group/time"]
    C --> D["Fit pipeline riêng trên từng fold"]
    D --> E["Lưu model/fold artifact"]
    D --> F["Tính metric và support"]
    E --> G["Ghi record fold với version metadata"]
    F --> G
    G --> H["Tổng hợp mean/std và OOF metric"]
    H --> I["Lưu report, environment và manifest"]
    I --> J["Chạy lại cùng config để kiểm tra"]
~~~

Thứ tự thực hiện:

1. Tạo dataset snapshot bất biến và feature schema version.
2. Ghi experiment config, metric config và label mapping.
3. Chọn split strategy phù hợp với i.i.d., group hoặc time.
4. Tạo split manifest và fingerprint cho từng fold.
5. Fit pipeline mới trong từng fold; không tái sử dụng trạng thái đã fit từ fold khác.
6. Tính metric và support trên validation fold.
7. Lưu fold record ngay khi fold hoàn tất.
8. Lưu artifact và metadata gắn với run/model version.
9. Tổng hợp fold metrics và OOF metrics thành các trường riêng.
10. Lưu report cùng environment/lockfile và kiểm tra tái chạy.

## 15. Lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ lưu mean metric | Không biết fold nào bất thường. | Lưu từng fold record và summary riêng. |
| Ghi metric không có fold_id/run_id | Không thể truy vết kết quả về lần chạy. | Dùng định danh experiment, run, repeat, fold và split. |
| Dùng một seed chung nhưng không biết áp dụng ở đâu | Không thể tái tạo từng nguồn ngẫu nhiên. | Lưu seed theo split, estimator, sampler và search. |
| Không lưu dataset version | Dữ liệu thay đổi khiến chạy lại không cùng đầu vào. | Lưu snapshot ID, timestamp và hash/reference. |
| Chỉ lưu tên model | Không biết hyperparameter/pipeline cụ thể. | Lưu model version, config và artifact. |
| Không lưu positive label/threshold | Metric không thể diễn giải hoặc tính lại. | Ghi metric_config rõ ràng. |
| Gộp mean fold với OOF metric | Có thể báo cáo sai cách tổng hợp. | Lưu riêng hai loại metric và định nghĩa. |
| Coi fold CV độc lập để suy luận thống kê | Bỏ qua tập train chồng lấn. | Dùng phương pháp suy luận phù hợp với thiết kế. |
| Ghi group ID nhạy cảm vào log | Rò rỉ thông tin cá nhân/nghiệp vụ. | Dùng hash/reference và kiểm soát quyền truy cập. |
| Không lưu code/environment version | Không thể dựng lại pipeline chính xác. | Lưu commit, lockfile/container và runtime. |
| Ghi đè model artifact | Mất phiên bản cũ cần audit. | Artifact path bất biến theo run/version. |
| Chỉ lưu model mà không lưu split manifest | Không tái tạo được metric theo fold. | Lưu split manifest hoặc fingerprint có thể truy xuất. |
| Bỏ qua nondeterminism | Kỳ vọng bit-for-bit không thực tế. | Ghi phần cứng, backend, cờ deterministic và dung sai. |

## 16. Bài tập tự luyện

### Đề bài

**Bài 1 — Fold metrics.** Vì sao cần lưu metric của từng fold thay vì chỉ lưu trung bình cross-validation?

**Bài 2 — Run identity.** Một thí nghiệm 5-fold được lặp với ba split seeds. Cần những trường định danh nào để phân biệt 15 fold records?

**Bài 3 — Seed.** Nêu ít nhất ba nguồn ngẫu nhiên trong một pipeline học máy và giải thích vì sao nên lưu seed riêng.

**Bài 4 — Group split.** Một tập dữ liệu có nhiều giao dịch trên mỗi khách hàng. Ngoài split strategy, cần lưu metadata nào để kiểm chứng group split?

**Bài 5 — Metric aggregation.** Phân biệt mean F1 của các fold và F1 tính trên toàn bộ OOF predictions.

**Bài 6 — CV dependence.** Vì sao không nên xem 5 fold scores là năm quan sát độc lập để lập kiểm định t thông thường?

**Bài 7 — Versioning.** Liệt kê thông tin cần lưu để xác định chính xác model version được dùng tạo metric.

**Bài 8 — Privacy.** Làm thế nào để truy vết group split mà không ghi trực tiếp ID khách hàng vào log?

**Bài 9 — JSONL.** Một fold record nên có những trường định danh và metric nào để người khác có thể đọc lại?

**Bài 10 — Reproducibility.** Cùng seed nhưng metric khác nhau khi chạy trên máy khác. Nêu các nguyên nhân có thể có.

**Bài 11 — Artifact.** Phân biệt run, model artifact, model version và deployment version.

**Bài 12 — Audit.** Thiết kế checklist ngắn để xác nhận một kết quả thực nghiệm có thể tái lập.

### Gợi ý đối chiếu

1. Metric từng fold giúp thấy biến động, phát hiện fold bất thường, phân tích support/nhóm và truy vết split.
2. Cần experiment_id, run_id hoặc repeat_id, split seed, fold_id và split_id; kèm model version và dataset version.
3. Splitter, estimator, sampler, hyperparameter search hoặc augmentation đều có thể ngẫu nhiên; lưu riêng giúp biết chính xác nguồn nào được điều khiển.
4. Lưu group key definition, group counts, group split policy, group/time constraints và split manifest/hash; bảo vệ ID nhạy cảm.
5. Mean F1 là trung bình F1 tính riêng trên từng fold; OOF F1 tính một lần từ toàn bộ dự đoán ngoài fold. Vì F1 phi tuyến, hai giá trị có thể khác nhau.
6. Các fold có tập train chồng lấn và dùng chung dữ liệu nên phụ thuộc; giả định độc lập của kiểm định t thông thường không phù hợp.
7. Model class, hyperparameters, random seeds, pipeline/preprocessing, feature schema, class mapping, threshold/calibration, artifact hash và thư viện/runtime.
8. Dùng group ID giả danh hoặc hash trong split manifest được kiểm soát truy cập; log metric chỉ giữ group counts và reference.
9. experiment_id, run_id, fold_id, split_id, seed map, dataset/model/code/environment versions, split strategy, metric names/configs, values và support.
10. Khác phiên bản thư viện, OS, CPU/GPU, driver, thread scheduling, thứ tự dữ liệu, backend số học hoặc phép toán nondeterministic.
11. Run là một lần thực nghiệm; artifact là file/pipeline được tạo; model version là bản đăng ký cụ thể; deployment version là bản đang chạy phục vụ dự đoán.
12. Khóa dataset/feature schema; lưu split manifest; ghi seed và config; lưu metric theo fold và support; gắn model/code/environment version; lưu artifact; kiểm tra chạy lại cùng config và so sánh kết quả trong dung sai.

## Ghi nhớ

- Lưu metric ở cấp fold trước khi tổng hợp; mỗi record phải có run_id, fold_id và split_id.
- Ghi seed theo từng nguồn ngẫu nhiên, không chỉ một seed chung không rõ phạm vi.
- Với dữ liệu group/time, lưu split strategy, quy tắc nhóm hoặc khoảng thời gian và manifest có thể truy xuất.
- Gắn metric với dataset version, feature schema, model version, code commit và environment.
- Mean fold, weighted mean và OOF metric là các cách tổng hợp khác nhau; ghi rõ cách tính.
- Fold scores trong cross-validation có phụ thuộc; không mặc định chúng là các quan sát độc lập.
- Lưu artifact và manifest bất biến, bảo vệ ID nhạy cảm và tránh ghi đè kết quả cũ.
- Tái lập cần cả dữ liệu, split, seed, pipeline, mã nguồn và môi trường; seed đơn lẻ không đảm bảo kết quả giống tuyệt đối.
