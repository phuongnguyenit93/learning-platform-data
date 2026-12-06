# Viết bộ truy vấn từ selector đến tổng hợp và ghép thêm nhãn ngữ cảnh

## 1. Đề bài dự án: từ câu hỏi kinh doanh đến PromQL có kiểm chứng

Bạn phụ trách quan sát một nền tảng bán hàng sử dụng **Prometheus** để scrape ứng dụng và **kube-state-metrics** để lấy ngữ cảnh Kubernetes. Người vận hành muốn biết tốc độ request, tỷ lệ lỗi, độ trễ p95 của hai dịch vụ; nhóm nào chịu trách nhiệm và Pod chạy ở node/availability zone nào khi sự cố xảy ra.

Các metrics nghiệp vụ ban đầu chỉ có `namespace`, `service`, `pod`, `route` và `status`. Metrics metadata từ Kubernetes lại chứa `node`, `label_team` và `label_topology_kubernetes_io_zone`. Nhiệm vụ không đơn thuần là viết một query ngắn: bạn phải thiết kế **một bộ truy vấn có các tầng có thể thử nghiệm**, đảm bảo không đếm đôi, không làm mất dữ liệu khi metadata vắng và không sinh lỗi many-to-many.

Đây là bài **Thực hành tổng hợp** trong module **OBSERVABILITY_METRICS_PROMETHEUS**, liên hệ việc scrape, discovery/relabeling, nhãn, PromQL, recording/alerting rules, TSDB, Grafana và chi phí cardinality. Chủ đề chính xác: **Viết bộ truy vấn từ selector đến tổng hợp và ghép thêm nhãn ngữ cảnh**.

### 1.1. Mục tiêu đầu ra

Học viên phải xây được:

1. Selector nhận đúng series của môi trường production, không match nhầm namespace/staging.
2. Query request rate theo `namespace/service/pod` và theo `service/status`.
3. Tổng hợp traffic, error rate và error ratio bảo toàn nhãn phân nhóm.
4. Query p95 latency từ **classic histogram** (khi có buckets) và giải thích trường hợp không đủ mẫu.
5. Query ghép `node` từ `kube_pod_info` bằng `on(namespace,pod) group_left(node)`.
6. Query ghép `team` từ `kube_pod_labels`, chuẩn hóa tên nhãn bằng `label_replace` khi cần.
7. Query mở rộng sang `zone` từ `kube_node_labels` và tổng hợp theo team/zone.
8. Bộ truy vấn kiểm tra RHS uniqueness, metadata missing, label conflicts và series/cardinality budget.
9. Recording rules để dùng lại trong Grafana/alerting mà không query lặp joins nặng.
10. Unit tests với fixture hữu hạn và kết quả số đã biết; cùng checklist hoạt động trên hệ thống thật.

### 1.2. Tại sao không nhảy thẳng vào một query dài?

Một PromQL expression trả vector rỗng có thể do sai selector, thiếu sample trong cửa sổ, lỗi vector matching, thiếu metadata hoặc không có traffic. Nếu viết sẵn một query nhiều tầng, rất khó phân biệt.

Quy trình của dự án là:

~~~mermaid
flowchart LR
    A["Xác minh data contracts"] --> B["Selector / khám phá labels"]
    B --> C["rate / increase theo series"]
    C --> D["sum by: traffic và errors"]
    D --> E["Vector matching với metadata"]
    E --> F["Team/node/zone aggregations"]
    F --> G["Recording rules"]
    G --> H["promtool tests"]
    H --> I["Grafana panels / alerting"]
    I --> J["Reconcile và chi phí query"]
~~~

**Nguyên tắc:** mỗi bước có một bất biến (invariant) và một truy vấn xác minh độc lập. Không dùng `or vector(0)` để che tập dữ liệu rỗng khi contract yêu cầu series thực.

## 2. Bối cảnh môi trường và tập dữ liệu có thể tính tay

### 2.1. Topology của bài lab

Giả định một cụm Kubernetes `cluster="retail-east"`, namespace `shop-prod`. Hai dịch vụ và ba Pods:

| Pod | Namespace | Service | Node | Team | Zone |
| --- | --- | --- | --- | --- | --- |
| `checkout-a` | `shop-prod` | `checkout` | `node-east` | `commerce` | `zone-a` |
| `checkout-b` | `shop-prod` | `checkout` | `node-west` | `commerce` | `zone-b` |
| `payment-a` | `shop-prod` | `payment` | `node-east` | `billing` | `zone-a` |

Tên Pods ngắn chỉ là fixture để dễ đọc; trong triển khai thật có thể là tên Deployment hash/suffix dài. Các nhãn `team/zone` đến từ Kubernetes metadata, không có sẵn trên mọi application time series. Dữ liệu có thể được mô phỏng bằng `promtool test rules`; không cần sửa manifest production.

### 2.2. Metrics và ý nghĩa

Ứng dụng giả định xuất Counter:

~~~promql
demo_http_requests_total{
  namespace="shop-prod",
  service="checkout",
  pod="checkout-a",
  route="/checkout",
  status="200"
}
~~~

Tên `demo_http_requests_total` là **metric giả lập trong bài**, không phải built-in. Với Java/Spring Boot, HTTP metrics thực tế có thể là `http_server_requests_seconds_count` và nhãn `uri/status/method`; trước khi dùng trong môi trường thật phải đọc exporter output và đổi tên/labels phù hợp.

Kubernetes cung cấp các info gauges:

~~~promql
kube_pod_info{namespace="shop-prod",pod="checkout-a",node="node-east"}
~~~

~~~promql
kube_pod_labels{namespace="shop-prod",pod="checkout-a",label_team="commerce"}
~~~

~~~promql
kube_node_labels{node="node-east",label_topology_kubernetes_io_zone="zone-a"}
~~~

Các gauges thường có **giá trị 1** và nhiều nhãn bổ sung (UID, IP, kubelet metadata...). Cần kiểm tra metric/label có tồn tại trong phiên bản kube-state-metrics và `--metric-labels-allowlist` cho nhãn Pod/Node được phép xuất. `kube_pod_info` có `node`; `kube_pod_labels` có dạng nhãn `label_*` theo allowlist, **không mặc nhiên có label_team**.

### 2.3. Traffic trong 10 phút ổn định

Giả định các counters tăng đều mỗi phút, không có restart, không có scrape thiếu:

| Pod | 2xx mỗi phút | 5xx mỗi phút | Tổng mỗi phút | Tổng request/s | 5xx/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| checkout-a | 60 | 6 | 66 | 1,10 | 0,10 |
| checkout-b | 120 | 12 | 132 | 2,20 | 0,20 |
| payment-a | 30 | 3 | 33 | 0,55 | 0,05 |
| **Cộng** | **210** | **21** | **231** | **3,85** | **0,35** |

Tính tay theo dịch vụ:

- `checkout`: `(60+120+6+12)/60 = 3,30 requests/s`, `(6+12)/60 = 0,30 errors/s`, error ratio `18/198 ≈ 9,0909%`.
- `payment`: `(30+3)/60 = 0,55 requests/s`, `3/60 = 0,05 errors/s`, error ratio `3/33 ≈ 9,0909%`.
- Theo `team`: commerce = 3,30 requests/s, billing = 0,55 requests/s.
- Theo `zone`: zone-a = 1,10 + 0,55 = **1,65 requests/s**, zone-b = **2,20 requests/s**.

Số liệu cố định giúp phát hiện double counting. Nếu query trả checkout=6,60/s, nghi đã nhân đôi series khi scrape HA hoặc join metadata nhiều lần; nếu chỉ còn 1,10/s, nghi `checkout-b` bị mất do selector hay metadata RHS.

### 2.4. Từ dữ liệu mẫu sang production

Trong production, Counters có thể reset khi Pod restart, dữ liệu có thể stale, scrape interval khác nhau, traffic không đều và các Pods autoscale. Các con số ở trên chỉ là **oracle cho fixture**; không áp số cố định vào dashboards thật.

Nhãn `namespace`/`pod` trên metrics ứng dụng phải có thật: đôi khi được gắn qua scrape target relabeling, không tự có trong exporter. Nhãn `service` có thể do application hoặc relabeling; cần xác minh va chạm với nhãn do Prometheus tự áp hoặc external labels. Đừng giả định metrics từ cùng một Pod luôn có schema nhãn giống `kube_pod_info`.

## 3. Giai đoạn 0 — Khảo sát dữ liệu và xác định hợp đồng nhãn

### 3.1. Bốn câu hỏi trước khi viết PromQL

**Thứ nhất:** Query ở đâu? Prometheus local, Thanos/Mimir hoặc datasource Grafana có thể hiển thị cùng tên metric nhưng khác tenant, labels và HA dedup.

**Thứ hai:** Các labels định danh chính xác là gì? Ví dụ `namespace, pod` đủ để định danh Pod trong một cluster, nhưng **không đủ** nếu backend chứa nhiều clusters và Pods cùng tên. Khi đó thêm `cluster` vào hai bên join.

**Thứ ba:** Series có tên và loại đúng không? `demo_http_requests_total` là Counter, còn `kube_pod_info/kube_pod_labels` là info Gauges. Không áp `rate()` lên metadata Gauges.

**Thứ tư:** Có đủ dữ liệu lịch sử cho `rate(...[5m])`? Ít nhất hai samples phù hợp trong range window. Query instant tại thời điểm vừa bắt đầu lab có thể trả vector rỗng dù exporter hoạt động.

### 3.2. Khám phá metric và labels có giới hạn

~~~promql
demo_http_requests_total{namespace="shop-prod"}
~~~

~~~promql
count by(namespace,service,pod,status) (
  demo_http_requests_total{namespace="shop-prod"}
)
~~~

~~~promql
count by(namespace,pod,node) (
  kube_pod_info{namespace="shop-prod"}
)
~~~

~~~promql
count by(namespace,pod,label_team) (
  kube_pod_labels{namespace="shop-prod",label_team!=""}
)
~~~

Chạy từng truy vấn trong Prometheus expression browser/Grafana Explore với một khoảng dữ liệu ngắn. Không bắt đầu bằng `{__name__=~".+"}` trên toàn TSDB lúc hệ thống tải nặng; query wildcard như vậy có thể gây query memory/CPU cao.

### 3.3. Kiểm tra scrape trước query nghiệp vụ

~~~promql
up{job=~".*checkout.*"}
~~~

Tên `job` chỉ minh họa, phải lấy từ Targets/Service Discovery API của đúng backend. `up=1` chứng minh target scrape thành công, **không** chứng minh metric nghiệp vụ tồn tại. `up=0` khác series `up` vắng vì target không được discovery hoặc stale.

~~~promql
scrape_samples_scraped{job=~".*checkout.*"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job=~".*checkout.*"}
~~~

Nếu exporter có metric nhưng Prometheus không có, xem `metric_relabel_configs`/target labels. Không copy nhãn `service="checkout"` từ app metric sang selector `up` khi nó chưa được target relabeling áp.

### 3.4. Chọn scope cluster trước khi join

Ví dụ nơi chứa nhiều cluster:

~~~promql
demo_http_requests_total{
  cluster="retail-east",
  namespace="shop-prod"
}
~~~

Và RHS:

~~~promql
kube_pod_info{
  cluster="retail-east",
  namespace="shop-prod"
}
~~~

Khi cả hai có `cluster`, luôn cân nhắc `on(cluster,namespace,pod)`; không join theo `pod` đơn độc. Nếu app metric không có cluster nhưng KSM có, phải sửa instrumentation/scrape labels hoặc kiến trúc scrape, **không** giả `cluster="retail-east"` cho mọi source không kiểm chứng.

## 4. Giai đoạn 1 — Lọc series từ selector, không đếm sai

### 4.1. Bốn kiểu matcher

| Matcher | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `=` | `namespace="shop-prod"` | Khớp chính xác |
| `!=` | `status!="200"` | Khác giá trị; có thể khớp cả label vắng |
| `=~` | `status=~"5.."` | Regex RE2 khớp chuỗi |
| `!~` | `route!~"/internal/.*"` | Không khớp regex; có thể gồm label vắng |

Regex của label matchers được Prometheus **neo toàn chuỗi**. Mẫu `5..` khớp các mã ba ký tự bắt đầu bằng 5, như 500/502/503; pattern `checkout|payment` chọn đúng hai dịch vụ.

### 4.2. Từ một metric family đến tập cần phân tích

~~~promql
demo_http_requests_total{namespace="shop-prod"}
~~~

Đây là **Counter tích lũy**, không phải requests/s. Mỗi tổ hợp khác nhau của `pod,route,status` là một time series.

~~~promql
demo_http_requests_total{
  namespace="shop-prod",
  service="checkout",
  status=~"5.."
}
~~~

