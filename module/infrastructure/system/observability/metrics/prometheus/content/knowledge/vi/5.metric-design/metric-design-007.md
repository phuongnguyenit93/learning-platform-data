# Giữ tên và tập nhãn nhất quán giữa các phiên bản ứng dụng

## 1. Vì sao metric cũng cần hợp đồng tương thích?

Trong chương **Thiết kế metric** của module **OBSERVABILITY_METRICS_PROMETHEUS**, việc đặt tên metric và chọn nhãn không kết thúc khi ứng dụng bắt đầu phát ra số liệu. Ứng dụng sẽ được nâng cấp nhiều lần, có thể chạy song song các phiên bản trong rolling deployment, thay Pod hoặc target qua service discovery. Trong khi đó, Prometheus tiếp tục scrape, lưu TSDB, thực thi PromQL, recording/alerting rules và cung cấp dữ liệu cho Grafana. Một thay đổi tưởng như nhỏ trong tên hoặc nhãn metric có thể làm gián đoạn toàn bộ chuỗi quan sát này.

**Nguyên tắc cốt lõi: coi tên metric, kiểu đo, đơn vị, ý nghĩa và cấu trúc nhãn là một hợp đồng dữ liệu công khai.** Các phiên bản cùng cung cấp một phép đo phải duy trì hợp đồng ấy; nếu bắt buộc thay đổi không tương thích, cần có quy trình chuyển đổi được kiểm thử và công bố rõ ràng.

Ví dụ: phiên bản v1 phát

```text
checkout_http_requests_total{route="/orders/{id}",method="GET",code="200"} 450
```

Phiên bản v2 chỉ sửa nhãn `route` thành `endpoint`:

```text
checkout_http_requests_total{endpoint="/orders/{id}",method="GET",code="200"} 520
```

Đây **không phải cùng một time series**. Khóa định danh series gồm **tên metric + toàn bộ tập nhãn**. Dashboard lọc `route="/orders/{id}"` không tìm thấy các series v2; recording rule `sum by (route)` có thể trả một nhóm không có nhãn route; alert phụ thuộc selector cũ có thể không còn dữ liệu dù dịch vụ vẫn khỏe và `up=1`.

Sau bài học, người học cần làm được:

1. Mô tả đầy đủ hợp đồng một họ metric và phân loại thay đổi tương thích/không tương thích.
2. Giải thích hậu quả của đổi tên, đổi nhãn, đổi đơn vị và đổi ý nghĩa qua nhiều phiên bản.
3. Instrument hai phiên bản chạy song song với **schema metric ổn định**.
4. Xác minh phiên bản trước/sau bằng endpoint `/metrics`, PromQL, rules, Grafana và phép kiểm thử hợp đồng.
5. Lập kế hoạch migration khi không thể giữ nguyên tên hoặc nhãn; tránh đếm trùng, tăng cardinality và mất cảnh báo.

## 2. Một metric contract gồm những gì?

Tên và tập nhãn là phần nổi bật nhất, nhưng hợp đồng đầy đủ hơn:

| Thành phần | Ví dụ | Tại sao phải ổn định? |
| --- | --- | --- |
| Tên metric | `checkout_http_requests_total` | Selector, rules, dashboards tham chiếu bằng tên |
| Kiểu metric | Counter | `rate`/`increase` kỳ vọng Counter; Gauge có ngữ nghĩa khác |
| Đại lượng và định nghĩa | Số request đã hoàn tất, gồm cả 2xx/4xx/5xx | Thay “request bắt đầu” thành “request hoàn tất” có thể đổi ý nghĩa dù tên không đổi |
| Đơn vị | Request (đếm), giây cho duration, byte cho memory | Đổi milliseconds thành seconds mà giữ tên làm sai biểu đồ và ngưỡng cảnh báo |
| Tập tên nhãn | `route`, `method`, `code` | Là một phần khóa định danh series và API truy vấn |
| Ý nghĩa từng nhãn | `route` là template do router tạo | Nếu thành URL thô, số series và semantics thay đổi |
| Quy ước giá trị | `code="200"`, `method="GET"` | Đổi `code="200"` thành `status="ok"` làm selector và aggregation khác |
| Tập giá trị hữu hạn | `method∈{GET,POST,PUT,PATCH,DELETE,OTHER}` | Giá trị tùy ý tạo series và churn không kiểm soát |
| Quy tắc thiếu dữ liệu | Counter child có khởi tạo zero không? | No data khác 0, ảnh hưởng error ratio và alerts |
| Chủ sở hữu và nơi dùng | Team checkout; dashboard, SLO rules, alert | Cần phối hợp khi đổi schema |

Ví dụ hợp đồng tóm tắt:

```yaml
# Bản mô tả để thảo luận/kiểm thử, KHÔNG phải cấu hình Prometheus.
name: checkout_http_requests_total
type: counter
unit: requests
meaning: "Số request HTTP đã xử lý xong, gồm cả thành công và thất bại"
labels:
  route:
    meaning: "Route template được router match"
    example: "/orders/{id}"
  method:
    allowed_examples: ["GET", "POST", "PUT", "PATCH", "DELETE", "OTHER"]
  code:
    meaning: "Mã HTTP dưới dạng chuỗi, ví dụ 200 hoặc 500"
owner: "checkout"
```

Đoạn YAML trên chỉ minh họa cách **định nghĩa hợp đồng**; không thêm vào `prometheus.yml`. Trong triển khai thật, nhóm có thể quản lý schema bằng review code, tài liệu dịch vụ, kiểm thử CI và inventory metric riêng.

### HELP/TYPE và naming cũng thuộc hợp đồng

Exposition của ứng dụng có thể là:

```text
# HELP checkout_http_requests_total Total completed HTTP requests in checkout.
# TYPE checkout_http_requests_total counter
checkout_http_requests_total{route="/orders/{id}",method="GET",code="200"} 450

# HELP checkout_http_request_duration_seconds Request processing duration in seconds.
# TYPE checkout_http_request_duration_seconds histogram
checkout_http_request_duration_seconds_bucket{route="/orders/{id}",method="GET",le="0.1"} 440
checkout_http_request_duration_seconds_bucket{route="/orders/{id}",method="GET",le="+Inf"} 450
checkout_http_request_duration_seconds_sum{route="/orders/{id}",method="GET"} 15
checkout_http_request_duration_seconds_count{route="/orders/{id}",method="GET"} 450
```

Đây là **trích đoạn minh họa**, không phải bản đầy đủ của histogram: một histogram thực tế còn các buckets còn lại và có thể có metadata khác. Giữ tên/hợp đồng của Histogram cũng đồng nghĩa không âm thầm thay các chiều nghiệp vụ hoặc ý nghĩa việc quan sát thời lượng.

