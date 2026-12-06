# Hợp đồng HTTP API v1 và cấu trúc phản hồi thành công hoặc lỗi

## 1. Vì sao cần hiểu hợp đồng API trước khi tự động hóa Prometheus?

Trong hệ thống **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus scrape metrics dạng chuỗi thời gian từ ứng dụng/exporter, lưu TSDB, thực thi PromQL, đánh giá recording/alerting rules và thường làm nguồn dữ liệu cho Grafana. Giao diện **HTTP API v1** cho phép chương trình bên ngoài truy vấn và kiểm tra trạng thái hệ thống bằng giao thức HTTP.

Những tình huống vận hành điển hình:

- Dashboard gọi truy vấn instant hoặc range để hiển thị CPU, memory, request rate và error ratio.
- Công cụ tự động xác minh sau deployment rằng target còn tồn tại, đang `up=1` và metrics đã được thu thập.
- Kiểm tra lượng series của một metric để điều tra cardinality.
- Hệ thống SLO tính mức tiêu hao ngân sách lỗi từ Counter.
- On-call kiểm tra rules, alerts, targets và annotations khi một sự cố diễn ra.
- Client nội bộ xử lý lỗi query, timeout, kết quả rỗng hoặc warning mà **không đánh đồng** các tình huống đó.

Mục tiêu của bài **HTTP API** này là hiểu **hợp đồng request/response**. Đặc biệt, cần đọc được **HTTP status code**, **JSON envelope**, **kiểu dữ liệu trong `data`** và **ngữ nghĩa kết quả** trước khi quyết định tiếp tục hay báo lỗi.

### Sau bài học, người đọc có thể

1. Giải thích ý nghĩa prefix `/api/v1`, các phương thức GET/POST được hỗ trợ và quy tắc URL encoding.
2. Đọc `status`, `data`, `errorType`, `error`, `warnings`, `infos` trong phản hồi JSON.
3. Phân biệt **HTTP 2xx**, **`status="success"`**, **kết quả rỗng** và **chất lượng dữ liệu**.
4. Xử lý kết quả `vector`, `matrix`, `scalar`, `string`, kể cả native histogram.
5. Nhận biết `400`, `422`, `503` và các lỗi có thể xảy ra **trước khi request tới API handler**.
6. Viết client có giới hạn truy vấn, timeout, kiểm tra schema, xử lý warning và retry hợp lý.
7. Thực hành với `curl`, `jq`, PromQL và các JSON examples mà không cần thay đổi production.

## 2. Bốn lớp của một cuộc gọi API

Hãy tách từng lớp khi đọc một kết quả:

```mermaid
flowchart TD
    U["Client: curl / Grafana / service"] --> H["HTTP transport<br/>URL, method, status code, headers"]
    H --> E["JSON envelope<br/>status, data, errorType, error, warnings, infos"]
    E --> R["Endpoint-specific data<br/>resultType/result hoặc targets/labels/..."]
    R --> S["Ngữ nghĩa metrics<br/>sample có mới? nhãn đúng? đầy đủ?"]
    H -. "Proxy/TLS/gateway fail" .-> X["Có thể không có JSON Prometheus"]
    E -. "status=error" .-> Y["Không được xử lý như success"]
    S --> Z["Quyết định: hiển thị / alert / điều tra"]
```

| Lớp | Điều phải kiểm tra | Không nên suy ra |
| --- | --- | --- |
| HTTP transport | Có kết nối, TLS/HTTP hoạt động, status code gì | HTTP 200 = service mục tiêu khỏe |
| JSON envelope | `status` success/error, có warning không | `status="success"` = có dữ liệu mới |
| `data` theo endpoint | `resultType`, danh sách series/targets, shape giá trị | Mọi `data` đều chứa `result` |
| Ngữ nghĩa TSDB/PromQL | Labelset, timestamp, sample count, staleness, scope | Vector rỗng = số 0 hay không có lỗi |

Một client tốt đi từ **ngoài vào trong**. Không parse `body.data.result[0].value` ngay khi chưa biết mình đang nhận JSON hợp lệ, request có thành công hay không và `resultType` có đúng với điều mình mong đợi hay không.

## 3. Namespace ổn định `/api/v1` và giới hạn phiên bản

Theo tài liệu chính thức Prometheus, HTTP API ổn định được phục vụ dưới prefix:

```text
http://<prometheus-host>:9090/api/v1
```

Ví dụ các endpoint thường dùng:

| Endpoint | Mục đích | Dạng `data` điển hình |
| --- | --- | --- |
| `GET/POST /api/v1/query` | Đánh giá PromQL tại **một thời điểm** | `{resultType, result}` |
| `GET/POST /api/v1/query_range` | Đánh giá PromQL qua nhiều thời điểm | `{resultType:"matrix",result:[...]}` |
| `GET/POST /api/v1/series` | Tìm labelsets của series | Mảng các object nhãn |
| `GET/POST /api/v1/labels` | Liệt kê tên nhãn | Mảng chuỗi |
| `GET /api/v1/label/<name>/values` | Liệt kê giá trị của một nhãn | Mảng chuỗi |
| `GET /api/v1/targets` | Thông tin targets/discovery/scrape | Object các nhóm target |
| `GET /api/v1/alerts` | Các alert instances hiện tại | Object danh sách alerts |
| `GET /api/v1/rules` | Recording/alerting rule groups | Object danh sách groups |
| `GET /api/v1/status/buildinfo` | Build/version server | Object build information |
| `GET /api/v1/status/tsdb` | Thống kê index/cardinality TSDB | Object thống kê |

**Không phải mọi endpoint đều hỗ trợ cả GET và POST**, và mỗi endpoint có params/schemas khác nhau. Một request `GET` hợp lệ ở `/query` không chứng minh endpoint `/targets` cũng nhận cùng `query` parameter.

### OpenAPI specification ở các bản mới

Prometheus hiện có tài liệu máy đọc được tại:

```text
GET /api/v1/openapi.yaml
GET /api/v1/openapi.yaml?openapi_version=3.2
```

Mặc định API specification có thể trả OpenAPI 3.1; tùy chọn `3.2` cung cấp các mô tả bổ sung ở phiên bản hỗ trợ. **Đây là tính năng theo phiên bản server**; không khẳng định mọi Prometheus 2.x/3.x đều cung cấp endpoint hoặc thông số mới giống trang `latest`.

### Prefix `v1` không có nghĩa body không bao giờ mở rộng

Hợp đồng cho phép **bổ sung tương thích ngược** dưới `/api/v1`. Client nên:

- Chấp nhận **các field JSON mới** không biết trước, thay vì fail khi gặp field thừa.
- Phân nhánh bằng `status`, `resultType` và những field thực sự cần dùng.
- Không giả định object JSON có thứ tự key cố định.
- Kiểm tra version khi dùng endpoint experimental, query flags hoặc tính năng mới.

## 4. Envelope thành công: `status` và `data`

Với các API JSON tiêu chuẩn, cấu trúc chung:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

Ví dụ này là **thành công với kết quả vector rỗng**. Nó **không có nghĩa server lỗi**, cũng **không có nghĩa metric phải có giá trị 0**.

### Những trường cơ bản

| Field | Kiểu thường gặp | Ý nghĩa |
| --- | --- | --- |
| `status` | String | `"success"` hoặc `"error"` |
| `data` | Tùy endpoint | Nội dung dữ liệu trả về; query endpoint có `resultType` và `result` |
| `errorType` | String (khi lỗi) | Nhóm lỗi giúp phân loại |
| `error` | String (khi lỗi) | Thông điệp chi tiết, hữu ích khi debug |
| `warnings` | Mảng chuỗi (tùy chọn) | Có vấn đề nhưng request **vẫn có dữ liệu trả về** |
| `infos` | Mảng chuỗi (tùy chọn) | Chú thích mức thông tin về vấn đề query có thể xảy ra |

