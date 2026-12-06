# Chọn truy vấn tức thời hoặc theo khoảng phù hợp với bảng và biểu đồ

## Mục tiêu bài học

Trong chương **Grafana** của module **OBSERVABILITY_METRICS_PROMETHEUS**, chọn đúng kiểu query quyết định một dashboard đang trả lời câu hỏi **“bây giờ là bao nhiêu?”** hay **“trong khoảng vừa qua giá trị biến động thế nào?”**. Một bảng inventory cần snapshot có thể trở nên rất dài nếu dùng Range; ngược lại, một đồ thị xu hướng chỉ có một điểm nếu chọn Instant. Chọn đúng kiểu query còn giúp giảm tải Prometheus, tránh hiểu nhầm cửa sổ `rate`, giảm lỗi No data và xây dựng dashboard dễ kiểm chứng.

Bài giải thích ba tùy chọn trong **Grafana Prometheus query editor**:

- **Instant**: đánh giá một biểu thức PromQL tại **một timestamp**, trả snapshot của mỗi series.
- **Range**: đánh giá **cùng biểu thức** ở nhiều timestamps từ `start` đến `end` theo `step`, tạo chuỗi thời gian.
- **Both**: chạy **cả Instant lẫn Range**. Theo tài liệu Grafana hiện hành, đây là lựa chọn mặc định nhưng không tối ưu cho mọi trường hợp; nó tạo hai requests.

Một trục lựa chọn độc lập là **Format** (`Time series`, `Table`, `Heatmap`), khác với **Type** (`Instant`, `Range`, `Both`).

Sau bài học, bạn có thể:

1. Phân biệt **Instant/Range query** với **instant vector/range vector** trong PromQL.
2. Đọc request/response của `/api/v1/query` và `/api/v1/query_range`.
3. Chọn Type và Format cho **Table**, **Time series**, **Stat**, **Gauge**, **Bar gauge** và **Heatmap**.
4. Thiết kế bảng hiện trạng và bảng lịch sử, chọn reducer `Last`, `Last not null`, `Max`, `Mean` theo câu hỏi.
5. Hiểu sự khác nhau giữa `[5m]` trong `rate`, `step`, dashboard time range, refresh interval và scrape interval.
6. Dùng `$__interval`, `$__rate_interval`, `$__range` đúng môi trường Grafana.
7. Kiểm tra labels, đơn vị, cardinality, biến dashboard, null/staleness và No data.
8. Dùng Query inspector để thấy request thật và kiểm tra những trường hợp kết quả sai.
9. Thực hành với `up`, `vector()`, CPU/memory, HTTP throughput và histogram.
10. Tự đánh giá qua tình huống, runbook và checklist trước khi đưa panel vào production.

**Phạm vi:** Tên metric/labels như `http_requests_total`, `node_cpu_seconds_total` và `cluster` là ví dụ. Cấu hình thực tế cần theo dõi exporter, relabeling, Grafana version và backend Prometheus-compatible đang dùng.

## 1. Khác biệt giữa cách đánh giá truy vấn và kiểu dữ liệu PromQL

Prometheus có hai loại **execution**:

- Instant query: tính expression **một lần**.
- Range query: tính expression **nhiều lần** tại các timestamps cách đều.

Trong khi đó, PromQL có các **kiểu giá trị**:

| Kiểu PromQL | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Instant vector | `up`, `rate(counter[5m])` | Một sample cho mỗi time series tại một evaluation time |
| Range vector | `up[5m]`, `counter[5m]` | Nhiều samples lịch sử cho mỗi series |
| Scalar | `1`, `time()` | Một số |
| String | Ít dùng trực tiếp trong query thực tế | Chuỗi |

**Quan trọng:** `rate(counter[5m])` dùng **range vector** làm đầu vào, rồi trả **instant vector**. Biểu thức đó có thể chạy trong Type Instant **hoặc** Type Range. Ký hiệu `[5m]` không biến Grafana Type thành Range.

### 1.1. Cùng PromQL, hai kết quả khác hình dạng

Biểu thức:

```promql
sum by (job) (up)
```

Nếu query **Instant**, output minh họa:

```text
{job="prometheus"} 1
{job="node"}       3
```

Nếu query **Range** trong 30 phút với step 1 phút, mỗi lần tính `sum by(job)(up)` tại timestamp tương ứng:

```text
12:00  node=3
12:01  node=3
12:02  node=2
...
12:30  node=3
```

Điều kiện aggregation **không đổi**, chỉ khác số lần đánh giá. Mỗi lần Range evaluation vẫn trả instant vector; Grafana dùng dãy kết quả ấy để vẽ lịch sử.

### 1.2. Bảng chọn theo câu hỏi

| Câu hỏi | Chọn Type | Gợi ý visualization |
| --- | --- | --- |
| Ngay lúc này có bao nhiêu targets DOWN? | Instant | Table hoặc Stat |
| CPU của các hosts hiện tại bao nhiêu? | Instant | Table, Gauge, Bar gauge |
| CPU dao động thế nào trong 6 giờ? | Range | Time series |
| HTTP requests/s của các services trong ngày? | Range | Time series |
| Top 5 pods nhiều memory nhất hiện tại? | Instant | Table |
| Top 5 pods có CPU cao qua nhiều giờ? | Range | Time series, cần hiểu top-k đổi membership |
| p95 latency ngay tại cuối time range? | Instant | Stat, Gauge |
| p95 latency tăng vào lúc nào? | Range | Time series |
| Phân bố latency buckets thay đổi ra sao? | Range | Heatmap |
| Chỉ số hiện tại và sparkline bên dưới? | Range hoặc Both | Stat, với reducer/fields được kiểm tra |

### 1.3. Sơ đồ quyết định

```mermaid
flowchart TD
  A["Bạn muốn trả lời câu hỏi nào?"] --> B{"Cần xem biến động qua thời gian?"}
  B -->|Không| C["Instant"]
  C --> D["Table snapshot, Stat, Gauge"]
  B -->|Có| E["Range"]
  E --> F["Time series, Heatmap, Table lịch sử"]
  A --> G{"Cần snapshot và trend?"}
  G -->|Có| H["Range + Reduce hoặc Both/query riêng"]
  H --> I["Kiểm tra chi phí và ngữ nghĩa reducer"]
```

## 2. Instant query: đánh giá biểu thức ở một timestamp

Prometheus endpoint:

```text
GET /api/v1/query?query=<promql>&time=<timestamp>
```

Ví dụ:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="node"}' \
  --data-urlencode 'time=2026-12-06T00:00:00Z'
```

Timestamp trong ví dụ chỉ để minh họa; phải thay bằng thời điểm thực sự có dữ liệu. `time` có thể là RFC3339 hoặc Unix timestamp, và nếu bỏ, Prometheus đánh giá gần thời điểm hiện tại của server.

### 2.1. Response có `resultType=vector`

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"__name__":"up","job":"node","instance":"node-a:9100"},
        "value": [1796515200, "1"]
      },
      {
        "metric": {"__name__":"up","job":"node","instance":"node-b:9100"},
        "value": [1796515200, "0"]
      }
    ]
  }
}
```

Response này là **minh họa**. Mỗi `result[]` là một series với **một cặp timestamp/value**. Instant không đồng nghĩa toàn query có một hàng: nếu selector khớp 10.000 targets, nó có thể trả 10.000 phần tử.

### 2.2. “Instant” không luôn là sample được scrape đúng giây ấy

Instant selector tìm **sample phù hợp gần nhất tại/trước timestamp đánh giá** theo lookback và staleness semantics. Query lúc 12:00:07 có thể dùng sample scrape 12:00:00. Nếu target đã stale hoặc rời discovery, series có thể **biến mất**, không tự chuyển thành `up=0`.

### 2.3. Instant query hoàn toàn có thể nhìn dữ liệu quá khứ

```promql
rate(http_requests_total[5m])

max_over_time(node_memory_MemAvailable_bytes[1h])

avg_over_time(up[30m])
```

Ba biểu thức trên trả instant vector tại một evaluation time. Chúng tính toán bằng samples lịch sử nhưng output vẫn là **một giá trị cho mỗi series**. Vì vậy, một ô Stat “request rate 5m” hoàn toàn có thể chọn **Instant**.

## 3. Range query: đánh giá nhiều lần trên một khoảng

Prometheus endpoint:

```text
GET /api/v1/query_range?query=<promql>&start=<timestamp>&end=<timestamp>&step=<duration>
```

Ví dụ:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="node"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:10:00Z' \
  --data-urlencode 'step=1m'
```

Nếu cả hai biên đều nằm đúng mốc phút và có dữ liệu, một khoảng 10 phút với step 1 phút có **11 thời điểm đánh giá** (gồm start và end). Không phải một scrape được thực hiện mỗi phút; dữ liệu vẫn phụ thuộc cấu hình `scrape_interval`.

### 3.1. Response có `resultType=matrix`

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {"__name__":"up","job":"node","instance":"node-a:9100"},
        "values": [
          [1796515200, "1"],
          [1796515260, "1"],
          [1796515320, "0"]
        ]
      }
    ]
  }
}
```

`values` gồm nhiều cặp timestamp/value cho cùng một labelset. `matrix` là **kiểu response của Range API**, không phải tên một kiểu selector duy nhất trong PromQL.

### 3.2. Range query lặp lại nguyên biểu thức

Giả sử query:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

được đánh giá với `step=1m`. Tại 12:00, `rate[5m]` đọc cửa sổ gần 11:55–12:00; tại 12:01, nó đọc gần 11:56–12:01. Những cửa sổ **chồng nhau**.

`step` quyết định **các điểm Grafana nhận được**, không thay đổi `[5m]` trong biểu thức. Với `scrape_interval=15s`, `step=1m`, `rate[5m]`: scrape mỗi 15 giây, Grafana nhận một giá trị tổng hợp mỗi phút, mỗi giá trị tính từ nhiều mẫu trong 5 phút.

### 3.3. Range query yêu cầu biểu thức root phù hợp

Range API lặp việc đánh giá một **instant-vector hoặc scalar expression**. Selector thuần `up[5m]` trả **range vector**, không phải biểu thức root thích hợp để đưa trực tiếp vào `query_range`. Hãy dùng:

```promql
avg_over_time(up[5m])

count_over_time(up[5m])

rate(http_requests_total[5m])
```

