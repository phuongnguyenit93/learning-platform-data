# Thiết kế cấu trúc dự án với dữ liệu, mã nguồn và báo cáo rõ ràng

Trong chương **Công cụ thực hành** của học phần **AI_MACHINE_LEARNING**, chúng ta cần biến một thử nghiệm học máy thành dự án có thể kiểm tra, tái tạo, so sánh và phát triển tiếp. Học phần này tập trung vào việc **chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa**. Cấu trúc dự án rõ ràng giúp kết nối những hoạt động đó thành quy trình có thể giải thích.

Một dự án phải trả lời được: **Dữ liệu đến từ đâu? Mã nào xử lý dữ liệu và huấn luyện mô hình? Cấu hình nào đã được sử dụng? Kết quả thuộc lần chạy nào? Người khác có thể kiểm tra và tái tạo kết luận đó không?**

Sau bài học, bạn có thể:

1. Phân biệt trách nhiệm của khu vực dữ liệu, mã nguồn, cấu hình, mô hình, báo cáo và kiểm thử.
2. Thiết kế cây thư mục phù hợp một dự án Python dùng các mô hình học máy cổ điển.
3. Tổ chức dữ liệu từ nguồn gốc đến bảng đặc trưng và chia train/validation/test đúng cách.
4. Ghi lại thí nghiệm với định danh, phiên bản dữ liệu, mã và tham số để so sánh công bằng.
5. Xây dựng một baseline minh họa có đầu vào, đầu ra và báo cáo rõ ràng.
6. Nhận diện những lỗi tổ chức khiến đánh giá sai hoặc khó tái tạo.

## 1. Vấn đề: chạy được mô hình chưa đủ để tạo thành dự án

Giả sử nhóm xây hệ thống **cảnh báo đơn giao trễ hơn 15 phút so với thời gian cam kết, ngay khi đơn được xác nhận**. Thời điểm xác nhận gọi là **T0**; mô hình chỉ được sử dụng thông tin có sẵn tại T0.

Sau vài tuần thử nghiệm, thư mục có thể trở thành:

~~~text
final.ipynb
final_v2.ipynb
final_v2_new.ipynb
data.csv
data_fixed.csv
model.pkl
model_new.pkl
result.csv
result_final.xlsx
~~~

Nhìn vào các tên này, không thể biết đâu là dữ liệu gốc, dữ liệu đã sửa gì, mô hình được huấn luyện từ bản dữ liệu nào, kết quả đo trên train hay test, và có thể chạy lại bằng phiên bản mã nào.

Đó không chỉ là vấn đề đặt tên. **Thiếu nguồn gốc dữ liệu và quy trình tái tạo** khiến đồng nghiệp khó so sánh mô hình, tìm lỗi rò rỉ dữ liệu, đánh giá khả năng khái quát hóa và bàn giao sản phẩm.

Ba nhóm tài sản cần phân biệt:

| Nhóm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Đầu vào** | Bằng chứng và yêu cầu bài toán. | Dữ liệu lịch sử, định nghĩa nhãn, thời điểm dự đoán. |
| **Quy trình** | Các bước biến đổi và học từ đầu vào. | Mã làm sạch, xây đặc trưng, huấn luyện, cấu hình. |
| **Đầu ra** | Sản phẩm và bằng chứng đo lường. | Pipeline đã fit, metrics, hình ảnh, báo cáo sai số. |

## 2. Một cây thư mục tham khảo

Không có một cấu trúc bắt buộc cho mọi dự án. Với một dự án Python sử dụng pandas và scikit-learn, có thể bắt đầu như sau:

~~~text
delivery-delay-ml/
|-- README.md
|-- pyproject.toml
|-- .gitignore
|-- configs/
|   +-- baseline.yaml
|-- data/
|   |-- README.md
|   |-- raw/
|   |-- interim/
|   +-- processed/
|       +-- orders_v1.csv
|-- src/
|   +-- delivery_ml/
|       |-- __init__.py
|       |-- data.py
|       |-- features.py
|       |-- train.py
|       |-- evaluate.py
|       +-- predict.py
|-- notebooks/
|   +-- 01_explore_orders.ipynb
|-- tests/
|   |-- test_data_contract.py
|   +-- test_features.py
|-- artifacts/
|   +-- baseline-v1/
|       +-- model.joblib
+-- reports/
    |-- figures/
    |-- runs/
    |   +-- baseline-v1/
    |       +-- metrics.json
    +-- experiment_summary.md
~~~

Đây là **cây minh họa**, không phải những file đã được tạo trên đĩa. File mô hình và metrics chỉ xuất hiện khi chạy thí nghiệm. Nếu dự án rất nhỏ, chưa cần tạo hết module hay tầng thư mục; hãy bổ sung khi công việc thực tế cần đến.