**Không có `warnings`/`infos` không nên được diễn giải là “mảng rỗng có bảo đảm”.** Hai field này **tùy chọn**, có thể hoàn toàn không xuất hiện. Client nên đọc theo kiểu `response.warnings ?? []` thay vì mặc định luôn có.

### JSON object không phải Prometheus exposition text

Endpoint `/metrics` của exporter dùng format exposition text/OpenMetrics/protobuf tùy negotiation, **không** tuân theo JSON envelope của `/api/v1/query`. Tương tự, các health endpoints `/-/healthy` và `/-/ready` không phải endpoint `/api/v1` nên **không nên parse chúng như query JSON**.

## 5. Envelope lỗi: `status="error"`, `errorType`, `error`

Khi request đến API handler nhưng input không hợp lệ hoặc query không thực thi được, Prometheus dùng phản hồi JSON lỗi:

```json
{
  "status": "error",
  "errorType": "bad_data",
  "error": "Ví dụ minh họa: tham số query không hợp lệ"
}
```

**Đây là payload minh họa cấu trúc**, không phải thông báo lỗi nguyên văn cố định của Prometheus. Giá trị `errorType`/`error` cụ thể phụ thuộc endpoint, server version và nguyên nhân.

### `data` có thể vẫn có mặt khi `status="error"`

Tài liệu API nêu `data` có thể chứa dữ liệu bổ sung **ngay trong response lỗi**. Do đó không thể dùng logic:

```text
Nếu có data => request thành công.
```

Thay bằng:

```text
Nếu status == "success" => đánh giá data + warnings + infos.
Nếu status == "error"   => xử lý lỗi theo errorType/error,
                          data (nếu có) chỉ là thông tin bổ sung.
Nếu status khác          => lỗi hợp đồng / version / proxy.
```

**Không coi error response chứa `data` là kết quả hoàn chỉnh** để cập nhật SLO/alert. Một số loại lỗi có thể kèm thông tin chẩn đoán, nhưng hệ thống không nên “salvage” một kết quả thiếu xác thực và ghi thành số liệu tốt.

## 6. HTTP status code khác với `status` trong JSON

Các HTTP codes mà tài liệu Prometheus mô tả cho API:

| HTTP code | Ý nghĩa API | Cách client nên phản ứng |
| --- | --- | --- |
| **2xx** | Request tới API thành công | Parse JSON và xác minh `status="success"` |
| **400 Bad Request** | Thiếu/sai tham số | Sửa query params, URL encoding hoặc kiểu giá trị |
| **422 Unprocessable Entity** | Expression không thể thực thi | Sửa PromQL/vector matching/giới hạn thực thi tùy error |
| **503 Service Unavailable** | Query bị timeout hoặc hủy | Kiểm tra server load/timeout; retry có giới hạn khi thích hợp |
| **Khác 2xx** | Có thể lỗi trước khi tới API handler | Không giả định body là JSON Prometheus |

Một ví dụ `503` do API handler trả:

```json
{
  "status": "error",
  "errorType": "timeout",
  "error": "Ví dụ minh họa: truy vấn vượt giới hạn thời gian"
}
```

**Không mặc định mọi HTTP 503 đều có `errorType="timeout"`.** Proxy, gateway, load balancer hoặc server có thể trả body HTML/text khi request chưa đến handler.

### Bẫy: chỉ kiểm HTTP 200 là chưa đủ

Hai bước kiểm tra cần làm:

1. **Transport/protocol:** HTTP code thuộc 2xx? Content-Type và body có dạng JSON API mong đợi?
2. **Application contract:** `status` có là `"success"`? Có `data` tương ứng endpoint không? `warnings`/`infos` nói gì?

Client nên báo lỗi có cấu trúc gồm `HTTP status`, `errorType`, phần thông điệp `error` đã làm sạch và request identifier nội bộ nếu có. **Không log Authorization header, cookie, query chứa secret hoặc nội dung nhạy cảm**.

## 7. `warnings` và `infos`: dữ liệu vẫn có thể trả ra nhưng phải đọc cảnh báo

Ví dụ payload minh họa:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"job": "api", "instance": "api-1"},
        "value": [1704067200, "0.27"]
      }
    ]
  },
  "warnings": [
    "Ví dụ minh họa: một phần dữ liệu không thể sử dụng"
  ],
  "infos": [
    "Ví dụ minh họa: có mẫu cần kiểm tra cách truy vấn"
  ]
}
```

**Hai chuỗi cảnh báo chỉ là ví dụ**, không trích nguyên văn từ Prometheus. Trường hợp thật có thể bao gồm vấn đề về native histogram sample types, dữ liệu remote, phép tổng hợp hoặc chú thích nội suy.

### Vì sao “success + warnings” cần chính sách riêng?

- `status="success"`: request đã xử lý xong và có thể có kết quả.
- `warnings`: một số vấn đề **không cản trở toàn bộ việc thực thi**; `data` vẫn chứa dữ liệu thu thập được.
- `infos`: chú thích mức thông tin về rủi ro/khả năng nhầm lẫn, có thể cả false positive.

Không được đồng nhất `warnings` với `error`. Tuy nhiên với báo cáo kiểm toán/SLO, có thể cần quy định rằng **warning về thiếu sample quan trọng khiến kết quả không đủ điều kiện để kết luận**.

| Ngữ cảnh | Khi có warnings |
| --- | --- |
| Grafana dashboard điều tra | Hiển thị giá trị **và** một chỉ dấu cảnh báo |
| Automation post-deploy | Có thể ghi `degraded` và yêu cầu đối chiếu nếu warning liên quan |
| Tính SLO/budget chính thức | Không bỏ qua khi có khả năng incomplete data |
| Truy vấn thử nghiệm native histogram | Kiểm tra sample type, schema, series bị loại |

**Không tự coi mọi info annotation là incident production**. Phân loại theo nội dung, endpoint, mức ảnh hưởng và phiên bản.

## 8. Instant query: `GET /api/v1/query`

Endpoint:

```http
GET /api/v1/query?query=up
```

Các params phổ biến:

| Param | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `query` | PromQL expression cần đánh giá | `up{job="api"}` |
| `time` | Mốc evaluation, tùy chọn | `2024-01-01T00:00:00Z` hoặc `1704067200` |
| `timeout` | Timeout dương, tối đa theo cấu hình server | `10s` |
| `limit` | Giới hạn số series trả về với vector/matrix | `1000` |
| `lookback_delta` | Override lookback của **request này** | `5m` |
| `stats` | Có thể yêu cầu statistics của query | `true` hoặc `all` |

Các tham số nâng cao như `cost`, `max_series` và `max_samples_read` chỉ có tác dụng trên những phiên bản/cấu hình có bật tính năng `query-cost`. Không đưa chúng vào code dùng với mọi Prometheus mà không kiểm tra server version.

### Ví dụ ổn định bằng biểu thức không cần metrics từ TSDB

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(1)' \
  --data-urlencode 'time=2024-01-01T00:00:00Z'
```

Kết quả JSON về cấu trúc tương tự:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {"metric": {}, "value": [1704067200, "1"]}
    ]
  }
}
```

`vector(1)` tạo một phần tử **không nhãn**; nó không đọc một metric từ TSDB. Vì dùng evaluation time cố định, example có thể kiểm tra dễ dàng trên Prometheus hỗ trợ PromQL chuẩn.

**Khác biệt quan trọng:** nếu gọi `query=up` mà không thấy series, nó có thể là vector `[]`. Việc HTTP request thành công không làm một target vốn không tồn tại xuất hiện.

## 9. Range query: `GET /api/v1/query_range`

Endpoint này đánh giá **cùng biểu thức instant-vector** qua một dãy evaluation times:

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=vector(1)' \
  --data-urlencode 'start=2024-01-01T00:00:00Z' \
  --data-urlencode 'end=2024-01-01T00:00:30Z' \
  --data-urlencode 'step=15s'
```

