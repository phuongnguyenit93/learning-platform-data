# Phân biệt instant query và range query của HTTP API hoặc giao diện

## 1. Vì sao cần phân biệt thời điểm đánh giá và khoảng thời gian hiển thị?

Prometheus là hệ thống thu thập metrics theo chuỗi thời gian: ứng dụng/exporter công bố dữ liệu, Prometheus định kỳ **scrape**, lưu samples vào TSDB rồi đánh giá biểu thức PromQL. Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, dữ liệu đó được dùng để kiểm tra target `up`, phân tích throughput/latency, xây recording/alerting rules và hiển thị trong Grafana.

Khi truy vấn Prometheus, có hai chế độ chính:

- **Instant query:** đánh giá một biểu thức PromQL **tại một thời điểm xác định**.
- **Range query:** đánh giá **cùng một biểu thức nhiều lần**, tại các mốc cách đều nhau từ `start` đến `end` theo `step`.

Không nên hiểu instant query là “chỉ đọc metric mới nhất của hôm nay”, hoặc range query là “đọc tất cả samples thô”. Instant query có thể đánh giá **một thời điểm trong quá khứ** và sử dụng dữ liệu trong nhiều phút trước thời điểm đó khi biểu thức chứa `rate(metric[5m])`. Ngược lại, range query với biểu thức `up` có thể tạo đường thời gian dù PromQL **không chứa** `[5m]`.

### Kết quả học tập

Sau bài này, người học có thể:

1. Chọn `/api/v1/query` hay `/api/v1/query_range` theo mục tiêu.
2. Thiết lập chính xác `time` hoặc bộ `start`/`end`/`step`.
3. Giải thích tại sao **range query khác range vector selector**.
4. Đọc kết quả JSON `vector`, `matrix`, `value`, `values` và labels.
5. Phân biệt **query timestamp**, **timestamp sample scrape**, **lookback**, **staleness**, **cửa sổ `rate()`**.
6. Chẩn đoán tại sao cùng một biểu thức cho kết quả khác ở Table, Graph, Grafana hoặc API.
7. Chọn bước hiển thị hợp lý để tránh chậm truy vấn, bỏ lỡ biến động và tải TSDB không cần thiết.

## 2. So sánh instant query và range query

| Tiêu chí | Instant query | Range query |
| --- | --- | --- |
| HTTP endpoint | `GET/POST /api/v1/query` | `GET/POST /api/v1/query_range` |
| Thời gian cần cung cấp | `time` (không bắt buộc) | `start`, `end`, `step` |
| Số lần đánh giá PromQL | Một lần tại `time` | Một lần cho mỗi mốc `start + n × step ≤ end` |
| Khi không ghi `time` | Dùng thời gian hiện tại của Prometheus server | Không có cơ chế suy ra cả ba tham số bắt buộc giống instant |
| Kiểu biểu thức gốc cho phép | Scalar, string, instant vector, range vector | Scalar hoặc instant vector |
| Dạng kết quả thường gặp | `scalar`, `string`, `vector` hoặc `matrix` | `matrix` (kể cả khi biểu thức gốc là instant vector) |
| Hiển thị phổ biến | Một bảng trạng thái tại một thời điểm | Đồ thị thay đổi theo thời gian |
| Câu hỏi vận hành | “Tại 10:00, target nào down?” | “Từ 09:00–10:00, target nào từng down?” |

**Mẹo nhớ:** instant/range ở đây là **cách chạy truy vấn**, còn scalar/string/instant vector/range vector là **kiểu giá trị của biểu thức PromQL**. Hai nhóm thuật ngữ cùng có từ “instant” và “range”, nhưng chúng không tương đương.

```mermaid
flowchart TD
    E["Một biểu thức PromQL<br/>up{job=&quot;api&quot;}"] --> I["Instant query<br/>time=10:00"]
    E --> R["Range query<br/>start=09:00; end=10:00; step=1m"]
    I --> IE["Đánh giá một lần<br/>ở 10:00"]
    R --> RE["Đánh giá lặp tại 09:00,<br/>09:01, ... 10:00"]
    IE --> IV["Kết quả vector<br/>một value mỗi series"]
    RE --> RM["Kết quả matrix<br/>nhiều values mỗi series"]
```

## 3. Instant query với HTTP `/api/v1/query`

Endpoint:

```text
GET  /api/v1/query
POST /api/v1/query
```

Các tham số chính:

| Tham số | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| `query` | Có | Biểu thức PromQL cần đánh giá |
| `time` | Không | Thời điểm đánh giá; RFC3339 hoặc Unix timestamp (giây) |
| `timeout` | Không | Giới hạn thời gian xử lý; không thể vượt giới hạn hiệu lực của server |
| `limit` | Không | Giới hạn số series trả về cho vector/matrix, **không** giới hạn toàn bộ CPU hoặc số samples đã đọc |
| `lookback_delta` | Không | Ghi đè thời gian lookback cho request này |
| `stats` | Không | Yêu cầu thống kê về truy vấn khi server hỗ trợ |

Nếu bỏ `time`, Prometheus dùng thời gian hiện tại của server. Nếu cung cấp `time` trong quá khứ, truy vấn được đánh giá tại **mốc lịch sử** đó, không phải mốc lúc thực hiện HTTP request.

### Truy vấn trạng thái hiện tại

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="api"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

`curl -G --data-urlencode` giúp URL-encode biểu thức chứa dấu ngoặc nhọn, dấu nháy, dấu cộng và regex. Địa chỉ `127.0.0.1:9090` ở đây giả định Prometheus chạy tại host đang gõ lệnh hoặc được publish trên loopback; từ container khác phải dùng đúng DNS/port nội bộ.

### Truy vấn tại thời điểm lịch sử cố định

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="api"}' \
  --data-urlencode 'time=2024-01-01T00:01:00Z' \
  'http://127.0.0.1:9090/api/v1/query'
