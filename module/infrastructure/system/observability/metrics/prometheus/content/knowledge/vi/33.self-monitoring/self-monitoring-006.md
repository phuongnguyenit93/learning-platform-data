# Theo dõi thời gian truy vấn, mức đồng thời và truy vấn bị hủy

## Mục tiêu bài học và bối cảnh

Trong chương **Giám sát nội bộ** của module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus vừa là hệ thu thập metrics chuỗi thời gian, vừa là **PromQL query engine** phục vụ Grafana, API, recording/alerting rules và các công cụ vận hành. Một hệ vẫn scrape bình thường nhưng **query chậm, hàng đợi dài hoặc truy vấn bị hủy** có thể làm dashboard báo lỗi, rule đánh giá trễ và incident response mất dữ liệu đúng thời điểm quan trọng nhất.

Bài học giải quyết ba câu hỏi vận hành:

1. **Truy vấn mất thời gian ở giai đoạn nào?** Chờ slot, chuẩn bị truy vấn, đánh giá PromQL hay chờ HTTP/network/response?
2. **Mức đồng thời có chạm trần không?** Số query đang chạy khác gì số query đang chờ? Khi nào tăng `--query.max-concurrency` giúp ích, và khi nào chỉ làm OOM/CPU cao hơn?
3. **Truy vấn vì sao bị hủy?** Client đóng kết nối, Grafana đổi panel/time range, proxy timeout, Prometheus `--query.timeout`, max-samples, query-cost guardrail hay lỗi storage? Đo bằng nguồn bằng chứng nào, và giới hạn của từng metric là gì?

Sau bài, người học có thể:

- Hiểu vòng đời query từ HTTP/PromQL tới TSDB và ba nguồn log: Prometheus, reverse proxy, Grafana.
- Giải thích đúng metric `prometheus_engine_query_duration_seconds` là **Summary theo `slice`**, và không cộng p99 qua nhiều replicas.
- Phân biệt `queue_time`, `prepare_time`, `inner_eval` và `result_sort` với toàn bộ end-to-end HTTP latency.
- Đọc `prometheus_engine_queries` (running **hoặc waiting**) và `prometheus_engine_queries_concurrent_max` (trần query execution).
- Sử dụng histogram `prometheus_http_request_duration_seconds`, counter `prometheus_http_requests_total` và truy vấn PromQL phân loại theo `handler`, `code`.
- Giải thích vì sao **không có một metric mặc định duy nhất đo chính xác tất cả truy vấn bị client hủy**, và cách đối chiếu API errors, logs và proxy status.
- Bật/tắt query log `global.query_log_file` có kiểm soát, kiểm tra `prometheus_engine_query_log_enabled` và định danh query chậm.
- Dùng `stats=all` trong API để đọc timings/samples của **một query cụ thể**.
- Phân biệt lỗi `timeout`, `canceled`, `execution`, `too many samples` và các `query-cost` rejections theo phiên bản.
- Lựa chọn `--query.timeout`, `--query.max-concurrency`, `--query.max-samples` và optional `query-cost` guardrails hợp lý.
- Tạo dashboard và recording/alerting rules không gây thêm tải hoặc che mất replica lỗi.
- Thực hiện lab staging an toàn, runbook phân tích sự cố, bài tập có đáp án và checklist nghiệm thu.

**Phạm vi:** Prometheus **Server mode** có PromQL engine, bao gồm self-monitoring, Grafana và API. **Agent mode không cung cấp local PromQL/query API/rule engine**; với Agent cần giám sát query ở backend tập trung, không copy các Prometheus Server query metrics rồi mặc định chúng tồn tại. Metric names, API fields và feature flags cần đối chiếu với **phiên bản binary đang chạy**; không giả định mọi môi trường expose mọi series. Các con số, truy vấn và kết quả minh họa trong bài **không phải kết quả đo/kiểm thử production**.

## 1. Bản đồ đường đi một query và các nơi có thể bị chậm

### 1.1. Chuỗi xử lý

```mermaid
flowchart TD
    C["Grafana / curl / automation / rule evaluator"] --> P["Ingress / LB / proxy / auth"]
    P --> H["Prometheus HTTP handler"]
    H --> Q["PromQL engine / query parser"]
    Q --> W["Concurrency tracker / queue"]
    W --> E["Prepare query, selectors, TSDB querier"]
    E --> X["Evaluate ranges, joins, aggregates, functions"]
    X --> S["Sort / encode response"]
    S --> H
    H --> P
    P --> C
    R["Recording & alerting rules"] --> Q
    T["Local TSDB / remote read / store"] <--> E
```

Một lần nhấp Grafana panel có thể phát sinh **nhiều API requests** (một hoặc nhiều panel targets, nhiều datasources, refresh, instant + range). Một rule cũng dùng query engine dù không phải HTTP API request từ browser.

### 1.2. Các khoảng thời gian khác nhau

| Khoảng | Tính từ đâu đến đâu | Công cụ quan sát |
| --- | --- | --- |
| Browser end-to-end | Nhấn Run → render hoàn chỉnh | Browser DevTools/Grafana trace |
| Reverse proxy | Proxy nhận request → kết thúc downstream response | Nginx/Envoy/Ingress duration/response code |
| HTTP handler | Prometheus xử lý request/response | `prometheus_http_request_duration_seconds` |
| Query queue | Đợi slot từ query concurrency tracker | Engine `slice="queue_time"`, API `execQueueTime` |
| Query preparation | Parse/preprocess/prepare/selectors theo instrumentation | Engine `slice="prepare_time"`, API `queryPreparationTime` |
| Evaluation | Tính toán expression, đọc samples/aggregation | `slice="inner_eval"`, API `innerEvalTime` |
| Result sort | Sắp xếp output | `slice="result_sort"`, API `resultSortTime` |
| Query total | Tổng một query theo định nghĩa engine/stats | API `evalTotalTime`, `execTotalTime` |
| JSON/network/render | Mã hóa response, truyền, vẽ panel | HTTP/proxy/Grafana metrics |

**Không** kỳ vọng cộng bốn series Summary `queue_time + prepare_time + inner_eval + result_sort` rồi được chính xác HTTP p99: các quantiles không cộng được, timing scopes không giống nhau và còn encoding/network/proxy.

### 1.3. Bốn tình huống không nên đánh đồng

1. **Queue-bound:** `queue_time` tăng, số queries outstanding lớn, nhưng evaluation time một query bình thường.
2. **Compute-bound:** `inner_eval` tăng, CPU/throttling và query samples cao, concurrency chạm max.
3. **Storage-bound:** `prepare_time`/`inner_eval` có thể tăng theo I/O/remote read, disk/TSDB errors.
4. **Network/proxy-bound:** PromQL stats nhanh nhưng HTTP/proxy/Grafana latency cao, có 499/504 upstream.

Mỗi trường hợp cần giải pháp khác nhau. Chỉ tăng `--query.timeout` thường không loại bỏ nguyên nhân.

### 1.4. Giám sát độc lập khi Prometheus bị quá tải

Self-monitoring có giới hạn: khi query engine chậm hoặc Pod chết, nó có thể **không tự query được chính self-metrics của mình**. Để incident response đáng tin:
- Một Prometheus replica khác hoặc backend/monitoring độc lập scrape `/metrics`.
- Quan sát thêm `up`, `prometheus_ready`, Node/CPU/memory/disk, Kubelet readiness.
- Giữ labels `cluster`/`instance`/`replica` để biết nguồn nào chậm.
- Có đường Alertmanager/notification HA không phụ thuộc query API đang nghẽn.

Đừng coi dashboard “No data” là dấu hiệu mọi truy vấn đang 0ms.

## 2. Self-metrics của query engine: danh mục cần nhớ

### 2.1. Các nhóm metric chính

| Metric | Loại | Ý nghĩa đúng | Hạn chế |
| --- | --- | --- | --- |
| `prometheus_engine_query_duration_seconds` | Summary | Thời gian của từng giai đoạn, phân theo `slice` | Quantile không aggregate đúng giữa replicas |
| `prometheus_engine_query_duration_seconds_sum` | Summary sum | Tổng giây được quan sát cho một `slice` | Không phải total API/network request time |
| `prometheus_engine_query_duration_seconds_count` | Summary count | Số observations của một `slice` | Không nên tự xem là tổng HTTP requests |
| `prometheus_engine_queries` | Gauge | Số queries **đang chạy hoặc đang chờ** | Không phải running-only concurrency |
| `prometheus_engine_queries_concurrent_max` | Gauge | Số queries tối đa được phép thực thi đồng thời theo tracker | Giá trị `-1` khi không có active query tracker trong mã nguồn mới; không coi -1 là “âm công suất” |
| `prometheus_engine_query_samples_total` | Counter | Tổng samples logic tiêu thụ bởi queries (full windows per step) | Không đồng nghĩa physical disk reads |
| `prometheus_engine_query_samples_read_total` | Counter | Tổng samples evaluator thực đọc, đếm điểm mới trên overlapping windows | Không phải số bytes I/O |
| `prometheus_engine_query_log_enabled` | Gauge | 1 nếu query log bật, 0 nếu tắt | Không chứng minh mọi log line đã lưu thành công |
| `prometheus_engine_query_log_failures_total` | Counter | Lỗi ghi query log | Không phải số queries bị hủy |
| `prometheus_engine_query_rejected_total` | Counter theo `reason` | Reject bởi **query-cost** guardrail (khi feature được bật) | Không bao gồm mọi timeouts/cancellations |

**Kiểm tra `/metrics` trước khi viết dashboard.** Các phiên bản Prometheus không nhất thiết có mọi metric trong bảng, nhất là `query_samples_read_total` và `query-cost` metrics của phiên bản mới. Nếu metric không có, ghi *unavailable* thay vì thay bằng số 0 giả.

### 2.2. Vì sao không có metric mặc định “canceled_total” chung?

Query engine phân biệt các errors như `ErrQueryCanceled` và `ErrQueryTimeout`. Tuy nhiên **không có một counter self-metric tiêu chuẩn được bảo đảm** trên mọi bản Prometheus có dạng `prometheus_engine_query_canceled_total` để đại diện **mọi** client disconnect, proxy timeout và user cancel.

Muốn ước lượng canceled/aborted:
- HTTP API **error response** nếu client còn nhận được.
- Prometheus logs/query log khi có bản ghi.
- Proxy access logs, response code `499` (nếu là Nginx), client abort metrics.
- Grafana query/cancellation logs và request correlation IDs.
- Cờ timeout/guardrail, latency histogram và saturation metrics.

**Không** tự đặt một PromQL query `rate(prometheus_engine_query_canceled_total[5m])` rồi coi No data = 0 incidents. Nếu cần số hủy chính xác để làm SLO, thiết kế **instrumentation tại proxy/client/gateway** với contract về “canceled” rõ ràng.

### 2.3. Prometheus HTTP metrics nằm ở lớp khác

- `prometheus_http_requests_total{handler,code}` là Counter theo HTTP handler và response code.
- `prometheus_http_request_duration_seconds{handler}` là Histogram đo thời gian xử lý HTTP.
- `prometheus_http_response_size_bytes{handler}` là Histogram kích thước response.

Một `prometheus_http_requests_total{handler="/api/v1/query_range",code="503"}` có thể gắn với timeout/abort, nhưng **HTTP 503 không chỉ có một nguyên nhân**, và proxy 504 cũng chưa chắc đến được Prometheus handler. Luôn xem `errorType`/error text/logs tương ứng.

### 2.4. Không mất định danh replica

Self-metrics thường có `job`/`instance`/`cluster`/`prometheus_replica` từ scrape/external labels tùy hệ. Giữ chúng cho phép:
- Phát hiện Prometheus A nghẽn trong khi B khỏe.
- So giới hạn concurrency khác nhau do flags/rollout.
- Tránh aggregate p99 sai.
- Không che một replica down khi tính trung bình toàn cụm.

**Lưu ý:** `external_labels` thường **không tự xuất hiện trong local TSDB series** như client labels từ remote write; phải kiểm tra labels thực của datasource. Không hardcode `prometheus_replica` trong mọi selector nếu self-scrape chưa có nhãn đó.

## 3. Metric `prometheus_engine_query_duration_seconds`: Summary theo từng giai đoạn

### 3.1. Dạng dữ liệu

Đối với phiên bản có metric này, Prometheus thường expose:

```text
# TYPE prometheus_engine_query_duration_seconds summary
prometheus_engine_query_duration_seconds{slice="queue_time",quantile="0.5"} ...
prometheus_engine_query_duration_seconds{slice="queue_time",quantile="0.9"} ...
prometheus_engine_query_duration_seconds{slice="queue_time",quantile="0.99"} ...
prometheus_engine_query_duration_seconds_sum{slice="queue_time"} ...
prometheus_engine_query_duration_seconds_count{slice="queue_time"} ...
```

Đây là **Summary**, khác Histogram:
- Summary có quantiles tính **phía server** trên các observations.
- Summary có `_sum` và `_count` để tính **trung bình thời gian**.
- Summary quantiles **không thể được sum/avg qua nhiều replicas** để có p99 toàn cụm chính xác.
- `quantile="0.99"` có thể là `NaN` khi chưa có samples trong cửa sổ quan sát nội bộ; đó không phải p99 = 0.
- Summary quantile window/age buckets của Go client không nhất thiết trùng cửa sổ query PromQL tùy chọn.

### 3.2. Bốn `slice` quan trọng

| `slice` | Diễn giải | Khi tăng mạnh |
| --- | --- | --- |
| `queue_time` | Thời gian đợi slot truy vấn theo concurrency limiter | Nhiều queries đồng thời, slot bị chiếm lâu |
| `prepare_time` | Chuẩn bị execution/query plan/storage querier theo instrumentation | Selector/index setup, storage/TSDB pressure |
| `inner_eval` | Phần đánh giá PromQL expression | Heavy range vectors, joins, aggregates, regex/cardinality |
| `result_sort` | Sắp xếp kết quả | Output vector/matrix lớn, nhiều series |