Những hàm này biến các samples trong range thành instant-vector values ở từng evaluation step, rồi Range API tạo lịch sử của các giá trị đó.

## 4. Grafana Query editor: Type và Format là hai lựa chọn khác nhau

Trong Grafana Explore/Edit panel với Prometheus datasource, query editor hiện hành cung cấp các tùy chọn:

| Tùy chọn | Giá trị | Tác động |
| --- | --- | --- |
| **Type** | Instant / Range / Both | Chọn một mốc, nhiều mốc hoặc cả hai |
| **Format** | Time series / Table / Heatmap | Cách diễn giải dữ liệu để panel hiển thị |
| **Legend** | Auto / Verbose / Custom | Tên series dựa trên labels |
| **Min step** | 15s / 1m / ... | Giới hạn khoảng giữa các điểm; ảnh hưởng `$__interval`/`$__rate_interval` |
| **Exemplars** | Bật/tắt khi hỗ trợ | Đánh dấu quan sát có trace trên đồ thị, chỉ có với Range |

Theo tài liệu Grafana query editor hiện hành, **Both là Type mặc định**: chạy **cả Instant và Range**. Điều này có thể hữu ích nhưng cũng làm tăng request load. Với một Table snapshot thuần, chọn **Instant** rõ ràng hơn; với Time series, chọn **Range**.

### 4.1. Type quyết định *khi nào đánh giá*

- **Instant:** một lần tại **cuối dashboard time range** (không nhất thiết là đồng hồ hiện tại nếu đang xem incident lịch sử).
- **Range:** từng step dọc dashboard time range.
- **Both:** hai truy vấn, không phải “lấy giá trị tốt hơn” hay “tự gộp dữ liệu”.

### 4.2. Format quyết định *cách biểu diễn*

- **Time series:** trả fields gắn timestamp, thích hợp đồ thị.
- **Table:** bảng nhãn và values, theo tài liệu query editor chỉ dùng trong panel **Table**.
- **Heatmap:** dành cho dữ liệu histogram, có bước chuyển classic cumulative buckets sang buckets độc lập và sắp theo `le`.

Đừng nhầm **Format=Table** với **Type=Instant**: chúng là hai thiết lập khác nhau. Một bảng lịch sử có thể dùng Type=Range. Một Stat có thể dùng Type=Range rồi rút gọn qua reducer.

### 4.3. Chọn nhanh theo visualization

| Panel | Query Type ưu tiên | Format thường dùng | Mục tiêu |
| --- | --- | --- | --- |
| Table hiện trạng | Instant | Table | Một row/target hoặc service hiện tại |
| Table lịch sử | Range | Table, hoặc Time series + transformations | Các hàng chứa timestamp |
| Time series | Range | Time series | Lines/points/bars theo thời gian |
| Stat một giá trị | Instant | Time series/Table tùy mapping | Giá trị tại cuối range |
| Stat có sparkline | Range hoặc Both | Time series | Giá trị cuối kèm xu hướng |
| Gauge | Instant | Time series/Table | Mức sử dụng hiện tại |
| Bar gauge | Instant | Time series/Table | So nhiều đối tượng |
| Heatmap | Range | Heatmap | Phân bố theo thời gian |

Với panel Time series muốn vẽ **đường hằng** từ một Instant value, Grafana có thể hỗ trợ field override **Transform → Constant**; nhưng đây là yêu cầu trình bày đặc biệt, không thay thế Range query khi muốn lịch sử thật.

## 5. Table snapshot: bảng các đối tượng tại một thời điểm

Một **Table hiện trạng** thường cần một hàng cho mỗi instance, pod, mountpoint hoặc service **tại cuối dashboard time range**.

### 5.1. Bảng targets DOWN

```promql
up{job="node-exporter"} == 0
```

Thiết lập: **Visualization = Table**, **Type = Instant**, **Format = Table**. Giữ các cột `cluster`/`job`/`instance` nếu chúng thực sự có trong kết quả. Gán ý nghĩa cho Value là **trạng thái scrape `up=0`**, không phải “đã down 0 phút”.

Output giả định:

| cluster | job | instance | Value |
| --- | --- | --- | ---: |
| prod-a | node-exporter | node-b:9100 | 0 |
| prod-b | node-exporter | node-c:9100 | 0 |

Nếu không có hàng, điều đó chỉ có nghĩa **không có series hiện diện nào thỏa `up==0` tại evaluation time**. Target bị gỡ khỏi discovery có thể không còn series `up`; muốn biết **thiếu target** cần inventory, `absent`, hoặc đối chiếu source service discovery.

### 5.2. Bảng top 5 instances theo CPU

```promql
topk(
  5,
  rate(process_cpu_seconds_total{job="checkout"}[5m])
)
```

Chọn Instant Table. Mỗi row là một instance (nếu nhãn không bị thay đổi) với Value có đơn vị **CPU cores**. Nếu value 2,1, nghĩa process dùng trung bình khoảng 2,1 cores, **không phải 2,1% CPU host**.

**Khác khi chọn Range:** `topk(5, ...)` được tính lại ở mỗi step. Qua toàn bộ khoảng, có thể **hơn năm series khác nhau** từng lọt top 5, nên một bảng sau transformation có thể chứa hơn năm đối tượng. Đây là tính đúng của phép top-k theo thời điểm, không nhất thiết là lỗi Grafana.

### 5.3. Bảng filesystem còn trống

```promql
100 *
node_filesystem_avail_bytes{
  job="node-exporter",
  fstype!~"tmpfs|overlay"
}
/
node_filesystem_size_bytes{
  job="node-exporter",
  fstype!~"tmpfs|overlay"
}
```

Instant Table, unit **Percent (0–100)** nếu metric labels match hợp lệ. Muốn bảng tập trung mountpoints nguy cơ, có thể lọc:

```promql
(
  100 * node_filesystem_avail_bytes{fstype!~"tmpfs|overlay"}
  / node_filesystem_size_bytes{fstype!~"tmpfs|overlay"}
) < 10
```

So sánh không `bool` giữ những filesystem **dưới 10% available**. Nhãn `device`/`mountpoint` cần giữ để người trực biết ổ đĩa nào.

Nếu tử/mẫu có nhãn khác hoặc nhiều series cùng khóa, phép chia có thể không match. Phải kiểm tra raw labelsets thay vì coi vector rỗng là 0%.

### 5.4. Bảng inventory không phải bảng thống kê lịch sử

```promql
count by (cluster,job) (up)
```

với Type Instant cho số targets **đang được biết** tại thời điểm đánh giá. Muốn biết "đã bao giờ giảm xuống dưới N targets trong 24 giờ?", cần query Range hoặc range aggregation phù hợp, không chỉ lấy count hiện tại.

## 6. Time series: Range query để thấy xu hướng

Một panel Time series cần **nhiều timestamps** để quan sát xu hướng, spike, dip, chu kỳ và thời điểm chuyển trạng thái.

### 6.1. HTTP throughput theo service

```promql
sum by (cluster, service) (
  rate(
    http_requests_total{
      cluster="prod-a",
      service=~"$service"
    }[$__rate_interval]
  )
)
```

Trong Grafana:
- **Visualization:** Time series.
- **Type:** Range.
- **Format:** Time series.
- **Legend:** Custom `{{service}}` (thêm cluster nếu trộn nhiều clusters).
- **Unit:** requests/second.
- Dashboard time range: ví dụ Last 6 hours.
- Kiểm tra macro `$__rate_interval` sau khi Grafana thay giá trị.

Các biến `$service` và `$__rate_interval` là **cú pháp riêng của Grafana**, không copy nguyên sang Prometheus expression browser hoặc alert rule. `service=~"$service"` hữu ích khi variable cho phép chọn nhiều giá trị hoặc All; khi chọn một giá trị, regex matcher vẫn hợp lệ.

### 6.2. Error ratio theo thời gian

```promql
100 *
(
  sum by (cluster,service) (
    rate(http_requests_total{
      cluster="prod-a",
      service="checkout",
      status=~"5.."
    }[$__rate_interval])
  )
  /
  sum by (cluster,service) (
    rate(http_requests_total{
      cluster="prod-a",
      service="checkout"
    }[$__rate_interval])
  )
)
```

Chọn Range Time series, unit **Percent (0–100)**. Nếu panel đã dùng Percent (0.0–1.0), **bỏ nhân 100** trong PromQL. Hai bên của tỷ lệ phải cùng đơn vị requests/s, labels match và range window như nhau.

**Rủi ro:** Nếu Counter chỉ tạo status series khi có 5xx và không có lỗi trong khoảng, tử số có thể rỗng chứ không sinh sample 0. Dashboard có thể có gap; đừng tự gọi gap là "0% lỗi" khi chưa kiểm tra source/target.

### 6.3. CPU theo host

```promql
100 * (
  1 -
  avg by (cluster,instance) (
    rate(node_cpu_seconds_total{
      job="node-exporter",mode="idle"
    }[$__rate_interval])
  )
)
```

Type Range, Format Time series; unit % 0–100. Công thức dựa trên số logical cores có metric idle; nếu mất series cores, trung bình có thể thay đổi dù usage thực không đổi. Dùng `count by(cluster,instance)(node_cpu_seconds_total{mode="idle"})` để kiểm tra mức đầy đủ.

### 6.4. p95 latency của classic histogram

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout"
      }[$__rate_interval]
    )
  )
)
```

Type Range/Time series, unit seconds nếu metric nguồn là seconds. Muốn milliseconds:

```promql
histogram_quantile(
  0.95,
  sum by (cluster,service,le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout"
    }[$__rate_interval])
  )
) * 1000
```

**Classic histogram phải giữ nhãn `le` trong aggregation trước `histogram_quantile`.** Không tính trung bình p95 per-instance rồi cho là p95 của cả service. Với native histogram Counter, cách aggregation khác và thường **không dùng `le`**.

### 6.5. Nhìn trạng thái scrape qua thời gian

```promql
up{job="node-exporter"}

