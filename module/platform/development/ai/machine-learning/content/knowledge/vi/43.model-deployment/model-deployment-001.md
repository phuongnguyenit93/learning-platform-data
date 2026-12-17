# Lựa chọn batch inference, online inference và xử lý theo luồng

## Mục tiêu học tập

Sau khi huấn luyện và đánh giá một mô hình, bước tiếp theo là đưa mô hình vào quy trình tạo ra dự đoán có ích. Không phải bài toán nào cũng cần trả lời ngay khi người dùng gửi yêu cầu. Một số bài toán có thể xử lý hàng triệu bản ghi theo lịch; một số cần phản hồi trong vài chục mili giây; một số khác nhận sự kiện liên tục và phải cập nhật dự đoán hoặc trạng thái gần thời gian thực.

Sau bài học, bạn có thể:

1. Phân biệt batch inference, online inference và stream processing.
2. Phân tích yêu cầu latency, throughput, freshness, availability và chi phí.
3. Chọn kiến trúc phù hợp với nhịp phát sinh dữ liệu và cách tiêu thụ dự đoán.
4. Hiểu vai trò của micro-batching và kiến trúc kết hợp.
5. Thiết kế pipeline batch có thể chạy lại an toàn.
6. Thiết kế API online có kiểm soát schema, timeout và tải đồng thời.
7. Hiểu event time, processing time, window, watermark và late events trong xử lý luồng.
8. Kiểm soát state, thứ tự sự kiện, duplicate, retry, backpressure và recovery.
9. Giữ nhất quán preprocessing, feature và model version giữa train, batch và serving.
10. Theo dõi chất lượng, độ trễ, lỗi, drift và chi phí sau triển khai.

Bài thuộc chương **Triển khai mô hình** trong module **AI_MACHINE_LEARNING**. Module này chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, huấn luyện và đánh giá mô hình. Triển khai là phần nối tiếp của quy trình đó: dự đoán phải đến đúng nơi, đúng thời điểm, với độ tin cậy và chi phí phù hợp.

## 1. Ba cách đưa mô hình vào vận hành

Ba cách phổ biến khác nhau chủ yếu ở thời điểm dữ liệu được xử lý và cách người dùng nhận kết quả.

| Kiểu | Cách hoạt động | Đặc trưng chính | Ví dụ |
| --- | --- | --- | --- |
| Batch inference | Gom dữ liệu thành lô, chạy theo lịch hoặc khi có snapshot mới | Throughput cao, kết quả có độ trễ theo lịch | Chấm điểm khách hàng mỗi đêm |
| Online inference | Nhận request và trả dự đoán cho request đó | Latency thấp, phục vụ tương tác trực tiếp | Dự đoán rủi ro khi thanh toán |
| Stream processing / stream inference | Tiêu thụ sự kiện liên tục và xử lý khi sự kiện đến | Dữ liệu liên tục, có state/window, xử lý event time | Cập nhật rủi ro thiết bị theo chuỗi sự kiện |

Không có lựa chọn tốt nhất trong mọi tình huống. Kiểu triển khai cần khớp với thời hạn mà dự đoán còn có giá trị, số lượng dữ liệu, cách sử dụng kết quả và năng lực vận hành.

### 1.1. Phân biệt stream processing và stream inference

Stream processing là xử lý các sự kiện liên tục, có thể bao gồm lọc, chuẩn hóa, tổng hợp, nối dữ liệu, cập nhật trạng thái hoặc phát hiện bất thường.

Stream inference là một bước trong pipeline luồng: mỗi sự kiện hoặc mỗi cửa sổ sự kiện được đưa qua mô hình để tạo dự đoán.

Một hệ thống streaming có thể chỉ tính feature mà không chạy mô hình. Ngược lại, online inference có thể nhận một request đơn lẻ và gọi một mô hình đồng bộ mà không cần hệ thống stream.

## 2. Những yêu cầu quyết định kiến trúc

Trước khi chọn kiểu inference, hãy xác định các yêu cầu có thể đo được.

### 2.1. Latency

Latency là thời gian từ khi hệ thống nhận dữ liệu hoặc request đến khi kết quả sẵn sàng cho bước tiếp theo.

Với online inference, cần phân biệt:

- Model execution time: thời gian mô hình tính dự đoán.
- Service latency: thời gian xử lý toàn request, gồm xác thực, lấy feature, preprocessing, inference và serialize response.
- End-to-end latency: thời gian từ hành động ban đầu của người dùng hoặc nguồn sự kiện đến khi kết quả được hệ thống đích sử dụng.

Với hệ thống tương tác, p95 hoặc p99 thường quan trọng hơn chỉ nhìn trung bình. Một service có latency trung bình thấp nhưng một phần nhỏ request rất chậm vẫn có thể gây trải nghiệm kém hoặc timeout.

Với batch, thời gian hoàn thành cả lô (job duration) thường quan trọng hơn latency của từng bản ghi.

Với stream, cần theo dõi event-to-result latency hoặc processing lag: sự kiện phát sinh bao lâu thì kết quả được phát ra.

### 2.2. Throughput

Throughput là số mẫu, request hoặc sự kiện được xử lý trong một đơn vị thời gian:

\[
\operatorname{Throughput}=
\frac{\text{số đơn vị được xử lý}}{\text{thời gian}}.
\]

Batch thường tối ưu throughput bằng cách xử lý vector hóa hoặc theo mini-batch. Online thường phải cân bằng latency của từng request với số request đồng thời. Stream cần duy trì tốc độ xử lý ít nhất tương đương tốc độ sự kiện đầu vào trong thời gian dài.

### 2.3. Freshness

Freshness mô tả mức độ mới của dữ liệu hoặc feature dùng để tạo dự đoán.

Ví dụ:

- Điểm rủi ro khách hàng tính từ dữ liệu cuối ngày có thể đủ cho chiến dịch ngày hôm sau.
- Quyết định cho giao dịch thanh toán có thể cần feature cập nhật gần thời điểm giao dịch.
- Số lần đăng nhập trong 10 phút gần nhất cần được cập nhật theo luồng sự kiện.

