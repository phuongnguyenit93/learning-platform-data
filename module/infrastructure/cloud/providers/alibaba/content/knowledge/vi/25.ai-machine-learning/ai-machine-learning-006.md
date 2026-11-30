# PAI cho huấn luyện, quản lý và triển khai mô hình trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh

Trong một ứng dụng triển khai trên Alibaba Cloud, phần AI thường có vòng đời dài hơn một lần gọi API: dữ liệu thay đổi, mã huấn luyện được cập nhật, nhiều phiên bản mô hình cần được so sánh, và dịch vụ suy luận phải vận hành ổn định khi ứng dụng có lưu lượng thực. **Platform for AI (PAI)** cung cấp các công cụ để tổ chức quá trình đó trên hạ tầng đám mây Alibaba Cloud, từ phát triển đến huấn luyện, lưu phiên bản và triển khai mô hình.

Sau bài học, người học có thể:

1. Giải thích vai trò của PAI trong kiến trúc AI/ML và phân biệt các thành phần DSW, DLC, Designer, Model Gallery, Model Management và EAS.
2. Thiết kế luồng dữ liệu → thử nghiệm → huấn luyện → đánh giá → đăng ký phiên bản → triển khai → giám sát.
3. Thực hiện một bài huấn luyện minh họa với Python, chuẩn bị artifact và đưa mô hình vào quy trình quản lý của PAI.
4. Lập kế hoạch đưa mô hình lên **Elastic Algorithm Service (EAS)** để ứng dụng Java/Spring Boot gọi suy luận qua HTTP.
5. Nhận diện yêu cầu về quyền truy cập, khả năng tái lập, chất lượng mô hình, độ trễ, chi phí và quy trình rollback.

Ví dụ xuyên suốt là một mô hình phân loại nhị phân cho ứng dụng thương mại điện tử. Dữ liệu và mã học máy chỉ phục vụ thực hành; kết quả mô phỏng **không thể dùng để kết luận mô hình phù hợp với dữ liệu thực**.

## 2. Các thành phần của PAI và khi nào dùng

PAI là một nền tảng phát triển AI đầu cuối, nhưng không có nghĩa mọi dự án phải sử dụng mọi mô-đun. Chọn thành phần dựa trên loại công việc và mức độ tự động hóa cần thiết.

| Thành phần | Công dụng chính | Khi nào nên dùng |
| --- | --- | --- |
| **PAI Data Science Workshop (DSW)** | Môi trường phát triển tương tác trên cloud: Notebook, VS Code, terminal; chạy mã thử nghiệm | Khám phá dữ liệu, thử nhanh thuật toán, debug, viết mã huấn luyện |
| **PAI Deep Learning Containers (DLC)** | Chạy training job một node hoặc phân tán với tài nguyên CPU/GPU và môi trường container | Huấn luyện có thể chạy lại, cần nhiều dữ liệu/tài nguyên hoặc lịch chạy theo job |
| **PAI Machine Learning Designer** | Xây pipeline trực quan bằng các thành phần xử lý dữ liệu và thuật toán | Thử nghiệm low-code, workflow từ dữ liệu lớn và các thành phần sẵn có |
| **Model Gallery** | Khám phá, tinh chỉnh và triển khai nhiều mô hình nền tảng/mã nguồn mở thông qua các luồng hướng dẫn | Fine-tuning hoặc phục vụ mô hình có sẵn, đặc biệt là LLM |
| **AI Asset Management / Model Management** | Quản lý dataset, mô hình, phiên bản, thông số/metric và trạng thái phê duyệt | Cần truy xuất model artifact, so sánh phiên bản và tổ chức phát hành |
| **PAI Elastic Algorithm Service (EAS)** | Triển khai model thành dịch vụ suy luận trực tuyến, cung cấp endpoint và năng lực mở rộng | Ứng dụng cần gọi dự đoán qua API với yêu cầu latency và availability |
| **PAI-iTAG** | Hỗ trợ gán nhãn dữ liệu | Tác vụ cần dữ liệu được con người đánh nhãn |

DSW là **môi trường phát triển**, DLC là **môi trường chạy job huấn luyện**, còn EAS là **môi trường phục vụ dự đoán**. Một Notebook chạy thành công trong DSW chưa tự trở thành dịch vụ production. Model Management là nơi lưu danh tính và phiên bản mô hình; file trọng số/model artifact thường được đặt trong một kho lưu trữ như **Object Storage Service (OSS)**.

