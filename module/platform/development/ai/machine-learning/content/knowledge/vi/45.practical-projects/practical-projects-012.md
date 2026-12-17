# Đóng gói mô hình cùng pipeline và đo hiệu năng suy luận

## Mục tiêu

Sau bài học này, người học có thể:

- Giải thích vì sao mô hình cần được đóng gói cùng các bước tiền xử lý và tạo đặc trưng đã dùng khi huấn luyện.
- Xây dựng một pipeline suy luận có hợp đồng đầu vào/đầu ra rõ ràng và có thể tái lập.
- Lưu, nạp và kiểm tra artifact mô hình bằng công cụ phù hợp.
- Đo thời gian khởi động, độ trễ suy luận, throughput và mức sử dụng tài nguyên trong điều kiện gần với triển khai thực tế.
- Phân biệt thời gian dự đoán của mô hình với tổng thời gian xử lý một yêu cầu.
- Đánh giá các đánh đổi giữa độ chính xác, độ trễ, tài nguyên và khả năng vận hành.

## 1. Vì sao phải đóng gói mô hình cùng pipeline?

Một mô hình học máy thường không nhận trực tiếp dữ liệu thô từ người dùng. Trước khi dự đoán, dữ liệu có thể cần được xử lý giá trị thiếu, mã hóa biến phân loại, chuẩn hóa thang đo, chọn cột và tạo đặc trưng. Khi huấn luyện, các bước này học tham số từ dữ liệu huấn luyện, chẳng hạn trung vị để điền thiếu, trung bình và độ lệch chuẩn để chuẩn hóa, hoặc tập danh mục được biết đến khi mã hóa.

Nếu chỉ lưu riêng estimator cuối cùng, hệ thống suy luận phải tự cài đặt lại các bước tiền xử lý. Điều này tạo ra nguy cơ khác biệt giữa huấn luyện và phục vụ:

- Một cột bị đổi thứ tự hoặc bị bỏ sót.
- Giá trị thiếu được điền bằng một quy tắc khác.
- Biến phân loại được mã hóa theo thứ tự khác.
- Dữ liệu được chuẩn hóa bằng thống kê tính lại từ dữ liệu yêu cầu.
- Đặc trưng thời gian được tính bằng một múi giờ hoặc mốc thời gian khác.

Các sai khác đó có thể làm dự đoán thay đổi dù mô hình không thay đổi. Vì vậy, đối với nhiều mô hình học máy cổ điển, nên đóng gói bộ tiền xử lý và estimator thành một pipeline thống nhất. Khi gọi `predict` hoặc `predict_proba`, pipeline thực hiện đúng chuỗi biến đổi đã được fit trong quá trình huấn luyện.

Ví dụ, một hệ thống dự đoán nguy cơ rời bỏ khách hàng có thể nhận các trường `age`, `plan_type`, `monthly_usage` và `support_contacts`. Pipeline sẽ điền thiếu, mã hóa `plan_type`, chuẩn hóa các biến số rồi đưa ma trận đã biến đổi vào Logistic Regression. Dịch vụ suy luận chỉ cần gửi dữ liệu theo hợp đồng đầu vào; không phải tự viết lại từng phép biến đổi.

## 2. Các thành phần của một gói mô hình

Một artifact triển khai đáng tin cậy cần nhiều thông tin hơn trọng số hoặc đối tượng estimator.

### 2.1. Pipeline đã huấn luyện

Thông thường, pipeline bao gồm:

1. Bộ chọn cột hoặc bước kiểm tra schema.
2. Bộ xử lý giá trị thiếu.
3. Bộ mã hóa biến phân loại.
4. Bộ chuẩn hóa hoặc biến đổi biến số nếu cần.
5. Bước tạo/chọn đặc trưng.
6. Estimator cuối cùng.

Không phải bài toán nào cũng cần đủ các bước trên. Chỉ đưa vào pipeline những phép biến đổi thực sự được sử dụng và đã được kiểm tra. Các bước học tham số từ dữ liệu phải được fit trên tập huấn luyện; không fit lại chúng khi phục vụ yêu cầu dự đoán.

### 2.2. Hợp đồng dữ liệu

Hợp đồng dữ liệu mô tả dữ liệu mà pipeline chấp nhận và kết quả mà nó trả về. Tối thiểu cần xác định:

- Tên cột, kiểu dữ liệu và ý nghĩa của từng trường.
- Trường bắt buộc, trường tùy chọn và quy tắc xử lý giá trị thiếu.
- Đơn vị đo, miền giá trị hợp lệ và quy ước thời gian/múi giờ.
- Cách xử lý danh mục chưa từng xuất hiện.
- Cách biểu diễn nhãn, xác suất và ngưỡng ra quyết định.
- Cấu trúc đầu ra, tên lớp và thứ tự lớp nếu có.

Ví dụ, `monthly_usage` phải có cùng đơn vị phút trong cả huấn luyện và suy luận. Nếu dữ liệu triển khai gửi số giây nhưng pipeline được huấn luyện bằng phút, dự đoán có thể sai nghiêm trọng mà không phát sinh lỗi chương trình.

### 2.3. Metadata và khả năng truy nguyên

Nên lưu kèm artifact các thông tin như:

- Tên và phiên bản mô hình.
- Thời điểm huấn luyện và phiên bản dữ liệu.
- Danh sách đặc trưng và schema đầu vào.
- Metric trên validation/test và ngưỡng quyết định đã chọn.
- Phiên bản Python và các thư viện liên quan.
- Mã nguồn hoặc mã commit tạo artifact.
- Seed và cấu hình huấn luyện cần thiết để tái lập.

Metadata giúp xác định artifact nào đang chạy, nó được tạo từ dữ liệu nào và có tương thích với môi trường suy luận hay không. Không nên ghi thông tin nhạy cảm của khách hàng vào metadata.

## 3. Xây dựng pipeline huấn luyện có thể đóng gói

Với scikit-learn, `Pipeline` kết hợp các bước biến đổi tuần tự và estimator cuối. `ColumnTransformer` cho phép áp dụng quy trình khác nhau cho nhóm cột số và cột phân loại.

Ví dụ dưới đây minh họa bài toán phân loại nhị phân. Giả sử `X_train` là DataFrame và `y_train` là nhãn 0/1. Các tên cột chỉ là ví dụ, cần thay bằng schema thực tế.

```python
from pathlib import Path

import joblib
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_features = ["age", "monthly_usage", "support_contacts"]
categorical_features = ["plan_type", "region"]

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer([
    ("numeric", numeric_pipeline, numeric_features),
    ("categorical", categorical_pipeline, categorical_features),
])

pipeline = Pipeline([
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(max_iter=2000)),
])

# Chỉ fit trên dữ liệu huấn luyện đã được chia đúng cách.
pipeline.fit(X_train, y_train)

artifact_dir = Path("artifacts")
artifact_dir.mkdir(parents=True, exist_ok=True)
artifact_path = artifact_dir / "churn_pipeline.joblib"

joblib.dump(pipeline, artifact_path)

print("Saved:", artifact_path)
print("scikit-learn:", sklearn.__version__)
```

Pipeline được fit một lần trên tập huấn luyện rồi lưu cùng toàn bộ bộ biến đổi. Nếu cần chọn đặc trưng, giảm chiều hoặc tạo đặc trưng bằng một transformer tùy chỉnh, các bước đó cũng nên được tích hợp vào pipeline để tránh khác biệt giữa huấn luyện và suy luận.

### 3.1. Transformer tùy chỉnh phải có thể nạp lại

Nếu pipeline dùng lớp transformer tự định nghĩa, lớp đó nên được đặt trong một module Python có thể import được trong môi trường phục vụ. Tránh định nghĩa lớp hoặc hàm quan trọng chỉ bên trong notebook hay hàm cục bộ rồi lưu artifact phụ thuộc vào môi trường tương tác.

Ví dụ, một transformer tạo tỷ lệ `support_contacts / account_age_days` cần:

- Có tên cột đầu vào được xác định rõ.
- Xử lý mẫu số bằng 0 và giá trị thiếu.
- Không dùng dữ liệu tương lai.
- Có quy tắc nhất quán cho dữ liệu ngoài miền.
- Được kiểm thử cả khi fit và transform.

