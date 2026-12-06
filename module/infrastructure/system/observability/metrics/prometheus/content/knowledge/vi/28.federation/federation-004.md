# Federation phân cấp cho chỉ số tổng hợp liên vùng

## 1. Bài toán: hàng chục vùng, một bức tranh vận hành toàn cục

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus được vận hành từ scrape, service discovery/relabeling, thiết kế labels và PromQL cho đến recording/alerting rules, TSDB, Grafana và xử lý hiệu năng/cardinality. Ở một cụm đơn, Prometheus có thể trực tiếp scrape các ứng dụng rồi chạy dashboard/rules trên dữ liệu chi tiết. Khi mở rộng sang **nhiều vùng địa lý hoặc nhiều data center**, cách làm “một Prometheus trung tâm scrape mọi Pod/host” thường gặp giới hạn:

- Trung tâm không có mạng truy cập trực tiếp tới các exporters nội bộ của từng vùng.
- Lưu lượng mạng liên vùng tăng theo **số series × tần suất scrape**, không theo số KPI thật sự cần xem.
- Trung tâm phải giữ nhiều labels chi tiết như `instance`, `pod`, `container`, `route` hoặc `node`, gây áp lực TSDB và PromQL.
- Khi một liên kết liên vùng lỗi, việc scrape chi tiết có thể mất dữ liệu/giảm độ tin cậy dù Prometheus ở vùng vẫn hoạt động.
- Nhóm NOC/SRE toàn cục thường chỉ cần **throughput, error ratio, latency distribution và health theo vùng**, còn điều tra từng instance nên diễn ra tại vùng nguồn.

**Federation phân cấp** giải quyết bài toán bằng cách để Prometheus cấp dưới **thu thập chi tiết và tạo những recording rules tổng hợp**, còn Prometheus cấp trên **scrape có chọn lọc** những time series tổng hợp đó qua endpoint `/federate`. Dữ liệu vẫn sử dụng mô hình pull của Prometheus, nhưng cấu trúc mạng gần giống cây quan sát nhiều tầng.

Ví dụ: vùng **north** có 300 Pods và vùng **south** có 450 Pods, mỗi vùng xử lý hàng nghìn metrics. Bảng điều hành toàn cục chỉ cần:

| Chiều phân tích | Ở Prometheus vùng | Ở Prometheus global |
| --- | --- | --- |
| Pod/container/instance | Giữ để debug | **Không kéo đại trà** |
| Requests theo service/status | Dữ liệu gốc + rate/aggregate | Chỉ rate tổng hợp theo region/service/status |
| Latency histogram buckets | Buckets gốc theo instance | Chỉ bucket rates đã sum theo region/service/`le` |
| Queue depth | Gauges gốc theo instance | Tổng hoặc max theo region/service |
| Target failure | Chi tiết từng target | Signal federation target và metric health gộp |
| Retention và log khám phá lỗi | Theo policy địa phương | Theo nhu cầu tổng hợp toàn cục |

### Mục tiêu của bài

Sau khi học, bạn sẽ có thể:

1. Phân biệt **federation phân cấp** với cross-service federation, remote write, remote read và Thanos/Mimir-style global query.
2. Giải thích `/federate`, tham số `match[]`, `honor_labels: true` và cách nguồn/đích xử lý identity của series.
3. Thiết kế **local → regional → global** hoặc **regional → global**, đảm bảo tầng trên nhận **aggregate series**, không copy bừa mọi metrics gốc.
4. Viết recording rules đúng semantics: **`rate` từng Counter trước khi `sum`**, giữ các dimensions cần thiết và **không lấy trung bình các percentile**.
5. Tổng hợp multi-region **request rate, error ratio, histogram buckets/p95 và Gauge** mà tránh đếm đôi hoặc đánh mất trọng số.
6. Hiểu ảnh hưởng của evaluation/scrape intervals, staleness, timestamp, region outage và partial global data tới dashboard/SLO/alerts.
7. Dựng lab **hai Prometheus vùng + một Prometheus global + hai exporters**, verify bằng `promtool`, `/federate` và PromQL Query API.
8. Có runbook kiểm tra nhãn `region`/`cluster`, duplicate series, high cardinality, query cost và bảo mật các endpoints.

## 2. Federation là gì? Không phải tất cả dữ liệu phải về một nơi

**Prometheus federation** là chức năng cho phép một Prometheus **scrape những series đang có** của một Prometheus khác. Mỗi Prometheus server cung cấp endpoint:

```text
GET /federate?match[]=<instant-vector-selector>
```

Prometheus ở tầng trên đóng vai trò **scraper**: nó gọi `/federate` của server tầng dưới theo lịch, parse các metrics nhận được rồi ghi vào **TSDB của chính tầng trên**.

Đường đi:

```text
exporter -> region Prometheus local TSDB
                     |
                     | regional recording rules
                     v
              aggregate time series
                     |
        global Prometheus GET /federate
                     |
                     v
               global TSDB -> Grafana / global rules
```

### Federation nhận **series values**, không chuyển truy vấn PromQL nguyên vẹn

Một URL như:

```text
/federate?match[]=region_service:requests:rate2m
```

có nhiệm vụ **chọn series** được xuất, không phải một câu hỏi “hãy đánh giá `sum(rate(...))` tùy ý trên dữ liệu lịch sử”. `match[]` là **instant vector selector**, như tên metric, `up` hoặc `{__name__=~"region_service:.*"}`; không phải chỗ để viết `sum(rate(metric[5m]))`.

Nếu cần aggregate phức tạp, hãy tính trước bằng **recording rules tại vùng**, rồi federation **kết quả đã ghi**. Cách này tránh gửi nhiều raw Counter/histogram series qua đường liên vùng.

### Federation **không tự backfill lịch sử**

`/federate` xuất **giá trị hiện tại của các selected series** tại mỗi lần scrape. Khi cấu hình global federation hôm nay, Prometheus cấp trên không tự tải toàn bộ các tháng dữ liệu đã lưu trên vùng. Nếu global down một giờ, federation không tự phát lại toàn bộ một giờ missing samples chỉ nhờ việc source còn retention dài. Cần thiết kế riêng cho historical migration/backfill hoặc dùng remote-storage/query architecture phù hợp.

## 3. Mô hình 2 tầng và 3 tầng

### Hai tầng: regional → global

```mermaid
flowchart TB
  E1["Exporters vùng North"] --> RN["Prometheus North\nscrape + rules + local TSDB"]
  E2["Exporters vùng South"] --> RS["Prometheus South\nscrape + rules + local TSDB"]
  RN -->|"/federate: selected aggregates"| G["Prometheus Global\naggregated TSDB + PromQL"]
  RS -->|"/federate: selected aggregates"| G
  G --> D["Grafana global / Alerting"]
  RN --> DN["Grafana / runbook North"]
  RS --> DS["Grafana / runbook South"]
```

Mô hình này rất phù hợp khi số vùng chưa quá lớn và global Prometheus có thể kết nối trực tiếp tới endpoints `/federate` của mỗi vùng.

### Ba tầng: site → region → global

```mermaid
flowchart TB
  A1["Site A1 detailed metrics"] --> RA["Region A federation + rollups"]
  A2["Site A2 detailed metrics"] --> RA
  B1["Site B1 detailed metrics"] --> RB["Region B federation + rollups"]
  B2["Site B2 detailed metrics"] --> RB
  RA -->|"Only region-level KPI series"| G["Global aggregation layer"]
  RB -->|"Only region-level KPI series"| G
  G --> GO["Company-wide SLO / capacity dashboards"]
```

Ở mỗi tầng cần trả lời **aggregate này còn mang ý nghĩa khi aggregate tiếp hay không?** Ví dụ region-level **request rate** có thể sum thành global request rate; nhưng region-level **p95 latency** không thể đơn giản cộng hoặc lấy trung bình để có global p95. Cần đưa **bucket rates** hoặc dữ liệu phân phối phù hợp để tái tính tại tầng cao.

### Phân tách trách nhiệm

| Tầng | Nguồn dữ liệu | Đầu ra và người dùng |
| --- | --- | --- |
| Site/cluster | Raw counters, gauges, histograms, target discovery | Instance-level troubleshooting và local alerts |
| Region | Local queries hoặc federation site; regional recording rules | Service-level traffic, errors, bucket rates, resource totals |
| Global | Chỉ các aggregates được phép qua federation | Global SLO, so sánh vùng, rollout/incident overview |

**Không phải cứ thêm tầng thì hệ thống tự mở rộng vô hạn.** Mỗi tầng có scrape, ingest, TSDB cardinality, HA, retention, query/rule costs và failure domains riêng; một global Prometheus duy nhất vẫn có giới hạn khả năng mở rộng.

## 4. Hai trường hợp federation và vì sao bài này tập trung hierarchy

Tài liệu Prometheus mô tả hai tình huống nổi bật:

**Hierarchical federation:** nhiều Prometheus cấp dưới thu thập dữ liệu chi tiết; cấp trên chỉ lấy **một tập nhỏ series tổng hợp**, để có bức tranh vận hành toàn vùng/toàn hệ thống.

**Cross-service federation:** một Prometheus của service A muốn dùng thêm dữ liệu có trên Prometheus của service B (ví dụ service metrics kết hợp resource usage của cluster). Nó có thể federation những series liên quan về cùng nơi để query/alert.

Bài này chuyên sâu vào **hierarchical federation cho chỉ số tổng hợp liên vùng**. Cross-service federation được nhắc đến khi so sánh kiến trúc, nhưng không thay mục tiêu của bài thành sao chép mọi metrics giữa hai hệ thống.

## 5. Hợp đồng endpoint `/federate` và `match[]`

Trên **source Prometheus**, endpoint:

```text
GET http://source:9090/federate
```

yêu cầu **ít nhất một tham số `match[]`**. Mỗi giá trị là một **instant vector selector**.

Ví dụ một metric cụ thể:

```bash
curl -fsSG \
  --data-urlencode 'match[]=region_service:requests:rate2m' \
  'http://127.0.0.1:9091/federate'
```

Ví dụ nhiều selectors:

```bash
curl -fsSG \
  --data-urlencode 'match[]=region_service:requests:rate2m' \
  --data-urlencode 'match[]=region_service:duration_bucket:rate2m' \
  'http://127.0.0.1:9091/federate'
```

Ví dụ chọn bằng metric-name regex:

```bash
curl -fsSG \
  --data-urlencode 'match[]={__name__=~"region_service:.*"}' \
  'http://127.0.0.1:9091/federate'
```

### Có nhiều `match[]` thì sao?

Các series matching được **hợp nhất thành union**; một series khớp nhiều selectors không có nghĩa endpoint bắt buộc xuất bản sao nhiều lần. Trong production, selector **cụ thể** giúp tránh tải nhầm raw metrics, tăng network/cardinality và vô tình để lộ thông tin nhạy cảm.

### Vì sao dùng `-G --data-urlencode`?

`curl -G` đưa form parameters vào URL query string của GET; `--data-urlencode` mã hóa dấu ngoặc, nháy, dấu cách và các ký tự như `&`/`+` trong selector. Không nối thủ công `?match[]={__name__=~"..." }` rồi hy vọng mọi shell/proxy đều giữ nguyên.

### Không phải query_range API

`/federate` khác:

- `/api/v1/query` — thực thi một PromQL instant query và trả JSON.
- `/api/v1/query_range` — đánh giá PromQL lặp theo `start/end/step` rồi trả JSON.
- `/api/v1/write` — binary remote-write receiver, không phải federation.
- `/api/v1/read` — remote-read protocol cho raw samples/chunks, không phải federation.

Một scrape job global cần **`metrics_path: /federate`**, không phải `/api/v1/query`.

## 6. Cấu hình global federation chuẩn và ý nghĩa `honor_labels`

Ở Prometheus **đích**, thêm scrape job:

```yaml
scrape_configs:
  - job_name: federate-regions
    scrape_interval: 30s
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - 'region_service:requests:rate2m'
        - 'region_service:duration_bucket:rate2m'
        - 'region_service:queue_depth:sum'
    static_configs:
      - targets:
          - 'prom-north:9090'
          - 'prom-south:9090'
```

Các ý chính:

1. **`job_name`** là tên scrape job trên global, dùng để quan sát target health.
2. **`metrics_path: /federate`** là đường xuất selected series ở nguồn.
3. **`honor_labels: true`** giữ label values do source cung cấp khi xung đột với target labels mà global định gán (ví dụ `job`/`instance`). Đây là lựa chọn được tài liệu Prometheus khuyến nghị cho federation.
4. **`params: 'match[]'`** có ít nhất một selector. Mỗi giá trị ở danh sách tạo một lần xuất hiện parameter.
5. **`static_configs.targets`** là địa chỉ **Prometheus vùng**, không phải địa chỉ exporters gốc.
6. **`scrape_interval: 30s`** là tần suất global snapshot, không phải độ phân giải nguyên thủy của raw metrics ở vùng.

### Tại sao `honor_labels: false` gây sai ngữ cảnh?

Nếu source xuất:

```text
region_service:requests:rate2m{job="checkout",region="north"} 10
```

và global scrape job `federate-regions` thêm `job="federate-regions"`, khi `honor_labels: false` xảy ra xung đột, label từ source có thể bị đổi thành `exported_job="checkout"` và label server-side trở thành `job="federate-regions"`. Các dashboard/recording rules kỳ vọng `job="checkout"` sẽ không còn matching như ban đầu. Với `true`, source label được giữ.

Trong lab, recording rules chủ động loại các labels như `job`/`instance` bằng aggregation, nhưng vẫn dùng `honor_labels: true` để giữ đúng **hợp đồng federation** và tránh rủi ro khi về sau thêm metrics khác.

### Federation không phải bắt buộc trust labels từ mọi nguồn

`honor_labels: true` nghĩa là đích tôn trọng labels mà source trả; vì vậy phải **giới hạn source và xác minh nhãn**, không dùng federation endpoints không đáng tin cậy để đưa mọi series vào global TSDB. Nếu cần ràng buộc `region`, xác thực đúng source identity bằng TLS/auth/network policy và data contract, không chỉ tin giá trị một label.

