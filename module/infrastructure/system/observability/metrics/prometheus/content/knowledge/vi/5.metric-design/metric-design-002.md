# Chọn nhãn biểu diễn chiều phân tích có số giá trị được kiểm soát

## 1. Mục tiêu: mỗi nhãn phải phục vụ một câu hỏi vận hành

Trong chương **Thiết kế metric** của module **OBSERVABILITY_METRICS_PROMETHEUS**, thiết kế nhãn (*label design*) là một trong những quyết định ảnh hưởng trực tiếp đến chất lượng của cả hệ thống giám sát. Prometheus lưu số liệu dạng chuỗi thời gian (*time series*), thu thập qua scrape và discovery, dùng nhãn để tìm kiếm và tổng hợp bằng PromQL, rồi cung cấp dữ liệu cho Grafana, recording rules và alerting rules. Một nhãn có ích giúp trả lời câu hỏi; một nhãn không được kiểm soát có thể làm tăng số chuỗi, bộ nhớ TSDB, thời gian truy vấn và chi phí vận hành.

**Nguyên tắc chính:** chỉ thêm một nhãn khi giá trị của nó là một **chiều phân tích có ý nghĩa**, tập giá trị có thể quản lý và có ít nhất một câu hỏi hoặc hành động vận hành rõ ràng cần phân biệt chiều đó.

Ví dụ, với API checkout:

- “Tỷ lệ lỗi của service **checkout** có tăng không?” cần chiều `service`.
- “Lỗi tập trung ở **route** nào?” cần `route` đã chuẩn hóa.
- “Lỗi chỉ xảy ra tại **môi trường** nào?” cần `env`.
- “Replica nào có độ trễ lớn?” cần `instance` hoặc nhãn replica có vòng đời rõ ràng.
- “Request có ID `7e6f...` có lỗi không?” là câu hỏi nên giải bằng **logs hoặc traces**, không nên tạo một time series riêng cho mỗi request ID.

Sau khi học xong, người học có thể:

1. Đề xuất tập nhãn tối thiểu nhưng đủ phân tích traffic, error rate, latency và saturation.
2. Phân biệt nhãn có miền giá trị hữu hạn với nhãn gây **high cardinality** hoặc **label churn**.
3. Ước lượng số chuỗi khi kết hợp nhiều chiều nhãn, đặc biệt với histogram.
4. Chuẩn hóa route, mã trạng thái và tên dịch vụ trước khi xuất metric.
5. Xác định khi nào đặt nhãn trong instrumentation, trong cấu hình scrape/discovery hoặc ở tầng truy vấn.
6. Kiểm tra một thay đổi nhãn bằng PromQL, quy tắc cảnh báo, Grafana và metric nội bộ của Prometheus.

## 2. Nhãn là chiều phân tích, không phải nơi chứa mọi metadata

Một mẫu dạng Prometheus text exposition có thể là:

```text
# HELP checkout_http_requests_total Total HTTP requests handled by checkout.
# TYPE checkout_http_requests_total counter
checkout_http_requests_total{service="checkout",route="/orders/{id}",method="GET",code="200"} 9412
checkout_http_requests_total{service="checkout",route="/orders/{id}",method="POST",code="500"} 24
```

Hai dòng là hai **time series khác nhau** vì tập giá trị nhãn khác nhau. Danh tính của một chuỗi gồm **tên metric và toàn bộ tập cặp nhãn**. Giá trị mẫu 9412 hay 24 không tham gia xác định danh tính. Giá trị thay đổi qua thời gian nhưng nhãn không đổi thì vẫn là cùng series. Thêm, bỏ hoặc đổi nhãn có giá trị khác rỗng tạo danh tính series mới; dữ liệu lịch sử không tự được viết lại.

Đối với metric trên:

| Nhãn | Chiều phân tích | Câu hỏi trả lời được |
| --- | --- | --- |
| `service` | Dịch vụ cung cấp chức năng | Service nào có lưu lượng/lỗi? |
| `route` | Mẫu tuyến API đã chuẩn hóa | Endpoint nghiệp vụ nào có lỗi hoặc latency cao? |
| `method` | Phương thức HTTP | GET hay POST có vấn đề? |
| `code` | Mã trạng thái HTTP | Tỷ lệ 5xx, 4xx hoặc từng nhóm lỗi là bao nhiêu? |
| `env` (thường gắn tại scrape) | Môi trường | Production khác staging ra sao? |
| `job`, `instance` (thường do Prometheus gắn) | Job/target được scrape | Target nào cung cấp dữ liệu và có lỗi scrape? |

Với cùng tên metric, một nhãn mới như `user_id="12345"` làm số chuỗi có thể tăng theo từng người dùng. Nó cũng khiến truy vấn nhóm theo user trở nên rất đắt, thậm chí lộ thông tin cá nhân trong hệ thống giám sát. Nhãn không phải kho chứa log hay thuộc tính của từng sự kiện.

### Mỗi nhãn cần một “hợp đồng”

Trước khi đưa một nhãn vào production, ghi rõ:

1. **Tên nhãn và ý nghĩa:** ví dụ `route` là mẫu route do router ứng dụng cung cấp, không phải URL thực tế.
2. **Nguồn giá trị:** middleware/router, cấu hình deployment hay service discovery.
3. **Tập giá trị cho phép:** ví dụ `method ∈ {GET, POST, PUT, PATCH, DELETE, OTHER}`.
4. **Ước lượng số giá trị và tốc độ thay đổi:** 20 route cố định khác hẳn hàng trăm nghìn request path.
5. **Người dùng và truy vấn:** ai cần `sum by (route)`, khi nào phải triage theo nhãn đó?
6. **Cách xử lý giá trị lạ:** mapping vào `other`/`unknown` có kiểm soát hay loại khỏi nhãn, nhưng không che mất lỗi instrumentation.
7. **Ảnh hưởng khi đổi tên/giá trị:** dashboard, recording rules, alerting rules, remote storage và TSDB.

