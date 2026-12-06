# Metadata HELP, TYPE và quy tắc định dạng dữ liệu xuất ra

## Mục tiêu bài học

Bài này thuộc chương **Thu thập** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Khi vận hành Prometheus, người học thường nhìn thấy biểu thức PromQL và biểu đồ Grafana nhưng ít kiểm tra nội dung HTTP thực tế từ endpoint `/metrics`. Đó là nơi client library hoặc exporter công bố **metric name, nhãn, giá trị và metadata**. Chỉ một lỗi định dạng, nhầm kiểu dữ liệu hoặc khai báo sai `Content-Type` cũng có thể làm một target scrape thất bại, khiến recording/alerting rules không có dữ liệu và kéo theo dashboard hiển thị thiếu hoặc sai.

Sau bài học, bạn có thể:

1. Đọc một HTTP response `/metrics` và phân biệt **metadata** (`# HELP`, `# TYPE`) với các dòng **sample**.
2. Tự phân tích cú pháp Prometheus text exposition, bao gồm nhãn, escape ký tự, giá trị số, timestamp và ký tự kết thúc dòng.
3. Giải thích quan hệ giữa `counter`, `gauge`, `histogram`, `summary`, `untyped` và các chuỗi con như `_bucket`, `_sum`, `_count`.
4. Nhận biết khác biệt giữa Prometheus text format `0.0.4`, OpenMetrics text format `1.0.0` và một số thay đổi liên quan đến OpenMetrics 2.0.
5. Dùng client library, `curl`, `promtool check metrics`, trang Targets và API metadata để kiểm tra đầu ra.
6. Thiết kế metric có tên, đơn vị, nhãn và cardinality hợp lý để khai thác bằng PromQL, recording/alerting rules, TSDB và Grafana.

Trọng tâm ở đây là **định dạng dữ liệu xuất ra từ exporter và cách Prometheus đọc nó**. Những ví dụ cấu hình và thực hành đi kèm giúp xác minh kiến thức bằng một target thật.

## 1. Dữ liệu đi qua những bước nào?

Trong mô hình pull, ứng dụng hoặc exporter phục vụ một HTTP endpoint, thường là `GET /metrics`. Prometheus phát hiện target từ `static_configs` hoặc service discovery, áp dụng `relabel_configs`, rồi gửi yêu cầu scrape theo `scrape_interval`. Khi HTTP response hợp lệ, Prometheus giải mã định dạng đã thương lượng, đọc các metric families và samples, xử lý relabeling ở cấp metric, gắn nhãn target cần thiết và ghi các mẫu vào TSDB.

```mermaid
flowchart LR
    A["Ứng dụng / exporter<br/>Metric registry"] --> B["HTTP GET /metrics"]
    B --> C["Headers: Content-Type<br/>Body: HELP / TYPE / samples"]
    C --> D["Prometheus<br/>Scrape parser"]
    E["Service discovery<br/>target relabeling"] --> D
    D --> F["Metric relabeling<br/>và label handling"]
    F --> G[("TSDB")]
    G --> H["PromQL / recording rules<br/>alerting rules / Grafana"]
```

**Hai lớp thông tin dễ nhầm:**

- **Metadata của metric family**: mô tả tên, loại và ý nghĩa phép đo, ví dụ `HELP` nói “tổng số request” và `TYPE counter` nói đây là counter.
- **Sample của time series**: ví dụ `demo_http_requests_total{method="GET",code="200"} 1024`. Tên metric và tập nhãn xác định danh tính chuỗi; `1024` là giá trị của một mẫu tại thời điểm quan sát.

Metadata giúp công cụ, con người hiểu một metric, nhưng **không thay thế dữ liệu sample**. Một `# HELP` đứng một mình không có nghĩa metric đã được ghi vào TSDB; một sample có thể tồn tại dù không có `HELP` hoặc `TYPE`.

Ngoài ra, `up`, `scrape_duration_seconds` và một số metric giám sát việc scrape là dữ liệu **Prometheus tự tạo** trong quá trình thu thập; exporter không cần tự công bố các metric này. Kết quả `up=1` nghĩa là lần scrape thành công theo đánh giá của Prometheus, không chứng minh mỗi metric ứng dụng có ý nghĩa hoặc giá trị đúng.

## 2. HTTP response: định dạng bắt đầu từ header

Một response đúng định dạng Prometheus text exposition cổ điển có thể trông như sau:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; version=0.0.4; charset=utf-8

# HELP demo_queue_depth Number of jobs waiting in the queue.
# TYPE demo_queue_depth gauge
demo_queue_depth{queue="payments"} 3
```

Phần từ `# HELP` trở xuống là body dạng text. Với Prometheus text `0.0.4`:

- Các dòng được mã hóa **UTF-8** và phân cách bằng **LF (`\n`)**; dòng cuối **phải kết thúc bằng LF**. Không yêu cầu có dấu `# EOF`.
- `Content-Type` cho biết parser nên dùng. Ví dụ thông dụng là `text/plain; version=0.0.4; charset=utf-8`.
- Các dòng trống được bỏ qua; một dòng bắt đầu bằng `#` (sau các ký tự trắng) là comment, trừ những dòng metadata được nhận biết như `# HELP` và `# TYPE`.
- Một response có thể chứa nhiều metric families, mỗi family gồm phần metadata và những sample tương ứng.

**Điểm phiên bản:** Từ Prometheus 3.0, scrape target cần trả `Content-Type` hợp lệ để parser xác định giao thức; header thiếu, sai hoặc không được hỗ trợ có thể khiến scrape thất bại. Trên các bản Prometheus hỗ trợ, `fallback_scrape_protocol` là tùy chọn khắc phục có kiểm soát cho target legacy không gửi header đúng; ưu tiên sửa exporter thay vì phụ thuộc fallback. Khi triển khai thật, tham khảo cấu hình của **phiên bản Prometheus đang chạy**, vì danh sách giao thức và thứ tự thương lượng có thể đổi.

**HTTP thành công chưa đủ:** status `200` mà body sai cú pháp vẫn có thể là một lần scrape thất bại. Ngược lại, nhận được nội dung có vẻ đúng khi dùng trình duyệt chưa chứng minh Prometheus sẽ giải mã đúng nếu header khác, service discovery chỉ tới URL khác hoặc nhãn bị relabel.

### Những tham số có liên quan tới đường truyền

| Yếu tố | Vai trò | Lưu ý |
| --- | --- | --- |
| `metrics_path` | Đường dẫn truy xuất, mặc định là `/metrics` | Có thể tùy biến, phải khớp exporter |
| `scheme` | `http` hay `https` | Với HTTPS cần TLS phù hợp |
| `scrape_interval` | Tần suất yêu cầu scrape | Không quyết định kiểu dữ liệu |
| `scrape_timeout` | Hạn chờ một lần scrape | Không được vượt quá interval |
| `Accept` | Prometheus quảng bá các định dạng có thể nhận | Exporter nên trả đúng định dạng và `Content-Type` đã chọn |
| `Content-Encoding` | Nén body, ví dụ `gzip` khi thương lượng | Không đồng nghĩa với `Content-Type` |
| `Content-Type` | Cho biết cách parse dữ liệu | Đặc biệt quan trọng với Prometheus 3.x |

## 3. Cấu trúc cơ bản của một dòng sample

Trong Prometheus text `0.0.4`, dạng phổ biến là:

```text
metric_name{label_a="value_a",label_b="value_b"} sample_value [timestamp_ms]
```

Dấu ngoặc vuông `[timestamp_ms]` ở đây chỉ ký hiệu “tùy chọn” khi diễn giải cú pháp; **không xuất ra dấu ngoặc vuông** trong body thực.

Một số ví dụ:

```text
demo_queue_depth 0
demo_active_connections{service="checkout"} 9
demo_http_requests_total{method="POST",code="201"} 128
demo_temperature_celsius{location="room-a"} 23.75
demo_exchange_ratio 1.2e-3
demo_sample_with_timestamp{instance="demo"} 42 1700000000000
```

| Thành phần | Ý nghĩa | Quy tắc |
| --- | --- | --- |
| `metric_name` | Tên phép đo | Ví dụ `demo_http_requests_total` |
| `{...}` | Nhãn tùy chọn | Từng cặp `name="value"`; thứ tự các cặp không tạo ra series mới |
| `sample_value` | Giá trị số | Số nguyên, số thực, dạng khoa học, một số giá trị đặc biệt |
| `timestamp_ms` | Timestamp do nguồn tự gán, tùy chọn | Số nguyên `int64` **mili giây kể từ Unix epoch**, không phải giây |
| Kết thúc dòng | Kết thúc một sample | LF; một sample trên một dòng |

**Cặp name + label set** là khóa của time series. Ví dụ hai dòng bên dưới mô tả **cùng một series** vì chỉ đổi thứ tự nhãn:

```text
demo_http_requests_total{method="GET",code="200"} 100
demo_http_requests_total{code="200",method="GET"} 101
```

Không được dùng cả hai trong cùng một lần exposition: chúng tạo **sample trùng series tại cùng scrape**. Hành vi ingest của định dạng khi trùng tổ hợp tên metric và nhãn là không xác định; cần sửa exporter. Việc thay `code="200"` thành `code="500"` lại tạo ra series khác.

### Tên và nhãn là cấu trúc dữ liệu, không phải chú thích

Nhìn vào dòng:

```text
demo_payment_total{status="ok",region="ap-southeast-1"} 640
```

Tên metric xác định đại lượng “số lần thanh toán”; nhãn tạo các chiều phân tích. PromQL có thể lọc `{status="ok"}` hoặc tổng hợp `sum by (region) (...)`. Đặt một request ID mới vào nhãn cho mỗi sự kiện có thể làm **cardinality tăng theo lưu lượng**, dù `HELP` và `TYPE` vẫn đúng hoàn toàn về cú pháp.

## 4. `# HELP` — tài liệu hóa ý nghĩa metric family

Cú pháp:

```text
# HELP <metric_name> <help_text>
```

Ví dụ:

```text
# HELP demo_http_requests_total Total number of HTTP requests processed.
# TYPE demo_http_requests_total counter
demo_http_requests_total{method="GET",code="200"} 125
```

Những quy tắc chính của Prometheus text:

1. `HELP` là một directive metadata bắt đầu đúng `# HELP` (chữ hoa). Nội dung sau tên metric được coi là lời mô tả.
2. Một metric family được khai báo tối đa **một dòng `HELP`** trong cùng một exposition.
3. `HELP` nên giải thích **metric đo cái gì**, phạm vi và đơn vị khi cần; đừng chỉ nhắc lại tên metric bằng câu trống nghĩa.
4. Trong văn bản `HELP`, ký tự backslash phải được escape thành `\\`, và xuống dòng phải biểu diễn thành `\n`. Nội dung thực trong một directive vẫn phải là **một dòng vật lý**.
5. `HELP` nên được đặt cùng nhóm với các sample của metric và trước các sample; có thể đứng trước hoặc sau dòng `TYPE` miễn là nhóm metadata nằm trước samples.

Ví dụ một mô tả chứa backslash và xuống dòng:

```text
# HELP demo_file_errors_total Failed reads at C:\\data\\logs\nCounter resets when the process restarts.
# TYPE demo_file_errors_total counter
demo_file_errors_total{reason="permission"} 7
```

Trong mẫu text này, chuỗi `\n` là **hai ký tự backslash và n** trong response, không phải ngắt dòng ngay giữa directive. Khi client library sinh exposition, nó thường tự thực hiện escaping. Với text tự viết, cần tự đảm bảo đúng.

**Viết `HELP` tốt hơn:**

| Khai báo kém | Khai báo rõ hơn |
| --- | --- |
| “Requests” | “Total number of accepted HTTP requests since process start.” |
| “Duration” | “Duration of completed checkout operations in seconds.” |
| “Queue” | “Current number of jobs waiting in the payments queue.” |
| “Failures” | “Total failures grouped by normalized reason; counter resets on restart.” |

Metadata không xác nhận phép đo đã được tính đúng. Nếu ứng dụng tự gán Gauge bằng `0` khi dữ liệu nguồn lỗi, `HELP` không thể sửa sai logic; cần sửa instrumentation và thêm chỉ báo sức khỏe riêng.

## 5. `# TYPE` — khai báo loại metric

Cú pháp:

```text
# TYPE <metric_name> <metric_type>
```

Trong Prometheus text `0.0.4`, các giá trị type là:

| Giá trị `TYPE` | Hành vi mong đợi | Biểu thức truy vấn thường gặp |
| --- | --- | --- |
| `counter` | Đại lượng tích lũy chỉ tăng trong vòng đời process, trừ reset | `rate(...[5m])`, `increase(...[1h])` |
| `gauge` | Giá trị hiện tại có thể tăng hoặc giảm | Lọc, so sánh ngưỡng, `avg_over_time` |
| `histogram` | Phân bố quan sát, nhiều sample `_bucket`, `_sum`, `_count` cho classic histogram | `histogram_quantile` kết hợp bucket rates |
| `summary` | Tổng và số lần quan sát, có thể có các quantile phía client | `rate(..._count[5m])`, `rate(..._sum[5m])` |
| `untyped` | Không khai báo ngữ nghĩa loại đặc biệt | Cần tài liệu hợp đồng dữ liệu riêng |

**Quy tắc bắt buộc:**

- Mỗi metric family có tối đa **một dòng `TYPE`** trong một exposition.
- `TYPE` phải nằm **trước sample đầu tiên** thuộc family đó.
- Nếu không có `TYPE`, family được xem là `untyped` theo định dạng text legacy. Điều này không khẳng định dữ liệu thực sự là Gauge hay Counter.
- `TYPE` dùng chữ thường đúng theo danh sách trên. Ví dụ `Counter` hoặc `GAUGE` không phải tên type hợp lệ trong format này.
- Không được khai báo hai `TYPE` khác nhau cho cùng một tên trong một response.

Một mẫu thiếu `TYPE`:

```text
demo_unknown_value 42
```

Parser legacy có thể xem nó là `untyped`. Nhưng người dùng PromQL khó biết có nên dùng `rate()` hay không. Trong code mới, nên để client library khai báo type đúng ngay từ đầu.

### Tại sao chọn sai `TYPE` nguy hiểm dù parse vẫn chạy?

