# Phát hiện rồi sửa thiết kế nhãn làm tăng số chuỗi

Một ứng dụng thương mại điện tử có CPU và request rate ổn định, nhưng Prometheus ngày càng tốn RAM, số series ở TSDB head tăng liên tục và dashboard latency chậm. Một thay đổi instrumentation đã đưa **đường dẫn thực /orders/873615**, **order_id** hoặc **user_id** vào nhãn của Counter và histogram. Mỗi ID mới làm xuất hiện thêm các time series, dù nhóm vận hành chỉ cần route **/orders/{order_id}**.

Bài thuộc chương **Thực hành tổng hợp** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nó kết hợp thiết kế metric labels, scrape, discovery/relabeling, TSDB, PromQL, recording/alerting rules, Grafana và xử lý hiệu năng/cardinality. Đây là dự án đầu-cuối: **xác định nguyên nhân → đo mức ảnh hưởng → sửa thiết kế tại nguồn → xác minh tính đúng dữ liệu → triển khai canary với rollback**.

**Tình huống lab:** dịch vụ giả lập **shop-api** có hai instances, cung cấp endpoint đơn hàng. Phiên bản BAD gắn raw URL path vào label **route**; phiên bản FIXED gắn route template có số lượng giá trị giới hạn. Người học sẽ theo dõi số series, tốc độ tạo series, số samples mỗi scrape và xác nhận Counter, classic histogram, alerting còn đúng.

**Mục tiêu sau bài học**

1. Tính upper bound của số series theo tích các chiều label và hiểu vì sao số thực tế có thể thấp hơn.
2. Phân biệt series active theo PromQL, series trong head, series churn và samples/s.
3. Tìm metric/label gây tăng series bằng PromQL, API /status/tsdb và /series, self-metrics và exporter exposition.
4. Loại raw path, order_id, user_id khỏi metric label mà vẫn giữ **job**, **instance**, HTTP method, code và route template phù hợp.
5. Tính tác động của classic histogram bucket count, recording rules và remote-write ingestion.
6. Chọn đúng tầng sửa: app instrumentation trước, metric relabel chỉ là biện pháp tạm có điều kiện, recording rules không giảm local raw series.
7. Xây dashboard/alert checks bảo vệ throughput và latency sau thay đổi.
8. Trình bày kết quả trước–sau, canary, rollback và các giới hạn của head series sau khi sửa.

## 1. Đề bài, phạm vi và điều kiện nghiệm thu

### 1.1. Kiến trúc lab

~~~mermaid
flowchart LR
  Client["Synthetic HTTP requests"] --> A["shop-api A :8001"]
  Client --> B["shop-api B :8002"]
  A -->|/metrics| P["Prometheus :9090"]
  B -->|/metrics| P
  P --> D["PromQL/TSDB diagnostics"]
  P --> R["Recording + alerting rules"]
  D --> G["Grafana (optional)"]
~~~

Các ports/hosts trong bài chỉ là ví dụ cho môi trường test cô lập. **Không bật phiên bản BAD trên hệ thống giám sát production**, không dùng thông tin khách hàng thật và không tạo hàng triệu label values khi không có ngân sách lab.

### 1.2. Nhiệm vụ người học

- **Khảo sát:** thu baseline về self-metrics và số series theo metric/label.
- **Truy nguyên:** xác định raw order ID nằm trong label route của metric nào.
- **Định lượng:** tính chênh lệch cardinality và sample load bằng mô hình có assumptions.
- **Khắc phục:** dùng route template, giới hạn status/method và giữ identity của hai instances.
- **Kiểm thử:** bảo vệ count/rate, histogram percentiles, required metrics và quy tắc cảnh báo.
- **Triển khai:** có staging/canary với GO/HOLD/NO-GO, đo trước–sau và biết rollback.
- **Báo cáo:** ghi kết quả đo thực tế hoặc NOT RUN, không gán phép tính giả định thành telemetry đã quan sát.

### 1.3. Tiêu chí thành công

| Kiểm tra | Điều kiện |
|---|---|
| Culprit được tìm ra | Raw URL/order ID xuất hiện như label value tăng liên tục |
| Thiết kế mới bounded | Label route chỉ có các tên route template đã kiểm soát |
| Giữ source identity | A/B có instance riêng, không merge vào cùng labelset |
| Series family giảm | Với traffic tương đương, count series của metric mục tiêu giảm rõ |
| Churn giảm | Series created/sec không tăng tỷ lệ với order IDs mới |
| Throughput đúng | Request Counter tăng theo request; rate có đơn vị requests/s |
| Latency đúng | Classic histogram bucket/count/sum và histogram_quantile còn hợp lệ |
| Không mất coverage | up, required metrics, alerts và dashboard queries còn dữ liệu |
| Thay đổi an toàn | Có baseline, canary guardrails, approval và rollback |
| Evidence tái hiện | Lưu time range, version, query, label contract và kết quả |

### 1.4. Điểm dễ gây hiểu nhầm: head series không giảm ngay

Khi chuyển BAD sang FIXED trong **cùng một TSDB**, các series cũ có thể còn trong head/index một thời gian dù exporter không expose nữa. Vì vậy không lấy phép so **prometheus_tsdb_head_series ngay 10 giây sau đổi code** để kết luận fix có hiệu lực hay không.

Có thể dùng **hai môi trường TSDB lab riêng** cho hai thử nghiệm có tải giống nhau, hoặc so *series đang hiện diện* theo PromQL và *tốc độ tạo series* qua nhiều scrapes, rồi theo dõi head GC/retention thích hợp. **Không xóa production TSDB** để làm biểu đồ đẹp.

### 1.5. Chuẩn bị công cụ

- Python 3 và thư viện prometheus_client trong môi trường lab.
- Prometheus server và promtool phiên bản phù hợp.
- Terminal, curl, quyền truy vấn HTTP API, RAM/disk giới hạn.
- Trình duyệt biểu thức Prometheus; Grafana là tùy chọn.
- Một thư mục thực hành do người học tự tạo, không phải directory module của bài giảng.

Code/YAML trong bài là **ví dụ để người học tạo ở lab**; tác vụ biên soạn chỉ ghi Markdown được giao, không triển khai ứng dụng hay tạo file bổ sung.

## 2. Lý thuyết cần để giải quyết bài toán

### 2.1. Series identity

Prometheus xác định series bằng tên metric và toàn bộ label pairs. Hai dòng:

~~~text
shop_http_requests_total{method="GET",route="/orders/1",code="200"} 1
shop_http_requests_total{method="GET",route="/orders/2",code="200"} 1
~~~

là **hai series khác nhau**, không phải hai samples của một series. Prometheus không tự nhận ra hai URL cùng thuộc một route template.

### 2.2. Cardinality tăng theo tích các chiều

Với I instances, M methods, R route values và C response codes:

\[
S_\mathrm{upper}=I\times M\times R\times C
\]

Ví dụ **I=4**, **M=2**, **C=3**, **R_BAD=500**, **R_FIXED=10**:

\[
S_\mathrm{BAD}=4\times 2\times 3\times 500=12{,}000
\]

\[
S_\mathrm{FIXED}=4\times 2\times 3\times 10=240
\]

Tỷ lệ giảm upper bound là **98%**. Nhưng số thực tế thấp hơn nếu không phải mọi method/code/route combination đều từng xảy ra; đây không phải kết quả đo Prometheus.

### 2.3. Classic histogram nhân số series

Một classic histogram giả sử có **10 bucket time series** gồm +Inf, thêm **_sum** và **_count**, tổng **12 time series cho mỗi labelset**. Với 12.000 label combinations, một family có thể có **144.000 series**; với 240 combinations còn **2.880 series**.

Đây chỉ là minh họa với **classic histograms**. Native histograms có cấu trúc sample khác, không áp cùng hệ số bucket le như classic histogram.

### 2.4. Series không đồng nghĩa samples/day

Nếu N series có mặt liên tục và scrape interval=15s, số samples/ngày lý tưởng:

\[
samples/day=N\times\frac{86400}{15}=N\times5760
\]

N=12.000 cho **69.120.000 samples/ngày**; N=240 cho **1.382.400 samples/ngày**. Mô hình này giả định tất cả series được expose ở mọi scrape. Raw order IDs thường xuất hiện theo từng request và có churn, vì thế phải đo sample counts thực tế chứ không dùng phép nhân như số đo production.

### 2.5. Phân biệt bốn đại lượng

| Đại lượng | Ý nghĩa | Không phải |
|---|---|---|
| Instant-vector series count | Series có mẫu được instant selector chọn tại thời điểm T | Tất cả series lịch sử |
| TSDB head series | Số series trong head hiện tại | Chính xác active app series tại T |
| Head series created/removed rate | Tốc độ tạo/loại series tại head | Tốc độ requests/s |
| Samples ingested/sec | Samples thực được append/thu thập | Số series và số request user |

Những nhãn biến đổi liên tục tạo **churn** và metadata cost; một giá trị label mới không nhất thiết tạo một sample ở mọi lần scrape nếu code xuất/ẩn metric khác nhau.

### 2.6. Label budget và chi phí ẩn

Một series tiêu thụ metadata, WAL/chunks/index, RAM/CPU và tài nguyên query/remote write. Chi phí phụ thuộc version, retention, histogram type, label string lengths và churn. **Không dùng một hằng số bytes/series** để khẳng định chính xác memory/disk sẽ giảm bao nhiêu khi chưa benchmark.

### 2.7. Nhãn tốt và nhãn nguy hiểm

| Nhãn | Khả năng tăng | Khuyến nghị |
|---|---|---|
| order_id, customer_id, user_id | Gần như tăng theo thực thể | Không làm metric labels |
| trace_id, request_id | Một giá trị/request | Dùng tracing/exemplars thay vì series labels |
| Raw URL, query string | Tăng theo IDs và parameters | Dùng route templates, không query strings |
| method, status class | Nhỏ, có thể biết trước | Thường phù hợp |
| Normalized route template | Bounded theo router | Phù hợp khi kiểm soát danh sách routes |
| job, instance | Ổn định theo scrape source | Giữ đúng identity |
| cluster, namespace, replica | Phụ thuộc topology | Giữ theo hợp đồng HA/multi-tenant |
| Hash/random UUID mỗi scrape | Không giới hạn | Không dùng làm label để né trùng |

Prometheus phù hợp với **metrics tổng hợp và labels có giới hạn**. Phân tích per-order/per-user cần logs, traces hoặc event analytics, không phải biến mỗi ID thành time series.

## 3. Tạo ứng dụng thử nghiệm BAD và FIXED

### 3.1. Cấu trúc tệp cho người học tự tạo

~~~text
shop-cardinality-lab/
  shop_app.py
  prometheus.yml
  rules.yml
  rules_test.yml
  evidence/
~~~

Đây là **sơ đồ tệp lab**, không phải yêu cầu worker của module tạo thêm file. Người học tự tạo trong một workspace cô lập với quyền của họ, không trộn vào TSDB production.

### 3.2. Cài thư viện trong môi trường ảo

Ví dụ cho Linux/macOS có Python 3 và quyền tạo virtual environment:

~~~bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install prometheus-client
~~~

Nên pin phiên bản thư viện trong bản lab có khả năng tái lập và ghi version vào biên bản. Các lệnh cho PowerShell/Windows khác cách activate, nhưng mô hình instrumentation không đổi.

### 3.3. Nội dung shop_app.py có hai chế độ

Đoạn code là một exporter HTTP tối thiểu với **Counter** và **classic Histogram** do Python prometheus_client cung cấp:

~~~python
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Histogram,
    generate_latest,
)

MODE = os.getenv("CARDINALITY_MODE", "bad")
PORT = int(os.getenv("PORT", "8001"))

if MODE not in ("bad", "fixed"):
    raise ValueError("CARDINALITY_MODE must be bad or fixed")

