# Dùng recording rule hoặc dữ liệu tổng hợp khi biểu thức được dùng lặp lại

## Mục tiêu bài học

Một đội SRE có mười dashboard Grafana cùng tính **tỷ lệ HTTP 5xx** của các dịch vụ từ Prometheus. Mỗi dashboard lại tự gửi một biểu thức PromQL dài, tính nhiều `rate()` và `sum by()`, đôi khi khác nhau một vài nhãn hoặc một cửa sổ thời gian. Một dashboard dùng `[5m]`, dashboard khác dùng `$__rate_interval`; một panel gộp các vùng, panel khác vô tình gộp cả production và staging. Kết quả là cùng một câu hỏi “tỷ lệ lỗi của checkout-api hiện tại là bao nhiêu?” nhưng mỗi màn hình lại trả lời khác nhau, tải truy vấn tăng và việc bảo trì khó khăn.

Trong tình huống đó, có thể cân nhắc **recording rule** ở Prometheus/Grafana Mimir (hoặc hệ thống ruler tương thích) để tính trước một biểu thức phổ biến và lưu đầu ra như một **time series mới**, hoặc dùng **dữ liệu đã tổng hợp** từ SQL/ETL/materialized view khi bản chất nguồn phù hợp hơn với bảng và khoảng thời gian được chuẩn hóa.

Tuy nhiên, recording rule không phải “cache kỳ diệu” giúp mọi truy vấn nhanh hơn mà không phải trả giá. Nó **chuyển chi phí tính toán từ lúc đọc sang lúc đánh giá định kỳ**, bổ sung các series được lưu, có độ trễ cập nhật và có thể làm mất dimensions nếu tổng hợp quá sớm. Khi chọn sai mức tổng hợp, dashboard có thể đẹp và nhanh nhưng không còn đủ dữ liệu để điều tra một route, region hoặc một nhóm request bất thường.

Bài thuộc chương **Hiển thị metric**, module `OBSERVABILITY_VISUALIZATION_GRAFANA`. Module tập trung thiết kế dashboard Grafana truy vấn và trực quan hóa **metrics, logs, traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài học, bạn có thể:

1. Nhận diện biểu thức được sử dụng lặp lại và xác định khi nào nên để query trực tiếp, khi nào chuyển thành **recording rule** hoặc bảng tổng hợp.
2. Giải thích đường đi **raw metric → rule evaluation → recorded series → Grafana query** và sự khác nhau với panel transformation.
3. Thiết kế Prometheus rule groups có `record`, `expr`, `interval` và các labels với ngữ nghĩa rõ ràng.
4. Giữ đúng **metric type, rate window, unit, label set và grain** khi precompute các requests/s, errors/s, ratios hoặc histogram buckets.
5. Tránh những lỗi tính toán phổ biến như **trung bình các tỷ lệ**, **trung bình p95**, gộp nhầm environment và dùng `sum` cho dữ liệu không cộng được.
6. Đánh giá **performance, query frequency, storage/cardinality, độ mới và độ trễ evaluation** trước khi tối ưu.
7. Tái sử dụng recorded metrics trong Time series, Stat, Table, alerts và drill-down trên Grafana.
8. Phân biệt recording rules của Prometheus/Mimir với **Grafana alert rules**, annotations, transformations và query caching.
9. Xây dựng bảng tổng hợp SQL/materialized view, hiểu refresh, buckets, late-arriving events và đặc tính dữ liệu nguồn.
10. So raw expression với recorded series trong Explore/Query inspector, triển khai an toàn và kiểm thử hồi quy qua provisioning.

> **Nguyên tắc:** Tối ưu chỉ có giá trị khi dữ liệu sau tổng hợp vẫn trả lời **đúng cùng một câu hỏi**. Ghi trước một phép tính sai, thiếu nhãn hoặc có time window khác chỉ làm cho sai số được tái sử dụng rộng hơn.

---

## 1. Vì sao biểu thức dùng lặp lại là dấu hiệu cần xem lại kiến trúc truy vấn?

Một phép tính có thể được sao chép vào:

- Dashboard tổng quan hệ thống.
- Dashboard chi tiết từng service.
- Panel tỷ lệ lỗi theo region.
- Bảng xếp hạng Top services có lỗi.
- Dashboard SLI/SLO và error budget.
- Trang tổng hợp on-call.
- Một số alert rules dùng cùng định nghĩa tỷ lệ lỗi.
- Một dashboard so sánh trước/sau deployment.

Khi có nhiều người cùng sửa từng biểu thức riêng lẻ, ba vấn đề xuất hiện:

**1. Chi phí lặp lại:** Nhiều truy vấn gần giống nhau bắt nguồn từ cùng một lượng dữ liệu, nhất là khi range dài, nhiều series, nhiều service và refresh thường xuyên.

**2. Lệch định nghĩa:** Một nơi dùng HTTP status `5..`, nơi khác dùng `4..|5..`; một nơi giữ label `region`, nơi khác bỏ; một nơi tính error rate theo tất cả requests, nơi khác chỉ lọc traffic công khai.

**3. Khó kiểm chứng:** Khi số liệu không khớp, phải lần theo hàng loạt dashboard JSON, variables, transformations, panel queries và alert rules để xác định biểu thức nào là “nguồn chân lý”.

Một recording rule hoặc tầng dữ liệu tổng hợp có thể giúp **chuẩn hóa công thức và giảm phép tính lặp**, nhưng cần phân biệt *tái sử dụng định nghĩa* với *áp cùng công thức cho mọi nhu cầu*. Dashboard điều tra chi tiết vẫn có thể cần raw series.

### 1.1. Sơ đồ so sánh

```mermaid
flowchart TB
  M["Prometheus / Metrics backend<br/>http_requests_total"] --> D1["Dashboard A<br/>rate + sum + ratio"]
  M --> D2["Dashboard B<br/>rate + sum + ratio"]
  M --> D3["Dashboard C<br/>rate + sum + ratio"]
  M --> A1["Rule alerting<br/>rate + sum + ratio"]

  M --> R["Recording rule group<br/>tính biểu thức chuẩn theo lịch"]
  R --> S["Recorded series<br/>service:http_requests_5xx:ratio5m"]
  S --> G1["Dashboard A / B / C<br/>truy vấn series đã tính"]
  S --> A2["Alert evaluation<br/>nếu logic phù hợp"]
  M --> X["Explore raw metrics<br/>drill-down khi điều tra"]
```

Các nhánh trên minh họa **hai cách thiết kế**, không phải khuyến nghị vừa giữ toàn bộ query lặp vừa thêm rule cho mọi nơi. Recording rule chỉ giúp giảm tải đọc nếu các nơi sử dụng thực sự chuyển sang dữ liệu đã ghi trước.

### 1.2. Trước tiên phải hiểu ý nghĩa phép tính

“Có biểu thức giống nhau” chưa đủ. Hãy hỏi:

- Nó đang dùng để hiển thị **rate**, **count**, **ratio**, **quantile** hay **gauge**?
- Cửa sổ `[5m]` hay `[1h]` là một phần của định nghĩa không?
- Số liệu theo service, region hay instance?
- Có yêu cầu dữ liệu mới tức thời, hay chấp nhận độ trễ 30–60 giây?
- Cần query theo thời gian bất kỳ hay theo các samples được recording rule lưu?
- Có nguồn metrics nào bị sampling, drop hoặc stale?
- Ai sở hữu định nghĩa và review khi instrumentation thay đổi?

Không ghi trước `sum` của metric khi chưa biết liệu cộng metric đó có đúng về mặt toán học.

---

## 2. Ba lựa chọn chính và một số phương án bổ trợ

| Giải pháp | Nơi thực hiện tính toán | Ưu điểm | Đổi lại |
| --- | --- | --- | --- |
| **PromQL trực tiếp** | Prometheus/Mimir tại thời điểm query | Linh hoạt, luôn thay đổi filters/window được | Có thể lặp biểu thức và tốn tài nguyên khi nhiều query |
| **Recording rule** | Prometheus/Mimir ruler theo `interval` | Tái sử dụng, thống nhất định nghĩa, truy vấn kết quả đơn giản | Thêm series/storage, độ trễ, mất dimensions nếu tổng hợp |
| **SQL materialized view / bảng tổng hợp** | Database, ETL/streaming processor | Chủ động schema, buckets, join với nghiệp vụ, tối ưu dữ liệu lớn | Cần refresh/ingest jobs, kiểm soát late data và nguồn |
| **Grafana transformations** | Lớp hiển thị của panel | Nhanh để thử nghiệm, linh hoạt cho bảng cụ thể | Không tạo shared persistent metric, có thể lặp và tốn tải |
| **Backend query cache** | Tùy data source/kiến trúc | Giảm chi phí cho truy vấn lặp trùng mà không thay công thức | Cache invalidation, hit rate, TTL, không chuẩn hóa ngữ nghĩa |
| **Query refactoring / variables / library panels** | Dashboard/Grafana | Giảm sao chép cấu hình và lệch cách hiển thị | Không nhất thiết giảm chi phí chạy biểu thức ở backend |

**Recording rule và materialized view không phải cùng một công cụ.** Một cái lưu **time series từ phép tính PromQL**, cái kia lưu **bảng dữ liệu hoặc aggregates có schema quan hệ**. Lựa chọn dựa vào nguồn, kiểu dữ liệu và yêu cầu phân tích.

### 2.1. Khi nào cứ để PromQL trực tiếp?

- Chỉ một panel hoặc truy vấn nhẹ dùng biểu thức.
- Người xem cần thay đổi **rate window** linh hoạt giữa `1m`, `5m`, `1h`.
- Người điều tra cần lọc tới các labels chi tiết không thể dự đoán trước.
- Dữ liệu cần mới ở từng evaluation time khi người dùng nhấp Explore.
- Biểu thức thử nghiệm chưa có định nghĩa/ownership ổn định.
- Chi phí của recording rule lớn hơn lợi ích đọc.

### 2.2. Khi nào nên cân nhắc recording rule?

- Nhiều dashboards và alerts sử dụng **cùng một phép tính ổn định**.
- Biểu thức nặng do xử lý nhiều series/histogram buckets.
- Query latency ảnh hưởng trải nghiệm, đã đo thấy ở backend.
- Cần chuẩn hóa SLI thành một metric dễ đọc, đúng nhãn và unit.
- Có khả năng vận hành rule evaluator, giám sát rule health và quản lý GitOps.
- Có thể xác định **grain/labels đầu ra** và budget cardinality.

### 2.3. Khi nào nên cân nhắc bảng tổng hợp?

- Nguồn gốc là **events hoặc transactional rows** trong SQL.
- Muốn tổng hợp theo buckets 1 phút/5 phút với logic nghiệp vụ riêng.
- Có nhu cầu join với inventory, tài khoản, đơn hàng hoặc bảng dimension.
- Truy vấn COUNT/GROUP BY trên hàng tỷ events quá tốn kém để đọc trực tiếp.
- Chấp nhận refresh/batch/streaming delay theo hợp đồng rõ.
- Cần kiểm tra consistency, backfill và late-arriving events.

### 2.4. Điều không nên ghi trước

Không mặc định recording rule phù hợp với:

- Log text gốc, traces gốc hoặc payload nhạy cảm.
- Các truy vấn ad hoc biến đổi liên tục theo nhân viên on-call.
- Mọi tổ hợp label `service×pod×route×status×region×customer`.
- Các query chỉ chạy một lần mỗi tuần và rất nhẹ.
- Tính p95 từ các p95 khác khi mất histogram gốc.
- Các giá trị ước lượng không có contract về denominator hoặc sample population.

---

## 3. Recording rule trong Prometheus thực sự làm gì?

Prometheus **recording rule** đánh giá một biểu thức PromQL theo lịch và ghi các kết quả thành những time series mới có tên metric do bạn đặt.

Ví dụ nguồn:

```text
http_requests_total{
  environment="prod",
  service="checkout-api",
  instance="pod-a",
  status="200"
}
```

Rule có thể tính:

```promql
sum by (environment, service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

và lưu kết quả dưới tên:

```text
service:http_requests:rate5m{
  environment="prod",
  service="checkout-api"
}
```

Một dashboard sau đó có thể query:

```promql
service:http_requests:rate5m{
  environment="prod",
  service="checkout-api"
}
```

Những điểm cần nhớ:

1. **Rule không đổi counter gốc.** Nó tạo series mới từ kết quả tính.
2. **Rule không phải cảnh báo.** Không có `alert:` condition, notification policy hay contact point chỉ vì có `record:`.
3. **Rule không chạy theo việc mở dashboard.** Nó chạy theo lịch evaluator.
4. **Series mới không nhất thiết có tất cả labels gốc.** Labels không nằm trong `by(...)` có thể bị loại.
5. **Nguồn có thể thiếu series**, làm recorded metric thiếu hoặc có NaN tương ứng.
6. **Dữ liệu recorded có độ mới riêng** phụ thuộc evaluation interval, rule health, ingestion và thời điểm query.
7. **Không tự động truy cập từ mọi data source.** Grafana phải query nơi lưu/đọc được các series đã ghi.

### 3.1. Lộ trình dữ liệu

```mermaid
flowchart LR
  E["Exporter / app<br/>counter, histogram, gauge"] --> S["Prometheus scrape / ingest"]
  S --> TSDB["Raw time series"]
  TSDB --> R["Rule evaluator<br/>mỗi 30s / 1m"]
  R --> REC["Recorded time series<br/>tên mới + labels đầu ra"]
  REC --> Q["Grafana datasource query"]
  Q --> P["Time series / Stat / Table"]
  REC --> AL["Alert rule sử dụng kết quả<br/>nếu đã kiểm thử freshness"]
  TSDB --> EX["Explore raw series<br/>khi cần drill-down"]
```

Với Mimir/ruler hoặc kiến trúc remote-write, đường ingest/storage cụ thể khác nhau. Không giả định Grafana đọc được metric recorded nếu rule viết vào một tenant/backend khác với datasource mà panel đang dùng.

### 3.2. Tên metric mới là hợp đồng

Tên:

```text
service:http_requests:rate5m
```

nói rằng đây là **HTTP request rate đã tổng hợp theo service với cửa sổ 5 phút**. Dấu `:` thường dùng trong quy ước đặt tên recording rules, nhưng tên phải được kiểm tra tuân thủ metric naming convention của backend.

Không đặt tên `http_requests_total` cho giá trị đã qua `rate` vì tên `_total` thường gợi ý một counter. Một recorded output của `rate` không được diễn giải như counter có thể áp `rate()` lần nữa theo thói quen.

### 3.3. Metric type và phép toán

| Dữ liệu nguồn | Phép toán thường hợp lý | Không nên làm |
| --- | --- | --- |
| Counter `http_requests_total` | `rate`, `increase`, tổng các rates theo chiều cần | `rate(rate(...))` như counter; cộng rates khác unit |
| Gauge queue depth | Tổng hoặc max theo đối tượng nếu có nghĩa | `rate` mà không có định nghĩa tốc độ thích hợp |
| Histogram classic `_bucket` | `rate` rồi sum các bucket rates giữ `le` | Trung bình p95 đã tính từng pod |
| Duration sum/count | `sum(rate(_sum)) / sum(rate(_count))` | Trung bình đơn giản các averages không trọng số |
| Tỷ lệ lỗi | Numerator rate / denominator rate cùng scope | Sum các ratios hoặc trộn mẫu số |
| Distinct users per shard | Cần định nghĩa distinct/sketch thích hợp | Cộng các distinct counts có overlap |
| Log line count | Đếm log lines theo window | Gọi đó là HTTP request count nếu chưa mapping |

---

## 4. Bắt đầu với định nghĩa metrics chuẩn hóa

Để làm ví dụ nhất quán, giả sử ứng dụng phát counter:

```text
http_requests_total{
  environment="prod",
  service="checkout-api",
  instance="checkout-api-pod-a",
  status="500"
}
```

Các labels `environment`, `service`, `instance`, `status` chỉ là **schema ví dụ**. Trên hệ thống khác, label code có thể là `code`, `status_code` hoặc `http_status`; phải xem raw metric trước khi sao chép query.

### 4.1. HTTP requests/s

```promql
sum by (environment, service) (
  rate(
    http_requests_total{environment="prod"}[5m]
  )
)
```

Ý nghĩa: tổng số **HTTP requests/giây** theo service và environment, ước lượng từ các counter samples trong cửa sổ 5 phút.

### 4.2. HTTP 5xx requests/s

```promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
```

Ý nghĩa: số HTTP 5xx requests/giây theo cùng grain.

### 4.3. Error ratio

```promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

Giả sử hai vế có samples hợp lệ, cùng scope và mẫu số dương, tỷ lệ là **fraction 0–1**. Với `0.038`, Grafana chọn Unit **Percent (0.0–1.0)** sẽ hiển thị `3.8%`.

### 4.4. Không nhầm Error ratio với Error rate

- **Error rate:** `5xx requests/second`, ví dụ 3.8 req/s.
- **Error ratio:** `5xx / all requests`, ví dụ 0.038 hay 3.8%.
- **Error count:** số requests lỗi trong một khoảng, ví dụ 150 trong 5 phút.

Tên `error_rate` có thể gây mơ hồ giữa ratio và rate. Ở recording rules, hãy đặt tên và mô tả giúp người khác biết thang đo, đơn vị và mẫu số.

### 4.5. Dữ liệu 0 và series bị thiếu

Nếu exporter chỉ sinh `status="500"` sau lần lỗi đầu tiên, numerator có thể **thiếu series**, chứ không phải có numeric zero. Khi thực hiện phép chia, kết quả có thể không tạo series cho service đó.

Không tự kết luận `missing numerator = 0%` cho mọi hệ thống. Phải kiểm tra:

- Counter được khởi tạo đủ trạng thái không?
- Scrape/target health có bình thường không?
- Denominator có traffic không?
- Bộ lọc `status=~"5.."` đúng instrumentation không?
- Null/missing cần được hiển thị hoặc cảnh báo riêng như thế nào?

---

## 5. Thiết kế rule group và ba recording rules tái sử dụng

Một mô hình hay dùng là ghi trước **hai thành phần cơ sở** và có thể ghi thêm ratio khi rất nhiều nơi sử dụng.

### 5.1. YAML Prometheus rules minh họa

```yaml
groups:
  - name: service-http-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (environment, service) (
            rate(
              http_requests_total{environment="prod"}[5m]
            )
          )

      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (environment, service) (
            rate(
              http_requests_total{
                environment="prod",
                status=~"5.."
              }[5m]
            )
          )

      - record: service:http_requests_5xx:ratio5m
        expr: |
          service:http_requests_5xx:rate5m{
            environment="prod"
          }
          /
          service:http_requests:rate5m{
            environment="prod"
          }
```

Đây là **ví dụ rule file Prometheus**, chưa có nghĩa nó đang được nạp hoặc có thể import trực tiếp vào mọi Mimir/Grafana UI. Khi dùng một ruler khác, cấu trúc API và cấu hình rule namespaces/groups có thể khác.

### 5.2. Mục đích của từng rule

| Rule | Đơn vị | Grain | Tái sử dụng |
| --- | --- | --- | --- |
| `service:http_requests:rate5m` | requests/s | environment, service | Traffic panel, ratio denominator |
| `service:http_requests_5xx:rate5m` | errors/s | environment, service | Error traffic, ratio numerator |
| `service:http_requests_5xx:ratio5m` | Fraction 0–1 | environment, service | Error ratio panels, một số alerts |

Lưu ý tên `ratio5m` cho biết **cửa sổ đo**, nhưng không tự nói rằng result mới nhất sẽ có tại đúng thời điểm `now`.

### 5.3. Về thứ tự trong rule group

Trong Prometheus rule group, các rules thường được đánh giá tuần tự theo cấu hình; điều này có thể cho phép rule sau tham chiếu recording rule trước trong cùng group theo semantics phiên bản hỗ trợ. Tuy nhiên cần xác minh **thứ tự đánh giá, group interval, rule failures và dữ liệu đầu vào có sẵn** tại backend thật.

Nếu cần giảm phụ thuộc giữa rules trong cùng vòng, có thể viết ratio trực tiếp từ raw expression; đánh đổi là lặp phép tính. Quyết định dựa trên khả năng vận hành và đo chi phí, không chỉ muốn YAML ngắn nhất.

### 5.4. Vì sao chọn `interval: 30s`?

Đây là con số **minh họa**, không phải ngưỡng mặc định tốt cho mọi hệ thống. Chọn interval dựa trên:

- Scrape interval và data availability.
- Backend query latency.
- Thời gian ingest/remote-write.
- Mức mới cần có cho dashboard và alerts.
- Số rules và số series đầu ra.
- Khả năng thực hiện evaluation trước kỳ tiếp theo.
- Mức chi phí storage.

Nếu scrape 60 giây mà rule đánh giá mỗi 5 giây, nhiều evaluations có thể dùng cùng samples cũ; điều đó không tạo thêm thông tin. Nếu rule đánh giá mỗi 10 phút, Stat “hiện tại” có thể chậm hơn yêu cầu của on-call.

### 5.5. Kiểm tra syntax không đồng nghĩa kiểm tra ngữ nghĩa

Với Prometheus, có thể dùng trình kiểm tra rules phù hợp với môi trường, ví dụ:

```bash
promtool check rules service-rules.yml
```

Đây là **lệnh tham khảo để người vận hành dùng trong pipeline được cho phép**, không phải lệnh đã được chạy trong bài. Kiểm tra YAML/PromQL hợp lệ **không** chứng minh query đúng service scope, label set, denominator hay alert behavior.

---

## 6. Đặt tên, labels và ownership cho recorded metrics

### 6.1. Một quy ước tên metric

Có thể theo dạng:

```text
<aggregation-scope>:<base-metric>:<operation-and-window>
```

Ví dụ:

```text
service:http_requests:rate5m
service:http_requests_5xx:rate5m
service:http_requests_5xx:ratio5m
service_region:http_requests:rate5m
service:http_request_duration_seconds_bucket:rate5m
```

Không có một quy ước tên duy nhất bắt buộc cho mọi tổ chức. Điều quan trọng là **người đọc đoán được granularity, unit và phép tính**, còn tài liệu contract ghi chi tiết.

### 6.2. Giữ những labels cần cho quyết định

Rule:

```promql
sum by (environment, service) (
  rate(http_requests_total[5m])
)
```

giữ `environment` và `service`, loại các labels khác như `instance`, `status`, `route` nếu có.

Điều đó đúng nếu câu hỏi là:

> “Tổng requests/s của mỗi service trong mỗi environment?”

Nhưng sai nếu dashboard cần một đường riêng **theo region**, hoặc alert cần route đến **region owner**.

### 6.3. Tổng hợp không thể đảo ngược

Một series sau `sum by(service)` **không chứa thông tin phân rã theo pod/status**. Grafana transformations hoặc display names không thể dựng lại thông tin đã bị bỏ.

Giải pháp thiết kế hai tầng:

1. Ghi trước metric service-level cho Overview/SLO.
2. Giữ raw metrics để Explore/drill-down.
3. Nếu region-level cũng dùng nhiều, cân nhắc recording rule riêng `by(environment,service,region)`.
4. Chỉ thêm tầng mới khi có nhu cầu và ngân sách cardinality.

### 6.4. Đừng giữ tất cả labels “để sau này dùng”

Nếu nguồn có:

```text
environment × service × instance × route × status × region × customer_id
```

thì ghi lại gần như nguyên cardinality không còn là tổng hợp hiệu quả. Thậm chí bổ sung recorded series cho từng tổ hợp có thể làm storage và query cost tăng.

Đặc biệt nên tránh các labels biến động mạnh:

- Raw request path chứa IDs.
- `user_id`/`customer_id` nếu không có yêu cầu và quyền.
- `trace_id`.
- `request_id`.
- UUID theo request.
- Dynamic deployment/pod IDs khi mục tiêu chỉ là service.

### 6.5. Không đổi nghĩa một label

Nếu source `environment` có prod/staging, đừng gắn static label `environment="prod"` lên một rule đang aggregate **cả hai** môi trường. Điều đó biến dữ liệu staging thành series được gắn nhãn production.

Labels bổ sung qua rule configuration chỉ nên dùng khi contract nguồn xác nhận đúng. Các labels có thể override/collide với output labels tùy backend; phải kiểm chứng giá trị cuối.

### 6.6. Rule owner và version

Một recorded metric dùng bởi mười dashboards nên có:

- **Owner team**.
- Query definition và mục đích.
- Nguồn instrumentation.
- Đơn vị output.
- Label contract.
- Rate/evaluation windows.
- Data source/tenant chứa kết quả.
- Độ mới kỳ vọng.
- Chính sách thay đổi/deprecation.

Nếu cần đổi grain hoặc semantics, cân nhắc **tên metric mới** hoặc migration có version thay vì âm thầm thay công thức khiến mười dashboards tính toán khác trước.

---

## 7. Dùng recorded metric trong Grafana

Sau khi rule evaluator lưu series và datasource có thể truy cập kết quả, một panel chỉ cần query metric mới.

### 7.1. Time series lỗi HTTP 5xx

```promql
service:http_requests_5xx:ratio5m{
  environment="prod",
  service=~"${service:regex}"
}
```

Ở đây:

- `${service:regex}` là **Grafana dashboard variable interpolation**, chỉ có trong Grafana query context phù hợp.
- Recording rule **không chứa** `$service` của người dùng.
- Unit: **Percent (0.0–1.0)**.
- Display name nên thể hiện service hoặc label tương ứng.
- Có thể thêm threshold màu 2%/5% để trực quan hóa, nhưng threshold **không tự là alert rule**.

### 7.2. Panel theo region

Nếu recorded metric chỉ có `service,environment`, không thể chọn `region` trong panel và kỳ vọng truy vấn phản ánh dữ liệu từng region. Cần:

- Query trực tiếp raw metrics với `region`.
- Hoặc tạo một recorded metric riêng có `region` trong labels.
- Hoặc hiển thị “Toàn bộ regions” và tránh cung cấp một filter region vô hiệu.

**Tránh lừa người xem bằng dropdown vẫn tồn tại nhưng dữ liệu đã mất dimension.**

### 7.3. Stat tóm tắt

Một Stat có thể dùng recorded ratio kết hợp Reduce **Last** hoặc **Last (not null)**. Cần kiểm tra:

- Series có giá trị gần hiện tại không?
- Rule evaluation có bị trễ hoặc fail không?
- Panel đang xem evaluation time nào?
- Một giá trị quá cũ có bị giữ lại và tô xanh không?
- Nếu nhiều services, Stat đang trả một field hay chọn đúng service?

**Last (not null) không bảo đảm freshness.**

### 7.4. Table xếp hạng

```promql
topk(
  10,
  service:http_requests_5xx:ratio5m{
    environment="prod"
  }
)
```

Query trên chọn **Top 10 ratios trong vector** tại thời điểm đánh giá. Nếu nhiều service không có traffic, ratio không hữu hạn hoặc numerator không có series, kết quả không phải “Top 10 trong tất cả services kỳ vọng”.

Nếu hiển thị Table snapshot, có thể dùng query Instant tùy datasource/panel. Với Time series range, `topk(10, ... )` được đánh giá ở từng step nên tập service có thể thay đổi theo thời gian.

### 7.5. Kết hợp traffic để không gây hiểu nhầm

Một service có 100% lỗi với 1 request và service khác có 4% lỗi với 100.000 requests có tác động khác nhau. Trong Table nên hiển thị cùng:

- Error ratio fraction.
- HTTP 5xx requests/s.
- Total requests/s.
- Service/region/team.
- Data freshness và health khi có.

Nếu ghép fields bằng Transformations, giữ cùng grain/time và kiểm tra null/cardinality. Recording rule không tự bảo đảm Join by field trong Grafana luôn đúng.

### 7.6. Data links đến chi tiết

- Click service trong Table → dashboard service details.
- Click spike ratio → Explore/Loki logs trong time range tương ứng.
- Từ log có trace ID → Tempo trace.
- So deploy annotations trước/sau spike.

**Recorded ratio vẫn là metric tổng hợp**; nó không có một trace ID duy nhất cho mọi HTTP requests được đếm.

---

## 8. Recording rule và alert rule là hai khái niệm độc lập

| Loại rule | Đầu ra | Mục đích |
| --- | --- | --- |
| **Recording rule** | Một hoặc nhiều recorded time series | Tái sử dụng phép tính, chuẩn hóa metric và giảm query cost đọc |
| **Alerting rule** | Alert instances/states theo condition | Phát hiện điều kiện bất thường và phục vụ notification |
| **Dashboard panel threshold** | Màu/hiển thị | Hỗ trợ con người đọc nhanh, không tự alert |
| **Annotation query** | Markers/regions trên dashboard | Gắn ngữ cảnh sự kiện, không tự alert |

Một alerting rule **có thể** dùng recorded metric làm đầu vào:

```promql
service:http_requests_5xx:ratio5m{environment="prod"} > 0.05
```

Nhưng chỉ so ngưỡng chưa đủ:

- Có đủ traffic không?
- Source có missing/error không?
- Độ mới của recorded series có đủ không?
- Alert có pending/recovery policy không?
- Labels và routing có đúng owner không?
- Các rules có cùng interval/window theo ý định không?

### 8.1. Chênh lệch về độ mới ảnh hưởng alert

Giả sử:

- Raw counter scrape mỗi 15 giây.
- Recording rule evaluate mỗi 60 giây.
- Alert rule evaluate mỗi 30 giây từ recorded metric.

Alert có thể đánh giá **cùng recorded sample nhiều lần**, không nhất thiết có tín hiệu mới mỗi 30 giây. Điều này có thể làm trì hoãn phát hiện hoặc khiến operator hiểu sai thời điểm bắt đầu điều kiện.

Phải xem tổng độ trễ từ **source measurement → ingest → recording evaluation → alert evaluation**. Không chỉ so một cấu hình interval.

### 8.2. Đừng vô tình tạo vòng phụ thuộc

Nếu recording rule A đọc metric từ một remote system mà chính nó phụ thuộc vào rule B, và B lại dùng A, có thể tạo một cấu trúc phụ thuộc không hợp lệ hoặc khó xác định. Thiết kế dependency graph rõ, tránh vòng và kiểm tra failed evaluations.

### 8.3. Grafana-managed recording rules có thể khác Prometheus rule files

Khả năng tạo/điều phối recording rules trong Grafana UI, Prometheus/Mimir ruler và các loại nguồn khác phụ thuộc phiên bản và deployment. Không mặc định **nút tạo alert rule trong Grafana** tương đương việc cài Prometheus recording rule.

Xác định rõ **nơi evaluator chạy và nơi recorded series được lưu**, rồi cấu hình đúng loại rule bằng công cụ hiện có.

---

## 9. Cửa sổ thời gian của metric khác lịch đánh giá rule

### 9.1. Ba thời gian thường bị trộn lẫn

| Tham số | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Rate window** | `[5m]` | Dữ liệu counter trong 5 phút dùng tính mỗi sample |
| **Rule evaluation interval** | `30s` | Cứ 30 giây evaluator tạo output mới nếu đánh giá thành công |
| **Dashboard query step/resolution** | `1m` hoặc tùy phạm vi | Những thời điểm mà frontend/backend lấy mẫu từ recorded series để vẽ |

Chúng **không cùng vai trò**.

Một recording metric tên `:rate5m` có thể tạo sample mỗi 30 giây, còn dashboard query mỗi 2 phút trên range dài. Người xem có thể không nhìn thấy mọi sample, nhưng rule vẫn tính theo cửa sổ 5 phút.

### 9.2. Rate window không phải “Last 5 minutes” của dashboard

Một dashboard đang hiển thị 24 giờ, mỗi điểm `service:http_requests:rate5m` là một giá trị ước lượng dựa trên **5 phút dữ liệu trước evaluation time của điểm đó**.

Đừng SUM 2880 samples rate5m của một ngày rồi gọi kết quả là số requests trong ngày. Các cửa sổ chồng lấn nhau; rate samples có đơn vị requests/giây, không phải counts.

### 9.3. Lịch evaluation và giá trị mới nhất

Một rule chạy mỗi phút có thể:

- Vừa tạo sample tại 14:05:00.
- Người dùng mở dashboard lúc 14:05:45.
- Sample mới nhất vẫn là giá trị 14:05:00.
- Nguồn raw counter có thể đã có thông tin mới tới 14:05:30.

Chênh lệch này là **độ mới dự kiến do kiến trúc**, không nhất thiết là lỗi.

### 9.4. Evaluation duration

Nếu một rule group mất 80 giây để đánh giá nhưng interval là 30 giây, hệ thống có nguy cơ bị trễ/missed evaluations hoặc chồng áp lực lên backend, tùy implementation. Cần theo dõi **rule evaluation duration, failures, missed iterations và số output series**.

Không đặt interval ngày càng ngắn chỉ để có nhiều datapoints khi backend không đáp ứng nổi.

### 9.5. Cache, downsampling và recording rule

- **Recording rule:** Chủ động tính sẵn một biểu thức theo lịch, ghi series mới.
- **Query cache:** Tái dùng kết quả trước của query theo cơ chế TTL/key; không nhất thiết tạo metric mới.
- **Downsampling:** Lưu/hiển thị dữ liệu ở độ phân giải thấp hơn cho lịch sử dài; ý nghĩa có thể khác query raw.
- **Dashboard aggregation/Reduce:** Tính toán phục vụ giao diện, không nhất thiết persistent.

Không gọi mọi cơ chế này là “recording rule” và không coi chúng có cùng semantics về freshness hay unit.

---

## 10. Tính toán đúng: tỷ lệ từ tử số và mẫu số

### 10.1. Sai lầm: trung bình các tỷ lệ theo pod

Ví dụ hai pods:

| Pod | Requests trong 5 phút | Errors trong 5 phút | Error ratio |
| --- | ---: | ---: | ---: |
| pod-a | 100 | 10 | 10% |
| pod-b | 900 | 9 | 1% |

Nếu lấy trung bình các ratios:

\[
(10\% + 1\%) / 2 = 5.5\%
\]

Nhưng tỷ lệ lỗi thực của toàn service:

\[
(10+9)/(100+900)=19/1000=1.9\%
\]

**5.5% là sai** nếu mục tiêu là tỷ lệ trên toàn bộ requests.

### 10.2. Nguyên tắc: cộng thành phần rồi mới chia

PromQL chính xác về cấu trúc:

```promql
sum by (environment, service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (environment, service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

Không dùng:

```promql
avg by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
  /
  rate(http_requests_total[5m])
)
```

như giải pháp mặc định: nhãn status có thể khiến vector matching không tạo cặp, và kể cả tính được ratio per pod thì avg không trọng số có thể sai về service-level population.

### 10.3. Nên ghi trước tử và mẫu không?

Có lợi ích:

- Reuse requests/s cho traffic panels.
- Reuse errors/s cho error count/rate panels.
- Ratio tính từ hai đại lượng cùng grain.
- Dễ debug vì có thể so numerator/denominator độc lập.
- Có thể điều kiện traffic floor cho alerts.

Nhưng nếu chỉ cần ratio và không nơi nào dùng các components, ghi cả ba series có thể tăng storage mà không có ích tương xứng. Đo nhu cầu thực tế trước.

### 10.4. Counter reset và `rate()`

Counters có thể reset sau restart. PromQL `rate`/`increase` được thiết kế xử lý counter resets theo semantics của Prometheus; đừng thay `rate` bằng phép lấy `last-first` thủ công trong một SQL join của counter snapshots rồi coi tương đương.

### 10.5. Mẫu số bằng 0 hoặc thiếu

Nếu denominator = 0, ratio không xác định về mặt SLI. Nếu numerator missing, vector result có thể absent. Chính sách hiển thị và alert phải khác giữa:

- Không có requests.
- Không có metrics.
- Có requests và số lỗi quan sát bằng 0.
- Metric instrumentation không sinh series lỗi khi chưa có lỗi.

Đừng dùng `clamp_min(denominator,1)` theo thói quen để ép tỷ lệ thành 0 khi không có traffic; điều đó có thể thay đổi câu hỏi đo lường.

---

## 11. Histogram: ghi bucket rates, không gộp percentile tùy ý

### 11.1. Vì sao percentile khó tổng hợp?

Giả sử:

- Pod A xử lý 100 requests, p95=200 ms.
- Pod B xử lý 10.000 requests, p95=900 ms.

Không thể kết luận p95 toàn service là:

\[
(200+900)/2=550\text{ ms}
\]

Percentile không cộng/trung bình tuyến tính theo nhóm. Nếu chỉ lưu p95 của mỗi pod mà bỏ distribution/histogram, bạn có thể **không còn đủ dữ liệu để tái dựng p95 toàn service**.

### 11.2. Classic Prometheus histogram

Một nguồn classic histogram thường có `_bucket` với label `le`. Ví dụ rule ghi trước **bucket rate** theo service:

```yaml
groups:
  - name: service-latency-histograms
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (environment, service, le) (
            rate(
              http_request_duration_seconds_bucket{
                environment="prod"
              }[5m]
            )
          )
