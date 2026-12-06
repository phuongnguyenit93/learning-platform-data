# Chọn recording rule để giảm tính toán lặp lại

## 1. Bài toán: một biểu thức PromQL bị tính lại hàng trăm lần

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus scrape metrics từ các targets, lưu dữ liệu chuỗi thời gian trong TSDB, truy vấn bằng PromQL và phục vụ Grafana, alerting rules và các công cụ vận hành. Với số lượng series lớn, một biểu thức như `sum by(service)(rate(http_requests_total[5m]))` có thể phải đọc và tính toán trên hàng chục nghìn series.

Giả sử 20 dashboard đều dùng cùng một tỷ lệ HTTP 5xx, mỗi dashboard có nhiều panel và làm mới 30 giây một lần. Nếu từng panel trực tiếp chạy biểu thức gốc, Prometheus phải thực hiện **những phép tính tương tự lặp lại**. Một **recording rule** có thể tính trước một kết quả ở lịch định kỳ, ghi nó thành time series mới, rồi dashboard/alert đọc series ngắn gọn đó.

**Nhưng không phải mọi truy vấn nặng đều nên tạo recording rule.** Rule vẫn tiêu CPU, RAM, I/O và tạo thêm series được lưu trên TSDB, ngay cả khi không ai đang xem dashboard. Precompute quá nhiều hoặc gộp sai nhãn có thể làm chi phí tăng và khiến số liệu mất ý nghĩa.

### Mục tiêu sau bài học

1. Giải thích chính xác recording rule thực thi, tạo metric và được truy vấn lại thế nào.
2. Chọn candidate dựa trên **tần suất lặp lại, chi phí truy vấn gốc, số người dùng, độ ổn định ngữ nghĩa và cardinality đầu ra**.
3. Đo baseline query trước và sau, phân biệt **latency**, **samples read**, **chi phí đánh giá định kỳ** và **chi phí lưu trữ**.
4. Viết rules đúng thứ tự `rate` trước `sum`, giữ đủ labels, và tổng hợp ratio/histogram chính xác.
5. Chọn `evaluation_interval`/group `interval`, cửa sổ `[5m]` và mức freshness phù hợp.
6. Validate bằng `promtool check rules`, unit-test bằng `promtool test rules` và quan sát rule health sau khi nạp.
7. Triển khai/migration có đối chiếu kết quả, rollback và tránh phụ thuộc ghi metric không được kiểm soát.

## 2. Recording rule hoạt động ra sao?

Theo Prometheus, **recording rule định kỳ đánh giá một PromQL expression và lưu kết quả dưới tên metric mới**. Đầu ra là time series có thể được query lại như một metric bình thường. Xem [đặc tả recording rules chính thức](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).

```mermaid
flowchart LR
    E["Exporters / ứng dụng"] --> S["Prometheus scrape và TSDB"]
    S --> P["PromQL nặng<br/>rate + sum + filter"]
    P --> R["Recording rule<br/>đánh giá mỗi 30s"]
    R --> M["Metric đã tính sẵn<br/>service:http_requests:rate5m"]
    M --> G["Grafana dashboards"]
    M --> A["Alerting rules"]
    M --> Q["API query / automation"]
```

### Ví dụ ngắn

Truy vấn trực tiếp:

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

Rule:

```yaml
groups:
  - name: api-precompute
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api"}[5m])
          )
```

Sau khi Prometheus nạp và đánh giá rule, query đơn giản:

```promql
service:http_requests:rate5m{cluster="prod",service="orders"}
```

trả giá trị **requests/giây** gần nhất được ghi ở kỳ evaluation, thay vì mỗi panel lại tính `rate` từ Counter nguồn và cộng hàng loạt series.

### Phân biệt với alerting rule

| Loại rule | Field trong YAML | Hành vi |
| --- | --- | --- |
| **Recording rule** | `record: <metric_name>` | Ghi một metric time series mới vào TSDB |
| **Alerting rule** | `alert: <alert_name>` | Tạo/tracking alert instances, Pending/Firing, gửi Alertmanager |

Một recording rule **không tự gửi page** và không có `for`. Alerting rule có thể **dùng kết quả recording rule** để quyết định khi nào báo động.

## 3. Điều kiện thực sự làm recording rule có lợi

Tư duy chọn candidate theo **tải hiện tại** và **khả năng dùng lại**:

| Thuộc tính | Candidate tốt | Candidate kém |
| --- | --- | --- |
| Tần suất query | Nhiều dashboards/panels/API gọi lặp | Một người chạy thủ công mỗi tháng |
| Chi phí query | Quét nhiều series/long range, aggregation lớn | Selector đơn giản trả vài mẫu |
| Tính ổn định | Metric contract và ngưỡng truy vấn tương đối bền | Query ad hoc liên tục đổi filter |
| Kết quả đầu ra | Sau aggregate còn ít series, labels hữu ích | Output gần bằng cardinality nguồn |
| Nhiều consumers | Grafana, alerts và automation cùng dùng | Chỉ một panel không tốn CPU |
| Freshness | Chấp nhận giá trị từ kỳ eval gần nhất | Yêu cầu cập nhật ở từng giây hoặc từng scrape |
| Độ tin cậy | Có rule ownership, validation và monitoring | Không ai chịu trách nhiệm khi rule fail |
| Ngữ nghĩa | Phép tính có thể precompute mà không sai nghĩa | Cần thông tin động/user-specific đã bị aggregate bỏ |

**Heuristic hợp lý:** candidate hấp dẫn nhất là một **biểu thức đắt, được tái sử dụng nhiều lần, có thể giảm đáng kể cardinality**, và không yêu cầu độ tươi cao hơn interval của rule.

Không đặt điều kiện “query dài trên 100 ký tự” hoặc “có ba dấu ngoặc” làm tiêu chí. Độ dài cú pháp khác **chi phí thực thi**.

## 4. Bốn loại chi phí phải phân biệt

| Chi phí | Đo điều gì? | Recording rule tác động |
| --- | --- | --- |
| **Latency của query** | Mất bao lâu để người dùng nhận kết quả | Có thể giảm nếu đọc series đã tính sẵn |
| **CPU/memory/query engine work** | Samples/timeseries được xử lý mỗi lần query | Có thể giảm cho consumers nhưng dời chi phí sang evaluator |
| **Chi phí evaluation định kỳ** | Rule phải chạy dù không ai mở dashboard | **Tăng** do Prometheus đánh giá ở mỗi interval |
| **TSDB storage/series/cardinality** | Dữ liệu đầu ra được persist theo retention | **Tăng** thêm series, WAL, head và blocks |

**Đặc biệt:** giảm 100 ms *wall-clock latency* không đồng nghĩa đã tiết kiệm 100 ms **CPU**. Một query có thể đang chờ I/O, queue hoặc remote backend. Đo latency và samples-read riêng; dùng CPU profiling/self-metrics nếu cần định lượng tài nguyên.

### Mô hình để đánh giá sơ bộ

Gọi:

- `Q`: số request query sử dụng cùng biểu thức trong một phút.
- `L_raw`: latency trung bình của query nguyên bản.
- `L_recorded`: latency query đã tính sẵn.
- `f_eval`: số lần rule được đánh giá trong một phút.
- `C_eval`: chi phí thực thi rule tại mỗi evaluation.

Lợi ích **latency mà callers quan sát**:

\[
\Delta L_{\mathrm{caller}}=Q\,(L_{\mathrm{raw}}-L_{\mathrm{recorded}}).
\]

Ước tính **query-work được chuyển khỏi caller** phải trừ thêm `f_eval×C_eval` và xem cùng **một đơn vị tài nguyên**. Đó chưa phải tổng chi phí hệ thống vì thiếu TSDB write, WAL, retention, storage I/O và mức độ đồng thời.

**Không cộng byte storage trực tiếp vào milliseconds**. Thay vào đó đặt các ràng buộc riêng: “CPU budget”, “query p95 latency”, “TSDB series budget”, “freshness SLA” và “rule-evaluation SLO”.

## 5. Ví dụ minh họa: vì sao số lần dùng lại quyết định ROI

Giả định một query nặng có:

```text
200 panel-calls mỗi chu kỳ refresh 30s
=> 400 query requests/phút
Latency trung bình query raw      = 150 ms/request
Latency trung bình query record   = 15 ms/request
Rule evaluation interval          = 30s => 2 lần/phút
Chi phí mỗi lần eval rule giả định = 150 ms wall-clock
```

Nếu dùng số đo **thời gian truy vấn cộng dồn** để minh họa (không phải CPU):

```text
Caller latency sum trước = 400 × 0,150s = 60s/phút
Caller latency sum sau   = 400 × 0,015s = 6s/phút
Periodic rule eval       =   2 × 0,150s = 0,3s/phút
Tổng tương đương minh họa sau ≈ 6,3s/phút
```

**54 giây latency cộng dồn** không có nghĩa đã tăng tốc đồng hồ thật 54 giây/phút; các requests có thể chạy đồng thời. Số minh họa chỉ cho thấy tại **tần suất sử dụng cao**, chi phí precompute hai lần/phút có thể hợp lý.

### Nếu chỉ có 1 query mỗi 10 phút?

```text
Query raw: 0,1 request/phút × 150ms = 0,015s/phút
Recording: 2 eval/phút × 150ms      = 0,300s/phút
```

Precompute khiến engine phải tính **nhiều hơn** trước khi kể tới write/storage. Trường hợp này thường **không nên tạo recording rule**, trừ khi có nhu cầu availability/consistency khác.

### Không dùng các con số giả định làm benchmark production

Ví dụ này giả định mỗi call độc lập và bỏ qua caches, concurrency, query result size, remote read, scheduling và các tối ưu của engine. Muốn quyết định, phải đo trước/sau trên cùng workload, time range, step và phạm vi labels.

## 6. Tìm candidate từ query thực, không đoán mò

Nguồn dữ liệu để kiểm tra:

1. **Grafana Query Inspector**: biểu thức, HTTP request, response time, số series, time range và step.
2. **Prometheus HTTP API `stats=all`**: query timings và lượng samples engine sử dụng (nếu phiên bản/flags hỗ trợ).
3. **Prometheus query log** khi được bật theo chính sách, có thông tin thực thi; phân tích sau khi **khử thông tin nhạy cảm**.
4. **Prometheus self-metrics**: query concurrency/latency, rule evaluation durations, TSDB series/samples.
5. **Rule inventory**: có bao nhiêu consumers lặp biểu thức? Dashboard nào refresh liên tục?

### Gọi API để đo

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (cluster,service) (rate(http_requests_total{job="api"}[5m]))' \
  --data-urlencode 'stats=all'
```

Tham số `stats=all` có thể cho `data.stats.timings` và `data.stats.samples`. Ở một số phiên bản, thống kê per-step cần flag tương ứng; hãy kiểm tra response thật, **không giả định schema chính xác giống nhau trên mọi bản**.

### Đọc thống kê đúng ngữ nghĩa

- `timings.evalTotalTime`: thời gian đánh giá theo báo cáo engine; không tự coi là CPU time.
- `timings.execQueueTime`: thời gian chờ/queue nếu được trả.
- `samples.totalQueryableSamples`: đại lượng tính tiêu thụ logical samples, có thể đếm các cửa sổ chồng nhau nhiều lần.
- `samples.samplesRead`: samples evaluator thực sự đọc theo ngữ nghĩa API; **không** tương đương số bytes physical disk I/O.

**Đo cùng truy vấn ở nhiều mốc và tải khác nhau.** Query cache, WAL/head state, block cache, tenant, warm/cold data và time range ảnh hưởng kết quả.

## 7. Cách ưu tiên candidate bằng scorecard

Cho mỗi biểu thức nghi ngờ nặng, chấm điểm từ 0 đến 2 theo **số đo thực**, không cần tuyệt đối chính xác:

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
| --- | --- | --- | --- |
| Lượt query/ngày | Hiếm | Vài chục | Hàng trăm/hàng nghìn |
| Latency/samples read | Rẻ | Trung bình | Nằm trong nhóm đắt nhất |
| Số consumers | Một người | Một dashboard | Nhiều dashboards/alerts |
| Giảm cardinality | Hầu như không | ~2–10× | Lớn hơn ~10× |
| Tính ổn định expression | Ad hoc | Có version tương đối | Chuẩn SLI/metric contract |
| Freshness chấp nhận | Không chờ | Chờ rất ít | Chờ một interval dễ dàng |
| Dễ test | Thiếu expected values | Có vài test | Có test + owner + rollback |

**Score 12–14** đáng ưu tiên benchmark; **score thấp** có thể giữ query trực tiếp. Đây là **công cụ ra quyết định minh họa**, không phải ngưỡng do Prometheus quy định. Một rule cực đắt nhưng chỉ dùng một lần có thể vẫn không đáng precompute; một rule có SLO critical thì phải đánh giá mức độ tin cậy riêng.

### Chú ý phần chi phí bị scorecard che

Ngay cả rule đạt score cao, phải xem:

- Output series có tăng mạnh theo `route`/`pod`/`tenant` không?
- Query cần freshness vài giây hoặc phải đúng timestamp ngay sau scrape không?
- Có nhiều Prometheus replicas cùng ghi metric trùng khi remote write không?
- Rule phụ thuộc loại dữ liệu chưa được hỗ trợ tốt (native histogram/mixed samples)?

**Scorecard chỉ giúp sàng lọc, không thay kiểm thử PromQL và đánh giá tài nguyên.**

## 8. Một metric contract xuyên suốt bài

Giả sử API gateway/backend export Counter:

```text
http_requests_total{
  job="api",
  cluster="prod-hcm",
  service="orders",
  instance="api-1:8080",
  route="/v1/orders/{id}",
  method="GET",
  code="200"
}

http_requests_total{
  job="api",
  cluster="prod-hcm",
  service="orders",
  instance="api-1:8080",
  route="/v1/orders/{id}",
  method="GET",
  code="503"
}
```

Metric trên là **giả định phục vụ bài học**, không phải tên/nhãn được bảo đảm trong mọi exporter hoặc Spring Boot setup.

| Label | Vai trò | Nguy cơ |
| --- | --- | --- |
| `job` | Chọn tập targets nguồn | Gộp nhầm nhiều jobs nếu bỏ filter |
| `cluster` | Không cộng nhầm các cụm | Có thể khác với `external_labels` |
| `service` | Đơn vị dashboard/SLO | Naming không nhất quán giữa services |
| `instance` | Phân biệt replicas | Cardinality tăng khi scale/restart |
| `route` | Route template của request | Dùng URL raw ID sẽ tăng cardinality vô hạn |
| `method` | GET/POST/PUT... | Hữu ích nhưng nhân số series |
| `code` | HTTP status | Nhóm `5xx`, `4xx` theo hợp đồng |

### Ước lượng số series ở đầu vào

Giả sử **một cluster**, 10 services; mỗi service có 20 replicas, 50 routes, 5 methods và 6 code values:

\[
N_{\mathrm{raw,max}}=10\times20\times50\times5\times6
=300000\text{ series}.
\]

Đây là số **tổ hợp tối đa giả định nếu mọi tổ hợp xuất hiện**, không phải đo cardinatility thật. Dữ liệu thực có thể ít hơn; thêm histogram buckets hoặc đổi labels có thể nhiều hơn.

Khi aggregate xuống `(cluster,service)`, mỗi recording rule thường tạo tối đa **10 series** trong kịch bản này. Nhưng loại bỏ `route`, `instance`, `method`, `code` cũng đồng nghĩa **không thể truy vấn lại các chiều ấy từ metric đã gộp**.

## 9. Biểu thức gốc: tổng request rate qua các instances

Một query dashboard phổ biến:

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

Diễn giải:

1. Selector `{job="api"}` lấy những Counter phù hợp.
2. `rate(...[5m])` tính tốc độ tăng **theo từng series Counter riêng biệt**.
3. `sum by(cluster,service)` cộng mọi `instance/route/method/code` đã chọn cho cùng service.
4. Kết quả là **requests/giây**; output chỉ có `cluster/service`.

**Phải `rate` trước `sum`** vì mỗi Counter của một replica có thể reset độc lập. `rate(sum(http_requests_total)[5m])` không phải PromQL hợp lệ nếu viết range selector lên biểu thức như metric selector; ngay cả dùng subquery để thực hiện “sum rồi rate” thì mất khả năng nhận diện resets từng Counter và có thể sinh spikes.

### Ví dụ reset

```text
Replica A: Counter 1000 -> restart -> 20
Replica B: Counter 3000 -> 3040
```

`rate(A[5m])` điều chỉnh reset của A; `rate(B[5m])` giữ tốc độ của B. Nếu cộng các Counter thô trước, sự giảm tổng có thể bị nhìn nhầm là reset của toàn fleet hoặc che bởi tăng ở B.

## 10. YAML recording rules dùng được cho dashboard lẫn alerts

File `api-rates.rules.yml` minh họa:

```yaml
groups:
  - name: api-service-rate5m
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api",code=~"5.."}[5m])
          )

      - record: service:http_requests_5xx_per_requests:ratio_rate5m
        expr: |
          service:http_requests_5xx:rate5m
          /
          service:http_requests:rate5m
```

**Ba giá trị khác nhau:**

| Recording metric | Đơn vị | Mục đích |
| --- | --- | --- |
| `service:http_requests:rate5m` | requests/s | Tổng lưu lượng |
| `service:http_requests_5xx:rate5m` | 5xx requests/s | Tử số tỷ lệ lỗi |
| `service:http_requests_5xx_per_requests:ratio_rate5m` | tỷ lệ 0–1 | 5xx/total cho cluster+service |

**Cảnh báo về metric contract:** nếu không có series `code=~"5.."` trước khi xảy ra lỗi, recording numerator có thể **vắng mặt** thay vì 0. Tỷ lệ `numerator/denominator` lúc đó cũng vắng mặt. Nên pre-initialize outcome Counters hoặc xây phép zero fallback **chỉ khi đã chứng minh đủ mẫu số và không che missing telemetry**; xem mục 17.

### Quy tắc gọn có cần giữ cả ba metrics?

Không nhất thiết. Nếu chỉ dùng ratio và cần truy vấn nó liên tục, có thể chỉ ghi ratio; nhưng nếu muốn **đọc số lượng requests** và tái tổng hợp theo các mức khác, giữ các thành phần **numerator/denominator** thường có giá trị hơn. Đây là tradeoff storage và tái sử dụng, không phải yêu cầu ghi mọi intermediate expression.

## 11. Tại sao chia tỷ lệ phải sau khi cộng tử và mẫu?

Giả sử hai replicas:

| Replica | Requests/s | 5xx/s | Error ratio |
| --- | ---: | ---: | ---: |
| A | 100 | 1 | 1% |
| B | 10 | 2 | 20% |
| **Tổng** | **110** | **3** | **2,727%** |

Tỷ lệ toàn service đúng:

\[
\mathrm{ErrorRatio}_{service}=\frac{1+2}{100+10}
=\frac{3}{110}\approx2.727\%.
\]

**Sai:**

\[
\frac{1\%+20\%}{2}=10.5\%.
\]

Vì replica A và B có traffic khác nhau, trung bình không trọng số các ratios không đại diện tất cả requests.

### PromQL đúng

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api",code=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

### PromQL không nên dùng để tính tỷ lệ service

```promql
# Không phải tổng lỗi có trọng số traffic:
avg by (cluster, service) (
  rate(http_requests_total{job="api",code=~"5.."}[5m])
  /
  rate(http_requests_total{job="api"}[5m])
)
```

Ở đây phép chia còn có thể **không match series** vì code labels numerator/denominator khác nhau, trước cả sai lầm lấy trung bình. **Quy tắc chung:** tổng hợp numerator và denominator riêng ở cùng mức, rồi chia. Xem [Prometheus: recording rules và aggregation ratios](https://prometheus.io/docs/practices/rules/).

## 12. Chọn nhãn đầu ra: giảm chi phí nhưng không phá nhu cầu điều tra

Khi precompute, **nhãn bị bỏ không thể phục hồi từ kết quả đã gộp**. Hãy hỏi consumers cần phân tích ở cấp nào:

| Output labelset | Dùng cho | Series theo kịch bản mục 8 |
| --- | --- | ---: |
| `cluster,service` | SLO/alert/service overview | 10 |
| `cluster,service,route` | Dashboard tìm route lỗi | Tối đa 500 |
| `cluster,service,route,method` | Điều tra endpoints theo HTTP method | Tối đa 2.500 |
| `cluster,service,instance` | Cô lập replica | Tối đa 200 |
| Giữ `cluster,service,instance,route,method,code` | Gần như nguồn thô | Tối đa 300.000 |

Một rule ở **service level** có ROI rất lớn nếu nhiều consumers chỉ cần service. Nhưng nếu dashboard cần `route`, đừng thay bằng `service:http_requests:rate5m` rồi cố lọc `route="..."`: label ấy **không còn**.

### Hai tầng recording rules khi thật sự có nhu cầu

```yaml
groups:
  - name: api-route-and-service
    interval: 30s
    rules:
      - record: service_route:http_requests:rate5m
        expr: |
          sum by (cluster, service, route) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            service_route:http_requests:rate5m
          )