Kết quả về dạng:

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {},
        "values": [
          [1704067200, "1"],
          [1704067215, "1"],
          [1704067230, "1"]
        ]
      }
    ]
  }
}
```

### Ba mốc quan trọng

- `start`: evaluation timestamp bắt đầu, **inclusive**.
- `end`: evaluation timestamp cuối, **inclusive** nếu nằm trên nhịp step.
- `step`: độ phân giải **của truy vấn**, dạng duration như `15s` hoặc số giây dạng float.

`step=15s` **không yêu cầu Prometheus scrape mỗi 15 giây**. Prometheus đánh giá tại các mốc truy vấn, sử dụng sample nguồn được chọn theo lookback/range selector và staleness.

### Cửa sổ truy vấn khác cửa sổ `rate`

```promql
sum by (job) (
  rate(http_requests_total[5m])
)
```

Khi gọi `query_range` trên biểu thức này:

- `step=30s` quyết định mỗi **30 giây** tạo một điểm trên biểu đồ.
- `[5m]` quyết định mỗi điểm dùng **5 phút dữ liệu Counter nguồn** để tính rate.

Không lấy số điểm trong response matrix làm **số scrapes đã thu thập**, càng không lấy nó làm **số requests**.

## 10. `data.resultType`: quyết định parser phải đọc kiểu gì

Với hai endpoint query, `data` thường là:

```json
{
  "resultType": "vector",
  "result": []
}
```

`resultType` có một trong bốn kiểu PromQL:

| `resultType` | Ngữ nghĩa | `result` |
| --- | --- | --- |
| `vector` | Instant vector, nhiều time series tại một evaluation time | Array của các phần tử `{metric,value}` hoặc `{metric,histogram}` |
| `matrix` | Các series có dãy samples qua nhiều mốc | Array của `{metric,values}` và/hoặc `{metric,histograms}` |
| `scalar` | Một giá trị số ở một mốc | Pair `[timestamp,"value"]` |
| `string` | Giá trị string ở một mốc | Pair `[timestamp,"string"]` |

Ví dụ `time()` trả **scalar**; `vector(time())` trả **vector**. Một instant query không phải lúc nào cũng trả vector, do đó không thể hard-code `result[0].metric` cho mọi `/api/v1/query`.

Với `query_range`, output của biểu thức được biểu diễn dưới dạng `matrix` theo các bước evaluation. Client nên kiểm tra **endpoint lẫn `resultType`** trước khi lập biểu đồ.

## 11. `vector`: mỗi phần tử có `metric` và `value`

Ví dụ phản hồi giả định của query `up{job="api"}`:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "api",
          "instance": "api-1:8080"
        },
        "value": [1704067200, "1"]
      },
      {
        "metric": {
          "__name__": "up",
          "job": "api",
          "instance": "api-2:8080"
        },
        "value": [1704067200, "0"]
      }
    ]
  }
}
```

**Đây là ví dụ JSON minh họa**, không khẳng định hệ thống có các targets này vào ngày 2024-01-01.

Phân tích một phần tử:

- `metric`: object chứa **tên metric nếu được giữ dưới `__name__`** và các nhãn thường.
- `value[0]`: Unix timestamp của sample kết quả, tính **bằng giây**.
- `value[1]`: giá trị sample được gửi dưới dạng **chuỗi**.

Một vector có thể chứa nhiều series theo `job`, `instance`, `cluster` hoặc các nhãn khác. **Đừng dựa vào thứ tự phần tử vector**, vì API không bảo đảm thứ tự cố định trừ khi biểu thức PromQL có sort thích hợp.

### Có thể mất `__name__` mà kết quả hoàn toàn đúng

```promql
up{job="api"} * 100
```

Kết quả có thể chứa:

```json
{
  "metric": {"job":"api","instance":"api-1:8080"},
  "value": [1704067200, "100"]
}
```

Tên metric bị bỏ do phép arithmetic, **không phải API làm rơi dữ liệu**. Nếu muốn label hiển thị ổn định trong Grafana, dùng `job/instance` hoặc tạo recording rule cho đại lượng mới.

## 12. `matrix`: một phần tử có nhiều `values` theo thời gian

`matrix` thường đến từ `query_range`:

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {"__name__":"up","job":"api","instance":"api-1:8080"},
        "values": [
          [1704067200, "1"],
          [1704067215, "1"],
          [1704067230, "0"]
        ]
      },
      {
        "metric": {"__name__":"up","job":"api","instance":"api-2:8080"},
        "values": [
          [1704067200, "1"],
          [1704067215, "1"],
          [1704067230, "1"]
        ]
      }
    ]
  }
}
```

### Phân biệt schema với `vector`

| Vector | Matrix |
| --- | --- |
| Một `value` pair trên một series tại evaluation time | Mảng `values` nhiều pairs trên một series |
| `resultType="vector"` | `resultType="matrix"` |
| Thường cho instant query | Thường cho range query |
| Không cần `start/end/step` | `query_range` cần `start/end/step` |

### Không suy rằng mọi series có số điểm bằng nhau

Một series có thể được tạo muộn hơn, mất dữ liệu, bị stale hoặc không thỏa biểu thức ở tất cả các bước. Vì vậy trong một matrix:

- Series A có thể có ba điểm.
- Series B có thể chỉ có một điểm.
- Series C có thể **không xuất hiện** trong result.

Client không nên lấy `result[0].values.length` làm số điểm chung cho toàn bộ series. Hãy align theo **timestamp** và biểu diễn missing data theo chính sách, không tự thêm 0.

## 13. `scalar` và `string`: không có object `metric`

### Scalar

Truy vấn:

```promql
time()
```

Nếu evaluate tại 2024-01-01 00:00:00 UTC, phản hồi có dạng:

```json
{
  "status": "success",
  "data": {
    "resultType": "scalar",
    "result": [1704067200, "1704067200"]
  }
}
```

Số đầu là timestamp của điểm được trả; số dạng chuỗi thứ hai là **giá trị biểu thức**. Với `time()` hai số trùng nhau trong ví dụ này **vì biểu thức trả evaluation time**, không phải vì mọi scalar có value bằng timestamp.

### String

Theo hợp đồng result format, `string` có dạng:

```json
{
  "status": "success",
  "data": {
    "resultType": "string",
    "result": [1704067200, "example"]
  }
}
```

Đây là **ví dụ schema**, không phải khẳng định một truy vấn PromQL số thông thường sẽ trả string. Client tổng quát phải có nhánh xử lý `string` khi endpoint trả kiểu này, nhưng phần lớn các truy vấn metrics thực tế là vector, matrix hoặc scalar.

**Không viết parser luôn dùng `response.data.result[0].metric`**: scalar/string có `result[0]` là **timestamp**, không phải một object time series.

## 14. Native histogram: `histogram` và `histograms` khác `value`

Prometheus hỗ trợ native histogram samples. Trong HTTP query response:

- Với **instant vector**, một phần tử có thể dùng `histogram: [timestamp, histogram_object]` thay cho `value`.
- Với **matrix**, một phần tử có thể dùng `histograms: [[timestamp, histogram_object], ...]` thay cho hoặc cùng với `values` ở các timestamp khác nhau.
- **Tại một timestamp trên cùng series**, chỉ có một loại sample: float **hoặc** histogram.

Ví dụ JSON **minh họa schema**, không phải kết quả Prometheus cụ thể của client library:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"__name__":"http_request_duration_seconds","job":"api"},
        "histogram": [
          1704067200,
          {
            "count": "3",
            "sum": "0.7",
            "buckets": [
              [0, "0.1", "0.2", "2"],
              [0, "0.2", "0.4", "1"]
            ]
          }
        ]
      }
    ]
  }
}
```

Hợp đồng `histogram_object` gồm `count`, `sum` và `buckets`. Mỗi phần tử bucket mô tả quy tắc biên, biên trái, biên phải và bucket count.

| Bucket rule | Biên trái | Biên phải |
| --- | --- | --- |
| `0` | Mở (exclusive) | Đóng (inclusive) |
| `1` | Đóng | Mở |
| `2` | Mở | Mở |
| `3` | Đóng | Đóng |

### Bẫy khi nâng cấp client

Một parser chỉ biết `metric.value[1]` sẽ lỗi hoặc bỏ qua native histogram. Khi cần đọc histogram:

1. Kiểm tra `resultType`.
2. Kiểm tra có `value` hay `histogram` đối với vector.
3. Kiểm tra có `values` hay `histograms` đối với matrix.
4. Kiểm tra khả năng thư viện/Grafana/remote backend hỗ trợ sample types.
5. Không áp `Number(sample.histogram)` như thể đó là float.

Với mục tiêu p95, không nhất thiết tự parse buckets: có thể yêu cầu Prometheus tính ra **float** qua `histogram_quantile()`, nếu truy vấn được thiết kế đúng.

## 15. Timestamp và sample value: số hay chuỗi?

Tài liệu Prometheus định nghĩa:

- **Timestamp input**: RFC3339 hoặc Unix timestamp **bằng giây**, có thể có phần thập phân.
- **Timestamp output**: Unix timestamp **bằng giây** dưới dạng JSON number.
- **Float sample value**: JSON **string**, để hỗ trợ các giá trị đặc biệt mà JSON không mô tả như number (`NaN`, `Inf`, `-Inf`).

Ví dụ:

```json
{
  "metric": {"job":"api","instance":"api-1"},
  "value": [1704067200.125, "12.5"]
}
```

Trong đó:

- `1704067200.125` là **seconds since Unix epoch** với phần mili-giây.
- `"12.5"` là **chuỗi**, có ý nghĩa số khi client diễn giải.

### Không dùng JavaScript `Date` trực tiếp với Unix seconds

JS `Date` nhận **mili-giây**:

```javascript
const tsSeconds = 1704067200.125;
const iso = new Date(tsSeconds * 1000).toISOString();
// 2024-01-01T00:00:00.125Z
```

Nếu quên nhân 1000, ngày sẽ gần năm 1970 và dễ bị hiểu nhầm là Prometheus có clock skew.

### Giá trị đặc biệt và NaN

```text
Nếu sample.value[1] là "NaN":
  Không được render như 0.
Nếu sample.value[1] là "Inf" hoặc "-Inf":
  Không được gọi JSON.parse lại trên field ấy như JSON number.
Nếu sample không có:
  Không được tạo sample giả có value=0.
```

Lý tưởng, client giữ raw string để phục vụ debug và dùng bộ parse rõ ràng khi cần tính toán; kiểm tra `Number.isFinite`/kiểu đặc biệt trước khi charting. **Không ép “non-finite = 0”** vì nó che SLO/telemetry errors.

## 16. HTTP API `data` không phải lúc nào cũng chứa `resultType`

Ví dụ:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/labels'

curl -fsS 'http://127.0.0.1:9090/api/v1/label/job/values'

curl -fsSG 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up'
```

Một kết quả `/labels` có thể là:

```json
{
  "status": "success",
  "data": ["__name__", "instance", "job"]
}
```

Một kết quả `/label/job/values` có thể là:

```json
{
  "status": "success",
  "data": ["api", "node", "prometheus"]
}
```

Một kết quả `/series` có thể là:

```json
{
  "status": "success",
  "data": [
    {"__name__":"up","job":"api","instance":"api-1:8080"},
    {"__name__":"up","job":"api","instance":"api-2:8080"}
  ]
}
```

**Đó là ví dụ có dữ liệu giả định**: ba endpoint thành công đều có `status/data`, nhưng `data` là **array**, không có `resultType`. `/targets`, `/rules`, `/alerts` và `/status/buildinfo` lại trả các **object khác nhau**.

### Danh sách series không bảo đảm có sample hiện tại

`/series` và các metadata endpoints có thể trả labelsets **của series không có sample trong thời gian được chọn**, hoặc metadata từ series đã bị xóa samples. Phạm vi metadata bổ sung có thể thay đổi theo implementation. Không dùng “xuất hiện trong `/series`” như bằng chứng “target đang live và scrape thành công”.

Để kiểm tra sức khỏe mục tiêu, dùng đúng nguồn `/targets` và query `up` tại evaluation time, cùng với service discovery/target inventory mong đợi.

## 17. Query params lặp lại và URL encoding

Tên tham số có thể lặp lại được tài liệu API đánh dấu bằng `[]`, ví dụ `match[]`.

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="api"}' \
  --data-urlencode 'match[]=process_start_time_seconds{job="prometheus"}' \
  --data-urlencode 'start=2024-01-01T00:00:00Z' \
  --data-urlencode 'end=2024-01-02T00:00:00Z'
```

Hai `match[]` được hiểu là **hai selector**. Nếu tự xây query string:

```text
match%5B%5D=up%7Bjob%3D%22api%22%7D
```

đó là cách URL encoding những ký tự đặc biệt `[]{}="`. **Không bắt người dùng tự encode bằng tay** nếu thư viện HTTP hoặc `curl --data-urlencode` đã có chức năng đó.

### Tại sao cần encoding đúng?

PromQL thường chứa dấu `{ } [ ] ( ) = ~ + / &` và khoảng trắng. Ký tự `&` trong URL có nghĩa phân tách parameters, dấu `+` có thể được giải mã thành khoảng trắng trong form encoding, và dấu `#` bắt đầu URL fragment. Câu query bị cắt/sửa nghĩa có thể trả **HTTP 400** hoặc một kết quả khác với mong muốn.

**Không nối chuỗi URL** từ biểu thức PromQL chưa encode, đặc biệt khi biểu thức được xây từ tham số đầu vào của người dùng.

## 18. Dùng POST với form encoding khi truy vấn dài

Prometheus hỗ trợ POST cho các endpoint query, gửi params trong body với:

```http
Content-Type: application/x-www-form-urlencoded
```

Ví dụ:

```bash
curl -fsS -X POST 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total[5m]))' \
  --data-urlencode 'time=2024-01-01T00:00:00Z' \
  --data-urlencode 'timeout=10s'
```

POST có lợi khi query rất dài, tránh giới hạn độ dài URL của client/proxy. **Không tự chuyển sang JSON body** kiểu:

```json
{
  "query": "up",
  "time": "2024-01-01T00:00:00Z"
}
```

vì endpoint `/query` được mô tả nhận **URL-encoded form parameters**, không phải hợp đồng JSON POST body này.

### POST query không có nghĩa “ghi vào TSDB”

`POST /api/v1/query` dùng POST để **truyền query parameters**; bản chất vẫn là truy vấn. Các management/write endpoints khác có quyền hạn và rủi ro riêng, không suy rằng “mọi POST của Prometheus là read-only”.

## 19. `query_range` không phải endpoint raw sample export

Query range:

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(http_requests_total{job="api"}[5m])' \
  --data-urlencode 'start=2024-01-01T00:00:00Z' \
  --data-urlencode 'end=2024-01-01T01:00:00Z' \
  --data-urlencode 'step=30s'
```

Trả các **kết quả PromQL ở mỗi evaluation step**, không phải tất cả raw samples mà TSDB đang giữ. Một metric scrape mỗi 15 giây nhưng range query step 30 giây sẽ có **ít mốc evaluation hơn**.

Muốn xem raw samples trong một cửa sổ ở mức truy vấn, có thể dùng một **range selector** như `metric[5m]` trong instant query và nhận result matrix; nhưng không được nhầm đó với một API “export toàn bộ TSDB” có bảo đảm paging/continuation. Truy vấn nhiều series và cửa sổ rộng có thể đụng query limits và retention.

### Thời điểm evaluation và sample timestamp

Ở một instant query:

```promql
time() - timestamp(up{job="api"})
```

giá trị cho biết độ cũ **của sample được chọn** so với evaluation time. API thành công có thể trả vector rỗng nếu target stale hoặc nằm ngoài lookback, dù dữ liệu lịch sử vẫn còn trong TSDB.

## 20. `limit`, `timeout`, `lookback_delta` và query statistics

### `limit` không phải lệnh giảm số mẫu đọc

`limit=100` giới hạn **số series trả về** cho vector/matrix, không phải số samples trong mỗi series và **không đảm bảo query engine tiết kiệm toàn bộ công tính toán**. Nếu kết quả bị truncate, dashboard có thể tưởng chỉ tồn tại 100 targets.

### `timeout` không nâng giới hạn server

`timeout=30s` chỉ là yêu cầu; server áp giới hạn timeout hiệu dụng và client/network có timeout riêng. Nếu server có giới hạn thấp hơn, tham số lớn hơn **không ép** được query chạy lâu hơn. Tương tự, client có thể tự hủy kết nối trước khi Prometheus hoàn tất.

### `lookback_delta` có tác động ngữ nghĩa

`lookback_delta` thay lookback **cho request đó**. Tăng lookback có thể khiến một sample cũ xuất hiện trong instant query khi không có stale marker, nhưng **không làm exporter scrape mới** và không khôi phục mẫu đã bị từ chối ingest. Không dùng nó để che incident telemetry.

### `stats` và profile chi phí

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up' \
  --data-urlencode 'stats=all'
```