Trong phạm vi module `CLOUD_PROVIDERS_ALIBABA`, PAI phối hợp với các dịch vụ Alibaba Cloud đã học: **RAM** để phân quyền, **VPC** để quản lý đường truy cập, **OSS** để lưu dữ liệu/artifact, **Container Registry (ACR)** để lưu ảnh container khi dùng custom image, cùng hệ thống log/giám sát để vận hành. **Model Studio/DashScope** hướng tới việc sử dụng các mô hình dịch vụ có sẵn; PAI phù hợp khi cần kiểm soát quy trình phát triển, huấn luyện, quản lý hoặc tự triển khai mô hình.

## 3. Kiến trúc vòng đời mô hình

```mermaid
flowchart LR
    A[OSS / MaxCompute / dữ liệu ứng dụng] --> B[Chuẩn bị dữ liệu & gán nhãn]
    B --> C[PAI-DSW hoặc Designer]
    C --> D[PAI-DLC training job]
    D --> E[Đánh giá & kiểm thử mô hình]
    E --> F[Artifact trên OSS]
    F --> G[PAI Model Management: version/metrics]
    G --> H[Phê duyệt & chọn phiên bản]
    H --> I[PAI-EAS: inference service]
    I --> J[Ứng dụng Spring Boot / backend]
    I --> K[Metrics / logs / traces]
    K --> L[Phát hiện suy giảm & cải tiến]
    L --> B
```

Ở quy trình đơn giản, DSW có thể huấn luyện ngay hoặc Designer trực tiếp xây pipeline và xuất mô hình. Với hệ thống có yêu cầu vận hành, nên tách giai đoạn nghiên cứu và huấn luyện có thể tái lập: mã được version hóa, job chạy bằng image xác định, input và output được lưu bền vững, và mỗi lần phát hành có hồ sơ đánh giá rõ ràng.

### 3.1. Phân biệt ba loại tài sản

- **Dataset:** tập đầu vào, nhãn và metadata; phải xác định thời điểm cắt dữ liệu, schema, quyền sử dụng và phiên bản.
- **Training run/job:** lần chạy cụ thể với mã, image, hyperparameter, seed, tài nguyên, log, metric và kết quả.
- **Model version:** bản model artifact đã được đăng ký kèm kết quả đánh giá và cấu hình suy luận; bản này được chọn để đưa lên EAS.

Một lần training có thể tạo nhiều checkpoint. Một tên mô hình có thể có nhiều version, và một EAS service có thể được cập nhật để chạy version mới. Tránh sử dụng tên file `model.pkl` như căn cứ duy nhất để xác định phiên bản.

## 4. Chuẩn bị workspace, quyền và tài nguyên

### 4.1. Kích hoạt và cấu hình

Trước khi thực hành:

1. Đăng nhập Alibaba Cloud, chọn **region** hỗ trợ mô-đun/tài nguyên cần dùng, kích hoạt PAI và chọn hoặc tạo **workspace**.
2. Thiết lập người dùng/nhóm bằng **Resource Access Management (RAM)** và vai trò thành viên workspace theo nguyên tắc quyền tối thiểu.
3. Chọn nguồn tính toán public theo mức dùng hoặc resource quota của nhóm tài nguyên chuyên dụng; quyết định CPU/GPU dựa trên workload.
4. Chuẩn bị bucket/prefix OSS cho dataset, checkpoint và model artifact; kiểm tra quyền đọc/ghi và region của kho lưu trữ.
5. Nếu dùng image tùy biến, chuẩn bị ACR, tag bất biến hoặc digest để biết chính xác môi trường đã chạy.
6. Tạo ngân sách, cơ chế gắn tag, log và cảnh báo tài nguyên để tránh tài nguyên thử nghiệm chạy ngoài kế hoạch.

Kích hoạt PAI và tạo workspace mặc định có thể không phát sinh phí dịch vụ PAI, nhưng **DSW instance, DLC job, EAS service và các tài nguyên lưu trữ/mạng liên quan có thể tính phí**. Giá, loại instance và khả năng cung cấp thay đổi theo region; kiểm tra bảng giá tại thời điểm chạy.

### 4.2. Cấu trúc dự án được khuyến nghị

Ví dụ cấu trúc logic của artifact trong OSS (đây là quy ước do nhóm thiết kế, **không** phải tên thư mục PAI bắt buộc):

```text
oss://my-ml-bucket/ml/customer-conversion/
  datasets/
    v2026-11-01/
      train.parquet
      validation.parquet
      test.parquet
      schema.json
  runs/
    run-001/
      metrics.json
      config.json
      logs/
  models/
    conversion-classifier/
      v1/
        model.joblib
        metrics.json
        manifest.json
```