Ví dụ một counter được export thành Gauge có tên `demo_http_requests_total`. PromQL có thể vẫn chạy trên samples vì hàm được áp dụng cho giá trị chuỗi thời gian, nhưng ngữ nghĩa metric giờ bị mâu thuẫn: công cụ kiểm tra và người vận hành nhìn thấy type không khớp số đo. Ngược lại, khai báo `counter` cho hàng đợi có thể giảm sẽ khiến một số quy tắc dựa trên counter reset đưa ra diễn giải sai.

**Không sửa bằng cách đổi riêng dòng `TYPE` nếu code thu thập vẫn sai.** Hãy xác định đại lượng đo trước, rồi chỉnh loại metric, tên và quy tắc cập nhật cho nhất quán.

## 6. Quy tắc tên metric, nhãn và escape ký tự

### 6.1. Tên phổ biến và khả năng tương thích

Với các exporter và công cụ legacy, một tên metric thông thường thường tuân theo mẫu:

```text
[a-zA-Z_:][a-zA-Z0-9_:]*
```

Tên label thông thường thường tuân theo:

```text
[a-zA-Z_][a-zA-Z0-9_]*
```

Ví dụ:

- Tên metric hợp lệ kiểu truyền thống: `demo_http_requests_total`, `http_request_duration_seconds`.
- Tên label hợp lệ kiểu truyền thống: `method`, `status_code`, `region`.
- Tránh tạo nhãn bắt đầu bằng `__`; tiền tố này có ý nghĩa đặc biệt/nội bộ trong hệ sinh thái Prometheus.
- Dấu hai chấm trong tên metric thường được dành cho recording rules theo convention; metric ứng dụng nên ưu tiên các tên gọn, rõ và tương thích.

Các bản Prometheus hiện đại hỗ trợ **tên metric và label UTF-8 có cú pháp quoted**. Ví dụ theo tài liệu exposition:

```text
{"my.dotted.metric", "error.message"="Not Found"} 1
```

Điều này **không** có nghĩa mọi exporter, hệ thống remote storage hoặc pipeline trung gian đều tương thích với mọi tên UTF-8. Trong hệ thống hỗn hợp nhiều phiên bản, đặt tên theo quy ước ASCII phổ biến vẫn dễ bảo trì.

### 6.2. Giá trị label là chuỗi, phải escape đúng

Ví dụ đúng:

```text
# HELP demo_file_access_errors_total Total file access errors.
# TYPE demo_file_access_errors_total counter
demo_file_access_errors_total{path="C:\\logs\\app.log",error="Cannot open \"app.log\""} 1
```

Trong giá trị label:

| Ký tự cần biểu diễn | Cách viết trong exposition |
| --- | --- |
| Backslash thực `\` | `\\` |
| Dấu nháy kép `"` | `\"` |
| Xuống dòng thực | `\n` |

Sai sót thường gặp là chèn dấu nháy kép chưa escape vào trong giá trị label:

```text
# SAI: dấu " thứ hai kết thúc chuỗi quá sớm.
demo_file_access_errors_total{error="Could not open "app.log""} 1
```

Nếu dữ liệu người dùng có xuống dòng, không được in thẳng xuống dòng mới trong một label value; phải escape thành `\n`. Với các tên UTF-8 đặc biệt dạng quoted, cũng phải tuân thủ escaping tương ứng.

### 6.3. Nhãn phải ổn định và kiểm soát cardinality

Tên metric đúng và metadata đầy đủ vẫn có thể tạo hệ thống quá tải nếu label có quá nhiều giá trị:

```text
# KHÔNG NÊN: mỗi request sinh một series.
demo_http_requests_total{request_id="77b7...",user_id="customer-123"} 1

# NÊN: phân loại theo giá trị hữu hạn và hữu ích.
demo_http_requests_total{method="POST",code="200",route="/checkout/:id"} 1842
```

Với 20 instance, 5 method, 4 nhóm mã phản hồi, 30 route chuẩn hóa, một metric Counter có thể tạo tối đa khoảng `20 × 5 × 4 × 30 = 12.000` series nếu mọi tổ hợp xuất hiện. Với classic histogram có 8 bucket ranh giới (gồm `+Inf`), mỗi tổ hợp có thể phát thêm 8 bucket series, `_sum` và `_count`: khoảng `120.000` series cho phần histogram tương ứng. Số thực tế phụ thuộc các tổ hợp xuất hiện và cách đặt nhãn.

## 7. Giá trị số, timestamp và ý nghĩa “không có dữ liệu”

### 7.1. Các giá trị có thể biểu diễn

Prometheus text dùng cách parse số thực theo quy tắc `Go ParseFloat`. Những ví dụ sau minh họa cú pháp:

```text
demo_zero_gauge 0
demo_negative_gauge -3.5
demo_large_counter_total 1.23e6
demo_not_a_number NaN
demo_positive_infinity +Inf
demo_negative_infinity -Inf
```

Một sample mang `0` **khác** việc metric không có sample. `NaN`, `+Inf` và `-Inf` là những giá trị số đặc biệt có thể được biểu diễn, nhưng không nên dùng để “vá” dữ liệu nguồn không biết. Khi metric kỳ vọng bị thiếu hoặc scrape lỗi, hãy kiểm tra nguồn và trạng thái của target.

### 7.2. Timestamp tùy chọn và đơn vị

Ví dụ:

```text
demo_last_event_value 13 1700000000000
```

Giá trị cuối là timestamp **mili giây**, tính từ Unix epoch. Đây là một số minh họa, không phải giờ hiện tại. Không được nhầm với timestamp Unix tính theo **giây** mà nhiều thư viện ứng dụng sử dụng.

**Khuyến nghị thực hành:** Đối với metric xuất qua scrape thường xuyên, nên để **Prometheus gán timestamp tại thời điểm scrape**, tức là không xuất timestamp tường minh. Nguồn tự ghi timestamp có thể gặp các vấn đề như đồng hồ máy sai, mẫu cũ, tương lai, ngoài thứ tự hoặc chuỗi ngừng cập nhật.

Một số exporter đặc biệt cần timestamp nguồn. Khi đó:

- Kiểm tra đồng bộ thời gian và ý nghĩa timestamp.
- Hiểu cấu hình `honor_timestamps`: ở scrape config, khi bật (thông thường là mặc định), Prometheus tôn trọng timestamp exporter cung cấp; nếu tắt, nó dùng timestamp scrape thay cho timestamp được công bố.
- Không dùng cùng một timestamp cho nhiều giá trị khác nhau của một series trong cùng scrape.
- Theo dõi số liệu bị từ chối do out-of-order/duplicate nếu có đường ingest khác nhau.

**Staleness:** Nếu exporter ngừng xuất một series, Prometheus có cơ chế đánh dấu series cũ không còn hiện hành. Không thể coi giá trị cuối cùng là trạng thái hiện tại vô hạn. Khi xem dữ liệu lịch sử bằng range query vẫn có thể thấy những sample cũ trước thời điểm biến mất.

## 8. Dữ liệu của các loại metric trong text exposition

### 8.1. Counter và Gauge

```text
# HELP demo_http_requests_total Total HTTP requests since process start.
# TYPE demo_http_requests_total counter
demo_http_requests_total{method="GET",code="200"} 1205
demo_http_requests_total{method="GET",code="500"} 18

# HELP demo_inflight_requests Requests currently being processed.
# TYPE demo_inflight_requests gauge
demo_inflight_requests 3
```

Counter phản ánh số lần tích lũy, có thể reset khi restart process. Trong PromQL, thường dùng:

```promql
sum by (code) (rate(demo_http_requests_total[5m]))
```

Gauge biểu diễn trạng thái tại thời điểm scrape, có thể tăng/giảm:

```promql
demo_inflight_requests > 100
```

Không nên lấy `rate()` của Gauge chỉ vì Gauge có nhiều sample, trừ khi có chủ đích phù hợp với ngữ nghĩa phép đo. Nếu cần tốc độ thay đổi một Gauge, có các hàm khác như `deriv()` và cần hiểu giả thiết của từng hàm.

### 8.2. Classic Histogram

Một histogram ghi số quan sát trong các **bucket cộng dồn**, đồng thời xuất tổng và số lần quan sát:

```text
# HELP demo_request_duration_seconds Duration of completed requests in seconds.
# TYPE demo_request_duration_seconds histogram
demo_request_duration_seconds_bucket{route="/checkout",le="0.1"} 42
demo_request_duration_seconds_bucket{route="/checkout",le="0.5"} 90
demo_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 100
demo_request_duration_seconds_sum{route="/checkout"} 26.5
demo_request_duration_seconds_count{route="/checkout"} 100
```

Ở đây:

- `le` là giới hạn trên của bucket; các bucket là **cộng dồn**, nên `le="0.5"` bao gồm 42 request đã nằm trong `le="0.1"`.
- Histogram **phải có bucket `le="+Inf"`**; giá trị bucket này bằng `_count` (100 trong ví dụ).
- Bucket và summary quantile trong legacy text phải được trình bày theo **thứ tự tăng dần giá trị số**.
- `_sum` = 26.5 giây là tổng thời lượng đã quan sát, `_count` = 100 là số request; thời lượng trung bình minh họa là 0,265 giây nếu các quan sát thuộc cùng phân bố.
- Một classic histogram sinh **nhiều time series** cho cùng tập nhãn; số bucket càng nhiều, chi phí sample/cardinality càng cao.

Truy vấn tính phân vị p95 qua buckets (cần đủ sample trong cửa sổ):

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(demo_request_duration_seconds_bucket[5m])
  )
)
```

Đối với classic histogram, giữ nhãn `le` khi tổng hợp để `histogram_quantile` biết ranh giới bucket. Hàm làm việc với dữ liệu mẫu đã ghi; metadata `TYPE` giúp xác định family, nhưng không tạo bucket còn thiếu.

### 8.3. Summary

```text
# HELP demo_rpc_duration_seconds Duration of completed RPC calls.
# TYPE demo_rpc_duration_seconds summary
demo_rpc_duration_seconds{quantile="0.5"} 0.12
demo_rpc_duration_seconds{quantile="0.9"} 0.37
demo_rpc_duration_seconds{quantile="0.99"} 0.81
demo_rpc_duration_seconds_sum 15.1
demo_rpc_duration_seconds_count 80
```

Summary có `_sum`, `_count` và **có thể** xuất các series `quantile="..."` do client tính từ phía ứng dụng. Tính hỗ trợ quantile khác nhau giữa các client libraries; không phải summary nào cũng xuất quantile. Các quantile được tổng hợp sẵn tại client **không được cộng trung bình trực tiếp** qua nhiều instance để tạo phân vị toàn cục chính xác.

### 8.4. Native histograms và định dạng khác

Prometheus cũng hỗ trợ **native histograms**. Chúng không nhất thiết hiện dưới dạng tập dòng `_bucket{le="..."}` cổ điển trong một trang text đơn giản: các định dạng hỗ trợ cấu trúc dữ liệu phong phú như Prometheus protobuf có thể biểu diễn native histogram trong một sample tổng hợp.

Điều đó nhắc người vận hành hai việc: endpoint có thể được xuất theo nhiều giao thức qua HTTP content negotiation, và **không nên kết luận toàn bộ khả năng của exporter chỉ bằng một ví dụ body text**. Với một hệ thống dùng native histogram, hãy đối chiếu phiên bản Prometheus, client library và giao thức scrape thực sự được chọn.

## 9. Ví dụ hoàn chỉnh: một response hợp lệ và cách đọc

Đây là một body Prometheus text `0.0.4` hoàn chỉnh, đủ để thử phân tích thủ công:

```text
# HELP demo_http_requests_total Total HTTP requests since the process started.
# TYPE demo_http_requests_total counter
demo_http_requests_total{method="GET",code="200"} 1205
demo_http_requests_total{method="GET",code="500"} 18
demo_http_requests_total{method="POST",code="201"} 411

# HELP demo_inflight_requests Current requests being processed.
# TYPE demo_inflight_requests gauge
demo_inflight_requests{service="checkout"} 3

# HELP demo_request_duration_seconds Duration of completed HTTP requests.
# TYPE demo_request_duration_seconds histogram
demo_request_duration_seconds_bucket{route="/checkout",le="0.1"} 42
demo_request_duration_seconds_bucket{route="/checkout",le="0.5"} 90
demo_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 100
demo_request_duration_seconds_sum{route="/checkout"} 26.5
demo_request_duration_seconds_count{route="/checkout"} 100
```

Giải thích từng phần:

| Dòng | Ý nghĩa |
| --- | --- |
| `# HELP demo_http_requests_total ...` | Mô tả counter tổng request |
| `# TYPE demo_http_requests_total counter` | Khai báo loại counter cho family |
| Ba dòng `demo_http_requests_total{...}` | Ba series khác nhau do các bộ nhãn khác nhau |
| `demo_inflight_requests{service="checkout"} 3` | Một Gauge bằng 3 tại thời điểm quan sát |
| `# TYPE demo_request_duration_seconds histogram` | Khai báo family histogram |
| `_bucket{le="0.1"}` và `_bucket{le="0.5"}` | Các bucket cộng dồn theo ngưỡng |
| `_bucket{le="+Inf"} 100`, `_count ... 100` | Tổng số quan sát phù hợp |
| `_sum ... 26.5` | Tổng thời lượng quan sát bằng giây |

**Điểm cần tránh:** Không thêm `# TYPE demo_request_duration_seconds_bucket counter` vào trong cùng exposition chỉ vì bucket có giá trị tăng. Những sample `_bucket`, `_sum`, `_count` thuộc về **metric family histogram** đã khai báo. Việc tự khai báo các family mâu thuẫn có thể tạo lỗi hoặc khiến hệ thống mất đúng ngữ nghĩa.

Mặc dù exporter trả ba series Counter, đây **không phải ba metric names khác nhau**. Chúng cùng một metric family và được phân biệt bằng label set; Prometheus giữ chúng thành ba time series trong TSDB.

## 10. Prometheus text `0.0.4`, OpenMetrics `1.0` và protobuf

Định dạng truyền qua HTTP không chỉ có một dạng text duy nhất. Khi cần đọc lỗi scrape, trước hết hãy phân biệt **giao thức hiện đang được thương lượng**.