Một hệ thống trả lời nhanh nhưng dùng feature cũ vẫn có thể đưa ra dự đoán kém phù hợp. Latency thấp và freshness cao là hai yêu cầu khác nhau.

### 2.4. Availability và khả năng chịu lỗi

Online inference thường nằm trên đường đi của một thao tác người dùng hoặc giao dịch. Nếu service ngừng hoạt động, thao tác đó có thể bị chặn. Vì vậy cần xem xét:

- Số bản sao service và khả năng tự phục hồi.
- Timeout và retry.
- Fallback khi model hoặc feature store không sẵn sàng.
- Circuit breaker và giới hạn tải.
- Kế hoạch rollback model version.

Batch có thể retry cả job hoặc từng partition. Stream cần checkpoint, replay, quản lý offset và phục hồi state.

### 2.5. Chi phí và mức sử dụng tài nguyên

Batch có thể gom công việc để tận dụng máy chủ, giảm thời gian tài nguyên nhàn rỗi và chạy trên hạ tầng dùng chung. Online cần capacity sẵn sàng hoặc autoscaling để đáp ứng request bất ngờ. Stream thường cần các worker chạy liên tục và hệ thống lưu state, checkpoint.

Không chỉ tính chi phí inference. Hãy tính cả:

- Feature computation và truy xuất dữ liệu.
- Truyền dữ liệu và lưu kết quả.
- Model loading, cache và autoscaling.
- Hệ thống queue, broker, state store hoặc feature store.
- Monitoring, logging và on-call.
- Chi phí phát triển, kiểm thử và vận hành.

## 3. Batch inference

Batch inference áp dụng mô hình lên một tập dữ liệu được gom thành lô. Lô có thể là snapshot theo giờ, ngày, tuần hoặc một tập bản ghi mới được tạo khi có trigger.

### 3.1. Luồng xử lý cơ bản

```text
Nguồn dữ liệu
    ↓
Tạo snapshot / xác định partition
    ↓
Đọc dữ liệu và kiểm tra schema
    ↓
Preprocessing + tạo feature
    ↓
Nạp model version đã chốt
    ↓
Dự đoán theo batch
    ↓
Kiểm tra kết quả và ghi output
    ↓
Ứng dụng downstream đọc kết quả
```

Ví dụ, mỗi đêm hệ thống lấy các tài khoản đang hoạt động, tạo feature từ dữ liệu đến cuối ngày, chạy mô hình churn và ghi score vào bảng phục vụ đội chăm sóc khách hàng.

### 3.2. Ưu điểm

- Hiệu quả với số lượng bản ghi lớn.
- Có thể vector hóa và tận dụng batch computation.
- Dễ tái lập khi snapshot, model version và pipeline được cố định.
- Có thể chạy theo lịch, retry và kiểm tra kết quả trước khi công bố.
- Thường dễ kiểm soát chi phí hơn service luôn phải sẵn sàng.

### 3.3. Hạn chế

- Kết quả không có ngay sau khi dữ liệu phát sinh.
- Dữ liệu có thể cũ giữa hai lần chạy.
- Một job lỗi có thể làm chậm cả lô nếu không chia partition.
- Cần quản lý snapshot, checkpoint và kết quả của lần chạy trước.

### 3.4. Chia partition và xử lý song song

Lô lớn nên được chia thành partition theo khóa hoặc phạm vi dữ liệu. Các partition có thể chạy song song, nhưng cần lưu:

- Run ID.
- Snapshot hoặc watermark dữ liệu đầu vào.
- Model version.
- Feature schema version.
- Partition ID và trạng thái.
- Số bản ghi đọc, dự đoán thành công, lỗi và bị loại.

Nếu một partition thất bại, có thể chạy lại partition đó thay vì chạy lại toàn bộ dữ liệu, miễn là output được ghi theo cách idempotent.

### 3.5. Idempotency khi chạy lại

Một job có thể được thực thi lại do timeout, máy chủ dừng hoặc người vận hành bấm retry. Nếu mỗi lần chạy lại đều tạo thêm bản ghi trùng, downstream có thể nhận kết quả sai.

Các cách kiểm soát:

- Dùng khóa ổn định như entity_id + scoring_date + model_version.
- Ghi vào vùng staging rồi publish khi toàn bộ partition hợp lệ.
- Upsert theo khóa hoặc thay thế partition của cùng run.
- Lưu run metadata và trạng thái hoàn thành.
- Không publish kết quả một phần nếu downstream giả định snapshot hoàn chỉnh.

### 3.6. Ví dụ batch inference bằng Python

Ví dụ dùng pipeline đã được huấn luyện và lưu artifact. Feature pipeline nằm trong artifact để preprocessing khi batch scoring nhất quán với lúc train. Chỉ nạp artifact từ registry hoặc nguồn đã được tin cậy và xác minh; các định dạng tuần tự hóa như joblib/pickle có thể thực thi mã khi load.

```python
from pathlib import Path
import pandas as pd
import joblib

MODEL_PATH = Path("artifacts/churn_model.joblib")
INPUT_PATH = Path("data/scoring_snapshot.parquet")
OUTPUT_PATH = Path("outputs/run_date=2026-12-15")

model = joblib.load(MODEL_PATH)
data = pd.read_parquet(INPUT_PATH)

required_columns = [
    "customer_id",
    "tenure_months",
    "monthly_usage",
    "support_tickets_90d",
]
missing = set(required_columns) - set(data.columns)
if missing:
    raise ValueError(f"Missing input columns: {sorted(missing)}")

if data["customer_id"].isna().any():
    raise ValueError("customer_id must not be null")

if data["customer_id"].duplicated().any():
    raise ValueError("Input snapshot contains duplicate customer_id")

feature_columns = [
    "tenure_months",
    "monthly_usage",
    "support_tickets_90d",
]
X_batch = data[feature_columns]

scores = model.predict_proba(X_batch)[:, 1]

result = pd.DataFrame({
    "customer_id": data["customer_id"].to_numpy(),
    "churn_score": scores,
    "model_version": "churn-v12",
    "scoring_run_id": "2026-12-15-nightly",
})

OUTPUT_PATH.mkdir(parents=True, exist_ok=True)
result.to_parquet(
    OUTPUT_PATH / "part-000.parquet",
    index=False,
)
```

