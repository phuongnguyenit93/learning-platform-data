# Mẫu dữ liệu gồm thời điểm và giá trị đo

## 1. Mẫu dữ liệu (sample) là gì?

Trong Prometheus, **time series** (chuỗi thời gian) mô tả sự thay đổi của một đại lượng theo thời gian. Thành phần cơ bản nhất của chuỗi là **sample**: một quan sát có **thời điểm** (*timestamp*) và **giá trị đo** (*value*). Nhiều sample nối tiếp nhau tạo thành lịch sử đo lường của một metric với một bộ nhãn xác định.

Trong module `OBSERVABILITY_METRICS_PROMETHEUS`, hiểu cấu trúc sample là nền tảng cho mọi bước vận hành: scrape và service discovery đưa dữ liệu về Prometheus; labels xác định series; TSDB lưu samples; PromQL tính toán trên chuỗi; recording/alerting rules, Grafana và Alertmanager sử dụng kết quả để hỗ trợ quan sát và cảnh báo. Bài này thuộc chương **Mô hình dữ liệu** và tập trung giải thích chính xác hai thành phần của sample cùng các trường hợp đặc biệt trong Prometheus hiện đại.

Sau bài học, bạn có thể:

- Phân biệt **metric**, **time series** và **sample** mà không nhầm nhãn với giá trị đo.
- Đọc timestamp và value ở định dạng exposition, Prometheus HTTP API và trong bảng dữ liệu theo thời gian.
- Giải thích nguồn timestamp khi scrape, khoảng cách giữa samples và ý nghĩa khi thiếu một sample.
- Chọn cách tính PromQL phù hợp với **counter**, **gauge** và **histogram**.
- Nhận diện tác động của timestamp, labels, reset, missing data và cardinality đến truy vấn, dashboard, alerting và lưu trữ.

### 1.1. Mô hình tối giản

Với một chuỗi thời gian có định danh là tên metric cùng bộ labels, ta có thể biểu diễn lịch sử bằng:

\[
S = \bigl[(t_1, v_1), (t_2, v_2), \dots, (t_n, v_n)\bigr]
\]

Trong đó:

- **\(t_i\)** là thời điểm đo, thường được biểu diễn bằng số mili giây từ Unix epoch bên trong TSDB Prometheus.
- **\(v_i\)** là giá trị tại thời điểm đó; với chuỗi float thông thường, giá trị là số thực 64-bit. Native histogram có cấu trúc giá trị phức tạp hơn, sẽ đề cập ở phần sau.
- **Tên metric và labels** xác định *chuỗi nào* chứa sample, thay vì là hai thành phần của riêng cặp \((t_i,v_i)\).

Ví dụ một series `http_requests_total{service="checkout",instance="api-1:8080"}` có ba samples:

| Timestamp (UTC) | Giá trị counter | Ý nghĩa |
| --- | ---: | --- |
| 2026-12-06 02:00:00 | 120 | Tiến trình đã xử lý tổng cộng 120 request |
| 2026-12-06 02:00:15 | 126 | Tăng 6 request so với mẫu trước |
| 2026-12-06 02:00:30 | 135 | Tăng 9 request so với mẫu trước |

Một phép tính thủ công trên các **điểm đo này** cho tốc độ trung bình giữa mẫu đầu và cuối là `(135 - 120) / 30 = 0,5 request/giây`. Kết quả `rate()` thực tế có thể khác đôi chút bởi cách PromQL xét mẫu trong cửa sổ, bù thời gian tại biên và xử lý các lần reset counter; đây là ví dụ minh họa quan hệ giữa timestamp và value.

```text
value
 135 |                         ●  (02:00:30, 135)
 126 |            ●               (02:00:15, 126)
 120 |●                           (02:00:00, 120)
     +------------+------------+----> time (UTC)
   02:00:00    02:00:15     02:00:30
```

