# Đóng gói tiền xử lý, mô hình và hậu xử lý thành một đơn vị triển khai

Trong chương **Triển khai mô hình** của học phần **AI_MACHINE_LEARNING**, một mô hình đã huấn luyện không thể được đưa vào sản phẩm chỉ bằng cách lưu riêng hệ số hoặc trọng số. Để tạo dự đoán đúng, hệ thống còn cần biết cách xác thực đầu vào, xử lý giá trị thiếu, mã hóa biến phân loại, scale đặc trưng, gọi estimator, hiệu chỉnh xác suất, áp dụng threshold và chuyển kết quả thành nhãn hoặc hành động. Nếu các bước này được triển khai rời rạc, preprocessing hoặc postprocessing có thể lệch với lúc training và làm thay đổi ý nghĩa prediction.

**Đơn vị triển khai (deployable inference unit)** là một gói có version, chứa hoặc tham chiếu đầy đủ các thành phần cần thiết để biến input hợp lệ thành output theo một contract xác định. Tối thiểu, gói liên kết preprocessing đã fit, model đã fit và postprocessing đã cấu hình; đồng thời mô tả schema, feature order, class mapping, dependency, metadata và cách nạp artifact. Khi phát hành, các thành phần này phải được kiểm tra tương thích và cập nhật như một bundle thống nhất.

Bài học này trình bày cách đóng gói pipeline tiền xử lý, estimator và hậu xử lý thành artifact có thể nạp lại; quản lý schema, threshold, calibration và class mapping; chọn định dạng lưu; kiểm tra tính toàn vẹn, tương thích và prediction parity; cùng ví dụ Python/scikit-learn minh họa tạo, lưu, nạp và sử dụng bundle.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Đóng gói đúng đơn vị triển khai giúp kết quả huấn luyện được chuyển sang inference mà không làm thay đổi ngầm các phép biến đổi hoặc quy tắc ra quyết định.

Sau bài học, bạn có thể:

1. Giải thích vì sao preprocessing, model và postprocessing phải được version hóa cùng nhau.
2. Phân biệt pipeline huấn luyện, model artifact và deployable bundle.
3. Đóng gói imputer, scaler, encoder và estimator đã fit.
4. Lưu calibration, threshold, class mapping và output schema.
5. Xây dựng input/output contract và kiểm tra schema.
6. Chọn định dạng serialization phù hợp và hiểu rủi ro khi nạp artifact.
7. Tạo manifest liên kết model, preprocessing, code và environment.
8. Kiểm thử round-trip, prediction parity, contract và compatibility.
9. Phát hành, rollback và giám sát bundle theo version.
10. Tạo và sử dụng bundle hoàn chỉnh bằng Python/scikit-learn.

## 1. Vì sao cần một đơn vị triển khai thống nhất?

### 1.1. Prediction là kết quả của cả chuỗi xử lý

Một prediction thực tế có thể đi qua chuỗi:

~~~text
Raw request / record
        |
        v
Input validation + schema
        |
        v
Preprocessing
(imputation, encoding, scaling, feature selection)
        |
        v
Fitted estimator
(classification / regression)
        |
        v
Postprocessing
(calibration, threshold, class mapping, business rules)
        |
        v
Output contract
(score, probability, label, metadata)
~~~

Estimator chỉ là một mắt xích. Nếu model được fit trên dữ liệu đã standardize nhưng serving gửi feature thô, dự đoán sẽ sai dù weights được nạp chính xác.

### 1.2. Ví dụ sai lệch giữa training và serving

Giả sử logistic regression được huấn luyện bằng cách điền missing của income theo median train, one-hot encode region, standardize feature số và chọn threshold 0,35 trên validation. Nếu production chỉ nạp estimator và gọi predict trên dữ liệu gốc, cột và scale không còn khớp. Nếu production dùng threshold mặc định 0,5, nhãn đầu ra cũng khác quy trình đã đánh giá.

### 1.3. Bundle giúp bảo đảm điều gì?

- Giữ preprocessing đúng với dữ liệu đã fit.
- Giữ thứ tự và tên feature nhất quán.
- Giữ đúng estimator và class order.
- Giữ calibration, threshold và class mapping đã chọn.
- Biết version nào được dùng cho mỗi prediction.
- Kiểm thử và rollback cả chuỗi xử lý như một đơn vị.
- Tránh cập nhật một thành phần mà không kiểm tra các thành phần phụ thuộc.

Bundle không tự bảo đảm model tốt, dữ liệu hợp lệ hoặc serving an toàn. Nó tạo một đơn vị rõ ràng để kiểm soát các yêu cầu đó.

### 1.4. Artifact riêng và deployable bundle

| Thành phần | Nội dung | Có đủ để serving độc lập? |
| --- | --- | --- |
| Model weights | Hệ số/trọng số estimator | Thường không |
| Preprocessing artifact | Imputer, scaler, encoder đã fit | Không |
| Postprocessing config | Threshold, class mapping, output rules | Không |
| Model artifact | Estimator đã fit, có thể gồm pipeline | Tùy cách đóng gói |
| Deployable bundle | Preprocessing + estimator + postprocessing + contract + metadata | Có, nếu runtime tương thích |

## 2. Ba lớp phải được đóng gói cùng nhau

### 2.1. Preprocessing

Preprocessing chuyển dữ liệu thô thành biểu diễn mà estimator đã học. Nó có thể gồm chuẩn hóa tên cột/kiểu/đơn vị, xử lý missing bằng imputer đã fit, mã hóa categorical bằng vocabulary đã fit, scale feature số, tạo/chọn feature và sắp xếp feature. Những bước học tham số từ dữ liệu phải được fit trên training split và lưu trạng thái đã fit.

### 2.2. Estimator

Estimator là mô hình đã fit, gồm learned parameters/weights, class order hoặc target definition, hyperparameters và metadata của lần huấn luyện. Estimator phải nhận đúng biểu diễn feature mà preprocessing tạo ra.

### 2.3. Postprocessing

Postprocessing biến raw prediction thành kết quả sản phẩm cần: calibration probability, decision threshold, class mapping, inverse transform target, đổi đơn vị/làm tròn, business rules, confidence/status hoặc yêu cầu review thủ công.

### 2.4. Hợp đồng từ input đến output

Một bundle có thể xem là hàm có version:

$$
F_v(x)=Q_v(M_v(P_v(V_v(x))))
$$

Trong đó V là validation/chuẩn hóa input; P là preprocessing đã fit; M là estimator đã fit; Q là postprocessing; v là phiên bản bundle và các thành phần tương thích. Serving chỉ dùng tổ hợp đã được kiểm tra. Không ghép model mới với scaler cũ hoặc threshold chưa được đánh giá.