Nếu logic tạo đặc trưng phụ thuộc dịch vụ bên ngoài hoặc dữ liệu cập nhật liên tục, cần xác định rõ phần nào được đóng gói trong pipeline và phần nào là dịch vụ riêng. Không nên để một lần dự đoán âm thầm gọi API ngoài mà không kiểm soát timeout, phiên bản dữ liệu và khả năng tái lập.

## 4. Lưu artifact và nạp lại an toàn

### 4.1. Chọn định dạng lưu

Với mô hình scikit-learn, `joblib` thường tiện cho các đối tượng Python và mảng NumPy. `pickle` cũng có thể lưu đối tượng Python nhưng có cùng rủi ro bảo mật khi nạp dữ liệu không đáng tin cậy. Một số định dạng khác như ONNX có thể phù hợp khi cần tách runtime khỏi Python, nhưng không phải mọi estimator hoặc transformer đều được hỗ trợ và cần xác minh tính tương đương đầu ra.

Định dạng được chọn cần đáp ứng:

- Có hỗ trợ cho loại mô hình và các bước tiền xử lý đang dùng.
- Có thể nạp trong môi trường triển khai mục tiêu.
- Giữ được cấu trúc đầu vào/đầu ra cần thiết.
- Có quy trình kiểm tra tính tương đương trước khi thay thế artifact.
- Có thể truy nguyên phiên bản và tái tạo khi cần.

### 4.2. Chỉ nạp artifact từ nguồn tin cậy

Các định dạng dựa trên pickle/joblib có thể thực thi mã trong quá trình nạp. Chỉ nạp artifact do tổ chức hoặc quy trình build đáng tin cậy tạo ra; không nhận file mô hình tùy ý từ người dùng hoặc tải từ nguồn không xác minh. Kiểm tra nguồn gốc, quyền truy cập, hash hoặc chữ ký của artifact theo quy trình bảo mật của hệ thống.

### 4.3. Nạp lại và kiểm tra tương đương

Sau khi lưu, nên nạp artifact trong một tiến trình hoặc môi trường sạch, sau đó so sánh dự đoán trước và sau khi nạp trên một tập mẫu cố định.

```python
import joblib
import numpy as np

loaded_pipeline = joblib.load("artifacts/churn_pipeline.joblib")

# X_eval là một DataFrame mẫu chưa dùng để fit.
before = pipeline.predict_proba(X_eval)
after = loaded_pipeline.predict_proba(X_eval)

np.testing.assert_allclose(
    before,
    after,
    rtol=1e-7,
    atol=1e-9,
)

print("Artifact reload check: PASS")
```

Đây là kiểm tra tính nhất quán của quá trình lưu/nạp, không phải kiểm tra chất lượng dự đoán trên dữ liệu mới. Chất lượng mô hình vẫn phải được đánh giá độc lập bằng quy trình validation/test phù hợp.

### 4.4. Quản lý phiên bản thư viện

Artifact Python có thể phụ thuộc phiên bản scikit-learn, NumPy, SciPy và các thư viện khác. Môi trường nạp khác phiên bản có thể cảnh báo, lỗi hoặc cho kết quả không tương thích. Cần khóa phiên bản phụ thuộc trong môi trường build và phục vụ, đồng thời thử nạp artifact trong môi trường mục tiêu trước khi phát hành.

Không nên xem việc artifact nạp thành công là bằng chứng đủ về tương thích. Hãy chạy kiểm tra schema, dự đoán mẫu, kiểu dữ liệu, thứ tự lớp và hiệu năng sau khi nạp.

## 5. Thiết kế giao diện suy luận

Giao diện suy luận là hợp đồng giữa mô hình và thành phần gọi nó, chẳng hạn một API, ứng dụng nội bộ hoặc batch job.

### 5.1. Đầu vào

Đầu vào cần được kiểm tra trước khi đưa vào pipeline:

- Có đủ trường bắt buộc.
- Tên cột không trùng lặp và đúng chính tả.
- Kiểu dữ liệu chuyển đổi được.
- Giá trị nằm trong miền hợp lệ hoặc có chính sách xử lý ngoài miền.
- Đơn vị và mốc thời gian đúng quy ước.
- Kích thước batch nằm trong giới hạn cho phép.

Không nên âm thầm thay dữ liệu sai bằng giá trị mặc định tùy tiện. Nếu đầu vào không hợp lệ, trả lỗi có cấu trúc để bên gọi có thể sửa. Nếu một trường tùy chọn bị thiếu, quy tắc xử lý phải giống hợp đồng đã kiểm thử.

