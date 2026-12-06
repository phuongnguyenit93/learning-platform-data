# Khởi tạo chuỗi có giá trị không và xử lý trường hợp phép đo chưa phát sinh

## 1. Vấn đề: “Chưa có sự kiện” khác với “Số đo bằng 0”

Trong Prometheus, mỗi chuỗi thời gian (time series) được định danh bằng **tên metric và toàn bộ tập nhãn**. Khi ứng dụng chưa tạo một chuỗi với tập nhãn cụ thể, Prometheus không có mẫu nào để đọc. Truy vấn cho chuỗi đó thường trả về **không có dữ liệu**, không tự sinh ra giá trị `0`.

Điều này đặc biệt quan trọng khi thiết kế metric cho dịch vụ ít lưu lượng, lỗi hiếm gặp hoặc tác vụ chạy theo lịch. Ví dụ một API vừa khởi động, chưa từng trả HTTP 500. Khi Grafana chạy:

```promql
api_http_requests_total{job="orders-api",outcome="error"}
```

Kết quả có thể là một trong hai trường hợp rất khác nhau:

- Ứng dụng **đã khởi tạo Counter** `outcome="error"` ở giá trị `0` và Prometheus đã scrape thành công: có một series mang giá trị `0`.
- Ứng dụng **chưa từng tạo series** `outcome="error"`: biểu thức trả về tập rỗng, dù thực tế chưa hề có lỗi.

Nếu dashboard diễn giải tập rỗng thành “hệ thống đang tốt”, nó có thể bỏ sót trường hợp **instrumentation bị lỗi hoặc target mất kết nối**. Nếu alerting rule chỉ so sánh số lỗi với ngưỡng, sự vắng mặt của chuỗi cũng có thể khiến rule không có kết quả và không kích hoạt.

Bài học thuộc phần **Thiết kế metric** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Chúng ta sẽ thiết kế hợp đồng metric cho ứng dụng/exporter, kiểm tra chuỗi trong luồng scrape → TSDB → PromQL, xây recording/alerting rules và dashboard Grafana, đồng thời tránh khởi tạo quá nhiều tổ hợp nhãn làm tăng cardinality.

## 2. Bốn trạng thái phải phân biệt

| Trạng thái | Ví dụ | Kết quả PromQL thường gặp | Diễn giải đúng |
| --- | --- | --- | --- |
| **Có sample bằng 0** | Counter khởi tạo cho `outcome="error"` ở 0 | Series hiện diện, giá trị `0` | Đã quan sát/khởi tạo số đo bằng 0 |
| **Chưa từng có series** | Chưa gọi `labels(...)` cho tổ hợp lỗi | Selector trả về tập rỗng | Chưa có dữ liệu cho tổ hợp này; chưa biết là thiếu sự kiện hay thiếu instrumentation |
| **Series cũ không còn hợp lệ** | Target dừng, tập nhãn đổi hoặc metric bị ngừng xuất | Instant query có thể không còn trả series | Dữ liệu cũ không khẳng định trạng thái hiện tại |
| **Scrape thất bại** | Timeout, lỗi kết nối, định dạng metrics sai | `up=0` cho target còn được theo dõi; dữ liệu nghiệp vụ không được cập nhật | Đường thu thập bị lỗi, không suy ra giá trị metric bằng 0 |

**Quy tắc thực hành:** chỉ xem **0** là một phép đo có ý nghĩa nếu metric được thiết kế và công bố cho trạng thái đó. Không thay mọi kết quả rỗng thành 0 trước khi xác minh **target có đang scrape được hay không** và **metric có được kỳ vọng luôn xuất hiện hay không**.

```mermaid
flowchart TD
    A["Truy vấn không thấy series mong đợi"] --> B{"Target còn được phát hiện?"}
    B -->|Không| C["Kiểm tra service discovery<br/>và target relabeling"]
    B -->|Có| D{"up == 1?"}
    D -->|Không| E["Kiểm tra scrape endpoint,<br/>timeout, mạng, parser"]
    D -->|Có| F{"Metric có phải luôn được<br/>khởi tạo theo hợp đồng?"}
    F -->|Có| G["Tìm lỗi instrumentation,<br/>nhãn hoặc metric relabeling"]
    F -->|Không| H["Chưa có sự kiện có thể hợp lệ:<br/>quyết định có cần pre-initialize"]
```

## 3. Vì sao Counter có nhãn thường chưa xuất hiện ở giá trị 0?

Giả sử API có Counter `api_http_requests_total` với các nhãn `route` và `outcome`. Mỗi tổ hợp như `route="/orders",outcome="error"` là **một series riêng**.

Với nhiều client library, khi khai báo **metric vector có nhãn**, thư viện chưa tự tạo mọi tổ hợp giá trị. Nó chỉ biết **tên nhãn**, chưa biết **những giá trị nào hợp lệ**. Một child series được tạo khi ứng dụng thực sự gọi hàm chọn nhãn (chẳng hạn `labels(...)`, `WithLabelValues(...)`) hoặc cập nhật nó.