REQUESTS = Counter(
    "shop_http_requests_total",
    "Count of shop API requests",
    ["method", "route", "code"],
)
DURATION = Histogram(
    "shop_http_request_duration_seconds",
    "Shop API request duration in seconds",
    ["method", "route", "code"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        raw_path = urlsplit(self.path).path

        if raw_path == "/metrics":
            body = generate_latest()
            self.send_response(200)
            self.send_header("Content-Type", CONTENT_TYPE_LATEST)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        start = time.perf_counter()

        if raw_path.startswith("/orders/") and len(raw_path) > 8:
            route_template = "/orders/{order_id}"
            code = 200
        elif raw_path == "/health":
            route_template = "/health"
            code = 200
        else:
            route_template = "/unmatched"
            code = 404

        route_label = (
            raw_path if MODE == "bad" else route_template
        )

        # Tiny synthetic workload for histogram observations.
        time.sleep(0.012 + (len(raw_path) % 5) * 0.004)

        REQUESTS.labels(
            method="GET", route=route_label, code=str(code)
        ).inc()
        DURATION.labels(
            method="GET", route=route_label, code=str(code)
        ).observe(time.perf_counter() - start)

        body = b"shop-api lab response\n"
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # Keep the terminal readable during the controlled lab.
        return


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", PORT), Handler)
    print("shop-api", MODE, "listening on", PORT, flush=True)
    server.serve_forever()
~~~

**Vì sao đoạn code này tái hiện được lỗi?** Với mỗi GET /orders/ID trong chế độ BAD, raw_path đi vào label route. Mỗi ID mới tạo một labelset mới trong **REQUESTS** và **DURATION**. Trong chế độ FIXED, mọi ID đi về template **/orders/{order_id}**, nên không thêm series theo ID.

**Chi tiết cần biết:** Python prometheus_client còn có thể expose **_created** metrics cho Counter/Histogram tùy phiên bản và cấu hình, và mặc định có metrics runtime/process. Vì vậy số series thực của job sẽ cao hơn mô hình đơn giản chỉ tính Counter _total và classic histogram _bucket/_sum/_count. Khi benchmark, phân tách đúng metric families.

### 3.4. Không đếm /metrics như request nghiệp vụ

Endpoint /metrics được trả trước khi REQUESTS.inc và DURATION.observe. Điều này tránh scrape của Prometheus làm tăng metric requests theo chính tốc độ scrape, giữ phép tính số request bằng tải lab do người học tạo.

### 3.5. Chạy hai instances trên cùng máy lab

Trong hai terminal riêng với virtualenv đã kích hoạt:

~~~bash
CARDINALITY_MODE=bad PORT=8001 python shop_app.py
~~~

~~~bash
CARDINALITY_MODE=bad PORT=8002 python shop_app.py
~~~

Bản ví dụ bind 127.0.0.1 để không mở exporter ra public. Nếu Prometheus chạy trong Docker hoặc trên host khác, phải cấu hình listener/target network an toàn phù hợp; **localhost của container không phải localhost của host**.

### 3.6. Kiểm tra raw exporter exposition

~~~bash
curl -fsS 'http://127.0.0.1:8001/health'
curl -fsS 'http://127.0.0.1:8001/orders/101'
curl -fsS 'http://127.0.0.1:8001/orders/102'
curl -fsS 'http://127.0.0.1:8001/metrics'
~~~

Trong chế độ BAD, dự kiến có các series:

~~~text
shop_http_requests_total{method="GET",route="/orders/101",code="200"} 1
shop_http_requests_total{method="GET",route="/orders/102",code="200"} 1
~~~

Đoạn này chỉ trích lọc nội dung cần quan tâm, không phải toàn bộ /metrics và không bảo đảm thứ tự labels trong exporter. Nếu script chưa chạy hoặc request fail, không gọi đây là observed output.

### 3.7. Chuyển sang chế độ FIXED

Dừng hai process BAD một cách an toàn trong **lab**, rồi khởi động lại cùng ports với biến môi trường:

~~~bash
CARDINALITY_MODE=fixed PORT=8001 python shop_app.py
~~~

~~~bash
CARDINALITY_MODE=fixed PORT=8002 python shop_app.py
~~~

Gửi lại 101 và 102, dự kiến cùng một labelset:

~~~text
shop_http_requests_total{
  method="GET",route="/orders/{order_id}",code="200"
} 2
~~~

Nếu tạo hai instances độc lập, Counter trong mỗi process đếm những requests tới process đó; **hai Counters có cùng labels bên trong exporter** vẫn được Prometheus phân biệt nhờ **instance** target label.

### 3.8. Cẩn trọng với quy tắc router thật

Trong ứng dụng thực:

- Ưu tiên route pattern do framework router trả về, ví dụ **/orders/{order_id}**.
- Nếu request chưa match route, gắn một giá trị bounded như **/unmatched**, không gắn raw 404 path.
- Không đưa query string, email hoặc token vào nhãn metric.
- Với nested routes, dùng pattern theo cấu hình router, không regex thay ID tùy tiện.
- Với URL chứa tenant ID, phải review yêu cầu multi-tenant telemetry; nhiều tenant IDs cũng có thể high-cardinality.
- Không gộp các routes có **semantics/SLO khác nhau** vào một bucket chỉ nhằm làm số chuỗi thấp.

## 4. Cấu hình Prometheus lab và tạo tải

### 4.1. prometheus.yml tối thiểu

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: shop-api
    static_configs:
      - targets:
          - "127.0.0.1:8001"
          - "127.0.0.1:8002"
~~~

Prometheus mặc định lấy metrics tại **/metrics**. Hai targets khác port nên có nhãn **instance** khác; **không** sửa target relabeling để biến cả hai thành cùng instance vì sẽ có nguy cơ TSDB identity collision.

### 4.2. Kiểm tra cú pháp, khởi động trên TSDB lab riêng

~~~bash
promtool --version
promtool check config prometheus.yml
~~~

Ví dụ chỉ chạy trong lab (Prometheus binary có trong PATH):

~~~bash
prometheus \
  --config.file=prometheus.yml \
  --storage.tsdb.path=./lab-tsdb-bad \
  --web.listen-address=127.0.0.1:9090
~~~

**Quan trọng:** đường dẫn ./lab-tsdb-bad phải là thư mục test do người học sở hữu, không phải persistent production storage. Đừng xóa một path tên data không kiểm tra root. Nếu muốn so trực tiếp BAD/FIXED mà không chờ stale/head GC, dùng một thí nghiệm FIXED riêng với **lab-tsdb-fixed** và tải có cùng phạm vi, sau khi đã dừng process Prometheus lab trước.

### 4.3. Kiểm tra Targets

Trong trình duyệt có quyền đọc API hoặc terminal:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

Dự kiến hai targets job shop-api có **health=up** sau scrape. Nếu down, kiểm tra app process, listener/bind address, firewall và container networking; **không** suy vấn đề cardinality khi scrape chưa hoạt động.

### 4.4. Tạo 250 order IDs khác nhau trên mỗi instance

Ví dụ Linux/macOS shell:

~~~bash
for i in $(seq 1 250); do
  curl -fsS "http://127.0.0.1:8001/orders/$i" >/dev/null
  curl -fsS "http://127.0.0.1:8002/orders/$i" >/dev/null
done
~~~

Đây là **500 HTTP requests** (250 mỗi instance), không phải 500 distinct raw route values trên mỗi instance. Trong BAD, mỗi instance có 250 route labels cho Counter/histogram; trong FIXED, các requests của mỗi instance dùng **một label route template** cho endpoint orders.

**Giới hạn tải:** 250 IDs là ví dụ; máy lab yếu có thể giảm xuống 30–50. Không nhân test thành một triệu requests nếu không có giới hạn CPU/RAM và quyền dùng tài nguyên.

### 4.5. Test traffic cân đối và lặp lại

Nếu muốn so throughput, sau khi chạy từng tập ID riêng, hãy gửi thêm cùng một lượng requests tới vài IDs đã có:

~~~bash
for i in $(seq 1 20); do
  curl -fsS "http://127.0.0.1:8001/orders/1" >/dev/null
  curl -fsS "http://127.0.0.1:8002/orders/1" >/dev/null
done
~~~

BAD: requests tới ID=1 tiếp tục tăng Counter riêng route="/orders/1". FIXED: tăng Counter chung route="/orders/{order_id}". **Tổng requests của hai instances** vẫn phải tăng đúng số HTTP requests gửi thành công theo điều kiện kiểm thử.

### 4.6. Không so một lần scrape quá sớm

Sau khi tạo tải, chờ Prometheus thực hiện **một vài lần scrape mới** trước khi chạy queries. Một Counter time series lần đầu xuất hiện cần ít nhất hai samples trong range để **rate()** có kết quả; ngay lúc xuất hiện nó có thể chưa có rate. Khi chuyển mode, Counter restart cũng gây reset và lookback ảnh hưởng so sánh.

### 4.7. Hai cách so có giá trị

**A — Hai TSDB lab riêng:** Chạy BAD rồi FIXED trong môi trường được cô lập tương đương và cùng traffic. Compare total/metric-specific series sau đủ scrapes, nhưng ghi khác biệt về runtime noise và sample count.

**B — Một TSDB liên tục:** Giữ scrape targets không đổi, đổi mode từ BAD→FIXED và theo dõi metric series đang hiện diện, **series_created_total**, series_removed_total và metric labels sau cutover. Không yêu cầu prometheus_tsdb_head_series giảm ngay.

Không gọi hai cách hoàn toàn đồng nhất vì reset process, target discovery timing và retention có thể làm head dynamics khác nhau.

## 5. Chẩn đoán số series qua PromQL

### 5.1. Số series đang có mẫu trong instant vector

~~~promql
count(shop_http_requests_total{job="shop-api"})
~~~

Mỗi kết quả là một **Counter series** được selector chọn ở instant evaluation time. Nó không đếm histogram bucket/count/sum và không đếm những series lịch sử đã stale.

### 5.2. Đếm theo instance để phát hiện phân bố

~~~promql
count by (instance) (
  shop_http_requests_total{job="shop-api"}
)
~~~

Trong BAD, số series theo instance tăng theo những raw paths đã được gọi; trong FIXED, số series của metric/instance là một số nhỏ theo route/method/code combinations thực tế.

### 5.3. Đếm số route label values đã xuất hiện

~~~promql
count(
  count by (route) (
    shop_http_requests_total{job="shop-api"}
  )
)
~~~

Ví dụ 250 IDs trong BAD thường cho khoảng **250 route values** (cộng nếu đã gọi /health hay /unmatched), còn FIXED chỉ có một orders template nếu chỉ gọi /orders/ID.

**Cẩn thận:** label route bị thiếu có thể tạo một group không chứa nhãn; phải so đúng metrics contract. Query này tính distinct route label values **đang có mẫu được chọn**, không tính mọi ID trong lịch sử.

### 5.4. Đếm toàn bộ metric families theo tên

~~~promql
topk(
  15,
  count by (__name__) ({job="shop-api"})
)
~~~

Đây là bảng **15 metric names có nhiều active time series nhất** của job. Trong BAD, _bucket có thể chiếm nhiều series hơn _total. Chạy instant query trên thời điểm đã có samples.

### 5.5. Phân bổ số series theo route

~~~promql
count by (route) (
  shop_http_requests_total{job="shop-api"}
)
~~~

Nếu có hàng trăm unique routes với mỗi route chỉ một/vài label combinations, đó là dấu hiệu dynamic path. Đừng đọc **topk(10, count by(route)(...))** rồi kết luận chỉ có 10 routes: topk chỉ hiển thị top 10 groups.

### 5.6. Đếm số series của histogram bucket

~~~promql
count(
  shop_http_request_duration_seconds_bucket{job="shop-api"}
)
~~~

Nếu mỗi label combination có 10 bucket le khác nhau, bucket series count có thể gần **10 lần** số combinations thực tế, chưa tính _count/_sum và các metrics created. Đây là một nguồn phình lớn ngay cả khi mỗi request chỉ có một latency observation.

### 5.7. Số series theo bucket boundary

~~~promql
count by (le) (
  shop_http_request_duration_seconds_bucket{job="shop-api"}
)
~~~

Mỗi le trong classic histogram tạo các time series độc lập theo các dimension còn lại. Histogram buckets phải giữ cấu trúc cumulative và le labels nhất quán khi sửa instrumentation.

## 6. Điều tra với TSDB self-metrics và HTTP API

### 6.1. Head series trên Prometheus tự giám sát

~~~promql
prometheus_tsdb_head_series{job="prometheus-self"}
~~~

Đây là số time series trong **head block của chính Prometheus process**, bao gồm tất cả scrape jobs và recording rules, không chỉ shop-api. Dùng như global guardrail, không lấy nó thay cho query count riêng metric.

### 6.2. Tốc độ tạo series và loại bỏ series

~~~promql
rate(
  prometheus_tsdb_head_series_created_total{
    job="prometheus-self"
  }[5m]
)
~~~

~~~promql
rate(
  prometheus_tsdb_head_series_removed_total{
    job="prometheus-self"
  }[5m]
)
~~~

Hai Counters đo series được tạo hoặc loại khỏi head theo lifecycle; **không** trực tiếp là số request/second. Tạo series rate cao liên tục trong BAD dù traffic ổn định là dấu hiệu labels mang giá trị mới.

Counter removed không nhất thiết tăng ngay sau sửa. Churn tính theo time window cần nhìn cả created/removed và head series, không suy đoán chỉ từ một đường.

### 6.3. So số samples scraped và sau metric relabel

~~~promql
scrape_samples_scraped{job="shop-api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="shop-api"}
~~~

Ở lab không cấu hình metric_relabel, hai gauges thường gần nhau, nhưng Prometheus còn xử lý generated metrics ở đường riêng. Đọc theo từng instance và so samples/scrape qua BAD/FIXED.

Trong phiên bản Python, số series đã được tạo cho mỗi raw ID có thể vẫn tồn tại trong exporter process tới khi restart; vì vậy một lần scrape sau 250 requests có thể expose cả 250 values, dù tất cả 250 requests đã xảy ra trước đó.

### 6.4. API thống kê TSDB head và label cardinality

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20'
~~~

Theo Prometheus HTTP API, data thường có:

- **headStats.numSeries**: số series trong head.
- **seriesCountByMetricName**: metric names đóng góp nhiều series.
- **labelValueCountByLabelName**: số distinct values theo label name.
- **seriesCountByLabelValuePair**: số series cho các label=value pairs.
- **memoryInBytesByLabelName**: tổng chiều dài chuỗi label values được tính cho nhóm, **không** phải tổng RAM heap process theo label.

Tên fields có thể thay theo phiên bản/distro, nên ghi version khi thu evidence. Nếu bảng top 20 không có metric cần kiểm, tăng limit hợp lý hoặc dùng PromQL selector hẹp. Không lấy một top-20 bị cắt rồi kết luận metric không tồn tại.

### 6.5. Series API kiểm tra full labelsets

~~~bash
curl -fsSG \
  'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode \
  'match[]=shop_http_requests_total{job="shop-api"}'
~~~

API trả những full labelsets phù hợp, có thể rất lớn khi BAD. Nếu chỉ cần khảo sát, giới hạn time range hoặc limit trên phiên bản hỗ trợ, không dump hàng triệu labels ra logs. Những labelsets lịch sử có thể vẫn xuất hiện trong kết quả API dù instant selector không chọn series đó lúc này.

### 6.6. API distinct route label values

~~~bash
curl -fsSG \
  'http://127.0.0.1:9090/api/v1/label/route/values' \
  --data-urlencode \
  'match[]=shop_http_requests_total{job="shop-api"}'
~~~

Trong BAD có thể thấy /orders/1, /orders/2, ...; trong FIXED mong thấy /orders/{order_id}, /health hay /unmatched. HTTP API có tham số start/end và limit tùy endpoint/version; chú ý **label-values API có thể trả cả values thuộc series đã không còn sample gần đây**. So với instant PromQL khi cần biết trạng thái hiện hành.

### 6.7. API query trực tiếp để tạo evidence

~~~bash
curl -fsSG \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode \
  'query=count(shop_http_requests_total{job="shop-api"})'
~~~

Lưu query, timestamp và result cho từng stage. Khi count trả empty vector, cần phân biệt **exporter down**, selector sai, metric không tồn tại hoặc chưa có scrape mới.

### 6.8. Tool offline promtool tsdb analyze

Trong một TSDB lab đã dừng server hoặc một bản sao nhất quán được phép phân tích:

~~~bash
promtool tsdb analyze --limit=20 ./lab-tsdb-bad
~~~

Theo promtool docs, **tsdb analyze** hỗ trợ phân tích churn, label-pair cardinality và compaction trên **block** dữ liệu; kết quả có thể khác số series trong head hiện tại. Không chạy tùy tiện trên đường dẫn dữ liệu production đang hoạt động hoặc tạo bản sao không nhất quán. Ghi version, block/time range và loại số liệu.

### 6.9. Chọn evidence phù hợp để chứng minh culprit

| Câu hỏi | Nguồn nên dùng | Hạn chế |
|---|---|---|
| Head series toàn server tăng? | prometheus_tsdb_head_series | Không chỉ shop-api |
| Series có tạo mới liên tục? | head_series_created_total rate | Không chỉ shop-api nếu nhiều jobs |
| Metric nào đứng đầu? | TSDB status/PromQL by __name__ | Top N có thể cắt |
| Bao nhiêu routes hiện hành? | count(count by(route)(metric)) | Chỉ instant-selected series |
| Raw labels có chứa ID? | /metrics hoặc Series API | API có thể rất lớn |
| Scrape payload thay đổi? | scrape_samples_scraped | Chưa xác nhận dữ liệu đúng |
| Series lịch sử/churn theo block? | promtool tsdb analyze | Offline và chỉ blocks đã chọn |
| Thay đổi làm query nhanh hơn? | PromQL timings/query metrics | Chịu ảnh hưởng tải/hardware khác |

### 6.10. Kiểm tra labels của hai instances

~~~promql
count by (instance) (
  shop_http_requests_total{job="shop-api"}
)
~~~

~~~promql
count(
  count by (instance) (
    shop_http_requests_total{job="shop-api"}
  )
)
~~~

Nếu mong hai instances, kết quả query thứ hai phải phản ánh hai label values khi chúng đều đã expose Counter samples. **Đừng sửa bằng labeldrop instance**, vì hai nguồn độc lập có thể ghi vào cùng TSDB series.

## 7. Định lượng kết quả và đối chiếu data correctness

### 7.1. Mô hình theo đúng workload 250 IDs/instance

Với hai app instances, một method=GET, một code=200 và **250 order IDs khác nhau mỗi instance**, số combinations trong BAD:

\[
S_\mathrm{combinations,BAD}=2\times250=500
\]

Trong FIXED khi chỉ gửi orders:

\[
S_\mathrm{combinations,FIXED}=2\times1=2
\]

Nếu tính **một Counter _total** và **một classic histogram có 10 bucket + _count + _sum**, số time series cốt lõi lý thuyết:

\[
S_\mathrm{BAD,core}=500\times(1+10+2)=6500
\]

\[
S_\mathrm{FIXED,core}=2\times(1+10+2)=26
\]

Tức ít hơn **6.474 series cốt lõi** hoặc **99,6%** trong kịch bản so cùng route traffic. **Không** tính metrics _created, process/runtime hoặc những routes /health đã được gọi; chúng làm số đo tổng khác.

### 7.2. Tại sao phần trăm có thể rất lớn

250 IDs mới tạo 250 Counter children và 250 histogram children mỗi instance, trong khi FIXED chỉ có một Counter child/histogram child cho route orders ở mỗi instance. Tỷ lệ **6500/26=250 lần** phản ánh chính số distinct IDs, không phải 250 lần request throughput.

**Cardinality giảm không có nghĩa service nhận ít requests hơn.** Bản FIXED vẫn ghi đầy đủ Counter increments/Histogram observations của 500 HTTP requests.

### 7.3. Kiểm tra tổng Counter theo PromQL

~~~promql
sum(
  shop_http_requests_total{job="shop-api",code="200"}
)
~~~

Đây là tổng Counter tích lũy kể từ khi các process hiện tại khởi chạy. Trong BAD và FIXED **nếu cùng fixture/cùng số requests và không khởi tạo metrics trước đó**, tổng raw requests có thể bằng nhau. Thực tế có requests /health, resets khi restart và scrape timing, nên phải kiểm độc lập bằng load-generator log; đừng khẳng định luôn đúng 500 nếu đã gọi /orders/101/102 trước đó.

### 7.4. Kiểm tra request rate

~~~promql
sum by (job) (
  rate(
    shop_http_requests_total{
      job="shop-api",code="200"
    }[5m]
  )
)
~~~

Thực hiện **rate trước sum**, nhất là khi hai instances restart Counter độc lập. Một Counter series mới chỉ có một sample trong range có thể không xuất hiện trong rate result; với BAD nhiều IDs chỉ request một lần, rate có thể thấp hơn tổng request thực vì thiếu đủ samples hoặc extrapolation.

### 7.5. Histogram quantile phải bảo toàn le

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(
      shop_http_request_duration_seconds_bucket{
        job="shop-api"
      }[5m]
    )
  )
)
~~~

Với classic histogram, **le** phải được giữ trong aggregation khi dùng histogram_quantile. Sau FIXED, route dimension tập trung vào những templates; trước đó query có hàng trăm raw routes nên vừa đắt vừa khó diễn giải. Quantile từ bucket interpolation là **ước tính**, không bằng đúng percentile thô của mọi request.

### 7.6. Theo dõi số latency observations

~~~promql
sum(
  rate(
    shop_http_request_duration_seconds_count{
      job="shop-api"
    }[5m]
  )
)
~~~

Với cùng nguồn traffic, histogram _count rate và Counter request rate phải có cùng ý nghĩa nếu một request được observe đúng một lần. Chênh lệch có thể do code instrumentation, selector filters, process restarts hoặc missing samples; không mặc định bằng nhau chính xác ở mọi mốc biên scrape window.

### 7.7. Chi phí samples/day của một kịch bản ổn định

Nếu 6.500 series cốt lõi đều được expose ở mỗi scrape 15s suốt một ngày:

\[
6500\times 5760=37{,}440{,}000\ samples/day
\]

Với 26 series cốt lõi:

\[
26\times5760=149{,}760\ samples/day
\]

Chênh lệch là **37.290.240 samples/ngày** trong mô hình lý tưởng. Không áp trực tiếp nếu BAD có churn, các metrics chưa được tạo ngay đầu ngày hoặc scrape failures xảy ra.

### 7.8. Không quy đổi thô series thành disk bytes

Một Counter value, histogram buckets, nhãn dài/raw URLs, WAL, index, compression và retention đều có chi phí khác. Ghi **sample count, TSDB storage bytes, RAM, CPU, query time** đo được trên lab thay vì dự đoán “giảm 99,6% series nghĩa là giảm 99,6% RAM hoặc disk”.

### 7.9. Tại sao old BAD series có thể còn trong TSDB head

Sau khi restart sang FIXED, Prometheus có thể ghi stale markers cho các series BAD không còn xuất hiện, nhưng head/index metadata và chunks được dọn theo lifecycle khác. Một query instant với selector shop_http_requests_total thường không còn thấy các stale series; self gauge head series có thể vẫn cao cho đến khi xử lý compaction/GC.

### 7.10. Bảng ghi before/after

| Chỉ số | BAD expected/đo | FIXED expected/đo | Giải thích |
|---|---|---|---|
| Unique route values hiện hành | ~250 + optional routes | ~1 + optional routes | Tùy fixture |
| Counter series của orders | ~500 | ~2 | Hai instances |
| Classic histogram core series orders | ~6000 | ~24 | 12 series/combination |
| Total core series orders | ~6500 | ~26 | Không tính _created/runtime |
| Head series toàn Prometheus | **Đo thực** | **Đo thực** | Có nhiều metrics khác |
| Head series created/s | **Đo thực** | **Đo thực** | Churn |
| Scrape post metric relabel samples | **Đo thực** | **Đo thực** | Tùy exporter |
| Request rate | So source traffic | So source traffic | Semantics |
| Latency p95 | Test query | Test query | Histogram correctness |
| TSDB memory/disk | **Đo thực** | **Đo thực** | Không có hằng số |

Nếu không chạy lab, điền **NOT RUN** vào các ô “Đo thực”, không bịa số đo.

## 8. Sửa tại source và phân biệt với các biện pháp tạm

### 8.1. Sửa đúng: route template từ router

Ở app code, biến cần thay là:

~~~python
# BAD: labels vary with each customer/order ID
route_label = raw_path
~~~

thành:

~~~python
# FIXED: router-derived normalized label
route_label = route_template
~~~

Thực tế nên lấy **route_template** từ router framework sau khi route match, không regex thay ID một cách suy đoán. Ví dụ **/orders/{order_id}**, **/users/{user_id}/orders** phải có semantics ổn định.

### 8.2. Khi nào nên dùng bounded status code class?

Nếu status code đầy đủ không cần thiết và nhãn code chỉ dùng để theo dõi nhóm phản hồi, có thể ghi:

~~~text
status_class="2xx"
status_class="4xx"
status_class="5xx"
~~~

Khi đó số distinct code labels giảm. Nhưng nếu điều tra 429 khác 404 là yêu cầu vận hành, việc gộp tất cả 4xx có thể **làm mất tín hiệu quan trọng**. Trước khi gộp, review SLO/alerts/security use cases và lưu separate metrics cần thiết.

### 8.3. Không dùng labeldrop route làm giải pháp mặc định

Ví dụ gây rủi ro nếu áp lên Counter của nhiều routes:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: route
~~~

Việc drop route **không tự tính tổng** của hai series cùng method/code/instance. Những Counter children khác nhau có thể trở thành cùng TSDB identity, gây duplicate timestamp/out-of-order hoặc trộn values. **Giảm số nhãn bằng cách phá series identity không tương đương aggregation.**

### 8.4. Không dùng relabel replace để gộp raw paths nếu chưa hiểu collisions

~~~yaml
metric_relabel_configs:
  - source_labels: [route]
    regex: '/orders/[^/]+'
    target_label: route
    replacement: '/orders/{order_id}'
    action: replace
~~~

Đoạn trên minh họa cách rewrite string, **không phải một fix an toàn được khuyến nghị** khi exporter đã xuất nhiều raw-path series. Sau rewrite, mỗi raw route series vẫn có giá trị Counter riêng; việc đổi về cùng labelset trước ingest có thể dẫn đến **same timestamp conflicting values** hoặc trộn dữ liệu.

**Cách sửa đúng:** aggregate observations tại application instrumentation *trước khi* tạo time series. Nếu cần tạm giảm tải, chọn một chính sách drop hẳn những optional metric families được phê duyệt, kèm đánh giá data loss, thay vì cố gộp nhiều raw Counter series bằng relabel.

### 8.5. metric_relabel dùng khi cần drop family không quan trọng

Nếu có một metric **debug** đã xác nhận không phục vụ SLI/rules/dashboards, có thể dùng metric relabel tạm:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'shop_debug_order_event_total'
    action: drop
~~~

Đoạn này drop **toàn bộ metric family** ở ingestion, không tính tổng và cũng không sửa instrumentation. Nó là một biện pháp giảm tải tạm, đi kèm owner, expiry, change record và required-metric coverage. Không drop **shop_http_request_duration_seconds_*** nếu latency SLO phụ thuộc family đó.

### 8.6. Recording rules không loại raw cardinality

Một rule:

~~~yaml
groups:
  - name: shop-recordings
    interval: 1m
    rules:
      - record: job:shop_http_requests:rate5m
        expr: |
          sum by (job) (
            rate(
              shop_http_requests_total{job="shop-api"}[5m]
            )
          )
~~~

tạo một metric tổng hợp ít series hơn cho **downstream queries**, nhưng các raw series BAD vẫn đã đi vào local TSDB, gây chi phí ingest/index/churn. Recording rule còn tạo thêm output series và evaluation CPU. Nó không thay được sửa source.

### 8.7. Remote write relabel cũng chỉ sửa đường outbound

**write_relabel_configs** quyết định samples được gửi tới remote backend, không tự giảm cardinality đã tồn tại trong **local TSDB**. Nó có thể giảm remote cost nếu lọc optional families, nhưng local app vẫn tạo, scrape vẫn nhận và Prometheus vẫn xử lý chúng trước outbound filtering.

### 8.8. Thay đổi labels là thay đổi metric contract

Từ BAD route="/orders/101" thành FIXED route="/orders/{order_id}" có nghĩa:

- Existing dashboards lọc raw order IDs sẽ không match và phải được điều chỉnh.
- Recording/alerting rules group by(route) sẽ có ít groups hơn.
- Những panels trước đây hiển thị 250 lines có thể còn một line tổng theo template.
- Counter children trong process mới được khởi tạo lại, gây reset (rate xử lý nếu đủ mẫu).
- Queries qua cutover có thể thấy cả labelsets cũ và mới trong range.
- TSDB history không tự được rewrite; chỉ mới samples có normalized labels.

Cần kế hoạch migration, version deployment, dashboard changes và cách diễn giải khoảng dữ liệu trước/sau.

### 8.9. Không che nguồn lỗi bằng unbounded unique labels khác

Thêm random UUID ở mỗi scrape hoặc đưa hash(order_id) làm nhãn **không giảm cardinality** nếu hash vẫn gần như unique. Hash chỉ thay string length/privacy risk một phần; vẫn có mỗi ID một series. Không coi “ẩn ID bằng hash” là cardinality fix.

### 8.10. Thiết kế tốt cần vừa bounded vừa đúng

Một metric có 3 labels bounded vẫn có thể bùng nổ nếu tích cardinalities quá lớn. Ngược lại, xóa mọi labels có thể làm mất phân biệt các processes hoặc endpoints. Cân bằng bằng:

1. Danh sách use cases từ SLO và runbooks.
2. Dimensions cần giữ để phân tích nguyên nhân.
3. Upper bound khi tất cả workloads/instances tăng.
4. Synthetic load và production-like canary measurement.
5. Cơ chế báo động khi label cardinality/churn vượt budget.

## 9. Bảo vệ bằng recording rules, alerts và unit tests

### 9.1. Cảnh báo cardinality cần cả hai góc nhìn

Trong lab, có thể cảnh báo dựa trên:

- **Số route label values đang được quan sát** ở metric cụ thể.
- **Tốc độ tạo series toàn TSDB** trên Prometheus self metrics.
- **Số series theo metric family** tăng so với budget.
- **Metrics quan trọng biến mất** sau khi sửa nhãn hoặc relabel.

Không một cảnh báo đơn lẻ nào chứng minh thiết kế hoàn toàn đúng. Đặc biệt route cardinality tính từ **instant vector** sẽ không thấy các series đã stale; cần theo dõi churn và TSDB head.

### 9.2. rules.yml dành cho lab

~~~yaml
groups:
  - name: shop-cardinality-lab
    interval: 1m
    rules:
      - record: job:shop_http_requests:rate5m
        expr: |
          sum by (job) (
            rate(
              shop_http_requests_total{job="shop-api"}[5m]
            )
          )

      - alert: ShopApiRouteCardinalityHigh
        expr: |
          count(
            count by (route) (
              shop_http_requests_total{job="shop-api"}
            )
          ) > 2
        for: 1m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "shop-api has too many current route label values"

      - alert: ShopApiMetricsMissing
        expr: |
          absent(shop_http_requests_total{job="shop-api"})
        for: 2m
        labels:
          severity: critical
          team: platform
        annotations:
          summary: "shop-api request Counter is missing"
~~~

**Ngưỡng 2** chỉ phù hợp với lab mà FIXED được kỳ vọng có một route orders template (và tùy có /health). Production có nhiều routes hợp lệ, nên ngưỡng phải lấy từ inventory/router contract và budget, không copy nguyên ngưỡng 2.

Một alert từ **absent** kiểm tra toàn bộ selector không có series; nó **không** phát hiện chỉ một trong hai instances biến mất. Với số targets kỳ vọng có thể kiểm riêng expected target inventory và up.

### 9.3. Trỏ rule_files từ Prometheus config lab

Nếu người học tạo file rules.yml cùng prometheus.yml, bổ sung:

~~~yaml
rule_files:
  - rules.yml
~~~

đặt ở top-level của prometheus.yml. Giữ các phần **global** và **scrape_configs** hiện có. Không nhân đôi key rule_files trong cùng YAML hoặc tạo hai Prometheus configs cạnh tranh.

### 9.4. Vì sao recording rule tính rate trước sum?

Counter ở mỗi instance có thể reset độc lập khi restart. Cách đúng để tổng hợp throughput:

~~~promql
sum by (job) (
  rate(shop_http_requests_total{job="shop-api"}[5m])
)
~~~

Không tính tổng raw Counters qua instances rồi mới rate, vì reset ở một process có thể bị che hoặc gây false resets trên tổng. Sau FIXED, metric có ít series hơn nhưng **công thức rate-before-sum vẫn cần**.

### 9.5. Unit test cho alert theo nhãn BAD

~~~yaml
rule_files:
  - rules.yml

evaluation_interval: 1m

tests:
  - name: bad-routes-trigger-cardinality-alert
    interval: 1m
    input_series:
      - series: 'shop_http_requests_total{job="shop-api",instance="a",method="GET",route="/orders/101",code="200"}'
        values: '1+1x3'
      - series: 'shop_http_requests_total{job="shop-api",instance="a",method="GET",route="/orders/102",code="200"}'
        values: '1+1x3'
      - series: 'shop_http_requests_total{job="shop-api",instance="b",method="GET",route="/orders/103",code="200"}'
        values: '1+1x3'

    alert_rule_test:
      - eval_time: 0m
        alertname: ShopApiRouteCardinalityHigh
        exp_alerts: []

      - eval_time: 1m
        alertname: ShopApiRouteCardinalityHigh
        exp_alerts:
          - exp_labels:
              severity: warning
              team: platform
            exp_annotations:
              summary: "shop-api has too many current route label values"

  - name: normalized-route-stays-below-alert-threshold
    interval: 1m
    input_series:
      - series: 'shop_http_requests_total{job="shop-api",instance="a",method="GET",route="/orders/{order_id}",code="200"}'
        values: '0+2x4'
      - series: 'shop_http_requests_total{job="shop-api",instance="b",method="GET",route="/orders/{order_id}",code="200"}'
        values: '0+3x4'

    alert_rule_test:
      - eval_time: 3m
        alertname: ShopApiRouteCardinalityHigh
        exp_alerts: []
~~~

Mẫu gồm **hai test groups độc lập**: BAD có ba distinct routes nên condition >2 từ t0; với for=1m, firing ở t1. FIXED có một route value dù hai instances, nên không firing. Test chỉ mô phỏng input_series, không scrape app thật.

### 9.6. Test recording output theo thời gian

Thêm một group trong rules_test.yml:

~~~yaml
  - name: normalized-request-rate
    interval: 1m
    input_series:
      - series: 'shop_http_requests_total{job="shop-api",instance="a",method="GET",route="/orders/{order_id}",code="200"}'
        values: '0+120x8'
      - series: 'shop_http_requests_total{job="shop-api",instance="b",method="GET",route="/orders/{order_id}",code="200"}'
        values: '0+60x8'

    promql_expr_test:
      - expr: 'job:shop_http_requests:rate5m{job="shop-api"}'
        eval_time: 5m
        exp_samples:
          - labels: 'job:shop_http_requests:rate5m{job="shop-api"}'
            value: 3
~~~

Nếu hai Counters tăng 120 và 60 mỗi phút, tốc độ ổn định lần lượt 2/s và 1/s; recording rule cho 3/s ở mốc đủ dữ liệu range. Test output **labels** và metric name cũng quan trọng như value.

**Cẩn thận:** các đoạn YAML ở mục 9.5 và 9.6 là các phần của **một** rules_test.yml do người học ghép; không copy hai top-level tests keys riêng biệt. Nhóm thứ ba được thêm vào danh sách tests hiện có, cùng indentation với hai nhóm đầu.

### 9.7. Chạy kiểm thử trong lab đã tạo files

~~~bash
promtool --version
promtool check config prometheus.yml
promtool check rules rules.yml
promtool test rules rules_test.yml
~~~

Một câu lệnh check syntax PASS không chứng minh route label đã được normalize trên exporter thật. Sau khi unit test PASS, chạy live lab và so raw /metrics và PromQL.

### 9.8. Alert self-monitoring cho tốc độ tạo series

Ví dụ một warning ở Prometheus self metrics:

~~~yaml
- alert: PrometheusHeadSeriesCreationSpike
  expr: |
    rate(
      prometheus_tsdb_head_series_created_total{
        job="prometheus-self"
      }[5m]
    ) > 50
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Prometheus head is creating series rapidly"
~~~

Ngưỡng **50 series/s** là ví dụ, không phù hợp mọi Prometheus server. Self-metric đo **tất cả jobs**, không quy trực tiếp nguồn lỗi cho shop-api. Phải xem metric-by-name/labels qua TSDB API và relabel history để tìm culprit.

### 9.9. Bảo vệ contract của dashboard

Một panel throughput sau FIXED:

~~~promql
sum by (route) (
  rate(
    shop_http_requests_total{job="shop-api"}[5m]
  )
)
~~~

Một panel latency p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(
      shop_http_request_duration_seconds_bucket{
        job="shop-api"
      }[5m]
    )
  )
)
~~~