```

**Trong chế độ mặc định**, các rules cùng group được chạy **tuần tự** với cùng evaluation timestamp, nên tầng service có thể sử dụng output đã ghi từ tầng route trước đó. Khi bật feature flag `concurrent-rule-eval` trên phiên bản hỗ trợ, những rules **độc lập** có thể chạy đồng thời; các dependencies cần được engine nhận diện và xử lý đúng. Tuy nhiên đây vẫn thêm **500 + 10 series** trong ví dụ, chứ không miễn phí. **Đây là phương án thay thế rule service-level ở mục 10**, không được đồng thời nạp cả hai phương án tạo cùng metric name và labelsets.

### Chọn `by` hay `without`?

- `sum by(cluster,service)`: **chỉ giữ** hai labels này, rất rõ contract cho service metric.
- `sum without(instance,route,method,code)`: bỏ một số dimensions nhưng **giữ các nhãn còn lại** như job, namespace, tenant. Đây là gợi ý thường gặp trong Prometheus recording-rule best practices để không gộp nhầm các nhãn mới.

Chọn cách nào phụ thuộc hợp đồng nhãn **được phép giữ** và mức cardinality chấp nhận. `without` có thể vô tình giữ label mới high-cardinality; `by` có thể vô tình gộp nhiều tenant/jobs. **Kiểm tra output labelsets thực**, không áp dụng một quy ước mù quáng.

## 13. Đặt tên metric thể hiện rõ mức aggregate và phép tính

Prometheus khuyến nghị dạng:

```text
level:metric:operations
```

Trong đó `level` mô tả chiều đầu ra, `metric` giữ nguồn gốc metric, `operations` thể hiện các phép đã dùng theo thứ tự hợp lý.

| Ví dụ | Diễn giải |
| --- | --- |
| `service:http_requests:rate5m` | Tốc độ requests/giây theo service, cửa sổ 5m |
| `service:http_requests_5xx:rate5m` | Tốc độ 5xx theo service, cửa sổ 5m |
| `service:http_requests_5xx_per_requests:ratio_rate5m` | Tỷ lệ lỗi 5xx/total |
| `service_route:http_requests:rate5m` | Tốc độ requests theo service và route |
| `service:http_request_duration_seconds_bucket:rate5m` | Bucket rates đã gộp theo service, vẫn giữ `le` |

**Quy tắc kinh nghiệm:**

1. Một tên recording metric là **contract**; dashboard/alerts có thể phụ thuộc lâu dài.
2. Dùng ký hiệu `:` để phân biệt metric tính toán là thực hành Prometheus phổ biến; vẫn phải hợp lệ với metric name rules/compatibility layer.
3. Giữ suffix `:rate5m` nếu cửa sổ là `[5m]`, không viết `:rate1m` khi thực tế dùng 5m.
4. Không nhét mọi cluster/service/instance vào **tên metric**; đó là việc của labels.
5. Không đặt trùng tên với metric exporter nguồn hoặc một recording rule khác tạo **cùng labelset/timestamp**.
6. Không đổi tên có nhiều consumers mà không có migration/versioning.

### Đặt tên theo convention chứ không phải syntax duy nhất

`service:http_requests:rate5m` không phải tên bắt buộc của Prometheus; tổ chức có thể chọn style khác. Điểm quan trọng là tên **phản ánh đủ phép tính, đơn vị và aggregation level**, tránh nhầm giữa rate và Counter thô.

## 14. Chọn cửa sổ `[5m]` và interval 30 giây: hai quyết định khác nhau

Trong rule:

```yaml
groups:
  - name: api-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (cluster,service) (rate(http_requests_total[5m]))
```

- `[5m]`: lượng **dữ liệu nguồn quá khứ** để tính mỗi điểm `rate`.
- `interval: 30s`: nhịp Prometheus **đánh giá và ghi ra metric**.
- `scrape_interval: 15s`: nhịp thu thập **Counter nguồn**.
- `Grafana query_range step`: nhịp hiển thị kết quả trên dashboard, độc lập với ba số trên.

```mermaid
flowchart TD
    A["Scrape Counter nguồn<br/>mỗi 15s"] --> B["rate(...[5m])<br/>cửa sổ tính toán"]
    B --> C["Recording evaluator<br/>mỗi 30s"]
    C --> D["Series đã ghi<br/>1 sample mỗi 30s"]
    D --> E["Grafana Query<br/>step 30s, 1m, 5m..."]
```

### Nếu đặt interval quá dài?

Rule 5m/lần sẽ tạo ít samples hơn nhưng người dùng có thể phải xem **điểm tính sẵn đã cũ gần 5 phút**. Alerting rule phụ thuộc metric có thể phản ứng chậm hơn. Không dùng rule interval 5m cho tín hiệu yêu cầu phát hiện trong 30s.

### Nếu đặt interval quá ngắn?

Rule mỗi 5s khi source scrape 30s thường tính đi tính lại gần cùng dữ liệu; thêm CPU/TSDB writes mà không tăng thông tin. Nếu mỗi evaluation kéo dài 7s, group có thể **bỏ lỡ các kỳ 5s tiếp theo**.

**Nguyên tắc:** interval phải phù hợp **scrape resolution, yêu cầu freshness, chi phí rule và consumers**, không chỉ khớp một con số mặc định.

## 15. Một recording metric là materialized view có độ trễ

Truy vấn raw vào 12:00:20:

```promql
sum by (service) (rate(http_requests_total[5m]))
```

có thể dùng samples vừa được scrape đến thời điểm đó. Nhưng recording metric cuối cùng ghi ở 12:00:00:

```promql
service:http_requests:rate5m
```

thì sample được query ở 12:00:20 phản ánh **kết quả đã tính tại 12:00:00**, không cập nhật magic 20 giây cuối. Chênh lệch có thể lớn nếu sự cố vừa bắt đầu.

### Tính độ cũ của recording sample

```promql
time() - timestamp(service:http_requests:rate5m)
```

Đây là **tuổi timestamp sample ghi**, không phải phép đo đầy đủ **độ mới của Counter gốc**. Nếu source bị stale nhưng expression vẫn trả zero fallback, recording output vẫn có timestamp mới và có thể che lỗi nguồn.

### Mất lịch evaluation?

Một query instant chọn last sample trong lookback có thể vẫn thấy giá trị cũ cho tới khi stale/lookback timeout. Range query thường có **khoảng hổng** hoặc các điểm lặp gần như nhau sau một giai đoạn missed evaluations. Không dùng `last_over_time(...)` vô điều kiện để “lấp lỗ” khiến chart trông liên tục nhưng sai sự cố.

## 16. Khi dùng recording rule cho Grafana range query

Giả sử dashboard hiển thị 6 giờ với step 30s:

```text
Number of evaluation timestamps
  = floor((6 × 3600)/30) + 1
  = 721 điểm
