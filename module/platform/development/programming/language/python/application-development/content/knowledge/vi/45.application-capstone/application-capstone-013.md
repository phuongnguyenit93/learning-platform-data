# Quan sát HTTP đến worker và cơ sở dữ liệu qua log, metric cùng OpenTelemetry trace

> **Trọng tâm bài học:** đối chiếu log, metric và trace để đọc trọn luồng HTTP → worker → cơ sở dữ liệu, thay vì xem HTTP thành công là công việc đã hoàn tất. **Nguyên tắc cốt lõi:** mọi phép tính và kết luận phải truy về đúng ID, cửa sổ, đơn vị và định nghĩa của fixture; tách bằng chứng quan sát được khỏi giả thuyết và trạng thái dữ liệu chưa xác định.

## Mục tiêu học tập

- Nối một yêu cầu HTTP với lần xử lý worker và các lời gọi cơ sở dữ liệu liên quan.
- Đọc quan hệ parent và link của span mà không ép mọi công việc bất đồng bộ vào một cây duy nhất.
- Tính riêng độ trễ HTTP, khoảng chờ trước xử lý và thời gian worker từ dữ liệu cho sẵn.
- Giải thích vì sao HTTP thành công, lần xử lý thất bại và trạng thái dữ liệu chưa rõ có thể cùng xuất hiện.
- Chọn trường tương quan, nhãn metric và thông tin lỗi vừa đủ mà không đưa bí mật vào telemetry.

## 1. Bối cảnh và phạm vi của phần đồ án

Trong đồ án ứng dụng Python, một phản hồi HTTP nhanh chưa chứng minh công việc người dùng yêu cầu đã hoàn tất. API có thể nhận yêu cầu, đưa thông điệp vào hàng đợi rồi trả về trước khi worker xử lý dữ liệu. Nếu chỉ xem access log của API, nhóm phát triển sẽ bỏ lỡ phần lớn vòng đời công việc.

Bài này rèn cách đọc và đối chiếu ba loại bằng chứng: **log** cho sự kiện, **metric** cho số đo tổng hợp và **trace** cho đường đi cùng thời gian của các thao tác. Kết quả cần đạt là một nhận định có số liệu, phân biệt điều đã thấy với giả thuyết và điều chưa biết.

**Kiến thức nền:** request/response HTTP, mã `202`, hàng đợi và worker, thao tác `INSERT`/`SELECT`/`UPDATE`, giao dịch cơ sở dữ liệu và đơn vị thời gian.

**Phạm vi thực hành:** chỉ đọc một fixture nhỏ, cố định, tổng hợp hoàn toàn trong bài. Không có máy chủ, địa chỉ mạng hay hệ thống thật làm mục tiêu. Không cài thư viện, không chạy ứng dụng, không gửi request, không kết nối cơ sở dữ liệu, không chạy kiểm thử và không triển khai instrumentation. Những bảng và đoạn JSON dưới đây là tài liệu để phân tích trên giấy, không phải cấu hình vận hành.

## 2. Ba tín hiệu trả lời ba nhóm câu hỏi

| Tín hiệu | Câu hỏi hữu ích trong đồ án | Không tự trả lời được |
| --- | --- | --- |
| Log có cấu trúc | Sự kiện gì đã được ghi? Thuộc job, lần thử và span nào? | Toàn bộ độ trễ nếu thiếu các mốc; tình trạng của mọi job |
| Metric | Có bao nhiêu lần nhận/xử lý/lỗi trong một cửa sổ? Phân bố độ trễ ra sao? | Nguyên nhân của một job cụ thể chỉ từ một số tổng |
| Trace | Những thao tác nào có quan hệ với nhau? Đoạn nào chiếm thời gian? | Sự thật cuối cùng trong dữ liệu khi không có bằng chứng commit |