**Không nhầm `queue_time` với remote-write queue**, vốn có các metrics `prometheus_remote_storage_*` khác. Bài này nói query concurrency.

### 3.3. Query p50/p90/p99 của *một* replica

```promql
prometheus_engine_query_duration_seconds{
  slice="queue_time",
  quantile="0.99"
}

prometheus_engine_query_duration_seconds{
  slice="inner_eval",
  quantile="0.99"
}
```

Đây là **quantiles nội bộ do Summary tính**, không phải p99 trong đúng 5 phút gần nhất. Grafana panel hiển thị nhiều `instance` phải giữ các series tách biệt; không viết `sum(...)` hay `avg(...)` rồi ghi “global p99”.

### 3.4. Trung bình queue time trong cửa sổ 5 phút

```promql
rate(
  prometheus_engine_query_duration_seconds_sum{
    slice="queue_time"
  }[5m]
)
/
clamp_min(
  rate(
    prometheus_engine_query_duration_seconds_count{
      slice="queue_time"
    }[5m]
  ),
  1e-9
)
```

Kết quả đơn vị **giây/observation**. Ví dụ `0.18` nghĩa queue time trung bình khoảng **180ms**. `clamp_min` tránh chia 0 nhưng nếu không có traffic vẫn có thể cho NaN/0 tùy hai counters; nên dùng thêm điều kiện `rate(_count[5m]) > 0` hoặc hiển thị No data.

### 3.5. Trung bình `inner_eval`

```promql
rate(
  prometheus_engine_query_duration_seconds_sum{
    slice="inner_eval"
  }[5m]
)
/
clamp_min(
  rate(
    prometheus_engine_query_duration_seconds_count{
      slice="inner_eval"
    }[5m]
  ),
  1e-9
)
```

Nếu queue time nhỏ nhưng inner eval tăng, tập trung vào **PromQL complexity, số series/samples, CPU, storage I/O**. Không nhất thiết tăng query concurrency, vì chạy nhiều heavy queries cùng lúc có thể làm thảm họa memory/CPU.

### 3.6. Tính mean toàn fleet từ `_sum`/`_count`, nhưng không tính quantile

Nếu các replicas chạy cùng metric semantics:

```promql
sum(
  rate(
    prometheus_engine_query_duration_seconds_sum{
      slice="inner_eval"
    }[5m]
  )
)
/
clamp_min(
  sum(
    rate(
      prometheus_engine_query_duration_seconds_count{
        slice="inner_eval"
      }[5m]
    )
  ),
  1e-9
)
```

Đây là **weighted fleet mean**, vì cộng duration và observation counts trước khi chia. Không đại diện p99 toàn fleet. Hãy giữ panels per-instance để phát hiện outlier; mean toàn fleet có thể che một replica bị nghẽn.

### 3.7. Histogram giai đoạn truy vấn trên một số bản mới

Trong một số phiên bản Prometheus mới, engine còn expose `prometheus_engine_query_duration_histogram_seconds` theo `slice`. Khi **đã xác minh metric có các `_bucket` classic histogram**, có thể tính p95 queue time bằng:

```promql
histogram_quantile(
  0.95,
  sum by (le, instance) (
    rate(
      prometheus_engine_query_duration_histogram_seconds_bucket{
        slice="queue_time"
      }[5m]
    )
  )
)
```

**Không copy vào mọi version**: metric này không nhất thiết có trong binary đang chạy; nếu exporter phát native histogram samples mà không có `_bucket` classic series, cần `histogram_quantile` phù hợp schema/PromQL native histograms. Chỉ aggregate histograms với cùng bucket boundaries và metric semantics. **Không sử dụng `histogram_quantile` với Summary `quantile` samples**.

## 4. Histogram HTTP: thời gian thực của API không giống thời gian engine

### 4.1. Vì sao HTTP latency cần một panel riêng?

Query engine chỉ là một phần. HTTP handler còn có thể chịu:
- Decode/validate parameters.
- JSON encode/serialize kết quả.
- Response transfer hoặc waiting do client đọc chậm.
- Compression/body size.
- Truy cập metadata endpoints không đánh giá PromQL.
- Web auth/proxy path (tùy instrumentation).

`prometheus_http_request_duration_seconds` đo **handler latency**, không gồm toàn bộ browser render/network từ client tới ingress; nên cần kết hợp proxy/Grafana SLI.

### 4.2. Tìm đúng nhãn `handler`

Một số releases expose handler labels như:

```promql
count by (handler) (
  prometheus_http_requests_total
)
```

Tùy Prometheus/router, nhãn có thể là `/api/v1/query` và `/api/v1/query_range`. Đừng giả định mọi handler luôn có sẵn nếu không có traffic, hoặc prefix/route thay đổi. Kiểm tra Table mode trước khi dựng selectors.

### 4.3. QPS và errors theo handler

```promql
sum by (instance, handler) (
  rate(
    prometheus_http_requests_total{
      handler=~"/api/v1/query(_range)?",
      code=~"2.."
    }[5m]
  )
)

sum by (instance, handler, code) (
  rate(
    prometheus_http_requests_total{
      handler=~"/api/v1/query(_range)?",
      code=~"4..|5.."
    }[5m]
  )
)
```

Phân nhóm HTTP code:
- 2xx: Request được phục vụ, **không nhất thiết dashboard render tốt**.
- 4xx: Invalid input/authorization/một số execution errors; không tự suy là client cancel.
- 5xx: Timeout/abort/internal/service upstream tùy handler; cần xem error body/logs.
- Proxy có thể trả 502/504 mà Prometheus không ghi code đó.

### 4.4. HTTP latency p95 theo handler/instance

Đối với classic histogram `_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le, instance, handler) (
    rate(
      prometheus_http_request_duration_seconds_bucket{
        handler=~"/api/v1/query(_range)?"
      }[5m]
    )
  )
)
```

Kết quả đơn vị giây. Nếu chỉ có native histogram mà không có `_bucket`, dùng phép tính native histogram tương thích PromQL version. **Không** cộng p95 của `query` với p95 `query_range` thành một tổng latency.

### 4.5. Tỷ lệ 5xx theo request, không đồng nghĩa cancellation rate

```promql
sum by (instance, handler) (
  rate(
    prometheus_http_requests_total{
      handler=~"/api/v1/query(_range)?",
      code=~"5.."
    }[5m]
  )
)
/
clamp_min(
  sum by (instance, handler) (
    rate(
      prometheus_http_requests_total{
        handler=~"/api/v1/query(_range)?"
      }[5m]
    )
  ),
  1e-9
)
```

Đây là tỷ lệ các HTTP 5xx **được Prometheus instrumented ghi nhận**. Có thể bao gồm timeout và các nguyên nhân khác; không bao gồm đủ client abort tại proxy nếu proxy đã cắt kết nối/không forward.

### 4.6. Phân biệt query engine và HTTP metrics bằng ví dụ

| Giả định | `queue_time` | `inner_eval` | HTTP p95 | Nghi vấn |
| --- | --- | --- | --- | --- |
| A | 2s | 100ms | 3s | Concurrency queue |
| B | 5ms | 3s | 4s | Query/TSDB/CPU |
| C | 5ms | 100ms | 4s | Serialization, response size, HTTP path |
| D | 5ms | 100ms | 200ms ở Prometheus; 5s ở Grafana | Proxy/network/Grafana |
| E | No data | No data | No data | Có thể self-scrape/Prometheus down hoặc phiên bản thiếu metric |

Số trên là **giả định**, không phải benchmark. Khi một phase không có observation, không coi là 0ms.

## 5. Mức đồng thời: `prometheus_engine_queries` không phải running-only

### 5.1. Hai gauges quan trọng

```promql
prometheus_engine_queries

prometheus_engine_queries_concurrent_max
```

Theo PromQL engine hiện hành:
- `prometheus_engine_queries`: **current number of queries being executed or waiting** — gồm queries đã vào hệ và chưa kết thúc, bất kể đã có slot chạy hay còn đợi.
- `prometheus_engine_queries_concurrent_max`: giới hạn **số queries đồng thời được thực thi** từ active query tracker.
- `--query.max-concurrency`: cấu hình trần chạy đồng thời của PromQL engine; mặc định được CLI tham khảo ghi là **20** cho Server mode, cần kiểm tra flags thực.
- Khi engine không có query tracker, mã nguồn có thể đặt `concurrent_max=-1`; không lấy -1 làm denominator.

**Quan trọng:** nếu `queries=30` và `concurrent_max=20`, **không có nghĩa 150% CPU capacity**. Nó có thể báo 20 queries đang chạy và khoảng 10 queries đang chờ (mô hình đơn giản), nhưng không có metric tách waiting chính xác chỉ từ hai gauges này.

### 5.2. Tại sao không trừ gauges để lấy queue length chính xác?

Rất dễ viết:

```promql
clamp_min(
  prometheus_engine_queries
  -
  prometheus_engine_queries_concurrent_max,
  0
)
```

Expression này có thể đưa ra **cận dưới gần đúng** số outstanding queries vượt trần, **không** phải queue length thực:
- Nếu `queries=15`/`max=20`, có thể vẫn có queries chờ trong các cơ chế con khác (TSDB locks/proxy/remote read), metric không đo các hàng đợi đó.
- Nếu `queries=30`/`max=20`, ít nhất có dấu hiệu outstanding vượt slot max, nhưng phases/tracker behavior có thể khiến không suy ra chính xác 10 đang chờ tại mọi thời điểm.
- Engine có thể có nhiều loại query (rule/query API) cạnh tranh slots; không phân loại client từ gauge này.
- Các gauges được scrape tại các thời điểm discrete, nên burst rất ngắn có thể hoàn toàn không được ghi nhận.
- Với nhiều replicas, PromQL vector matching phải đúng `job`/`instance`/`cluster` và xử lý `-1`/No data.

**Chẩn đoán đáng tin:** Kết hợp `prometheus_engine_queries` **và** `queue_time`, HTTP QPS/latency, query logs và per-replica CPU/TSDB. Không công bố “query queue size = N” chỉ từ phép trừ.

### 5.3. Quan sát áp lực concurrency theo từng replica

```promql
prometheus_engine_queries

prometheus_engine_queries_concurrent_max

(
  prometheus_engine_queries
  /
  prometheus_engine_queries_concurrent_max
)
and
(
  prometheus_engine_queries_concurrent_max > 0
)
```

Công thức cuối là **outstanding-to-limit ratio**, dùng như **chỉ báo áp lực**, **không** phải “tỷ lệ slot đang được sử dụng thực”. Do queries gồm waiting, tỷ số có thể **lớn hơn 1**. Biểu đồ cần tên rõ: “Outstanding queries / execution limit”. Khi có nhiều metrics labels, phép chia chỉ match khi labelsets tương thích; nếu không, dùng cùng bộ label select và matching như `on(job,instance)` đã kiểm chứng.

### 5.4. Mức peak trong cửa sổ

```promql
max_over_time(
  prometheus_engine_queries[5m]
)

max_over_time(
  prometheus_engine_queries[30m]
)
```

Các peak này là **max từ các samples đã được scrape**, không phải peak thực giữa hai lần scrape. Nếu scrape interval 30s và burst concurrency chỉ 2s, bạn có thể bỏ lỡ hoàn toàn. Dùng proxy logs/metrics ở tần suất tốt hơn hoặc tracing khi cần SLO chặt.

### 5.5. Ví dụ nhận diện bão hòa

Giả định:
- `max_concurrency=20`.
- Trong ngày thường, `engine_queries` dao động 0–6, queue p99 ~10ms.
- Khi Grafana refresh 100 panels đồng thời, `engine_queries` lên 35, queue p99 2s.
- Inner_eval p90 vẫn ~150ms, CPU còn headroom.

Nghi vấn **concurrency slot contention**. Các bước:
1. Xem Grafana refresh schedule và number of parallel panels.
2. Xem rule evaluation có cùng lúc với dashboard load hay không.
3. Xem query log phân loại nguồn API/rules và query patterns.
4. Tối ưu sampling/refresh, recording rules, caching/query frontend trước khi chỉnh limit.
5. Nếu CPU/RAM/TSDB còn dư và benchmark chứng minh, tăng concurrency **từng bước** trên canary.

Không tăng từ 20 lên 200 ngay: mỗi query nặng tiêu thụ memory/intermediate samples; OOM nguy hiểm hơn vài giây queue.

### 5.6. Concurrency slot và “busy” không giống Prometheus process utilization

Các workers khác của Prometheus cũng dùng tài nguyên: scrape/ingest, WAL/compaction, remote_write, HTTP, Go GC và rules. Một process CPU 100% không có nghĩa `prometheus_engine_queries=20`; có thể CPU được dùng cho ingestion hoặc compaction. Ngược lại, `engine_queries≈20` nhưng CPU thấp có thể do queries chờ storage I/O.

Đọc **CPU usage, throttling, memory working set, disk IOPS/latency, query samples/s** cùng với engine gauges mới kết luận nguyên nhân.

### 5.7. HA replicas và query routing

Một Prometheus HA pair có thể có:
- P-A giới hạn 20 queries, P-B 20 queries.
- Grafana datasource trỏ một load balancer gửi hết traffic tới P-A vì connection stickiness.
- P-B không tải nhưng P-A queue cao.

Không giải bằng `sum(prometheus_engine_queries)` rồi kết luận “40 slots có sẵn”. Cần xem **per-replica** routing/latency, còn recording/alerting rules vẫn được đánh giá riêng trên mỗi replica. Một query frontend/Thanos/Mimir query scheduler có thể tạo thêm tầng queue ngoài Prometheus.

## 6. Hàng đợi: `queue_time` tăng là dấu hiệu gì?

### 6.1. Cơ chế giới hạn cạnh tranh

