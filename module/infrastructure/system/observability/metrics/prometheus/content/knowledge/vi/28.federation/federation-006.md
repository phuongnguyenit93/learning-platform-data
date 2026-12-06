# Chọn recording rule đầu ra nhằm giảm dữ liệu kéo lên tầng trên

Một hệ giám sát có 20 Prometheus Server tại các cụm ứng dụng. Mỗi máy lưu hàng trăm nghìn time series để người trực ca điều tra tới từng Pod, HTTP route hoặc status code. Nhóm vận hành muốn có thêm một Prometheus **tầng trên** để hiển thị lưu lượng, tỷ lệ lỗi và độ trễ của từng dịch vụ trên tất cả cụm. Cách đơn giản nhưng nguy hiểm là cấu hình tầng trên scrape `/federate` bằng selector quá rộng, kéo gần như toàn bộ metrics thô của tầng dưới: tăng lưu lượng mạng, cardinality, RAM, TSDB storage và thời gian truy vấn mà không mang lại giá trị tương xứng.

Thay vào đó, Prometheus tầng dưới có thể **tính trước recording rules ở mức service/namespace/cluster**, rồi tầng trên chỉ chọn **các time series đã tổng hợp**. Ví dụ, từ hàng nghìn series `http_requests_total` theo `pod`, `instance`, `route`, `method` và `code`, tầng dưới tạo một tập nhỏ các series `service:http_requests:rate5m` còn giữ những nhãn cần cho SLO. Tầng trên chỉ scrape nhóm recording rule này.

Đây là mục tiêu của bài thuộc chương **Federation** trong module `OBSERVABILITY_METRICS_PROMETHEUS`: xây dựng Prometheus từ mô hình chuỗi thời gian và scrape/discovery/relabeling tới PromQL, recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality. Bài tập trung vào câu hỏi trực tiếp **“Chọn recording rule đầu ra nhằm giảm dữ liệu kéo lên tầng trên”**, không biến federation thành kho sao chép dữ liệu thô hoặc đánh đổi khả năng tính SLO chính xác.

**Nguyên tắc trung tâm:** tầng dưới giữ chi tiết để điều tra; tầng trên chỉ cần các **sufficient aggregates** cho truy vấn toàn cục. “Giảm số series” chỉ thành công khi **các chỉ số quan trọng vẫn tính đúng**, những chiều cần phân tích vẫn còn và việc thiếu dữ liệu được phát hiện rõ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **hierarchical federation** và tại sao recording rules là công cụ kiểm soát dữ liệu kéo lên.
2. Phân biệt scrape **series thô** từ `/federate` và scrape **series đầu ra** của recording rule ở tầng dưới.
3. Thiết kế output labelsets phù hợp với những truy vấn thật ở tầng trên thay vì giữ mọi nhãn nguồn.
4. Chọn tổ hợp **tổng requests/s, requests lỗi/s, histogram bucket rate, sum/count rate, target inventory** đủ để tính SLO.
5. Áp dụng đúng thứ tự **`rate(counter[window])` trước `sum`** và tránh lấy trung bình các tỷ lệ/quantile không trọng số.
6. Viết file recording rules cho Prometheus **Server mode tầng dưới**, kiểm tra `promtool check rules`.
7. Viết scrape config của Prometheus **tầng trên** với `metrics_path: /federate`, `params.match[]`, `honor_labels: true` và selector hẹp.
8. Phân biệt **external labels** với labels có sẵn trong local rule evaluation, tránh va chạm hai cụm hoặc hai HA replicas.
9. Ước lượng số series/samples giảm ở tầng trên và các trade-off theo evaluation interval, federation interval, rule CPU và độ trễ dữ liệu.
10. Chẩn đoán khi federation scrape thành công nhưng các recording rules thiếu, stale, sai nhãn hoặc tạo nhiều output series ngoài dự kiến.

## 2. Kiến trúc: hai tầng, hai nhu cầu chi tiết

```mermaid
flowchart TB
    subgraph leaves["Tầng dưới — Prometheus của từng cụm"]
      EXP["Exporters và application /metrics"] --> SCR["Scrape raw metrics"]
      SCR --> TSDB["Local TSDB: chi tiết pod, instance, route, code"]
      TSDB --> RULE["Recording rules: service-level rates và buckets"]
      RULE --> FED["/federate: chỉ selector rule output"]
    end
    subgraph parent["Tầng trên — Prometheus tổng hợp"]
      FS["Scrape /federate mỗi 30–60 giây"] --> PTSDB["Global TSDB: ít series, nhãn ổn định"]
      PTSDB --> Q["Global PromQL / Grafana / alerts"]
    end
    FED --> FS
```

Trong **hierarchical federation**, Prometheus tầng trên **scrape** endpoint `/federate` của Prometheus tầng dưới, không nhận **remote_write push** từ nó. Hai đường dữ liệu khác nhau:

| Đặc tính | Federation | Remote write |
|---|---|---|
| Ai chủ động gửi yêu cầu? | Tầng trên **pull/scrape** tầng dưới | Tầng dưới **push** tới receiver |
| Điểm vào | `GET /federate` với `match[]` | Endpoint nhận Remote-Write HTTP POST |
| Đơn vị lựa chọn | **Tập instant-vector series hiện có** theo selectors | Samples trong luồng WAL/queue, lọc bằng `write_relabel_configs` |
| Có thể chọn riêng recording rule output? | Có, qua tên metric/nhãn | Có thể lọc, nhưng bản chất không phải federation scrape |
| Có tự sao chép mọi mẫu lịch sử? | Không | Không phải bulk backfill lịch sử từ TSDB blocks |
| Trường hợp phù hợp | Tổng hợp tầng trên, cross-service view | Kho remote trung tâm, long-term storage, Agent mode |

**Federation không phải “downsampling lịch sử” tự động.** Endpoint `/federate` trả **giá trị hiện tại** của các time series khớp selectors; tầng trên scrape theo lịch và xây chuỗi thời gian mới cho các kết quả này. Không có thao tác “copy toàn bộ quá khứ từ mọi block” chỉ vì tăng `scrape_interval`.

### 2.1. Các nhiệm vụ nên giữ ở tầng dưới

Ví dụ cần điều tra:

- HTTP 500 của **Pod nào**, tuyến request nào, route nào.
- CPU/memory của từng container/instance.
- Các raw histogram buckets hoặc native histograms có chi tiết theo endpoint.
- Lỗi exporter, scrape gaps và nhãn chẩn đoán tạm thời.

Các dữ liệu này có thể tạo nhiều series nhưng phục vụ **drill-down cục bộ**. Tầng trên thường chỉ cần service/namespace/cluster view để xác định **dịch vụ nào có vấn đề**, sau đó mở dashboard tầng dưới để điều tra.

### 2.2. Các nhiệm vụ nên đưa lên tầng trên

- Tổng request rate và 5xx rate của từng service.
- Tỷ lệ 5xx và traffic toàn cụm/khu vực.
- Độ trễ p95/p99 tính từ **buckets đã tổng hợp đúng**, không phải trung bình p95 của Pods.
- Số targets khỏe/thấy được, hoặc trạng thái SLO tổng hợp.
- Tỷ lệ CPU/memory, saturation theo những chiều quan trọng cho điều hành.

**Không phải chỉ số nào cũng hợp với preaggregation**. Một số alert cần phát hiện **một Pod lỗi riêng** dù tỷ lệ lỗi toàn service rất thấp; hãy giữ rule/alert chi tiết tại tầng dưới hoặc xuất riêng tín hiệu cảnh báo phù hợp.

## 3. Federation chọn time series bằng `match[]` như thế nào?

Endpoint `/federate` yêu cầu **ít nhất một tham số `match[]`**, và mỗi tham số là một **instant-vector selector**.

```bash
# Thử tại Prometheus tầng dưới trong lab.
curl -sS --get 'http://leaf-a:9090/federate' \
  --data-urlencode 'match[]={__name__="service:http_requests:rate5m"}'
```

Một selector có thể chỉ rõ thêm labels:

```text
match[]={__name__="service:http_requests:rate5m",namespace="checkout"}
```

Nhiều `match[]` được **hợp nhất theo union**, không phải điều kiện giao:

```bash
curl -sS --get 'http://leaf-a:9090/federate' \
  --data-urlencode 'match[]={__name__="service:http_requests:rate5m"}' \
  --data-urlencode 'match[]={__name__="service:http_request_duration_seconds_bucket:rate5m"}'
```

**Không nhầm:** hai `match[]` nghĩa là **chọn cả hai tập series**, không phải bắt một series khớp cả hai tên metric đồng thời.

### 3.1. Selector rộng và selector hẹp

| Selector | Ý nghĩa | Đánh giá |
|---|---|---|
| `{__name__="service:http_requests:rate5m"}` | Chỉ một output metric đã định nghĩa | Ưu tiên khi cần kiểm soát chặt |
| `{__name__=~"service:.*:rate5m"}` | Mọi metric có prefix/suffix phù hợp | Dùng nếu nhóm recording rules được governance rõ |
| `{namespace="checkout"}` | Tất cả metric series có namespace đó | **Quá rộng** nếu có raw metrics |
| `{job="api"}` | Tất cả series job đó, có thể là raw và rules | Không mặc định phù hợp tầng trên |
| `{__name__=~".*"}` | Mọi metric names, kể cả chuỗi rỗng | Không phải selector hợp lệ độc lập theo PromQL; tránh |
| `{__name__=~".+"}` | Gần như toàn bộ series có tên | Hợp lệ về matcher nhưng **rủi ro rất lớn** |

Ngay cả khi một selector rộng cuối cùng chỉ trả một vài nghìn series, việc đánh giá matcher qua TSDB index và phục vụ response có chi phí. **Tách một namespace đáng tin cậy cho rule names** và đặt budget/owner rõ ràng.

### 3.2. Federation không chạy biểu thức PromQL tùy ý trong `match[]`

```text
match[]=sum by (service) (rate(http_requests_total[5m]))
```

Đây **không phải instant-vector selector** hợp lệ cho `/federate`. Muốn kéo `sum(rate(...))` lên tầng trên, hãy **định nghĩa recording rule** ở tầng dưới; khi rule tạo series `service:http_requests:rate5m`, `match[]` chỉ việc chọn series đó.

## 4. Ghi rule ở đâu? Phân biệt leaf và parent

```text
Leaf Prometheus Server:
    scrape raw metric
    evaluate recording rules mỗi 30s
    lưu rule output thành series local mới
    /federate phục vụ các rule output hiện có

Parent Prometheus Server:
    scrape /federate của leaves mỗi 60s
    lưu những rule output đã chọn
    query global dashboards/alerts
```

Đặt recording rules **trên leaf** giúp tầng trên **không kéo các raw series** chỉ để tổng hợp. Đặt recording rules **chỉ trên parent** nhưng federation vẫn kéo toàn bộ raw metrics **không giảm data transfer/cardinality**: parent vẫn phải ingest các raw series trước khi tính rule.