Không cần mọi metric có mọi nhãn. Đặc biệt, thêm `route` vào metric cấp tiến trình như `process_resident_memory_bytes` thường tạo các series trùng lặp vô nghĩa: tiến trình có một mức RAM tại thời điểm đó, không có RAM riêng cho từng URL.

## 3. Bảng quyết định: nhãn nào đáng giữ?

| Ứng viên nhãn | Miền giá trị điển hình | Quyết định đề xuất | Lý do |
| --- | --- | --- | --- |
| `service` | Danh mục service có quản trị | **Giữ** | Hầu hết dashboard/alert cần phân tích theo service |
| `env` | `dev`, `staging`, `prod`... | **Giữ** | Phân tách môi trường, tránh trộn tín hiệu |
| `cluster` | Tập cluster hữu hạn | **Giữ khi cần** | Phân tích cụm và phạm vi sự cố |
| `route` | Các mẫu route cố định từ router | **Giữ với ngân sách** | Xác định endpoint lỗi/latency, hữu ích cho SLO |
| `method` | GET, POST, PUT... | **Giữ khi có ích** | Miền giá trị rất nhỏ |
| `code` | Các HTTP status được trả thực tế | **Giữ khi cần** | Phân tích lỗi; chỉ tạo series cho mã thực sự quan sát |
| `queue` | Tên các queue đã khai báo | **Giữ với giới hạn** | Giúp xem backlog từng queue |
| `instance` | Target/replica đang hoạt động | **Giữ cho chẩn đoán** | Biến động theo autoscaling, nhưng cần phân tích target |
| `version` / `build_sha` | Mỗi bản triển khai khác nhau | **Cân nhắc kỹ** | Giúp xem rollout; có churn và thay danh tính series |
| `customer_tier` | `free`, `business`, `enterprise` | **Có thể giữ** | Đáp ứng một câu hỏi nghiệp vụ rõ và miền hữu hạn |
| `tenant_id` | Có thể hàng nghìn/hàng triệu | **Mặc định tránh** | Tăng cardinality theo khách hàng; có rủi ro dữ liệu |
| `request_id`, `trace_id` | Giá trị mới cho từng request/trace | **Không dùng** | Gần như vô hạn; thuộc logs/traces |
| `user_id`, email | Rất nhiều giá trị, nhạy cảm | **Không dùng** | Chi phí, quyền riêng tư và rủi ro lộ dữ liệu |
| `path` nguyên bản | `/orders/18493`, `/orders/18494`... | **Không dùng** | Biến thể route không giới hạn |
| `error_message` | Chuỗi tự do, có thể chứa ID | **Không dùng** | Churn, dữ liệu nhạy cảm, khó nhóm |

**Không có ngưỡng cardinality duy nhất áp dụng cho mọi Prometheus.** Một service có 1.000 series trên máy nhỏ có thể đáng kể, còn hệ thống lớn có thể vận hành nhiều triệu series với kiến trúc phù hợp. “Được kiểm soát” nghĩa là bạn biết vì sao tồn tại, ước lượng được giới hạn, theo dõi được tăng trưởng và có phương án xử lý khi vượt ngân sách.

### Phân biệt nhãn tốt và nhãn trông có vẻ tốt

`code="500"` là chiều hữu ích vì người vận hành muốn tính tỷ lệ lỗi. `error_message="Cannot connect to db pod-4 at 10:31..."` thường không phải chiều phù hợp; thông điệp thay đổi theo tình huống và chứa dữ liệu theo từng sự kiện. Thay bằng `error_class="dependency_timeout"` với một danh mục mã lỗi chuẩn hóa nhỏ, rồi dùng logs/traces để tìm thông điệp chi tiết.

Tương tự, `country` có thể có miền giá trị hữu hạn nhưng không mặc nhiên nên gắn lên **mọi** metric. Nếu một metric chỉ phục vụ cảnh báo CPU của process, `country` không trả lời câu hỏi nào hợp lý. Hữu hạn là **điều kiện cần**, không phải điều kiện đủ.

## 4. Định lượng cardinality trước khi phát hành metric

**Cardinality** là số danh tính time series phân biệt. Mỗi **tổ hợp giá trị nhãn thực sự xuất hiện** có thể tạo một chuỗi khác nhau cho cùng một metric.

Giả sử metric request có:

| Chiều | Số giá trị dự kiến |
| --- | ---: |
| `route` | 12 |
| `method` | 4 |
| `code` | 5 nhóm/mã quan sát |
| `instance` | 20 |
| `env` | 2 |

Nếu **mọi** tổ hợp đều tồn tại, giới hạn tổ hợp là:

```text
12 routes × 4 methods × 5 codes × 20 instances × 2 env
= 9.600 time series cho một tên metric
```

Thực tế có thể ít hơn vì không phải route nào cũng hỗ trợ mọi method hay trả mọi code. Tuy nhiên, tính tích giúp thấy nhãn nào đang nhân lớn ngân sách. Nếu thêm một chiều `user_id` có 50.000 giá trị, giới hạn tổ hợp lý thuyết sẽ tăng thành **480.000.000**. Đây không phải dự báo đã đo được, mà là tín hiệu cảnh báo quyết định thiết kế không có giới hạn hợp lý.

### Histogram còn nhân thêm số series

Với **classic histogram**, mỗi bộ nhãn có các chuỗi `_bucket` cho từng ranh giới `le` (bao gồm `+Inf`), cộng thêm `_sum` và `_count`. Nếu cấu hình 10 bucket hữu hạn, thì thường có **11 bucket series + 1 sum + 1 count = 13 series cho mỗi bộ nhãn**.

Giả sử một histogram giữ đầy đủ 9.600 tổ hợp nhãn như ví dụ trên và có 10 ranh giới hữu hạn:

```text
9.600 tổ hợp × (11 bucket + 1 sum + 1 count)
= tối đa 124.800 series
```