Trong fixture chỉ còn hai series 5xx của checkout-a và checkout-b. Không thêm `status!="200"` rồi gọi là "5xx" vì 3xx/4xx và label không có có thể bị tính nhầm.

### 4.3. Hạn chế query scope và kiểm tra nhãn bắt buộc

~~~promql
count by(namespace,service,pod,status) (
  demo_http_requests_total{namespace="shop-prod"}
)
~~~

Query trả số time series theo labels, **không** trả request count. Nếu thiếu nhãn `service` hoặc `pod` cần điều tra instrumentation/target relabeling.

Một query global:

~~~promql
demo_http_requests_total{service="checkout"}
~~~

có thể match cả staging/production hoặc nhiều clusters. Khi backend query toàn cầu, bổ sung `cluster` ở hai bên và giữ trong `by/on`.

### 4.4. Labels vắng không đồng nghĩa bằng 0

Mẫu `label_team=~".*"` có thể match cả series không có `label_team`. Để yêu cầu nhãn metadata thực sự không rỗng:

~~~promql
kube_pod_labels{
  namespace="shop-prod",
  label_team!=""
}
~~~

Nếu vẫn không có data, xem kube-state-metrics allowlist và target scrape. Không tự thêm nhãn `team="unknown"` trước khi đo tỷ lệ metadata thiếu.

## 5. Giai đoạn 2 — rate/increase trước khi aggregate

### 5.1. Sai: sum Counter raw

~~~promql
sum by(namespace,service) (
  demo_http_requests_total{namespace="shop-prod"}
)
~~~

Counter của mỗi Pod bắt đầu từ 0 tại những thời điểm khác nhau và reset khi Pod restart. Tổng Counter **không phải throughput**; restart có thể làm tổng tụt đột ngột.

### 5.2. Đúng: rate() từng series, rồi sum()

~~~promql
sum by(namespace,service,pod) (
  rate(
    demo_http_requests_total{namespace="shop-prod"}[5m]
  )
)
~~~

Kỳ vọng per Pod:

| pod | requests/s |
| --- | ---: |
| checkout-a | 1,10 |
| checkout-b | 2,20 |
| payment-a | 0,55 |

Dùng `rate()` **trước** `sum()` để phát hiện counter resets trên từng series. Nếu tổng hợp Counter raw trước, một Pod reset có thể bị traffic của Pod khác che.

### 5.3. Error throughput theo Pod

~~~promql
sum by(namespace,service,pod) (
  rate(
    demo_http_requests_total{
      namespace="shop-prod",
      status=~"5.."
    }[5m]
  )
)
~~~

Kỳ vọng: checkout-a = 0,10 lỗi/s, checkout-b = 0,20 lỗi/s, payment-a = 0,05 lỗi/s. Đây là lỗi/giây, không phải lỗi phần trăm.

### 5.4. increase() trên cửa sổ thời gian

~~~promql
sum by(namespace,service) (
  increase(
    demo_http_requests_total{
      namespace="shop-prod"
    }[5m]
  )
)
~~~

Với fixture đều và scrape mỗi phút: checkout = `3,30 × 300 = 990` requests/5 phút, payment = `0,55 × 300 = 165`. Trong hệ thực, `increase` extrapolate theo timestamps nên kết quả có thể không nguyên và không đúng tuyệt đối ground-truth request count. Test ứng dụng có thể so snapshot delta; test PromQL cần tolerance có cơ sở.

### 5.5. rate và irate phù hợp việc khác nhau

~~~promql
rate(demo_http_requests_total{namespace="shop-prod"}[5m])
~~~

~~~promql
irate(demo_http_requests_total{namespace="shop-prod"}[5m])
~~~

`rate` dùng các samples trong cửa sổ, ổn định hơn cho dashboard/alerts. `irate` chủ yếu lấy hai samples gần nhất nên có thể thấy burst nhưng nhiễu hơn; không dùng làm điều kiện alert ổn định mặc định. Cả hai cần ít nhất hai samples trong window.

### 5.6. Counter reset và series stale

~~~promql
sum by(namespace,service,pod) (
  resets(
    demo_http_requests_total{namespace="shop-prod"}[30m]
  )
)
~~~

Không coi reset sau rollout là dữ liệu âm. Khi Pod biến mất khỏi discovery, series của nó có thể stale và không còn trong query instant; `rate()` không tự tạo 0 cho Pod đã mất.

## 6. Giai đoạn 3 — sum by, without, topk và error ratio

### 6.1. Tốc độ traffic theo service

~~~promql
sum by(namespace,service) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

Fixture: checkout = **3,30/s**, payment = **0,55/s**. Query có một output series trên mỗi `namespace/service`, nếu các input series cần thiết có đủ samples.

### 6.2. Tổng hợp theo status/route

~~~promql
sum by(namespace,service,status) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

~~~promql
sum by(namespace,service,route) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

Những breakdown này chỉ đáng tin khi nhãn `route` là route template như `/orders/{id}`, không chứa order ID/request ID ngẫu nhiên.

### 6.3. Vì sao by thường dễ audit hơn without?

~~~promql
sum without(pod,instance,route,status,job) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

Nếu có nhãn mới `container,endpoint,version`, biểu thức `without` có thể vô tình giữ chúng và tạo nhiều series theo service. Trong bộ query với output contract cố định, ưu tiên:

~~~promql
sum by(namespace,service) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

Với backend nhiều clusters, dùng `by(cluster,namespace,service)` để tránh trộn chúng.

### 6.4. Top 2 Pods theo requests/s

~~~promql
topk(
  2,
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
~~~

Expected: checkout-b 2,20/s, checkout-a 1,10/s. `topk(2, ...)` là top trên tập đang chọn, **không phải top hai mỗi namespace**. Muốn top theo từng namespace, dùng:

~~~promql
topk by(namespace) (
  2,
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total[5m])
  )
)
~~~

Output có thể thay đổi membership theo thời gian trên range query.

### 6.5. count không phải sum

~~~promql
count by(namespace,service) (
  demo_http_requests_total{namespace="shop-prod"}
)
~~~

Nếu mỗi Pod có hai status series, checkout = **4 series**, payment = **2 series**. Đừng báo "4 requests". Đếm Pods có rate dữ liệu bằng cách `count` sau khi đã nhóm theo `pod`:

~~~promql
count by(namespace,service) (
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
~~~

Pod không có mẫu đủ cho `rate` sẽ không được tính; điều này khác inventory Pods từ Kubernetes.

### 6.6. Error ratio theo service

~~~promql
sum by(namespace,service) (
  rate(
    demo_http_requests_total{
      namespace="shop-prod",
      status=~"5.."
    }[5m]
  )
)
/
on(namespace,service)
sum by(namespace,service) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

Kết quả cả hai service khoảng **0,090909** (ratio 0–1), tức **9,09%** khi nhân 100. Grafana có unit `percentunit` cho 0–1, hoặc `percent` nếu expression đã nhân 100; không áp cả hai để không hiển thị 909%.

**Thận trọng:** nếu không có một 5xx series nào, tử số có thể là vector rỗng → error ratio cũng rỗng, chứ không tự là 0. Nếu denominator=0, tỷ lệ không được coi là 0% hợp lệ. Cần đặt policy rõ ràng cho *no traffic* và *missing error counter*.

### 6.7. Fill zero có điều kiện, không che no-traffic

Một cách muốn 0 khi **có traffic nhưng chưa có series lỗi** là viết dưới dạng recording rules:

~~~promql
(
  (
    sum by(namespace,service) (
      rate(demo_http_requests_total{
        namespace="shop-prod",status=~"5.."
      }[5m])
    )
    /
    on(namespace,service)
    sum by(namespace,service) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    )
  )
  and on(namespace,service)
  (
    sum by(namespace,service) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    ) > 0
  )
)
or on(namespace,service)
(
  0 *
  (
    sum by(namespace,service) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    ) > 0
  )
)
~~~

Bản chất:

- LHS là ratio khi cả tử/mẫu có data và mẫu lớn hơn 0.
- RHS cho ra **0** chỉ với services mà rate tổng dương, nếu thiếu 5xx series.
- Không có traffic hoặc thiếu toàn bộ metric → **No data**; không biến mất giám sát thành 0%.

Đây là query nâng cao dài, có thể cần recording rule để tránh tính denominator ba lần. Với dashboard production, ghi rõ ngưỡng request volume tối thiểu trước khi đánh giá SLO error ratio; ở traffic thấp một request lỗi có thể làm ratio rất nhiễu.

## 7. Giai đoạn 4 — Latency: histogram p95 không phải trung bình các p95

### 7.1. Hợp đồng metric duration

Nếu ứng dụng có **classic histogram**:

~~~promql
demo_http_request_duration_seconds_bucket{
  namespace="shop-prod",
  service="checkout",
  pod="checkout-a",
  route="/checkout",
  le="0.5"
}
~~~

mỗi bucket Counter đếm **tích lũy** observations không vượt quá boundary `le`. Histogram có thêm `_sum` và `_count`; chúng không tự tồn tại nếu instrumentation chỉ xuất Summary hoặc chưa bật histogram buckets.

### 7.2. p95 theo service

~~~promql
histogram_quantile(
  0.95,
  sum by(namespace,service,le) (
    rate(
      demo_http_request_duration_seconds_bucket{
        namespace="shop-prod"
      }[5m]
    )
  )
)
~~~

Đúng thứ tự: `rate(_bucket[5m])` → `sum by(namespace,service,le)` → `histogram_quantile(0.95,...)`. Nếu bỏ `le` khỏi aggregation của classic histograms, hàm không thể tái dựng phân phối. Giá trị trả là **giây** nếu metric đặt đơn vị seconds.

### 7.3. Sai: trung bình p95 của các Pods

Không làm:

~~~promql
avg by(namespace,service) (
  histogram_quantile(
    0.95,
    rate(
      demo_http_request_duration_seconds_bucket{
        namespace="shop-prod"
      }[5m]
    )
  )
)
~~~

Hàm quantile trên nhiều histogram per Pod có thể ước lượng p95 riêng, nhưng **lấy trung bình các p95 không bằng p95 của request toàn dịch vụ**; Pod nhiều traffic và Pod ít traffic bị coi như nhau. Muốn p95 toàn service, gom bucket rates trước như mục 7.2.

### 7.4. Mean latency khác p95

~~~promql
sum by(namespace,service) (
  rate(
    demo_http_request_duration_seconds_sum{
      namespace="shop-prod"
    }[5m]
  )
)
/
sum by(namespace,service) (
  rate(
    demo_http_request_duration_seconds_count{
      namespace="shop-prod"
    }[5m]
  )
)
~~~

Đây là mean seconds/request nếu Count >0, không phải p95. Cần policy No data nếu thiếu histogram/zero observations.

### 7.5. Native histograms và summary

Với native histogram, `histogram_quantile` có thể nhận histogram samples trực tiếp qua `rate(native_histogram[...])`, không dùng `le` classic buckets khi input thực là native format. Với Summary có quantile labels, không aggregate các quantiles trực tiếp giữa Pods. Bài tập này dùng **classic histogram** để dạy bước bảo toàn `le` khi aggregate và khi join context.

## 8. Giai đoạn 5 — Ghép nhãn node từ kube_pod_info

### 8.1. Bài toán vector matching có hình thức nào?

Sau mục 5.2, phía trái có **một rate series mỗi Pod**:

~~~text
{namespace="shop-prod",pod="checkout-a",service="checkout"} 1.10
{namespace="shop-prod",pod="checkout-b",service="checkout"} 2.20
{namespace="shop-prod",pod="payment-a",service="payment"} 0.55
~~~

Phía phải:

~~~text
kube_pod_info{namespace="shop-prod",pod="checkout-a",node="node-east",uid="..."} 1
kube_pod_info{namespace="shop-prod",pod="checkout-b",node="node-west",uid="..."} 1
kube_pod_info{namespace="shop-prod",pod="payment-a",node="node-east",uid="..."} 1
~~~

Ta muốn **giữ số** ở trái và thêm nhãn `node` từ phải. Info gauge là 1, nên phép nhân `*` giữ giá trị nếu metadata đúng.

### 8.2. Giữ dimension Pod trước khi join

~~~promql
sum by(namespace,service,pod) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

Nếu tổng hợp quá sớm:

~~~promql
sum by(namespace,service) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

thì `pod` đã bị loại. Khi đó không thể ghép `kube_pod_info` theo Pod một cách an toàn bằng PromQL; cần thiết kế lại query để giữ đúng join key.

### 8.3. Kiểm tra phía metadata có unique key

~~~promql
count by(namespace,pod) (
  kube_pod_info{namespace="shop-prod"}
)
~~~