Đoạn code minh họa cách đọc snapshot, kiểm tra khóa và tạo kết quả. Trong production cần bổ sung ghi staging, kiểm tra số lượng bản ghi, manifest, atomic publish, logging và quyền truy cập. Đường dẫn output phải được quản lý theo run ID; không ghi đè một kết quả đã công bố nếu chưa có quy trình thay thế rõ ràng.

Ví dụ đọc toàn bộ Parquet vào bộ nhớ nên chỉ phù hợp khi một partition vừa với RAM. Với dữ liệu lớn, hãy đọc và ghi theo partition hoặc dùng engine phân tán; vẫn phải giữ khóa idempotency và manifest của toàn job.

## 4. Online inference

Online inference nhận một request, lấy các feature cần thiết, gọi mô hình và trả kết quả trong cùng một luồng request/response.

### 4.1. Kiến trúc cơ bản

```text
Client / ứng dụng
       ↓
API Gateway / Authentication
       ↓
Inference Service
       ├── Validate request và schema
       ├── Lấy feature (nếu cần)
       ├── Preprocessing
       ├── Model inference
       └── Policy / threshold
       ↓
Response cho client
```

Ví dụ, khi người dùng gửi giao dịch, service lấy thông tin giao dịch và feature liên quan, dự đoán xác suất gian lận rồi trả về quyết định hoặc score cho hệ thống thanh toán.

### 4.2. Ưu điểm

- Trả kết quả ngay theo từng request.
- Phù hợp với ứng dụng tương tác hoặc quyết định cần thực hiện tức thời.
- Có thể dùng feature mới nhất nếu nguồn dữ liệu hỗ trợ.
- Có thể tích hợp trực tiếp vào API hoặc service nghiệp vụ.

### 4.3. Hạn chế

- Cần duy trì hạ tầng sẵn sàng và chịu tải đột biến.
- Latency bao gồm nhiều thành phần ngoài thời gian chạy model.
- Phụ thuộc vào feature store, database hoặc service bên ngoài.
- Cần xử lý timeout, retry, request trùng và lỗi từng thành phần.
- Chi phí có thể cao nếu tải thấp nhưng phải giữ capacity dự phòng.

### 4.4. Latency budget

Nếu SLA end-to-end là 100 ms, không thể dành toàn bộ 100 ms cho model. Cần chia ngân sách:

| Thành phần | Ngân sách ví dụ |
| --- | ---: |
| Gateway và xác thực | 10 ms |
| Lấy feature | 25 ms |
| Preprocessing và kiểm tra | 10 ms |
| Model inference | 20 ms |
| Policy và tạo response | 10 ms |
| Dự phòng | 25 ms |
| Tổng | 100 ms |

Đây là phân bổ minh họa. Phải đo p95/p99 thực tế, không cộng các số trung bình rồi kết luận đã đáp ứng SLA.

### 4.5. Thiết kế API an toàn và ổn định

Một API inference nên:

- Kiểm tra kiểu dữ liệu, giá trị thiếu, miền hợp lệ và phiên bản schema.
- Giới hạn kích thước request.
- Nạp model một lần khi service khởi động, tránh load artifact ở mỗi request.
- Đặt timeout cho model và các phụ thuộc.
- Trả mã lỗi có cấu trúc, không lộ thông tin nội bộ.
- Có request ID để truy vết.
- Giới hạn concurrency và bảo vệ khỏi quá tải.
- Ghi model version và feature version trong metadata kết quả.

Nếu request có thể được gửi lại, hãy xác định idempotency key và hành vi khi nhận cùng request nhiều lần. Retry chỉ an toàn khi operation có thể lặp lại mà không tạo tác dụng phụ ngoài ý muốn.

### 4.6. Ví dụ API online bằng FastAPI

Ví dụ giả định model là pipeline đã fit, artifact đến từ nguồn tin cậy và được nạp khi service khởi động. Dữ liệu đầu vào được kiểm tra trước khi chuyển thành DataFrame.

```python
import pandas as pd
import joblib

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI()
model = joblib.load("artifacts/churn_model.joblib")

FEATURE_COLUMNS = [
    "tenure_months",
    "monthly_usage",
    "support_tickets_90d",
]


class PredictionRequest(BaseModel):
    request_id: str = Field(min_length=1, max_length=100)
    tenure_months: float = Field(ge=0)
    monthly_usage: float = Field(ge=0)
    support_tickets_90d: int = Field(ge=0)


@app.post("/predict")
def predict(request: PredictionRequest):
    row = pd.DataFrame([{
        "tenure_months": request.tenure_months,
        "monthly_usage": request.monthly_usage,
        "support_tickets_90d": request.support_tickets_90d,
    }], columns=FEATURE_COLUMNS)

    try:
        score = float(model.predict_proba(row)[0, 1])
    except Exception:
        # Production nên log exception nội bộ với request_id.
        raise HTTPException(
            status_code=503,
            detail="Prediction temporarily unavailable",
        )

    return {
        "request_id": request.request_id,
        "churn_score": score,
        "model_version": "churn-v12",
    }
```

Ví dụ chưa bao gồm authentication, rate limiting, timeout ở gateway, tracing hoặc fallback. Không nên bắt mọi exception rồi bỏ qua log; production cần ghi stack trace nội bộ có kiểm soát để điều tra. Cũng cần xác định rõ class index 1 là lớp nào trong artifact.

### 4.7. Online inference và feature store

