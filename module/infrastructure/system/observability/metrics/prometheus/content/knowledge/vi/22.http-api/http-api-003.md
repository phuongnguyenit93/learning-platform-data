# Truy vấn theo khoảng qua /api/v1/query_range với start, end và step

## 1. Bài toán: lấy dữ liệu Prometheus cho biểu đồ thời gian

Một ứng dụng quản trị hoặc dashboard Grafana cần hiển thị tốc độ HTTP request của dịch vụ `checkout` từ 09:00 đến 10:00, với mỗi điểm cách nhau một phút. Thay vì tự tải mọi mẫu scrape rồi tính toán thủ công, client có thể gọi **Prometheus HTTP API**:

~~~text
GET /api/v1/query_range
    ?query=<PromQL được URL-encode>
    &start=<thời điểm bắt đầu>
    &end=<thời điểm kết thúc>
    &step=<khoảng cách giữa các lần đánh giá>
~~~

Ví dụ:

~~~bash
curl --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'start=2026-12-01T09:00:00+07:00' \
  --data-urlencode 'end=2026-12-01T10:00:00+07:00' \
  --data-urlencode 'step=1m'
~~~

Giả sử Prometheus có dữ liệu cho thời gian được yêu cầu, API trả JSON với `data.resultType="matrix"`, mỗi series chứa các điểm thời gian và giá trị do **PromQL đánh giá tại từng mốc**.

Ba hiểu nhầm thường gây lỗi:

1. **`query_range` không có nghĩa là “trả tất cả raw samples trong khoảng”.** Nó đánh giá cùng biểu thức PromQL nhiều lần, tại các mốc `start, start+step, ...`.
2. **`step` không phải `scrape_interval`.** Scrape quyết định thời điểm thu thập; step quyết định độ phân giải của kết quả truy vấn.
3. **`[5m]` trong `rate(metric[5m])` không phải độ dài của toàn truy vấn.** Mỗi điểm của biểu đồ được tính từ một cửa sổ năm phút riêng, lùi từ chính mốc đánh giá ấy.

Bài thuộc chương **HTTP API**, module `OBSERVABILITY_METRICS_PROMETHEUS`. Kiến thức kết nối việc vận hành Prometheus từ metrics chuỗi thời gian, scrape, discovery/relabeling đến PromQL, thiết kế nhãn, recording/alerting rules, lưu trữ TSDB, Grafana và kiểm soát chi phí truy vấn/cardinality.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Gửi request `GET` hoặc `POST` tới `/api/v1/query_range` với `query`, `start`, `end`, `step` chính xác.
- Dùng timestamps RFC3339 hoặc Unix seconds mà không nhầm mili-giây và múi giờ.
- Tính số mốc đánh giá và dự đoán điểm cuối khi `end` không chia hết cho `step`.
- Hiểu quan hệ giữa range query, instant query, instant selector, lookback, staleness và range selector.
- Giải thích định dạng JSON `matrix`, giá trị dạng chuỗi và mẫu native histogram.
- Chọn độ phân giải phù hợp giữa khả năng đọc biểu đồ và chi phí CPU/TSDB.
- Diễn giải dữ liệu bị thiếu, status `success` kèm `warnings/infos` và mã lỗi HTTP.
- Viết truy vấn thực tế cho uptime, throughput, tỷ lệ lỗi và p95 latency.
- Phân biệt truy vấn kéo lịch sử, downsampling hiển thị và ghi dữ liệu qua recording rule.

## 2. Mô hình tư duy: lặp lại một instant query trên nhiều mốc

PromQL có thể được đánh giá ở **một thời điểm** hoặc **nhiều thời điểm**. Với `/api/v1/query_range`, Prometheus thực hiện về mặt ngữ nghĩa tương đương:

~~~text
for t = start; t <= end; t = t + step:
    vector_t = evaluate_promql(query, evaluation_time=t)
    append vector_t into returned time series
~~~

Đoạn trên là **mã giả để hiểu semantics**, không mô tả nội bộ engine hay một vòng lặp shell mà người dùng cần chạy.

~~~mermaid
flowchart LR
    A["Client: query + start + end + step"] --> B["Prometheus /api/v1/query_range"]
    B --> C["Evaluate PromQL tại t0"]
    B --> D["Evaluate tại t0 + step"]
    B --> E["Evaluate tại t0 + 2×step ..."]
    C --> F["Ghép kết quả theo bộ labels"]
    D --> F
    E --> F
    F --> G["JSON matrix: mỗi series có values[]"]
    G --> H["Grafana / application chart"]
~~~

### 2.1. Ví dụ năm mốc thời gian

Cho:

~~~text
start = 2026-12-01T00:00:00Z
end   = 2026-12-01T00:04:00Z
step  = 60s
~~~

Các mốc đánh giá là:

~~~text
00:00:00
00:01:00
00:02:00
00:03:00
00:04:00
~~~

**Cả start và end đều bao gồm** nếu end trùng một mốc của dãy bước.

Tại mỗi mốc, biểu thức như `up{job="prometheus"}` trả **một sample hiện hành/series** (nếu selector tìm được sample hợp lệ). Năm kết quả đó được sắp vào `values[]` của series tương ứng.

### 2.2. Số mốc đánh giá

Với `end >= start` và `step > 0`, bỏ qua các giới hạn bảo vệ của server, số lần đánh giá trên lưới thời gian là:

~~~text
N = floor((end - start) / step) + 1
~~~

Nếu `start=00:00`, `end=00:05` và `step=60s` thì N=6 (các mốc 00:00 đến 00:05).

Nếu `end=00:05:20`, vẫn với `step=60s`, điểm cuối cùng là **00:05:00**, không có điểm 00:05:20 vì bước tiếp theo 00:06:00 nằm sau `end`.

Khi `start=end`, một mốc có thể được đánh giá. Nếu `end<start` hoặc `step<=0`, request không hợp lệ. Mốc đánh giá tồn tại **không bảo đảm có sample được trả** tại mốc ấy.

### 2.3. Một range query khác với range vector

Ba khái niệm hay bị trộn:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Range query** qua HTTP | `/api/v1/query_range?start=...&end=...&step=...` | Lặp đánh giá PromQL nhiều lần |
| **Range vector selector** trong PromQL | `http_requests_total[5m]` | Tập các mẫu **trong 5 phút trước một evaluation time** |
| **Subquery** trong PromQL | `(rate(http_requests_total[5m]))[1h:1m]` | Đánh giá biểu thức con trên lưới thời gian bên trong PromQL |

Endpoint `query_range` yêu cầu biểu thức gốc có kiểu **instant vector hoặc scalar**. Một range vector thuần như `up[5m]` không phải kết quả gốc hợp lệ để biểu diễn thành biểu đồ API; cần bọc nó trong hàm trả instant vector:

~~~promql
avg_over_time(up[5m])
rate(http_requests_total[5m])
max_over_time(node_load1[1h])
~~~

Không gọi `query_range` là chức năng tải raw TSDB chunks; kết quả đến từ **query engine**, không phải bản dump các điểm gốc.

## 3. Tham số bắt buộc: query, start, end và step

HTTP API có hai phương thức cho endpoint:

~~~http
GET /api/v1/query_range
POST /api/v1/query_range
~~~

Các tham số cốt lõi:

| Tên | Bắt buộc | Định dạng | Chức năng |
| --- | --- | --- | --- |
| `query` | Có | Chuỗi PromQL đã encode khi truyền HTTP | Biểu thức đánh giá tại mọi bước |
| `start` | Có | RFC3339 hoặc Unix timestamp **giây** | Thời điểm đánh giá đầu tiên, bao gồm |
| `end` | Có | RFC3339 hoặc Unix timestamp **giây** | Biên trên thời gian, bao gồm nếu trùng bước |
| `step` | Có | Khoảng thời gian như `15s`, `1m` hoặc số giây dạng số thực | Khoảng cách giữa hai lần đánh giá |
| `timeout` | Không | Khoảng dương như `30s` | Giới hạn thời gian query, không vượt giới hạn server |
| `limit` | Không | Số nguyên, `0` là không giới hạn theo tham số này | Giới hạn **số series trả về**, không phải số điểm/series |
| `lookback_delta` | Không | Duration như `5m` hoặc số giây | Ghi đè lookback cho query này |
| `stats` | Không | Ví dụ `true` hoặc `all` trên server hỗ trợ | Bổ sung thống kê query trong response |