## 3. Pipeline huấn luyện và pipeline inference

### 3.1. Dùng chung chuỗi biến đổi

Với scikit-learn, Pipeline đặt preprocessing và estimator trong cùng object. Khi fit, transformer học trạng thái từ dữ liệu được truyền vào; khi predict hoặc predict_proba, đúng transformer đã fit được áp dụng theo đúng thứ tự. ColumnTransformer cho phép áp dụng nhánh biến đổi khác nhau cho cột số và categorical.

~~~text
Input DataFrame
      |
      +--------------------+
      |                    |
      v                    v
Numeric columns       Categorical columns
      |                    |
      v                    v
Imputer                Imputer
      |                    |
      v                    v
Scaler                 Encoder
      |                    |
      +---------+----------+
                |
                v
          Fitted estimator
                |
                v
           Prediction
~~~

### 3.2. Chống leakage

Imputer, scaler và encoder phải được fit trong từng training fold hoặc trên training split. Không fit transformer trên toàn bộ dữ liệu trước khi chia train/test. Pipeline giúp cross-validation fit lại tiền xử lý trong từng fold, tránh để validation/test ảnh hưởng thống kê preprocessing.

### 3.3. Pipeline không tự chứa mọi postprocessing

Pipeline scikit-learn thường bao gồm transformer và estimator. Threshold, business mapping hoặc output contract có thể lưu trong bundle metadata/config. Nếu calibration là estimator đã fit, có thể tích hợp calibrator vào pipeline hoặc đóng gói nó như component được tham chiếu rõ ràng.

### 3.4. Chốt pipeline cuối

Sau khi đánh giá và chọn cấu hình, fit pipeline cuối trên tập dữ liệu được phép dùng cho final training. Lưu pipeline đã fit cùng postprocessing config được chọn bằng validation/calibration set. Không fit lại scaler hoặc encoder ở production.

## 4. Transformer đã fit và trạng thái cần lưu

### 4.1. Imputer

SimpleImputer có thể lưu median, mean, most frequent hoặc constant value đã tính từ training data. Nếu serving tự tính median trên request hoặc batch hiện tại, kết quả sẽ phụ thuộc lô dữ liệu và không còn giống training. Cần lưu chiến lược imputation, thống kê từng feature, feature order, hành vi khi cả cột thiếu và phiên bản schema.

### 4.2. Scaler

StandardScaler lưu mean và scale; MinMaxScaler lưu min/range; RobustScaler lưu median và quantile range. Các tham số này là trạng thái học từ training data.

$$
z_j=\frac{x_j-\mu_j}{s_j}
$$

Serving phải dùng đúng $\mu_j$ và $s_j$ đã fit. Không tính lại trên production data.

### 4.3. Encoder và vocabulary

OneHotEncoder lưu category vocabulary theo từng cột và mapping sang vị trí trong vector. OrdinalEncoder lưu thứ tự/mapping category. Text vectorizer có thể lưu vocabulary, IDF weights và tokenization configuration.

Với category chưa từng thấy, phải định nghĩa rõ: từ chối input, gán về nhóm other đã được huấn luyện, hoặc dùng handle_unknown phù hợp như ignore. Không tự thêm category mới lúc inference vì số chiều và ý nghĩa input của estimator sẽ thay đổi.

### 4.4. Feature selection và dimensionality reduction

SelectKBest, PCA hoặc feature selector khác có thể lưu feature indices, component vectors và tham số đã fit. Chỉ lưu tên thuật toán là chưa đủ; cần lưu object đã fit và feature order đầu vào.

### 4.5. Feature names và thứ tự

Sai thứ tự cột có thể không gây exception nếu số chiều vẫn đúng, nhưng model sẽ đọc nhầm giá trị. Bundle cần lưu danh sách feature input và, khi cần, feature names sau biến đổi. Lấy feature names từ transformer hỗ trợ get_feature_names_out; lưu schema version và test thứ tự.

### 4.6. Missing và unknown values

Contract phải phân biệt missing được impute, missing bị từ chối, unknown category được ignore/map/reject, NaN/Inf, giá trị ngoài miền và feature mới chưa có trong schema. Hành vi này là một phần preprocessing contract, không để mặc định ngầm.

## 5. Estimator, class order và semantics prediction

### 5.1. Lưu estimator đã fit

Bundle phải chứa estimator đã fit hoặc tham chiếu artifact bất biến có checksum. Ghi model family, hyperparameters, model version, training run ID và phiên bản thư viện tạo artifact.

### 5.2. Classification output

Estimator có thể trả predict (class label), predict_proba (xác suất theo thứ tự classes_) hoặc decision_function (raw score). Không xem các output này là tương đương; decision score không tự động là xác suất.

### 5.3. Positive class

Không mặc định cột probability thứ hai luôn là positive class. Dùng classes_ để tìm index của lớp nghiệp vụ, rồi lưu positive_class và class_order trong metadata.

### 5.4. Regression output

Nếu target được scale hoặc log-transform, estimator trả output trên thang biến đổi. Bundle cần đóng gói inverse transform để trả giá trị theo đơn vị nghiệp vụ.

### 5.5. Metadata estimator

Ghi model version, estimator type, hyperparameters đã resolve, class order/target unit, training data/label version, code commit, training run, metric tham chiếu, thời điểm fit và trạng thái phê duyệt. Metric offline là thông tin lineage, không phải cam kết production.

## 6. Postprocessing: calibration, threshold và mapping

### 6.1. Decision threshold

Với binary classifier:

$$
\hat y =
\begin{cases}
1 & \text{nếu } p(y=1\mid x)\ge t,\\
0 & \text{nếu } p(y=1\mid x)<t.
\end{cases}
$$

Threshold t thường được chọn trên validation theo chi phí false positive/false negative, precision/recall constraint hoặc chính sách nghiệp vụ. Nếu đánh giá dùng threshold 0,35 mà serving dùng 0,5, hành vi quyết định đã thay đổi dù weights giống nhau. Lưu threshold, positive class, tiêu chí chọn và threshold version.

### 6.2. Calibration

Calibration giúp probability phản ánh tần suất quan sát tốt hơn. Calibrator như Platt scaling hoặc isotonic regression phải được fit bằng dữ liệu phù hợp và lưu cùng model.

Thứ tự inference phải đúng với cách đánh giá: preprocessing → base estimator → calibrator → threshold → class mapping. Nếu dùng CalibratedClassifierCV, có thể đóng gói estimator đã calibration. Không chỉ lưu tên phương pháp mà bỏ calibrator đã fit.

### 6.3. Class mapping

Ví dụ model trả 0/1 nhưng ứng dụng cần normal/review. Lưu mapping tường minh, gắn với class order. Không suy ra mapping từ alphabet hoặc thứ tự dictionary.