```

`Z` là UTC. Nếu Prometheus không còn lưu dữ liệu tại thời điểm đó, kết quả có thể là một vector rỗng; câu lệnh vẫn hợp lệ. Có thể thay `time` bằng Unix timestamp số giây:

```text
2024-01-01T00:01:00Z = 1704067260
```

Để kiểm tra thời điểm đánh giá thực sự, sử dụng:

```promql
time()
```

Hàm `time()` trả một **scalar** là timestamp đánh giá, không nhất thiết bằng giờ hiện tại của người vận hành.

## 4. Range query với HTTP `/api/v1/query_range`

Endpoint:

```text
GET  /api/v1/query_range
POST /api/v1/query_range
```

Ba tham số thời gian:

| Tham số | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `start` | Mốc bắt đầu, **bao gồm** | `2024-01-01T00:00:00Z` |
| `end` | Mốc kết thúc, **bao gồm nếu trùng bước đánh giá** | `2024-01-01T00:01:00Z` |
| `step` | Khoảng cách giữa **các lần đánh giá PromQL** | `30s`, hoặc `30` (giây) |

Ví dụ đánh giá trạng thái `up` của job `api` mỗi 30 giây trong một phút:

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="api"}' \
  --data-urlencode 'start=2024-01-01T00:00:00Z' \
  --data-urlencode 'end=2024-01-01T00:01:00Z' \
  --data-urlencode 'step=30s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

Các mốc đánh giá là:

```text
start = 00:00:00 UTC
step  = 00:00:30
end   = 00:01:00 UTC

Evaluation timestamps:
  00:00:00
  00:00:30
  00:01:00
```

**Cùng biểu thức `up{job="api"}` được chạy ba lần**, tại ba timestamp tương ứng. Query range **không yêu cầu `up` là range vector** và không yêu cầu scrape diễn ra chính xác tại ba mốc đó.

### Công thức số bước

Khi `start ≤ end` và `step` dương, số mốc đánh giá dự kiến là:

\[
N = \left\lfloor \frac{end-start}{step} \right\rfloor + 1
\]

Với một giờ và `step=15m`:

```text
N = floor(3600 / 900) + 1 = 5
Các mốc: 00:00, 00:15, 00:30, 00:45, 01:00
```

Nếu khoảng thời gian **không chia hết** cho `step`, mốc cuối thực tế là `start + n × step` **không vượt** `end`; không tự động có điểm chính xác tại `end`.

Ví dụ từ 00:00 đến 01:00, `step=17m` cho mốc 00:00, 00:17, 00:34, 00:51; không có 01:00. Đây là khác biệt quan trọng khi so sánh “giá trị cuối đồ thị” với instant query tại `end`.

## 5. Cùng một dataset: instant và range cho kết quả như thế nào?

Giả sử Prometheus đã scrape đều 15 giây, và job `api` có một target. Những sample bên dưới là **dữ liệu giả định** để minh họa, không phải số liệu lấy từ môi trường đang chạy.

| Timestamp (UTC) | `up{instance="api-1"}` | `http_requests_total{instance="api-1"}` |
| --- | ---: | ---: |
| 00:00:00 | 1 | 100 |
| 00:00:15 | 1 | 107 |
| 00:00:30 | 1 | 112 |
| 00:00:45 | 0 | Không có sample nghiệp vụ mới |
| 00:01:00 | 0 | Không có sample nghiệp vụ mới |

`up=0` là sample do Prometheus tạo khi **target vẫn được theo dõi nhưng scrape thất bại**. Khi scrape thất bại, `http_requests_total` có thể không nhận sample mới và trở thành stale đối với instant selector. Điều này khác với Counter của ứng dụng tự giảm xuống 0.

### Instant query tại 00:00:30

```text
/api/v1/query?query=up{job="api"}&time=2024-01-01T00:00:30Z

up{job="api",instance="api-1"} => 1
```

### Instant query tại 00:01:00

```text
/api/v1/query?query=up{job="api"}&time=2024-01-01T00:01:00Z

up{job="api",instance="api-1"} => 0
```

### Range query từ 00:00:00 đến 00:01:00, step=30s

```text
up{job="api",instance="api-1"}:
  00:00:00 => 1
  00:00:30 => 1
  00:01:00 => 0
```

Ba kết quả là ba lần đánh giá PromQL. **Không bắt buộc** tất cả raw samples có mặt trong range response: sample lúc 00:00:15 hoặc 00:00:45 không trở thành điểm riêng khi `step=30s`.

Thay `step=15s`, các mốc đánh giá bao gồm cả 00:00:15 và 00:00:45, nên biểu đồ có thể thể hiện thời điểm chuyển từ `up=1` sang `up=0` chi tiết hơn. Thay đổi `step` **không khiến Prometheus scrape lại** hay tạo samples gốc mới.

## 6. Đọc JSON: `vector`, `matrix`, `value` và `values`

HTTP API trả JSON với envelope chính:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

Các ví dụ tiếp theo là **JSON minh họa** dựa trên dataset giả định, dùng timestamp Unix số giây.

### Instant query trả instant vector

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
          "instance": "api-1"
        },
        "value": [1704067230, "1"]
      }
    ]
  }
}
```

- `metric` là tập nhãn của series; có thể bao gồm `__name__` tùy biểu thức.
- `value` là **một cặp** `[timestamp, "sample_value"]`.
- Timestamp đầu là **mốc đánh giá** tương ứng với kết quả, không nhất thiết timestamp của sample scrape gốc được chọn.
- Giá trị float được biểu diễn thành **string trong JSON** để có thể chuyển các giá trị đặc biệt như `NaN`, `+Inf` và `-Inf`.

Nếu biểu thức là `sum by(job)(up{job="api"})`, kết quả vẫn là `vector`, dù chỉ có một phần tử. Một instant vector một phần tử **không biến thành scalar** chỉ vì có một số duy nhất.