Một số phiên bản Prometheus có thêm tham số giới hạn query cost theo feature flag; kiểm tra OpenAPI/tài liệu **đúng phiên bản đang chạy** trước khi sử dụng. Trong bài thực hành cơ bản, bốn tham số đầu là đủ.

### 3.1. `query` là biểu thức PromQL, không phải tên metric bắt buộc

Có thể truyền selector:

~~~promql
up{job="checkout"}
~~~

hoặc biểu thức phức tạp:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Khi gửi qua HTTP, phải URL-encode dấu cách, dấu ngoặc, dấu ngoặc nhọn, toán tử và ký tự `+`/`&`/`=` có thể xuất hiện trong PromQL.

Ví dụ dùng `curl --data-urlencode` sẽ tránh nhiều lỗi do nối query string thủ công.

### 3.2. `start` và `end` lấy theo timestamp, không phải khoảng dữ liệu tải thô

Ví dụ:

~~~text
start=2026-12-01T00:00:00Z
end=2026-12-01T01:00:00Z
step=1m
~~~

Prometheus đánh giá **61 mốc** (từ phút 00 đến phút 60). Khi `query=rate(http_requests_total[5m])`, mốc đầu 00:00 cần các counter samples của **5 phút trước 00:00**.

Do đó engine có thể đọc dữ liệu **trước start** để tính các cửa sổ PromQL. Không phải đọc dữ liệu ngoài khoảng mong muốn là bug.

### 3.3. `step` là độ phân giải đánh giá

Một tham số hợp lệ:

~~~text
step=30s
step=1m
step=120
step=0.5
~~~

Hai dạng duration và số giây có cùng ý nghĩa khi tương đương: `step=1m` bằng 60 giây; `step=120` bằng hai phút.

Không nhầm:

~~~text
step=60      # 60 giây
step=60s     # 60 giây
step=60ms    # 0,06 giây, rất dày
~~~

Chọn `step` quá nhỏ có thể tạo hàng nghìn tới hàng triệu mốc đánh giá, vượt giới hạn API hoặc timeout. Chọn `step` quá lớn có thể bỏ qua những đoạn biến động ngắn.

## 4. Thời gian RFC3339, Unix seconds và múi giờ

### 4.1. Hai cách biểu diễn cùng một thời điểm

Prometheus chấp nhận timestamp:

~~~text
2024-01-01T00:00:00Z
1704067200
~~~

Cả hai biểu diễn **2024-01-01 00:00:00 UTC**. Unix timestamp ở đây là **số giây tính từ epoch**; có thể dùng phần thập phân để biểu diễn dưới một giây.

Sai lầm phổ biến:

~~~text
1704067200000
~~~

Đây thường là Unix **milliseconds** từ JavaScript/Java và sẽ bị hiểu là số **giây** nếu đưa thẳng vào API — mốc tương lai rất xa hoặc bị từ chối. Trước khi gửi timestamp ở milliseconds, phải **chia 1000**.

### 4.2. Thời gian ở Việt Nam

Ví dụ hai giá trị RFC3339 sau chỉ **cùng một thời điểm**:

~~~text
2026-12-01T09:00:00+07:00
2026-12-01T02:00:00Z
~~~

Do Việt Nam dùng UTC+07:00, chọn `+07:00` hoặc chuyển sang `Z` (UTC) đều được nếu timestamp viết hợp lệ.

Khi làm dashboard đa vùng, ưu tiên chuẩn hóa các mốc lưu/truyền thành UTC và chỉ **đổi cách hiển thị** tại client. Đừng gửi timestamp “2026-12-01 09:00” không timezone rồi giả định Prometheus hiểu đó là giờ máy của người dùng.

### 4.3. RFC3339 cần encode khi dùng URL

Dấu `+` trong timezone `+07:00` thường được form decoder hiểu là dấu cách nếu nối chuỗi URL thủ công:

~~~text
start=2026-12-01T09:00:00+07:00
~~~

Vì vậy dùng:

~~~bash
curl --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'start=2026-12-01T09:00:00+07:00' \
  --data-urlencode 'end=2026-12-01T10:00:00+07:00' \
  --data-urlencode 'step=1m'
~~~

hoặc dùng `Z` với offset đã được quy đổi. Tránh sửa bằng cách xóa `+07:00` mà không đổi giờ, vì điều đó làm lệch mốc đánh giá bảy tiếng.

### 4.4. Lưu ý retention và dữ liệu tương lai

Timestamp hợp lệ không đồng nghĩa TSDB có dữ liệu ở mốc ấy. Query quá xa về quá khứ so với retention có thể trả:

~~~json
{"status":"success","data":{"resultType":"matrix","result":[]}}
~~~

Điều này **không chứng minh trước đây metric chưa từng tồn tại**; dữ liệu có thể đã hết retention. Query tới thời gian tương lai cũng không tạo sample tương lai.

## 5. Thực hành cơ bản với curl GET

Ví dụ Prometheus Server chạy trên máy local ở cổng 9090.

### 5.1. Query health `up` trong năm phút

~~~bash
curl --fail-with-body --get \
  'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T00:05:00Z' \
  --data-urlencode 'step=1m'
~~~

**Lưu ý tính tương thích:** `--fail-with-body` cần phiên bản curl hỗ trợ tùy chọn này. Với curl cũ, có thể thay bằng `--fail --silent --show-error`, nhưng cách xử lý HTTP error body sẽ khác.

Yêu cầu này đánh giá `up{job="prometheus"}` tại **sáu mốc**:

~~~text
00:00, 00:01, 00:02, 00:03, 00:04, 00:05 UTC
~~~

Kết quả thực phụ thuộc việc Prometheus có lưu dữ liệu ngày 2026-12-01 hay không; các ví dụ JSON phía dưới là **dữ liệu minh họa**, không phải kết quả đã chạy trên máy.

### 5.2. Query throughput từ counter

~~~bash
curl --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'start=2026-12-01T09:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:00:00Z' \
  --data-urlencode 'step=1m'
~~~

Ở mỗi phút T, `rate(...[5m])` ước lượng request/giây **từ một cửa sổ năm phút kết thúc tại T**. Không lấy phân vị của counter tích lũy để gọi đó là throughput hoặc latency.

Nếu metric của ứng dụng là `http_server_requests_seconds_count` (Micrometer/Spring Boot) thay vì `http_requests_total`, hãy đổi tên metric và nhãn theo `/actuator/prometheus` thực tế.

### 5.3. Kiểm tra response gọn bằng jq