Trong FIXED, route="/orders/{order_id}" hiển thị một line cho endpoint thay vì hàng trăm raw IDs. Xác minh các dashboards không còn filter theo **route="/orders/101"**, và không dùng tổng raw Counter trực tiếp để tính request throughput khi instances có reset.

### 9.10. Không coi missing series là rate=0

Khi source mất metric vì relabel hoặc deploy lỗi, PromQL có thể trả **empty vector**. Chèn **or vector(0)** bừa bãi có thể làm dashboard trông như traffic=0 và che telemetry outage. Giữ một alert/health check riêng cho metric absence và target coverage.

## 10. Triển khai sửa nhãn theo từng đợt

### 10.1. Ghi nhận bản thay đổi trước khi triển khai

~~~text
Change ID:
Service: shop-api
Prometheus and client library version:
Problem: route contains raw /orders/<ID>
Fix: route uses router template /orders/{order_id}
Expected labelset change:
Affected Counter/Histogram families:
Dashboard/alert selectors to update:
Canary A then B:
Abort condition and rollback:
Evidence storage:
~~~

### 10.2. Preflight trên source và config

Trước khi đổi app:

1. Review code xác nhận nhãn mới là **bounded route template**.
2. Đảm bảo không còn order_id, user_id, query string hoặc token trong label values.
3. Giữ job/instance/source identity ổn định.
4. Pin runtime/client library version và kiểm exporter raw output.
5. Validate prometheus.yml/rules.yml và unit tests nếu thay cấu hình/rules.
6. Xác định SLI nào phụ thuộc old raw route values và có migration plan.