### Range query trả matrix

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "api",
          "instance": "api-1"
        },
        "values": [
          [1704067200, "1"],
          [1704067230, "1"],
          [1704067260, "0"]
        ]
      }
    ]
  }
}
```

Trong `matrix`, một phần tử đại diện cho một **bộ nhãn series**, với nhiều cặp timestamp/value tại các bước đánh giá. Một series có thể không có điểm ở mọi bước vì dữ liệu bị thiếu, stale, bị filter bởi PromQL hoặc không thỏa điều kiện.

### Scalar và string trong instant query

```promql
1 + 2
time()
```

Một scalar instant result sử dụng `resultType: "scalar"` và `result: [timestamp, "giá trị"]`; string có dạng tương tự với `resultType: "string"` khi có biểu thức string hợp lệ.

**Native histogram:** JSON của instant vector có thể chứa khóa `histogram` thay `value`; matrix có thể chứa `histograms` bên cạnh `values`. Những khóa này thể hiện **kiểu sample**, không có nghĩa query đang lỗi.

### Phản hồi thành công nhưng có cảnh báo

Một số truy vấn, nhất là liên quan native histograms không tương thích hoặc kiểu sample trộn lẫn, có thể trả `status="success"` **đồng thời có `warnings` hoặc `infos`**. Client vận hành nên đọc cả các trường đó, không chỉ hiển thị `data.result`.

## 7. Bẫy lớn nhất: `query_range` không đồng nghĩa PromQL range vector

Trong PromQL:

- **Instant vector**: mỗi series có một sample tại một thời điểm đánh giá.
- **Range vector**: mỗi series có một tập raw samples trong cửa sổ `[5m]`.

Trong HTTP API:

- **Instant query**: chạy **một lần** tại `time`.
- **Range query**: chạy **nhiều lần** tại các `step` trong khoảng `start…end`.

| Câu lệnh PromQL và API | Kiểu biểu thức gốc | Dạng JSON thường gặp | Có hợp lệ không? |
| --- | --- | --- | --- |
| `up` qua `/api/v1/query` | Instant vector | `vector` | Có |
| `up` qua `/api/v1/query_range` | Instant vector | `matrix` | Có |
| `up[5m]` qua `/api/v1/query` | Range vector | `matrix` | Có |
| `up[5m]` qua `/api/v1/query_range` | Range vector | — | **Không**: range query không chấp nhận root range vector |
| `rate(http_requests_total[5m])` qua `/api/v1/query` | Instant vector | `vector` | Có |
| `rate(http_requests_total[5m])` qua `/api/v1/query_range` | Instant vector | `matrix` | Có |
| `5 * 2` qua `/api/v1/query` | Scalar | `scalar` | Có |
| `5 * 2` qua `/api/v1/query_range` | Scalar | `matrix` | Có |

Vì sao `up[5m]` trong instant query trả `matrix`? Đó là biểu diễn các **raw samples nằm trong cửa sổ**, với timestamps scrape thật.

Vì sao `up` trong range query cũng trả `matrix`? Đó là biểu diễn các **giá trị truy vấn được tính tại nhiều mốc đánh giá**, với timestamps do `start/step` tạo. **Cùng tên kiểu JSON `matrix` nhưng ý nghĩa của trục thời gian khác nhau.**

### Minh họa hai kiểu matrix không nên đánh đồng

```text
Instant query:
  query = up[1m]
  time  = 00:01:00
  => lấy raw samples trong (00:00:00, 00:01:00]
     ví dụ 00:00:15, 00:00:30, 00:00:45, 00:01:00

Range query:
  query = up
  start = 00:00:00
  end   = 00:01:00
  step  = 30s
  => đánh giá 00:00:00, 00:00:30, 00:01:00
```

Trong ví dụ trên, range selector `[1m]` có ranh giới trái **mở** và phải **đóng**: raw sample chính xác tại 00:00:00 bị loại khỏi khoảng kết thúc 00:01:00. Đừng hiểu range selector là “mọi raw samples từ start đến end của HTTP request”.

## 8. `step` khác `scrape_interval`, `evaluation_interval` và `[5m]`

Đây là bốn đại lượng độc lập, mặc dù đều dùng đơn vị thời gian.

| Tham số | Định nghĩa | Ảnh hưởng |
| --- | --- | --- |
| `scrape_interval` | Chu kỳ Prometheus HTTP GET `/metrics` | Tần suất **thu thập sample gốc** |
| `evaluation_interval` | Chu kỳ đánh giá recording/alerting rules | Tần suất **đánh giá rule** |
| `step` của `query_range` | Khoảng cách giữa hai lần tính PromQL khi truy vấn đồ thị | **Độ phân giải của kết quả** |
| `[5m]` trong `rate(counter[5m])` | Cửa sổ raw samples cho mỗi lần tính `rate` | Tập dữ liệu **đầu vào của phép tính** |
| `lookback_delta` | Khoảng tìm sample mới nhất cho instant selector | Quyết định một sample cũ còn được chọn hay không |

Ví dụ cấu hình:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
```

Truy vấn:

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

với HTTP `query_range start=00:00, end=01:00, step=1m` nghĩa là:

1. Prometheus thu thập metric theo lịch khoảng **15 giây/lần**.
2. Mỗi **1 phút**, bộ máy query chọn dữ liệu Counter trong **5 phút trước** thời điểm đang đánh giá.
3. `rate()` ước tính tốc độ/giây từng Counter, rồi `sum by(job)` tổng hợp.
4. Query range trả khoảng **61 giá trị** cho mỗi series kết quả nếu biểu thức có dữ liệu liên tục ở mọi bước.
5. `evaluation_interval=30s` của rule **không điều khiển** `step=1m` của HTTP query này.

**Đổi `step` từ 1m thành 10s không đổi `scrape_interval`**. Query có nhiều điểm kết quả hơn, nhưng không khiến TSDB chứa samples mới giữa những lần scrape.

### Cửa sổ `rate()` quá ngắn

Nếu `scrape_interval=30s` nhưng viết `rate(counter[10s])`, thường không có đủ hai samples trong mỗi cửa sổ, nên kết quả rỗng hoặc không liên tục. Cần cửa sổ chứa **ít nhất hai samples phù hợp** và đủ rộng chịu được scrape bị lỡ; thường chọn nhiều lần `scrape_interval`, không tính từ `step` đơn thuần.