```

Khi dùng raw query `sum(rate(http_requests_total[5m]))`, engine đánh giá tại **721 timestamps**, mỗi điểm sử dụng cửa sổ Counter 5m. Với recording metric precomputed 30s, dashboard chủ yếu đọc những kết quả đã được lưu.

### Nhưng có 3 giới hạn

1. `query_range.step=5s` trên metric ghi mỗi 30s có thể hiển thị **các giá trị được giữ nguyên giữa hai sample** theo instant selector/lookback; không tạo thêm độ phân giải nguồn.
2. Recording metric mới triển khai hôm nay **không có sẵn lịch sử 6 tháng** dù Counter gốc còn retention 6 tháng. Query lịch sử trước khi rule tồn tại sẽ rỗng trừ khi có backfill được thiết kế riêng.
3. `avg_over_time(service:http_requests:rate5m[1h])` **không tương đương chính xác** `rate(http_requests_total[1h])`; nó là trung bình nhiều rates 5m chồng nhau, chịu ảnh hưởng gaps/sampling và cách weighting.

**Không “nâng cấp” lịch sử cũ bằng cách kéo dài step hay lookback.** Cần chọn đúng định nghĩa thời gian của metric.

## 17. Điều kiện metric vắng mặt và mẫu số bằng 0

Ví dụ recording error ratio:

```promql
service:http_requests_5xx:rate5m
/
service:http_requests:rate5m
```

Có ba tình huống:

| Tình huống | Kết quả có thể thấy | Diễn giải |
| --- | --- | --- |
| 100 requests/s, không có 5xx và Counter bad đã pre-initialize | Ratio 0 | Có data hợp lệ, quan sát không có 5xx |
| Không có traffic, Counter total tồn tại nhưng rate=0 | `0/0 = NaN` | **Không có quan sát request để suy tỷ lệ** |
| Target/metric `bad` missing hoặc rule lỗi | Ratio rỗng | **Không tự suy thành 0% lỗi** |

**Lựa chọn tốt nhất:** thiết kế instrumentation để các Counter cần thiết tồn tại từ lúc start và một request được đếm đúng một lần tại ranh giới SLI.

### Zero fallback chỉ khi có metric contract rõ

```promql
(
  service:http_requests_5xx:rate5m
  or on (cluster, service)
  (0 * service:http_requests:rate5m)
)
/
service:http_requests:rate5m
```

Expression này chèn 0 cho một `cluster/service` có denominator nhưng thiếu numerator. Nó **có thể che sự cố metric `5xx` bị drop**; chỉ dùng khi đã chứng minh vắng numerator thực sự đồng nghĩa **chưa có lỗi được đo**, đồng thời monitor telemetry-health riêng. Không dùng `clamp_min(denominator,1)` để bịa một tỷ lệ khi traffic bằng 0.

### Alerting tiêu thụ recording metric vẫn phải bảo vệ No Data

```yaml
- alert: ApiHigh5xxRatio
  expr: service:http_requests_5xx_per_requests:ratio_rate5m > 0.05
  for: 10m
  labels:
    severity: page
```

Nếu recording ratio không có series, alert không tự firing. Cần một rule độc lập về **Prometheus/rule evaluator/target mất dữ liệu**, không coi alert quiet là bằng chứng ứng dụng khỏe.

## 18. Khi nào ghi rate, khi nào ghi ratio?

| Precompute gì? | Ưu điểm | Bất lợi |
| --- | --- | --- |
| **Chỉ ratio** | Ít series, query dễ | Không tái tổng hợp tỷ lệ theo traffic, khó biết số requests |
| **Chỉ total/5xx rates** | Có thành phần để tổng hợp ở level khác và tính alert | Consumers phải chia khi dùng |
| **Cả rates và ratio** | Dễ dùng, chuẩn hóa contract | Thêm các series lưu trữ/evaluation |
| **Per-route rates** | Có thể điều tra route | Cardinality lớn hơn service-level |
| **Per-instance rates** | Tách replicas | Khi replica churn, nhiều series lịch sử |

Đừng lưu cả ratio ở 20 nhãn và tất cả các intermediate metrics nếu chỉ có một alert dùng service-level. **Chọn tầng nhỏ nhất đáp ứng nhu cầu nhiều consumers** và có ngân sách series rõ ràng.

### Không lấy trung bình ratios ở level cao hơn

Giả sử đã có:

```promql
service:http_requests_5xx_per_requests:ratio_rate5m
```

Muốn tính error ratio của toàn cluster:

```promql
# SAI khi traffic mỗi service khác nhau:
avg by (cluster) (service:http_requests_5xx_per_requests:ratio_rate5m)
```

Dùng các thành phần đã ghi:

```promql
sum by (cluster) (service:http_requests_5xx:rate5m)
/
sum by (cluster) (service:http_requests:rate5m)
```

**Bài học thiết kế recording:** ghi **các đại lượng có khả năng cộng** ở mức thích hợp nếu consumers cần roll-up; chỉ ghi ratio cuối cùng khi xác định không cần tái tổng hợp hoặc giữ đủ thành phần song song.

## 19. Histogram classic: ghi bucket rates, không ghi riêng p95 để roll-up

Một classic histogram latency thường tạo Counter `http_request_duration_seconds_bucket{le="..."}`, `_sum` và `_count`.

### Query p95 gốc

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

### Recording bucket rates

```yaml
groups:
  - name: api-latency-precompute
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (cluster, service, le) (
            rate(http_request_duration_seconds_bucket{job="api"}[5m])
          )
```

Sau đó Grafana dùng:

```promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds_bucket:rate5m
)
```

**Vì sao giữ label `le`?** `histogram_quantile` cho classic histogram cần dữ liệu buckets, và phép aggregate phải bảo toàn `le`. Nếu ghi `sum by(cluster,service)` trên `_bucket` rồi bỏ `le`, bạn đã gộp mọi buckets vào nhau và **không thể tính p95 hợp lệ**.

### Không average p95

```promql
# SAI cho p95 của toàn cluster:
avg by (cluster) (service:http_latency_p95:seconds)
```

P95 của nhiều services/instances không được tính bằng trung bình p95 từng thành phần. Nếu cần p95 toàn cluster, trước tiên `sum by (cluster,le)` các bucket rates, sau đó mới `histogram_quantile`. Số p95 của từng instance **không chứa đủ phân phối** để gộp lại.

## 20. Native histogram: có thể ghi histogram rate, cần xem loại sample

Với native histogram tên `http_request_duration_seconds`, có thể dùng:

```yaml
groups:
  - name: api-native-latency
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_request_duration_seconds{job="api"}[5m])
          )
```

Rồi tính:

```promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds:rate5m
)
```

Đây là kết quả **native histogram sample** sau `rate`/`sum`, không phải float Counter. Tùy version, schema bucket và sample type, engine có thể phát warnings hoặc bỏ series khi trộn float/histogram không tương thích. **Đối chiếu Prometheus version, native histogram support, query annotations và kích thước mỗi sample** trước khi quyết định.

### Chọn classic hay native?

| Tiêu chí | Classic histogram | Native histogram |
| --- | --- | --- |
| Series trước aggregate | Một series mỗi bucket/labelset | Thường một series cho histogram |
| Recording phổ biến | `sum by(...,le)(rate(_bucket[5m]))` | `sum by(...)(rate(native_metric[5m]))` |
| Tính p95 | `histogram_quantile` trên buckets có `le` | `histogram_quantile` trên histograms |
| Dung lượng | Nhiều float series, bucket sizes | Composite samples, bytes/sample cần đo |
| Tính tương thích | Phổ biến, dễ quan sát bucket | Phụ thuộc version/backends/tooling |

**Không nói “native histogram luôn rẻ hơn”**. Nó có thể giảm series cardinality nhưng mỗi sample có nhiều buckets và chi phí decode/storage khác. Cần benchmark actual workload.

## 21. Summary quantiles và average latency: chọn dữ liệu có thể tổng hợp

**Không nên record p99 per-instance rồi `avg` để tạo p99 toàn service.** Summary quantile được tính trên client, không thể gộp đúng như histogram bucket distributions.

Với Summary có `_sum` và `_count`, có thể precompute **tổng tốc độ duration** và **tổng tốc độ count**:

```yaml
groups:
  - name: api-latency-mean
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds_sum:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_request_duration_seconds_sum{job="api"}[5m])
          )

      - record: service:http_request_duration_seconds_count:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_request_duration_seconds_count{job="api"}[5m])
          )
```

Sau đó tính **mean latency**:

```promql
service:http_request_duration_seconds_sum:rate5m
/
service:http_request_duration_seconds_count:rate5m
```

Giá trị ra **seconds/request** khi observations được instrument đúng. Nếu count rate=0, có thể NaN/Inf; không ép về 0 ms. Tính mean theo tổng `sum`/`count` là đúng về trọng số, khác hoàn toàn trung bình các means per-instance.

## 22. Recording rule cho SLO: giữ mức dữ liệu phù hợp ngân sách lỗi

Giả sử SLO request-based `99,9%`, metric ghi **eligible** và **bad** requests rõ ràng. Với Counter `slo_requests_total{result="good|bad"}`:

```yaml
groups:
  - name: api-slo-components
    interval: 30s
    rules:
      - record: service:slo_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result=~"good|bad"}[5m])
          )

      - record: service:slo_requests_bad:rate5m
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result="bad"}[5m])
          )
```

Tính burn rate cho phép:

```promql
(
  service:slo_requests_bad:rate5m
  /
  service:slo_requests:rate5m
) / 0.001
```

**Đây là burn rate 5 phút**, không phải số phần trăm ngân sách lỗi đã tiêu của cả kỳ 30 ngày. Không lấy `avg_over_time(burn_rate_5m[30d])` làm “exact budget used”; với request-based SLO phải dựa trên **tổng bad và total counts của cùng kỳ**.

### Có nên ghi sẵn burn rate?

Nếu nhiều alerts SLO, Grafana và incident tooling dùng cùng burn windows, có thể ghi `service:slo_burn:rate5m`. Nhưng mỗi cửa sổ quan trọng **1h, 6h, 30m** có semantics riêng; không thay chúng bằng việc làm mịn một rate5m rồi gọi là rate1h chính xác.

**Tradeoff:** nhiều recording rules theo window tiết kiệm query nặng cho dashboards nhưng tăng evaluation load và storage. Chỉ chọn các cửa sổ thực sự dùng.

## 23. Khi nào không nên tạo recording rule?

### 23.1. Query rẻ và không lặp

```promql
up{job="prometheus"}
```

Một query trả vài samples, người dùng chạy hiếm khi, thường không đáng thêm một rule `record`.

### 23.2. Lọc theo giá trị người dùng nhập tùy ý

Query ad hoc `{tenant_id=...}` cho hàng nghìn tenant IDs không thể được thay bằng một metric đã aggregate mất nhãn tenant. Nếu ghi cho **mọi tenant**, series/cardinality có thể quá lớn và tăng nguy cơ lộ dữ liệu qua sharing.

### 23.3. Cần dữ liệu ngay lập tức

Với runbook debug deploy cần quan sát sample vừa scrape trong vài giây, recording interval 1m có thể khiến dashboard “chậm” hơn query raw.

### 23.4. Output không giảm cardinality

`rate(http_requests_total[5m])` trên 300.000 raw series vẫn có thể tạo xấp xỉ 300.000 derived series mỗi evaluation. Có thể còn tốn TSDB/WAL/remote write hơn việc query trực tiếp, nếu không có nhiều consumers.

### 23.5. Phép biến đổi làm mất khả năng tái tổng hợp

Ghi sẵn `p95` per-instance hay `ratio` per-service nhưng sau đó lại cần p95/ratio toàn cluster: dữ liệu record đã mất thông tin trọng số/phân phối.

### 23.6. Tính toán chỉ dùng cho một lần điều tra

Một truy vấn `topk(20, ...)` phục vụ điều tra incident có thể không đáng lưu vĩnh viễn, lại dễ đổi tập top 20 liên tục và tạo churn.

### 23.7. Thiếu quyền vận hành hoặc quá tải evaluator

Nếu Prometheus đang bỏ lỡ hàng loạt rule evaluations hoặc storage sắp đầy, thêm recording rule có thể làm tệ hơn. Ưu tiên sửa nguyên nhân trước.

**Tóm lại:** recording rule **không phải cache miễn phí**. Nó là một pipeline tính toán và ingest mới, có lịch chạy, owner và storage cost.

## 24. Rule groups: lịch chạy, thứ tự và dependencies

Recording rules được khai báo trong `groups`, với:

```yaml
groups:
  - name: api-raw-to-service
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api"}[5m])
          )
      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api",code=~"5.."}[5m])
          )
      - record: service:http_requests_5xx_per_requests:ratio_rate5m
        expr: |
          service:http_requests_5xx:rate5m
          /
          service:http_requests:rate5m