Đây là **mô hình ước lượng cho classic histogram**. Native histogram có cách biểu diễn và tính chi phí khác, không áp dụng phép nhân bucket này một cách máy móc. Với latency, cân nhắc có thực sự cần mọi chiều `code`, `method`, `route`, `instance` đồng thời không; thường mục tiêu p95 service/route quan trọng hơn phân vị theo mọi mã HTTP.

### Cardinality và churn là hai câu hỏi khác nhau

- **Cardinality hiện hành:** có bao nhiêu chuỗi đang hoạt động/được giữ trong TSDB head?
- **Churn:** mỗi khoảng thời gian có bao nhiêu chuỗi mới xuất hiện hoặc biến mất?

Một nhãn `pod_uid` thay đổi mỗi lần triển khai có thể khiến churn cao ngay cả khi số Pod chạy cùng lúc không lớn. Một nhãn `route` sai mang ID đơn hàng thì **cả cardinality và churn** đều có thể tăng nhanh. Các series cũ không bị xóa tức thời khi ứng dụng đổi nhãn; dữ liệu lịch sử còn theo chính sách TSDB retention.

Vì vậy, ngân sách nhãn phải xem cả **số giá trị đồng thời**, **tốc độ tạo giá trị mới**, **số replica** và **thời gian giữ dữ liệu**.

## 5. Chuẩn hóa dữ liệu trước khi gán nhãn

### 5.1. Route template thay cho URL path thô

Sai:

```text
http_requests_total{path="/orders/100101"} 1
http_requests_total{path="/orders/100102"} 1
http_requests_total{path="/orders/100103"} 1
```

Đúng:

```text
http_requests_total{route="/orders/{id}",method="GET",code="200"} 3
```

Với web framework, ưu tiên lấy **mẫu route đã match từ router** (như `/orders/{id}`) thay vì áp dụng regex không đầy đủ lên URL đã phát sinh. Điều này quan trọng với API có UUID, số nguyên, slug, query string, token hoặc route lồng nhau. Với URL không match, dùng một giá trị chung như `route="__unmatched__"` thay vì phát nguyên văn path người dùng gửi.

```mermaid
flowchart LR
    A["GET /orders/100101"] --> R["Router xác định mẫu route"]
    B["GET /orders/100102"] --> R
    C["GET /orders/100103?debug=1"] --> R
    R --> D["route = /orders/{id}"]
    D --> E["Một chiều nhãn có giá trị ổn định<br/>Counter tăng từ 0 lên 3"]
```

Không đưa query string, raw path hoặc giá trị header tự do vào nhãn metrics. Các giá trị đó phục vụ điều tra từng request qua log/trace và có thể chứa thông tin nhạy cảm.

### 5.2. Chuẩn hóa kết quả nghiệp vụ và mã lỗi

Một danh mục được quản lý giúp giảm số nhãn:

```text
outcome = "success" | "validation_error" | "dependency_timeout" | "internal_error"
```

Định nghĩa các nhóm này từ đầu: `validation_error` có nên tính là lỗi dịch vụ không? `dependency_timeout` có ánh xạ với 5xx không? Người viết alert phải thống nhất câu trả lời. Nếu nhóm `outcome` là một chiều hữu ích thì nên có bảng mapping từ lỗi thực tế đến tập kết quả nhỏ, có thể kiểm tra.

Không âm thầm gom tất cả lỗi vào `other` khi không theo dõi lượng giá trị khác thường; nên có Counter riêng cho các trường hợp rơi vào nhóm `other` để phát hiện sai lệch của bộ mapping.

### 5.3. Giới hạn số giá trị từ nguồn bên ngoài

Giả sử người dùng gửi header `X-Client-Type`. Đừng đưa nguyên giá trị nhận được vào nhãn, vì client có thể tự tạo hàng nghìn giá trị. Chỉ mapping đến danh sách được phép:

```python
ALLOWED_CLIENT_TYPES = {"web", "mobile", "partner"}

def normalize_client_type(raw_value: str | None) -> str:
    if raw_value in ALLOWED_CLIENT_TYPES:
        return raw_value
    return "other"
```

Đây là ví dụ một hàm chuẩn hóa, chưa phải dịch vụ hoàn chỉnh. Nó giới hạn số nhãn `client_type` tối đa theo bốn giá trị. Việc xử lý dữ liệu không hợp lệ phải được đo/ghi nhận theo cách có kiểm soát nếu phục vụ điều tra.

### 5.4. Tránh dùng nhãn để mã hóa thời gian hoặc số đo

Sai:

```text
checkout_queue_depth{depth="10"} 10
checkout_queue_depth{depth="11"} 11
```

`depth` là **giá trị đang đo**, không phải chiều phân tích; đặt nó thành nhãn tạo một series mỗi khi queue depth thay đổi. Cách đúng:

```text
checkout_queue_depth{queue="payments"} 10
checkout_queue_depth{queue="payments"} 11
```

Hai dòng minh họa **hai lần lấy mẫu khác thời điểm** cho cùng một chuỗi. Tương tự, không đưa timestamp, request duration hay lượng byte xử lý thành giá trị nhãn.

## 6. Chọn tập nhãn theo loại metric và câu hỏi đo lường

Không nên áp một bộ nhãn lớn vào mọi metric. Chọn riêng cho từng phép đo:

| Metric | Kiểu | Nhãn đề xuất | Câu hỏi hỗ trợ |
| --- | --- | --- | --- |
| `checkout_http_requests_total` | Counter | `service`, `route`, `method`, `code` | Traffic và tỷ lệ lỗi theo API |
| `checkout_http_request_duration_seconds` | Histogram | `service`, `route`, `method` | p95 latency theo route, tổng hợp nhiều instance |
| `checkout_inflight_requests` | Gauge | `service` (và instance từ scrape) | Số request đang xử lý của từng replica |
| `checkout_queue_depth` | Gauge | `service`, `queue` | Backlog của từng queue cố định |
| `checkout_job_results_total` | Counter | `service`, `queue`, `outcome` | Tỷ lệ thành công/thất bại theo queue |
| `process_resident_memory_bytes` | Gauge | Nhãn target `job`/`instance` | Bộ nhớ tiến trình, không phụ thuộc route |