```

Rule giữ:

- `environment`.
- `service`.
- `le`, bắt buộc cho classic histogram buckets.

### 11.3. Tính p95 khi query

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    service:http_request_duration_seconds_bucket:rate5m{
      environment="prod"
    }
  )
)
```

Đơn vị của kết quả là **seconds** nếu nguồn histogram được instrument bằng seconds. Grafana có thể hiển thị ms qua Unit duration; raw value vẫn là giây nếu không có biến đổi numeric.

### 11.4. Vì sao không ghi trước p95 mọi service mọi region mọi route?

Nếu báo cáo chỉ cần p95 service-level, có thể cân nhắc precompute kết quả cuối với điều kiện đúng. Nhưng nếu các dashboard khác cần:

- p99.
- p50.
- Theo region.
- Theo route.
- Theo nhiều cửa sổ.

thì chỉ ghi p95 đã làm mất khả năng đổi percentile/aggregation. Ghi bucket rates có thể cho linh hoạt hơn, **đổi lại cardinality theo số buckets**.

### 11.5. Native histograms không dùng nguyên classic formula

Prometheus native histograms có cấu trúc và cú pháp tổng hợp khác classic `_bucket`. Nếu hệ thống dùng native histograms, cần áp dụng `rate`, `sum` và `histogram_quantile` theo loại histogram thực tế. Đừng áp một rule `sum by(le)` cho native histogram vốn không có label `le` kiểu classic.

### 11.6. Kiểm tra schema buckets

- Mọi series có cùng bucket boundaries phù hợp?
- `+Inf` bucket có xuất hiện không?
- Unit của bucket observation là seconds hay milliseconds?
- Cardinality theo service/region/le có nằm trong budget không?
- Phần dữ liệu không được instrument có làm percentile sai lệch không?

---

## 12. Cardinality và chi phí của recording rules

Recording rules làm giảm chi phí **đọc biểu thức phức tạp lặp lại**, nhưng tạo thêm time series phải lưu và quản lý.

### 12.1. Ước lượng số samples

Ví dụ recorded metric tạo **5.000 series**, rule chạy mỗi **30 giây**.

Một ngày có:

\[
24\times60\times60/30=2880\text{ evaluations}
\]

Nếu mọi series có sample ở mọi lần evaluation:

\[
5000\times2880=14{,}400{,}000
\]

Tức khoảng **14,4 triệu samples/ngày** chỉ cho một metric recorded. Trong 15 ngày, có thể lên tới **216 triệu samples** trước khi tính compression, metadata, replication, index và các series thay đổi.

Đây là ước lượng số samples, **không phải ước lượng chính xác GB hoặc giá tiền**, vì storage thực phụ thuộc backend và chính sách lưu trữ.

### 12.2. Gợi ý giảm cardinality

1. Giữ dimension phục vụ câu hỏi lặp lại, ví dụ `environment,service`.
2. Bỏ `instance/pod` nếu chỉ cần tổng service.
3. Tách rule theo region nếu region thật sự cần, thay vì luôn ghi mọi tổ hợp.
4. Tránh raw paths chứa IDs, request/trace IDs và user IDs.
5. Kiểm tra số series trước khi và sau khi thêm rule.
6. Review metric names và unused recorded series định kỳ.
7. Không chọn interval nhỏ hơn yêu cầu freshness chỉ để làm dữ liệu “mượt”.

### 12.3. Đo cardinality thực tế

Query tham khảo:

```promql
count(service:http_requests:rate5m)
```

Có thể so cùng phạm vi:

```promql
count(
  count by (environment, service) (
    http_requests_total{environment="prod"}
  )
)
```

Nhưng hai biểu thức không nhất thiết bằng nhau ở mọi thời điểm: raw metric có thể tồn tại mà recorded series chưa được tạo, hoặc label set bị stale/thiếu. Dùng để **gợi ý kiểm tra**, không phải làm invariant tuyệt đối khi nguồn có missing series.

### 12.4. Performance phải đo cả write và read

Không chỉ đo dashboard tải nhanh hơn. Cần theo dõi:

- Query latency P50/P95 cho dashboard trước/sau.
- CPU/memory của query backend.
- Rule group evaluation duration.
- Missed/failed evaluations.
- Output samples và số series tạo mới.
- TSDB/remote-write ingestion rate.
- Storage/retention và chi phí.
- Số người/dashboard thực sự tái sử dụng metric.
- Độ mới của recorded samples tại thời điểm xem.

Nếu query nhanh hơn 0,1 giây nhưng tăng hàng triệu series không cần thiết, tối ưu có thể không đáng.

---

## 13. Freshness: recorded series là snapshot định kỳ của một phép tính

### 13.1. Đường đi thời gian

```text
14:00:00  app phát counter
14:00:15  Prometheus scrape
14:00:30  Prometheus scrape
14:01:00  Recording rule evaluate
14:01:05  Series recorded có thể được query
14:01:10  Người dùng mở Grafana
```

Mốc trên chỉ minh họa; pipeline thật có thể có delay từ remote-write, ingest, ruler queue và network.

### 13.2. Trễ không đồng nghĩa sai giá trị

Một panel dùng raw PromQL tại evaluation time khác rule recorded có thể trả con số khác nhau vì:

- Cửa sổ 5 phút trượt theo thời điểm khác.
- Recorded sample gần nhất thuộc evaluation trước.
- Backend đã ingest thêm samples.
- Ruler không chạy đúng lịch.
- Query range/step của Grafana chọn các timestamps khác.
- Một backend có query caching/downsampling.
- Rule expressions đã đổi giữa hai thời điểm.

Đối chiếu phải cố gắng dùng **cùng evaluation timestamp** và cùng dữ liệu đã sẵn có.

### 13.3. Staleness cần được biểu diễn rõ

Một recorded series có thể tiếp tục xuất hiện trong lookback sau khi rule ngừng tạo samples. Nếu Grafana Stat dùng Last (not null), giá trị cũ có thể vẫn hiện màu xanh.

Hãy thiết kế panel kiểm tra:

- Last sample time của recorded metric.
- Rule health hoặc trạng thái evaluator.
- Age/freshness threshold.
- Scrape/ingest health.
- Điều kiện missing vs zero.

Không báo “hệ thống khỏe” chỉ từ một giá trị ratio ghi cách 20 phút.

### 13.4. Độ trễ gộp với alerting

Nếu rule recorded chạy mỗi 1 phút, alert rule cũng chạy mỗi 1 phút, cộng pending 5 phút, việc phát hiện có thể chậm hơn so với alert đọc raw metrics trực tiếp. Cần xác nhận **end-to-end detection latency**, đặc biệt với critical paging.

Không tối ưu dashboard bằng recording rule rồi vô tình phá yêu cầu độ nhạy alerting.

---

## 14. SQL/materialized view: khi dữ liệu nguồn là bảng events

Không phải mọi aggregate nên đưa về Prometheus. Nếu một ứng dụng có dữ liệu giao dịch trong PostgreSQL và dashboard cần business metrics, có thể xây **materialized view** hoặc bảng aggregate.

### 14.1. Vấn đề

Bảng `http_request_events` có hàng triệu rows:

| occurred_at (UTC) | environment | service | status_code | request_id |
| --- | --- | --- | ---: | --- |
| 14:00:02 | prod | checkout-api | 200 | req-001 |
| 14:00:04 | prod | checkout-api | 503 | req-002 |
| 14:00:05 | prod | payment-api | 200 | req-003 |

Mỗi lần Grafana mở Table “HTTP requests và error ratio theo service/phút”, SQL phải scan/group rất nhiều rows.

Một bảng tổng hợp theo **bucket phút, environment, service** có thể giảm chi phí nếu schema và cadence phù hợp.

### 14.2. Materialized view mẫu trong PostgreSQL

Ví dụ áp dụng PostgreSQL hỗ trợ `date_bin` (PostgreSQL 14+), dùng UTC instant thống nhất.

```sql
CREATE MATERIALIZED VIEW service_http_requests_1m AS
SELECT
  date_bin(
    INTERVAL '1 minute',
    occurred_at,
    TIMESTAMPTZ '1970-01-01 00:00:00+00'
  ) AS bucket_start,
  environment,
  service,
  COUNT(*)::bigint AS requests,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  )::bigint AS errors
FROM http_request_events
GROUP BY 1, 2, 3;
```

Đầu ra:

| bucket_start | environment | service | requests | errors |
| --- | --- | --- | ---: | ---: |
| 14:00 | prod | checkout-api | 1200 | 18 |
| 14:00 | prod | payment-api | 650 | 4 |
| 14:01 | prod | checkout-api | 1350 | 45 |

Các count này được tính từ **events có trong SQL**, không tự tương đương Prometheus `rate()` nếu nguồn instrumentation, sampling hoặc time alignment khác.

### 14.3. Refresh không tự động

PostgreSQL materialized view thông thường không tự cập nhật khi bảng gốc có row mới. Cần job/cron/ETL hoặc cơ chế tương đương để refresh:

```sql
REFRESH MATERIALIZED VIEW service_http_requests_1m;
```

Lệnh này có thể đọc lại/tính lại dữ liệu lớn; chi phí có thể đáng kể. `REFRESH MATERIALIZED VIEW CONCURRENTLY` có yêu cầu riêng về unique index và trạng thái view; không mặc định thay bằng từ khóa CONCURRENTLY là chạy được hoặc trở nên incremental.

Nếu cần cập nhật liên tục, xem xét **bảng aggregate do ETL/streaming pipeline duy trì**, hoặc continuous aggregates của hệ thống hỗ trợ, thay vì refresh toàn bộ thường xuyên.

### 14.4. Query Grafana từ materialized view

```sql
SELECT
  bucket_start AS "time",
  service,
  SUM(errors)::double precision
    / NULLIF(SUM(requests), 0) AS error_ratio,
  SUM(requests) AS requests,
  SUM(errors) AS errors
FROM service_http_requests_1m
WHERE $__timeFilter(bucket_start)
  AND environment = 'prod'
GROUP BY bucket_start, service
ORDER BY bucket_start, service;
```

Cần chú ý:

- `NULLIF(...,0)` bảo vệ mẫu số 0.
- Nếu mọi raw requests được ghi đúng, zero errors có thể là 0 từ cùng COUNT FILTER.
- Nếu ETL mất một đoạn dữ liệu, view có thể **không có bucket**, không nên điền 0 mặc định.
- Query này hiển thị ratio theo **từng phút**; muốn ratio 5 phút phải aggregate **SUM(errors)/SUM(requests)** trên năm buckets tương ứng, không AVG năm ratio values.
- Một bucket 1 phút không tự tương đương `rate(counter[1m])` do nguồn và cách đo khác.

### 14.5. Late-arriving events và backfill

Một event xảy ra lúc 14:00 nhưng được ghi vào database lúc 14:04 có thể làm kết quả của bucket 14:00 thay đổi sau khi materialized view refresh.

Cần định nghĩa:

- Event time hay ingest time quyết định bucket?
- Refresh cadence.
- Watermark/delay cho dữ liệu đến muộn.
- Backfill policy.
- Thời điểm mà bucket được coi là “đã ổn định”.
- Cách kiểm tra duplicate event IDs.
- Retention của raw và aggregate.

Không định nghĩa freshness chỉ bằng “job refresh đã chạy”, mà phải đối chiếu nguồn và dữ liệu sau refresh.

### 14.6. SQL view và recording rule khác nhau

| Tiêu chí | Prometheus recording rule | SQL materialized aggregate |
| --- | --- | --- |
| Nguồn | Time series và PromQL | Quan hệ SQL/events |
| Đầu ra | New time series | Rows/columns/buckets |
| Evaluation | Ruler interval | Refresh/ETL cadence |
| Cardinality | Metric label sets | Group-by key combinations |
| Tính rate từ counter | Có công cụ PromQL chuyên biệt | Cần dữ liệu counter/time semantics rõ |
| Backfill | Phụ thuộc TSDB/ruler/replay | Phụ thuộc job/materialized view |
| Join inventory | Có giới hạn vector matching/labels | Dễ biểu diễn bằng SQL JOIN nếu keys đúng |
| Data latency | Evaluation + source lag | Ingestion + refresh |
| Dùng trong Grafana | Prometheus/Mimir datasource | PostgreSQL/SQL datasource |