**Ngoại lệ hợp lý:** parent có thể tính recording rules **cấp toàn vùng** bằng cách tổng hợp những **leaf outputs nhỏ** đã nhận. Ví dụ leaf output là request rate/service; parent tạo total rate/khu vực. Nhưng parent vẫn chỉ ingest đầu ra đã được chọn từ leaf.

### 4.1. Agent mode không thay leaf Server rule engine

Prometheus Agent mode tối ưu scrape + remote write, **không đánh giá local recording rules và không phục vụ local PromQL** như Server. Nếu leaf đang chạy Agent, không thể giả định nó sẽ tạo `service:http_requests:rate5m` và phục vụ `/federate` giống Prometheus Server. Khi muốn hierarchical federation có leaf recording rules, cần **Prometheus Server mode** hoặc một thành phần có rule engine tương đương ở đúng vị trí luồng dữ liệu.

## 5. Định nghĩa “đầu ra tối thiểu” theo truy vấn tầng trên

Trước khi chọn rule, lập bảng **truy vấn/SLO tầng trên**:

| Nhu cầu | Giữ chiều nào? | Có cần raw series không? | Đề xuất output |
|---|---|---|---|
| Tổng HTTP requests/s theo service | `namespace, service` | Không | Total request rate/service |
| 5xx rate/ratio theo service | `namespace, service` | Không | 5xx rate + total rate |
| Phân tích codes 200/404/500 | `namespace, service, code` | Không cần Pod/instance | Request rate/service/code |
| p95 latency theo service | `namespace, service, le` | Không cần Pod | Classic histogram bucket rate/service/le |
| Mean latency theo service | `namespace, service` | Không | Sum rate + count rate |
| CPU load theo cluster/service | `namespace, service` | Thường không | Tổng CPU cores/rate + capacity |
| Một Pod restart liên tục | `pod/instance` | **Có** để xác định Pod | Để ở leaf, hoặc cảnh báo riêng |
| Availability của targets đã biết | `job/service` | Không nhất thiết | Up count + seen count/expected inventory |
| Cross-region SLO | `region, cluster, service` | Không cần Pod | Leaf outputs có nhãn cluster/region |

**Những labels không được giữ** cần được xóa bằng aggregation (ví dụ `sum by(namespace,service)`) chứ không chỉ bị che trong Grafana legend. Nếu output vẫn mang `instance`/`pod`, **số series không giảm** như kỳ vọng.

### 5.1. Nguyên tắc bảo toàn “đại lượng đủ để tính”

Một giá trị tổng hợp chỉ có thể gộp tiếp đúng khi còn **thống kê đủ**:

- **Tổng/số lượng:** giữ giá trị cộng được (sums, counts, rates), không chỉ tỷ lệ.
- **Tỷ lệ lỗi:** giữ **tử số** và **mẫu số**; không lấy trung bình các tỷ lệ.
- **Mean latency:** giữ **sum** và **count**; không lấy trung bình các trung bình.
- **Classic histogram quantile:** giữ **bucket counts/rates theo `le`**; không lấy trung bình các quantiles.
- **Native histogram:** khi định dạng tương thích, có thể giữ histogram mẫu tổng hợp, nhưng phải kiểm chứng federation native histogram.
- **Availability:** phân biệt **up targets** và **tập targets dự kiến**; chỉ tổng `up` không phát hiện target biến mất khỏi service discovery.

## 6. Ví dụ nhãn nguồn: vì sao raw federation đắt?

Một service có:

```text
60 pods
10 route templates
4 HTTP methods
6 status codes
1 cluster
```

Tích tổ hợp **tối đa lý thuyết** cho một metric:

```text
60 × 10 × 4 × 6 = 14.400 time series.
```

Một số tổ hợp không tồn tại, nên không khẳng định hệ luôn có đúng 14.400 series. Nhưng nếu tầng trên chỉ cần traffic **theo service và code**, nó có thể cần tối đa **6 series cho một service** thay vì hàng nghìn Pod/route/method series.

**Cách giảm thực:** ghi recording rule trên leaf:

```promql
sum by (namespace, service, code) (
  rate(http_requests_total[5m])
)
```

Kết quả giảm nhãn `pod`, `instance`, `route`, `method` và những chiều không có trong `by(...)`. **Nhưng** những nhãn như `namespace`, `service`, `code` phải thực sự có trong raw series sau scrape/relabel. Không thể tạo grouping đúng chỉ bằng việc mong chúng xuất hiện từ tên target.

### 6.1. Giảm số series không nhất thiết làm giảm CPU ở leaf

Leaf vẫn **scrape/ingest tất cả raw series** và dùng CPU để đánh giá recording rule. Lợi ích chính là:

1. Giảm số series/samples được **scrape lại và lưu ở parent**.
2. Giảm network traffic giữa các tầng.
3. Giảm cardinality và chi phí query/dashboard ở parent.
4. Có thể làm truy vấn toàn cục nhanh hơn vì không cần group millions raw series tại parent.

**Không kỳ vọng leaf giảm lượng raw ingest hoặc TSDB Head memory** chỉ vì có federation chọn output rules. Thậm chí leaf tăng thêm một ít series ghi bởi chính recording rules và có chi phí evaluation.

## 7. Naming convention để chọn output bằng selector ổn định

Khuyến nghị Prometheus cho recording rules là cấu trúc:

```text
level:metric:operations
```

Ví dụ:

```text
service:http_requests:rate5m
service:http_requests_5xx:rate5m
service:http_request_duration_seconds_bucket:rate5m
service:http_request_duration_seconds_sum:rate5m
service:http_request_duration_seconds_count:rate5m
```

Ở đây `level=service` biểu thị mức aggregation, còn hậu tố `rate5m` cho biết kết quả là **tốc độ từ Counter trong cửa sổ 5 phút**, không phải raw Counter. **Không gọi `rate()` một lần nữa** trên series output này: dù metric name có `requests`, giá trị đã là rate (Gauge-like) tại từng rule evaluation.

### 7.1. Quy ước tên không tự bảo đảm output labels

Tên `service:http_requests:rate5m` không buộc Prometheus tự bỏ `pod` hay `route`. **Chính biểu thức**:

```promql
sum by (namespace, service, code) (
  rate(http_requests_total[5m])
)
```

quyết định output labels. Nếu viết:

```promql
rate(http_requests_total[5m])
```

thì mỗi series đầu ra vẫn giữ các nhãn từ raw selector, dễ làm cardinality tầng trên **không giảm**.

### 7.2. `by` và `without`

`sum by (namespace,service)(...)` chỉ giữ hai labels nêu rõ; phù hợp khi **tập labels đầu ra là hợp đồng cố định**. `sum without (pod,instance,route)(...)` giữ mọi labels **trừ** ba labels đó. Cách `without` có thể bảo toàn thêm `environment`/`region` chưa dự kiến, nhưng cũng có nguy cơ giữ **nhãn động mới** khiến cardinality bùng nổ.

**Thực hành:** kiểm soát labels đầu ra bằng review rule expressions, metadata thực và tests; chọn `by` hay `without` theo policy của hệ, không áp đặt một cách duy nhất.

## 8. Rule 1 — lưu lượng và lỗi theo service + status code

Giả sử nguồn có:

```text
http_requests_total{
  namespace="checkout",service="payments",
  instance="10.0.0.5:8080",pod="payments-7cd...",
  route="/orders/{id}",method="GET",code="200"
}
```

Chọn output `(namespace,service,code)` để **giữ khả năng xem 5xx theo code** nhưng bỏ Pod/route/method.

```yaml
# /etc/prometheus/rules/federation-leaf.rules.yml — đặt trên Prometheus Server leaf.
groups:
  - name: federation-service-http
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (namespace, service, code) (
            rate(http_requests_total[5m])
          )
```

Khi mỗi service trong namespace có các codes `200`, `201`, `400`, `404`, `500`, `503`, output có tối đa **6 series/service** (giả sử chỉ các giá trị code này tồn tại). So với raw 60 pods × 10 routes × 4 methods × 6 codes = 14.400 series, quy mô output có thể nhỏ hơn nhiều.

### 8.1. Tại sao `rate` phải tính trước `sum`?

```promql
# ĐÚNG: xử lý reset trên từng raw Counter series.
sum by (namespace, service, code) (
  rate(http_requests_total[5m])
)
```

Không thay bằng:

```promql
# SAI trong nhiều tình huống: sum Counters trước, che reset của từng Pod.
rate(
  (sum by (namespace, service, code) (http_requests_total))[5m:]
)
```

Một Pod restart Counter về 0 trong khi Pod khác tăng có thể làm tổng Counter giảm hoặc che reset; tính `rate` **trên raw Counter trước** mới xử lý reset đúng cho từng series, rồi mới cộng tốc độ.

### 8.2. Tầng trên tính ratio từ codes đã được ghi

```promql
sum by (cluster, namespace, service) (
  service:http_requests:rate5m{code=~"5.."}
)
/
sum by (cluster, namespace, service) (
  service:http_requests:rate5m
)
```

**Điều kiện:** tầng trên đã nhận nhãn `cluster` đúng từ federation, và status code labels có dạng ba chữ số phù hợp regex `5..`. Với HTTP 5xx không xuất hiện, **tử số có thể không có series**; biểu thức ratio sẽ **không tự trả 0**. Đây là ngữ nghĩa về *absence*, cần xử lý riêng nếu SLO yêu cầu zero-for-no-errors và denominator có dữ liệu.

### 8.3. Vì sao output theo `code` có thể tốt hơn output chỉ là tỷ lệ?

Nếu chỉ xuất:

```text
service:http_error_ratio:ratio5m{service="payments"} = 0.01
```

tầng trên không biết liệu con số 1% đến từ 10/1.000 hay 10.000/1.000.000 requests. **Không thể tính tỷ lệ toàn region bằng trung bình các tỷ lệ service** nếu traffic mỗi service khác nhau. Khi cần tổng hợp tiếp, xuất **tử số/mẫu số**, hoặc xuất rates theo code để parent tính.

## 9. Rule 2 — profile gọn nhất cho total rate và 5xx rate

Nếu tầng trên **không** cần biểu đồ theo từng status code mà chỉ cần **error ratio**, có thể giảm xuống **hai series/service**:

```yaml
groups:
  - name: federation-service-slo
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_requests_total[5m])
          )

      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
          or
          (0 * service:http_requests:rate5m)
```

Ở đây quy ước `code` chứa giá trị HTTP status dạng `"500"`, `"503"`. `or (0 * total_rate)` tạo sample **0 lỗi/giây** cho một service có dữ liệu tổng nhưng không có 5xx series nào. Hai rule nằm **trong cùng một group** và được đánh giá tuần tự; rule thứ hai có thể dùng kết quả của rule thứ nhất tại evaluation timestamp đó.