Kỳ vọng mỗi `namespace,pod` có đúng **một** series, nhưng HA kube-state-metrics scraping, stale labels, đổi node/UID hoặc cluster trùng có thể tạo nhiều. Có thể gộp các series metadata trùng **cùng mapping**:

~~~promql
max by(namespace,pod,node) (
  kube_pod_info{namespace="shop-prod"}
)
~~~

**Quan trọng:** nếu một Pod đồng thời có **hai nhãn node khác nhau**, expression trên vẫn cho hai series trên cùng `namespace,pod`; `group_left` sẽ báo lỗi RHS duplicate. Không “chữa” bằng `max by(namespace,pod)` vì sẽ làm mất nhãn `node` cần ghép.

Sau khi dedupe các mapping trùng, kiểm tra:

~~~promql
count by(namespace,pod) (
  max by(namespace,pod,node) (
    kube_pod_info{namespace="shop-prod"}
  )
) > 1
~~~

Kết quả phải rỗng để RHS unique theo key. Nếu có series, điều tra Pod reuse, stale metadata, multi-cluster label và exporters duplicated; không bỏ qua lỗi.

### 8.4. Công thức enrich node

~~~promql
(
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
*
on(namespace,pod) group_left(node)
(
  max by(namespace,pod,node) (
    kube_pod_info{namespace="shop-prod"}
  )
)
~~~

Đọc từng thành phần:

- `*` là arithmetic vector-vector operation, nhân giá trị phía trái với info gauge 1.
- `on(namespace,pod)` chỉ match theo hai nhãn chung này, bỏ qua `service,status,uid,instance,...`.
- `group_left(node)` cho phép nhiều output series bên trái dùng một RHS mapping, và **copy nhãn `node` từ phía phải** vào kết quả.
- Một RHS mapping per key là điều kiện bắt buộc; `group_left` **không** cho phép nhiều RHS có cùng join key.
- Nếu metadata RHS thiếu một Pod, Pod đó **biến mất khỏi kết quả inner join** (không tự thành node=unknown).

Ví dụ kết quả:

| pod | service | node | requests/s |
| --- | --- | --- | ---: |
| checkout-a | checkout | node-east | 1,10 |
| checkout-b | checkout | node-west | 2,20 |
| payment-a | payment | node-east | 0,55 |

### 8.5. Từ Pod enriched đến lưu lượng theo node

~~~promql
sum by(namespace,node) (
  (
    sum by(namespace,service,pod) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    )
  )
  *
  on(namespace,pod) group_left(node)
  (
    max by(namespace,pod,node) (
      kube_pod_info{namespace="shop-prod"}
    )
  )
)
~~~

Kỳ vọng node-east = 1,65 requests/s, node-west = 2,20 requests/s.

Với output theo cả node và service, thay dòng đầu thành `sum by(namespace,service,node)`; không đếm tổng node như tổng CPU node, vì đây là số request của **các ứng dụng được chọn**, không phải mọi workload trên node.

### 8.6. Vì sao không dùng group_right(node)?

Phía trái là kết quả metric nghiệp vụ nhiều series có thể chia theo `service/route/status`, phía phải là **một info series mỗi Pod**. Ta muốn copy nhãn từ phía phải. `group_left(node)` thể hiện bên trái có cardinality cao hơn hoặc bằng phía phải. `group_right` có nghĩa đối ngược, không phù hợp query này.

Nếu một vế 1:1 và nhãn node không cần copy, `on(...)` không dùng group modifier có thể đủ. Khi cần thêm nhãn `node` từ RHS, `group_left(node)` là cách phổ biến.

## 9. Giai đoạn 6 — Ghép nhãn team và đặt tên đồng nhất

### 9.1. Nguồn metadata Pod labels

Kube-state-metrics có thể xuất:

~~~promql
kube_pod_labels{
  namespace="shop-prod",
  pod="checkout-a",
  label_team="commerce"
}
~~~

Thông thường giá trị là gauge 1. Nhãn `label_team` **chỉ xuất hiện nếu được cho phép trong `--metric-labels-allowlist`**; không tự tạo `team` từ tên Pod. Mỗi Pod nên có đúng một label team theo chính sách Kubernetes.

### 9.2. Dedupe mapping và kiểm tra nhiều team cùng Pod

~~~promql
max by(namespace,pod,label_team) (
  kube_pod_labels{
    namespace="shop-prod",
    label_team!=""
  }
)
~~~

Kiểm tra unique key:

~~~promql
count by(namespace,pod) (
  max by(namespace,pod,label_team) (
    kube_pod_labels{
      namespace="shop-prod",
      label_team!=""
    }
  )
) > 1
~~~

Result phải rỗng nếu mỗi Pod có một team. Nếu hai team xuất hiện cùng key do stale label changes hoặc khác cluster, phải sửa **data identity**, không chọn ngẫu nhiên một.

### 9.3. Ghép team giữ nguyên tên label_team

~~~promql
(
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
*
on(namespace,pod) group_left(label_team)
(
  max by(namespace,pod,label_team) (
    kube_pod_labels{
      namespace="shop-prod",
      label_team!=""
    }
  )
)
~~~

Theo fixture:

| service | pod | label_team | requests/s |
| --- | --- | --- | ---: |
| checkout | checkout-a | commerce | 1,10 |
| checkout | checkout-b | commerce | 2,20 |
| payment | payment-a | billing | 0,55 |

### 9.4. Tổng hợp theo team

~~~promql
sum by(namespace,label_team) (
  (
    sum by(namespace,service,pod) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    )
  )
  *
  on(namespace,pod) group_left(label_team)
  (
    max by(namespace,pod,label_team) (
      kube_pod_labels{
        namespace="shop-prod",
        label_team!=""
      }
    )
  )
)
~~~

Expected commerce = 3,30/s; billing = 0,55/s. Nếu tổng sau join thấp hơn 3,85/s, nhiều khả năng có Pod thiếu metadata team và đã bị loại.

### 9.5. Đổi label_team thành team bằng label_replace

Nếu dashboard muốn nhãn `team` thay vì KSM prefix `label_team`:

~~~promql
label_replace(
  kube_pod_labels{
    namespace="shop-prod",
    label_team!=""
  },
  "team",
  "$1",
  "label_team",
  "(.+)"
)
~~~

Hàm không thay gauge value, chỉ tạo/ghi đè label `team` trên series match regex. Để join ổn định:

~~~promql
(
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
*
on(namespace,pod) group_left(team)
(
  max by(namespace,pod,team) (
    label_replace(
      kube_pod_labels{
        namespace="shop-prod",
        label_team!=""
      },
      "team", "$1", "label_team", "(.+)"
    )
  )
)
~~~

Kết quả có `team="commerce"`/`team="billing"`. Vẫn phải kiểm tra uniqueness theo `namespace,pod` sau chuyển đổi. **Không** dùng `label_replace` để giả identity khi Pod/namespace vốn thiếu ở app metric.

### 9.6. label_join chỉ nối chuỗi, không join time series

~~~promql
label_join(
  sum by(namespace,service) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  ),
  "service_key", "/",
  "namespace", "service"
)
~~~

Kết quả có thêm `service_key="shop-prod/checkout"` hoặc `"shop-prod/payment"`. Hàm `label_join` **chỉ nối các nhãn trên cùng một series**, không tìm metadata bên metric khác. Không nhầm nó với arithmetic vector matching `on(...) group_left(...)`.

## 10. Giai đoạn 7 — Ghép thêm availability zone qua kube_node_labels

### 10.1. Vì sao cần hai bước matching?

Metric ứng dụng có `namespace/pod`, `kube_pod_info` có `node`, còn `kube_node_labels` có `node` và label zone. Vì vậy quan hệ là:

~~~mermaid
flowchart LR
    A["Request rate<br/>namespace + pod"] -->|"on(namespace,pod)"| P["kube_pod_info<br/>pod → node"]
    P --> N["Request rate + node"]
    N -->|"on(node)"| L["kube_node_labels<br/>node → zone"]
    L --> Z["Request rate + node + zone"]
    Z --> S["sum by(zone)"]
~~~

Không thể ghép trực tiếp application rate với `kube_node_labels` nếu ứng dụng không có nhãn `node` và không có khóa chung định danh node.

### 10.2. Xác minh KSM có expose zone

~~~promql
kube_node_labels{
  label_topology_kubernetes_io_zone!=""
}
~~~

Kube-state-metrics chuyển label Kubernetes `topology.kubernetes.io/zone` thành Prometheus label `label_topology_kubernetes_io_zone` **khi được cho phép trong allowlist**. Nếu không thấy nhãn, xem cách cài kube-state-metrics/allowlist; không tự coi mọi node thuộc cùng zone.

Kiểm tra RHS duy nhất sau gộp các scrape bản sao giống nhau:

~~~promql
count by(node) (
  max by(node,label_topology_kubernetes_io_zone) (
    kube_node_labels{
      label_topology_kubernetes_io_zone!=""
    }
  )
) > 1
~~~

Phải trả vector rỗng nếu một node chỉ có một zone theo nguồn dữ liệu hiện hành. Khi query nhiều clusters mà cùng node name lặp lại, phải thêm cluster vào cả hai vế.

### 10.3. Ghép zone sau khi đã có node

~~~promql
(
  (
    sum by(namespace,service,pod) (
      rate(demo_http_requests_total{
        namespace="shop-prod"
      }[5m])
    )
  )
  *
  on(namespace,pod) group_left(node)
  (
    max by(namespace,pod,node) (
      kube_pod_info{namespace="shop-prod"}
    )
  )
)
*
on(node) group_left(label_topology_kubernetes_io_zone)
(
  max by(node,label_topology_kubernetes_io_zone) (
    kube_node_labels{
      label_topology_kubernetes_io_zone!=""
    }
  )
)
~~~

Đây là hai phép `*` liên tiếp với các **khóa match khác nhau**. Bước thứ nhất tạo label node; bước thứ hai đọc zone theo node. Không đặt `on(namespace,pod,node)` ở bước thứ hai nếu RHS `kube_node_labels` không có namespace/pod.

### 10.4. Tổng theo zone

~~~promql
sum by(label_topology_kubernetes_io_zone) (
  (
    (
      sum by(namespace,service,pod) (
        rate(demo_http_requests_total{
          namespace="shop-prod"
        }[5m])
      )
    )
    * on(namespace,pod) group_left(node)
    (
      max by(namespace,pod,node) (
        kube_pod_info{namespace="shop-prod"}
      )
    )
  )
  * on(node) group_left(label_topology_kubernetes_io_zone)
  (
    max by(node,label_topology_kubernetes_io_zone) (
      kube_node_labels{
        label_topology_kubernetes_io_zone!=""
      }
    )
  )
)
~~~

Kỳ vọng: `zone-a=1,65 requests/s`, `zone-b=2,20 requests/s`. Nếu muốn xem service/zone, thay `sum by(label_topology_kubernetes_io_zone)` bằng `sum by(namespace,service,label_topology_kubernetes_io_zone)`.

### 10.5. Multi-cluster: node name không toàn cục

Hai clusters có thể cùng node name `node-east`. Nếu queries trên Thanos/Mimir gộp nhiều clusters và RHS `kube_node_labels` có hai series `node-east` khác zone, join `on(node)` sẽ lỗi hoặc chọn sai.

Đúng khi cả hai vế đã có label `cluster` đáng tin:

~~~promql
on(cluster,node) group_left(label_topology_kubernetes_io_zone)
~~~

Ở join Pod trước đó cũng dùng `on(cluster,namespace,pod)` và giữ `cluster` qua `sum by`. **Không tự tạo cluster label từ tên datasource một cách suy đoán** rồi gắn lên series có nguồn chưa rõ.

### 10.6. Bổ sung zone cho classic histogram p95

Muốn p95 theo zone, cần ghép ngữ cảnh vào **bucket rate trên từng Pod** rồi mới gom bucket và gọi `histogram_quantile`:

~~~promql
histogram_quantile(
  0.95,
  sum by(namespace,service,node,le) (
    (
      sum by(namespace,service,pod,le) (
        rate(demo_http_request_duration_seconds_bucket{
          namespace="shop-prod"
        }[5m])
      )
    )
    * on(namespace,pod) group_left(node)
    (
      max by(namespace,pod,node) (
        kube_pod_info{namespace="shop-prod"}
      )
    )
  )
)
~~~

Query này tính p95 **theo node và service**. Muốn p95 theo zone, ghép thêm `kube_node_labels` ở giữa bucket enrichment và `sum by(namespace,service,label_topology_kubernetes_io_zone,le)`. **Không tính p95 per Pod rồi lấy average p95 per zone**. Nếu dữ liệu là native histograms, cú pháp khác; không dùng `le` của classic bucket cho mọi định dạng.

## 11. Giai đoạn 8 — Bộ truy vấn hoàn chỉnh và output contracts

### 11.1. Các câu hỏi và expression tương ứng