Các phiên bản hỗ trợ có thể trả `data.stats` gồm thống kê thời gian query, samples read/touched và thông tin theo bước. **Đây là field bổ sung**, parser chuẩn phải tiếp tục đọc `data.resultType`/`data.result` bình thường.

Các tính năng `query_cost`, `query_range_cost`, `cost=true`, giới hạn `max_series`/`max_samples_read` có thể cần flag `query-cost` và có sự khác biệt theo phiên bản. Đừng coi chúng là requirement bắt buộc của HTTP API v1 ở mọi server.

## 21. Trường hợp ngoại lệ: không phải mọi endpoint hiện đại đều dùng một JSON object

Các **endpoint JSON tiêu chuẩn** của `/api/v1` dùng envelope `{status,data,...}`. Tuy nhiên, trong các bản mới có thể có **endpoint experimental phục vụ stream** với format riêng.

Ví dụ nhóm **experimental search API**, khi bật `--enable-feature=search-api`, có thể trả:

```text
Content-Type: application/x-ndjson

{"results":[{"name":"http_requests_total","type":"counter","help":"Total HTTP requests."}]}
{"status":"success","has_more":false}
```

Đó là **newline-delimited JSON (NDJSON)**, không phải một object envelope duy nhất. Một lỗi giữa lúc stream có thể xuất hiện ở dòng cuối; lỗi trước khi bắt đầu stream có thể là JSON error envelope thông thường.

**Bài học kiến trúc:** Hợp đồng luôn gắn với **endpoint + content type + version**. Không khẳng định rằng mọi URL bắt đầu bằng `/api/v1` buộc phải có `body.data` giống `/query`.

Khi xây generic client, áp envelope parser cho những endpoint đã xác định dùng JSON envelope và áp **stream parser riêng** cho những endpoint experimental mà mình thực sự bật.

## 22. Lỗi do proxy, authentication, TLS và network: không chắc có JSON

Một reverse proxy hoặc ingress đặt trước Prometheus có thể trả:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html

<html><body>Bad Gateway</body></html>
```

Hoặc:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"message":"Unauthorized"}
```

**Hai ví dụ này không phải JSON response do Prometheus API handler tạo ra.** Một client mà viết thẳng `response.json().errorType` sẽ nhận `undefined` hoặc crash.

### Một số nguyên nhân thường gặp

| Lớp lỗi | Triệu chứng | Hướng chẩn đoán |
| --- | --- | --- |
| DNS/TCP | Connection refused, timeout | Host, port, service discovery/network policy |
| TLS | Certificate validation failed | CA/trust store, hostname, expiry |
| AuthN/AuthZ | 401/403 | Credentials, reverse proxy, RBAC |
| Proxy/ingress | 502/504, HTML body | Upstream routing, server load/timeout |
| API input | 400 và JSON lỗi | Thiếu/sai query/start/end/step |
| Query execution | 422 và JSON lỗi | PromQL, vector matching, query-cost limits |
| Server query timeout | 503 và JSON lỗi (nếu tới handler) | Query complexity, timeout và server health |

### Không tắt xác thực TLS để “fix”

Không dùng `curl -k` hoặc `verify=False` làm lời giải mặc định. Trong production, kết nối phải xác minh chứng chỉ theo CA/hostname phù hợp và có cách quản lý credentials an toàn. Đừng đưa bearer token trong tài liệu, logs, query parameter hoặc screenshot.

## 23. Thuật toán client robust: kiểm HTTP, parse body và phân loại lỗi

Một client dành cho automation nên có luồng xử lý:

```mermaid
flowchart TD
    A["Gửi HTTP request<br/>timeout + URL/form encoding"] --> B{"Có HTTP response?"}
    B -->|Không| N["TransportError<br/>DNS / TLS / timeout / canceled"]
    B -->|Có| C{"Content type / body<br/>có parse JSON được?"}
    C -->|Không| P["NonPrometheusResponse<br/>proxy/HTML/text"]
    C -->|Có| D{"Envelope.status"}
    D -->|error| E["APIError<br/>HTTP code + errorType + error"]
    D -->|success| F{"HTTP status 2xx<br/>và endpoint schema đúng?"}
    D -->|khác| Q["Protocol/SchemaError"]
    F -->|Không| Q
    F -->|Có| G["Đọc warnings/infos"]
    G --> H["Đọc data theo endpoint/resultType"]
    H --> I["Success / Empty / Degraded<br/>theo chính sách"]
```

**Pseudocode**, không phụ thuộc thư viện:

```text
request = build_request(method, endpoint, encoded_parameters)
response = send_with_transport_timeout(request)
if network_error:
    return TransportError(cause)

if endpoint_expects_ndjson:
    return parse_ndjson_contract(response)  # chỉ cho endpoint đã biết

parsed = parse_json_if_possible(response.body)
if parsed is not an object:
    return HttpOrProxyError(response.status, safe_body_excerpt)

if parsed.status == "error":
    return ApiError(
        http_status=response.status,
        type=parsed.errorType,
        message=parsed.error,
        extra=parsed.data if present
    )

if response.status is not 2xx or parsed.status != "success":
    return ProtocolError(response.status, parsed.status)

assert_schema_for_endpoint(parsed.data)
warnings = parsed.warnings or []
infos = parsed.infos or []
return Success(data=parsed.data, warnings=warnings, infos=infos)
```

### Phân loại thành công thành ba trạng thái nội bộ

Một hệ thống dashboard có thể tự xây các trạng thái:

| Trạng thái nội bộ | Khi nào? | Ví dụ |
| --- | --- | --- |
| `SUCCESS_WITH_DATA` | `status=success`, result có mẫu và không warning cản trở | `up` có hai targets |
| `SUCCESS_EMPTY` | `status=success` nhưng result rỗng | Metric chưa instrument hoặc stale |
| `SUCCESS_DEGRADED` | `status=success`, có warning quan trọng | Một số series bị bỏ |
| `API_ERROR` | `status=error` | bad_data/execution/timeout |
| `TRANSPORT_ERROR` | Không có JSON API hợp lệ | TLS, proxy 502, DNS |

Những tên là **định nghĩa nội bộ minh họa**, không phải các giá trị `status` chính thức của Prometheus. Chỉ có `"success"` và `"error"` là giá trị `status` được tài liệu API nêu.

## 24. Ví dụ parser với JavaScript: xử lý envelope cơ bản

Đây là ví dụ **Node.js có `fetch`**, chạy trong môi trường client tin cậy đã có quyền gọi Prometheus; nó không phải code sẽ được thực thi trong bài học.