Những metric trong bảng là **tên ví dụ**, chỉ truy vấn được sau khi ứng dụng/exporter thật sự công bố chúng. Trong production, `job`, `instance`, `env` hoặc `cluster` thường được gắn tại scrape/target discovery, thay vì copy thủ công vào mọi lệnh instrumentation.

Chọn nhãn đồng thời với chọn **đơn vị** và **kiểu metric**: Counter request dùng hậu tố `_total`; thời gian dùng `_seconds`; bộ nhớ dùng `_bytes`. Một nhãn hữu hạn không thể sửa được một metric có ngữ nghĩa sai. Ví dụ, muốn đo số request/giây, cần Counter và `rate` chứ không gắn nhãn `per_second="true"` lên Gauge bất kỳ.

## 7. Thực hành instrumentation: route cố định thay cho ID động

Ví dụ Python dưới đây tạo một HTTP API tối giản và một endpoint Prometheus độc lập. Mỗi request `/orders/101` hoặc `/orders/202` đều được gán cùng nhãn `route="/orders/{id}"`. Đoạn mã sử dụng thư viện `prometheus-client` và các thư viện chuẩn của Python, phù hợp cho lab; khi đưa vào ứng dụng thật nên dùng middleware/router của framework để xác định route template.

Tạo `checkout_demo.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic
from urllib.parse import urlsplit
import re

from prometheus_client import Counter, Gauge, Histogram, start_http_server

REQUESTS = Counter(
    "checkout_http_requests_total",
    "Total HTTP requests handled by checkout.",
    ["service", "route", "method", "code"],
)
DURATION = Histogram(
    "checkout_http_request_duration_seconds",
    "Duration of HTTP requests handled by checkout in seconds.",
    ["service", "route", "method"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)
INFLIGHT = Gauge(
    "checkout_inflight_requests",
    "Current number of HTTP requests being processed.",
    ["service"],
)

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Không gán self.path vào nhãn: path có thể chứa ID/query string.
        path = urlsplit(self.path).path
        if path == "/health":
            route, code = "/health", 200
        elif re.fullmatch(r"/orders/[0-9]+", path):
            route, code = "/orders/{id}", 200
        else:
            route, code = "__unmatched__", 404

        started = monotonic()
        INFLIGHT.labels(service="checkout").inc()
        try:
            self.send_response(code)
            self.end_headers()
            self.wfile.write(b"ok" if code == 200 else b"not found")
        finally:
            REQUESTS.labels(
                service="checkout",
                route=route,
                method="GET",
                code=str(code),
            ).inc()
            DURATION.labels(
                service="checkout", route=route, method="GET"
            ).observe(monotonic() - started)
            INFLIGHT.labels(service="checkout").dec()

# Chỉ listen trên loopback của máy lab.
start_http_server(8001, addr="127.0.0.1")
ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
```

Cài và chạy trong thư mục lab:

```bash
python -m pip install prometheus-client
python checkout_demo.py
```

Ở một terminal khác:

```bash
curl -fsS http://127.0.0.1:8000/orders/101
curl -fsS http://127.0.0.1:8000/orders/202
curl -fsS http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8001/metrics
```

Trong phần output metrics, tìm `checkout_http_requests_total` và `checkout_http_request_duration_seconds_bucket`. Hai request mang ID khác nhau nhưng cùng method và HTTP code sẽ làm **một series có `route="/orders/{id}"`** tăng từ 1 lên 2. Nếu chạy `curl` với một đường dẫn lạ, endpoint trả HTTP 404, metric được nhóm dưới `route="__unmatched__"`. Chương trình không ghi URL gốc vào nhãn.

**Lưu ý về lab:** trong code đơn giản này, thời điểm request được xử lý và số lần instrumentation phụ thuộc vào việc tiến trình còn sống. Histogram được cập nhật sau khi response được ghi; trong hệ thống thực, cần middleware chuẩn và chính sách đo lỗi để bảo đảm mọi đường đi của request đều được quan sát. Các label child của Counter/Histogram có thể chưa xuất hiện nếu chưa có request tương ứng; “không có series lỗi 5xx” không tự động chứng minh đã đo và xác nhận tốc độ lỗi bằng 0.

## 8. Scrape và nguồn nhãn: tránh lặp hoặc xung đột

Đặt trong `prometheus.yml` của một **Prometheus chạy cùng host** với lab Python:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: checkout-demo
    static_configs:
      - targets: ["127.0.0.1:8001"]
        labels:
          env: lab
          cluster: local
```

Prometheus sẽ gắn nhãn `job="checkout-demo"`, `instance="127.0.0.1:8001"`, `env="lab"` và `cluster="local"` cho các series scrape từ target, bên cạnh nhãn do ứng dụng phát ra. Nếu Prometheus chạy trong Docker, `127.0.0.1` trỏ vào container; phải chọn địa chỉ endpoint có thể truy cập từ mạng container thay vì copy nguyên cấu hình.

Kiểm tra bằng `promtool check config prometheus.yml` (nếu có promtool), nạp cấu hình và xem `/targets`. Không thay toàn bộ cấu hình đang vận hành bằng ví dụ tối giản này.

### Nhãn instrumentation so với nhãn target

| Nơi sinh nhãn | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| Instrumentation | `route`, `method`, `code`, `outcome` | Phân loại sự kiện hoặc quan sát nghiệp vụ |
| `static_configs.labels` | `env`, `cluster`, `team` | Thêm ngữ cảnh triển khai cho target |
| Service discovery + `relabel_configs` | Chuẩn hóa `service`, namespace, node, target address | Quyết định và gán nhãn mục tiêu **trước** scrape |
| `metric_relabel_configs` | Lọc mẫu/nhãn sau scrape | Bỏ dữ liệu không cần ingest; phải kiểm tra va chạm series |
| PromQL aggregation | `sum by (service, route)` | Tạo tập nhãn của **kết quả truy vấn**, không đổi series thô trong TSDB |

Nếu cùng một tên nhãn vừa xuất hiện trong metric từ ứng dụng vừa được gắn tại target, phải kiểm tra chính sách xử lý xung đột (`honor_labels` và quá trình đổi tên nhãn). Cách dễ duy trì là quy định một **nguồn sở hữu** cho mỗi chiều: ứng dụng sở hữu `route`/`code`, platform sở hữu `env`/`cluster`, tránh vô tình có hai cách gán khác nhau.

### Đừng dùng relabeling để chữa mọi nhãn sai

Một mảnh cấu hình kiểu:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "request_id|trace_id"
```

