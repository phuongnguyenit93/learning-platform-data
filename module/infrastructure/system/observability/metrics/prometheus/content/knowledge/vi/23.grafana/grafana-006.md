# Dashboard cho lưu lượng, lỗi, độ trễ và mức sử dụng tài nguyên bằng Grafana và Prometheus

## 1. Bài toán: một dashboard đẹp nhưng không hỗ trợ xử lý sự cố

Một dịch vụ thanh toán chạy sáu replicas trong hai cụm Kubernetes. Trong một đợt tải, người dùng báo checkout chậm, vài giao dịch trả HTTP 503. Dashboard hiện có ba ô: “CPU 45%”, “Memory 78%”, “Requests 120000”. Không ô nào nói rõ số này tính trên máy nào, khoảng thời gian nào, hay số request là tổng tích lũy từ lúc khởi động hay số yêu cầu trong 5 phút gần nhất.

Đội vận hành cần trả lời nhanh:

1. **Lưu lượng (traffic):** bao nhiêu requests/giây và có thay đổi sau rollout?
2. **Lỗi (errors):** số HTTP 5xx và tỷ lệ lỗi trên tổng requests là bao nhiêu?
3. **Độ trễ (latency):** p50, p95, p99 đang ở mức nào; routes nào chậm?
4. **Tài nguyên (resource usage):** CPU, RAM, disk và network đang bận tới đâu? Có throttling, queue hoặc resource pressure không?
5. **Phạm vi ảnh hưởng:** production hay staging, cluster nào, service nào, instance nào?
6. **Dữ liệu có đáng tin?** Prometheus scrape đầy đủ chưa, dashboard có dùng đúng nhãn và đơn vị không?

Một dashboard Grafana có giá trị khi trả lời được những câu hỏi vận hành này **trong cùng time range, cùng phạm vi labels và có đường drill-down**. Nó không chỉ là tập hợp các biểu đồ.

Bài học thuộc chương **Grafana** của module `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ scrape, service discovery, relabeling, mô hình time series, thiết kế nhãn, PromQL, recording/alerting rules, TSDB, tích hợp Grafana đến tối ưu cardinality/hiệu năng. Chủ đề trực tiếp là **“Dashboard cho lưu lượng, lỗi, độ trễ và mức sử dụng tài nguyên”**. Các ví dụ giả định exporter và labels được mô tả rõ; khi áp dụng cần đối chiếu với metrics thực tế.

### Mục tiêu học tập

Sau bài, bạn có thể:

- Thiết kế dashboard kết hợp **RED** (Rate–Errors–Duration) và **USE** (Utilization–Saturation–Errors).
- Cấu hình Grafana Prometheus data source và kiểm tra quyền truy cập, URL, scrape interval.
- Tạo variables `cluster`, `namespace`, `service`, `route`, `instance` với single/multi/All và lọc PromQL đúng.
- Phân biệt `$__interval`, `$__rate_interval`, `$__range` và cửa sổ cố định trong recording/alerting rules.
- Viết PromQL cho requests/s, error rate/s, error ratio, request volume, p50/p95/p99 và latency heatmap.
- Viết PromQL CPU, memory, disk, filesystem, network, container CPU throttling.
- Chọn panel Time series, Stat, Gauge, Table, Heatmap và đặt unit/legend/threshold phù hợp.
- Tách được **no traffic**, **no data**, **zero errors** và **scrape failed**.
- Tính và diễn giải SLO threshold/burn rate, không biến percentile thành “số liệu chính xác tuyệt đối”.
- Thiết kế dashboard nhiều tầng, recording rules và query optimization tránh quá tải Prometheus.
- Kiểm chứng dashboard bằng Grafana Query inspector, Prometheus expression browser và sự kiện thử nghiệm.

## 2. Sơ đồ dữ liệu: từ request đến panel

```mermaid
flowchart LR
    REQ["HTTP request"] --> APP["Service instrumentation<br/>counters, histograms, gauges"]
    HOST["Node Exporter / cAdvisor"] --> PROM["Prometheus scrape + TSDB"]
    APP --> PROM
    PROM --> RUL["Recording rules<br/>khi cần"]
    PROM --> DS["Grafana Prometheus data source"]
    RUL --> DS
    DS --> RED["RED panels<br/>RPS, errors, latency"]
    DS --> USE["USE panels<br/>CPU, RAM, I/O, network"]
    RED --> DEC["Triage + drill-down"]
    USE --> DEC
```

Grafana **không phải nơi sinh ra raw metrics HTTP hoặc Node Exporter**. Nó gửi PromQL thông qua data source đến Prometheus hoặc hệ thống tương thích Prometheus Query API.

Một panel trống có thể do:

- Ứng dụng chưa instrument metric.
- Prometheus chưa scrape đúng target.
- Target relabeling loại target hoặc metric relabeling loại series.
- Metric có labels/tên khác query.
- Grafana data source trỏ nhầm Prometheus/cluster.
- Variable lọc hết series.
- Query window quá ngắn hoặc không đủ samples cho `rate`.
- Rule ghi sẵn chưa chạy hoặc đầu vào rỗng.
- Dữ liệu thực không có traffic trong time range.

Dashboard muốn tin được phải cho phép phân biệt các tình huống này.

### 2.1. Hai khung quan sát bổ trợ nhau

| Khung | Đối tượng | Câu hỏi |
| --- | --- | --- |
| RED | Một dịch vụ/endpoint | Người dùng đang gửi bao nhiêu request, lỗi bao nhiêu, mất bao lâu? |
| USE | Một tài nguyên | Đang bận bao nhiêu, có bị chờ/bão hòa không, lỗi gì đã xảy ra? |
| Scrape health | Nguồn số liệu | Prometheus còn nhìn thấy tất cả targets kỳ vọng không? |
| Change context | Release, deploy, autoscaling, maintenance | Sự cố trùng với thay đổi nào? |

RED thường nên xuất hiện **đầu trang** để nắm tác động người dùng. USE giúp tìm bottleneck ở tầng hạ tầng và ứng dụng, thường đặt ở hàng dưới hoặc dashboard drill-down.

## 3. Khai báo hợp đồng metric và nhãn trước khi thiết kế

Các query trong bài dùng **hợp đồng instrumentation giả định**:

```text
http_requests_total{
  cluster="prod-east",
  namespace="commerce",
  service="checkout",
  route="/api/orders/{id}",
  method="POST",
  status="200",
  instance="10.0.0.12:8080"
}

http_request_duration_seconds_bucket{...,le="0.3"}
http_request_duration_seconds_sum{...}
http_request_duration_seconds_count{...}
```

Ở đây:

- `http_requests_total` là **counter** tăng theo số HTTP requests đã xử lý.
- `http_request_duration_seconds` là **classic histogram** với buckets tích lũy tính bằng giây.
- `cluster, namespace, service` định nghĩa scope của dịch vụ.
- `route` là **route template**, không phải raw URL có ID tùy ý.
- `status` chứa mã HTTP dạng chuỗi như `"200"`, `"503"`.
- `instance` định danh target/replica trong scope.

**Không mặc định bộ tên này hiện diện trong mọi app.** Micrometer/Spring Boot có thể phát `http_server_requests_seconds_count`, `http_server_requests_seconds_bucket`, và nhãn `uri` thay cho `route`. Ingress, service mesh, OpenTelemetry Collector hoặc exporters khác cũng có naming conventions riêng.

### 3.1. Bảng kiểm tra nguồn dữ liệu

| Loại panel | Metric cần có | Kiểu | Nguồn thường gặp |
| --- | --- | --- | --- |
| Request rate | `http_requests_total` | Counter | App / ingress / proxy |
| Error rate | Counter trên cùng phạm vi với request rate, có `status`/`code` | Counter | App / ingress |
| Duration p95 | `http_request_duration_seconds_bucket` | Classic histogram | Client library / app |
| CPU host | `node_cpu_seconds_total` | Counter | Node Exporter |
| Memory host | `node_memory_MemAvailable_bytes`, `node_memory_MemTotal_bytes` | Gauge | Node Exporter |
| Disk I/O | `node_disk_*_total` | Counter | Node Exporter |
| Filesystem | `node_filesystem_*_bytes` | Gauge | Node Exporter |
| NIC | `node_network_*_total` | Counter | Node Exporter |
| CPU container | `container_cpu_usage_seconds_total` | Counter | cAdvisor/kubelet |
| CPU throttling | `container_cpu_cfs_*_total` | Counter | cAdvisor/kubelet |
| Pod limits | `kube_pod_container_resource_limits` | Gauge | kube-state-metrics |
| HTTP scrape health | `up` | Gauge | Prometheus |

Metric availability phụ thuộc exporter version, collector flags, kernel/OS, metric relabeling và cấu hình. Nếu metric không tồn tại, **không tự sửa dashboard để vẽ số 0**.

### 3.2. Scope nhất quán là điều bắt buộc

Nếu RPS đến từ ingress trên hai clusters, còn 5xx chỉ từ một cluster, tỷ lệ lỗi sẽ sai. Nếu CPU từ tất cả nodes trong cluster nhưng p95 chỉ từ service checkout, correlation có thể gây hiểu lầm.

Với dashboard service-level, chọn chuỗi scope:

```text
environment → cluster → namespace → service → route → instance/pod
```

Không phải metric nào cũng có đủ labels. Đừng giả định `node_cpu_seconds_total` có nhãn `service`: CPU host thường chỉ có `job/instance/cpu/mode`. Muốn drill-down tới đúng node phục vụ Pod, cần inventory mapping đáng tin (Kubernetes hoặc metadata khác).

## 4. Bố cục dashboard đề xuất

Một bản vẽ logic:

```text
┌─────────────────────────────────────────────────────────┐
│ Cluster [prod-east] Namespace [commerce] Service [checkout] │
│ Time range [Last 1h]  Refresh [30s]                    │
├─────────────────────────────────────────────────────────┤
│ RPS          Error ratio (%)     P95 (ms)       Up targets │
├─────────────────────────────────────────────────────────┤
│ Requests/s theo thời gian     │  5xx/s theo status       │
│ Error ratio theo thời gian    │  Latency p50/p95/p99     │
├─────────────────────────────────────────────────────────┤
│ Latency heatmap               │  Top routes by error/RPS │
├─────────────────────────────────────────────────────────┤
│ CPU host/container            │  CPU throttling / load   │
│ RAM available/working set     │  Memory pressure / OOM   │
│ Disk I/O throughput/latency   │  Network errors/drops    │
├─────────────────────────────────────────────────────────┤
│ Change annotations / deployment events / drill-down links │
└─────────────────────────────────────────────────────────┘
```

Đây là layout ý tưởng, không phải JSON dashboard chính thức. Kích thước, panel options và UI có thể đổi theo phiên bản Grafana.

### 4.1. Trật tự đọc cho on-call

1. **Trên cùng:** RPS, error ratio, p95 và scrape coverage — nhìn tổng quan trong vài giây.
2. **Hàng RED:** biểu đồ theo thời gian để thấy sự cố bắt đầu lúc nào; breakdown theo route/status.
3. **Hàng USE:** CPU, memory, disk, network, queue, throttling tương ứng.
4. **Drill-down:** link logs, traces, dashboard node/Pod, runbook.
5. **Thông tin độ tin cậy:** panel ghi rõ unit, scope và cách tính.

Đừng đặt 40 panels kỹ thuật phía trên mà để HTTP error ratio tận cuối trang khi mục tiêu dashboard là tình trạng người dùng.

## 5. Kết nối Grafana với Prometheus data source

Prometheus là built-in data source của Grafana. Không cần tự cài plugin ngoài để chạy PromQL cơ bản.

Một luồng thao tác điển hình:

1. Vào khu vực Connections/Data sources và chọn Prometheus.
2. Đặt tên datasource nhận diện môi trường, ví dụ `prometheus-prod-east`.
3. Nhập URL Prometheus **Grafana server có thể truy cập**.
4. Cấu hình authentication/TLS/proxy nếu môi trường yêu cầu.
5. Đặt Scrape interval của data source khớp cấu hình Prometheus/job tương ứng.
6. Chạy kết nối thử, sau đó mở Explore và query `up`.
7. Nếu có nhiều clusters, xác nhận datasource/tenant và labels phân biệt chúng.

### 5.1. Localhost là một nguồn sai sót lớn

Nếu Grafana chạy trong container A và Prometheus trong container B:

```text
Grafana data source URL = http://localhost:9090
```

sẽ trỏ đến **chính container Grafana**, không phải Prometheus. Phải dùng DNS/service name hoặc endpoint reachable từ Grafana server:

```text
http://prometheus:9090
```

Chỉ dùng tên này nếu mạng của các containers thực sự resolve và cho phép truy cập nó.

### 5.2. Ví dụ provisioning data source (lab)

Đây là **file YAML cho Grafana provisioning**, không phải config Prometheus và không thuộc bất kỳ file bài học nào khác.

```yaml
apiVersion: 1

