# Chuỗi thời gian được định danh bởi tên metric và tập nhãn

## 1. Vì sao cần hiểu danh tính của chuỗi thời gian?

Prometheus thu thập dữ liệu giám sát dưới dạng **time series** (chuỗi thời gian): nhiều mẫu đo của **cùng một đại lượng, cùng một ngữ cảnh** tại các thời điểm khác nhau. Điểm cốt lõi của mô hình dữ liệu Prometheus là:

> **Một chuỗi thời gian được định danh duy nhất bởi tên metric và toàn bộ tập nhãn (labels) của nó.** Giá trị và thời điểm lấy mẫu không tham gia định danh chuỗi.

Quy tắc này quyết định cách Prometheus lưu dữ liệu trong TSDB, cách PromQL lọc và tổng hợp số liệu, và chi phí RAM/đĩa khi vận hành. Nó cũng giải thích vì sao nhãn chứa `user_id` hoặc `request_id` có thể làm hệ thống tăng số lượng series rất nhanh.

Trong module vận hành Prometheus, người học sẽ sử dụng quy tắc định danh này xuyên suốt các bước: instrumentation ứng dụng, scrape và service discovery, relabeling, thiết kế metric, truy vấn PromQL, recording/alerting rules, lưu trữ TSDB và dashboard Grafana.

## 2. Cấu tạo của một series: tên metric + labels + samples

Xét một mẫu dữ liệu thu được từ API:

```text
http_requests_total{job="api",instance="api-1:8080",method="GET",route="/orders/:id",code="200"} 125
```

Nó gồm:

| Thành phần | Giá trị trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Tên metric** | `http_requests_total` | Số request HTTP đã được xử lý; hậu tố `_total` thường dùng cho counter |
| **Nhãn** | `job="api"`, `instance="api-1:8080"`, `method="GET"`, `route="/orders/:id"`, `code="200"` | Những chiều phân loại giúp xác định chính xác series |
| **Giá trị mẫu** | `125` | Giá trị counter tại thời điểm lấy mẫu |
| **Timestamp** | Do Prometheus gắn khi scrape, nếu nguồn không cung cấp timestamp | Thời điểm của mẫu trên trục thời gian |

Ký hiệu khái niệm:

```text
Series ID = (metric_name, {label_name_1=label_value_1, ..., label_name_n=label_value_n})
Sample    = (timestamp, value)

Time series = Series ID + các sample theo thời gian
```

**Tập nhãn là một tập cặp tên/giá trị; thứ tự viết nhãn không tạo danh tính mới.** Hai series dưới đây là **một** series vì tên metric và toàn bộ nhãn giống nhau:

```promql
http_requests_total{instance="api-1:8080",job="api",method="GET"}
http_requests_total{method="GET",job="api",instance="api-1:8080"}
```

Ngược lại, chỉ cần **giá trị của một nhãn đổi**, **thêm một nhãn**, **bỏ một nhãn** hoặc **đổi tên metric**, đó là một series khác:

```text
# Series A
http_requests_total{job="api",instance="api-1:8080",method="GET"} 125

# Series B: instance khác
http_requests_total{job="api",instance="api-2:8080",method="GET"} 87

# Series C: method khác
http_requests_total{job="api",instance="api-1:8080",method="POST"} 14

# Series D: thêm nhãn environment, cũng là series khác A
http_requests_total{job="api",instance="api-1:8080",method="GET",environment="production"} 125
```

Giá trị `125` của A và D bằng nhau **không** khiến chúng trở thành cùng một series. Số nhãn và giá trị nhãn quyết định danh tính, còn giá trị số chỉ là phép đo.

### Hai mốc thời gian không tạo hai series

Giả sử Prometheus scrape instance 1 mỗi 15 giây:

| Thời điểm | Metric + labels | Giá trị |
| --- | --- | ---: |
| 10:00:00 | `http_requests_total{job="api",instance="api-1:8080",method="GET"}` | 125 |
| 10:00:15 | *Cùng tên và tập nhãn* | 131 |
| 10:00:30 | *Cùng tên và tập nhãn* | 140 |
| 10:00:45 | *Cùng tên và tập nhãn* | 145 |