Một sample **không** tự mô tả đơn vị, ý nghĩa kinh doanh hay danh tính máy chủ. Các thông tin này đến từ tên metric, labels, HELP/TYPE metadata và quy ước instrumentation. Chẳng hạn `process_resident_memory_bytes` biểu diễn bytes, còn `http_request_duration_seconds` biểu diễn giây.

## 2. Timestamp: thời điểm của quan sát

### 2.1. UTC, Unix epoch và đơn vị cần phân biệt

Timestamp của Prometheus có thể xuất hiện dưới nhiều cách biểu diễn, nhưng phải cùng chỉ một thời điểm thực tế:

| Ngữ cảnh | Biểu diễn timestamp | Cách đọc |
| --- | --- | --- |
| Bảng/đồ thị cho người dùng | Thời gian đọc được, ví dụ `2026-12-06T02:00:00Z` | `Z` là UTC; Grafana có thể hiển thị theo múi giờ đã chọn |
| TSDB nội bộ Prometheus | Số nguyên milliseconds kể từ `1970-01-01T00:00:00Z` | Dùng mili giây để xác định thời điểm sample |
| Prometheus text exposition có timestamp tùy chọn | Số nguyên milliseconds kể từ Unix epoch | Timestamp có thể được exporter cung cấp; nhiều exporter bỏ trống |
| HTTP query API | Unix seconds, có thể có phần thập phân | Trường `value[0]`/`values[][0]` biểu diễn giây |

**Không được hoán đổi giây và mili giây.** Nếu một hệ thống gửi `1700000000` khi đích mong milliseconds, thời điểm sẽ bị hiểu sai khoảng 1.000 lần. Đối với text exposition, nên để Prometheus gắn thời điểm scrape nếu không có lý do rõ ràng để exporter tự đặt timestamp.

Một ví dụ chuỗi exposition hợp lệ không ghi timestamp:

```text
# HELP room_temperature_celsius Current room temperature.
# TYPE room_temperature_celsius gauge
room_temperature_celsius{room="server-a"} 23.5
```

Ở mẫu này, `23.5` là **value**, còn timestamp được Prometheus xác định khi scrape. Nếu exporter cố ý thêm timestamp theo cú pháp text exposition, nó nằm sau value:

```text
room_temperature_celsius{room="server-a"} 23.5 1700000000000
```

Số cuối là thời điểm Unix **mili giây**, không phải giá trị đo thứ hai. Ví dụ này cố tình sử dụng mốc lịch sử cố định để làm rõ định dạng; không nên chép nguyên timestamp ấy vào một exporter đang chạy thực tế.

### 2.2. Thời điểm được tạo khi nào?

Trong mô hình pull phổ biến, Prometheus lấy mẫu từ HTTP endpoint `/metrics` theo `scrape_interval`. **Theo mặc định khi target không cung cấp timestamp tường minh, Prometheus gắn timestamp cho mẫu tại lần scrape**. Nếu target cung cấp timestamp, việc Prometheus tôn trọng hay bỏ timestamp do cấu hình và định dạng hỗ trợ quyết định (`honor_timestamps` cùng các giới hạn liên quan).

```mermaid
sequenceDiagram
    participant T as Exporter /metrics
    participant P as Prometheus scraper
    participant D as Prometheus TSDB
    P->>T: HTTP GET /metrics (scrape 1)
    T-->>P: metric{labels} value
    P->>D: Ghi sample (t1, v1)
    Note over P,D: Đợi đến lịch scrape kế tiếp
    P->>T: HTTP GET /metrics (scrape 2)
    T-->>P: metric{labels} value
    P->>D: Ghi sample (t2, v2)
```

Với `scrape_interval: 15s`, ta thường thấy sample gần mỗi 15 giây, **nhưng không có bảo đảm chênh lệch luôn đúng 15,000 giây**. Thời gian thực có thể thay đổi do lịch scrape, tải hệ thống, timeout, gián đoạn mạng hoặc lỗi exporter. Vì vậy không nên tính tốc độ bằng cách mặc định mỗi sample luôn cách nhau một khoảng cố định.