~~~bash
curl --silent --show-error --get \
  'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T00:05:00Z' \
  --data-urlencode 'step=1m' \
  | jq '{
      status,
      warnings: (.warnings // []),
      infos: (.infos // []),
      resultType: .data.resultType,
      series: (.data.result | length)
    }'
~~~

Dùng `jq` để xem nhanh số series, không in toàn bộ JSON lên terminal. Nếu JSON chứa native histograms, payload có thể rất dài; đừng ghi log raw responses vô hạn trên production.

## 6. Gửi POST form-encoded để tránh URL quá dài

Khi biểu thức dài hoặc proxy giới hạn chiều dài URL, API hỗ trợ `POST /api/v1/query_range` với body kiểu:

~~~http
Content-Type: application/x-www-form-urlencoded
~~~

Ví dụ:

~~~bash
curl --request POST \
  'http://localhost:9090/api/v1/query_range' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum by (service) (rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'start=2026-12-01T09:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:00:00Z' \
  --data-urlencode 'step=60s'
~~~

**Phân biệt:**

- Với `GET`, `curl --get --data-urlencode` đưa các tham số đã encode vào URL.
- Với `POST`, không dùng `--get`; `--data-urlencode` gửi các tham số trong form body.
- Cả hai gọi **cùng một endpoint ngữ nghĩa**, không phải query language khác nhau.
- Không gửi body JSON tùy ý rồi giả định endpoint này phân tích `query/start/end/step` trong JSON; dùng form-encoded theo giao diện chính thức.

Một số deployment có reverse proxy/auth gateway; kiểm tra route, method policy, authentication và rate limiting của chính môi trường đó.

## 7. Đọc response JSON kiểu matrix

### 7.1. Dạng response cho float samples

Một response **minh họa** (không phản ánh dữ liệu thật của bất kỳ Prometheus cụ thể):

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-a:9090"
        },
        "values": [
          [1704067200, "1"],
          [1704067260, "1"],
          [1704067320, "0"]
        ]
      },
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-b:9090"
        },
        "values": [
          [1704067200, "1"],
          [1704067260, "0"],
          [1704067320, "1"]
        ]
      }
    ]
  }
}
~~~

Các timestamp trên là Unix seconds ứng với **2024-01-01 00:00, 00:01, 00:02 UTC**; giả sử query dùng start/end/step đúng ba mốc đó.

Trường:

- `status="success"`: request đã được xử lý thành công ở tầng API.
- `data.resultType="matrix"`: kết quả query range.
- `data.result[]`: danh sách **time series** trong kết quả, mỗi mục có bộ nhãn `metric`.
- `metric`: các label name/value của series sau khi expression được tính.
- `values[]`: danh sách cặp `[timestamp_seconds, "sample_value"]`.
- Giá trị `"1"` và `"0"` là **chuỗi JSON**, nên client phải parse thành số khi muốn tính toán.

Tại sao sample value là chuỗi? JSON không có representation chuẩn cho `NaN`, `+Inf` và `-Inf`. Prometheus truyền giá trị float dưới dạng string để bảo toàn các trường hợp đặc biệt.

### 7.2. Kết quả dạng matrix không bắt buộc có mọi bước

Ví dụ một series chỉ có mẫu ở 00:00 và 00:02:

~~~json
{
  "metric": {"job": "checkout", "instance": "checkout-a:9090"},
  "values": [
    [1704067200, "1"],
    [1704067320, "1"]
  ]
}
~~~

Điều này **không có nghĩa** Prometheus nội suy zero tại 00:01. Nó có thể phản ánh selector không có sample hợp lệ tại bước ấy, metric chưa tồn tại hoặc bị stale.

**Không tự điền zero cho mọi ô thiếu** nếu chưa hiểu metric: 0 request/s khác với không có dữ liệu, `up=0` khác với target biến mất.

### 7.3. Kết quả hoàn toàn rỗng

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": []
  }
}
~~~

Ý nghĩa duy nhất có thể chắc chắn: **biểu thức không tạo time series nào trong khoảng evaluation time được yêu cầu**. Các khả năng:

- Sai metric name/label selector.
- Dữ liệu đã hết retention.
- Chưa bắt đầu scrape metric.
- Series stale hoặc thiếu sample hợp lệ tại các mốc.
- Expression dùng phép chia/vector matching bị rỗng.
- Hàm cần range samples nhưng không có đủ dữ liệu.
- Các nhóm kết quả bị loại vì sample-type/bucket incompatibility và có warning.

Không coi HTTP 200 + result rỗng là “metric bằng 0”.

### 7.4. Native histogram trong response

Prometheus có thể trả native histogram samples trong trường `histograms` bên cạnh hoặc thay cho `values`:

~~~json
{
  "metric": {"job": "checkout", "instance": "checkout-a:9090"},
  "histograms": [
    [
      1704067200,
      {
        "count": "100",
        "sum": "24.5",
        "buckets": [
          [0, "0", "0.1", "60"],
          [0, "0.1", "0.3", "30"],
          [0, "0.3", "1", "10"]
        ]
      }
    ]
  ]
}
~~~

Đây là **ví dụ hình dạng JSON đơn giản hóa**, không được coi là toàn bộ schema/giá trị hợp lệ của mọi loại native histogram và không được sử dụng làm dữ liệu đo thực.

Trong schema thật, mỗi bucket có quy tắc biên (open/closed), hai ranh giới và count. Một series trong matrix có thể có `values`, `histograms` hoặc **cả hai ở những timestamps khác nhau**; tại một timestamp chỉ một loại sample. Client cần hỗ trợ cả hai nếu truy vấn các native histograms.

Với p95 duration, phần lớn client nên gọi `histogram_quantile(...)` để nhận **float values theo thời gian**, thay vì tự ước lượng p95 từ từng native histogram của API.

## 8. `step` không tạo thêm raw samples và không thay đổi scrape_interval

### 8.1. Trường hợp step nhỏ hơn scrape interval

Giả sử Prometheus scrape `up` mỗi 30 giây:

~~~text
Raw scrape samples:
00:00:00 -> up=1
00:00:30 -> up=1
00:01:00 -> up=0
~~~

Bạn gửi query range với `step=10s`:

~~~text
Evaluation steps:
00:00:00
00:00:10
00:00:20
00:00:30
00:00:40
00:00:50
00:01:00
~~~

Ở nhiều bước giữa các lần scrape, instant selector `up` có thể **dùng lại sample gần nhất trong lookback**. Kết quả có thể là:

~~~text
00:00:00 -> 1
00:00:10 -> 1
00:00:20 -> 1
00:00:30 -> 1
00:00:40 -> 1
00:00:50 -> 1
00:01:00 -> 0
~~~

Đây **không phải nội suy** sáu sample mới. Đó là đánh giá cùng selector tại bảy mốc, chọn các sample gốc còn hợp lệ.

Tăng độ phân giải từ 30s xuống 1s **không tạo độ chính xác một giây** nếu nguồn chỉ được scrape 30 giây một lần.

### 8.2. Trường hợp step lớn hơn scrape interval

Với scrape 15 giây và `step=5m`, mỗi lần đánh giá `up` chỉ tạo một điểm trên năm phút. Trong một khoảng dài giữa hai điểm có thể từng xảy ra `up=0` rồi hồi phục, nhưng biểu đồ lấy mẫu thưa có thể **không hiển thị biến cố**.

Muốn đo tỷ lệ scrape thành công trong mỗi cửa sổ, dùng một biểu thức tổng hợp theo thời gian, ví dụ:

~~~promql
avg_over_time(up{job="checkout"}[5m])
~~~

Đây là **trung bình các sample up trong cửa sổ năm phút**, không phải bằng chứng tuyệt đối về availability theo từng giây. Nếu scrape bị gián đoạn lâu khiến ít samples, giá trị cũng có bias; đánh giá thêm completeness của telemetry.

### 8.3. Lookback delta và staleness

Instant selector thường dùng mẫu gần nhất **trong khoảng lookback** (Prometheus thường mặc định khoảng 5 phút) ở evaluation time, trừ ảnh hưởng của staleness markers. Nếu series dừng được xuất và sample quá cũ hoặc bị đánh dấu stale, nó có thể biến mất khỏi query range từ một bước nào đó.

Điều này giải thích:

- Một series có thể có **đoạn trống** trong `values[]`.
- Một series đã bị xóa khỏi discovery có thể ngừng xuất hiện dù TSDB vẫn còn mẫu quá khứ.
- Chỉ giảm `step` không thể phục hồi dữ liệu không có hoặc đã stale.
- Ghi đè `lookback_delta` cho truy vấn có thể thay đổi khả năng dùng mẫu cũ, nhưng không giải quyết lỗi scrape hay biến dữ liệu cũ thành dữ liệu mới.