### 6.4. Regression inverse transform

Nếu y được log-transform trước training, postprocessing cần inverse transform về đơn vị gốc. Ghi phép biến đổi/tham số, đơn vị target, rounding và cách xử lý giá trị ngoài miền/overflow.

### 6.5. Business rules và abstention

Một số ứng dụng cần giới hạn score, yêu cầu review thủ công hoặc từ chối dự đoán khi thiếu feature quan trọng. Phân biệt prediction của model với quyết định nghiệp vụ sau model. Version hóa rule và audit thay đổi.

## 7. Dùng scikit-learn Pipeline và ColumnTransformer

### 7.1. Ví dụ cấu trúc

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression

numeric_features = ["age", "monthly_spend"]
categorical_features = ["region"]

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])
categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer([
    ("numeric", numeric_pipeline, numeric_features),
    ("categorical", categorical_pipeline, categorical_features),
])

inference_pipeline = Pipeline([
    ("preprocessor", preprocessor),
    ("classifier", LogisticRegression(max_iter=2000)),
])
~~~

### 7.2. Fit đúng split

~~~python
from sklearn.model_selection import train_test_split

X_train, X_valid, y_train, y_valid = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=42
)
inference_pipeline.fit(X_train, y_train)
valid_probability = inference_pipeline.predict_proba(X_valid)
~~~

Toàn bộ preprocessing được fit từ X_train. Khi predict X_valid, pipeline dùng trạng thái đã fit mà không học lại từ validation.

### 7.3. Feature order trong ColumnTransformer

ColumnTransformer chọn cột theo danh sách đã khai báo. Lưu những danh sách này trong bundle schema. Khi serving nhận DataFrame, reorder theo contract trước khi gọi pipeline.

### 7.4. Pipeline và postprocessing

Có thể dùng wrapper estimator hoặc class inference riêng để nối predict_proba, calibrator, threshold và mapping. Nếu wrapper có trạng thái đã fit, nó cũng phải được serialize và test. Nếu postprocessing chỉ là cấu hình, lưu config bất biến trong bundle.

## 8. Custom transformer và khả năng serialize

### 8.1. Định nghĩa transformer ở module có thể import

Transformer tùy chỉnh nên là class ở top-level của module Python ổn định, không phải class lồng trong function hoặc notebook cell. Pickle/joblib lưu tham chiếu module và tên class; runtime load phải import được đúng class đó.

~~~python
import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin

class ClipNumericFeatures(BaseEstimator, TransformerMixin):
    def __init__(self, lower=0.0, upper=1_000_000.0):
        self.lower = lower
        self.upper = upper

    def fit(self, X, y=None):
        self.n_features_in_ = X.shape[1]
        return self

    def transform(self, X):
        values = np.asarray(X, dtype=float)
        if values.shape[1] != self.n_features_in_:
            raise ValueError("Unexpected number of features")
        return np.clip(values, self.lower, self.upper)
~~~

### 8.2. Những điều cần tránh

- Lambda hoặc local function không import lại được.
- Class chỉ tồn tại trong notebook.
- Thay đổi class implementation nhưng giữ bundle version.
- Dùng global state hoặc đọc file ngoài không khai báo.
- Transformer phụ thuộc package không được pin.
- Transform có side effect hoặc kết quả không deterministic.

### 8.3. Version custom code

Đưa custom transformer vào package/repository có version. Lưu commit/package version trong manifest và dependency lock. Khi logic transform đổi, tạo bundle mới và chạy golden tests.

### 8.4. Feature names

Nếu transformer tạo hoặc đổi tên feature, triển khai get_feature_names_out khi phù hợp. Test số lượng, tên và thứ tự feature sau transform.

## 9. Input/output schema và serving contract

### 9.1. Input schema

Schema cần quy định tên, kiểu, đơn vị, nullable, miền giá trị và category behavior.

~~~yaml
schema_version: customer-risk-input-v2
features:
  - name: age
    type: number
    unit: year
    required: true
    minimum: 0
    maximum: 120
  - name: monthly_spend
    type: number
    unit: VND
    required: true
    minimum: 0
  - name: region
    type: string
    required: true
    unknown_category: ignore
~~~

### 9.2. Output schema

~~~yaml
schema_version: customer-risk-output-v1
fields:
  - name: risk_score
    type: number
    range: [0, 1]
  - name: decision
    type: string
    allowed_values: [normal, review]
  - name: bundle_version
    type: string
  - name: model_version
    type: string
~~~

Phân biệt probability đã calibration với raw score. Output cần có version để caller biết semantics.

### 9.3. Batch contract

Batch scoring nhận file/table có schema xác định, trả output có record ID, score, decision và bundle version. Kiểm tra schema trước khi chạy; giữ ID gốc để join; ghi input snapshot/version và model bundle version; staging output trước khi publish; retry idempotent theo partition và record ID.

### 9.4. Online API contract

Online endpoint cần request schema có validation, response schema ổn định, timeout/deadline, error code, request/correlation ID, model/bundle version, giới hạn payload/rate/concurrency và authentication/authorization.

### 9.5. Schema evolution

Thay đổi feature name, type, unit, nullable hoặc semantics là thay đổi contract. Breaking change cần schema version mới hoặc adapter được kiểm thử. Không âm thầm đổi đơn vị VND thành USD dưới cùng tên monthly_spend.

## 10. Cấu trúc bundle và artifact manifest

### 10.1. Cấu trúc thư mục

~~~text
customer-risk-bundle/
    manifest.json
    bundle.joblib
    input-schema.json
    output-schema.json
    requirements.lock
    checksums.sha256
    signature
~~~

bundle.joblib chứa preprocessing đã fit, estimator đã fit và postprocessing config. Nếu tách calibrator hoặc postprocess config thành artifact riêng, manifest phải tham chiếu version và checksum của từng thành phần.

### 10.2. Manifest cần những trường nào?

- bundle_id và bundle_version.
- model_version và training_run_id.
- pipeline artifact URI, size và checksum.
- postprocessing version/config.
- input/output schema versions.
- feature schema và feature order.
- dataset/label version tham chiếu.
- code repository/commit.
- dependency lock hash và runtime.
- creation time, owner, approval và provenance.
- signature/key ID nếu dùng ký artifact.

### 10.3. Ví dụ manifest JSON

~~~json
{
  "bundle_id": "customer-risk",
  "bundle_version": "1.2.0",
  "model_version": "risk-logistic-v3",
  "artifact": "bundle.joblib",
  "input_schema": "input-schema.json",
  "output_schema": "output-schema.json",
  "feature_schema_version": "customer-features-v4",
  "training_run_id": "run-2026-10-18-001",
  "dataset_version": "transactions-v12",
  "label_version": "labels-v5",
  "code_commit": "full-commit-id",
  "dependency_lock": "requirements.lock"
}
~~~