Đây là **một series có bốn mẫu**, không phải bốn series. Nếu thêm một instance thứ hai với `instance="api-2:8080"` thì tạo **series thứ hai**, dù cũng được lấy mẫu tại bốn thời điểm trên.

```mermaid
flowchart TB
    A["Tên metric<br/>http_requests_total"] --> C["Series A<br/>instance=api-1"]
    B["Các nhãn ngữ cảnh<br/>job, instance, method…"] --> C
    A --> D["Series B<br/>instance=api-2"]
    B --> D
    C --> E["10:00 → 125<br/>10:00:15 → 131<br/>10:00:30 → 140"]
    D --> F["10:00 → 87<br/>10:00:15 → 90<br/>10:00:30 → 98"]
```

Trong sơ đồ, mỗi hộp series có **danh tính cố định** và nhiều điểm dữ liệu. Vòng đời của series có thể kéo dài qua nhiều lần scrape, cho đến khi nguồn dữ liệu hoặc tập nhãn thay đổi, bị mất, hoặc dữ liệu bị xóa theo chính sách lưu trữ.

## 3. Tên metric mô tả đại lượng; nhãn mô tả ngữ cảnh

Tên metric nên thể hiện **đang đo điều gì và đơn vị nào**; nhãn thể hiện **đang đo ở đâu, cho loại yêu cầu nào hoặc thuộc nhóm nào**. Ví dụ:

| Metric | Nhãn ví dụ | Câu hỏi trả lời |
| --- | --- | --- |
| `http_requests_total` | `method`, `route`, `code` | Đã có bao nhiêu HTTP request theo phương thức, tuyến và mã phản hồi? |
| `http_request_duration_seconds` | `method`, `route` | Thời gian xử lý HTTP request tính bằng giây ra sao? |
| `process_resident_memory_bytes` | `job`, `instance` | Tiến trình đang dùng bao nhiêu bộ nhớ thường trú? |
| `queue_messages_ready` | `queue`, `environment` | Mỗi hàng đợi hiện còn bao nhiêu thông điệp chờ xử lý? |

Nhãn có tên và giá trị, chẳng hạn `route="/orders/:id"`. Thông lệ đặt tên dùng chữ thường và dấu gạch dưới; tên nhãn chuẩn thường có dạng `[a-zA-Z_][a-zA-Z0-9_]*`, còn giá trị nhãn là chuỗi. Các tên bắt đầu bằng `__` được Prometheus dành cho mục đích nội bộ, như metadata phục vụ service discovery; không dùng chúng làm nhãn nghiệp vụ thông thường.

### `__name__` là biểu diễn đặc biệt của tên metric

Trong PromQL, tên metric có thể được tham chiếu như một nhãn đặc biệt có tên `__name__`:

```promql
http_requests_total{job="api"}

# Cách chọn tương đương
{__name__="http_requests_total",job="api"}
```

Đây là cách truy vấn theo tên metric, **không** có nghĩa ứng dụng nên xuất một nhãn nghiệp vụ tên `__name__`. Tên metric vẫn là thành phần định danh riêng về mặt khái niệm. Nhờ `__name__`, PromQL cũng có thể chọn nhiều tên metric theo regex khi thật sự cần:

```promql
{__name__=~"http_requests_total|http_request_duration_seconds_count",job="api"}
```

Tuy nhiên, truy vấn nghiệp vụ thường nên chỉ rõ metric cụ thể để dễ hiểu và tránh đọc quá nhiều series.

### `job` và `instance` xuất hiện từ đâu?

Ứng dụng thường xuất:

```text
http_requests_total{method="GET",route="/orders/:id",code="200"} 125
```

Sau khi scrape, Prometheus thường bổ sung nhãn target, ví dụ:

```text
http_requests_total{job="api",instance="api-1:8080",method="GET",route="/orders/:id",code="200"} 125
```

`job` thường đại diện nhóm target được cấu hình bởi `job_name`; `instance` thường đại diện địa chỉ scrape của một target, trừ khi cấu hình relabeling đã thiết lập giá trị khác. Chúng trở thành **một phần của danh tính series**, dù không nhất thiết xuất hiện trong nội dung `/metrics` ban đầu. Các nhãn khác như `cluster`, `namespace`, `environment` cũng có thể được thêm từ discovery và relabeling.

