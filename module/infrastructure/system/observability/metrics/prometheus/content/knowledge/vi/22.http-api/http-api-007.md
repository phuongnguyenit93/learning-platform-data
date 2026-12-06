# Xử lý warnings, infos, giới hạn mẫu và thời gian chờ của truy vấn

Một client gọi HTTP API của Prometheus nhận mã **HTTP 200**, trường `status="success"` và vài chuỗi thời gian. Dashboard vẫn có thể thiếu một số series. Vì sao? Có trường hợp biểu thức bỏ qua mẫu native histogram không tương thích và trả **`warnings` hoặc `infos`** cùng dữ liệu tính được. Cũng có trường hợp người gọi đã đặt `limit=10`, nên API chỉ trả tối đa mười series trong khi query vẫn phải xử lý lượng dữ liệu rất lớn. Một trường hợp khác, backend trả **503 timeout**, nhưng trình duyệt chỉ hiện thông báo “No data”, khiến người vận hành lầm tưởng mọi giá trị bằng 0.

Bài thuộc chương **HTTP API** của module `OBSERVABILITY_METRICS_PROMETHEUS`, tập trung thiết kế và vận hành những truy vấn PromQL đi qua HTTP API khi có **cảnh báo không chặn thực thi**, **ghi chú mức thông tin**, **ngân sách samples** và **nhiều lớp thời gian chờ**. Những kiến thức này kết nối việc scrape, service discovery, relabeling, TSDB, native histogram, recording/alerting rules, Grafana và bài toán cardinality với cách ứng dụng thực sự đọc dữ liệu từ Prometheus.

**Nguyên tắc xuyên suốt:** HTTP 200 không tự bảo đảm mọi kết quả đều đầy đủ/nguyên vẹn về ý nghĩa; `limit` không phải công cụ bảo vệ tài nguyên truy vấn; và HTTP timeout không phải một giá trị metric. Muốn xử lý đúng phải đọc **cả mã HTTP, JSON envelope, `warnings`, `infos`, loại dữ liệu và thông tin phạm vi truy vấn**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc JSON envelope của Prometheus HTTP API, phân biệt `status`, `data`, `errorType`/`error`, `warnings` và `infos`.
2. Hiểu vì sao kết quả `success` có thể kèm **warn-level hoặc info-level annotations**, nhất là với native histograms.
3. Gọi đúng `/api/v1/query` (instant) và `/api/v1/query_range` (range), truyền tham số qua GET hoặc POST form-encoded.
4. Phân biệt `limit=<n>` (giới hạn **series kết quả**) với giới hạn **samples trong bộ nhớ khi thực thi** và giới hạn **samples đọc**, khi tính năng tương ứng được bật.
5. Giải thích tác động của `start`, `end`, `step`, `timeout`, `stats` và `lookback_delta` đến kết quả, hiệu năng và chẩn đoán.
6. Phân biệt timeout ở **Prometheus engine**, request/client, reverse proxy và Grafana; không xử lý timeout như empty vector.
7. Xây client có kiểm tra lỗi và lưu warnings/infos, không bỏ qua annotation khi HTTP 200.
8. Tối ưu truy vấn theo cardinality, range, resolution, nhãn, subqueries và recording rules trước khi nâng giới hạn server.
9. Kiểm tra trường hợp thực tế: NaN/Inf, no data, native histogram mixed samples, output bị giới hạn, query quá đắt, deadline hết hạn.
10. Thiết kế checklist để API consumer và dashboard vận hành an toàn.

## 2. Tổng quan HTTP API: hai endpoint PromQL quan trọng nhất

Prometheus Server cung cấp HTTP API ổn định dưới tiền tố `/api/v1`. Với biểu thức PromQL, hai endpoint trọng tâm là:

| Endpoint | Ý nghĩa | Tham số nền tảng | Kiểu dữ liệu kết quả thường gặp |
|---|---|---|---|
| `GET/POST /api/v1/query` | Đánh giá biểu thức **tại một thời điểm** | `query`, `time` (không bắt buộc), `timeout`, `limit` | `vector`, `scalar`, đôi khi `matrix`/`string` tùy biểu thức |
| `GET/POST /api/v1/query_range` | Đánh giá biểu thức lặp theo các bước thời gian | `query`, `start`, `end`, `step`, `timeout`, `limit` | Thường là `matrix` chứa series với nhiều points |

Để hiểu dữ liệu:

- **Instant query** với `query=up` đọc một giá trị gần thời điểm đánh giá cho **mỗi series còn phù hợp**. Đây không phải mặc định “chỉ trả một series”.
- **Range query** với `query=up` đánh giá biểu thức tại **nhiều timestamps từ `start` đến `end`**, rồi trả các điểm theo từng series.
- **Range selector bên trong PromQL** như `rate(http_requests_total[5m])` không đồng nghĩa endpoint `query_range`; chúng là **hai cấp thời gian khác nhau**.
- Cả hai endpoints nhận tham số `timeout` và `limit`, nhưng `limit` không phải tổng số sample points của cả response.

### 2.1. Luồng một truy vấn

```mermaid
flowchart TD
    A["Client / Grafana / script"] --> B["HTTP API /api/v1/query(_range)"]
    B --> P["Kiểm tra tham số và deadline"]
    P --> Q["PromQL engine: chọn series / đọc TSDB / tính toán"]
    Q --> R{"Query thực thi hoàn tất?"}
    R -->|"Lỗi hoặc timeout"| E["HTTP non-2xx + status=error"]
    R -->|"Thành công"| S["HTTP 2xx + status=success + data"]
    S --> N{"Có annotations?"}
    N -->|"Có"| W["warnings / infos cùng kết quả"]
    N -->|"Không"| D["Kết quả thông thường"]
    W --> C["Client ghi log, đánh giá độ tin cậy"]
    D --> C
```

**Không có tầng “query success ⇒ không thể mất dữ liệu”.** Một phép toán có thể bỏ các phần tử không hợp lệ, trong khi phần kết quả còn lại vẫn hợp lệ; việc đó có thể xuất hiện ở annotations chứ không phải hard error.

## 3. JSON envelope: đọc đủ trường, không chỉ `data.result`

Một HTTP response thành công có dạng khái niệm:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"__name__": "up", "job": "api", "instance": "api-1"},
        "value": [1760000000.0, "1"]
      }
    ]
  },
  "warnings": ["Ví dụ minh họa: một phần dữ liệu đầu vào có vấn đề"],
  "infos": ["Ví dụ minh họa: một số histogram samples đã bị bỏ qua"]
}
```

Đây là **payload minh họa cấu trúc**; các chuỗi cảnh báo tiếng Việt chỉ dùng để diễn giải. Prometheus thật trả nội dung annotations theo bộ máy PromQL và phiên bản, thường bằng tiếng Anh. Các trường `warnings`/`infos` **chỉ có mặt khi phát sinh annotations**, không phải lúc nào cũng là mảng rỗng.

| Trường | Có khi nào? | Cách xử lý |
|---|---|---|
| `status` | Trong JSON envelope API thông thường | Chấp nhận `success` hoặc phân nhánh `error`; **đối chiếu cả HTTP status** |
| `data` | Thành công; đôi khi cũng có thông tin bổ sung khi lỗi | Với query, đọc `resultType` và `result`; không ép mọi kết quả thành vector |
| `warnings` | Khi có warn-level annotations | Ghi lại, gắn query/timestamp; quyết định **có cần từ chối kết quả** theo nghiệp vụ |
| `infos` | Khi có info-level annotations | Không tự coi là lỗi nặng, nhưng **không bỏ qua** khi giải thích các series bị lược |
| `errorType` | Khi `status="error"` | Phân loại lỗi, ví dụ dữ liệu tham số sai, timeout hoặc không thể thực thi |
| `error` | Khi `status="error"` | Thông báo chi tiết, phục vụ debug/log; không hiển thị secrets nhạy cảm |

**Hai cấp trạng thái khác nhau:** HTTP status code thuộc giao thức; `status` trong JSON là kết quả API. Một client an toàn kiểm tra **cả hai**. Một reverse proxy có thể trả HTML `502`/`504` thay vì JSON, nên không được giả định mọi lỗi HTTP đều parse được theo schema của Prometheus.

### 3.1. Mẫu JSON không có annotations

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"job": "api"},
        "value": [1760000000, "42"]
      }
    ]
  }
}
```

Trong trường hợp này `warnings` và `infos` không xuất hiện. Client không được báo lỗi chỉ vì không tìm thấy hai keys ấy; dùng giá trị mặc định `[]` khi chúng vắng.

### 3.2. JSON lỗi truy vấn

```json
{
  "status": "error",
  "errorType": "timeout",
  "error": "Ví dụ minh họa: query timed out"
}
```

Thông thường timeout do Prometheus engine dẫn đến HTTP **503** với envelope dạng lỗi. Nhưng tên, chuỗi `error` và status từ các proxies có thể thay đổi; **không mã hóa xử lý lỗi chỉ dựa trên một exact error message**.

## 4. HTTP status khác với “có dữ liệu hay không”

Prometheus tài liệu hóa các nhóm thường gặp cho request đã đi tới API handler:

| HTTP status | Ý nghĩa thường gặp | Ví dụ |
|---|---|---|
| `2xx` | Request thực thi xong | Có `data`, có thể kèm `warnings` và `infos` |
| `400 Bad Request` | Tham số thiếu/sai | Thiếu `query`, `step` không hợp lệ, `timeout` sai định dạng |
| `422 Unprocessable Entity` | Biểu thức không thể thực thi | Lỗi đánh giá/kiểu dữ liệu hoặc giới hạn thực thi tùy trường hợp |
| `503 Service Unavailable` | Query timeout hoặc bị hủy/abort | Vượt deadline đánh giá hoặc truy vấn bị dừng |
| `401/403` | Tầng auth/reverse proxy từ chối | Thiếu token, quyền sai |
| `429` / `502/504` | Thường từ gateway/proxy/adapter trước backend | Rate limiting, upstream unavailable, gateway timeout |

**Mã 429, 502 hoặc 504 không phải cam kết của chính Prometheus query handler**, nhưng có thể xuất hiện trên đường tới nó. Vì vậy debug cần xác định **tầng nào** trả response.

### 4.1. Empty vector trên HTTP 200

```json
{
  "status": "success",
  "data": {"resultType": "vector", "result": []}
}
```

Đây là một **query thành công với kết quả rỗng**, khác `503 timeout` và khác sample giá trị 0:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {"metric": {"job": "api"}, "value": [1760000000, "0"]}
    ]
  }
}
```

Giá trị sample trong response Prometheus là **chuỗi** (`"0"`, `"1"`, `"NaN"`, `"+Inf"`, `"-Inf"`...), không phải JSON number bảo đảm hữu hạn. Client phải parse cẩn thận nếu cần làm phép tính; JSON number không biểu diễn chính xác các giá trị không hữu hạn.

## 5. Hai mẫu gọi nhanh bằng curl: GET và POST

Trong lab có Prometheus tại `http://127.0.0.1:9090`, thử instant query:

```bash
curl --fail-with-body --silent --show-error \
  --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (up)' \
  --data-urlencode 'timeout=15s' \
  --data-urlencode 'limit=100'
```

`curl --fail-with-body` là cờ của các phiên bản curl tương đối mới; nếu máy chỉ có curl cũ, có thể dùng `--fail` và một cơ chế khác để giữ/đọc error body. Trên Windows PowerShell, sử dụng `curl.exe` nếu `curl` là alias khác công cụ mong muốn.

Với PromQL dài, có thể dùng **POST form-encoded** để tránh URL quá dài:

```bash
curl --silent --show-error \
  --request POST \
  'http://127.0.0.1:9090/api/v1/query' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total[5m]))' \
  --data-urlencode 'timeout=15s' \
  --data-urlencode 'limit=100'
```

**Không gửi JSON body** kiểu `{"query": "..."}` rồi mặc định Prometheus sẽ hiểu cho hai query endpoints này. Dùng URL query parameters hoặc POST body `application/x-www-form-urlencoded` như tài liệu. PromQL chứa `{ }`, dấu `+`, khoảng trắng và regex phải được URL-encode đúng, nên `--data-urlencode` an toàn hơn ghép URL bằng tay.

### 5.1. Range query với các mốc cố định

```bash
curl --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T01:00:00Z' \
  --data-urlencode 'step=60s' \
  --data-urlencode 'timeout=15s' \
  --data-urlencode 'limit=100'
```

`start` và `end` là hai mốc **bao gồm cả biên**, `step` là khoảng cách giữa các lần đánh giá. API cho phép RFC3339 hoặc Unix timestamp (giây); không nhầm Unix seconds với milliseconds. Khoảng 1 giờ với step 60 giây có khoảng **61 thời điểm** đánh giá cho mỗi series nếu dữ liệu tồn tại ở mọi mốc.

Một range query trả `matrix` với `values` nhiều cặp timestamp/value, không phải một `value` duy nhất như instant vector.

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {"job": "prometheus", "instance": "prometheus:9090"},
        "values": [[1796083200, "1"], [1796083260, "1"]]
      }
    ]
  }
}
```

Payload trên rút gọn chỉ còn **hai điểm minh họa**, không phải output đầy đủ của request một giờ. Timestamp là Unix seconds, và số sample thực có thể ít hơn số mốc vì series bị thiếu/stale hoặc expression không tạo output tại một số bước.

## 6. Warn-level annotations: thành công nhưng cần đọc cảnh báo

`warnings` thường báo điều kiện mà PromQL vẫn có thể cung cấp **một phần kết quả**, trong khi một số phép tính/phần tử không thể xử lý bình thường. Chúng có thể xuất hiện khi:

- Một phép toán với **native histogram** gặp pha trộn float và histogram không hợp lệ, khiến **một hoặc nhiều output elements bị lược**.
- Có histogram bucket layouts không tương thích, một nhóm bị loại khỏi aggregation.
- Một hàm cần Counter histogram nhưng nhận gauge histogram (hoặc ngược lại), cho kết quả có cảnh báo về flavor; mức độ cụ thể tùy toán tử/phiên bản.
- Một backend hoặc API chức năng phụ có kết quả bị thiếu/không đầy đủ mà vẫn cung cấp dữ liệu xử lý được.

**Không nên khẳng định mọi `warnings` đều cùng mức nghiêm trọng**, nhưng cũng không nên bỏ qua chúng chỉ vì `status="success"`. Điều quan trọng là cảnh báo có thể chỉ ra **một phần tử bị lược khỏi vector**, nên một tỷ lệ/SLO có thể trở nên thiên lệch.

### 6.1. Ví dụ native histogram trộn với float

Giả sử một metric `http_request_duration_seconds` từng xuất sample dạng float ở phiên bản ứng dụng cũ, sau rollout chuyển sang native histogram. Trong một range vector kéo dài qua thời gian chuyển đổi:

```promql
rate(http_request_duration_seconds{job="api"}[30m])
```

Nếu **cùng một series** chứa cả float và histogram samples trong cửa sổ, `rate` có thể **bỏ kết quả của series đó** và trả **warn-level annotation**. Những series khác không gặp vấn đề vẫn xuất hiện.

**Bẫy:** dashboard p95 sau:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[30m])
  )
)
```

có thể thiếu observations từ một số replicas trong thời điểm chuyển đổi. Nếu client bỏ `warnings`, người vận hành có thể tin rằng p95 đã gộp đủ tất cả request dù một phần phân phối đã bị bỏ.

**Cách xử lý:** kiểm tra kiểu mẫu thực có, thời gian rollout, khả năng tương thích schemas, giảm window tạm thời nếu đúng nghiệp vụ, hoặc triển khai metric mới/định danh mới để tránh pha trộn. Không ép Warning thành zero để “sửa” đồ thị.

## 7. Info-level annotations: tín hiệu chẩn đoán, không phải hard error

`infos` thông báo tình huống bất thường mà người dùng có thể **chủ đích tạo ra**, hoặc việc engine đã điều chỉnh/loại bỏ một số dữ liệu theo semantics của hàm. Ví dụ:

- `histogram_quantile` trên classic histogram có buckets **không đơn điệu**; engine có thể sửa một phần số liệu để nội suy rồi thêm **info-level annotation**.
- Một toán tử aggregation như `stddev` hoặc `stdvar` nhìn thấy native histogram samples nhưng chỉ xử lý các float samples, nên histogram bị **bỏ qua** kèm annotation mức info.
- Một số hàm `_over_time` khi gặp dữ liệu trộn float/hist trong cùng series có thể bỏ qua phần histogram hoặc loại hẳn series tùy loại hàm, với mức info/warn tương ứng.

Ví dụ về biểu thức nhận info trong tình huống input thật bất thường:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

Nếu classic bucket counts không duy trì tính tích lũy theo `le`, Prometheus có thể sửa giá trị để bảo đảm monotonicity và thêm thông tin tương tự `input to histogram_quantile needed to be fixed for monotonicity`. Đây là lý do điều tra **chất lượng dữ liệu histogram**, không phải cứ có kết quả p95 số học là bỏ qua.

### 7.1. Infos khác metric `*_info` hoặc hàm `info()`

`infos` trong JSON envelope là **mảng annotations từ API execution**. Nó không phải Prometheus metric có suffix `_info` (ví dụ `target_info`), cũng không đồng nghĩa hàm PromQL thử nghiệm `info()`.

Ba khái niệm có chữ “info” nhưng khác hoàn toàn:

| Tên | Thuộc tầng nào | Vai trò |
|---|---|---|
| `infos[]` | HTTP API response | Ghi chú về thực thi biểu thức |
| `target_info` / `build_info` | Metric trong TSDB | Chuỗi mang nhãn metadata |
| `info()` | Hàm PromQL (tùy tính năng/phiên bản) | Ghép metadata labels |

Khi client phân tích warnings/infos, chỉ đọc từ **trường gốc JSON envelope**, không tìm chuỗi metrics `info` trong `data.result`.

## 8. Xử lý annotations theo mức tác động, không dựa vào HTTP 200

Một client production có thể áp dụng chính sách phân loại:

| Tình huống | HTTP/JSON | Gợi ý xử lý |
|---|---|---|
| Thành công, không warnings/infos | `2xx` + `success` | Xử lý kết quả bình thường |
| Có `infos` không ảnh hưởng đáp án quan trọng | `2xx` + `success` | Hiển thị/log info; đánh giá mức tác động nếu dùng SLO |
| Có `warnings` trên query chỉ dùng khám phá | `2xx` + `success` | Trả dữ liệu kèm cảnh báo rõ ràng, người dùng quyết định |
| Có `warnings` làm thiếu một số series đầu vào cho SLO/billing | `2xx` + `success` | **Không tự công bố số liệu đầy đủ**; yêu cầu kiểm tra coverage/chính sách fail-closed |
| `status="error"` hoặc HTTP lỗi | Thường non-2xx | Không diễn giải `data` như kết quả thành công; log lỗi/correlation id |
| `success` nhưng `result=[]` | `2xx` + `success` | Xem là **no match/no data** theo ngữ nghĩa query, không tự gán metric = 0 |