### 10.3. Staging và canary một instance

Nếu hai instances phục vụ traffic tương đương:

- Giữ B ở BAD làm đối chứng **chỉ trong lab cô lập**; không duy trì BAD trên production để đối chứng.
- Đổi A sang FIXED; gửi synthetic requests mới tới A.
- Xác minh A chỉ expose normalized route values, còn B có raw paths.
- So Counter increments và histogram Count/Sum của A với load generator.
- Xác minh expected Prometheus targets và loaded rules.
- Chỉ đổi B sau khi A PASS.

Trong production thực, nên có staging representative hoặc shadow monitoring để không giữ phiên bản gây cardinality explosion hoạt động lâu hơn cần thiết.

### 10.4. GO/HOLD/NO-GO

| Gate | GO | HOLD/NO-GO |
|---|---|---|
| App health | API/metrics healthy, scrape success | Exporter down |
| Label contract | Route bounded, instance unique | Raw IDs vẫn xuất hiện |
| Data completeness | Required metric families còn dữ liệu | Histogram/count mất |
| Cardinality | New route count bounded, created rate giảm | Tăng theo order IDs |
| Throughput | Counter/rate nhất quán với test load | Missing/double-count |
| Histogram | Buckets cumulative, count/sum hợp lệ | Quantile query broken |
| Rules/alerts | Unit + staging tests đúng | Wrong firing/labels |
| HA/remote | Backend identity/dedup giữ nguyên | Receiver conflicts |
| Resource | TSDB/cpu/memory trong budget | Spike ngoài ngưỡng |
| Evidence | Loaded revision và đủ sample cycles | Chưa có dữ liệu |