```

Theo Prometheus, **trong chế độ mặc định, các rules cùng một group chạy tuần tự và chia sẻ evaluation timestamp**. Vì vậy ratio ở cuối có thể đọc hai recording outputs đã tính trước. Trên phiên bản bật feature flag `--enable-feature=concurrent-rule-eval`, engine có thể chạy **những rules được xác định là độc lập** đồng thời, nhưng vẫn phải tôn trọng dependencies. Khi dùng tính năng này, cần xác minh hành vi và số concurrent evaluations theo phiên bản triển khai.

### Nếu đặt vào hai groups?

```text
Group A (mỗi 30s): tính service:requests và service:errors
Group B (mỗi 30s): tính ratio từ kết quả Group A
```

Giữa các groups **không mặc định được bảo đảm đồng bộ thứ tự**. Group B có thể chạy trước khi Group A ghi mẫu ở cùng slot, và đọc mẫu từ slot trước. Nếu cần dependency cùng evaluation time, ưu tiên **một group có thứ tự rõ ràng**, hoặc chấp nhận/định nghĩa độ trễ qua group và validate.

### Nhưng group quá lớn cũng có nhược điểm

Trong chế độ mặc định, các rules trong group chạy nối tiếp; một query nặng kéo dài có thể làm các rules phía sau trễ. Có thể chia các nhóm độc lập sang groups khác nhau để giảm coupling, nhưng phải cân bằng với dependency ordering. Feature flag concurrent rule evaluation có thể cải thiện latency của rules độc lập, đổi lại là **tăng tải query đồng thời**; không bật chỉ vì thấy group chậm mà chưa đo năng lực engine/TSDB.

## 25. Chọn `interval` và đo missed evaluations

Giả sử group chạy mỗi `30s`. Nếu một lượt đánh giá group kéo dài `45s`, lượt đánh giá lẽ ra chạy ở mốc 30s kế tiếp có thể bị **bỏ qua**. Theo tài liệu chính thức, các kỳ tiếp theo có thể tiếp tục bị lỡ cho tới khi evaluation đang chạy kết thúc/hết timeout, và dữ liệu recording output có thể có **gaps**.

### Các self-metrics nên giám sát

```promql
# Thời gian chạy gần nhất của rule group, đơn vị giây.
prometheus_rule_group_last_duration_seconds

# Interval nhóm, đơn vị giây.
prometheus_rule_group_interval_seconds

# Các kỳ bị bỏ lỡ (Counter), dùng increase.
increase(prometheus_rule_group_iterations_missed_total[15m])

# Rule evaluations lỗi.
increase(prometheus_rule_evaluation_failures_total[15m])
```

Tên/labels self-metrics cần được xác nhận theo **Prometheus version/mode** và có thể khác trên ruler implementations khác. Nếu query rỗng, không suy rằng “0 lỗi”.

### Mốc cảnh báo gợi ý

| Tín hiệu | Ý nghĩa | Cần làm |
| --- | --- | --- |
| Duration tiến gần interval | Rule group gần quá tải | Xem expensive rule, series count, sample reads |
| Missed evaluations tăng | Kỳ chạy bị bỏ, output có thể gap | Giảm chi phí rule hoặc tăng interval nếu SLO cho phép |
| Failures tăng | Một số rule query/append không thành công | Xem UI Rules/logs, expression, TSDB errors |
| Recorded series đột nhiên biến mất | Rule không tạo output | Kiểm tra source data, label changes, evaluation health |
| Rule output quá nhiều series | Cardinality bị mở rộng | Kiểm tra `limit` và nhãn đầu ra |

**Không tự đổi interval từ 30s thành 5m chỉ để giấu missed evaluations**: phải đánh giá tác động tới độ tươi dữ liệu, dashboard và alerts.

## 26. `limit` của group: chặn nổ số series, không phải pagination

Prometheus có tùy chọn `limit` ở mức group:

```yaml
groups:
  - name: service-slo-rates
    interval: 30s
    limit: 1000
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (cluster, service) (rate(http_requests_total{job="api"}[5m]))
```

`limit: 1000` là mức giới hạn **số series do một recording rule tạo** trong group. Nếu một rule vượt giới hạn, theo tài liệu Prometheus **toàn bộ output của rule đó bị bỏ** và evaluation ghi nhận lỗi — **không phải giữ 1.000 series đầu**.

### Vì sao cần hiểu hành vi?

Một rule `sum by(cluster,service,user_id)` có thể tạo hàng triệu series khi labels bùng nổ. `limit` không chữa thiết kế high-cardinality, và khi vượt limit nó có thể làm **mọi metric output của rule biến mất** tại kỳ đó. Alert dùng metric này cũng có thể lặng đi.

**Quy trình:** kiểm tra cardinality projected, dùng alert về rule failure/output count, rồi chọn limit phù hợp như một **hàng rào cuối**, không làm chiến lược performance chính.

## 27. `query_offset` khi nguồn metric đến trễ

Trên hệ thống scrape/remote ingestion có delay, đánh giá ngay tại `now` có thể thiếu sample mới nhất. Một phiên bản Prometheus hỗ trợ:

```yaml
groups:
  - name: delayed-metrics
    interval: 30s
    query_offset: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api"}[5m])
          )
```

`query_offset: 1m` dời mốc đánh giá về quá khứ để dữ liệu có thời gian đến đủ, có thể hữu ích cho receiver/remote-write path có latency. Nó **đánh đổi freshness lấy completeness**, không làm tăng tốc query miễn phí.

### Ba câu hỏi phải trả lời trước khi dùng

1. Nguồn chậm đều khoảng một phút hay chỉ có đợt lỗi bất thường? Nếu do ingest failure, thêm offset có thể chỉ che lỗi.
2. Dashboards/alerts có chấp nhận kết quả bị trễ theo offset không?
3. Các groups phụ thuộc có dùng offset nhất quán, tránh so các mốc không đồng bộ không?

**Không áp query_offset mặc định cho tất cả alerts cần phản ứng tức thời.** Hãy đo ingest lag thật trước.

## 28. Một rule sai nhãn có thể gây collision hoặc rò rỉ phạm vi

Giả sử input:

```text
http_requests_total{cluster="prod-hcm",service="orders",tenant="a",instance="x"}
http_requests_total{cluster="prod-hcm",service="orders",tenant="b",instance="y"}
```

Nếu rule:

```promql
sum by (cluster, service) (rate(http_requests_total[5m]))
```

thì tenant A và B **bị trộn vào cùng metric**. Nếu dashboards đa tenant có policy phân quyền theo label `tenant`, recording output không còn phù hợp để truy vấn chia tenant.

### Thiết kế theo tenancy

```promql
sum by (cluster, tenant, service) (
  rate(http_requests_total[5m])
)
```

thường phù hợp hơn cho metrics cần giữ tenant isolation, nhưng số output series sẽ nhiều hơn.

### Group labels và rule labels ghi đè

```yaml
groups:
  - name: tenant-api-rates
    labels:
      team: observability
    rules:
      - record: tenant_service:http_requests:rate5m
        expr: |
          sum by (cluster, tenant, service) (
            rate(http_requests_total[5m])
          )
        labels:
          team: api