## 7. Những gì thực sự được chuyển lên: thiết kế “aggregates only”

Một vùng có 3.000 raw series cho:

```text
demo_checkout_requests_total{
  service="checkout",
  instance="pod-017",
  method="GET",
  code="200"
}
```

Nếu global chọn rộng `{__name__=~".+"}` hoặc `{job=~".+"}`, hệ thống có thể chuyển gần toàn bộ raw series lên tầng trên. Điều đó **mất mục đích của federation phân cấp**.

Thay vào đó, tạo recording rule tại vùng:

```promql
sum by (service, code) (
  rate(demo_checkout_requests_total[2m])
)
```

và ghi kết quả dưới metric riêng:

```text
region_service:requests:rate2m{region="north",service="checkout",code="200"}
```

Lúc này, global chỉ scrape ba/chục series theo service/status/region thay vì hàng nghìn series theo Pod.

### Quy tắc chọn dimensions để giữ

| Dimension | Giữ ở region aggregate? | Lý do |
| --- | --- | --- |
| `region` | **Bắt buộc** khi so liên vùng | Tách biệt nguồn và tránh collisions |
| `service` | Có | So sánh service và tính tổng global |
| `code` hoặc status class | Có khi cần error ratio | Phân biệt lỗi 5xx với tổng requests |
| `le` | **Bắt buộc** với classic histogram buckets | Để recompute p95/p99 toàn cục |
| `instance`/`pod`/`container` | Thường bỏ ở tier global | Giảm series cardinality |
| `request_id`/`user_id` | Không | Cardinality và privacy không phù hợp metrics |
| `cluster`/`zone` | Giữ khi có use case | Drill-down liên cụm trong cùng region |
| `replica` | Chỉ khi cần HA/dedup | Không mặc định cộng đôi các replicas |

**Aggregation làm mất thông tin chi tiết** và không thể “phục hồi” chỉ bằng PromQL ở global. Thiết kế riêng dashboard toàn cục với thao tác drill-down sang Prometheus vùng khi cần phân tích nguyên nhân.

## 8. Semantics quan trọng: tổng hợp một rate khác tổng hợp một Counter

Với Counter ở nhiều instances:

```text
requests_total{instance="a"} = 1000
requests_total{instance="b"} = 400
```

Nếu instance a restart, Counter a có thể reset về 0. Câu:

```promql
rate(
  sum by (service) (
    demo_checkout_requests_total
  )[5m:]
)
```

**không phải cách được khuyến nghị** để tạo regional request rate: Counter resets đã bị trộn khi `sum` trước, khiến `rate` không phân biệt được nguồn reset. Cú pháp subquery trong ví dụ chỉ để minh họa nguy cơ thứ tự tính toán.

Cách đúng:

```promql
sum by (service, code) (
  rate(demo_checkout_requests_total[2m])
)
```

**`rate` trên từng Counter series trước, `sum` sau.** Ở tầng global, bạn đã có những **rate per second (Gauge-like recorded series)**, vì vậy:

```promql
sum by (service) (
  region_service:requests:rate2m
)
```

đúng với mục tiêu cộng throughput across regions. **Không** gọi `rate(region_service:requests:rate2m[5m])`: recorded rate không còn là Counter tăng đơn điệu; dùng `rate` một lần nữa tạo một con số về biến thiên của rate, không phải requests/s.

## 9. Global request rate và error ratio: cộng tử số/mẫu số trước

Giả sử các regional recording rules đã chuẩn hóa:

| Vùng | Rate 2xx (requests/s) | Rate 5xx (requests/s) | Tổng rate | Error ratio |
| --- | ---: | ---: | ---: | ---: |
| North | 8 | 2 | 10 | 20% |
| South | 5 | 1 | 6 | 16,67% |
| **Global** | **13** | **3** | **16** | **18,75%** |

Tổng toàn cục:

\[
R_\mathrm{global} = \sum_{\mathrm{region}, \mathrm{code}} R_{\mathrm{region},\mathrm{code}} = 16\ \mathrm{requests/s}
\]

Error ratio toàn cục:

\[
\mathrm{ErrorRatio}_\mathrm{global}=\frac{\sum R_{\mathrm{5xx}}}{\sum R_\mathrm{all}}=\frac{3}{16}=18.75\%.
\]

Trong PromQL tầng global:

```promql
sum by (service) (
  region_service:requests:rate2m
)
```

```promql
sum by (service) (
  region_service:requests:rate2m{code=~"5.."}
)
/
sum by (service) (
  region_service:requests:rate2m
)
```

Đây là **tỷ lệ có trọng số theo số requests**: các vùng có lượng traffic khác nhau đóng góp đúng tỷ trọng.

### Sai lầm: trung bình cộng các error ratio vùng

```text
(20% + 16,67%) / 2 = 18,335%   <-- không phải global request-weighted ratio
```

Sai số có thể rất lớn nếu một vùng chỉ có vài requests/s còn vùng khác có hàng nghìn requests/s. Đối với các tỷ lệ có thể gộp, **giữ tử số và mẫu số ở tầng vùng**, không chỉ xuất scalar ratio đã làm mất trọng số.

### Xử lý mẫu số bằng 0

Khi vùng/service chưa có requests, denominator có thể bằng 0, bị thiếu hoặc tạo NaN/+Inf tùy biểu thức và vector matching. Không lấy tỷ lệ bằng 0 như một mặc định cho **No data**. Nếu muốn tránh division-by-zero ở dashboard, hãy xử lý trạng thái “không có traffic” có chủ đích (panel transformations hoặc expressions phù hợp), đồng thời giữ alert riêng cho expected metrics bị thiếu.

### Status labels phải chuẩn hóa

Nếu vùng North phát `code="500"` và South phát `status="500"`, phép `{code=~"5.."}` bỏ sót South. Chuẩn hóa recording rules/label dimensions ở tầng vùng hoặc có quy tắc chuyển đổi có kiểm thử trước federation; không dùng phép tổng vô điều kiện trên các metric có data contracts khác nhau.

## 10. Global p95 latency: không lấy trung bình p95 các vùng

**Percentile không phải một đại lượng cộng tuyến tính.** Nếu North p95 = 150 ms và South p95 = 600 ms, phép:

```text
(150 ms + 600 ms) / 2 = 375 ms
```

không cho global p95. Nó bỏ qua số requests từng vùng và phân phối độ trễ của từng request.

### Dùng classic histogram bucket rates

Tại vùng, recording rule:

```promql
sum by (service, le) (
  rate(demo_checkout_duration_seconds_bucket[2m])
)
```

Lưu thành:

```text
region_service:duration_bucket:rate2m{
  region="north",
  service="checkout",
  le="0.5"
}
```

Ở global, cộng các **bucket rates cùng ngưỡng `le`** rồi tính quantile:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    region_service:duration_bucket:rate2m
  )
)
```

Các buckets phải có **ranh giới nhất quán và đơn vị giống nhau** giữa vùng (ví dụ tất cả dùng giây, không vùng này dùng milliseconds). Histogram buckets mang tính **tích lũy**: bucket `le="0.5"` đếm các quan sát có duration ≤0.5 giây; không phải bucket rời. `histogram_quantile` nội suy từ histogram đã gộp, nhưng kết quả vẫn là **ước lượng phụ thuộc bucket resolution**.

### Vì sao cần giữ `le`?

Nếu regional rule làm:

```promql
sum by (service) (
  rate(demo_checkout_duration_seconds_bucket[2m])
)
```

và bỏ `le`, bạn không còn biết mỗi giá trị đại diện cho bucket ngưỡng nào. Global không thể tái dựng phân phối histogram để tính quantile. Đây là lỗi aggregation **mất dimension bắt buộc**, không sửa được bằng `label_replace` sau đó.

### Native histograms thì sao?

Native histograms có mô hình dữ liệu khác classic `_bucket` series. Trong các Prometheus versions hỗ trợ, việc aggregate/`histogram_quantile` có thể thực hiện trực tiếp trên native histogram samples theo ngữ nghĩa phù hợp; nhưng federation native histograms cần **`scrape_native_histograms: true`** ở Prometheus tầng trên và khả năng đàm phán exposition/protobuf phù hợp. Không tự dùng classic bucket rules với native histogram mà không xác nhận các metric được exporter phát và các schema có tương thích.

## 11. Gauges: chọn sum, max, avg có trọng số theo ngữ nghĩa

**Gauge không mang semantics Counter**, vì vậy không áp `rate` máy móc trước aggregate. Với một service có nhiều hàng đợi:

```text
demo_checkout_queue_depth{instance="a"} = 3
demo_checkout_queue_depth{instance="b"} = 4
```

nếu business định nghĩa “số jobs chờ tại tất cả workers”, regional rule:

```promql
sum by (service) (demo_checkout_queue_depth)
```

đúng với mục tiêu **tổng backlog**. Sau federation, global có thể:

```promql
sum by (service) (
  region_service:queue_depth:sum
)
```

để tính backlog trên tất cả vùng, miễn **mỗi worker/queue không bị scrape trùng**.

### Không phải Gauge nào cũng nên sum

| Gauge | Aggregate thường có ý nghĩa | Cảnh giác |
| --- | --- | --- |
| Số requests đang xử lý trên các pods | `sum` | Chỉ khi mọi pod độc lập |
| Queue depth của các hàng đợi tách rời | `sum` | Không cộng đôi một queue được nhiều exporter báo |
| Dung lượng disk bytes của nodes | `sum` theo thiết kế | Tránh cộng replica/overcommit nếu KPI khác |
| CPU usage ratio của mỗi instance | `avg` có ngữ cảnh hoặc weighted | Không coi simple mean là global CPU utilization |
| Memory utilization percentage | Weighted theo bytes/capacity | Trung bình percentages có thể sai |
| Temperature | `max` hoặc histogram quan sát, tùy use case | Không sum các độ C |
| Số vùng đang hoạt động | `count` hoặc expected inventory | Không chỉ nhìn dữ liệu còn tới |

Nếu cần tỷ lệ utilization toàn vùng, regional recording rules nên cung cấp **used bytes** và **capacity bytes** riêng, rồi global tính `sum(used)/sum(capacity)`. Đó là nguyên tắc **giữ thành phần cộng được** cho tỷ số có trọng số.

## 12. Naming contract cho recording rules giữa các vùng

Tránh đặt tên một series tổng hợp giống hệt Counter raw để người đọc hiểu sai. Một naming convention:

```text
region_service:requests:rate2m
region_service:duration_bucket:rate2m
region_service:queue_depth:sum
```

Trong bài, các tên dùng prefix `region_service:` để dễ chọn qua `/federate`; đây là convention của lab, **không phải định dạng bắt buộc** của Prometheus. Tên recording rules cần là metric name hợp lệ. Giữ tên/labels ổn định qua các vùng để global query đúng contract.

| Metric | Type/semantics sau recording | Labels được giữ | Đơn vị |
| --- | --- | --- | --- |
| `region_service:requests:rate2m` | Recorded rate (Gauge-like) | `region,service,code` | requests/s |
| `region_service:duration_bucket:rate2m` | Recorded cumulative bucket rate | `region,service,le` | observations/s |
| `region_service:queue_depth:sum` | Sum Gauge | `region,service` | queued items |

Một tên có `rate2m` chỉ đúng nếu biểu thức thật sự dùng cửa sổ `[2m]`. Khi đổi từ 2m sang 5m, cân nhắc đổi metric name và migrate dashboards/rules có versioning rõ; không đổi ngầm định nghĩa nhưng giữ tên khiến dữ liệu trước/sau migration bị hiểu nhầm.

### Regional rule labels nên được đặt ở đâu?

Trong lab:

```yaml
labels:
  region: north
```

được đặt tại **rule** để series aggregate có `region` ngay ở TSDB vùng. Đây là cách rõ ràng cho dashboard địa phương và federation.

Trong production, `global.external_labels.region` cũng là một cơ chế thêm nhãn khi giao tiếp với hệ thống bên ngoài, bao gồm federation. Nhưng **external labels không tự xuất hiện trên mọi raw series trong local PromQL**. Nếu bạn dùng cả rule label và external label cùng tên, phải đảm bảo cùng giá trị và không giả định external label “ghi đè” rule label. Dùng một **source of truth** để tránh sai danh tính vùng.

## 13. Chọn nhãn để tránh va chạm TSDB khi global scrape nhiều vùng

Hai server cùng có:

```text
region_service:requests:rate2m{service="checkout",code="200"} 8
region_service:requests:rate2m{service="checkout",code="200"} 5
```

nếu tầng global không nhận được nhãn `region` hoặc nhãn định danh nguồn khác, hai streams có thể bị hiểu là **cùng time series**. Hệ quả:

- Mẫu có cùng timestamp khác value tạo **duplicate timestamp conflict**.
- Mẫu lệch timestamp giữa nguồn có thể xen kẽ **out-of-order**.
- Mẫu được ingest có thể dao động giữa các vùng và làm global sum sai.
- Alerts có thể không phân biệt vùng gây sự cố.

Sửa tại **label contract**: mỗi regional aggregate phải có `region` xác thực và ổn định. Không thêm label `random_id` mỗi lần scrape để tránh xung đột; làm vậy gây cardinality explosion và phá mô hình time series.

### Label từ target scrape federation có nên đè region không?

Không nên tùy ý đặt:

```yaml
static_configs:
  - targets: ["prom-north:9090"]
    labels:
      region: some-other-region