**Không dùng cả rule 8 và rule 9 với cùng tên `service:http_requests:rate5m` nhưng khác labels trong cùng Prometheus!** Chúng là **hai profile thay thế nhau**. Chọn profile đáp ứng truy vấn thật và ghi rõ output contract; nếu cần đồng thời breakdown codes và totals, đổi tên phù hợp để tránh ghi đè/trộn semantics.

### 9.1. Parent tính error ratio

```promql
service:http_requests_5xx:rate5m
/
service:http_requests:rate5m
```

Khi hai metric có cùng các labels nguồn ngoài tên metric, PromQL vector matching mặc định ghép theo bộ labels tương ứng sau khi bỏ metric name; nếu federation thêm cùng nhãn `cluster` thì phép chia vẫn có thể ghép đúng.

Khi tổng request rate **bằng 0**, phép chia 0/0 không có ý nghĩa SLO bình thường (có thể tạo NaN). Không tùy tiện dùng `clamp_min(..., 1)` vì sẽ biến đổi tỷ lệ thực ở traffic thấp. Có thể chọn query bỏ những service không có request:

```promql
(
  service:http_requests_5xx:rate5m
  /
  service:http_requests:rate5m
)
and
(
  service:http_requests:rate5m > 0
)
```

**Khác biệt quan trọng:** không có traffic, không có data và toàn bộ targets mất phải được phân biệt ở tầng theo dõi availability. Zero-fill ở rule lỗi chỉ an toàn khi **tổng request rate tồn tại**; nó không dựng ra service đã biến mất khỏi data source.

### 9.2. Tính ratio toàn vùng từ các service

Giả sử cluster A có 10 lỗi/1.000 requests (1%), cluster B có 30 lỗi/100 requests (30%). Trung bình không trọng số là 15,5%, **sai** khi tính tỷ lệ lỗi chung.

```text
Lỗi toàn vùng:      10 + 30 = 40
Tổng requests:   1.000 + 100 = 1.100
Error ratio thật: 40 / 1.100 ≈ 3,64%
```

Ở tầng trên:

```promql
sum by (service) (service:http_requests_5xx:rate5m)
/
sum by (service) (service:http_requests:rate5m)
```

**Không dùng:**

```promql
# Sai khi lưu lượng khác nhau:
avg by (service) (
  service:http_requests_5xx:rate5m
  /
  service:http_requests:rate5m
)
```

Đây là lý do tốt để **xuất hai rate** thay vì chỉ xuất một ratio.

### 9.3. Profile đầu ra theo mức quyền phân tích

| Profile | Series/service (ước lượng) | Khả năng |
|---|---:|---|
| **Tối thiểu**: total + 5xx | 2 | Error SLO và traffic, không phân tích từng code |
| **Theo code**: total rate với code | Số giá trị code thực | SLO và breakdown 200/404/500 |
| **Theo code và method** | codes × methods thực | Phân tích GET/POST, cardinality cao hơn |
| **Theo route** | codes × methods × routes thực | Drill-down nhiều hơn, gần trở lại raw |

Lựa chọn đầu ra là **trade-off về điều tra và chi phí**, không phải công thức “càng ít series càng tốt” bất kể nghiệp vụ.

## 10. Rule 3 — histogram buckets để tính p95/p99 đúng

Classic histogram của một dịch vụ có các Counter series:

```text
http_request_duration_seconds_bucket{le="0.1",service="payments",pod="a"} ...
http_request_duration_seconds_bucket{le="0.3",service="payments",pod="a"} ...
http_request_duration_seconds_bucket{le="1.0",service="payments",pod="a"} ...
http_request_duration_seconds_bucket{le="+Inf",service="payments",pod="a"} ...
http_request_duration_seconds_sum{service="payments",pod="a"} ...
http_request_duration_seconds_count{service="payments",pod="a"} ...
```

Nếu tầng trên cần **p95 toàn service** trên tất cả Pods/clusters, không thể đưa lên chỉ mỗi `histogram_quantile(0.95, ...)` đã tính riêng theo Pod rồi lấy trung bình.

Thay vào đó, leaf xuất **bucket rate đã cộng theo service và `le`**:

```yaml
groups:
  - name: federation-service-latency
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (namespace, service, le) (
            rate(http_request_duration_seconds_bucket[5m])
          )

      - record: service:http_request_duration_seconds_sum:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_request_duration_seconds_sum[5m])
          )

      - record: service:http_request_duration_seconds_count:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_request_duration_seconds_count[5m])
          )
```

Mỗi rule output là một time series **Gauge-like rate** tại mỗi evaluation; `_bucket:rate5m` **không phải raw cumulative bucket Counter nữa**. Với 10 ranh giới bucket hữu hạn và một bucket `+Inf`, mỗi service có **11 bucket-rate series**, cộng hai sum/count rates thành **13 series/service** (nếu tất cả bounds giống nhau và dữ liệu tồn tại).

### 10.1. Parent tính p95 bằng bucket rates

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    service:http_request_duration_seconds_bucket:rate5m
  )
)
```

Nếu cần p95 **theo cluster**:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    service:http_request_duration_seconds_bucket:rate5m
  )
)
```

**Giữ nhãn `le`** trong phép tổng khi tính classic histogram quantile. Nếu bỏ `le` ở leaf, parent không còn phân phối bucket để ước lượng p95/p99. Nếu các nguồn dùng bucket boundaries không tương thích, cần xác minh việc gộp có ý nghĩa và tránh suy rằng một tập bucket mới có thể dựng lại thông tin đã mất.

### 10.2. Parent tính mean latency bằng sum/count rates

```promql
sum by (service) (
  service:http_request_duration_seconds_sum:rate5m
)
/
sum by (service) (
  service:http_request_duration_seconds_count:rate5m
)
```

Đơn vị là **giây/observation**, nếu metric duration tính bằng seconds và hai thành phần cùng phản ánh observations. Đừng lấy `avg` của các mean đã tính theo Pod/cluster; phải **gộp sum và count rồi chia**.

### 10.3. Vì sao không xuất p95 theo Pod rồi `avg`?

```text
Pod A: 10 requests, p95 ≈ 1.0s
Pod B: 10.000 requests, p95 ≈ 0.1s
Trung bình p95 hai Pod ≈ 0.55s
```

Con số 0,55 giây **không phải p95 của 10.010 requests**. Quantile không phải phép toán kết hợp tuyến tính. Muốn tính quantile gộp, cần histogram distribution buckets hoặc cấu trúc phân phối có thể gộp thích hợp.

### 10.4. Summary quantile không thể gộp

Nếu exporter xuất Summary:

```text
http_request_duration_seconds{quantile="0.95",pod="a"} ...
http_request_duration_seconds{quantile="0.95",pod="b"} ...
```

đó là **quantile đã được tính ở từng nguồn**, không có cấu trúc để gộp thành p95 toàn service. Với Summary, **`_sum` và `_count`** vẫn có thể dùng để tính **mean**, nhưng không dựng lại đúng p95. Vì vậy nếu global p95 là yêu cầu bắt buộc, thiết kế instrumentation để xuất **classic/native histogram** thích hợp ngay từ đầu.

### 10.5. Native histograms có đường federation riêng

Prometheus docs yêu cầu phía **scraping parent** bật:

```yaml
scrape_native_histograms: true
```

khi muốn scrape native histograms qua federation; việc này cũng đòi hỏi định dạng exposition/protobuf tương thích. Với metric name có **lẫn float và native-histogram samples**, federation có thể trả nhiều metric families cùng tên nhưng khác kiểu; Prometheus có xử lý đặc biệt cho trường hợp này.

**Không sao chép ví dụ classic histogram `_bucket{le}` sang native histogram** mà không thay semantics. Nếu leaf đã tổng hợp native histogram và parent muốn tiếp tục gộp, cần kiểm thử phiên bản, buckets/schema và biểu thức `histogram_quantile` trên native histogram theo tài liệu chính thức.

## 11. Rule 4 — tín hiệu health: đừng xuất mỗi tổng `up`

Một chỉ số đơn như:

```promql
sum by (job) (up)
```

cho biết **tổng số targets scrape thành công** đang hiện diện trong tập quan sát. Nhưng 10 targets up trong 10 targets hay 10 targets up trong 12 targets là hai mức availability khác nhau.

Leaf có thể xuất:

```yaml
groups:
  - name: federation-target-health
    interval: 30s
    rules:
      - record: job:targets_up:sum
        expr: |
          sum by (job) (up)

      - record: job:targets_seen:count
        expr: |
          count by (job) (up)
```

Ở parent:

```promql
job:targets_up:sum
/
job:targets_seen:count
```

**Giới hạn quan trọng:** `count(up)` đếm **targets hiện được Prometheus discover/scrape và còn series hợp lệ**; nếu target biến mất hoàn toàn khỏi discovery, cả tử số/mẫu số có thể cùng giảm và ratio vẫn 100%. Muốn phát hiện mất inventory, cần **nguồn expected targets** hoặc external monitoring độc lập; không cố “sửa” bằng average `up`.

### 11.1. Các nhãn `job` và `instance` tại federation

Vì `job:targets_up:sum` giữ nhãn `job` và đã bỏ `instance`, tầng trên không thể drill-down biết **instance nào down** chỉ từ rule này. Đây là **mất chi tiết có chủ đích**: đồ thị toàn cục báo “job kém khỏe”, sau đó người trực ca mở Prometheus leaf để điều tra.

Nếu muốn alert chính xác “Pod X down” từ global, phải giữ `instance`/`pod` hoặc xuất một tín hiệu riêng có phạm vi chặt; tránh giữ toàn bộ raw labels mặc định.

## 12. Rule 5 — CPU/memory và phép gộp có ngữ nghĩa

Không phải metric nào cũng dùng `sum(rate(...))`. Cần xem **loại đại lượng**:

| Đại lượng | Cách tổng hợp có thể đúng | Sai lầm |
|---|---|---|
| CPU time Counter | `sum(rate(..._total[5m]))` | Cộng Counter trước rate |
| Memory bytes Gauge | `sum(...)` cho tổng dùng, `max(...)` cho peak tùy nghiệp vụ | `rate(memory_bytes[5m])` để gọi là mức dùng RAM |
| Queue depth Gauge | `sum(...)` nếu cần tổng backlog | Chỉ lấy `avg` mà bỏ Pod đang queue đầy |
| Saturation ratio | Giữ **used/available** hoặc các thành phần gộp được | Trung bình các tỷ lệ không trọng số |
| Classic histogram | `sum(rate(_bucket[5m])) by(le,...)` | Bỏ `le` hay trung bình p95 |
| Target health | Up count và seen/expected count | Chỉ sum `up` rồi kết luận availability |

Ví dụ CPU sử dụng (cores) ở service theo Counter mẫu:

```yaml
groups:
  - name: federation-service-resources
    interval: 1m
    rules:
      - record: service:process_cpu_seconds:rate5m
        expr: |
          sum by (namespace, service) (
            rate(process_cpu_seconds_total[5m])
          )

      - record: service:process_resident_memory_bytes:sum
        expr: |
          sum by (namespace, service) (
            process_resident_memory_bytes
          )
```

