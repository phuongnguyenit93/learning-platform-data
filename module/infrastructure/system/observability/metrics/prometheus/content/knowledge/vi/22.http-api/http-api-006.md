# Đọc thông tin TSDB, cấu hình hiệu lực và phiên bản tiến trình

## Mục tiêu và phạm vi

Khi một Prometheus bắt đầu tiêu thụ RAM bất thường, mất series sau khi thay cấu hình, hoặc xuất hiện khác biệt kết quả PromQL giữa hai máy, người vận hành cần trả lời được ba câu hỏi **trước khi chỉnh sửa hệ thống**:

1. **TSDB đang chứa dữ liệu gì?** Có bao nhiêu time series trong head, metrics/nhãn nào làm tăng cardinality, các block lịch sử ra sao?
2. **Tiến trình thực sự đang dùng cấu hình nào?** File YAML đã nạp thành công chưa, các command-line flags nào đang có hiệu lực, retention và query lookback được đặt ở đâu?
3. **Đang chạy bản Prometheus nào và tình trạng runtime ra sao?** Binary version/revision, thời điểm khởi động, tình trạng reload và WAL replay là gì?

Prometheus cung cấp HTTP API dưới tiền tố `/api/v1` để đọc những thông tin này. Bài thuộc chương **HTTP API** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`, nối thao tác scrape, mô hình time series, PromQL, TSDB, alerting/recording rules, Grafana và kiểm soát cardinality thành một quy trình điều tra có bằng chứng.

Sau bài này, bạn có thể:

- Gọi và giải mã JSON trả về từ các endpoint `/api/v1/status/*` bằng `curl` và các công cụ xử lý JSON.
- Đọc `headStats`, metric series counts, label cardinality và label-pair counts mà không nhầm với tổng data retention.
- Phân biệt cấu hình YAML **đã được nạp** với file đang có trên đĩa và các **flags lúc khởi động**.
- Xác minh `buildinfo`, `runtimeinfo`, trạng thái reload và tuổi tiến trình.
- Hiểu mục đích của endpoint TSDB blocks và WAL replay, cũng như các khác biệt theo phiên bản.
- Chẩn đoán drift giữa các replicas, cardinality tăng, reload thất bại và process restart.
- Thu thập thông tin vận hành có chọn lọc, bảo mật API và tránh thao tác ghi/xóa ngoài phạm vi.
- Thực hành với bảng quyết định, câu lệnh cụ thể, bài tập và checklist production.

**Phạm vi:** Bài tập trung vào **đọc trạng thái tiến trình và TSDB qua HTTP API**. `/api/v1/status/tsdb` là thống kê của **head block**, không phải công cụ kiểm toán chính xác tổng số series lịch sử trong mọi TSDB blocks hay toàn bộ kho dữ liệu remote.

## 1. Bản đồ endpoint: dùng API nào cho câu hỏi nào?

| Cần biết | HTTP method và endpoint | Đầu ra quan trọng |
|---|---|---|
| Cấu hình YAML đang được nạp | `GET /api/v1/status/config` | `data.yaml`: chuỗi YAML |
| Command-line flags hiện hành | `GET /api/v1/status/flags` | `data`: ánh xạ tên flag sang chuỗi |
| Thông tin runtime và lần reload | `GET /api/v1/status/runtimeinfo` | `startTime`, `reloadConfigSuccess`, `lastConfigTime`, một số thống kê process |
| Version, revision và Go version | `GET /api/v1/status/buildinfo` | `version`, `revision`, `branch`, `buildDate`, `goVersion` |
| TSDB head và thống kê cardinality | `GET /api/v1/status/tsdb` | `headStats` và các bảng top metric/label |
| Danh sách persisted TSDB blocks | `GET /api/v1/status/tsdb/blocks` | `data.blocks`, ULID và thông tin block; **experimental** |
| Tiến độ WAL replay khi khởi động | `GET /api/v1/status/walreplay` | Trạng thái replay, thông tin tiến độ tùy phiên bản |
| Tiến trình có khỏe về HTTP không? | `GET /-/healthy` | HTTP 200 khi endpoint health trả lời |
| Tiến trình sẵn sàng phục vụ truy vấn chưa? | `GET /-/ready` | HTTP 200 khi ready |
| Truy vấn metrics từ TSDB | `GET /api/v1/query` | Kết quả PromQL tại mốc T |
| Xem nhãn/series theo khoảng | `GET /api/v1/series` hoặc `/api/v1/labels` | Danh sách metadata; không thay thế TSDB status |

Các endpoint `/-/healthy` và `/-/ready` thuộc **Management API**, không phải các endpoint dưới `/api/v1/status`. Health HTTP 200 **không chứng minh** scrape targets đều khỏe, rules đều thành công hay metrics ứng dụng đang có mặt.

### 1.1. Hình dung luồng điều tra

~~~mermaid
flowchart TD
    A["Triệu chứng: query chậm / no data / cardinality tăng"] --> B["GET status/buildinfo & status/runtimeinfo"]
    B --> C["GET status/config & status/flags"]
    C --> D["GET status/tsdb"]
    D --> E{"Đang cần kiểm tra gì?"}
    E --> F["Chênh lệch config / reload"]
    E --> G["Top series / label cardinality"]
    E --> H["Block hoặc WAL replay"]
    F --> I["Query raw metrics, targets, logs và change history"]
    G --> I
    H --> I
    I --> J["Đề xuất hành động có đo trước/sau"]
~~~

Không đọc một con số đơn lẻ rồi quy lỗi ngay cho exporters, Grafana hoặc cấu hình. Hãy so **trước/sau thay đổi, cùng instance, cùng thời điểm và cùng phạm vi lưu trữ**.

## 2. Quy ước HTTP API: truy vấn an toàn và hiểu JSON

Giả sử một máy lab có Prometheus tại:

~~~text
http://127.0.0.1:9090
~~~

Đây là địa chỉ **minh họa**. Với Prometheus ở container/Kubernetes hoặc qua reverse proxy, hostname, port, TLS và URL prefix có thể khác. Đừng cho rằng mọi máy đều có dịch vụ chạy trên localhost:9090.

### 2.1. Một yêu cầu GET tối thiểu

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo
~~~

Thường trả dạng:

~~~json
{
  "status": "success",
  "data": {
    "version": "3.x.y",
    "revision": "example-revision",
    "branch": "main",
    "buildUser": "example",
    "buildDate": "example-build-date",
    "goVersion": "go1.xx"
  }
}
~~~

Đây là **JSON ví dụ có giá trị giả định**, không phải thông tin lấy từ server của người học.

Ý nghĩa:

- `status: "success"`: API xử lý thành công yêu cầu.
- `data`: payload của endpoint.
- `warnings` hoặc `infos` có thể có ở những loại API phù hợp; caller nên xử lý nếu hiện diện.
- HTTP status code quan trọng bên cạnh JSON: request lỗi có thể trả non-2xx cùng `errorType` và `error`; lỗi mạng/proxy có thể **không trả JSON**.

`curl -f` giúp báo lỗi khi HTTP >=400; `-sS` giảm thông tin tiến độ nhưng vẫn hiện lỗi kết nối. Nếu muốn debug, xem thêm response headers và status code, tránh in toàn bộ config lên log chia sẻ.

### 2.2. Dùng jq để đọc đúng trường

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo \
  | jq -r '.data | [.version, .revision, .goVersion] | @tsv'
~~~

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo \
  | jq '{status, startTime:.data.startTime, reload:.data.reloadConfigSuccess, lastConfigTime:.data.lastConfigTime}'
~~~

`jq` phải được cài riêng ở môi trường chạy; dùng `jq -e` hoặc kiểm tra `status=="success"` nếu tích hợp vào script có yêu cầu fail-fast. Một output thiếu trường không được biến thành khẳng định giá trị đó là 0/false.

### 2.3. Ví dụ PowerShell trên Windows

Trong Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`, không phải binary curl của hệ điều hành. Dùng:

~~~powershell
$base = 'http://127.0.0.1:9090'
$build = Invoke-RestMethod -Uri "$base/api/v1/status/buildinfo" -Method Get
$build.status
$build.data.version
$build.data.revision
$build.data.goVersion
~~~

Muốn xem toàn bộ flags:

~~~powershell
$flags = Invoke-RestMethod -Uri "$base/api/v1/status/flags"
$flags.data
~~~

Trong PowerShell, `data` là object với properties. Với tên flag có dấu chấm hoặc dấu gạch nối, truy cập bằng tên được quote, ví dụ `$flags.data.'query.lookback-delta'`; một số trình bày PowerShell có thể trả hashtable/PSCustomObject tùy cách parse. Không dùng literal `$flags.data.query.lookback-delta` vì có thể bị phân tích như phép toán.

### 2.4. Các trạng thái lỗi nên phân biệt

| Triệu chứng | Có thể do | Hướng xử lý |
|---|---|---|
| `Connection refused` | Process chưa chạy, port/host sai | Kiểm tra listener, container mapping, readiness |
| HTTP 404 | URL prefix/reverse proxy sai hoặc endpoint không hỗ trợ ở bản đó | Xem buildinfo và docs phiên bản; không đoán endpoint |
| HTTP 401/403 | Proxy/auth/RBAC từ chối | Sử dụng credentials được cấp; không bỏ qua kiểm soát |
| HTTP 503/ready chưa đạt | Đang khởi động/WAL replay hoặc storage chưa ready | Dùng `/api/v1/status/walreplay` nếu hỗ trợ |
| HTTP 200 nhưng `data` thiếu field | Khác phiên bản/feature flag hoặc thuộc tính không áp dụng | Dùng schema của server thực, xử lý optional fields |
| JSON `status:"error"` | Yêu cầu không hợp lệ hoặc server gặp lỗi | Đọc `errorType`/`error`; không chỉ nhìn HTTP body |
| Proxy trả HTML thay JSON | Route, WAF, login gateway hoặc lỗi upstream | Xem Content-Type, status, request path |

**An toàn:** Các API này cung cấp thông tin cấu hình, hostname, labels, metric names và bố cục hệ thống. Hạn chế truy cập bằng mạng nội bộ, HTTPS, authentication/authorization tại proxy hoặc hệ thống hỗ trợ; không đưa toàn bộ JSON lên chat, log CI hay ticket công khai.

## 3. Đọc TSDB head qua /api/v1/status/tsdb

### 3.1. Gọi endpoint và giới hạn số mục thống kê

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb
~~~

Để xem 20 mục đầu của **mỗi danh sách thống kê**:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20'
~~~

Theo tài liệu API hiện hành, `limit` mặc định là **10**, tối đa **10.000**. Nó giới hạn số mục trả về **cho mỗi bảng thống kê**, **không** giới hạn số raw series trong TSDB, không giảm memory của Prometheus, không đổi cardinality và không có ý nghĩa retention.

Không thường xuyên đặt `limit=10000` chỉ để “xem đủ tất cả”: payload lớn hơn và phải xử lý nhiều mục hơn. Bắt đầu từ 10 hoặc 20, tăng có mục tiêu khi một nhãn không xuất hiện ở top.

### 3.2. Cấu trúc JSON mẫu

~~~json
{
  "status": "success",
  "data": {
    "headStats": {
      "numSeries": 500000,
      "chunkCount": 920000,
      "minTime": 1796500000000,
      "maxTime": 1796507200000
    },
    "seriesCountByMetricName": [
      {"name": "http_requests_total", "value": 360000},
      {"name": "container_cpu_usage_seconds_total", "value": 60000}
    ],
    "labelValueCountByLabelName": [
      {"name": "user_id", "value": 250000},
      {"name": "pod", "value": 7000}
    ],
    "memoryInBytesByLabelName": [
      {"name": "user_id", "value": 2500000},
      {"name": "pod", "value": 180000}
    ],
    "seriesCountByLabelValuePair": [
      {"name": "job=api", "value": 370000},
      {"name": "namespace=payments", "value": 155000}
    ]
  }
}
~~~

**Tất cả con số, tên labels và timestamps trong JSON trên là dữ liệu giả định để dạy đọc API**, không phải kết quả của một Prometheus thật. Một số phiên bản có thể thêm/bớt trường hoặc thay đổi cách thống kê.

### 3.3. Ý nghĩa headStats

| Trường | Ý nghĩa | Điều không nên suy ra |
|---|---|---|
| `numSeries` | Số time series nằm trong TSDB **head block** tại lúc đọc | Không phải tổng series từng tồn tại từ đầu hệ thống |
| `chunkCount` | Số chunks của head theo implementation hiện hành | Không phải số series, samples hay bytes của toàn TSDB |
| `minTime` | Timestamp nhỏ nhất liên quan head, **milliseconds từ Unix epoch** | Không phải ngày Prometheus khởi tạo hoặc retention bắt đầu |
| `maxTime` | Timestamp lớn nhất liên quan head, **milliseconds từ Unix epoch** | Không chứng minh mọi target đều scrape thành công tới mốc này |

Head là phần dữ liệu gần đây đang được tiếp nhận. Dữ liệu cũ có thể nằm ở **persisted blocks** trên disk hoặc ở remote backend. Vì vậy `headStats.numSeries` là chỉ báo rất hữu ích cho **cardinality tại head**, nhưng **không phải** tổng số series duy nhất của toàn bộ dữ liệu lịch sử hoặc tất cả targets hiện còn hoạt động.

Ví dụ `headStats.numSeries = 500000` không chứng minh có 500.000 targets. Một target có thể xuất hàng nghìn metric/nhãn khác nhau; một series đã stale cũng có thể vẫn thuộc head cho đến khi xử lý/compaction theo cơ chế TSDB.

### 3.4. Chuyển timestamp sang UTC

Các timestamp `minTime` và `maxTime` của TSDB stats là **milliseconds**, khác với timestamp **seconds** thường gặp trong HTTP API query results.

Với `jq`, chuyển `maxTime` sang thời gian UTC:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb \
  | jq -r '.data.headStats.maxTime / 1000 | floor | todateiso8601'
~~~

Ở PowerShell:

~~~powershell
$tsdb = Invoke-RestMethod -Uri "$base/api/v1/status/tsdb"
$ms = [int64]$tsdb.data.headStats.maxTime
[DateTimeOffset]::FromUnixTimeMilliseconds($ms).UtcDateTime
~~~

Nếu quên chia 1.000 trước khi chuyển sang **Unix seconds**, bạn có thể nhận một ngày sai hoặc lỗi chuyển đổi; đây là lỗi rất phổ biến khi đối chiếu `headStats` với timestamps trong PromQL.

### 3.5. Đọc riêng số series/chunks

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb \
  | jq '.data.headStats | {numSeries, chunkCount, minTime, maxTime}'
~~~

Không so trực tiếp `numSeries` và `chunkCount` để suy ra “trung bình số sample mỗi series” vì chunk là cấu trúc lưu trữ, không phải một sample. Muốn theo dõi storage/memory thực, phải xem thêm `/metrics` của Prometheus, disk usage và tình trạng compaction.

## 4. Đọc các bảng thống kê cardinality

### 4.1. seriesCountByMetricName: metric nào đóng góp nhiều series?

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20' \
  | jq -r '.data.seriesCountByMetricName[] | [.name, .value] | @tsv'
~~~

Ví dụ từ JSON giả định:

~~~text
http_requests_total                     360000
container_cpu_usage_seconds_total        60000
~~~

Điều này cho thấy `http_requests_total` đóng góp **360.000 series trong phạm vi thống kê head**. Tỷ trọng tương đối so `headStats.numSeries=500000`:

\[
360000/500000=0.72=72\%.
\]

Đây là tín hiệu ưu tiên điều tra metric ấy, **không tự chứng minh lỗi**. Một metric có nhiều series có thể hợp lý ở môi trường nhiều workload, nhưng cũng có thể do nhãn `user_id`/`path`/`request_id` không giới hạn.

Đừng vội `drop` metric bằng `metric_relabel_configs` trước khi biết alerts, recording rules và dashboards đang phụ thuộc nó. Hãy tìm nguồn nhãn làm cardinality lớn và thiết kế lại nhãn theo mẫu ổn định.

### 4.2. labelValueCountByLabelName: nhãn có bao nhiêu giá trị phân biệt?

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb \
  | jq -r '.data.labelValueCountByLabelName[] | [.name, .value] | @tsv'
~~~

Giả sử:

~~~text
user_id    250000
pod        7000
~~~

`user_id` có **250.000 giá trị phân biệt trong phạm vi head**, không phải 250.000 targets hay 250.000 requests. Nhãn kiểu `user_id`, raw URL path chứa ID, session ID, trace ID, order ID thường gây cardinality rất lớn và **không thích hợp làm nhãn metric**.

Một nhãn có **ít giá trị phân biệt** vẫn có thể xuất hiện trên rất nhiều series. Vì vậy không chỉ dựa vào số distinct values: phải xem thêm series counts theo metric và label pair.

### 4.3. memoryInBytesByLabelName: tránh hiểu lầm là heap RAM

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb \
  | jq -r '.data.memoryInBytesByLabelName[] | [.name, .value] | @tsv'
~~~

Theo tài liệu HTTP API, số memory theo label ở bảng này được tính dựa trên **tổng độ dài các giá trị** của label name. Nó là thống kê có ích để xếp hạng những labels mang nhiều bytes văn bản, **không phải tổng heap RAM thực mà toàn Prometheus đã cấp phát cho label đó**.

Không dùng `sum(memoryInBytesByLabelName)` để suy ra “Prometheus đang dùng đúng bao nhiêu GB RAM”: TSDB, head chunks, indices, cache, query engine, WAL và runtime có các chi phí khác. Để kiểm tra RSS/heap, hãy dùng process/Go runtime metrics, tài nguyên container và công cụ phù hợp.

### 4.4. seriesCountByLabelValuePair: giá trị nhãn nào xuất hiện nhiều?

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb \
  | jq -r '.data.seriesCountByLabelValuePair[] | [.name, .value] | @tsv'
~~~

Ví dụ:

~~~text
job=api                   370000
namespace=payments        155000
~~~

Bảng đếm **số series gắn từng cặp nhãn=giá trị**. Một series có thể chứa đồng thời `job=api` và `namespace=payments`, nên **không cộng** giá trị các rows như các tập độc lập: sẽ đếm lặp nhiều series.

Trường output mà JSON tài liệu minh họa dùng là `seriesCountByLabelValuePair`. Một số bản tài liệu có diễn đạt rút gọn “label pair”; khi viết script, hãy kiểm tra **field JSON của phiên bản thật**, không tự tạo tên field dựa theo mô tả tiếng Anh.

### 4.5. Bốn cách hiểu khác nhau — không đánh đồng

| Chỉ báo | Đơn vị | Câu hỏi |
|---|---|---|
| `headStats.numSeries` | series | Đang có bao nhiêu chuỗi thuộc head? |
| `seriesCountByMetricName[].value` | series/metric | Metric nào chiếm nhiều chuỗi? |
| `labelValueCountByLabelName[].value` | distinct values/label | Nhãn nào có nhiều giá trị khác nhau? |
| `seriesCountByLabelValuePair[].value` | series/label pair | Giá trị nhãn cụ thể xuất hiện trên bao nhiêu chuỗi? |
| `memoryInBytesByLabelName[].value` | bytes độ dài labels theo cách API tính | Nhãn nào có giá trị dài/tổng bytes lớn? |

**Đọc nhiều chỉ báo cùng nhau.** Cardinality lớn là tích số của nhiều dimensions kết hợp; chỉ nhìn một nhãn có 10 giá trị không có nghĩa metric kết hợp 8 labels đều an toàn.

## 5. Quy trình điều tra cardinality bằng TSDB status

### 5.1. Bắt đầu bằng baseline có timestamp

Ghi nhận trước khi rollout hoặc tăng scrape targets:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20' \
  | jq '.data | {headStats, seriesCountByMetricName, labelValueCountByLabelName}'
~~~

Không gửi bản dump đầy đủ ra ticket công khai. Chỉ giữ những trường cần thiết, làm mờ nhãn nhạy cảm và ghi rõ **Prometheus instance, timestamp UTC, version, job/cluster**.

### 5.2. So trước và sau thay đổi

Giả sử:

| Mốc | `numSeries` | Top metric | Top label theo distinct value |
|---|---:|---|---|
| 09:00 | 120.000 | `http_requests_total` 40.000 | `route` 200 |
| 10:00 | 450.000 | `http_requests_total` 370.000 | `route` 210.000 |

Khi `route` tăng từ 200 lên 210.000 giá trị, dấu hiệu phù hợp với việc instrumentation đưa **đường dẫn có ID** vào nhãn thay vì route pattern. Cách điều tra:

1. Xác minh thay đổi thật nằm cùng instance/TSDB, không phải tăng scale từ 10 lên 100 targets.
2. Xem cấu hình scrape/relabeling và thay đổi SDK/deployment vừa rollout.
3. Tìm các nhãn thật của `http_requests_total` qua series API/PromQL giới hạn hợp lý.
4. Xác nhận `route` có dạng `/orders/1234` thay vì `/orders/{id}` (chỉ dùng ví dụ không chứa ID thật).
5. Sửa instrumentation để tạo giá trị nhãn hữu hạn, sau đó theo dõi trend đầu ra.
6. Không tự mong `numSeries` giảm ngay lập tức sau sửa, vì head có vòng đời/compaction riêng và series cũ còn tồn tại một thời gian.

### 5.3. So sánh với metrics tự giám sát

~~~promql
prometheus_tsdb_head_series
~~~

Là metric gauge thường được dùng để xem xu hướng số series của TSDB head theo thời gian. Có thể hiển thị cùng số `headStats.numSeries` ở thời điểm gần nhau để giải thích biến động, nhưng:

- Chúng có thể được đọc ở **hai thời điểm khác nhau**.
- Một bên là HTTP status snapshot, bên kia là sample theo scrape interval.
- Không nên yêu cầu **khớp từng đơn vị** trong hệ thống có ingest liên tục.
- Series trend không tự xác định nguyên nhân; cần các bảng top metric và label.

Nếu memory tăng mà số series gần như không đổi, điều tra thêm kích thước sample/histograms, query load, chunks, remote write, Go heap và runtime, chứ không kết luận ngay “high cardinality”.

## 6. Đọc cấu hình hiệu lực: /api/v1/status/config

### 6.1. Vì sao không chỉ xem file prometheus.yml trên đĩa?

File YAML trên máy có thể đã được sửa nhưng **chưa nạp thành công** vào tiến trình. Trong container/Kubernetes, đường dẫn thực có thể được mount hoặc sinh từ operator; command-line flags còn quyết định nhiều hành vi không nằm trong YAML.

Để đọc **YAML hiện đã được nạp**:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/config
~~~

Response ví dụ:

~~~json
{
  "status": "success",
  "data": {
    "yaml": "global:\n  scrape_interval: 15s\n  evaluation_interval: 1m\nscrape_configs:\n- job_name: prometheus\n  static_configs:\n  - targets:\n    - localhost:9090\n"
  }
}
~~~

`data.yaml` là **một chuỗi YAML nằm trong JSON**, không phải object JSON có thể đọc ngay qua `data.global.scrape_interval`.

Tài liệu Prometheus gọi đây là **cấu hình đang được nạp**, được dump lại dưới dạng YAML; **comments bị loại** do hạn chế của thư viện YAML. Nó không phải bản sao từng byte của file nguồn. Các defaults/cách thể hiện có thể khác theo phiên bản, nên không dùng diff text thuần để chứng minh mọi tham số runtime bằng nhau.

### 6.2. Chỉ in nội dung cần thiết

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/config \
  | jq -r '.data.yaml'
~~~

Đây là lệnh hữu ích trong lab, nhưng không nên đưa **toàn bộ output production** vào log/ticket công khai vì có thể tiết lộ đường dẫn, tên hệ thống, cấu trúc discovery hoặc thông tin cấu hình nhạy cảm.

Ví dụ khảo sát nhanh những dòng liên quan đến scrape/rules:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/config \
  | jq -r '.data.yaml' \
  | grep -E '^[[:space:]]*(scrape_interval|evaluation_interval|job_name|rule_files):'
~~~

`grep` theo dòng chỉ là **lọc văn bản**, không phải YAML parser: nó có thể bỏ qua nesting, quoted keys, giá trị default hoặc cấu hình nằm ở stanza khác.

PowerShell:

~~~powershell
$config = Invoke-RestMethod -Uri "$base/api/v1/status/config" -Method Get
$config.status
$config.data.yaml

# Chỉ hiển thị dòng gợi ý, không ghi nguyên cấu hình vào log:
$config.data.yaml -split [char]10 |
  Where-Object { $_ -match 'scrape_interval|evaluation_interval|job_name' }
~~~

### 6.3. Một cấu hình đã nạp chưa chứng minh scrape thành công

Giả sử loaded config chứa:

~~~yaml
scrape_configs:
  - job_name: payment-api
    scrape_interval: 30s
~~~

Vẫn có thể xảy ra:

- Service discovery trả danh sách target rỗng.
- `relabel_configs` drop targets trước khi scrape.
- Exporter lỗi TLS, network, authorization hoặc timeout.
- `metric_relabel_configs` loại bỏ metrics sau khi scrape.
- Một số hành vi query/retention được đặt bằng **flags**, không có trong YAML.

Hãy đối chiếu với `GET /api/v1/targets`, metric `up` và các metrics scrape. `status/config` cho biết **loaded YAML**, không thay thế kiểm tra đầu-cuối của đường thu thập.

## 7. Đọc command-line flags: /api/v1/status/flags

### 7.1. Command-line flags bổ sung cho YAML

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/flags
~~~

Response là ánh xạ **tên flag → chuỗi**:

~~~json
{
  "status": "success",
  "data": {
    "query.lookback-delta": "5m",
    "query.max-concurrency": "20",
    "storage.tsdb.path": "data/",
    "storage.tsdb.retention.time": "15d",
    "web.listen-address": "0.0.0.0:9090"
  }
}
~~~

Ví dụ này chỉ trích vài flags giả định; tên, default và những flags hiện diện phụ thuộc phiên bản/chế độ chạy. Không kết luận mọi process đang có retention 15 ngày hoặc listen address như ví dụ.

| Mối quan tâm | Flag cần tìm nếu có | Tại sao cần |
|---|---|---|
| Đường dẫn TSDB | `storage.tsdb.path` | Process ghi dữ liệu local ở đâu |
| Retention theo thời gian | `storage.tsdb.retention.time` | Khi nào dữ liệu cũ có thể bị xóa |
| Retention theo size | `storage.tsdb.retention.size` | Có thể áp dụng ngưỡng dung lượng khác |
| Lookback | `query.lookback-delta` | Vì sao instant selector lấy hoặc bỏ sample cũ |
| Query concurrency | `query.max-concurrency` | Giới hạn số truy vấn đồng thời |
| HTTP listener | `web.listen-address` | Interface/port đang được cấu hình |
| External URL | `web.external-url` | Liên quan reverse proxy và link UI |
| Lifecycle reload | `web.enable-lifecycle` | API reload/quit qua HTTP có bật không |
| Admin API | `web.enable-admin-api` | TSDB admin endpoints có bật không |
| Experimental features | `enable-feature` | Tính năng đang được cho phép |

Các flag có thể được đổi tên hoặc thay semantics giữa các phiên bản. Không dùng danh sách này để khẳng định chắc chắn một bản Prometheus hỗ trợ tất cả những tên cờ trên.

### 7.2. Xem flags quan trọng có chọn lọc

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/flags \
  | jq -r '.data | to_entries[] | select(.key | test("storage.tsdb|query.lookback|web.enable")) | "\(.key)=\(.value)"'
~~~

PowerShell:

~~~powershell
$flags = Invoke-RestMethod -Uri "$base/api/v1/status/flags"
$flags.data.'storage.tsdb.retention.time'
$flags.data.'query.lookback-delta'
$flags.data.'web.enable-lifecycle'
~~~

Khi thuộc tính không tồn tại, script phải xử lý trường hợp **missing** thay vì tự thay bằng default dựa trên trí nhớ. Flag values thường là chuỗi ngay cả khi chúng đại diện duration, boolean hoặc integer.

### 7.3. Ví dụ: loaded config và flags cho hai kết luận khác nhau

Giả sử loaded YAML:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
~~~

Và flags:

~~~text
storage.tsdb.retention.time=7d
query.lookback-delta=2m
~~~

Bạn có thể nói:

- Scrape mặc định theo config đang nạp là **15 giây**.
- Rule evaluation mặc định là **1 phút**.
- Lookback của instant selector là **2 phút** theo flag tại tiến trình, nếu không có override query.
- Retention theo thời gian được cấu hình là **7 ngày**; cần xét thêm giới hạn size/ngoại lệ backend.

Không được đồng nhất lookback, retention, scrape interval và rule interval. Chúng ảnh hưởng dữ liệu và truy vấn theo những cách khác nhau.

## 8. Đọc runtime của tiến trình: /api/v1/status/runtimeinfo

### 8.1. Các trường thường gặp

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo
~~~

Response minh họa:

~~~json
{
  "status": "success",
  "data": {
    "startTime": "2026-12-06T01:15:00Z",
    "serverTime": "2026-12-06T02:00:00Z",
    "reloadConfigSuccess": true,
    "lastConfigTime": "2026-12-06T01:30:00Z",
    "timeSeriesCount": 500000,
    "corruptionCount": 0,
    "goroutineCount": 180,
    "GOMAXPROCS": 8,
    "storageRetention": "7d"
  }
}
~~~

Các thời gian và số liệu là **giả định**. Tài liệu Prometheus nêu **runtime properties có thể thay đổi mà không báo trước giữa các phiên bản**; trong script production, không tự xem mọi field là bắt buộc.

| Trường | Cách hiểu hợp lý |
|---|---|
| `startTime` | Khi tiến trình Prometheus hiện tại bắt đầu |
| `serverTime` | Đồng hồ của máy chủ khi trả response |
| `reloadConfigSuccess` | Trạng thái reload config được tiến trình báo |
| `lastConfigTime` | Thời điểm cấu hình đã được nạp/xử lý theo semantics phiên bản |
| `timeSeriesCount` | Một thống kê series của runtime; không thay bảng top-cardinality |
| `corruptionCount` | Chỉ báo corruption trong runtime; cần điều tra nếu bất thường |
| `goroutineCount` | Số goroutines; không phải số OS threads |
| `GOMAXPROCS` | Mức song song Go scheduler, không phải CPU usage |
| `storageRetention` | Giá trị retention được runtime báo; so cùng flags/storage policy |

`timeSeriesCount` không nên bị coi là bản sao chắc chắn của `headStats.numSeries` vì hai snapshot có thể khác thời điểm, ingest đang chạy và schema khác phiên bản.

### 8.2. Kiểm tra kết quả reload

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo \
  | jq '{reloadConfigSuccess:.data.reloadConfigSuccess, lastConfigTime:.data.lastConfigTime, startTime:.data.startTime}'
~~~

- `reloadConfigSuccess=false`: tiến trình báo reload cấu hình đã thất bại; đừng tuyên bố file YAML vừa sửa đã có hiệu lực.
- `reloadConfigSuccess=true`: tiến trình báo reload thành công; **không chứng minh** mọi scrape, rule và alert đều hoạt động đúng về nghiệp vụ.
- `lastConfigTime` phải được diễn giải cùng logs, mốc deploy và định nghĩa field của phiên bản thực.
- Nếu bạn cần chắc chắn một tham số đã được nạp, hãy đối chiếu `status/config` và flags.

### 8.3. Phân biệt restart với reload

Giả sử:

~~~text
startTime       = 01:15 UTC
lastConfigTime  = 01:30 UTC
serverTime      = 02:00 UTC
reloadSuccess   = true
~~~

Tiến trình bắt đầu lúc 01:15 và sau đó có lần nạp cấu hình lúc 01:30. **Reload không đồng nghĩa restart**; nếu `startTime` không đổi nhưng config mới, process không nhất thiết đã restart.

Khi điều tra WAL replay, counter reset của chính Prometheus hoặc thay đổi các build features, `startTime` là bằng chứng quan trọng. Ngược lại, `lastConfigTime` không phải tuổi tiến trình.

### 8.4. Đọc thời gian và độ lệch đồng hồ

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo \
  | jq -r '.data.serverTime'
~~~

So `serverTime` với đồng hồ UTC của hệ thống điều hành. Chênh lệch lớn có thể ảnh hưởng sample timestamps, query windows, staleness và remote write ordering. Nhưng độ trễ request/response cũng tạo sai số: để đo clock drift nghiêm túc, dùng NTP/chrony và metrics giám sát đồng hồ, không chỉ trừ hai timestamp của một HTTP request.

## 9. Xác minh phiên bản binary: /api/v1/status/buildinfo

### 9.1. Version và revision không phải một trường

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo
~~~

JSON minh họa:

~~~json
{
  "status": "success",
  "data": {
    "version": "3.x.y",
    "revision": "example-commit-sha",
    "branch": "main",
    "buildUser": "builder",
    "buildDate": "example-build-date",
    "goVersion": "go1.xx"
  }
}
~~~

`version` là phiên bản hoặc nhãn build; `revision` giúp đối chiếu mã nguồn commit/artefact; `branch`, `buildDate` và `goVersion` cung cấp bối cảnh build. Các chuỗi trên là **placeholder**, không mô tả máy đang làm việc.

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo \
  | jq -r '.data | [.version, .revision, .branch, .buildDate, .goVersion] | @tsv'
~~~

### 9.2. Vì sao phải ghi cả revision?

- Một HA pair có cùng nhãn version nhưng binary build khác nhau.
- Sau deploy, query PromQL trả khác giữa replicas.
- Endpoint mới xuất hiện ở một server nhưng 404 ở server khác.
- Cần xác minh mức độ tương thích feature flags, TSDB và rule expression.
- Sự cố xuất hiện sau thay đổi image digest dù chart version không đổi.

Ghi `version + revision + startTime + selected flags + instance identity` cho mỗi process giúp tái hiện sự cố hơn là chỉ chụp nhãn “Prometheus 3.x” trên UI.

### 9.3. Khác với metric prometheus_build_info

~~~promql
prometheus_build_info
~~~

Metric `prometheus_build_info` thường được Prometheus tự xuất ở `/metrics`; để query nó trong TSDB, cần có một đường **scrape chính Prometheus** hoặc một backend đang thu metric đó. Nếu self-scrape bị hỏng, query PromQL có thể rỗng dù process còn chạy.

`/api/v1/status/buildinfo` trả thông tin trực tiếp từ **process HTTP được gọi**, không yêu cầu self-scrape job. Nếu endpoint HTTP truy cập được nhưng TSDB đang không trả số liệu, buildinfo vẫn là một công cụ hữu ích để phân biệt node và version.

Một exporter/application có metric `build_info` riêng không phải bằng chứng Prometheus binary version.

## 10. Đọc danh sách TSDB blocks: /api/v1/status/tsdb/blocks

### 10.1. Endpoint này trả lời câu hỏi gì?

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb/blocks
~~~

Endpoint trả về thông tin **những TSDB blocks đang được load**. Trong tài liệu API hiện hành nó được ghi rõ là **experimental**, có thể thay đổi tên endpoint, payload hoặc các trường giữa các phiên bản. Không nên đưa parsing schema cứng của endpoint này vào automation critical mà không có version pinning và kiểm thử.

Dữ liệu JSON minh họa:

~~~json
{
  "status": "success",
  "data": {
    "blocks": [
      {
        "ulid": "01EXAMPLEBLOCK00000000000001",
        "minTime": 1796500000000,
        "maxTime": 1796507200000,
        "stats": {
          "numSeries": 716,
          "numSamples": 13701,
          "numChunks": 716
        },
        "compaction": {
          "level": 1,
          "sources": ["01EXAMPLEBLOCK00000000000001"]
        },
        "version": 1
      }
    ]
  }
}
~~~

Mọi giá trị trong JSON này chỉ là **minh họa cú pháp**, kể cả ULID giả định, timestamps và stats; không lấy làm dữ liệu thật từ máy nào.

| Field | Ý nghĩa |
|---|---|
| `blocks[]` | Danh sách blocks đã được load và có metadata |
| `ulid` | Định danh block |
| `minTime`/`maxTime` | Biên thời gian block theo **milliseconds Unix epoch** |
| `stats.numSeries` | Số series được lưu trong block |
| `stats.numSamples` | Số samples của block |
| `stats.numChunks` | Số chunks của block |
| `compaction.level` | Cấp compaction của block |
| `compaction.sources` | ULIDs nguồn được dùng khi tạo block bằng compaction |
| `version` | Phiên bản định dạng block metadata |

Đừng cộng đơn giản `stats.numSeries` của mọi blocks rồi gọi đó là “số series duy nhất trong retention”. Cùng label set có thể xuất hiện trong **nhiều blocks** ở các khoảng thời gian khác nhau; phép cộng sẽ đếm lặp series identity. Một số dữ liệu mới còn nằm trong **head** chứ chưa có block persisted riêng.

### 10.2. Xem số blocks và biên thời gian

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb/blocks \
  | jq '.data.blocks | length'
~~~

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb/blocks \
  | jq -r '.data.blocks[] | [.ulid, .minTime, .maxTime, .stats.numSeries, .stats.numSamples] | @tsv'
~~~

Các lệnh trên chỉ nên chạy nếu endpoint được server hỗ trợ. Nếu HTTP 404, trước tiên kiểm tra `buildinfo`/tài liệu của version, không kết luận “Prometheus mất hết dữ liệu”.

Để đổi `minTime` sang UTC:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb/blocks \
  | jq -r '.data.blocks[] | [.ulid, (.minTime / 1000 | floor | todateiso8601)] | @tsv'
~~~

### 10.3. Blocks khác head, compaction và remote storage

- `/api/v1/status/tsdb` chủ yếu nói về **TSDB head** và cardinality snapshot.
- `/api/v1/status/tsdb/blocks` nói về **persisted loaded blocks**, không phản ánh mọi remote block nếu bạn query qua hệ thống khác.
- Một block nhỏ/khác compaction level không tự chứng minh data corruption; compaction là hoạt động lưu trữ bình thường.
- Một khoảng thời gian thiếu persisted block không tự chứng minh thiếu samples: có thể dữ liệu còn trong head, nằm ngoài retention hoặc thuộc backend khác.
- Muốn xác minh khả năng query một mốc T, cần dùng PromQL hoặc `query_range` tại T; danh sách blocks chỉ là bằng chứng bổ trợ.

Ví dụ `headStats.numSeries=500000` nhưng tổng `stats.numSeries` của block chỉ vài nghìn không nhất thiết là lỗi; các con số đo **hai tập dữ liệu khác nhau**.

## 11. Khi khởi động chậm: /api/v1/status/walreplay

### 11.1. WAL replay là gì?

Prometheus dùng **Write-Ahead Log (WAL)** để phục hồi dữ liệu trong TSDB head sau restart. Khi quá trình khởi động cần phát lại WAL, server có thể chưa **ready** để phục vụ truy vấn, dù process và HTTP listener đang hoạt động.

Trạng thái này khác với tình huống raw metrics thật sự không tồn tại hoặc cấu hình scrape sai.

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/walreplay
~~~

Theo tài liệu, endpoint WAL replay có thể trả trạng thái như:

- `waiting`: đang chờ bắt đầu.
- `in progress`: đang phát lại.
- `done`: đã hoàn thành.

Các trường mô tả số segments và progress **có thể khác giữa phiên bản**; tài liệu có ví dụ payload dùng các trường `min`/`max`/`current` trong khi mô tả công năng dùng cách gọi read/total/progress. **Không hardcode parser vào tên field mà chưa kiểm tra response thật**.

### 11.2. Tại sao endpoint này quan trọng hơn việc ping /-/ready?

~~~bash
curl -i http://127.0.0.1:9090/-/healthy
curl -i http://127.0.0.1:9090/-/ready
~~~

- `/-/healthy` chủ yếu xác nhận HTTP health endpoint có thể trả lời.
- `/-/ready` trả HTTP 200 khi Prometheus sẵn sàng phục vụ truy vấn.
- `/api/v1/status/walreplay` cung cấp **ngữ cảnh tiến độ WAL** khi hệ thống chưa ready, nếu phiên bản hỗ trợ.

Một process có health HTTP 200 nhưng readiness chưa đạt trong giai đoạn WAL replay có thể đang hoạt động theo vòng đời startup, không nhất thiết là lỗi scrape hoặc lỗi cấu hình.

### 11.3. Đọc state có điều kiện

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/walreplay \
  | jq '.data'
~~~

In toàn bộ `data` ở môi trường lab để xác định schema thực; sau đó thiết kế automation chịu được **optional fields** và sự khác biệt version.

Nếu replay kéo dài bất thường, kiểm tra logs, storage latency, kích thước WAL, disk I/O, filesystem health, CPU và memory. Không xóa file WAL chỉ vì startup chậm — có nguy cơ mất dữ liệu chưa compact.

### 11.4. WAL replay hoàn tất không đảm bảo scrape đã phục hồi

Sau `state="done"`, vẫn có thể có:

- Target discovery chưa nạp hoặc danh sách target thay đổi.
- Exporters chưa chạy hoặc kết nối bị lỗi.
- Cấu hình reload khác bản trước restart.
- Rules chưa có đủ raw samples để tính rate.
- Remote write backlog lớn hoặc TSDB vẫn có áp lực khác.

Cần kết hợp readiness, `status/config`, `status/runtimeinfo`, `/api/v1/targets`, `up` và chỉ số WAL/disk để kết luận.

## 12. Phân biệt API đọc trạng thái và API thay đổi tiến trình/TSDB

### 12.1. Các GET trong bài chủ yếu là read-only

Nhóm endpoint:

~~~text
GET /api/v1/status/config
GET /api/v1/status/flags
GET /api/v1/status/runtimeinfo
GET /api/v1/status/buildinfo
GET /api/v1/status/tsdb
GET /api/v1/status/tsdb/blocks
GET /api/v1/status/walreplay
~~~

dùng để **quan sát**. Chúng không yêu cầu bật TSDB admin API và không tạo snapshot hoặc xóa dữ liệu.

Nhưng vì có thể tiết lộ cấu trúc nội bộ, read-only **không đồng nghĩa public-safe**. Truy cập phải được giới hạn tương ứng với môi trường.

### 12.2. Reload là hành động, không phải “đọc config”

~~~text
POST /-/reload
PUT  /-/reload
~~~

Endpoint reload thuộc **Management API**, mặc định bị tắt và cần cờ `--web.enable-lifecycle`. Có thể reload qua `SIGHUP` theo tài liệu chính thức.

Sau reload, cần xem:

~~~text
GET /api/v1/status/runtimeinfo
GET /api/v1/status/config
~~~

Trước khi gọi reload production, phải có quyền thay đổi và kế hoạch rollback. Trong bài này, chúng ta **chỉ đọc** cấu hình và thông tin reload, không tự kích hoạt hành động.

### 12.3. Admin TSDB endpoints có rủi ro hơn nhiều

Các API quản trị có thể gồm:

~~~text
POST /api/v1/admin/tsdb/snapshot
POST /api/v1/admin/tsdb/delete_series
POST /api/v1/admin/tsdb/clean_tombstones
~~~

Chúng thuộc **TSDB Admin APIs** và thông thường yêu cầu bật `--web.enable-admin-api`. Đây là hành động có thể tạo snapshot, đánh dấu dữ liệu xóa hoặc thực hiện thao tác dọn dẹp storage; không nằm trong bài thực hành đọc trạng thái.

**Không bật admin hoặc lifecycle APIs chỉ để lấy status.** Với bài toán incident, các thao tác xóa/dọn WAL, compaction thủ công hoặc restart server cần quy trình riêng, tránh làm mất dữ liệu.

### 12.4. Security boundary của HTTP API

| Nguồn rủi ro | Cách giảm thiểu |
|---|---|
| Status config lộ topology/credential metadata | Restrict endpoint, mask/redact output, không đăng raw YAML công khai |
| HTTP không mã hóa qua mạng | HTTPS qua reverse proxy hoặc hệ thống ingress được bảo vệ |
| API có thể bị truy vấn bởi người không được phép | Authentication + authorization/allowlist |
| Port 9090 public ngoài ý muốn | Network policy/firewall/private listener |
| Script lưu nguyên output vào CI logs | Chỉ ghi những trường cần dùng, giới hạn retention và quyền truy cập |
| Tài liệu hoặc script chứa password trong URL | Dùng cơ chế secret quản lý, không hardcode credentials |
| Dùng kube port-forward | Hạn chế cổng local, ngắt sau khi thao tác, kiểm soát quyền truy cập |
| Nhầm read-only status với admin action | Xem HTTP method và prefix trước khi gọi |

Không giả định Prometheus cung cấp đầy đủ authentication/authorization giống một API gateway trong mọi cấu hình. Chính sách kiểm soát truy cập có thể nằm ở proxy, ingress, service mesh hoặc deployment tool.

## 13. Bốn tình huống điều tra thực tế

### 13.1. Tình huống A — Sửa YAML nhưng target mới không xuất hiện

**Triệu chứng:** Operator đã cập nhật `scrape_configs` để thêm `job="payment-api"`, nhưng Grafana vẫn không có metrics.

**Chuỗi kiểm tra:**

1. Gọi `/api/v1/status/buildinfo` để chắc chắn đang truy vấn **đúng process/version**.
2. Gọi `/api/v1/status/runtimeinfo` để đọc `reloadConfigSuccess`, `lastConfigTime` và `startTime`.
3. Gọi `/api/v1/status/config` để xem `job_name: payment-api` đã xuất hiện trong **YAML loaded** hay chưa.
4. Nếu chưa: so config trên disk/mount và nguyên nhân reload lỗi, dùng kiểm tra YAML/PromQL trước khi reload lại theo quy trình.
5. Nếu đã có: kiểm tra `/api/v1/targets`, discovery, relabeling, metric path/TLS và `up{job="payment-api"}`.
6. Nếu `up=1` mà metric nghiệp vụ không có: kiểm tra exporter output, metric relabeling và metric name thực.

**Không kết luận:** “Có job trong config thì Prometheus chắc chắn scrape được job.” Config nạp thành công và data ingest thành công là hai bước khác nhau.

### 13.2. Tình huống B — Head series tăng gấp ba sau deploy

**Dữ liệu giả định:**

~~~text
09:00  headStats.numSeries = 100000
10:00  headStats.numSeries = 320000
Top metric:     http_requests_total tăng từ 40000 lên 255000 series
Top label:      route tăng distinct values từ 300 lên 190000
~~~

**Cách suy luận:**

- `headStats` xác nhận phần head có nhiều series hơn.
- `seriesCountByMetricName` giúp tìm metric đóng góp phần lớn mức tăng.
- `labelValueCountByLabelName` chỉ ra nhãn `route` có số giá trị phân biệt tăng mạnh.
- Kiểm tra instrumentation: route có chứa user ID/order ID thay vì pattern `/orders/{id}`?
- Kiểm tra target count: có phải số pods tăng 3 lần mà vẫn dùng bộ labels hữu hạn?
- Sau sửa instrumentation, theo dõi **xu hướng**, không mong head series cũ biến mất ngay lập tức.

**Không kết luận:** Có nhiều series chắc chắn do một exporter bug. Tăng scale cũng có thể là nguyên nhân hợp lệ; cần so change history và tỷ lệ series trên target.

### 13.3. Tình huống C — Hai replicas trả kết quả PromQL khác nhau

Giả sử cả hai Prometheus có cùng config source nhưng query cùng T trả output khác.

**Thu thập bằng chứng cho từng replica:**

| Thuộc tính | Replica A | Replica B |
|---|---|---|
| `buildinfo.version` | Ví dụ 3.x | Ví dụ 3.y |
| `buildinfo.revision` | Revision A | Revision B |
| `runtimeinfo.startTime` | Mốc A | Mốc B |
| `status/config` | Hash/fields đã nạp A | Hash/fields đã nạp B |
| `status/flags` | Lookback/TSDB/feature flags A | Lookback/TSDB/feature flags B |
| `headStats.maxTime` | Mốc dữ liệu A | Mốc dữ liệu B |
| Raw `up`/job series | Chụp có chọn lọc | Chụp có chọn lọc |

Có thể do:

- Hai binary/revisions khác nhau.
- Config reload chỉ thành công ở một replica.
- Flags `query.lookback-delta` hoặc feature flags khác.
- Cùng query nhưng thời điểm T hoặc dữ liệu scrape/remote ingest khác nhau.
- Một replica vừa restart/WAL replay, head hoặc targets chưa phục hồi đầy đủ.
- HA dedup/remote read hay external labels ở phía data source khác nhau.

**Không kết luận:** Cùng file cấu hình trong repository chắc chắn cho kết quả đồng nhất. Phải kiểm tra **loaded config + flags + actual build + data state** trên từng process.

### 13.4. Tình huống D — Sau restart, HTTP health trả 200 nhưng truy vấn vẫn lỗi

**Quan sát:**

~~~text
GET /-/healthy                  -> HTTP 200
GET /-/ready                    -> HTTP 503
GET /api/v1/status/walreplay    -> state = in progress
~~~

Có thể là giai đoạn phục hồi WAL trước khi server ready, không nhất thiết là lỗi dashboard. Hành động tiếp theo:

1. Theo dõi progress WAL qua endpoint được version hỗ trợ.
2. Xem storage I/O, disk free space, logs và thời gian startup so baseline.
3. Đối chiếu `runtimeinfo.startTime` với mốc vừa restart.
4. Khi `/-/ready` đạt HTTP 200, xác minh config loaded và metrics/query lần lượt trở lại.
5. Nếu replay bị kẹt bất thường, xử lý theo runbook storage/TSDB với backup; **không xóa WAL thủ công để “cho nhanh”**.

**Không kết luận:** Health 200 nghĩa TSDB sẵn sàng truy vấn. Health và readiness có hợp đồng khác nhau.

## 14. Một quy trình kiểm tra chỉ đọc, không đổi cấu hình

### 14.1. Bash với curl và jq

Các lệnh dưới đây chỉ gọi **GET**, phù hợp khi bạn đã có quyền truy cập endpoint. Thay `BASE` theo địa chỉ mạng nội bộ/HTTPS thực tế:

~~~bash
BASE='http://127.0.0.1:9090'

# 1. Process/version
curl -fsS "$BASE/api/v1/status/buildinfo" \
  | jq -r '.data | {version, revision, goVersion, buildDate}'

# 2. Runtime + config reload
curl -fsS "$BASE/api/v1/status/runtimeinfo" \
  | jq '.data | {startTime, serverTime, reloadConfigSuccess, lastConfigTime, storageRetention}'

# 3. Những flags quan trọng
curl -fsS "$BASE/api/v1/status/flags" \
  | jq '.data | with_entries(select(.key | test("storage.tsdb|query.lookback|web.enable")))'

# 4. TSDB head và top metric count
curl -fsS "$BASE/api/v1/status/tsdb?limit=10" \
  | jq '.data | {headStats, seriesCountByMetricName}'

# 5. Có thể đọc được config đã nạp hay không?
curl -fsS "$BASE/api/v1/status/config" \
  | jq -e '.status == "success" and (.data.yaml | type == "string")'

# 6. Health và readiness
curl -s -o /dev/null -w 'healthy_http=%{http_code}\n' "$BASE/-/healthy"
curl -s -o /dev/null -w 'ready_http=%{http_code}\n' "$BASE/-/ready"
~~~

Lệnh kiểm tra `status/config` ở bước 5 **chỉ in boolean**, không tiết lộ toàn bộ YAML. Nếu cần xem từng trường config, sử dụng kết nối có quyền và output được redact.

**Lưu ý:** `jq -e` cho exit code khác 0 nếu kết quả false/null; `curl -f` cho exit khác 0 khi HTTP >=400. Trong script hoàn chỉnh, nên xử lý riêng lỗi mạng, HTTP và parser thay vì chỉ lấy stdout cuối.

### 14.2. PowerShell 5.1: thu thập một bảng tóm tắt

~~~powershell
$ErrorActionPreference = 'Stop'
$base = 'http://127.0.0.1:9090'

$build = (Invoke-RestMethod -Uri "$base/api/v1/status/buildinfo").data
$runtime = (Invoke-RestMethod -Uri "$base/api/v1/status/runtimeinfo").data
$tsdb = (Invoke-RestMethod -Uri "$base/api/v1/status/tsdb?limit=10").data
$flags = (Invoke-RestMethod -Uri "$base/api/v1/status/flags").data

[PSCustomObject]@{
    Version = $build.version
    Revision = $build.revision
    StartTime = $runtime.startTime
    LastConfigTime = $runtime.lastConfigTime
    ReloadSuccess = $runtime.reloadConfigSuccess
    HeadSeries = $tsdb.headStats.numSeries
    HeadChunks = $tsdb.headStats.chunkCount
    LookbackDelta = $flags.'query.lookback-delta'
    TSDBPath = $flags.'storage.tsdb.path'
    Retention = $flags.'storage.tsdb.retention.time'
} | Format-List
~~~

Ví dụ không ghi file mới hoặc thay đổi server. Nó giả định endpoint có thể truy cập và các trường tồn tại; nếu server version cũ thiếu `tsdb` stats hoặc flags cụ thể, script cần kiểm tra trường optional trước khi format.

### 14.3. Ghi bằng chứng một cách an toàn

Nếu cần lưu evidence theo quy trình sự cố, nên lưu **có chọn lọc**:

~~~text
Incident UTC timestamp:
Prometheus endpoint/replica identifier:
Build version + revision:
Process startTime:
Last loaded config time + reloadSuccess:
Relevant flag names/values:
headStats.numSeries + chunkCount:
Top metric names and series counts:
Top label names and distinct counts:
WAL state (nếu startup):
Hypothesis and next test:
~~~

Không thu cả file loaded YAML hoặc toàn bộ labels chứa thông tin nội bộ vào hồ sơ công khai. Nếu cần lưu bằng chứng nhạy cảm, phải dùng kho nội bộ được phân quyền và chính sách retention phù hợp.

## 15. Giám sát bằng metrics để biết khi nào cần gọi status API

HTTP status là **snapshot tại lúc được gọi**. Để xem xu hướng dài hạn, nên scrape metrics tự giám sát của chính Prometheus (nếu có đường thu thập phù hợp):

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

~~~promql
prometheus_build_info
~~~

Các metric này cung cấp xu hướng và nhãn phục vụ dashboard/alert; `status/*` giúp kiểm tra state chi tiết của process khi có bất thường.

### 15.1. Cảnh báo reload cấu hình thất bại

Một ví dụ alert rule khi Prometheus tự scrape `/metrics`:

~~~yaml
groups:
  - name: prometheus-self-health
    rules:
      - alert: PrometheusConfigReloadFailed
        expr: prometheus_config_last_reload_successful == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus báo lần reload cấu hình gần nhất thất bại"
~~~

`for: 2m` là ngưỡng minh họa. Nếu **chính Prometheus down**, nó cũng không tự đánh giá alert này; cần hệ thống giám sát bên ngoài hoặc HA phù hợp để phát hiện sự cố process.

### 15.2. Theo dõi head series trong dashboard

~~~promql
prometheus_tsdb_head_series
~~~

Có thể hiển thị tốc độ biến động của gauge bằng hàm gauge phù hợp như:

~~~promql
deriv(prometheus_tsdb_head_series[30m])
~~~

`deriv` ở đây ước lượng xu hướng **series/giây** qua cửa sổ 30 phút, không phải tỷ lệ request. Với head series chịu ảnh hưởng churn, compaction và restart, xu hướng một cửa sổ ngắn cần được diễn giải thận trọng.

Không đặt một ngưỡng `numSeries > N` cho mọi Prometheus instance: capacity thực phụ thuộc RAM, scrape interval, histogram shape, query load, label length, retention, remote write và hardware.

### 15.3. API status và PromQL bổ sung nhau

| Câu hỏi | API status thích hợp | Metric/PromQL có ích |
|---|---|---|
| Hiện đang chạy binary nào? | `status/buildinfo` | `prometheus_build_info` nếu self-scrape |
| Reload gần đây thành công? | `status/runtimeinfo` | `prometheus_config_last_reload_successful` |
| Loaded config có job mới? | `status/config` | `up`, `targets` xác nhận thực tế |
| Query lookback đang set bao nhiêu? | `status/flags` | Kiểm chứng tác động bằng raw query tại T |
| Head có bao nhiêu series? | `status/tsdb` | `prometheus_tsdb_head_series` trend |
| Metric/label nào làm cardinality lớn? | Top tables trong `status/tsdb` | Metadata/raw metric/series queries có giới hạn |
| Persisted blocks ra sao? | `status/tsdb/blocks` experimental | TSDB self-metrics, storage monitoring |
| Startup đang replay WAL? | `status/walreplay` | Readiness và logs/storage metrics |

## 16. Bảng chẩn đoán lỗi khi đọc HTTP API status

| Triệu chứng | Có thể do | Kiểm tra/khắc phục |
|---|---|---|
| `status/tsdb` trả HTTP 404 | Nhầm URL prefix hoặc server/version không hỗ trợ | Kiểm tra `status/buildinfo`, `web.external-url`, proxy path và docs phiên bản |
| `status/tsdb/blocks` không tồn tại | Endpoint experimental hoặc version chưa hỗ trợ | Dùng buildinfo, không suy TSDB không có block |
| `status/config` thấy cấu hình cũ | File trên đĩa đổi nhưng reload chưa thành công | Xem `runtimeinfo.reloadConfigSuccess` và `lastConfigTime`, log reload |
| `status/config` không có comments | API dump YAML không giữ comments | So semantic YAML, không dùng diff text từng byte |
| `status/config` có job nhưng `up` không có | Discovery/relabeling/targets hoặc scrape lỗi | Kiểm tra `/api/v1/targets`, target relabeling, logs và `up` |
| `status/flags` thiếu tên cờ kỳ vọng | Khác version, cấu hình/cờ được đổi | Liệt kê keys trên server thực; không tự điền default |
| Query lookback khác giữa HA replicas | `query.lookback-delta` hoặc query overrides khác nhau | So `status/flags` và `buildinfo` từng process |
| Retention trong flags khác kỳ vọng | Quy trình deploy truyền flags khác file YAML | Kiểm tra startup args, data path, size/time retention |
| `runtimeinfo.reloadConfigSuccess=false` | YAML/rules hoặc reload có lỗi | Xem logs, xác nhận loaded config và chạy validate trước reload |
| `runtimeinfo.startTime` mới bất ngờ | Process restart/rollout/eviction | So orchestration events, process restart, WAL replay |
| `runtimeinfo.timeSeriesCount` khác `headStats.numSeries` | Snapshot khác T/schema/semantics | Đọc cùng process, gần thời gian, không khẳng định phải bằng tuyệt đối |
| `headStats.maxTime` trông như năm rất xa | Nhầm milliseconds với seconds | Chia 1000 trước khi chuyển Unix time |
| `headStats.numSeries` tăng nhanh | Tăng targets hoặc cardinality/labels động | Xem top metric, top label values, đổi instrumentation |
| `labelValueCountByLabelName.user_id` rất cao | User ID đi vào nhãn metric | Dùng logs/traces cho ID; chuẩn hóa route/labels |
| `seriesCountByLabelValuePair` bị cộng lớn hơn `numSeries` | Một series có nhiều label pairs | Không cộng các row pair như các tập không giao nhau |
| `memoryInBytesByLabelName` bị gọi là RAM heap | Đây là thống kê bytes của label values | Dùng Go/process/TSDB metrics để đo memory thực |
| `tsdb/blocks` có nhiều blocks cùng metric | Series xuất hiện qua nhiều khoảng thời gian | Không cộng `numSeries` của blocks để đếm series unique |
| `walreplay` state đang tiến hành, `ready` chưa đạt | WAL đang được phát lại | Theo dõi replay, disk I/O và logs, không xóa WAL |
| `/-/healthy` trả 200 nhưng query lỗi | Health khác readiness/query availability | Kiểm tra `/-/ready` và WAL/TSDB |
| HTTP 200, JSON data thiếu field mong đợi | Schema/status field khác bản hoặc optional | Kiểm tra phiên bản, xử lý thiếu key |
| Response là HTML | Proxy/login/route sai | Kiểm tra status, Content-Type, path và quyền |
| API trả HTTP 403 | Policy/auth/ingress chặn | Dùng quyền hợp lệ, không bypass bảo mật |
| Graph cho TSDB series chậm tăng nhưng snapshot khác | Khác thời điểm scrape vs HTTP read | So timestamps và chiều biến động, không yêu cầu khớp tuyệt đối |
| `prometheus_build_info` absent trong PromQL | Self-scrape chưa có hoặc metrics bị stale | Dùng `status/buildinfo` trực tiếp cho process |
| Hai replicas cùng version string nhưng hành vi khác | Revision, flags, loaded config hoặc data diverge | So cả `revision`, `flags`, `config`, `runtime`, raw data |
| Output lộ URL nội bộ trong ticket | Dump nguyên YAML/labels không redact | Chỉ trích trường cần, kiểm tra quyền và xóa artefact nhạy cảm theo policy |
| Query `status/tsdb?limit=10000` quá nặng | Tăng số thống kê trả về không cần thiết | Giảm limit về 10–20 và chỉ thu mẫu cần điều tra |

### 16.1. Trình tự xử lý một incident

1. Xác minh URL **đúng instance** và `/-/ready`/`/-/healthy`.
2. Ghi `buildinfo.version` + `revision` và `runtimeinfo.startTime`.
3. Kiểm tra `runtimeinfo.reloadConfigSuccess`, `lastConfigTime`.
4. Đọc **có chọn lọc** loaded config và flags liên quan.
5. Nếu dữ liệu thiếu, chuyển sang `targets`, `up`, query raw metrics và scrape logs.
6. Nếu latency/memory tăng, đọc `headStats` + top cardinality tables.
7. Nếu startup chậm, xem `walreplay`, storage I/O và readiness.
8. Nếu nghi persistence/compaction, đọc `tsdb/blocks` khi version hỗ trợ và đối chiếu TSDB metrics.
9. So số liệu **trước/sau thay đổi trên cùng server** trước khi hành động.
10. Chỉ thực hiện restart/reload/admin operations theo quy trình riêng, không dùng chúng làm bước “đọc trạng thái”.

## 17. Bài tập thực hành có đáp án

### Bài A — Endpoint nào trả cấu hình YAML đã nạp?

Người vận hành muốn biết `scrape_interval` đang được loaded vào Prometheus, không phải file trên đĩa vừa sửa. Endpoint nào phù hợp?

**Đáp án:** `GET /api/v1/status/config`, đọc `data.yaml` và parse YAML. Kiểm tra thêm `status/runtimeinfo.reloadConfigSuccess` nếu có thay đổi gần đây.

### Bài B — Retention 7 ngày nằm trong flags hay config?

`status/config` có `global.scrape_interval: 15s`, còn `status/flags` cho `storage.tsdb.retention.time="7d"`. Có thể nói retention là 15 giây không?

**Đáp án:** Không. 15 giây là **scrape interval**, 7 ngày là **retention theo thời gian** được flag cấu hình; còn phải xem giới hạn kích thước/storage policy tương ứng.

### Bài C — Đọc head cardinality

`headStats.numSeries=500000`; `seriesCountByMetricName` cho `http_requests_total=360000`. Phần trăm series của metric này là bao nhiêu?

**Đáp án:** `360000/500000=0.72=72%` trong tập head series của snapshot. Điều đó gợi ý metric cần điều tra, không tự chứng minh bug.

### Bài D — Distinct label values khác number of targets?

`labelValueCountByLabelName` có `user_id=250000`. Có thể suy ra có 250.000 targets Prometheus không?

**Đáp án:** Không. Đây là **250.000 giá trị phân biệt của nhãn `user_id`** trong phạm vi thống kê TSDB head, không phải số targets. Tình huống gợi ý cardinality khó kiểm soát.

### Bài E — Cộng label-pair series counts có hợp lệ?

`seriesCountByLabelValuePair` cho `job=api → 370000` và `namespace=payments → 155000`. Có thể nói tổng head có ít nhất 525.000 series không?

**Đáp án:** Không. Một series có thể đồng thời chứa cả hai label pairs, vì thế phép cộng đếm trùng. Tổng head cần đọc từ `headStats.numSeries`.

### Bài F — memoryInBytesByLabelName nghĩa là RSS?

Bảng thống kê một label có 2.500.000 bytes. Có thể kết luận Prometheus process đang dùng 2,5 MB RAM cho tất cả xử lý liên quan label đó không?

**Đáp án:** Không. API mô tả thống kê dựa trên **tổng độ dài các label values**; nó không phải phép đo chính xác heap/RSS của toàn bộ cấu trúc memory và caches.

### Bài G — Unix timestamp của headStats

`headStats.maxTime` là một số 13 chữ số tính theo milliseconds. Khi dùng hàm chuyển Unix timestamp **seconds**, cần làm gì?

**Đáp án:** **Chia cho 1000** trước, rồi chuyển sang UTC. Không dùng trực tiếp như timestamp seconds.

### Bài H — Vì sao health 200 nhưng readiness chưa có?

`GET /-/healthy` trả 200, `GET /-/ready` trả 503, WAL replay state đang `in progress`. Có thể khẳng định Prometheus đã query-ready?

**Đáp án:** Không. Health chỉ cho biết endpoint HTTP hoạt động; server vẫn có thể đang phát lại WAL và chưa sẵn sàng xử lý truy vấn. Theo dõi replay, readiness và storage health.

### Bài I — TSDB block numSeries có cộng được thành unique history?

Hai blocks chứa cùng metric với cùng label set ở hai khoảng thời gian. Mỗi block có `numSeries=100`. Tổng unique series chắc chắn là 200 không?

**Đáp án:** Không. Cùng series identity có thể xuất hiện trong cả hai blocks. Cộng `numSeries` chỉ là tổng số entries theo block, không phải distinct series trên toàn retention.

### Bài J — Tại sao buildinfo vẫn có mà prometheus_build_info rỗng?

Server còn trả HTTP status/buildinfo nhưng self-scrape job bị xóa. Điều gì xảy ra?

**Đáp án:** `status/buildinfo` đọc trực tiếp build data của process nên vẫn có thể thành công. `prometheus_build_info` trong PromQL cần samples được scrape/lưu trong TSDB, nên có thể absent.

### Bài K — Reload thất bại có nghĩa file trên đĩa không thay đổi?

`runtimeinfo.reloadConfigSuccess=false`, file trên disk đã được edit. Có thể kết luận các thay đổi mới đang hoạt động không?

**Đáp án:** Không. File có thể đã đổi nhưng tiến trình vẫn dùng loaded config cũ. Xem `status/config` và logs; xác minh cú pháp trước khi có một lần reload được phép.

### Bài L — Hai replicas có cùng version nhưng khác kết quả

Replica A và B cùng báo version `3.x.y`, nhưng revision khác nhau. Có được kết luận binary giống hệt nhau không?

**Đáp án:** Không. Cần xem `revision`, build metadata, flags, loaded config và dữ liệu raw từng instance. Cùng version string không bảo đảm cùng binary/feature flags.

### Bài M — Dùng limit=10 có xóa series khỏi TSDB không?

Người dùng đặt `/api/v1/status/tsdb?limit=10`. API chỉ trả 10 entries của từng bảng. Nó có làm head giảm còn 10 series không?

**Đáp án:** Không. `limit` chỉ giới hạn **số mục trong mỗi bảng thống kê response**, không thay đổi dữ liệu hoặc retention.

### Bài N — Label cardinality tăng sau deploy

Một service thêm nhãn `route="/orders/84721"` với một giá trị khác cho mỗi request. Chỉ số nào sẽ gợi ý vấn đề và hướng sửa?

**Đáp án:** `labelValueCountByLabelName` của `route` tăng mạnh; `seriesCountByMetricName` của metric request cũng có thể tăng. Dùng route pattern `/orders/{id}` hoặc nhãn hữu hạn; chuyển ID từng request sang logs/traces.

### Bài O — Dùng API nào để khởi tạo TSDB snapshot?

Người học chỉ được phép **đọc trạng thái**. Có nên gọi `POST /api/v1/admin/tsdb/snapshot` trong bài lab không?

**Đáp án:** Không. Snapshot là **TSDB Admin API** và là hành động; bài chỉ đọc state qua `GET /api/v1/status/...`. Không bật `web.enable-admin-api` chỉ để xem head stats.


## 18. Checklist production: đọc TSDB, config và process status an toàn

### 18.1. Xác minh process và phiên bản

- [ ] Đang gọi đúng **Prometheus instance**, không phải một proxy trỏ ngẫu nhiên sang HA replica khác.
- [ ] URL, reverse proxy prefix, HTTPS và quyền truy cập đã được kiểm tra.
- [ ] Đã đọc `/api/v1/status/buildinfo` và lưu **version + revision** cần thiết cho incident.
- [ ] Đã đọc `runtimeinfo.startTime` để nhận biết restart/rollout gần đây.
- [ ] Biết `prometheus_build_info` trong TSDB **khác** với buildinfo của process HTTP nếu self-scrape đang lỗi.
- [ ] Nếu dùng endpoint mới, đã xác nhận phiên bản hỗ trợ hoặc đọc OpenAPI/docs phù hợp với bản đang chạy.
- [ ] JSON parser xử lý optional fields và schema khác nhau giữa các phiên bản.
- [ ] Script không coi HTTP 200 với data rỗng hoặc field missing là giá trị 0 mặc định.

### 18.2. Kiểm tra loaded config và flags

- [ ] Dùng `/api/v1/status/config` để đọc **YAML hiện đã nạp**, không chỉ nhìn file trên disk.
- [ ] Biết `data.yaml` là **chuỗi YAML trong JSON**, không phải object `data.global`.
- [ ] Không dựa vào comments hoặc byte-for-byte diff vì API dump YAML có thể bỏ comments.
- [ ] Đã kiểm tra `runtimeinfo.reloadConfigSuccess` và `lastConfigTime` khi có thay đổi gần đây.
- [ ] Khi reload thất bại, không cho rằng YAML trên disk đã trở thành active config.
- [ ] Đã đọc `/api/v1/status/flags` để biết retention, lookback, data path, lifecycle/admin settings khi cần.
- [ ] Không suy ra flag values từ ví dụ tài liệu; luôn lấy từ process mục tiêu.
- [ ] Phân biệt `scrape_interval`, `evaluation_interval`, `query.lookback-delta` và `storage.tsdb.retention.time`.
- [ ] Sau khi config loaded, vẫn kiểm tra `targets`, `up` và raw metrics để xác nhận hệ thống thực sự thu thập.

### 18.3. Phân tích TSDB và cardinality

- [ ] Biết `headStats.numSeries` là số series của **TSDB head**, không phải tổng unique series của retention.
- [ ] Biết `chunkCount` không phải số series, samples hay byte.
- [ ] Biết `headStats.minTime`/`maxTime` dùng **milliseconds** và chuyển timestamp đúng đơn vị.
- [ ] Đã xem `seriesCountByMetricName` để tìm metrics chiếm nhiều series.
- [ ] Đã xem `labelValueCountByLabelName` để tìm nhãn có nhiều distinct values.
- [ ] Đã xem `seriesCountByLabelValuePair` và không cộng các rows như những tập series không chồng lấp.
- [ ] Không dùng `memoryInBytesByLabelName` như số đo chính xác process RSS/heap.
- [ ] Hiểu `limit` giới hạn entries thống kê, không hạn chế cardinality thực.
- [ ] So snapshot trước/sau thay đổi ở **cùng process và có timestamp UTC**.
- [ ] Đã đối chiếu với `prometheus_tsdb_head_series`/process memory/query load khi tìm nguyên nhân tăng tài nguyên.
- [ ] Không vội drop metric đang phục vụ alert/dashboard khi chỉ thấy nó đứng đầu bảng series counts.
- [ ] Nếu là nhãn route, đã kiểm tra route pattern không chứa ID biến thiên theo request.

### 18.4. Persistence, khởi động và bảo mật

- [ ] Biết `/api/v1/status/tsdb/blocks` là endpoint **experimental**, có thể thay đổi theo version.
- [ ] Không cộng `stats.numSeries` của các blocks để suy ra tổng unique series.
- [ ] Không coi absence của block hoặc một khoảng min/max là bằng chứng duy nhất của mất dữ liệu.
- [ ] Nếu startup chậm, xem `/api/v1/status/walreplay` và `/-/ready`; phân biệt health với readiness.
- [ ] Không xóa WAL hay chạy TSDB admin actions chỉ vì WAL replay đang tiến hành.
- [ ] Không bật `--web.enable-admin-api` hoặc `--web.enable-lifecycle` để đọc status.
- [ ] Đã giới hạn quyền truy cập đến config, flags, runtime và label metadata qua network/proxy.
- [ ] Không đưa raw YAML chứa thông tin hạ tầng vào ticket/log công khai.
- [ ] Đã kiểm tra những command trong bài lab đều là **GET/read-only** trước khi áp dụng.
- [ ] Với incident nghiêm trọng, hành động restart/reload/delete/backfill có quy trình thay đổi và backup riêng.

### 18.5. Kiểm tra kết luận, không chỉ thu dữ liệu

- [ ] Mỗi kết luận gắn với **endpoint, process identity, UTC timestamp và field cụ thể**.
- [ ] Có phân biệt kết quả **trực tiếp từ process HTTP** với một metric được scrape lưu trong TSDB.
- [ ] Có đối chiếu config + flags + runtime + buildinfo khi thấy hai replicas khác nhau.
- [ ] Cardinality tăng được đánh giá cùng số targets, thay đổi instrumentation và top labels.
- [ ] Nếu cần đo xu hướng nhiều giờ/ngày, dùng time-series self-metrics thay vì chỉ chụp HTTP snapshot.
- [ ] Các chẩn đoán đều kèm **kiểm chứng tiếp theo** bằng raw metrics, targets, logs hoặc storage monitoring khi cần.

**Điểm cần nhớ:** Chẩn đoán một Prometheus đúng cách không phải chỉ hỏi “có bao nhiêu series?” hoặc “version bao nhiêu?”. Hãy nối ba lớp bằng chứng: **(1) TSDB head/cardinality, (2) YAML loaded và startup flags, (3) runtime/build/reload/WAL state**. Sau đó mới đối chiếu với `up`, raw queries, Grafana và hành vi nghiệp vụ. HTTP status API là công cụ **quan sát trạng thái**, không phải giấy phép để thay đổi hoặc xóa dữ liệu.

## 19. Tài liệu tham khảo chính thức

1. [Prometheus HTTP API — Status: config, flags, runtimeinfo, buildinfo, tsdb, blocks, WAL replay](https://prometheus.io/docs/prometheus/latest/querying/api/)
2. [Prometheus Management API — healthy, ready, reload, quit](https://prometheus.io/docs/prometheus/latest/management_api/)
3. [Prometheus configuration — global scrape/evaluation, scrape_configs, TSDB settings](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
4. [Prometheus storage — local TSDB, WAL, retention và block lifecycle](https://prometheus.io/docs/prometheus/latest/storage/)
5. [Prometheus data model — time series identity và labels](https://prometheus.io/docs/concepts/data_model/)
6. [Prometheus metric and label naming — kiểm soát cardinality](https://prometheus.io/docs/practices/naming/)
7. [Prometheus instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
8. [Prometheus querying basics — time selectors và staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
9. [Prometheus query operators — aggregation và vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
10. [Prometheus command-line promtool — kiểm tra cấu hình và rule files](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
11. [Prometheus recording rules — cấu hình rule và reload](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
12. [Prometheus alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)

**Ghi chú phiên bản:** Các endpoint `/api/v1/status/config`, `flags`, `runtimeinfo`, `buildinfo` và `tsdb` được mô tả theo tài liệu Prometheus chính thức hiện hành tại thời điểm soạn bài (06/12/2026). Endpoint `tsdb/blocks` được đánh dấu **experimental**; cấu trúc `runtimeinfo` và tiến độ WAL replay có thể thay đổi. Khi vận hành một bản Prometheus cụ thể, hãy ưu tiên API response và tài liệu đúng phiên bản đó thay vì hardcode các field minh họa trong bài.