| Tiêu chí | Prometheus text `0.0.4` | OpenMetrics text `1.0.0` | Prometheus protobuf |
| --- | --- | --- | --- |
| Tính chất | Văn bản dòng, thường đọc được bằng `curl` | Văn bản dòng nhưng có quy tắc schema chặt hơn | Binary chứa protobuf MetricFamily |
| HTTP media type | `text/plain; version=0.0.4` | `application/openmetrics-text; version=1.0.0` | `application/vnd.google.protobuf` kèm tham số định dạng |
| Metadata | `# HELP`, `# TYPE` | `# HELP`, `# TYPE`, có thêm `# UNIT` | Các trường metadata trong schema |
| Kết thúc body | Dòng cuối kết thúc LF; **không cần `# EOF`** | **`# EOF`** kết thúc exposition | Theo framing protobuf |
| Exemplar | Không có cú pháp exemplar trong text `0.0.4` | Có thể biểu diễn exemplars | Có trường tương ứng theo schema |
| Native histogram | Không mô tả đầy đủ cấu trúc native bằng classic text 0.0.4 | Hỗ trợ tính năng theo phiên bản/đặc tả | Thường phù hợp cho dữ liệu histogram phong phú |

### 10.1. Ví dụ OpenMetrics 1.0

Một response OpenMetrics text `1.0.0` phải dùng media type tương ứng và dấu kết thúc `# EOF`:

```http
HTTP/1.1 200 OK
Content-Type: application/openmetrics-text; version=1.0.0; charset=utf-8

# HELP demo_queue_delay_seconds Time spent waiting in the queue.
# TYPE demo_queue_delay_seconds gauge
# UNIT demo_queue_delay_seconds seconds
demo_queue_delay_seconds 0.23
# EOF
```

`# UNIT` mô tả đơn vị (trong trường hợp này là `seconds`) và phải nhất quán với tên/đại lượng đo. Không áp dụng `# UNIT` và `# EOF` theo kiểu OpenMetrics vào ví dụ Prometheus text `0.0.4` rồi cho rằng hai định dạng giống nhau.

**Khác biệt thường gặp với Counter trong OpenMetrics 1.0:** metric family metadata có thể dùng **tên gốc**, còn dòng sample có hậu tố `_total`:

```text
# HELP demo_calls Number of completed calls.
# TYPE demo_calls counter
demo_calls_total 7
# EOF
```

Trong **Prometheus text 0.0.4**, để minh họa cùng số liệu theo cách thông dụng, metadata khớp với tên metric đã xuất:

```text
# HELP demo_calls_total Number of completed calls.
# TYPE demo_calls_total counter
demo_calls_total 7
```

Quy tắc suffix/MetricFamily này thay đổi trong **OpenMetrics 2.0** (đặc tả đang ở trạng thái thử nghiệm tại thời điểm tham khảo): metadata MetricFamily và tên metric phải khớp chính xác hơn, không còn cơ chế ngầm loại suffix giống OpenMetrics 1.0. **Không dùng một quy tắc tên Counter duy nhất cho mọi giao thức**; hãy xác định version đang xuất và chọn client library tương thích.

### 10.2. Không đoán giao thức từ vài dòng sample

Prometheus có thể gửi `Accept` để đề nghị các định dạng như `OpenMetricsText1.0.0`, `PrometheusText0.0.4` hoặc `PrometheusProto` theo khả năng của exporter và cấu hình `scrape_protocols`. Một client library có thể trả response khác nhau cho các request có `Accept` khác nhau.

Vì thế:

- Khi debug, xem **cả HTTP response headers lẫn body**.
- Nếu đầu ra protobuf, nội dung binary không đọc được bằng cách nhìn text; dùng công cụ giải mã phù hợp.
- Nếu đang kiểm tra một endpoint thủ công bằng `curl`, kết quả chưa chắc cùng định dạng với lần scrape thực của Prometheus.
- Với Prometheus 3.x, không bỏ qua lỗi `Content-Type`. Các phiên bản có `fallback_scrape_protocol` có thể tạm thích nghi với exporter cũ, nhưng cấu hình đó phải khớp đúng định dạng thực tế.

## 11. Quy tắc thứ tự, nhóm và tính duy nhất

Một exporter có thể có nhiều metric families trong cùng response. Để body dễ đọc và tương thích:

1. Đặt `# HELP` và `# TYPE` của một metric family **trước các sample** thuộc family đó. `# TYPE` bắt buộc phải nằm trước sample đầu tiên.
2. Giữ toàn bộ sample của **cùng metric family** trong **một nhóm liên tiếp**. Các family có thể xuất hiện theo thứ tự bất kỳ.
3. Giữ thứ tự sample ổn định giữa các lần scrape khi làm được mà không tạo chi phí lớn. Điều này giúp diff và chẩn đoán.
4. Với **classic histogram**, xuất các bucket theo thứ tự `le` tăng dần và có bucket cuối `+Inf`; với **summary**, sắp quantile theo thứ tự tăng dần.
5. Không xuất hai sample trùng **metric name + label set** trong cùng exposition; thứ tự nhãn không làm chúng khác nhau.
6. Không khai báo hai dòng `HELP` hoặc hai dòng `TYPE` cho cùng family.
7. Kết thúc response bằng LF. Không đặt dòng sample bừa sau `# EOF` nếu dùng OpenMetrics.

### Một số ví dụ sai cần nhận diện

**Sai: TYPE xuất sau sample**

```text
demo_jobs_total 12
# TYPE demo_jobs_total counter
```

**Sai: TYPE không nằm trong tập type được hỗ trợ của text 0.0.4**

```text
# TYPE demo_temperature_celsius Counter
demo_temperature_celsius 24.5
```

**Sai: trùng series trong cùng lần scrape**

```text
# TYPE demo_queue_depth gauge
demo_queue_depth{queue="payments",region="ap"} 4
demo_queue_depth{region="ap",queue="payments"} 5
```

**Sai: classic histogram thiếu bucket +Inf, đồng thời count không có nguồn đối chiếu**

```text
# TYPE demo_job_latency_seconds histogram
demo_job_latency_seconds_bucket{le="0.1"} 2
demo_job_latency_seconds_bucket{le="1"} 4
demo_job_latency_seconds_count 6
demo_job_latency_seconds_sum 0.8
```

**Sai: label value có dấu nháy kép chưa escape**

```text
demo_errors_total{message="Unexpected "quote""} 2
```

**Có thể parse nhưng khó vận hành: không có metadata**

```text
foo 42
```

Trường hợp cuối không phải lỗi cú pháp tuyệt đối trong legacy text. Nhưng `foo` và `42` không cho biết đây là counter, gauge, đơn vị hay điều kiện reset. Một hợp đồng metric tốt nên mô tả đầy đủ các khía cạnh đó.

## 12. Thực hành: tự tạo endpoint bằng client library

Thay vì tự ghép từng dòng text trong ứng dụng production, nên sử dụng **Prometheus client library**. Thư viện thường quản lý escaping, metadata, nhãn, thread safety, định dạng và timestamp tốt hơn. Lab dưới đây dùng Python và `prometheus-client`.

### Bước 1 — Cài thư viện trong môi trường thử nghiệm

```bash
python -m pip install prometheus-client
```

Tạo file `metadata_demo.py` (tại máy hoặc VM thử nghiệm, ngoài các thư mục mã nguồn production):

```python
import time
from prometheus_client import Counter, Gauge, Histogram, start_http_server

requests_total = Counter(
    "demo_http_requests_total",
    "Total number of simulated HTTP requests.",
    ["method", "code"],
)
inflight = Gauge(
    "demo_inflight_requests",
    "Simulated requests currently being handled.",
)
request_duration = Histogram(
    "demo_request_duration_seconds",
    "Duration of simulated HTTP requests in seconds.",
    buckets=(0.01, 0.05, 0.1, 0.5, 1.0),
)

def main():
    start_http_server(8000)
    print("Metrics endpoint: http://127.0.0.1:8000/metrics")

    while True:
        inflight.inc()
        try:
            with request_duration.time():
                time.sleep(0.03)
                requests_total.labels(method="GET", code="200").inc()
        finally:
            inflight.dec()
        time.sleep(1)

if __name__ == "__main__":
    main()
```