Các giá trị chỉ minh họa cấu trúc; manifest thật phải dùng định danh và checksum đầy đủ.

### 10.4. Bundle immutable

Sau khi publish, không ghi đè nội dung dưới cùng bundle version. Nếu threshold, mapping, preprocessing hoặc schema thay đổi, tạo bundle version mới dù weights không đổi. Điều này giúp truy lại chính xác policy đã tạo prediction.

### 10.5. Một bundle hay nhiều file?

Có thể phát hành thư mục bất biến hoặc archive duy nhất chứa các file thành phần. Dù chọn cách nào, manifest phải định danh mọi thành phần và checksum; quá trình tải phải kiểm tra toàn bộ bundle trước khi phục vụ traffic.

## 11. Version dữ liệu, nhãn, code và dependency

### 11.1. Dataset và label version

Lưu dataset snapshot/version, schema, source query/build revision, label version, guideline và class mapping. Không chỉ ghi tên file mutable như latest.csv.

### 11.2. Code version

Ghi repository và Git commit hash đầy đủ. Nếu working tree dirty, commit thay đổi hoặc lưu patch/diff được liên kết với run; không giả vờ branch name là định danh bất biến.

### 11.3. Dependency lock

Lưu lockfile đã pin phiên bản Python/package và hash khi công cụ hỗ trợ. Các thư viện scikit-learn, NumPy, SciPy, pandas và joblib có thể ảnh hưởng khả năng load và hành vi số học.

### 11.4. Runtime metadata

Ghi Python version, OS/architecture, container image digest, CPU/GPU runtime khi liên quan và serialization format. Tag Docker như latest có thể thay đổi; ưu tiên digest bất biến.

### 11.5. Training lineage

Bundle nên tham chiếu experiment/run đã tạo ra nó. Người vận hành cần truy ngược được dữ liệu, nhãn, split, code, config và metric của lần train.

## 12. Checksum, chữ ký và provenance

### 12.1. SHA-256 checksum

Checksum phát hiện nội dung byte thay đổi:

$$
h=\operatorname{SHA256}(\text{artifact bytes})
$$

Tính checksum cho pipeline, config, schema, lockfile và archive. Khi tải bundle, tính lại và so sánh trước khi load.

### 12.2. Hash không chứng minh nguồn gốc

Hash trùng cho biết byte content khớp với giá trị đã biết; nó không chứng minh ai phát hành artifact. Nếu attacker có thể thay cả file lẫn manifest/checksum, checksum đơn thuần không bảo vệ được nguồn gốc.

### 12.3. Chữ ký số

Có thể ký manifest hoặc archive bằng khóa phát hành được bảo vệ (KMS/HSM hoặc signing service). Serving xác minh chữ ký bằng public key tin cậy trước khi nạp artifact. Không lưu private key trong bundle hoặc repository.

### 12.4. Provenance

Provenance ghi ai/quy trình nào tạo bundle, từ run nào, dùng code/data/dependencies nào, được review/phê duyệt ra sao. Đây là nền tảng cho audit và rollback.

### 12.5. Ví dụ tính checksum

~~~python
from hashlib import sha256
from pathlib import Path

def sha256_file(path, chunk_size=1024 * 1024):
    digest = sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()

print(sha256_file("bundle.joblib"))
~~~

## 13. Serialization và bảo mật pickle/joblib

### 13.1. Joblib

Joblib thuận tiện với scikit-learn và NumPy objects. Nó có thể lưu pipeline cùng estimator và transformer đã fit. Việc load phụ thuộc Python/package/class definitions tương thích.

### 13.2. Pickle/joblib không an toàn với nguồn không tin cậy

Deserialize pickle-based artifact có thể thực thi code. Không load model do người dùng không tin cậy gửi lên, không tải artifact tùy tiện từ URL không xác thực và không coi checksum tự khai báo là bằng chứng tin cậy.

Chỉ load artifact từ registry/storage được kiểm soát; xác minh checksum và chữ ký theo quy trình phát hành.

### 13.3. skops.io và ONNX

skops.io hỗ trợ kiểm tra loại object trước khi tin cậy trong hệ sinh thái scikit-learn; vẫn cần xác minh type và compatibility. ONNX có thể hỗ trợ runtime khác Python nếu estimator/operator được hỗ trợ; custom preprocessing hoặc postprocessing có thể cần export riêng.

Mọi chuyển đổi định dạng phải có golden prediction tests giữa source pipeline và runtime đích.

### 13.4. Tách quyền

Serving thường chỉ cần quyền đọc bundle và feature source. Không cấp quyền ghi/xóa model registry nếu service không cần. Dùng workload identity/secret manager cho credentials; không nhúng secret vào archive hoặc manifest.

### 13.5. Kiểm tra trước khi load

1. Xác minh nguồn registry/storage.
2. Xác minh signature nếu có.
3. Kiểm tra checksum từng artifact.
4. Kiểm tra bundle/schema version.
5. Kiểm tra dependency/runtime compatibility.
6. Chỉ sau đó mới deserialize trong môi trường được kiểm soát.

## 14. Ví dụ đầu cuối: tạo bundle bằng Pipeline và joblib

Ví dụ sau tạo dữ liệu minh họa, fit preprocessing và logistic regression trong một Pipeline, chọn threshold minh họa, đóng gói pipeline cùng postprocessing/schema/metadata, lưu bằng joblib và tạo manifest kèm checksum. Trong dự án thực tế, thay dữ liệu mô phỏng bằng dataset version đã được đóng băng và ghi đúng run/code/environment IDs.

~~~python
from pathlib import Path
from hashlib import sha256
import json
import platform
import sys

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


def sha256_file(path, chunk_size=1024 * 1024):
    digest = sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


# Du lieu gia lap; production phai tham chieu dataset version cu the.
rng = np.random.default_rng(42)
n_rows = 2400

X = pd.DataFrame({
    "age": rng.normal(40, 12, n_rows).clip(18, 90),
    "monthly_spend": rng.lognormal(14, 0.7, n_rows),
    "region": rng.choice(
        ["north", "central", "south"],
        size=n_rows,
        p=[0.4, 0.25, 0.35],
    ),
})
signal = (
    0.025 * (X["age"] - 40)
    + 0.000018 * (X["monthly_spend"] - X["monthly_spend"].median())
    + 0.45 * (X["region"] == "south").astype(float)
)
probability = 1.0 / (1.0 + np.exp(-signal))
y = (rng.random(n_rows) < probability).astype(int)

numeric_features = ["age", "monthly_spend"]
categorical_features = ["region"]
feature_columns = numeric_features + categorical_features

