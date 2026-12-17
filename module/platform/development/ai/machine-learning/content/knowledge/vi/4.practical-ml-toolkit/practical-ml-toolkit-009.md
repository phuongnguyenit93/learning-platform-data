# Lưu mô hình cùng tiền xử lý, metadata và phiên bản thư viện

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích vì sao một mô hình học máy đã huấn luyện phải được lưu **cùng các bước tiền xử lý** đã dùng khi huấn luyện.
2. Đóng gói bộ tiền xử lý và bộ dự đoán thành một **scikit-learn Pipeline**, sau đó lưu và tải lại một phiên bản cụ thể.
3. Thiết kế **metadata** đủ để nhận diện mô hình, đối chiếu schema đầu vào, truy vết dữ liệu/đánh giá và xác định phiên bản thư viện tương thích.
4. Kiểm tra tính toàn vẹn, kết quả dự đoán sau khi tải, những trường hợp đầu vào bất thường và điều kiện triển khai an toàn.
5. Phân biệt **khả năng tải lại mô hình** với **khả năng tái lập quy trình huấn luyện** và **khả năng khái quát hóa trên dữ liệu mới**.

Bài thuộc chương **Công cụ thực hành** của module **AI_MACHINE_LEARNING**. Trong quy trình chuyển bài toán thực tế thành tác vụ học máy, chuẩn bị dữ liệu, tạo đặc trưng, huấn luyện mô hình cổ điển và phân tích sai số, việc **lưu được đúng toàn bộ phép biến đổi của đầu vào** là điều kiện để dự đoán khi triển khai còn mang ý nghĩa giống lúc đánh giá.

## 1. Vì sao chỉ lưu bộ phân loại là chưa đủ?

Giả sử ta dự đoán nguy cơ một người học ngừng hoạt động trong 14 ngày tới. Dữ liệu đầu vào có:

| Trường | Ví dụ | Xử lý khi huấn luyện |
|---|---|---|
| \`so_phien_7_ngay\` | 3 | Điền giá trị thiếu theo trung vị, chuẩn hóa theo thống kê train |
| \`diem_quiz_gan_nhat\` | 72,0 | Điền giá trị thiếu theo trung vị, chuẩn hóa theo thống kê train |
| \`kenh_dang_ky\` | \`web\`, \`mobile\`, \`doi_tac\` | Điền giá trị thiếu rồi one-hot encode |

Trong ví dụ giả định, nhãn 1 biểu thị **có nguy cơ ngừng hoạt động**; nhãn 0 là không. Các biến và nhãn được xác định tại những thời điểm khác nhau: đặc trưng phải có sẵn ở thời điểm dự đoán, còn nhãn phải được xác minh sau cửa sổ 14 ngày.

Nếu chỉ lưu hệ số của logistic regression mà bỏ bộ tiền xử lý, hệ thống dự đoán có thể:

- Chuẩn hóa bằng **trung bình và độ lệch chuẩn khác** so với khi train.
- Đổi thứ tự các cột sau one-hot encoding, khiến hệ số gắn với nhầm đặc trưng.
- Điền dữ liệu thiếu theo thống kê hiện tại thay vì giá trị đã học từ tập train.
- Không biết xử lý danh mục mới, hoặc âm thầm hiểu nhầm giá trị/đơn vị đầu vào.

Mô hình có thể vẫn trả về một xác suất hợp lệ từ 0 đến 1 nhưng đó là kết quả trên **không gian đặc trưng sai**. Đây là một dạng sai lệch **training–serving skew**.

Giải pháp thông dụng trong học máy dạng bảng là đóng gói bộ tiền xử lý và mô hình thành **một pipeline được fit trên tập train**, rồi lưu *đối tượng pipeline đã fit* cùng metadata và thông tin môi trường.

## 2. Đóng gói cái gì thành một phiên bản mô hình?

Một gói mô hình nên phân biệt rõ **đối tượng phục vụ dự đoán** và **thông tin phục vụ quản lý**:

| Thành phần | Cần lưu gì? | Vai trò |
|---|---|---|
| **Pipeline đã fit** | Imputer, scaler, encoder, bộ chọn đặc trưng (nếu có), estimator và các trạng thái đã học | Biến đầu vào thô thành dự đoán nhất quán |
| **Schema đầu vào** | Tên, thứ tự, kiểu dữ liệu, ý nghĩa, đơn vị, phạm vi hợp lệ, chính sách giá trị thiếu/danh mục lạ | Kiểm soát hợp đồng dữ liệu giữa bên gửi và mô hình |
| **Định nghĩa đầu ra** | Ý nghĩa nhãn 0/1, thứ tự lớp, đơn vị dự báo hoặc ngưỡng ra quyết định | Tránh đảo nghĩa kết quả |
| **Metadata huấn luyện** | Mã phiên bản, ngày tạo, dữ liệu/đoạn thời gian sử dụng, cách chia train/validation/test, thuật toán, tham số chính | Truy vết quá trình xây dựng |
| **Bằng chứng đánh giá** | Baseline, metric trên tập độc lập, phân tích lỗi, giới hạn đánh giá, tiêu chí chấp nhận | Quyết định có phù hợp để dùng không |
| **Môi trường thực thi** | Python, scikit-learn, NumPy, SciPy, pandas, joblib và các phụ thuộc liên quan | Tạo môi trường có khả năng tải lại tương thích |
| **Thông tin toàn vẹn và phát hành** | SHA-256 của tệp mô hình, nguồn artifact đáng tin, mã lần phát hành | Phát hiện tệp bị thay đổi và quản lý rollback |

**Pipeline không thay thế metadata**, và metadata không chứa đủ trạng thái để thay thế pipeline. Ví dụ, tên “StandardScaler” không lưu được các giá trị \`mean_\` và \`scale_\` đã học; ngược lại, một pipeline có đủ thống kê nhưng không tự giải thích dữ liệu huấn luyện được lấy từ thời điểm nào hoặc xác suất 1 đại diện cho điều gì.

Đối với ứng dụng thực, một cách tổ chức đơn giản là giữ từng **release bất biến** trong thư mục riêng:

~~~text
artifacts/
  risk-v1/
    pipeline.joblib        # Pipeline đã fit
    metadata.json          # Schema, nguồn gốc, phiên bản, hash, metric
    # Thông tin môi trường/lockfile do hệ thống phát hành quản lý
~~~

Tên \`risk-v1\` chỉ là ví dụ. Nếu thay pipeline, schema, nhãn đích, ngưỡng hoặc môi trường thực thi theo cách ảnh hưởng hành vi, phải tạo **phiên bản phát hành có thể truy vết**. Trong sản phẩm thực tế, khóa môi trường và metadata có thể được quản lý bằng hệ thống model registry hoặc công cụ build thay vì lưu thủ công.

## 3. Dùng Pipeline và ColumnTransformer đúng cách

**Pipeline** của scikit-learn chạy các bước theo thứ tự: các bước đầu biến đổi đặc trưng, bước cuối fit/predict bằng estimator. **ColumnTransformer** cho phép một nhánh xử lý cột số và nhánh khác xử lý cột danh mục.

~~~mermaid
flowchart TD
    A["Dữ liệu đầu vào thô<br/>đúng schema và đơn vị"] --> B["ColumnTransformer đã fit"]
    B --> C["Nhánh số<br/>SimpleImputer → StandardScaler"]
    B --> D["Nhánh danh mục<br/>SimpleImputer → OneHotEncoder"]
    C --> E["Ghép đặc trưng theo cấu hình đã học"]
    D --> E
    E --> F["LogisticRegression đã fit"]
    F --> G["Xác suất theo thứ tự classes_"]
    G --> H["Ngưỡng quyết định và thông tin phiên bản"]
~~~

Các bước trong pipeline được **fit chỉ trên train**, sau đó \`transform\` trên validation/test và đầu vào mới bằng đúng thống kê đã học. Tránh quy trình sai sau:

~~~text
SAI:  fit imputer/scaler/encoder trên toàn bộ dữ liệu
      → chia train/test → huấn luyện → đánh giá

ĐÚNG: chia dữ liệu theo chiến lược đánh giá
      → fit toàn bộ pipeline trên train
      → dự đoán/evaluate trên validation/test chưa dùng để fit
      → lưu pipeline đã fit cùng metadata
~~~

Với dữ liệu dự báo tương lai, phép chia theo **thời gian** và quy tắc tạo đặc trưng tại thời điểm dự đoán thường cần thiết. Phép chia ngẫu nhiên chỉ phù hợp khi giả định độc lập và phân phối ổn định tương đối có cơ sở.

## 4. Ví dụ đầy đủ: huấn luyện và lưu mô hình

Ví dụ dưới đây dùng **dữ liệu mô phỏng** để minh họa việc lưu artifact. Nhãn mô phỏng được tạo từ quy tắc xác suất đơn giản; số liệu đánh giá **không đại diện cho chất lượng dự báo trên nền tảng thật**.

Giả định có sẵn Python cùng \`numpy\`, \`pandas\`, \`scipy\`, \`scikit-learn\` và \`joblib\` trong cùng môi trường. Đặt mã sau vào \`train_and_save.py\` trong dự án thực hành nếu muốn chạy độc lập.

~~~python
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
import json
import platform

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# (1) Dữ liệu minh họa, không chứa hồ sơ người học thật.
rng = np.random.default_rng(42)
n = 300
X = pd.DataFrame({
    "so_phien_7_ngay": rng.integers(0, 12, n).astype(float),
    "diem_quiz_gan_nhat": rng.uniform(0, 100, n),
    "kenh_dang_ky": rng.choice(["web", "mobile", "doi_tac"], n),
})
X.loc[[4, 22, 115], "diem_quiz_gan_nhat"] = np.nan

# Tạo nhãn mô phỏng: 1 = ngừng hoạt động trong 14 ngày tiếp theo.
score_for_simulation = X["diem_quiz_gan_nhat"].fillna(50).to_numpy()
logit = (
    1.4
    - 0.33 * X["so_phien_7_ngay"].to_numpy()
    - 0.022 * score_for_simulation
    + 0.45 * (X["kenh_dang_ky"] == "doi_tac").to_numpy()
)
y = rng.binomial(1, 1.0 / (1.0 + np.exp(-logit)))

numeric_cols = ["so_phien_7_ngay", "diem_quiz_gan_nhat"]
category_cols = ["kenh_dang_ky"]
feature_cols = numeric_cols + category_cols

# (2) Ví dụ đơn giản: chia ngẫu nhiên cho dữ liệu tổng hợp.
X_train, X_test, y_train, y_test = train_test_split(
    X[feature_cols],
    y,
    test_size=0.25,
    random_state=42,
    stratify=y,
)

# (3) Tiền xử lý được đưa vào cùng pipeline với mô hình.
number_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])
category_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore")),
])
preprocess = ColumnTransformer([
    ("numeric", number_pipeline, numeric_cols),
    ("category", category_pipeline, category_cols),
])
model = Pipeline([
    ("preprocess", preprocess),
    ("classifier", LogisticRegression(max_iter=500, random_state=42)),
])

# (4) Fit trên train. Thống kê tiền xử lý được học tại đây.
model.fit(X_train, y_train)
positive_class_index = list(
    model.named_steps["classifier"].classes_
).index(1)
prob_test = model.predict_proba(X_test)[:, positive_class_index]
holdout_auc = float(roc_auc_score(y_test, prob_test))

# (5) Lưu đúng một phiên bản pipeline đã fit.
release_dir = Path("artifacts/risk-v1")
release_dir.mkdir(parents=True, exist_ok=True)
model_path = release_dir / "pipeline.joblib"
joblib.dump(model, model_path)

def sha256_file(path):
    digest = sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

# (6) Metadata có thể đọc mà không phải thực thi tệp pickle.
metadata = {
    "artifact_schema_version": 1,
    "model_name": "student_inactivity_demo",
    "model_version": "1.0.0",
    "created_at_utc": datetime.now(timezone.utc).isoformat(),
    "target": "ngung_hoat_dong_trong_14_ngay",
    "positive_class": 1,
    "classes": model.named_steps["classifier"].classes_.tolist(),
    "decision_threshold": 0.5,  # Chỉ là ngưỡng minh họa.
    "feature_columns": feature_cols,
    "numeric_columns": numeric_cols,
    "categorical_columns": category_cols,
    "units": {
        "so_phien_7_ngay": "số phiên trong 7 ngày",
        "diem_quiz_gan_nhat": "điểm từ 0 đến 100",
    },
    "unknown_category_policy": "one-hot: ignore",
    "train_data_reference": "synthetic-v1-seed-42",
    "split": "random 75/25, stratified, seed=42 (demo only)",
    "holdout_metrics": {"roc_auc": round(holdout_auc, 4)},
    "versions": {
        "python": platform.python_version(),
        "scikit-learn": version("scikit-learn"),
        "numpy": version("numpy"),
        "scipy": version("scipy"),
        "pandas": version("pandas"),
        "joblib": version("joblib"),
    },
    "model_sha256": sha256_file(model_path),
}
metadata_path = release_dir / "metadata.json"
metadata_path.write_text(
    json.dumps(metadata, ensure_ascii=False, indent=2, sort_keys=True),
    encoding="utf-8",
)
print("Saved:", model_path, metadata_path)
print("Holdout ROC-AUC (synthetic):", round(holdout_auc, 4))
~~~

Lưu ý với ví dụ:

- \`SimpleImputer\` và \`StandardScaler\` được **fit như bộ phận của pipeline**, không fit riêng trên toàn bộ dữ liệu.
- \`OneHotEncoder(handle_unknown="ignore")\` giúp tránh lỗi ngay khi gặp danh mục chưa thấy lúc huấn luyện. Tuy nhiên, một danh mục mới sẽ được mã hóa bằng các giá trị 0 cho nhánh one-hot tương ứng; sự xuất hiện liên tục của danh mục mới vẫn cần **theo dõi drift**.
- \`classes_\` cho biết thứ tự cột của \`predict_proba\`. Không tự mặc định cột cuối hay cột đầu là nhãn cần cảnh báo khi chưa kiểm tra nhãn lớp thực tế.
- \`decision_threshold=0.5\` chỉ là **ví dụ minh họa**; một ngưỡng triển khai nên được chọn bằng dữ liệu validation và chi phí cảnh báo/bỏ sót, rồi đánh giá trên test độc lập.
- Cách \`train_test_split\` ở đây minh họa cú pháp trên dữ liệu tổng hợp. Trong sản phẩm dự báo hành vi tương lai, thường cần chia theo thời điểm hoặc theo người học và loại bỏ mọi đặc trưng chứa thông tin đến từ tương lai.

## 5. Tải lại mô hình: kiểm tra trước khi dự đoán

Các bước khi phục vụ dự đoán:

1. Chỉ nhận artifact từ **nguồn phát hành đã xác minh**.
2. Đọc metadata, kiểm tra phiên bản môi trường và đối chiếu checksum với release đã được phê duyệt.
3. Sau các bước xác minh, tải pipeline bằng thư viện đã được ghim phiên bản phù hợp.
4. Kiểm tra tên cột, thứ tự, kiểu/đơn vị và miền giá trị của đầu vào.
5. Dự đoán; lấy đúng cột xác suất của **lớp 1**, áp dụng ngưỡng đã quản lý như một phần phiên bản.

Ví dụ \`load_and_predict.py\` dưới đây giả định \`artifacts/risk-v1\` vừa được tạo bằng mã trước đó và **đã được tin cậy về nguồn gốc**:

~~~python
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
import json
import platform

import joblib
import pandas as pd

release_dir = Path("artifacts/risk-v1")
model_path = release_dir / "pipeline.joblib"
metadata_path = release_dir / "metadata.json"
metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

def sha256_file(path):
    digest = sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

if metadata["artifact_schema_version"] != 1:
    raise RuntimeError("Không nhận diện phiên bản metadata.")

if platform.python_version() != metadata["versions"]["python"]:
    raise RuntimeError("Phiên bản Python không khớp môi trường huấn luyện.")

for package in ("scikit-learn", "numpy", "scipy", "pandas", "joblib"):
    if version(package) != metadata["versions"][package]:
        raise RuntimeError(f"Phiên bản thư viện không khớp: {package}")

if sha256_file(model_path) != metadata["model_sha256"]:
    raise RuntimeError("Checksum tệp pipeline không khớp metadata.")

# CHỈ tải model từ nguồn đáng tin cậy: joblib.load dùng pickle.
model = joblib.load(model_path)

example = pd.DataFrame([{
    "so_phien_7_ngay": 3,
    "diem_quiz_gan_nhat": 72.0,
    "kenh_dang_ky": "web",
}])
expected_cols = metadata["feature_columns"]
if list(example.columns) != expected_cols:
    raise ValueError("Tên/thứ tự cột đầu vào khác schema được phát hành.")

for col in metadata["numeric_columns"]:
    if not pd.api.types.is_numeric_dtype(example[col]):
        raise TypeError(f"Trường {col} phải là số hoặc NaN.")

if (example["so_phien_7_ngay"].dropna() < 0).any():
    raise ValueError("Số phiên không được âm.")
if (~example["diem_quiz_gan_nhat"].dropna().between(0, 100)).any():
    raise ValueError("Điểm quiz phải trong khoảng 0..100.")

classes = list(model.named_steps["classifier"].classes_)
if classes != metadata["classes"]:
    raise RuntimeError("Thứ tự nhãn trong model không khớp metadata.")
positive_idx = classes.index(metadata["positive_class"])
prob = model.predict_proba(example)[:, positive_idx]
flag = prob >= metadata["decision_threshold"]

print(f"Xác suất ngừng hoạt động (lớp 1): {prob[0]:.3f}")
print(f"Đưa vào danh sách cần hỗ trợ: {bool(flag[0])}")
~~~

Đây là một hợp đồng đầu vào tối thiểu. Khi triển khai thật, cần thêm kiểm tra kiểu cho cột danh mục, giá trị rỗng, schema theo phiên bản, số lượng bản ghi, dữ liệu ngoài miền, thời điểm ghi nhận, định dạng đầu ra và xử lý lỗi phù hợp với giao diện API.

**Một checksum đặt cùng metadata chưa chứng minh artifact đáng tin:** nếu kẻ tấn công có thể thay cả \`pipeline.joblib\` và \`metadata.json\`, họ có thể cập nhật luôn SHA-256. Chỉ số băm phát hiện thay đổi so với metadata **đã được tin cậy**. Cần thêm nguồn tải có kiểm soát, quyền ghi hạn chế, chữ ký hoặc giá trị băm xác thực từ hệ thống phát hành đáng tin cậy.

## 6. Metadata nên đủ để trả lời những câu hỏi nào?

Một tệp JSON gọn giúp đọc và kiểm tra metadata mà không cần tải bộ mô hình Python. Có thể nhóm thành các phần:

| Nhóm | Trường ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Danh tính release | \`model_name\`, \`model_version\`, \`artifact_schema_version\`, \`created_at_utc\` | Đây là gói nào? Định dạng metadata nào? |
| Đầu vào | \`feature_columns\`, kiểu và đơn vị, giá trị thiếu, danh mục không nhận diện | Dữ liệu nào được phép gửi vào? |
| Đầu ra | \`target\`, \`classes\`, \`positive_class\`, \`decision_threshold\` | Xác suất/nhãn có nghĩa là gì? |
| Dữ liệu và thí nghiệm | Mã snapshot/phiên bản tập dữ liệu, khoảng thời gian, cách chia, seed | Mô hình được tạo từ dữ liệu và phép chia nào? |
| Đánh giá | Tên chỉ số, giá trị, số mẫu, baseline, nhóm kiểm tra, phiên bản test | Từng metric được tính trên tập nào và có ý nghĩa gì? |
| Môi trường | Python và phiên bản từng package, lockfile/container digest | Môi trường nào tương thích? |
| Toàn vẹn/nguồn gốc | SHA-256 artifact, mã quy trình build, định danh nguồn phát hành | Có đúng gói đã được phê duyệt không? |
| Vận hành | Ngày hiệu lực, ràng buộc đầu vào, phiên bản ngưỡng, điều kiện rollback | Khi nào nên dùng hay ngừng dùng release? |

Metadata cần **đủ chính xác để kiểm tra được**, thay vì ghi chú mơ hồ như “dữ liệu mới nhất” hoặc “chạy trên scikit-learn mới”. Định nghĩa nhãn phải nêu rõ **điều kiện và thời điểm hình thành**. Ví dụ “ngừng hoạt động trong 14 ngày” cần làm rõ 14 ngày bắt đầu từ thời điểm nào, thế nào được coi là hoạt động, và người chưa đủ thời gian theo dõi được xử lý ra sao.

Không đưa khóa truy cập, mật khẩu, thông tin nhận dạng người học hoặc dữ liệu huấn luyện nhạy cảm vào metadata chỉ để tiện tái lập. Thay vào đó, lưu **định danh có quyền truy cập** đến snapshot dữ liệu và quy trình tạo đặc trưng.

## 7. Quản lý phiên bản: ba thứ dễ bị nhầm lẫn

**Phiên bản mô hình** mô tả *hành vi/đầu ra* của một release. **Phiên bản thư viện** mô tả *mã và phụ thuộc dùng để thực thi*. **Phiên bản dữ liệu** mô tả *bằng chứng mô hình đã học từ đâu*.

| Cần quản lý | Ví dụ | Nếu thay đổi thì sao? |
|---|---|---|
| Phiên bản mô hình | \`risk-v1\`, \`1.0.0\` | Khả năng thay đổi hệ số, tiền xử lý, schema, ngưỡng và kết quả dự đoán |
| Phiên bản Python/thư viện | Python, scikit-learn, NumPy, SciPy, pandas, joblib | Có thể không tải được artifact, thay đổi định dạng nội bộ hoặc kết quả tính toán |
| Phiên bản dữ liệu | \`snapshot-2026-10\`, định nghĩa nhãn, thời điểm cắt dữ liệu | Khi tái huấn luyện, mô hình học trên các ví dụ hoặc nhãn khác |
| Phiên bản mã huấn luyện | Commit của code và cấu hình siêu tham số | Thay đổi cách làm sạch, chia tập, khởi tạo ngẫu nhiên hoặc thuật toán |
| Phiên bản hợp đồng API | \`risk-input-v1\`, \`risk-output-v1\` | Bên sử dụng cần gửi/đọc trường dữ liệu khác đi |

Với \`joblib\` và \`pickle\`, các đối tượng scikit-learn **không có bảo đảm tương thích giữa các phiên bản scikit-learn**. Không nên suy ra mô hình được lưu ở một phiên bản sẽ tải và cho kết quả đúng ở phiên bản khác. Cách an toàn nhất là dựng môi trường tương thích với môi trường huấn luyện, kiểm thử lại trước khi nâng cấp và khi cần thì tái huấn luyện hoặc xuất artifact mới.

Một \`requirements.txt\` ghi phiên bản cụ thể là bước khởi đầu; trong môi trường cần tái lập nghiêm ngặt, có thể dùng **lockfile có hash**, image container bất biến, thông tin kiến trúc/OS và mã nguồn thí nghiệm. \`pip freeze\` liệt kê các package đã cài nhưng **không đủ một mình** để mô tả mọi yếu tố môi trường như hệ điều hành, thư viện hệ thống, phần cứng hay cấu hình runtime.

Không nên tùy tiện sửa trường \`versions\` trong metadata để làm cho một môi trường mới “khớp”. Phiên bản đã lưu là **bằng chứng lịch sử** của lần train; muốn nâng môi trường, phải kiểm thử và phát hành một gói mới có thể kiểm chứng.

## 8. Chọn định dạng lưu: joblib, pickle, skops hay ONNX?

| Định dạng | Điểm phù hợp | Giới hạn cần nhớ |
|---|---|---|
| \`joblib\` | Thuận tiện lưu/khôi phục đối tượng Python và Pipeline scikit-learn, thường dùng với dữ liệu NumPy lớn | Dựa trên cơ chế pickle; **không tải nội dung không đáng tin**; có rủi ro tương thích phiên bản |
| \`pickle\` | Chuẩn tuần tự hóa đối tượng Python, linh hoạt với nhiều kiểu dữ liệu | Có thể thực thi mã khi deserialize; không phải định dạng trao đổi an toàn hay ổn định xuyên phiên bản |
| \`skops.io\` | Được thiết kế để kiểm tra/kiểm soát các kiểu đối tượng trước khi tải mô hình scikit-learn | Không mặc nhiên hỗ trợ mọi custom transformer; vẫn phải đánh giá và tin cậy các kiểu được chấp nhận |
| **ONNX** | Phù hợp với triển khai suy luận không cần runtime Python/scikit-learn trong một số trường hợp | Không phải mọi estimator/transformer đều chuyển đổi được; cần kiểm tra tương đương số học và hợp đồng input/output |
| Định dạng riêng của thư viện | Có thể phù hợp với một estimator cụ thể | Thường không tự lưu toàn bộ tiền xử lý ngoài estimator; phải quản lý các bước phụ thuộc riêng |

Chọn định dạng theo **thành phần cần phục vụ, môi trường triển khai, giới hạn bảo mật và khả năng kiểm chứng kết quả**. Không coi việc xuất được tệp là bằng chứng mô hình đã triển khai đúng.

**Quy tắc bảo mật:** Tệp \`pickle\`/\`joblib\` có thể chứa payload gây thực thi mã khi tải. Không dùng \`joblib.load\` hoặc \`pickle.load\` trên tệp do người dùng không đáng tin gửi lên. SHA-256 chỉ giúp nhận diện nội dung; nó không biến tệp nguy hiểm thành an toàn. Một cách tiếp cận giảm rủi ro là giới hạn nguồn artifact, chỉ cho phép hệ thống build có quyền ghi, xác minh chữ ký/nguồn gốc và dùng môi trường thực thi hạn chế đặc quyền.

## 9. Kiểm thử một artifact trước khi đưa vào sử dụng

Một bài toán học máy cần đánh giá **mô hình và quy trình dữ liệu**, còn một gói phát hành cần được kiểm tra thêm khả năng tái sử dụng. Có ít nhất năm nhóm kiểm tra:

1. **Round-trip:** Cùng một batch đầu vào, pipeline trước khi lưu và pipeline tải lại phải cho xác suất tương đương trong sai số số học được chấp nhận.
2. **Hợp đồng đầu vào:** Đầu vào thiếu cột, trùng cột, sai thứ tự, sai kiểu, giá trị ngoài miền hoặc danh mục mới phải được xử lý theo chính sách rõ ràng; có trường hợp phải từ chối.
3. **Hợp đồng đầu ra:** Đúng tên lớp, thứ tự xác suất, ngưỡng và kiểu dữ liệu trả về. Ví dụ \`predict_proba\` trả xác suất theo \`classes_\`, không theo chú thích do người viết mã tự đoán.
4. **Môi trường và tính toàn vẹn:** Chạy trong môi trường đã ghim, xác minh release và không tải artifact không tin cậy.
5. **Chất lượng ngoài mẫu và giám sát:** So với baseline bằng test độc lập, kiểm tra sai số theo nhóm/thời gian, theo dõi drift và đặt điều kiện rollback khi hiệu năng giảm.

Một kiểm tra round-trip ngắn, chạy **chỉ với mô hình vừa được huấn luyện/lưu từ nguồn đáng tin**:

~~~python
import joblib
import numpy as np

before = model.predict_proba(X_test)
restored = joblib.load(model_path)
after = restored.predict_proba(X_test)
np.testing.assert_allclose(before, after, rtol=1e-12, atol=1e-12)
print("Round-trip PASS")
~~~

Đoạn trên dùng lại biến \`model\`, \`X_test\` và \`model_path\` từ phần huấn luyện. So sánh này kiểm tra **tải lại có giữ hành vi dự đoán trên batch được thử** hay không; nó **không chứng minh** toàn bộ input có thể gặp đều hợp lệ, cũng không chứng minh mô hình khái quát hóa tốt.

### Các tình huống cần kiểm tra có chủ đích

| Ca kiểm tra | Hành vi mong đợi |
|---|---|
| Cùng một batch trước/sau lưu | Kết quả khớp trong dung sai được định nghĩa |
| Thiếu \`diem_quiz_gan_nhat\` nhưng chính sách cho phép NaN | Imputer đã fit có thể xử lý; kết quả cần được thử lại |
| Thiếu hẳn cột \`diem_quiz_gan_nhat\` | Schema validator báo lỗi, không âm thầm suy cột |
| \`kenh_dang_ky\` có giá trị mới \`api\` | Encoder xử lý theo \`handle_unknown="ignore"\`, đồng thời hệ thống ghi nhận tỷ lệ giá trị mới |
| \`so_phien_7_ngay=-3\` hoặc điểm quiz \`125\` | Từ chối giá trị ngoài miền đã định nghĩa |
| Thay đổi thứ tự hay tên cột trong request | Từ chối hoặc ánh xạ rõ ràng theo hợp đồng, không dựa vào vị trí ngầm định |
| Môi trường có phiên bản package khác | Không tự tải; kiểm thử tương thích/đóng gói release mới |
| SHA-256 khác bản đã phê duyệt | Chặn tải và kiểm tra nguồn artifact |
| Xác suất theo lớp bị đảo | Phát hiện qua \`classes_\` và so schema đầu ra |

## 10. Tái lập và tổng quát hóa là hai việc khác nhau

Ba khái niệm thường bị đồng nhất:

**Tải lại (reloading):** Có một artifact đã fit, mở trong môi trường phù hợp và dự đoán giống như trước khi lưu.

**Tái lập huấn luyện (reproducibility):** Có thể chạy lại quy trình từ dữ liệu, mã và cấu hình phiên bản để thu được kết quả đủ tương đương theo tiêu chí định trước. Cần ghi cả seed, cách chia tập, dữ liệu gốc/snapshot, biến đổi dữ liệu, siêu tham số và môi trường; một số thuật toán hoặc môi trường song song vẫn có yếu tố không xác định.

**Khái quát hóa (generalization):** Mô hình hoạt động tốt trên dữ liệu **chưa dùng để fit hoặc chọn mô hình**, đến từ tình huống dự kiến khi sử dụng. Một mô hình tái lập hoàn hảo nhưng đã học rò rỉ nhãn từ tương lai vẫn có thể thất bại ở thực tế.

Ví dụ: một model dự báo khả năng ngừng học được huấn luyện từ “tổng số lần truy cập trong 14 ngày sau thời điểm dự đoán” có thể đạt kết quả kiểm thử cao. Pipeline được lưu đúng và mọi package đều ghim phiên bản **không giải quyết được rò rỉ dữ liệu** này. Việc khắc phục phải bắt đầu từ cách xác định mốc dự đoán và tạo đặc trưng.

Khi đánh giá mô hình từ một release, cần biết rõ:

- **Mục tiêu:** phân loại, hồi quy, xếp hạng... và tiêu chí quyết định thực tế.
- **Đơn vị dự đoán:** người học, phiên học, cặp (người học, bài học), v.v.
- **Cách chia dữ liệu:** theo thời gian, theo người dùng hoặc theo nhóm liên quan.
- **Thước đo:** ví dụ ROC-AUC/PR-AUC và precision/recall theo ngưỡng cho bài toán nhị phân; MAE/RMSE cho hồi quy.
- **Baseline và phân tích lỗi:** theo giai đoạn, nhóm người dùng, tình trạng thiếu dữ liệu và phân phối đầu vào.

Lưu các yếu tố trên trong metadata hoặc tham chiếu đến một báo cáo đánh giá bất biến; không cần nhồi toàn bộ báo cáo vào tệp JSON.

## 11. Quy trình phát hành và rollback đề xuất

Một quy trình tối thiểu có thể tổ chức như sau:

1. **Chốt dữ liệu và mục tiêu:** Xác định snapshot, cửa sổ nhãn, danh sách cột, đơn vị và cách chia train/validation/test.
2. **Fit đúng pipeline:** Tiền xử lý nằm trong estimator pipeline; chỉ fit trên train, tune bằng validation hoặc cross-validation thích hợp.
3. **Đánh giá trước phát hành:** Kiểm tra baseline, metric chính, độ ổn định theo nhóm/thời gian và ngưỡng ra quyết định; giữ test cuối độc lập.
4. **Xuất release bất biến:** Lưu pipeline, metadata, phiên bản Python/thư viện, định danh mã/dữ liệu và digest; bảo vệ quyền ghi.
5. **Kiểm tra round-trip trong môi trường phục vụ:** Xác minh nguồn artifact, schema, checksum, class mapping, dự đoán trên dữ liệu kiểm tra và hiệu năng tối thiểu.
6. **Phát hành có thể quay lui:** Ghi lại release nào đang phục vụ, giữ release đã được phê duyệt trước đó và hỗ trợ chuyển về release cũ nếu phát sinh lỗi.
7. **Giám sát sau phát hành:** Theo dõi lỗi schema, tần suất danh mục mới, phân phối đặc trưng/dự đoán, độ trễ, tỷ lệ cảnh báo và chỉ số chất lượng khi nhãn đến sau.

**Tính bất biến là một quy tắc vận hành quan trọng:** Không ghi đè \`risk-v1/pipeline.joblib\` trong lúc các tiến trình đang dùng release đó. Hãy tạo phiên bản mới ở vị trí riêng, xác minh đủ hai tệp và tham chiếu đáng tin, rồi mới chuyển cơ chế phục vụ sang bản mới bằng thao tác phát hành có kiểm soát. Nếu bước xuất nhiều tệp có thể bị ngắt giữa chừng, dùng staging và một bước chuyển release hoàn chỉnh để tránh trạng thái pipeline và metadata lệch phiên bản.

## 12. Những nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Lưu \`LogisticRegression\` là đủ.” | Nếu có tiền xử lý đã học, phải lưu/khôi phục nó cùng mô hình hoặc bảo đảm tái tạo được **cùng tham số** và thứ tự đặc trưng. |
| “Dùng \`StandardScaler()\` mới ở nơi dự đoán sẽ giống train.” | Scaler chưa fit hoặc fit từ dữ liệu mới có thống kê khác, có thể làm sai kết quả. |
| “Chỉ cần lưu tên các cột.” | Còn cần thứ tự, kiểu, ý nghĩa/đơn vị, giá trị thiếu, danh mục và chính sách lỗi. |
| “Hash nằm cạnh model là bằng chứng an toàn.” | Hash giúp kiểm tra tính toàn vẹn **so với nguồn tin cậy**; không tự chứng minh ai đã tạo artifact. |
| “Mô hình pickle nào cũng mở được ở scikit-learn mới.” | Không có cam kết tương thích xuyên phiên bản; cần môi trường phù hợp và thử lại. |
| “Tái lập được ROC-AUC cao tức là dùng được trong tương lai.” | Cần chứng minh dữ liệu không rò rỉ, phép chia hợp lý và khả năng khái quát hóa. |
| “OneHotEncoder bỏ qua category lạ thì không cần theo dõi.” | Hệ thống vẫn có thể biến đầu vào lạ thành vector ít thông tin; cần quan sát mức độ thay đổi. |
| “Xác suất cột 1 luôn là nguy cơ.” | Cột tương ứng với thứ tự \`classes_\`; đối chiếu với ý nghĩa nhãn trong metadata. |
| “Lưu model là xong quy trình triển khai.” | Còn cần kiểm chứng, hợp đồng dữ liệu, bảo mật, release/rollback và giám sát. |

## 13. Bài tập vận dụng

### Bài 1 — Chẩn đoán sai lệch khi triển khai

Một mô hình hồi quy dự đoán thời gian luyện tập đã được train với \`SimpleImputer(strategy="median")\`, \`StandardScaler()\` và \`Ridge()\`. Kỹ sư chỉ lưu đối tượng \`Ridge\`, sau đó ở server fit một \`StandardScaler\` mới trên 50 yêu cầu đầu tiên.

Hãy nêu **hai nguyên nhân** khiến kết quả suy luận có thể khác khi đánh giá, và đề xuất cách sửa mà không phải đoán lại thống kê từ đầu.

### Bài 2 — Thiết kế metadata

Mô hình phân loại dùng 3 cột \`so_phien_7_ngay\`, \`diem_quiz_gan_nhat\`, \`kenh_dang_ky\`. Hãy đề xuất metadata tối thiểu để:

1. Xác định đúng ý nghĩa xác suất lớp 1.
2. Phát hiện đầu vào bị thay đổi đơn vị hoặc thứ tự cột.
3. Tạo môi trường tương thích để tải artifact.
4. Biết kết quả ROC-AUC xuất phát từ tập nào.

### Bài 3 — Tính toàn vẹn và niềm tin

Một hệ thống tải tệp \`model.joblib\` và \`metadata.json\` từ kho lưu trữ công khai. Trước khi gọi \`joblib.load\`, hệ thống đối chiếu SHA-256 của model với hash ghi trong metadata. Đã đủ để coi mô hình an toàn chưa? Vì sao?

### Bài 4 — Phân biệt ba khái niệm

Một bản phát hành được tải lại thành công, cho xác suất giống hệt trên 20 mẫu kiểm tra. Tuy nhiên, sau triển khai 3 tháng, tỷ lệ cảnh báo sai tăng mạnh. Những kết quả nào đã được xác nhận và những vấn đề nào cần điều tra tiếp?

### Gợi ý tự đối chiếu

1. Scaler trên server có \`mean_\`/\`scale_\` khác train; imputer có thể dùng trung vị khác hoặc thiếu bước xử lý; thứ tự cột cũng có thể khác. Cách sửa là lưu nguyên **pipeline đã fit**, hoặc xuất đầy đủ trạng thái và phép biến đổi từ quy trình huấn luyện chính thức rồi kiểm tra round-trip.
2. Ghi \`positive_class\`, \`classes\`, \`target\`, đơn vị và schema có thứ tự; phiên bản Python/thư viện và môi trường; định danh tập đánh giá, cách chia, thời gian và giá trị metric. Chỉ ghi “AUC=0.85” là chưa đủ để truy vết.
3. **Chưa đủ.** Kẻ tấn công có thể thay cả tệp và metadata/hash. Hơn nữa \`joblib.load\` có thể thực thi mã trong quá trình deserialize. Cần xác minh nguồn, chữ ký/hash từ kênh đáng tin và giới hạn quyền thực thi.
4. Đã xác nhận **khả năng tải lại/round-trip trên 20 mẫu**, chưa xác nhận khái quát hóa lâu dài. Cần điều tra drift dữ liệu, thay đổi schema, nhãn thực, calibration, ngưỡng, tỷ lệ lớp và phân tích false positive theo từng nhóm/thời điểm.

## 14. Phiếu kiểm tra trước khi bàn giao một release

- [ ] Đã xác định mốc thời gian đầu vào, đích dự đoán, định nghĩa nhãn và đơn vị dữ liệu.
- [ ] Bộ tiền xử lý được fit **trên train** và lưu cùng estimator đã fit.
- [ ] Tên/thứ tự/kiểu/miền giá trị cột đầu vào có hợp đồng rõ ràng.
- [ ] Mapping lớp, hướng xác suất và ngưỡng quyết định được ghi và kiểm tra.
- [ ] Có baseline, kết quả trên dữ liệu đánh giá độc lập và phân tích lỗi cần thiết.
- [ ] Có phiên bản model, dữ liệu, mã và Python/thư viện phục vụ tải lại.
- [ ] Pipeline và metadata có định danh release, kiểm tra toàn vẹn và nguồn phát hành tin cậy.
- [ ] Round-trip và các tình huống thiếu/sai/danh mục lạ đã được kiểm tra.
- [ ] Có quy trình phục vụ, giám sát drift và quay về phiên bản đã phê duyệt khi cần.

**Điểm cốt lõi:** Một artifact học máy có thể đưa vào sử dụng không chỉ là hệ số của mô hình. Nó là **pipeline đã fit + hợp đồng dữ liệu/đầu ra + metadata truy vết + môi trường tương thích + kiểm tra phát hành**. Lưu đủ các thành phần đó giúp kết quả dự đoán nhất quán, lỗi dễ được phát hiện và các phiên bản mô hình có thể được so sánh công bằng qua thời gian.