**Không tăng lookback quá lớn để che lỗi telemetry** nếu dashboard đang phục vụ quyết định vận hành thời gian thực.

## 9. `step` và cửa sổ trong `rate(metric[W])` là hai nút điều khiển riêng

### 9.1. Giải thích bằng timeline

Query:

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

Tham số API:

~~~text
start = 09:00
end   = 09:10
step  = 1m
~~~

Prometheus đánh giá:

~~~text
t=09:00 -> rate trên [08:55, 09:00]
t=09:01 -> rate trên [08:56, 09:01]
t=09:02 -> rate trên [08:57, 09:02]
...
t=09:10 -> rate trên [09:05, 09:10]
~~~

Các khoảng trên là **mô tả trực quan**, không phải quy tắc biên chính xác của mọi hàm. Trong PromQL, range selector thường lấy các sample từ khoảng mở ở đầu và đóng ở cuối của cửa sổ.

Bằng cách chọn `[5m]`, mỗi điểm thể hiện tốc độ request trung bình ước lượng trên cửa sổ năm phút, được cập nhật theo `step=1m`.

### 9.2. Đổi step không đổi độ dài cửa sổ rate

Nếu đổi:

~~~text
step=10s
~~~

mà giữ:

~~~promql
rate(http_requests_total[5m])
~~~

thì số điểm tăng khoảng sáu lần so với step=1m trên cùng khoảng thời gian, nhưng **mỗi điểm vẫn dùng cửa sổ 5 phút**.

Nếu đổi range selector thành `[1m]` mà giữ `step=1m`, mỗi điểm dùng **một phút counter samples**. Khi scrape thưa hoặc jitter, có thể thiếu mẫu để rate hoặc kết quả nhiễu hơn.

### 9.3. Nguyên tắc chọn rate window

Không dùng công thức cố định cho mọi hệ thống. Một số gợi ý vận hành:

- Cửa sổ rate phải có **đủ mẫu counter** để ước lượng có ý nghĩa.
- Thường cần lớn hơn nhiều lần `scrape_interval` để chịu jitter/missed scrapes; nhiều dashboard dùng khoảng từ vài phút trở lên.
- Cửa sổ dài giúp đường rate ổn định nhưng phản ứng chậm hơn với biến động.
- Cửa sổ ngắn phản ứng nhanh nhưng dễ nhiễu và có thể thiếu dữ liệu.
- Trong Grafana, `$__interval` thường liên quan độ phân giải query; `$__rate_interval` được thiết kế để chọn range cho `rate` dựa trên interval và scrape settings. Chúng **không phải cùng một biến**, không thay thế lẫn nhau tùy tiện.

### 9.4. Đừng tự nghĩ rằng step=60s sẽ khiến rate thành requests/minute

`rate(counter[5m])` cho giá trị **đơn vị/giây**, bất kể `step` là 10s, 60s hay 5m. Tham số step quyết định **khoảng cách giữa các điểm**, không đổi đơn vị của giá trị.

Nếu cần request/phút, có thể nhân rate với 60:

~~~promql
60 * sum(rate(http_requests_total[5m]))
~~~

Nhưng hãy chú thích đúng đơn vị sau chuyển đổi và hiểu đó vẫn là tốc độ trung bình ước lượng, không phải số đếm chính xác trong từng phút. Nếu cần số event trong cửa sổ một phút, xem xét `increase(counter[1m])` và điều kiện đủ samples.

## 10. Truy vấn thực tế phục vụ dashboard vận hành

Các metric names sau mang tính minh họa; phải đối chiếu exporter, Micrometer/Spring Boot hoặc recording rules của hệ thống.

### 10.1. Kiểm tra target scrape thành công

~~~promql
up{job="checkout"}
~~~

Tại mỗi step, giá trị 1 thường là scrape thành công, 0 là scrape thất bại. Nếu series **không có mặt**, không tự suy luận 0: target có thể đã biến mất khỏi service discovery.

Nếu mục tiêu là phát hiện job biến mất:

~~~promql
absent(up{job="checkout"})
~~~

Hàm này trả sample 1 khi **không có bất kỳ series nào** cho job tại mốc đánh giá. Nếu còn một Pod, không phát hiện Pod khác bị thiếu; cần inventory/desired replicas cho giám sát từng instance.

### 10.2. Traffic request/s

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Kết quả là request/s mỗi service. Dùng `rate` **trước** `sum` để xử lý counter reset theo từng series.

### 10.3. Tỷ lệ HTTP 5xx

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout",status=~"5.."}[5m])
)
/
on(service)
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Đây là tỷ lệ từ 0 đến 1 khi các series phù hợp và mẫu số có traffic. Nếu chưa từng tạo series 5xx, tử số có thể rỗng; **không tự trả tỷ lệ 0**. Mẫu số 0 cũng cần xử lý cẩn thận.

Trên biểu đồ, nhãn `service` được giữ nếu input metrics thực sự có nhãn ấy. Nếu metrics chỉ có `job`/`instance`, phải đổi grouping cho đúng.

### 10.4. P95 request duration từ classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout"
    }[5m])
  )
)
~~~

Giữ `le` để classic histogram còn biết ranh giới bucket. Kết quả là **giây** nếu duration được đo bằng giây. Chỉ xuất đúng khi instrumentation có histogram buckets phù hợp; nhiều ứng dụng không bật histogram cho metric HTTP mặc định.

### 10.5. P95 từ native histogram

Nếu metric tương ứng chứa native histogram samples:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds{job="checkout"}[5m])
  )
)
~~~

Không dùng `le` kiểu classic cho native histogram. Một số schema histogram không tương thích có thể khiến phần tử kết quả của một service bị loại kèm warning; API `status=success` không đảm bảo mọi service đều có p95.

### 10.6. So sánh với ngày hôm trước

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
-
on(service)
sum by (service) (
  rate(http_requests_total[5m] offset 1d)
)
~~~

Ở mỗi step T, vế phải đánh giá metric tại T−1 ngày. Cả hai phía được vector-match theo nhãn `service`, nên khi service bị đổi tên hoặc thiếu series lịch sử, kết quả có thể rỗng cho service ấy.

`query_range` vẫn lặp lại biểu thức trên tại nhiều steps; `offset` là modifier **bên trong PromQL**, không phải tham số thay thế cho `start/end`.

## 11. Chọn step dựa trên thời lượng, độ rộng hiển thị và chi phí

### 11.1. Một ước tính kích thước đầu ra

Với khoảng một ngày:

~~~text
range = 24 giờ = 86.400 giây
step = 60 giây
N ≈ 86.400 / 60 + 1 = 1.441 evaluation points
~~~

Nếu biểu thức tạo **200 series** xuất hiện ở mọi step, số điểm float trả về có thể xấp xỉ:

~~~text
200 × 1.441 = 288.200 points
~~~

Số lượng JSON, bộ nhớ xử lý, network và thời gian vẽ có thể đáng kể. Nếu đổi step thành 5 phút:

~~~text
N = 86.400 / 300 + 1 = 289 điểm/series
200 × 289 = 57.800 points
~~~

Giảm khoảng năm lần số điểm kết quả. **Đây là số điểm đầu ra**, không phải toàn bộ chi phí engine. Với `rate(...[5m])`, các cửa sổ trượt có thể đọc nhiều sample nguồn ở mỗi lần đánh giá; một biểu thức nhiều vector matching/histogram có thể đắt hơn selector đơn giản dù số điểm bằng nhau.

### 11.2. Ước lượng step theo pixel

Một dashboard rộng 1.000 pixel hiếm khi cần 100.000 điểm **trên mỗi series** cho một biểu đồ tĩnh. Một cách tham khảo:

~~~text
step_seconds ≈ (end_seconds - start_seconds) / target_points_per_series
~~~

Ví dụ 6 giờ = 21.600 giây, muốn khoảng 720 điểm/series:

~~~text
21.600 / 720 = 30 giây/điểm
~~~

Đây là một **heuristic**, không phải quy tắc Prometheus. Biến động ngắn cần cửa sổ và cách tổng hợp thích hợp; step thưa có thể bỏ qua spike của một gauge.

### 11.3. Step nhỏ không khôi phục dữ liệu không có

Nếu scrape interval 30s nhưng chọn step 1s, dashboard có thêm nhiều điểm đánh giá, không có thêm 30 lần scrape. Với gauge, các điểm có thể lặp giá trị; với `rate`, các cửa sổ chồng lấp mạnh khiến điểm lân cận rất gần nhau.

Ngược lại step lớn không tự tạo một “max trong mỗi bucket step”; nếu muốn giữ đỉnh trong mỗi cửa sổ, phải viết biểu thức như `max_over_time(metric[5m])` thay vì chỉ chọn `step=5m`.

### 11.4. Cardinality ảnh hưởng số series độc lập với step

Một metric có nhãn `uri` chứa order ID hoặc `user_id` có thể tạo rất nhiều series. Tăng step để giảm điểm **không làm giảm số series gốc cần lưu trong TSDB** và không khắc phục cardinality từ nguồn.

Giải pháp đúng:

- Chuẩn hóa URI thành route templates, ví dụ `/orders/{orderId}`.
- Tránh nhãn request/user/order ID.
- Tổng hợp theo khóa phù hợp như `service`, `route` hữu hạn.
- Dùng recording rules cho biểu thức được truy vấn lặp nhiều lần.
- Theo dõi active series, query samples và chi phí remote storage.

## 12. Các tham số tùy chọn và giới hạn kết quả

### 12.1. `limit` chỉ giới hạn số series trả về

Ví dụ:

~~~bash
curl --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T01:00:00Z' \
  --data-urlencode 'step=1m' \
  --data-urlencode 'limit=10'
~~~

`limit=10` yêu cầu trả **tối đa 10 series**. Nó **không** có nghĩa “10 điểm mỗi series” và không phải cơ chế phân trang hoàn chỉnh. Nếu có 500 target, bạn không thể coi 10 series được trả là toàn bộ trạng thái.

Không dựa vào `limit` để giảm khối lượng dữ liệu phải đọc/tính toán ở mọi trường hợp; nó chủ yếu giới hạn kết quả trả về. Dùng selector và aggregation hợp lý để giảm công việc thực tế.

### 12.2. `timeout` không vượt thời gian tối đa phía server

Ví dụ:

~~~text
timeout=20s
~~~

Nếu server đã giới hạn query timeout nhỏ hơn, tham số từ client **không thể tăng quyền vượt giới hạn server**. Nếu query bị hủy hoặc timeout, API có thể trả lỗi; không biến error thành empty matrix.

### 12.3. `lookback_delta` thay đổi instant selector

Ví dụ:

~~~text
lookback_delta=10m
~~~

có thể cho phép instant selectors xem lại xa hơn cấu hình mặc định trong request cụ thể. Nó không phải `step`, không làm tăng số raw samples và không có tác dụng khắc phục các mẫu đã đánh dấu stale.

Thay đổi lookback có thể làm đồ thị hiển thị dữ liệu cũ như hiện tại. Hãy hiểu mục tiêu trước khi đặt tùy chọn này trong client.

### 12.4. `stats=all` hỗ trợ kiểm tra chi phí

~~~bash
curl --silent --show-error --get \
  'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by(job)(rate(http_requests_total[5m]))' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T01:00:00Z' \
  --data-urlencode 'step=1m' \
  --data-urlencode 'stats=all' \
  | jq '{status, stats: .data.stats, warnings: (.warnings // [])}'
~~~

Các thống kê có thể gồm thời gian đánh giá, số samples đọc/tiếp cận logic và số series chạm tới, tùy phiên bản và tính năng. Sử dụng chúng để so sánh hai truy vấn có mục đích tương đương, **không** coi chúng là bytes TSDB đọc vật lý chính xác trong mọi backend.

Một số phiên bản có tham số cost/limits nâng cao yêu cầu feature flags; không sử dụng chúng như đặc tả bất biến giữa các bản Prometheus.

## 13. HTTP status, errors, warnings và infos

### 13.1. Kết cấu JSON thành công

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": []
  },
  "warnings": [
    "Example non-fatal query warning"
  ],
  "infos": [
    "Example info-level annotation"
  ]
}
~~~

Các chuỗi tiếng Anh trong ví dụ chỉ là **nội dung minh họa**, không phải thông báo thực tế của Prometheus. Hai trường `warnings`/`infos` có thể **vắng hẳn** khi không có annotation.

**Quan trọng:** query có thể thành công nhưng **một số output vector elements bị loại**, ví dụ khi native histogram bucket layouts không tương thích hoặc các kiểu sample bị trộn sai. Client nên đọc warnings/infos và xác minh tính đầy đủ của những service được kỳ vọng.

### 13.2. Mã HTTP lỗi thường gặp

| HTTP status | Loại lỗi phổ biến | Ví dụ/định hướng |
| --- | --- | --- |
| `400 Bad Request` | Thiếu tham số hoặc giá trị sai | Không có step, timestamp sai, step âm |
| `422 Unprocessable Entity` | Biểu thức không thể thực thi | Lỗi loại biểu thức hoặc thực thi không hợp lệ |
| `503 Service Unavailable` | Query bị timeout/abort | Query quá nặng, server quá tải hoặc client hủy |
| Khác `2xx` | Có thể xảy ra trước khi API handler xử lý | Reverse proxy, authentication, network, gateway |

Một phản hồi lỗi có thể có dạng:

~~~json
{
  "status": "error",
  "errorType": "bad_data",
  "error": "example invalid request description"
}
~~~

Đây là **schema minh họa**, không phải thông báo nguyên văn cho một tham số cụ thể. Khi request lỗi, HTTP body có thể chứa JSON chi tiết, nhưng proxy có thể trả nội dung lỗi khác.

### 13.3. Viết client phân biệt ba lớp lỗi

1. **Lỗi HTTP/network**: request không tới Prometheus hoặc API từ chối; phải báo lỗi, retry có backoff khi phù hợp.
2. **HTTP thành công nhưng có `warnings/infos`**: query có thể không đầy đủ hoặc có vấn đề sample type; cần thu thập annotations.
3. **HTTP thành công, result rỗng**: query hợp lệ nhưng không có time series kết quả; có thể là không có data thật hoặc semantics làm vector rỗng.

Không gộp ba trường hợp thành “Prometheus trả 0”.

### 13.4. Quy trình debug một lỗi query

- Kiểm tra HTTP status trước.
- Nếu JSON `status="error"`, xem `errorType` và `error`.
- Nếu `status="success"`, xem `warnings/infos`.
- Kiểm tra `data.resultType="matrix"`.
- Đếm `data.result` và số `values[]` của các series quan trọng.
- Dùng `/api/v1/query` tại một mốc cụ thể để xác minh expression.
- Nếu cần, giảm phạm vi nhãn/range/step để khoanh vấn đề.

## 14. Đối chiếu `/api/v1/query` với `/api/v1/query_range`

| Khía cạnh | Instant query | Range query |
| --- | --- | --- |
| Endpoint | `/api/v1/query` | `/api/v1/query_range` |
| Thời gian | Một `time` (có thể bỏ qua để dùng giờ server) | `start`, `end`, `step` |
| Mỗi time series | Một sample tại evaluation time | Nhiều samples tại các evaluation times |
| Result type | Có thể là vector/scalar/string theo expression | `matrix` cho expression hợp lệ |
| Mục đích | Kiểm tra trạng thái hiện tại hoặc một mốc cụ thể | Đường biểu đồ, dữ liệu lịch sử theo lưới thời gian |
| Dữ liệu đọc bên dưới | Có thể đọc range nếu PromQL dùng `[W]` | Có thể đọc range ở **mỗi bước** nếu PromQL dùng `[W]` |