Ví dụ trước khi có lỗi:

```text
# TYPE api_http_requests_total counter
api_http_requests_total{route="/orders",outcome="success"} 256

# Không nhất thiết có dòng:
# api_http_requests_total{route="/orders",outcome="error"} 0
```

Prometheus không thể tự đoán nên tạo `outcome="error"` cho route nào, vì có thể tồn tại hàng trăm route, mã lỗi hoặc trạng thái tùy nghiệp vụ. Series thiếu trong endpoint `/metrics` sẽ không được sinh tự động trong TSDB.

Với metric **không có nhãn**, một số thư viện khởi tạo ngay giá trị 0 khi đăng ký Counter. Với metric **có nhãn**, cần kiểm tra hành vi client library cụ thể. Đây là một khác biệt của **instrumentation**, không phải đặc tính ngầm định rằng Prometheus luôn tạo Counter bằng 0.

### Khởi tạo trước không đồng nghĩa phát sinh sự kiện

Nếu ứng dụng gọi `labels(route="/orders", outcome="error")` nhưng chưa tăng Counter, child series có thể đã được đăng ký ở giá trị 0. Sau các lần scrape thành công:

```text
10:00:00 api_http_requests_total{route="/orders",outcome="error"} 0
10:00:15 api_http_requests_total{route="/orders",outcome="error"} 0
10:00:30 api_http_requests_total{route="/orders",outcome="error"} 0
```

Đó là **một series với ba samples bằng 0**. Khi request lỗi đầu tiên đến lúc 10:00:37, Counter tăng lên 1; tại lần scrape kế tiếp, Prometheus ghi thêm sample `1` cho **cùng danh tính series**.

Trong vài giây đầu, kể cả Counter đã tồn tại tại 0, `rate(counter[5m])` vẫn cần **ít nhất hai mẫu trong cửa sổ** để tính tốc độ. Vì thế khởi tạo ở 0 không đảm bảo rằng biểu thức `rate()` có kết quả ngay sau lần scrape đầu tiên.

## 4. Ví dụ Python: pre-initialize các tổ hợp nhãn hữu hạn

Giả sử API có hai tuyến hợp lệ và chỉ cần phân loại kết quả thành `success` và `error`. Ta có thể khai báo tập route cố định, tạo đủ **bốn** Counter child ngay khi khởi động.

```python
from prometheus_client import Counter, start_http_server

REQUESTS = Counter(
    "api_http_requests_total",
    "Completed HTTP requests",
    ["route", "outcome"],
)

ROUTES = ("/orders", "/health")
OUTCOMES = ("success", "error")

def initialize_metrics():
    for route in ROUTES:
        for outcome in OUTCOMES:
            # Chọn child với bộ nhãn hợp lệ để khởi tạo giá trị 0.
            # Không gọi inc(): chưa có request nào xảy ra.
            REQUESTS.labels(route=route, outcome=outcome)

def record_request(route, success):
    # route phải là route template được router trả về.
    # Không truyền đường dẫn có ID, query string hoặc input người dùng.
    if route not in ROUTES:
        raise ValueError("Unknown route template")
    outcome = "success" if success else "error"
    REQUESTS.labels(route=route, outcome=outcome).inc()

if __name__ == "__main__":
    initialize_metrics()
    start_http_server(8000)
    # Khởi động HTTP server nghiệp vụ và gọi record_request()
    # từ middleware/router khi mỗi request đã xử lý xong.
```

Sau khi khởi tạo, `/metrics` có thể xuất (ngoài các metric mặc định của thư viện):

```text
# TYPE api_http_requests_total counter
api_http_requests_total{route="/orders",outcome="success"} 0
api_http_requests_total{route="/orders",outcome="error"} 0
api_http_requests_total{route="/health",outcome="success"} 0
api_http_requests_total{route="/health",outcome="error"} 0
```

Ở đoạn minh họa, `initialize_metrics()` tạo bốn child series mà **không ghi nhận request giả**. Khi dùng Counter trong Python client, tên exposition và metadata có thể có phần chuẩn hóa/hậu tố do client library xử lý; nên kiểm tra trực tiếp endpoint `/metrics` thay vì suy đoán từ tên biến trong mã.

### Cách làm tương đương với Go

Ý tưởng này không phụ thuộc Python. Trong client Go, với `CounterVec`, việc gọi `WithLabelValues(...)` cho một bộ nhãn hợp lệ thường tạo và đăng ký child ngay cả khi chưa gọi `Inc()`:

```go
// Giả sử requests là *prometheus.CounterVec đã được tạo và đăng ký.
for _, route := range []string{"/orders", "/health"} {
    for _, outcome := range []string{"success", "error"} {
        requests.WithLabelValues(route, outcome) // khởi tạo child tại 0
    }
}
```