Nhiều mô hình cần feature lịch sử như số giao dịch trong 24 giờ, số lần đăng nhập trong 7 ngày hoặc tổng chi tiêu trong 30 ngày. Service có thể lấy các feature này từ online feature store.

Cần đảm bảo:

- Feature có sẵn trước khi request đến hoặc được tính trong latency budget.
- Giá trị feature đúng thời điểm (point-in-time correctness).
- Online feature dùng cùng định nghĩa với feature khi train.
- Có chính sách cho feature thiếu hoặc quá cũ.
- Có monitoring feature freshness và lookup latency.

Nếu training dùng feature được tính từ dữ liệu tương lai so với thời điểm dự đoán, offline metric có thể cao giả tạo. Khi triển khai, mô hình sẽ không có các thông tin đó. Cần tạo feature theo đúng thời điểm mà dự đoán sẽ được thực hiện.

## 5. Stream processing và stream inference

Stream processing tiếp nhận các sự kiện liên tục từ nguồn phát như giao dịch, click, cảm biến, log hoặc thay đổi trạng thái. Hệ thống xử lý từng sự kiện hoặc nhóm sự kiện nhỏ, có thể cập nhật state và phát ra kết quả.

### 5.1. Kiến trúc luồng điển hình

```text
Event producers
      ↓
Message broker / event log
      ↓
Stream processor
      ├── Validate và deduplicate
      ├── Event-time windows / state
      ├── Feature aggregation
      ├── Model inference
      └── Output / alert / online store
      ↓
Downstream consumers
```

Ví dụ, mỗi giao dịch mới được đưa vào event stream. Stream processor cập nhật số giao dịch và tổng giá trị trong cửa sổ 10 phút, kết hợp feature thiết bị rồi gọi mô hình để tạo risk score.

### 5.2. Khi nào nên dùng?

- Sự kiện phát sinh liên tục và kết quả cần cập nhật gần thời gian thực.
- Feature phụ thuộc chuỗi sự kiện hoặc cửa sổ thời gian.
- Cần phát hiện thay đổi hoặc bất thường ngay khi có đủ bằng chứng.
- Nhiều ứng dụng downstream cần tiêu thụ cùng một event log.

### 5.3. Khác biệt giữa event time và processing time

- Event time: thời điểm sự kiện thực sự xảy ra ở nguồn.
- Processing time: thời điểm hệ thống xử lý sự kiện.
- Ingestion time: thời điểm hệ thống nhận sự kiện vào broker hoặc pipeline.

Ba thời điểm có thể khác nhau do mạng chậm, thiết bị offline, đồng hồ nguồn lệch hoặc queue bị nghẽn.

Nếu cần tính số giao dịch xảy ra trong 10 phút thực tế, thường phải dùng event time. Nếu dùng processing time, một sự kiện cũ đến muộn có thể bị tính vào cửa sổ hiện tại và làm sai ý nghĩa thống kê.

### 5.4. Window

Window gom sự kiện theo một khoảng để tính feature hoặc kết quả:

- Tumbling window: các cửa sổ cố định, không chồng lấn, ví dụ 10:00-10:05 và 10:05-10:10.
- Sliding window: cửa sổ trượt, có thể chồng lấn, ví dụ 10 phút gần nhất cập nhật mỗi phút.
- Session window: nhóm sự kiện theo phiên hoạt động, kết thúc khi không có sự kiện trong một khoảng gap.

Chọn window dựa trên định nghĩa feature và nghiệp vụ. Cửa sổ quá ngắn có thể nhiễu; quá dài làm feature chậm phản ánh thay đổi.

### 5.5. Watermark và late events

Watermark là cơ chế ước lượng mức độ hoàn chỉnh của dữ liệu event time. Khi watermark vượt qua thời điểm kết thúc cửa sổ, engine có thể xem cửa sổ đủ hoàn chỉnh để phát kết quả theo chính sách đã cấu hình.

Sự kiện đến sau watermark là late event. Hệ thống cần quyết định:

- Bỏ qua sự kiện quá muộn.
- Cập nhật kết quả cũ (late correction).
- Ghi vào luồng xử lý riêng.
- Chờ thêm trong một khoảng allowed lateness.

Không có chính sách đúng cho mọi hệ thống. Nếu dự đoán ảnh hưởng quyết định tức thời, có thể phát kết quả sơ bộ rồi cập nhật khi dữ liệu muộn đến; downstream phải hiểu version và correction.

### 5.6. Stateful processing

Một số feature cần trạng thái theo entity:

- Số giao dịch của tài khoản trong 10 phút.
- Số lần thất bại đăng nhập liên tiếp.
- Tổng giá trị mua trong 30 ngày.
- Thời gian kể từ sự kiện gần nhất.

State thường được partition theo key như account_id hoặc device_id. Cần quản lý TTL, kích thước state, checkpoint, restore và thay đổi schema. Nếu key phân phối lệch, một partition có thể trở thành hot key và làm tăng lag.

### 5.7. Backpressure

Nếu tốc độ sự kiện đầu vào cao hơn tốc độ xử lý, queue hoặc lag sẽ tăng. Backpressure là tín hiệu hoặc cơ chế điều tiết để downstream không bị quá tải.

Các cách xử lý:

- Tăng parallelism hoặc tài nguyên khi có thể.
- Tối ưu feature computation và inference.
- Dùng batching hoặc micro-batching.
- Giới hạn hoặc lấy mẫu loại sự kiện ít quan trọng theo chính sách rõ ràng.
- Điều tiết producer khi hệ thống hỗ trợ.
- Đặt cảnh báo theo consumer lag và thời gian xử lý.

Không nên chỉ tăng queue vô hạn. Queue lớn có thể che giấu thiếu năng lực xử lý và làm kết quả ngày càng cũ.

### 5.8. Duplicate, ordering và delivery semantics

Broker hoặc consumer có thể phát lại sự kiện sau lỗi. Vì vậy, consumer cần xử lý duplicate an toàn:

- Gắn event_id duy nhất.
- Dùng idempotent update hoặc deduplication state.
- Ghi offset và kết quả theo transaction nếu nền tảng hỗ trợ.
- Xác định phạm vi thứ tự cần bảo toàn, thường theo entity key thay vì toàn hệ thống.

Các thuật ngữ at-most-once, at-least-once và exactly-once mô tả bảo đảm giao nhận/xử lý ở các phạm vi khác nhau. Exactly-once ở một stream engine không tự động bảo đảm side effect bên ngoài cũng exactly-once. Cần xem transaction boundary, sink connector, database và idempotency của downstream.

### 5.9. Ví dụ giả mã stream inference

Đoạn sau mô tả luồng xử lý theo khái niệm; API cụ thể phụ thuộc broker và stream engine như Kafka Streams, Flink hoặc Spark Structured Streaming.

```python
def handle_event(event, state_store, model, output):
    # event cần có event_id, entity_id, event_time và features.
    if state_store.has_processed(event.event_id):
        return  # Bỏ qua bản phát lại đã xử lý.

    state = state_store.get(event.entity_id)
    state = update_rolling_features(
        state=state,
        event=event,
        event_time=event.event_time,
        event_id=event.event_id,
    )

    features = build_model_features(event, state)
    score = float(model.predict_proba(features)[0, 1])

    result = {
        "event_id": event.event_id,
        "entity_id": event.entity_id,
        "event_time": event.event_time,
        "risk_score": score,
        "model_version": "risk-v7",
    }

    # Sink phải hỗ trợ ghi idempotent theo event_id.
    output.write_once(key=event.event_id, value=result)

    # Lưu state và processed marker trong cùng transaction của state store.
    state_store.save_and_mark_processed(
        entity_id=event.entity_id,
        event_id=event.event_id,
        state=state,
    )
```

Đây là giả mã, không phải consumer hoàn chỉnh. Hàm cập nhật state cần xử lý event_id đúng một lần trong phạm vi state; state và processed marker phải được commit nguyên tử. Các event cùng entity key cần được xử lý tuần tự hoặc qua cập nhật có điều kiện để hai bản phát lại đồng thời không cùng vượt qua bước kiểm tra duplicate. Sink ghi output cần idempotent theo event_id, hoặc tham gia transaction được nền tảng hỗ trợ. Nếu sink và state store là hai hệ thống độc lập, không được giả định một transaction cục bộ bao phủ cả hai; thiết kế phải chịu được việc event được phát lại sau khi output đã ghi nhưng state chưa commit.

## 6. Micro-batching: nằm giữa batch và streaming

Micro-batching gom các sự kiện trong một khoảng ngắn hoặc cho đến khi đạt kích thước batch, sau đó chạy một lượt xử lý.

Ví dụ, hệ thống gom giao dịch trong 2 giây hoặc tối đa 500 sự kiện rồi gọi mô hình theo batch.

### 6.1. Ưu điểm

- Tận dụng vectorization và tăng throughput inference.
- Giảm overhead gọi model cho từng event.
- Dễ tích hợp với mô hình hoặc runtime tối ưu batch.
- Độ trễ thường thấp hơn batch theo giờ/ngày.

### 6.2. Đánh đổi

- Sự kiện đầu tiên trong batch phải chờ batch được đóng.
- Batch lớn tăng throughput nhưng có thể tăng latency.
- Batch quá nhỏ giảm lợi ích vectorization.
- Khi tải thấp, hệ thống có thể phải chờ timeout để đủ batch.

### 6.3. Chính sách đóng batch

Có thể đóng batch khi:

- Đủ số lượng bản ghi.
- Đã hết thời gian chờ tối đa.
- Có tín hiệu flush từ upstream.
- Đến ranh giới cửa sổ event time.

Nên đặt cả giới hạn kích thước và thời gian chờ để tránh batch bị treo khi tải thấp hoặc tăng latency khi tải cao.

## 7. Kiến trúc kết hợp

Một hệ thống thực tế có thể dùng nhiều kiểu inference cho cùng một mô hình hoặc các model version khác nhau.

### 7.1. Batch + online

- Batch tính trước score cho toàn bộ khách hàng mỗi đêm.
- Online service lấy score đã tính và kết hợp feature mới nhất khi người dùng tương tác.

Kiến trúc này giảm thời gian tính toán trong request nhưng cần xác định khi nào score batch hết hạn và cách kết hợp với feature mới.

### 7.2. Stream + online

- Stream processor cập nhật feature cửa sổ liên tục.
- Online service đọc feature mới nhất từ online store khi có request.

Điều này tách phần tính feature liên tục khỏi phần phản hồi request. Cần theo dõi độ trễ đồng bộ giữa stream processor và online store.

### 7.3. Batch + stream

- Batch tạo trạng thái nền hoặc feature lịch sử lớn.
- Stream cập nhật phần thay đổi kể từ snapshot.

Ví dụ, tổng chi tiêu 90 ngày được tính batch mỗi đêm; tổng chi tiêu từ đầu ngày được cập nhật theo stream. Khi inference, hệ thống kết hợp hai phần theo định nghĩa nhất quán.

### 7.4. Lambda và Kappa architecture

Lambda architecture dùng một đường batch để tính kết quả đầy đủ và một đường speed/stream để cập nhật nhanh; hai đường cần được hợp nhất. Ưu điểm là có thể có kết quả chính xác từ batch và kết quả nhanh từ stream, nhưng logic có nguy cơ bị triển khai hai lần và kết quả có thể khác nhau.

Kappa architecture ưu tiên một log sự kiện có thể replay để xử lý lại bằng cùng một pipeline streaming. Cách này giảm số đường logic, nhưng replay lượng dữ liệu lớn và quản lý version/state vẫn cần thiết.

Đây là các mẫu kiến trúc, không phải quy tắc bắt buộc. Chọn theo khả năng replay, quy mô, yêu cầu freshness và năng lực vận hành.