Để so sánh cùng biểu thức tại một mốc:

~~~bash
# Một mốc duy nhất:
curl --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=2026-12-01T00:03:00Z'
~~~

~~~bash
# Các mốc 00:00, 00:01, 00:02, 00:03:
curl --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T00:03:00Z' \
  --data-urlencode 'step=1m'
~~~

Về semantics, giá trị tại 00:03 từ query range nên tương đương giá trị của instant query ở 00:03 nếu cấu hình/query/backend/dữ liệu không đổi trong lúc truy vấn. Output JSON khác nhau vì một bên là vector còn một bên là matrix.

**Không nên** dùng range query để yêu cầu một time range rồi bỏ qua step; nó là tham số bắt buộc.

## 15. Dashboard Grafana: khoảng thời gian, step và “resolution”

Grafana thường gọi datasource Prometheus với query range khi panel cần vẽ đường theo thời gian. Các yếu tố ảnh hưởng tới số điểm và cách tính:

- **Dashboard time range:** tương ứng phạm vi `start/end`.
- **Panel width/max data points:** ảnh hưởng độ phân giải và step được chọn.
- **Min interval / datasource scrape settings:** có thể ảnh hưởng interval tối thiểu.
- **`$__interval`:** biểu diễn độ phân giải query trong dashboard.
- **`$__rate_interval`:** interval dùng cho các hàm rate/increase với cân nhắc scrape interval để tránh quá ít samples.
- **Query semantics:** `rate(...[5m])`, histogram, aggregation và modifiers quyết định giá trị mỗi điểm.

### 15.1. Hai panel cùng metric nhưng khác step

Nếu cả hai dùng:

~~~promql
rate(http_requests_total[5m])
~~~

nhưng:

~~~text
Panel A: 1 giờ, step=15s
Panel B: 7 ngày, step=10m
~~~

Panel A có nhiều điểm hơn và mô tả biến động chi tiết hơn. Panel B thưa hơn, có thể bỏ lỡ một đỉnh ngắn trong kết quả; **không** tự động tính max/avg trong mỗi khoảng 10 phút. Cả hai vẫn tính rate trên cửa sổ 5 phút nếu expression giữ nguyên `[5m]`.

### 15.2. Nên hiển thị thêm trạng thái “No data”

Grafana có thể hiển thị giá trị 0, No data hoặc khoảng trống trên graph. Với `up`, `0` nghĩa target biết nhưng scrape thất bại, trong khi **No data** có thể nghĩa target biến mất, metrics không còn, retention không đủ hoặc query không match.

Nếu mục tiêu trực ca, hãy biểu diễn missing telemetry rõ ràng bằng alerts `absent(...)` hoặc inventory/target coverage thay vì ép mọi missing point thành zero.

### 15.3. So sánh kết quả sau thay đổi max data points

Khi đổi độ rộng panel hay max data points, client có thể thay `step`. Với query sử dụng dynamic `$__interval` hoặc `$__rate_interval` bên trong biểu thức, thay đổi này có thể **đồng thời đổi cửa sổ PromQL**, dẫn tới các giá trị rate khác nhau chứ không chỉ ít điểm hơn.

Khi debug, ghi lại cả **PromQL sau khi macro được thay**, start/end/step và scrape settings thực, không chỉ tên panel.

## 16. Truy vấn khoảng dài: phân đoạn và ghép kết quả có kiểm soát

### 16.1. Vì sao chia nhỏ thời gian?

Một query bảy ngày với step=10s có hơn 60.000 evaluation steps mỗi series. Nếu có hàng nghìn series, API response và query engine có thể quá tải.

Có thể:

- Tăng step theo độ phân giải thật sự cần.
- Giới hạn series qua nhãn và tổng hợp.
- Dùng recording rules đã được kiểm chứng.
- Chia khoảng thời gian thành nhiều phần, với cùng PromQL và step.

### 16.2. Endpoint biên là inclusive nên dễ bị trùng

Giả sử dùng hai request:

~~~text
Part A: 00:00 đến 01:00, step=1m
Part B: 01:00 đến 02:00, step=1m
~~~

Vì `end` **inclusive**, mốc 01:00 được trả ở **cả hai phần**. Client phải loại trùng theo **label set + evaluation timestamp**, không cộng hai điểm ở biên.

Một cách khác là chọn bắt đầu Part B từ 01:01 với step 1m nếu chỉ muốn cùng lưới phút. Nhưng khi step có số lẻ hoặc chia đoạn theo mốc bất kỳ, cách tốt nhất là **giữ lưới bước toàn cục và deduplicate**.

### 16.3. Đừng đổi step giữa các phần rồi nối đồ thị tùy tiện

Nếu Part A step=1m và Part B step=90s, các evaluation times không còn cùng lưới. Khi nối có thể xuất hiện khoảng trống, lệch pha hoặc số điểm không đều; điều đó có thể làm sai phép tính downstream nếu code giả định tần suất cố định.

Đối với `rate()`, engine có thể cần đọc samples trước `start` của từng chunk để tính cửa sổ ở biên. Việc chia query range thành chunks **không nên** thay đổi PromQL semantics tại những evaluation times trùng nhau, giả sử dữ liệu/engine không thay đổi giữa các request.

### 16.4. Nên có giới hạn số điểm ở client

Một client có thể đặt:

~~~text
max_series = 200
max_points_per_series = 2000
estimated_points = max_series × max_points_per_series
~~~

Đây là **giới hạn thiết kế client**, không phải các tham số API mặc định. Khi vượt ngân sách dữ liệu, yêu cầu người dùng thu hẹp phạm vi, tăng step hoặc dùng query đã aggregate. Không coi `limit=200` thay thế hoàn toàn cho ngân sách CPU/bytes.

## 17. Bảo mật và độ tin cậy khi cung cấp query_range cho ứng dụng

### 17.1. Không phơi Prometheus trực tiếp ra Internet

Prometheus API có thể cho phép truy vấn các metric và labels chứa tên nội bộ (cluster, service, instance, region). Tùy cấu hình, cùng server còn có endpoints quản trị hoặc metadata khác.

Nếu xây hệ thống cho người dùng cuối:

- Đi qua reverse proxy/gateway có authentication, authorization và TLS.
- Giới hạn quyền theo tenant/service nếu backend hỗ trợ; Prometheus bản đơn thường không tự thực thi phân quyền truy vấn chi tiết theo từng series như một hệ thống đa tenant.
- Đặt quotas cho thời lượng, step, số series và mức độ phức tạp query.
- Không log token hoặc toàn bộ response chứa dữ liệu nhạy cảm.
- Giới hạn CORS/hosts và các endpoint quản trị theo mô hình triển khai.

### 17.2. Validate đầu vào từ người dùng

Nếu một endpoint backend nhận `start/end/step/query` từ UI, hãy kiểm tra:

~~~text
start và end là timestamps hợp lệ
start <= end
step > 0 và không nhỏ hơn mức tối thiểu được phép
(end-start)/step <= ngân sách evaluation points
query thuộc phạm vi/allowlist hợp lệ với quyền của người dùng
timeout và series budget trong giới hạn
~~~

Không nối raw user input trực tiếp thành URL mà không encode. Với ngày giờ do người dùng chọn, normalize timezone thành UTC trước khi tính toán nếu client hỗ trợ.

### 17.3. Retry thông minh

Khi HTTP 503 timeout/abort:

1. Ghi nhận lỗi và query context (không bao gồm secrets).
2. Giảm phạm vi/độ phân giải hoặc tối ưu query.
3. Retry với backoff và giới hạn lần thử khi nguyên nhân là sự cố tạm thời.
4. Tránh lặp ngay nhiều query nặng song song khiến Prometheus càng quá tải.