```

và hy vọng nó trở thành nguồn xác thực. Với `honor_labels:true`, nếu source đã trả `region="north"`, giá trị source được giữ khi conflict. Do đó cần **xác minh identity của endpoint** bằng trust policy và cross-check nhãn, chứ không dùng target labels mâu thuẫn.

### HA Prometheus replicas

Hai replicas `north-a` và `north-b` cùng ghi regional aggregate:

- Nếu global scrape **cả hai** với cùng labelset `region="north"`, có thể bị duplicate/OOO hoặc scrape không ổn định.
- Nếu global gắn `replica=a/b` để tách series, phép `sum by(region)` có thể **đếm đôi**.
- Federation **không tự làm deduplication HA** theo khái niệm logical source.

Một thiết kế đơn giản là scrape **một active logical representative** mỗi vùng với failover được quản lý, hoặc dùng một query layer/backend có HA dedup được hỗ trợ. Nếu chọn HA federation nhiều replicas, phải xác định cách xử lý missing, overlap và khử trùng lặp theo product/topology thay vì xóa nhãn mù quáng.

## 14. Định kỳ ghi rules và scrape federation: chênh lệch là bình thường

Trong lab:

```text
Exporter scrape tại vùng:       mỗi 5s
Regional recording rules:      mỗi 15s
Global /federate scrape:       mỗi 30s
Global recording/alert rules:  mỗi 30s (nếu có)
```

Global nhận **những samples tại thời điểm scrape** từ regional recorded series, chứ không nhận toàn bộ điểm trong khoảng 30 giây đã trôi qua. Do đó global có **độ phân giải thấp hơn** và thêm một vài bước latency.

### Data flow theo thời điểm (minh họa)

```text
12:00:05  Regional scrape demo metrics
12:00:15  Regional recording rules evaluate
12:00:30  Global /federate scrape regional aggregate
12:01:00  Global /federate scrape again
```

Nếu regional rule evaluation thất bại/timestamp data stale, global có thể nhận series cũ trong lookback hoặc không thấy series; một lần scrape thành công **không đảm bảo mọi KPI có sample mới**. Quy tắc `for` của alert tại global phải xét latency/hệ thống chập chờn, không coi thiếu một mẫu aggregate là workload bằng 0.

### `honor_timestamps` và timestamp nguồn

Federation scrape có thể mang sample timestamps nguồn; mặc định Prometheus thường tôn trọng explicit timestamps trong exposition tùy config. Đừng đổi `honor_timestamps:false` chỉ để “xóa lag”: điều đó có thể **thay nghĩa timestamp** thành thời điểm global scrape, làm metric có vẻ mới hơn dữ liệu thực tế. Khi troubleshooting, so **evaluation timestamps**, **scrape timestamps** và **latest source data** thay vì gắn nhãn mọi độ trễ là lỗi.

### Khuyến nghị tần suất

Chọn scrape interval global gần hoặc chậm hơn interval ghi regional aggregate sao cho chi phí hợp lý và freshness đáp ứng SLO. Một global scrape 1s không tự tạo thêm resolution hữu ích nếu regional rules chỉ chạy 30s/lần; còn global scrape 5m có thể bỏ lỡ các biến động ngắn dù local vẫn ghi đầy đủ.

## 15. Missing region làm global KPI “trông đẹp hơn”

Giả sử North trả error rate 2/s, South trả 1/s. Khi South mất federation, global query:

```promql
sum by (service) (
  region_service:requests:rate2m{code=~"5.."}
)
```

có thể giảm từ **3/s xuống 2/s**, dù South thật sự **không gửi dữ liệu**, chứ không phải South hết lỗi. Một global dashboard chỉ hiển thị giá trị 2/s có nguy cơ gây kết luận sai.

### Phải theo dõi completeness song song

Một tín hiệu:

```promql
up{job="federate-regions"}
```

cho thấy global scrape từng Prometheus vùng thành công hay không. Nhưng `up=1` không xác nhận **regional recording rule đã chạy đúng** hoặc aggregate metric thực sự còn được xuất.

Nếu biết trước có **2 vùng**:

```promql
sum(up{job="federate-regions"})
```

trả 2 khi cả hai scrape targets UP. Trong production cần kiểm kê **expected regions** từ inventory độc lập; nếu một vùng mất hoàn toàn khỏi service discovery, `sum(up)` có thể không phản ánh “đáng lẽ có vùng đó”. Đừng dùng static expectation `2` để làm quy tắc cho hệ thống có số vùng thay đổi mà không versioning inventory.

### “Có aggregate” khác “scrape source UP”

```promql
count by (region) (
  region_service:requests:rate2m
)
```

giúp quan sát series aggregate đang có mặt. Nhưng số series không có nghĩa tất cả services đã đủ: nếu một service vừa bị xóa khỏi deployment hợp lệ hoặc metrics biến mất do lỗi, cần một **expected service inventory** để phân biệt. Số liệu **No data** phải được hiển thị/alert rõ thay vì bị chuyển thành 0.

### Cảnh báo toàn cục nên đi cùng cảnh báo data quality

SLO alert global thường cần cả hai:

1. **Metric violation:** global error ratio hoặc p95 vượt threshold.
2. **Input completeness:** thiếu vùng, stale regional aggregate, rule evaluation lỗi hoặc federation scrape fail.

Không sử dụng một biểu thức tổng hợp duy nhất để che mất vùng đang down.

## 16. Thiết kế lab: hai nguồn region, một federation toàn cục

Lab sau mô phỏng **hai vùng North và South**, mỗi vùng có một exporter, một Prometheus và một bộ regional recording rules. Prometheus Global chỉ scrape các **aggregated recorded series** từ hai Prometheus vùng:

```mermaid
flowchart LR
  EN["exporter-north\nCounter + Histogram + Gauge"] --> PN["prom-north\nTSDB + recording rules"]
  ES["exporter-south\nCounter + Histogram + Gauge"] --> PS["prom-south\nTSDB + recording rules"]
  PN -->|"/federate\nmatch[]=region_service:*"| PG["prom-global\nTSDB aggregate"]
  PS -->|"/federate\nmatch[]=region_service:*"| PG
  PG --> Q["PromQL / Grafana toàn cục"]
```

### Dữ liệu sinh tổng hợp

| Metric/KPI | North | South | Global kỳ vọng |
| --- | ---: | ---: | ---: |
| Requests status 200/s | 8 | 5 | 13 |
| Requests status 500/s | 2 | 1 | 3 |
| Tổng requests/s | 10 | 6 | **16** |
| Error ratio | 20% | 16,67% | **18,75%** |
| Queue depth (Gauge) | 5 | 3 | **8** |
| Histogram `le="0.1"` rate/s | 6 | 3 | 9 |
| Histogram `le="0.5"` rate/s | 8 | 5 | 13 |
| Histogram `le="1"` rate/s | 10 | 6 | 16 |
| Histogram `le="+Inf"` rate/s | 10 | 6 | 16 |

Từ histogram đã gộp, p95 toàn cục nội suy nằm khoảng **0,87 giây** trong workload giả định ổn định. Đây là một **ước lượng từ classic histogram**, không phải sample latency exact p95 đo trực tiếp từ từng HTTP request.

### Mục đích chính cần chứng minh

1. **Raw metrics chỉ ở Prometheus vùng**, không được global scrape trực tiếp.
2. Regional recording rules biến raw Counters/Histogram buckets/Gauge thành một **tập KPI series nhỏ**.
3. Endpoint `/federate` chỉ xuất những aggregate theo `match[]`.
4. Global TSDB giữ được `region` và các chiều `service/code/le` cần cho query.
5. Global tính aggregate **đúng trọng số và đúng kiểu metric**.
6. Khi một vùng down, global có signal `up=0` hoặc missing metric; không diễn giải số liệu partial là global hoàn chỉnh.

### Giới hạn

Lab dùng Docker Compose trên máy cá nhân, không có TLS/auth, HA dedup, multi-tenancy, disaster recovery hay production SLO. Ví dụ **không thay file production**, không yêu cầu bạn expose Prometheus ngoài Internet và không mô phỏng độ trễ WAN nhiều giờ. Các files bên dưới là **tệp người học tự tạo**, không phải tệp Worker được phép ghi vào repository ngoài Markdown đã giao.

## 17. Tạo thư mục lab và sơ đồ files

Trên terminal Bash/zsh có Docker Compose:

```bash
mkdir -p prometheus-federation-regions-lab/exporter
mkdir -p prometheus-federation-regions-lab/config
mkdir -p prometheus-federation-regions-lab/rules
cd prometheus-federation-regions-lab
```

Cấu trúc:

```text
prometheus-federation-regions-lab/
├── compose.yaml
├── exporter/
│   └── exporter.py
├── config/
│   ├── north.yml
│   ├── south.yml
│   └── global.yml
└── rules/
    ├── north.yml
    └── south.yml
```

Các config được chia riêng để rõ trách nhiệm **source vs destination**; tránh dùng cùng một file cấu hình rồi chỉ đổi tên container, vì mỗi vùng phải có đúng region identity và exporter target.

### Versions và yêu cầu

- Docker Engine hoặc Docker Desktop có Compose V2.
- Ít nhất các host ports **9090, 9091, 9092** chưa bị chiếm.
- Container image ví dụ `prom/prometheus:v3.5.0` và `python:3.12-alpine`. Đây là **tags được ghim minh họa**, không phải lời khẳng định latest; kiểm tra release notes/registry security trước production.
- Chạy toàn bộ trên host loopback `127.0.0.1`; network nội bộ dùng service names trong Docker Compose.
- Có quyền đọc logs và đủ đĩa cho **ba volumes TSDB riêng**.

## 18. Viết Python exporter chung cho hai vùng

Tạo `exporter/exporter.py`. Hai container dùng **cùng mã nguồn** nhưng truyền các rates khác qua environment variables:

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

STARTED = monotonic()
SERVICE = "checkout"

OK_RATE = int(os.environ["OK_RATE"])
ERROR_RATE = int(os.environ["ERROR_RATE"])
FAST_BUCKET_RATE = int(os.environ["FAST_BUCKET_RATE"])
MED_BUCKET_RATE = int(os.environ["MED_BUCKET_RATE"])
QUEUE_DEPTH = int(os.environ["QUEUE_DEPTH"])

TOTAL_RATE = OK_RATE + ERROR_RATE

assert 0 <= FAST_BUCKET_RATE <= MED_BUCKET_RATE <= TOTAL_RATE


def render_metrics():
    elapsed = max(0, int(monotonic() - STARTED))

    ok = elapsed * OK_RATE
    errors = elapsed * ERROR_RATE
    total = elapsed * TOTAL_RATE
    fast = elapsed * FAST_BUCKET_RATE
    medium = elapsed * MED_BUCKET_RATE

    # Approximate mean duration while respecting bucket boundaries:
    # <=0.1s assumed 0.08s; (0.1,0.5] assumed 0.30s;
    # (0.5,1] assumed 0.75s.
    duration_per_second = (
        0.08 * FAST_BUCKET_RATE
        + 0.30 * (MED_BUCKET_RATE - FAST_BUCKET_RATE)
        + 0.75 * (TOTAL_RATE - MED_BUCKET_RATE)
    )
    total_duration = elapsed * duration_per_second

    lines = [
        "# HELP demo_checkout_requests_total Synthetic completed requests.",
        "# TYPE demo_checkout_requests_total counter",
        f'demo_checkout_requests_total{{service="{SERVICE}",code="200"}} {ok}',
        f'demo_checkout_requests_total{{service="{SERVICE}",code="500"}} {errors}',

        "# HELP demo_checkout_duration_seconds Synthetic request durations.",
        "# TYPE demo_checkout_duration_seconds histogram",
        f'demo_checkout_duration_seconds_bucket{{service="{SERVICE}",le="0.1"}} {fast}',
        f'demo_checkout_duration_seconds_bucket{{service="{SERVICE}",le="0.5"}} {medium}',
        f'demo_checkout_duration_seconds_bucket{{service="{SERVICE}",le="1"}} {total}',
        f'demo_checkout_duration_seconds_bucket{{service="{SERVICE}",le="+Inf"}} {total}',
        f'demo_checkout_duration_seconds_sum{{service="{SERVICE}"}} {total_duration:.6f}',
        f'demo_checkout_duration_seconds_count{{service="{SERVICE}"}} {total}',

        "# HELP demo_checkout_queue_depth Synthetic queue depth.",
        "# TYPE demo_checkout_queue_depth gauge",
        f'demo_checkout_queue_depth{{service="{SERVICE}"}} {QUEUE_DEPTH}',
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is available")
            return

        body = render_metrics()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Vì sao mã này không tự đặt sample timestamps?

Exporter không thêm Unix timestamp tường minh, nên Prometheus vùng gắn thời điểm scrape. Điều này tránh các lỗi clock skew/out-of-order không liên quan đến bài federation và cho kết quả lab ổn định. Dữ liệu được tạo từ `monotonic()` để Counter tăng theo **thời gian chạy process**, nên khi exporter container restart, Counter có thể reset — `rate` của Prometheus biết xử lý reset theo từng series.

### Hai container cùng Python source nhưng không chung state

`exporter-north` và `exporter-south` là **hai tiến trình độc lập** với `STARTED` riêng và environment variables khác nhau. Chúng không cố đẩy samples đến Prometheus toàn cục, chỉ expose `/metrics` cho regional Prometheus scrape.

### Histogram khớp số request

`_bucket{le="+Inf"}` bằng `_count`, mỗi bucket tăng không giảm khi ngưỡng `le` tăng, và tổng `_sum` tăng theo thời gian trong kịch bản này. Vì vậy đây là **classic histogram hợp lệ để minh họa phép gộp bucket rates**. Nó không lấy mẫu HTTP latency ngẫu nhiên mà tạo rates cố định, nhằm làm kết quả PromQL dự đoán được.

## 19. Recording rules North: aggregate tại nguồn

Tạo `rules/north.yml`:

```yaml
groups:
  - name: region-service-rollups
    interval: 15s
    rules:
      - record: region_service:requests:rate2m
        expr: |
          sum by (service, code) (
            rate(demo_checkout_requests_total{job="demo-checkout"}[2m])
          )
        labels:
          region: north

      - record: region_service:duration_bucket:rate2m
        expr: |
          sum by (service, le) (
            rate(demo_checkout_duration_seconds_bucket{job="demo-checkout"}[2m])
          )
        labels:
          region: north

      - record: region_service:duration_sum:rate2m
        expr: |
          sum by (service) (
            rate(demo_checkout_duration_seconds_sum{job="demo-checkout"}[2m])
          )
        labels:
          region: north

      - record: region_service:duration_count:rate2m
        expr: |
          sum by (service) (
            rate(demo_checkout_duration_seconds_count{job="demo-checkout"}[2m])
          )
        labels:
          region: north

      - record: region_service:queue_depth:sum
        expr: |
          sum by (service) (
            demo_checkout_queue_depth{job="demo-checkout"}
          )
        labels:
          region: north