Một UI có thể đánh dấu kết quả “**có cảnh báo**” thay vì ném exception cho tất cả `infos`. Với dashboard SLO/đánh giá chất lượng dịch vụ, yêu cầu nghiêm hơn: nếu ghi chú nói có series bị loại, cần hiển thị dữ liệu **có thể không đầy đủ** và đồng thời kiểm tra expected inventory.

### 8.1. Đừng giả định annotations liệt kê toàn bộ lỗi dữ liệu

`warnings`/`infos` phản ánh các vấn đề mà **engine/backend nhận biết và quyết định annotate**. Chúng **không** phát hiện mọi vấn đề nghiệp vụ, ví dụ:

- Target bị xóa khỏi service discovery, nên `up` và metrics liên quan vắng hẳn.
- Instrumentation chưa từng xuất series HTTP 5xx, khiến phép chia rate rỗng.
- Nhãn `environment` bị thay, khiến query gộp production/staging không đúng.
- Summary client-side p95 bị `avg` qua instances, sai về ngữ nghĩa nhưng hợp lệ toán học.
- Query bị `limit` cắt bớt series mà client không biết tổng lượng series nếu không có kiểm chứng ngoài.

Do vậy “`warnings=[]`” cũng **không phải cam kết đầy đủ coverage**. Phải kiểm tra selectors, labels, expected targets và tính đúng của SLI/SLO.

## 9. Phân biệt `warnings` với `errorType` và `resultType`

Khi xây parser JSON, nhiều lỗi đến từ việc dùng các trường có tên gần nhau:

| Trường | Giá trị thường gặp | Trả lời câu hỏi |
|---|---|---|
| `status` | `success`, `error` | Call có thực thi theo API contract không? |
| `data.resultType` | `vector`, `matrix`, `scalar`, `string` | Đọc cấu trúc `result` thế nào? |
| `errorType` | `bad_data`, `execution`, `timeout`, v.v. tùy lỗi | Tại sao call thất bại? |
| `warnings[]` | Các chuỗi warn-level | Có điều kiện bất thường không chặn call không? |
| `infos[]` | Các chuỗi info-level | Engine có ghi chú đáng quan tâm không? |

**`status="success"` không có nghĩa `data.resultType="scalar"`**, và ngược lại. Cũng không có kiểu dữ liệu `resultType="warning"`: warnings/infos nằm **ngoài** `data.result`.

### 9.1. Không giả định dữ liệu luôn là float

Một instant vector có thể chứa native histogram sample, khi đó JSON sử dụng representation histogram thích hợp (`histogram`), không nhất thiết có `value`. Với matrix cũng có `histograms` bên cạnh `values` tùy loại samples. Client chỉ đọc `sample["value"]` sẽ bỏ histogram hoặc lỗi.

Nếu mục tiêu là dashboard đường số float, hãy dùng PromQL **chuyển histogram thành đại lượng float có ý nghĩa**, ví dụ:

```promql
# Requests/s đo bởi native histogram counter, nếu metric nguồn thật sự là native.
histogram_count(
  rate(http_request_duration_seconds{job="api"}[5m])
)
```

Không coi giá trị histogram object là một số bất kỳ, và không dùng `histogram_count` để suy p95 latency: `histogram_count` trả số observations (hoặc rate observations tùy input), không phải quantile.

## 10. `limit` của query API: giới hạn số **series trả về**

Tham số:

```text
limit=10
```

trên `/api/v1/query` và `/api/v1/query_range` giới hạn **số series trong kết quả**. Theo tài liệu HTTP API:

- Với `vector`/`matrix`: cắt danh sách series kết quả tối đa `limit` phần tử.
- Với `scalar`/`string` ở instant query: `limit` **không có ý nghĩa** đối với số series.
- `limit=0` có nghĩa **không bật giới hạn trả về này**.
- Range query `limit=10` **không** có nghĩa tổng response chỉ gồm mười sample points. Có thể có **mười series, mỗi series hàng nghìn points**.

**Ví dụ:**

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up' \
  --data-urlencode 'limit=2'
```

Nếu hệ thống có 100 targets, kết quả API chỉ có tối đa hai time series `up`. Nhưng bạn **không biết hai targets còn lại ở trạng thái nào** từ response này.

### 10.1. `limit` không phải `topk`

`limit=5` giới hạn **số series xuất hiện trong response**, không cam kết chọn năm series “cao nhất”, “xấu nhất” hoặc sắp xếp có ý nghĩa. Khi muốn top 5 về CPU:

```promql
topk(
  5,
  rate(process_cpu_seconds_total{job="api"}[5m])
)
```

Và chỉ dùng `limit` như chốt an toàn kích thước response nếu cần. Khi muốn phát hiện **tất cả** targets down, không được dùng `limit=5` để kết luận chỉ có năm targets down.

### 10.2. Không phải cơ chế phân trang chuẩn

Với `/api/v1/query` và `query_range`, `limit` là **cắt bớt kết quả**, không đi kèm `offset`/cursor phân trang ổn định như một số REST APIs khác. Không giả định gọi lần một `limit=10`, lần hai `offset=10` sẽ lấy được mười series tiếp theo.

Muốn đọc nhiều nhóm an toàn, hãy **phân chia selector bằng nhãn** (ví dụ mỗi environment/namespace/job có quyền truy cập phù hợp) hoặc dùng recording rules chuẩn hóa, chứ không “phân trang” ngẫu nhiên sau khi engine đã xử lý mọi series.

### 10.3. `limit` không bảo vệ engine khỏi query quá đắt

Ví dụ query:

```promql
sum by (job) (
  rate(http_requests_total{job=~".+"}[7d])
)
```

có thể phải đọc rất nhiều samples rồi mới trả **một series cho mỗi job**. Dù đặt `limit=1`, lượng dữ liệu input cần tính vẫn lớn. `limit` có thể giảm response size/network/JSON decode, **không làm biến mất chi phí đọc và tính toán ở các tầng phía trước**.

## 11. `--query.max-samples`: giới hạn samples trong engine

Prometheus Server có flag:

```text
--query.max-samples=<number>
```

Ý nghĩa là **số sample units tối đa mà một query có thể nạp vào bộ nhớ khi thực thi**, không phải số phần tử trong `data.result`. Nếu vượt ngưỡng, query **thất bại**, thay vì chỉ trả `limit` series đầu.

Theo tài liệu CLI Prometheus hiện hành, giá trị mặc định thường là **50.000.000** sample units, nhưng phải kiểm tra `prometheus --help` hoặc `/api/v1/status/flags` của phiên bản server đang chạy; không coi đây là giá trị bất biến ở mọi release/managed Prometheus.

| Cơ chế | Cấu hình | Đang giới hạn |
|---|---|---|
| API `limit` | Per request `limit=100` | Số **series trả về** cho vector/matrix |
| Engine `max-samples` | Server `--query.max-samples` | **Peak samples in memory** của một query |
| Range `step` | Per request `step=60s` | Mật độ timestamps **đánh giá bên ngoài** |
| Selector `[5m]`, `[1h]` | Trong PromQL | Số samples đầu vào phải đọc trong range |
| Query `timeout` | Request hoặc server | Thời gian thực thi tối đa |
| `--query.max-concurrency` | Server | Số queries đồng thời được engine cho thực thi |

**Giới hạn engine không phải quota cấp dữ liệu cuối cùng.** Một biểu thức có thể tính ra một scalar nhưng vẫn cần hàng triệu samples đầu vào; query vẫn có thể vượt max-samples.

### 11.1. Khi vượt giới hạn samples, đừng chỉ tăng flag

Nếu thấy lỗi có nội dung tương tự “too many samples”:

1. Xác nhận có phải **Prometheus engine** trả lỗi, không phải proxy chặn response size.
2. Kiểm tra `query`: selector có quá rộng, range `[7d]` quá dài, step quá nhỏ hay nested subqueries không cần thiết?
3. Thu hẹp theo `job`, `environment`, `namespace`, `route` nếu phù hợp nghiệp vụ.
4. Tính `rate` cho Counter ở window hợp lý; tránh quét toàn bộ lịch sử khi chỉ cần tín hiệu 5 phút.
5. Thêm recording rules cho phép tính được sử dụng lặp lại; nắm rõ rằng chúng tạo series và storage cost.
6. Xem `stats`/ước lượng query-cost nếu server hỗ trợ.
7. **Chỉ cân nhắc tăng giới hạn** sau khi có ngân sách RAM, concurrency và benchmark workload; tăng max-samples vô điều kiện có thể gây OOM hoặc ảnh hưởng các queries khác.

## 12. Vùng dữ liệu thật sự được xử lý lớn hơn output nhìn thấy

Giả sử dashboard muốn hiển thị request rate qua 24 giờ, `step=15s`:

```text
Thời gian = 24 giờ = 86.400 giây
Step = 15 giây
Số điểm đánh giá mỗi series nếu có đủ dữ liệu = 86.400/15 + 1 = 5.761
Số series kết quả giả định = 200
Điểm đầu ra tối đa lý thuyết = 5.761 × 200 = 1.152.200
```

Đây mới là **số output points** trước khi tính chi phí đọc input cho:

```promql
rate(http_requests_total{job="api"}[5m])
```

Mỗi lần đánh giá `rate` cần đọc nhiều samples trong cửa sổ 5 phút, và các range windows chồng lấp nhau. Engine có thể tối ưu/chia sẻ dữ liệu, nên **không** lấy số points nhân thẳng số samples trong window để suy chính xác peak memory. Dù vậy, query 24 giờ với step 15 giây tốn hơn rõ rệt so với lấy step 1 phút hoặc 5 phút nếu yêu cầu dashboard không đòi độ phân giải cao.

### 12.1. Tăng `step` có thể giảm chi phí nhưng cũng đổi ý nghĩa

Nếu đổi `step=15s` thành `step=1m`:

- Số timestamps đánh giá ngoài giảm từ **5.761** còn **1.441** trong 24 giờ.
- Kích thước response có thể giảm đáng kể.
- **Mất khả năng nhìn spike ngắn** giữa các mốc đánh giá.
- Với `rate(counter[5m])`, **window rate vẫn 5 phút**, chỉ các thời điểm lấy kết quả thưa hơn.

**Đừng nhầm:** `step=1m` không làm `rate(...[5m])` biến thành `rate(...[1m])`. Nếu cần thay đổi cả smoothing window, phải sửa biểu thức PromQL và đánh giá lại độ ổn định với scrape interval.

### 12.2. Giới hạn points có thể khác nhau theo phiên bản/bên trung gian

Range queries có thể bị kiểm soát số điểm tối đa dựa trên step/khoảng thời gian theo phiên bản Prometheus hoặc hệ phía trước. Nếu request bị báo “too many points” hoặc “maximum resolution”, giải pháp đầu tiên thường là **tăng `step` hoặc chia nhỏ range** chứ không tăng sample cap.

Không đưa một số “max points” cố định vào ứng dụng rồi giả định đúng cho tất cả Prometheus/Thanos/Mimir/Cortex/Grafana data sources. Đọc error JSON và tài liệu service cụ thể.

## 13. `timeout`: thời gian chờ của một query

Hai query endpoints chấp nhận:

```text
timeout=15s
```

Đây là **ngân sách thời gian thực thi yêu cầu query** do server giới hạn. Nếu không khai báo, Prometheus dùng deadline mặc định phía server. Nếu client yêu cầu thời gian lớn hơn trần server, Prometheus **không cho phép vượt** trần ấy.

Prometheus Server có flag:

```text
--query.timeout=2m
```

Giá trị **2m** là mặc định theo CLI hiện hành, có thể thay theo version/configuration. Trong những phiên bản bật tính năng thử nghiệm `query-cost` và cấu hình `query_max_duration`, trần hiệu lực có thể do tùy chọn query-cost quyết định; xem mục 18.

Ví dụ:

```bash
curl --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total[5m]))' \
  --data-urlencode 'timeout=10s'