**Điều kiện:** `process_cpu_seconds_total`/`process_resident_memory_bytes` phải có labels `namespace,service` đúng và **không bị scrape trùng nhiều exporter instances**; nếu không, phép tổng có thể double count hoặc group nhầm. Bộ names trên là minh họa; Kubernetes/cAdvisor có các metrics, labels và containers/POD pseudo-series khác nhau.

**Không lạm dụng:** nếu cùng một tiến trình được scrape hai lần dưới hai `job`, `sum` có thể đếm hai lần. Cần thiết kế labels/scrape identities trước aggregation.

## 13. External labels: định danh nguồn mà không làm local rule explosion

Mỗi leaf Prometheus có thể đặt **external labels**:

```yaml
global:
  external_labels:
    cluster: prod-eu-1
    region: eu-west
    prometheus_replica: leaf-a
```

Prometheus áp dụng external labels khi giao tiếp với **federation, remote storage và các hệ ngoài** theo semantics của cấu hình; chúng **không tự xuất hiện như nhãn của mọi raw series trong local PromQL**.

### 13.1. Ví dụ sai: cố group theo `cluster` chỉ có ở external labels

```promql
# KHÔNG nên trông đợi cluster nếu nó CHỈ được định nghĩa ở global.external_labels.
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

Ở leaf, nếu raw series chưa có label `cluster` thì phép tổng không thể tự tạo chiều đó; các output có thể thiếu `cluster`. Khi parent scrape `/federate`, external label `cluster` có thể được gắn nếu series chưa có. Vì vậy:

```promql
# Trên leaf:
sum by (namespace, service) (
  rate(http_requests_total[5m])
)
```

rồi đảm bảo ở parent output có thêm `cluster="prod-eu-1"`. Nếu cần `cluster` có sẵn **tại local rule expression**, phải đưa nó vào dữ liệu local bằng cấu hình labels đúng, không chỉ dựa vào external labels.

### 13.2. `honor_labels: true` để bảo vệ nhãn nguồn

Nếu parent scrape `/federate` qua job `federate-leaves`, parent có thể muốn đặt `job="federate-leaves"` và `instance="leaf-a:9090"` vào samples. Nhưng các output nguồn có thể đã mang `job` hoặc `instance` có ý nghĩa khác.

```yaml
scrape_configs:
  - job_name: federate-leaves
    honor_labels: true
    metrics_path: /federate
```

Với `honor_labels: true`, nếu label của sample từ leaf xung đột với target label parent sẽ gắn, Prometheus **giữ label từ leaf**. Nếu không, có thể xuất hiện nhãn `exported_job`/`exported_instance` và nhãn `job` mới của scrape target, làm sai selectors.

**Cảnh báo:** `honor_labels` không tự khắc phục hai nguồn có cùng labelset. **Gắn source identity độc nhất** (`cluster`, `region` hoặc một `leaf`/`shard` có ý nghĩa) và xử lý HA replica duplication có kế hoạch.

### 13.3. HA replicas và double count

Hai Prometheus replicas cùng scrape **cùng** targets thường có dữ liệu trùng nhau. Nếu parent federate cả hai và giữ nhãn:

```text
{cluster="prod-eu-1",prometheus_replica="a",service="payments"}  100 req/s
{cluster="prod-eu-1",prometheus_replica="b",service="payments"}  100 req/s
```

Thì:

```promql
sum by (cluster, service) (service:http_requests:rate5m)
```

có thể trả **200 req/s (double count)**, dù traffic thật chỉ 100. **Không mặc định hai replica là hai phần tải cần cộng.**

Chiến lược có thể là:

1. Federation chỉ một replica **active** cho mỗi group, có failover có kiểm soát; hoặc
2. Hệ phía trên có dedup logic rõ ràng theo replica labels, timestamp và HA topology; hoặc
3. Phân chia scrape targets không trùng giữa các leaf shards, với nhãn phân vùng phù hợp.

**Không đơn giản luôn dùng `max without(prometheus_replica)` cho mọi metric**: có trường hợp hai replicas không đồng bộ, data partial, Counter reset và histogram semantics. Quy tắc dedup phải được thiết kế theo backend và dữ liệu cụ thể.

## 14. Cấu hình leaf hoàn chỉnh (mẫu độc lập)

File Prometheus Server tầng dưới:

```yaml
# /etc/prometheus/prometheus.yml trên leaf-a — minh họa.
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-eu-1
    region: eu-west
    prometheus_replica: a

rule_files:
  - /etc/prometheus/rules/federation-leaf.rules.yml

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - payments-a:8080
          - payments-b:8080
        labels:
          namespace: checkout
          service: payments
```

Một file rules có thể chọn **profile tối thiểu** và histogram để parent tính SLO; không copy đồng thời các profile trùng metric name trong mục 8 và 9.

```yaml
# /etc/prometheus/rules/federation-leaf.rules.yml
groups:
  - name: federation-service-slo
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_requests_total[5m])
          )

      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
          or
          (0 * service:http_requests:rate5m)

      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (namespace, service, le) (
            rate(http_request_duration_seconds_bucket[5m])
          )

      - record: service:http_request_duration_seconds_sum:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_request_duration_seconds_sum[5m])
          )

      - record: service:http_request_duration_seconds_count:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_request_duration_seconds_count[5m])
          )
```

**Điều kiện quan trọng:** YAML dùng `service/namespace` được gắn tại target; exporter có thể đã cung cấp các labels đó hoặc target relabeling/metric relabeling ghi đè theo cấu hình. Cần xác nhận **labelsets thực cuối cùng**; ví dụ này chỉ là sơ đồ self-contained cho mục tiêu giảm series.

### 14.1. Kiểm tra file rules

```bash
promtool check rules /etc/prometheus/rules/federation-leaf.rules.yml
promtool check config /etc/prometheus/prometheus.yml
```

PASS kiểm tra cú pháp/định nghĩa theo khả năng `promtool`; **không chứng minh exporter đang có metrics**, output cardinality đúng hay receiver/federation được parent scrape thành công. Cần query output thật và kiểm tra rule group evaluation.

### 14.2. Những yêu cầu resource của leaf không biến mất

Leaf vẫn:

- Scrape và lưu **raw metric series**.
- Tính `rate`, `sum` trong recording rules.
- Lưu **thêm** các rule output series vào local TSDB.
- Phục vụ `/federate` cho tầng trên, dùng CPU/network/HTTP server.

Vì vậy cần theo dõi CPU, rule durations, missed evaluations, Head series/cardinality và HTTP scrape load. **Tối ưu parent có thể tạo chi phí vừa phải tại leaf.**

## 15. Cấu hình parent chỉ kéo các recording-rule outputs

Prometheus Server tầng trên scrape `/federate` của các leaf bằng danh sách tên output **tường minh**:

```yaml
# /etc/prometheus/prometheus.yml trên parent — ví dụ.
global:
  scrape_interval: 1m
  evaluation_interval: 1m
  external_labels:
    monitor_role: global-parent

scrape_configs:
  - job_name: federate-service-slo
    scrape_interval: 1m
    scrape_timeout: 20s
    honor_labels: true
    metrics_path: /federate
    params:
      'match[]':
        - '{__name__="service:http_requests:rate5m"}'
        - '{__name__="service:http_requests_5xx:rate5m"}'
        - '{__name__="service:http_request_duration_seconds_bucket:rate5m"}'
        - '{__name__="service:http_request_duration_seconds_sum:rate5m"}'
        - '{__name__="service:http_request_duration_seconds_count:rate5m"}'
    static_configs:
      - targets:
          - leaf-eu-1:9090
          - leaf-us-1:9090
```

**Đây là cấu hình học tập**: DNS, ports, network policy và auth phải phù hợp môi trường. `leaf-eu-1` cần external labels khác `leaf-us-1` để output của hai cụm không va chạm; nếu chúng là hai **HA replicas cùng scrape một tập targets**, phải áp dụng dedup, không chỉ gắn khác tên.

### 15.1. Vì sao danh sách exact names hữu ích?

Khi một developer tạo rule `service:debug_events:rate5m`, parent **không tự kéo metric đó** chỉ vì tên bắt đầu bằng `service:`. Các tên mới phải được review trước khi được thêm vào `match[]`. Có thể dùng regex:

```yaml
params:
  'match[]':
    - '{__name__=~"service:http_requests.*:rate5m"}'
    - '{__name__=~"service:http_request_duration_seconds.*:rate5m"}'
```

Nhưng regex rộng hơn có nguy cơ nhập thêm output rule cardinality cao ngoài ý định. **Mỗi selector phải có owner, ngân sách series và bản test danh sách tên được chọn**.

### 15.2. Parent không cần chạy lại `rate` trên recording output

Vì leaf đã xuất `service:http_requests:rate5m`, parent chỉ cần:

```promql
sum by (cluster, namespace, service) (
  service:http_requests:rate5m
)
```

Không áp `rate(service:http_requests:rate5m[5m])`: series nguồn này **đã là rate**, ghi thành các giá trị gauge-like ở từng kỳ rule evaluation. Parent có thể ghi **global recording rules** mới bằng cách `sum` các leaf rates (nếu cần tăng tốc dashboard), nhưng vẫn không cần ingest raw Counter để tổng hợp tiếp.

### 15.3. Authentication và TLS của federation

Khi leaf không mở port 9090 trực tiếp mà có reverse proxy TLS/Bearer:

```yaml
scrape_configs:
  - job_name: federate-secure
    scheme: https
    metrics_path: /federate
    honor_labels: true
    tls_config:
      ca_file: /etc/prometheus/certs/leaf-ca.pem
    authorization:
      credentials_file: /etc/prometheus/secrets/federation-token
    params:
      'match[]':
        - '{__name__="service:http_requests:rate5m"}'
    static_configs:
      - targets: [leaf-secure.example.internal:443]
```

Đây chỉ là mẫu khi proxy/receiver **thật sự hỗ trợ Bearer**. Không đặt token plaintext trong URL/Git hay tắt TLS verify tùy tiện; bảo vệ `/federate` vì nó có thể tiết lộ metric names, labels và trạng thái vận hành.

## 16. Xác minh tuần tự leaf rule → federation → parent

**Bước 1 — leaf recording rule đã tạo series chưa?**

```bash
curl -sS --get 'http://leaf-eu-1:9090/api/v1/query' \
  --data-urlencode 'query=service:http_requests:rate5m'
```

Nếu rỗng, kiểm tra raw metrics, selector labels, `rule_files`, `/api/v1/rules`, evaluation errors và cửa sổ `[5m]` đã có đủ samples.

**Bước 2 — leaf `/federate` trả đúng metric chưa?**

```bash
curl -sS --get 'http://leaf-eu-1:9090/federate' \
  --data-urlencode 'match[]={__name__="service:http_requests:rate5m"}'