### 5.2. Đầu ra

Với phân loại nhị phân, đầu ra có thể gồm:

- Nhãn dự đoán.
- Xác suất của từng lớp.
- Ngưỡng dùng để chuyển xác suất thành quyết định.
- Phiên bản mô hình tạo ra kết quả.
- Mã yêu cầu hoặc thông tin truy vết không chứa dữ liệu nhạy cảm.

Không mặc định cột xác suất thứ hai luôn là lớp dương. Hãy đọc `classes_` của estimator và ánh xạ xác suất theo nhãn lớp. Nếu ngưỡng quyết định khác 0,5, cần lưu ngưỡng cùng phiên bản mô hình và lý do chọn.

### 5.3. Ví dụ hàm dự đoán

```python
import pandas as pd

def predict_records(model, records, threshold=0.35):
    """Dự đoán cho một danh sách bản ghi đã qua kiểm tra schema."""
    frame = pd.DataFrame.from_records(records)

    required_columns = [
        "age",
        "monthly_usage",
        "support_contacts",
        "plan_type",
        "region",
    ]
    missing = sorted(set(required_columns) - set(frame.columns))
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    # Giữ đúng tập và thứ tự cột theo hợp đồng đầu vào.
    frame = frame[required_columns]

    probabilities = model.predict_proba(frame)
    classes = list(model.classes_)
    positive_index = classes.index(1)
    positive_probability = probabilities[:, positive_index]
    predictions = (positive_probability >= threshold).astype(int)

    return [
        {
            "prediction": int(label),
            "positive_probability": float(probability),
        }
        for label, probability in zip(predictions, positive_probability)
    ]
```

Ngưỡng `0.35` chỉ là giá trị minh họa. Trong dự án thực tế, ngưỡng phải được chọn bằng dữ liệu validation theo chi phí false positive/false negative hoặc ràng buộc nghiệp vụ. Đoạn mã cũng giả định nhãn dương được mã hóa là số `1`; với nhãn khác, cần cấu hình nhãn dương rõ ràng.

## 6. Đo hiệu năng suy luận: cần đo điều gì?

“Mô hình chạy nhanh” là nhận xét chưa đủ cụ thể. Hiệu năng suy luận có nhiều thành phần và cần đo theo tải thực tế.

### 6.1. Độ trễ (latency)

Độ trễ là thời gian từ khi một yêu cầu được nhận đến khi kết quả sẵn sàng. Có thể đo ở nhiều ranh giới:

- **Model latency:** thời gian gọi `predict` hoặc `predict_proba` trên dữ liệu đã ở dạng phù hợp.
- **Pipeline latency:** thời gian từ dữ liệu có schema đầu vào đến kết quả pipeline, bao gồm tiền xử lý.
- **End-to-end latency:** thời gian toàn bộ yêu cầu, gồm nhận dữ liệu, xác thực, chuyển đổi, suy luận, hậu xử lý và truyền kết quả.

Khi báo cáo, phải nói rõ đang đo ranh giới nào. Model latency thấp không đảm bảo API có độ trễ thấp nếu xác thực, chuyển đổi dữ liệu hoặc gọi dịch vụ bên ngoài chiếm phần lớn thời gian.

Nên báo cáo các phân vị:

- **p50:** độ trễ trung vị, phản ánh yêu cầu điển hình.
- **p90/p95:** độ trễ mà phần lớn yêu cầu không vượt quá.
- **p99:** giúp nhìn thấy đuôi phân phối và các yêu cầu chậm bất thường.

Chỉ báo cáo trung bình có thể che giấu một nhóm yêu cầu rất chậm.

### 6.2. Throughput

Throughput là số yêu cầu hoặc số bản ghi xử lý được trong một đơn vị thời gian, ví dụ request/giây hoặc records/giây. Throughput phụ thuộc kích thước batch, số worker, phần cứng, mức đồng thời và độ phức tạp tiền xử lý.

Một hệ thống có throughput cao khi xử lý batch lớn vẫn có thể có latency cao với yêu cầu đơn lẻ. Vì vậy, cần đo riêng trường hợp batch nhỏ và batch lớn nếu cả hai đều xuất hiện trong vận hành.