**HOLD** khi chưa đủ scrapes để thấy kết quả, không gọi “không báo lỗi” là PASS.

### 10.5. Đánh giá đủ chu kỳ scrape và query

Nếu scrape_interval=15s, evaluation_interval=1m, recording rate window=5m:

- Sau process restart, cần ít nhất hai scrape samples cho rate.
- Đợi đủ time window để đánh giá rate và query p95 ổn định.
- Không so BAD và FIXED chỉ trong vài giây ngay sau restart.
- Đánh giá head-series created rate trên cửa sổ 5m và số hiện diện sau staleness.
- Nếu muốn so TSDB head tuyệt đối ngay, dùng thí nghiệm tách TSDB lab.

### 10.6. Giữ đúng nhận dạng nguồn khi rollout

Từng exporter process chỉ expose method/route/code; Prometheus bổ sung job/instance target labels. Không rewrite cả hai thành một instance để làm legend gọn, vì các series có thể collision timestamp hoặc trộn Counter từ hai processes.

### 10.7. Dashboard và recording rules cần migration cùng release

Nếu dashboard trước đó filter route raw path, chuyển sang **route template**. Nếu alert dựa vào route value đầy đủ, sửa selector; không chỉ restart app và để alert trở thành empty silently.

Kiểm tra recording rules/alerting labels và query aggregation trước/sau cutover. Lưu timestamp đổi scheme và tránh double-count khi range query bao gồm cả raw/fixed labels.

### 10.8. Rollback phải nhìn cả dữ liệu lịch sử

Nếu FIXED đổi route semantics sai, có thể rollback code trong lab, nhưng:

- Lỗi cardinality BAD sẽ quay lại, nên trong production cần cân nhắc một **safe hotfix** thay vì revert nguyên vẹn.
- Series labels từ cả hai versions có thể cùng tồn tại lịch sử.
- Count/rate có reset khi restart; query phải xử lý đúng.
- Dữ liệu bị drop vì relabel không tự hồi phục.
- Nếu remote write đã gửi labels mới, backend cũng phải được kiểm.

Không xóa TSDB/WAL hoặc dùng admin delete APIs chỉ để số head series giảm ngay.

### 10.9. Hậu kiểm sau nhiều waves

Ghi:

~~~text
Wave and instance:
Revision and activation UTC:
Scrape targets/last scrape:
Raw /metrics label examples:
Current routes count:
Current Counter + histogram series:
Head series created/sec before/after:
TSDB head series lifecycle:
Counter increments vs load:
p95/Count/Sum checks:
Recording/alert unit tests:
Remote/dedup if applicable:
GO / HOLD / NO-GO:
~~~

### 10.10. Kết luận rollout an toàn

Một fix được chấp nhận khi **cardinality có chứng cứ giảm, nguồn dữ liệu vẫn đúng, query/alerts không bị sai, và không còn raw identifiers gây series growth**. Việc giảm scrape samples hoặc RAM một mình không đủ nếu đánh đổi mất SLI quan trọng.

## 11. Runbook khi số chuỗi vẫn tăng sau sửa

### 11.1. Triệu chứng và hướng điều tra

| Triệu chứng | Nghi phạm | Hướng xác minh |
|---|---|---|
| PromQL route count vẫn tăng | Raw path còn ở một instance | Raw /metrics từng target |
| PromQL count giảm, head series chưa giảm | Old head series/staleness/GC | Churn + lifecycle, so test TSDB |
| Head created rate vẫn cao | Metric family khác có dynamic labels | TSDB status top metrics/label values |
| Count thấp nhưng remote cost cao | Backend giữ dữ liệu HA/retention dài | Remote query/ingest metrics |
| HTTP request rate sai | Counter reset, mixed labels, range window | Query rate per instance, load log |
| histogram_quantile empty | Missing buckets, wrong selector/le | Raw _bucket, _count, label scheme |
| up=1 nhưng Counter missing | Metric relabel dropped family | Scrape post samples/source exposition |
| Một instance mất khỏi query | Target label/selector mismatch | Targets API + job/instance |
| Alerts vẫn firing sau fix | for/timing/history/old labels | Rules/Alerts API và query |
| Labels ít nhưng cardinality cao | Instances/methods/codes/hist buckets khác tăng | Dimension breakdown và TSDB |
| Series data duplicated | Two HA replicas summed without dedup | External labels/backend policy |

### 11.2. Bước 1 — xác nhận thí nghiệm đã chuyển mode

Kiểm tra **CARDINALITY_MODE=fixed** trên mỗi process đang chạy, raw /metrics cho các URLs mới và target labels trong Prometheus. Nếu một instance còn BAD, đừng nhìn global head series rồi suy normalized instrumentation không hiệu quả.

### 11.3. Bước 2 — không nhầm source relabel và metric relabel

Nếu app đã normalize nhưng local Prometheus vẫn thấy raw path, có thể đang query **source khác**, retention/mixed route labels, exporter chưa restart đúng hoặc có một lớp relabel/OTLP translation đang ghi thêm metric families.

Đừng thêm metric_relabel labeldrop route để che triệu chứng; phải xác định nơi còn tạo raw ID.

### 11.4. Bước 3 — rà các family _created và runtime metrics

Exporter có thể expose _created per labelset, process/runtime metrics, debug families. Một Counter series count giảm từ 500 xuống 2 nhưng total head không giảm tương ứng ngay không chứng minh lỗi; phân tách tên metric qua TSDB status/PromQL.

### 11.5. Bước 4 — xác minh timestamp và staleness

Dùng:

~~~promql
time() -
timestamp(
  shop_http_requests_total{job="shop-api"}
)
~~~

để xem tuổi samples được chọn. Sau restart/cutover, old raw-path series có thể vẫn được TSDB lưu trong head nhưng không còn instant-selected. So **ngày/giờ cutover**, scrape ticks và query time range.

### 11.6. Bước 5 — kiểm tra churn theo time window

~~~promql
increase(
  prometheus_tsdb_head_series_created_total{
    job="prometheus-self"
  }[10m]
)
~~~

Nếu toàn server vẫn tạo nhiều series, xác định jobs/families khác gây tăng. Self Counter này không mặc định mang label **job="shop-api"**; nó thuộc Prometheus self target. Tìm culprit qua metric name/label statistics và tiến trình thay đổi của từng exporter.

### 11.7. Bước 6 — kiểm histogram và Counter continuity

Sau FIXED, mọi requests của orders template cùng method/code đóng góp vào Counter/histogram chung mỗi instance. Nếu _count tăng nhưng Counter không, kiểm instrumentation logic có observe đúng một lần mỗi request không. Nếu Counter tăng nhưng p95 rỗng, xem buckets +Inf, le labels và scrape range window.

### 11.8. Bước 7 — đừng “chữa” bằng xóa samples lịch sử

Nếu head series không giảm tức thì, tránh xóa data directory hoặc chỉnh TSDB blocks trong production. Những thao tác đó không sửa instrumentation và có thể phá SLO history. Dùng staging TSDB tách biệt để so baseline/after, hoặc chờ lifecycle và đo churn được hỗ trợ.

### 11.9. Bước 8 — chốt root cause có bằng chứng