```

Quan sát **metric name, labels `cluster/region` và timestamp**. HTTP 200 với body không có series cần thiết **không** phải xác minh thành công.

**Bước 3 — parent scrape federation khỏe chưa?**

```promql
up{job="federate-service-slo"}
```

`up=1` nói rằng scrape endpoint thành công, **không** khẳng định mọi rule output có mặt hay đủ mới. Cũng cần theo dõi **expected leaf inventory**; khi leaf biến mất khỏi discovery, `up` của target đó có thể biến mất thay vì về 0.

**Bước 4 — parent đã ingest đúng số series chưa?**

```promql
count by (cluster, __name__) (
  {__name__=~"service:.*:rate5m"}
)
```

So labels của output ở parent với output tại `/federate`. Nếu `cluster` thiếu hoặc đổi thành `exported_cluster`, xem `global.external_labels` và `honor_labels`, các target labels xung đột, và dữ liệu nguồn.

**Bước 5 — timestamp của output còn tươi không?**

```promql
time()
-
timestamp(
  service:http_requests:rate5m{cluster="prod-eu-1"}
)
```

Đơn vị là **giây**, phản ánh tuổi của sample mà instant selector chọn được. Tuy nhiên một series có thể biến mất khỏi kết quả khi stale/lookback hết hạn; **không** tự coi “no data” bằng zero lag. Chỉ dùng cảnh báo freshness sau khi xác định rule interval, sample timestamp và scrape behavior.

## 17. Lựa chọn lịch đánh giá và lịch federation scrape

```text
Leaf scrape raw exporters:        mỗi 15s
Leaf evaluate recording rules:   mỗi 30s
Parent scrape /federate:         mỗi 60s
Global dashboard refresh:        mỗi 60s
```

Parent chỉ nhận **snapshot instant-vector hiện có tại mỗi lần federation scrape**. Nó không tự lưu mọi giá trị mà leaf rule đã tạo trong 60 giây trước. Nếu parent scrape mỗi 10s nhưng leaf rule chỉ cập nhật mỗi 60s, các response có thể lặp **giá trị/timestamp nguồn**, tăng HTTP overhead mà không nâng độ phân giải thông tin.

### 17.1. Khoảng chậm tối thiểu và cực trị

Một observation ở leaf vừa lỡ kỳ rule evaluation có thể phải chờ:

1. Đến **lần rule evaluation** tiếp theo.
2. Đến **lần parent scrape** tiếp theo.
3. Đến lần query/dashboard/alert evaluation tiếp theo.

```text
Ví dụ ước lượng lịch:
rule interval 30s + federation scrape 60s ≈ tối đa khoảng 90s
chờ đến parent ingest khi không có scrape/rule failures.
```

Đây **không phải SLA cứng**: network errors, scrape gaps, evaluation misses hoặc reload có thể làm trễ lâu hơn.

### 17.2. Timestamp preservation và `honor_timestamps`

Federation có thể trả **timestamps của samples nguồn**; parent theo cấu hình mặc định thường tôn trọng timestamps được exporter/federation endpoint cung cấp. Nếu rule ở leaf chưa cập nhật, scrape lặp không tạo thêm dữ liệu “mới” theo timestamp gốc. **Đừng đặt `honor_timestamps: false` chỉ để làm biểu đồ trông tươi**, vì điều này thay đổi ý nghĩa timestamp và có thể che rule mất tiến độ.

### 17.3. Kích thước cửa sổ `rate` phải đủ mẫu

Leaf scrape 15s với `rate[5m]` có thể nhận nhiều samples, chịu tốt hơn những lần scrape mất. Nếu leaf scrape 60s nhưng dùng `rate[1m]`, thường có rất ít samples trong range, khiến output rỗng/bất ổn. Cửa sổ rate, scrape interval và rule interval là **ba tham số riêng** phải chọn theo SLO.

### 17.4. Output quá cũ và stale

Rule output không được làm mới khi rule evaluation lỗi, metric nguồn biến mất hoặc biểu thức trả empty vector. Khi đó parent có thể scrape được `/federate` nhưng không có output mới. Cần cảnh báo **rule errors/missed evaluations và output freshness**, không chỉ `up` của federation scrape.

## 18. Dự toán mức giảm series/samples ở parent

Giả sử:

```text
10 leaf Prometheus Servers
Mỗi leaf có 100.000 raw time series
Mỗi leaf tạo 1.000 output time series đã chọn
Parent scrape mỗi 60s
```

Nếu parent kéo **tất cả raw series**:

```text
Series tiềm năng: 10 × 100.000 = 1.000.000
Samples/s giả định ≈ 1.000.000 / 60 ≈ 16.667/s
```

Nếu parent chỉ kéo **rule outputs**:

```text
Series tiềm năng: 10 × 1.000 = 10.000
Samples/s giả định ≈ 10.000 / 60 ≈ 167/s
Giảm lý tưởng: ~100 lần ở parent.
```

**Giả định:** mỗi series có một sample hiện hành mỗi lần `/federate`, tất cả scrapes thành công, labelsets giữa các leaf không trùng và output cardinality đúng dự kiến. So sánh cùng cadence 60s; không lấy con số làm lời hứa “giảm 100x RAM/network bytes”.

### 18.1. Dung lượng một ngày theo giả định

```text
Raw giả định: 1.000.000 series × (86.400 / 60) = 1,44 tỷ samples/ngày.
Output rules: 10.000 series × (86.400 / 60) = 14,4 triệu samples/ngày.
```

Giảm số samples **không bảo đảm giảm bytes hoặc CPU đúng cùng tỷ lệ** vì labels, histogram types, network serialization, TSDB index và rule-evaluation overhead. Leaf vẫn phải scrape, ghi và xử lý raw data và ghi thêm output rules.

### 18.2. Những metrics cần so trước/sau ở parent

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

```promql
process_resident_memory_bytes
```

Theo federation scrape target:

```promql
scrape_samples_scraped{job="federate-service-slo"}
```

```promql
scrape_samples_post_metric_relabeling{job="federate-service-slo"}
```

```promql
scrape_duration_seconds{job="federate-service-slo"}
```

**Phân biệt loại metric:** `scrape_samples_scraped` là Gauge cho một lần scrape, không dùng `rate`. `prometheus_tsdb_head_samples_appended_total` là Counter, dùng `rate` mới thành samples/s. `prometheus_tsdb_head_series` là Gauge của Head; RSS không phải RAM riêng của federation.

### 18.3. Còn phải đo ở leaf

Theo dõi CPU, rule evaluation durations, missed iterations, TSDB Head series và dung lượng `/federate` response. Parent nhẹ hơn nhưng leaf có thể tốn thêm CPU để chạy rules và phục vụ nhiều parent requests. Nếu cùng lúc nhiều parents scrape `/federate` với selector rộng, leaf có thể thành bottleneck.

## 19. Kiểm tra semantics trước khi công bố một output rule

Số series giảm mà SLO không còn đúng là một tối ưu thất bại. Với mỗi recording rule được federation kéo lên, xác nhận:

| Tình huống | Sai lầm phổ biến | Bằng chứng/giải pháp |
|---|---|---|
| Counter reset do Pod restart | `rate(sum(counter)[window])` | `sum(rate(counter[window]))`; thử dữ liệu có reset |
| Nhiều service có traffic khác nhau | `avg(error_ratio)` | Tổng numerator và denominator, rồi chia |
| Mean latency | `avg(per_pod_mean)` | Tổng `sum` và `count` rates, rồi chia |
| p95 latency | `avg(per_pod_p95)` | Tổng histogram buckets theo `le`, rồi `histogram_quantile` |
| 5xx không xuất hiện | Tử số rỗng bị hiểu là lỗi pipeline | Zero-fill trên total nếu cần, không zero-fill tất cả absence |
| Total rate bằng 0 | 0/0 được hiểu là 0% lỗi | Xác định no-traffic state và policy SLO riêng |
| Không còn target trong discovery | Tổng `up` vẫn cao | Expected inventory/absence alert riêng |
| Hai HA replicas cùng scrape | `sum` double count | Source selection hoặc dedup theo chính sách |
| Nguồn chưa có label `service` | `sum by(service)` gộp mọi thứ vào nhóm rỗng | Kiểm tra labels sau relabeling; không giả định |
| Native histogram | Dùng nhầm `_bucket{le}` classic selector | Kiểm tra sample type, protobuf/scrape_native_histograms |

### 19.1. Output contract cho một rule

Nên viết contract cho từng metric gửi lên parent:

```text
name: service:http_requests:rate5m
owner: platform-observability
source: rate(http_requests_total[5m]) aggregated
value_unit: requests/second
value_type: float sample, gauge-like (NOT counter)
labels: namespace, service + external labels cluster/region/replica
must_not_include: pod, instance, route, request_id, user_id
evaluation_interval: 30s
federation_scrape_interval: 1m
consumers: global traffic dashboard, 5xx ratio alert
cardinality_budget: approved per cluster
```

Khi đề xuất bỏ một label, hãy nêu **query nào không thể thực hiện ở parent nữa** và tuyến drill-down xuống leaf nào sẽ thay thế.

## 20. Hạn chế quan trọng: parent không thể khôi phục mọi độ phân giải

Nếu leaf chỉ ghi `service:http_requests:rate5m`:

```text
Tầng dưới (raw): Counter theo Pod, route, method, code mỗi 15s.
Leaf output:     request rate đã cộng theo service mỗi 30s.
Parent:          scrape 1 phút / lần.
```

Parent **không thể**:

- Tính request rate trên **cửa sổ 30 giây** từ raw Counters đã bị bỏ.
- Biết **Pod hoặc route nào** chịu lỗi từ một tổng service-level.
- Dựng lại classic histogram buckets nếu chỉ có output p95/mean.
- Chứng minh service healthy khi số targets dự kiến không có nguồn quản lý.
- Tự khôi phục những rule evaluations đã lỡ giữa hai lần scrape.

Một giải pháp cân bằng là tạo **ít nhất hai cấp dữ liệu**:

- Parent giữ service/cluster SLO cho tổng quan.
- Leaf giữ raw metrics trong retention đủ thời gian để drill-down sự cố.

Nếu cần toàn cục query chi tiết trong thời gian dài, xem xét remote-write/long-term storage architecture riêng thay vì bắt hierarchical federation kéo toàn bộ raw series mặc định.

## 21. Rule performance và giới hạn output series

Recording rules được đánh giá định kỳ; nếu một nhóm rule quá chậm hoặc query quá nặng, kết quả có thể bị trễ/mất. Những metrics nên kiểm tra (tên/labels tùy phiên bản):

```promql
rate(prometheus_rule_evaluation_failures_total[5m])
```

```promql
rate(prometheus_rule_group_iterations_missed_total[5m])
```

```promql
prometheus_rule_group_last_duration_seconds
```

Lấy `HELP`/`TYPE` trong `/metrics` thực nếu tên khác. Khi quá nhiều series được output, rule group có thể đặt **`limit`** (theo phiên bản):

```yaml
groups:
  - name: federation-service-http
    interval: 30s
    limit: 2000
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (namespace, service, code) (
            rate(http_requests_total[5m])
          )