Trong cả hai ngôn ngữ, cần thực hiện khởi tạo **trước hoặc lúc endpoint metrics sẵn sàng**, và kiểm tra hành vi thư viện/phiên bản đang dùng. Nếu hệ thống có nhiều process, mỗi process có thể có Counter riêng và cần chiến lược xuất metrics multiprocess phù hợp.

## 5. Những metric nào nên khởi tạo 0, metric nào không nên?

Quyết định phụ thuộc **ý nghĩa phép đo**, không phải mong muốn Grafana có một đường liên tục.

| Metric / tình huống | Có nên xuất `0` từ lúc khởi động? | Lý do |
| --- | --- | --- |
| Counter tổng request, lỗi, retry với tập nhãn hữu hạn | **Thường nên** | Chưa có sự kiện thì tổng tích lũy là 0; dễ phân biệt với lỗi xuất metric |
| Counter số job hoàn thành trong một loại job hợp lệ | **Thường nên** | Chưa hoàn thành job nào là 0, nếu worker đã sẵn sàng đo |
| Gauge số job đang xử lý | **Nên nếu có thể xác định** | Worker đã khởi tạo và thực tế không có job chạy thì 0 là đúng |
| Gauge chiều dài queue | **Chỉ khi đã đo được queue trống** | Nếu chưa kết nối queue, ghi 0 sẽ che khuất lỗi nguồn dữ liệu |
| Gauge dung lượng RAM | **Không tự đặt 0 khi chưa đo** | 0 byte RAM có thể là dữ liệu sai hoặc không có nghĩa |
| Gauge timestamp lần thành công gần nhất | **Không mặc định 0** | Unix epoch 0 không phải “chưa từng thành công”; làm sai tính tuổi sự kiện |
| Histogram latency với bucket cố định | **Có thể khởi tạo series có count=0** | Phản ánh chưa có quan sát; không đồng nghĩa đã đo được p95=0 ms |
| Summary với quantile phía client | **Không giả định quantile bằng 0** | Không có quan sát thì phân vị không có ý nghĩa; chỉ `_count` có thể bằng 0 |

### Cẩn thận với timestamp chưa từng có sự kiện

Ví dụ một pipeline chỉ chạy khi có dữ liệu. Để đo thời điểm **thành công cuối cùng**, ứng dụng có thể xuất:

```text
pipeline_last_success_timestamp_seconds{pipeline="invoice-import"} 1765000000
```

Nếu chưa từng thành công, **không nên tự tạo timestamp `0`** chỉ để Grafana nhìn thấy series. Truy vấn:

```promql
time() - pipeline_last_success_timestamp_seconds{pipeline="invoice-import"}
```

với giá trị 0 sẽ trả về số giây tính từ năm 1970, không phải “chưa có lần chạy”. Một thiết kế rõ nghĩa hơn có thể dùng:

- `pipeline_runs_total{result="success"}` khởi tạo bằng 0 để biết **chưa có lần chạy thành công**.
- `pipeline_last_success_timestamp_seconds` chỉ được tạo/cập nhật sau khi thật sự có một lần thành công.
- `up` cùng metric sức khỏe của pipeline để biết hệ thống giám sát đang thu thập được.

Lưu ý khi tiến trình restart: Counter có thể reset, còn gauge timestamp lưu trong RAM có thể mất nếu không có nguồn bền vững để khôi phục. Với tác vụ hiếm, không thể dựa vào việc một tiến trình luôn tồn tại để suy ra lịch sử dài hạn.

## 6. Histogram: count bằng 0 không cho ta percentile bằng 0

Khi chưa có request, một **classic histogram** đã được khởi tạo có thể xuất `_bucket`, `_sum` và `_count` đều bằng 0:

```text
# TYPE api_request_duration_seconds histogram
api_request_duration_seconds_bucket{route="/orders",le="0.1"} 0
api_request_duration_seconds_bucket{route="/orders",le="0.3"} 0
api_request_duration_seconds_bucket{route="/orders",le="1"} 0
api_request_duration_seconds_bucket{route="/orders",le="+Inf"} 0
api_request_duration_seconds_sum{route="/orders"} 0
api_request_duration_seconds_count{route="/orders"} 0
```

Những số 0 có nghĩa là **chưa có quan sát latency**, không phải mọi request đã xử lý trong 0 giây. Nếu chạy:

```promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(api_request_duration_seconds_bucket{job="orders-api"}[5m])
  )
)
```

thì ở cửa sổ không có quan sát, **p95 không có giá trị thống kê**; tùy dữ liệu và cách truy vấn, kết quả có thể là `NaN` hoặc không có kết quả. Tuyệt đối không kết luận “p95 = 0 ms” khi sample count bằng 0.

Có thể đo lưu lượng quan sát bằng:

```promql
sum by (route) (
  rate(api_request_duration_seconds_count{job="orders-api"}[5m])
)
```