### 2.3. Timestamp của sample khác thời điểm đánh giá truy vấn

Khi chạy truy vấn PromQL tại thời điểm `T`, engine lấy dữ liệu theo `T`, khoảng truy vấn và các quy tắc lookback. Timestamp **lấy mẫu** có thể sớm hơn timestamp **đánh giá**. Ví dụ dashboard đang hiển thị một điểm ở 02:01:00 không có nghĩa exporter chắc chắn đã gửi sample mới vào chính giây đó; một instant-vector selector có thể chọn sample gần nhất còn hợp lệ trong khoảng lookback.

Prometheus mặc định có lookback khoảng **5 phút** cho instant-vector selector thông thường, có thể được cấu hình. Nếu mục tiêu biến mất hoặc Prometheus ghi staleness marker, chuỗi có thể không còn xuất hiện trong kết quả instant query dù các mẫu trước đó vẫn còn trong TSDB. Không được diễn giải “không có điểm dữ liệu” là “giá trị đo bằng 0”.

## 3. Value: giá trị được quan sát

### 3.1. Float samples

Đối với **float sample** thông thường, Prometheus lưu giá trị dưới dạng số dấu phẩy động 64-bit. Số có thể là số nguyên khi hiển thị (`42`), số thập phân (`0.0375`) hoặc số âm (`-7.2`), tùy metric. Có thể xuất hiện các giá trị đặc biệt như `NaN`, `+Inf`, `-Inf` trong một số phép tính/định dạng, nhưng chúng không nên bị hiểu nhầm thành một số đo kinh doanh bình thường.

`value` **không phải lúc nào cũng là số đo tức thời**. Phải hiểu loại metric:

| Loại | Ý nghĩa của value tại một timestamp | Cách truy vấn điển hình |
| --- | --- | --- |
| **Counter** | Tổng tích lũy kể từ lúc bắt đầu hoặc lần reset gần nhất; thường tăng hoặc giữ nguyên | `rate()`, `increase()`, `resets()` |
| **Gauge** | Mức đo tại thời điểm đó; có thể tăng/giảm | Giá trị hiện tại, `avg_over_time()`, `max_over_time()` |
| **Classic histogram** | Nhiều series float: số đếm từng bucket `*_bucket{le=...}`, `*_count`, `*_sum` | `rate()` trên buckets và `histogram_quantile()` |
| **Summary** | Các series float như `*_count`, `*_sum` và có thể quantile phía client | Rate trên count/sum; không cộng trực tiếp quantile giữa các instance |

Ví dụ một gauge:

```text
queue_depth{service="checkout"} 14
```

Tại thời điểm được scrape, có 14 công việc trong hàng đợi. Nếu sample kế tiếp là `9`, hàng đợi đã giảm; đây **không phải counter reset**. Với counter `http_requests_total`, số giảm từ `135` xuống `4` thường phản ánh tiến trình khởi động lại và counter bắt đầu lại, không có nghĩa “âm 131 request”.

### 3.2. Native histogram: ngoại lệ quan trọng

Cách mô tả “mỗi sample là `(timestamp, float value)`” **đúng với float series phổ biến nhưng chưa bao quát toàn bộ Prometheus**. Một time series được instrument thành **native histogram** có thể chứa histogram samples: giá trị là cấu trúc thể hiện số quan sát, tổng, bucket layout/count và các thông tin liên quan, không phải một float duy nhất. PromQL có những toán tử và hàm hỗ trợ histogram samples; không phải phép toán nào cũng áp dụng giống float.

Phân biệt hai kiểu biểu diễn histogram:

- **Classic histogram:** exporter phát nhiều float time series như `http_request_duration_seconds_bucket{le="0.5"}`, `_sum`, `_count`. Mỗi series bucket là tập các cặp timestamp/float như thông thường; nhiều labels và buckets kéo theo nhiều series.
- **Native histogram:** một sample có thể chứa phân phối histogram trực tiếp. Việc lựa chọn phụ thuộc client library, khả năng tương thích của Prometheus, tính năng và hệ thống lưu trữ/truy vấn đang dùng; không giả định exporter nào cũng hỗ trợ.

Điểm cần nhớ là **timestamp xác định khi nào đo**, còn **value có thể là float hoặc histogram sample**. Khi viết rule hoặc xây dashboard, phải biết dữ liệu đang có dạng nào để chọn PromQL phù hợp.

## 4. Từ sample đến series: tên metric và labels

Prometheus gán mỗi time series một **định danh** gồm tên metric và toàn bộ tập labels. Samples có cùng định danh được nối thành lịch sử của cùng một chuỗi.

```text
http_requests_total{service="checkout",instance="api-1:8080",code="200"}
  (02:00:00, 120) -> (02:00:15, 126) -> (02:00:30, 135)

http_requests_total{service="checkout",instance="api-1:8080",code="500"}
  (02:00:00,   2) -> (02:00:15,   3) -> (02:00:30,   3)

http_requests_total{service="checkout",instance="api-2:8080",code="200"}
  (02:00:00,  83) -> (02:00:15,  92) -> (02:00:30, 101)
```

Ba series cùng tên metric, nhưng `instance` hoặc `code` khác nhau. Hai samples có **cùng timestamp** ở hai series **khác nhau** là hoàn toàn hợp lệ. Trong **cùng một series**, việc gửi nhiều mẫu có cùng timestamp nhưng value mâu thuẫn hoặc mẫu đến không đúng thứ tự có thể bị từ chối theo quy tắc ingestion và cấu hình. Không nên tự điều chỉnh timestamps để che lỗi dữ liệu.

### 4.1. Labels làm số series tăng, không làm sample chứa thêm đại lượng

Giả sử hệ thống có một metric với `service` 4 giá trị, `instance` 10 giá trị và `code` 5 giá trị. Tối đa theo tổ hợp nhãn đó là `4 × 10 × 5 = 200` series **cho một tên metric** (nếu mọi tổ hợp cùng tồn tại). Scrape mỗi 15 giây tạo ra xấp xỉ 4 mẫu/phút/series; nếu cả 200 series đều luôn tồn tại, khoảng 800 float samples/phút **trước khi tính metadata, churn, nén và overhead lưu trữ**.

Thêm nhãn `request_id` độc nhất cho từng request có thể biến một metric ổn định thành hàng nghìn/hàng triệu series. Vì vậy nên chọn nhãn có tập giá trị giới hạn như `environment`, `service`, `route` chuẩn hóa và `status_class`; IDs riêng từng request nên dành cho log/trace.

### 4.2. Metric metadata không thay thế timestamp/value

Thông tin `# HELP` và `# TYPE` trong exposition giúp người đọc và hệ thống hiểu loại metric, nhưng phần dữ liệu sample vẫn là giá trị và thời điểm thuộc một series xác định. Tên metric thường chứa đơn vị theo quy ước (`_seconds`, `_bytes`, `_total`), còn labels biểu diễn chiều phân tích. Một giá trị `100` không có tên/labels/đơn vị sẽ gần như vô nghĩa đối với vận hành.

## 5. Đọc samples qua định dạng Prometheus và HTTP API

### 5.1. Endpoint `/metrics`: điều exporter xuất ra

```text
# HELP http_requests_total Total incoming HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",code="200"} 135
http_requests_total{service="checkout",code="500"} 3
queue_depth{service="checkout"} 9
```

Đây là **dữ liệu tại endpoint ở lần quan sát**, chưa phải danh sách các samples lịch sử. Prometheus sẽ scrape lại endpoint để xây chuỗi giá trị theo thời gian. Muốn xem lịch sử, cần truy vấn TSDB qua PromQL hoặc Grafana.