```

**Đây là guardrail, không phải lấy top 2.000 series.** Theo tài liệu recording rules, khi vượt limit, **toàn bộ output series của evaluation đó bị loại**, evaluation báo lỗi. Nếu đặt quá thấp, parent có thể **mất toàn bộ metric quan trọng**. Phải có alert về rule errors và policy cardinality, không dùng limit để bí mật cắt dữ liệu.

### 21.1. Để rule failure không biến thành “traffic 0”

Rule đánh giá thất bại có thể làm output không được cập nhật. Parent nên tách:

- **Giá trị business metric:** request rate/5xx/latency.
- **Trạng thái nguồn:** target federation `up`, rule-group errors, output freshness, expected cluster inventory.

**Không tạo recording rule `or vector(0)` cho mọi SLO metric chỉ để dashboards không hiện “No data”.** Làm vậy có thể biến một cluster mất tín hiệu thành 0 lỗi giả và kéo SLO lên sai.

## 22. Unit test recording rule bằng `promtool test rules`

Có thể kiểm thử **chọn chiều aggregation, rate và expected output**, không phụ thuộc môi trường production. Ví dụ input có hai Pod cùng service với Counter tăng đều:

```yaml
# /lab/federation-rule.test.yml — file minh họa, chạy trong lab.
rule_files:
  - /lab/federation-leaf.rules.yml

evaluation_interval: 30s

tests:
  - interval: 1m
    input_series:
      - series: 'http_requests_total{namespace="checkout",service="payments",pod="a",code="200"}'
        values: '0 60 120 180 240 300'
      - series: 'http_requests_total{namespace="checkout",service="payments",pod="b",code="200"}'
        values: '0 30 60 90 120 150'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m{namespace="checkout",service="payments"}'
        eval_time: 5m
        exp_samples:
          - labels: 'service:http_requests:rate5m{namespace="checkout",service="payments"}'
            value: 1.5

      - expr: 'service:http_requests_5xx:rate5m{namespace="checkout",service="payments"}'
        eval_time: 5m
        exp_samples:
          - labels: 'service:http_requests_5xx:rate5m{namespace="checkout",service="payments"}'
            value: 0
```

**Điều kiện:** file `/lab/federation-leaf.rules.yml` phải là **profile tối thiểu mục 14** (chỉ output tổng theo namespace/service, không giữ code trong metric cùng tên). Khi đó Pod A tăng 60/phút = 1 request/s; Pod B tăng 30/phút = 0,5 request/s, tổng **1,5 request/s**. Vì không có code 5xx nhưng có total rate, rule lỗi dùng `or (0 * total)` xuất **0 request lỗi/s**.

```bash
promtool check rules /lab/federation-leaf.rules.yml
promtool test rules /lab/federation-rule.test.yml
```

**Không chạy lệnh trên production để sửa gì cả; đây là ví dụ kiểm tra trong lab.** Nếu test file trỏ path khác, thay bằng location của file tương ứng. Không khẳng định test trên đã được thực thi nếu chưa chạy.

### 22.1. Những ca test nên có thêm

1. Một Pod reset Counter: request rate tổng không bị âm/chùng vì reset.
2. Source `code="500"` xuất hiện ở giữa cửa sổ: error numerator đúng.
3. Một service có total rate 0: ratio query xử lý no traffic đúng policy.
4. Một Pod biến mất: recorded aggregate không được coi là “Pod vẫn up”.
5. Hai regions có traffic khác nhau: global ratio = tổng tử/tổng mẫu.
6. Có 3–4 `le` bucket: p95 tính từ aggregate buckets, không trung bình p95.
7. Output labels chỉ có `namespace/service`; không lộ `pod/route/instance`.
8. Rule expression trả empty hoặc evaluation fail: alert nguồn phải phát hiện absence.

## 23. Bài thực hành A — chọn output series theo yêu cầu SLO

**Bối cảnh:** Một service `payments` có 30 Pods, 20 route templates, 4 methods và 6 codes. Tầng trên cần tổng traffic, tỷ lệ 5xx và p95 của service. Còn việc biết route nào lỗi chỉ cần ở leaf.

**Yêu cầu:** chọn những nhóm đầu ra tối thiểu sau:

| Phương án | Dữ liệu publish | Đủ tính 5xx và p95 toàn service? |
|---|---|---|
| A | Chỉ `p95` đã tính tại từng Pod | Không; thiếu histogram distribution |
| B | `total rate` và `5xx rate` theo service | Đủ error SLO; thiếu p95 |
| C | `total rate`, `5xx rate` và histogram bucket rates theo `le` | Đủ error SLO và p95 |
| D | Toàn bộ raw `http_requests_total` và mọi raw hist buckets | Có, nhưng không đạt mục tiêu giảm tầng trên |
| E | Chỉ một `error_ratio`/service và `avg(p95_pod)` | Không đủ gộp toàn cluster/region chính xác |

**Đáp án:** C cho yêu cầu đề bài. Nếu cần cả **mean latency**, thêm histogram `_sum` và `_count` rates (hoặc các thành phần tương đương cho sample type được hỗ trợ). Nếu cần phân tích theo status code, thay profile B bằng output rate theo `code`, có budget.

### 23.1. Chọn nhãn thật sự cần giữ

```text
Raw labels:
cluster, namespace, service, pod, instance, route, method, code, le

Desired service SLO output:
namespace, service;
plus le for bucket rates;
plus external cluster/region identity at federation.
```

**Không đưa `le` vào total request rate** khi đó metric không có bucket dimension; không giữ `pod` nếu parent không có Pod-level SLO.

## 24. Bài thực hành B — tính cardinality và sample reduction

**Dữ kiện:**

```text
8 leaves.
Mỗi leaf có 40 services.
Mỗi service raw HTTP Counter có 60 Pods × 5 routes × 4 methods × 6 codes
Parent chỉ cần 2 output rates/service.
Parent scrape federation mỗi 1 phút.
```

**Câu 1 — raw series theo tích tối đa:**

```text
60 × 5 × 4 × 6 = 7.200 raw series/service.
40 services × 7.200 = 288.000 raw series/leaf.
8 leaves × 288.000 = 2.304.000 raw series toàn bộ các leaf.
```

**Câu 2 — output series tối thiểu:**

```text
2 metrics/service × 40 services × 8 leaves = 640 series.
```

**Câu 3 — samples/s trên parent nếu federation mỗi 60 giây:**

```text
Raw giả định: 2.304.000 / 60 = 38.400 samples/s.
Output:        640 / 60 ≈ 10,67 samples/s.
Tỷ lệ count lý tưởng: 2.304.000 / 640 = 3.600 lần.
```

**Không diễn giải** 3.600 lần thành giảm RSS/bytes/network đúng 3.600 lần. Đây là bài toán **tích tối đa giả định**, cần benchmark scrape payloads/series thực.

**Câu 4 — nếu tầng trên cần giữ 6 codes thay cho 2 rates?**

```text
6 codes/service × 40 services × 8 leaves = 1.920 series.
1.920 / 60 = 32 samples/s.
```

Nhiều hơn profile 2 rates nhưng vẫn nhỏ so với raw; chọn theo nhu cầu phân tích thực tế.

## 25. Bài thực hành C — phát hiện lỗi `avg(error_ratio)`

Hai cluster:

```text
Cluster A: total=5.000 req/s, errors=50 req/s → 1%.
Cluster B: total=100 req/s, errors=10 req/s → 10%.
```

**Sai:** trung bình không trọng số `(1% + 10%)/2 = 5,5%`.

**Đúng:**

```text
Tổng lỗi = 50+10 = 60 req/s.
Tổng traffic = 5.000+100 = 5.100 req/s.
Tỷ lệ chung = 60/5.100 ≈ 1,1765%.
```

PromQL:

```promql
sum(service:http_requests_5xx:rate5m{service="payments"})
/
sum(service:http_requests:rate5m{service="payments"})
```

**Điều kiện:** hai clusters là **hai phạm vi traffic khác nhau**, không phải hai HA replicas cùng scrape một workload. Nếu trùng nguồn, cần dedup trước khi tổng.

## 26. Bài thực hành D — gộp histogram thay vì trung bình p95

Giả sử leaf có **hai Pod** cùng service với classic histogram buckets đã chuyển thành request rates (observations/s):

| Bucket upper bound `le` | Pod A (cumulative/s) | Pod B (cumulative/s) | Tổng service (cumulative/s) |
|---|---:|---:|---:|
| `0.1` giây | 80 | 20 | 100 |
| `0.5` giây | 95 | 60 | 155 |
| `1.0` giây | 100 | 95 | 195 |
| `+Inf` | 100 | 100 | 200 |

**Câu hỏi 1:** Tầng dưới nên xuất các giá trị nào? **Tổng theo từng `le`: 100, 155, 195, 200** cùng labels `namespace/service`, không giữ `pod`.

**Câu hỏi 2:** Với tổng 200 observations/s, mức 95% ứng với cumulative **190 observations/s**. Nó nằm giữa `le=0.5` (155) và `le=1.0` (195). Classic `histogram_quantile` nội suy trong bucket:

```text
0.5 + (190 - 155)/(195 - 155) × (1.0 - 0.5)
= 0.5 + (35/40) × 0.5
= 0.9375 giây (ước lượng).
```

**Đây là ước lượng từ bucket layout**, không khẳng định p95 thực của samples gốc chính xác 0,9375s. Nếu một Pod tính p95 riêng rồi lấy trung bình hai giá trị, kết quả không tương đương p95 của phân phối đã gộp.

**Câu hỏi 3:** Nếu bỏ `le` ở leaf, parent còn tính được quantile không? **Không**; các bucket boundaries đã mất. Phải giữ `le` như một chiều của histogram output.

### 26.1. Đo bằng PromQL ở parent

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    service:http_request_duration_seconds_bucket:rate5m
  )
)
```

Nếu query p95 theo `cluster,service`, thêm `cluster` vào `by(...)`. Không giữ `pod` khi chỉ cần p95 service.

## 27. Bài thực hành E — phát hiện một label làm output phình ra

Một leaf có **20 services**. Mỗi service có **100 route templates** nhưng global dashboard chỉ hỏi tổng requests/s theo service:

**Rule A:**

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

**Rule B:**

```promql
sum by (service, route) (
  rate(http_requests_total[5m])
)
```

**Câu hỏi:** A có tối đa **20 output series** khi mỗi service hiện diện; B có tối đa **2.000 output series** nếu mỗi route/service xuất hiện. Với 10 leaves, chênh lệch là 200 so với 20.000 series ở parent (chưa tính các metric families khác).

**Đáp án:** A phù hợp nếu chỉ cần service traffic. Nếu global team thực sự cần route-level breakdown cho vài service quan trọng, tạo **một rule riêng** với selector allowlist và budget, tránh thay toàn bộ output contract service-level bằng rule B.

### 27.1. Nếu thêm raw `user_id` hoặc `request_id` thì sao?