| Khu vực | Chứa gì? | Nguyên tắc |
| --- | --- | --- |
| **README.md** | Mục tiêu, cách cài, lấy dữ liệu, chạy pipeline, nơi xem kết quả. | Người khác có thể theo để làm lại. |
| **pyproject.toml** | Gói Python và dependency. | Theo dõi phiên bản môi trường. |
| **configs/** | Các tham số thay đổi giữa các lần thử. | Chọn cấu hình theo run ID; không lưu thông tin bí mật. |
| **data/raw/** | Dữ liệu nhận từ nguồn ở dạng ban đầu. | Giữ bất biến, xác định nguồn và phiên bản. |
| **data/interim/** | Dữ liệu đã chỉnh kiểu, tên, đơn vị hoặc làm sạch trung gian. | Sinh được bằng mã. |
| **data/processed/** | Bảng dữ liệu theo bài toán, đủ cột đã xác định. | Có schema và truy được nguồn gốc. |
| **src/delivery_ml/** | Mã dữ liệu, feature, train, evaluate và predict. | Mỗi module có trách nhiệm rõ ràng. |
| **notebooks/** | Khám phá dữ liệu và trực quan hóa. | Không để logic quan trọng phụ thuộc thứ tự chạy ô. |
| **tests/** | Kiểm chứng quy tắc dữ liệu và feature. | Ưu tiên lỗi có hậu quả học thuật/thực tế. |
| **artifacts/** | Pipeline/model đã huấn luyện, metadata. | Lưu theo định danh lần chạy. |
| **reports/** | Metrics, biểu đồ, phân tích lỗi, quyết định. | Ghi rõ tập được đo và phương pháp. |

**Ranh giới cốt lõi:** dữ liệu cho biết ta quan sát gì; mã cho biết cách tạo kết quả; cấu hình cho biết giá trị lần chạy; artifact lưu sản phẩm đã học; báo cáo giúp hiểu điều gì đã xảy ra.

## 3. Dữ liệu: phân tầng và mô tả đủ để kiểm tra

### 3.1. Raw, interim và processed

**Raw:** bản xuất từ cơ sở dữ liệu hoặc nhà cung cấp. Không chỉnh sửa trực tiếp giá trị và nhãn trong bản gốc. Khi nhận bản cập nhật, tạo snapshot mới, ghi ngày lấy và nguồn.

**Interim:** kết quả chuẩn hóa schema, tên cột, kiểu dữ liệu, múi giờ, đơn vị đo hoặc loại bỏ các bản ghi hỏng theo một quy tắc được mô tả rõ.

**Processed:** bảng sẵn sàng cho bước chia và học máy; mỗi hàng có đúng đơn vị phân tích và các cột liên quan đến bài toán.

Không nên **điền khuyết theo trung bình toàn bộ dữ liệu**, **chuẩn hóa bằng thống kê toàn bộ tập** hay **chọn đặc trưng dựa trên nhãn toàn bộ tập** trước khi chia train/validation/test. Những phép có tham số học từ dữ liệu phải được **fit trên train**, rồi transform validation/test bằng tham số đã học.

### 3.2. Data contract: mỗi cột phải có định nghĩa

Ví dụ một tập giả định **orders_v1.csv** cho bài toán dự báo giao trễ:

| Cột | Kiểu, đơn vị | Ý nghĩa | Feature hợp lệ ở T0? |
| --- | --- | --- | --- |
| **order_id** | Chuỗi, duy nhất | Mã đơn phục vụ kiểm tra trùng và truy vết. | Không dùng trực tiếp làm feature. |
| **created_at** | Thời điểm có múi giờ | Thời điểm xác nhận đơn. | Có thể trích đặc trưng thời gian; ví dụ dưới chỉ dùng để chia. |
| **distance_km** | Số thực, km | Khoảng cách dự kiến có sẵn tại T0. | Có. |
| **items_count** | Số nguyên không âm | Số mặt hàng tại T0. | Có. |
| **is_raining** | 0 hoặc 1 | Có mưa tại T0 theo nguồn quy định. | Có. |
| **pickup_zone** | Chuỗi mã khu vực | Khu vực lấy hàng. | Có, sau mã hóa. |
| **late_over_15m** | 0 hoặc 1 | Nhãn giao trễ quá 15 phút. | **Không**, đây là đầu ra cần dự đoán. |

Hai dòng chỉ để hình dung định dạng:

~~~csv
order_id,created_at,distance_km,items_count,is_raining,pickup_zone,late_over_15m
O0001,2026-09-05T10:15:00+07:00,4.2,3,0,Z01,0
O0002,2026-09-05T18:40:00+07:00,9.6,5,1,Z03,1
~~~

Đây là **dữ liệu giả định minh họa, không đủ để train hoặc kiểm tra thống kê**. Với đơn hủy, thiếu nhãn, thay đổi thời gian cam kết hoặc giao không thành công, cần thống nhất quy tắc nhãn/loại trừ trước khi làm mô hình.

File **data/README.md** nên mô tả nguồn, khoảng thời gian, ngày chụp dữ liệu, múi giờ, đơn vị quan sát, schema, miền giá trị, chính sách với giá trị thiếu, công thức tạo nhãn, thời điểm nhãn sẵn có, định danh snapshot và quyền truy cập.

**Rò rỉ thông tin tương lai:** trường thời gian giao thực tế chỉ được biết sau T0 và chỉ dùng để tính nhãn, nên không thể dùng làm feature dự báo tại T0. Một cột có mặt trong dữ liệu lịch sử không tự động trở thành đầu vào hợp lệ của mô hình.

### 3.3. Phiên bản dữ liệu khác phiên bản mã

Git commit có thể chỉ ra chính xác mã nguồn và config, nhưng không chứng minh bộ dữ liệu bên ngoài Git còn nguyên. Mỗi thí nghiệm cần ghi **dataset snapshot ID**, nơi lấy, thời gian chụp và checksum nếu phù hợp. Dữ liệu lớn hoặc nhạy cảm nên nằm trong kho có phân quyền hoặc một hệ thống quản lý phiên bản dữ liệu, thay vì đưa trực tiếp vào Git.

## 4. Mã nguồn: chia theo trách nhiệm

Một cách phân chia hợp lý cho package **src/delivery_ml/**:

| Module | Trách nhiệm | Ví dụ công việc |
| --- | --- | --- |
| **data.py** | Đọc, kiểm tra schema, chia tập có ý thức về thời gian hoặc nhóm. | Kiểm tra order_id duy nhất, phân chia theo created_at. |
| **features.py** | Chọn/tạo feature hợp lệ tại thời điểm dự đoán, tiền xử lý. | Tạo cờ giờ cao điểm, chuẩn hóa và mã hóa danh mục. |
| **train.py** | Tải config, dựng pipeline, fit trên train, lưu artifact. | Hồi quy logistic baseline. |
| **evaluate.py** | Đo metrics, đối chiếu nhãn và phân tích lỗi. | Precision, recall, log loss theo nhóm. |
| **predict.py** | Nạp pipeline đã fit, kiểm tra schema đầu vào và suy luận. | Trả xác suất đơn trễ tại T0. |

Notebook phù hợp để khảo sát phân phối dữ liệu, trực quan hóa và thử giả thuyết. Khi một đoạn xử lý cần lặp lại, cần kiểm thử hoặc dùng cả trong train và predict, hãy chuyển nó vào một hàm trong **src/**. Notebook nên chạy được tuần tự từ kernel trống, tránh phụ thuộc những biến còn lưu từ ô đã chạy trước đó.

Để không hardcode đường dẫn riêng trên máy, ở ví dụ package nằm trong **src/delivery_ml/** có thể viết:

~~~python
from pathlib import Path

# Vi du cho file src/delivery_ml/train.py
ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT / "data" / "processed" / "orders_v1.csv"
~~~

Trong môi trường triển khai như package đã cài độc lập, đường dẫn dữ liệu nên được truyền qua config hoặc CLI; không phải lúc nào máy chạy cũng có đúng cấu trúc thư mục của máy phát triển.

## 5. Cấu hình: tách giá trị thí nghiệm khỏi mã xử lý

Cấu hình lưu các quyết định thay đổi giữa những lần chạy: bộ dữ liệu, danh sách feature, loại mô hình, siêu tham số, mốc chia dữ liệu, seed và ngưỡng ra quyết định. Nhờ đó, cùng một mã huấn luyện có thể dùng cho nhiều cấu hình mà không phải chỉnh sửa thuật toán.

Ví dụ nội dung **configs/baseline.yaml**:

~~~yaml
run_id: baseline-v1
dataset: data/processed/orders_v1.csv
target: late_over_15m
train_end_utc: "2026-09-30T16:59:59Z"
validation_end_utc: "2026-10-31T16:59:59Z"
features:
  numeric: [distance_km, items_count, is_raining]
  categorical: [pickup_zone]
model:
  type: logistic_regression
  max_iter: 1000
  random_state: 42
decision_threshold: 0.5
~~~

Mốc **16:59:59 UTC tương ứng 23:59:59 ở UTC+7** của ngày ghi; đây là các mốc giả định để học cách chia theo thời gian. Trong thực tế, cần xác nhận dữ liệu có đủ các giai đoạn ấy và **nhãn của các đơn train đã hoàn tất trước lúc huấn luyện**. Đối với giao hàng, nhãn chỉ xuất hiện khi sự kiện giao thực tế xảy ra, có thể muộn hơn thời điểm đặt.

| Trường | Ý nghĩa |
| --- | --- |
| **run_id** | Định danh duy nhất của thí nghiệm; dùng để tránh lẫn hoặc ghi đè đầu ra. |
| **dataset** | Đường dẫn tới bảng đã chuẩn bị, đi kèm snapshot ID/checksum ở metadata. |
| **target** | Cột nhãn; không được có mặt trong danh sách feature. |
| **train_end_utc / validation_end_utc** | Ranh giới các giai đoạn, giữ giai đoạn sau để đánh giá cuối trên test. |
| **features** | Các feature thực sự có sẵn tại T0; phân biệt số với phân loại. |
| **model** | Loại thuật toán và siêu tham số. |
| **decision_threshold** | Ngưỡng chuyển xác suất thành cảnh báo; **0,5 chỉ là baseline**. |

Không đưa mật khẩu, token, khóa API và chuỗi kết nối nhạy cảm vào file cấu hình được commit. Chúng phải đi qua biến môi trường hoặc một kho quản lý bí mật theo quy định dự án.

## 6. Ví dụ baseline: từ cấu hình đến mô hình và báo cáo

Xét nội dung tham khảo cho **src/delivery_ml/train.py**. Giả định file **orders_v1.csv** có đủ cột đã định nghĩa ở phần 3, nhãn hợp lệ, không có đơn trùng và cả train lẫn validation đều có hai lớp. Trong dự án thật cần kiểm tra miền giá trị, thời điểm và các trường hợp thiếu dữ liệu theo data contract trước khi chạy.

~~~python
from pathlib import Path
import json

import joblib
import pandas as pd
import yaml
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score, log_loss, precision_score, recall_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[2]
cfg = yaml.safe_load(
    (ROOT / "configs" / "baseline.yaml").read_text(encoding="utf-8")
)

df = pd.read_csv(ROOT / cfg["dataset"])
num_features = cfg["features"]["numeric"]
cat_features = cfg["features"]["categorical"]
features = num_features + cat_features
target = cfg["target"]
required = {"order_id", "created_at", target, *features}
missing = required - set(df.columns)
if missing:
    raise ValueError(f"Missing columns: {sorted(missing)}")
if not df["order_id"].is_unique:
    raise ValueError("Expected one row per order_id.")
if df[target].isna().any() or not df[target].isin([0, 1]).all():
    raise ValueError("Target must contain only 0 and 1.")

df["created_at"] = pd.to_datetime(
    df["created_at"], utc=True, errors="raise"
)
train_end = pd.Timestamp(cfg["train_end_utc"])
valid_end = pd.Timestamp(cfg["validation_end_utc"])
if train_end >= valid_end:
    raise ValueError("Invalid split boundaries.")

train = df.loc[df["created_at"] <= train_end].copy()
valid = df.loc[
    (df["created_at"] > train_end)
    & (df["created_at"] <= valid_end)
].copy()
# Data sau valid_end danh cho test cuoi; khong su dung de chon model.
if train.empty or valid.empty:
    raise ValueError("Train and validation must not be empty.")
if train[target].nunique() != 2 or valid[target].nunique() != 2:
    raise ValueError("Both splits must contain both target classes.")

numeric_pipe = Pipeline([
    ("impute", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
])
category_pipe = Pipeline([
    ("impute", SimpleImputer(strategy="most_frequent")),
    ("encode", OneHotEncoder(handle_unknown="ignore")),
])
preprocess = ColumnTransformer([
    ("numeric", numeric_pipe, num_features),
    ("categorical", category_pipe, cat_features),
])
model = Pipeline([
    ("preprocess", preprocess),
    ("classifier", LogisticRegression(
        max_iter=cfg["model"]["max_iter"],
        random_state=cfg["model"]["random_state"],
    )),
])

# Fit ca mo hinh lan cac phep tien xu ly chi tren train.
model.fit(train[features], train[target])
prob_valid = model.predict_proba(valid[features])[:, 1]
threshold = float(cfg["decision_threshold"])
if not 0 < threshold < 1:
    raise ValueError("Decision threshold must be in (0, 1).")
pred_valid = (prob_valid >= threshold).astype(int)

metrics = {
    "run_id": cfg["run_id"],
    "dataset": cfg["dataset"],
    "train_rows": int(len(train)),
    "validation_rows": int(len(valid)),
    "decision_threshold": threshold,
    "validation_log_loss": float(log_loss(valid[target], prob_valid)),
    "validation_average_precision": float(
        average_precision_score(valid[target], prob_valid)
    ),
    "validation_precision": float(
        precision_score(valid[target], pred_valid, zero_division=0)
    ),
    "validation_recall": float(
        recall_score(valid[target], pred_valid, zero_division=0)
    ),
}

model_dir = ROOT / "artifacts" / cfg["run_id"]
report_dir = ROOT / "reports" / "runs" / cfg["run_id"]
if model_dir.exists() or report_dir.exists():
    raise FileExistsError("Choose an unused run_id.")
model_dir.mkdir(parents=True)
report_dir.mkdir(parents=True)
joblib.dump(model, model_dir / "model.joblib")
(report_dir / "metrics.json").write_text(
    json.dumps(metrics, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
print(metrics)
~~~

Đoạn mã này có những ranh giới đáng chú ý:

1. **Đầu vào rõ ràng:** mã lấy dữ liệu và tham số từ đường dẫn tương đối, không có kết quả được chép cứng.
2. **Chia theo thời gian:** các bản ghi sau mốc validation được dành cho test, không dùng để chọn mô hình. Nếu cùng khách hàng, tài xế hoặc hành trình tạo ra quan sát phụ thuộc, có thể cần cách chia theo nhóm kết hợp thời gian.
3. **Feature hợp lệ:** chỉ những cột trong cấu hình mới đến model; mã đơn, nhãn và thời điểm dùng chia không đi vào feature.
4. **Tiền xử lý an toàn:** trung vị, chuẩn hóa và mã hóa one-hot được học trên train thông qua **Pipeline**; validation dùng chính phép biến đổi đã học, hạn chế rò rỉ thống kê.
5. **Model và mục tiêu:** hồi quy logistic là baseline có giám sát cho nhãn nhị phân, tạo ra xác suất của lớp trễ.
6. **Chỉ số đánh giá:** log loss, average precision, precision, recall được tính trên **validation**. Chúng không tự động thể hiện chất lượng trên test hoặc khi vận hành.
7. **Đầu ra phân tách:** **artifacts/** chứa mô hình và pipeline đã fit; **reports/runs/** chứa metrics có run ID tương ứng.

Mã cố tình chưa triển khai lựa chọn ngưỡng, so sánh nhiều siêu tham số hoặc kiểm tra trên test. Nếu một cột train trống hoàn toàn, feature chứa kiểu sai hoặc nhãn chưa có, phải đưa ra quy tắc xử lý và kiểm tra thêm; không nên tin kết quả chỉ vì hàm huấn luyện chạy xong.

**Lưu ý kỹ thuật:** file **joblib** sử dụng cơ chế pickle; chỉ tải model từ **nguồn đáng tin cậy** và ghi phiên bản môi trường tương ứng. Với code ví dụ, lần chạy trùng run ID gây lỗi để tránh ghi đè artifact cũ. Trong hệ thống dài hạn, nên có cơ chế ghi đầu ra nguyên tử và manifest kết quả.

### 6.1. Cài package và chạy từ thư mục gốc

Một **pyproject.toml** tối thiểu:

~~~toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "delivery-delay-ml"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
  "pandas",
  "scikit-learn",
  "PyYAML",
  "joblib",
]

[tool.setuptools.packages.find]
where = ["src"]
~~~

Sau khi đã **tạo đủ dự án và có dataset phù hợp**, có thể cài editable và chạy từ thư mục gốc:

~~~bash
python -m pip install -e .
python -m delivery_ml.train
~~~

Hai dòng trên chỉ minh họa cách chạy trong dự án giả định. Bài học không tự tạo các file ví dụ hoặc chạy thuật toán. Với dự án có yêu cầu tái tạo nghiêm ngặt, nên dùng môi trường ảo, ghi nhận phiên bản Python và các thư viện, đồng thời khóa dependency bằng một lockfile phù hợp.

### 6.2. Luồng công việc đầy đủ

~~~text
Raw snapshot + data contract
           |
   Validate va lam sach theo quy tac
           |
   Dataset co schema ro rang
           |
   Train / Validation / Test
           |
   Fit preprocessing tren Train
           |
   Fit model tren Train
           |
   Validation: chon feature, model, threshold
           |
   Khoa moi lua chon
           |
   Danh gia cuoi tren Test doc lap
           |
   Reports + Error analysis + Decision
           |
   Predict tren du lieu moi tai T0
~~~

Với tập dữ liệu có đặc tính thời gian, cần bảo đảm dữ liệu và nhãn thuộc train thực sự đã có tại thời điểm train. Nếu dùng test nhiều lần để chọn mô hình, phép đo test dần trở thành một phần của quá trình phát triển, làm đánh giá quá lạc quan.

## 7. Báo cáo: từ con số thành bằng chứng

Chỉ giữ một file mô hình và một con số accuracy không đủ để biết liệu mô hình có hữu ích. Mỗi lần chạy nên có **bản ghi thí nghiệm** gắn với dữ liệu, mã, cấu hình và tập đánh giá cụ thể.

Một báo cáo Markdown tốt trả lời:

- **Vấn đề và quyết định:** mô hình dự báo gì, ở thời điểm nào, ai sẽ dùng kết quả?
- **Dữ liệu:** snapshot nào, thời gian nào, nhãn được tính ra sao, các ca bị loại trừ?
- **Phương pháp:** feature, tiền xử lý, mô hình và siêu tham số?
- **Điều kiện tái tạo:** commit, config, phiên bản thư viện, seed?
- **Kết quả:** những chỉ số nào trên train, validation hoặc test, so với baseline nào?
- **Phân tích sai số:** mô hình thường sai ở đâu và ảnh hưởng vận hành thế nào?
- **Giới hạn và quyết định:** có nên thử tiếp, triển khai có giám sát hay dừng?

### 7.1. Ví dụ khung báo cáo

~~~markdown
# Bao cao baseline du doan giao tre

## Muc tieu
Du doan tai T0 don nao tre hon 15 phut so voi gio cam ket.

## Dataset va thiet ke danh gia
- Snapshot: orders_v1 (ID va checksum duoc luu rieng)
- Train: don tao den train_end_utc, nhan da duoc hoan tat
- Validation: sau train_end_utc den validation_end_utc
- Test: giai doan tiep theo, chi danh gia khi da khoa lua chon

## Truong hop thi nghiem
- Run ID: baseline-v1
- Commit: <commit-id>
- Config: configs/baseline.yaml
- Environment: <python-version>, <dependency-versions>
- Artifact: artifacts/baseline-v1/model.joblib

## Ket qua va phan tich loi
- Validation: reports/runs/baseline-v1/metrics.json
- Test: chi bo sung khi da chot model va threshold
- Phan tich: khu vuc, mua, gio cao diem, quang duong
- Quyết dinh: <ket luan co bang chung>
~~~

Các chuỗi trong dấu ngoặc nhọn chỉ là **chỗ trống**, không phải dữ liệu đã xác minh. Khi viết báo cáo thật, cần thay chúng bằng thông tin chạy thực tế và không ghi rằng đã đánh giá test nếu chưa thực hiện.

### 7.2. Bảng so sánh mô hình

| Run ID | Tập đánh giá | Mô hình | Precision lớp trễ | Recall lớp trễ | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| **majority-v1** | Validation | Dự đoán lớp đa số | Chỉ điền sau chạy | Chỉ điền sau chạy | Baseline đơn giản. |
| **baseline-v1** | Validation | Logistic regression | Chỉ điền sau chạy | Chỉ điền sau chạy | Cấu hình baseline.yaml. |
| **tree-v1** | Validation | Decision tree | Chỉ điền sau chạy | Chỉ điền sau chạy | Cần ghi siêu tham số của cây. |
| **final-v1** | Test | Mô hình đã khóa | Chỉ điền sau test | Chỉ điền sau test | Không chọn lại theo test. |

Bảng này **không chứa kết quả thí nghiệm thật**. Để so sánh công bằng, cần cùng phép chia dữ liệu, cùng định nghĩa nhãn, thời điểm dự đoán và tiêu chí. Nếu thay đổi cả bộ dữ liệu lẫn mô hình, khó xác định nguyên nhân chênh lệch.

### 7.3. Chỉ số phải phản ánh mục tiêu nghiệp vụ

Giả sử chỉ **10% đơn trễ**. Một mô hình luôn dự báo “không trễ” đạt **90% accuracy** nhưng **recall lớp trễ bằng 0%**. Vì vậy, chỉ số accuracy không đủ cho một bài toán cảnh báo lớp hiếm.

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Precision lớp trễ** | Trong số đơn được cảnh báo, bao nhiêu đơn thực sự trễ? |
| **Recall lớp trễ** | Trong số đơn thật sự trễ, mô hình phát hiện bao nhiêu? |
| **Average precision (AP)** | Tóm tắt chất lượng xếp hạng theo quan hệ precision–recall qua nhiều ngưỡng. |
| **Log loss** | Đo chất lượng xác suất, phạt mạnh dự đoán xác suất rất tự tin nhưng sai. |
| **Calibration** | Trong nhóm dự đoán xác suất khoảng 70%, tỷ lệ trễ thực tế có gần 70% không? |
| **Chi phí vận hành** | Bao nhiêu cảnh báo một giờ, có đủ nhân lực xử lý, bỏ sót gây thiệt hại gì? |

AP **khác** precision tại một ngưỡng cố định; log loss **khác** accuracy. Nếu bỏ sót đơn trễ gây hậu quả lớn, recall quan trọng; nếu nhân lực xử lý cảnh báo có giới hạn, precision và số lượng cảnh báo cũng quan trọng.

### 7.4. Phân tích lỗi theo nhóm

Các false positive (cảnh báo nhưng đơn đúng giờ) và false negative (đơn trễ nhưng không được cảnh báo) nên được phân tích theo khu vực, khung giờ, thời tiết, khoảng cách và giai đoạn thời gian. Khi thấy một nhóm có tỷ lệ lỗi cao, cần xem **cỡ mẫu và chất lượng nhãn** trước khi suy ra quy luật.

Bảng lỗi chỉ nên lưu dữ liệu cần thiết, giới hạn truy cập và hạn chế trường nhận dạng khách hàng khi chia sẻ báo cáo.

## 8. Tái tạo thí nghiệm: kết nối dữ liệu, mã, tham số và kết quả

Một lần chạy có thể được mô tả bằng chuỗi thông tin:

~~~text
run_id
  + dataset snapshot ID / checksum
  + Git commit
  + config va cach chia du lieu
  + Python / dependency versions
  + random seed (neu co)
  -> model artifact + metrics + error report
~~~

Những yếu tố cần kiểm soát:

1. **Mã nguồn:** ghi commit, và ghi rõ nếu có thay đổi chưa commit ảnh hưởng đến kết quả.
2. **Dữ liệu:** snapshot đã dùng, khoảng thời gian quan sát, phiên bản và checksum nếu phù hợp. Một đường dẫn file đơn thuần chưa chắc định danh được các byte dữ liệu.
3. **Cấu hình:** lưu một bản cấu hình thực sự dùng ở mỗi run thay vì chỉ trỏ đến file có thể tiếp tục bị sửa.
4. **Chia tập:** ghi mốc thời gian hoặc seed chia ngẫu nhiên, cách xử lý bản ghi liên quan và chính sách đối với nhãn đến muộn.
5. **Môi trường:** phiên bản Python, thư viện, lockfile; một số mô hình còn phụ thuộc phần cứng và thư viện tính toán nền.
6. **Đầu ra:** đặt run ID duy nhất, lưu pipeline đã fit, metrics, thời điểm chạy và những lỗi phát hiện được.

Việc đặt seed thường giúp kiểm soát các bước ngẫu nhiên khi thuật toán hỗ trợ, nhưng **không đảm bảo kết quả bit-for-bit trên mọi hệ điều hành, phần cứng và phiên bản thư viện**. Mục tiêu là đủ thông tin để phát hiện và lý giải chênh lệch.

### 8.1. Git nên quản lý gì?

Thông thường nên commit: mã **src/**, kiểm thử **tests/**, các notebook đã dọn gọn, **configs/** không chứa bí mật, README, tài liệu schema, file định nghĩa môi trường và báo cáo tổng hợp không nhạy cảm.

Một ví dụ **.gitignore** cho dự án lưu dữ liệu và artifact trong kho có phân quyền riêng:

~~~gitignore
.venv/
__pycache__/
.pytest_cache/
.ipynb_checkpoints/
.env
data/raw/*
data/interim/*
data/processed/*
artifacts/*
~~~

Quy tắc này chỉ hợp lý **khi có chỗ lưu an toàn và cách lấy lại đúng phiên bản** của những file bị bỏ qua. Dự án có dữ liệu nhỏ, công khai có thể có chính sách khác; dữ liệu lớn có thể dùng DVC, Git LFS hoặc kho artifact. Không để khóa API, dữ liệu cá nhân và bí mật trong Git chỉ vì thuận tiện.

### 8.2. README giúp người mới chạy lại từ đầu

Một README sử dụng được nên có:

- Tóm tắt mục tiêu nghiệp vụ, đơn vị quan sát, nhãn và thời điểm dự đoán.
- Cách tạo môi trường và cài phiên bản phụ thuộc.
- Vị trí lấy dữ liệu theo quyền truy cập, schema và bước sinh dữ liệu processed.
- Lệnh chạy huấn luyện, đánh giá, tạo báo cáo và suy luận.
- Cách đọc metrics, cách phân biệt validation và test, vị trí model của từng run ID.
- Những hạn chế đã biết, chính sách cập nhật dữ liệu và người phụ trách.

Câu hỏi tự kiểm tra: **một đồng nghiệp có quyền truy cập dữ liệu, nhưng chưa từng mở notebook của bạn, có thể theo README để tái hiện baseline không?** Nếu không, vẫn còn ít nhất một mắt xích chưa được mô tả hoặc tự động hóa.

### 8.3. Kiểm thử ở đâu mang lại giá trị?

Kiểm thử nên tập trung vào những ranh giới dễ dẫn đến sai kết quả, chẳng hạn:

| Kiểm thử | Điều cần xác minh |
| --- | --- |
| **Data contract** | Tên cột, kiểu dữ liệu, khóa duy nhất và miền giá trị nhãn đúng như mô tả. |
| **Đặc trưng thời điểm T0** | Một feature không sử dụng trường được cập nhật sau T0; phép tính nhất quán giữa train và suy luận. |
| **Phân chia tập** | Không có đơn trùng ở nhiều tập; mốc thời gian được áp dụng nhất quán. |
| **Pipeline** | Fit các thống kê tiền xử lý bằng train và transform validation/test bằng đúng pipeline đó. |
| **Artifact** | Pipeline có thể nạp trong môi trường được hỗ trợ và dự đoán theo schema đầu vào đã chốt. |
| **Báo cáo** | Metrics ghi đúng tập đánh giá, không gọi nhầm chỉ số validation là test. |

Không cần viết kiểm thử chỉ xác nhận mã được viết đúng như chính nó; hãy ưu tiên các hành vi khi sai sẽ làm kết luận học máy trở nên không đáng tin cậy.

## 9. Những lỗi tổ chức phổ biến

| Dấu hiệu | Hậu quả | Hướng cải thiện |
| --- | --- | --- |
| Sửa trực tiếp file raw sau mỗi lần chạy | Mất bản gốc và không truy được thay đổi. | Raw bất biến, tạo dữ liệu dẫn xuất bằng mã và snapshot. |
| Notebook quá dài chứa mọi bước | Phụ thuộc trạng thái ô, khó kiểm thử và tái sử dụng. | Đưa logic lặp lại vào module trong src/. |
| Nhiều tên kiểu final, final_v2, final_new | Không biết mô hình ứng với config nào. | Đặt run ID và lưu riêng model/metrics/config. |
| Fit imputer/scaler trên toàn bộ dữ liệu | Rò rỉ thống kê từ validation/test. | Chia trước, fit trên train bằng pipeline. |
| Chọn mô hình sau nhiều lần xem kết quả test | Test mất tính độc lập, dễ đánh giá quá lạc quan. | Lựa chọn qua validation/CV, test cuối sau khi chốt. |
| Chỉ lưu accuracy | Bỏ sót lỗi ở lớp hiếm hoặc nhóm quan trọng. | Đo precision/recall, log loss và phân tích sai số. |
| Artifact không có phiên bản dữ liệu và môi trường | Khó tái tạo, có thể không nạp đúng model. | Ghi manifest dữ liệu, commit, config, dependency. |
| Script có đường dẫn tuyệt đối của một máy | Người khác không chạy lại được. | Cấu hình hoặc đường dẫn tương đối/CLI. |
| Nhãn, thời gian giao thực tế nằm trong feature | Rò rỉ thông tin tương lai tại T0. | Kiểm tra thời điểm khả dụng và data contract. |
| File config chứa bí mật hoặc báo cáo lộ dữ liệu khách | Rủi ro rò rỉ thông tin và truy cập sai phạm vi. | Phân quyền, tách bí mật, tổng hợp dữ liệu trong báo cáo. |

## 10. Tự thực hành và tự đối chiếu

### Bài 1 — Thiết kế một dự án khác

Một nhóm muốn dự báo khách hàng có khả năng rời dịch vụ bằng dữ liệu lịch sử, so sánh **logistic regression** và **random forest**. Hãy thiết kế cây thư mục tối thiểu cho dữ liệu gốc, dữ liệu xử lý, code tạo feature, hai cấu hình, mô hình đã lưu và báo cáo so sánh. Tại sao nên dùng hai run ID khác nhau?

### Bài 2 — Xử lý rò rỉ dữ liệu

Trong notebook, người phát triển đọc tất cả đơn hàng, tính trung bình khoảng cách trên **toàn bộ dữ liệu** để điền giá trị thiếu, rồi mới chia train/validation/test. Hãy chỉ ra sai sót và mô tả thứ tự đúng.

### Bài 3 — Kiểm tra khả năng tái tạo

Bạn nhận được đúng ba file: **model.joblib**, **train.py** và **metrics.json** với thông tin accuracy = 0,92, nhưng không có mô tả nào khác. Nêu ít nhất năm thông tin hoặc tài sản còn thiếu để có thể kiểm chứng điểm số.

### Bài 4 — Chọn mô hình theo nhu cầu vận hành

Trên **cùng tập validation giả định**, mô hình A có precision lớp trễ 0,80 và recall 0,45; mô hình B có precision 0,65 và recall 0,75. Khi nào có thể chọn A, khi nào có thể chọn B? Cần biết thêm điều gì để ra quyết định?

### Bài 5 — Bản ghi thí nghiệm

Giả sử bạn chạy lại baseline với bộ feature mới nhưng vẫn đặt tên **baseline-v1**. Hãy đề xuất những trường metadata cần lưu và một cách đặt run ID mới để tránh nhầm với kết quả cũ. Bạn có nên mở kết quả test cũ để chọn feature hay không?

### Gợi ý tự đối chiếu

1. Có thể dùng **data/raw**, **data/processed**, **src**, **configs/logistic.yaml**, **configs/random_forest.yaml**, **artifacts** và **reports/runs** chia theo run ID. Hai ID giúp truy được đúng model, cấu hình và metrics riêng, tránh ghi đè và so sánh nhầm.
2. **Sai:** bước điền thiếu đã học thống kê cả validation/test. **Đúng:** chia dữ liệu trước; imputer fit trên train, sau đó chỉ transform validation/test bằng thống kê đã học, tốt nhất cùng pipeline với mô hình.
3. Có thể thiếu: dataset snapshot, cách tính nhãn, schema feature, cách chia tập và tên tập được đánh giá, Git commit, cấu hình mô hình, phiên bản môi trường, seed, cách xử lý missing data và các chỉ số theo lớp/nhóm.
4. A có thể phù hợp khi cảnh báo nhầm rất tốn kém và năng lực xử lý hạn chế; B có thể phù hợp khi bỏ sót đơn trễ gây thiệt hại lớn. Cần biết tỷ lệ đơn trễ, chi phí false positive/false negative, số cảnh báo mỗi giờ, độ hiệu chuẩn xác suất và chất lượng test độc lập sau khi chốt. Các con số này chỉ là **giả định học tập**.
5. Tạo run ID mới, chẳng hạn **baseline-v2-features**, lưu snapshot, commit, cấu hình, danh sách feature, môi trường, seed, mốc chia, metrics và artifact tương ứng. **Không** dùng test để quyết định feature; dùng validation/cross-validation trong giai đoạn phát triển.

## 11. Ghi nhớ

Một dự án học máy dễ kiểm tra cần phân biệt **dữ liệu đầu vào**, **mã và cấu hình tạo kết quả**, **mô hình đã huấn luyện** và **bằng chứng trong báo cáo**. Dữ liệu cần nguồn gốc, thời điểm và schema; mã cần bước chạy lại được; cấu hình cần phiên bản; báo cáo cần chỉ số theo đúng tập đánh giá, phân tích sai số và nêu giới hạn.

Thiết kế cấu trúc tốt giúp chuyển từ trạng thái **“tôi đã từng chạy ra một điểm số”** sang **“người khác có thể xác minh điểm số được tạo từ đâu, bằng cách nào, trong điều kiện nào và có phù hợp bài toán thực tế hay không”**.