datasources:
  - name: prometheus-lab
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    jsonData:
      timeInterval: 15s
      httpMethod: POST
```

`timeInterval: 15s` minh họa nhịp scrape điển hình. Trên môi trường thực, đặt theo chu kỳ scrape tương ứng và xác minh datasource UI. Tên Docker DNS `prometheus` chỉ hoạt động khi container mạng phù hợp.

Không nhúng token/password trực tiếp vào Git. Nếu cần bảo mật, dùng Grafana provisioning secrets, secret store, TLS và RBAC theo chính sách. Không để Prometheus HTTP API nội bộ mở công khai để “Grafana kết nối cho dễ”.

### 5.3. Kiểm tra thành công ở ba tầng

| Tầng | Kiểm tra | Ý nghĩa |
| --- | --- | --- |
| Network/auth | Save & test datasource, TLS/auth | Grafana có thể gọi endpoint |
| Prometheus TSDB | Explore → `up` | Có dữ liệu targets trong Prometheus |
| Application RED | Explore → `http_requests_total` và `_bucket` | App thật có instrument đúng metric |

**Data source Save & test PASS không chứng minh metric ứng dụng tồn tại**; nó chủ yếu xác minh đường kết nối/API.

## 6. Tạo variables: cluster, namespace, service, route và instance

Variables giúp người dùng đổi phạm vi dashboard mà không sửa PromQL. Cần chọn **thứ tự phụ thuộc** hợp lý:

```text
$cluster → $namespace → $service → $route
                               → $instance
```

Một cấu hình minh họa trong Grafana Query variable editor:

| Variable | Query type | Query / nguồn giá trị | Multi-value? |
| --- | --- | --- | --- |
| `cluster` | Label values | Label `cluster`, metric `http_requests_total` | Có nếu dashboard so nhiều clusters |
| `namespace` | Label values | Label `namespace`, metric `http_requests_total{cluster=~"$cluster"}` | Có |
| `service` | Label values | Label `service`, metric `http_requests_total{cluster=~"$cluster",namespace=~"$namespace"}` | Có |
| `route` | Label values | Label `route`, metric `http_requests_total{service=~"$service"}` | Có, nhưng có thể nặng |
| `instance` | Label values | Label `instance`, metric `up` hoặc metric app có selector phù hợp | Có |

Trong UI Grafana hiện đại, **Query type: Label values** có trường Label và Metric riêng. Ví dụ “Label=service, Metric=http_requests_total{cluster=~"$cluster"}” là một lựa chọn cấu hình chứ **không** phải PromQL expression có thể gõ vào Prometheus Console.

Legacy **Classic query** có cú pháp như:

```text
label_values(http_requests_total{cluster=~"$cluster"}, service)
```

`label_values()` của Grafana Classic query **không phải hàm PromQL**; nếu dán vào Prometheus expression browser, nó sẽ không được hiểu. Classic query type được duy trì vì tương thích cũ và có thể bị deprecate.

### 6.1. Multi-value và Include All phải dùng regex matcher

Nếu variable cho phép chọn nhiều giá trị hoặc All, Grafana thường biến danh sách đã chọn thành regex, ví dụ:

```text
checkout|payments|billing
```

Vì vậy trong panel phải dùng:

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
```

Không viết:

```promql
http_requests_total{service="$service"}
```

khi chọn nhiều services, vì `=` là exact-match một label string, không phải danh sách regex.

### 6.2. Chọn All không phải lúc nào cũng vô hại

Khi `All` chọn tất cả 300 routes, mỗi panel chia theo route có thể trả hàng trăm series, khiến dashboard/query tốn CPU/RAM và khó đọc.

- Có thể đặt `All` chỉ cho `cluster/service` ở dashboard tổng quan.
- Với `route`, ưu tiên một route hoặc nhóm top-N ở dashboard chi tiết.
- Tránh bật `Include All` cho nhãn raw URL/user ID nếu metric đã sai về cardinality.
- Nếu tự đặt `Custom all value=.*`, cần hiểu regex này match cả giá trị label rỗng (khi tồn tại); không mặc định mọi service/namespace đều có ý nghĩa trong mọi metric.

### 6.3. Cảnh giác khi variable trở thành chuỗi regex

Grafana có cơ chế escaping/formatting đặc thù datasource. Với biến multi-value, dạng `$service` dùng trong `=~"..."` phù hợp.

Nếu bạn dùng raw formatting để chèn biểu thức tùy ý, việc escaping có thể mất bảo vệ; không để người xem tự nhập biểu thức PromQL/regex phức tạp rồi áp cho mọi panel mà không giới hạn.

### 6.4. Variables liên kết cần kiểm tra refresh

Khi `cluster` thay đổi từ prod-east sang prod-west, variable `namespace` hoặc `service` phụ thuộc cần refresh theo Grafana. Nếu variable query dùng time range, đặt refresh theo time range khi cần. Mỗi lần refresh có thể gọi Prometheus label APIs — không tạo mười biến chained nặng khi dashboard có hàng trăm người xem.

## 7. Cửa sổ thời gian: $__interval, $__rate_interval và $__range

Đây là nguyên nhân phổ biến khiến một query đúng trên Prometheus nhưng trả rỗng trong Grafana.

| Macro | Ý nghĩa | Dùng thường gặp |
| --- | --- | --- |
| `$__interval` | Khoảng bước tính toán dựa trên time range và độ rộng panel | Grouping/binning, không mặc định tốt cho counter rate |
| `$__rate_interval` | Cửa sổ đủ lớn dựa vào step và scrape interval | `rate(counter[$__rate_interval])` |
| `$__range` | Toàn bộ độ dài time range đang xem | `increase(counter[$__range])` cho tổng khoảng |
| `$__range_s` | Độ dài time range tính bằng số giây | Các phép tính cần duration |
| `$__interval_ms` | Bước tương ứng tính bằng milliseconds | Một số phép transform/client-side |

### 7.1. Vì sao không dùng rate(...[$__interval])?

Giả sử Prometheus scrape mỗi 30 giây, panel rộng và time range nhỏ khiến Grafana tính `$__interval=10s`.

```promql
rate(http_requests_total[$__interval])
```

Khi cửa sổ chỉ 10 giây, có thể không đủ **hai mẫu scrape** để tính rate. Panel trống hoặc tạo những khoảng mất dữ liệu.

Grafana cung cấp:

```promql
rate(http_requests_total[$__rate_interval])
```

Theo tài liệu Grafana hiện hành, công thức là:

```text
$__rate_interval =
  max($__interval + scrape_interval, 4 * scrape_interval)
```

Trong đó `scrape_interval` dùng **Min step của query** nếu có, hoặc **Scrape interval của data source**. Panel min interval chung không thay thế được thông tin scrape interval cho phép tính này.

### 7.2. Tính thử

Nếu actual scrape = 15s, `$__interval=20s`:

```text
max(20 + 15, 4 × 15) = max(35s, 60s) = 60s
```

Vậy Grafana điền `[$__rate_interval]` thành `[1m]`. Nếu panel rộng hơn và `$__interval=2m`:

```text
max(2m + 15s, 60s) = 2m15s
```

Đây là **cửa sổ rate được tính**, không phải scrape interval mới.

### 7.3. Datasource cấu hình sai scrape interval

Nếu Prometheus thực scrape 60s nhưng Grafana datasource vẫn để 15s, `$__rate_interval` có thể chỉ ~60s thay vì ≥4 phút và thiếu samples. Đây là một lỗi rất thường gặp khi copy dashboard giữa clusters.

Kiểm tra và chỉnh:

1. Actual `scrape_interval` của job trong Prometheus.
2. Scrape interval trong Grafana Prometheus data source.
3. Min step của panel query nếu job có nhịp khác.
4. Query inspector xem Grafana đã expand `$__rate_interval` thành bao nhiêu.

### 7.4. Macro của Grafana không dùng trong Prometheus rule files

Đúng trong Grafana:

```promql
sum by(service) (
  rate(http_requests_total[$__rate_interval])
)
```

Đúng trong `recording_rules.yml` của Prometheus:

```yaml
- record: service:http_requests:rate5m
  expr: sum by(service) (rate(http_requests_total[5m]))
```

**Không** ghi `$__rate_interval` vào Prometheus recording hoặc alerting rule: macro chỉ được Grafana expand khi render query, không phải cú pháp PromQL.