sum by (job) (up{job="node-exporter"})
```

Với Type Range, query thứ nhất cho mỗi instance một đường 0/1 theo thời gian, query thứ hai cho lịch sử **số targets UP**. Đây là hai câu hỏi khác nhau; đừng cộng các series `up` của một job với expected replicas chưa xác minh.

## 7. Stat, Gauge và Bar gauge: Instant hay Range + Reduce?

Các panel dạng “một con số/một thanh” có thể hiển thị **Instant result** trực tiếp hoặc **Range result đã reduce** về một giá trị.

### 7.1. Stat hiện trạng chỉ một giá trị

```promql
sum(up{job="node-exporter"})
```

Chọn **Stat + Instant**, unit “targets”. Tại timestamp cuối range, giá trị bằng số targets có `up=1` trong các targets hiện diện. Nếu query trả vector rỗng khi job hoàn toàn biến mất, Stat có thể là **No data**, không phải 0.

### 7.2. Stat có sparkline cần dữ liệu lịch sử

Dùng **Stat + Range** với:

```promql
sum(up{job="node-exporter"})
```

và cho phép hiển thị sparkline/trend trong panel. Nếu Stat cấu hình **Calculation = Last**, giá trị chính là **điểm cuối trong dữ liệu Range** (theo reducer), còn sparkline lấy các điểm trước đó.

Một lựa chọn khác là **Both** nếu cần cả data Range cho trend và Instant cho current value từ chính query. **Không tự chọn Both** nếu Range + Last đã đáp ứng đúng câu hỏi: Both chạy hai requests và có thể tạo nhiều result frames cần cấu hình cẩn thận.

### 7.3. Instant snapshot không đồng nghĩa Reduce=Last

So sánh hai phương án:

| Thiết kế | Dữ liệu | Ý nghĩa "giá trị chính" |
| --- | --- | --- |
| Stat + Instant | Một evaluation time | Giá trị expression tại cuối time range |
| Stat + Range + Last | Một dãy timestamps | Giá trị **điểm cuối** của dãy Range |
| Stat + Range + Last not null | Nhiều timestamps | Giá trị hợp lệ cuối cùng, **có thể cũ** nếu data gần đây thiếu |
| Stat + Range + Max | Nhiều timestamps | **Cao nhất** trong các điểm query đã trả, không phải lúc này |
| Stat + Range + Mean | Nhiều timestamps | Trung bình các điểm query đã trả, không nhất thiết tương đương trung bình theo event |

**Cảnh báo:** `Last not null` có thể giữ lại số đẹp từ thời điểm cũ khi source đã stale hoặc target mất. Nếu panel là “hiện trạng online”, phải hiển thị **độ mới dữ liệu/No data** rõ ràng thay vì lấy điểm hợp lệ cuối mà che sự cố.

### 7.4. Gauge dùng Instant cho trạng thái hiện tại

```promql
100 *
(
  1 -
  node_memory_MemAvailable_bytes{job="node-exporter"}
  /
  node_memory_MemTotal_bytes{job="node-exporter"}
)
```

Type Instant cho Gauge hoặc Bar gauge, unit Percent (0–100), min 0/max 100. Với nhiều instances, Bar gauge có thể so từng instance; Gauge/Stat có thể cho nhiều tiles hoặc chỉ một field tùy cấu hình.

Giá trị trên đo phần **memory không còn available** theo Linux kernel, không phải toàn bộ RSS đã dùng. Không ghi panel “RAM used exactly” nếu định nghĩa khác.

### 7.5. So sánh peak và hiện tại cần hai truy vấn hoặc window function

Muốn hiển thị **CPU hiện tại** và **peak 24h**:

- Current CPU: Instant query expression CPU 5m.
- Peak sampled CPU over 24h: một Range query + Reduce=Max có thể đủ cho mục đích hiển thị.
- Nếu muốn tính peak từ historical samples **không phụ thuộc dashboard step**, cân nhắc PromQL subquery/range function với resolution rõ ràng, kiểm tra chi phí và semantics.

**Đừng cho rằng Reduce=Max luôn là peak thật chính xác.** Nó chỉ là max của **những điểm đã lấy về**, và có thể bỏ sót spike giữa hai steps khi độ phân giải thưa.

## 8. Table lịch sử: có thời gian khác với bảng hiện trạng

Một bảng lịch sử trả lời “**tại những thời điểm nào** xảy ra sự kiện?”. Nó không chỉ có một row/target.

### 8.1. Lịch sử UP/DOWN per instance

```promql
up{job="node-exporter"}
```

Chọn Range + Table (nếu query format/panel hỗ trợ theo phiên bản), hoặc **Time series format rồi chuyển thành Table panel với transformations** phù hợp. Bảng có thể gồm các cột `Time`, `job`, `instance`, `Value`, và **nhiều rows cho cùng instance**.

Đây là các samples query ở từng `step`, không phải một event log chính xác về thời điểm instance down. Nếu step 1 phút, một sự cố DOWN kéo dài 10 giây giữa hai evaluation times có thể **không được thấy** ngay cả khi Prometheus đã scrape nhiều lần.

### 8.2. Bảng một dòng cho mỗi series nhưng có nhiều phép tính lịch sử

Ví dụ muốn hiển thị min/max/last của mỗi filesystem trong 24h. Có thể chạy Range query:

```promql
100 *
node_filesystem_avail_bytes{job="node-exporter"}
/
node_filesystem_size_bytes{job="node-exporter"}
```

rồi trong Table panel dùng **Transformations → Reduce → Series to rows** chọn `Last`, `Min`, `Max`. Sản phẩm là **một row per field/series** với các cột thống kê (tùy pipeline transformations).

Nhưng kết quả Min/Max ở đây tính từ **những điểm Range query đã trả**. Nếu step quá lớn, nó có thể không phản ánh biến động nhanh. Cũng cần kiểm tra `Last` so với `Last not null` và cách null/missing data được Grafana xử lý.

### 8.3. So sánh với Instant + range aggregation

Một lựa chọn khác khi chỉ cần **một thống kê duy nhất của quá khứ** là Instant query với range function:

```promql
min_over_time(
  node_memory_MemAvailable_bytes{job="node-exporter"}[24h]
)
```

Điều này tính **giá trị thấp nhất của raw samples trong 24h tính tới evaluation time**; bảng chỉ có một value per series. Còn Range + Reduce=Min trên `node_memory_MemAvailable_bytes` lấy min của các **evaluation points được Grafana trả về**, có thể khác nếu step thưa.

**Chốt nghĩa vụ thiết kế:** Bảng “low watermark 24h” có thể dùng Instant + `min_over_time[24h]` để định nghĩa chính xác cửa sổ; bảng “mỗi giờ memory ra sao” cần Range và timestamps.

## 9. Cửa sổ `rate` khác `step`, `$__interval` và `$__rate_interval`

Đây là nguồn sai lệch phổ biến nhất khi chuyển một panel từ Instant sang Range.

### 9.1. Bốn tham số thời gian cần tách riêng

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `scrape_interval` | 15s | Nhịp Prometheus thu samples từ targets |
| `[5m]`/`$__rate_interval` | 5m hoặc macro | Cửa sổ samples dùng để tính mỗi `rate` |
| `step`/`$__interval` | 30s hoặc 1m | Khoảng giữa hai **evaluation timestamps** của Range query |
| Dashboard time range | Last 6h | Khoảng thời gian Grafana yêu cầu hiển thị |
| Refresh interval | 10s | Chu kỳ Grafana gọi query lại, **không thay scrape** |
| Rule evaluation interval | 30s | Nhịp Prometheus đánh giá recording/alert rules, không phải query step Grafana |

Một panel **Range 6h/step=1m** với `rate(counter[5m])` có khoảng 361 timestamps đánh giá, mỗi điểm đọc một cửa sổ năm phút. **Không được coi 361 điểm là 361 lượt scrape.**

### 9.2. `$__interval` và `$__rate_interval` khác nhau

Theo tài liệu Grafana Prometheus datasource, macro `$__interval` phụ thuộc **time range và độ rộng/độ phân giải panel**. Nó dùng để chọn query step/một số loại bucket/range có tính tương tác theo mức zoom, nhưng có thể **quá ngắn để dùng trực tiếp với `rate`**.

`$__rate_interval` được thiết kế cho `rate`/`increase` và có công thức hiện hành:

```text
max($__interval + scrape_interval, 4 * scrape_interval)
```

Trong Grafana, `scrape_interval` cho công thức thường lấy từ **Min step của query nếu có**, nếu không lấy từ **Scrape interval của data source**.

Ví dụ scrape 15s và `$__interval=30s`:

```text
max(30s + 15s, 4*15s) = max(45s, 60s) = 60s
```

Vậy macro có thể thay bằng `1m` (ví dụ). Nếu thực tế scrape 60s nhưng Grafana data source đang đặt 15s, macro có thể chọn cửa sổ quá ngắn, làm `rate` không đủ samples/ra No data.

### 9.3. Sử dụng macro trong Grafana

```promql
sum by (service) (
  rate(http_requests_total{
    service=~"$service"
  }[$__rate_interval])
)
```

Khi chuyển sang **Prometheus recording rule/alerting rule**, phải dùng range literal đã thiết kế, ví dụ `[5m]` hoặc nhiều cửa sổ theo SLO, không copy nguyên macro `$__rate_interval` vì nó **không phải cú pháp PromQL server hiểu**.

### 9.4. Step thưa có thể che sự cố

Giả sử `scrape_interval=15s`, Grafana Last 7d tự chọn step 10m. Một incident kéo dài 2 phút có thể không xuất hiện trong biểu đồ `up` khi tất cả evaluation times rơi ngoài thời gian sự cố. Tăng Min step càng làm ít điểm hơn; đó là đánh đổi giữa chi phí và khả năng quan sát sự kiện ngắn.

Để tìm một incident ngắn, thu hẹp dashboard time range và giảm step phù hợp; hoặc dùng metric/alert/recording rules ghi trạng thái/sự kiện có retention thích hợp.

### 9.5. Căn chỉnh bước có thể dịch thời gian hiển thị

Grafana có thể **align** start/end theo interval/step để cache kết quả ổn định, dẫn đến khác biệt nhỏ ở điểm phải hoặc mốc bắt đầu so với timestamps thô đã chọn. Khi so Instant và Range last point, phải kiểm tra **evaluation timestamps thật** trên Query inspector/API, đừng đòi hai kết quả tuyệt đối giống nếu timestamps khác nhau vài giây hoặc cửa sổ `rate` đã trượt.

## 10. Time range, refresh, override và timestamp khi điều tra sự cố

### 10.1. Instant là giá trị tại **cuối khoảng đang chọn**

Nếu dashboard Time picker là **Last 1h**, Type Instant đánh giá biểu thức tại mốc cuối (thường gần “now”). Nhưng nếu người dùng chọn khoảng cố định **hôm qua 10:00–11:00 UTC**, Instant là snapshot tại **11:00 hôm qua**, không phải “hiện tại”.

Vì thế panel ghi “Current CPU” có thể gây hiểu nhầm khi dashboard đã pin vào lịch sử incident. Nên ghi description “giá trị tại cuối khoảng được chọn” hoặc sử dụng nhãn thời gian/tooltip rõ ràng.

### 10.2. Relative time và time shift theo panel

Grafana có các tùy chọn time range của panel như **Relative time** và **Time shift** (tùy context/time picker). Một panel có thể ghi `Last 24h` riêng dù dashboard chung đang `Last 6h`, hoặc dùng time shift để so với hôm qua/tuần trước.

Ví dụ khi xem tốc độ request:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[$__rate_interval])
)
```