Điều này đặc biệt quan trọng khi cùng một metric được scrape từ nhiều replica: nếu không có nhãn phân biệt phù hợp, dữ liệu của các nguồn có thể va chạm trong hệ thống lưu trữ/truy vấn.

## 4. Mẫu dữ liệu và kiểu metric khác với danh tính series

**Danh tính** của series và **ý nghĩa của giá trị** là hai vấn đề khác nhau. Counter, gauge và histogram có cách diễn giải khác nhau, nhưng vẫn dùng tên metric và tập nhãn để xác định từng series.

| Kiểu metric | Tính chất giá trị | Phân tích điển hình |
| --- | --- | --- |
| **Counter** | Tăng tích lũy; có thể reset khi tiến trình khởi động lại | `rate()`, `increase()` |
| **Gauge** | Có thể tăng hoặc giảm tùy trạng thái | Đọc trực tiếp, `avg_over_time()`, `max_over_time()` |
| **Classic histogram** | Xuất các series `_bucket`, `_sum`, `_count`; `le` xác định ngưỡng bucket | `histogram_quantile()` với tốc độ bucket |
| **Native histogram** | Có thể lưu phân bố histogram trong một mẫu native histogram của series | Các hàm PromQL hỗ trợ histogram như `histogram_quantile()`, `histogram_sum()` |
| **Summary** | Xuất `_sum`, `_count` và có thể thêm quantile gắn nhãn `quantile` | Theo dõi số lần/giá trị tích lũy, đọc quantile do client tính; không cộng trực tiếp quantile giữa instance |

### Ví dụ classic histogram

Giả sử một endpoint xuất thời gian xử lý theo các bucket:

```text
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{route="/orders",le="0.1"} 120
http_request_duration_seconds_bucket{route="/orders",le="0.5"} 195
http_request_duration_seconds_bucket{route="/orders",le="1"} 198
http_request_duration_seconds_bucket{route="/orders",le="+Inf"} 200
http_request_duration_seconds_sum{route="/orders"} 34.6
http_request_duration_seconds_count{route="/orders"} 200
```

Với **classic histogram**, mỗi giá trị `le` là **một series riêng** của metric `http_request_duration_seconds_bucket`. Series `_sum` và `_count` có **tên metric khác**, nên cũng là các series khác. Các giá trị bucket là số lượng quan sát **tích lũy** không vượt ngưỡng `le`, vì vậy bucket `+Inf` khớp tổng số quan sát trong `_count`. Lựa chọn quá nhiều bucket làm tăng số series được lưu.

Điểm phân biệt: native histogram cho phép biểu diễn phân bố trong dạng mẫu đặc biệt của một series, trong khi classic histogram biểu diễn các bucket qua nhiều series số thực. Cả hai vẫn tuân theo quy tắc định danh tên metric + tập nhãn.

### Chú ý khi counter reset

Nếu `http_requests_total{instance="api-1:8080"}` tăng từ 500 lên 530 rồi giảm về 10 sau khi tiến trình restart, đó **vẫn là cùng danh tính series**, nếu tên và nhãn không đổi. Giá trị counter reset không làm phát sinh danh tính mới. Dùng `rate()` trên cửa sổ thời gian đủ mẫu để Prometheus xử lý reset; không tính tốc độ bằng cách lấy trực tiếp giá trị cuối trừ giá trị đầu.

## 5. Nhãn thay đổi làm phát sinh series mới và ảnh hưởng TSDB

Mỗi tổ hợp nhãn mới tạo một series mới. Ví dụ thiết kế không phù hợp:

```text
http_requests_total{route="/orders/10001",method="GET"} 1
http_requests_total{route="/orders/10002",method="GET"} 1
http_requests_total{route="/orders/10003",method="GET"} 1
```

Ba URL khác nhau tạo ba series, dù chúng đều xử lý cùng một tuyến HTTP. Khi số lượng đơn hàng tăng, tập nhãn `route` sẽ tiếp tục sinh series mới. Cách phù hợp hơn:

```text
http_requests_total{route="/orders/:id",method="GET"} 3
```