~~~text
Problem:
  route label used raw order ID
Symptom:
  distinct route values and head series created rate surged
Proof:
  raw exporter exposition + PromQL count by route
Fix:
  router template label before metric creation
Verification:
  bounded route values, correct Counter and histogram,
  no unexpected rule/alert regression
Residual:
  stale/old TSDB head series and historical query windows
Rollback:
  safe alternative if route mapping wrong
~~~

Đừng chỉ viết “thêm labeldrop để giảm 99% metrics” nếu các series sau relabel collide hoặc SLI đã biến mất.

## 12. Các biến thể thực tế và lỗi thiết kế thường gặp

### 12.1. Case A — raw path vô hạn trong HTTP metrics

~~~text
Observed route labels:
  /orders/1001
  /orders/1002
  /orders/1003
  ...
Target count:
  stable
Traffic:
  stable
Series created/sec:
  increasing with new IDs
~~~

**Root cause:** route label chứa path thực, không phải route template. **Sửa:** gắn path pattern do router xác định. Không đổi Counter name hay chỉ giảm scrape frequency mà bỏ qua source.

### 12.2. Case B — thêm user_id để debug theo từng khách hàng

Một developer đề xuất:

~~~text
shop_http_requests_total{
  route="/checkout",
  method="POST",
  user_id="customer-58274"
}
~~~

Ngay cả khi route bounded, số users có thể rất lớn. Dùng logs/traces có truy vấn theo ID trong hệ thống phù hợp, liên kết bằng trace context nếu cần; metric chỉ giữ **cohort/tier được định nghĩa hữu hạn** và được privacy review. Không dùng hash(user_id) vì số unique hashed values vẫn gần bằng số users.

### 12.3. Case C — quá nhiều labels đều bounded

Giả sử 20 services × 100 instances × 12 routes × 4 methods × 6 statuses:

\[
20\times100\times12\times4\times6=576{,}000
\]

Dù mỗi label chỉ có một tập hữu hạn, tích có thể lớn. Nếu thêm classic histogram 12 series/combination, upper bound là **6.912.000**. Đó là upper bound, không nói hệ thống thật luôn tạo đủ combinations.

**Bài học:** review **tích cardinalities** và các dimensions cùng tồn tại trên metric family, không chỉ kiểm từng label value count.

### 12.4. Case D — labeldrop instance gây xung đột

Hai exporters:

~~~text
shop_http_requests_total{
  job="shop-api",instance="app-a",route="/orders/{order_id}"
}
shop_http_requests_total{
  job="shop-api",instance="app-b",route="/orders/{order_id}"
}
~~~

Nếu cả hai mất instance trong metric relabel, hai Counter sources có thể thành cùng identity. Prometheus không tự cộng chúng; có thể reject duplicate timestamp hoặc ghi xen kẽ. Thêm stable **instance** là cần để phân biệt nguồn, và tổng hợp bằng PromQL khi có ý nghĩa.

### 12.5. Case E — metric labeldrop làm mất thông tin SLO

Nếu code/status giúp phân biệt 5xx để tính error ratio, drop **code** có thể làm numerator không tách được errors. Trước khi giảm cardinality, viết rõ câu hỏi cần trả lời:

- Tỷ lệ 5xx theo route?
- Tỷ lệ 429 trong 4xx?
- p95 latency theo route?
- Request rate toàn shop-api?
- Một instance có lỗi bất thường không?

Giữ đúng dimensions để trả lời những câu hỏi ấy. Không chuyển mọi diagnostics sang một time series duy nhất.

### 12.6. Case F — raw paths trong 404 responses

Dù các routes hợp lệ được normalize, mọi request tới **/random-bot-path-<ID>** trả 404 và code instrumentation lấy raw path làm label. Bot/crawler có thể tạo hàng chục nghìn values.

**Sửa:** unmatched route dùng label **/unmatched** hoặc một tập route class nhỏ; theo dõi raw path trong request logs/traces với bảo vệ dữ liệu phù hợp.

### 12.7. Case G — native histograms thay classic histograms

Native histograms không tạo các series riêng cho mọi **le** bucket như classic histogram. Nhưng những labels không giới hạn vẫn tạo nhiều series identities. Chuyển classic sang native **không sửa nhãn raw order_id**; nó chỉ thay cách biểu diễn distribution, có tradeoff compatibility/storage.

### 12.8. Case H — Grafana panel làm lộ vấn đề

Một panel thực hiện:

~~~promql
topk(
  10,
  sum by (route) (
    rate(shop_http_requests_total[5m])
  )
)
~~~

sẽ hiển thị **tối đa 10 raw route values**, không chứng minh hệ thống chỉ có 10 routes. Người vận hành dễ đánh giá sai vì panel giới hạn kết quả. Phải có panel riêng đếm **count(count by(route)(metric))** và kiểm index/TSDB.

### 12.9. Case I — làm cardinality giảm nhưng metric correctness sai

Một người chọn:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: route
~~~

Kết quả Prometheus head có thể giảm/reject, nhưng **request rates theo route mất** và cùng-source counters có thể bị gộp gây conflict. Báo cáo “tiết kiệm 70%” không đủ: cần data correctness, alert coverage và nhãn identity còn hợp lệ.

### 12.10. Case J — retention không thay source cardinality

Giảm retention từ 15 ngày xuống 7 ngày có thể ảnh hưởng disk usage, nhưng **không ngăn source tạo một labelset mới mỗi order** và không nhất thiết làm giảm ngay head series/churn. Retention sizing là quyết định storage riêng, không phải instrumentation fix.

### 12.11. Case K — giảm sample rate bằng scrape_interval

Đổi 15s thành 60s làm samples/series/day lý tưởng giảm 4 lần, nhưng **số series identities phát sinh vì 250 IDs không giảm**. Churn/metadata cost có thể vẫn cao, trong khi alert latency và rate window resolution bị ảnh hưởng. Sửa source labels trước khi điều chỉnh scrape cadence theo SLA.

### 12.12. Case L — một app instance FIXED, instance kia vẫn BAD

~~~text
app-a: route="/orders/{order_id}"
app-b: route="/orders/123", "/orders/124", ...
~~~

Query tổng toàn job vẫn hiển thị hàng trăm route values. Đây là mixed-revision deployment, không phải FIXED không hiệu quả. Kiểm raw /metrics và per-instance cardinality trước khi quyết định GO cho wave B.

### 12.13. Bảng chọn sửa chữa

| Nguyên nhân | Cách xử lý | Điều không nên làm |
|---|---|---|
| Raw order/user ID trong route | Router path template ở instrumentation | Hash ID làm label |
| Query string trong URL | Loại query params khỏi metric label | Đưa token/PII vào label |
| Unmatched path flood | Bounded /unmatched | Raw 404 paths |
| Histogram có rất nhiều labels | Giảm dimensions hữu hạn, chọn histogram type phù hợp | Drop le buckets tùy ý |
| Metric debug tùy chọn quá lớn | Tạm drop cả family có owner approval | Gộp Counter streams bằng relabel |
| Instance bị drop | Khôi phục stable target identity | Xóa instance toàn bộ |
| HA replicas bị double-count | Backend HA dedup hoặc query theo policy | Cộng mù quáng |
| Head series chưa giảm sau fix | Theo dõi lifecycle/churn, TSDB lab riêng | Xóa WAL/blocks production |
| Panel topk che dữ liệu | Thêm cardinality/statistics panel | Coi topk 10 là tổng |
| Scrape sample limit bị vượt | Giảm label volume tại source, kiểm budgets | Chỉ tăng limit vô hạn |

### 12.14. Một báo cáo root cause đạt chất lượng

~~~text
Incident:
  shop-api cardinality grew after raw URL label addition
Timeline:
  deployment, first spike, discovery, canary fix
Metric family:
  shop_http_requests_total + classic latency histogram
Culprit:
  route contained /orders/<unique_id>
Evidence:
  raw /metrics, TSDB status, PromQL label count, created rate
Repair:
  router template /orders/{order_id} before metric creation
Preserved:
  method/code/job/instance, request counts, histogram metrics
Rejected alternatives:
  labeldrop/replace collision risk, recording-only workaround
Verification:
  new-label boundedness, SLI/rules/alerts, resources, mixed rollout
Residual:
  old head/history and query ranges across cutover
Owner and preventive tests:
  instrumentation label budget and PR check
~~~

## 13. Bài thực hành có đáp án

### 13.1. Cách dùng phần bài tập

Mỗi câu gồm giả thiết rõ và lời giải mẫu. Các phép tính được gắn nhãn **CALCULATED**; những câu yêu cầu thực thi Prometheus/promtool chỉ có đáp án kỳ vọng, không tự tuyên bố runtime đã PASS.

### 13.2. Bài 1 — định nghĩa series identity

**Đề:** Hai samples có cùng __name__, job, instance và route nhưng values khác tại **hai timestamps khác nhau**. Chúng là mấy time series?

**Đáp án:** Một series với hai samples; **value** và **timestamp** không phải label dimensions.

### 13.3. Bài 2 — khác raw URL ID

**Đề:** /orders/101 và /orders/102 là hai labels route khác nhau, còn mọi labels khác giống nhau. Có bao nhiêu series?

**Đáp án:** Hai series. Prometheus không tự normalize URL patterns.

### 13.4. Bài 3 — upper bound đơn giản

**Đề:** 3 instances × 2 methods × 4 statuses × 100 route values.

**Đáp án:** 3×2×4×100=**2.400** maximum label combinations nếu tất cả được xuất.

### 13.5. Bài 4 — chuẩn hóa routes

**Đề:** Giữ 3 instances × 2 methods × 4 statuses, giảm route values từ 100 xuống 5.

**Đáp án:** 3×2×4×5=**120** combinations; giảm **95%** upper bound so với 2.400.

### 13.6. Bài 5 — distinct labels và traffic

**Đề:** Một nguồn có 1000 HTTP requests tới 1000 order IDs; một nguồn khác 1000 requests tới một route template. Cái nào phải có throughput cao hơn?

**Đáp án:** Không có căn cứ khác biệt throughput; cả hai có 1000 requests. Sự khác biệt là số series identities, không phải lượng traffic nghiệp vụ.

### 13.7. Bài 6 — histogram multiplier

**Đề:** Classic histogram có 9 finite boundaries, một +Inf bucket, _sum và _count. Mỗi combination có bao nhiêu core series?

**Đáp án:** **12 series**: 10 bucket + sum + count. Nếu Python exporter còn expose _created thì số thực lớn hơn; phải ghi rõ loại tính.

### 13.8. Bài 7 — tổng core series của project BAD

**Đề:** 250 IDs × 2 instances; một Counter và classic histogram 12 series/combination.

**Đáp án:** 250×2×(1+12)=**6.500 core series**. Không tính _created/runtime hoặc traffic ở /health.

### 13.9. Bài 8 — tổng core series FIXED

**Đề:** Cùng hai instances, một route template cho orders, cùng Counter và histogram.

**Đáp án:** 2×1×13=**26 core series**.

### 13.10. Bài 9 — phần trăm giảm core series

**Đề:** BAD=6500, FIXED=26.

**Đáp án:** (6500−26)/6500×100%=**99,6%**, hoặc **250 lần ít hơn** trong mô hình cố định.

### 13.11. Bài 10 — samples/day

**Đề:** N=6500, scrape mỗi 15s, tất cả series luôn present.

**Đáp án:** 6500×86400/15=**37.440.000 samples/day** theo giả định. Không coi đây là observed production data.

### 13.12. Bài 11 — fixed samples/day

**Đề:** N=26, scrape 15s liên tục.

**Đáp án:** 26×5760=**149.760 samples/day** trong cùng mô hình; chênh 37.290.240 so với BAD.

### 13.13. Bài 12 — có thể suy RAM giảm 99,6%?

**Đề:** Core series giảm 99,6%. Memory process sẽ giảm đúng 99,6%?

**Đáp án:** Không. Runtime/process metrics, TSDB metadata/chunks, WAL, other jobs, GC và retained historical series tạo chi phí khác; phải benchmark RAM/disk thực.