Hậu tố thường dùng giúp chỉ rõ loại đại lượng: `_total` cho Counter, `_seconds` cho thời lượng, `_bytes` cho byte. Đổi số đo từ milliseconds sang seconds là thay đổi có thể phá các cảnh báo dù tên nhãn hoàn toàn không đổi.

## 3. Thế nào là “giữ nguyên tập nhãn” khi chạy nhiều phiên bản?

Giả sử v1 và v2 đều phát:

```text
checkout_http_requests_total{route="/orders/{id}",method="GET",code="200"} 125
checkout_http_requests_total{route="/orders/{id}",method="GET",code="200"} 18
```

Hai dòng trên có **cùng schema**, nhưng chúng có thể đến từ **hai target khác nhau**. Khi Prometheus scrape, nó thường gắn thêm nhãn target như `job` và `instance`:

```text
checkout_http_requests_total{job="checkout",instance="api-v1:8080",env="prod",route="/orders/{id}",method="GET",code="200"} 125
checkout_http_requests_total{job="checkout",instance="api-v2:8080",env="prod",route="/orders/{id}",method="GET",code="200"} 18
```

Chúng là **hai series riêng vì instance khác nhau**, và đó là điều bình thường. “Giữ tập nhãn nhất quán” **không** có nghĩa mọi target phải cùng giá trị `instance` hoặc mọi Counter phải cùng giá trị mẫu. Điều cần giữ là **tên nhãn, định nghĩa, đơn vị, nguồn phát và quy tắc giá trị** để PromQL có thể tổng hợp v1/v2 theo cùng mô hình.

Các nhãn phục vụ vòng đời target như `instance`, `pod` có thể đổi khi rollout. Điều không nên thay đổi tùy tiện là cách biểu diễn **chiều nghiệp vụ** như `route`, `method`, `code`, hoặc cách platform gắn `env`/`cluster`.

### Sơ đồ vòng đời

```mermaid
flowchart LR
    A["Ứng dụng v1<br/>metric + nhãn chuẩn"] --> P["Prometheus scrape<br/>thêm job/instance/env"]
    B["Ứng dụng v2<br/>metric + nhãn chuẩn"] --> P
    P --> T["TSDB: series theo target"]
    T --> Q["PromQL: rate rồi sum by(service, route)"]
    Q --> R["Recording/Alerting rules"]
    Q --> G["Grafana"]
    X["Nếu v2 đổi route -> endpoint"] -.-> Y["Selector và grouping lệch<br/>cần migration schema"]
    X -.-> B
```

**Trường hợp bình thường:** rolling deployment từ v1 sang v2 làm số replica v1 giảm và v2 tăng; truy vấn cấp service vẫn đúng nếu hai phiên bản giữ cùng định nghĩa metric. **Trường hợp nguy hiểm:** một phần fleet phát `route` còn phần khác phát `endpoint`; dashboard theo route có thể phản ánh chỉ một phần traffic mà không hiển thị lỗi rõ ràng.

## 4. Phân loại thay đổi tương thích và breaking change

| Thay đổi từ v1 sang v2 | Phân loại | Lý do/hành động |
| --- | --- | --- |
| Counter tiếp tục tăng theo cùng sự kiện, cùng metric và nhãn | **Tương thích** | Khác giá trị mẫu là bình thường |
| Bổ sung instrumentation cho một route template mới thật sự | Thường tương thích nếu nằm trong contract | Có thêm series do chiều route mở rộng có kiểm soát |
| Đổi `route` thành `endpoint` | **Breaking** | Tên nhãn đổi, selectors và grouping không còn tương thích |
| Đổi `route="/orders/{id}"` thành `route="/orders/:id"` | **Breaking về tập giá trị** | Những queries lọc route cụ thể không còn khớp |
| Thêm `version="v2"` vào mọi metric vốn không có nhãn ấy | **Breaking về danh tính** | Tất cả các series của v2 khác v1, tăng churn và cardinality |
| Bỏ `code` vì muốn ít nhãn | **Breaking** | Mất khả năng tính tỷ lệ lỗi; có thể va chạm các chuỗi |
| Đổi đơn vị latency từ giây thành millisecond nhưng giữ `_seconds` | **Breaking về ngữ nghĩa** | Alert/p95 có thể sai theo hệ số 1.000 |
| Đổi Counter thành Gauge cùng tên | **Breaking về kiểu đo** | `rate` không còn đúng nghĩa |
| Đổi “đếm request hoàn tất” thành “đếm request được nhận” | **Breaking về ngữ nghĩa** | Hành vi lúc timeout/exception khác dù schema nhìn giống |
| Thay classic histogram bằng loại histogram khác mà không xem downstream | Cần kế hoạch tương thích riêng | Truy vấn `_bucket` cũ hoặc xử lý phân vị có thể không còn phù hợp |
| Sửa HELP cho rõ ngữ pháp mà giữ nguyên định nghĩa | Thường tương thích | Vẫn nên review/test metadata |
| Thêm metric hoàn toàn mới, không sửa metric cũ | Thường tương thích | Theo dõi cardinality và tài nguyên phát sinh |

Thay đổi “tương thích” không có nghĩa không cần kiểm thử. Ví dụ thêm một route mới vẫn tăng số series, có thể làm dashboard sinh thêm đường hoặc thay đổi cơ cấu lỗi của service. Thêm giá trị cho một nhãn có **miền giá trị được phép** cũng cần cân nhắc nếu alert hay dashboard đang giả định danh mục cố định.

### Nhãn mới không mặc nhiên là tùy chọn

Trong time series, nhãn không phải một trường “optional” như trong một số API JSON. Nếu v1 không có `region` còn v2 thêm `region="ap-southeast-1"`, những mẫu của v1 và v2 có **khóa định danh khác nhau**. Nếu v2 đột nhiên bỏ lại nhãn này ở một phần requests, mỗi tổ hợp có/không có nhãn tạo ra series riêng, làm việc aggregation khó đoán.

Ngoại lệ mô hình dữ liệu: nhãn có **giá trị rỗng** tương đương với nhãn không tồn tại trong định danh Prometheus. Không nên dựa vào ngoại lệ đó để thiết kế migration; dùng nhãn có ý nghĩa và kiểm soát rõ nguồn giá trị sẽ dễ hiểu hơn.

## 5. Đừng đưa phiên bản ứng dụng vào mọi metric chỉ để biết “bản nào”

Một lựa chọn dễ gặp là:

```text
# v1
checkout_http_requests_total{service="checkout",version="v1",route="/orders/{id}"} 200

# v2
checkout_http_requests_total{service="checkout",version="v2",route="/orders/{id}"} 10
```