X_train, X_valid, y_train, y_valid = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=7
)

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])
categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer([
    ("numeric", numeric_pipeline, numeric_features),
    ("categorical", categorical_pipeline, categorical_features),
])

pipeline = Pipeline([
    ("preprocessor", preprocessor),
    ("classifier", LogisticRegression(max_iter=2000)),
])
pipeline.fit(X_train[feature_columns], y_train)

# Threshold minh hoa; production phai chon tren validation theo criterion.
threshold = 0.40
classifier = pipeline.named_steps["classifier"]
class_order = classifier.classes_.tolist()
positive_class = 1
positive_class_index = class_order.index(positive_class)

bundle = {
    "bundle_id": "customer-risk",
    "bundle_version": "1.0.0",
    "pipeline": pipeline,
    "input_schema": {
        "schema_version": "customer-risk-input-v1",
        "feature_columns": feature_columns,
        "numeric_features": numeric_features,
        "categorical_features": categorical_features,
        "unknown_category_policy": "ignore",
    },
    "postprocessing": {
        "positive_class": positive_class,
        "positive_class_index": positive_class_index,
        "class_order": class_order,
        "threshold": threshold,
        "label_mapping": {"0": "normal", "1": "review"},
        "threshold_version": "threshold-v1",
        "calibration": "not_applied_in_this_example",
    },
    "metadata": {
        "model_type": "LogisticRegression",
        "training_run_id": "example-run-001",
        "dataset_version": "synthetic-example-v1",
        "label_version": "synthetic-labels-v1",
        "python_version": sys.version,
        "platform": platform.platform(),
        "scikit_learn_version": sklearn.__version__,
        "joblib_version": joblib.__version__,
    },
}

bundle_dir = Path("artifacts/customer-risk-bundle-1.0.0")
bundle_dir.mkdir(parents=True, exist_ok=True)
pipeline_path = bundle_dir / "bundle.joblib"
joblib.dump(bundle, pipeline_path)

manifest = {
    "bundle_id": bundle["bundle_id"],
    "bundle_version": bundle["bundle_version"],
    "artifact": pipeline_path.name,
    "artifact_sha256": sha256_file(pipeline_path),
    "input_schema_version": bundle["input_schema"]["schema_version"],
    "threshold_version": bundle["postprocessing"]["threshold_version"],
    "training_run_id": bundle["metadata"]["training_run_id"],
    "dataset_version": bundle["metadata"]["dataset_version"],
    "label_version": bundle["metadata"]["label_version"],
    "python_version": bundle["metadata"]["python_version"],
    "scikit_learn_version": sklearn.__version__,
    "joblib_version": joblib.__version__,
}
(bundle_dir / "manifest.json").write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2),
    encoding="utf-8",
)

print("Bundle directory:", bundle_dir)
print("Artifact SHA-256:", manifest["artifact_sha256"])
print("Validation rows:", len(X_valid))
~~~

### 14.1. Những gì đã được đóng gói?

- Imputer median và most-frequent đã fit.
- StandardScaler đã fit.
- OneHotEncoder cùng category vocabulary đã fit.
- LogisticRegression đã fit.
- Class order và positive class.
- Threshold và label mapping.
- Input schema, feature order và version.
- Training/data/label/runtime metadata.
- Manifest và SHA-256 của artifact.

Ví dụ không áp dụng calibration; nếu production cần calibration, hãy fit calibrator đúng quy trình và thêm nó vào pipeline/bundle, rồi kiểm tra thứ tự calibration → threshold.

## 15. Prediction wrapper: nạp bundle và áp dụng đúng ba giai đoạn

Wrapper xác thực feature cần thiết, sắp xếp đúng feature order, gọi pipeline đã đóng gói và áp dụng threshold/class mapping. Trong service thật, bổ sung validation kiểu/miền đầy đủ theo schema.

~~~python
from pathlib import Path
import joblib
import numpy as np
import pandas as pd


def load_bundle(bundle_path, expected_sha256=None):
    path = Path(bundle_path)
    if not path.is_file():
        raise FileNotFoundError(path)

    if expected_sha256 is not None:
        actual_hash = sha256_file(path)
        if actual_hash != expected_sha256:
            raise ValueError("Bundle checksum mismatch")

    bundle = joblib.load(path)
    required_keys = {
        "bundle_id",
        "bundle_version",
        "pipeline",
        "input_schema",
        "postprocessing",
        "metadata",
    }
    missing = required_keys.difference(bundle)
    if missing:
        raise ValueError(f"Invalid bundle, missing keys: {sorted(missing)}")
    return bundle


def predict_with_bundle(bundle, records):
    schema = bundle["input_schema"]
    post = bundle["postprocessing"]
    feature_columns = schema["feature_columns"]

    frame = pd.DataFrame(records)
    missing = set(feature_columns).difference(frame.columns)
    if missing:
        raise ValueError(f"Missing required features: {sorted(missing)}")

    # Reorder columns exactly as declared by the bundle.
    X_request = frame.loc[:, feature_columns].copy()

    numeric_features = schema["numeric_features"]
    numeric_values = X_request[numeric_features].apply(
        pd.to_numeric, errors="coerce"
    )
    if np.isinf(numeric_values.to_numpy(dtype=float)).any():
        raise ValueError("Infinite numeric feature value")

    probabilities = bundle["pipeline"].predict_proba(X_request)
    class_order = post["class_order"]
    positive_class = post["positive_class"]
    positive_index = class_order.index(positive_class)

    scores = probabilities[:, positive_index]
    threshold = float(post["threshold"])
    negative_classes = [
        label for label in class_order if label != positive_class
    ]
    if len(negative_classes) != 1:
        raise ValueError("This wrapper expects binary classification")

    negative_class = negative_classes[0]
    mapping = post["label_mapping"]
    decisions = np.where(
        scores >= threshold,
        mapping[str(positive_class)],
        mapping[str(negative_class)],
    )

    results = []
    for score, decision in zip(scores, decisions):
        if not np.isfinite(score) or not 0.0 <= score <= 1.0:
            raise ValueError("Invalid probability returned by estimator")
        results.append({
            "risk_score": float(score),
            "decision": str(decision),
            "bundle_id": bundle["bundle_id"],
            "bundle_version": bundle["bundle_version"],
            "threshold_version": post["threshold_version"],
        })
    return results


loaded_bundle = load_bundle(
    "artifacts/customer-risk-bundle-1.0.0/bundle.joblib"
)
sample_requests = [
    {"age": 52, "monthly_spend": 18_000_000, "region": "south"},
    {"age": 29, "monthly_spend": 5_000_000, "region": "north"},
]
print(predict_with_bundle(loaded_bundle, sample_requests))
~~~

### 15.1. Lưu ý về class mapping