### 6.3. Cold start và warm inference

Cold start bao gồm các chi phí như khởi tạo tiến trình, import thư viện, nạp artifact và khởi tạo tài nguyên. Warm inference là suy luận sau khi mô hình đã được nạp và hệ thống đã ổn định.

Không gộp hai loại thời gian này thành một con số nếu mục tiêu vận hành cần phân biệt. Một dịch vụ dài hạn có thể ít nhạy với cold start hơn một tác vụ serverless được gọi thưa.

### 6.4. Tài nguyên

Theo dõi thêm:

- RAM đỉnh và mức RAM ổn định.
- CPU utilization và số luồng.
- GPU memory/utilization nếu có dùng GPU.
- Kích thước artifact và thời gian nạp mô hình.
- Kích thước batch tối đa trước khi độ trễ hoặc bộ nhớ tăng mạnh.
- Thời gian tiền xử lý và hậu xử lý.

Đo trên phần cứng và môi trường tương tự nơi mô hình sẽ chạy. Kết quả trên máy phát triển không đại diện đầy đủ cho máy chủ triển khai.

## 7. Đo latency và throughput bằng Python

Ví dụ sau đo warm pipeline latency cho batch có kích thước cố định. `X_benchmark` phải là DataFrame có schema đúng và được giữ riêng cho mục đích benchmark. Phần chuẩn bị dữ liệu benchmark nằm ngoài vùng đo; lời gọi `predict_proba` bao gồm các bước bên trong pipeline.

```python
import time
import numpy as np

def benchmark_pipeline(model, X, warmup=20, repeats=200):
    if len(X) == 0:
        raise ValueError("X must contain at least one row")

    # Làm nóng runtime trước khi thu thập số đo.
    for _ in range(warmup):
        model.predict_proba(X)

    durations_ms = []
    for _ in range(repeats):
        start = time.perf_counter()
        model.predict_proba(X)
        elapsed = time.perf_counter() - start
        durations_ms.append(elapsed * 1000)

    values = np.asarray(durations_ms)
    total_seconds = values.sum() / 1000
    total_records = len(X) * repeats

    return {
        "batch_size": len(X),
        "p50_ms": float(np.percentile(values, 50)),
        "p95_ms": float(np.percentile(values, 95)),
        "p99_ms": float(np.percentile(values, 99)),
        "mean_ms": float(values.mean()),
        "records_per_second": float(total_records / total_seconds),
    }

metrics = benchmark_pipeline(loaded_pipeline, X_benchmark)
for name, value in metrics.items():
    print(f"{name}: {value}")
```

Trong ví dụ, throughput được tính bằng tổng số bản ghi chia cho tổng thời gian của các lần gọi tuần tự. Đây là throughput của benchmark tuần tự với batch đã chọn, không phải năng lực tối đa dưới tải đồng thời của một dịch vụ web. Để đo end-to-end latency, cần đặt bộ đo quanh toàn bộ đường đi của yêu cầu, bao gồm xác thực và serialization.

### 7.1. Đo nhiều kích thước batch

Chạy benchmark với các kích thước batch đại diện, ví dụ 1, 8, 32 và 128 bản ghi nếu phù hợp với giới hạn hệ thống. Ghi lại latency trên mỗi batch, latency trung bình trên mỗi bản ghi và throughput. Batch lớn thường tăng hiệu quả sử dụng vectorization nhưng có thể tăng thời gian chờ và bộ nhớ.

### 7.2. Đo dưới tải đồng thời

Khi dịch vụ phục vụ nhiều request cùng lúc, cần benchmark bằng công cụ tạo tải phù hợp với giao thức và kiến trúc thật. Tăng mức đồng thời theo từng bước, quan sát p95/p99, throughput, lỗi timeout và tài nguyên. Không giả định rằng nhân số worker lên sẽ làm throughput tăng tuyến tính; tranh chấp CPU, bộ nhớ, thread pool và giới hạn I/O có thể làm hiệu năng giảm.

### 7.3. Đảm bảo phép đo đáng tin cậy