Điều này tạo **hai họ series theo nhãn version**. Việc thêm version có thể hợp lý nếu nhóm thực sự cần phân tích latency/error theo bản release, nhưng cũng làm tăng cardinality và churn sau mỗi rollout. Không phải mọi metric đều cần nhãn phiên bản. Nếu đã có version trong metric contract, phải duy trì nó có chủ đích; đừng thêm/bỏ một cách tự phát giữa các bản.

Một lựa chọn khác là metric thông tin build:

```text
# HELP checkout_build_info Build information for the running checkout process.
# TYPE checkout_build_info gauge
checkout_build_info{version="2.1.0",revision="a1b2c3"} 1
```

Với cách này, `version`/`revision` nằm trong **một metric thông tin được quản lý**; metrics request, latency, queue depth vẫn giữ tập nhãn nghiệp vụ ổn định. Khi scrape, các nhãn `job`/`instance` chung giúp xác định phiên bản tương ứng của target.

Trong dashboard phân tích một lần deploy, có thể hiển thị build info như panel riêng hoặc kết hợp các vector có nhãn target phù hợp. Không tùy tiện nhân/chia dữ liệu request theo build info nếu không nắm rõ vector matching, vì join sai có thể tạo duplicate, mất dữ liệu hoặc làm sai tỷ lệ.

## 6. Lab: hai phiên bản chạy song song nhưng schema metric thống nhất

Lab dùng **Python**, thư viện `prometheus-client` và một Prometheus để quan sát. Hai process mô phỏng checkout v1/v2 có cùng tên metric và tên nhãn, trong khi một bản thứ ba cố ý đổi nhãn để quan sát hậu quả. Chỉ thực hiện tại môi trường thử nghiệm; các port trong ví dụ không được mở công khai.

### Bước 1 — Tạo ứng dụng mô phỏng

Tạo file `contract_demo.py` trong thư mục lab cá nhân:

```python
import argparse
import time

from prometheus_client import Counter, Gauge, Histogram, start_http_server

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, required=True)
parser.add_argument("--version", required=True)
parser.add_argument("--schema", choices=["stable", "broken"], default="stable")
args = parser.parse_args()

# Chỉ mode broken mới đổi tên nhãn nghiệp vụ.
route_label = "route" if args.schema == "stable" else "endpoint"

REQUESTS = Counter(
    "checkout_http_requests_total",
    "Total completed HTTP requests in checkout.",
    [route_label, "method", "code"],
)
DURATION = Histogram(
    "checkout_http_request_duration_seconds",
    "Time to complete HTTP requests in seconds.",
    [route_label, "method"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
)
BUILD = Gauge(
    "checkout_build_info",
    "Information about the checkout application build.",
    ["version"],
)
BUILD.labels(version=args.version).set(1)

# Khởi tạo một số giá trị nhãn hữu hạn đã biết.
for code in ("200", "500"):
    REQUESTS.labels("/orders/{id}", "GET", code).inc(0)

# Demo: metrics HTTP được phục vụ trên loopback của host.
start_http_server(args.port, addr="127.0.0.1")
print(f"checkout {args.version}: port={args.port}, schema={args.schema}")

n = 0
while True:
    n += 1
    code = "500" if n % 10 == 0 else "200"
    REQUESTS.labels("/orders/{id}", "GET", code).inc()
    DURATION.labels("/orders/{id}", "GET").observe(
        0.12 if code == "500" else 0.02
    )
    time.sleep(1)
```

Code cố ý phát ra hai counter child `code=200` và `code=500` ngay từ đầu với giá trị 0 để các truy vấn rate có đủ dữ liệu sau vài lần scrape. Độ trễ là dữ liệu giả lập để minh họa; không dùng nó làm kết luận hiệu năng thật. Hai tiến trình có Counter độc lập, nên tại cùng thời điểm giá trị tích lũy của v1 và v2 không bắt buộc giống nhau.

### Bước 2 — Chạy hai bản có cùng hợp đồng

Mỗi lệnh chạy ở một terminal riêng:

```bash
python -m pip install prometheus-client
python contract_demo.py --port 8011 --version v1 --schema stable
```

```bash
python contract_demo.py --port 8012 --version v2 --schema stable
```

Kiểm tra:

```bash
curl -fsS http://127.0.0.1:8011/metrics
curl -fsS http://127.0.0.1:8012/metrics
```

Hai endpoint cùng công bố `checkout_http_requests_total` và `checkout_http_request_duration_seconds`, cùng nhãn `route`/`method`/`code` thích hợp. Riêng `checkout_build_info` có nhãn `version="v1"` hoặc `version="v2"`. Các số liệu tích lũy tăng độc lập.

### Bước 3 — Scrape cả hai phiên bản

Ví dụ cấu hình tối thiểu khi **Prometheus và hai process Python cùng chạy trên host**, hoặc bổ sung job tương ứng vào `prometheus.yml` hiện có:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: checkout-contract
    static_configs:
      - targets: ["127.0.0.1:8011", "127.0.0.1:8012"]
        labels:
          service: checkout
          env: lab