có thể bỏ hai nhãn trước khi nạp samples. Nhưng nếu exporter phát nhiều dòng metrics trong **cùng một scrape** chỉ khác `request_id`, xóa nhãn có thể làm các dòng trở thành **trùng danh tính**. Prometheus không tự cộng chúng; quá trình ingest có thể sinh lỗi mẫu trùng hoặc xung đột. Lọc sau scrape cũng không giảm tải tạo metrics tại ứng dụng và truyền response HTTP. Đúng hơn là **không instrument theo từng request ID** ngay từ đầu.

Target relabeling dùng khi cần giữ/bỏ cả target hoặc chuẩn hóa metadata trước scrape; metric relabeling dùng khi cần lọc samples đã scrape. Chúng thuộc các giai đoạn khác nhau, và không thay thế việc thiết kế nhãn tại nguồn.

## 9. PromQL tận dụng nhãn mà không làm tăng số series thô

Các biểu thức dưới đây dùng metric đã công bố trong lab. Chạy **từng biểu thức riêng** trong trang Prometheus Query; `rate(...[5m])` cần ít nhất hai mẫu hợp lệ và vài phút dữ liệu sẽ cho kết quả ổn định hơn.

### 9.1. Lưu lượng theo route

```promql
sum by (service, route) (
  rate(checkout_http_requests_total{job="checkout-demo"}[5m])
)
```

`rate` tính request/giây từ Counter của từng series (theo `route`, `method`, `code`...), sau đó `sum by (service, route)` gộp method, code và các instance để trả mức tải theo route. Không nên cộng Counter qua nhiều instance **trước khi** tính rate, vì từng instance có thể reset vào những thời điểm khác nhau.

### 9.2. Phân tích theo method và code

```promql
sum by (method, code) (
  rate(checkout_http_requests_total{job="checkout-demo"}[5m])
)
```

Người trực ca có thể thấy lỗi 404 tập trung ở GET hay POST. Đây là mục đích chính đáng cho nhãn `method` và `code`. Không cần tạo nhãn mới kiểu `status_family` nếu nhu cầu 5xx có thể biểu diễn bằng phép lọc nhãn hiện có.

### 9.3. Tỷ lệ lỗi HTTP 5xx

```promql
sum by (service) (
  rate(checkout_http_requests_total{job="checkout-demo",code=~"5.."}[5m])
)
/
sum by (service) (
  rate(checkout_http_requests_total{job="checkout-demo"}[5m])
)
```

Biểu thức đo tỷ lệ 5xx trên tổng request theo service, khi mẫu số có dữ liệu và nhãn `code` được instrument đúng. **Lab chỉ tạo 200 và 404**, nên không có series 5xx; trong trường hợp đó tử số có thể rỗng và phép chia cũng không trả phần tử, **không tự tạo kết quả 0**. Với production, cần quy định cách khởi tạo Counter nhãn hữu hạn hoặc cách bù zero có điều kiện và cảnh báo khi mất telemetry, tránh che giấu sự cố scrape.

Nếu cần hiển thị phần trăm, nhân tỷ lệ với `100` và chọn đơn vị phần trăm trong Grafana. Nếu traffic bằng 0, phải có quy tắc xử lý riêng cho mẫu số bằng 0/không có dữ liệu.

### 9.4. p95 độ trễ theo route

Với **classic histogram** từ lab:

```promql
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(checkout_http_request_duration_seconds_bucket{job="checkout-demo"}[5m])
  )
)
```

Kết quả có đơn vị **giây**, ước lượng từ bucket của histogram. Phải giữ `le` khi cộng classic bucket trước khi tính quantile. Số bucket và cách chia ranh giới ảnh hưởng độ chính xác của phân vị. Không lấy trung bình các p95 của từng instance để coi là p95 của toàn service.

### 9.5. Kiểm tra hiện diện series và số chiều nhãn

```promql
# Số series có mẫu hiện hành cho mỗi route của Counter
count by (route) (checkout_http_requests_total{job="checkout-demo"})

# Có bao nhiêu tổ hợp method + code đang hiện diện?
count by (method, code) (
  checkout_http_requests_total{job="checkout-demo"}
)

# Mức độ scrape của target
scrape_samples_scraped{job="checkout-demo"}

# Số series TSDB head trên Prometheus (toàn instance)
prometheus_tsdb_head_series
```

Các dòng có chú thích cần chạy thành từng truy vấn riêng. `count by (route)` đếm số series đang có cho route chứ **không** đếm số request; đây là công cụ xem cardinality hiện hành của một họ metric. `prometheus_tsdb_head_series` là số series trong head toàn Prometheus, không riêng checkout. Đối với số lượng targets hoặc mức tăng theo thời gian, kết hợp các metric scrape nội bộ và dữ liệu thực tế ở môi trường vận hành.

## 10. Recording/alerting rules và Grafana: giữ nhãn nào?

Một recording rule dùng chung cho dashboard có thể giảm chi phí truy vấn lặp lại:

```yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service_route:checkout_http_requests:rate5m
        expr: |
          sum by (service, route) (
            rate(checkout_http_requests_total[5m])
          )
```