```

### Mỗi rule có vai trò riêng

| Recording rule | Đầu vào | Vì sao aggregate tại vùng? |
| --- | --- | --- |
| `requests:rate2m` | Counter 200/500 | Giữ numerator/denominator và Counter reset đúng |
| `duration_bucket:rate2m` | Classic histogram buckets | Giữ `le` để global tái tính quantile |
| `duration_sum:rate2m` | Histogram sum Counter | Cho phép global tính mean latency có trọng số |
| `duration_count:rate2m` | Histogram count Counter | Mẫu số của global mean |
| `queue_depth:sum` | Gauge | Tổng backlog từ các instances vùng |

### Các recording rates này không còn là Counter

`rate` biến Counter thành estimate per-second, có thể tăng/giảm theo workload. Khi global thấy `region_service:requests:rate2m`, nó phải **sum các giá trị đó**, không áp `rate` lại và không dùng `increase` như trên raw Counter.

### Vì sao rule labels có `region: north`?

Labels `service` và `code`/`le` đến từ source metric; `region` được thêm sau aggregation, nên mỗi regional aggregate có danh tính rõ ngay trong local TSDB. Khi global scrape federation, `region` được giữ lại qua `honor_labels: true`.

## 20. Recording rules South: cùng schema, khác vùng

Tạo `rules/south.yml`:

```yaml
groups:
  - name: region-service-rollups
    interval: 15s
    rules:
      - record: region_service:requests:rate2m
        expr: |
          sum by (service, code) (
            rate(demo_checkout_requests_total{job="demo-checkout"}[2m])
          )
        labels:
          region: south

      - record: region_service:duration_bucket:rate2m
        expr: |
          sum by (service, le) (
            rate(demo_checkout_duration_seconds_bucket{job="demo-checkout"}[2m])
          )
        labels:
          region: south

      - record: region_service:duration_sum:rate2m
        expr: |
          sum by (service) (
            rate(demo_checkout_duration_seconds_sum{job="demo-checkout"}[2m])
          )
        labels:
          region: south

      - record: region_service:duration_count:rate2m
        expr: |
          sum by (service) (
            rate(demo_checkout_duration_seconds_count{job="demo-checkout"}[2m])
          )
        labels:
          region: south

      - record: region_service:queue_depth:sum
        expr: |
          sum by (service) (
            demo_checkout_queue_depth{job="demo-checkout"}
          )
        labels:
          region: south
```

Đây là **cùng biểu thức, tên metric, labels và đơn vị**, chỉ đổi giá trị region. Một quy trình production tốt nên sinh rules từ **một template có test** để tránh North sử dụng `rate[2m]`, South sử dụng `increase[5m]` nhưng cùng tên output.

### Tại sao không ghi hai regions trong một rule duy nhất ở global?

Mục tiêu của bài là **regional aggregation trước khi chuyển liên vùng**. Nếu global trực tiếp scrape raw Counter từ cả North/South rồi mới tạo regional rules, network và global TSDB vẫn chịu toàn bộ high-cardinality series. Federation cấp trên chỉ gọn khi các regional source **đã thực sự xuất aggregate series**.

## 21. Cấu hình regional Prometheus North và South

Tạo `config/north.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s
  external_labels:
    cluster: lab-north

rule_files:
  - /etc/prometheus/rules/region.yml

scrape_configs:
  - job_name: region-self
    static_configs:
      - targets: ["prom-north:9090"]

  - job_name: demo-checkout
    scrape_interval: 5s
    static_configs:
      - targets: ["exporter-north:8000"]
```

Tạo `config/south.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s
  external_labels:
    cluster: lab-south

rule_files:
  - /etc/prometheus/rules/region.yml

scrape_configs:
  - job_name: region-self
    static_configs:
      - targets: ["prom-south:9090"]

  - job_name: demo-checkout
    scrape_interval: 5s
    static_configs:
      - targets: ["exporter-south:8000"]
```

### Ý nghĩa của cấu hình này

- `demo-checkout` chỉ scrape exporter **của chính vùng**, không có cross-region direct scrape.
- `region-self` phơi bày metrics để debug TSDB/rules của từng source.
- `rule_files` trỏ đến rule file **được mount vào đúng Prometheus container**.
- `external_labels.cluster` làm rõ cluster ở các giao tiếp bên ngoài như federation. Regional rules vẫn có `region=north/south` riêng, do đó ở source local đã có label region.
- Cả hai vùng có cùng `scrape_interval`/`evaluation_interval` để việc so sánh trực quan hợp lý; production có thể khác nếu SLO cho phép và có data contract rõ.

### Không nhầm `external_labels` với raw metric label

Trong North local PromQL:

```promql
demo_checkout_requests_total{job="demo-checkout"}
```

có thể không có `cluster="lab-north"` vì external labels được thêm trong giao tiếp ngoài, không phải tự sửa tất cả raw series trong TSDB local. Trong recorded series:

```promql
region_service:requests:rate2m{region="north"}
```

`region` hiện diện vì **rule labels**, không phải vì global external labels. Khi federation xuất ra ngoài, nhãn `cluster` từ source cũng có thể xuất hiện; vì vậy kiểm tra output thực của `/federate` trong lab trước khi hard-code selectors tầng global.

### Recording rules có chạy ngay khi Prometheus khởi động không?

Rule engine đánh giá theo lịch và `rate[2m]` cần tối thiểu hai raw samples trong cửa sổ. Ngay sau lúc start, trong vài giây đầu có thể **không có recorded series**. Điều này là bình thường, không phải lỗi `/federate`. Kiểm tra `/api/v1/rules`, rule evaluation metrics và raw sample trước khi xử lý sự cố.

## 22. Cấu hình Prometheus Global chỉ scrape regional aggregates

Tạo `config/global.yml`:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs:
  - job_name: global-self
    static_configs:
      - targets: ["prom-global:9090"]

  - job_name: federate-regions
    scrape_interval: 30s
    scrape_timeout: 10s
    honor_labels: true
    honor_timestamps: true
    metrics_path: /federate
    params:
      'match[]':
        - 'region_service:requests:rate2m'
        - 'region_service:duration_bucket:rate2m'
        - 'region_service:duration_sum:rate2m'
        - 'region_service:duration_count:rate2m'
        - 'region_service:queue_depth:sum'
    static_configs:
      - targets:
          - "prom-north:9090"
          - "prom-south:9090"
```

### Vì sao chọn **năm metric names** cụ thể?

Hai Counter-derived rates và hai histogram-derived rate families giữ đủ **thành phần cộng được** cho global throughput, error ratio, p95 và mean latency. Queue-depth Gauge cho phép tính tổng backlog. Một selector regex `{__name__=~"region_service:.*"}` có thể ngắn hơn nhưng dễ vô tình kéo thêm metrics mới trong tương lai; explicit allowlist giúp thay đổi contract có kiểm soát.

### Global không scrape exporter trực tiếp

Không có:

```yaml
# Không có trong lab global:
# - job_name: demo-checkout
#   static_configs:
#     - targets: ["exporter-north:8000", "exporter-south:8000"]
```

Mục đích là để global chỉ ingest **regional aggregate recorded series**. Những raw metrics `demo_checkout_requests_total`, `demo_checkout_duration_seconds_bucket` và `demo_checkout_queue_depth` chỉ được giữ tại Prometheus vùng; chúng không cần hiện diện ở global TSDB.

### Không dùng `metric_relabel_configs` để sửa giá trị KPI

Nếu muốn thêm một filter defense-in-depth ở global, có thể dùng metric relabeling chỉ giữ prefix `region_service:`, nhưng nó **không thay thế `match[]`**: source vẫn phải tạo response chứa các series selected trước khi filter. Giảm tải mạng phải thực hiện bằng selector tại `/federate`, không chỉ drop sau khi bytes đã được truyền.

### Chú ý `scrape_timeout`

`scrape_timeout:10s` không vượt quá `scrape_interval:30s`. Đây là một thỏa hiệp lab; production WAN có latency khác và cần giới hạn network/query/bandwidth phù hợp. Nếu `/federate` mất quá lâu do selector quá rộng, đừng tăng timeout vô hạn trước khi giảm lượng series xuất.

## 23. Docker Compose: năm containers, ba TSDB volumes

Tạo `compose.yaml`:

```yaml
services:
  exporter-north:
    image: python:3.12-alpine
    restart: unless-stopped
    environment:
      OK_RATE: "8"
      ERROR_RATE: "2"
      FAST_BUCKET_RATE: "6"
      MED_BUCKET_RATE: "8"
      QUEUE_DEPTH: "5"
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  exporter-south:
    image: python:3.12-alpine
    restart: unless-stopped
    environment:
      OK_RATE: "5"
      ERROR_RATE: "1"
      FAST_BUCKET_RATE: "3"
      MED_BUCKET_RATE: "5"
      QUEUE_DEPTH: "3"
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prom-north:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9091:9090"
    volumes:
      - ./config/north.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules/north.yml:/etc/prometheus/rules/region.yml:ro
      - north-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - exporter-north

  prom-south:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9092:9090"
    volumes:
      - ./config/south.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules/south.yml:/etc/prometheus/rules/region.yml:ro
      - south-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - exporter-south

  prom-global:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/global.yml:/etc/prometheus/prometheus.yml:ro
      - global-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - prom-north
      - prom-south

volumes:
  north-data:
  south-data:
  global-data:
```

### Ba cổng dễ nhớ

| Prometheus | Host URL | Quyền sở hữu data |
| --- | --- | --- |
| Global | `http://127.0.0.1:9090` | Chỉ các regional aggregated series được federate |
| North | `http://127.0.0.1:9091` | Raw metrics North, regional rules, self-monitoring |
| South | `http://127.0.0.1:9092` | Raw metrics South, regional rules, self-monitoring |

Hai exporters không publish host port và chỉ được scrape bởi Prometheus tương ứng trong Docker Compose network. Nếu host ports bị trùng, thay **cổng host bên trái** trong `ports`, không cần đổi nội bộ service names `prom-north:9090` và `prom-south:9090`.

### Vì sao là ba TSDB volumes riêng biệt?

Mỗi Prometheus process cần một TSDB directory/lock riêng. `north-data` chứa raw + aggregate North; `south-data` chứa South; `global-data` chứa những series global đã ingest qua federation. **Không mount cùng volume writable** cho nhiều Prometheus và không sao chép TSDB blocks bằng cách chia sẻ filesystem live.

### `depends_on` không phải health check

Compose tạo các containers theo quan hệ dependency, nhưng không bảo đảm regional rule evaluation đã sinh samples trước khi global scrape lần đầu. Trong vài vòng đầu, global có thể thấy `up=1` cho source nhưng **chưa có aggregate series**. Sau khi exporter scrape đủ mẫu và regional rules chạy, global sẽ nhận data ở kỳ federation tiếp theo.

## 24. Validate và khởi động lab

Trong thư mục `prometheus-federation-regions-lab`:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-north \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-south \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-global \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-north \
  check rules /etc/prometheus/rules/region.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-south \
  check rules /etc/prometheus/rules/region.yml

docker compose up -d
docker compose ps
```

`promtool check config`/`check rules` giúp bắt lỗi syntax/schema/PromQL trong rules, không chứng minh network, sample density hay KPI values đã đúng. Chỉ sau khi khởi động mới kiểm tra runtime rules, metrics và Query API.

### Kiểm tra readiness

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9091/-/ready'
curl -fsS 'http://127.0.0.1:9092/-/ready'
```

Khi một server chưa ready, xem logs:

```bash
docker compose logs --tail=80 prom-north
docker compose logs --tail=80 prom-south
docker compose logs --tail=80 prom-global
```

### Kiểm tra target

Trên North và South, **Status → Targets** phải có `job="demo-checkout"` UP khi exporter sẵn sàng. Trên Global, job `federate-regions` có hai targets `prom-north:9090` và `prom-south:9090`.

Điều tra theo thứ tự: exporter scrape → raw metric → regional rules → `/federate` response → global scrape → global PromQL; tránh nhảy thẳng đến `histogram_quantile` khi raw Counter còn thiếu.

### Kiểm tra rule evaluation

Trên North/South có thể dùng HTTP API:

```bash
curl -fsS 'http://127.0.0.1:9091/api/v1/rules'
curl -fsS 'http://127.0.0.1:9092/api/v1/rules'
```

Trong kết quả xem groups và rule health/errors. Nếu recorded metric chưa có ngay sau startup, kiểm tra `rate[2m]` cần đủ raw samples và group evaluation đã chạy, không mặc định một rule có mặt trong config là đã sinh samples.

## 25. Thí nghiệm 1: raw series ở vùng, không ở Global

### Kiểm tra raw Counter của North

```bash
curl -fsSG \
  --data-urlencode 'query=demo_checkout_requests_total{job="demo-checkout"}' \
  'http://127.0.0.1:9091/api/v1/query'
```

Kỳ vọng hai series (status code 200 và 500) tăng theo thời gian với labels như `job="demo-checkout"` và `instance="exporter-north:8000"`.

Trên South:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_checkout_requests_total{job="demo-checkout"}' \
  'http://127.0.0.1:9092/api/v1/query'
```

Kỳ vọng cũng hai series, nhưng tốc độ tăng khác North.

### Cùng selector tại Global phải không có raw data

```bash
curl -fsSG \
  --data-urlencode 'query=demo_checkout_requests_total' \
  'http://127.0.0.1:9090/api/v1/query'
```

Trong lab được cấu hình đúng, response PromQL có thể là:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

**Empty success vector ở đây là kết quả đúng thiết kế**, không phải lỗi federation: Global chỉ scrape recorded aggregates, không chọn `demo_checkout_requests_total`.

### Vì sao kết quả này quan trọng?

Nếu raw metric bất ngờ xuất hiện ở Global, hãy kiểm tra một scrape job khác đang scrape exporter, hoặc federation `match[]` được nới quá rộng. Mục tiêu kiến trúc là **có data đầy đủ để tổng hợp KPI**, đồng thời **không copy raw time series** lên tầng global.

## 26. Thí nghiệm 2: regional recording rules xuất ra đúng nhãn

Trên North:

```bash
curl -fsSG \
  --data-urlencode 'query=region_service:requests:rate2m{region="north"}' \
  'http://127.0.0.1:9091/api/v1/query'