```

Nếu Prometheus chạy bên trong container, `127.0.0.1` là địa chỉ của container, **không phải host**. Khi đó cần endpoint/hostname mà container truy cập được. Dùng `promtool check config prometheus.yml` nếu có công cụ, nạp lại cấu hình và kiểm tra `/targets`: cả hai target `checkout-contract` phải là `UP`.

### Bước 4 — Chứng minh truy vấn vẫn thống nhất qua rollout

Chạy từng truy vấn riêng tại trang Prometheus:

```promql
# Mỗi target có những bản build nào?
checkout_build_info{job="checkout-contract"}
```

```promql
# Mỗi instance có những series Counter nào?
count by (instance, route, method, code) (
  checkout_http_requests_total{job="checkout-contract"}
)
```

```promql
# Tổng request/giây theo service và route, gồm cả hai phiên bản.
sum by (service, route) (
  rate(checkout_http_requests_total{job="checkout-contract"}[1m])
)
```

```promql
# Tỷ lệ 5xx theo service khi các series đã đủ mẫu.
sum by (service) (
  rate(checkout_http_requests_total{job="checkout-contract",code=~"5.."}[1m])
)
/
sum by (service) (
  rate(checkout_http_requests_total{job="checkout-contract"}[1m])
)
```

```promql
# p95 latency từ classic histogram, giữ nhãn le khi gom bucket.
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(checkout_http_request_duration_seconds_bucket{job="checkout-contract"}[1m])
  )
)
```

Với Counter, **tính `rate` trước khi `sum`** để xử lý reset từng instance đúng cách. Với classic histogram, giữ `le` trong aggregation trước `histogram_quantile`. Cần ít nhất hai mẫu để `rate` có kết quả; nếu vừa khởi chạy lab, hãy quan sát thêm các lần scrape trước khi đánh giá.

Kỳ vọng: hai instance xuất hiện riêng, nhưng truy vấn tổng hợp theo `service,route` gom được traffic của cả v1 lẫn v2. Đây là mục tiêu của metric contract ổn định.

### Bước 5 — Cố ý tạo breaking change

Trong terminal thứ ba, chạy:

```bash
python contract_demo.py --port 8013 --version v3 --schema broken
```

Thêm target `127.0.0.1:8013` vào **cùng job** `checkout-contract` của lab, reload và đợi scrape. Bản v3 phát tên metric không đổi nhưng dùng nhãn `endpoint` thay `route`.

Kiểm tra theo từng truy vấn:

```promql
# Những series có nhãn route không rỗng:
count by (instance) (
  checkout_http_requests_total{job="checkout-contract",route!=""}
)
```

```promql
# Những series thiếu route (vì matcher ="" khớp cả nhãn vắng mặt):
count by (instance) (
  checkout_http_requests_total{job="checkout-contract",route=""}
)
```

```promql
# Những series dùng endpoint:
count by (instance, endpoint) (
  checkout_http_requests_total{job="checkout-contract",endpoint!=""}
)
```

```promql
# Truy vấn vốn dành cho tất cả phiên bản, nhưng giờ có nhóm thiếu route:
sum by (service, route) (
  rate(checkout_http_requests_total{job="checkout-contract"}[1m])
)
```

Kỳ vọng: v3 không có nhãn `route`; biểu thức `sum by(service,route)` có thể hiện một nhóm **không mang nhãn route** bên cạnh nhóm `route="/orders/{id}"`. Nếu dashboard chỉ lọc `route="/orders/{id}"`, nó bỏ qua traffic của v3. Không nên nhìn `up=1` rồi kết luận telemetry hoàn toàn tương thích.

**Dọn lab:** dừng ba tiến trình Python bằng `Ctrl+C`, xóa job lab khỏi cấu hình Prometheus đang dùng hoặc dừng Prometheus lab. Không cần xóa TSDB production để dọn một thử nghiệm; series cũ sẽ hết hiệu lực theo cơ chế staleness và còn lịch sử đến khi hết retention.

## 7. Kiểm thử tự động hợp đồng giữa hai phiên bản

Lỗi nhãn thường chỉ được phát hiện khi đã deploy vì unit test nghiệp vụ vẫn thành công. Có thể thêm một **contract test** vào CI để bắt việc một phiên bản tự ý đổi tên metric, loại, HELP, tên nhãn hoặc đổi số bucket.

### 7.1. So sánh exposition ở mức family và samples

Ví dụ `verify_metric_contract.py` chạy với hai endpoint v1/v2 đang hoạt động:

```python
from urllib.request import urlopen
from prometheus_client.parser import text_string_to_metric_families

URL_V1 = "http://127.0.0.1:8011/metrics"
URL_V2 = "http://127.0.0.1:8012/metrics"

def contract(url):
    with urlopen(url, timeout=5) as response:
        exposition = response.read().decode("utf-8")

    result = {}
    for family in text_string_to_metric_families(exposition):
        if not family.name.startswith("checkout_"):
            continue
        # Version là nội dung của metric thông tin build, không phải
        # schema của Counter/Histogram nghiệp vụ cần so sánh.
        if family.name == "checkout_build_info":
            continue

        # Bỏ các sample _created phụ trợ; so tên sample và TÊN nhãn.
        sample_shapes = {
            (sample.name, tuple(sorted(sample.labels.keys())))
            for sample in family.samples
            if not sample.name.endswith("_created")
        }
        result[family.name] = {
            "type": family.type,
            "help": family.documentation,
            "samples": tuple(sorted(sample_shapes)),
        }
    return result

old = contract(URL_V1)
new = contract(URL_V2)

if old != new:
    only_old = sorted(set(old) - set(new))
    only_new = sorted(set(new) - set(old))
    changed = sorted(k for k in set(old) & set(new) if old[k] != new[k])
    raise AssertionError(
        f"Metric contract changed: removed={only_old}, "
        f"added={only_new}, modified={changed}"
    )

print("PASS: Metric types, HELP, sample names and label keys match.")
```

Khi hai endpoints v1/v2 của lab đang chạy, kiểm thử kỳ vọng **PASS**. Nếu thay `URL_V2` thành `http://127.0.0.1:8013/metrics` cho phiên bản cố ý `broken`, tập tên nhãn của Counter/Histogram sẽ khác và test kỳ vọng **FAIL**.

Kiểm thử này chỉ là **bước khởi đầu**: nó không xác minh ngữ nghĩa nghiệp vụ, đơn vị thực tế, giới hạn **giá trị** nhãn, chính sách histogram bucket hay cách thư viện phát metric trong mọi tình huống. Với hệ thống lớn, nên dùng test fixture tạo đủ các child nhãn chuẩn, kiểm tra tập giá trị được phép, bucket boundaries, naming/units và kiểm thử PromQL trên dữ liệu mô phỏng. Không so các con số Counter giữa hai version vì chúng độc lập và có thể khác nhau hợp lệ.

### 7.2. Kết hợp promtool và kiểm thử rules

Khi cài `promtool`:

```bash
# Kiểm tra cấu hình Prometheus.
promtool check config prometheus.yml

# Kiểm tra cú pháp rules nếu dự án có file rules.yml.
promtool check rules rules.yml

# Kiểm tra độ đúng đắn các dòng exposition từ một endpoint.
curl -fsS http://127.0.0.1:8011/metrics | promtool check metrics
```

Các lệnh xác minh cú pháp và một số quy ước, **không** bảo đảm hai phiên bản giữ nguyên ý nghĩa metric. Cần contract test cùng kiểm thử các biểu thức PromQL/alert mà tổ chức phụ thuộc. Khi thay schema, một rule vẫn **đúng cú pháp** nhưng trả vector rỗng là lỗi tương thích đáng kể.

## 8. Migration an toàn khi buộc phải đổi tên metric hoặc nhãn

Không phải lúc nào cũng giữ schema cũ mãi. Ví dụ tổ chức muốn chuẩn hóa từ `http_server_duration_milliseconds` sang `http_server_request_duration_seconds`, hoặc đổi nhãn `endpoint` thành `route` trên nhiều ứng dụng. Hãy xem đây là **thay đổi API có người tiêu thụ**, không phải refactor nội bộ đơn giản.