Rule tạo chuỗi kết quả giữ `service` và `route`, bỏ `method`, `code`, `instance`. Không nên gọi tên rule này là “rate theo instance” hoặc trông chờ dùng nó để điều tra từng replica: những chiều đó đã bị tổng hợp ở kết quả. Khi cần dashboard cấp instance, tạo truy vấn/recording rule phù hợp với chiều `instance`.

### Cảnh báo cần ngữ cảnh đủ để xử lý

Ví dụ cảnh báo tỷ lệ lỗi với các nhãn còn lại `service` và `route`:

```yaml
groups:
  - name: checkout-error-ratio
    rules:
      - alert: CheckoutHigh5xxRatio
        expr: |
          (
            sum by (service, route) (
              rate(checkout_http_requests_total{code=~"5.."}[5m])
            )
            /
            sum by (service, route) (
              rate(checkout_http_requests_total[5m])
            )
          ) > 0.05
          and on (service, route)
          sum by (service, route) (
            rate(checkout_http_requests_total[5m])
          ) > 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ HTTP 5xx cao ở checkout"
          description: "Kiểm tra route, request rate và phụ thuộc downstream."
```

Ngưỡng `5%`, `1 request/giây` và `for: 5m` chỉ là **ví dụ để học**; ngưỡng production cần gắn với SLO, baseline và yêu cầu phản ứng. Rule trên chỉ hoạt động khi có đủ series 5xx để tính tử số. Nếu mục tiêu là cảnh báo ngay cả khi chưa có series 5xx, cần thiết kế quy tắc zero có điều kiện kèm kiểm tra hiện diện metric. Alertmanager nhận và định tuyến alert firing nhưng không tự tạo dữ liệu bị thiếu.

Không gắn nhãn `request_id` hoặc thông báo lỗi tự do vào alert. Mỗi tổ hợp nhãn riêng sẽ tạo một alert instance, gây cảnh báo trùng lặp và khó nhóm trong Alertmanager. Dùng labels ổn định để định tuyến (`service`, `env`, `severity`, có thể `team`), và đưa hướng dẫn điều tra vào annotations hoặc runbook.

### Gợi ý panel Grafana

| Panel | PromQL hoặc recording rule | Nhãn giữ trên panel |
| --- | --- | --- |
| Traffic theo route | `service_route:checkout_http_requests:rate5m` | `service`, `route` |
| Request rate theo instance | `sum by(instance) (rate(checkout_http_requests_total[5m]))` | `instance` |
| 5xx theo service | `sum by(service) (rate(checkout_http_requests_total{code=~"5.."}[5m]))` | `service` |
| p95 latency theo route | `histogram_quantile(0.95, sum by(service,route,le)(rate(checkout_http_request_duration_seconds_bucket[5m])))` | `service`, `route` |
| Target health | `up{job="checkout-demo"}` | `job`, `instance`, `env` |

Không cố hiển thị hàng trăm đường phân theo tất cả nhãn trên một panel. Dashboard nên bắt đầu từ service/route và cho phép drill-down khi có sự cố. Nếu selector khớp dữ liệu rỗng, giữ phân biệt “No data” với giá trị 0 thực tế.

## 11. Lab đánh giá tác động cardinality trước và sau khi chuẩn hóa

Mục tiêu là quan sát **số series tăng theo số giá trị nhãn**, dù Counter vẫn đo cùng số request.

### Bước 1 — Ghi nhận tập nhãn đúng

Trong lab ở phần trước, gửi ba request khác ID:

```bash
curl -fsS http://127.0.0.1:8000/orders/111
curl -fsS http://127.0.0.1:8000/orders/222
curl -fsS http://127.0.0.1:8000/orders/333
```

Đợi ít nhất một chu kỳ scrape, sau đó truy vấn:

```promql
count(checkout_http_requests_total{job="checkout-demo",route="/orders/{id}",method="GET",code="200"})
```

Nếu lab có đúng một target và ba request đều thành công, kết quả là **1 series** cho tổ hợp nhãn này. Counter của series sẽ tăng thêm 3. Số request và số series là hai đại lượng hoàn toàn khác nhau.

### Bước 2 — Tính tình huống sai mà không sửa mã đang chạy

Giả sử thay `route="/orders/{id}"` bằng `path="/orders/111"`, `path="/orders/222"` và `path="/orders/333"` trong instrumentation. Mỗi request sẽ có bộ nhãn khác, tạo tới **3 series** cho cùng ba request. Với 100.000 ID khác nhau, có thể xuất hiện tới 100.000 series cho các path đó, chưa tính các nhãn khác.

Với cùng số lượng request, cái giá khác nhau là **đếm bao nhiêu series cần lưu và truy vấn**. Bạn có thể mô phỏng phép nhân bằng bảng tính riêng, nhưng không cần cố ý tạo hàng trăm nghìn series trên Prometheus thật để chứng minh.

### Bước 3 — Theo dõi giới hạn và dấu hiệu bất thường

Ghi lại các quan sát sau trước và sau khi thay đổi một nhãn trong môi trường thử nghiệm:

| Phép đo | Cách quan sát | Điều cần xác minh |
| --- | --- | --- |
| Số series ứng dụng | `count(checkout_http_requests_total{job="checkout-demo"})` | Tăng khi thêm các tổ hợp nhãn thực sự mới |
| Series theo route | `count by(route) (checkout_http_requests_total{job="checkout-demo"})` | Route template giữ số giá trị hữu hạn |
| Mẫu scrape | `scrape_samples_scraped{job="checkout-demo"}` | Đầu ra exporter có lớn hơn mong đợi không |
| Head series | `prometheus_tsdb_head_series` | Có xu hướng tăng bất thường ở instance không |
| Trạng thái target | `up{job="checkout-demo"}` | Scrape còn thành công không |
| Thời gian scrape | `scrape_duration_seconds{job="checkout-demo"}` | Có tăng gần sát timeout không |