| Câu hỏi | Phép biến đổi | Output labels |
| --- | --- | --- |
| Có những series nào? | Counter selector | Labels gốc |
| Mỗi Pod bao nhiêu request/s? | `rate → sum by(namespace,service,pod)` | namespace/service/pod |
| Lỗi 5xx theo service? | `status=~"5.." → rate → sum` | namespace/service |
| Error ratio? | `error rate / total rate` | namespace/service |
| p95 latency? | `rate(_bucket) → sum by(...,le) → histogram_quantile` | namespace/service |
| Pod chạy node nào? | Per-pod rate `* on(namespace,pod) group_left(node) kube_pod_info` | namespace/service/pod/node |
| Ai chịu trách nhiệm? | Per-pod rate `* on(namespace,pod) group_left(label_team) kube_pod_labels` | namespace/service/pod/label_team |
| Traffic theo team? | Aggregate enriched Pod rates | namespace/label_team |
| Traffic theo zone? | Enrich Pod→Node→Zone, aggregate | zone (hoặc namespace/zone) |
| Pod nào thiếu metadata? | `unless on(namespace,pod)` | namespace/service/pod |
| RHS có nhiều mappings? | `count by(join key) > 1` | join key |
| Tỷ lệ Pod metadata đầy đủ? | Count base vs count enriched | Theo namespace |

Bảng này là bản hợp đồng để tạo panels/recording rules; với multi-cluster, mọi nơi phù hợp cần mở rộng `cluster`.

### 11.2. Ghép cả team và node trong một biểu thức

~~~promql
(
  (
    sum by(namespace,service,pod) (
      rate(demo_http_requests_total{
        namespace="shop-prod"
      }[5m])
    )
  )
  * on(namespace,pod) group_left(node)
  (
    max by(namespace,pod,node) (
      kube_pod_info{namespace="shop-prod"}
    )
  )
)
* on(namespace,pod) group_left(label_team)
(
  max by(namespace,pod,label_team) (
    kube_pod_labels{
      namespace="shop-prod",
      label_team!=""
    }
  )
)
~~~

Output phải có cả `node` và `label_team` cho mỗi Pod có metadata. Nếu checkout-a mất team, nó **biến mất** dù node info vẫn có — cần query anti-join để biết.

### 11.3. Tổng hợp theo team và node

~~~promql
sum by(namespace,label_team,node) (
  (
    (
      sum by(namespace,service,pod) (
        rate(demo_http_requests_total{
          namespace="shop-prod"
        }[5m])
      )
    )
    * on(namespace,pod) group_left(node)
    (
      max by(namespace,pod,node) (
        kube_pod_info{namespace="shop-prod"}
      )
    )
  )
  * on(namespace,pod) group_left(label_team)
  (
    max by(namespace,pod,label_team) (
      kube_pod_labels{
        namespace="shop-prod",
        label_team!=""
      }
    )
  )
)
~~~

Kỳ vọng:

| label_team | node | requests/s |
| --- | --- | ---: |
| commerce | node-east | 1,10 |
| commerce | node-west | 2,20 |
| billing | node-east | 0,55 |

Tổng bằng 3,85/s. Nếu bằng 4,95 hoặc 7,70/s, chưa thể coi là tăng traffic; kiểm tra khả năng duplicate scrape hoặc tính nhầm từ joins.

### 11.4. Khi cần xem theo node **và** zone

Không copy một query gộp rất dài vào 20 panels. Trong quá trình học, dùng expression dài để hiểu; trong vận hành, tạo recording rules có output labels ổn định, rồi join tầng tiếp bằng những series đã chuẩn hóa. Tránh recording quá nhiều combinations `namespace/service/pod/node/team/zone/status/route` khiến series cardinality và TSDB writes tăng mạnh.

### 11.5. Đặt unit cho từng query

- `rate(requests_total)` → requests/second.
- `increase(requests_total[5m])` → requests trong 5 phút.
- `error_rate/total_rate` → ratio 0–1; dùng `percentunit` trong Grafana.
- `histogram_quantile(0.95,...)` → seconds nếu buckets seconds.
- `count(...)` → number of time series; không phải requests/s.
- `count by(namespace,pod) (kube_pod_info) > 1` → các duplicate keys, không phải số Pods toàn cụm.

Không dùng cùng một unit cho error ratio, rate và latency chỉ vì chúng đều là số thực.

## 12. Giai đoạn 9 — Anti-join, missing labels và chống double counting

### 12.1. Tìm Pods có request rate nhưng thiếu kube_pod_info

~~~promql
(
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
unless on(namespace,pod)
(
  kube_pod_info{namespace="shop-prod"}
)
~~~

`unless` là **set operator**, không nhân giá trị và không cần `group_left`. Nó trả các LHS series **không có RHS match** theo khóa. Kỳ vọng fixture khỏe: vector rỗng.

Nếu có `checkout-b` ở kết quả, kiểm tra KSM scrape/discovery, Pod inventory, thời điểm thay Pod, RBAC/allowlist/namespace filter và labels. Đừng coi kết quả này là checkout-b có traffic 0 — đó là metadata missing.

### 12.2. Tìm Pods thiếu label team

~~~promql
(
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
unless on(namespace,pod)
(
  kube_pod_labels{
    namespace="shop-prod",
    label_team!=""
  }
)
~~~

Một Pod không có `team` trong Kubernetes hoặc nhãn chưa nằm trong allowlist sẽ hiện ở vế anti-join. Cảnh báo thiếu metadata cần tách với app down/scrape missing; không auto page production trước khi policy owner/allowlist được triển khai đúng.

### 12.3. Số series rate trước/sau join

Thực hiện hai truy vấn:

~~~promql
count(
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
~~~

~~~promql
count(
  (
    sum by(namespace,service,pod) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    )
  )
  * on(namespace,pod) group_left(node)
  max by(namespace,pod,node) (
    kube_pod_info{namespace="shop-prod"}
  )
)
~~~

Kỳ vọng 3 và 3. Nếu sau join còn 2, metadata Pod thiếu; nếu RHS duplicate, query thường **trả lỗi**, không trả 4 một cách bình thường. Nếu trước join có 6 (bị nhân đôi do HA ingest), phải xử lý nguồn/dedup chứ không dựa vào `group_left` để che.

### 12.4. Sai: dùng sum by(namespace,pod) để “sửa” RHS duplicate node

~~~promql
max by(namespace,pod) (
  kube_pod_info{namespace="shop-prod"}
)
~~~

Nó làm mất `node` nên `group_left(node)` không thể copy node, có thể cho output không mong muốn. Nếu hai mappings bất đồng cùng key, cần sửa identity/metadata staleness/dedup policy hoặc thêm khóa chính xác, ví dụ `cluster`/`uid` **nếu cả hai vế thật sự có**.

### 12.5. Fallback unknown một cách có điều kiện

Nếu dashboard muốn giữ Pod thiếu metadata thay vì làm rơi nó, có thể dùng một expression *minh họa* với `or` để kết hợp enriched và unmatched:

~~~promql
(
  (
    sum by(namespace,service,pod) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    )
  )
  * on(namespace,pod) group_left(node)
  max by(namespace,pod,node) (
    kube_pod_info{namespace="shop-prod"}
  )
)
or on(namespace,pod)
label_replace(
  (
    sum by(namespace,service,pod) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    )
  )
  unless on(namespace,pod)
  kube_pod_info{namespace="shop-prod"},
  "node", "unknown", "pod", ".+"
)
~~~

Với Pod được enrich, output giữ node thật; Pod không tìm thấy metadata có `node="unknown"`. **Phải hiển thị cảnh báo metadata coverage riêng**, nếu không fallback sẽ che việc KSM chết. Với số clusters/teams và labels phức tạp, có thể ưu tiên thêm missing-coverage recording rule thay vì query fallback dài.

### 12.6. Đừng dùng or vector(0) một cách mù quáng

~~~promql
sum(rate(demo_http_requests_total[5m])) or vector(0)
~~~

Expression này có thể trả zero khi source bị mất toàn bộ, khiến Grafana trông như không có traffic dù thật ra collector/downstream lỗi. Chỉ fill zero cho **trường hợp đã được định nghĩa hợp lệ** (ví dụ source đang tồn tại, tổng rate dương nhưng lỗi chưa được instrument), và giữ missing-data alert.

### 12.7. Cardinality và cost của joins

Query `group_left` không tự nhân dữ liệu vô hạn nếu RHS duy nhất, nhưng **chi phí join** vẫn tăng theo số series được đọc. Tránh đem `pod,route,status,method,instance,container,node,team,zone,customer_id` cùng giữ trong final result nếu dashboard chỉ hỏi traffic per team. Aggregate về `namespace,pod` trước join để giảm LHS size, sau join aggregate về `namespace,team`. Không dùng `group_left` để nối một metric RHS với UID/label chuyển động liên tục mà không theo dõi chênh lệch/staleness.

## 13. Giai đoạn 10 — Thời gian, identity và info() experimental

### 13.1. Vector matching là phép join tại evaluation timestamp

Một bên có thể là `rate(counter[5m])` tính từ dữ liệu lịch sử, nhưng metadata RHS là một instant vector được chọn tại **thời điểm đánh giá**. Nó không gắn nhãn node/team đúng cho từng request lịch sử nếu Pod/metadata thay đổi trong 5 phút.

Ví dụ: Pod từng có `label_team="commerce"`, sau rollout được đổi thành `"platform"`. Khi Prometheus còn nhìn thấy cả hai label sets trong lookback (chưa stale đúng lúc), RHS có hai series cho cùng `namespace,pod`, khiến phép join lỗi duplicate match. Đây là **identity crisis** của metadata thay đổi, không phải tín hiệu traffic gấp đôi.

### 13.2. Giữ khóa định danh xuyên suốt

Với nhiều clusters, `namespace,pod` chưa đủ unique. Cần có nhãn `cluster` đúng và nhất quán trên app metric, `kube_pod_info`, `kube_pod_labels`, `kube_node_labels`, rồi dùng:

~~~promql
on(cluster,namespace,pod) group_left(node)
~~~

và ở bước zone:

~~~promql
on(cluster,node) group_left(label_topology_kubernetes_io_zone)
~~~

Nếu metric phía ứng dụng không có `cluster`, việc đổi sang `on(cluster,namespace,pod)` sẽ tạo vector rỗng. Đừng dự đoán cluster name rồi tự gán vào query; sửa scrape/external-label pipeline hoặc phân tách datasource đáng tin cậy.

### 13.3. Khi có UID, chỉ dùng nếu cả hai bên đều có

`kube_pod_info` thường có nhãn `uid`, nhưng application metric có thể không. Join `on(namespace,pod,uid)` chỉ hợp lệ khi cả app rate và metadata thực sự có cùng UID. Nếu Pod name bị tái sử dụng, thiếu UID có thể dẫn tới join nhầm series cũ/mới khi staleness chưa ổn định. Giải pháp là thiết kế nhãn định danh từ đầu, không tự chế UID bằng regex Pod name.

### 13.4. Hàm info() không thay thế mọi group_left

Một số Prometheus releases có hàm experimental `info()`:

~~~promql
info(
  rate(http_server_request_duration_seconds_count[5m]),
  {k8s_cluster_name=~".+"}
)
~~~

Theo tài liệu Prometheus, hàm này còn có giới hạn: mặc định dùng `target_info` và **join keys `job,instance`**, không tự ghép `kube_pod_labels` bằng `namespace,pod`. Nhiều bản yêu cầu bật `--enable-feature=promql-experimental-functions`. Hãy xác nhận version/feature flag trước; dự án này cố ý dùng `on/group_left` vì cần hiểu chính xác khóa ghép.

### 13.5. Không chọn giá trị team/người chịu trách nhiệm từ Pod name

`label_replace` đổi/chuẩn hóa nhãn hiện có, không thể khôi phục metadata thiếu. Tên Pod Deployment có suffix hash, nhưng cắt chuỗi từ `pod` để suy `team` hoặc `namespace` là không an toàn, đặc biệt khi tên có dấu nối, thay owner hoặc Pod do CronJob tạo. Ưu tiên metadata Kubernetes chuẩn và kiểm thử độ đầy đủ.

## 14. Giai đoạn 11 — Recording rules: giữ output contract ổn định

### 14.1. Lợi ích và chi phí

Bộ query ở phần 8–12 tính `rate` và join metadata lặp lại. Recording rules giúp có metric tên rõ, labels ổn định và dùng lại cho dashboard/alert. Nhưng mỗi rule tạo **thêm time series trong TSDB**, và nếu lưu mọi kết hợp `route/status/pod/node/team/zone` thì có thể phát sinh cardinality lớn. Chỉ ghi những dimensions cần cho SLA và debugging.

### 14.2. File shop.rules.yml minh họa

