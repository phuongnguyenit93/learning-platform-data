# Quản lý sự nhất quán giữa feature dùng lúc train và lúc phục vụ

Một mô hình được huấn luyện tốt vẫn có thể dự đoán kém khi đưa vào hệ thống thật nếu dữ liệu đầu vào lúc phục vụ khác với dữ liệu mà mô hình đã học. Chẳng hạn, lúc huấn luyện hệ thống tính số phiên học trong 7 ngày theo múi giờ UTC và loại các sự kiện đến muộn; lúc phục vụ lại dùng giờ địa phương và tính cả bản ghi vừa đồng bộ. Hai cột cùng mang tên `sessions_7d`, nhưng ý nghĩa và giá trị thực tế đã khác nhau.

Hiện tượng này thường được gọi là **training-serving skew**: sự khác biệt giữa đặc trưng trong dữ liệu huấn luyện và đặc trưng được tạo ra khi mô hình phục vụ dự đoán. Nó có thể xuất phát từ công thức feature không thống nhất, cửa sổ thời gian khác nhau, độ trễ dữ liệu, xử lý missing khác nhau, phiên bản schema khác nhau hoặc preprocessing được fit sai cách.

Trong module **AI_MACHINE_LEARNING**, feature engineering không kết thúc ở việc tạo ra một bảng dữ liệu để huấn luyện. Đặc trưng cần có cùng định nghĩa, đơn vị, thời điểm tham chiếu và quy tắc biến đổi trong suốt vòng đời mô hình. Bài học này tập trung vào cách thiết kế **feature contract**, phối hợp dữ liệu offline và online, tái sử dụng phép biến đổi, kiểm tra parity và theo dõi sai lệch sau triển khai.

Sau bài học, bạn có thể:

- Giải thích training-serving skew và phân biệt nó với data drift, concept drift và leakage.
- Viết hợp đồng đặc trưng mô tả công thức, khóa, đơn vị, cửa sổ, thời điểm khả dụng và quy tắc missing.
- Phân biệt dữ liệu offline phục vụ huấn luyện với dữ liệu online phục vụ suy luận.
- Bảo đảm phép tổng hợp, join, encoding và chuẩn hóa giữ cùng ngữ nghĩa ở hai môi trường.
- Tái tạo feature theo thời điểm lịch sử và tránh dùng dữ liệu tương lai.
- Quản lý phiên bản feature, model, schema, backfill và dữ liệu đến muộn.
- Thiết kế kiểm thử parity, kiểm thử dữ liệu và giám sát freshness/drift trong production.

## 1. Vì sao train và serving có thể không nhất quán?

Trong huấn luyện, mô hình nhận một ma trận đặc trưng \(X_{\mathrm{train}}\) được xây dựng từ dữ liệu lịch sử. Khi phục vụ, hệ thống tạo một vector \(x_{\mathrm{serve}}\) cho yêu cầu dự đoán hiện tại. Mô hình chỉ hoạt động đúng nếu hai đầu vào tuân theo cùng hợp đồng dữ liệu và cùng phép biến đổi.

Ví dụ bài toán dự báo học viên có nguy cơ ngừng học trong 7 ngày tới. Một feature là số phiên học trong 7 ngày trước thời điểm dự đoán:

\[
sessions\_7d(t_0)
=\#\{e:t_e\in[t_0-7d,t_0)\}.
\]

Nếu pipeline huấn luyện dùng khoảng nửa mở \([t_0-7d,t_0)\), nhưng API online dùng điều kiện bao gồm cả \(t_0\), giá trị có thể chênh nhau ở biên. Nếu batch tính theo UTC còn API tính theo múi giờ thiết bị, kết quả cũng khác. Nếu offline dùng bản ghi đã được sửa hồi tố còn online chỉ thấy phiên bản cũ, chênh lệch càng khó phát hiện.

### 1.1. Những dạng training-serving skew thường gặp

| Nguồn sai lệch | Ví dụ | Hậu quả |
| --- | --- | --- |
| **Khác công thức** | Train đếm phiên học hoàn thành; serving đếm cả lần mở ứng dụng | Feature cùng tên nhưng khác ngữ nghĩa |
| **Khác cửa sổ thời gian** | Train dùng 7 ngày trước snapshot; serving dùng 168 giờ gần nhất theo cách làm tròn khác | Giá trị khác tại ranh giới |
| **Khác múi giờ** | Batch dùng UTC; API dùng giờ địa phương | Sự kiện rơi vào ngày/tuần khác nhau |
| **Khác nguồn dữ liệu** | Train lấy bảng đã làm sạch; serving lấy event stream thô | Missing, duplicate hoặc category khác |
| **Khác thời điểm khả dụng** | Train dùng dữ liệu đã đồng bộ muộn; serving không thể thấy bản ghi ấy tại thời điểm dự đoán | Offline đánh giá lạc quan |
| **Khác xử lý missing** | Train điền median; serving thay missing bằng 0 | Phân phối đầu vào đổi |
| **Khác encoding** | Train ánh xạ `premium` thành 2; serving ánh xạ thành 1 | Giá trị category bị diễn giải sai |
| **Khác thứ tự cột** | Vector online đặt `age` trước `sessions_7d`, model mong thứ tự ngược lại | Dự đoán sai dù kiểu dữ liệu hợp lệ |
| **Khác phiên bản** | Model mới đi cùng feature definition cũ | Tổ hợp artifact không tương thích |
| **Khác độ trễ cập nhật** | Feature online chưa cập nhật nhưng offline đã backfill | Feature stale hoặc khác thời điểm |

Một số sai lệch làm giá trị thay đổi rõ rệt; một số khác khó thấy vì kiểu dữ liệu và miền giá trị vẫn hợp lệ. Vì vậy, chỉ kiểm tra API có trả đủ cột không là chưa đủ.

### 1.2. Phân biệt skew với drift và leakage

Các khái niệm này có liên quan nhưng trả lời những câu hỏi khác nhau:

- **Training-serving skew:** feature được tạo hoặc phân phối khác nhau giữa train và serving.
- **Data drift:** phân phối đầu vào thay đổi theo thời gian so với dữ liệu tham chiếu, dù quy trình tạo feature có thể vẫn nhất quán.
- **Concept drift:** quan hệ giữa feature và nhãn thay đổi; cùng một feature value có thể dự báo kết quả khác ở giai đoạn mới.
- **Data leakage:** mô hình hoặc quy trình đánh giá sử dụng thông tin không được phép biết tại thời điểm dự đoán.

Ví dụ, nếu `sessions_7d` được tính đúng cùng một công thức nhưng học viên thay đổi hành vi theo mùa, phân phối feature có thể drift. Nếu train tính 7 ngày lịch còn serving tính 168 giờ, đó là skew. Nếu train vô tình dùng phiên học trong 7 ngày tương lai để tạo feature, đó là leakage. Một hệ thống có thể gặp nhiều vấn đề cùng lúc.

## 2. Feature contract: hợp đồng định nghĩa đặc trưng

Mỗi feature cần một định nghĩa đủ rõ để người tạo dữ liệu, người huấn luyện và hệ thống phục vụ hiểu giống nhau. Hợp đồng này nên được quản lý cùng mã nguồn hoặc metadata có version, thay vì chỉ nằm trong ghi chú cá nhân.

### 2.1. Những trường nên có trong hợp đồng

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `name` | Tên ổn định của feature | `sessions_7d` |
| `entity_key` | Đơn vị mà feature gắn vào | `student_id` |
| `description` | Ý nghĩa nghiệp vụ | Số phiên học trong 7 ngày trước thời điểm dự đoán |
| `source` | Bảng hoặc luồng dữ liệu nguồn | Event log phiên học |
| `formula` | Công thức và bộ lọc | Đếm `event_type=session` |
| `event_time` | Thời điểm sự kiện xảy ra | `started_at` |
| `available_at` | Thời điểm hệ thống có thể dùng bản ghi | `ingested_at` |
| `window` | Cửa sổ quan sát và quy tắc biên | \([t_0-7d,t_0)\) |
| `timezone` | Múi giờ dùng để tính lịch | UTC |
| `unit` | Đơn vị | Số phiên |
| `dtype` | Kiểu dữ liệu | Integer |
| `missing_policy` | Ý nghĩa và cách xử lý missing | 0 nếu nguồn xác nhận không có phiên; null nếu nguồn chưa sẵn sàng |
| `freshness_sla` | Độ mới tối đa mong muốn | Cập nhật trong 5 phút |
| `version` | Phiên bản định nghĩa | `2.1.0` |

Không phải feature nào cũng cần cửa sổ thời gian. Một thuộc tính hồ sơ có thể cần thời gian hiệu lực và thời điểm cập nhật thay cho rolling window. Hợp đồng cần mô tả các yếu tố thực sự ảnh hưởng ngữ nghĩa của feature.

### 2.2. Ví dụ hợp đồng feature

Ví dụ YAML minh họa một feature; đây là nội dung tài liệu, không phải cấu hình cho một hệ thống cụ thể:

```yaml
name: sessions_7d
version: 2.1.0
entity_key: student_id
description: Number of qualifying study sessions in the 7 days before prediction_time
source:
  table: study_events
  event_type: session_completed
  event_time: event_time
  available_at: ingested_at
window:
  duration: 7 days
  interval: "[prediction_time - 7d, prediction_time)"
  timezone: UTC
filters:
  is_test_event: false
  is_deleted: false
output:
  dtype: int64
  unit: sessions
missing_policy:
  no_qualifying_events: 0
  source_unavailable: null
freshness_sla: 5 minutes
```

Điểm quan trọng là hợp đồng phân biệt **không có sự kiện** với **không lấy được dữ liệu**. Hai trường hợp này có thể tạo giá trị khác nhau và cần được giám sát riêng. Nếu cả hai cùng bị ép thành 0, mô hình không biết người học không hoạt động hay hệ thống đang lỗi.

### 2.3. Đặt tên và version hóa có kỷ luật

Không nên đổi ý nghĩa của feature nhưng giữ nguyên tên và version. Ví dụ:

- `sessions_7d_v1`: đếm phiên bắt đầu trong cửa sổ 7 ngày.
- `sessions_7d_v2`: chỉ đếm phiên hoàn thành, loại sự kiện test và hủy.

Nếu thay đổi này có ảnh hưởng đến phân phối hoặc ý nghĩa dự đoán, nên phát hành định nghĩa mới hoặc tăng version theo quy ước của dự án. Cần biết model nào phụ thuộc vào version nào.

Có thể dùng tên ổn định và metadata version riêng, hoặc đưa version vào tên feature. Điều quan trọng là model artifact, offline dataset, online feature view và mã tạo feature phải tham chiếu được cùng một định nghĩa.

## 3. Offline feature và online feature

Nhiều hệ thống tách dữ liệu thành hai môi trường phục vụ hai nhu cầu khác nhau:

```mermaid
flowchart LR
    A[Event log và dữ liệu nghiệp vụ] --> B[Chuẩn hóa và xác thực]
    B --> C[Feature definitions]
    C --> D[Offline feature store]
    C --> E[Online feature store]
    D --> F[Point-in-time training set]
    F --> G[Huấn luyện và đánh giá]
    G --> H[Model artifact]
    E --> I[Prediction service]
    H --> I
    I --> J[Dự đoán]
```

- **Offline feature store:** lưu lịch sử feature, thường tối ưu cho truy vấn phân tích, huấn luyện theo lô và tái tạo dữ liệu tại thời điểm quá khứ.
- **Online feature store:** lưu giá trị feature gần nhất theo entity, tối ưu cho truy vấn có độ trễ thấp trong lúc phục vụ.
- **Feature definition:** hợp đồng chung về ý nghĩa, công thức, khóa và thời điểm.
- **Point-in-time training set:** tập huấn luyện chỉ lấy những giá trị có thể biết tại thời điểm của từng snapshot.