---

## 15. Tính tổng hợp trên Loki và Tempo: đúng đối tượng đếm

### 15.1. Loki log metric có thể được tính lặp lại

Ví dụ nhiều dashboards dùng số dòng log chứa `"timeout"` theo service trong 5 phút:

```logql
sum by (service) (
  count_over_time(
    {environment="prod"} |= "timeout" [5m]
  )
)
```

Kết quả là **log lines trong cửa sổ**, không phải HTTP requests lỗi. Nếu một request ghi ba dòng và logs có sampling/drop, count không phải số requests.

Loki ruler và các phiên bản tích hợp có thể hỗ trợ recording rules/alert rules theo cơ chế riêng. Khi cân nhắc dùng:

- Xác nhận Loki version và ruler hỗ trợ loại rule mong muốn.
- Xác nhận nơi lưu recorded metric/remote-write.
- Xác nhận quyền tenant.
- Xác định labels và output unit là **log lines/5m**.
- Tránh đưa metric này vào công thức error ratio request khi numerator/denominator khác population.

### 15.2. Tempo và metrics-generator

Tempo tập trung vào traces. Nếu dashboard lặp lại các biểu thức latency/service graph, nguồn phù hợp có thể là **span metrics/service graph metrics** được metrics-generator hoặc pipeline tương đương xuất thành metrics backend.

Khi đó:

- Traces vẫn dùng để điều tra chi tiết một request.
- Span metrics được query như time series, có thể recording rule nếu cần.
- Cần kiểm tra sampling/aggregation semantics của pipeline.
- Không coi một trace sampled là toàn bộ population của service.
- Không tự gộp trung bình duration của một vài spans thành p95 request latency.

### 15.3. Giữ ranh giới ba tín hiệu

| Tín hiệu | Dữ liệu cần giữ | Khi nào tổng hợp |
| --- | --- | --- |
| **Metrics** | Counters, gauges, histograms và labels phù hợp | Khi có phép tính ổn định tái sử dụng |
| **Logs** | Events/text, metadata và timestamps | Khi cần count/rate/trend của log events đúng semantics |
| **Traces** | Trace/span IDs, cây phụ thuộc, duration | Khi pipeline sinh metrics/span summaries có định nghĩa |
| **Annotations** | Sự kiện deployment/rollback/maintenance | Thường không phải recording metric; dùng query/event source |

Một recording rule **không thay thế** việc giữ logs/traces cho root-cause analysis.

---

## 16. Kiểm chứng recording rule với biểu thức gốc trong Explore

### 16.1. Mục tiêu

Bạn muốn chứng minh `service:http_requests_5xx:rate5m` phản ánh chính xác biểu thức gốc tương ứng, và `service:http_requests_5xx:ratio5m` tính đúng fraction.

### 16.2. Query A — raw expression

```promql
sum by (environment, service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
```

### 16.3. Query B — recorded metric

```promql
service:http_requests_5xx:rate5m{
  environment="prod"
}
```

### 16.4. Quy trình đối chiếu

1. Mở **Explore** với đúng Prometheus/Mimir datasource đọc được recorded series.
2. Chọn **absolute time range** bao phủ nhiều evaluations.
3. Chạy A và B trong các queries riêng.
4. Kiểm tra labels: `environment` và `service` xuất hiện ở cả hai.
5. Kiểm tra units: cả hai là errors/giây.
6. So giá trị ở các thời điểm ghi nhận recording rule, không so một instant tùy ý với sample recorded từ phút trước.
7. Kiểm tra những services chỉ có ở A hoặc B.
8. Kiểm tra evaluation delays, stale output và query errors.
9. So với **rule expression gốc thực sự được deploy**, không chỉ bản ghi trong tài liệu.
10. Lặp lại trong giai đoạn spike, traffic thấp, restart và missing series.

### 16.5. So số học với tolerance có chủ đích

Vì floating point, sample alignment và rate extrapolation, số liệu có thể lệch nhỏ. Một tiêu chí tùy yêu cầu có thể là:

\[
|a-b| \le \varepsilon_\text{abs}
+ \varepsilon_\text{rel}\max(|a|,|b|)
\]

Nhưng **độ lệch lớn do khác evaluation time, label scope, window hoặc missing series không nên được hợp lý hóa bằng một tolerance rất rộng**.

### 16.6. Phép kiểm tra nhanh bằng PromQL

Nếu cùng label set và thời điểm kết quả hợp lệ, có thể so:

```promql
abs(
  service:http_requests_5xx:rate5m{environment="prod"}
  -
  sum by (environment, service) (
    rate(
      http_requests_total{
        environment="prod",
        status=~"5.."
      }[5m]
    )
  )
)
```

Cần hiểu rằng instant query ở thời điểm hiện tại có thể trừ recorded sample gần nhất với raw expression tính ngay lúc đó. Sai khác không tự là logic sai; để QA chặt chẽ nên **chọn thời điểm evaluation trùng sample của rule** và kiểm tra dữ liệu source available tại thời điểm ấy.

### 16.7. Câu hỏi quan trọng: rule có tạo series nhưng không mới?

`count(recorded_metric)` cho biết có series khớp ở evaluation context, nhưng không đủ chứng minh mọi sample mới. Có thể kết hợp kiểm tra last-sample time và metrics sức khỏe evaluator theo môi trường.

Một metric recorded stale có thể vẫn nhìn thấy trong lookback, trong khi raw query đã thay đổi.

---

## 17. Query inspector: đo trước và sau, không tối ưu bằng cảm giác

### 17.1. Đặt baseline

Trong dashboard có nhiều panels dùng cùng biểu thức dài:

- Ghi danh sách panels/refIds.
- Ghi query text sau variables.
- Chốt time range, step, query mode và Max data points.
- Dùng **Query inspector** và backend metrics để đo query latency/request count.
- Ghi số series/points trả về.
- Ghi lỗi/timeout/query cost nếu nguồn hỗ trợ.
- Xác định những biểu thức thực sự giống nhau.

Không kết luận query tốn kém chỉ vì có nhiều dấu ngoặc trong PromQL.

### 17.2. Sau khi chuyển sang metric recorded

Thay một nhóm panels thử nghiệm bằng:

```promql
service:http_requests_5xx:ratio5m{
  environment="prod"
}
```

Sau đó:

1. Giữ cùng time range và cách trình bày.
2. So kết quả với baseline trên một số services đã biết.
3. Đo lại query latency/response size.
4. Kiểm tra số series vẫn đúng.
5. Kiểm tra freshness và evaluation lag.
6. Quan sát load của ruler và storage.
7. Cập nhật dashboard description về metric definition.

### 17.3. Tránh một phép so không công bằng

Không so query gốc trên Last 30 days với query recorded trên Last 15 minutes rồi tuyên bố tăng tốc. Không thay cả time range, Max data points, panel transforms và data source trong cùng test mà không ghi nhận.

Nếu có backend caching, chạy test ở điều kiện cache phù hợp và lặp nhiều lần; một screenshot tốc độ đơn lẻ không đủ làm cơ sở quyết định kiến trúc.

### 17.4. Hiệu năng có thể tệ hơn

Nếu recorded output cardinality gần bằng raw và rule quá phức tạp, bạn có thể vừa trả chi phí tính định kỳ vừa tăng storage, trong khi dashboards vốn ít người mở. Không phải mọi recording rule đều là tối ưu.

---

## 18. Kiểm tra công thức sau khi thay đổi instrumentation

Một application update có thể đổi nhãn:

```text
status      → status_code
service     → service_name
environment → cluster_environment
```

Dashboard query trực tiếp có thể được sửa nhanh, nhưng recording rule cũ vẫn query selector không khớp. Khi đó:

- Series recorded dừng cập nhật.
- Rule downstream alert có thể No Data hoặc stale.
- Một số dashboards có Last (not null) vẫn hiện giá trị cũ.
- Người trực ca không biết thay đổi nằm ở instrumentation hay rule layer.

### 18.1. Hợp đồng data source

Ghi lại:

- Metric name và type.
- Các labels bắt buộc.
- Giá trị label status code có dạng `500` hay `5xx`.
- Histogram unit và buckets.
- Scrape interval và retention.
- Ownership/service mapping.
- Cách ứng xử của counter khi restart.

### 18.2. Thay đổi có kiểm thử

Khi thay query gốc:

1. Kiểm tra raw series mới trong Explore.
2. Sửa recording rule ở staging.
3. Chạy syntax checks.
4. Đối chiếu raw/recorded theo cùng labels và windows.
5. Theo dõi số output series và evaluation duration.
6. Kiểm tra dashboards/alerts tiêu thụ metric.
7. Deploy có rollback và monitor source health.

### 18.3. Không đổi unit dưới cùng tên một cách âm thầm

Nếu metric `service:http_requests_5xx:ratio5m` đang trả fraction `0.038` mà sửa rule nhân 100 trả `3.8`, các dashboards dùng Unit Percent (0.0–1.0) sẽ hiển thị sai và alerts dùng threshold 0.05 sẽ firing nhầm.

Thay đổi như vậy nên được coi là **breaking change**. Cân nhắc version/name mới hoặc migration có kiểm soát.

---

## 19. Recording rule trong nhiều environments và tenants

### 19.1. Cùng service có thể tồn tại ở prod và staging

Một metric record không giữ `environment` khi aggregate có thể trộn cả hai:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Nếu source có nhiều environments, output nói “checkout-api” nhưng là tổng prod+staging. Dashboard prod không thể lọc bằng environment nữa.

Thường nên cân nhắc:

```promql
sum by (environment, service) (
  rate(http_requests_total[5m])
)
```

hoặc selector tường minh nếu rule chỉ dành production.

### 19.2. Nhiều tenants

Trong Mimir/Loki multi-tenant architecture, ruler và metric storage có thể tách theo tenant. Một recording rule của tenant A không nên được giả định ghi vào hoặc truy vấn từ tenant B.

Kiểm tra:

- Ruler tenant context.
- Datasource credentials/org.
- Rule namespace/group.
- Remote write destination nếu có.
- Permissions của người xem.
- Retention và rate limits theo tenant.

### 19.3. Một metric name trong nhiều tenant

Tên `service:http_requests:rate5m` có thể tồn tại ở nhiều nơi với dữ liệu khác nhau. Khi so dashboards, luôn ghi **datasource UID, tenant và environment**; tên metric đơn thuần không xác nhận đó là cùng dataset.

### 19.4. Provisioning và portability

Không hardcode một data source UID staging trong dashboard production. Chuyển môi trường phải đi kèm:

- Rule deployment ở backend đích.
- Data source đúng tenant.
- Dashboard queries tham chiếu recorded name chính xác.
- Alert rules tiêu thụ đúng nguồn.
- Notification policies nếu rule liên quan alerts.
- Test freshness/permissions.

---

## 20. Các mẫu thiết kế thường dùng

### 20.1. Mẫu A — “Shared numerator/denominator”

Dùng khi cùng một error ratio xuất hiện nhiều nơi, và traffic/error rate cũng cần hiển thị riêng.

```text
raw http_requests_total
  ├── service:http_requests:rate5m
  └── service:http_requests_5xx:rate5m
                   │
                   └──── ratio = errors / requests
```

Ưu: dễ debug thành phần; tránh duplicate expensive raw sum. Nhược: cần quản lý nhiều recorded series.

### 20.2. Mẫu B — “Final SLI ratio”

Ghi trực tiếp ratio vào một metric mới, dùng trong đa số dashboards.

Ưu: query đơn giản, định nghĩa SLI được chuẩn hóa. Nhược: mất linh hoạt chọn window/denominator; nếu source thiếu 5xx series, ratio output có thể vắng.

### 20.3. Mẫu C — “Bucket rates trước, quantile sau”

Ghi `sum by(le,service) rate(_bucket[5m])`, tính p95/p99 khi query.

Ưu: tái sử dụng histogram buckets, đổi quantile. Nhược: nhiều bucket series và lưu trữ.

### 20.4. Mẫu D — “Regional layer”

Ghi theo `environment,service,region` khi nhiều dashboards cần so vùng, nhưng vẫn giữ raw metrics để drill-down pod.

Ưu: giữ vùng phục vụ on-call. Nhược: cardinality tăng theo số regions.