Học viên có thể tạo **file độc lập trong lab** tên `shop.rules.yml` (đây là nội dung mẫu, bài viết không tạo file khác trên workspace được giao):

~~~yaml
groups:
  - name: shop-query-project
    interval: 1m
    rules:
      - record: shop:http_requests:rate5m
        expr: |
          sum by(namespace,service) (
            rate(demo_http_requests_total{
              namespace="shop-prod"
            }[5m])
          )

      - record: shop:http_errors:rate5m
        expr: |
          sum by(namespace,service) (
            rate(demo_http_requests_total{
              namespace="shop-prod",status=~"5.."
            }[5m])
          )

      - record: shop:http_requests_pod:rate5m
        expr: |
          sum by(namespace,service,pod) (
            rate(demo_http_requests_total{
              namespace="shop-prod"
            }[5m])
          )

      - record: shop:http_requests_with_node:rate5m
        expr: |
          shop:http_requests_pod:rate5m
          * on(namespace,pod) group_left(node)
          max by(namespace,pod,node) (
            kube_pod_info{namespace="shop-prod"}
          )

      - record: shop:http_requests_team:rate5m
        expr: |
          sum by(namespace,label_team) (
            shop:http_requests_pod:rate5m
            * on(namespace,pod) group_left(label_team)
            max by(namespace,pod,label_team) (
              kube_pod_labels{
                namespace="shop-prod",label_team!=""
              }
            )
          )

      - record: shop:http_requests_zone:rate5m
        expr: |
          sum by(label_topology_kubernetes_io_zone) (
            shop:http_requests_with_node:rate5m
            * on(node) group_left(label_topology_kubernetes_io_zone)
            max by(node,label_topology_kubernetes_io_zone) (
              kube_node_labels{
                label_topology_kubernetes_io_zone!=""
              }
            )
          )

      - record: shop:http_error_ratio:ratio5m
        expr: |
          shop:http_errors:rate5m
          /
          on(namespace,service)
          shop:http_requests:rate5m
~~~

Quy tắc đã nhóm mỗi service/Pod trước khi join metadata, phù hợp cardinality budget nhỏ của dự án. `shop:http_requests_zone:rate5m` đang gộp **mọi services** vào zone; nếu muốn per service hoặc per cluster, phải giữ thêm các nhãn đó trong output và matching.

Rules cùng group được đánh giá theo thứ tự; recording rules phụ thuộc những rules phía trên chỉ có kết quả khi input đã đủ samples và group evaluation thành công. Với môi trường production có nhiều groups, đặt dependency/order rõ, tránh đọc ngay series chưa được tạo.

### 14.3. Validate cú pháp rồi test giá trị

~~~bash
promtool check rules shop.rules.yml
~~~

Lệnh xác thực rules file, không kiểm tra join keys unique hoặc output numeric. Cần `promtool test rules` với fixture ở phần sau. Lưu ý file `shop.rules.yml` là format Prometheus `groups:`; một Kubernetes `PrometheusRule` có wrapper `apiVersion/kind/metadata/spec.groups`, không thể đưa nguyên CR YAML vào `promtool check rules` như file Prometheus rules.

### 14.4. Alert tỷ lệ lỗi từ recorded metrics

Ví dụ fragment alert rules trong một group phù hợp ở lab:

~~~yaml
- alert: ShopErrorRatioElevated
  expr: |
    (shop:http_error_ratio:ratio5m > 0.05)
    and on(namespace,service)
    (shop:http_requests:rate5m > 0.5)
  for: 5m
  labels:
    severity: warning
    team: platform-observability
  annotations:
    summary: "5xx ratio cao tại {{ $labels.service }}"
    description: "Tỷ lệ lỗi {{ $value }} theo dạng ratio 0–1"
~~~

Ngưỡng này để thực hành, **không phải SLO mặc định**. `for:5m` yêu cầu condition liên tục đúng qua evaluations, không đơn giản là cộng 5 phút vào cửa sổ `rate[5m]`. Label `team` trong ví dụ là owner của monitoring rule, không phải team tự động lấy từ Pod metadata; định tuyến theo ownership đòi hỏi mapping có kiểm thử riêng.

### 14.5. Thiếu metadata cần tín hiệu riêng

Một fragment alert cho Pod có metric nhưng thiếu node mapping:

~~~yaml
- alert: ShopPodContextMissing
  expr: |
    shop:http_requests_pod:rate5m
    unless on(namespace,pod)
    kube_pod_info{namespace="shop-prod"}
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Không tìm thấy node mapping cho {{ $labels.pod }}"
~~~

Chỉ thêm fragment này dưới danh sách `rules:` của một group. Nếu KSM mất hoàn toàn, anti-join có thể báo hàng loạt; đồng thời cần cảnh báo KSM target/down. Nếu metric app mất, anti-join cũng rỗng, vì vậy cần alert expected app/target presence, không dùng một biểu thức chống thiếu metadata làm cảm biến duy nhất.

## 15. Giai đoạn 12 — promtool unit test có input và đáp số xác định

### 15.1. Vì sao test PromQL bằng dữ liệu giả định?

Một dashboard trên production thay đổi từng giây, nên khó so `rate` với con số cố định. Với `promtool test rules`, ta cung cấp counters tăng theo nhịp xác định, metadata gauge có giá trị 1 và expected recording metrics. Đây là **unit test của rule logic**, không phải integration test Kubernetes discovery.

### 15.2. Chuẩn bị file test

Trong sandbox riêng với file `shop.rules.yml` của mục 14.2, tạo file `shop.rules.test.yml`:

~~~yaml
rule_files:
  - shop.rules.yml

evaluation_interval: 1m
fuzzy_compare: true

tests:
  - interval: 1m
    input_series:
      - series: 'demo_http_requests_total{namespace="shop-prod",service="checkout",pod="checkout-a",route="/checkout",status="200"}'
        values: '0+60x10'
      - series: 'demo_http_requests_total{namespace="shop-prod",service="checkout",pod="checkout-a",route="/checkout",status="500"}'
        values: '0+6x10'
      - series: 'demo_http_requests_total{namespace="shop-prod",service="checkout",pod="checkout-b",route="/checkout",status="200"}'
        values: '0+120x10'
      - series: 'demo_http_requests_total{namespace="shop-prod",service="checkout",pod="checkout-b",route="/checkout",status="500"}'
        values: '0+12x10'
      - series: 'demo_http_requests_total{namespace="shop-prod",service="payment",pod="payment-a",route="/pay",status="200"}'
        values: '0+30x10'
      - series: 'demo_http_requests_total{namespace="shop-prod",service="payment",pod="payment-a",route="/pay",status="500"}'
        values: '0+3x10'

      - series: 'kube_pod_info{namespace="shop-prod",pod="checkout-a",node="node-east"}'
        values: '1x10'
      - series: 'kube_pod_info{namespace="shop-prod",pod="checkout-b",node="node-west"}'
        values: '1x10'
      - series: 'kube_pod_info{namespace="shop-prod",pod="payment-a",node="node-east"}'
        values: '1x10'

      - series: 'kube_pod_labels{namespace="shop-prod",pod="checkout-a",label_team="commerce"}'
        values: '1x10'
      - series: 'kube_pod_labels{namespace="shop-prod",pod="checkout-b",label_team="commerce"}'
        values: '1x10'
      - series: 'kube_pod_labels{namespace="shop-prod",pod="payment-a",label_team="billing"}'
        values: '1x10'

      - series: 'kube_node_labels{node="node-east",label_topology_kubernetes_io_zone="zone-a"}'
        values: '1x10'
      - series: 'kube_node_labels{node="node-west",label_topology_kubernetes_io_zone="zone-b"}'
        values: '1x10'

    promql_expr_test:
      - expr: 'shop:http_requests:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'shop:http_requests:rate5m{namespace="shop-prod",service="checkout"}'
            value: 3.3
          - labels: 'shop:http_requests:rate5m{namespace="shop-prod",service="payment"}'
            value: 0.55

      - expr: 'shop:http_errors:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'shop:http_errors:rate5m{namespace="shop-prod",service="checkout"}'
            value: 0.3
          - labels: 'shop:http_errors:rate5m{namespace="shop-prod",service="payment"}'
            value: 0.05

      - expr: 'shop:http_requests_team:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'shop:http_requests_team:rate5m{namespace="shop-prod",label_team="commerce"}'
            value: 3.3
          - labels: 'shop:http_requests_team:rate5m{namespace="shop-prod",label_team="billing"}'
            value: 0.55

      - expr: 'shop:http_requests_zone:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'shop:http_requests_zone:rate5m{label_topology_kubernetes_io_zone="zone-a"}'
            value: 1.65
          - labels: 'shop:http_requests_zone:rate5m{label_topology_kubernetes_io_zone="zone-b"}'
            value: 2.2
~~~

Định dạng `0+60x10` nghĩa samples bắt đầu từ 0 tại phút 0 và cộng 60 mỗi phút, có 11 điểm từ 0m đến 10m. `1x10` nghĩa gauge 1 trong 11 điểm. Tại eval_time=10m, `rate(...[5m])` có đủ samples, kết quả theo đơn vị per second.

`fuzzy_compare: true` chỉ nới khác biệt cực nhỏ ở bit thấp nhất của floating-point, không chấp nhận sai số logic lớn. Chỉ dùng khi công cụ/version hỗ trợ theo tài liệu; không tăng tolerance mù quáng nếu test ratio/double fail.

### 15.3. Chạy và đọc kết quả

~~~bash
promtool check rules shop.rules.yml
promtool test rules shop.rules.test.yml
~~~

Nếu unit tests PASS, chứng minh **với fixture cụ thể**, rules tạo đúng outputs; chưa chứng minh kube-state-metrics ở cluster có label allowlist hoặc Prometheus live đã reload. Khi fail, đọc expected/actual labels và value; một nhãn bị mất sẽ fail dù value tình cờ đúng.

### 15.4. Những negative tests phải thêm

Một bộ kiểm thử trưởng thành thêm case:

1. **Thiếu Pod team**: xóa một series `kube_pod_labels` trong test fixture, xác minh `shop:http_requests_team:rate5m` giảm và anti-join phát hiện Pod thiếu.
2. **Thiếu node**: xóa `kube_pod_info` của payment-a, xác minh output zone-a chỉ còn checkout-a, coverage giảm.
3. **Duplicate mapping**: hai `kube_pod_info` khác node cho cùng `namespace,pod`; runtime query báo duplicate RHS, test phải coi là FAIL chứ không cộng trùng.
4. **Counter reset**: một Counter dùng sequence reset giữa cửa sổ, xác minh `rate` không âm/spike phi lý.
5. **Stale metric**: series dùng `stale` trong expanding notation, kiểm tra output biến mất hợp lý.
6. **Staging isolation**: thêm `demo_http_requests_total{namespace="shop-staging"}` rất lớn; production rules phải không đổi.
7. **Multi-cluster**: thêm metric với cùng Pod names nhưng khác `cluster`, verify join keys phải mở rộng.
8. **Không có 5xx**: numerator không có series, ratio không tự 0 trừ khi có zero-fill policy kiểm chứng.
9. **Total traffic=0**: không phát alert tỷ lệ lỗi vô nghĩa, nếu rule có min traffic gate.
10. **Node zone changed**: metadata RHS có zone khác theo thời gian, kiểm tra staleness/identity.

Đừng gom tất cả vào một lần sửa fixture khó đọc. Mỗi negative case nên có một test group độc lập, comment rõ tại sao expected data thiếu hoặc query phải error; khi cần assert error của PromQL engine, dùng API/staging harness tương thích thay vì giả `promql_expr_test` luôn hỗ trợ expected errors.

### 15.5. Không sửa fixture cho vừa một query sai

Nếu query output `checkout=6.6` thay vì `3.3`, xác định nguồn data hai bản sao/HA dedup hoặc aggregation sai. Nếu một Pod bị rơi trong join, sửa khóa RHS/presence trước. Không điều chỉnh expected oracle từ 3.3 thành 2.2 chỉ vì test đang fail mà chưa giải thích.

### 15.6. Số lượng series gốc và sau recording

Fixture có:

- 6 Counter time series: ba Pods × hai statuses.
- 3 `kube_pod_info` metadata series.
- 3 `kube_pod_labels` series.
- 2 `kube_node_labels` series.

Recording rules tạo thêm output metric families. Với production có nhiều Pods/labels, số outputs có thể lớn hơn rất nhiều; cần dự toán cost của mỗi `by(...)` và cảnh báo khi cardinality tăng ngoài budget.

## 16. Giai đoạn 13 — Kiểm tra trên Prometheus API và Grafana

### 16.1. Kiểm tra từng expression qua Prometheus HTTP API