```

Trên South:

```bash
curl -fsSG \
  --data-urlencode 'query=region_service:requests:rate2m{region="south"}' \
  'http://127.0.0.1:9092/api/v1/query'
```

Sau khi region rule engine đã chạy và có đủ raw samples, kỳ vọng:

| Nơi query | `code=200` | `code=500` |
| --- | ---: | ---: |
| North local | ≈8/s | ≈2/s |
| South local | ≈5/s | ≈1/s |

Các values là **ước tính `rate`**, không nhất thiết đúng tròn từng giây vì exporter tăng theo số giây nguyên, scrape không khớp tuyệt đối và PromQL extrapolate. Kiểm tra chiều hướng và đơn vị trước, không dùng một sai lệch nhỏ làm bằng chứng federation hỏng.

### Query Gauge aggregate

```promql
region_service:queue_depth:sum{region="north"}
```

```promql
region_service:queue_depth:sum{region="south"}
```

Kỳ vọng lần lượt **5** và **3**, vì mỗi region có một exporter/queue trong lab. Nếu thêm nhiều workers, regional rule `sum by(service)` sẽ cộng tất cả queue depths có cùng service.

### Query regional duration buckets

```promql
region_service:duration_bucket:rate2m{region="north"}
```

Kỳ vọng bốn bucket series với `le=0.1,0.5,1,+Inf`. Nếu thiếu `le`, histogram không còn hợp lệ để tính percentiles ở global; quay lại rule expression `sum by(service, le)`.

## 27. Thí nghiệm 3: gọi thẳng `/federate` để thấy payload

Trên North:

```bash
curl -fsSG \
  --data-urlencode 'match[]=region_service:requests:rate2m' \
  --data-urlencode 'match[]=region_service:queue_depth:sum' \
  'http://127.0.0.1:9091/federate'
```

Trên South:

```bash
curl -fsSG \
  --data-urlencode 'match[]=region_service:requests:rate2m' \
  --data-urlencode 'match[]=region_service:queue_depth:sum' \
  'http://127.0.0.1:9092/federate'
```

Đây là **exposition payload**, không phải JSON response của `/api/v1/query`. Bạn có thể thấy các lines đại diện cho selected metric series kèm labels và timestamps. Đừng gửi chúng tới `/api/v1/write` bằng curl JSON; global Prometheus sẽ scrape đúng protocol theo cấu hình.

### Những gì cần kiểm tra trong payload

- Có `region="north"` hoặc `region="south"` theo nguồn.
- Có `service="checkout"`, `code="200"/"500"`.
- Có các values của regional recorded series sau rule evaluation.
- Có thể có external label `cluster="lab-north"` hoặc `cluster="lab-south"` theo chính sách federation nguồn.
- Không thấy raw metric `demo_checkout_requests_total` khi chỉ chọn hai recording metric names.

### Đặt `match[]` chính xác hơn

Có thể chọn riêng một vùng ở endpoint:

```bash
curl -fsSG \
  --data-urlencode 'match[]=region_service:requests:rate2m{region="north"}' \
  'http://127.0.0.1:9091/federate'
```

Selector là một **instant vector selector** và phải dùng nhãn có thật ở source, không phải `label_replace`/aggregation expression. Nếu chọn `region="south"` trên North sẽ thường trả payload rỗng cho metric đó, không mặc định có lỗi HTTP.

### Nếu `curl` báo HTTP 400

Nguyên nhân thường là thiếu `match[]`, selector sai PromQL syntax hoặc query string được encode không đúng. Dùng `-G --data-urlencode` và thử một tên metric cố định trước khi thêm regex.

## 28. Thí nghiệm 4: Global PromQL tổng hợp liên vùng

Trên Global `http://127.0.0.1:9090`, chạy:

### Tổng request rate theo vùng

```promql
sum by (region, service) (
  region_service:requests:rate2m
)
```

Kỳ vọng North ≈10/s, South ≈6/s.

### Tổng request rate toàn cầu

```promql
sum by (service) (
  region_service:requests:rate2m
)
```

Kỳ vọng **≈16 requests/s** khi hai vùng còn được ingest đầy đủ.

### Error rate theo vùng

```promql
sum by (region, service) (
  region_service:requests:rate2m{code=~"5.."}
)
```

Kỳ vọng North ≈2/s, South ≈1/s.

### Error ratio toàn cục

```promql
sum by (service) (
  region_service:requests:rate2m{code=~"5.."}
)
/
sum by (service) (
  region_service:requests:rate2m
)
```

Kỳ vọng khoảng **0,1875** (18,75%). Nếu giá trị không đúng, so regional recordings từng code, bảo đảm không bị duplicate regions hoặc mất một nguồn.

### Queue depth toàn cục

```promql
sum by (service) (
  region_service:queue_depth:sum
)
```

Kỳ vọng **8**. Đây là tổng **số items chờ**, không phải throughput; không gọi `rate` trên Gauge này.

### Các truy vấn bằng HTTP API

```bash
curl -fsSG \
  --data-urlencode 'query=sum by (region,service)(region_service:requests:rate2m)' \
  'http://127.0.0.1:9090/api/v1/query'

curl -fsSG \
  --data-urlencode 'query=sum by (service)(region_service:queue_depth:sum)' \
  'http://127.0.0.1:9090/api/v1/query'
```

`--data-urlencode` bảo đảm dấu ngoặc, dấu cách và dấu hai chấm trong metric names được xử lý như **một HTTP parameter query**. Tránh tự ghép URL raw rồi nhầm HTTP parsing với PromQL parsing.

### Không dùng `rate` lần hai ở Global

Một lỗi thường gặp:

```promql
# SAI về ngữ nghĩa requests/s:
rate(region_service:requests:rate2m[5m])
```

Regional `region_service:requests:rate2m` đã là requests/s. Global chỉ **sum/aggregate** hoặc dùng các phép phân tích trên một Gauge-like rate, không xem nó là Counter mới. Kết quả `rate` của một rate thay đổi có thể gây hiểu nhầm về tăng/giảm traffic, không phải request throughput.

## 29. Thí nghiệm 5: histogram p95 và mean latency chính xác về trọng số