Chạy:

```bash
python metadata_demo.py
```

Ví dụ cố tình tạo các request “giả” trong vòng lặp để có dữ liệu ngay, **không phải một HTTP server ứng dụng thực** ngoài server `/metrics` do `start_http_server` tạo. Counter tăng khoảng mỗi giây, Gauge `inflight` biến thiên, Histogram quan sát thời lượng sleep.

**Không suy ra mẫu xuất ra sẽ giống hệt bảng ví dụ trước:** client library có thể bổ sung metric runtime như `python_gc_*`, `process_*`, metric `_created` và có thể thay đổi chi tiết serialization theo phiên bản hoặc giao thức thương lượng. Các giá trị cũng tăng theo thời gian.

### Bước 2 — Xem HTTP headers và body

Trên Linux/macOS/WSL:

```bash
curl -i http://127.0.0.1:8000/metrics
```

Trên Windows PowerShell, dùng `curl.exe` để tránh nhầm alias ở một số phiên bản:

```powershell
curl.exe -i http://127.0.0.1:8000/metrics
```

Tìm các phần:

```text
# HELP demo_http_requests_total ...
# TYPE demo_http_requests_total counter
demo_http_requests_total{method="GET",code="200"} ...

# HELP demo_inflight_requests ...
# TYPE demo_inflight_requests gauge
demo_inflight_requests ...

# HELP demo_request_duration_seconds ...
# TYPE demo_request_duration_seconds histogram
demo_request_duration_seconds_bucket{le="..."} ...
demo_request_duration_seconds_sum ...
demo_request_duration_seconds_count ...
```

Cần nhớ: những dấu `...` trong block trên là **chỗ trống mô tả** để người học tìm cấu trúc, không phải dữ liệu exposition hợp lệ để đưa vào parser.

### Bước 3 — Kiểm tra định dạng bằng `promtool`

Nếu đã cài `promtool` tương thích với Prometheus của lab, trên shell thông thường:

```bash
curl -fsS http://127.0.0.1:8000/metrics | promtool check metrics
```

Có thể xem thêm phân tích cardinality khi công cụ hỗ trợ:

```bash
curl -fsS http://127.0.0.1:8000/metrics | promtool check metrics --extended
```

Công cụ đọc exposition từ **stdin**. Nó có thể báo lỗi parse, kiểm tra quy ước naming và lint metrics theo phiên bản. **Một kết quả lint thành công không chứng minh giá trị nghiệp vụ đúng**, cũng không đảm bảo scrape sau relabeling/qua mạng sẽ thành công.

Nếu parser báo lỗi, hãy ghi lại **body và `Content-Type` thực tế** trong cùng request. Không lấy output text cũ từ máy khác để kết luận một target hiện tại vẫn hợp lệ.

### Bước 4 — Để Prometheus scrape endpoint

Nếu Prometheus chạy **cùng host**, có thể thêm job sau vào `prometheus.yml` đang dùng trong lab:

```yaml
scrape_configs:
  - job_name: metadata-demo
    scrape_interval: 10s
    static_configs:
      - targets: ["127.0.0.1:8000"]
        labels:
          env: lab
```

Đây là đoạn cấu hình **minh họa của một job**. Nếu file đã có `scrape_configs:`, hãy thêm phần `- job_name: ...` vào danh sách hiện hữu, **không tạo khóa `scrape_configs` thứ hai**.

Nếu Prometheus ở **Docker container** còn Python script chạy trên host, `127.0.0.1` trong container trỏ về container đó, nên không kết nối tới Python host. Hãy chọn hostname/IP mà container thật sự truy cập được (ví dụ cơ chế host gateway phù hợp Docker Desktop/Linux), kiểm tra mạng, rồi chỉnh `targets`. Nếu Prometheus và app chạy hai service cùng Compose network, dùng tên service của exporter.

Kiểm tra cú pháp file:

```bash
promtool check config prometheus.yml
```

Sau khi reload/restart cấu hình bằng quy trình của lab, mở **Status → Targets** để thấy job `metadata-demo`; truy vấn:

```promql
up{job="metadata-demo"}
demo_http_requests_total{job="metadata-demo"}
demo_inflight_requests{job="metadata-demo"}
demo_request_duration_seconds_count{job="metadata-demo"}
```

Đợi đủ hai mẫu counter trong cửa sổ rồi thử:

```promql
rate(demo_http_requests_total{job="metadata-demo"}[1m])
```

Nếu `up=1` nhưng một metric ứng dụng thiếu, hãy xem lại exporter, tên, label selectors và metric relabeling. Nếu `up=0`, kiểm tra target, network, status HTTP, `Content-Type` và lỗi parse trong giao diện Targets/logs.

## 13. Kiểm tra metadata bằng HTTP API của Prometheus

Prometheus cung cấp HTTP API để xem metadata mà nó nhận được từ targets. Hai endpoint liên quan:

**Metadata tổng hợp theo tên metric:**

```http
GET /api/v1/metadata?metric=demo_http_requests_total
```

Ví dụ dùng `curl`:

```bash
curl -G http://127.0.0.1:9090/api/v1/metadata \
  --data-urlencode 'metric=demo_http_requests_total'
```

Một response minh họa có dạng:

```json
{
  "status": "success",
  "data": {
    "demo_http_requests_total": [
      {
        "type": "counter",
        "help": "Total number of simulated HTTP requests.",
        "unit": ""
      }
    ]
  }
}
```

**Metadata gắn với target:**

```bash
curl -G http://127.0.0.1:9090/api/v1/targets/metadata \
  --data-urlencode 'metric=demo_http_requests_total' \
  --data-urlencode 'match_target={job="metadata-demo"}'
```

API metadata có thể thay đổi giữa phiên bản và được đánh dấu tính năng đang phát triển trong tài liệu. `/api/v1/metadata` có thể chứa **nhiều mục metadata cho cùng tên** nếu các targets khác nhau công bố HELP/TYPE khác nhau. Điều này là một tín hiệu cần chuẩn hóa instrumentation chứ không phải cho phép hai định nghĩa ngữ nghĩa trái ngược cùng tồn tại.

**Phân biệt ba nguồn kiểm tra:**

| Câu hỏi | Nguồn kiểm tra phù hợp |
| --- | --- |
| Exporter đang xuất body và header gì? | `curl -i http://target:port/metrics` |
| Prometheus nhận được HELP/TYPE gì? | `/api/v1/metadata` hoặc `/api/v1/targets/metadata` |
| Prometheus đã ghi được những series và giá trị nào? | Truy vấn `/api/v1/query`/PromQL và xem `up`/Targets |

Đặc biệt, một metric có metadata không chứng minh luôn có sample hiện hành cho mọi label. Ngược lại, một series lịch sử còn tồn tại trong TSDB cũng không có nghĩa target đang được scrape tại thời điểm query.

## 14. Từ định dạng đầu ra đến recording/alerting rules và Grafana