Giả định đã có Prometheus test ở localhost:9090, đã scrape app/KSM hoặc đã nạp fixture vào lab theo phương pháp được phép:

~~~bash
curl --get --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode \
  'query=sum by(namespace,service) (rate(demo_http_requests_total{namespace="shop-prod"}[5m]))' \
  | jq '{status, resultType:.data.resultType, result:.data.result}'
~~~

Cần assert:

- HTTP status và API `status=success` (query có thể thành công nhưng trả vector rỗng).
- `data.resultType="vector"` với instant query.
- Đúng labels và số series mong đợi.
- Giá trị sample là string trong JSON API; parse numeric khi so.
- Timestamp đủ mới và query evaluation time đúng.
- API warnings/infos (nếu có) không chứa partial-result hoặc histogram bất thường.

### 16.2. Range query có step và window

~~~bash
curl --get --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode \
  'query=sum by(namespace,service) (rate(demo_http_requests_total{namespace="shop-prod"}[5m]))' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z' \
  --data-urlencode 'step=30s' \
  | jq '{status,resultType:.data.resultType,result:.data.result}'
~~~

Các timestamps trên **chỉ minh họa**, thay bằng time range có dữ liệu thực trong lab. `step=30s` là khoảng cách evaluations, không biến scrape 1m thành 30s; `rate[5m]` vẫn đọc samples trong 5 phút tính từ từng evaluation timestamp.

### 16.3. Grafana dashboard tối thiểu

| Panel | Query/recording metric | Unit | Group |
| --- | --- | --- | --- |
| Total traffic | `shop:http_requests:rate5m` | req/s | service |
| 5xx traffic | `shop:http_errors:rate5m` | errors/s | service |
| 5xx ratio | `shop:http_error_ratio:ratio5m` | percentunit (0–1) | service |
| Traffic by team | `shop:http_requests_team:rate5m` | req/s | label_team |
| Traffic by zone | `shop:http_requests_zone:rate5m` | req/s | zone |
| Per-Pod troubleshooting | `shop:http_requests_pod:rate5m` | req/s | namespace/service/pod |
| Node mapping | `shop:http_requests_with_node:rate5m` | req/s | node/pod |
| Metadata missing | Anti-join metric/query | count or No data | namespace |
| p95 latency | Classic histogram query của phần 7 | seconds | service |

Không dùng `vector(1)` làm bằng chứng business metrics có mặt. Grafana datasource health OK chứng minh kết nối API cơ bản; Query Inspector cần được dùng để xem query sau variable expansion, time range, step, result frames và labels thực.

### 16.4. Biến dashboard và matchers

Giả sử biến Grafana `$namespace` được chọn từ danh sách namespace. Query nhiều lựa chọn dùng matcher regex:

~~~promql
sum by(namespace,service) (
  rate(
    demo_http_requests_total{
      namespace=~"$namespace"
    }[$__rate_interval]
  )
)
~~~

`$__rate_interval` là **macro Grafana**, không phải cú pháp PromQL chạy trực tiếp trong Prometheus expression browser. Trong bài test với fixture/minute intervals, dùng `[5m]` để oracle nhất quán. Khi kiểm thử Grafana, ghi lại expression **sau macro/variable expansion** mới so với Prometheus API.

Khi `$namespace` cho phép All/multi-select, tránh `namespace="$namespace"` exact match; kiểm tra giá trị chứa regex metacharacters và escaping theo Grafana variable settings.

### 16.5. Những câu hỏi khi dashboard No data

- Target app/KSM có UP và series mới không?
- Dữ liệu có cùng cluster/tenant/namespace không?
- Có đủ hai samples trong `[5m]` không?
- Query trực tiếp per Pod hoạt động nhưng join không data? Kiểm tra RHS presence.
- Query join báo many-to-many? Kiểm tra duplicate RHS.
- Recording rules đã load trên Prometheus đúng instance chưa?
- Grafana datasource UID, backend URL, auth/tenant và time range có khớp?
- Dashboard transformation có ẩn fields hoặc đổi units không?
- Data source là Prometheus server, Agent Mode hay remote backend? Agent Mode không phục vụ local PromQL như server.

## 17. Runbook: kết quả rỗng, lỗi many-to-many hoặc sai số

### 17.1. Khoanh đúng tầng đầu tiên bị lỗi

~~~mermaid
flowchart TD
    A["Query cuối sai/rỗng"] --> B{"Selector gốc có dữ liệu?"}
    B -->|"Không"| C["Exporter, scrape, tenant, labels, time range"]
    B -->|"Có"| D{"rate per Pod có dữ liệu?"}
    D -->|"Không"| E["Window, two samples, reset, staleness"]
    D -->|"Có"| F{"sum by(service) đúng?"}
    F -->|"Không"| G["Double scrape, HA dedup, status filters"]
    F -->|"Có"| H{"RHS metadata có dữ liệu?"}
    H -->|"Không"| I["KSM target, allowlist, namespace"]
    H -->|"Có"| J{"RHS unique theo join key?"}
    J -->|"Không"| K["Duplicate mapping, uid, cluster, stale info"]
    J -->|"Có"| L{"Result giữ đúng Pod, team, node?"}
    L -->|"Không"| M["Anti-join missing, info gauge, join keys"]
    L -->|"Có"| N["Recording rules, Grafana UID, range, step"]
~~~

Luôn ghi **expression nhỏ nhất bắt đầu sai**, thay vì sửa toàn bộ câu truy vấn nhiều tầng trong khi source metric đã vắng.

### 17.2. Lỗi duplicate series trên RHS

Một lỗi PromQL điển hình:

~~~text
found duplicate series for the match group on the right hand-side
many-to-many matching not allowed: matching labels must be unique on one side
~~~

Chạy:

~~~promql
count by(namespace,pod) (
  kube_pod_info{namespace="shop-prod"}
) > 1
~~~

Nếu hai KSM replicas chỉ tạo cùng một Pod→node mapping, có thể dedupe bằng:

~~~promql
max by(namespace,pod,node) (
  kube_pod_info{namespace="shop-prod"}
)
~~~

Sau đó xác minh mỗi `namespace,pod` chỉ còn **một node**. Nếu hai nodes vẫn tồn tại, không dùng `max by(namespace,pod)` để chọn tùy tiện một mapping; phải sửa identity/label staleness hoặc thêm cluster/UID đúng vào join key.

### 17.3. Tổng giảm sau join

Nguồn trước join checkout=3,30/s, còn enriched team chỉ 1,10/s. Kiểm tra Pod thiếu team:

~~~promql
sum by(namespace,service,pod) (
  rate(demo_http_requests_total{
    namespace="shop-prod"
  }[5m])
)
unless on(namespace,pod)
kube_pod_labels{
  namespace="shop-prod",label_team!=""
}
~~~

Nếu checkout-b hiện ra với value 2,20/s, đó là **metadata missing**, không phải giảm traffic. Xem Pod labels, kube-state-metrics allowlist, scrape và staleness.

### 17.4. Tổng tăng gấp đôi sau đổi backend

Nếu checkout đột ngột =6,60/s, kiểm tra hai Prometheus HA replicas có cùng scrape source và query backend chưa dedup. Cùng `namespace/service/pod` nhưng khác `replica` có thể bị `sum by(namespace,service)` đếm hai lần.

Không giải quyết bừa bằng `max by(namespace,service,pod)`: cần dedup policy của backend/replica identity được thiết kế đúng, đồng thời so source run với query để xác nhận dữ liệu.

### 17.5. Team label không tồn tại

~~~promql
kube_pod_labels{namespace="shop-prod"}
~~~

Nếu có `kube_pod_labels` nhưng không có `label_team`, kiểm tra KSM `--metric-labels-allowlist`, Pod metadata thật, RBAC và cluster labels. `label_replace` không tạo ra team thật khi source hoàn toàn thiếu; không lấy tên team từ Pod name bằng regex thiếu hợp đồng.

### 17.6. p95 No data nhưng request rate bình thường

Kiểm tra histogram buckets:

~~~promql
count by(namespace,service,le) (
  demo_http_request_duration_seconds_bucket{
    namespace="shop-prod"
  }
)
~~~

Có thể app chưa bật classic histograms, metric tên khác, scrape dropped hoặc dùng native histograms. Không lấy trung bình per-Pod p95 để làm p95 dịch vụ.

### 17.7. Error ratio rỗng khi không có lỗi

Series `status=~"5.."` có thể **chưa từng được tạo**. Tử số vector rỗng làm ratio rỗng, không có nghĩa 0% lỗi. Đăng ký bounded error statuses từ instrumentation hoặc zero-fill **có điều kiện theo denominator > 0**, đồng thời alert khi metric bắt buộc mất.

### 17.8. Tử/mẫu không match labels

Một tử số `sum by(service)` chia cho mẫu số `sum by(namespace,service)` có thể trả vector rỗng theo default matching. Đừng sửa bằng `on(service)` nếu điều đó trộn staging và production; giữ cùng set nhãn `by(namespace,service)` ở hai bên.

### 17.9. Join nhầm Pod từ cluster khác

Khi query liên cụm, cùng `namespace,pod` có thể xuất hiện nhiều clusters. Dùng `on(cluster,namespace,pod)` nếu cả hai bên có nhãn cluster chuẩn; không join `on(pod)` hoặc đơn giản loại `cluster` khỏi KSM để ép có kết quả.

### 17.10. Grafana khác Prometheus API

- Grafana datasource UID có thể trỏ tenant/backend khác.
- Time range, step và `$__rate_interval` có thể khác query direct.
- Biến `$namespace` có thể expand thành regex không match.
- Panel transformations có thể hide/aggregate ngoài PromQL.
- Recording rules chưa được load hoặc chưa có lần evaluate đủ samples.
- Query backend có thể trả partial data hoặc warnings.

Đối chiếu **query sau macro expansion, same start/end/step, same datasource và labels** rồi mới sửa câu truy vấn.

### 17.11. Không che No data thành 0 tùy tiện

~~~promql
sum(rate(demo_http_requests_total[5m])) or vector(0)
~~~

Khi exporter/collector mất, biểu thức này có thể hiển thị 0 requests/s và che outage. Với metrics bắt buộc, hãy có expected-target presence/absence alert, không coi 0 là mặc định cho thiếu dữ liệu.

### 17.12. Query trở nên nặng sau khi thêm group_left

1. Thu hẹp selector theo namespace/cluster.
2. Tính rate, aggregate về Pod **trước** khi join.
3. Dedupe RHS mapping theo key thật; không trộn namespaces.
4. Ưu tiên recording metrics đúng dimensions khi nhiều panels dùng chung.
5. Đo query engine duration/max samples/cardinality.
6. Kiểm tra regex wildcard và high-cardinality labels.
7. Không tăng query memory/sample limits như cách chữa đầu tiên.

## 18. Vận hành an toàn: cardinality, chi phí và bảo mật

### 18.1. So số series giữa các tầng

| Tầng | Fixture có bao nhiêu series? | Cảnh báo khi production |
| --- | ---: | --- |
| Raw Counter | 6 | Pods × route × status × method × instance |
| Per-Pod rate | 3 | Pods × namespace × service |
| Per-service rate | 2 | Namespace × service |
| Per-Pod enriched node | 3 | Metadata một RHS mapping mỗi Pod |
| Per-team rate | 2 | Team × namespace |
| Per-zone rate | 2 | Zone, nếu gộp tất cả services |

Aggregating **trước join** giảm số LHS series, nhưng recording per Pod vẫn ghi thêm series vào TSDB. Không tạo metric chứa tất cả `pod,route,status,method,instance,node,zone,team,user_id` nếu chỉ cần traffic per team.

### 18.2. Context nào nên gắn tại nguồn?

Instrumentation nên gắn nhãn ổn định, bounded (service, environment, route template, status class). Những nhãn phụ thuộc cluster placement/owner có thể đến từ Kubernetes metadata và join runtime. Nhưng join tăng query cost, có failure mode missing/stale metadata; recording rules là phương án trung gian, phải đo chi phí và coverage.

### 18.3. Không xuất dữ liệu nhạy cảm qua labels

Không dùng user ID, order ID, email, API key, secret annotation hay trace ID ngẫu nhiên làm metric labels. Khi bật kube-state-metrics label allowlist chỉ chọn những nhãn cần thiết như team/zone theo policy; Prometheus API, Grafana và remote storage có thể lưu các giá trị nhãn lâu dài.

### 18.4. Đặt nhãn cluster và tenant đáng tin

Với Thanos/Mimir hoặc multi-cluster storage:

- Kiểm tra tenant/auth ở datasource/backend.
- Không join metadata từ các cluster/tenant khác nhau chỉ vì cùng Pod name.
- Đảm bảo scrape/external labels/remote relabeling giữ join keys đúng.
- Không dùng `group_left` để thay HA dedup.
- Cân nhắc metadata lịch sử có thể không còn nếu Pod đã xóa khỏi KSM.
- Giữ query latency budget, tránh broad wildcard khi TSDB đang bị tải nặng.