Ví dụ dùng string key "0" và "1" trong JSON-compatible mapping. Với nhãn phức tạp, chuẩn hóa class ID trong schema và kiểm tra mapping bao phủ đầy đủ class_order. Không giả định mọi classifier đều binary.

### 15.2. Lưu ý về checksum

Hàm load nhận expected hash từ manifest đã được xác thực. Không tin manifest tải cùng nguồn không tin cậy mà chưa kiểm tra chữ ký/provenance; attacker có thể thay cả artifact và hash.

## 16. Round-trip và golden prediction equivalence

### 16.1. Serialization round-trip

Sau khi dump rồi load, prediction trên cùng input phải tương đương trong tolerance đã định:

~~~python
import joblib
import numpy as np

joblib.dump(bundle, "roundtrip-test.joblib")
loaded = joblib.load("roundtrip-test.joblib")

before = bundle["pipeline"].predict_proba(X_valid[feature_columns])
after = loaded["pipeline"].predict_proba(X_valid[feature_columns])

np.testing.assert_allclose(
    before,
    after,
    rtol=1e-10,
    atol=1e-12,
)
~~~

Round-trip kiểm tra artifact có thể serialize/load trong cùng môi trường. Nó không chứng minh runtime production khác có compatibility.

### 16.2. Golden dataset

Golden dataset là tập input đã review cùng output tham chiếu. Nên có mẫu phổ biến, missing được phép, biên miền numeric, category phổ biến/unknown, mẫu gần threshold và mẫu phải bị từ chối theo contract.

Khi thay bundle hoặc runtime, so sánh output với golden reference theo tolerance và policy đã thống nhất.

### 16.3. Prediction equivalence

Kiểm tra ba tầng:
1. Pipeline trước dump và pipeline sau load.
2. Wrapper offline và serving runtime.
3. Model source và định dạng export/runtime khác như ONNX nếu có.

So sánh probability, decision, class mapping và metadata version, không chỉ class label.

### 16.4. Tolerance

Không đặt tolerance tùy tiện. Sai khác số học nhỏ có thể xuất hiện do BLAS, CPU/GPU hoặc phiên bản thư viện. Tolerance cần dựa trên yêu cầu nghiệp vụ, precision của model và tác động lên decision boundary.

## 17. Batch và online serving cùng dùng một bundle

### 17.1. Batch scoring

Batch job đọc dữ liệu theo chunk, validate input schema, gọi prediction wrapper và ghi output có record ID cùng bundle version. Ghi vào staging trước, publish khi partition thành công. Retry cần idempotent theo record ID + input version + bundle version.

### 17.2. Online serving

Online API load bundle một lần khi process khởi động, kiểm tra manifest/checksum, chạy smoke test rồi mới báo readiness. Mỗi request được validate theo input schema, gọi wrapper và trả response theo output schema.

### 17.3. API contract minh họa

~~~yaml
request:
  schema_version: customer-risk-input-v1
  fields:
    age: number
    monthly_spend: number
    region: string

response:
  schema_version: customer-risk-output-v1
  fields:
    risk_score: number
    decision: string
    bundle_id: string
    bundle_version: string
    threshold_version: string
~~~

### 17.4. API wrapper minh họa

~~~python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Customer Risk API")
bundle = load_bundle(
    "artifacts/customer-risk-bundle-1.0.0/bundle.joblib"
)


class PredictionRequest(BaseModel):
    age: float = Field(ge=0, le=120)
    monthly_spend: float = Field(ge=0)
    region: str


@app.get("/health")
def health():
    return {"status": "ok", "bundle_version": bundle["bundle_version"]}


@app.post("/v1/predict")
def predict(request: PredictionRequest):
    try:
        result = predict_with_bundle(bundle, [request.model_dump()])
        return result[0]
    except (ValueError, KeyError) as error:
        raise HTTPException(
            status_code=422,
            detail="Invalid inference input",
        ) from error
~~~

Trong môi trường dùng Pydantic v1, phương thức chuyển model thành dictionary có thể là dict thay vì model_dump. Pin dependency và kiểm thử API contract theo runtime thực tế.

### 17.5. Không nhân đôi preprocessing

Batch và online có thể có adapter input khác nhau, nhưng cả hai phải gọi cùng pipeline đã fit trong bundle. Không tự viết lại scaler/encoder riêng cho từng serving path.

## 18. Determinism, compatibility và schema evolution

### 18.1. Deterministic behavior

Cùng input, bundle và runtime nên tạo output nhất quán trong giới hạn đã xác định. Sai khác có thể đến từ randomized estimator/transform, parallel numerical operations, CPU/GPU kernels, phiên bản thư viện, thứ tự dữ liệu/feature hoặc timestamp/timezone. Ghi seed và runtime; không tuyên bố bitwise determinism nếu chưa kiểm chứng.

### 18.2. Backward compatibility

Thay đổi output field, feature type hoặc semantics có thể phá caller cũ. Dùng schema version, compatibility test và migration window. Không thay nghĩa của field mà vẫn giữ schema version cũ.

### 18.3. Bundle version khác model version

Weights có thể không đổi nhưng threshold, calibration, feature schema hoặc mapping thay đổi. Model version có thể giữ nguyên, nhưng bundle version phải đổi vì hành vi inference đã đổi.

### 18.4. Compatibility matrix

Manifest/release record nên xác định tổ hợp đã kiểm thử: model version, preprocessing version, postprocessing version, input/output schema, runtime/dependency và serving application version. Không ghép tùy ý component chỉ vì chúng có thể load.

### 18.5. Deprecation

Thông báo trước khi ngừng schema hoặc bundle cũ. Giữ adapter nếu cần, đo traffic theo version và chỉ retire khi caller đã migrate.

## 19. Docker và reproducible packaging

### 19.1. Tách image và bundle

Container image chứa application code, runtime và dependency. Bundle chứa pipeline đã fit, postprocessing, schema và manifest. Image có thể chứa bundle bất biến hoặc tải bundle theo version lúc startup. Ghi cả image digest và bundle version để truy lại tổ hợp đã chạy.

### 19.2. Dockerfile minh họa

~~~dockerfile
FROM python:3.11-slim
WORKDIR /app

COPY requirements.lock .
RUN pip install --no-cache-dir --require-hashes -r requirements.lock

COPY src/ /app/src/
COPY artifacts/customer-risk-bundle-1.0.0/ /app/bundle/

ENV BUNDLE_PATH=/app/bundle/bundle.joblib
ENV PYTHONUNBUFFERED=1

CMD ["uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8080"]
~~~

requirements.lock cần được tạo từ environment đã kiểm thử, có pin version và hash phù hợp. Không dùng tag latest cho image production; publish và ghi digest.

### 19.3. Readiness