Rồi chỉ hiển thị/cảnh báo p95 ở các nhóm có số lượng quan sát đủ ý nghĩa. Đối với **native histogram**, cùng nguyên tắc: mẫu histogram chứa count bằng 0 không có phân vị xác định. Native histogram không có một series số thực riêng cho mỗi giá trị `le`; công thức PromQL và khả năng hỗ trợ phụ thuộc kiểu histogram thực tế đang lưu.

## 7. Vì sao chỉ khởi tạo ở ứng dụng vẫn chưa đủ?

Đường đi của dữ liệu:

```mermaid
flowchart LR
    A["Ứng dụng<br/>khởi tạo child 0"] --> B["/metrics"]
    C["Discovery + target labels"] --> D["Scrape"]
    B --> D
    D --> E["metric_relabel_configs"]
    E --> F["TSDB: name + labels + samples"]
    F --> G["PromQL / recording rules"]
    G --> H["Grafana và alerting"]
```

**Khởi tạo tại nguồn** mới bảo đảm child có thể được xuất. Series chỉ có mặt trong TSDB sau khi Prometheus **scrape thành công và lưu mẫu**. Những nguyên nhân khiến nó vẫn vắng mặt:

1. Target không được service discovery tìm thấy hoặc bị `relabel_configs` loại bỏ trước scrape.
2. Scrape HTTP bị timeout, lỗi mạng, lỗi endpoint hoặc nội dung exposition không hợp lệ.
3. `metric_relabel_configs` loại metric hoặc xóa/đổi nhãn khiến selector cũ không còn khớp.
4. Ứng dụng chỉ khởi tạo một nhóm route nhưng request thuộc route chưa được đăng ký.
5. Prometheus chưa scrape đủ hai mẫu trong cửa sổ, nên `rate()` chưa có dữ liệu để tính.
6. Target/metric ngừng xuất và series cũ trở thành **stale**; instant query không còn xem mẫu cũ là trạng thái hiện tại.

Khi target còn tồn tại trong danh sách scrape, Prometheus tạo metric sức khỏe:

```promql
up{job="orders-api"}
```

`up=1` nói **scrape thành công**, không bảo đảm mọi metric nghiệp vụ đều được công bố. `up=0` nói **scrape thất bại**, không chứng minh API đã ngừng phục vụ request. Nếu target bị xóa khỏi service discovery, ngay cả series `up` có thể biến mất khỏi instant query; khi đó cần kiểm tra danh sách target và logic phát hiện thiếu target.

## 8. PromQL: truy vấn chuỗi vắng mặt và chuỗi có giá trị 0

Giả sử mọi instance của job `orders-api` **được yêu cầu** phải xuất Counter `api_http_requests_total` ít nhất cho một tổ hợp label.

### Chọn mẫu, phân biệt rỗng và bằng 0

```promql
# Selector: có series bằng 0 vẫn được trả về
api_http_requests_total{job="orders-api",outcome="error"}

# Chỉ lấy các series hiện có và có giá trị đúng bằng 0
api_http_requests_total{job="orders-api",outcome="error"} == 0

# Có bất kỳ series nào cho outcome này hay không?
absent(api_http_requests_total{job="orders-api",outcome="error"})
```

Phép so sánh `== 0` **lọc** các series hiện có; nó không tạo ra series từ kết quả rỗng. `absent(...)` trả về một vector đặc biệt với giá trị `1` khi **không có phần tử nào khớp**, và trả về tập rỗng khi ít nhất một phần tử tồn tại. Vì vậy `absent` phù hợp để kiểm tra **sự hiện diện**, không phải thay cho bộ đếm bằng 0.

### Kiểm tra thiếu dữ liệu trong một khoảng thời gian

```promql
# Không có sample nào của metric trên trong 10 phút gần đây?
absent_over_time(
  api_http_requests_total{job="orders-api",outcome="error"}[10m]
)
```

`absent_over_time` trả về `1` nếu **không có sample trong cả cửa sổ**, khác với `absent` đánh giá sự hiện diện ở thời điểm hiện tại. Tuy nhiên, kiểm tra trên chỉ áp dụng cho **toàn bộ selector**: nếu một instance còn xuất metric, biểu thức có thể không phát hiện instance thứ hai bị thiếu. Muốn giám sát **mỗi target**, cần nối kiểm tra hiện diện theo `job,instance`.

### Phát hiện từng target scrape được nhưng thiếu metric bắt buộc

```promql
(
  up{job="orders-api"} == 1
)
unless on (job, instance)
api_http_requests_total{job="orders-api"}
```

`unless` là phép toán tập hợp: trả về những series `up` đang có giá trị 1 mà **không có bất kỳ series Counter** tương ứng theo `job,instance`. Đây là truy vấn tốt khi hợp đồng instrumentation yêu cầu mỗi instance luôn xuất Counter, kể cả trước request đầu tiên.

Giới hạn cần hiểu: truy vấn không báo target có `up=0` vì phía trái chỉ chọn scrape thành công, cũng không phát hiện target bị xóa hẳn khỏi discovery. Những tình huống đó cần alert riêng.