### 18.5. Quy ước tên recording metric

~~~text
shop:http_requests:rate5m           requests/s, namespace+service
shop:http_errors:rate5m             errors/s, namespace+service
shop:http_error_ratio:ratio5m       ratio 0-1, namespace+service
shop:http_requests_pod:rate5m       requests/s, namespace+service+pod
shop:http_requests_with_node:rate5m requests/s, +node
shop:http_requests_team:rate5m      requests/s, namespace+label_team
shop:http_requests_zone:rate5m      requests/s, zone
~~~

Tên này do dự án tự quy định, không phải built-in. Viết rõ output label contract/unit để query developers không nhầm error percentage với error throughput hoặc số series.

### 18.6. SLI chất lượng query và metadata

~~~text
coverage = số Pods có app rate và node/team metadata
           / số Pods có app rate

freshness = evaluation_time - latest sample timestamp

correctness = output labels + values khớp test contract

latency = HTTP API elapsed time / dashboard query duration
~~~

Nếu mẫu số coverage được tính sau khi join, Pods metadata missing sẽ bị loại khỏi **cả tử lẫn mẫu**, làm coverage 100% giả. Dùng base per-Pod query để làm denominator và anti-join để xác định thiếu metadata.

## 19. Mười hai nhiệm vụ tự thực hiện và tiêu chí nghiệm thu

Ở các nhiệm vụ dưới, hãy chạy trên fixture hoặc lab cô lập trước. Trong production chỉ dùng truy vấn read-only, không đổi relabeling hoặc KSM allowlist nếu chưa qua change review. Đầu ra phải có expression, output labels, unit, expected values và một ảnh/bản ghi query result đã được redact.

### Nhiệm vụ 1 — Selector theo namespace và service

**Bài toán:** chỉ lấy `checkout` trong `shop-prod`, không lấy staging.

~~~promql
demo_http_requests_total{
  namespace="shop-prod",
  service="checkout"
}
~~~

**PASS:** đúng 4 Counter series ở fixture (2 Pods × 2 statuses). Không nhầm số Counter raw với throughput.

### Nhiệm vụ 2 — Rate 5xx theo Pod

~~~promql
sum by(namespace,pod) (
  rate(demo_http_requests_total{
    namespace="shop-prod",status=~"5.."
  }[5m])
)
~~~

**PASS:** checkout-a 0,10/s; checkout-b 0,20/s; payment-a 0,05/s.

### Nhiệm vụ 3 — Rate theo dịch vụ

~~~promql
sum by(namespace,service) (
  rate(demo_http_requests_total{
    namespace="shop-prod"
  }[5m])
)
~~~

**PASS:** checkout 3,30/s và payment 0,55/s, không chứa nhãn Pod.

### Nhiệm vụ 4 — Traffic toàn namespace

~~~promql
sum by(namespace) (
  rate(demo_http_requests_total{
    namespace="shop-prod"
  }[5m])
)
~~~

**PASS:** shop-prod 3,85/s. Giải thích vì sao tổng service rates cũng 3,85/s.

### Nhiệm vụ 5 — Top 2 Pods

~~~promql
topk(
  2,
  sum by(namespace,pod) (
    rate(demo_http_requests_total{
      namespace="shop-prod"
    }[5m])
  )
)
~~~

**PASS:** checkout-b 2,20/s và checkout-a 1,10/s. Giải thích vì sao query `topk(2,...)` không phải top 2 mỗi service.

### Nhiệm vụ 6 — Error ratio

~~~promql
sum by(namespace,service) (
  rate(demo_http_requests_total{
    namespace="shop-prod",status=~"5.."
  }[5m])
)
/
on(namespace,service)
sum by(namespace,service) (
  rate(demo_http_requests_total{
    namespace="shop-prod"
  }[5m])
)
~~~

**PASS:** checkout và payment cùng tỷ lệ xấp xỉ 0,090909 (9,09%). Phân biệt `percentunit` với `percent`; với no-traffic denominator, không coi ratio là 0% mặc định.

### Nhiệm vụ 7 — p95 từ classic histogram

Viết query theo mục 7.2 và xác minh có nhãn `le` trong bucket inputs. **PASS:** query trả p95 theo namespace/service và unit seconds, không lấy trung bình p95 Pods. Chưa có dữ liệu bucket mẫu thì không bịa expected p95 numeric.

### Nhiệm vụ 8 — Pod → Node join

Dùng query mục 8.4 với `group_left(node)`. **PASS:** checkout-a/node-east 1,10, checkout-b/node-west 2,20, payment-a/node-east 0,55; giữ đúng ba Pod series.

### Nhiệm vụ 9 — Pod → Team join

Dùng query mục 9.4 hoặc 9.5. **PASS:** commerce 3,30/s, billing 0,55/s. Nếu KSM label allowlist chưa có, bài test phải báo missing metadata thay vì gán team từ tên Pod.

### Nhiệm vụ 10 — Pod → Node → Zone

Dùng query mục 10.4. **PASS:** zone-a 1,65/s, zone-b 2,20/s; chứng minh tổng bằng 3,85/s và RHS unique theo node.

### Nhiệm vụ 11 — Negative cases

Trong fixture:

1. Loại kube_pod_labels của checkout-b; anti-join xuất checkout-b.
2. Thêm hai mappings node khác nhau cho checkout-a; `group_left` báo duplicate RHS.
3. Thêm staging traffic lớn; production rate không đổi.
4. Cho một Counter reset; `rate` không âm vô cớ.
5. Loại hết 5xx series; ratio phải đi vào case no-data/fill policy.
6. Thêm multi-cluster cùng Pod names; join cần cluster trong khóa.

**PASS:** mỗi case có expected outcome và giải thích vì sao không dùng `or vector(0)` để che lỗi.

### Nhiệm vụ 12 — Đóng gói và kiểm thử recording rules

1. Tạo file `shop.rules.yml` theo mục 14.2 trong lab.
2. Tạo `shop.rules.test.yml` theo mục 15.2.
3. Chạy `promtool check rules shop.rules.yml`.
4. Chạy `promtool test rules shop.rules.test.yml`.
5. Trong Prometheus lab thật, verify Rules API và recording output labels.
6. Đưa recorded metrics vào Grafana panel, so với trực tiếp query gốc.
7. Đo query cost/recorded time series và thiết lập metadata coverage monitor.

**PASS:** unit tests theo oracle, output labels đúng, không có RHS duplicate, Grafana không che missing data. Đừng báo full Kubernetes integration PASS nếu chỉ chạy promtool fixture.

### 19.1. Bộ tiêu chí nghiệm thu chung

| ID | Điều kiện | Kết quả dự kiến |
| --- | --- | --- |
| A1 | Metric name/labels đúng data contract | Không có nhãn unexpected/dynamic |
| A2 | Selector prod không match staging | Zero staging series |
| A3 | Rate trước aggregate | Handles reset; không negative rates |
| A4 | Request rate per Pod/service | 1,10/2,20/0,55 và 3,30/0,55 |
| A5 | Error rate/ratio đúng unit | 0,30/0,05 errors/s và ~9,09% |
| A6 | Enrich node/team | Đủ 3 Pod mappings, info gauge=1 |
| A7 | Enrich zone | zone-a=1,65, zone-b=2,20 |
| A8 | Join RHS unique | No duplicate keys |
| A9 | Metadata coverage | Missing Pods được phát hiện |
| A10 | Multi-cluster safety | Keys bao gồm cluster khi cần |
| A11 | promtool | Rule syntax + numeric test pass |
| A12 | Grafana | Same datasource, labels, units/time range |
| A13 | Query cost | Bounded series, no label explosion |
| A14 | Security | Không lộ PII/secrets qua labels |
| A15 | Documentation | File có owner/version/công thức/rollback |

### 19.2. Mẫu báo cáo nghiệm thu

~~~text
Project: PromQL query ladder + metadata enrichment
Env/cluster/tenant:
Prometheus and kube-state-metrics versions:
Scrape interval and evaluation time:
Raw metric and labels:
RHS metrics/label allowlists:
Selector result count:
Per-Pod rate values:
Per-service rate/error ratio:
Node/team/zone enrichment outputs:
Join RHS duplicate-key checks:
Missing metadata anti-join outputs:
Rule file validation/unit tests:
Grafana query inspector and unit settings:
Query latency/cardinality:
Negative cases:
PASS / FAIL / INCONCLUSIVE:
Evidence, owner, rollback:
~~~

Nếu chưa có kube-state-metrics labels allowlist hoặc chưa thể chạy Prometheus server để kiểm tra thực tế, báo **INCONCLUSIVE** cho phần runtime integration và vẫn có thể PASS phần promtool fixture. Không tự thay đổi hệ thống production để ép một bài workshop thành công.

## 20. Câu hỏi tự kiểm tra kèm đáp án

### Câu 1 — Selector là requests/s?

`demo_http_requests_total{namespace="shop-prod"}` trả Counter tăng dần. Có thể trực tiếp gắn unit req/s cho panel không?

**Đáp án:** Không. Raw Counter là số đếm tích lũy, phải dùng `rate(counter[window])` cho tốc độ hoặc `increase` cho tăng trong cửa sổ.

### Câu 2 — Regex status 5xx

`status!="200"` có tương đương `status=~"5.."` không?

**Đáp án:** Không. Nó có thể gồm 201/3xx/4xx và cả series không có status; dùng `=~"5.."` cho 5xx codes ba chữ số theo contract.

### Câu 3 — Namespace isolation

Một query chỉ lọc `service="checkout"` có an toàn trên backend đa namespace không?

**Đáp án:** Không. Cần `namespace` và `cluster/tenant` nếu backend chung có cùng service name ở nhiều nơi.

### Câu 4 — rate trước hay sum trước?

Vì sao `sum(rate(counter[5m]))` đúng hơn `rate(sum(counter)[5m])`?

**Đáp án:** `rate` xử lý resets của từng Counter trước khi aggregate; cộng raw counters trước có thể che reset của một replica.

### Câu 5 — Không đủ samples

Chỉ có một scrape sample trong cửa sổ `[5m]`. `rate` có thể trả empty không?

**Đáp án:** Có. Cần ít nhất hai samples hợp lệ; chọn window phù hợp scrape interval và query time.

### Câu 6 — increase phải luôn integer?

Trong fixture, checkout 990 requests/5m. Trên production, `increase()` nhất thiết trả số nguyên?

**Đáp án:** Không. Extrapolation và timestamps khiến kết quả có thể là số thực; dùng tolerance và raw app event counts nếu cần chính xác tuyệt đối.

### Câu 7 — Đáp số service rate

Checkout-a=1,10/s, checkout-b=2,20/s. Tổng checkout?

**Đáp án:** 3,30 requests/s.

### Câu 8 — Tổng toàn namespace

Checkout 3,30/s, payment 0,55/s. Shop-prod tổng?

**Đáp án:** 3,85 requests/s.

### Câu 9 — Lỗi 5xx per service

Checkout-a 0,10/s, checkout-b 0,20/s, payment-a 0,05/s. Lỗi checkout và payment?

**Đáp án:** Checkout=0,30 errors/s; payment=0,05 errors/s.

### Câu 10 — Ratio hay percent?

Checkout 0,30 errors/s trên tổng 3,30 requests/s. Error ratio là bao nhiêu?

**Đáp án:** Khoảng 0,090909 = 9,09%. Đặt Grafana unit percentunit cho giá trị 0–1.

### Câu 11 — Mẫu số bằng 0

Khi không có traffic, tỷ lệ lỗi nên là 0% hay không đủ dữ liệu?

**Đáp án:** Cần policy, thường **insufficient traffic/No data** cho SLO, không tự coi 0/0 là 0% hợp lệ.

### Câu 12 — Không có status=500

Ứng dụng chưa đăng ký Counter lỗi, query tử số không có series. `error_rate/total_rate` có trả 0%?

**Đáp án:** Không tự động. Vector matching với tử số rỗng cho result rỗng; zero-fill chỉ khi source/denominator hợp lệ.

### Câu 13 — count là gì?

`count(demo_http_requests_total)` trong fixture có bao nhiêu?

**Đáp án:** 6 series (3 Pods × 2 statuses), không phải 231 requests/phút.

### Câu 14 — Top2 Pods

Hai Pods có throughput lớn nhất?

**Đáp án:** checkout-b 2,20/s và checkout-a 1,10/s.

### Câu 15 — p95 per service

Tại sao phải giữ `le` khi tổng hợp classic histogram buckets?

**Đáp án:** `histogram_quantile` cần bucket upper-bound labels để ước lượng phân phối; bỏ `le` làm mất cấu trúc histogram.