Tên bucket ở trên là ví dụ. Khi chạy thật phải dùng bucket thuộc tài khoản, có quyền truy cập phù hợp và quy tắc vòng đời lưu trữ rõ ràng. Tách dữ liệu production nhạy cảm khỏi môi trường thực hành; mã hóa dữ liệu ở nơi lưu và trong lúc truyền.

## 5. Chuẩn bị dữ liệu và đánh giá trước khi huấn luyện

Chất lượng pipeline không chỉ phụ thuộc tốc độ GPU. Cần xác định **điều mô hình dự đoán** (target), **thời điểm dự đoán** và **các feature hợp lệ tại thời điểm đó**. Ví dụ dự đoán khách hàng có thực hiện giao dịch trong 7 ngày tiếp theo thì không được dùng số lần giao dịch xảy ra trong chính 7 ngày tương lai làm đầu vào; đó là *data leakage*.

Quy trình khuyến nghị:

1. Kiểm tra schema, dữ liệu thiếu, giá trị ngoại lai, trùng lặp và sự phân bố nhãn; ghi nhận nguồn và điều kiện đồng ý sử dụng dữ liệu.
2. Chia tập `train`, `validation`, `test` trước các bước xử lý có khả năng học thống kê từ dữ liệu. Với dữ liệu có thứ tự thời gian, ưu tiên chia theo thời gian; với nhóm khách hàng liên quan, tránh rò rỉ cùng người dùng qua nhiều tập.
3. Học scaler/encoder/feature selection **chỉ trên train**, dùng cùng biến đổi cho validation, test và online inference.
4. Chọn metric theo nghiệp vụ: `precision`, `recall`, `F1`, `ROC-AUC`, `PR-AUC`, độ hiệu chỉnh xác suất, hoặc metric hồi quy; không mặc định accuracy là đủ, đặc biệt khi dữ liệu lệch lớp.
5. Lưu dataset version, seed, định nghĩa feature, dữ liệu train/test và kết quả baseline. Không dùng test set để liên tục điều chỉnh hyperparameter.

Ví dụ dữ liệu ở DSW có thể đến từ file OSS được mount, NAS hoặc hệ thống dữ liệu như MaxCompute. Với luồng big data, có thể dùng DataWorks để xử lý dữ liệu và Designer để xây pipeline trực quan; cần kiểm soát truy cập của cả PAI lẫn các dịch vụ phụ thuộc.

## 6. Ví dụ huấn luyện minh họa bằng Python

Ta huấn luyện một bộ phân loại đơn giản bằng `scikit-learn`, tạo artifact có thể nạp lại khi serving. Bộ dữ liệu tổng hợp từ `make_classification` giúp chạy ví dụ độc lập với dữ liệu thật; số liệu đánh giá **chỉ có ý nghĩa trên dữ liệu tổng hợp này**.

### 6.1. Mã `train.py`

```python
import argparse
import json
from pathlib import Path

import joblib
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="./artifacts")
    args = parser.parse_args()

    # Dữ liệu giả lập: 12 feature, nhãn dương chiếm khoảng 10%.
    X, y = make_classification(
        n_samples=5000,
        n_features=12,
        n_informative=6,
        n_redundant=2,
        weights=[0.90, 0.10],
        random_state=42,
    )

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=42
    )

    model = Pipeline([
        ("scale", StandardScaler()),
        ("classifier", LogisticRegression(max_iter=1000, random_state=42)),
    ])
    model.fit(X_train, y_train)

    scores = model.predict_proba(X_test)[:, 1]
    metrics = {
        "roc_auc": float(roc_auc_score(y_test, scores)),
        "average_precision": float(average_precision_score(y_test, scores)),
        "samples_test": int(len(y_test)),
        "seed": 42,
        "feature_count": 12,
    }

    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, out / "model.joblib")
    (out / "metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    print(json.dumps(metrics))


if __name__ == "__main__":
    main()
```

Trong DSW, dùng một image Python có `scikit-learn` và `joblib` tương thích, tạo `train.py` rồi chạy:

```bash
python train.py --output-dir ./artifacts
```

Chạy xong sẽ có `model.joblib` và `metrics.json`. Cần lưu **phiên bản chính xác** của Python, scikit-learn, joblib và dependency vào manifest/lockfile; nhiều model serialization format như pickle/joblib phụ thuộc phiên bản và **không an toàn khi tải từ nguồn không đáng tin cậy**.