### `step` quá lớn

Khi `step=1h` cho đồ thị 24 giờ, chỉ khoảng 25 mốc được đánh giá; sự cố 5 phút có thể không được thể hiện nếu biểu thức tại các mốc không bắt được nó. Điều này không có nghĩa dữ liệu gốc đã mất: có thể query lại với `step` nhỏ hơn hoặc dùng hàm `max_over_time`/`min_over_time` tùy câu hỏi.

## 9. Query timestamp không bắt buộc trùng sample timestamp

Prometheus đánh giá instant selector tại một mốc bất kỳ. Nếu không có sample chính xác ở mốc đó, PromQL thường chọn **sample mới nhất ở hoặc trước mốc đánh giá** nếu còn trong lookback và chưa stale.

Giả sử chỉ có các samples:

```text
Scrape timestamps:
  10:00:00 -> up=1
  10:00:15 -> up=1
  10:00:30 -> up=1
```

Chạy:

```text
Instant query: query=up, time=10:00:22
=> thường dùng giá trị up=1 từ sample 10:00:15

Range query: start=10:00:20, end=10:00:30, step=5s
=> đánh giá tại 10:00:20, 10:00:25, 10:00:30
=> có thể đều là up=1 dù chưa scrape tại 10:00:20 hoặc 10:00:25
```

HTTP API gửi **timestamp của điểm đánh giá** cho instant-vector result, không nhất thiết timestamp scrape gốc. Muốn xem timestamp sample gốc được selector chọn, dùng:

```promql
timestamp(up{job="api"})
```

`timestamp(...)` trả một **instant vector** với giá trị là timestamp Unix của sample đã chọn. Trái lại:

```promql
time()
```

trả một **scalar** là mốc đánh giá. So sánh hai kết quả cho biết sample đang được sử dụng cũ hơn mốc đánh giá bao lâu:

```promql
time() - timestamp(up{job="api"})
```

Biểu thức này có ích khi điều tra độ mới của mẫu, nhưng không phải phép đo chính xác toàn bộ độ trễ mạng hay thời điểm ứng dụng phát sinh sự kiện.

## 10. Lookback, staleness và sự khác nhau giữa “0” với “không có dữ liệu”

Instant selector mặc định tìm sample mới nhất trong **lookback period**, thường **5 phút**. Có thể đổi bằng `--query.lookback-delta` hoặc `lookback_delta` của HTTP request nếu phù hợp phiên bản. Nhưng việc còn sample trong lookback **không luôn bảo đảm series được trả về**: dấu hiệu **staleness** có thể làm series không còn hợp lệ tại mốc đánh giá.

| Hiện tượng | Điều xảy ra | Cách diễn giải |
| --- | --- | --- |
| Target còn trong discovery nhưng lần scrape thất bại | `up=0` được tạo cho target; metric ứng dụng có thể bị stale | Scrape thất bại, không suy app Counter bằng 0 |
| Target bị gỡ khỏi discovery | Series `up` cũ cuối cùng bị stale, instant selector không còn trả | **Thiếu target**, khác `up=0` |
| Metric chưa từng được instrument | Selector trả tập rỗng | Không có sample, không tự đồng nghĩa giá trị 0 |
| Sample gần nhất quá cũ so với lookback | Instant selector không còn phần tử | Không thể khẳng định trạng thái hiện tại |
| Query lịch sử tại mốc khi target còn hoạt động | Có thể trả giá trị quá khứ | Không khẳng định target hiện đang hoạt động |

```promql
# Target có mặt nhưng scrape thất bại ở mốc đánh giá
up{job="api"} == 0

# Không có bất kỳ series up nào cho selector ở mốc đánh giá
absent(up{job="api"})

# Trong 15 phút qua có từng nhận sample up không?
count_over_time(up{job="api"}[15m])
```

`count_over_time` nhận **range vector** và đếm số raw samples mỗi series trong cửa sổ. Nó **không** đếm số lần query range đánh giá hoặc số lần target UP.

### Đồ thị có thể đứt đoạn ngay cả khi expression đúng

Giả sử API đã biến mất và Prometheus không còn scrape được; Graph có thể xuất hiện **khoảng trống**. Đừng đặt “null as zero” trên mọi panel Grafana để lấp khoảng trống vì sẽ biến sự cố quan sát thành biểu đồ 0 giả.

Ngoài ra, nếu exporter tự gắn timestamp vào samples, hành vi stale/lookback có thể khác trường hợp thông thường; cần kiểm tra cấu hình `honor_timestamps` và `track_timestamps_staleness` nếu có vấn đề khó hiểu.

## 11. `offset` và `@`: chọn dữ liệu lịch sử trong instant hoặc range query

`offset` và `@` là **modifiers của PromQL**, không phải các tham số `start/end/step` của HTTP request.

### `offset`: đọc dữ liệu trước thời điểm đang đánh giá

```promql
# Tại mỗi mốc đánh giá, lấy giá trị của 1 giờ trước
up{job="api"} offset 1h

# Tại mỗi mốc đánh giá, dùng cửa sổ 5 phút ở 1 giờ trước
rate(http_requests_total{job="api"}[5m] offset 1h)
```

Trong instant query tại 10:00, `offset 1h` đọc dữ liệu khoảng 09:00. Trong range query từ 10:00 tới 11:00, cùng biểu thức đọc khoảng 09:00–10:00 theo từng mốc. Do đó, mỗi điểm của range query vẫn có timestamp đánh giá thuộc 10:00–11:00, nhưng dữ liệu **được lấy từ một giờ trước**.

### `@`: chọn một mốc cố định

```promql
up{job="api"} @ 1704067200

# Với range query, start() và end() là mốc cố định của cả range
up{job="api"} @ start()
up{job="api"} @ end()
```