Prometheus active query tracker quản lý số queries có thể chạy đồng thời. Một query đến khi hết slots có thể **đợi**; thời gian đó nằm trong budget timeout theo semantics engine/API. Nếu request bị hủy trong lúc đợi, nó có thể không đến bước evaluation.

```mermaid
sequenceDiagram
  participant G as Grafana/API
  participant P as Prometheus
  participant T as Query tracker (max=20)
  participant E as PromQL evaluator
  G->>P: /api/v1/query_range
  P->>T: Request execution slot
  alt Slot available
    T-->>P: acquired
    P->>E: evaluate
    E-->>P: result
    P-->>G: JSON success
  else All slots busy
    T-->>P: wait / queue
    Note over G,T: Query deadline/client cancel can expire here
    alt Slot becomes available
      T-->>P: acquired
      P->>E: evaluate
      E-->>P: result
      P-->>G: JSON
    else Deadline/cancel
      T-->>P: context ended
      P-->>G: timeout/abort if connection still open
    end
  end
```

**Không** coi queue timeout là “PromQL expression tính chậm”; biểu thức có thể nhẹ nhưng không bao giờ được nhận slot.

### 6.2. Tình huống A: queue cao, eval thấp

Chỉ số ví dụ:
- P-A `queue_time` mean 0.8s, `inner_eval` mean 0.05s.
- `prometheus_engine_queries` thường vượt max.
- Grafana có 150 concurrent panel fetches.
- CPU phần lớn chưa ở trần.

Ưu tiên tìm **burst fanout** và giảm concurrency phía client: Grafana max concurrent requests, dashboard refresh, query fanout, query frontend caching. Chỉ tăng `--query.max-concurrency` nếu đủ memory/CPU và test chứng minh có headroom.

### 6.3. Tình huống B: queue cao, eval cũng cao

Chỉ số:
- Query eval mean 5s, queue p99 10s.
- `prometheus_engine_query_samples_total` tăng mạnh.
- CPU cao và memory gần limit.

Lúc này slot bị chiếm lâu bởi heavy queries. **Tăng concurrency làm nhiều heavy queries chạy cùng lúc**, có thể tăng memory và gây OOM. Tối ưu PromQL, thu hẹp selectors/time ranges, giảm cardinality hoặc chuyển truy vấn đắt sang recording rules/query backend phân tán.

### 6.4. Tình huống C: queue cao nhưng query QPS thấp

Có thể:
- Một vài queries rất nặng giữ slots rất lâu.
- Rule evaluation nhóm lớn chiếm năng lực.
- Storage I/O hoặc remote-read latency cao.
- Query timeout quá dài giữ requests outstanding.
- Một Prometheus replica down làm toàn bộ traffic dồn sang replica còn lại.

Không chỉ dựa vào số requests/second. Cần thêm **duration**, in-flight gauges và query log/top query exemplars (nếu công cụ hỗ trợ).

### 6.5. Dashboard queue pressure với điều kiện dữ liệu có traffic

```promql
(
  rate(
    prometheus_engine_query_duration_seconds_sum{
      slice="queue_time"
    }[5m]
  )
  /
  rate(
    prometheus_engine_query_duration_seconds_count{
      slice="queue_time"
    }[5m]
  )
)
and
(
  rate(
    prometheus_engine_query_duration_seconds_count{
      slice="queue_time"
    }[5m]
  ) > 0
)
```

Công thức này loại bớt trường hợp không có observation mới. Nếu Summary labels có thêm fields khác hoặc metric absent, điều chỉnh selectors; không diễn giải No data là queue=0.

### 6.6. Đo tỷ lệ samples của quy mô truy vấn

```promql
rate(prometheus_engine_query_samples_total[5m])

rate(prometheus_engine_query_samples_read_total[5m])
```

Đơn vị samples/second theo **định nghĩa query engine**. `query_samples_total` đếm logical underlying samples, các range windows chồng lặp có thể đếm cùng sample nhiều lần. `query_samples_read_total` đếm newly read points theo evaluator (có khác biệt khi query-cost bật với subqueries), **không** phải chính xác bytes read từ ổ.

Kết hợp tăng sample rates với queue/eval để phát hiện workload đã đổi. Không kết luận “disk I/O = 2GB/s” từ một trong hai counters.

## 7. Phân biệt bị hủy, hết thời gian và bị từ chối do guardrails

### 7.1. Ma trận nguồn gốc và dấu hiệu

| Loại | Tín hiệu thông thường | Ai dừng truy vấn? | Đo ở đâu |
| --- | --- | --- | --- |
| **Client cancellation** | Browser/Grafana đóng request hoặc đổi dashboard, log `context canceled`/`query was canceled` | Client context bị cancel | Client/proxy logs; Prometheus logs nếu có |
| **Prometheus timeout** | API `503` + `errorType="timeout"` khi response còn mở | `--query.timeout` hoặc request `timeout` budget | HTTP counter/log/error JSON, query timings |
| **Proxy timeout** | Nginx/Ingress trả `504` hoặc gateway-specific | Proxy deadline trước upstream | Proxy logs/metrics, request correlation |
| **Client disconnect** | Nginx có thể ghi `499` (nonstandard) | Client đóng trước proxy response | Proxy access logs; có thể không có HTTP response tại Prometheus client |
| **Max samples in memory** | Query error “would load too many samples” | `--query.max-samples` | API error/log; memory/query size |
| **Query-cost guardrail** | `422 errorType="cost_limit"` với max series/samples read | Optional `query-cost` config | `prometheus_engine_query_rejected_total{reason=...}` |
| **Query-cost duration** | Thường `503 timeout`, đôi lúc execution/storage error | Optional max duration (`query-cost`) | API, `query_rejected_total{reason="max_duration"}` khi đúng điều kiện |
| **Storage/execution** | `422`/`errorType="execution"` hay error khác | Query/storage layer | API error/logs/TSDB health |
| **Invalid PromQL** | `400 bad_data` hoặc `422 execution` theo lỗi | Parser/validation/evaluator | API error text, dashboard |
| **Too many requests** | `429` tại proxy/gateway nếu cấu hình | Rate-limit policy | Proxy telemetry, không suy qua engine gauge |

Không có mapping 1:1 bất biến giữa HTTP code và root cause. Nhiều lớp có thể rewrite status; khi client đóng kết nối, ứng dụng không phải lúc nào còn gửi được response.

### 7.2. `ErrQueryCanceled` là gì?

Trong PromQL engine, cancellation được biểu diễn qua context:
- `context.Canceled` → `ErrQueryCanceled`.
- `context.DeadlineExceeded` → `ErrQueryTimeout`.
- Một query object có thể bị `Cancel()` gọi bởi client/request lifecycle.
- Cả query đang chờ slot và query đang evaluate đều có thể bị dừng nếu context đã kết thúc.

Vì vậy một query bị hủy có thể đã tiêu tốn CPU/samples trước đó, hoặc chỉ đợi queue. Không thể suy “canceled = Prometheus lỗi” từ một string; cần xác nhận **ai** hủy và **vì sao**.

### 7.3. Lúc nào client cancel là bình thường?

- Người dùng đổi time range hoặc dashboard trước khi query cũ hoàn thành.
- Grafana refresh panel trong khi request trước vẫn outstanding.
- Người dùng đóng browser tab hoặc chuyển page.
- Automation client có deadline ngắn hơn server và chủ động cancel.
- Query frontend thực hiện retry/hedging và hủy yêu cầu không còn cần thiết.

Đây có thể là hành vi **hợp lệ để tiết kiệm tài nguyên**. Tuy nhiên nếu tỷ lệ cancel tăng cùng latency, người dùng thấy dashboard lỗi và repeated retries, cần điều tra saturation/proxy/service SLO.

### 7.4. Timeout do server có nghĩa gì?

CLI Prometheus tham khảo:
- `--query.timeout`: thời gian tối đa trước khi query bị abort; default **2m** trên trang CLI hiện hành (cần kiểm tra binary đang dùng).
- Request có `timeout=<duration>` có thể **rút ngắn** deadline, không mở rộng vượt server ceiling.
- Timeout budget có thể bao gồm **thời gian chờ slot**, không chỉ inner evaluation.
- 503 `errorType="timeout"` thường cho timeout được trả bởi Prometheus API, nhưng một lỗi khi expanding storage series có thể xuất hiện dưới 422 execution theo trường hợp.

**Không** tăng timeout từ 2m lên 20m mà chưa xem nguyên nhân queue/eval. Nó có thể khiến heavy queries giữ resources lâu hơn và làm tình hình tệ hơn.

### 7.5. `--query.max-samples` và query-cost samples-read khác nhau

- `--query.max-samples`: giới hạn samples một query có thể nạp vào bộ nhớ khi evaluate, mặc định tham khảo **50.000.000**; query vượt ngưỡng báo lỗi.
- `global.query_max_samples_read` dưới feature `query-cost`: giới hạn **số samples đọc** theo semantics feature, không phải in-memory sample ceiling giống hệt.
- `global.query_max_series`: giới hạn series touched/read theo semantics feature.
- `global.query_max_duration`: duration guardrail có thể thay đổi timeout ceiling khi feature bật.

**Không** đổi `--query.max-samples` vì nhìn `samples_read_total` mà coi đó là cùng metric; phải hiểu hai budgets khác nhau.

### 7.6. 499 là số liệu của proxy, không phải Prometheus standardized API code

Nginx có mã **499** khi client đóng request trước khi Nginx gửi response (status extension), hữu ích để đo client abort ở ingress. **499 không phải HTTP status được tiêu chuẩn hóa** và không phải mặc định được Prometheus handler xuất ra.

Ví dụ dashboard proxy:

```text
Nginx access log:
  request_id=abc route=/api/v1/query_range
  upstream_response_time=4.2s
  status=499

Prometheus:
  engine query_queue_time tăng
  query canceled / context canceled trong log nếu có

Grafana:
  panel request được hủy khi người dùng đổi time range
```

Chưa thể kết luận lỗi ở Prometheus chỉ từ 499; phân biệt user cancel bình thường và queue/latency thật sự bất thường.

### 7.7. Không mọi query hủy đều hiện trong query log

`global.query_log_file` rất hữu ích nhưng:
- Query bị chặn trước khi vào engine hoặc fail auth ở proxy **không xuất hiện** như executed query.
- Query hủy sớm/trong construction hay khi process crash có thể không ghi đầy đủ JSON line, tùy phiên bản.
- Một log line có timings không tự chứng minh client đã nhận response.
- Query log cần được rotate và có thể chứa **full PromQL expression**, là dữ liệu nhạy cảm.

Kết hợp query log, HTTP response, client/proxy telemetry thay vì lấy một log file làm nguồn sự thật tuyệt đối.

## 8. Query concurrency và limits: những cờ cần hiểu trước khi chỉnh

### 8.1. CLI của Prometheus Server

```text
--query.max-concurrency=20
--query.timeout=2m
--query.max-samples=50000000
```

Đây là **giá trị default tham khảo từ CLI tài liệu đang tra**, không phải cờ đã đọc trên cluster của người học. Dùng `prometheus --help`, `/api/v1/status/flags` và binary version để xác nhận thực tế. Các cờ này thuộc Server mode và không có ý nghĩa local query trên Agent.

### 8.2. Tăng concurrency có những trade-offs nào?

Nếu đổi từ `max_concurrency=20` lên `40`:
- Có thể giảm **queue_time** nếu CPU/RAM/TSDB còn dư và queries ngắn.
- Có thể tăng **CPU contention, peak memory, TSDB read amplification** nếu queries đắt.
- Có thể giảm latency một số clients nhưng tăng timeouts chung vì overload.
- Có thể làm rule evaluations cạnh tranh nhiều hơn với dashboard queries.
- Concurrency mới không tăng số cores hoặc bandwidth của PVC/remote backend.

Cần **canary benchmark dưới cùng workload**, so request rates/errors, queue/inner_eval, memory, CPU và rule missed iterations.

### 8.3. Query timeout không phải SLA end-to-end

Một panel Grafana có:
- Grafana client timeout 30s.
- Ingress timeout 20s.
- Prometheus `--query.timeout=2m`.

Một query mất 25s có thể bị proxy cắt ở 20s, dù server chưa đạt 2m. Khi truy vấn bị cancel theo context, metrics engine/HTTP có thể phản ánh aborted; cần đối chiếu các layers.

**Một sơ đồ deadline:**

```text
Browser panel deadline = 30s
        |
Ingress proxy timeout = 20s  <-- deadline có thể thắng
        |
Prometheus query timeout = 120s
        |
Query queue + eval + response
```

Sửa root cause bằng cách điều chỉnh thiết kế một cách phối hợp; tăng mọi timeout vô hạn không phải chiến lược bền vững.

### 8.4. Query-cost là feature tùy chọn, không mặc định

Một số phiên bản Prometheus mới hỗ trợ `--enable-feature=query-cost`; khi bật có các giới hạn **reloadable trong `prometheus.yml`**:

```yaml
global:
  query_max_series: 250000
  query_max_samples_read: 20000000
  query_max_duration: 45s
```

**Ví dụ trên không phải khuyến nghị production:** các con số là giả định; feature chỉ có hiệu lực nếu binary/version hỗ trợ và `query-cost` được bật. Quan trọng:
- Áp dụng cho **mọi** queries engine đánh giá, kể cả **recording/alerting rules**; không chỉ anonymous API.
- Một query vượt series/samples-read limit có thể trả `422 errorType="cost_limit"`.
- Duration guardrail có thể cho `503 timeout`, nhưng trường hợp storage expand có thể trả `422 execution`.
- Tham số per-request `max_series`, `max_samples_read`, `max_query_duration` chỉ được **siết thấp hơn** operator ceiling, không được mở rộng; yêu cầu vượt ceiling bị `400 bad_data`.
- `prometheus_engine_query_rejected_total` với `reason=max_series|max_samples_read|max_duration` **chỉ được đăng ký khi feature bật** trong mã nguồn tham khảo.
- `reason="max_duration"` **không đếm** timeout do `--query.timeout` hoặc request `timeout` thông thường.