## 9. Bổ sung 0 trong PromQL: khi nào đúng, khi nào che lỗi?

Một cách phổ biến để ép biểu đồ có 0 là:

```promql
sum(rate(api_http_requests_total{outcome="error"}[5m]))
or vector(0)
```

Cách này có thể giúp biểu đồ đơn lẻ hiển thị một điểm `0` nếu biểu thức bên trái trả rỗng. Nhưng `vector(0)` **không mang nhãn `job`, `instance`, `route`**. Nó không thể tự tạo một tập series đúng cho mọi route; nghiêm trọng hơn, nó có thể **che giấu sự cố scrape hoặc instrumentation** bằng cách vẽ 0 dù thực tế không có dữ liệu.

### Cách ưu tiên: khởi tạo tại nguồn

Với số loại lỗi hữu hạn, khởi tạo Counter ở 0 giúp các queries bình thường có kết quả sau khi Prometheus scrape đủ mẫu. Không phải thêm biểu thức fallback cho mọi dashboard.

### Nếu cần fallback, gắn nó với một metric nền có dữ liệu thật

Giả sử `api_http_requests_total` có nhãn `outcome="success"` và `outcome="error"`, và ít nhất một loại kết quả đang xuất. Để lấy **tốc độ lỗi theo job**, có thể dùng:

```promql
sum by (job) (
  rate(api_http_requests_total{job="orders-api",outcome="error"}[5m])
)
or on (job)
(
  0 * sum by (job) (
    rate(api_http_requests_total{job="orders-api"}[5m])
  )
)
```

Vế phải dùng tốc độ **tổng request thực sự đang có dữ liệu** làm tập nhãn nền; nhân 0 tạo series `0` cho mỗi `job` có kết quả tốc độ tổng. Phép `or on(job)` chỉ dùng giá trị nền khi không có series lỗi cùng `job` bên trái.

Ưu điểm so với `or vector(0)`: nó **không bịa ra một job hoàn toàn không có mẫu Counter**. Nhưng có các giới hạn:

- Nếu toàn bộ Counter không có dữ liệu hoặc chưa đủ hai mẫu để tính `rate()`, cả hai vế vẫn rỗng: đây thường là hành vi cần giữ.
- Nếu instrumentation lỗi và chỉ riêng series `outcome="error"` biến mất dù nó **phải luôn tồn tại**, fallback vẫn có thể khiến tốc độ lỗi được hiển thị thành 0. Vì vậy phải có kiểm tra **metric bắt buộc** song song.
- Ví dụ này dùng phép gộp **theo job**. Muốn fallback theo route hoặc instance, cả hai nhánh phải có **cùng khóa nhóm**, và metric nền phải hiện diện cho đúng các khóa cần hiển thị. Không thể dùng một `vector(0)` không nhãn để sinh hàng trăm route khác nhau.

**Lưu ý về `clamp_min(expr, 0)`:** hàm này chỉ giới hạn những **sample đã tồn tại**; nó **không tạo dữ liệu từ tập rỗng**. Vì thế `clamp_min` không phải giải pháp chung cho missing series.

## 10. Tính tỷ lệ lỗi: phải xét mẫu số bằng 0 và không có dữ liệu

Giả sử API chưa nhận request nào trong 5 phút. Counter đã khởi tạo, `rate(total[5m])` có thể bằng 0 khi có đủ samples. Khi tính:

```promql
sum(rate(api_http_requests_total{outcome="error"}[5m]))
/
sum(rate(api_http_requests_total[5m]))
```

ta có thể gặp phép chia **0/0**, dẫn đến `NaN`; đây không phải tỷ lệ lỗi 0%. Phải xác định **chính sách diễn giải “không có lưu lượng”**. Thường hợp lý hơn là biểu đồ hiển thị “N/A” hoặc bỏ điểm, và chỉ đánh giá SLO/error ratio khi lưu lượng đủ lớn.

Ví dụ tính error ratio theo job, có fallback cho numerator và điều kiện lưu lượng dương:

```promql
(
  (
    sum by (job) (
      rate(api_http_requests_total{job="orders-api",outcome="error"}[5m])
    )
    or on (job)
    (
      0 * sum by (job) (
        rate(api_http_requests_total{job="orders-api"}[5m])
      )
    )
  )
  /
  sum by (job) (
    rate(api_http_requests_total{job="orders-api"}[5m])
  )
)
and on (job)
(
  sum by (job) (
    rate(api_http_requests_total{job="orders-api"}[5m])
  ) > 0
)
```

Ở đây:

1. Nếu **có request, không có lỗi** và dữ liệu nền hợp lệ, tỷ lệ có thể bằng 0.
2. Nếu **không có request** (mẫu số bằng 0), điều kiện `> 0` lọc kết quả, tránh coi không có tải là một tỷ lệ lỗi có ý nghĩa.
3. Nếu **không có dữ liệu Counter**, biểu thức không tự tạo giá trị giả.