### 8.1. Quy trình expand → migrate → contract

```mermaid
flowchart LR
    A["Khảo sát contract và consumers"] --> B["Expand: hỗ trợ cách đọc mới<br/>vẫn giữ dữ liệu cũ"]
    B --> C["Migrate: cập nhật PromQL,<br/>rules, dashboard, alerts"]
    C --> D["Xác minh trên fleet hỗn hợp"]
    D --> E["Contract: loại đường cũ<br/>khi đã hết phụ thuộc"]
```

Quy trình chi tiết:

1. **Kiểm kê:** metric/nhãn cũ được dùng ở đâu: Grafana dashboard variables, recording/alerting rules, SLO burn-rate, API clients, export/remote-write, notebook phân tích?
2. **Định nghĩa schema mới:** tên, kiểu, unit, labels, danh mục giá trị, cách xử lý no-data, bộ phận sở hữu và điều kiện chuyển đổi.
3. **Xác định cửa sổ đồng tồn tại:** bao lâu fleet còn chạy v1/v2, bao lâu dashboard phải xem lịch sử cũ, khi nào đủ an toàn để bỏ contract cũ?
4. **Chuẩn bị đường đọc tương thích:** cập nhật dashboard/rules hoặc tạo recording rule chuyển đổi được kiểm chứng. Thử riêng trường hợp rollout, restart và target thiếu.
5. **Triển khai ứng dụng có kiểm soát:** theo dõi cả hai tên/schema trong thời gian chuyển đổi, kiểm tra số series và việc scrape thành công.
6. **Kiểm chứng đầu-cuối:** so với nguồn sự thật, so traffic tổng và các phân nhóm, kiểm tra alert firing/no-data và Grafana.
7. **Gỡ schema cũ:** chỉ khi không còn consumer phụ thuộc; không xóa TSDB để “ẩn” sự thay đổi, vì dữ liệu lịch sử có thể còn trong retention.

### 8.2. Dual-publish: hữu ích nhưng dễ đếm trùng

Trong một thời gian chuyển đổi, ứng dụng có thể xuất cả tên cũ và tên mới:

```text
# Cũ — chỉ còn phục vụ consumer cũ.
checkout_http_requests_total{route="/orders/{id}",code="200"} 500

# Mới — cùng một đại lượng, nhưng tên/nhãn mới.
checkout_requests_completed_total{endpoint="/orders/{id}",status_code="200"} 500
```

Điều này cho phép consumer cũ vẫn hoạt động khi consumer mới được chuyển dần. Nhưng đó là **hai họ series đo cùng sự kiện**; truy vấn vô tình cộng cả hai sẽ **đếm đôi**. Chi phí scrape, WAL/TSDB, remote storage cũng tăng trong giai đoạn dual-publish. Phải có thời điểm dừng và owner chịu trách nhiệm; không biến hai tên metric đồng nghĩa thành trạng thái vĩnh viễn không cần thiết.

Đối với Histogram, đặc biệt cẩn thận khi dual-publish các bucket; điều kiện bucket và đơn vị phải được chuẩn hóa trước khi so sánh hay hợp nhất. Không cộng p95 của hai nguồn hoặc lấy trung bình hai quantile độc lập.

### 8.3. Query-time compatibility là cầu nối, không thay thế schema

Một cách tạm thời trong quá trình nâng cấp **chỉ nhãn** từ `endpoint` sang `route` là dùng `label_replace`:

```promql
# Chuyển endpoint thành route ở vector kết quả của nhánh legacy.
label_replace(
  rate(checkout_http_requests_total{endpoint!=""}[5m]),
  "route", "$1", "endpoint", "(.+)"
)
```

Lưu ý: biểu thức trên **thêm nhãn route** vào vector mà vẫn còn nhãn `endpoint`; nó không sửa dữ liệu gốc trong TSDB. Có thể nhóm kết quả sau đó bằng `sum by(service,route)` nếu các nguồn đo **không chồng lặp**, nhưng phải chứng minh không cùng một request/target bị tính hai lần. Khi một target vừa phát hai schema hoặc khi cửa sổ `rate[5m]` chứa dữ liệu trước/sau thay nhãn, việc gộp cả hai nhánh có thể **đếm trùng hoặc tạo đột biến**.

Nếu phiên bản đổi **ý nghĩa** hoặc **đơn vị**, `label_replace` hoàn toàn không giải quyết được. Nếu đổi từ milliseconds sang seconds, phải chuyển đổi đơn vị đúng ở pipeline/recording rule và đặt tên nhất quán; nếu thay cách đếm request, cần chọn lại ngữ nghĩa và có thể chấp nhận không nối lịch sử được.

### 8.4. Khi nào nên tạo tên metric mới?

**Tạo tên mới** là lựa chọn rõ ràng khi:

- Đơn vị thay đổi và tên cũ đã thể hiện đơn vị khác.
- Định nghĩa sự kiện được đếm thay đổi căn bản (ví dụ attempted vs completed).
- Kiểu đo đổi từ Gauge sang Counter hoặc ngược lại.
- Phân bố độ trễ chuyển cách biểu diễn không tương thích với các queries hiện hành.

Đổi tên metric vẫn tạo series mới và đòi hỏi migration, nhưng nó **minh bạch** hơn việc giữ tên cũ rồi âm thầm đổi ý nghĩa. Quy tắc có thể ghi thành policy: **cùng tên = cùng ý nghĩa và unit; thay đổi không tương thích phải công bố contract mới**.

## 9. Tác động lên PromQL, recording rules và alerts

### 9.1. Selector không khớp là lỗi dễ bị bỏ sót

Một alert cũ:

```promql
sum by (service, route) (
  rate(checkout_http_requests_total{code=~"5..",route!=""}[5m])
)
```

Nếu v2 dùng `endpoint` thay `route`, selector `route!=""` loại toàn bộ series mới. Alert có thể từ từ **mất tín hiệu** khi số Pod v1 giảm, ngay cả lúc service trả lỗi 500. `up=1` không bảo đảm metric xuất hiện dưới đúng tên và nhãn cũ.

### 9.2. Recording rule phải có output contract riêng

```yaml
groups:
  - name: checkout-recording
    interval: 30s
    rules:
      - record: service_route:checkout_http_requests:rate5m
        expr: |
          sum by (service, route) (
            rate(checkout_http_requests_total{route!=""}[5m])
          )
```

Rule này tạo series kết quả giữ `service` và `route`, phục vụ dashboards cần hai chiều đó. Nếu input mới không có `route` thì rule không tự chữa, vì nó chỉ nhìn những series có route. Một recording rule trả vector rỗng **không được Prometheus tự chuyển thành zero**. Khi migration, cần kiểm tra sự hiện diện của input và output, không chỉ kiểm tra file YAML hợp lệ.