Để minh họa dễ hiểu, ví dụ sử dụng một tập test duy nhất. Dự án thực tế phải có tập validation độc lập để chọn thuật toán/hyperparameter, sau đó chỉ đánh giá tập test giữ riêng khi chốt ứng viên phát hành.

### 6.2. Đưa cùng mã sang PAI-DLC

Sau khi đã thử trong DSW, chuyển tác vụ huấn luyện sang **DLC** để thực thi độc lập với Notebook và lưu lịch sử job:

1. Đưa `train.py` vào Git/OSS hoặc nguồn mã mà DLC có thể truy cập; chốt commit hoặc phiên bản mã.
2. Chọn image chứa đúng phiên bản Python và các thư viện; dùng image có sẵn phù hợp hoặc custom image trên registry được cho phép.
3. Tạo training job trong mục **DLC** của workspace. Chọn resource source, số worker, CPU/RAM/GPU, mạng và cấu hình quyền cần thiết.
4. Cấu hình nguồn mã và **đường dẫn output được mount vào kho lưu trữ bền vững**. Ví dụ nếu quản trị viên đã mount đường dẫn output OSS tại `/mnt/model-output`, startup command là:

   ```bash
   python train.py --output-dir /mnt/model-output
   ```

5. Submit job, theo dõi trạng thái, log stdout/stderr, sự kiện khởi tạo container, CPU/GPU và kết quả. Xác minh `model.joblib` và `metrics.json` thực sự tồn tại trong OSS sau khi job kết thúc.

Đường dẫn `/mnt/model-output` là **mount path minh họa do người dùng cấu hình**, không phải đường dẫn mặc định cho mọi DLC job. Nếu dùng PAI SDK/Estimator với cơ chế output channel của SDK, có thể có những đường dẫn và biến môi trường dành riêng cho SDK; cần tuân theo cách submit cụ thể. Không giả định file trên ổ đĩa tạm của container sẽ tự lưu lại sau khi job hoàn thành.

**Một node hay nhiều node?** Bài ví dụ dùng một worker CPU là đủ. Chỉ tăng GPU và số worker khi thuật toán hỗ trợ training phân tán và dữ liệu/batch đủ lớn để lợi ích vượt overhead giao tiếp. Chạy nhiều GPU không tự động biến mã scikit-learn tuần tự thành mô hình phân tán.

### 6.3. Lối đi low-code bằng Designer

Nếu không muốn viết mã cho toàn bộ pipeline, vào **Machine Learning Designer** và tạo workflow gồm các bước đọc dữ liệu → tiền xử lý → chia tập → huấn luyện → đánh giá. Chạy các thành phần, xem metric và lưu pipeline. Kết quả đạt yêu cầu có thể xuất/đăng ký mô hình theo khả năng của thành phần được chọn. Designer có nhiều thành phần tích hợp, nhưng định dạng artifact và đường triển khai khác nhau tùy thuật toán; kiểm tra khả năng deploy của thành phần thay vì giả định mọi model đều có cùng giao diện.

## 7. Quản lý phiên bản mô hình trong PAI

Sau training, đăng ký artifact vào **AI Asset Management → Models** trong workspace (tên menu chi tiết có thể thay đổi theo giao diện PAI). Model Management cho phép tạo model mới hoặc thêm version vào model hiện có, gắn địa chỉ artifact trên OSS, metric đánh giá, cấu hình inference và trạng thái phê duyệt.

Ví dụ sổ đăng ký do nhóm quy ước:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Model | `conversion-classifier` | Danh tính logic của mô hình |
| Version | `v1` | Phiên bản bất biến của artifact |
| Artifact URI | `oss://my-ml-bucket/ml/customer-conversion/models/conversion-classifier/v1/` | Vị trí model phục vụ inference |
| Code revision | `git:<commit-hash>` | Liên kết về mã huấn luyện |
| Data revision | `v2026-11-01` | Dataset dùng huấn luyện/đánh giá |
| Metrics | `roc_auc`, `average_precision`, kết quả kiểm thử nhóm | Căn cứ so sánh |
| Approval | `Pending` / `Approved` / `Rejected` | Quyết định sẵn sàng phát hành |
| Runtime | Python + phiên bản thư viện + serving image digest | Điều kiện tái lập khi triển khai |

**Lưu ý trạng thái phê duyệt:** tài liệu PAI mô tả version có các trạng thái `Pending`, `Approved`, `Rejected`; với luồng phê duyệt đã cấu hình, chuyển trạng thái có thể kích hoạt notification hoặc cập nhật EAS thông qua quy tắc sự kiện. **Trạng thái được phê duyệt không tự thay thế kiểm thử chất lượng, bảo mật và kiểm thử tải**, và không mặc định mọi workspace đã bật event rule. Chỉ tự động cập nhật production khi nhóm đã cấu hình kiểm soát phù hợp.