Đây chỉ là **một** series cho nhóm request cùng tuyến và phương thức, trong ví dụ counter đã tăng ba lần. Để đo hoạt động theo từng đơn hàng, nên dùng log, trace hoặc hệ thống dữ liệu nghiệp vụ thay vì gắn ID đơn hàng thành nhãn Prometheus.

### Cardinality: số lượng series phân biệt

Giả sử một metric có những nhãn sau:

| Nhãn | Số giá trị dự kiến |
| --- | ---: |
| `method` | 4 |
| `route` | 15 |
| `code` | 5 |
| `instance` | 20 |

Trong trường hợp **mọi tổ hợp đều có thể xuất hiện**, tổng số series tối đa của **riêng metric này** là:

```text
4 methods × 15 routes × 5 codes × 20 instances = 6.000 series
```

Con số trên là **ước lượng trần theo tích Đề-các**; thực tế chỉ những tổ hợp xuất hiện và được xuất ra mới tạo series. Nếu thêm một nhãn `user_id` có 100.000 giá trị khả dĩ, mức tăng lý thuyết có thể cực lớn. Số series tăng gây tăng RAM giữ dữ liệu head, index, ghi WAL, dung lượng TSDB, lưu lượng remote write, và thời gian thực thi PromQL.

Không phải **số lượng label keys** tự nó là vấn đề chính: điều nguy hiểm là **số lượng tổ hợp giá trị phân biệt** và tần suất phát sinh series mới (*churn*). Ngay cả khi số series đang hoạt động không quá lớn, việc liên tục tạo/bỏ series mới vẫn tạo tải đáng kể.

**Các nhãn nên ưu tiên:** `method`, mẫu `route` ổn định, nhóm `code` hoặc mã HTTP, `environment`, `region`, `service`; chỉ sử dụng khi cần để lọc và tổng hợp.

**Các nhãn thường cần tránh:** `request_id`, `trace_id`, `user_id`, `session_id`, địa chỉ URL đầy đủ có tham số động, timestamp hoặc thông điệp lỗi nguyên văn. Những giá trị này có thể tăng theo từng request.

Quy tắc thiết kế hữu ích: trước khi thêm nhãn, hãy hỏi **“Có cần nhóm, lọc hoặc cảnh báo theo chiều này không?”** và **“Có bao nhiêu giá trị mới có thể xuất hiện trong một ngày?”**. Nếu giá trị gần như duy nhất cho mỗi sự kiện, nhãn đó thường không phù hợp cho metrics.

## 6. Danh tính series đi qua instrumentation, scrape và relabeling

Danh tính cuối cùng mà TSDB thấy có thể khác nội dung thô ứng dụng xuất ra. Luồng cơ bản:

```mermaid
flowchart LR
    A["Ứng dụng / Exporter<br/>Tên metric + nhãn ứng dụng"] --> B["/metrics"]
    C["Service discovery<br/>Target + metadata"] --> D["Target relabeling"]
    D --> E["Scrape và ghép nhãn target"]
    B --> E
    E --> F["Metric relabeling"]
    F --> G["TSDB<br/>Series ID + samples"]
    G --> H["PromQL / Rules / Grafana"]
```

Ví dụ cấu hình:

```yaml
scrape_configs:
  - job_name: api
    scrape_interval: 15s
    static_configs:
      - targets: ["api-1:8080", "api-2:8080"]
        labels:
          environment: production
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
```

Với hai instance, một metric `http_requests_total{route="/orders/:id"}` từ mỗi endpoint trở thành hai series khác nhau do nhãn `instance`. Nhãn `environment` cũng nằm trong danh tính cuối cùng. Nhóm `debug_.*` bị loại **sau khi scrape**, nên không tạo series tương ứng trong TSDB; nhưng Prometheus vẫn phải tải và parse dữ liệu đó từ endpoint.

Phân biệt các bước ảnh hưởng tới danh tính:

1. **Instrumentation:** ứng dụng đặt tên metric, chọn nhãn nghiệp vụ và cập nhật giá trị mẫu.
2. **Service discovery + `relabel_configs`:** quyết định target nào được scrape và nhãn target nào được giữ/đổi. Bỏ target ở đây sẽ ngăn việc scrape target đó.
3. **Scrape + ghép nhãn:** Prometheus gắn các nhãn nhận diện target (thường có `job` và `instance`), từ đó phân biệt dữ liệu giữa các nguồn.
4. **`metric_relabel_configs`:** lọc hoặc sửa nhãn/series **sau scrape, trước ghi TSDB**. Nếu xóa một nhãn làm nhiều series gốc trùng tên metric và tập nhãn còn lại, có thể phát sinh va chạm mẫu và lỗi ingest; phải chọn chiến lược lọc/thiết kế nhãn phù hợp.
5. **TSDB:** lưu các sample của từng danh tính series; PromQL dùng tên metric và label matchers để tìm chúng.

**Lưu ý:** relabeling không thực hiện phép **cộng gộp** các series. Xóa nhãn phân biệt giữa hai mẫu không đồng nghĩa cộng giá trị của chúng. Muốn tổng hợp, dùng PromQL `sum by (...)` hoặc thực hiện aggregation đúng ngữ nghĩa tại nguồn.

## 7. Truy vấn PromQL dựa trên danh tính và nhãn

PromQL chọn series bằng tên metric và các **label matchers**, sau đó có thể biến đổi hoặc tổng hợp tập series. Ví dụ:

```promql
# Chọn mọi series có tên metric này
http_requests_total

# Chỉ các series của job api, phương thức GET
http_requests_total{job="api",method="GET"}

# Lọc nhiều mã lỗi bằng biểu thức chính quy
http_requests_total{job="api",code=~"5.."}

# Loại một phương thức cụ thể
http_requests_total{job="api",method!="OPTIONS"}
```

Các bộ lọc thông dụng là `=`, `!=`, `=~` và `!~`. Các matcher chọn **series**, không phải chọn một bản ghi request riêng lẻ. Prometheus chỉ biết giá trị metric được tổng hợp tại các lần lấy mẫu.

### Giữ hay bỏ nhãn khi tổng hợp?

```promql
# Tốc độ mỗi series (giữ các nhãn của series)
rate(http_requests_total{job="api"}[5m])

# Tổng request/giây của cả API (bỏ chiều phân loại)
sum(rate(http_requests_total{job="api"}[5m]))

# Tốc độ request/giây theo route và method, gộp các instance và code
sum by (route, method) (
  rate(http_requests_total{job="api"}[5m])
)

# Giữ các nhãn còn lại, bỏ chiều instance
sum without (instance) (
  rate(http_requests_total{job="api"}[5m])
)
```

`sum by (route, method)` tạo kết quả có nhãn `route` và `method`, vì đó là những chiều cần giữ. `sum without (instance)` chỉ loại nhãn `instance` khỏi nhóm, giữ các nhãn khác; do đó có thể vẫn còn nhãn `code`, `job`, `environment`. Hai biểu thức không nhất thiết cho cùng cấu trúc series kết quả.

Ví dụ hai instance có tốc độ request GET trung bình trong cửa sổ là 0,2 và 0,3 request/giây; biểu thức `sum by (method)(rate(...[5m]))` sẽ cho khoảng **0,5 request/giây** với `method="GET"` nếu các nhãn lọc và dữ liệu đều phù hợp. **Tổng hợp ở thời điểm truy vấn không xóa series gốc khỏi TSDB**; chi phí lưu trữ vẫn phát sinh cho tất cả series được scrape.

### Histogram và nhãn `le`

Để tính p95 từ **classic histogram** trên nhiều instance, phải giữ nhãn bucket `le` khi cộng tốc độ:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

Nếu bỏ `le` trước khi gọi `histogram_quantile()`, cấu trúc bucket cần thiết đã bị mất. Với **native histogram**, `histogram_quantile()` có thể nhận native histogram mẫu sau `rate()` và tổng hợp mà không cần nhãn `le`:

```promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Biểu thức native histogram chỉ phù hợp khi nguồn thật sự xuất và Prometheus lưu **native histogram** của metric tương ứng; hai ví dụ không hoán đổi một cách máy móc.

## 8. Thiếu series, giá trị bằng 0 và series hết hiệu lực

Trong giám sát, ba trạng thái sau **không đồng nghĩa**:

- **Series tồn tại với giá trị 0:** có một mẫu dữ liệu quan sát được và giá trị mẫu bằng 0.
- **Series không tồn tại:** ứng dụng chưa tạo metric với tổ hợp nhãn đó, hoặc truy vấn không tìm được series tương ứng.
- **Series ngừng có mẫu mới:** target không còn được scrape hoặc nhãn đã đổi; Prometheus dùng cơ chế staleness để tránh coi dữ liệu cũ là dữ liệu đang hoạt động.

Ví dụ, ứng dụng chỉ khởi tạo `http_requests_total{code="500"}` khi có lỗi đầu tiên. Trước khi lỗi xảy ra, câu truy vấn tìm `code="500"` có thể trả về **không có series**, chứ không phải giá trị 0. Với counter có tập nhãn hữu hạn, có thể chủ động khởi tạo các tổ hợp cần thiết ở 0 để dashboard/cảnh báo rõ ràng hơn; không nên khởi tạo hàng triệu tổ hợp có cardinality lớn.

Để kiểm tra khả năng thu thập, truy vấn:

```promql
# Một series trạng thái scrape cho mỗi target
up{job="api"}

# Target nào không scrape thành công
up{job="api"} == 0

# Kiểm tra có xuất hiện series mang job này hay không
absent(up{job="api"})
```

`up=0` biểu thị target có mặt nhưng scrape lỗi; `absent(up{job="api"})` có thể nhận diện khi **không có series `up` khớp**. Trong alerting rules, cần xem xét thời gian tồn tại qua `for` và tình huống target bị xóa khỏi service discovery. Một series metric nghiệp vụ không có mẫu mới không tự động biến thành giá trị 0.

## 9. Thực hành thiết kế nhãn và kiểm soát cardinality

Giả sử nhóm phát triển muốn giám sát API bán hàng theo phương thức, route, mã HTTP, instance và môi trường. Thiết kế gợi ý:

```text
http_requests_total{
  method="POST",
  route="/orders",
  code="201",
  job="orders-api",
  instance="orders-1:8080",
  environment="production"
}
```

Khối trên mô tả **cấu trúc nhãn của một series** để đọc; khi xuất qua endpoint exposition thực tế, một mẫu đầy đủ cần có giá trị ở cuối dòng, chẳng hạn:

```text
http_requests_total{method="POST",route="/orders",code="201"} 932
```

Các nhãn `job`, `instance` và `environment` có thể được Prometheus bổ sung qua cấu hình target.

Một quy trình thiết kế thực tế:

1. **Chọn đại lượng và đơn vị:** dùng `http_requests_total` cho số request, `http_request_duration_seconds` cho thời lượng.
2. **Chọn chiều truy vấn thật sự cần:** `route` dạng template, `method` và `code` nếu muốn phân tích lỗi và thông lượng theo nhóm.
3. **Ước lượng tổ hợp nhãn:** nhân số giá trị tối đa có thể xuất hiện của các chiều, kể cả số replica/instance và bucket của classic histogram.
4. **Kiểm soát giá trị biến thiên:** không đưa ID đối tượng, trace hoặc URL đầy đủ thành nhãn; dùng log/trace để tra cứu từng request.
5. **Dùng PromQL để tổng hợp:** ví dụ `sum by (route) (rate(http_requests_total[5m]))`, ghi thành recording rule nếu dashboard cần lặp lại thường xuyên.
6. **Đo thực tế sau triển khai:** so sánh số series, số mẫu scrape và tốc độ phát sinh series mới để phát hiện sai khác so với thiết kế.

Một số truy vấn tự quan sát Prometheus hữu ích:

```promql
# Số series đang được quản lý trong TSDB head
prometheus_tsdb_head_series

# Số series mới được tạo theo thời gian
rate(prometheus_tsdb_head_series_created_total[5m])

# Số sample đọc được từ mỗi target trước khi metric relabeling
scrape_samples_scraped

# Số sample còn lại sau metric relabeling
scrape_samples_post_metric_relabeling