### 8.5. Đo tỷ lệ guardrail rejections đúng mục đích

```promql
sum by (instance, reason) (
  increase(
    prometheus_engine_query_rejected_total[15m]
  )
)
```

Chỉ dùng sau khi xác nhận metric có mặt và feature đang hoạt động. Một metric `reason="max_samples_read"` tăng có nghĩa queries đọc vượt guardrail, **không đồng nghĩa client hủy query**.

Nếu feature không bật:
- Metric absent là hành vi dự kiến, không phải zero rejections có thể kiểm chứng.
- Dùng HTTP/API error logs và `--query.max-samples`/timeout cũ để chẩn đoán.
- Không dựng alert “cost rejection = 0” mà dựa trên `absent()` và cho rằng feature đã bảo vệ.

### 8.6. Query limits có thể làm rules ngừng đánh giá

Nếu mới bật `query_max_series` hoặc `query_max_samples_read` thấp:
- Một alerting rule có expression quét nhiều series có thể bị từ chối.
- Không tạo output series hoặc không evaluate đúng theo `for`.
- Recording rule bị mất output/cập nhật.
- `prometheus_rule_evaluation_failures_total` hoặc rule group missed iterations có thể tăng.

**Do đó thay limit phải có test rules**, cả dashboard queries và alerting pipelines; không triển khai một ngưỡng guardrail chỉ bằng cách đo UI thành công.

## 9. API `stats=all`: xem thời gian và samples của một truy vấn cụ thể

### 9.1. Tại sao API stats bổ sung cho self-metrics?

Self-metrics là **thống kê gộp** theo instance và phase, không mang raw query text hay nguồn caller để tránh cardinality. Khi `inner_eval` tăng, cần biết **truy vấn nào** gây ra. Prometheus HTTP API hỗ trợ tham số `stats` cho `/api/v1/query` và `/api/v1/query_range`, trả timings và sample stats cho **query đang được đo**.

Không dùng `stats=all` cho mọi dashboard query nếu không cần, vì logging/extra stats có overhead; bật có chủ đích trong debugging.

### 9.2. Instant query có statistics

```bash
curl -sSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'stats=all'
```

Đây là request đọc, dùng endpoint nội bộ/trên staging có quyền. Trong production có TLS/SSO, cần dùng service credential phù hợp và tránh sao chép query/labels nhạy cảm vào ticket.

### 9.3. Phản hồi `data.stats` minh họa

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [],
    "stats": {
      "timings": {
        "evalTotalTime": 0.009,
        "execQueueTime": 0.001,
        "execTotalTime": 0.010,
        "innerEvalTime": 0.007,
        "queryPreparationTime": 0.001,
        "resultSortTime": 0.0001
      },
      "samples": {
        "totalQueryableSamples": 14,
        "samplesRead": 14,
        "peakSamples": 14
      }
    }
  }
}
```

**JSON trên chỉ là mẫu minh họa rút gọn**, không phải output đã thu. Các trường/ý nghĩa chi tiết `stats` thay đổi theo version/feature; kiểm tra response thực. Nếu query trả lỗi, `stats` có thể không được trả đầy đủ như mẫu thành công.

### 9.4. Ý nghĩa các timings

| JSON `data.stats.timings` | Diễn giải |
| --- | --- |
| `execQueueTime` | Đợi query slot từ concurrency tracker |
| `queryPreparationTime` | Chuẩn bị evaluation (selectors/query plan theo engine) |
| `innerEvalTime` | Thời gian đánh giá expression |
| `resultSortTime` | Sort kết quả |
| `evalTotalTime` | Thời gian evaluation tổng theo engine stats |
| `execTotalTime` | Thời gian execution tổng theo engine stats |

Dùng phase breakdown để biết một query chậm vì **chờ slot** hay **thực thi nặng**. Không tự coi `execTotalTime` là HTTP end-to-end, vì JSON serialization, proxy/network và Grafana render có thể nằm ngoài.

### 9.5. Ý nghĩa sample stats

- `totalQueryableSamples`: lượng logical underlying sample consumption; range windows có thể đọc logic cùng samples nhiều lần qua steps.
- `samplesRead`: samples evaluator đọc theo semantics engine, tránh đếm lại những điểm trong overlapping range windows; không đại diện physical storage I/O bytes.
- `peakSamples`: peak samples in-memory trong execution khi API/version cung cấp; quan trọng với `--query.max-samples`.
- `seriesTouched`: series được chạm trong execution, **cộng theo các selectors**; lặp selector có thể đếm lại cùng một series.
- `totalQueryableSamplesPerStep` và `samplesReadPerStep`: tùy `stats=all` và feature flags/config per-step statistics.

Đối với native histograms, một histogram in-memory có thể có trọng số tài nguyên khác float sample; không lấy số sample giản lược làm ước lượng RAM tuyệt đối.

### 9.6. Range query và lựa chọn `step`

```bash
curl -sSG 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by(job) (rate(http_requests_total[5m]))' \
  --data-urlencode 'start=2026-12-06T08:00:00Z' \
  --data-urlencode 'end=2026-12-06T08:10:00Z' \
  --data-urlencode 'step=30s' \
  --data-urlencode 'stats=all'
```

Đây là ví dụ một cửa sổ **10 phút cố định** để giảm tải. Không giả định mọi environment có `http_requests_total` hoặc data ở ngày này. Với cùng query/time range:
- `step=15s` tạo nhiều evaluation points hơn `step=60s`.
- Range vectors/subqueries có thể đọc overlapping windows; cost không giảm luôn tuyến tính theo step.
- `limit=<N>` giới hạn **series trả về** ở một số query types, **không phải** bảo đảm query đọc ít samples.
- Tối ưu high-cardinality selectors, tránh query toàn bộ cluster nhiều năm trong một request.

### 9.7. Bật `cost=true` chỉ khi có feature

Với `--enable-feature=query-cost` và API version hỗ trợ:

```bash
curl -sSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up' \
  --data-urlencode 'stats=all' \
  --data-urlencode 'cost=true'
```

`data.cost` có thể so `estimated.seriesTouched/samplesRead` với `actual`. Đây là estimate thông tin, **không phải** số được dùng tự động để từ chối query; guardrails dựa trên actual running cost. Cost estimation có overhead và chiếm concurrency slot. Nếu feature tắt, không diễn giải absence của `data.cost` là 0 cost.

### 9.8. So query cùng expression nhưng hai replicas khác nhau

Để chẩn đoán P-A chậm hơn P-B, cần đảm bảo:
- Cùng expression, start/end/step/`stats` và môi trường dữ liệu/retention.
- Cùng version/query flags/remote_read config.
- Cùng cặp target/series cardinality hoặc hiểu sai khác.
- Không có load imbalance do Grafana/proxy.
- Đồng hồ và sample freshness đủ gần.
- Đo nhiều observations, không so một request ngẫu nhiên rồi kết luận.

Một query `execQueueTime` trên P-A 2s còn P-B 5ms là dấu hiệu cần điều tra concurrency, chứ chưa chứng minh P-A thiếu CPU nếu P-B phục vụ ít dashboard traffic hơn.

## 10. Query log: tìm câu PromQL nào chiếm thời gian

### 10.1. Bật query log trong `global`

Trong **`prometheus.yml`**:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  query_log_file: /prometheus/query.log
```

`query_log_file` nằm dưới `global`. Sau khi thay đổi config, Prometheus cần **reload** hợp lệ theo công cụ đang dùng (SIGHUP/Operator config reloader; `/-/reload` chỉ khi lifecycle được bật qua kênh tin cậy). Không mở lifecycle API public để bật debug.

**Quan trọng:** `query_log_file` **không** thuộc `web.yml` TLS/Basic Auth, không phải CLI `--query.max-concurrency`, và không tự tồn tại nếu chưa cấu hình.

### 10.2. Xác nhận query log thực hoạt động

```promql
prometheus_engine_query_log_enabled

increase(prometheus_engine_query_log_failures_total[15m])
```

- `query_log_enabled=1`: query log được bật theo self-metric.
- `query_log_enabled=0`: tắt (không có query log bình thường).
- `query_log_failures_total` tăng: có query log write failures, cần kiểm tra file permissions/disk/path.
- `No data`: self-scrape down, metric không tồn tại hoặc không được thu thập; không thay bằng 0.

Bật log nhưng file không thể ghi có thể khiến việc chẩn đoán thiếu một phần dữ liệu; giám sát filesystem và log rotation.

### 10.3. Định dạng JSON lines theo tài liệu

Ví dụ JSON một query:

```json
{
  "params": {
    "query": "up == 0",
    "start": "2026-12-06T08:00:00Z",
    "end": "2026-12-06T08:00:00Z",
    "step": 0
  },
  "stats": {
    "timings": {
      "evalTotalTime": 0.012,
      "execQueueTime": 0.003,
      "execTotalTime": 0.015,
      "innerEvalTime": 0.008,
      "queryPreparationTime": 0.002,
      "resultSortTime": 0.0001
    }
  },
  "ts": "2026-12-06T08:00:01Z",
  "httpRequest": {
    "clientIP": "10.0.0.15",
    "method": "GET",
    "path": "/api/v1/query"
  }
}
```

**Ví dụ giả định**, không phải log thực. Tùy phiên bản, các trường có thể khác hoặc xuất hiện theo loại request. Query log có thể thêm `ruleGroup` với `file` và `name` cho recording/alerting rule evaluations.

### 10.4. Những câu query log trả lời được

- Câu PromQL nào có `execQueueTime` cao?
- Có những range queries `step` rất nhỏ và `start-end` rất dài?
- Một rule group có gây tải bất thường vào thời điểm evaluation?
- Một caller IP có phát sinh nhiều queries chậm liên tục?
- Cấu hình mới làm `queryPreparationTime`/`innerEvalTime` tăng?
- Có queries lỗi/hủy trước khi ghi log không? Cần kết hợp HTTP/proxy/logs.

**Không** coi `httpRequest.clientIP` trong query log là người dùng cuối: tài liệu nêu nó là **network client IP** nhận được bởi Prometheus, không lấy `X-Forwarded-For`. Sau reverse proxy, client IP có thể là IP proxy. Muốn biết user/service identity cần audit log **tại trusted proxy/SSO**.

### 10.5. Phân biệt query log với active query tracker

Có **hai cơ chế dễ nhầm**:
- `global.query_log_file`: JSON log về các queries theo hướng dẫn query logging, có timings và query text.
- **Active query tracker**: theo dõi queries đang thực thi và concurrency, có thể lưu thông tin để báo các queries đang active sau crash theo cấu trúc runtime/version.

Không giả định file active-query tracker là JSON query log có thể tail thay thế. Không sửa/xóa state active queries chỉ để giảm queue; có thể ảnh hưởng query engine consistency và crash diagnosis.

### 10.6. Dùng query log tạm thời khi cần, có bảo vệ dữ liệu

Query text có thể chứa:
- Hostnames, namespace, service paths nội bộ.
- Label values nhạy cảm, tenant/PII nếu instrumentation sai.
- Tên rules, filenames hoặc route context.
- Time range và thói quen truy vấn của người dùng.

Yêu cầu:
1. Đặt query log trên volume có capacity, không gây đầy TSDB PVC.
2. Quyền file tối thiểu; không log raw secrets.
3. Rotate bên ngoài vì Prometheus **không tự rotate query log** theo hướng dẫn chính thức.
4. Set retention phù hợp chính sách.
5. Trích evidence có redaction, không đưa log đầy đủ vào chat/ticket công khai.
6. Tắt query logging sau khi xử lý nếu chính sách chỉ cho bật debug ngắn hạn.
7. Giám sát `query_log_failures_total` và disk usage.

### 10.7. Query log không phải hệ đo tỷ lệ hủy hoàn hảo

Một canceled request có thể:
- Đã vào engine và có log line.
- Bị hủy khi còn chờ/parse, chưa được ghi như query đã hoàn tất.
- Bị proxy trả 499 trước khi tới Prometheus.
- Bị client timeout rồi Prometheus vẫn xử lý thêm một thời gian theo pipeline.
- Bị server timeout và có error JSON nếu client còn kết nối.

Cần một contract nhất quán về **những gì được tính là “query canceled”** trước khi đưa tỷ lệ vào SLO.

## 11. Grafana, proxy, API và recording rules: tải query đến từ đâu?

### 11.1. Một Grafana dashboard có thể fanout ra nhiều requests

Ví dụ một dashboard có:
- 25 panels, mỗi panel 2 expressions.
- Refresh mỗi 10 giây.
- 10 người xem cùng lúc.
- Một số panels gọi `/query_range`, một số `/query`.

Con số upper-bound theo giả định đơn giản: `25 × 2 × 10 = 500` target query evaluations mỗi refresh nếu mọi panels/users gửi riêng và không cache/dedup. Trong thực tế Grafana có caching/batching/data frame optimizations khác nhau; dùng **API/proxy telemetry** để đo QPS thật.

Khi refresh đồng thời có thể gây **burst queue**, dù average QPS không cao. Trước khi tăng concurrency, xét giảm refresh frequency, thu hẹp interval/step, dùng recording rules hợp lý và query frontend caching có kiểm soát.

### 11.2. Kiểm tra Grafana Query Inspector

Grafana Query Inspector/Network tab giúp thấy:
- Datasource và request path/query expression.
- Request timing/status/response size.
- Time range, step, maxDataPoints, interval.
- Lỗi timeout, cancellation hoặc backend response body.
- Những queries trùng nhau từ nhiều panels.

Đừng copy token/cookie hoặc labels nhạy cảm khi xuất inspector. Nếu Grafana báo request canceled, cần xem **người dùng đổi dashboard**, polling lifecycle hay backend đã thực sự timeout.