### 20.5. Mẫu E — “SQL bucket aggregate”

Dùng với business events và bảng có IDs, joins, status.

Ưu: phù hợp schema quan hệ, có thể tính counts chính xác từ events. Nhược: refresh/late arrivals/cost và semantic khác counter rates.

### 20.6. Mẫu F — “Không ghi trước, tối ưu query”

Khi chỉ một dashboard dùng query nhẹ:

- Lọc source labels sớm.
- Giới hạn phạm vi/step hợp lý.
- Tránh xử lý quá nhiều series không hiển thị.
- Dùng variables và panel reuse.
- Dùng cache nếu backend thích hợp.

Không dùng recording rule như giải pháp mặc định.

---

## 21. Quy trình chọn giải pháp có thể kiểm chứng

```mermaid
flowchart TD
  A["Phát hiện biểu thức lặp lại<br/>trong dashboard/alert"] --> B{"Cùng ngữ nghĩa và<br/>cùng labels/window?"}
  B -- "Không" --> C["Chuẩn hóa định nghĩa trước<br/>không ghi trước sai khác"]
  B -- "Có" --> D{"Query có gây chi phí<br/>đáng kể hoặc cần consistency?"}
  D -- "Không" --> E["Giữ query trực tiếp<br/>dùng reuse/config hygiene"]
  D -- "Có" --> F{"Nguồn chính?"}
  F -- "Metrics time series" --> G["Recording rule<br/>Prometheus / Mimir / ruler"]
  F -- "SQL events" --> H["Materialized view<br/>ETL / aggregate table"]
  F -- "Logs / traces" --> I["Xác định signal metric hợp lệ<br/>trước khi chọn nơi aggregate"]
  G --> J["Chọn grain, labels,<br/>window, interval, unit"]
  H --> J
  I --> J
  J --> K["Kiểm tra raw vs aggregate<br/>correctness + freshness"]
  K --> L{"Đúng và hiệu quả?"}
  L -- "Không" --> M["Sửa định nghĩa / rollback<br/>hoặc giữ query trực tiếp"]
  L -- "Có" --> N["Triển khai dần + monitor<br/>rules, storage, dashboards"]
```

### 21.1. Tiêu chí quyết định phải có số liệu

Nên ghi một decision record ngắn:

| Mục | Ví dụ |
| --- | --- |
| Biểu thức | Service-level HTTP 5xx ratio 5m |
| Số chỗ dùng | 12 panels, 3 alert rules |
| Baseline query cost | Đo bằng Query inspector/backend |
| Vấn đề | Latency cao và định nghĩa bị sao chép |
| Giải pháp | Ghi trước requests/s, errors/s theo service |
| Grain | environment, service |
| Evaluation | 30s, phải được backend đáp ứng |
| Freshness target | Phục vụ dashboard/alert theo SLA nội bộ |
| Series budget | Đo dự kiến và số series thực |
| Dữ liệu giữ nguyên | Raw counter cho drill-down |
| Kiểm thử | Raw vs recorded, missing, restarts |
| Owner | Team observability |
| Rollback | Panel/query trở về biểu thức gốc |

Đây là công cụ tư duy; không phải file cấu hình hệ thống bắt buộc.

---

## 22. Case study 1 — Mười dashboards cùng tính error ratio

### Bối cảnh

Có mười dashboards Grafana và ba alert rules cùng tính ratio 5xx theo service. Hai dashboard dùng 1m, phần lớn dùng 5m, một số gộp region, làm nhóm vận hành khó giải thích số liệu.

### Điều tra

1. Liệt kê các biểu thức và nơi dùng.
2. Phân loại query 1m và 5m: có thực sự cùng một SLI không?
3. Chốt error ratio 5m làm metric chuẩn cho overview.
4. Quy định `environment,service` là grain chung.
5. Chọn số recorded series dự kiến.
6. Tạo rule requests/s và 5xx errors/s.
7. Nếu hợp lý, tạo ratio5m.
8. Đối chiếu raw/recorded ở các services và thời điểm.
9. Chuyển dần panels theo nhóm, theo dõi performance/freshness.
10. Giữ query 1m chuyên dụng cho drill-down nếu có nhu cầu thật.

### Kết quả mong muốn

- Dashboards overview dùng cùng định nghĩa.
- Có một nơi kiểm soát query contract.
- Query đơn giản hơn.
- Backend đọc giảm tải **nếu đo được**.
- Vẫn có raw metrics để điều tra chi tiết.

**Không được coi mọi dashboard 1m/5m cũ là sai** khi chúng đặt câu hỏi khác nhau.

---

## 23. Case study 2 — Recorded ratio khiến dashboard không lọc được region

### Bối cảnh

Rule:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

được đặt tên `service:http_requests:rate5m`. Dashboard có dropdown `region=ap-southeast-1` nhưng recorded metric không có label region.

### Hiện tượng

Người dùng đổi region, biểu đồ vẫn một giá trị cho toàn service. Có người tưởng region không thay đổi traffic.

### Nguyên nhân

Rule đã **loại region trong aggregation**. Dropdown không thể khôi phục dimension đã mất.

### Sửa

- Nếu nhu cầu region-level phổ biến, tạo rule theo `by(environment,service,region)`.
- Nếu hiếm, giữ query trực tiếp raw metrics cho panel chi tiết.
- Đổi title panel thành “all regions” nếu dữ liệu toàn service.
- Xóa hoặc làm rõ dropdown không áp cho panel tổng.

### Bài học

**Tốc độ truy vấn không được đánh đổi bằng biểu đồ trả lời sai câu hỏi mà UI đang hứa hẹn.**

---

## 24. Case study 3 — Recording rule tạo quá nhiều series

### Bối cảnh

Một rule được tạo bằng cách giữ labels `service,instance,route,status,region`. Dashboard chỉ cần error ratio theo service, nhưng rule vẫn tạo hàng trăm nghìn series.

### Triệu chứng

- Ruler query tốn CPU.
- Storage ingest tăng.
- Dashboard không nhanh hơn đáng kể.
- Rule group thường chậm evaluation.
- Một số query bị timeout.

### Khắc phục

1. Kiểm tra số label combinations thật.
2. So nhu cầu dashboard với labels giữ lại.
3. Chuyển rule overview sang `sum by(environment,service)`.
4. Giữ raw series hoặc rule region-level riêng cho điều tra.
5. Đo lại series count, evaluation duration, query latency và storage.
6. Gỡ/deprecate recorded metric cũ có kiểm soát khi không còn consumers.

### Bài học

**Recording rule không phải miễn phí; cardinality là một phần của kiến trúc.**

---

## 25. Case study 4 — Trung bình p95 từng pod làm sai p95 service

### Bối cảnh

Dashboard muốn p95 latency của service. Một đội tạo recording rule p95 theo mỗi pod rồi dùng `avg by(service)`, do ngại phải query histogram nhiều buckets.

### Vấn đề

Percentile không tổng hợp tuyến tính. Hai pod có traffic khác nhau và histogram shapes khác nhau; average các p95 không đại diện p95 của toàn bộ requests.

### Sửa

- Với classic histogram, aggregate **bucket rates** giữ `le` và service.
- Dùng `histogram_quantile` trên các bucket rates đã tổng hợp đúng.
- Hoặc lưu một service-level p95 được tính từ distribution hợp lệ nếu chỉ cần đúng một quantile.
- Không lấy avg của quantile output từ pods.
- Kiểm tra unit seconds/ms và population.

### Bài học

**Không phải mọi phép tính tốn kém đều có thể “chia nhỏ rồi lấy trung bình”.**

---

## 26. Case study 5 — Recorded metric còn giá trị nhưng không còn cập nhật

### Bối cảnh

Rule group bị lỗi evaluation lúc 14:02. Grafana Stat lúc 14:15 vẫn hiển thị Last (not null) của `service:http_requests_5xx:ratio5m` = 0.003 và màu xanh.

### Nguy cơ

Người xem tưởng error ratio hiện tại là 0.3%, trong khi 13 phút gần nhất không có output mới từ ruler.

### Chẩn đoán

1. Kiểm tra timestamp gần nhất của recorded series.
2. Kiểm tra rule group health, failures và missed evaluations.
3. Kiểm tra backend/source availability.
4. So query raw trực tiếp trong Explore.
5. Kiểm tra Stat Reduce có giữ giá trị cũ không.
6. Kiểm tra alert rules tiêu thụ recorded metric có No Data/Error/missing instance semantics ra sao.

### Sửa

- Sửa lỗi evaluator/query.
- Bổ sung monitoring freshness và ruler health.
- Hiển thị dữ liệu cũ là stale/N/A thay vì tự báo Healthy.
- Xem xét tác động tới alerts dùng recorded series.

---

## 27. Case study 6 — SQL materialized view “chậm” sau deployment

### Bối cảnh

Dashboard nghiệp vụ dùng materialized view tổng hợp orders mỗi phút. Sau một đợt deployment, số đơn mới không xuất hiện trong dashboard trong 10 phút.

### Kiểm tra

- Có rows mới trong raw events không?
- Job refresh view có chạy không?
- Refresh có báo lỗi hoặc bị lock không?
- Bảng summary có bucket mới không?
- Timezone và bucket boundaries có đúng không?
- Có late-arriving events không?
- Grafana query đang dùng đúng view/source UID không?

### Kết luận

Đây có thể là **độ mới dữ liệu tổng hợp**, không phải lỗi visualization. Cần SLA refresh, health metric của job và cảnh báo khi aggregate stale.

---

## 28. Case study 7 — Sửa lỗi ratio nhưng alerts vẫn dùng metric cũ

### Bối cảnh

Một PromQL trực tiếp tính tỷ lệ lỗi mới đã loại các request `/healthz` khỏi denominator. Dashboard được sửa, nhưng alert vẫn dùng recorded metric ratio có công thức cũ.

### Hệ quả

- Dashboard hiển thị ratio cao hơn.
- Alert rule đánh giá ratio thấp hơn.
- On-call nghĩ alert không hoạt động.
- SLO không còn được định nghĩa thống nhất.

### Quy trình

1. So contract và query của dashboard/recorded metric/alerts.
2. Chốt policy có hoặc không tính health check requests.
3. Đánh giá impact và backward compatibility.
4. Sửa recording rule hoặc tạo metric version mới.
5. Kiểm thử cạnh nhau trong staging/canary.
6. Cập nhật alerts và dashboards cùng kế hoạch.
7. Theo dõi no-data và dữ liệu lịch sử khi chuyển.
8. Ghi rõ ngày thay đổi định nghĩa và ảnh hưởng đến việc so xu hướng dài hạn.

### Bài học

**Metric recorded là một API dữ liệu nội bộ.** Đổi semantics có thể là breaking change đối với nhiều người dùng.

---

## 29. Case study 8 — Tối ưu nhầm vì query vốn đã được cache

### Bối cảnh

Một dashboard query PromQL lặp lại khá ngắn. Nhóm thêm recording rule mới, nhưng query latency không giảm đáng kể, còn ingest volume tăng.

### Điều tra

- Cache hit rate/query cost ban đầu?
- Cùng biểu thức có thật sự được gọi thường xuyên không?
- Query đã có backend optimization/cache chưa?
- Rule output có được nhiều consumers dùng không?
- Cardinality và evaluation interval?
- Có thể đổi dashboard design hoặc reusable query thay vì persistent series không?

### Quyết định

Nếu recorded rule không mang lợi ích consistency/performance rõ, có thể **gỡ bỏ có kiểm soát** sau khi đảm bảo không còn consumer. Không giữ một lớp dữ liệu chỉ vì “đã tạo rồi”.

---

## 30. Case study 9 — Một recorded metric được dùng làm denominator sai cửa sổ

### Bối cảnh

Numerator sử dụng `service:http_requests_5xx:rate5m`, denominator lại là `service:http_requests:rate1h`. Người tạo panel chia chúng vì cả hai đều có unit requests/s.

### Vấn đề

Đơn vị giống nhau chưa đủ: **cửa sổ đo khác nhau**. Khi traffic tăng đột biến, mẫu số 1 giờ có thể khác xa tốc độ trong 5 phút; ratio không còn diễn đạt “5xx trong cùng 5 phút”.

### Sửa

- Dùng numerator/denominator cùng rate window hoặc định nghĩa multi-window SLO rõ.
- Ghi window vào metric naming/contract.
- Kiểm tra label sets.
- So kết quả với biểu thức raw trên cùng evaluation time.
- Không chỉ dựa vào Unit formatting của Grafana.