Nếu hai panels có time overrides khác nhau, chúng có thể khác giá trị dù cùng PromQL text và cùng đơn vị. Khi đối chứng, cần ghi **khoảng start/end thực tế** của từng panel từ Query inspector.

### 10.3. Auto refresh không tăng độ phân giải scrape

Đặt dashboard refresh 5 giây trong khi `scrape_interval=30s` chỉ gọi Prometheus lại thường xuyên hơn; nó **không tạo thêm samples metrics**. Hầu hết các lần refresh có thể chọn cùng sample và làm tăng tải query.

Chọn refresh tương xứng với scrape interval, quy mô dashboard và nhu cầu vận hành. Không dùng refresh rất ngắn để “chữa” một exporter scrape chậm.

### 10.4. So Instant và điểm cuối Range phải khớp thời gian

Theo cùng query expression tại **cùng evaluation timestamp**, kết quả Instant và Range tại điểm cuối tương ứng sẽ khớp về mặt PromQL semantics (giả sử dữ liệu nguồn như nhau và không có khác biệt backend/timeout). Tuy nhiên Grafana có thể **align start/end theo step** và Time series không nhất thiết có sample đúng mốc mà Instant chọn.

Ví dụ:

```text
Dashboard end:       12:00:17
Range step:          60s
Range last evaluated:12:00:00  (ví dụ do step alignment)
Instant evaluated:   12:00:17
```

Nếu mới scrape lúc 12:00:15 hoặc một counter reset, hai giá trị có thể khác. **Không coi khác biệt nhỏ là lỗi Type** trước khi so timestamps và labels.

### 10.5. Vẽ dữ liệu lịch sử và `offset`

```promql
sum by (service) (
  rate(http_requests_total[5m])
)

sum by (service) (
  rate(http_requests_total[5m] offset 1w)
)
```

Vế thứ hai truy vấn tốc độ ở cùng mốc nhưng **một tuần trước**; nếu vẽ song song Range, Grafana có thể hiển thị đường tuần trước trên trục hiện tại theo kỹ thuật offset trong query. Phải giải thích trong legend rằng một series là “previous week”.

Nếu muốn so cùng giờ địa phương với hệ thống có daylight saving time, `offset 1w` là phép dịch thời gian duration, không tự hiểu lịch kinh doanh; cần xác nhận timezone và lịch vận hành.

## 11. No data, null, stale và zero trong các Type khác nhau

### 11.1. Bốn trạng thái không tương đương

| Trạng thái | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Sample bằng `0` | `up{instance="a"} 0` | Có series với giá trị 0 |
| **No data** | Selector không khớp metric/labels | Không có phần tử hợp lệ tại timestamp |
| **Stale series** | Target/metric ngừng công bố | Instant selector có thể không còn trả series |
| Query error/timeout | Backend trả HTTP error | Không nhận được kết quả hợp lệ |
| `NaN`/`Inf` | Chia cho mẫu số zero | Có sample đặc biệt, không tự bằng zero |

**Không tự chuyển No data thành zero trong dashboard** nếu zero mang nghĩa “đã quan sát không có lỗi/không có traffic”. Khi mất scrape hoặc target discovery, một Stat `Last not null` có thể giữ giá trị cũ làm dashboard trông bình thường.

### 11.2. `up=0` khác `absent(up)`

```promql
up{job="checkout"} == 0

absent(up{job="checkout"})
```

Biểu thức đầu trả những target đang được biết nhưng **scrape thất bại**. Biểu thức sau trả tín hiệu khi **không còn bất kỳ series `up` nào cho selector**. Nếu job có ba replicas mà một replica biến mất còn hai replicas UP, cả hai biểu thức có thể không chỉ ra thiếu replica. Cần đối chiếu desired inventory.

Với Instant Table dùng `up==0`, một kết quả rỗng là “không thấy target DOWN đang hiện diện”, **không thể tự kết luận mọi target mong đợi đều còn đó**.

### 11.3. Cửa sổ `rate` không đủ samples

```promql
rate(http_requests_total[15s])
```

trên hệ scrape mỗi 30s có thể luôn thiếu hai samples, trả vector rỗng. Với Range query, có thể thấy các gaps; với Instant, Stat có thể báo No data. Điều chỉnh scrape interval **đúng thực tế** trong datasource và dùng `$__rate_interval` hoặc một range literal đủ dài, không cho rằng Type Range tự tăng số samples.

Kiểm tra:

```promql
count_over_time(http_requests_total[5m])

resets(http_requests_total[1h])
```

`count_over_time` đếm số **samples** trong cửa sổ chứ không phải HTTP requests. `resets` giúp hiểu Counter có restart; phải tính `rate` trên từng series trước khi `sum`.

### 11.4. Các reducer có thể che missing data

Giả sử một host cuối cùng có CPU=45% lúc 10:00 rồi mất metrics, dashboard xem 10:00–11:00.

- **Instant tại 11:00:** host có thể không còn series, dẫn tới No data.
- **Range với Reduce=Last not null:** có thể vẫn hiển thị 45% từ 10:00.
- **Range với Reduce=Max:** giữ peak cũ nếu có dữ liệu, không khẳng định host còn online.
- **Range với Reduce=Last:** phụ thuộc series frame/null handling; phải kiểm tra cách Grafana chọn điểm cuối và khi series không có điểm gần end.

Cho bảng **hiện trạng**, ưu tiên Instant và thêm panel về scrape health. Cho bảng **thống kê lịch sử**, dùng Range+Reduce nhưng ghi rõ cửa sổ và cách xử lý missing data.

### 11.5. `irate` khác `rate` trong dashboard

```promql
rate(http_requests_total[$__rate_interval])

irate(http_requests_total[$__rate_interval])
```

`rate` dùng các samples trong cửa sổ để ước tính tốc độ trung bình. `irate` dùng **hai samples cuối** nên nhạy với burst. Range query với `irate` và step thưa dễ bỏ lỡ đỉnh, đặc biệt khi nhiều spikes xảy ra giữa evaluation times.

Khi làm alerts, `rate` thường ổn định hơn `irate`; việc thêm `irate` vào một dashboard không tự chứng minh số liệu tốt hơn.

## 12. Dashboard variables, legend và nhãn: khác biệt từ query sau nội suy

### 12.1. Query với lựa chọn service

Ví dụ dashboard có biến `service` chọn một hay nhiều dịch vụ:

```promql
sum by (cluster,service) (
  rate(http_requests_total{
    cluster="prod-a",
    service=~"$service"
  }[$__rate_interval])
)
```

Với multi-value/All, Grafana thường nội suy biến thành **regex alternation** (ví dụ `checkout|cart`). Vì vậy matcher `=~` phù hợp; nếu dùng `=` với chuỗi regex, có thể không match gì.

`$service` là biến **Grafana**, không phải biến trong Prometheus rule engine. Khi debug, xem Query inspector để biết `$service` thực tế đã biến thành giá trị nào, tránh tưởng Grafana đang gửi literal `$service`.

### 12.2. `$__range`, `$__range_s` và dashboard duration

Các macro:
- `$__range`: tổng thời lượng dashboard range, ví dụ `6h`.
- `$__range_s`: số giây của range.
- `$__interval`: bước thời gian do Grafana chọn, thường ảnh hưởng query step.
- `$__rate_interval`: cửa sổ cho `rate`/`increase`, có tính scrape interval.

Ví dụ một Instant query muốn biết mức tăng Counter trên **toàn khoảng dashboard**:

```promql
sum by (service) (
  increase(http_requests_total{
    service="checkout"
  }[$__range])
)
```

Chọn **Type Instant + Table/Stat** nếu muốn một con số “ước tính số requests tăng trong toàn dashboard range”. `increase` dùng extrapolation và Counter reset handling; giá trị có thể không nguyên. Đây không phải Range query chỉ vì dùng macro `$__range`.

Nếu chuyển biểu thức này sang Range và vẫn dùng `$__range`, mỗi step tính `increase` trên một khoảng dài bằng **toàn bộ dashboard range** lùi từ step đó, dễ tạo “rolling range” khó đọc và tốn tài nguyên. Chọn Type đúng theo ý nghĩa đầu ra.

### 12.3. Custom legend phải khớp output labels

Ví dụ:

```promql
sum by (cluster,service) (
  rate(http_requests_total[$__rate_interval])
)
```

Legend Custom `{{cluster}} / {{service}}` sẽ phân biệt services giữa clusters. Nếu dùng `{{instance}}` nhưng `instance` đã bị `sum by` bỏ, legend có thể trống hoặc lặp.

**Đừng chỉnh legend để che thiếu nhãn định danh.** Nếu hai nguồn khác cluster đã bị gộp nhầm do `sum by(service)`, chỉ sửa legend không thể khôi phục series đã aggregate. Đổi PromQL grouping đúng.

### 12.4. Nhãn động gây cardinality rất cao

Metric labels như `request_id`, `trace_id`, `user_id`, raw URL chứa ID cá nhân có thể làm số series tăng mạnh. Nếu một panel Range query hàng triệu series × hàng nghìn points, cả Prometheus lẫn Grafana có thể quá tải.

Giữ labels ổn định, lọc sớm `cluster`/`namespace`/`service`, aggregation bằng `sum by(...)` theo chiều cần xem. Khi cần drill-down một request, dùng logs/traces/exemplars thay vì đưa trace ID vào metric labels.

## 13. Transformations và Format: khi nào dùng Table thật sự?

Grafana có **Format** trong Prometheus query editor và có **Transformations** sau khi nhận dữ liệu. Chúng giải quyết hai lớp khác nhau.