Khi `@` trỏ tới mốc cố định, các bước `query_range` có thể đều đọc **cùng một mốc dữ liệu**, nên đường trên đồ thị phẳng là **hành vi hợp lệ**, không phải Prometheus không chạy nhiều lần.

Trong instant query, `start()` và `end()` tương đương timestamp đánh giá duy nhất. Trong range query, chúng lần lượt là `start` và `end` của request, giữ cố định qua các bước.

### Đừng nhầm `time()` với `timestamp(metric)`

`time()` là timestamp **đánh giá**; `timestamp(metric)` là timestamp của **sample được chọn**. Với `offset`/`@`, hai thời điểm này có thể khác nhau có chủ đích.

## 12. Giao diện Prometheus: Table và Graph sử dụng gì?

Prometheus có expression browser tại `/graph` (giao diện có thể thay đổi theo phiên bản). Theo tài liệu chính thức:

- **Table:** dùng để xem **kết quả instant query** tại một mốc.
- **Graph:** dùng để xem **kết quả range query** qua một khung thời gian.

### Quy trình xem một metric `up`

1. Mở giao diện Prometheus của môi trường được phép, ví dụ `http://127.0.0.1:9090/graph`.
2. Nhập `up{job="api"}` vào ô biểu thức.
3. Ở **Table**, kiểm tra các labels `job`, `instance` và giá trị `0`/`1` tại một thời điểm.
4. Chuyển sang **Graph**, chọn khoảng hiển thị như **Last 1 hour**; giao diện có thể điều chỉnh số bước để vẽ dữ liệu.
5. Nếu thấy một target down thoáng qua, thu hẹp thời gian hoặc giảm độ phân giải bước khi cần.

**Không thay đổi biểu thức PromQL chỉ vì chuyển Table sang Graph**: cái thay đổi quan trọng là chế độ đánh giá và các timestamp được sử dụng. Một biểu thức có kết quả hợp lệ ở Table nhưng Graph trống có thể do khoảng thời gian được chọn, step, staleness hoặc không có dữ liệu lịch sử trong retention.

### Khi muốn tra cứu tại một thời điểm trong quá khứ

Dùng tùy chọn chọn thời điểm ở Table (nếu UI bản đang dùng hỗ trợ), hoặc gọi API `/api/v1/query?time=...`. Không cần chuyển sang Graph chỉ vì muốn truy vấn một thời điểm cũ.

### Khi nào nên bắt đầu từ Table?

Với các truy vấn mới hoặc cardinality lớn, kiểm tra **Table trước** để thấy số series, labels và kiểu giá trị. Sau khi lọc/tổng hợp đủ, hãy xem Graph; vẽ hàng chục nghìn series có thể gây tải cao cho Prometheus và trình duyệt.

## 13. Grafana: Query type, time range và step có thể làm thay đổi hình dạng biểu đồ

Với Prometheus data source, Grafana có thể sử dụng **range query** cho time-series panel và **instant query** cho bảng, stat hoặc các truy vấn chỉ cần một mốc. Nhiều phiên bản Grafana cho chọn **Query type: Range, Instant hoặc Both**; cách đặt tên và hành vi có thể khác theo phiên bản UI/plugin.

| Tình huống | Chế độ nên xem xét | Lý do |
| --- | --- | --- |
| Stat “số target UP lúc này” | Instant | Cần một giá trị tại mốc mới nhất |
| Biểu đồ request/giây trong 24h | Range | Cần nhiều mốc thời gian |
| Bảng 10 instance sử dụng RAM hiện tại | Instant | Một giá trị/instance ở mốc đánh giá |
| Phát hiện spike latency 5 phút trong ngày | Range, điều chỉnh step / cửa sổ | Bước quá thưa có thể bỏ qua spike |
| So sánh mức load bây giờ và cách đây 1h | Instant với `offset` hoặc hai truy vấn | Cần kiểm soát đúng mốc dữ liệu |
| Alerting rule định kỳ | Instant evaluation tại mỗi kỳ rule | Không phải kéo `query_range` để firing |

### `$__interval` và `$__rate_interval`

Grafana có các biến/macros được nội suy trước khi gửi PromQL tới data source. Thường gặp:

- `$__interval`: độ phân giải phù hợp time range, độ rộng panel và khoảng tối thiểu của query.
- `$__rate_interval`: cửa sổ tính `rate()` được Grafana tính để giảm nguy cơ cửa sổ quá ngắn so với scrape interval.

Ví dụ trong Grafana:

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[$__rate_interval])
)
```

Đây là **cú pháp macro của Grafana**, không phải một PromQL literal mà Prometheus tự hiểu khi dán trực tiếp vào UI. Grafana thay thế macro thành thời lượng thực tế trước khi gửi query.

Đừng nhầm `$__interval` với `scrape_interval`: nó liên quan đến **trình bày và step truy vấn**; nếu đặt quá thưa, đồ thị có thể bỏ qua biến động ngắn. Trong Grafana, kiểm tra **Query Inspector** để xem request đã gửi, `start/end/step` và biểu thức sau khi macro được nội suy.

### Panel Stat lấy giá trị cuối từ range khác instant trực tiếp

Một Stat panel có thể lấy **last non-null** từ một **range query** thay vì thực sự gửi instant query. Khi mốc cuối range không trùng “bây giờ”, hoặc có dữ liệu stale, giá trị Stat có thể khác instant query. Cần kiểm tra query mode và phép reduction của panel trước khi kết luận nguồn metrics sai.

## 14. HTTP API: GET, POST, mã lỗi, giới hạn và bảo mật

Cả `query` và `query_range` hỗ trợ **GET** và **POST**. Với biểu thức dài, POST dạng `application/x-www-form-urlencoded` giúp tránh giới hạn độ dài URL ở proxy/server.

### GET với URL encoding

```bash
curl -fsSG \
  --data-urlencode 'query=sum(rate(http_requests_total{job="api"}[5m]))' \
  --data-urlencode 'time=2024-01-01T00:01:00Z' \
  'http://127.0.0.1:9090/api/v1/query'