### 11.3. Proxy có những chỉ số bổ sung

Tại Nginx/Envoy/Ingress/Gateway, cần giám sát theo route/datasource:
- Request rate, 2xx/4xx/5xx/499/504 (tùy proxy).
- `request_time`, `upstream_response_time` hoặc HTTP server duration histogram.
- Active connections, retries, rate limiting, upstream errors.
- Request ID, client identity đã auth, source network.
- Upstream destination (Prometheus A hay B).

**Nginx 499** thường là client đóng connection; **504** thường là gateway timeout. Chúng không phải metric mặc định trong `prometheus_http_requests_total`. Để biết root cause, correlation qua time windows và request IDs, không chỉ so tổng 5xx.

### 11.4. Query frontend và long-term backend có thêm queues

Với Thanos/Mimir/Cortex hoặc query frontend:
- Query scheduler và frontend có concurrency/queues/rate limits riêng.
- Prometheus local metrics không bao phủ toàn bộ **central query path**.
- Grafana truy vấn datasource Mimir sẽ không nhất thiết chạy PromQL engine của local Prometheus scraper.
- Tăng `--query.max-concurrency` trên local Prometheus **không chữa** scheduler queue tại backend.

Phải xác định **datasource** Grafana trỏ tới và query execution owner. Trường hợp Prometheus Agent, nguồn metrics/query thuộc backend, không phải Agent local.

### 11.5. Recording rules cũng gọi engine nhưng không phải HTTP traffic

Một recording/alerting rule:
- Được Prometheus rule manager kích hoạt theo evaluation interval.
- Gọi query engine để tính expression.
- Có thể tranh giành CPU/memory và query concurrency với API.
- Có metrics như `prometheus_rule_group_last_duration_seconds`, `prometheus_rule_group_interval_seconds`, `prometheus_rule_group_iterations_missed_total`, `prometheus_rule_evaluation_failures_total` (xác minh version).
- Không được đếm như HTTP request mới tới `/api/v1/query` chỉ vì nó dùng cùng PromQL expression.

Vì vậy lúc `prometheus_engine_queries` tăng mà HTTP QPS gần như không tăng, hãy kiểm tra **rule group execution**, không kết luận metric bị sai.

### 11.6. Rule evaluation bị chậm gây hậu quả

Nếu một rule group có interval 30s nhưng mất 45s để evaluate:
- Có nguy cơ missed iterations.
- Alert `for` có thể bị đánh giá thiếu đều.
- Recording rule output có thể trễ và khiến dashboards sử dụng recording series bị stale.
- Cùng lúc tăng CPU và `inner_eval`.

Không chỉ tối ưu dashboard mà quên rules. Với yêu cầu hoạt động liên tục, ưu tiên khôi phục rule evaluator đúng SLA hơn việc tăng giới hạn API.

### 11.7. So rule duration với rule interval

```promql
prometheus_rule_group_last_duration_seconds

prometheus_rule_group_interval_seconds

(
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
)
and
(
  prometheus_rule_group_interval_seconds > 0
)
```

Đây là **tỷ lệ thời gian đánh giá lần gần nhất / interval** (khi metrics/labels khớp), không phải phần trăm CPU hoặc p99. Khi tỷ số gần/qua 1, cần xem rule group pressure/missed iterations. Nhớ tính nguồn lực các rules có thể chạy đồng thời hay tuần tự theo cài đặt/version.

## 12. Thiết kế dashboard tự giám sát truy vấn

### 12.1. Dashboard phải trả lời được bốn câu hỏi

Một dashboard tối thiểu:

| Khối | Panels nên có | Hành động khi bất thường |
| --- | --- | --- |
| Query traffic | HTTP QPS/error ratio theo `handler/code`, per-instance | Xác định client/backend nào tăng tải |
| Latency | HTTP p50/p95/p99, engine `queue_time` và `inner_eval` Summary | Phân loại queue-bound hay compute-bound |
| Concurrency | `engine_queries`, `concurrent_max`, outstanding/limit indicator | Xem slot pressure, burst và per-replica imbalance |
| Cost & failures | Samples logical/read rates, rule failures, timeout/499/504, query log health | Tìm expensive queries và nguồn cancel |
| Infrastructure | CPU usage/throttling, memory, disk I/O, TSDB head series, restarts/`up` | Phân biệt compute/storage/capacity |

Giữ nhãn `cluster`/`instance`/`replica` theo datasource labels thực. Với HA, một cluster avg có thể xanh dù P-A đang timeout toàn bộ.

### 12.2. Panel 1 — Engine outstanding and limit

```promql
prometheus_engine_queries

prometheus_engine_queries_concurrent_max
```

Dùng hai lines/scales cùng đơn vị **queries**. Đặt tên panel “Outstanding queries (running + waiting) vs execution limit”, không “Active CPU query utilization”.

### 12.3. Panel 2 — Queue mean và evaluation mean

```promql
rate(
  prometheus_engine_query_duration_seconds_sum{
    slice="queue_time"
  }[5m]
)
/
clamp_min(
  rate(
    prometheus_engine_query_duration_seconds_count{
      slice="queue_time"
    }[5m]
  ), 1e-9
)

rate(
  prometheus_engine_query_duration_seconds_sum{
    slice="inner_eval"
  }[5m]
)
/
clamp_min(
  rate(
    prometheus_engine_query_duration_seconds_count{
      slice="inner_eval"
    }[5m]
  ), 1e-9
)
```

Đơn vị **seconds per observation**. Khi count rate thấp, metrics dễ nhiễu; gắn kèm observation QPS và No data indicator.

### 12.4. Panel 3 — HTTP request p95, QPS, 5xx

```promql
histogram_quantile(
  0.95,
  sum by (le, instance, handler) (
    rate(
      prometheus_http_request_duration_seconds_bucket{
        handler=~"/api/v1/query(_range)?"
      }[5m]
    )
  )
)

sum by (instance, handler) (
  rate(
    prometheus_http_requests_total{
      handler=~"/api/v1/query(_range)?"
    }[5m]
  )
)

sum by (instance, handler, code) (
  rate(
    prometheus_http_requests_total{
      handler=~"/api/v1/query(_range)?",
      code=~"5.."
    }[5m]
  )
)
```

Một API 503 tăng khi p95 queue tăng có thể là timeout do saturation, nhưng vẫn cần log/errorType/proxy timeouts để biết chính xác.

### 12.5. Panel 4 — Query samples consumed

```promql
sum by (instance) (
  rate(prometheus_engine_query_samples_total[5m])
)

sum by (instance) (
  rate(prometheus_engine_query_samples_read_total[5m])
)
```

Hiển thị separate series; không cộng hai metrics thành “total samples”, vì chúng đo **hai cách đếm khác nhau**. Rate tăng theo dashboard reload có thể là nguyên nhân eval cost tăng dù cardinality storage không đổi.

### 12.6. Panel 5 — Rules và log health

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])

increase(prometheus_rule_evaluation_failures_total[15m])

prometheus_engine_query_log_enabled

increase(prometheus_engine_query_log_failures_total[15m])
```

Không ghép 4 metric khác đơn vị vào một axis duy nhất. Có thể dùng table/status panels. Query log disabled là bình thường khi chính sách không bật logging; đừng tự phát alert “query_log_enabled=0” trừ khi policy buộc luôn bật.

### 12.7. Panel 6 — Failure classification có tính toán từ nguồn phù hợp

- **Prometheus HTTP 503/5xx:** từ `prometheus_http_requests_total`, chỉ là status evidence.
- **Proxy 499/504:** từ log/metrics proxy tương ứng, không phải Prometheus HTTP metric.
- **Grafana errors/cancellations:** từ datasource/plugin logs hoặc telemetry.
- **Query-cost rejections:** từ `prometheus_engine_query_rejected_total` chỉ khi feature bật.
- **Server query timeouts:** từ JSON `errorType`/request logs; không có universal default timeout-specific self counter được bảo đảm.

Đưa các đường log/correlation links vào Grafana dashboard. Không gán tên panel “Canceled queries/s” dựa duy nhất trên tất cả 5xx.

### 12.8. Khắc phục dashboard tự gây thêm tải

Một dashboard self-monitoring chạy 5s refresh và nhiều `histogram_quantile` trên hàng chục replicas có thể tạo thêm queries giữa sự cố. Khuyến nghị:
- Refresh 30s/1m hoặc theo alerting SLO.
- Dùng recording rules cho aggregations hợp lệ khi biểu thức nặng.
- Giới hạn series selectors theo `job`/`instance`.
- Dùng independent monitoring backend nếu local query engine quá tải.
- Không truy vấn toàn bộ historical queries nhiều ngày ở mỗi refresh.
- Chọn panels/queries tối giản có đủ thông tin để triage.

## 13. Alerting và recording rules cho hiệu năng truy vấn

### 13.1. Ngưỡng chỉ là ví dụ

Những expressions dưới đây là mẫu cần **kiểm tra metrics, labels, phiên bản và SLO** trước khi đưa vào môi trường thật. Đặc biệt, `prometheus_engine_queries` đếm **running + waiting**, nên một threshold của nó chỉ nói áp lực outstanding, không đo chính xác % execution slots bận. Hệ tự đánh giá alerting rules cũng có thể bị nghẽn khi Prometheus quá tải; alert critical cần một người quan sát độc lập hoặc replica HA khác.

### 13.2. Mẫu rule group

```yaml
groups:
  - name: prometheus-query-self-monitoring
    interval: 30s
    rules:
      - alert: PrometheusQueryOutstandingNearLimit
        expr: |
          (
            prometheus_engine_queries
            /
            prometheus_engine_queries_concurrent_max
          ) > 0.85
          and
          prometheus_engine_queries_concurrent_max > 0
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Prometheus {{ $labels.instance }} outstanding queries cao'
          description: >-
            Outstanding/execution limit > 85%.
            KHÔNG phải phần trăm active slots;
            kiểm tra queue time và CPU/memory.

      - alert: PrometheusQueryQueueMeanHigh
        expr: |
          (
            rate(
              prometheus_engine_query_duration_seconds_sum{
                slice="queue_time"
              }[5m]
            )
            /
            clamp_min(
              rate(
                prometheus_engine_query_duration_seconds_count{
                  slice="queue_time"
                }[5m]
              ), 1e-9
            )
          ) > 0.5
          and
          rate(
            prometheus_engine_query_duration_seconds_count{
              slice="queue_time"
            }[5m]
          ) > 0
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Prometheus {{ $labels.instance }} chờ query slot lâu'
          description: >-
            Mean queue_time > 0.5s, đánh giá
            QPS, query limits và tải rule engine.

      - alert: PrometheusQueryHTTP5xxHigh
        expr: |
          (
            sum by (job, instance, handler) (
              rate(
                prometheus_http_requests_total{
                  handler=~"/api/v1/query(_range)?",
                  code=~"5.."
                }[5m]
              )
            )
            /
            clamp_min(
              sum by (job, instance, handler) (
                rate(
                  prometheus_http_requests_total{
                    handler=~"/api/v1/query(_range)?"
                  }[5m]
                )
              ), 1e-9
            )
          ) > 0.05
          and
          sum by (job, instance, handler) (
            rate(
              prometheus_http_requests_total{
                handler=~"/api/v1/query(_range)?"
              }[5m]
            )
          ) > 0.1
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Prometheus HTTP API query 5xx tăng'
          description: >-
            Tỷ lệ 5xx >5% với traffic đủ lớn.
            KHÔNG suy 5xx = client canceled.
            Cần so errorType, log và proxy 499/504.

      - alert: PrometheusQueryLogWriteErrors
        expr: |
          increase(prometheus_engine_query_log_failures_total[15m]) > 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: 'Query log ghi lỗi'
          description: >-
            Kiểm tra query.log path/permission,
            disk free và log rotation.

      - alert: PrometheusRuleEvaluationFailures
        expr: |
          increase(prometheus_rule_evaluation_failures_total[15m]) > 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: 'Prometheus rule evaluation lỗi'
          description: >-
            Kiểm tra rule expression, query-cost limits,
            TSDB và engine saturation.
```

**Giới hạn cần ghi rõ khi triển khai:**
- `job`/`instance`/`handler` có thể khác từ self-scrape thực; expression không có series không tự tạo alert.
- Với `concurrent_max=-1` hoặc No data, ratio không có nghĩa; lọc `>0` và có alert `up`/inventory riêng.
- `HTTP5xxHigh` không đếm errors do proxy tự tạo trước khi request đến Prometheus.
- Ngưỡng `0.5s` queue, `85%` outstanding/limit, `5%` 5xx chỉ là minh họa, cần đo baseline/SLO.
- Rule group chạy tại chính server gặp sự cố có thể miss iterations. Triển khai external monitor nếu cần on-call độc lập.
- Chạy `promtool check rules`, rule unit tests và staged rollout; không tuyên bố YAML đã được chạy.

### 13.3. Recording rules cho dashboard

```yaml
groups:
  - name: prometheus-query-recording
    interval: 1m
    rules:
      - record: prometheus:query_queue_seconds:mean5m
        expr: |
          rate(
            prometheus_engine_query_duration_seconds_sum{
              slice="queue_time"
            }[5m]
          )
          /
          clamp_min(
            rate(
              prometheus_engine_query_duration_seconds_count{
                slice="queue_time"
              }[5m]
            ), 1e-9
          )

      - record: prometheus:http_query_requests:rate5m
        expr: |
          sum by (job, instance, handler) (
            rate(
              prometheus_http_requests_total{
                handler=~"/api/v1/query(_range)?"
              }[5m]
            )
          )