```

Rule-level `team: api` có thể ghi đè `team` chung ở group. Không ghi đè `tenant`/`service` bằng một chuỗi hằng nếu điều đó khiến hai series khác nhau trở thành **cùng labelset output**. Ghi đè nhãn định danh có thể gây lỗi append hoặc sai bộ nhớ dữ liệu.

### External labels

Các `external_labels` của Prometheus không đương nhiên đã nằm trong **samples nội bộ** khi chạy PromQL local. Nếu muốn `sum by(cluster)` và label `cluster` chỉ có trên external labels dành cho remote write/Alertmanager, phải thiết kế gắn nhãn tại ingest hoặc xử lý theo mô hình cluster. Đừng dựa vào một nhãn không có thật ở output.

## 29. HA và remote write: precompute có thể bị nhân đôi

Trong HA thường có hai Prometheus replicas cùng scrape và cùng đánh giá recording rules:

```text
Prometheus A -> service:http_requests:rate5m{cluster="prod"} -> remote storage
Prometheus B -> service:http_requests:rate5m{cluster="prod"} -> remote storage
```

Nếu remote backend không có dedup đúng, số samples/series có thể **nhân đôi** hoặc xung đột tùy labels và timestamp. Nếu gắn `replica` khác nhau, remote backend sẽ có hai series distinct trừ khi query-side dedup có hỗ trợ.

### Vấn đề đặc biệt với recording output

- Một rule trên hai replicas có thể đánh giá **khác một chút** do scrape timing.
- Local Grafana có thể chỉ nhìn một replica, nhưng global dashboard query backend đã nhận hai.
- Rule output mới cũng có thể được đưa vào **remote_write** như các metrics khác; nó có chi phí ingest/retention ở backend.
- Nếu cùng metric được ghi tại **Prometheus và Mimir ruler**, có nguy cơ tạo hai phiên bản trùng name/labels/timestamps.

**Quyết định owner rõ ràng:** recording rule chạy ở local Prometheus hay ở remote ruler? Mỗi nơi có khác biệt về dữ liệu sẵn có, latency và khả năng HA. Không ghi cùng semantic ở nhiều evaluators khi chưa thiết kế dedup và prefix/labels.

## 30. Recording rules không thay thế sửa query plan

Trước khi tạo một rule vĩnh viễn, thử tối ưu PromQL:

1. **Lọc sớm theo nhãn phù hợp**: `{job="api",cluster="prod-hcm"}` thay vì quét mọi jobs.
2. **Giữ cửa sổ đủ cho sampling**: `rate(...[5m])` thay vì `[1h]` khi chỉ cần tín hiệu nhanh.
3. **Bỏ regex không cần thiết** và xác nhận regex có tính chọn lọc.
4. **Aggregate đúng cấp**: tránh giữ `instance/request_id` nếu không cần.
5. **Giảm cardinality từ instrumentation**: label route template thay vì raw path ID, giới hạn bucket/label combinations.
6. **Tăng `step`** cho đồ thị dài nếu không cần dữ liệu quá dày.
7. **Dùng `stats=all`/query log** để xác minh tối ưu đã cải thiện.
8. **Hạn chế max-series/max-samples** ở môi trường hỗ trợ để bảo vệ server, không xem limit là công cụ tăng tốc tự động.

### Ví dụ cùng ý nghĩa, khác cardinality

```promql
# Đọc mọi series trên toàn cụm
sum(rate(http_requests_total[5m]))

# Chỉ service và cluster quan tâm
sum(
  rate(http_requests_total{job="api",cluster="prod-hcm",service="orders"}[5m])
)
```

Hai query **không cùng phạm vi**, vì vậy chỉ so latency sau khi bảo đảm truy vấn tối ưu đáp ứng đúng câu hỏi nghiệp vụ. Không đổi yêu cầu từ “toàn cụm” sang “một service” chỉ để benchmark đẹp.

## 31. Validate rule file trước khi triển khai

Một recording rule production cần ít nhất:

```bash
# Kiểm tra cú pháp rules file.
promtool check rules ./api-rates.rules.yml

# Kiểm tra cấu hình Prometheus có tham chiếu rule_files đúng.
promtool check config ./prometheus.yml
```

Trong `prometheus.yml` (đoạn minh họa):

```yaml
global:
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/api-rates.rules.yml
```

**Hai path không nhất thiết giống nhau:** `./api-rates.rules.yml` ở máy kiểm thử và `/etc/prometheus/rules/...` trong Pod/container phải được đồng bộ qua deployment/mount. Nếu chưa deploy file vào đúng path, API Rules không thể thấy rule.

### `promtool check rules` kiểm tra được gì?

- YAML schema và PromQL expression parse.
- Một số lỗi tên record/invalid input arguments.
- Nhưng **không chứng minh dữ liệu đầu vào tồn tại**, labelsets đúng, cost thấp, hoặc output bằng kết quả truy vấn kỳ vọng trên production.

Vì vậy cần **unit test semantic**, staging và A/B query sau triển khai.

## 32. Unit test một recording rule bằng `promtool test rules`

Giả sử dùng file `api-rates.rules.yml` của mục 10. Tạo test fixture trong **thư mục lab của ứng dụng** (bài này không tự tạo file ngoài hai tệp được giao):

```yaml
# api-rates.test.yml
rule_files:
  - api-rates.rules.yml

evaluation_interval: 1m
fuzzy_compare: true

tests:
  - name: service-rate-and-5xx-ratio
    interval: 1m
    input_series:
      # Replica A: 60 successful requests/phút.
      - series: 'http_requests_total{job="api",cluster="prod",service="orders",instance="a",code="200"}'
        values: '0+60x10'
      # Replica A: 6 bad requests/phút.
      - series: 'http_requests_total{job="api",cluster="prod",service="orders",instance="a",code="500"}'
        values: '0+6x10'
      # Replica B: 30 successful requests/phút.
      - series: 'http_requests_total{job="api",cluster="prod",service="orders",instance="b",code="200"}'
        values: '0+30x10'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m'
        eval_time: 6m
        exp_samples:
          - labels: 'service:http_requests:rate5m{cluster="prod",service="orders"}'
            value: 1.6

      - expr: 'service:http_requests_5xx:rate5m'
        eval_time: 6m
        exp_samples:
          - labels: 'service:http_requests_5xx:rate5m{cluster="prod",service="orders"}'
            value: 0.1

      - expr: 'service:http_requests_5xx_per_requests:ratio_rate5m'
        eval_time: 6m
        exp_samples:
          - labels: 'service:http_requests_5xx_per_requests:ratio_rate5m{cluster="prod",service="orders"}'
            value: 0.0625
```

Các samples ở fixture tăng mỗi **1 phút**:

```text
Requests A-good: 60/min  = 1.0 request/s
Requests A-bad:   6/min  = 0.1 request/s
Requests B-good: 30/min  = 0.5 request/s
Total = 1.0 + 0.1 + 0.5 = 1.6 requests/s
Bad   = 0.1 requests/s
Ratio = 0.1 / 1.6 = 0.0625 = 6,25%
```

Chạy trong thư mục lab có cả rules và test file:

```bash
promtool check rules api-rates.rules.yml
promtool test rules api-rates.test.yml
```

**Điểm QA:** Unit test chứng minh công thức, tên output và nhãn ở một tình huống có dữ liệu giả. Nó chưa benchmark runtime cost, concurrency hoặc ingestion lag. Các case thực tế nên thêm tests Counter reset, zero traffic, missing numerator, missing target, hai clusters và sudden traffic spike.

### Kiểm tra khi thay group interval

Trong `api-rates.rules.yml` minh họa có group interval `30s`, nhưng dữ liệu test được phát mỗi 1 phút. Prometheus có thể đánh giá ở các slot trung gian; tại `eval_time=6m` nguồn đã có các samples phù hợp trong cửa sổ 5 phút. Không viết unit test rồi ngầm giả định rule chỉ chạy ở các thời điểm input samples xuất hiện.

## 33. Benchmark A/B trước khi thay dashboards

### A. Baseline raw

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

### B. Query recorded

```promql
service:http_requests:rate5m
```

Kiểm tra qua Prometheus HTTP API ở **cùng evaluation timestamp** được chọn phù hợp với kỳ recording:

```bash
# Đổi time=... sang một mốc mà rule đã ghi sample và raw data còn retained.
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (cluster,service) (rate(http_requests_total{job="api"}[5m]))' \
  --data-urlencode 'time=2026-12-06T00:00:00Z' \
  --data-urlencode 'stats=all'

curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=service:http_requests:rate5m' \
  --data-urlencode 'time=2026-12-06T00:00:00Z' \
  --data-urlencode 'stats=all'
```

**Mốc trên chỉ là ví dụ**, không đảm bảo dữ liệu lab/production có sample vào lúc ấy. Cần dùng thời điểm thực mà recording rule đã chạy, và so cùng labelsets/output types. Chênh lệch do scrape đến sau, evaluation slot hoặc rule offset có thể hợp lý.

### Ghi tối thiểu năm nhóm số liệu

| Chỉ tiêu | Trước | Sau | Tiêu chí đọc |
| --- | --- | --- | --- |
| Query response p50/p95 | Đo | Đo | Có giảm latency cho caller? |
| Samples read / query | Đo | Đo | Có giảm evaluator input? |
| Số series trả về | Đo | Đo | Có giữ đúng scope/labels? |
| Rule group eval duration + missed | Chưa có | Đo | Precompute có gây quá tải không? |
| TSDB head series/WAL/disk | Baseline | Đo sau đủ chu kỳ | Chi phí storage mới thế nào? |

### Đừng chỉ kiểm tra một mốc

Chọn nhiều thời điểm: bình thường, peak traffic, deploy/reset Counter, idle/no-traffic và network/scrape gaps. Làm warm-up cả hai đường, tránh so raw query lạnh với recorded query nóng rồi kết luận quá mức.

## 34. Đối chiếu semantic output thay vì chỉ latency

Tại một mốc thích hợp, có thể chạy:

```promql
abs(
  sum by (cluster, service) (
    rate(http_requests_total{job="api"}[5m])
  )
  -
  service:http_requests:rate5m
)
```

Kết quả là **độ lệch tuyệt đối** tại thời điểm query, nếu hai vectors match cùng `cluster/service`. Nó có thể khác 0 do rule output vừa bị trễ so với raw evaluation timestamp.

### Khi nào sai lệch là đáng báo động?

- Dịch vụ chỉ có ở raw mà mất khỏi recorded.
- Recording có nhãn sai, gộp nhầm tenant hoặc cluster.
- Result recorded bằng 0 khi raw vẫn cao do lỗi source/counter handling.
- Sai lệch kéo dài qua nhiều interval, không chỉ một spike.
- Raw ratio và recorded ratio khác vượt dung sai trên workload ổn định.

### Đừng chia cho zero vô ý

```promql
# Chỉ áp dụng nơi raw rate > 0 để có tương đối %.
(
  abs(
    sum by (cluster,service) (rate(http_requests_total{job="api"}[5m]))
    - service:http_requests:rate5m
  )
  /
  sum by (cluster,service) (rate(http_requests_total{job="api"}[5m]))
)
and on (cluster, service)
(
  sum by (cluster,service) (rate(http_requests_total{job="api"}[5m])) > 0
)
```

Không dùng sai lệch tương đối làm tín hiệu duy nhất khi traffic rất thấp. Khi denominator tiến sát 0, một khác biệt nhỏ tuyệt đối có thể thành phần trăm rất lớn. So đồng thời **số request, độ lệch tuyệt đối, thời gian và label coverage**.

## 35. Triển khai theo các bước có khả năng rollback

```mermaid
flowchart TD
    A["Inventory query lặp và cost baseline"] --> B["Thiết kế contract: output labels, unit, window"]
    B --> C["promtool check rules + unit tests"]
    C --> D["Deploy rule trên staging / canary"]
    D --> E["Đọc rule health và đo TSDB/cardinality"]
    E --> F["So raw và recorded nhiều mốc + scenarios"]
    F --> G{"Semantic và cost đạt tiêu chí?"}
    G -->|Không| H["Rollback rule/consumers theo source-of-truth"]
    G -->|Có| I["Chuyển dần Grafana/alerts sang metric record"]
    I --> J["Monitor freshness/evaluation + ghi owner"]