### 13.1. Format=Table không tương đương Transformations

- **Format=Table** quyết định Grafana diễn giải response của Prometheus thành dữ liệu bảng (theo query editor, áp dụng cho Table panel).
- **Transformations** làm việc **sau** khi query trả về, chẳng hạn `Reduce`, `Organize fields`, `Labels to fields`, `Join by field`.
- **Visualization=Table** là cách hiển thị cuối.

Một Table snapshot đơn giản thường không cần nhiều transformations: **Instant + Table** đã đủ.

### 13.2. Reduce Series to rows trên Range data

Muốn bảng “max CPU mỗi host trong sáu giờ” từ nhiều Range series:

```promql
100 *
(
  1 -
  avg by (cluster,instance) (
    rate(node_cpu_seconds_total{
      mode="idle"
    }[$__rate_interval])
  )
)
```

Chọn Type **Range**, sau đó vào Table panel, dùng Transformations → **Reduce** → **Series to rows** (tên/giao diện phụ thuộc Grafana version) và các calculations `Last`, `Max`, `Mean`.

Kết quả có thể là một hàng per series với cột thời gian đã được lược bỏ, và các cột thống kê. Chú thích rõ **“Max của các điểm đã được trả về”**, không gọi nó là max liên tục của mọi measurements nếu query step thưa.

### 13.3. Labels to fields giúp đọc nhãn bằng cột

Với Instant Table `up`, Grafana thường có dữ liệu labels. Nếu query Format/transform mặc định gom labels thành một ô không mong muốn, có thể dùng **Labels to fields** để tách `job`, `instance`, `cluster` thành cột; sau đó **Organize fields** để đổi tên/thứ tự/ẩn các trường không cần.

Nếu biến Grafana hiện dùng label `namespace` còn panel đang group theo `kubernetes_namespace`, transformations không thể đoán đây là cùng một nhãn; cần sửa query/nguồn.

### 13.4. Join data frames phải có khóa

Khi kết hợp hai Instant queries trong một bảng:

```promql
node_memory_MemTotal_bytes{job="node-exporter"}

node_memory_MemAvailable_bytes{job="node-exporter"}
```

Có thể dùng transformation **Join by field** theo khóa identity phù hợp (ví dụ `instance` cùng `cluster` khi các fields có cấu trúc phù hợp), hoặc viết một **biểu thức PromQL duy nhất**:

```promql
100 * node_memory_MemAvailable_bytes
/
node_memory_MemTotal_bytes
```

Lựa chọn phép chia PromQL thường đơn giản hơn khi labels của hai metrics đã match. Nếu joins theo `instance` trên nhiều clusters, có thể nhân nhầm rows; kiểm tra uniqueness trước khi dùng Join.

### 13.5. Table nhiều dòng theo thời gian không nhất thiết cần Reduce

Nếu câu hỏi là “mỗi phút `up` thay đổi thế nào?”, giữ Type Range và **Time field**, không Reduce thành Last rồi mất toàn bộ lịch sử. Đó là lý do phải chốt **đơn vị một hàng** trước khi cấu hình:
- Một hàng/mỗi **target hiện tại** → Instant.
- Một hàng/mỗi **target × timestamp** → Range, giữ Time.
- Một hàng/mỗi **target với thống kê lịch sử** → Range+Reduce hoặc Instant+range function.

## 14. Heatmap, histogram và exemplars

### 14.1. Heatmap giải quyết câu hỏi khác với p95 Time series

**Time series p95** trả một quantile ước lượng ở mỗi evaluation time, ví dụ `0.5s`. **Heatmap histogram** hiển thị **mật độ số quan sát trong các bucket độ trễ theo thời gian**. Cả hai cần **Range** nếu muốn xem tiến trình.

Với classic histogram metric `http_request_duration_seconds_bucket`:

```promql
sum by (le) (
  rate(http_request_duration_seconds_bucket{
    service="checkout"
  }[$__rate_interval])
)
```

Khi chọn **Format=Heatmap**, Grafana Prometheus query editor có cơ chế xử lý histogram: **đổi buckets cộng dồn thành buckets độc lập** và sắp theo `le`. Panel Heatmap hiển thị màu theo mật độ ở các buckets/time slices. Phải kiểm tra với phiên bản Grafana/backend vì schema/supported samples có thể khác.

### 14.2. Tránh cộng nhầm cumulative buckets

Classic `*_bucket{le="0.5"}` đã bao gồm mọi observation ≤0,5s. `*_bucket{le="1.0"}` bao gồm cả observations ≤0,5s, không phải chỉ khoảng (0,5,1]. Nếu đổ thẳng các giá trị bucket tích lũy vào heatmap mà không chuyển sang non-cumulative, màu sắc có thể bị lệch và làm sai phân bố.

**Format=Heatmap** được thiết kế để hỗ trợ trường hợp này. Đừng vừa tự tính chênh bucket tùy tiện, vừa dùng formatter có bước chuyển cumulative sang non-cumulative, vì sẽ chuyển đổi hai lần.

### 14.3. Native histogram khác classic

Native histogram chứa bucket layout trong **sample histogram**, không phải các float series tách bởi label `le`. Việc query/hiển thị native histogram phụ thuộc phiên bản Prometheus/Grafana/backend và cách xử lý sample type. **Không** giả định một query Format=Heatmap cho classic histogram có thể dùng y nguyên với native histogram.

Nếu đang gặp vấn đề, trước tiên xác định input là `*_bucket` classic hay native sample metric, xem docs phiên bản datasource, rồi kiểm tra API raw response.

### 14.4. Exemplars thường cần Type Range

Grafana có thể overlay exemplars trên đồ thị khi instrumentation/Prometheus exemplar storage/tracing backend hỗ trợ. **Tài liệu Grafana xác nhận exemplars không hiển thị với Instant query type**. Nếu panel đang Type Instant và không thấy marker exemplar, điều đó có thể là giới hạn kiểu query, không phải lỗi trace ID.

Để drill down một spike, dùng Range Time series/Heatmap theo hỗ trợ, bật Exemplars, đảm bảo Prometheus `query_exemplars` và liên kết Tempo/Jaeger đã được cấu hình.

## 15. Chi phí query, cardinality và sử dụng `Both` có chủ đích

### 15.1. Ước lượng số điểm của Range query

Với khoảng **6 giờ = 21.600 giây**, `step=30s`, có xấp xỉ:

```text
21600 / 30 + 1 = 721 evaluation timestamps
```

Nếu mỗi timestamp có 300 series, số giá trị trả về có thể ở mức **721 × 300 = 216.300** (trước các ngoại lệ về staleness, labels, missing data). Đây là số points gần đúng, không phải chính xác mọi lần query.

Instant cùng selector có khoảng **300 phần tử** tại một timestamp, có thể rẻ hơn rất nhiều nếu chỉ cần snapshot.

### 15.2. `Both` làm thêm request không cần thiết khi chỉ vẽ chart

Với Time series chỉ dùng Range, Type Both thường làm **một Instant request dư**. Với Table snapshot chỉ cần Instant, Both tạo Range query dư. Trên dashboard có 50 panels, các requests thừa có thể ảnh hưởng đáng kể khi refresh liên tục.

**Chọn Both** khi:
- Cùng panel thực sự cần **current snapshot** và **trend**.
- Bạn đã kiểm tra data frames, reducer và semantics; không vô tình hiển thị duplicate fields.
- Query cost vẫn chấp nhận được.

Không dùng Both chỉ vì là default.

### 15.3. Giảm tải bằng nhãn và aggregation hợp lý

```promql
sum by (service) (
  rate(
    http_requests_total{
      cluster="prod-a",
      namespace="payments"
    }[$__rate_interval]
  )
)
```

thường nhẹ hơn một query trả mọi instance/route/status của nhiều clusters để Grafana tự gộp sau đó. Aggregation trong PromQL giúp server xử lý và giảm số output series, nhưng không chữa source cardinality quá cao nếu mỗi labelset đã phát sinh hàng triệu series.

### 15.4. Min step và maxDataPoints

Tăng `Min step` giúp bớt evaluation points ở panel overview dài ngày, nhưng **giảm khả năng thấy spikes ngắn**. `maxDataPoints`/độ rộng panel cũng ảnh hưởng step được Grafana tính. Không tăng Min step vô hạn chỉ để hết timeout; trước hết lọc labels, giảm cardinality và cân nhắc recording rules.

### 15.5. Recording rules cho các truy vấn lặp lại

Nếu nhiều panels liên tục chạy:

```promql
sum by (cluster,service) (
  rate(http_requests_total[5m])
)
```

có thể cân nhắc recording rule lưu:

```yaml
groups:
  - name: service-rates
    interval: 30s
    rules:
      - record: cluster_service:http_requests:rate5m
        expr: |
          sum by (cluster,service) (
            rate(http_requests_total[5m])
          )
```

Rồi Grafana query tên recording rule với **Instant hoặc Range tùy panel**, không phải vì dữ liệu recording sẵn theo thời gian mà nhất thiết chọn Range. Recording rules là time series mới được đánh giá theo interval cố định và tăng số series lưu, nên phải review cost/cardinality/units.

### 15.6. Query timeout khác No data

Nếu Grafana báo timeout, query error hoặc “too many data points”, không phải Prometheus đã trả zero. Hãy xem Query inspector, thu hẹp time range/labels, tăng step hợp lý, kiểm tra datasource/auth/limits và Query stats. **Không chuyển HTTP error thành số 0 trong Stat panel**.

## 16. Thiết kế một dashboard Prometheus: chọn Type theo từng panel

Giả sử đội vận hành dịch vụ `checkout` có Prometheus scrape ứng dụng, Node Exporter và một tập HTTP metrics. Dashboard cần trả lời cả hiện trạng lẫn xu hướng.

### 16.1. Bảng thiết kế sáu panel điển hình

| Panel | Câu hỏi | PromQL chính | Type | Visualization |
| --- | --- | --- | --- | --- |
| A. Targets DOWN | Target nào đang scrape fail? | `up{job="checkout"}==0` | Instant | Table |
| B. Requests/s | Traffic 6 giờ đã biến động thế nào? | `sum by(service)(rate(http_requests_total[$__rate_interval]))` | Range | Time series |
| C. Tổng targets UP | Bao nhiêu targets UP tại cuối khoảng? | `sum(up{job="checkout"})` | Instant | Stat |
| D. CPU hiện tại | Instance nào dùng CPU cao? | `rate(process_cpu_seconds_total[5m])` | Instant | Bar gauge |
| E. p95 latency 6h | Khi nào p95 tăng? | `histogram_quantile(0.95,sum by(le,service)(rate(duration_bucket[$__rate_interval])))` | Range | Time series |
| F. CPU 24h min/max/last | Mỗi instance đã dao động ra sao? | CPU utilization ratio | Range + Reduce | Table thống kê |