### 5.2. Instant query API: một điểm được chọn cho mỗi series

Ví dụ chạy trên Prometheus cục bộ:

```bash
curl --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'
```

Đáp ứng JSON có thể mang cấu trúc như sau (timestamp và labels chỉ là ví dụ):

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "prometheus",
          "instance": "localhost:9090"
        },
        "value": [1700000000, "1"]
      }
    ]
  }
}
```

Mảng `value` ở đây có **hai phần tử**: `[timestamp_seconds, "sample_value"]`. Timestamp dùng **giây Unix**; value float được trả dưới dạng **chuỗi số** trong JSON. Chỉ cần thấy `"1"` là một string trong JSON không có nghĩa metric gốc là chuỗi văn bản. `up=1` biểu thị lần scrape thành công; `up=0` biểu thị lần scrape thất bại.

### 5.3. Range query API: nhiều điểm cho mỗi series

Một range query cho cùng metric qua nhiều thời điểm đánh giá thường có dạng `matrix` với trường `values`:

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {"__name__": "up", "job": "prometheus", "instance": "localhost:9090"},
        "values": [
          [1700000000, "1"],
          [1700000015, "1"],
          [1700000030, "1"]
        ]
      }
    ]
  }
}
```

**Phân biệt**: range query chạy biểu thức nhiều lần tại các thời điểm `step`; kết quả là các mẫu **đầu ra** tại những thời điểm đánh giá đó. Chúng không nhất thiết trùng toàn bộ raw samples được scrape từ exporter. Đặc biệt với biểu thức như `rate()` hoặc với instant selector đang chọn mẫu gần nhất, một điểm đồ thị có thể là kết quả tính toán/đánh giá từ nhiều raw samples.

Trong Grafana, trục ngang thường đại diện timestamp, trục dọc biểu thị giá trị biểu thức PromQL. Cách hiển thị `UTC`, `Browser time` hay một timezone cụ thể thay đổi **cách đọc giờ**, không thay đổi sample thực tế trong TSDB.

## 6. PromQL sử dụng thời điểm và giá trị như thế nào?

### 6.1. Instant vector và range vector

| Biểu thức | Dữ liệu PromQL xem xét | Câu hỏi trả lời |
| --- | --- | --- |
| `up{job="prometheus"}` | Giá trị hiện tại được chọn cho mỗi series | Target đang scrape được không? |
| `queue_depth{service="checkout"}` | Gauge được chọn tại thời điểm đánh giá | Hàng đợi hiện có bao nhiêu phần tử? |
| `queue_depth{service="checkout"}[5m]` | Các samples của series trong cửa sổ 5 phút | Hàng đợi đã thay đổi ra sao trong khoảng đó? |
| `avg_over_time(queue_depth[5m])` | Các giá trị gauge trong cửa sổ | Độ sâu hàng đợi trung bình theo các samples là bao nhiêu? |
| `rate(http_requests_total[5m])` | Counter samples qua 5 phút | Tốc độ request/giây được ước tính là bao nhiêu? |
| `increase(http_requests_total[5m])` | Counter samples qua 5 phút | Tổng tăng của counter được ước tính qua cửa sổ là bao nhiêu? |
| `timestamp(up)` | Timestamp của sample float được instant selector chọn | Sample được chọn ghi nhận lúc nào (giây Unix)? |

**Range-vector selector** với cửa sổ `[5m]` lấy các samples trong thời gian tương ứng trước thời điểm đánh giá; PromQL sau đó thực hiện hàm thống kê, biến đổi hoặc tính tốc độ. Bởi vậy cùng một giá trị mới nhất có thể sinh các kết quả khác nhau khi thay khoảng thời gian truy vấn.

### 6.2. Counter: không lấy hiệu đơn giản khi có reset

Giả sử counter hiển thị:

| Giờ UTC | `http_requests_total` | Sự kiện |
| --- | ---: | --- |
| 02:00:00 | 120 | Hoạt động bình thường |
| 02:00:15 | 135 | Có thêm request |
| 02:00:30 | 4 | Tiến trình vừa restart, counter reset |
| 02:00:45 | 13 | Tiếp tục nhận request |

Lấy hiệu mẫu cuối trừ mẫu đầu `13 - 120 = -107` là cách tính sai lượng request. Với counter, dùng các hàm hiểu reset:

```promql
# Trung bình request/giây trong 5 phút, nhóm theo service
sum by (service) (rate(http_requests_total[5m]))

# Ước lượng lượng request tăng thêm trong 5 phút
sum by (service) (increase(http_requests_total[5m]))

# Phát hiện số lần reset counter trong cửa sổ
resets(http_requests_total[15m])
```

`rate()` cần đủ samples trong cửa sổ để tính có ý nghĩa; khoảng cửa sổ quá ngắn so với scrape interval dễ tạo đồ thị gián đoạn. Các phép tính `rate()`/`increase()` có cơ chế xử lý reset và ước lượng ở biên, nên kết quả không nhất thiết bằng phép tính thủ công lấy hai điểm đầu/cuối.

### 6.3. Gauge, histogram và thời điểm đo

Gauge có thể tăng giảm tự nhiên. Ví dụ:

```promql
avg_over_time(queue_depth{service="checkout"}[10m])
max_over_time(queue_depth{service="checkout"}[10m])
```

Với classic histogram của độ trễ, mỗi `*_bucket` là một counter float riêng; quan sát phân phối bằng cách tính tốc độ các bucket trước khi dùng `histogram_quantile()`:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Với native histogram, cách viết sẽ dựa trên histogram samples và tập hàm hỗ trợ, ví dụ `histogram_quantile(0.95, sum by (service) (rate(http_request_duration_seconds[5m])))` khi nguồn thực sự xuất native histogram ở tên metric đó. Không đổi qua lại hai cú pháp nếu chưa kiểm tra loại series được ingest.

## 7. Khi thiếu sample, lệch thời gian hoặc có dữ liệu bất thường

Một hệ thống giám sát tốt cần phân biệt **giá trị bằng 0** và **không quan sát được giá trị**. Không phải mỗi lần scrape thất bại đều tạo một sample giá trị `0` cho metric ứng dụng.

| Hiện tượng | Diễn giải phù hợp | Kiểm tra |
| --- | --- | --- |
| `up{job="app"} == 0` | Prometheus không scrape thành công target đang được theo dõi | Target page, DNS, TLS, auth, timeout, logs |
| Metric ứng dụng không xuất hiện | Chưa instrument, không còn dữ liệu, target biến mất, relabeling loại bỏ hoặc series bị stale | Kiểm tra exporter `/metrics`, targets và relabel configs |
| Grafana có khoảng trống | Không có samples phù hợp, truy vấn đang chọn sai khoảng thời gian hoặc lỗi data source | Kiểm tra PromQL trực tiếp và khoảng thời gian/step |
| Counter giảm mạnh | Có thể restart/reset, hoặc dữ liệu không hợp lệ | `resets()`, thời điểm restart, nguồn instrumentation |
| Hai giá trị khác nhau cho cùng series và timestamp | Có khả năng ingestion bị từ chối do duplicate timestamp/conflicting value | Logs TSDB/remote write và đường ghi dữ liệu |
| Samples đến quá cũ/không theo thứ tự | Có thể nằm ngoài giới hạn nhận dữ liệu hoặc cấu hình out-of-order | Đồng bộ giờ, exporter timestamps, quy tắc ingestion |
| Giá trị `NaN`/`Inf` | Tính toán chia 0, dữ liệu đặc biệt hoặc biểu diễn không hữu hạn | Kiểm tra biểu thức, exporter và điều kiện nghiệp vụ |