Với alert production, thêm điều kiện **lưu lượng tối thiểu** (chẳng hạn tổng request/giây lớn hơn một ngưỡng phù hợp) để tránh cảnh báo thiếu ổn định khi mẫu quá ít. Cũng cần alert `up` và thiếu Counter để không để truy vấn tỷ lệ lỗi che đi lỗi quan sát.

## 11. Recording rules và alerting rules theo hợp đồng dữ liệu

Thiết kế metric trước tiên phải trả lời: **Những series nào luôn phải tồn tại từ lúc ứng dụng sẵn sàng?** Nếu đã quy định rõ, có thể viết rule kiểm tra các series bị thiếu.

### Bộ rules minh họa

```yaml
groups:
  - name: orders-api-metrics
    interval: 30s
    rules:
      - record: job:api_http_requests:rate5m
        expr: |
          sum by (job) (
            rate(api_http_requests_total{job="orders-api"}[5m])
          )

      - alert: OrdersApiScrapeFailed
        expr: up{job="orders-api"} == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được {{ $labels.instance }}"

      - alert: OrdersApiCounterMissing
        expr: |
          (up{job="orders-api"} == 1)
          unless on (job, instance)
          api_http_requests_total{job="orders-api"}
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Target {{ $labels.instance }} đã scrape nhưng thiếu Counter"

      - alert: OrdersApiNoTargets
        expr: absent(up{job="orders-api"})
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Không tìm thấy target nào của orders-api"
```

Đây là **nội dung tệp rule**, cần được Prometheus tải qua `rule_files` và cấu hình Alertmanager để gửi thông báo. Cảnh báo `OrdersApiCounterMissing` chỉ kiểm tra **sự hiện diện của ít nhất một series Counter trên mỗi target**. Nếu hợp đồng yêu cầu từng `route,outcome` cụ thể, cần các phép kiểm tra riêng cho các tổ hợp đó, không thể suy ra chúng chỉ từ rule này.

Cảnh báo `OrdersApiNoTargets` phát hiện **toàn bộ job không còn target `up` được nhìn thấy**. Nếu job đáng lẽ có 6 replica mà chỉ còn 5, `absent(up{job="orders-api"})` **không báo**; khi đó nên giám sát số target/replica kỳ vọng từ hệ thống điều phối hoặc xây ngưỡng số target phù hợp.

**Đừng lưu một recording rule “mặc định bằng 0” mà không có nguồn dữ liệu nền.** Nếu được đánh giá định kỳ, recording rule có thể ghi ra series 0 dù đầu vào giám sát đã mất, khiến hậu quả kéo dài cả trong TSDB.

## 12. Hiển thị trên Grafana mà không nhầm “No data” với “0”

Một dashboard vận hành nên đặt cạnh nhau:

| Panel | Truy vấn/cách biểu diễn | Mục tiêu |
| --- | --- | --- |
| Scrape availability | `up{job="orders-api"}` | Phát hiện target không thu thập được |
| Tổng request/giây | `sum by(job)(rate(api_http_requests_total{job="orders-api"}[5m]))` | Phân biệt không có tải với số liệu bị thiếu |
| Lỗi/giây | `sum by(job)(rate(api_http_requests_total{job="orders-api",outcome="error"}[5m]))` | Hiển thị lỗi thực tế; có thể dùng fallback có điều kiện |
| Tỷ lệ lỗi | Numerator / denominator, chỉ khi lưu lượng dương | Tránh `NaN` và tỷ lệ giả khi không có request |
| Thiếu Counter bắt buộc | `(up == 1) unless on(job,instance) api_http_requests_total` với selector job phù hợp | Phát hiện lỗi instrumentation riêng với scrape |

Grafana có các cách xử lý **null/no data** khác nhau tùy loại panel và cấu hình. Không nên cấu hình **“null as zero” trên toàn dashboard** mà không kiểm tra ý nghĩa của từng metric; nó có thể vẽ biểu đồ phẳng ở 0 khi Prometheus mất dữ liệu.

Khi dashboard vừa khởi động, kiểm tra **khoảng thời gian đang xem**, `scrape_interval`, cửa sổ `rate()` và nhãn `job/instance/route`. Một Counter bằng 0 ngay sau startup có thể xuất hiện trong selector instant trong khi biểu đồ `rate()` vẫn chưa có đủ mẫu.

## 13. Khởi tạo bao nhiêu tổ hợp để không gây nổ cardinality?

Pre-initialize giải quyết “chưa có sự kiện nhưng muốn biểu diễn 0”, nhưng nếu áp dụng cho **mọi tổ hợp khả dĩ**, chi phí sẽ tăng mạnh.

Giả sử API có:

| Nhãn | Số giá trị |
| --- | ---: |
| `route` | 20 |
| `outcome` | 2 |
| `instance` | 12 |

Nếu mọi route/outcome được khởi tạo trên cả 12 instance:

```text
20 route × 2 outcome × 12 instance = 480 Counter series
```

Đây có thể là chi phí chấp nhận được nếu các tuyến là **template ổn định**, mỗi instance thực sự có khả năng phục vụ chúng và hệ thống cần tính tỷ lệ lỗi theo tuyến. Nhưng nếu bổ sung `user_id` với 100.000 giá trị:

```text
20 × 2 × 12 × 100.000 = 48.000.000 series (trần lý thuyết)
```

Điều này thường không khả thi. Ngay cả khi không pre-initialize, nhãn `user_id` cũng có thể sinh **series churn** cao khi request phát sinh. Với classic histogram có thêm nhãn `le`, số series có thể tăng theo số bucket; vì thế cần đặc biệt cân nhắc trước khi khởi tạo tất cả tổ hợp.

### Nguyên tắc chọn tập nhãn khởi tạo

1. **Chỉ khởi tạo các tổ hợp có ý nghĩa nghiệp vụ và tập giá trị hữu hạn.** Ví dụ `route` dạng template và `outcome` thuộc tập `success/error`.
2. **Không khởi tạo các tổ hợp không bao giờ xảy ra.** Ví dụ route chỉ hỗ trợ GET thì không cần tổ hợp POST nếu label `method` có trong metric.
3. **Không bao giờ tự tạo child cho từng `request_id`, `session_id`, `trace_id` hoặc URL động.** Truy vết từng request thuộc logs/traces.
4. **Chỉ pre-initialize nhóm cần hợp đồng “luôn phải có”.** Với metrics phản ánh sự kiện hiếm hoặc thứ tự nghiệp vụ chưa xảy ra, cho phép vắng mặt có thể đúng hơn.
5. **Đo số series và mẫu scrape sau triển khai.** `prometheus_tsdb_head_series`, `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling` và `scrape_series_added` giúp theo dõi tải và churn.

Nếu cần giảm số series tại nguồn, có thể chọn một **Counter tổng theo outcome** luôn tồn tại, còn những phân tích chi tiết hiếm gặp để logs/traces. Ví dụ `api_http_requests_total{outcome="error"}` với nhãn ít chiều có thể phù hợp cho cảnh báo toàn dịch vụ; chỉ thêm `route` khi thật sự cần cảnh báo/phân tích theo từng tuyến.

## 14. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh và sửa |
| --- | --- | --- |
| Counter lỗi không xuất hiện trước lần lỗi đầu | Chưa tạo child cho nhãn `error` | Pre-initialize child hợp lệ bằng `labels(...)` hoặc cách tương đương |
| Counter đã khởi tạo nhưng `rate()` vẫn rỗng | Chưa có đủ hai mẫu trong cửa sổ | Kiểm tra `up`, selector instant, tăng cửa sổ hoặc chờ có đủ mẫu theo lịch scrape |
| `up=1` nhưng metric vắng mặt | Sai tên, chưa đăng ký, chưa khởi tạo, bị metric relabeling loại | Kiểm tra nội dung `/metrics` và các relabel rules |
| `up=0` và biểu đồ lỗi hiện 0 | Fallback `vector(0)` hoặc “null as zero” che lỗi | Tách panel availability, không ép missing data về 0 vô điều kiện |
| `up` không xuất hiện cho một target | Target bị loại bởi discovery/relabeling hoặc không còn được theo dõi | Kiểm tra trang Targets, Service Discovery và hệ thống điều phối |
| Error ratio hiển thị `NaN` khi không có request | Chia `0/0` | Chỉ tính khi denominator dương, hiển thị N/A khi không có lưu lượng |
| P95 latency hiện 0 ms trước request đầu | Diễn giải histogram count=0 thành phân vị 0 | Kiểm tra `_count`/lưu lượng trước khi hiển thị p95 |
| TSDB tăng series mạnh sau pre-initialize | Tạo mọi tổ hợp labels kể cả không hợp lệ; nhãn có cardinality lớn | Giới hạn tập label tĩnh, chỉ khởi tạo tổ hợp hợp lệ, đo tải |
| Timestamp “thành công cuối” hiển thị từ năm 1970 | Gán `0` cho thời điểm chưa từng xảy ra | Giữ timestamp vắng mặt đến khi có sự kiện, dùng Counter riêng để chỉ báo số lần |
| Recording rule luôn ghi 0 khi exporter hỏng | Dùng fallback không dựa trên metric nền | Thay bằng dữ liệu thực có điều kiện và alert riêng cho thiếu metric |

## 15. Bài tập thực hành

### Bài tập A: Counter lỗi chưa từng tăng

Ứng dụng có 3 route template `/health`, `/orders`, `/payments` và nhãn `outcome="success"|"error"`. Prometheus scrape mỗi 15 giây. Chưa có request lỗi ở route `/payments`.

**Câu hỏi:** Khi nào selector `api_http_requests_total{route="/payments",outcome="error"}` trả về `0`, và khi nào trả rỗng?