```

**Diễn giải:** query có thể chạy đến tối đa khoảng thời gian server cho phép trong phạm vi request; `timeout=10s` không cam kết chính xác đồng hồ kết thúc 10.000 giây mili giây, vì còn xử lý HTTP, scheduling và network. Nó cũng không khiến query “nhanh hơn”; khi quá thời gian, kết quả có thể là lỗi thay vì dữ liệu hoàn chỉnh.

### 13.1. Nhiều lớp deadline

```mermaid
flowchart LR
    C["Client: curl/SDK timeout"] --> G["Gateway / proxy timeout"]
    G --> P["Prometheus API request timeout"]
    P --> E["PromQL engine query timeout"]
    E --> TS["TSDB / remote read"]
```

| Lớp | Ví dụ cấu hình | Khi hết hạn |
|---|---|---|
| Client/SDK | `curl --max-time 20` hoặc HTTP client timeout | Client bỏ cuộc, có thể không đọc được JSON |
| Grafana data source | Timeout cấu hình cho HTTP request tới Prometheus | Panel hiện timeout/data source error |
| Proxy/load balancer | Gateway upstream/read timeout | Có thể trả `504`/`502` hoặc cắt connection |
| Prometheus API/engine | Request `timeout=10s`, server `--query.timeout` | Thường `503` + JSON `status=error`, `errorType=timeout` |
| Remote read/backend | Timeout/connection/read constraints riêng | Có thể tạo error/warning tùy nguồn, không mặc định giống engine |

**Thời hạn hiệu lực bên ngoài thường là chặng kết thúc sớm nhất.** Nếu client có timeout 5 giây nhưng server cho 30 giây, client có thể kết thúc trước khi Prometheus trả response; từ phía người dùng đó là “timeout”, nhưng Prometheus API chưa chắc đã trả HTTP 503.

### 13.2. `--web.read-timeout` không phải `--query.timeout`

Flag `--web.read-timeout` điều khiển việc đọc HTTP request/idle connection ở tầng web server; nó **không phải** giới hạn thực thi PromQL được định nghĩa bởi `--query.timeout`. Không thay đổi web read timeout rồi kỳ vọng phép `sum(rate(...[30d]))` được phép chạy lâu hơn.

## 14. Timeout khác hủy yêu cầu, thiếu data và giới hạn mẫu

| Quan sát | Điều diễn ra | Hướng xử lý |
|---|---|---|
| HTTP 200, `result: []` | Biểu thức không có kết quả ở mốc đánh giá | Xem selector, staleness, scrape, vector matching |
| HTTP 200, có `warnings` | Query tính được kết quả nhưng có ghi chú vấn đề | Xem annotations, check input type/coverage |
| HTTP 200, có `infos` | Query có ghi chú thông tin | Đánh giá tác động, không tự coi là lỗi mạng |
| HTTP 200, đúng `limit` series | Có thể bị cắt bớt output | Thu hẹp query hoặc bỏ limit khi cần đầy đủ |
| HTTP 422, lỗi thực thi | Query không thể chạy/hoàn tất theo yêu cầu | Kiểm tra `errorType`/`error` và chi phí truy vấn |
| HTTP 503, `timeout` | Vượt budget/abort | Tối ưu query/range/step, kiểm tra server |
| Client nhận `504` từ proxy | Gateway không đợi được upstream | Kiểm tra cả proxy deadline lẫn backend |
| Client timeout không có response body | Connection bị hủy hoặc vượt client deadline | Xem log client/proxy/backend, không suy giá trị metric |

**Không dùng fallback 0 cho các lỗi timeout/too-many-samples.** `0` là một **quan sát** khác hoàn toàn lỗi không có kết quả. Trên dashboard SLA/SLO, hiển thị **Error/Unknown** thay vì ghi “0 errors” khi backend query thất bại.

## 15. Viết client HTTP có xử lý cả lỗi và annotations

Một ứng dụng dùng Prometheus HTTP API nên có hợp đồng rõ ràng:

1. **Đặt deadline ở client** để không treo vô hạn khi network/proxy hỏng.
2. **Đặt timeout truy vấn phía server** nhỏ hơn hoặc bằng mức budget của endpoint ứng dụng.
3. **Phân biệt lỗi transport/HTTP với lỗi API**; parse JSON error khi có, nhưng không giả định mọi response là JSON.
4. **Kiểm tra `status` trước khi dùng `data.result`**.
5. **Ghi lại `warnings`/`infos`** và bối cảnh query/timestamp; có tùy chọn từ chối dữ liệu nếu warnings ảnh hưởng tính đầy đủ.
6. **Giữ nguyên result type**, không ép native histogram hay matrix thành một số đơn.
7. **Không retry vô hạn** nếu query chạm max-samples/logic sai; nếu timeout, chỉ retry giới hạn sau khi thu hẹp workload và xác định ảnh hưởng.

### 15.1. Ví dụ client Python standard library

Đoạn sau dùng Python standard library để giữ phụ thuộc tối thiểu, nhưng có thể chuyển cùng nguyên lý sang Java, Go hoặc JavaScript. **Đây là mã mẫu cho lab**, không chứa auth/TLS/metrics/structured logging đầy đủ như một SDK production.

```python
import json
import logging
from urllib import error, parse, request

LOG = logging.getLogger(__name__)
MAX_BODY_BYTES = 2_000_000


class PrometheusQueryError(RuntimeError):
    pass