```javascript
async function queryInstant(baseUrl, expression, evalTime) {
  const url = new URL('/api/v1/query', baseUrl);
  url.searchParams.set('query', expression);
  if (evalTime !== undefined) {
    url.searchParams.set('time', String(evalTime));
  }

  let response;
  try {
    response = await fetch(url, {
      signal: AbortSignal.timeout(10000),
      headers: { Accept: 'application/json' }
    });
  } catch (cause) {
    throw new Error('TRANSPORT_ERROR', { cause });
  }

  let body;
  try {
    body = await response.json();
  } catch (cause) {
    throw new Error(
      'NON_JSON_RESPONSE: HTTP ' + response.status,
      { cause }
    );
  }

  if (!body || typeof body !== 'object') {
    throw new Error('INVALID_API_ENVELOPE');
  }

  if (body.status === 'error') {
    const kind = String(body.errorType || 'unknown');
    throw new Error(
      'PROMETHEUS_API_ERROR: HTTP ' + response.status + ' / ' + kind
    );
  }

  if (!response.ok || body.status !== 'success') {
    throw new Error('UNEXPECTED_API_STATUS: ' + response.status);
  }

  if (!body.data || typeof body.data !== 'object') {
    throw new Error('INVALID_QUERY_DATA');
  }

  if (!['vector', 'matrix', 'scalar', 'string']
       .includes(body.data.resultType)) {
    throw new Error('UNKNOWN_RESULT_TYPE');
  }

  return {
    resultType: body.data.resultType,
    result: body.data.result,
    warnings: Array.isArray(body.warnings) ? body.warnings : [],
    infos: Array.isArray(body.infos) ? body.infos : []
  };
}
```

### Những điểm được và chưa được của ví dụ

**Được:** encode query params bằng `URLSearchParams`, kiểm transport, parse JSON, phân biệt API error và success, giữ `warnings`/`infos`.

**Chưa đầy đủ để dùng thẳng production:** chưa validate shape `result` theo từng kiểu; chưa log/sanitize request context; chưa thiết kế retry/backoff; chưa xử lý authentication, proxy và chuẩn hóa timezone; `AbortSignal.timeout` cần Node/runtime hỗ trợ.

Với client production, nên dùng thư viện HTTP/Prometheus API thích hợp và có **schema tests**. Đừng đặt Prometheus URL do người dùng nhập vào client server-side mà không có allowlist, tránh SSRF.

## 25. Retry, timeout, error budget và tải truy vấn

### Retry có kiểm soát

- `400` do tham số sai: **không retry nguyên request**; phải sửa input.
- `422` do truy vấn không thực thi được: thường phải sửa PromQL/giảm complexity, không retry vô hạn.
- `503` hoặc lỗi network tạm thời: **có thể** retry một số lần với exponential backoff + jitter nếu endpoint/idempotency cho phép.
- `429` từ proxy/rate limit: áp chính sách proxy, chú ý `Retry-After` nếu có.

### Dùng timeout ở ba tầng

1. **Client transport timeout**: ví dụ 10 giây cho dashboard nhanh.
2. **HTTP API `timeout`**: yêu cầu timeout query, không vượt quyền cấu hình server.
3. **Server/proxy limits**: query timeout, concurrency, URL/body limits, rate limit.

Nếu client timeout 5s nhưng Prometheus cho phép 30s, client có thể hủy trước khi server trả kết quả. Một truy vấn mất 30s trên server không có nghĩa “Prometheus down”, mà có thể quá nhiều series hoặc range quá dài.

### Tránh biến quan sát thành nguyên nhân sự cố

Một dashboard polling các range queries 30 ngày với `step=1s` có thể tạo tải rất lớn. Nên:

- Chọn `step` phù hợp độ phân giải thực cần thiết.
- Dùng recording rules cho biểu thức truy vấn lặp lại, đã QA ngữ nghĩa.
- Giới hạn số series, độ dài cửa sổ và số concurrent queries.
- Theo dõi query timings/stats, memory/CPU và TSDB health.
- Cấu hình rate limiting ở proxy nếu cần.

**Không dùng retry vô hạn** khi query 503: nó có thể khuếch đại overload đang gây timeout.

## 26. Các nhầm lẫn về ý nghĩa kết quả API

| Hiện tượng | Diễn giải đúng | Diễn giải sai |
| --- | --- | --- |
| HTTP 200, `status=success`, `result=[]` | Query hợp lệ, không có series được chọn | “Mọi target đều up và có 0 lỗi” |
| HTTP 200, `status=success`, `warnings` khác rỗng | Có dữ liệu nhưng có vấn đề cần đọc | “Vì 200 nên dữ liệu chắc đầy đủ” |
| `up=0` có trong vector | Target còn theo dõi, scrape thất bại | Metric target hoàn toàn không tồn tại |
| Không có series `up` cho job | Selector rỗng/target stale/mất discovery | Chắc chắn có `up=0` |
| `/series` có labelset | Metadata/index cho biết đã có identity | Series chắc đang live hiện tại |
| `value[1]="NaN"` | Non-finite sample | Số 0 |
| `resultType="scalar"` | Một pair timestamp/value | Mảng các `{metric,value}` |
| `resultType="matrix"` | Samples của kết quả qua các bước | Tập raw scrapes đầy đủ |
| Native sample có `histogram` | Composite histogram, không phải float | Truy cập `value[1]` được |
| HTTP 502 HTML | Lỗi proxy/upstream | Lỗi `errorType` do API handler |
| Query có `limit=100` | Kết quả có thể bị truncate | Chỉ có đúng 100 series trong TSDB |
| Query trả success nhanh | Engine trả response | Dữ liệu business/SLO đã đầy đủ |

Điểm cuối đặc biệt quan trọng cho vận hành: **độ đúng của HTTP contract không đủ chứng minh độ đủ của telemetry**. Một PromQL đúng có thể đọc nguồn metric sai, thiếu nhãn `region`, bỏ qua clients timeout hoặc chỉ đo một replica.

## 27. Kiểm tra thông tin API trong Prometheus UI, Grafana và alerting

### Prometheus expression browser

Chạy `up` ở Table, so labels/timestamps với JSON response của `/api/v1/query`. Với Graph, chú ý browser đang gọi `query_range` với `step` khác thời gian scrape.

### Grafana

Grafana Prometheus data source dùng các endpoint query thích hợp. Nếu panel báo “No data”:

1. Kiểm tra query có thực sự trả `result=[]` không.
2. Kiểm tra time range/step và data source URL.
3. Kiểm tra `warnings`/`infos` trong query inspector nếu được hiển thị.
4. Phân biệt HTTP error với PromQL không chọn được series.
5. Kiểm tra scrape, lookback, staleness, labels và retention.

### Alerting rules

Một alerting `expr` dùng PromQL vector semantics: **mỗi phần tử vector tồn tại có thể trở thành alert instance**, kể cả value 0 nếu vô tình dùng `bool`. HTTP `/query` thành công nhưng `result=[]` không tạo alert active; điều này cũng xảy ra khi metric mất.

Muốn chẩn đoán alert:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
```

Không áp `.data.resultType` cho `/alerts` hay `/rules`: chúng có schema data riêng. Alertmanager cũng có API riêng, không phải cùng endpoint Prometheus `/api/v1/query`.

## 28. Lab: xác minh thành công, rỗng, lỗi và warnings

**Chuẩn bị:** có Prometheus lab ở `http://127.0.0.1:9090` (hoặc endpoint được phép) và `curl`. `jq` là công cụ **tùy chọn**; nếu máy không có `jq`, đọc JSON thô hoặc dùng JSON viewer được tin cậy. Không cần restart production hay tạo metrics mới.

### Bước 1 — Response thành công, vector một phần tử

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(1)' \
  --data-urlencode 'time=1704067200'
```

**Kỳ vọng:** HTTP 2xx, `status="success"`, `resultType="vector"`, `result` có một phần tử không nhãn, `value[1]="1"`.

### Bước 2 — Scalar khác vector

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=1704067200'
```

**Kỳ vọng:** `resultType="scalar"`, `result=[1704067200,"1704067200"]`.

### Bước 3 — Matrix qua ba thời điểm

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=vector(1)' \
  --data-urlencode 'start=1704067200' \
  --data-urlencode 'end=1704067230' \
  --data-urlencode 'step=15s'
```

**Kỳ vọng:** `resultType="matrix"`; `result[0].values` có ba points tại 1704067200, 1704067215 và 1704067230.

### Bước 4 — Vector rỗng nhưng API vẫn success

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="__job_not_expected_in_lab__"}'
```