```

Tên metrics trên do đội vận hành **tự định nghĩa**, không có sẵn trước khi rule evaluate. Khi có nhiều clusters, giữ identity `cluster`/`replica` nếu datasource cần; đừng gộp tất cả job+instance trùng tên. Đặt label guards cho traffic thấp nếu muốn No data thay vì 0 mean.

### 13.4. Những alerts sai ý nghĩa nên tránh

- “Canceled queries/s” từ `sum(rate(prometheus_http_requests_total{code=~"5.."}[5m]))`: 5xx không có nghĩa cancellation.
- “Global p99” từ `avg(prometheus_engine_query_duration_seconds{quantile="0.99"})`: Summary quantiles không tổng hợp đúng.
- “Concurrency utilization” từ `engine_queries/max`: numerator gồm cả waiting.
- “Query log disabled = critical” trong khi log chỉ bật khi incident.
- “No query samples = 0 resource consumption” trong khi metric vắng do self-scrape down.

Severity nên dựa vào ảnh hưởng thực: query SLO, Grafana timeout, rule missed, failed alert evaluation, chứ không chỉ một ratio gần trần.

## 14. Quy trình tối ưu: sửa nguyên nhân trước khi tăng cờ giới hạn

### 14.1. Chuỗi quyết định khi query chậm

1. **Định vị query owner:** Grafana datasource local Prometheus hay Thanos/Mimir/query frontend, API automation hay rule engine?
2. **Đo HTTP vs engine:** HTTP p95 ở Prometheus khác proxy/Grafana p95 thế nào?
3. **Tách phase:** Queue time hay inner evaluation là chính?
4. **Đo contention:** `engine_queries`, `concurrent_max`, slot queue, per-replica routing.
5. **Đo cost:** `samples_total/read_total`, `stats=all`/query log, cardinality.
6. **Đo hạ tầng:** CPU/throttling, RAM, GC, disk/TSDB IOPS, remote read.
7. **Phân loại lỗi:** Client cancel, timeout, cost-limit, too-many-samples, proxy timeout hay storage error.
8. **Chọn remediation nhỏ nhất:** Giảm Grafana fanout/range/step, tối ưu expressions, recording rule, capacity, canary concurrency.
9. **Kiểm thử:** SLO HTTP p95, queue/inner_eval, errorType, rules, remote_write, resource headroom.
10. **Rollback:** Khôi phục cờ/datasource/workload nếu ảnh hưởng rules/alerts hoặc memory tăng nguy hiểm.

### 14.2. Bảng chẩn đoán nhanh

| Dấu hiệu | Không nên làm ngay | Nên kiểm tra/sửa trước |
| --- | --- | --- |
| Queue cao, eval thấp, còn CPU/RAM | Tăng timeout vô hạn | Grafana refresh/burst, queue contention, canary max-concurrency |
| Queue và eval đều cao | Tăng max-concurrency rất lớn | Heavy query selectors, cardinality, disk/CPU, scale |
| HTTP p95 cao, engine thấp | Nâng max-samples | Serialization/response size, proxy/network, client render |
| Rule missed tăng | Chỉ kiểm tra Grafana | Rule groups, evaluation interval, engine/query-cost pressure |
| 503 timeout | Coi là user cancel | API errorType, queue/eval, client/proxy deadlines |
| Proxy 499 cao | Coi là Prometheus 499 | Client cancellation và Grafana navigation/retry behavior |
| 422 cost-limit | Nâng tất cả limits | Query scope/series touched và policy, impact tới rules |
| Một replica lỗi | Sum toàn fleet rồi che đi | So flags, routing, TSDB, CPU per replica |
| Self-metrics No data | Fill zero | `up`, discovery, metric version, external observer |

### 14.3. Giảm query range/step theo đúng semantics

Với một range query 30 ngày:
- `step=1s` sinh khoảng **2.592.001 evaluation points mỗi series**.
- `step=60s` sinh khoảng **43.201 points mỗi series**.
- Queries còn phải đọc dữ liệu cho range selectors/subqueries, nên savings không luôn tuyến tính theo step.
- Không tăng step quá lớn khi dashboard cần phát hiện spikes nhanh hơn phút.

Ví dụ expression có selector cụ thể:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Nếu dashboard thật sự cần mọi service, không thu hẹp `service="checkout"` làm sai ý nghĩa. Có thể precompute recording rules cho aggregation thường dùng khi output cardinality được kiểm soát.

### 14.4. Tăng concurrency là phép thử có đánh đổi

Ví dụ **giả định**:
- Baseline max20: mean queue 400ms, eval 100ms, memory 50% limit.
- Staging max24: mean queue 170ms, eval 120ms, memory 65%.
- Staging max32: mean queue 80ms, eval 260ms, memory 92%.

Max32 giảm queue nhưng tăng eval/peak memory nguy hiểm; max24 có thể cân bằng hơn. **Không** copy các giá trị này như kết quả benchmark thực hoặc cấu hình đề xuất chung.

### 14.5. Deadline tại ba tầng

```text
Grafana timeout = 30s
  → Proxy timeout = 20s
    → Prometheus --query.timeout = 120s
      → Queue + evaluation
```

Một query mất 25s có thể bị **proxy cắt ở 20s**, trước khi Prometheus đạt 120s. Tăng server timeout không chữa lỗi client đang gặp. Kiểm tra retries/cancellation propagation; một proxy retry chưa kiểm soát có thể nhân workload.

### 14.6. Những thao tác không giải quyết tận gốc

- Xóa `queries.active`, WAL/TSDB/PVC để “làm trống query queue”.
- Tắt toàn bộ recording/alerting rules để làm dashboard nhanh mà không có incident owner.
- Đặt `--query.max-samples` cực lớn không benchmark.
- Tắt toàn bộ timeout/cancellation tại proxy, làm requests giữ resources vô hạn.
- Bật query log đầy đủ mãi mà không rotate và permission.
- Xem Agent như query server local; Agent không cung cấp PromQL query engine.

## 15. Giám sát Prometheus độc lập khi chính query engine gặp sự cố

### 15.1. Giới hạn của self-monitoring

Khi Prometheus quá tải:
- `/metrics` có thể vẫn trả dữ liệu self-metrics dù local `/api/v1/query` bị timeout.
- Một recording/alerting rule trong chính Prometheus lỗi có thể không gửi được cảnh báo về **tình trạng rule engine**.
- Dashboard Grafana trỏ Prometheus lỗi có thể báo No data; điều đó **không phải bằng chứng latency = 0**.
- Một server bị OOM, down hoặc WAL replay sẽ không có self-metric mới; các series cũ có thể biến mất hoặc stale theo lookback.
- Cả hai HA replicas có thể cùng lỗi nếu chung CPU/volume/network failure domain hoặc cùng workload query đắt.

Vì vậy nên có **independent Prometheus/central monitoring** scrape `/metrics` của từng Prometheus Server, theo dõi `up`, readiness, resource/cgroup metrics và query HTTP SLI. Alertmanager nên có đường thông báo HA phù hợp.

### 15.2. Cấu hình self-scrape cơ bản

```yaml
scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 15s
    static_configs:
      - targets: ['localhost:9090']
        labels:
          role: prometheus-server
```

Nếu listener TLS/Basic Auth/mTLS, cần `scheme: https` và HTTP client `tls_config`/`basic_auth` phù hợp, không mở public `/metrics` để lấy self-metrics. Một self-scrape job **không thay thế** external observer khi process chết.

### 15.3. Những tín hiệu độc lập nên thu

| Mức | Tín hiệu | Ý nghĩa |
| --- | --- | --- |
| Process/network | `up` từ external observer, `prometheus_ready`, probe kết nối | Có thể truy cập process không |
| Query API | Synthetic `up`/short query probe có auth đúng | Query path có phục vụ được không |
| Engine | `engine_queries`, `concurrent_max`, duration slices | Queue/eval saturation |
| Resource | CPU usage/throttling, memory working set, OOM, disk latency | Có nghẽn compute/storage không |
| Rules | Missed iterations/evaluation failures | Alerting/recording có được evaluate không |
| Proxy/Grafana | 499/504/error rates, latency, retries | Có hủy/bỏ request từ upstream không |
| HA topology | Replica/service health, datasource routing | Có một replica che lỗi replica khác không |

Synthetic query nên dùng expression nhỏ và cadence hợp lý; không chạy queries dài mỗi vài giây trên Prometheus đang quá tải. Nếu cần đo user-perceived SLO, đặt probe tại failure domain giống Grafana/clients, không chỉ localhost.

### 15.4. Rule group duration/interval

```promql
prometheus_rule_group_last_duration_seconds

prometheus_rule_group_interval_seconds

(
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
)
and
(
  prometheus_rule_group_interval_seconds > 0
)

increase(
  prometheus_rule_group_iterations_missed_total[15m]
)
```

Tỷ số trên là **thời gian đánh giá gần nhất / chu kỳ**, không phải CPU utilization hay p99. Nếu >1 hoặc missed increase, alert evaluation SLA đang có nguy cơ ngay cả khi HTTP query đơn giản trả 200. Cần xác minh labels/availability theo version.

### 15.5. Query log không nên biến thành nguồn tải mới

Không nên:
- Gọi `/api/v1/series` toàn bộ namespace mỗi 5s để tìm expensive queries.
- Bật `stats=all` cho mọi panel refresh 5s không cần thiết.
- Bật `query_log_file` vĩnh viễn mà không rotate, rồi làm đầy PVC.
- Dùng tổng số HTTP requests như proxy 499 count khi chúng là hai lớp dữ liệu khác nhau.

Chọn self-metrics **rẻ và đủ**, query logging tạm thời, độc lập giữa query engine và source giám sát.

## 16. Case study giả định: “Grafana mất 20 giây, một replica Prometheus bị nghẽn”

### 16.1. Tình huống

Hai Prometheus HA replicas có cùng targets nhưng khác query traffic:
- P-A: `--query.max-concurrency=20`, là upstream chính của Grafana.
- P-B: giới hạn 20 nhưng Grafana hầu như không gửi query tới.
- Dashboard có 30 panels/refresh 10s, nhiều range queries lớn.
- Rule mới dùng join/high-cardinality range data.

Bảng quan sát minh họa:

| Metric | P-A | P-B |
| --- | ---: | ---: |
| `engine_queries` peak | 38 | 7 |
| `queries_concurrent_max` | 20 | 20 |
| Mean `queue_time` 5m | 2.1s | 0.02s |
| Mean `inner_eval` 5m | 1.8s | 0.3s |
| HTTP query p95 | 18s | 1s |
| HTTP 503 (5m) | 17 | 0 |
| CPU throttled periods | 45% | 8% |
| Rule missed iterations | 3 | 0 |

Các con số trên **hoàn toàn giả định** để phân tích, chưa benchmark.

### 16.2. Chẩn đoán

1. P-A `engine_queries=38 > max20`: có outstanding pressure. **Không** nói “190% running slots sử dụng”.
2. Queue mean 2.1s và inner eval 1.8s: **vừa cạnh tranh slot vừa có expensive queries**.
3. HTTP 503 là evidence timeout/abort có thể xảy ra; cần `errorType`/logs để phân loại.
4. P-B ít tải: xem Grafana datasource routing, sticky connections, proxy load balancing, HA differences.
5. Rule missed: có thể ảnh hưởng alert freshness, cần xử lý quan trọng hơn panel mỹ thuật.
6. CPU throttling period 45% góp phần làm throughput chậm; phải kiểm tra CPU cores, memory/disk và query samples.
7. `stats=all` và query log xác định range queries/recording group nặng cụ thể.
8. Giảm refresh/fanout, điều chỉnh step và tối ưu joins; query frontend/caching nếu kiến trúc có.
9. Chỉ tăng max concurrency **theo canary và resource headroom**.
10. Đo hậu canary: p95 HTTP, queue/eval, HTTP errors, proxy 499/504, missed rules, per-replica resource usage.

### 16.3. Vì sao không đổi max20 thành max100?

Vì `inner_eval` đã dài và CPU đang bị throttling. Nâng quá cao:
- Nhiều heavy queries cùng đọc TSDB, tăng peak samples/GC.
- RAM có thể OOM, Node pressure.
- Disk/remote-read contention tăng.
- Rule evaluation mất slot và missed iterations tăng.

Ưu tiên giảm **workload cost** và phân bố traffic, rồi mới xem concurrency. Một threshold giảm queue nhưng phá availability không phải tối ưu.

### 16.4. Tiêu chí phục hồi

- HTTP query p95/p99 và user-perceived Grafana latency về SLO được định nghĩa.
- `queue_time` và outstanding pressure không tăng kéo dài.
- 503/504 giảm và client cancellations được phân loại riêng.
- Rule evaluation missed/errors về baseline.
- P-A/P-B cùng có self-metrics và scrape/TSDB healthy.
- Không làm mất biểu thức/labels có ý nghĩa do tối ưu queries.
- Có owner cho Grafana refresh policy, recording rules và query capacity.

## 17. Lab staging chỉ đọc và ma trận thử nghiệm

### 17.1. An toàn trước khi bắt đầu

Các lệnh sau được cung cấp để người học thực hiện trong **staging được phép**, **không được thực thi trong nhiệm vụ viết bài**. Mục tiêu là chẩn đoán bằng **read-only API calls** và các synthetic queries nhỏ. Không chạy concurrent floods, expensive full-range queries hoặc cố tình OOM production để “kiểm thử timeout”.

Nếu môi trường có TLS/SSO, dùng endpoint nội bộ và credentials quản lý bằng secret store; không bỏ TLS verification hay in tokens trong lệnh/log. Nếu không đủ quyền, ghi **NOT_RUN**.

### 17.2. Bước 1 — Ghi version, flags, mode

```bash
prometheus --version