### 7.1. Staleness và mẫu gần nhất

Khi target không còn được scrape hoặc một metric biến mất khỏi scrape, Prometheus có cơ chế đánh dấu series đã cũ (*stale*) trong các trường hợp thích hợp. Truy vấn instant sẽ không giữ mãi giá trị đã cũ. Nếu không có staleness marker áp dụng, selector cũng bị giới hạn bởi lookback. Với một range vector, các samples lịch sử trong cửa sổ vẫn có thể được đọc theo ngữ nghĩa của bộ chọn, nên `rate()` hoặc `avg_over_time()` cần được hiểu theo khoảng thời gian cụ thể.

Không nên tự động nối tất cả khoảng trống thành `0` trên dashboard: điều đó có thể biến lỗi thu thập dữ liệu thành kết luận “dịch vụ không có request”. Nếu cần alert khi một metric biến mất, có thể dùng `absent()`/`absent_over_time()` hoặc đếm targets kỳ vọng; phải cân nhắc ảnh hưởng của service discovery và labels.

### 7.2. Đồng hồ và timestamp do client cung cấp

Chênh lệch giờ giữa các máy, exporter cố gắng xuất dữ liệu quá khứ, hoặc hai nguồn cùng viết series giống nhau có thể tạo dữ liệu ngoài thứ tự. Trong mô hình scrape truyền thống, để Prometheus gắn timestamp thường đơn giản và dễ vận hành hơn. Nếu bắt buộc sử dụng timestamp phía client (ví dụ nguồn dữ liệu đo ở thời gian khác thời điểm scrape), cần kiểm soát UTC, đơn vị mili giây, tính đơn điệu theo từng series và hành vi ingestion thực tế của phiên bản Prometheus đang chạy.

## 8. Thực hành đọc mẫu và kiểm tra tính nhất quán

Giả sử có Prometheus truy cập được tại `http://localhost:9090` và đã cấu hình scrape chính nó hoặc một exporter.

1. Mở giao diện **Graph/Explore** của Prometheus và chạy `up`. Quan sát các series khác nhau bởi `job`, `instance`; so sánh giá trị `0` và `1`.
2. Chạy `timestamp(up)`, so sánh timestamp Unix seconds nhận được với thời gian hiện tại. Nó phản ánh timestamp của mẫu được chọn, không nhất thiết là thời điểm nhấn nút truy vấn.
3. Chạy `up[5m]` trong chế độ phù hợp để xem các samples của một range vector; đếm số mẫu thực tế thay vì giả định luôn có đúng 20 mẫu cho interval 15 giây.
4. Tạo panel Grafana với `up` và so sánh hai khoảng thời gian khác nhau. Quan sát sự khác nhau giữa **giá trị của sample** và **điểm query theo step**.
5. Nếu có metric counter ứng dụng, chạy `rate(http_requests_total[5m])` và `resets(http_requests_total[15m])`. Đối chiếu với lần restart để giải thích diễn biến.

Ví dụ xem các series từ HTTP API:

```bash
curl --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=timestamp(up)'

curl --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=count_over_time(up[5m])'
```

`count_over_time(up[5m])` đếm số samples trong cửa sổ, hỗ trợ phát hiện mất mẫu. Tuy nhiên, giá trị đếm giảm chưa đủ để kết luận target down; cần đọc đồng thời lịch scrape, trạng thái target, độ trễ query và dữ liệu từ exporter.

### 8.1. Một phép tính kiểm tra nhỏ

Giả sử một gauge `active_connections` được scrape tại `02:00:00` là `20`, `02:00:15` là `26`, `02:00:30` là `14`. Trung bình số học của ba samples là `(20 + 26 + 14) / 3 = 20`. Giá trị nhỏ nhất là `14`, lớn nhất là `26`. `avg_over_time(active_connections[...])` làm trung bình theo **các samples**, không tự động nội suy hoặc cân trọng số theo thời gian mà mỗi sample đại diện. Nếu khoảng cách giữa samples không đều, hãy lưu ý điều này khi diễn giải kết quả.