Đối với thí nghiệm nhỏ, biến động rất ít chuỗi có thể bị che trong tổng head series của toàn Prometheus. Dùng cả bộ đếm theo metric và trang targets để xem chính xác hơn. Nếu nhận thấy cardinality tăng sau rollout, cần tìm tên metric, giá trị nhãn sinh ra tăng trưởng và sửa nguồn instrumentation.

### Bước 4 — Rút ra quy tắc thiết kế

Với mỗi nhãn dự kiến thêm, lập bảng:

| Nhãn | Tại sao phải có? | Giá trị tối đa dự kiến | Ai kiểm soát tập giá trị? | Truy vấn cần dùng |
| --- | --- | --- | --- | --- |
| `route` | Phân tích lỗi/latency theo endpoint | Ví dụ 30 | Router và kiểm thử API | `sum by(route)` |
| `method` | Phân biệt GET/POST | Ví dụ 6 | Middleware chuẩn hóa | `sum by(method)` |
| `code` | Tính tỷ lệ lỗi | Chỉ các mã thực tế được trả | HTTP server | `code=~"5.."` |
| `env` | Cô lập production/staging | Ví dụ 3 | Platform/config | `env="prod"` |
| `request_id` | Tra cứu request đơn lẻ | Không có giới hạn thực tế | Client/runtime | Chuyển sang logs/traces |

Con số ở cột giá trị tối đa là **ví dụ ngân sách**, không phải giới hạn cứng do Prometheus tự áp dụng. Nếu nhóm sở hữu không thể xác định giới hạn hoặc người dùng của nhãn, cân nhắc bỏ nhãn đó.

## 12. Kiểm soát nhãn khi deploy, discovery và thay đổi schema

Trong vận hành thực tế, một thay đổi nhãn nhỏ có thể là thay đổi schema của metrics:

```text
Trước: http_requests_total{service="checkout",route="/orders/{id}",env="prod"}
Sau:   http_requests_total{service="checkout",endpoint="/orders/{id}",env="prod"}
```

Đổi tên nhãn `route` thành `endpoint` làm danh tính series khác đi. Prometheus không đổi tên các mẫu lịch sử. Dashboard dùng `sum by(route)`, các recording rules giữ `route` hoặc alert selectors lọc theo `route` đều phải được rà soát.

Một quy trình thay đổi nhãn an toàn:

1. **Kiểm kê:** truy vấn PromQL, recording/alerting rules, dashboard, API clients và nơi đọc remote storage có phụ thuộc nhãn không?
2. **Thiết kế hợp đồng:** tên, nguồn, miền giá trị, cách chuẩn hóa và quyền sở hữu của nhãn mới.
3. **Ước tính ngân sách:** tính tổ hợp với `job`, `instance`, `env`, số replicas và histogram buckets; xem thêm churn khi rollout.
4. **Thử staging:** lấy mẫu `/metrics`, so sánh số series, thử queries, rule và dashboard trên cả khoảng thời gian chuyển đổi.
5. **Triển khai có kiểm soát:** cập nhật selectors/aggregations cùng lịch thay nhãn; giám sát `up`, samples scrape và TSDB head.
6. **Kiểm tra kết quả:** xác nhận dữ liệu mới đúng nhãn, series cũ còn ở lịch sử nhưng không bị hiểu là current; không có va chạm sau relabeling.
7. **Kế hoạch khôi phục:** có thể hoàn nguyên instrumentation/config khi cần; nhớ rằng việc quay lui một lần nữa cũng có thể tạo giai đoạn chuyển danh tính series.

Với nhãn `version` hoặc `build_sha`, thời điểm deploy có thể sinh ra nhiều series cũ và mới song song; nếu các nhãn này không phục vụ một truy vấn thiết yếu, cân nhắc đưa version vào thông tin build riêng (ví dụ metric nhận diện build với tập nhãn hữu hạn) hoặc logs, thay vì thêm vào mọi metric có cardinality lớn.

## 13. Runbook khi cardinality hoặc chi phí TSDB tăng

| Triệu chứng | Kiểm tra nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| `prometheus_tsdb_head_series` tăng nhanh | Metric và nhãn mới xuất hiện sau release nào? | Rà instrumentation và ngân sách nhãn |
| `/metrics` quá lớn, scrape chậm | Nhiều nhãn path/ID, quá nhiều histogram buckets | Chuẩn hóa route, loại nhãn vô hạn, tối ưu bộ metric |
| Bộ nhớ và WAL tăng | Số series và mẫu ingest, tần suất thay đổi nhãn | Giảm nguồn series/churn; xác định retention phù hợp |
| Query theo `route` chạy chậm | Route có ID động hoặc cardinality quá cao | Đổi về route template; giảm số chiều và tối ưu truy vấn |
| Alert đột ngột tạo nhiều bản sao | Nhãn mới xuất hiện trong vector kết quả, grouping bị thay | Chọn nhãn nhóm phù hợp, xem `sum by(...)` và Alertmanager grouping |
| Dashboard biến mất sau deploy | Tên nhãn/giá trị nhãn đổi, selector cũ không khớp | So sánh `/metrics`, target labels và PromQL; sửa selectors |
| Gauge/counter bị sai sau `labeldrop` | Nhiều series trùng nhãn sau khi xóa | Sửa instrumentation, không kỳ vọng Prometheus cộng samples |
| `up=1` nhưng metric không thấy | Metric bị đổi tên, relabel drop, child chưa khởi tạo | Đọc exposition gốc, kiểm tra metric relabel và hợp đồng nhãn |

Điều tra từ **nguồn metric → scrape/discovery → relabeling → TSDB → PromQL/rules → Grafana**:

1. Chụp các dòng exposition hoặc selector tại thời điểm bất thường, xác định tên metric và tập nhãn.
2. Phân loại giá trị nhãn gây tăng: hữu hạn, biến thiên theo deploy hay tạo mới cho từng sự kiện?
3. Đối chiếu với danh sách chiều bắt buộc, loại nhãn không phục vụ truy vấn nào.
4. Kiểm tra các hàm aggregate `sum by` và `rate` để tránh gộp sai/nghi ngờ reset của Counter.
5. Xác minh tình trạng sau sửa: tổng series, scrape duration, query latency và alert/dashboards.