### Global histogram p95

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    region_service:duration_bucket:rate2m
  )
)
```

Giữ `le` trong group-by là điều kiện thiết yếu. Trong workload tổng hợp ổn định:

```text
le=0.1    → 9 observations/s
le=0.5    → 13 observations/s
le=1      → 16 observations/s
le=+Inf   → 16 observations/s
```

Ngưỡng 95% của 16/s là **15,2/s**. Nó nằm trong khoảng bucket cumulative từ 13/s tới 16/s (0,5–1 giây), nên nội suy tuyến tính:

\[
0.5 + \frac{15.2 - 13}{16 - 13}(1-0.5) \approx 0.867\ \mathrm{s}.
\]

Đây là **ước lượng classic histogram**, không phải quantile exact của từng request. Giá trị lab có thể dao động do scrape/rule timing; nội suy chỉ có ý nghĩa khi buckets cùng schema và nguồn data đầy đủ.

### Global mean latency

Vì regional rules cũng xuất `_sum` và `_count` rates:

```promql
sum by (service) (
  region_service:duration_sum:rate2m
)
/
sum by (service) (
  region_service:duration_count:rate2m
)
```

Từ exporter assumptions:

```text
North duration_sum_rate ≈ 2.58 seconds/s; count_rate ≈ 10 req/s
South duration_sum_rate ≈ 1.59 seconds/s; count_rate ≈ 6 req/s
Global duration_sum_rate ≈ 4.17 seconds/s; count_rate ≈ 16 req/s
Global mean ≈ 4.17 / 16 = 0.260625 s
```

Không lấy trung bình mean latencies của từng vùng khi traffic khác nhau. Công thức global dùng **tổng duration sum / tổng count** để bảo toàn trọng số.

### Không lấy p95 từ `_sum`/`_count`

Chỉ có `_sum` và `_count` thì tính được **mean**, không khôi phục được p95 distribution. Classic histogram buckets hoặc native histogram/summary phù hợp mới cung cấp thông tin cần thiết. Một Prometheus Summary với client-side quantiles từ mỗi vùng **không có phép gộp trực tiếp** thành global p95 theo cách lấy trung bình các quantiles.

### Theo dõi sự nhất quán giữa count rates

Ở workload này `region_service:duration_count:rate2m` phải gần bằng tổng `region_service:requests:rate2m` tương ứng. Nếu không, có thể instrumentation không đo mọi requests, có exclusions (status codes, routing), bucket schema sai hoặc recording rules thiếu labels/targets. Không tự ép hai metrics bằng cách đổi đơn vị khi chưa tìm nguyên nhân.

## 30. Thí nghiệm 6: South offline và sai lệch số liệu toàn cục

**Chỉ thực hiện trên project lab, không dừng Prometheus vùng production.**

### Bước 1 — Chụp trạng thái trước khi lỗi

Tại Global, chạy:

```promql
up{job="federate-regions"}
```

```promql
sum by (region) (
  region_service:requests:rate2m
)
```

Khi cả hai regions khỏe, kỳ vọng `up=1` cho hai federation targets, North ≈10/s và South ≈6/s.

### Bước 2 — Dừng South Prometheus

```bash
docker compose stop prom-south
```

Chú ý: `exporter-south` vẫn có thể chạy, nhưng **regional Prometheus South** đã dừng nên không đánh giá recording rules hoặc phục vụ `/federate`. Đây là thử nghiệm **đứt tầng regional source**, không phải workload giảm ở chính ứng dụng.

### Bước 3 — Xem signal federation target

```promql
up{job="federate-regions"}
```

Sau một hoặc vài kỳ global scrape, target `instance="prom-south:9090"` có thể hiện `up=0`. North vẫn UP. Nếu UI còn hiển thị giá trị trước kỳ scrape tiếp theo, đừng vội kết luận Prometheus không phát hiện lỗi.

### Bước 4 — Xem kết quả aggregate và staleness

```promql
sum by (service) (
  region_service:requests:rate2m
)
```

Khi dữ liệu South ngừng xuất hiện ở instant query vì cơ chế staleness/lookback hoặc scrape failure, global total có thể giảm từ ≈16/s về ≈10/s; tỷ lệ lỗi có thể thay đổi thành ≈20% của North. **Không hiểu đây là toàn hệ thống đã giảm traffic và thay đổi SLO theo nghĩa nghiệp vụ.** Đây là **partial data**.

Thời điểm các series trở nên stale/vắng mặt phụ thuộc timestamps, scrape failures, stale markers và Prometheus version. Không hứa mọi graph sẽ biến mất chính xác sau 30 giây, và không dùng `or vector(0)` để che thiếu vùng.

### Bước 5 — Khôi phục South

```bash
docker compose start prom-south
docker compose ps
```

Sau khi South ready, rule evaluation tiếp tục và global scrape thành công, các regional KPI có thể xuất hiện lại. **Federation không tự tải lại từng sample đã bỏ lỡ trong khoảng downtime**, kể cả North/South vẫn có dữ liệu lịch sử trong retention.

### Bước 6 — Ghi lại incident signal

Một runbook tốt lưu:

```text
South target UP/DOWN timeline
Last regional rule evaluation
Last global successful /federate scrape
Time series missing/stale timeline
Global error ratio before/during/after
Data completeness status
Whether notification was emitted
```

Những dữ liệu này giúp phân biệt **sự cố observability** với **thay đổi traffic thật** trong báo cáo SLO.

## 31. Giám sát mỗi tầng: scrape, rules, federation và global TSDB

Một hierarchy cần telemetry riêng cho từng trách nhiệm; không chỉ giám sát CPU của Prometheus global.

| Tầng | Metric/API | Câu hỏi trả lời |
| --- | --- | --- |
| Regional exporter scrape | `up{job="demo-checkout"}` | Exporter còn được scrape không? |
| Regional sample count | `scrape_samples_scraped{job="demo-checkout"}` | Số samples của source có thay đổi? |
| Regional recording rule health | `/api/v1/rules` | Recording group đang healthy? |
| Regional rule failures | `prometheus_rule_evaluation_failures_total` | Rules có đánh giá lỗi không? |
| Regional missed iterations | `prometheus_rule_group_iterations_missed_total` | Rule evaluations có bị quá tải/bỏ lỡ không? |
| Federation target | `up{job="federate-regions"}` | Global liên hệ được nguồn nào? |
| Federation payload sample count | `scrape_samples_scraped{job="federate-regions"}` | Payload aggregate lớn/nhỏ bất thường? |
| Federation scrape duration | `scrape_duration_seconds{job="federate-regions"}` | WAN/query response có chậm? |
| Global cardinality | `prometheus_tsdb_head_series` | TSDB global phình ra không? |
| Global query | Query API, rule evaluation metrics | Dashboard và alerts còn đánh giá đúng? |
| KPI age | `time() - timestamp(recorded_metric)` | Series aggregate có được cập nhật gần đây? |

### Kiểm tra source completeness

Trên global:

```promql
sum by (instance) (
  up{job="federate-regions"}
)
```

Số 1 ở `instance="prom-north:9090"` và `instance="prom-south:9090"` chỉ chứng minh scrape targets hoạt động. Nếu global chỉ thấy một target thay vì hai, hãy kiểm tra **target inventory/config/discovery**; `up==0` không phát hiện target đã mất khỏi danh sách.

### Kiểm tra recorded series còn có mặt

```promql
count by (region) (
  region_service:requests:rate2m
)
```

Trên bộ dữ liệu lab, mỗi region có hai `code` series cho `service=checkout`. Một region có `up=1` nhưng thiếu recorded series có thể do source rules không chạy, rate range chưa đủ samples, rule expression sai/không match hoặc metric bị filter.

### Xem tuổi sample tổng hợp

```promql
time() - timestamp(
  region_service:requests:rate2m{service="checkout"}
)
```

Biểu thức trả **tuổi của sample được instant selector chọn**, không phải độ trễ WAN thuần túy. Khi series biến mất/stale, kết quả có thể trở thành **vector rỗng**, chứ không tự tăng vô hạn để cảnh báo. Cần thêm `absent`/expected inventory monitoring, đừng coi No data là 0 giây.

### Đo payload federation

```promql
scrape_samples_scraped{job="federate-regions"}
```

Nếu payload tăng từ vài chục lên hàng chục nghìn samples sau một thay đổi selector, phải điều tra `match[]` đã quá rộng hoặc recording rule bị tăng labels/cardinality. `scrape_samples_scraped` chỉ đo lượng samples scrape nhìn thấy; nó **không xác nhận mọi metric đúng semantics**.

### Query theo labels mà không trộn instance nguồn

Tại global, khi xem series aggregates có thể có labels do scrape job thêm như `instance="prom-north:9090"`. Sử dụng `sum by (region,service)` với các dimensions cần thiết thay vì `sum without(...)` vô tình giữ thêm `instance` và chia kết quả không mong muốn.

## 32. Cảnh báo federation data quality và SLO toàn cục

Các ví dụ dưới đây là **rule snippets để tham khảo**, chưa tự được mount/nạp vào global lab. Nếu người học muốn chạy, cần tạo rule file riêng, khai báo `rule_files`, chạy `promtool check rules`, kiểm tra Alertmanager routing và đảm bảo threshold phù hợp.

### Alert 1 — Mất một federation source

```yaml
groups:
  - name: global-federation-health
    interval: 30s
    rules:
      - alert: RegionalFederationSourceDown
        expr: |
          up{job="federate-regions"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Global không scrape được Prometheus vùng"
          description: "Kiểm tra endpoint /federate, WAN, TLS và regional server."
```

Alert này chỉ phát hiện **target còn trong inventory nhưng trả `up=0`**. Nếu service discovery xóa target, nó không tự có series `up=0`. Khi production cần kiểm kê expected regions riêng hoặc kiểm thử `absent` theo các region đã định.

### Alert 2 — Thiếu số vùng so với inventory cố định của lab

```yaml
groups:
  - name: global-federation-completeness
    rules:
      - alert: GlobalFederationIncompleteLab
        expr: |
          (sum(up{job="federate-regions"}) or vector(0)) < 2
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Ít hơn hai federation sources khỏe trong lab"
```

Số **2** là expected target count **chỉ đúng với lab**. Dùng static count tương tự trong production khi số regions luôn thay đổi sẽ gây cảnh báo giả hoặc không phát hiện thiếu nguồn. Thực tế nên có inventory/exported expected target metrics được quản lý độc lập.

### Alert 3 — Có target nhưng thiếu một recorded KPI quan trọng

```yaml
groups:
  - name: global-regional-kpi-presence
    rules:
      - alert: NorthRegionalKpiMissingLab
        expr: |
          absent(
            region_service:requests:rate2m{
              region="north",service="checkout"
            }
          )
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không thấy regional request rate North"
```

Với nhiều vùng/services, cách hard-code này khó bảo trì; cần generate rules từ **expected region/service inventory**, hoặc xây sentinel metrics cho mỗi vùng được monitor độc lập. `absent` chỉ nói selector không có series, không xác định nguyên nhân.

### Alert 4 — Error ratio toàn cục, chỉ khi biết đủ nguồn

Để không phát alert SLO dựa trên **một phần vùng** trong lab, có thể gate biểu thức:

```promql
(
  (
    sum by (service) (
      region_service:requests:rate2m{code=~"5.."}
    )
    /
    sum by (service) (
      region_service:requests:rate2m
    )
  ) > 0.05
)
and on() (
  sum(up{job="federate-regions"}) == 2
)
```

**Đây chỉ là demo logic**, không phải chính sách alerting chung: gate `up==2` không xác nhận tất cả KPI còn mới/hợp lệ, và khi thiếu dữ liệu nó có thể khiến **SLO alert biến mất**. Bắt buộc có **data-quality alert riêng** để sự cố federation không bị che. Ngưỡng 5% cũng chỉ minh họa; workload lab có error ratio 18,75% nên có thể vi phạm nếu rule được nạp.

### Tránh lặp lại lỗi recording rules tại global

Nếu global ghi:

```yaml
- record: global_service:requests:rate2m
  expr: |
    sum by (service) (
      region_service:requests:rate2m
    )
```

đây là **rate estimate theo service**. Khi gửi tiếp metric đó lên cấp cao hơn, không được coi là raw Counter rồi áp `rate` lại. Nếu cần global error ratio, ghi cả **error numerator và total denominator rates**, hoặc ratio đã được tính nhưng phải nêu rõ không aggregate ratio theo trung bình đơn giản.

## 33. Ước lượng chi phí và cardinality: vì sao aggregate trước federation?

Giả sử có **20 regions**, mỗi region giữ:

```text
2.000 instances × 15 routes × 5 status codes = 150.000 raw series
```

Nếu global federation toàn bộ series (chưa tính histograms khác):

```text
20 × 150.000 = 3.000.000 raw series
```

và global scrape 30 giây/lần, số samples chỉ từ family đó khoảng:

\[
3{,}000{,}000 / 30 = 100{,}000\ \text{samples/s}.
\]

Nếu regional aggregate **5 services × 5 status codes = 25 series/region**:

```text
20 × 25 = 500 aggregate series
500 / 30 ≈ 16.7 aggregate samples/s
```

Chênh lệch số series/samples rất lớn, minh họa lợi ích federation phân cấp. **Đây là một mô hình giả định để tính toán**, không phải benchmark thực của Prometheus; chi phí bytes/network/CPU còn phụ thuộc metric types, labels, scrape payload, WAL, compression, histogram schema, sample density và source resources.

### Thực tế còn nhiều loại series tổng hợp

Hệ thống cần request rates, histogram bucket rates, queue metrics, CPU/memory gauges và SLO counters. Số series global vẫn tăng theo:

```text
regions × services × statuses × histogram bucket bounds × selected dimensions
```

Nếu giữ cả `pod`, `path` hoặc `user_id` trên regional recorded series, số “aggregate” không giảm được bao nhiêu; lúc đó hierarchy chỉ đổi nơi scrape mà vẫn mang data cardinality lên global.

### Tác động của rule evaluation

Regional recording rules phải đọc raw data và tính `rate/sum`, nên **CPU/TSDB query load ở regions tăng**. Nhưng nó giảm số samples gửi qua WAN và global query cost. Không tuyên bố tổng chi phí toàn hệ thống bằng 0; chuyển công việc từ tầng global sang vùng nguồn cần có resource budget/monitoring từng vùng.

### Retention

Regional TSDB có thể giữ raw metrics 7–15 ngày để debug; global giữ aggregates 30–90 ngày tùy nghiệp vụ. Federation **không** tự quyết định thời gian giữ data ở mỗi tầng. Nếu cần long-term storage nhiều năm, đánh giá backend/remote write/object storage/query layer riêng thay vì coi federation tự động làm archive.

## 34. Bảo mật và quyền truy cập `/federate` liên vùng

`/federate` có khả năng **xuất time series theo selectors**. Một người có quyền gọi endpoint với `match[]` rộng có thể thu thập nhiều dữ liệu hơn những gì global scrape job định lấy. **Danh sách `match[]` trong global config chỉ giới hạn những gì global tự yêu cầu**, không phải access-control policy cưỡng chế trên source endpoint.

### Những lớp bảo vệ cần có

1. **Network segmentation:** chỉ cho phép Prometheus global/query gateway tin cậy tới regional Prometheus, không mở `/federate` ra Internet công khai.
2. **TLS + authentication:** dùng reverse proxy hoặc web configuration có TLS/basic auth thích hợp; liên vùng cần chính sách cert/CA.
3. **Authorization theo tenant/vùng:** Prometheus HTTP endpoint không mặc định là hệ thống phân quyền theo từng metric/selector. Nếu cần policy row/tenant-level, phải dùng gateway/backend có kiểm soát phù hợp.
4. **Scrape limits:** giám sát response size, `sample_limit` và timeout; tránh selector broad làm TSDB global quá tải.
5. **Metric label policy:** không đưa PII, user IDs, request IDs hoặc raw URL động vào series xuất ra.
6. **Audit:** theo dõi truy cập endpoint và thay đổi config/rules/labels, không log secrets.
7. **Change management:** kiểm thử `promtool` và canary trước khi thêm vùng hoặc nới `match[]`.
8. **HA design:** biết source replica nào được scrape và đường failover, tránh duplicate ingestion.

### Ví dụ federation HTTPS với credentials qua file

Một fragment **minh họa** cho global:

```yaml
scrape_configs:
  - job_name: federate-secure
    metrics_path: /federate
    scheme: https
    honor_labels: true
    params:
      'match[]':
        - 'region_service:requests:rate2m'
    basic_auth:
      username: federation_reader
      password_file: /run/secrets/federation-password
    tls_config:
      ca_file: /etc/ssl/certs/regional-ca.crt
    static_configs:
      - targets: ["regional-prometheus.internal:443"]
```

File secret/CA phải được mount đúng và endpoint phải thực sự hỗ trợ TLS/auth. Đây **không phải fragment chạy được** nếu credentials/certificate chưa có. Không sao chép secret thật vào repo, bài học hoặc dashboard. Nếu dùng bearer token/mTLS, đối chiếu schema hiện hành và yêu cầu bảo mật của tổ chức.

### Giữ nguyên nhãn không đồng nghĩa tin nguồn vô hạn

`honor_labels: true` đúng cho federation, nhưng nếu nguồn không đáng tin phát `region="prod"` trong khi thực ra là staging, global vẫn có thể ingest dữ liệu mang nhãn sai. Bảo vệ identity bằng endpoint trust, mapping kiểm tra từ inventory và phân quyền, không chỉ bởi label value mà source tự công bố.

## 35. Federation, remote write, remote read và global query backend

| Cơ chế | Đường dữ liệu chính | Điểm mạnh | Không tự làm |
| --- | --- | --- | --- |
| **Hierarchical federation** | Global **pull** selected current series từ regional `/federate` | Chọn aggregates và giữ local drill-down | Historical backfill, HA dedup tự động |
| **Remote write** | Source **push** samples qua WAL/queue tới receiver | Centralize ingest, hữu ích cho long-term storage | Query federation, copy full TSDB blocks cũ |
| **Remote read** | Querying server đọc raw series/chunks từ remote | Mở rộng nguồn dữ liệu PromQL | Tự import vào local TSDB |
| **Distributed query layer** | Query nhiều stores/replicas theo kiến trúc backend | Multi-cluster querying/HA dedup khi hỗ trợ | Tự tạo rule quality hoặc policy nhãn đúng |
| **Object-storage block shipping** | Đẩy TSDB blocks qua backend tương thích | Lưu trữ/archival dài hạn theo thiết kế | Thay thế mọi scrape/query/rule semantics |

### Khi nào ưu tiên federation?

- Global chỉ cần **một số KPI đã tổng hợp** theo service/region.
- Regions có local Prometheus server/rules đang hoạt động ổn định.
- Kết nối global tới regional endpoints được phép và có SLA phù hợp.
- Không đòi backfill từng sample trong khoảng WAN outage.
- Muốn giữ raw instance-level cardinality tại vùng, không chuyển toàn bộ lên trung tâm.

### Khi nào chọn remote write hoặc backend khác?

- Muốn **đưa số lượng lớn raw series** tới backend có retention/HA/query engine riêng.
- Muốn store dữ liệu dài hạn bằng hệ thống có query federation/dedup/replication chuyên dụng.
- Cần nguồn dữ liệu global không phụ thuộc vào việc polling current values từng source.
- Cần quyền truy vấn theo tenant/multi-cluster hoặc dynamic discovery mà Prometheus đơn lẻ khó đáp ứng.

### Không ghép hai cơ chế mà không xác định ownership

Nếu global vừa federation aggregates từ regions vừa nhận remote-write **cùng aggregate metric/labels** vào TSDB, có thể xảy ra duplicate series, double counting hoặc dữ liệu timestamp chồng lấp. Mỗi metric family phải có **một authoritative ingest path** hoặc có cơ chế HA dedup/query ownership đã được chứng minh.

## 36. Runbook: Global No data, series thiếu vùng hoặc số liệu sai

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
| --- | --- | --- |
| Global `up{job="federate-regions"}=0` | Regional Prometheus down, WAN/TLS/DNS | `/-/ready` source, scrape error ở global |
| Target `up=1` nhưng không có recorded metric | Rule chưa sinh samples, selector không match | Query regional `region_service:*`, Rules API |
| Raw metrics xuất hiện ở Global | `match[]` quá rộng hoặc job scrape bổ sung | Global config và metric-name inventory |
| Raw metrics thiếu ở Regional | Exporter down, discovery/target relabel | Regional targets, `up{job="demo-checkout"}` |
| `/federate` trả HTTP 400 | Không có `match[]` hoặc invalid selector | Dùng `curl -G --data-urlencode` |
| Global scrape 404 | Sai `metrics_path`/proxy base path | Kiểm tra `/federate`, không dùng `/api/v1/query` |
| Global scrape 401/403 | Credentials hoặc ingress policy | Secret mount, CA/cert, auth gateway |
| Global scrape timeout | Source query/response nặng, WAN chậm | `scrape_duration_seconds`, selector breadth |
| Rule file không load | YAML/rule syntax sai | `promtool check rules`, Prometheus logs |
| `rate` regional rỗng lúc startup | Chưa có hai Counter samples trong range | Raw samples, interval, rule evaluation |
| Global data trễ hơn region | Rule evaluation + federation scrape cadence | Evaluation timestamp và scrape times |
| Region không có trong labels | Rule/external label bị thiếu | Regional output và `/federate` payload |
| Hai regions có cùng labels | Source identity bị collision | Labels `region/cluster`, final series |
| Global throughput bị nhân đôi | HA replicas cùng gửi/được scrape | Federation targets, dedup/replica labels |
| Global error ratio thấp đột ngột | Một vùng bị mất, denominator partial | `up`, expected inventory và KPI presence |
| Global p95 rỗng/NaN | `le` bị drop, buckets thiếu/không hợp lệ | Regional bucket rates và schema |
| Global p95 khó hiểu | Bucket boundaries khác nhau, approximation | Nhìn buckets/units của mỗi vùng |
| Global mean latency sai | Lấy trung bình means không trọng số | `sum(_sum rates)/sum(_count rates)` |
| Global queue depth sai | Queue bị scrape trùng hoặc không nên sum | Data contract Gauge và replicas |
| Grafana chỉ hiện North | Selector region/filter hoặc South stale | Data source query/labels, global target |
| Global không thấy lịch sử khi mới bật | Federation không backfill blocks cũ | Retention/migration architecture |
| Data gaps sau WAN outage | Polling miss các mốc giữa lúc outage | Scrape history và limitation |
| `honor_labels=false` gây nhãn `exported_job` | Label conflict | Bật `honor_labels:true`, review labels |
| Metrics count nhảy lớn sau thêm rule | Mở rộng matchers/labels | `scrape_samples_scraped`, TSDB head series |
| Thêm cluster mới không thấy trên Global | Static configs/inventory chưa update | Job target list và endpoint readiness |

### Bước 1 — Vẽ lại đường data

```text
Exporter -> Regional scrape -> Regional TSDB
  -> Regional recording rule -> /federate
  -> Global scrape -> Global TSDB -> PromQL / Grafana
```

Chọn **một metrics family** bị lỗi, đi từng hop từ trái sang phải. Không sửa global `match[]` trước khi biết regional recording rule có xuất time series hợp lệ hay không.

### Bước 2 — Kiểm tra regional raw data

Trên North/South, query:

```promql
up{job="demo-checkout"}
```

```promql
demo_checkout_requests_total{job="demo-checkout"}
```

Nếu raw metrics thiếu, root cause ở exporter/scrape/metric relabeling. Federation không tự chế tạo dữ liệu nguồn.

### Bước 3 — Kiểm tra regional recorded aggregate

```promql
region_service:requests:rate2m
```

```promql
region_service:duration_bucket:rate2m
```

Nếu rule rỗng, xem `/api/v1/rules`, `prometheus_rule_evaluation_failures_total`, missed iterations và tính hợp lệ của selectors/rate range. Nếu rule có kết quả nhưng mất `region` hoặc `le`, sửa **data contract** tại vùng.

### Bước 4 — Gọi `/federate` trực tiếp

```bash
curl -fsSG \
  --data-urlencode 'match[]=region_service:requests:rate2m' \
  'http://127.0.0.1:9091/federate'
```

Nếu regional Query API có data nhưng `/federate` rỗng, xem selector, labels, timestamp/lookback, content negotiation và auth/proxy. Nếu federation response có data đúng, chuyển sang Global scrape job.

### Bước 5 — Kiểm tra Global targets và payload count

```promql
up{job="federate-regions"}
```

```promql
scrape_samples_scraped{job="federate-regions"}
```

Nếu target UP nhưng sample count thiếu, có thể matchers không chọn đủ metric hoặc source rule chưa sẵn sàng. Nếu target DOWN, xử lý network/source trước khi phân tích PromQL toàn cục.

### Bước 6 — So labels cuối tại Global

```promql
region_service:requests:rate2m
```

Kiểm tra `region`, `cluster`, `job`, `instance`, `code`. Với `honor_labels:true`, global phải giữ nhãn do nguồn phát khi conflict. Nếu một vùng có `region=north` trên source nhưng bị gán sai ở global, kiểm tra rule labels/external labels/metric relabel và source identity.

### Bước 7 — Kiểm tra tính toán KPI

Đối chiếu:

```promql
sum by (region,service) (region_service:requests:rate2m)
```

```promql
sum by (service) (region_service:requests:rate2m)
```

```promql
histogram_quantile(
  0.95,
  sum by (service,le) (region_service:duration_bucket:rate2m)
)
```

Nếu các regions đều có data nhưng global rate khác sum vùng, kiểm tra duplicate sources, type/units, time alignment, staleness và có filter nào làm mất series.

### Bước 8 — Kiểm tra completeness trước khi báo “global SLO tốt”

So số vùng khỏe với **expected inventory**. Đừng chuyển missing series thành 0 và kết luận traffic/errors giảm là dấu hiệu cải thiện. Nếu vùng down, ghi rõ dashboard chỉ là **partial view**.

### Bước 9 — Xem lịch sử/retention

Nếu query quá khứ bị thiếu ở Global, kiểm tra global TSDB retention và khoảng federation outage; local region còn history không có nghĩa Global đã federate các samples lịch sử đó. Với yêu cầu history toàn vẹn, cần backfill/remote write/storage khác.

### Bước 10 — Kết luận nguyên nhân và regression tests

Lưu lại source config, selected matchers, rule versions, sample labels, cutover timestamps, query outputs và ảnh hưởng đến SLO. Tạo regression tests cho các thay đổi dễ gây lỗi: rename recording rule, đổi buckets, thêm status labels, đổi external labels, HA failover và thay đổi tần suất evaluation/scrape.

## 37. Bài tập thực hành và đáp án

Các bài tập dùng kiến trúc và số liệu của lab, trừ khi đề nêu một giả định khác. Đừng trả lời chỉ từ một PromQL expression; luôn xét **metric semantics, nhãn và dữ liệu nào thực sự đã tới global**.

### Bài 1 — Federation có phải remote write?

Global Prometheus chủ động gọi `/federate` của North. Đây là pull hay push?

**Đáp án:** **pull**. Global scrape selected current series từ regional Prometheus. `remote_write` là cơ chế sender push samples theo giao thức riêng và không tự đồng nghĩa federation.

### Bài 2 — Mục tiêu của phân cấp

Vì sao không để Global scrape mọi exporter/instance ở tất cả regions?

**Đáp án:** giảm cross-region network, global TSDB cardinality/query pressure, giữ local drill-down và giúp mỗi vùng vận hành độc lập. Tầng global chỉ cần KPI tổng hợp cho việc giám sát liên vùng.

### Bài 3 — Endpoint đúng

Global phải cấu hình `metrics_path: /federate` hay `/api/v1/query`?

**Đáp án:** `/federate`. Đây là exposition endpoint dành cho selected time series; `/api/v1/query` là PromQL JSON Query API.

### Bài 4 — Tham số bắt buộc

Gọi `/federate` không kèm `match[]` có hợp đồng đúng không?

**Đáp án:** không. Phải có **ít nhất một `match[]`**, mỗi argument là một instant vector selector.

### Bài 5 — Dùng PromQL aggregate trực tiếp trong `match[]`?

Có thể đặt `match[]=sum(rate(http_requests_total[5m]))` để source thực thi aggregate không?

**Đáp án:** **không**. `match[]` chấp nhận selector, không phải arbitrary PromQL expression. Tạo recording rule ở source trước, rồi chọn **recorded metric name**.

### Bài 6 — Hai `match[]`

Nếu có hai `match[]` cùng matching một series, global có bắt buộc ingest hai bản sao từ payload không?

**Đáp án:** theo federation contract, endpoint chọn **union** của các series matching, không có nghĩa mỗi match[] tạo một logical copy riêng. Tuy nhiên tránh cấu hình overlap không cần thiết để dễ review.

### Bài 7 — Vì sao `honor_labels: true`?

Nguồn có `job="checkout"`, đích scrape job tên `federate-regions`. Bật `honor_labels:true` nhằm mục đích gì?

**Đáp án:** giữ label từ source khi nó xung đột với nhãn mà destination muốn thêm. Nếu false, source job có thể đổi thành `exported_job="checkout"` và `job` bị gán bằng tên federation job.

### Bài 8 — Chọn raw metrics có đúng mục tiêu phân cấp?

`match[]: ['{__name__=~".+"}']` trên một source có hàng trăm nghìn series là lựa chọn thế nào?

**Đáp án:** quá rộng cho hierarchy aggregates-only. Nó có thể kéo gần như toàn bộ metric names, tăng network/TSDB/cardinality và rủi ro lộ nhãn. Nên chọn những recording metric names cụ thể.

### Bài 9 — Counter rate phải tính theo thứ tự nào?

Với nhiều instances có Counter resets, `rate(sum(counter)[5m:])` hay `sum(rate(counter[5m]))` có semantics tốt hơn?

**Đáp án:** **`sum(rate(counter[5m]))`** sau khi thêm `by(...)` phù hợp, để mỗi Counter reset được xử lý riêng trước khi aggregate.

### Bài 10 — Có nên rate một recorded rate?

Regional rule `region_service:requests:rate2m` là requests/s. Global có nên gọi `rate(region_service:requests:rate2m[5m])` để tính requests/s?

**Đáp án:** **không**. Metric đó đã là rate, cần **sum** các vùng để có tổng requests/s; rate của rate không còn là throughput.

### Bài 11 — Global throughput

North có status 200 rate 8/s và status 500 rate 2/s; South có 5/s và 1/s. Tổng requests/s toàn cầu?

**Đáp án:** **8+2+5+1=16 requests/s** khi cả hai nguồn đủ dữ liệu.

### Bài 12 — Global error rate

Từ số liệu trên, tổng error rate 5xx?

**Đáp án:** **2+1=3 errors/s**.

### Bài 13 — Global error ratio

Từ số liệu trên, error ratio toàn cục?

**Đáp án:** **3/16=0,1875=18,75%**. Không dùng average của 20% và 16,67%.

### Bài 14 — Sai lầm trung bình tỷ lệ

Vùng A xử lý 10.000 requests/s với error ratio 1%; vùng B xử lý 10 requests/s với error ratio 50%. Có thể coi (1%+50%)/2=25,5% là global error ratio không?

**Đáp án:** **không**. Tổng errors/s =100 +5=105, tổng traffic=10010; ratio ≈**1,049%**. Phải weighted theo volumes, không average hai percentages.

### Bài 15 — Histogram `le`

Vì sao `sum by(service)(rate(duration_bucket[2m]))` không phù hợp khi muốn global p95?

**Đáp án:** bỏ nhãn `le`, làm mất ngưỡng bucket; không còn dữ liệu phân phối để `histogram_quantile` tính quantile. Phải giữ `le` trong regional recorded bucket rates.

### Bài 16 — Trộn buckets khác schema

North xuất buckets 0.1/0.5/1/+Inf, South 0.2/0.7/1/+Inf. Có chắc global p95 của classic histogram gộp chính xác không?

**Đáp án:** **không**. Không thể giả định các boundaries khác nhau tạo cùng phân phối hợp lệ để gộp trực tiếp. Chuẩn hóa bucket schema/units khi thiết kế cross-region aggregation.

### Bài 17 — Có thể trung bình p95 các vùng?

North p95=0,2s, South p95=0,8s. `avg` hai giá trị có phải global p95 không?

**Đáp án:** **không**. Percentile không cộng tuyến tính; cần gộp bucket rates/histograms tương thích rồi tái tính `histogram_quantile`.

### Bài 18 — Tính p95 từ buckets lab

Global bucket rate cumulative ở 0.1/0.5/1/+Inf là 9/13/16/16 observations/s. p95 theo nội suy classic histogram gần bao nhiêu?

**Đáp án:** 0.95×16=15.2 nằm giữa 13 và 16, ngưỡng 0.5–1 giây:

\[
0.5+(15.2-13)/(16-13)\times0.5 \approx 0.867\ \mathrm{s}.
\]

Đây là **ước lượng từ bucket**, không phải exact p95.

### Bài 19 — Tính mean latency

Regional duration sum rates là 2,58 và 1,59 seconds/s; count rates là 10 và 6/s. Mean latency global?

**Đáp án:** **(2.58+1.59)/(10+6)=0.260625 giây**. Không average mean của từng vùng khi số observations khác nhau.

### Bài 20 — Query Gauge

North queue depth 5, South queue depth 3, hai queue độc lập. Global backlog?

**Đáp án:** **8** items qua `sum(region_service:queue_depth:sum)`. Không gọi `rate` trên Gauge queue depth.

### Bài 21 — CPU utilization percentages

Vùng A có 10 cores, dùng 9 cores (90%); vùng B có 100 cores, dùng 10 cores (10%). Average 90% và 10% có là tỷ lệ sử dụng CPU global không?

**Đáp án:** **không**. Tỷ lệ đúng từ capacity-weighted numerator/denominator là `(9+10)/(10+100)≈17,27%`. Regional aggregates nên giữ used cores và total capacity, không chỉ phần trăm.

### Bài 22 — Nhãn định danh vùng bị mất

Hai source ghi cùng metric name/labels nhưng không có `region`, một source rate 10/s và source kia 6/s. Rủi ro?

**Đáp án:** có thể gây **same-series collision**, duplicate timestamp/out-of-order hoặc giá trị không đúng, vì global không phân biệt nguồn. Cần label region ổn định và kiểm thử identity.

### Bài 23 — HA replicas

North có hai Prometheus replicas cùng tạo rates, Global scrape cả hai. Nếu mỗi replica mang `replica` khác và Global `sum` mà không dedup, điều gì xảy ra?

**Đáp án:** có thể **đếm đôi** lưu lượng North. Federation không tự làm HA dedup; cần failover tới một logical source hoặc backend/query layer có dedup phù hợp.

### Bài 24 — Cửa sổ evaluation và scrape

Regional recording rule chạy 15 giây một lần; Global scrape federation 30 giây/lần. Global có đầy đủ mọi sample recording mỗi 15 giây không?

**Đáp án:** **không**. Global scrape **giá trị hiện tại** theo lịch 30 giây, không tự tải lại toàn bộ history ở source.

### Bài 25 — Mới bật global federation

Source có raw+recorded data từ hai tháng trước. Hôm nay Global bật federation. Có lập tức thấy toàn bộ hai tháng history không?

**Đáp án:** **không**. `/federate` không làm historical backfill. Cần storage migration/backfill/remote storage riêng nếu business yêu cầu.

### Bài 26 — Mất một vùng

South không reachable, North vẫn gửi error rate 2/s. Global query giảm từ 3 xuống 2 errors/s. Có kết luận hệ thống ít lỗi hơn không?

**Đáp án:** **không**. Dữ liệu đang **partial**; cần xem `up{job="federate-regions"}`, KPI presence và expected regions. Số giảm có thể chỉ vì South mất khỏi kết quả.

### Bài 27 — `up=1` nhưng KPI biến mất

Global scrape North `up=1` nhưng không thấy `region_service:requests:rate2m{region="north"}`. Nguyên nhân có thể?

**Đáp án:** regional recording rule chưa có raw samples, rule evaluation lỗi/trễ, metric name/selector mismatch, data stale hoặc recording rule bị thay đổi. `up=1` chỉ chứng minh endpoint scrape thành công, không bảo đảm metric coverage.

### Bài 28 — `honor_timestamps:false`

Một operator muốn đặt false để global metrics luôn có timestamp hiện tại. Có nguy cơ gì?

**Đáp án:** có thể thay **source sample timestamp** thành thời điểm global scrape, che việc regional rule ngừng cập nhật/stale và làm khó đánh giá data freshness. Cần hiểu data contract trước khi đổi.

### Bài 29 — Native histogram federation

Muốn federate native histograms ở Prometheus phiên bản hỗ trợ, cần chú ý flag scrape nào?

**Đáp án:** đặt `scrape_native_histograms: true` ở scrape config của destination, đồng thời xác minh protocol negotiation/protobuf, histogram support và tính tương thích với source/version.

### Bài 30 — Cách kiểm thử hierarchy hoàn chỉnh

Một nhóm báo cáo “Global có 16 requests/s” sau khi bật federation. Những bằng chứng nào còn cần để tuyên bố thiết kế đạt mục tiêu?

**Đáp án:** xác nhận (1) raw metrics ở regions; (2) recording rules khỏe, đúng rate/count/`le`; (3) source `/federate` chỉ xuất selected aggregate series; (4) Global không ingest raw metrics; (5) nhãn region/cluster chính xác, không HA double count; (6) cả hai federation targets UP và KPI presence đầy đủ; (7) error ratio/p95/mean đúng semantics; (8) khi South down báo partial data; (9) resource/retention/alerts và security được theo dõi.

## 38. Checklist triển khai federation phân cấp liên vùng

### A. Chọn đúng kiến trúc

- [ ] Cần **global aggregate view** nhưng vẫn muốn raw instance/pod-level drill-down tại vùng.
- [ ] Federation được chọn thay vì remote-write full ingest vì nhu cầu chỉ gồm một tập KPI có thể tổng hợp.
- [ ] Biết `/federate` là **pull selected current series**, không phải historical backfill.
- [ ] Đã xác định topology 2 tầng hay 3 tầng, ownership và query data source ở mỗi tầng.
- [ ] Biết nhu cầu recovery khi WAN outage và không coi federation là một replication/backup protocol.
- [ ] Đã xác định query/retention/HA ở global có đủ khả năng xử lý aggregate scale.
- [ ] Không trộn data path federation và remote-write cùng labelset khi thiếu dedup/ownership.

### B. Recording rules và metric contract

- [ ] Các regional rules dùng `rate(Counter[W])` **trước khi `sum`**, giữ các dimensions cần thiết.
- [ ] Recorded rate được hiểu là **requests/s**, không gọi `rate` lần nữa ở global.
- [ ] Đối với ratio, giữ numerator/denominator rates riêng và **cộng rồi chia**.
- [ ] Đối với classic histogram, giữ `le` và bucket boundaries/units giống nhau giữa vùng.
- [ ] Global p95 được tính từ **sum(bucket rates)**, không average regional p95.
- [ ] Đối với mean latency, giữ sum/count rates để tính tỷ lệ có trọng số.
- [ ] Đối với Gauge, `sum/max/avg` theo ngữ nghĩa; không sum percentages không có trọng số.
- [ ] Names của recorded metrics thể hiện window/đơn vị, nhất quán giữa các vùng.
- [ ] Rule labels `region`/`service`/`code`/`le` có data contract được review.
- [ ] Không giữ `pod`/`request_id`/`user_id` hoặc raw URL động trong global aggregate.
- [ ] `promtool check rules`, `/api/v1/rules` và rule evaluation health đều được kiểm tra.

### C. Federation scrape config

- [ ] `metrics_path: /federate` đúng và `params: 'match[]'` có ít nhất một selector.
- [ ] Mỗi `match[]` là **instant vector selector**, không phải `sum(rate(...))`.
- [ ] Dùng allowlist metric names cụ thể khi có thể, tránh `{__name__=~".+"}`.
- [ ] `honor_labels: true` giữ source labels khi conflict.
- [ ] `honor_timestamps` được xem xét có chủ đích, không làm “trẻ hóa” dữ liệu stale.
- [ ] Global targets là **regional Prometheus servers**, không phải các exporters gốc.
- [ ] Source scrape/rule evaluation/federation scrape intervals đáp ứng data freshness.
- [ ] `scrape_timeout` phù hợp network, không chỉ tăng khi query quá rộng.
- [ ] Số samples/bytes nhận qua federation, global TSDB head và resource load nằm trong ngân sách.
- [ ] Thêm vùng mới có change request, target inventory, labels và dashboard/rules tests.

### D. Danh tính nguồn và HA

- [ ] Mỗi vùng có `region` xác thực, đúng nhất quán giữa TSDB vùng và payload federation.
- [ ] `external_labels` không bị hiểu nhầm là local raw metric labels.
- [ ] Không có hai regions ghi **cùng metric name + cùng labels** vào global.
- [ ] HA replicas không bị global cộng đôi; đã thiết kế failover/dedup rõ.
- [ ] Không drop `instance/replica/region` vô điều kiện để tránh out-of-order.
- [ ] Có expected inventory độc lập cho vùng/services quan trọng, không chỉ dựa vào targets đã discover được.

### E. Data quality, alerts và SLO

- [ ] Global giám sát `up{job="federate-regions"}` cho từng target.
- [ ] Có signal riêng cho **KPI presence và freshness** của regional recorded series.
- [ ] Khi một vùng mất, dashboard hiển thị **partial data**, không tự lấp 0 và tuyên bố traffic giảm.
- [ ] SLO alerts được ghép với data-quality alerts, không bị tắt âm thầm bởi missing inputs.
- [ ] `scrape_samples_scraped` và `scrape_duration_seconds` của federation job được theo dõi.
- [ ] Regional rule evaluation failures/missed iterations được giám sát độc lập.
- [ ] Có dashboard drill-down từ vùng global đến regional Prometheus khi cần điều tra nguồn.
- [ ] Cửa sổ query, staleness/lookback và độ trễ evaluations được giải thích rõ cho người dùng.
- [ ] Nếu dùng native histograms, đã kiểm tra `scrape_native_histograms`/schema support từng version.

### F. An toàn, vận hành và xác minh lab

- [ ] Regional `/federate` chỉ cho callers tin cậy truy cập, không mở public không có auth.
- [ ] TLS/auth/CA và secrets được cấu hình an toàn nếu qua mạng không tin cậy.
- [ ] Nguồn labels được xác minh, không coi `honor_labels` là cơ chế authentication.
- [ ] TSDB volumes của North, South, Global **độc lập**.
- [ ] `docker compose config` và `promtool check config/rules` PASS.
- [ ] North/South có raw counters, histogram buckets, regional recorded metrics.
- [ ] Global chỉ có selected regional aggregate series, không có raw `demo_checkout_requests_total`.
- [ ] Global rate ≈16/s, error ratio≈18,75%, queue depth=8 khi dữ liệu đầy đủ.
- [ ] Global p95 được suy từ buckets cùng `le`, mean từ tổng sum/count.
- [ ] Dừng South trong **lab** cho phép thấy data-quality signal, và khôi phục lại sau thử nghiệm.
- [ ] Không xóa hoặc sửa TSDB volumes production để khôi phục histogram/federation lỗi.
- [ ] Có runbook, rollback/config versioning và regression tests sau mỗi thay đổi.

## 39. Kết thúc lab, nguồn tham khảo và nguyên tắc vận hành

### Kết thúc containers mà không xóa TSDB

Trong thư mục `prometheus-federation-regions-lab`:

```bash
docker compose down
```

Lệnh này dừng/xóa containers và network thuộc Compose project, **giữ các named volumes theo mặc định**. Nếu chạy lại cùng volumes, raw Counters của exporter có thể reset vì processes được khởi tạo mới, còn regional/global TSDB vẫn có lịch sử trước đó; bạn có thể nhìn thấy một đoạn reset/gap trong query. Điều đó không nhất thiết là lỗi federation.

Để làm lại từ trạng thái sạch, dùng **Compose project và volumes mới trong lab**, hoặc cleanup *chỉ những volumes đã kiểm tra ownership của project demo*. **Không** dùng `docker compose down --volumes` trên production hoặc một project có dữ liệu mà bạn không định xóa.

### Thẻ ghi nhớ nhanh

| Câu hỏi | Câu trả lời cần nhớ |
| --- | --- |
| Hierarchical federation là gì? | Global Prometheus scrape **selected aggregate series** từ các Prometheus cấp dưới |
| Source endpoint? | `/federate` |
| Tham số bắt buộc? | Ít nhất một `match[]` instant vector selector |
| Có thể truyền `sum(rate(...))` trong `match[]`? | **Không**; cần recording rule ở source |
| Có historical backfill không? | **Không** mặc định; federation lấy selected current values theo scrape interval |
| `honor_labels`? | Thường đặt **`true`** để giữ source labels |
| Có cần nhãn vùng? | **Có**, để phân biệt data sources và tránh collisions |
| Rate toàn cục? | `sum(regional recorded rates)` |
| Error ratio toàn cục? | `sum(error rates)/sum(total rates)` |
| Global p95? | Gộp histogram bucket rates cùng `le` rồi `histogram_quantile` |
| Có lấy trung bình p95 regional được không? | **Không** |
| Global mean latency? | Tổng duration sum rates / tổng count rates |
| Một vùng mất, global sum giảm? | Có thể là **partial data**, không được kết luận workload cải thiện |
| HA replicas có tự dedup? | **Không**; cần topology/HA dedup contract |
| Federation có thay remote write không? | **Không**, hướng truyền và mục tiêu khác |
| Debug raw instance metrics ở đâu? | Ở regional/source Prometheus |

### Nguồn tham khảo chính thức

- **Prometheus Federation — hierarchical federation, `/federate`, `match[]`, `honor_labels` và native histograms:** https://prometheus.io/docs/prometheus/latest/federation/
- **Prometheus Configuration — scrape intervals, labels, `metrics_path`, `params`, TLS, relabeling và external labels:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus Recording Rules — cách khai báo `rule_files`, `record`, evaluation interval và `promtool`:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Prometheus Unit Testing for Rules — viết test cases/expected output:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- **PromQL Operators — `sum by`, `avg`, vector matching và aggregation semantics:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **PromQL Functions — `rate`, `histogram_quantile`, `timestamp` và histogram helpers:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus Histograms and Summaries — aggregation, percentiles và tính đúng trọng số:** https://prometheus.io/docs/practices/histograms/
- **Prometheus Alerting Rules — `for` và cách cấu hình alert policies:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Prometheus HTTP API — `/api/v1/query`, `/api/v1/query_range`, `/api/v1/rules`:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Prometheus Storage — TSDB/retention, remote write/read:** https://prometheus.io/docs/prometheus/latest/storage/
- **Prometheus Data Model — danh tính time series từ metric name và labels:** https://prometheus.io/docs/concepts/data_model/

Các trang `latest` mô tả khả năng của phiên bản hiện hành và có thể khác phiên bản dùng trong production. Đặc biệt, **native histogram federation/protobuf negotiation**, exposition mix types, rule evaluation flags và các scrape limits có thể thay đổi theo version. Khi ứng dụng thực, kiểm tra `prometheus --version`, `promtool`, cấu hình **đang được nạp**, số samples thực và logs tương ứng, thay vì copy một fragment của tài liệu mới vào binary cũ.

### Bảng quyết định cuối cho kiến trúc liên vùng

| Nhu cầu thực tế | Hướng cân nhắc |
| --- | --- |
| Global chỉ cần KPI có thể tổng hợp, local cần chi tiết | Hierarchical federation với regional recording rules |
| Cần toàn bộ raw series ở backend trung tâm lâu dài | Remote write đến backend đáp ứng retention/HA/tenant controls |
| Cần truy vấn linh hoạt qua nhiều stores/HA replicas | Query layer/backend có query federation & dedup |
| Cần vùng tự cảnh báo ngay khi WAN mất | Regional full server/ruler giữ alerts quan trọng tại chỗ |
| Cần global p95 có trọng số đúng | Export bucket rates/histograms tương thích, không export p95-only |
| Cần historical backfill sau outages | Workflow backfill/long-term storage riêng; không dựa vào `/federate` |
| Vùng có dữ liệu nhạy cảm | Giới hạn metrics exported, network ACL/auth/TLS và labels policy |
| Global data có thể thiếu vùng | Data-quality alerts + inventory/expected region coverage |

**Kết luận:** **Federation phân cấp cho chỉ số tổng hợp liên vùng** cho phép mỗi Prometheus khu vực **scrape và giữ dữ liệu chi tiết**, tính trước những metrics có ý nghĩa thống kê bằng **recording rules**, rồi để Prometheus toàn cục **pull đúng các series tổng hợp** qua `/federate` với `match[]` và `honor_labels: true`. Thiết kế này giảm cardinality và lưu lượng liên vùng, đồng thời giữ khả năng drill-down cục bộ. Điều kiện để số liệu toàn cục đáng tin là **contract nhãn `region/service/code/le` nhất quán**, Counter được `rate` trước `sum`, error ratios và means được tổng hợp theo trọng số, histogram buckets được gộp trước khi tính percentile, và HA replicas không bị đếm đôi. Federation **không backfill lịch sử, không tự dedup và không biến dữ liệu thiếu vùng thành số 0 hợp lệ**. Muốn hệ thống vận hành an toàn, cần giám sát trọn chuỗi **regional scrape → regional rules → `/federate` → global scrape → PromQL/SLO**, bảo vệ các federation endpoints và báo rõ trạng thái **partial data** bất cứ khi nào một vùng không còn góp mặt trong kết quả toàn cục.