Nếu tổng hợp theo instance, phải giữ nhãn `instance` ở kết quả. Nếu tổng hợp theo service, phải chắc hai phiên bản cùng dùng cùng quy ước `service` và không tính trùng request.

### 9.3. Alert về lỗi nghiệp vụ phải đi kèm alert về telemetry

Ví dụ alert lỗi 5xx cấp service:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHigh5xxRate
        expr: |
          sum by (service) (
            rate(checkout_http_requests_total{code=~"5.."}[5m])
          ) > 5
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Checkout có nhiều lỗi 5xx"

      - alert: CheckoutMetricSchemaMismatch
        expr: |
          (up{job="checkout-contract"} == 1)
          unless on (job, instance)
          checkout_http_requests_total{job="checkout-contract",route!=""}
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Checkout target UP nhưng thiếu metric với nhãn route"
```

Hai ngưỡng và khoảng thời gian trong ví dụ là **giả định cho lab**. Rule `CheckoutMetricSchemaMismatch` chỉ phù hợp khi contract yêu cầu **mọi target còn UP phải có ít nhất một series Counter mang nhãn route không rỗng**. Nếu ứng dụng không khởi tạo child metric cho đến request đầu tiên, alert có thể báo nhầm; cần khởi tạo các bộ nhãn hữu hạn hoặc cung cấp metric hiện diện/schema riêng. Rule cũng không phát hiện target đã hoàn toàn biến mất khỏi discovery; cần thêm kiểm tra số target kỳ vọng và `up`.

Đối với Counter, `rate` cần đủ mẫu trong cửa sổ; một bản vừa triển khai có thể chưa có dữ liệu để đánh giá. Đừng dùng `or vector(0)` vô điều kiện để giấu tình trạng selector hỏng; điều này có thể biến “mất phép đo” thành “không có lỗi” một cách sai lệch.

### 9.4. Grafana cần kiểm tra lịch sử xuyên các đợt deploy

Một bảng điều khiển đáng tin nên có:

| Panel | Câu hỏi | Kiểm tra khi nâng version |
| --- | --- | --- |
| Request rate theo service/route | Traffic của tất cả phiên bản có được tính? | So tổng traffic với nguồn đối chiếu; xem nhãn route trống |
| 5xx rate và error ratio | Lỗi tăng hay dữ liệu không còn? | Kiểm tra tử số/mẫu số và nhãn `code` |
| p95 latency | Histogram bucket có cùng unit/ngữ nghĩa? | Xác minh bucket labels và cách aggregation |
| Target health | Fleet còn được scrape không? | `up`, số target, discovery labels |
| Build info | Target đang chạy phiên bản nào? | `checkout_build_info` theo `job`/`instance` |
| Telemetry/schema drift | Có targets UP nhưng thiếu metric contract? | So `up` với tập series metric kỳ vọng |

Việc biểu đồ nối hai đường qua thời điểm deploy không chứng minh đó là **một** chuỗi; aggregation có thể che thay đổi nhãn. Khi review, phải kiểm tra cả truy vấn raw ở các thời điểm trước, trong và sau rollout.

## 10. Nhãn từ instrumentation, discovery và relabeling: ai sở hữu?

Không chỉ ứng dụng quyết định tập nhãn cuối cùng. Một phần nhãn do Prometheus gắn từ cấu hình target.

```mermaid
flowchart TD
    A["Instrumentation<br/>route/method/code"] --> E["Kết hợp nhãn metric và target"]
    B["Discovery/static_configs<br/>env/cluster/service"] --> C["relabel_configs<br/>chuẩn hóa target"]
    C --> E
    E --> D["metric_relabel_configs<br/>lọc/chỉnh mẫu"]
    D --> F["TSDB<br/>tên metric + nhãn cuối"]
    F --> G["PromQL/rules/Grafana"]
```

| Giai đoạn | Nhãn phù hợp | Rủi ro khi thay đổi qua phiên bản |
| --- | --- | --- |
| Ứng dụng | `route`, `method`, `code`, `outcome` | SDK/framework mới đổi field hoặc route template |
| Platform/static config | `service`, `env`, `cluster`, `team` | Release config thay `env="production"` thành `env="prod"` |
| Discovery/relabel | `job`, `instance`, metadata target chuẩn hóa | Thay quy tắc relabel làm tất cả series đổi danh tính |
| Metric relabel | Drop/rename nhãn mẫu trước ingest | Thao tác `labeldrop` làm các series khác nhau trở thành trùng nhau |
| PromQL | `sum by(service,route)` | Thay nhãn input làm các nhóm kết quả thay đổi hoặc biến mất |

**Quy định một nguồn sở hữu** cho mỗi chiều, ví dụ router chịu trách nhiệm `route`, Prometheus config chịu trách nhiệm `env`. Nếu ứng dụng đồng thời phát `env="prod"` còn target gắn `env="production"`, kết quả phụ thuộc chính sách `honor_labels` và xử lý xung đột của scrape. Tránh dựa vào xung đột để tạo nhãn; hãy chuẩn hóa ngay từ nguồn và kiểm chứng tập nhãn **sau ingest**.

Các nhãn nội bộ từ service discovery như `__meta_*` phục vụ relabeling và không mặc định được lưu vào TSDB. Nếu cần một nhãn ổn định từ metadata, hãy map nó có chủ đích sang nhãn thông thường và quản lý quy ước giá trị. Không tùy ý đưa UID động hoặc annotation không kiểm soát vào metric.

### Đổi nhãn tại target làm “vỡ” nhiều metrics cùng lúc

Ví dụ chuyển nhãn static config từ:

```yaml
labels:
  service: checkout
  env: production
```

sang:

```yaml
labels:
  service: checkout
  env: prod
```

Tất cả series từ target mang nhãn `env` tương ứng sẽ có **danh tính khác**. Dù ứng dụng không đổi một dòng code nào, dashboards dùng `env="production"` có thể mất dữ liệu hiện tại. Vì vậy, hợp đồng metric cần ghi rõ cả **nhãn do ứng dụng phát** lẫn **nhãn từ pipeline scrape**.

## 11. Cardinality và churn khi thay schema

Giữ schema ổn định có lợi cho cả độ tin cậy lẫn chi phí. Giả sử metric có:

```text
15 route templates
 4 methods
 5 status codes
20 instances
 2 environments