Nếu output vô tình giữ label không giới hạn, cardinality có thể tăng theo traffic mà không liên quan số replicas. **Không dùng user IDs, email hay session tokens làm metric labels** vì vừa tốn tài nguyên vừa có thể lộ dữ liệu qua federation.

## 28. Bài thực hành F — diễn tập missing data trên một leaf

**Bối cảnh:** Có hai leaves `prod-eu-1` và `prod-us-1`. Sau thay đổi cấu hình, parent `up{job="federate-service-slo",instance="leaf-eu-1:9090"}=1`, nhưng query `service:http_requests:rate5m{cluster="prod-eu-1"}` rỗng.

**Câu hỏi điều tra tuần tự:**

1. Raw metric `http_requests_total` có còn tồn tại tại leaf EU không?
2. Leaf `/api/v1/rules` có nhận rule group `federation-service-slo` không?
3. Rule có đánh giá lỗi, `rate[5m]` có đủ samples, `namespace/service` có thật không?
4. Gọi thẳng `/federate` của leaf EU bằng exact `match[]` có output không?
5. Parent `status/config` có `match[]` đúng tên output, `metrics_path` đúng không?
6. `external_labels.cluster` từ leaf có đúng `prod-eu-1` không?
7. `honor_labels` có giữ nhãn nguồn, có `metric_relabel_configs` ở federation job drop output không?
8. Có timestamp/staleness hoặc sự cố sample limit khiến target vẫn `up=1` ở thời điểm trước nhưng output đã rỗng không?
9. Nếu một output bị mất, **global error ratio** còn tính từ đủ cả hai vùng không?

**Đáp án cốt lõi:** `up=1` không đủ để xác nhận output rules tồn tại và đúng labels. Phải kiểm tra **leaf expression → leaf /federate → parent sample → downstream query**. Nếu EU mất toàn bộ metrics, global ratio chỉ trên US có thể **đẹp giả**; tạm đánh dấu dashboard/report là **partial data**, không đưa kết luận SLO toàn vùng.

## 29. Runbook khi federation hiệu năng kém hoặc sai dữ liệu

### Tình huống A — parent Head series tăng sau đổi rules

1. So `count by(__name__)` của các rule outputs trước/sau.
2. Xem selectors `match[]` có thêm regex rộng không.
3. Đối chiếu output labels; có `route`, `pod`, `instance` hoặc ID động mới không.
4. Kiểm tra có hai HA replicas cùng được scrape thay vì một không.
5. Xem source cardinality và output rule counts tại từng leaf.
6. Giảm nhãn trong expression một cách có chủ đích; không chỉ tăng `scrape_interval`.
7. Đánh giá lại nhu cầu business drill-down và budget trước khi rollout.

### Tình huống B — `/federate` timeout hoặc scrape duration tăng

1. Thu thập target status, `scrape_duration_seconds` và response size.
2. Kiểm tra leaf rule evaluation CPU, TSDB query pressure và số matches.
3. Thu hẹp `match[]`, tránh selectors raw rộng; phân nhóm job nếu cần.
4. Kiểm tra network/TLS/ingress proxy và `scrape_timeout`.
5. Nếu leaf cùng phục vụ nhiều parents, xem số concurrent federation scrapes.
6. Không tăng mọi timeout trước khi biết payload cardinality.

### Tình huống C — output rate sai sau Pod restart

1. Mở raw Counter cho Pod đó tại leaf trước/sau restart.
2. Xem rule có vô tình `rate(sum(counter)[5m:])` không.
3. Sửa thành `sum(rate(counter[5m]))`, giữ scope labels đúng.
4. Test reset bằng `promtool test rules`.
5. So request rate leaf output vs parent sample cùng timestamp.

### Tình huống D — global 5xx ratio giảm đột ngột

1. Kiểm tra có leaf nào down/biến khỏi discovery không.
2. Kiểm tra numerator/denominator còn đủ các cluster không.
3. Xem zero-fill có đang che missing data không.
4. Kiểm tra HA replica double count hoặc dedup rules.
5. Xem sampling/scrape intervals và staleness; rule mới có bị errors không.
6. Không tự tuyên bố “SLO cải thiện” nếu data coverage giảm.

### Tình huống E — p95 toàn vùng khác p95 ở từng leaf

Khác nhau **có thể hợp lý** vì p95 của phân phối gộp không phải trung bình p95 của từng leaf. Tuy nhiên cần:

- So bucket boundaries/`le` có tương thích không.
- Check Counter `rate` trước khi cộng bucket rates.
- Xác nhận leaf output giữ `le` và labels cluster/service hợp lệ.
- Đảm bảo không duplicate HA replicas và không thiếu leaf.
- Nếu native histogram, kiểm tra `scrape_native_histograms`/protobuf và sample types.

## 30. Rollout theo hai giai đoạn, có rollback rõ ràng

**Giai đoạn 1 — publish leaf output song song** (chưa thay parent):

1. Review các truy vấn business/SLO và output contract.
2. Viết recording rules và unit tests, `promtool check rules`.
3. Load lên một leaf/canary; so rule output với phép tổng query raw ngay tại leaf.
4. Theo dõi rule duration, failures, series count, memory và labelsets.
5. Kiểm tra `/federate` exact selectors đúng outputs và external labels.

**Giai đoạn 2 — parent chuyển sang rule-only federation:**

1. Tạo scrape job mới hoặc thay `match[]` theo change window có rollback.
2. Dùng canary parent/datasource nếu cần để so traffic/error ratio/p95 với baseline.
3. Xác nhận output count và sample rate giảm, đồng thời đủ cluster/leaf inventory.
4. Tăng rollout; giữ local leaf raw data để điều tra khi có discrepancy.
5. Sau thời gian xác minh, loại scrape raw không cần thiết khỏi parent.

**Rollback:** khôi phục selector/config cũ hoặc route datasource trước khi chỉ số không đáng tin. Tuy nhiên rollback kéo raw metrics lên lại có thể làm parent quá tải; chuẩn bị **budget và phương án hạn chế scope** thay vì đột ngột federation toàn bộ metrics.

### 30.1. Không kỳ vọng dữ liệu lịch sử tự thay schema

Khi parent đổi từ raw metric names sang recording output names, dữ liệu cũ **vẫn nằm trong TSDB đến khi hết retention**; dữ liệu mới có name/labels khác. Grafana panels và alerting rules phải chuyển query, xử lý khoảng trống chuyển tiếp và không trộn hai định nghĩa với nhau.

### 30.2. Reload cấu hình không đồng nghĩa mọi rule đã OK

Prometheus có thể reload rule files/config ở runtime, nhưng cần kiểm tra logs/config status và rule evaluation thực. Một rule syntax check PASS không chứng minh output có data; một federation scrape success không chứng minh SLO đầy đủ.

## 31. Bảng lỗi thường gặp và biện pháp khắc phục

| Triệu chứng | Nguyên nhân có thể | Bước xử lý trước tiên |
|---|---|---|
| Parent kéo hàng triệu series | `match[]` quá rộng hoặc output giữ Pod/route | Thu hẹp exact rule names, review labels output |
| `/federate` trả 400 | Không có/không đúng `match[]` instant selector | Kiểm tra URL-encoded selectors, không dùng aggregation expression |
| `/federate` HTTP 200 nhưng response rỗng | Rule output không tồn tại/stale/selector sai | Query rule tại leaf, check `/api/v1/rules` |
| Parent `up=1` nhưng không có SLO data | Federation HTTP scrape thành công nhưng rule rỗng | Kiểm tra exact output names và rule execution |
| Parent `up=0` | Timeout, auth, network, scrape limits | Xem target error, TLS, payload/cardinality |
| Nhãn `job` bị đổi | `honor_labels` bỏ mặc định false | Dùng `honor_labels:true` và kiểm tra collisions |
| Nhãn `cluster` không có ở leaf local query | Nó chỉ là external label | Đừng group local theo nhãn chưa tồn tại; kiểm tra federation output |
| Parent xuất hai bản traffic mỗi cluster | Đang kéo hai HA replicas cùng nguồn | Tái thiết kế source choice/dedup, không `sum` mù |
| Ratio toàn vùng sai | `avg` các error ratios | Tổng numerator và denominator rồi chia |
| p95 vùng sai | Trung bình p95 Pod/service | Export/gộp hist buckets, giữ `le` |
| Output tăng mạnh sau deploy exporter | Label động mới bị giữ qua `without` | Review `by`/`without` và metadata output |
| Rule timeouts, misses | Rule quá đắt hoặc query overload | Giảm cardinality nguồn, kiểm tra duration/concurrency |
| Rule group `limit` bị vượt | Tạo nhiều outputs hơn budget | Sửa rules/labels; không coi limit như `topk` |
| Error numerator rỗng khi không có 5xx | Không có 5xx series | Zero-fill dựa trên total nếu đúng policy |
| Error ratio 0 khi leaf mất mạng | Query đã ép missing về 0 | Tách absence/coverage khỏi zero-errors |
| Histogram query trả empty | Thiếu `le` hoặc sample types khác | Kiểm tra classic/native và rule labelsets |
| Native histogram không scrape vào parent | Chưa bật `scrape_native_histograms`/protobuf | Kiểm tra version/protocol và cấu hình |
| Parent rate rất thưa | Federation interval quá dài | Đánh giá freshness trade-off, không thay raw window |
| Parent thấy timestamp cũ | Leaf rule chưa evaluate/nhầm timestamp | Kiểm tra evaluation, `honor_timestamps`, staleness |
| `head_series` parent giảm nhưng traffic alert sai | Bỏ chiều/tử/mẫu quan trọng | Rollback selectors, bổ sung sufficient aggregates |
| Cùng metric name có nhiều output contracts | Đặt trùng `record` của hai profiles | Tách tên/loại bỏ rule trùng, test output schema |

## 32. Những ngộ nhận cần tránh