### 7.5. Cửa sổ đủ rộng chưa chắc phù hợp phát hiện sự cố

`$__rate_interval` giúp rate có đủ samples theo độ zoom, nhưng ở time range 7 ngày nó có thể trở nên rộng, làm biểu đồ mượt và che spike ngắn.

Nếu dashboard dùng để so SLO 5 phút cố định, có thể dùng `rate(...[5m])` và giữ rõ đơn vị/cửa sổ, sau khi chắc chắn scrape interval phù hợp. Cần phân biệt **dashboard exploratory** với **SLO windows có nghĩa nghiệp vụ**.

## 8. RED — Lưu lượng: requests/giây

Counter `http_requests_total` tích lũy kể từ khi process chạy. Không đặt raw counter vào Stat rồi gọi nó “requests trong 5 phút”.

### 8.1. RPS toàn service theo cluster

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    namespace=~"$namespace",
    service=~"$service"
  }[$__rate_interval])
)
```

- `rate` chuyển counter thành tốc độ tăng trung bình, đơn vị **requests/giây**.
- `sum by(cluster,service)` cộng traffic các instance/routes/method/status và giữ scope.
- Panel Time series nên có legend `{{cluster}} / {{service}}`.
- Nếu chỉ chọn một service, có thể dùng Stat cho “Current RPS” và Time series cho lịch sử.

**Không cộng** counter thô rồi mới lấy rate trên tổng qua các Pods: reset của từng instance có thể bị che. Tính `rate` trên từng counter series trước khi tổng hợp.

### 8.2. Requests trong toàn time range đã chọn

```promql
sum by(cluster, service) (
  increase(http_requests_total{
    cluster=~"$cluster",
    namespace=~"$namespace",
    service=~"$service"
  }[$__range])
)
```

Dùng **Instant query** cho một Stat hoặc Table: tính số requests ước lượng trong khoảng được chọn, không phải counter raw đang tích lũy.

`increase` có thể nội suy/extrapolate tới biên khoảng, vì vậy kết quả có thể là số lẻ dù events thực là số nguyên. Không dùng nó như audit count chính xác cho giao dịch tài chính.

### 8.3. Chuyển sang requests/phút

```promql
60 *
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
```

Đơn vị là **requests/phút**, không phải requests/giây. Đặt tên panel tương ứng “RPM” hoặc “Requests/min”. Nếu dashboard có cả RPS và RPM, cần giải thích rõ để tránh so sai số.

## 9. RED — Lưu lượng theo route, method, status

Khi RPS tổng tăng, cần xem **route nào chịu tải**.

### 9.1. Top 10 routes theo RPS

```promql
topk(
  10,
  sum by(cluster, service, route) (
    rate(http_requests_total{
      cluster=~"$cluster",
      service=~"$service"
    }[$__rate_interval])
  )
)
```

Phù hợp Table hoặc Bar gauge. Tránh dùng Time series topk mà không hiểu rằng top 10 có thể thay đổi theo từng evaluation step, gây các đường vào/ra legend theo thời gian.

Một cách đọc rõ hơn: chọn query **Instant** tại thời điểm hiện tại cho ranking, sau đó cho phép bấm vào route để xem Time series trong panel khác.

### 9.2. So traffic theo HTTP method

```promql
sum by(method) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
```

Dùng Time series xếp chồng khi muốn xem thành phần traffic, hoặc Table với số hiện tại. Chỉ stack các series có **cùng đơn vị và các nhóm không chồng lặp**; nếu một request bị đếm ở hai tầng instrumentation, stack tổng sẽ cao hơn traffic thật.

### 9.3. Không dùng raw URL làm nhãn route

Sai instrumentation:

```text
route="/api/users/12345"
route="/api/users/12346"
route="/api/users/12347"
```

Đúng về mặt khái quát:

```text
route="/api/users/{id}"
```

Raw URL hoặc `request_id` khiến cardinality tăng theo người dùng, khó query và làm dropdown route rất nặng. Để điều tra một request cụ thể, dùng logs/traces với correlation ID, không gắn identifier có cardinality lớn vào Prometheus labels.

## 10. RED — Lỗi: số lỗi/giây

HTTP 5xx là một proxy phổ biến cho server errors. Nó không đo mọi lỗi nghiệp vụ: một giao dịch có thể thất bại nhưng trả 200 với payload báo lỗi; ngược lại HTTP 4xx có thể là client error hợp lệ.

### 10.1. 5xx/s theo service

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service",
    status=~"5.."
  }[$__rate_interval])
)
```

Panel Time series, unit **requests/s**. Khi 5xx/s tăng từ 0.1 lên 12 cùng với RPS tổng 100, đó là dấu hiệu ảnh hưởng đáng chú ý.

### 10.2. Breakdown theo HTTP status

```promql
sum by(cluster, service, status) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service",
    status=~"5.."
  }[$__rate_interval])
)
```

Dùng Table hoặc stacked Time series để phân biệt 500/502/503/504, nhưng phải biết metric lấy từ **ứng dụng, ingress hay proxy**. HTTP 502 ở ingress không nhất thiết do ứng dụng trực tiếp xuất metric `status="502"`.

### 10.3. Vì sao không chỉ dùng số lỗi tuyệt đối?

12 errors/s khi RPS=100 nghĩa là **12%**; 12 errors/s khi RPS=20.000 nghĩa là **0,06%**. Cả số tuyệt đối lẫn tỷ lệ đều hữu ích.

Nên có hai panel cạnh nhau:

- “5xx/s”: số lượng lỗi mà người dùng đang gặp.
- “5xx ratio (%)”: tỷ trọng lỗi trên tổng requests trong cùng scope/window.

## 11. RED — Tỷ lệ lỗi: cùng mẫu số, đúng phạm vi