## 8. Nhất quán giữa training, batch và online serving

Một mô hình chỉ đáng tin cậy khi dữ liệu lúc train và dữ liệu lúc inference tuân theo cùng định nghĩa.

### 8.1. Training-serving skew

Training-serving skew xảy ra khi feature hoặc preprocessing ở lúc huấn luyện khác với lúc triển khai.

Ví dụ:

- Train dùng chuẩn hóa theo một tập thống kê, serving tính lại theo từng request.
- Train tính số giao dịch 7 ngày theo event time, serving tính theo processing time.
- Train xử lý missing value bằng median, serving thay bằng 0.
- Train dùng category mapping phiên bản cũ, online dùng mapping mới.

Kết quả là mô hình nhận phân phối đầu vào khác với phân phối nó đã học.

### 8.2. Dùng chung feature definitions

Nên quản lý:

- Feature name và schema.
- Đơn vị đo và kiểu dữ liệu.
- Cửa sổ thời gian và timezone.
- Quy tắc missing value.
- Logic aggregation và join.
- Thời điểm feature có thể được biết.
- Version của feature transformation.

Khi có thể, đóng gói preprocessing cùng model pipeline hoặc dùng một thư viện feature dùng chung cho batch và online.

### 8.3. Point-in-time correctness

Với mỗi dự đoán tại thời điểm t, chỉ dùng thông tin có thể biết tại hoặc trước t. Khi tạo dữ liệu train, cần join feature theo thời điểm hiệu lực thay vì lấy giá trị mới nhất hiện tại.

Nếu một feature tổng hợp được tính bằng dữ liệu sau thời điểm target, đó là leakage. Khi triển khai, dữ liệu tương lai không tồn tại nên mô hình không thể tái tạo hiệu năng validation giả tạo đó.

### 8.4. Model registry và versioning

Mỗi lần inference nên có khả năng truy vết:

- Model version hoặc artifact digest.
- Feature schema/version.
- Preprocessing version.
- Threshold hoặc policy version.
- Runtime và dependency version.
- Timestamp và request/run/event ID.

Không ghi cứng version rải rác trong nhiều service mà không có cơ chế phát hành đồng bộ. Dùng registry hoặc manifest để xác định artifact và metadata đã được phê duyệt.

## 9. Triển khai an toàn và thay đổi model version

Đưa model mới lên production không nhất thiết phải thay toàn bộ traffic ngay lập tức.

### 9.1. Shadow deployment

Model mới nhận bản sao request hoặc event và tạo dự đoán, nhưng kết quả chưa được dùng để ra quyết định. Có thể so sánh:

- Chênh lệch prediction.
- Latency và lỗi.
- Tỷ lệ feature thiếu.
- Phân phối score.
- Chi phí tài nguyên.

Shadow mode không tự đánh giá được tác động quyết định thực tế nếu không có nhãn hoặc quy trình kiểm chứng.

### 9.2. Canary release

Chuyển một tỷ lệ nhỏ traffic sang model mới, theo dõi metric kỹ thuật và chất lượng. Nếu đạt điều kiện, tăng dần traffic; nếu có vấn đề, rollback.

### 9.3. Rollback

Phải giữ artifact và metadata của version trước, biết cách chuyển traffic hoặc consumer về version đó, và kiểm tra tương thích schema. Với stream có state, rollback model có thể cần xử lý state được tạo bởi version mới.

### 9.4. Batch model release

Với batch, có thể chạy model mới trên snapshot song song, so sánh output với model hiện tại rồi publish kết quả mới sau khi kiểm tra. Cần tránh ghi đè score đang được downstream sử dụng trước khi job hoàn tất và được phê duyệt.

## 10. Giám sát sau triển khai

Monitoring không chỉ là kiểm tra service còn sống. Cần theo dõi cả hệ thống và hành vi mô hình.

### 10.1. Metric kỹ thuật

| Nhóm | Chỉ số ví dụ |
| --- | --- |
| Latency | p50, p95, p99, timeout rate |
| Throughput | request/s, records/s, batch rows/s |
| Reliability | error rate, retry count, job success rate |
| Streaming | consumer lag, watermark delay, late-event rate |
| Resources | CPU, memory, GPU, queue depth |
| Cost | cost per 1.000 predictions, compute hours |

### 10.2. Metric dữ liệu

- Schema mismatch.
- Missing value rate.
- Out-of-range và invalid category.
- Feature freshness.
- Feature distribution drift.
- Duplicate và late event rate.

### 10.3. Metric mô hình

Khi có nhãn:

- Accuracy, precision, recall, F1 hoặc metric phù hợp.
- Calibration và error distribution.
- Metric theo lớp hoặc nhóm quan trọng.
- Chênh lệch giữa các model version.

Khi chưa có nhãn:

- Phân phối score và prediction rate.
- Drift của feature và score.
- Tỷ lệ dự đoán bất thường.
- Tỷ lệ fallback hoặc human override.

Score drift không tự động chứng minh model drift hoặc chất lượng giảm. Nó là tín hiệu cần điều tra cùng thay đổi dữ liệu và nhãn khi có.

### 10.4. Logging có kiểm soát

Log cần đủ thông tin để truy vết nhưng không thu thập dữ liệu nhạy cảm không cần thiết. Có thể ghi:

- Request/event/run ID.
- Model và feature version.
- Thời gian xử lý từng thành phần.
- Kết quả trạng thái và loại lỗi.
- Một số metric tổng hợp.

Giới hạn quyền truy cập, thời gian lưu và che giấu dữ liệu định danh theo chính sách của tổ chức.

## 11. Bảng quyết định chọn kiểu inference