| Ngộ nhận | Hiểu đúng |
|---|---|
| “Federation tự tính `sum(rate(...))` khi đưa vào `match[]`.” | `match[]` là instant-vector selector; muốn aggregate phải tạo rule trước |
| “Ghi rule trên parent cũng giảm raw data parent ingest.” | Chỉ khi **leaf** tạo outputs và parent chỉ chọn outputs |
| “Tầng trên phải có mọi Pod/route series để tính SLO.” | Chỉ cần các thống kê đủ, không phải mọi chiều |
| “Đưa p95 theo Pod lên rồi lấy `avg` là p95 service.” | Sai; cần histogram buckets/distribution |
| “Error ratio là chỉ số cộng được.” | Sai; giữ rates numerator/denominator |
| “Counter `sum` trước `rate` không ảnh hưởng.” | Sai khi các Counter reset độc lập |
| “Output name có prefix `service:` là tự động bỏ `instance`.” | Không; expression aggregation quyết định nhãn |
| “Tất cả metric có `service` là an toàn để federation.” | Không; selector quá rộng có thể kéo raw metrics |
| “`honor_labels` tạo cluster identity tự động.” | Không; cần external/source labels đúng |
| “External labels luôn có trong local rule evaluation.” | Không, trừ khi labels được đưa vào local samples |
| “Hai HA replicas có thể `sum` như hai clusters.” | Không; sẽ double count nếu dữ liệu trùng |
| “`up=1` chứng minh mọi recording rule tồn tại.” | Không; chỉ chứng minh scrape endpoint thành công |
| “Rule group limit lấy top-N output.” | Không; vượt limit là lỗi, output bị loại |
| “Parent scrape nhanh làm tăng độ phân giải của rule output.” | Không hơn cadence/semantics nguồn; có thể lặp timestamp |
| “Giảm series 100x thì RAM giảm chính xác 100x.” | Không; overhead/CPU/types/GC/caches khác |
| “Federation đồng bộ toàn bộ lịch sử các blocks.” | Không; lấy snapshot instant-series theo lịch scrape |
| “Agent mode leaf có thể chạy local recording rules giống Server.” | Không; chọn Server mode hoặc rule engine khác |
| “Một cluster biến mất sẽ làm error ratio = 100%.” | Không; có thể chỉ thiếu numerator/denominator và tỷ lệ còn lại trông tốt |

## 33. Câu hỏi tự kiểm tra

1. **Hierarchical federation là gì?** Tầng trên scrape **những time series được chọn** từ tầng dưới.
2. **Endpoint dùng để federation?** `/federate` trên Prometheus Server tầng dưới.
3. **`match[]` có được nhận `sum(rate(...))` không?** Không; chỉ instant-vector selectors.
4. **Nhiều `match[]` có quan hệ OR hay AND?** Union/OR của các tập series.
5. **Recording rule giảm dữ liệu parent tốt nhất đặt ở đâu?** Tại leaf trước khi parent scrape.
6. **Khi rule đặt chỉ ở parent nhưng parent vẫn ingest raw series, cardinality parent giảm không?** Không.
7. **Tên `service:http_requests:rate5m` có tự bỏ nhãn Pod?** Không; chỉ aggregation expression.
8. **Đầu ra của `rate(counter)` là Counter nữa không?** Không; là giá trị tốc độ gauge-like.
9. **Vì sao áp `rate` trước `sum`?** Để xử lý Counter resets từng raw series.
10. **Tại sao cần xuất numerator/denominator?** Để gộp ratio đúng theo traffic.
11. **Có tính p95 toàn region bằng trung bình p95 của Pods được không?** Không.
12. **Classic histogram output phải giữ nhãn nào?** `le`, cùng các chiều service/cluster cần phân tích.
13. **Muốn mean latency, xuất gì?** `_sum` rate và `_count` rate hoặc dữ liệu đủ tương đương.
14. **Native histogram federation cần lưu ý gì?** Parent bật `scrape_native_histograms:true` và protocol tương thích.
15. **`global.external_labels.cluster` có tự xuất hiện trong local `sum by(cluster)` không?** Không.
16. **`honor_labels:true` có tác dụng gì?** Giữ labels sample từ leaf nếu xung đột với target labels parent.
17. **Hai HA replicas cùng scrape có nên sum traffic không?** Không nếu dữ liệu trùng; cần source selection/dedup.
18. **Parent `up=1` có bảo đảm rule outputs còn mới?** Không.
19. **Rate window 5m khác parent scrape interval thế nào?** 5m là cửa sổ PromQL của rule; scrape interval quyết định cadence lấy output.
20. **Rule output được parent kéo một phút/lần có bao gồm mọi evaluation 30s không?** Không.
21. **Tại sao không áp `rate` lần nữa trên `...:rate5m`?** Nó đã là rate, không còn Counter raw.
22. **Nếu service không có 5xx series thì numerator luôn bằng zero không?** Không; thường absent, có thể cần zero-fill dựa trên total.
23. **Zero-fill tất cả no-data có rủi ro gì?** Che cluster/target mất tín hiệu, làm SLO đẹp giả.
24. **Vượt `limit` recording rule có giữ một phần output không?** Không theo contract docs: evaluation lỗi, output bị loại.
25. **Metrics nào giúp đánh giá parent nhẹ hơn?** `head_series`, samples appended rate, RSS và scrape samples/duration.
26. **Bài toán 10 leaf × 1.000 outputs, parent scrape 60s có sample rate lý tưởng bao nhiêu?** Khoảng 167 samples/s.
27. **Có thể tiết kiệm cardinality parent nhưng leaf CPU tăng không?** Có, vì leaf phải tính rule.
28. **Một Pod lỗi nhưng service ratio vẫn tốt thì sao?** Giữ Pod-level alert ở leaf hoặc xuất một tín hiệu health riêng.
29. **Một leaf mất dữ liệu có thể làm global ratio tốt giả không?** Có, vì mất cả numerator và denominator của vùng đó.
30. **Bước nghiệm thu cuối là gì?** So tính đúng SLO, label coverage, freshness, series/sample reduction và alert/rollback.

## 34. Checklist trước khi đưa rule-only federation vào production

| Hạng mục | Tiêu chí đạt |
|---|---|
| Truy vấn tầng trên | Đã liệt kê SLO, dashboards, alerts, chủ sở hữu |
| Output contract | Có name, đơn vị, loại đại lượng, labels, windows, cadence |
| Scope nhãn | Chỉ giữ `namespace/service/code/le` theo nhu cầu |
| Nhãn nhạy cảm | Không lộ `request_id`, `user_id`, raw URL trong federation |
| Counter | `rate` trước `sum`, có test reset |
| Ratio | Tử/mẫu được lưu, không trung bình tỷ lệ |
| Mean | Sum/count được lưu, không trung bình mean |
| Histograms | Giữ buckets/`le`, verify sample types |
| Target health | Có expected inventory, không chỉ `sum(up)` |
| Rule engine | Leaf là Prometheus Server hoặc rule engine tương thích |
| Rule files | `promtool check rules` PASS trong môi trường được phép |
| Unit tests | `promtool test rules` kiểm output/labels/zero/no-data |
| Rule performance | Evaluation duration, failures, missed iterations theo dõi |
| Rule limit | Có budget nhưng không dùng limit để cắt partial result |
| Federation selectors | `match[]` chỉ chọn các rule names đã duyệt |
| `honor_labels` | Đã bật và kiểm tra xung đột `job/instance` |
| External labels | `cluster/region` đúng, không trùng ngoài thiết kế |
| HA/dedup | Replicas không bị cộng như hai workloads |
| Sampling | Leaf evaluation, rate window, parent scrape phù hợp SLO |
| Freshness | Có kiểm tra rule output timestamp và missing data |
| Scrape health | `up`, scrape samples/duration và inventory đầy đủ |
| Parent resource | Head series, samples appended/s, RSS và CPU đo trước/sau |
| Leaf resource | Rule evaluation CPU/latency và local TSDB còn budget |
| Downgrade/rollback | Có selector/config cũ và giới hạn capacity an toàn |
| Drill-down | Leaf giữ raw metrics đủ thời gian điều tra |
| Bảo mật | Federation endpoints chỉ mở cho parent được phép |
| Runbook | Có người xử lý khi output stale, thiếu leaf hoặc p95/ratio sai |
| Change record | Ghi phiên bản, rule group, label contract và baseline |

## 35. Mẫu quyết định nhanh: xuất gì, giữ nhãn gì, kéo gì?

| Câu hỏi ở parent | Recording output tại leaf | Nhãn còn lại | Có nên kéo raw metrics? |
|---|---|---|---|
| Service nhận bao nhiêu req/s? | `service:http_requests:rate5m` | `namespace,service` | Không |
| Service có bao nhiêu 5xx/s? | `service:http_requests_5xx:rate5m` | `namespace,service` | Không |
| 5xx ratio toàn region? | Hai output trên, parent tổng tử/mẫu | `region,cluster,service` từ external/source | Không |
| p95 latency dịch vụ? | `service:http_request_duration_seconds_bucket:rate5m` | `namespace,service,le` | Không nếu buckets đủ |
| Mean latency dịch vụ? | `..._sum:rate5m` và `..._count:rate5m` | `namespace,service` | Không |
| Bao nhiêu targets đang up? | `job:targets_up:sum` và `job:targets_seen:count` | `job` + cluster | Không, nhưng cần inventory |
| Pod nào trả lỗi 500? | Giữ raw Counter tại leaf hoặc xuất tín hiệu scoped | `pod/instance` tại leaf | Có thể không cần ở parent |
| Route nào chậm nhất? | Rule riêng theo allowlist route nếu cần | `service,route` có budget | Chỉ khi use case rõ |

**Quy trình ra quyết định:** bắt đầu từ **những câu hỏi thật mà tầng trên phải trả lời**, xác định các thống kê có thể gộp, chọn dimensions thấp nhất đủ ý nghĩa, ghi rule ở leaf, rồi đặt `match[]` chính xác. Nếu không thể tính lại một SLO từ output contract, **đừng loại raw dimension đó trước khi có giải pháp thay thế**.

## 36. Tài liệu tham khảo chính thức

- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): hierarchical/cross-service federation, `/federate`, `match[]` union, `honor_labels`, native histogram notes.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): syntax, rule group interval, output series, evaluation order, limit và lỗi evaluation.
- [Prometheus — Best practices for recording rules](https://prometheus.io/docs/practices/rules/): naming `level:metric:operations`, quy tắc numerator/denominator và aggregation ratios.
- [Prometheus — Rule unit testing](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, input series, PromQL expression tests.
- [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check rules`, `check config` và công cụ kiểm tra.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `honor_labels`, `honor_timestamps`, `external_labels`, `params`, relabeling.
- [Prometheus — PromQL querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant selectors, lookback, offset, sample types/staleness.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `histogram_quantile`, `timestamp`, `absent`.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`, `without`, vector matching, `or` và aggregation semantics.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): cách gộp buckets, quantiles và mean từ sum/count.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): các sample types và cách federation/native histograms hoạt động.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): thiết kế labels/cardinality và dữ liệu nhạy cảm.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB/Head/blocks và tác động ingest/retention.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): so sánh kiến trúc remote write với federation pull.

**Ghi nhớ:** Federation tầng trên chỉ nên **kéo các series đã được recording rules của tầng dưới tổng hợp đúng nghiệp vụ**, không kéo lại toàn bộ raw metrics rồi mới tính `sum/rate`. Lựa chọn output cần giữ **tử số và mẫu số của tỷ lệ**, **sum/count của mean**, **buckets + `le` của classic histogram** và **source identity/coverage** để tránh tính sai SLO. Cấu hình parent dùng **`metrics_path: /federate`, `honor_labels: true` và `match[]` chọn rule names**; kiểm tra end-to-end từ raw metrics → leaf rule → `/federate` → parent query. Thành công phải đạt **cả hai**: giảm cardinality, samples và chi phí ở parent **đồng thời vẫn bảo toàn tính đúng, độ tươi và độ đầy đủ của metrics quan trọng**.