```

### POST query range

```bash
curl -fsS -X POST \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="api"}[5m]))' \
  --data-urlencode 'start=2024-01-01T00:00:00Z' \
  --data-urlencode 'end=2024-01-01T01:00:00Z' \
  --data-urlencode 'step=1m' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

**POST không phải cơ chế sửa TSDB.** Hai endpoint này chạy truy vấn đọc; HTTP reload/quản trị Prometheus là nhóm endpoint khác cần kiểm soát riêng.

### Mã lỗi cần hiểu

| HTTP status | Ngữ cảnh phổ biến |
| --- | --- |
| `2xx` | API xử lý thành công; dữ liệu có thể **rỗng**, vẫn có thể kèm warnings |
| `400` | Thiếu tham số, `step` không hợp lệ, thời gian sai thứ tự hoặc kiểu tham số sai |
| `422` | Biểu thức không thể thực thi hoặc sai kiểu PromQL theo ngữ cảnh |
| `503` | Query timeout hoặc bị hủy theo cơ chế API |
| `401/403` | Authentication/authorization ở Prometheus, reverse proxy hoặc gateway tùy triển khai |

Không dựa vào mã HTTP 200 để kết luận “target khỏe”: một truy vấn `up{job="api"}` có thể trả **vector rỗng** với `status: success`.

### `limit` không bảo đảm query nhẹ

`limit=100` giới hạn số series **trả về**, không nhất thiết giảm số series/samples mà engine đã phải tìm hoặc xử lý để tính kết quả. Muốn giảm chi phí, chọn selector chặt, giảm time range/step hợp lý, dùng recording rules và cấu hình giới hạn truy vấn ở server.

### Quyền truy cập dữ liệu quan sát

HTTP query API có thể tiết lộ tên service, hostname, địa chỉ nội bộ, nhãn tổ chức và các chỉ số hạ tầng. Không expose trực tiếp cổng 9090 ra Internet nếu không có auth/TLS/firewall hoặc reverse proxy phù hợp; tránh đưa credentials vào URL, shell history hoặc log.

## 15. Hiệu năng: `step` nhỏ và khung thời gian dài có thể rất đắt

Giả sử dashboard muốn vẽ 24 giờ:

| `step` | Số mốc đánh giá dự kiến (`24h/step + 1`) |
| --- | ---: |
| 10s | 8.641 |
| 15s | 5.761 |
| 1m | 1.441 |
| 5m | 289 |
| 1h | 25 |

Đây là số **mốc đánh giá**, chưa nhân với số series kết quả và lượng raw samples `rate()` phải đọc. Nếu có 5.000 series và `step=15s` trong 24 giờ, kết quả có thể chứa tới khoảng **28,8 triệu cặp timestamp/value** nếu series có dữ liệu tại mọi bước — rất nặng đối với backend, mạng và trình duyệt.

Ví dụ ước tính thô:

```text
24 giờ = 86.400 giây
step = 15 giây
số mốc = 86.400 / 15 + 1 = 5.761

5.000 series × 5.761 mốc = 28.805.000 điểm kết quả tiềm năng
```

Đây là **ước tính số điểm trả về**, không phải số raw samples đọc từ TSDB hay số byte RAM chính xác. Các yếu tố như lookback, range selectors, chunk compression, native histograms, subquery, remote read và cache ảnh hưởng chi phí thực.

### Nguyên tắc chọn độ phân giải

1. Chỉ query **nhóm labels/series cần xem**, thay vì toàn bộ cluster cho mỗi panel.
2. Giữ `step` gần độ phân giải hiển thị cần thiết; không yêu cầu hàng nghìn điểm cho panel rộng vài trăm pixel nếu không có mục tiêu phân tích cụ thể.
3. Với tốc độ Counter, chọn `[5m]` hoặc cửa sổ đủ dài cho nhiều lần scrape; đừng đặt cửa sổ bằng `step` một cách máy móc.
4. Khi cần bắt spike ngắn, giảm `step` hoặc dùng hàm theo cửa sổ phù hợp và kiểm tra dữ liệu gốc.
5. Nếu biểu thức nặng được nhiều panel/alerts dùng, cân nhắc **recording rule** tính sẵn rồi query kết quả.
6. Đọc `stats` và cảnh báo trong HTTP API để thấy query chậm/tốn samples khi server có hỗ trợ.
7. Không dùng `limit` như một cơ chế bảo vệ chi phí duy nhất.

### Recording rules không phụ thuộc query range của dashboard

Prometheus thường đánh giá recording/alerting rules **tại từng kỳ theo `evaluation_interval` của nhóm rule**. Dashboard có thể dùng `query_range` để vẽ lịch sử của recording rule đó. Nếu recording rule chỉ chạy mỗi 1 phút, query range `step=10s` **không tạo ra giá trị recording mới mỗi 10 giây**; nó chỉ đánh giá selector của series ghi sẵn tại các mốc dày hơn.