Mỗi panel còn cần data source, time range, unit, legend, variable scope, thresholds và missing-data policy rõ ràng.

### 16.2. Panel A: bảng target down không cần Range

```promql
up{job="checkout"} == 0
```

**Instant/Table** trả một hàng cho mỗi target hiện đang được Prometheus biết là DOWN. Nếu dùng Range và bảng gồm timestamp, một target từng DOWN 5 phút trước nhưng nay UP vẫn có thể xuất hiện trong bảng lịch sử — có thể đúng với một **incident history panel**, nhưng sai nếu tiêu đề chỉ ghi “Targets DOWN now”.

### 16.3. Panel B: Trend requests/s không dùng raw Counter

```promql
sum by (service) (
  rate(http_requests_total{
    service="checkout"
  }[$__rate_interval])
)
```

**Range/Time series**, unit requests/s. Nếu lấy raw `http_requests_total`, đường sẽ tăng tích lũy và reset về 0 sau restart; đó không phải traffic rate. Hãy dùng `rate` cho Counter và sum các rates để xử lý reset từng instance.

### 16.4. Panel C: Stat hiện tại và kiểm tra inventory

```promql
sum(up{job="checkout"})
```

**Instant/Stat**. Nếu cần số targets **đã discovery** chứ không chỉ UP:

```promql
count(up{job="checkout"})
```

Đặt hai ô Stat cạnh nhau, thêm một nguồn inventory nếu cần so số replicas mong muốn. Không lấy `sum(up)` chia desired replicas khi không xác minh service discovery đã tìm đủ targets.

### 16.5. Panel D: Bar gauge per-instance có đúng đơn vị

```promql
rate(process_cpu_seconds_total{
  job="checkout"
}[5m])
```

**Instant/Bar gauge**, legend `{{instance}}`, unit CPU cores. Một value 2,5 có thể là process dùng 2,5 CPU cores, không phải 2,5% host. Nếu cần percent, chọn mẫu số (quota/cores) thực sự phản ánh câu hỏi.

### 16.6. Panel E: p95 trend và metric type

```promql
histogram_quantile(
  0.95,
  sum by (le,service) (
    rate(http_request_duration_seconds_bucket{
      service="checkout"
    }[$__rate_interval])
  )
)
```

**Range/Time series** cho classic histogram, giữ `le` trước quantile. Unit seconds. Nếu backend xuất native histogram, phải dùng công thức tương ứng, không giả định metric tên `*_bucket` còn tồn tại.

### 16.7. Panel F: Table từ Range cần nói rõ reducer

Dùng CPU utilization Range query như mục 11, giảm thành một hàng per instance với `Last`/`Min`/`Max` qua Transformations. Đặt tên cột:
- CPU at last available point (%)
- Min of returned points (%)
- Max of returned points (%)

Không gọi “current” cho `Last not null` khi backend có thể mất metrics trong nửa giờ gần nhất. Có thể thêm cột sample freshness từ một Instant query hoặc panel riêng.

### 16.8. Kết luận thiết kế

**Đơn vị và phạm vi series không thay đổi chỉ vì Type đổi**, nhưng output frame, mốc đánh giá và số points thay đổi. Người review phải biết tại sao mỗi panel dùng Instant/Range và vì sao không chọn Both mặc định.

## 17. Lab tự thực hành: một PromQL dưới Instant và Range

Lab không yêu cầu thay đổi cấu hình hay tạo exporter. Chỉ cần Grafana có Prometheus data source hoạt động hoặc có thể dùng Prometheus expression browser và API. Nếu Prometheus chưa có target nào, dùng các biểu thức `vector()` bên dưới để kiểm tra hành vi hai Type.

### 17.1. Bước 1 — Đọc một hằng số

Chạy:

```promql
vector(5)
```

**Type=Instant:**
- Một instant vector có một phần tử nhãn rỗng, value 5 tại cuối range.
- Table có một row; Stat có thể hiện số 5.

**Type=Range:**
- Mỗi evaluation step tạo sample value 5.
- Time series vẽ một đường hằng ở y=5 trải hết time range.
- Đây là dữ liệu **tính toán bởi query**, không phải samples do exporter đã scrape vào TSDB.

**Tự hỏi:** Cùng một câu PromQL, tại sao kết quả một lần là bảng một giá trị, lần kia là một chuỗi? Trả lời: Type quyết định **số timestamps đánh giá**, không thay đổi phép `vector(5)`.

### 17.2. Bước 2 — Kiểm chứng timestamps với `vector(time())`

```promql
vector(time())
```

**Instant:** giá trị là Unix timestamp (seconds) tại evaluation time, chỉ một điểm.

**Range:** mỗi step có một Unix timestamp value khác nhau, tạo đường tăng tuyến tính theo thời gian; timestamp X-axis và giá trị sample seconds có mối quan hệ trực tiếp. Để dễ đọc, có thể dùng Table và để hai cột Time/Value, không gắn đơn vị “requests/s”.

Lưu ý: `time()` là scalar; `vector(time())` biến nó thành instant vector. Không cần backend scrape metric thật để tạo dữ liệu này.

### 17.3. Bước 3 — Kiểm tra `up` thật nếu có targets

Chạy:

```promql
up

count by (job) (up)

sum by (job) (up)

sum by (job) (up == bool 0)
```

Với **Instant/Table**, có thể thấy snapshot `up` theo từng job/instance; `count` trả số targets có series; `sum(up)` trả số UP; `sum(up==bool 0)` trả số DOWN trong số targets hiện diện.

Với **Range/Time series**, các phép aggregation tương tự tạo lịch sử số targets theo từng evaluation step.

Nếu hệ thống không có `up` hoặc không scrape được nguồn, không chỉnh sửa cấu hình production chỉ để làm lab; quay lại bước vector hoặc dùng môi trường lab được phép.

### 17.4. Bước 4 — Phân biệt một cửa sổ năm phút với Type Range

```promql
avg_over_time(up[5m])
```

Thử ở **Instant/Table**: mỗi target có một giá trị **trung bình các sample `up` trong 5 phút trước evaluation time**. Nó không mặc nhiên là availability SLI của người dùng.

Thử ở **Range/Time series**: một giá trị trung bình 5 phút **tại mỗi step**, cho biết trung bình scrape health theo cửa sổ lăn. Không có sự thay đổi về ý nghĩa của `[5m]`, chỉ là biểu thức được tính lặp.

**Câu hỏi:** “Khoảng 5 phút” có thay đổi thành “6 giờ” khi dashboard chọn Last 6h không? Không. Last 6h là khoảng timestamps của query; `[5m]` vẫn là cửa sổ của mỗi evaluation step.

### 17.5. Bước 5 — Nếu có Counter thật, thử `rate`

Ví dụ metric thường gặp:

```promql
process_cpu_seconds_total

rate(process_cpu_seconds_total[5m])

rate(process_cpu_seconds_total[$__rate_interval])
```

Biểu thức cuối chỉ chạy trong **Grafana sau khi nội suy macro**. Nếu dùng Prometheus expression browser, thay `$__rate_interval` bằng range literal như `[5m]`.

Ở Instant, `rate` cho một **ước lượng CPU cores tại timestamp cuối**, dựa trên cửa sổ năm phút. Ở Range, nó cho **lịch sử CPU cores** tại các step. Nếu Counter không có hoặc thiếu ít nhất hai samples, `rate` có thể trả rỗng; đừng gọi đó là CPU 0.

### 17.6. Bước 6 — So Range last point với Instant

Chọn một biểu thức ổn định như:

```promql
count(up)
```

Trong Grafana:
1. Tạo panel A, Type Instant, Format Table hoặc Stat.
2. Tạo panel B, Type Range, Format Time series.
3. Đặt cùng datasource, dashboard time range và label scope.
4. Mở Query inspector, ghi timestamp của Instant và **last evaluated timestamp** của Range.
5. Nếu chúng trùng nhau, đối chiếu values. Nếu khác, kiểm tra step alignment và sự kiện scrape ở khoảng giữa.

**Kết quả kỳ vọng:** Cùng expression tại cùng timestamp và cùng dữ liệu sẽ cho cùng aggregate value. Sự khác biệt giữa các bước query có thể đến từ chọn timestamp khác, không phải “Grafana Instant tính toán sai”.

### 17.7. Bước 7 — Gọi API trực tiếp để kiểm chứng hình dạng

Instant:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(5)' \
  --data-urlencode 'time=2026-12-06T00:00:00Z'
```

Range:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=vector(5)' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:03:00Z' \
  --data-urlencode 'step=1m'
```

Thay URL/time theo môi trường. **Dự kiến:** Instant `resultType=vector` với một value; Range `resultType=matrix` với bốn timestamps (00:00, 00:01, 00:02, 00:03) khi API xử lý đủ khoảng. Lab không chạy lệnh tự động; người học tự thực hiện trong môi trường được phép.

### 17.8. Bước 8 — Thử lỗi Type/Format có chủ đích

- Đổi panel Time series từ Range sang Instant. Quan sát một điểm/không còn trend; nếu phiên bản Grafana báo không đủ dữ liệu, đọc panel message.
- Đổi Table snapshot từ Instant sang Range. Quan sát Time field và nhiều rows nếu format/transformations cho phép.
- Đổi Stat từ Instant sang Range rồi chọn reducer **Max**. Giá trị hiện tại có thay đổi? Nếu có, đó là peak trong dữ liệu Range, không phải snapshot.
- Chọn Both và xem Query inspector: có thêm cả query/request Instant và Range không?
- Đặt Min step quá lớn rồi thử zoom vào spike; ghi nhận điểm bị bỏ hoặc lùi thời gian.

### 17.9. Tiêu chí lab PASS