Service chỉ báo ready sau khi bundle tải thành công, signature/checksum hợp lệ, schema/metadata hợp lệ, model deserialize trong runtime tương thích, smoke prediction thành công và dependency thiết yếu sẵn sàng.

### 19.4. Reproducible archive

Nếu phát hành một archive duy nhất, archive cần chứa manifest, pipeline, postprocessing, schema và lockfile. Tạo checksum/signature cho archive; khi giải nén, kiểm tra checksum thành phần nếu manifest định nghĩa.

### 19.5. Không nhúng secret

Không bake token, password, private key hoặc credential vào image/bundle. Dùng secret manager/workload identity và cấp quyền tối thiểu.

## 20. Monitoring, version-aware telemetry và rollback

### 20.1. Ghi version cho mỗi prediction

Telemetry cần gắn bundle_id/version, model_version, preprocessing/schema version, postprocessing/threshold version, serving application/image digest và request/correlation ID nếu phù hợp. Nếu không có version, khó giải thích vì sao hai prediction cùng input lại khác nhau sau release.

### 20.2. Theo dõi preprocessing

Theo dõi missing rate, unknown category rate, out-of-range values, schema failures và feature distribution để phát hiện training-serving skew hoặc input contract bị vi phạm.

### 20.3. Theo dõi model/postprocessing

Theo dõi score distribution, class/decision distribution, threshold crossing rate, calibration khi có ground truth, fallback rate và prediction latency. Khi nhãn đến, tính metric theo cohort trưởng thành.

### 20.4. Rollout

Có thể dùng shadow (chạy bundle mới trên bản sao input, không dùng output để quyết định), canary (chuyển một phần traffic), blue-green (chuẩn bị môi trường mới rồi chuyển traffic) hoặc batch cutover (chạy song song trên partition mẫu).

### 20.5. Rollback

Giữ bundle trước đó cùng runtime tương thích. Khi rollback, khôi phục cả preprocessing, estimator, postprocessing và schema contract. Không chỉ đổi weights trong khi giữ threshold/encoder mới.

### 20.6. Điều kiện rollback

Định nghĩa trước bundle load/validation failure, golden/parity check fail, error/timeout hoặc latency vượt ngưỡng, feature/schema failures tăng, prediction distribution bất thường và business guardrail suy giảm. Ghi release event, version trước/sau, lý do và kết quả rollback.

## 21. Test strategy trước khi phát hành

### 21.1. Unit tests

Test transformer riêng: imputer values, scaler parameters, encoder unknown behavior, feature order, custom transformer shape và postprocessing threshold.

### 21.2. Integration tests

Load bundle hoàn chỉnh, gửi input hợp lệ/không hợp lệ, kiểm tra output schema, mapping và version metadata.

### 21.3. Round-trip tests

Dump/load bundle trong đúng runtime; so sánh prediction trước và sau serialization.

### 21.4. Golden tests

So sánh prediction với reference trên tập mẫu đã review, bao gồm edge cases và trường hợp sát threshold.

### 21.5. Compatibility tests

Thử trong container/runtime dự kiến. Kiểm tra package lock, custom transformer imports, model loading và schema compatibility.

### 21.6. Security tests

Xác minh nguồn artifact, signature/checksum, quyền storage và việc log không chứa PII/secret. Không load pickle không tin cậy trong production.

### 21.7. Performance tests

Đo bundle load time, cold-start, warm latency, p50/p95/p99, throughput, memory footprint và artifact size.

### 21.8. Release gate

Chỉ publish khi test bắt buộc pass, manifest đầy đủ, bundle version immutable, owner/approval rõ và rollback artifact còn khả dụng.

## 22. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ serialize estimator | Thiếu imputer, scaler hoặc encoder đã fit | Đóng gói pipeline hoàn chỉnh |
| Fit lại scaler ở serving | Thống kê khác training | Dùng transformer đã fit trong bundle |
| Không lưu vocabulary | Category mapping thay đổi | Lưu encoder đã fit và unknown policy |
| Sai feature order | Model có thể chạy nhưng đọc nhầm cột | Validate schema và reorder theo contract |
| Bỏ quên threshold | Decision khác kết quả đánh giá | Lưu threshold/version trong postprocessing |
| Giả định probability column thứ hai là positive | Lấy nhầm score | Tra index từ classes_ |
| Bỏ calibrator | Probability semantics thay đổi | Đóng gói calibrator đã fit |
| Custom transformer chỉ có trong notebook | Runtime không import được | Đặt class trong package có version |
| Dùng pickle từ nguồn không tin cậy | Nguy cơ thực thi code | Chỉ load nguồn tin cậy, verify signature |
| Chỉ lưu hash, không có provenance | Không biết artifact do ai/từ run nào tạo | Manifest và chữ ký |
| Ghi đè bundle version cũ | Không thể tái lập prediction lịch sử | Bundle immutable, tạo version mới |
| Không pin dependency | Load lỗi hoặc hành vi khác | Lockfile/container digest |
| Không test round-trip | Artifact có thể không load | Save/load tests trong runtime mục tiêu |
| Chỉ test một mẫu | Bỏ sót edge case | Golden dataset đa dạng |
| Deploy từng component riêng | Version preprocessing/model/postprocessing lệch nhau | Atomic bundle release |
| Không version output schema | Caller nhận semantics thay đổi | Schema version và compatibility tests |
| Log toàn bộ request | Rò rỉ dữ liệu nhạy cảm | Log metadata tối thiểu, masking |
| Rollback chỉ model weights | Threshold/encoder/schema vẫn mới | Rollback toàn bundle |

## 23. Bài tập tự luyện

### Bài 1 — Thành phần của bundle

Một nhóm chỉ lưu logistic regression sau fit. Training có median imputation, standardization, one-hot encoding và threshold 0,35.

a. Liệt kê các thành phần cần đóng gói.

b. Vì sao estimator riêng không đủ?

c. Feature order nên được lưu ở đâu?

### Bài 2 — Encoder và category mới

Training chỉ thấy north, central, south. Production nhận category east.

a. Những chính sách xử lý nào có thể chọn?

b. Vì sao không tự thêm cột one-hot mới?

c. Cần lưu gì để tái lập encoder?

### Bài 3 — Positive class

Estimator có classes_ là ["normal", "risk"] và ứng dụng cần probability của risk.

a. Cách xác định đúng cột probability?

b. Vì sao không hard-code index 1?

c. Metadata nào cần ghi?

### Bài 4 — Threshold và bundle version

Weights không đổi nhưng threshold thay từ 0,35 sang 0,42.

a. Model version có nhất thiết đổi không?

b. Bundle version có cần đổi không?

c. Test nào cần chạy?

### Bài 5 — Custom transformer

Một transformer được định nghĩa trong notebook cell và serialize bằng joblib.