**Kỳ vọng nếu job không tồn tại:** `status="success"` và `result=[]`. Nếu môi trường thực có job tên đó, chọn labelset khác được xác nhận không tồn tại. Không kết luận API lỗi chỉ vì mảng rỗng.

### Bước 5 — HTTP lỗi tham số

**Chỉ dùng trên lab/endpoint cho phép**:

```bash
# Thiếu query=, minh họa cách xem HTTP 400 và error envelope.
curl -sS -i 'http://127.0.0.1:9090/api/v1/query'
```

Tùy phiên bản, response do API handler xử lý thường là **400** với `status="error"` và thông tin `errorType/error`. Với ví dụ lỗi, **không dùng `curl -f`** nếu muốn đọc response body ngay trên terminal: `-f` coi HTTP 4xx/5xx là lỗi, có thể không in body.

### Bước 6 — Kiểm tra encoding và `match[]`

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="prometheus"}' \
  --data-urlencode 'match[]=up{job="node"}'
```

**Kỳ vọng:** `status=success` và `data` là một mảng labelsets, không phải `{resultType,result}`. Mảng có thể rỗng nếu không có series phù hợp trong TSDB.

### Bước 7 — Dùng `jq` nếu có

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(1)' \
  | jq '{status, resultType: .data.resultType, result: .data.result, warnings: (.warnings // []), infos: (.infos // [])}'
```

Lệnh này **chỉ chạy với phản hồi thành công JSON**; nếu bạn đang điều tra HTTP lỗi, bỏ `-f`, dùng `-i` và đọc status/body trước khi đưa vào `jq`.

## 29. Bảng kiểm thử contract cho một client dùng API

| Test | Input giả lập | Expected behavior |
| --- | --- | --- |
| 1 | HTTP 200, `status=success`, vector một phần tử | Parse thành công |
| 2 | HTTP 200, `status=success`, vector `[]` | `SUCCESS_EMPTY`, không ép số 0 |
| 3 | HTTP 200, `status=success`, có `warnings` | Ghi/hiển thị warnings |
| 4 | HTTP 200, có `infos` nhưng không warnings | Không crash vì missing optional field |
| 5 | HTTP 400, `status=error`, `errorType=bad_data` | `API_ERROR`, không retry nguyên query |
| 6 | HTTP 422, `status=error` | Nêu execution error, giữ nguyên ngữ cảnh |
| 7 | HTTP 503, `status=error`/timeout | Có thể retry có giới hạn |
| 8 | HTTP 502, HTML body | Phân loại proxy/transport error |
| 9 | TLS error không có HTTP response | `TRANSPORT_ERROR` |
| 10 | `resultType=scalar` | Parse pair timestamp/value |
| 11 | `resultType=matrix` | Parse nhiều `values`, align theo timestamp |
| 12 | Native histogram ở `histogram` | Không truy `value[1]` |
| 13 | Float value là `"NaN"` | Giữ non-finite, không thay 0 |
| 14 | JSON có field mới chưa biết | Tolerant parse, dùng fields cần thiết |
| 15 | `/labels` trả `data:[]` | Parse endpoint-specific array |
| 16 | `/series` có nhãn nhưng `up` query rỗng | Không gọi series metadata là health |
| 17 | `limit=10` và thực tế nhiều series | Cảnh báo khả năng truncate |
| 18 | NDJSON từ experimental search | Chuyển parser theo content type/endpoint |

### Kiểm thử bằng fixtures thay vì phụ thuộc production

Khi viết thư viện API, lưu **các JSON fixtures kiểm thử trong chính repository của ứng dụng client** theo quy trình phát triển riêng. Trong bài học này **không tạo thêm file**, chỉ mô tả bộ tình huống để người học triển khai ở môi trường thử nghiệm.

Một client đạt yêu cầu phải phân biệt được **không có dữ liệu**, **có dữ liệu nhưng warning**, **API lỗi** và **proxy/network lỗi** mà không trộn các trường hợp đó thành một giá trị null/0 duy nhất.

## 30. Runbook: khi client báo “Prometheus API không trả dữ liệu”

Đi theo thứ tự từ transport tới ngữ nghĩa:

1. **Kiểm tra URL chính xác:** host, port, path, reverse-proxy prefix và endpoint `/api/v1/...`.
2. **Kiểm tra kết nối:** DNS/TCP, firewall, TLS certificate, auth/proxy status.
3. **Ghi HTTP status + Content-Type:** phân biệt 200 JSON với 502 HTML hoặc 401 auth.
4. **Parse `status` trước:** nếu `error`, xem `errorType`/`error` và không coi `data` kèm theo là thành công.
5. **Đọc `warnings`/`infos`:** có thể có kết quả một phần hoặc annotation về histogram.
6. **Xác nhận endpoint schema:** `/query` trả `resultType`; `/labels` trả array, `/targets` trả object.
7. **Xác nhận time params:** UTC/RFC3339, Unix seconds, `start≤end`, `step` phù hợp.
8. **Kiểm tra PromQL độc lập trong UI:** cùng expression và evaluation timestamp.
9. **Đọc labelsets/metrics:** có `job/instance` đúng không, series đã stale/mất discovery?
10. **Kiểm tra data coverage:** retention, scrape samples, source instrumentation, remote-write lag.
11. **Kiểm tra tải query:** `timeout`, `limit`, `stats` và self-metrics khi cần.
12. **Nếu chỉ Grafana lỗi:** kiểm tra data source, proxy settings, query step và biến dashboard.
13. **Nếu alerting lỗi:** kiểm tra alerting rule evaluation, `ALERTS`, Alertmanager routing và notification pipeline.
14. **Sau khi sửa:** thêm test để lần sau phân biệt chính xác JSON empty, API error và transport error.

### Những điều tuyệt đối không kết luận quá sớm

- HTTP 200 không chứng minh ứng dụng backend khỏe.
- `result=[]` không đồng nghĩa error rate bằng 0.
- `/series` có metadata không chứng minh series có sample mới.
- `up=1` không chứng minh nghiệp vụ không có lỗi.
- `limit` không bảo đảm lượng dữ liệu đầu vào đã đọc là nhỏ.
- Query trả một phần kèm `warnings` không đương nhiên an toàn làm số liệu SLO chính thức.

## 31. Bài tập có đáp án

### Bài 1 — Hai tầng status

**Đề:** HTTP 200 và JSON `status="success"`. Có được khẳng định query có sample không?

**Đáp án:** Không. Cần đọc `data.resultType` và `data.result`. `result=[]` là request thành công với vector rỗng.

### Bài 2 — HTTP 400

**Đề:** Client quên param `query` và nhận JSON `status="error"`.

**Đáp án:** Đây là lỗi request do API handler; cần sửa tham số, không retry cùng request vô hạn. Đọc `errorType/error` và HTTP status.

### Bài 3 — HTTP 422

**Đề:** Biểu thức không thể thực thi.

**Đáp án:** Trường hợp API handler có thể trả **422 Unprocessable Entity** với envelope lỗi. Kiểm tra PromQL và nguyên nhân, không xem `data` tồn tại là thành công.

### Bài 4 — HTTP 503 và 502 khác nhau

**Đề:** API handler trả 503 JSON, proxy trả 502 HTML.

**Đáp án:** Với 503 JSON có thể đọc `status/errorType/error`; với 502 HTML, phải phân loại lỗi proxy/upstream và không ép parse JSON Prometheus.

### Bài 5 — `vector` có mấy cặp timestamp/value?

**Đáp án:** Mỗi phần tử float trong instant vector có một `value: [timestamp,"value"]`. Một vector có thể chứa **nhiều phần tử/labelsets**.

### Bài 6 — `matrix` có giống vector?

**Đáp án:** Không. Matrix phần tử chứa `values`, mảng các cặp timestamp/value, hoặc `histograms` đối với native histogram; số điểm có thể khác nhau giữa các series.

### Bài 7 — `time()` tại mốc cố định

**Đề:** Truy vấn `time()` với `time=1704067200`.