**Đáp án:** Nếu ứng dụng đã tạo child có đúng các nhãn và Prometheus đã scrape thành công, selector trả về sample bằng 0. Nếu child chưa được khởi tạo hoặc bị lọc, hoặc target không được scrape/hết hiệu lực, selector không có series. Không thể chỉ từ kết quả rỗng suy ra rằng “chưa có lỗi”.

### Bài tập B: Giám sát tác vụ chạy ban đêm

Một batch job mới triển khai, chưa từng chạy thành công. Nhóm muốn hiển thị “số lần thành công = 0” và “thời điểm thành công cuối”.

**Thiết kế hợp lý:** khởi tạo `batch_runs_total{result="success"}` ở 0 (với tập label hợp lệ); chỉ tạo `batch_last_success_timestamp_seconds` khi batch thật sự thành công. Nếu chưa từng có lần thành công, timestamp phải ở trạng thái “chưa có dữ liệu”, không phải mốc Unix 0. Tạo rule kiểm tra lịch chạy và tình trạng scrape riêng.

### Bài tập C: Ước tính số series khởi tạo

API có 8 route, hai outcome, 4 instance, giả định mọi route/outcome đều hợp lệ ở tất cả instance. Hỏi số Counter series được tạo trước request đầu tiên nếu pre-initialize toàn bộ tổ hợp.

**Đáp án:** `8 × 2 × 4 = 64 series`. Nếu thêm nhãn `method` với ba phương thức nhưng mỗi route chỉ hỗ trợ một phương thức, số series vẫn là 64 trong giả định đó, **không tự động thành 192**. Cần đếm tổ hợp hợp lệ, không nhân mọi giá trị nhãn độc lập.

### Bài tập D: Fallback có che giấu lỗi không?

Biểu đồ error rate dùng `sum(rate(errors_total[5m])) or vector(0)`. Target ứng dụng bị mất kết nối và `up=0` trong 10 phút, nhưng biểu đồ error rate vẫn về 0.

**Đáp án:** Có thể đã che mất lỗi thu thập. Giá trị 0 do `vector(0)` tạo không chứng minh rằng số lỗi bằng 0. Phải tách alert scrape failure và không dùng fallback vô điều kiện; khi cần giá trị nền, nên ràng buộc với metric nghiệp vụ **thực sự còn có dữ liệu**.

### Bài tập E: Có phải cứ khởi tạo histogram là p95 có dữ liệu?

Histogram đã có đủ các series bucket, count=0 và sum=0, nhưng chưa có lần quan sát nào.

**Đáp án:** Không. Có thể tính được count bằng 0, nhưng p95 là phân vị của **các quan sát**, không có ý nghĩa khi chưa quan sát mẫu nào. Dashboard nên hiển thị “No data/N/A” cho p95 cho tới khi có đủ quan sát.

## 16. Checklist khi duyệt thiết kế metric

1. Đã ghi rõ **metric nào phải xuất từ startup** và metric nào **chỉ xuất sau sự kiện đầu tiên** chưa?
2. Từng giá trị 0 có thật sự mang ý nghĩa nghiệp vụ hay chỉ là cách né “No data”?
3. Các Counter có labels hữu hạn đã được khởi tạo child cần thiết tại nguồn chưa?
4. Có loại trừ tổ hợp label vô nghĩa, ID động và giá trị có cardinality cao trước khi pre-initialize chưa?
5. Với Gauge chưa đo được và timestamp chưa có sự kiện, có giữ trạng thái vắng mặt thay vì gán 0 giả không?
6. Với Histogram/Summary, đã phân biệt `_count=0` với “p95=0” chưa?
7. Query `rate()` có đủ mẫu trong cửa sổ sau startup không?
8. Dashboard và rules có phân biệt **0, absent, stale, scrape error, missing target** không?
9. Nếu dùng fallback `or`, nó có lấy **tập nhãn từ dữ liệu nền hợp lệ** và tránh che lỗi thu thập không?
10. Có alert `up`, thiếu metric bắt buộc và thiếu target tương ứng với hợp đồng vận hành không?
11. Đã thử trường hợp không có request, request đầu tiên, restart ứng dụng, thay đổi labels và mất kết nối chưa?
12. Đã đo cardinality, số mẫu scrape, thời gian scrape và tải TSDB sau khi khởi tạo các series chưa?

Trong vận hành Prometheus, **khởi tạo Counter ở 0 là cách khai báo một trạng thái đã biết**: “tôi đang đo đại lượng này và số sự kiện hiện bằng 0”. Nếu nguồn chưa thể quan sát, chưa có phép đo có nghĩa hoặc đang lỗi, hãy giữ tín hiệu **thiếu dữ liệu** và giám sát riêng nguyên nhân. Chính sự phân biệt này làm cho PromQL, Grafana và alerting rules phản ánh đúng sức khỏe hệ thống.

### Tài liệu tham khảo chính thức

- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus – Instrumentation](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus – Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Functions: absent và absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