**Không coi tăng RAM/đĩa hoặc bật remote_write là cách sửa thiết kế nhãn sai.** Những cách đó có thể giúp hệ thống chịu tải tạm thời, nhưng nhãn động không giới hạn vẫn làm tăng tài nguyên và chi phí của các hệ thống nhận dữ liệu. Cũng không xóa trực tiếp block/WAL đang chạy để xử lý cardinality.

## 14. Bài tập vận dụng và đáp án gợi ý

### Bài 1 — Chọn nhãn cho hệ thống đặt hàng

Một nhóm đề xuất:

```text
order_requests_total{
  service="checkout",
  route="/orders/182736",
  method="POST",
  status_code="500",
  user_id="u-98123",
  error_message="timeout from 10.2.3.4",
  env="prod"
}
```

Hãy đề xuất danh sách nhãn cần giữ và nêu lý do.

**Gợi ý:** Giữ `service`, `method`, `status_code` (hoặc thống nhất với `code`), `env` và `route` **sau chuẩn hóa** thành `/orders/{id}`. Bỏ `user_id` và `error_message` khỏi metric; chúng thuộc logs/traces. Nếu cần tổng hợp nguyên nhân, thêm nhãn `error_class` thuộc bộ giá trị nhỏ đã định nghĩa. Không cần tạo nhãn cho mọi thuộc tính của đơn hàng.

### Bài 2 — Ước lượng số series

Một metric có 8 routes, 3 methods, 4 outcomes, 10 instances và 2 environments. Giả sử mọi tổ hợp đều thực sự phát sinh:

```text
8 × 3 × 4 × 10 × 2 = 1.920 series
```

Nếu gắn thêm `session_id` có 1.000 giá trị, giới hạn tổ hợp lên **1.920.000 series**. Hãy giải thích tại sao giới hạn lý thuyết không đồng nhất số series thực tế, đồng thời vì sao nhãn mới vẫn nguy hiểm.

**Gợi ý:** Chỉ tổ hợp thực sự xuất hiện mới được tạo; nhưng giá trị mới theo session có thể phát sinh liên tục, gây churn và phát triển TSDB lịch sử.

### Bài 3 — PromQL theo mục tiêu

Giả sử metric `checkout_http_requests_total{service,route,method,code,instance,env}`:

```promql
# Traffic theo service và route
sum by (service, route) (
  rate(checkout_http_requests_total{env="prod"}[5m])
)

# Traffic theo instance để điều tra một replica quá tải
sum by (instance) (
  rate(checkout_http_requests_total{env="prod"}[5m])
)

# Lỗi 5xx theo route
sum by (route) (
  rate(checkout_http_requests_total{env="prod",code=~"5.."}[5m])
)
```

Ba truy vấn trên là **ba biểu thức độc lập**. Hãy giải thích sự thay đổi về nhãn đầu ra của `sum by(...)` và cách nó phục vụ các câu hỏi khác nhau mà **không thay đổi danh tính series gốc trong TSDB**.

### Bài 4 — Phát hiện thiết kế sai trong code review

Đội phát triển có hai đề nghị:

- A: thêm `trace_id` vào histogram latency để dễ đối chiếu từng request.
- B: dùng `route` theo router, `method` và `outcome` với tập giá trị được kiểm soát; tìm request cụ thể bằng tracing.

**Đáp án gợi ý:** Chọn B. Histogram vốn có nhiều series cho các bucket; thêm `trace_id` tạo tổ hợp mới theo mỗi request và làm chi phí bùng nổ. Đặt trace ID trong trace/log và dùng exemplar khi công cụ hỗ trợ, thay vì nhãn metric theo từng request.

### Bài 5 — Đặt ngân sách và phản ứng khi vượt ngưỡng

Giả sử nhóm thống nhất ngân sách **không quá 20.000 series hiện hành** cho các metric checkout ở một môi trường và review lại khi tăng trên 20% sau release. Đây là **ngưỡng minh họa của nhóm**, không phải giới hạn của Prometheus. Hãy đề xuất checklist:

1. Metric mới có mục đích và câu PromQL cụ thể chưa?
2. Có bao nhiêu tổ hợp route/method/code/instance dự kiến?
3. Có histogram bucket nào thừa không?
4. Có nhãn xuất phát từ giá trị tự do/không tin cậy không?
5. Có kiểm thử ở staging với tải và số instance gần thực tế không?
6. Nếu vượt ngân sách, ai chịu trách nhiệm thu hẹp nhãn hoặc sửa instrumentation?

**Tiêu chí đạt:** giải thích được ý nghĩa của mỗi nhãn, trình bày phép ước lượng series, nêu cách chuẩn hóa nguồn giá trị, minh họa PromQL cần dùng và chỉ ra kế hoạch kiểm soát/giám sát cardinality sau deployment.

## 15. Nguyên tắc ghi nhớ

Một metric hữu ích chứa **giá trị được đo** và **vài chiều phân tích đủ để ra quyết định**. Hãy hỏi: *“Nếu bỏ nhãn này, tôi mất câu hỏi vận hành quan trọng nào?”* và *“Nếu giữ nó, số giá trị lớn nhất có thể phát sinh là bao nhiêu?”*.

Chọn nhãn từ các tập giá trị có ý nghĩa, hữu hạn và được chủ động kiểm soát; chuẩn hóa route, outcome và ngữ cảnh target; tránh ID người dùng, request, session, trace và thông điệp lỗi tự do. Luôn tính đến số replicas, histogram buckets, thay đổi deployment và độ dài retention. Nhãn ổn định giúp PromQL, Grafana, recording/alerting rules dễ hiểu và khiến TSDB của Prometheus vận hành dự đoán được hơn.