### 13.14. Bài 13 — label cardinality từ API

**Đề:** TSDB status trả labelValueCountByLabelName cho route là 250. Đó có phải 250 active series không?

**Đáp án:** Không. Nó là thống kê distinct label values theo API/head scope, không trực tiếp là số time series. Một route có nhiều instances/methods/status/buckets.

### 13.15. Bài 14 — API series và instant query

**Đề:** Series API có 250 raw route values lịch sử nhưng instant PromQL chỉ còn một template route.

**Đáp án:** Có thể vì old series vẫn nằm trong TSDB time range, trong khi current source đã FIXED và old samples stale. Không nhất thiết rollback không hiệu quả.

### 13.16. Bài 15 — topk giới hạn kết quả

**Đề:** topk(10, count by(route)(requests)) trả 10 rows. Có chắc chỉ 10 routes?

**Đáp án:** Không. topk chỉ trả top 10 groups; dùng count(count by(route)(...)) hoặc TSDB status để đếm đầy đủ.

### 13.17. Bài 16 — Counter rate và reset

**Đề:** Hai instances restart độc lập, muốn tổng request throughput. Rate trước sum hay ngược lại?

**Đáp án:** **rate từng Counter series trước**, rồi sum by(job) hoặc service/route. Sum raw Counters trước rate có thể che resets.

### 13.18. Bài 17 — vì sao một ID mới không có rate ngay?

**Đề:** Counter label route="/orders/999" chỉ có một scrape sample trong range.

**Đáp án:** rate cần đủ samples; với một sample nó có thể trả empty. Đó là lý do raw-ID metrics vừa high-cardinality vừa khó đo throughput đúng.

### 13.19. Bài 18 — histogram p95

**Đề:** histogram_quantile(0.95, sum by(route)(rate(bucket[5m]))) có tính p95 đúng không?

**Đáp án:** **Không** đối với classic histogram: phải giữ **le** trong aggregation, như sum by(le,route). Không giữ le làm hỏng bucket boundaries.

### 13.20. Bài 19 — route label nào phải giữ?

**Đề:** job, instance, route template, order_id: label nào cần giữ cho app Counter?

**Đáp án:** Job/instance nhận dạng nguồn từ scrape, route template cho phân tích endpoint; **order_id không nên là metric label**.

### 13.21. Bài 20 — hash(order_id)

**Đề:** Nếu thay order_id bằng sha256(order_id), cardinality có giảm nhiều không?

**Đáp án:** Không nếu mỗi order tạo một hash unique; số distinct values vẫn gần số orders. Đổi độ dài/biểu diễn không sửa thiết kế dimension.

### 13.22. Bài 21 — drop route ở metric relabel

**Đề:** Dùng labeldrop route để ép 250 raw Counter series thành một. Prometheus có tự sum values không?

**Đáp án:** Không. Các series bị đổi về cùng identity trước ingest có thể conflict timestamps/values hoặc trộn data; cần aggregate trước khi tạo metrics ở application.

### 13.23. Bài 22 — recording rule và raw TSDB

**Đề:** Recording rule sum by(job)(rate(...)) trả một output series. Raw 6500 core series đã biến mất chưa?

**Đáp án:** Chưa. Raw series vẫn đi vào local TSDB, query/ingest memory cost vẫn còn. Recording rule giúp downstream query chứ không là cardinality ingestion fix.

### 13.24. Bài 23 — write_relabel

**Đề:** Drop metric optional ở remote write. Có giảm local TSDB series không?

**Đáp án:** Không, vì write_relabel áp dụng đường outbound. Remote storage có thể tiết kiệm nhưng local scrape/TSDB đã xử lý raw metrics.

### 13.25. Bài 24 — metric family debug không cần thiết

**Đề:** shop_debug_order_event_total không phục vụ SLO/alerts. Có thể tạm drop cả family không?

**Đáp án:** Có thể theo approval và thời hạn, nếu owner xác nhận không có dependency; đây là workaround giảm ingestion, không sửa instrumentation tạo label nguy hiểm.

### 13.26. Bài 25 — old head series sau cutover

**Đề:** FIXED active query chỉ còn một route nhưng prometheus_tsdb_head_series vẫn cao. Có phải fix FAIL?

**Đáp án:** Chưa. Head metadata cũ có lifecycle/compaction riêng; kiểm series created rate, active selectors và tách TSDB lab để so chuẩn.

### 13.27. Bài 26 — created rate không giảm

**Đề:** Route count shop-api đã giảm nhưng head series_created_total vẫn tăng rất nhanh.

**Đáp án:** Self-metric đo **toàn Prometheus**; có thể job/metric khác đang high-cardinality hoặc một exporter vẫn BAD. Phải điều tra metric-by-name/instance và raw sources.

### 13.28. Bài 27 — canary một instance

**Đề:** A đã FIXED, B vẫn BAD. Query count by(route) toàn job vẫn cao. Tại sao?

**Đáp án:** B còn raw ID series. So **count by(instance)** và /metrics từng exporter; không kết luận FIXED không có hiệu quả.

### 13.29. Bài 28 — Counter tổng không bằng đúng load log

**Đề:** Fixture gửi 500 requests, sum Counter tại mốc t sau restart cho 504.

**Đáp án:** Có thể trước đó đã gửi test requests /orders/101/102 hoặc /health, scrape timing và process restart khác. Tách baseline, ghi load-generator successful request count và dùng delta/counters theo cùng interval; không khẳng định lỗi instrumentation chỉ từ sai khác 4.

### 13.30. Bài 29 — 404 paths

**Đề:** 404 bots gửi một triệu random URLs; code fixed cho orders templates nhưng 404 vẫn dùng raw_path.

**Đáp án:** Cardinality vẫn có thể bùng nổ qua unmatched paths. Dùng một bounded route label như **/unmatched** cho 404, giữ raw path trong logs có bảo vệ.

### 13.31. Bài 30 — expected vs observed target

**Đề:** Mong hai instances, chỉ một instance còn up=1. Query tổng request rate trông hợp lệ.

**Đáp án:** Không đủ. Phải so expected target inventory, vì thiếu một instance có thể làm undercount. Cần alert target absence/coverage độc lập.

### 13.32. Bài 31 — missing và zero

**Đề:** Sau sửa nhãn, một recording metric trả empty vector. Có thể thay bằng or vector(0) để không báo lỗi?

**Đáp án:** Không nếu metric là critical SLI; zero không đồng nghĩa missing. Điều tra raw metric/labels/Rules API và có absence alert riêng.

### 13.33. Bài 32 — vì sao không chỉ tăng scrape_interval?

**Đề:** Đổi 15s→60s sẽ sửa dynamic route label growth?

**Đáp án:** Không; nó giảm samples/sec nhưng không đổi việc mỗi new ID tạo new time series. Nó có thể giảm resolution và tăng alert detection latency.

### 13.34. Bài 33 — server có nhiều jobs

**Đề:** Head series tăng 100k nhưng shop-api metric chỉ tăng 1k. Có chắc shop-api là culprit duy nhất?

**Đáp án:** Không. Kiểm TSDB status top metrics, other jobs, scrape samples và series created rate. Không gán mọi tăng trưởng cho service vừa deploy nếu chưa đo.

### 13.35. Bài 34 — status code grouping

**Đề:** Đổi code=200/201/404/429/500 thành status_class=2xx/4xx/5xx sẽ giảm cardinality, nhưng điều gì có thể mất?

**Đáp án:** Mất phân biệt cụ thể 429 với 404 hoặc 500 với 503. Review runbooks/SLO trước khi thay; có thể cần giữ một metric nhỏ riêng cho 429.

### 13.36. Bài 35 — tính nhiều bounded dimensions

**Đề:** 20 services × 100 instances × 12 routes × 4 methods × 6 statuses.

**Đáp án:** **576.000 combinations upper bound**. Một classic histogram 12 core series/combination có upper bound 6.912.000.

### 13.37. Bài 36 — GO/HOLD sau canary

**Đề:** Raw paths đã normalized nhưng mới có một scrape sample cho mỗi Counter; rate panel No data. Có GO ngay không?

**Đáp án:** **HOLD** cho tới khi đủ scrapes/range và có bằng chứng rate/Count/Sum đúng. Không kết luận No data là dữ liệu đã sai hoặc đã đúng.

### 13.38. Bài 37 — rollback nguy hiểm

**Đề:** FIXED sai router template cho một endpoint, nhưng BAD đã làm TSDB memory tăng. Có nên revert toàn bộ về BAD?

**Đáp án:** Không mù quáng. Cần safe hotfix/rollback có bounded label contract, bảo vệ tài nguyên và không tạo lại cardinality explosion.

### 13.39. Bài 38 — kết luận thành công

**Đề:** Cardinality giảm 99%, nhưng histogram Count series mất vì metric relabel filter. Bài thực hành PASS?

**Đáp án:** **FAIL**. SLI correctness/required metrics là gate bắt buộc; giảm số series bằng đánh mất telemetry không phải sửa thiết kế thành công.

### 13.40. Bài 39 — chưa chạy test runner

**Đề:** Tính tay đúng, nhưng chưa chạy exporter/Prometheus/promtool. Trạng thái test thế nào?

**Đáp án:** **CALCULATED/NOT RUN**, không báo PASS thực nghiệm.

### 13.41. Bài 40 — metric label budget

**Đề:** Cần thêm nhãn tenant_id với 20.000 tenants. Có nên chấp nhận chỉ vì là một nhãn duy nhất?

**Đáp án:** Không. Phải xét distinct values, tích với các dimensions khác, SLO use cases, privacy, workload và alternative aggregation/cohort telemetry. “Một label” không đồng nghĩa “cardinality nhỏ”.

## 14. Gói bàn giao dự án và tiêu chí chấm thực hành

### 14.1. Sản phẩm người học nên nộp

Một bài hands-on hoàn chỉnh có thể nộp:

1. **Sơ đồ dữ liệu**: nguồn metrics, hai app instances, Prometheus, Grafana/rules.
2. **Bản trước và sau instrumentation**: vị trí raw route được thay bằng route template.
3. **Bảng nhãn**: metric names, required labels, bounded values, worst-case product.
4. **prometheus.yml lab**: scrape targets và self-monitoring, dùng ports cô lập.
5. **rules.yml/rules_test.yml**: alert cardinality, absence alert và recording throughput.
6. **Evidence**: PromQL queries, TSDB status snapshot, raw /metrics examples, time range.
7. **Bảng so sánh**: active series, route label count, churn, samples/scrape và correctness.
8. **Phân tích rủi ro**: nếu dùng metric relabel/recording rules, vì sao chưa đủ để fix.
9. **Runbook rollout**: staging, canary, GO/HOLD/NO-GO, rollback có thể kiểm tra.
10. **Kết luận**: đánh giá giả thuyết, residual head/historical series, việc tiếp theo.

Đây là danh sách **deliverables dành cho người học**, không phải các file được tạo trong repository của tác vụ biên soạn STEP_4.

### 14.2. Rubric đề xuất (100 điểm)

| Hạng mục | Điểm tối đa | Cần thể hiện |
|---|---:|---|
| Phát hiện culprit | 15 | Raw labels và full series identity |
| Phép tính cardinality | 15 | Product upper bound và đúng assumptions |
| Thu evidence thực tế | 15 | PromQL, TSDB API, self-metrics, timestamps |
| Sửa instrumentation | 15 | Route template bounded, giữ source identity |
| Bảo toàn correctness | 15 | Counter rate, classic histogram p95/Count, alerts |
| Staged rollout/rollback | 10 | Canaries, GO/HOLD/NO-GO và residual data |
| Khả năng tái hiện | 10 | Version, commands, fixtures, compare windows |
| Báo cáo/cảnh báo phòng ngừa | 5 | Runbook, monitoring và label budget |
| **Tổng** | **100** | Chất lượng end-to-end |

Một bài có con số series đẹp nhưng cố tình drop required SLO metric **không được coi là hoàn thành** dù tổng điểm tính toán khác cao.