Không phải hệ thống nào cũng cần một sản phẩm feature store riêng. Một kho dữ liệu và một dịch vụ online có thể thực hiện vai trò tương tự. Điều cần có là cùng định nghĩa và cách kiểm tra giữa hai đường đi.

### 3.1. Offline không đồng nghĩa với “dùng dữ liệu mới nhất hiện có”

Khi tạo training set lịch sử, ta cần tái tạo những gì hệ thống có thể biết tại thời điểm dự đoán. Không được lấy bản ghi đến muộn hoặc phiên bản được sửa sau này chỉ vì hiện tại kho dữ liệu đã có chúng.

Với snapshot tại \(t_0\), một sự kiện chỉ được dùng nếu thỏa:

\[
\begin{aligned}
&t_e\in[t_0-7d,t_0),\\
&available\_at_e\le t_0,\\
&entity_e=entity_{\mathrm{snapshot}}.
\end{aligned}
\]

Trong đó \(t_e\) là thời điểm sự kiện xảy ra và \(available\_at_e\) là thời điểm dữ liệu thực sự sẵn có. Nếu chỉ có `event_time` mà không có thông tin thời điểm dữ liệu được ghi nhận, việc tái tạo feature lịch sử có thể bị giới hạn; cần nêu rõ giả định về độ trễ và cập nhật hồi tố.

### 3.2. Online không đồng nghĩa với “dùng mọi sự kiện đã xảy ra”

Khi request đến tại thời điểm \(t_0\), dịch vụ chỉ có thể dùng dữ liệu đã được ingest và cập nhật vào online store. Sự kiện vừa xảy ra nhưng chưa được xử lý có thể chưa xuất hiện trong feature. Đó là một giới hạn freshness cần được đo, không thể giả định dữ liệu luôn tức thời.

Hệ thống nên xác định chính sách cho từng feature:

- Chấp nhận độ trễ tối đa bao lâu?
- Nếu online store stale, có dùng giá trị cũ, fallback hay từ chối dự đoán?
- Nếu không có dữ liệu, đó là 0, missing hay trạng thái lỗi?
- Có được tính trực tiếp từ request hoặc event stream khi cache thiếu không?
- Fallback có dùng đúng định nghĩa và cùng đơn vị không?

## 4. Bảo đảm cùng công thức cho batch và online

Một nguyên tắc hữu ích là **định nghĩa phép biến đổi một lần, thực thi ở nhiều môi trường**. Cách triển khai có thể khác nhau vì batch xử lý hàng triệu dòng còn online cần trả lời trong vài mili giây, nhưng hai đường đi phải tương đương về ngữ nghĩa.

### 4.1. Tách logic nghiệp vụ khỏi lớp truy cập dữ liệu

Ví dụ, phép tính feature thuần có thể nhận danh sách sự kiện đã được lọc hợp lệ và trả về số phiên:

```python
from datetime import timedelta

def count_sessions_7d(events, prediction_time):
    """Count eligible sessions in [t0 - 7 days, t0)."""
    if prediction_time.tzinfo is None:
        raise ValueError("prediction_time must be timezone-aware")

    start = prediction_time - timedelta(days=7)
    count = 0

    for event in events:
        event_time = event["event_time"]
        available_at = event["available_at"]

        if event_time.tzinfo is None or available_at.tzinfo is None:
            raise ValueError("event timestamps must be timezone-aware")

        if (
            start <= event_time < prediction_time
            and available_at <= prediction_time
            and event["event_type"] == "session_completed"
            and not event.get("is_test_event", False)
            and not event.get("is_deleted", False)
        ):
            count += 1

    return count
```

Đây là hàm minh họa cho một entity sau khi dữ liệu được lấy đúng phạm vi và đã được loại trùng theo event ID ổn định. Batch job và online service có thể gọi cùng logic hoặc triển khai tương đương bằng SQL/stream processing. Không nên để mỗi bên tự viết lại bộ lọc mà không có bộ kiểm thử chung.

Trong hệ thống thực tế, cần chuẩn hóa timestamp về cùng timezone trước khi so sánh. Nếu sự kiện có nhiều phiên bản, hàm lấy dữ liệu đầu vào còn phải áp dụng quy tắc chọn phiên bản mà hệ thống đã biết tại \(t_0\).

### 4.2. Batch aggregation và online state

Batch thường tính feature bằng cách nhóm sự kiện theo entity và cửa sổ thời gian:

```sql
SELECT
    s.student_id,
    s.prediction_time,
    COUNT(DISTINCT e.event_id) AS sessions_7d
FROM prediction_snapshots AS s
LEFT JOIN study_events AS e
    ON e.student_id = s.student_id
   AND e.event_type = 'session_completed'
   AND e.event_time >= s.prediction_time - INTERVAL '7' DAY
   AND e.event_time < s.prediction_time
   AND e.ingested_at <= s.prediction_time
   AND e.is_test_event = FALSE
   AND e.is_deleted = FALSE
GROUP BY s.student_id, s.prediction_time;
```

Cú pháp interval và boolean thay đổi theo hệ quản trị dữ liệu. Nếu join với bảng nhiều-nhiều, phép đếm có thể bị nhân bản; dùng khóa sự kiện ổn định và kiểm tra cardinality của join.

Online service có thể duy trì bộ đếm theo entity bằng stream processor. Mỗi event hợp lệ cập nhật trạng thái cửa sổ; khi event rời cửa sổ thì bộ đếm được giảm tương ứng. Dù dùng incremental state hay truy vấn trực tiếp, phải thống nhất:

- Cửa sổ là 7 ngày lịch hay 168 giờ.
- Ranh giới trái/phải có bao gồm hay không.
- Dùng event time hay processing time.
- Cách xử lý event đến muộn và event trùng.
- Cách cập nhật khi sự kiện bị hủy hoặc sửa.