### Câu 16 — Average of p95

Có thể lấy trung bình p95 của hai Pods làm p95 service không?

**Đáp án:** Không. Phải gộp bucket rates của toàn service trước khi tính quantile; Pods có volume khác nhau.

### Câu 17 — Khóa join Pod→Node

Vế app rate có `namespace,pod,service`, vế `kube_pod_info` có `namespace,pod,node,uid`. Join key tối thiểu trong single cluster?

**Đáp án:** `on(namespace,pod)`, với RHS unique; thêm cluster khi nhiều clusters.

### Câu 18 — Ý nghĩa group_left(node)

`group_left(node)` làm gì?

**Đáp án:** Cho phép nhiều LHS series match một RHS info mapping và copy nhãn `node` từ RHS vào output; **không** cho phép RHS trùng khóa join.

### Câu 19 — Vì sao dùng phép nhân?

Tại sao metadata gauge nhân vào request rate mà không làm thay đổi value?

**Đáp án:** Info gauge thường là 1, `rate × 1 = rate`; phải xác minh metadata gauge semantics và RHS presence.

### Câu 20 — Metadata thiếu

Checkout-b có 2,20/s ở LHS nhưng không có `kube_pod_info`. Kết quả join thế nào?

**Đáp án:** Checkout-b biến mất khỏi inner arithmetic join; muốn biết nó thiếu mapping dùng `unless on(namespace,pod)`.

### Câu 21 — Duplicate nodes

Một Pod có hai series RHS nodes cùng `namespace,pod`. `group_left` sẽ tự chọn node nào?

**Đáp án:** Không chọn; query thường lỗi duplicate RHS. Cần sửa uniqueness/identity, không ép `max by(namespace,pod)` làm mất node.

### Câu 22 — Dedupe identical metadata

Hai kube-state-metrics replicas xuất cùng Pod→node mapping. Có thể dùng `max by(namespace,pod,node)` không?

**Đáp án:** Có thể, vì gauges info thường 1, và grouping đó loại duplicates **cùng mapping**; vẫn phải kiểm tra nhiều nodes/teams trên một key.

### Câu 23 — Label team xuất ở đâu?

Vì sao `kube_pod_labels` không có `label_team` dù Pod trong Kubernetes có label team?

**Đáp án:** Kube-state-metrics dùng `--metric-labels-allowlist` để quyết định label nào được export; cũng cần kiểm tra target/RBAC/version.

### Câu 24 — label_replace

`label_replace(kube_pod_labels,...,"team","$1","label_team","(.+)")` có thể khôi phục label team không tồn tại không?

**Đáp án:** Không. Nó chỉ đọc/biến đổi nhãn có trong source và match regex.

### Câu 25 — label_join

`label_join` có phải vector matching giữa hai metrics?

**Đáp án:** Không. Nó nối các label values **trên cùng series**; muốn thêm nhãn từ metric khác, dùng `on/group_left` hoặc feature phù hợp.

### Câu 26 — Two-hop zone

Tại sao không join app rate trực tiếp với `kube_node_labels` theo `namespace,pod`?

**Đáp án:** Node metric không có namespace/pod; phải qua `kube_pod_info` để lấy node rồi match node→zone.

### Câu 27 — Đáp số zone

node-east có checkout-a 1,10/s và payment-a 0,55/s; node-west có checkout-b 2,20/s. Zone-a/zone-b?

**Đáp án:** zone-a=1,65/s, zone-b=2,20/s.

### Câu 28 — Multi-cluster nodes

Hai clusters đều có node name `node-east`. Join `on(node)` có an toàn không?

**Đáp án:** Không. Cần `on(cluster,node)` với nhãn cluster đúng ở hai vế; không trộn tenants.

### Câu 29 — Series giảm sau join

Trước join có ba Pods, sau join còn hai. Có phải Prometheus làm mất request metric?

**Đáp án:** Chưa kết luận. Có thể metadata RHS thiếu một Pod khiến arithmetic join loại nó; kiểm tra anti-join và source count.

### Câu 30 — info() thực nghiệm

Hàm `info()` mặc định có thay cho `kube_pod_labels` join theo `namespace,pod` không?

**Đáp án:** Không theo giới hạn hiện hành: chức năng experimental chủ yếu target_info và keys job/instance; phải kiểm tra release/feature flag.

### Câu 31 — Recording rule và metric mới

Tạo recording rules có làm tăng TSDB series/sample writes không?

**Đáp án:** Có. Recording rules ghi kết quả trở lại TSDB, nên chỉ lưu những dimensions cần, tránh mọi tổ hợp label.

### Câu 32 — promtool check hay test?

`promtool check rules` PASS có chứng minh zone-a=1,65/s không?

**Đáp án:** Không. Cần `promtool test rules` với input_series và expected samples, hoặc query live với ground truth.

### Câu 33 — promtool input shorthand

`0+60x10` tại interval 1m biểu thị bao nhiêu samples, mỗi phút tăng bao nhiêu?

**Đáp án:** 11 samples từ phút 0 đến 10, tăng 60 units sau mỗi phút; rate lý tưởng = 1/s.

### Câu 34 — No data vs zero

Tại sao `sum(rate(metric[5m])) or vector(0)` có thể nguy hiểm cho monitoring?

**Đáp án:** Nó biến metric thiếu do exporter/TSDB lỗi thành 0 như thể có 0 traffic, che incident. Chỉ zero-fill case có policy và nguồn hợp lệ.

### Câu 35 — HA double counting

Nếu backend hiển thị hai replica streams và checkout=6,60/s thay vì 3,30/s, sửa bằng cách nào?

**Đáp án:** Xác minh HA dedup policy/replica labels và source pipeline; không tùy tiện `max` các Pod rates để giả dedup.

### Câu 36 — Tiêu chí PASS toàn dự án

Một dashboard Grafana hiển thị traffic và team đúng, nhưng anti-join phát hiện checkout-b thiếu node. Có được báo full PASS không?

**Đáp án:** Không. Data contract yêu cầu node/zone enrichment đầy đủ, nên phải báo missing metadata và FAIL/INCONCLUSIVE phần đó, dù các panels khác có giá trị hợp lý.

## 21. Checklist nghiệm thu bộ truy vấn

### Selector và dữ liệu đầu vào

- [ ] Metric `demo_http_requests_total` là Counter với schema nhãn đã xác minh.
- [ ] Selector giới hạn đúng namespace và cluster/tenant khi cần.
- [ ] Không match nhầm staging do bỏ `namespace`.
- [ ] Lấy tên metric/labels từ exporter hoặc TSDB thực, không suy theo tên ứng dụng.
- [ ] Có đủ ít nhất hai samples trong cửa sổ rate.
- [ ] Đã kiểm tra `up`/Targets để phân biệt scrape lỗi và metric vắng.
- [ ] Không đưa request ID, order ID, user ID hoặc token vào nhãn.
- [ ] Regex status `5..` thực sự tương ứng lỗi 5xx theo metric contract.
- [ ] Mọi số liệu test có ghi evaluation time, range/step và nguồn fixture.

### Tính toán và tổng hợp

- [ ] `rate` được dùng trên Counter trước `sum`.
- [ ] `increase` được hiểu là extrapolated change trong window, không tuyệt đối luôn integer.
- [ ] `sum by(namespace,service)` không làm rơi namespace ngoài ý muốn.
- [ ] Trong multi-cluster, `cluster` được giữ ở các aggregations liên quan.
- [ ] Error numerator và denominator có cùng key dimensions.
- [ ] Error ratio unit 0–1/percent được hiển thị đúng.
- [ ] Không coi denominator=0 là 0% lỗi hợp lệ.
- [ ] No-data policy rõ cho Counter lỗi chưa đăng ký.
- [ ] Topk được hiểu là top theo group/timepoint mong muốn.
- [ ] `count` phản ánh số series/Pod có data, không phải requests.
- [ ] Classic histogram giữ `le` khi tính p95.
- [ ] Không lấy trung bình p95 của Pods để làm p95 service.

### Ghép metadata và bảo toàn series

- [ ] `kube_pod_info` có `namespace,pod,node` và giá trị info gauge phù hợp.
- [ ] `kube_pod_labels` có `label_team` đã allowlist và policy owner.
- [ ] `kube_node_labels` có zone label đã allowlist.
- [ ] RHS unique theo `namespace,pod` cho Pod→Node/Team.
- [ ] RHS unique theo `node` hoặc `cluster,node` cho Node→Zone.
- [ ] Scrape KSM HA duplicates được nhận diện; conflicting mappings không bị giấu.
- [ ] Phép `on(...) group_left(...)` giữ đúng join keys; không dùng `group_right` sai chiều.
- [ ] Per-Pod rate được aggregate trước join để giới hạn LHS cardinality.
- [ ] Join không làm mất Pods: số series/tổng traffic trước-sau được đối chiếu.
- [ ] Có anti-join `unless` cho Pods thiếu node/team metadata.
- [ ] Khi metadata thiếu, hiển thị Unknown/FAIL có giải thích, không zero-fill bừa.
- [ ] Label rename qua `label_replace` chỉ chạy trên source label có thật.
- [ ] Không dùng `label_join` thay arithmetic vector matching.
- [ ] Historical metadata/Pod rescheduling và staleness đã được xét.
- [ ] Multi-cluster Pod/node collisions có được test với nhãn cluster.

### Recording rules, test và Grafana

- [ ] Có rules file theo output metric contract, tránh ghi quá nhiều combinations.
- [ ] `promtool check rules` PASS trên đúng định dạng rules file.
- [ ] `promtool test rules` dùng fixtures và oracle số có thể tính tay.
- [ ] Fixtures cover 3 Pods, 2 services, 2 teams, 2 nodes và 2 zones.
- [ ] Numeric outputs checkout=3,30, payment=0,55, zone-a=1,65, zone-b=2,20 trong fixture.
- [ ] Negative tests cover missing metadata, duplicate mapping, reset, no traffic và staging isolation.
- [ ] Rule group evaluation errors/duration được giám sát.
- [ ] Grafana datasource UID/tenant/backend đúng.
- [ ] Query Inspector khớp với expression, macro expansion, time range/step.
- [ ] Dashboard phân biệt req/s, error ratio và seconds.
- [ ] Panel No data không bị hóa thành zero khi exporter/TSDB lỗi.
- [ ] Metrics recording và query cost đáp ứng cardinality/query latency budget.
- [ ] Chỉ báo PASS sau khi runtime integration được xác nhận, không chỉ unit fixtures.

**Tóm lược:** Một bộ PromQL có thể vận hành phải có **selector chính xác → rate theo từng Counter → aggregation theo dimensions rõ → vector matching với metadata duy nhất → tổng hợp ngữ cảnh → kiểm tra không mất/nhân đôi series → recording rules và kiểm thử tự động**. Các con số trong fixture chỉ là oracle của bài học; trên hệ thống thật luôn xác minh labels, timestamps, KSM allowlist, cluster identity, HA dedup và chi phí query. Trong mọi trường hợp, **metadata missing hoặc query No data không đồng nghĩa traffic bằng 0**.

## 22. Tài liệu tham khảo

- [Prometheus — Querying basics: instant/range vector, labels, staleness và metric selectors](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Operators: vector matching, on/ignoring, group_left/group_right, aggregation](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Query functions: rate, increase, resets, histogram_quantile, label_replace, label_join, info](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Query examples: HTTP error ratios, histogram queries](https://prometheus.io/docs/prometheus/latest/querying/examples/)
- [Prometheus — Histograms and summaries best practices](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Data model and naming](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — Unit testing for rules, input_series, promql_expr_test, fuzzy_compare](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus — Recording rules and evaluation groups](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules, for semantics and result vectors](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — HTTP API: query, query_range, rules, targets and warnings](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Service discovery and relabeling configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Metric and label naming best practices](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Experimental info function limitations and target_info keys](https://prometheus.io/blog/2025/12/16/introducing-info-function/)
- [kube-state-metrics — Pod metrics: kube_pod_info/kube_pod_labels and labeling](https://github.com/kubernetes/kube-state-metrics/blob/main/docs/metrics/workload/pod-metrics.md)
- [kube-state-metrics — Node metrics: kube_node_labels](https://github.com/kubernetes/kube-state-metrics/blob/main/docs/metrics/cluster/node-metrics.md)
- [kube-state-metrics — CLI arguments and metric labels allowlist](https://github.com/kubernetes/kube-state-metrics/blob/main/docs/developer/cli-arguments.md)
- [Prometheus Operator — ServiceMonitor and PodMonitor API](https://prometheus-operator.dev/docs/api-reference/api/)
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/)
- [Grafana — Prometheus query editor and rate interval macros](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Kubernetes — Recommended app labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/)