curl -sS 'http://127.0.0.1:9090/api/v1/status/flags'
```

Kiểm tra `--agent` không bật trên target Server, `--query.max-concurrency`, `--query.timeout`, `--query.max-samples`. Nếu API flags bị auth protect, dùng quyền read-only hợp lệ hoặc config đã được kiểm soát. Không mở public API để qua 401.

### 17.3. Bước 2 — Xem self-metrics types/labels

```bash
curl -sS 'http://127.0.0.1:9090/metrics' |
  grep -E '^(# TYPE prometheus_engine_query_duration_seconds|# TYPE prometheus_http_request_duration_seconds|prometheus_engine_queries|prometheus_engine_query_log_enabled)'
```

Đây là một cách kiểm tra read-only **nếu metrics endpoint có quyền truy cập**. Khi TLS/mTLS bật, cần cấu hình client curl tương ứng.

Ghi:
- Có `query_duration_seconds` Summary?
- Có `duration_histogram_seconds` theo version không?
- `engine_queries_concurrent_max` là số dương?
- Có `query_samples_read_total` và `query_cost` metrics không?
- HTTP handler label values có đúng `/api/v1/query_range` hay khác?
- `/metrics` UP, scrape coverage đủ không?

### 17.4. Bước 3 — Lấy baseline PromQL

```promql
prometheus_engine_queries
prometheus_engine_queries_concurrent_max
prometheus_engine_query_duration_seconds{slice="queue_time",quantile="0.99"}
prometheus_engine_query_duration_seconds{slice="inner_eval",quantile="0.99"}
rate(prometheus_engine_query_samples_total[5m])
sum by(instance, handler, code) (rate(prometheus_http_requests_total[5m]))
```

Ghi `job/instance`, cửa sổ 5m, UTC timestamp. Đừng làm mất replica identity bằng aggregation toàn fleet.

### 17.5. Bước 4 — Thử một instant query `stats=all`

```bash
curl -sSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus-self"}' \
  --data-urlencode 'stats=all'
```

Nếu job khác, thay selector bằng series thực được cấp quyền. Đọc `data.stats.timings` và `samples`, không gán nhầm đơn vị. Không đưa labels nội bộ chưa redact lên hệ public.

### 17.6. Bước 5 — Range query nhỏ, so `step`

```bash
curl -sSG 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up' \
  --data-urlencode 'start=2026-12-06T08:00:00Z' \
  --data-urlencode 'end=2026-12-06T08:05:00Z' \
  --data-urlencode 'step=30s' \
  --data-urlencode 'stats=all'