```

### Bước 1 — Thiết kế trước khi code

Ghi: expression nguồn, consumers, expected labels, units, ngưỡng lỗi, max output series, group interval, Prometheus instance owner.

### Bước 2 — Kiểm thử tĩnh và semantic

Chạy `promtool check rules`, `promtool test rules`, không chỉ kiểm YAML parse. Test Counter reset và label aggregation đúng.

### Bước 3 — Staging/canary

Triển khai nơi không tác động tới paging production; đo query cost, rule group duration và TSDB output.

### Bước 4 — Load/reload có kiểm soát

Rule file được tham chiếu qua `rule_files`. Reload bằng **SIGHUP** hoặc HTTP `POST /-/reload` khi `--web.enable-lifecycle` được bật và đường quản trị có quyền. Không bật lifecycle chỉ vì muốn làm lab; không thực hiện reload trên production nếu chưa được ủy quyền.

### Bước 5 — Chuyển consumers từng phần

Chuyển một panel, so kết quả; sau đó nhóm panels; sau cùng cân nhắc alerts. Alert liên quan availability/SLO cần QA kỹ về độ trễ và missing data.

### Bước 6 — Duy trì runbook và rollback

Nếu rule lỗi, có thể tạm chuyển consumers về raw query; tuy nhiên nếu raw query cực nặng, fallback có thể **đẩy Prometheus quá tải**. Thiết kế rollback có giới hạn concurrency, step/time range và ưu tiên consumers critical.

## 36. Theo dõi rule ở Prometheus UI và API

### Kiểm tra định nghĩa và trạng thái

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
```

Ở Prometheus UI, xem **Status → Rules**: rule group, last evaluation, health/errors, duration, output. Cấu trúc field API cụ thể thay đổi theo phiên bản, nên client phải kiểm tra schema.

### Kiểm tra metric đầu ra

```promql
service:http_requests:rate5m

count by (cluster) (service:http_requests:rate5m)

time() - timestamp(service:http_requests:rate5m)
```

Khi `count by (cluster)` tăng từ 10 lên 10.000 series sau một deploy, có thể do service/tenant labels bất thường hoặc group aggregation thay đổi. Đừng mặc định tất cả output mới đều cần giữ.

### Monitor rule evaluator từ bên ngoài nếu có thể

Nếu chính Prometheus đang down, **self-monitoring rules không tự đánh giá tiếp**. Với alerts quan trọng, thiết kế HA/meta-monitoring độc lập để phát hiện mất evaluator, không chỉ chờ recording output stale trong cùng server đã chết.

## 37. Những vấn đề performance sau khi thêm rule

| Dấu hiệu | Nguyên nhân có thể | Cách chẩn đoán |
| --- | --- | --- |
| Dashboard nhanh hơn, nhưng Prometheus CPU tăng | Eval chạy quá thường xuyên hoặc thêm quá nhiều rules | Compare query traffic và rule eval durations |
| Rule eval duration vượt interval | Expr quét quá nhiều series/complex subqueries | `stats=all`, nhóm rule, missed iterations |
| TSDB head series tăng mạnh | Derived series gần bằng input, giữ nhiều labels | `count(recorded_metric)`, label cardinality |
| WAL/disk tăng sau rollout | Ghi hàng nghìn derived series mỗi interval | Head/WAL storage/ingest metrics |
| Cùng một metric có labels lạ | Group labels ghi đè hoặc `without` giữ label mới | Inspect output labelset |
| Alert SLO im lặng | Recorded ratio rỗng/NaN hoặc rules fail | Test numerator, denominator, rule health |
| Error ratio sai khi roll-up | `avg(ratio)` thay vì tổng bad/tổng requests | So với raw truth |
| P95 toàn cluster sai | Đã average các p95 hoặc bỏ `le` | Ghi bucket rates/histogram đúng |
| Dashboard không có dữ liệu lịch sử | Rule mới tạo không có backfill | Đổi panel theo mốc triển khai hoặc có kế hoạch backfill |
| Dữ liệu recorded chậm 1–2 phút | Interval/offset hoặc eval delay | Timestamp, group schedule, source lag |
| Rule output biến mất do `limit` | Số series vượt limit, rule discarded output | Rules API, evaluation failures, cardinality |
| Alerts báo trùng do HA | Hai recording evaluators/Alertmanagers không dedup | External labels, recording owner và route |
| Rule tồn tại trong Grafana nhưng Prometheus không có | Có thể là Grafana-managed rule, không phải Prometheus recording rule | Kiểm tra rule type/source-of-truth |

### Không đánh đồng Grafana-managed và Prometheus recording

Grafana có thể dùng metric recording do Prometheus tạo; nó cũng có hệ thống alerting/recording riêng ở một số phiên bản. Với bài này, **owner là Prometheus rule manager và output là Prometheus TSDB time series**. Không giả định bật Grafana tự làm Prometheus `rule_files` chạy.

## 38. Tình huống chọn rule: service overview và route drill-down

Một đội có:

```text
10 services × 20 instances × 50 routes × 5 methods × 6 codes
= 300.000 raw Counter labelsets (giả định tối đa)

6 Grafana dashboards, mỗi dashboard có 8 panels
=> 48 panels có thể cùng cần total requests/s và 5xx ratio

Refresh mỗi 30s
=> tối đa 96 panel requests/phút cho nhóm 48 panels đó
   (chưa tính time-range queries, retries và alerts)
```

### Phương án A: record tất cả 300.000 series `rate5m`

Ưu điểm: giữ toàn bộ dimensions để drill down. Nhược điểm: mỗi evaluation có thể ghi ~300.000 derived samples; tăng WAL/TSDB, retention, CPU dù không ai xem dashboard. **Thường không phù hợp** nếu số consumers chỉ cần tổng theo service.

### Phương án B: record service-level total + 5xx numerator

```text
10 series total rate
10 series 5xx rate (nếu nguồn có series tương ứng)
= khoảng 20 derived series cho một cluster trong kịch bản
```

Ưu điểm: phù hợp overview/SLO, rất ít series; dashboards đọc nhanh. Nhược điểm: không còn route/instance trong output.

### Phương án C: thêm per-route rates chỉ khi cần

```text
10 services × 50 routes = 500 series cho một phép tính per-route
```

Phù hợp nếu nhiều drill-down panels thực sự lặp same expression. Với việc thỉnh thoảng điều tra một route, query trực tiếp theo `route` có thể rẻ hơn duy trì 500 series mỗi 30s.

### Lựa chọn dựa trên bằng chứng

Ưu tiên **B**, benchmark. Nếu route-level dashboards thật sự gây cost, cân nhắc **C**. Không chọn **A** chỉ vì muốn mọi truy vấn đều có bản tính sẵn. **Đây là hướng lựa chọn theo giả định**, không phải kết luận tuyệt đối cho mọi Prometheus.

## 39. Bài tập thực hành và đáp án

### Bài 1 — Tại sao recording rule có thể tăng tốc dashboard?

**Đề:** Năm panel đều dùng cùng biểu thức aggregate qua nhiều Counter series.

**Đáp án:** Rule định kỳ ghi kết quả đã tính sẵn thành time series mới. Panels query output gọn hơn thay vì tính `rate/sum` lặp lại. Nhưng rule vẫn có evaluation/storage cost.

### Bài 2 — Query một lần mỗi tháng

**Đề:** Một query mất 200ms, dùng mỗi tháng một lần. Có nên tạo rule 30s?

**Đáp án:** Thường không; rule đánh giá ~2.880 lần/ngày dù không có consumers. Dùng query trực tiếp hoặc điều tra theo nhu cầu.

### Bài 3 — `rate` và `sum`

**Đề:** Vì sao `sum(rate(counter[5m]))` an toàn hơn “sum Counter rồi rate”?

**Đáp án:** `rate` cần xem resets riêng từng Counter instance, sau đó mới cộng. Gộp trước có thể làm mất thông tin reset.

### Bài 4 — Cardinality của ví dụ

**Đề:** 10 services, 20 replicas, 50 routes, 5 methods, 6 codes. Số tổ hợp tối đa?

**Đáp án:** `10×20×50×5×6=300000` series nếu mọi tổ hợp xuất hiện.

### Bài 5 — Recording service-level tạo bao nhiêu series?

**Đề:** Cùng ví dụ, aggregate theo `cluster,service`, một cluster.

**Đáp án:** Tối đa khoảng **10 derived series cho mỗi recording metric**, nếu cả 10 services có dữ liệu/đủ samples.

### Bài 6 — Lọc route sau khi gộp?

**Đề:** Output chỉ có `cluster,service`. Có thể query `{route="/orders"}` không?