Trace gồm các **span**, mỗi span mô tả một thao tác với thời điểm bắt đầu, kết thúc và thuộc tính. Các span trong cùng trace chia sẻ `trace_id`; `parent_span_id` biểu diễn quan hệ cha-con. Span link biểu diễn mối liên quan với một span khác, kể cả ở trace khác. Đây là các khái niệm để đọc đường đi, không phải bản ghi trạng thái nghiệp vụ. [OpenTelemetry: Traces](https://opentelemetry.io/docs/concepts/signals/traces/)

Metric thường gom nhiều số đo. Counter phù hợp để đếm sự kiện; histogram phù hợp để tổng hợp các giá trị như thời gian xử lý. Phải giữ đơn vị và cửa sổ đo khi diễn giải. [OpenTelemetry: Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)

Trong ứng dụng Python có nhiều process, việc API ghi một biến trong bộ nhớ không làm worker tự biết context. Context cần đi qua ranh giới tiến trình bằng carrier, chẳng hạn metadata của thông điệp. Cơ chế inject/extract giúp giữ tương quan; nó khác với sao chép nội dung nghiệp vụ. [OpenTelemetry: Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)

Một lối đọc hiệu quả là: **metric cho biết phạm vi → trace khoanh vùng thao tác → log giải thích sự kiện tại thao tác ấy**. Khi đi theo chiều ngược lại từ một log lỗi, hãy quay về metric để tránh xem một trường hợp cá biệt là toàn bộ hệ thống.

## 3. Mô hình ứng dụng và quy ước đọc

### 3.1. Ứng dụng giả định thuộc sở hữu của nhóm

`ReportLab` là ứng dụng Python hư cấu dùng để tạo báo cáo từ dữ liệu mẫu không có thông tin cá nhân:

```text
Yêu cầu POST /reports
    |
    v
report-api ---- INSERT yêu cầu ----> cơ sở dữ liệu report_lab
    |
    +---- gửi một message vào queue reports
    |
    +---- HTTP 202: đã tiếp nhận

queue reports ---- chuyển message ----> report-worker
                                           |
                                           +---- SELECT dữ liệu mẫu
                                           +---- xử lý báo cáo
                                           +---- UPDATE kết quả
```

Tên API, worker, queue, bảng và các ID trong bài chỉ là tên mẫu. Sơ đồ mô tả ý định xử lý, **không bảo đảm** bước `UPDATE` thành công. Việc ghi yêu cầu và gửi message là hai bước khác nhau; trace nhìn thấy hai lời gọi không tự chứng minh tính nguyên tử giữa chúng.

Với thiết kế HTTP bất đồng bộ này, người đọc phải tách ba kết quả:

1. **Tiếp nhận:** API đã trả phản hồi và đã ghi sự kiện đưa message vào hàng đợi.
2. **Lần xử lý:** worker đã làm gì trong một attempt cụ thể.
3. **Hoàn tất nghiệp vụ:** kết quả cuối cùng đã bền vững và sẵn sàng cho người dùng hay chưa.

### 3.2. Bộ trường tương quan tối thiểu

| Trường | Vai trò trong bài | Cách dùng |
| --- | --- | --- |
| `service.name` | Nơi phát sinh telemetry | Phân biệt `report-api` với `report-worker` |
| `trace_id` | Định danh trace | Tìm các span và log thuộc trace tương ứng |
| `span_id` | Định danh thao tác trong trace | Đặt log vào đúng đoạn thời gian |
| `app.job_id` | Định danh job nghiệp vụ giả | Nối các attempt hoặc trace liên quan |
| `app.message_id` | Định danh message giả | Đối chiếu phía gửi với phía xử lý |
| `app.attempt` | Số lần thử xử lý | Không gộp một attempt với toàn bộ job |
| `event_name`, `error.type` | Tên sự kiện và nhóm lỗi | Phân biệt tiếp nhận, bắt đầu, thất bại |

Các trường có tiền tố `app.` là quy ước riêng của đồ án, không phải tên bắt buộc của OpenTelemetry. `app.job_id` không thay thế `trace_id`: một job có thể liên quan nhiều trace, và một trace có thể chứa nhiều thao tác.

OpenTelemetry Log Data Model có các trường tương quan `TraceId` và `SpanId`; log không bắt buộc luôn có chúng. Một dòng JSON thông thường chỉ liên kết được với trace nếu context tương ứng thực sự có trong dữ liệu, không phải vì dòng đó có mức `ERROR`. [OpenTelemetry: Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)

### 3.3. Hai trace có link qua hàng đợi

Fixture chọn mô hình: producer gửi một message, worker bắt đầu một trace mới và span xử lý có **link** đến context của span gửi. Vì vậy, tìm một `trace_id` duy nhất sẽ không thu đủ hai phía.

Semantic conventions của messaging dùng link để tương quan producer và consumer theo mô hình mặc định, hỗ trợ cả các tình huống batch. Riêng xử lý một message có thể dùng creation context làm parent theo thiết kế được tài liệu hóa. Bài này dùng link, không yêu cầu mọi thư viện Python tạo cùng một cấu trúc. Tài liệu messaging hiện ghi trạng thái `Development`; tên trường thực tế còn phụ thuộc phiên bản instrumentation. [OpenTelemetry: Messaging spans](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/)

## 4. Fixture cố định: một yêu cầu, một message, một attempt

### 4.1. Điều kiện và từ điển ID

Toàn bộ phép tính sau đây chỉ dùng fixture này:

- Cửa sổ quan sát là `[0, 1000)` mili giây, ký hiệu `t_ms`. Các mốc thuộc cùng một đồng hồ tổng hợp, không có sai lệch giữa process.
- Có đúng một HTTP request, một message và một attempt của một job. Không có dữ liệu nền khác trong cửa sổ.
- Các bảng span và log dưới đây là đầy đủ **trong phạm vi fixture**, không lấy mẫu hay làm rơi bản ghi.
- Không có attempt thứ hai hoặc bằng chứng hoàn tất sau mốc cuối. Không suy ra điều gì ngoài cửa sổ này.
- Đơn vị trong bảng thời gian là **ms**; histogram metric trong bài dùng **s**.

| Bí danh | Giá trị cố định |
| --- | --- |
| `TA` | `11111111111141118111111111111111` |
| `TW` | `22222222222242228222222222222222` |
| `A1` | `1111111111111111` |
| `A2` | `2222222222222222` |
| `A3` | `3333333333333333` |
| `W1` | `4444444444444444` |
| `W2` | `5555555555555555` |
| `W3` | `6666666666666666` |
| Job | `job-demo-01` |
| Message | `msg-demo-01` |

`TA`, `TW`, `A1`… chỉ là bí danh trình bày, không phải ID bị cắt ngắn để truyền giữa hệ thống. Dạng hex của trace ID có 32 ký tự và span ID có 16 ký tự theo API OpenTelemetry; các giá trị lặp ở đây chỉ phục vụ bài học, không phải hướng dẫn tạo ID cho ứng dụng thật. [OpenTelemetry: Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/)

### 4.2. Sáu span

`—` nghĩa là không có parent hoặc link trong bảng. `UNSET` là trạng thái span chưa đặt thành lỗi hay `OK`, không phải thiếu dòng dữ liệu.

| Span | Trace | Service | Parent | Link đến | Tên thao tác | Kind | Bắt đầu | Kết thúc | Status |
| --- | --- | --- | --- | --- | --- | --- | ---: | ---: | --- |
| A1 | TA | report-api | — | — | POST /reports | SERVER | 0 | 45 | UNSET |
| A2 | TA | report-api | A1 | — | INSERT report_jobs | CLIENT | 5 | 12 | UNSET |
| A3 | TA | report-api | A1 | — | send reports | PRODUCER | 18 | 24 | UNSET |
| W1 | TW | report-worker | — | TA/A3 | process reports | CONSUMER | 250 | 850 | ERROR |
| W2 | TW | report-worker | W1 | — | SELECT report_items | CLIENT | 260 | 280 | UNSET |
| W3 | TW | report-worker | W1 | — | UPDATE report_jobs | CLIENT | 320 | 820 | ERROR |

Thuộc tính bổ sung, chỉ liệt kê phần cần cho việc đọc:

| Span | Thuộc tính |
| --- | --- |
| A1 | `http.request.method=POST`, `http.route=/reports`, `http.response.status_code=202` |
| A2 | `db.system.name=postgresql`, `db.namespace=report_lab`, `db.collection.name=report_jobs`, `db.operation.name=INSERT` |
| A3 | `messaging.destination.name=reports`, `messaging.operation.type=send`, `app.message_id=msg-demo-01` |
| W1 | `messaging.destination.name=reports`, `messaging.operation.type=process`, `app.job_id=job-demo-01`, `app.message_id=msg-demo-01`, `app.attempt=1`, `error.type=TimeoutError` |
| W2 | `db.system.name=postgresql`, `db.namespace=report_lab`, `db.collection.name=report_items`, `db.operation.name=SELECT` |
| W3 | `db.system.name=postgresql`, `db.namespace=report_lab`, `db.collection.name=report_jobs`, `db.operation.name=UPDATE`, `error.type=TimeoutError` |

Với HTTP `202` không kèm lỗi truyền nhận trong fixture, A1 để `UNSET`, phù hợp quy ước span HTTP cho nhóm `2xx`. Không đổi A1 thành lỗi chỉ vì worker ở trace khác thất bại sau đó. [OpenTelemetry: HTTP spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)

Các span dữ liệu là lời gọi phía client Python quan sát, không phải span bên trong máy chủ PostgreSQL. Tên `db.system.name`, `db.namespace`, `db.collection.name`, `db.operation.name` giúp đọc loại thao tác mà không cần đưa câu SQL hay giá trị tham số vào fixture. [OpenTelemetry: Database client spans](https://opentelemetry.io/docs/specs/semconv/db/database-spans/)

Có thể vẽ lại quan hệ như sau. Mũi tên chấm biểu diễn link, không phải parent:

```text
Trace TA
A1 POST /reports [0,45]
  +-- A2 INSERT report_jobs [5,12]
  +-- A3 send reports [18,24]
            ^
            : link đến TA/A3
            :
Trace TW    :
W1 process reports [250,850]
  +-- W2 SELECT report_items [260,280]
  +-- W3 UPDATE report_jobs [320,820] ERROR
```

Sơ đồ Mermaid tương đương để phân biệt hai cây span. Cạnh liền chỉ parent → child; cạnh chấm đi từ W1 về context được link, **không** biểu diễn khoảng chờ hoặc quan hệ cha-con:

```mermaid
flowchart LR
    subgraph TA["Trace TA: report-api"]
        A1["A1: POST /reports (0–45 ms)"]
        A2["A2: INSERT report_jobs (5–12 ms)"]
        A3["A3: send reports (18–24 ms)"]
        A1 --> A2
        A1 --> A3
    end
    subgraph TW["Trace TW: report-worker"]
        W1["W1: process reports (250–850 ms)"]
        W2["W2: SELECT report_items (260–280 ms)"]
        W3["W3: UPDATE report_jobs (320–820 ms, ERROR)"]
        W1 --> W2
        W1 --> W3
    end
    W1 -. link .-> A3
```

### 4.3. Năm log có cấu trúc

Đây là JSON Lines dạng rút gọn của đồ án, **không phải OTLP/JSON để nạp vào exporter**. `t_ms` thay cho timestamp tuyệt đối; `severity` là mức log, `event_name` là tên sự kiện do đồ án đặt. Các ID đầy đủ trùng từ điển ở trên.

```json
{"t_ms":23,"service.name":"report-api","severity":"INFO","event_name":"report.enqueued","trace_id":"11111111111141118111111111111111","span_id":"3333333333333333","app.job_id":"job-demo-01","app.message_id":"msg-demo-01"}
{"t_ms":44,"service.name":"report-api","severity":"INFO","event_name":"http.accepted","trace_id":"11111111111141118111111111111111","span_id":"1111111111111111","app.job_id":"job-demo-01","http.response.status_code":202}
{"t_ms":250,"service.name":"report-worker","severity":"INFO","event_name":"report.started","trace_id":"22222222222242228222222222222222","span_id":"4444444444444444","app.job_id":"job-demo-01","app.message_id":"msg-demo-01","app.attempt":1}
{"t_ms":819,"service.name":"report-worker","severity":"WARN","event_name":"db.update_failed","trace_id":"22222222222242228222222222222222","span_id":"6666666666666666","app.job_id":"job-demo-01","app.attempt":1,"error.type":"TimeoutError"}
{"t_ms":840,"service.name":"report-worker","severity":"ERROR","event_name":"report.attempt_failed","trace_id":"22222222222242228222222222222222","span_id":"4444444444444444","app.job_id":"job-demo-01","app.attempt":1,"error.type":"TimeoutError"}
```

Trong fixture, hợp đồng của `report.enqueued` là thời điểm message đã sẵn sàng để worker nhận, bằng `t_ms=23`. Đây là giả định dữ liệu học tập được cho rõ, không phải kết luận có thể rút ra từ tên một log bất kỳ. Mốc `http.accepted` ở 44 nằm trước thời điểm span HTTP kết thúc ở 45; hai mốc không đồng nghĩa.

### 4.4. Bảy dòng metric tổng hợp

Mọi tên `app.*` trong bảng này là metric tùy chỉnh của đồ án, không phải tên metric chuẩn OpenTelemetry. Số đếm là **delta trong đúng cửa sổ `[0,1000)`**, không phải giá trị counter tích lũy từ lúc process khởi động. Mỗi dòng còn gắn `service.name` tương ứng như cột Service.

| Metric | Service | Loại; đơn vị | Thuộc tính số chiều hữu hạn | Dữ liệu cửa sổ |
| --- | --- | --- | --- | --- |
| `app.http.requests` | report-api | Counter; request | `route=/reports`, `status=202` | delta = 1 |
| `app.http.duration` | report-api | Histogram; s | `route=/reports` | count = 1; sum = 0.045 |
| `app.worker.attempts` | report-worker | Counter; attempt | `job_type=report`, `outcome=failed` | delta = 1 |
| `app.worker.duration` | report-worker | Histogram; s | `job_type=report` | count = 1; sum = 0.600 |
| `app.queue.wait` | report-worker | Histogram; s | `queue=reports` | count = 1; sum = 0.227 |
| `app.db.operations` | report-api | Counter; operation | `outcome=success` | delta = 1 |
| `app.db.operations` | report-worker | Counter; operation | `outcome=timeout` | delta = 1 |

**Ghi chú về độ bao phủ:** metric `app.db.operations` trong fixture chỉ đếm thao tác ghi `INSERT`/`UPDATE`; thao tác `SELECT` không thuộc định nghĩa metric này. Vì thế có ba DB span nhưng chỉ hai lượt ghi được đếm. Đây là ví dụ vì sao phải đọc định nghĩa metric trước khi so sánh số tổng. `success` ở đây là lời gọi ghi không báo lỗi phía client, không dùng để khẳng định mọi trạng thái nghiệp vụ đã đúng.

Không có bucket histogram, min/max hay bảng phân vị trong fixture. Không có metric độ dài hàng đợi hoặc số kết nối cơ sở dữ liệu. Không bổ sung các số đó bằng suy đoán.

## 5. Sản phẩm mẫu: đọc xuyên suốt từ HTTP đến lần xử lý worker

**Đầu vào:** sáu span, năm log và bảy dòng metric cố định ở mục 4 cho `job-demo-01`, không thêm bằng chứng bên ngoài. **Sản phẩm đầu ra hoàn chỉnh:** sơ đồ tương quan ở mục 4.2, bảng độ trễ ở mục 5.2, đối chiếu mẫu số ở mục 5.4 và bản kết luận bàn giao ở mục 5.5. Đây là hồ sơ phân tích trên giấy, không phải mã instrumentation hay yêu cầu chạy ứng dụng Python.

### 5.1. Bắt đầu từ câu hỏi nghiệp vụ

Câu hỏi là: “Báo cáo đã hoàn tất chưa, và thời gian quan sát được nằm ở đâu?” Không bắt đầu bằng việc đếm mọi dòng `ERROR` vì một lỗi có thể được ghi tại nhiều tầng.

Với `job-demo-01`, log tiếp nhận và log bắt đầu worker cùng mang job ID; message ID khớp ở phía enqueue và xử lý. Trace TW còn có link `W1 → TA/A3`. Ba mối nối này nhất quán trong fixture. Chỉ có trùng thời gian gần nhau thì chưa đủ để nối hai request.

Đi theo dữ liệu:

1. A1 nhận HTTP ở 0 và kết thúc ở 45 với `202`.
2. A2 ghi yêu cầu trong khoảng 5–12; A3 gửi message trong khoảng 18–24.
3. Log ở 23 xác định mốc message sẵn sàng theo hợp đồng fixture.
4. W1 bắt đầu lúc 250, đọc dữ liệu qua W2 rồi gặp lỗi ở W3.
5. Log ở 840 ghi nhận attempt 1 thất bại; W1 kết thúc ở 850.

**Kết luận hiện có:** API tiếp nhận được yêu cầu, worker đã xử lý attempt 1 và attempt ấy báo thất bại do timeout tại lời gọi cập nhật. Fixture không có bằng chứng báo cáo đã hoàn tất.

### 5.2. Tách các loại độ trễ

| Đại lượng | Phép tính từ fixture | Kết quả | Ý nghĩa |
| --- | --- | ---: | --- |
| Thời gian span HTTP | `45 - 0` | 45 ms | Thời gian A1, không gồm worker |
| Chờ trước xử lý theo hợp đồng fixture | `250 - 23` | 227 ms | Từ message sẵn sàng đến W1 bắt đầu |
| Thời gian xử lý attempt | `850 - 250` | 600 ms | Toàn bộ W1 |
| Lời gọi UPDATE phía client | `820 - 320` | 500 ms | Thời gian W3, kết thúc lỗi |
| Từ enqueue đến kết thúc attempt | `850 - 23` | 827 ms | Gồm chờ và xử lý attempt |
| Từ HTTP bắt đầu đến attempt kết thúc | `850 - 0` | 850 ms | Khoảng quan sát của luồng này, không phải thời gian tạo báo cáo thành công |

Kiểm tra tính nhất quán: `227 + 600 = 827` ms, đúng bằng khoảng enqueue → kết thúc attempt. Histogram lần lượt ghi `0.045`, `0.600`, `0.227` giây, khớp khi chia số ms cho 1000.

Không cộng `45 + 227 + 600` để gọi là thời gian toàn luồng. Khoảng chờ đã bắt đầu ở 23, trong khi HTTP còn tiếp tục đến 45, nên hai phần chồng lên nhau 22 ms. Ngoài ra, message sẵn sàng lúc 23 trước khi span gửi A3 kết thúc ở 24; dùng `250 - 24` sẽ không còn là định nghĩa chờ đã cho.

### 5.3. Khoanh vùng đoạn đáng chú ý, chưa vội kết luận nguyên nhân gốc

W3 kéo dài 500 ms trong W1 dài 600 ms:

```text
Tỷ phần thời gian W3 trong W1 = 500 / 600 × 100 ≈ 83,3%
```

Với hai span con W2 và W3 không chồng lấn, tổng thời gian của chúng là `20 + 500 = 520` ms. Còn `600 - 520 = 80` ms nằm ngoài hai DB span: 10 ms trước W2, 40 ms giữa W2 và W3, 30 ms sau W3. Không có span chi tiết cho 80 ms ấy; không gọi tất cả là thời gian CPU xử lý báo cáo.

W3 là đoạn lời gọi con dài nhất được quan sát và báo timeout. Đây là căn cứ để **ưu tiên xem xét đường cập nhật dữ liệu**, không phải bằng chứng “PostgreSQL đã dùng CPU 500 ms” hoặc “chắc chắn thiếu index”. Fixture không có số liệu CPU, lock, kế hoạch truy vấn, pool hay thời gian xử lý bên trong DB server. Các khả năng ấy chỉ là giả thuyết, không được ghi thành chẩn đoán đã xác nhận.

Một timeout phía client cũng chưa đủ để biết thao tác đã commit, rollback hay kết quả đến muộn. Trong báo cáo phân tích, trạng thái bền vững sau W3 phải ghi **chưa xác định từ fixture**. Không đề xuất tự động chạy lại một thao tác ghi chỉ dựa vào log này.

### 5.4. Đọc metric mà không đổi mẫu số

Vì fixture đầy đủ và chỉ có một request, tỷ lệ HTTP `5xx` trong cửa sổ là `0/1 = 0%`. Vì chỉ có một attempt và attempt ấy thất bại, tỷ lệ attempt thất bại là `1/1 = 100%`. Hai tỷ lệ mô tả hai giai đoạn khác nhau, không mâu thuẫn.

Metric thao tác ghi có hai lượt: một `success`, một `timeout`. Tỷ lệ timeout của **lượt ghi** là `1/(1+1) = 50%`. Không lấy mẫu số ba DB span vì `SELECT` không thuộc metric đã định nghĩa. Cũng không gọi 50% là tỷ lệ job lỗi.

`sum/count` cho histogram thời gian worker là `0.600/1 = 0.600` giây. Đây chỉ là trung bình của một số đo. Không đủ để kết luận p95, xu hướng, độ ổn định hay mức độ phổ biến của lỗi trong ứng dụng thật.

### 5.5. Bản kết luận ngắn có thể bàn giao

> Trong cửa sổ giả định `[0,1000)` ms, API trả `202` sau 45 ms cho `job-demo-01`. Worker bắt đầu sau mốc enqueue 227 ms và attempt 1 kéo dài 600 ms rồi báo thất bại. Span UPDATE phía client dài 500 ms, chiếm khoảng 83,3% thời gian attempt, kết thúc với TimeoutError. Trace worker liên kết đến span gửi message của API. Chưa có bằng chứng hoàn tất báo cáo hoặc trạng thái commit cuối cùng của cập nhật. Dữ liệu này chỉ xác nhận trường hợp trong fixture, chưa cho biết nguyên nhân timeout hay tỷ lệ lỗi ngoài cửa sổ.

Đoạn kết luận tốt giữ cả **bằng chứng**, **phạm vi** và **giới hạn**. Không thay “chưa có bằng chứng hoàn tất” bằng “đã mất dữ liệu”.

### 5.6. Phân tích thiết kế và nhánh ngoại lệ

Ba lựa chọn làm hồ sơ mẫu có thể kiểm chứng được:

1. **Giữ hai trace và ghi link tường minh:** cách này bảo toàn mô hình bất đồng bộ của fixture; gộp TW vào TA sẽ làm sai dữ kiện parent dù các bước cùng thuộc một job.
2. **Tách bảng thời gian khỏi bảng tỷ lệ:** mỗi khoảng thời gian có hai mốc và đơn vị; mỗi tỷ lệ có định nghĩa mẫu số. Nhờ vậy, người đọc phát hiện được cả chồng lấn 22 ms lẫn việc SELECT không nằm trong metric lượt ghi.
3. **Giữ trạng thái nghiệp vụ riêng với trạng thái telemetry:** HTTP `202`, span W1 `ERROR` và kết quả commit chưa rõ cùng tồn tại hợp lệ. Bản bàn giao không biến một tín hiệu kỹ thuật thành kết luận nghiệp vụ vượt bằng chứng.

**Nhánh ngoại lệ đã có trong kịch bản:** lời gọi UPDATE kết thúc với timeout. Hồ sơ ghi nhận attempt thất bại và đánh dấu kết quả bền vững là “chưa xác định từ fixture”, thay vì đi theo nhánh hoàn tất báo cáo. Thông tin còn thiếu là bằng chứng trạng thái cuối của job và kết quả giao dịch; bài này chỉ liệt kê khoảng trống ấy, không yêu cầu truy cập dữ liệu thật, chạy lại thao tác ghi hoặc bổ sung phép đo.

## 6. Quyết định thiết kế quan sát cho đồ án

### 6.1. Chọn ranh giới thay vì tạo span cho mọi hàm

Bản thiết kế trên giấy nên đặt tên rõ các ranh giới: nhận HTTP, gửi message, xử lý một attempt, gọi dữ liệu. Log tại các chuyển trạng thái quan trọng, metric có định nghĩa đếm cụ thể, span có thời gian cho thao tác. Một vòng lặp nội bộ không tự cần một span cho từng phần tử.

Trong ngữ cảnh Python, API và worker là hai nơi phát telemetry khác nhau. Bản thiết kế phải chỉ ra context của message đi đâu và log nào gắn context của span xử lý. Bài học không giả định chỉ thêm một import là đủ nối mọi framework web, thư viện queue và DB driver.

Một lần thử lại, nếu được mô tả ở tài liệu thiết kế khác, phải có attempt riêng; job ID dùng nối nghiệp vụ, span ID dùng phân biệt lần thực thi. Fixture này không chứa retry, vì vậy không vẽ thêm span hoặc số lần thử giả để giải thích lỗi.

### 6.2. Không dùng ID riêng lẻ làm nhãn metric

Đối với đồ án này, chọn tập giá trị hữu hạn cho các chiều metric: route mẫu, loại job, queue được biết trước và outcome. Giữ `app.job_id`, `app.message_id`, `trace_id` trong dữ liệu chi tiết cần tương quan, không đưa chúng vào nhãn đếm theo từng request.

Ví dụ, nếu một metric được chia theo 3 route và 2 outcome, tối đa có 6 tổ hợp trong mô hình ấy. Thêm 1000 job ID riêng có thể tạo tới 6000 tổ hợp nếu mọi tổ hợp đều xảy ra. Con số minh họa này là phép tính thiết kế, không phải số liệu mới của fixture.

Cardinality là số tổ hợp thuộc tính riêng biệt; nhiều tổ hợp làm tăng chi phí lưu trạng thái tổng hợp. Đây là lý do cần tránh URL thô và ID người dùng làm chiều metric. [OpenTelemetry: Cardinality](https://opentelemetry.io/docs/concepts/signals/metrics/#cardinality-limits)

### 6.3. Tối thiểu hóa dữ liệu và che thông tin nhạy cảm

OpenTelemetry không tự hiểu mọi trường nào là nhạy cảm với nghiệp vụ của nhóm. Nguyên tắc nền là chỉ thu thập thông tin cần thiết và rà soát cả dữ liệu do thư viện tạo ra. [OpenTelemetry: Handling sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/)

Quy ước dành riêng cho đồ án ReportLab:

| Dữ liệu có thể xuất hiện trong ứng dụng | Cách biểu diễn trong tài liệu quan sát này |
| --- | --- |
| Authorization, cookie, mật khẩu, DSN chứa thông tin đăng nhập | Không thu thập, không ghi mẫu giá trị |
| Email, số điện thoại, nội dung báo cáo | Không đưa vào log, span, metric hoặc fixture |
| URL với query string hoặc mã định danh riêng | Dùng route mẫu; ở đây là `/reports` |
| SQL với literal hoặc bind parameter | Chỉ giữ tên thao tác và bảng mẫu như `UPDATE report_jobs` |
| Lỗi có thông báo chứa dữ liệu đầu vào | Giữ nhóm lỗi `TimeoutError`, bỏ thông điệp thô và biến cục bộ |
| Job/message dùng tương quan | Chỉ dùng ID giả `job-demo-01`, `msg-demo-01` trong bài |

Che dữ liệu nghĩa là bỏ trường hoặc thay phần nhạy cảm bằng ký hiệu như `[REDACTED]` **trước khi** lưu/chia sẻ bản phân tích. Không tạo bí mật giả trông như khóa thật để minh họa. Không coi băm một email là tự động loại hết rủi ro nhận diện.

Baggage có thể được truyền tiếp đến dịch vụ khác; nó không phải kho bí mật và không có bảo đảm toàn vẹn sẵn có. Không dùng baggage để mang thông tin đăng nhập hoặc quyết định quyền truy cập. Fixture không cần baggage. [OpenTelemetry: Baggage security](https://opentelemetry.io/docs/concepts/signals/baggage/#baggage-security-considerations)

### 6.4. Biết khi nào dữ liệu chưa đủ

Trong hệ thống thật, sampling có thể giữ một phần trace thay vì toàn bộ. Không được lấy số trace lỗi nhìn thấy chia cho tổng trace nhìn thấy rồi mặc nhiên xem đó là tỷ lệ lỗi toàn hệ thống. Metric có định nghĩa và độ bao phủ thích hợp mới cung cấp mẫu số để đánh giá phạm vi. [OpenTelemetry: Sampling](https://opentelemetry.io/docs/concepts/sampling/)

Các giới hạn cần ghi vào phần phân tích đồ án:

- **Thiếu span không đồng nghĩa không chạy:** có thể thiếu tương quan hoặc thiếu thu thập; chỉ fixture này mới bảo đảm đủ sáu span.
- **Log không phải sổ cái nghiệp vụ:** log attempt thất bại không xác nhận trạng thái bền vững cuối cùng của job.
- **Đồng hồ khác nhau:** phép trừ hai timestamp ở hai process có thể sai nếu lệch đồng hồ. Fixture đã loại yếu tố này bằng giả định chung một đồng hồ.
- **Span lồng nhau:** cộng thời gian cha với con sẽ đếm trùng; với span con chạy song song cũng không cộng đơn giản để ra tổng thời gian cha.
- **Một lỗi, nhiều bản ghi:** W3 và W1 đều có `ERROR`, nhưng fixture chỉ có một attempt thất bại; đếm span lỗi không bằng đếm job lỗi.
- **Thiếu bằng chứng về hạ tầng:** không có queue depth hoặc DB server metric thì không kết luận hàng đợi đầy hay DB hết kết nối.

Không cần biến mọi giới hạn thành một hành động trên hệ thống. Trong bài này, sản phẩm là nhận định và danh sách thông tin còn thiếu, không phải thao tác điều chỉnh server hay chạy thêm phép đo.

## 7. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trong bản phân tích |
| --- | --- | --- |
| Ghi “báo cáo hoàn tất” ngay khi thấy `202` | Nhầm tiếp nhận với hoàn tất; bỏ qua worker thất bại | Ghi riêng “HTTP đã tiếp nhận”, “attempt 1 thất bại”, “chưa có bằng chứng hoàn tất” |
| Tìm mỗi TA, hoặc vẽ A3 là parent của W1 | Nhầm link với parent; mất phần worker hoặc đổi sai cây span | Giữ hai cây TA/TW và cạnh link `W1 → TA/A3`; đối chiếu thêm job/message ID |
| Cộng `45 + 227 + 600` thành thời gian toàn luồng | Khoảng chờ và HTTP chồng nhau; đếm trùng 22 ms | Dùng mốc `850 - 0 = 850` ms; với enqueue → attempt kết thúc dùng `227 + 600 = 827` ms |
| Đọc histogram worker là 0,600 ms | Bỏ qua đơn vị s trong metric; sai lệch 1000 lần | Đổi `0.600 s × 1000 = 600 ms` trước khi so với W1 |
| Chia một timeout cho ba DB span, gọi đó là tỷ lệ job lỗi | Lẫn phạm vi lượt ghi, lượt đọc và attempt; mẫu số không đúng metric | Ghi rõ timeout lượt ghi `1/2 = 50%`, attempt thất bại `1/1 = 100%` trong cửa sổ đã cho |
| Kết luận “DB chạy CPU 500 ms, chắc chắn thiếu index” | Span phía client không cung cấp CPU, lock hay kế hoạch truy vấn; chẩn đoán vượt bằng chứng | Chỉ nói “lời gọi UPDATE phía client dài 500 ms và timeout”; ghi nguyên nhân gốc là chưa biết |
| Xem timeout là chắc chắn rollback rồi đề nghị ghi lại ngay | Kết quả giao dịch chưa được fixture xác nhận; có nguy cơ suy diễn hoặc tạo ghi lặp | Giữ trạng thái commit chưa xác định và nêu loại bằng chứng còn thiếu, không đề xuất thực thi lại |
| Thêm job ID vào nhãn metric hoặc chép thông báo lỗi thô vào báo cáo | Tăng số tổ hợp thuộc tính; có thể lộ dữ liệu đầu vào, bí mật hoặc thông tin cá nhân | Giữ ID giả trong log/span, dùng outcome hữu hạn cho metric; bỏ trường nhạy cảm, chỉ giữ `error.type` theo quy ước mục 6.3 |

## 8. Bài thực hành

### 8.1. Đề bài

Chỉ dùng fixture ở mục 4, không thu thập dữ liệu khác:

1. **Tương quan cơ bản.** Đầu vào là bảng sáu span ở mục 4.2. Vẽ hai cây span và chỉ rõ cạnh nào là link. Đầu ra gồm sơ đồ đủ sáu span và một câu giải thích tại sao chỉ tìm trace `TA` chưa đủ.
2. **Đọc từ một sự kiện lỗi.** Đầu vào là log `db.update_failed` ở 819 ms cùng từ điển ID và bảng span. Nêu đường quay về request ban đầu bằng ID và link nào. Đầu ra là chuỗi bước có trace/span, job, attempt và message để đối chiếu, không chỉ ghép theo thời gian.
3. **Kiểm tra khoảng thời gian.** Đầu vào là mốc bắt đầu/kết thúc của A1, A2, A3, W1, W2, W3 ở mục 4.2. Tính thời gian A2, A3, W2, W3; kiểm tra chúng nằm trong span cha tương ứng. Đầu ra là bảng bốn dòng có phép trừ, đơn vị và kết quả kiểm tra parent.
4. **Xử lý biên chồng lấn.** Đầu vào là log enqueue ở 23 ms, A1 `[0,45]`, W1 `[250,850]` và histogram ở mục 4.4. Tính chờ trước xử lý, thời gian attempt và thời gian enqueue → kết thúc attempt. Đầu ra gồm ba phép tính, đối chiếu ms/s và giải thích vì sao không cộng thêm toàn bộ 45 ms HTTP.
5. **Đối chiếu metric.** Đầu vào là bảy dòng metric, định nghĩa chỉ đếm lượt ghi và giả định cửa sổ đầy đủ ở mục 4. Tính tỷ lệ attempt thất bại và tỷ lệ timeout của lượt ghi theo metric. Đầu ra gồm hai phân số có đơn vị đếm và giải thích vì sao mẫu số khác nhau.
6. **Rà soát giới hạn kết luận.** Đầu vào là toàn bộ fixture và ba phát biểu: “báo cáo đã hoàn tất vì HTTP là 202”, “DB server chạy UPDATE đúng 500 ms”, “một span lỗi tương ứng một job lỗi”. Đầu ra là bảng ba dòng, mỗi dòng nêu phát biểu có được chứng minh không và sửa thành một câu đúng phạm vi dữ liệu.
7. **Tổng hợp bàn giao.** Đầu vào là toàn bộ fixture, độc lập với câu trả lời các bài trước. Viết kết luận tối đa sáu câu gồm điều đã xác nhận và ít nhất hai điều chưa biết. Đầu ra phải có các mốc độ trễ chính và phạm vi cửa sổ; không đề xuất chạy lại thao tác ghi hoặc truy cập hệ thống thật.
8. **Thiết kế bản chia sẻ an toàn.** Đầu vào là bộ trường tương quan ở mục 3.2 và quy ước tối thiểu hóa ở mục 6.3; không tạo thêm log. Chọn nơi phù hợp cho `app.job_id`: nhãn metric tổng hợp hay trường tương quan của log/span? Đầu ra là lựa chọn có lý do và hai loại dữ liệu cần loại bỏ khỏi telemetry của đồ án, không viết ra giá trị nhạy cảm minh họa.

### 8.2. Đáp án gợi ý

<details>
<summary>Mở đáp án tám bài thực hành</summary>

1. Cây TA là `A1 → {A2,A3}`; cây TW là `W1 → {W2,W3}`. W1 có link đến `TA/A3`, không có parent A3. Trace ID của worker là TW nên bộ lọc chỉ lấy TA sẽ bỏ qua worker.
2. Log cho biết trace TW và span W3, job `job-demo-01`, attempt 1. W3 có parent W1; W1 link đến TA/A3. Từ A3 quay lên A1, đồng thời kiểm tra message `msg-demo-01` và job ID ở hai phía.
3. Bảng kiểm tra nằm trong parent dùng cả hai đầu mút, không chỉ so độ dài:

   | Span | Phép tính | Kết quả | Kiểm tra nằm trong parent |
   | --- | --- | --- | --- |
   | A2 | `12 - 5` | 7 ms | `[5,12]` nằm trong A1 `[0,45]` |
   | A3 | `24 - 18` | 6 ms | `[18,24]` nằm trong A1 `[0,45]` |
   | W2 | `280 - 260` | 20 ms | `[260,280]` nằm trong W1 `[250,850]` |
   | W3 | `820 - 320` | 500 ms | `[320,820]` nằm trong W1 `[250,850]` |

   W1 liên kết bằng link, không cần nằm trong thời gian A3.
4. Chờ là `250 - 23 = 227` ms = 0.227 s; attempt là `850 - 250 = 600` ms = 0.600 s; enqueue → kết thúc attempt là `850 - 23 = 827` ms = 0.827 s. Hai histogram chờ/worker khớp; HTTP `45 - 0 = 45` ms = 0.045 s cũng khớp. HTTP và khoảng chờ chồng nhau từ 23 đến 45, nên cộng thẳng sẽ đếm trùng 22 ms.
5. Attempt thất bại `1/1 = 100%`. Timeout lượt ghi `1/2 = 50%`. Metric lượt ghi không đếm SELECT; mẫu số của attempt là attempt, không phải DB operation.
6. Cả ba đều không được fixture chứng minh. Câu sửa tương ứng: “HTTP đã tiếp nhận, chưa có bằng chứng báo cáo hoàn tất”; “W3 đo lời gọi UPDATE phía client dài 500 ms rồi timeout”; “W3 và W1 đều báo lỗi nhưng fixture chỉ có một attempt thất bại”. HTTP chỉ tiếp nhận; W3 không đo riêng DB server; lỗi có thể xuất hiện ở nhiều span của cùng attempt.
7. Kết luận đạt yêu cầu khi có HTTP 45 ms, chờ 227 ms, attempt 600 ms, UPDATE 500 ms và giới hạn phạm vi. Những điều chưa biết hợp lệ: kết quả commit cuối cùng, nguyên nhân timeout, tình trạng ngoài cửa sổ hoặc phân bố độ trễ thực tế. Ví dụ bốn câu: “Trong cửa sổ tổng hợp `[0,1000)` ms, API trả `202` cho `job-demo-01` sau 45 ms. Theo link từ W1 đến TA/A3 và các ID khớp, worker bắt đầu sau enqueue 227 ms, chạy attempt 1 trong 600 ms rồi báo thất bại. Lời gọi UPDATE phía client dài 500 ms, kết thúc với TimeoutError. Chưa xác định kết quả commit cuối cùng hay nguyên nhân timeout; fixture không chứng minh báo cáo hoàn tất hoặc tình trạng ngoài cửa sổ.” Cách viết này giữ kết luận riêng khỏi giả thuyết, không biến khoảng trống thành yêu cầu hành động.
8. Job ID thuộc log/span chi tiết trong thiết kế này, không thuộc nhãn metric tổng hợp vì mỗi ID riêng có thể làm tăng số tổ hợp thuộc tính. Ví dụ cần loại bỏ: token xác thực và nội dung báo cáo; SQL chứa giá trị thật cũng không được đưa vào fixture. Giữ nhóm lỗi và tên thao tác thay cho nội dung thô vẫn đủ hỗ trợ phân tích trong phạm vi bài.

</details>

Sản phẩm nộp cho phần đồ án là sơ đồ tương quan, bảng tính có đơn vị và kết luận ngắn. Tất cả phải truy ngược được về fixture; không cần ảnh dashboard, kết quả chạy chương trình hay dữ liệu bên ngoài.

## 9. Câu hỏi tự kiểm tra

1. `UNSET` trong bảng span có đồng nghĩa với “không có span” hay với việc đã đặt `OK` không?
2. Vì sao không dùng mốc log `http.accepted` ở 44 ms thay cho mốc kết thúc span HTTP ở 45 ms khi báo cáo độ trễ A1?
3. Nếu đọc một counter tích lũy từ lúc process khởi động, có thể mặc nhiên dùng giá trị đó như delta trong cửa sổ hiện tại không?
4. Bảng histogram chỉ có `count` và `sum` cho phép báo cáo đại lượng nào trực tiếp? Vì sao không dùng chúng để khẳng định p95 của ứng dụng?
5. Vì sao giả định “fixture đủ sáu span, không lấy mẫu” không cho phép kết luận rằng một hệ thống thật không chạy thao tác khi ta không thấy span?
6. Có thể dùng baggage để quyết định quyền truy cập hoặc mang thông tin đăng nhập không? Nêu rủi ro khác nhau của hai việc này.

<details>
<summary>Mở đáp án sáu câu tự kiểm tra</summary>

1. Không. `UNSET` là trạng thái của một span hiện diện nhưng chưa được đặt thành `OK` hay `ERROR`; nó không chứng minh kết quả nghiệp vụ cuối cùng. Bảng vẫn có đủ dòng span theo giả định fixture.
2. Log mô tả một sự kiện trong A1, còn thời lượng span dùng hai mốc bắt đầu/kết thúc của A1. Hai mốc kết thúc khác nhau 1 ms nên thay mốc sẽ đổi đại lượng đang đo, từ thời lượng span sang khoảng tới sự kiện log.
3. Không. Counter tích lũy bao gồm các cửa sổ trước; cần biết giá trị thay đổi trong đúng khoảng và cách xử lý reset mới diễn giải được delta. Fixture đã cho delta sẵn nên không cần suy ra từ counter tích lũy.
4. Có thể tính trung bình bằng `sum/count` khi `count > 0`, ở đây là 0.600 s cho worker. Không có bucket, phân vị hay phân bố đủ để mô tả p95 của ứng dụng; một mẫu trong fixture không đại diện cho độ trễ thực tế ngoài cửa sổ.
5. Bảo đảm đầy đủ chỉ là điều kiện cục bộ của fixture. Hệ thống khác có thể sampling, làm rơi telemetry hoặc thiếu tương quan nên “không thấy span” chưa chứng minh “không chạy”. Phải giữ giới hạn này thay vì chuyển giả định bài học thành bảo đảm vận hành.
6. Không dùng cho cả hai việc. Baggage không có kiểm tra toàn vẹn sẵn có nên không đáng tin làm căn cứ cấp quyền; các giá trị có thể truyền tiếp qua dịch vụ nên thông tin đăng nhập có thể lộ. Fixture không cần baggage và không bổ sung mẫu bí mật.

</details>

## 10. Checklist nghiệm thu

- [ ] Sản phẩm chỉ dùng fixture tổng hợp `[0,1000)` ms; không yêu cầu server, request mạng, DB thật, cài đặt, runtime, kiểm thử hay triển khai.
- [ ] Sơ đồ có đủ A1–A3, W1–W3; phân biệt hai trace, bốn cạnh parent và link `W1 → TA/A3`.
- [ ] Chuỗi log → span → request ghi đúng job/message ID và attempt 1, không nối chỉ vì gần timestamp.
- [ ] Bảng độ trễ nêu hai mốc, đơn vị và chồng lấn 22 ms; không cộng thời gian cha với con hoặc cộng toàn bộ HTTP vào khoảng chờ.
- [ ] Đối chiếu được 45/600/227 ms với 0.045/0.600/0.227 s trong histogram, không suy ra p95 từ dữ liệu thiếu phân bố.
- [ ] Hai tỷ lệ 100% attempt thất bại và 50% timeout lượt ghi có mẫu số, định nghĩa đếm và cửa sổ rõ ràng; SELECT không bị thêm vào metric lượt ghi.
- [ ] Kết luận tách tiếp nhận HTTP, kết quả attempt và hoàn tất nghiệp vụ; timeout không bị đổi thành bằng chứng rollback, commit hay mất dữ liệu.
- [ ] Phần giới hạn nêu chưa biết nguyên nhân gốc và trạng thái bền vững cuối cùng; không gán 500 ms cho CPU DB hay 80 ms còn lại cho CPU Python.
- [ ] Trường tương quan dùng ID giả; nhãn metric có tập giá trị hữu hạn; không đưa Authorization, cookie, dữ liệu cá nhân, SQL literal hay thông báo lỗi thô vào bản chia sẻ.
- [ ] Có sơ đồ, bảng tính và bản kết luận ngắn truy được về fixture; ghi giả định đồng hồ chung, độ bao phủ đầy đủ và không suy rộng ngoài cửa sổ.

## 11. Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ khái niệm và quy ước; số liệu ReportLab là dữ liệu giả do bài học định nghĩa, không phải số đo từ các nguồn:

- [OpenTelemetry: Traces](https://opentelemetry.io/docs/concepts/signals/traces/) và [Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/): span, context, ID và liên kết.
- [Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/) và [Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): tương quan qua ranh giới và trường log.
- [Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/): instrument, tổng hợp và cardinality.
- [HTTP spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/), [Messaging spans](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/), [Database client spans](https://opentelemetry.io/docs/specs/semconv/db/database-spans/): cách đọc các thuộc tính theo miền.
- [Handling sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/), [Baggage](https://opentelemetry.io/docs/concepts/signals/baggage/) và [Sampling](https://opentelemetry.io/docs/concepts/sampling/): giới hạn dữ liệu và giới hạn suy luận.