### Quy trình promotion có thể kiểm toán

1. Đăng ký version và lưu đầy đủ artifact URI, manifest, runtime, metric.
2. Đánh giá offline với test set giữ riêng, baseline và các nhóm dữ liệu quan trọng; kiểm tra dữ liệu rò rỉ, mức suy giảm và sai lệch giữa nhóm.
3. Chạy thử trên môi trường staging với cùng input schema, kiểm thử xác thực, lỗi và hiệu năng của endpoint.
4. Phê duyệt version theo quyền được giao và phát hành sang EAS.
5. Sau rollout, ghi lại version nào đang được EAS phục vụ, timestamp, cấu hình tài nguyên và người thực hiện. Giữ version trước để rollback.

Model registry giúp truy xuất nguồn gốc; nhưng để **tái lập** một mô hình còn cần dataset snapshot, code, environment, seed, hyperparameter và runtime. Đối với mô hình dùng GPU, một số phép tính có thể vẫn không hoàn toàn deterministic, vì vậy nên ghi sai số chấp nhận được.

## 8. Triển khai mô hình thành API với PAI-EAS

### 8.1. Chọn phương thức triển khai

EAS nhận model và cấu hình phục vụ để tạo dịch vụ suy luận. Có hai hướng thường gặp:

- **Runtime/processor hỗ trợ sẵn:** phù hợp với định dạng model mà EAS hỗ trợ; giảm công xây server.
- **Custom image:** đóng gói inference server riêng nếu cần xử lý feature đặc thù, logic hậu xử lý hoặc framework không có processor phù hợp.

Để phát hành, chọn registered model/version, thao tác **Deploy in EAS**, kiểm tra cấu hình inference, chọn resource type, instance type/CPU/GPU, số instance, mạng, xác thực và địa chỉ artifact. Tài nguyên GPU có ích cho một số deep learning/LLM, nhưng mô hình logistic regression nhỏ thường chạy CPU hiệu quả hơn.

Mô hình từ `joblib` trong ví dụ cần một runtime Python tương thích. **Không coi file `model.joblib` là một API sẵn dùng**: khi chọn custom image, bạn phải cung cấp một HTTP inference server và cấu hình model path, cổng và hợp đồng request/response phù hợp. Ví dụ API bên trong container:

```python
# server.py — ví dụ giao diện inference cho custom image
import os
import joblib
import numpy as np
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI()
model = joblib.load(os.environ.get("MODEL_PATH", "/mnt/models/model.joblib"))


class PredictRequest(BaseModel):
    features: list[float] = Field(min_length=12, max_length=12)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/predict")
def predict(payload: PredictRequest):
    scores = np.asarray([payload.features], dtype=float)
    probability = float(model.predict_proba(scores)[0, 1])
    return {"score": probability, "label": int(probability >= 0.5)}
```

Một cấu hình chạy container tương ứng có thể là:

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py ./
ENV MODEL_PATH=/mnt/models/model.joblib
EXPOSE 8080
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080"]
```

`requirements.txt` cần khai báo các phiên bản tương thích của `fastapi`, `uvicorn`, `numpy`, `scikit-learn` và `joblib`; để triển khai thật, khóa phiên bản/digest và kiểm tra lỗ hổng image. Build/push image lên registry được EAS cấp quyền truy cập, đồng thời cấu hình EAS để artifact mô hình được tải/mount đúng tại `/mnt/models/model.joblib`. **Cổng, health check và route phải khớp với cấu hình custom deployment**. Đoạn trên là khung server đào tạo, chưa đủ để một lần nhấn nút tự tạo dịch vụ nếu chưa cấu hình image, mount, quyền và networking.

### 8.2. Gọi endpoint inference

Sau khi EAS ở trạng thái sẵn sàng, mở chi tiết dịch vụ để lấy **endpoint và token**. EAS có thể cung cấp địa chỉ truy cập qua Internet hoặc VPC tùy cấu hình. Đối với custom image, đường dẫn API phải khớp với đường dẫn server expose và quy tắc routing của EAS.

```bash
# EAS_INVOCATION_URL: URL đầy đủ đến route predict đã được cấu hình
# EAS_TOKEN: token truy cập lấy từ thông tin dịch vụ, lưu trong secret manager
curl -X POST "$EAS_INVOCATION_URL" \
  -H "Authorization: $EAS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"features":[0.1,1.2,-0.5,0.3,0,1.7,0.8,-0.9,0.2,1.0,-0.1,0.4]}'