```

Thời gian mẫu có thể không thuộc retention thực: chọn cửa sổ 5 phút **gần hiện tại của staging** nếu cần output. Không tăng range lên nhiều tháng hoặc giảm step xuống milliseconds chỉ để thấy timeout.

### 17.7. Bước 6 — Quan sát engine vs HTTP vs proxy

Với hai Prometheus replicas:
- Chọn cùng time range/query.
- Đọc `engine_queries/max` per instance.
- So mean `queue_time` và `inner_eval`.
- So HTTP p95 theo query/query_range handler.
- Nếu có proxy, so upstream duration/status `499/504`.
- Kiểm tra CPU, memory và rule missed.

**Không** kết luận 499 của Nginx là 499 trong `prometheus_http_requests_total`. Nguồn metric và semantics phải được ghi rõ.

### 17.8. Bước 7 — Query log có kiểm soát

Nếu query log đã bật, đọc các dòng JSON **được phân quyền** và chọn top slow queries theo `execQueueTime`/`innerEvalTime`. Nếu chưa bật, việc sửa `global.query_log_file` là **thay đổi cấu hình** cần phê duyệt, không phải thao tác read-only; ghi NOT_RUN khi chưa được phép. Kiểm tra:
- `query_log_enabled` = 1 nếu bật.
- `query_log_failures_total` không tăng.
- File có log rotation/permission.
- Các thông tin nhạy cảm được redact.

### 17.9. Bước 8 — Thống kê lỗi hủy/timeout từ ba phía

- Prometheus API error body: `errorType` và message.
- Proxy status: 499/504/502 nếu có.
- Grafana datasource/client errors, navigation/cancel logs.
- Query log, version flags, `query-cost` reject metrics khi bật.

Mục tiêu lập **incident taxonomy**, không “đếm mọi lỗi 5xx như canceled”. Chỉ gọi tỷ lệ canceled chính xác khi có instrumentation có contract.

### 17.10. Ma trận kiểm thử an toàn

| Test | Đầu vào/điều kiện | Kỳ vọng |
| --- | --- | --- |
| T1 | Query `up` nhỏ | Thành công, `stats` có timings theo version |
| T2 | So P-A và P-B | Giữ nguyên identity, biết queue/eval per replica |
| T3 | Không có query traffic | Count rate thấp/0, mean có thể No data/NaN |
| T4 | Query log tắt | Enabled=0 là expected, không thành failure |
| T5 | Query log bật (nếu được phép) | Enabled=1, failures không tăng, được rotate |
| T6 | HTTP query handler | Counter `handler,code` có labels thật |
| T7 | API timeout nhỏ hợp lệ (staging) | Phân loại response đúng, không cố flood |
| T8 | Grafana client cancel trong staging | Correlate client/proxy/log, không kỳ vọng universal counter |
| T9 | Proxy tạo 504 | Phân biệt proxy failure và Prometheus HTTP 503 |
| T10 | Query-cost bật/tắt theo version | Guardrail metrics chỉ xuất hiện khi feature hỗ trợ |
| T11 | Rule evaluation cùng giờ dashboard peak | So missed iterations và query pressure |
| T12 | Một Prometheus replica không queryable | Observer độc lập vẫn phát hiện và báo |

T7–T9 có thể không thực hiện được nếu staging không có fault/test harness được duyệt. Không gây lỗi/chặn mạng thật để đạt checklist; ghi **NOT_RUN** với lý do.

### 17.11. Mẫu biên bản lab

```text
TEST_ID:
UTC_TIME_RANGE:
PROMETHEUS_VERSION_AND_MODE:
INSTANCE / CLUSTER / REPLICA:
QUERY_MAX_CONCURRENCY / QUERY_TIMEOUT / QUERY_MAX_SAMPLES:
QUERY_COST_FEATURE_ENABLED:
QUERY_EXPRESSION (redacted):
CLIENT / DATASOURCE:
HTTP_HANDLER_AND_STATUS:
PROXY_STATUS / REQUEST_ID:
STATS_EXEC_QUEUE / INNER_EVAL / TOTAL:
ENGINE_QUERIES / CONCURRENT_MAX:
QUERY_SAMPLE_LOGICAL / READ_RATE:
QUERY_LOG_ENABLED / FAILURES:
ERROR_TYPE_AND_MESSAGE (redacted):
RULE_MISSED_ITERATIONS:
CPU / MEMORY / DISK:
OUTCOME: PASS | NEEDS_FIX | INSUFFICIENT_DATA | NOT_RUN
ROOT_CAUSE_HYPOTHESIS:
OWNER_AND_NEXT_ACTION:
```

Bằng chứng được ghi từ môi trường có quyền; không tự khai kết quả hoặc dán raw user data/credentials. Mục tiêu cuối cùng là trả lời **chậm ở đâu, ai hủy, và việc chỉnh cờ có thực sự cải thiện SLO không**.

## 18. Runbook 15 bước khi truy vấn chậm hoặc bị hủy

### 18.1. Bắt đầu từ phạm vi người dùng

1. **Ghi incident ID + UTC:** Dashboard nào, datasource nào, request path, số người bị ảnh hưởng?
2. **Chọn đúng query owner:** Grafana trỏ local Prometheus, Thanos/Mimir query frontend hay remote backend?
3. **Phân loại status:** Browser/client cancel, proxy `499/504`, API `503 timeout`, `422 cost_limit/execution`, `400 bad_data` hay “No data”?
4. **Xác định server:** P-A/P-B đang nhận traffic? Có một replica down hoặc route stickiness không?
5. **Kiểm tra `/metrics`/`up`:** Query engine self-metrics có sẵn không? Nếu không, dùng external observer.
6. **So engine gauges:** `queries` outstanding và `concurrent_max`, xem limit >0, đừng gọi ratio là slot utilization.
7. **Đọc phase durations:** Queue/prepare/inner_eval/result_sort p99 per-instance và mean `_sum/_count`.
8. **So HTTP:** `prometheus_http_request_duration_seconds` p95, `http_requests_total{handler,code}`.
9. **So proxy/Grafana:** Request ID, upstream response time, 499/504, Grafana cancellation, client timeouts.
10. **Xem query shape/cost:** `stats=all` trên một query nhỏ có cùng pattern; query log khi được phép, samples logical/read, selectors/range/step.
11. **Kiểm tra rule engine:** Missed iterations/evaluation errors, query-cost guards ảnh hưởng rules.
12. **Kiểm tra tài nguyên:** CPU/throttling, memory/GC/TSDB Head, disk/remote read, network.
13. **Chọn remediation:** Giảm refresh/fanout, tối ưu PromQL/recording rules, cân bằng routing, nâng capacity hoặc canary concurrency.
14. **Xác nhận không regression:** UI p95, timeout, canceled theo tầng, rule health, alerts, resource headroom, cả hai replicas.
15. **Bàn giao:** Root cause, owner, query patterns được redact, giới hạn/cảnh báo mới, rollback và follow-up.

### 18.2. Tình huống A — Queue tăng, evaluation bình thường

**Tín hiệu:** `queue_time` p99/mean tăng, `inner_eval` ổn, `queries` gần/vượt `concurrent_max`. HTTP p95 tăng, nhiều Grafana refresh trong cùng khoảng.

**Chẩn đoán:** Nhu cầu đồng thời hoặc burst fanout vượt slot execution, không nhất thiết query logic tốn kém.

**Hành động:** Điều chỉnh Grafana refresh/parallel requests, cache/recording rules, kiểm tra nguồn rules chạy đồng thời. Chỉ tăng concurrency sau khi đo RAM/CPU headroom trên canary.

### 18.3. Tình huống B — Evaluation chậm, sample cost cao

**Tín hiệu:** `inner_eval` và `samples_total`/`samples_read_total` tăng; CPU/memory/disk latency tăng. Queue có thể tăng sau đó.

**Chẩn đoán:** Truy vấn heavy range/regex/join/high-cardinality hoặc storage/remote read chậm.

**Hành động:** `stats=all`, query log, xem expression/time range/step. Tối ưu selector/aggregation; không tăng max-concurrency vô hạn vì có nguy cơ nhân peak memory.

### 18.4. Tình huống C — Proxy 499 tăng mạnh

**Tín hiệu:** Nginx access log 499, Grafana cancel/query refresh, Prometheus HTTP 503 không tăng tương ứng.

**Chẩn đoán:** Client chủ động đóng kết nối hoặc frontend deadline; chưa chứng minh Prometheus fault.

**Hành động:** Correlate request IDs/timeouts/URL, xem người dùng đổi dashboard hay backend p95 cao. Đặt SLO cho **involuntary failed requests**, không page mọi user navigation cancel.

### 18.5. Tình huống D — API 503 timeout

**Tín hiệu:** JSON `status=error,errorType=timeout`, HTTP 503 tại Prometheus, query p95/queue cao.

**Chẩn đoán:** `--query.timeout` hoặc shorter request `timeout` đã hết; có thể mất phần lớn ngân sách trong queue. Với query-cost duration cần đối chiếu feature và metrics.

**Hành động:** Tách queue/eval, rút ngắn expression/range hoặc giảm concurrency burst, đo resource headroom. Chỉ điều chỉnh timeout sau khi phân tích deadlines giữa Grafana/proxy/Prometheus.

### 18.6. Tình huống E — 422 cost_limit và rule evaluation failures

**Tín hiệu:** API errorType `cost_limit` (series/samples-read), `query_rejected_total` tăng nếu feature bật; rule failures tăng sau config change.

**Chẩn đoán:** `query-cost` guardrail quá chặt so với một số query hợp lệ, hoặc query thật sự vượt resource budget. Guardrail áp cả rules.

**Hành động:** So feature flags/`global.query_max_series`/`query_max_samples_read`, actual query cost và rule demands. Sửa query hoặc policy theo SLO; không tắt guardrail khi chưa có mitigation.

### 18.7. Tình huống F — Proxy 504 nhưng Prometheus query hoàn thành

**Tín hiệu:** Grafana 504, Prometheus query log có execution 15s, proxy timeout 10s; server timeout 2m.

**Chẩn đoán:** Proxy deadline ngắn hơn backend execution; không nhất thiết lỗi Prometheus time limit.

**Hành động:** Đồng bộ deadline theo workload/SLO hoặc tối ưu query để dưới proxy budget. Tránh retries vô hạn và đừng chỉ tăng `--query.timeout`.

### 18.8. Tình huống G — Hệ không có query metrics

**Tín hiệu:** `prometheus_engine_queries`, `query_duration_seconds` không thấy; Grafana datasource trỏ Agent hoặc remote backend.

**Chẩn đoán:** Sai query owner/mode, version thiếu metric hoặc self-scrape down.

**Hành động:** Kiểm tra `--agent`/Server, datasource URL và `/metrics` trực tiếp bằng quyền được phép. Nếu backend khác thực thi query, giám sát backend/query frontend thay vì Agent local.

### 18.9. Tình huống H — Một replica lỗi, tổng cụm có vẻ ổn

**Tín hiệu:** P-A HTTP 503 tăng, P-B khỏe, `sum(rate(...))` trên cluster che khác biệt.

**Chẩn đoán:** Load imbalance, resource/config khác nhau hoặc một replica nằm trên node/volume chậm.

**Hành động:** So per-instance `queries/max`, query_duration, QPS, flags, CPU/storage, datasource routing và targets. Không dùng fleet p99 bằng cách average Summary quantiles.

### 18.10. Tình huống I — Query log có lỗi hoặc gây đầy disk

**Tín hiệu:** `query_log_enabled=1` nhưng failures tăng, filesystem gần full.

**Chẩn đoán:** File path/quyền ghi, rotate/retention chưa có, logging volume/TSDB PVC bị áp lực.

**Hành động:** Giảm logging theo policy, rotate bên ngoài và bảo vệ sensitive query data; không xóa WAL/TSDB blocks để làm chỗ cho query log.

### 18.11. Mẫu incident triage

```text
INCIDENT_ID:
UTC_START/END:
PROMETHEUS_VERSION / MODE:
CLUSTER / REPLICA / DATASOURCE:
HTTP_PATH / REQUEST_ID:
HTTP_CODE / API_ERROR_TYPE:
PROXY_STATUS_499_504 / CLIENT_CANCEL:
QUERY_FLAGS / QUERY_COST_FEATURE:
ENGINE_QUERIES / CONCURRENT_MAX:
QUEUE_P95_OR_MEAN:
INNER_EVAL_P95_OR_MEAN:
HTTP_QUERY_P95:
QUERY_STATS_SAMPLE_COUNT / PEAK:
QUERY_LOG_ENABLED / FAILURES:
RULE_MISSED / EVALUATION_FAILURES:
CPU / MEMORY / DISK_IO:
ROOT_CAUSE_CLASS:
AUTHORIZED_MITIGATION / CANARY:
ROLLBACK:
AFTER_SLO_AND_ALERTING_CHECK:
EVIDENCE_LINKS_REDACTED:
OWNER:
```

Root cause classification có thể là `QUEUE_SATURATION`, `EVALUATION_COST`, `CLIENT_CANCEL_EXPECTED`, `SERVER_TIMEOUT`, `PROXY_DEADLINE`, `QUERY_GUARDRAIL`, `STORAGE_IO` hoặc `INSUFFICIENT_DATA`. Không điền nhãn “canceled by Prometheus” chỉ vì user nhìn thấy lỗi.

## 19. Bài tập tình huống có đáp án

### Bài 1 — Outstanding lớn hơn max

`prometheus_engine_queries=30`, `prometheus_engine_queries_concurrent_max=20`. Có 150% CPU slots đang chạy?

**Đáp án:** Không. `queries` gồm running và waiting, nên ratio 1.5 là chỉ báo **outstanding vượt giới hạn execution**. Cần `queue_time` và hạ tầng để kết luận saturation.

### Bài 2 — Queue thấp, eval cao

Mean queue=2ms, mean inner_eval=4s và CPU/throttling tăng. Nên tăng concurrency?

**Đáp án:** Không phải bước đầu. Tìm expensive PromQL/selectors/time range/cardinality, TSDB/I/O và CPU headroom; tăng concurrency có thể làm quá tải nặng hơn.

### Bài 3 — Queue cao, eval thấp

Mean queue=1.5s, inner_eval=40ms, `queries` thường cao hơn limit. Nghi gì?

**Đáp án:** Slot contention/burst clients; kiểm tra Grafana refresh, rule engine, request fanout, routing; canary tăng concurrency khi capacity có dư.

### Bài 4 — Summary p99 qua hai replicas

P-A p99=1s, P-B p99=3s. Có thể dùng `avg()` để nói global p99=2s?

**Đáp án:** Không. Summary quantiles không thể aggregate đúng qua các replicas; có thể so riêng từng instance, dùng histogram buckets nếu metric/version có và tương thích.

### Bài 5 — Mean qua nhiều replicas

Có `_sum` và `_count` thời gian `inner_eval` của hai replicas. Công thức fleet mean?

**Đáp án:** `sum(rate(_sum[5m])) / sum(rate(_count[5m]))` theo cùng `slice`, kiểm tra label/traffic. Không average trực tiếp hai mean khi query counts khác nhau.

### Bài 6 — HTTP p95 ≠ engine p95

HTTP p95=6s, engine eval p99=200ms, queue=10ms. Cần điều tra gì?

**Đáp án:** Serialization/response size, reverse proxy/network, long response transfer, Grafana render; không vội tăng max-concurrency.

### Bài 7 — Nginx 499

Nginx status 499 tăng khi user đổi dashboard, Prometheus HTTP 503 không tăng. Có thể nói server hủy queries do lỗi?

**Đáp án:** Chưa. 499 là mã proxy khi client đóng kết nối; có thể là hành vi hợp lệ. Cần correlation logs và backend latency.

### Bài 8 — Prometheus 503 timeout

API trả `errorType=timeout`, request mất 2 phút. Có nên nâng `--query.timeout` lên 10 phút ngay?

**Đáp án:** Không. Đo queue/eval và deadlines client/proxy, tối ưu workload, tránh giữ requests nặng lâu hơn.

### Bài 9 — Query-cost `max_duration`

`prometheus_engine_query_rejected_total{reason="max_duration"}=0`, nhưng vẫn có timeout do `--query.timeout`. Có mâu thuẫn?

**Đáp án:** Không. Counter feature-gated `max_duration` **không đếm** ordinary `--query.timeout` hoặc request `timeout`.

### Bài 10 — Query-cost không bật

Không có `prometheus_engine_query_rejected_total` trên `/metrics`. Có thể nói chưa từng có query bị từ chối?

**Đáp án:** Không. Metric này chỉ xuất hiện khi feature `query-cost` được bật trên phiên bản hỗ trợ. Có thể vẫn có max-samples/timeout errors.

### Bài 11 — Query log disabled

`prometheus_engine_query_log_enabled=0`, không thấy JSON query log. Có phải Prometheus hỏng?

**Đáp án:** Không nếu log không được bật theo chủ đích. Chỉ kiểm tra failures/path khi đã cấu hình `global.query_log_file`.

### Bài 12 — Query log bị đầy ổ

Bật query log liên tục không có rotate, PVC đầy. Ai phải rotate?

**Đáp án:** Prometheus không tự rotate query log; dùng cơ chế bên ngoài phù hợp. Hạn chế quyền, retention/redaction và bảo vệ TSDB capacity.

### Bài 13 — Grafana login có nghĩa query chạy ở local Prometheus?

Datasource Grafana trỏ Mimir/query frontend. Nâng `--query.max-concurrency` trên scrape-only Prometheus có chữa p95 không?

**Đáp án:** Không nhất thiết. Query owner là Mimir/frontend; đo queue/latency và tuning tại đúng backend.

### Bài 14 — Rules chạy mà HTTP QPS không tăng

Rule group vừa chạy expensive query, `engine_queries` và inner_eval tăng nhưng `prometheus_http_requests_total{handler="/api/v1/query"}` không tăng. Đây có phải metrics lỗi?

**Đáp án:** Không. Rule evaluator dùng PromQL engine trực tiếp, không cần là HTTP API request.

### Bài 15 — `stats=all`

Tại sao nên dùng `stats=all` trong một query chậm thay vì chỉ nhìn panel p95?

**Đáp án:** Nó cung cấp phase timings `execQueueTime`, `innerEvalTime` và sample cost cho **một query**; giúp phân biệt queue versus evaluation.

### Bài 16 — Samples counters khác nhau

`query_samples_total` cao hơn `query_samples_read_total`. Có phải mất samples?

**Đáp án:** Không. Counter đầu đếm logical underlying sample consumption theo mỗi range window/step, counter sau đếm points thực đọc mới theo evaluator semantics; không phải hai phần của một phép đối chiếu mất dữ liệu.

### Bài 17 — Query error 422 `cost_limit`

Một dashboard query bị 422 sau khi bật query-cost, đồng thời recording rule lỗi. Cần làm gì?

**Đáp án:** So actual series/samples-read với `query_max_series`/`query_max_samples_read`, kiểm tra rule impact, tối ưu query/điều chỉnh policy có kiểm soát. Guardrails áp cả rules.

### Bài 18 — Query traffic burst chưa được scrape thấy

Một burst queries tồn tại 2 giây nhưng Prometheus metrics scrape mỗi 30 giây không thấy `engine_queries` tăng. Có thể là do metric sai?

**Đáp án:** Không. Gauge chỉ được lấy mẫu 30s nên bỏ lỡ peak. Xem query/proxy logs và duration distributions.

### Bài 19 — No data về query metrics

Dashboard self-monitoring trả No data trong khi Pod bị OOM và self-scrape down. Có nên fill zero?

**Đáp án:** Không. Cần independent observer/`up`/expected inventory và restart/OOM logs; zero là thông điệp sai.

### Bài 20 — Chọn SLO canceled queries

Đội đặt “cancellation rate dưới 1%” nhưng chỉ có Prometheus HTTP `code=5..` và Nginx 499, không có client identity. Có đủ dữ liệu SLO không?

**Đáp án:** Chưa. Phải định nghĩa expected user-initiated vs involuntary cancel, instrument tại proxy/client với correlation, không dùng tất cả 5xx như canceled count.

## 20. Checklist nghiệm thu theo dõi query latency, concurrency và cancellations

### 20.1. Đúng metric, đúng semantics

- [ ] Đã xác định Prometheus **Server mode** và backend thực thi PromQL, không nhầm Agent với query service.
- [ ] `prometheus_engine_query_duration_seconds` được nhận là **Summary**, không phải Histogram.
- [ ] Đã phân biệt `queue_time`, `prepare_time`, `inner_eval`, `result_sort` và HTTP latency.
- [ ] Không average/sum Summary quantiles giữa replicas để tính p99 toàn fleet.
- [ ] Fleet mean dùng tổng `rate(_sum)` chia tổng `rate(_count)` cùng `slice`, lưu ý zero traffic.
- [ ] `prometheus_engine_queries` được hiểu là **executing hoặc waiting**, không chỉ running.
- [ ] `prometheus_engine_queries_concurrent_max` là execution limit; `-1`/No data không đem làm denominator.
- [ ] Outstanding/max ratio không được đặt tên “slot utilization”.
- [ ] Có per-instance panels và external monitor; không che P-A lỗi bằng cluster sum.
- [ ] `prometheus_http_requests_total` dùng `handler,code` theo labels thực.
- [ ] HTTP histogram tính quantile bằng `histogram_quantile` từ `_bucket`, chỉ khi metric/buckets có thật.
- [ ] Samples logical/read rates không bị nhầm thành bytes/second hoặc lost-sample counters.

### 20.2. Timeout, cancellation và feature flags

- [ ] Đã xem `--query.timeout`, `--query.max-concurrency`, `--query.max-samples` **thực tế** từ binary/flags.
- [ ] Đã đối chiếu deadline Grafana/proxy/Prometheus và query frontend nếu có.
- [ ] Phân biệt server `503 timeout`, proxy `499/504`, client cancel, execution errors và max-samples.
- [ ] **Không** xem mọi HTTP 5xx là canceled-query counter.
- [ ] Không dựa vào metric `prometheus_engine_query_canceled_total` không được bảo đảm có sẵn.
- [ ] Query-cost `query_rejected_total` chỉ được dùng khi feature/version hỗ trợ; `max_duration` không đếm ordinary timeouts.
- [ ] Những query-cost limits áp cả recording/alerting rules đã được kiểm tra.
- [ ] Đã kiểm tra JSON `errorType`, query stats, proxy/Grafana logs khi phân loại lỗi.
- [ ] User navigation cancel bình thường được tách khỏi involuntary failed queries trong SLO.

### 20.3. Vận hành, lab và bảo mật

- [ ] `stats=all` đã được dùng cho một số queries chọn lọc; không gây query flood.
- [ ] `global.query_log_file` chỉ bật khi được phép, có disk budget/rotation/retention/redaction.
- [ ] `query_log_enabled`/`query_log_failures_total` được giám sát khi log bật.
- [ ] Query log không được xem là nguồn tuyệt đối cho mọi client abort, không chứa public secrets.
- [ ] Grafana refresh/fanout/range/step và rule-group evaluation load đã được inventory.
- [ ] Alerting rules có guard cho No data, count thấp, traffic thấp và nguồn external observer.
- [ ] Không xóa WAL/active-query tracker hoặc tăng concurrency không kiểm soát để xử lý backlog.
- [ ] Có baseline, canary, rollback và đo lại p95 HTTP/queue/eval, errors, rule health, CPU/memory.
- [ ] Không làm stress/chaos production chỉ để hoàn thành lab; test chưa chạy ghi `NOT_RUN`.
- [ ] Kết luận `PASS / NEEDS_FIX / INSUFFICIENT_DATA` kèm evidence, owner và phạm vi SLO.
- [ ] Soạn tài liệu không được hiểu là đã chạy lab hoặc Content QA chuyên môn của STEP 6.

## 21. Tài liệu tham khảo chính thức

Các nguồn bên dưới cần được đối chiếu với **phiên bản Prometheus/Grafana/Prometheus Operator đang dùng**, đặc biệt `query-cost` feature và loại histogram metrics.

- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `query/query_range`, `timeout`, `stats=all`, sample statistics, error types, optional `query-cost` parameters.
- [Prometheus — Query log](https://prometheus.io/docs/guides/query-log/): `global.query_log_file`, JSON timings, `query_log_enabled`, `query_log_failures_total`, clientIP semantics và rotation.
- [Prometheus — CLI flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--query.max-concurrency`, `--query.timeout`, `--query.max-samples` và Server/Agent flags.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): `query-cost` và per-query guardrails, rule evaluation impact.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `global.query_log_file`, optional query cost ceilings và reloadable config.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): evaluation intervals, rule groups và output series.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): kiểm tra alert/recording rules trước rollout.
- [Prometheus — PromQL engine source](https://github.com/prometheus/prometheus/blob/main/promql/engine.go): `engine_queries`, `queries_concurrent_max`, duration Summary slices, query cancellation/timeouts và optional feature metrics.
- [Prometheus — Web handler source](https://github.com/prometheus/prometheus/blob/main/web/web.go): `prometheus_http_requests_total` và `prometheus_http_request_duration_seconds` labels/types.
- [Grafana — Prometheus datasource troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): datasource errors, query timeout và panel inspection.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): evaluation timestamps, selectors, range query semantics và lookback.
- [Prometheus — Agent mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): local query/rule limitations, xác định đúng query owner.