### 4.3. Sự kiện đến muộn, trùng lặp và đảo thứ tự

Event stream không phải lúc nào cũng đến theo đúng thứ tự xảy ra. Một phiên học có thể xảy ra lúc 10:00 nhưng chỉ đồng bộ lúc 10:15. Nếu online state dùng processing time, nó có thể xếp phiên vào cửa sổ khác với batch dùng event time.

Cần chọn chính sách rõ ràng:

- **Event-time processing:** tính theo thời điểm sự kiện xảy ra; cần watermark hoặc giới hạn chấp nhận độ trễ.
- **Processing-time processing:** tính theo thời điểm hệ thống nhận sự kiện; đơn giản hơn nhưng có thể lệch ngữ nghĩa với lịch sử nghiệp vụ.
- **Late-event correction:** cho phép cập nhật lại feature trong một khoảng thời gian; cần xác định snapshot/model nào bị ảnh hưởng.
- **Deduplication:** dùng event ID hoặc idempotency key để retry không làm tăng bộ đếm nhiều lần.
- **Retraction/correction:** nếu sự kiện bị xóa hoặc sửa, cần có cơ chế điều chỉnh trạng thái online và bản lịch sử offline.

Nếu không thể sửa lại feature online sau khi nhận event muộn, phải ghi nhận đây là khác biệt có chủ ý và đo tác động. Không nên âm thầm để batch và online mang hai định nghĩa khác nhau.

## 5. Bảo đảm preprocessing nhất quán

Feature engineering từ nguồn dữ liệu và preprocessing trước model là hai lớp khác nhau. Sau khi tạo raw features, mô hình có thể cần imputation, scaling, encoding, clipping hoặc chọn đặc trưng.

Các tham số được **học từ dữ liệu** phải được fit trên train và lưu cùng model artifact. Khi serving, dùng đúng trạng thái đã fit đó.

### 5.1. Dùng một pipeline đã fit cho train và inference

Ví dụ với scikit-learn:

```python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_columns = ["sessions_7d", "recency_days", "submission_ratio"]
categorical_columns = ["plan_at_prediction"]

numeric_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(transformers=[
    ("numeric", numeric_pipeline, numeric_columns),
    ("categorical", categorical_pipeline, categorical_columns),
])

model = Pipeline(steps=[
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(max_iter=2000)),
])

# X_train chỉ chứa feature được tạo theo hợp đồng và point-in-time.
model.fit(X_train, y_train)

# Lưu toàn bộ pipeline; serving nạp cùng artifact này.
import joblib
joblib.dump(model, "student_completion_pipeline.joblib")
```

Khi phục vụ, nạp artifact và truyền DataFrame có đúng tên cột, kiểu dữ liệu và ngữ nghĩa:

```python
import joblib
import pandas as pd

serving_model = joblib.load("student_completion_pipeline.joblib")

request_features = pd.DataFrame([{
    "sessions_7d": 4,
    "recency_days": 1.5,
    "submission_ratio": 0.75,
    "plan_at_prediction": "pro",
}])

probability = serving_model.predict_proba(request_features)[0, 1]
print(probability)
```

Không tạo một scaler mới hoặc fit lại encoder trong serving. Pipeline đã lưu giữ median, mean, scale, mapping category và hệ số model được học từ train. Với môi trường triển khai, nên lưu thêm phiên bản thư viện, schema đầu vào và mã nguồn feature definition tương thích với artifact.

### 5.2. Không phải mọi biến đổi đều có thể “fit” một lần

Có hai loại biến đổi cần phân biệt:

- **Biến đổi cố định theo hợp đồng:** ví dụ chuyển phút sang giây, sin/cos cho giờ trong ngày, quy tắc chuẩn hóa chuỗi đã định nghĩa. Cùng công thức có thể áp dụng ở cả hai môi trường.
- **Biến đổi học từ dữ liệu:** median imputation, mean/standard deviation, category vocabulary, feature selection, PCA, target encoding. Các tham số phải được học trên train/fold train và đóng gói cùng model.

Không được fit lại các tham số này bằng toàn bộ dữ liệu online hoặc trên từng request. Làm vậy vừa tạo skew vừa có thể khiến một cùng input cho kết quả khác nhau theo thời điểm gọi.

### 5.3. Missing, unknown và giá trị ngoài miền

Quy tắc missing phải giống nhau từ nguồn đến model:

| Tình huống | Ví dụ | Cách biểu diễn cần thống nhất |
| --- | --- | --- |
| Không có sự kiện | Học viên chưa có phiên nào trong cửa sổ | 0 nếu nguồn đã được xác nhận đầy đủ |
| Nguồn chưa cập nhật | Event stream đang trễ | Missing hoặc trạng thái freshness riêng |
| Không áp dụng | Chưa từng được giao bài | Missing + cờ trạng thái hoặc category riêng |
| Category mới | Gói học mới chưa có trong train | Unknown category theo hợp đồng |
| Giá trị ngoài miền | Số phiên âm do lỗi nguồn | Reject, quarantine hoặc xử lý theo rule có log |

`OneHotEncoder(handle_unknown="ignore")` có thể tránh lỗi khi gặp category chưa thấy trong train, nhưng nó không tự quyết định category mới có hợp lệ hay không. Hệ thống vẫn nên đếm và cảnh báo category unknown. Tương tự, `SimpleImputer` không thể thay thế kiểm tra nguồn dữ liệu: missing do upstream outage cần được phát hiện riêng.

## 6. Tái tạo feature lịch sử đúng thời điểm

Để đánh giá mô hình trên dữ liệu lịch sử, cần tạo một feature row cho mỗi cặp entity–prediction time. Nếu chỉ join với trạng thái mới nhất của entity, snapshot quá khứ sẽ nhận dữ liệu tương lai.