```

Ví dụ response từ **server tự viết ở trên**:

```json
{"score": 0.317, "label": 0}
```

Giá trị score chỉ là ví dụ về **định dạng**, không phải kết quả được tính từ mô hình cụ thể. Với Model Gallery/LLM, schema yêu cầu và đường dẫn inference có thể hoàn toàn khác (ví dụ một API tương thích OpenAI). Hãy dùng chính mẫu gọi dịch vụ mà EAS hiển thị cho model/runtime đã chọn; không áp dụng một payload cho mọi model.

### 8.3. Tích hợp với Spring Boot

Ứng dụng Java nên giao tiếp với EAS như một dependency HTTP độc lập:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Spring Boot API
    participant E as PAI-EAS
    C->>S: POST /score
    S->>S: Validate input + dựng features
    S->>E: POST predict (token, timeout)
    E-->>S: score + label
    S->>S: Áp dụng business rule
    S-->>C: Kết quả nghiệp vụ
```

Ở Spring Boot, sử dụng `RestClient` hoặc `WebClient` phù hợp phiên bản framework, đặt endpoint/token trong cấu hình bảo mật và khai báo rõ timeout, connection pool, retry có giới hạn và circuit breaker nếu cần. Đặc biệt, **feature order** phải đúng 12 giá trị và cùng preprocessing như lúc training. Không ghi token, dữ liệu cá nhân hoặc payload nhạy cảm vào log. Với mạng nội bộ, ưu tiên đường truy cập VPC và chính sách phân quyền phù hợp; cấm truy cập công khai khi không có nhu cầu.

## 9. Giám sát suy luận và vận hành mô hình

Đưa EAS lên trạng thái `Running` mới chứng minh hạ tầng bắt đầu phục vụ; hệ thống chỉ đạt yêu cầu khi phản hồi đúng, đủ nhanh và giữ được chất lượng dữ liệu/mô hình trong thời gian vận hành.

| Nhóm metric | Quan sát | Quyết định hỗ trợ |
| --- | --- | --- |
| Dịch vụ EAS | RPS/QPS, concurrency, p50/p95/p99 latency, lỗi 4xx/5xx, timeout | Có cần scale hoặc sửa lỗi request/runtime? |
| Tài nguyên | CPU/GPU utilization, GPU memory, RAM, OOM/restart, queue | Instance quá nhỏ, memory leak hay bị nghẽn tài nguyên? |
| Độ chính xác | Metric trên dữ liệu đã gán nhãn phát sinh sau inference | Chất lượng model giảm so với baseline hay không? |
| Drift | Phân bố feature, missing values, phân bố score, schema mismatch | Dữ liệu đầu vào có khác training data hay không? |
| Chi phí | Số giờ chạy DSW/EAS, thời lượng DLC job, storage, network | Có thể dừng, giảm cấu hình hoặc tối ưu instance? |
| Phiên bản | Model version đang chạy, serving image digest, lần rollout | Nếu có lỗi có xác định được version và rollback không? |

**Phân biệt hai dạng suy giảm:** inference p99 tăng là vấn đề hiệu năng phục vụ; prediction quality giảm dù p99 tốt là vấn đề dữ liệu/mô hình. Hai loại cần metric và quy trình khắc phục khác nhau. Dự đoán không tự có nhãn đúng: muốn theo dõi độ chính xác thực phải thiết kế luồng thu nhận ground truth (ví dụ kết quả giao dịch đến sau vài ngày) và ghép với dự đoán theo ID an toàn.

Trước khi tăng số replica, xác định bottleneck: CPU/GPU, batch size, thời gian nạp model, I/O, hàng đợi hay API phụ thuộc. Với mô hình lớn, thời gian warm-up, dung lượng GPU và kích thước model làm ảnh hưởng tới cold start và autoscaling. Không đo capacity từ benchmark trên một payload duy nhất nếu lưu lượng thực có độ dài input rất khác nhau.

### Phát hành, canary và rollback

Một quy trình có thể dùng staging → smoke test → đo latency/tải → phát hành có kiểm soát → theo dõi error/latency/quality → mở rộng traffic. Cơ chế chia lưu lượng/canary phụ thuộc tính năng và cấu hình EAS tại region đang dùng; nếu không có, có thể làm ở lớp gateway hoặc ứng dụng. Giữ artifact và image của version cũ, kiểm thử đường quay lại trước khi phát hành. Khi rollback, cần xem xét tương thích feature schema và response schema, không chỉ đổi lại file model.