a. Vì sao runtime khác có thể không load được?

b. Nên đặt class ở đâu?

c. Cần version hóa những gì?

### Bài 6 — Security

Một model file được tải từ URL công khai kèm file checksum do cùng URL cung cấp.

a. Vì sao checksum đó chưa chứng minh nguồn gốc đáng tin?

b. Chữ ký số giải quyết phần nào?

c. Serving nên làm gì trước deserialize?

### Bài 7 — Round-trip parity

Prediction trước dump và sau load khác nhau đáng kể trên cùng golden input.

a. Liệt kê nguyên nhân có thể.

b. Những metadata nào cần so sánh?

c. Có được publish bundle không?

### Bài 8 — Training-serving parity

Training dùng median imputation và UTC rolling features; serving tự tính mean imputation và local time.

a. Những sai lệch nào xuất hiện?

b. Làm sao thiết kế pipeline/feature contract?

c. Test parity như thế nào?

### Bài 9 — Regression inverse transform

Target được log-transform trước training.

a. Inverse transform thuộc giai đoạn nào?

b. Nếu bỏ bước này output có ý nghĩa gì?

c. Cần kiểm tra đơn vị và miền output ra sao?

### Bài 10 — Release và rollback

Một release cập nhật preprocessing trước, estimator sau và threshold cuối cùng.

a. Rủi ro trong khoảng thời gian chuyển tiếp?

b. Thiết kế atomic release như thế nào?

c. Rollback phải khôi phục những thành phần nào?

### Gợi ý tự đối chiếu

1. (a) Imputer, scaler, encoder, estimator, threshold, class mapping, schema và metadata. (b) Estimator không chứa trạng thái preprocessing và policy output. (c) Input schema/manifest gắn với bundle version.
2. (a) Reject, map về other đã được train hoặc ignore theo cấu hình encoder. (b) Số chiều và semantics estimator đã học sẽ thay đổi. (c) Encoder đã fit, categories_, feature names và unknown policy.
3. (a) Tìm index của risk trong classes_. (b) Thứ tự phụ thuộc class labels/estimator. (c) Class order, positive class và mapping.
4. (a) Có thể giữ model version nếu weights không đổi. (b) Có, vì output decision thay đổi. (c) Threshold boundary, golden, contract và business metric tests.
5. (a) Pickle lưu module/class reference không import được từ notebook context khác. (b) Module Python có thể cài trong runtime. (c) Source commit/package version, dependency và bundle version.
6. (a) Attacker có thể thay file và checksum cùng lúc. (b) Signature xác minh artifact được ký bởi private key tương ứng với public key tin cậy. (c) Xác minh registry/source, signature, checksum và runtime trước load.
7. (a) Artifact hỏng, package mismatch, transformer code đổi, input order hoặc nondeterminism. (b) Bundle/model/preprocess/postprocess versions, runtime, schema và hash. (c) Không; cần điều tra và đạt parity gate.
8. (a) Imputation và time window khác semantics, gây training-serving skew. (b) Dùng cùng transformer/feature definitions, timezone và point-in-time contract. (c) Chạy cùng sample IDs/timestamps qua offline và serving, so feature/prediction trong tolerance.
9. (a) Postprocessing. (b) Output còn ở log scale, không đúng đơn vị nghiệp vụ. (c) Kiểm tra finite values, inverse transform, đơn vị và range hợp lệ.
10. (a) Một request có thể dùng các component không tương thích. (b) Đóng gói bundle immutable, validate toàn bộ rồi atomically chuyển traffic. (c) Preprocessing, estimator, calibration/threshold, mapping, schema và runtime tương thích.

## 24. Checklist đóng gói thành một đơn vị triển khai

- [ ] Một bundle version đại diện cho toàn bộ hành vi inference?
- [ ] Preprocessing đã fit được lưu cùng estimator?
- [ ] Imputer đã lưu đúng thống kê training?
- [ ] Scaler đã lưu đúng mean/scale/min/max?
- [ ] Encoder đã lưu vocabulary/category mapping?
- [ ] Feature names, order, types và units được ghi?
- [ ] Unknown category và missing behavior được định nghĩa?
- [ ] Estimator đã fit và class order/target semantics được lưu?
- [ ] Positive class được xác định tường minh?
- [ ] Calibration artifact được đóng gói nếu có?
- [ ] Threshold, class mapping và inverse transform được version hóa?
- [ ] Input/output schemas và compatibility rules được lưu?
- [ ] Custom transformer có thể import trong runtime serving?
- [ ] Manifest liên kết data, labels, code, run, dependency và artifacts?
- [ ] Lockfile/container digest tương ứng với môi trường đã kiểm thử?
- [ ] SHA-256 và signature/provenance được xác minh theo chính sách?
- [ ] Artifact chỉ được load từ nguồn tin cậy?
- [ ] Round-trip và golden prediction tests đã pass?
- [ ] Batch/online serving cùng dùng một bundle và contract?
- [ ] Bundle immutable, release atomic và có rollback?
- [ ] Telemetry ghi bundle/model/preprocess/postprocess versions?
- [ ] Logs không chứa secret hoặc dữ liệu nhạy cảm không cần thiết?

## 25. Tổng kết

Một đơn vị triển khai cần đóng gói toàn bộ chuỗi từ input đến output: validation/schema, preprocessing đã fit, estimator đã fit và postprocessing đã cấu hình. Imputer, scaler, encoder và vocabulary là trạng thái học từ training data; chúng phải được lưu cùng model hoặc được tham chiếu bằng version bất biến. Feature order, class order, threshold, calibration, class mapping và inverse transform đều ảnh hưởng semantics của prediction.

Pipeline và ColumnTransformer giúp giữ preprocessing cùng estimator trong một chuỗi có thể fit/predict thống nhất. Custom transformer phải được định nghĩa trong package importable và version hóa. Manifest cần liên kết bundle với data/label versions, code commit, training run, dependency lock, schema và checksums. Hash phát hiện thay đổi byte; signature và provenance xác minh nguồn phát hành. Pickle/joblib chỉ được load từ nguồn tin cậy trong runtime đã kiểm thử.

Trước khi phát hành, cần chạy round-trip, golden prediction equivalence, contract, compatibility, security và performance tests. Batch và online serving phải gọi cùng bundle, giữ đúng schema và postprocessing. Publish bundle immutable theo cách atomic, giám sát version đang chạy và rollback toàn bộ bundle khi có lỗi.

**Đóng gói đúng nghĩa là biến preprocessing, estimator và postprocessing thành một inference artifact có version, có contract và có thể nạp lại; cùng một input hợp lệ phải đi qua đúng chuỗi xử lý đã được huấn luyện, đánh giá và phê duyệt.**