Ví dụ một học viên đổi gói từ basic sang pro vào ngày 10/05. Snapshot ngày 01/05 phải mang gói basic. Tương tự, số phiên trong 7 ngày phải được tính từ các sự kiện đã xảy ra và đã sẵn có tại thời điểm snapshot.

### 6.1. As-of join cho thuộc tính có hiệu lực theo thời gian

Giả sử bảng lịch sử gói học có:

| student_id | plan | valid_from | valid_to | available_at |
| --- | --- | --- | --- | --- |
| S01 | basic | 01/01 | 10/05 | 01/01 |
| S01 | pro | 10/05 | null | 10/05 |

Khi tạo snapshot tại \(t_0\), chọn bản ghi thỏa thời gian hiệu lực và đã được biết:

\[
valid\_from\le t_0
\quad\land\quad
(valid\_to\text{ IS NULL }\lor t_0<valid\_to),
\qquad available\_at\le t_0.
\]

Nếu hệ thống lưu khoảng hiệu lực nửa mở, `valid_to` null biểu thị chưa kết thúc; điều kiện trên xử lý trường hợp này bằng cách cho phép null hoặc ngày kết thúc nằm sau snapshot. Nếu thay đổi gói được ghi hồi tố sau ngày hiệu lực, điều kiện `available_at` giúp không đưa bản ghi chưa được biết tại snapshot vào quá khứ.

### 6.2. Tạo snapshot offline và so sánh online

Với một số entity và mốc thời gian, có thể tạo bộ dữ liệu kiểm chứng:

| Entity | Prediction time | Offline feature | Online snapshot | Chênh lệch |
| --- | --- | ---: | ---: | ---: |
| S01 | 01/05 00:00 | 4 | 4 | 0 |
| S02 | 01/05 00:00 | 0 | 0 | 0 |
| S03 | 01/05 00:00 | 6 | 5 | 1 |

Hàng S03 cần được điều tra. Có thể event đến muộn, một bên deduplicate còn bên kia chưa, hoặc có khác biệt về cửa sổ. Không nên tự động chấp nhận chênh lệch chỉ vì metric mô hình tổng thể chưa giảm.

Để so sánh công bằng, hai phía phải được truy vấn tại **cùng entity, cùng prediction time, cùng version feature**. Nếu online store chỉ lưu giá trị hiện tại, nó không thể tự trả lại trạng thái quá khứ; cần lưu snapshot/audit log hoặc tạo replay từ event log có lịch sử khả dụng.

## 7. Kiểm thử tính nhất quán

Kiểm thử cần bao phủ từ công thức feature, pipeline biến đổi đến request phục vụ. Một bộ test tốt không chỉ kiểm tra code chạy thành công mà còn kiểm tra ý nghĩa và giá trị ở các trường hợp biên.

### 7.1. Unit test cho công thức feature

Ví dụ kiểm tra cửa sổ và thời điểm khả dụng:

```python
from datetime import datetime, timedelta, timezone

def test_count_sessions_7d():
    t0 = datetime(2026, 5, 1, tzinfo=timezone.utc)

    events = [
        {
            "event_time": t0 - timedelta(days=1),
            "available_at": t0 - timedelta(hours=23),
            "event_type": "session_completed",
        },
        {
            # Xảy ra trước t0 nhưng đến sau t0: không được tính.
            "event_time": t0 - timedelta(hours=2),
            "available_at": t0 + timedelta(hours=1),
            "event_type": "session_completed",
        },
        {
            # Đúng biên phải: không được tính.
            "event_time": t0,
            "available_at": t0,
            "event_type": "session_completed",
        },
        {
            # Đúng biên trái: được tính theo [t0 - 7d, t0).
            "event_time": t0 - timedelta(days=7),
            "available_at": t0 - timedelta(days=7),
            "event_type": "session_completed",
        },
        {
            # Sự kiện test: không được tính.
            "event_time": t0 - timedelta(days=2),
            "available_at": t0 - timedelta(days=2),
            "event_type": "session_completed",
            "is_test_event": True,
        },
    ]

    assert count_sessions_7d(events, t0) == 2
```

Test trên kiểm tra rõ quy ước biên: thời điểm bắt đầu được tính, thời điểm kết thúc không được tính. Cũng kiểm tra sự kiện đến muộn và sự kiện test. Có thể bổ sung test cho event trùng, bản ghi bị xóa, timestamp không timezone, entity khác và nguồn dữ liệu unavailable.

### 7.2. Parity test giữa offline và online

Một cách tiếp cận là chọn các snapshot mẫu, chạy feature builder offline và online với cùng dữ liệu đầu vào đã đóng băng, rồi so sánh:

```python
import numpy as np
import pandas as pd

def assert_feature_parity(
    offline_row,
    online_row,
    numeric_features,
    categorical_features,
    atol=1e-8,
):
    for name in numeric_features:
        offline_value = offline_row[name]
        online_value = online_row[name]

        if pd.isna(offline_value) and pd.isna(online_value):
            continue

        if pd.isna(offline_value) or pd.isna(online_value):
            raise AssertionError(f"Missing mismatch: {name}")

        if not np.isclose(
            offline_value,
            online_value,
            atol=atol,
            rtol=0,
        ):
            raise AssertionError(
                f"Feature mismatch for {name}: "
                f"offline={offline_value}, online={online_value}"
            )

    for name in categorical_features:
        if offline_row[name] != online_row[name]:
            raise AssertionError(
                f"Category mismatch for {name}: "
                f"offline={offline_row[name]}, online={online_row[name]}"
            )
```

Đối với số thực, dùng tolerance có căn cứ theo đơn vị và độ chính xác của phép tính. Với số đếm hoặc category, thường cần khớp chính xác. Không dùng tolerance quá rộng để che sai lệch nghiệp vụ.

Parity test nên chạy trên:

- Snapshot thông thường và snapshot tại ranh giới cửa sổ.
- Entity chưa có lịch sử hoặc có rất nhiều sự kiện.
- Sự kiện đến muộn, trùng, bị hủy và sửa.
- Category mới, missing và giá trị ngoài miền.
- Các múi giờ và thời điểm chuyển ngày nếu sản phẩm hỗ trợ nhiều timezone.
- Phiên bản schema/feature mới trước khi phát hành.