## 10. Bảo mật, quản trị và kiểm soát chi phí

### 10.1. Bảo mật

- **Quyền tối thiểu:** tách người xây mô hình, người phê duyệt và tài khoản thực thi; cấp RAM role/quyền OSS/ACR đúng phạm vi công việc.
- **Kho dữ liệu:** phân vùng và mã hóa OSS, kiểm soát public access, giới hạn dữ liệu nhạy cảm và retention.
- **Đường truy cập:** ưu tiên VPC/internal endpoint cho luồng backend; dùng TLS, token/secret store, rotation và audit nơi có hỗ trợ.
- **Chuỗi cung ứng:** pin image digest, scan dependencies, kiểm soát ai có thể ghi artifact; không nạp `pickle`/`joblib` từ nguồn không tin cậy.
- **Nội dung suy luận:** validate schema, kích thước payload, timeout, rate limit, loại bỏ log có dữ liệu riêng tư; với LLM cần thêm kiểm soát prompt injection và nội dung đầu ra phù hợp nghiệp vụ.

### 10.2. Chi phí

Chi phí cần xét theo **toàn vòng đời**: compute thử nghiệm DSW, thời gian DLC chạy CPU/GPU, tài nguyên EAS chạy liên tục, lưu trữ OSS/NAS, băng thông, log và giám sát. Tạo cảnh báo ngân sách; dừng DSW instance khi không sử dụng, tránh để EAS service thử nghiệm chạy qua đêm, chọn quota và instance phù hợp với footprint của model. Dừng compute không đồng nghĩa xóa phí lưu trữ còn tồn tại; kiểm tra từng dịch vụ liên quan trước khi kết luận hết phát sinh phí.

| Vấn đề | Gợi ý thực hành |
| --- | --- |
| Notebook GPU để nhàn rỗi | Dừng DSW instance sau phiên nghiên cứu, lưu code/artifact ra storage bền vững |
| Nhiều DLC job lặp lại vì lỗi dữ liệu | Chạy smoke test nhỏ, validate schema và quyền OSS trước huấn luyện lớn |
| EAS luôn chạy ở cấu hình quá lớn | Benchmark inference và chọn số replica, CPU/GPU, autoscaling theo SLO |
| Lưu nhiều checkpoint không cần thiết | Gắn vòng đời OSS phù hợp yêu cầu audit, giữ model release và checkpoint cần phục hồi |
| Không truy xuất chi phí theo dự án | Gắn tag thống nhất cho workspace, job và tài nguyên có hỗ trợ |

## 11. Tình huống thực tế và cách xử lý

**Tình huống A — DLC job không đọc được OSS:** kiểm tra region, bucket/prefix, RAM/service-linked role, quyền mount và mạng. Đừng vội tăng CPU/GPU khi lỗi nguồn dữ liệu hoặc permission chưa được xử lý.

**Tình huống B — Model tốt trong Notebook nhưng tệ trên EAS:** so sánh version artifact, thứ tự feature, scaler/encoder, dtype, missing value, runtime dependencies và tập request thực tế. Đặc biệt, cần đưa preprocessing vào cùng pipeline hoặc chia sẻ đúng phiên bản code biến đổi feature.

**Tình huống C — EAS phản hồi chậm dù CPU thấp:** kiểm tra hàng đợi, batch, network, external dependency, thời gian tokenize/preprocess và giới hạn concurrency; GPU có thể nghẽn memory hoặc memory bandwidth dù chỉ số CPU thấp.

**Tình huống D — Có model v2 và muốn thay v1:** đăng ký v2 riêng, đánh giá metric offline lẫn online, phê duyệt, cập nhật deployment và lưu dấu version. Không ghi đè artifact v1 ở cùng URI vì sẽ phá khả năng rollback và audit.

**Tình huống E — DSW đóng nhưng hóa đơn vẫn tăng:** kiểm tra DLC job còn chạy, EAS service còn giữ instance, OSS/NAS và log còn tính phí, cùng các resource pool đã mua. Mỗi thành phần có cơ chế tính phí riêng.

## 12. Bài thực hành tích hợp và tiêu chí nghiệm thu

**Đề bài:** xây dựng proof-of-concept mô hình phân loại đơn giản, triển khai inference cho một API Spring Boot trên Alibaba Cloud.