Tỷ lệ 5xx cơ bản:

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service",
    status=~"5.."
  }[$__rate_interval])
)
/
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
```

Biểu thức trả giá trị tỷ lệ như `0.025`, tức **2,5%**, không phải `0.025%`.

### 11.1. Grafana có hai kiểu phần trăm

- Nếu query trả **0 đến 1**, chọn unit **Percent (0.0–1.0)** hoặc unit tỷ lệ tương đương.
- Nếu query đã **nhân 100** và trả **0 đến 100**, chọn unit **Percent (0–100)**.

Không vừa nhân 100 trong PromQL vừa chọn Percent (0–1), vì panel sẽ hiển thị sai lớn gấp 100 lần.

### 11.2. Numerator không tồn tại khi chưa có status 5xx

Nếu exporter chỉ tạo counter cho status đã xảy ra, một service chỉ có HTTP 200 có thể **không có 5xx series**. Phép chia trên có thể trả **không có series** cho service thay vì 0%.

Một mẫu zero-fill **có điều kiện**:

```promql
(
  sum by(cluster, service) (
    rate(http_requests_total{
      cluster=~"$cluster",
      service=~"$service",
      status=~"5.."
    }[$__rate_interval])
  )
  or on(cluster, service)
  (
    0 *
    sum by(cluster, service) (
      rate(http_requests_total{
        cluster=~"$cluster",
        service=~"$service"
      }[$__rate_interval])
    )
  )
)
/
on(cluster, service)
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
```

Mẫu này tạo zero error series **chỉ nơi total rate có series**. Nó không biến một service mất toàn bộ metrics thành khỏe.

### 11.3. Không có traffic khác với lỗi bằng 0

Khi denominator bằng 0, error ratio **không có ý nghĩa**. Query có thể cho `NaN` hoặc không có kết quả, tùy inputs. Không nên tự thay mẫu số bằng 1 để dashboard trông đẹp.

Nếu service bắt buộc có traffic, thiết kế cảnh báo NoTraffic hoặc query kiểm tra coverage riêng. Dashboard cần phân biệt:

| Tình trạng | RPS | 5xx/s | 5xx ratio |
| --- | ---: | ---: | --- |
| Nhiều requests, không 5xx | >0 | 0 hoặc missing numerator | 0% nếu zero-fill đúng |
| Không requests, target vẫn scrape | 0 | 0 hoặc missing | Không xác định |
| Target scrape fail | Metrics stale/mất | Có thể mất | Không xác định |
| Service biến mất khỏi discovery | Không có series hiện hành | Không có series | Không có series |

### 11.4. Tránh tỷ lệ giả khi labels lệch

Nếu numerator chỉ có `service` nhưng denominator có `cluster,service`, phép chia vector-vector có thể không match, hoặc sai scope nếu dùng modifier thiếu cân nhắc.

Giữ **cùng nhóm labels** trên cả hai vế, cùng time range/window và cùng định nghĩa requests.

## 12. RED — Độ trễ bằng classic histogram

Một classic histogram `http_request_duration_seconds` xuất:

- `http_request_duration_seconds_bucket{le="..."}` — bucket counters tích lũy.
- `http_request_duration_seconds_sum` — tổng duration.
- `http_request_duration_seconds_count` — tổng observations.

### 12.1. p95 latency toàn service

```promql
histogram_quantile(
  0.95,
  sum by(cluster, service, le) (
    rate(http_request_duration_seconds_bucket{
      cluster=~"$cluster",
      service=~"$service"
    }[$__rate_interval])
  )
)
```

Đây là mẫu quan trọng:

1. `rate` trên **mỗi bucket counter**.
2. `sum by(cluster,service,le)` cộng mọi instance nhưng giữ ranh giới `le`.
3. `histogram_quantile(0.95,...)` ước lượng p95 từ histogram tổng.

**Không bỏ nhãn `le`** trước `histogram_quantile` cho classic histogram. **Không lấy trung bình p95 của các instances** để tạo p95 toàn service.

### 12.2. Đơn vị là giây

Metric có hậu tố `_seconds`. Ví dụ query trả `0.28` nghĩa là **280 milliseconds**, không phải 0,28 milliseconds.

Bạn có thể:

- Giữ query ở đơn vị **seconds**, chọn Grafana unit **seconds (s)** để Grafana hiển thị ms khi phù hợp.
- Hoặc nhân `1000` và chọn **milliseconds (ms)**; nhưng không làm cả hai.

### 12.3. p50 và p99

Thay tham số quantile:

```promql
histogram_quantile(
  0.50,
  sum by(cluster, service, le) (
    rate(http_request_duration_seconds_bucket{
      cluster=~"$cluster",
      service=~"$service"
    }[$__rate_interval])
  )
)
```

```promql
histogram_quantile(
  0.99,
  sum by(cluster, service, le) (
    rate(http_request_duration_seconds_bucket{
      cluster=~"$cluster",
      service=~"$service"
    }[$__rate_interval])
  )
)
```

Cho panel “Latency percentiles”, tạo ba query (p50/p95/p99) với legend tùy chỉnh rõ ràng. Nếu chọn nhiều services, legend nên chứa tên service và percentile, tránh ba đường trùng tên.

### 12.4. p95 là ước lượng, không phải phép đo exact

Classic histogram ước lượng phân vị bằng nội suy giữa các bucket boundaries. Nếu buckets thưa quanh vùng 200–500ms, p95 có thể kém chính xác. Histogram phải có bucket `le="+Inf"` và ít nhất hai buckets hợp lệ để định nghĩa quantile.

Nếu các replicas xuất **khác bucket schema**, `sum by(le)` có thể gộp sai phân phối dù query trả số. Khi dùng dashboard cho SLO, thống nhất bucket configuration giữa replicas và version rollout.

### 12.5. Không dùng Summary quantile để gộp p95

`http_request_duration_seconds{quantile="0.95"}` từ Summary là quantile được tính phía client. Lấy `avg` các quantile của Pods không tạo p95 tổng; khi cần tổng hợp service-level, dùng histogram classic/native phù hợp.

## 13. Mean latency và tổng thời gian xử lý

Từ classic histogram, mean duration:

```promql
sum by(cluster, service) (
  rate(http_request_duration_seconds_sum{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
/
sum by(cluster, service) (
  rate(http_request_duration_seconds_count{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
```

Đây là **trung bình cộng duration theo observations**, không phải p95. Trong hệ thống có long-tail latency, mean có thể thấp trong khi p99 rất cao.

Nếu denominator bằng 0, mean không xác định. Không che điều đó bằng 0ms.

### 13.1. Chọn panel cho latency

| Panel | Nên hiển thị | Công dụng |
| --- | --- | --- |
| Stat | p95 hiện tại theo service | Nhìn nhanh đang vượt mục tiêu không |
| Time series | p50, p95, p99 | Phân biệt median/tail và mốc bắt đầu sự cố |
| Heatmap | Phân phối duration theo thời gian | Nhìn dịch chuyển/bimodal/tail |
| Table | Top routes theo p95 | Chọn route để drill-down |
| Time series | Mean latency | So với p95, xem tổng xu hướng |

Giữ cùng unit và cửa sổ query khi đặt các panels cạnh nhau.

## 14. Native histogram: truy vấn khác classic

Prometheus có native histogram sample type. Với **native histogram thực sự** và tương thích với đường ingest/query, query p95 sẽ không cần `le`:

```promql
histogram_quantile(
  0.95,
  sum by(cluster, service) (
    rate(http_request_duration_seconds{
      cluster=~"$cluster",
      service=~"$service"
    }[$__rate_interval])
  )
)
```

Không dùng công thức này với metric `http_request_duration_seconds` là gauge/Summary hoặc khi chỉ có classic `_bucket`; phải xác minh **sample type** và metric thật.

| Mô hình | Cú pháp p95 tổng service |
| --- | --- |
| Classic | `histogram_quantile(0.95, sum by(cluster,service,le)(rate(name_bucket[5m])))` |
| Native | `histogram_quantile(0.95, sum by(cluster,service)(rate(name[5m])))` |
| Summary có quantile per-instance | Không gộp quantiles bằng `avg` để tạo p95 tổng |

Trong Grafana, panel vẫn có thể hiển thị p95 dạng Time series/Stat như các float kết quả của `histogram_quantile`. Điểm khác là **nguồn và phép tổng hợp histogram**, không phải màu sắc panel.

## 15. Heatmap: xem cả phân phối, không chỉ ba đường p95

Ba đường p50/p95/p99 không cho thấy phân phối có **hai cụm latency** hay không. Heatmap theo thời gian hiển thị mật độ observations ở các khoảng latency.

Với **classic histogram** và một service đã được lọc rõ, query:

```promql
sum by(le) (
  rate(http_request_duration_seconds_bucket{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
```

Trong Grafana Prometheus query editor, chọn **Format: Heatmap** khi dùng dữ liệu classic cumulative buckets, rồi chọn panel **Heatmap**. Grafana có khả năng chuyển các cumulative buckets thành non-cumulative bins và sắp xếp theo giới hạn buckets trong chế độ này.

### 15.1. Vì sao không hiển thị cumulative buckets như histogram độc lập?

Nếu các buckets lần lượt là:

```text
le=0.1    50
le=0.3    90
le=0.6    98
le=+Inf  100
```

thì số observations theo từng **khoảng rời nhau** là:

```text
(-Inf,0.1] = 50
(0.1,0.3]  = 90 - 50 = 40
(0.3,0.6]  = 98 - 90 = 8
(0.6,+Inf) = 100 - 98 = 2
```

Nếu render trực tiếp 50/90/98/100 như bốn bins độc lập, một observation nhanh bị đếm lặp nhiều lần, phân phối hiển thị sai.

### 15.2. Cẩn trọng khi chọn nhiều services

Query `sum by(le)` gộp toàn bộ services đã chọn thành **một phân phối chung**. Điều đó hợp lý nếu mục tiêu là p95 toàn nhóm, nhưng nếu muốn **so các services**, chọn một service trên heatmap và chuyển service bằng variable hoặc dùng panels repeat.

Không trộn các histogram dùng đơn vị khác nhau (seconds và milliseconds) hoặc bucket schema khác nhau rồi gọi là một phân phối chung.

### 15.3. Những lựa chọn heatmap cần ghi rõ

- Trục X: thời gian.
- Trục Y: duration trong seconds/ms, có thể dùng logarithmic nếu tail dài.
- Màu: mật độ/số observations trong mỗi bin, hiểu unit của rate nếu dữ liệu là buckets/s.
- Kiểm tra thứ tự buckets và `+Inf`.
- Chọn phạm vi và resolution phù hợp để tránh trả hàng trăm nghìn điểm.
- So với p95 Time series: tail tăng có phù hợp vùng màu dày hơn ở latency cao không?

## 16. RED — So sánh theo route và loại bỏ thành phần gây nhiễu

### 16.1. p95 theo route

```promql
histogram_quantile(
  0.95,
  sum by(cluster, service, route, le) (
    rate(http_request_duration_seconds_bucket{
      cluster=~"$cluster",
      service=~"$service",
      route=~"$route"
    }[$__rate_interval])
  )
)
```

Giữ `route` khi muốn bảng so sánh routes. Nếu route label thay đổi theo request IDs thì query trở nên cực nặng và p95 theo raw URL không có giá trị tổng hợp.

### 16.2. Health endpoints có thể làm số đẹp giả

Nếu probe gọi `/health` rất thường xuyên, nó có thể làm RPS tổng tăng, median latency thấp và tỷ lệ lỗi nhỏ hơn, trong khi endpoint thanh toán đang có vấn đề.

Một bản dashboard **user-facing traffic** nên quyết định rõ có loại health/internal endpoints không:

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service",
    route!~"/health|/ready|/metrics"
  }[$__rate_interval])
)
```

Regex chỉ là ví dụ. Các routes/labels thực phải được kiểm tra, và cùng bộ lọc phải áp vào numerator, denominator, histograms và các panel liên quan. Đừng lọc health chỉ ở RPS mà giữ health trong error ratio.

### 16.3. Có nên loại HTTP 4xx khỏi lỗi?

Phụ thuộc định nghĩa SLI. HTTP 404 do người dùng truy cập URL không hợp lệ có thể không phải lỗi server; HTTP 429 do quota là tín hiệu rate limiting, đôi khi là lỗi trải nghiệm người dùng. Dashboard nên ghi chú rõ **bad events** được định nghĩa bằng những status/semantic labels nào.

## 17. USE — CPU host từ Node Exporter

Node Exporter trên Linux thường xuất `node_cpu_seconds_total{cpu="0",mode="idle"}`. Đây là counter CPU seconds, không phải percent gauge.

CPU busy % theo host:

```promql
100 * (
  1 -
  avg by(cluster, instance) (
    rate(node_cpu_seconds_total{
      job="node",
      mode="idle",
      cluster=~"$cluster"
    }[$__rate_interval])
  )
)
```

Giá trị 75 nghĩa là ~75% **non-idle CPU time** trung bình trên các logical CPU của host. Lưu ý:

- Có thể cần filter job/labels khác nếu Node Exporter không dùng `job="node"`.
- `cluster` phải có trên node metrics; nếu không, query sẽ trống. Cần relabel target inventory/đường thu thập đúng.
- Host busy % không đồng nghĩa container nào cũng có CPU headroom.
- `iowait` là một mode cần quan sát riêng khi nghi storage bottleneck.

### 17.1. Theo CPU modes

```promql
100 *
avg by(cluster, instance, mode) (
  rate(node_cpu_seconds_total{
    job="node",
    cluster=~"$cluster"
  }[$__rate_interval])
)
```

Có thể dùng stacked Time series theo `mode` cho **một host**. Cẩn trọng khi tổng hợp các modes không bao trùm đúng 100% hoặc có version/kernel semantics khác nhau.

### 17.2. CPU saturation cần tín hiệu khác

`node_load1` là load average 1 phút, bao gồm runnable và một số tasks chờ I/O uninterruptible; không mặc định là CPU queue thuần.

Nếu muốn chia cho logical CPUs:

```promql
node_load1{job="node",cluster=~"$cluster"}
/
on(cluster, instance)
count by(cluster, instance) (
  node_cpu_seconds_total{
    job="node",
    mode="idle",
    cluster=~"$cluster"
  }
)
```

Dùng `on(cluster,instance)` để ghép đúng vì phía count đã loại các labels khác. Nếu node metrics **không có `cluster`**, chuyển cả hai vế sang khóa `instance` phù hợp hoặc sửa labels tại ingestion; không đưa matcher cluster khiến rỗng.

Giá trị load/cores >1 là dấu hiệu nên điều tra, **không tự chứng minh** CPU saturation: I/O wait cũng góp phần vào Linux load.

## 18. USE — CPU container: usage, quota và throttling

Host 40% busy vẫn có thể có Pod bị throttle do CPU limit.

### 18.1. CPU cores đang dùng mỗi container

```promql
sum by(namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    namespace=~"$namespace",
    container!="",
    container!="POD",
    pod!=""
  }[$__rate_interval])
)
```

Giá trị `0.42` là khoảng **0,42 CPU cores đang dùng trung bình**, không phải 42% CPU của cả cluster.

### 18.2. Tỷ lệ CFS periods bị throttled

```promql
100 *
sum by(namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace=~"$namespace",
    container!="",
    pod!=""
  }[$__rate_interval])
)
/
sum by(namespace, pod, container) (
  rate(container_cpu_cfs_periods_total{
    namespace=~"$namespace",
    container!="",
    pod!=""
  }[$__rate_interval])
)
```

Đây là **% scheduling periods có throttling**, không phải % CPU time bị mất hay % requests chậm. Nếu numerator/denominator không có metrics do cgroup/runtime, panel có thể trống. Không coi trống là 0% throttling.

### 18.3. CPU usage so với declared limit

Nếu kube-state-metrics có `kube_pod_container_resource_limits{resource="cpu",unit="core"}`:

```promql
sum by(namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    namespace=~"$namespace",
    container!="",
    container!="POD",
    pod!=""
  }[$__rate_interval])
)
/
on(namespace, pod, container)
max by(namespace, pod, container) (
  kube_pod_container_resource_limits{
    namespace=~"$namespace",
    resource="cpu",
    unit="core"
  } > 0
)
```

Nếu multiple clusters có Pod names trùng, cần nhãn `cluster` đồng nhất trên cả hai nguồn và thêm vào `by`/`on`. Giá trị của panel là **ratio 0–1**, chọn đúng Grafana percent unit.

Khi container không có CPU limit, đây không phải trường hợp 0%: denominator có thể thiếu. Cần phân biệt limit với CPU request.

## 19. USE — RAM host: MemAvailable chứ không chỉ MemFree

Linux tận dụng bộ nhớ để cache, có thể thu hồi khi ứng dụng cần. “Used RAM” = Total − Free thường báo cao ngay cả khi nhiều memory còn available.

### 19.1. Available memory %

```promql
100 *
node_memory_MemAvailable_bytes{
  job="node",
  cluster=~"$cluster"
}
/
node_memory_MemTotal_bytes{
  job="node",
  cluster=~"$cluster"
}
```

Kết quả là percent 0–100. Phép chia ghép series theo labels của node; nếu cả hai metrics có cùng labels thì matching một-một.

### 19.2. Memory use % theo available

```promql
100 * (
  1 -
  node_memory_MemAvailable_bytes{
    job="node",
    cluster=~"$cluster"
  }
  /
  node_memory_MemTotal_bytes{
    job="node",
    cluster=~"$cluster"
  }
)
```

Đây là tỷ lệ **không còn readily available** theo ước lượng kernel, không phải chính xác tổng RSS của các processes.

### 19.3. Available GiB

```promql
node_memory_MemAvailable_bytes{
  job="node",
  cluster=~"$cluster"
} / 1024^3
```

Dùng `GiB`, không gắn nhầm `GB` thập phân. Khi lập cảnh báo, cần xem cả **tỷ lệ** lẫn **số GiB tuyệt đối**.

### 19.4. Memory saturation

Nếu kernel/Node Exporter hỗ trợ PSI:

```promql
100 *
rate(node_pressure_memory_waiting_seconds_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval])
```

Đây là tỷ lệ thời gian có memory pressure (“some”) theo PSI, không phải memory usage %. Có thể không tồn tại do kernel/collector. Kết hợp với major page faults và OOM/restart để xác nhận thiếu memory.

## 20. USE — Disk: capacity, IOPS, throughput và latency

Disk **capacity** và disk **I/O saturation** là hai trục khác nhau:

- Filesystem có thể đầy 98% nhưng I/O latency thấp.
- Filesystem còn trống 50% nhưng device đang nghẽn hàng đợi I/O.
- Cloud disk có giới hạn IOPS/throughput riêng; busy time không phải tất cả năng lực.

### 20.1. Filesystem space không khả dụng (%)

```promql
100 * (
  1 -
  node_filesystem_avail_bytes{
    job="node",
    cluster=~"$cluster",
    fstype!~"tmpfs|overlay|squashfs"
  }
  /
  node_filesystem_size_bytes{
    job="node",
    cluster=~"$cluster",
    fstype!~"tmpfs|overlay|squashfs"
  }
)
```

`avail_bytes` thể hiện không gian khả dụng cho non-root, nên phần “không khả dụng” có thể tính cả reserved blocks; nó không phải bytes chứa file theo nghĩa hoàn toàn chính xác.

Regex `fstype` chỉ minh họa; chọn đúng mountpoints cho workload. Một mountpoint có thể được mount nhiều lớp; đừng tùy tiện cộng tất cả filesystems.

### 20.2. Disk read/write throughput MiB/s

```promql
rate(node_disk_read_bytes_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval]) / 1024^2
```

```promql
rate(node_disk_written_bytes_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval]) / 1024^2
```

Tốt nhất hiển thị theo `instance,device` để không đếm lặp I/O trên `dm-*`, partitions và backing devices cùng một đường lưu trữ.

### 20.3. IOPS

```promql
rate(node_disk_reads_completed_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval])
+
rate(node_disk_writes_completed_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval])
```

Hai vế phải có labelsets tương ứng. Result là **I/O operations/s**. Dùng Panel Time series hoặc Table theo device.

### 20.4. Read latency trung bình (ms/read)

```promql
1000 *
rate(node_disk_read_time_seconds_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval])
/
rate(node_disk_reads_completed_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval])
```

Nếu read IOPS=0, phép chia không có giá trị latency hữu ích. Đừng hiển thị thành 0ms nếu không hề có read operations.

### 20.5. Disk busy time (%)

```promql
100 *
rate(node_disk_io_time_seconds_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval])
```

Gần 100% busy time có thể đáng chú ý nhưng trên NVMe, multipath, RAID hoặc multi-queue không nên diễn giải thành “đĩa đã dùng chính xác 100% năng lực IOPS”. Đọc cùng latency, throughput, in-flight I/O và giới hạn volume.

## 21. USE — Network: throughput, errors, packet drops

### 21.1. RX throughput bytes/s

```promql
rate(node_network_receive_bytes_total{
  job="node",
  cluster=~"$cluster",
  device!="lo"
}[$__rate_interval])
```

Để hiển thị bits/s:

```promql
8 *
rate(node_network_receive_bytes_total{
  job="node",
  cluster=~"$cluster",
  device!="lo"
}[$__rate_interval])
```

Chọn Grafana unit **bits/sec** nếu nhân 8; chọn **bytes/sec** nếu không. Không nói “network dùng 75%” khi chưa có tốc độ link hiệu lực/giới hạn chia sẻ để làm mẫu số.

### 21.2. RX errors/s

```promql
rate(node_network_receive_errs_total{
  job="node",
  cluster=~"$cluster",
  device!="lo"
}[$__rate_interval])
```

### 21.3. Packet drops/s

```promql
rate(node_network_receive_drop_total{
  job="node",
  cluster=~"$cluster",
  device!="lo"
}[$__rate_interval])
```

Có thể cần lọc `veth`/overlay/bond interfaces theo topology. Không tự cộng tất cả interfaces rồi diễn giải thành “tổng physical network throughput”: cùng một packet có thể đi qua nhiều network devices ảo.

### 21.4. TCP retransmissions và ý nghĩa

Nếu exporter có:

```promql
rate(node_netstat_Tcp_RetransSegs{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval])
```

đây là retransmitted TCP segments/s ở host, không tự tương đương số HTTP requests thất bại. Kết hợp với 5xx/latency, network drops và traceroute/connection logs theo quyền phù hợp.

## 22. USE của tài nguyên logic: connection pool và queue

Ứng dụng có thể bị nghẽn mà CPU, RAM, disk đều có headroom. Một tài nguyên logic như database connection pool hoặc worker queue vẫn có thể saturation.

Giả sử ứng dụng instrument **các metric minh họa**:

```text
app_db_pool_active{service="checkout",pool="orders"} 20
app_db_pool_max{service="checkout",pool="orders"} 20
app_db_pool_pending{service="checkout",pool="orders"} 12
app_db_pool_acquire_timeouts_total{service="checkout",pool="orders"} 8
```

Dashboard có thể dùng:

**Utilization:**

```promql
100 * app_db_pool_active / app_db_pool_max
```

**Saturation:**

```promql
app_db_pool_pending
```

**Errors:**

```promql
rate(app_db_pool_acquire_timeouts_total[$__rate_interval])
```

Tên metrics là giả định. Với Micrometer/HikariCP, tên thực cần xem `/actuator/prometheus`. Nếu pool Active/Max =100%, pending tăng và timeouts tăng, bottleneck pool có thể rõ dù node CPU chỉ 35%.

Cần xác định nguồn nguyên nhân (slow queries, lock waits, transactions dài, dependency down), không tự động tăng max pool nếu database đã quá tải.

## 23. Chọn kiểu panel, units và legend đúng mục đích

| Mục tiêu | Panel | Query mode | Unit và ghi chú |
| --- | --- | --- | --- |
| Current RPS | Stat | Instant | requests/s |
| Error ratio | Stat + Time series | Instant + Range ở panels tương ứng | Percent 0–1 hoặc 0–100 theo query |
| p95 latency | Stat + Time series | Instant/Range | s hoặc ms nhất quán |
| RPS theo routes | Table / Bar gauge | Instant | top-N, requests/s |
| p50/p95/p99 history | Time series | Range | seconds với legend rõ |
| Duration distribution | Heatmap | Range, Format Heatmap | bucket boundaries cùng đơn vị |
| CPU busy % | Time series / Gauge | Range/Instant | Percent 0–100 |
| Filesystem capacity | Table / Bar gauge | Instant | % hoặc GiB theo mountpoint |
| Network throughput | Time series | Range | bytes/s hoặc bits/s |
| Disk I/O latency | Time series | Range | ms/op |
| Per-target scrape health | Table / State timeline | Instant/range phù hợp | 0/1, không coi 1 = user SLO |
| Deployment events | Annotations | Event datasource/query | Thời điểm thay đổi |

### 23.1. Instant và Range không giống nhau

Trong Grafana Prometheus query editor:

- **Instant:** đánh giá expression một lần tại thời điểm cuối time range; phù hợp Stat/Gauge/Table hiện tại.
- **Range:** đánh giá theo nhiều steps trong time range; phù hợp Time series/Heatmap.
- **Both:** thực hiện cả query instant và range, có thể tăng chi phí; chỉ dùng nếu cần cả hai.

Nếu hiển thị “Current RPS” từ Instant query, giá trị vẫn là rate của **range vector** `[$__rate_interval]` tại thời điểm đó. Instant không có nghĩa chỉ sử dụng một raw counter sample.

### 23.2. Legend tránh ẩn phạm vi

Với nhiều cluster/service, legend:

```text
{{cluster}} / {{service}}
```

giúp hiểu một đường thuộc scope nào. Với panel theo instance:

```text
{{instance}} — {{device}}
```

Không dùng legend chỉ có `instance` trên hệ thống nhiều clusters có thể trùng instance label.

### 23.3. Threshold có ý nghĩa ngữ nghĩa

Ngưỡng p95 300ms nên được thể hiện nhất quán với unit: nếu query trả giây, threshold phải là `0.3`, không phải `300`.

Ngưỡng error ratio 1% tương ứng `0.01` khi query trả tỷ lệ 0–1. Tối ưu để panel có cả target line/SLO objective, giúp người xem không phải nhớ threshold.

### 23.4. Đừng cộng dồn percentiles hoặc latency

Stacked visualization hợp với các nhóm traffic **không chồng lặp**. Không stack p50 + p95 + p99 rồi xem tổng height là latency. Cũng không stack CPU host % từ các hosts khác nhau thành “cluster CPU%” nếu chưa chuẩn hóa/trọng số.

## 24. Dashboard SLO: tỷ lệ good/bad events và burn rate

Giả sử SLO của checkout: **99,9% requests thành công trong rolling 30 ngày**. Error budget ratio là:

```text
1 - 0.999 = 0.001 = 0.1%
```

### 24.1. Bad event ratio

Từ những counter cùng scope:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout"
  }[5m])
)
```

Với ratio 0.004, có 0.4% requests lỗi trong cửa sổ — cao hơn mục tiêu dài hạn 0.1%.

### 24.2. Burn rate

```promql
(
  sum(
    rate(http_requests_total{
      service="checkout",
      status=~"5.."
    }[1h])
  )
  /
  sum(
    rate(http_requests_total{
      service="checkout"
    }[1h])
  )
)
/ 0.001
```

Kết quả burn rate `4` nghĩa là nếu tỷ lệ lỗi hiện tại **duy trì liên tục**, ngân sách lỗi được tiêu thụ nhanh hơn mức cho phép trung bình **4 lần** theo định nghĩa SLO này. Không có nghĩa chính xác “còn 4 giờ trước khi hết budget” nếu chưa tính giai đoạn và remaining budget.

### 24.3. Phân biệt SLO và p95 threshold

“SLO 99,9% thành công” được tính từ good/bad events, không phải trực tiếp từ p95.

Một SLO latency “95% requests ≤300ms” có thể được đo bằng histogram bucket có `le="0.3"`:

```promql
sum(
  rate(http_request_duration_seconds_bucket{
    service="checkout",
    le="0.3"
  }[5m])
)
/
sum(
  rate(http_request_duration_seconds_count{
    service="checkout"
  }[5m])
)
```

Điều kiện quan trọng: **mọi instance cùng có bucket đúng 0.3s** và cùng scope. Không mặc định p95 estimate của histogram là chính xác tại ngưỡng khi buckets thưa.

### 24.4. Dashboard chỉ là mặt quan sát

Nếu cần **paging** theo SLO, dùng Prometheus/Grafana alerting rules có fixed windows, `for`, owner, severity, runbook và quy tắc burn rate thích hợp. Dashboard variables như `$service`, `$__rate_interval` không tự dùng được trong Prometheus rule YAML.

## 25. Context: deployment annotations và liên kết drill-down

Một biểu đồ p95 tăng lúc 10:05 có thể trùng deployment 10:03 hoặc thay đổi autoscaling 10:04.

Grafana hỗ trợ annotations/events tùy datasource/phiên bản. Bạn có thể:

- Ghi release version/tag/deployment event từ nguồn CI/CD được quản lý.
- Thể hiện đường đánh dấu thời điểm rollout trên các Time series quan trọng.
- Bấm sang logs/traces với cùng time range và labels.
- Tạo dashboard links từ service overview tới node, Pod, JVM và database.
- Đưa runbook_url vào thông tin panel hoặc liên kết dashboard.

### 25.1. Correlation không tự chứng minh causality

Nếu latency tăng ngay sau deploy, đây là giả thuyết đáng kiểm tra, nhưng vẫn cần:

- So metric trước/sau ở cùng traffic/load.
- Kiểm tra rollout có đổi route, dependencies, instrumentation không.
- So giữa instances đã/new version khi có dữ liệu tương thích.
- Xác minh với logs/traces và có thể rollback có kiểm soát.

Đừng “đọc đường chú thích rollout” rồi tự kết luận mọi thay đổi p95 là do deploy.

### 25.2. Exemplars và traces

Khi instrument histogram có exemplars và Grafana/Prometheus hỗ trợ, một điểm trên biểu đồ metric có thể chứa trace ID liên kết tới trace tiêu biểu.

Exemplar **không có nghĩa toàn bộ requests đều có trace**; nó là một sample có metadata liên kết. Kiểm tra data source, remote storage, trace backend, quyền truy cập và cấu hình sampling trước khi thiết kế trải nghiệm drill-down.

## 26. Recording rules cho các panels được truy vấn nhiều

Một dashboard có hàng trăm viewers và vài chục panels PromQL phức tạp có thể gây tải lớn lên Prometheus.

Khi nhiều dashboards cùng cần RPS và classic histogram bucket rates, có thể tính trước bằng recording rules.

Ví dụ một file rule *minh họa*:

```yaml
groups:
  - name: service-red-recordings
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by(cluster, service) (
            rate(http_requests_total[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by(cluster, service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )

      - record: service:http_duration_seconds_bucket:rate5m
        expr: |
          sum by(cluster, service, le) (
            rate(http_request_duration_seconds_bucket[5m])
          )
```

Trong Grafana:

**RPS:**

```promql
service:http_requests:rate5m{
  cluster=~"$cluster",
  service=~"$service"
}
```

**P95:**

```promql
histogram_quantile(
  0.95,
  service:http_duration_seconds_bucket:rate5m{
    cluster=~"$cluster",
    service=~"$service"
  }
)
```

### 26.1. Recording metric đã là rate — không rate lại

`service:http_requests:rate5m` chứa một **gauge-like derived rate** (requests/giây). Không viết:

```promql
rate(service:http_requests:rate5m[5m])
```

vì phép này tính tốc độ thay đổi của một tốc độ, không phải RPS.

### 26.2. Recording rule có nhịp cập nhật riêng

Nếu rule group `interval=30s`, dashboard refresh mỗi 5s có thể vẫn thấy sample cũ cho đến lần đánh giá tiếp theo.

Thời gian và cửa sổ của output `rate5m` là fixed, không tự thay đổi theo `$__rate_interval` hoặc time range Grafana.

### 26.3. Cẩn trọng nếu cần drill-down

Khi ghi `sum by(cluster,service)`, metric rate đã **bỏ** route/method/instance. Dashboard không thể tự tách các chiều này từ series đó.

Hãy ghi metrics ở mức tổng hợp **đủ dùng** hoặc giữ một panel query raw metrics cho drill-down, và đo cardinality của recording output.

### 26.4. Không tạo alert trên recording metric thiếu dữ liệu mà không hiểu độ trễ

Nếu dashboard dùng rate recording update 30s nhưng alert phụ thuộc rule ở group khác, cần kiểm tra evaluation timing, staleness và missing series. Với dependency chặt, đặt producer trước consumer trong cùng group khi phù hợp.

## 27. Tối ưu query, step và chi phí hiển thị

Một dashboard “All clusters, All routes, Last 30 days” có thể yêu cầu query trên hàng triệu series và trả quá nhiều điểm, gây timeout cả Grafana lẫn Prometheus.

### 27.1. Những nút điều khiển quan trọng

| Tham số | Ý nghĩa | Tác động |
| --- | --- | --- |
| Time range | 15m, 1h, 24h, 7d... | Tăng thời gian truy vấn và số điểm |
| Max data points | Giới hạn độ phân giải trả về theo panel | Bước query thường tăng khi panel hẹp/time range dài |
| Min step | Bước nhỏ nhất giữa các điểm trong Prometheus query | Tham gia tính `$__rate_interval` ở Grafana |
| Scrape interval | Khoảng đo dữ liệu gốc | Giới hạn độ phân giải hữu ích |
| Query type | Instant, Range, Both | Số requests và số data points |
| Variable All | Số service/route/instance được đưa vào | Có thể làm cardinality query tăng |
| Recording rules | Pre-aggregation | Giảm repeated heavy queries nhưng tăng TSDB series |

### 27.2. Query inspector là công cụ bắt buộc khi debug

Trong panel edit, mở **Query inspector** để xem:

- PromQL sau khi Grafana thay variables/macros.
- URL/response data source query, start/end/step.
- Thời gian và kích thước response.
- Có lỗi HTTP 4xx/5xx, timeout hoặc empty result không.
- Query Type là Instant/Range/Both.

Một query với `$service` hiển thị trong editor có thể đã bị thay bằng regex quá rộng. Inspector cho thấy **expression thực** gửi đến Prometheus.

### 27.3. Đừng dùng regex matcher rộng khi không cần

`{service=~".*"}` có thể match mọi service, kể cả thiếu label tùy semantics, và quét lượng lớn series. Với dashboard chỉ quan tâm một service, dùng một lựa chọn exact-match hoặc regex đã escape phù hợp.

### 27.4. Topk không chữa được mọi chi phí

`topk(5, sum by(route)(rate(...)))` chỉ giới hạn output **sau khi Prometheus đã đọc/tổng hợp raw series**. Nếu source có hàng triệu raw routes, query vẫn có thể nặng.

Sửa cardinality tại instrumentation bằng route template và bounded labels mới là hướng lâu dài.

### 27.5. Refresh không phải scrape

Refresh 5s nghĩa là Grafana gọi Prometheus mỗi 5s, không bắt Prometheus scrape exporter mỗi 5s. Nếu scrape là 30s, refresh quá nhanh chủ yếu truy vấn lại cùng nguồn dữ liệu và tăng tải.

## 28. Reliability: không biến “No data” thành màu xanh

Một dashboard quan sát dịch vụ phải phân biệt ba điều:

- **Normal:** có data hợp lệ và giá trị trong ngưỡng.
- **Problem:** có data và vượt ngưỡng.
- **Unknown:** không có data hoặc nguồn giám sát hỏng.

### 28.1. Up không có nghĩa là user-facing service healthy

```promql
up{job="checkout"}
```

Giá trị 1 chỉ nói **scrape endpoint** thành công. HTTP requests vẫn có thể trả lỗi, pool có thể saturation hoặc database down.

### 28.2. Up == 0 không bắt target biến mất khỏi discovery

Nếu một target biến mất khỏi service discovery, không còn `up` series hiện hành. Biểu thức `up==0` không tự tạo alert cho target không còn được biết tới. Muốn kiểm tra coverage cần một **inventory kỳ vọng** (Kubernetes/CMDB hoặc metric độc lập).

### 28.3. No data của p95 không phải 0ms

Nếu không có observations, p95 có thể NaN hoặc series không có. Không dùng Grafana “No value → 0” như một thông điệp “latency tốt”.

Một panel nên hiển thị “N/A / No data” hoặc một trạng thái trung lập, kèm panel “RPS” để biết liệu metric không có data vì không có traffic, không đủ samples hay scrape fail.

### 28.4. Các trường hợp thử nghiệm

| Dữ liệu | RPS | Error ratio | P95 | Hiển thị hợp lý |
| --- | --- | --- | --- | --- |
| Có traffic, lỗi thấp | >0 | Gần 0 | Có giá trị | Bình thường |
| Có traffic, lỗi cao | >0 | Cao | Có thể tăng | Cảnh báo theo chính sách |
| Không traffic, scrape vẫn up | 0 | Không xác định | Không xác định | No traffic, không tự kết luận khỏe |
| Target down | Có thể mất/stale | Không xác định | Không xác định | Monitoring/source problem |
| Target biến mất | Có thể không còn series | Không xác định | Không xác định | Coverage/inventory problem |

## 29. Lab: xây dashboard RED + USE trên môi trường thử nghiệm

Lab này giả định người học có **Prometheus, Grafana, Node Exporter và một ứng dụng HTTP đã instrument counters/histogram**. Không dùng production nếu chưa được cấp quyền. Các lệnh/cấu hình bên dưới mang tính hướng dẫn, không được worker tạo thành file ngoài cặp Markdown/YAML được giao.

### 29.1. Bước 1 — Kiểm tra nguồn trước khi mở Grafana

Với Prometheus:

```promql
up
```

```promql
http_requests_total
```

```promql
http_request_duration_seconds_bucket
```

```promql
node_cpu_seconds_total{mode="idle"}
```

Đảm bảo có samples mới, labels đúng `cluster,service` nếu query dashboard yêu cầu. Nếu tên metrics khác, ghi lại mapping từ exposition thay vì sửa bừa trong mọi panel.

### 29.2. Bước 2 — Tạo data source

Thêm Grafana Prometheus data source, chọn URL reachable, cấu hình scrape interval (ví dụ 15s), kiểm tra với `up` trong Explore.

### 29.3. Bước 3 — Tạo dashboard và variables

- Tạo `cluster` (Query/Label values).
- Tạo `service` phụ thuộc `cluster`.
- Nếu cần, tạo `namespace` và `route`.
- Với multi-value, dùng `=~"$cluster"`, `=~"$service"` trong PromQL.
- Chọn một cluster/service cụ thể để xác minh trước, chưa dùng All.

### 29.4. Bước 4 — Hàng Stat tổng quan

Tạo các panels:

1. **RPS:** `sum by(cluster,service)(rate(http_requests_total[$__rate_interval]))` với filters tương ứng.
2. **5xx ratio:** numerator 5xx/s chia denominator tổng RPS, unit Percent (0–1) nếu chưa nhân 100.
3. **p95 latency:** `histogram_quantile(0.95,sum by(cluster,service,le)(rate(..._bucket[$__rate_interval])))`, unit seconds.
4. **Scrape targets up:** `sum(up{job="checkout"})` hoặc state theo từng instance, kèm số targets kỳ vọng độc lập.

Không dùng chỉ số scrape up để thay thế availability SLO.

### 29.5. Bước 5 — Time series RED

- Lịch sử RPS.
- Lịch sử 5xx/s theo status.
- Lịch sử p50/p95/p99.
- Top 10 routes theo RPS hoặc error rate tại thời điểm hiện tại.

Giữ tất cả trên **cùng time range**; ghi đúng legend và units.

### 29.6. Bước 6 — Heatmap

Chọn một service, dùng `sum by(le)(rate(..._bucket[$__rate_interval]))`, Format Heatmap và visualization Heatmap. Kiểm tra `+Inf`, bucket schema và Grafana có chuyển cumulative buckets thành bins rời nhau.

### 29.7. Bước 7 — USE resources

Với Node Exporter:

- CPU busy% theo instance.
- Memory available GiB/%.
- Filesystem space used% theo mountpoint.
- Disk read/write throughput và read latency.
- NIC receive bytes/s, drops/errors.

Với cAdvisor nếu có:

- Container CPU cores.
- Throttled periods%.
- Container memory working set.

Không dùng label `service` trên host metrics nếu target không có nhãn đó. Trong lab một node, chọn node cụ thể; trong cluster thật cần nguồn mapping Pod→Node.

### 29.8. Bước 8 — Kiểm chứng query inspector

Với mỗi panel:

1. Chụp lại/ghi PromQL đã expand.
2. Kiểm tra số series (số service/cluster/instance) có khớp kỳ vọng.
3. So với Prometheus expression browser tại cùng timestamp/window.
4. Thu hẹp time range, đổi cluster/service để xem variables hoạt động.
5. Thử không có traffic và datasource mất kết nối trên môi trường được phép để kiểm tra No data.

### 29.9. Bước 9 — Thử một sự kiện an toàn

Trên service lab, dùng tool tải thử được phép để tạo lượng HTTP requests nhỏ, theo giới hạn lab. Theo dõi:

- RPS tăng?
- Counter reset sau restart có làm `rate` tăng đột biến không?
- p95 đổi phù hợp không?
- 5xx ratio bằng 0 hoặc N/A đúng nghĩa chưa?
- CPU tăng có cùng thời điểm không?

Không tạo tải bằng script loop vô hạn và không chạy thí nghiệm trên production nếu không có phê duyệt.

### 29.10. Bước 10 — Lưu và xuất dashboard

Đặt tên/UID rõ theo môi trường, owner, mô tả, dashboard folder và quyền truy cập. Nếu tổ chức quản lý dashboard-as-code, export/provision JSON theo đúng Grafana version/schema được dùng; tránh chỉnh tay JSON tùy tiện khi UI version có thay đổi.

## 30. Một tình huống điều tra bằng dashboard

Dữ liệu giả lập của service checkout:

| Thời điểm | RPS | 5xx ratio | p95 | Node CPU | Pod throttling | DB pending |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10:00 | 120 | 0.1% | 120ms | 42% | 2% | 0 |
| 10:05 | 180 | 0.3% | 400ms | 48% | 35% | 2 |
| 10:10 | 180 | 4% | 980ms | 55% | 42% | 25 |
| 10:15 | 170 | 8% | 1.2s | 56% | 40% | 30 |

Giả thuyết:

1. RPS tăng, cùng thời điểm Pod throttling tăng dù node CPU chưa đầy.
2. p95 tăng trước khi lỗi HTTP 5xx bùng phát.
3. DB pending tăng sau đó: có thể connection pool hoặc DB chậm khiến requests chờ.
4. Có thể nhiều nguyên nhân nối tiếp; CPU throttling không nhất thiết là nguyên nhân duy nhất.

### 30.1. Quy trình xác minh

- Lọc đúng `cluster/service`.
- Kiểm tra p95 theo `route`, có phải mọi routes hay chỉ checkout writes?
- Kiểm tra Pod CPU limit/usage và throttling theo cùng Pod.
- Kiểm tra DB pool active/max/pending, query latency và errors.
- So event rollout/deploy time nếu có.
- Xem logs/traces theo thời điểm p95 tăng.
- Sau thay đổi có kiểm soát, kiểm tra **RPS, error ratio và p95 trở lại baseline**, không chỉ CPU giảm.

Dashboard hỗ trợ **suy luận**, không thay thế bằng chứng causal từ traces/profiling hoặc thí nghiệm.

## 31. Các lỗi thiết kế và cách sửa

| Triệu chứng | Lỗi thường gặp | Cách sửa |
| --- | --- | --- |
| Panel không dữ liệu | Query sai metric/label/variable | Xem raw metric trong Explore và Query inspector |
| RPS là số rất lớn tăng mãi | Dùng raw counter `http_requests_total` | `rate` hoặc `increase` theo cửa sổ |
| RPS thỉnh thoảng trống | `rate[counter[$__interval]]` nhỏ hơn scrape interval | `$__rate_interval` và data source scrape interval đúng |
| Error ratio hiển thị 250% khi thực tế 2.5% | Nhân 100 và lại chọn Percent 0–1 | Đúng unit theo scale |
| Error ratio N/A khi toàn 200 | Numerator 5xx series chưa tồn tại | Zero-fill có điều kiện khi total series có mặt |
| No traffic hiển thị 0% lỗi, màu xanh | Mẫu số 0 hoặc metrics mất | Hiển thị N/A/unknown và panel coverage |
| p95 = 0.2ms nhưng user thấy 200ms | Metric seconds, unit gắn sai | Unit s hoặc nhân 1000 và ms |
| p95 tổng thấp/khó hiểu | Trung bình p95 instance | Gộp bucket rates theo `le` trước |
| p95 NaN | Thiếu `+Inf`, không traffic, bucket mismatch | Kiểm tra histogram raw |
| Heatmap hiển thị phần lớn màu ở bucket +Inf | Dùng cumulative counts như bins độc lập | Query Format Heatmap, kiểm tra conversion |
| Datasource kết nối thất bại từ Grafana container | Dùng localhost chỉ tới container Grafana | DNS/Service reachable từ Grafana |
| CPU node 40% nhưng Pod chậm | Bị CPU quota throttling | Xem cgroup metrics |
| RAM “90% used” nhưng không pressure | Dùng `MemTotal-MemFree` | MemAvailable/PSI/OOM |
| Disk used 30% nên kết luận disk khỏe | Nhầm space với I/O | IOPS/latency/queue/busy |
| Network throughput hiển thị sai gấp 8 | Nhầm byte/s với bit/s | Chọn unit và conversion |
| Node CPU panel rỗng khi lọc service | Node metrics không có label service | Mapping topology hoặc drill-down đúng node |
| RPS khác giữa Explore và panel | Window/step/time range khác | Query inspector, đồng bộ thời gian |
| Table nhiều nghìn rows | Group theo raw URLs/request IDs | Thiết kế bounded labels |
| Dashboard refresh 5s làm Prometheus quá tải | Query lặp quá dày và range rộng | Refresh hợp lý, recording rules, max points |
| Grafana Time series xuất topk thay đổi series liên tục | `topk` được tính mỗi step | Dùng Instant Table ranking |
| Alert không theo ngưỡng panel | Dashboard variable và alert rule khác window/filters | Định nghĩa SLI/rule nhất quán, test |
| Không thấy một replica đã mất | Chỉ có `up==0`, target đã rời SD | Inventory coverage và target API |
| Graph mượt bất thường khi zoom dài | `$__rate_interval` tăng theo step | Cố định SLO window nếu cần so sự cố ngắn |

## 32. Checklist nghiệm thu dashboard cho sản xuất

- [ ] Data source có URL/TLS/auth đúng, query tới đúng tenant/cluster.
- [ ] Tên metrics và labels đã xác minh bằng exposition/Explore.
- [ ] Scope service/cluster/namespace của RPS, 5xx và histogram giống nhau.
- [ ] Counters dùng `rate`/`increase` đúng ý nghĩa; gauge không bị `rate` bừa.
- [ ] Grafana Scrape interval và query Min step phù hợp actual scrape.
- [ ] `$__rate_interval` được dùng đúng nơi; recording rules dùng cửa sổ cố định.
- [ ] Multi/All variables dùng `=~` và escaping an toàn.
- [ ] Các label selectors không âm thầm loại hết metrics của một cluster.
- [ ] Error ratio dùng denominator đúng; không zero-fill trường hợp mất giám sát.
- [ ] Percent unit tương ứng scale 0–1 hoặc 0–100.
- [ ] Latency unit s/ms chính xác; không trung bình p95 của replicas.
- [ ] Classic histogram query giữ `le`; `+Inf` và bucket schema tương thích.
- [ ] Heatmap chuyển cumulative buckets thành các khoảng rời nhau.
- [ ] Node metrics và Pod metrics không bị trộn sai phạm vi hoặc bị đếm lặp.
- [ ] CPU host% khác CPU throttling/limit của container.
- [ ] MemAvailable và memory pressure được diễn giải đúng.
- [ ] Disk space và disk latency được hiển thị riêng.
- [ ] Network có đúng đơn vị bytes/s hoặc bits/s.
- [ ] Dashboard có RPS, 5xx/s, error ratio, p50/p95/p99, resource health.
- [ ] Có kiểm tra No data/No traffic/scrape down, không tô xanh mặc định.
- [ ] Query inspector cho số series/step/time range hợp lý.
- [ ] Top-N và variables không sinh hàng triệu series.
- [ ] Refresh interval phù hợp và không tạo quá tải query.
- [ ] Có owner, mô tả phạm vi, SLO target, runbook/dashboard links.
- [ ] Có kiểm tra trên nhiều time ranges và một tình huống tải/incident lab.
- [ ] Dashboard có versioning, review và rollback theo quy trình.

## 33. Câu hỏi thực hành và tự đánh giá

**Câu 1.** Một metric `http_requests_total` tăng từ 10000 lên 10500 trong 5 phút. Dashboard cần thể hiện RPS: dùng raw counter hay `rate`?

*Đáp án:* Dùng `rate(http_requests_total[5m])`; trung bình tăng 500/300 ≈ **1,67 requests/s** nếu không có reset và các samples đầy đủ. Raw counter 10500 không phải RPS.

**Câu 2.** Error numerator là 3 RPS, total 100 RPS. Error ratio và unit?

*Đáp án:* `3/100=0.03`, tương đương **3%**. Chọn Percent (0–1) nếu query trả 0.03, hoặc nhân 100 và dùng Percent (0–100).

**Câu 3.** Vì sao chọn nhiều services trong variable cần `=~"$service"`?

*Đáp án:* Grafana multi/All thường expand thành regex như `checkout|billing`; `=` đòi một chuỗi exact.

**Câu 4.** `$__interval=10s`, actual scrape=30s; có nên dùng `rate(x[$__interval])`?

*Đáp án:* Không. Cửa sổ thường không đủ hai raw samples. Cấu hình data source scrape interval đúng và dùng `$__rate_interval`.

**Câu 5.** `$__rate_interval` có thể đặt trực tiếp vào `prometheus.rules.yml` không?

*Đáp án:* Không. Đây là Grafana macro, không phải cú pháp PromQL server. Dùng `[5m]` hoặc cửa sổ cụ thể trong rules.

**Câu 6.** Một service 100% HTTP 200 nhưng 5xx ratio panel trả No data. Có phải service đang lỗi?

*Đáp án:* Chưa chắc. Exporter có thể chưa tạo 5xx counter series; cần kiểm tra denominator, dùng zero-fill có điều kiện và kiểm tra scrape health.

**Câu 7.** Không có requests trong 5 phút, p95 báo N/A. Có nên chuyển thành 0ms?

*Đáp án:* Không. Khi không có observations, quantile không xác định. Hiển thị No data/No traffic.

**Câu 8.** Có ba instances, mỗi instance p95 lần lượt 50/100/900ms. P95 service có phải trung bình ba số?

*Đáp án:* Không. Phải tổng hợp phân phối/histogram bucket rates trước rồi tính quantile chung.

**Câu 9.** Vì sao classic histogram phải giữ `le`?

*Đáp án:* `le` là ranh giới bucket cumulative. Bỏ nó trước `histogram_quantile` làm mất cấu trúc phân phối.

**Câu 10.** Với native histogram có cần `le` không?

*Đáp án:* Không; native histogram chứa bucket structure trong sample type khác. Phải xác minh nguồn dữ liệu đúng native trước khi dùng công thức.

**Câu 11.** Node CPU busy 35% nhưng throttled periods 40%. Điều gì có thể đúng?

*Đáp án:* Container bị giới hạn CPU quota dù node còn headroom; cần xem CPU limit và p95/queue.

**Câu 12.** Disk capacity còn 50% nhưng read latency tăng 80ms. Có thể loại disk I/O khỏi giả thuyết?

*Đáp án:* Không. Space và I/O performance khác nhau; xem IOPS, queue, busy, backing volume và workload.

**Câu 13.** Dashboard đang hiển thị 400 Mbps nhưng query lấy `rate(node_network_receive_bytes_total)` không nhân 8. Vấn đề?

*Đáp án:* Query trả bytes/s, còn Mbps là bits/s. Cần nhân 8 hoặc chọn unit bytes/s.

**Câu 14.** Grafana Save & test data source PASS nhưng checkout RPS trống. Nên làm gì?

*Đáp án:* Explore `up`, kiểm tra `http_requests_total`/nhãn/target relabel/metric relabel, datasource scope và Query inspector.

**Câu 15.** Chỉ số `up==1` đủ để kết luận availability SLO của HTTP service đạt không?

*Đáp án:* Không. Nó chỉ xác nhận scrape exporter, không phản ánh HTTP success ratio hoặc latency.

**Câu 16.** Vì sao không đặt refresh=1s khi scrape interval=30s?

*Đáp án:* Grafana chủ yếu query lại samples cũ, gây tải mà không tạo raw samples mới.

**Câu 17.** Cách tính latency SLO “95% requests ≤300ms” từ classic histogram?

*Đáp án:* Khi có bucket `le="0.3"` đồng nhất giữa instances, dùng tổng rate bucket 0.3 chia tổng rate `_count` trong cùng scope/window.

**Câu 18.** Có nên dùng `topk(5,...)` để chữa metric label raw URL có hàng triệu giá trị?

*Đáp án:* Không. Topk giới hạn output sau khi backend xử lý tập dữ liệu, không khắc phục cardinality đầu vào.

**Câu 19.** Vì sao có thể thấy RPS trên Grafana khác khi mở Explore với cùng expression?

*Đáp án:* Khác time range, evaluation timestamp, step, `$__rate_interval`, data source, biến/labels hoặc loại Instant/Range. Dùng Query inspector để so.

**Câu 20.** Một dashboard RED+USE đạt mục tiêu khi nào?

*Đáp án:* Khi người trực xác định được phạm vi/tác động của lỗi, phát hiện dữ liệu thiếu, khoanh vùng tài nguyên nghi nghẽn và có đường xác minh/logs/traces/runbook, không chỉ khi panel đẹp.

## 34. Tổng kết và nguồn học tiếp

- **RED** cho thấy tác động người dùng bằng lưu lượng, errors và latency; **USE** giúp kiểm tra utilization/saturation/errors của những tài nguyên liên quan.
- Cấu hình đúng **Grafana Prometheus data source**, Scrape interval và scope labels là nền tảng. Grafana không thay thế scrape, service discovery hay instrumentation.
- **Counter dùng `rate`/`increase`; gauge dùng giá trị hiện tại hoặc hàm range phù hợp.** Đừng lấy raw request counter làm RPS.
- Khi dùng Multi-value hoặc All variables, cần `=~` với interpolation phù hợp, tránh lọc sai hoặc query quá rộng.
- **`$__rate_interval` của Grafana** được tính từ step và scrape interval; không nhầm với `$__interval` và không đặt Grafana macro trong Prometheus rules.
- Error ratio phải có **numerator/denominator cùng scope**, unit phần trăm đúng và chính sách rõ cho no-traffic/no-data.
- P95 classic histogram dùng `rate(..._bucket) → sum by(...,le) → histogram_quantile`. Không trung bình p95 per-instance; native histogram có query khác.
- Heatmap hiển thị phân phối qua thời gian; classic histogram có buckets **tích lũy**, phải chuyển thành non-cumulative bins khi render.
- CPU host busy, container quota throttling, MemAvailable, disk capacity, disk I/O latency và network drops là những khía cạnh khác nhau, cần panels/units đúng.
- Một panel **không có dữ liệu** không tương đương giá trị 0 hoặc hệ thống khỏe. Kiểm tra `up`, discovery coverage và Query inspector.
- Recording rules và dashboard variables giúp tái sử dụng/tối ưu query, nhưng có cadence, labels và cardinality cần kiểm soát.
- Dashboard production cần SLO targets, owner, links đến logs/traces/runbook, QA với synthetic/incident scenarios và versioning.

### Tài liệu tham khảo

- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): tính năng datasource và cách kết nối PromQL.
- [Grafana — Configure the Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): URL, scrape interval, timeout, auth và performance.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Code/Builder, Instant/Range/Both, Format Heatmap, Min step, Query inspector.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): Label values, Multi/All, `$__rate_interval` và chaining.
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): lỗi kết nối, query không có dữ liệu, sai scrape interval.
- [Grafana — Heatmap](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/heatmap/): cấu hình phân phối theo thời gian.
- [Grafana — Introduction to histograms and heatmaps](https://grafana.com/docs/grafana/latest/fundamentals/intro-histograms/): pre-bucketed histograms và heatmap interpretation.
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): tạo/chỉnh query variables, refresh và quyền.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, range functions.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`, `on`, vector matching, set operators.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): phép tổng hợp bucket classic và những giới hạn của quantiles.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job`/`instance`, `up`, scrape.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): quy tắc ghi và group evaluation.
- [Brendan Gregg — USE Method](https://www.brendangregg.com/usemethod.html): phân tích utilization, saturation và errors.