| Điều kiện chính | Batch | Online | Stream |
| --- | --- | --- | --- |
| Kết quả cần ngay trong request | Không phù hợp | Phù hợp | Có thể, nếu tích hợp phản hồi sự kiện |
| Dữ liệu đến theo snapshot | Phù hợp | Có thể dùng | Thường không cần |
| Dữ liệu phát sinh liên tục | Có thể trễ đến batch tiếp theo | Phù hợp cho request riêng | Phù hợp cho event liên tục |
| Throughput lớn, chấp nhận trễ | Rất phù hợp | Có thể tốn kém | Phù hợp nếu cần liên tục |
| Cần feature theo cửa sổ thời gian | Có thể tính sau khi đóng cửa sổ | Cần feature store cập nhật | Phù hợp |
| Cần API request/response | Không trực tiếp | Rất phù hợp | Thường là pipeline hỗ trợ |
| Vận hành state và event ordering | Đơn giản hơn | Ít hơn ở service stateless | Phức tạp hơn |
| Kết quả có thể công bố theo lịch | Rất phù hợp | Không cần thiết | Có thể quá phức tạp |

### 11.1. Quy tắc chọn nhanh

- Chọn batch khi dữ liệu có thể gom lại, kết quả có thể chờ theo lịch và throughput/chi phí là ưu tiên.
- Chọn online khi một thao tác cần phản hồi ngay và có SLA latency/availability rõ ràng.
- Chọn stream khi sự kiện đến liên tục, feature phụ thuộc lịch sử gần đây và kết quả phải cập nhật liên tục.
- Chọn micro-batching khi muốn tận dụng batch compute nhưng vẫn cần độ trễ ngắn.
- Chọn kiến trúc kết hợp khi có nhiều luồng tiêu thụ hoặc feature lịch sử và feature mới cần được tính theo cách khác nhau.

### 11.2. Đừng chọn stream chỉ vì dữ liệu đến liên tục

Nếu nghiệp vụ chỉ cần báo cáo mỗi giờ, batch theo giờ có thể đơn giản và rẻ hơn. Stream processing chỉ đáng dùng khi lợi ích freshness hoặc xử lý sự kiện liên tục đủ lớn để bù chi phí broker, state, checkpoint, monitoring và vận hành.

Tương tự, không nên đưa mọi mô hình vào online API nếu người dùng không cần phản hồi tức thời. Một job batch ổn định có thể đáp ứng yêu cầu tốt hơn.

## 12. Checklist thiết kế trước khi triển khai

Trước khi chọn kiến trúc, hãy trả lời:

1. Dự đoán được dùng bởi ai hoặc hệ thống nào?
2. Kết quả phải sẵn sàng trong bao lâu?
3. Dữ liệu đến theo snapshot, request hay event liên tục?
4. Freshness tối đa được phép là bao lâu?
5. Throughput trung bình và peak là bao nhiêu?
6. Có cần state hoặc feature theo cửa sổ không?
7. Điều gì xảy ra khi model, feature store, broker hoặc sink lỗi?
8. Có thể retry hoặc replay mà không tạo kết quả trùng không?
9. Model, preprocessing và feature schema được version hóa thế nào?
10. Làm sao rollback và so sánh version mới?
11. Metric kỹ thuật và metric mô hình nào cần cảnh báo?
12. Ai chịu trách nhiệm vận hành, xử lý sự cố và phê duyệt phát hành?

Nếu chưa trả lời được các câu hỏi về thời hạn kết quả, freshness và cách tiêu thụ dự đoán, chưa nên chọn kiến trúc chỉ dựa trên công nghệ đang có sẵn.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng batch trong luồng cần quyết định tức thời | Dự đoán đến quá muộn | Chuyển sang online hoặc stream phù hợp |
| Dùng online cho công việc có thể chạy theo lịch | Chi phí và vận hành không cần thiết | Cân nhắc batch |
| Dùng stream chỉ vì dữ liệu liên tục | Tăng độ phức tạp và chi phí | Đo lợi ích freshness trước |
| Chỉ đo thời gian model.predict | Bỏ qua latency lấy feature và network | Đo end-to-end và từng thành phần |
| Chỉ nhìn latency trung bình | Bỏ sót tail latency | Theo dõi p95/p99 |
| Không giới hạn batch size hoặc thời gian chờ | Batch treo hoặc latency tăng | Dùng cả size limit và timeout |
| Không kiểm tra duplicate khi retry | Kết quả bị ghi nhiều lần | Idempotency key và deduplication |
| Giả định exactly-once ở broker bao phủ mọi sink | Mất hoặc nhân đôi side effect | Kiểm tra transaction boundary và sink semantics |
| Dùng processing time cho feature theo thời điểm sự kiện | Window sai khi event đến trễ | Dùng event time, watermark và late-event policy |
| Không kiểm soát state growth | Tăng memory và checkpoint time | TTL, compaction và state monitoring |
| Bỏ qua backpressure | Queue lag tăng không giới hạn | Scale, batch, throttle và cảnh báo |
| Training-serving skew | Dự đoán production khác validation | Dùng feature definition và preprocessing nhất quán |
| Dùng feature tương lai khi train | Offline metric lạc quan | Point-in-time correctness |
| Không version model và feature schema | Khó tái lập và rollback | Registry/manifest và metadata |
| Ghi đè batch output khi job chưa hoàn tất | Downstream đọc dữ liệu không đầy đủ | Staging rồi atomic publish |
| Chỉ giám sát hạ tầng | Không phát hiện drift và suy giảm chất lượng | Kết hợp system, data và model monitoring |

## 14. Bài tập thực hành và tự đối chiếu

### Bài 1 — Chọn kiểu inference

Một doanh nghiệp có ba nhu cầu:

- A: Chấm điểm 2 triệu khách hàng mỗi đêm để tạo danh sách chăm sóc.
- B: Dự đoán gian lận khi giao dịch thanh toán và cần phản hồi trong 100 ms.
- C: Cập nhật số lần đăng nhập thất bại trong 10 phút gần nhất và phát cảnh báo khi vượt ngưỡng.

Chọn kiểu inference phù hợp cho từng nhu cầu và giải thích.

### Bài 2 — Tính throughput batch