## 16. Các tình huống sai khác thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Table hiển thị `up=1` nhưng Graph có nhiều điểm `0` | Instant xem một mốc; Graph xem cả thời gian có lỗi scrape trước đó | So sánh time range và trạng thái target lịch sử |
| Graph trống nhưng instant hiện có metric | Range lịch sử ngoài retention, step/time range sai hoặc query ở mốc thiếu dữ liệu | Đặt start/end gần hiện tại, xem raw metric |
| Instant lịch sử có dữ liệu khác giá trị “now” | `time` là mốc quá khứ | Kiểm tra `time()` và tham số query |
| Graph có giá trị giống nhau qua nhiều bước dù scrape thưa | Instant selector dùng sample gần nhất trong lookback | So sánh `timestamp(metric)` với `time()` |
| Graph đứt đoạn khi target bị xóa | Staleness/không còn series | Service Discovery, `up`, lookback |
| `rate()` rỗng dù raw Counter có một sample | Cửa sổ chưa đủ hai samples hợp lệ | Mở rộng `[5m]`, kiểm tra scrape interval |
| `query_range` với `metric[5m]` báo lỗi | Root expression là range vector | Dùng instant query cho raw range, hoặc dùng `rate(metric[5m])` cho range |
| Biểu đồ không thấy spike 2 phút | `step` quá thưa hoặc cửa sổ aggregation làm mượt | Thu hẹp time range, giảm step, xem raw metric |
| Hai Grafana panels ra kết quả khác | Query type, reduce function, `$__rate_interval` hoặc timezone khác | Query Inspector, xem PromQL cuối cùng |
| API trả 200 và `result: []` | Selector không khớp, series stale hoặc không có dữ liệu tại mốc | Query `up`, Targets, kiểm tra labels/time |
| HTTP 400 khi range query | Thiếu `step`, sai thứ tự thời gian hoặc format | Đối chiếu `start/end/step` |
| Query timeout trên Graph | Quá nhiều series/mốc, range window hoặc subquery nặng | Giảm phạm vi, tăng step hợp lý, recording rules |
| Đồ thị lệch giờ so với log | UI timezone khác UTC, parse timestamp không có offset | Dùng RFC3339 có `Z` hoặc timezone offset rõ |
| Dữ liệu cuối Graph khác instant | `end` không trùng mốc step cuối; lookback, panel reduction | So sánh timestamps đánh giá chính xác |

## 17. Bài thực hành từng bước với Prometheus UI và API

Giả định Prometheus đang thu thập job `api` và `up{job="api"}` có dữ liệu. Nếu môi trường sử dụng tên job khác, thay selector tương ứng. Không chạy các lệnh ảnh hưởng dữ liệu production; những ví dụ dưới đây chỉ **đọc dữ liệu**.

### Bước 1 — Xem Table tại thời điểm hiện tại

```promql
up{job="api"}
```

**Kỳ vọng:** một hàng cho mỗi target đang được chọn tại mốc query, với labels `job`, `instance` và sample `0`/`1`. Nếu rỗng, kiểm tra target, không tự kết luận toàn bộ đã DOWN.

### Bước 2 — Xem Graph một giờ qua

Giữ nguyên biểu thức `up{job="api"}`, chuyển sang Graph và chọn Last 1 hour. **Kỳ vọng:** đường thời gian các trạng thái đã quan sát; đây là kết quả của nhiều lần đánh giá, không phải một instant vector được hiển thị dưới dạng “series luôn không đổi”.

### Bước 3 — Cố định timestamp để so sánh

Gọi instant API với `time`:

```bash
curl -fsSG \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=2024-01-01T00:00:30Z' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Kỳ vọng:** scalar giá trị `1704067230`, kể cả khi TSDB không lưu metrics năm 2024, vì `time()` không đọc một series lịch sử.

### Bước 4 — Gọi range API với cùng biểu thức

```bash
curl -fsSG \
  --data-urlencode 'query=time()' \
  --data-urlencode 'start=2024-01-01T00:00:00Z' \
  --data-urlencode 'end=2024-01-01T00:01:00Z' \
  --data-urlencode 'step=30s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

**Kỳ vọng:** matrix chứa một chuỗi giá trị ứng với ba mốc đánh giá; mỗi điểm có giá trị timestamp tương ứng. Đây là ví dụ thử range query **không phụ thuộc TSDB**, rất phù hợp để phân biệt “chạy nhiều lần” với “lấy raw samples trong range vector”.

### Bước 5 — Quan sát cửa sổ dữ liệu thực

```promql
up{job="api"}[5m]
```

Dùng instant query/Table để xem raw samples trong cửa sổ; không gửi biểu thức này trực tiếp làm root của `query_range`. So sánh timestamps của samples với các mốc trong Graph `up{job="api"}`.

### Bước 6 — Đổi độ phân giải query range

Trên một khoảng 1 giờ, chạy `up` với `step=15s` rồi `step=5m`. **Kỳ vọng:** số mốc đánh giá và lượng điểm JSON khác nhau; lịch scrape và raw data trong TSDB **không thay đổi**.

### Bước 7 — Rate của Counter

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Chạy trên Table và Graph. **Kỳ vọng:** Table cho tốc độ tại một thời điểm; Graph cho tốc độ được tính lại ở từng mốc. Cửa sổ `[5m]` được áp dụng **riêng cho mỗi mốc** của Graph.

### Bước 8 — Kiểm tra độ mới của samples

```promql
time() - timestamp(up{job="api"})
```

Nếu số giây lớn bất thường, xem `scrape_interval`, tình trạng target, scrape timestamps và lookback. Đừng mặc định “mẫu quá cũ nghĩa là host chắc chắn DOWN”; các kênh quan sát có giới hạn riêng.

## 18. Bài tập và đáp án

### Bài 1 — Đếm mốc trong range query

**Đề:** `start=10:00:00`, `end=10:02:00`, `step=45s`. Có mấy mốc đánh giá?

**Đáp án:**

```text
10:00:00
10:00:45
10:01:30

floor(120 / 45) + 1 = 3
```

Không có mốc 10:02:00 vì không trùng chuỗi bước tính từ start.

### Bài 2 — Range query có cần range selector không?

**Đề:** Muốn vẽ `up` trong 6 giờ. Có phải dùng `up[6h]` trong `query_range`?

**Đáp án:** Không. Dùng `query=up` với `start/end/step`. `up[6h]` là root **range vector**, không hợp lệ trong `query_range`. Nếu muốn xem raw samples trong 6 giờ tại một mốc, dùng `/api/v1/query` với `query=up[6h]`.

### Bài 3 — Same PromQL, different JSON

**Đề:** `query=up` trả `resultType=vector` qua `/query` nhưng trả `matrix` qua `/query_range`. Có phải PromQL đã đổi kiểu?

**Đáp án:** Không. PromQL `up` là instant vector ở mỗi mốc. API range gom các lần đánh giá thành JSON matrix để vẽ lịch sử.

### Bài 4 — Scrape interval 30 giây, step 5 giây

**Đề:** Nếu `scrape_interval=30s` và `step=5s`, query range có tạo thêm metrics mẫu mỗi 5 giây không?