- Chạy trên máy nhàn rỗi tương đối và ghi lại cấu hình phần cứng.
- Thực hiện warm-up trước khi đo warm latency.
- Lặp đủ số lần để có phân phối, không chỉ một lần chạy.
- Không in log hoặc ghi file trong vùng đo nếu hệ thống thật không làm như vậy.
- Đo riêng việc nạp artifact và suy luận sau nạp.
- Ghi rõ batch size, số lần lặp, mức đồng thời và phiên bản phần mềm.
- Lặp lại phép đo khi thay đổi runtime hoặc phần cứng.

## 8. Tối ưu hiệu năng suy luận

Tối ưu chỉ có ý nghĩa khi metric dự đoán vẫn đáp ứng yêu cầu. Mọi thay đổi về định dạng, độ chính xác số, batch hoặc runtime đều cần kiểm tra lại tính tương đương đầu ra.

### 8.1. Giảm công việc không cần thiết

- Chỉ chọn các cột mà pipeline cần.
- Tránh tính lặp lại đặc trưng giống nhau trong một request.
- Dùng cấu trúc batch khi nhiều bản ghi có thể được xử lý cùng lúc.
- Tái sử dụng mô hình đã nạp thay vì nạp artifact cho từng request.
- Tránh gọi dịch vụ ngoài trong đường suy luận đồng bộ nếu không thực sự cần thiết.

### 8.2. Tối ưu tiền xử lý

Tiền xử lý có thể chiếm phần đáng kể trong latency, nhất là khi có nhiều bước Python thuần hoặc thao tác dữ liệu từng dòng. Có thể xem xét vectorization, giảm số lần chuyển đổi kiểu và tránh tạo bản sao DataFrame không cần thiết. Mọi tối ưu phải giữ cùng quy tắc xử lý giá trị thiếu, danh mục mới và đơn vị dữ liệu.

### 8.3. Batch và concurrency

Batching gom nhiều bản ghi vào một lần gọi để tận dụng xử lý vector hóa. Đổi lại, yêu cầu đầu tiên trong batch có thể phải chờ đủ dữ liệu hoặc chờ chu kỳ gom batch. Chọn batch size theo đặc điểm lưu lượng và giới hạn latency.

Concurrency có thể dùng nhiều process hoặc thread tùy estimator, thư viện số học và kiến trúc dịch vụ. Một số thư viện đã tự dùng nhiều luồng; thêm nhiều worker có thể gây oversubscription. Đo trong cấu hình triển khai thực tế và đặt giới hạn luồng khi cần.

### 8.4. Định dạng và runtime khác

Một số mô hình có thể chuyển sang ONNX hoặc runtime tối ưu khác để giảm phụ thuộc Python hoặc cải thiện tốc độ. Trước khi thay thế, cần:

1. Xác nhận tất cả toán tử tiền xử lý và estimator được hỗ trợ.
2. So sánh xác suất/đầu ra trên tập kiểm tra cố định.
3. Đánh giá sai khác số học và tác động lên quyết định tại ngưỡng.
4. Đo latency, throughput, bộ nhớ và thời gian khởi động trên cùng phần cứng.
5. Giữ khả năng quay lại artifact trước nếu kiểm tra không đạt.

Không chọn runtime mới chỉ vì một microbenchmark ngắn cho thấy nhanh hơn. Phải xác nhận hiệu năng end-to-end và chất lượng dự đoán trong điều kiện gần triển khai.

## 9. Kiểm tra chất lượng trước khi phát hành

Đóng gói và benchmark là một phần của quy trình phát hành mô hình, không thay thế đánh giá chất lượng học máy.

### 9.1. Kiểm tra chức năng

- Artifact tồn tại, có thể nạp trong môi trường đích.
- Pipeline nhận đúng schema và từ chối dữ liệu không hợp lệ theo hợp đồng.
- Dự đoán sau nạp khớp với dự đoán trước lưu trong dung sai đã định.
- Thứ tự lớp và cách ánh xạ xác suất chính xác.
- Ngưỡng quyết định và phiên bản mô hình được cấu hình rõ.
- Trường hợp giá trị thiếu, danh mục mới và batch rỗng được xử lý theo thiết kế.

### 9.2. Kiểm tra chất lượng dự đoán

Đánh giá trên dữ liệu validation/test chưa được dùng để fit pipeline. Chọn metric theo bài toán:

- Phân loại: precision, recall, F1, ROC-AUC, PR-AUC, log loss hoặc calibration.
- Hồi quy: MAE, RMSE, R² và phân tích phần dư.

Nếu thay đổi định dạng hoặc runtime, kiểm tra lại cả sai khác dự đoán và metric trên tập đánh giá cố định. Một sai khác xác suất nhỏ có thể làm thay đổi nhãn ở các điểm gần ngưỡng.

### 9.3. Kiểm tra hiệu năng

Đặt mục tiêu vận hành cụ thể, chẳng hạn p95 latency dưới một giới hạn, throughput tối thiểu ở batch size xác định và RAM dưới ngân sách. Mục tiêu phải xuất phát từ yêu cầu sản phẩm và phần cứng, không lấy một ngưỡng chung cho mọi dự án.

## 10. Đưa mô hình vào dịch vụ và theo dõi sau triển khai

Trong một dịch vụ suy luận dài hạn, mô hình thường được nạp một lần khi tiến trình khởi động và được tái sử dụng cho nhiều request. Tránh nạp file mô hình ở mỗi lần gọi vì thao tác này tốn thời gian và tài nguyên.

Một luồng xử lý cơ bản:

```text
Request
  -> Validate schema and values
  -> Convert to the expected tabular format
  -> Load/use the already initialized pipeline
  -> Predict or predict_proba
  -> Apply the configured decision threshold
  -> Serialize response with model version
```

Khi triển khai, cần cân nhắc:

- **Readiness:** chỉ nhận traffic sau khi artifact đã nạp và kiểm tra khởi động thành công.
- **Timeout:** đặt giới hạn cho xử lý và các thành phần bên ngoài.
- **Concurrency:** xác định số request đồng thời và cách chia sẻ pipeline an toàn theo thư viện đang dùng.
- **Batch limit:** giới hạn kích thước đầu vào để tránh tiêu thụ bộ nhớ không kiểm soát.
- **Versioning:** gắn mỗi dự đoán với phiên bản mô hình để truy vết.
- **Rollback:** giữ artifact phiên bản trước và quy trình quay lui đã được thử.
- **Access control:** bảo vệ endpoint và artifact theo quyền tối thiểu cần thiết.

### 10.1. Theo dõi chất lượng và drift

Sau triển khai, metric latency không đủ để biết mô hình còn hữu ích. Cần theo dõi:

- Phân phối đầu vào, tỷ lệ thiếu và tỷ lệ danh mục chưa biết.
- Phân phối xác suất/điểm dự đoán và tỷ lệ quyết định dương.
- Latency p50/p95/p99, throughput, timeout và lỗi.
- Tỷ lệ sử dụng CPU/RAM và kích thước batch.
- Metric dự đoán khi nhãn thực tế đã có.
- Khác biệt giữa các nhóm hoặc giai đoạn thời gian quan trọng.

Input drift hoặc prediction drift là tín hiệu cần điều tra, không tự động chứng minh mô hình đã suy giảm. Khi nhãn đến trễ, cần thiết kế cách đánh giá theo thời điểm nhãn được xác nhận. Không nên tự động huấn luyện lại chỉ dựa trên một thay đổi phân phối mà chưa kiểm tra nguyên nhân và chất lượng nhãn.

## 11. Những lỗi thường gặp

### Lưu riêng estimator và viết lại tiền xử lý

Hai nơi có thể dần khác nhau về thứ tự cột, quy tắc điền thiếu hoặc mã hóa. Đóng gói các bước biến đổi đã fit cùng estimator trong pipeline và kiểm tra đầu vào bằng schema.

### Fit lại bộ biến đổi trên dữ liệu suy luận

Tính lại trung bình, độ lệch chuẩn hoặc danh mục từ mỗi batch làm thay đổi ý nghĩa của đầu vào theo từng request. Khi phục vụ, chỉ gọi `transform` thông qua pipeline đã fit; không gọi `fit` hoặc `fit_transform` trên dữ liệu mới.

### Đo riêng `predict` nhưng báo cáo như latency dịch vụ

Phép đo đó bỏ qua parse request, kiểm tra schema, chuyển đổi dữ liệu, hậu xử lý và serialization. Ghi rõ ranh giới đo và thực hiện benchmark end-to-end khi cần cam kết SLA.