Với định dạng đúng, dữ liệu thành các time series có thể truy vấn. Nhưng lỗi metadata và lỗi nhãn có hậu quả khác nhau:

- **Sai cú pháp body, header hoặc duplicate sample:** có thể làm scrape fail; `up` có thể về `0`, recording/alerting rules thiếu dữ liệu.
- **Không có dòng `# TYPE` nhưng sample hợp lệ:** parser legacy xem family là untyped; data vẫn có thể được ingest, nhưng tài liệu hóa và lint kém.
- **HELP mô tả sai:** query vẫn có thể trả số; người vận hành có thể diễn giải ngược đơn vị hoặc ý nghĩa.
- **Nhầm Counter/Gauge:** `rate()`, `increase()` hay alert threshold có thể cho quyết định nghiệp vụ sai.
- **Chèn nhãn động:** tạo hàng nghìn/hàng triệu series, tăng kích thước TSDB và chi phí query/rule.
- **Đổi tên metric hoặc label:** dashboard/recording rule đang truy vấn tên cũ có thể trở thành “No data” dù target vẫn `UP`.

Ví dụ quy tắc recording tổng tốc độ request:

```promql
sum by (job, code) (
  rate(demo_http_requests_total{job="metadata-demo"}[5m])
)
```

Dùng `rate` cho Counter và tính rate trước khi tổng hợp để xử lý reset của từng chuỗi. Nếu bạn quên thêm hậu tố `_total` trong selector, biểu thức thường trả vector rỗng, vì **PromQL không tự lấy mô tả từ HELP để đoán metric cần dùng**.

Một rule cảnh báo endpoint không scrape được:

```promql
up{job="metadata-demo"} == 0
```

Đây là tín hiệu lỗi scrape, **khác** với việc series ứng dụng bằng 0. Nếu target bị loại khỏi service discovery, `up{job="metadata-demo"}` có thể biến mất hoàn toàn; lúc đó cần kiểm tra hiện diện target theo ý định vận hành, ví dụ `absent(up{job="metadata-demo"})` nếu job bắt buộc luôn có target.

Grafana đọc dữ liệu qua Prometheus HTTP API; Grafana không trực tiếp đọc `HELP` trong body của exporter để vẽ từng sample. Metadata chính xác vẫn có ích cho autocomplete và tài liệu, nhưng **thiết kế dashboard phải dựa trên series và label set thực sự đang được scrape**.

## 15. Bảng chẩn đoán lỗi định dạng khi scrape

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên | Cách xử lý |
| --- | --- | --- | --- |
| HTTP 200 nhưng `up=0` | Body parse sai, duplicate sample, sai kiểu/format | Lấy HTTP header/body, xem `lastError` trong Targets, dùng `promtool check metrics` | Sửa exporter hoặc client library |
| `Content-Type` thiếu hoặc lạ trên Prometheus 3.x | Exporter cũ không gửi media type chuẩn | `curl -i /metrics` và cấu hình `scrape_protocols` | Sửa header; chỉ dùng fallback có kiểm soát |
| “expected float”, “invalid metric” | Dòng sample sai cú pháp, giá trị không phải số hoặc quote lỗi | Khoanh dòng báo lỗi và xem ký tự escape | Sửa serializer; tránh nối chuỗi thủ công |
| “duplicate sample” / duplicate series | Hai dòng trùng metric name và label set, kể cả thứ tự nhãn đảo | Tập hợp tất cả sample trong một lần exposition | Đảm bảo một điểm dữ liệu cho mỗi series/scrape |
| “invalid TYPE” | Dùng `COUNTER`, sai chữ thường hoặc khai báo TYPE trễ | Kiểm tra directive và thứ tự | Đổi thành `counter` và chuyển metadata lên trước sample |
| Đã có sample nhưng API hiện `untyped` | Không khai báo `# TYPE` hoặc endpoint đang xuất không như dự kiến | `curl /metrics` và `/api/v1/metadata` | Định nghĩa type rõ trong client library |
| `HELP` có hai dòng cho một family | Hai collector đăng ký cùng tên, trùng metadata | Kiểm tra registry/exporters và body | Giải quyết đăng ký trùng |
| Histogram bị từ chối hoặc query percentile sai | Thiếu `le="+Inf"`, bucket không cộng dồn, thứ tự sai | Xem `_bucket`/`_count`/`_sum` | Sửa instrumentation của histogram |
| Grafana báo “No data” nhưng `up=1` | Label selector sai, metric chưa từng xuất, đổi tên/hậu tố | Query metric gốc, đọc body exporter | Điều chỉnh instrumentation/query |
| Kết quả `rate` bất thường | Metric không phải Counter, counter reset, timestamp sai hoặc quá ít sample | Xem TYPE, samples, scrape interval, cửa sổ | Sửa loại metric và cửa sổ PromQL |
| Số series tăng vọt sau thêm label | ID động hoặc tổ hợp nhãn quá lớn | `prometheus_tsdb_head_series`, metric cardinality | Chuẩn hóa route, giới hạn labels |
| Endpoint bình thường bằng `curl` nhưng scrape lỗi | Prometheus dùng mạng, URL, Accept/giao thức hoặc quyền khác | So sánh request từ cùng môi trường Prometheus | Sửa discovery, port, TLS, auth hoặc protocol |

### Runbook kiểm tra theo thứ tự

1. **Kiểm tra target:** trang Targets, giá trị `up`, thời điểm scrape gần nhất và lỗi cụ thể.
2. **Kiểm tra HTTP header từ đúng mạng:** dùng `curl -i` hoặc công cụ tương đương, xác minh status, `Content-Type`, body có bị HTML login page hay proxy error thay thế không.
3. **Kiểm tra định dạng:** dòng cuối có LF, `HELP`/`TYPE` có đúng tên và thứ tự, tất cả nhãn được quote, escaping đúng, không có duplicate series.
4. **Kiểm tra metadata và loại:** counter, gauge, histogram, summary có đúng ý nghĩa phép đo; histogram có bucket `+Inf` và `_count` nhất quán.
5. **Kiểm tra label và cấu hình scrape:** target relabeling hoặc metric relabeling có loại bỏ target/sample không; job, instance có khớp selectors không.
6. **Kiểm tra PromQL và recording rules:** metric tên thật có khớp selector; Counter có đủ mẫu để tính `rate`; rules có nạp và đánh giá thành công không.
7. **Kiểm tra chi phí:** số series, nhãn có cardinality cao, số samples mỗi scrape, thời gian thu thập và query.

Một số metric Prometheus có ích:

```promql
up{job="metadata-demo"}
scrape_duration_seconds{job="metadata-demo"}
scrape_samples_scraped{job="metadata-demo"}
scrape_samples_post_metric_relabeling{job="metadata-demo"}
prometheus_tsdb_head_series
```

`scrape_samples_scraped` cho biết số sample exporter được scraper đọc trước bước metric relabeling, còn `scrape_samples_post_metric_relabeling` là số sample còn sau bước đó; chúng giúp phát hiện việc rule metric relabeling đã loại bỏ phần lớn số liệu. Không dùng những metric này để thay thế việc kiểm tra metadata, đơn vị và ý nghĩa Counter/Gauge.

## 16. Bài tập: đọc một payload có vấn đề

Cho body sau, giả sử được trả về với header `Content-Type: text/plain; version=0.0.4; charset=utf-8`:

```text
# HELP shop_checkout_requests_total Number of checkout requests.
shop_checkout_requests_total{status="ok"} 98
# TYPE shop_checkout_requests_total counter

# HELP shop_queue_depth Jobs waiting in queue.
# TYPE shop_queue_depth Gauge
shop_queue_depth{queue="payments"} 3
shop_queue_depth{queue="payments"} 4

# HELP shop_latency_seconds A histogram of operation time.
# TYPE shop_latency_seconds histogram
shop_latency_seconds_bucket{le="0.5"} 9
shop_latency_seconds_bucket{le="1"} 12
shop_latency_seconds_count 14
shop_latency_seconds_sum 6.5
```

**Yêu cầu:** Tìm ít nhất bốn vấn đề; giải thích tại sao một endpoint có thể trả HTTP 200 mà Prometheus vẫn đánh giá scrape thất bại.

Gợi ý đáp án:

1. `# TYPE shop_checkout_requests_total counter` đặt **sau sample**, sai quy tắc thứ tự.
2. `# TYPE shop_queue_depth Gauge` viết hoa `Gauge`, không thuộc các tên type hợp lệ của legacy text.
3. Hai dòng `shop_queue_depth{queue="payments"}` trùng tên và tập nhãn trong cùng exposition.
4. Histogram thiếu bucket `le="+Inf"` và do đó không thể kiểm tra bucket cuối bằng `_count=14`.
5. Dù `HELP` có mặt, metadata không tự sửa được các lỗi cấu trúc và ngữ nghĩa khác.

### Sửa ví dụ

Một phiên bản phù hợp hơn:

```text
# HELP shop_checkout_requests_total Number of checkout requests.
# TYPE shop_checkout_requests_total counter
shop_checkout_requests_total{status="ok"} 98

# HELP shop_queue_depth Jobs waiting in queue.
# TYPE shop_queue_depth gauge
shop_queue_depth{queue="payments"} 4

# HELP shop_latency_seconds A histogram of operation time.
# TYPE shop_latency_seconds histogram
shop_latency_seconds_bucket{le="0.5"} 9
shop_latency_seconds_bucket{le="1"} 12
shop_latency_seconds_bucket{le="+Inf"} 14
shop_latency_seconds_sum 6.5
shop_latency_seconds_count 14
```

Việc sửa ví dụ chỉ xác nhận cấu trúc dữ liệu hợp lý hơn, chưa chứng minh số đo **98, 4, 14 và 6,5** phản ánh hệ thống thật. Production exporter phải lấy dữ liệu từ instrumentation và bảo đảm histogram buckets thực sự cộng dồn.

## 17. Bài tập tình huống: sai định dạng gây hiệu ứng dây chuyền

**Bối cảnh:** Deployment mới bổ sung exporter tự viết cho checkout. Sau rollout, Grafana không còn hiện tốc độ request, recording rule `job:checkout_requests:rate5m` rỗng và alert `up{job="checkout-exporter"} == 0` bắt đầu firing. Dev nói endpoint `/metrics` vẫn trả `200 OK`.

Hãy phân tích:

1. Vì sao “HTTP 200” chưa đủ chứng minh scrape thành công?
2. Nếu response có `Content-Type: application/json` nhưng body chứa Prometheus text, Prometheus 3.x có đọc như text được mặc định không?
3. Nếu body có `# TYPE checkout_requests_total counter` và hai sample cùng tên/nhãn, cần sửa lỗi nào?
4. Sau khi sửa format và `up=1`, vì sao recording rule dựa trên `rate(...[5m])` có thể còn rỗng một thời gian?
5. Khi exporter thêm `customer_id` vào nhãn để phân tích theo khách hàng, TSDB và Grafana có thể chịu hậu quả gì?

**Đáp án định hướng:**

1. Prometheus còn phải kiểm tra media type và parse toàn bộ metric samples; scrape thất bại dù HTTP đã trả 200.
2. Không nên kỳ vọng; hãy sửa `Content-Type` thành định dạng thật được hỗ trợ. Chỉ dùng fallback nếu có lý do tương thích và đã cấu hình chủ động.
3. Phải bảo đảm trong một lần exposition chỉ có **một sample cho mỗi metric name + label set**; `TYPE` đúng không hợp thức hóa sample trùng.
4. `rate` cần ít nhất hai sample trong cửa sổ, rule còn phụ thuộc `evaluation_interval` và lịch scrape; cần chờ đủ dữ liệu sau sự cố.
5. Cardinality tăng theo số khách hàng, kéo theo ingest/TSDB/query/rules tốn tài nguyên; nên thay bằng nhãn hữu hạn, chuẩn hóa route và dùng tracing/logs cho dữ liệu chi tiết theo request/customer.

## 18. Checklist trước khi đưa một exporter mới vào vận hành

- [ ] Endpoint trả HTTP response thành công, có `Content-Type` đúng với body.
- [ ] Dữ liệu dùng đúng encoding UTF-8, kết thúc mỗi dòng bằng LF, bao gồm dòng cuối.
- [ ] Mỗi family có `HELP` mô tả đúng đại lượng và `TYPE` đúng ngữ nghĩa, đặt trước samples.
- [ ] Không trùng `HELP`/`TYPE`, không trùng cặp metric name + label set trong một exposition.
- [ ] Label values được quote và escape đúng; không có newline thực bị chèn giữa value.
- [ ] Tên metric rõ nghĩa, hậu tố đơn vị/`_total` nhất quán với loại metric và giao thức.
- [ ] Classic histogram có bucket tăng dần, `+Inf` và `_count` tương ứng; summary quantiles có thứ tự hợp lệ nếu xuất.
- [ ] Hạn chế timestamp tường minh nếu không thực sự cần, tránh giá trị cũ và out-of-order.
- [ ] Không dùng label chứa ID động hoặc dữ liệu nhạy cảm; đã ước tính cardinality.
- [ ] `promtool check metrics` qua dữ liệu thật đạt kiểm tra cần thiết; các warning được xem xét.
- [ ] Targets trong Prometheus báo `UP`, metadata API hiển thị HELP/TYPE như mong đợi và PromQL truy vấn được dữ liệu.
- [ ] Recording/alerting rules và Grafana có tên metric, labels, khoảng thời gian phù hợp với số liệu được xuất.

## Tài liệu tham khảo

- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): Prometheus text `0.0.4`, `HELP`, `TYPE`, escaping, timestamps, histogram/summary và HTTP Content-Type.
- [Prometheus — Writing client libraries](https://prometheus.io/docs/instrumenting/writing_clientlibs/): yêu cầu với client libraries và cách tổ chức exposition.
- [Prometheus — Client libraries](https://prometheus.io/docs/instrumenting/clientlibs/): các SDK instrumentation theo ngôn ngữ.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming, đơn vị, nhãn và cardinality.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_protocols`, `fallback_scrape_protocol`, `honor_timestamps` và scrape jobs.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check metrics` và các kiểm tra liên quan.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): metadata theo metric và theo target.
- [OpenMetrics 1.0 specification](https://prometheus.io/docs/specs/om/open_metrics_spec/): `# UNIT`, `# EOF`, metadata, exemplars và naming.
- [OpenMetrics 2.0 Migration Guide](https://prometheus.io/docs/guides/open_metrics_2_0_migration/): thay đổi quan hệ tên MetricFamily và suffix, trạng thái phát triển của đặc tả mới.