### 7.3. Kiểm tra schema và thứ tự feature

Trước khi gọi model, xác thực:

- Tất cả feature bắt buộc đều có mặt.
- Không có feature trùng tên hoặc thiếu cột.
- Kiểu dữ liệu tương thích.
- Đơn vị và miền giá trị hợp lệ.
- Tên và version feature khớp model artifact.
- Entity key và prediction time không bị null hoặc lệch timezone.
- Thứ tự vector đúng với schema model nếu đầu vào được truyền dạng array.

Ưu tiên DataFrame có tên cột và schema rõ ràng thay vì vector số không có metadata. Nếu buộc phải truyền array, lưu danh sách tên cột và thứ tự vào model artifact, đồng thời kiểm tra trước khi inference.

## 8. Versioning, backfill và phát hành mô hình

Feature definition và model artifact có vòng đời riêng nhưng phải được liên kết. Một model được huấn luyện với `sessions_7d@2.1.0` không nên âm thầm nhận `sessions_7d@3.0.0` nếu công thức mới thay đổi ngữ nghĩa.

### 8.1. Metadata nên gắn với model artifact

Một gói model có thể lưu:

| Metadata | Mục đích |
| --- | --- |
| Model version | Xác định bản model |
| Feature schema version | Xác định tập tên, kiểu và thứ tự feature |
| Feature definition versions | Xác định công thức từng feature |
| Preprocessing artifact | Median, scaler, encoder, selector đã fit |
| Training data snapshot | Truy vết dữ liệu đã dùng |
| Prediction/label windows | Tái tạo cách tạo mẫu |
| Code revision | Tìm mã nguồn tạo dữ liệu và huấn luyện |
| Library versions | Tái tạo hành vi estimator/serializer |
| Evaluation report | Metric, split và giới hạn đã kiểm tra |

### 8.2. Thay đổi tương thích và không tương thích

Ví dụ:

- Thêm một feature optional có fallback đã định nghĩa: có thể tương thích nếu model cũ không cần cột đó và schema cho phép.
- Đổi `sessions_7d` từ “session started” thành “session completed”: thay đổi ngữ nghĩa, cần version mới.
- Đổi đơn vị phút sang giây: thay đổi hợp đồng, phải cập nhật consumer hoặc version.
- Đổi timezone: có thể thay đổi ranh giới ngày/tuần, cần kiểm thử và đánh giá lại.
- Đổi quy tắc missing từ null sang 0: có thể làm model hiểu sai trạng thái, cần version và kiểm tra.

Không nên cập nhật đồng thời feature definition, online store và model theo cách không thể rollback. Có thể triển khai version mới song song, backfill offline, materialize online, kiểm thử parity rồi chuyển traffic theo từng giai đoạn.

### 8.3. Backfill dữ liệu lịch sử

Backfill là tính lại feature lịch sử sau khi sửa code hoặc nhận dữ liệu đến muộn. Cần quyết định:

- Backfill chỉ sửa offline training data hay cũng cập nhật online state?
- Snapshot lịch sử có giữ giá trị “đã biết lúc đó” hay thay bằng dữ liệu được sửa hồi tố?
- Model đã huấn luyện trên version cũ có tiếp tục được phục vụ không?
- Có cần huấn luyện lại và đánh giá lại không?
- Làm sao phân biệt giá trị gốc, giá trị đã sửa và thời điểm sửa?

Nếu mục tiêu là tái tạo dự đoán tại thời điểm quá khứ, backfill không được đưa thông tin chưa sẵn có tại thời điểm ấy vào feature. Nếu mục tiêu là tạo bộ dữ liệu phân tích “sự thật đã được hiệu chỉnh”, cần gắn nhãn rõ đây không phải snapshot point-in-time để đánh giá serving như lịch sử thực tế.

## 9. Giám sát feature sau khi triển khai

Kiểm thử trước phát hành không thể bao phủ mọi thay đổi dữ liệu trong production. Cần theo dõi feature theo entity, thời gian, phiên bản và nguồn.

### 9.1. Chỉ số vận hành

| Chỉ số | Ý nghĩa | Ví dụ cảnh báo |
| --- | --- | --- |
| **Freshness** | Độ mới của feature tại lúc request | Feature quá SLA 5 phút |
| **Availability** | Tỷ lệ request có đủ feature | Thiếu feature tăng đột biến |
| **Null rate** | Tỷ lệ missing theo feature | Tăng từ 2% lên 25% |
| **Default/fallback rate** | Tỷ lệ phải dùng giá trị thay thế | Fallback tăng bất thường |
| **Schema violations** | Kiểu, miền hoặc category sai | Số giá trị ngoài miền tăng |
| **Parity error** | Chênh lệch offline-online trên snapshot đối chiếu | Feature đếm không khớp |
| **Distribution drift** | Phân phối feature thay đổi | PSI hoặc thống kê phân phối vượt ngưỡng đã chọn |
| **Latency** | Thời gian lấy và biến đổi feature | P95 vượt SLA |
| **Feature/model version mismatch** | Model nhận sai version feature | Request bị từ chối hoặc cảnh báo |

Ngưỡng cảnh báo cần dựa trên baseline, SLA và mức rủi ro. Một ngưỡng duy nhất không phù hợp với mọi feature; tỷ lệ null của một biến tùy chọn có thể khác hẳn feature bắt buộc.

### 9.2. Theo dõi drift theo nhóm

Tổng quan toàn hệ thống có thể che giấu vấn đề ở một nhóm. Nên phân tích freshness, missing và phân phối theo:

- Nhóm gói học hoặc loại khóa.
- Nền tảng/thiết bị.
- Khu vực và timezone.
- Nhóm học viên mới so với học viên cũ.
- Phiên bản ứng dụng hoặc nguồn ingest.
- Thời gian trong ngày/tuần.