**Đáp án:** Không. Prometheus vẫn scrape theo lịch 30 giây. Ở các bước cách 5 giây, instant selector có thể chọn lại cùng sample gần nhất trong lookback. Vì vậy có nhiều điểm kết quả nhưng không có thêm samples gốc.

### Bài 5 — Counter rate không có giá trị ở đầu biểu đồ

**Đề:** Dịch vụ vừa khởi động, chỉ có một sample Counter. `rate(counter[5m])` ở một số bước trả rỗng.

**Đáp án:** `rate()` thông thường cần ít nhất hai samples hợp lệ trong cửa sổ để ước lượng tốc độ. Chờ đủ lần scrape hoặc chọn cửa sổ thích hợp; đừng ép dữ liệu rỗng thành 0 rồi hiểu là throughput bằng 0.

### Bài 6 — Table không có target nhưng Graph hôm qua có

**Đề:** Tại thời điểm hiện tại, `up{instance="old-pod"}` không trả giá trị; Graph ngày trước còn đường.

**Đáp án:** Target có thể bị loại khỏi discovery và stale, trong khi dữ liệu lịch sử vẫn được lưu. Đây không phải mâu thuẫn, cũng không khẳng định target hiện đang DOWN bằng 0.

### Bài 7 — Hai mốc chọn sample khác nhau

**Đề:** Có sample `up=1` lúc 10:00:15, query ở 10:00:22 trả 1. Tại sao JSON timestamp có thể là 10:00:22?

**Đáp án:** Với instant selector, engine chọn sample gần nhất trong lookback để **đánh giá ở 10:00:22**. Kết quả vector gắn timestamp đánh giá; dùng `timestamp(up)` để lấy timestamp sample gốc đã chọn.

### Bài 8 — Grafana Stat khác Graph cuối

**Đề:** Stat panel hiển thị 1, còn điểm cuối Graph hiển thị 0. Là do Prometheus sai?

**Đáp án:** Chưa đủ cơ sở. Kiểm tra Stat có gọi instant query hay dùng last non-null của range; Graph có bước cuối trùng “now” không; selectors, timezone, dashboard variables và query macros có giống nhau không.

### Bài 9 — `offset` và query_range

**Đề:** `up offset 1h` qua range query 10:00–11:00 biểu diễn dữ liệu của khoảng nào?

**Đáp án:** Dữ liệu được chọn lùi một giờ ở từng mốc, tương ứng khoảng 09:00–10:00, trong khi timestamps **đánh giá/hiển thị** vẫn thuộc 10:00–11:00.

### Bài 10 — Tính lượng điểm kết quả

**Đề:** 200 series có dữ liệu liên tục, range query dài 2 giờ, `step=1m`. Tối đa bao nhiêu điểm?

**Đáp án:** `floor(7200/60)+1=121` mốc; tối đa `200 × 121 = 24.200` cặp timestamp/value, giả sử mọi series có sample kết quả ở mọi mốc. Đây không phải số raw samples mà Prometheus đã scrape hoặc TSDB đã đọc.

## 19. Checklist trước khi phát hành truy vấn hay dashboard

1. Mục tiêu là **một thời điểm** hay **biến động trong một khoảng**?
2. Đã chọn đúng `/api/v1/query` hoặc `/api/v1/query_range` chưa?
3. Với instant query, `time` là mốc hiện tại hay timestamp lịch sử mong muốn?
4. Với range query, `start/end` là RFC3339/Unix timestamp đúng timezone, `start ≤ end` và `step > 0`?
5. Đã tính số mốc đánh giá và hiểu `end` không bắt buộc trùng bước cuối?
6. Có phân biệt `query_range` với PromQL **range vector** `metric[5m]`?
7. Root expression của range query là **scalar hoặc instant vector** hợp lệ?
8. Cửa sổ `rate(...[5m])` có chứa đủ samples so với `scrape_interval`?
9. Có phân biệt **step hiển thị**, **scrape interval**, **rule evaluation interval** và **lookback**?
10. Khi so sánh điểm, có phân biệt timestamp **đánh giá** với timestamp **sample nguồn**?
11. Có đánh giá đúng `up=0`, **vắng mặt**, staleness và thiếu target?
12. Grafana Query type, time range, timezone, `$__interval` và `$__rate_interval` đã được kiểm tra qua Query Inspector?
13. Kết quả JSON là `vector` hay `matrix`, và ứng dụng có đọc đúng `value`/`values`?
14. Có đọc `warnings`/`infos` khi dùng native histograms hoặc biểu thức phức tạp?
15. Có chặn query quá rộng, quá nhiều series hoặc quá dày step không?
16. Khi dùng `offset`/`@`, timestamp kết quả đang hiển thị có được diễn giải đúng?
17. Có kế hoạch recording rules nếu cùng một phép tính nặng được truy vấn liên tục?
18. Với alerting rules, đã nhớ rule được đánh giá tức thời theo từng chu kỳ thay vì chạy `query_range`?

**Kết luận:** **Instant query** trả lời “biểu thức này bằng bao nhiêu **ở một mốc thời gian**?”, còn **range query** trả lời “biểu thức đó thay đổi thế nào **qua nhiều mốc thời gian**?”. Cả hai dùng **cùng PromQL**; khác biệt nằm ở tham số thời gian và số lần đánh giá. Khi nắm rõ `time`, `start/end/step`, lookback, staleness và cửa sổ `rate()`, người vận hành có thể đọc chính xác đồ thị Prometheus/Grafana, thiết kế alerting rules và tránh nhầm dữ liệu rỗng với giá trị 0.

### Tài liệu tham khảo chính thức

- [Prometheus – HTTP API: Instant queries và Range queries](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus – Querying basics: Query evaluation, staleness, lookback](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Expression browser: Table và Graph](https://prometheus.io/docs/visualization/browser/)
- [Prometheus – PromQL functions: rate, timestamp, time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – PromQL operators và vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Grafana – Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