| Bước | Điều kiện đạt |
| --- | --- |
| Instant `vector(5)` | Một giá trị 5, không có lịch sử |
| Range `vector(5)` | Nhiều điểm bằng 5 trên trục thời gian |
| Instant `vector(time())` | Một số timestamp |
| Range `vector(time())` | Các giá trị thay đổi theo evaluation timestamps |
| Instant `up` khi có | Một sample per target ở thời điểm đánh giá |
| Range `up` khi có | Nhiều samples/target theo step |
| Instant vs Range last | Giống nhau khi evaluation timestamp và dữ liệu trùng |
| Query inspector | Thấy rõ Type, start/end/step/time và query đã nội suy |
| Reducer | Có thể giải thích Last/Max/Mean lấy từ những points nào |
| No data | Không bị mặc định biến thành sample 0 |

Nếu thiếu Prometheus datasource hoặc không có quyền truy cập Query inspector, ghi **INSUFFICIENT_DATA** cho bước phụ thuộc hạ tầng; không tự tuyên bố toàn bộ lab đã PASS.

## 18. Bài tập tình huống có đáp án

### Bài 1 — Bảng trạng thái hiện tại

Team cần bảng các Pod đang có `up=0` ngay tại cuối time range. Chọn Type nào?

**Đáp án:** **Instant + Table** với `up{job="checkout"}==0` và Format=Table. Dùng Range chỉ khi mục tiêu là lịch sử trạng thái. Lưu ý một Pod đã bị gỡ khỏi discovery có thể không còn `up`, nên phải so inventory nếu cần coverage.

### Bài 2 — Đường CPU trong sáu giờ

Một panel Time series sử dụng Type=Instant, query `rate(process_cpu_seconds_total[5m])`. Vì sao không thấy đồ thị đầy đủ?

**Đáp án:** Instant chỉ đánh giá một timestamp nên không có chuỗi lịch sử để vẽ. Chọn **Range + Time series**. `[5m]` chỉ là cửa sổ rate; nó không tự yêu cầu lịch sử sáu giờ.

### Bài 3 — “Instant” nhưng `rate[5m]` vẫn có kết quả

Người học nói "Instant query không được dùng `[5m]` vì đó là query Range". Đúng không?

**Đáp án:** **Sai.** `rate(counter[5m])` dùng **range vector input** rồi trả instant vector. Type Instant đánh giá biểu thức ấy một lần tại timestamp cuối. Type Range đánh giá biểu thức ấy nhiều lần ở các timestamps.

### Bài 4 — Table có 500 hàng cùng một target

Một bảng `up` sau khi chuyển Type Instant → Range có rất nhiều rows cho cùng `instance`.

**Đáp án:** Type Range tạo nhiều evaluation timestamps. Nếu muốn bảng hiện trạng, đổi về Instant. Nếu muốn lịch sử, giữ Range và hiển thị cột Time; nếu muốn một row/instance với Last/Min/Max, dùng Reduce/transformations có chủ đích.

### Bài 5 — Top 5 biến thành 18 series

Query:

```promql
topk(5, rate(process_cpu_seconds_total[5m]))
```

trong Range Time series hiển thị 18 labels khác nhau qua một ngày.

**Đáp án:** `topk(5)` chạy lại ở mỗi step, nên các instance lọt top 5 có thể đổi. Có thể có nhiều hơn 5 **series khác nhau trong toàn khoảng**, dù mỗi step chọn tối đa 5. Muốn top 5 **hiện tại**, dùng Instant Table.

### Bài 6 — Stat Last not null khi target biến mất

CPU host không còn được scrape 30 phút, nhưng Stat dùng Range+Last not null vẫn hiển thị 45%.

**Đáp án:** Reducer chọn giá trị hợp lệ cuối cùng trong dữ liệu range, có thể rất cũ. Nếu mục tiêu hiện trạng, cân nhắc Instant query và cảnh báo stale/No data, hoặc hiển thị sample freshness. Không đọc 45% là CPU hiện tại khi nguồn đã mất.

### Bài 7 — Stat peak vs hiện tại

Một Stat dùng Range+Max trong 24h hiển thị 99%, Instant cùng query hiển thị 40%. Có mâu thuẫn không?

**Đáp án:** Không. Range+Max là **đỉnh trong các points đã query**, còn Instant là **giá trị tại timestamp cuối**. Hai panel đo hai đại lượng khác nhau; titles phải phân biệt “Peak last 24h” và “Current”.

### Bài 8 — Khi nào chọn Both?

Một dashboard có 60 panels Time series, tất cả dùng Type Both nhưng chỉ vẽ lịch sử.

**Đáp án:** Chuyển mỗi panel chỉ cần lịch sử sang **Range**; Both thực hiện thêm Instant request không cần. Dùng Both khi cùng một query cần snapshot + trend và đã kiểm tra data frames/chi phí.

### Bài 9 — Format và Type bị nhầm

Một người đặt **Format=Table** và nghĩ Grafana chắc chắn gửi Instant query.

**Đáp án:** Sai. **Format** quyết định cách biểu diễn, **Type** quyết định Instant/Range/Both. Phải kiểm tra cả hai trong query editor và request thật trong Query inspector.

### Bài 10 — Cửa sổ 5m và dashboard 24h

`rate(counter[5m])` trên dashboard Last 24h có nghĩa “tính requests trong cả 24h” không?

**Đáp án:** Không. Với Range query, mỗi điểm là **tốc độ dựa trên cửa sổ 5 phút lùi từ timestamp tương ứng**. Dashboard Last 24h chỉ quyết định khoảng evaluation timestamps. Muốn mức tăng toàn khoảng trong một bảng, có thể dùng Instant + `increase(counter[$__range])` khi định nghĩa phù hợp.

### Bài 11 — Query step 10m che outage 2 phút

Grafana Range query `up` nhìn liên tục 7 ngày với step 10 phút, không thấy target DOWN 2 phút.

**Đáp án:** Khoảng gián đoạn có thể nằm hoàn toàn giữa hai evaluation timestamps. Thu hẹp time range và giảm step phù hợp để điều tra; hoặc dùng alert/recording metric/historical event logs riêng. Không thể tái tạo mọi sự kiện ngắn từ các điểm đã query thưa.

### Bài 12 — Macro rate khi scrape 60s

Scrape mỗi 60s nhưng Grafana datasource Scrape interval đặt 15s. `rate(metric[$__rate_interval])` thỉnh thoảng No data.

**Đáp án:** `$__rate_interval` dựa trên scrape interval cấu hình ở Grafana/Min step; nếu đặt quá thấp, cửa sổ có thể không đủ samples. Sửa Scrape interval đúng với Prometheus hoặc Min step per query phù hợp; kiểm tra `count_over_time` và Query inspector.

### Bài 13 — Hai values khác nhau ở Instant và điểm cuối Range

Cùng một expression ở hai panels, Instant cho 100.7 nhưng điểm cuối Range cho 99.8.

**Đáp án:** Kiểm tra timestamps: Instant có thể đánh giá tại dashboard end, Range bị align theo step và kết thúc sớm hơn. Cũng kiểm tra datasource, biến dashboard, backend HA dedup và sample changes. Chỉ kết luận khác ngữ nghĩa khi so **cùng evaluation timestamp**.

### Bài 14 — Percent bị nhân đôi

Query trả `100*(errors/requests)` với value 2.5, panel Grafana dùng unit Percent (0.0–1.0) và hiển thị 250%.

**Đáp án:** Query đã ở thang 0–100. Đổi panel unit sang Percent (0–100) hoặc bỏ nhân 100 trong PromQL. Đây không phải lỗi Instant/Range.

### Bài 15 — Bảng empty được chuyển thành “0 errors”

Bảng Instant `http_errors_total{...}` rỗng; transformation tự fill zero.

**Đáp án:** Chưa đủ dữ liệu để nói không có lỗi. Có thể metric chưa xuất, selector sai, exporter down hoặc target stale. Kiểm tra `up`, raw Counter, metric names/labels, volume denominator và missing-data policy.

### Bài 16 — Heatmap chỉ có một cột

Heatmap histogram được đặt Type=Instant.

**Đáp án:** Instant chỉ có một evaluation timestamp, không có lịch sử phân bố. Chuyển **Range + Heatmap** và dùng histogram metrics đúng format, kiểm tra `le`/bucket schema và transformation cumulative→non-cumulative.

### Bài 17 — Grafana variable All làm query chậm

Biến `service` chọn “All”, selector `service=~"$service"` làm dashboard chậm.

**Đáp án:** Query có thể mở ra rất nhiều services/series. Xem query đã interpolate trong Query inspector, thêm cluster/namespace, giới hạn chọn hoặc tăng mức aggregation, cân nhắc recording rules. Không đổ lỗi cho Type=Range trước khi kiểm tra phạm vi và cardinality.

### Bài 18 — Table low-watermark memory

Muốn một row/instance thể hiện **memory available thấp nhất trong 24h**, không cần lịch sử từng phút. Chọn thiết kế nào?

**Đáp án:** Có thể dùng **Instant + `min_over_time(node_memory_MemAvailable_bytes[24h])`**, đặt unit bytes/MiB phù hợp, cho một sample per instance. Range + Reduce=Min cũng có thể hiển thị nhưng có nguy cơ bỏ sót giá trị giữa query steps; phải giải thích khác biệt.

### Bài 19 — Bảng max CPU Range với `Min step=1h`

Một dashboard ghi “CPU peak 24h” nhưng Range step 1h chỉ lấy 25 giá trị. Có thể bỏ lỡ spike 2 phút không?

**Đáp án:** Có. Max của các điểm đã lấy về chỉ là max **trên 25 evaluation points**, không bảo đảm peak của toàn bộ raw samples. Dùng độ phân giải tốt hơn, recording metric hoặc range/subquery function đúng ngữ nghĩa nếu cần đo peak chính xác hơn.

### Bài 20 — Ngữ nghĩa của `Both`

Người học nghĩ `Both` gộp Instant và Range thành một loại PromQL kết quả “đáng tin hơn”.

**Đáp án:** Không. Both chỉ thực hiện **hai kiểu request** để phục vụ hiển thị. Nó không thay đổi semantics của `sum`, `rate` hay `histogram_quantile`. Chọn Both khi cần cả hai dạng dữ liệu và chấp nhận chi phí.

## 19. Runbook chẩn đoán khi bảng hoặc biểu đồ sai