Một batch có 1.200.000 bản ghi và job hoàn thành trong 40 phút.

1. Tính throughput trung bình theo bản ghi/giây.
2. Nếu job chỉ được phép chạy tối đa 30 phút, cần tăng throughput tối thiểu lên bao nhiêu?
3. Nêu hai cách cải thiện throughput mà vẫn giữ kết quả đúng.

### Bài 3 — Latency budget

Một API có SLA p95 là 120 ms. Các thành phần đo được:

- Gateway: 12 ms.
- Feature lookup: 38 ms.
- Preprocessing: 8 ms.
- Inference: 25 ms.
- Response: 7 ms.

1. Tổng latency của các thành phần đã đo là bao nhiêu?
2. Còn bao nhiêu ngân sách cho overhead và biến động?
3. Vì sao không thể kết luận API đạt SLA chỉ từ tổng các p95 riêng lẻ?

### Bài 4 — Event time và late event

Một giao dịch xảy ra lúc 10:04 nhưng đến stream processor lúc 10:12. Hệ thống tính tổng giá trị giao dịch trong cửa sổ 10:00-10:05.

1. Nếu dùng processing time, sự kiện có thể bị tính sai vào cửa sổ nào?
2. Event time và watermark giúp gì?
3. Đề xuất một chính sách late-event phù hợp nếu báo cáo có thể được cập nhật sau.

### Bài 5 — Idempotency và retry

Một stream consumer đã ghi kết quả dự đoán nhưng dừng trước khi commit offset. Khi khởi động lại, event được phát lại.

1. Rủi ro là gì?
2. Dùng event_id thế nào để chống ghi trùng?
3. Vì sao không nên khẳng định exactly-once nếu sink không nằm trong transaction?

### Bài 6 — Thiết kế kiến trúc kết hợp

Một hệ thống cần:

- Feature tổng chi tiêu 90 ngày.
- Feature số giao dịch trong 10 phút gần nhất.
- API trả risk score trong 80 ms.

Đề xuất cách tính feature và phục vụ inference. Nêu các version, freshness và monitoring cần có.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** A phù hợp batch vì có snapshot lớn và kết quả dùng theo ngày. B phù hợp online inference vì cần request/response trong 100 ms. C phù hợp stream processing vì cần cập nhật liên tục feature cửa sổ và phát cảnh báo gần thời gian thực.

**Bài 2.** 40 phút = 2.400 giây; throughput = 1.200.000/2.400 = 500 bản ghi/giây. Để hoàn thành trong 30 phút = 1.800 giây, cần ít nhất 1.200.000/1.800 ≈ 666,7 bản ghi/giây. Có thể tối ưu vectorization/batch size, chia partition và chạy song song, tối ưu I/O hoặc giảm chi phí feature computation mà không thay đổi định nghĩa feature.

**Bài 3.** Tổng các p95 thành phần = 12+38+8+25+7 = 90 ms; còn 30 ms so với SLA 120 ms. Tuy nhiên, tổng các p95 riêng lẻ không nhất thiết bằng p95 end-to-end vì phân phối và tương quan thời gian của các thành phần khác nhau. Phải đo trực tiếp latency toàn request trên tải thực tế.

**Bài 4.** Dùng processing time có thể tính sự kiện vào cửa sổ 10:10-10:15 thay vì 10:00-10:05. Event time giữ ý nghĩa thời điểm phát sinh; watermark ước lượng mức hoàn chỉnh của cửa sổ. Có thể cho phép lateness một khoảng, phát kết quả sơ bộ rồi phát correction có version khi sự kiện muộn đến.

**Bài 5.** Event có thể được xử lý lại và tạo output trùng. Dùng event_id làm khóa idempotency ở sink hoặc lưu processed marker cùng output trong transaction. Nếu sink không tham gia transaction hoặc không có thao tác idempotent, exactly-once ở broker/engine không đảm bảo exactly-once cho side effect cuối.

**Bài 6.** Batch tính feature 90 ngày từ dữ liệu lịch sử theo snapshot và cập nhật định kỳ; stream tính số giao dịch trong 10 phút và ghi online feature store. API lấy hai feature theo entity và thời điểm, kiểm tra freshness rồi gọi model. Cần version feature definitions, model và schema; monitoring lookup latency, stale/missing feature, stream lag, model latency, score drift và chất lượng khi có nhãn.

</details>

## Tổng kết

- Batch inference phù hợp với dữ liệu gom theo lô, lịch xử lý và nhu cầu throughput cao.
- Online inference phù hợp khi ứng dụng cần phản hồi trực tiếp cho từng request với latency và availability rõ ràng.
- Stream processing xử lý sự kiện liên tục, hỗ trợ feature theo cửa sổ, state và kết quả gần thời gian thực.
- Micro-batching cân bằng throughput và latency bằng cách gom các sự kiện trong thời gian ngắn.
- Event time, watermark và late-event policy quyết định cách tính cửa sổ đúng với thời điểm phát sinh.
- Retry, duplicate, ordering, backpressure và state recovery cần được thiết kế từ đầu.
- Training, batch và online serving phải dùng định nghĩa feature, preprocessing và version nhất quán.
- Kết hợp batch, online và stream khi từng loại dữ liệu có yêu cầu freshness khác nhau.
- Theo dõi latency, throughput, lỗi, lag, freshness, drift, chất lượng mô hình và chi phí.
- Chọn kiến trúc theo nhu cầu thực tế và năng lực vận hành, không chỉ theo công nghệ sẵn có.

Batch, online và stream là ba cách tổ chức thời điểm xử lý dự đoán. Lựa chọn phù hợp bắt đầu từ câu hỏi kết quả cần sẵn sàng khi nào, dữ liệu mới đến ra sao và ai sẽ sử dụng dự đoán. Khi các yêu cầu này rõ ràng, ta có thể thiết kế hệ thống vừa đáp ứng chất lượng mô hình vừa vận hành ổn định.