### Chỉ đo trung bình

Trung bình có thể che giấu tail latency. Báo cáo các phân vị và số lượng yêu cầu đo được.

### Không kiểm soát batch size và mức đồng thời

Throughput của batch lớn không thể so sánh trực tiếp với latency của request đơn. Ghi rõ batch, concurrency và cách tạo tải.

### Không kiểm tra tương thích phiên bản

Artifact có thể phụ thuộc phiên bản thư viện. Khóa dependency, nạp thử trong môi trường mục tiêu và chạy kiểm tra dự đoán trước khi phát hành.

### Nạp artifact không đáng tin cậy

Các định dạng dựa trên pickle có thể thực thi mã khi nạp. Chỉ dùng artifact có nguồn gốc tin cậy và quy trình xác minh rõ ràng.

### Tối ưu tốc độ nhưng bỏ qua chất lượng

Một runtime nhanh hơn nhưng làm thay đổi xác suất hoặc nhãn tại vùng gần ngưỡng có thể không chấp nhận được. Luôn kiểm tra chất lượng dự đoán và sai khác số học cùng với benchmark.

## 12. Checklist đóng gói và đo hiệu năng

### Artifact và hợp đồng dữ liệu

- [ ] Pipeline bao gồm các bước tiền xử lý và estimator đã fit.
- [ ] Transformer tùy chỉnh có thể import trong môi trường triển khai.
- [ ] Schema, kiểu dữ liệu, đơn vị và quy tắc giá trị thiếu được ghi rõ.
- [ ] Quy tắc danh mục mới, thứ tự lớp và ngưỡng quyết định được xác định.
- [ ] Artifact có metadata, phiên bản dữ liệu và phiên bản thư viện.
- [ ] Artifact được lưu ở nơi có kiểm soát truy cập và nguồn gốc tin cậy.

### Kiểm tra sau khi nạp

- [ ] Artifact nạp thành công trong môi trường sạch hoặc môi trường mục tiêu.
- [ ] Dự đoán trước và sau lưu/nạp khớp trong dung sai.
- [ ] Đầu vào thiếu trường hoặc sai kiểu được xử lý đúng hợp đồng.
- [ ] Giá trị thiếu và danh mục chưa biết được kiểm tra.
- [ ] Xác suất được ánh xạ đúng theo `classes_`.

### Benchmark

- [ ] Đã phân biệt cold start, warm inference, model latency và end-to-end latency.
- [ ] Đã ghi phần cứng, runtime, phiên bản thư viện và cấu hình luồng.
- [ ] Đã warm-up và lặp đủ số lần.
- [ ] Đã báo cáo p50, p95, p99 và throughput.
- [ ] Đã đo nhiều batch size và mức đồng thời phù hợp.
- [ ] Đã theo dõi CPU, RAM và lỗi/timeout.
- [ ] Đã đo lại trên môi trường gần với triển khai.

### Phát hành và vận hành

- [ ] Metric dự đoán được xác nhận trên tập đánh giá độc lập.
- [ ] Có mục tiêu hiệu năng gắn với yêu cầu thực tế.
- [ ] Mô hình được nạp một lần và tái sử dụng đúng cách.
- [ ] Có versioning, logging, monitoring và rollback.
- [ ] Có kế hoạch theo dõi drift và chất lượng khi nhãn thực tế xuất hiện.

## Kết luận

Đóng gói mô hình cùng pipeline giúp bảo toàn các phép biến đổi đã học khi huấn luyện và giảm sai khác giữa môi trường phát triển với môi trường suy luận. Một gói mô hình thực tế cần artifact có nguồn gốc rõ ràng, hợp đồng dữ liệu, metadata, phiên bản thư viện và kiểm tra sau khi nạp. Đo hiệu năng phải phân biệt thời gian khởi động, latency của mô hình, latency toàn pipeline và latency end-to-end; đồng thời báo cáo phân vị, throughput, batch size, mức đồng thời và tài nguyên. Chỉ nên tối ưu hoặc thay đổi runtime sau khi xác nhận chất lượng dự đoán vẫn đáp ứng yêu cầu. Sau triển khai, cần theo dõi cả hiệu năng vận hành lẫn chất lượng mô hình trên dữ liệu mới.