### 19.1. Bảng lỗi điển hình

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Time series chỉ có một điểm | Type Instant | Đổi Range, xem time range/step |
| Table có quá nhiều rows theo Time | Type Range cho bài toán snapshot | Đổi Instant hoặc Reduce đúng mục tiêu |
| Stat hiển thị số cũ khi target stale | Range + Last not null | Thử Instant, kiểm tra sample freshness và `up` |
| Stat Max lớn hơn Instant | Max lịch sử khác current | Ghi đúng tiêu đề, dùng đúng reducer |
| Hai panels cùng query khác giá trị cuối | Instant và Range khác evaluation timestamps | So Query inspector: time/start/end/step |
| `rate` No data ở nhiều zoom | `$__rate_interval` tính trên scrape interval sai | Cập nhật datasource Scrape interval/Min step |
| Khi zoom xa mất spike ngắn | Step lớn hoặc cửa sổ rate dài | Thu hẹp range, giảm step và so raw samples |
| Table target DOWN rỗng nhưng replica mất | Target bị xóa khỏi discovery, không có `up=0` | So expected inventory, `absent`, target API |
| Table topk Range có hơn k series | Top k đổi theo mỗi timestamp | Dùng Instant cho ranking hiện tại |
| Heatmap phân bố sai | Buckets tích lũy/format hoặc histogram type không khớp | Kiểm tra Format Heatmap, `le` và backend |
| Exemplars không hiện | Type Instant hoặc thiếu support | Dùng Range, kiểm tra exemplar setup |
| Grafana báo timeout | High cardinality, Range quá dày, Both requests | Lọc labels, tăng step có kiểm soát, xem Stats |
| Query literal `$__rate_interval` lỗi ở Prometheus UI | Macro chưa được Grafana interpolate | Thay bằng range literal `[5m]` khi thử trực tiếp |
| Legend lặp hoặc thiếu tên | Output không còn labels dùng trong legend | Xem `by(...)` và labelsets raw |
| Table join nhân nhiều rows | Khóa Join không unique | Dùng full identity (cluster/instance/...) hoặc một query PromQL |
| Panel báo 0 khi nguồn rỗng | Transformation/fallback zero | Inspect raw API, không coi No data là zero |
| Dashboard quá nhiều queries sau deploy | Type Both mặc định ở các panel | Đổi Range hoặc Instant theo câu hỏi |
| Refresh 5s không làm điểm mới | Scrape interval 30–60s | Chọn refresh phù hợp scrape và SLO |
| Error ratio 250% thay vì 2.5% | Unit Percent (0–1) vs PromQL `*100` | Định nghĩa ratio/percent một lần |
| Native histogram panel không hiện | Query/Format phiên bản chưa hỗ trợ sample | Kiểm tra client/backend/Grafana version |

### 19.2. Quy trình 12 bước cho on-call

1. **Ghi câu hỏi panel:** hiện tại, xu hướng, thống kê lịch sử hay phân bố?
2. **Kiểm tra visualization** và các query **Type/Format** tương ứng; đừng dựa vào mặc định.
3. **Mở Query inspector** để đọc PromQL sau nội suy variables, time range, evaluation time và step thật.
4. **Xác nhận datasource/backend:** Prometheus raw, Thanos, Mimir hay remote query có dedup khác nhau?
5. **Chạy expression Instant** trên Prometheus API ở timestamp cụ thể; xem labelsets/resultType.
6. **Chạy expression Range** trên cùng khoảng có `step` rõ; xem resultType matrix và số points.
7. **So timestamps:** Instant và Range last point có thực sự cùng evaluation time không?
8. **Phân biệt cửa sổ:** kiểm tra `scrape_interval`, `[5m]` hoặc `$__rate_interval`, `step`, refresh.
9. **Kiểm tra raw metric/samples:** `up`, `count_over_time`, type Counter/Gauge/Histogram, staleness.
10. **Kiểm tra transformations/reducer:** có lấy Last not null, Max, Mean hoặc đổi No data thành zero không?
11. **Đối chứng một tình huống:** logs, inventory, raw Counter delta, metric khác cùng unit/scope.
12. **Ghi kết luận:** sửa Type, Format, query/labels, time range/step, transformations hay datasource; kiểm tra lại sau thay đổi.

### 19.3. Mẫu phiếu debug có thể lưu vào ticket

```text
PANEL_TITLE:
BUSINESS_QUESTION:
VISUALIZATION:
PROMETHEUS_DATASOURCE:
GRAFANA_QUERY_TYPE: Instant | Range | Both
GRAFANA_QUERY_FORMAT: Time series | Table | Heatmap
PROMQL_AFTER_VARIABLE_INTERPOLATION:
DASHBOARD_START_UTC:
DASHBOARD_END_UTC:
INSTANT_EVALUATION_TIME:
RANGE_STEP:
RATE_WINDOW:
SCRAPE_INTERVAL:
SERIES_COUNT:
RESULT_TYPE: vector | matrix | scalar | error
OUTPUT_UNIT:
LABEL_IDENTITY:
REDUCE_CALCULATION:
NO_DATA_POLICY:
BASELINE_SOURCE:
OBSERVED_DISCREPANCY:
DECISION: PASS | NEEDS_FIX | INSUFFICIENT_DATA
```

**Không ghi PASS** chỉ vì chart đẹp. Cần chứng minh dữ liệu đúng Type, timestamp, đơn vị, nhãn và mục tiêu nghiệp vụ.

## 20. Checklist trước khi đưa panel vào production

- [ ] Đã xác định câu hỏi “snapshot hiện tại” hay “lịch sử/trend theo thời gian”.
- [ ] **Type=Instant** khi chỉ cần một thời điểm, không chọn Both mặc định nếu không cần.
- [ ] **Type=Range** khi cần chuỗi nhiều timestamps cho đồ thị.
- [ ] **Type=Both** chỉ khi cần cả snapshot và trend; đã kiểm tra chi phí hai requests.
- [ ] Đã chọn **Format=Table**, **Time series** hoặc **Heatmap** đúng visualization.
- [ ] Table hiện trạng không bị biến thành hàng nghìn rows bởi Range ngoài ý muốn.
- [ ] Table lịch sử còn cột Time hoặc được Reduce đúng câu hỏi.
- [ ] Stat/Gauge/Bar gauge hiện tại không vô tình lấy Max/Mean lịch sử.
- [ ] Nếu Stat dùng Last not null, đã cân nhắc nguy cơ hiển thị dữ liệu cũ.
- [ ] Giá trị Instant tại cuối time range được ghi rõ, không mặc định luôn là “now”.
- [ ] Đã xác minh `/api/v1/query` trả vector snapshot và `query_range` trả matrix lịch sử.
- [ ] Cửa sổ `rate[5m]` được phân biệt với query step và dashboard range.
- [ ] `$__rate_interval` dùng scrape interval/Min step đúng dữ liệu nguồn.
- [ ] `$__interval`/`$__range` được sử dụng đúng nghĩa, không copy nguyên sang rules Prometheus.
- [ ] Query Range step hợp lý với duration sự cố cần quan sát và chi phí backend.
- [ ] Refresh interval không nhỏ hơn quá mức cần thiết so với nhịp scrape.
- [ ] Các biến multi-value/All nội suy đúng matcher `=~` và không vô tình mở rộng phạm vi.
- [ ] Legends tham chiếu labels thực sự có sau aggregation.
- [ ] Output units là req/s, %, bytes/MiB, seconds/ms hoặc CPU cores đúng công thức.
- [ ] Histogram classic giữ `le` khi tính quantile; Heatmap không gộp nhầm cumulative buckets.
- [ ] Native histogram được kiểm tra khả năng support của Grafana/backend.
- [ ] Exemplars chỉ được kỳ vọng ở panel/query Type có hỗ trợ Range và pipeline exemplar được cấu hình.
- [ ] Đã phân biệt 0, No data, stale, NaN/Inf và query error.
- [ ] Bảng `up==0` không được dùng làm bằng chứng mọi target kỳ vọng đều có trong discovery.
- [ ] Đã kiểm tra transformations `Reduce`, `Labels to fields`, `Organize fields` và `Join`.
- [ ] Không dùng nhãn động như request/user ID gây cardinality cao.
- [ ] Đã cân nhắc recording rule nếu nhiều panels chạy cùng expensive expression.
- [ ] Query inspector được kiểm tra về time/start/end/step/query đã interpolate.
- [ ] Đã so một giá trị tính tay hoặc nguồn đối chứng độc lập cùng timestamp/scope.
- [ ] Có tài liệu panel: owner, câu hỏi, query, Type/Format, units, labels, window, missing-data policy.
- [ ] Đã thử trong trạng thái bình thường, outage/No data và khi dashboard xem thời gian lịch sử.
- [ ] Nếu chưa có dữ liệu/backend để thử, kết luận **INSUFFICIENT_DATA**, không tự báo PASS.

## 21. Tài liệu tham khảo chính thức

- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): các lựa chọn **Type Instant/Range/Both**, **Format Time series/Table/Heatmap**, Min step, Exemplars, Builder/Code và Query inspector.
- [Grafana — Configure Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): Scrape interval, query timeout, Prometheus-compatible backend và data source options.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__interval`, `$__rate_interval`, `$__range`, biến label/multi-value và cấu hình scrape interval.
- [Grafana — Prometheus troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): lỗi No data, query slow, discrepancy và giới hạn Exemplars với Instant.
- [Grafana — Time series](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/): cách dữ liệu theo timestamp được hiển thị trên biểu đồ.
- [Grafana — Table](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/): cột dữ liệu, cell options, sparkline và limits.
- [Grafana — Stat](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/stat/): reducer, current value, sparkline và display calculations.
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): Reduce, Series to rows, Labels to fields, Join by field và Organize fields.
- [Grafana — Heatmap](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/heatmap/): histogram distributions theo thời gian và buckets.
- [Grafana — Histograms and heatmaps explained](https://grafana.com/docs/grafana/latest/fundamentals/intro-histograms/): cumulative/pre-bucketed và histogram heatmap semantics.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector, range vector, staleness, lookback, timestamp evaluation và `offset`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query` và `/api/v1/query_range`, tham số time/start/end/step và vector/matrix responses.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation, comparison, vector matching và `topk`.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `avg_over_time`, `min_over_time`, `count_over_time` và `histogram_quantile`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): materialize các queries lặp để giảm tải.
- [Prometheus — Instrumentation naming practices](https://prometheus.io/docs/practices/naming/): thiết kế labels và đơn vị, tránh cardinality bùng nổ.