----------------
15 × 4 × 5 × 20 × 2 = 12.000 tổ hợp tối đa
```

Đây là **giới hạn tổ hợp giả định** cho một tên metric khi mọi kết hợp đều xuất hiện. Khi thêm nhãn `version` với 3 bản, giới hạn có thể nhân lên đến **36.000**; thực tế thường thấp hơn và phụ thuộc việc các phiên bản chạy đồng thời, nhưng churn lúc rollout vẫn tăng.

Nếu histogram classic có 10 ranh giới bucket hữu hạn, mỗi tổ hợp nhãn có thể tạo **11 bucket series (gồm `+Inf`) + `_sum` + `_count` = 13 series**. Nếu toàn bộ 12.000 tổ hợp đều áp dụng cho histogram, có thể lên đến **156.000** series. Đây là cách ước lượng classic histogram; native histogram có mô hình biểu diễn khác.

Đổi tên nhãn `route` thành `endpoint` thường không nhân đôi số series **hoạt động ổn định mãi mãi**, nhưng trong giai đoạn rollout có thể khiến các series cũ và mới cùng xuất hiện trong lịch sử và head TSDB. Nếu dùng dual-publish, số series đồng thời tăng rõ hơn vì cùng một ứng dụng xuất hai bộ dữ liệu. Sau rollout, TSDB còn lịch sử cũ đến khi hết retention.

Theo dõi các chỉ số:

```promql
# Số series head của Prometheus tại thời điểm quan sát.
prometheus_tsdb_head_series
```

```promql
# Số mẫu scrape từ target.
scrape_samples_scraped{job="checkout-contract"}
```

```promql
# Thời gian scrape và trạng thái target.
scrape_duration_seconds{job="checkout-contract"}
```

```promql
up{job="checkout-contract"}
```

```promql
# Series Counter hiện hành theo instance.
count by (instance) (
  checkout_http_requests_total{job="checkout-contract"}
)
```

`prometheus_tsdb_head_series` thuộc toàn Prometheus, không riêng một job. Cần xem thêm số series theo metric/instance để đánh giá đúng phần tăng trưởng do rollout.

## 12. Checklist review metric contract trước khi deploy

### Trước khi merge code

1. **Tên metric:** có giữ nguyên với cùng ý nghĩa? Có đổi hậu tố đơn vị hoặc tên prefix mà không có kế hoạch chuyển không?
2. **TYPE:** Counter/Gauge/Histogram có giữ nguyên? Thư viện/client mới có đổi cách phát metadata?
3. **Semantics:** request bắt đầu hay hoàn tất? Có thay quy tắc tính lỗi/timeout/cancelled?
4. **Units:** dùng seconds, bytes hay tỷ lệ 0–1? Ngưỡng alert đã dùng đơn vị nào?
5. **Nhãn:** có thêm, bỏ, đổi tên hoặc đổi **giá trị chuẩn hóa** không? Có miền giá trị động từ người dùng hoặc request?
6. **Nguồn nhãn:** app, platform hay relabel đang sở hữu? Có xung đột `env`, `service`, `job`?
7. **Histogram:** buckets, nhãn `le`, kiểu histogram và cách tính quantile có phù hợp với queries hiện hành?
8. **No data:** metric có được khởi tạo zero khi có tập nhãn cố định, hay chỉ xuất sau event đầu tiên? Alert thiếu metric có thể báo sai không?
9. **Consumers:** mọi dashboard, rule, Alertmanager routing và downstream sử dụng đã được kiểm tra?
10. **Cardinality:** số series, churn, scrape duration và chi phí lưu trữ dự kiến có nằm trong ngân sách?

### Trong rolling deployment

1. Kiểm tra `up` và số targets v1/v2 đang chạy; tránh chỉ nhìn build info mà bỏ sức khỏe scrape.
2. Kiểm tra raw exposition của ít nhất một instance mỗi phiên bản.
3. So sánh kết quả truy vấn theo `service`, `route`, `code` và histogram p95.
4. Xem có nhóm route/nhãn trống, selector trả rỗng hoặc alert bất ngờ ngừng firing.
5. Theo dõi số series/samples và scrape duration; chú ý dual-publish gây tăng tải.
6. Đối chiếu với số liệu giao dịch/logs để kiểm tra không mất hoặc đếm trùng traffic.

### Sau rollout

1. Kiểm tra toàn fleet dùng schema đã được chấp thuận.
2. Xem dashboard ở cả khoảng **trước–trong–sau** deploy, không chỉ instant query mới nhất.
3. Xác nhận recording/alerting rules không còn tham chiếu tên hoặc nhãn cũ ngoài kế hoạch.
4. Gỡ compatibility layer/dual-publish khi đủ điều kiện.
5. Ghi lại thay đổi hợp đồng, tác động cardinality và bài học rút ra cho release tiếp theo.

## 13. Runbook điều tra khi nâng phiên bản làm mất metric

| Hiện tượng | Nguyên nhân khả dĩ | Cách điều tra |
| --- | --- | --- |
| `up=1` nhưng dashboard không có traffic | Đổi tên metric, nhãn hoặc selector | So `/metrics` giữa v1/v2; chạy raw selector và kiểm tra nhãn mới |
| Traffic theo route chỉ bằng một phần thực tế | Fleet hỗn hợp `route`/`endpoint` | `count by(instance)`, lọc `route!=""` và `route=""` |
| Recording rule còn tồn tại nhưng không cập nhật | Input vector rỗng, aggregation sai nhóm | Đánh giá trực tiếp `expr` trong rule; kiểm tra no-data |
| Alert về 5xx không firing sau deploy | `code` đổi thành `status` hoặc giá trị mã thay đổi | Xem Counter trên endpoint và selector `code=~"5.."` |
| p95 latency tăng/giảm 1.000 lần | Đổi milliseconds ↔ seconds | Kiểm tra tên metric, units, exporter code và ngưỡng |
| Counter rate đột ngột rỗng | Series mới chưa đủ mẫu, nhãn đổi, target mất | Xem `up`, `count_over_time`, scrape interval và labels |
| TSDB series tăng mạnh khi rollout | Thêm `version`, dual-publish, nhãn động | Xem metric-family counts, head series, nhãn tạo churn |
| Query cộng gấp đôi sau migration | Cộng cả metric cũ và mới chứa cùng sự kiện | Tách hai nguồn; chỉ chọn một nguồn canonical tại một thời điểm |
| Metrics trùng nhãn sau `labeldrop` | Hai series ban đầu khác nhau bị gộp vào cùng danh tính | Sửa instrumentation/relabel; Prometheus không tự cộng mẫu |
| `up=0` hoặc target biến mất | Lỗi endpoint/network/discovery, không hẳn lỗi contract metric | Kiểm tra target scrape và relabel trước khi xét schema |

**Trình tự gỡ lỗi thực tế:**

1. **Khoanh vùng phiên bản:** dùng inventory hoặc `checkout_build_info` để xác định release bắt đầu đổi tín hiệu.
2. **Đối chiếu nguồn:** so tên metric, TYPE, HELP, sample labels và giá trị ví dụ tại `/metrics` của v1/v2.
3. **Xác minh pipeline:** `/targets`, `up`, discovery và `relabel_configs`, `metric_relabel_configs` có biến đổi nhãn không?
4. **Kiểm tra truy vấn raw:** chưa aggregation, xác nhận series tồn tại; sau đó mới chạy `rate`, `sum by`, histogram quantile.
5. **Đánh giá chất lượng dữ liệu:** có đủ samples, có dữ liệu thiếu, có duplicate/double count khi chạy song song?
6. **Khắc phục hợp đồng:** khôi phục schema tương thích hoặc triển khai migration rõ ràng, không chỉ thay màu panel Grafana.
7. **Xác minh hậu sửa:** kiểm tra cả tỷ lệ lỗi, SLO, rules, Alerts, Grafana và chi phí TSDB; lưu lại tình huống thành regression test.

## 14. Bài tập tự đánh giá

### Bài 1 — Phân biệt thay đổi tương thích

Đánh giá năm thay đổi sau:

1. v2 giữ `checkout_http_requests_total{route,method,code}` nhưng Counter tăng nhanh hơn do traffic tăng.
2. v2 đổi giá trị `route="/orders/{id}"` thành `route="/orders/:id"`.
3. v2 thêm nhãn `git_sha` vào mọi metric request.
4. v2 sửa HELP từ “HTTP requests handled” thành “Completed HTTP requests”, nhưng logic vẫn như cũ.
5. v2 giữ tên `checkout_request_duration_seconds` nhưng bắt đầu xuất milliseconds.

**Gợi ý:** (1) tương thích; (2) thay đổi schema về giá trị nhãn; (3) thay danh tính và gây churn; (4) thường không breaking nếu chỉ diễn đạt lại đúng semantics; (5) breaking nghiêm trọng do đơn vị sai với tên.

### Bài 2 — Giải thích dashboard mất traffic khi rollout

Trong 10 replica checkout, 6 replica v1 xuất nhãn `route`, 4 replica v2 xuất nhãn `endpoint`. Truy vấn dashboard là:

```promql
sum by (service, route) (
  rate(checkout_http_requests_total{route="/orders/{id}"}[5m])
)
```

**Câu hỏi:** Dashboard có phản ánh đầy đủ traffic không? Làm sao xác minh?

**Gợi ý:** Không: selector `route="/orders/{id}"` chỉ khớp các series có route, bỏ v2 không có nhãn đó. So raw metric và số target theo nhãn:

```promql
count by (instance) (checkout_http_requests_total{route!=""})
```

```promql
count by (instance) (checkout_http_requests_total{endpoint!=""})
```

Phải kiểm tra `up` và dữ liệu của từng phiên bản; không tự gộp hai schema khi chưa chắc chúng đếm các sự kiện không chồng lặp.

### Bài 3 — Chọn chiến lược migration

Nhóm muốn đổi metric `checkout_processing_time_milliseconds` thành `checkout_request_duration_seconds`. Hãy đề xuất các bước:

1. Công bố contract mới với đơn vị giây, định nghĩa chính xác, loại metric và nhãn được chuẩn hóa.
2. Kiểm thử cả metric cũ và mới ở staging; xác minh phép đổi đơn vị và schema.
3. Chuẩn bị dashboard/rules mới, xác định khoảng dual-publish hoặc compatibility cần thiết.
4. Deploy theo đợt, so sánh dữ liệu, tránh cộng chồng hai phép đo cùng sự kiện.
5. Loại đường cũ khi không còn consumers, không xóa lịch sử TSDB.

**Đáp án đạt** phải nêu rõ vì sao không thể chỉ giữ tên `_milliseconds` rồi đổi nội dung sang giây, và vì sao truy vấn không thể lấy p95 trung bình của hai histogram khác unit.

### Bài 4 — Viết một contract test

Từ lab, hãy viết thêm một assertion đảm bảo:

- Các sample của Counter HTTP **luôn** có tập tên nhãn `route`, `method`, `code`.
- Không sample Counter HTTP nào có nhãn `request_id` hoặc `endpoint`.
- `checkout_build_info` có thể có giá trị `version` khác nhau nhưng **không làm thay đổi** schema của các metrics request.

**Gợi ý:** duyệt các samples trong `text_string_to_metric_families`, so `set(sample.labels.keys())` với tập mong đợi và thất bại khi phát hiện thay đổi. Nên có fixture tạo đủ cả traffic thành công và 5xx để không bỏ sót child nhãn.

### Bài 5 — Theo dõi sau release

Giả sử sau deploy số series TSDB head tăng 30% và latency dashboard xuất hiện nhóm không có nhãn `route`. Hãy chọn bước điều tra đầu tiên.

**Gợi ý:** kiểm tra một target v1 và v2 tại `/metrics`; so tên metric, nhãn và build info, xác định nguồn nhãn `route` có đổi hay không; sau đó xem các queries `count by(instance,route)` và `prometheus_tsdb_head_series`. Việc tăng tài nguyên có thể do dual-publish hoặc đổi nhãn nhưng không đủ bằng chứng để quy trách nhiệm ngay; cần loại trừ biến động traffic và các jobs khác.

## 15. Kết luận: metric schema là một API cần bảo trì

Giữ tên và tập nhãn nhất quán **không phải để mọi phiên bản phát cùng số**, mà để dữ liệu các phiên bản được tìm, tổng hợp và cảnh báo theo **cùng một hợp đồng**. Tên metric, kiểu, đơn vị, ý nghĩa, tên nhãn và miền giá trị là phần của hợp đồng ấy. Khi schema ổn định, việc thay Pod, tăng replica hay deploy v2 chỉ tạo các series theo target như mong đợi; PromQL, Grafana và recording/alerting rules có thể tiếp tục theo dõi service xuyên các đợt triển khai.

Nếu phải thay đổi không tương thích, hãy **kiểm kê consumer → định nghĩa schema mới → triển khai compatibility có giới hạn → migrate queries/rules → kiểm thử fleet hỗn hợp → gỡ contract cũ**. Trong mọi giai đoạn, theo dõi lỗi dữ liệu thiếu, nguy cơ đếm trùng, cardinality và chi phí TSDB. Coi metric như một API có versioning và regression tests sẽ giúp Prometheus trở thành nguồn số liệu đáng tin cậy khi hệ thống phát triển.