### 14.3. Checklist trước khi dựng lab

- [ ] Môi trường tách biệt khỏi production TSDB và remote backend?
- [ ] Đã biết Python/client library/Prometheus/promtool versions?
- [ ] Hai ports 8001/8002 và Prometheus 9090 sẵn sàng, không đang phục vụ hệ thống thật?
- [ ] App bind localhost hoặc có network controls phù hợp?
- [ ] Dùng synthetic IDs và không có PII/tokens trong labels/logs?
- [ ] Có giới hạn 30–250 IDs hoặc quota phù hợp với RAM lab?
- [ ] Đã chuẩn bị route template inventory và source identity?
- [ ] Có đủ quyền dừng/restart thử nghiệm, không động chạm data production?
- [ ] Có chỗ lưu before/after results (số đo, không cần dump toàn TSDB)?
- [ ] Có bản rollback/safe fixed code nếu phát hiện lỗi?

### 14.4. Checklist phát hiện high cardinality

- [ ] Metric name và labelset đầy đủ đã được ghi?
- [ ] Series-by-metric và label values đã được đối chiếu bằng TSDB status?
- [ ] Có count active series của metric mục tiêu, không chỉ global head?
- [ ] Có count distinct route labels bằng PromQL?
- [ ] Có kiểm hai instances riêng qua count by(instance)?
- [ ] Có kiểm raw /metrics xác nhận route chứa ID thật?
- [ ] Có xem _bucket, _sum, _count, _created khi tính total?
- [ ] Có đo samples/scrape trước/sau và kiểm scrape success?
- [ ] Có theo dõi series_created_total và removed_total?
- [ ] Có phân biệt active query và historical/head series?
- [ ] Có lưu thời điểm query và scope/revision?
- [ ] Có xem các families khác ngoài Counter nếu head tiếp tục tăng?

### 14.5. Checklist sửa thiết kế nhãn

- [ ] Route label lấy từ framework route pattern hoặc nguồn bounded đáng tin?
- [ ] Raw order_id, user_id, request_id, trace_id không còn làm labels?
- [ ] Unknown routes được nhóm thành giá trị có giới hạn, không dùng raw 404 path?
- [ ] Status/method dimensions giữ đúng SLO requirements?
- [ ] Source labels job/instance/cluster phù hợp vẫn unique?
- [ ] Không dùng labeldrop để hợp nhất Counter streams độc lập?
- [ ] Không dùng metric relabel replace rồi nghĩ đã aggregate Counter values?
- [ ] Nếu drop optional family, có owner/approval và expiry?
- [ ] Nếu recording rules thêm output, đã hiểu raw ingestion không giảm?
- [ ] Nếu remote write filter, đã đo local TSDB riêng?
- [ ] Budget dựa trên tích cardinality và count thực, không chỉ từng label?
- [ ] Không dùng hash/random strings để “giảm” unique label values?

### 14.6. Checklist data correctness sau fix

- [ ] Counter tổng tăng theo request load trong cùng một thời gian đo có kiểm soát?
- [ ] rate được tính theo từng series trước sum?
- [ ] Histogram _bucket cumulative và +Inf bucket còn đầy đủ?
- [ ] Histogram _count gần với số observations đã ghi?
- [ ] Histogram _sum thể hiện seconds, không đổi nhầm milliseconds?
- [ ] histogram_quantile giữ **le** trong sum by?
- [ ] Recording output name/labels không đổi ngoài contract đã review?
- [ ] Alert cardinality test firing ở BAD và không firing ở FIXED?
- [ ] Alert missing metrics/target coverage được kiểm riêng?
- [ ] Dashboard labels/legend/queries được cập nhật sang route template?
- [ ] Không chèn zero để che metric absence?
- [ ] Query range xuyên cutover được chú thích và kiểm tránh double-count?

### 14.7. Checklist canary và resource

- [ ] Preflight promtool config/rules/test PASS khi thực thi thật?
- [ ] Canary A đã được xác nhận ở FIXED mode?
- [ ] Canary B hoặc full rollout được mở chỉ khi A có evidence GO?
- [ ] Observation window đủ nhiều scrapes và ít nhất hai samples cho rate?
- [ ] Label count bounded và không tăng theo IDs mới?
- [ ] Churn created/sec giảm so với cùng load?
- [ ] Post relabel samples/scrape giảm hoặc ổn định theo thiết kế?
- [ ] TSDB head series được diễn giải cùng lifecycle, không đòi giảm tức thì?
- [ ] RAM/CPU/disk/query duration trong budget?
- [ ] Remote-write/backends và HA dedup có gate nếu chịu tác động?
- [ ] Alert/recording rule queries và notification path vẫn đúng?
- [ ] GO/HOLD/NO-GO có owner, time và lý do?
- [ ] Rollback không mù quáng đưa raw-ID labels trở lại production?
- [ ] Residual historical series/data gaps đã được ghi trong bàn giao?

### 14.8. Mẫu biên bản số liệu trước và sau

~~~text
PROJECT: shop-api high-cardinality label redesign
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
LANG: vi

ENVIRONMENT:
  Lab name / safe isolation:
  Prometheus version:
  Prometheus-client version:
  Scrape interval, number of instances:
  Load generator and requests completed:

BEFORE (BAD):
  Metric family and full labelset:
  Distinct route values:
  Counter series count by instance:
  Histogram bucket/count/sum series:
  Head series:
  Head series created/sec:
  Scrape samples per target:
  Request rate and p95:
  Query timestamp / duration:

ROOT CAUSE:
  Unbounded label and its source:
  Multiplicative dimensions:
  Calculated upper bound:
  Proof from exporter and TSDB:

FIX:
  Code change:
  Bounded route values:
  Labels preserved:
  Dashboard/rule changes:
  Alternatives rejected and why:

AFTER (FIXED):
  Same workload and observation window:
  Distinct route values:
  Counter and histogram series:
  Head/churn samples and runtime resource usage:
  Throughput, Count/Sum, p95:
  Rule and alert tests:
  Data gaps and old head series:
  Any regressions:

RELEASE:
  Canary A evidence:
  Canary B evidence:
  GO / HOLD / NO-GO decision:
  Rollback revision/owner:
  Final PASS / FAIL / NOT RUN:
~~~

Nếu chưa chạy các lệnh Prometheus/promtool, đánh dấu những mục có nguồn từ phép tính là **CALCULATED** và những mục cần đo là **NOT RUN**, không nói đã quan sát hoặc kiểm thử thành công.

### 14.9. Biên bản mẫu có số tính tay

~~~text
Assumed scenario:
  250 unique orders per instance, 2 instances
  1 method, 1 status, 1 orders route per instance after fix
  Counter _total + classic histogram with 10 buckets, count, sum
  Excluding _created, runtime and extra endpoints

Calculated:
  BAD core series = 2*250*(1+10+2) = 6500
  FIXED core series = 2*1*(1+10+2) = 26
  Reduction = 6474 series = 99.6%
  Ratio = 250x
  At 15s scrapes:
    BAD theoretical samples/day = 37,440,000
    FIXED theoretical samples/day = 149,760

Measured:
  NOT RUN

Data correctness:
  NOT RUN

Go/no-go:
  HOLD if no runtime evidence
~~~

**Không báo cáo này như kết quả performance benchmark thật**. Nó là mẫu hướng dẫn cách phân biệt phép tính upper bound với phép đo hoạt động.

## 15. Tài liệu tham khảo và tổng kết

### 15.1. Tài liệu Prometheus chính thức

1. [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): vì sao labelsets có RAM/CPU/disk/network cost và cách giới hạn cardinality.
2. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming, labels, units, tránh user IDs/chiều không giới hạn.
3. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): series identity theo metric name và label pairs.
4. [Prometheus — Metrics types](https://prometheus.io/docs/concepts/metric_types/): Counter/Gauge/Histogram/Summary và biểu diễn classic histogram.
5. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): histogram_quantile, bucket/counter và tradeoffs.
6. [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, instant/range vectors, staleness.
7. [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): count/count_values/topk/sum by và vector matching.
8. [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, resets, histogram_quantile, timestamp.
9. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): status/tsdb, series, label values, targets và query API.
10. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape, metric_relabel_configs, labeldrop/keep/replace, limits.
11. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB head/WAL/blocks, retention và remote storage.
12. [Prometheus — promtool command-line](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): check config, check metrics --extended, tsdb analyze và test rules.
13. [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): synthetic input_series, eval_time, alert_rule_test, promql_expr_test.
14. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, recording metric outputs và evaluation cadence.
15. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expr, for, labels/annotations và alert states.
16. [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/): mẫu PromQL hữu ích cho benchmark.
17. [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): remote-write queue/WAL/volume và resource tradeoffs.
18. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): native histogram/experimental features và version compatibility.

### 15.2. Nguồn bổ sung cho code và dashboard

19. [Python prometheus_client](https://github.com/prometheus/client_python): instrumentation Counter/Histogram, exporter HTTP và các metrics _created/runtime.
20. [Prometheus TSDB head source](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go): self-metrics head series, created/removed và sample append.
21. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): query panels, label filtering và datasource diagnostics.
22. [Prometheus — Exemplars specification](https://prometheus.io/docs/specs/om/open_metrics_spec/#exemplars): liên hệ trace IDs tới samples mà không tạo time series riêng cho mỗi request.
23. [OpenTelemetry — Semantic conventions for HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/): labels/attributes HTTP route và bounded dimensions.

### 15.3. Giới hạn phiên bản và cách dùng nguồn

- Tài liệu gắn **latest** có thể khác Prometheus runtime đã cài trong lab; ghi **prometheus --version** và **promtool --version**.
- Metrics như **prometheus_tsdb_head_series_created_total** thuộc self-monitoring của Prometheus server; availability/labels có thể khác theo phiên bản.
- **memoryInBytesByLabelName** trong TSDB API là thống kê chiều dài dữ liệu nhãn, không tương đương đo RAM heap trực tiếp.
- Python prometheus_client có behavior khác nhau với _created metrics/registry tùy phiên bản, nên số series thực phải được đo qua endpoint.
- Cờ **promtool tsdb analyze** phân tích TSDB blocks và có thể chưa có block trong lab chạy quá ngắn.
- HTTP API hoặc promtool query có thể tốn tài nguyên với selectors trên toàn bộ millions of series; giới hạn job/metric/time scope.

### 15.4. Những nguyên tắc người học cần mang về production

1. **Metric labels dùng mô tả một số hữu hạn dimensions quan trọng**, không lưu các ID của từng event.
2. **Tính cardinality theo tích**, bao gồm instances và classic histogram series multiplier.
3. **Đo culprit ở metric/label cụ thể**, không chỉ xem head series toàn server.
4. **Phân biệt current cardinality, series churn và samples ingest rate**.
5. **Sửa source instrumentation**, không dùng relabel để âm thầm gộp nhiều Counter streams.
6. **Giữ đúng job/instance/replica identity**, không giảm số chuỗi bằng cách đánh mất tính đúng dữ liệu.
7. **Bảo vệ Counter/histogram và alerts bằng tests**, không chỉ tối ưu RAM.
8. **Triển khai canary với evidence và rollback**, ghi nhận old head/history sau thay đổi.

**Kết luận:** Phát hiện rồi sửa thiết kế nhãn làm tăng số chuỗi là một bài thực hành về **data model, chi phí tài nguyên và chất lượng observability**, không chỉ đổi một regex. Bằng cách đo **series-by-metric, distinct route values, TSDB churn và sample load**, người học xác định được raw order IDs là nguồn high cardinality. Bằng cách thay route động bằng route template **trước khi tạo time series**, họ cắt được hàng nghìn label combinations trong mô hình mà vẫn giữ thông tin cần cho throughput, latency, alerts và debugging. Một kết quả chỉ đạt khi **có kiểm chứng trước–sau và giữ đúng dữ liệu**, chứ không phải khi xóa nhãn làm biểu đồ series giảm tạm thời.