**Đáp án:** Không; route đã bị bỏ khỏi output. Cần giữ `route` ở tầng recording khác hoặc query raw.

### Bài 7 — Tỷ lệ lỗi đúng

**Đề:** Replica A có 1/100 lỗi, replica B có 2/10 lỗi. Tỷ lệ service?

**Đáp án:** `(1+2)/(100+10)=3/110≈2.727%`, không phải `(1%+20%)/2`.

### Bài 8 — Rate/s và giá trị Counter

**Đề:** `service:http_requests:rate5m = 120`. Có nghĩa 120 requests trong 5 phút?

**Đáp án:** Không. Đơn vị là **requests/giây trung bình** theo cửa sổ 5 phút. Muốn count 5 phút có thể dùng `increase` trên Counter nguồn (có extrapolation), không nhân mù ở mọi điều kiện.

### Bài 9 — Vì sao không `rate(recording_rate[5m])`?

**Đáp án:** Recording rate là **gauge-like result**, không phải Counter luôn tăng. `rate` trên nó không mang ngữ nghĩa requests/s đúng và có thể trả âm/spikes khi traffic giảm.

### Bài 10 — Hai groups phụ thuộc

**Đề:** Group A ghi numerator/denominator; group B đọc và chia, cùng interval.

**Đáp án:** Không được bảo đảm cùng thứ tự evaluation giữa groups. Nếu cần dependency cùng slot, xếp tuần tự trong một group hoặc kiểm soát độ trễ/offset rõ ràng.

### Bài 11 — Evaluation interval 5s, rule duration 8s

**Đáp án:** Group có thể bỏ lỡ các kỳ đánh giá, tạo gaps. Cần đo missed iterations và tối ưu/giãn interval theo freshness yêu cầu.

### Bài 12 — Histogram classic

**Đề:** Muốn record buckets để Grafana tính p95. Cần giữ label nào?

**Đáp án:** **`le`** cùng các dimensions muốn giữ, ví dụ `sum by(cluster,service,le)(rate(_bucket[5m]))`. Không lấy trung bình các p95.

### Bài 13 — Native histogram

**Đề:** Có thể dùng `sum(rate(native_histogram[5m]))` và record kết quả?

**Đáp án:** Có trên phiên bản hỗ trợ, với compatible histogram samples. Phải kiểm tra query warnings, type và storage cost; nó không trở thành một float chỉ vì được ghi bằng recording rule.

### Bài 14 — Query now khác recorded

**Đề:** Rule vừa ghi lúc 12:00:00, dashboard query lúc 12:00:20.

**Đáp án:** Output có thể phản ánh dữ liệu tính ở 12:00:00, nên lệch so với raw query lúc 12:00:20. Cần so tại mốc evaluation tương đương.

### Bài 15 — `limit: 1000`

**Đề:** Rule tạo 1.200 series.

**Đáp án:** Prometheus có thể loại **toàn bộ output của rule** và ghi lỗi evaluation, không giữ 1.000 series đầu như pagination.

### Bài 16 — No Data numerator

**Đề:** Denominator có series, numerator `5xx` vắng mặt. Ratio rỗng.

**Đáp án:** Có thể Counter bad chưa được pre-initialize hoặc metric bị mất. Không mặc định tỷ lệ lỗi 0; xác minh instrumentation và monitor missing data trước khi cân nhắc zero fallback.

### Bài 17 — SLO burn rate

**Đề:** SLO 99,9%, bad ratio 0,6% trong 5m. Burn rate?

**Đáp án:** `0.006/0.001=6×`. Không có nghĩa đã dùng 6% error budget của cả kỳ.

### Bài 18 — Prometheus HA

**Đề:** Hai Prometheus replicas cùng record và remote write một metric.

**Đáp án:** Cần xem labels/dedup và backend query semantics. Có thể tạo hai series/duplicate output hoặc conflicts; phải xác định owner/evaluator và HA strategy.

### Bài 19 — Unit test tính rate

**Đề:** A-good=60/min, A-bad=6/min, B-good=30/min, cùng service. Tính total, bad và ratio.

**Đáp án:** Total `1.6 req/s`, bad `0.1 req/s`, ratio `0.0625=6.25%`.

### Bài 20 — Đánh giá ROI

**Đề:** Recording giảm p95 query latency nhưng làm TSDB cardinality tăng gấp đôi, missed evaluation tăng.

**Đáp án:** Chưa được coi là thành công. Cần xem số consumers hưởng lợi, tái thiết kế labels/interval, đánh giá TSDB & alert reliability; có thể rollback.

## 40. Checklist trước khi chọn recording rule

1. Query candidate có được gọi **lặp lại**, không chỉ ad hoc?
2. Đã có **số đo latency/samples read** baseline, không chỉ đoán theo độ dài biểu thức?
3. Đã xác định consumers: panels, alerts, API, SLO?
4. Đã thử tối ưu query raw trước khi tạo materialized metric?
5. Có giảm đáng kể series/aggregation work hay output gần bằng raw?
6. Đã ghi rõ đơn vị output (requests/s, seconds, ratio 0–1, bytes...)?
7. Tên metric thể hiện level, nguồn và operations theo convention?
8. Nhãn `cluster,service,tenant,route` được giữ/bỏ theo **contract có chủ đích**?
9. Có nguy cơ gộp dữ liệu sai giữa jobs, clusters hoặc tenants?
10. Counter được `rate` **trước** `sum` để xử lý resets?
11. Ratio được tổng numerator/denominator rồi chia, không `avg(ratios)`?
12. Nếu cần roll-up, có giữ các thành phần có thể cộng thay vì chỉ ratio?
13. Classic histogram có giữ `le` và dùng bucket rates, không average p95?
14. Native histogram có được hỗ trợ bởi Prometheus/backend/clients, có kiểm tra warnings?
15. Summary quantile có được xử lý đúng giới hạn aggregation?
16. Không nhầm `[5m]` với recording evaluation `interval` và dashboard step?
17. Freshness requirement có chấp nhận latency của rule evaluation?
18. Có phân biệt output timestamp mới với **nguồn raw có thật sự mới**?
19. Đã kiểm tra No Data, zero traffic và numerator missing?
20. Không tạo zero fallback che exporter/scrape/relabel failure?
21. Dependencies giữa rules có được đặt đúng thứ tự cùng group?
22. Group duration có thấp hơn interval trong tải peak?
23. Có theo dõi `prometheus_rule_group_iterations_missed_total` và evaluation failures?
24. `limit` có phù hợp, hiểu rằng vượt limit có thể discard toàn bộ output?
25. `query_offset` chỉ dùng khi có căn cứ ingest lag và chấp nhận delay?
26. Không gây duplicate series/HA write trong local/remote ruler?
27. Có đo chi phí TSDB series/WAL/blocks/remote write sau rollout?
28. Có tính rõ hậu quả nếu recording output chỉ có **lịch sử từ ngày tạo rule**?
29. Đã chạy `promtool check rules` và `promtool test rules`?
30. Unit tests có Counter reset, label scopes, traffic 0, gaps và type correctness?
31. Đã benchmark cùng query/time range/step/warmth và so labels?
32. Có A/B so **giá trị** raw và recorded, không chỉ so tốc độ?
33. Có triển khai canary trước khi chuyển alerts production?
34. Đã kiểm tra alert notifications khi output rule bị rỗng hoặc evaluator down?
35. Có owner, source-of-truth, review, rollback và change record?
36. Nếu bỏ recording rule, có biết những consumers nào đang dùng metric?
37. Có tránh để Grafana và Prometheus cùng là nguồn quản lý một rule không rõ owner?
38. Đã kiểm tra query stats/feature flag theo đúng **Prometheus version**?
39. Có dashboard meta-monitoring ở **ngoài** Prometheus trọng yếu?
40. Đã xác minh **lợi ích ròng** sau khi tính cả evaluation, storage, freshness và độ tin cậy?

## 41. Tổng kết: chọn recording rule theo lợi ích ròng

Một recording rule là **phép tính được chạy theo lịch và lưu như metric mới**. Nó đặc biệt hữu ích khi nhiều Grafana dashboards hoặc alerts lặp cùng một PromQL tốn kém trên nhiều time series. Tuy nhiên, chi phí không biến mất: Prometheus chuyển nó sang **đánh giá định kỳ và ghi thêm samples vào TSDB**.

Khi chọn, ưu tiên biểu thức có tần suất dùng lại cao, input cardinality lớn nhưng output nhỏ, unit/labels rõ ràng và chấp nhận được **độ trễ một evaluation interval**. Giữ đúng ngữ nghĩa **`rate` trước `sum`**, **tổng numerator/denominator trước chia**, **giữ histogram buckets/native histograms để tính quantile**, và **không gộp mất tenancy hoặc chiều điều tra quan trọng**.

Kết quả triển khai phải được đo bằng **trước–sau**: query latency, samples read, rule duration, missed evaluations, TSDB overhead, data completeness và correctness. Chỉ khi các chỉ số này đạt cùng lúc, recording rule mới thực sự là giải pháp hiệu năng có giá trị thay vì một nguồn chi phí ẩn.

### Tài liệu tham khảo chính thức

- [Prometheus — Defining recording rules: group, interval, record, expr, limit, query_offset và missed evaluations](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Best practices: recording rule naming and aggregation](https://prometheus.io/docs/practices/rules/)
- [Prometheus — Query functions: rate, increase, histogram_quantile, histogram_sum/count](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Native histogram specifications](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus — Querying basics: evaluation time, staleness, subqueries](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Operators: by/without aggregations and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — HTTP API: instant/range query and stats=all](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus — Promtool commands and flags](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — TSDB storage, retention and recording output cost](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Configuration and rule_files](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Feature flags: concurrent rule evaluation](https://prometheus.io/docs/prometheus/latest/feature_flags/)
- [Prometheus — Management API and lifecycle reload](https://prometheus.io/docs/prometheus/latest/management_api/)