# Target tạo nhiều series mới trong lượt scrape
scrape_series_added
```

Các metric quan sát nội bộ này giúp khoanh vùng **target nào**, **job nào** hoặc **thời điểm nào** làm tăng tải. Các metric `prometheus_tsdb_*` chỉ có mặt khi đang scrape metrics của server Prometheus; các metric `scrape_*` liên quan tới target được scrape. Chi tiết metric có thể thay đổi giữa các phiên bản, vì vậy đối chiếu với dữ liệu thực tế của hệ thống.

### Lỗi thường gặp khi đổi nhãn

Giả sử exporter trả hai series:

```text
queue_jobs_total{queue="payments",worker="a"} 10
queue_jobs_total{queue="payments",worker="b"} 20
```

Nếu cấu hình metric relabeling **xóa nhãn `worker`**, cả hai cùng trở thành:

```text
queue_jobs_total{queue="payments"} ...
```

Kết quả có thể gây **hai mẫu trùng danh tính tại cùng timestamp** và lỗi ghi, chứ không phải giá trị `30` như mong muốn. Giải pháp đúng là giữ nhãn `worker` ở bước ingest và tổng hợp bằng:

```promql
sum by (queue) (queue_jobs_total{queue="payments"})
```

Nếu thực sự cần giảm cardinality trước ingest, phải thay đổi metric được tạo tại ứng dụng/exporter hoặc thiết kế lại cách nhóm dữ liệu; không dựa vào việc xóa nhãn phân biệt để tự động cộng dồn.

## 10. Bài tập kiểm tra nhanh

Xét các mẫu sau, giả sử đều được Prometheus lưu ở cùng một thời điểm và không có nhãn ẩn nào khác:

```text
A: http_requests_total{job="api",instance="a",method="GET"} 100
B: http_requests_total{method="GET",instance="a",job="api"} 100
C: http_requests_total{job="api",instance="b",method="GET"} 80
D: http_requests_total{job="api",instance="a",method="POST"} 20
```

**Câu 1:** Có bao nhiêu danh tính series khác nhau?

**Đáp án:** Ba. A và B có cùng tên metric và tập nhãn, chỉ đổi thứ tự viết nhãn. Nếu thực sự ingest cả A và B như **hai mẫu cùng timestamp** cho cùng series, đây là dữ liệu trùng lặp cần xử lý, không phải hai series độc lập. C và D lần lượt khác nhãn `instance` và `method`.

**Câu 2:** Nếu 15 giây sau, A có giá trị 110 trong khi tên và nhãn giữ nguyên thì tổng số series có tăng không?

**Đáp án:** Không. Giá trị mới là mẫu tiếp theo của cùng series A.

**Câu 3:** Muốn lấy tốc độ GET của cả hai instance và loại chiều `instance` khỏi kết quả, dùng biểu thức nào?

```promql
sum by (job, method) (
  rate(http_requests_total{job="api",method="GET"}[5m])
)
```

Biểu thức này tính `rate()` cho từng series counter trước khi cộng, nhờ đó xử lý reset counter ở cấp instance. Phải có đủ mẫu trong cửa sổ 5 phút để tính tốc độ; chỉ các giá trị đơn lẻ trong đề bài chưa đủ tính kết quả số.

## 11. Ghi nhớ khi vận hành

- **Danh tính series = tên metric + toàn bộ tập nhãn**; timestamp và giá trị chỉ tạo các mẫu của series đó.
- Nhãn `job`, `instance` và nhãn từ relabeling cũng nằm trong danh tính cuối cùng tại TSDB.
- **Thêm/đổi nhãn tạo series mới**; nhãn có nhiều giá trị và series churn khiến Prometheus tốn tài nguyên.
- **Counter reset không làm đổi series** nếu tên và nhãn vẫn giữ nguyên. Tránh cộng trực tiếp giá trị counter từ nhiều instance để suy ra request/giây; dùng `rate()` trước khi `sum()`.
- **PromQL tổng hợp series trong kết quả truy vấn**, không hợp nhất các series gốc đã lưu. Metric relabeling có thể lọc mẫu nhưng không thay thế aggregation.
- **Không có series khác với giá trị 0**; khi thiết kế dashboard, recording rule và alerting rule phải phân biệt scrape lỗi, dữ liệu thiếu và số đo bằng 0.