**Đáp án:** `resultType="scalar"`, `result=[1704067200,"1704067200"]`. Trường `result[1]` là chuỗi.

### Bài 8 — Mili-giây và giây

**Đề:** JSON `value[0]=1704067200.5`, muốn tạo JavaScript Date.

**Đáp án:** `new Date(1704067200.5*1000)`, vì Prometheus trả Unix seconds, JavaScript Date nhận milliseconds.

### Bài 9 — Giá trị `NaN`

**Đề:** `value[1]="NaN"`.

**Đáp án:** Không chuyển thành 0 hoặc null không kiểm soát. Đây là sample non-finite; cần giữ ngữ nghĩa, hiển thị/điều tra theo chính sách.

### Bài 10 — `warnings` cùng `status=success`

**Đáp án:** Vẫn có thể có data; warnings mô tả vấn đề không ngăn toàn bộ request. Không bỏ warning, nhất là khi dùng số liệu cho SLO hoặc native histogram.

### Bài 11 — Metadata endpoint

**Đề:** `GET /api/v1/labels` thành công, `data` là mảng chuỗi. Client báo “thiếu resultType”.

**Đáp án:** Client sai schema. `resultType` thuộc **expression query response**, không phải envelope bắt buộc của mọi endpoint v1.

### Bài 12 — URL encoding

**Đề:** Query chứa `{job="api",status=~"5.."}`, muốn gửi qua HTTP.

**Đáp án:** Dùng `curl -G --data-urlencode 'query=...'` hoặc URLSearchParams; không ghép chuỗi URL raw với ký tự đặc biệt.

### Bài 13 — POST body

**Đề:** POST `/api/v1/query` kèm `{"query":"up"}` JSON body.

**Đáp án:** Không phải contract POST được tài liệu mô tả. Gửi `Content-Type: application/x-www-form-urlencoded` với `query=up` đã encode.

### Bài 14 — `query_range` có ba bước

**Đề:** `start=1704067200`, `end=1704067230`, `step=15s`, biểu thức `vector(1)`.

**Đáp án:** Matrix có ba điểm ở 1704067200, 1704067215 và 1704067230, nếu đánh giá thành công.

### Bài 15 — `limit=100`

**Đề:** Query trả đúng 100 series và client khẳng định TSDB chỉ có 100 series.

**Đáp án:** Không đủ căn cứ. `limit` giới hạn số series trả ra; kết quả có thể bị cắt. Muốn biết cardinality phải đo riêng, tránh chạy truy vấn khổng lồ vô hạn.

### Bài 16 — Native histogram

**Đề:** Một phần tử vector có `histogram` mà không có `value`.

**Đáp án:** Đây là native histogram sample, không phải lỗi thiếu `value`. Parser phải xử lý `count`, `sum`, `buckets` hoặc truy vấn trước bằng `histogram_quantile` để nhận float.

### Bài 17 — Search API stream

**Đề:** Endpoint experimental search trả nhiều dòng JSON và một trailer.

**Đáp án:** Đó là NDJSON, cần parser riêng theo endpoint/content type, không đọc `body.data` của toàn response như `/query`.

### Bài 18 — `/series` và health

**Đề:** `/series` trả labelset `up{job="api"}` nhưng instant `up{job="api"}` rỗng.

**Đáp án:** Metadata có thể tồn tại dù hiện không có sample hợp lệ. Kiểm tra `/targets`, staleness, time range, service discovery và scrape status.

## 32. Checklist trước khi tích hợp Prometheus HTTP API v1

1. Endpoint đang dùng là **Prometheus HTTP API**, không nhầm Alertmanager/Thanos/VictoriaMetrics hay exporter `/metrics`?
2. Đã xác định **version/server capabilities** và không dựa mù quáng vào docs `latest`?
3. URL có đúng prefix `/api/v1` và path của endpoint không?
4. Method GET/POST có được hỗ trợ tại endpoint ấy?
5. Nếu dùng POST query, body đã được **form URL-encoded**, không phải JSON tùy tiện?
6. Các params `query`, `match[]`, `start`, `end`, `step` đã encode đúng?
7. Timestamp đầu vào đang theo RFC3339 hoặc **Unix seconds**, không nhầm millis?
8. Client có timeout/network retry policy và xác minh TLS?
9. Có đọc **HTTP status** và phân biệt lỗi proxy/network không có JSON?
10. Có parse envelope `status` trước khi đọc `data`?
11. Khi `status=error`, có ghi `errorType/error` mà không coi `data` kèm theo là thành công?
12. Có xử lý `warnings`/`infos` tùy chọn và không bỏ qua warning liên quan completeness?
13. Có schema/parser riêng theo từng endpoint, thay vì giả định mọi `data` có `resultType`?
14. Với query, đã phân biệt `vector`, `matrix`, `scalar` và `string`?
15. Với vector, có đọc `metric`, `value` và nhãn `__name__` **tùy chọn**?
16. Với matrix, có align theo timestamp và chấp nhận các series khác số points?
17. Với native histogram, có hỗ trợ `histogram`/`histograms`, không ép float?
18. Với float samples, có parse **giá trị string** và non-finite hợp lý?
19. Có phân biệt **success empty** với dữ liệu có giá trị 0?
20. Có hiểu metadata trong `/series`/`/labels` có thể rộng hơn sample live?
21. Có tránh reliance vào **thứ tự vector result** khi xử lý dữ liệu?
22. Có hiểu `limit` giới hạn series trả về, không đảm bảo query không tốn tài nguyên?
23. `query_range.step` và PromQL range `[5m]` có được phân biệt không?
24. Có kiểm tra lookback/staleness khi metric biến mất tại thời điểm evaluation?
25. Có thiết kế truy vấn bounded theo time range/series cardinality, tránh overload TSDB?
26. Có giám sát auth/proxy/HTTP/API error và query latency riêng?
27. Client có bỏ qua unknown JSON fields nhưng vẫn validate required fields?
28. Khi có warning/partial data, hệ thống SLO/alert có chính sách degraded rõ ràng?
29. Có bảo vệ credentials, không log PII/secret trong URLs, errors, metrics labels?
30. Có tránh SSRF bằng allowlist/base URL cố định khi có user-supplied target?
31. Có fixtures/test cho 200 empty, 400, 422, 503, 502 HTML, scalar, matrix và histogram?
32. Có runbook để phân biệt **transport problem**, **API error** và **telemetry missing**?

**Tổng kết:** Hợp đồng HTTP API v1 của Prometheus có **hai tầng cần kiểm tra**: HTTP transport và JSON envelope. Một request thành công thường trả `2xx` với `{"status":"success","data":...}`; request lỗi đến handler có thể trả `400`, `422` hoặc `503` cùng `errorType/error`, trong khi proxy/TLS/network có thể không trả JSON theo schema này. Với query, `data.resultType` quyết định cách đọc `vector`, `matrix`, `scalar` hoặc `string`; timestamps là Unix seconds, giá trị float gửi dưới dạng chuỗi, native histograms có shape khác. **Success không có nghĩa có sample, sample không có nghĩa telemetry đầy đủ, và No data không phải zero.** Muốn tự động hóa an toàn, hãy parse đúng hợp đồng từng endpoint, đọc warnings/infos và kiểm tra ngữ nghĩa TSDB/PromQL trước khi ra quyết định vận hành.

### Tài liệu tham khảo chính thức

- [Prometheus – HTTP API: format overview, HTTP codes, query, query_range và data formats](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus – Querying basics: instant/range vectors, staleness và lookback](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – PromQL functions: time, timestamp, rate, histogram](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – PromQL operators: arithmetic, aggregation, matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – API stability và khả năng tương thích phiên bản](https://prometheus.io/docs/prometheus/latest/stability/)
- [Prometheus – Security model](https://prometheus.io/docs/operating/security/)
- [Prometheus – HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/)
- [Prometheus – Management API: lifecycle khác với query API](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus – Native histograms specification](https://prometheus.io/docs/specs/native_histograms/)