---

## 31. Case study 10 — Loki timeout logs thành “error requests” trên dashboard

### Bối cảnh

Một nhóm tạo recording rule từ Loki `count_over_time({service="checkout-api"} |= "timeout" [5m])` rồi đổi tên thành `checkout_error_requests_5m`.

### Vấn đề

Một request có thể ghi nhiều log lines, retry logs hoặc bị sampling/drop. Count log lines **không phải** số HTTP requests lỗi. Dashboard đã khiến người đọc và alert rule hiểu sai population.

### Sửa

- Đổi metric name/description thành `timeout_log_lines_5m` nếu đó là thực tế đo.
- Nếu cần HTTP request errors, dùng request-level counter hoặc events có unique request IDs/dedup.
- Gắn source semantics vào dashboard.
- Không ghép log count và HTTP request rate để tính tỷ lệ theo requests khi chưa có mapping hợp lệ.

---

## 32. Thực hành 1 — Tạo và kiểm chứng recording rule cơ bản

**Mục tiêu:** Biến một biểu thức PromQL được dùng lặp lại thành metric recorded đúng semantics.

**Chuẩn bị:** Môi trường Prometheus/Mimir test có raw `http_requests_total`, quyền quản lý recording rules theo quy trình tổ chức. Không thử sửa production khi chưa được cho phép.

**Nhiệm vụ:**

1. Chạy raw `sum by(environment,service)(rate(http_requests_total[5m]))` trong Explore.
2. Ghi units, label sets, số series và thời điểm.
3. Thiết kế tên metric `service:http_requests:rate5m`.
4. Tạo rule group có interval được backend hỗ trợ.
5. Dùng công cụ syntax validation trong pipeline nếu có.
6. Triển khai staging và xác minh series mới xuất hiện.
7. So raw/recorded ở các thời điểm evaluation.
8. Ghi freshness và interval.
9. Gắn recorded metric vào một panel Time series thử nghiệm.
10. Kiểm tra dashboard vẫn có raw source cho drill-down.

**Tiêu chí đạt:** Tên metric, units, labels, values và freshness rõ; không xem syntax check là bằng chứng đủ của correctness.

---

## 33. Thực hành 2 — Khảo sát hiệu năng và chi phí

**Mục tiêu:** Chứng minh một tối ưu có lợi ích ròng.

**Nhiệm vụ:**

1. Chọn hai đến ba dashboards dùng cùng một biểu thức nặng.
2. Chốt cùng time range, Max data points và filters.
3. Đo query latency trước.
4. Tạo recorded variant phù hợp ở staging.
5. Đo query latency sau.
6. Đo evaluation duration và số series mới.
7. Ước lượng samples/ngày từ cardinality và interval.
8. So source CPU/query load và storage.
9. Kiểm tra freshness theo SLA.
10. Viết kết luận có số đo: giữ hay rollback.

**Tiêu chí đạt:** Không kết luận “recording rule nhanh hơn” chỉ từ một screenshot hoặc query khác điều kiện.

---

## 34. Thực hành 3 — Phân biệt aggregate đúng và sai với ratios

**Dữ liệu:**

| Pod | Requests | Errors |
| --- | ---: | ---: |
| pod-a | 100 | 10 |
| pod-b | 900 | 9 |

**Nhiệm vụ:**

1. Tính ratio từng pod.
2. Tính trung bình hai ratios.
3. Tính ratio từ tổng errors và requests.
4. Giải thích vì sao 5.5% khác 1.9%.
5. Viết PromQL cấu trúc `sum by(service)(rate(errors)) / sum by(service)(rate(all))`.
6. Chọn nhãn output cần giữ.
7. Đặt tên recorded ratio có window rõ.
8. Kiểm tra denominator zero/missing.

**Tiêu chí đạt:** Không nhầm average-of-ratios với population-weighted ratio.

---

## 35. Thực hành 4 — Histogram buckets và p95

**Mục tiêu:** Tránh sai phép tính p95 service.

**Nhiệm vụ:**

1. Xác định histogram metric `http_request_duration_seconds_bucket`.
2. Kiểm tra label `le` và unit seconds.
3. Tạo expression `sum by(le,environment,service)(rate(_bucket[5m]))`.
4. Dùng `histogram_quantile(0.95, ...)` tính theo service.
5. Thử một region có traffic ít, một region có traffic nhiều.
6. Không lấy mean của hai p95 per-region.
7. So raw histogram query với recorded bucket rates.
8. Kiểm tra số series/buckets phát sinh.

**Tiêu chí đạt:** Biết vì sao cần giữ distribution/buckets khi tổng hợp percentile.

---

## 36. Thực hành 5 — SQL materialized aggregate và refresh

**Mục tiêu:** Hiểu độ mới của bảng tổng hợp.

**Nhiệm vụ:**

1. Có một bảng events với `occurred_at,service,status_code`.
2. Tạo view/materialized view trong môi trường thử được phép.
3. Bucket mỗi phút theo UTC.
4. COUNT(*) requests và COUNT(*) FILTER 5xx errors.
5. Query view từ Grafana Table/Time series.
6. Thêm events trễ vào bucket cũ.
7. Xác nhận view không đổi cho đến khi refresh.
8. Chạy refresh theo quy trình staging.
9. So raw events với aggregate.
10. Ghi freshness contract và giới hạn của phép so với Prometheus rates.

**Tiêu chí đạt:** Phân biệt time của event, time refresh và time hiển thị; không gọi tất cả là dữ liệu “real time”.

---

## 37. Thực hành 6 — Triển khai từng bước và rollback

**Mục tiêu:** Bảo đảm nhiều consumers không bị thay công thức âm thầm.

**Nhiệm vụ:**

1. Liệt kê dashboards và alerts đang dùng query gốc.
2. Ghi data source UID/tenant và metric contract.
3. Tạo recorded rule v1 ở staging.
4. Tạo một panel so sánh raw và recorded.
5. Thử các trường hợp missing, no traffic, counter reset.
6. Thử một service có region-level data.
7. Kiểm tra alert thresholds và No Data policy nếu dùng metric mới.
8. Đổi một dashboard canary sang recorded metric.
9. Đo performance/freshness, đảm bảo không mất labels.
10. Rollback canary nếu sai.
11. Chỉ mở rộng khi các kiểm tra đạt.
12. Document owners và deprecation policy.

**Tiêu chí đạt:** Có bằng chứng correctness trước khi mở rộng, có phương án quay lại query gốc.

---

## 38. Bảng chẩn đoán khi số liệu recorded không khớp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Grafana báo No Data cho recorded metric | Rule chưa chạy, sai datasource/tenant hoặc selector | Xem rule health, metric name, UID |
| Recorded metric trả số cũ | Evaluation delay/failure, Stat Last not null | Xem last sample timestamp |
| Ratio lớn hơn 100% | Sai numerator/denominator, labels/window/unit | Kiểm tra raw components và matching |
| Dashboard không lọc được region | Rule bỏ label region | Xem `sum by(...)` và output labels |
| Series recorded nhiều đột biến | Giữ labels cardinality cao | Đếm series/label combinations |
| Alert trễ sau dùng recorded metric | Thêm interval và ingestion lag | Đo end-to-end detection |
| SQL aggregate chưa có dữ liệu mới | Materialized view chưa refresh | Xem refresh job/lag |
| Bucket 14:00 thay đổi sau này | Late-arriving events | Kiểm tra watermark/backfill |
| p95 service sai | Avg p95 per pod/region | Dùng histogram buckets đúng |
| Ratio khác giữa dashboards | Một bên dùng 5m, một bên 1h | So full query và labels |
| Recorded metric mất sau đổi app version | Instrumentation đổi metric/label | So raw metric names/types |
| Rule eval chậm | Query quá rộng/cost/cardinality | Xem evaluation duration/failures |
| Không giảm latency | Query gốc nhẹ/cache tốt | Đo có kiểm soát, xem reuse |
| Một service không có error ratio | Numerator missing | Xem scrape/zero contract |
| Series có dữ liệu prod lẫn staging | Rule gộp thiếu environment | Sửa selectors/aggregation |
| Histogram thiếu `le` | Sai group by hoặc loại bucket | Giữ le cho classic histogram |
| Percent hiển thị 380% thay vì 3.8% | Query đổi fraction sang percent number | Kiểm tra raw values và Unit |
| Mimir ruler ghi sang tenant khác | Storage/remote write route sai | Kiểm tra ruler tenant/datasource |
| Alert dùng tên metric cũ | Consumer chưa migration | Audit alert rules, dashboard refs |
| Loki count được gọi requests | Sai đối tượng đếm | Đặt tên log lines và thêm contract |
| Panel transformations và recorded metric khác | Pipeline không tương đương | So từng bước raw/transform/eval |
| Một rule group có lỗi dây chuyền | Rules phụ thuộc nhau | Kiểm tra thứ tự, failures và dependency |
| Rule đánh giá nhiều lần cùng sample | Evaluation nhanh hơn ingest | Xem scrape/record intervals và freshness |

---

## 39. Câu hỏi tự kiểm tra

### Câu 1 — Định nghĩa

Recording rule là gì và nó khác việc đặt Threshold trong Grafana panel như thế nào?

### Câu 2 — Chỗ đặt tính toán

Một biểu thức PromQL giống nhau xuất hiện trong 15 dashboards và hai alert rules. Nên cân nhắc gì trước khi thêm recording rule?

### Câu 3 — Chọn nguồn

Bạn có hàng triệu order events trong PostgreSQL và cần count theo service/phút. Recording rule Prometheus có luôn là lựa chọn đầu tiên không?

### Câu 4 — Giá trị recorded

Rule dùng `rate(counter[5m])` và evaluation interval 30s. Metric output là counter, gauge-like rate hay count?

### Câu 5 — Hai cửa sổ

Tên metric `service:http_requests:rate5m` có nghĩa dashboard đang hiển thị Last 5m không?

### Câu 6 — Rule vs dashboard variables

Rule file Prometheus có thể tự đọc `${service:regex}` từ dropdown Grafana của người xem không?

### Câu 7 — Tỷ lệ

Pod A có 100 requests, 10 errors; pod B có 900 requests, 9 errors. Tỷ lệ lỗi service đúng là bao nhiêu?

### Câu 8 — Avg ratios

Nếu trung bình ratio pod A và B, kết quả là bao nhiêu và vì sao không đúng với service-level SLI?

### Câu 9 — Histogram

Có thể lấy average p95 từ ba pods rồi gọi là p95 toàn service không?

### Câu 10 — Label `le`

Classic histogram recording rule cần giữ label nào để dùng `histogram_quantile` đúng cấu trúc?

### Câu 11 — Label region

Nếu rule `sum by(service)` bỏ region, dashboard có thể dùng region variable để khôi phục chi tiết không?

### Câu 12 — Cardinality

Một rule ghi 5.000 series mỗi 30 giây sẽ ghi khoảng bao nhiêu samples trong một ngày nếu không thiếu samples?

### Câu 13 — Freshness

Một Stat đọc recorded series và hiển thị Last (not null) màu xanh. Có chắc đây là dữ liệu hiện tại không?

### Câu 14 — Alerting

Recording rule tạo ra ratio5m. Nó có tự gửi notification cho on-call khi ratio >5% không?

### Câu 15 — Evaluation

Rule evaluate mỗi 1 phút, alert từ recorded metric evaluate mỗi 30 giây. Alert có chắc nhận dữ liệu mới ở mọi lần chạy không?

### Câu 16 — No Data

Numerator 5xx không có series vì exporter chưa khởi tạo. Có thể luôn coi ratio bằng 0 không?

### Câu 17 — PromQL labels

Hai vế phép chia có labels khác nhau vì một vế `sum by(service,status)`, một vế `sum by(service)`. Có an toàn không?

### Câu 18 — Unit

Recorded ratio raw là 0.038. Nên dùng Unit nào trong Grafana để hiển thị 3.8%?

### Câu 19 — Low traffic

Một service có 1 request, 1 lỗi. Một alert dùng recorded ratio >5% có nên luôn page P1?

### Câu 20 — Query Inspector

Muốn chứng minh recording rule giúp tăng tốc, cần kiểm soát những biến nào khi so trước/sau?

### Câu 21 — Không có lợi ích