1. Kích hoạt PAI và tạo workspace với quyền RAM phù hợp; chuẩn bị OSS, phân loại tài nguyên CPU/GPU và ước tính chi phí.
2. Mở DSW và chạy `train.py` để có `model.joblib` và `metrics.json`; ghi nhận runtime và seed.
3. Chạy lại mã tương đương bằng một DLC job có output lưu bền vững; lấy job ID, log, metric và kiểm tra artifact tồn tại trên OSS.
4. Đăng ký `conversion-classifier` version `v1` trong Model Management, gắn URI model và metric; giữ trạng thái chờ review đến khi đạt tiêu chí nhóm.
5. Tạo custom serving image hoặc chọn processor phù hợp, triển khai vào EAS staging; kiểm tra health, request hợp lệ, input sai schema và token sai.
6. Gọi endpoint từ Spring Boot với timeout và secret quản lý đúng; đánh giá p95 latency, tỷ lệ lỗi, footprint của inference service.
7. Mô phỏng v2 có thay đổi được kiểm soát, ghi tài liệu so sánh, thử promotion và rollback; dọn tài nguyên tính phí sau thực hành.

**Sản phẩm bàn giao tối thiểu** là tài liệu nêu rõ: workspace/region, mã và commit, image/runtime, source dữ liệu, job ID, dataset/model version, URI artifact, metrics, cấu hình EAS, mẫu gọi endpoint, latency/error, phân quyền và chi phí thử nghiệm. Tiêu chí đạt là mỗi bước có thể kiểm chứng được; model được phục vụ với schema nhất quán và có kế hoạch quay lại version trước khi xảy ra lỗi.

### Câu hỏi tự kiểm tra

1. Vì sao không nên dùng DSW Notebook chạy liên tục như endpoint suy luận production, và thành phần nào phù hợp hơn?
2. Khác biệt giữa **một training job DLC** và **một phiên bản trong Model Management** là gì?
3. Mô hình v2 có ROC-AUC offline cao hơn nhưng p99 inference gấp ba lần v1. Bạn cần những số liệu nào để quyết định rollout?
4. Một mô hình chạy chính xác trong DSW nhưng EAS báo lỗi `ModuleNotFoundError`. Bạn sẽ đối chiếu những thành phần nào?
5. Tại sao chỉ thay đổi feature schema vẫn có thể khiến rollback về model cũ thất bại?
6. Chi phí nào có thể tiếp tục phát sinh sau khi training job hoàn tất?

## 13. Tài liệu tham khảo chính thức

- [Alibaba Cloud — What is Platform for AI (PAI)?](https://www.alibabacloud.com/help/en/pai/product-overview/what-is-machine-learning-platform-for-ai/): tổng quan mô-đun của PAI.
- [Alibaba Cloud — Get started with PAI](https://www.alibabacloud.com/help/en/pai/product-overview/getting-started-pai): kích hoạt, workspace và các workflow thông dụng.
- [Alibaba Cloud — Key concepts](https://www.alibabacloud.com/help/en/pai/product-overview/terms): workspace, resource, dataset, model và các thành phần quản trị.
- [Alibaba Cloud — Create a training job](https://www.alibabacloud.com/help/en/pai/create-a-training-task): cấu hình DLC, tài nguyên, nguồn dữ liệu và lệnh chạy.
- [Alibaba Cloud — Register and manage models](https://www.alibabacloud.com/help/en/pai/register-and-manage-models): đăng ký model, phiên bản, metric và phát hành sang EAS.
- [Alibaba Cloud — Version approval and event triggers](https://www.alibabacloud.com/help/en/pai/model-version-approval-status-and-events): phê duyệt phiên bản và sự kiện theo trạng thái.
- [Alibaba Cloud — EAS quick start](https://www.alibabacloud.com/help/en/pai/product-overview/eas-quick-start): triển khai, endpoint và token của dịch vụ suy luận.
- [Alibaba Cloud — Billing FAQ for PAI](https://www.alibabacloud.com/help/en/pai/faq-about-billing): phạm vi các khoản phí và điều kiện dừng tính phí.

**Điểm cần ghi nhớ:** PAI cung cấp các công cụ để tách rõ nghiên cứu (DSW/Designer), chạy huấn luyện (DLC), quản trị bản mô hình (Model Management) và vận hành suy luận (EAS). Giá trị của một pipeline ML trên cloud nằm ở **dữ liệu và artifact có thể truy xuất, phiên bản được kiểm chứng, endpoint có khả năng vận hành và hệ thống giám sát được chất lượng lẫn chi phí**, chứ không chỉ ở việc chạy xong một script huấn luyện.