Với HTTP 400 do step sai, retry y hệt request không giúp gì; cần sửa tham số.

## 18. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân điển hình | Cách khắc phục |
| --- | --- | --- |
| API trả 400 | Thiếu `start/end/step`, timestamp hoặc step không hợp lệ | Kiểm tra tham số bắt buộc và `step>0` |
| HTTP 422 | Biểu thức không thể thực thi hoặc kiểu kết quả không hợp lệ | Kiểm tra PromQL, thử instant query |
| HTTP 503 | Query timeout/cancel | Giảm phạm vi, tăng step, tối ưu selector/aggregation |
| Query trả empty matrix | Không có sample/selector sai/ngoài retention | Kiểm tra metric, labels, Targets và retention |
| Có điểm ở start nhưng không có đúng end | `end` không trùng lưới bước từ start | Tính `floor((end-start)/step)` |
| Cùng mốc 01:00 xuất hiện hai lần khi ghép chunks | `end` inclusive và chunk sau bắt đầu tại biên | Deduplicate theo labels + timestamp |
| Timestamp lệch bảy giờ | Gửi giờ Việt Nam không có offset hoặc đổi giờ sai | Dùng RFC3339 `+07:00` hoặc UTC `Z` |
| Timestamp quá xa trong tương lai | Dùng Unix milliseconds thay vì seconds | Chia 1000 trước khi gửi |
| Query có dấu `+` bị thay thành space | Nối URL thủ công, chưa encode | Dùng `--data-urlencode` |
| Đổi step làm điểm tăng nhưng đường không chi tiết hơn | Scrape thưa; instant selector dùng lại mẫu | Hiểu scrape vs step, chọn phù hợp |
| Đổi step từ 1m sang 10m thì mất spike | Lưới query quá thưa | Dùng step nhỏ hơn hoặc `max_over_time` |
| `rate()` luôn No data | Cửa sổ quá ngắn, thiếu ≥2 samples hoặc metric không phải counter | Tăng range, kiểm tra scrape, đúng metric |
| Range query bị từ chối với `up[5m]` | Root expression là range vector | Dùng hàm `avg_over_time(up[5m])` |
| Output ghi `"0"` nhưng app parse thành text | JSON sample value là chuỗi | Parse numeric, xử lý NaN/Inf |
| Series có đoạn trống trong `values` | Staleness/lookback/missing samples | Không tự fill zero |
| Alert high-latency không có p95 sau rollout | Histogram thiếu/schema incompatibility | Kiểm tra raw histogram, warnings/infos |
| `limit=10` vẫn query đắt | Limit series kết quả không bảo đảm giảm nguồn tính toán | Giảm selector cardinality, range và step |
| Một panel có quá nhiều series | Nhãn `uri/user_id` hoặc per-instance quá chi tiết | Group by service/template, chuẩn hóa nhãn |
| GET URL bị 414 hoặc proxy chặn | Query string quá dài | Gửi POST form-encoded |
| Grafana ra số khác curl | Macros/range/step/timezone khác | Xem PromQL thực, start/end/step và datasource |
| API success nhưng service bị thiếu | Warn-level partial result hoặc matcher/filter | Đọc `warnings/infos`, đếm series kỳ vọng |
| API trả 0 points một số step | Selector không có sample hoặc expression rỗng ở bước đó | Kiểm tra instant query tại đúng timestamp |
| Query quá khứ không thấy dữ liệu từng có | TSDB retention đã hết | Kiểm tra retention, long-term storage nếu có |
| API bị 401/403 do proxy | Thiếu authentication/authorization | Kiểm tra credential và gateway policy |
| Kết quả native histogram thiếu khi client chỉ parse values | Bỏ qua `histograms[]` trong JSON | Hỗ trợ histogram hoặc query hàm trả float |
| Rất nhiều điểm giống nhau khi step 1s | Instant gauge scrape 15/30s và lookback | Đừng xem đây là 1-second measurement |
| Query với `offset 1d` rỗng | Không còn retention hoặc labels đổi | Xem lịch sử, relabeling và tên series |

## 19. Runbook điều tra một đồ thị “No data”

### Bước 1 — Ghi lại request thực tế

Ghi bốn tham số:

~~~text
query=<PromQL đầy đủ, đã thay macro nếu có>
start=<RFC3339 hoặc Unix seconds>
end=<RFC3339 hoặc Unix seconds>
step=<seconds hoặc duration>
~~~

Đối chiếu timezone, độ dài khoảng và số mốc ước lượng.

### Bước 2 — Kiểm tra HTTP status và annotations

Dùng curl và đọc response:

~~~bash
curl --silent --show-error --get \
  'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'start=2026-12-01T09:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:00:00Z' \
  --data-urlencode 'step=1m' \
  | jq '{status, errorType, error, warnings: (.warnings // []), infos: (.infos // []), data: .data}'
~~~

Đừng kết luận từ status success nếu result có thể bị mất một nhóm và server đưa warning.

### Bước 3 — Kiểm tra instant query ở một điểm trống

~~~bash
curl --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=2026-12-01T09:30:00Z'
~~~

Nếu instant query cũng rỗng, nghi ngờ source/no-data/labels hoặc retention. Nếu instant có sample nhưng range query không, so sánh steps, biểu thức thực và tham số.

### Bước 4 — Kiểm tra target/discovery

~~~promql
up{job="checkout"}
~~~

Nếu `up=0`, scrape đang thất bại; nếu không có series, có thể target không còn trong discovery hoặc matcher sai.

Dùng UI Targets/Service Discovery để xác minh labels sau relabeling, không phỏng đoán từ tên service trong tài liệu.

### Bước 5 — Kiểm tra hàm range và điều kiện rate

Nếu `up` có sample nhưng `rate(http_requests_total[5m])` rỗng, hãy kiểm tra:

- Metric counter có được xuất chưa?
- Có ít nhất hai samples trong cửa sổ không?
- Scrape interval có phù hợp với range không?
- Nhãn `job,namespace,service` có đúng trên counter không?
- Counter reset, Pod restart hoặc relabeling có làm thay series không?

### Bước 6 — Kiểm tra aggregation/vector matching

Nếu hai vế của tỷ lệ lỗi đều có dữ liệu nhưng phép chia rỗng, kiểm tra bộ nhãn, khóa `on(...)` và sự xuất hiện của mẫu số. Nếu dùng histogram, kiểm tra `le`/schema và warnings.

### Bước 7 — Điều chỉnh độ phân giải sau khi đã xác minh dữ liệu

Nếu query quá nặng: thu hẹp thời gian, tăng step, chọn aggregation tốt hơn và ghi recording rule có chủ đích. **Đừng** tăng lookback, timeout hoặc limit một cách mù quáng để che lỗi dữ liệu.

## 20. Bài tập thực hành có đáp án

### Bài 1 — Tính số bước

Cho:

~~~text
start=00:00
end=00:10
step=2m
~~~

Có bao nhiêu mốc đánh giá?

**Đáp án:** 6 mốc: 00:00, 00:02, 00:04, 00:06, 00:08, 00:10. Hai biên inclusive khi trùng lưới.

### Bài 2 — End không chia hết cho step

Cho:

~~~text
start=00:00:00
end=00:05:20
step=60s
~~~

Mốc cuối là khi nào?

**Đáp án:** 00:05:00. Không có mốc 00:05:20 vì nó không thuộc lưới 60 giây bắt đầu từ start.

### Bài 3 — Unix seconds

`1704067200` là giây hay mili-giây? Tương ứng thời gian nào?

**Đáp án:** Unix **seconds**, tương ứng 2024-01-01 00:00:00 UTC. Mốc `1704067200000` thường là milliseconds và không được đưa nguyên vào tham số API.

### Bài 4 — Giờ Việt Nam

`2026-12-01T09:00:00+07:00` tương đương giờ UTC nào?

**Đáp án:** `2026-12-01T02:00:00Z`.

### Bài 5 — Step khác cửa sổ rate

Query `rate(http_requests_total[5m])` với `step=1m` tính gì ở bước 09:10?

**Đáp án:** Tốc độ request/giây ước lượng từ samples trong cửa sổ năm phút tới 09:10, không phải chỉ những request phát sinh chính xác lúc 09:10 hoặc toàn giờ query.

### Bài 6 — Range vector root

Vì sao gửi `query=up[5m]` tới `/api/v1/query_range` không phù hợp?

**Đáp án:** `up[5m]` là **range vector**, không phải kiểu root expression hợp lệ cho query_range. Dùng `avg_over_time(up[5m])` hoặc hàm phù hợp tạo instant vector.

### Bài 7 — Tính tải response

Một ngày với step=1m có bao nhiêu evaluation points một series? Nếu 200 series luôn có dữ liệu, khoảng bao nhiêu float points?

**Đáp án:** 1.441 points/series, tổng khoảng **288.200 points**.

### Bài 8 — No data khác 0

`up{job="checkout",instance="a"}` không có sample trong range query ở bước 10:00. Có thể điền `0` và kết luận scrape fail?

**Đáp án:** Không. `up=0` là sample Prometheus biết target nhưng scrape lỗi; không có sample có thể do target bị drop/stale, retention hoặc selector sai. Cần kiểm tra Targets, labels và absence.

### Bài 9 — Chuyển GET thành POST

Tại sao POST có lợi cho một PromQL query dài và cần body kiểu gì?

**Đáp án:** Tránh giới hạn URL của proxy/server; gửi dữ liệu `application/x-www-form-urlencoded` với `query,start,end,step`.

### Bài 10 — Matrix và kiểu value

Trong JSON:

~~~json
{"values":[[1704067200,"0.5"]]}
~~~

`"0.5"` là chuỗi hay số JSON? Client nên làm gì?

**Đáp án:** Đây là **chuỗi JSON**, phải parse thành số khi cần tính toán, có xử lý `NaN/+Inf/-Inf` khi xuất hiện.

### Bài 11 — So sánh cùng mốc với instant query

Range query step=1m có điểm 09:30, còn instant query dùng `time=09:30` với cùng expression. Hai kết quả về mặt semantics có tương đương không?

**Đáp án:** Có, nếu dữ liệu, cấu hình, query và backend không đổi. Range query chỉ đánh giá expression tại nhiều mốc rồi gom thành matrix.

### Bài 12 — Series bị trùng khi chia chunks

Part A kết thúc 01:00, Part B bắt đầu 01:00, cùng step. Tại sao điểm 01:00 xuất hiện hai lần?

**Đáp án:** Vì start và end inclusive. Client phải deduplicate theo label set và timestamp hoặc thiết kế chunks không lặp mốc.

### Bài 13 — Query thành công kèm warning

API trả `status="success"` nhưng có `warnings` và thiếu series checkout. Có thể nói checkout không có latency xấu không?

**Đáp án:** Không. Query có thể trả **một phần** kết quả, với một nhóm bị loại do histogram/sample-type incompatibility. Cần xem warnings, raw metrics và coverage.

### Bài 14 — Step tăng có giải quyết high cardinality không?

Dịch vụ có `uri` chứa order ID động, tạo hàng triệu time series. Đổi step từ 1s thành 1m có sửa được vấn đề ingest không?

**Đáp án:** Không. Nó chỉ làm số evaluation/output points giảm; series gốc vẫn được scrape/lưu. Cần chuẩn hóa labels tại nguồn và thiết kế lại metrics.

### Bài 15 — Unit throughput

`rate(counter[5m])` trả request/s hay request per step?

**Đáp án:** Request/**giây**, không phụ thuộc step. Step là độ phân giải các mốc đánh giá.

## 21. Checklist trước khi dùng query_range trong production

- [ ] Dùng đúng endpoint `/api/v1/query_range` cho truy vấn theo lưới thời gian.
- [ ] Truyền đủ `query`, `start`, `end`, `step`.
- [ ] `start<=end`, `step>0` và trong ngân sách số mốc cho phép.
- [ ] Biết cả `start` và `end` đều inclusive nếu là mốc của lưới.
- [ ] Tính được `floor((end-start)/step)+1` và điểm cuối thực tế.
- [ ] Dùng RFC3339 có timezone hoặc Unix **seconds**, không nhầm milliseconds.
- [ ] URL-encode PromQL và dấu `+` trong timezone bằng thư viện/curl.
- [ ] Dùng POST form-encoded khi query quá dài, không gửi JSON tùy tiện.
- [ ] Hiểu query_range là **nhiều lần đánh giá instant**, không dump mọi raw samples.
- [ ] Chỉ dùng root expression kiểu instant vector/scalar hợp lệ, không dùng range vector thuần.
- [ ] Không nhầm `step` với `scrape_interval` hoặc cửa sổ `[W]`.
- [ ] Chọn rate window đủ samples và cân nhắc jitter/missed scrapes.
- [ ] Hiểu `rate()` trả đơn vị/giây bất kể step.
- [ ] Kiểm tra lookback/staleness khi có khoảng trống trong `values[]`.
- [ ] Phân biệt `No data`, giá trị 0 và lỗi HTTP.
- [ ] Parse `values[][1]` là số từ chuỗi, xử lý NaN/Inf.
- [ ] Nếu dùng native histograms, hỗ trợ `histograms[]` hoặc chuyển qua query trả float phù hợp.
- [ ] Đọc `warnings`/`infos` và không xem status success là dữ liệu luôn đầy đủ.
- [ ] Dùng `stats` và query profiling phù hợp khi tối ưu tải.
- [ ] Hiểu `limit` giới hạn **series kết quả**, không phải points/series.
- [ ] Giới hạn range, step, cardinality và số điểm tại client/gateway.
- [ ] Chia chunks với lưới thời gian ổn định và deduplicate điểm biên.
- [ ] Giữ metric/label schema ổn định khi so sánh `offset` hoặc stitching.
- [ ] Không cố chữa missing data bằng cách ép thành 0 hoặc tăng lookback mù quáng.
- [ ] Dùng recording rules cho query lặp lại tốn kém khi phù hợp.
- [ ] Bảo vệ API qua authentication, TLS, proxy và quyền truy cập.
- [ ] Retry có giới hạn/backoff, không gây thêm áp lực khi Prometheus quá tải.
- [ ] Kiểm tra biểu thức trên Prometheus UI Table/Graph và đối chiếu request thực của Grafana.
- [ ] Khi thay đổi metric names sau deploy, kiểm tra raw metrics và trạng thái scrape.

**Ghi nhớ:** `/api/v1/query_range` không đơn giản là “đọc tất cả dữ liệu từ start tới end”. Nó **đánh giá PromQL trên một lưới thời gian** do `start`, `end` và `step` xác định. `step` quyết định số lần đánh giá và độ phân giải kết quả; `[5m]` trong PromQL quyết định cửa sổ dữ liệu của mỗi lần tính; `scrape_interval` quyết định lúc Prometheus thu thập mẫu gốc. Khi kết hợp cả ba khái niệm với timezones, staleness, JSON matrix và giới hạn query, bạn mới có thể xây dashboard và client vận hành đáng tin cậy.

## Tài liệu tham khảo

- [Prometheus — HTTP API: Range queries, tham số start/end/step và JSON matrix](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Querying basics: range query, instant query, lookback, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Query functions: rate, increase, avg_over_time và histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Query operators và vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Native Histograms specification](https://prometheus.io/docs/specs/native_histograms/)
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/)
- [Grafana — Prometheus query editor và rate interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