Với counter trong ví dụ phần 1, tốc độ ước tính từ điểm đầu đến điểm cuối có thể tính được vì biết cả chênh lệch **giá trị** và chênh lệch **thời gian**. Chỉ biết các values `120, 126, 135` mà không biết timestamp thì không thể xác định chính xác request/giây.

## 9. Liên hệ lưu trữ, hiệu năng và cảnh báo

Mỗi series được thu thập liên tục sẽ phát sinh samples theo thời gian. Số series lớn và tốc độ scrape cao làm tăng dữ liệu phải ingest, chi phí TSDB, tài nguyên ghi/đọc và chi phí truy vấn. Tăng `scrape_interval` từ 15 giây lên 60 giây có thể giảm đáng kể số samples theo thời gian, nhưng làm giảm độ phân giải quan sát và có thể bỏ lỡ đột biến ngắn; đây là một lựa chọn có đánh đổi.

**Recording rules** tạo các series mới từ biểu thức PromQL theo chu kỳ đánh giá, với timestamp tương ứng với lần đánh giá quy tắc. **Alerting rules** so sánh kết quả tại các thời điểm đánh giá để xét điều kiện và thời lượng `for`; cảnh báo chỉ có ý nghĩa khi mẫu đầu vào, khoảng query và lookback phù hợp. **Grafana** hiển thị kết quả truy vấn thành trục thời gian; **Alertmanager** xử lý phân phối alert do Prometheus gửi, không quản lý các samples TSDB.

Một checklist thực tế trước khi đưa metric vào dashboard hoặc alert:

- Tên và đơn vị của metric có rõ ràng không? Value là counter, gauge, classic histogram hay native histogram?
- Labels có ổn định, hữu ích và kiểm soát được cardinality không?
- Tần suất scrape có đủ cho cửa sổ `rate()`/`avg_over_time()` được sử dụng không?
- Timestamp lấy từ lần scrape hay do exporter cung cấp? Đồng hồ và đơn vị đã thống nhất chưa?
- Khi thiếu dữ liệu, hệ thống cần hiển thị `No data`, giữ giá trị trước, hay thực sự coi là `0`? Quyết định này có được giải thích rõ không?
- Rule sẽ hành xử ra sao nếu target bị mất khỏi discovery hoặc counter reset?

## 10. Câu hỏi tự kiểm tra

1. Với `api_requests_total{instance="a"}` có samples `(t1, 10)` và `(t2, 20)`, điều gì cần biết về `t1`, `t2` để tính tốc độ request/giây? Nếu counter bị reset giữa hai điểm, phép chia trực tiếp có còn đúng không?
2. Hai series cùng tên metric, cùng timestamp, nhưng labels `instance` khác nhau có bị coi là duplicate không? Vì sao?
3. Khi nhận JSON `"value": [1700000000, "1"]`, phần tử nào là timestamp, phần tử nào là giá trị? Timestamp đang theo đơn vị nào?
4. Một exporter xuất `queue_depth 0`, exporter khác không xuất `queue_depth` nữa. Tại sao hai tình huống này khác nhau khi viết alert?
5. Vì sao một điểm trên biểu đồ `rate(http_requests_total[5m])` không nhất thiết tương ứng với một raw sample duy nhất?
6. Sự khác biệt giữa float sample của classic histogram bucket và native histogram sample ảnh hưởng thế nào đến lựa chọn PromQL?

**Điểm cốt lõi:** sample gắn **thời điểm** với **giá trị quan sát** trong một series được định danh bằng metric name và labels. Nắm vững mô hình này giúp giải thích dữ liệu scrape, tính toán PromQL, lựa chọn khoảng query, phát hiện mất mẫu, thiết kế alert và quản lý chi phí lưu trữ/cardinality trên Prometheus.