Nếu online feature chỉ sai với một phiên bản ứng dụng, tổng thể có thể vẫn trông bình thường. Nhóm theo nguồn giúp tìm nguyên nhân nhanh hơn.

### 9.3. Theo dõi chất lượng dự đoán sau khi nhãn trưởng thành

Feature parity và feature drift không cho biết trực tiếp mô hình còn dự đoán tốt không. Khi nhãn thật đã có và đủ thời gian trưởng thành, cần theo dõi log loss, PR-AUC/ROC-AUC, calibration, precision/recall hoặc metric phù hợp với quyết định.

Phân biệt:

- Feature sai do serving pipeline: xử lý ở đường tạo feature.
- Feature thay đổi do hành vi thực: xem xét data drift và khả năng cần huấn luyện lại.
- Quan hệ feature–label đổi: điều tra concept drift và thay đổi nghiệp vụ.
- Nhãn đến trễ hoặc sai: kiểm tra quy trình tạo nhãn trước khi kết luận model giảm chất lượng.

Không tự động retrain chỉ vì một metric drift vượt ngưỡng. Cần kiểm tra chất lượng dữ liệu, parity, nhãn và thay đổi sản phẩm để xác định nguyên nhân.

## 10. Quy trình triển khai nhất quán từ train đến serving

Một quy trình tham khảo:

1. **Định nghĩa feature contract:** khóa entity, công thức, nguồn, đơn vị, cửa sổ, timezone, availability và missing policy.
2. **Tạo lịch sử point-in-time:** dựng feature cho từng snapshot bằng dữ liệu có thể biết tại thời điểm đó.
3. **Kiểm tra offline:** xác thực schema, miền giá trị, missing, duplicate và các trường hợp biên.
4. **Huấn luyện pipeline:** fit imputer, scaler, encoder, selector và model chỉ trên train/fold train.
5. **Đóng gói artifact:** lưu model, preprocessing, feature schema/version, thư viện và metadata dữ liệu.
6. **Materialize online:** tạo online feature bằng cùng định nghĩa, cùng quy tắc thời gian và cùng entity key.
7. **Parity test:** so sánh giá trị offline-online trên các snapshot đại diện và trường hợp biên.
8. **Shadow/canary:** chạy đường serving mới song song hoặc trên một phần traffic, đo latency, missing, fallback và chênh lệch dự đoán.
9. **Phát hành có rollback:** chuyển traffic khi kiểm tra đạt yêu cầu và giữ khả năng quay về version tương thích.
10. **Giám sát liên tục:** theo dõi freshness, schema, parity, drift và chất lượng khi nhãn trưởng thành.

Shadow deployment cho phép tạo dự đoán từ phiên bản mới mà chưa dùng nó để ra quyết định chính. Canary chỉ chuyển một phần traffic. Cả hai giúp phát hiện vấn đề thực tế, nhưng không thay thế kiểm thử dữ liệu và đánh giá offline.

## 11. Ví dụ tình huống: vì sao cùng tên feature vẫn khác giá trị?

Một học viên có các sự kiện sau, snapshot được tạo tại 01/05 00:00 UTC:

| Sự kiện | Event time | Available at | Loại |
| --- | --- | --- | --- |
| E1 | 25/04 09:00 | 25/04 09:01 | Session completed |
| E2 | 30/04 22:00 | 02/05 01:00 | Session completed |
| E3 | 01/05 00:00 | 01/05 00:00 | Session completed |
| E4 | 29/04 11:00 | 29/04 11:02 | Session started |

Feature contract quy định đếm `session_completed` trong \([t_0-7d,t_0)\), với `available_at <= t0`. Khi đó chỉ E1 được tính; E2 đến muộn, E3 ở đúng biên phải và E4 sai loại sự kiện.

Giả sử pipeline train tạo feature bằng điều kiện đúng, nhận giá trị 1. Serving lại:

- Đếm tất cả loại session.
- Dùng `event_time <= t0`.
- Đọc bản ghi mới nhất đã đồng bộ ở thời điểm request 02/05.

Kết quả có thể là 3. Cùng tên `sessions_7d` nhưng giá trị 1 và 3 không cùng định nghĩa. Cách xử lý là sửa online query/logic theo hợp đồng, tạo test cho E2/E3/E4, kiểm tra các snapshot bị ảnh hưởng và đánh giá lại model nếu dữ liệu huấn luyện trước đó dùng định nghĩa khác.

## 12. Bài tập thực hành

### Bài 1 — Phân biệt skew và drift

Một mô hình dự báo hoàn thành bài tập có các tình huống:

- A: Train dùng tỷ lệ nộp bài trong 14 ngày, serving dùng 7 ngày.
- B: Train và serving dùng cùng công thức 14 ngày, nhưng kỳ nghỉ làm số phiên giảm ở mọi nhóm.
- C: Feature giữ nguyên phân phối nhưng quan hệ giữa số phiên và xác suất hoàn thành thay đổi sau khi đổi cách thiết kế khóa học.

**Yêu cầu:** Phân loại mỗi tình huống thành training-serving skew, data drift hoặc concept drift. Một tình huống có thể đồng thời mang nhiều vấn đề không?

### Bài 2 — Viết feature contract

Thiết kế feature `active_days_28d`: số ngày có ít nhất một phiên học hoàn thành trong 28 ngày trước snapshot.

**Yêu cầu:** Ghi entity key, nguồn, event type, event time, available_at, timezone, cửa sổ, cách loại duplicate, kiểu dữ liệu và missing policy.

### Bài 3 — Chọn sự kiện hợp lệ

Snapshot có `prediction_time = 2026-05-01 00:00 UTC`, cửa sổ 7 ngày là \([t_0-7d,t_0)\). Xác định sự kiện được tính:

| Event | Event time | Available at | Loại | Ghi chú |
| --- | --- | --- | --- | --- |
| E1 | 25/04 09:00 | 25/04 09:01 | completed | Bình thường |
| E2 | 30/04 22:00 | 02/05 01:00 | completed | Đến muộn |
| E3 | 01/05 00:00 | 01/05 00:00 | completed | Đúng biên phải |
| E4 | 29/04 11:00 | 29/04 11:02 | started | Sai loại sự kiện |
| E5 | 24/04 00:00 | 24/04 00:01 | completed | Đúng biên trái |
| E6 | 27/04 10:00 | 27/04 10:01 | completed | Event ID trùng với bản retry |

**Yêu cầu:** E nào được tính? Cần khóa deduplication nào để không đếm E6 hai lần?

### Bài 4 — Phát hiện preprocessing skew

Train dùng `SimpleImputer(strategy="median")` và `StandardScaler` đã fit. Serving tự tính median và mean/std từ từng batch request trước khi gọi model.

**Yêu cầu:** Vì sao cách làm này không nhất quán? Cần lưu artifact nào và serving phải thực hiện ra sao?

### Bài 5 — Thiết kế parity test

Một feature online và offline chênh lệch 1 đơn vị ở 4% snapshot. Đề xuất kế hoạch điều tra theo thứ tự, gồm kiểm tra timestamp, duplicate, late event, timezone, version và missing. Nêu cách quyết định chênh lệch nào được chấp nhận.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:**

- A là training-serving skew do công thức/cửa sổ khác nhau.
- B là data drift vì đầu vào thay đổi theo một sự kiện thực tế dù định nghĩa feature nhất quán.
- C là concept drift vì quan hệ giữa feature và target thay đổi.
- Có thể đồng thời có skew và drift, ví dụ quy trình serving khác trong lúc hành vi người học cũng thay đổi.

**Bài 2:** Ví dụ hợp đồng: entity `student_id`; nguồn event log; lọc `event_type=session_completed`; dùng `event_time` để xác định cửa sổ và `available_at` để xác định dữ liệu đã biết; timezone UTC; cửa sổ \([t_0-28d,t_0)\); đếm số ngày UTC khác nhau có ít nhất một event hợp lệ; deduplicate theo `event_id`; kiểu integer không âm; 0 nếu nguồn đã xác nhận đầy đủ và không có event, null/freshness error nếu nguồn chưa sẵn sàng.

**Bài 3:** E1 được tính. E2 không tính vì đến sau snapshot. E3 không tính vì đúng biên phải. E4 không tính vì không phải loại completed. E5 được tính vì đúng biên trái. E6 chỉ tính một lần nếu hai bản ghi retry có cùng event ID; deduplicate theo khóa sự kiện ổn định, không dựa vào toàn bộ nội dung hàng nếu nội dung có thể thay đổi.

**Bài 4:** Mỗi batch tự học median/mean/std sẽ tạo phép biến đổi khác nhau tùy các request đi cùng batch; cùng một học viên có thể nhận dự đoán khác chỉ vì ghép batch khác. Cần lưu pipeline đã fit (imputer, scaler, encoder và model) trong artifact có version; serving nạp artifact đó và chỉ gọi `transform`/`predict`, không fit lại.

**Bài 5:** Trước tiên khóa cùng entity, prediction time và feature version. So sánh event time, available_at và timezone; kiểm tra khoảng nửa mở, late event/watermark; kiểm tra duplicate/retry và retraction; kiểm tra filter/category/schema; xem missing/default/fallback; sau cùng đối chiếu code version. Chênh lệch chỉ chấp nhận khi có quy tắc nghiệp vụ và tolerance được ghi trong contract, chẳng hạn sai số số thực do precision; count và category thường phải khớp chính xác. Phân tích tỷ lệ chênh lệch theo nguồn, nhóm và thời gian trước khi phát hành.

</details>

## 13. Bảng kiểm trước khi phát hành model

- [ ] Mỗi feature có hợp đồng rõ ràng về entity, công thức, nguồn, đơn vị, kiểu và version.
- [ ] Cửa sổ thời gian, timezone, event time và available_at được định nghĩa nhất quán.
- [ ] Offline training set được tạo point-in-time, không dùng trạng thái mới nhất để ghi ngược vào quá khứ.
- [ ] Online feature có freshness SLA và chính sách stale/missing/fallback.
- [ ] Batch và online dùng chung định nghĩa, bộ lọc, deduplication và quy tắc biên.
- [ ] Event đến muộn, sửa, xóa và retry có chính sách xử lý rõ.
- [ ] Imputer, scaler, encoder, selector và model được fit trên train và lưu cùng artifact.
- [ ] Serving không fit lại preprocessing và xác thực schema/version trước inference.
- [ ] Feature order, dtype, category, missing semantics và đơn vị được kiểm tra.
- [ ] Có unit test cho công thức và parity test giữa offline/online.
- [ ] Snapshot đối chiếu bao gồm trường hợp biên, missing, late event và category mới.
- [ ] Model artifact ghi feature versions, schema, data snapshot, code và library versions.
- [ ] Backfill có quy tắc giữ lịch sử point-in-time và có thể truy vết.
- [ ] Shadow/canary có đo freshness, parity, latency, fallback và lỗi.
- [ ] Production monitoring theo dõi skew, drift và chất lượng dự đoán khi nhãn trưởng thành.
- [ ] Có kế hoạch rollback về cặp model/feature version tương thích.

**Ghi nhớ:** Mô hình chỉ nhận được giá trị đúng khi feature ở train và serving mang cùng ý nghĩa. Hãy quản lý công thức, thời điểm, nguồn, đơn vị, missing và version bằng feature contract; tái tạo dữ liệu lịch sử theo point-in-time; đóng gói preprocessing cùng model; kiểm thử parity giữa offline và online; và theo dõi freshness, drift sau triển khai. Sự nhất quán là thuộc tính của toàn bộ đường dữ liệu từ event đến prediction, không chỉ của một cột trong bảng.