def instant_query(base_url, expression, *, query_timeout="5s",
                  client_timeout=12, limit=100, strict_warnings=False):
    body = parse.urlencode({
        "query": expression,
        "timeout": query_timeout,
        "limit": str(limit),
        "stats": "true",
    }).encode("utf-8")

    req = request.Request(
        base_url.rstrip("/") + "/api/v1/query",
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=client_timeout) as response:
            http_status = response.status
            raw = response.read(MAX_BODY_BYTES + 1)
    except error.HTTPError as exc:
        http_status = exc.code
        raw = exc.read(MAX_BODY_BYTES + 1)
    except (error.URLError, TimeoutError, OSError) as exc:
        raise PrometheusQueryError(
            "Transport/client timeout: " + str(exc)
        ) from exc

    if len(raw) > MAX_BODY_BYTES:
        raise PrometheusQueryError("Response body exceeds client budget")

    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PrometheusQueryError(
            f"HTTP {http_status}: non-JSON or invalid JSON response"
        ) from exc

    if not isinstance(payload, dict):
        raise PrometheusQueryError("Unexpected response envelope")

    if not (200 <= http_status < 300) or payload.get("status") != "success":
        raise PrometheusQueryError(
            f"HTTP {http_status}; errorType={payload.get('errorType')}; "
            f"error={payload.get('error')}"
        )

    warnings = payload.get("warnings") or []
    infos = payload.get("infos") or []
    for message in warnings:
        LOG.warning("Prometheus query warning: %s", message)
    for message in infos:
        LOG.info("Prometheus query info: %s", message)

    if strict_warnings and warnings:
        raise PrometheusQueryError(
            "Query produced warnings; result requires review"
        )

    data = payload.get("data")
    if not isinstance(data, dict) or "resultType" not in data:
        raise PrometheusQueryError("Missing query result type")

    return {
        "result_type": data["resultType"],
        "result": data.get("result"),
        "warnings": warnings,
        "infos": infos,
        "stats": data.get("stats"),
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    output = instant_query(
        "http://127.0.0.1:9090",
        'sum by (job) (up)',
        query_timeout="5s",
        client_timeout=12,
        limit=100,
    )
    print(json.dumps(output, indent=2, ensure_ascii=False))
```

**Điều đúng của client mẫu:**

- Dùng `POST application/x-www-form-urlencoded` để truyền PromQL, không tự ghép URL.
- Đọc HTTP error body và ghi lại `errorType`/`error` nếu Prometheus gửi JSON.
- Bắt lỗi mạng/timeout phía client tách khỏi lỗi `status=error` phía backend.
- Chấp nhận `warnings`/`infos` vắng mặt; khi có thì ghi log.
- Có chế độ `strict_warnings` cho ngữ cảnh cần tính đầy đủ, nhưng **không mặc định mọi info là fatal**.
- Đặt ngân sách response body để client không ăn RAM vô hạn nếu query trả quá nhiều series.

**Giới hạn của ví dụ:** không có retry với backoff, TLS/mTLS, bearer token/secret manager, metrics latency, tracing, pagination domain-specific hoặc kiểm tra tính đầy đủ của expected jobs. Các phần đó cần thêm khi đưa vào production. Không log toàn bộ URL/token; PromQL và labels cũng có thể chứa thông tin nhạy cảm.

### 15.2. Vì sao không ép kiểu sample ngay khi decode?

Prometheus trả các float samples dưới dạng `[timestamp, "value-as-string"]`. Giá trị có thể là `"NaN"`/`"+Inf"` và native histogram sample có cấu trúc khác. Client mẫu trả lại dạng gốc để bước xử lý nghiệp vụ biết rõ:

- `resultType="vector"`: danh sách elements, thường với `metric` và `value` hoặc histogram representation.
- `resultType="matrix"`: danh sách series, thường với `values` hoặc `histograms`.
- `resultType="scalar"`: một cặp timestamp/value.
- `resultType="string"`: kiểu biểu thức ít gặp.

Nếu hệ thống cần một số float có giới hạn, phải xác nhận `resultType` phù hợp và kiểm tra `math.isfinite` sau chuyển đổi. Không đưa `NaN` vào phép tính SLO rồi ngầm hiểu nó là 0%.

## 16. `stats=true` và `stats=all`: đo chi phí thay vì đoán

Prometheus query endpoints hỗ trợ tham số:

```text
stats=true
stats=all
```

Khi bật, `data` có thể chứa thêm `stats` về thời gian thực thi, số lượng samples và mức sử dụng tài nguyên. Các tên/trường chi tiết thay đổi theo phiên bản; `stats=all` cung cấp thông tin per-step bổ sung **khi backend hỗ trợ/đã bật tính năng tương ứng**.

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total[5m]))' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T01:00:00Z' \
  --data-urlencode 'step=60s' \
  --data-urlencode 'stats=all'
```

**Quan sát cần rút ra:**

| Nhóm chỉ số | Câu hỏi |
|---|---|
| Timings | Phần lớn thời gian ở evaluation, storage hay serialization? |
| Samples read | Query engine đã tiêu thụ bao nhiêu samples đầu vào? |
| Series touched | Có quá nhiều series được truy cập so với số output? |
| Peak samples | Query có gần ngân sách bộ nhớ? |
| Per-step stats (nếu có) | Bước nào đòi nhiều samples hoặc tốn thời gian? |

**Đừng đồng nhất các con số:** `samplesRead` đo lượng samples **được tiêu thụ**, `peakSamples` gần với số samples **đang giữ trong bộ nhớ đồng thời**, còn `data.result` chỉ là output. Một query có thể đọc hàng triệu samples rồi trả một float.

### 16.1. Bật per-step stats cần xác nhận tính năng

Tùy bản Prometheus, thông tin per-step chi tiết có thể yêu cầu feature flag như `promql-per-step-stats`. Nếu `stats=all` không chứa trường bạn mong muốn:

1. Xem phiên bản Prometheus Server và tài liệu tương ứng.
2. Xem có feature flag phù hợp không và có được phép bật trong môi trường đó không.
3. So sánh `stats=true` với `stats=all` trên cùng query và cùng khoảng thời gian.
4. Nếu truy vấn đã timeout/failed, response lỗi có thể **không chứa đầy đủ stats**; dùng logs/metrics server để bổ sung.

**Không bật tính năng thử nghiệm trong production chỉ để hoàn thành bài lab.** Điều tra với các metrics sẵn có trước, rồi đánh giá chi phí/tính ổn định khi thay đổi flags.

## 17. Giới hạn input của tính năng `query-cost` (khi được bật)

Trong tài liệu Prometheus hiện hành, feature flag thử nghiệm `--enable-feature=query-cost` bổ sung một số khả năng:

- Ước lượng chi phí qua `/api/v1/query_cost` và `/api/v1/query_range_cost`.
- Có thể thêm `cost=true` vào query bình thường để so **estimated** và **actual** trong response.
- Các tham số tùy chọn `max_series`, `max_samples_read` và `max_query_duration` cho phép **hạ trần truy vấn riêng lẻ** dựa trên các cấu hình operator-side tương ứng.

**Điều kiện tiên quyết:** tính năng đã được bật và các operator limits có hiệu lực. Các tham số này **không đồng nghĩa** `limit` thông thường; nếu feature flag tắt, chúng có thể bị bỏ qua theo tài liệu hiện hành. Khi đang bật, yêu cầu đặt trần cao hơn trần operator cho phép có thể bị từ chối HTTP `400 bad_data` thay vì được nâng lên.

### 17.1. Thử ước lượng chi phí mà không chạy query

```bash
# Chỉ dùng trên Prometheus đã bật query-cost.
curl -sS --get 'http://127.0.0.1:9090/api/v1/query_range_cost' \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total[5m]))' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T01:00:00Z' \
  --data-urlencode 'step=60s'
```

API ước lượng có thể trả những chỉ số như `seriesTouched` và `samplesRead`. **Ước lượng không phải hard guarantee** và không được dùng để bỏ qua kiểm tra tài nguyên thực tế; server vẫn cần áp giới hạn khi đánh giá truy vấn.

### 17.2. Hạ trần riêng cho một query (chỉ khi hỗ trợ)

```bash
# Ví dụ minh họa: chỉ chạy khi backend đã bật query-cost và
# operator configured ceilings cho phép các giá trị này.
curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total[5m]))' \
  --data-urlencode 'max_series=10000' \
  --data-urlencode 'max_samples_read=100000' \
  --data-urlencode 'max_query_duration=5s' \
  --data-urlencode 'cost=true'
```

Các tham số mới này **hạn chế chi phí đầu vào/thực thi** khi được hỗ trợ, khác `limit=100` chỉ ảnh hưởng số series trong response. Nhưng **không được tự coi chúng là API ổn định của mọi hệ Prometheus-compatible** (Grafana Mimir, Thanos, Cortex, remote proxies) hoặc các release cũ. Trước khi sử dụng:

1. Kiểm tra version và feature flags trên server.
2. Đọc error nếu tham số bị từ chối.
3. Xác nhận mô hình tính tài nguyên: số series engine đọc có thể khác số series kết quả; native histogram được tính trọng số theo kích thước trong memory.
4. Tài liệu hóa trần operator và lý do hạ cho từng loại client.

**Không dùng `max_series` như tên khác của `limit`.** `max_series` thuộc ngân sách series phải xử lý/đọc khi tính năng thử nghiệm được bật, còn `limit` chỉ cắt **series trả về**.

## 18. Tối ưu thực sự: thu hẹp selector và mô hình aggregation

Giả sử một dashboard chỉ cần **request rate theo job cho production**. Hai truy vấn:

```promql
# Rộng: có thể đọc toàn bộ environments, routes, methods,
# statuses của mọi job.
sum by (job) (
  rate(http_requests_total[5m])
)
```

```promql
# Cụ thể: chỉ đọc workload cần cho dashboard.
sum by (job) (
  rate(
    http_requests_total{
      environment="production",
      job=~"checkout|catalog"
    }[5m]
  )
)
```

Truy vấn thứ hai có thể giảm lượng series input nếu các selectors thực sự thu hẹp tập dữ liệu. Quan trọng hơn, nó **tránh vô tình trộn staging** vào chỉ số production. Thêm `limit=2` vào query rộng không thực hiện được hai việc này.

### 18.1. Aggregation giảm output nhưng không loại chi phí input

```promql
sum by (job) (
  rate(http_requests_total{environment="production"}[5m])
)
```

Output có thể chỉ vài jobs, nhưng engine vẫn cần đọc các series Counter per-instance/per-route/per-status ở input. Nếu số chiều labels quá lớn, cần giải quyết từ gốc:

- Không đưa `user_id`, `request_id`, raw URL hoặc session ID vào metric labels.
- Chuẩn hóa `route` thành route template như `/users/{id}`.
- Áp `metric_relabel_configs` cẩn trọng nếu phải loại series không cần thiết, nhưng không dùng để che lỗi instrumentation.
- Dùng recording rules có naming convention và scope phù hợp khi nhiều dashboards dùng chung biểu thức tốn chi phí.
- Cân nhắc retention, remote write, native histograms/bucket count và tài nguyên TSDB.

**Recording rule cũng có chi phí:** nó chạy định kỳ và tạo thêm series. Không phải cứ gặp query chậm thì thêm rule, mà cần tính tổng chi phí ingest + evaluation + retention + số dashboard tiết kiệm được.

### 18.2. Đừng kéo cả metric family có cardinality rất lớn để debug

```promql
# Truy vấn rộng, rủi ro tốn tài nguyên.
{__name__=~".*"}
```

Đặc biệt khi gắn vào query_range dài. Thay bằng selector rõ ràng:

```promql
up{job="prometheus"}
```

hoặc metric có ý nghĩa đúng với câu hỏi. Nếu chỉ muốn xem số series/nhãn trong TSDB, endpoint `/api/v1/status/tsdb` có các thống kê cardinality phù hợp hơn là dựng một kết quả matrix khổng lồ.

## 19. Mẹo giảm tải range queries mà vẫn giữ ý nghĩa

| Thao tác | Lợi ích | Rủi ro / hạn chế |
|---|---|---|
| Tăng `step` từ 15s → 1m | Giảm số bước đánh giá và output points | Mất chi tiết spike ngắn |
| Giảm `end-start` từ 30d → 6h | Giảm thời gian lịch sử phải quét | Không còn phân tích xu hướng dài |
| Lọc `job/namespace/environment` | Giảm series input, đúng scope | Selector sai có thể làm mất data |
| Tránh regex match rộng | Giảm cardinality khi có thể | Cần quản lý dynamic service names |
| Dùng `rate(counter[5m])` đúng cửa sổ | Tránh Counter reset và smoothing phù hợp | Quá ngắn có thể thiếu samples, quá dài mờ spike |
| Tạo recording rule cho biểu thức lặp | Giảm query CPU cho nhiều dashboards | Tốn evaluation + TSDB series |
| Chia range theo khoảng thời gian | Có thể giảm peak memory từng request | Cần ghép kết quả/timestamps đúng, không tạo gaps |
| Dùng `limit` để bảo vệ payload | Giảm độ lớn response | Có thể che series cần thiết, không giảm engine cost |
| Bật `stats` và đo query | Biết tài nguyên tiêu thụ thực | Metadata quan sát được phụ thuộc phiên bản |

### 19.1. Chia range thành các đoạn: cần giữ cùng step và timestamp alignment

Khi một query_range 30 ngày quá nặng, client có thể đánh giá theo nhiều khoảng nhỏ. Nhưng không được tùy ý chia:

```text
Đoạn 1: [start, mid]
Đoạn 2: [mid, end]
```

Hai đầu mút đều inclusive, nên nếu để nguyên `mid`, bạn có thể nhận **điểm trùng** ở mốc giữa. Nếu đổi start của đoạn 2 thành `mid+step`, phải bảo đảm mốc đó được căn theo cùng lưới `start + n*step`. Với subqueries hoặc functions sử dụng window, Prometheus vẫn đọc các samples **trước mốc đầu của đoạn** theo range selector, nên không thể cắt nguồn TSDB thành các mảnh chỉ có mẫu đúng trong mỗi đoạn rồi kỳ vọng `rate` ở biên không đổi.

**Chia requests ≠ thay đổi biểu thức PromQL.** Giữ query, step, lookback và cửa sổ như cũ; ghép theo đúng metric labelset + timestamp, loại duplicate points theo quy tắc rõ ràng.

### 19.2. Thêm `limit` không làm range query được “stream từng trang”

Không có cơ chế cursor chuẩn của query_range để người dùng trang hai lấy các series bị cắt bỏ. Nếu response đã bị giới hạn, muốn kết quả đầy đủ phải thay cách phân chia scope (ví dụ từng namespace), hoặc bỏ limit khi tài nguyên cho phép. Đừng nối hai query `limit=10` với cùng selector và tưởng có 20 series khác nhau.

## 20. Grafana: timeout, max data points và warnings

Grafana thường chọn `start`, `end` và `step` theo time range của dashboard, kích thước panel, thiết lập query interval/min interval và max data points. Khi dashboard chậm, cần nhìn **request thực tế được gửi**, không chỉ đọc query text trong editor.

Quy trình:

1. Mở **Query Inspector** của panel, xem HTTP endpoint, `query`, `start`/`end`/`step`, response và thời gian.
2. Xác định backend là **Prometheus trực tiếp** hay một lớp compatible/query frontend phía trước.
3. So error trong Query Inspector với `warnings`/`infos` trong JSON. UI có thể hiển thị warnings khác nhau tùy plugin/phiên bản; không giả định mọi annotation đã được hiện đủ trên biểu đồ.
4. Nếu panel rỗng, kiểm tra HTTP/`status` trước khi coi là “No data”.
5. Nếu panel timeout, thử query **tại thời điểm cố định** với scope hẹp trước, rồi tăng dần range và step theo ngân sách.
6. Nếu có trên 100K series/samples, xem khả năng instrumentation cardinality, recording rules và datasource limits.
7. Với proxy/query frontend, kiểm tra **cả lớp backend**; cấu hình timeout Grafana lớn không có tác dụng nếu proxy hết hạn sớm.

### 20.1. Max data points không phải `--query.max-samples`

`Max data points` ở Grafana chủ yếu hướng tới độ phân giải hiển thị và cách chọn khoảng lấy mẫu; nó không trực tiếp sửa server-side Prometheus `--query.max-samples`. Nếu expression vẫn cần đọc nhiều series/range samples ở input, engine có thể chạm giới hạn dù dashboard chỉ vẽ ít điểm.

### 20.2. Tách timeout với thiếu samples

Một dashboard có hai trạng thái cần biểu diễn khác nhau:

- **No data:** HTTP 200, query success, `data.result=[]`. Điều tra selector, staleness và scrape coverage.
- **Query error:** HTTP 503/422/timeout/too many samples. Có lỗi backend, **không kết luận metric bằng 0**.

Nếu dùng `or vector(0)` trong query để lấp giá trị thiếu, phép này chỉ có tác dụng khi **query được thực thi thành công**. Nó không giúp query đã timeout, và có thể tạo zero **không có nhãn** che sự cố target.

## 21. Observability của chính query API

Để vận hành Prometheus như một service, giám sát:

- **Độ trễ HTTP request** và tỷ lệ lỗi của query endpoints (nếu metrics của phiên bản server có các labels phù hợp).
- **Số queries đồng thời**, queue/waiting queries và số timeouts/aborts.
- **PromQL engine sample consumption**, peak samples, số series được chạm và query evaluation duration.
- **CPU, RAM, I/O của Prometheus Server** và TSDB cardinality.
- **Remote read latency/failures** nếu truy vấn phải truy cập backend từ xa.
- **Tỷ lệ queries có warnings/infos** tại client/gateway (do app thu thập), đặc biệt sau thay đổi instrumentation/native histograms.

Các tên metric server có thể khác theo bản Prometheus. Một số ví dụ được công bố trong các phiên bản:

```promql
# Đánh giá lượng engine samples được tiêu thụ theo tài liệu phiên bản.
rate(prometheus_engine_query_samples_total[5m])
```

```promql
# Samples read khi có metric tương ứng.
rate(prometheus_engine_query_samples_read_total[5m])
```

```promql
# Số series hiện đang ở head block TSDB.
prometheus_tsdb_head_series
```

**Không bắt buộc** mọi phiên bản có chính xác tất cả metrics nêu trên. Hãy xem `/metrics` của chính Prometheus Server, kiểm tra HELP/TYPE/labels và dùng metrics thực có. Khi query phục vụ SLO quan trọng, cần theo dõi **tỷ lệ thất bại và warnings**, không chỉ lượng response time.

## 22. Bảo mật và tính tin cậy khi xây API consumer

Prometheus HTTP API có thể để lộ thông tin metadata/labels, tên hệ thống, instance addresses hoặc metrics nghiệp vụ. Trên production:

1. Giới hạn truy cập bằng auth/TLS hoặc reverse proxy; dùng service identity/least privilege.
2. **Không đặt bearer token vào URL query string**; dùng header an toàn qua TLS.
3. Không log đầy đủ query parameters nếu PromQL chứa nhãn nhạy cảm; log fingerprint/hash và request ID khi phù hợp.
4. Dùng client timeout và response-size budget; thêm concurrency cap/rate limiting ở client để không làm Prometheus quá tải.
5. Phân biệt **retryable transport/temporary errors** với lỗi cú pháp hoặc query quá đắt; retry có giới hạn + backoff/jitter.
6. **Không retry không giới hạn một range query lớn** vì có thể làm quá tải backend lan rộng.
7. Dùng connection pooling/HTTP keep-alive và cache có chính sách freshness nếu khối lượng request cao.
8. Với nhiều Prometheus replicas/Thanos query frontends, hiểu semantics của backend và read consistency; không so số liệu từ những nguồn khác nhau mà không ghi nhận datasource.
9. Nếu API response có warnings, giữ nguyên thông tin đó khi đưa qua gateway/SDK thay vì âm thầm vứt đi.

**Một proxy chuyển mọi lỗi thành HTTP 200 và JSON `result=[]` là anti-pattern**: nó phá sự phân biệt giữa truy vấn thành công nhưng không có series và truy vấn thất bại. Nếu cần một lớp gateway, hãy giữ nguyên mã lỗi/semantics hoặc cung cấp error envelope tương đương rõ ràng.

## 23. Runbook: truy vấn timeout hoặc bị giới hạn samples

### Tình huống A: `503 timeout`

1. Ghi lại datasource, endpoint, HTTP status, `errorType`, query identifier (nếu có), time range, step và timeout của request.
2. Kiểm tra client/proxy có timeout **ngắn hơn** server không; nếu có, phân biệt 504 gateway với 503 từ Prometheus.
3. Chạy instant query tại một mốc thay vì query_range 30 ngày, với **label selector cụ thể** để kiểm tra có thể đánh giá biểu thức hay không.
4. Mở rộng từ 5 phút → 1 giờ → 6 giờ theo nhu cầu; tăng step phù hợp.
5. Dùng `stats` để đo lượng input/peak memory khi query hoàn tất ở phạm vi nhỏ.
6. Kiểm tra các subqueries, regex rộng, histogram buckets, số series theo route/user ID.
7. Nếu query là thành phần cốt lõi của dashboard/alert, cân nhắc recording rule hoặc tối ưu instrumentation.
8. Nếu vẫn cần tăng timeout, xác minh CPU/RAM/concurrency và cấu hình proxy/client trước; không tăng bừa tất cả deadlines.

### Tình huống B: lỗi `too many samples`

1. Phân biệt `--query.max-samples` với `limit` ở response.
2. Kiểm tra `stats`/query logs khi có dữ liệu; với query fail sớm có thể thiếu stats chi tiết.
3. Ước lượng số series input × mật độ samples trong range; xem native histogram sample cost.
4. Giảm cardinality labels và range selector, tránh nested subqueries tốn memory.
5. Tăng step hoặc chia nhỏ time range nếu đây là query_range dài.
6. Xem xét pre-aggregation/recording rules khi câu hỏi lặp lại và có thể định nghĩa rõ group labels.
7. Chỉ tăng sample cap khi đã có phân tích ngân sách bộ nhớ và khả năng ảnh hưởng cùng lúc tới nhiều clients.

### Tình huống C: HTTP 200 có warnings/infos

1. Giữ lại đầy đủ response JSON và chính xác query/timestamp.
2. Xác định annotation đến từ **hàm/toán tử** nào: `rate`, `sum`, `histogram_quantile`, `stddev`, v.v.
3. Chạy biểu thức **ở tầng thấp hơn** để quan sát inputs; ví dụ từ p95 quay về `rate(native_histogram[5m])` từng instance.
4. So số series đầu vào/đầu ra, expected inventory, đối chiếu labelsets và loại samples.
5. Kiểm tra rollout/exporter format/schema native histograms; tìm series có mixed float + histogram.
6. Với classic histogram, kiểm tra bucket boundaries và monotonicity theo `le`.
7. Nếu dùng số liệu cho SLO, xác nhận có thiếu observations không trước khi công bố kết quả “đã đo đầy đủ”.
8. Chỉ đóng sự cố khi annotation được giải thích và giải quyết hoặc được chấp nhận có ghi nhận rủi ro.

## 24. Bảng xử lý sự cố HTTP API

| Triệu chứng | Khả năng nguyên nhân | Cách xử lý |
|---|---|---|
| HTTP 200, `data.result=[]` | Selector rỗng, missing target, vector matching không có cặp | Xem `up`, time, labels, staleness |
| HTTP 200, `warnings` có nội dung | Một phần kết quả bị loại/không đáng tin theo annotation | Đọc chi tiết warning và kiểm tra hàm/sample types |
| HTTP 200, `infos` có nội dung | Engine có ghi chú về xử lý bất thường | Xem histogram/buckets hoặc operator được nhắc |
| HTTP 200 nhưng thiếu nhiều targets | Query `limit`, selector sai hoặc target đã mất | So với request không giới hạn và expected inventory |
| `limit=10` nhưng response có hàng nghìn points | Đây là 10 **series**, mỗi series nhiều timestamps | Tăng `step`/giảm range để giảm points |
| `limit=1` nhưng vẫn timeout | Engine vẫn đọc/tính data đầu vào | Thu hẹp selector, window, resolution |
| HTTP `400 bad_data` | Thiếu/sai `query`/`start`/`step`/`timeout` | Sửa request syntax và encoding |
| HTTP `422` | Expression không thể đánh giá hoặc vượt giới hạn | Đọc `errorType`/`error`, kiểm tra query cost |
| HTTP `503` và `timeout` | Trần thực thi hết hạn | Giảm tải query, so client/proxy/server deadlines |
| HTTP `504` HTML | Gateway hết hạn trước upstream | Kiểm tra timeout proxy/backend, không parse JSON mù |
| Client timeout không có HTTP status | Network/SDK deadline | Kiểm tra client logs/network, không ghi metric 0 |
| `stats` không xuất hiện | Không truyền `stats` hoặc backend/version khác | Dùng `stats=true`, xem docs/server |
| `stats=all` thiếu per-step | Feature flag/cấu hình không hỗ trợ | Kiểm tra phiên bản và bật đúng khi được phép |
| `cost=true` bị bỏ qua | `query-cost` chưa bật | Kiểm tra feature flag/endpoint hỗ trợ |
| `max_samples_read` bị HTTP 400 | Đòi trần cao hơn operator config hoặc sai kiểu | Hạ trần đúng contract, không tăng qua API |
| Native histogram series mất khỏi query | Mixed float/hist samples hoặc schema không tương thích | Xem `warnings`, chọn function/type đúng |
| P95 classic histogram có info monotonicity | Bucket counts không đơn điệu sau aggregation | Kiểm tra exporter/buckets, floating-point noise |
| Grafana chỉ hiện “No data” dù backend lỗi | Error mapping ở data source/gateway | Xem Query Inspector, preserve HTTP/errors |
| Trả `NaN`/`+Inf` | Mẫu số 0 hoặc phép tính không hữu hạn | Không coi là no data, xem tử/mẫu |
| Nhiều queries đồng thời làm chậm toàn hệ | Concurrency/TSDB I/O/CPU/RAM áp lực | Rate limiting, query budgets, ưu tiên workloads |

## 25. Bài thực hành 1 — phân biệt `limit` và giới hạn mẫu

### Phần A: tạo ba series không cần exporter

Bạn có thể dựng một instant vector giả lập gồm ba series mang nhãn `node` khác nhau:

```promql
label_replace(vector(1), "node", "a", "__name__", ".*")
or
label_replace(vector(2), "node", "b", "__name__", ".*")
or
label_replace(vector(3), "node", "c", "__name__", ".*")
```

`vector(n)` tạo một sample float không có tên metric; `label_replace` với regex `".*"` khớp nguồn rỗng và thêm nhãn `node`. Ba nhánh `or` có labelset khác nhau, tạo vector ba phần tử.

### Phần B: gọi API với `limit` khác nhau

1. Gọi `/api/v1/query` với expression trên, `limit=0`. Đếm số elements `data.result`: kỳ vọng **3**.
2. Gọi lại **cùng query, cùng evaluation time** với `limit=2`. Kỳ vọng tối đa **2 series**, không cam kết đó là các nodes nào.
3. Gọi `limit=1`; kết quả tối đa **1 series**.
4. Gọi `query=scalar(vector(1))` với `limit=1`. Kết quả là scalar; `limit` không có ý nghĩa cắt danh sách series.
5. Giải thích vì sao giới hạn 1 series không thể suy rằng chỉ có một node đang active.

### Phần C: kiểm tra output points của query_range

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=vector(1)' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T01:00:00Z' \
  --data-urlencode 'step=60s' \
  --data-urlencode 'limit=1'
```

**Kỳ vọng:** output có tối đa một series, nhưng series đó có khoảng **61 điểm** vì expression `vector(1)` luôn tồn tại ở các mốc đánh giá. Nêu rõ sự khác biệt giữa **1 series** và **61 sample points**.

### Đáp án tóm tắt

`limit` cắt danh sách series kết quả, không cắt số points mỗi series và không đảm bảo giảm chi phí của biểu thức. Nếu đổi query thành một biểu thức cần đọc triệu samples trước khi trả một scalar, `limit=1` vẫn không giải quyết vấn đề.

## 26. Bài thực hành 2 — đọc JSON đúng trạng thái

Với bốn response giả lập, hãy phân loại:

### A. Một sample bằng zero

```json
{"status":"success","data":{"resultType":"vector","result":[{"metric":{"job":"api"},"value":[1760000000,"0"]}]}}
```

### B. Thành công nhưng không có phần tử

```json
{"status":"success","data":{"resultType":"vector","result":[]}}
```

### C. Thành công kèm warning

```json
{"status":"success","data":{"resultType":"vector","result":[]},"warnings":["Thông báo ví dụ: một phần tử đầu vào không hợp lệ đã bị loại"]}
```

### D. Lỗi timeout

```json
{"status":"error","errorType":"timeout","error":"Thông báo ví dụ: deadline exceeded"}
```

**Câu hỏi:**

1. Có trường hợp nào được phép hiển thị ngay “0 requests/s” không? **A**, nếu metric/labels đúng và giá trị quan sát thực là zero.
2. Có trường hợp nào chỉ báo **No data** mà không khẳng định zero? **B**.
3. Vì sao **C** nguy hiểm hơn B trong dashboard SLO? Có warning báo phần dữ liệu bỏ qua, cần xác minh phạm vi/số series bị thiếu.
4. **D** có phải empty vector không? **Không**: query không hoàn tất; cần xử lý lỗi và tìm nguyên nhân timeout.
5. Có nên parse `errorType` của D nếu HTTP 504 proxy trả HTML? **Không thể giả định JSON**; phải kiểm tra content type/body và có nhánh lỗi transport/gateway.

## 27. Bài thực hành 3 — điều tra timeout và samples budget

**Chỉ làm trong môi trường lab hoặc read-only server được phép**, không cố ý dùng query cực nặng để ép production quá tải.

1. Chọn một query có dữ liệu thật, ví dụ `sum by(job)(rate(http_requests_total[5m]))`.
2. Chạy `/api/v1/query` ở một thời điểm cố định với `timeout=5s` và `stats=true`; lưu HTTP status, `status`, `resultType` và `stats` nếu có.
3. Chạy query_range cùng biểu thức trong **1 giờ, step=1m**; ghi output series, points và duration.
4. Giữ time range, đổi `step=15s`; so số output points và stats. Không giả định thời gian tăng tuyến tính vì caching/engine optimizations.
5. Giữ step, tăng range lên **6 giờ** trong giới hạn an toàn; so lượng dữ liệu input và độ trễ.
6. Thêm selector `job="..."`/`environment="..."` cụ thể; kiểm tra giảm series input và có thay đổi đáp án nghiệp vụ không.
7. Dùng `limit=1` trên query rộng; quan sát nó giảm series output nhưng **không chắc** giảm engine sample consumption.
8. Nếu backend hỗ trợ, gọi `query_range_cost` để xem estimated series/samples. Ghi rõ đây là estimation.
9. Tạo bảng phân biệt **client timeout**, **HTTP 503 engine timeout** và **HTTP 422/resource limit**, dựa trên lỗi thật nếu tình cờ gặp, không cưỡng bức gây tải.

**Tiêu chí đạt:** bạn có thể giải thích vì sao `limit`, `step`, selector và `timeout` tác động tới những phần khác nhau của một query. Ghi kết quả thực và các giả định về backend/version.

## 28. Bài thực hành 4 — điều tra `warnings` và `infos`

Nếu hệ thống có native histogram:

1. Query từng series native histogram trực tiếp để xác nhận kiểu sample.
2. Query `rate(native_histogram_counter[5m])` trên một cửa sổ ổn định; ghi `warnings`/`infos`.
3. Nếu một rollout đã tạo ra **mixed float/histogram samples** trong cùng series, so query với cửa sổ bao gồm ngày chuyển đổi và cửa sổ chỉ sau chuyển đổi.
4. Dùng `sum by(job)(rate(...))` rồi `histogram_quantile` theo đúng loại histogram.
5. So số series kỳ vọng với số output series; tìm lúc nào một series bị loại và annotation xuất hiện.
6. Không ép kiểu mẫu, không viết scripts tạo dữ liệu sai vào TSDB production chỉ để phát sinh warning.

Nếu chỉ có classic histograms:

1. Kiểm tra các `_bucket{le="..."}` có ngưỡng tăng dần và bucket counts tích lũy hợp lệ.
2. Dùng `histogram_quantile(0.95, sum by(job,le)(rate(..._bucket[5m])))`.
3. Khi API trả info về sửa monotonicity, điều tra exporter và các phép tổng hợp trước đó; **không sửa dữ liệu đầu vào bằng một số hằng cho vừa ý**.

Nếu môi trường không có histogram, dùng **JSON payload giả lập** ở mục 26 để thực hành parser, chính sách warning và hiển thị thông tin. Không cần có một warning thật để học cách xử lý envelope.

## 29. Câu hỏi tự kiểm tra

1. **`status="success"` và HTTP 200 có bảo đảm mọi series đầu vào đã được dùng không?** Không; có thể có warnings/infos hoặc series bị lược theo semantics.
2. **`infos` có đồng nghĩa với metric `target_info` không?** Không; `infos` là API annotations.
3. **`limit=10` trên query_range giới hạn mười sample points hay mười series?** Mười series, mỗi series có thể nhiều points.
4. **`limit=0` nghĩa là query engine được dùng RAM vô hạn?** Không; chỉ tắt giới hạn **series output** của API, engine vẫn có resource limits.
5. **`--query.max-samples` giới hạn gì?** Số sample units mà một query được nạp vào bộ nhớ khi thực thi.
6. **`stats.samplesRead` có bằng `len(data.result)` không?** Không; một bên phản ánh input samples tiêu thụ, bên kia là số series output.
7. **`timeout=1h` có vượt được trần `--query.timeout=2m` không?** Không; request timeout bị chặn bởi giới hạn server hiệu lực.
8. **Nếu proxy timeout 15s nhưng Prometheus cho query 60s, client có chắc nhận JSON 503 không?** Không; proxy có thể trả 504/đóng kết nối trước.
9. **HTTP 200 với `result=[]` có đồng nghĩa metric có giá trị zero?** Không.
10. **Một native histogram series bị lược khi trộn float/hist samples có thể tạo cảnh báo mức nào?** Thường là warn-level annotation theo hàm/semantics tương ứng.
11. **`max_samples_read` có luôn hoạt động trên mọi Prometheus không?** Không; đó là tham số của tính năng query-cost khi được bật và cấu hình.
12. **Có nên retry vô hạn query vượt max-samples để “may ra lần sau chạy được”?** Không; cần tối ưu query hoặc điều chỉnh ngân sách có kiểm soát.
13. **Có thể dùng `limit` làm phân trang ổn định của query_range không?** Không có cursor/offset chuẩn tương ứng.
14. **`stats=all` thiếu per-step stats có nghĩa query đã sai không?** Không; có thể server chưa bật hỗ trợ hoặc khác phiên bản.
15. **Muốn top 5 series có CPU cao nhất, `limit=5` thay `topk(5,...)` được không?** Không.

## 30. Checklist đưa HTTP API consumer lên production

| Hạng mục | Điều kiện đạt |
|---|---|
| Endpoint | Đúng `/api/v1/query` hoặc `/api/v1/query_range` theo mục đích |
| Encoding | Sử dụng URL-encoded params, hoặc POST form-encoded cho query dài |
| Time range | `time`/`start`/`end` đúng múi giờ, Unix seconds và inclusive bounds |
| Resolution | `step` và query window phù hợp SLO/độ phân giải yêu cầu |
| HTTP status | Phân biệt 2xx/400/422/503 với lỗi của proxy/network |
| JSON envelope | Kiểm tra cả `status`, `data`, `errorType/error` |
| Warnings/infos | Parse, ghi log và phân loại; không bỏ qua khi quyết định SLO |
| Result type | Hỗ trợ vector/matrix/scalar và native histogram nếu cần |
| Empty/no data | Không chuyển empty hoặc lỗi timeout thành sample 0 |
| Non-finite values | Xử lý `NaN`/`Inf` theo chính sách domain |
| Output limit | Hiểu `limit` là series-output cap, không phải sample budget |
| Engine budget | Có giới hạn `max-samples`/concurrency/timeout hợp lý |
| Experimental limits | `query-cost` chỉ dùng khi đã xác nhận version và feature flags |
| Client deadline | Nhỏ đủ để bảo vệ caller nhưng không xung đột bất ngờ với backend |
| Proxy deadline | Timeout/routing/gateway code được đồng bộ và giám sát |
| Performance | Đã đo `stats`, series input, output points, peak memory khi cần |
| Cardinality | Label selectors đúng scope, không truy vấn raw IDs tùy tiện |
| Time slicing | Chia range đúng step và mốc, không mất/nhân đôi points |
| Security | TLS/auth, secrets không nằm trong URL/logs, giới hạn truy cập |
| Retry | Có backoff/budget, không retry vô hạn query deterministic-failure |
| Observability | Giám sát API errors/latency, engine resource và warnings từ clients |
| Regression | Có tests cho success + infos/warnings + empty + timeout + 422 |
| User experience | Hiển thị rõ Error, Partial/Warning, No data và Zero là các trạng thái khác |

## 31. Tài liệu tham khảo chính thức

- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): response envelope, `warnings`/`infos`, `/api/v1/query`, `query_range`, `limit`, `timeout`, `stats`, experimental query-cost.
- [Prometheus — Command-line options](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--query.timeout`, `--query.max-samples`, `--query.max-concurrency`, `--query.lookback-delta`, các trần server-side.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, timestamps, lookback, staleness và native histogram types.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `histogram_quantile`, `_over_time` và các annotation khi dữ liệu float/histogram không tương thích.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): vector matching, aggregation và xử lý histogram samples.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): nguyên nhân warn/info annotations, pha trộn sample types và bucket schema.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): tính năng thử nghiệm `query-cost` và `promql-per-step-stats` tùy phiên bản.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): giảm chi phí của biểu thức lặp lại, đồng thời quản lý output cardinality.
- [Prometheus — Query log](https://prometheus.io/docs/guides/query-log/): cách lấy nhật ký phục vụ chẩn đoán query; chú ý bảo mật và overhead.
- [Prometheus — API stability](https://prometheus.io/docs/prometheus/latest/stability/): nguyên tắc tương thích của APIs và cách đối chiếu phiên bản.

**Ghi nhớ:** **`warnings`/`infos` là tín hiệu quan trọng ngay cả khi HTTP 200**; `limit` chỉ giới hạn **số series đầu ra**, còn `--query.max-samples`/query-cost limits bảo vệ tài nguyên khi thực thi. `timeout` trong request không vượt được trần server và có thể bị client/proxy kết thúc sớm hơn. Một client đúng phải phân biệt **zero**, **empty vector**, **kết quả có annotation** và **query error**; khi dữ liệu dùng cho SLO, không tuyên bố đầy đủ nếu engine đã cảnh báo có samples bị loại. Hãy tối ưu theo selectors, time range, step, data model và đo bằng `stats` trước khi mở rộng ngân sách tài nguyên.