Nếu query gốc rất nhẹ và ít dùng, tạo recorded series có luôn tốt hơn không?

### Câu 22 — SQL refresh

Materialized view đã được tạo, raw event table có thêm rows. View có tự cập nhật ngay không?

### Câu 23 — Late arrival

Event xảy ra lúc 14:00 nhưng ingest vào SQL lúc 14:04. Hệ thống aggregate cần xử lý thế nào?

### Câu 24 — Loki

`count_over_time` của log timeout là 20. Có thể coi đây là 20 HTTP requests timeout không?

### Câu 25 — Tempo

Một số traces được sampling. Có thể tính p95 toàn dịch vụ từ một vài spans rồi khẳng định đại diện mọi requests không?

### Câu 26 — Thay label

Ứng dụng đổi label `status` thành `status_code`. Điều gì cần kiểm tra ở recording rule và dashboards?

### Câu 27 — Breaking change

Rule ratio đổi output từ 0.038 sang 3.8 nhưng giữ nguyên tên metric. Rủi ro?

### Câu 28 — Multiple tenants

Cùng metric name recorded xuất hiện ở tenant A và B. Có chắc dữ liệu và quyền giống nhau không?

### Câu 29 — Backfill

Một recording rule được thêm hôm nay. Grafana tự có recorded series đúng của ba tháng trước không?

### Câu 30 — Quantile linh hoạt

Nếu muốn đổi p95 sang p99 từ metric recorded, nên precompute dữ liệu dạng nào?

### Câu 31 — Query step

Recording rule ghi sample mỗi 30s, dashboard lấy điểm mỗi 2m cho Last 7d. Có phải rule chỉ chạy mỗi 2m không?

### Câu 32 — Owner

Ai chịu trách nhiệm khi nhiều teams dùng chung một recorded metric nhưng instrumentation đổi schema?

### Câu 33 — Missing instance

Một service biến mất khỏi cả raw metric và recorded query. Chỉ dùng metric recorded có phát hiện được service kỳ vọng đã mất telemetry không?

### Câu 34 — Storage

Rule có giúp query nhanh hơn nhưng tạo thêm hàng trăm nghìn series. Có nên chỉ nhìn latency dashboard để kết luận thành công không?

---

## 40. Đáp án tham khảo

1. Recording rule tính PromQL theo lịch, lưu output thành series mới; panel Threshold chỉ đổi presentation và không tự có alert/notification.
2. So semantics, số consumers, query cost, grain/labels, window, storage/cardinality, freshness, owner, hỗ trợ ruler và kế hoạch QA/migration.
3. Không. SQL materialized view/aggregate table hoặc ETL phù hợp khi nguồn gốc là event rows trong database.
4. Là giá trị **rate requests/s** (gauge-like derived series), không phải counter hay count cửa sổ.
5. Không. `rate5m` nói về **measurement window 5 phút tại mỗi evaluation**; dashboard có thể xem 24 giờ hoặc 7 ngày.
6. Không. `${service:regex}` là biến của Grafana query context, không phải biến được Prometheus ruler nội suy.
7. `(10+9)/(100+900)=19/1000=1.9%`.
8. `(10%+1%)/2=5.5%`, sai vì pods có số requests khác nhau; phải cộng tử và mẫu trước rồi chia.
9. Không. Quantile không additive; phải tổng hợp distribution/histogram đúng rồi tính quantile.
10. Giữ `le` cùng các dimensions cần dùng; classic histogram cần buckets để tính quantile.
11. Không. Aggregation đã xóa region; phải query raw hoặc rule region-level khác.
12. `5.000×(86.400/30)=14.400.000` samples/ngày.
13. Không. Last (not null) có thể stale; kiểm tra timestamp/evaluator/source health.
14. Không. Cần alert rule, lifecycle và notification routing/contact point.
15. Không. Có thể đọc cùng recorded sample nhiều lần; phải xem intervals và freshness.
16. Không mặc định. Missing series khác numeric zero; cần instrumentation/scrape/traffic policy.
17. Không an toàn theo mặc định. Matching có thể thất bại hoặc cho kết quả sai grain; tổng hợp đồng nhất labels trước.
18. **Percent (0.0–1.0)**; raw 0.038 hiển thị 3.8%.
19. Không mặc định. Xem low-traffic threshold, sustained condition, SLO, impact và service tier.
20. Cùng data source, query scope, time range, Max data points, query step, cache và số series; đo cả rule/storage load.
21. Không. Chi phí evaluation/storage có thể vượt lợi ích; giữ query trực tiếp hoặc cache/reuse.
22. Không. PostgreSQL materialized view thông thường cần refresh; một số hệ thống khác có continuous aggregate riêng.
23. Cần chính sách event-time bucket, refresh/recompute/backfill/watermark và kiểm tra dữ liệu trễ.
24. Không. Đó là log lines, có thể nhiều dòng/request và bị sampling/drop.
25. Không. Sampling và span semantics có thể không đại diện population; dùng metrics/distribution phù hợp.
26. Sửa selector trong rule, kiểm tra raw source, output labels, freshness, dashboards/alerts và migration.
27. Breaking change thang đo: panel Unit và alert thresholds có thể sai nặng; cần version/name mới hoặc migration đồng bộ.
28. Không. Tenant, nguồn dữ liệu, retention, quyền, backend/ruler có thể khác.
29. Không. Recording rules mới thường tạo samples từ lúc evaluator chạy. Backfill lịch sử cần cơ chế riêng nếu backend hỗ trợ, không mặc định có sẵn.
30. Lưu histogram buckets/compatible distribution với dimensions cần giữ; sau đó dùng quantile function ở query.
31. Không. Rule vẫn evaluate theo 30s (nếu khỏe); dashboard query step 2m chỉ quyết định các thời điểm/độ phân giải đọc/hiển thị.
32. Owner team của metric/observability contract phải quản lý version, QA, truyền thông và migrations cho consumers.
33. Không chắc. Nếu không có expected inventory/telemetry completeness, service có thể biến mất khỏi cả nguồn và kết quả.
34. Không. Cần đo tổng hiệu quả đọc/ghi, series count, evaluation health, storage, freshness và correctness.

---

## 41. Checklist trước khi triển khai recording rule hoặc dữ liệu tổng hợp

### 41.1. Định nghĩa và sử dụng

- [ ] Có ít nhất một mục tiêu rõ: **reuse, performance, consistency hoặc dữ liệu tổng hợp chuẩn**.
- [ ] Đã kiểm tra biểu thức thực sự lặp lại, không chỉ có tên panel giống nhau.
- [ ] Đã định nghĩa metric type, unit, numerator/denominator và rate window.
- [ ] Đã phân biệt requests/s, requests count và error ratio.
- [ ] Đã chốt grain và labels sẽ được giữ.
- [ ] Đã liệt kê dashboards/alerts sử dụng metric.
- [ ] Đã xác định owner, SLO freshness và deprecation policy.

### 41.2. Logic và correctness

- [ ] Counter dùng rate/increase có xử lý reset phù hợp.
- [ ] Ratio tính từ tổng tử/mẫu cùng population, không trung bình các ratios sai.
- [ ] Histogram quantiles lấy từ distribution/buckets, không mean p95 per pod.
- [ ] Null/No Data/zero/traffic zero có chính sách rõ.
- [ ] Metric recorded không đổi scale hoặc unit mà giữ tên cũ âm thầm.
- [ ] Labels environment/service/region được giữ khi cần.
- [ ] Không biến metric log lines thành HTTP request counter.
- [ ] Không gộp prod/staging hoặc tenants ngoài mục tiêu.
- [ ] Kết quả raw và recorded đã so trên cùng evaluation times/window.
- [ ] Có bộ kiểm thử khi nguồn thiếu series, counter restart và metric schema đổi.

### 41.3. Hiệu năng và vận hành

- [ ] Baseline query latency/series count được đo trước thay đổi.
- [ ] Rule evaluation interval hợp scrape/ingestion và freshness.
- [ ] Rule group health/failure/missed evaluation được giám sát.
- [ ] Output cardinality và samples/day nằm trong budget.
- [ ] Query latency sau tối ưu được đo cùng điều kiện.
- [ ] Storage/remote write/retention và tenant limits được xem xét.
- [ ] Có cách kiểm tra stale recorded metric trong Grafana.
- [ ] Không giảm polling interval quá mức chỉ vì muốn đường vẽ mượt.
- [ ] Đã cân nhắc query cache/giữ query trực tiếp khi recorded không có lợi.

### 41.4. Grafana và alerting

- [ ] Grafana datasource đọc **đúng backend/tenant** chứa recorded series.
- [ ] Panel Unit phù hợp raw output, ví dụ Percent (0.0–1.0).
- [ ] Dashboard variables chỉ lọc labels vẫn còn trong recorded metric.
- [ ] Explore/Query inspector cho kết quả có thể giải thích.
- [ ] Dashboard giữ đường drill-down raw metrics/Loki/Tempo.
- [ ] Panel Transformations không bị coi là một phần của ruler.
- [ ] Alert rule dùng recorded metric đã kiểm tra evaluation lag/No Data.
- [ ] Recording rule không bị nhầm với notification policy hay alert rule.
- [ ] Không giả định một query trong panel có thể dùng trực tiếp ở mọi alert evaluator.

### 41.5. Quản trị thay đổi

- [ ] Rule files/provisioning được version-control theo hệ thống thích hợp.
- [ ] Query syntax và semantics đã được kiểm tra trong staging.
- [ ] Có rollout canary sang một vài panels trước.
- [ ] Có kế hoạch rollback trở lại query gốc.
- [ ] Data source UIDs/tenants/recorded names đúng khi chuyển môi trường.
- [ ] Có tài liệu metric contract và nơi tìm raw source.
- [ ] Khi bỏ metric, đã audit toàn bộ consumers.
- [ ] Cập nhật runbooks, alert queries và dashboard descriptions khi định nghĩa đổi.

---

## 42. Tổng kết

**Recording rule** phù hợp khi một phép tính PromQL có ý nghĩa ổn định được dùng nhiều lần và cần thống nhất hoặc giảm chi phí truy vấn. Nó làm cho các kết quả tổng hợp trở thành **time series có tên, labels, interval và lifecycle riêng**. Nhưng recorded series phải được xem như một **data product có contract**: đúng kiểu metric, đúng cửa sổ, đúng đơn vị, đúng labels, đủ mới và có owner.

**Dữ liệu SQL đã tổng hợp** phù hợp hơn khi nguồn là bảng events/giao dịch và mục tiêu là một bảng theo buckets, counts hoặc joins nghiệp vụ. Cần quản lý refresh, late events, unique keys và khả năng backfill; không tự coi SQL buckets và Prometheus counter rates là cùng một phép đo.

**Grafana** là lớp tiêu thụ và trực quan hóa những dữ liệu ấy. Một dashboard tốt dùng recorded metrics cho những góc nhìn phổ biến, giữ raw sources cho điều tra chuyên sâu, thể hiện rõ unit/freshness, liên kết tới logs/traces và không tạo cảm giác rằng một đường biểu đồ nhanh hơn tự động có nghĩa là số liệu đúng hơn.

Một quy trình bền vững là:

**Phát hiện lặp lại → xác định metric contract → đo chi phí → chọn tầng tổng hợp → thiết kế labels/window → kiểm chứng raw/aggregate → đo freshness/cardinality → triển khai dần → giám sát và bảo trì.**

---

## 43. Tài liệu tham khảo

Các tài liệu chính thức dưới đây giúp đối chiếu cú pháp/khả năng theo phiên bản backend và Grafana đang dùng. Bài tập không yêu cầu thay đổi production hoặc giả định các công cụ đều được cài đặt:

- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Best practices for recording rules](https://prometheus.io/docs/practices/rules/)
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Standard options and units](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Alerting fundamentals](https://grafana.com/docs/grafana/latest/alerting/fundamentals/)
- [Grafana Mimir documentation](https://grafana.com/docs/mimir/latest/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — Metrics-generator](https://grafana.com/docs/tempo/latest/metrics-generator/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [PostgreSQL — CREATE MATERIALIZED VIEW](https://www.postgresql.org/docs/current/sql-creatematerializedview.html)
- [PostgreSQL — REFRESH MATERIALIZED VIEW](https://www.postgresql.org/docs/current/sql-refreshmaterializedview.html)
- [PostgreSQL — Date/time functions](https://www.postgresql.org/docs/current/functions-datetime.html)
